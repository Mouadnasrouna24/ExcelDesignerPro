#!/usr/bin/env python3
"""ExcelDesignerPro — Template Library engine.

Single source of truth for Excel template definitions. Every surface of the
template library — the card thumbnail, the pocket preview, the editor live
preview and the generated .xlsx workbook — is rendered from the same
TemplateDefinition object, so a preview can never drift from the final file.

Architecture
------------
* ``TemplateColumn``    describes ONE column: label, width, type, totals row
                        membership and optional dropdown values.
* ``TemplateDefinition`` is the complete, serialisable definition of a
                        template (identity, metadata, columns, sample rows,
                        display options, formatting and template *type*).
* ``template_catalog``  holds the built-in catalogue (pure data). It is
                        imported once, at the bottom of this module, and the
                        catalogue is validated so no two templates share the
                        same identity or column structure.
* ``template_to_spec``  converts a definition into the sheet spec consumed by
                        the existing Excel generator (exceldesigner.py). The
                        exact same definition drives every preview surface.

Template types
--------------
TABLE / PLANNING / REPORT / FORM / DASHBOARD render as structured worksheets
with an accent-coloured header. CARD and DOCUMENT render as professional
non-tabular layouts (business cards, CV, letters, contracts...).
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

# ── data types understood by the sheet renderer ────────────────────────────
DTYPES = ("text", "number", "currency", "date", "percent")

# ── template types (section 31/32 of the specification) ────────────────────
TTYPES = ("TABLE", "PLANNING", "REPORT", "FORM", "DASHBOARD", "CARD",
          "DOCUMENT")

TEMPLATE_TYPE_LABELS: dict[str, str] = {
    "TABLE": "Tableau",
    "PLANNING": "Planning",
    "REPORT": "Rapport",
    "FORM": "Formulaire",
    "DASHBOARD": "Tableau de bord",
    "CARD": "Carte",
    "DOCUMENT": "Document",
}

# ── professional categories (section 5/38) ─────────────────────────────────
TEMPLATE_CATEGORIES: list[str] = [
    "Tous",
    "Administration",
    "Ventes",
    "Produits",
    "Stock",
    "Finance",
    "Planning",
    "Rapports",
    "Communication",
    "Événements",
    "Ressources humaines",
    "Marketing",
    "Éducation",
    "Logistique",
    "Immobilier",
    "Services",
    "Personnel",
    "Entreprise",
    "Documents professionnels",
    "Modèles de CV",
    "Cartes de visite",
    "Projets",
]

# ── CV templates (professional résumé layouts) ──────────────────────────────
CV_VARIANTS: tuple[str, ...] = (
    "classic",     # Executif & Corporate — formal single column
    "modern",      # Moderne — two columns, identity + skills sidebar
    "creative",    # Créatif — coloured bands + in-cell skill bars
    "minimal",     # Minimaliste — whitespace, subtle divider lines
    "tech",        # Tech & Ingénierie — skill bars + project highlights
    "academic",    # Académique & Recherche — publications & certifications
    "student",     # Étudiant & junior — education & internships first
    "timeline",    # Chronologie minimaliste — asymmetric two columns + timeline
)

# languages the CV layouts are authored in (used for the gallery filter)
CV_LANGS: tuple[str, ...] = ("fr", "en")

CV_LANG_LABELS: dict[str, str] = {
    "fr": "Français",
    "en": "English",
}

# human readable sub-style tags shown on the gallery cards
CV_STYLE_LABELS: dict[str, str] = {
    "classic": "Executive",
    "modern": "Moderne",
    "creative": "Créatif",
    "minimal": "Minimalist",
    "tech": "Tech",
    "academic": "Academic",
    "student": "Student",
    "timeline": "Timeline",
}


def is_cv_template(tpl: Any) -> bool:
    """True when ``tpl`` is one of the built-in professional CV templates.

    CV templates reuse the general dynamic-columns mechanism: each column is
    one editable, re-orderable section of the résumé and the first sample row
    holds the section content (multi-line text). Nothing CV-specific is baked
    into the data model, so users can freely subtitle, rename or re-order the
    sections in the editor exactly like any other DOCUMENT template.
    """
    fmt = (tpl.formatting or {}) if hasattr(tpl, "formatting") else {}
    variant = str(fmt.get("cv_variant", "") or "").strip().lower()
    return variant in CV_VARIANTS


def cv_variant_of(tpl: Any) -> str:
    """The professional résumé variant a CV template uses (default classic)."""
    fmt = (tpl.formatting or {}) if hasattr(tpl, "formatting") else {}
    return str(fmt.get("cv_variant", "classic") or "classic").strip().lower()


def cv_language(tpl: Any) -> str:
    """Authoring language of a CV template: ``fr`` or ``en``."""
    fmt = (tpl.formatting or {}) if hasattr(tpl, "formatting") else {}
    lang = str(fmt.get("cv_lang", "") or "").strip().lower()
    return lang if lang in CV_LANGS else ("en" if lang.startswith("en")
                                          else "fr")


def cv_sub_style(tpl: Any) -> str:
    """Short sub-style tag shown on each gallery card (e.g. ``Minimalist``)."""
    fmt = (tpl.formatting or {}) if hasattr(tpl, "formatting") else {}
    tag = str(fmt.get("cv_sub_style", "") or "").strip()
    if tag:
        return tag
    return CV_STYLE_LABELS.get(cv_variant_of(tpl), "CV")


def kind_is_cv(tpl: Any) -> bool:
    """Same test as :func:`is_cv_template` (kept in one place for clarity)."""
    return is_cv_template(tpl)


@dataclass
class TemplateColumn:
    """One column of a template."""

    name: str
    width: int = 16
    dtype: str = "text"
    total: bool = False          # included in the SUM totals row
    options: list[str] = field(default_factory=list)  # dropdown validation
    hidden: bool = False         # excluded from the exported workbook
    align: str = ""              # "", "left", "center", "right" (per column)

    def __post_init__(self) -> None:
        self.name = str(self.name or "").strip()
        if not self.name:
            self.name = "Colonne"
        try:
            self.width = max(6, min(60, int(self.width)))
        except (TypeError, ValueError):
            self.width = 16
        if self.dtype not in DTYPES:
            self.dtype = "text"
        self.total = bool(self.total)
        if not isinstance(self.options, list):
            self.options = [str(o) for o in (self.options or [])][:8]
        self.options = [str(o) for o in self.options][:8]
        self.hidden = bool(self.hidden)
        self.align = str(self.align or "").lower()
        if self.align not in ("left", "center", "right"):
            self.align = ""

    @staticmethod
    def from_dict(d: Any) -> "TemplateColumn":
        if isinstance(d, TemplateColumn):
            return d
        d = d or {}
        return TemplateColumn(
            name=d.get("name", "Colonne"),
            width=d.get("width", 16),
            dtype=d.get("dtype") or d.get("type", "text"),
            total=bool(d.get("total", False)),
            options=list(d.get("options") or []),
            hidden=bool(d.get("hidden", False)),
            align=str(d.get("align", "") or ""),
        )


@dataclass
class TemplateDefinition:
    """The complete, serialisable definition of one template."""

    id: str
    name: str
    category: str
    description: str
    title: str
    subtitle: str
    columns: list[TemplateColumn]
    sample_rows: list[list] = field(default_factory=list)
    # display / layout configuration
    display: dict = field(default_factory=lambda: {
        "show_title": True,
        "show_subtitle": True,
        "show_row_numbers": False,
        "show_borders": True,
        "enable_filters": True,
        "auto_fit": True,
        "include_sample_data": True,
    })
    formatting: dict = field(default_factory=lambda: {
        "title_fill": "1F4E78",
        "title_color": "FFFFFF",
        "header_fill": "1F4E78",
        "header_color": "FFFFFF",
        "band_fill": "D9E2F3",
        "total_fill": "FFF2CC",
        "title_height": 30,
        "header_height": 24,
        "conditional": "none",
        "accent": "1F4E78",
        "chart": {"type": "none"},
    })
    planning: dict = field(default_factory=dict)
    type: str = "TABLE"          # one of TTYPES
    source: str = "builtin"      # "builtin" | "custom"
    saved_id: Optional[str] = None

    # ── construction helpers ───────────────────────────────────────────────
    def __post_init__(self) -> None:
        cols = []
        for c in self.columns:
            cols.append(c if isinstance(c, TemplateColumn)
                        else TemplateColumn.from_dict(c))
        self.columns = cols
        self.sample_rows = [list(r) for r in (self.sample_rows or [])]
        if not isinstance(self.display, dict):
            self.display = {}
        if not isinstance(self.formatting, dict):
            self.formatting = {}
        if not isinstance(self.planning, dict):
            self.planning = {}
        if not self.planning and isinstance(self.formatting.get("planning"), dict):
            self.planning = copy.deepcopy(self.formatting["planning"])
        self.type = str(self.type or "TABLE").upper()
        if self.type not in TTYPES:
            self.type = "TABLE"
        self.id = str(self.id or "tpl")

    # ── derived information ────────────────────────────────────────────────
    def visible_columns(self) -> list[TemplateColumn]:
        """Columns exported to the workbook / shown in every preview."""
        return [c for c in self.columns if not c.hidden]

    def hidden_columns(self) -> list[TemplateColumn]:
        return [c for c in self.columns if c.hidden]

    def column_names(self) -> list[str]:
        return [c.name for c in self.visible_columns()]

    def data_types(self) -> list[str]:
        return [c.dtype for c in self.visible_columns()]

    def widths(self) -> list[int]:
        return [c.width for c in self.visible_columns()]

    def column_aligns(self) -> list[str]:
        return [c.align for c in self.visible_columns()]

    def total_letters(self) -> list[str]:
        letters = []
        for i, c in enumerate(self.visible_columns()):
            if c.total:
                letters.append(_col_letter(i))
        return letters

    def total_columns_count(self) -> int:
        return sum(1 for c in self.visible_columns() if c.total)

    def dropdowns(self) -> dict[str, list[str]]:
        out = {}
        for i, c in enumerate(self.visible_columns()):
            if c.options:
                out[_col_letter(i)] = list(c.options)
        return out

    def type_label(self) -> str:
        return TEMPLATE_TYPE_LABELS.get(self.type, self.type.title())

    def copy(self) -> "TemplateDefinition":
        return copy.deepcopy(self)

    # ── serialization ──────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: Any) -> "TemplateDefinition":
        d = d or {}
        return TemplateDefinition(
            id=str(d.get("id", "") or "tpl"),
            name=str(d.get("name", "") or "Template"),
            category=str(d.get("category", "") or "Autre"),
            description=str(d.get("description", "") or ""),
            title=str(d.get("title", "") or ""),
            subtitle=str(d.get("subtitle", "") or ""),
            columns=[TemplateColumn.from_dict(c) for c in
                     (d.get("columns") or [])],
            sample_rows=[list(r) for r in (d.get("sample_rows") or [])],
            display=d.get("display") or {},
            formatting=d.get("formatting") or {},
            planning=d.get("planning") or ((d.get("formatting") or {}).get("planning") or {}),
            type=str(d.get("type", "TABLE") or "TABLE"),
            source=str(d.get("source", "builtin")),
            saved_id=d.get("saved_id"),
        )


# ── small helpers ──────────────────────────────────────────────────────────
def _col_letter(i: int) -> str:
    """0-based column index -> Excel column letter (A, B, ..., Z, AA...)."""
    n = i + 1
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def sanitize_sheet_name(name: str) -> str:
    bad = "\\/?*[]:"
    cleaned = "".join("_" if ch in bad else ch for ch in name)
    return cleaned[:31] or "Feuille"


def fmt_currency(v: Any) -> str:
    try:
        f = float(v or 0)
        s = f"{f:,.2f}"
        return s.replace(",", " ").replace(".", ",")
    except (TypeError, ValueError):
        return "0,00"


def fmt_number(v: Any) -> str:
    try:
        f = float(v or 0)
        return f"{f:,.0f}".replace(",", " ")
    except (TypeError, ValueError):
        return "0"


def fmt_percent(v: Any) -> str:
    try:
        f = float(v or 0)
        if abs(f) <= 3:
            f = f * 100
        return f"{f:,.0f}%".replace(",", " ")
    except (TypeError, ValueError):
        return "0%"


def format_demo_value(value: Any, dtype: str) -> str:
    """Convert a raw sample value into its displayed (Excel) text."""
    if value is None:
        return ""
    if dtype == "currency":
        return fmt_currency(value)
    if dtype == "number":
        return fmt_number(value)
    if dtype == "percent":
        return fmt_percent(value)
    return str(value)


# ── user-facing format choices (same labels preview <=> exported workbook) ──
DATE_FORMAT_CODES = {
    "AAAA-MM-JJ": "YYYY-MM-DD",
    "JJ/MM/AAAA": "DD/MM/YYYY",
    "MM/JJ/AAAA": "MM/DD/YYYY",
}
NUMBER_FORMAT_CODES = {
    "Sans décimales": "#,##0",
    "1 décimale": "#,##0.0",
    "2 décimales": "#,##0.00",
    "Euro": '#,##0.00 [$€-x-euro1]',
    "Pourcentage": "0%",
}
DATE_FORMAT_LABELS = list(DATE_FORMAT_CODES.keys())
NUMBER_FORMAT_LABELS = list(NUMBER_FORMAT_CODES.keys())


def _display_date(value: Any, code: str) -> str:
    """``DD/MM/YYYY`` style code -> human display (DD/MM/YYYY, MM/DD/YYYY,
    YYYY-MM-DD) parsed from an ISO or DD/MM/YYYY sample string."""
    s = str(value or "").strip()
    y = m = d = None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            dt = datetime.strptime(s, fmt)
            y, m, d = dt.year, dt.month, dt.day
            break
        except (ValueError, TypeError):
            continue
    if y is None:
        return s
    if code == "DD/MM/YYYY":
        return f"{d:02d}/{m:02d}/{y:04d}"
    if code == "MM/DD/YYYY":
        return f"{m:02d}/{d:02d}/{y:04d}"
    return f"{y:04d}-{m:02d}-{d:02d}"


def _display_number(value: Any, code: str) -> str:
    """``#,##0`` style code -> display with thousands separator / decimals."""
    try:
        f = float(value or 0)
    except (TypeError, ValueError):
        return str(value or "")
    if code == "0%":
        return fmt_percent(value)
    if "€" in code or "€" in (code or ""):
        return fmt_currency(value)
    dec = 2 if ".00" in (code or "") else (1 if ".0" in (code or "") else 0)
    return f"{f:,.{dec}f}".replace(",", " ").replace(".", ",")


