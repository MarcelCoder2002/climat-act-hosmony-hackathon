"""
report.py — Générateur de rapports HTML et PDF (ReportLab)
"""

import datetime
import io
from calculations import score_actions
from html import escape as html_escape

# ─── PDF via ReportLab ────────────────────────────────────────────────────────
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether,
)
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics import renderPDF

# ── Palette ──
C_BG       = colors.HexColor("#0a0f0a")
C_GREEN    = colors.HexColor("#4ade80")
C_GREEN2   = colors.HexColor("#22c55e")
C_DARK     = colors.HexColor("#1a4a1a")
C_SURFACE  = colors.HexColor("#f8fdf8")
C_BORDER   = colors.HexColor("#d0e8d0")
C_MUTED    = colors.HexColor("#6b8f6b")
C_WARN     = colors.HexColor("#f59e0b")
C_DANGER   = colors.HexColor("#ef4444")
C_WHITE    = colors.white
C_BLACK    = colors.HexColor("#111111")
C_HEADER   = colors.HexColor("#e8f5e8")

POST_COLORS = {
    "electricity": colors.HexColor("#4ade80"),
    "fuel":        colors.HexColor("#f59e0b"),
    "flight":      colors.HexColor("#ef4444"),
    "train":       colors.HexColor("#22d3ee"),
    "freight":     colors.HexColor("#a78bfa"),
}

EFFORT_LABELS = ["", "Faible", "Modéré", "Significatif", "Élevé", "Très élevé"]


def _chunk_text(s: str, max_len: int = 220) -> list[str]:
    s = (s or "").strip()
    if not s:
        return []
    out: list[str] = []
    buf = s
    while len(buf) > max_len:
        cut = buf.rfind(" ", 0, max_len)
        if cut <= 0:
            cut = max_len
        out.append(buf[:cut].strip())
        buf = buf[cut:].strip()
    if buf:
        out.append(buf)
    return out


def _boxed_paragraphs(paragraphs: list[Paragraph], *, accent_color, width: int = 455) -> Table:
    rows = [[p] for p in paragraphs]
    t = Table(rows, colWidths=[width], hAlign="LEFT", repeatRows=0)
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, C_BORDER),
                ("BACKGROUND", (0, 0), (-1, -1), C_SURFACE),
                ("LINEBEFORE", (0, 0), (0, -1), 4, accent_color),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    return t


def _styles():
    base = getSampleStyleSheet()
    def S(name, **kw):
        return ParagraphStyle(name, **kw)

    return {
        "title": S("rTitle",
            fontName="Helvetica-Bold", fontSize=22, textColor=C_DARK,
            spaceAfter=2, leading=26),
        "subtitle": S("rSubtitle",
            fontName="Helvetica", fontSize=10, textColor=C_MUTED,
            spaceAfter=14, leading=14),
        "h2": S("rH2",
            fontName="Helvetica-Bold", fontSize=13, textColor=C_DARK,
            spaceBefore=18, spaceAfter=8, leading=16),
        "body": S("rBody",
            fontName="Helvetica", fontSize=10, textColor=C_BLACK,
            leading=15, spaceAfter=6),
        "mono": S("rMono",
            fontName="Courier", fontSize=9, textColor=C_MUTED,
            leading=13, spaceAfter=4),
        "summary": S("rSummary",
            fontName="Courier", fontSize=9, textColor=C_BLACK,
            leading=15, spaceAfter=4, leftIndent=12),
        "tag_green": S("rTagG",
            fontName="Helvetica-Bold", fontSize=8, textColor=C_DARK,
            leading=10),
        "caption": S("rCaption",
            fontName="Helvetica-Oblique", fontSize=8, textColor=C_MUTED,
            leading=11, spaceAfter=2),
    }


def _section_title(text: str, st: dict):
    """Titre de section avec barre verte à gauche."""
    return [
        HRFlowable(width="100%", thickness=0.5, color=C_BORDER, spaceAfter=4),
        Paragraph(text, st["h2"]),
    ]


def _kpi_table(kpis: list) -> Table:
    """Grille de KPIs (label, valeur, unité)."""
    cells = []
    for label, value, unit in kpis:
        cells.append([
            Paragraph(f"<font color='#6b8f6b' size='7'>{label}</font>", ParagraphStyle("k", fontName="Helvetica", fontSize=7, leading=9)),
            Paragraph(f"<b>{value}</b>", ParagraphStyle("v", fontName="Helvetica-Bold", fontSize=16, leading=18, textColor=C_DARK)),
            Paragraph(f"<font color='#6b8f6b'>{unit}</font>", ParagraphStyle("u", fontName="Helvetica", fontSize=8, leading=10, textColor=C_MUTED)),
        ])

    n = len(kpis)
    col_w = (A4[0] - 40*mm) / n
    t = Table([cells[i] for i in range(n)], colWidths=[col_w]*n, hAlign="LEFT")

    style = [
        ("BOX",        (0,0), (-1,-1), 0.5, C_BORDER),
        ("INNERGRID",  (0,0), (-1,-1), 0.5, C_BORDER),
        ("BACKGROUND", (0,0), (-1,-1), C_SURFACE),
        ("TOPPADDING", (0,0), (-1,-1), 10),
        ("BOTTOMPADDING", (0,0), (-1,-1), 10),
        ("LEFTPADDING",  (0,0), (-1,-1), 12),
        ("RIGHTPADDING", (0,0), (-1,-1), 12),
        ("LINEABOVE",  (0,0), (-1,0), 3, C_GREEN),
    ]
    # Top border rouge pour 1er KPI (total)
    style.append(("LINEABOVE", (0,0), (0,0), 3, C_DARK))
    t.setStyle(TableStyle(style))
    return t


