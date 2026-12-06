"""Seeded-error accuracy test (concept note, Section 8, method 1).

A copy of the canonical records is modified with a known set of errors. Each
seed is run on its own, and all seeds are also run together. A seed counts as
detected when a new observation (one whose fingerprint is not in the baseline
run, or whose statement changed) comes from one of the checks expected to
catch it. New observations from other checks count as false positives.

The harness works on canonical records, so it measures the validation layer.
Extraction accuracy is measured separately (see eval/extraction_accuracy.py),
because extraction and validation errors have different causes.

Usage:
  python eval/seeded_errors.py [records.json] [--out eval/results]
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dpr_sentinel.models import Record  # noqa: E402
from dpr_sentinel.validation.engine import run_validation  # noqa: E402

DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "nh753b_reconstructed.json"


@dataclass
class Seed:
    id: str
    category: str
    description: str
    expected_checks: set[str]
    mutate: Callable[[list[dict]], None]


def _find(recs, kind, **match):
    for r in recs:
        if r["kind"] == kind and all(r["data"].get(k) == v for k, v in match.items()):
            return r
    raise KeyError(f"{kind} {match} not in fixture")


def _swap_design_ch(recs, a, b):
    ra, rb = _find(recs, "structure", structure_id=a), _find(recs, "structure", structure_id=b)
    ra["data"]["design_ch_m"], rb["data"]["design_ch_m"] = rb["data"]["design_ch_m"], ra["data"]["design_ch_m"]


def _add(recs, kind, table, **data):
    recs.append({"kind": kind, "data": data, "provenance": {"document_name": "seeded", "table": table}})


SEEDS: list[Seed] = [
    # count mismatches
    Seed("S01", "count_mismatch", "Major bridge count in summary changed 2 -> 3", {"RECON.STRUCTURE_COUNT"},
         lambda R: _find(R, "structure_summary", type="major_bridge")["data"].update(stated_count=3)),
    Seed("S02", "count_mismatch", "Box culvert summary of 4 with no schedule rows",
         {"RECON.STRUCTURE_COUNT", "COMPL.STRUCTURE_TYPE_ROWS"},
         lambda R: _add(R, "structure_summary", "Abstract of structures", type="box_culvert", stated_count=4)),
    # chainage errors
    Seed("S03", "chainage_swap", "Design chainages of MNB-5 and MNB-12 swapped", {"RECON.STRUCTURE_ORDER"},
         lambda R: _swap_design_ch(R, "MNB-5", "MNB-12")),
    Seed("S04", "chainage_swap", "MNB-18 design chainage mistyped as 180+450 (outside limits)",
         {"RECON.CHAINAGE_WITHIN_LIMITS", "RECON.STRUCTURE_ORDER"},
         lambda R: _find(R, "structure", structure_id="MNB-18")["data"].update(design_ch_m=180450)),
    Seed("S05", "chainage_swap", "Section S2 design end moved 150+500 -> 150+350 (gap)",
         {"ARITH.SECTION_CONTIGUITY", "ARITH.LENGTH_VS_CHAINAGE"},
         lambda R: _find(R, "section", section_id="S2")["data"].update(design_to_m=150350)),
    # arithmetic errors
    Seed("S06", "arithmetic", "Bharuch district length 22.400 -> 22.500 km", {"ARITH.DISTRICT_SPLIT"},
         lambda R: _find(R, "district_split", district="Bharuch")["data"].update(stated_length_m=22500)),
    Seed("S07", "arithmetic", "Land-use stated total 56,230 -> 56,320 m", {"ARITH.STATED_TOTAL"},
         lambda R: _find(R, "stated_total", subject="land_use.stated_length_m")["data"].update(value=56320)),
    Seed("S08", "arithmetic", "Stated length of section S3 mistyped 22,240 -> 22,420 m",
         {"ARITH.LENGTH_VS_CHAINAGE"},
         lambda R: _find(R, "section", section_id="S3")["data"].update(stated_length_m=22420)),
    Seed("S09", "arithmetic", "Netrang ADT total 13,794 -> 13,594 (outside rounding tolerance)",
         {"ARITH.TRAFFIC_ROW_TOTAL"},
         lambda R: _find(R, "traffic_count", location="Netrang")["data"].update(vehicles_total=13594)),
    # missing references
    Seed("S10", "missing_reference", "Schedule applies TCS-14, not in the TCS index", {"R-TCS-01"},
         lambda R: _add(R, "tcs_reference", "TCS application", tcs_id="TCS-14", design_from_m=150500,
                        design_to_m=151000)),
    Seed("S11", "missing_reference", "MNB-8 row deleted from the schedule",
         {"COMPL.NUMBERED_SEQUENCE", "RECON.STRUCTURE_COUNT"},
         lambda R: R.remove(_find(R, "structure", structure_id="MNB-8"))),
    Seed("S12", "missing_reference", "National park segment added with no matching clearance", {"R-ENV-01"},
         lambda R: _add(R, "land_use", "seeded", category="national_park", from_m=160000, to_m=160500,
                        stated_length_m=500)),
    # parameter violations
    Seed("S13", "parameter_violation", "Curve HC-2 radius 180 -> 100 m at 60 km/h", {"R-GEO-01"},
         lambda R: _find(R, "horizontal_curve", curve_id="HC-2")["data"].update(radius_m=100)),
    Seed("S14", "parameter_violation", "MNB-3 total length 30 -> 75 m (major bridge by length)", {"R-STR-01"},
         lambda R: _find(R, "structure", structure_id="MNB-3")["data"].update(total_length_m=75.0)),
    Seed("S15", "parameter_violation", "Netrang ADT PCU 24,310 -> 6,100 (below 0.5 x vehicles)", {"R-TRF-01"},
         lambda R: _find(R, "traffic_count", location="Netrang")["data"].update(pcu_total=6100.0)),
]


def _run(raw: list[dict]):
    recs = [Record(id=f"r{i}", **r) for i, r in enumerate(raw)]
    return run_validation(recs, "eval")


def _new_obs(baseline, run):
    base = {o.fingerprint: o.statement for o in baseline.observations}
    return [o for o in run.observations if o.fingerprint not in base or base[o.fingerprint] != o.statement]


def evaluate(fixture: Path) -> dict:
    raw = json.loads(fixture.read_text())["records"]
    baseline = _run(copy.deepcopy(raw))
    per_seed, per_cat = [], defaultdict(lambda: {"seeds": 0, "detected": 0, "new_obs": 0, "true_pos_obs": 0})

    for seed in SEEDS:
        mutated = copy.deepcopy(raw)
        seed.mutate(mutated)
        new = _new_obs(baseline, _run(mutated))
        hits = [o for o in new if o.check_id in seed.expected_checks]
        others = [o for o in new if o.check_id not in seed.expected_checks]
        c = per_cat[seed.category]
        c["seeds"] += 1
        c["detected"] += bool(hits)
        c["new_obs"] += len(new)
        c["true_pos_obs"] += len(hits)
        per_seed.append({"seed": seed.id, "category": seed.category, "description": seed.description,
                         "detected": bool(hits), "by": sorted({o.check_id for o in hits}),
                         "other_new_observations": [f"{o.check_id}: {o.statement}" for o in others]})

    # all seeds at once
    combined = copy.deepcopy(raw)
    for seed in SEEDS:
        seed.mutate(combined)
    new_all = _new_obs(baseline, _run(combined))
    expected_all = set().union(*(s.expected_checks for s in SEEDS))
    detected_all = sorted({o.check_id for o in new_all if o.check_id in expected_all})

    categories = {}
    for cat, c in sorted(per_cat.items()):
        categories[cat] = {"seeds": c["seeds"], "recall": round(c["detected"] / c["seeds"], 3),
                           "precision": round(c["true_pos_obs"] / c["new_obs"], 3) if c["new_obs"] else None}
    tot_seeds = sum(c["seeds"] for c in per_cat.values())
    tot_det = sum(c["detected"] for c in per_cat.values())
    tot_new = sum(c["new_obs"] for c in per_cat.values())
    tot_tp = sum(c["true_pos_obs"] for c in per_cat.values())
    return {
        "fixture": str(fixture.name),
        "baseline_observations": len(baseline.observations),
        "baseline_note": "Baseline observations on the unmodified records need manual verification "
                         "(method 2) to establish the false-positive rate on real documents.",
        "overall": {"seeds": tot_seeds, "recall": round(tot_det / tot_seeds, 3),
                    "precision": round(tot_tp / tot_new, 3) if tot_new else None},
        "per_category": categories,
        "combined_run": {"new_observations": len(new_all), "expected_checks_firing": detected_all},
        "seeds": per_seed,
    }


def to_markdown(res: dict) -> str:
    lines = ["# Seeded-error evaluation", "", f"Fixture: `{res['fixture']}`  ",
             f"Baseline observations (unmodified): {res['baseline_observations']}", "",
             f"**Overall:** recall {res['overall']['recall']:.0%}, precision "
             f"{res['overall']['precision']:.0%} over {res['overall']['seeds']} seeds", "",
             "| Category | Seeds | Recall | Precision |", "|---|---|---|---|"]
    for cat, c in res["per_category"].items():
        prec = f"{c['precision']:.0%}" if c["precision"] is not None else "n/a"
        lines.append(f"| {cat} | {c['seeds']} | {c['recall']:.0%} | {prec} |")
    lines += ["", "| Seed | Category | Error planted | Detected by | Other new observations |", "|---|---|---|---|---|"]
    for s in res["seeds"]:
        lines.append(f"| {s['seed']} | {s['category']} | {s['description']} | "
                     f"{', '.join(s['by']) or '**missed**'} | {len(s['other_new_observations'])} |")
    lines += ["", f"Combined run (all seeds at once): {res['combined_run']['new_observations']} new observations.", ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fixture", nargs="?", default=str(DEFAULT_FIXTURE))
    ap.add_argument("--out", default=str(ROOT / "eval" / "results"))
    args = ap.parse_args()
    res = evaluate(Path(args.fixture))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "seeded_errors.json").write_text(json.dumps(res, indent=2))
    (out / "seeded_errors.md").write_text(to_markdown(res))
    print(to_markdown(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
