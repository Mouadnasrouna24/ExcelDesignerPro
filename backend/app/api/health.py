from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.logging import get_logger, log_best_effort_failure

logger = get_logger("health")
router = APIRouter()


def _payload(state: str) -> dict[str, str]:
    return {"status": state, "app": settings.app_name}


@router.get("/health")
def health() -> dict[str, str]:
    """Backward-compatible liveness alias."""
    return _payload("ok")


@router.get("/health/live")
def liveness() -> dict[str, str]:
    """Process liveness: no database or auth dependency."""
    return _payload("ok")


@router.get("/health/ready")
def readiness(response: Response) -> dict[str, str]:
    """Database readiness: returns 503 when a trivial query cannot run."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:
        log_best_effort_failure(
            logger,
            "readiness_db_check_failed",
            exc,
            operation="readiness",
            reason="query_failed",
        )
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return _payload("unavailable")

    return _payload("ready")
