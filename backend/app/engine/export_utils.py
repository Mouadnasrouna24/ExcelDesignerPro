#!/usr/bin/env python3
"""Export utilities — turn stored records into real Excel (.xlsx) and
professional PDF (.pdf) documents.

Excel uses the already-installed openpyxl library; PDF uses reportlab.
Both exporters style the output like a business document (title, header
band, data rows, totals row) and both return the file path they wrote.
"""
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    openpyxl = None

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as pdfcanvas
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
except ImportError:
    pdfcanvas = None

try:
    from .data_store import ENTITY_META, ENTITY_TYPES
    from .template_library import PLANNING_STYLE, planning_geometry
except ImportError:
    from data_store import ENTITY_META, ENTITY_TYPES
    from template_library import PLANNING_STYLE, planning_geometry

DARK_NAVY = "1F4E78"
LIGHT_BLUE = "D9E1F2"
YELLOW_TOTAL = "FFEB9C"
GREEN_FILL = "C6EFCE"
RED_FILL = "FFC7CE"
ORANGE_FILL = "FFEB9C"


# ── shared formatting helpers ─────────────────────────────────────────────
def _rl(hex_color: str):
    """reportlab's HexColor needs a '#' prefix; openpyxl does not."""
    s = str(hex_color).lstrip("#")
    return colors.HexColor("#" + s)


def _fmt_montant(v: Any) -> str:
    try:
        return f"{float(v or 0.0):,.2f}"
    except (TypeError, ValueError):
        return "0.00"


def _default_filename(entity: str, ext: str) -> str:
    meta = ENTITY_META.get(entity, {"label": "Data", "prefix": "REC"})
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{meta['label'].replace(' ', '')}_{stamp}.{ext}"


# ── Excel export ──────────────────────────────────────────────────────────
def export_records_excel(records: list[dict[str, Any]], filepath: str,
                         entity: str = "template",
                         app_title: str = "Application") -> str:
    """Write the records into a formatted .xlsx workbook and return path."""
    if openpyxl is None:
        raise RuntimeError("openpyxl is not installed — cannot export Excel")

    p = Path(filepath)
    if p.suffix.lower() != ".xlsx":
        p = p.with_suffix(".xlsx")
    p.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = ENTITY_META.get(entity, {}).get("label", "Données")

    meta = ENTITY_META.get(entity, {})
    title = str(meta.get("page_title") or entity.title())
    subtitle = f"Exporté le {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} — {app_title}"

    headers = ["ID", "Nom", "Catégorie", "Description", "Date",
               "Montant", "Statut"]
    widths = [12, 28, 18, 46, 13, 15, 12]

    thin = Side(style="thin", color="9AA5B1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    title_fill = PatternFill("solid", fgColor=DARK_NAVY)

    # Title row
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    tc = ws["A1"]
    tc.value = f"{title.upper()}"
    tc.font = Font(bold=True, size=15, color="FFFFFF")
    tc.fill = title_fill
    tc.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    # Subtitle row
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(headers))
    sc = ws["A2"]
    sc.value = subtitle
    sc.font = Font(italic=True, size=9, color="808080")
    sc.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[2].height = 16

    # Header row (row 3)
    hdr_row = 3
    band = PatternFill("solid", fgColor=LIGHT_BLUE)
    for i, h in enumerate(headers, 1):
        cell = ws.cell(row=hdr_row, column=i, value=h)
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.fill = title_fill
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[hdr_row].height = 24

    # Data rows
    first_data = hdr_row + 1
    for j, rec in enumerate(records):
        r = first_data + j
        values = [
            str(rec.get("id", "")),
            str(rec.get("nom", "")),
            str(rec.get("categorie", "")),
            str(rec.get("description", "")),
            str(rec.get("date", "")),
            float(rec.get("montant") or 0.0),
            str(rec.get("statut", "")),
        ]
        for i, val in enumerate(values, 1):
            cell = ws.cell(row=r, column=i, value=val)
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if i in (1, 5, 7):
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            elif i == 6:
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = "#,##0.00"
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            if r % 2 == 0:
                cell.fill = band
        ws.row_dimensions[r].height = 20

    last_data = first_data + len(records) - 1
    if not records:
        last_data = first_data - 1

    # Totals row
    total_row = last_data + 1 if records else first_data
    total_fill = PatternFill("solid", fgColor=YELLOW_TOTAL)
    ws.merge_cells(start_row=total_row, start_column=1,
                   end_row=total_row, end_column=5)
    tc = ws.cell(row=total_row, column=1, value="TOTAL")
    tc.font = Font(bold=True)
    tc.fill = total_fill
    tc.border = border
    tc.alignment = Alignment(horizontal="center", vertical="center")
    for col in range(1, 6):
        cell = ws.cell(row=total_row, column=col)
        cell.fill = total_fill
        cell.border = border
    mcell = ws.cell(row=total_row, column=6,
                    value=(f"=SUM(F{first_data}:F{last_data})"
                           if records else 0))
    mcell.font = Font(bold=True)
    mcell.fill = total_fill
    mcell.border = border
    mcell.number_format = "#,##0.00"
    mcell.alignment = Alignment(horizontal="right", vertical="center")
    kcell = ws.cell(row=total_row, column=7)
    kcell.fill = total_fill
    kcell.border = border

    # Conditional formatting on Statut column
    if records:
        from openpyxl.formatting.rule import CellIsRule
        stat_col = get_column_letter(7)
        rng = f"{stat_col}{first_data}:{stat_col}{last_data}"
        ws.conditional_formatting.add(
            rng, CellIsRule(operator="equal", formula=['"Actif"'],
                            fill=PatternFill("solid", fgColor=GREEN_FILL),
                            font=Font(color="006100")))
        ws.conditional_formatting.add(
            rng, CellIsRule(operator="equal", formula=['"Inactif"'],
                            fill=PatternFill("solid", fgColor=RED_FILL),
                            font=Font(color="9C0006")))
        ws.conditional_formatting.add(
            rng, CellIsRule(operator="equal", formula=['"En attente"'],
                            fill=PatternFill("solid", fgColor=ORANGE_FILL),
                            font=Font(color="9C6500")))

    # Widths, freeze, filter, page setup
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    end_row = total_row if records else hdr_row
    ws.auto_filter.ref = f"A{hdr_row}:G{end_row}"
    ws.freeze_panes = f"A{first_data}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    wb.properties.creator = app_title
    wb.properties.title = f"{title} — Export"
    wb.save(p)
    return str(p)


