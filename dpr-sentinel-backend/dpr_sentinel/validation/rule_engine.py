"""Module C - machine-readable rules.

Rules live in YAML files (``rules/*.yaml``). Each rule names the record kind
it applies to, an optional ``when`` guard, an ``assert`` expression, lookup
tables and parameters, its source clause, a severity and the observation text.
Expressions are evaluated by a small whitelisted evaluator: no attribute
access, no imports, no arbitrary calls. Adding a rule is a configuration
change, not a code change.

Example::

    - id: R-TRF-01
      title: Peak-hour PCU not below minimum factor x vehicles
      applies_to: traffic_count
      when: "pcu_total is not None and vehicles_total is not None"
      assert: "pcu_total >= params['min_pcu_factor'] * vehicles_total"
      values: {minimum_pcu: "params['min_pcu_factor'] * vehicles_total"}
      params: {min_pcu_factor: 0.5}
      severity: Major
      requirement: "IRC:64 PCU factors (lowest factor 0.5) [to be confirmed]"
      subject: "{location}|{period}"
      message: "At {location} ({period}), {vehicles_total} vehicles give {pcu_total} PCU, below the minimum possible {minimum_pcu}."
      suggested_action: "Recompute PCU from category counts using the adopted PCU factors."
"""
from __future__ import annotations

import ast
import hashlib
import math
import operator
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Optional

import yaml

from ..models import Category, Evidence, Finding, Record, RecordKind, Severity
from ..normalization.chainage import format_chainage
from ..normalization.entities import fold
from .context import ValidationContext


class RuleError(Exception):
    pass


class NotEvaluable(Exception):
    """Raised when a rule's inputs are missing; the rule is skipped, not failed."""


# --------------------------------------------------------------- evaluator
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
        ast.GtE: operator.ge, ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
        ast.Is: operator.is_, ast.IsNot: operator.is_not}
_UN = {ast.Not: operator.not_, ast.USub: operator.neg, ast.UAdd: operator.pos}