def _bar_chart_drawing(posts: list, total: float, width: float = 460) -> Drawing:
    """Mini bar chart horizontal en ReportLab Drawing."""
    bar_h    = 14
    gap      = 6
    label_w  = 80
    num_w    = 55
    bar_area = width - label_w - num_w - 20
    height   = len(posts) * (bar_h + gap) + 20

    d = Drawing(width, height)
    max_em = max(p["emissions"] for p in posts) if posts else 1

    for i, p in enumerate(posts):
        y     = height - 18 - i * (bar_h + gap)
        ratio = p["emissions"] / max_em if max_em else 0
        bw    = max(2, ratio * bar_area)
        col   = POST_COLORS.get(p["key"], C_GREEN)

        # Label
        d.add(String(0, y + 2, f"{p['icon']} {p['label'][:14]}",
                     fontName="Helvetica", fontSize=8, fillColor=C_BLACK))
        # Bar background
        d.add(Rect(label_w, y, bar_area, bar_h,
                   fillColor=colors.HexColor("#e8f5e8"), strokeColor=None))
        # Bar value
        d.add(Rect(label_w, y, bw, bar_h,
                   fillColor=col, strokeColor=None))
        # Value text
        val_t = f"{p['emissions']/1000:.1f} t ({p['share']:.0f}%)"
        d.add(String(label_w + bar_area + 6, y + 2, val_t,
                     fontName="Courier", fontSize=7.5, fillColor=C_MUTED))

    return d


