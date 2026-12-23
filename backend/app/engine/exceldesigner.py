#!/usr/bin/env python3
"""
Excel Designer v1.0 — describe what you want, get a formatted .xlsx
====================================================================

Companion to Pro Web Scanner v2.0. Same console style, same local
Ollama integration.

Usage:
    python exceldesigner.py --ask "monthly budget tracker with categories and totals" -o budget.xlsx
    python exceldesigner.py --ask "inventory with stock alerts" --ai --ai-model llama3.1 -o inv.xlsx
    python exceldesigner.py --template budget -o budget.xlsx
    python exceldesigner.py --list-templates
    python exceldesigner.py                      # interactive mode (double-click friendly)

How it works:
    1. You describe the sheet in plain language (--ask "....").
    2. If --ai is given and Ollama is reachable, the model turns your
       description into a JSON workbook spec (sheets, columns, formulas,
       formatting, charts, validation).
    3. Otherwise a built-in heuristic planner detects the intent
       (budget / inventory / invoice / schedule / project / sales / ...)
       and builds the same spec locally. No internet needed.
    4. The spec is rendered with openpyxl: styled title + headers,
       frozen panes, autofilter, column widths, number formats, totals
       row with live formulas, conditional formatting, dropdown
       validation, and an optional chart.

Requires: pip install openpyxl requests
Optional: ollama serve + ollama pull llama3.1  (only for --ai)
"""

import argparse
import json
import re
import sys
from copy import copy
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.ssrf import SSRFError, safe_request

try:
    import openpyxl
    from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, DataBarRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.table import Table, TableStyleInfo
    from openpyxl.chart import BarChart, LineChart, PieChart, Reference
    from openpyxl.chart.axis import ChartLines
except ImportError:
    print("[!] openpyxl required: pip install openpyxl")
    sys.exit(1)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ─── Console theme (matches webscan.py) ───
ENABLE_COLOR = True

def _enable_vt_colors() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 0x0001 | 0x0002 | 0x0004)
    except Exception:
        pass

_enable_vt_colors()

def use_color() -> bool:
    try:
        return ENABLE_COLOR and bool(sys.stdout and sys.stdout.isatty())
    except Exception:
        return False

def C(text: str, code: str = "92") -> str:
    return f"\033[{code}m{text}\033[0m" if use_color() else text

GREEN, CYAN, RED, YELLOW, DIM, WHITE = "92", "96", "91", "93", "90", "97"

LOGO = r"""  _______  __   ___ _____  ______  _
 | ____\\ \/ / / ___|| ____|/ / _ \/ |
 |  _|   \  / | |   |  _| / / | | | |
 | |___  /  \ | |___| |__/ /| |_| | |
 |_____|/_/\_\ \____|_____/_/ \___/|_|  DESIGNER"""

def print_logo() -> None:
    print(C(LOGO, GREEN))
    print()

def print_box(title: str, subtitle: str = "", width: int = 62) -> None:
    inner = width - 2
    print(C("  +" + "-" * inner + "+", CYAN))
    for line in (title, subtitle):
        if line:
            print(C("  | " + line.ljust(inner - 2)[:inner - 2] + " |", GREEN))
    print(C("  +" + "-" * inner + "+", CYAN))
    print()


# ═══════════════════════════════════════════════════════════
#  Ollama client (same pattern as webscan.py)
# ═══════════════════════════════════════════════════════════

class OllamaClient:
    def __init__(self, base_url: str = "http://localhost:11434",
                 model: str = "llama3.1", timeout: int = 120,
                 is_production: bool = False):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.is_production = is_production

    def _request(self, method: str, path: str, json_body: Optional[dict] = None,
                 timeout: Optional[float] = None):
        url = f"{self.base_url}{path}"
        return safe_request(
            method, url, is_production=self.is_production,
            timeout=timeout if timeout is not None else self.timeout,
            json_body=json_body,
        )

    def check_connection(self) -> Tuple[bool, str]:
        try:
            resp = self._request("GET", "/api/tags", timeout=5)
            if resp.status_code != 200:
                return False, f"Ollama returned HTTP {resp.status_code}"
            models = [m.get("name", "") for m in resp.json().get("models", [])]
            if not models:
                return True, f"connected (no models — run `ollama pull {self.model}`)"
            if self.model not in models and not any(
                m.startswith(self.model.split(":")[0]) for m in models
            ):
                return True, f"connected but '{self.model}' not found. Available: {', '.join(models[:8])}"
            return True, f"connected (model '{self.model}' ready)"
        except Exception:
            return False, f"cannot reach Ollama at {self.base_url}"

    def generate(self, prompt: str, system: str = "",
                 temperature: float = 0.2, num_predict: int = 2000) -> str:
        payload: Dict[str, Any] = {
            "model": self.model, "prompt": prompt, "stream": False,
            "options": {"temperature": temperature, "num_predict": num_predict},
        }
        if system:
            payload["system"] = system
        resp = self._request("POST", "/api/generate", json_body=payload)
        resp.raise_for_status()
        return resp.json().get("response", "").strip()


AI_SYSTEM = (
    "You are an Excel workbook architect. You output ONLY valid JSON, no markdown, "
    "no commentary. Design clean, professional workbooks with real formulas, "
    "correct number formats, and practical columns."
)

AI_SPEC_INSTRUCTIONS = """Output a JSON workbook spec with this exact shape:
{
  "workbook_title": "short title",
  "sheets": [
    {
      "name": "SheetName (max 31 chars, no /\\\\?*:[])",
      "title": "Title shown in row 1",
      "headers": ["Col A", "Col B", "Col C"],
      "column_widths": [18, 22, 15],
      "data_types": ["text", "date", "currency", "number", "percent", "text"],
      "dropdowns": {"C": ["Option1", "Option2"]},
      "sample_rows": 12,
      "totals": true,
      "total_columns": ["C", "D"],
      "conditional": "alert_low_stock | over_budget | dates | none",
      "chart": {"type": "bar|line|pie|none", "title": "...", "category_col": "A", "value_col": "C"},
      "notes": ["one-line usage tip"]
    }
  ]
}
Rules:
- 1-3 sheets. First sheet is the main table. Optional 2nd sheet "Dashboard" or "Summary" is allowed.
- headers: 3-10 columns, concise Title Case.
- data_types length must equal headers length. Use currency for money, date for dates.
- dropdowns: key is column LETTER, value is list of 2-8 options. Only for status/category columns.
- sample_rows: 8-25 empty formatted rows for the user to fill.
- totals: true if money/number columns exist. total_columns are LETTERS to SUM.
- conditional: pick one preset that fits, else "none".
- chart: "none" unless the data clearly suits a bar/line/pie chart.
  For horizontal bars add "direction": "horizontal" (sets type=bar + barDir=bar).
- Respond with JSON ONLY.
"""


# ═══════════════════════════════════════════════════════════
#  Built-in templates (used by --template and fallback planner)
# ═══════════════════════════════════════════════════════════

def _spec(sheet: Dict[str, Any], title: str = "Workbook") -> Dict[str, Any]:
    return {"workbook_title": title, "sheets": [sheet]}

TEMPLATES: Dict[str, Dict[str, Any]] = {
    "budget": _spec({
        "name": "Budget", "title": "Monthly Budget Tracker",
        "headers": ["Date", "Category", "Description", "Planned", "Actual", "Difference", "Notes"],
        "column_widths": [13, 18, 30, 13, 13, 13, 22],
        "data_types": ["date", "text", "text", "currency", "currency", "currency", "text"],
        "dropdowns": {"B": ["Housing", "Food", "Transport", "Utilities", "Health", "Fun", "Savings", "Other"]},
        "sample_rows": 15, "totals": True, "total_columns": ["D", "E", "F"],
        "conditional": "over_budget", "chart": {"type": "pie", "title": "Actual by Category", "category_col": "B", "value_col": "E"},
        "notes": ["Fill Actual column; Difference = Planned - Actual auto-calculates."]
    }, "Monthly Budget Tracker"),
    "inventory": _spec({
        "name": "Inventory", "title": "Inventory Tracker",
        "headers": ["SKU", "Item", "Category", "Qty", "Reorder At", "Unit Price", "Stock Value", "Status"],
        "column_widths": [14, 28, 16, 10, 12, 12, 14, 14],
        "data_types": ["text", "text", "text", "number", "number", "currency", "currency", "text"],
        "dropdowns": {"C": ["Electronics", "Office", "Kitchen", "Tools", "Other"]},
        "sample_rows": 15, "totals": True, "total_columns": ["G"],
        "conditional": "alert_low_stock", "chart": {"type": "bar", "title": "Qty by Item", "category_col": "B", "value_col": "D"},
        "notes": ["Status auto-flags LOW when Qty <= Reorder At."]
    }, "Inventory Tracker"),
    "invoice": _spec({
        "name": "Invoice", "title": "Invoice",
        "headers": ["Item", "Description", "Qty", "Unit Price", "Line Total"],
        "column_widths": [22, 34, 10, 14, 15],
        "data_types": ["text", "text", "number", "currency", "currency"],
        "dropdowns": {}, "sample_rows": 10, "totals": True, "total_columns": ["E"],
        "conditional": "none", "chart": {"type": "none", "title": "", "category_col": "A", "value_col": "E"},
        "notes": ["Line Total = Qty * Unit Price. Add tax/shipping rows below the total."]
    }, "Invoice"),
    "schedule": _spec({
        "name": "Schedule", "title": "Weekly Schedule",
        "headers": ["Date", "Start", "End", "Task", "Owner", "Priority", "Status"],
        "column_widths": [13, 10, 10, 32, 16, 12, 14],
        "data_types": ["date", "text", "text", "text", "text", "text", "text"],
        "dropdowns": {"F": ["High", "Medium", "Low"], "G": ["Not started", "In progress", "Done", "Blocked"]},
        "sample_rows": 15, "totals": False, "total_columns": [],
        "conditional": "dates", "chart": {"type": "none", "title": "", "category_col": "D", "value_col": "D"},
        "notes": ["Use filters on Status / Priority for daily standups."]
    }, "Weekly Schedule"),
    "project": _spec({
        "name": "Tasks", "title": "Project Task Tracker",
        "headers": ["Task", "Owner", "Start", "Due", "Progress %", "Status", "Notes"],
        "column_widths": [30, 16, 13, 13, 12, 14, 26],
        "data_types": ["text", "text", "date", "date", "percent", "text", "text"],
        "dropdowns": {"F": ["Not started", "In progress", "Done", "Blocked"]},
        "sample_rows": 15, "totals": False, "total_columns": [],
        "conditional": "dates", "chart": {"type": "bar", "title": "Progress by Task", "category_col": "A", "value_col": "E"},
        "notes": ["Progress % is a real percent field with a data bar."]
    }, "Project Task Tracker"),
    "sales": _spec({
        "name": "Sales", "title": "Sales Tracker",
        "headers": ["Date", "Customer", "Product", "Qty", "Unit Price", "Total", "Salesperson"],
        "column_widths": [13, 22, 24, 10, 13, 14, 18],
        "data_types": ["date", "text", "text", "number", "currency", "currency", "text"],
        "dropdowns": {}, "sample_rows": 15, "totals": True, "total_columns": ["F"],
        "conditional": "none", "chart": {"type": "line", "title": "Sales over Time", "category_col": "A", "value_col": "F"},
        "notes": ["Total = Qty * Unit Price auto-calculates."]
    }, "Sales Tracker"),
    "contacts": _spec({
        "name": "Contacts", "title": "Contacts / CRM",
        "headers": ["Name", "Company", "Email", "Phone", "Stage", "Last Contact", "Next Action"],
        "column_widths": [22, 22, 28, 16, 14, 14, 28],
        "data_types": ["text", "text", "text", "text", "text", "date", "text"],
        "dropdowns": {"E": ["Lead", "Contacted", "Meeting", "Proposal", "Won", "Lost"]},
        "sample_rows": 15, "totals": False, "total_columns": [],
        "conditional": "dates", "chart": {"type": "none", "title": "", "category_col": "E", "value_col": "E"},
        "notes": ["Filter by Stage for pipeline review."]
    }, "Contacts / CRM"),
    "attendance": _spec({
        "name": "Attendance", "title": "Attendance Log",
        "headers": ["Date", "Name", "Present", "Hours", "Notes"],
        "column_widths": [13, 22, 12, 10, 30],
        "data_types": ["date", "text", "text", "number", "text"],
        "dropdowns": {"C": ["Yes", "No", "Late", "Excused"]},
        "sample_rows": 20, "totals": True, "total_columns": ["D"],
        "conditional": "dates", "chart": {"type": "none", "title": "", "category_col": "B", "value_col": "D"},
        "notes": ["Filter Present column to spot absences."]
    }, "Attendance Log"),
    "employes": _spec({
        "name": "Employés", "title": "LISTE DES EMPLOYÉS",
        "title_fill": "1F4E78", "title_color": "FFFFFF",
        "title_height": 30, "header_height": 25, "subtitle": False,
        "band_fill": "D9E1F2", "total_fill": "FFEB9C",
        "currency_format": "#,##0.00", "total_format": "#,##0.00",
        "headers": ["ID", "Nom", "Prénom", "CIN", "Fonction", "Service",
                    "Date d'embauche", "Téléphone", "Email", "Salaire", "Statut"],
        "column_widths": [8, 15, 15, 14, 18, 16, 18, 16, 30, 12, 10],
        "data_types": ["text", "text", "text", "text", "text", "text",
                       "date", "text", "text", "currency", "text"],
        "dropdowns": {"F": ["Informatique", "Finance", "RH", "Administration", "Commercial"],
                      "K": ["Actif", "Inactif", "Congé"]},
        "sample_rows": 15, "totals": True, "total_columns": ["J"],
        "total_label_merge": "I",
        "conditional": "statut_3",
        "chart": {"type": "bar", "direction": "horizontal", "title": "TOTAL",
                  "category_col": "A", "value_col": "J",
                  "anchor": "A21", "width": 25, "height": 12,
                  "bar_color": "5B9BD5", "legend": False, "gridlines": True,
                  "title_bold": True, "title_size": 14},
        "notes": ["Statut colors update automatically. TOTAL = SUM of Salaire."]
    }, "LISTE DES EMPLOYÉS"),
}

