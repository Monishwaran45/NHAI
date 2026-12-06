"""Map raw tables onto canonical record kinds by header matching.

Each table schema lists, per canonical field, the header phrases that identify
its column and a parser. The schema with the most matched fields (and all of
its required fields) wins. Rows whose label cell says "Total" are emitted as
``stated_total`` records so arithmetic checks can recompute them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from ..ingestion.types import TableContent
from ..models import Provenance, Record, RecordKind
from ..normalization.chainage import parse_chainage
from ..normalization.entities import fold, normalize_structure_type


# ------------------------------------------------------------------ parsers
def p_str(text: str, header: str) -> Optional[str]:
    t = " ".join(text.split())
    return t or None


def p_float(text: str, header: str) -> Optional[float]:
    t = text.replace(",", "").strip()
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    return float(m.group()) if m else None


def p_int(text: str, header: str) -> Optional[int]:
    v = p_float(text, header)
    return int(round(v)) if v is not None else None


def p_chainage(text: str, header: str) -> Optional[int]:
    return parse_chainage(text) if text and text.strip() else None


def p_length_m(text: str, header: str) -> Optional[float]:
    v = p_float(text, header)
    if v is None:
        return None
    h = fold(header)
    if re.search(r"\bkm\b|\bkms\b|in km", h):
        return round(v * 1000, 3)
    return v


def p_lanes(text: str, header: str) -> Optional[str]:
    return normalize_lane_config(text)


def p_structure_type(text: str, header: str) -> Optional[str]:
    return normalize_structure_type(text) or p_str(text, header)


_LANE_WORDS = {"single": 1, "intermediate": 1.5, "two": 2, "four": 4, "six": 6, "eight": 8,
               "1": 1, "2": 2, "4": 4, "6": 6, "8": 8}


def normalize_lane_config(text: Optional[str]) -> Optional[str]:
    """'2-Lane with 1.5m paved shoulder' -> '2L+PS'; 'Four lane divided' -> '4L'."""
    if not text:
        return None
    t = fold(text)
    m = re.search(r"\b(single|intermediate|two|four|six|eight|1|2|4|6|8)\s*l(?:ane)?\b", t)
    if not m:
        return None
    lanes = _LANE_WORDS[m.group(1)]
    out = f"{int(lanes) if float(lanes).is_integer() else lanes}L"
    if "paved shoulder" in t or re.search(r"\bps\b", t):
        out += "+PS"
    return out


# ------------------------------------------------------------------ schemas
@dataclass
class FieldSpec:
    synonyms: list[str]
    parser: Callable[[str, str], object] = p_str


@dataclass
class TableSchema:
    kind: RecordKind
    fields: dict[str, FieldSpec]
    required: list[str]
    min_score: int = 2
    extra_numeric_as: Optional[str] = None     # collect unmapped numeric columns into this dict field


SCHEMAS: list[TableSchema] = [
    TableSchema(RecordKind.STRUCTURE, {
        "structure_id": FieldSpec(["structure no", "str no", "bridge no", "culvert no", "structure id"]),
        "type": FieldSpec(["type of structure", "structure type", "type"], p_structure_type),
        "existing_ch_m": FieldSpec(["existing chainage", "existing ch", "exist ch"], p_chainage),
        "design_ch_m": FieldSpec(["design chainage", "proposed chainage", "design ch", "proposed ch"], p_chainage),
        "span_arrangement": FieldSpec(["span arrangement", "span arr", "no x span", "spans"]),
        "total_length_m": FieldSpec(["total length", "overall length", "length of structure", "length m"], p_length_m),
        "deck_width_m": FieldSpec(["deck width", "width of deck", "overall width"], p_float),
        "name": FieldSpec(["name of river", "river nalla", "name of stream", "river name"]),
    }, required=["type"], min_score=3),
    TableSchema(RecordKind.STRUCTURE_SUMMARY, {
        "type": FieldSpec(["type of structure", "structure type", "structure", "type", "item"], p_structure_type),
        "stated_count": FieldSpec(["number", "nos", "no of structures", "count", "quantity"], p_int),
    }, required=["type", "stated_count"], min_score=2),
    TableSchema(RecordKind.SECTION, {
        "section_id": FieldSpec(["section no", "section", "stretch", "package"]),
        "existing_from_m": FieldSpec(["existing chainage from", "existing from", "existing ch from"], p_chainage),
        "existing_to_m": FieldSpec(["existing chainage to", "existing to", "existing ch to"], p_chainage),
        "design_from_m": FieldSpec(["design chainage from", "design from", "proposed chainage from"], p_chainage),
        "design_to_m": FieldSpec(["design chainage to", "design to", "proposed chainage to"], p_chainage),
        "stated_length_m": FieldSpec(["length km", "length in km", "length", "length m"], p_length_m),
        "district": FieldSpec(["district"]),
        "lane_config": FieldSpec(["lane configuration", "existing lane", "carriageway", "configuration",
                                  "no of lanes", "lanes"], p_lanes),
    }, required=[], min_score=3),
    TableSchema(RecordKind.DESIGN_SPEED_SECTION, {
        "from_m": FieldSpec(["from", "chainage from", "start chainage"], p_chainage),
        "to_m": FieldSpec(["to", "chainage to", "end chainage"], p_chainage),
        "design_speed_kmph": FieldSpec(["design speed", "speed kmph", "speed km h"], p_int),
        "stated_length_m": FieldSpec(["length m", "length", "length km"], p_length_m),
        "reason": FieldSpec(["reason", "remarks", "location"]),
    }, required=["design_speed_kmph"], min_score=3),
    TableSchema(RecordKind.HORIZONTAL_CURVE, {
        "curve_id": FieldSpec(["curve no", "hip no", "ip no", "curve"]),
        "design_ch_m": FieldSpec(["chainage", "design chainage", "ip chainage"], p_chainage),
        "radius_m": FieldSpec(["radius", "radius m"], p_float),
        "design_speed_kmph": FieldSpec(["design speed", "speed"], p_int),
    }, required=["radius_m"], min_score=2),
    TableSchema(RecordKind.TCS_REFERENCE, {
        "tcs_id": FieldSpec(["tcs", "typical cross section", "cross section type", "tcs type"]),
        "design_from_m": FieldSpec(["from", "chainage from", "design chainage from"], p_chainage),
        "design_to_m": FieldSpec(["to", "chainage to", "design chainage to"], p_chainage),
        "stated_length_m": FieldSpec(["length"], p_length_m),
    }, required=["tcs_id"], min_score=2),
    TableSchema(RecordKind.DISTRICT_SPLIT, {
        "district": FieldSpec(["district"]),
        "stated_length_m": FieldSpec(["length km", "length", "length m"], p_length_m),
        "state": FieldSpec(["state"]),
    }, required=["district", "stated_length_m"], min_score=2),
    TableSchema(RecordKind.LAND_USE, {
        "category": FieldSpec(["land use", "landuse", "category", "type of land"]),
        "from_m": FieldSpec(["from", "chainage from"], p_chainage),
        "to_m": FieldSpec(["to", "chainage to"], p_chainage),
        "stated_length_m": FieldSpec(["length km", "length", "length m"], p_length_m),
        "side": FieldSpec(["side", "lhs rhs"]),
    }, required=["category"], min_score=2),
    TableSchema(RecordKind.TRAFFIC_COUNT, {
        "location": FieldSpec(["location", "count station", "survey location", "station"]),
        "location_ch_m": FieldSpec(["chainage", "km"], p_chainage),
        "period": FieldSpec(["period", "peak hour", "time"]),
        "vehicles_total": FieldSpec(["total vehicles", "total veh", "total nos", "total number", "vehicles"], p_int),
        "pcu_total": FieldSpec(["total pcu", "pcu", "pcus"], p_float),
    }, required=["pcu_total"], min_score=2, extra_numeric_as="categories"),
]


# ------------------------------------------------------------------ header composition
def compose_header(table: TableContent) -> tuple[list[str], int]:
    """Merge a two-row header ("Existing Chainage" over "From | To") into one row.

    Returns (headers, index of first data row).
    """
    rows = table.rows
    if not rows:
        return [], 0
    top = [c.text for c in rows[0]]
    if len(rows) > 1:
        second = [c.text for c in rows[1]]
        second_is_header = (
            sum(bool(re.fullmatch(r"(from|to|start|end|km|m|nos?\.?|lhs|rhs)", fold(t))) for t in second if t) >= 2
            and not any(re.search(r"\d+\s*\+\s*\d{3}", t) for t in second)
        )
        if second_is_header:
            carried, merged = "", []
            for a, b in zip(top, second):
                carried = a or carried
                merged.append(f"{carried} {b}".strip() if b else (a or carried))
            return merged, 2
    return top, 1


def _match_columns(headers: list[str], schema: TableSchema) -> dict[str, int]:
    folded = [fold(h) for h in headers]
    candidates = []
    for fname, spec in schema.fields.items():
        for syn in spec.synonyms:
            fs = fold(syn)
            for ci, h in enumerate(folded):
                if not h:
                    continue
                # whole-phrase match; single short words must match a full token
                if re.search(rf"(?<![a-z]){re.escape(fs)}(?![a-z])", h):
                    exact = h == fs
                    candidates.append((len(fs) + (100 if exact else 0), fname, ci))
    candidates.sort(key=lambda x: (-x[0], x[1], x[2]))
    used_cols, mapping = set(), {}
    for _, fname, ci in candidates:
        if fname in mapping or ci in used_cols:
            continue
        mapping[fname] = ci
        used_cols.add(ci)
    return mapping


def detect_schema(headers: list[str], hint: Optional[RecordKind] = None) -> tuple[Optional[TableSchema], dict[str, int]]:
    best, best_map, best_score = None, {}, 0
    for schema in SCHEMAS:
        mapping = _match_columns(headers, schema)
        if any(r not in mapping for r in schema.required):
            continue
        score = len(mapping) + (5 if hint == schema.kind else 0)
        if score >= schema.min_score and score > best_score:
            best, best_map, best_score = schema, mapping, score
    return best, best_map


def _is_total_row(cells: list[str]) -> bool:
    label = " ".join(c for c in cells[:3] if c)
    return bool(re.search(r"\b(grand\s+)?total\b", label, re.I))


def table_to_records(table: TableContent, page: int, document_id: Optional[str], document_name: Optional[str],
                     method: str = "table", base_confidence: float = 1.0,
                     hint: Optional[RecordKind] = None) -> list[Record]:
    headers, start = compose_header(table)
    schema, mapping = detect_schema(headers, hint)
    if schema is None:
        return []
    table_ref = table.caption or table.table_id
    out: list[Record] = []
    for r_idx in range(start, len(table.rows)):
        row = table.rows[r_idx]
        texts = [c.text for c in row]
        if not any(texts):
            continue
        rec_prov = Provenance(document_id=document_id, document_name=document_name, page=page, table=table_ref,
                              row=r_idx, method=method, confidence=base_confidence, raw_text=" | ".join(texts))
        if _is_total_row(texts):
            for fname, ci in mapping.items():
                spec = schema.fields[fname]
                if ci < len(row) and spec.parser in (p_float, p_int, p_length_m) and row[ci].text:
                    val = spec.parser(row[ci].text, headers[ci])
                    if val is None:
                        continue
                    cell = row[ci]
                    p = rec_prov.model_copy(update={"column": headers[ci], "bbox": cell.bbox, "raw_text": cell.text})
                    out.append(Record(kind=RecordKind.STATED_TOTAL,
                                      data={"subject": f"{schema.kind.value}.{fname}", "value": val,
                                            "scope": table_ref},
                                      provenance=p, field_provenance={"value": p}, confidence=base_confidence))
            continue
        data, fprov = {}, {}
        for fname, ci in mapping.items():
            if ci >= len(row):
                continue
            cell = row[ci]
            val = schema.fields[fname].parser(cell.text, headers[ci]) if cell.text else None
            if val is not None:
                data[fname] = val
                fprov[fname] = rec_prov.model_copy(update={"column": headers[ci], "bbox": cell.bbox,
                                                           "raw_text": cell.text})
        if schema.extra_numeric_as:
            extra = {}
            for ci, h in enumerate(headers):
                if ci in mapping.values() or ci >= len(row) or not h:
                    continue
                v = p_float(row[ci].text, h) if row[ci].text else None
                if v is not None and re.fullmatch(r"-?[\d,]+(\.\d+)?", row[ci].text.strip()):
                    extra[h.strip()] = v
            if extra:
                data[schema.extra_numeric_as] = extra
        # a data row must carry at least the required fields and two values overall
        if len(data) < 2 or any(rq not in data for rq in schema.required):
            continue
        out.append(Record(kind=schema.kind, data=data, provenance=rec_prov, field_provenance=fprov,
                          confidence=base_confidence))
    return out
