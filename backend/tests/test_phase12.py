from fastapi.testclient import TestClient
import io
import json
from sqlalchemy import select, delete

from tests.conftest import csrf_headers, register_and_login
from app.core.db import SessionLocal
from app.models.user import User
from app.models.entities import CustomTemplateVersion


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


def _upload_json(client: TestClient, payload: dict, filename: str = "template.json") -> TestClient:
    """Helper to upload a JSON file via multipart/form-data."""
    content = json.dumps(payload).encode("utf-8")
    return client.post(
        "/api/templates/custom/import",
        files={"file": (filename, io.BytesIO(content), "application/json")},
        headers=csrf_headers(client),
    )


# ═════════════════════════════════════════════════════════════════════════════════
# Preview tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_preview_builtin_template(client: TestClient):
    register_and_login(client, "pv1@example.com", "Password123!", "Preview User")
    r = client.post("/api/generate/preview/admin-table", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/html")
    assert b"Tableau administratif" in r.content or b"Aper" in r.content


def test_preview_custom_template(client: TestClient):
    register_and_login(client, "pv2@example.com", "Password123!", "Preview Custom")
    _create_custom(client, "mon-planning", "Mon Planning", "PLANNING")
    r = client.post("/api/generate/preview/mon-planning", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/html")
    assert b"Mon Planning" in r.content


def test_preview_nonexistent(client: TestClient):
    register_and_login(client, "pv3@example.com", "Password123!", "Preview None")
    r = client.post("/api/generate/preview/no-such-template", headers=csrf_headers(client))
    assert r.status_code == 404


def test_preview_cross_user_isolation(client: TestClient):
    register_and_login(client, "pv4-a@example.com", "Password123!", "Preview A")
    _create_custom(client, "secret-preview", "Secret Preview")

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "pv4-b@example.com", "Password123!", "Preview B")

    r = client.post("/api/generate/preview/secret-preview", headers=csrf_headers(client))
    assert r.status_code == 404


# ═════════════════════════════════════════════════════════════════════════════════
# JSON Export / Import tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_export_custom_template_json(client: TestClient):
    register_and_login(client, "je1@example.com", "Password123!", "Export JSON")
    _create_custom(client, "json-tpl", "JSON Template")
    r = client.get("/api/templates/custom/json-tpl/export", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/json")
    data = r.json()
    assert data["name"] == "JSON Template"
    assert "definition" in data


def test_export_custom_template_nonexistent(client: TestClient):
    register_and_login(client, "je2@example.com", "Password123!", "Export None")
    r = client.get("/api/templates/custom/no-such/export", headers=csrf_headers(client))
    assert r.status_code == 404


def test_export_cross_user_isolation(client: TestClient):
    register_and_login(client, "je3-a@example.com", "Password123!", "Export A")
    _create_custom(client, "secret-export", "Secret Export")

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "je3-b@example.com", "Password123!", "Export B")

    r = client.get("/api/templates/custom/secret-export/export", headers=csrf_headers(client))
    assert r.status_code == 404


def test_import_custom_template_json(client: TestClient):
    register_and_login(client, "ji1@example.com", "Password123!", "Import JSON")
    json_payload = {
        "name": "Imported Template",
        "definition": _make_definition("imported-tpl", "Imported Template"),
    }
    r = _upload_json(client, json_payload, "template.json")
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["name"] == "Imported Template"
    assert data["template_id"] == "imported-template"


def test_import_custom_template_malformed_json(client: TestClient):
    register_and_login(client, "ji2@example.com", "Password123!", "Import Bad")
    r = client.post(
        "/api/templates/custom/import",
        files={"file": ("bad.json", io.BytesIO(b"{not valid json"), "application/json")},
        headers=csrf_headers(client),
    )
    assert r.status_code == 400


def test_import_custom_template_invalid_definition(client: TestClient):
    register_and_login(client, "ji3@example.com", "Password123!", "Import Invalid Def")
    json_payload = {
        "name": "Bad Def",
        "definition": {"columns": "not-a-list"},
    }
    r = _upload_json(client, json_payload, "baddef.json")
    assert r.status_code == 400


def test_import_custom_template_duplicate_id(client: TestClient):
    register_and_login(client, "ji4@example.com", "Password123!", "Import Dup")
    _create_custom(client, "existing-tpl", "Existing")
    json_payload = {
        "name": "Duplicate",
        "definition": _make_definition("existing-tpl", "Duplicate"),
    }
    r = _upload_json(client, json_payload, "dup.json")
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["template_id"] != "existing-tpl"


def test_import_cross_user_isolation(client: TestClient):
    register_and_login(client, "ji5-a@example.com", "Password123!", "Import A")
    _create_custom(client, "secret-import", "Secret Import")

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "ji5-b@example.com", "Password123!", "Import B")

    json_payload = {
        "name": "Stolen",
        "definition": _make_definition("secret-import", "Stolen"),
    }
    r = _upload_json(client, json_payload, "stolen.json")
    assert r.status_code == 201
    data = r.json()
    assert data["template_id"] != "secret-import"


