"""Run all validation modules over a set of canonical records.

The run is a pure function of (records, rule files): the input hash is
recorded with every run, and the same input always produces the same
observations in the same order.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..config import settings
from ..models import Record, RunResult
from ..observations.generator import build_observations
from ..observations.severity import SeverityPolicy
from . import arithmetic, completeness, reconciliation
from .context import ValidationContext
from .rule_engine import evaluate_rules, load_rules

MODULES = {
    "reconciliation": reconciliation.CHECKS,
    "arithmetic": arithmetic.CHECKS,
    "completeness": completeness.CHECKS,
}


def input_hash(records: list[Record], rules_version: str) -> str:
    canon = sorted(json.dumps({"k": r.kind.value, "d": r.data}, sort_keys=True, default=str) for r in records)
    return hashlib.sha256(("\n".join(canon) + rules_version).encode()).hexdigest()[:16]


def run_validation(records: list[Record], project_id: str, rules_dir: Optional[Path] = None,
                   reviews: Optional[dict] = None, modules: Optional[list[str]] = None) -> RunResult:
    rules_dir = Path(rules_dir or settings.rules_dir)
    rules, rules_version = load_rules(rules_dir)
    ctx = ValidationContext.build(records, rules_dir)

    findings, errors = [], []
    for name, checks in MODULES.items():
        if modules and name not in modules:
            continue
        for check in checks:
            try:
                findings.extend(check(ctx))
            except Exception as exc:  # one broken check must not hide the others
                errors.append({"check": check.__name__, "error": repr(exc)})
    skipped = []
    if not modules or "rules" in modules:
        rf, skipped = evaluate_rules(ctx, rules)
        findings.extend(rf)

    observations, passed = build_observations(findings, SeverityPolicy.load(rules_dir), reviews,
                                              settings.low_confidence_threshold)
    sev = Counter(o.severity.value for o in observations)
    summary = {
        "records": len(records),
        "records_by_kind": dict(sorted(Counter(r.kind.value for r in records).items())),
        "checks_evaluated": len(findings),
        "observations": len(observations),
        "by_severity": {k: sev.get(k, 0) for k in ("Critical", "Major", "Minor", "Advisory")},
        "passed_checks": len(passed),
        "rules_loaded": len(rules),
        "rules_draft": [r.id for r in rules if r.status == "draft"],
        "rules_skipped_inputs_missing": len(skipped),
        "normalization_notes": ctx.notes[:50],
        "chainage_control_points": len(ctx.chainage_map.existing) if ctx.chainage_map else 0,
        "check_errors": errors,
    }
    return RunResult(run_id=uuid.uuid4().hex[:12], project_id=project_id,
                     created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     input_hash=input_hash(records, rules_version), rules_version=rules_version,
                     observations=observations, passed_checks=passed, summary=summary)
