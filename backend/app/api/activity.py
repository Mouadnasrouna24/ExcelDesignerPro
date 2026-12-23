from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.entities import ActivityLog
from app.models.user import User

router = APIRouter()


@router.get("")
def list_activity(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = db.scalars(
        select(ActivityLog)
        .where(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.ts.desc(), ActivityLog.id.desc())
        .limit(limit)
    ).all()
    return [
        {"id": r.id, "ts": r.ts.isoformat(), "user": r.user_label, "action": r.action, "details": r.details}
        for r in rows
    ]
