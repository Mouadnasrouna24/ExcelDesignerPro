import json
from collections.abc import Callable
from io import BytesIO

from fastapi import APIRouter, Body, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.notifications import create_notification
from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.limits import enforce_export_count, enforce_selected_ids
from app.core.logging import get_logger, log_best_effort_failure
from app.core.temp_files import stream_temp_file, temp_files, unlink_temp_file
from app.engine.data_store import ENTITY_META, ENTITY_TYPES
from app.engine.exceldesigner import build_workbook
from app.engine.export_utils import (
    export_all_pdf,
    export_all_to_excel,
    export_records_excel,
    export_records_pdf,
)
from app.engine.template_library import get_builtin, template_to_spec
from app.models.entities import ActivityLog, Record
from app.models.user import User

logger = get_logger("exports")
router = APIRouter()


def _safe_rollback(db: Session, operation: str) -> None:
    try:
        db.rollback()
    except Exception as exc:
        log_best_effort_failure(
            logger,
            "db_rollback_failed",
            exc,
            operation=operation,
            reason="rollback_failed",
        )


def _record_activity(db: Session, user: User, action: str, details: str) -> None:
    """Best-effort activity logging; never breaks a successful export."""
    try:
        db.add(
            ActivityLog(
                user_id=user.id,
                user_label=user.display_name,
                action=action,
                details=details,
            )
        )
        db.commit()
    except Exception as exc:
        log_best_effort_failure(
            logger,
            "activity_log_failed",
            exc,
            operation="activity_log",
            reason="persist_failed",
        )
        _safe_rollback(db, "activity_log")


def _safe_notify(db: Session, user_id: int, title: str, message: str, *, type: str = "success") -> None:
    """Optional notifications must never break successful exports."""
    try:
        create_notification(db, user_id, title, message, type=type)
        db.commit()
    except Exception as exc:
        log_best_effort_failure(
            logger,
            "notification_failed",
            exc,
            operation="notification",
            reason="persist_failed",
        )
        _safe_rollback(db, "notification")


def _user_records_by_type(db: Session, user_id: int) -> dict[str, list[dict]]:
    """Load only the authenticated user's records, grouped by entity type."""
    max_rows = settings.max_export_records + 1
    rows = db.scalars(
        select(Record)
        .where(Record.user_id == user_id)
        .order_by(Record.id.asc())
        .limit(max_rows)
    ).all()
    enforce_export_count(len(rows))

    by_type: dict[str, list[dict]] = {entity: [] for entity in ENTITY_TYPES}
    for r in rows:
        if r.entity_type not in by_type:
            continue
        by_type[r.entity_type].append(_record_to_dict(r))
    return by_type


def _entity_label(entity_type: str) -> str:
    return (ENTITY_META.get(entity_type) or {}).get("label", entity_type)


def _validate_entity_type(entity_type: str) -> str:
    et = (entity_type or "").strip().lower()
    if et not in ENTITY_META:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Type d'entit? invalide")
    return et


def _record_to_dict(r: Record) -> dict:
    return {
        "id": r.business_id,
        "type": r.entity_type,
        "nom": r.nom,
        "categorie": r.categorie,
        "description": r.description,
        "date": r.date,
        "montant": r.montant,
        "statut": r.statut,
    }


def _load_user_entity_records(
    db: Session,
    user_id: int,
    entity_type: str,
    ids: list[str] | None = None,
) -> list[dict]:
    enforce_selected_ids(ids)
    query = select(Record).where(Record.user_id == user_id, Record.entity_type == entity_type)
    max_rows = settings.max_export_records + 1

    if ids is None:
        rows = db.scalars(query.order_by(Record.id.asc()).limit(max_rows)).all()
        enforce_export_count(len(rows))
        return [_record_to_dict(r) for r in rows]

    # Empty selection is an explicit user action: handle safely/clearly.
    if len(ids) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Aucune donn?e s?lectionn?e.")

    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in ids:
        value = str(raw or "").strip()
        if not value or value in seen:
            continue
        seen.add(value)
        cleaned.append(value)
    if not cleaned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Aucune donn?e s?lectionn?e.")

    rows = db.scalars(query.where(Record.business_id.in_(cleaned)).limit(max_rows)).all()
    enforce_export_count(len(rows))

    by_id = {r.business_id: r for r in rows}
    missing = [rid for rid in cleaned if rid not in by_id]
    if missing:
        # Do not expose existence of foreign records; reject invalid/unauthorized IDs.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enregistrement s?lectionn? introuvable.")

    # Preserve requested (filtered-visible) order.
    return [_record_to_dict(by_id[rid]) for rid in cleaned]


def _write_temp_export(suffix: str, writer: Callable[[str], None], *, event: str) -> str:
    path = temp_files.create(suffix)
    try:
        writer(path)
    except Exception as exc:
        unlink_temp_file(path)
        log_best_effort_failure(
            logger,
            event,
            exc,
            operation="export",
            reason="generation_failed",
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Export échoué.",
        ) from None
    return path


