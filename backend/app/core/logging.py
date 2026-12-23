"""Structured, privacy-safe application logging.

Only allowlisted structured fields are emitted. Callers must pass static event
names and exception *types*; exception strings are deliberately never logged
because they can contain passwords, tokens, or private user data.
"""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings

_HANDLER_NAME = "edp_structured_stdout"
_ALLOWED_FIELDS = ("event", "error_type", "operation", "reason", "status_code")


class SafeJsonFormatter(logging.Formatter):
    """Emit a compact JSON record with a fixed, safe field set."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": getattr(record, "event", record.getMessage()),
            "message": record.getMessage(),
        }
        for field in _ALLOWED_FIELDS:
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging() -> None:
    """Configure the ``app`` logger once. Safe to call from each app factory."""
    logger = logging.getLogger("app")
    logger.setLevel(settings.log_level.upper())
    logger.propagate = False

    if any(handler.name == _HANDLER_NAME for handler in logger.handlers):
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.name = _HANDLER_NAME
    handler.setFormatter(SafeJsonFormatter())
    logger.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"app.{name}")


def log_best_effort_failure(
    logger: logging.Logger,
    event: str,
    exc: BaseException,
    *,
    operation: str | None = None,
    reason: str | None = None,
) -> None:
    """Log a handled failure without logging exception text or user data."""
    extra: dict[str, Any] = {"event": event, "error_type": type(exc).__name__}
    if operation:
        extra["operation"] = operation
    if reason:
        extra["reason"] = reason
    logger.warning("%s", event, extra=extra)


configure_logging()
