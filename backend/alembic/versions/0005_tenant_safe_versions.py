"""Make custom template versions tenant-safe.

Revision ID: 0005_tenant_safe_versions
Revises: 0004_notifications
Create Date: 2026-12-20

Existing rows are backfilled from the owning ``custom_templates`` row.  No
table is dropped without preserving rows: PostgreSQL uses native ALTER DDL and
SQLite uses Alembic batch mode, which copies rows while rebuilding the table.
"""

from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

revision: str = "0005_tenant_safe_versions"
down_revision: Union[str, Sequence[str], None] = "0004_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


VERSION_TABLE = "custom_template_versions"
TEMPLATE_TABLE = "custom_templates"
USER_TABLE = "users"
NOTIFICATION_TABLE = "notifications"

UNIQUE_NAME = "uq_template_version"
USER_FK_NAME = "fk_custom_template_versions_user_id"
TEMPLATE_FK_NAME = "fk_template_versions_user_template"
USER_INDEX_NAME = "ix_custom_template_versions_user_id"

TENANT_UNIQUE_COLUMNS = ["user_id", "template_id", "version_number"]
LEGACY_UNIQUE_COLUMNS = ["template_id", "version_number"]


def _inspector():
    return sa.inspect(op.get_bind())


def _unique_constraints() -> list[dict]:
    return list(_inspector().get_unique_constraints(VERSION_TABLE))


def _foreign_keys() -> list[dict]:
    return list(_inspector().get_foreign_keys(VERSION_TABLE))


def _indexes() -> list[dict]:
    return list(_inspector().get_indexes(VERSION_TABLE))


def _has_fk(name: str) -> bool:
    return any(fk.get("name") == name for fk in _foreign_keys())


def _has_index(name: str) -> bool:
    return any(ix.get("name") == name for ix in _indexes())


def _unique_columns(entry: dict) -> list[str]:
    return list(entry.get("column_names") or [])


def _find_unique(columns: list[str]) -> dict | None:
    return next((entry for entry in _unique_constraints() if _unique_columns(entry) == columns), None)


def _count(sql: str) -> int:
    return int(op.get_bind().execute(sa.text(sql)).scalar_one())


def _check_no_duplicates(columns: list[str], label: str) -> None:
    column_sql = ", ".join(columns)
    count = _count(
        f"""
        SELECT COUNT(*) FROM (
            SELECT {column_sql}
            FROM {VERSION_TABLE}
            GROUP BY {column_sql}
            HAVING COUNT(*) > 1
        ) AS duplicate_rows
        """
    )
    if count:
        raise RuntimeError(
            f"Cannot migrate custom_template_versions: {count} duplicate {label} version group(s) found."
        )


def _validate_rows_for_backfill() -> None:
    """Fail loudly instead of guessing or deleting when ownership is unclear."""
    columns = {column["name"] for column in _inspector().get_columns(VERSION_TABLE)}
    if "user_id" not in columns:
        raise RuntimeError("custom_template_versions.user_id is missing; cannot apply migration 0005.")

    missing_owner = _count(
        f"""
        SELECT COUNT(*)
        FROM {VERSION_TABLE} v
        LEFT JOIN {TEMPLATE_TABLE} t ON t.template_id = v.template_id
        WHERE v.user_id IS NULL AND t.id IS NULL
        """
    )
    if missing_owner:
        raise RuntimeError(
            f"Cannot backfill {missing_owner} version row(s): no owning custom_templates row exists."
        )

    ambiguous_owner = _count(
        f"""
        SELECT COUNT(*) FROM (
            SELECT v.id
            FROM {VERSION_TABLE} v
            JOIN {TEMPLATE_TABLE} t ON t.template_id = v.template_id
            WHERE v.user_id IS NULL
            GROUP BY v.id
            HAVING COUNT(DISTINCT t.user_id) > 1
        ) AS ambiguous_rows
        """
    )
    if ambiguous_owner:
        raise RuntimeError(
            f"Cannot backfill {ambiguous_owner} version row(s): template_id maps to more than one user."
        )

    wrong_owner = _count(
        f"""
        SELECT COUNT(*)
        FROM {VERSION_TABLE} v
        LEFT JOIN {TEMPLATE_TABLE} t
            ON t.template_id = v.template_id AND t.user_id = v.user_id
        WHERE v.user_id IS NOT NULL AND t.id IS NULL
        """
    )
    if wrong_owner:
        raise RuntimeError(
            f"Cannot migrate {wrong_owner} version row(s): existing user_id does not match the owning template."
        )


def _backfill_user_ids() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(
            sa.text(
                f"""
                UPDATE {VERSION_TABLE} AS v
                SET user_id = t.user_id
                FROM {TEMPLATE_TABLE} AS t
                WHERE v.user_id IS NULL AND v.template_id = t.template_id
                """
            )
        )
    else:
        bind.execute(
            sa.text(
                f"""
                UPDATE {VERSION_TABLE}
                SET user_id = (
                    SELECT t.user_id
                    FROM {TEMPLATE_TABLE} AS t
                    WHERE t.template_id = {VERSION_TABLE}.template_id
                )
                WHERE user_id IS NULL
                """
            )
        )


