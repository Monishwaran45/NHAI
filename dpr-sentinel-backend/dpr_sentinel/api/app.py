"""FastAPI application. Thin HTTP layer over ``DPRService``.

Run:  uvicorn dpr_sentinel.api.app:app --reload
Docs: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import hmac
import os
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

from ..models import DISCLAIMER, RunResult
from ..service import DPRService, NotFound
from .schemas import (DocumentUploadResult, ImportRecordsRequest, ProjectCreate, ReviewRequest,
                      RunRequest)

app = FastAPI(
    title="DPR Sentinel API",
    version="0.1.0",
    description="AI-assisted cross-document validation for NHAI DPR appraisal. " + DISCLAIMER,
)
_default_origins = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"]
_extra_origins = [o.strip() for o in os.environ.get("DPR_CORS_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_default_origins + _extra_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_methods=["*"],
    allow_headers=["*"],
)

_service: Optional[DPRService] = None


def service() -> DPRService:
    global _service
    if _service is None:
        _service = DPRService()
    return _service


def require_auth(request: Request, svc: DPRService = Depends(service)) -> str:
    """Enforce optional bearer/API token auth (DPR_API_TOKEN) and return caller role."""
    token = svc.cfg.api_token or os.environ.get("DPR_API_TOKEN", "")
    if token:
        auth = request.headers.get("Authorization", "")
        supplied = auth[7:].strip() if auth.startswith("Bearer ") else request.headers.get("X-API-Token", "")
        if not supplied or not hmac.compare_digest(supplied, token):
            raise HTTPException(401, "Missing or invalid API token")
    return request.headers.get("X-Officer-Role", "officer").strip().lower() or "officer"


def require_officer(role: str = Depends(require_auth)) -> str:
    """Block read-only viewer role from mutating project state or officer reviews."""
    if role == "viewer":
        raise HTTPException(403, "Viewer role is read-only")
    return role


def _nf(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except NotFound as exc:
        raise HTTPException(404, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.middleware("http")
async def notice_header(request, call_next):
    resp = await call_next(request)
    resp.headers["X-DPR-Notice"] = DISCLAIMER
    return resp


@app.get("/health")
def health():
    return {"status": "ok", "notice": DISCLAIMER}


# ------------------------------------------------------------------ projects
@app.post("/projects", status_code=201)
def create_project(body: ProjectCreate, _role: str = Depends(require_officer), svc: DPRService = Depends(service)):
    return svc.create_project(body.name, body.meta)


@app.get("/projects")
def list_projects(svc: DPRService = Depends(service)):
    return svc.store.list_projects()


@app.get("/projects/{pid}")
def get_project(pid: str, svc: DPRService = Depends(service)):
    p = _nf(svc.project, pid)
    return {**p, "documents": svc.store.list_documents(pid), "runs": svc.store.list_runs(pid)}


# ----------------------------------------------------------------- documents
@app.post("/projects/{pid}/documents", response_model=DocumentUploadResult, status_code=201)
async def upload_document(pid: str, file: UploadFile = File(...), doc_class: Optional[str] = Form(None),
                          use_llm: Optional[bool] = Form(None), _role: str = Depends(require_officer),
                          svc: DPRService = Depends(service)):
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


@app.post("/projects/{pid}/documents/{did}/reextract")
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
@app.post("/projects/{pid}/records/import")
def import_records(pid: str, body: ImportRecordsRequest, _role: str = Depends(require_officer),
                   svc: DPRService = Depends(service)):
    return _nf(svc.import_records, pid, [r.model_dump() for r in body.records], body.replace)


@app.get("/projects/{pid}/records")
def list_records(pid: str, kind: Optional[str] = None, svc: DPRService = Depends(service)):
    return [r.model_dump(mode="json") for r in _nf(svc.records, pid, kind)]


# ---------------------------------------------------------------------- runs
@app.post("/projects/{pid}/runs", response_model=RunResult, status_code=201)
def create_run(pid: str, body: Optional[RunRequest] = None, _role: str = Depends(require_officer),
               svc: DPRService = Depends(service)):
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


@app.get("/projects/{pid}/runs/{run_id}/export")
def export(pid: str, run_id: str, format: str = Query("xlsx", pattern="^(xlsx|pdf|json)$"),
           status: Optional[list[str]] = Query(None), svc: DPRService = Depends(service)):
    data, media, fname = _nf(svc.export, pid, run_id, format, status)
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{fname}"'})


# ------------------------------------------------------------------- reviews
@app.put("/projects/{pid}/observations/{fingerprint}/review")
def review(pid: str, fingerprint: str, body: ReviewRequest, _role: str = Depends(require_officer),
           svc: DPRService = Depends(service)):
    return _nf(svc.review, pid, fingerprint, body.status, body.remarks, body.officer)


@app.get("/projects/{pid}/observations/{fingerprint}/history")
def review_history(pid: str, fingerprint: str, svc: DPRService = Depends(service)):
    return svc.review_history(pid, fingerprint)


# --------------------------------------------------------------------- rules
@app.get("/rules")
def rules(svc: DPRService = Depends(service)):
    return _nf(svc.rules)
