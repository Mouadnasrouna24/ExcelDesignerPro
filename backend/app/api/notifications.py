"""Authenticated Notifications API.

Endpoints:
- GET     /api/notifications                list user's notifications (newest first, capped)
- GET     /api/notifications/unread-count   count of unread notifications
- POST    /api/notifications/{id}/read      mark one notification as read
- POST    /api/notifications/read-all       mark all notifications as read
- DELETE  /api/notifications/{id}           delete one notification

Ownership is derived ONLY from the server-validated session cookie
(``get_current_user``). Frontend-supplied user IDs are never trusted.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.csrf import require_csrf
from app.core.logging import get_logger, log_best_effort_failure
from app.models.entities import Notification
from app.models.user import User

logger = get_logger("notifications")
router = APIRouter()

MAX_NOTIFICATIONS = 50
VALID_TYPES = {"info", "success", "warning", "error"}


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    type: str = "info",
    related_entity_type: str | None = None,
    related_entity_id: str | None = None,
) -> Notification | None:
    """Create a notification for a user.

    Notification creation is isolated in a savepoint so that a failure here
    never breaks the main business operation. Returns None on failure.
    """
    if type not in VALID_TYPES:
        type = "info"
    row = Notification(
        user_id=user_id,
        title=title[:255],
        message=message,
        type=type,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
    )
    db.add(row)
    try:
        with db.begin_nested():
            db.flush()
    except Exception as exc:
        # The nested transaction context manager already rolled back to the
        # savepoint; the main business operation can continue.
        log_best_effort_failure(
            logger,
            "notification_persist_failed",
            exc,
            operation="notification",
            reason="savepoint_rollback",
        )
        return None
    return row


def _get_owned_notification(db: Session, notification_id: int, current_user: User) -> Notification:
    """Fetch a notification owned by the current user, or 404."""
    row = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return row


@router.get("")
def list_notifications(
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """Return the authenticated user's notifications, newest first."""
    lim = max(1, min(limit or MAX_NOTIFICATIONS, MAX_NOTIFICATIONS))
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(lim)
    ).all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "message": r.message,
            "type": r.type,
            "related_entity_type": r.related_entity_type,
            "related_entity_id": r.related_entity_id,
            "is_read": r.is_read,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, int]:
    """Return the number of unread notifications for the current user."""
    count = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == current_user.id,
            Notification.is_read == False,  # noqa: E712
        )
    )
    return {"unread_count": int(count or 0)}


@router.post("/{notification_id}/read")
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> dict:
    """Mark a single notification as read."""
    row = _get_owned_notification(db, notification_id, current_user)
    if not row.is_read:
        row.is_read = True
        db.commit()
    return {"id": row.id, "is_read": True}


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> dict[str, int]:
    """Mark all of the current user's notifications as read."""
    updated = db.execute(
        Notification.__table__.update()
        .where(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
        .values(is_read=True)
    )
    db.commit()
    return {"updated": int(updated.rowcount or 0)}


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> dict[str, str]:
    """Delete a single notification."""
    row = _get_owned_notification(db, notification_id, current_user)
    db.delete(row)
    db.commit()
    return {"message": "Deleted"}