class SafeEval:
    def __init__(self, names: dict[str, Any], funcs: dict[str, Any]):
        self.names, self.funcs = names, funcs

    def __call__(self, expr: str) -> Any:
        try:
            tree = ast.parse(expr, mode="eval")
        except SyntaxError as exc:
            raise RuleError(f"Syntax error in expression {expr!r}: {exc}") from exc
        return self._ev(tree.body)

    def _ev(self, n):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            if n.id in ("True", "False", "None"):
                return {"True": True, "False": False, "None": None}[n.id]
            return self.names.get(n.id)
        if isinstance(n, ast.BoolOp):
            if isinstance(n.op, ast.And):
                val = True
                for v in n.values:
                    val = self._ev(v)
                    if not val:
                        return val
                return val
            val = False
            for v in n.values:
                val = self._ev(v)
                if val:
                    return val
            return val
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = self._ev(n.left), self._ev(n.right)
            if a is None or b is None:
                raise NotEvaluable("arithmetic on a missing value")
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
            v = self._ev(n.operand)
            if v is None and not isinstance(n.op, ast.Not):
                raise NotEvaluable("unary op on a missing value")
            return _UN[type(n.op)](v)
        if isinstance(n, ast.Compare):
            left = self._ev(n.left)
            for op, comp in zip(n.ops, n.comparators):
                right = self._ev(comp)
                if type(op) not in _CMP:
                    raise RuleError("comparison not allowed")
                if (left is None or right is None) and type(op) in (ast.Lt, ast.LtE, ast.Gt, ast.GtE):
                    raise NotEvaluable("comparison with a missing value")
                if not _CMP[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(n, ast.IfExp):
            return self._ev(n.body) if self._ev(n.test) else self._ev(n.orelse)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in self.funcs:
            args = [self._ev(a) for a in n.args]
            kwargs = {k.arg: self._ev(k.value) for k in n.keywords}
            return self.funcs[n.func.id](*args, **kwargs)
        if isinstance(n, (ast.List, ast.Tuple)):
            return [self._ev(e) for e in n.elts]
        if isinstance(n, ast.Dict):
            return {self._ev(k): self._ev(v) for k, v in zip(n.keys, n.values)}
        if isinstance(n, ast.Subscript):
            base, key = self._ev(n.value), self._ev(n.slice)
            if base is None:
                raise NotEvaluable("subscript of a missing value")
            try:
                return base[key]
            except (KeyError, IndexError, TypeError):
                raise NotEvaluable(f"missing key {key!r}")
        raise RuleError(f"Expression element not allowed: {type(n).__name__}")


# ------------------------------------------------------------ rule model
@dataclass
class Rule:
    id: str
    title: str
    applies_to: str
    assert_expr: str
    severity: Severity
    message: str
    suggested_action: str
    requirement: Optional[str] = None
    when: Optional[str] = None
    values: dict[str, str] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    tables: dict[str, dict] = field(default_factory=dict)
    subject: Optional[str] = None
    group_message: Optional[str] = None   # used when several failing records share one subject
    evidence_fields: list[str] = field(default_factory=list)
    category: Category = Category.RULE_BASED
    expert_confirmation: bool = False
    status: str = "active"              # active | draft (values pending engineer confirmation)
    enabled: bool = True
    source_file: Optional[str] = None

    @classmethod
    def from_dict(cls, d: dict, source_file: str) -> "Rule":
        missing = [k for k in ("id", "title", "applies_to", "assert", "severity", "message", "suggested_action")
                   if k not in d]
        if missing:
            raise RuleError(f"{source_file}: rule {d.get('id', '?')} missing {missing}")
        if d["applies_to"] != "project" and d["applies_to"] not in {k.value for k in RecordKind}:
            raise RuleError(f"{source_file}: rule {d['id']} applies_to unknown kind {d['applies_to']!r}")
        r = cls(id=d["id"], title=d["title"], applies_to=d["applies_to"], assert_expr=d["assert"],
                severity=Severity(d["severity"]), message=d["message"], suggested_action=d["suggested_action"],
                requirement=d.get("requirement"), when=d.get("when"), values=d.get("values") or {},
                params=d.get("params") or {}, tables={k: {_key(kk): vv for kk, vv in v.items()}
                                                       for k, v in (d.get("tables") or {}).items()},
                subject=d.get("subject"), group_message=d.get("group_message"), evidence_fields=d.get("evidence_fields") or [],
                category=Category(d.get("category", Category.RULE_BASED.value)),
                expert_confirmation=bool(d.get("expert_confirmation", False)), status=d.get("status", "active"),
                enabled=bool(d.get("enabled", True)), source_file=source_file)
        for expr in [r.assert_expr, r.when, *r.values.values()]:
            if expr:
                try:
                    ast.parse(expr, mode="eval")
                except SyntaxError as exc:
                    raise RuleError(f"{source_file}: rule {r.id} has invalid expression {expr!r}: {exc}")
        return r


def _key(k):
    try:
        return float(k) if not isinstance(k, bool) else k
    except (TypeError, ValueError):
        return fold(str(k)).replace(" ", "_")


def load_rules(rules_dir: Path) -> tuple[list[Rule], str]:
    """Load every rule file. Returns (rules, version hash of the rule set)."""
    rules, h = [], hashlib.sha1()
    ids = set()
    for path in sorted(Path(rules_dir).glob("*.yaml")):
        if path.name in ("tolerances.yaml", "severity_policy.yaml"):
            h.update(path.read_bytes())
            continue
        h.update(path.read_bytes())
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for d in doc.get("rules", []):
            r = Rule.from_dict(d, path.name)
            if r.id in ids:
                raise RuleError(f"Duplicate rule id {r.id} in {path.name}")
            ids.add(r.id)
            rules.append(r)
    return rules, h.hexdigest()[:12]


# --------------------------------------------------------------- helpers
def _make_funcs(ctx: ValidationContext, rule: Rule) -> dict[str, Any]:
    def lookup(table: str, key, mode: str = "ceil", default=None):
        """Table lookup. Numeric keys: 'ceil' picks the next tabulated key >= value (conservative),
        'floor' the next key <= value, 'exact' requires equality."""
        tbl = rule.tables.get(table)
        if tbl is None:
            raise RuleError(f"Rule {rule.id}: unknown table {table!r}")
        if key is None:
            raise NotEvaluable("lookup key missing")
        if isinstance(key, str):
            return tbl.get(_key(key), default)
        keys = sorted(k for k in tbl if isinstance(k, float))
        fk = float(key)
        if mode == "exact" or fk in tbl:
            return tbl.get(fk, default)
        if mode == "ceil":
            higher = [k for k in keys if k >= fk]
            return tbl[higher[0]] if higher else default
        lower = [k for k in keys if k <= fk]
        return tbl[lower[-1]] if lower else default

    def values_of(kind: str, fld: str) -> list:
        return [r.get(fld) for r in ctx.of(RecordKind(kind)) if r.get(fld) is not None]

    def exists(kind: str, fld: str, value) -> bool:
        target = fold(str(value))
        return any(fold(str(v)) == target for v in values_of(kind, fld))

    def missing(kind: str, fld: str, required) -> list:
        return [v for v in (required or []) if not exists(kind, fld, v)]

    def count(kind: str, **flt) -> int:
        return sum(1 for r in ctx.of(RecordKind(kind)) if all(r.get(k) == v for k, v in flt.items()))

    def days_inclusive(start, end) -> int:
        if not start or not end:
            raise NotEvaluable("date missing")
        return (date.fromisoformat(str(end)) - date.fromisoformat(str(start))).days + 1

    def matches(text, pattern) -> bool:
        return bool(text) and re.search(pattern, str(text), re.I) is not None

    return {"lookup": lookup, "values_of": values_of, "exists": exists, "missing": missing, "count": count,
            "days_inclusive": days_inclusive, "matches": matches, "abs": abs, "min": min, "max": max,
            "round": round, "len": len, "sum": sum, "ceil": math.ceil, "floor": math.floor,
            "ch": format_chainage, "label": lambda x: str(x).replace("_", " ") if x is not None else "?",
            "join": lambda xs, sep=", ": sep.join(str(x) for x in xs)}


def _is_chainage_field(name: str) -> bool:
    return name.endswith("_m") and ("_ch" in name or name.startswith("ch") or name in (
        "from_m", "to_m", "design_from_m", "design_to_m", "existing_from_m", "existing_to_m"))


def _display(name: str, value):
    return format_chainage(value) if _is_chainage_field(name) and isinstance(value, (int, float)) else value


class _Fmt(dict):
    def __missing__(self, key):
        return "?"


def _render(template: str, names: dict) -> str:
    safe = _Fmt({k: (format_chainage(v) if k.endswith("_ch_m") or k in ("from_m", "to_m") else v)
                 for k, v in names.items()})
    safe.update({k[:-2]: format_chainage(v) for k, v in names.items()
                 if k.endswith("_m") and ("ch" in k or k in ("from_m", "to_m")) and isinstance(v, (int, float))})
    try:
        return template.format_map(safe)
    except (ValueError, KeyError, IndexError):
        return template


def evaluate_rules(ctx: ValidationContext, rules: list[Rule]) -> tuple[list[Finding], list[dict]]:
    """Return (findings, skipped) where skipped lists rule/record pairs that could not be evaluated."""
    findings, skipped = [], []
    for rule in rules:
        if not rule.enabled:
            continue
        funcs = _make_funcs(ctx, rule)
        targets: list[Optional[Record]] = [None] if rule.applies_to == "project" else ctx.of(RecordKind(rule.applies_to))
        for rec in targets:
            names = dict(rec.data) if rec else {}
            if rec is None and ctx.project():
                names.update(ctx.project().data)
            names["params"] = rule.params
            ev = SafeEval(names, funcs)
            try:
                if rule.when and not ev(rule.when):
                    continue
                for k, expr in rule.values.items():
                    names[k] = ev(expr)
                ok = bool(ev(rule.assert_expr))
            except NotEvaluable as exc:
                skipped.append({"rule": rule.id, "record": rec.id if rec else None, "reason": str(exc)})
                continue
            subject = _render(rule.subject, names) if rule.subject else (rec.stable_key() if rec else "project")
            evidence = [Evidence.from_record(f.replace("_", " "), _display(f, names.get(f)), rec, f)
                        for f in rule.evidence_fields if rec]
            if rec and not evidence:
                evidence = [Evidence.from_record("Record", rec.provenance.raw_text, rec)]
            for k in rule.values:
                evidence.append(Evidence(label=k.replace("_", " "), value=names[k]))
            findings.append(Finding(
                check_id=rule.id, category=rule.category, passed=ok, subject=subject, template="rule",
                params={"message": _render(rule.message, names), "title": rule.title,
                        "suggested_action": _render(rule.suggested_action, names), "rule_status": rule.status,
                        "group_message": rule.group_message},
                evidence=evidence, requirement=rule.requirement, severity_hint=rule.severity,
                expert_confirmation=rule.expert_confirmation))
    return findings, skipped
