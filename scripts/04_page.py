"""
04_page.py  —  Website aus Eichler-Test-Ergebnissen generieren

Liest alle Daten aus CSVs und MD-Dateien.
Erzeugt docs/ mit index.html und je einer HTML-Datei pro Grafik.
Plotly interaktiv: Zoom, Hover, Linien ein-/ausblendbar.
"""

import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ── Pfade ──────────────────────────────────────────────────────────────────────
ROOT      = Path(__file__).parent.parent
PROCESSED = ROOT / "data" / "processed"
RAW       = ROOT / "data" / "raw"
REPORTS   = ROOT / "reports"
DOCS      = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

# ── Farbschema ─────────────────────────────────────────────────────────────────
C_MIT   = "#911314"
C_OHNE  = "#42645F"
C_EICH  = "#4DB397"
C_HL    = "#ED2626"
C_GRAY  = "#888888"
C_BLACK = "#222222"

PLOTLY_JS_LOCAL = "./plotly.min.js"
CHART_HEIGHT = 520
CHART_HEIGHT_DUAL = 700

# ── Daten laden ────────────────────────────────────────────────────────────────

def load_discounts():
    df = pd.read_csv(PROCESSED / "discounts.csv", index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df


def load_cny():
    df = pd.read_csv(RAW / "fred_cny_usd.csv")
    df.columns = ["date", "rate"]
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date")
    df.index = df.index.tz_localize(None)
    df = df["rate"].replace(".", np.nan).dropna().astype(float)
    all_days = pd.date_range(df.index.min(), df.index.max(), freq="D")
    return df.reindex(all_days).ffill(limit=5)


def load_forecasts():
    df = pd.read_csv(PROCESSED / "forecasts_p1p2.csv", parse_dates=["forecast_date", "target_date"])
    return df


def discount_avg(disc_df, min_pairs=10):
    """Average discount per week, only where >= min_pairs have valid data."""
    counts = disc_df.notna().sum(axis=1)
    avg = disc_df.where(disc_df.notna()).mean(axis=1)
    avg[counts < min_pairs] = np.nan
    return avg


# ── Markdown-Parser ────────────────────────────────────────────────────────────

def parse_md_table(filepath, section_header):
    """Extract a markdown table after a given ## header. Returns list of dicts."""
    text = Path(filepath).read_text(encoding="utf-8")
    pat = re.compile(
        rf"##\s+{re.escape(section_header)}\s*\n(.*?)(?=\n##|\Z)", re.DOTALL
    )
    m = pat.search(text)
    if not m:
        return []
    block = m.group(1)
    lines = [l.strip() for l in block.strip().split("\n")
             if l.strip().startswith("|")]
    if len(lines) < 3:
        return []
    headers = [h.strip() for h in lines[0].split("|") if h.strip()]
    rows = []
    for line in lines[2:]:
        cells = [c.strip() for c in line.split("|") if c.strip() != ""]
        if len(cells) == len(headers):
            rows.append(dict(zip(headers, cells)))
    return rows


def parse_ergebnis_period(filepath, section_header):
    rows = parse_md_table(filepath, section_header)
    result = {}
    for r in rows:
        h = r.get("Horizont", "")
        result[h] = r
    return result


def parse_kontrolle_table(filepath):
    rows = parse_md_table(filepath, "Vergleich mit Eichlers Table 1")
    result = {}
    for r in rows:
        h = r.get("Horizont", "")
        result[h] = r
    return result


def parse_pair_table(filepath):
    rows = parse_md_table(filepath, "Trefferquote je Aktie (1-Jahres-Horizont, Fassung B)")
    return rows


def safe_float(s, default=np.nan):
    try:
        return float(str(s).replace("—", "").strip())
    except Exception:
        return default


# ── HTML-Hilfsfunktionen ───────────────────────────────────────────────────────

PLOTLY_SCRIPT = f'<script src="{PLOTLY_JS_LOCAL}"></script>'

STANDALONE_TEMPLATE = """\
<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
{plotly_script}
<style>
body {{ margin: 0; background: #fff; font-family: Arial, sans-serif; }}
.chart-wrap {{ width: 100%; padding: 12px 8px; box-sizing: border-box; }}
h2 {{ font-size: 1.1rem; color: #222; margin: 0 0 4px 0; }}
.subtitle {{ font-size: 0.85rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>{heading}</h2>
<p class="subtitle">{subtitle}</p>
<div id="chart"></div>
</div>
<script>
{js}
</script>
</body>
</html>
"""

INDEX_CARD = """\
<div class="card">
<h2>{heading}</h2>
<p class="subtitle">{subtitle}</p>
<div class="iframe-wrap">
<iframe src="{src}" title="{heading}" loading="lazy"></iframe>
</div>
<a href="{src}" target="_blank" class="open-link">Groß öffnen ↗</a>
</div>
"""

def fig_to_js(fig):
    """Return Plotly JS string to render fig into div#chart."""
    full_html = fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="chart",
        config={"responsive": True},
    )
    return full_html


