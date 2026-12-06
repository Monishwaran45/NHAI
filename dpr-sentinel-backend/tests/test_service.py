import json

import pytest

from dpr_sentinel.service import NotFound


def test_import_run_review_export(svc, raw_records):
    p = svc.create_project("NH-753B test")
    assert svc.import_records(p["id"], raw_records)["imported"] == len(raw_records)
    run = svc.run(p["id"])
    assert run.summary["observations"] == 9

    target = next(o for o in run.observations if o.check_id == "RECON.STRUCTURE_COUNT")
    svc.review(p["id"], target.fingerprint, "accepted", "Confirmed against schedule", "PD-1")

    # review is visible on the stored run and carried forward to a fresh run
    again = svc.get_run(p["id"], run.run_id)
    assert next(o for o in again.observations if o.fingerprint == target.fingerprint).status.value == "accepted"
    run2 = svc.run(p["id"])
    o2 = next(o for o in run2.observations if o.fingerprint == target.fingerprint)
    assert o2.status.value == "accepted" and o2.reviewed_by == "PD-1"

    # filters
    majors = svc.observations(p["id"], run2.run_id, severity=["Major"])
    assert majors and all(o["severity"] == "Major" for o in majors)
    assert svc.observations(p["id"], run2.run_id, status="accepted")[0]["fingerprint"] == target.fingerprint

    for fmt, magic in [("xlsx", b"PK"), ("pdf", b"%PDF"), ("json", b"{")]:
        data, _, name = svc.export(p["id"], run2.run_id, fmt)
        assert data.startswith(magic) and name.endswith(fmt)
    payload = json.loads(svc.export(p["id"], run2.run_id, "json", ["accepted"])[0])
    assert len(payload["observations"]) == 1
    assert len(svc.review_history(p["id"], target.fingerprint)) == 1


def test_rejection_needs_remarks(svc, raw_records):
    p = svc.create_project("x")
    svc.import_records(p["id"], raw_records)
    fp = svc.run(p["id"]).observations[0].fingerprint
    with pytest.raises(ValueError):
        svc.review(p["id"], fp, "rejected", None, "PD")


def test_not_found(svc):
    with pytest.raises(NotFound):
        svc.run("nope")


def test_rules_listing(svc):
    r = svc.rules()
    by_id = {x["id"]: x for x in r["rules"]}
    assert by_id["R-TRF-01"]["requirement"] and "[to be confirmed]" not in by_id["R-TRF-01"]["requirement"]
    assert by_id["R-GEO-01"]["status"] == "confirmed"
    assert by_id["R-STR-01"]["status"] == "confirmed"


def test_postgres_dsn_handling():
    from dpr_sentinel.store import Store, _is_postgres_dsn
    assert _is_postgres_dsn("postgresql://user:pass@localhost:5432/nhai")
    assert _is_postgres_dsn("postgres://user:pass@localhost:5432/nhai")
    assert not _is_postgres_dsn("./data/dpr.sqlite3")
    with pytest.raises(RuntimeError, match="psycopg"):
        Store("postgresql://user:pass@localhost:5432/nhai")