# ═════════════════════════════════════════════════════════════════════════════════
# Output filename tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_generate_with_custom_filename(client: TestClient):
    register_and_login(client, "fn1@example.com", "Password123!", "Filename")
    _create_custom(client, "fn-tpl", "Filename Template")
    r = client.post(
        "/api/generate/custom/fn-tpl",
        json={"filename": "Mon Classeur Personnalise.xlsx"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"
    cd = r.headers.get("content-disposition", "")
    assert "Mon Classeur Personnalise.xlsx" in cd


def test_generate_builtin_with_custom_filename(client: TestClient):
    register_and_login(client, "fn2@example.com", "Password123!", "Filename Builtin")
    r = client.post(
        "/api/generate/template/admin-table",
        json={"filename": "Rapport Mensuel.xlsx"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.content[:2] == b"PK"
    cd = r.headers.get("content-disposition", "")
    assert "Rapport Mensuel.xlsx" in cd


def test_generate_pdf_with_custom_filename(client: TestClient):
    register_and_login(client, "fn3@example.com", "Password123!", "Filename PDF")
    _create_custom(client, "fn-pdf-tpl", "Filename PDF Template")
    r = client.post(
        "/api/generate/custom-pdf",
        json={"template_id": "fn-pdf-tpl", "filename": "Mon Rapport.pdf"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.content[:4] == b"%PDF"
    cd = r.headers.get("content-disposition", "")
    assert "Mon Rapport.pdf" in cd


def test_generate_filename_sanitization(client: TestClient):
    register_and_login(client, "fn4@example.com", "Password123!", "Filename Sanitize")
    _create_custom(client, "fn-sanitize", "Sanitize Template")
    r = client.post(
        "/api/generate/custom/fn-sanitize",
        json={"filename": "../../../etc/passwd.xlsx"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    cd = r.headers.get("content-disposition", "")
    assert "../" not in cd, f"Path traversal not sanitized: {cd}"
    assert not cd.strip().startswith("/"), f"Absolute path not sanitized: {cd}"


# ═════════════════════════════════════════════════════════════════════════════════
# Versioning tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_version_created_on_update(client: TestClient):
    register_and_login(client, "ver1@example.com", "Password123!", "Version User")
    _create_custom(client, "ver-tpl", "Version Template")

    # No versions initially
    r = client.get("/api/templates/custom/ver-tpl/versions", headers=csrf_headers(client))
    assert r.status_code == 200
    assert len(r.json()) == 0

    # Update creates version 1
    r = client.put(
        "/api/templates/custom/ver-tpl",
        json={"name": "Version Template v2", "definition": _make_definition("ver-tpl", "Version Template v2")},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200

    r = client.get("/api/templates/custom/ver-tpl/versions", headers=csrf_headers(client))
    assert r.status_code == 200
    versions = r.json()
    assert len(versions) == 1
    assert versions[0]["version_number"] == 1
    assert versions[0]["name"] == "Version Template"


def test_version_list_order(client: TestClient):
    register_and_login(client, "ver2@example.com", "Password123!", "Version Order")
    _create_custom(client, "ver-order", "Order Template")

    # Make 3 updates
    for i in range(2, 5):
        client.put(
            "/api/templates/custom/ver-order",
            json={"name": f"Order Template v{i}", "definition": _make_definition("ver-order", f"Order Template v{i}")},
            headers=csrf_headers(client),
        )

    r = client.get("/api/templates/custom/ver-order/versions", headers=csrf_headers(client))
    assert r.status_code == 200
    versions = r.json()
    assert len(versions) == 3
    assert versions[0]["version_number"] == 3
    assert versions[1]["version_number"] == 2
    assert versions[2]["version_number"] == 1


def test_version_restore(client: TestClient):
    register_and_login(client, "ver3@example.com", "Password123!", "Version Restore")
    _create_custom(client, "ver-restore", "Restore Template")

    client.put(
        "/api/templates/custom/ver-restore",
        json={"name": "Restore Template v2", "definition": _make_definition("ver-restore", "Restore Template v2")},
        headers=csrf_headers(client),
    )

    # Restore version 1
    r = client.post(
        "/api/templates/custom/ver-restore/versions/1/restore",
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Restore Template"

    # Verify current state is restored
    r = client.get("/api/templates/custom", headers=csrf_headers(client))
    tpl = [t for t in r.json() if t["template_id"] == "ver-restore"][0]
    assert tpl["name"] == "Restore Template"


def test_version_restore_nonexistent(client: TestClient):
    register_and_login(client, "ver4@example.com", "Password123!", "Version Restore None")
    _create_custom(client, "ver-none", "None Template")
    r = client.post(
        "/api/templates/custom/ver-none/versions/99/restore",
        headers=csrf_headers(client),
    )
    assert r.status_code == 404


def test_version_cross_user_isolation(client: TestClient):
    register_and_login(client, "ver5-a@example.com", "Password123!", "Version Iso A")
    _create_custom(client, "ver-secret", "Secret Version")

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "ver5-b@example.com", "Password123!", "Version Iso B")

    r = client.get("/api/templates/custom/ver-secret/versions", headers=csrf_headers(client))
    assert r.status_code == 404

    r = client.post(
        "/api/templates/custom/ver-secret/versions/1/restore",
        headers=csrf_headers(client),
    )
    assert r.status_code == 404


# ═════════════════════════════════════════════════════════════════════════════════
# XSS Security tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_preview_xss_column_name(client: TestClient):
    """Malicious column names should be HTML-escaped, not executed."""
    register_and_login(client, "xss1@example.com", "Password123!", "XSS User")
    xss_def = _make_definition("xss-tpl", "XSS Template")
    xss_def["columns"][0]["name"] = '<script>alert("xss")</script>'
    xss_def["columns"][1]["name"] = '<img src=x onerror=alert(1)>'
    r = client.post(
        "/api/templates/custom",
        json={"template_id": "xss-tpl", "name": "XSS Template", "definition": xss_def},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text
    r = client.post("/api/generate/preview/xss-tpl", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    body = r.text
    # Script tags should be escaped, not present as raw <script>
    assert "<script>" not in body
    assert "&lt;script&gt;" in body
    assert "onerror=" not in body or "&lt;img" in body


def test_preview_xss_title(client: TestClient):
    register_and_login(client, "xss2@example.com", "Password123!", "XSS User 2")
    xss_def = _make_definition("xss-tpl-2", 'XSS <script>alert("title")</script>')
    r = client.post(
        "/api/templates/custom",
        json={"template_id": "xss-tpl-2", "name": 'XSS <script>alert("title")</script>', "definition": xss_def},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text
    r = client.post("/api/generate/preview/xss-tpl-2", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    body = r.text
    assert "<script>" not in body
    assert "&lt;script&gt;" in body


def test_preview_xss_cell_value(client: TestClient):
    register_and_login(client, "xss3@example.com", "Password123!", "XSS User 3")
    xss_def = _make_definition("xss-tpl-3", "XSS Cell")
    # sample_rows must be list of lists (engine expects positional values)
    xss_def["sample_rows"] = [['<iframe src="javascript:alert(1)"></iframe>', 'val2']]
    r = client.post(
        "/api/templates/custom",
        json={"template_id": "xss-tpl-3", "name": "XSS Cell", "definition": xss_def},
        headers=csrf_headers(client),
    )
    assert r.status_code == 201, r.text
    r = client.post("/api/generate/preview/xss-tpl-3", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    body = r.text
    assert "<iframe" not in body
    assert "&lt;iframe" in body


# ═════════════════════════════════════════════════════════════════════════════════
# Version retention tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_version_retention_limit(client: TestClient):
    """More than 50 updates should keep only the 50 newest versions."""
    register_and_login(client, "vr1@example.com", "Password123!", "Retention User")
    _create_custom(client, "vr-tpl", "Retention Template")

    # Make 55 updates (creates versions 1 through 55)
    for i in range(2, 57):
        client.put(
            "/api/templates/custom/vr-tpl",
            json={"name": f"Retention Template v{i}", "definition": _make_definition("vr-tpl", f"Retention Template v{i}")},
            headers=csrf_headers(client),
        )

    r = client.get("/api/templates/custom/vr-tpl/versions", headers=csrf_headers(client))
    assert r.status_code == 200
    versions = r.json()
    assert len(versions) == 50, f"Expected 50 versions, got {len(versions)}"
    # Should be the newest 50: versions 6 through 55
    assert versions[0]["version_number"] == 55
    assert versions[-1]["version_number"] == 6


# ═════════════════════════════════════════════════════════════════════════════════
# Version restore validation tests
# ═════════════════════════════════════════════════════════════════════════════════

def test_version_restore_corrupted_definition(client: TestClient, db_session):
    """Restoring a version with corrupted definition_json should fail with 400."""
    register_and_login(client, "vr2@example.com", "Password123!", "Restore Validate")
    _create_custom(client, "vr-bad", "Bad Version Template")

    # Create a valid version via update
    client.put(
        "/api/templates/custom/vr-bad",
        json={"name": "Bad Version v2", "definition": _make_definition("vr-bad", "Bad Version v2")},
        headers=csrf_headers(client),
    )

    # Manually corrupt the version's definition_json in the database
    from app.models.entities import CustomTemplateVersion
    version = db_session.scalar(
        select(CustomTemplateVersion).where(
            CustomTemplateVersion.template_id == "vr-bad",
            CustomTemplateVersion.version_number == 1,
        )
    )
    assert version is not None, "Version 1 should exist"
    version.definition_json = "{not valid json"
    db_session.commit()

    # Restore should fail with 400 because the definition is invalid
    r = client.post(
        "/api/templates/custom/vr-bad/versions/1/restore",
        headers=csrf_headers(client),
    )
    assert r.status_code == 400, f"Expected 400 for corrupted definition, got {r.status_code}: {r.text}"
    # Template should not have been modified
    r = client.get("/api/templates/custom", headers=csrf_headers(client))
    tpl = [t for t in r.json() if t["template_id"] == "vr-bad"][0]
    assert tpl["name"] == "Bad Version v2"


def test_delete_template_cascades_versions(client: TestClient):
    """Deleting a template should also delete its versions (cascade)."""
    register_and_login(client, "vr3@example.com", "Password123!", "Cascade User")
    _create_custom(client, "vr-cascade", "Cascade Template")
    client.put(
        "/api/templates/custom/vr-cascade",
        json={"name": "Cascade v2", "definition": _make_definition("vr-cascade", "Cascade v2")},
        headers=csrf_headers(client),
    )
    # Verify version exists
    r = client.get("/api/templates/custom/vr-cascade/versions", headers=csrf_headers(client))
    assert r.status_code == 200
    assert len(r.json()) == 1

    # Delete template
    r = client.delete("/api/templates/custom/vr-cascade", headers=csrf_headers(client))
    assert r.status_code == 200

    # Verify versions are gone
    r = client.get("/api/templates/custom/vr-cascade/versions", headers=csrf_headers(client))
    assert r.status_code == 404  # template no longer exists


def test_delete_template_cascades_versions_at_db_level(client: TestClient, db_session):
    """Deleting a template at the DB level should cascade-delete its versions.

    This test bypasses the API endpoint (which manually deletes versions) and
    instead deletes the parent template directly through the DB session to prove
    that SQLite foreign-key enforcement with ON DELETE CASCADE works at the
    database level.
    """
    register_and_login(client, "vr6@example.com", "Password123!", "DB Cascade User")
    _create_custom(client, "vr-db-cascade", "DB Cascade Template")
    client.put(
        "/api/templates/custom/vr-db-cascade",
        json={"name": "DB Cascade v2", "definition": _make_definition("vr-db-cascade", "DB Cascade v2")},
        headers=csrf_headers(client),
    )
    # Verify version exists via API
    r = client.get("/api/templates/custom/vr-db-cascade/versions", headers=csrf_headers(client))
    assert r.status_code == 200
    assert len(r.json()) == 1

    # Delete the parent template directly through the DB session (bypassing API)
    from app.models.entities import CustomTemplate
    template = db_session.scalar(
        select(CustomTemplate).where(
            CustomTemplate.template_id == "vr-db-cascade",
        )
    )
    assert template is not None, "Template should exist before deletion"
    db_session.delete(template)
    db_session.commit()

    # Verify versions are gone at DB level
    remaining_versions = db_session.scalars(
        select(CustomTemplateVersion).where(
            CustomTemplateVersion.template_id == "vr-db-cascade",
        )
    ).all()
    assert len(remaining_versions) == 0, "All versions should be cascade-deleted"

    # Verify template is gone
    remaining_template = db_session.scalar(
        select(CustomTemplate).where(
            CustomTemplate.template_id == "vr-db-cascade",
        )
    )
    assert remaining_template is None, "Template should be deleted"

