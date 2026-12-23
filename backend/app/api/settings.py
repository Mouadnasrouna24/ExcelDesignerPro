from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.entities import ActivityLog, CustomTemplate, Record, RecordCounter
from app.models.user import User
from app.schemas.settings import SettingsOut, SettingsUpdate
from app.services.session_settings import apply_update, effective_settings

router = APIRouter()


@router.get("", response_model=SettingsOut)
def get_settings(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SettingsOut:
    """Return the authenticated user's effective settings (durable + in-session).

    Never trusts a client-supplied user_id; the identity comes only from the
    validated session cookie.
    """
    return SettingsOut.model_validate(
        effective_settings(db, request, current_user.id)
    )


@router.put("", response_model=SettingsOut)
def update_settings(
    payload: SettingsUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SettingsOut:
    """Partially update the authenticated user's settings.

    Persistence is gated on ``remember`` to match the original desktop
    behaviour: with ``remember = false`` the changes apply to the current
    browser session (including generation requests) but are never written to
    durable storage. Re-enabling ``remember`` persists the whole session state.
    """
    data = payload.model_dump(exclude_unset=True)
    return SettingsOut.model_validate(
        apply_update(db, request, current_user.id, current_user.display_name, data)
    )


@router.post("/reset-data", status_code=status.HTTP_200_OK)
def reset_user_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    """Reset the authenticated user's business data only.

    Settings are preserved. Other users' data is never touched.
    Protected by CSRF (router-level dependency) and scoped to current_user.id.
    """
    records = db.scalars(select(Record).where(Record.user_id == current_user.id)).all()
    deleted_count = len(records)
    for record in records:
        db.delete(record)

    for counter in db.scalars(select(RecordCounter).where(RecordCounter.user_id == current_user.id)).all():
        counter.next_number = 1

    for template in db.scalars(select(CustomTemplate).where(CustomTemplate.user_id == current_user.id)).all():
        db.delete(template)

    db.add(
        ActivityLog(
            user_id=current_user.id,
            user_label=current_user.display_name,
            action="Reinitialisation des donnees",
            details=f"{deleted_count} enregistrement(s) supprimé(s)",
        )
    )
    db.commit()

    return {"message": "Toutes les données ont été réinitialisées.", "deleted": deleted_count}
