"""
04_page.py  —  Generate website from Eichler-Test results

Reads all data from CSVs and MD files.
Produces docs/ with index.html and one HTML file per chart.
Plotly interactive: zoom, hover, lines toggleable.
"""

import json
import re
import subprocess
import sys
from datetime import date as date_type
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

PLOTLY_JS_LOCAL   = "./plotly.min.js"
CHART_HEIGHT      = 520
CHART_HEIGHT_DUAL = 700

# ── Extended regression results (from 08_regression_erweitert.py) ─────────────
# Fassung B, je Horizont [1M, 2M, 6M, 1J, 2J, 5J]
ERW_P1_B_MIT  = [0.498, 0.465, 0.463, 0.458, 0.479, 0.456]
ERW_P1_B_OHNE = [0.437, 0.425, 0.450, 0.462, 0.501, 0.422]
ERW_P2_B_MIT  = [0.504, 0.491, 0.495, 0.488, 0.489, 0.515]
ERW_P2_B_OHNE = [0.500, 0.487, 0.510, 0.499, 0.493, 0.514]

# ── Shared toggle CSS + JS helper ─────────────────────────────────────────────
TOGGLE_CSS = """
.toggle-group {
  display: flex;
  gap: 6px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.toggle-btn {
  min-height: 44px;
  padding: 8px 18px;
  border: 1.5px solid #42645F;
  background: #fff;
  color: #42645F;
  border-radius: 4px;
  cursor: pointer;
  font-size: 0.85rem;
  font-family: Arial, sans-serif;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  line-height: 1.3;
}
.toggle-btn.active {
  background: #42645F;
  color: #fff;
}
.toggle-btn .count {
  font-size: 0.72rem;
  opacity: 0.85;
}
"""

POSTMESSAGE_JS = """
window.addEventListener('load', function() {
  function sendH() {
    window.parent.postMessage(
      {iframeHeight: document.documentElement.scrollHeight}, '*'
    );
  }
  sendH();
  var el = document.getElementById('chart');
  if (el && el.on) {
    el.on('plotly_afterplot', sendH);
  }
});
"""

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
    df = pd.read_csv(PROCESSED / "forecasts_p1p2.csv",
                     parse_dates=["forecast_date", "target_date"])
    return df


def discount_avg(disc_df, min_pairs=10):
    counts = disc_df.notna().sum(axis=1)
    avg = disc_df.where(disc_df.notna()).mean(axis=1)
    avg[counts < min_pairs] = np.nan
    return avg


# ── Markdown parser ────────────────────────────────────────────────────────────

def parse_md_table(filepath, section_header):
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
    return {r.get("Horizont", ""): r for r in rows}


def parse_kontrolle_table(filepath):
    rows = parse_md_table(filepath, "Vergleich mit Eichlers Table 1")
    return {r.get("Horizont", ""): r for r in rows}


def parse_pair_table(filepath):
    return parse_md_table(filepath,
                           "Trefferquote je Aktie (1-Jahres-Horizont, Fassung B)")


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
    return fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="chart",
        config={"responsive": True},
    )


