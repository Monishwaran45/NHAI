"""End-to-end validation on the reconstructed NH-753B fixture.

The expected observations are the nine candidate discrepancies of the concept
note (Section 7), with the severities given there.
"""
from dpr_sentinel.models import Severity
from dpr_sentinel.validation.engine import run_validation

EXPECTED = {
    # concept-note id: (check id, severity, phrase in statement)
    "O-01": ("RECON.STRUCTURE_COUNT", Severity.MAJOR, "stated 20, structure schedule lists 21"),
    "O-02": ("RECON.LANE_CONFIG", Severity.MAJOR, "text states 4L, section table gives 2L+PS"),
    "O-03": ("R-TRF-01", Severity.MAJOR, "3507 vehicles are stated as 350 PCU"),
    "O-04": ("ARITH.STATED_TOTAL", Severity.MINOR, "stated 24760, rows sum to 24756"),
    "O-05": ("RECON.SURVEY_LOCATION", Severity.MINOR, "Sagbara Chokdi is at Ch. 123+410"),
    "O-06": ("COMPL.NUMBERED_SEQUENCE", Severity.MINOR, "TCS-9 not present"),
    "O-07": ("R-TRF-02", Severity.ADVISORY, "cover 8 calendar days"),
    "O-08": ("ARITH.TRAFFIC_ROW_TOTAL", Severity.ADVISORY, "categories sum to 13796, stated 13794"),
    "O-09": ("R-ENV-01", Severity.ADVISORY, "does not mention Wildlife Clearance"),
}


def test_reproduces_concept_note_observations(records):
    run = run_validation(records, "p")
    by_check = {o.check_id: o for o in run.observations}
    assert len(run.observations) == len(EXPECTED)
    for note_id, (check, sev, phrase) in EXPECTED.items():
        assert check in by_check, f"{note_id} ({check}) not raised"
        o = by_check[check]
        assert o.severity == sev, f"{note_id}: {o.severity} != {sev}"
        assert phrase in o.statement, f"{note_id}: {o.statement!r}"
        assert o.evidence, f"{note_id} has no evidence"
        assert o.suggested_action


def test_o09_flagged_for_expert(records):
    o = next(o for o in run_validation(records, "p").observations if o.check_id == "R-ENV-01")
    assert o.expert_confirmation and "Domain expert to confirm." in o.notes


def test_passed_checks_reported(records):
    run = run_validation(records, "p")
    passed = {p.check_id for p in run.passed_checks}
    for check in ["ARITH.LENGTH_VS_CHAINAGE", "ARITH.SECTION_CONTIGUITY", "ARITH.DISTRICT_SPLIT",
                  "ARITH.PROTECTED_SEGMENTS", "R-GEO-01", "R-STR-01"]:
        assert check in passed


def test_deterministic(records):
    a, b = run_validation(records, "p"), run_validation(list(reversed(records)), "p")
    assert a.input_hash == b.input_hash
    assert [(o.id, o.fingerprint, o.statement) for o in a.observations] == \
           [(o.id, o.fingerprint, o.statement) for o in b.observations]


def test_ordering_by_severity(records):
    ranks = [o.severity.rank for o in run_validation(records, "p").observations]
    assert ranks == sorted(ranks)


def test_every_observation_marked_machine_generated(records):
    run = run_validation(records, "p")
    assert all(o.machine_generated_notice.startswith("Machine-generated") for o in run.observations)
    assert all(o.status.value == "pending_review" for o in run.observations)


def test_without_traffic_rule_inputs_rules_are_skipped_not_failed(records):
    trimmed = [r for r in records if r.kind.value != "traffic_count"]
    run = run_validation(trimmed, "p")
    assert "R-TRF-01" not in {o.check_id for o in run.observations}
