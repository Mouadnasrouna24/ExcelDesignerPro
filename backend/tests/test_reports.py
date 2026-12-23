from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from tests.conftest import csrf_headers, register_and_login


def _login(client: TestClient, email: str, password: str) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def _create_records(client: TestClient) -> None:
    """Create a few records of each type for export testing."""
    for entity, name, amount, statut in [
        ("client", "Client Export", 100.0, "Actif"),
        ("produit", "Produit Export", 200.0, "Inactif"),
        ("stock", "Article Export", 50.0, "En attente"),
        ("facture", "Facture Export", 750.0, "Actif"),
    ]:
        r = client.post(
            f"/api/records/{entity}",
            json={
                "nom": name,
                "categorie": "Autre",
                "description": "reports test",
                "date": "2026-03-15",
                "montant": amount,
                "statut": statut,
            },
            headers=csrf_headers(client),
        )
        assert r.status_code == 201, r.text


def test_reports_global_excel_export(client: TestClient):
    register_and_login(client, "re1@example.com", "Password123!", "Reports")

    # No data -> 404
    x = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert x.status_code == 404, x.text

    _create_records(client)

    x = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert x.status_code == 200, x.text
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
    assert any("Client Export" in cell for cell in found), found
    assert any("Produit Export" in cell for cell in found), found
    assert any("Article Export" in cell for cell in found), found
    assert any("Facture Export" in cell for cell in found), found

    # Activity log records the export
    act = client.get("/api/activity", headers=csrf_headers(client))
    assert act.status_code == 200
    actions = [e["action"] for e in act.json()]
    assert "Export global Excel" in actions


def test_reports_global_pdf_export(client: TestClient):
    register_and_login(client, "re2@example.com", "Password123!", "Reports2")

    _create_records(client)

    p = client.post("/api/exports/all.pdf", headers=csrf_headers(client))
    assert p.status_code == 200, p.text
    assert p.headers["content-type"].startswith("application/pdf")
    assert p.content[:4] == b"%PDF"

    act = client.get("/api/activity", headers=csrf_headers(client))
    assert act.status_code == 200
    actions = [e["action"] for e in act.json()]
    assert "Export global PDF" in actions


def test_reports_backup_json(client: TestClient):
    register_and_login(client, "re3@example.com", "Password123!", "Reports3")

    _create_records(client)

    bkp = client.get("/api/exports/backup.json", headers=csrf_headers(client))
    assert bkp.status_code == 200
    body = bkp.json()
    assert body["app"] == "ExcelDesignerPro"
    assert "user" in body and "id" in body["user"]
    noms = [rec["nom"] for rec in body["records"]]
    assert "Client Export" in noms
    assert "Produit Export" in noms
    assert "Article Export" in noms
    assert "Facture Export" in noms


def test_reports_cross_user_isolation(client: TestClient):
    register_and_login(client, "rea@example.com", "Password123!", "Reports A")
    _create_records(client)

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "reb@example.com", "Password123!", "Reports B")

    # B's exports should not contain A's data
    x = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert x.status_code == 404  # B has no data

    bkp = client.get("/api/exports/backup.json", headers=csrf_headers(client))
    assert bkp.status_code == 200
    assert all(rec["nom"] != "Client Export" for rec in bkp.json()["records"])

    # A data still intact
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "rea@example.com", "Password123!")
    x2 = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert x2.status_code == 200
    wb = load_workbook(BytesIO(x2.content))
    found = []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if cell is not None:
                    found.append(str(cell))
    assert any("Client Export" in cell for cell in found), found


def test_reports_dashboard_stats(client: TestClient):
    register_and_login(client, "res@example.com", "Password123!", "Stats")

    def dash():
        return client.get("/api/dashboard", headers=csrf_headers(client)).json()

    before = dash()
    assert before["total_records"] == 0

    _create_records(client)

    after = dash()
    assert after["total_records"] == 4
    assert after["stats"]["client"]["total"] == 1
    assert after["stats"]["produit"]["total"] == 1
    assert after["stats"]["stock"]["total"] == 1
    assert after["stats"]["facture"]["total"] == 1
    assert after["stats"]["facture"]["montant"] == 750.0
    # Revenue card
    cards = {c["key"]: c for c in after["cards"]}
    assert cards["montant"]["value"] == "750.00"
    assert cards["montant"]["unit"] == "DH"


def test_export_records_pdf_requires_auth(client: TestClient) -> None:
    # No session cookie / CSRF context -> blocked (router-level CSRF or auth).
    r = client.post("/api/exports/records/client.pdf")
    assert r.status_code in (401, 403)


def test_export_records_pdf_requires_csrf(client: TestClient) -> None:
    register_and_login(client, "pdfcsrf@example.com", "Pass12345!", "PDF CSRF")
    r = client.post("/api/exports/records/client.pdf")  # missing CSRF header
    assert r.status_code == 403