def generate_pdf_report(results: dict, inputs: dict, actions: list, top3: list, executive_summary: str, recommendations: str) -> bytes:
    """Génère un rapport PDF complet et retourne les bytes."""
    buf     = io.BytesIO()
    company = inputs.get("company", "Entreprise") or "Entreprise"
    year    = inputs.get("year", datetime.datetime.now().year)
    now     = datetime.datetime.now().strftime("%d/%m/%Y à %H:%M")
    total   = results["total"]
    total_t = total / 1000
    equiv   = int(total / 5500)
    st      = _styles()

    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=20*mm, rightMargin=20*mm,
        topMargin=18*mm, bottomMargin=18*mm,
        title=f"Rapport Carbone — {company} {year}",
        author="ClimatAct",
    )

    story = []

    # ── En-tête ──────────────────────────────────────────────────────────────
    story.append(Paragraph("🌿 Rapport Diagnostic Carbone", st["title"]))
    story.append(Paragraph(
        f"<b>{company}</b> &nbsp;·&nbsp; Année {year} &nbsp;·&nbsp; Généré le {now}",
        st["subtitle"],
    ))
    story.append(HRFlowable(width="100%", thickness=2, color=C_GREEN, spaceAfter=14))

    # ── KPIs ─────────────────────────────────────────────────────────────────
    story.append(_kpi_table([
        ("TOTAL ÉMISSIONS",         f"{total_t:.1f}",        "tCO\u2082e/an"),
        (f"1er : {top3[0]['label']}", f"{top3[0]['emissions']/1000:.1f}", "tCO\u2082e"),
        (f"2e  : {top3[1]['label']}", f"{top3[1]['emissions']/1000:.1f}", "tCO\u2082e"),
        ("ÉQUIV. CITOYENS FR",      str(equiv),               "hab/an"),
    ]))
    story.append(Spacer(1, 14))

    # ── Section 1 : Résultats ────────────────────────────────────────────────
    story += _section_title("1. Résultats par poste", st)

    # Bar chart
    story.append(Spacer(1, 4))
    story.append(_bar_chart_drawing(results["posts"], total, width=460))
    story.append(Spacer(1, 10))

    # Tableau détaillé
    th = ["Poste", "Scope", "Consommation", "Facteur", "Émissions (kgCO\u2082e)", "Part"]
    rows = [th]
    for p in results["posts"]:
        rows.append([
            f"{p['icon']} {p['label']}",
            p["scope"],
            f"{p['input']:,.0f} {p['unit']}",
            f"{p['factor']}",
            f"{p['emissions']:,.1f}",
            f"{p['share']:.1f}%",
        ])
    rows.append(["TOTAL", "", "", "", f"{total:,.1f}", "100%"])

    col_ws = [90, 50, 80, 55, 80, 40]
    tbl = Table(rows, colWidths=[w*0.8 for w in [110,55,95,55,95,45]], hAlign="LEFT")
    ts = TableStyle([
        ("BACKGROUND",    (0,0),  (-1,0),  C_HEADER),
        ("TEXTCOLOR",     (0,0),  (-1,0),  C_DARK),
        ("FONTNAME",      (0,0),  (-1,0),  "Helvetica-Bold"),
        ("FONTSIZE",      (0,0),  (-1,-1), 8.5),
        ("FONTNAME",      (0,1),  (-1,-1), "Courier"),
        ("ROWBACKGROUNDS",(0,1),  (-1,-2), [C_WHITE, C_SURFACE]),
        ("BACKGROUND",    (0,-1), (-1,-1), C_HEADER),
        ("FONTNAME",      (0,-1), (-1,-1), "Helvetica-Bold"),
        ("GRID",          (0,0),  (-1,-1), 0.4, C_BORDER),
        ("TOPPADDING",    (0,0),  (-1,-1), 5),
        ("BOTTOMPADDING", (0,0),  (-1,-1), 5),
        ("LEFTPADDING",   (0,0),  (-1,-1), 7),
        ("ALIGN",         (2,0),  (-1,-1), "RIGHT"),
    ])
    # Colorer les 3 premières lignes (hors header)
    danger_colors = [C_DANGER, C_WARN, C_GREEN2]
    for i in range(min(3, len(results["posts"]))):
        ts.add("LINERIGHT", (0, i+1), (0, i+1), 3, danger_colors[i])
    tbl.setStyle(ts)
    story.append(tbl)

    # ── Section 2 : Plan d'action ────────────────────────────────────────────
    story += _section_title("2. Plan d'action priorisé (Top 5)", st)
    story.append(Paragraph(
        "Score = (gain CO\u2082 / total) \u00F7 effort — Un score élevé = meilleur rapport gain / effort",
        st["caption"],
    ))

    for i, a in enumerate(actions):
        gain_t = a["gain_kg"] / 1000
        effort_lbl = EFFORT_LABELS[a["effort"]]
        accent = [C_DARK, C_GREEN2, C_WARN, colors.HexColor("#a78bfa"), C_DANGER][i]

        block = Table(
            [[
                Paragraph(f"<b>0{i+1}</b>", ParagraphStyle("n", fontName="Helvetica-Bold", fontSize=18, textColor=accent, leading=20)),
                [
                    Paragraph(f"<b>{a['title']}</b>", ParagraphStyle("at", fontName="Helvetica-Bold", fontSize=10, textColor=C_BLACK, leading=13)),
                    Paragraph(a["desc"], ParagraphStyle("ad", fontName="Helvetica", fontSize=8.5, textColor=C_MUTED, leading=12, spaceAfter=4)),
                    Paragraph(
                        f"⚙️ <b>{a['levier']}</b> &nbsp;|&nbsp; "
                        f"↓ <b>{gain_t:.1f} tCO\u2082e/an</b> &nbsp;|&nbsp; "
                        f"Effort : {effort_lbl} ({a['effort']}/5) &nbsp;|&nbsp; "
                        f"Score : <b>{a['score']:.1f}</b>",
                        ParagraphStyle("am", fontName="Courier", fontSize=8, textColor=C_MUTED, leading=11),
                    ),
                ],
            ]],
            colWidths=[28, 420],
        )
        block.setStyle(TableStyle([
            ("VALIGN",       (0,0), (-1,-1), "TOP"),
            ("LEFTPADDING",  (0,0), (-1,-1), 8),
            ("RIGHTPADDING", (0,0), (-1,-1), 8),
            ("TOPPADDING",   (0,0), (-1,-1), 8),
            ("BOTTOMPADDING",(0,0), (-1,-1), 8),
            ("BOX",          (0,0), (-1,-1), 0.5, C_BORDER),
            ("BACKGROUND",   (0,0), (-1,-1), C_SURFACE),
            ("LINEBEFORE",   (0,0), (0,-1),  3, accent),
        ]))
        story.append(KeepTogether([block, Spacer(1, 6)]))

    # ── Section 3 : Résumé exécutif ──────────────────────────────────────────
    story += _section_title("3. Résumé exécutif", st)

    if not executive_summary or not str(executive_summary).strip():
        raise RuntimeError("executive_summary is required")

    summary_paragraphs: list[Paragraph] = []
    for line in str(executive_summary).strip().splitlines():
        l = line.rstrip()
        if not l:
            continue
        if l.startswith("- "):
            l = "• " + l[2:]
        for chunk in _chunk_text(l, max_len=230):
            summary_paragraphs.append(Paragraph(chunk, st["summary"]))

    story.append(_boxed_paragraphs(summary_paragraphs, accent_color=C_GREEN))

    # ── Section 4 : Recommandations ──────────────────────────────────────────
    story += _section_title("4. Recommandations", st)

    if not recommendations or not str(recommendations).strip():
        raise RuntimeError("recommendations is required")

    reco_paragraphs: list[Paragraph] = []
    for line in str(recommendations).strip().splitlines():
        l = line.rstrip()
        if not l:
            continue
        if l.startswith("- "):
            l = "• " + l[2:]
        for chunk in _chunk_text(l, max_len=230):
            reco_paragraphs.append(Paragraph(chunk, st["summary"]))

    story.append(_boxed_paragraphs(reco_paragraphs, accent_color=C_GREEN2))

    # ── Section 5 : Facteurs d'émission ──────────────────────────────────────
    story += _section_title("5. Hypothèses & facteurs d'émission", st)

    factors_data = [
        ["Source", "Facteur", "Unité", "Référence", "Scope"],
        ["⚡ Électricité (réseau FR)", "0,06", "kgCO2e/kWh", "RTE 2023", "Scope 2"],
        ["⛽ Gazole",                 "2,6",  "kgCO2e/L",   "ADEME Base Carbone", "Scope 1"],
        ["✈️ Avion (court/moyen)",   "0,25", "kgCO2e/km·pax", "ADEME Base Carbone", "Scope 3"],
        ["🚄 Train (TGV/TER)",       "0,01", "kgCO2e/km·pax", "ADEME Base Carbone", "Scope 3"],
        ["🚛 Fret routier",          "0,1",  "kgCO2e/t·km",  "ADEME Base Carbone", "Scope 3"],
    ]
    ft = Table(factors_data, colWidths=[130, 45, 85, 120, 65], hAlign="LEFT")
    ft.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0), C_HEADER),
        ("FONTNAME",      (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTNAME",      (0,1), (-1,-1), "Courier"),
        ("FONTSIZE",      (0,0), (-1,-1), 8.5),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_WHITE, C_SURFACE]),
        ("GRID",          (0,0), (-1,-1), 0.4, C_BORDER),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 7),
        ("ALIGN",         (1,0), (2,-1), "RIGHT"),
    ]))
    story.append(ft)

    # ── Note de bas de page ───────────────────────────────────────────────────
    story.append(Spacer(1, 16))
    story.append(HRFlowable(width="100%", thickness=0.5, color=C_BORDER))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "⚠️ Périmètre : Scope 1 (combustion directe), Scope 2 (électricité achetée), "
        "Scope 3 partiel (déplacements pro, fret aval). Ce rapport est un outil d'aide à la décision. "
        "Pour un bilan GES réglementaire conforme ISO 14064 / GHG Protocol, consulter un bureau d'étude accrédité.",
        st["caption"],
    ))
    story.append(Paragraph(
        "Généré par ClimatAct v1.0 — Stack Python · Streamlit · SQLite · Plotly · ReportLab",
        st["caption"],
    ))

    doc.build(story)
    return buf.getvalue()


