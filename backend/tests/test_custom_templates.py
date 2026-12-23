from fastapi.testclient import TestClient

from tests.conftest import csrf_headers, register_and_login


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def _make_definition(template_id: str, name: str, ttype: str = "TABLE") -> dict:
    return {
        "id": template_id,
        "name": name,
        "category": "Autre",
        "description": "Modèle de test",
        "title": name,
        "subtitle": "",
        "columns": [
            {"name": "Colonne A", "width": 16, "dtype": "text", "total": False,
             "options": [], "hidden": False, "align": ""},
            {"name": "Colonne B", "width": 16, "dtype": "number", "total": True,
             "options": [], "hidden": False, "align": ""},
        ],
        "sample_rows": [],
        "display": {
            "show_title": True, "show_subtitle": True, "show_row_numbers": False,
            "show_borders": True, "enable_filters": True, "auto_fit": True,
            "include_sample_data": True,
        },
        "formatting": {
            "title_fill": "1F4E78", "title_color": "FFFFFF",
            "header_fill": "1F4E78", "header_color": "FFFFFF",
            "band_fill": "D9E2F3", "total_fill": "FFF2CC",
            "title_height": 30, "header_height": 24,
            "conditional": "none", "accent": "1F4E78", "chart": {"type": "none"},
        },
        "planning": {},
        "type": ttype,
        "source": "custom",
    }


def _create_custom(client: TestClient, template_id: str, name: str, ttype: str = "TABLE") -> dict:
    r = client.post(
        "/api/templates/custom",
        json={"template_id": template_id, "name": name, "definition": _make_definition(template_id, name, ttype)},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_custom_templates_crud(client: TestClient):
    register_and_login(client, "ct1@example.com", "Password123!", "Studio User")

    # Create
    tpl = _create_custom(client, "mon-planning", "Mon Planning", "PLANNING")
    assert tpl["template_id"] == "mon-planning"
    assert tpl["name"] == "Mon Planning"

    # List
    r = client.get("/api/templates/custom", headers=csrf_headers(client))
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 1
    assert data[0]["template_id"] == "mon-planning"

    # Update
    r = client.put(
        "/api/templates/custom/mon-planning",
        json={"name": "Mon Planning Révisé", "definition": _make_definition("mon-planning", "Mon Planning Révisé", "TABLE")},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Mon Planning Révisé"

    # Generate XLSX from custom template
    r = client.post("/api/generate/custom/mon-planning", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert r.content[:2] == b"PK"

    # Generate PDF from custom template
    r = client.post(
        "/api/generate/custom-pdf",
        json={"template_id": "mon-planning"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content[:4] == b"%PDF"

    # Delete
    r = client.delete("/api/templates/custom/mon-planning", headers=csrf_headers(client))
    assert r.status_code == 200

    # Gone after delete
    r = client.get("/api/templates/custom", headers=csrf_headers(client))
    assert r.status_code == 200
    assert len(r.json()) == 0


def test_custom_template_duplicate_id(client: TestClient):
    register_and_login(client, "ct2@example.com", "Password123!", "Dup Studio")
    _create_custom(client, "tpl-id", "Template 1")
    r = client.post(
        "/api/templates/custom",
        json={"template_id": "tpl-id", "name": "Template 2", "definition": _make_definition("tpl-id", "Template 2")},
        headers=csrf_headers(client),
    )
    assert r.status_code == 409, r.text


def test_custom_template_invalid_definition(client: TestClient):
    register_and_login(client, "ct3@example.com", "Password123!", "Invalid Studio")
    # columns is not a list -> TemplateColumn iteration fails
    r = client.post(
        "/api/templates/custom",
        json={"template_id": "bad", "name": "Bad", "definition": {"columns": "not-a-list"}},
        headers=csrf_headers(client),
    )
    assert r.status_code == 400, r.text


def test_custom_template_cross_user_isolation(client: TestClient):
    register_and_login(client, "cta@example.com", "Password123!", "Studio A")
    _create_custom(client, "secret-tpl", "Secret Template")

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "ctb@example.com", "Password123!", "Studio B")

    # B cannot list A's templates
    r = client.get("/api/templates/custom", headers=csrf_headers(client))
    assert r.status_code == 200
    assert len(r.json()) == 0

    # B cannot update A's template
    r = client.put(
        "/api/templates/custom/secret-tpl",
        json={"name": "Hacked", "definition": _make_definition("secret-tpl", "Hacked")},
        headers=csrf_headers(client),
    )
    assert r.status_code == 404

    # B cannot delete A's template
    r = client.delete("/api/templates/custom/secret-tpl", headers=csrf_headers(client))
    assert r.status_code == 404

    # B cannot generate from A's template
    r = client.post("/api/generate/custom/secret-tpl", headers=csrf_headers(client))
    assert r.status_code == 404

    # B cannot generate PDF from A's template
    r = client.post(
        "/api/generate/custom-pdf",
        json={"template_id": "secret-tpl"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 404

    # A data still intact
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "cta@example.com", "Password123!")
    r = client.get("/api/templates/custom", headers=csrf_headers(client))
    assert len(r.json()) == 1
    assert r.json()[0]["name"] == "Secret Template"


def test_custom_template_all_types(client: TestClient):
    register_and_login(client, "cttypes@example.com", "Password123!", "Types Studio")
    for ttype in ["TABLE", "PLANNING", "REPORT", "FORM", "DASHBOARD", "CARD", "DOCUMENT"]:
        tid = f"tpl-{ttype.lower()}"
        _create_custom(client, tid, f"Template {ttype}", ttype)
        r = client.post(f"/api/generate/custom/{tid}", headers=csrf_headers(client))
        assert r.status_code == 200, f"{ttype}: {r.text}"
        assert r.content[:2] == b"PK"

        r = client.post(
            "/api/generate/custom-pdf",
            json={"template_id": tid},
            headers=csrf_headers(client),
        )
        assert r.status_code == 200, f"{ttype} pdf: {r.text}"
        assert r.content[:4] == b"%PDF"


def test_custom_template_csrf_required(client: TestClient):
    register_and_login(client, "ctcrf@example.com", "Password123!", "CSRF Studio")
    r = client.post("/api/templates/custom", json={"template_id": "x", "name": "x", "definition": {}})
    assert r.status_code == 403, r.text


def test_custom_template_auth_required(client: TestClient):
    r = client.get("/api/templates/custom")
    assert r.status_code == 401, r.text
