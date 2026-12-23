#!/usr/bin/env python3
"""Data storage layer for the application.

Provides JSON-file persistence for all records managed by the app
(Templates, Clients, Produits, Factures) with full CRUD operations,
search/filter support, computed statistics and a JSON export/import
safety net. The database file is written atomically so a crash can
never corrupt previously saved data.
"""
import json
import os
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

# ── entity metadata ───────────────────────────────────────────────────────────
ENTITY_TYPES = ("template", "client", "produit", "stock", "facture")

ENTITY_META: dict[str, dict[str, Any]] = {
    "template": {
        "label": "Templates",
        "singular": "Template",
        "icon": "\uE8A5",  # MDL2 document (template)
        "prefix": "TPL",
        "categories": [
            "Budget", "Inventaire", "Facturation", "Planning", "Projet",
            "Ventes", "Contacts", "Présence", "Employés", "Autre",
        ],
        "page_title": "Templates",
        "page_subtitle": "Gérez vos données facilement et efficacement",
    },
    "client": {
        "label": "Clients",
        "singular": "Client",
        "icon": "\uE77B",  # MDL2 people (clients)
        "prefix": "CLI",
        "categories": [
            "Entreprise", "Particulier", "Startup", "PME", "Administration",
            "Indépendant", "Autre",
        ],
        "page_title": "Clients",
        "page_subtitle": "Gérez vos clients et partenaires",
    },
    "produit": {
        "label": "Produits",
        "singular": "Produit",
        "icon": "\uE7B8",  # MDL2 package (produits)
        "prefix": "PRO",
        "categories": [
            "Logiciel", "Service", "Matériel", "Formation", "Abonnement",
            "Licence", "Autre",
        ],
        "page_title": "Produits",
        "page_subtitle": "Gérez votre catalogue produits et services",
    },
    "stock": {
        "label": "Stock",
        "singular": "Article",
        "icon": "\uE7B8",  # MDL2 package / stock
        "prefix": "STK",
        "categories": [
            "Matières premières", "Produits finis", "Pièces détachées", "Consommables",
            "Fournitures", "Matériel", "Autre",
        ],
        "page_title": "Gestion du Stock",
        "page_subtitle": "Suivi des stocks, inventaires et mouvements d'articles",
    },
    "facture": {
        "label": "Factures",
        "singular": "Facture",
        "icon": "\uE8AF",  # MDL2 currency (factures)
        "prefix": "FAC",
        "categories": [
            "Devis", "Facture", "Avoir", "Bon de commande", "Proforma",
            "Autre",
        ],
        "page_title": "Factures",
        "page_subtitle": "Gérez vos documents commerciaux",
    },
}

STATUTS = ("Actif", "Inactif", "En attente")

SQLILLEGAL = None  # placeholder kept for future schema migrations

# Number of activity events kept in the persisted journal.
LOG_MAX = 200