def format_demo_value_ex(value: Any, dtype: str, date_code: str = "",
                         number_code: str = "") -> str:
    """Display text with the template's chosen date/number format applied."""
    if value is None:
        return ""
    if dtype == "date":
        return _display_date(value, date_code or "YYYY-MM-DD")
    if dtype == "currency":
        if number_code and "€" in number_code:
            return fmt_currency(value)
        return fmt_currency(value)
    if dtype == "number":
        return _display_number(value, number_code)
    if dtype == "percent":
        return fmt_percent(value)
    return str(value)


def valid_filename(name: str) -> str:
    """Windows-safe base filename: strips invalid characters and produces a
    clean ``.xlsx`` name (``Tableau_clients`` -> ``Tableau_clients.xlsx``)."""
    out = []
    for ch in str(name or ""):
        if ch in '<>:"/\\|?*':
            out.append("_")
        elif ord(ch) >= 32:
            out.append(ch)
    cleaned = "".join(out).strip().strip(".")
    if not cleaned:
        cleaned = "Mon_tableau"
    if not cleaned.lower().endswith(".xlsx"):
        cleaned += ".xlsx"
    return cleaned


def format_demo_value_raw(value: Any, dtype: str) -> str:
    """Value used by preview surfaces (same as displayed text)."""
    return format_demo_value(value, dtype)