def test_export_records_pdf_success_and_logs_activity(client: TestClient) -> None:
    register_and_login(client, "pdfok@example.com", "Pass12345!", "PDF OK")
    _create_records(client)

    r = client.post("/api/exports/records/client.pdf", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf")
    assert "clients_export.pdf" in r.headers.get("content-disposition", "").lower()
    assert r.content[:4] == b"%PDF"

    logs = client.get("/api/activity")
    assert logs.status_code == 200
    items = logs.json()
    assert any(item["action"] == "Export PDF" and "Clients" in item["details"] for item in items)


def test_export_records_pdf_invalid_entity_returns_404(client: TestClient) -> None:
    register_and_login(client, "pdfbad@example.com", "Pass12345!", "PDF Bad")
    r = client.post("/api/exports/records/nope.pdf", headers=csrf_headers(client))
    assert r.status_code == 404


def test_export_records_pdf_is_user_scoped(client: TestClient) -> None:
    register_and_login(client, "pdfowner@example.com", "Pass12345!", "PDF Owner")
    _create_records(client)

    r = client.post("/api/auth/logout", headers=csrf_headers(client))
    assert r.status_code == 200

    register_and_login(client, "pdfother@example.com", "Pass12345!", "PDF Other")
    resp = client.post("/api/exports/records/client.pdf", headers=csrf_headers(client))
    assert resp.status_code == 200, resp.text
    assert resp.content[:4] == b"%PDF"

    listing = client.get("/api/records/client")
    assert listing.status_code == 200
    assert listing.json() == []


def test_export_records_xlsx_filtered_ids_only(client: TestClient) -> None:
    register_and_login(client, "filterx@example.com", "Pass12345!", "Filter XLSX")
    _create_records(client)  # creates one client: "Client Export"

    # add a second client that should NOT be exported when filtered by ID
    r2 = client.post(
        "/api/records/client",
        json={"nom": "Client Hidden", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 999.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r2.status_code == 201, r2.text
    all_clients = client.get("/api/records/client").json()
    keep_id = [c["business_id"] for c in all_clients if c["nom"] == "Client Export"][0]

    r = client.post("/api/exports/records/client.xlsx", json={"ids": [keep_id]}, headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    wb = load_workbook(BytesIO(r.content))
    ws = wb.active
    names = [ws.cell(row=row, column=2).value for row in range(2, 20) if ws.cell(row=row, column=2).value]
    assert "Client Export" in names
    assert "Client Hidden" not in names


def test_export_records_pdf_filtered_ids_only(client: TestClient) -> None:
    register_and_login(client, "filterp@example.com", "Pass12345!", "Filter PDF")
    _create_records(client)
    all_clients = client.get("/api/records/client").json()
    keep_id = all_clients[0]["business_id"]

    r = client.post("/api/exports/records/client.pdf", json={"ids": [keep_id]}, headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.content[:4] == b"%PDF"


def test_export_records_empty_selection_rejected(client: TestClient) -> None:
    register_and_login(client, "emptyids@example.com", "Pass12345!", "Empty IDs")
    _create_records(client)
    r = client.post("/api/exports/records/client.xlsx", json={"ids": []}, headers=csrf_headers(client))
    assert r.status_code == 400
    r2 = client.post("/api/exports/records/client.pdf", json={"ids": []}, headers=csrf_headers(client))
    assert r2.status_code == 400


def test_export_records_foreign_id_rejected(client: TestClient) -> None:
    register_and_login(client, "ownera@example.com", "Pass12345!", "Owner A")
    _create_records(client)
    # Create a second client so A has CLI-002 (B will get CLI-001).
    r_extra = client.post(
        "/api/records/client",
        json={"nom": "Client A2", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 50.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r_extra.status_code == 201, r_extra.text
    foreign_id = r_extra.json()["business_id"]  # CLI-002, not owned by B

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "ownerb@example.com", "Pass12345!", "Owner B")
    # B has own record (CLI-001) but requests A's CLI-002
    r = client.post(
        "/api/records/client",
        json={"nom": "Mine", "categorie": "Autre", "description": "", "date": "2026-03-15", "montant": 1.0, "statut": "Actif"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201

    resp = client.post("/api/exports/records/client.xlsx", json={"ids": [foreign_id]}, headers=csrf_headers(client))
    assert resp.status_code == 404

    resp2 = client.post("/api/exports/records/client.pdf", json={"ids": [foreign_id]}, headers=csrf_headers(client))
    assert resp2.status_code == 404


def test_export_records_backward_compat_no_ids(client: TestClient) -> None:
    register_and_login(client, "compat@example.com", "Pass12345!", "Compat")
    _create_records(client)
    # no body / no ids => all records (backward compat)
    r = client.post("/api/exports/records/client.xlsx", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    wb = load_workbook(BytesIO(r.content))
    ws = wb.active
    names = [ws.cell(row=row, column=2).value for row in range(2, 20) if ws.cell(row=row, column=2).value]
    assert "Client Export" in names


def _notifications(client: TestClient):
    r = client.get("/api/notifications", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    return r.json()


def test_export_all_xlsx_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "xallfail@example.com", "Pass12345!", "XFail")
    _create_records(client)
    import app.api.exports as exp

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(exp, "export_all_to_excel", boom)
    r = client.post("/api/exports/all.xlsx", headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    assert not any(a.get("action") == "Export global Excel" for a in act)


def test_export_all_pdf_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "pallfail@example.com", "Pass12345!", "PFail")
    _create_records(client)
    import app.api.exports as exp

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(exp, "export_all_pdf", boom)
    r = client.post("/api/exports/all.pdf", headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    assert not any(a.get("action") == "Export global PDF" for a in act)


def test_export_all_pdf_success_persists_activity_and_notification(client: TestClient) -> None:
    register_and_login(client, "pallsuccess@example.com", "Pass12345!", "PAllOk")
    _create_records(client)
    r = client.post("/api/exports/all.pdf", headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.content[:4] == b"%PDF"

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    assert any(a.get("action") == "Export global PDF" for a in act)

    notifs = _notifications(client)
    assert any(n.get("title") == "Export PDF global" for n in notifs)


def test_export_builtin_template_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "tplfail@example.com", "Pass12345!", "TplFail")
    import app.api.exports as exp

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(exp, "build_workbook", boom)
    r = client.post("/api/exports/template/planning-hebdo.xlsx", headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    assert not any(a.get("action") == "Génération Excel" and "planning" in str(a.get("details", "")).lower() for a in act)


def test_export_records_pdf_notification_commit_failure_does_not_break_download(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "pdfnotif@example.com", "Pass12345!", "PdfNotifFail")
    _create_records(client)
    from sqlalchemy.orm import Session
    real = Session.commit
    calls = {"n": 0}

    def flaky_commit(self):
        calls["n"] += 1
        # first commit is the activity log commit; fail subsequent commits (notification)
        if calls["n"] >= 2:
            raise RuntimeError("commit failed")
        return real(self)

    monkeypatch.setattr(Session, "commit", flaky_commit)

    r = client.post("/api/exports/records/client.pdf", headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.content[:4] == b"%PDF"


def test_export_records_xlsx_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "rxlsfail@example.com", "Pass12345!", "Xlsx Fail")
    _create_records(client)
    import app.api.exports as exp

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(exp, "export_records_excel", boom)
    r = client.post("/api/exports/records/client.xlsx", headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    assert not any(a.get("action") == "Export Excel" for a in act)

    notifs = _notifications(client)
    assert not any(n.get("title", "").startswith("Export Excel") for n in notifs)


def test_export_records_pdf_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "rpdffail@example.com", "Pass12345!", "Pdf Fail")
    _create_records(client)
    import app.api.exports as exp

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(exp, "export_records_pdf", boom)
    r = client.post("/api/exports/records/client.pdf", headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    assert not any(a.get("action") == "Export PDF" for a in act)

    notifs = _notifications(client)
    assert not any(n.get("title", "").startswith("Export PDF") for n in notifs)


def test_export_records_xlsx_success_persists_activity_and_notification(client: TestClient) -> None:
    register_and_login(client, "rxlssuccess@example.com", "Pass12345!", "Xlsx Success")
    _create_records(client)

    r = client.post("/api/exports/records/client.xlsx", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    matches = [a for a in act if a.get("action") == "Export Excel"]
    assert len(matches) == 1

    notifs = _notifications(client)
    matches = [n for n in notifs if n.get("title", "").startswith("Export Excel")]
    assert len(matches) == 1


def test_export_builtin_template_success_persists_activity(client: TestClient) -> None:
    register_and_login(client, "tplsuccess@example.com", "Pass12345!", "Tpl Success")
    r = client.post("/api/exports/template/planning-hebdo.xlsx", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"

    act = client.get("/api/activity", headers=csrf_headers(client)).json()
    matches = [
        a
        for a in act
        if a.get("action") == "Génération Excel" and "planning" in str(a.get("details", "")).lower()
    ]
    assert len(matches) == 1


def test_export_activity_log_failure_does_not_break_download(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "xactfail@example.com", "Pass12345!", "Export Activity Fail")
    _create_records(client)
    from sqlalchemy.orm import Session

    def broken_activity(*args, **kwargs):
        raise RuntimeError("activity log failed")

    monkeypatch.setattr("app.api.exports.ActivityLog", broken_activity)
    monkeypatch.setattr(Session, "rollback", lambda self: None)  # keep the test fixture's outer transaction intact

    r = client.post("/api/exports/records/client.xlsx", headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.content[:2] == b"PK"