def write_chart(filename, title, heading, subtitle, fig):
    js_block = fig_to_js(fig)
    # Strip outer <div> wrapper — we already provide the div
    # Actually to_html with div_id wraps in a div, we keep it as-is
    html = STANDALONE_TEMPLATE.format(
        title=title,
        plotly_script=PLOTLY_SCRIPT,
        heading=heading,
        subtitle=subtitle,
        js=js_block,
    )
    (DOCS / filename).write_text(html, encoding="utf-8")
    print(f"  {filename} geschrieben")


# ── Daten laden ────────────────────────────────────────────────────────────────

print("Lade Daten...")
disc_df   = load_discounts()
cny       = load_cny()
fc_df     = load_forecasts()
last_date = disc_df.index.max()

ergebnis_path  = REPORTS / "ERGEBNIS_BIS_HEUTE.md"
kontrolle_path = REPORTS / "KONTROLLE_EICHLER.md"

p1_data     = parse_ergebnis_period(ergebnis_path, "Periode I: März 2009 bis November 2014")
p2_data     = parse_ergebnis_period(ergebnis_path, "Periode II: November 2014 bis Dezember 2026")
pair_rows   = parse_pair_table(ergebnis_path)
ctrl_data   = parse_kontrolle_table(kontrolle_path)

HORIZON_LABELS = ["1 Monat", "2 Monate", "6 Monate", "1 Jahr", "2 Jahre", "5 Jahre"]

avg = discount_avg(disc_df)

# Drei Fazit-Sätze aus ERGEBNIS Kurzfazit
ergebnis_text = Path(ergebnis_path).read_text(encoding="utf-8")
fazit_m = re.search(r"## Kurzfazit\s*\n\n(.*?)\n\n", ergebnis_text, re.DOTALL)
fazit_text = fazit_m.group(1).replace("\n", " ") if fazit_m else ""

print("OK\n")

# ── Grafik 1 — Abschlag und Yuan seit 2000 ─────────────────────────────────────

print("Grafik 1...")

cny_weekly = cny.resample("W-WED").last().dropna()
# Align to disc_df date range
start_dt = disc_df.index.min()
end_dt   = disc_df.index.max()

avg_plot = avg.loc[start_dt:end_dt]
cny_plot = cny_weekly.loc[start_dt:end_dt]

fig1 = make_subplots(
    rows=2, cols=1,
    shared_xaxes=True,
    vertical_spacing=0.08,
    subplot_titles=["", ""],
    row_heights=[0.5, 0.5],
)

fig1.add_trace(
    go.Scatter(
        x=avg_plot.index, y=avg_plot.values * 100,
        mode="lines", name="Durchschnitt",
        line=dict(color=C_MIT, width=1.5),
        connectgaps=False,
        hovertemplate="%{x|%Y-%m-%d}: %{y:.1f}%<extra></extra>",
    ),
    row=1, col=1,
)