def _width_to_px(width: int) -> float:
    """Approximate conversion of Excel character width to pixels."""
    return max(24.0, float(width) * 7.4)


# ── compact catalogue helpers (used only by template_catalog) ──────────────
def parse_columns(spec: str) -> list[TemplateColumn]:
    """Parse a compact column specification string.

    ``"Nom|20|text; Montant|14|currency|total; Statut|12|text|opt=Actif,Inactif"``
    """
    out: list[TemplateColumn] = []
    for part in str(spec or "").split(";"):
        part = part.strip()
        if not part:
            continue
        bits = [x.strip() for x in part.split("|")]
        name = bits[0]
        width = int(bits[1]) if len(bits) > 1 and bits[1].isdigit() else 16
        dtype = bits[2] if len(bits) > 2 and bits[2] else "text"
        total = False
        options: list[str] = []
        for extra in bits[3:]:
            if extra == "total":
                total = True
            elif extra.startswith("opt="):
                options = [o.strip() for o in extra[4:].split(",")
                           if o.strip()]
        out.append(TemplateColumn(name=name, width=width, dtype=dtype,
                                  total=total, options=options))
    return out


def make_template(tid: str, name: str, category: str, description: str,
                  title: str, subtitle: str, cols: str,
                  rows: list[list] | None = None,
                  ttype: str = "TABLE", accent: str = "",
                  display: dict | None = None,
                  formatting: dict | None = None,
                  planning: dict | None = None) -> TemplateDefinition:
    """Build a TemplateDefinition from a compact specification."""
    fmt = {
        "title_fill": accent or "1F4E78", "title_color": "FFFFFF",
        "header_fill": accent or "1F4E78", "header_color": "FFFFFF",
        "band_fill": "D9E2F3", "total_fill": "FFF2CC",
        "title_height": 30, "header_height": 24,
        "conditional": "none", "accent": accent or "1F4E78",
        "chart": {"type": "none"},
    }
    if formatting:
        fmt.update(formatting)
    disp = {
        "show_title": True, "show_subtitle": True, "show_row_numbers": False,
        "show_borders": True, "enable_filters": True, "auto_fit": True,
        "include_sample_data": True,
    }
    if display:
        disp.update(display)
    return TemplateDefinition(
        id=tid, name=name, category=category, description=description,
        title=title, subtitle=subtitle, columns=parse_columns(cols),
        sample_rows=[list(r) for r in (rows or [])], display=disp,
        formatting=fmt, planning=copy.deepcopy(planning or {}), type=ttype)


