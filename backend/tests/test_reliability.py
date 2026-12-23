import logging
import os
import time
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api import exports as exports_module
from app.core.config import Settings, settings
from app.core.limits import RequestBodyLimitMiddleware
from app.core.logging import SafeJsonFormatter
from app.core.rate_limit import RedisRateLimiter, create_rate_limiter
from app.core.temp_files import DEFAULT_PREFIX, TempFileManager, stream_temp_file
from tests.conftest import csrf_headers, register_and_login

_STRONG_TEST_SECRET = "unit-test-only-secret-0123456789abcdef"


def _create_record(client: TestClient, name: str) -> None:
    response = client.post(
        "/api/records/client",
        json={
            "nom": name,
            "categorie": "Autre",
            "description": "reliability test",
            "date": "2026-03-15",
            "montant": 100.0,
            "statut": "Actif",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text


# ── Shared rate limiting ────────────────────────────────────────────────────────


class _FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, int] = {}

    def eval(self, script: str, numkeys: int, key: str, ttl_ms: int) -> int:
        self.values[key] = self.values.get(key, 0) + 1
        return self.values[key]

    def scan_iter(self, match: str):
        prefix = match[:-1]
        return [key for key in self.values if key.startswith(prefix)]

    def delete(self, key: str) -> None:
        self.values.pop(key, None)


def _redis_limiter(client: object | None = None) -> RedisRateLimiter:
    limiter = RedisRateLimiter(
        "redis://unused",
        connect_timeout=0.1,
        socket_timeout=0.1,
    )
    limiter._client = client or _FakeRedis()
    return limiter


def test_redis_rate_limiter_is_shared_across_instances():
    shared = _FakeRedis()
    first = _redis_limiter(shared)
    second = _redis_limiter(shared)

    first.hit("login:203.0.113.1", 2, 60)
    first.hit("login:203.0.113.1", 2, 60)

    with pytest.raises(HTTPException) as exc_info:
        second.hit("login:203.0.113.1", 2, 60)

    assert exc_info.value.status_code == 429
    assert exc_info.value.detail == "Too many requests. Please try again later."


def test_redis_failure_fails_closed_without_leaking_error_text(caplog):
    class BrokenRedis:
        def eval(self, script: str, numkeys: int, key: str, ttl_ms: int):
            raise ConnectionError("password=hunter2 token=abc")

    limiter = _redis_limiter(BrokenRedis())
    app_logger = logging.getLogger("app")
    old_propagate = app_logger.propagate
    app_logger.propagate = True
    try:
        with caplog.at_level(logging.WARNING, logger="app"):
            with pytest.raises(HTTPException) as exc_info:
                limiter.hit("login:203.0.113.2", 10, 60)
    finally:
        app_logger.propagate = old_propagate

    assert exc_info.value.status_code == 503
    assert "secret" not in str(exc_info.value.detail).lower()
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "rate_limit_backend_unavailable" in logged
    assert "hunter2" not in logged
    assert "token=abc" not in logged


def test_production_config_rejects_memory_rate_limiter():
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            app_env="production",
            app_debug=False,
            cookie_secure=True,
            app_secret_key=_STRONG_TEST_SECRET,
            jwt_secret=_STRONG_TEST_SECRET,
            database_url="postgresql+psycopg://user:pass@db:5432/exceldesignerpro",
            cors_origins="https://app.example.com",
            trusted_hosts="app.example.com",
            trusted_proxies="10.0.0.0/8",
            rate_limit_backend="memory",
        )
    assert "RATE_LIMIT_BACKEND" in str(exc_info.value)


def test_create_rate_limiter_uses_redis_when_shared_mode_enabled():
    config = type(
        "Config",
        (),
        {
            "uses_shared_rate_limit": True,
            "redis_url": "redis://cache:6379/0",
            "redis_connect_timeout_seconds": 0.1,
            "redis_socket_timeout_seconds": 0.1,
        },
    )()
    assert isinstance(create_rate_limiter(config), RedisRateLimiter)


# ── Request/upload/export limits ────────────────────────────────────────────────


def test_request_body_limit_rejects_oversized_payload():
    app = FastAPI()
    app.add_middleware(RequestBodyLimitMiddleware, max_bytes=16)

    @app.post("/echo")
    async def echo(request: Request) -> dict[str, int]:
        body = await request.body()
        return {"length": len(body)}

    with TestClient(app) as client:
        ok = client.post("/echo", content=b"x" * 16)
        assert ok.status_code == 200
        assert ok.json() == {"length": 16}

        too_large = client.post("/echo", content=b"x" * 17)
        assert too_large.status_code == 413
        assert "too large" in too_large.json()["detail"]


