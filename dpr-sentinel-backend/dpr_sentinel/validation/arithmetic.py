"""Module B - arithmetic and internal consistency.

Totals are recomputed from their rows. Differences are compared with a
tolerance that reflects how the numbers were produced: a total of rounded
averages can legitimately differ by up to half a unit per addend, while a sum
of measured lengths should be exact. Differences inside the tolerance are
still reported, as Advisory, so the officer sees them.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from ..models import Category, Evidence, Finding, RecordKind
from ..normalization.chainage import format_chainage
from .context import ValidationContext

C = Category.ARITHMETIC


def _resolution(values) -> float:
    """Smallest unit used in a list of numbers (1 for integers, 0.01 for '12.34')."""
    exp = 0
    for v in values:
        if v is None:
            continue
        d = Decimal(str(v)).normalize()
        exp = min(exp, d.as_tuple().exponent if isinstance(d.as_tuple().exponent, int) else 0)
    return float(Decimal(1).scaleb(exp))


def _tolerance(ctx: ValidationContext, subject: str, addends: list, total) -> float:
    totals = ctx.tolerances.get("totals", {}) or {}
    cfg = totals.get(subject) or totals.get("default") or {}
    mode = cfg.get("mode", "exact")
    if mode == "absolute":
        return float(cfg.get("value", 0))
    if mode == "relative":
        return abs(float(total)) * float(cfg.get("value", 0))
    if mode == "rounding":   # each addend may carry up to half a unit of rounding
        return 0.5 * len(addends) * _resolution(addends + [total]) + 1e-9
    return 0.5 * _resolution([total]) + 1e-9      # exact: only the total's own rounding


def _len_finding(check_id, subject, rec, stated, computed, tol, what, frm, to):
    diff = abs(stated - computed)
    return Finding(
        check_id=check_id, category=C, passed=diff <= tol, subject=subject, template="length_vs_chainage",
        params={"what": what, "from": format_chainage(frm), "to": format_chainage(to), "stated": stated,
                "computed": computed, "diff": round(diff, 3)},
        evidence=[Evidence.from_record("Stated length (m)", stated, rec, "stated_length_m"),
                  Evidence.from_record("From", format_chainage(frm), rec, None),
                  Evidence(label="Chainage difference (m)", value=computed)],
        magnitude={"abs_diff": diff, "rel_diff": diff / computed if computed else 1.0, "within_tolerance": False})


def section_lengths(ctx: ValidationContext) -> list[Finding]:
    out = []
    tol_m = float(ctx.tol("length_tolerance_m", 1.0))
    for kind, frm_f, to_f, label in [
        (RecordKind.SECTION, "existing_from_m", "existing_to_m", "section (existing)"),
        (RecordKind.SECTION, "design_from_m", "design_to_m", "section (design)"),
        (RecordKind.DESIGN_SPEED_SECTION, "from_m", "to_m", "design-speed section"),
        (RecordKind.LAND_USE, "from_m", "to_m", "land-use segment"),
        (RecordKind.TCS_REFERENCE, "design_from_m", "design_to_m", "TCS stretch"),
    ]:
        for r in ctx.of(kind):
            a, b, stated = r.get(frm_f), r.get(to_f), r.get("stated_length_m")
            if a is None or b is None or stated is None:
                continue
            if frm_f in r.get("_derived", []) or to_f in r.get("_derived", []):
                continue
            # a section stated on one axis only is checked on that axis
            if kind == RecordKind.SECTION and r.get("length_axis") and r.get("length_axis") not in frm_f:
                continue
            computed = abs(b - a)
            tol = max(tol_m, 0.5 * _resolution([stated]))
            f = _len_finding("ARITH.LENGTH_VS_CHAINAGE", f"{kind.value}:{frm_f}:{a}-{b}", r, stated, computed, tol,
                             f"{label} {r.get('section_id') or r.get('category') or r.get('tcs_id') or ''}".strip(), a, b)
            out.append(f)
    return out


def section_contiguity(ctx: ValidationContext) -> list[Finding]:
    out = []
    gap_tol = float(ctx.tol("contiguity_tolerance_m", 0))
    for frm_f, to_f, axis in [("existing_from_m", "existing_to_m", "existing"), ("design_from_m", "design_to_m", "design")]:
        secs = sorted([s for s in ctx.of(RecordKind.SECTION) if s.get(frm_f) is not None and s.get(to_f) is not None
                       and frm_f not in s.get("_derived", [])], key=lambda s: s.get(frm_f))
        for a, b in zip(secs, secs[1:]):
            gap = b.get(frm_f) - a.get(to_f)
            out.append(Finding(
                check_id="ARITH.SECTION_CONTIGUITY", category=C, passed=abs(gap) <= gap_tol,
                subject=f"{axis}:{a.get(to_f)}:{b.get(frm_f)}", template="contiguity",
                params={"axis": axis, "end": format_chainage(a.get(to_f)), "start": format_chainage(b.get(frm_f)),
                        "kind": "gap" if gap > 0 else "overlap", "gap": abs(gap)},
                evidence=[Evidence.from_record("Section ends", format_chainage(a.get(to_f)), a, to_f),
                          Evidence.from_record("Next section starts", format_chainage(b.get(frm_f)), b, frm_f)],
                magnitude={"abs_diff": abs(gap)}))
    return out


_SUBJECT_KIND = {
    "design_speed_section.stated_length_m": (RecordKind.DESIGN_SPEED_SECTION, "stated_length_m"),
    "section.stated_length_m": (RecordKind.SECTION, "stated_length_m"),
    "district_split.stated_length_m": (RecordKind.DISTRICT_SPLIT, "stated_length_m"),
    "land_use.stated_length_m": (RecordKind.LAND_USE, "stated_length_m"),
    "traffic_count.vehicles_total": (RecordKind.TRAFFIC_COUNT, "vehicles_total"),
    "traffic_count.pcu_total": (RecordKind.TRAFFIC_COUNT, "pcu_total"),
    "tcs_reference.stated_length_m": (RecordKind.TCS_REFERENCE, "stated_length_m"),
    "structure_summary.stated_count": (RecordKind.STRUCTURE_SUMMARY, "stated_count"),
}


def stated_totals(ctx: ValidationContext) -> list[Finding]:
    """Recompute every 'Total' row from the rows of the same table."""
    out = []
    for t in ctx.of(RecordKind.STATED_TOTAL):
        subj, stated = t.get("subject"), t.get("value")
        if subj not in _SUBJECT_KIND or stated is None:
            continue
        kind, fld = _SUBJECT_KIND[subj]
        scope = t.get("scope") or t.provenance.table
        flt = t.get("filter")
        if flt:      # explicit row filter, e.g. {"restricted": true}
            rows = [r for r in ctx.of(kind) if r.get(fld) is not None
                    and all(r.get(k) == v for k, v in flt.items())]
        else:        # rows of the same table as the total row
            rows = [r for r in ctx.of(kind) if r.get(fld) is not None
                    and (scope is None or r.provenance.table == scope)]
        if not rows:
            continue
        addends = [r.get(fld) for r in rows]
        computed = round(sum(addends), 6)
        diff = abs(stated - computed)
        tol = _tolerance(ctx, subj, addends, stated)
        out.append(Finding(
            check_id="ARITH.STATED_TOTAL", category=C, passed=diff == 0, subject=f"{subj}@{scope}",
            template="stated_total",
            params={"what": t.get("label") or subj.replace("_", " ").replace(".", " - "), "stated": stated,
                    "computed": computed, "n": len(rows), "diff": round(diff, 6), "scope": scope},
            evidence=[Evidence.from_record("Stated total", stated, t, "value"),
                      Evidence(label=f"Sum of {len(rows)} rows", value=computed,
                               document=rows[0].provenance.document_name, page=rows[0].provenance.page,
                               table=rows[0].provenance.table)],
            magnitude={"abs_diff": diff, "rel_diff": diff / abs(stated) if stated else 1.0,
                       "within_tolerance": diff <= tol, "tolerance": tol}))
    return out


def traffic_row_totals(ctx: ValidationContext) -> list[Finding]:
    """Per-location vehicle totals vs the sum of their category counts."""
    out = []
    for r in ctx.of(RecordKind.TRAFFIC_COUNT):
        cats, stated = r.get("categories") or {}, r.get("vehicles_total")
        if not cats or stated is None:
            continue
        addends = [v for v in cats.values() if isinstance(v, (int, float))]
        computed = round(sum(addends), 6)
        diff = abs(stated - computed)
        tol = _tolerance(ctx, "traffic_count.vehicles_total", addends, stated)
        label = f"{r.get('location') or '?'}{' (' + r.get('period') + ')' if r.get('period') else ''}"
        out.append(Finding(
            check_id="ARITH.TRAFFIC_ROW_TOTAL", category=C, passed=diff == 0,
            subject=f"{r.get('location')}|{r.get('period')}|{r.get('direction')}", template="traffic_total",
            params={"location": label, "stated": stated, "computed": computed, "n": len(addends), "diff": diff},
            evidence=[Evidence.from_record("Stated total vehicles", stated, r, "vehicles_total"),
                      Evidence(label=f"Sum of {len(addends)} vehicle categories", value=computed)],
            magnitude={"abs_diff": diff, "rel_diff": diff / stated if stated else 1.0,
                       "within_tolerance": diff <= tol, "tolerance": tol}))
    return out


def district_split(ctx: ValidationContext) -> list[Finding]:
    """District-wise lengths must add up to the project length."""
    parts = ctx.of(RecordKind.DISTRICT_SPLIT)
    p = ctx.project()
    total = p.get("stated_length_m") if p else None
    if total is None:
        start, end = ctx.project_limits()
        total = (end - start) if start is not None else None
    if not parts or total is None:
        return []
    addends = [r.get("stated_length_m") for r in parts if r.get("stated_length_m") is not None]
    computed = sum(addends)
    diff = abs(total - computed)
    tol = max(float(ctx.tol("length_tolerance_m", 1.0)), 0.5 * len(addends) * _resolution(addends))
    return [Finding(
        check_id="ARITH.DISTRICT_SPLIT", category=C, passed=diff <= tol, subject="district_split",
        template="district_split", params={"total": total, "computed": computed, "n": len(addends), "diff": diff},
        evidence=[Evidence.from_record("Project length (m)", total, p, "stated_length_m"),
                  Evidence(label=f"Sum of {len(addends)} district lengths", value=computed,
                           document=parts[0].provenance.document_name, page=parts[0].provenance.page)],
        magnitude={"abs_diff": diff, "rel_diff": diff / total if total else 1.0, "within_tolerance": False})]


def protected_segment_lengths(ctx: ValidationContext) -> list[Finding]:
    """A protected-area length stated in text vs the sum of the mapped segments of that category."""
    out = []
    by_cat = defaultdict(list)
    for r in ctx.of(RecordKind.LAND_USE):
        if r.get("from_m") is not None and r.get("to_m") is not None:
            by_cat[r.get("category")].append(r)
    for st in ctx.of(RecordKind.LAND_USE):
        if st.get("source") != "text" or st.get("stated_length_m") is None:
            continue
        segs = by_cat.get(st.get("category"), [])
        if not segs:
            continue
        computed = sum(abs(s.get("to_m") - s.get("from_m")) for s in segs)
        diff = abs(st.get("stated_length_m") - computed)
        tol = max(float(ctx.tol("length_tolerance_m", 1.0)), 0.5 * _resolution([st.get("stated_length_m") / 1000]) * 1000)
        out.append(Finding(
            check_id="ARITH.PROTECTED_SEGMENTS", category=C, passed=diff <= tol,
            subject=f"{st.get('category')}", template="protected_segments",
            params={"category": st.get("category").replace("_", " "), "stated": st.get("stated_length_m"),
                    "computed": computed, "n": len(segs), "diff": diff},
            evidence=[Evidence.from_record("Length stated in text (m)", st.get("stated_length_m"), st),
                      Evidence(label=f"Sum of {len(segs)} mapped segments (m)", value=computed)],
            magnitude={"abs_diff": diff, "rel_diff": diff / computed if computed else 1.0, "within_tolerance": False}))
    return out


CHECKS = [section_lengths, section_contiguity, stated_totals, traffic_row_totals, district_split,
          protected_segment_lengths]
