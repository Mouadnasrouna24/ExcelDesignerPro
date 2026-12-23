"""Per-session, non-durable settings overlays.

The desktop application keeps one in-memory ``settings`` dict and writes it to
``gui_config.json`` only when ``remember`` is true.  With ``remember = false``
changes still affect the current run (generation, theme, last page, ...) but
nothing is written to disk; turning ``remember`` back on persists the whole
in-memory dict.

A browser has no single long-running process, so the web version models that
"current run" with an overlay keyed by the authenticated session (user id +
session cookies).  Nothing here is shared between users or between logins, and
the durable ``UserSetting`` row is only written when ``remember`` is true.
"""

from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Mapping
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.models.entities import ActivityLog, UserSetting
from app.schemas.settings import ALLOWED_MODES, SettingsOut

_SETTING_FIELDS = tuple(SettingsOut.model_fields)
_OVERLAYS: dict[str, tuple[float, dict[str, Any]]] = {}
_LOCK = threading.Lock()
_TTL_SECONDS = max(60, app_settings.access_token_expire_minutes * 60)


def _session_key(request: Request | None, user_id: int) -> str:
    """Hash the session identity; never store raw cookies in memory."""
    auth = request.cookies.get(app_settings.auth_cookie_name, "") if request else ""
    csrf = request.cookies.get(app_settings.csrf_cookie_name, "") if request else ""
    material = f"{user_id}\0{auth}\0{csrf}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _prune(now: float) -> None:
    for key, (updated, _) in list(_OVERLAYS.items()):
        if now - updated > _TTL_SECONDS:
            _OVERLAYS.pop(key, None)


def _get_row(db: Session, user_id: int) -> UserSetting:
    row = db.scalar(select(UserSetting).where(UserSetting.user_id == user_id))
    if not row:
        row = UserSetting(user_id=user_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _overlay_values(request: Request | None, user_id: int) -> dict[str, Any]:
    now = time.monotonic()
    key = _session_key(request, user_id)
    with _LOCK:
        _prune(now)
        entry = _OVERLAYS.get(key)
        if not entry:
            return {}
        # Refresh the idle TTL so an active session keeps its in-run settings.
        _OVERLAYS[key] = (now, dict(entry[1]))
        return dict(entry[1])


def effective_settings(db: Session, request: Request | None, user_id: int) -> dict[str, Any]:
    """Return the settings this request should actually use (durable + overlay)."""
    row = _get_row(db, user_id)
    values = {field: getattr(row, field) for field in _SETTING_FIELDS}
    values.update(_overlay_values(request, user_id))
    # Same safe fallback as the desktop startup check for an unknown last_mode.
    if values.get("last_mode") not in ALLOWED_MODES:
        values["last_mode"] = "home"
    return values


def apply_update(
    db: Session,
    request: Request | None,
    user_id: int,
    user_label: str,
    data: Mapping[str, Any],
) -> dict[str, Any]:
    """Apply a partial update using the desktop ``remember`` semantics."""
    row = _get_row(db, user_id)
    merged = effective_settings(db, request, user_id)
    merged.update(data)
    if merged.get("last_mode") not in ALLOWED_MODES:
        merged["last_mode"] = "home"

    key = _session_key(request, user_id)
    if merged.get("remember", True):
        # remember=true (or just re-enabled): persist the whole in-session
        # state, exactly like the desktop's _save_settings() writing the dict.
        for field in _SETTING_FIELDS:
            setattr(row, field, merged[field])
        if data:
            db.add(
                ActivityLog(
                    user_id=user_id,
                    user_label=user_label,
                    action="Modification des parametres",
                    details=", ".join(f"{k}={v}" for k, v in data.items()),
                )
            )
        db.commit()
        db.refresh(row)
        with _LOCK:
            _OVERLAYS.pop(key, None)
    else:
        # remember=false: in-session only, never written to durable storage.
        now = time.monotonic()
        with _LOCK:
            _prune(now)
            overlay = dict(_OVERLAYS.get(key, (now, {}))[1])
            overlay.update(data)
            _OVERLAYS[key] = (now, overlay)

    return merged
