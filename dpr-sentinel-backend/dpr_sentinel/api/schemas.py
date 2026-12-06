from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from ..models import Provenance, RecordKind


class ProjectCreate(BaseModel):
    name: str = Field(..., examples=["NH-753B Sagbara-Dediapada-Netrang"])
    meta: dict[str, Any] = Field(default_factory=dict)


class RecordIn(BaseModel):
    kind: RecordKind
    data: dict[str, Any]
    provenance: Provenance = Field(default_factory=Provenance)
    field_provenance: dict[str, Provenance] = Field(default_factory=dict)
    confidence: float = 1.0


class ImportRecordsRequest(BaseModel):
    records: list[RecordIn]
    replace: bool = False


class RunRequest(BaseModel):
    modules: Optional[list[Literal["reconciliation", "arithmetic", "completeness", "rules"]]] = None


class ReviewRequest(BaseModel):
    status: Literal["accepted", "rejected", "commented", "pending_review"]
    remarks: Optional[str] = None
    officer: Optional[str] = None


class DocumentUploadResult(BaseModel):
    document_id: str
    filename: str
    doc_class: str
    ingestion: dict[str, Any]
    extraction: dict[str, Any]
