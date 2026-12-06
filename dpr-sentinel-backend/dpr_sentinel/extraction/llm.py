"""Optional local language model assistance (e.g. Ollama on localhost).

The model is used only to *read*:
  1. propose a column mapping for tables no deterministic schema matched
     (values are still parsed from the cells by our own parsers), and
  2. propose facts from messy narrative text, each of which must pass
     source-span verification or it is dropped.
It never decides whether something is a discrepancy. No document leaves the host:
the endpoint must be a local address.
"""
from __future__ import annotations

import json
import re
import urllib.request
from typing import Optional
from urllib.parse import urlparse

from ..config import settings
from ..models import Provenance, Record, RecordKind
from .span_verify import verify_record_values
from .tables import SCHEMAS

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class LLMUnavailable(RuntimeError):
    pass


def _call(prompt: str, timeout: int = 120) -> str:
    if not settings.llm_enabled:
        raise LLMUnavailable("LLM disabled (set DPR_LLM_ENABLED=1)")
    host = urlparse(settings.llm_endpoint).hostname
    if host not in _LOCAL_HOSTS:
        raise LLMUnavailable(f"Refusing non-local LLM endpoint {host!r}; documents must stay on this machine")
    body = json.dumps({"model": settings.llm_model, "prompt": prompt, "stream": False,
                       "options": {"temperature": 0, "seed": 7}, "format": "json"}).encode()
    req = urllib.request.Request(settings.llm_endpoint, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode()).get("response", "")
    except Exception as exc:  # network / model errors downgrade gracefully
        raise LLMUnavailable(str(exc)) from exc


def _parse_json(s: str):
    m = re.search(r"[\[{].*[\]}]", s, re.S)
    return json.loads(m.group()) if m else None


def propose_column_mapping(headers: list[str], sample_rows: list[list[str]]) -> Optional[dict]:
    """Ask the model which canonical kind a table is and which column holds which field.

    Returns {"kind": str, "columns": {field: column_index}} or None.
    """
    catalogue = {s.kind.value: list(s.fields) for s in SCHEMAS}
    prompt = (
        "You map table columns to a fixed schema. Reply with JSON only: "
        '{"kind": <one of the kinds or null>, "columns": {<field>: <0-based column index>}}.\n'
        f"Kinds and fields: {json.dumps(catalogue)}\n"
        f"Headers: {json.dumps(headers)}\nFirst rows: {json.dumps(sample_rows[:3])}\n"
        "Use only fields listed for the chosen kind. If unsure, return kind null."
    )
    try:
        out = _parse_json(_call(prompt))
    except (LLMUnavailable, json.JSONDecodeError):
        return None
    if not isinstance(out, dict) or out.get("kind") not in catalogue:
        return None
    cols = {k: int(v) for k, v in (out.get("columns") or {}).items()
            if k in catalogue[out["kind"]] and isinstance(v, (int, str)) and str(v).isdigit()
            and int(v) < len(headers)}
    return {"kind": out["kind"], "columns": cols} if cols else None


NARRATIVE_KINDS = {
    "structure_summary": ["type", "stated_count"],
    "lane_statement": ["position", "length_m", "lanes", "from_m", "to_m"],
    "traffic_survey": ["start_date", "end_date", "averaging_basis_days", "location"],
    "clearance": ["name"],
    "land_use": ["category", "stated_length_m"],
    "named_place": ["name", "design_ch_m"],
}


def propose_narrative_facts(text: str, page: int, doc_id: Optional[str], doc_name: Optional[str]) -> tuple[list[Record], list[dict]]:
    """Return (verified records, rejected proposals)."""
    prompt = (
        "Extract facts from the DPR text below. Reply with a JSON list of objects "
        '{"kind": ..., "data": {...}, "quote": <exact sentence copied from the text>}. '
        f"Allowed kinds and fields: {json.dumps(NARRATIVE_KINDS)}. "
        "Copy numbers exactly as written. Do not infer or compute anything.\n\nTEXT:\n" + text[:6000]
    )
    try:
        items = _parse_json(_call(prompt)) or []
    except (LLMUnavailable, json.JSONDecodeError):
        return [], []
    if isinstance(items, dict):
        items = [items]
    accepted, rejected = [], []
    for it in items:
        kind, data, quote = it.get("kind"), it.get("data") or {}, it.get("quote") or ""
        if kind not in NARRATIVE_KINDS or not isinstance(data, dict):
            rejected.append({"item": it, "reason": "unknown kind"})
            continue
        data = {k: v for k, v in data.items() if k in NARRATIVE_KINDS[kind]}
        q_start = text.find(quote) if quote else -1
        if q_start < 0:
            rejected.append({"item": it, "reason": "quote not found in source"})
            continue
        verified, spans, bad = verify_record_values(data, quote, skip={"position", "lanes", "category", "type"})
        if bad or not verified:
            rejected.append({"item": it, "reason": f"values not in source span: {bad}"})
            continue
        p = Provenance(document_id=doc_id, document_name=doc_name, page=page, raw_text=quote,
                       char_span=[q_start, q_start + len(quote)], method="llm", confidence=0.8)
        verified["source"] = "llm"
        accepted.append(Record(kind=RecordKind(kind), data=verified, provenance=p, confidence=0.8))
    return accepted, rejected
