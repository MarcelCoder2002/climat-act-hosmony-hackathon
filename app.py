"""
ClimatAct — Diagnostic rapide des émissions & plan d'action priorisé
Stack : Python 3.10+ · Streamlit · SQLite · Plotly
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import sqlite3
import json
import io
import datetime
import os
from html import escape as html_escape
from pathlib import Path

from dotenv import load_dotenv

# ─── Config ──────────────────────────────────────────────────────────────────
from config import EMISSION_FACTORS, ACTION_LEVERS
from db import (
    init_db,
    save_diagnostic,
    load_diagnostics,
    delete_diagnostic,
    load_custom_factors,
    save_custom_factor,
    delete_custom_factor,
)
from calculations import calculate_emissions, get_top3, score_actions
from report import generate_html_report, generate_pdf_report
from llm import (
    generate_executive_summary,
    generate_recommendations,
    estimate_emission_factor,
)

load_dotenv()

st.set_page_config(
    page_title="ClimatAct",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS personnalisé ─────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;600;800&display=swap');

html, body, [class*="css"] { font-family: 'Syne', sans-serif; }

[data-testid="stSidebar"] { border-right: 1px solid #2a3a2a; }

.kpi-card {
    background: #111811;
    border: 1px solid #2a3a2a;
    border-radius: 12px;
    padding: 20px;
    text-align: center;
    border-top: 3px solid #4ade80;
}
.kpi-card.warn { border-top-color: #f59e0b; }
.kpi-card.danger { border-top-color: #ef4444; }
.kpi-value { font-size: 2rem; font-weight: 800; color: #e8f5e8; line-height: 1.1; }
.kpi-label { font-family: 'Space Mono', monospace; font-size: 0.65rem;
             color: #8aab8a; letter-spacing: 2px; text-transform: uppercase; margin-top: 6px; }
.kpi-unit  { font-family: 'Space Mono', monospace; font-size: 0.7rem; color: #4a5e4a; }

.action-card {
    background: #111811;
    border: 1px solid #2a3a2a;
    border-radius: 10px;
    padding: 18px 22px;
    margin-bottom: 14px;
    border-left: 4px solid #4ade80;
}
.action-title { font-size: 1rem; font-weight: 700; color: #e8f5e8; margin-bottom: 6px; }
.action-desc  { font-size: 0.85rem; color: #8aab8a; line-height: 1.6; }
.tag {
    display: inline-block;
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    padding: 2px 8px;
    border-radius: 4px;
    margin: 4px 3px 0 0;
    border: 1px solid;
}
.tag-green  { background: rgba(74,222,128,0.08);  color: #4ade80;  border-color: rgba(74,222,128,0.2); }
.tag-yellow { background: rgba(245,158,11,0.08); color: #f59e0b; border-color: rgba(245,158,11,0.2); }
.tag-blue   { background: rgba(34,211,238,0.08); color: #22d3ee; border-color: rgba(34,211,238,0.2); }
.tag-gray   { background: rgba(255,255,255,0.04); color: #8aab8a; border-color: rgba(255,255,255,0.1); }

.summary-box {
    background: #111811;
    border-left: 4px solid #4ade80;
    border-radius: 0 10px 10px 0;
    padding: 24px 28px;
    font-size: 0.9rem;
    line-height: 1.8;
    color: #e8f5e8;
    white-space: pre-wrap;
}

.section-header {
    font-size: 1.4rem;
    font-weight: 800;
    color: #e8f5e8;
    margin-bottom: 4px;
}
.section-sub {
    font-family: 'Space Mono', monospace;
    font-size: 0.7rem;
    color: #4a5e4a;
    margin-bottom: 24px;
    letter-spacing: 1px;
}

div[data-testid="metric-container"] {
    background: #111811;
    border: 1px solid #2a3a2a;
    border-radius: 10px;
    padding: 12px 16px;
}
</style>
""", unsafe_allow_html=True)

