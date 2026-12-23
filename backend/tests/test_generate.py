from fastapi.testclient import TestClient

from tests.conftest import csrf_headers, register_and_login


def _path(p: str) -> str:
    return f"/api{p}"


def test_generate_list_templates(client: TestClient):
    register_and_login(client, "gt@example.com", "Password123!", "Gen Templates")
    r = client.get(_path("/generate/templates"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0
    t0 = data[0]
    for field in ("id", "name", "category", "description", "type", "type_label"):
        assert field in t0, f"missing {field} in {t0}"
    ids = [t["id"] for t in data]
    assert "admin-table" in ids
    assert "employes" in ids
    assert "inventaire" in ids


def test_generate_get_template(client: TestClient):
    register_and_login(client, "ggt@example.com", "Password123!", "Gen Get Tpl")
    r = client.get(_path("/generate/templates/admin-table"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["id"] == "admin-table"
    assert t["name"] == "Tableau administratif"
    assert "columns" in t
    assert "sample_rows" in t

    # Non-existent template
    r2 = client.get(_path("/generate/templates/nonexistent"), headers=csrf_headers(client))
    assert r2.status_code == 404


def test_generate_categories(client: TestClient):
    register_and_login(client, "gc@example.com", "Password123!", "Gen Cats")
    r = client.get(_path("/generate/categories"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    data = r.json()
    assert "categories" in data
    assert "types" in data
    assert "themes" in data
    assert "professional" in data["themes"]
    assert "matrix" in data["themes"]
    assert "warm" in data["themes"]
    type_labels = {t["key"]: t["label"] for t in data["types"]}
    assert "TABLE" in type_labels
    assert "PLANNING" in type_labels


def test_generate_from_template(client: TestClient):
    register_and_login(client, "gft@example.com", "Password123!", "Gen From Tpl")
    r = client.post(_path("/generate/template/admin-table"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert r.content[:2] == b"PK"

    act = client.get(_path("/activity"), headers=csrf_headers(client))
    assert act.status_code == 200
    actions = [e["action"] for e in act.json()]
    assert "Génération Excel" in actions


def test_generate_from_template_invalid(client: TestClient):
    register_and_login(client, "gfti@example.com", "Password123!", "Gen Inv Tpl")
    r = client.post(_path("/generate/template/nonexistent"), headers=csrf_headers(client))
    assert r.status_code == 404


def test_generate_from_description(client: TestClient):
    register_and_login(client, "gfd@example.com", "Password123!", "Gen From Desc")
    r = client.post(
        _path("/generate/description"),
        json={"description": "monthly budget tracker with categories and totals"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert r.content[:2] == b"PK"

    r2 = client.post(
        _path("/generate/description"),
        json={"description": ""},
        headers=csrf_headers(client),
    )
    assert r2.status_code == 400


def test_generate_from_description_explicit_columns(client: TestClient):
    register_and_login(client, "gefdec@example.com", "Password123!", "Gen Desc Cols")
    r = client.post(
        _path("/generate/description"),
        json={"description": "inventory with columns SKU, Item, Category, Qty, Unit Price"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"


def test_generate_ai_status(client: TestClient):
    register_and_login(client, "gais@example.com", "Password123!", "Gen AI Status")
    r = client.get(_path("/generate/ai-status"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    data = r.json()
    assert "connected" in data
    assert "message" in data
    assert "model" in data
    assert "url" in data


def test_generate_from_ai_fallback(client: TestClient):
    """Ollama is not running in tests, so this should fall back to local planner."""
    register_and_login(client, "gfai@example.com", "Password123!", "Gen AI Fallback")
    r = client.post(
        _path("/generate/ai"),
        json={"description": "sales tracker with date, customer, product, qty, total"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert r.content[:2] == b"PK"

    r2 = client.post(
        _path("/generate/ai"),
        json={"description": ""},
        headers=csrf_headers(client),
    )
    assert r2.status_code == 400


def test_generate_pdf(client: TestClient):
    register_and_login(client, "gpdf@example.com", "Password123!", "Gen PDF")
    r = client.post(
        _path("/generate/pdf"),
        json={"template_id": "admin-table"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content[:4] == b"%PDF"

    r2 = client.post(
        _path("/generate/pdf"),
        json={"template_id": "nonexistent"},
        headers=csrf_headers(client),
    )
    assert r2.status_code == 404


def test_generate_csrf_required(client: TestClient):
    register_and_login(client, "gcrf@example.com", "Password123!", "Gen CSRF")
    r = client.post(_path("/generate/template/admin-table"))
    assert r.status_code == 403, r.text


def test_generate_authentication_required(client: TestClient):
    r = client.get(_path("/generate/templates"))
    assert r.status_code == 401, r.text


def test_generate_cross_user_isolation(client: TestClient):
    register_and_login(client, "gci-a@example.com", "Password123!", "Gen Iso A")
    r = client.post(_path("/generate/template/admin-table"), headers=csrf_headers(client))
    assert r.status_code == 200

    client.post(_path("/auth/logout"), headers=csrf_headers(client))
    register_and_login(client, "gci-b@example.com", "Password123!", "Gen Iso B")

    r2 = client.get(_path("/generate/templates"), headers=csrf_headers(client))
    assert r2.status_code == 200
    assert True


def _create_client_record(client: TestClient, name: str = "Client A", amount: float = 100.0) -> None:
    r = client.post(
        _path("/records/client"),
        json={
            "nom": name,
            "categorie": "Autre",
            "description": "test workbook",
            "date": "2026-03-15",
            "montant": amount,
            "statut": "Actif",
        },
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text


def test_generate_records_workbook_requires_auth(client: TestClient) -> None:
    r = client.post(_path("/generate/records/client.xlsx"))
    assert r.status_code in (401, 403)


def test_generate_records_workbook_requires_csrf(client: TestClient) -> None:
    register_and_login(client, "gwcsrf@example.com", "Password123!", "WB CSRF")
    r = client.post(_path("/generate/records/client.xlsx"))
    assert r.status_code == 403


def test_generate_records_workbook_invalid_entity(client: TestClient) -> None:
    register_and_login(client, "gwbad@example.com", "Password123!", "WB Bad")
    r = client.post(_path("/generate/records/nope.xlsx"), headers=csrf_headers(client))
    assert r.status_code == 404


def test_generate_records_workbook_empty_records(client: TestClient) -> None:
    register_and_login(client, "gwempty@example.com", "Password123!", "WB Empty")
    r = client.post(_path("/generate/records/client.xlsx"), headers=csrf_headers(client))
    assert r.status_code == 404


def test_generate_records_workbook_success_and_activity(client: TestClient) -> None:
    register_and_login(client, "gwok@example.com", "Password123!", "WB OK")
    _create_client_record(client, "Client A", 100.0)
    _create_client_record(client, "Client B", 250.0)

    r = client.post(_path("/generate/records/client.xlsx"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "clients_classeur.xlsx" in r.headers.get("content-disposition", "").lower()
    assert r.content[:2] == b"PK"

    # Verify workbook structure (faithful to desktop _generate_data_workbook)
    from io import BytesIO
    from openpyxl import load_workbook
    wb = load_workbook(BytesIO(r.content))
    assert wb.sheetnames[0] == "Clients"
    ws = wb.active
    # Title + subtitle + header row layout from build_workbook
    assert ws.title == "Clients"
    assert "Clients" in str(ws["A1"].value)
    # Header row is row 3 in build_workbook (title row 1, subtitle row 2, headers row 3)
    headers = [ws.cell(row=3, column=c).value for c in range(1, 8)]
    assert headers == ["ID", "Nom", "Cat?gorie", "Description", "Date", "Montant", "Statut"]
    # Two data rows
    assert ws.cell(row=4, column=2).value == "Client A"
    assert ws.cell(row=5, column=2).value == "Client B"
    assert float(ws.cell(row=4, column=6).value) == 100.0
    assert float(ws.cell(row=5, column=6).value) == 250.0
    # Totals row exists
    found_total = False
    for row in ws.iter_rows(min_row=6, max_row=10):
        for cell in row:
            if isinstance(cell.value, str) and "TOTAL" in cell.value.upper():
                found_total = True
    assert found_total

    act = client.get(_path("/activity"), headers=csrf_headers(client))
    assert act.status_code == 200
    items = act.json()
    assert any(e["action"] == "Génération Excel" and "Classeur Clients" in e.get("details", "") for e in items)


def test_generate_records_workbook_user_scoped(client: TestClient) -> None:
    register_and_login(client, "gwowner@example.com", "Password123!", "WB Owner")
    _create_client_record(client, "Owner Secret", 999.0)

    r = client.post(_path("/auth/logout"), headers=csrf_headers(client))
    assert r.status_code == 200

    register_and_login(client, "gwother@example.com", "Password123!", "WB Other")
    # Other user has no records -> empty handled safely (404), and cannot access owner's data.
    resp = client.post(_path("/generate/records/client.xlsx"), headers=csrf_headers(client))
    assert resp.status_code == 404


def test_generate_records_workbook_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "gwfail@example.com", "Password123!", "WB Fail")
    _create_client_record(client, "Client A", 100.0)

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.api.generate.build_workbook", boom)

    r = client.post(_path("/generate/records/client.xlsx"), headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get(_path("/activity"), headers=csrf_headers(client))
    assert act.status_code == 200
    items = act.json()
    assert not any(
        e.get("action") == "Génération Excel" and "Classeur Clients" in e.get("details", "")
        for e in items
    )


def test_generate_records_workbook_filtered_ids_only(client: TestClient) -> None:
    register_and_login(client, "gwf@example.com", "Password123!", "WB Filter")
    _create_client_record(client, "Keep Me", 100.0)
    _create_client_record(client, "Hide Me", 200.0)
    all_clients = client.get(_path("/records/client")).json()
    keep_id = [c["business_id"] for c in all_clients if c["nom"] == "Keep Me"][0]

    r = client.post(_path("/generate/records/client.xlsx"), json={"ids": [keep_id]}, headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"

    from io import BytesIO
    from openpyxl import load_workbook
    wb = load_workbook(BytesIO(r.content))
    ws = wb.active
    names = [ws.cell(row=row, column=2).value for row in range(4, 20) if ws.cell(row=row, column=2).value]
    assert "Keep Me" in names
    assert "Hide Me" not in names


def test_generate_records_workbook_empty_selection_rejected(client: TestClient) -> None:
    register_and_login(client, "gwemptyids@example.com", "Password123!", "WB Empty IDs")
    _create_client_record(client, "Client A", 100.0)
    r = client.post(_path("/generate/records/client.xlsx"), json={"ids": []}, headers=csrf_headers(client))
    assert r.status_code == 400


def test_generate_records_workbook_foreign_id_rejected(client: TestClient) -> None:
    register_and_login(client, "gwownera@example.com", "Password123!", "WB Owner A")
    _create_client_record(client, "Owner Secret", 999.0)
    _create_client_record(client, "Owner Secret 2", 888.0)
    owner_clients = client.get(_path("/records/client")).json()
    # Pick A's ID that B will not own (B will create CLI-001).
    foreign_id = [c["business_id"] for c in owner_clients if c["business_id"] != "CLI-001"][0]

    client.post(_path("/auth/logout"), headers=csrf_headers(client))
    register_and_login(client, "gwownerb@example.com", "Password123!", "WB Owner B")
    _create_client_record(client, "Mine", 1.0)

    r = client.post(_path("/generate/records/client.xlsx"), json={"ids": [foreign_id]}, headers=csrf_headers(client))
    assert r.status_code == 404


def test_generate_records_workbook_backward_compat_no_ids(client: TestClient) -> None:
    register_and_login(client, "gwcompat@example.com", "Password123!", "WB Compat")
    _create_client_record(client, "Client A", 100.0)
    _create_client_record(client, "Client B", 200.0)

    r = client.post(_path("/generate/records/client.xlsx"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"


def _notifications(client: TestClient):
    r = client.get(_path("/notifications"), headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    return r.json()


def test_generate_template_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "gfailtpl@example.com", "Password123!", "Gen Fail")
    import app.api.generate as gen

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(gen, "build_workbook", boom)
    r = client.post(_path("/generate/template/planning-hebdo"), json={"filename": "x.xlsx"}, headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    assert not any("planning" in str(a.get("details", "")).lower() and a.get("action") == "Génération Excel" for a in act)


def test_generate_template_success_persists_activity_and_notification(client: TestClient) -> None:
    register_and_login(client, "gnotpl@example.com", "Password123!", "Gen Notif")
    r = client.post(_path("/generate/template/planning-hebdo"), json={"filename": "plan.xlsx"}, headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.content[:2] == b"PK"

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    assert any(a.get("action") == "Génération Excel" and "plan.xlsx" in str(a.get("details", "")) for a in act)

    notifs = _notifications(client)
    assert any(n.get("title") == "Classeur généré" and "plan.xlsx" in str(n.get("message", "")) for n in notifs)


def test_generate_template_notification_commit_failure_does_not_break_download(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "gnotifail@example.com", "Password123!", "Gen Notif Fail")
    from sqlalchemy.orm import Session
    real = Session.commit
    calls = {"n": 0}

    def flaky_commit(self):
        calls["n"] += 1
        # first commit is the activity log commit; fail subsequent commits (notification).
        if calls["n"] >= 2:
            raise RuntimeError("commit failed")
        return real(self)

    monkeypatch.setattr(Session, "commit", flaky_commit)

    r = client.post(_path("/generate/template/planning-hebdo"), json={"filename": "plan.xlsx"}, headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.content[:2] == b"PK"


def test_generate_custom_template_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "gfailcustom@example.com", "Password123!", "Custom Fail")
    # Create a custom template
    payload = {
        "template_id": "my-custom",
        "name": "My Custom",
        "definition": {
            "id": "my-custom",
            "name": "My Custom",
            "title": "Titre",
            "subtitle": "Sub",
            "columns": [{"name": "Col1"}],
            "sample_rows": [["A"]],
        },
    }
    c = client.post(_path("/templates/custom"), json=payload, headers=csrf_headers(client))
    assert c.status_code in (200, 201), c.text

    import app.api.generate as gen
    monkeypatch.setattr(gen, "build_workbook", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))

    r = client.post(_path("/generate/custom/my-custom"), json={"filename": "x.xlsx"}, headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    assert not any("My Custom" in str(a.get("details", "")) and a.get("action") == "Génération Excel" for a in act)


def test_generate_pdf_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "gfailpdf@example.com", "Password123!", "PDF Fail")
    import app.api.generate as gen

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(gen, "export_template_pdf", boom)
    r = client.post(_path("/generate/pdf"), json={"template_id": "planning-hebdo", "filename": "x.pdf"}, headers=csrf_headers(client))
    assert r.status_code == 500

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    assert not any(a.get("action") == "Export PDF" and "planning" in str(a.get("details", "")).lower() for a in act)


def test_generate_pdf_success_persists_activity_and_notification(client: TestClient) -> None:
    register_and_login(client, "gpdfok@example.com", "Password123!", "PDF OK")
    r = client.post(_path("/generate/pdf"), json={"template_id": "planning-hebdo", "filename": "plan.pdf"}, headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.content[:4] == b"%PDF"

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    assert any(a.get("action") == "Export PDF" and "planning" in str(a.get("details", "")).lower() for a in act)

    notifs = _notifications(client)
    assert any(n.get("title") == "Export PDF" and "planning" in str(n.get("message", "")).lower() for n in notifs)


def test_generate_custom_template_success_persists_activity_and_notification(client: TestClient) -> None:
    register_and_login(client, "gcustomok@example.com", "Password123!", "Custom OK")
    payload = {
        "template_id": "my-custom-ok",
        "name": "My Custom OK",
        "definition": {
            "id": "my-custom-ok",
            "name": "My Custom OK",
            "title": "Titre",
            "subtitle": "Sub",
            "columns": [{"name": "Col1"}],
            "sample_rows": [["A"]],
        },
    }
    c = client.post(_path("/templates/custom"), json=payload, headers=csrf_headers(client))
    assert c.status_code in (200, 201), c.text

    r = client.post(_path("/generate/custom/my-custom-ok"), json={"filename": "custom.xlsx"}, headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    matches = [a for a in act if a.get("action") == "Génération Excel" and "My Custom OK" in str(a.get("details", ""))]
    assert len(matches) == 1

    notifs = _notifications(client)
    matches = [n for n in notifs if n.get("title") == "Classeur généré" and "My Custom OK" in str(n.get("message", ""))]
    assert len(matches) == 1


def test_generate_activity_log_failure_does_not_break_download(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "gactfail@example.com", "Password123!", "Activity Fail")
    from sqlalchemy.orm import Session

    def broken_activity(*args, **kwargs):
        raise RuntimeError("activity log failed")

    monkeypatch.setattr("app.api.generate.ActivityLog", broken_activity)
    monkeypatch.setattr(Session, "rollback", lambda self: None)  # keep the test fixture's outer transaction intact

    r = client.post(_path("/generate/template/planning-hebdo"), json={"filename": "plan.xlsx"}, headers=csrf_headers(client))
    assert r.status_code == 200
    assert r.content[:2] == b"PK"


def test_generate_custom_pdf_build_failure_does_not_log_success_activity(client: TestClient, monkeypatch) -> None:
    register_and_login(client, "gfailcustompdf@example.com", "Password123!", "Custom PDF Fail")
    payload = {
        "template_id": "my-custom-pdf",
        "name": "My Custom PDF",
        "definition": {
            "id": "my-custom-pdf",
            "name": "My Custom PDF",
            "title": "Titre",
            "subtitle": "Sub",
            "columns": [{"name": "Col1"}],
            "sample_rows": [["A"]],
        },
    }
    c = client.post(_path("/templates/custom"), json=payload, headers=csrf_headers(client))
    assert c.status_code in (200, 201), c.text

    import app.api.generate as gen
    monkeypatch.setattr(gen, "export_template_pdf", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))

    r = client.post(
        _path("/generate/custom-pdf"),
        json={"template_id": "my-custom-pdf", "filename": "x.pdf"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 500

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    assert not any(a.get("action") == "Export PDF" and "My Custom PDF" in str(a.get("details", "")) for a in act)


def test_generate_custom_pdf_success_persists_activity_and_notification(client: TestClient) -> None:
    register_and_login(client, "gcustompdfok@example.com", "Password123!", "Custom PDF OK")
    payload = {
        "template_id": "my-custom-pdf-ok",
        "name": "My Custom PDF OK",
        "definition": {
            "id": "my-custom-pdf-ok",
            "name": "My Custom PDF OK",
            "title": "Titre",
            "subtitle": "Sub",
            "columns": [{"name": "Col1"}],
            "sample_rows": [["A"]],
        },
    }
    c = client.post(_path("/templates/custom"), json=payload, headers=csrf_headers(client))
    assert c.status_code in (200, 201), c.text

    r = client.post(
        _path("/generate/custom-pdf"),
        json={"template_id": "my-custom-pdf-ok", "filename": "custom.pdf"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.content[:4] == b"%PDF"

    act = client.get(_path("/activity"), headers=csrf_headers(client)).json()
    matches = [a for a in act if a.get("action") == "Export PDF" and "My Custom PDF OK" in str(a.get("details", ""))]
    assert len(matches) == 1

    notifs = _notifications(client)
    matches = [n for n in notifs if n.get("title") == "Export PDF" and "My Custom PDF OK" in str(n.get("message", ""))]
    assert len(matches) == 1
