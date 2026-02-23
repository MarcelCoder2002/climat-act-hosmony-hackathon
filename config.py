"""
config.py — Facteurs d'émission et base de leviers d'action
"""

EMISSION_FACTORS = {
    "electricity": {
        "factor": 0.06,
        "unit": "kWh",
        "label": "Électricité",
        "icon": "⚡",
        "color": "#4ade80",
        "source": "RTE 2023",
        "scope": "Scope 2",
        "category": "energie",
    },
    "fuel": {
        "factor": 2.6,
        "unit": "L",
        "label": "Gazole",
        "icon": "⛽",
        "color": "#f59e0b",
        "source": "ADEME Base Carbone",
        "scope": "Scope 1",
        "category": "energie",
    },
    "flight": {
        "factor": 0.25,
        "unit": "km·pax",
        "label": "Avion",
        "icon": "✈️",
        "color": "#ef4444",
        "source": "ADEME Base Carbone",
        "scope": "Scope 3",
        "category": "transport",
    },
    "train": {
        "factor": 0.01,
        "unit": "km·pax",
        "label": "Train",
        "icon": "🚄",
        "color": "#22d3ee",
        "source": "ADEME Base Carbone",
        "scope": "Scope 3",
        "category": "transport",
    },
    "freight": {
        "factor": 0.1,
        "unit": "t·km",
        "label": "Fret routier",
        "icon": "🚛",
        "color": "#a78bfa",
        "source": "ADEME Base Carbone",
        "scope": "Scope 3",
        "category": "transport",
    },
}

ACTION_LEVERS = [
    {
        "id": "renewable_elec",
        "levier": "Substitution",
        "title": "Contrat électricité 100% verte",
        "desc": (
            "Basculer vers un fournisseur proposant de l'électricité 100% renouvelable certifiée (garanties d'origine). "
            "Réduction quasi-totale du scope 2 lié à l'électricité. Simple changement contractuel, sans travaux."
        ),
        "gain_pct": 0.90,
        "effort": 1,
        "poste": "electricity",
        "tags": ["Quick win", "Scope 2", "Contractuel"],
    },
    {
        "id": "leds_gtb",
        "levier": "Efficacité",
        "title": "Passage LED + Gestion Technique Bâtiment",
        "desc": (
            "Remplacement de l'éclairage par des LED et mise en place d'une GTB pour le pilotage des équipements. "
            "Économies de 40-60% sur l'éclairage. Retour sur investissement rapide (<3 ans)."
        ),
        "gain_pct": 0.15,
        "effort": 2,
        "poste": "electricity",
        "tags": ["Quick win", "Scope 2", "Bâtiment"],
    },
    {
        "id": "solar_pv",
        "levier": "Substitution",
        "title": "Installation de panneaux solaires photovoltaïques",
        "desc": (
            "Couvrir 30-50% de la consommation électrique par du solaire. "
            "Réduction immédiate de la facture et des émissions scope 2. ROI typique en 5-7 ans. "
            "Aides CEE et subventions régionales disponibles."
        ),
        "gain_pct": 0.35,
        "effort": 3,
        "poste": "electricity",
        "tags": ["Scope 2", "Capex moyen", "Subvention"],
    },
    {
        "id": "audit_energy",
        "levier": "Efficacité",
        "title": "Audit énergétique & isolation bâtimentaire",
        "desc": (
            "Audit thermique + isolation des locaux. Identifier les 20% de sources responsables de 80% des pertes. "
            "Potentiel de réduction de 25-40% de la consommation. Obligatoire pour les >250 salariés (directive EU)."
        ),
        "gain_pct": 0.20,
        "effort": 3,
        "poste": "electricity",
        "tags": ["Bâtiment", "Scope 2", "Réglementaire"],
    },
    {
        "id": "eco_drive",
        "levier": "Efficacité",
        "title": "Formation éco-conduite",
        "desc": (
            "Former les conducteurs aux techniques d'éco-conduite : anticipation, régulateur de vitesse, "
            "pression des pneus optimale. Économies de carburant de 10-15% sans investissement matériel."
        ),
        "gain_pct": 0.12,
        "effort": 1,
        "poste": "fuel",
        "tags": ["Quick win", "Formation", "Scope 1"],
    },
    {
        "id": "ev_fleet",
        "levier": "Substitution",
        "title": "Électrification progressive du parc véhicules",
        "desc": (
            "Convertir progressivement la flotte thermique en véhicules électriques ou hybrides rechargeables. "
            "Réduction des émissions scope 1 de 70-80% sur les véhicules concernés. Bonus écologique disponible."
        ),
        "gain_pct": 0.60,
        "effort": 4,
        "poste": "fuel",
        "tags": ["Scope 1", "Transition", "Capex élevé"],
    },
    {
        "id": "train_sub",
        "levier": "Substitution",
        "title": "Report modal avion → train (<3h)",
        "desc": (
            "Politique voyages d'affaires : train systématique pour tout trajet <3h. "
            "L'avion émet 25x plus que le train. Économies immédiates avec des billets souvent moins chers. "
            "Impact scope 3 immédiat."
        ),
        "gain_pct": 0.70,
        "effort": 1,
        "poste": "flight",
        "tags": ["Quick win", "Politique voyage", "Scope 3"],
    },
    {
        "id": "visio",
        "levier": "Sobriété",
        "title": "Visioconférence & télétravail",
        "desc": (
            "Généraliser 2j/semaine de télétravail et remplacer 50% des vols courts par des visioconférences. "
            "Impact direct sur déplacements domicile-travail et missions. ROI immédiat."
        ),
        "gain_pct": 0.40,
        "effort": 1,
        "poste": "flight",
        "tags": ["Quick win", "Scope 3", "RH"],
    },
    {
        "id": "freight_opt",
        "levier": "Efficacité",
        "title": "Optimisation des tournées & taux de remplissage",
        "desc": (
            "Logiciel d'optimisation de tournées, amélioration du taux de remplissage des camions, "
            "regroupement des livraisons. Réduction de 20-30% des km parcourus à iso volume livré."
        ),
        "gain_pct": 0.25,
        "effort": 2,
        "poste": "freight",
        "tags": ["Logistique", "Scope 3", "Opex"],
    },
    {
        "id": "multimodal",
        "levier": "Substitution",
        "title": "Fret multimodal rail / fluvial",
        "desc": (
            "Transférer une partie du fret routier vers le rail ou le fluvial (3-5x moins émissif). "
            "Pertinent pour les flux réguliers sur longue distance. Prime Fret disponible (ADEME/DGITM)."
        ),
        "gain_pct": 0.50,
        "effort": 4,
        "poste": "freight",
        "tags": ["Scope 3", "Transport", "Subvention"],
    },
]
