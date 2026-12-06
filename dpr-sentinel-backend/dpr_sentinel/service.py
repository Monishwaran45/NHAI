"""Application service: the operations the API exposes, free of any web framework.

Keeping this layer framework-independent means the whole backend can be
driven from tests, scripts or the CLI exactly as the API drives it.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Optional

from .config import Settings, settings as default_settings
from .export import reports
from .extraction.extractor import extract_document
from .ingestion.readers import ingest_file
from .models import Record, ReviewStatus, RunResult, Severity
from .store import Store
from .validation.engine import run_validation
from .validation.rule_engine import load_rules


class NotFound(LookupError):
    pass


class DPRService:
    def __init__(self, store: Optional[Store] = None, cfg: Optional[Settings] = None):
        self.cfg = cfg or default_settings
        self.cfg.ensure_dirs()
        self.store = store or Store(self.cfg.db_path)

    # -------------------------------------------------------------- projects
    def create_project(self, name: str, meta: Optional[dict] = None) -> dict:
        pid = self.store.create_project(name, meta)
        return self.store.get_project(pid)

    def project(self, pid: str) -> dict:
        p = self.store.get_project(pid)
        if not p:
            raise NotFound(f"project {pid} not found")
        return p

    # ------------------------------------------------------------- documents
    def upload_document(self, pid: str, src_path: str | Path, filename: str, doc_class: Optional[str] = None,
                        use_llm: Optional[bool] = None) -> dict:
        self.project(pid)
        dest_dir = self.cfg.data_dir / "uploads" / pid
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / Path(filename).name
        if Path(src_path).resolve() != dest.resolve():
            shutil.copyfile(src_path, dest)
        doc = ingest_file(dest, doc_class)
        did = self.store.add_document(pid, dest.name, str(dest), doc.doc_class, doc.sha256, len(doc.pages), doc.report())
        self.store.add_pages(did, [{"page": p.page, "text": p.text, "has_text_layer": p.has_text_layer,
                                    "ocr": p.ocr, "words": p.words} for p in doc.pages])
        records, rep = extract_document(doc, did, use_llm)
        self.store.add_records(pid, records, did)
        return {"document_id": did, "filename": dest.name, "doc_class": doc.doc_class,
                "ingestion": doc.report(), "extraction": rep.as_dict()}

    def reextract_document(self, pid: str, did: str, doc_class: Optional[str] = None) -> dict:
        d = self.store.get_document(did)
        if not d or d["project_id"] != pid:
            raise NotFound(f"document {did} not found")
        doc = ingest_file(d["path"], doc_class or d["doc_class"])
        self.store.delete_records(pid, did)
        records, rep = extract_document(doc, did)
        self.store.add_records(pid, records, did)
        return {"document_id": did, "doc_class": doc.doc_class, "extraction": rep.as_dict()}

    def page(self, did: str, page: int) -> dict:
        p = self.store.get_page(did, page)
        if not p:
            raise NotFound(f"page {page} of document {did} not found")
        return p

    def document_path(self, did: str) -> Path:
        d = self.store.get_document(did)
        if not d:
            raise NotFound(f"document {did} not found")
        return Path(d["path"])

    # --------------------------------------------------------------- records
    def import_records(self, pid: str, records: list[dict], replace: bool = False) -> dict:
        """Import canonical records (e.g. hand-verified values, or a fixture)."""
        self.project(pid)
        if replace:
            self.store.delete_records(pid)
        recs = [Record(**r) for r in records]
        ids = self.store.add_records(pid, recs)
        return {"imported": len(ids)}

    def records(self, pid: str, kind: Optional[str] = None) -> list[Record]:
        self.project(pid)
        return self.store.get_records(pid, kind)

    # ------------------------------------------------------------------ runs
    def run(self, pid: str, modules: Optional[list[str]] = None) -> RunResult:
        self.project(pid)
        result = run_validation(self.store.get_records(pid), pid, self.cfg.rules_dir,
                                self.store.get_reviews(pid), modules)
        self.store.save_run(result)
        return result

    def get_run(self, pid: str, run_id: str) -> RunResult:
        r = self.store.get_run(run_id)
        if not r or r.project_id != pid:
            raise NotFound(f"run {run_id} not found")
        # always overlay the latest review state
        reviews = self.store.get_reviews(pid)
        for o in r.observations:
            rv = reviews.get(o.fingerprint)
            if rv:
                o.status = ReviewStatus(rv["status"])
                o.officer_remarks, o.reviewed_by, o.reviewed_at = rv["remarks"], rv["officer"], rv["updated_at"]
        return r

    def latest_run(self, pid: str) -> RunResult:
        runs = self.store.list_runs(pid)
        if not runs:
            raise NotFound("no runs yet")
        return self.get_run(pid, runs[0]["id"])

    def observations(self, pid: str, run_id: str, severity: Optional[list[str]] = None,
                     document: Optional[str] = None, category: Optional[str] = None,
                     status: Optional[str] = None) -> list[dict]:
        run = self.get_run(pid, run_id)
        out = []
        for o in run.observations:
            if severity and o.severity.value not in severity:
                continue
            if category and o.category.value != category:
                continue
            if status and o.status.value != status:
                continue
            if document and not any(document in (e.document or "") or document == e.document_id for e in o.evidence):
                continue
            out.append(o.model_dump(mode="json"))
        return out

    # --------------------------------------------------------------- reviews
    def review(self, pid: str, fingerprint: str, status: str, remarks: Optional[str], officer: Optional[str]) -> dict:
        self.project(pid)
        st = ReviewStatus(status)
        if st == ReviewStatus.REJECTED and not remarks:
            raise ValueError("A rejection must carry the officer's remarks")
        return self.store.set_review(pid, fingerprint, st, remarks, officer)

    def review_history(self, pid: str, fingerprint: str) -> list[dict]:
        return self.store.review_history(pid, fingerprint)

    # ---------------------------------------------------------------- export
    def export(self, pid: str, run_id: str, fmt: str, statuses: Optional[list[str]] = None) -> tuple[bytes, str, str]:
        run = self.get_run(pid, run_id)
        name = self.project(pid)["name"]
        stem = f"dpr_sentinel_{pid}_{run_id}"
        if fmt == "json":
            return reports.to_json(run, statuses), "application/json", f"{stem}.json"
        if fmt == "xlsx":
            return (reports.to_xlsx(run, name, statuses),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"{stem}.xlsx")
        if fmt == "pdf":
            return reports.to_pdf(run, name, statuses), "application/pdf", f"{stem}.pdf"
        raise ValueError(f"unknown format {fmt}")

    # ----------------------------------------------------------------- rules
    def rules(self) -> dict[str, Any]:
        rules, version = load_rules(self.cfg.rules_dir)
        return {"version": version, "rules": [
            {"id": r.id, "title": r.title, "applies_to": r.applies_to, "severity": r.severity.value,
             "requirement": r.requirement, "status": r.status, "enabled": r.enabled, "file": r.source_file,
             "assert": r.assert_expr, "when": r.when, "params": r.params} for r in rules]}

    @staticmethod
    def severities() -> list[str]:
        return [s.value for s in Severity]
