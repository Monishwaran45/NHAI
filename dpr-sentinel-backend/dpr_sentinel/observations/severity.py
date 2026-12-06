"""Severity policy: explicit, file-driven, no model involved."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ..models import Finding, Severity


class SeverityPolicy:
    def __init__(self, policy: dict[str, Any]):
        self.policy = policy or {}

    @classmethod
    def load(cls, rules_dir: Path) -> "SeverityPolicy":
        p = Path(rules_dir) / "severity_policy.yaml"
        return cls(yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {})

    def assign(self, f: Finding) -> tuple[Severity, str]:
        """Return (severity, explanation)."""
        if f.severity_hint is not None:
            return f.severity_hint, f"set by rule {f.check_id}"
        entry = self.policy.get(f.check_id, self.policy.get("default", "Minor"))
        if isinstance(entry, str):
            return Severity(entry), f"fixed severity for {f.check_id}"
        m = f.magnitude or {}
        if m.get("within_tolerance") and "within_tolerance" in entry:
            return Severity(entry["within_tolerance"]), f"difference {m.get('abs_diff')} within tolerance {m.get('tolerance')}"
        for band in entry.get("bands", []):
            ok = True
            if "max_abs" in band:
                ok = ok and m.get("abs_diff", float("inf")) <= band["max_abs"]
            if "max_rel" in band:
                ok = ok and m.get("rel_diff", float("inf")) <= band["max_rel"]
            if ok:
                bounds = {k: v for k, v in band.items() if k != "severity"}
                return Severity(band["severity"]), f"band {bounds or 'otherwise'} (abs {m.get('abs_diff')}, rel {m.get('rel_diff')})"
        return Severity(self.policy.get("default", "Minor")), "default"