def upgrade() -> None:
    if context.is_offline_mode():
        # Offline SQL has no connection to inspect; emit the fresh-chain DDL.
        _backfill_user_ids()
        op.alter_column(VERSION_TABLE, "user_id", existing_type=sa.Integer(), nullable=False)
        op.drop_constraint(UNIQUE_NAME, VERSION_TABLE, type_="unique")
        op.create_unique_constraint(UNIQUE_NAME, VERSION_TABLE, TENANT_UNIQUE_COLUMNS)
        # 0003 already created the composite template FK and user_id index.
        op.create_foreign_key(
            USER_FK_NAME,
            VERSION_TABLE,
            USER_TABLE,
            ["user_id"],
            ["id"],
            ondelete="CASCADE",
        )
        op.alter_column(
            NOTIFICATION_TABLE,
            "is_read",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )
        return

    _validate_rows_for_backfill()
    _backfill_user_ids()
    _check_no_duplicates(TENANT_UNIQUE_COLUMNS, "tenant")

    tenant_unique = _find_unique(TENANT_UNIQUE_COLUMNS)
    legacy_unique = _find_unique(LEGACY_UNIQUE_COLUMNS)
    has_user_fk = _has_fk(USER_FK_NAME)
    has_template_fk = _has_fk(TEMPLATE_FK_NAME)
    has_user_index = _has_index(USER_INDEX_NAME)

    with op.batch_alter_table(VERSION_TABLE, recreate="auto") as batch_op:
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=False)

        if legacy_unique and not tenant_unique and legacy_unique.get("name"):
            batch_op.drop_constraint(legacy_unique["name"], type_="unique")
        if not tenant_unique:
            batch_op.create_unique_constraint(UNIQUE_NAME, TENANT_UNIQUE_COLUMNS)

        if not has_template_fk:
            batch_op.create_foreign_key(
                TEMPLATE_FK_NAME,
                TEMPLATE_TABLE,
                ["user_id", "template_id"],
                ["user_id", "template_id"],
                ondelete="CASCADE",
            )
        if not has_user_fk:
            batch_op.create_foreign_key(
                USER_FK_NAME,
                USER_TABLE,
                ["user_id"],
                ["id"],
                ondelete="CASCADE",
            )
        if not has_user_index:
            batch_op.create_index(USER_INDEX_NAME, ["user_id"], unique=False)

    # sa.text("0") in 0004 is not portable; normalize the default to a real
    # boolean expression.  Batch uses native ALTER DDL on PostgreSQL.
    with op.batch_alter_table(NOTIFICATION_TABLE, recreate="auto") as batch_op:
        batch_op.alter_column(
            "is_read",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )


def downgrade() -> None:
    if context.is_offline_mode():
        op.alter_column(
            NOTIFICATION_TABLE,
            "is_read",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.text("0"),
        )
        op.drop_constraint(UNIQUE_NAME, VERSION_TABLE, type_="unique")
        op.drop_constraint(USER_FK_NAME, VERSION_TABLE, type_="foreignkey")
        op.drop_index(USER_INDEX_NAME, table_name=VERSION_TABLE)
        op.create_unique_constraint(UNIQUE_NAME, VERSION_TABLE, LEGACY_UNIQUE_COLUMNS)
        op.alter_column(VERSION_TABLE, "user_id", existing_type=sa.Integer(), nullable=True)
        return

    _check_no_duplicates(LEGACY_UNIQUE_COLUMNS, "legacy")

    tenant_unique = _find_unique(TENANT_UNIQUE_COLUMNS)
    legacy_unique = _find_unique(LEGACY_UNIQUE_COLUMNS)
    has_user_fk = _has_fk(USER_FK_NAME)

    with op.batch_alter_table(NOTIFICATION_TABLE, recreate="auto") as batch_op:
        batch_op.alter_column(
            "is_read",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.text("0"),
        )

    with op.batch_alter_table(VERSION_TABLE, recreate="auto") as batch_op:
        if tenant_unique and tenant_unique.get("name"):
            batch_op.drop_constraint(tenant_unique["name"], type_="unique")
        if has_user_fk:
            batch_op.drop_constraint(USER_FK_NAME, type_="foreignkey")
        # The user_id index was created by 0003 and is dropped by 0003's own
        # downgrade; 0005 never creates it, so it must not drop it here.
        if not legacy_unique:
            batch_op.create_unique_constraint(UNIQUE_NAME, LEGACY_UNIQUE_COLUMNS)
        batch_op.alter_column("user_id", existing_type=sa.Integer(), nullable=True)
