#!/usr/bin/env python3
"""ExcelDesignerPro — built-in template catalogue (pure data).

This module owns the actual, genuinely different template definitions. It is
imported by :mod:`template_library`, which validates the catalogue and derives
every rendering surface (thumbnails, preview, editor, Excel generation) from
these definitions only.

Nothing here touches the GUI or the data store: changing a template never
risks the user's real records.
"""
from __future__ import annotations

try:
    from .template_library import (
        TemplateDefinition,
        make_template as _T,
        validate_catalog,
    )
except ImportError:
    from template_library import (
        TemplateDefinition,
        make_template as _T,
        validate_catalog,
    )


def build_catalog() -> tuple[list[TemplateDefinition], list]:
    """Return ``(templates, duplicate_report)`` for the built-in library."""
    t: list[TemplateDefinition] = []

    # ══════════════════════════════════════════════════════════════════════
    #  ADMINISTRATION
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "admin-table", "Tableau administratif", "Administration",
        "Tableau générique de suivi administratif quotidien",
        "TABLEAU ADMINISTRATIF", "Suivi administratif des opérations",
        "N°|8|number; Nom|20; Prénom|18; Service|18; Téléphone|16; Date|14|date",
        [[1, "El Amrani", "Youssef", "Administration", "06 61 23 45 67", "2026-09-01"],
         [2, "Benali", "Salma", "Finance", "06 62 87 45 12", "2026-09-02"]],
        display={"show_row_numbers": True}))
    t.append(_T(
        "employes", "Liste des employés", "Administration",
        "Registre du personnel avec salaires et statuts",
        "LISTE DES EMPLOYÉS", "Gestion administrative du personnel",
        "ID|8; Nom|15; Prénom|15; Fonction|18; Service|16|text|opt=Informatique,Finance,RH,Administration,Commercial; "
        "Salaire|13|currency|total; Date d'embauche|16|date; Statut|10|text|opt=Actif,Inactif,Congé",
        [["EMP-001", "El Amrani", "Youssef", "Directeur", "Administration", 18500, "2024-03-01", "Actif"],
         ["EMP-002", "Benali", "Salma", "Comptable", "Finance", 14200, "2024-05-12", "Actif"],
         ["EMP-003", "Idrissi", "Karim", "Technicien", "Informatique", 12800, "2025-01-20", "Congé"]],
        accent="1F4E78", formatting={"conditional": "statut_3"},
        display={"show_row_numbers": True}))
    t.append(_T(
        "fiche-employe", "Fiche employé", "Administration",
        "Fiche individuelle détaillée d'un collaborateur",
        "FICHE EMPLOYÉ", "Dossier individuel du collaborateur",
        "Champ|24; Valeur|30; Observation|30",
        [["Nom complet", "Youssef El Amrani", ""],
         ["Poste", "Directeur administratif", "Depuis 2024"],
         ["Téléphone", "06 61 23 45 67", ""]],
        ttype="FORM"))
    t.append(_T(
        "contacts", "Liste des contacts", "Administration",
        "Carnet d'adresses professionnel",
        "LISTE DES CONTACTS", "Annuaire des contacts professionnels",
        "Nom|20; Société|22; Email|28; Téléphone|16; Fonction|18; Ville|14",
        [["Youssef El Amrani", "TechniMaroc", "y.elamrani@technimaroc.com", "06 61 23 45 67", "Directeur", "Casablanca"],
         ["Salma Benali", "FinConsult", "s.benali@finconsult.ma", "06 62 87 45 12", "Consultante", "Rabat"]]))
    t.append(_T(
        "fournisseurs", "Gestion des fournisseurs", "Administration",
        "Suivi des fournisseurs et partenaires",
        "GESTION DES FOURNISSEURS", "Registre des fournisseurs actifs",
        "N°|8|number; Fournisseur|24; Contact|18; Téléphone|16; Email|26; "
        "Catégorie|16|text|opt=Matériel,Logiciel,Services,Transport,Autre; Statut|12|text|opt=Actif,Inactif",
        [[1, "BureauPlus", "Ahmed Radi", "06 64 55 66 77", "contact@bureauplus.ma", "Matériel", "Actif"],
         [2, "SoftWay", "Nadia Cherif", "06 65 44 33 22", "info@softway.ma", "Logiciel", "Actif"]],
        formatting={"conditional": "statut_3"}))
    t.append(_T(
        "registre-visiteurs", "Registre des visiteurs", "Administration",
        "Contrôle des entrées et sorties des visiteurs",
        "REGISTRE DES VISITEURS", "Accueil et suivi des visiteurs",
        "Date|14|date; Heure arrivée|13; Nom|20; Société|20; Motif|22; "
        "Personne visitée|18; Heure départ|13; Badge|10",
        [["2026-09-01", "09:15", "Ali Mansouri", "Atlas Industries", "Réunion commerciale", "Y. El Amrani", "10:30", "V-014"],
         ["2026-09-01", "14:00", "Nadia Cherif", "SoftWay", "Maintenance", "K. Idrissi", "16:10", "V-015"]],
        ttype="FORM", display={"show_row_numbers": True}))
    t.append(_T(
        "registre-documents", "Registre des documents", "Administration",
        "Inventaire documentaire et contrôle des versions",
        "REGISTRE DES DOCUMENTS", "Gestion documentaire et versions",
        "Référence|14; Titre|30; Type|14; Version|10; Date|14|date; "
        "Auteur|18; Emplacement|18; Statut|12",
        [["DOC-001", "Manuel de procédures", "Procédure", "v2.1", "2026-08-15", "S. Benali", "Serveur/RH", "Validé"],
         ["DOC-002", "Contrat cadre client", "Contrat", "v1.0", "2026-09-01", "Y. El Amrani", "Armoire A", "En révision"]]))
    t.append(_T(
        "suivi-demandes", "Suivi des demandes", "Administration",
        "Traitement des demandes internes et externes",
        "SUIVI DES DEMANDES", "État de traitement des demandes",
        "N°|8|number; Demandeur|20; Type|16; Objet|28; Date|14|date; "
        "Délai|12; Responsable|18; Statut|14",
        [[1, "Service RH", "Materiel", "Renouvellement de 5 postes", "2026-09-01", "5 jours", "K. Idrissi", "En cours"],
         [2, "Client Atlas", "Information", "Attestation fiscale", "2026-09-02", "2 jours", "S. Benali", "Traitée"]],
        display={"show_row_numbers": True}))

    # ══════════════════════════════════════════════════════════════════════
    #  VENTES
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "ventes", "Tableau des ventes", "Ventes",
        "Suivi quotidien des ventes et du chiffre d'affaires",
        "TABLEAU DES VENTES", "Suivi du chiffre d'affaires par vente",
        "Date|14|date; Client|22; Produit|24; Quantité|12|number; "
        "Prix unitaire|14|currency; Total|14|currency|total; Commercial|18",
        [["2026-09-01", "Atlas Industries", "Licence Pro Suite", 3, 4500, 13500, "Y. El Amrani"],
         ["2026-09-02", "Medis Pharma", "Maintenance annuelle", 1, 12000, 12000, "S. Benali"]],
        accent="1D4ED8",
        formatting={"chart": {"type": "bar", "title": "Ventes par produit",
                              "category_col": "C", "value_col": "F",
                              "bar_color": "2E75B6", "legend": False,
                              "gridlines": True, "width": 20, "height": 8}},
        display={"show_row_numbers": True}))
    t.append(_T(
        "prospects", "Prospects", "Ventes",
        "Qualification des prospects et du potentiel commercial",
        "PROSPECTS", "Suivi de la prospection commerciale",
        "N°|8|number; Entreprise|24; Contact|18; Téléphone|16; Source|16; "
        "Secteur|16; Potentiel|14|currency; Statut|14",
        [[1, "Atlas Industries", "Omar Fassi", "06 61 00 11 22", "Salon", "Industrie", 45000, "À contacter"],
         [2, "Terra Build", "Leila Amrani", "06 62 33 44 55", "Web", "BTP", 28000, "Qualifié"]],
        accent="1D4ED8", display={"show_row_numbers": True}))
    t.append(_T(
        "clients", "Fichier clients", "Ventes",
        "Base clients complète avec chiffre d'affaires",
        "FICHIER CLIENTS", "Répertoire commercial des clients",
        "Code|10; Raison sociale|26; Contact|18; Téléphone|16; Email|26; "
        "Ville|14; Chiffre d'affaires|16|currency|total; Statut|12",
        [["CLI-001", "Atlas Industries", "Omar Fassi", "06 61 00 11 22", "contact@atlas.ma", "Casablanca", 186000, "Actif"],
         ["CLI-002", "Medis Pharma", "Rania Idrissi", "06 62 33 44 55", "achats@medis.ma", "Rabat", 142000, "Actif"]],
        accent="1D4ED8"))
    t.append(_T(
        "commandes", "Commandes clients", "Ventes",
        "Suivi des commandes clients et de leur statut",
        "COMMANDES CLIENTS", "Suivi des commandes en cours",
        "N°|8; Client|22; Date commande|14|date; Montant|14|currency|total; "
        "Mode paiement|16|text|opt=Carte,Virement,Espèces,Chèque; Statut|14|text|opt=En attente,Payé,Annulé,Expédié",
        [["CMD-001", "Atlas Industries", "2026-09-01", 13500, "Virement", "Payé"],
         ["CMD-002", "Medis Pharma", "2026-09-02", 12000, "Carte", "En attente"]],
        accent="1D4ED8", formatting={"conditional": "statut_3"}))
    t.append(_T(
        "devis", "Devis professionnel", "Ventes",
        "Devis détaillé avec TVA et totaux automatiques",
        "DEVIS PROFESSIONNEL", "Devis N° DEVI-2026-001",
        "N°|8|number; Description|34; Quantité|12|number; Prix unitaire|14|currency; "
        "Total HT|14|currency|total; TVA %|10|percent; Total TTC|15|currency|total",
        [[1, "Fourniture de mobilier de bureau", 5, 2200, None, 0.20, None],
         [2, "Installation et mise en service", 1, 1200, None, 0.20, None]],
        accent="1D4ED8", display={"show_row_numbers": True}))
    t.append(_T(
        "factures-ventes", "Factures de vente", "Ventes",
        "Registre des factures émises avec TVA",
        "FACTURES DE VENTE", "Suivi des factures clients",
        "N° facture|12; Client|22; Date|14|date; Échéance|14|date; "
        "Montant HT|14|currency|total; TVA|12|currency|total; Montant TTC|16|currency|total; Statut|12",
        [["FAC-001", "Atlas Industries", "2026-09-01", "2026-09-30", 13500, 2700, None, "Payée"],
         ["FAC-002", "Medis Pharma", "2026-09-02", "2026-10-02", 12000, 2400, None, "En attente"]],
        accent="1D4ED8", display={"show_row_numbers": True}))
    t.append(_T(
        "bon-commande", "Bon de commande", "Ventes",
        "Bon de commande fournisseur standard",
        "BON DE COMMANDE", "Bon n° BC-2026-001",
        "N°|8|number; Référence|16; Désignation|32; Quantité|12|number; "
        "Prix unitaire|14|currency; Montant|14|currency|total",
        [[1, "REF-450", "Cartouches d'encre HP", 6, 190, None],
         [2, "REF-120", "Rames de papier A4", 20, 45, None]],
        accent="1D4ED8", display={"show_row_numbers": True}))
    t.append(_T(
        "bon-livraison", "Bon de livraison", "Ventes",
        "Préparation et contrôle des livraisons clients",
        "BON DE LIVRAISON", "Bon n° BL-2026-001",
        "N° BL|12; Date|14|date; Client|22; Référence commande|18; Désignation|28; "
        "Quantité livrée|14|number; Transporteur|16; Réception|12",
        [["BL-001", "2026-09-01", "Atlas Industries", "CMD-001", "Licence Pro Suite", 3, "Chronopost", "Signée"],
         ["BL-002", "2026-09-02", "Terra Build", "CMD-003", "Module Stock", 2, "Transporteur local", "En transit"]],
        accent="1D4ED8", display={"show_row_numbers": True}))
    t.append(_T(
        "suivi-paiements", "Suivi des paiements", "Ventes",
        "Contrôle des encaissements et des soldes clients",
        "SUIVI DES PAIEMENTS", "Encaissements et relances",
        "Facture|12; Client|22; Date échéance|14|date; Montant dû|14|currency|total; "
        "Montant payé|14|currency|total; Solde|14|currency|total; Mode|14; Statut|14",
        [["FAC-001", "Atlas Industries", "2026-09-30", 16200, 16200, None, "Virement", "Réglé"],
         ["FAC-002", "Medis Pharma", "2026-10-02", 14400, 5000, None, "Chèque", "Partiel"]],
        accent="1D4ED8", display={"show_row_numbers": True}))
    t.append(_T(
        "pipeline", "Pipeline commercial", "Ventes",
        "Vue par étapes du portefeuille d'opportunités",
        "PIPELINE COMMERCIAL", "Suivi des opportunités par étape",
        "Étape|18; Prospect|22; Montant estimé|16|currency|total; "
        "Probabilité|12|percent; Date entrée|14|date; Date clôture|14|date; Responsable|18",
        [["Proposition", "Atlas Industries", 45000, 0.60, "2026-08-20", "2026-09-25", "Y. El Amrani"],
         ["Négociation", "Terra Build", 28000, 0.40, "2026-08-28", "2026-10-10", "S. Benali"]],
        accent="1D4ED8", ttype="REPORT"))

    # ══════════════════════════════════════════════════════════════════════
    #  PRODUITS
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "catalogue", "Catalogue produits", "Produits",
        "Référentiel des produits et services",
        "CATALOGUE PRODUITS", "Référentiel produits et prix de vente",
        "Référence|14; Produit|26; Catégorie|16|text|opt=Logiciel,Service,Matériel,Formation,Abonnement; "
        "Prix de vente|14|currency; Unité|10; Statut|12|text|opt=Actif,Inactif",
        [["PRO-001", "Pro Suite Desktop", "Logiciel", 8500, "Licence", "Actif"],
         ["PRO-002", "Maintenance annuelle", "Service", 12000, "Forfait", "Actif"]],
        accent="0F766E", formatting={"conditional": "statut_3"}))

    # ══════════════════════════════════════════════════════════════════════
    #  STOCK
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "inventaire", "Inventaire", "Stock",
        "Comptage physique et analyse des écarts",
        "INVENTAIRE", "Inventaire physique annuel",
        "N°|8|number; Article|26; Emplacement|16; Qté théorique|13|number; "
        "Qté réelle|13|number; Écart|12|number; Statut|12|text|opt=Conforme,Écart,Manquant",
        [[1, "Bureau ergonomique", "RDC-A02", 20, 19, None, "Écart"],
         [2, "Chaise de bureau", "RDC-A03", 40, 40, None, "Conforme"]],
        accent="0F766E", display={"show_row_numbers": True}))
    t.append(_T(
        "gestion-stock", "Gestion du stock", "Stock",
        "Niveau de stock et seuils d'alerte",
        "GESTION DU STOCK", "Niveau de stock et seuils d'alerte",
        "Référence|14; Produit|26; Quantité|12|number; Seuil|10|number; "
        "Prix unitaire|13|currency; Valeur stock|14|currency|total; Statut|12|text|opt=OK,LOW,Surstock",
        [["STK-001", "Cartouches HP 303A", 45, 20, 190, 8550, "OK"],
         ["STK-002", "Rame papier A4", 8, 25, 45, 360, "LOW"]],
        accent="0F766E", formatting={"conditional": "alert_low_stock"},
        display={"show_row_numbers": True}))
    t.append(_T(
        "entrees-stock", "Entrées de stock", "Stock",
        "Réception des marchandises et bons de livraison fournisseur",
        "ENTRÉES DE STOCK", "Journal des réceptions fournisseurs",
        "Date|14|date; Référence|14; Produit|24; Fournisseur|20; "
        "Quantité|12|number; Prix achat|13|currency; Bon livraison|16",
        [["2026-09-01", "STK-001", "Cartouches HP 303A", "BureauPlus", 25, 150, "BL-2201"],
         ["2026-09-02", "STK-002", "Rame papier A4", "BureauPlus", 40, 35, "BL-2202"]],
        accent="0F766E"))
    t.append(_T(
        "sorties-stock", "Sorties de stock", "Stock",
        "Sorties de stock et affectation aux destinataires",
        "SORTIES DE STOCK", "Journal des sorties de stock",
        "Date|14|date; Référence|14; Produit|24; Destinataire|20; "
        "Quantité|12|number; Motif|18; Bon sortie|14",
        [["2026-09-01", "STK-001", "Cartouches HP 303A", "Service RH", 5, "Usage interne", "BS-101"],
         ["2026-09-02", "STK-003", "Clavier sans fil", "Client Atlas", 8, "Vente", "BS-102"]],
        accent="0F766E"))
    t.append(_T(
        "stock-minimum", "Alertes stock minimum", "Stock",
        "Réapprovisionnement déclenché par les seuils",
        "ALERTES STOCK MINIMUM", "Produits à réapprovisionner",
        "Produit|26; Stock actuel|13|number; Seuil minimum|14|number; "
        "Quantité à commander|18|number; Délai|12; Fournisseur|20",
        [["Rame papier A4", 8, 25, 40, "3 jours", "BureauPlus"],
         ["Toner HP 26A", 4, 10, 20, "5 jours", "SoftWay"]],
        accent="0F766E", formatting={"conditional": "alert_low_stock"},
        display={"show_row_numbers": True}))
    t.append(_T(
        "mouvements", "Entrées / sorties stock", "Stock",
        "Journal détaillé des mouvements de stock",
        "ENTRÉES / SORTIES STOCK", "Journal détaillé des mouvements",
        "Date|14|date; Produit|26; Type|12|text|opt=Entrée,Sortie,Retour,Ajustement; "
        "Quantité|12|number; Stock après|12|number; Responsable|18",
        [["2026-09-01", "Cartouches HP 303A", "Entrée", 25, 70, "K. Idrissi"],
         ["2026-09-02", "Rame papier A4", "Sortie", 5, 33, "Y. El Amrani"]],
        accent="0F766E", display={"show_row_numbers": True}))
    t.append(_T(
        "prix-produits", "Grille tarifaire", "Produits",
        "Calcul des prix de vente à partir des coûts et marges",
        "GRILLE TARIFAIRE", "Calcul des prix de vente",
        "Produit|26; Coût achat|13|currency; Marge %|10|percent; "
        "Prix HT|13|currency; TVA|10|percent; Prix TTC|14|currency|total",
        [["Pro Suite Desktop", 5200, 0.35, None, 0.20, None],
         ["Module Stock Expert", 2400, 0.40, None, 0.20, None]],
        accent="0F766E"))

    # ══════════════════════════════════════════════════════════════════════
    #  FINANCE
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "budget-mensuel", "Budget mensuel", "Finance",
        "Comparaison budget prévu / réel par catégorie",
        "BUDGET MENSUEL", "Budget mensuel par catégorie",
        "Catégorie|20|text|opt=Loyer,Salaires,Fournitures,Marketing,Transport,Autre; "
        "Prévu|14|currency|total; Réel|14|currency|total; Écart|14|currency|total; % Utilisé|12|percent",
        [["Salaires", 45000, 43200, None, 0.96],
         ["Loyer", 10000, 10000, None, 1.00],
         ["Fournitures", 5000, 3750, None, 0.75]],
        accent="4338CA",
        formatting={"conditional": "over_budget",
                    "chart": {"type": "pie", "title": "Réel par catégorie",
                              "category_col": "A", "value_col": "C"}},
        display={"show_row_numbers": True}))
    t.append(_T(
        "budget-annuel", "Budget annuel", "Finance",
        "Plan budgétaire annuel réparti par trimestre",
        "BUDGET ANNUEL", "Prévision budgétaire par trimestre",
        "Poste|22; T1|13|currency; T2|13|currency; T3|13|currency; "
        "T4|13|currency; Total annuel|16|currency|total; Réalisé|14|currency|total",
        [["Salaires", 130000, 130000, 135000, 135000, None, None],
         ["Marketing", 25000, 30000, 28000, 35000, None, None]],
        accent="4338CA", display={"show_row_numbers": True}))
    t.append(_T(
        "depenses", "Suivi des dépenses", "Finance",
        "Enregistrement et suivi des dépenses",
        "SUIVI DES DÉPENSES", "Gestion des dépenses du mois",
        "Date|14|date; Catégorie|18|text|opt=Loyer,Fournitures,Salaires,Transport,Services,Autre; "
        "Description|30; Montant|14|currency|total; Mode de paiement|16|text|opt=Carte,Virement,Espèces,Chèque; Statut|12",
        [["2026-09-01", "Loyer", "Loyer local commercial", 9500, "Virement", "Payé"],
         ["2026-09-02", "Fournitures", "Cartouches et papier", 780, "Carte", "Payé"]],
        accent="4338CA"))
    t.append(_T(
        "revenus", "Suivi des revenus", "Finance",
        "Enregistrement des recettes et revenus",
        "SUIVI DES REVENUS", "Gestion des revenus du mois",
        "Date|14|date; Source|24|text|opt=Ventes,Prestations,Abonnements,Honoraires,Autre; "
        "Description|30; Montant|14|currency|total; Méthode|14|text|opt=Virement,Carte,Espèces,Chèque; Statut|12",
        [["2026-09-01", "Ventes", "Vente Pro Suite Desktop", 8500, "Virement", "Perçu"],
         ["2026-09-02", "Prestations", "Mission conseil", 12000, "Virement", "Perçu"]],
        accent="4338CA"))
    t.append(_T(
        "tresorerie", "Trésorerie", "Finance",
        "Suivi des encaissements, décaissements et solde",
        "TRÉSORERIE", "Mouvements de trésorerie et solde",
        "Date|14|date; Libellé|26; Encaissement|14|currency|total; "
        "Décaissement|14|currency|total; Solde|14|currency; Compte|16",
        [["2026-09-01", "Report initial", 0, 0, 12500, "Banque principale"],
         ["2026-09-02", "Règlement client", 16200, 0, None, "Banque principale"]],
        accent="4338CA", display={"show_row_numbers": True}))
    t.append(_T(
        "dettes", "Suivi des dettes", "Finance",
        "Gestion des dettes et échéances de remboursement",
        "SUIVI DES DETTES", "Dettes et remboursements",
        "Créancier|22; Objet|24; Montant initial|15|currency|total; "
        "Remboursé|14|currency|total; Solde dû|14|currency|total; Échéance|14|date",
        [["Banque X", "Prêt d'équipement", 120000, 40000, None, "2027-06-30"],
         ["Fournisseur Y", "Facture fournisseur", 18000, 9000, None, "2026-10-15"]],
        accent="4338CA", display={"show_row_numbers": True}))
    t.append(_T(
        "creances", "Suivi des créances", "Finance",
        "Créances clients et relances de retard",
        "SUIVI DES CRÉANCES", "Créances clients et retards",
        "Client|22; Facture|12; Montant|14|currency|total; "
        "Encaissé|14|currency|total; Reste|14|currency|total; Retard|12|number",
        [["Atlas Industries", "FAC-001", 16200, 16200, None, 0],
         ["Medis Pharma", "FAC-002", 14400, 5000, None, 12]],
        accent="4338CA", display={"show_row_numbers": True}))
    t.append(_T(
        "rapport-financier", "Rapport financier", "Finance",
        "Synthèse des entrées et sorties de la période",
        "RAPPORT FINANCIER", "Situation financière du mois",
        "Date|14|date; Description|30; Entrées|14|currency|total; "
        "Sorties|14|currency|total; Solde|14|currency; Notes|24",
        [["2026-09-01", "Report du mois précédent", 0, 0, 12500, "Solde initial"],
         ["2026-09-02", "Ventes produits", 8500, 0, 21000, ""]],
        accent="4338CA", ttype="REPORT", display={"show_row_numbers": True}))
    t.append(_T(
        "comptabilite", "Comptabilité simple", "Finance",
        "Journal comptable débit / crédit avec solde",
        "COMPTABILITÉ SIMPLE", "Journal des écritures comptables",
        "Date|14|date; Compte|14; Libellé|30; Débit|14|currency|total; "
        "Crédit|14|currency|total; Solde|14|currency",
        [["2026-09-01", "512", "Achat fournitures", 780, 0, None],
         ["2026-09-02", "411", "Vente client", 0, 16200, None]],
        accent="4338CA", display={"show_row_numbers": True}))

    # ══════════════════════════════════════════════════════════════════════
    #  PLANNING (section 7 — 24 genuinely different planners)
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "planning-mensuel", "Planning mensuel", "Planning",
        "Planification des activités du mois",
        "PLANNING MENSUEL", "Planning des activités — Septembre 2026",
        "Jour|12|text|opt=Lundi,Mardi,Mercredi,Jeudi,Vendredi,Samedi,Dimanche; "
        "Date|14|date; Matin|26; Après-midi|26; Responsable|18; Statut|12",
        [["Lundi", "2026-09-01", "Réunion d'équipe", "Présentation projet", "Y. El Amrani", "Terminé"],
         ["Mardi", "2026-09-02", "Visite client", "Rédaction devis", "S. Benali", "Planifié"]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-hebdo", "Planning hebdomadaire", "Planning",
        "Planning de la semaine par créneaux",
        "PLANNING HEBDOMADAIRE", "Semaine du 21 au 25 septembre 2026",
        "Jour|12; Début|10; Fin|10; Tâche|30; Responsable|18; "
        "Priorité|12|text|opt=Haute,Moyenne,Basse; Statut|12",
        [["Lundi", "08:30", "10:00", "Revue de sprint", "Y. El Amrani", "Haute", "Terminé"],
         ["Mardi", "10:30", "12:00", "Développement module", "K. Idrissi", "Haute", "En cours"]],
        accent="0E7490", ttype="PLANNING",
        planning={
            "enabled": True,
            "person_name": "ALLALI FATIMA ZAHRA",
            "practitioner": "ALLALI FATIMA ZAHRA",
            "title": "Planning hebdomadaire",
            "start_date": "2026-09-21",
            "end_date": "2026-09-25",
            "days": ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"],
            "time_slots": ["08:15", "09:00", "09:45", "10:30", "11:15",
                           "12:30", "13:15", "14:00", "14:45", "15:30"],
            "assignments": [
                ["Lundi", "08:15", "NASROUNA MOUAD"],
                ["Mardi", "08:15", "MOUGUINA MERYEM"],
                ["Mercredi", "08:15", "NASROUNA MOUAD"],
                ["Jeudi", "08:15", "MOUGUINA MERYEM"],
                ["Vendredi", "08:15", "NASROUNA MOUAD"],

                ["Lundi", "09:00", "LAKHDAR MHAMED"],
                ["Mardi", "09:00", "LAKHDAR MHAMED"],
                ["Mercredi", "09:00", "LAKHDAR MHAMED"],
                ["Jeudi", "09:00", "LAKHDAR MHAMED"],
                ["Vendredi", "09:00", "LAKHDAR MHAMED"],

                ["Lundi", "09:45", "CHOUFANI AHMED"],
                ["Mardi", "09:45", ["KERRY AICHA", "CHOUFANI AHMED"]],
                ["Mercredi", "09:45", "BOURAINE ABDERRAHIM"],
                ["Jeudi", "09:45", ["KERRY AICHA", "CHOUFANI AHMED"]],
                ["Vendredi", "09:45", ["BOURAINE ABDERRAHIM", "FAIQ AMINA"]],

                ["Lundi", "10:30", "MOUTAABID MERYEM"],
                ["Mardi", "10:30", "SAMOUH YASSINE"],
                ["Mercredi", "10:30", "AHMITO AICHA"],
                ["Jeudi", "10:30", "SAMOUH YASSINE"],
                ["Vendredi", "10:30", "AHMITO AICHA"],

                ["Lundi", "11:15", "FAROUSSI MERIEM"],
                ["Mardi", "11:15", "FAROUSSI MERIEM"],
                ["Mercredi", "11:15", ["MOUTAABID MERYEM", "FAROUSSI MERIEM"]],
                ["Jeudi", "11:15", "FAROUSSI MERIEM"],
                ["Vendredi", "11:15", "FAROUSSI MERIEM"],

                ["Lundi", "12:30", "AAMIR HANAN"],
                ["Mardi", "12:30", "ZEROUAL RITAJ"],
                ["Mercredi", "12:30", "AAMIR HANAN"],
                ["Jeudi", "12:30", "ZEROUAL RITAJ"],
                ["Vendredi", "12:30", "ZEROUAL RITAJ"],

                ["Lundi", "13:15", ["CHOUFANI AHMED", "LAKHDAR MHAMED"]],
                ["Mardi", "13:15", ["BOURAINE ABDERRAHIM", "LAKHDAR MHAMED"]],
                ["Mercredi", "13:15", "LAKHDAR MHAMED"],
                ["Jeudi", "13:15", ["BOURAINE ABDERRAHIM", "LAKHDAR MHAMED"]],
                ["Vendredi", "13:15", "LAKHDAR MHAMED"],

                ["Lundi", "14:00", "YAHIA FATIMA"],
                ["Mardi", "14:00", "CHOUFANI AHMED"],
                ["Mercredi", "14:00", "CHOUFANI AHMED"],
                ["Jeudi", "14:00", "CHOUFANI AHMED"],
                ["Vendredi", "14:00", "CHOUFANI AHMED"],

                ["Lundi", "14:45", "FAROUSSI MERIEM"],
                ["Mardi", "14:45", "ENNASRATI GHITA"],
                ["Mercredi", "14:45", "FAIQ AMINA"],
                ["Jeudi", "14:45", "ENNASRATI GHITA"],
                ["Vendredi", "14:45", "RACHIDI MOHAMED"],

                ["Lundi", "15:30", "FAROUSSI MERIEM"],
                ["Mardi", "15:30", "FAROUSSI MERIEM"],
                ["Mercredi", "15:30", "FAROUSSI MERIEM"],
                ["Jeudi", "15:30", "FAROUSSI MERIEM"],
                ["Vendredi", "15:30", "FAROUSSI MERIEM"],
            ],
            "markers": ["E76F51", "2A9D8F", "E9C46A", "3D6B9E"],
        }))
    t.append(_T(
        "planning-quotidien", "Planning quotidien", "Planning",
        "Organisation heure par heure de la journée",
        "PLANNING QUOTIDIEN", "Journée du 01 septembre 2026",
        "Heure|12; Activité|32; Lieu|18; Durée|10|number; "
        "Priorité|12|text|opt=Haute,Moyenne,Basse; Fait|10|text|opt=Oui,Non",
        [["08:30", "Réunion de service", "Salle A", 1, "Haute", "Oui"],
         ["10:00", "Traitement des dossiers", "Bureau", 2, "Moyenne", "Non"]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-annuel", "Planning annuel", "Planning",
        "Vue annuelle des événements et objectifs",
        "PLANNING ANNUEL", "Événements et objectifs de l'année",
        "Mois|14; Événement|28; Responsable|18; Objectif|28; "
        "Budget|14|currency|total; Statut|12",
        [["Janvier", "Lancement nouvelle gamme", "Y. El Amrani", "500 unités vendues", 45000, "Planifié"],
         ["Février", "Campagne marketing", "S. Benali", "10 000 impressions", 20000, "Planifié"]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-equipe", "Planning équipe", "Planning",
        "Répartition des missions et de la charge des équipes",
        "PLANNING ÉQUIPE", "Missions et charge des équipes",
        "Équipe|18; Chef de projet|18; Effectif|10|number; Mission|28; "
        "Période|14; Avancement|12|percent; Statut|12",
        [["Équipe Dev", "K. Idrissi", 5, "Refonte application", "Septembre", 0.45, "En cours"],
         ["Équipe Vente", "S. Benali", 3, "Prospection régionale", "Septembre", 0.30, "En cours"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-employes", "Planning employés", "Planning",
        "Horaires de travail des employés avec pauses et total",
        "PLANNING EMPLOYÉS", "Horaires de travail du personnel",
        "Employé|20; Date|14|date; Jour|12; Heure début|12; Heure fin|12; "
        "Pause|10; Total heures|12|number; Statut|12",
        [["Youssef El Amrani", "2026-09-01", "Lundi", "08:30", "17:30", "1h00", 8, "Présent"],
         ["Salma Benali", "2026-09-01", "Lundi", "09:00", "18:00", "1h00", 8, "Présent"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-conges", "Planning des congés", "Planning",
        "Planification des congés et des remplacements",
        "PLANNING DES CONGÉS", "Congés du personnel et remplacements",
        "Employé|20; Service|16; Type congé|14|text|opt=Annuel,Maladie,Exceptionnel,Sans solde; "
        "Date début|14|date; Date fin|14|date; Nombre jours|12|number; Statut|12; Remplaçant|18",
        [["Salma Benali", "Finance", "Annuel", "2026-09-15", "2026-09-25", 9, "Validé", "K. Idrissi"],
         ["Karim Idrissi", "Informatique", "Maladie", "2026-09-03", "2026-09-05", 3, "Validé", "Y. El Amrani"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-horaires", "Planning des horaires", "Planning",
        "Grille hebdomadaire des heures de présence",
        "PLANNING DES HORAIRES", "Grille hebdomadaire de présence",
        "Employé|20; Lundi|12; Mardi|12; Mercredi|12; Jeudi|12; "
        "Vendredi|12; Samedi|12; Total|12|number",
        [["Youssef El Amrani", "8h-17h", "8h-17h", "8h-17h", "8h-17h", "8h-12h", "Repos", 40],
         ["Salma Benali", "9h-18h", "9h-18h", "9h-18h", "9h-18h", "9h-13h", "Repos", 40]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-rendezvous", "Planning des rendez-vous", "Planning",
        "Agenda des rendez-vous clients",
        "PLANNING DES RENDEZ-VOUS", "Agenda des rendez-vous",
        "Date|14|date; Heure|10; Client|22; Téléphone|16; Objet|26; "
        "Lieu|18; Statut|12|text|opt=Confirmé,En attente,Annulé; Notes|24",
        [["2026-09-03", "10:00", "Atlas Industries", "06 61 00 11 22", "Présentation offre", "Siège", "Confirmé", ""],
         ["2026-09-03", "15:30", "Medis Pharma", "06 62 33 44 55", "Négociation contrat", "Téléphone", "En attente", ""]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-reunions", "Planning des réunions", "Planning",
        "Calendrier des réunions et ordres du jour",
        "PLANNING DES RÉUNIONS", "Calendrier des réunions",
        "Date|14|date; Heure|10; Objet|26; Participants|24; Salle|14; "
        "Durée|10|number; Ordre du jour|30",
        [["2026-09-05", "09:00", "Comité de direction", "Direction", "Salle A", 2, "Budget, RH, Ventes"],
         ["2026-09-08", "14:00", "Point projet", "Équipe Dev", "Salle B", 1, "Avancement, risques"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-taches", "Planning des tâches", "Planning",
        "Répartition des tâches sur la semaine",
        "PLANNING DES TÂCHES", "Répartition hebdomadaire des tâches",
        "Tâche|30; Jour|12; Créneau|14; Responsable|18; Durée|10|number; "
        "Priorité|12|text|opt=Haute,Moyenne,Basse; Statut|12",
        [["Préparer le rapport mensuel", "Lundi", "Matin", "S. Benali", 3, "Haute", "En cours"],
         ["Mettre à jour le site", "Mardi", "Après-midi", "K. Idrissi", 4, "Moyenne", "À faire"]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-projet", "Planning de projet", "Planning",
        "Phases, activités et livrables d'un projet",
        "PLANNING DE PROJET", "Phases et livrables du projet",
        "Phase|18; Activité|28; Responsable|18; Date début|14|date; "
        "Date fin|14|date; Livrable|24; Avancement|12|percent",
        [["Conception", "Rédaction du cahier des charges", "K. Idrissi", "2026-09-01", "2026-09-10", "CDC validé", 0.80],
         ["Réalisation", "Développement module 1", "Y. El Amrani", "2026-09-11", "2026-09-30", "Module livré", 0.35]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-production", "Planning de production", "Planning",
        "Ordonnancement des ordres de fabrication",
        "PLANNING DE PRODUCTION", "Ordres de fabrication et cadences",
        "Machine|16; Produit|22; OF|12; Quantité|12|number; "
        "Date début|14|date; Date fin|14|date; Cadence|12|number; Statut|12",
        [["Ligne 1", "Réf. A100", "OF-201", 500, "2026-09-01", "2026-09-03", 170, "En cours"],
         ["Ligne 2", "Réf. B220", "OF-202", 300, "2026-09-04", "2026-09-06", 100, "Planifié"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-formation", "Planning de formation", "Planning",
        "Sessions de formation et participants",
        "PLANNING DE FORMATION", "Calendrier des formations",
        "Formation|26; Formateur|18; Date|14|date; Durée|10|number; "
        "Participants|12|number; Lieu|16; Statut|12",
        [["Excel avancé", "M. Alaoui", "2026-09-12", 2, 12, "Salle info", "Confirmée"],
         ["Cybersécurité", "S. Berrada", "2026-09-19", 1, 20, "Amphi", "Planifiée"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-scolaire", "Planning scolaire", "Planning",
        "Progression pédagogique de la période",
        "PLANNING SCOLAIRE", "Progression pédagogique",
        "Période|16; Matière|18; Enseignant|18; Classe|12; Salle|12; "
        "Objectif|30; Évaluation|14",
        [["Semaine 1", "Mathématiques", "M. Tazi", "2A", "S12", "Équations du 1er degré", "Devoir"],
         ["Semaine 2", "Physique", "Mme Rami", "2B", "Labo 1", "Forces et mouvements", "Contrôle"]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-cours", "Planning des cours", "Planning",
        "Emploi du temps des cours par créneau",
        "PLANNING DES COURS", "Emploi du temps des enseignants",
        "Jour|12; Heure|10; Matière|20; Enseignant|18; Salle|12; "
        "Classe|12; Durée|10|number",
        [["Lundi", "08:00", "Mathématiques", "M. Tazi", "S12", "2A", 2],
         ["Lundi", "10:00", "Informatique", "Mme Alami", "Labo 2", "1B", 2]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-examens", "Planning des examens", "Planning",
        "Calendrier des épreuves et surveillance",
        "PLANNING DES EXAMENS", "Calendrier des épreuves",
        "Date|14|date; Heure|10; Matière|20; Salle|12; Surveillant|18; "
        "Classe|12; Durée|10|number",
        [["2026-09-21", "09:00", "Mathématiques", "Amphi", "M. Tazi", "2A", 2],
         ["2026-09-22", "14:00", "Physique", "Salle 5", "Mme Rami", "2B", 3]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-evenements", "Planning des événements", "Planning",
        "Organisation et suivi des événements planifiés",
        "PLANNING DES ÉVÉNEMENTS", "Événements de la période",
        "Date|14|date; Événement|26; Lieu|18; Responsable|18; "
        "Invités|12|number; Budget|14|currency|total; Statut|12",
        [["2026-09-15", "Journée portes ouvertes", "Siège", "S. Benali", 120, 25000, "Confirmé"],
         ["2026-09-28", "Séminaire clients", "Hôtel Atlas", "Y. El Amrani", 60, 45000, "Planifié"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-ressources", "Planning des ressources", "Planning",
        "Affectation des ressources et disponibilités",
        "PLANNING DES RESSOURCES", "Affectation des ressources",
        "Ressource|22; Type|14; Disponibilité|16; Affectation|22; "
        "Date début|14|date; Date fin|14|date; Statut|12",
        [["Salle de réunion A", "Salle", "Disponible", "Réunion direction", "2026-09-05", "2026-09-05", "Réservée"],
         ["Vidéoprojecteur", "Matériel", "Disponible", "Formation", "2026-09-12", "2026-09-12", "Réservé"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-vehicules", "Planning des véhicules", "Planning",
        "Utilisation et affectation du parc de véhicules",
        "PLANNING DES VÉHICULES", "Affectation des véhicules",
        "Véhicule|16; Immatriculation|14; Chauffeur|18; Trajet|22; "
        "Date départ|14|date; Date retour|14|date; Statut|12",
        [["Fourgon 1", "12345-A-1", "Omar Fassi", "Casablanca → Rabat", "2026-09-03", "2026-09-03", "En mission"],
         ["Berline 2", "67890-B-2", "Ali Mansouri", "Rabat → Marrakech", "2026-09-04", "2026-09-05", "Planifié"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-livraisons", "Planning des livraisons", "Planning",
        "Tournées et créneaux de livraison",
        "PLANNING DES LIVRAISONS", "Tournées de livraison",
        "Date|14|date; N° commande|14; Client|20; Adresse|24; "
        "Créneau|14; Livreur|16; Véhicule|12; Statut|12",
        [["2026-09-03", "CMD-001", "Atlas Industries", "Zone industrielle", "09:00-11:00", "Omar Fassi", "F-1", "Livré"],
         ["2026-09-03", "CMD-002", "Medis Pharma", "Avenue Hassan II", "14:00-16:00", "Ali Mansouri", "B-2", "En route"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-maintenance", "Planning de maintenance", "Planning",
        "Maintenances préventives et interventions techniques",
        "PLANNING DE MAINTENANCE", "Équipements et interventions",
        "Équipement|22; Type maintenance|18; Date prévue|14|date; Technicien|18; "
        "Priorité|12|text|opt=Haute,Moyenne,Basse; Statut|12; Prochaine maintenance|16|date; Notes|24",
        [["Climatisation siège", "Préventive", "2026-09-10", "K. Idrissi", "Moyenne", "Planifiée", "2026-12-10", ""],
         ["Serveur principal", "Corrective", "2026-09-04", "Y. El Amrani", "Haute", "En cours", "2026-10-04", "Remplacement disque"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))
    t.append(_T(
        "planning-travail", "Planning de travail", "Planning",
        "Rotation des équipes matin, après-midi et nuit",
        "PLANNING DE TRAVAIL", "Rotation des équipes",
        "Semaine|12; Employé|20; Poste|18; Matin|12; Après-midi|12; "
        "Nuit|12; Heures totales|14|number",
        [["S38", "Youssef El Amrani", "Superviseur", "X", "-", "-", 40],
         ["S38", "Salma Benali", "Opératrice", "-", "X", "-", 40]],
        accent="0E7490", ttype="PLANNING"))
    t.append(_T(
        "planning-commercial", "Planning commercial", "Planning",
        "Objectifs de visites et suivi terrain",
        "PLANNING COMMERCIAL", "Visites et objectifs commerciaux",
        "Semaine|12; Commercial|18; Client cible|22; Objectif visites|14|number; "
        "Visites réalisées|14|number; RDV|10|number; Statut|12",
        [["S36", "S. Benali", "Atlas Industries", 8, 6, 3, "En cours"],
         ["S36", "Y. El Amrani", "Medis Pharma", 6, 6, 4, "Atteint"]],
        accent="0E7490", ttype="PLANNING", display={"show_row_numbers": True}))

    # ══════════════════════════════════════════════════════════════════════
    #  RAPPORTS
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "rapport-mensuel", "Rapport mensuel", "Rapports",
        "Tableau de bord des indicateurs du mois",
        "RAPPORT MENSUEL", "Performance — Septembre 2026",
        "Indicateur|26; Mois|14|text|opt=Janvier,Février,Mars,Avril,Mai,Juin,Juillet,Août,Septembre,Octobre,Novembre,Décembre; "
        "Valeur|14|number; Objectif|14|number; Atteint|12|percent; Statut|12|text|opt=OK,En retard,Critique",
        [["Chiffre d'affaires", "Septembre", 186000, 200000, 0.93, "En retard"],
         ["Nouveaux clients", "Septembre", 12, 10, 1.20, "OK"]],
        accent="7C3AED", ttype="REPORT"))
    t.append(_T(
        "rapport-activite", "Rapport d'activité", "Rapports",
        "Journal des activités et de leurs résultats",
        "RAPPORT D'ACTIVITÉ", "Synthèse des activités du service",
        "Date|14|date; Activité|28; Responsable|18; Durée (h)|12|number; "
        "Résultat|20; Commentaire|30",
        [["2026-09-01", "Prospection commerciale", "S. Benali", 4, "3 RDV", "Bon contact client"],
         ["2026-09-02", "Développement", "K. Idrissi", 7, "Module v2", "Livraison partielle"]],
        accent="7C3AED", ttype="REPORT"))
    t.append(_T(
        "tableau-bord", "Tableau de bord", "Rapports",
        "Indicateurs clés de performance de l'entreprise",
        "TABLEAU DE BORD", "Indicateurs clés du mois",
        "Indicateur|24; Période|14; Valeur|14|number; Évolution|12|percent; "
        "Objectif|14|number; Statut|12|text|opt=OK,En retard,Critique",
        [["CA mensuel", "Sept 2026", 186000, 0.12, 200000, "En retard"],
         ["Marge brute", "Sept 2026", 56, 0.04, 60, "OK"]],
        accent="7C3AED", ttype="DASHBOARD",
        formatting={"chart": {"type": "bar", "title": "Indicateurs clés",
                              "category_col": "A", "value_col": "C",
                              "bar_color": "7C3AED", "legend": False,
                              "gridlines": True, "width": 20, "height": 8}},
        display={"show_row_numbers": True}))
    t.append(_T(
        "rapport-ventes", "Rapport des ventes", "Rapports",
        "Performance commerciale par région",
        "RAPPORT DES VENTES", "Ventes par région",
        "Région|18; Ventes|16|currency|total; Objectif|16|currency|total; "
        "Réalisé|12|percent; Écart|14|currency|total; Part marché|14|percent",
        [["Casablanca-Settat", 98000, 100000, 0.98, None, 0.42],
         ["Rabat-Salé", 52000, 50000, 1.04, None, 0.23]],
        accent="7C3AED", ttype="REPORT"))
    t.append(_T(
        "rapport-rh", "Rapport RH", "Rapports",
        "Indicateurs sociaux par service",
        "RAPPORT RH", "Indicateurs des ressources humaines",
        "Service|18; Effectif|10|number; Embauches|12|number; Départs|10|number; "
        "Absentéisme|12|percent; Masse salariale|16|currency|total",
        [["Informatique", 12, 2, 1, 0.04, 186000],
         ["Finance", 8, 1, 0, 0.02, 112000]],
        accent="7C3AED", ttype="REPORT"))

    # ══════════════════════════════════════════════════════════════════════
    #  COMMUNICATION
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "communication-interne", "Communication interne", "Communication",
        "Suivi des actions de communication interne",
        "COMMUNICATION INTERNE", "Actions de communication interne",
        "Date|14|date; Sujet|28; Destinataires|20; Support|14|text|opt=Email,Affichage,Réunion,Intranet; "
        "Émetteur|16; Priorité|12; Statut|12",
        [["2026-09-01", "Nouvelle procédure congés", "Tous les services", "Email", "RH", "Normale", "Diffusé"],
         ["2026-09-05", "Assemblée générale", "Tout le personnel", "Affichage", "Direction", "Haute", "Planifié"]],
        accent="0369A1"))
    t.append(_T(
        "plan-communication", "Plan de communication", "Communication",
        "Planification des actions et messages clés",
        "PLAN DE COMMUNICATION", "Actions de communication planifiées",
        "Action|26; Cible|18; Canal|14|text|opt=Presse,Réseaux sociaux,Email,Événement; "
        "Message clé|30; Période|14; Budget|14|currency|total; Responsable|18",
        [["Lancement produit", "Grand public", "Réseaux sociaux", "Innovation accessible", "Septembre", 30000, "S. Benali"],
         ["Relations presse", "Journalistes", "Presse", "Nouvelle implantation", "Octobre", 15000, "Y. El Amrani"]],
        accent="0369A1", ttype="REPORT"))
    t.append(_T(
        "registre-courrier", "Registre du courrier", "Communication",
        "Enregistrement du courrier entrant et sortant",
        "REGISTRE DU COURRIER", "Courrier entrant et sortant",
        "N°|8; Date|14|date; Expéditeur|22; Destinataire|22; Objet|28; "
        "Type|12|text|opt=Entrant,Sortant; Référence|14; Suite donnée|20",
        [[1, "2026-09-01", "Ministère", "Direction", "Demande de documents", "Entrant", "MC-101", "En traitement"],
         [2, "2026-09-02", "Direction", "Client Atlas", "Réponse contractuelle", "Sortant", "MC-102", "Envoyé"]],
        accent="0369A1", ttype="FORM", display={"show_row_numbers": True}))
    t.append(_T(
        "suivi-appels", "Suivi des appels", "Communication",
        "Journal des appels reçus et émis",
        "SUIVI DES APPELS", "Journal téléphonique",
        "Date|14|date; Heure|10; Appelant|20; Numéro|16; Motif|24; "
        "Interlocuteur|18; Durée|10|number; Résultat|18",
        [["2026-09-01", "09:20", "Atlas Industries", "06 61 00 11 22", "Demande de devis", "S. Benali", 8, "Devis envoyé"],
         ["2026-09-01", "11:05", "Medis Pharma", "06 62 33 44 55", "Question facturation", "Y. El Amrani", 5, "Résolu"]],
        accent="0369A1", display={"show_row_numbers": True}))

    # ══════════════════════════════════════════════════════════════════════
    #  ÉVÉNEMENTS
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "organisation-evenement", "Organisation événement", "Événements",
        "Tâches préparatoires d'un événement",
        "ORGANISATION ÉVÉNEMENT", "Préparation de l'événement",
        "Tâche|28; Responsable|18; Date limite|14|date; Budget|14|currency|total; "
        "Prestataire|20; Statut|12",
        [["Réserver la salle", "S. Benali", "2026-09-05", 8000, "Hôtel Atlas", "Terminé"],
         ["Impression des badges", "K. Idrissi", "2026-09-10", 1500, "Imprimerie Z", "En cours"]],
        accent="9333EA", display={"show_row_numbers": True}))
    t.append(_T(
        "liste-invites", "Liste des invités", "Événements",
        "Gestion des invitations et des confirmations",
        "LISTE DES INVITÉS", "Invités et réponses",
        "Nom|22; Société|20; Email|26; Téléphone|16; Réponse|12|text|opt=Oui,Non,En attente; "
        "Accompagnants|14|number; Table|8; Régime|14",
        [["Omar Fassi", "Atlas Industries", "o.fassi@atlas.ma", "06 61 00 11 22", "Oui", 1, "T1", "Standard"],
         ["Rania Idrissi", "Medis Pharma", "r.idrissi@medis.ma", "06 62 33 44 55", "En attente", 0, "T2", "Végétarien"]],
        accent="9333EA"))
    t.append(_T(
        "planning-evenement", "Planning événement", "Événements",
        "Déroulé minuté de l'événement",
        "PLANNING ÉVÉNEMENT", "Déroulé de la journée",
        "Heure|10; Activité|28; Intervenant|18; Lieu|16; Durée|10|number; Responsable|18",
        [["09:00", "Accueil des participants", "Hôtesse", "Hall", 1, "S. Benali"],
         ["09:30", "Discours d'ouverture", "Direction", "Amphi", 1, "Y. El Amrani"]],
        accent="9333EA", ttype="PLANNING"))
    t.append(_T(
        "budget-evenement", "Budget événement", "Événements",
        "Comparaison du budget et des dépenses réelles",
        "BUDGET ÉVÉNEMENT", "Budget prévu et dépenses réelles",
        "Poste|22; Prestataire|20; Montant prévu|14|currency|total; "
        "Montant réel|14|currency|total; Écart|14|currency|total; Payé|10|text|opt=Oui,Non",
        [["Salle et traiteur", "Hôtel Atlas", 25000, 26500, None, "Oui"],
         ["Impression", "Imprimerie Z", 2000, 1850, None, "Non"]],
        accent="9333EA", display={"show_row_numbers": True}))
    t.append(_T(
        "prestataires", "Prestataires", "Événements",
        "Fournisseurs et prestataires de l'événement",
        "PRESTATAIRES", "Prestataires et devis",
        "Prestataire|22; Service|20; Contact|16; Téléphone|16; Devis|14|currency|total; Statut|12",
        [["Hôtel Atlas", "Salle et traiteur", "M. Alami", "05 22 11 22 33", 26500, "Confirmé"],
         ["Studio Photo", "Photo et vidéo", "Mme Rami", "06 55 66 77 88", 6000, "Devis reçu"]],
        accent="9333EA"))

    # ══════════════════════════════════════════════════════════════════════
    #  RESSOURCES HUMAINES
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "rh-presence", "Présence du personnel", "Ressources humaines",
        "Pointage quotidien des entrées et sorties",
        "PRÉSENCE DU PERSONNEL", "Pointage quotidien",
        "Matricule|12; Nom|20; Date|14|date; Heure arrivée|12; Heure départ|12; "
        "Heures|10|number; Retard|10; Absence|10",
        [["EMP-001", "El Amrani Youssef", "2026-09-01", "08:32", "17:35", 8, "0:02", "-"],
         ["EMP-002", "Benali Salma", "2026-09-01", "09:10", "18:05", 8, "0:10", "-"]],
        accent="1F4E78"))
    t.append(_T(
        "rh-absences", "Absences", "Ressources humaines",
        "Justification et suivi des absences",
        "ABSENCES", "Suivi et justification des absences",
        "Employé|20; Motif|18; Date début|14|date; Date fin|14|date; "
        "Durée|10|number; Justificatif|14|text|opt=Oui,Non; Statut|12",
        [["Salma Benali", "Maladie", "2026-09-03", "2026-09-05", 3, "Oui", "Justifiée"],
         ["Karim Idrissi", "Personnel", "2026-09-18", "2026-09-18", 1, "Non", "En attente"]],
        accent="1F4E78"))
    t.append(_T(
        "rh-conges", "Gestion des congés", "Ressources humaines",
        "Soldes et demandes de congés",
        "GESTION DES CONGÉS", "Soldes et demandes",
        "Employé|20; Type|14|text|opt=Annuel,Maladie,Exceptionnel; Solde|10|number; "
        "Date début|14|date; Date fin|14|date; Jours pris|12|number; Statut|12; Validation|14",
        [["Youssef El Amrani", "Annuel", 18, "2026-08-10", "2026-08-20", 9, "Pris", "Validé"],
         ["Salma Benali", "Annuel", 12, "2026-09-15", "2026-09-25", 9, "Demandé", "En attente"]],
        accent="1F4E78"))
    t.append(_T(
        "rh-salaires", "Salaires", "Ressources humaines",
        "Éléments de la paie et net à payer",
        "SALAIRES", "Éléments de paie du mois",
        "Matricule|12; Nom|20; Poste|18; Salaire base|14|currency|total; "
        "Primes|12|currency|total; Retenues|12|currency|total; Net à payer|14|currency|total",
        [["EMP-001", "El Amrani Youssef", "Directeur", 18500, 2000, 3200, None],
         ["EMP-002", "Benali Salma", "Comptable", 14200, 1200, 2400, None]],
        accent="1F4E78", display={"show_row_numbers": True}))
    t.append(_T(
        "rh-heures-sup", "Heures supplémentaires", "Ressources humaines",
        "Suivi et valorisation des heures supplémentaires",
        "HEURES SUPPLÉMENTAIRES", "Heures supplémentaires du mois",
        "Employé|20; Date|14|date; Heures normales|14|number; Heures sup|12|number; "
        "Taux|10|percent; Montant|14|currency|total; Validé|10|text|opt=Oui,Non",
        [["Karim Idrissi", "2026-09-05", 8, 3, 1.25, 600, "Oui"],
         ["Salma Benali", "2026-09-12", 8, 2, 1.25, 360, "Non"]],
        accent="1F4E78", display={"show_row_numbers": True}))
    t.append(_T(
        "rh-evaluation", "Évaluation employés", "Ressources humaines",
        "Évaluation annuelle des performances",
        "ÉVALUATION EMPLOYÉS", "Évaluation des performances",
        "Employé|20; Date|14|date; Objectifs atteints|16|percent; Compétences|14|number; "
        "Note globale|12|number; Évaluateur|18; Commentaire|24",
        [["Youssef El Amrani", "2026-09-01", 0.92, 4.5, 4.6, "Direction", "Excellent"],
         ["Karim Idrissi", "2026-09-02", 0.78, 4.0, 3.9, "Y. El Amrani", "À renforcer"]],
        accent="1F4E78"))
    t.append(_T(
        "rh-candidatures", "Candidatures", "Ressources humaines",
        "Suivi des candidatures et entretiens",
        "CANDIDATURES", "Suivi du recrutement",
        "Candidat|22; Poste|20; Date réception|14|date; CV|10|text|opt=Oui,Non; "
        "Entretien|14|date; Note|10|number; Décision|14",
        [["Amine Tazi", "Développeur", "2026-09-01", "Oui", "2026-09-08", 4.2, "Retenu"],
         ["Nadia Rami", "Comptable", "2026-09-02", "Oui", "2026-09-09", 3.5, "En attente"]],
        accent="1F4E78"))

    # ══════════════════════════════════════════════════════════════════════
    #  MARKETING
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "calendrier-contenu", "Calendrier de contenu", "Marketing",
        "Planification éditoriale des contenus",
        "CALENDRIER DE CONTENU", "Planification éditoriale",
        "Date|14|date; Type contenu|16|text|opt=Article,Vidéo,Infographie,Post; Thème|24; "
        "Canal|14; Rédacteur|16; Statut|12; Publication|14|date",
        [["2026-09-03", "Article", "Tendances Excel 2026", "Blog", "S. Benali", "Rédigé", "2026-09-05"],
         ["2026-09-07", "Vidéo", "Tutoriel tableau de bord", "YouTube", "K. Idrissi", "En cours", "2026-09-10"]],
        accent="DB2777"))
    t.append(_T(
        "campagnes", "Campagnes marketing", "Marketing",
        "Pilotage des campagnes et de leurs résultats",
        "CAMPAGNES MARKETING", "Pilotage des campagnes",
        "Campagne|26; Objectif|22; Canal|16; Date début|14|date; "
        "Date fin|14|date; Budget|14|currency|total; Résultats|22",
        [["Rentrée 2026", "Générer des leads", "Email", "2026-09-01", "2026-09-30", 30000, "320 leads"],
         ["Notoriété marque", "Augmenter la visibilité", "Réseaux sociaux", "2026-09-05", "2026-10-05", 20000, "120k impressions"]],
        accent="DB2777"))
    t.append(_T(
        "suivi-leads", "Suivi des leads", "Marketing",
        "Qualification et conversion des leads",
        "SUIVI DES LEADS", "Qualification des prospects",
        "Date|14|date; Nom|20; Source|16|text|opt=Site web,Réseaux sociaux,Email,Salon; "
        "Intérêt|22; Score|10|number; Contact|14; Statut|12",
        [["2026-09-01", "Omar Fassi", "Site web", "Logiciel de gestion", 85, "Qualifié", "Transmis"],
         ["2026-09-02", "Leila Amrani", "Réseaux sociaux", "Formation Excel", 60, "Tiède", "En nurturing"]],
        accent="DB2777"))
    t.append(_T(
        "budget-marketing", "Budget marketing", "Marketing",
        "Répartition et suivi du budget marketing",
        "BUDGET MARKETING", "Suivi budgétaire marketing",
        "Poste|22; Canal|16; Budget prévu|14|currency|total; Dépensé|14|currency|total; "
        "Reste|14|currency|total; ROI|10|percent",
        [["Publicité en ligne", "Ads", 20000, 18000, None, 1.45],
         ["Contenu", "Blog", 12000, 9000, None, 1.20]],
        accent="DB2777"))
    t.append(_T(
        "performance-campagnes", "Performance campagnes", "Marketing",
        "Métriques détaillées des campagnes digitales",
        "PERFORMANCE CAMPAGNES", "Métriques digitales",
        "Campagne|24; Impressions|14|number; Clics|10|number; CTR|10|percent; "
        "Conversions|12|number; Coût|12|currency|total; ROI|10|percent",
        [["Rentrée 2026", 120000, 4800, 0.04, 320, 18000, 1.45],
         ["Notoriété", 98000, 2600, 0.027, 90, 12000, 0.85]],
        accent="DB2777", ttype="REPORT"))

    # ══════════════════════════════════════════════════════════════════════
    #  ÉDUCATION
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "edu-etudiants", "Liste des étudiants", "Éducation",
        "Fichier des étudiants et de leurs tuteurs",
        "LISTE DES ÉTUDIANTS", "Fichier des étudiants",
        "Matricule|12; Nom|16; Prénom|16; Classe|10; Date naissance|14|date; "
        "Tuteur|18; Téléphone|16; Statut|12",
        [["ETU-001", "Tazi", "Amine", "2A", "2008-03-12", "M. Tazi", "06 61 22 33 44", "Inscrit"],
         ["ETU-002", "Rami", "Leila", "1B", "2009-06-25", "Mme Rami", "06 62 44 55 66", "Inscrit"]],
        accent="0F766E"))
    t.append(_T(
        "edu-notes", "Notes des étudiants", "Éducation",
        "Notes par devoir, contrôle et examen",
        "NOTES DES ÉTUDIANTS", "Évaluation continue",
        "Étudiant|20; Matière|16; Devoir|10|number; Contrôle|10|number; "
        "Examen|10|number; Moyenne|10|number; Mention|12",
        [["Amine Tazi", "Mathématiques", 15, 14, 13, None, "Bien"],
         ["Leila Rami", "Mathématiques", 12, 13, 11, None, "Assez bien"]],
        accent="0F766E"))
    t.append(_T(
        "edu-presence", "Présence étudiants", "Éducation",
        "Feuille de présence par séance",
        "PRÉSENCE ÉTUDIANTS", "Feuille de présence",
        "Date|14|date; Étudiant|20; Classe|10; Présent|10|text|opt=Oui,Non,Retard; "
        "Justifié|10|text|opt=Oui,Non; Heures|10|number; Observation|20",
        [["2026-09-01", "Amine Tazi", "2A", "Oui", "-", 2, ""],
         ["2026-09-01", "Leila Rami", "1B", "Retard", "Non", 2, "15 min"]],
        accent="0F766E", ttype="FORM"))
    t.append(_T(
        "edu-planning-revisions", "Planning de révisions", "Éducation",
        "Programme de révision par chapitre et priorité",
        "PLANNING DE RÉVISIONS", "Programme de révision des élèves",
        "Date|14|date; Matière|18; Chapitre|26; Durée|10|number; "
        "Priorité|12|text|opt=Haute,Moyenne,Basse; Fait|10|text|opt=Oui,Non",
        [["2026-09-21", "Mathématiques", "Équations du 1er degré", 2, "Haute", "Non"],
         ["2026-09-22", "Physique", "Forces et mouvements", 1, "Moyenne", "Oui"]],
        accent="0F766E", ttype="PLANNING"))
    t.append(_T(
        "edu-emploi-temps", "Emploi du temps", "Éducation",
        "Grille des créneaux par jour de la semaine",
        "EMPLOI DU TEMPS", "Grille hebdomadaire",
        "Heure|12; Lundi|16; Mardi|16; Mercredi|16; Jeudi|16; Vendredi|16",
        [["08:00", "Maths", "Physique", "Français", "Anglais", "EPS"],
         ["10:00", "Informatique", "Maths", "Histoire", "SVT", "Arts"]],
        accent="0F766E", ttype="PLANNING"))
    t.append(_T(
        "edu-resultats", "Résultats scolaires", "Éducation",
        "Bulletins et décisions de fin de période",
        "RÉSULTATS SCOLAIRES", "Bulletins de la période",
        "Étudiant|20; Moyenne|10|number; Rang|8|number; Décision|14|text|opt=Admis,Redouble,En attente; "
        "Observations|28; Bulletin|12|text|opt=Publié,Brouillon",
        [["Amine Tazi", 14.2, 3, "Admis", "Élève sérieux", "Publié"],
         ["Leila Rami", 11.8, 12, "Admis", "Doit travailler les maths", "Brouillon"]],
        accent="0F766E", ttype="REPORT"))

    # ══════════════════════════════════════════════════════════════════════
    #  LOGISTIQUE
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "log-livraisons", "Suivi des livraisons", "Logistique",
        "Contrôle des livraisons et des statuts",
        "SUIVI DES LIVRAISONS", "Suivi des expéditions clients",
        "N° livraison|14; Client|22; Adresse|26; Date|14|date; "
        "Colis|10|number; Poids|10|number; Transporteur|16; Statut|12",
        [["LIV-001", "Atlas Industries", "Zone industrielle", "2026-09-03", 3, 12, "Chronopost", "Livré"],
         ["LIV-002", "Terra Build", "Route de Rabat", "2026-09-04", 5, 40, "Transporteur local", "En route"]],
        accent="334155"))
    t.append(_T(
        "log-vehicules", "Gestion des véhicules", "Logistique",
        "Fiche et état du parc de véhicules",
        "GESTION DES VÉHICULES", "Parc automobile",
        "Immatriculation|14; Marque|14; Modèle|16; Année|10|number; "
        "Km|12|number; Chauffeur|18; État|12",
        [["12345-A-1", "Renault", "Kangoo", 2021, 85000, "Omar Fassi", "Bon"],
         ["67890-B-2", "Dacia", "Logan", 2019, 142000, "Ali Mansouri", "Entretien"]],
        accent="334155"))
    t.append(_T(
        "log-expeditions", "Expéditions", "Logistique",
        "Suivi des colis expédiés et de leur acheminement",
        "EXPÉDITIONS", "Suivi des colis",
        "Référence|14; Colis|10|number; Destination|22; Poids|10|number; "
        "Date envoi|14|date; Suivi|16; Statut|12",
        [["EXP-001", 2, "Casablanca", 8, "2026-09-03", "CHR-8891", "En transit"],
         ["EXP-002", 1, "Marrakech", 3, "2026-09-04", "CHR-8892", "Livré"]],
        accent="334155"))
    t.append(_T(
        "log-receptions", "Réceptions", "Logistique",
        "Contrôle des marchandises reçues et écarts",
        "RÉCEPTIONS", "Contrôle des réceptions",
        "Date|14|date; Fournisseur|20; Bon livraison|14; Produit|22; "
        "Quantité attendue|16|number; Quantité reçue|14|number; Écart|10|number; Contrôleur|16",
        [["2026-09-03", "BureauPlus", "BL-2201", "Cartouches HP 303A", 25, 25, 0, "K. Idrissi"],
         ["2026-09-04", "SoftWay", "BL-2202", "Claviers sans fil", 20, 18, -2, "Y. El Amrani"]],
        accent="334155", ttype="FORM"))
    t.append(_T(
        "log-maintenance-vehicules", "Maintenance véhicules", "Logistique",
        "Entretien et réparations du parc automobile",
        "MAINTENANCE VÉHICULES", "Entretien du parc",
        "Véhicule|16; Type|16|text|opt=Vidange,Révision,Réparation,Pneus; Date|14|date; "
        "Km|12|number; Garage|18; Coût|12|currency|total; Prochaine|14|date",
        [["12345-A-1", "Vidange", "2026-09-02", 85000, "Garage Central", 650, "2027-01-02"],
         ["67890-B-2", "Pneus", "2026-09-06", 142000, "Pneu Express", 2400, "2027-09-06"]],
        accent="334155"))
    t.append(_T(
        "log-chauffeurs", "Chauffeurs", "Logistique",
        "Fichier des chauffeurs et de leurs disponibilités",
        "CHAUFFEURS", "Fichier des chauffeurs",
        "Nom|18; Permis|12; Téléphone|16; Véhicule|14; Zone|16; "
        "Disponibilité|14; Heures|10|number",
        [["Omar Fassi", "C+EC", "06 61 55 44 33", "12345-A-1", "Nord", "Disponible", 40],
         ["Ali Mansouri", "C", "06 62 66 55 44", "67890-B-2", "Sud", "En mission", 35]],
        accent="334155"))

    # ══════════════════════════════════════════════════════════════════════
    #  IMMOBILIER
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "immo-biens", "Portefeuille de biens", "Immobilier",
        "Répertoire des biens immobiliers",
        "PORTEFEUILLE DE BIENS", "Biens disponibles",
        "Référence|12; Type|12|text|opt=Appartement,Villa,Bureau,Local,Terrain; Adresse|26; "
        "Surface|10|number; Pièces|10|number; Prix|16|currency|total; Statut|12",
        [["IMM-001", "Appartement", "Centre-ville", 85, 3, 750000, "Disponible"],
         ["IMM-002", "Bureau", "Zone d'affaires", 120, 4, 1250000, "Réservé"]],
        accent="1D4ED8"))
    t.append(_T(
        "immo-visites", "Visites immobilières", "Immobilier",
        "Planification et retours des visites",
        "VISITES IMMOBILIÈRES", "Suivi des visites",
        "Date|14|date; Bien|20; Client|20; Téléphone|16; Agent|18; "
        "Retour|22; Statut|12|text|opt=Planifiée,Réalisée,Annulée",
        [["2026-09-05", "IMM-001", "Omar Fassi", "06 61 00 11 22", "S. Benali", "Très intéressé", "Réalisée"],
         ["2026-09-07", "IMM-002", "Leila Amrani", "06 62 33 44 55", "Y. El Amrani", "-", "Planifiée"]],
        accent="1D4ED8"))
    t.append(_T(
        "immo-locataires", "Locataires", "Immobilier",
        "Fichier des locataires et conditions de location",
        "LOCATAIRES", "Fichier des locataires",
        "Nom|20; Bien|18; Loyer|14|currency|total; Charges|12|currency|total; "
        "Date entrée|14|date; Dépôt|14|currency; Statut|12",
        [["Omar Fassi", "IMM-001", 4500, 300, "2025-01-01", 9000, "Actif"],
         ["Leila Amrani", "IMM-003", 6000, 450, "2026-03-01", 12000, "Actif"]],
        accent="1D4ED8"))
    t.append(_T(
        "immo-loyers", "Suivi des loyers", "Immobilier",
        "Encaissement mensuel des loyers et charges",
        "SUIVI DES LOYERS", "Encaissement mensuel",
        "Mois|12; Locataire|20; Bien|18; Loyer|14|currency|total; "
        "Charges|12|currency|total; Payé|14|currency|total; Solde|14|currency|total",
        [["Septembre 2026", "Omar Fassi", "IMM-001", 4500, 300, 4800, None],
         ["Septembre 2026", "Leila Amrani", "IMM-003", 6000, 450, 4000, None]],
        accent="1D4ED8"))

    # ══════════════════════════════════════════════════════════════════════
    #  SERVICES
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "svc-interventions", "Interventions", "Services",
        "Suivi des interventions techniques chez les clients",
        "INTERVENTIONS", "Suivi des interventions",
        "N°|8; Date|14|date; Client|20; Type|16; Technicien|18; "
        "Durée|10|number; Statut|12; Compte rendu|26",
        [[1, "2026-09-03", "Atlas Industries", "Maintenance", "K. Idrissi", 3, "Terminée", "Remplacement pièce"],
         [2, "2026-09-04", "Medis Pharma", "Installation", "Y. El Amrani", 5, "En cours", ""]],
        accent="0E7490", display={"show_row_numbers": True}))
    t.append(_T(
        "svc-clients", "Clients sous contrat", "Services",
        "Contrats de service et planification des visites",
        "CLIENTS SOUS CONTRAT", "Suivi des contrats de service",
        "Client|22; Contrat|16; Service|18; Contact|16; Fréquence|14; "
        "Prochaine visite|16|date; Statut|12",
        [["Atlas Industries", "CTR-101", "Maintenance", "Omar Fassi", "Mensuelle", "2026-10-03", "Actif"],
         ["Medis Pharma", "CTR-102", "Support", "Rania Idrissi", "Trimestrielle", "2026-12-04", "Actif"]],
        accent="0E7490"))
    t.append(_T(
        "svc-tickets", "Tickets de support", "Services",
        "Gestion des demandes d'assistance",
        "TICKETS DE SUPPORT", "Gestion du support client",
        "Ticket|12; Date|14|date; Client|20; Problème|26; Priorité|12|text|opt=Haute,Moyenne,Basse; "
        "Assigné à|16; Résolution|26; Statut|12",
        [["TCK-001", "2026-09-03", "Atlas Industries", "Erreur d'import", "Haute", "K. Idrissi", "Corrigé en 2h", "Résolu"],
         ["TCK-002", "2026-09-04", "Medis Pharma", "Lenteur application", "Moyenne", "Y. El Amrani", "", "En cours"]],
        accent="0E7490"))
    t.append(_T(
        "svc-contrats", "Contrats de service", "Services",
        "Suivi des contrats et renouvellements",
        "CONTRATS DE SERVICE", "Suivi des contrats",
        "Contrat|14; Client|22; Type|16; Début|14|date; Fin|14|date; "
        "Montant|14|currency|total; Renouvellement|14|text|opt=Auto,Manuel,Non",
        [["CTR-101", "Atlas Industries", "Maintenance", "2026-01-01", "2026-12-31", 24000, "Auto"],
         ["CTR-102", "Medis Pharma", "Support", "2026-03-01", "2027-02-28", 18000, "Manuel"]],
        accent="0E7490"))

    # ══════════════════════════════════════════════════════════════════════
    #  PERSONNEL
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "pers-budget", "Budget personnel", "Personnel",
        "Gestion du budget personnel par catégorie",
        "BUDGET PERSONNEL", "Budget personnel du mois",
        "Catégorie|20|text|opt=Logement,Nourriture,Transport,Loisirs,Santé,Épargne; "
        "Budget|14|currency|total; Dépensé|14|currency|total; Reste|14|currency|total; % utilisé|12|percent",
        [["Logement", 3500, 3500, None, 1.00],
         ["Nourriture", 2500, 2200, None, 0.88]],
        accent="4338CA"))
    t.append(_T(
        "pers-depenses", "Dépenses personnelles", "Personnel",
        "Journal des dépenses personnelles",
        "DÉPENSES PERSONNELLES", "Suivi des dépenses quotidiennes",
        "Date|14|date; Catégorie|16; Description|28; Montant|14|currency|total; "
        "Moyen|14|text|opt=Espèces,Carte,Virement; Nécessité|12|text|opt=Oui,Non",
        [["2026-09-01", "Alimentation", "Courses hebdomadaires", 620, "Carte", "Oui"],
         ["2026-09-02", "Loisirs", "Cinéma", 90, "Espèces", "Non"]],
        accent="4338CA"))
    t.append(_T(
        "pers-taches", "Liste de tâches", "Personnel",
        "Liste de tâches personnelles priorisées",
        "LISTE DE TÂCHES", "Tâches personnelles",
        "Tâche|30; Priorité|12|text|opt=Haute,Moyenne,Basse; Date|14|date; "
        "Catégorie|14; Temps estimé|12|number; Fait|10|text|opt=Oui,Non",
        [["Payer les factures", "Haute", "2026-09-05", "Administratif", 1, "Non"],
         ["Prendre rendez-vous médecin", "Moyenne", "2026-09-08", "Santé", 1, "Non"]],
        accent="4338CA"))
    t.append(_T(
        "pers-objectifs", "Objectifs personnels", "Personnel",
        "Suivi des objectifs personnels",
        "OBJECTIFS PERSONNELS", "Mes objectifs",
        "Objectif|28; Catégorie|14; Échéance|14|date; Progression|12|percent; Statut|12",
        [["Lire 12 livres", "Culture", "2026-12-31", 0.58, "En cours"],
         ["Courir un semi-marathon", "Sport", "2026-11-15", 0.40, "En cours"]],
        accent="4338CA"))
    t.append(_T(
        "pers-voyages", "Organisation de voyages", "Personnel",
        "Planification des voyages et des réservations",
        "ORGANISATION DE VOYAGES", "Mes voyages",
        "Destination|20; Dates|16; Transport|14; Hébergement|18; "
        "Budget|14|currency|total; Statut|12",
        [["Marrakech", "10-13 octobre", "Train", "Riad Atlas", 3500, "Réservé"],
         ["Paris", "05-12 décembre", "Avion", "Hôtel Lumière", 12000, "Planifié"]],
        accent="4338CA"))

    # ══════════════════════════════════════════════════════════════════════
    #  ENTREPRISE
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "ent-organigramme", "Organigramme", "Entreprise",
        "Structure hiérarchique de l'entreprise",
        "ORGANIGRAMME", "Structure de l'organisation",
        "Niveau|10|text|opt=Direction,Management,Exécution; Poste|22; Titulaire|20; "
        "Service|18; Rattachement|20; Effectif|10|number",
        [["Direction", "Directeur général", "Y. El Amrani", "Direction", "-", 1],
         ["Management", "Responsable financier", "S. Benali", "Finance", "Direction", 8]],
        accent="1F4E78"))
    t.append(_T(
        "ent-processus", "Cartographie des processus", "Entreprise",
        "Description des processus et de leurs indicateurs",
        "CARTOGRAPHIE DES PROCESSUS", "Processus de l'entreprise",
        "Processus|22; Responsable|18; Entrées|20; Étapes|26; "
        "Sorties|20; Indicateur|18",
        [["Achat", "S. Benali", "Demande interne", "Validation, commande, réception", "Bon de commande", "Délai fournisseur"],
         ["Production", "K. Idrissi", "Matières premières", "Planification, fabrication, contrôle", "Produit fini", "Taux de rebut"]],
        accent="1F4E78", ttype="REPORT"))
    t.append(_T(
        "ent-reunions", "Comptes rendus de réunion", "Entreprise",
        "Décisions et actions issues des réunions",
        "COMPTES RENDUS DE RÉUNION", "Suivi des réunions",
        "Date|14|date; Objet|24; Participants|22; Décisions|26; "
        "Actions|26; Responsable|18; Échéance|14|date",
        [["2026-09-05", "Comité de direction", "Direction", "Validation budget Q4", "Préparer le plan", "S. Benali", "2026-09-20"],
         ["2026-09-08", "Point projet", "Équipe Dev", "Reporter la v2", "Corriger les bugs", "K. Idrissi", "2026-09-15"]],
        accent="1F4E78", ttype="REPORT"))

    # ══════════════════════════════════════════════════════════════════════
    #  DOCUMENTS PROFESSIONNELS  (non-tabular DOCUMENT type)
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "doc-cv", "Curriculum Vitae", "Documents professionnels",
        "CV structuré prêt à personnaliser",
        "CURRICULUM VITAE", "Nom Prénom — Intitulé du poste",
        "Rubrique|20; Détail|48; Période|16",
        [["Expérience", "Directeur administratif — TechniMaroc", "2024 — aujourd'hui"],
         ["Formation", "Master en gestion — Université de Rabat", "2018 — 2020"],
         ["Compétences", "Excel avancé, gestion d'équipe, reporting", ""]],
        ttype="DOCUMENT", accent="334155"))
    t.append(_T(
        "doc-lettre", "Lettre professionnelle", "Documents professionnels",
        "Modèle de lettre administrative ou commerciale",
        "LETTRE PROFESSIONNELLE", "Objet : [à compléter]",
        "Rubrique|18; Texte|60",
        [["En-tête", "Nom de l'entreprise, adresse, contact"],
         ["Corps", "Madame, Monsieur, je vous prie de bien vouloir..."],
         ["Pied", "Formule de politesse et signature"]],
        ttype="DOCUMENT", accent="334155"))
    t.append(_T(
        "doc-contrat", "Contrat", "Documents professionnels",
        "Contrat structuré en articles",
        "CONTRAT", "Contrat n° [à compléter]",
        "Article|12; Intitulé|26; Contenu|50",
        [["Article 1", "Objet", "Le présent contrat a pour objet..."],
         ["Article 2", "Durée", "Le contrat est conclu pour une durée de..."],
         ["Article 3", "Rémunération", "En contrepartie, le client versera..."]],
        ttype="DOCUMENT", accent="334155"))
    t.append(_T(
        "doc-proces-verbal", "Procès-verbal", "Documents professionnels",
        "Compte rendu formel de réunion",
        "PROCÈS-VERBAL", "Réunion du [date]",
        "Point|10|number; Discussion|36; Décision|30; Responsable|18",
        [[1, "Validation du budget prévisionnel", "Approuvé à l'unanimité", "S. Benali"],
         [2, "Plan de recrutement", "Deux postes ouverts au T3", "Y. El Amrani"]],
        ttype="DOCUMENT", accent="334155", display={"show_row_numbers": True}))
    t.append(_T(
        "doc-certificat", "Certificat / Attestation", "Documents professionnels",
        "Certificat ou attestation officielle",
        "CERTIFICAT", "Attestation officielle",
        "Rubrique|20; Contenu|56",
        [["Destinataire", "M. [Nom]"],
         ["Déclaration", "Nous certifions que l'intéressé(e) a bien suivi..."],
         ["Fait à / le", "Rabat, le [date]"]],
        ttype="DOCUMENT", accent="334155"))

    # ══════════════════════════════════════════════════════════════════════
    #  CV — PROFESSIONAL RÉSUMÉ LAYOUTS  (dynamic editable sections)
    #
    #  Each CV template reuses the standard dynamic-columns mechanism: one
    #  column = one editable, re-orderable section of the résumé and the
    #  first sample row holds the section content (multi-line text). The
    #  sheet renderer produces a single-page A4 doc for the chosen variant.
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "cv-executive", "CV — Exécutif classique", "Modèles de CV",
        "CV structuré et sobre : paragraphes complets par section",
        "CURRICULUM VITAE", "CV exécutif classique",
        "Identité|26; Profil|30; Expérience professionnelle|36; "
        "Formation & certifications|30; Compétences clés|26; "
        "Langues & centres d'intérêt|26",
        [["YOUSSEF EL AMRANI\nDirecteur administratif\nCasablanca, Maroc · "
          "06 61 23 45 67\ny.elamrani@technimaroc.com\nLinkedIn / y.elamrani",
          "Directeur administratif avec plus de 10 ans d'expérience en "
          "pilotage des opérations, gestion budgétaire et encadrement "
          "d'équipes de 15 collaborateurs.",
          "Directeur administratif — TechniMaroc, Casablanca\n"
          "2021 — aujourd'hui\n"
          "• Pilotage des opérations et du budget annuel (2 M DH)\n"
          "• Encadrement de 15 collaborateurs (RH, finance, logistique)\n"
          "• Mise en place d'un tableau de bord de pilotage\n\n"
          "Responsable administratif & financier — FinConsult, Rabat\n"
          "2017 — 2021\n"
          "• Mise en place de la comptabilité analytique\n"
          "• Réduction des coûts de fonctionnement de 12 %",
          "Master en gestion des entreprises — Université de Rabat\n"
          "2015 — 2017\n\n"
          "Certification PMP — Project Management Institute\n2019",
          "Gestion d'équipe\nBudget & reporting\nNégociation fournisseurs\n"
          "Excel avancé & Power BI",
          "Français — courant\nAnglais — professionnel\n\n"
          "Centres d'intérêt : lecture, randonnée"]],
        ttype="DOCUMENT", accent="1F4E78",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "classic", "accent": "1F4E78"}))
    t.append(_T(
        "cv-moderne", "CV — Moderne professionnel", "Modèles de CV",
        "Deux colonnes : identité et compétences à gauche",
        "CURRICULUM VITAE", "CV moderne professionnel",
        "Identité & Coordonnées|30; Profil|30; Expériences professionnelles|36; "
        "Formation & diplômes|30; Compétences clés|28; Langues & hobbies|26",
        [["SALMA BENALI\nConsultante en finance\n06 62 87 45 12 · "
          "s.benali@finconsult.ma\nCasablanca, Maroc\nLinkedIn / salma.b",
          "Consultante financière spécialisée dans l'accompagnement des PME : "
          "diagnostic, planification budgétaire et reporting de direction.",
          "Consultante senior — FinConsult, Casablanca\n"
          "2019 — aujourd'hui\n"
          "• Accompagnement de 25 PME sur trois ans\n"
          "• Construction de tableaux de bord de pilotage\n"
          "• Formation des équipes à la gestion budgétaire\n\n"
          "Analyste financière — Banque Habitat, Rabat\n"
          "2015 — 2019\n"
          "• Étude de dossiers de crédit (120 M DH / an)\n"
          "• Reporting réglementaire hebdomadaire",
          "Master en Ingénierie financière — HEC Rabat\n2013 — 2015\n\n"
          "Licence en économie — Université Hassan II\n2010 — 2013",
          "Analyse financière\nPlanification budgétaire\nOutils BI\n"
          "Management de projet",
          "Français — courant\nAnglais — courant\nEspagnol — notions\n\n"
          "Piano · course à pied"]],
        ttype="DOCUMENT", accent="0E7490",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "modern", "accent": "0E7490"}))
    t.append(_T(
        "cv-creatif", "CV — Créatif & Tech", "Modèles de CV",
        "Mise en page créative : bandeaux colorés et barres de compétences",
        "CURRICULUM VITAE", "CV créatif & tech",
        "Profil & Objectif|30; Expériences & Projets|34; "
        "Éducation & Certifications|28; Compétences techniques|30; "
        "Maîtrise & Niveaux|26; Langues & Centres d'intérêt|26",
        [["KARIM IDRISSI\nDéveloppeur logiciel senior\nCasablanca · "
          "06 63 11 22 33\nk.idrissi@softway.ma · Github / k.idrissi",
          "Développeur logiciel senior passionné par le code propre et "
          "l'architecture : 8 ans d'expérience en conception de plateformes "
          "web et mobile à fort volume.",
          "Lead développeur — SoftWay, Casablanca\n"
          "2020 — aujourd'hui\n"
          "• Conception d'une plateforme SaaS (Python, React)\n"
          "• Encadrement d'une équipe de 6 développeurs\n\n"
          "Développeur full-stack — Techlab, Rabat\n"
          "2016 — 2020\n"
          "• Refonte d'une application de gestion (40 000 utilisateurs)\n"
          "• Mise en place de pipelines CI/CD",
          "Diplôme d'ingénieur en informatique — ENSIAS\n2013 — 2016\n\n"
          "Certifications : AWS Solutions Architect · Scrum",
          "Python 90%\nReact / TypeScript 85%\nSQL / NoSQL 80%\n"
          "Docker / CI-CD 75%",
          "Estimation & planning — Expert\nSécurité des applications — Avancé\n"
          "Méthodes agiles (Scrum / Kanban) — Expert",
          "Français — courant\nAnglais — technique\n\n"
          "Blog tech · open source · échecs"]],
        ttype="DOCUMENT", accent="7C3AED",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "creative", "accent": "7C3AED"}))

    # ── Executive & Corporate (formal headers, high density) ───────────────
    t.append(_T(
        "cv-executive-sanchez", "CV — Richard Sanchez (Executive)",
        "Modèles de CV",
        "Exécutif français : en-tête formel et sections denses",
        "CURRICULUM VITAE", "Richard Sanchez — Executive",
        "Identité & Coordonnées|26; Profil exécutif|30; "
        "Parcours professionnel|36; Formation & certifications|30; "
        "Compétences de direction|26; Langues & centres d'intérêt|26",
        [["RICHARD SANCHEZ\nDirecteur des opérations\nParis, France · "
          "06 12 34 56 78\nr.sanchez@corporation.fr\nLinkedIn / r.sanchez",
          "Directeur des opérations avec 14 ans d'expérience dans le "
          "pilotage d'unités industrielles : stratégie, budget annuel de "
          "27 M€ et transformation des processus.",
          "Directeur des opérations — Groupe Meridian, Paris\n"
          "2019 — aujourd'hui\n"
          "• Pilotage de 3 sites industriels (320 collaborateurs)\n"
          "• Réduction des coûts d'exploitation de 14 % en deux ans\n"
          "• Mise en place d'une démarche Lean Six Sigma\n\n"
          "Directeur d'usine — Techno Industries, Lyon\n"
          "2014 — 2019\n"
          "• Ouverture d'un site de production (90 employés)\n"
          "• Certification ISO 9001 obtenue en 9 mois",
          "MBA HEC Paris — 2012\n"
          "Ingénieur Arts et Métiers — 2008\n\n"
          "Certificat IFRS — KPMG Academy (2015)",
          "Gouvernance & contrôle\nGestion budgétaire\nLean management\n"
          "Négociation internationale",
          "Français — langue maternelle\nAnglais — courant\n"
          "Allemand — notions"]],
        ttype="DOCUMENT", accent="1F4E78",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "classic", "accent": "1F4E78",
                    "cv_lang": "fr", "cv_sub_style": "Executive"}))
    t.append(_T(
        "cv-executive-marshall", "CV — Jennifer Marshall (Executive)",
        "Modèles de CV",
        "English executive CV with formal header blocks",
        "CURRICULUM VITAE", "Jennifer Marshall — Executive",
        "Contact Details|24; Executive Profile|30; "
        "Professional History|36; Education & Credentials|28; "
        "Leadership Skills|26; Languages & Interests|26",
        [["JENNIFER MARSHALL\nChief Financial Officer\nLondon, UK · "
          "+44 20 7946 0958\nj.marshall@meridian.co.uk\nLinkedIn / "
          "jennifer-marshall",
          "CFO with 16 years in corporate finance: M&A, capital strategy "
          "and investor relations for organisations up to £400M turnover.",
          "Chief Financial Officer — Meridian Group, London\n"
          "2018 — today\n"
          "• Led two acquisitions totalling £120M\n"
          "• Rebuilt the FP&A function and financial modelling\n"
          "• Cut DSO from 62 to 41 days\n\n"
          "Finance Director — Atlas Retail, Manchester\n"
          "2013 — 2018\n"
          "• Managed a team of 25 finance professionals\n"
          "• Implemented group consolidation (UK GAAP to IFRS)",
          "MBA Finance — London Business School\n2011\n"
          "BSc Economics — University of Warwick\n2007\n\n"
          "ACCA qualified (2009)",
          "Mergers & acquisitions\nIFRS & consolidation\n"
          "Board reporting\nBusiness partnering",
          "English — native\nFrench — professional\nSpanish — basic"]],
        ttype="DOCUMENT", accent="334155",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "classic", "accent": "334155",
                    "cv_lang": "en", "cv_sub_style": "Executive"}))

    # ── Modern (two columns, identity + skills sidebar) ────────────────────
    t.append(_T(
        "cv-moderne-alvarado", "CV — Lorna Alvarado (Moderne)",
        "Modèles de CV",
        "Deux colonnes épurées : profil et compétences à gauche",
        "CURRICULUM VITAE", "Lorna Alvarado — Moderne",
        "Identité & Coordonnées|30; Profil professionnel|30; "
        "Expériences & missions|36; Formation & diplômes|30; "
        "Compétences marketing|28; Langues & hobbies|26",
        [["LORNA ALVARADO\nResponsable marketing\nBordeaux, France · "
          "06 45 78 12 90\nl.alvarado@brandnova.fr\nLinkedIn / "
          "lorna-alvarado",
          "Responsable marketing de contenu : stratégie éditoriale, growth "
          "et analyse de données au service de marques B2B.",
          "Responsable marketing — Brand Nova, Bordeaux\n"
          "2020 — aujourd'hui\n"
          "• Pilote une équipe de 5 chargés de marketing digital\n"
          "• Triplement du trafic organique en 18 mois\n\n"
          "Cheffe de projet digital — Agence Pixel, Toulouse\n"
          "2017 — 2020\n"
          "• Direction de 30 projets web pour des clients grands comptes",
          "Master Marketing digital — KEDGE Bordeaux\n2016 — 2018\n"
          "Licence Communication — Université de Bordeaux\n2013 — 2016",
          "Stratégie de contenu\nSEO / SEA\nGoogle Analytics\n"
          "Community management",
          "Français — langue maternelle\nEspagnol — courant\n"
          "Anglais — professionnel\n\nRandonnée · photographie"]],
        ttype="DOCUMENT", accent="0E7490",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "modern", "accent": "0E7490",
                    "cv_lang": "fr", "cv_sub_style": "Moderne"}))
    t.append(_T(
        "cv-moderne-chen", "CV — David Chen (Modern)",
        "Modèles de CV",
        "English two-column resume with a skills sidebar",
        "CURRICULUM VITAE", "David Chen — Modern",
        "Contact & Profile|28; About Me|30; Work Experience|34; "
        "Education|28; Core Skills|26; Languages & Interests|24",
        [["DAVID CHEN\nProduct Manager\nToronto, Canada · "
          "+1 416 555 0134\nd.chen@northlabs.io\nLinkedIn / davidchen",
          "Product manager with 8 years shipping data-driven SaaS products "
          "from discovery to global rollout.",
          "Senior Product Manager — North Labs, Toronto\n"
          "2020 — today\n"
          "• Launched 2 products reaching 40k monthly users\n"
          "• Aligned 4 cross-functional squads on quarterly roadmaps\n\n"
          "Product Manager — FinBridge, Vancouver\n"
          "2017 — 2020\n"
          "• Shipped an analytics dashboard adopted by 200+ enterprises",
          "MBA — Rotman School of Management\n2015 — 2017\n"
          "BSc Computer Science — UBC\n2010 — 2014",
          "Product strategy\nRoadmap management\nA/B testing\nSQL & analytics",
          "English — native\nMandarin — native\nFrench — intermediate"]],
        ttype="DOCUMENT", accent="2563EB",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "modern", "accent": "2563EB",
                    "cv_lang": "en", "cv_sub_style": "Modern"}))

    # ── Creative & Design (colour bands, photo frame, skill bars) ──────────
    t.append(_T(
        "cv-creatif-fontaine", "CV — Léa Fontaine (Créatif)",
        "Modèles de CV",
        "Mise en page créative : bandeaux colorés et photo",
        "CURRICULUM VITAE", "Léa Fontaine — Créatif",
        "Profil & Objectif créatif|30; Expériences & Projets design|34; "
        "Éducation & Certifications|28; Compétences créatives|30; "
        "Maîtrise logiciels|26; Langues & Centres d'intérêt|26",
        [["LÉA FONTAINE\nDirectrice artistique\nLyon, France · "
          "06 54 32 10 87\nlea@studiofontaine.fr\nBehance / leafontaine",
          "Directrice artistique passionnée par les identités visuelles "
          "audacieuses : 10 ans d'expérience en direction créative pour "
          "des marques de cosmétiques et de mode.",
          "Directrice artistique — Studio Fontaine, Lyon\n"
          "2019 — aujourd'hui\n"
          "• Direction artistique de 40 campagnes primées\n"
          "• Encadrement d'une équipe de 6 designers\n\n"
          "Graphiste senior — Agence Créalab, Paris\n"
          "2015 — 2019\n"
          "• Refonte complète de 15 identités de marques\n"
          "• Production print et digital de bout en bout",
          "DNSEP Design — École supérieure d'art de Lyon\n"
          "2012 — 2015\n"
          "Certification Adobe Creative — 2016",
          "Identité visuelle 95%\nPackaging 90%\nTypography 85%\n"
          "Motion design 70%",
          "Direction artistique — Expert\nRetouche photo — Avancé\n"
          "UI / Figma — Avancé",
          "Français — langue maternelle\nAnglais — courant\n\n"
          "Illustration · sérigraphie · skate"]],
        ttype="DOCUMENT", accent="7C3AED",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "creative", "accent": "7C3AED",
                    "cv_lang": "fr", "cv_sub_style": "Créatif"}))
    t.append(_T(
        "cv-creatif-reed", "CV — Marcus Reed (Creative)",
        "Modèles de CV",
        "English design resume with photo frame and skill bars",
        "CURRICULUM VITAE", "Marcus Reed — Creative",
        "Creative Profile & Objective|28; Experience & Portfolio|34; "
        "Education & Certifications|26; Design Skills|30; "
        "Software Proficiency|26; Languages & Interests|24",
        [["MARCUS REED\nGraphic Designer\nAustin, USA · +1 512 555 0187\n"
          "marcus@reedstudio.com\nDribbble / marcusreed",
          "Multi-disciplinary designer blending bold typography and clean "
          "grids to build memorable brand experiences.",
          "Lead Visual Designer — Studio Reed, Austin\n"
          "2020 — today\n"
          "• Built brand systems for 12 tech startups\n"
          "• Led the design sprint program for the studio\n\n"
          "Graphic Designer — Marker Inc., Seattle\n"
          "2016 — 2020\n"
          "• Designed marketing collateral used in 3 national campaigns",
          "BFA Graphic Design — RISD\n2012 — 2016",
          "Branding 95%\nIllustration 85%\nTypography 90%\n"
          "Web design 80%",
          "Creative direction — Expert\nPackaging — Advanced\n"
          "Motion / After Effects — Intermediate",
          "English — native\nPortuguese — fluent\n\n"
          "Street photography · ceramics"]],
        ttype="DOCUMENT", accent="DB2777",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "creative", "accent": "DB2777",
                    "cv_lang": "en", "cv_sub_style": "Creative"}))

    # ── Minimalist (whitespace, subtle dividers) ───────────────────────────
    t.append(_T(
        "cv-minimal-moreau", "CV — Élias Moreau (Minimalist)",
        "Modèles de CV",
        "Mise en page aérée : filets légers et grande lisibilité",
        "CURRICULUM VITAE", "Élias Moreau — Minimalist",
        "Identité & Contact|26; Profil minimal|30; "
        "Parcours professionnel|34; Formation|26; "
        "Compétences essentielles|26; Langues & loisirs|26",
        [["Élias Moreau\nConsultant en stratégie\ngrenoble, France · "
          "06 32 11 45 76\nelias.moreau@strategis.fr\neliasmoreau.com",
          "Consultant en stratégie et organisation, adepte de la "
          "simplicité : il accompagne les PME vers des décisions claires.",
          "Consultant senior — Strategis Conseil, Grenoble\n"
          "2020 — aujourd'hui\n"
          "• Accompagnement de 18 clients en transformation\n"
          "• Rédaction de 30 plans stratégiques\n\n"
          "Consultant junior — Atos, Paris\n"
          "2017 — 2020\n"
          "• Études de marché et benchmarks internationaux",
          "Master Stratégie — Grenoble École de Management\n"
          "2015 — 2017\nLicence Économie — Université Grenoble Alpes",
          "Analyse stratégique\nFacilitation d'ateliers\n"
          "Modèles économiques\nPrésentation exécutive",
          "Français — langue maternelle\nAnglais — courant\n"
          "Italien — notions\n\nEscalade · cuisine végétale"]],
        ttype="DOCUMENT", accent="334155",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "minimal", "accent": "334155",
                    "cv_lang": "fr", "cv_sub_style": "Minimalist"}))
    t.append(_T(
        "cv-minimal-bennett", "CV — Olivia Bennett (Minimalist)",
        "Modèles de CV",
        "Whitespace-first English resume with hairline dividers",
        "CURRICULUM VITAE", "Olivia Bennett — Minimalist",
        "Name & Contact|24; About Me|26; Experience|32; "
        "Education & Training|26; Key Skills|24; Languages & Hobbies|24",
        [["OLIVIA BENNETT\nUX Designer\nCopenhagen, Denmark · "
          "+45 42 11 90 87\nolivia@bennelab.dk\noliviabennett.design",
          "Quiet, considered UX design. I help teams find the simplest "
          "path between user needs and business goals.",
          "UX Designer — Bennelab, Copenhagen\n"
          "2019 — today\n"
          "• Redesigned onboarding, +28% activation\n"
          "• Built a reusable design system\n\n"
          "Junior UX Designer — Folk Digital, Aarhus\n"
          "2017 — 2019\n"
          "• User research and usability testing for 9 clients",
          "MA Interaction Design — CIID\n2015 — 2017\n"
          "BA Graphic Communication — RCA\n2012 — 2015",
          "Product thinking\nPrototyping\nUsability research\nWriting",
          "English — native\nDanish — fluent\nGerman — basic\n\n"
          "Saunas · slow travel"]],
        ttype="DOCUMENT", accent="0F766E",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "minimal", "accent": "0F766E",
                    "cv_lang": "en", "cv_sub_style": "Minimalist"}))

    # ── Tech & Engineering (skill bars, tech stack, projects) ──────────────
    t.append(_T(
        "cv-tech-cherif", "CV — Nadia Cherif (Tech)",
        "Modèles de CV",
        "En-tête sombre, barres de compétences et projets phares",
        "CURRICULUM VITAE", "Nadia Cherif — Tech",
        "Identité & Contact tech|26; Profil technique|30; "
        "Expériences & Projets|34; Formation & Certifications|28; "
        "Compétences techniques|30; Maîtrise & Niveaux|26",
        [["NADIA CHERIF\nIngénieure full-stack\nCasablanca · "
          "06 65 44 33 22\nn.cherif@softway.ma\nGithub / nadiacherif",
          "Ingénieure full-stack passionnée par les architectures "
          "scalables : 7 ans à concevoir des plateformes SaaS utilisées "
          "par plus de 100 000 utilisateurs.",
          "Ingénieure full-stack lead — SoftWay, Casablanca\n"
          "2020 — aujourd'hui\n"
          "• Conception d'une plateforme de gestion SaaS\n"
          "• Migration microservices (taux de disponibilité 99,9 %)\n\n"
          "Développeuse full-stack — Techlab, Rabat\n"
          "2017 — 2020\n"
          "• Refonte de l'API (40 000 requêtes/minute)\n"
          "• Mise en place de pipelines CI/CD",
          "Diplôme d'ingénieur — ENSIAS\n2013 — 2016\n"
          "Certifications : AWS SA · Terraform · Scrum",
          "Python 95%\nReact / TypeScript 88%\nSQL / NoSQL 85%\n"
          "Docker / Kubernetes 80%",
          "Architecture cloud — Expert\nSécurité applicative — Avancé\n"
          "Méthodes agiles — Expert",
          "Français — courant\nAnglais — technique"]],
        ttype="DOCUMENT", accent="0369A1",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "tech", "accent": "0369A1",
                    "cv_lang": "fr", "cv_sub_style": "Tech"}))
    t.append(_T(
        "cv-tech-osei", "CV — Kevin Osei (Tech)",
        "Modèles de CV",
        "English engineering resume with proficiency bars",
        "CURRICULUM VITAE", "Kevin Osei — Tech",
        "Contact & Tech Profile|26; Technical Summary|28; "
        "Projects & Delivery Highlights|34; Education & Certification|26; "
        "Core Tech Stack|28; Proficiency & Levels|24",
        [["KEVIN OSEI\nSoftware Engineer\nAccra, Ghana · +233 24 555 0190\n"
          "kevin.osei@devco.gh\nGithub / kevinosei",
          "Backend engineer who enjoys turning hairy problems into tiny, "
          "well-tested services. 8 years across fintech and logistics.",
          "Senior Backend Engineer — Devco, Accra\n"
          "2020 — today\n"
          "• Scaled a payments API to 12M requests/day\n"
          "• Led team of 4 in event-driven redesign\n\n"
          "Backend Engineer — Logix, Lagos\n"
          "2017 — 2020\n"
          "• Built real-time tracking for 500 vehicles",
          "BSc Computer Science — KNUST\n2012 — 2016\n"
          "Certifications : AWS SAA · Kafka · Kubernetes",
          "Go 90%\nPython / Django 85%\nPostgreSQL 88%\nKafka 80%",
          "System design — Expert\nPerformance tuning — Advanced\n"
          "CI/CD pipelines — Expert",
          "English — native\nFrench — basic\n\n"
          "Chess · F1 engineering"]],
        ttype="DOCUMENT", accent="0E7490",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "tech", "accent": "0E7490",
                    "cv_lang": "en", "cv_sub_style": "Tech"}))

    # ── Academic & Research (publications & certifications focus) ──────────
    t.append(_T(
        "cv-academic-alaoui", "CV — Pr. Fatima Zahra Alaoui (Academic)",
        "Modèles de CV",
        "Profil académique : publications, enseignement et recherche",
        "CURRICULUM VITAE", "Fatima Zahra Alaoui — Academic",
        "Identité & Coordonnées académiques|26; Profil de recherche|30; "
        "Parcours professionnel|32; Formation & qualifications|28; "
        "Publications & travaux|34; Certifications & langues|26",
        [["Pr. FATIMA ZAHRA ALAOUI\nProfesseure de biologie moléculaire\n"
          "Université Mohammed V, Rabat · 06 66 11 22 33\n"
          "f.alaoui@um5.ac.ma · https://scholar.google.com/alaoui",
          "Professeure et chercheuse en biologie moléculaire, auteure de "
          "22 articles indexés et coordinatrice de 3 projets CNRST.",
          "Professeure titulaire — Université Mohammed V, Rabat\n"
          "2016 — aujourd'hui\n"
          "• Enseignement de la génétique moléculaire (M1/M2)\n"
          "• Direction de 8 thèses de doctorat\n\n"
          "Maître de conférences — Université Ibn Tofail, Kénitra\n"
          "2011 — 2016",
          "Doctorat en biologie moléculaire — Univ. Mohammed V\n"
          "2008 — 2011\nMaster en biosciences — Univ. Hassan II",
          "El Alaoui F. et al. — Nature Communications (2024)\n"
          "Alaoui F. — Journal of Molecular Biology (2022)\n"
          "El Alaoui F., Benani R. — PLOS ONE (2020)\n"
          "El Alaoui F. — FEBS Letters (2018)",
          "Habilitation à diriger des recherches (HDR) — 2019\n"
          "Français — courant · Anglais — scientifique"]],
        ttype="DOCUMENT", accent="1F4E78",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "academic", "accent": "1F4E78",
                    "cv_lang": "fr", "cv_sub_style": "Academic"}))
    t.append(_T(
        "cv-academic-cole", "CV — Dr. Hannah Cole (Academic)",
        "Modèles de CV",
        "Research resume emphasising publications and grants",
        "CURRICULUM VITAE", "Hannah Cole — Academic",
        "Academic Contact Details|26; Research Profile|28; "
        "Appointments & Roles|30; Education & Qualifications|26; "
        "Publications|34; Certifications & Languages|24",
        [["DR. HANNAH COLE\nResearch Scientist — Climate Systems\n"
          "Oxford, UK · +44 1865 511 023\nh.cole@earth.institute.ac.uk\n"
          "ResearcherID / HCOLE-2018",
          "Climate scientist modelling extreme weather events. 30 peer-"
          "reviewed papers, 4 funded grants as PI.",
          "Principal Research Scientist — Earth Institute, Oxford\n"
          "2017 — today\n"
          "• PI on UKRI grant (£1.2M, 2021–2025)\n"
          "• Supervising 3 PhD candidates\n\n"
          "Postdoctoral Fellow — Max Planck Institute, Hamburg\n"
          "2014 — 2017",
          "PhD Atmospheric Physics — University of Cambridge\n"
          "2010 — 2014\nMSci Natural Sciences — University of Cambridge",
          "Cole H. et al. — Nature Climate Change (2024)\n"
          "Cole H., Baker J. — Geophysical Research Letters (2022)\n"
          "Cole H. et al. — JGR Atmospheres (2020)\n"
          "Cole H. — Quarterly Journal RMetS (2018)",
          "UKRI Fellowship — 2018\nEnglish — native\nGerman — fluent"]],
        ttype="DOCUMENT", accent="475569",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "academic", "accent": "475569",
                    "cv_lang": "en", "cv_sub_style": "Academic"}))

    # ── Student / Entry level (education & internships first) ──────────────
    t.append(_T(
        "cv-student-berrada", "CV — Yassine Berrada (Student)",
        "Modèles de CV",
        "Atout formation : cursus détaillé, stages et activités",
        "CURRICULUM VITAE", "Yassine Berrada — Student",
        "Identité & Coordonnées étudiant|26; Objectif professionnel|28; "
        "Formation & cursus|32; Stages & expériences|30; "
        "Compétences & outils|26; Langues & activités|24",
        [["Yassine Berrada\nÉtudiant ingénieur en informatique\n"
          "Casablanca · 06 70 11 22 33\ny.berrada@etu.ensias.ma\n"
          "LinkedIn / yassine-berrada",
          "Étudiant en dernière année d'école d'ingénieur, à la recherche "
          "d'un stage de fin d'études en développement logiciel.",
          "Diplôme d'ingénieur en informatique — ENSIAS\n"
          "2021 — 2026 (en cours)\n"
          "• Option : systèmes d'information\n"
          "• Projet de fin d'études sur l'IA générative\n\n"
          "Baccalauréat sciences mathématiques — Lycée Al Jabr\n"
          "2021 · mention Très bien",
          "Stage développeur — SoftWay, Casablanca\n"
          "T3 2025 · 8 semaines\n"
          "• Développement d'une API REST (FastAPI)\n\n"
          "Projet associatif — Club Dev ENSIAS\n"
          "2023 — 2025 · co-organisateur de 6 hackathons",
          "Python\nJava / Spring\nSQL\nGit & CI/CD\nHTML / CSS / React",
          "Français — courant\n"
          "Anglais — niveau B2\n\nFootball · échecs · bénévolat"]],
        ttype="DOCUMENT", accent="059669",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "student", "accent": "059669",
                    "cv_lang": "fr", "cv_sub_style": "Student"}))
    t.append(_T(
        "cv-student-wilson", "CV — Emma Wilson (Student)",
        "Modèles de CV",
        "Entry-level resume built around education and internships",
        "CURRICULUM VITAE", "Emma Wilson — Student",
        "Student Contact Details|26; Objective & Strengths|26; "
        "Education & Coursework|32; Internships & Experience|30; "
        "Skills & Tools|24; Languages & Extracurriculars|24",
        [["Emma Wilson\nMarketing Graduate\nManchester, UK · "
          "+44 161 555 0117\nemma.wilson@student.man.ac.uk\n"
          "LinkedIn / emma-wilson-mkt",
          "Recent marketing graduate seeking a junior brand role, "
          "combining hands-on campaign experience with a flair for "
          "copywriting and data.",
          "BSc Digital Marketing — University of Manchester\n"
          "2022 — 2025\n"
          "• Dissertation on creator-led brand loyalty (First)\n"
          "• Marketing society: social media officer\n\n"
          "A-Levels — Manchester Academy\n2020 — 2022 · ABB",
          "Marketing Intern — Bright & Co. Agency\n"
          "Summer 2024 · 12 weeks\n"
          "• Grew client newsletter list by 40%\n\n"
          "Volunteer — Student Union campaigns\n"
          "2023 — 2025 · events for 300+ students",
          "Canva\nMeta Ads\nGoogle Analytics\nCopywriting\nExcel & Sheets\n"
          "Asana",
          "English — native\nFrench — intermediate\n"
          "\nVolunteering · journalling · netball"]],
        ttype="DOCUMENT", accent="2563EB",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "student", "accent": "2563EB",
                    "cv_lang": "en", "cv_sub_style": "Student"}))

    # ── supplémentaires (diversité supplémentaire du style) ────────────────
    t.append(_T(
        "cv-classic-dubois", "CV — Marie-Claire Dubois (Executive)",
        "Modèles de CV",
        "Directrice RH : parcours dense et typographie classique",
        "CURRICULUM VITAE", "Marie-Claire Dubois — Executive",
        "Coordonnées|24; Profil exécutif RH|30; "
        "Expériences & mandats|34; Formation continue|26; "
        "Compétences managériales|28; Langues|26",
        [["Marie-Claire Dubois\nDirectrice des ressources humaines\n"
          "Lille, France · 06 23 45 61 78\nmc.dubois@groupe-nord.fr\n"
          "LinkedIn / marieclaire-dubois",
          "DRH de groupe expérimentée : réorganisations, marque "
          "employeur, dialogue social et développement des talents.",
          "DRH de groupe — Groupe du Nord, Lille\n"
          "2018 — aujourd'hui\n"
          "• Direction RH de 5 filiales (1 200 salariés)\n"
          "• Négociation de 4 accords d'entreprise\n\n"
          "Responsable RH — Industrie Nord, Roubaix\n"
          "2012 — 2018\n"
          "• Mise en place d'un plan de formation certifiant",
          "Master RH — IAE Lille\n2010 — 2012\n"
          "Licence droit social — Université de Lille\n2007 — 2010",
          "Dialogue social\nGestion des talents\nRémunération\n"
          "Conduite du changement",
          "Français — langue maternelle\nAnglais — professionnel"]],
        ttype="DOCUMENT", accent="1F4E78",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "classic", "accent": "1F4E78",
                    "cv_lang": "fr", "cv_sub_style": "Executive"}))
    t.append(_T(
        "cv-moderne-lambert", "CV — Théo Lambert (Moderne)",
        "Modèles de CV",
        "Chef de projet digital : colonnes et sections aérées",
        "CURRICULUM VITAE", "Théo Lambert — Moderne",
        "Identité & Coordonnées|28; Profil digital|30; "
        "Expériences & projets web|34; Formation & diplômes|26; "
        "Compétences digitales|28; Langues & centres d'intérêt|24",
        [["THÉO LAMBERT\nChef de projet digital\nNantes, France · "
          "06 34 56 78 90\nt.lambert@webflow.fr\nLinkedIn / theo-lambert",
          "Chef de projet digital orchestrant la livraison de sites et "
          "d'applications : cadrage, backlog et reporting client.",
          "Chef de projet digital — Webflow, Nantes\n"
          "2020 — aujourd'hui\n"
          "• Livraison de 14 projets web en agence\n"
          "• Coordination de 3 squads agiles\n\n"
          "Chef de projet junior — Altran, Rennes\n"
          "2017 — 2020",
          "Master Manager de projet web — Audencia\n2015 — 2017\n"
          "Licence informatique — Université de Nantes\n2012 — 2015",
          "Agilité & Scrum\nCadrage fonctionnel\nGestion budgétaire\n"
          "Figma · Jira · Notion",
          "Français — langue maternelle\nAnglais — courant\n"
          "→ Sport voile · running"]],
        ttype="DOCUMENT", accent="0E7490",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "modern", "accent": "0E7490",
                    "cv_lang": "fr", "cv_sub_style": "Moderne"}))
    t.append(_T(
        "cv-tech-webber", "CV — Alan Webber (Tech)",
        "Modèles de CV",
        "Data engineer resume with a clear tech stack",
        "CURRICULUM VITAE", "Alan Webber — Tech",
        "Contact & Profile|26; Technical Overview|28; "
        "Work & Project Highlights|32; Education|24; "
        "Data Skills|26; Languages & Interests|22",
        [["ALAN WEBBER\nData Engineer\nBerlin, Germany · "
          "+49 30 555 0142\nalan.webber@datahaus.de\nGithub / alanwebber",
          "Data engineer building warehouses that actually answer "
          "business questions quickly and reliably.",
          "Data Engineer — Datahaus, Berlin\n"
          "2019 — today\n"
          "• Built a lakehouse processing 2TB daily\n"
          "• Cut pipeline failure rate by 60%\n\n"
          "BI Developer — FinData, Munich\n"
          "2016 — 2019",
          "BSc Data Science — TU Berlin\n2012 — 2016",
          "Python / PySpark 90%\nSQL & dbt 88%\nAirflow 85%\n"
          "Snowflake / BigQuery 80%",
          "Data modelling — Expert\nOrchestration — Advanced\n"
          "Quality engineering — Advanced",
          "English — native\nGerman — fluent\nFrench — basics"]],
        ttype="DOCUMENT", accent="0F766E",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "tech", "accent": "0F766E",
                    "cv_lang": "en", "cv_sub_style": "Tech"}))
    t.append(_T(
        "cv-academic-durand", "CV — Jean-Paul Durand (Academic)",
        "Modèles de CV",
        "Maître de conférences : enseignement et publications",
        "CURRICULUM VITAE", "Jean-Paul Durand — Academic",
        "État-civil & Contact|26; Profil académique|28; "
        "Carrière & enseignement|32; Formation & diplômes|26; "
        "Publications & conférences|34; Distinctions & langues|24",
        [["Jean-Paul Durand\nMaître de conférences en histoire moderne\n"
          "Université de Nantes · 02 40 12 34 56\n"
          "jp.durand@univ-nantes.fr · Academia / jpdurand",
          "Historien moderniste spécialiste du commerce maritime "
          "atlantique, auteur de 2 ouvrages et 18 articles.",
          "Maître de conférences — Université de Nantes\n"
          "2013 — aujourd'hui\n"
          "• Enseignement L/M en histoire moderne\n"
          "• Responsable du master Recherche (2018 — 2023)\n\n"
          "ATER — Université de Poitiers\n2011 — 2013",
          "Doctorat en histoire — Université de Nantes\n"
          "2007 — 2012\nAgrégation d'histoire — 2006",
          "Durand J.-P. — Les routes de l'Atlantique, PUR (2021)\n"
          "Durand J.-P. — Annales de Bretagne (2020)\n"
          "Durand J.-P., Mercier L. — RHMC (2018)",
          "Prix Louis-de-Bouillé — 2022\n"
          "Français — langue maternelle\nAnglais — lu et parlé\n"
          "Espagnol — notions"]],
        ttype="DOCUMENT", accent="334155",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "academic", "accent": "334155",
                    "cv_lang": "fr", "cv_sub_style": "Academic"}))
    t.append(_T(
        "cv-minimal-rossi", "CV — Sofia Rossi (Minimalist)",
        "Modèles de CV",
        "Content strategist — light layout with hairline rules",
        "CURRICULUM VITAE", "Sofia Rossi — Minimalist",
        "Contact Details|24; About & Focus|26; Experience & Roles|32; "
        "Education|24; Skills & Strengths|24; Languages & Interests|22",
        [["SOFIA ROSSI\nContent Strategist\nMilan, Italy · "
          "+39 02 555 0115\nsofia@rossicontent.it\nsofiarossi.studio",
          "I plan content that reasons with strategy and reads with "
          "ease — from audits to editorial systems.",
          "Content Strategist — Studio Rossi, Milan\n"
          "2020 — today\n"
          "• Content strategy for 10 B2B clients\n"
          "• Built editorial guidelines adopted company-wide\n\n"
          "Copywriter — Mailhouse Agency, Rome\n"
          "2017 — 2020",
          "BA Communication — Università Cattolica\n2013 — 2017",
          "Content strategy\nEditorial systems\nUX writing\nAnalytics",
          "Italian — native\nEnglish — fluent\nFrench — intermediate\n\n"
          "Botanical gardens · cycling"]],
        ttype="DOCUMENT", accent="0E7490",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "minimal", "accent": "0E7490",
                    "cv_lang": "en", "cv_sub_style": "Minimalist"}))
    t.append(_T(
        "cv-timeline-modern", "CV — Olivier Martin (Timeline)",
        "Modèles de CV",
        "Modern minimalist timeline — asymmetric columns with a vertical rail",
        "CURRICULUM VITAE", "Olivier Martin — Modern Minimalist Timeline",
        "Identité & Titre|24; Contact|26; Compétences|26; Langues|22; "
        "Références|24; Profil|34; Expérience professionnelle|44; Formation|40",
        [["OLIVIER MARTIN\nMARKETING MANAGER",
          "📞 +33 6 12 34 56 78\n"
          "✉️ olivier.martin@email.com\n"
          "📍 Paris, France\n"
          "🌐 linkedin.com/in/olivier-martin",
          "• Digital strategy\n"
          "• Brand positioning\n"
          "• Campaign management\n"
          "• Data-driven marketing\n"
          "• Team leadership",
          "Français — native\n"
          "English — fluent\n"
          "Espagnol — conversational",
          "Claire Dubois — Marketing Director, Mozaïk\n"
          "claire.dubois@mozaik.fr\n\n"
          "Julien Petit — CEO, Studio Nord\n"
          "+33 1 44 55 66 77",
          "Marketing manager with 8 years of experience building brands and "
          "launching products across France and Europe. Combines creative "
          "strategy with a rigorous, data-driven approach.",
          "Mozaïk Agency, Paris\n"
          "Brand Director — 2021 — today\n"
          "• Led rebranding of 12 national accounts\n"
          "• Grew client portfolio revenue by 38%\n"
          "• Managed a team of 9 creatives and analysts\n\n"
          "Studio Nord, Lyon\n"
          "Senior Marketing Manager — 2017 — 2021\n"
          "• Launched 3 product lines generating €4.2M in revenue\n"
          "• Built the analytics dashboard used team-wide",
          "ESCP Business School\n"
          "Master in Marketing & Strategy — 2015 — 2017\n\n"
          "Paris Dauphine University\n"
          "Bachelor in Economics — 2012 — 2015"]],
        ttype="DOCUMENT", accent="334155",
        display={"show_title": False, "show_subtitle": False,
                 "auto_fit": False, "show_borders": False},
        formatting={"cv_variant": "timeline", "accent": "334155",
                    "cv_lang": "en", "cv_sub_style": "Timeline"}))

    # ══════════════════════════════════════════════════════════════════════
    #  CARTES DE VISITE  (non-tabular CARD type)
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "carte-classique", "Carte de visite classique", "Cartes de visite",
        "Carte sobre et intemporelle",
        "CARTE DE VISITE", "Format professionnel classique",
        "Nom|22; Fonction|22; Entreprise|22; Téléphone|16; Email|26; Adresse|26; Site web|20",
        [["Youssef El Amrani", "Directeur général", "TechniMaroc", "06 61 23 45 67", "y.elamrani@technimaroc.com", "12 Bd Zerktouni, Casablanca", "www.technimaroc.com"]],
        ttype="CARD", accent="1D4ED8"))
    t.append(_T(
        "carte-moderne", "Carte de visite moderne", "Cartes de visite",
        "Design épuré orienté contact mobile",
        "CARTE DE VISITE", "Format moderne et épuré",
        "Nom|22; Titre|22; Mobile|16; Email|26; Site|20; Réseaux sociaux|22",
        [["Salma Benali", "Consultante finance", "06 62 87 45 12", "s.benali@finconsult.ma", "www.finconsult.ma", "LinkedIn / @salma.b"]],
        ttype="CARD", accent="0E7490"))
    t.append(_T(
        "carte-entreprise", "Carte d'entreprise", "Cartes de visite",
        "Carte institutionnelle avec identifiants légaux",
        "CARTE ENTREPRISE", "Identité de l'entreprise",
        "Entreprise|24; Slogan|26; Adresse|26; Téléphone|16; Email|26; Site|20; ICE|14",
        [["TechniMaroc SARL", "Solutions de gestion pour PME", "12 Bd Zerktouni, Casablanca", "05 22 45 67 89", "contact@technimaroc.com", "www.technimaroc.com", "002345678000045"]],
        ttype="CARD", accent="1F4E78"))
    t.append(_T(
        "carte-commerciale", "Carte commerciale", "Cartes de visite",
        "Carte du représentant avec zone et produits",
        "CARTE COMMERCIALE", "Représentant commercial",
        "Commercial|22; Poste|18; Mobile|16; Email|26; Zone|16; Produits|22; Agence|20",
        [["Karim Idrissi", "Responsable commercial", "06 63 11 22 33", "k.idrissi@technimaroc.com", "Nord", "Logiciels et services", "Agence Rabat"]],
        ttype="CARD", accent="1D4ED8"))
    t.append(_T(
        "carte-personnelle", "Carte personnelle", "Cartes de visite",
        "Carte pour usage personnel et réseautage",
        "CARTE PERSONNELLE", "Réseautage personnel",
        "Nom|22; Profession|20; Téléphone|16; Email|26; Adresse|24; Réseaux sociaux|22",
        [["Leila Amrani", "Photographe indépendante", "06 64 55 66 77", "leila.amrani@gmail.com", "Hay Riad, Rabat", "Instagram / @leila.photo"]],
        ttype="CARD", accent="DB2777"))
    t.append(_T(
        "carte-minimaliste", "Carte minimaliste", "Cartes de visite",
        "L'essentiel en trois lignes",
        "CARTE MINIMALISTE", "L'essentiel, sans superflu",
        "Nom|22; Téléphone|16; Email|28",
        [["Omar Fassi", "06 61 00 11 22", "o.fassi@atlas.ma"]],
        ttype="CARD", accent="334155"))
    t.append(_T(
        "carte-recto-verso", "Carte recto-verso", "Cartes de visite",
        "Contenu distinct au recto et au verso",
        "CARTE RECTO-VERSO", "Deux faces complémentaires",
        "Face|12; Élément|22; Information|40",
        [["Recto", "Identité", "Youssef El Amrani — Directeur général"],
         ["Verso", "Coordonnées", "06 61 23 45 67 — y.elamrani@technimaroc.com"]],
        ttype="CARD", accent="0F766E"))
    t.append(_T(
        "carte-contact", "Carte contact", "Cartes de visite",
        "Carte enrichie avec QR code de contact",
        "CARTE CONTACT", "Partage rapide du contact",
        "Nom|22; Fonction|20; Société|20; QR code|16; Téléphone|16; Email|26",
        [["Rania Idrissi", "Pharmacienne", "Medis Pharma", "VCard", "06 62 33 44 55", "r.idrissi@medis.ma"]],
        ttype="CARD", accent="1D4ED8"))
    t.append(_T(
        "carte-qr", "Carte de visite avec QR", "Cartes de visite",
        "Carte digitale avec QR vers un site",
        "CARTE DE VISITE QR", "Scannez pour me contacter",
        "Nom|22; Fonction|20; Téléphone|16; Email|26; Site|22; QR Code|14",
        [["Nadia Cherif", "Consultante IT", "06 65 44 33 22", "n.cherif@softway.ma", "www.softway.ma", "www.softway.ma/card"]],
        ttype="CARD", accent="0369A1"))
    t.append(_T(
        "carte-service", "Carte de service", "Cartes de visite",
        "Carte d'un service avec horaires d'ouverture",
        "CARTE DE SERVICE", "Votre service de proximité",
        "Service|20; Responsable|20; Téléphone|16; Email|26; Horaires|20; Adresse|26",
        [["Service après-vente", "Karim Idrissi", "05 22 45 67 90", "sav@technimaroc.com", "Lun-Ven 8h30-17h30", "12 Bd Zerktouni, Casablanca"]],
        ttype="CARD", accent="0E7490"))

    # ══════════════════════════════════════════════════════════════════════
    #  PROJETS / TÂCHES
    # ══════════════════════════════════════════════════════════════════════
    t.append(_T(
        "proj-gestion", "Gestion de projet", "Projets",
        "Vue d'ensemble des projets et de leur avancement",
        "GESTION DE PROJET", "Suivi des projets en cours",
        "Projet|24; Chef de projet|18; Date début|14|date; Date fin|14|date; "
        "Budget|14|currency|total; Avancement|12|percent; Statut|12",
        [["Refonte application", "K. Idrissi", "2026-07-01", "2026-12-31", 250000, 0.45, "En cours"],
         ["Nouveau site web", "S. Benali", "2026-08-15", "2026-11-30", 80000, 0.30, "En cours"]],
        accent="7C3AED"))
    t.append(_T(
        "proj-taches", "Suivi des tâches", "Projets",
        "Tâches, dépendances et progression",
        "SUIVI DES TÂCHES", "Tableau de suivi des tâches",
        "Tâche|30; Assigné|18; Priorité|12|text|opt=Haute,Moyenne,Basse; Début|14|date; "
        "Échéance|14|date; Statut|12|text|opt=À faire,En cours,Terminé,Bloqué; Dépendance|16",
        [["Module d'import", "K. Idrissi", "Haute", "2026-09-01", "2026-09-20", "En cours", "Base de données"],
         ["Tests utilisateurs", "S. Benali", "Moyenne", "2026-09-21", "2026-09-30", "À faire", "Module d'import"]],
        accent="7C3AED"))
    t.append(_T(
        "proj-kanban", "Kanban Excel", "Projets",
        "Organisation des tâches par statut",
        "KANBAN EXCEL", "Tâches par colonne de statut",
        "Colonne|16|text|opt=À faire,En cours,En revue,Terminé,Bloqué; Tâche|28; "
        "Responsable|18; Priorité|12; Points|10|number; Échéance|14|date",
        [["En cours", "Développer l'API", "K. Idrissi", "Haute", 5, "2026-09-18"],
         ["À faire", "Rédiger la documentation", "S. Benali", "Moyenne", 3, "2026-09-25"]],
        accent="7C3AED"))
    t.append(_T(
        "proj-roadmap", "Roadmap projet", "Projets",
        "Feuille de route par trimestre",
        "ROADMAP PROJET", "Feuille de route annuelle",
        "Trimestre|12; Objectif|26; Fonctionnalité|26; Équipe|16; Statut|12; Jalon|20",
        [["T1", "Refonte technique", "Nouvelle architecture", "Dev", "Terminé", "v2.0-alpha"],
         ["T2", "Modules métier", "Gestion de stock", "Dev", "En cours", "v2.0-beta"]],
        accent="7C3AED", ttype="PLANNING"))
    t.append(_T(
        "proj-risques", "Risques projet", "Projets",
        "Identification, cotation et mitigation des risques",
        "RISQUES PROJET", "Registre des risques",
        "Risque|28; Probabilité|12|text|opt=Faible,Moyenne,Élevée; Impact|12|text|opt=Faible,Moyen,Fort; "
        "Criticité|12|number; Mitigation|28; Responsable|18; Statut|12",
        [["Retard de livraison fournisseur", "Moyenne", "Fort", 6, "Double source d'approvisionnement", "Y. El Amrani", "Sous contrôle"],
         ["Départ d'un développeur clé", "Faible", "Fort", 4, "Documentation et binôme", "K. Idrissi", "Surveillé"]],
        accent="7C3AED"))
    t.append(_T(
        "proj-budget", "Budget projet", "Projets",
        "Consommation du budget par poste",
        "BUDGET PROJET", "Suivi budgétaire du projet",
        "Poste|22; Budget prévu|14|currency|total; Dépensé|14|currency|total; "
        "Reste|14|currency|total; Écart|14|currency|total; Fournisseur|20",
        [["Développement", 120000, 98000, None, None, "Interne"],
         ["Licences logicielles", 30000, 34000, None, None, "SoftWay"]],
        accent="7C3AED"))

    return validate_catalog(t)