# ─── HTML (conservé pour compatibilité) ──────────────────────────────────────
def _svg_bar_chart(posts: list, total: float) -> str:
    """Génère un bar chart horizontal en SVG pur — imprimable sans JS."""
    W, BAR_H, GAP, LABEL_W, VAL_W = 700, 22, 8, 140, 90
    bar_area = W - LABEL_W - VAL_W - 20
    max_em   = max((p["emissions"] for p in posts), default=1)
    height   = len(posts) * (BAR_H + GAP) + 20
    POST_SVG_COLORS = {
        "electricity": "#4ade80", "fuel": "#f59e0b",
        "flight": "#ef4444", "train": "#22d3ee", "freight": "#a78bfa",
    }
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
             f'font-family="monospace" font-size="11">']
    for i, p in enumerate(posts):
        y      = i * (BAR_H + GAP)
        ratio  = p["emissions"] / max_em if max_em else 0
        bw     = max(2, ratio * bar_area)
        col    = POST_SVG_COLORS.get(p["key"], "#4ade80")
        label  = f"{p['icon']} {p['label']}"
        val_s  = f"{p['emissions']/1000:.1f} t  ({p['share']:.0f}%)"
        # label
        lines.append(f'  <text x="0" y="{y+BAR_H-5}" fill="#333" font-size="11">{label}</text>')
        # bg bar
        lines.append(f'  <rect x="{LABEL_W}" y="{y}" width="{bar_area}" height="{BAR_H}" fill="#e8f5e8" rx="3"/>')
        # value bar
        lines.append(f'  <rect x="{LABEL_W}" y="{y}" width="{bw:.1f}" height="{BAR_H}" fill="{col}" rx="3"/>')
        # value text
        lines.append(f'  <text x="{LABEL_W+bar_area+8}" y="{y+BAR_H-5}" fill="#666" font-size="10">{val_s}</text>')
    lines.append("</svg>")
    return "\n".join(lines)


def _svg_pie_chart(posts: list, total: float) -> str:
    """Génère un donut chart en SVG pur."""
    import math
    POST_SVG_COLORS = {
        "electricity": "#4ade80", "fuel": "#f59e0b",
        "flight": "#ef4444", "train": "#22d3ee", "freight": "#a78bfa",
    }
    cx, cy, R, r = 130, 130, 110, 60
    W, H = 380, 280

    def arc_path(start_angle, end_angle, cx, cy, R, r):
        s1x = cx + R * math.cos(math.radians(start_angle))
        s1y = cy + R * math.sin(math.radians(start_angle))
        e1x = cx + R * math.cos(math.radians(end_angle))
        e1y = cy + R * math.sin(math.radians(end_angle))
        s2x = cx + r * math.cos(math.radians(end_angle))
        s2y = cy + r * math.sin(math.radians(end_angle))
        e2x = cx + r * math.cos(math.radians(start_angle))
        e2y = cy + r * math.sin(math.radians(start_angle))
        large = 1 if (end_angle - start_angle) > 180 else 0
        return (f"M {s1x:.1f} {s1y:.1f} "
                f"A {R} {R} 0 {large} 1 {e1x:.1f} {e1y:.1f} "
                f"L {s2x:.1f} {s2y:.1f} "
                f"A {r} {r} 0 {large} 0 {e2x:.1f} {e2y:.1f} Z")

    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="monospace" font-size="11">']
    angle = -90.0
    legend_y = 20
    for p in posts:
        if not p["emissions"]:
            continue
        sweep = p["share"] / 100 * 360
        col   = POST_SVG_COLORS.get(p["key"], "#4ade80")
        path  = arc_path(angle, angle + sweep, cx, cy, R, r)
        lines.append(f'  <path d="{path}" fill="{col}" stroke="white" stroke-width="2"/>')
        # Legend
        lx = 275
        lines.append(f'  <rect x="{lx}" y="{legend_y}" width="12" height="12" fill="{col}" rx="2"/>')
        lines.append(f'  <text x="{lx+16}" y="{legend_y+10}" fill="#333" font-size="10">'
                     f'{p["icon"]} {p["label"]} {p["share"]:.0f}%</text>')
        legend_y += 22
        angle += sweep
    # Centre total
    lines.append(f'  <text x="{cx}" y="{cy-8}" text-anchor="middle" fill="#1a4a1a" '
                 f'font-size="13" font-weight="bold">{total/1000:.1f}</text>')
    lines.append(f'  <text x="{cx}" y="{cy+10}" text-anchor="middle" fill="#666" font-size="9">tCO₂e/an</text>')
    lines.append("</svg>")
    return "\n".join(lines)


