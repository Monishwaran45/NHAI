"""Canonical store on SQLite (stdlib). Every record keeps its provenance.

The schema is deliberately plain SQL so it ports to PostgreSQL unchanged
(JSON columns become JSONB). Reviews are keyed by the observation fingerprint,
so an officer's decision survives a re-run on the same project.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from .models import Record, RecordKind, ReviewStatus, RunResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, meta TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
    filename TEXT NOT NULL, path TEXT, doc_class TEXT, sha256 TEXT, pages INTEGER,
    ingest_report TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pages (
    document_id TEXT NOT NULL REFERENCES documents(id), page INTEGER NOT NULL,
    text TEXT, has_text_layer INTEGER, ocr INTEGER, words TEXT,
    PRIMARY KEY (document_id, page)
);
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
    document_id TEXT, kind TEXT NOT NULL, data TEXT NOT NULL, provenance TEXT NOT NULL,
    field_provenance TEXT NOT NULL, confidence REAL NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_records_project_kind ON records(project_id, kind);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
    input_hash TEXT, rules_version TEXT, result TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    project_id TEXT NOT NULL, fingerprint TEXT NOT NULL, status TEXT NOT NULL,
    remarks TEXT, officer TEXT, updated_at TEXT NOT NULL,
    PRIMARY KEY (project_id, fingerprint)
);
CREATE TABLE IF NOT EXISTS review_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, fingerprint TEXT,
    status TEXT, remarks TEXT, officer TEXT, at TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    # ---------------------------------------------------------------- projects
    def create_project(self, name: str, meta: Optional[dict] = None, project_id: Optional[str] = None) -> str:
        pid = project_id or uuid.uuid4().hex[:12]
        with self._lock, self.conn:
            self.conn.execute("INSERT INTO projects VALUES (?,?,?,?)", (pid, name, json.dumps(meta or {}), _now()))
        return pid

    def get_project(self, pid: str) -> Optional[dict]:
        row = self.conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
        return {**dict(row), "meta": json.loads(row["meta"] or "{}")} if row else None

    def list_projects(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT id, name, created_at FROM projects ORDER BY created_at")]

    # --------------------------------------------------------------- documents
    def add_document(self, project_id: str, filename: str, path: str, doc_class: str, sha256: str,
                     pages: int, report: dict) -> str:
        did = uuid.uuid4().hex[:12]
        with self._lock, self.conn:
            self.conn.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?)",
                              (did, project_id, filename, path, doc_class, sha256, pages, json.dumps(report), _now()))
        return did

    def add_pages(self, document_id: str, pages: Iterable[dict]) -> None:
        with self._lock, self.conn:
            self.conn.executemany(
                "INSERT OR REPLACE INTO pages VALUES (?,?,?,?,?,?)",
                [(document_id, p["page"], p.get("text", ""), int(p.get("has_text_layer", True)),
                  int(p.get("ocr", False)), json.dumps(p.get("words", []))) for p in pages])

    def get_document(self, did: str) -> Optional[dict]:
        row = self.conn.execute("SELECT * FROM documents WHERE id=?", (did,)).fetchone()
        return {**dict(row), "ingest_report": json.loads(row["ingest_report"] or "{}")} if row else None

    def list_documents(self, project_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, filename, doc_class, pages, created_at FROM documents WHERE project_id=? ORDER BY created_at",
            (project_id,))
        return [dict(r) for r in rows]

    def get_page(self, did: str, page: int) -> Optional[dict]:
        row = self.conn.execute("SELECT * FROM pages WHERE document_id=? AND page=?", (did, page)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["words"] = json.loads(d["words"] or "[]")
        return d

    # ----------------------------------------------------------------- records
    def add_records(self, project_id: str, records: Iterable[Record], document_id: Optional[str] = None) -> list[str]:
        ids = []
        rows = []
        for r in records:
            rid = r.id or uuid.uuid4().hex[:12]
            r.id, r.project_id = rid, project_id
            ids.append(rid)
            rows.append((rid, project_id, document_id or r.provenance.document_id, r.kind.value,
                         json.dumps(r.data, default=str), r.provenance.model_dump_json(),
                         json.dumps({k: v.model_dump() for k, v in r.field_provenance.items()}),
                         r.confidence, _now()))
        with self._lock, self.conn:
            self.conn.executemany("INSERT OR REPLACE INTO records VALUES (?,?,?,?,?,?,?,?,?)", rows)
        return ids

    def get_records(self, project_id: str, kind: Optional[RecordKind | str] = None) -> list[Record]:
        q, args = "SELECT * FROM records WHERE project_id=?", [project_id]
        if kind:
            q += " AND kind=?"
            args.append(kind.value if isinstance(kind, RecordKind) else kind)
        q += " ORDER BY kind, id"
        out = []
        for row in self.conn.execute(q, args):
            out.append(Record(id=row["id"], project_id=row["project_id"], kind=RecordKind(row["kind"]),
                              data=json.loads(row["data"]), provenance=json.loads(row["provenance"]),
                              field_provenance=json.loads(row["field_provenance"]), confidence=row["confidence"]))
        return out

    def delete_records(self, project_id: str, document_id: Optional[str] = None) -> int:
        with self._lock, self.conn:
            if document_id:
                cur = self.conn.execute("DELETE FROM records WHERE project_id=? AND document_id=?",
                                        (project_id, document_id))
            else:
                cur = self.conn.execute("DELETE FROM records WHERE project_id=?", (project_id,))
        return cur.rowcount

    # -------------------------------------------------------------------- runs
    def save_run(self, result: RunResult) -> None:
        with self._lock, self.conn:
            self.conn.execute("INSERT INTO runs VALUES (?,?,?,?,?,?)",
                              (result.run_id, result.project_id, result.input_hash, result.rules_version,
                               result.model_dump_json(), result.created_at))

    def get_run(self, run_id: str) -> Optional[RunResult]:
        row = self.conn.execute("SELECT result FROM runs WHERE id=?", (run_id,)).fetchone()
        return RunResult.model_validate_json(row["result"]) if row else None

    def list_runs(self, project_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, input_hash, rules_version, created_at FROM runs WHERE project_id=? ORDER BY created_at DESC",
            (project_id,))
        return [dict(r) for r in rows]

    # ----------------------------------------------------------------- reviews
    def set_review(self, project_id: str, fingerprint: str, status: ReviewStatus, remarks: Optional[str],
                   officer: Optional[str]) -> dict[str, Any]:
        at = _now()
        with self._lock, self.conn:
            self.conn.execute("INSERT OR REPLACE INTO reviews VALUES (?,?,?,?,?,?)",
                              (project_id, fingerprint, status.value, remarks, officer, at))
            self.conn.execute("INSERT INTO review_log (project_id, fingerprint, status, remarks, officer, at) "
                              "VALUES (?,?,?,?,?,?)", (project_id, fingerprint, status.value, remarks, officer, at))
        return {"fingerprint": fingerprint, "status": status.value, "remarks": remarks, "officer": officer,
                "updated_at": at}

    def get_reviews(self, project_id: str) -> dict[str, dict]:
        rows = self.conn.execute("SELECT * FROM reviews WHERE project_id=?", (project_id,))
        return {r["fingerprint"]: dict(r) for r in rows}

    def review_history(self, project_id: str, fingerprint: str) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM review_log WHERE project_id=? AND fingerprint=? ORDER BY id",
                                 (project_id, fingerprint))
        return [dict(r) for r in rows]
