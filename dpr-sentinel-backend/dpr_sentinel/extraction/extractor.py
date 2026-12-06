"""Turn an ingested document into canonical records with provenance."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..config import settings
from ..ingestion.types import IngestedDocument
from ..models import Provenance, Record, RecordKind
from . import llm
from .tables import SCHEMAS, compose_header, table_to_records
from .text_facts import extract_from_pages

_CLASS_HINTS = {"traffic_report": RecordKind.TRAFFIC_COUNT, "tcs": RecordKind.TCS_REFERENCE}


@dataclass
class ExtractionReport:
    tables_seen: int = 0
    tables_mapped: int = 0
    tables_mapped_by_llm: int = 0
    unmapped_tables: list[dict] = field(default_factory=list)
    llm_rejected: list[dict] = field(default_factory=list)
    records_by_kind: dict[str, int] = field(default_factory=dict)
    low_confidence: int = 0

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def extract_document(doc: IngestedDocument, document_id: Optional[str], use_llm: Optional[bool] = None) -> tuple[list[Record], ExtractionReport]:
    use_llm = settings.llm_enabled if use_llm is None else use_llm
    rep = ExtractionReport()
    records: list[Record] = []
    hint = _CLASS_HINTS.get(doc.doc_class)
    for pc in doc.pages:
        conf = pc.ocr_confidence if pc.ocr and pc.ocr_confidence is not None else 1.0
        method = "ocr" if pc.ocr else "table"
        for tbl in pc.tables:
            rep.tables_seen += 1
            recs = table_to_records(tbl, pc.page, document_id, doc.filename, method, conf, hint)
            if not recs and use_llm:
                recs = _llm_table(tbl, pc.page, document_id, doc.filename, conf)
                if recs:
                    rep.tables_mapped_by_llm += 1
            if recs:
                rep.tables_mapped += 1
                records.extend(recs)
            else:
                rep.unmapped_tables.append({"page": pc.page, "table": tbl.table_id, "header": tbl.header[:12]})
    records.extend(extract_from_pages(doc.pages, document_id, doc.filename, doc.doc_class))
    if use_llm:
        for pc in doc.pages:
            if pc.text and not pc.tables:
                acc, rej = llm.propose_narrative_facts(pc.text, pc.page, document_id, doc.filename)
                records.extend(acc)
                rep.llm_rejected.extend({"page": pc.page, **r} for r in rej)
    for r in records:
        rep.records_by_kind[r.kind.value] = rep.records_by_kind.get(r.kind.value, 0) + 1
        if r.confidence < settings.low_confidence_threshold:
            rep.low_confidence += 1
    return records, rep


def _llm_table(tbl, page, document_id, filename, conf) -> list[Record]:
    headers, start = compose_header(tbl)
    sample = [[c.text for c in r] for r in tbl.rows[start:start + 3]]
    proposal = llm.propose_column_mapping(headers, sample)
    if not proposal:
        return []
    schema = next(s for s in SCHEMAS if s.kind.value == proposal["kind"])
    out = []
    for r_idx in range(start, len(tbl.rows)):
        row = tbl.rows[r_idx]
        data, fprov = {}, {}
        for fname, ci in proposal["columns"].items():
            if ci < len(row) and row[ci].text:
                v = schema.fields[fname].parser(row[ci].text, headers[ci])
                if v is not None:
                    data[fname] = v
                    fprov[fname] = Provenance(document_id=document_id, document_name=filename, page=page,
                                              table=tbl.caption or tbl.table_id, row=r_idx, column=headers[ci],
                                              bbox=row[ci].bbox, raw_text=row[ci].text, method="llm",
                                              confidence=min(conf, 0.8))
        if len(data) >= 2:
            p = Provenance(document_id=document_id, document_name=filename, page=page,
                           table=tbl.caption or tbl.table_id, row=r_idx, method="llm", confidence=min(conf, 0.8),
                           raw_text=" | ".join(c.text for c in row))
            out.append(Record(kind=schema.kind, data=data, provenance=p, field_provenance=fprov,
                              confidence=min(conf, 0.8)))
    return out