def generate_html_report(results: dict, inputs: dict, actions: list, top3: list, executive_summary: str, recommendations: str) -> str:
    """Génère un rapport HTML complet, téléchargeable et optimisé impression (Ctrl+P → PDF)."""

    total     = results["total"]
    total_t   = total / 1000
    company   = inputs.get("company", "Entreprise") or "Entreprise"
    year      = inputs.get("year", datetime.datetime.now().year)
    now       = datetime.datetime.now().strftime("%d/%m/%Y à %H:%M")
    equiv     = int(total / 5500)

    effort_labels  = ["", "Faible", "Modéré", "Significatif", "Élevé", "Très élevé"]
    accent_colors  = ["#ef4444", "#f59e0b", "#4ade80", "#a78bfa", "#22d3ee"]
    border_left    = ["3px solid #ef4444", "3px solid #f59e0b", "3px solid #4ade80",
                      "3px solid #a78bfa", "3px solid #22d3ee"]

    # ── SVG charts ──
    svg_bar  = _svg_bar_chart(results["posts"], total)
    svg_pie  = _svg_pie_chart(results["posts"], total)

    # ── Tableau résultats ──
    top_keys = {p["key"] for p in results["posts"][:3]}
    rows_html = ""
    for p in results["posts"]:
        hl = 'class="top-row"' if p["key"] in top_keys else ""
        rows_html += f"""
        <tr {hl}>
          <td>{p['icon']} {p['label']}</td>
          <td class="mono center">{p['scope']}</td>
          <td class="mono right">{p['input']:,.0f} {p['unit']}</td>
          <td class="mono right">{p['factor']}</td>
          <td class="mono right"><strong>{p['emissions']:,.1f}</strong></td>
          <td class="mono right">{p['share']:.1f}%</td>
        </tr>"""

    # ── Tableau actions ──
    actions_html = ""
    for i, a in enumerate(actions):
        actions_html += f"""
        <tr>
          <td style="font-weight:800;color:{accent_colors[i]};font-size:16px">0{i+1}</td>
          <td><strong>{a['title']}</strong><br>
              <span class="mono" style="font-size:10px;color:#666">{a['desc'][:90]}…</span></td>
          <td class="mono center">{a['levier']}</td>
          <td class="mono right">{a['gain_kg']/1000:.2f}</td>
          <td class="mono center">{a['effort']}/5 — {effort_labels[a['effort']]}</td>
          <td class="mono right" style="color:#1a4a1a;font-weight:800">{a['score']:.1f}</td>
        </tr>"""

    if not executive_summary or not str(executive_summary).strip():
        raise RuntimeError("executive_summary is required")

    raw_lines = [l.rstrip() for l in str(executive_summary).strip().splitlines()]
    bullets = [html_escape(l[2:].strip()) for l in raw_lines if l.startswith("- ")]
    non_bullets = [html_escape(l) for l in raw_lines if not l.startswith("- ")]

    paragraphs = "".join(
        f"<p class=\"mono\" style=\"font-size:12px;color:#333\">{l}</p>" for l in non_bullets if l
    )
    bullets_html = "".join(f"<li>{b}</li>" for b in bullets)
    bullets_block = f"<ul>{bullets_html}</ul>" if bullets_html else ""

    summary_section_html = f"""
    <!-- Section 3 : Résumé exécutif -->
    <h2>3. Résumé exécutif</h2>
    <div class=\"summary-box\">
      {paragraphs}
      {bullets_block}
    </div>
"""

    if not recommendations or not str(recommendations).strip():
        raise RuntimeError("recommendations is required")

    raw_reco_lines = [l.rstrip() for l in str(recommendations).strip().splitlines()]
    reco_bullets = [html_escape(l[2:].strip()) for l in raw_reco_lines if l.startswith("- ")]
    reco_non_bullets = [html_escape(l) for l in raw_reco_lines if not l.startswith("- ")]

    reco_paragraphs = "".join(
        f"<p class=\"mono\" style=\"font-size:12px;color:#333\">{l}</p>" for l in reco_non_bullets if l
    )
    reco_bullets_html = "".join(f"<li>{b}</li>" for b in reco_bullets)
    reco_bullets_block = f"<ul>{reco_bullets_html}</ul>" if reco_bullets_html else ""

    recommendations_section_html = f"""
    <!-- Section 4 : Recommandations -->
    <h2>4. Recommandations</h2>
    <div class=\"summary-box\">
      {reco_paragraphs}
      {reco_bullets_block}
    </div>
"""

    # ── Action cards ──
    action_cards = ""
    for i, a in enumerate(actions):
        gain_t = a['gain_kg'] / 1000
        tags   = "".join(f'<span class="tag">{t}</span>' for t in a.get("tags", []))
        action_cards += f"""
        <div class="action-card" style="border-left:{border_left[i]}">
          <div class="action-header">
            <span class="action-num" style="color:{accent_colors[i]}">0{i+1}</span>
            <span class="action-title">{a['title']}</span>
            <span class="action-score" style="color:{accent_colors[i]}">{a['score']:.1f}</span>
          </div>
          <p class="action-desc">{a['desc']}</p>
          <div class="action-meta">
            <span class="tag tag-green">⚙️ {a['levier']}</span>
            <span class="tag tag-green">↓ {gain_t:.1f} tCO₂e/an</span>
            <span class="tag tag-yellow">Effort : {effort_labels[a['effort']]} ({a['effort']}/5)</span>
            {tags}
          </div>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Rapport Carbone — {company} {year}</title>
  <style>
    /* ── Fonts ── */
    @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap');

    /* ── Base ── */
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Syne', Georgia, serif;
      font-size: 13px;
      color: #111;
      line-height: 1.7;
      background: #fff;
    }}
    .page {{ max-width: 900px; margin: 0 auto; padding: 32px 36px; }}
    .mono  {{ font-family: 'Space Mono', monospace; }}
    .right {{ text-align: right; }}
    .center{{ text-align: center; }}

    /* ── Print button (masqué à l'impression) ── */
    .print-bar {{
      position: sticky; top: 0; z-index: 100;
      background: #0a0f0a; color: #4ade80;
      padding: 10px 36px;
      display: flex; align-items: center; justify-content: space-between;
      font-family: 'Space Mono', monospace; font-size: 11px;
    }}
    .print-bar strong {{ font-size: 13px; }}
    .btn-print {{
      background: #4ade80; color: #000; border: none;
      padding: 8px 20px; border-radius: 6px;
      font-family: 'Space Mono', monospace; font-size: 11px;
      font-weight: 700; cursor: pointer; letter-spacing: 1px;
    }}
    .btn-print:hover {{ background: #22c55e; }}

    /* ── Header ── */
    .report-header {{
      border-bottom: 3px solid #4ade80;
      padding-bottom: 16px; margin-bottom: 24px;
    }}
    h1 {{
      font-size: 28px; font-weight: 800;
      color: #1a4a1a; line-height: 1.1; margin-bottom: 6px;
    }}
    .meta {{
      font-family: 'Space Mono', monospace; font-size: 10px;
      color: #666; letter-spacing: 0.5px;
    }}
    .badge {{
      display: inline-block; background: #e8f5e8; color: #1a4a1a;
      border-radius: 4px; padding: 2px 8px;
      font-family: monospace; font-size: 10px;
    }}

    /* ── KPIs ── */
    .kpi-row {{
      display: grid; grid-template-columns: repeat(4, 1fr);
      gap: 12px; margin: 20px 0 28px;
    }}
    .kpi {{
      background: #f8fdf8; border: 1px solid #d0e8d0;
      border-top: 3px solid #4ade80;
      border-radius: 8px; padding: 14px 16px;
    }}
    .kpi.kpi-1 {{ border-top-color: #ef4444; }}
    .kpi.kpi-2 {{ border-top-color: #f59e0b; }}
    .kpi-l {{ font-family: monospace; font-size: 9px; color: #888;
              letter-spacing: 1.5px; text-transform: uppercase; margin-bottom: 4px; }}
    .kpi-v {{ font-size: 20px; font-weight: 800; color: #1a4a1a; line-height: 1.1; }}
    .kpi-u {{ font-family: monospace; font-size: 9px; color: #aaa; }}

    /* ── Sections ── */
    h2 {{
      font-size: 15px; font-weight: 800; color: #1a4a1a;
      border-bottom: 2px solid #e8f5e8;
      padding-bottom: 6px; margin: 32px 0 14px;
      display: flex; align-items: center; gap: 8px;
    }}
    h2::before {{
      content: ''; display: block;
      width: 4px; height: 16px;
      background: #4ade80; border-radius: 2px;
      flex-shrink: 0;
    }}

    /* ── Charts ── */
    .charts-row {{
      display: grid; grid-template-columns: 1fr auto;
      gap: 20px; align-items: start; margin-bottom: 16px;
    }}
    .chart-box {{
      background: #f8fdf8; border: 1px solid #d0e8d0;
      border-radius: 8px; padding: 16px;
    }}
    .chart-title {{
      font-family: monospace; font-size: 10px; color: #666;
      letter-spacing: 1px; text-transform: uppercase; margin-bottom: 10px;
    }}

    /* ── Tables ── */
    table  {{ width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 12px; }}
    thead th {{
      background: #e8f5e8; padding: 8px 10px;
      font-family: 'Space Mono', monospace; font-size: 10px;
      letter-spacing: 0.5px; text-align: left; color: #1a4a1a;
    }}
    tbody td {{ padding: 7px 10px; border-bottom: 1px solid #f0f8f0; }}
    tbody tr:hover td {{ background: #fafff8; }}
    tr.top-row td {{ background: #fffef0; }}
    tr.total-row td {{ background: #e8f5e8 !important; font-weight: 800; font-family: monospace; }}

    /* ── Action cards ── */
    .action-card {{
      background: #f8fdf8; border: 1px solid #d0e8d0;
      border-left-width: 4px;
      border-radius: 0 8px 8px 0; padding: 14px 18px;
      margin-bottom: 10px; page-break-inside: avoid;
    }}
    .action-header {{
      display: flex; align-items: baseline; gap: 10px; margin-bottom: 6px;
    }}
    .action-num  {{ font-size: 22px; font-weight: 800; line-height: 1; }}
    .action-title{{ font-size: 14px; font-weight: 700; flex: 1; }}
    .action-score{{
      font-family: monospace; font-size: 18px; font-weight: 800;
      background: rgba(0,0,0,0.04); border-radius: 50%;
      width: 42px; height: 42px; display: flex; align-items: center;
      justify-content: center;
    }}
    .action-desc {{ font-size: 12px; color: #444; line-height: 1.6; margin-bottom: 8px; }}
    .action-meta {{ display: flex; flex-wrap: wrap; gap: 5px; }}

    /* ── Tags ── */
    .tag {{
      font-family: monospace; font-size: 9.5px;
      padding: 2px 8px; border-radius: 4px;
      border: 1px solid #d0e8d0; color: #4a5e4a;
      background: rgba(74,222,128,0.05);
    }}
    .tag-green  {{ background: rgba(74,222,128,0.1); color: #1a4a1a; border-color: #a0d8a0; }}
    .tag-yellow {{ background: rgba(245,158,11,0.08); color: #7a4e00; border-color: #f5c060; }}

    /* ── Summary box ── */
    .summary-box {{
      background: #f8fdf8; border-left: 4px solid #4ade80;
      border-radius: 0 8px 8px 0; padding: 20px 24px;
      margin: 12px 0;
    }}
    .summary-box h3 {{ font-size: 12px; color: #1a4a1a; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 1px; }}
    .summary-box p  {{ font-size: 12px; color: #333; margin-bottom: 10px; line-height: 1.7; }}
    .summary-box ul {{ padding-left: 20px; }}
    .summary-box li {{ font-size: 12px; color: #333; margin-bottom: 4px; }}

    /* ── Note ── */
    .note {{
      font-family: monospace; font-size: 10px; color: #999;
      border-top: 1px solid #eee; margin-top: 32px; padding-top: 14px;
      line-height: 1.6;
    }}

    /* ══════════════════════════════════════════
       IMPRESSION — @media print
       Optimisé pour Chrome/Firefox Ctrl+P → PDF
    ══════════════════════════════════════════ */
    @media print {{
      @page {{
        size: A4;
        margin: 15mm 18mm 15mm 18mm;
      }}

      /* Masquer les éléments non imprimables */
      .print-bar    {{ display: none !important; }}
      .btn-print    {{ display: none !important; }}

      /* Corps */
      body {{ font-size: 11px; background: white !important; }}
      .page {{ padding: 0; max-width: 100%; }}

      /* Couleurs de fond préservées */
      * {{ -webkit-print-color-adjust: exact !important;
            print-color-adjust: exact !important; }}

      /* Sauts de page */
      h2            {{ break-before: auto; page-break-before: auto; }}
      .action-card  {{ page-break-inside: avoid; break-inside: avoid; }}
      .kpi-row      {{ page-break-inside: avoid; break-inside: avoid; }}
      table         {{ page-break-inside: auto; }}
      tr            {{ page-break-inside: avoid; break-inside: avoid; }}

      /* Éviter le saut en plein milieu d'une section */
      section, .chart-box {{ break-inside: avoid; }}

      /* Forcer les charts SVG à tenir sur la page */
      svg {{ max-width: 100%; height: auto; }}
      .charts-row {{ grid-template-columns: 1fr; }}

      /* KPIs sur 4 colonnes */
      .kpi-row {{ grid-template-columns: repeat(4, 1fr); gap: 8px; }}
      .kpi-v   {{ font-size: 16px; }}

      /* Tables plus compactes */
      thead th, tbody td {{ padding: 5px 8px; font-size: 10px; }}

      /* Action cards compactes */
      .action-card  {{ padding: 10px 14px; margin-bottom: 7px; }}
      .action-num   {{ font-size: 18px; }}
      .action-title {{ font-size: 12px; }}
      .action-desc  {{ font-size: 11px; }}

      /* Liens non soulignés */
      a {{ text-decoration: none; color: inherit; }}
    }}
  </style>
</head>
<body>

  <!-- Barre d'impression (masquée à l'impression) -->
  <div class="print-bar">
    <div>
      <strong>🌿 ClimatAct</strong>
      &nbsp;·&nbsp; {company} &nbsp;·&nbsp; {year}
    </div>
    <button class="btn-print" onclick="window.print()">🖨 IMPRIMER / EXPORTER PDF</button>
  </div>

  <div class="page">

    <!-- En-tête -->
    <div class="report-header">
      <h1>🌿 Rapport Diagnostic Carbone</h1>
      <div class="meta">
        Entreprise : <strong>{company}</strong> &nbsp;·&nbsp;
        Année de référence : <strong>{year}</strong> &nbsp;·&nbsp;
        Généré le : {now} &nbsp;·&nbsp;
        <span class="badge">ClimatAct v1.0</span>
      </div>
    </div>

    <!-- KPIs -->
    <div class="kpi-row">
      <div class="kpi">
        <div class="kpi-l">Total émissions</div>
        <div class="kpi-v">{total_t:.1f}</div>
        <div class="kpi-u">tCO₂e/an</div>
      </div>
      <div class="kpi kpi-1">
        <div class="kpi-l">#1 — {top3[0]['label']}</div>
        <div class="kpi-v">{top3[0]['emissions']/1000:.1f}</div>
        <div class="kpi-u">tCO₂e — {top3[0]['share']:.0f}% du total</div>
      </div>
      <div class="kpi kpi-2">
        <div class="kpi-l">#2 — {top3[1]['label']}</div>
        <div class="kpi-v">{top3[1]['emissions']/1000:.1f}</div>
        <div class="kpi-u">tCO₂e — {top3[1]['share']:.0f}% du total</div>
      </div>
      <div class="kpi">
        <div class="kpi-l">Équivalent citoyens FR</div>
        <div class="kpi-v">{equiv}</div>
        <div class="kpi-u">hab/an (réf. 5,5 t/hab)</div>
      </div>
    </div>

    <!-- Section 1 : Graphiques + tableau -->
    <h2>1. Résultats par poste</h2>

    <div class="charts-row">
      <div class="chart-box">
        <div class="chart-title">Émissions par poste (tCO₂e/an)</div>
        {svg_bar}
      </div>
      <div class="chart-box">
        <div class="chart-title">Part relative</div>
        {svg_pie}
      </div>
    </div>

    <table>
      <thead>
        <tr>
          <th>Poste</th><th>Scope</th><th class="right">Consommation</th>
          <th class="right">Facteur kgCO₂e</th><th class="right">Émissions (kgCO₂e)</th>
          <th class="right">Part</th>
        </tr>
      </thead>
      <tbody>
        {rows_html}
        <tr class="total-row">
          <td colspan="4"><strong>TOTAL</strong></td>
          <td class="right mono"><strong>{total:,.1f}</strong></td>
          <td class="right mono">100%</td>
        </tr>
      </tbody>
    </table>

    <!-- Section 2 : Plan d'action -->
    <h2>2. Plan d'action priorisé (Top 5)</h2>
    <p class="mono" style="font-size:10px;color:#888;margin-bottom:12px">
      Score = (gain CO₂ / total) ÷ effort &nbsp;·&nbsp; Plus le score est élevé, plus l'action est prioritaire
    </p>

    {action_cards}

    {summary_section_html}
    {recommendations_section_html}

    <!-- Section 5 : Facteurs -->
    <h2>5. Hypothèses & Facteurs d'émission</h2>
    <table>
      <thead>
        <tr><th>Source</th><th>Facteur</th><th>Unité</th><th>Référence</th><th>Scope</th></tr>
      </thead>
      <tbody>
        <tr><td>⚡ Électricité (réseau FR)</td><td class="mono right">0,06</td><td class="mono">kgCO₂e/kWh</td><td>RTE 2023</td><td class="mono center">Scope 2</td></tr>
        <tr><td>⛽ Gazole</td><td class="mono right">2,6</td><td class="mono">kgCO₂e/L</td><td>ADEME Base Carbone</td><td class="mono center">Scope 1</td></tr>
        <tr><td>✈️ Avion (court/moyen courrier)</td><td class="mono right">0,25</td><td class="mono">kgCO₂e/km·pax</td><td>ADEME Base Carbone</td><td class="mono center">Scope 3</td></tr>
        <tr><td>🚄 Train (TGV/TER)</td><td class="mono right">0,01</td><td class="mono">kgCO₂e/km·pax</td><td>ADEME Base Carbone</td><td class="mono center">Scope 3</td></tr>
        <tr><td>🚛 Fret routier</td><td class="mono right">0,1</td><td class="mono">kgCO₂e/t·km</td><td>ADEME Base Carbone</td><td class="mono center">Scope 3</td></tr>
      </tbody>
    </table>

    <div class="note">
      ⚠️ <strong>Périmètre :</strong> Scope 1 (combustion directe), Scope 2 (électricité achetée),
      Scope 3 partiel (déplacements professionnels, fret aval).<br>
      Ce rapport est un outil d'aide à la décision (MVP 48h). Pour un bilan GES réglementaire conforme
      à la norme ISO 14064 ou au GHG Protocol, consulter un bureau d'étude accrédité.<br>
      Généré par ClimatAct v1.0 — Stack Python · Streamlit · SQLite · Plotly · ReportLab
    </div>

  </div><!-- /page -->

</body>
</html>"""

    return html