# ── PDF export ────────────────────────────────────────────────────────────
def export_records_pdf(records: list[dict[str, Any]], filepath: str,
                       entity: str = "template",
                       app_title: str = "Application") -> str:
    """Write the records into a professional PDF report and return path."""
    if pdfcanvas is None:
        raise RuntimeError("reportlab is not installed — cannot export PDF")

    p = Path(filepath)
    if p.suffix.lower() != ".pdf":
        p = p.with_suffix(".pdf")
    p.parent.mkdir(parents=True, exist_ok=True)

    meta = ENTITY_META.get(entity, {})
    title = str(meta.get("page_title") or entity.title())
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total_amount = sum(float(r.get("montant") or 0.0) for r in records)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DarkTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=18, leading=22, textColor=_rl(DARK_NAVY),
        alignment=TA_CENTER)
    sub_style = ParagraphStyle(
        "SubTitle", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, leading=12, textColor=colors.grey, alignment=TA_CENTER)
    head_style = ParagraphStyle(
        "Head", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=9, leading=12, textColor=colors.white,
        alignment=TA_CENTER)
    cell_style = ParagraphStyle(
        "Cell", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8, leading=10, textColor=colors.black)
    cell_right = ParagraphStyle(
        "CellRight", parent=cell_style, alignment=TA_RIGHT)

    doc = SimpleDocTemplate(
        str(p), pagesize=landscape(A4),
        leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=14 * mm, bottomMargin=14 * mm,
        title=f"{title} — {now}", author=app_title)
    story = []

    story.append(Paragraph(f"{title}", title_style))
    story.append(Paragraph(
        f"Application : {app_title}   •   Exporté le {now}", sub_style))
    story.append(Spacer(1, 6))

    headers = ["ID", "Nom", "Catégorie", "Description", "Date",
               "Montant", "Statut"]
    data_rows = []
    for rec in records:
        data_rows.append([
            str(rec.get("id", "")),
            str(rec.get("nom", "")),
            str(rec.get("categorie", "")),
            str(rec.get("description", "")),
            str(rec.get("date", "")),
            _fmt_montant(rec.get("montant")),
            str(rec.get("statut", "")),
        ])

    col_widths = [26 * mm, 42 * mm, 30 * mm, 66 * mm, 30 * mm,
                  30 * mm, 28 * mm]
    total_table_data = [[Paragraph(h, head_style) for h in headers]]
    for row in data_rows:
        total_table_data.append([
            Paragraph(row[0], cell_style),
            Paragraph(row[1], cell_style),
            Paragraph(row[2], cell_style),
            Paragraph(row[3], cell_style),
            Paragraph(row[4], cell_style),
            Paragraph(row[5], cell_right),
            Paragraph(row[6], cell_style),
        ])
    total_table_data.append([
        Paragraph("TOTAL", ParagraphStyle(
            "TotalLabel", parent=cell_style, fontName="Helvetica-Bold")),
        Paragraph("", cell_style), Paragraph("", cell_style),
        Paragraph("", cell_style), Paragraph("", cell_style),
        Paragraph(_fmt_montant(total_amount), ParagraphStyle(
            "TotalAmount", parent=cell_right, fontName="Helvetica-Bold")),
        Paragraph("", cell_style),
    ])

    table = Table(total_table_data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), _rl(DARK_NAVY)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, _rl("9AA5B1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2),
         [colors.white, _rl(LIGHT_BLUE)]),
        ("BACKGROUND", (0, -1), (-1, -1), _rl(YELLOW_TOTAL)),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]
    table.setStyle(TableStyle(style))
    story.append(table)
    story.append(Spacer(1, 6))

    actifs = sum(1 for r in records if r.get("statut") == "Actif")
    inactifs = sum(1 for r in records if r.get("statut") == "Inactif")
    en_attente = sum(1 for r in records if r.get("statut") == "En attente")
    summary = (f"Total des enregistrements : {len(records)}   •   "
               f"Montant total : {_fmt_montant(total_amount)}   •   "
               f"Actifs : {actifs}   •   Inactifs : {inactifs}   •   "
               f"En attente : {en_attente}")
    story.append(Paragraph(summary, sub_style))

    doc.build(story)
    return str(p)


