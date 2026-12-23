from fastapi.testclient import TestClient

from app.api import health as health_module
from app.main import create_app


def test_liveness_endpoints_do_not_touch_db(monkeypatch):
    def _boom():
        raise AssertionError("Liveness must not access the database")

    monkeypatch.setattr(health_module, "SessionLocal", _boom)

    with TestClient(create_app()) as client:
        for path in ("/api/health", "/api/health/live"):
            response = client.get(path)
            assert response.status_code == 200, response.text
            assert response.json()["status"] == "ok"


def test_readiness_returns_ready_with_database(client: TestClient):
    response = client.get("/api/health/ready")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ready"


def test_readiness_returns_503_when_database_fails(monkeypatch):
    class BrokenSession:
        def __enter__(self):
            raise RuntimeError("db unavailable")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(health_module, "SessionLocal", BrokenSession)

    with TestClient(create_app()) as client:
        response = client.get("/api/health/ready")
        assert response.status_code == 503, response.text
        assert response.json()["status"] == "unavailable"
        assert "db unavailable" not in response.text


def test_unknown_host_header_is_rejected():
    with TestClient(create_app()) as client:
        response = client.get("/api/health/live", headers={"Host": "evil.example"})
        assert response.status_code == 400