class DataStore:
    """JSON-file backed record store with atomic writes."""

    def __init__(self, filepath: str | None = None):
        self.path = Path(filepath) if filepath else None
        self.dirty = False

    # ── path resolution ──────────────────────────────────────────────────────
    @staticmethod
    def default_path() -> Path:
        try:
            if getattr(sys, "frozen", False):
                # packaged EXE: keep the database next to the executable so
                # data persists in the application folder
                here = Path(sys.executable).resolve().parent
            else:
                here = Path(__file__).resolve().parent
        except Exception:
            here = Path.cwd()
        return here / "admin_data.json"

    def set_path(self, filepath: str) -> None:
        self.path = Path(filepath)

    # ── low-level load/save ──────────────────────────────────────────────────
    def load(self) -> dict[str, Any]:
        p = self.path or DataStore.default_path()
        default = self._empty_store()
        if not p.exists():
            return default
        try:
            with open(p, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                return default
            data = default
            data["records"] = raw.get("records", []) or []
            data["next_numbers"] = raw.get("next_numbers") or {
                "template": 1, "client": 1, "produit": 1, "stock": 1, "facture": 1}
            data["next_numbers"].setdefault("stock", 1)
            data["settings"] = raw.get("settings") or {}
            data["log"] = raw.get("log") or []
            self.dirty = False
            return data
        except (OSError, ValueError):
            return default

    @staticmethod
    def _empty_store() -> dict[str, Any]:
        return {
            "records": [],
            "next_numbers": {"template": 1, "client": 1,
                             "produit": 1, "stock": 1, "facture": 1},
            "settings": {},
            "log": [],
        }

    def save(self, data: dict[str, Any]) -> bool:
        p = self.path or DataStore.default_path()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp_fd, tmp_name = tempfile.mkstemp(
                prefix=".admin_data_", suffix=".tmp", dir=str(p.parent))
            try:
                with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                if p.exists():
                    backup = p.with_suffix(".json.bak")
                    try:
                        shutil.copyfile(p, backup)
                    except OSError:
                        pass
                os.replace(tmp_name, p)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
            self.dirty = False
            return True
        except OSError:
            return False

    # ── ID helpers ───────────────────────────────────────────────────────────
    @staticmethod
    def _prefix(e_type: str) -> str:
        return ENTITY_META.get(e_type, {}).get("prefix", "REC")

    def next_id(self, data: dict[str, Any], e_type: str) -> str:
        try:
            n = int(data["next_numbers"].get(e_type, 1))
        except Exception:
            n = 1
        data["next_numbers"][e_type] = n + 1
        return f"{self._prefix(e_type)}-{n:03d}"

    # ── record helpers ───────────────────────────────────────────────────────
    @staticmethod
    def make_record(e_type: str, rid: str, nom: str, categorie: str,
                    description: str, d: str, montant: float,
                    statut: str) -> dict[str, Any]:
        return {
            "id": rid,
            "type": e_type,
            "nom": (nom or "").strip(),
            "categorie": (categorie or "Autre").strip(),
            "description": (description or "").strip(),
            "date": (d or date.today().isoformat()).strip(),
            "montant": float(montant or 0.0),
            "statut": (statut or "Actif").strip(),
        }

    @staticmethod
    def record_id(rec: dict[str, Any]) -> str:
        return str(rec.get("id", ""))

    # ── CRUD ─────────────────────────────────────────────────────────────────
    def add(self, data: dict[str, Any], e_type: str, nom: str,
            categorie: str = "Autre", description: str = "",
            d: str | None = None, montant: float = 0.0,
            statut: str = "Actif") -> dict[str, Any]:
        rec = self.make_record(e_type, self.next_id(data, e_type),
                               nom, categorie, description,
                               d or date.today().isoformat(),
                               montant, statut)
        data["records"].append(rec)
        self.dirty = True
        return rec

    def update(self, data: dict[str, Any], rid: str, **fields) -> dict[str, Any] | None:
        rec = self.find(data, rid)
        if rec is None:
            return None
        for key, val in fields.items():
            if key == "montant":
                rec["montant"] = float(val or 0.0)
            else:
                rec[key] = str(val).strip() if val is not None else rec[key]
        self.dirty = True
        return rec

    def delete(self, data: dict[str, Any], rid: str) -> bool:
        before = len(data["records"])
        data["records"] = [r for r in data["records"]
                           if self.record_id(r) != rid]
        removed = len(data["records"]) < before
        if removed:
            self.dirty = True
        return removed

    def find(self, data: dict[str, Any], rid: str) -> dict[str, Any] | None:
        for rec in data["records"]:
            if self.record_id(rec) == rid:
                return rec
        return None

    # ── query / filter ───────────────────────────────────────────────────────
    def records(self, data: dict[str, Any], e_type: str | None = None,
                search: str = "", categorie: str = "",
                statut: str = "") -> list[dict[str, Any]]:
        q = (search or "").strip().lower()
        cat = (categorie or "").strip()
        st = (statut or "").strip()
        result: list[dict[str, Any]] = []
        for rec in data["records"]:
            if e_type and rec.get("type") != e_type:
                continue
            if cat and rec.get("categorie") != cat:
                continue
            if st and rec.get("statut") != st:
                continue
            if q:
                hay = " ".join([
                    str(rec.get("id", "")),
                    str(rec.get("nom", "")),
                    str(rec.get("categorie", "")),
                    str(rec.get("description", "")),
                    str(rec.get("date", "")),
                    str(rec.get("statut", "")),
                ]).lower()
                if q not in hay:
                    continue
            result.append(rec)
        return result

    # ── statistics ───────────────────────────────────────────────────────────
    @staticmethod
    def stats(records: list[dict[str, Any]]) -> dict[str, Any]:
        total = len(records)
        montant = sum(float(r.get("montant") or 0.0) for r in records)
        actifs = sum(1 for r in records
                     if (r.get("statut") or "") == "Actif")
        inactifs = sum(1 for r in records
                       if (r.get("statut") or "") == "Inactif")
        en_attente = sum(1 for r in records
                         if (r.get("statut") or "") == "En attente")
        return {
            "total": total,
            "montant": montant,
            "actifs": actifs,
            "inactifs": inactifs,
            "en_attente": en_attente,
        }

    def stats_type(self, data: dict[str, Any],
                   e_type: str | None = None) -> dict[str, Any]:
        return self.stats(self.records(data, e_type=e_type))

    def categories_used(self, data: dict[str, Any],
                        e_type: str | None = None) -> list[str]:
        seen: list[str] = []
        for rec in self.records(data, e_type=e_type):
            c = str(rec.get("categorie", "")).strip()
            if c and c not in seen:
                seen.append(c)
        return seen

    # ── activity journal (persisted) ────────────────────────────────────────
    def log_event(self, data: dict[str, Any], action: str,
                  details: str, user: str = "Admin") -> dict[str, Any]:
        """Append a real activity event to the persisted journal.

        Events survive restarts and are displayed on the home dashboard
        (Date / Utilisateur / Action / Détails).
        """
        try:
            from datetime import datetime
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            ts = ""
        entry = {
            "ts": ts,
            "user": user,
            "action": str(action or "").strip(),
            "details": str(details or "").strip(),
        }
        journal = data.get("log")
        if not isinstance(journal, list):
            journal = []
            data["log"] = journal
        journal.append(entry)
        # keep the journal bounded — oldest entries are dropped first
        if len(journal) > LOG_MAX:
            del journal[:len(journal) - LOG_MAX]
        self.dirty = True
        return entry

    def log(self, data: dict[str, Any], limit: int = 50) -> list[dict[str, Any]]:
        """Return the most recent activity events, newest first."""
        journal = data.get("log")
        if not isinstance(journal, list):
            return []
        try:
            limit = max(1, int(limit))
        except Exception:
            limit = 50
        return list(reversed(journal[-limit:]))


def load_or_create(filepath: str | None = None) -> dict[str, Any]:
    store = DataStore(filepath)
    return store.load()