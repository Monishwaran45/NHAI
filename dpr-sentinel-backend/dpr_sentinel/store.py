"""Canonical store on SQLite (stdlib) or PostgreSQL (psycopg / psycopg2).

The schema is plain SQL so it runs on SQLite for local/demo use and on
PostgreSQL when ``DPR_DB_PATH`` is a ``postgresql://`` or ``postgres://`` DSN.
Reviews are keyed by the observation fingerprint, so an officer's decision
survives a re-run on the same project.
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


def _is_postgres_dsn(target: str) -> bool:
    return target.startswith(("postgresql://", "postgres://"))


class _PgCursor:
    def __init__(self, cur):
        self._cur = cur

    @property
    def rowcount(self) -> int:
        return self._cur.rowcount

    def _to_dict(self, row):
        if row is None or isinstance(row, dict):
            return row
        cols = [d[0] for d in self._cur.description]
        return dict(zip(cols, row))

    def fetchone(self):
        return self._to_dict(self._cur.fetchone())

    def __iter__(self):
        for row in self._cur:
            yield self._to_dict(row)


class _PgConn:
    """Thin DB-API 2.0 adapter so Store's '?' queries run on PostgreSQL."""

    def __init__(self, dsn: str):
        try:
            import psycopg  # type: ignore
            self._conn = psycopg.connect(dsn)
        except ImportError:
            try:
                import psycopg2  # type: ignore
                self._conn = psycopg2.connect(dsn)
            except ImportError as exc:
                raise RuntimeError("PostgreSQL support requires psycopg or psycopg2") from exc

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()

    def execute(self, sql: str, params=()):
        cur = self._conn.cursor()
        cur.execute(sql.replace("?", "%s"), params)
        return _PgCursor(cur)

    def executemany(self, sql: str, seq):
        cur = self._conn.cursor()
        cur.executemany(sql.replace("?", "%s"), seq)
        return _PgCursor(cur)

    def init_schema(self, schema: str) -> None:
        pg_schema = schema.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        with self:
            for stmt in pg_schema.split(";"):
                s = stmt.strip()
                if s:
                    self.execute(s)


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self._lock = threading.RLock()
        self.backend = "postgres" if _is_postgres_dsn(self.path) else "sqlite"
        if self.backend == "postgres":
            self.conn = _PgConn(self.path)
            self.conn.init_schema(SCHEMA)
        else:
            if self.path != ":memory:":
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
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
                "INSERT INTO pages VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(document_id, page) DO UPDATE SET "
                "text=excluded.text, has_text_layer=excluded.has_text_layer, ocr=excluded.ocr, words=excluded.words",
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
            self.conn.executemany(
                "INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET "
                "project_id=excluded.project_id, document_id=excluded.document_id, kind=excluded.kind, "
                "data=excluded.data, provenance=excluded.provenance, field_provenance=excluded.field_provenance, "
                "confidence=excluded.confidence, created_at=excluded.created_at",
                rows)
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
            self.conn.execute(
                "INSERT INTO reviews VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(project_id, fingerprint) DO UPDATE SET "
                "status=excluded.status, remarks=excluded.remarks, officer=excluded.officer, updated_at=excluded.updated_at",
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