def export_all_to_excel(by_type: dict[str, list[dict[str, Any]]],
                        filepath: str, app_title: str = "Application") -> str:
    """Export every entity into a multi-sheet workbook."""
    if openpyxl is None:
        raise RuntimeError("openpyxl is not installed — cannot export Excel")

    p = Path(filepath)
    if p.suffix.lower() != ".xlsx":
        p = p.with_suffix(".xlsx")
    p.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    first = True
    for entity in ENTITY_TYPES:
        recs = by_type.get(entity) or []
        if not recs:
            continue
        ws = wb.create_sheet(title=ENTITY_META[entity]["label"][:31])
        fill_header(ws, ENTITY_META[entity]["page_title"], len(recs))
        headers = ["ID", "Nom", "Catégorie", "Description", "Date",
                   "Montant", "Statut"]
        thin = Side(style="thin", color="9AA5B1")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        title_fill = PatternFill("solid", fgColor=DARK_NAVY)
        band = PatternFill("solid", fgColor=LIGHT_BLUE)
        total_fill = PatternFill("solid", fgColor=YELLOW_TOTAL)
        for i, h in enumerate(headers, 1):
            cell = ws.cell(row=3, column=i, value=h)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = title_fill
            cell.border = border
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for j, rec in enumerate(recs):
            r = 4 + j
            vals = [
                str(rec.get("id", "")), str(rec.get("nom", "")),
                str(rec.get("categorie", "")), str(rec.get("description", "")),
                str(rec.get("date", "")), float(rec.get("montant") or 0.0),
                str(rec.get("statut", "")),
            ]
            for i, v in enumerate(vals, 1):
                cell = ws.cell(row=r, column=i, value=v)
                cell.border = border
                if i == 6:
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                    cell.number_format = "#,##0.00"
                else:
                    cell.alignment = Alignment(horizontal="center" if i in (1, 5, 7)
                                               else "left", vertical="center")
                if r % 2 == 0:
                    cell.fill = band
        tr = 4 + len(recs)
        ws.merge_cells(start_row=tr, start_column=1, end_row=tr, end_column=5)
        tc = ws.cell(row=tr, column=1, value="TOTAL")
        tc.font = Font(bold=True)
        for col in range(1, 6):
            ws.cell(row=tr, column=col).fill = total_fill
            ws.cell(row=tr, column=col).border = border
        mc = ws.cell(row=tr, column=6, value=f"=SUM(F4:F{tr - 1})")
        mc.font = Font(bold=True)
        mc.fill = total_fill
        mc.border = border
        mc.number_format = "#,##0.00"
        mc.alignment = Alignment(horizontal="right", vertical="center")
        ws.cell(row=tr, column=7).fill = total_fill
        ws.cell(row=tr, column=7).border = border
        for i, w in enumerate([12, 28, 18, 46, 13, 15, 12], 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.auto_filter.ref = f"A3:G{tr - 1}"
        ws.freeze_panes = "A4"
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        first = False
    if first:
        ws = wb.create_sheet(title="Données")
        ws["A1"] = "Aucune donnée disponible."
    wb.properties.creator = app_title
    wb.properties.title = "Export complet"
    wb.save(p)
    return str(p)


def fill_header(ws: Any, title: str, count: int) -> None:
    from datetime import datetime as _dt
    thin = Side(style="thin", color="9AA5B1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    title_fill = PatternFill("solid", fgColor=DARK_NAVY)
    ws.merge_cells("A1:G1")
    c = ws["A1"]
    c.value = str(title).upper()
    c.font = Font(bold=True, size=15, color="FFFFFF")
    c.fill = title_fill
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30
    ws.merge_cells("A2:G2")
    s = ws["A2"]
    s.value = f"Exporté le {_dt.now().strftime('%Y-%m-%d %H:%M:%S')} — {count} enregistrements"
    s.font = Font(italic=True, size=9, color="808080")
    s.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[2].height = 16
    ws.row_dimensions[3].height = 24
    for col in range(1, 8):
        cell = ws.cell(row=3, column=col)
        cell.border = border


def export_all_pdf(by_type: dict[str, list[dict[str, Any]]],
                   filepath: str, app_title: str = "Application") -> str:
    """Build a single multi-page professional PDF covering every entity."""
    if pdfcanvas is None:
        raise RuntimeError("reportlab is not installed — cannot export PDF")

    p = Path(filepath)
    if p.suffix.lower() != ".pdf":
        p = p.with_suffix(".pdf")
    p.parent.mkdir(parents=True, exist_ok=True)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DarkTitleBig", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=20, leading=24, textColor=_rl(DARK_NAVY),
        alignment=TA_CENTER)
    section_style = ParagraphStyle(
        "SectionTitle", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=14, leading=18, textColor=_rl(DARK_NAVY),
        spaceBefore=14, spaceAfter=4)
    sub_style = ParagraphStyle(
        "SubTitle", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, leading=12, textColor=colors.grey, alignment=TA_CENTER)
    head_style = ParagraphStyle(
        "Head", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=9, leading=12, textColor=colors.white, alignment=TA_CENTER)
    cell_style = ParagraphStyle(
        "Cell", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8, leading=10, textColor=colors.black)
    cell_right = ParagraphStyle(
        "CellRight", parent=cell_style, alignment=TA_RIGHT)

    doc = SimpleDocTemplate(
        str(p), pagesize=landscape(A4),
        leftMargin=11 * mm, rightMargin=11 * mm,
        topMargin=13 * mm, bottomMargin=13 * mm,
        title=f"Rapport global — {now}", author=app_title)
    story = []
    story.append(Paragraph("RAPPORT GLOBAL", title_style))
    story.append(Paragraph(
        f"Application : {app_title}   •   Généré le {now}", sub_style))
    story.append(Spacer(1, 4))

    headers = ["ID", "Nom", "Catégorie", "Description", "Date",
               "Montant", "Statut"]
    col_widths = [26 * mm, 42 * mm, 30 * mm, 60 * mm, 30 * mm,
                  30 * mm, 28 * mm]

    any_data = False
    for entity in ENTITY_TYPES:
        recs = by_type.get(entity) or []
        meta = ENTITY_META.get(entity, {})
        story.append(Paragraph(
            f"{meta.get('icon', '•')}  {meta.get('page_title', entity)}",
            section_style))
        if not recs:
            story.append(Paragraph(
                "Aucun enregistrement pour cette section.", sub_style))
            continue
        any_data = True
        total_amount = sum(float(r.get("montant") or 0.0) for r in recs)
        actifs = sum(1 for r in recs if r.get("statut") == "Actif")
        rows = [[Paragraph(h, head_style) for h in headers]]
        for rec in recs:
            rows.append([
                Paragraph(str(rec.get("id", "")), cell_style),
                Paragraph(str(rec.get("nom", "")), cell_style),
                Paragraph(str(rec.get("categorie", "")), cell_style),
                Paragraph(str(rec.get("description", "")), cell_style),
                Paragraph(str(rec.get("date", "")), cell_style),
                Paragraph(_fmt_montant(rec.get("montant")), cell_right),
                Paragraph(str(rec.get("statut", "")), cell_style),
            ])
        rows.append([
            Paragraph("TOTAL", ParagraphStyle(
                "TotalLabel", parent=cell_style, fontName="Helvetica-Bold")),
            Paragraph("", cell_style), Paragraph("", cell_style),
            Paragraph("", cell_style), Paragraph("", cell_style),
            Paragraph(_fmt_montant(total_amount), ParagraphStyle(
                "TotalAmt", parent=cell_right, fontName="Helvetica-Bold")),
            Paragraph("", cell_style),
        ])
        table = Table(rows, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), _rl(DARK_NAVY)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, _rl("9AA5B1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2),
             [colors.white, _rl(LIGHT_BLUE)]),
            ("BACKGROUND", (0, -1), (-1, -1),
             _rl(YELLOW_TOTAL)),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ]))
        story.append(table)
        story.append(Paragraph(
            f"Total des enregistrements : {len(recs)}   •   "
            f"Montant total : {_fmt_montant(total_amount)}   •   "
            f"Actifs : {actifs}",
            sub_style))

    if not any_data:
        story.append(Paragraph("Aucune donnée disponible.", sub_style))

    doc.build(story)
    return str(p)


