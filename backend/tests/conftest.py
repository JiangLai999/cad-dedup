# -*- coding: utf-8 -*-
"""Pytest configuration: isolated in-memory SQLite + local temp storage."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
STORAGE_ROOT = BACKEND_ROOT / "tests" / "_storage"

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789abcdef-0123456789")
os.environ.setdefault("STORAGE_BACKEND", "local")
os.environ.setdefault("STORAGE_LOCAL_ROOT", str(STORAGE_ROOT))
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "admin123")
os.environ.setdefault("SEED_ADMIN", "true")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")

if STORAGE_ROOT.exists():
    shutil.rmtree(STORAGE_ROOT, ignore_errors=True)
STORAGE_ROOT.mkdir(parents=True, exist_ok=True)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

SAMPLES = REPO_ROOT / "data" / "synthetic"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def admin_token(client: TestClient) -> str:
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "admin", "password": "admin123"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture(scope="session")
def auth_headers(admin_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}


def _upload(client: TestClient, headers: dict, name: str, **meta) -> dict:
    path = SAMPLES / f"{name}.dxf"
    assert path.exists(), f"missing synthetic sample {path}"
    files = {"file": (path.name, path.read_bytes(), "application/dxf")}
    data = {"title": name} | {k: str(v) for k, v in meta.items()}
    response = client.post("/api/v1/drawings", headers=headers, files=files, data=data)
    assert response.status_code in (200, 201), response.text
    return response.json()


@pytest.fixture(scope="session")
def drawings(client: TestClient, auth_headers: dict) -> dict[str, dict]:
    manifest = {
        "A_orig": _upload(client, auth_headers, "A_orig", file_no="A-001", material="Q235", thickness=2),
        "A_annot": _upload(client, auth_headers, "A_annot"),
        "A_notch": _upload(client, auth_headers, "A_notch"),
        "A_scale125": _upload(client, auth_headers, "A_scale125"),
        "A_scale080": _upload(client, auth_headers, "A_scale080"),
        "B_orig": _upload(client, auth_headers, "B_orig"),
    }
    return manifest
