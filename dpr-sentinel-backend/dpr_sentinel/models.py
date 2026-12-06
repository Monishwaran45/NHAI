"""Canonical data model.

Every extracted fact is a ``Record`` of a known ``kind`` with a flat ``data``
dict. Provenance is kept per field, so a single record assembled from several
cells (or several pages) can still point to the exact source of each value.

Units used throughout the canonical model:
  * chainages      -> metres (int), with an explicit axis ("existing" | "design")
  * lengths        -> metres (float)
  * speeds         -> km/h
  * dates          -> ISO strings (YYYY-MM-DD)
"""
from __future__ import annotations

import hashlib
import json
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


DISCLAIMER = "Machine-generated, pending officer review."


class Provenance(BaseModel):
    document_id: Optional[str] = None
    document_name: Optional[str] = None
    page: Optional[int] = None              # 1-based
    table: Optional[str] = None             # e.g. "T3" or the table caption
    row: Optional[int] = None
    column: Optional[str] = None
    bbox: Optional[list[float]] = None      # [x0, top, x1, bottom] in PDF points
    raw_text: Optional[str] = None          # exact source span
    char_span: Optional[list[int]] = None   # [start, end] in the page text
    method: str = "table"                   # table | text | ocr | llm | manual
    confidence: float = 1.0

    def ref(self) -> str:
        parts = [self.document_name or self.document_id or "?"]
        if self.page is not None:
            parts.append(f"p.{self.page}")
        if self.table:
            parts.append(f"table {self.table}")
        if self.row is not None:
            parts.append(f"row {self.row}")
        return ", ".join(parts)


class RecordKind(str, Enum):
    PROJECT = "project"
    SECTION = "section"
    CHAINAGE_CONTROL = "chainage_control"
    STRUCTURE = "structure"
    STRUCTURE_SUMMARY = "structure_summary"
    DESIGN_SPEED_SECTION = "design_speed_section"
    HORIZONTAL_CURVE = "horizontal_curve"
    STATED_TOTAL = "stated_total"
    TRAFFIC_COUNT = "traffic_count"
    TRAFFIC_SURVEY = "traffic_survey"
    NAMED_PLACE = "named_place"
    TCS_INDEX = "tcs_index"
    TCS_REFERENCE = "tcs_reference"
    DISTRICT_SPLIT = "district_split"
    LAND_USE = "land_use"
    CLEARANCE = "clearance"
    LANE_STATEMENT = "lane_statement"
    FACILITY = "facility"
    FACILITY_SUMMARY = "facility_summary"


class Record(BaseModel):
    id: Optional[str] = None
    project_id: Optional[str] = None
    kind: RecordKind
    data: dict[str, Any] = Field(default_factory=dict)
    provenance: Provenance = Field(default_factory=Provenance)          # record-level
    field_provenance: dict[str, Provenance] = Field(default_factory=dict)
    confidence: float = 1.0

    def prov(self, field: Optional[str] = None) -> Provenance:
        if field and field in self.field_provenance:
            return self.field_provenance[field]
        return self.provenance

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def stable_key(self) -> str:
        payload = json.dumps({"k": self.kind.value, "d": self.data}, sort_keys=True, default=str)
        return hashlib.sha1(payload.encode()).hexdigest()[:12]


class Severity(str, Enum):
    CRITICAL = "Critical"
    MAJOR = "Major"
    MINOR = "Minor"
    ADVISORY = "Advisory"

    @property
    def rank(self) -> int:
        return {"Critical": 0, "Major": 1, "Minor": 2, "Advisory": 3}[self.value]


class Category(str, Enum):
    CROSS_DOCUMENT = "cross-document"
    ARITHMETIC = "arithmetic"
    RULE_BASED = "rule-based"
    COMPLETENESS = "completeness"


class ReviewStatus(str, Enum):
    PENDING = "pending_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMMENTED = "commented"


class Evidence(BaseModel):
    label: str                               # what this value is ("Stated count", "Rows in table")
    value: Any
    record_id: Optional[str] = None
    document: Optional[str] = None
    document_id: Optional[str] = None
    page: Optional[int] = None
    table: Optional[str] = None
    row: Optional[int] = None
    bbox: Optional[list[float]] = None
    raw_text: Optional[str] = None
    confidence: float = 1.0

    @classmethod
    def from_record(cls, label: str, value: Any, rec: Optional[Record], field: Optional[str] = None) -> "Evidence":
        if rec is None:
            return cls(label=label, value=value)
        p = rec.prov(field)
        return cls(label=label, value=value, record_id=rec.id, document=p.document_name,
                   document_id=p.document_id, page=p.page, table=p.table, row=p.row,
                   bbox=p.bbox, raw_text=p.raw_text, confidence=min(p.confidence, rec.confidence))


class Finding(BaseModel):
    """Raw output of a validation check, before severity and wording are applied."""
    check_id: str                            # e.g. "RECON.STRUCTURE_COUNT"
    category: Category
    passed: bool
    subject: str                             # stable subject key, e.g. "minor_bridge"
    template: str                            # template key in observations/templates.py
    params: dict[str, Any] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)
    requirement: Optional[str] = None
    magnitude: dict[str, Any] = Field(default_factory=dict)   # inputs for severity policy
    severity_hint: Optional[Severity] = None                    # set by rule files
    expert_confirmation: bool = False

    def fingerprint(self) -> str:
        payload = json.dumps({"c": self.check_id, "s": self.subject}, sort_keys=True)
        return hashlib.sha1(payload.encode()).hexdigest()[:16]


class Observation(BaseModel):
    id: str                                   # O-01, O-02 ... (per run, deterministic order)
    fingerprint: str                          # stable across runs, used to carry reviews forward
    check_id: str
    severity: Severity
    category: Category
    statement: str
    evidence: list[Evidence]
    requirement: Optional[str] = None
    suggested_action: str
    confidence: float
    status: ReviewStatus = ReviewStatus.PENDING
    officer_remarks: Optional[str] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[str] = None
    expert_confirmation: bool = False
    severity_basis: Optional[str] = None      # why this severity was assigned
    notes: list[str] = Field(default_factory=list)
    machine_generated_notice: str = DISCLAIMER


class PassedCheck(BaseModel):
    check_id: str
    category: Category
    statement: str
    evidence: list[Evidence] = Field(default_factory=list)


class RunResult(BaseModel):
    run_id: str
    project_id: str
    created_at: str
    input_hash: str                           # hash of canonical records + rule set
    rules_version: str
    observations: list[Observation]
    passed_checks: list[PassedCheck]
    summary: dict[str, Any]
    notice: str = DISCLAIMER