def _blend_hex(hex_a: str, hex_b: str, t: float) -> str:
    """Linear blend of two hex colours → '#RRGGBB' (``t`` share of hex_b)."""
    def rgb(hx):
        hx = hx.lstrip("#")[:6].upper().ljust(6, "0")
        return tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))
    a, b = rgb(hex_a), rgb(hex_b)
    c = tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))
    return f"#{c[0]:02X}{c[1]:02X}{c[2]:02X}"


def _para_esc(text: Any) -> str:
    """Escape text for a reportlab Paragraph and keep line breaks."""
    s = str(text or "")
    s = (s.replace("&", "&amp;").replace("<", "&lt;")
         .replace(">", "&gt;").replace("\n", "<br/>"))
    return s


def _cv_skill_parts(line: str):
    """Split a creative skill line ``"Python 90%"`` → (label, pct) or None."""
    import re
    m = re.match(r"^(.*?)\s*(\d{1,3})\s*%\s*$", str(line).strip())
    if not m or not m.group(1).strip():
        return None
    return m.group(1).strip(), max(0, min(100, int(m.group(2))))


def _export_planning_pdf(sheet: dict[str, Any], p: Path,
                         app_title: str, now: str) -> str:
    """Render the shared weekly planning layout as one A4 landscape sheet."""
    layout = sheet.get("layout") or {}
    days = [str(d) for d in (layout.get("days") or [])]
    slots = [str(s) for s in (layout.get("time_slots") or [])]
    if not days:
        days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"]
    if not slots:
        slots = ["08:15", "09:00", "09:45", "10:30", "11:15",
                 "12:30", "13:15", "14:00", "14:45", "15:30"]

    cells: dict[tuple[str, str], list[str]] = {}
    for item in layout.get("assignments") or []:
        if not isinstance(item, dict):
            continue
        day = str(item.get("day", "")).strip()
        slot = str(item.get("time") or item.get("slot") or "").strip()
        names = item.get("names") or item.get("name") or []
        if isinstance(names, str):
            names = names.split("\n")
        if day and slot:
            cells.setdefault((day.lower(), slot.lower()), []).extend(
                str(n).strip() for n in names if str(n).strip())

    page_size = landscape(A4)
    page_w, page_h = page_size
    margin = 7 * mm
    left, right = margin, page_w - margin
    bottom, top = margin, page_h - margin
    content_w = right - left
    content_h = top - bottom
    geo = planning_geometry(content_w, content_h, len(days), len(slots))
    name_h = geo["name_h"]
    meta_h = geo["meta_h"]
    day_h = geo["day_h"]
    row_h = geo["row_h"]
    time_w = geo["time_w"]
    day_w = geo["day_w"]

    c = pdfcanvas.Canvas(str(p), pagesize=page_size)
    c.setTitle(f"{layout.get('title', 'Planning hebdomadaire')} — {now}")
    c.setAuthor(app_title)
    c.setFillColor(colors.white)
    c.rect(0, 0, page_w, page_h, fill=1, stroke=0)
    outer_col = _rl("9FA5AC")
    text_col = _rl("222222")
    planning_style = PLANNING_STYLE

    def fitted_size(text: str, font: str, size: float, max_width: float) -> float:
        while size > 5.5 and c.stringWidth(str(text), font, size) > max_width:
            size -= 0.5
        return size

    def centered(text: str, x: float, y: float, font: str, size: float,
                 max_width: float, color=text_col) -> None:
        c.setFillColor(color)
        c.setFont(font, fitted_size(str(text), font, size, max_width))
        c.drawCentredString(x, y, str(text))

    name = str(layout.get("person_name") or layout.get("name") or "")
    title = str(layout.get("title") or "Planning hebdomadaire")
    period = str(layout.get("period_text") or "")
    practitioner = str(layout.get("practitioner") or "")
    markers = [str(v).lstrip("#").upper() for v in (layout.get("markers") or [])]
    while len(markers) < 4:
        markers.append("9AA3AB")

    c.setStrokeColor(outer_col)
    c.setLineWidth(0.7)
    c.rect(left, top - name_h, content_w, name_h, fill=0, stroke=1)
    center_x = (left + right) / 2
    name_y = top - name_h / 2 - 5
    centered(name, center_x, name_y, "Helvetica-Bold", 16, content_w * 0.72)
    radius = min(2.1 * mm, name_h * 0.16)
    marker_y = top - name_h * 0.34
    for idx, x in enumerate((left + content_w * 0.14, left + content_w * 0.22,
                             left + content_w * 0.78, left + content_w * 0.86)):
        c.setFillColor(_rl(markers[idx]))
        c.circle(x, marker_y, radius, fill=1, stroke=0)

    meta_top = top - name_h
    centered(title, center_x, meta_top - 10 * mm, "Helvetica-Bold", 11,
             content_w * 0.8, _rl("1F1F1F"))
    centered(period, center_x, meta_top - 18 * mm, "Helvetica", 8.5,
             content_w * 0.8, _rl("333333"))
    if practitioner:
        centered(f"Praticien: {practitioner}", center_x, meta_top - 25 * mm,
                 "Helvetica", 8.5, content_w * 0.8, _rl("333333"))

    st = planning_style
    table_top = meta_top - meta_h
    header_top = table_top
    header_bottom = header_top - day_h
    grid_bottom = header_bottom - row_h * len(slots)
    grid_col = _rl(st["grid"])
    header_text_col = _rl(st["header_text"])
    body_text_col = _rl(st["body_text"])
    # body, then the tinted time column, then the white header row
    c.setFillColor(_rl(st["body_fill"]))
    c.setStrokeColor(grid_col)
    c.setLineWidth(st["grid_width"])
    c.rect(left, grid_bottom, content_w, row_h * len(slots), fill=1, stroke=0)
    c.setFillColor(_rl(st["time_fill"]))
    c.rect(left, grid_bottom, time_w, row_h * len(slots), fill=1, stroke=0)
    c.setFillColor(_rl(st["header_fill"]))
    c.rect(left, header_bottom, content_w, day_h, fill=1, stroke=0)

    c.setStrokeColor(grid_col)
    c.setLineWidth(st["grid_width"])
    for i, day in enumerate(days, 1):
        x = left + time_w + day_w * (i - 1)
        c.line(x, header_bottom, x, grid_bottom)
        centered(day, x + day_w / 2, header_bottom + day_h * 0.36,
                 "Helvetica-Bold", st["header_size"], day_w - st["pad_x"] * 2,
                 header_text_col)
    for i in range(1, len(slots)):
        y = header_bottom - row_h * i
        c.line(left, y, right, y)
    c.line(left + time_w, header_bottom, left + time_w, grid_bottom)
    c.setStrokeColor(_rl(st["outer"]))
    c.setLineWidth(st["outer_width"])
    c.rect(left, grid_bottom, content_w, day_h + row_h * len(slots),
           fill=0, stroke=1)

    styles = getSampleStyleSheet()
    for ri, slot in enumerate(slots):
        y = header_bottom - row_h * (ri + 1)
        centered(slot, left + time_w / 2, y + row_h * 0.37,
                 "Helvetica-Bold", st["time_size"] * 0.72,
                 time_w - st["pad_x"] * 2, body_text_col)
        for ci, day in enumerate(days):
            values = cells.get((str(day).lower(), str(slot).lower()), [])
            x = left + time_w + day_w * ci
            if not values:
                continue
            size = max(5.4, st["body_size"] * 0.92
                       - max(0, len(values) - 1) * 0.6)
            style = ParagraphStyle(
                f"PlanningCell{ri}{ci}", parent=styles["Normal"],
                fontName="Helvetica", fontSize=size, leading=size + 1.2,
                alignment=TA_CENTER, textColor=body_text_col)
            para = Paragraph("<br/>".join(_para_esc(v) for v in values), style)
            _, para_h = para.wrap(day_w - st["pad_x"] * 2,
                                  row_h - st["pad_y"] * 2)
            para.drawOn(c, x + st["pad_x"],
                        y + max(2, (row_h - para_h) / 2))

    c.showPage()
    c.save()
    return str(p)


