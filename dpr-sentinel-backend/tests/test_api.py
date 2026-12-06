"""HTTP-level smoke test. Skipped automatically if fastapi / httpx are not installed."""
import json

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from dpr_sentinel.api import app as app_module  # noqa: E402


@pytest.fixture
def client(svc, monkeypatch):
    monkeypatch.setattr(app_module, "_service", svc)
    return TestClient(app_module.app)


def test_api_flow(client, raw_records):
    assert client.get("/health").json()["status"] == "ok"
    pid = client.post("/projects", json={"name": "NH-753B"}).json()["id"]
    r = client.post(f"/projects/{pid}/records/import", json={"records": raw_records})
    assert r.status_code == 200 and r.json()["imported"] == len(raw_records)

    run = client.post(f"/projects/{pid}/runs").json()
    assert run["summary"]["observations"] == 9
    assert client.get(f"/projects/{pid}/runs/latest").json()["run_id"] == run["run_id"]

    majors = client.get(f"/projects/{pid}/runs/{run['run_id']}/observations", params={"severity": "Major"}).json()
    assert majors and all(o["severity"] == "Major" for o in majors)

    fp = majors[0]["fingerprint"]
    rv = client.put(f"/projects/{pid}/observations/{fp}/review",
                    json={"status": "accepted", "remarks": "ok", "officer": "PD"})
    assert rv.status_code == 200
    assert client.put(f"/projects/{pid}/observations/{fp}/review",
                      json={"status": "rejected"}).status_code == 422

    x = client.get(f"/projects/{pid}/runs/{run['run_id']}/export", params={"format": "xlsx"})
    assert x.status_code == 200 and x.content[:2] == b"PK"
    j = client.get(f"/projects/{pid}/runs/{run['run_id']}/export", params={"format": "json"})
    assert json.loads(j.content)["observations"]
    assert client.get("/projects/nope").status_code == 404
    assert client.get("/rules").json()["rules"]


def test_upload_rejects_unknown_type(client):
    pid = client.post("/projects", json={"name": "x"}).json()["id"]
    r = client.post(f"/projects/{pid}/documents", files={"file": ("a.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 415


def test_api_key_and_officer_role_enforcement(client, svc, raw_records):
    svc.cfg.api_key = "nhai-secret"
    assert client.get("/health").status_code == 200
    assert client.get("/projects").status_code == 401

    hdr = {"X-API-Key": "nhai-secret"}
    pid = client.post("/projects", json={"name": "NH-753B Auth"}, headers=hdr).json()["id"]
    assert client.post(f"/projects/{pid}/records/import", json={"records": raw_records}, headers=hdr).status_code == 200
    run = client.post(f"/projects/{pid}/runs", headers=hdr).json()
    fp = run["observations"][0]["fingerprint"]

    assert client.put(f"/projects/{pid}/observations/{fp}/review",
                      json={"status": "accepted"}, headers={**hdr, "X-Officer-Role": "viewer"}).status_code == 403
    rv = client.put(f"/projects/{pid}/observations/{fp}/review",
                    json={"status": "accepted"},
                    headers={**hdr, "X-Officer-Role": "officer", "X-Officer-Name": "Monish"})
    assert rv.status_code == 200 and rv.json()["officer"] == "Monish"


def test_synthetic_pdf_and_xlsx_upload_end_to_end(client, tmp_path):
    from openpyxl import Workbook
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    pdf_path = tmp_path / "NH753B_Schedule_B.pdf"
    ss = getSampleStyleSheet()
    rows = [["Structure No", "Type of Structure", "Existing Chainage", "Design Chainage", "Span Arrangement",
             "Total Length (m)"]]
    for i, ch in enumerate([118200, 120950, 122400, 128770], 1):
        rows.append([f"MNB-{i}", "Minor Bridge", f"{(ch - 16670) // 1000}+{(ch - 16670) % 1000:03d}",
                     f"{ch // 1000}+{ch % 1000:03d}", "3 x 10.0", "30.0"])
    t = Table(rows)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    SimpleDocTemplate(str(pdf_path), pagesize=A4).build([
        Paragraph("Schedule B - Structures (NH-753B)", ss["Heading1"]),
        Paragraph("The project highway has 3 minor bridges.", ss["BodyText"]),
        Spacer(1, 12), t,
    ])

    xlsx_path = tmp_path / "NH753B_Sections.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Sections"
    ws.append(["Section", "Existing Chainage", None, "Design Chainage", None, "Length (km)", "District",
               "Lane configuration"])
    ws.append([None, "From", "To", "From", "To", None, None, None])
    ws.append(["S1", "100+000", "117+050", "116+670", "134+000", 17.330, "Narmada", "2-lane with paved shoulder"])
    ws.append(["Total", None, None, None, None, 18.000, None, None])
    wb.save(xlsx_path)

    pid = client.post("/projects", json={"name": "NH-753B Multi-Doc"}).json()["id"]
    with pdf_path.open("rb") as f:
        assert client.post(f"/projects/{pid}/documents",
                           files={"file": (pdf_path.name, f, "application/pdf")}).status_code == 201
    with xlsx_path.open("rb") as f:
        assert client.post(f"/projects/{pid}/documents",
                           files={"file": (xlsx_path.name, f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}).status_code == 201

    run = client.post(f"/projects/{pid}/runs").json()
    checks = {o["check_id"] for o in run["observations"]}
    assert "RECON.STRUCTURE_COUNT" in checks and "ARITH.STATED_TOTAL" in checks
