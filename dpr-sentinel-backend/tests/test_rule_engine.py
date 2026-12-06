import textwrap

import pytest

from dpr_sentinel.config import settings
from dpr_sentinel.models import Record, RecordKind
from dpr_sentinel.validation.context import ValidationContext
from dpr_sentinel.validation.rule_engine import (NotEvaluable, RuleError, SafeEval, evaluate_rules,
                                                 load_rules)


def test_safe_eval_basic():
    ev = SafeEval({"a": 3, "b": 4, "xs": [1, 2]}, {"abs": abs, "len": len})
    assert ev("a * b >= 12 and len(xs) == 2")
    assert ev("'x' if a > b else 'y'") == "y"


@pytest.mark.parametrize("expr", ["__import__('os')", "a.__class__", "open('x')", "[x for x in xs]",
                                  "lambda: 1"])
def test_safe_eval_blocks_unsafe(expr):
    ev = SafeEval({"a": 1, "xs": [1]}, {})
    with pytest.raises(RuleError):
        ev(expr)


def test_missing_value_is_not_evaluable():
    with pytest.raises(NotEvaluable):
        SafeEval({"a": None}, {})("a >= 3")


def test_bundled_rules_load():
    rules, version = load_rules(settings.rules_dir)
    ids = {r.id for r in rules}
    assert {"R-GEO-01", "R-TRF-01", "R-TRF-02", "R-STR-01", "R-TCS-01", "R-ENV-01"} <= ids
    assert len(version) == 12


def test_new_rule_is_configuration_only(tmp_path):
    """A rule added as YAML runs without code changes."""
    for f in settings.rules_dir.glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text())
    (tmp_path / "custom.yaml").write_text(textwrap.dedent("""
        rules:
          - id: R-X-01
            title: Deck width at least 12 m
            applies_to: structure
            when: "deck_width_m is not None"
            assert: "deck_width_m >= params['min_width']"
            params: {min_width: 12.0}
            severity: Minor
            subject: "{structure_id}"
            message: "Deck width of {structure_id} is {deck_width_m} m."
            suggested_action: "Check deck width."
    """))
    rules, _ = load_rules(tmp_path)
    recs = [Record(id="1", kind=RecordKind.STRUCTURE, data={"structure_id": "MNB-1", "deck_width_m": 11.0}),
            Record(id="2", kind=RecordKind.STRUCTURE, data={"structure_id": "MNB-2", "deck_width_m": 12.5})]
    ctx = ValidationContext.build(recs, tmp_path)
    findings, _ = evaluate_rules(ctx, [r for r in rules if r.id == "R-X-01"])
    assert [(f.subject, f.passed) for f in findings] == [("MNB-1", False), ("MNB-2", True)]
    assert "11.0 m" in findings[0].params["message"]


def test_bad_rule_rejected(tmp_path):
    (tmp_path / "bad.yaml").write_text("rules:\n  - id: R-BAD\n    title: t\n    applies_to: nonsense\n"
                                       "    assert: 'True'\n    severity: Minor\n    message: m\n"
                                       "    suggested_action: a\n")
    with pytest.raises(RuleError):
        load_rules(tmp_path)


def test_min_radius_lookup_is_conservative():
    rules, _ = load_rules(settings.rules_dir)
    geo = [r for r in rules if r.id == "R-GEO-01"]
    # 70 km/h is not tabulated: the next higher speed (80 -> 230 m) applies
    recs = [Record(id="c", kind=RecordKind.HORIZONTAL_CURVE,
                   data={"curve_id": "HC-9", "design_ch_m": 120000, "radius_m": 200, "design_speed_kmph": 70})]
    findings, _ = evaluate_rules(ValidationContext.build(recs), geo)
    assert findings[0].passed is False
    assert "230" in findings[0].params["message"]