fig1.add_trace(
    go.Scatter(
        x=cny_plot.index, y=cny_plot.values,
        mode="lines", name="USD/CNY",
        line=dict(color=C_OHNE, width=1.5),
        hovertemplate="%{x|%Y-%m-%d}: %{y:.4f}<extra></extra>",
    ),
    row=2, col=1,
)

# Senkrechte Linien als shapes
events = [
    ("2005-07-21", "Ende Dollarbindung"),
    ("2014-11-17", "Stock Connect"),
    ("2015-08-11", "Abwertung"),
]
shapes = []
annotations = []
for datestr, label in events:
    dt = pd.Timestamp(datestr)
    for row_idx in [1, 2]:
        shapes.append(dict(
            type="line", x0=dt, x1=dt,
            y0=0, y1=1, yref=f"y{'' if row_idx == 1 else row_idx} domain",
            xref="x",
            line=dict(color=C_GRAY, width=1, dash="dot"),
        ))
    annotations.append(dict(
        x=dt, y=1.02, yref="y domain", xref="x",
        text=label, showarrow=False,
        font=dict(size=9, color=C_GRAY),
        textangle=-45, xanchor="left",
    ))

# Schattierter Bereich für erneute Bindung 2008-07 bis 2010-06
for row_idx in [1, 2]:
    shapes.append(dict(
        type="rect",
        x0="2008-07-01", x1="2010-06-01",
        y0=0, y1=1,
        yref=f"y{'' if row_idx == 1 else row_idx} domain",
        xref="x",
        fillcolor="rgba(200,200,200,0.3)",
        line=dict(width=0),
        layer="below",
    ))

fig1.update_layout(
    shapes=shapes,
    annotations=annotations,
    height=CHART_HEIGHT_DUAL,
    margin=dict(t=30, b=40, l=50, r=20),
    legend=dict(orientation="h", y=-0.08),
    hovermode="x unified",
    paper_bgcolor="#fff",
    plot_bgcolor="#fff",
)
fig1.update_yaxes(title_text="Abschlag (%)", row=1, col=1, tickformat=".0f")
# Invert CNY axis: higher number = weaker yuan, so we invert
fig1.update_yaxes(
    title_text="Yuan schwächer →",
    autorange="reversed",
    row=2, col=1,
)
# Add "Yuan stärker" on the right side by annotation
fig1.add_annotation(
    text="← Yuan stärker",
    xref="paper", yref="y2",
    x=1.01, y=cny_plot.min(),
    showarrow=False, font=dict(size=9, color=C_GRAY),
    xanchor="left",
)

write_chart(
    "chart_1_abschlag_yuan.html",
    "Abschlag und Yuan seit 2000",
    "Abschlag und Yuan seit 2000",
    "Der Abschlag zeigt, wie viel billiger H-Aktien in Hongkong im Vergleich zu den gleichen Aktien auf dem Festland sind. "
    "Der Yuan-Kurs ist umgekehrt dargestellt: oben bedeutet stärker.",
    fig1,
)

avg_july2005 = avg_plot.loc["2005-07-15":"2005-07-30"]
avg_july2005_val = avg_july2005.mean() * 100
print(f"  Durchschnitt Grafik 1 Juli 2005: {avg_july2005_val:.2f}%")

# ── Grafik 2 — Abschlag je Aktie ───────────────────────────────────────────────

print("Grafik 2...")
fig2 = go.Figure()

colors_cycle = [
    "#e6194B", "#3cb44b", "#ffe119", "#4363d8", "#f58231",
    "#911eb4", "#42d4f4", "#f032e6", "#bfef45", "#fabed4",
    "#469990", "#dcbeff", "#9A6324", "#fffac8", "#800000",
    "#aaffc3", "#808000",
]

for i, col in enumerate(disc_df.columns):
    s = disc_df[col].dropna()
    fig2.add_trace(go.Scatter(
        x=s.index, y=s.values * 100,
        mode="lines", name=col,
        line=dict(width=1, color=colors_cycle[i % len(colors_cycle)]),
        hovertemplate=f"{col}: %{{y:.1f}}%<extra></extra>",
        visible=True,
    ))

