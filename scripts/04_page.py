"""
04_page.py  —  Generate website from Eichler-Test results

Reads all data from CSVs and MD files.
Produces docs/ with index.html and one HTML file per chart.
Plotly interactive: zoom, hover, lines toggleable.
"""

import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ── Paths ──────────────────────────────────────────────────────────────────────
ROOT      = Path(__file__).parent.parent
PROCESSED = ROOT / "data" / "processed"
RAW       = ROOT / "data" / "raw"
REPORTS   = ROOT / "reports"
DOCS      = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

# ── Colour scheme ──────────────────────────────────────────────────────────────
C_MIT   = "#911314"
C_OHNE  = "#42645F"
C_EICH  = "#4DB397"
C_HL    = "#ED2626"
C_GRAY  = "#888888"
C_BLACK = "#222222"

PLOTLY_JS_LOCAL = "./plotly.min.js"
CHART_HEIGHT = 520
CHART_HEIGHT_DUAL = 700

# ── Load data ──────────────────────────────────────────────────────────────────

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


# ── Markdown parser ────────────────────────────────────────────────────────────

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


# ── HTML helpers ───────────────────────────────────────────────────────────────

PLOTLY_SCRIPT = f'<script src="{PLOTLY_JS_LOCAL}"></script>'

STANDALONE_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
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
{legend}{js}
</div>
<script>
window.addEventListener('load', function() {{
    var el = document.getElementById('chart');
    if (el && el.on) {{
        el.on('plotly_afterplot', function() {{
            window.parent.postMessage(
                {{iframeHeight: document.documentElement.scrollHeight}}, '*'
            );
        }});
    }}
}});
</script>
</body>
</html>
"""

INDEX_CARD = """\
<div class="card">
<div class="iframe-wrap">
<iframe src="{src}" title="{heading}" loading="lazy" onload="resizeIframe(this)"></iframe>
</div>
<a href="{src}" target="_blank" class="open-link">Open full size ↗</a>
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


EVENTS_LEGEND = """\
<div style="margin:0 0 10px 0;font-size:0.78rem;color:#555;display:flex;flex-wrap:wrap;gap:14px;align-items:center;">
  <span style="display:flex;align-items:center;gap:5px;">
    <svg width="32" height="10"><line x1="0" y1="5" x2="32" y2="5" stroke="#888" stroke-width="1.5" stroke-dasharray="7,4"/></svg>
    End of US-Dollar Regime
  </span>
  <span style="display:flex;align-items:center;gap:5px;">
    <svg width="32" height="10"><line x1="0" y1="5" x2="32" y2="5" stroke="#888" stroke-width="1.5" stroke-dasharray="2,3"/></svg>
    Stock Connect / Devaluation
  </span>
  <span style="display:flex;align-items:center;gap:5px;">
    <svg width="32" height="10"><rect x="0" y="0" width="32" height="10" fill="rgba(200,200,200,0.5)"/></svg>
    Temporary dollar peg (financial crisis, 2008–2010)
  </span>
</div>
"""

def write_chart(filename, title, heading, subtitle, fig, legend=""):
    js_block = fig_to_js(fig)
    html = STANDALONE_TEMPLATE.format(
        title=title,
        plotly_script=PLOTLY_SCRIPT,
        heading=heading,
        subtitle=subtitle,
        legend=legend,
        js=js_block,
    )
    (DOCS / filename).write_text(html, encoding="utf-8")
    print(f"  {filename} written")


# ── Load data ──────────────────────────────────────────────────────────────────

print("Loading data...")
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

# Keys from MD files stay in German to match the source data columns
HORIZON_LABELS  = ["1 Monat", "2 Monate", "6 Monate", "1 Jahr", "2 Jahre", "5 Jahre"]
HORIZON_DISPLAY = ["1 month", "2 months", "6 months", "1 year", "2 years", "5 years"]

avg = discount_avg(disc_df)

# English summary for the website header
fazit_text = (
    "Eichler's results from 2005 to 2009 can be replicated. "
    "But the high hit rates at two and five years are not driven by the stocks: "
    "without them, the result is virtually identical. "
    "At those horizons, the model is simply tracking the yuan's appreciation trend of that era."
)

print("OK\n")

# ── Chart 1 — Discount and Yuan since 2000 ─────────────────────────────────────

print("Chart 1...")

cny_weekly = cny.resample("W-WED").last().dropna()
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
        mode="lines", name="Average",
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

