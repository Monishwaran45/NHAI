"""Findings -> observations (failed) and passed-check summaries."""
from __future__ import annotations

from collections import OrderedDict, defaultdict

from ..models import Category, Finding, Observation, PassedCheck, ReviewStatus
from . import templates
from .severity import SeverityPolicy

_CAT_ORDER = {Category.CROSS_DOCUMENT: 0, Category.ARITHMETIC: 1, Category.RULE_BASED: 2, Category.COMPLETENESS: 3}


def _statement(f: Finding, messages: list) -> str:
    if f.template == "rule" and len(messages) > 1 and f.params.get("group_message"):
        head = (f.params.get("group_message") or f.params.get("title") or "").replace("{n}", str(len(messages)))
        return head + " " + " ".join(m for m in messages if m)
    return templates.render(f.template, "fail", f.params)


def build_observations(findings: list[Finding], policy: SeverityPolicy, reviews: dict[str, dict] | None = None,
                       low_conf: float = 0.7) -> tuple[list[Observation], list[PassedCheck]]:
    reviews = reviews or {}
    failed: "OrderedDict[str, tuple[Finding, list]]" = OrderedDict()
    passed_by_check: dict[str, list[Finding]] = defaultdict(list)
    failed_checks: set[str] = set()

    for f in findings:
        if f.passed:
            passed_by_check[f.check_id].append(f)
            continue
        failed_checks.add(f.check_id)
        fp = f.fingerprint()
        if fp in failed:      # same check + subject seen twice (e.g. text and table): merge evidence
            failed[fp][1].extend(e for e in f.evidence if e not in failed[fp][1])
            failed[fp][2].append(f.params.get("message"))
        else:
            failed[fp] = (f, list(f.evidence), [f.params.get("message")])

    drafts = []
    for fp, (f, evidence, messages) in failed.items():
        sev, basis = policy.assign(f)
        conf = min([e.confidence for e in evidence] or [1.0])
        notes = []
        if conf < low_conf:
            notes.append(f"Low extraction confidence ({conf:.2f}); verify the values against the source page.")
        if f.params.get("rule_status") == "draft":
            notes.append("Rule values are provisional pending confirmation by a highway engineer.")
        if f.expert_confirmation:
            notes.append("Domain expert to confirm.")
        drafts.append(dict(
            fingerprint=fp, check_id=f.check_id, severity=sev, category=f.category,
            statement=_statement(f, messages), evidence=evidence,
            requirement=f.requirement, suggested_action=templates.action(f.template, f.params), confidence=conf,
            expert_confirmation=f.expert_confirmation, severity_basis=basis, notes=notes, _subject=f.subject))

    # deterministic order: severity, category, check id, subject
    drafts.sort(key=lambda d: (d["severity"].rank, _CAT_ORDER[d["category"]], d["check_id"], d["_subject"]))
    observations = []
    width = max(2, len(str(len(drafts))))
    for i, d in enumerate(drafts, start=1):
        d.pop("_subject")
        rv = reviews.get(d["fingerprint"])
        obs = Observation(id=f"O-{i:0{width}d}", **d)
        if rv:
            obs.status = ReviewStatus(rv["status"])
            obs.officer_remarks, obs.reviewed_by, obs.reviewed_at = rv.get("remarks"), rv.get("officer"), rv.get("updated_at")
        observations.append(obs)

    passed = []
    for check_id in sorted(passed_by_check):
        fs = passed_by_check[check_id]
        f0 = fs[0]
        title = templates.render(f0.template, "pass", f0.params) if f0.template != "rule" else f0.params.get("title")
        partial = " (other items failed; see observations)" if check_id in failed_checks else ""
        passed.append(PassedCheck(check_id=check_id, category=f0.category,
                                  statement=f"{title}: {len(fs)} item(s) verified{partial}.",
                                  evidence=[e for f in fs[:3] for e in f.evidence[:2]]))
    return observations, passed