# ─── Init DB ──────────────────────────────────────────────────────────────────
init_db()

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🌿 ClimatAct")
    st.markdown(
        "<span style='font-family:Space Mono;font-size:0.65rem;color:#4a5e4a;letter-spacing:2px'>"
        "DIAGNOSTIC & PLAN D'ACTION</span>",
        unsafe_allow_html=True,
    )
    st.divider()

    page = st.radio(
        "Navigation",
        ["📋 Saisie des données", "📊 Résultats & Graphiques",
         "🎯 Plan d'action", "📈 Trajectoire", "📁 Historique", "📄 Export"],
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown(
        "<span style='font-family:Space Mono;font-size:0.6rem;color:#2a3a2a'>"
        "FACTEURS D'ÉMISSION (ADEME)</span>",
        unsafe_allow_html=True,
    )
    for k, v in EMISSION_FACTORS.items():
        st.markdown(
            f"<span style='font-family:Space Mono;font-size:0.65rem;color:#4a5e4a'>"
            f"{v['icon']} {v['label']}: <span style='color:#4ade80'>{v['factor']} kgCO₂e/{v['unit']}</span></span>",
            unsafe_allow_html=True,
        )

# ─── Helpers ──────────────────────────────────────────────────────────────────

def plotly_dark_layout(fig, height=380):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0f160f",
        font=dict(family="Space Mono", color="#8aab8a", size=11),
        margin=dict(l=10, r=10, t=40, b=10),
        height=height,
        showlegend=True,
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="#2a3a2a",
            font=dict(size=10),
        ),
    )
    fig.update_xaxes(gridcolor="#1a221a", linecolor="#2a3a2a", zerolinecolor="#2a3a2a")
    fig.update_yaxes(gridcolor="#1a221a", linecolor="#2a3a2a", zerolinecolor="#2a3a2a")
    return fig

# ─── Session state ────────────────────────────────────────────────────────────
if "results" not in st.session_state:
    st.session_state.results = None
if "inputs" not in st.session_state:
    st.session_state.inputs = {}
if "ai_summary" not in st.session_state:
    st.session_state.ai_summary = None
if "ai_recommendations" not in st.session_state:
    st.session_state.ai_recommendations = None
if "custom_factor_estimate" not in st.session_state:
    st.session_state.custom_factor_estimate = None

