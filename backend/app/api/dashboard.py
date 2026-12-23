"""Dashboard data derived exclusively from the authenticated user's records.

The calculations mirror the original desktop application's ``DataStore.stats``
and dashboard refresh logic. No identity is accepted from the client: every
query is filtered by ``current_user.id`` from the validated session cookie.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.engine.data_store import ENTITY_META, ENTITY_TYPES
from app.engine.template_library import get_builtin
from app.models.entities import ActivityLog, Record
from app.models.user import User

router = APIRouter()

FEATURED_TEMPLATE_IDS = (
    "planning-hebdo",
    "factures-ventes",
    "gestion-stock",
    "budget-mensuel",
)

STATUT_ACTIF = "Actif"
STATUT_INACTIF = "Inactif"
STATUT_EN_ATTENTE = "En attente"


def _fmt_money(value: float) -> str:
    """Original ``_fmt_money``: thousands comma, dot decimal, 2 digits."""
    return f"{float(value or 0.0):,.2f}"


def _short_amount(value: float) -> str:
    """Original invoice-chart label format."""
    amount = float(value or 0.0)
    return f"{amount:,.0f}" if abs(amount) >= 100 else f"{amount:,.2f}"


def _short_name(name: str) -> str:
    """Original x-label truncation: name[:11] + '.' when longer than 12."""
    text = str(name or "-")
    return text[:11] + "." if len(text) > 12 else text


def _stats(records: list[Record]) -> dict[str, float | int]:
    """Exact equivalent of ``DataStore.stats`` for SQL-backed records."""
    return {
        "total": len(records),
        "montant": sum(float(r.montant or 0.0) for r in records),
        "actifs": sum(1 for r in records if r.statut == STATUT_ACTIF),
        "inactifs": sum(1 for r in records if r.statut == STATUT_INACTIF),
        "en_attente": sum(1 for r in records if r.statut == STATUT_EN_ATTENTE),
    }


def _nice_max(max_amount: float) -> float:
    """Original y-axis ceiling rounding for the invoice bar chart."""
    nice = float(max_amount)
    if nice > 0:
        magnitude = 10.0 ** (len(str(int(nice))) - 1)
        nice = (int(nice / magnitude) + 1) * magnitude
    return nice


@router.get("")
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    # One filtered query; business ownership is never taken from the request.
    rows = db.scalars(
        select(Record)
        .where(Record.user_id == current_user.id)
        .order_by(Record.id.asc())
    ).all()

    by_type: dict[str, list[Record]] = {entity: [] for entity in ENTITY_TYPES}
    for row in rows:
        if row.entity_type in by_type:
            by_type[row.entity_type].append(row)

    stats_by_type = {entity: _stats(by_type[entity]) for entity in ENTITY_TYPES}
    totals = {entity: stats_by_type[entity]["total"] for entity in ENTITY_TYPES}
    total_all = sum(totals.values())
    montant_fac = float(stats_by_type["facture"]["montant"])
    actifs_all = sum(int(stats_by_type[entity]["actifs"]) for entity in ENTITY_TYPES)
    active_ratio = (actifs_all / total_all) if total_all else 0.0

    cards: list[dict] = []
    for entity in ENTITY_TYPES:
        stat = stats_by_type[entity]
        total = int(stat["total"])
        actifs = int(stat["actifs"])
        cards.append(
            {
                "key": entity,
                "label": ENTITY_META[entity]["label"],
                "value": str(total),
                "unit": "",
                "chip": f"▲ {actifs} actif(s)",
                "progress": (actifs / total) if total else 0.0,
            }
        )
    cards.append(
        {
            "key": "montant",
            "label": "Chiffre d'Affaires",
            "value": _fmt_money(montant_fac),
            "unit": "DH",
            "chip": f"Σ {totals['facture']} facture(s)",
            "progress": 1.0,
        }
    )
    cards.append(
        {
            "key": "actifs",
            "label": "Enregistrements Actifs",
            "value": str(actifs_all),
            "unit": "",
            "chip": f"{actifs_all} sur {total_all} élément(s)",
            "progress": active_ratio,
        }
    )

    breakdown = [
        {
            "type": entity,
            "label": ENTITY_META[entity]["label"],
            "count": int(totals[entity]),
            "percentage": f"{100.0 * int(totals[entity]) / total_all:.1f}%" if total_all else "0.0%",
        }
        for entity in ENTITY_TYPES
    ]

    factures = by_type["facture"]
    # Stable sort keeps storage order for equal amounts, exactly like the
    # original sorted()[:6] over the JSON store.
    shown = sorted(
        factures,
        key=lambda r: float(r.montant or 0.0),
        reverse=True,
    )[:6]
    max_amount = max((float(r.montant or 0.0) for r in shown), default=0.0)
    invoice_total = sum(float(r.montant or 0.0) for r in factures)
    extra = len(factures) - len(shown)
    footer = f"Total : {_fmt_money(invoice_total)} DH"
    if extra > 0:
        footer += f"   •   +{extra} autre(s)"

    chart = {
        "invoices": [
            {
                "id": r.business_id,
                "name": r.nom,
                "short_name": _short_name(r.nom),
                "amount": float(r.montant or 0.0),
                "short_amount": _short_amount(r.montant or 0.0),
            }
            for r in shown
        ],
        "max_amount": max_amount,
        "nice_max": _nice_max(max_amount),
        "total": invoice_total,
        "total_formatted": _fmt_money(invoice_total),
        "extra_count": extra,
        "footer": footer,
    }

    activity_rows = db.scalars(
        select(ActivityLog)
        .where(ActivityLog.user_id == current_user.id)
        .order_by(ActivityLog.ts.desc(), ActivityLog.id.desc())
        .limit(50)
    ).all()
    activity = [
        {
            "id": row.id,
            "ts": row.ts.isoformat(),
            "user": row.user_label,
            "action": row.action,
            "details": row.details,
        }
        for row in activity_rows
    ]

    featured = []
    for template_id in FEATURED_TEMPLATE_IDS:
        template = get_builtin(template_id)
        if template:
            featured.append(
                {
                    "id": template.id,
                    "name": template.name,
                    "category": template.category,
                    "description": template.description,
                }
            )

    return {
        "stats": stats_by_type,
        "cards": cards,
        "total_records": total_all,
        "actifs_all": actifs_all,
        "total_amount": montant_fac,
        "total_amount_formatted": _fmt_money(montant_fac),
        "breakdown": breakdown,
        "chart": chart,
        "activity": activity,
        "featured_templates": featured,
    }
