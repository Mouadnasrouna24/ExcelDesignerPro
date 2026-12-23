from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from tests.conftest import csrf_headers, register_and_login


def _create_invoice(client: TestClient, **overrides) -> dict:
    payload = {
        "nom": "Facture Test",
        "categorie": "Facture",
        "description": "description test",
        "date": "2026-03-15",
        "montant": 250.0,
        "statut": "Actif",
    }
    payload.update(overrides)
    response = client.post(
        "/api/records/facture",
        json=payload,
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client: TestClient, email: str, password: str) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def test_invoices_crud_flow(client: TestClient):
    register_and_login(client, "f1@example.com", "Password123!", "Invoice User")

    # Create first invoice -> FAC-001
    rec_a = _create_invoice(client, nom="Facture 2026-001", montant=1250.0)
    assert rec_a["business_id"] == "FAC-001"
    assert rec_a["entity_type"] == "facture"
    assert rec_a["nom"] == "Facture 2026-001"
    assert rec_a["categorie"] == "Facture"
    assert rec_a["date"] == "2026-03-15"
    assert rec_a["montant"] == 1250.0
    assert rec_a["statut"] == "Actif"

    # Create second invoice -> FAC-002 (sequential ID convention)
    rec_b = _create_invoice(client, nom="Avoir client", montant=0.0, statut="En attente")
    assert rec_b["business_id"] == "FAC-002"

    # List invoices (own only, newest first by DB id)
    listed = client.get("/api/records/facture", headers=csrf_headers(client))
    assert listed.status_code == 200
    ids = [r["business_id"] for r in listed.json()]
    assert ids == ["FAC-002", "FAC-001"]

    # Read single invoice
    got = client.get(f"/api/records/facture/{rec_a['id']}", headers=csrf_headers(client))
    assert got.status_code == 200
    assert got.json()["business_id"] == "FAC-001"

    # Update invoice
    upd = client.put(
        f"/api/records/facture/{rec_a['id']}",
        json={
            "nom": "Facture 2026-001 révisée",
            "categorie": "Avoir",
            "description": "modifiee",
            "date": "2026-04-01",
            "montant": 890.5,
            "statut": "Inactif",
        },
        headers=csrf_headers(client),
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["nom"] == "Facture 2026-001 révisée"
    assert upd.json()["business_id"] == "FAC-001"  # ID stable on update

    # Delete invoice
    dele = client.delete(f"/api/records/facture/{rec_b['id']}", headers=csrf_headers(client))
    assert dele.status_code == 200
    gone = client.get(f"/api/records/facture/{rec_b['id']}", headers=csrf_headers(client))
    assert gone.status_code == 404

    # Activity journal contains creation/modification/suppression
    act = client.get("/api/activity", headers=csrf_headers(client))
    assert act.status_code == 200
    actions = [e["action"] for e in act.json()]
    assert "Création" in actions
    assert "Modification" in actions
    assert "Suppression" in actions


def test_invoices_validation(client: TestClient):
    register_and_login(client, "fv@example.com", "Password123!", "Validator")

    def post(payload):
        return client.post(
            "/api/records/facture",
            json=payload,
            headers=csrf_headers(client),
        )

    # Pydantic rejects empty / missing nom (min_length=1)
    r = post({"categorie": "Facture", "date": "2026-01-01", "nom": ""})
    assert r.status_code == 422
    r = post({"categorie": "Facture", "date": "2026-01-01"})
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


def test_invoices_duplicate_nom_allowed(client: TestClient):
    """The original store does not restrict duplicate noms; each gets its own
    sequential business id."""
    register_and_login(client, "fd@example.com", "Password123!", "Dup User")
    first = _create_invoice(client, nom="Meme Nom")
    second = _create_invoice(client, nom="Meme Nom")
    assert first["business_id"] == "FAC-001"
    assert second["business_id"] == "FAC-002"
    assert first["id"] != second["id"]

    listed = client.get("/api/records/facture", headers=csrf_headers(client))
    noms = [r["nom"] for r in listed.json()]
    assert noms.count("Meme Nom") == 2


def test_invoices_cross_user_isolation(client: TestClient):
    register_and_login(client, "fa@example.com", "Password123!", "Iso A")
    rec_a = _create_invoice(client, nom="Secret Facture", categorie="Facture")

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "fb@example.com", "Password123!", "Iso B")

    # B cannot read A's invoice
    r = client.get(f"/api/records/facture/{rec_a['id']}", headers=csrf_headers(client))
    assert r.status_code == 404

    # B cannot modify A's invoice
    r = client.put(
        f"/api/records/facture/{rec_a['id']}",
        json={"nom": "Hacked", "categorie": "Autre", "description": "",
              "date": "2026-01-01", "montant": 0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 404

    # B cannot delete A's invoice
    r = client.delete(f"/api/records/facture/{rec_a['id']}", headers=csrf_headers(client))
    assert r.status_code == 404

    # B list does not contain A's invoice
    r = client.get("/api/records/facture", headers=csrf_headers(client))
    assert r.status_code == 200
    assert all(item["id"] != rec_a["id"] for item in r.json())

    # B invoice export excludes A's data
    x = client.get("/api/exports/records/facture.xlsx", headers=csrf_headers(client))
    assert x.status_code == 200
    assert b"Secret Facture" not in x.content

    # B backup excludes A's data
    bkp = client.get("/api/exports/backup.json", headers=csrf_headers(client))
    assert bkp.status_code == 200
    assert all(rec["nom"] != "Secret Facture" for rec in bkp.json()["records"])

    # A data still intact (use login, email already registered)
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "fa@example.com", "Password123!")
    own = client.get(f"/api/records/facture/{rec_a['id']}", headers=csrf_headers(client))
    assert own.status_code == 200
    assert own.json()["nom"] == "Secret Facture"


def test_invoices_dashboard_stats_after_changes(client: TestClient):
    register_and_login(client, "fs@example.com", "Password123!", "Stats")

    def dash():
        return client.get("/api/dashboard", headers=csrf_headers(client)).json()

    before = dash()
    assert before["stats"]["facture"]["total"] == 0

    _create_invoice(client, nom="Facture Active", montant=100, statut="Actif")
    _create_invoice(client, nom="Facture Inactive", montant=200, statut="Inactif")
    _create_invoice(client, nom="Facture Attente", montant=300, statut="En attente")

    after = dash()
    assert after["stats"]["facture"] == {
        "total": 3, "montant": 600.0, "actifs": 1,
        "inactifs": 1, "en_attente": 1,
    }
    assert after["total_records"] == before["total_records"] + 3
    assert after["cards"][4]["key"] == "facture"
    assert after["cards"][4]["value"] == "3"
    assert after["cards"][4]["chip"] == "▲ 1 actif(s)"
    # Revenue card reflects invoice amounts
    assert after["cards"][5]["key"] == "montant"
    assert after["cards"][5]["value"] == "600.00"
    assert after["cards"][5]["unit"] == "DH"

    # Delete one -> stats reflect removal
    listed = client.get("/api/records/facture", headers=csrf_headers(client))
    target = [r for r in listed.json() if r["nom"] == "Facture Inactive"][0]
    client.delete(f"/api/records/facture/{target['id']}", headers=csrf_headers(client))

    after_del = dash()
    assert after_del["stats"]["facture"]["total"] == 2
    assert after_del["stats"]["facture"]["montant"] == 400.0
    assert after_del["stats"]["facture"]["inactifs"] == 0
    assert after_del["total_amount"] == 400.0


def test_invoices_export_xlsx(client: TestClient):
    register_and_login(client, "fe@example.com", "Password123!", "Export")
    _create_invoice(client, nom="Export Invoice", categorie="Devis", montant=50.0)

    x = client.get("/api/exports/records/facture.xlsx", headers=csrf_headers(client))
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
    assert any("Export Invoice" in cell for cell in found), found
    assert any("Devis" in cell for cell in found), found

    # Empty entity: endpoint still generates a (valid, empty) workbook;
    # the GUI/client is responsible for refusing empty exports.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "fe2@example.com", "Password123!", "Export2")
    x2 = client.get("/api/exports/records/facture.xlsx", headers=csrf_headers(client))
    assert x2.status_code == 200
    assert x2.content[:2] == b"PK"
