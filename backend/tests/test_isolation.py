from fastapi.testclient import TestClient

from tests.conftest import csrf_headers, register_and_login


def _login(client: TestClient, email: str, password: str):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def test_user_a_cannot_read_modify_delete_or_export_user_b_data(client: TestClient):
    # User A creates data
    register_and_login(client, "a@example.com", "Password123!", "User A")
    create = client.post(
        "/api/records/client",
        json={
            "nom": "Client A",
            "categorie": "Entreprise",
            "description": "owned by A",
            "date": "2026-03-15",
            "montant": 100.0,
            "statut": "Actif",
        },
        headers=csrf_headers(client),
    )
    assert create.status_code == 201, create.text
    rec_a = create.json()
    rec_a_id = rec_a["id"]

    # A can read own record
    own = client.get(f"/api/records/client/{rec_a_id}")
    assert own.status_code == 200
    assert own.json()["nom"] == "Client A"

    # Switch to User B
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "b@example.com", "Password123!", "User B")

    # B cannot read A's record
    r = client.get(f"/api/records/client/{rec_a_id}")
    assert r.status_code == 404

    # B cannot modify A's record
    r = client.put(
        f"/api/records/client/{rec_a_id}",
        json={
            "nom": "Hacked",
            "categorie": "Entreprise",
            "description": "x",
            "date": "2026-03-15",
            "montant": 0,
            "statut": "Actif",
        },
        headers=csrf_headers(client),
    )
    assert r.status_code == 404

    # B cannot delete A's record
    r = client.delete(f"/api/records/client/{rec_a_id}", headers=csrf_headers(client))
    assert r.status_code == 404

    # B list does not contain A's record
    r = client.get("/api/records/client")
    assert r.status_code == 200
    assert all(item["id"] != rec_a_id for item in r.json())
    assert all(item["nom"] != "Client A" for item in r.json())

    # B export (xlsx) does not contain A's data
    x = client.get("/api/exports/records/client.xlsx")
    assert x.status_code == 200
    assert x.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    # XLSX is a zip; the uncompressed XML should not contain A's secret name
    assert b"Client A" not in x.content
    assert b"owned by A" not in x.content

    # B backup json does not contain A's data
    bkp = client.get("/api/exports/backup.json")
    assert bkp.status_code == 200
    body = bkp.json()
    assert all(rec["nom"] != "Client A" for rec in body["records"])

    # B activity/settings are isolated (no A actions)
    act = client.get("/api/activity")
    assert act.status_code == 200
    assert all("Client A" not in (item.get("details") or "") for item in act.json())

    # Switch back to A - data still intact
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "a@example.com", "Password123!")
    own2 = client.get(f"/api/records/client/{rec_a_id}")
    assert own2.status_code == 200
    assert own2.json()["nom"] == "Client A"

    # A export contains own data (ownership still correct after B's attempts)
    ax = client.get("/api/exports/records/client.xlsx")
    assert ax.status_code == 200
    assert ax.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert len(ax.content) > 1000  # non-empty workbook

    abkp = client.get("/api/exports/backup.json")
    assert abkp.status_code == 200
    names = [rec["nom"] for rec in abkp.json()["records"]]
    assert "Client A" in names


def test_user_a_cannot_delete_user_b_custom_template(client: TestClient):
    register_and_login(client, "ta@example.com", "Password123!", "A")
    r = client.post(
        "/api/templates/custom",
        json={"template_id": "mytpl", "name": "My Template", "definition": {"id": "mytpl", "name": "My Template"}},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "tb@example.com", "Password123!", "B")

    # B cannot delete A's template
    d = client.delete("/api/templates/custom/mytpl", headers=csrf_headers(client))
    assert d.status_code == 404

    # B list doesn't show it
    lst = client.get("/api/templates/custom")
    assert lst.status_code == 200
    assert all(t["template_id"] != "mytpl" for t in lst.json())

    # A still has it
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "ta@example.com", "Password123!")
    lst2 = client.get("/api/templates/custom")
    assert any(t["template_id"] == "mytpl" for t in lst2.json())
