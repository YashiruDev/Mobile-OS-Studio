import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, load_settings
from app.db import MIGRATIONS, Database
from app.main import create_app

TOKEN = "t" * 64
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(api_token=TOKEN, data_dir=tmp_path))
    with TestClient(app, base_url="http://127.0.0.1") as test_client:
        yield test_client


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
@pytest.mark.parametrize("path", ["/api/health", "/api/operations"])
def test_requests_without_valid_token_are_rejected(client, path, headers):
    assert client.get(path, headers=headers).status_code == 401


def test_foreign_host_header_is_rejected(client):
    assert client.get("/api/health", headers={**AUTH, "Host": "evil.example"}).status_code == 400


def test_api_documentation_is_disabled(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path, headers=AUTH).status_code == 404


def test_health_reports_database(client):
    body = client.get("/api/health", headers=AUTH).json()
    assert body["database"] == {"ok": True, "schemaVersion": len(MIGRATIONS)}


def test_startup_is_recorded_in_history(client):
    body = client.get("/api/operations", headers=AUTH).json()
    assert [row["kind"] for row in body] == ["app.start"]


def test_operation_limit_is_bounded(client):
    assert client.get("/api/operations?limit=101", headers=AUTH).status_code == 422


def test_migrate_is_idempotent_and_keeps_data(tmp_path):
    db = Database(tmp_path / "a.db")
    db.migrate()
    db.record_operation("x", "success")
    db.migrate()
    assert len(db.list_operations(10)) == 1


def test_newer_database_is_refused(tmp_path):
    path = tmp_path / "a.db"
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 999")
    conn.close()
    with pytest.raises(RuntimeError, match="newer version"):
        Database(path).migrate()


@pytest.mark.parametrize("env", [{}, {"MOS_API_TOKEN": "short"}, {"MOS_API_TOKEN": TOKEN}])
def test_incomplete_settings_are_refused(env):
    with pytest.raises(RuntimeError):
        load_settings(env)
