"""
calculations.py — Pipeline ETL de calcul des émissions carbone
"""

from config import EMISSION_FACTORS


def _category_totals(posts: list[dict]) -> dict:
    totals: dict[str, float] = {"energie": 0.0, "achat": 0.0, "transport": 0.0}
    for p in posts:
        cat = p.get("category") or "achat"
        if cat not in totals:
            totals[cat] = 0.0
        totals[cat] += float(p.get("emissions") or 0.0)
    return totals


def calculate_emissions(raw_inputs: dict, *, factors: dict | None = None, custom_factors: list[dict] | None = None) -> dict:
    """
    Pipeline ETL :
      1. Lire les données brutes
      2. Appliquer le facteur d'émission
      3. Calculer les kgCO₂e par poste
      4. Agréger et trier
    """
    posts: list[dict] = []
    total = 0.0

    factors_map = factors or EMISSION_FACTORS

    for key, factor_data in factors_map.items():
        value     = float(raw_inputs.get(key, 0) or 0)
        emissions = value * factor_data["factor"]
        total    += emissions
        posts.append({
            "key":       key,
            "label":     factor_data["label"],
            "icon":      factor_data["icon"],
            "color":     factor_data["color"],
            "factor":    factor_data["factor"],
            "unit":      factor_data["unit"],
            "scope":     factor_data["scope"],
            "source":    factor_data.get("source", ""),
            "category":  factor_data.get("category", "achat"),
            "input":     value,
            "emissions": emissions,
            "share":     0.0,  # calculé après
        })

    for cf in (custom_factors or []):
        ckey = f"custom:{cf['id']}"
        value = float((raw_inputs.get("custom", {}) or {}).get(str(cf["id"]), 0) or 0)
        emissions = value * float(cf["factor"])
        total += emissions
        posts.append({
            "key": ckey,
            "label": cf["label"],
            "icon": cf.get("icon") or "➕",
            "color": cf.get("color") or "#4ade80",
            "factor": float(cf["factor"]),
            "unit": cf["unit"],
            "scope": cf.get("scope") or "Scope 3",
            "source": cf.get("source") or "Custom (IA)",
            "category": cf.get("category") or "achat",
            "input": value,
            "emissions": emissions,
            "share": 0.0,
            "custom_factor_id": cf["id"],
        })

    # Calcul des parts relatives
    for p in posts:
        p["share"] = (p["emissions"] / total * 100) if total else 0.0

    # Tri décroissant par émissions
    posts.sort(key=lambda x: x["emissions"], reverse=True)

    totals_by_category = _category_totals(posts)

    return {
        "posts": posts,
        "total": total,
        "totals_by_category": totals_by_category,
    }


def get_top3(results: dict) -> list:
    """Retourne les 3 postes les plus émetteurs."""
    return results["posts"][:3]


def score_actions(results: dict, action_levers: list) -> list:
    """
    Algorithme de priorisation des actions.
    Score = (gain_CO2 en % du total) / effort
    Un score élevé = meilleur rapport gain / effort.
    """
    total = results["total"]
    post_map = {p["key"]: p["emissions"] for p in results["posts"]}

    scored = []
    for action in action_levers:
        poste     = action["poste"]
        em_poste  = post_map.get(poste, 0)

        if em_poste <= 0:
            continue

        gain_kg = em_poste * action["gain_pct"]
        score   = (gain_kg / total * 100) / action["effort"] if total else 0

        scored.append({
            **action,
            "gain_kg":   gain_kg,
            "gain_pct_total": gain_kg / total * 100 if total else 0,
            "score":     round(score, 2),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored
