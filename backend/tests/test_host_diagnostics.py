"""Focused tests for the temporary TrustedHost diagnostics.

Canary values below are dummy test-only strings, not deployed secrets.
"""

import logging
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import Scope

from app.core.config import settings
from app.core.host_diagnostics import DiagnosticTrustedHostMiddleware, log_effective_trusted_hosts
from app.core.logging import SafeJsonFormatter

_CANARY_SETTINGS = {
    "database_url": "CANARY_DATABASE_URL_VALUE",
    "app_secret_key": "CANARY_APP_SECRET_KEY_VALUE",
    "jwt_secret": "CANARY_JWT_SECRET_VALUE",
    "redis_url": "CANARY_REDIS_URL_VALUE",
}
_CANARY_HEADERS = {
    "Cookie": "CANARY_COOKIE_VALUE",
    "Authorization": "Bearer CANARY_AUTH_HEADER_VALUE",
    "X-Forwarded-For": "203.0.113.9",
    "X-Forwarded-Host": "CANARY_FORWARDED_HOST_VALUE",
    "X-Forwarded-Proto": "https",
}
_SENSITIVE_TOKENS = (
    *_CANARY_SETTINGS.values(),
    "CANARY_COOKIE_VALUE",
    "CANARY_AUTH_HEADER_VALUE",
    "CANARY_FORWARDED_HOST_VALUE",
    "DATABASE_URL",
    "APP_SECRET_KEY",
    "JWT_SECRET",
    "REDIS_URL",
    "Cookie",
    "Authorization",
    "X-Forwarded",
)


def _install_canary_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in _CANARY_SETTINGS.items():
        monkeypatch.setattr(settings, name, value, raising=False)


class _CollectHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.formatter = SafeJsonFormatter()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(self.format(record))


@pytest.fixture()
def diagnostic_logs() -> Iterator[list[str]]:
    from app.core import host_diagnostics

    handler = _CollectHandler()
    host_diagnostics.logger.addHandler(handler)
    try:
        yield handler.lines
    finally:
        host_diagnostics.logger.removeHandler(handler)


def _diagnostic_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(DiagnosticTrustedHostMiddleware, allowed_hosts=["allowed.example.com"])

    @app.get("/ping")
    def ping() -> dict[str, bool]:
        return {"ok": True}

    return app


def test_rejection_logs_only_host_header(monkeypatch, diagnostic_logs):
    _install_canary_settings(monkeypatch)
    with TestClient(_diagnostic_app()) as client:
        response = client.get(
            "/ping",
            headers={"Host": "rejected.example.com", **_CANARY_HEADERS},
        )

    assert response.status_code == 400
    assert response.text == "Invalid host header"
    assert len(diagnostic_logs) == 1
    line = diagnostic_logs[0]
    assert "trusted_host_rejected host=rejected.example.com" in line
    for token in _SENSITIVE_TOKENS:
        assert token not in line


def test_allowed_host_is_not_logged(monkeypatch, diagnostic_logs):
    _install_canary_settings(monkeypatch)
    with TestClient(_diagnostic_app()) as client:
        response = client.get("/ping", headers={"Host": "allowed.example.com", **_CANARY_HEADERS})

    assert response.status_code == 200
    assert diagnostic_logs == []


def test_startup_log_exposes_only_effective_trusted_hosts(monkeypatch, diagnostic_logs):
    _install_canary_settings(monkeypatch)
    log_effective_trusted_hosts(["app.example.com", "*.example.org"])

    assert len(diagnostic_logs) == 1
    line = diagnostic_logs[0]
    assert "trusted_hosts_effective=app.example.com,*.example.org" in line
    for token in _SENSITIVE_TOKENS:
        assert token not in line


def test_host_validation_behavior_is_unchanged():
    def build_app(middleware) -> FastAPI:
        app = FastAPI()
        app.add_middleware(middleware, allowed_hosts=["allowed.example.com"])

        @app.get("/ping")
        def ping() -> dict[str, bool]:
            return {"ok": True}

        return app

    with (
        TestClient(build_app(TrustedHostMiddleware)) as baseline,
        TestClient(build_app(DiagnosticTrustedHostMiddleware)) as diagnostic,
    ):
        for host in ("allowed.example.com", "allowed.example.com:443", "rejected.example.com"):
            base = baseline.get("/ping", headers={"Host": host})
            actual = diagnostic.get("/ping", headers={"Host": host})
            assert (actual.status_code, actual.text) == (base.status_code, base.text)


def test_websocket_rejection_logs_only_host_header(monkeypatch, diagnostic_logs):
    import asyncio

    _install_canary_settings(monkeypatch)
    middleware = DiagnosticTrustedHostMiddleware(app=None, allowed_hosts=["allowed.example.com"])
    sent: list[dict] = []

    async def receive() -> dict:
        return {"type": "websocket.connect"}

    async def send(message: dict) -> None:
        sent.append(message)

    scope: Scope = {
        "type": "websocket",
        "headers": [
            (b"host", b"rejected.example.com"),
            (b"authorization", b"Bearer CANARY_AUTH_HEADER_VALUE"),
            (b"cookie", b"CANARY_COOKIE_VALUE"),
            (b"x-forwarded-host", b"CANARY_FORWARDED_HOST_VALUE"),
        ],
    }
    asyncio.run(middleware(scope, receive, send))

    assert any(
        m.get("status") == 400
        for m in sent
        if m["type"] == "websocket.http.response.start"
    )
    assert any(
        m.get("body") == b"Invalid host header"
        for m in sent
        if m["type"] == "websocket.http.response.body"
    )
    assert len(diagnostic_logs) == 1
    line = diagnostic_logs[0]
    assert "trusted_host_rejected host=rejected.example.com" in line
    for token in _SENSITIVE_TOKENS:
        assert token not in line
