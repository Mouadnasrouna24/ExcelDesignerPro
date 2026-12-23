"""initial auth and per-user data

Revision ID: 0001_initial
Revises: 
Create Date: 2026-03-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False, server_default="Admin"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("business_id", sa.String(length=32), nullable=False),
        sa.Column("nom", sa.String(length=255), nullable=False),
        sa.Column("categorie", sa.String(length=120), nullable=False, server_default="Autre"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("date", sa.String(length=10), nullable=False),
        sa.Column("montant", sa.Float(), nullable=False, server_default="0"),
        sa.Column("statut", sa.String(length=32), nullable=False, server_default="Actif"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("user_id", "entity_type", "business_id", name="uq_records_user_entity_business"),
    )
    op.create_index("ix_records_user_id", "records", ["user_id"])
    op.create_index("ix_records_entity_type", "records", ["entity_type"])

    op.create_table(
        "record_counters",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("next_number", sa.Integer(), nullable=False, server_default="1"),
        sa.UniqueConstraint("user_id", "entity_type", name="uq_counters_user_entity"),
    )
    op.create_index("ix_record_counters_user_id", "record_counters", ["user_id"])

    op.create_table(
        "activity_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("user_label", sa.String(length=120), nullable=False, server_default="Admin"),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("details", sa.Text(), nullable=False, server_default=""),
    )
    op.create_index("ix_activity_logs_user_id", "activity_logs", ["user_id"])

    op.create_table(
        "user_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("theme", sa.String(length=64), nullable=False, server_default="professional"),
        sa.Column("rows", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("output_name", sa.String(length=255), nullable=False, server_default="design.xlsx"),
        sa.Column("auto_open", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("remember", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_mode", sa.String(length=64), nullable=False, server_default="home"),
        sa.Column("ai_url", sa.String(length=255), nullable=False, server_default="http://localhost:11434"),
        sa.Column("ai_model", sa.String(length=120), nullable=False, server_default="llama3.1"),
        sa.UniqueConstraint("user_id", name="uq_user_settings_user_id"),
    )
    op.create_index("ix_user_settings_user_id", "user_settings", ["user_id"], unique=True)

    op.create_table(
        "custom_templates",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("template_id", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("definition_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("user_id", "template_id", name="uq_custom_templates_user_template"),
    )
    op.create_index("ix_custom_templates_user_id", "custom_templates", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_custom_templates_user_id", table_name="custom_templates")
    op.drop_table("custom_templates")
    op.drop_index("ix_user_settings_user_id", table_name="user_settings")
    op.drop_table("user_settings")
    op.drop_index("ix_activity_logs_user_id", table_name="activity_logs")
    op.drop_table("activity_logs")
    op.drop_index("ix_record_counters_user_id", table_name="record_counters")
    op.drop_table("record_counters")
    op.drop_index("ix_records_entity_type", table_name="records")
    op.drop_index("ix_records_user_id", table_name="records")
    op.drop_table("records")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
