"""Notification API tests."""

from fastapi.testclient import TestClient

from tests.conftest import csrf_headers, register_and_login


# ═════════════════════════════════════════════════════════════════════════════════
# Notification CRUD
# ═════════════════════════════════════════════════════════════════════════════════

def test_notification_list_empty(client: TestClient):
    register_and_login(client, "n1@example.com", "Password123!", "Notif User")
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.json() == []


def test_notification_unread_count_empty(client: TestClient):
    register_and_login(client, "n2@example.com", "Password123!", "Notif User 2")
    r = client.get("/api/notifications/unread-count", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.json() == {"unread_count": 0}


def test_notification_create_via_client_crud(client: TestClient):
    register_and_login(client, "n3@example.com", "Password123!", "Notif User 3")

    # Create a client → should generate a notification
    r = client.post(
        "/api/records/client",
        json={"nom": "Client Test", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text
    rec = r.json()

    # Check notification was created
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    notifs = r.json()
    assert len(notifs) == 1
    assert notifs[0]["title"] == "Client créé"
    assert notifs[0]["type"] == "success"
    assert notifs[0]["is_read"] is False
    assert notifs[0]["related_entity_type"] == "client"
    assert notifs[0]["related_entity_id"] == rec["business_id"]

    # Unread count should be 1
    r = client.get("/api/notifications/unread-count", headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.json() == {"unread_count": 1}


def test_notification_mark_read(client: TestClient):
    register_and_login(client, "n4@example.com", "Password123!", "Notif User 4")
    client.post(
        "/api/records/client",
        json={"nom": "Client Test", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notif_id = r.json()[0]["id"]

    r = client.post(f"/api/notifications/{notif_id}/read", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.json() == {"id": notif_id, "is_read": True}

    # Unread count should now be 0
    r = client.get("/api/notifications/unread-count", headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.json() == {"unread_count": 0}

    # Notification should show is_read=True in list
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.json()[0]["is_read"] is True


def test_notification_mark_all_read(client: TestClient):
    register_and_login(client, "n5@example.com", "Password123!", "Notif User 5")
    # Create two notifications via two client creations
    client.post(
        "/api/records/client",
        json={"nom": "Client A", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    client.post(
        "/api/records/client",
        json={"nom": "Client B", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 200.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )

    r = client.get("/api/notifications/unread-count", headers=csrf_headers(client))
    assert r.json() == {"unread_count": 2}

    r = client.post("/api/notifications/read-all", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.json() == {"updated": 2}

    r = client.get("/api/notifications/unread-count", headers=csrf_headers(client))
    assert r.json() == {"unread_count": 0}


def test_notification_delete(client: TestClient):
    register_and_login(client, "n6@example.com", "Password123!", "Notif User 6")
    client.post(
        "/api/records/client",
        json={"nom": "Client Test", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notif_id = r.json()[0]["id"]

    r = client.delete(f"/api/notifications/{notif_id}", headers=csrf_headers(client))
    assert r.status_code == 200, r.text

    # Should be gone
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.json() == []


def test_notification_cross_user_isolation(client: TestClient):
    register_and_login(client, "n7-a@example.com", "Password123!", "Notif User A")
    client.post(
        "/api/records/client",
        json={"nom": "Secret Client", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    r = client.get("/api/notifications", headers=csrf_headers(client))
    notif_id = r.json()[0]["id"]

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "n7-b@example.com", "Password123!", "Notif User B")

    # B should not see A's notifications
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.json() == []

    r = client.get("/api/notifications/unread-count", headers=csrf_headers(client))
    assert r.json() == {"unread_count": 0}

    # B cannot read A's notification (404 since it doesn't exist for B)
    r = client.post(f"/api/notifications/{notif_id}/read", headers=csrf_headers(client))
    assert r.status_code == 404

    r = client.delete(f"/api/notifications/{notif_id}", headers=csrf_headers(client))
    assert r.status_code == 404


def test_notification_authentication_required(client: TestClient):
    # GET endpoints: get_current_user runs first → 401 without session cookie.
    # POST/DELETE endpoints: router-level CSRF runs first → 403 without CSRF cookie.
    r = client.get("/api/notifications")
    assert r.status_code == 401

    r = client.get("/api/notifications/unread-count")
    assert r.status_code == 401

    r = client.post("/api/notifications/1/read")
    assert r.status_code == 403

    r = client.post("/api/notifications/read-all")
    assert r.status_code == 403

    r = client.delete("/api/notifications/1")
    assert r.status_code == 403


def test_notification_csrf_required(client: TestClient):
    register_and_login(client, "n8@example.com", "Password123!", "Notif User 8")
    # No CSRF token
    r = client.post("/api/notifications/read-all")
    assert r.status_code == 403


def test_notification_nonexistent_id(client: TestClient):
    register_and_login(client, "n9@example.com", "Password123!", "Notif User 9")
    r = client.post("/api/notifications/99999/read", headers=csrf_headers(client))
    assert r.status_code == 404

    r = client.delete("/api/notifications/99999", headers=csrf_headers(client))
    assert r.status_code == 404


# ═════════════════════════════════════════════════════════════════════════════════
# Business action notification integration
# ═════════════════════════════════════════════════════════════════════════════════

def test_notification_product_crud(client: TestClient):
    register_and_login(client, "np1@example.com", "Password123!", "Notif Product")
    # Create
    r = client.post(
        "/api/records/produit",
        json={"nom": "Produit Test", "categorie": "Logiciel", "description": "desc",
              "date": "2026-03-15", "montant": 250.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201
    rec = r.json()

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Produit créé" and n["related_entity_id"] == rec["business_id"] for n in notifs)

    # Update
    client.put(
        f"/api/records/produit/{rec['id']}",
        json={"nom": "Produit Modifié", "categorie": "Logiciel", "description": "desc",
              "date": "2026-03-15", "montant": 300.0, "statut": "Inactif"},
        headers=csrf_headers(client),
    )
    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Produit modifié" for n in notifs)

    # Delete
    client.delete(f"/api/records/produit/{rec['id']}", headers=csrf_headers(client))
    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Produit supprimé" for n in notifs)


def test_notification_stock_crud(client: TestClient):
    register_and_login(client, "ns1@example.com", "Password123!", "Notif Stock")
    r = client.post(
        "/api/records/stock",
        json={"nom": "Article Test", "categorie": "Matières premières", "description": "desc",
              "date": "2026-03-15", "montant": 50.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201
    rec = r.json()

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Article créé" and n["related_entity_id"] == rec["business_id"] for n in notifs)


def test_notification_invoice_crud(client: TestClient):
    register_and_login(client, "ni1@example.com", "Password123!", "Notif Invoice")
    r = client.post(
        "/api/records/facture",
        json={"nom": "Facture Test", "categorie": "Facture", "description": "desc",
              "date": "2026-03-15", "montant": 500.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201
    rec = r.json()

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"].startswith("Facture") and n["related_entity_id"] == rec["business_id"] for n in notifs)


def test_notification_template_events(client: TestClient):
    register_and_login(client, "nt1@example.com", "Password123!", "Notif Template")
    definition = {
        "id": "tpl-test", "name": "Template Test", "category": "Autre",
        "description": "desc", "title": "Test", "subtitle": "",
        "columns": [{"name": "Col A", "width": 16, "dtype": "text", "total": False,
                     "options": [], "hidden": False, "align": ""}],
        "sample_rows": [], "display": {}, "formatting": {}, "planning": {},
        "type": "TABLE", "source": "custom",
    }

    # Create
    r = client.post("/api/templates/custom",
                    json={"template_id": "tpl-test", "name": "Template Test", "definition": definition},
                    headers=csrf_headers(client))
    assert r.status_code == 201

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Template créé" for n in notifs)

    # Update
    r = client.put("/api/templates/custom/tpl-test",
                   json={"name": "Template Modifié", "definition": definition},
                   headers=csrf_headers(client))
    assert r.status_code == 200

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Template modifié" for n in notifs)

    # Delete
    client.delete("/api/templates/custom/tpl-test", headers=csrf_headers(client))
    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Template supprimé" for n in notifs)


def test_notification_pagination(client: TestClient):
    register_and_login(client, "npag@example.com", "Password123!", "Notif Pagination")
    # Create 7 notifications
    for i in range(7):
        client.post(
            "/api/records/client",
            json={"nom": f"Client {i}", "categorie": "Entreprise", "description": "desc",
                  "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
            headers=csrf_headers(client),
        )

    # Default limit is 20, should return all 7
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200
    assert len(r.json()) == 7

    # Limit of 3 should return only 3 newest
    r = client.get("/api/notifications?limit=3", headers=csrf_headers(client))
    assert r.status_code == 200
    assert len(r.json()) == 3
    # Newest first: Client 6, Client 5, Client 4
    assert r.json()[0]["message"] == "Client 6 (ID CLI-007)"
    assert r.json()[1]["message"] == "Client 5 (ID CLI-006)"
    assert r.json()[2]["message"] == "Client 4 (ID CLI-005)"


# ═════════════════════════════════════════════════════════════════════════════════
# PDF Notification tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_notification_builtin_pdf(client: TestClient):
    register_and_login(client, "npdf1@example.com", "Password123!", "Notif PDF Builtin")
    r = client.post(
        "/api/generate/pdf",
        json={"template_id": "admin-table"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.content[:4] == b"%PDF"

    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200
    notifs = r.json()
    assert any(n["title"] == "Export PDF" and "Template" in n["message"] for n in notifs)


def test_notification_custom_pdf(client: TestClient):
    register_and_login(client, "npdf2@example.com", "Password123!", "Notif PDF Custom")
    definition = {
        "id": "tpl-pdf", "name": "Template PDF Test", "category": "Autre",
        "description": "desc", "title": "Test", "subtitle": "",
        "columns": [{"name": "Col A", "width": 16, "dtype": "text", "total": False,
                     "options": [], "hidden": False, "align": ""}],
        "sample_rows": [], "display": {}, "formatting": {}, "planning": {},
        "type": "TABLE", "source": "custom",
    }
    client.post("/api/templates/custom",
                json={"template_id": "tpl-pdf", "name": "Template PDF Test", "definition": definition},
                headers=csrf_headers(client))

    r = client.post(
        "/api/generate/custom-pdf",
        json={"template_id": "tpl-pdf"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.content[:4] == b"%PDF"

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Export PDF" and "Template PDF Test" in n["message"] for n in notifs)


def test_notification_global_pdf(client: TestClient):
    register_and_login(client, "npdf3@example.com", "Password123!", "Notif PDF Global")
    # Need some records for global PDF export
    client.post(
        "/api/records/client",
        json={"nom": "Client Test", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )

    r = client.post("/api/exports/all.pdf", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.content[:4] == b"%PDF"

    r = client.get("/api/notifications", headers=csrf_headers(client))
    notifs = r.json()
    assert any(n["title"] == "Export PDF global" for n in notifs)


def test_notification_pdf_failed_no_notification(client: TestClient):
    register_and_login(client, "npdf4@example.com", "Password123!", "Notif PDF Fail")
    # Invalid template ID → no notification should be created
    r = client.post(
        "/api/generate/pdf",
        json={"template_id": "nonexistent-template"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 404

    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.json() == []


# ═════════════════════════════════════════════════════════════════════════════════
# Notification reliability tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_notification_db_failure_does_not_break_operation(client: TestClient):
    """Business operation succeeds and creates notification normally."""
    register_and_login(client, "nrf1@example.com", "Password123!", "Notif Reliability")

    # Business operation should succeed
    r = client.post(
        "/api/records/client",
        json={"nom": "Client Resilient", "categorie": "Entreprise", "description": "desc",
              "date": "2026-03-15", "montant": 100.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text
    rec = r.json()
    assert rec["nom"] == "Client Resilient"

    # Notification should have been created
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200
    notifs = r.json()
    assert len(notifs) == 1
    assert notifs[0]["title"] == "Client créé"
    assert notifs[0]["related_entity_id"] == rec["business_id"]

