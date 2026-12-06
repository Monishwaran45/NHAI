"""Module D - completeness: expected items vs items present."""
from __future__ import annotations

import re
from collections import defaultdict

from ..models import Category, Evidence, Finding, RecordKind
from .context import ValidationContext

C = Category.COMPLETENESS


def _split_id(value: str):
    m = re.fullmatch(r"\s*([A-Za-z][A-Za-z\- ]*?)[\s\-]*(\d+)([A-Za-z]?)\s*", str(value))
    return (m.group(1).upper().replace(" ", ""), int(m.group(2)), m.group(3)) if m else None


def numbered_sequences(ctx: ValidationContext) -> list[Finding]:
    """Gaps in numbered series (TCS-1..TCS-12 without TCS-9; MNB-1..MNB-21 without MNB-7)."""
    families = ctx.tol("numbered_sequences", None) or [
        {"kind": "tcs_index", "field": "tcs_id", "label": "typical cross section"},
        {"kind": "structure", "field": "structure_id", "label": "structure"},
    ]
    out = []
    for fam in families:
        recs = ctx.of(RecordKind(fam["kind"]))
        groups: dict[str, dict[int, object]] = defaultdict(dict)
        for r in recs:
            parsed = _split_id(r.get(fam["field"])) if r.get(fam["field"]) else None
            if parsed:
                groups[parsed[0]].setdefault(parsed[1], r)
        for prefix, nums in groups.items():
            if len(nums) < 3:
                continue
            lo, hi = min(nums), max(nums)
            gaps = [n for n in range(lo, hi + 1) if n not in nums]
            first = nums[lo]
            sep = "-" if "-" in str(first.get(fam["field"])) else ""
            out.append(Finding(
                check_id="COMPL.NUMBERED_SEQUENCE", category=C, passed=not gaps,
                subject=f"{fam['kind']}:{prefix}", template="numbered_sequence",
                params={"label": fam["label"], "missing": ", ".join(f"{prefix}{sep}{g}" for g in gaps),
                        "lo": f"{prefix}{sep}{lo}", "hi": f"{prefix}{sep}{hi}", "n_missing": len(gaps)},
                evidence=[Evidence.from_record("Listed", f"{prefix}{sep}{lo} to {prefix}{sep}{hi} "
                                                         f"({len(nums)} entries)", first),
                          Evidence(label="Missing numbers", value=[f"{prefix}{sep}{g}" for g in gaps])],
                magnitude={"abs_diff": len(gaps)}))
    return out


def structure_types_have_rows(ctx: ValidationContext) -> list[Finding]:
    """A structure type counted in a summary must have rows in the schedule."""
    rows = ctx.of(RecordKind.STRUCTURE)
    if not rows:
        return []
    present = {r.get("type") for r in rows}
    out, seen = [], set()
    for s in ctx.of(RecordKind.STRUCTURE_SUMMARY):
        t = s.get("type")
        if not t or t in seen or (s.get("stated_count") or 0) == 0:
            continue
        seen.add(t)
        out.append(Finding(
            check_id="COMPL.STRUCTURE_TYPE_ROWS", category=C, passed=t in present, subject=t,
            template="structure_type_rows", params={"type": t.replace("_", " "), "stated": s.get("stated_count")},
            evidence=[Evidence.from_record("Stated count", s.get("stated_count"), s, "stated_count")]))
    return out


def expected_documents(ctx: ValidationContext) -> list[Finding]:
    """Each validation area needs its source records; say which ones are absent."""
    expected = ctx.tol("expected_record_kinds", None) or {
        "structure": "structure schedule", "section": "project section table",
        "traffic_count": "traffic count tables", "tcs_index": "typical cross-section index",
    }
    out = []
    for kind, label in expected.items():
        n = len(ctx.of(RecordKind(kind)))
        out.append(Finding(check_id="COMPL.SOURCE_PRESENT", category=C, passed=n > 0, subject=kind,
                           template="source_present", params={"label": label, "n": n}))
    return out


CHECKS = [numbered_sequences, structure_types_have_rows, expected_documents]
