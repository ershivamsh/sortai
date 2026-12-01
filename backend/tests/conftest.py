"""Shared test fixtures: isolated SQLite DB + TestClient with seeded demo data."""

from __future__ import annotations

import os
from pathlib import Path

_TEST_DB = Path("data") / "test_run.db"
# Set env BEFORE backend modules import; real env vars beat any .env file.
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ["SEED_ON_START"] = "true"

import pytest
from fastapi.testclient import TestClient

DEMO_PASSWORD = "demo1234"


@pytest.fixture(scope="session")
def client():
    _TEST_DB.parent.mkdir(parents=True, exist_ok=True)
    if _TEST_DB.exists():
        _TEST_DB.unlink()
    from backend.app import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    # Release pooled connections so Windows lets us delete the SQLite file.
    from backend.database import engine

    engine.dispose()
    _TEST_DB.unlink(missing_ok=True)


def auth_header(client: TestClient, username: str, password: str = DEMO_PASSWORD) -> dict:
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def collector_headers(client) -> dict:
    return auth_header(client, "collector_demo")


@pytest.fixture(scope="session")
def recycler_headers(client) -> dict:
    return auth_header(client, "recycler_demo")


@pytest.fixture(scope="session")
def admin_headers(client) -> dict:
    return auth_header(client, "admin_demo")