def test_upload_limit_rejects_oversized_template_import(client: TestClient, monkeypatch):
    register_and_login(client, "rel-upload@example.com", "Password123!", "Upload")
    monkeypatch.setattr(settings, "max_upload_bytes", 16)

    response = client.post(
        "/api/templates/custom/import",
        files={"file": ("template.json", b"x" * 17, "application/json")},
        headers=csrf_headers(client),
    )
    assert response.status_code == 413
    assert "volumineux" in response.json()["detail"]


def test_export_record_count_limit_returns_413(client: TestClient, monkeypatch):
    register_and_login(client, "rel-count@example.com", "Password123!", "Count")
    _create_record(client, "A")
    _create_record(client, "B")
    monkeypatch.setattr(settings, "max_export_records", 1)

    response = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert response.status_code == 413
    assert "1 enregistrements" in response.json()["detail"]


def test_export_selected_ids_limit_returns_413(client: TestClient, monkeypatch):
    register_and_login(client, "rel-ids@example.com", "Password123!", "Ids")
    monkeypatch.setattr(settings, "max_export_selected_ids", 1)

    response = client.post(
        "/api/exports/records/client.xlsx",
        json={"ids": ["one", "two"]},
        headers=csrf_headers(client),
    )
    assert response.status_code == 413
    assert "sélectionnés" in response.json()["detail"]


# ── Temporary resource cleanup ──────────────────────────────────────────────────


def test_temp_file_sweep_and_stream_cleanup(tmp_path: Path):
    manager = TempFileManager(directory=str(tmp_path), ttl_seconds=0)
    stale = tmp_path / f"{DEFAULT_PREFIX}stale.tmp"
    stale.write_bytes(b"old")
    old_time = time.time() - 100
    os.utime(stale, (old_time, old_time))

    path = manager.create(".txt")
    assert not stale.exists()
    Path(path).write_bytes(b"payload")

    app = FastAPI()

    @app.get("/file")
    def download():
        return stream_temp_file(path, media_type="text/plain", filename="f.txt")

    with TestClient(app) as client:
        response = client.get("/file")
        assert response.status_code == 200
        assert response.content == b"payload"

    assert not os.path.exists(path)


def test_export_generation_failure_removes_temp_file(client: TestClient, monkeypatch, tmp_path):
    register_and_login(client, "rel-clean@example.com", "Password123!", "Clean")
    _create_record(client, "Cleanup")
    monkeypatch.setattr(settings, "temp_dir", str(tmp_path))

    def _boom(*args, **kwargs):
        raise RuntimeError("secret-token-should-not-leak")

    monkeypatch.setattr(exports_module, "export_all_to_excel", _boom)

    response = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert response.status_code == 500
    assert "secret-token-should-not-leak" not in response.text
    assert list(tmp_path.glob(f"{DEFAULT_PREFIX}*")) == []


# ── Failure handling and safe logging ───────────────────────────────────────────


def test_notification_failure_does_not_break_export_and_logs_safely(
    client: TestClient, monkeypatch, caplog
):
    register_and_login(client, "rel-notify@example.com", "Password123!", "Notify")
    _create_record(client, "Notify")

    def _boom(*args, **kwargs):
        raise RuntimeError("password=hunter2 token=abc private@example.com")

    monkeypatch.setattr(exports_module, "create_notification", _boom)

    app_logger = logging.getLogger("app")
    app_logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.WARNING, logger="app"):
            response = client.post(
                "/api/exports/records/client.pdf", headers=csrf_headers(client)
            )
    finally:
        app_logger.removeHandler(caplog.handler)

    assert response.status_code == 200, response.text
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "notification_failed" in logged
    for leaked in ("hunter2", "token=abc", "private@example.com", "RuntimeError"):
        assert leaked not in logged


def test_safe_json_formatter_drops_non_allowlisted_fields():
    formatter = SafeJsonFormatter()
    record = logging.LogRecord(
        name="app.test",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="%s",
        args=("stable_event",),
        exc_info=None,
    )
    record.event = "stable_event"
    record.password = "must-not-appear"
    record.token = "must-not-appear"

    output = formatter.format(record)
    assert "stable_event" in output
    assert "must-not-appear" not in output
