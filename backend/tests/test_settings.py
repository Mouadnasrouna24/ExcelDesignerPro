from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select

import app.api.generate as generate_api
from app.core.config import settings
from app.engine.exceldesigner import plan_from_text
from app.models.entities import ActivityLog, UserSetting
from tests.conftest import csrf_headers, register_and_login


def _login(client: TestClient, email: str, password: str, name: str = "Admin") -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


DEFAULT_THEME = "professional"
ALLOWED_THEMES = ["matrix", "professional", "warm"]


def _first_template_id(client: TestClient) -> str:
    r = client.get("/api/generate/templates", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    ids = [t["id"] for t in r.json()]
    assert ids, "no built-in templates available"
    return ids[0]


def _matrix_fill_present(content: bytes) -> bool:
    wb = load_workbook(BytesIO(content))
    ws = wb.worksheets[0]
    for row in ws.iter_rows(min_row=1, max_row=5):
        for cell in row:
            fill = getattr(cell, "fill", None)
            if fill and getattr(fill, "fgColor", None) and fill.fgColor.rgb:
                if "0a4a0a" in str(fill.fgColor.rgb).lower():
                    return True
    return False


def _professional_fill_present(content: bytes) -> bool:
    wb = load_workbook(BytesIO(content))
    ws = wb.worksheets[0]
    for row in ws.iter_rows(min_row=1, max_row=5):
        for cell in row:
            fill = getattr(cell, "fill", None)
            if fill and getattr(fill, "fgColor", None) and fill.fgColor.rgb:
                if "1f4e78" in str(fill.fgColor.rgb).lower():
                    return True
    return False


def test_settings_read_returns_defaults(client: TestClient):
    register_and_login(client, "s1@example.com", "Password123!", "S1")
    r = client.get("/api/settings")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["theme"] == DEFAULT_THEME
    assert data["rows"] == 15
    assert data["output_name"] == "design.xlsx"
    assert data["auto_open"] is True
    assert data["remember"] is True
    assert data["last_mode"] == "home"
    assert data["ai_url"] == "http://localhost:11434"
    assert data["ai_model"] == "llama3.1"


def test_settings_update_partial_and_persisted(client: TestClient):
    register_and_login(client, "s2@example.com", "Password123!", "S2")
    r = client.put(
        "/api/settings",
        json={"theme": "matrix", "rows": 20, "output_name": "Mon_classeur.xlsx"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["theme"] == "matrix"
    assert data["rows"] == 20
    assert data["output_name"] == "Mon_classeur.xlsx"
    # Untouched fields keep their defaults.
    assert data["auto_open"] is True
    assert data["remember"] is True
    assert data["ai_url"] == "http://localhost:11434"

    # Persisted: a fresh GET returns the same values.
    r = client.get("/api/settings")
    assert r.status_code == 200
    again = r.json()
    assert again["theme"] == "matrix"
    assert again["rows"] == 20
    assert again["output_name"] == "Mon_classeur.xlsx"


def test_settings_update_boolean_fields(client: TestClient):
    register_and_login(client, "s3@example.com", "Password123!", "S3")
    r = client.put(
        "/api/settings",
        json={"auto_open": False, "remember": False, "last_mode": "generer"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["auto_open"] is False
    assert data["remember"] is False
    assert data["last_mode"] == "generer"


def test_settings_ai_url_and_model(client: TestClient):
    register_and_login(client, "s4@example.com", "Password123!", "S4")
    r = client.put(
        "/api/settings",
        json={"ai_url": "https://ollama.example.com:11434", "ai_model": "mistral"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ai_url"] == "https://ollama.example.com:11434"
    assert data["ai_model"] == "mistral"


@pytest.mark.parametrize("bad_theme", ["dark", "PROFESSIONAL", "matrix ", "", "123"])
def test_settings_invalid_theme_rejected(client: TestClient, bad_theme: str):
    register_and_login(client, "s5@example.com", "Password123!", "S5")
    r = client.put(
        "/api/settings",
        json={"theme": bad_theme},
        headers=csrf_headers(client),
    )
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("bad_rows", [7, 31, 0, 100])
def test_settings_invalid_rows_rejected(client: TestClient, bad_rows: int):
    register_and_login(client, "s6@example.com", "Password123!", "S6")
    r = client.put(
        "/api/settings",
        json={"rows": bad_rows},
        headers=csrf_headers(client),
    )
    assert r.status_code == 422, r.text


def test_settings_rows_boundaries_accepted(client: TestClient):
    register_and_login(client, "s7@example.com", "Password123!", "S7")
    for rows in (8, 30):
        r = client.put(
            "/api/settings",
            json={"rows": rows},
            headers=csrf_headers(client),
        )
        assert r.status_code == 200, r.text
        assert r.json()["rows"] == rows


def test_settings_empty_output_name_rejected(client: TestClient):
    register_and_login(client, "s8@example.com", "Password123!", "S8")
    r = client.put(
        "/api/settings",
        json={"output_name": ""},
        headers=csrf_headers(client),
    )
    assert r.status_code == 422, r.text


def test_settings_invalid_ai_url_rejected(client: TestClient):
    register_and_login(client, "s9@example.com", "Password123!", "S9")
    for bad_url in ["ftp://example.com", "not-a-url", "localhost:11434", ""]:
        r = client.put(
            "/api/settings",
            json={"ai_url": bad_url},
            headers=csrf_headers(client),
        )
        assert r.status_code == 422, r.text


def test_settings_empty_ai_model_rejected(client: TestClient):
    register_and_login(client, "s10@example.com", "Password123!", "S10")
    r = client.put(
        "/api/settings",
        json={"ai_model": ""},
        headers=csrf_headers(client),
    )
    assert r.status_code == 422, r.text


def test_user_a_cannot_read_or_modify_user_b_settings(client: TestClient):
    register_and_login(client, "a@example.com", "Password123!", "User A")
    a_settings = client.get("/api/settings").json()
    a_theme = a_settings["theme"]

    # User A sets a distinctive theme.
    client.put(
        "/api/settings",
        json={"theme": "warm", "output_name": "A_file.xlsx"},
        headers=csrf_headers(client),
    )

    # Switch to User B.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "b@example.com", "Password123!", "User B")

    # B cannot read A's settings (gets B's own defaults instead).
    b_settings = client.get("/api/settings").json()
    assert b_settings["theme"] == DEFAULT_THEME
    assert b_settings["output_name"] == "design.xlsx"

    # B cannot modify A's settings: B's update only touches B's row.
    client.put(
        "/api/settings",
        json={"theme": "matrix", "output_name": "B_file.xlsx"},
        headers=csrf_headers(client),
    )
    assert client.get("/api/settings").json()["theme"] == "matrix"

    # Switch back to A: A's settings are intact and isolated.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "a@example.com", "Password123!")
    assert client.get("/api/settings").json()["theme"] == "warm"
    assert client.get("/api/settings").json()["output_name"] == "A_file.xlsx"


def test_settings_put_requires_csrf(client: TestClient):
    register_and_login(client, "cs1@example.com", "Password123!", "CS1")
    # No CSRF header at all.
    r = client.put("/api/settings", json={"theme": "matrix"})
    assert r.status_code == 403, r.text
    assert "CSRF" in r.json()["detail"]

    # Wrong CSRF token.
    r = client.put(
        "/api/settings",
        json={"theme": "matrix"},
        headers={settings.csrf_header_name: "wrong-token"},
    )
    assert r.status_code == 403, r.text

    # Valid CSRF token succeeds.
    r = client.put(
        "/api/settings",
        json={"theme": "matrix"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text


def test_reset_data_requires_csrf(client: TestClient):
    register_and_login(client, "cs2@example.com", "Password123!", "CS2")
    r = client.post("/api/settings/reset-data")
    assert r.status_code == 403, r.text
    r = client.post("/api/settings/reset-data", headers={settings.csrf_header_name: "wrong-token"})
    assert r.status_code == 403, r.text
    r = client.post("/api/settings/reset-data", headers=csrf_headers(client))
    assert r.status_code == 200, r.text


def test_settings_persist_across_logout_login(client: TestClient):
    register_and_login(client, "p1@example.com", "Password123!", "P1")
    client.put(
        "/api/settings",
        json={"theme": "matrix", "rows": 25, "output_name": "persist.xlsx"},
        headers=csrf_headers(client),
    )
    # Logout clears session cookies but settings live in the DB tied to the user.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    assert client.get("/api/auth/me").status_code == 401

    # Log back in as the same user.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "p1@example.com", "Password123!")
    data = client.get("/api/settings").json()
    assert data["theme"] == "matrix"
    assert data["rows"] == 25
    assert data["output_name"] == "persist.xlsx"


def test_theme_setting_affects_generated_excel(client: TestClient):
    register_and_login(client, "t1@example.com", "Password123!", "T1")
    template_id = _first_template_id(client)

    # Default professional theme -> professional header fill in output.
    client.put("/api/settings", json={"theme": "professional"}, headers=csrf_headers(client))
    r = client.post(f"/api/generate/template/{template_id}", json={}, headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert _professional_fill_present(r.content)

    # Switch to matrix -> matrix header fill in output.
    client.put("/api/settings", json={"theme": "matrix"}, headers=csrf_headers(client))
    r = client.post(f"/api/generate/template/{template_id}", json={}, headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert _matrix_fill_present(r.content)


def test_ai_settings_reflected_in_ai_status(client: TestClient):
    register_and_login(client, "ai1@example.com", "Password123!", "AI1")
    client.put(
        "/api/settings",
        json={"ai_url": "https://ollama.example.com:11434", "ai_model": "mistral"},
        headers=csrf_headers(client),
    )
    r = client.get("/api/generate/ai-status")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["url"] == "https://ollama.example.com:11434"
    assert data["model"] == "mistral"


def test_reset_data_preserves_settings_and_is_per_user(client: TestClient):
    # User A creates business data and custom settings.
    register_and_login(client, "ra@example.com", "Password123!", "Reset A")
    client.put(
        "/api/settings",
        json={"theme": "warm", "rows": 22, "output_name": "RA.xlsx"},
        headers=csrf_headers(client),
    )
    create = client.post(
        "/api/records/client",
        json={
            "nom": "Client RA",
            "categorie": "Entreprise",
            "description": "owned by A",
            "date": "2026-03-15",
            "montant": 100.0,
            "statut": "Actif",
        },
        headers=csrf_headers(client),
    )
    assert create.status_code == 201, create.text

    # User B has separate data.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "rb@example.com", "Password123!", "Reset B")
    client.post(
        "/api/records/client",
        json={
            "nom": "Client RB",
            "categorie": "Entreprise",
            "description": "owned by B",
            "date": "2026-03-15",
            "montant": 50.0,
            "statut": "Actif",
        },
        headers=csrf_headers(client),
    )

    # Switch back to A and reset only A's data.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "ra@example.com", "Password123!")
    r = client.post("/api/settings/reset-data", headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["deleted"] >= 1

    # A's settings are preserved after reset.
    s = client.get("/api/settings").json()
    assert s["theme"] == "warm"
    assert s["rows"] == 22
    assert s["output_name"] == "RA.xlsx"

    # A's client data is gone.
    assert client.get("/api/records/client").json() == []

    # B's data is untouched (ownership safety).
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "rb@example.com", "Password123!")
    b_clients = client.get("/api/records/client").json()
    assert any(c["nom"] == "Client RB" for c in b_clients)
    assert all(c["nom"] != "Client RA" for c in b_clients)


# ═════════════════════════════════════════════════════════════════════════════
# Phase 14.1 — settings fidelity (remember / auto-open / AI / last mode)
# ═════════════════════════════════════════════════════════════════════════════

REMEMBER_PAYLOAD = {
    "theme": "warm",
    "rows": 22,
    "output_name": "remember.xlsx",
    "auto_open": False,
    "last_mode": "generer",
    "ai_url": "https://remember.example.com:11434",
    "ai_model": "mistral",
}


@pytest.mark.parametrize("remember", [True, False])
def test_remember_controls_durable_persistence(client: TestClient, remember: bool):
    """Desktop parity: changes apply now; only remember=true writes them durably."""
    register_and_login(client, f"rem{remember}@example.com", "Password123!", "Remember")

    r = client.put(
        "/api/settings",
        json={**REMEMBER_PAYLOAD, "remember": remember},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    echoed = r.json()
    for key, value in {**REMEMBER_PAYLOAD, "remember": remember}.items():
        assert echoed[key] == value

    # In-session reads always show the applied values.
    current = client.get("/api/settings").json()
    for key, value in {**REMEMBER_PAYLOAD, "remember": remember}.items():
        assert current[key] == value

    # A fresh login is a new session: only remember=true survives it.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, f"rem{remember}@example.com", "Password123!")
    after = client.get("/api/settings").json()
    if remember:
        for key, value in {**REMEMBER_PAYLOAD, "remember": True}.items():
            assert after[key] == value
    else:
        assert after["theme"] == DEFAULT_THEME
        assert after["rows"] == 15
        assert after["output_name"] == "design.xlsx"
        assert after["auto_open"] is True
        assert after["last_mode"] == "home"
        assert after["ai_url"] == "http://localhost:11434"
        assert after["ai_model"] == "llama3.1"
        assert after["remember"] is True


def test_remember_false_can_be_reenabled_and_flushes_session_changes(client: TestClient):
    """Desktop keeps editing in memory; flipping remember back on saves it all."""
    register_and_login(client, "remback@example.com", "Password123!", "RemBack")
    client.put(
        "/api/settings",
        json={"remember": False, "theme": "warm", "rows": 24, "auto_open": False},
        headers=csrf_headers(client),
    )
    r = client.put("/api/settings", json={"remember": True}, headers=csrf_headers(client))
    assert r.status_code == 200, r.text
    assert r.json()["theme"] == "warm"
    assert r.json()["rows"] == 24
    assert r.json()["auto_open"] is False
    assert r.json()["remember"] is True

    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "remback@example.com", "Password123!")
    persisted = client.get("/api/settings").json()
    assert persisted["theme"] == "warm"
    assert persisted["rows"] == 24
    assert persisted["auto_open"] is False
    assert persisted["remember"] is True


def test_remember_false_session_settings_are_isolated_between_users(client: TestClient):
    register_and_login(client, "ov-a@example.com", "Password123!", "Overlay A")
    client.put(
        "/api/settings",
        json={"remember": False, "ai_url": "https://a.example.com:11434", "ai_model": "a-model"},
        headers=csrf_headers(client),
    )

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "ov-b@example.com", "Password123!", "Overlay B")
    b = client.get("/api/settings").json()
    assert b["ai_url"] == "http://localhost:11434"
    assert b["ai_model"] == "llama3.1"
    client.put(
        "/api/settings",
        json={"remember": False, "ai_url": "https://b.example.com:11434", "ai_model": "b-model"},
        headers=csrf_headers(client),
    )
    assert client.get("/api/settings").json()["ai_model"] == "b-model"

    # A's next login is a new session and never sees B's (or its own old) overlay.
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "ov-a@example.com", "Password123!")
    a = client.get("/api/settings").json()
    assert a["ai_url"] == "http://localhost:11434"
    assert a["ai_model"] == "llama3.1"
    assert a["remember"] is True


def test_last_mode_restored_after_login_and_isolated_per_user(client: TestClient):
    register_and_login(client, "mode-a@example.com", "Password123!", "Mode A")
    client.put("/api/settings", json={"last_mode": "rapports"}, headers=csrf_headers(client))
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "mode-b@example.com", "Password123!", "Mode B")
    client.put("/api/settings", json={"last_mode": "generer"}, headers=csrf_headers(client))

    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "mode-a@example.com", "Password123!")
    assert client.get("/api/settings").json()["last_mode"] == "rapports"
    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "mode-b@example.com", "Password123!")
    assert client.get("/api/settings").json()["last_mode"] == "generer"


def test_invalid_last_mode_rejected_and_corrupt_value_falls_back(
    client: TestClient, db_session
):
    logged = register_and_login(client, "mode-bad@example.com", "Password123!", "Mode Bad")
    bad = client.put(
        "/api/settings", json={"last_mode": "admin"}, headers=csrf_headers(client)
    )
    assert bad.status_code == 422, bad.text
    assert client.get("/api/settings").json()["last_mode"] == "home"

    # Legacy/corrupt durable values must not restore an unsupported page.
    row = db_session.scalar(
        select(UserSetting).where(UserSetting.user_id == logged["user"]["id"])
    )
    row.last_mode = "admin"
    db_session.commit()
    assert client.get("/api/settings").json()["last_mode"] == "home"


def test_partial_update_preserves_other_settings(client: TestClient):
    register_and_login(client, "partial@example.com", "Password123!", "Partial")
    client.put(
        "/api/settings",
        json={
            "theme": "matrix",
            "rows": 26,
            "output_name": "partial.xlsx",
            "auto_open": False,
            "last_mode": "stock",
        },
        headers=csrf_headers(client),
    )
    client.put(
        "/api/settings",
        json={"ai_url": "https://partial.example.com:11434"},
        headers=csrf_headers(client),
    )
    data = client.get("/api/settings").json()
    assert data["theme"] == "matrix"
    assert data["rows"] == 26
    assert data["output_name"] == "partial.xlsx"
    assert data["auto_open"] is False
    assert data["last_mode"] == "stock"
    assert data["ai_url"] == "https://partial.example.com:11434"
    assert data["ai_model"] == "llama3.1"


def test_auto_open_is_per_user_and_persisted(client: TestClient):
    register_and_login(client, "auto-a@example.com", "Password123!", "Auto A")
    client.put("/api/settings", json={"auto_open": False}, headers=csrf_headers(client))
    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "auto-b@example.com", "Password123!", "Auto B")
    assert client.get("/api/settings").json()["auto_open"] is True

    client.post("/api/auth/logout", headers=csrf_headers(client))
    _login(client, "auto-a@example.com", "Password123!")
    assert client.get("/api/settings").json()["auto_open"] is False


def test_settings_require_authentication(client: TestClient):
    assert client.get("/api/settings").status_code == 401
    register_and_login(client, "auth-check@example.com", "Password123!", "Auth")
    client.post("/api/auth/logout", headers=csrf_headers(client))
    assert client.get("/api/settings").status_code == 401


def _record_ollama_calls(monkeypatch, calls: list, *, connected: bool = True):
    class RecordingOllama:
        def __init__(self, base_url: str, model: str, timeout: int, **kwargs):
            self.base_url = base_url
            self.model = model
            self.timeout = timeout
            calls.append((base_url, model, timeout))

        def check_connection(self):
            return connected, "fake connection"

    monkeypatch.setattr(generate_api, "OllamaClient", RecordingOllama)


def test_ai_settings_change_actual_ollama_request_configuration(
    client: TestClient, monkeypatch
):
    register_and_login(client, "ai-config@example.com", "Password123!", "AI Config")
    calls: list = []
    _record_ollama_calls(monkeypatch, calls)
    monkeypatch.setattr(
        generate_api, "plan_with_ai", lambda desc, oc: plan_from_text(desc, 8)
    )

    for url, model in [
        ("https://one.example.com:11434", "llama3.1"),
        ("https://two.example.com:11434", "mistral"),
    ]:
        updated = client.put(
            "/api/settings",
            json={"ai_url": url, "ai_model": model},
            headers=csrf_headers(client),
        )
        assert updated.status_code == 200, updated.text
        generated = client.post(
            "/api/generate/ai",
            json={"description": "Table with columns Date, Item, Amount", "rows": 8},
            headers=csrf_headers(client),
        )
        assert generated.status_code == 200, generated.text

    assert [call[:2] for call in calls] == [
        ("https://one.example.com:11434", "llama3.1"),
        ("https://two.example.com:11434", "mistral"),
    ]


def test_ai_settings_are_isolated_between_users(client: TestClient, monkeypatch):
    calls: list = []
    _record_ollama_calls(monkeypatch, calls)
    monkeypatch.setattr(
        generate_api, "plan_with_ai", lambda desc, oc: plan_from_text(desc, 8)
    )

    register_and_login(client, "ai-iso-a@example.com", "Password123!", "AI A")
    client.put(
        "/api/settings",
        json={"ai_url": "https://a-ollama.example.com", "ai_model": "model-a"},
        headers=csrf_headers(client),
    )
    assert client.post(
        "/api/generate/ai",
        json={"description": "Liste clients", "rows": 8},
        headers=csrf_headers(client),
    ).status_code == 200

    client.post("/api/auth/logout", headers=csrf_headers(client))
    register_and_login(client, "ai-iso-b@example.com", "Password123!", "AI B")
    b_settings = client.get("/api/settings").json()
    assert b_settings["ai_url"] == "http://localhost:11434"
    assert b_settings["ai_model"] == "llama3.1"
    assert client.post(
        "/api/generate/ai",
        json={"description": "Liste clients", "rows": 8},
        headers=csrf_headers(client),
    ).status_code == 200

    assert [call[:2] for call in calls] == [
        ("https://a-ollama.example.com", "model-a"),
        ("http://localhost:11434", "llama3.1"),
    ]


def test_ai_unavailable_falls_back_to_local_planner(
    client: TestClient, monkeypatch, db_session
):
    logged = register_and_login(client, "ai-fallback@example.com", "Password123!", "AI FB")
    calls: list = []
    _record_ollama_calls(monkeypatch, calls, connected=False)

    def _unexpected_ai_call(*args, **kwargs):
        raise AssertionError("plan_with_ai must not run when Ollama is offline")

    monkeypatch.setattr(generate_api, "plan_with_ai", _unexpected_ai_call)
    r = client.post(
        "/api/generate/ai",
        json={"description": "Suivi des depenses", "rows": 8},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert len(calls) == 1
    logs = [
        log
        for log in db_session.scalars(
            select(ActivityLog).where(ActivityLog.user_id == logged["user"]["id"])
        ).all()
        if "fallback local" in log.details
    ]
    assert logs, "local planner fallback was not recorded"


def test_invalid_ai_url_does_not_change_saved_settings(client: TestClient):
    register_and_login(client, "ai-invalid@example.com", "Password123!", "AI Bad")
    client.put(
        "/api/settings",
        json={"ai_url": "https://valid.example.com", "ai_model": "mistral"},
        headers=csrf_headers(client),
    )
    for bad_url in ["http://", "https://", "ftp://host", "not-a-url"]:
        r = client.put(
            "/api/settings", json={"ai_url": bad_url}, headers=csrf_headers(client)
        )
        assert r.status_code == 422, r.text
        assert client.get("/api/settings").json()["ai_url"] == "https://valid.example.com"


def test_remember_false_ai_settings_still_affect_generation(
    client: TestClient, monkeypatch
):
    register_and_login(client, "ai-session@example.com", "Password123!", "AI Session")
    calls: list = []
    _record_ollama_calls(monkeypatch, calls)
    monkeypatch.setattr(
        generate_api, "plan_with_ai", lambda desc, oc: plan_from_text(desc, 8)
    )
    client.put(
        "/api/settings",
        json={
            "remember": False,
            "ai_url": "https://session.example.com:11434",
            "ai_model": "session-model",
        },
        headers=csrf_headers(client),
    )
    status = client.get("/api/generate/ai-status").json()
    assert status["url"] == "https://session.example.com:11434"
    assert status["model"] == "session-model"
    calls.clear()  # isolate the configuration used by the generation request
    generated = client.post(
        "/api/generate/ai",
        json={"description": "Planning hebdomadaire", "rows": 8},
        headers=csrf_headers(client),
    )
    assert generated.status_code == 200, generated.text
    assert [call[:2] for call in calls] == [
        ("https://session.example.com:11434", "session-model")
    ]
