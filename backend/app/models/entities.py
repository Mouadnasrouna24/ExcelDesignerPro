from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Record(Base):
    """Business record (template/client/produit/stock/facture) owned by a user."""

    __tablename__ = "records"
    __table_args__ = (
        UniqueConstraint("user_id", "entity_type", "business_id", name="uq_records_user_entity_business"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    business_id: Mapped[str] = mapped_column(String(32), nullable=False)  # e.g. CLI-001
    nom: Mapped[str] = mapped_column(String(255), nullable=False)
    categorie: Mapped[str] = mapped_column(String(120), nullable=False, default="Autre")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    montant: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    statut: Mapped[str] = mapped_column(String(32), nullable=False, default="Actif")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user = relationship("User", back_populates="records")


class RecordCounter(Base):
    """Per-user, per-entity sequential counter for business IDs."""

    __tablename__ = "record_counters"
    __table_args__ = (UniqueConstraint("user_id", "entity_type", name="uq_counters_user_entity"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    next_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    user = relationship("User", back_populates="record_counters")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    user_label: Mapped[str] = mapped_column(String(120), nullable=False, default="Admin")
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")

    user = relationship("User", back_populates="activity_logs")


class UserSetting(Base):
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)
    theme: Mapped[str] = mapped_column(String(64), nullable=False, default="professional")
    rows: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    output_name: Mapped[str] = mapped_column(String(255), nullable=False, default="design.xlsx")
    auto_open: Mapped[bool] = mapped_column(default=True, nullable=False)
    remember: Mapped[bool] = mapped_column(default=True, nullable=False)
    last_mode: Mapped[str] = mapped_column(String(64), nullable=False, default="home")
    ai_url: Mapped[str] = mapped_column(String(255), nullable=False, default="http://localhost:11434")
    ai_model: Mapped[str] = mapped_column(String(120), nullable=False, default="llama3.1")

    user = relationship("User", back_populates="settings")


class CustomTemplate(Base):
    __tablename__ = "custom_templates"
    __table_args__ = (UniqueConstraint("user_id", "template_id", name="uq_custom_templates_user_template"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    template_id: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    definition_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    user = relationship("User", back_populates="custom_templates")


class CustomTemplateVersion(Base):
    """Version snapshot of a custom template before each update."""

    __tablename__ = "custom_template_versions"
    __table_args__ = (
        UniqueConstraint("user_id", "template_id", "version_number", name="uq_template_version"),
        ForeignKeyConstraint(
            ["user_id", "template_id"],
            ["custom_templates.user_id", "custom_templates.template_id"],
            name="fk_template_versions_user_template",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE", name="fk_custom_template_versions_user_id"),
        index=True,
        nullable=False,
    )
    template_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    definition_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Notification(Base):
    """Per-user notification for business actions (client/product/stock/invoice CRUD,
    template events, generation/export completion)."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False, default="info")
    related_entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    related_entity_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    is_read: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="notifications")


__all__ = [
    "User",
    "Record",
    "RecordCounter",
    "ActivityLog",
    "UserSetting",
    "CustomTemplate",
    "CustomTemplateVersion",
    "Notification",
]
