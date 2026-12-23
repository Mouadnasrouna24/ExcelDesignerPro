from fastapi.testclient import TestClient

from app.core.config import settings
from tests.conftest import csrf_headers


def test_register_login_logout_me_flow(client: TestClient):
    r = client.post(
        "/api/auth/register",
        json={"email": "user1@example.com", "password": "Password123!", "display_name": "User One"},
    )
    assert r.status_code == 201
    data = r.json()
    assert data["user"]["email"] == "user1@example.com"
    assert settings.auth_cookie_name in client.cookies
    assert settings.csrf_cookie_name in client.cookies

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "user1@example.com"

    out = client.post("/api/auth/logout", headers=csrf_headers(client))
    assert out.status_code == 200
    me2 = client.get("/api/auth/me")
    assert me2.status_code == 401

    bad = client.post("/api/auth/login", json={"email": "user1@example.com", "password": "wrong"})
    assert bad.status_code == 401

    ok = client.post("/api/auth/login", json={"email": "user1@example.com", "password": "Password123!"})
    assert ok.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_register_rejects_duplicate_email(client: TestClient):
    payload = {"email": "dup@example.com", "password": "Password123!", "display_name": "Dup"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    # logout then try again
    client.post("/api/auth/logout")
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 409
