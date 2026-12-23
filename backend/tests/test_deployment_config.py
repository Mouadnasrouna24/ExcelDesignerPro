import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.core.proxy import TrustedProxyMiddleware
from app.core.rate_limit import client_ip

# Dummy test-only value; not a deployed secret.
_STRONG_TEST_SECRET = "unit-test-only-secret-0123456789abcdef"


def test_production_config_rejects_insecure_defaults(monkeypatch):
    for name in (
        "APP_SECRET_KEY",
        "JWT_SECRET",
        "APP_DEBUG",
        "COOKIE_SECURE",
        "CORS_ORIGINS",
        "TRUSTED_HOSTS",
        "TRUSTED_PROXIES",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            app_env="production",
            database_url="postgresql+psycopg://user:pass@localhost:5432/db",
        )

    message = str(exc_info.value)
    assert "APP_DEBUG" in message
    assert "COOKIE_SECURE" in message
    assert "CORS_ORIGINS" in message
    assert "TRUSTED_HOSTS" in message
    assert "jwt_secret" in message


def test_production_config_accepts_explicit_secure_values():
    config = Settings(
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
    )

    assert config.cors_origins_list == ["https://app.example.com"]
    assert config.trusted_hosts_list == ["app.example.com"]
    assert config.trusted_proxies_list == ["10.0.0.0/8"]


def _ip_echo_app() -> FastAPI:
    app = FastAPI()

    @app.get("/ip")
    def ip_echo(request: Request) -> dict[str, str]:
        return {"ip": client_ip(request)}

    return app


def test_client_ip_ignores_forwarded_header_without_trusted_proxy(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxies", "")

    with TestClient(_ip_echo_app()) as client:
        response = client.get("/ip", headers={"X-Forwarded-For": "203.0.113.9"})
        assert response.status_code == 200
        assert response.json()["ip"] != "203.0.113.9"


def test_client_ip_uses_forwarded_header_from_trusted_proxy(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxies", "testserver,testclient")

    with TestClient(_ip_echo_app()) as client:
        response = client.get("/ip", headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.1"})
        assert response.status_code == 200
        assert response.json()["ip"] == "203.0.113.9"


def _proxy_echo_app(trusted: list[str]) -> FastAPI:
    app = FastAPI()
    app.add_middleware(TrustedProxyMiddleware, trusted_hosts=trusted)

    @app.get("/peer")
    def peer_echo(request: Request) -> dict[str, str]:
        return {
            "ip": request.client.host if request.client else "unknown",
            "scheme": request.url.scheme,
        }

    return app


def test_proxy_middleware_ignores_forwarded_headers_from_untrusted_peer():
    with TestClient(_proxy_echo_app([])) as client:
        response = client.get(
            "/peer",
            headers={"X-Forwarded-For": "203.0.113.9", "X-Forwarded-Proto": "https"},
        )
        assert response.status_code == 200
        assert response.json()["ip"] != "203.0.113.9"
        assert response.json()["scheme"] == "http"


def test_proxy_middleware_accepts_forwarded_headers_from_trusted_peer():
    with TestClient(_proxy_echo_app(["testclient"])) as client:
        response = client.get(
            "/peer",
            headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.1", "X-Forwarded-Proto": "https"},
        )
        assert response.status_code == 200
        assert response.json() == {"ip": "203.0.113.9", "scheme": "https"}