TEMPLATE_KEYWORDS = {
    "budget": ["budget", "expense", "spending", "finance", "money"],
    "inventory": ["inventory", "stock", "warehouse", "sku", "products list"],
    "invoice": ["invoice", "bill", "receipt", "quote"],
    "schedule": ["schedule", "calendar", "shift", "rota", "timetable", "weekly plan"],
    "project": ["project", "task", "todo", "to-do", "sprint", "kanban"],
    "sales": ["sales", "orders", "revenue", "customers orders"],
    "contacts": ["contact", "crm", "client list", "customer list", "address book"],
    "attendance": ["attendance", "presence", "timesheet", "hours log"],
    "employes": ["employe", "employés", "employee", "employees", "personnel", "staff",
                 "equipe", "équipe", "liste des employ", "salaire", "salaries"],
}


# ═══════════════════════════════════════════════════════════
#  Natural-language planner (fallback when --ai is off / fails)
# ═══════════════════════════════════════════════════════════

def _extract_columns(desc: str) -> Optional[List[str]]:
    """Look for explicit column lists: 'columns A, B, C' or 'with X, Y, Z'."""
    m = re.search(r"columns?\s*[:\-]?\s*(.+)", desc, re.IGNORECASE)
    if m:
        raw = re.split(r"[;\n]| and | & ", m.group(1))
        cols = []
        for part in re.split(r",", ",".join(raw)):
            c = part.strip().strip("'\"").title()
            c = re.sub(r"\s+", " ", c)
            if 1 < len(c) < 28 and len(cols) < 10:
                cols.append(c)
        if len(cols) >= 2:
            return cols[:10]
    m2 = re.search(r"with\s+([a-z0-9 ,&'\"/\-]{4,150})", desc, re.IGNORECASE)
    if m2 and "," in m2.group(1):
        cols = [c.strip().strip("'\"").title() for c in m2.group(1).split(",")]
        cols = [c for c in cols if 1 < len(c) < 28][:10]
        if len(cols) >= 3:
            return cols
    return None


def _detect_template(desc: str) -> Optional[str]:
    low = desc.lower()
    for name, kws in TEMPLATE_KEYWORDS.items():
        if any(k in low for k in kws):
            return name
    return None


def plan_from_text(desc: str, rows: int = 15) -> Dict[str, Any]:
    """Heuristic planner: template match -> explicit columns -> generic tracker."""
    desc = desc.strip()
    tpl = _detect_template(desc)
    if tpl:
        import copy as _copy
        spec = _copy.deepcopy(TEMPLATES[tpl])
        spec["sheets"][0]["sample_rows"] = max(8, min(rows, 30))
        return spec
    cols = _extract_columns(desc)
    if cols:
        n = len(cols)
        types = []
        for c in cols:
            cl = c.lower()
            if any(w in cl for w in ("date", "due", "start", "day")):
                types.append("date")
            elif any(w in cl for w in ("price", "cost", "amount", "total", "budget", "paid")):
                types.append("currency")
            elif any(w in cl for w in ("qty", "quantity", "count", "hours", "number", "%", "progress")):
                types.append("number")
            else:
                types.append("text")
        money_cols = [chr(65 + i) for i, t in enumerate(types) if t == "currency"]
        title = desc[:50].strip().title() or "Custom Tracker"
        return _spec({
            "name": "Sheet1", "title": title,
            "headers": cols, "column_widths": [20] * n,
            "data_types": types, "dropdowns": {},
            "sample_rows": max(8, min(rows, 30)),
            "totals": bool(money_cols), "total_columns": money_cols,
            "conditional": "none",
            "chart": {"type": "none", "title": "", "category_col": "A", "value_col": chr(65 + n - 1)},
            "notes": ["Tip: tell me column types (dates, money) for smarter formatting."]
        }, title)
    # generic tracker
    title = desc[:50].strip().title() or "Tracker"
    return _spec({
        "name": "Tracker", "title": title,
        "headers": ["Date", "Item", "Category", "Amount", "Status", "Notes"],
        "column_widths": [13, 28, 18, 14, 14, 30],
        "data_types": ["date", "text", "text", "currency", "text", "text"],
        "dropdowns": {"E": ["Open", "In progress", "Done"]},
        "sample_rows": max(8, min(rows, 30)),
        "totals": True, "total_columns": ["D"],
        "conditional": "none",
        "chart": {"type": "bar", "title": "Amount by Item", "category_col": "B", "value_col": "D"},
        "notes": [f"Built from: '{desc[:80]}'. Re-run with explicit columns for exact control."]
    }, title)


def plan_with_ai(desc: str, ollama: OllamaClient) -> Dict[str, Any]:
    prompt = f"DESCRIPTION: {desc}\n\n{AI_SPEC_INSTRUCTIONS}"
    raw = ollama.generate(prompt, system=AI_SYSTEM, temperature=0.2, num_predict=2000)
    # strip code fences if the model adds them
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        raise ValueError(f"AI did not return JSON: {raw[:200]}")
    spec = json.loads(m.group(0))
    if "sheets" not in spec or not spec["sheets"]:
        raise ValueError("AI spec missing sheets")
    return spec


# ═══════════════════════════════════════════════════════════
#  Renderer — spec -> openpyxl workbook
# ═══════════════════════════════════════════════════════════

THEMES = {
    "professional": {"header_fill": "1F4E78", "header_font": "FFFFFF",
                     "title_color": "1F4E78", "band1": "D9E2F3", "accent": "2E75B6"},
    "matrix": {"header_fill": "0A4A0A", "header_font": "9DFF9D",
               "title_color": "0A4A0A", "band1": "E2EFDA", "accent": "00B050"},
    "warm": {"header_fill": "7B3F00", "header_font": "FFFFFF",
             "title_color": "7B3F00", "band1": "FBE5D6", "accent": "ED7D31"},
}

NUMBER_FORMATS = {
    "currency": '#,##0.00 [$€-x-euro1]',
    "date": "YYYY-MM-DD",
    "number": '#,##0',
    "percent": '0%',
    "text": '@',
}

SMART_FORMULAS = {
    # (sheet_name_hint, header_combo) -> builder is handled generically below
}


def _col_letter(headers: List[str], name: str) -> Optional[str]:
    for i, h in enumerate(headers):
        if h.strip().lower() == name.strip().lower():
            return get_column_letter(i + 1)
    return None