# Fetter Durchschnitt
avg_all = avg.loc[disc_df.index.min():disc_df.index.max()]
fig2.add_trace(go.Scatter(
    x=avg_all.index, y=avg_all.values * 100,
    mode="lines", name="Durchschnitt",
    line=dict(color=C_BLACK, width=2.5),
    connectgaps=False,
    hovertemplate="Durchschnitt: %{y:.1f}%<extra></extra>",
))

fig2.update_layout(
    height=CHART_HEIGHT,
    margin=dict(t=20, b=40, l=50, r=20),
    legend=dict(orientation="v", x=1.01, y=1),
    hovermode="x unified",
    paper_bgcolor="#fff", plot_bgcolor="#fff",
)
fig2.update_yaxes(title_text="Abschlag (%)", tickformat=".0f")

write_chart(
    "chart_2_abschlag_je_aktie.html",
    "Abschlag je Aktie",
    "Abschlag je Aktie",
    "Jede Linie zeigt, wie stark der Abschlag einer einzelnen Aktie über die Zeit schwankte. "
    "Klick auf eine Aktie im Legende blendet sie aus oder ein.",
    fig2,
)

# ── Grafik 3 — Nachbau gegen Eichler ──────────────────────────────────────────

print("Grafik 3...")

eichler_vals  = [safe_float(ctrl_data.get(h, {}).get("Eichler", np.nan)) for h in HORIZON_LABELS]
nachbau_vals  = [safe_float(ctrl_data.get(h, {}).get("Unser Mittel", np.nan)) for h in HORIZON_LABELS]
konst_vals    = [safe_float(ctrl_data.get(h, {}).get("Nur Konstante", np.nan)) for h in HORIZON_LABELS]

fig3 = go.Figure()
fig3.add_trace(go.Bar(name="Eichler", x=HORIZON_LABELS, y=eichler_vals,
                       marker_color=C_EICH))
fig3.add_trace(go.Bar(name="Nachbau (mit Aktien)", x=HORIZON_LABELS, y=nachbau_vals,
                       marker_color=C_MIT))
fig3.add_trace(go.Bar(name="Nur Konstante", x=HORIZON_LABELS, y=konst_vals,
                       marker_color=C_OHNE))
fig3.add_hline(y=0.5, line_dash="dot", line_color=C_GRAY,
               annotation_text="50% (Münzwurf)", annotation_position="bottom right")

fig3.update_layout(
    barmode="group",
    height=CHART_HEIGHT,
    margin=dict(t=20, b=40, l=60, r=20),
    legend=dict(orientation="h", y=-0.15),
    paper_bgcolor="#fff", plot_bgcolor="#fff",
    yaxis=dict(range=[0.4, 0.8], tickformat=".0%", title="Trefferquote"),
)

write_chart(
    "chart_3_nachbau_eichler.html",
    "Nachbau gegen Eichler",
    "Nachbau gegen Eichler",
    "Wie oft lag das Modell mit der Richtung richtig? 50 Prozent wäre reiner Zufall. "
    "'Nur Konstante' heißt: ohne das Aktiensignal.",
    fig3,
)

# Zahlen-Check Grafik 3
idx_1j = HORIZON_LABELS.index("1 Jahr")
print(f"  Grafik 3 1J: Eichler={eichler_vals[idx_1j]}, Nachbau={nachbau_vals[idx_1j]}, Konst={konst_vals[idx_1j]}")

# ── Grafik 4 — Seit 2009 bis heute (Fassung B) ────────────────────────────────

print("Grafik 4...")