def _export_records_xlsx_response(
    entity_type: str,
    db: Session,
    current_user: User,
    ids: list[str] | None = None,
) -> StreamingResponse:
    et = _validate_entity_type(entity_type)
    records = _load_user_entity_records(db, current_user.id, et, ids=ids)

    path = _write_temp_export(
        ".xlsx",
        lambda target: export_records_excel(records, target, entity=et, app_title="ExcelDesignerPro"),
        event="export_records_xlsx_failed",
    )
    filename = f"{ENTITY_META[et]['label'].lower()}_export.xlsx"

    _record_activity(db, current_user, "Export Excel", f"{_entity_label(et)} ({len(records)})")
    _safe_notify(
        db,
        current_user.id,
        f"Export Excel - {_entity_label(et)}",
        f"{len(records)} enregistrement(s) exporté(s)",
    )

    return stream_temp_file(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename,
    )


@router.get("/records/{entity_type}.xlsx")
def export_records_xlsx(
    entity_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    # Backward compatible: no IDs => all records.
    return _export_records_xlsx_response(entity_type, db, current_user, ids=None)


@router.post("/records/{entity_type}.xlsx")
def export_records_xlsx_selected(
    entity_type: str,
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    ids = payload.get("ids") if isinstance(payload, dict) else None
    if ids is not None and not isinstance(ids, list):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ids must be a list")
    return _export_records_xlsx_response(entity_type, db, current_user, ids=ids)


@router.post("/records/{entity_type}.pdf")
def export_records_pdf_report(
    entity_type: str,
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Per-entity PDF export for the authenticated user's own records."""
    et = _validate_entity_type(entity_type)
    ids = payload.get("ids") if isinstance(payload, dict) else None
    if ids is not None and not isinstance(ids, list):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ids must be a list")
    records = _load_user_entity_records(db, current_user.id, et, ids=ids)

    path = _write_temp_export(
        ".pdf",
        lambda target: export_records_pdf(records, target, entity=et, app_title="ExcelDesignerPro"),
        event="export_records_pdf_failed",
    )
    filename = f"{ENTITY_META[et]['label'].lower()}_export.pdf"

    _record_activity(db, current_user, "Export PDF", f"{_entity_label(et)} ({len(records)})")
    _safe_notify(
        db,
        current_user.id,
        f"Export PDF - {_entity_label(et)}",
        f"{len(records)} enregistrement(s) exporté(s)",
    )

    return stream_temp_file(path, media_type="application/pdf", filename=filename)


@router.get("/backup.json")
def export_backup_json(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Per-user backup (only the authenticated user's data)."""
    max_rows = settings.max_export_records + 1
    rows = db.scalars(
        select(Record)
        .where(Record.user_id == current_user.id)
        .order_by(Record.id.asc())
        .limit(max_rows)
    ).all()
    enforce_export_count(len(rows))

    response = {
        "app": "ExcelDesignerPro",
        "user": {"id": current_user.id, "email": current_user.email},
        "records": [_record_to_dict(r) for r in rows],
    }
    _safe_notify(
        db,
        current_user.id,
        "Sauvegarde JSON créée",
        f"{len(rows)} enregistrement(s)",
    )
    return response


@router.post("/all.xlsx")
def export_all_xlsx(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Multi-sheet Excel export of the authenticated user's own records."""
    by_type = _user_records_by_type(db, current_user.id)
    if not any(by_type.values()):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aucune donnée à exporter.")

    path = _write_temp_export(
        ".xlsx",
        lambda target: export_all_to_excel(by_type, target, app_title="ExcelDesignerPro"),
        event="export_all_xlsx_failed",
    )
    _record_activity(db, current_user, "Export global Excel", "donnees_completes.xlsx")

    return stream_temp_file(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="donnees_completes.xlsx",
    )


@router.post("/all.pdf")
def export_all_pdf_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Multi-page PDF report of the authenticated user's own records."""
    by_type = _user_records_by_type(db, current_user.id)
    if not any(by_type.values()):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aucune donnée à exporter.")

    path = _write_temp_export(
        ".pdf",
        lambda target: export_all_pdf(by_type, target, app_title="ExcelDesignerPro"),
        event="export_all_pdf_failed",
    )
    _record_activity(db, current_user, "Export global PDF", "rapport_complet.pdf")
    _safe_notify(db, current_user.id, "Export PDF global", "rapport_complet.pdf")

    return stream_temp_file(path, media_type="application/pdf", filename="rapport_complet.pdf")


@router.post("/template/{template_id}.xlsx")
def export_builtin_template_xlsx(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Generate a built-in template workbook for the authenticated user.

    POST + CSRF protects this endpoint because template generation is an
    explicit user action in the dashboard's featured-template cards.
    """
    template = get_builtin(template_id)
    if not template:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    try:
        workbook = build_workbook(template_to_spec(template), theme_name="professional")
        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
    except Exception as exc:
        log_best_effort_failure(
            logger,
            "builtin_template_xlsx_failed",
            exc,
            operation="export",
            reason="generation_failed",
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Génération échouée.",
        ) from None

    _record_activity(db, current_user, "Génération Excel", f"Template — {template.name}")

    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{template_id}.xlsx"'},
    )
