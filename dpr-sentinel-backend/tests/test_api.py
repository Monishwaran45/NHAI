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
    assert json.loads(j.content)["notice"].startswith("Machine-generated")
    assert client.get("/projects/nope").status_code == 404
    assert client.get("/rules").json()["rules"]


def test_upload_rejects_unknown_type(client):
    pid = client.post("/projects", json={"name": "x"}).json()["id"]
    r = client.post(f"/projects/{pid}/documents", files={"file": ("a.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 415


def test_token_auth_and_viewer_rbac(client, monkeypatch):
    monkeypatch.setenv("DPR_API_TOKEN", "secret-nhai-token")
    assert client.get("/health").status_code == 200
    assert client.post("/projects", json={"name": "Denied"}).status_code == 401
    assert client.post("/projects", json={"name": "Denied"},
                       headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post("/projects", json={"name": "Viewer"},
                       headers={"Authorization": "Bearer secret-nhai-token",
                                "X-Officer-Role": "viewer"}).status_code == 403
    ok = client.post("/projects", json={"name": "Authorized"},
                     headers={"Authorization": "Bearer secret-nhai-token",
                              "X-Officer-Role": "officer"})
    assert ok.status_code == 201
