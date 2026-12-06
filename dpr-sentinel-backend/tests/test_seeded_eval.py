"""Regression guard: every seeded error must keep being detected."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))

from seeded_errors import DEFAULT_FIXTURE, evaluate  # noqa: E402


def test_all_seeds_detected():
    res = evaluate(DEFAULT_FIXTURE)
    missed = [s["seed"] for s in res["seeds"] if not s["detected"]]
    assert not missed, f"seeded errors missed: {missed}"
    assert res["overall"]["precision"] >= 0.9
