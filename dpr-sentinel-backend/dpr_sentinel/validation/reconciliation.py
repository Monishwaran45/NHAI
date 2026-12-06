"""Module A - cross-document reconciliation: the same fact wherever it appears."""
from __future__ import annotations

from collections import Counter, defaultdict

from ..models import Category, Evidence, Finding, RecordKind
from ..normalization.chainage import format_chainage
from ..normalization.entities import core_name
from .context import ValidationContext

C = Category.CROSS_DOCUMENT


def _where(rec) -> str:
    p = rec.provenance
    return f"{p.document_name or p.document_id or 'doc'}:p{p.page if p.page is not None else '?'}"


def structure_counts(ctx: ValidationContext) -> list[Finding]:
    """Stated structure counts (summary tables, text) vs rows in the structure schedule."""
    rows = ctx.of(RecordKind.STRUCTURE)
    counts = Counter(r.get("type") for r in rows if r.get("type"))
    rows_by_type = defaultdict(list)
    for r in rows:
        rows_by_type[r.get("type")].append(r)
    out = []
    for s in ctx.of(RecordKind.STRUCTURE_SUMMARY):
        stype, stated = s.get("type"), s.get("stated_count")
        if stype is None or stated is None:
            continue
        actual = counts.get(stype, 0)
        if actual == 0 and not rows:
            continue  # no schedule ingested: nothing to reconcile against (completeness reports it)
        ev = [Evidence.from_record("Stated count", stated, s, "stated_count"),
              Evidence(label="Rows in structure schedule", value=actual,
                       document=rows_by_type[stype][0].provenance.document_name if rows_by_type[stype] else None,
                       page=rows_by_type[stype][0].provenance.page if rows_by_type[stype] else None,
                       table=rows_by_type[stype][0].provenance.table if rows_by_type[stype] else None)]
        out.append(Finding(
            check_id="RECON.STRUCTURE_COUNT", category=C, passed=(stated == actual),
            subject=f"{stype}@{_where(s)}", template="structure_count",
            params={"type": stype.replace("_", " "), "stated": stated, "actual": actual},
            evidence=ev, magnitude={"abs_diff": abs(stated - actual)}))
    return out


def _lane_core(cfg: str | None) -> str | None:
    return cfg.split("+")[0] if cfg else None


def lane_configuration(ctx: ValidationContext) -> list[Finding]:
    """Lane configuration stated in text vs the section table for the same stretch."""
    secs = [s for s in ctx.of(RecordKind.SECTION) if s.get("design_from_m") is not None and s.get("design_to_m") is not None]
    if not secs:
        return []
    start, end = ctx.project_limits()
    out = []
    for st in ctx.of(RecordKind.LANE_STATEMENT):
        if st.get("from_m") is not None:
            a, b = st.get("from_m"), st.get("to_m")
        elif st.get("position") == "last" and end is not None:
            a, b = end - st.get("length_m", 0), end
        elif st.get("position") == "first" and start is not None:
            a, b = start, start + st.get("length_m", 0)
        else:
            continue
        overlapping = [s for s in secs if s.get("design_from_m") < b and s.get("design_to_m") > a and s.get("lane_config")]
        for s in overlapping:
            stated, tabled = st.get("lanes"), s.get("lane_config")
            ok = _lane_core(stated) == _lane_core(tabled)
            out.append(Finding(
                check_id="RECON.LANE_CONFIG", category=C, passed=ok,
                subject=f"{format_chainage(a)}-{format_chainage(b)}|{s.get('section_id') or format_chainage(s.get('design_from_m'))}",
                template="lane_config",
                params={"from": format_chainage(a), "to": format_chainage(b), "length_km": f"{(b - a) / 1000:.3f}",
                        "text_cfg": stated, "table_cfg": tabled,
                        "text_quote": st.provenance.raw_text},
                evidence=[Evidence.from_record("Text statement", stated, st),
                          Evidence.from_record("Section table", tabled, s, "lane_config")]))
    return out


def chainage_within_limits(ctx: ValidationContext) -> list[Finding]:
    start, end = ctx.project_limits()
    if start is None:
        return []
    slack = int(ctx.tol("chainage_limit_slack_m", 0))
    out = []
    for kind, fld in [(RecordKind.STRUCTURE, "design_ch_m"), (RecordKind.HORIZONTAL_CURVE, "design_ch_m"),
                      (RecordKind.TRAFFIC_COUNT, "location_ch_m"), (RecordKind.NAMED_PLACE, "design_ch_m")]:
        for r in ctx.of(kind):
            ch = r.get(fld)
            if ch is None:
                continue
            ok = start - slack <= ch <= end + slack
            label = r.get("structure_id") or r.get("curve_id") or r.get("location") or r.get("name") or r.id
            out.append(Finding(
                check_id="RECON.CHAINAGE_WITHIN_LIMITS", category=C, passed=ok,
                subject=f"{kind.value}:{label}:{ch}", template="chainage_limits",
                params={"what": f"{kind.value.replace('_', ' ')} {label}", "ch": format_chainage(ch),
                        "start": format_chainage(start), "end": format_chainage(end)},
                evidence=[Evidence.from_record("Chainage", format_chainage(ch), r, fld)]))
    return out


