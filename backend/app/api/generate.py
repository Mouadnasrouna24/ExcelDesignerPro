import copy
import html
import io
import json
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.csrf import require_csrf
from app.core.limits import enforce_export_count, enforce_selected_ids
from app.core.logging import get_logger, log_best_effort_failure
from app.core.temp_files import stream_temp_file, temp_files, unlink_temp_file
from app.engine.exceldesigner import build_workbook, plan_from_text, plan_with_ai, OllamaClient, TEMPLATES, THEMES
from app.engine.data_store import ENTITY_META
from app.engine.template_library import (
    get_builtin,
    search_builtin,
    template_to_spec,
    TemplateDefinition,
    TEMPLATE_CATEGORIES,
    TEMPLATE_TYPE_LABELS,
    TTYPES,
)
from app.engine.export_utils import export_template_pdf
from app.models.entities import ActivityLog, CustomTemplate, CustomTemplateVersion, Record
from app.models.user import User
from app.api.notifications import create_notification
from app.services.session_settings import effective_settings

logger = get_logger("generate")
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
    """Best-effort activity logging; never breaks a successful generation."""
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
            detail="Export PDF échoué.",
        ) from None
    return path


def safe_filename(name: str) -> str:
    """ASCII-safe filename for HTTP Content-Disposition headers."""
    out = []
    for ch in str(name or ""):
        if ch in '<>:"/\\|?*':
            out.append("_")
        elif ord(ch) < 32 or ord(ch) > 126:
            out.append("_")
        else:
            out.append(ch)
    cleaned = "".join(out).strip().rstrip(".")
    if not cleaned:
        cleaned = "Mon_tableau"
    if not cleaned.lower().endswith(".xlsx") and not cleaned.lower().endswith(".pdf"):
        cleaned += ".xlsx"
    return cleaned


def html_escape(value: str) -> str:
    """Escape HTML special characters to prevent XSS in the preview."""
    return html.escape(str(value or ""), quote=False)


def preview_html(spec: dict, title: str = "Aperçu") -> str:
    """Build a simple HTML preview of the template structure (not pixel-perfect Excel rendering)."""
    # template_to_spec returns {"sheets": [sheet]}; drill into the first sheet
    sheets = spec.get("sheets", [])
    sheet = sheets[0] if sheets else {}
    # sheet uses "headers" (not "columns") and "rows" (not "sample_rows")
    columns = sheet.get("headers", [])
    sample_rows = sheet.get("rows", [])
    rows_count = sheet.get("sample_rows", 15)
    html = [
        "<!DOCTYPE html>",
        "<html><head><meta charset='utf-8'><title>Aperçu</title>",
        "<style>",
        "body{font-family:'Segoe UI',sans-serif;padding:20px;background:#080D1A;color:#F8FAFC;}",
        "table{border-collapse:collapse;width:100%;background:#101B33;}",
        "th,td{border:1px solid #1C2E4F;padding:8px;text-align:left;}",
        "th{background:#1F4E78;color:#FFF;}",
        "tr:nth-child(even)td{background:#162544;}",
        ".title{font-size:20px;font-weight:700;margin-bottom:8px;color:#3B82F6;}",
        ".subtitle{font-size:14px;color:#94A3B8;margin-bottom:16px;}",
        ".note{font-size:12px;color:#64748B;margin-top:16px;}",
        "</style></head><body>",
        f"<div class='title'>{html_escape(title)}</div>",
    ]
    subtitle = sheet.get("subtitle_text") or sheet.get("subtitle") or ""
    if subtitle:
        html.append(f"<div class='subtitle'>{html_escape(subtitle)}</div>")
    html.append("<table><thead><tr>")
    for col in columns:
        html.append(f"<th>{html_escape(col)}</th>")
    html.append("</tr></thead><tbody>")
    for row in sample_rows:
        html.append("<tr>")
        if isinstance(row, (list, tuple)):
            for val in row:
                html.append(f"<td>{html_escape(val)}</td>")
        elif isinstance(row, dict):
            for col in columns:
                val = row.get(col, "")
                html.append(f"<td>{html_escape(val)}</td>")
        html.append("</tr>")
    for i in range(max(0, rows_count - len(sample_rows))):
        html.append("<tr>")
        for col in columns:
            html.append("<td>—</td>")
        html.append("</tr>")
    html.append("</tbody></table>")
    html.append(f"<div class='note'>Aperçu structurel — {len(columns)} colonne(s), jusqu'à {rows_count} ligne(s). Le rendu Excel final peut différer.</div>")
    html.append("</body></html>")
    return "\n".join(html)


def _settings_values(db: Session, request: Request, user_id: int) -> dict:
    """Settings actually in force for this user/session (remember=false included)."""
    return effective_settings(db, request, user_id)


