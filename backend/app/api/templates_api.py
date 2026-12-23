import io
import json

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.limits import read_upload_limited
from app.engine.template_library import TemplateDefinition
from app.models.entities import CustomTemplate, CustomTemplateVersion
from app.models.user import User
from app.api.notifications import create_notification

router = APIRouter()


def _validate_definition(definition: dict) -> None:
    """Validate a custom template definition using the original model."""
    try:
        TemplateDefinition.from_dict(definition)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid template definition: {e}")


def _get_owned_template(db: Session, template_id: str, current_user: User) -> CustomTemplate:
    """Fetch a template owned by the current user, or 404."""
    row = db.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == current_user.id,
            CustomTemplate.template_id == template_id,
        )
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")
    return row


MAX_VERSIONS_PER_TEMPLATE = 50


def _enforce_version_retention(db: Session, template_id: str, user_id: int) -> None:
    """Delete oldest versions beyond the retention limit."""
    # Get versions to keep: the newest MAX_VERSIONS_PER_TEMPLATE
    subq = (
        select(CustomTemplateVersion.id)
        .where(
            CustomTemplateVersion.template_id == template_id,
            CustomTemplateVersion.user_id == user_id,
        )
        .order_by(CustomTemplateVersion.version_number.desc())
        .limit(MAX_VERSIONS_PER_TEMPLATE)
        .scalar_subquery()
    )
    db.execute(
        delete(CustomTemplateVersion).where(
            CustomTemplateVersion.template_id == template_id,
            CustomTemplateVersion.user_id == user_id,
            ~CustomTemplateVersion.id.in_(subq),
        )
    )


def _save_version_snapshot(db: Session, template: CustomTemplate) -> None:
    """Save a version snapshot of the current template state."""
    max_ver = db.scalar(
        select(func.max(CustomTemplateVersion.version_number)).where(
            CustomTemplateVersion.template_id == template.template_id,
            CustomTemplateVersion.user_id == template.user_id,
        )
    )
    next_ver = (max_ver or 0) + 1
    db.add(
        CustomTemplateVersion(
            user_id=template.user_id,
            template_id=template.template_id,
            version_number=next_ver,
            name=template.name,
            definition_json=template.definition_json,
        )
    )
    _enforce_version_retention(db, template.template_id, template.user_id)