events = [
    ("2005-07-21", "End of Dollar Peg", "dash"),
    ("2014-11-17", "Stock Connect",      "dot"),
    ("2015-08-11", "Devaluation",        "dot"),
]
shapes = []
annotations = []
for datestr, label, dash_style in events:
    dt = pd.Timestamp(datestr)
    for row_idx in [1, 2]:
        shapes.append(dict(
            type="line", x0=dt, x1=dt,
            y0=0, y1=1, yref=f"y{'' if row_idx == 1 else row_idx} domain",
            xref="x",
            line=dict(color=C_GRAY, width=1, dash=dash_style),
        ))
    annotations.append(dict(
        x=dt, y=1.02, yref="y domain", xref="x",
        text=label, showarrow=False,
        font=dict(size=9, color=C_GRAY),
        textangle=-45, xanchor="left",
    ))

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
fig1.update_yaxes(title_text="Discount (%)", row=1, col=1, tickformat=".0f")
fig1.update_yaxes(
    title_text="Yuan weaker →",
    autorange="reversed",
    row=2, col=1,
)
fig1.add_annotation(
    text="← Yuan stronger",
    xref="paper", yref="y2",
    x=1.01, y=cny_plot.min(),
    showarrow=False, font=dict(size=9, color=C_GRAY),
    xanchor="left",
)

write_chart(
    "chart_1_abschlag_yuan.html",
    "Discount and Yuan since 2000",
    "Discount and Yuan since 2000",
    "The discount shows how much cheaper H-shares in Hong Kong are compared to the same shares on the mainland. "
    "The yuan rate is shown inverted: higher means stronger.",
    fig1,
    legend=EVENTS_LEGEND,
)

avg_july2005 = avg_plot.loc["2005-07-15":"2005-07-30"]
avg_july2005_val = avg_july2005.mean() * 100
print(f"  Average Chart 1 July 2005: {avg_july2005_val:.2f}%")

# ── Chart 2 — Discount by Share ───────────────────────────────────────────────

print("Chart 2...")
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

avg_all = avg.loc[disc_df.index.min():disc_df.index.max()]
fig2.add_trace(go.Scatter(
    x=avg_all.index, y=avg_all.values * 100,
    mode="lines", name="Average",
    line=dict(color=C_BLACK, width=2.5),
    connectgaps=False,
    hovertemplate="Average: %{y:.1f}%<extra></extra>",
))

fig2.update_layout(
    height=CHART_HEIGHT,
    margin=dict(t=20, b=40, l=50, r=20),
    legend=dict(orientation="v", x=1.01, y=1),
    hovermode="x unified",
    paper_bgcolor="#fff", plot_bgcolor="#fff",
)
fig2.update_yaxes(title_text="Discount (%)", tickformat=".0f")

write_chart(
    "chart_2_abschlag_je_aktie.html",
    "Discount by Share",
    "Discount by Share",
    "Each line shows how strongly the discount of an individual share fluctuated over time. "
    "Click a share in the legend to hide or show it.",
    fig2,
)

# ── Chart 3 — Replication vs. Eichler ──────────────────────────────────────────

print("Chart 3...")

eichler_vals  = [safe_float(ctrl_data.get(h, {}).get("Eichler", np.nan)) for h in HORIZON_LABELS]
nachbau_vals  = [safe_float(ctrl_data.get(h, {}).get("Unser Mittel", np.nan)) for h in HORIZON_LABELS]
konst_vals    = [safe_float(ctrl_data.get(h, {}).get("Nur Konstante", np.nan)) for h in HORIZON_LABELS]

fig3 = go.Figure()
fig3.add_trace(go.Bar(name="Eichler", x=HORIZON_DISPLAY, y=eichler_vals,
                       marker_color=C_EICH))
fig3.add_trace(go.Bar(name="Replication (with stocks)", x=HORIZON_DISPLAY, y=nachbau_vals,
                       marker_color=C_MIT))
fig3.add_trace(go.Bar(name="Constant only", x=HORIZON_DISPLAY, y=konst_vals,
                       marker_color=C_OHNE))
fig3.add_hline(y=0.5, line_dash="dot", line_color=C_GRAY,
               annotation_text="50% (coin flip)", annotation_position="bottom right")

fig3.update_layout(
    barmode="group",
    height=CHART_HEIGHT,
    margin=dict(t=20, b=40, l=60, r=20),
    legend=dict(orientation="h", y=-0.15),
    paper_bgcolor="#fff", plot_bgcolor="#fff",
    yaxis=dict(range=[0.4, 0.8], tickformat=".0%", title="Hit rate"),
)