def survey_locations(ctx: ValidationContext) -> list[Finding]:
    """Survey location names vs the chainage of the named place they refer to."""
    tol = float(ctx.tol("survey_location_tolerance_m", 2000))
    anchors = {}
    for p in ctx.of(RecordKind.NAMED_PLACE):
        if p.get("approximate") or p.get("design_ch_m") is None:
            continue
        anchors.setdefault(ctx.resolver.canonical(p.get("name")), []).append(p)
    out = []
    candidates = [(r, r.get("location"), r.get("location_ch_m"))
                  for r in ctx.of(RecordKind.TRAFFIC_COUNT) + ctx.of(RecordKind.TRAFFIC_SURVEY)]
    candidates += [(p, p.get("name"), p.get("design_ch_m")) for p in ctx.of(RecordKind.NAMED_PLACE) if p.get("approximate")]
    seen = set()
    for r, name, ch in candidates:
        if not name or ch is None:
            continue
        canon = ctx.resolver.canonical(name)
        for a in anchors.get(canon, []):
            if a is r:
                continue
            key = (canon, ch, a.get("design_ch_m"))
            if key in seen:
                continue
            seen.add(key)
            dist = abs(ch - a.get("design_ch_m"))
            out.append(Finding(
                check_id="RECON.SURVEY_LOCATION", category=C, passed=dist <= tol,
                subject=f"{core_name(name)}:{ch}:{a.get('design_ch_m')}", template="survey_location",
                params={"name": name, "ch": format_chainage(ch), "anchor": a.get("name"),
                        "anchor_ch": format_chainage(a.get("design_ch_m")), "dist_km": f"{dist / 1000:.2f}",
                        "tol_km": f"{tol / 1000:.1f}"},
                evidence=[Evidence.from_record("Survey location", f"{name} at {format_chainage(ch)}", r),
                          Evidence.from_record("Named place", f"{a.get('name')} at {format_chainage(a.get('design_ch_m'))}", a)],
                magnitude={"abs_diff": dist}))
    return out


def duplicate_structures(ctx: ValidationContext) -> list[Finding]:
    tol = int(ctx.tol("duplicate_structure_tolerance_m", 20))
    rows = sorted([r for r in ctx.of(RecordKind.STRUCTURE) if r.get("design_ch_m") is not None],
                  key=lambda r: r.get("design_ch_m"))
    out = []
    for a, b in zip(rows, rows[1:]):
        if b.get("design_ch_m") - a.get("design_ch_m") <= tol:
            out.append(Finding(
                check_id="RECON.DUPLICATE_STRUCTURE", category=C, passed=False,
                subject=f"{a.get('design_ch_m')}:{b.get('design_ch_m')}", template="duplicate_structure",
                params={"a": a.get("structure_id") or a.get("type"), "b": b.get("structure_id") or b.get("type"),
                        "ch_a": format_chainage(a.get("design_ch_m")), "ch_b": format_chainage(b.get("design_ch_m"))},
                evidence=[Evidence.from_record("Structure", format_chainage(a.get("design_ch_m")), a, "design_ch_m"),
                          Evidence.from_record("Structure", format_chainage(b.get("design_ch_m")), b, "design_ch_m")]))
    if rows and not out:
        out.append(Finding(check_id="RECON.DUPLICATE_STRUCTURE", category=C, passed=True, subject="all",
                           template="duplicate_structure", params={}))
    return out


def structure_chainage_order(ctx: ValidationContext) -> list[Finding]:
    """Existing and design chainages of structures must increase together (catches swapped chainages)."""
    rows = [r for r in ctx.of(RecordKind.STRUCTURE)
            if r.get("design_ch_m") is not None and r.get("existing_ch_m") is not None
            and "design_ch_m" not in r.get("_derived", [])]
    rows.sort(key=lambda r: r.get("existing_ch_m"))
    out = []
    for prev, cur, nxt in zip(rows, rows[1:], rows[2:]):
        if not (prev.get("design_ch_m") <= cur.get("design_ch_m") <= nxt.get("design_ch_m")):
            out.append(Finding(
                check_id="RECON.STRUCTURE_ORDER", category=C, passed=False,
                subject=f"{cur.get('existing_ch_m')}:{cur.get('design_ch_m')}", template="structure_order",
                params={"id": cur.get("structure_id") or cur.get("type"),
                        "existing": format_chainage(cur.get("existing_ch_m")),
                        "design": format_chainage(cur.get("design_ch_m"))},
                evidence=[Evidence.from_record("Previous structure", format_chainage(prev.get("design_ch_m")), prev, "design_ch_m"),
                          Evidence.from_record("This structure", format_chainage(cur.get("design_ch_m")), cur, "design_ch_m"),
                          Evidence.from_record("Next structure", format_chainage(nxt.get("design_ch_m")), nxt, "design_ch_m")]))
    if len(rows) >= 3 and not out:
        out.append(Finding(check_id="RECON.STRUCTURE_ORDER", category=C, passed=True, subject="all",
                           template="structure_order", params={}))
    return out


CHECKS = [structure_counts, lane_configuration, chainage_within_limits, survey_locations, duplicate_structures,
          structure_chainage_order]
