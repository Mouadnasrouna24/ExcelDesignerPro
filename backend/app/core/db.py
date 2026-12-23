"""Database integration structure (PostgreSQL-ready).

Phase 1: connection/session primitives only. No fake auth, no data access shortcuts.
Phase 2+: models will enforce strict per-user isolation by scoping every query to user_id.
"""

from collections.abc import Generator

from sqlalchemy import event
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Base class for ORM models. All business tables must include user_id ownership."""


# Engine is created from config; no connection is made until first use.
engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


# Enable SQLite foreign-key enforcement on every new connection.
# PostgreSQL enforces FKs natively and does not need this PRAGMA.
@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    if "sqlite" in str(engine.url).lower():
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a DB session.

    Used by authenticated, per-user-scoped endpoints in later phases.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
