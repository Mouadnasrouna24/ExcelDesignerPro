from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from tests.conftest import csrf_headers, register_and_login


def test_expired_session_cookie_is_rejected(client: TestClient):
    register_and_login(client, "exp@example.com", "Password123!", "Exp")
    # Replace cookie with an expired token
    expired = create_access_token("1", expires_minutes=-10)
    client.cookies.set(settings.auth_cookie_name, expired)
    r = client.get("/api/auth/me")
    assert r.status_code == 401


def test_tampered_session_cookie_is_rejected(client: TestClient):
    client.cookies.set(settings.auth_cookie_name, "not-a-valid-token")
    r = client.get("/api/auth/me")
    assert r.status_code == 401


def test_state_changing_request_without_csrf_is_rejected(client: TestClient):
    register_and_login(client, "csrf@example.com", "Password123!", "CSRF")
    # Cookie exists but header missing
    r = client.post(
        "/api/records/client",
        json={"nom": "X", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 0, "statut": "Actif"},
    )
    assert r.status_code == 403
    assert "CSRF" in r.json()["detail"]


def test_state_changing_request_with_wrong_csrf_is_rejected(client: TestClient):
    register_and_login(client, "csrf2@example.com", "Password123!", "CSRF2")
    r = client.post(
        "/api/records/client",
        json={"nom": "X", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 0, "statut": "Actif"},
        headers={settings.csrf_header_name: "wrong-token"},
    )
    assert r.status_code == 403


def test_login_rate_limiting(client: TestClient):
    # Use a unique IP via X-Forwarded-For to avoid cross-test interference
    headers = {"X-Forwarded-For": "203.0.113.10"}
    for i in range(settings.rate_limit_login_per_minute):
        r = client.post(
            "/api/auth/login",
            json={"email": f"nobody{i}@example.com", "password": "Password123!"},
            headers=headers,
        )
        # invalid creds -> 401, but request counted
        assert r.status_code == 401
    r = client.post(
        "/api/auth/login",
        json={"email": "nobody99@example.com", "password": "Password123!"},
        headers=headers,
    )
    assert r.status_code == 429


def test_register_rate_limiting(client: TestClient):
    headers = {"X-Forwarded-For": "203.0.113.20"}
    for i in range(settings.rate_limit_register_per_minute):
        r = client.post(
            "/api/auth/register",
            json={"email": f"rl{i}@example.com", "password": "Password123!", "display_name": "RL"},
            headers=headers,
        )
        assert r.status_code == 201
    r = client.post(
        "/api/auth/register",
        json={"email": "rlx@example.com", "password": "Password123!", "display_name": "RL"},
        headers=headers,
    )
    assert r.status_code == 429
