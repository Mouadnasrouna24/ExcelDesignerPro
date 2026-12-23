from datetime import datetime
import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.engine.data_store import ENTITY_META
from app.models.entities import ActivityLog, Record, RecordCounter
from app.models.user import User
from app.schemas.records import RecordCreate, RecordOut, RecordUpdate
from app.api.notifications import create_notification

router = APIRouter()

ALLOWED_ENTITY_TYPES = set(ENTITY_META.keys())
ALLOWED_STATUTS = {"Actif", "Inactif", "En attente"}


def _normalize_entity(entity_type: str) -> str:
    et = (entity_type or "").strip().lower()
    if et not in ALLOWED_ENTITY_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid entity type")
    return et


def _validate_payload(payload: RecordCreate) -> dict:
    nom = payload.nom.strip()
    if not nom:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nom is required")
    date = payload.date.strip()
    try:
        parsed = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Date must be YYYY-MM-DD")
    statut = payload.statut.strip() or "Actif"
    if statut not in ALLOWED_STATUTS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid statut")

    raw_montant = 0.0 if payload.montant is None else payload.montant
    try:
        montant = float(raw_montant)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Montant must be a valid non-negative number")
    if not math.isfinite(montant) or montant < 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Montant must be a valid non-negative number")

    return {
        "nom": nom,
        "categorie": (payload.categorie or "Autre").strip() or "Autre",
        "description": (payload.description or "").strip(),
        "date": parsed.strftime("%Y-%m-%d"),
        "montant": round(montant, 2),
        "statut": statut,
    }


def _max_existing_business_number(db: Session, user_id: int, entity_type: str, prefix: str) -> int:
    rows = db.scalars(
        select(Record.business_id).where(
            Record.user_id == user_id,
            Record.entity_type == entity_type,
        )
    ).all()
    max_n = 0
    pfx = f"{prefix}-"
    for bid in rows:
        value = str(bid or "")
        if not value.startswith(pfx):
            continue
        tail = value[len(pfx):]
        if tail.isdigit():
            max_n = max(max_n, int(tail))
    return max_n


def _next_business_id(db: Session, user_id: int, entity_type: str) -> str:
    bind = db.get_bind()
    dialect = bind.dialect.name if bind is not None else ""
    stmt = select(RecordCounter).where(
        RecordCounter.user_id == user_id,
        RecordCounter.entity_type == entity_type,
    )
    # Row lock for concurrent counter safety on PostgreSQL; not supported by SQLite.
    if dialect not in {"sqlite"}:
        stmt = stmt.with_for_update()
    counter = db.scalar(stmt)
    prefix = ENTITY_META.get(entity_type, {}).get("prefix", "REC")
    if not counter:
        # Initialize from existing rows to avoid collisions after legacy/manual data.
        baseline = _max_existing_business_number(db, user_id, entity_type, prefix) + 1
        counter = RecordCounter(user_id=user_id, entity_type=entity_type, next_number=baseline)
        db.add(counter)
        db.flush()
    else:
        # Defensive: if counter drifted behind existing data, advance it.
        existing_max = _max_existing_business_number(db, user_id, entity_type, prefix)
        if int(counter.next_number or 1) <= existing_max:
            counter.next_number = existing_max + 1

    n = int(counter.next_number or 1)
    counter.next_number = n + 1
    return f"{prefix}-{n:03d}"


@router.get("/{entity_type}", response_model=list[RecordOut])
def list_records(
    entity_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RecordOut]:
    et = _normalize_entity(entity_type)
    rows = db.scalars(
        select(Record)
        .where(Record.user_id == current_user.id, Record.entity_type == et)
        .order_by(Record.id.desc())
    ).all()
    return [RecordOut.model_validate(r) for r in rows]


@router.post("/{entity_type}", response_model=RecordOut, status_code=status.HTTP_201_CREATED)
def create_record(
    entity_type: str,
    payload: RecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RecordOut:
    et = _normalize_entity(entity_type)
    data = _validate_payload(payload)

    last_error: IntegrityError | None = None
    for _attempt in range(3):
        try:
            # SAVEPOINT keeps the outer session usable (important for test fixture transactions).
            with db.begin_nested():
                business_id = _next_business_id(db, current_user.id, et)
                rec = Record(user_id=current_user.id, entity_type=et, business_id=business_id, **data)
                db.add(rec)
                db.add(
                    ActivityLog(
                        user_id=current_user.id,
                        user_label=current_user.display_name,
                        action="Création",
                        details=f"{ENTITY_META[et]['singular']} — {rec.nom} (ID {business_id})",
                    )
                )
                db.flush()  # detect ID/counter collisions here (retryable)
                # Notification is best-effort and must not poison the record transaction.
                create_notification(
                    db,
                    current_user.id,
                    f"{ENTITY_META[et]['singular']} créé",
                    f"{rec.nom} (ID {business_id})",
                    type="success",
                    related_entity_type=et,
                    related_entity_id=business_id,
                )
            db.commit()
            persisted = db.scalar(
                select(Record).where(
                    Record.user_id == current_user.id,
                    Record.entity_type == et,
                    Record.business_id == business_id,
                )
            )
            return RecordOut.model_validate(persisted)
        except IntegrityError as e:
            # Savepoint was already rolled back by begin_nested(); session stays usable.
            last_error = e
            continue

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Could not generate a unique record ID. Please retry.",
    ) from last_error


@router.get("/{entity_type}/{record_id}", response_model=RecordOut)
def get_record(
    entity_type: str,
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RecordOut:
    et = _normalize_entity(entity_type)
    rec = db.scalar(
        select(Record).where(
            Record.id == record_id,
            Record.user_id == current_user.id,
            Record.entity_type == et,
        )
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
    return RecordOut.model_validate(rec)


@router.put("/{entity_type}/{record_id}", response_model=RecordOut)
def update_record(
    entity_type: str,
    record_id: int,
    payload: RecordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RecordOut:
    et = _normalize_entity(entity_type)
    rec = db.scalar(
        select(Record).where(
            Record.id == record_id,
            Record.user_id == current_user.id,
            Record.entity_type == et,
        )
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
    data = _validate_payload(payload)
    for k, v in data.items():
        setattr(rec, k, v)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            user_label=current_user.display_name,
            action="Modification",
            details=f"{ENTITY_META[et]['singular']} « {rec.nom} » (ID {rec.business_id})",
        )
    )
    create_notification(
        db,
        current_user.id,
        f"{ENTITY_META[et]['singular']} modifié",
        f"{rec.nom} (ID {rec.business_id})",
        type="success",
        related_entity_type=et,
        related_entity_id=rec.business_id,
    )
    db.commit()
    db.refresh(rec)
    return RecordOut.model_validate(rec)


@router.delete("/{entity_type}/{record_id}")
def delete_record(
    entity_type: str,
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    et = _normalize_entity(entity_type)
    rec = db.scalar(
        select(Record).where(
            Record.id == record_id,
            Record.user_id == current_user.id,
            Record.entity_type == et,
        )
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
    name = rec.nom
    bid = rec.business_id
    db.delete(rec)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            user_label=current_user.display_name,
            action="Suppression",
            details=f"{ENTITY_META[et]['singular']} « {name} » (ID {bid})",
        )
    )
    create_notification(
        db,
        current_user.id,
        f"{ENTITY_META[et]['singular']} supprimé",
        f"{name} (ID {bid})",
        type="warning",
        related_entity_type=et,
        related_entity_id=bid,
    )
    db.commit()
    return {"message": "Deleted"}