write_chart(
    "chart_3_nachbau_eichler.html",
    "Replication vs. Eichler",
    "Replication vs. Eichler",
    "How often did the model get the direction right? 50 percent would be pure chance. "
    "'Constant only' means: without the stock signal.",
    fig3,
)

idx_1j = HORIZON_LABELS.index("1 Jahr")
print(f"  Chart 3 1Y: Eichler={eichler_vals[idx_1j]}, Replication={nachbau_vals[idx_1j]}, Const={konst_vals[idx_1j]}")

# ── Chart 4 — 2009 to today (Version B) ───────────────────────────────────────

print("Chart 4...")

p1_b_full  = [safe_float(p1_data.get(h, {}).get("B voll",  np.nan)) for h in HORIZON_LABELS]
p1_b_konst = [safe_float(p1_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]
p2_b_full  = [safe_float(p2_data.get(h, {}).get("B voll",  np.nan)) for h in HORIZON_LABELS]
p2_b_konst = [safe_float(p2_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]

trace_p1_mit   = go.Bar(name="P-I: with stocks",    x=HORIZON_DISPLAY, y=p1_b_full,
                         marker_color=C_MIT,  visible=True)
trace_p1_ohne  = go.Bar(name="P-I: without stocks", x=HORIZON_DISPLAY, y=p1_b_konst,
                         marker_color=C_OHNE, visible=True)
trace_p2_mit   = go.Bar(name="P-II: with stocks",    x=HORIZON_DISPLAY, y=p2_b_full,
                         marker_color=C_MIT,  visible=False)
trace_p2_ohne  = go.Bar(name="P-II: without stocks", x=HORIZON_DISPLAY, y=p2_b_konst,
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
    yaxis=dict(range=[0.35, 0.65], tickformat=".0%", title="Hit rate"),
    updatemenus=[dict(
        type="buttons", direction="right",
        x=0.0, y=1.12, xanchor="left",
        buttons=[
            dict(label="Period I (2009–2014)",
                 method="update",
                 args=[{"visible": [True, True, False, False]},
                       {"title": "Version B — Period I: March 2009 to November 2014"}]),
            dict(label="Period II (2014–today)",
                 method="update",
                 args=[{"visible": [False, False, True, True]},
                       {"title": "Version B — Period II: since November 2014"}]),
        ],
    )],
)

write_chart(
    "chart_4_p1p2.html",
    "Forecast Accuracy: 2009 to Today (Version B)",
    "Forecast Accuracy: 2009 to Today (Version B)",
    "Version B uses only data that were available at the time of the forecast. "
    "This makes the test realistic.",
    fig4,
)

print(f"  Chart 4 P2 1Y: with={p2_b_full[idx_1j]}, without={p2_b_konst[idx_1j]}")

# ── Chart 5 — Each Share at One Year (since Stock Connect 2014) ────────────────

print("Chart 5...")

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

for _, row in pair_df.iterrows():
    fig5.add_trace(go.Scatter(
        x=[row["doc_full"], row["doc_const"]],
        y=[row["pair"], row["pair"]],
        mode="lines",
        line=dict(color=C_GRAY, width=1),
        showlegend=False,
        hoverinfo="skip",
    ))

fig5.add_trace(go.Scatter(
    x=x_full, y=y_names,
    mode="markers", name="with stocks",
    marker=dict(color=C_MIT, size=10, symbol="circle"),
    hovertemplate="%{y}: %{x:.3f}<extra>with stocks</extra>",
))

fig5.add_trace(go.Scatter(
    x=x_const, y=y_names,
    mode="markers", name="without stocks",
    marker=dict(color=C_OHNE, size=10, symbol="diamond"),
    hovertemplate="%{y}: %{x:.3f}<extra>without stocks</extra>",
))

if small_y:
    fig5.add_trace(go.Scatter(
        x=small_x, y=small_y,
        mode="markers", name="< 30 forecasts",
        marker=dict(color=C_GRAY, size=6, symbol="circle"),
        hovertemplate="%{y}: %{x:.3f} (< 30 fc.)<extra></extra>",
    ))

fig5.add_vline(x=0.5, line_dash="dot", line_color=C_GRAY,
               annotation_text="50%", annotation_position="top right")

fig5.update_layout(
    height=max(CHART_HEIGHT, 60 * len(pair_df) + 80),
    margin=dict(t=20, b=40, l=200, r=40),
    legend=dict(orientation="h", y=-0.08),
    paper_bgcolor="#fff", plot_bgcolor="#fff",
    xaxis=dict(range=[0.35, 0.65], tickformat=".0%", title="Hit rate"),
    yaxis=dict(title=""),
)

write_chart(
    "chart_5_je_aktie.html",
    "Each Share at One Year (since Stock Connect 2014)",
    "Each Share at One Year (since Stock Connect 2014)",
    "Each dot shows how often the model correctly predicted the yuan's direction. "
    "No dot exceeds 50 percent.",
    fig5,
)

max_doc = pair_df["doc_full"].max()
print(f"  Max DoC in P2 1Y (with stocks): {max_doc:.4f} — {'OK (<= 0.50)' if max_doc <= 0.50 else 'WARNING: > 0.50!'}")

# ── Chart 6 — Does the Discount Lead the Yuan? ────────────────────────────────

print("Chart 6...")

avg_weekly = avg.resample("W-WED").mean().dropna()
disc_change = avg_weekly.diff(52).dropna()

cny_w = cny_weekly.reindex(avg_weekly.index).ffill().dropna()
cny_future = cny_w.shift(-52)
cny_change = -(cny_future - cny_w) / cny_w  # positive = yuan stronger (rate fell)

aligned_disc = disc_change.dropna()
aligned_cny  = cny_change.reindex(aligned_disc.index).dropna()
common_idx   = aligned_disc.index.intersection(aligned_cny.index)

fig6 = go.Figure()
fig6.add_trace(go.Scatter(
    x=common_idx, y=aligned_disc.reindex(common_idx).values,
    mode="lines", name="Discount (12M change)",
    line=dict(color=C_MIT, width=1.5),
    hovertemplate="%{x|%Y-%m-%d}: %{y:.4f}<extra>Discount</extra>",
    connectgaps=False,
))
fig6.add_trace(go.Scatter(
    x=common_idx, y=aligned_cny.reindex(common_idx).values,
    mode="lines", name="Yuan after (12M change, pos.=stronger)",
    line=dict(color=C_OHNE, width=1.5),
    hovertemplate="%{x|%Y-%m-%d}: %{y:.4f}<extra>Yuan</extra>",
    connectgaps=False,
))
fig6.add_hline(y=0, line_color=C_GRAY, line_width=0.8)
fig6.add_annotation(
    text="Visual only — no statistical test",
    xref="paper", yref="paper", x=0.01, y=0.01,
    showarrow=False, font=dict(size=10, color=C_GRAY),
)

# Event markers — same as Chart 1
shapes6 = []
annotations6 = []
x_min6, x_max6 = common_idx.min(), common_idx.max()
for datestr, label, dash_style in events:
    dt = pd.Timestamp(datestr)
    if x_min6 <= dt <= x_max6:
        shapes6.append(dict(
            type="line", x0=dt, x1=dt,
            y0=0, y1=1, yref="y domain", xref="x",
            line=dict(color=C_GRAY, width=1, dash=dash_style),
        ))
        annotations6.append(dict(
            x=dt, y=1.02, yref="y domain", xref="x",
            text=label, showarrow=False,
            font=dict(size=9, color=C_GRAY),
            textangle=-45, xanchor="left",
        ))
shapes6.append(dict(
    type="rect",
    x0="2008-07-01", x1="2010-06-01",
    y0=0, y1=1, yref="y domain", xref="x",
    fillcolor="rgba(200,200,200,0.3)",
    line=dict(width=0), layer="below",
))

fig6.update_layout(
    height=CHART_HEIGHT,
    margin=dict(t=30, b=40, l=60, r=20),
    legend=dict(orientation="h", y=-0.12),
    hovermode="x unified",
    paper_bgcolor="#fff", plot_bgcolor="#fff",
    yaxis=dict(title="Change"),
    shapes=shapes6,
    annotations=annotations6,
)

write_chart(
    "chart_6_voraus.html",
    "Does the Discount Lead the Yuan?",
    "Does the Discount Lead the Yuan?",
    "The red line shows how the discount changed. "
    "The green line shows how the yuan developed one year later. "
    "If both move similarly, there may be a signal in the discount.",
    fig6,
    legend=EVENTS_LEGEND,
)

# ── index.html ─────────────────────────────────────────────────────────────────

print("index.html...")

charts = [
    ("chart_6_voraus.html", "Does the Discount Lead the Yuan?",
     "The red line shows how the discount changed. "
     "The green line shows how the yuan developed one year later. "
     "If both move similarly, there may be a signal in the discount."),
    ("chart_1_abschlag_yuan.html", "Discount and Yuan since 2000",
     "The discount shows how much cheaper H-shares in Hong Kong are compared to the same shares on the mainland. "
     "The yuan rate is shown inverted: higher means stronger."),
    ("chart_2_abschlag_je_aktie.html", "Discount by Share",
     "Each line shows how strongly the discount of an individual share fluctuated over time. "
     "Click a share in the legend to hide or show it."),
    ("chart_3_nachbau_eichler.html", "Replication vs. Eichler",
     "How often did the model get the direction right? 50 percent would be pure chance. "
     "'Constant only' means: without the stock signal."),
    ("chart_4_p1p2.html", "Forecast Accuracy: 2009 to Today (Version B)",
     "Version B uses only data that were available at the time of the forecast. "
     "This makes the test realistic."),
    ("chart_5_je_aktie.html", "Each Share at One Year (since Stock Connect 2014)",
     "Each dot shows how often the model correctly predicted the yuan's direction. "
     "No dot exceeds 50 percent."),
]

cards = "\n".join(INDEX_CARD.format(
    heading=h, subtitle=s, src=src
) for src, h, s in charts)

index_html = f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Eichler Test: H/A Discount and CNY Forecast</title>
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
.iframe-wrap {{ width: 100%; }}
.iframe-wrap iframe {{ width: 100%; border: none; display: block; }}
.open-link {{ display: inline-block; margin-top: 6px; font-size: 0.8rem; color: #42645F; text-decoration: none; }}
.open-link:hover {{ text-decoration: underline; }}
.footer {{ max-width: 900px; margin: 0 auto 32px auto; padding: 0 16px;
           font-size: 0.78rem; color: #888; line-height: 1.8; }}
@media (max-width: 480px) {{
  .iframe-wrap iframe {{ height: 420px; }}
  .card {{ padding: 10px 10px 8px 10px; }}
}}
</style>
<script>
function resizeIframe(obj) {{
    obj.style.height = obj.contentDocument.documentElement.scrollHeight + 'px';
}}
window.addEventListener('message', function(e) {{
    if (!e.data || !e.data.iframeHeight) return;
    var frames = document.querySelectorAll('iframe');
    for (var i = 0; i < frames.length; i++) {{
        try {{
            if (frames[i].contentWindow === e.source) {{
                frames[i].style.height = e.data.iframeHeight + 'px';
            }}
        }} catch(_) {{}}
    }}
}});
</script>
</head>
<body>
<div class="header">
  <h1>Eichler Test: H/A Discount and CNY Forecast</h1>
  <div class="datenstand">Data as of: {last_date.strftime("%d %B %Y")} | 17 share pairs</div>
  <div class="fazit">{fazit_text}</div>
</div>
<div class="cards">
{cards}
</div>
<div class="footer">
  <strong>Sources:</strong>
  Eichler, S. (2011): Exchange rate expectations and the pricing of Chinese cross-listed stocks.
  Share prices: Yahoo Finance.
  Exchange rate data: FRED (Federal Reserve Bank of St. Louis), series DEXCHUS.
  <br>
  <a href="https://github.com/DoiEnnoson/Eichler-Test" style="color:#42645F;">
    GitHub: DoiEnnoson/Eichler-Test
  </a>
</div>
</body>
</html>
"""

(DOCS / "index.html").write_text(index_html, encoding="utf-8")
print("  index.html written")

# ── plotly.min.js and .nojekyll ────────────────────────────────────────────────

plotly_js = DOCS / "plotly.min.js"
if not plotly_js.exists():
    print("Downloading plotly.min.js...")
    ret = subprocess.run(
        ["curl", "-sL", "https://cdn.plot.ly/plotly-2.35.2.min.js", "-o", str(plotly_js)],
        capture_output=True,
    )
    if ret.returncode != 0:
        print(f"  WARNING: curl failed: {ret.stderr.decode()}")
    else:
        print(f"  plotly.min.js ({plotly_js.stat().st_size // 1024} KB)")
else:
    print(f"  plotly.min.js present ({plotly_js.stat().st_size // 1024} KB)")

(DOCS / ".nojekyll").touch()
print("  .nojekyll created")

# ── Final check ────────────────────────────────────────────────────────────────

print("\n=== Check ===")
for fname in ["index.html", "chart_1_abschlag_yuan.html", "chart_2_abschlag_je_aktie.html",
              "chart_3_nachbau_eichler.html", "chart_4_p1p2.html",
              "chart_5_je_aktie.html", "chart_6_voraus.html"]:
    p = DOCS / fname
    if p.exists():
        print(f"  {fname}: {p.stat().st_size // 1024} KB ✓")
    else:
        print(f"  {fname}: MISSING ✗")

print(f"\nAverage discount July 2005: {avg_july2005_val:.2f}%")
print("Done.")
