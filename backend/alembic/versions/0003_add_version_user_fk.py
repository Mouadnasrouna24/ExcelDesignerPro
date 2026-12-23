"""Add user_id and FK to custom_template_versions

Revision ID: 0003_add_version_user_fk
Revises: 0002_custom_template_versions
Create Date: 2026-12-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_add_version_user_fk"
down_revision: Union[str, Sequence[str], None] = "0002_custom_template_versions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Batch mode keeps this migration portable: PostgreSQL uses native ALTER DDL,
    # SQLite uses a row-preserving copy when changing table constraints.
    with op.batch_alter_table("custom_template_versions", recreate="auto") as batch_op:
        batch_op.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_custom_template_versions_user_id", ["user_id"], unique=False)
        batch_op.create_foreign_key(
            "fk_template_versions_user_template",
            "custom_templates",
            ["user_id", "template_id"],
            ["user_id", "template_id"],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    with op.batch_alter_table("custom_template_versions", recreate="auto") as batch_op:
        batch_op.drop_constraint(
            "fk_template_versions_user_template",
            type_="foreignkey",
        )
        batch_op.drop_index("ix_custom_template_versions_user_id")
        batch_op.drop_column("user_id")