PLANNING_DEFAULT_DAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"]
PLANNING_DEFAULT_TIME_SLOTS = [
    "08:15", "09:00", "09:45", "10:30", "11:15",
    "12:30", "13:15", "14:00", "14:45", "15:30",
]
PLANNING_MARKER_COLORS = ["E76F51", "2A9D8F", "E9C46A", "3D6B9E"]
PLANNING_GEOMETRY = {
    "name_ratio": 0.125,
    "meta_ratio": 0.135,
    "day_ratio": 0.065,
    "time_ratio": 0.09,
}
# Single source of truth for the printed planning table. The Tk preview and the
# ReportLab PDF exporter both read these, so the on-screen thumbnail and the
# printed sheet cannot drift apart.
PLANNING_STYLE = {
    "page_fill": "FFFFFF",
    "header_fill": "FFFFFF",
    "header_text": "000000",
    "header_bold": True,
    "header_size": 11.0,
    "time_fill": "F2F2F2",
    "time_text": "000000",
    "time_bold": True,
    "time_size": 10.0,
    "body_fill": "FAFAFA",
    "body_text": "000000",
    "body_size": 8.0,
    "grid": "CCCCCC",
    "grid_width": 0.5,
    "outer": "CCCCCC",
    "outer_width": 0.5,
    "pad_x": 4.0,
    "pad_y": 6.0,
    "time_width": 55.0,
    "day_width": 110.0,
    "row_height": 50.0,
}


def planning_geometry(width: float, height: float, day_count: int,
                      slot_count: int) -> dict[str, float]:
    """Return the shared proportional geometry for a printed planning page."""
    width = max(1.0, float(width))
    height = max(1.0, float(height))
    name_h = height * PLANNING_GEOMETRY["name_ratio"]
    meta_h = height * PLANNING_GEOMETRY["meta_ratio"]
    day_h = height * PLANNING_GEOMETRY["day_ratio"]
    row_h = (height - name_h - meta_h - day_h) / max(1, int(slot_count))
    time_w = width * PLANNING_GEOMETRY["time_ratio"]
    day_w = (width - time_w) / max(1, int(day_count))
    return {
        "name_h": name_h, "meta_h": meta_h, "day_h": day_h,
        "row_h": row_h, "time_w": time_w, "day_w": day_w,
    }


