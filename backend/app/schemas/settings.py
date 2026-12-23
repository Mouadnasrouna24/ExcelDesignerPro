from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

from app.core.config import settings as _settings
from app.core.ssrf import SSRFError, validate_url

from app.engine.exceldesigner import THEMES


ALLOWED_THEMES = sorted(THEMES.keys())
# Mirrors the desktop PAGE_ORDER: unsupported modes fall back to "home".
ALLOWED_MODES = (
    "home", "client", "produit", "stock", "facture",
    "rapports", "generer", "template", "settings",
)


class SettingsOut(BaseModel):
    theme: str
    rows: int
    output_name: str
    auto_open: bool
    remember: bool
    last_mode: str
    ai_url: str
    ai_model: str

    model_config = {"from_attributes": True}


class SettingsUpdate(BaseModel):
    """Partial settings update: only fields sent by the client are applied."""

    theme: Optional[str] = Field(default=None, max_length=64)
    rows: Optional[int] = Field(default=None, ge=8, le=30)
    output_name: Optional[str] = Field(default=None, max_length=255)
    auto_open: Optional[bool] = None
    remember: Optional[bool] = None
    last_mode: Optional[str] = Field(default=None, max_length=64)
    ai_url: Optional[str] = Field(default=None, max_length=255)
    ai_model: Optional[str] = Field(default=None, max_length=120)

    @field_validator("theme")
    @classmethod
    def _validate_theme(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if v not in ALLOWED_THEMES:
            raise ValueError(f"Theme non valide. Valeurs autorisees : {', '.join(ALLOWED_THEMES)}")
        return v

    @field_validator("output_name")
    @classmethod
    def _validate_output_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Le nom de fichier de sortie est requis")
        return v

    @field_validator("ai_url")
    @classmethod
    def _validate_ai_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("L'URL IA est requise")
        try:
            validate_url(v, is_production=_settings.is_production)
        except SSRFError:
            raise ValueError("L'URL IA n'est pas autorisee par la politique de securite.")
        return v

    @field_validator("ai_model")
    @classmethod
    def _validate_ai_model(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("Le modele IA est requis")
        return v

    @field_validator("last_mode")
    @classmethod
    def _validate_last_mode(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if v not in ALLOWED_MODES:
            raise ValueError(f"Mode non valide. Valeurs autorisees : {', '.join(ALLOWED_MODES)}")
        return v
