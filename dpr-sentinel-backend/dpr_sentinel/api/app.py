"""FastAPI application. Thin HTTP layer over ``DPRService``.

Run:  uvicorn dpr_sentinel.api.app:app --reload
Docs: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import hmac
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response

from ..models import Observation, RunResult  # noqa: F401
from ..service import DPRService, NotFound
from .schemas import (DocumentUploadResult, ImportRecordsRequest, ProjectCreate, ReviewRequest,
                      RunRequest)

app = FastAPI(
    title="DPR Sentinel API",
    version="0.1.0",
    description="AI-assisted cross-document validation for NHAI DPR appraisal.",
)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                                                  "http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])

_service: Optional[DPRService] = None


def service() -> DPRService:
    global _service
    if _service is None:
        _service = DPRService()
    return _service


def _nf(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except NotFound as exc:
        raise HTTPException(404, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


def require_auth(request: Request, svc: DPRService = Depends(service)) -> None:
    """Enforce API key authentication when ``DPR_API_KEY`` is configured."""
    expected = svc.cfg.api_key
    if not expected:
        return
    token = request.headers.get("X-API-Key") or ""
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
    if not token or not hmac.compare_digest(token, expected):
        raise HTTPException(401, "Invalid or missing API key")


def require_reviewer(request: Request, svc: DPRService = Depends(service)) -> Optional[str]:
    """Enforce officer role check on review mutations when auth is enabled."""
    require_auth(request, svc)
    role = (request.headers.get("X-Officer-Role") or "").strip().lower()
    if svc.cfg.api_key and role not in svc.cfg.allowed_review_roles:
        raise HTTPException(403, f"Officer role {role or '(none)'!r} is not permitted to submit reviews")
    return request.headers.get("X-Officer-Name") or None


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
def health():
    return {"status": "ok"}




@app.post("/projects", status_code=201, dependencies=[Depends(require_auth)])
def create_project(body: ProjectCreate, svc: DPRService = Depends(service)):
    return svc.create_project(body.name, body.meta)


@app.get("/projects", dependencies=[Depends(require_auth)])
def list_projects(svc: DPRService = Depends(service)):
    return svc.store.list_projects()


@app.get("/projects/{pid}", dependencies=[Depends(require_auth)])
def get_project(pid: str, svc: DPRService = Depends(service)):
    p = _nf(svc.project, pid)
    return {**p, "documents": svc.store.list_documents(pid), "runs": svc.store.list_runs(pid)}


# ----------------------------------------------------------------- documents
@app.post("/projects/{pid}/documents", response_model=DocumentUploadResult, status_code=201,
          dependencies=[Depends(require_auth)])
async def upload_document(pid: str, file: UploadFile = File(...), doc_class: Optional[str] = Form(None),
                          use_llm: Optional[bool] = Form(None), svc: DPRService = Depends(service)):
    suffix = Path(file.filename or "upload").suffix.lower()
    if suffix not in {".pdf", ".xlsx", ".xlsm", ".csv", ".txt"}:
        raise HTTPException(415, f"Unsupported file type {suffix}")
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        while chunk := await file.read(1 << 20):
            tmp.write(chunk)
    try:
        return _nf(svc.upload_document, pid, tmp.name, file.filename, doc_class, use_llm)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


@app.get("/projects/{pid}/documents")
def list_documents(pid: str, svc: DPRService = Depends(service)):
    _nf(svc.project, pid)
    return svc.store.list_documents(pid)


@app.post("/projects/{pid}/documents/{did}/reextract", dependencies=[Depends(require_auth)])
def reextract(pid: str, did: str, doc_class: Optional[str] = None, svc: DPRService = Depends(service)):
    return _nf(svc.reextract_document, pid, did, doc_class)


@app.get("/documents/{did}/file")
def document_file(did: str, svc: DPRService = Depends(service)):
    path = _nf(svc.document_path, did)
    return FileResponse(path, filename=path.name)


@app.get("/documents/{did}/pages/{page}")
def document_page(did: str, page: int, svc: DPRService = Depends(service)):
    """Page text and word boxes, used by the workbench to highlight evidence."""
    return _nf(svc.page, did, page)


# ------------------------------------------------------------------- records
@app.post("/projects/{pid}/records/import", dependencies=[Depends(require_auth)])
def import_records(pid: str, body: ImportRecordsRequest, svc: DPRService = Depends(service)):
    return _nf(svc.import_records, pid, [r.model_dump() for r in body.records], body.replace)


@app.get("/projects/{pid}/records")
def list_records(pid: str, kind: Optional[str] = None, svc: DPRService = Depends(service)):
    return [r.model_dump(mode="json") for r in _nf(svc.records, pid, kind)]


# ---------------------------------------------------------------------- runs
@app.post("/projects/{pid}/runs", response_model=RunResult, status_code=201,
          dependencies=[Depends(require_auth)])
def create_run(pid: str, body: Optional[RunRequest] = None, svc: DPRService = Depends(service)):
    return _nf(svc.run, pid, body.modules if body else None)


@app.get("/projects/{pid}/runs")
def list_runs(pid: str, svc: DPRService = Depends(service)):
    _nf(svc.project, pid)
    return svc.store.list_runs(pid)


@app.get("/projects/{pid}/runs/latest", response_model=RunResult)
def latest_run(pid: str, svc: DPRService = Depends(service)):
    return _nf(svc.latest_run, pid)


@app.get("/projects/{pid}/runs/{run_id}", response_model=RunResult)
def get_run(pid: str, run_id: str, svc: DPRService = Depends(service)):
    return _nf(svc.get_run, pid, run_id)


@app.get("/projects/{pid}/runs/{run_id}/observations")
def observations(pid: str, run_id: str, severity: Optional[list[str]] = Query(None),
                 document: Optional[str] = None, category: Optional[str] = None, status: Optional[str] = None,
                 svc: DPRService = Depends(service)):
    return _nf(svc.observations, pid, run_id, severity, document, category, status)


@app.get("/projects/{pid}/runs/{run_id}/passed")
def passed_checks(pid: str, run_id: str, svc: DPRService = Depends(service)):
    return [p.model_dump(mode="json") for p in _nf(svc.get_run, pid, run_id).passed_checks]


@app.get("/projects/{pid}/runs/{run_id}/export", dependencies=[Depends(require_auth)])
def export(pid: str, run_id: str, format: str = Query("xlsx", pattern="^(xlsx|pdf|json)$"),
           status: Optional[list[str]] = Query(None), svc: DPRService = Depends(service)):
    data, media, fname = _nf(svc.export, pid, run_id, format, status)
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{fname}"'})


# ------------------------------------------------------------------- reviews
@app.put("/projects/{pid}/observations/{fingerprint}/review")
def review(pid: str, fingerprint: str, body: ReviewRequest,
           header_officer: Optional[str] = Depends(require_reviewer),
           svc: DPRService = Depends(service)):
    return _nf(svc.review, pid, fingerprint, body.status, body.remarks, body.officer or header_officer)


@app.get("/projects/{pid}/observations/{fingerprint}/history")
def review_history(pid: str, fingerprint: str, svc: DPRService = Depends(service)):
    return svc.review_history(pid, fingerprint)


# --------------------------------------------------------------------- rules
@app.get("/rules")
def rules(svc: DPRService = Depends(service)):
    return _nf(svc.rules)
