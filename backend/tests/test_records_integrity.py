from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from tests.conftest import csrf_headers, register_and_login


def _login(client: TestClient, email: str, password: str) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def test_create_record_rejects_invalid_montant(client: TestClient) -> None:
    register_and_login(client, "montantc@example.com", "Pass12345!", "Montant Create")

    # Negative values (normal JSON)
    for montant in [-1, -0.01, -9999]:
        r = client.post(
            "/api/records/client",
            json={
                "nom": "Bad Montant",
                "categorie": "Autre",
                "description": "",
                "date": "2026-03-15",
                "montant": montant,
                "statut": "Actif",
            },
            headers=csrf_headers(client),
        )
        assert r.status_code == 400, (montant, r.status_code, r.text)
        assert "montant" in r.json()["detail"].lower()

    # NaN / Infinity (non-standard JSON tokens accepted by Python parser)
    headers = {**csrf_headers(client), "Content-Type": "application/json"}
    for token in ["NaN", "Infinity", "-Infinity"]:
        body = (
            '{"nom":"Bad Montant","categorie":"Autre","description":"","date":"2026-03-15",'
            f'"montant":{token},"statut":"Actif"}}'
        )
        r = client.post("/api/records/client", content=body.encode("utf-8"), headers=headers)
        assert r.status_code == 400, (token, r.status_code, r.text)
        assert "montant" in r.json()["detail"].lower()


def test_update_record_rejects_invalid_montant(client: TestClient) -> None:
    register_and_login(client, "montantu@example.com", "Pass12345!", "Montant Update")

    create = client.post(
        "/api/records/client",
        json={
            "nom": "Good",
            "categorie": "Autre",
            "description": "",
            "date": "2026-03-15",
            "montant": 10.0,
            "statut": "Actif",
        },
        headers=csrf_headers(client),
    )
    assert create.status_code == 201, create.text
    rec_id = create.json()["id"]

    for montant in [-5, -0.01]:
        r = client.put(
            f"/api/records/client/{rec_id}",
            json={
                "nom": "Good",
                "categorie": "Autre",
                "description": "",
                "date": "2026-03-15",
                "montant": montant,
                "statut": "Actif",
            },
            headers=csrf_headers(client),
        )
        assert r.status_code == 400, (montant, r.status_code, r.text)
        assert "montant" in r.json()["detail"].lower()

    headers = {**csrf_headers(client), "Content-Type": "application/json"}
    for token in ["NaN", "Infinity", "-Infinity"]:
        body = (
            '{"nom":"Good","categorie":"Autre","description":"","date":"2026-03-15",'
            f'"montant":{token},"statut":"Actif"}}'
        )
        r = client.put(f"/api/records/client/{rec_id}", content=body.encode("utf-8"), headers=headers)
        assert r.status_code == 400, (token, r.status_code, r.text)
        assert "montant" in r.json()["detail"].lower()

    # Record remains unchanged after rejected updates.
    got = client.get(f"/api/records/client/{rec_id}")
    assert got.status_code == 200
    assert got.json()["montant"] == 10.0


def test_create_record_retries_on_business_id_collision(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "retry@example.com", "Pass12345!", "Retry")

    first = client.post(
        "/api/records/client",
        json={"nom": "First", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 1.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert first.status_code == 201, first.text
    assert first.json()["business_id"] == "CLI-001"

    import app.api.records as records_api

    real = records_api._next_business_id
    calls = {"n": 0}

    def flaky(db, user_id, entity_type):
        calls["n"] += 1
        if calls["n"] == 1:
            # Force a collision with existing CLI-001; endpoint should rollback and retry.
            return "CLI-001"
        return real(db, user_id, entity_type)

    monkeypatch.setattr(records_api, "_next_business_id", flaky)

    second = client.post(
        "/api/records/client",
        json={"nom": "Second", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 2.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert second.status_code == 201, second.text
    assert second.json()["business_id"] == "CLI-002"
    assert calls["n"] >= 2

    rows = client.get("/api/records/client")
    assert rows.status_code == 200
    ids = sorted([r["business_id"] for r in rows.json()])
    assert ids == ["CLI-001", "CLI-002"]


def test_create_record_returns_controlled_conflict_after_retry_exhaustion(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "retryfail@example.com", "Pass12345!", "Retry Fail")

    first = client.post(
        "/api/records/client",
        json={"nom": "First", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 1.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert first.status_code == 201, first.text

    import app.api.records as records_api

    def always_collide(db, user_id, entity_type):
        return "CLI-001"

    monkeypatch.setattr(records_api, "_next_business_id", always_collide)

    second = client.post(
        "/api/records/client",
        json={"nom": "Second", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 2.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert second.status_code == 409, second.text
    assert "unique record id" in second.json()["detail"].lower()

    rows = client.get("/api/records/client")
    assert rows.status_code == 200
    assert len(rows.json()) == 1


def test_record_ids_are_unique_per_user_and_entity(client: TestClient) -> None:
    register_and_login(client, "ida@example.com", "Pass12345!", "User A")
    for entity in ["client", "produit", "stock", "facture"]:
        for name in ["One", "Two"]:
            r = client.post(
                f"/api/records/{entity}",
                json={"nom": name, "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 1.0, "statut": "Actif"},
                headers=csrf_headers(client),
            )
            assert r.status_code == 201, (entity, r.text)

    # Different users get independent sequences.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "idb@example.com", "Pass12345!", "User B")
    r = client.post(
        "/api/records/client",
        json={"nom": "Other User", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 1.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text
    assert r.json()["business_id"] == "CLI-001"

    # Original user's records remain intact and isolated.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "ida@example.com", "Pass12345!")
    clients = client.get("/api/records/client").json()
    assert sorted([c["business_id"] for c in clients]) == ["CLI-001", "CLI-002"]