def _render_sheet(wb: "openpyxl.Workbook", sheet: Dict[str, Any], theme: Dict[str, str]) -> None:
    name = re.sub(r"[/\\?*:\[\]]", "-", str(sheet.get("name", "Sheet1")))[:31] or "Sheet1"
    ws = wb.create_sheet(title=name)

    headers: List[str] = [str(h) for h in sheet.get("headers", [])]
    if not headers:
        raise ValueError(f"Sheet '{name}' has no headers")
    n = len(headers)
    widths = list(sheet.get("column_widths", [])) + [18] * n
    dtypes = list(sheet.get("data_types", [])) + ["text"] * n
    title = str(sheet.get("title", name))
    sample_rows: int = int(sheet.get("sample_rows", 12) or 12)
    sample_rows = max(4, min(sample_rows, 50))

    # Display-option flags. All default to the classic behaviour so existing
    # built-in templates render exactly as before when the keys are absent.
    show_title = sheet.get("show_title", True)
    show_subtitle = sheet.get("subtitle", True)
    show_borders = sheet.get("show_borders", True)
    show_filters = sheet.get("filters", True)
    auto_width = sheet.get("auto_column_width", False)

    header_fill = PatternFill("solid", fgColor=theme["header_fill"])
    header_font = Font(bold=sheet.get("header_bold", True),
                       color=theme["header_font"], size=11)
    header_align = str(sheet.get("header_align", "") or "")
    if header_align not in ("left", "center", "right"):
        header_align = "center"
    # Per-sheet overrides let exact-spec templates (e.g. "employes") match
    # their reference file down to fills, heights and number formats.
    title_font = Font(bold=True, color=sheet.get("title_color", theme["title_color"]), size=16)
    title_fill = None
    if sheet.get("title_fill"):
        title_fill = PatternFill("solid", fgColor=str(sheet["title_fill"]).lstrip("#"))
    thin = Side(style="thin", color="B0B0B0")
    border = Border(left=thin, right=thin, top=thin, bottom=thin) if show_borders else Border()
    band_fill = PatternFill("solid", fgColor=str(sheet.get("band_fill", theme["band1"])).lstrip("#"))
    currency_fmt = str(sheet.get("currency_format", NUMBER_FORMATS["currency"]))
    date_fmt = str(sheet.get("date_format", NUMBER_FORMATS["date"]))
    number_fmt = str(sheet.get("number_format", NUMBER_FORMATS["number"]))
    col_aligns = list(sheet.get("column_aligns", []) or [])
    total_fill_color = str(sheet.get("total_fill", "FFF2CC")).lstrip("#")
    total_fmt_default = str(sheet.get("total_format", ""))

    # Row 1: title, Row 2: subtitle/date, Row 3: headers, Row 4+: data
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    c = ws.cell(row=1, column=1, value=title if show_title else "")
    c.font = title_font
    if title_fill and show_title:
        c.fill = title_fill
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = float(sheet.get("title_height", 28) if show_title else 16)

    if show_subtitle:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
        sub_text = sheet.get("subtitle_text")
        if not sub_text:
            sub_text = (f"Generated {datetime.now().strftime('%Y-%m-%d')} — "
                        "fill the white rows; totals update automatically.")
        sub = ws.cell(row=2, column=1, value=sub_text)
        sub.font = Font(italic=True, color="808080", size=9)
        sub.alignment = Alignment(horizontal="left")
    # else: leave row 2 as an empty spacer (exact-spec templates like employes)

    for i, h in enumerate(headers, 1):
        cell = ws.cell(row=3, column=i, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal=header_align, vertical="center",
                                   wrap_text=True)
        cell.border = border
    ws.row_dimensions[3].height = float(sheet.get("header_height", 22))

    first_data, last_data = 4, 3 + sample_rows
    for r in range(first_data, last_data + 1):
        for col in range(1, n + 1):
            cell = ws.cell(row=r, column=col)
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            dt = dtypes[col - 1] if col - 1 < len(dtypes) else "text"
            if dt == "currency":
                cell.number_format = currency_fmt
            elif dt == "date":
                cell.number_format = date_fmt
            elif dt == "number":
                cell.number_format = number_fmt
            elif dt in NUMBER_FORMATS:
                cell.number_format = NUMBER_FORMATS[dt]
            if (r % 2 == 0):
                cell.fill = band_fill
        ws.row_dimensions[r].height = 18

    # Preset rows: templates like "employes" ship with real data to fill in.
    # Date strings "YYYY-MM-DD" in date columns become real dates so Excel
    # can sort/filter them. Email stays left-aligned, money right-aligned.
    preset = sheet.get("rows", []) or []
    if preset:
        from datetime import date as _date, datetime as _dt
        for j, row_vals in enumerate(preset):
            r = first_data + j
            if r > last_data:
                break
            for i, val in enumerate(row_vals[:n]):
                col = i + 1
                dt = dtypes[i] if i < len(dtypes) else "text"
                if dt == "date" and isinstance(val, str):
                    try:
                        val = _dt.strptime(val.strip(), "%Y-%m-%d").date()
                    except Exception:
                        pass
                cell = ws.cell(row=r, column=col, value=val)
                cell.border = border
                if dt == "currency":
                    cell.number_format = currency_fmt
                elif dt == "date":
                    cell.number_format = date_fmt
                elif dt == "number":
                    cell.number_format = number_fmt
                elif dt in NUMBER_FORMATS:
                    cell.number_format = NUMBER_FORMATS[dt]
                hdr_low = headers[i].strip().lower() if i < len(headers) else ""
                col_align = col_aligns[i] if i < len(col_aligns) else ""
                if col_align == "left":
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
                elif col_align == "right":
                    cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)
                elif col_align == "center":
                    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                elif hdr_low == "email":
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
                elif dt == "currency":
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Smart formulas for known layouts (Difference, Line Total, Total, Stock Value, Status)
    letters = {h: get_column_letter(i + 1) for i, h in enumerate(headers)}
    low = [h.lower() for h in headers]

    def set_formula(row: int, header: str, formula: str, fmt: Optional[str] = None):
        if header in letters:
            col = openpyxl.utils.column_index_from_string(letters[header])
            cell = ws.cell(row=row, column=col, value=formula)
            cell.border = border
            if fmt:
                cell.number_format = fmt

    for r in range(first_data, last_data + 1):
        pmap = {k.lower(): v for k, v in letters.items()}
        # Budget: Difference = Planned - Actual
        if "planned" in pmap and "actual" in pmap and "difference" in pmap:
            hdr = [h for h in headers if h.lower() == "difference"][0]
            set_formula(r, hdr,
                        f"={pmap['planned']}{r}-{pmap['actual']}{r}",
                        NUMBER_FORMATS["currency"])
        # Sales/Invoice: Total = Qty * Unit Price ; Line Total likewise
        if "qty" in pmap and "unit price" in pmap:
            for tgt in ("total", "line total"):
                if tgt in pmap:
                    hdr = [h for h in headers if h.lower() == tgt][0]
                    set_formula(r, hdr, f"={pmap['qty']}{r}*{pmap['unit price']}{r}",
                                NUMBER_FORMATS["currency"])
        # Inventory: Stock Value = Qty * Unit Price ; Status = IF(Qty<=Reorder,"LOW","OK")
        if "qty" in pmap and "unit price" in pmap and "stock value" in pmap:
            hdr = [h for h in headers if h.lower() == "stock value"][0]
            set_formula(r, hdr, f"={pmap['qty']}{r}*{pmap['unit price']}{r}",
                        NUMBER_FORMATS["currency"])
        if "qty" in pmap and "reorder at" in pmap and "status" in pmap:
            hdr = [h for h in headers if h.lower() == "status"][0]
            set_formula(r, hdr,
                        f'=IF({pmap["qty"]}{r}<={pmap["reorder at"]}{r},"LOW","OK")')

    # Totals row
    total_row = last_data + 1
    ws.cell(row=total_row, column=1, value="TOTAL").font = Font(bold=True, color=theme["title_color"], size=11)
    for col_letter in sheet.get("total_columns", []) or []:
        try:
            idx = openpyxl.utils.column_index_from_string(col_letter)
        except Exception:
            continue
        if 1 <= idx <= n:
            col = get_column_letter(idx)
            cell = ws.cell(row=total_row, column=idx, value=f"=SUM({col}{first_data}:{col}{last_data})")
            cell.font = Font(bold=True)
            cell.border = border
            cell.fill = PatternFill("solid", fgColor=total_fill_color)
            dt = dtypes[idx - 1] if idx - 1 < len(dtypes) else "text"
            if total_fmt_default:
                cell.number_format = total_fmt_default
            elif dt == "currency":
                cell.number_format = currency_fmt
            else:
                cell.number_format = NUMBER_FORMATS.get(dt, '#,##0.00')
    if sheet.get("totals"):
        ws.row_dimensions[total_row].height = 20
    # Optional merged TOTAL label (employes: A19:I19). Fills/borders the span.
    label_merge = str(sheet.get("total_label_merge", "") or "").strip()
    if label_merge:
        try:
            ws.merge_cells(start_row=total_row, start_column=1,
                           end_row=total_row,
                           end_column=openpyxl.utils.column_index_from_string(label_merge))
            lbl = ws.cell(row=total_row, column=1)
            lbl.alignment = Alignment(horizontal="center", vertical="center")
            for cc in range(1, openpyxl.utils.column_index_from_string(label_merge) + 1):
                c = ws.cell(row=total_row, column=cc)
                c.fill = PatternFill("solid", fgColor=total_fill_color)
                c.border = border
                if cc == 1:
                    c.value = "TOTAL"
                    c.font = Font(bold=True, size=11)
                    c.alignment = Alignment(horizontal="center", vertical="center")
        except Exception:
            pass
    # Any remaining total-row cells (e.g. K19 next to the J total) get the
    # same background + border so the row looks like one band.
    if sheet.get("totals"):
        try:
            for cc in range(1, n + 1):
                tc = ws.cell(row=total_row, column=cc)
                try:
                    _bg = (tc.fill.start_color.rgb or "00000000")[-6:]
                except Exception:
                    _bg = ""
                if _bg in ("", "000000"):
                    tc.fill = PatternFill("solid", fgColor=total_fill_color)
                    tc.border = border
        except Exception:
            pass

    # Dropdowns
    for col_letter, options in (sheet.get("dropdowns", {}) or {}).items():
        try:
            dv = DataValidation(type="list", formula1='"' + ",".join(map(str, options)) + '"',
                                allow_blank=True, showDropDown=False)
            dv.error = "Pick from the list"
            dv.prompt = "Choose a value"
            ws.add_data_validation(dv)
            dv.add(f"{col_letter}{first_data}:{col_letter}{last_data}")
        except Exception:
            pass

    # Conditional formatting presets
    cond = str(sheet.get("conditional", "none")).lower()
    try:
        if cond == "alert_low_stock" and "status" in [h.lower() for h in headers]:
            pmap = {k.lower(): v for k, v in letters.items()}
            col = pmap["status"]
            ws.conditional_formatting.add(f"{col}{first_data}:{col}{last_data}",
                CellIsRule(operator="equal", formula=['"LOW"'], fill=PatternFill("solid", fgColor="FFC7CE"),
                           font=Font(color="9C0006", bold=True)))
        elif cond == "over_budget" and "difference" in [h.lower() for h in headers]:
            pmap = {k.lower(): v for k, v in letters.items()}
            col = pmap["difference"]
            ws.conditional_formatting.add(f"{col}{first_data}:{col}{last_data}",
                CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor="FFC7CE"),
                           font=Font(color="9C0006", bold=True)))
            ws.conditional_formatting.add(f"{col}{first_data}:{col}{last_data}",
                CellIsRule(operator="greaterThan", formula=["0"], fill=PatternFill("solid", fgColor="C6EFCE"),
                           font=Font(color="006100")))
        elif cond == "statut_3":
            pmap = {k.lower(): v for k, v in letters.items()}
            stat_col = pmap.get("statut") or pmap.get("status") or pmap.get("statut ")
            if stat_col:
                rng = f"{stat_col}{first_data}:{stat_col}{last_data}"
                ws.conditional_formatting.add(rng,
                    CellIsRule(operator="equal", formula=['"Actif"'],
                               fill=PatternFill("solid", fgColor="C6EFCE"),
                               font=Font(color="006100")))
                ws.conditional_formatting.add(rng,
                    CellIsRule(operator="equal", formula=['"Inactif"'],
                               fill=PatternFill("solid", fgColor="FFC7CE"),
                               font=Font(color="9C0006")))
                ws.conditional_formatting.add(rng,
                    CellIsRule(operator="equal", formula=['"Congé"'],
                               fill=PatternFill("solid", fgColor="FFEB9C"),
                               font=Font(color="9C6500")))
        elif cond == "dates":
            for h in headers:
                if h.lower() in ("status", "priority"):
                    col = letters[h]
                    ws.conditional_formatting.add(f"{col}{first_data}:{col}{last_data}",
                        CellIsRule(operator="equal", formula=['"Done"'], fill=PatternFill("solid", fgColor="C6EFCE"),
                                   font=Font(color="006100", bold=True)))
                    ws.conditional_formatting.add(f"{col}{first_data}:{col}{last_data}",
                        CellIsRule(operator="equal", formula=['"Blocked"'], fill=PatternFill("solid", fgColor="FFC7CE"),
                                   font=Font(color="9C0006", bold=True)))
            # data bar on percent/number column
            for h in headers:
                if "%" in h or h.lower() in ("progress %", "hours", "amount"):
                    col = letters[h]
                    try:
                        ws.conditional_formatting.add(f"{col}{first_data}:{col}{last_data}",
                            DataBarRule(start_type="num", start_value=0, end_type="num", end_value=100,
                                        color=theme["accent"].replace("#", "")))
                    except Exception:
                        pass
                    break
    except Exception:
        pass

    # Table style, filter, freeze, widths, print
    if auto_width:
        # content-aware column widths (headers + preset rows)
        computed: List[float] = []
        for i in range(1, n + 1):
            longest = len(str(headers[i - 1]))
            for row in preset:
                if i - 1 < len(row):
                    val = row[i - 1]
                    if dtypes[i - 1] in ("currency", "number", "percent"):
                        val = str(val or "")
                    longest = max(longest, len(str(val)))
            computed.append(min(60.0, max(10.0, longest + 3)))
        for i in range(1, n + 1):
            ws.column_dimensions[get_column_letter(i)].width = computed[i - 1]
    else:
        for i in range(1, n + 1):
            w = widths[i - 1] if i - 1 < len(widths) else 18
            try:
                ws.column_dimensions[get_column_letter(i)].width = float(w)
            except Exception:
                ws.column_dimensions[get_column_letter(i)].width = 18
    ws.freeze_panes = "A4"
    if show_filters:
        ws.auto_filter.ref = f"A3:{get_column_letter(n)}{last_data}"
    ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_setup.orientation = "landscape"

    # Chart (bar supports horizontal via direction="horizontal": type=bar + barDir=bar)
    chart_cfg = sheet.get("chart", {}) or {}
    ctype = str(chart_cfg.get("type", "none")).lower()
    if ctype in ("bar", "line", "pie"):
        try:
            pmap = {k.lower(): v for k, v in letters.items()}
            cat_col = openpyxl.utils.column_index_from_string(pmap.get(str(chart_cfg.get("category_col", "A")).lower(), "A"))
            val_col = openpyxl.utils.column_index_from_string(pmap.get(str(chart_cfg.get("value_col", "B")).lower(), "B"))
        except Exception:
            cat_col, val_col = 1, min(2, n)
        chart = {"bar": BarChart, "line": LineChart, "pie": PieChart}[ctype]()
        if ctype == "bar":
            # Horizontal bars (employee salary chart) need type AND barDir = "bar".
            # Vertical columns use "col". Default keeps old templates vertical.
            direction = str(chart_cfg.get("direction", "vertical")).lower()
            if direction == "horizontal":
                chart.type = "bar"
                chart.barDir = "bar"
        chart.title = str(chart_cfg.get("title", "Chart"))
        chart.style = int(chart_cfg.get("style", 10) or 10)
        try:
            chart.width = float(chart_cfg.get("width", 15))
            chart.height = float(chart_cfg.get("height", 8))
        except Exception:
            chart.width, chart.height = 15, 8
        if chart_cfg.get("legend") is False:
            chart.legend = None
        # Values exclude the header row so preset totals stay clean;
        # categories always start at the first data row.
        data = Reference(ws, min_col=val_col, min_row=first_data, max_row=last_data)
        cats = Reference(ws, min_col=cat_col, min_row=first_data, max_row=last_data)
        try:
            chart.add_data(data, titles_from_data=False)
            chart.set_categories(cats)
        except Exception:
            pass
        bar_color = str(chart_cfg.get("bar_color", "") or "").lstrip("#")
        if bar_color and getattr(chart, "series", None):
            try:
                chart.series[0].graphicalProperties.solidFill = bar_color
                chart.series[0].graphicalProperties.line.solidFill = bar_color
            except Exception:
                pass
        if chart_cfg.get("gridlines"):
            try:
                chart.x_axis.majorGridlines = ChartLines()
            except Exception:
                pass
        if chart_cfg.get("title_bold") or chart_cfg.get("title_size"):
            try:
                from openpyxl.drawing.text import CharacterProperties
                sz = int(chart_cfg.get("title_size", 14) or 14) * 100
                run = chart.title.tx.rich.p[0].r[0]
                run.rPr = CharacterProperties(b=True, sz=sz)
            except Exception:
                pass
        anchor = str(chart_cfg.get("anchor", "") or "").strip() or f"{get_column_letter(min(n + 2, 12))}3"
        ws.add_chart(chart, anchor)

    # Notes box below totals
    notes = sheet.get("notes", []) or []
    if notes:
        nr = total_row + 2
        ws.cell(row=nr, column=1, value="Notes:").font = Font(bold=True, italic=True, color="808080")
        for j, note in enumerate(notes[:4], 1):
            ws.cell(row=nr + j, column=1, value=f"• {note}").font = Font(italic=True, color="808080", size=9)


