import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, load_settings
from app.db import Database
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
    assert body["database"] == {"ok": True, "schemaVersion": "0002"}


def test_startup_is_recorded_in_history(client):
    body = client.get("/api/operations", headers=AUTH).json()
    assert [row["kind"] for row in body] == ["app.start"]


def test_operation_limit_is_bounded(client):
    assert client.get("/api/operations?limit=501", headers=AUTH).status_code == 422


def test_migrate_is_idempotent_and_keeps_data(tmp_path):
    db = Database(tmp_path / "a.db")
    db.migrate()
    db.record_operation("x", "success")
    db.migrate()
    assert len(db.list_operations(10)) == 1


def test_database_from_version_0_2_is_upgraded_with_its_history(tmp_path):
    path = tmp_path / "a.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE operations (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, "
        "kind TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('success','failure')), "
        "detail TEXT NOT NULL DEFAULT ''); PRAGMA user_version = 1;"
        "INSERT INTO operations (created_at, kind, status) VALUES ('2026-01-01', 'old', 'success');"
    )
    conn.close()
    db = Database(path)
    db.migrate()
    db.record_operation("y", "blocked")
    assert [r["kind"] for r in db.list_operations(10)] == ["y", "old"]
    assert (tmp_path / "a.db.bak").exists()


def test_damaged_database_is_set_aside(tmp_path):
    path = tmp_path / "a.db"
    path.write_bytes(b"not a database" * 100)
    db = Database(path)
    db.migrate()
    assert db.recovered_from and db.recovered_from.exists()
    assert db.list_operations(1) == []


def test_newer_database_is_refused(tmp_path):
    db = Database(tmp_path / "a.db")
    db.migrate()
    conn = sqlite3.connect(db.path)
    conn.execute("UPDATE alembic_version SET version_num = '9999'")
    conn.commit()
    conn.close()
    with pytest.raises(RuntimeError, match="newer version"):
        Database(db.path).migrate()


@pytest.mark.parametrize("env", [{}, {"MOS_API_TOKEN": "short"}, {"MOS_API_TOKEN": TOKEN}])
def test_incomplete_settings_are_refused(env):
    with pytest.raises(RuntimeError):
        load_settings(env)