def build_events_legend(peg_rate: float) -> str:
    return f"""\
<div style="margin:0 0 10px 0;font-size:0.78rem;color:#555;display:flex;flex-wrap:wrap;gap:14px;align-items:center;">
  <span style="display:flex;align-items:center;gap:5px;">
    <svg width="32" height="10"><line x1="0" y1="5" x2="32" y2="5" stroke="#888" stroke-width="1.5" stroke-dasharray="7,4"/></svg>
    End of US-Dollar Regime. Fixed exchange rate of {peg_rate:.4f}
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


def _dstr(ts):
    """Timestamp -> 'YYYY-MM-DD' string."""
    return ts.strftime("%Y-%m-%d") if pd.notna(ts) else None


# ── Load data ──────────────────────────────────────────────────────────────────

print("Loading data...")
disc_df   = load_discounts()
cny       = load_cny()
fc_df     = load_forecasts()
last_date = disc_df.index.max()

ergebnis_path  = REPORTS / "ERGEBNIS_BIS_HEUTE.md"
kontrolle_path = REPORTS / "KONTROLLE_EICHLER.md"

p1_data   = parse_ergebnis_period(ergebnis_path, "Periode I: März 2009 bis November 2014")
p2_data   = parse_ergebnis_period(ergebnis_path, "Periode II: November 2014 bis Dezember 2026")
pair_rows = parse_pair_table(ergebnis_path)
ctrl_data = parse_kontrolle_table(kontrolle_path)

HORIZON_LABELS  = ["1 Monat", "2 Monate", "6 Monate", "1 Jahr", "2 Jahre", "5 Jahre"]
HORIZON_DISPLAY = ["1 month", "2 months", "6 months", "1 year", "2 years", "5 years"]

avg = discount_avg(disc_df)

fazit_text = (
    "Eichler's results from 2005 to 2009 can be replicated. "
    "But the high hit rates at two and five years are not driven by the stocks: "
    "without them, the result is virtually identical. "
    "At those horizons, the model is simply tracking the yuan's appreciation trend of that era."
)

peg_rate      = cny[cny.index < "2005-07-21"].iloc[-1]
EVENTS_LEGEND = build_events_legend(peg_rate)

# NEW: signal_wochen.csv
sig_df = pd.read_csv(PROCESSED / "signal_wochen.csv")
sig_df["mittwoch"] = pd.to_datetime(sig_df["mittwoch"])

# NEW: discounts_all.csv with group labels
disc_all = pd.read_csv(PROCESSED / "discounts_all.csv", dtype={"h_code": str})
disc_all["date"] = pd.to_datetime(disc_all["date"])

pairs_all = pd.read_csv(ROOT / "config" / "pairs_all.csv", dtype=str)
pairs_all["h_code"] = pairs_all["H-Nummer"].str.zfill(5)
gruppe_map = dict(zip(pairs_all["h_code"], pairs_all["Gruppe"]))
name_map   = dict(zip(pairs_all["h_code"], pairs_all["Name"]))
disc_all["gruppe"] = disc_all["h_code"].map(gruppe_map)

# NEW: old name map from pairs.csv
pairs_old = pd.read_csv(ROOT / "config" / "pairs.csv", dtype=str)

def _norm_ticker(t):
    return t.replace(".HK", "").replace(".hk", "").zfill(5)

pairs_old["h_code"] = pairs_old["h_ticker"].apply(_norm_ticker)
old_name_map = {}
for _, r in pairs_old.iterrows():
    new_name = name_map.get(r["h_code"], "")
    old = str(r.get("name_eichler", "")).strip()
    if old and new_name and old.lower() not in new_name.lower():
        old_name_map[r["h_code"]] = old

# NEW: trefferquoten_erweitert.csv
tq_erw = pd.read_csv(PROCESSED / "trefferquoten_erweitert.csv")

print("OK\n")

# ── data_discounts.js ──────────────────────────────────────────────────────────

print("data_discounts.js...")

_firms_js = []
for h_code, grp in disc_all.groupby("h_code"):
    g = gruppe_map.get(h_code, "")
    if g not in ("Eichler Original", "Erweitert"):
        continue
    name = name_map.get(h_code, h_code)
    old  = old_name_map.get(h_code)
    disp = f"{name} ({old})" if old else name
    grp_s = grp.sort_values("date")
    _firms_js.append({
        "h_code":       h_code,
        "name":         name,
        "display_name": disp,
        "old_name":     old,
        "gruppe":       "Eichler original" if g == "Eichler Original" else "Extended",
        "dates":        [_dstr(d) for d in grp_s["date"]],
        "values":       [round(float(v), 3) for v in grp_s["D"]],
    })

_firms_js.sort(key=lambda f: (f["gruppe"], f["name"].lower()))

_avgs_js = {}
for g_key, g_label in [("Eichler Original", "eichler"), ("Erweitert", "extended")]:
    sub = disc_all[disc_all["gruppe"] == g_key]
    wk  = sub.groupby("iso_week").agg(n=("D", "count"), avg=("D", "mean")).reset_index()
    if g_label == "extended":
        wk = wk[wk["n"] >= 10]
    wk["mittwoch"] = wk["iso_week"].apply(
        lambda w: pd.Timestamp(date_type.fromisocalendar(int(w[:4]), int(w[6:]), 3))
    )
    wk = wk.sort_values("mittwoch")
    _avgs_js[g_label] = {
        "dates":  [_dstr(d) for d in wk["mittwoch"]],
        "values": [round(float(v), 3) for v in wk["avg"]],
        "counts": [int(n) for n in wk["n"]],
    }

(DOCS / "data_discounts.js").write_text(
    "// Discount data for all A/H share pairs — generated by 04_page.py\n"
    f"var DISCOUNT_DATA = {json.dumps({'firms': _firms_js, 'averages': _avgs_js}, ensure_ascii=False)};\n",
    encoding="utf-8",
)
print(f"  data_discounts.js written ({len(_firms_js)} firms)")

# ── Chart 6 (Grafik 1) — Does the Discount Lead the Yuan? ─────────────────────

print("Chart 6 (Grafik 1)...")

_events_shapes_js = json.dumps([
    {"date": "2005-07-21", "dash": "dash"},
    {"date": "2014-11-17", "dash": "dot"},
    {"date": "2015-08-11", "dash": "dot"},
])

_g1_data = {}
for g_key, g_label in [("Eichler Original", "eichler"), ("Erweitert", "extended")]:
    sub = sig_df[sig_df["gruppe"] == g_key].sort_values("mittwoch")
    has_yuan = sub["yuan_vorher"].notna() & sub["yuan_danach"].notna()
    sub_y = sub[has_yuan]
    _g1_data[g_label] = {
        "sig_x":   [_dstr(d) for d in sub["mittwoch"]],
        "sig_y":   [round(float(v), 4) for v in sub["signal"]],
        "sig_n":   [int(n) for n in sub["firmen"]],
        "yuan_x":  [_dstr(d) for d in sub_y["mittwoch"]],
        "yuan_y":  [round(float(-(r["yuan_danach"] / r["yuan_vorher"] - 1)), 5)
                    for _, r in sub_y.iterrows()],
    }

# Compute fixed y-axis range covering both groups
_all_sig = [v for d in _g1_data.values() for v in d["sig_y"]]
_all_yuan = [v for d in _g1_data.values() for v in d["yuan_y"]]
_sig_max = max(abs(min(_all_sig)), abs(max(_all_sig)))
_yuan_max = max(abs(min(_all_yuan)), abs(max(_all_yuan)))
_sig_range  = [round(-_sig_max  * 1.08, 2), round(_sig_max  * 1.08, 2)]
_yuan_range = [round(-_yuan_max * 1.12, 4), round(_yuan_max * 1.12, 4)]

(DOCS / "chart_6_voraus.html").write_text(f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Does the Discount Lead the Yuan?</title>
<script src="./plotly.min.js"></script>
<style>
body {{ margin: 0; background: #fff; font-family: Arial, sans-serif; }}
.chart-wrap {{ width: 100%; padding: 12px 8px; box-sizing: border-box; }}
h2 {{ font-size: 1.1rem; color: #222; margin: 0 0 4px 0; }}
.subtitle {{ font-size: 0.85rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
{TOGGLE_CSS}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>Does the Discount Lead the Yuan?</h2>
<p class="subtitle">The red line shows how the discount changed. The green line shows how the yuan developed one year later. If both move similarly, there may be a signal in the discount.</p>
<div class="toggle-group">
  <button class="toggle-btn active" id="btn-eichler" onclick="switchGroup('eichler')">Eichler original<span class="count">17 companies</span></button>
  <button class="toggle-btn" id="btn-extended" onclick="switchGroup('extended')">Extended<span class="count">190 companies</span></button>
</div>
<div id="chart"></div>
</div>
<script>
var DATA = {json.dumps(_g1_data)};
var EVENTS = {_events_shapes_js};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}', C_GRAY = '{C_GRAY}';
var SIG_RANGE = {_sig_range};
var YUAN_RANGE = {_yuan_range};

function makeShapes(xmin, xmax) {{
  var shapes = [];
  EVENTS.forEach(function(e) {{
    var dt = e.date;
    if (dt >= xmin && dt <= xmax) {{
      shapes.push({{type:'line', x0:dt, x1:dt, y0:0, y1:1,
        yref:'y domain', xref:'x',
        line:{{color:C_GRAY, width:1, dash:e.dash}}}});
    }}
  }});
  shapes.push({{type:'rect', x0:'2008-07-01', x1:'2010-06-01',
    y0:0, y1:1, yref:'y domain', xref:'x',
    fillcolor:'rgba(200,200,200,0.3)', line:{{width:0}}, layer:'below'}});
  return shapes;
}}

function makeTraces(g) {{
  var d = DATA[g];
  var t1 = {{
    x: d.sig_x, y: d.sig_y,
    mode: 'lines', name: 'Discount (12M change)',
    line: {{color: C_MIT, width: 1.5}},
    connectgaps: false,
    customdata: d.sig_n,
    hovertemplate: '%{{x}}: %{{y:.4f}} (%{{customdata}} companies)<extra>Discount</extra>'
  }};
  var t2 = {{
    x: d.yuan_x, y: d.yuan_y,
    mode: 'lines', name: 'Yuan after (12M change, pos.=stronger)',
    line: {{color: C_OHNE, width: 1.5}},
    connectgaps: false,
    hovertemplate: '%{{x}}: %{{y:.4f}}<extra>Yuan</extra>'
  }};
  return [t1, t2];
}}

var currentGroup = 'eichler';
var layout = {{
  height: {CHART_HEIGHT},
  margin: {{t: 20, b: 40, l: 60, r: 20}},
  legend: {{orientation: 'h', y: -0.12}},
  hovermode: 'x unified',
  paper_bgcolor: '#fff', plot_bgcolor: '#fff',
  yaxis: {{title: 'Change', range: SIG_RANGE}},
  shapes: makeShapes(DATA.eichler.sig_x[0], DATA.eichler.sig_x[DATA.eichler.sig_x.length-1])
}};

Plotly.newPlot('chart', makeTraces('eichler'), layout, {{responsive: true}});

function switchGroup(g) {{
  document.querySelectorAll('.toggle-btn').forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  currentGroup = g;
  var d = DATA[g];
  var newLayout = Object.assign({{}}, layout, {{
    shapes: makeShapes(d.sig_x[0], d.sig_x[d.sig_x.length-1])
  }});
  Plotly.react('chart', makeTraces(g), newLayout, {{responsive: true}});
  window.parent.postMessage({{iframeHeight: document.documentElement.scrollHeight}}, '*');
}}
</script>
<script>{POSTMESSAGE_JS}</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_6_voraus.html written")

# ── Chart 1 (Grafik 2) — Discount and Yuan since 2000 ─────────────────────────

print("Chart 1 (Grafik 2)...")

# Eichler average per iso_week (from existing disc_df)
_eo_wk = disc_all[disc_all["gruppe"] == "Eichler Original"].groupby("iso_week")
_eo_avg = _eo_wk.agg(n=("D", "count"), avg=("D", "mean")).reset_index()
_eo_avg["mittwoch"] = _eo_avg["iso_week"].apply(
    lambda w: pd.Timestamp(date_type.fromisocalendar(int(w[:4]), int(w[6:]), 3))
)
_eo_avg = _eo_avg.sort_values("mittwoch")

# Extended average per iso_week (min 10 firms)
_erw_wk = disc_all[disc_all["gruppe"] == "Erweitert"].groupby("iso_week")
_erw_avg = _erw_wk.agg(n=("D", "count"), avg=("D", "mean")).reset_index()
_erw_avg = _erw_avg[_erw_avg["n"] >= 10]
_erw_avg["mittwoch"] = _erw_avg["iso_week"].apply(
    lambda w: pd.Timestamp(date_type.fromisocalendar(int(w[:4]), int(w[6:]), 3))
)
_erw_avg = _erw_avg.sort_values("mittwoch")

# CNY weekly for the chart
cny_weekly_all = cny.resample("W-WED").last().dropna()
start_dt = _eo_avg["mittwoch"].min()
end_dt   = _eo_avg["mittwoch"].max()
cny_plot = cny_weekly_all.loc[start_dt:end_dt]

# Fixed y-axis for discount (both groups)
_disc_ymin = min(_eo_avg["avg"].min(), _erw_avg["avg"].min()) * 100
_disc_ymax = max(_eo_avg["avg"].max(), _erw_avg["avg"].max()) * 100
_disc_range = [round(_disc_ymin * 1.06, 0), round(_disc_ymax * 1.06 + 2, 0)]

_g2_eo = {
    "x":      [_dstr(d) for d in _eo_avg["mittwoch"]],
    "y":      [round(float(v) * 100, 2) for v in _eo_avg["avg"]],
    "counts": [int(n) for n in _eo_avg["n"]],
}
_g2_erw = {
    "x":      [_dstr(d) for d in _erw_avg["mittwoch"]],
    "y":      [round(float(v) * 100, 2) for v in _erw_avg["avg"]],
    "counts": [int(n) for n in _erw_avg["n"]],
}
_g2_cny = {
    "x": [_dstr(d) for d in cny_plot.index],
    "y": [round(float(v), 4) for v in cny_plot.values],
}

_shapes_g2 = []
for datestr, dash_style in [("2005-07-21", "dash"), ("2014-11-17", "dot"), ("2015-08-11", "dot")]:
    for row_idx in [1, 2]:
        _shapes_g2.append({
            "type": "line", "x0": datestr, "x1": datestr,
            "y0": 0, "y1": 1,
            "yref": "y domain" if row_idx == 1 else "y2 domain",
            "xref": "x",
            "line": {"color": C_GRAY, "width": 1, "dash": dash_style},
        })
for row_idx in [1, 2]:
    _shapes_g2.append({
        "type": "rect", "x0": "2008-07-01", "x1": "2010-06-01",
        "y0": 0, "y1": 1,
        "yref": "y domain" if row_idx == 1 else "y2 domain",
        "xref": "x",
        "fillcolor": "rgba(200,200,200,0.3)",
        "line": {"width": 0}, "layer": "below",
    })

(DOCS / "chart_1_abschlag_yuan.html").write_text(f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Discount and Yuan since 2000</title>
<script src="./plotly.min.js"></script>
<style>
body {{ margin: 0; background: #fff; font-family: Arial, sans-serif; }}
.chart-wrap {{ width: 100%; padding: 12px 8px; box-sizing: border-box; }}
h2 {{ font-size: 1.1rem; color: #222; margin: 0 0 4px 0; }}
.subtitle {{ font-size: 0.85rem; color: #555; margin-bottom: 6px; line-height: 1.4; }}
{TOGGLE_CSS}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>Discount and Yuan since 2000</h2>
<p class="subtitle">The discount shows how much cheaper H-shares in Hong Kong are compared to the same shares on the mainland. The yuan rate is shown inverted: higher means stronger.</p>
{EVENTS_LEGEND}
<div class="toggle-group">
  <button class="toggle-btn active" id="btn-eichler" onclick="switchGroup('eichler')">Eichler original<span class="count">17 companies</span></button>
  <button class="toggle-btn" id="btn-extended" onclick="switchGroup('extended')">Extended<span class="count">190 companies</span></button>
</div>
<div id="chart"></div>
</div>
<script>
var EO  = {json.dumps(_g2_eo)};
var ERW = {json.dumps(_g2_erw)};
var CNY = {json.dumps(_g2_cny)};
var SHAPES = {json.dumps(_shapes_g2)};
var DISC_RANGE = {_disc_range};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}';

var layout = {{
  height: {CHART_HEIGHT_DUAL},
  margin: {{t: 30, b: 40, l: 50, r: 20}},
  legend: {{orientation: 'h', y: -0.08}},
  hovermode: 'x unified',
  paper_bgcolor: '#fff', plot_bgcolor: '#fff',
  grid: {{rows: 2, columns: 1, subplots: [['xy'], ['xy2']]}},
  yaxis:  {{title: 'Discount (%)', range: DISC_RANGE, tickformat: '.0f'}},
  yaxis2: {{title: 'Yuan weaker →', autorange: 'reversed'}},
  xaxis:  {{anchor: 'y', domain: [0, 1]}},
  xaxis2: {{anchor: 'y2', domain: [0, 1], matches: 'x'}},
  shapes: SHAPES
}};

function makeTraces(data) {{
  return [
    {{
      x: data.x, y: data.y, xaxis: 'x', yaxis: 'y',
      mode: 'lines', name: 'Average',
      line: {{color: C_MIT, width: 1.5}},
      connectgaps: false,
      customdata: data.counts,
      hovertemplate: '%{{x}}: %{{y:.1f}}% (%{{customdata}} companies)<extra>Average</extra>'
    }},
    {{
      x: CNY.x, y: CNY.y, xaxis: 'x', yaxis: 'y2',
      mode: 'lines', name: 'USD/CNY',
      line: {{color: C_OHNE, width: 1.5}},
      hovertemplate: '%{{x}}: %{{y:.4f}}<extra>USD/CNY</extra>'
    }}
  ];
}}

Plotly.newPlot('chart', makeTraces(EO), layout, {{responsive: true}});

function switchGroup(g) {{
  document.querySelectorAll('.toggle-btn').forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  Plotly.react('chart', makeTraces(g === 'eichler' ? EO : ERW), layout, {{responsive: true}});
  window.parent.postMessage({{iframeHeight: document.documentElement.scrollHeight}}, '*');
}}
</script>
<script>{POSTMESSAGE_JS}</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_1_abschlag_yuan.html written")

# Control check: average last week
_eo_last  = _eo_avg.iloc[-1]
_erw_last = _erw_avg.iloc[-1]
print(f"  EO last week avg: {_eo_last['avg']*100:.1f}% (expect -53.3%)")
print(f"  ERW last week avg: {_erw_last['avg']*100:.1f}% (expect -42.6%)")

# ── Chart 2 (Grafik 3) — Discount by Share (searchable) ───────────────────────

print("Chart 2 (Grafik 3)...")

_disc_full_range = [
    round(min(_eo_avg["avg"].min(), _erw_avg["avg"].min()) * 100 * 1.05, 0),
    round(max(_eo_avg["avg"].max(), _erw_avg["avg"].max()) * 100 * 1.05 + 2, 0),
]

(DOCS / "chart_2_abschlag_je_aktie.html").write_text(f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Discount by Share</title>
<script src="./plotly.min.js"></script>
<script src="./data_discounts.js"></script>
<style>
body {{ margin: 0; background: #fff; font-family: Arial, sans-serif; }}
.chart-wrap {{ width: 100%; padding: 12px 8px; box-sizing: border-box; }}
h2 {{ font-size: 1.1rem; color: #222; margin: 0 0 4px 0; }}
.subtitle {{ font-size: 0.85rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
.search-row {{ position: relative; margin-bottom: 8px; }}
.search-input {{
  width: 100%; padding: 9px 12px; font-size: 0.9rem;
  border: 1.5px solid #ccc; border-radius: 4px;
  box-sizing: border-box; font-family: Arial, sans-serif;
}}
.search-input:focus {{ outline: none; border-color: #42645F; }}
.search-dropdown {{
  display: none; position: absolute; top: 100%; left: 0; right: 0; z-index: 100;
  background: #fff; border: 1px solid #ccc; border-top: none;
  border-radius: 0 0 4px 4px; max-height: 260px; overflow-y: auto;
}}
.search-dropdown.show {{ display: block; }}
.search-group-label {{
  padding: 4px 10px; font-size: 0.75rem; font-weight: bold;
  color: #888; background: #f5f5f5; border-top: 1px solid #eee;
}}
.search-item {{
  padding: 7px 12px; font-size: 0.85rem; cursor: pointer; color: #222;
}}
.search-item:hover {{ background: #f0f0f0; }}
.search-item .code {{ font-size: 0.75rem; color: #888; margin-left: 6px; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; min-height: 0; }}
.chip {{
  display: flex; align-items: center; gap: 5px;
  padding: 4px 10px; border-radius: 12px;
  font-size: 0.8rem; color: #fff;
}}
.chip-remove {{
  background: none; border: none; color: inherit;
  cursor: pointer; font-size: 1rem; padding: 0; line-height: 1;
}}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>Discount by Share</h2>
<p class="subtitle">Select a company to display its discount over time alongside the group average. Up to three companies can be compared simultaneously.</p>
<div class="search-row">
  <input class="search-input" id="search-input" type="text"
         placeholder="Choose a company (name or code)..."
         autocomplete="off"
         oninput="onSearch(this.value)"
         onfocus="onSearch(this.value)"
         onblur="setTimeout(hideDropdown, 200)">
  <div class="search-dropdown" id="search-dropdown"></div>
</div>
<div class="chips" id="chips"></div>
<div id="chart"></div>
</div>
<script>
var CHIP_COLORS = ['{C_MIT}', '#C05050', '#D98080'];
var C_BLACK = '{C_BLACK}';
var Y_RANGE = {_disc_full_range};

var selected = [];

// Add Tsingtao Brewery as default
var _defaultFirm = DISCOUNT_DATA.firms.find(function(f) {{ return f.h_code === '00168'; }});
if (_defaultFirm) selected.push({{firm: _defaultFirm, colorIdx: 0}});

function onSearch(q) {{
  q = q.trim().toLowerCase();
  if (!q) {{ hideDropdown(); return; }}
  var results = DISCOUNT_DATA.firms.filter(function(f) {{
    return f.name.toLowerCase().includes(q) ||
           (f.old_name && f.old_name.toLowerCase().includes(q)) ||
           f.h_code.includes(q) ||
           f.h_code.replace(/^0+/, '').includes(q);
  }}).slice(0, 12);
  if (!results.length) {{ hideDropdown(); return; }}
  var groups = {{'Eichler original': [], 'Extended': []}};
  results.forEach(function(f) {{ (groups[f.gruppe] || groups['Extended']).push(f); }});
  var html = '';
  ['Eichler original', 'Extended'].forEach(function(g) {{
    if (!groups[g].length) return;
    html += '<div class="search-group-label">' + g + '</div>';
    groups[g].forEach(function(f) {{
      var isSelected = selected.some(function(s) {{ return s.firm.h_code === f.h_code; }});
      html += '<div class="search-item' + (isSelected ? ' selected' : '') + '" ' +
              'onmousedown="addFirm(' + JSON.stringify(f.h_code) + ')">' +
              escHtml(f.display_name) +
              '<span class="code">' + f.h_code + '</span></div>';
    }});
  }});
  document.getElementById('search-dropdown').innerHTML = html;
  document.getElementById('search-dropdown').classList.add('show');
}}

function hideDropdown() {{
  document.getElementById('search-dropdown').classList.remove('show');
}}

function escHtml(s) {{
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}}

function addFirm(h_code) {{
  if (selected.length >= 3) return;
  var firm = DISCOUNT_DATA.firms.find(function(f) {{ return f.h_code === h_code; }});
  if (!firm) return;
  if (selected.some(function(s) {{ return s.firm.h_code === h_code; }})) return;
  var usedIdx = selected.map(function(s) {{ return s.colorIdx; }});
  var colorIdx = [0, 1, 2].find(function(i) {{ return !usedIdx.includes(i); }});
  selected.push({{firm: firm, colorIdx: colorIdx}});
  document.getElementById('search-input').value = '';
  hideDropdown();
  renderChips();
  renderChart();
}}

function removeFirm(h_code) {{
  selected = selected.filter(function(s) {{ return s.firm.h_code !== h_code; }});
  renderChips();
  renderChart();
}}

function renderChips() {{
  var html = '';
  selected.forEach(function(s) {{
    html += '<span class="chip" style="background:' + CHIP_COLORS[s.colorIdx] + '">' +
            escHtml(s.firm.display_name) +
            '<button class="chip-remove" onclick="removeFirm(' +
            JSON.stringify(s.firm.h_code) + ')">&#x2715;</button></span>';
  }});
  document.getElementById('chips').innerHTML = html;
}}

function renderChart() {{
  var traces = [];
  var groupsShown = {{}};
  selected.forEach(function(s) {{
    groupsShown[s.firm.gruppe] = true;
  }});
  Object.keys(groupsShown).forEach(function(g) {{
    var avg = DISCOUNT_DATA.averages[g === 'Eichler original' ? 'eichler' : 'extended'];
    traces.push({{
      x: avg.dates, y: avg.values.map(function(v) {{ return v * 100; }}),
      mode: 'lines', name: g + ' average',
      line: {{color: C_BLACK, width: 2}},
      connectgaps: false,
      customdata: avg.counts,
      hovertemplate: '%{{x}}: %{{y:.1f}}% (%{{customdata}} co.)<extra>' + g + ' avg</extra>'
    }});
  }});
  selected.forEach(function(s) {{
    traces.push({{
      x: s.firm.dates, y: s.firm.values.map(function(v) {{ return v * 100; }}),
      mode: 'lines', name: s.firm.display_name,
      line: {{color: CHIP_COLORS[s.colorIdx], width: 1.5}},
      connectgaps: false,
      hovertemplate: '%{{x}}: %{{y:.1f}}%<extra>' + escHtml(s.firm.display_name) + '</extra>'
    }});
  }});
  var layout = {{
    height: {CHART_HEIGHT},
    margin: {{t: 20, b: 40, l: 50, r: 20}},
    hovermode: 'x unified',
    paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    yaxis: {{title: 'Discount (%)', range: Y_RANGE, tickformat: '.0f'}},
    legend: {{orientation: 'h', y: -0.15}},
  }};
  Plotly.react('chart', traces, layout, {{responsive: true}});
  window.parent.postMessage({{iframeHeight: document.documentElement.scrollHeight}}, '*');
}}

renderChips();
renderChart();
</script>
<script>{POSTMESSAGE_JS}</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_2_abschlag_je_aktie.html written")

# ── Chart 3 (Grafik 4) — Replication vs. Eichler ──────────────────────────────

print("Chart 3 (Grafik 4)...")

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
fig3.add_hline(y=0.5, line_dash="dot", line_color=C_GRAY)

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

# ── Chart 4 (Grafik 5) — Forecast Accuracy (two toggles) ──────────────────────

print("Chart 4 (Grafik 5)...")

_p1_eo_mit  = [safe_float(p1_data.get(h, {}).get("B voll",  np.nan)) for h in HORIZON_LABELS]
_p1_eo_ohne = [safe_float(p1_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]
_p2_eo_mit  = [safe_float(p2_data.get(h, {}).get("B voll",  np.nan)) for h in HORIZON_LABELS]
_p2_eo_ohne = [safe_float(p2_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]

_g5_data = {
    "eichler": {
        "p1": {"mit": _p1_eo_mit,  "ohne": _p1_eo_ohne},
        "p2": {"mit": _p2_eo_mit,  "ohne": _p2_eo_ohne},
    },
    "extended": {
        "p1": {"mit": ERW_P1_B_MIT,  "ohne": ERW_P1_B_OHNE},
        "p2": {"mit": ERW_P2_B_MIT,  "ohne": ERW_P2_B_OHNE},
    },
}

(DOCS / "chart_4_p1p2.html").write_text(f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Forecast Accuracy: 2009 to Today (Version B)</title>
<script src="./plotly.min.js"></script>
<style>
body {{ margin: 0; background: #fff; font-family: Arial, sans-serif; }}
.chart-wrap {{ width: 100%; padding: 12px 8px; box-sizing: border-box; }}
h2 {{ font-size: 1.1rem; color: #222; margin: 0 0 4px 0; }}
.subtitle {{ font-size: 0.85rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
{TOGGLE_CSS}
.toggle-row {{ display: flex; gap: 4px; flex-wrap: wrap; }}
.toggle-label {{ font-size: 0.78rem; color: #888; align-self: center; margin-right: 4px; }}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>Forecast Accuracy: 2009 to Today (Version B)</h2>
<p class="subtitle">Version B uses only data that were available at the time of the forecast. This makes the test realistic.</p>
<div class="toggle-group" style="flex-direction:column; gap:6px; margin-bottom:12px;">
  <div class="toggle-row">
    <span class="toggle-label">Group:</span>
    <button class="toggle-btn active" id="btn-eichler" onclick="switchGroup('eichler')">Eichler original<span class="count">17 companies</span></button>
    <button class="toggle-btn" id="btn-extended" onclick="switchGroup('extended')">Extended<span class="count">190 companies</span></button>
  </div>
  <div class="toggle-row">
    <span class="toggle-label">Period:</span>
    <button class="toggle-btn active" id="btn-p1" onclick="switchPeriod('p1')">Period I (2009–2014)</button>
    <button class="toggle-btn" id="btn-p2" onclick="switchPeriod('p2')">Period II (2014–today)</button>
  </div>
</div>
<div id="chart"></div>
</div>
<script>
var DATA = {json.dumps(_g5_data)};
var XLABELS = {json.dumps(HORIZON_DISPLAY)};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}', C_GRAY = '{C_GRAY}';
var state = {{group: 'eichler', period: 'p1'}};

var layout = {{
  barmode: 'group',
  height: {CHART_HEIGHT},
  margin: {{t: 20, b: 40, l: 60, r: 20}},
  legend: {{orientation: 'h', y: -0.15}},
  paper_bgcolor: '#fff', plot_bgcolor: '#fff',
  yaxis: {{range: [0.35, 0.65], tickformat: '.0%', title: 'Hit rate'}}
}};

function makeTraces() {{
  var d = DATA[state.group][state.period];
  return [
    {{name: 'with stocks',    x: XLABELS, y: d.mit,  type: 'bar', marker: {{color: C_MIT}}}},
    {{name: 'without stocks', x: XLABELS, y: d.ohne, type: 'bar', marker: {{color: C_OHNE}}}}
  ];
}}

Plotly.newPlot('chart', makeTraces(), layout, {{responsive: true}});
// Add 50% reference line after render
Plotly.addTraces('chart', [{{
  x: [XLABELS[0], XLABELS[XLABELS.length-1]], y: [0.5, 0.5],
  mode: 'lines', showlegend: false,
  line: {{color: C_GRAY, dash: 'dot', width: 1}}
}}]);

function switchGroup(g) {{
  state.group = g;
  document.querySelectorAll('#btn-eichler, #btn-extended')
    .forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  Plotly.react('chart', makeTraces().concat([{{
    x: [XLABELS[0], XLABELS[XLABELS.length-1]], y: [0.5, 0.5],
    mode: 'lines', showlegend: false, line: {{color: C_GRAY, dash: 'dot', width: 1}}
  }}]), layout, {{responsive: true}});
  window.parent.postMessage({{iframeHeight: document.documentElement.scrollHeight}}, '*');
}}

function switchPeriod(p) {{
  state.period = p;
  document.querySelectorAll('#btn-p1, #btn-p2')
    .forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + p).classList.add('active');
  Plotly.react('chart', makeTraces().concat([{{
    x: [XLABELS[0], XLABELS[XLABELS.length-1]], y: [0.5, 0.5],
    mode: 'lines', showlegend: false, line: {{color: C_GRAY, dash: 'dot', width: 1}}
  }}]), layout, {{responsive: true}});
  window.parent.postMessage({{iframeHeight: document.documentElement.scrollHeight}}, '*');
}}
</script>
<script>{POSTMESSAGE_JS}</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_4_p1p2.html written")
print(f"  EO P2 1J mit={_p2_eo_mit[idx_1j]:.3f} ohne={_p2_eo_ohne[idx_1j]:.3f} (expect 0.478/0.489)")
print(f"  ERW P2 1J mit={ERW_P2_B_MIT[idx_1j]:.3f} ohne={ERW_P2_B_OHNE[idx_1j]:.3f} (expect 0.488/0.499)")

# ── Chart 5 (Grafik 6) — Each Share at One Year (toggle + search) ──────────────

print("Chart 5 (Grafik 6)...")

# Eichler Original data (unchanged)
fc_p2_1j = fc_df[(fc_df["period"] == "P2") &
                  (fc_df["horizon_weeks"] == 52) &
                  (fc_df["fassung"] == "B")].copy()

MIN_FORECASTS = 30
pair_stats = []
for pname, grp in fc_p2_1j.groupby("pair"):
    n = len(grp)
    if n >= 5:
        doc_full  = grp["sign_correct_full"].mean()
        doc_const = grp["sign_correct_const"].mean()
    else:
        doc_full = doc_const = np.nan
    pair_stats.append({"pair": pname, "doc_full": doc_full,
                        "doc_const": doc_const, "n": n})

eo_pair_df = pd.DataFrame(pair_stats).dropna(subset=["doc_full"])
eo_pair_df = eo_pair_df.sort_values("doc_full", ascending=True).reset_index(drop=True)

# Extended data
erw_p2_1j = tq_erw[(tq_erw["periode"] == "P2") &
                     (tq_erw["fassung"] == "B") &
                     (tq_erw["horizont_wochen"] == 52) &
                     (tq_erw["n_prognosen"] >= MIN_FORECASTS)].copy()
erw_p2_1j = erw_p2_1j.dropna(subset=["doc_full"])
erw_p2_1j = erw_p2_1j.sort_values("doc_full", ascending=True).reset_index(drop=True)

# x-axis range: accommodate both groups (Extended max ~61.9%)
x_range = [0.35, 0.70]

# Build Eichler traces data
def _eo_traces_data():
    rows = []
    for _, r in eo_pair_df.iterrows():
        rows.append({
            "name":      r["pair"],
            "doc_full":  round(float(r["doc_full"]),  3),
            "doc_const": round(float(r["doc_const"]), 3),
            "n":         int(r["n"]),
            "small":     r["n"] < MIN_FORECASTS,
        })
    return rows

_eo_data = _eo_traces_data()

# Build Extended traces data
def _erw_traces_data():
    rows = []
    for _, r in erw_p2_1j.iterrows():
        nm = name_map.get(str(r["h_code"]).zfill(5), r["name"])
        rows.append({
            "h_code":    str(r["h_code"]).zfill(5),
            "name":      nm,
            "doc_full":  round(float(r["doc_full"]),  3),
            "doc_const": round(float(r["doc_const"]) if pd.notna(r["doc_const"]) else 0, 3),
            "n":         int(r["n_prognosen"]),
        })
    return rows

_erw_data = _erw_traces_data()

_eo_json  = json.dumps(_eo_data)
_erw_json = json.dumps(_erw_data)

(DOCS / "chart_5_je_aktie.html").write_text(f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Each Share at One Year (since Stock Connect 2014)</title>
<script src="./plotly.min.js"></script>
<style>
body {{ margin: 0; background: #fff; font-family: Arial, sans-serif; }}
.chart-wrap {{ width: 100%; padding: 12px 8px; box-sizing: border-box; }}
h2 {{ font-size: 1.1rem; color: #222; margin: 0 0 4px 0; }}
.subtitle {{ font-size: 0.85rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
{TOGGLE_CSS}
.search-row {{ margin-bottom: 8px; }}
.search-input {{
  width: 260px; max-width: 100%; padding: 7px 11px; font-size: 0.85rem;
  border: 1.5px solid #ccc; border-radius: 4px;
  box-sizing: border-box; font-family: Arial, sans-serif;
}}
.search-input:focus {{ outline: none; border-color: #42645F; }}
.note {{ font-size: 0.8rem; color: #666; margin-bottom: 4px; }}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>Each Share at One Year (since Stock Connect 2014)</h2>
<p class="subtitle">Each dot shows how often the model correctly predicted the yuan's direction.</p>
<div class="toggle-group">
  <button class="toggle-btn active" id="btn-eichler" onclick="switchGroup('eichler')">Eichler original<span class="count">17 companies</span></button>
  <button class="toggle-btn" id="btn-extended" onclick="switchGroup('extended')">Extended<span class="count">190 companies</span></button>
</div>
<div id="note-eichler" class="note">No dot exceeds 50 percent.</div>
<div id="note-extended" class="note" style="display:none">45 of 129 companies exceed 50 percent.</div>
<div id="search-row-extended" class="search-row" style="display:none">
  <input class="search-input" id="search-extended" type="text"
         placeholder="Search company..."
         oninput="highlightFirm(this.value)">
</div>
<div id="chart"></div>
</div>
<script>
var EO_DATA  = {_eo_json};
var ERW_DATA = {_erw_json};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}', C_GRAY = '{C_GRAY}';
var X_RANGE = {x_range};
var currentGroup = 'eichler';
var highlightCode = null;

function makeEichlerTraces() {{
  var names = EO_DATA.map(function(r) {{ return r.name; }});
  var full  = EO_DATA.map(function(r) {{ return r.doc_full; }});
  var konst = EO_DATA.map(function(r) {{ return r.doc_const; }});
  var lines = EO_DATA.map(function(r) {{
    return {{type:'scatter', mode:'lines',
      x:[r.doc_const, r.doc_full], y:[r.name, r.name],
      line:{{color:C_GRAY, width:1}}, showlegend:false, hoverinfo:'skip'}};
  }});
  var mitTr = {{
    x: full, y: names, mode: 'markers', name: 'with stocks',
    marker: {{color: C_MIT, size: 10, symbol: 'circle'}},
    hovertemplate: '%{{y}}: %{{x:.3f}}<extra>with stocks</extra>'
  }};
  var ohneTr = {{
    x: konst, y: names, mode: 'markers', name: 'without stocks',
    marker: {{color: C_OHNE, size: 10, symbol: 'diamond'}},
    hovertemplate: '%{{y}}: %{{x:.3f}}<extra>without stocks</extra>'
  }};
  return lines.concat([mitTr, ohneTr]);
}}

function makeExtendedTraces(hlCode) {{
  var colors_full  = ERW_DATA.map(function(r) {{
    return (hlCode && r.h_code === hlCode) ? '#FFD700' : C_MIT;
  }});
  var sizes_full = ERW_DATA.map(function(r) {{
    return (hlCode && r.h_code === hlCode) ? 14 : 7;
  }});
  var colors_konst = ERW_DATA.map(function(r) {{
    return (hlCode && r.h_code === hlCode) ? '#FFD700' : C_OHNE;
  }});
  var custom = ERW_DATA.map(function(r) {{ return r.name + ' (' + r.h_code + '), n=' + r.n; }});
  var mitTr = {{
    x: ERW_DATA.map(function(r) {{ return r.doc_full; }}),
    y: ERW_DATA.map(function(_, i) {{ return i; }}),
    mode: 'markers', name: 'with stocks',
    marker: {{color: colors_full, size: sizes_full, symbol: 'circle'}},
    customdata: custom,
    hovertemplate: '%{{customdata}}: %{{x:.3f}}<extra>with stocks</extra>'
  }};
  var ohneTr = {{
    x: ERW_DATA.map(function(r) {{ return r.doc_const; }}),
    y: ERW_DATA.map(function(_, i) {{ return i; }}),
    mode: 'markers', name: 'without stocks',
    marker: {{color: colors_konst, size: 5, symbol: 'diamond'}},
    customdata: custom,
    hovertemplate: '%{{customdata}}: %{{x:.3f}}<extra>without stocks</extra>'
  }};
  return [mitTr, ohneTr];
}}

function makeLayout(group) {{
  if (group === 'eichler') {{
    return {{
      height: Math.max({CHART_HEIGHT}, 60 * EO_DATA.length + 80),
      margin: {{t: 20, b: 40, l: 200, r: 40}},
      legend: {{orientation: 'h', y: -0.08}},
      paper_bgcolor: '#fff', plot_bgcolor: '#fff',
      xaxis: {{range: X_RANGE, tickformat: '.0%', title: 'Hit rate'}},
      yaxis: {{title: ''}},
      shapes: [{{type:'line', x0:0.5, x1:0.5, y0:0, y1:1,
                 yref:'paper', xref:'x', line:{{color:C_GRAY, dash:'dot', width:1}}}}]
    }};
  }} else {{
    return {{
      height: {CHART_HEIGHT},
      margin: {{t: 20, b: 40, l: 50, r: 40}},
      legend: {{orientation: 'h', y: -0.12}},
      paper_bgcolor: '#fff', plot_bgcolor: '#fff',
      xaxis: {{range: X_RANGE, tickformat: '.0%', title: 'Hit rate'}},
      yaxis: {{title: 'rank (sorted by hit rate)', showticklabels: false}},
      shapes: [{{type:'line', x0:0.5, x1:0.5, y0:0, y1:1,
                 yref:'paper', xref:'x', line:{{color:C_GRAY, dash:'dot', width:1}}}}]
    }};
  }}
}}

Plotly.newPlot('chart', makeEichlerTraces(), makeLayout('eichler'), {{responsive: true}});

function switchGroup(g) {{
  currentGroup = g;
  highlightCode = null;
  document.querySelectorAll('.toggle-btn').forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  document.getElementById('note-eichler').style.display = g === 'eichler' ? '' : 'none';
  document.getElementById('note-extended').style.display = g === 'extended' ? '' : 'none';
  document.getElementById('search-row-extended').style.display = g === 'extended' ? '' : 'none';
  if (g === 'extended') document.getElementById('search-extended').value = '';
  var traces = g === 'eichler' ? makeEichlerTraces() : makeExtendedTraces(null);
  Plotly.react('chart', traces, makeLayout(g), {{responsive: true}});
  window.parent.postMessage({{iframeHeight: document.documentElement.scrollHeight}}, '*');
}}

function highlightFirm(q) {{
  q = q.trim().toLowerCase();
  if (!q) {{
    highlightCode = null;
  }} else {{
    var match = ERW_DATA.find(function(r) {{
      return r.name.toLowerCase().includes(q) ||
             r.h_code.includes(q) ||
             r.h_code.replace(/^0+/, '').includes(q);
    }});
    highlightCode = match ? match.h_code : null;
  }}
  Plotly.react('chart', makeExtendedTraces(highlightCode), makeLayout('extended'), {{responsive: true}});
}}
</script>
<script>{POSTMESSAGE_JS}</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_5_je_aktie.html written")
print(f"  EO max doc: {eo_pair_df['doc_full'].max():.3f} (expect ~0.498)")
print(f"  ERW n_firms: {len(erw_p2_1j)} (expect 129), max: {erw_p2_1j['doc_full'].max():.3f} (expect 0.619)")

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
     "Select a company to display its discount over time alongside the group average. "
     "Up to three companies can be compared simultaneously."),
    ("chart_3_nachbau_eichler.html", "Replication vs. Eichler",
     "How often did the model get the direction right? 50 percent would be pure chance. "
     "'Constant only' means: without the stock signal."),
    ("chart_4_p1p2.html", "Forecast Accuracy: 2009 to Today (Version B)",
     "Version B uses only data that were available at the time of the forecast. "
     "This makes the test realistic."),
    ("chart_5_je_aktie.html", "Each Share at One Year (since Stock Connect 2014)",
     "Each dot shows how often the model correctly predicted the yuan's direction."),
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
  <div class="datenstand">Data as of: {last_date.strftime("%d %B %Y")} | 17 share pairs (Eichler) + 190 (extended)</div>
  <div class="fazit">{fazit_text}</div>
  {EVENTS_LEGEND}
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

# ── Kontrollwerte ──────────────────────────────────────────────────────────────

print("\n=== Kontrollwerte ===")

_sig_check = sig_df[sig_df["mittwoch"] == pd.Timestamp("2026-12-23")]
for g_key, g_label, expected in [
    ("Eichler Original", "Eichler", -0.1134),
    ("Erweitert", "Extended",      -0.0952),
]:
    row = _sig_check[_sig_check["gruppe"] == g_key]
    if not row.empty:
        val = row["signal"].values[0]
        ok  = abs(val - expected) < 0.001
        print(f"  Grafik 1 Signal 2026-12-23 {g_label}: {val:.4f} ({'OK' if ok else 'ABWEICHUNG — erwartet ' + str(expected)})")

for g_key, g_label, expected in [
    ("Eichler Original", "Eichler",  "2001-01-03"),
    ("Erweitert",        "Extended", "2006-05-10"),
]:
    first = sig_df[sig_df["gruppe"] == g_key]["mittwoch"].min()
    ok    = first == pd.Timestamp(expected)
    print(f"  Grafik 1 Erste Woche {g_label}: {_dstr(first)} ({'OK' if ok else 'ABWEICHUNG — erwartet ' + expected})")

for g_label, last_val, expected in [
    ("EO",  float(_eo_avg.iloc[-1]["avg"]) * 100,  -53.3),
    ("ERW", float(_erw_avg.iloc[-1]["avg"]) * 100, -42.6),
]:
    ok = abs(last_val - expected) < 0.05
    print(f"  Grafik 2 Avg letzte Woche {g_label}: {last_val:.1f}% ({'OK' if ok else 'ABWEICHUNG — erwartet ' + str(expected)})")

for label, val, expected in [
    ("EO P2 1J mit",   _p2_eo_mit[idx_1j],   0.478),
    ("EO P2 1J ohne",  _p2_eo_ohne[idx_1j],  0.489),
    ("ERW P2 1J mit",  ERW_P2_B_MIT[idx_1j],  0.488),
    ("ERW P2 1J ohne", ERW_P2_B_OHNE[idx_1j], 0.499),
]:
    ok = abs(val - expected) < 0.001
    print(f"  Grafik 5 {label}: {val:.3f} ({'OK' if ok else 'ABWEICHUNG — erwartet ' + str(expected)})")

eo_max  = float(eo_pair_df["doc_full"].max())
erw_max = float(erw_p2_1j["doc_full"].max())
print(f"  Grafik 6 Eichler n={len(eo_pair_df)} (erwartet 17), max={eo_max:.3f} (erwartet 0.498): {'OK' if len(eo_pair_df)==17 and abs(eo_max-0.498)<0.001 else 'ABWEICHUNG'}")
print(f"  Grafik 6 Extended n={len(erw_p2_1j)} (erwartet 129), max={erw_max:.3f} (erwartet 0.619): {'OK' if len(erw_p2_1j)==129 and abs(erw_max-0.619)<0.001 else 'ABWEICHUNG'}")

# ── Final file check ───────────────────────────────────────────────────────────

print("\n=== Files ===")
for fname in ["index.html", "data_discounts.js",
              "chart_1_abschlag_yuan.html", "chart_2_abschlag_je_aktie.html",
              "chart_3_nachbau_eichler.html", "chart_4_p1p2.html",
              "chart_5_je_aktie.html", "chart_6_voraus.html"]:
    p = DOCS / fname
    if p.exists():
        print(f"  {fname}: {p.stat().st_size // 1024} KB")
    else:
        print(f"  {fname}: MISSING")

print("\nDone.")
