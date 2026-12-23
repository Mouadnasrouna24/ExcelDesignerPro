from fastapi.testclient import TestClient

from tests.conftest import csrf_headers, register_and_login


def _login(client: TestClient, email: str, password: str) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def _create(
    client: TestClient,
    entity: str,
    name: str,
    amount: float = 0.0,
    statut: str = "Actif",
) -> dict:
    response = client.post(
        f"/api/records/{entity}",
        json={
            "nom": name,
            "categorie": "Autre",
            "description": "dashboard test record",
            "date": "2026-12-15",
            "montant": amount,
            "statut": statut,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_dashboard_requires_authentication(client: TestClient):
    response = client.get("/api/dashboard")
    assert response.status_code == 401


def test_dashboard_empty_has_no_invented_data(client: TestClient):
    register_and_login(client, "empty@example.com", "Password123!", "Vide")

    response = client.get("/api/dashboard")
    assert response.status_code == 200, response.text
    data = response.json()

    assert data["total_records"] == 0
    assert data["actifs_all"] == 0
    assert data["total_amount"] == 0.0
    assert data["total_amount_formatted"] == "0.00"
    assert [card["key"] for card in data["cards"]] == [
        "template", "client", "produit", "stock", "facture", "montant", "actifs"
    ]
    assert [card["value"] for card in data["cards"]] == [
        "0", "0", "0", "0", "0", "0.00", "0"
    ]
    assert data["cards"][5]["chip"] == "Σ 0 facture(s)"
    assert data["cards"][5]["progress"] == 1.0
    assert data["cards"][6]["chip"] == "0 sur 0 élément(s)"
    assert all(row["count"] == 0 and row["percentage"] == "0.0%" for row in data["breakdown"])
    assert data["chart"]["invoices"] == []
    assert data["chart"]["nice_max"] == 0.0
    assert data["chart"]["total"] == 0.0
    assert data["chart"]["extra_count"] == 0
    assert data["chart"]["footer"] == "Total : 0.00 DH"
    assert data["activity"] == []
    assert [tpl["id"] for tpl in data["featured_templates"]] == [
        "planning-hebdo", "factures-ventes", "gestion-stock", "budget-mensuel"
    ]


def test_dashboard_calculations_match_original_semantics(client: TestClient):
    register_and_login(client, "stats@example.com", "Password123!", "Statistiques")

    _create(client, "template", "TPL A")
    _create(client, "template", "TPL B", statut="Inactif")

    _create(client, "client", "Client A", amount=10)
    _create(client, "client", "Client B", amount=20)
    _create(client, "client", "Client C", amount=30, statut="En attente")

    _create(client, "produit", "Produit A", amount=40)

    _create(client, "stock", "Stock A", amount=50)
    _create(client, "stock", "Stock B", amount=60, statut="Inactif")

    _create(client, "facture", "F-B", amount=500)
    _create(client, "facture", "F-A", amount=1000, statut="En attente")
    _create(client, "facture", "F-C", amount=1000)
    _create(client, "facture", "F-D", amount=200, statut="Inactif")
    _create(client, "facture", "F-E", amount=50)
    _create(client, "facture", "F-F", amount=0)
    _create(client, "facture", "F-G", amount=1500, statut="Inactif")
    _create(client, "facture", "F-H", amount=750)

    response = client.get("/api/dashboard")
    assert response.status_code == 200, response.text
    data = response.json()

    assert data["stats"]["template"] == {
        "total": 2, "montant": 0.0, "actifs": 1, "inactifs": 1, "en_attente": 0
    }
    assert data["stats"]["client"] == {
        "total": 3, "montant": 60.0, "actifs": 2, "inactifs": 0, "en_attente": 1
    }
    assert data["stats"]["facture"] == {
        "total": 8, "montant": 5000.0, "actifs": 5, "inactifs": 2, "en_attente": 1
    }
    assert data["total_records"] == 16
    assert data["actifs_all"] == 10
    assert data["total_amount"] == 5000.0
    assert data["total_amount_formatted"] == "5,000.00"

    cards = {card["key"]: card for card in data["cards"]}
    assert cards["facture"]["value"] == "8"
    assert cards["facture"]["chip"] == "▲ 5 actif(s)"
    assert cards["facture"]["progress"] == 5 / 8
    assert cards["montant"]["value"] == "5,000.00"
    assert cards["montant"]["unit"] == "DH"
    assert cards["montant"]["chip"] == "Σ 8 facture(s)"
    assert cards["actifs"]["value"] == "10"
    assert cards["actifs"]["chip"] == "10 sur 16 élément(s)"
    assert cards["actifs"]["progress"] == 10 / 16

    counts = {"template": 2, "client": 3, "produit": 1, "stock": 2, "facture": 8}
    assert [row["count"] for row in data["breakdown"]] == [
        counts[row["type"]] for row in data["breakdown"]
    ]
    for row in data["breakdown"]:
        expected = f"{100.0 * counts[row['type']] / 16:.1f}%"
        assert row["percentage"] == expected
    assert data["breakdown"][-1]["label"] == "Factures"

    chart = data["chart"]
    assert [item["name"] for item in chart["invoices"]] == [
        "F-G", "F-A", "F-C", "F-H", "F-B", "F-D"
    ]
    assert [item["short_amount"] for item in chart["invoices"]] == [
        "1,500", "1,000", "1,000", "750", "500", "200"
    ]
    assert chart["max_amount"] == 1500.0
    assert chart["nice_max"] == 2000.0
    assert chart["total"] == 5000.0
    assert chart["total_formatted"] == "5,000.00"
    assert chart["extra_count"] == 2
    assert chart["footer"] == "Total : 5,000.00 DH   •   +2 autre(s)"

    assert len(data["activity"]) == 16
    assert all(event["action"] == "Création" for event in data["activity"])
    assert "F-H" in data["activity"][0]["details"]

    excel = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert excel.status_code == 200, excel.text
    assert excel.content[:2] == b"PK"
    pdf = client.post("/api/exports/all.pdf", headers=csrf_headers(client))
    assert pdf.status_code == 200, pdf.text
    assert pdf.content[:4] == b"%PDF"

    after_export = client.get("/api/dashboard").json()
    actions = [event["action"] for event in after_export["activity"]]
    assert "Export global Excel" in actions
    assert "Export global PDF" in actions


def test_dashboard_isolation_ignores_client_supplied_identity(client: TestClient):
    user_a = register_and_login(client, "a-dash@example.com", "Password123!", "User A")
    user_a_id = user_a["user"]["id"]
    _create(client, "client", "Secret client A", amount=999)
    _create(client, "facture", "Facture A", amount=1234)

    own = client.get("/api/dashboard")
    assert own.status_code == 200
    assert own.json()["total_records"] == 2
    assert own.json()["total_amount"] == 1234.0

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "b-dash@example.com", "Password123!", "User B")

    # Neither a query parameter nor a custom header can change ownership.
    foreign = client.get(
        f"/api/dashboard?user_id={user_a_id}&owner_id={user_a_id}",
        headers={"X-User-Id": str(user_a_id)},
    )
    assert foreign.status_code == 200, foreign.text
    data = foreign.json()
    assert data["total_records"] == 0
    assert data["total_amount"] == 0.0
    assert data["chart"]["invoices"] == []
    assert data["activity"] == []
    assert all("Secret client A" not in card["chip"] for card in data["cards"])
    assert all("Facture A" not in event["details"] for event in data["activity"])

    _create(client, "produit", "Produit B", amount=12)
    own_b = client.get("/api/dashboard")
    assert own_b.json()["total_records"] == 1
    assert own_b.json()["stats"]["produit"]["total"] == 1

    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "a-dash@example.com", "Password123!")
    again = client.get("/api/dashboard")
    assert again.json()["total_records"] == 2
    assert again.json()["stats"]["facture"]["montant"] == 1234.0
    assert all(event["user"] == "User A" for event in again.json()["activity"])


def test_dashboard_featured_template_generation(client: TestClient):
    register_and_login(client, "tplgen@example.com", "Password123!", "Générateur")

    generated = client.post(
        "/api/exports/template/planning-hebdo.xlsx",
        headers=csrf_headers(client),
    )
    assert generated.status_code == 200, generated.text
    assert generated.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert generated.content[:2] == b"PK"

    dashboard = client.get("/api/dashboard")
    assert dashboard.status_code == 200
    activity = dashboard.json()["activity"]
    assert any(
        event["action"] == "Génération Excel" and "Planning hebdomadaire" in event["details"]
        for event in activity
    )

    missing = client.post(
        "/api/exports/template/inexistant.xlsx",
        headers=csrf_headers(client),
    )
    assert missing.status_code == 404
