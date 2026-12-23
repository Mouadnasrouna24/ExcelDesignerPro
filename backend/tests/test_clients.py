from fastapi.testclient import TestClient
from io import BytesIO
from openpyxl import load_workbook

from tests.conftest import csrf_headers, register_and_login


def _create_client(client: TestClient, **overrides) -> dict:
    payload = {
        "nom": "Client Test",
        "categorie": "Entreprise",
        "description": "description test",
        "date": "2026-03-15",
        "montant": 100.0,
        "statut": "Actif",
    }
    payload.update(overrides)
    response = client.post(
        "/api/records/client",
        json=payload,
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client: TestClient, email: str, password: str) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def test_clients_crud_flow(client: TestClient):
    register_and_login(client, "c1@example.com", "Password123!", "Client User")

    # Create first client -> CLI-001
    rec_a = _create_client(client, nom="Alpha SARL", montant=250.0)
    assert rec_a["business_id"] == "CLI-001"
    assert rec_a["entity_type"] == "client"
    assert rec_a["nom"] == "Alpha SARL"
    assert rec_a["categorie"] == "Entreprise"
    assert rec_a["date"] == "2026-03-15"
    assert rec_a["montant"] == 250.0
    assert rec_a["statut"] == "Actif"

    # Create second client -> CLI-002 (sequential ID convention)
    rec_b = _create_client(client, nom="Beta", montant=0.0, statut="En attente")
    assert rec_b["business_id"] == "CLI-002"

    # List clients (own only, newest first by DB id)
    listed = client.get("/api/records/client", headers=csrf_headers(client))
    assert listed.status_code == 200
    ids = [r["business_id"] for r in listed.json()]
    assert ids == ["CLI-002", "CLI-001"]

    # Read single client
    got = client.get(f"/api/records/client/{rec_a['id']}", headers=csrf_headers(client))
    assert got.status_code == 200
    assert got.json()["business_id"] == "CLI-001"

    # Update client
    upd = client.put(
        f"/api/records/client/{rec_a['id']}",
        json={
            "nom": "Alpha Modifiee",
            "categorie": "PME",
            "description": "modifiee",
            "date": "2026-04-01",
            "montant": 300.5,
            "statut": "Inactif",
        },
        headers=csrf_headers(client),
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["nom"] == "Alpha Modifiee"
    assert upd.json()["business_id"] == "CLI-001"  # ID stable on update

    # Delete client
    dele = client.delete(f"/api/records/client/{rec_b['id']}", headers=csrf_headers(client))
    assert dele.status_code == 200
    gone = client.get(f"/api/records/client/{rec_b['id']}", headers=csrf_headers(client))
    assert gone.status_code == 404

    # Activity journal contains creation/modification/suppression
    act = client.get("/api/activity", headers=csrf_headers(client))
    assert act.status_code == 200
    actions = [e["action"] for e in act.json()]
    assert "Création" in actions
    assert "Modification" in actions
    assert "Suppression" in actions


def test_clients_validation(client: TestClient):
    register_and_login(client, "cv@example.com", "Password123!", "Validator")

    def post(payload):
        return client.post(
            "/api/records/client",
            json=payload,
            headers=csrf_headers(client),
        )

    # Pydantic rejects empty / missing nom (min_length=1)
    r = post({"categorie": "Autre", "date": "2026-01-01", "nom": ""})
    assert r.status_code == 422
    r = post({"categorie": "Autre", "date": "2026-01-01"})
    assert r.status_code == 422

    # Business logic rejects invalid date format (passes pydantic shape)
    r = post({"nom": "X", "date": "15/03/2026"})
    assert r.status_code == 400
    assert "date" in r.json()["detail"].lower()

    # Business logic rejects invalid statut
    r = post({"nom": "X", "date": "2026-01-01", "statut": "Inconnu"})
    assert r.status_code == 400
    assert "statut" in r.json()["detail"].lower()

    # Valid record still created
    r = post({"nom": "Valide", "date": "2026-01-01"})
    assert r.status_code == 201, r.text


def test_clients_duplicate_nom_allowed(client: TestClient):
    """The original store does not restrict duplicate noms; each gets its own
    sequential business id."""
    register_and_login(client, "cd@example.com", "Password123!", "Dup User")
    first = _create_client(client, nom="Meme Nom")
    second = _create_client(client, nom="Meme Nom")
    assert first["business_id"] == "CLI-001"
    assert second["business_id"] == "CLI-002"
    assert first["id"] != second["id"]

    listed = client.get("/api/records/client", headers=csrf_headers(client))
    noms = [r["nom"] for r in listed.json()]
    assert noms.count("Meme Nom") == 2


def test_clients_cross_user_isolation(client: TestClient):
    register_and_login(client, "iso-a@example.com", "Password123!", "Iso A")
    rec_a = _create_client(client, nom="Secret A", categorie="Entreprise")

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "iso-b@example.com", "Password123!", "Iso B")

    # B cannot read A's client
    r = client.get(f"/api/records/client/{rec_a['id']}", headers=csrf_headers(client))
    assert r.status_code == 404

    # B cannot modify A's client
    r = client.put(
        f"/api/records/client/{rec_a['id']}",
        json={"nom": "Hacked", "categorie": "Autre", "description": "",
              "date": "2026-01-01", "montant": 0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 404

    # B cannot delete A's client
    r = client.delete(f"/api/records/client/{rec_a['id']}", headers=csrf_headers(client))
    assert r.status_code == 404

    # B list does not contain A's client
    r = client.get("/api/records/client", headers=csrf_headers(client))
    assert r.status_code == 200
    assert all(item["id"] != rec_a["id"] for item in r.json())

    # B client export excludes A's data
    x = client.get("/api/exports/records/client.xlsx", headers=csrf_headers(client))
    assert x.status_code == 200
    assert b"Secret A" not in x.content

    # B backup excludes A's data
    bkp = client.get("/api/exports/backup.json", headers=csrf_headers(client))
    assert bkp.status_code == 200
    assert all(rec["nom"] != "Secret A" for rec in bkp.json()["records"])

    # A data still intact (use login, email already registered)
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "iso-a@example.com", "Password123!")
    own = client.get(f"/api/records/client/{rec_a['id']}", headers=csrf_headers(client))
    assert own.status_code == 200
    assert own.json()["nom"] == "Secret A"


def test_clients_dashboard_stats_after_changes(client: TestClient):
    register_and_login(client, "ds@example.com", "Password123!", "Stats")

    def dash():
        return client.get("/api/dashboard", headers=csrf_headers(client)).json()

    before = dash()
    assert before["stats"]["client"]["total"] == 0

    _create_client(client, nom="Client Actif", montant=100, statut="Actif")
    _create_client(client, nom="Client Inactif", montant=200, statut="Inactif")
    _create_client(client, nom="Client Attente", montant=300, statut="En attente")

    after = dash()
    assert after["stats"]["client"] == {
        "total": 3, "montant": 600.0, "actifs": 1,
        "inactifs": 1, "en_attente": 1,
    }
    assert after["total_records"] == before["total_records"] + 3
    assert after["cards"][1]["key"] == "client"
    assert after["cards"][1]["value"] == "3"
    assert after["cards"][1]["chip"] == "▲ 1 actif(s)"

    # Delete one -> stats reflect removal
    listed = client.get("/api/records/client", headers=csrf_headers(client))
    target = [r for r in listed.json() if r["nom"] == "Client Inactif"][0]
    client.delete(f"/api/records/client/{target['id']}", headers=csrf_headers(client))

    after_del = dash()
    assert after_del["stats"]["client"]["total"] == 2
    assert after_del["stats"]["client"]["montant"] == 400.0
    assert after_del["stats"]["client"]["inactifs"] == 0


def test_clients_export_xlsx(client: TestClient):
    register_and_login(client, "ce@example.com", "Password123!", "Export")
    _create_client(client, nom="Export Client", categorie="PME", montant=50.0)

    x = client.get("/api/exports/records/client.xlsx", headers=csrf_headers(client))
    assert x.status_code == 200
    assert x.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert x.content[:2] == b"PK"
    wb = load_workbook(BytesIO(x.content))
    found = []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if cell is not None:
                    found.append(str(cell))
    assert any("Export Client" in cell for cell in found), found
    assert any("PME" in cell for cell in found), found

    # Empty entity: endpoint still generates a (valid, empty) workbook;
    # the GUI/client is responsible for refusing empty exports.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "ce2@example.com", "Password123!", "Export2")
    x2 = client.get("/api/exports/records/client.xlsx", headers=csrf_headers(client))
    assert x2.status_code == 200
    assert x2.content[:2] == b"PK"
