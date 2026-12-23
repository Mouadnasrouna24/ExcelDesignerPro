"""Alembic migration chain regression tests.

These tests exercise the real Alembic upgrade/downgrade chain against a private
SQLite database (separate from the conftest-managed test DB) to prove that:

- a fresh installation applies every migration cleanly to ``head``;
- the full downgrade to ``base`` rolls back every table without error
  (migration safety / rollback);
- the chain can be re-applied after a rollback (idempotent re-migration);
- tenant-safe constraints, indexes and foreign keys exist on the final schema.

Note: real PostgreSQL execution could not be performed in this environment
because the Docker daemon is unavailable and no local PostgreSQL server is
installed. The migrations are written to be portable (SQLAlchemy batch mode on
SQLite, native ALTER DDL on PostgreSQL), so this suite validates the migration
DDL, ordering, and rollback safety; PostgreSQL-specific execution remains
infrastructure-gated (see Phase 25 report).
"""

import os
import tempfile

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import settings

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALEMBIC_INI = os.path.join(BACKEND_DIR, "alembic.ini")
ALEMBIC_DIR = os.path.join(BACKEND_DIR, "alembic")

EXPECTED_TABLES = {
    "users",
    "records",
    "record_counters",
    "activity_logs",
    "user_settings",
    "custom_templates",
    "custom_template_versions",
    "notifications",
}


def _make_config(database_url: str) -> Config:
    cfg = Config(ALEMBIC_INI)
    cfg.set_main_option("script_location", ALEMBIC_DIR)
    cfg.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return cfg


def _table_names(database_url: str) -> set[str]:
    engine = create_engine(database_url, future=True)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


@pytest.fixture()
def migration_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    url = f"sqlite+pysqlite:///{path}"
    original_url = settings.database_url
    settings.database_url = url
    try:
        yield url
    finally:
        settings.database_url = original_url
        try:
            os.unlink(path)
        except OSError:
            pass


def test_alembic_fresh_upgrade_head(migration_db):
    cfg = _make_config(migration_db)
    command.upgrade(cfg, "head")
    tables = _table_names(migration_db)
    assert EXPECTED_TABLES <= tables, f"missing tables: {sorted(EXPECTED_TABLES - tables)}"
    assert "alembic_version" in tables


def test_alembic_full_downgrade_base_rolls_back(migration_db):
    cfg = _make_config(migration_db)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    tables = _table_names(migration_db)
    assert tables == {"alembic_version"}, f"tables remain after downgrade: {sorted(tables - {'alembic_version'})}"


def test_alembic_reupgrade_after_downgrade(migration_db):
    cfg = _make_config(migration_db)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    tables = _table_names(migration_db)
    assert EXPECTED_TABLES <= tables, f"missing tables after reupgrade: {sorted(EXPECTED_TABLES - tables)}"


def test_alembic_tenant_safe_constraints_and_indexes(migration_db):
    cfg = _make_config(migration_db)
    command.upgrade(cfg, "head")
    engine = create_engine(migration_db, future=True)
    try:
        insp = inspect(engine)
        indexes = {ix["name"] for ix in insp.get_indexes("records")}
        assert "ix_records_user_id" in indexes, indexes
        version_indexes = {ix["name"] for ix in insp.get_indexes("custom_template_versions")}
        assert "ix_custom_template_versions_user_id" in version_indexes, version_indexes
        uniques = insp.get_unique_constraints("custom_template_versions")
        assert any(
            u.get("name") == "uq_template_version"
            and set(u.get("column_names") or []) == {"user_id", "template_id", "version_number"}
            for u in uniques
        ), uniques
        fks = insp.get_foreign_keys("custom_template_versions")
        fk_names = {fk.get("name") for fk in fks}
        assert "fk_custom_template_versions_user_id" in fk_names, fk_names
        assert "fk_template_versions_user_template" in fk_names, fk_names
    finally:
        engine.dispose()
