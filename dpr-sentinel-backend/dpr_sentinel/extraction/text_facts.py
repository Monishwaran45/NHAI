"""Extraction of facts stated in narrative text (report chapters).

Deterministic patterns for the statements that the validation modules need:
structure counts, lane configuration statements, survey periods and
averaging bases, clearances mentioned, protected land-use segments, named
places with chainages and TCS index entries. Every record keeps the exact
character span it came from.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Iterable, Optional

from ..models import Provenance, Record, RecordKind
from ..normalization.chainage import parse_chainage
from ..normalization.entities import normalize_structure_type

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"], start=1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
            "ten": 10, "fourteen": 14, "twenty": 20}

CH = r"(?i:ch\.?|km\.?|chainage)?\s*(\d{1,4}\s*[+/]\s*\d{3}(?:\.\d+)?)"

STRUCT_WORDS = (r"major\s+bridges?|minor\s+bridges?|box\s+culverts?|slab\s+culverts?|pipe\s+culverts?|"
                r"syphons?|siphons?|ROBs?|VUPs?|PUPs?|flyovers?")
RE_STRUCT_COUNT = re.compile(rf"\b(\d{{1,4}}|{'|'.join(WORD_NUM)})[ \t]*(?:nos\.?|numbers?|no\.)?[ \t]*(?:of[ \t]+)?({STRUCT_WORDS})\b",
                             re.I)
RE_LANE_LAST = re.compile(
    r"(?P<pos>last|first|initial|final)\s+(?P<len>\d+(?:\.\d+)?)\s*(?P<unit>km|m)\b[^.]{0,160}?"
    r"(?P<lanes>single|intermediate|two|four|six|eight|[12468])[\s-]*lan(?:e|ed|ing)", re.I)
RE_LANE_RANGE = re.compile(
    rf"(?:from\s+)?{CH}\s*(?:to|-|–)\s*{CH}[^.]{{0,120}}?"
    r"(?P<lanes>single|intermediate|two|four|six|eight|[12468])[\s-]*lan(?:e|ed|ing)", re.I)
RE_DATE_RANGE = re.compile(
    r"(\d{1,2})(?:st|nd|rd|th)?\s*(?:([A-Za-z]{3,9})\.?\s*,?\s*(\d{4})?\s*)?(?:to|till|until|–|-)\s*"
    r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?\s*,?\s*(\d{4})", re.I)
RE_AVG = re.compile(r"\b(\d{1,2}|seven|three|fourteen|one)[\s-]*days?\s+(?:average|avg\.?|ADT|count)", re.I)
RE_CLEARANCE = re.compile(
    r"\b(forest\s+clearance|wildlife\s+clearance|NBWL|SBWL|national\s+board\s+for\s+wild\s*life|"
    r"environment(?:al)?\s+clearance|CRZ\s+clearance|eco[\s-]*sensitive\s+zone\s+clearance|"
    r"stage[\s-]*(?:I|II|1|2)\s+forest\s+clearance|tree\s+felling\s+permission)", re.I)
RE_PROTECTED = re.compile(
    r"(\d+(?:\.\d+)?)\s*(km|m)\b[^.]{0,120}?\b(wildlife\s+sanctuary|national\s+park|tiger\s+reserve|"
    r"reserved?\s+forest|protected\s+forest|eco[\s-]*sensitive\s+zone)", re.I)
RE_PLACE_AT = re.compile(
    rf"\b([A-Z][a-zA-Z]+(?:\s+(?:[A-Z][a-zA-Z]+|Chokdi|Chowkdi|Junction|Jn\.?|Bypass|Village|Crossing)){{0,3}})"
    rf"\s*(?:\(|,)?\s*(?:at|@|near)\s+{CH}", re.M)
RE_TCS = re.compile(r"\bTCS[\s-]*(\d{1,2}[A-Z]?)\b")


def _prov(doc_id, doc_name, page, text, start, end, conf=1.0) -> Provenance:
    return Provenance(document_id=doc_id, document_name=doc_name, page=page, raw_text=text[start:end],
                      char_span=[start, end], method="text", confidence=conf)


def _num(tok: str) -> Optional[int]:
    tok = tok.lower()
    return int(tok) if tok.isdigit() else WORD_NUM.get(tok)


def _lanes(tok: str) -> str:
    return {"single": "1L", "intermediate": "1.5L", "two": "2L", "four": "4L", "six": "6L", "eight": "8L"}.get(
        tok.lower(), f"{tok}L")


def extract_text_facts(text: str, page: int, doc_id: Optional[str], doc_name: Optional[str],
                       doc_class: str = "other", conf: float = 1.0) -> list[Record]:
    out: list[Record] = []
    if not text:
        return out

    for m in RE_STRUCT_COUNT.finditer(text):
        n, stype = _num(m.group(1)), normalize_structure_type(m.group(2))
        if n is None or stype is None:
            continue
        # skip "1 minor bridge at Ch ..." style mentions of a single structure in a list
        tail = text[m.end():m.end() + 25].lower()
        if n == 1 and re.match(r"\s*(at|@|near)\b", tail):
            continue
        p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
        out.append(Record(kind=RecordKind.STRUCTURE_SUMMARY, data={"type": stype, "stated_count": n, "source": "text"},
                          provenance=p, field_provenance={"stated_count": p}, confidence=conf))

    for m in RE_LANE_LAST.finditer(text):
        length = float(m.group("len")) * (1000 if m.group("unit").lower() == "km" else 1)
        seg = text[m.start():m.end()]
        p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
        out.append(Record(kind=RecordKind.LANE_STATEMENT, data={
            "position": m.group("pos").lower().replace("final", "last").replace("initial", "first"),
            "length_m": length, "lanes": _lanes(m.group("lanes")),
            "existing": bool(re.search(r"\b(existing|already|at present|presently)\b", seg, re.I)),
            "source": "text"}, provenance=p, confidence=conf))

    for m in RE_LANE_RANGE.finditer(text):
        a, b = parse_chainage(m.group(1)), parse_chainage(m.group(2))
        if a is None or b is None:
            continue
        seg = text[m.start():m.end()]
        p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
        out.append(Record(kind=RecordKind.LANE_STATEMENT, data={
            "from_m": min(a, b), "to_m": max(a, b), "length_m": abs(b - a), "lanes": _lanes(m.group("lanes")),
            "existing": bool(re.search(r"\b(existing|already|at present|presently)\b", seg, re.I)),
            "source": "text"}, provenance=p, confidence=conf))

    avg = RE_AVG.search(text)
    for m in RE_DATE_RANGE.finditer(text):
        d1, mon1, y1, d2, mon2, y2 = m.groups()
        mon2_i = MONTHS.get(mon2.lower()[:3]) if mon2 else None
        mon1_i = MONTHS.get(mon1.lower()[:3]) if mon1 else mon2_i
        if not mon2_i or not mon1_i:
            continue
        try:
            start = date(int(y1 or y2), mon1_i, int(d1))
            end = date(int(y2), mon2_i, int(d2))
        except ValueError:
            continue
        if not (0 <= (end - start).days <= 60):
            continue
        window = text[max(0, m.start() - 300): m.end() + 300]
        if not re.search(r"survey|count|traffic", window, re.I):
            continue
        data = {"start_date": start.isoformat(), "end_date": end.isoformat(), "source": "text"}
        fprov = {}
        if avg:
            data["averaging_basis_days"] = _num(avg.group(1))
            fprov["averaging_basis_days"] = _prov(doc_id, doc_name, page, text, avg.start(), avg.end(), conf)
        p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
        fprov["start_date"] = fprov["end_date"] = p
        out.append(Record(kind=RecordKind.TRAFFIC_SURVEY, data=data, provenance=p, field_provenance=fprov,
                          confidence=conf))

    seen = set()
    for m in RE_CLEARANCE.finditer(text):
        name = canonical_clearance(m.group(1))
        if name in seen:
            continue
        seen.add(name)
        p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
        out.append(Record(kind=RecordKind.CLEARANCE, data={"name": name, "source": "text"}, provenance=p,
                          confidence=conf))

    for m in RE_PROTECTED.finditer(text):
        length = float(m.group(1)) * (1000 if m.group(2).lower() == "km" else 1)
        p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
        out.append(Record(kind=RecordKind.LAND_USE, data={
            "category": canonical_land_use(m.group(3)), "stated_length_m": length, "source": "text"},
            provenance=p, confidence=conf))

    for m in RE_PLACE_AT.finditer(text):
        ch = parse_chainage(m.group(2))
        if ch is None:
            continue
        p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
        approx = bool(re.search(r"\bnear\s*$", text[max(0, m.start() - 8):m.start()], re.I))
        out.append(Record(kind=RecordKind.NAMED_PLACE, data={"name": m.group(1).strip(), "design_ch_m": ch,
                                                             "approximate": approx, "source": "text"},
                          provenance=p, confidence=conf))

    if doc_class == "tcs":
        seen_tcs = set()
        for m in RE_TCS.finditer(text):
            tid = f"TCS-{m.group(1)}"
            if tid in seen_tcs:
                continue
            seen_tcs.add(tid)
            p = _prov(doc_id, doc_name, page, text, m.start(), m.end(), conf)
            out.append(Record(kind=RecordKind.TCS_INDEX, data={"tcs_id": tid}, provenance=p, confidence=conf))
    return out


def canonical_clearance(text: str) -> str:
    t = re.sub(r"\s+", " ", text.lower())
    if "forest" in t or "tree felling" in t:
        return "Forest Clearance"
    if "wild" in t or "nbwl" in t or "sbwl" in t:
        return "Wildlife Clearance"
    if "environment" in t:
        return "Environmental Clearance"
    if "crz" in t:
        return "CRZ Clearance"
    if "eco" in t:
        return "ESZ Clearance"
    return text.strip().title()


def canonical_land_use(text: str) -> str:
    t = re.sub(r"[\s-]+", " ", text.lower())
    for key, canon in [("sanctuary", "wildlife_sanctuary"), ("national park", "national_park"),
                       ("tiger", "tiger_reserve"), ("reserve", "reserved_forest"), ("protected", "protected_forest"),
                       ("eco", "eco_sensitive_zone"), ("forest", "forest"), ("agri", "agricultural"),
                       ("built", "built_up"), ("urban", "built_up"), ("barren", "barren")]:
        if key in t:
            return canon
    return t.replace(" ", "_")


def extract_from_pages(pages: Iterable, doc_id: Optional[str], doc_name: Optional[str], doc_class: str) -> list[Record]:
    out = []
    for pc in pages:
        conf = pc.ocr_confidence if pc.ocr and pc.ocr_confidence is not None else 1.0
        text = pc.narrative_text if pc.narrative_text is not None else pc.text
        out.extend(extract_text_facts(text, pc.page, doc_id, doc_name, doc_class, conf))
    return out