@router.get("/custom")
def list_custom_templates(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = db.scalars(
        select(CustomTemplate)
        .where(CustomTemplate.user_id == current_user.id)
        .order_by(CustomTemplate.updated_at.desc())
    ).all()
    return [
        {
            "id": r.id,
            "template_id": r.template_id,
            "name": r.name,
            "definition": json.loads(r.definition_json),
        }
        for r in rows
    ]


@router.post("/custom", status_code=status.HTTP_201_CREATED)
def create_custom_template(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    template_id = str(payload.get("template_id") or "").strip()
    name = str(payload.get("name") or "").strip()
    definition = payload.get("definition")
    if not template_id or not name or not isinstance(definition, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid template payload")
    _validate_definition(definition)
    existing = db.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == current_user.id,
            CustomTemplate.template_id == template_id,
        )
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Template id already exists")
    row = CustomTemplate(
        user_id=current_user.id,
        template_id=template_id,
        name=name,
        definition_json=json.dumps(definition, ensure_ascii=False),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    create_notification(
        db,
        current_user.id,
        "Template créé",
        f"{name} ({template_id})",
        type="success",
        related_entity_type="template",
        related_entity_id=template_id,
    )
    return {"id": row.id, "template_id": row.template_id, "name": row.name}


@router.get("/custom/{template_id}/export")
def export_custom_template_json(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Export a custom template definition as JSON file."""
    template = _get_owned_template(db, template_id, current_user)
    definition = json.loads(template.definition_json)
    payload = {
        "template_id": template.template_id,
        "name": template.name,
        "definition": definition,
    }
    content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    safe_name = "".join(
        c if c.isalnum() or c in " _-." else "_" for c in template.name
    ).strip() or "modele"
    filename = f"{safe_name}.json"
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/custom/import", status_code=status.HTTP_201_CREATED)
def import_custom_template_json(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Import a custom template from a JSON file."""
    raw = read_upload_limited(file)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"JSON invalide: {e}")

    name = str(payload.get("name") or "").strip()
    definition = payload.get("definition")
    if not name or not isinstance(definition, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payload JSON invalide: « name » et « definition » requis.")
    _validate_definition(definition)

    # Generate a unique template_id to avoid collisions
    import re

    base_id = re.sub(r"[^a-z0-9-]", "-", name.lower().strip()) or "modele"
    template_id = base_id
    counter = 1
    while db.scalar(
        select(CustomTemplate).where(
            CustomTemplate.user_id == current_user.id,
            CustomTemplate.template_id == template_id,
        )
    ):
        template_id = f"{base_id}-{counter}"
        counter += 1

    row = CustomTemplate(
        user_id=current_user.id,
        template_id=template_id,
        name=name,
        definition_json=json.dumps(definition, ensure_ascii=False),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    create_notification(
        db,
        current_user.id,
        "Template importé",
        f"{name} ({template_id})",
        type="success",
        related_entity_type="template",
        related_entity_id=template_id,
    )
    return {"id": row.id, "template_id": row.template_id, "name": row.name}


@router.delete("/custom/{template_id}")
def delete_custom_template(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    template = _get_owned_template(db, template_id, current_user)
    # Delete only this user's versions for this template.
    db.execute(
        delete(CustomTemplateVersion).where(
            CustomTemplateVersion.user_id == current_user.id,
            CustomTemplateVersion.template_id == template.template_id,
        )
    )
    name = template.name
    db.delete(template)
    db.commit()
    create_notification(
        db,
        current_user.id,
        "Template supprimé",
        f"{name} ({template_id})",
        type="warning",
        related_entity_type="template",
        related_entity_id=template_id,
    )
    return {"message": "Deleted"}


@router.put("/custom/{template_id}")
def update_custom_template(
    template_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    template = _get_owned_template(db, template_id, current_user)
    name = str(payload.get("name") or template.name).strip()
    definition = payload.get("definition")
    if definition is not None:
        if not isinstance(definition, dict):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid definition")
        _validate_definition(definition)
        # Save version snapshot before overwriting
        _save_version_snapshot(db, template)
        template.definition_json = json.dumps(definition, ensure_ascii=False)
    template.name = name
    db.commit()
    db.refresh(template)
    create_notification(
        db,
        current_user.id,
        "Template modifié",
        f"{template.name} ({template.template_id})",
        type="success",
        related_entity_type="template",
        related_entity_id=template.template_id,
    )
    return {"id": template.id, "template_id": template.template_id, "name": template.name}


@router.get("/custom/{template_id}/versions")
def list_template_versions(
    template_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    """List version snapshots for a custom template."""
    _get_owned_template(db, template_id, current_user)  # verify ownership
    rows = db.scalars(
        select(CustomTemplateVersion)
        .where(
            CustomTemplateVersion.user_id == current_user.id,
            CustomTemplateVersion.template_id == template_id,
        )
        .order_by(CustomTemplateVersion.version_number.desc())
    ).all()
    return [
        {
            "version_number": r.version_number,
            "name": r.name,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("/custom/{template_id}/versions/{version_number}/restore")
def restore_template_version(
    template_id: str,
    version_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Restore a template to a previous version snapshot."""
    template = _get_owned_template(db, template_id, current_user)
    version = db.scalar(
        select(CustomTemplateVersion).where(
            CustomTemplateVersion.user_id == current_user.id,
            CustomTemplateVersion.template_id == template.template_id,
            CustomTemplateVersion.version_number == version_number,
        )
    )
    if not version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version introuvable.")
    # Revalidate the restored definition before applying it
    try:
        restored_definition = json.loads(version.definition_json)
    except (json.JSONDecodeError, TypeError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Version definition is corrupted: {e}")
    _validate_definition(restored_definition)
    # Save current state as a new version before restoring
    _save_version_snapshot(db, template)
    template.name = version.name
    template.definition_json = version.definition_json
    db.commit()
    db.refresh(template)
    create_notification(
        db,
        current_user.id,
        "Template restauré",
        f"{template.name} (version {version_number})",
        type="info",
        related_entity_type="template",
        related_entity_id=template.template_id,
    )
    return {"id": template.id, "template_id": template.template_id, "name": template.name}
