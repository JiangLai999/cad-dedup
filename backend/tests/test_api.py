# -*- coding: utf-8 -*-
"""End-to-end API tests for the enterprise backend."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_docs(client: TestClient):
    assert client.get("/api/v1/healthz").json()["status"] == "ok"
    assert client.get("/api/v1/readyz").json()["database"] == "ok"
    assert client.get("/api/docs").status_code == 200


def test_login_and_me(client: TestClient, admin_token: str):
    bad = client.post("/api/v1/auth/login", data={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401
    headers = {"Authorization": f"Bearer {admin_token}"}
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "admin"
    assert me.json()["role"] == "admin"


def test_upload_is_idempotent(client: TestClient, auth_headers: dict, drawings: dict):
    sample = drawings["A_orig"]
    assert sample["status"] == "ready"
    assert sample["n_views"] >= 2
    path = __import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "synthetic" / "A_orig.dxf"
    files = {"file": (path.name, path.read_bytes(), "application/dxf")}
    again = client.post("/api/v1/drawings", headers=auth_headers, files=files)
    assert again.status_code == 200
    assert again.json()["id"] == sample["id"]


def test_drawing_list_and_detail(client: TestClient, auth_headers: dict, drawings: dict):
    listing = client.get("/api/v1/drawings?limit=100", headers=auth_headers)
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["total"] >= len(drawings)
    detail = client.get(f"/api/v1/drawings/{drawings['A_orig']['id']}", headers=auth_headers)
    assert detail.json()["views"], "detail should expose view fingerprints"
    thumb = client.get(f"/api/v1/drawings/{drawings['A_orig']['id']}/thumbnail", headers=auth_headers)
    assert thumb.status_code == 200
    assert thumb.headers["content-type"].startswith("image/png")


def test_search_classification_and_scale(client: TestClient, auth_headers: dict, drawings: dict):
    response = client.post(
        "/api/v1/search",
        headers=auth_headers,
        json={"drawing_id": drawings["A_orig"]["id"], "top_n": 10},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "done"
    by_candidate = {item["candidate_drawing_id"]: item for item in payload["results"]}

    annot = by_candidate[drawings["A_annot"]["id"]]
    assert annot["class"] == "A"
    assert abs(annot["scale_k"] - 1.0) <= 0.02

    scaled = by_candidate[drawings["A_scale125"]["id"]]
    assert scaled["class"] == "B"
    assert abs(scaled["scale_k"] - 1.25) / 1.25 <= 0.05

    different = by_candidate[drawings["B_orig"]["id"]]
    assert different["class"] == "D"


def test_report_and_review(client: TestClient, auth_headers: dict, drawings: dict):
    search = client.post(
        "/api/v1/search",
        headers=auth_headers,
        json={"drawing_id": drawings["A_orig"]["id"], "top_n": 3},
    ).json()
    match_id = search["results"][0]["id"]
    report = client.get(f"/api/v1/matches/{match_id}/report", headers=auth_headers)
    assert report.status_code == 200
    assert "差异报告" in report.text
    assert "data:image/png;base64," in report.text

    review = client.post(
        f"/api/v1/matches/{match_id}/review",
        headers=auth_headers,
        json={"decision": "reused", "reason": "确认可复用"},
    )
    assert review.status_code == 200
    detail = client.get(f"/api/v1/matches/{match_id}", headers=auth_headers).json()
    assert detail["report_url"].endswith("/report")


def test_settings_roundtrip_and_audit(client: TestClient, auth_headers: dict):
    current = client.get("/api/v1/settings", headers=auth_headers)
    assert current.status_code == 200
    payload = current.json()
    payload["thresholds"]["class_a_min_score"] = 0.95
    updated = client.put("/api/v1/settings", headers=auth_headers, json=payload)
    assert updated.status_code == 200
    assert updated.json()["thresholds"]["class_a_min_score"] == 0.95
    # restore defaults for other tests
    payload["thresholds"]["class_a_min_score"] = 0.93
    client.put("/api/v1/settings", headers=auth_headers, json=payload)

    audit = client.get("/api/v1/audit?limit=500", headers=auth_headers)
    assert audit.status_code == 200
    actions = {item["action"] for item in audit.json()["items"]}
    assert "auth.login" in actions
    assert "drawing.import" in actions
    assert "settings.update" in actions


def test_rbac_viewer_cannot_admin(client: TestClient, auth_headers: dict):
    created = client.post(
        "/api/v1/users",
        headers=auth_headers,
        json={"username": "viewer1", "password": "viewer123", "role": "viewer", "full_name": "查看者"},
    )
    assert created.status_code in (201, 409)
    token = client.post(
        "/api/v1/auth/login", data={"username": "viewer1", "password": "viewer123"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/users", headers=headers).status_code == 403
    assert client.get("/api/v1/drawings", headers=headers).status_code == 200