# ═════════════════════════════════════════════════════════════════════════════
# PAGE 1 — Saisie
# ═════════════════════════════════════════════════════════════════════════════
if page == "📋 Saisie des données":
    st.markdown('<div class="section-header">Saisie des activités</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">// RENSEIGNEZ VOS DONNÉES D\'ACTIVITÉ ANNUELLES OU IMPORTEZ UN CSV</div>', unsafe_allow_html=True)

    # ── Import CSV ──
    with st.expander("📂 Importer un fichier CSV", expanded=False):
        st.markdown(
            "<span style='font-family:Space Mono;font-size:0.7rem;color:#8aab8a'>"
            "Colonnes attendues : electricity_kwh, fuel_liters, flight_km, train_km, freight_tkm</span>",
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader("Choisir un fichier CSV", type="csv", label_visibility="collapsed")
        if uploaded:
            try:
                df_csv = pd.read_csv(uploaded)
                df_csv.columns = df_csv.columns.str.lower().str.strip()
                mapping = {
                    "electricity_kwh": "electricity", "fuel_liters": "fuel",
                    "flight_km": "flight", "train_km": "train", "freight_tkm": "freight",
                }
                for csv_col, key in mapping.items():
                    if csv_col in df_csv.columns:
                        st.session_state.inputs[key] = float(df_csv[csv_col].iloc[0])
                st.success("✓ CSV importé — champs pré-remplis ci-dessous")
            except Exception as e:
                st.error(f"Erreur lecture CSV : {e}")

    # ── Démos rapides ──
    col_d1, col_d2, col_d3, _ = st.columns([1, 1, 1, 3])
    demos = {
        "PME":         dict(electricity=85_000,  fuel=12_000, flight=50_000,    train=10_000, freight=20_000),
        "ETI":         dict(electricity=500_000, fuel=80_000, flight=400_000,   train=60_000, freight=200_000),
        "Grand groupe":dict(electricity=2_000_000,fuel=300_000,flight=2_000_000,train=200_000,freight=800_000),
    }
    with col_d1:
        if st.button("📊 Démo PME"):
            st.session_state.inputs = demos["PME"]
    with col_d2:
        if st.button("🏭 Démo ETI"):
            st.session_state.inputs = demos["ETI"]
    with col_d3:
        if st.button("🏢 Grand groupe"):
            st.session_state.inputs = demos["Grand groupe"]

    st.divider()

    # ── Formulaire ──
    inp = st.session_state.inputs

    custom_factors = load_custom_factors()
    if "custom" not in inp:
        inp["custom"] = {}

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**⚡ Énergie & Carburant**")
        elec = st.number_input("Électricité (kWh/an)", min_value=0.0, step=1000.0,
                               value=float(inp.get("electricity", 0)),
                               help="0,06 kgCO₂e/kWh — réseau français (RTE 2023)")
        fuel = st.number_input("Gazole (litres/an)", min_value=0.0, step=100.0,
                               value=float(inp.get("fuel", 0)),
                               help="2,6 kgCO₂e/litre — ADEME Base Carbone")

    with col2:
        st.markdown("**✈️ Déplacements**")
        flight = st.number_input("Avion (km·passager/an)", min_value=0.0, step=1000.0,
                                 value=float(inp.get("flight", 0)),
                                 help="0,25 kgCO₂e/km·pax — court/moyen courrier")
        train  = st.number_input("Train (km·passager/an)", min_value=0.0, step=1000.0,
                                 value=float(inp.get("train", 0)),
                                 help="0,01 kgCO₂e/km·pax — TGV/TER")

    st.markdown("**🚛 Fret & Logistique**")
    freight = st.number_input("Fret routier (tonnes·km/an)", min_value=0.0, step=1000.0,
                              value=float(inp.get("freight", 0)),
                              help="0,1 kgCO₂e/tonne·km — ADEME Base Carbone")

    with st.expander("➕ Postes personnalisés (facteurs sauvegardés)", expanded=False):
        if not custom_factors:
            st.info("Aucun facteur personnalisé. Utilisez l'estimation IA ci-dessous pour en créer un.")
        else:
            st.markdown(
                "<span style='font-family:Space Mono;font-size:0.7rem;color:#8aab8a'>"
                "Saisissez une quantité pour chaque poste personnalisé à inclure au calcul.</span>",
                unsafe_allow_html=True,
            )
            for cf in custom_factors:
                key = str(cf["id"])
                label = f"{cf['label']} ({cf['unit']}) — {cf['factor']} kgCO₂e/{cf['unit']} · {cf['category']} · {cf['scope']}"
                inp["custom"][key] = st.number_input(
                    label,
                    min_value=0.0,
                    step=1.0,
                    value=float((inp.get("custom", {}) or {}).get(key, 0) or 0),
                )

            st.divider()
            col_cf_del1, col_cf_del2 = st.columns([3, 1])
            with col_cf_del1:
                del_id = st.selectbox(
                    "Supprimer un facteur personnalisé",
                    options=[None] + [cf["id"] for cf in custom_factors],
                    format_func=lambda x: "(sélectionner)" if x is None else f"#{x}",
                )
            with col_cf_del2:
                st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
                if st.button("🗑 Supprimer", use_container_width=True, disabled=del_id is None):
                    delete_custom_factor(int(del_id))
                    st.success(f"Facteur personnalisé #{del_id} supprimé")
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("🤖 Estimer un facteur d'émission via IA", expanded=False):
        st.markdown(
            "<span style='font-family:Space Mono;font-size:0.7rem;color:#8aab8a'>"
            "Décrivez l'achat/activité (ex: 'achat de papier A4', 'repas cantine', 'serveur cloud', 'acier', etc.). "
            "L'IA propose un facteur (kgCO₂e/unité) et une catégorie (energie/achat/transport).</span>",
            unsafe_allow_html=True,
        )
        desc = st.text_area("Description", value="", height=100, label_visibility="collapsed")
        col_est1, col_est2 = st.columns([1.2, 2.8])
        with col_est1:
            if st.button("🧪 Estimer", use_container_width=True, disabled=not desc.strip()):
                try:
                    with st.spinner("Estimation du facteur via IA…"):
                        st.session_state.custom_factor_estimate = estimate_emission_factor(description=desc)
                except Exception as e:
                    st.session_state.custom_factor_estimate = None
                    st.error(f"Erreur estimation IA : {e}")
        with col_est2:
            est = st.session_state.custom_factor_estimate
            if est:
                st.markdown(
                    f"<div class='summary-box' style='border-left-color:#22c55e'>"
                    f"<div style='font-family:Space Mono;color:#8aab8a;font-size:0.7rem'>PROPOSITION</div>"
                    f"<div style='margin-top:6px'><b>{html_escape(est['label'])}</b></div>"
                    f"<div style='margin-top:6px'>Facteur: <b>{est['factor']}</b> kgCO₂e/{html_escape(est['unit'])}</div>"
                    f"<div>Catégorie: <b>{html_escape(est['category'])}</b> · Scope: <b>{html_escape(est['scope'])}</b></div>"
                    f"<div style='margin-top:6px;color:#8aab8a'>Source: {html_escape(est['source'])}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                if st.button("💾 Sauvegarder ce facteur", use_container_width=True):
                    try:
                        new_id = save_custom_factor(
                            label=est["label"],
                            factor=float(est["factor"]),
                            unit=est["unit"],
                            category=est["category"],
                            scope=est["scope"],
                            source=est["source"],
                            meta={"assumptions": est.get("assumptions", [])},
                        )
                        st.success(f"Facteur personnalisé sauvegardé (#{new_id})")
                        st.session_state.custom_factor_estimate = None
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erreur sauvegarde : {e}")

    company = st.text_input("Nom de l'entreprise (optionnel)", value=inp.get("company", ""))

    col_p1, col_p2, col_p3 = st.columns([1.4, 1.2, 1.4])
    with col_p1:
        period_mode = st.radio(
            "Période",
            options=["Annuel", "Mensuel"],
            horizontal=True,
            index=0 if int(inp.get("month", 0) or 0) == 0 else 1,
        )
    with col_p2:
        year = st.number_input(
            "Année",
            min_value=2000,
            max_value=2100,
            value=int(inp.get("year", datetime.datetime.now().year) or datetime.datetime.now().year),
            step=1,
        )
    with col_p3:
        if period_mode == "Mensuel":
            month = st.selectbox(
                "Mois",
                options=list(range(1, 13)),
                index=max(0, int((inp.get("month", 1) or 1)) - 1),
                format_func=lambda m: f"{m:02d}",
            )
        else:
            month = 0

    st.divider()
    col_btn1, col_btn2, _ = st.columns([2, 1, 4])
    with col_btn1:
        if st.button("⚡ CALCULER LES ÉMISSIONS", type="primary", use_container_width=True):
            raw = dict(
                electricity=elec,
                fuel=fuel,
                flight=flight,
                train=train,
                freight=freight,
                custom=inp.get("custom", {}),
            )
            results = calculate_emissions(raw, custom_factors=custom_factors)
            st.session_state.results = results
            st.session_state.inputs  = {**raw, "company": company, "year": int(year), "month": int(month)}
            st.session_state.ai_summary = None
            st.session_state.ai_recommendations = None
            # Save to DB
            diag_id = save_diagnostic(company or "Anonyme", int(year), int(month), st.session_state.inputs, results)
            st.session_state.diag_id = diag_id
            per_unit = "/mois" if int(month) else "/an"
            st.success(f"✓ Calcul terminé — **{results['total']/1000:.1f} tCO₂e{per_unit}** | ID diagnostic : #{diag_id}")
            st.info("→ Consultez les onglets **Résultats**, **Plan d'action** et **Trajectoire**")
    with col_btn2:
        if st.button("🗑 Réinitialiser", use_container_width=True):
            st.session_state.inputs  = {}
            st.session_state.results = None
            st.rerun()

# ═════════════════════════════════════════════════════════════════════════════
# PAGE 2 — Résultats
# ═════════════════════════════════════════════════════════════════════════════
elif page == "📊 Résultats & Graphiques":
    st.markdown('<div class="section-header">Diagnostic carbone</div>', unsafe_allow_html=True)

    if not st.session_state.results:
        st.warning("⚠️ Aucun calcul effectué. Renseignez vos données dans **Saisie des données**.")
        st.stop()

    res   = st.session_state.results
    total = res["total"]
    posts = res["posts"]
    top3  = get_top3(res)
    totals_by_category = res.get("totals_by_category") or {}

    # ── KPIs ──
    company = st.session_state.inputs.get("company", "Entreprise")
    y = int(st.session_state.inputs.get("year") or 0)
    m = int(st.session_state.inputs.get("month") or 0)
    period_label = f"{y}-{m:02d}" if m else str(y)
    per_unit = "/mois" if m else "/an"
    st.markdown(
        f"<span style='font-family:Space Mono;font-size:0.7rem;color:#4a5e4a'>"
        f"// {company.upper()} — {period_label}</span>",
        unsafe_allow_html=True,
    )

    kpi_cols = st.columns(4)
    level_classes = ["danger", "warn", "", ""]
    kpi_data = [
        ("TOTAL", f"{total/1000:.1f}", f"tCO₂e{per_unit}", ""),
        (top3[0]["label"], f"{top3[0]['emissions']/1000:.1f}", "tCO₂e", f"{top3[0]['share']:.0f}% du total"),
        (top3[1]["label"], f"{top3[1]['emissions']/1000:.1f}", "tCO₂e", f"{top3[1]['share']:.0f}% du total"),
        (top3[2]["label"], f"{top3[2]['emissions']/1000:.1f}", "tCO₂e", f"{top3[2]['share']:.0f}% du total"),
    ]
    for i, (col, (label, val, unit, sub)) in enumerate(zip(kpi_cols, kpi_data)):
        with col:
            cls = level_classes[i]
            st.markdown(
                f'<div class="kpi-card {cls}">'
                f'<div class="kpi-label">{label}</div>'
                f'<div class="kpi-value">{val}</div>'
                f'<div class="kpi-unit">{unit}</div>'
                f'<div class="kpi-unit" style="color:#4ade80;margin-top:4px">{sub}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.divider()

    # ── Charts ──
    col_bar, col_pie = st.columns(2)

    labels    = [p["label"] for p in posts]
    values_t  = [p["emissions"] / 1000 for p in posts]
    colors    = [p["color"] for p in posts]

    with col_bar:
        fig_bar = go.Figure(go.Bar(
            x=labels, y=values_t,
            marker_color=colors,
            marker_line_width=0,
            text=[f"{v:.1f} t" for v in values_t],
            textposition="outside",
            textfont=dict(family="Space Mono", size=10, color="#8aab8a"),
        ))
        fig_bar.update_layout(title=f"Émissions par poste (tCO₂e{per_unit})")
        plotly_dark_layout(fig_bar)
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_pie:
        fig_pie = go.Figure(go.Pie(
            labels=labels, values=values_t,
            marker=dict(colors=colors, line=dict(color="#111811", width=3)),
            hole=0.55,
            textinfo="label+percent",
            textfont=dict(family="Space Mono", size=10),
        ))
        fig_pie.update_layout(title="Part relative par poste")
        plotly_dark_layout(fig_pie)
        st.plotly_chart(fig_pie, use_container_width=True)

    # ── Top 3 détail ──
    st.markdown("**🏆 Top 3 contributeurs**")
    for i, item in enumerate(top3):
        rank_colors = ["#f59e0b", "#94a3b8", "#b45309"]
        bar_pct = item["share"]
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:14px;padding:12px 0;border-bottom:1px solid #1a221a">
              <div style="font-family:Space Mono;font-size:1.4rem;color:{rank_colors[i]};min-width:36px">#{i+1}</div>
              <div style="flex:1">
                <div style="font-weight:700;font-size:0.95rem">{item['icon']} {item['label']}</div>
                <div style="font-family:Space Mono;font-size:0.7rem;color:#4a5e4a">
                  {item['input']:,.0f} {item['unit']} → {item['emissions']:,.0f} kgCO₂e
                </div>
              </div>
              <div style="flex:2;background:#1a221a;border-radius:4px;height:8px;overflow:hidden">
                <div style="width:{bar_pct:.1f}%;height:100%;background:{rank_colors[i]};border-radius:4px"></div>
              </div>
              <div style="font-family:Space Mono;font-size:0.75rem;color:#8aab8a;min-width:44px;text-align:right">{bar_pct:.1f}%</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# ═════════════════════════════════════════════════════════════════════════════
# PAGE 3 — Plan d'action
# ═════════════════════════════════════════════════════════════════════════════
elif page == "🎯 Plan d'action":
    st.markdown('<div class="section-header">Plan d\'action priorisé</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">// 5 ACTIONS CLASSÉES PAR SCORE GAIN CO₂ / EFFORT</div>', unsafe_allow_html=True)

    if not st.session_state.results:
        st.warning("⚠️ Lancez d'abord le calcul dans **Saisie des données**.")
        st.stop()

    res     = st.session_state.results
    actions = score_actions(res, ACTION_LEVERS)[:5]
    top3    = get_top3(res)

    effort_labels = ["", "Faible ✦", "Modéré ✦✦", "Significatif ✦✦✦", "Élevé ✦✦✦✦", "Très élevé ✦✦✦✦✦"]
    effort_colors = ["", "#4ade80", "#86efac", "#f59e0b", "#fb923c", "#ef4444"]
    border_colors = ["#4ade80", "#22c55e", "#f59e0b", "#a78bfa", "#ef4444"]

    for i, a in enumerate(actions):
        gain_t   = a["gain_kg"] / 1000
        eff_col  = effort_colors[a["effort"]]
        tags_html = "".join([f'<span class="tag tag-gray">{t}</span>' for t in a["tags"]])
        st.markdown(
            f"""
            <div class="action-card" style="border-left-color:{border_colors[i]}">
              <div style="display:flex;justify-content:space-between;align-items:flex-start">
                <div style="flex:1">
                  <div style="font-family:Space Mono;font-size:0.65rem;color:#4a5e4a;margin-bottom:4px">ACTION 0{i+1}</div>
                  <div class="action-title">{a['title']}</div>
                  <div class="action-desc">{a['desc']}</div>
                  <div style="margin-top:10px">
                    <span class="tag tag-green">⚙️ {a['levier']}</span>
                    <span class="tag tag-green">↓ {gain_t:.1f} tCO₂e/an</span>
                    <span class="tag tag-yellow" style="border-color:{eff_col}30;color:{eff_col};background:{eff_col}12">
                      Effort: {effort_labels[a['effort']]}
                    </span>
                    {tags_html}
                  </div>
                </div>
                <div style="text-align:center;margin-left:20px">
                  <div style="width:56px;height:56px;border-radius:50%;border:2px solid {border_colors[i]};
                    display:flex;align-items:center;justify-content:center;
                    font-family:Space Mono;font-size:1rem;font-weight:700;color:{border_colors[i]}">
                    {a['score']:.1f}
                  </div>
                  <div style="font-family:Space Mono;font-size:0.55rem;color:#4a5e4a;margin-top:4px;letter-spacing:1px">SCORE</div>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()
    st.markdown("**📝 Résumé exécutif**")

    col_ai_1, col_ai_2, _ = st.columns([1.4, 1.1, 3.5])
    with col_ai_1:
        if st.button(
            "🔄 Régénérer le résumé IA",
            type="secondary",
            use_container_width=True,
            help="Regénère le résumé via Ollama (local)",
        ):
            st.session_state.ai_summary = None

    if st.session_state.ai_summary is None:
        try:
            with st.spinner("Génération automatique du résumé IA…"):
                st.session_state.ai_summary = generate_executive_summary(
                    st.session_state.results,
                    st.session_state.inputs,
                    actions,
                    get_top3(st.session_state.results),
                )
        except Exception as e:
            st.error(f"Erreur génération IA : {e}")
            st.stop()

    raw_lines = [l.rstrip() for l in str(st.session_state.ai_summary).splitlines()]
    bullet_items = [html_escape(l[2:].strip()) for l in raw_lines if l.startswith("- ")]
    text_lines = [html_escape(l) for l in raw_lines if not l.startswith("- ") and l]

    text_html = "<br/>".join(text_lines)
    bullets_html = "".join(f"<li>{b}</li>" for b in bullet_items)
    bullets_block = f"<ul style='margin:10px 0 0 18px'>{bullets_html}</ul>" if bullets_html else ""

    st.markdown(
        f'<div class="summary-box"><div style="white-space:normal">{text_html}{bullets_block}</div></div>',
        unsafe_allow_html=True,
    )

# ═════════════════════════════════════════════════════════════════════════════
# PAGE 4 — Trajectoire
# ═════════════════════════════════════════════════════════════════════════════
elif page == "📈 Trajectoire":
    st.markdown('<div class="section-header">Trajectoire de réduction</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">// BASELINE VS SCÉNARIO — COURBE MACC SIMPLIFIÉE</div>', unsafe_allow_html=True)

    if not st.session_state.results:
        st.warning("⚠️ Lancez d'abord le calcul dans **Saisie des données**.")
        st.stop()

    res     = st.session_state.results
    total   = res["total"]
    actions = score_actions(res, ACTION_LEVERS)
    top3_a  = actions[:3]

    annual_red = sum(a["gain_kg"] for a in top3_a)
    red_pct    = annual_red / total if total else 0

    year_ref = int(st.session_state.inputs.get("year", datetime.datetime.now().year) or datetime.datetime.now().year)
    month_ref = int(st.session_state.inputs.get("month", 0) or 0)

    if month_ref:
        # Pas mensuel: 24 mois d'horizon
        steps = 24
        labels = []
        y0, m0 = year_ref, month_ref
        for i in range(steps):
            mi = (m0 - 1 + i) % 12 + 1
            yi = y0 + (m0 - 1 + i) // 12
            labels.append(f"{yi}-{mi:02d}")

        # Conversion taux annuels -> mensuels
        g_month = 1.02 ** (1 / 12)
        r_month = 0.98 ** (1 / 12)
        t_month = 0.925 ** (1 / 12)

        baseline = [total / 1000 * (g_month ** i) for i in range(steps)]
        scenario = [
            total / 1000 * (r_month ** i) * (1 - red_pct * min(i / 12, 1))
            for i in range(steps)
        ]
        target_1p5 = [total / 1000 * (t_month ** i) for i in range(steps)]
        x_labels = labels
        per_unit = "/mois"
        baseline_label = f"Baseline {labels[0]}"
        objective_label = f"Objectif {labels[-1]} (scénario)"
        red_value = annual_red / 1000 / 12
        red_delta = f"-{red_value:.2f} t/mois"
    else:
        # Pas annuel: 6 ans d'horizon
        years = list(range(year_ref, year_ref + 6))
        baseline = [total / 1000 * (1.02 ** i) for i in range(6)]
        scenario = [total / 1000 * (0.98 ** i) * (1 - red_pct * min(i / 2, 1)) for i in range(6)]
        target_1p5 = [total / 1000 * (0.925 ** i) for i in range(6)]  # -7.5%/an (SBTi 1.5°C)
        x_labels = years
        per_unit = "/an"
        baseline_label = "Baseline " + str(year_ref)
        objective_label = f"Objectif {year_ref+5} (scénario)"
        red_delta = f"-{annual_red/1000:.1f} t/an"

    # ── KPIs trajectoire ──
    k1, k2, k3 = st.columns(3)
    with k1:
        st.metric(baseline_label, f"{total/1000:.1f} tCO₂e{per_unit}")
    with k2:
        st.metric("Réduction potentielle", f"-{red_pct*100:.0f}%", delta=red_delta)
    with k3:
        st.metric(objective_label, f"{scenario[-1]:.1f} tCO₂e{per_unit}")

    st.divider()

    # ── Courbe de réduction ──
    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(
        x=x_labels, y=baseline, name="Baseline (sans action)",
        line=dict(color="#ef4444", width=2, dash="dash"),
        fill="tozeroy", fillcolor="rgba(239,68,68,0.05)",
    ))
    fig_trend.add_trace(go.Scatter(
        x=x_labels, y=target_1p5, name="Trajectoire SBTi 1.5°C",
        line=dict(color="#f59e0b", width=1.5, dash="dot"),
    ))
    fig_trend.add_trace(go.Scatter(
        x=x_labels, y=scenario, name="Scénario (top 3 actions)",
        line=dict(color="#4ade80", width=3),
        fill="tozeroy", fillcolor="rgba(74,222,128,0.07)",
        mode="lines+markers", marker=dict(size=7, color="#4ade80"),
    ))
    fig_trend.update_layout(
        title="Courbe de réduction des émissions (tCO₂e/période)",
        xaxis_title="Période",
        yaxis_title="tCO₂e/période",
    )
    plotly_dark_layout(fig_trend, height=400)
    st.plotly_chart(fig_trend, use_container_width=True)

    # ── Actions appliquées ──
    st.markdown("**🔍 Top 3 actions intégrées au scénario**")
    for a in top3_a:
        st.markdown(
            f"→ **{a['title']}** — {a['gain_kg']/1000:.1f} tCO₂e/an économisés "
            f"({a['gain_kg']/total*100:.1f}% du total)",
        )

    st.divider()

    # ── Courbe MACC ──
    st.markdown("**📉 Courbe MACC — Gain CO₂ vs Effort**")
    st.markdown(
        "<span style='font-family:Space Mono;font-size:0.65rem;color:#4a5e4a'>"
        "Abscisse = coût-effort relatif (1=faible, 5=très élevé) · Ordonnée = gain annuel (tCO₂e)</span>",
        unsafe_allow_html=True,
    )

    macc_actions = sorted(actions[:8], key=lambda a: a["effort"])
    macc_x       = [a["effort"] + i * 0.15 for i, a in enumerate(macc_actions)]
    macc_y       = [a["gain_kg"] / 1000 for a in macc_actions]
    macc_labels  = [a["title"][:26] + "…" if len(a["title"]) > 26 else a["title"] for a in macc_actions]
    macc_colors  = [EMISSION_FACTORS[a["poste"]]["color"] for a in macc_actions]
    macc_widths  = [max(0.3, a["gain_kg"] / total * 5) for a in macc_actions]

    fig_macc = go.Figure()
    for i, (x, y, lbl, col, w) in enumerate(zip(macc_x, macc_y, macc_labels, macc_colors, macc_widths)):
        fig_macc.add_trace(go.Bar(
            x=[lbl], y=[y],
            marker_color=col,
            marker_line_width=0,
            name=lbl,
            text=[f"{y:.1f} t"],
            textposition="outside",
            textfont=dict(family="Space Mono", size=9, color="#8aab8a"),
            width=0.6,
            customdata=[[macc_actions[i]["effort"], macc_actions[i]["levier"]]],
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Gain : %{y:.1f} tCO₂e/an<br>"
                "Effort : %{customdata[0]}/5<br>"
                "Levier : %{customdata[1]}<extra></extra>"
            ),
        ))

    fig_macc.update_layout(
        title="Courbe MACC — actions classées par effort croissant",
        xaxis_title="Action",
        yaxis_title="Gain CO₂ (tCO₂e/an)",
        showlegend=False,
        bargap=0.3,
    )
    plotly_dark_layout(fig_macc, height=380)
    st.plotly_chart(fig_macc, use_container_width=True)

# ═════════════════════════════════════════════════════════════════════════════
# PAGE 5 — Historique
# ═════════════════════════════════════════════════════════════════════════════
elif page == "📁 Historique":
    st.markdown('<div class="section-header">Historique des diagnostics</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">// DIAGNOSTICS SAUVEGARDÉS EN BASE SQLITE</div>', unsafe_allow_html=True)

    records = load_diagnostics()
    if not records:
        st.info("Aucun diagnostic enregistré pour l'instant.")
    else:
        def _period_str(row):
            y = int(row[2])
            m = int(row[3])
            return f"{y}-{m:02d}" if m else str(y)

        df_hist = pd.DataFrame(records, columns=["ID", "Entreprise", "Année", "Mois", "Total (tCO₂e)", "Date"])
        df_hist["Période"] = [
            _period_str(r)
            for r in records
        ]
        df_hist = df_hist[["ID", "Entreprise", "Période", "Total (tCO₂e)", "Date"]]
        df_hist["Total (tCO₂e)"] = df_hist["Total (tCO₂e)"].round(2)
        st.dataframe(df_hist, use_container_width=True, hide_index=True)

        col_sel, col_del = st.columns([3, 1])
        with col_sel:
            sel_id = st.number_input("ID à supprimer", min_value=1, step=1)
        with col_del:
            st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
            if st.button("🗑 Supprimer", use_container_width=True):
                delete_diagnostic(int(sel_id))
                st.success(f"Diagnostic #{sel_id} supprimé")
                st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# PAGE 6 — Export
# ═════════════════════════════════════════════════════════════════════════════
elif page == "📄 Export":
    st.markdown('<div class="section-header">Export du rapport</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">// RAPPORT PÉDAGOGIQUE COMPLET — PDF · HTML · CSV</div>', unsafe_allow_html=True)

    if not st.session_state.results:
        st.warning("⚠️ Lancez d'abord le calcul dans **Saisie des données**.")
        st.stop()

    res     = st.session_state.results
    inputs  = st.session_state.inputs
    actions = score_actions(res, ACTION_LEVERS)[:5]
    top3    = get_top3(res)
    year = int(inputs.get("year", datetime.datetime.now().year) or datetime.datetime.now().year)
    month = int(inputs.get("month", 0) or 0)
    period_label = f"{year}-{month:02d}" if month else str(year)

    if st.session_state.ai_summary is None:
        with st.spinner("Génération du résumé IA (Ollama)…"):
            st.session_state.ai_summary = generate_executive_summary(res, inputs, actions, top3)

    col_r1, col_r2, _ = st.columns([1.6, 1.6, 3])
    with col_r1:
        if st.button(
            "🧠 Régénérer résumé IA",
            use_container_width=True,
            help="Regénère le résumé via Ollama (local)",
        ):
            st.session_state.ai_summary = None
    with col_r2:
        if st.button(
            "🛠 Régénérer recommandations IA",
            use_container_width=True,
            help="Regénère les recommandations via Ollama (local)",
        ):
            st.session_state.ai_recommendations = None

    if st.session_state.ai_recommendations is None:
        with st.spinner("Génération des recommandations IA (Ollama)…"):
            st.session_state.ai_recommendations = generate_recommendations(res, inputs, actions, top3)

    # ── Génération des fichiers ──
    with st.spinner("Génération du rapport en cours…"):
        pdf_bytes   = generate_pdf_report(
            res,
            inputs,
            actions,
            top3,
            executive_summary=st.session_state.ai_summary,
            recommendations=st.session_state.ai_recommendations,
        )
        html_report = generate_html_report(
            res,
            inputs,
            actions,
            top3,
            executive_summary=st.session_state.ai_summary,
            recommendations=st.session_state.ai_recommendations,
        )

        rows = [
            {
                "poste":            p["label"],
                "consommation":     p["input"],
                "unite":            p["unit"],
                "facteur_kgco2e":   p["factor"],
                "emissions_kgco2e": round(p["emissions"], 1),
                "part_pct":         round(p["share"], 2),
            }
            for p in res["posts"]
        ]
        rows.append({
            "poste": "TOTAL", "consommation": "", "unite": "",
            "facteur_kgco2e": "", "emissions_kgco2e": round(res["total"], 1), "part_pct": 100.0,
        })
        csv_out = pd.DataFrame(rows).to_csv(index=False)

    # ── Boutons de téléchargement ──
    st.markdown("**⬇️ Télécharger le rapport**")
    col_pdf, col_html, col_csv = st.columns(3)

    with col_pdf:
        st.download_button(
            label="📕 Rapport PDF",
            data=pdf_bytes,
            file_name=f"rapport-carbone-{period_label}.pdf",
            mime="application/pdf",
            use_container_width=True,
            type="primary",
            help="Rapport complet avec résultats, graphiques et plan d'action — format PDF natif",
        )

    with col_html:
        st.download_button(
            label="📄 Rapport HTML",
            data=html_report,
            file_name=f"rapport-carbone-{period_label}.html",
            mime="text/html",
            use_container_width=True,
            help="Rapport interactif ouvrable dans un navigateur",
        )

    with col_csv:
        st.download_button(
            label="📊 Données CSV",
            data=csv_out,
            file_name=f"resultats-carbone-{period_label}.csv",
            mime="text/csv",
            use_container_width=True,
            help="Tableau des émissions par poste, importable dans Excel",
        )

    st.divider()

    # ── Aperçu ──
    st.markdown("**👁 Aperçu du rapport HTML**")
    with st.expander("Voir le rapport", expanded=True):
        st.components.v1.html(html_report, height=720, scrolling=True)
