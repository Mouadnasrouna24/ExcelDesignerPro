from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import UniqueConstraint, create_engine, inspect, select, text

from app.api.templates_api import _enforce_version_retention
from app.core.config import settings
from app.models.entities import CustomTemplate, CustomTemplateVersion
from app.models.user import User
from tests.conftest import csrf_headers, register_and_login

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_ALEMBIC_DIR = _BACKEND_DIR / "alembic"


def _make_definition(template_id: str, name: str) -> dict:
    return {
        "id": template_id,
        "name": name,
        "category": "Autre",
        "description": "Test",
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
        "type": "TABLE",
        "source": "custom",
    }


def _create_custom(client: TestClient, template_id: str, name: str) -> dict:
    response = client.post(
        "/api/templates/custom",
        json={"template_id": template_id, "name": name, "definition": _make_definition(template_id, name)},
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _update_custom(client: TestClient, template_id: str, name: str) -> None:
    response = client.put(
        f"/api/templates/custom/{template_id}",
        json={"name": name, "definition": _make_definition(template_id, name)},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text


def _login(client: TestClient, email: str, password: str) -> None:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text


def _logout(client: TestClient) -> None:
    response = client.post("/api/auth/logout", headers=csrf_headers(client))
    assert response.status_code == 200, response.text


def _user_id(db_session, email: str) -> int:
    user_id = db_session.scalar(select(User.id).where(User.email == email))
    assert user_id is not None
    return int(user_id)


# ── Application-level cross-user isolation ──────────────────────────────────


def test_template_versions_are_isolated_when_template_ids_collide(client: TestClient, db_session):
    """Same template_id for two users must not leak or mix version snapshots."""
    register_and_login(client, "version-iso-a@example.com", "Password123!", "Version Iso A")
    _create_custom(client, "shared-id", "A original")
    _update_custom(client, "shared-id", "A modified")
    _logout(client)

    register_and_login(client, "version-iso-b@example.com", "Password123!", "Version Iso B")
    _create_custom(client, "shared-id", "B original")
    _update_custom(client, "shared-id", "B modified")

    response = client.get("/api/templates/custom/shared-id/versions", headers=csrf_headers(client))
    assert response.status_code == 200, response.text
    assert [(v["version_number"], v["name"]) for v in response.json()] == [(1, "B original")]

    # B restores only its own version.
    response = client.post(
        "/api/templates/custom/shared-id/versions/1/restore",
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "B original"

    _logout(client)
    _login(client, "version-iso-a@example.com", "Password123!")

    response = client.get("/api/templates/custom/shared-id/versions", headers=csrf_headers(client))
    assert response.status_code == 200, response.text
    names = [v["name"] for v in response.json()]
    assert "A original" in names
    assert "B original" not in names

    response = client.post(
        "/api/templates/custom/shared-id/versions/1/restore",
        headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "A original"

    # Deleting A's template must not delete B's versions.
    response = client.delete("/api/templates/custom/shared-id", headers=csrf_headers(client))
    assert response.status_code == 200, response.text

    b_user_id = _user_id(db_session, "version-iso-b@example.com")
    b_versions = db_session.scalars(
        select(CustomTemplateVersion)
        .where(
            CustomTemplateVersion.user_id == b_user_id,
            CustomTemplateVersion.template_id == "shared-id",
        )
        .order_by(CustomTemplateVersion.version_number.asc())
    ).all()
    assert [(v.version_number, v.name) for v in b_versions] == [(1, "B original"), (2, "B modified")]

    _logout(client)
    _login(client, "version-iso-b@example.com", "Password123!")
    response = client.get("/api/templates/custom/shared-id/versions", headers=csrf_headers(client))
    assert response.status_code == 200, response.text
    assert len(response.json()) == 2


def test_version_retention_is_scoped_to_owner(client: TestClient, db_session):
    """Retention for one user must never delete another tenant's snapshots."""
    register_and_login(client, "retention-iso-a@example.com", "Password123!", "Retention Iso A")
    _create_custom(client, "shared-retention", "A template")
    _logout(client)

    register_and_login(client, "retention-iso-b@example.com", "Password123!", "Retention Iso B")
    _create_custom(client, "shared-retention", "B template")

    a_user_id = _user_id(db_session, "retention-iso-a@example.com")
    b_user_id = _user_id(db_session, "retention-iso-b@example.com")
    template_a = db_session.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == a_user_id,
            CustomTemplate.template_id == "shared-retention",
        )
    )
    template_b = db_session.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == b_user_id,
            CustomTemplate.template_id == "shared-retention",
        )
    )
    assert template_a is not None and template_b is not None
    assert template_a.id != template_b.id

    db_session.add_all(
        [
            CustomTemplateVersion(
                user_id=a_user_id,
                template_id="shared-retention",
                version_number=number,
                name=f"A v{number}",
                definition_json="{}",
            )
            for number in range(1, 52)
        ]
        + [
            CustomTemplateVersion(
                user_id=b_user_id,
                template_id="shared-retention",
                version_number=1,
                name="B v1",
                definition_json="{}",
            )
        ]
    )
    db_session.commit()

    _enforce_version_retention(db_session, "shared-retention", a_user_id)
    db_session.commit()

    a_versions = db_session.scalars(
        select(CustomTemplateVersion).where(
            CustomTemplateVersion.user_id == a_user_id,
            CustomTemplateVersion.template_id == "shared-retention",
        )
    ).all()
    b_versions = db_session.scalars(
        select(CustomTemplateVersion).where(
            CustomTemplateVersion.user_id == b_user_id,
            CustomTemplateVersion.template_id == "shared-retention",
        )
    ).all()
    assert sorted(v.version_number for v in a_versions) == list(range(2, 52))
    assert [(v.version_number, v.name) for v in b_versions] == [(1, "B v1")]