def export_template_pdf(spec: dict[str, Any], filepath: str,
                        app_title: str = "Application") -> str:
    """Render one template into a professional single-page A4 PDF.

    ``spec`` is the same workbook spec produced by ``template_library.
    template_to_spec`` therefore the exported PDF always matches the Excel
    generation and every preview. Professional CV templates use their
    dedicated résumé layout; other DOCUMENT/CARD templates print as an
    elegant labelled document. Returns the file path written.
    """
    if pdfcanvas is None:
        raise RuntimeError("reportlab is not installed — cannot export PDF")

    p = Path(filepath)
    if p.suffix.lower() != ".pdf":
        p = p.with_suffix(".pdf")
    p.parent.mkdir(parents=True, exist_ok=True)

    sheets = spec.get("sheets", []) or []
    sheet = sheets[0] if sheets else {}
    layout = sheet.get("layout") or {}
    kind = str(layout.get("kind", "document")).lower()
    variant = str(layout.get("variant", "classic")).lower()
    accent = str(layout.get("accent") or "1F4E78").lstrip("#")
    title = str(sheet.get("title", "Document"))
    subtitle = str(sheet.get("subtitle_text", "") or "")
    headings = [str(h or "") for h in sheet.get("headers", [])]
    rows = list(sheet.get("rows", []) or [])
    vals = [str(v) if v is not None else "" for v in (rows[0] if rows else [])]
    vals += [""] * max(0, len(headings) - len(vals))
    now = datetime.now().strftime("%d/%m/%Y %H:%M")

    if kind == "planning":
        return _export_planning_pdf(sheet, p, app_title, now)
    if kind != "cv":
        return _export_document_pdf(sheet, headings, vals, accent, title,
                                    subtitle, p, app_title, now)

    accent_col = _rl(accent)
    soft_col = _rl(_blend_hex(accent, "FFFFFF", 0.88))
    pale_col = _rl(_blend_hex(accent, "FFFFFF", 0.97))
    dark_col = colors.HexColor("#333333")
    mut_col = colors.HexColor("#5A6572")

    rtl = str(layout.get("lang", "fr")).lower().startswith("ar")
    horiz = TA_RIGHT if rtl else 0

    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "CvName", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=19, leading=22, textColor=accent_col, spaceAfter=3,
        alignment=horiz)
    role_style = ParagraphStyle(
        "CvRole", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=11, leading=13, textColor=accent_col, spaceAfter=4,
        alignment=horiz)
    contact_style = ParagraphStyle(
        "CvContact", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, leading=11.5, textColor=mut_col, alignment=horiz)
    body_style = ParagraphStyle(
        "CvBody", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9.5, leading=12.5, textColor=dark_col, spaceAfter=2,
        alignment=horiz)
    pct_style = ParagraphStyle(
        "CvPct", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.5, leading=10, textColor=accent_col, alignment=TA_RIGHT)
    sec_style = ParagraphStyle(
        "CvSec", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=10, leading=12, textColor=colors.white, alignment=horiz)
    sec_alt_style = ParagraphStyle(
        "CvSecAlt", parent=sec_style, textColor=accent_col, alignment=horiz)

    full = 184 * mm  # A4 portrait minus ~13 mm side margins

    doc = SimpleDocTemplate(
        str(p), pagesize=A4,
        leftMargin=13 * mm, rightMargin=13 * mm,
        topMargin=12 * mm, bottomMargin=12 * mm,
        title=f"{title} — {now}", author=app_title)
    story: list[Any] = []

    def divider():
        d = Table([[""]], colWidths=[full], rowHeights=[2])
        d.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), accent_col),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        return d

    def band(txt, soft=False, width=full):
        st = sec_alt_style if soft else sec_style
        b = Table([[Paragraph(_para_esc(txt), st)]], colWidths=[width],
                  rowHeights=[16])
        b.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1),
             soft_col if soft else accent_col),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        return b

    def cell_of(flowables, width=full):
        if not isinstance(flowables, list):
            flowables = [flowables]
        c = Table([[flowables]], colWidths=[width])
        c.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        return c

    def skill_row(label, pct, width=full):
        bar_w = width * 0.30
        filled = max(1.5, bar_w * pct / 100.0)
        bar = Table([["", ""]],
                    colWidths=[filled, max(1.0, bar_w - filled)],
                    rowHeights=[7])
        bar.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), accent_col),
            ("BACKGROUND", (1, 0), (1, 0), pale_col),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        row = Table(
            [[cell_of(Paragraph(_para_esc(label), body_style)),
              cell_of(bar), cell_of(Paragraph(f"{pct} %", pct_style))]],
            colWidths=[width * 0.60, width * 0.30, width * 0.10])
        row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (0, 0), 2),
            ("BOTTOMPADDING", (0, 0), (0, 0), 2),
        ]))
        return row

    # ── identity header ───────────────────────────────────────────────────
    if variant == "academic":
        name_style = ParagraphStyle("AcadName", parent=name_style,
                                    alignment=TA_CENTER)
        role_style = ParagraphStyle("AcadRole", parent=role_style,
                                    alignment=TA_CENTER)
        contact_style = ParagraphStyle("AcadContact", parent=contact_style,
                                       alignment=TA_CENTER)
    identity = vals[0] if vals else ""
    idl = [l for l in identity.split("\n")] if identity else []
    story.append(Paragraph(_para_esc(idl[0] if idl else title), name_style))
    if len(idl) > 1:
        story.append(Paragraph(_para_esc(idl[1]), role_style))
    if len(idl) > 2:
        story.append(Paragraph(_para_esc("\n".join(idl[2:])),
                               contact_style))
    story.append(Spacer(1, 3))
    story.append(divider())
    story.append(Spacer(1, 4))

    def _cv_two_col(side_keys, sidebar_width=0.28, dark_sidebar=False,
                    bars=False):
        side_title = "Coordonnées"
        sidebar = [(side_title, "\n".join(idl[2:]))]
        main = []
        for i in range(1, len(headings)):
            sec, body = headings[i], vals[i]
            if not (sec.strip() or body.strip()):
                continue
            if any(k in sec.lower() for k in side_keys):
                sidebar.append((sec, body))
            else:
                main.append((sec, body))

        def column(sections, soft=False, dark=False, cwidth=full,
                   with_bars=False):
            flows = []
            for sec, body in sections:
                if not (sec.strip() or body.strip()):
                    continue
                flows.append(band(sec, soft=(soft and not dark),
                                  width=cwidth))
                flows.append(Spacer(1, 2))
                parts = [_cv_skill_parts(l)
                         for l in body.split("\n") if l.strip()]
                if with_bars and len(parts) and all(p for p in parts):
                    rows = [skill_row(p[0], p[1], width=cwidth)
                            for p in parts if p]
                    flows.append(cell_of(rows[0] if len(rows) == 1
                                         else rows, width=cwidth))
                else:
                    text_style = body_style
                    if dark:
                        text_style = ParagraphStyle(
                            "SideBody", parent=body_style,
                            textColor=_rl(_blend_hex(accent, "000000", 0.55)))
                    flows.append(Paragraph(_para_esc(body), text_style))
                flows.append(Spacer(1, 7))
            return flows

        sw = full * sidebar_width
        mw = full - sw
        side = cell_of(column(sidebar, soft=True, dark=dark_sidebar),
                       width=sw)
        body = cell_of(column(main, soft=False, with_bars=bars), width=mw)
        if dark_sidebar:
            side.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), soft_col),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
            ]))
        left_col, right_col = (body, side) if rtl else (side, body)
        two = Table([[left_col, right_col]],
                    colWidths=[mw, sw] if rtl else [sw, mw])
        two.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (0, 0), 2),
            ("RIGHTPADDING", (-1, 0), (-1, 0), 2),
        ]))
        return two

    if variant == "modern":
        story.append(_cv_two_col(
            ("compétence", "langue", "maîtrise", "contact", "coordonnée",
             "skills", "languages", "proficiency")))
    elif variant == "student":
        story.append(_cv_two_col(
            ("coordonnée", "formation", "cursus", "compétence", "langue",
             "activité", "student", "contact", "education", "coursework",
             "extra", "skill", "language")))
    elif variant == "tech":
        story.append(_cv_two_col(
            ("compétence", "langue", "maîtrise", "contact", "coordonnée",
             "skill", "language", "proficiency", "tech"),
            sidebar_width=0.30, dark_sidebar=True, bars=True))
    elif variant == "creative":
        for i in range(1, len(headings)):
            sec, body = headings[i], vals[i]
            if not (sec.strip() or body.strip()):
                continue
            story.append(band(sec, soft=True, width=full))
            story.append(Spacer(1, 2))
            parts = [_cv_skill_parts(l)
                     for l in body.split("\n") if l.strip()]
            if len(parts) and all(p for p in parts):
                rows = [skill_row(sp[0], sp[1]) for sp in parts if sp]
                story.append(cell_of(rows if len(rows) != 1 else rows[0]))
                story.append(Spacer(1, 6))
            else:
                story.append(cell_of(Paragraph(_para_esc(body),
                                               body_style)))
                story.append(Spacer(1, 6))
    elif variant == "minimal":
        mini_sec = ParagraphStyle("MiniSec", parent=body_style,
                                  fontName="Helvetica-Bold", fontSize=9.5,
                                  textColor=accent_col, spaceBefore=0)
        for i in range(1, len(headings)):
            sec, body = headings[i], vals[i]
            if not (sec.strip() or body.strip()):
                continue
            story.append(Spacer(1, 5))
            story.append(Paragraph(_para_esc(sec.upper()), mini_sec))
            bar = Table([[""]], colWidths=[full], rowHeights=[1])
            bar.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), soft_col),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]))
            story.append(bar)
            story.append(Spacer(1, 2))
            parts = [_cv_skill_parts(l)
                     for l in body.split("\n") if l.strip()]
            if len(parts) and all(p for p in parts):
                rows = [skill_row(sp[0], sp[1]) for sp in parts if sp]
                story.append(cell_of(rows[0] if len(rows) == 1 else rows))
            else:
                story.append(Paragraph(_para_esc(body), body_style))
            story.append(Spacer(1, 6))
    elif variant == "academic":
        acad_sec = ParagraphStyle("AcadSec", parent=body_style,
                                  fontName="Helvetica-Bold", fontSize=10,
                                  textColor=accent_col, alignment=TA_CENTER,
                                  spaceBefore=4)
        for i in range(1, len(headings)):
            sec, body = headings[i], vals[i]
            if not (sec.strip() or body.strip()):
                continue
            story.append(Paragraph(_para_esc(sec.upper()), acad_sec))
            story.append(Spacer(1, 2))
            story.append(Paragraph(_para_esc(body), body_style))
            story.append(Spacer(1, 7))
    elif variant == "timeline":
        # Timeline (rail-only, trimmed): a thin continuous vertical rail runs
        # down the main column of a two-section layout. No node glyph, no
        # icon font, no icon-helper dependency; fully isolated from the
        # other CV variants.
        sw = int(full * 0.32)
        mw = full - sw
        section_hints = ("compétence", "langue", "maîtrise", "contact",
                         "coordonnée", "référence", "skill", "language",
                         "proficiency", "reference")
        rail_hints = ("expérien", "formation", "cursus", "parcours",
                      "work", "education", "experience")

        side_flow = []
        main_flow = []
        for i in range(1, len(headings)):
            sec, body = headings[i], vals[i]
            if not (str(sec).strip() or str(body).strip()):
                continue
            low = str(sec).lower()
            if any(k in low for k in section_hints):
                side_flow.append(Paragraph(_para_esc(str(sec)), sec_style))
                side_flow.append(Spacer(1, 2))
                side_flow.append(Paragraph(_para_esc(str(body)), body_style))
                side_flow.append(Spacer(1, 8))
                continue
            main_flow.append(Paragraph(_para_esc(str(sec).upper()),
                                       ParagraphStyle("TimBand",
                                                      parent=sec_style,
                                                      textColor=accent_col)))
            main_flow.append(Spacer(1, 2))
            if any(k in low for k in rail_hints):
                rail_rows = []
                for line in [l for l in str(body).split("\n") if l.strip()]:
                    rail_rows.append([
                        Paragraph(" ", body_style),
                        Paragraph(" ", body_style),
                        Paragraph(_para_esc(line), body_style),
                    ])
                t = Table(rail_rows, colWidths=[11, 8, full - sw - 19])
                t.setStyle(TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LINEBEFORE", (1, 0), (1, -1), 0.7, accent_col),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ("LEFTPADDING", (0, 0), (-1, -1), 1),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 1),
                ]))
                main_flow.append(t)
            else:
                main_flow.append(Paragraph(_para_esc(str(body)), body_style))
            main_flow.append(Spacer(1, 7))

        two = Table([[side_flow, main_flow]], colWidths=[sw, mw])
        two.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(two)

    else:  # classic
        for i in range(1, len(headings)):
            sec, body = headings[i], vals[i]
            if not (sec.strip() or body.strip()):
                continue
            story.append(band(sec, width=full))
            story.append(Spacer(1, 2))
            story.append(Paragraph(_para_esc(body), body_style))
            story.append(Spacer(1, 7))

    doc.build(story)
    return str(p)