p1_b_full  = [safe_float(p1_data.get(h, {}).get("B voll",  np.nan)) for h in HORIZON_LABELS]
p1_b_konst = [safe_float(p1_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]
p2_b_full  = [safe_float(p2_data.get(h, {}).get("B voll",  np.nan)) for h in HORIZON_LABELS]
p2_b_konst = [safe_float(p2_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]

trace_p1_mit   = go.Bar(name="P-I: mit Aktien",  x=HORIZON_LABELS, y=p1_b_full,
                         marker_color=C_MIT,  visible=True)
trace_p1_ohne  = go.Bar(name="P-I: ohne Aktien", x=HORIZON_LABELS, y=p1_b_konst,
                         marker_color=C_OHNE, visible=True)
trace_p2_mit   = go.Bar(name="P-II: mit Aktien",  x=HORIZON_LABELS, y=p2_b_full,
                         marker_color=C_MIT,  visible=False)
trace_p2_ohne  = go.Bar(name="P-II: ohne Aktien", x=HORIZON_LABELS, y=p2_b_konst,
                         marker_color=C_OHNE, visible=False)

fig4 = go.Figure(data=[trace_p1_mit, trace_p1_ohne, trace_p2_mit, trace_p2_ohne])
fig4.add_hline(y=0.5, line_dash="dot", line_color=C_GRAY,
               annotation_text="50%", annotation_position="bottom right")

fig4.update_layout(
    barmode="group",
    height=CHART_HEIGHT,
    margin=dict(t=60, b=40, l=60, r=20),
    legend=dict(orientation="h", y=-0.15),
    paper_bgcolor="#fff", plot_bgcolor="#fff",
    yaxis=dict(range=[0.35, 0.65], tickformat=".0%", title="Trefferquote"),
    updatemenus=[dict(
        type="buttons", direction="right",
        x=0.0, y=1.12, xanchor="left",
        buttons=[
            dict(label="Periode I (2009–2014)",
                 method="update",
                 args=[{"visible": [True, True, False, False]},
                       {"title": "Fassung B — Periode I: März 2009 bis November 2014"}]),
            dict(label="Periode II (2014–heute)",
                 method="update",
                 args=[{"visible": [False, False, True, True]},
                       {"title": "Fassung B — Periode II: seit November 2014"}]),
        ],
    )],
)

write_chart(
    "chart_4_p1p2.html",
    "Prognose seit 2009 bis heute (Fassung B)",
    "Wie gut war die Prognose: seit 2009 bis heute (Fassung B)",
    "Fassung B nutzt nur Daten, die zum Zeitpunkt der Prognose bekannt waren. "
    "Damit ist der Test realistisch.",
    fig4,
)

# Zahlen-Check Grafik 4
print(f"  Grafik 4 P2 1J: mit={p2_b_full[idx_1j]}, ohne={p2_b_konst[idx_1j]}")

# ── Grafik 5 — Jede Aktie einzeln (1J, P2, Fassung B) ─────────────────────────

print("Grafik 5...")

# Aus forecasts_p1p2.csv direkt berechnen für P2, horizon=52, Fassung B
fc_p2_1j = fc_df[(fc_df["period"] == "P2") &
                  (fc_df["horizon_weeks"] == 52) &
                  (fc_df["fassung"] == "B")].copy()

pair_stats = []
for pname, grp in fc_p2_1j.groupby("pair"):
    n = len(grp)
    if n >= 5:
        doc_full  = grp["sign_correct_full"].mean()
        doc_const = grp["sign_correct_const"].mean()
    else:
        doc_full = doc_const = np.nan
    pair_stats.append({"pair": pname, "doc_full": doc_full, "doc_const": doc_const, "n": n})

pair_df = pd.DataFrame(pair_stats).dropna(subset=["doc_full"])
pair_df = pair_df.sort_values("doc_full", ascending=True)

MIN_FORECASTS = 30
pair_df["small"] = pair_df["n"] < MIN_FORECASTS

x_full  = []
x_const = []
y_names = []
small_x = []
small_y = []
small_xc = []

for _, row in pair_df.iterrows():
    y_names.append(row["pair"])
    x_full.append(row["doc_full"])
    x_const.append(row["doc_const"])
    if row["small"]:
        small_x.append(row["doc_full"])
        small_xc.append(row["doc_const"])
        small_y.append(row["pair"])

fig5 = go.Figure()

# Verbindungslinien
for _, row in pair_df.iterrows():
    fig5.add_trace(go.Scatter(
        x=[row["doc_full"], row["doc_const"]],
        y=[row["pair"], row["pair"]],
        mode="lines",
        line=dict(color=C_GRAY, width=1),
        showlegend=False,
        hoverinfo="skip",
    ))

# Punkte mit Aktien
fig5.add_trace(go.Scatter(
    x=x_full, y=y_names,
    mode="markers", name="mit Aktien",
    marker=dict(color=C_MIT, size=10, symbol="circle"),
    hovertemplate="%{y}: %{x:.3f}<extra>mit Aktien</extra>",
))

# Punkte ohne Aktien
fig5.add_trace(go.Scatter(
    x=x_const, y=y_names,
    mode="markers", name="ohne Aktien",
    marker=dict(color=C_OHNE, size=10, symbol="diamond"),
    hovertemplate="%{y}: %{x:.3f}<extra>ohne Aktien</extra>",
))

# Aktien mit < 30 Prognosen als kleinere Punkte markieren
if small_y:
    fig5.add_trace(go.Scatter(
        x=small_x, y=small_y,
        mode="markers", name="< 30 Prognosen",
        marker=dict(color=C_GRAY, size=6, symbol="circle"),
        hovertemplate="%{y}: %{x:.3f} (< 30 Prog.)<extra></extra>",
    ))

fig5.add_vline(x=0.5, line_dash="dot", line_color=C_GRAY,
               annotation_text="50%", annotation_position="top right")

fig5.update_layout(
    height=max(CHART_HEIGHT, 60 * len(pair_df) + 80),
    margin=dict(t=20, b=40, l=200, r=40),
    legend=dict(orientation="h", y=-0.08),
    paper_bgcolor="#fff", plot_bgcolor="#fff",
    xaxis=dict(range=[0.35, 0.65], tickformat=".0%", title="Trefferquote"),
    yaxis=dict(title=""),
)

write_chart(
    "chart_5_je_aktie.html",
    "Jede Aktie auf ein Jahr (seit Stock Connect 2014)",
    "Jede Aktie auf ein Jahr (seit Stock Connect 2014)",
    "Jeder Punkt zeigt, wie oft das Modell die Yuan-Richtung richtig hatte. "
    "Kein Punkt liegt über 50 Prozent.",
    fig5,
)

# Check: kein Punkt > 0.50
max_doc = pair_df["doc_full"].max()
print(f"  Max DoC in P2 1J (mit): {max_doc:.4f} — {'OK (<= 0.50)' if max_doc <= 0.50 else 'WARNUNG: > 0.50!'}")

# ── Grafik 6 — Läuft der Abschlag dem Yuan voraus? ────────────────────────────

print("Grafik 6...")

avg_weekly = avg.resample("W-WED").mean().dropna()
# 12-Monats-Veränderung Abschlag: rolling 52W
disc_change = avg_weekly.diff(52).dropna()

# 12-Monats-Veränderung CNY: CNY 52W später (shifted back)
# positiv = Yuan stärker = CNY appreciates = USDCNY sank
cny_w = cny_weekly.reindex(avg_weekly.index).ffill().dropna()
# CNY change over 52 weeks, shifted 52 weeks back (so we see "what happened after")
cny_future = cny_w.shift(-52)   # value at t+52W
cny_change = -(cny_future - cny_w) / cny_w  # positive = yuan stärker (rate fell)

aligned_disc = disc_change.dropna()
aligned_cny  = cny_change.reindex(aligned_disc.index).dropna()
common_idx   = aligned_disc.index.intersection(aligned_cny.index)

fig6 = go.Figure()
fig6.add_trace(go.Scatter(
    x=common_idx, y=aligned_disc.reindex(common_idx).values,
    mode="lines", name="Abschlag (12M-Änderung)",
    line=dict(color=C_MIT, width=1.5),
    hovertemplate="%{x|%Y-%m-%d}: %{y:.4f}<extra>Abschlag</extra>",
    connectgaps=False,
))
fig6.add_trace(go.Scatter(
    x=common_idx, y=aligned_cny.reindex(common_idx).values,
    mode="lines", name="Yuan danach (12M-Änderung, pos.=stärker)",
    line=dict(color=C_OHNE, width=1.5),
    hovertemplate="%{x|%Y-%m-%d}: %{y:.4f}<extra>Yuan</extra>",
    connectgaps=False,
))
fig6.add_hline(y=0, line_color=C_GRAY, line_width=0.8)
fig6.add_annotation(
    text="Nur zur Ansicht — kein statistischer Test",
    xref="paper", yref="paper", x=0.01, y=0.01,
    showarrow=False, font=dict(size=10, color=C_GRAY),
)

fig6.update_layout(
    height=CHART_HEIGHT,
    margin=dict(t=20, b=40, l=60, r=20),
    legend=dict(orientation="h", y=-0.12),
    hovermode="x unified",
    paper_bgcolor="#fff", plot_bgcolor="#fff",
    yaxis=dict(title="Veränderung"),
)

write_chart(
    "chart_6_voraus.html",
    "Läuft der Abschlag dem Yuan voraus?",
    "Läuft der Abschlag dem Yuan voraus?",
    "Die rote Linie zeigt, wie sich der Abschlag verändert hat. "
    "Die grüne Linie zeigt, wie sich der Yuan ein Jahr danach entwickelt hat. "
    "Laufen beide ähnlich, steckt möglicherweise ein Signal im Abschlag.",
    fig6,
)

# ── index.html ─────────────────────────────────────────────────────────────────

print("index.html...")

charts = [
    ("chart_1_abschlag_yuan.html",  "Abschlag und Yuan seit 2000",
     "Der Abschlag zeigt, wie viel billiger H-Aktien in Hongkong im Vergleich zu den gleichen Aktien auf dem Festland sind. "
     "Der Yuan-Kurs ist umgekehrt dargestellt: oben bedeutet stärker."),
    ("chart_2_abschlag_je_aktie.html", "Abschlag je Aktie",
     "Jede Linie zeigt, wie stark der Abschlag einer einzelnen Aktie über die Zeit schwankte. "
     "Klick auf eine Aktie im Legende blendet sie aus oder ein."),
    ("chart_3_nachbau_eichler.html", "Nachbau gegen Eichler",
     "Wie oft lag das Modell mit der Richtung richtig? 50 Prozent wäre reiner Zufall. "
     "'Nur Konstante' heißt: ohne das Aktiensignal."),
    ("chart_4_p1p2.html", "Wie gut war die Prognose: seit 2009 bis heute (Fassung B)",
     "Fassung B nutzt nur Daten, die zum Zeitpunkt der Prognose bekannt waren. "
     "Damit ist der Test realistisch."),
    ("chart_5_je_aktie.html", "Jede Aktie auf ein Jahr (seit Stock Connect 2014)",
     "Jeder Punkt zeigt, wie oft das Modell die Yuan-Richtung richtig hatte. "
     "Kein Punkt liegt über 50 Prozent."),
    ("chart_6_voraus.html", "Läuft der Abschlag dem Yuan voraus?",
     "Die rote Linie zeigt, wie sich der Abschlag verändert hat. "
     "Die grüne Linie zeigt, wie sich der Yuan ein Jahr danach entwickelt hat. "
     "Laufen beide ähnlich, steckt möglicherweise ein Signal im Abschlag."),
]

cards = "\n".join(INDEX_CARD.format(
    heading=h, subtitle=s, src=src
) for src, h, s in charts)

fazit_html = fazit_text.replace(".", ".<br>") if fazit_text else ""

index_html = f"""\
<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Eichler-Test: H/A-Abschlag und CNY-Prognose</title>
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #f8f8f8; font-family: Arial, sans-serif; color: #222; }}
.header {{ background: #fff; border-bottom: 1px solid #ddd; padding: 20px 24px; }}
.header h1 {{ font-size: 1.3rem; margin: 0 0 8px 0; }}
.header .datenstand {{ font-size: 0.8rem; color: #888; margin-bottom: 10px; }}
.header .fazit {{ font-size: 0.9rem; line-height: 1.6; color: #444; max-width: 760px; }}
.cards {{ max-width: 900px; margin: 24px auto; padding: 0 16px; }}
.card {{ background: #fff; border-radius: 6px; border: 1px solid #e0e0e0;
         margin-bottom: 28px; padding: 16px 16px 12px 16px; }}
.card h2 {{ font-size: 1.0rem; margin: 0 0 4px 0; color: #222; }}
.card .subtitle {{ font-size: 0.82rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
.iframe-wrap {{ width: 100%; position: relative; }}
.iframe-wrap iframe {{ width: 100%; height: 560px; border: none; }}
.open-link {{ display: inline-block; margin-top: 6px; font-size: 0.8rem; color: #42645F; text-decoration: none; }}
.open-link:hover {{ text-decoration: underline; }}
.footer {{ max-width: 900px; margin: 0 auto 32px auto; padding: 0 16px;
           font-size: 0.78rem; color: #888; line-height: 1.8; }}
@media (max-width: 480px) {{
  .iframe-wrap iframe {{ height: 420px; }}
  .card {{ padding: 10px 10px 8px 10px; }}
}}
</style>
</head>
<body>
<div class="header">
  <h1>Eichler-Test: H/A-Abschlag und CNY-Prognose</h1>
  <div class="datenstand">Datenstand: {last_date.strftime("%d. %B %Y")} | 17 Aktienpaare</div>
  <div class="fazit">{fazit_text}</div>
</div>
<div class="cards">
{cards}
</div>
<div class="footer">
  <strong>Quellen:</strong>
  Eichler, S. (2011): Exchange rate expectations and the pricing of Chinese cross-listed stocks.
  Aktienkurse: Yahoo Finance.
  Wechselkursdaten: FRED (Federal Reserve Bank of St. Louis), Reihe DEXCHUS.
  <br>
  <a href="https://github.com/DoiEnnoson/Eichler-Test" style="color:#42645F;">
    GitHub: DoiEnnoson/Eichler-Test
  </a>
</div>
</body>
</html>
"""

(DOCS / "index.html").write_text(index_html, encoding="utf-8")
print("  index.html geschrieben")

# ── plotly.min.js und .nojekyll ────────────────────────────────────────────────

plotly_js = DOCS / "plotly.min.js"
if not plotly_js.exists():
    print("Lade plotly.min.js...")
    ret = subprocess.run(
        ["curl", "-sL", "https://cdn.plot.ly/plotly-2.35.2.min.js", "-o", str(plotly_js)],
        capture_output=True,
    )
    if ret.returncode != 0:
        print(f"  WARNUNG: curl fehlgeschlagen: {ret.stderr.decode()}")
    else:
        print(f"  plotly.min.js ({plotly_js.stat().st_size // 1024} KB)")
else:
    print(f"  plotly.min.js vorhanden ({plotly_js.stat().st_size // 1024} KB)")

(DOCS / ".nojekyll").touch()
print("  .nojekyll erstellt")

# ── Abschlusscheck ─────────────────────────────────────────────────────────────

print("\n=== Prüfung ===")
for fname in ["index.html", "chart_1_abschlag_yuan.html", "chart_2_abschlag_je_aktie.html",
              "chart_3_nachbau_eichler.html", "chart_4_p1p2.html",
              "chart_5_je_aktie.html", "chart_6_voraus.html"]:
    p = DOCS / fname
    if p.exists():
        print(f"  {fname}: {p.stat().st_size // 1024} KB ✓")
    else:
        print(f"  {fname}: FEHLT ✗")

print(f"\nDurchschnitt Abschlag Juli 2005: {avg_july2005_val:.2f}%")
print("Done.")