def test_orm_template_version_constraints_are_tenant_safe():
    table = CustomTemplateVersion.__table__
    unique = next(
        constraint
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint) and constraint.name == "uq_template_version"
    )
    assert [column.name for column in unique.columns] == ["user_id", "template_id", "version_number"]
    assert {fk.name for fk in table.foreign_key_constraints} >= {
        "fk_custom_template_versions_user_id",
        "fk_template_versions_user_template",
    }
    assert {index.name for index in table.indexes} >= {
        "ix_custom_template_versions_user_id",
        "ix_custom_template_versions_template_id",
    }


# ── Alembic migration/schema correctness ────────────────────────────────────


@pytest.fixture()
def migration_config(tmp_path, monkeypatch):
    db_path = tmp_path / "migration.db"
    url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr(settings, "database_url", url)

    config = Config()
    config.set_main_option("script_location", str(_ALEMBIC_DIR))
    config.set_main_option("prepend_sys_path", str(_BACKEND_DIR))
    config.set_main_option("path_separator", "os")
    config.set_main_option("sqlalchemy.url", url)
    return config, url


def _insert_legacy_user_and_template(engine, email: str, template_id: str) -> int:
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO users (email, password_hash, display_name, is_active, created_at)
                VALUES (:email, 'hash', 'Legacy', 1, '2026-12-20 00:00:00')
                """
            ),
            {"email": email},
        )
        user_id = connection.execute(
            text("SELECT id FROM users WHERE email = :email"), {"email": email}
        ).scalar_one()
        connection.execute(
            text(
                """
                INSERT INTO custom_templates
                    (user_id, template_id, name, definition_json, created_at, updated_at)
                VALUES
                    (:user_id, :template_id, 'Legacy template', '{}',
                     '2026-12-20 00:00:00', '2026-12-20 00:00:00')
                """
            ),
            {"user_id": user_id, "template_id": template_id},
        )
        return int(user_id)


def test_alembic_upgrade_produces_tenant_safe_schema(migration_config):
    config, url = migration_config
    command.upgrade(config, "head")

    engine = create_engine(url, future=True)
    try:
        inspector = inspect(engine)

        columns = {column["name"]: column for column in inspector.get_columns("custom_template_versions")}
        assert columns["user_id"]["nullable"] is False

        uniques = inspector.get_unique_constraints("custom_template_versions")
        assert any(
            set(entry["column_names"]) == {"user_id", "template_id", "version_number"}
            for entry in uniques
        )
        assert not any(
            set(entry["column_names"]) == {"template_id", "version_number"}
            for entry in uniques
        )

        foreign_keys = inspector.get_foreign_keys("custom_template_versions")
        assert any(
            fk["constrained_columns"] == ["user_id", "template_id"]
            and fk["referred_table"] == "custom_templates"
            and (fk.get("options") or {}).get("ondelete") == "CASCADE"
            for fk in foreign_keys
        )
        assert any(
            fk["constrained_columns"] == ["user_id"]
            and fk["referred_table"] == "users"
            and (fk.get("options") or {}).get("ondelete") == "CASCADE"
            for fk in foreign_keys
        )

        indexes = inspector.get_indexes("custom_template_versions")
        assert any(index["name"] == "ix_custom_template_versions_user_id" for index in indexes)
        assert any(index["name"] == "ix_custom_template_versions_template_id" for index in indexes)

        notification_columns = {column["name"]: column for column in inspector.get_columns("notifications")}
        is_read_default = notification_columns["is_read"].get("default")
        assert is_read_default is not None
        assert str(is_read_default).strip().lower() in {"0", "false", "'0'", "'false'"}
    finally:
        engine.dispose()


def test_alembic_downgrade_restores_pre_0005_schema(migration_config):
    config, url = migration_config
    command.upgrade(config, "head")
    command.downgrade(config, "0004_notifications")

    engine = create_engine(url, future=True)
    try:
        inspector = inspect(engine)
        columns = {column["name"]: column for column in inspector.get_columns("custom_template_versions")}
        assert columns["user_id"]["nullable"] is True

        uniques = inspector.get_unique_constraints("custom_template_versions")
        assert any(set(entry["column_names"]) == {"template_id", "version_number"} for entry in uniques)
        assert not any(
            set(entry["column_names"]) == {"user_id", "template_id", "version_number"}
            for entry in uniques
        )
        # 0003 owns the user_id index (it created it); 0005 never creates or
        # removes it.  A 0005-only downgrade therefore leaves the index in
        # place, matching the pre-0005 schema (which includes 0003's index).
        assert any(
            index["name"] == "ix_custom_template_versions_user_id"
            for index in inspector.get_indexes("custom_template_versions")
        )
        assert not any(
            fk["name"] == "fk_custom_template_versions_user_id"
            for fk in inspector.get_foreign_keys("custom_template_versions")
        )
    finally:
        engine.dispose()


def test_alembic_backfills_legacy_rows_without_data_loss(migration_config):
    config, url = migration_config
    command.upgrade(config, "0004_notifications")

    engine = create_engine(url, future=True)
    try:
        user_id = _insert_legacy_user_and_template(engine, "legacy-backfill@example.com", "legacy-tpl")
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO custom_template_versions
                        (template_id, version_number, name, definition_json, created_at, user_id)
                    VALUES
                        ('legacy-tpl', 1, 'Legacy version', '{}', '2026-12-20 00:00:00', NULL)
                    """
                )
            )

        command.upgrade(config, "head")

        with engine.connect() as connection:
            row = connection.execute(
                text(
                    """
                    SELECT user_id, name, definition_json
                    FROM custom_template_versions
                    WHERE template_id = 'legacy-tpl'
                    """
                )
            ).one()
        assert row.user_id == user_id
        assert row.name == "Legacy version"
        assert row.definition_json == "{}"
    finally:
        engine.dispose()


def test_alembic_refuses_ambiguous_legacy_owner(migration_config):
    config, url = migration_config
    command.upgrade(config, "0004_notifications")

    engine = create_engine(url, future=True)
    try:
        _insert_legacy_user_and_template(engine, "legacy-owner-a@example.com", "ambiguous-tpl")
        _insert_legacy_user_and_template(engine, "legacy-owner-b@example.com", "ambiguous-tpl")
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    INSERT INTO custom_template_versions
                        (template_id, version_number, name, definition_json, created_at, user_id)
                    VALUES
                        ('ambiguous-tpl', 1, 'Ambiguous', '{}', '2026-12-20 00:00:00', NULL)
                    """
                )
            )

        with pytest.raises(RuntimeError, match="more than one user"):
            command.upgrade(config, "head")
    finally:
        engine.dispose()