def _lighten(hex_color: str, amount: float) -> str:
    """Blend a hex colour toward white. amount 0 = unchanged, 1 = white."""
    h = str(hex_color or "1F4E78").lstrip("#")
    if len(h) != 6:
        h = "1F4E78"
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        r, g, b = (31, 78, 120)
    amount = max(0.0, min(1.0, amount))
    r = int(r + (255 - r) * amount)
    g = int(g + (255 - g) * amount)
    b = int(b + (255 - b) * amount)
    return f"{r:02X}{g:02X}{b:02X}"


def _cv_skill_parts(line: str) -> Tuple[str, Optional[str], Optional[int]]:
    """Split a creative skill line ``"Python 90%"`` into (label, bar, pct)."""
    m = re.match(r"^(.*?)\s*(\d{1,3})\s*%\s*$", str(line).strip())
    if not m or not m.group(1).strip():
        return str(line).strip(), None, None
    pct = max(0, min(100, int(m.group(2))))
    filled = max(1, round(pct / 10)) if pct else 0
    bar = "▮" * filled + "·" * (10 - filled)
    return m.group(1).strip(), bar, pct


def _cv_est_height(text: str, chars_per_line: int, per_line: float = 13.5,
                   pad: float = 6.0) -> float:
    """Row height that keeps multi-line wrapped content visible (no clipping)."""
    body = str(text or "")
    if not body.strip():
        return 16.0
    lines = 0
    for line in body.split("\n"):
        ln = len(line)
        lines += max(1, -(-ln // max(1, int(chars_per_line or 40))))
    return min(400.0, lines * per_line + pad)


_CV_MODERN_SIDE_KEYS = ("compétence", "langue", "maîtrise", "contact",
                        "coordonnée", "skills", "languages", "proficiency")

_CV_STUDENT_SIDE_KEYS = ("coordonnée", "formation", "cursus", "compétence",
                         "langue", "activité", "student", "contact",
                         "education", "coursework", "extra", "skill",
                         "language")

_CV_TIMELINE_SIDE_KEYS = ("compétence", "langue", "maîtrise", "contact",
                          "coordonnée", "référence", "skill", "language",
                          "proficiency", "reference")


def _render_cv_sheet(ws: "openpyxl.worksheet.worksheet.Worksheet",
                     headers: List[str], first_row: List[Any],
                     variant: str, accent: str, lang: str = "fr") -> int:
    """Render one professional résumé sheet, A4 portrait, single page.

    ``headers`` are the section titles and ``first_row`` the section content
    (multi-line). The layout switches on the template's ``cv_variant``:
    *classic* (paragraph sections), *modern* / *student* (two-column),
    *creative* (colour bands + skill bars + photo frame), *minimal* (airy
    single column), *tech* (dark sidebar + skill bars + photo frame) and
    *academic* (formal centred header). ``lang`` ("fr"/"en"/"ar") sets text
    alignment; "ar" also mirrors the sheet right-to-left. Returns the next
    free row.
    """
    accent = str(accent or "1F4E78").lstrip("#")
    rtl = str(lang).lower().startswith("ar")
    if rtl:
        ws.sheet_view.rightToLeft = True
    accent_fill = PatternFill("solid", fgColor=accent)
    soft_fill = PatternFill("solid", fgColor=_lighten(accent, 0.88))
    pale_fill = PatternFill("solid", fgColor=_lighten(accent, 0.96))
    name_font = Font(bold=True, size=18, color=accent)
    role_font = Font(bold=True, size=11, color=accent)
    band_font = Font(bold=True, size=10, color="FFFFFF")
    body_font = Font(size=10, color="333333")
    mut_font = Font(size=10, color="666666")
    rule = Border(bottom=Side(style="medium", color=accent))
    light_rule = Border(bottom=Side(style="thin", color=_lighten(accent, 0.6)))

    heads = [str(h or "") for h in headers]
    vals = [str(v) if v is not None else "" for v in first_row]
    vals += [""] * max(0, len(heads) - len(vals))

    def put(row: int, col: int, value: Any, *, font: Optional[Font] = None,
            fill: Optional[PatternFill] = None, align: Optional[Alignment] = None,
            border: Optional[Border] = None) -> None:
        cell = ws.cell(row=row, column=col, value=value)
        if font:
            cell.font = font
        if fill:
            cell.fill = fill
        if align:
            cell.alignment = align
        if border:
            cell.border = border

    def merge(row: int, c1: int, c2: int) -> None:
        if c2 > c1:
            ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2)

    def set_h(row: int, h: float) -> None:
        ws.row_dimensions[row].height = min(409.0, max(12.0, h))

    horiz = "right" if rtl else "left"
    left = Alignment(horizontal=horiz, vertical="center", wrap_text=False)
    left_top = Alignment(horizontal=horiz, vertical="top", wrap_text=True)
    right = Alignment(horizontal="right", vertical="center", wrap_text=False)
    right_top = Alignment(horizontal="right", vertical="top", wrap_text=True)
    mid = Alignment(horizontal="center", vertical="center")
    variant = str(variant or "classic").lower()
    identity = vals[0] if vals else ""
    idl = [l for l in identity.split("\n")] if identity else []

    if variant == "modern":
        return _cv_modern(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                          pale_fill, body_font, mut_font, role_font, band_font,
                          rule, light_rule, put, merge, set_h,
                          left, left_top, mid)
    if variant == "student":
        return _cv_modern(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                          pale_fill, body_font, mut_font, role_font, band_font,
                          rule, light_rule, put, merge, set_h,
                          left, left_top, mid, side_keys=_CV_STUDENT_SIDE_KEYS)
    if variant == "creative":
        return _cv_creative(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                            pale_fill, name_font, role_font, band_font, body_font,
                            mut_font, rule, light_rule, put, merge, set_h,
                            left, left_top, mid)
    if variant == "minimal":
        return _cv_minimal(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                           pale_fill, name_font, role_font, band_font, body_font,
                           mut_font, rule, light_rule, put, merge, set_h,
                           left, left_top, right, right_top, mid)
    if variant == "tech":
        return _cv_tech(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                        pale_fill, name_font, role_font, band_font, body_font,
                        mut_font, rule, light_rule, put, merge, set_h,
                        left, left_top, right, right_top, mid)
    if variant == "academic":
        return _cv_academic(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                            pale_fill, name_font, role_font, band_font, body_font,
                            mut_font, rule, light_rule, put, merge, set_h,
                            left, left_top, right, right_top, mid)
    if variant == "timeline":
        return _cv_timeline(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                            pale_fill, name_font, role_font, band_font, body_font,
                            mut_font, rule, light_rule, put, merge, set_h,
                            left, left_top, right, right_top, mid)

    return _cv_classic(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                       pale_fill, name_font, role_font, band_font, body_font,
                       mut_font, rule, light_rule, put, merge, set_h,
                       left, left_top, right, right_top, mid)


def _cv_timeline(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                 pale_fill, name_font, role_font, band_font, body_font,
                 mut_font, rule, light_rule, put, merge, set_h,
                 left, left_top, right, right_top, mid):
    """Timeline CV: asymmetric sidebar (left) + vertical rail with ○ nodes.

    Work experience and education render as a horizontal timeline: a thin
    continuous rail runs down the middle column with a ○ node at the start of
    each entry. All other long sections stay in the main (right) column,
    sidebar keys (skills / languages / references / contact) go left.
    """
    ncols = 9
    widths = [34, 2, 4, 30, 28, 26, 24, 0, 0]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    cpl = int(sum(widths[:7]) * 1.05)

    r = 1
    merge(r, 1, 7)
    put(r, 1, idl[0] if idl else "CV", font=name_font, align=left, fill=pale_fill)
    set_h(r, 30)
    r += 1
    if len(idl) > 1:
        merge(r, 1, 7)
        put(r, 1, idl[1], font=role_font, align=left)
        set_h(r, 18)
        r += 1
    if len(idl) > 2:
        merge(r, 1, 7)
        put(r, 1, "\n".join(idl[2:]), font=mut_font, align=left_top)
        set_h(r, _cv_est_height("\n".join(idl[2:]), cpl))
        r += 1
    merge(r, 1, 7)
    put(r, 1, "", border=rule)
    set_h(r, 6)
    r += 1

    side_keys = _CV_TIMELINE_SIDE_KEYS
    sidebar: list[tuple[str, str]] = [("Coordonnées", "\n".join(idl[2:]))]
    main: list[tuple[str, str]] = []
    for i in range(1, len(heads)):
        sec, body = heads[i], vals[i]
        low = sec.lower()
        if any(k in low for k in side_keys):
            sidebar.append((sec, body))
        else:
            main.append((sec, body))

    heights: dict[int, float] = {}

    def note(row: int, h: float) -> None:
        heights[row] = max(heights.get(row, 0.0), h)

    def band(row: int, c1: int, c2: int, text: str, font) -> None:
        merge(row, c1, c2)
        put(row, c1, text.upper(), font=font, fill=soft_fill, align=left)
        note(row, 18)

    rs = start
    for sec, body in sidebar:
        if not (sec.strip() or body.strip()):
            continue
        band(rs, 1, 1, sec, Font(bold=True, size=9, color=accent))
        rs += 1
        merge(rs, 1, 1)
        put(rs, 1, body, font=body_font, align=left_top, fill=pale_fill,
            border=light_rule)
        note(rs, _cv_est_height(body, int(34 * 1.05)))
        rs += 2
    rs_end = rs

    # main column (columns 3..7) with timeline rail entries on the rail (col 2)
    rail_start: int | None = None
    rail_end: int | None = None
    rm = start
    for sec, body in main:
        if not (sec.strip() or body.strip()):
            continue
        low = sec.lower()
        is_timeline = any(k in low for k in ("expérien", "work", "experience",
                                             "formation", "education", "cursus",
                                             "parcours"))
        band(rm, 3, 7, sec, Font(bold=True, size=10, color="FFFFFF"))
        band_fill = None
        put(rm, 3, sec.upper(), font=Font(bold=True, size=10, color="FFFFFF"),
            fill=accent_fill, align=left)
        note(rm, 18)
        rm += 1
        if is_timeline:
            entries = [l for l in body.split("\n") if l.strip()]
            if rail_start is None:
                rail_start = rm
            for j, line in enumerate(entries):
                merge(rm, 3, 7)
                put(rm, 3, "  " + line, font=body_font, align=left_top,
                    fill=pale_fill, border=light_rule)
                note(rm, _cv_est_height(line, cpl))
                # ○ node on the rail column at the first row of each entry
                put(rm, 2, "○" if j == 0 else "", font=Font(bold=True,
                    size=10, color=accent), align=mid)
                set_h(rm, _cv_est_height(line, cpl))
                rm += 1
            rail_end = rm - 1
        else:
            merge(rm, 3, 7)
            put(rm, 3, body, font=body_font, align=left_top, fill=pale_fill,
                border=light_rule)
            note(rm, _cv_est_height(body, cpl))
            rm += 1
        rm += 1  # spacer
    rm_end = rm

    # draw the vertical rail line (col 2 right border) across the timeline span
    if rail_start is not None and rail_end is not None:
        for row in range(rail_start, rail_end + 1):
            cell = ws.cell(row=row, column=2)
            cell.border = Border(right=Side(style="thin", color=accent))

    last = max(rs_end, rm_end) - 1
    for row, h in heights.items():
        set_h(row, h)
    for row in range(start, last + 1):
        if row not in heights:
            set_h(row, 8)
    return last + 2


def _cv_classic(ws, heads, vals, idl, accent, accent_fill, soft_fill, pale_fill,
                name_font, role_font, band_font, body_font, mut_font, rule,
                light_rule, put, merge, set_h, left, left_top, right, right_top,
                mid):
    """Classic CV: single wide column of paragraph sections."""
    ncols = 4
    for i, w in enumerate([30, 28, 28, 24], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    cpl = int(sum([30, 28, 28, 24]) * 1.05)

    r = 1
    merge(r, 1, ncols)
    put(r, 1, idl[0] if idl else (heads and heads[0]) or "CV",
        font=name_font, align=left)
    set_h(r, 30)
    r += 1
    if len(idl) > 1:
        merge(r, 1, ncols)
        put(r, 1, idl[1], font=role_font, align=left)
        set_h(r, 18)
        r += 1
    if len(idl) > 2:
        merge(r, 1, ncols)
        put(r, 1, "\n".join(idl[2:]), font=mut_font, align=left_top)
        set_h(r, _cv_est_height("\n".join(idl[2:]), cpl))
        r += 1
    merge(r, 1, ncols)
    put(r, 1, "", border=rule)
    set_h(r, 6)
    r += 1

    for i in range(1, len(heads)):
        sec, body = heads[i], vals[i]
        if not (sec.strip() or body.strip()):
            continue
        merge(r, 1, ncols)
        put(r, 1, sec.upper(), font=band_font, fill=accent_fill, align=left)
        set_h(r, 20)
        r += 1
        merge(r, 1, ncols)
        put(r, 1, body, font=body_font, fill=pale_fill, align=left_top,
            border=light_rule)
        set_h(r, _cv_est_height(body, cpl))
        r += 2  # section + spacer
    return r


def _cv_minimal(ws, heads, vals, idl, accent, accent_fill, soft_fill, pale_fill,
                name_font, role_font, band_font, body_font, mut_font, rule,
                light_rule, put, merge, set_h, left, left_top, right, right_top,
                mid):
    """Minimalist CV: airy single column, hairline divider, no band fills."""
    widths = [34, 34, 34]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    cpl = int(sum(widths) * 1.05)

    r = 1
    merge(r, 1, 3)
    put(r, 1, "", border=Border(bottom=Side(style="medium", color=accent)))
    set_h(r, 6)
    r += 1
    merge(r, 1, 3)
    put(r, 1, idl[0] if idl else "CV",
        font=Font(bold=True, size=20, color=accent), align=left)
    set_h(r, 30)
    r += 1
    if len(idl) > 1:
        merge(r, 1, 3)
        put(r, 1, idl[1], font=Font(size=11, color="333333"), align=left)
        set_h(r, 18)
        r += 1
    if len(idl) > 2:
        merge(r, 1, 3)
        put(r, 1, "\n".join(idl[2:]), font=mut_font, align=left_top)
        set_h(r, _cv_est_height("\n".join(idl[2:]), cpl))
        r += 1

    for i in range(1, len(heads)):
        sec, body = heads[i], vals[i]
        if not (sec.strip() or body.strip()):
            continue
        r += 1
        merge(r, 1, 3)
        put(r, 1, sec.upper(), font=Font(bold=True, size=10, color=accent),
            align=left)
        set_h(r, 18)
        r += 1
        lines = [l for l in body.split("\n")]
        rated = [l for l in lines if _cv_skill_parts(l)[1]]
        if rated and len(rated) == len([l for l in lines if l.strip()]):
            for line in lines:
                if not line.strip():
                    continue
                label, bar, pct = _cv_skill_parts(line)
                merge(r, 1, 2)
                put(r, 1, label, font=body_font, align=left)
                put(r, 3, f"{bar} {pct}%",
                    font=Font(bold=True, size=9, color=accent),
                    align=Alignment(horizontal="right", vertical="center"))
                set_h(r, 16)
                r += 1
        else:
            merge(r, 1, 3)
            put(r, 1, body, font=body_font, align=left_top, border=light_rule)
            set_h(r, _cv_est_height(body, cpl) + 4)
            r += 1
        r += 1  # spacer
    return r


def _cv_academic(ws, heads, vals, idl, accent, accent_fill, soft_fill, pale_fill,
                 name_font, role_font, band_font, body_font, mut_font, rule,
                 light_rule, put, merge, set_h, left, left_top, right, right_top,
                 mid):
    """Academic CV: formal centred header, centred section titles on rules."""
    widths = [30, 28, 28, 24]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    cpl = int(sum(widths) * 1.05)

    r = 1
    merge(r, 1, 4)
    put(r, 1, "", border=Border(top=Side(style="medium", color=accent),
                                bottom=Side(style="medium", color=accent)))
    set_h(r, 8)
    r += 1
    merge(r, 1, 4)
    put(r, 1, idl[0] if idl else "CV",
        font=Font(bold=True, size=18, color="222222"), align=mid)
    set_h(r, 28)
    r += 1
    if len(idl) > 1:
        merge(r, 1, 4)
        put(r, 1, idl[1], font=Font(bold=True, size=11, color=accent),
            align=mid)
        set_h(r, 18)
        r += 1
    if len(idl) > 2:
        merge(r, 1, 4)
        put(r, 1, "\n".join(idl[2:]), font=mut_font, align=mid)
        set_h(r, _cv_est_height("\n".join(idl[2:]), cpl))
        r += 1
    merge(r, 1, 4)
    put(r, 1, "", border=rule)
    set_h(r, 6)
    r += 1

    for i in range(1, len(heads)):
        sec, body = heads[i], vals[i]
        if not (sec.strip() or body.strip()):
            continue
        merge(r, 1, 4)
        put(r, 1, sec.upper(), font=Font(bold=True, size=10, color=accent),
            align=mid)
        set_h(r, 18)
        r += 1
        merge(r, 1, 4)
        put(r, 1, "", border=light_rule)
        set_h(r, 4)
        r += 1
        merge(r, 1, 4)
        put(r, 1, body, font=body_font, fill=pale_fill, align=left_top)
        set_h(r, _cv_est_height(body, cpl))
        r += 2
    return r


def _cv_tech(ws, heads, vals, idl, accent, accent_fill, soft_fill, pale_fill,
             name_font, role_font, band_font, body_font, mut_font, rule,
             light_rule, put, merge, set_h, left, left_top, right, right_top,
             mid):
    """Tech CV: dark sidebar for contact/skills, photo frame, skill bars."""
    widths = [24, 2, 26, 26, 26, 26]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    side_cpl = int(24 * 1.05)
    main_cpl = int((26 + 26 + 26 + 26) * 1.05)
    white_font = Font(size=9, color="F1F5F9")
    dark_body = PatternFill("solid", fgColor=_lighten(accent, 0.82))
    photo_fill = PatternFill("solid", fgColor=_lighten(accent, 0.35))
    photo_box = Border(left=Side(style="medium", color="FFFFFF"),
                       right=Side(style="medium", color="FFFFFF"),
                       top=Side(style="medium", color="FFFFFF"),
                       bottom=Side(style="medium", color="FFFFFF"))

    r = 1
    merge(r, 1, 4)
    put(r, 1, idl[0] if idl else "CV",
        font=Font(bold=True, size=16, color="FFFFFF"),
        fill=accent_fill, align=left)
    put(r, 5, "PHOTO", font=Font(bold=True, size=8, color="FFFFFF"),
        fill=photo_fill, align=mid)
    ws.cell(row=r, column=5).border = photo_box
    ws.cell(row=r, column=6).border = photo_box
    set_h(r, 20)
    r += 1
    merge(r, 1, 4)
    put(r, 1, idl[1] if len(idl) > 1 else "",
        font=Font(bold=True, size=11, color="FFFFFF"),
        fill=accent_fill, align=left)
    put(r, 5, "", fill=photo_fill, align=mid)
    ws.cell(row=r, column=5).border = photo_box
    ws.cell(row=r, column=6).border = photo_box
    set_h(r, 18)
    r += 1
    merge(r, 1, 6)
    put(r, 1, "", border=rule)
    set_h(r, 6)
    r += 1

    side_keys = ("compétence", "langue", "maîtrise", "contact", "coordonnée",
                 "skill", "language", "proficiency", "tech")
    sidebar: list[tuple[str, str]] = [("Contact", "\n".join(idl[2:]))]
    main: list[tuple[str, str]] = []
    for i in range(1, len(heads)):
        sec, body = heads[i], vals[i]
        low = sec.lower()
        if any(k in low for k in side_keys):
            sidebar.append((sec, body))
        else:
            main.append((sec, body))

    start = r
    heights: dict[int, float] = {}

    def note(row, h):
        heights[row] = max(heights.get(row, 0.0), h)

    # sidebar (column A)
    rs = start
    for sec, body in sidebar:
        if not (sec.strip() or body.strip()):
            continue
        merge(rs, 1, 1)
        put(rs, 1, sec.upper(), font=Font(bold=True, size=9, color="FFFFFF"),
            fill=accent_fill, align=left)
        note(rs, 18)
        rs += 1
        merge(rs, 1, 1)
        put(rs, 1, body, font=white_font, fill=dark_body, align=left_top,
            border=light_rule)
        note(rs, _cv_est_height(body, side_cpl))
        rs += 2
    rs_end = rs

    # main column (columns D..G)
    rm = start
    for sec, body in main:
        if not (sec.strip() or body.strip()):
            continue
        merge(rm, 3, 6)
        put(rm, 3, sec.upper(), font=Font(bold=True, size=10, color="FFFFFF"),
            fill=accent_fill, align=left)
        note(rm, 18)
        rm += 1
        lines = [l for l in body.split("\n")]
        rated = [l for l in lines if _cv_skill_parts(l)[1]]
        if rated and len(rated) == len([l for l in lines if l.strip()]):
            for line in lines:
                if not line.strip():
                    continue
                label, bar, pct = _cv_skill_parts(line)
                merge(rm, 3, 4)
                put(rm, 3, label, font=body_font, fill=pale_fill, align=left)
                merge(rm, 5, 6)
                put(rm, 5, f"{bar} {pct}%",
                    font=Font(bold=True, size=9, color=accent),
                    fill=pale_fill, align=right)
                note(rm, 16)
                rm += 1
        else:
            merge(rm, 3, 6)
            put(rm, 3, body, font=body_font, fill=pale_fill, align=left_top,
                border=light_rule)
            note(rm, _cv_est_height(body, main_cpl))
            rm += 1
        rm += 1  # spacer
    rm_end = rm

    last = max(rs_end, rm_end) - 1
    for row in range(start, last + 1):
        cell = ws.cell(row=row, column=2)
        cell.fill = soft_fill
    for row, h in heights.items():
        set_h(row, h)
    for row in range(start, last + 1):
        if row not in heights:
            set_h(row, 8)
    return last + 2


def _cv_modern(ws, heads, vals, idl, accent, accent_fill, soft_fill, pale_fill,
               body_font, mut_font, role_font, band_font, rule, light_rule,
               put, merge, set_h, left, left_top, mid, side_keys=None):
    """Two-column CV: identity + contact/skills sidebar, long sections right."""
    widths = [26, 2, 30, 28, 26, 24]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    side_cpl = int(26 * 1.05)
    main_cpl = int((30 + 28 + 26 + 24) * 1.05)

    r = 1
    merge(r, 1, 6)
    put(r, 1, idl[0] if idl else "CV", font=Font(bold=True, size=16,
                                                  color="FFFFFF"),
        fill=accent_fill, align=left)
    set_h(r, 32)
    r += 1
    merge(r, 1, 6)
    sub = idl[1] if len(idl) > 1 else ""
    put(r, 1, sub, font=Font(bold=True, size=11, color="FFFFFF"),
        fill=accent_fill, align=left)
    set_h(r, 18)
    r += 1
    merge(r, 1, 6)
    put(r, 1, "", border=rule)
    set_h(r, 6)
    r += 1

    side_keys = side_keys or _CV_MODERN_SIDE_KEYS
    sidebar: list[tuple[str, str]] = [("Coordonnées", "\n".join(idl[2:]))]
    main: list[tuple[str, str]] = []
    for i in range(1, len(heads)):
        sec, body = heads[i], vals[i]
        low = sec.lower()
        if any(k in low for k in side_keys):
            sidebar.append((sec, body))
        else:
            main.append((sec, body))

    start = r
    heights: dict[int, float] = {}

    def note(row, h):
        heights[row] = max(heights.get(row, 0.0), h)

    def band(row, c1, c2, text, fill, font):
        merge(row, c1, c2)
        put(row, c1, text.upper(), font=font, fill=fill, align=left)
        note(row, 18)

    # sidebar (column A)
    rs = start
    for sec, body in sidebar:
        if not (sec.strip() or body.strip()):
            continue
        band(rs, 1, 1, sec, soft_fill, Font(bold=True, size=9, color=accent))
        rs += 1
        merge(rs, 1, 1)
        put(rs, 1, body, font=body_font, align=left_top, fill=pale_fill,
            border=light_rule)
        note(rs, _cv_est_height(body, side_cpl))
        rs += 2
    rs_end = rs

    # main column (columns D..G)
    rm = start
    for sec, body in main:
        if not (sec.strip() or body.strip()):
            continue
        band(rm, 3, 6, sec, accent_fill, Font(bold=True, size=10,
                                               color="FFFFFF"))
        rm += 1
        merge(rm, 3, 6)
        put(rm, 3, body, font=body_font, align=left_top, fill=pale_fill,
            border=light_rule)
        note(rm, _cv_est_height(body, main_cpl))
        rm += 2
    rm_end = rm

    last = max(rs_end, rm_end) - 1
    # gutter column keeps a soft divider between the two columns
    for row in range(start, last + 1):
        cell = ws.cell(row=row, column=2)
        cell.fill = soft_fill
    for row, h in heights.items():
        set_h(row, h)
    # spacer rows keep a minimum height
    for row in range(start, last + 1):
        if row not in heights:
            set_h(row, 8)
    return last + 2


def _cv_creative(ws, heads, vals, idl, accent, accent_fill, soft_fill,
                 pale_fill, name_font, role_font, band_font, body_font,
                 mut_font, rule, light_rule, put, merge, set_h, left,
                 left_top, mid):
    """Creative CV: colour bands + in-cell skill bars for rated skills."""
    widths = [26, 20, 18, 18, 16]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    cpl = int(sum(widths) * 1.05)

    r = 1
    photo_fill = PatternFill("solid", fgColor=_lighten(accent, 0.35))
    photo_box = Border(left=Side(style="medium", color="FFFFFF"),
                       right=Side(style="medium", color="FFFFFF"),
                       top=Side(style="medium", color="FFFFFF"),
                       bottom=Side(style="medium", color="FFFFFF"))
    merge(r, 1, 4)
    put(r, 1, idl[0] if idl else "CV", font=name_font,
        align=Alignment(horizontal="left", vertical="center"),
        border=rule)
    put(r, 5, "PHOTO", font=Font(bold=True, size=8, color="FFFFFF"),
        fill=photo_fill, align=Alignment(horizontal="center",
                                         vertical="center"))
    ws.cell(row=r, column=5).border = photo_box
    set_h(r, 32)
    r += 1
    if len(idl) > 1:
        merge(r, 1, 4)
        put(r, 1, "   ·   ".join(l for l in idl[1:] if l.strip()),
            font=mut_font, align=left_top)
        set_h(r, _cv_est_height("   ·   ".join(l for l in idl[1:] if l.strip()),
                                cpl))
        r += 1
    merge(r, 1, 5)
    put(r, 1, "", border=rule)
    set_h(r, 6)
    r += 1

    for i in range(1, len(heads)):
        sec, body = heads[i], vals[i]
        if not (sec.strip() or body.strip()):
            continue
        merge(r, 1, 5)
        put(r, 1, "  " + sec.upper(), font=band_font, fill=accent_fill,
            align=left)
        set_h(r, 20)
        r += 1
        lines = [l for l in body.split("\n")]
        rated = [l for l in lines if _cv_skill_parts(l)[1]]
        if rated and len(rated) == len([l for l in lines if l.strip()]):
            for line in lines:
                if not line.strip():
                    continue
                label, bar, pct = _cv_skill_parts(line)
                merge(r, 1, 3)
                put(r, 1, label, font=body_font, fill=pale_fill, align=left)
                merge(r, 4, 5)
                put(r, 4, f"{bar} {pct}%", font=Font(bold=True, size=10,
                                                     color=accent),
                    fill=pale_fill, align=Alignment(horizontal="right",
                                                    vertical="center"))
                set_h(r, 16)
                r += 1
            put(r - 1, 1, "", border=light_rule)
            put(r - 1, 4, "", border=light_rule)
        else:
            merge(r, 1, 5)
            put(r, 1, body, font=body_font, fill=pale_fill, align=left_top,
                border=light_rule)
            set_h(r, _cv_est_height(body, cpl))
            r += 1
        r += 1  # spacer
    return r


def _render_planning_sheet(ws: "openpyxl.worksheet.worksheet.Worksheet",
                           layout: Dict[str, Any], sheet: Dict[str, Any]) -> None:
    """Render the printed weekly planning sheet used by preview, XLSX and PDF."""
    days = [str(d) for d in (layout.get("days") or [])]
    slots = [str(s) for s in (layout.get("time_slots") or [])]
    if not days:
        days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"]
    if not slots:
        slots = ["08:15", "09:00", "09:45", "10:30", "11:15",
                 "12:30", "13:15", "14:00", "14:45", "15:30"]

    cells: Dict[Tuple[str, str], List[str]] = {}
    for item in layout.get("assignments") or []:
        if not isinstance(item, dict):
            continue
        day = str(item.get("day", "")).strip()
        slot = str(item.get("time") or item.get("slot") or "").strip()
        names = item.get("names") or item.get("name") or []
        if isinstance(names, str):
            names = [n for n in names.split("\n") if n.strip()]
        if day and slot:
            cells.setdefault((day.lower(), slot.lower()), []).extend(
                str(n).strip() for n in names if str(n).strip())

    ncols = len(days) + 1
    last_col = get_column_letter(ncols)
    last_row = 6 + len(slots)
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(
        fitToPage=True, autoPageBreaks=False)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = 9
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    from openpyxl.worksheet.page import PageMargins
    ws.page_margins = PageMargins(left=0.22, right=0.22, top=0.24, bottom=0.24,
                                  header=0.08, footer=0.08)
    ws.print_options.horizontalCentered = True
    ws.print_area = f"A1:{last_col}{last_row}"
    ws.oddHeader.center.text = ""
    ws.oddFooter.center.text = ""

    for col in range(1, ncols + 1):
        letter = get_column_letter(col)
        ws.column_dimensions[letter].width = 10 if col == 1 else 19
    ws.column_dimensions["A"].width = 10

    name = str(layout.get("person_name") or layout.get("name") or "")
    title = str(layout.get("title") or "Planning hebdomadaire")
    period = str(layout.get("period_text") or "")
    practitioner = str(layout.get("practitioner") or "")
    markers = [str(c).lstrip("#").upper() for c in (layout.get("markers") or [])]
    while len(markers) < 4:
        markers.append("9AA3AB")

    white = PatternFill("solid", fgColor="FFFFFF")
    header_fill = PatternFill("solid", fgColor="E6E8EB")
    body_font = Font(name="Arial", size=8, color="222222")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    grid_side = Side(style="thin", color="C9CDD2")
    grid = Border(left=grid_side, right=grid_side, top=grid_side, bottom=grid_side)
    outer_side = Side(style="thin", color="9FA5AC")
    outer = Border(left=outer_side, right=outer_side, top=outer_side, bottom=outer_side)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    name_cell = ws.cell(row=1, column=1, value=name)
    name_cell.font = Font(name="Arial", size=18, bold=True, color="1F1F1F")
    name_cell.fill = white
    name_cell.alignment = center
    name_cell.border = outer
    ws.row_dimensions[1].height = 62
    for col in range(1, ncols + 1):
        ws.cell(row=1, column=col).fill = white
    ws.row_dimensions[2].height = 5
    for idx, col in enumerate((1, 2, max(1, ncols - 1), ncols)):
        cell = ws.cell(row=2, column=col, value="●")
        cell.font = Font(name="Arial", size=6, color=markers[idx % len(markers)])
        cell.alignment = center
        cell.fill = white

    header_rows = (
        (3, title, Font(name="Arial", size=12, bold=True, color="1F1F1F"), 22),
        (4, period, Font(name="Arial", size=9, color="333333"), 18),
        (5, f"Praticien: {practitioner}" if practitioner else "",
         Font(name="Arial", size=9, color="333333"), 18),
    )
    for row, value, font, height in header_rows:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
        cell = ws.cell(row=row, column=1, value=value)
        cell.font = font
        cell.fill = white
        cell.alignment = center
        ws.row_dimensions[row].height = height
        for col in range(1, ncols + 1):
            ws.cell(row=row, column=col).fill = white

    for col, day in enumerate(days, 2):
        cell = ws.cell(row=6, column=col, value=day)
        cell.font = Font(name="Arial", size=9, bold=True, color="222222")
        cell.fill = header_fill
        cell.alignment = center
        cell.border = grid
    head = ws.cell(row=6, column=1, value="")
    head.font = body_font
    head.fill = header_fill
    head.alignment = center
    head.border = grid
    ws.row_dimensions[6].height = 30

    for ri, slot in enumerate(slots, 7):
        time_cell = ws.cell(row=ri, column=1, value=slot)
        time_cell.font = body_font
        time_cell.fill = white
        time_cell.alignment = center
        time_cell.border = grid
        max_lines = 1
        for ci, day in enumerate(days, 2):
            names = cells.get((str(day).lower(), str(slot).lower()), [])
            text = "\n".join(str(n).strip() for n in names if str(n).strip())
            max_lines = max(max_lines, len(text.splitlines()) if text else 1)
            cell = ws.cell(row=ri, column=ci, value=text)
            cell.font = body_font
            cell.fill = white
            cell.alignment = center
            cell.border = grid
        ws.row_dimensions[ri].height = min(52, max(36, 20 + (max_lines - 1) * 11))

    ws.freeze_panes = f"B7"
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def _render_layout_sheet(wb: "openpyxl.Workbook", sheet: Dict[str, Any],
                         theme: Dict[str, str]) -> None:
    """Render non-tabular templates (business cards, CV, letters, contracts).

    These sheets use the same TemplateDefinition as every other template but
    are presented as a designed block instead of a data grid: a coloured
    banner, then the sample-row values laid out as labelled fields.
    """
    name = re.sub(r"[/\\?*:\[\]]", "-", str(sheet.get("name", "Sheet")))[:31] or "Sheet"
    ws = wb.create_sheet(title=name)

    layout = sheet.get("layout", {}) or {}
    kind = str(layout.get("kind", "document")).lower()
    accent = str(layout.get("accent") or sheet.get("layout_accent")
                 or theme["accent"]).lstrip("#")
    title = str(sheet.get("title", name))
    subtitle = str(sheet.get("subtitle_text", "") or "")
    headers = [str(h) for h in sheet.get("headers", [])]
    dtypes = [str(d) for d in sheet.get("data_types", [])]
    rows = list(sheet.get("rows", []) or [])
    first_row = list(rows[0]) if rows else []

    accent_fill = PatternFill("solid", fgColor=accent)
    accent_soft = PatternFill("solid", fgColor=_lighten(accent, 0.86))
    accent_font = Font(bold=True, color=accent)
    band_font = Font(bold=True, color="FFFFFF", size=12)
    title_font = Font(bold=True, color=accent, size=16)
    label_font = Font(bold=True, color=accent, size=10)
    value_font = Font(color="333333", size=10)
    sub_font = Font(italic=True, color="808080", size=9)
    thin = Side(style="thin", color=_lighten(accent, 0.55))
    box = Border(left=thin, right=thin, top=thin, bottom=thin)

    def put(row: int, col: int, value: Any, *, font: Optional[Font] = None,
            fill: Optional[PatternFill] = None, align: Optional[Alignment] = None,
            border: Optional[Border] = None) -> None:
        cell = ws.cell(row=row, column=col, value=value)
        if font:
            cell.font = font
        if fill:
            cell.fill = fill
        if align:
            cell.alignment = align
        if border:
            cell.border = border

    def merge(row: int, c1: int, c2: int) -> None:
        if c2 > c1:
            ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2)

    if kind == "planning":
        _render_planning_sheet(ws, layout, sheet)
        return

    if kind == "card":
        ncols = 4
        widths = [14, 22, 22, 22]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w

        merge(1, 1, ncols)
        put(1, 1, title.upper(), font=band_font, fill=accent_fill,
            align=Alignment(horizontal="center", vertical="center"))
        ws.row_dimensions[1].height = 28

        merge(2, 1, ncols)
        put(2, 1, subtitle, font=sub_font,
            align=Alignment(horizontal="center", vertical="center"))
        ws.row_dimensions[2].height = 16
        ws.row_dimensions[3].height = 6

        r = 4
        values = list(first_row) + [""] * max(0, len(headers) - len(first_row))
        if headers:
            merge(r, 1, ncols)
            put(r, 1, values[0], font=Font(bold=True, color=accent, size=16),
                align=Alignment(horizontal="left", vertical="center"))
            ws.row_dimensions[r].height = 24
            r += 1
        if len(headers) >= 2:
            merge(r, 1, ncols)
            put(r, 1, values[1], font=Font(italic=True, color="555555", size=11),
                align=Alignment(horizontal="left", vertical="center"))
            ws.row_dimensions[r].height = 18
            r += 1
        for i in range(2, len(headers)):
            put(r, 1, headers[i], font=label_font,
                align=Alignment(horizontal="left", vertical="center"))
            merge(r, 2, ncols)
            put(r, 2, values[i], font=value_font,
                align=Alignment(horizontal="left", vertical="center"))
            ws.row_dimensions[r].height = 17
            r += 1
        last = max(1, r - 1)
        for rr in range(1, last + 1):
            for cc in range(1, ncols + 1):
                ws.cell(row=rr, column=cc).border = box
    elif kind == "cv":
        variant = str(layout.get("variant", "classic")).lower()
        r = _render_cv_sheet(ws, headers, first_row, variant, accent,
                             lang=str(layout.get("lang", "fr")))
        ncols = 0  # CV sheets never render the generic notes block
    else:  # document
        ncols = 3
        for i, w in enumerate([22, 46, 20], 1):
            ws.column_dimensions[get_column_letter(i)].width = w

        merge(1, 1, ncols)
        put(1, 1, title, font=title_font,
            align=Alignment(horizontal="left", vertical="center"))
        ws.row_dimensions[1].height = 30

        merge(2, 1, ncols)
        put(2, 1, subtitle, font=sub_font,
            align=Alignment(horizontal="left", vertical="center"))
        ws.row_dimensions[2].height = 16

        merge(3, 1, ncols)
        ws.cell(row=3, column=1).border = Border(bottom=Side(style="medium", color=accent))
        ws.row_dimensions[3].height = 6

        r = 4
        if rows:
            for row_vals in rows:
                vals = [str(v) if v is not None else "" for v in row_vals]
                if dtypes and dtypes[0] == "number" and len(vals) > 1:
                    label, body = vals[1], vals[2:]
                else:
                    label, body = (vals[0] if vals else ""), vals[1:]
                merge(r, 1, ncols)
                put(r, 1, label, font=Font(bold=True, color="FFFFFF", size=11),
                    fill=accent_fill,
                    align=Alignment(horizontal="left", vertical="center"))
                ws.row_dimensions[r].height = 20
                r += 1
                merge(r, 1, ncols)
                put(r, 1, "  ".join(b for b in body if b), font=value_font,
                    fill=accent_soft,
                    align=Alignment(horizontal="left", vertical="top", wrap_text=True))
                ws.row_dimensions[r].height = 30
                r += 1
                r += 1  # spacer
        else:
            for i, h in enumerate(headers):
                put(r, 1, h, font=label_font,
                    align=Alignment(horizontal="left", vertical="center"))
                merge(r, 2, ncols)
                put(r, 2, first_row[i] if i < len(first_row) else "", font=value_font,
                    align=Alignment(horizontal="left", vertical="center"))
                ws.row_dimensions[r].height = 18
                r += 1

    notes = sheet.get("notes", []) or []
    if notes and kind != "cv":
        r += 1
        for note in notes[:3]:
            merge(r, 1, ncols)
            put(r, 1, f"• {note}", font=Font(italic=True, color="808080", size=9))
            r += 1

    ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.orientation = "portrait"
    if kind == "cv":
        # single-page A4 résumé: no gridlines, tight margins, one page only
        ws.page_setup.fitToHeight = 1
        ws.page_setup.paperSize = 9  # A4
        ws.sheet_view.showGridLines = False
        from openpyxl.worksheet.page import PageMargins
        ws.page_margins = PageMargins(left=0.35, right=0.35, top=0.4,
                                      bottom=0.4, header=0.2, footer=0.2)
        ws.print_options.horizontalCentered = True
        ws.oddFooter.center.text = ""
        ws.oddHeader.center.text = ""
    else:
        ws.page_setup.fitToHeight = 0


def build_workbook(spec: Dict[str, Any], theme_name: str = "professional") -> "openpyxl.Workbook":
    theme = THEMES.get(theme_name, THEMES["professional"])
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sheet in spec.get("sheets", []):
        if sheet.get("layout"):
            _render_layout_sheet(wb, sheet, theme)
        else:
            _render_sheet(wb, sheet, theme)
    # Summary sheet if more than one data sheet? keep as-is; ensure at least one sheet
    if not wb.sheetnames:
        raise ValueError("Spec produced no sheets")
    wb.properties.creator = "Excel Designer v1.0"
    wb.properties.title = str(spec.get("workbook_title", "Workbook"))
    return wb


# ═══════════════════════════════════════════════════════════
#  CLI
# ═══════════════════════════════════════════════════════════

def _preview_spec(spec: Dict[str, Any]) -> None:
    print(C("\n  ─── PLAN ───", CYAN))
    print(C(f"  Workbook: {spec.get('workbook_title', '?')}", WHITE))
    for s in spec.get("sheets", []):
        print(C(f"  Sheet '{s.get('name')}': {len(s.get('headers', []))} cols x {s.get('sample_rows', 0)} rows", GREEN))
        print(C(f"    {' | '.join(s.get('headers', []))}", DIM))
        if s.get("chart", {}).get("type", "none") != "none":
            print(C(f"    Chart: {s['chart'].get('type')} — {s['chart'].get('title')}", DIM))


def _run_interactive(args: argparse.Namespace) -> None:
    print()
    print_logo()
    print_box("D E S C R I B E   &   B U I L D", "TYPE WHAT YOU WANT — GET A FORMATTED XLSX")
    print("  Examples:")
    print("    monthly budget tracker with categories and totals")
    print("    inventory with stock alerts and a bar chart")
    print("    invoice with qty, unit price and line totals")
    print("  Press Enter on an empty line to exit.\n")
    ollama = OllamaClient(base_url=args.ai_url, model=args.ai_model, timeout=args.ai_timeout)
    while True:
        try:
            desc = input(C("  describe > ", WHITE)).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not desc:
            print("[*] Bye.")
            return
        if desc.lower() in ("templates", "list"):
            print("  Templates: " + ", ".join(sorted(TEMPLATES)))
            continue
        out = input("  output file [design.xlsx]: ").strip() or "design.xlsx"
        _build_once(desc, out, args, ollama)


def _build_once(desc: str, out: str, args: argparse.Namespace, ollama: Optional[OllamaClient] = None) -> None:
    t = desc.lower()
    # template shortcut: "use budget template" / "--template budget"
    spec: Optional[Dict[str, Any]] = None
    used_ai = False

    if args.template:
        import copy as _copy
        spec = _copy.deepcopy(TEMPLATES[args.template])
        print(C(f"  [*] Using built-in template '{args.template}'", GREEN))
    elif args.ai:
        oc = ollama or OllamaClient(base_url=args.ai_url, model=args.ai_model, timeout=args.ai_timeout)
        ok, msg = oc.check_connection()
        print(C(f"  [AI] ▸ {msg}", GREEN if ok else YELLOW))
        if ok:
            try:
                print(C(f"  [AI] ▸ planning with {oc.model}...", CYAN))
                spec = plan_with_ai(desc, oc)
                used_ai = True
                print(C("  [AI] ▸ plan ready", GREEN))
            except Exception as e:
                print(C(f"  [AI] ▸ planning failed ({e}), falling back to local planner", YELLOW))
        else:
            print(C("  [*] Ollama unreachable — using local planner (no internet needed)", YELLOW))

    if spec is None:
        # local heuristic planner
        if t.startswith("template:"):
            name = t.split(":", 1)[1].strip()
            if name in TEMPLATES:
                import copy as _copy
                spec = _copy.deepcopy(TEMPLATES[name])
            else:
                print(f"[!] Unknown template '{name}'. Available: {', '.join(sorted(TEMPLATES))}")
                return
        else:
            spec = plan_from_text(desc, rows=args.rows)

    _preview_spec(spec)
    try:
        wb = build_workbook(spec, theme_name=args.theme)
    except Exception as e:
        print(f"[!] Build failed: {e}")
        return

    out_path = Path(out)
    if out_path.suffix.lower() != ".xlsx":
        out_path = out_path.with_suffix(".xlsx")
    try:
        wb.save(out_path)
    except Exception as e:
        print(f"[!] Could not save '{out_path}': {e}")
        return
    engine = "AI + openpyxl" if used_ai else "local planner + openpyxl"
    print(C(f"\n  [OK] Saved '{out_path}' ({engine})", GREEN))
    print(f"  Sheets: {', '.join(wb.sheetnames)}  |  Open it in Excel and start typing.\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="exceldesigner",
        description="Excel Designer v1.0 — describe what you want, get a formatted .xlsx",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n"
               '  python exceldesigner.py --ask "monthly budget tracker" -o budget.xlsx\n'
               '  python exceldesigner.py --ask "inventory with alerts" --ai -o inv.xlsx\n'
               '  python exceldesigner.py --template invoice -o invoice.xlsx',
    )
    parser.add_argument("--ask", metavar="TEXT", help="Plain-language description of the workbook you want")
    parser.add_argument("-o", "--output", default="design.xlsx", help="Output .xlsx file (default: design.xlsx)")
    parser.add_argument("--template", choices=sorted(TEMPLATES), help="Skip the description, use a built-in template")
    parser.add_argument("--list-templates", action="store_true", help="List built-in templates and exit")
    parser.add_argument("--ai", action="store_true", help="Use local Ollama model to plan the workbook")
    parser.add_argument("--ai-model", default="llama3.1", help="Ollama model (default: llama3.1)")
    parser.add_argument("--ai-url", default="http://localhost:11434", help="Ollama base URL")
    parser.add_argument("--ai-timeout", type=int, default=120, help="Ollama timeout seconds")
    parser.add_argument("--ai-check", action="store_true", help="Check Ollama connectivity and exit")
    parser.add_argument("--theme", choices=sorted(THEMES), default="professional", help="Color theme")
    parser.add_argument("--rows", type=int, default=15, help="Empty formatted rows (8-30, default: 15)")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI colors")

    args = parser.parse_args()
    global ENABLE_COLOR
    if args.no_color:
        ENABLE_COLOR = False

    if args.list_templates:
        print("Built-in templates:")
        for name in sorted(TEMPLATES):
            s = TEMPLATES[name]["sheets"][0]
            print(f"  - {name:12s} {s['title']}  ({' | '.join(s['headers'][:4])} ...)")
        return

    if args.ai_check:
        oc = OllamaClient(base_url=args.ai_url, model=args.ai_model, timeout=args.ai_timeout)
        ok, msg = oc.check_connection()
        print(f"[{'OK' if ok else 'FAIL'}] Ollama @ {args.ai_url}: {msg}")
        sys.exit(0 if ok else 1)

    if not args.ask and not args.template:
        _run_interactive(args)
        if sys.platform == "win32" and sys.stdout.isatty():
            try:
                input("Press Enter to exit...")
            except (EOFError, KeyboardInterrupt):
                pass
        return

    _build_once(args.ask or f"template:{args.template}", args.output, args)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[*] Interrupted.")
        sys.exit(130)