def _planning_norm(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[_\-]+", " ", text)
    text = "".join(
        ch for ch in unicodedata.normalize("NFD", text)
        if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", text).strip()


def _planning_list(value: Any, default: list[str]) -> list[str]:
    if value is None:
        return list(default)
    raw = value if isinstance(value, (list, tuple)) else re.split(r"[\n,;]+", str(value))
    out = [str(item).strip() for item in raw if str(item).strip()]
    return out or list(default)


def _planning_date_text(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(text, fmt)
            return f"{dt.day:02d}/{dt.month:02d}/{dt.year:04d}"
        except (TypeError, ValueError):
            continue
    return text


def _planning_names(value: Any) -> list[str]:
    if value is None:
        return []
    raw = value if isinstance(value, (list, tuple)) else [value]
    out: list[str] = []
    for item in raw:
        for part in re.split(r"\s*(?:\n|;)\s*", str(item)):
            part = part.strip()
            if part:
                out.append(part)
    return out


def _planning_time_text(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    match = re.match(r"^(\d{1,2}[:h]\d{1,2})", text, re.IGNORECASE)
    if match:
        return match.group(1).replace("h", ":").upper()
    return text


def _planning_find(days: list[str], slots: list[str],
                   day: str, slot: str) -> tuple[int, int]:
    day_key = _planning_norm(day)
    slot_key = _planning_norm(slot)
    di = next((i for i, v in enumerate(days)
               if _planning_norm(v) == day_key), -1)
    si = next((i for i, v in enumerate(slots)
               if _planning_norm(v) == slot_key), -1)
    return di, si


PLANNING_DAY_NAMES = ["Lundi", "Mardi", "Mercredi", "Jeudi",
                      "Vendredi", "Samedi", "Dimanche"]
PLANNING_DAY_LOOKUP = {_planning_norm(d): d for d in PLANNING_DAY_NAMES}


def _planning_day_grid(tpl: TemplateDefinition) -> Optional[dict[str, Any]]:
    """Infer the shared weekly layout from a day-per-column planner.

    Templates such as ``Heure | Lundi | ... | Samedi`` already describe a
    weekly grid through their columns and sample rows. Recognising that shape
    here lets the preview, the XLSX sheet and the PDF share one layout instead
    of each re-deriving it. Returns ``None`` for list-style planners (one row
    per assignment) and for person-per-row schedules, which must keep the
    generic table view.
    """
    if not tpl.columns or not tpl.sample_rows:
        return None
    day_cols: list[tuple[int, str]] = []
    for i, col in enumerate(tpl.columns):
        key = _planning_norm(col.name)
        if key in PLANNING_DAY_LOOKUP:
            day_cols.append((i, PLANNING_DAY_LOOKUP[key]))
    if len(day_cols) < 3:
        return None
    day_idx_set = {idx for idx, _ in day_cols}
    slot_idx = next((i for i in range(len(tpl.columns))
                     if i not in day_idx_set), -1)
    if slot_idx < 0:
        return None
    rows = [r for r in tpl.sample_rows if isinstance(r, (list, tuple))]
    if not rows:
        return None
    max_day_idx = day_cols[-1][0]
    if any(len(r) <= max(max_day_idx, slot_idx) for r in rows):
        return None
    slots: list[str] = []
    for row in rows:
        value = _planning_time_text(row[slot_idx])
        if value and value not in slots:
            slots.append(value)
    if not slots:
        return None
    # every value under the slot column must parse as a time, otherwise the
    # rows are people/tasks and the day columns are not a time grid.
    slot_col = [str(row[slot_idx] or "").strip() for row in rows]
    if not all(re.match(r"^\d{1,2}[:h]\d{1,2}", v, re.IGNORECASE) for v in slot_col):
        return None
    assignments: list[dict[str, Any]] = []
    for row in rows:
        slot = _planning_time_text(row[slot_idx])
        if not slot:
            continue
        for idx, day in day_cols:
            names = _planning_names(row[idx])
            if names:
                assignments.append({"day": day, "time": slot, "names": names})
    return {
        "days": [day for _, day in day_cols],
        "time_slots": slots,
        "assignments": assignments,
    }


def _planning_row_values(tpl: TemplateDefinition) -> None:
    headers = [c.name for c in tpl.columns]
    day_idx = next((i for i, h in enumerate(headers)
                    if _planning_norm(h) in {"jour", "journee", "day", "date"}), -1)
    time_idx = next((i for i, h in enumerate(headers)
                     if _planning_norm(h) in {
                         "debut", "heure", "heure debut", "creneau", "start",
                         "heure de debut", "plage horaire"}), -1)
    name_idx = next((i for i, h in enumerate(headers)
                     if _planning_norm(h) in {
                         "responsable", "nom", "personne", "praticien",
                         "agent", "enseignant", "intervenant", "employe"}), -1)
    if name_idx < 0:
        for i, h in enumerate(headers):
            if i in (day_idx, time_idx):
                continue
            if _planning_norm(h) not in {
                    "tache", "type", "statut", "lieu", "note", "description"}:
                name_idx = i
                break
    if day_idx < 0 or time_idx < 0 or name_idx < 0:
        return
    for row in tpl.sample_rows:
        if not isinstance(row, (list, tuple)):
            continue
        if len(row) <= max(day_idx, time_idx, name_idx):
            continue
        day = str(row[day_idx] or "").strip()
        slot = _planning_time_text(row[time_idx])
        if not day or not slot:
            continue
        names = _planning_names(row[name_idx])
        for name in names:
            key = (day, slot, name)
            if key not in tpl.planning.setdefault("_row_assignments", []):
                tpl.planning["_row_assignments"].append(key)


def planning_layout_from_template(tpl: TemplateDefinition) -> Optional[dict[str, Any]]:
    """Normalize a weekly planning template into the shared sheet layout."""
    raw = tpl.planning if isinstance(tpl.planning, dict) else {}
    if not raw and isinstance(tpl.formatting, dict):
        candidate = tpl.formatting.get("planning")
        raw = candidate if isinstance(candidate, dict) else {}
    grid: dict[str, Any] = {}
    if not raw:
        grid = _planning_day_grid(tpl) or {}
    if not raw and not grid and tpl.id != "planning-hebdo":
        return None
    if raw.get("enabled") is False and tpl.id != "planning-hebdo":
        return None
    days = _planning_list(raw.get("days") or grid.get("days"),
                          PLANNING_DEFAULT_DAYS)
    slots = _planning_list(raw.get("time_slots") or raw.get("times")
                           or grid.get("time_slots"),
                           PLANNING_DEFAULT_TIME_SLOTS)
    cells: dict[tuple[str, str], list[str]] = {}
    include_sample = bool((tpl.display or {}).get("include_sample_data", True))

    def add(day: Any, slot: Any, names: Any) -> None:
        day_text = str(day or "").strip()
        slot_text = _planning_time_text(slot)
        di, si = _planning_find(days, slots, day_text, slot_text)
        if di < 0 or si < 0:
            return
        key = (days[di], slots[si])
        current = cells.setdefault(key, [])
        for name in _planning_names(names):
            if not any(_planning_norm(name) == _planning_norm(old) for old in current):
                current.append(name)

    items = raw.get("assignments") if include_sample else []
    has_explicit_assignments = "assignments" in raw
    if not items and grid:
        items = grid.get("assignments") or []
    if isinstance(items, dict):
        items = [{"day": day, "time": slot, "names": names}
                 for day, slots_map in items.items()
                 for slot, names in (slots_map or {}).items()]
    for item in items or []:
        if isinstance(item, dict):
            add(item.get("day"), item.get("time") or item.get("slot"),
                item.get("names") or item.get("name") or item.get("personne"))
        elif isinstance(item, (list, tuple)):
            if len(item) >= 3:
                add(item[0], item[1], item[2])
    if not cells and include_sample and not has_explicit_assignments:
        for key, value in (raw.get("cells") or {}).items():
            if isinstance(key, (list, tuple)) and len(key) >= 2:
                add(key[0], key[1], value)
            else:
                day, slot = str(key).split("|", 1) if "|" in str(key) else ("", "")
                add(day, slot, value)
    if not cells and include_sample and not has_explicit_assignments:
        row_keys = raw.get("_row_assignments")
        if row_keys is None:
            working = tpl.copy()
            working.planning = {}
            _planning_row_values(working)
            row_keys = working.planning.get("_row_assignments") or []
        for day, slot, name in row_keys:
            add(day, slot, name)

    assignments = [
        {"day": day, "time": slot, "names": cells[(day, slot)]}
        for day in days for slot in slots if (day, slot) in cells
    ]
    start = raw.get("start_date") or raw.get("date_start") or ""
    end = raw.get("end_date") or raw.get("date_end") or ""
    if raw.get("period_text"):
        period = str(raw["period_text"])
    else:
        start_text = _planning_date_text(start) or "[DATE]"
        end_text = _planning_date_text(end) or "[DATE]"
        period = f"Période du: {start_text} au: {end_text}"
    markers = _planning_list(raw.get("markers"), PLANNING_MARKER_COLORS)
    while len(markers) < 4:
        markers.append(PLANNING_MARKER_COLORS[len(markers) % len(PLANNING_MARKER_COLORS)])
    # an inferred grid has no dedicated person, so fall back to the subtitle
    # rather than repeating the title in the banner
    fallback_name = (tpl.subtitle if grid and tpl.subtitle else tpl.title)
    return {
        "kind": "planning",
        "person_name": str(raw.get("person_name") or raw.get("name") or
                           fallback_name or "PLANNING"),
        "practitioner": str(raw.get("practitioner") or
                            raw.get("person_name") or ""),
        "title": str(raw.get("title") or tpl.title or "Planning hebdomadaire"),
        "period_text": period,
        "start_date": str(start or ""),
        "end_date": str(end or ""),
        "days": days,
        "time_slots": slots,
        "assignments": assignments,
        "markers": markers[:4],
    }


def planning_layout_from_spec(sheet: dict[str, Any]) -> Optional[dict[str, Any]]:
    layout = (sheet or {}).get("layout") or {}
    if _planning_norm(layout.get("kind")) != "planning":
        return None
    return layout


def is_planning_template(tpl: TemplateDefinition) -> bool:
    return tpl.type == "PLANNING" and planning_layout_from_template(tpl) is not None


# ═══════════════════════════════════════════════════════════════════════════
#  Duplicate prevention (section 21)
# ═══════════════════════════════════════════════════════════════════════════

def template_signature(tpl: TemplateDefinition) -> tuple:
    """Structural fingerprint of a template: its normalised column labels.

    Two templates with the same columns are considered structural copies and
    cannot both live in the catalogue.
    """
    return tuple(c.name.strip().lower() for c in tpl.columns)


def find_duplicates(templates: list[TemplateDefinition]) -> list[tuple[str, list[str]]]:
    """Return ``[(template_id, [reasons]), ...]`` for every duplicate.

    A template is a duplicate when its id, its name or its column structure
    matches an earlier template in the list.
    """
    seen_ids: dict[str, str] = {}
    seen_names: dict[str, str] = {}
    seen_sigs: dict[tuple, str] = {}
    problems: list[tuple[str, list[str]]] = []
    for t in templates:
        reasons: list[str] = []
        if t.id in seen_ids:
            reasons.append(f"identifiant déjà utilisé par {seen_ids[t.id]}")
        if t.name.strip().lower() in seen_names:
            reasons.append(f"nom déjà utilisé par {seen_names[t.name.strip().lower()]}")
        sig = template_signature(t)
        if sig and sig in seen_sigs:
            reasons.append(f"colonnes identiques à {seen_sigs[sig]}")
        if reasons:
            problems.append((t.id, reasons))
            continue
        seen_ids[t.id] = t.id
        seen_names[t.name.strip().lower()] = t.id
        if sig:
            seen_sigs[sig] = t.id
    return problems


def validate_catalog(templates: list[TemplateDefinition]
                     ) -> tuple[list[TemplateDefinition], list[tuple[str, list[str]]]]:
    """Return ``(kept, duplicates)`` filtering out structural duplicates."""
    kept: list[TemplateDefinition] = []
    seen_ids: dict[str, str] = {}
    seen_names: dict[str, str] = {}
    seen_sigs: dict[tuple, str] = {}
    duplicates: list[tuple[str, list[str]]] = []
    for t in templates:
        reasons: list[str] = []
        if t.id in seen_ids:
            reasons.append(f"identifiant déjà utilisé par {seen_ids[t.id]}")
        if t.name.strip().lower() in seen_names:
            reasons.append(f"nom déjà utilisé par {seen_names[t.name.strip().lower()]}")
        sig = template_signature(t)
        if sig and sig in seen_sigs:
            reasons.append(f"colonnes identiques à {seen_sigs[sig]}")
        if reasons:
            duplicates.append((t.id, reasons))
            continue
        seen_ids[t.id] = t.id
        seen_names[t.name.strip().lower()] = t.id
        if sig:
            seen_sigs[sig] = t.id
        kept.append(t)
    return kept, duplicates


def is_duplicate(candidate: TemplateDefinition,
                 others: list[TemplateDefinition],
                 exclude_saved_id: str | None = None) -> Optional[str]:
    """Return a human message when ``candidate`` duplicates one of ``others``."""
    sig = template_signature(candidate)
    cname = candidate.name.strip().lower()
    for other in others or []:
        if exclude_saved_id and other.saved_id and \
                other.saved_id == exclude_saved_id:
            continue
        if other.id == candidate.id and candidate.source != "custom":
            continue
        if other.name.strip().lower() == cname and cname:
            return f"Un template nommé « {other.name} » existe déjà."
        if sig and template_signature(other) == sig:
            return (f"Structure de colonnes identique à « {other.name} ». "
                    "Modifiez au moins une colonne pour le différencier.")
    return None


# ═══════════════════════════════════════════════════════════════════════════
#  Built-in catalogue (loaded from template_catalog and validated)
# ═══════════════════════════════════════════════════════════════════════════

BUILTIN_TEMPLATES: list[TemplateDefinition] = []
BUILTIN_INDEX: dict[str, TemplateDefinition] = {}
DUPLICATE_REPORT: list[tuple[str, list[str]]] = []


def _load_catalog() -> None:
    global BUILTIN_TEMPLATES, BUILTIN_INDEX, DUPLICATE_REPORT
    try:
        try:
            from .template_catalog import build_catalog
        except ImportError:
            from template_catalog import build_catalog
        templates, duplicates = build_catalog()
    except Exception as exc:  # pragma: no cover - defensive
        sys.stderr.write(f"[template_library] catalogue indisponible: {exc}\n")
        templates, duplicates = [], []
    BUILTIN_TEMPLATES = templates
    BUILTIN_INDEX = {t.id: t for t in templates}
    DUPLICATE_REPORT = duplicates


_load_catalog()


# ── catalogue access ───────────────────────────────────────────────────────
def get_builtin(tid: str) -> Optional[TemplateDefinition]:
    t = BUILTIN_INDEX.get(tid)
    return t.copy() if t else None


def builtin_categories() -> list[str]:
    used = []
    for t in BUILTIN_TEMPLATES:
        if t.category and t.category not in used:
            used.append(t.category)
    return used


def search_builtin(search: str = "", category: str = "Tous"
                   ) -> list[TemplateDefinition]:
    q = (search or "").strip().lower()
    out = []
    for t in BUILTIN_TEMPLATES:
        if category != "Tous" and t.category != category:
            continue
        if q:
            hay = (f"{t.name} {t.description} {t.category} {t.title} "
                   f"{t.type_label()}").lower()
            if q not in hay:
                continue
        out.append(t)
    return out


def catalog_stats() -> dict[str, Any]:
    """Small summary used by settings / diagnostics."""
    by_cat: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for t in BUILTIN_TEMPLATES:
        by_cat[t.category] = by_cat.get(t.category, 0) + 1
        by_type[t.type] = by_type.get(t.type, 0) + 1
    return {"total": len(BUILTIN_TEMPLATES), "by_category": by_cat,
            "by_type": by_type, "duplicates": len(DUPLICATE_REPORT)}


# ═══════════════════════════════════════════════════════════════════════════
#  TemplateDefinition -> workbook spec (consumed by exceldesigner.build_workbook)
# ═══════════════════════════════════════════════════════════════════════════

def template_to_spec(tpl: TemplateDefinition) -> dict[str, Any]:
    """Convert a TemplateDefinition into the sheet spec used by the app's
    existing Excel generator. The same object also drives every preview.

    Visible columns only: columns flagged ``hidden`` are excluded from the
    export exactly like the preview (they live on, untouched, until the
    user clears the "Afficher" flag again — no data is ever deleted).
    """
    fmt = tpl.formatting or {}
    disp = tpl.display or {}
    planning_layout = (planning_layout_from_template(tpl)
                       if tpl.type == "PLANNING" else None)
    chart = dict(fmt.get("chart") or {})
    chart.setdefault("type", "none")
    if chart.get("category_col"):
        chart["category_col"] = str(chart["category_col"])[0].upper()
    if chart.get("value_col"):
        chart["value_col"] = str(chart["value_col"])[0].upper()

    total = list(tpl.columns)
    visible = tpl.visible_columns()
    visible_idx = [i for i, c in enumerate(total) if not c.hidden]
    n = len(visible)

    include_sample = bool(disp.get("include_sample_data", True))
    rows = list(tpl.sample_rows) if include_sample else []
    if visible_idx != list(range(n)):
        # sample rows are keyed to the original column order
        filtered_rows = []
        for row in rows:
            filtered_rows.append([row[i] for i in visible_idx
                                  if isinstance(row, (list, tuple))
                                  and i < len(row)])
        rows = filtered_rows

    widths = [c.width for c in visible]
    if disp.get("auto_fit", True):
        widths = _auto_fit_widths(tpl, visible)

    sheet: dict[str, Any] = {
        "name": sanitize_sheet_name(tpl.name or tpl.title),
        "title": (planning_layout or {}).get("title") or tpl.title or tpl.name,
        "subtitle_text": (planning_layout or {}).get("period_text") or
                         tpl.subtitle or "",
        "headers": [c.name for c in visible],
        "column_widths": widths,
        "data_types": [c.dtype for c in visible],
        "dropdowns": tpl.dropdowns(),
        "sample_rows": max(8, min(60, len(rows) + 4)),
        "totals": bool(tpl.total_columns_count()),
        "total_columns": tpl.total_letters(),
        "total_label_merge": _label_merge_letter(n),
        "conditional": fmt.get("conditional", "none") or "none",
        "chart": chart,
        "notes": [f"Modèle « {tpl.name} » généré par ExcelDesigner PRO"],
        "template_type": tpl.type,
        # display options drive the sheet renderer *and* every preview
        "show_title": bool(disp.get("show_title", True)),
        "subtitle": bool(disp.get("show_subtitle", True)),
        "show_borders": bool(disp.get("show_borders", True)),
        "filters": bool(disp.get("enable_filters", True)),
        "auto_column_width": bool(disp.get("auto_fit", True)),
    }
    if rows:
        sheet["rows"] = rows
    # per-column alignment overrides ("", "left", "center", "right")
    if any(c.align for c in visible):
        sheet["column_aligns"] = [c.align for c in visible]
    # per-sheet styling overrides
    if fmt.get("title_fill"):
        sheet["title_fill"] = fmt["title_fill"]
    if fmt.get("title_color"):
        sheet["title_color"] = fmt["title_color"]
    if fmt.get("band_fill"):
        sheet["band_fill"] = fmt["band_fill"]
    if fmt.get("total_fill"):
        sheet["total_fill"] = fmt["total_fill"]
    if fmt.get("title_height"):
        sheet["title_height"] = int(fmt["title_height"])
    if fmt.get("header_height"):
        sheet["header_height"] = int(fmt["header_height"])
    # header style + value formats (defaults equal the classic behaviour)
    hdr_align = str(fmt.get("header_align", "") or "").lower()
    if hdr_align in ("left", "center", "right"):
        sheet["header_align"] = hdr_align
    sheet["header_bold"] = bool(fmt.get("header_bold", True))
    date_label = str(fmt.get("date_format", "") or "")
    number_label = str(fmt.get("number_format", "") or "")
    if date_label in DATE_FORMAT_CODES:
        sheet["date_format"] = DATE_FORMAT_CODES[date_label]
    if number_label in NUMBER_FORMAT_CODES:
        sheet["number_format"] = NUMBER_FORMAT_CODES[number_label]
    if planning_layout:
        sheet["layout"] = planning_layout
        sheet["planning"] = planning_layout
        sheet["show_title"] = True
        sheet["subtitle"] = True
        sheet["show_borders"] = True
        sheet["filters"] = False
    elif tpl.type in ("CARD", "DOCUMENT"):
        layout: dict[str, Any] = {
            "kind": tpl.type.lower(),
            "accent": fmt.get("accent", fmt.get("title_fill", "1F4E78")),
        }
        # CV templates: the sheet renderer switches to a dedicated A4-friendly
        # résumé layout, honouring the chosen professional variant.
        if kind_is_cv(tpl):
            layout["kind"] = "cv"
            layout["variant"] = str(fmt.get("cv_variant", "classic")).lower()
            layout["lang"] = cv_language(tpl)
            layout["sub_style"] = cv_sub_style(tpl)
        sheet["layout"] = layout
    elif tpl.type in ("REPORT", "DASHBOARD", "FORM", "PLANNING"):
        sheet["layout_accent"] = fmt.get("accent", "1F4E78")
    return {"workbook_title": (planning_layout or {}).get("title") or
            tpl.title or tpl.name, "sheets": [sheet]}


def _label_merge_letter(n_cols: int) -> str:
    """Totals label merges from column A up to just before the first total
    column when possible, else the middle column."""
    if n_cols <= 1:
        return ""
    return _col_letter(max(1, n_cols // 2))


def _auto_fit_widths(tpl: TemplateDefinition,
                     visible: list[TemplateColumn] | None = None) -> list[int]:
    """Simple content-aware width estimate (same method used by preview)."""
    cols = tpl.visible_columns() if visible is None else visible
    widths = []
    for i, c in enumerate(cols):
        longest = len(c.name)
        for row in tpl.sample_rows:
            if i < len(row):
                text = format_demo_value(row[i], c.dtype)
                longest = max(longest, len(text))
        widths.append(min(60, max(10, longest + 3)))
    return widths


# ═══════════════════════════════════════════════════════════════════════════
#  "Mes templates" persistence (private file, NOT admin_data.json records)
# ═══════════════════════════════════════════════════════════════════════════

def my_templates_path() -> Path:
    try:
        if getattr(sys, "frozen", False):
            here = Path(sys.executable).resolve().parent
        else:
            here = Path(__file__).resolve().parent
    except Exception:
        here = Path.cwd()
    return here / "my_templates.json"


class MyTemplatesStore:
    """Persist user-saved template definitions in my_templates.json.

    Kept completely separate from the admin_data.json record store so demo
    preview rows never mix with real application records.
    """

    def __init__(self, filepath: str | None = None):
        self.path = Path(filepath) if filepath else my_templates_path()

    def load(self) -> list[TemplateDefinition]:
        if not self.path.exists():
            return []
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            items = raw.get("templates") if isinstance(raw, dict) else raw
            if not isinstance(items, list):
                return []
            out = []
            for d in items:
                try:
                    t = TemplateDefinition.from_dict(d)
                    t.source = "custom"
                    out.append(t)
                except Exception:
                    continue
            return out
        except (OSError, ValueError):
            return []

    def save(self, templates: list[TemplateDefinition]) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"templates": [t.to_dict() for t in templates]}
            tmp = self.path.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
            return True
        except OSError:
            return False

    @staticmethod
    def next_id(existing: list[TemplateDefinition]) -> str:
        used = set()
        for t in existing:
            try:
                used.add(int(str(t.saved_id or t.id).split("-")[-1]))
            except (ValueError, IndexError):
                continue
        n = 1
        while n in used:
            n += 1
        return f"MY-{n:03d}"


def load_my_templates(filepath: str | None = None) -> list[TemplateDefinition]:
    return MyTemplatesStore(filepath).load()


def save_my_templates(templates: list[TemplateDefinition],
                      filepath: str | None = None) -> bool:
    return MyTemplatesStore(filepath).save(templates)