def _export_document_pdf(sheet, headings, vals, accent, title, subtitle,
                         p, app_title, now):
    """Fallback labelled-document PDF for any DOCUMENT / CARD template."""
    accent_col = _rl(accent)
    soft_col = _rl(_blend_hex(accent, "FFFFFF", 0.88))
    dark_col = colors.HexColor("#333333")
    mut_col = colors.HexColor("#5A6572")
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=18, leading=21, textColor=accent_col, spaceAfter=2)
    sub_style = ParagraphStyle(
        "DocSub", parent=styles["Normal"], fontName="Helvetica-Oblique",
        fontSize=9, leading=12, textColor=mut_col, spaceAfter=6)
    label_style = ParagraphStyle(
        "DocLabel", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=10, leading=12, textColor=accent_col, spaceBefore=6)
    body_style = ParagraphStyle(
        "DocBody", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9.5, leading=12.5, textColor=dark_col)

    full = 184 * mm
    doc = SimpleDocTemplate(
        str(p), pagesize=A4,
        leftMargin=13 * mm, rightMargin=13 * mm,
        topMargin=12 * mm, bottomMargin=12 * mm,
        title=f"{title} — {now}", author=app_title)
    story: list[Any] = [Paragraph(_para_esc(title or "Document"),
                                  title_style)]
    if subtitle:
        story.append(Paragraph(_para_esc(subtitle), sub_style))
    d = Table([[""]], colWidths=[full], rowHeights=[2])
    d.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), accent_col),
                           ("TOPPADDING", (0, 0), (-1, -1), 0),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    story.append(d)
    story.append(Spacer(1, 6))
    for i, heading in enumerate(headings):
        val = vals[i] if i < len(vals) else ""
        story.append(Paragraph(_para_esc(heading or "Rubrique"),
                               label_style))
        story.append(Paragraph(_para_esc(val or "—"), body_style))
    doc.build(story)
    return str(p)


def default_export_name(entity: str, ext: str) -> str:
    return _default_filename(entity, ext)