def _safe_notify(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    *,
    type: str = "success",
    related_entity_type: str | None = None,
    related_entity_id: str | None = None,
) -> None:
    """Best-effort notification: never break a successful generation/export."""
    try:
        create_notification(
            db,
            user_id,
            title,
            message,
            type=type,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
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


def _build_and_stream(spec: dict, theme_name: str, filename: str, db: Session, current_user: User, action_details: str):
    """Build a workbook from spec, log activity, and stream as xlsx."""
    try:
        workbook = build_workbook(spec, theme_name=theme_name)
        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"G\u00e9n\u00e9ration \u00e9chou\u00e9e: {e}")

    # Record successful generation only after workbook creation succeeds.
    _record_activity(db, current_user, "Génération Excel", action_details)

    _safe_notify(
        db,
        current_user.id,
        "Classeur g\u00e9n\u00e9r\u00e9",
        action_details,
        type="success",
        related_entity_type="template",
        related_entity_id=filename,
    )

    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/templates")
def list_templates(
    search: str = "",
    category: str = "Tous",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """List built-in templates (optionally filtered by search and category)."""
    templates = search_builtin(search=search, category=category)
    return [
        {
            "id": t.id,
            "name": t.name,
            "category": t.category,
            "description": t.description,
            "title": t.title,
            "subtitle": t.subtitle,
            "type": t.type,
            "type_label": t.type_label(),
            "columns": [c.name for c in t.visible_columns()],
            "sample_rows": len(t.sample_rows),
        }
        for t in templates
    ]


@router.get("/templates/{template_id}")
def get_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Get a single built-in template's full definition."""
    tpl = get_builtin(template_id)
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return tpl.to_dict()


@router.get("/categories")
def list_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """List template categories and types."""
    return {
        "categories": TEMPLATE_CATEGORIES,
        "types": [{"key": k, "label": TEMPLATE_TYPE_LABELS.get(k, k.title())} for k in TTYPES],
        "themes": sorted(THEMES.keys()),
    }


def _entity_workbook_spec(entity_type: str, records: list[dict]) -> dict:
    """Faithfully reproduce desktop _generate_data_workbook spec."""
    meta = ENTITY_META.get(entity_type, {})
    headers = ["ID", "Nom", "Cat?gorie", "Description", "Date", "Montant", "Statut"]
    # Desktop used set() -> list() for dropdown values; keep stable order for determinism.
    categories = sorted({str(r.get("categorie", "")) for r in records if str(r.get("categorie", "")).strip()})
    sheet = {
        "name": str(meta.get("label", entity_type.title()))[:31],
        "title": f"{meta.get('page_title', entity_type.title())} — Données",
        "headers": headers,
        "column_widths": [12, 26, 18, 44, 13, 14, 12],
        "data_types": ["text", "text", "text", "text", "date", "currency", "text"],
        "dropdowns": {
            "B": categories,
        },
        "rows": [
            [
                str(r.get("id", "")),
                str(r.get("nom", "")),
                str(r.get("categorie", "")),
                str(r.get("description", "")),
                str(r.get("date", "")),
                float(r.get("montant") or 0.0),
                str(r.get("statut", "")),
            ]
            for r in records
        ],
        "sample_rows": max(1, min(len(records), 60)),
        "totals": True,
        "total_columns": ["F"],
        "total_label_merge": "E",
        "conditional": "statut_3",
        "chart": {
            "type": "bar",
            "direction": "horizontal",
            "title": "Montant par élément",
            "category_col": "A",
            "value_col": "F",
            "bar_color": "2563EB",
            "legend": False,
            "gridlines": True,
            "width": 22,
            "height": 9,
        },
        "notes": [f"Généré depuis l'application — {len(records)} enregistrements réels"],
    }
    return {"workbook_title": sheet["title"], "sheets": [sheet]}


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
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enregistrement s?lectionn? introuvable.")

    return [_record_to_dict(by_id[rid]) for rid in cleaned]


@router.post("/records/{entity_type}.xlsx")
def generate_records_workbook(
    entity_type: str,
    request: Request,
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a styled workbook from the current user's entity records (desktop parity)."""
    et = (entity_type or "").strip().lower()
    if et not in ENTITY_META:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Type d'entit? invalide")

    ids = payload.get("ids") if isinstance(payload, dict) else None
    if ids is not None and not isinstance(ids, list):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ids must be a list")
    records = _load_user_entity_records(db, current_user.id, et, ids=ids)
    if not records:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aucune donn?e ? inclure dans le classeur.")

    settings = effective_settings(db, request, current_user.id)
    theme_name = settings.get("theme", "professional")
    spec = _entity_workbook_spec(et, records)

    label = (ENTITY_META.get(et) or {}).get("label", et)
    filename = f"{label.lower()}_classeur.xlsx"
    action_details = f"Classeur {label} ({len(records)} enregistrements)"

    try:
        workbook = build_workbook(spec, theme_name=theme_name)
        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Génération échouée: {e}")

    # Record successful generation only after workbook creation succeeds.
    _record_activity(db, current_user, "Génération Excel", action_details)

    # Best-effort notification: never break successful generation/download.
    _safe_notify(
        db,
        current_user.id,
        "Classeur généré",
        action_details,
        type="success",
        related_entity_type=et,
    )

    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/template/{template_id}")
def generate_from_template(
    template_id: str,
    request: Request,
    payload: dict = {},
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> StreamingResponse:
    """Generate an Excel workbook from a built-in template."""
    tpl = get_builtin(template_id)
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    values = _settings_values(db, request, current_user.id)
    theme_name = values["theme"] or "professional"

    spec = template_to_spec(tpl)
    filename = safe_filename(str(payload.get("filename") or "") or tpl.name or template_id)

    return _build_and_stream(
        spec,
        theme_name,
        filename,
        db,
        current_user,
        f"Template « {tpl.name} » → {filename}",
    )


@router.post("/description")
def generate_from_description(
    request: Request,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> StreamingResponse:
    """Generate an Excel workbook from a natural-language description using
    the original local heuristic planner (no AI required)."""
    desc = str(payload.get("description", "") or "").strip()
    if not desc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Description requise.")

    rows = int(payload.get("rows", 15) or 15)
    rows = max(8, min(rows, 30))

    values = _settings_values(db, request, current_user.id)
    theme_name = values["theme"] or "professional"

    try:
        spec = plan_from_text(desc, rows=rows)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Impossible de planifier à partir de la description: {e}")

    title = spec.get("workbook_title", "Classeur")
    filename = safe_filename(str(payload.get("filename") or "") or title or "design")

    return _build_and_stream(
        spec,
        theme_name,
        filename,
        db,
        current_user,
        f"Description: « {desc[:80]}... » → {filename}",
    )


@router.get("/ai-status")
def ai_status(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Check Ollama connection status for AI generation."""
    values = _settings_values(db, request, current_user.id)
    ai_url = values["ai_url"] or "http://localhost:11434"
    ai_model = values["ai_model"] or "llama3.1"

    try:
        oc = OllamaClient(base_url=ai_url, model=ai_model, timeout=5,
                          is_production=settings.is_production)
        ok, msg = oc.check_connection()
        return {"connected": ok, "message": msg, "model": ai_model, "url": ai_url}
    except Exception as exc:
        log_best_effort_failure(
            logger,
            "ai_status_check_failed",
            exc,
            operation="ai",
            reason="status_check_failed",
        )
        return {"connected": False, "message": "Impossible de contacter Ollama.", "model": ai_model, "url": ai_url}


@router.post("/ai")
def generate_from_ai(
    request: Request,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> StreamingResponse:
    """Generate an Excel workbook using AI/Ollama planning, with fallback to
    the local heuristic planner if Ollama is unreachable or fails."""
    desc = str(payload.get("description", "") or "").strip()
    if not desc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Description requise.")

    rows = int(payload.get("rows", 15) or 15)
    rows = max(8, min(rows, 30))

    values = _settings_values(db, request, current_user.id)
    theme_name = values["theme"] or "professional"
    ai_url = values["ai_url"] or "http://localhost:11434"
    ai_model = values["ai_model"] or "llama3.1"

    used_ai = False
    spec = None
    error_msg = ""

    try:
        oc = OllamaClient(base_url=ai_url, model=ai_model, timeout=60,
                          is_production=settings.is_production)
        ok, msg = oc.check_connection()
        if ok:
            try:
                spec = plan_with_ai(desc, oc)
                used_ai = True
            except Exception as exc:
                log_best_effort_failure(
                    logger,
                    "ai_planning_failed",
                    exc,
                    operation="ai",
                    reason="planning_failed",
                )
                error_msg = "indisponible"
    except Exception as exc:
        log_best_effort_failure(
            logger,
            "ai_connection_failed",
            exc,
            operation="ai",
            reason="connection_failed",
        )
        error_msg = "indisponible"

    if spec is None:
        # Fallback to local planner
        try:
            spec = plan_from_text(desc, rows=rows)
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Génération échouée (IA et planificateur local): {e}")

    title = spec.get("workbook_title", "Classeur")
    filename = safe_filename(str(payload.get("filename") or "") or title or "design")
    detail = f"IA: « {desc[:80]}... » → {filename}" if used_ai else f"Description (fallback local): « {desc[:80]}... » → {filename}"
    if error_msg and not used_ai:
        detail += f" (IA indisponible: {error_msg[:100]})"

    return _build_and_stream(
        spec,
        theme_name,
        filename,
        db,
        current_user,
        detail,
    )


@router.post("/pdf")
def generate_pdf(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> StreamingResponse:
    """Generate a PDF from a template spec."""
    template_id = str(payload.get("template_id", "") or "").strip()
    if not template_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Template requis.")

    tpl = get_builtin(template_id)
    if not tpl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    def _write_pdf(target: str) -> None:
        spec = template_to_spec(tpl)
        export_template_pdf(spec, target, app_title="ExcelDesignerPro")

    path = _write_temp_export(".pdf", _write_pdf, event="generate_template_pdf_failed")

    filename = safe_filename(str(payload.get("filename") or "") or tpl.name or template_id).replace(".xlsx", ".pdf")
    details = f"Template \u2014 {tpl.name}"

    _record_activity(db, current_user, "Export PDF", details)

    _safe_notify(
        db,
        current_user.id,
        "Export PDF",
        details,
        type="success",
        related_entity_type="template",
        related_entity_id=template_id,
    )
    return stream_temp_file(path, media_type="application/pdf", filename=filename)


def _validate_custom_definition(definition: dict) -> TemplateDefinition:
    """Validate and normalize a custom template definition dict."""
    try:
        return TemplateDefinition.from_dict(definition)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid template definition: {e}")


@router.post("/custom/{template_id}")
def generate_from_custom_template(
    template_id: str,
    request: Request,
    payload: dict = {},
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> StreamingResponse:
    """Generate an Excel workbook from the current user's custom template."""
    row = db.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == current_user.id,
            CustomTemplate.template_id == template_id,
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    values = _settings_values(db, request, current_user.id)
    theme_name = values["theme"] or "professional"

    definition = json.loads(row.definition_json)
    spec_def = _validate_custom_definition(definition)
    spec = template_to_spec(spec_def)
    filename = safe_filename(str(payload.get("filename") or "") or row.name or template_id)

    try:
        workbook = build_workbook(spec, theme_name=theme_name)
        stream = BytesIO()
        workbook.save(stream)
        stream.seek(0)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"G\u00e9n\u00e9ration \u00e9chou\u00e9e: {e}")

    action_details = f"Modèle personnalisé — {row.name} — {filename}"
    _record_activity(db, current_user, "Génération Excel", action_details)

    _safe_notify(
        db,
        current_user.id,
        "Classeur g\u00e9n\u00e9r\u00e9",
        action_details,
        type="success",
        related_entity_type="template",
        related_entity_id=template_id,
    )

    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/custom-pdf")
def generate_custom_pdf(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> StreamingResponse:
    """Generate a PDF from the current user's custom template."""
    template_id = str(payload.get("template_id", "") or "").strip()
    if not template_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Template requis.")

    row = db.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == current_user.id,
            CustomTemplate.template_id == template_id,
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    definition = json.loads(row.definition_json)
    spec_def = _validate_custom_definition(definition)
    spec = template_to_spec(spec_def)

    def _write_custom_pdf(target: str) -> None:
        export_template_pdf(spec, target, app_title="ExcelDesignerPro")

    path = _write_temp_export(".pdf", _write_custom_pdf, event="generate_custom_pdf_failed")

    filename = safe_filename(str(payload.get("filename") or "") or row.name or template_id).replace(".xlsx", ".pdf")
    details = f"Mod\u00e8le personnalis\u00e9 \u2014 {row.name}"

    _record_activity(db, current_user, "Export PDF", details)

    _safe_notify(
        db,
        current_user.id,
        "Export PDF",
        details,
        type="success",
        related_entity_type="template",
        related_entity_id=template_id,
    )
    return stream_temp_file(path, media_type="application/pdf", filename=filename)


@router.post("/preview/{template_id}")
def generate_preview(
    template_id: str,
    payload: dict = {},
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf),
) -> StreamingResponse:
    """Generate an HTML preview of a template structure (built-in or custom).
    This is a structural preview, not a pixel-perfect Excel rendering."""
    filename_hint = str(payload.get("filename") or "") or template_id

    # Try built-in first
    tpl = get_builtin(template_id)
    if tpl:
        spec = template_to_spec(tpl)
        html = preview_html(spec, title=tpl.name or template_id)
        return StreamingResponse(
            io.BytesIO(html.encode("utf-8")),
            media_type="text/html",
            headers={"Content-Disposition": f'inline; filename="{safe_filename(filename_hint)}.html"'},
        )

    # Try custom template
    row = db.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == current_user.id,
            CustomTemplate.template_id == template_id,
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    import json
    definition = json.loads(row.definition_json)
    spec_def = _validate_custom_definition(definition)
    spec = template_to_spec(spec_def)
    html = preview_html(spec, title=row.name or template_id)
    return StreamingResponse(
        io.BytesIO(html.encode("utf-8")),
        media_type="text/html",
        headers={"Content-Disposition": f'inline; filename="{safe_filename(filename_hint)}.html"'},
    )
