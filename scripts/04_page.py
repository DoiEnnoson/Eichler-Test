"""
04_page.py  —  Generate website from Eichler-Test results

Reads all data from CSVs and MD files.
Produces docs/ with index.html and one HTML file per chart.
Plotly interactive: zoom, hover, lines toggleable.
"""

import json
import re
import subprocess
from datetime import date as date_type, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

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
C_GRAY  = "#888888"
C_BLACK = "#222222"

PLOTLY_JS_LOCAL   = "./plotly.min.js"
CHART_HEIGHT      = 520
CHART_HEIGHT_DUAL = 700
_VERSION = datetime.now().strftime("%Y%m%d%H%M%S")

# ── Extended regression results (from 08_regression_erweitert.py) ─────────────
ERW_P1_B_MIT  = [0.498, 0.465, 0.463, 0.458, 0.479, 0.456]
ERW_P1_B_OHNE = [0.437, 0.425, 0.450, 0.462, 0.501, 0.422]
ERW_P2_B_MIT  = [0.504, 0.491, 0.495, 0.488, 0.489, 0.515]
ERW_P2_B_OHNE = [0.500, 0.487, 0.510, 0.499, 0.493, 0.514]

SECTOR_ORDER = [
    "Financials", "Energy & materials", "Industrials, construction & real estate",
    "Transport & utilities", "Consumer & autos", "Health care", "Technology & telecom",
]
ORIENT_ORDER = [
    "Export-oriented (30%+ of revenue abroad)", "Mixed (10-30%)", "Domestic (under 10%)",
]


# ── JSON encoder: converts numpy scalars to Python types ─────────────────────
class NPEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


def jdumps(obj):
    return json.dumps(obj, cls=NPEncoder)


# ── Toggle CSS ────────────────────────────────────────────────────────────────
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

SELECT_CSS = """
.firm-select {
  width: 100%;
  max-width: 520px;
  padding: 9px 10px;
  font-size: 0.88rem;
  border: 1.5px solid #ccc;
  border-radius: 4px;
  font-family: monospace;
  box-sizing: border-box;
  margin-bottom: 8px;
  background: #fff;
}
.firm-select:focus { outline: none; border-color: #42645F; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.chip {
  display: flex; align-items: center; gap: 5px;
  padding: 4px 10px; border-radius: 12px;
  font-size: 0.8rem; color: #fff;
}
.chip-remove {
  background: none; border: none; color: inherit;
  cursor: pointer; font-size: 1rem; padding: 0; line-height: 1;
}
"""

# ── Height-reporting helper (embedded in each frame) ─────────────────────────
# Charts with toggles call sendH() directly; this is the fallback for static charts.
SEND_HEIGHT_JS = """
function sendH() {
  var h = document.body.scrollHeight || 500;
  window.parent.postMessage({iframeHeight: h}, '*');
}
window.addEventListener('load', function() {
  setTimeout(sendH, 120);
  var el = document.getElementById('chart');
  if (el && el.on) {
    el.on('plotly_afterplot', function() { setTimeout(sendH, 60); });
  }
});
"""

# ── Static page template ──────────────────────────────────────────────────────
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
{extra}{js}
</div>
<script>{send_height_js}</script>
</body>
</html>
"""

INDEX_CARD = """\
<div class="card">
<div class="iframe-wrap">
<iframe src="{src}?v={version}" title="{heading}" loading="lazy" onload="resizeIframe(this)"></iframe>
</div>
<a href="{src}?v={version}" target="_blank" class="open-link">Open full size ↗</a>
</div>
"""


def fig_to_js(fig):
    return fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="chart",
        config={"responsive": True},
    )


def write_chart(filename, title, heading, subtitle, fig, extra=""):
    js_block = fig_to_js(fig)
    html = STANDALONE_TEMPLATE.format(
        title=title,
        plotly_script=PLOTLY_SCRIPT,
        heading=heading,
        subtitle=subtitle,
        extra=extra,
        js=js_block,
        send_height_js=SEND_HEIGHT_JS,
    )
    (DOCS / filename).write_text(html, encoding="utf-8")
    print(f"  {filename} written")


def _dstr(ts):
    return ts.strftime("%Y-%m-%d") if pd.notna(ts) else None


# ── Markdown parsers ──────────────────────────────────────────────────────────

def parse_md_table(filepath, section_header):
    text = Path(filepath).read_text(encoding="utf-8")
    pat = re.compile(
        rf"##\s+{re.escape(section_header)}\s*\n(.*?)(?=\n##|\Z)", re.DOTALL
    )
    m = pat.search(text)
    if not m:
        return []
    block = m.group(1)
    lines = [l.strip() for l in block.strip().split("\n") if l.strip().startswith("|")]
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


def safe_float(s, default=np.nan):
    try:
        return float(str(s).replace("—", "").strip())
    except Exception:
        return default


# ── Load data ──────────────────────────────────────────────────────────────────

print("Loading data...")

disc_df = pd.read_csv(PROCESSED / "discounts.csv", index_col=0, parse_dates=True)
disc_df.index = pd.to_datetime(disc_df.index).tz_localize(None)
last_date = disc_df.index.max()

cny_raw = pd.read_csv(RAW / "fred_cny_usd.csv")
cny_raw.columns = ["date", "rate"]
cny_raw["date"] = pd.to_datetime(cny_raw["date"])
cny_raw = cny_raw.set_index("date")
cny_raw.index = cny_raw.index.tz_localize(None)
cny_s = cny_raw["rate"].replace(".", np.nan).dropna().astype(float)
all_days = pd.date_range(cny_s.index.min(), cny_s.index.max(), freq="D")
cny = cny_s.reindex(all_days).ffill(limit=5)

fc_df = pd.read_csv(PROCESSED / "forecasts_p1p2.csv",
                    parse_dates=["forecast_date", "target_date"])

ergebnis_path  = REPORTS / "ERGEBNIS_BIS_HEUTE.md"
kontrolle_path = REPORTS / "KONTROLLE_EICHLER.md"

p1_data  = parse_ergebnis_period(ergebnis_path, "Periode I: März 2009 bis November 2014")
p2_data  = parse_ergebnis_period(ergebnis_path, "Periode II: November 2014 bis Dezember 2026")
ctrl_data = parse_kontrolle_table(kontrolle_path)

HORIZON_LABELS  = ["1 Monat", "2 Monate", "6 Monate", "1 Jahr", "2 Jahre", "5 Jahre"]
HORIZON_DISPLAY = ["1 month", "2 months", "6 months", "1 year", "2 years", "5 years"]

peg_rate = float(cny[cny.index < "2005-07-21"].iloc[-1])

disc_all = pd.read_csv(PROCESSED / "discounts_all.csv", dtype={"h_code": str})
disc_all["date"] = pd.to_datetime(disc_all["date"])

sig_df = pd.read_csv(PROCESSED / "signal_wochen.csv")
sig_df["mittwoch"] = pd.to_datetime(sig_df["mittwoch"])

pairs_all = pd.read_csv(ROOT / "config" / "pairs_all.csv", dtype=str)
pairs_all["h_code"] = pairs_all["H-Nummer"].str.zfill(5)
gruppe_map = dict(zip(pairs_all["h_code"], pairs_all["Gruppe"]))
name_map   = dict(zip(pairs_all["h_code"], pairs_all["Name"]))
disc_all["gruppe"] = disc_all["h_code"].map(gruppe_map)

_BRANCHE_DE_EN = {
    "Finanzen":                        "Financials",
    "Energie und Rohstoffe":           "Energy & materials",
    "Industrie, Bau und Immobilien":   "Industrials, construction & real estate",
    "Verkehr und Versorger":           "Transport & utilities",
    "Konsum und Autos":                "Consumer & autos",
    "Gesundheit":                      "Health care",
    "Technologie und Telekom":         "Technology & telecom",
}
_AUSRICHTUNG_DE_EN = {
    "Exportorientiert": "Export-oriented (30%+ of revenue abroad)",
    "Gemischt":         "Mixed (10-30%)",
    "Binnenmarkt":      "Domestic (under 10%)",
}
_branche_map    = {r["h_code"]: _BRANCHE_DE_EN[str(r.get("Branche",     "")).strip()]
                   for _, r in pairs_all.iterrows()
                   if str(r.get("Branche",     "")).strip() in _BRANCHE_DE_EN}
_ausrichtung_map = {r["h_code"]: _AUSRICHTUNG_DE_EN[str(r.get("Ausrichtung", "")).strip()]
                    for _, r in pairs_all.iterrows()
                    if str(r.get("Ausrichtung", "")).strip() in _AUSRICHTUNG_DE_EN}
disc_all["branche_en"]     = disc_all["h_code"].map(_branche_map)
disc_all["ausrichtung_en"] = disc_all["h_code"].map(_ausrichtung_map)

pairs_old = pd.read_csv(ROOT / "config" / "pairs.csv", dtype=str)
pairs_old["h_code"] = pairs_old["h_ticker"].str.replace(r"\.HK$", "", regex=True).str.zfill(5)
old_name_map = {}
for _, r in pairs_old.iterrows():
    new_name = name_map.get(r["h_code"], "")
    old = str(r.get("name_eichler", "")).strip()
    if old and new_name and old.lower() not in new_name.lower():
        old_name_map[r["h_code"]] = old

tq_erw = pd.read_csv(PROCESSED / "trefferquoten_erweitert.csv")

with open(ROOT / "config" / "cache" / "cninfo_cache.json", encoding="utf-8") as f:
    cninfo_raw = json.load(f)
_a_to_cn = {str(v["A股代码"]).strip(): str(v.get("A股简称", "")).strip()
            for v in cninfo_raw.values() if isinstance(v, dict)}
chinese_names = {}
for _, r in pairs_all.iterrows():
    cn = _a_to_cn.get(str(r["A-Nummer"]).strip(), "")
    chinese_names[r["h_code"]] = cn

print("OK\n")

# ── Compute averages per group ────────────────────────────────────────────────

def iso_week_to_wed(w):
    return pd.Timestamp(date_type.fromisocalendar(int(w[:4]), int(w[6:]), 3))

_eo_wk = disc_all[disc_all["gruppe"] == "Eichler Original"].groupby("iso_week")
_eo_avg = _eo_wk.agg(n=("D", "count"), avg=("D", "mean")).reset_index()
_eo_avg["mittwoch"] = _eo_avg["iso_week"].apply(iso_week_to_wed)
_eo_avg = _eo_avg.sort_values("mittwoch")

_erw_wk = disc_all[disc_all["gruppe"] == "Erweitert"].groupby("iso_week")
_erw_avg_full = _erw_wk.agg(n=("D", "count"), avg=("D", "mean")).reset_index()
_erw_avg = _erw_avg_full[_erw_avg_full["n"] >= 10].copy()
_erw_avg["mittwoch"] = _erw_avg["iso_week"].apply(iso_week_to_wed)
_erw_avg = _erw_avg.sort_values("mittwoch")

def _group_avg(col_name, labels):
    result = {}
    for label in labels:
        sub = disc_all[disc_all[col_name] == label].groupby("iso_week")
        agg = sub.agg(n=("D", "count"), avg=("D", "mean")).reset_index()
        agg = agg[agg["n"] >= 5].copy()
        agg["mittwoch"] = agg["iso_week"].apply(iso_week_to_wed)
        agg = agg.sort_values("mittwoch")
        result[label] = {
            "dates":  [_dstr(d) for d in agg["mittwoch"]],
            "values": [round(float(v), 3) for v in agg["avg"]],
            "counts": [int(n) for n in agg["n"]],
        }
    return result

_sector_data = _group_avg("branche_en", SECTOR_ORDER)
_orient_data = _group_avg("ausrichtung_en", ORIENT_ORDER)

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
for g_key, g_label, wk_df in [
    ("Eichler Original", "eichler", _eo_avg),
    ("Erweitert",        "extended", _erw_avg),
]:
    _avgs_js[g_label] = {
        "dates":  [_dstr(d) for d in wk_df["mittwoch"]],
        "values": [round(float(v), 3) for v in wk_df["avg"]],
        "counts": [int(n) for n in wk_df["n"]],
    }

(DOCS / "data_discounts.js").write_text(
    "// Discount data for all A/H share pairs — generated by 04_page.py\n"
    f"var DISCOUNT_DATA = {jdumps({'firms': _firms_js, 'averages': _avgs_js, 'sectors': _sector_data, 'orientation': _orient_data})};\n",
    encoding="utf-8",
)
print(f"  data_discounts.js written ({len(_firms_js)} firms)")


# ── Build select HTML helpers ──────────────────────────────────────────────────

def _opt(h_code, disp_name, cn, gruppe_val, selected=False):
    text = f"{h_code}  {disp_name}"
    if cn:
        text += f"  {cn}"
    sel = " selected" if selected else ""
    return f'    <option value="{h_code}" data-gruppe="{gruppe_val}"{sel}>{text}</option>\n'


def build_firm_select(select_id, firms, default_hcode=""):
    """firms: list of dicts with keys h_code, display_name, gruppe ('Eichler original'/'Extended')"""
    eichler = sorted([f for f in firms if f["gruppe"] == "Eichler original"],
                     key=lambda x: x["display_name"].lower())
    extended = sorted([f for f in firms if f["gruppe"] == "Extended"],
                      key=lambda x: x["display_name"].lower())
    lines = [f'<select id="{select_id}" class="firm-select">\n',
             '  <option value="">Choose a company</option>\n']
    lines.append('  <optgroup label="Eichler original">\n')
    for f in eichler:
        cn = chinese_names.get(f["h_code"], "")
        lines.append(_opt(f["h_code"], f["display_name"], cn, "eichler",
                          selected=(f["h_code"] == default_hcode)))
    lines.append('  </optgroup>\n')
    lines.append('  <optgroup label="Extended">\n')
    for f in extended:
        cn = chinese_names.get(f["h_code"], "")
        lines.append(_opt(f["h_code"], f["display_name"], cn, "extended",
                          selected=(f["h_code"] == default_hcode)))
    lines.append('  </optgroup>\n')
    lines.append('</select>\n')
    return "".join(lines)


# ── Chart 6 (Grafik 1) — Does the Discount Lead the Yuan? ─────────────────────

print("Chart 6 (Grafik 1)...")

_g1_data = {}
_SHIFT = pd.Timedelta(days=364)
for g_key, g_label in [("Eichler Original", "eichler"), ("Erweitert", "extended")]:
    sub = sig_df[sig_df["gruppe"] == g_key].sort_values("mittwoch")
    has_yuan = sub["yuan_vorher"].notna() & sub["yuan_danach"].notna()
    sub_y = sub[has_yuan]
    _yuan_x_shifted = [_dstr(d + _SHIFT) for d in sub_y["mittwoch"]]
    _g1_data[g_label] = {
        "sig_x":      [_dstr(d + _SHIFT) for d in sub["mittwoch"]],
        "sig_x_orig": [_dstr(d) for d in sub["mittwoch"]],
        "sig_y":      [round(float(v), 4) for v in sub["signal"]],
        "sig_n":      [int(n) for n in sub["firmen"]],
        "yuan_x":     _yuan_x_shifted,
        "yuan_y":     [round(float(-(r["yuan_danach"] / r["yuan_vorher"] - 1)), 5)
                       for _, r in sub_y.iterrows()],
        "yuan_x_last": _yuan_x_shifted[-1] if _yuan_x_shifted else None,
    }

# Fixed y-axis range covering both groups
_all_sig  = [v for d in _g1_data.values() for v in d["sig_y"] if v == v]
_all_yuan = [v for d in _g1_data.values() for v in d["yuan_y"] if v == v]
_sig_abs  = max(abs(min(_all_sig)), abs(max(_all_sig)))
_yuan_abs = max(abs(min(_all_yuan)), abs(max(_all_yuan)))
_sig_range  = [float(round(-_sig_abs  * 1.10, 3)), float(round(_sig_abs  * 1.10, 3))]
_yuan_range = [float(round(-_yuan_abs * 1.12, 4)), float(round(_yuan_abs * 1.12, 4))]

# Fixed x-axis range: signal dates shifted 364 days forward
_g1_xrange = ["2002-01-02", "2027-12-22"]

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
<p class="subtitle">The red line shows how the discount changed one year earlier. The green line shows how the yuan changed over the past 12 months. If both move similarly, there may be a signal in the discount. The dashed part shows where the signal points for the coming year.</p>
<div class="toggle-group">
  <button class="toggle-btn active" id="btn-eichler" onclick="switchGroup('eichler')">Eichler original<span class="count">17 companies</span></button>
  <button class="toggle-btn" id="btn-extended" onclick="switchGroup('extended')">Extended<span class="count">190 companies</span></button>
</div>
<div id="chart"></div>
</div>
<script>
var DATA = {jdumps(_g1_data)};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}', C_GRAY = '{C_GRAY}';
var SIG_RANGE = {jdumps(_sig_range)};
var YUAN_RANGE = {jdumps(_yuan_range)};
var X_RANGE = {jdumps(_g1_xrange)};

function sendH() {{
  var h = document.body.scrollHeight || 500;
  window.parent.postMessage({{iframeHeight: h}}, '*');
}}

var SHAPES = [
  {{type:'line', x0:'2005-07-21', x1:'2005-07-21', y0:0, y1:1, yref:'paper', xref:'x',
    line:{{color:C_GRAY, width:1, dash:'dash'}}}},
  {{type:'line', x0:'2014-11-17', x1:'2014-11-17', y0:0, y1:1, yref:'paper', xref:'x',
    line:{{color:C_GRAY, width:1, dash:'dot'}}}},
  {{type:'line', x0:'2015-08-11', x1:'2015-08-11', y0:0, y1:1, yref:'paper', xref:'x',
    line:{{color:C_GRAY, width:1, dash:'dot'}}}},
  {{type:'rect', x0:'2008-07-01', x1:'2010-06-01', y0:0, y1:1, yref:'paper', xref:'x',
    fillcolor:'rgba(200,200,200,0.3)', line:{{width:0}}, layer:'below'}}
];

function makeTraces(g) {{
  var d = DATA[g];
  var split = d.yuan_x_last;
  var sx = [], sy = [], so = [], sn = [];
  var dx = [], dy = [], do_ = [], dn = [];
  for (var i = 0; i < d.sig_x.length; i++) {{
    if (d.sig_x[i] <= split) {{ sx.push(d.sig_x[i]); sy.push(d.sig_y[i]); so.push(d.sig_x_orig[i]); sn.push(d.sig_n[i]); }}
    if (d.sig_x[i] >= split) {{ dx.push(d.sig_x[i]); dy.push(d.sig_y[i]); do_.push(d.sig_x_orig[i]); dn.push(d.sig_n[i]); }}
  }}
  var tplS = '%{{x}}: %{{y:.4f}}<br>Signal date: %{{customdata[0]}}<br>Companies: %{{customdata[1]}}<extra>Discount</extra>';
  return [
    {{
      x: sx, y: sy,
      mode: 'lines', name: 'Discount (12M change)',
      line: {{color: C_MIT, width: 1.5, dash: 'solid'}},
      connectgaps: false,
      customdata: so.map(function(o, i) {{ return [o, sn[i]]; }}),
      hovertemplate: tplS
    }},
    {{
      x: dx, y: dy,
      mode: 'lines', showlegend: false,
      line: {{color: C_MIT, width: 1.5, dash: 'dash'}},
      connectgaps: false,
      customdata: do_.map(function(o, i) {{ return [o, dn[i]]; }}),
      hovertemplate: tplS
    }},
    {{
      x: d.yuan_x, y: d.yuan_y,
      mode: 'lines', name: 'Yuan (12M change, pos.=stronger)',
      line: {{color: C_OHNE, width: 1.5}},
      connectgaps: false,
      hovertemplate: '%{{x}}: %{{y:.4f}}<extra>Yuan</extra>'
    }}
  ];
}}

var layout = {{
  height: {CHART_HEIGHT},
  margin: {{t: 20, b: 40, l: 60, r: 20}},
  legend: {{orientation: 'h', y: -0.12}},
  hovermode: 'x unified',
  paper_bgcolor: '#fff', plot_bgcolor: '#fff',
  yaxis: {{title: 'Change', range: SIG_RANGE}},
  xaxis: {{range: X_RANGE}},
  shapes: SHAPES
}};

Plotly.newPlot('chart', makeTraces('eichler'), layout, {{responsive: true}});
setTimeout(sendH, 120);

function switchGroup(g) {{
  document.querySelectorAll('.toggle-btn').forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  Plotly.react('chart', makeTraces(g), layout, {{responsive: true}});
  setTimeout(sendH, 80);
}}
</script>
<script>
window.addEventListener('load', function() {{
  setTimeout(sendH, 120);
  var el = document.getElementById('chart');
  if (el && el.on) {{ el.on('plotly_afterplot', function() {{ setTimeout(sendH, 60); }}); }}
}});
</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_6_voraus.html written")


# ── Chart 1 (Grafik 2) — Discount and Yuan since 2000 ─────────────────────────

print("Chart 1 (Grafik 2)...")

cny_weekly = cny.resample("W-WED").last().dropna()
cny_start  = _eo_avg["mittwoch"].min()
cny_end    = _eo_avg["mittwoch"].max()
cny_plot   = cny_weekly.loc[cny_start:cny_end]

# Fixed y-axis range covering both groups
_disc_ymin = float(min(_eo_avg["avg"].min(), _erw_avg["avg"].min()) * 100)
_disc_ymax = float(max(_eo_avg["avg"].max(), _erw_avg["avg"].max()) * 100)
_disc_range = [float(round(_disc_ymin * 1.06, 0)), float(round(_disc_ymax * 1.06 + 2, 0))]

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

# Shapes for dual-panel layout (yref: 'y domain' = top, 'y2 domain' = bottom)
_shapes_g2 = []
for datestr, dash_style in [("2005-07-21", "dash"), ("2014-11-17", "dot"), ("2015-08-11", "dot")]:
    for yref in ["y domain", "y2 domain"]:
        _shapes_g2.append({
            "type": "line", "x0": datestr, "x1": datestr, "y0": 0, "y1": 1,
            "yref": yref, "xref": "x",
            "line": {"color": C_GRAY, "width": 1, "dash": dash_style},
        })
for yref in ["y domain", "y2 domain"]:
    _shapes_g2.append({
        "type": "rect", "x0": "2008-07-01", "x1": "2010-06-01", "y0": 0, "y1": 1,
        "yref": yref, "xref": "x",
        "fillcolor": "rgba(200,200,200,0.3)", "line": {"width": 0}, "layer": "below",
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
.subtitle {{ font-size: 0.85rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
{TOGGLE_CSS}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>Discount and Yuan since 2000</h2>
<p class="subtitle">The discount shows how much cheaper H-shares in Hong Kong are compared to the same shares on the mainland. The yuan rate is shown inverted: higher means stronger.</p>
<div class="toggle-group">
  <button class="toggle-btn active" id="btn-eichler" onclick="switchGroup('eichler')">Eichler original<span class="count">17 companies</span></button>
  <button class="toggle-btn" id="btn-extended" onclick="switchGroup('extended')">Extended<span class="count">190 companies</span></button>
</div>
<div id="chart"></div>
</div>
<script>
var EO  = {jdumps(_g2_eo)};
var ERW = {jdumps(_g2_erw)};
var CNY = {jdumps(_g2_cny)};
var SHAPES = {jdumps(_shapes_g2)};
var DISC_RANGE = {jdumps(_disc_range)};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}';

function sendH() {{
  var h = document.body.scrollHeight || 500;
  window.parent.postMessage({{iframeHeight: h}}, '*');
}}

var layout = {{
  height: {CHART_HEIGHT_DUAL},
  margin: {{t: 20, b: 50, l: 60, r: 20}},
  legend: {{orientation: 'h', y: -0.08}},
  hovermode: 'x unified',
  paper_bgcolor: '#fff', plot_bgcolor: '#fff',
  yaxis:  {{anchor: 'x', domain: [0.54, 1.0],
            title: 'Discount (%)', range: DISC_RANGE, tickformat: '.0f'}},
  yaxis2: {{anchor: 'x', domain: [0.0,  0.46],
            title: 'Yuan stronger →', autorange: 'reversed'}},
  shapes: SHAPES
}};

function makeTraces(data) {{
  return [
    {{
      x: data.x, y: data.y, yaxis: 'y',
      mode: 'lines', name: 'Average',
      line: {{color: C_MIT, width: 1.5}},
      connectgaps: false,
      customdata: data.counts,
      hovertemplate: '%{{x}}: %{{y:.1f}}% (%{{customdata}} companies)<extra>Average</extra>'
    }},
    {{
      x: CNY.x, y: CNY.y, yaxis: 'y2',
      mode: 'lines', name: 'USD/CNY',
      line: {{color: C_OHNE, width: 1.5}},
      hovertemplate: '%{{x}}: %{{y:.4f}}<extra>USD/CNY</extra>'
    }}
  ];
}}

Plotly.newPlot('chart', makeTraces(EO), layout, {{responsive: true}});
setTimeout(sendH, 120);

function switchGroup(g) {{
  document.querySelectorAll('.toggle-btn').forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  Plotly.react('chart', makeTraces(g === 'eichler' ? EO : ERW), layout, {{responsive: true}});
  setTimeout(sendH, 80);
}}
</script>
<script>
window.addEventListener('load', function() {{
  setTimeout(sendH, 120);
  var el = document.getElementById('chart');
  if (el && el.on) {{ el.on('plotly_afterplot', function() {{ setTimeout(sendH, 60); }}); }}
}});
</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_1_abschlag_yuan.html written")
print(f"  EO last week avg: {_eo_avg.iloc[-1]['avg']*100:.1f}% (expect -53.3%)")
print(f"  ERW last week avg: {_erw_avg.iloc[-1]['avg']*100:.1f}% (expect -42.6%)")


# ── Chart 2 (Grafik 3) — Discount by Share (native select) ────────────────────

print("Chart 2 (Grafik 3)...")

_disc3_sel_parts = [
    '<select id="firm-select" class="firm-select">\n',
    '  <option value="">Choose a company, sector or group</option>\n',
    '  <optgroup label="Sectors">\n',
]
for _s in SECTOR_ORDER:
    _sv = _s.replace('&', '&amp;')
    _disc3_sel_parts.append(f'    <option value="s:{_sv}">{_sv}</option>\n')
_disc3_sel_parts.append('  </optgroup>\n')
_disc3_sel_parts.append('  <optgroup label="Market orientation">\n')
for _o in ORIENT_ORDER:
    _disc3_sel_parts.append(f'    <option value="o:{_o}">{_o}</option>\n')
_disc3_sel_parts.append('  </optgroup>\n')
_disc3_sel_parts.append('  <optgroup label="Eichler original">\n')
for _f in sorted([f for f in _firms_js if f["gruppe"] == "Eichler original"],
                 key=lambda x: x["display_name"].lower()):
    _cn = chinese_names.get(_f["h_code"], "")
    _disc3_sel_parts.append(_opt(_f["h_code"], _f["display_name"], _cn, "eichler"))
_disc3_sel_parts.append('  </optgroup>\n')
_disc3_sel_parts.append('  <optgroup label="Extended">\n')
for _f in sorted([f for f in _firms_js if f["gruppe"] == "Extended"],
                 key=lambda x: x["display_name"].lower()):
    _cn = chinese_names.get(_f["h_code"], "")
    _disc3_sel_parts.append(_opt(_f["h_code"], _f["display_name"], _cn, "extended"))
_disc3_sel_parts.append('  </optgroup>\n')
_disc3_sel_parts.append('</select>\n')
_disc3_select_html = "".join(_disc3_sel_parts)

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
{SELECT_CSS}
</style>
</head>
<body>
<div class="chart-wrap">
<h2>Discount by Share</h2>
<p class="subtitle">Each line shows how the discount of a company, a sector or a group fluctuated over time.</p>
{_disc3_select_html}
<div class="chips" id="chips"></div>
<div id="chart"></div>
</div>
<script>
var CHIP_COLORS = ['#42645F', '#4DB397', '#888888'];
var C_BLACK = '{C_BLACK}';
var C_RED   = '{C_MIT}';

var selected = [];

function sendH() {{
  var h = document.body.scrollHeight || 500;
  window.parent.postMessage({{iframeHeight: h}}, '*');
}}

function escHtml(s) {{
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}}

function getEntryKey(s) {{
  if (s.type === 'firm') return s.firm.h_code;
  return (s.type === 'sector' ? 's:' : 'o:') + s.id;
}}

function getDisplayName(s) {{
  return s.type === 'firm' ? s.firm.display_name : s.id;
}}

function addEntry(value) {{
  if (!value || selected.length >= 3) return;
  var used = selected.map(function(s) {{ return s.colorIdx; }});
  var colorIdx = [0,1,2].find(function(i) {{ return !used.includes(i); }});
  if (value.startsWith('s:')) {{
    var id = value.slice(2);
    if (selected.some(function(s) {{ return s.type === 'sector' && s.id === id; }})) return;
    selected.push({{type: 'sector', id: id, colorIdx: colorIdx}});
  }} else if (value.startsWith('o:')) {{
    var id = value.slice(2);
    if (selected.some(function(s) {{ return s.type === 'orient' && s.id === id; }})) return;
    selected.push({{type: 'orient', id: id, colorIdx: colorIdx}});
  }} else {{
    var firm = DISCOUNT_DATA.firms.find(function(f) {{ return f.h_code === value; }});
    if (!firm || selected.some(function(s) {{ return s.type === 'firm' && s.firm.h_code === value; }})) return;
    selected.push({{type: 'firm', firm: firm, colorIdx: colorIdx}});
  }}
  renderChips();
  renderChart();
  document.getElementById('firm-select').value = '';
}}

function removeEntry(key) {{
  selected = selected.filter(function(s) {{ return getEntryKey(s) !== key; }});
  renderChips();
  renderChart();
}}

function renderChips() {{
  var html = '';
  selected.forEach(function(s) {{
    var key  = getEntryKey(s);
    var name = getDisplayName(s);
    html += '<span class="chip" style="background:' + CHIP_COLORS[s.colorIdx] + '">' +
            escHtml(name) +
            '<button class="chip-remove" data-key="' + escHtml(key) + '">&#x2715;</button></span>';
  }});
  var el = document.getElementById('chips');
  el.innerHTML = html;
  el.querySelectorAll('.chip-remove').forEach(function(btn) {{
    btn.addEventListener('click', function() {{ removeEntry(this.dataset.key); }});
  }});
  document.getElementById('firm-select').disabled = (selected.length >= 3);
}}

function renderChart() {{
  var traces = [];
  var hasFirmEichler  = selected.some(function(s) {{ return s.type === 'firm' && s.firm.gruppe === 'Eichler original'; }});
  var hasFirmExtended = selected.some(function(s) {{ return s.type === 'firm' && s.firm.gruppe === 'Extended'; }});
  var hasAggregate    = selected.some(function(s) {{ return s.type === 'sector' || s.type === 'orient'; }});
  var noEntries = selected.length === 0;

  if (noEntries || hasFirmEichler || hasAggregate) {{
    var avg = DISCOUNT_DATA.averages.eichler;
    traces.push({{
      x: avg.dates, y: avg.values.map(function(v) {{ return v * 100; }}),
      mode: 'lines', name: 'Eichler average',
      line: {{color: C_BLACK, width: 2, dash: 'solid'}},
      connectgaps: false,
      customdata: avg.counts,
      hovertemplate: '%{{x}}: %{{y:.1f}}% (%{{customdata}} co.)<extra>Eichler avg</extra>'
    }});
  }}
  if (noEntries || hasFirmExtended || hasAggregate) {{
    var avgE = DISCOUNT_DATA.averages.extended;
    traces.push({{
      x: avgE.dates, y: avgE.values.map(function(v) {{ return v * 100; }}),
      mode: 'lines', name: 'Extended average',
      line: {{color: C_RED, width: 2, dash: 'solid'}},
      connectgaps: false,
      customdata: avgE.counts,
      hovertemplate: '%{{x}}: %{{y:.1f}}% (%{{customdata}} co.)<extra>Extended avg</extra>'
    }});
  }}

  selected.forEach(function(s) {{
    var color = CHIP_COLORS[s.colorIdx];
    if (s.type === 'firm') {{
      traces.push({{
        x: s.firm.dates, y: s.firm.values.map(function(v) {{ return v * 100; }}),
        mode: 'lines', name: s.firm.display_name,
        line: {{color: color, width: 1.5}},
        connectgaps: false,
        hovertemplate: '%{{x}}: %{{y:.1f}}%<extra>' + escHtml(s.firm.display_name) + '</extra>'
      }});
    }} else {{
      var data = (s.type === 'sector')
        ? DISCOUNT_DATA.sectors[s.id]
        : DISCOUNT_DATA.orientation[s.id];
      traces.push({{
        x: data.dates, y: data.values.map(function(v) {{ return v * 100; }}),
        mode: 'lines', name: s.id,
        line: {{color: color, width: 2}},
        connectgaps: false,
        customdata: data.counts,
        hovertemplate: '%{{x}}: %{{y:.1f}}% (%{{customdata}} co.)<extra>' + escHtml(s.id) + '</extra>'
      }});
    }}
  }});

  var layout = {{
    height: {CHART_HEIGHT},
    margin: {{t: 20, b: 40, l: 50, r: 20}},
    hovermode: 'x unified',
    paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    yaxis: {{title: 'Discount (%)', autorange: true, tickformat: '.0f'}},
    legend: {{orientation: 'h', y: -0.15}},
  }};

  if (document.getElementById('chart').data) {{
    Plotly.react('chart', traces, layout, {{responsive: true}});
  }} else {{
    Plotly.newPlot('chart', traces, layout, {{responsive: true}});
  }}
  setTimeout(sendH, 80);
}}

// Wire up select
document.getElementById('firm-select').addEventListener('change', function() {{
  addEntry(this.value);
}});

// Initial view: both averages, no firm selected
renderChart();
</script>
<script>
window.addEventListener('load', function() {{
  setTimeout(sendH, 150);
  var el = document.getElementById('chart');
  if (el && el.on) {{ el.on('plotly_afterplot', function() {{ setTimeout(sendH, 60); }}); }}
}});
</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_2_abschlag_je_aktie.html written")
for _sector in SECTOR_ORDER:
    _sd = _sector_data[_sector]
    if _sd["dates"]:
        print(f"  Sector {_sector}: last avg={_sd['values'][-1]*100:.1f}% ({_sd['counts'][-1]} firms)")
for _orient in ORIENT_ORDER:
    _od = _orient_data[_orient]
    if _od["dates"]:
        print(f"  Orient {_orient}: last avg={_od['values'][-1]*100:.1f}% ({_od['counts'][-1]} firms)")


# ── Chart 3 (Grafik 4) — Replication vs. Eichler (unchanged) ──────────────────

print("Chart 3 (Grafik 4)...")

eichler_vals = [safe_float(ctrl_data.get(h, {}).get("Eichler",      np.nan)) for h in HORIZON_LABELS]
nachbau_vals = [safe_float(ctrl_data.get(h, {}).get("Unser Mittel", np.nan)) for h in HORIZON_LABELS]
konst_vals   = [safe_float(ctrl_data.get(h, {}).get("Nur Konstante",np.nan)) for h in HORIZON_LABELS]

fig3 = go.Figure()
fig3.add_trace(go.Bar(name="Eichler",                  x=HORIZON_DISPLAY, y=eichler_vals, marker_color=C_EICH))
fig3.add_trace(go.Bar(name="Replication (with stocks)",x=HORIZON_DISPLAY, y=nachbau_vals, marker_color=C_MIT))
fig3.add_trace(go.Bar(name="Constant only",            x=HORIZON_DISPLAY, y=konst_vals,   marker_color=C_OHNE))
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


# ── Chart 4 (Grafik 5) — Forecast Accuracy (two toggles) ──────────────────────

print("Chart 4 (Grafik 5)...")

idx_1j = HORIZON_LABELS.index("1 Jahr")
_p1_eo_mit  = [safe_float(p1_data.get(h, {}).get("B voll",   np.nan)) for h in HORIZON_LABELS]
_p1_eo_ohne = [safe_float(p1_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]
_p2_eo_mit  = [safe_float(p2_data.get(h, {}).get("B voll",   np.nan)) for h in HORIZON_LABELS]
_p2_eo_ohne = [safe_float(p2_data.get(h, {}).get("B konst.", np.nan)) for h in HORIZON_LABELS]

_g5_data = {
    "eichler":  {"p1": {"mit": _p1_eo_mit,  "ohne": _p1_eo_ohne},
                 "p2": {"mit": _p2_eo_mit,  "ohne": _p2_eo_ohne}},
    "extended": {"p1": {"mit": ERW_P1_B_MIT,  "ohne": ERW_P1_B_OHNE},
                 "p2": {"mit": ERW_P2_B_MIT,  "ohne": ERW_P2_B_OHNE}},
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
var DATA = {jdumps(_g5_data)};
var XLABELS = {jdumps(HORIZON_DISPLAY)};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}', C_GRAY = '{C_GRAY}';
var state = {{group: 'eichler', period: 'p1'}};

function sendH() {{
  var h = document.body.scrollHeight || 500;
  window.parent.postMessage({{iframeHeight: h}}, '*');
}}

var REF_LINE = {{
  x: [XLABELS[0], XLABELS[XLABELS.length-1]], y: [0.5, 0.5],
  mode: 'lines', showlegend: false,
  line: {{color: C_GRAY, dash: 'dot', width: 1}}
}};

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
    {{name: 'without stocks', x: XLABELS, y: d.ohne, type: 'bar', marker: {{color: C_OHNE}}}},
    REF_LINE
  ];
}}

Plotly.newPlot('chart', makeTraces(), layout, {{responsive: true}});
setTimeout(sendH, 120);

function redraw() {{
  Plotly.react('chart', makeTraces(), layout, {{responsive: true}});
  setTimeout(sendH, 80);
}}

function switchGroup(g) {{
  state.group = g;
  document.querySelectorAll('#btn-eichler, #btn-extended')
    .forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  redraw();
}}

function switchPeriod(p) {{
  state.period = p;
  document.querySelectorAll('#btn-p1, #btn-p2')
    .forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + p).classList.add('active');
  redraw();
}}
</script>
<script>
window.addEventListener('load', function() {{
  setTimeout(sendH, 120);
  var el = document.getElementById('chart');
  if (el && el.on) {{ el.on('plotly_afterplot', function() {{ setTimeout(sendH, 60); }}); }}
}});
</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_4_p1p2.html written")
print(f"  EO P2 1J mit={_p2_eo_mit[idx_1j]:.3f} ohne={_p2_eo_ohne[idx_1j]:.3f} (expect 0.478/0.489)")


# ── Chart 5 (Grafik 6) — Each Share at One Year ────────────────────────────────

print("Chart 5 (Grafik 6)...")

fc_p2_1j = fc_df[(fc_df["period"] == "P2") &
                  (fc_df["horizon_weeks"] == 52) &
                  (fc_df["fassung"] == "B")].copy()

MIN_FORECASTS = 30
pair_stats = []
for pname, grp in fc_p2_1j.groupby("pair"):
    n = len(grp)
    df = float(grp["sign_correct_full"].mean())  if n >= 5 else np.nan
    dc = float(grp["sign_correct_const"].mean()) if n >= 5 else np.nan
    pair_stats.append({"pair": pname, "doc_full": df, "doc_const": dc, "n": n})
eo_pair_df = pd.DataFrame(pair_stats).dropna(subset=["doc_full"])
eo_pair_df = eo_pair_df.sort_values("doc_full", ascending=True).reset_index(drop=True)

erw_p2_1j = tq_erw[(tq_erw["periode"] == "P2") & (tq_erw["fassung"] == "B") &
                    (tq_erw["horizont_wochen"] == 52) &
                    (tq_erw["n_prognosen"] >= MIN_FORECASTS)].copy()
erw_p2_1j = erw_p2_1j.dropna(subset=["doc_full"])
erw_p2_1j = erw_p2_1j.sort_values("doc_full", ascending=True).reset_index(drop=True)

X_RANGE_G6 = [0.35, 0.70]

_eo_data = [{"name": r["pair"],
             "doc_full":  round(float(r["doc_full"]),  3),
             "doc_const": round(float(r["doc_const"]), 3),
             "n": int(r["n"])} for _, r in eo_pair_df.iterrows()]

_erw_data = [{"h_code":   str(r["h_code"]).zfill(5),
              "name":     name_map.get(str(r["h_code"]).zfill(5), str(r["name"])),
              "doc_full":  round(float(r["doc_full"]),  3),
              "doc_const": round(float(r["doc_const"]) if pd.notna(r["doc_const"]) else 0, 3),
              "n": int(r["n_prognosen"])} for _, r in erw_p2_1j.iterrows()]

# Extended average for lollipop view
_erw_avg_vals = {
    "doc_full":  round(float(erw_p2_1j["doc_full"].mean()), 3),
    "doc_const": round(float(erw_p2_1j["doc_const"].dropna().mean()), 3),
}

# Build select for Extended 129 firms
_erw_firms_for_select = []
for d in _erw_data:
    old = old_name_map.get(d["h_code"])
    disp = f"{d['name']} ({old})" if old else d["name"]
    g = gruppe_map.get(d["h_code"], "Erweitert")
    _erw_firms_for_select.append({
        "h_code": d["h_code"],
        "display_name": disp,
        "gruppe": "Eichler original" if g == "Eichler Original" else "Extended",
    })
_erw_firms_for_select.sort(key=lambda x: x["display_name"].lower())

_erw_select_lines = ['<select id="erw-select" class="firm-select">\n',
                     '  <option value="" selected>All companies</option>\n']
for f in _erw_firms_for_select:
    cn = chinese_names.get(f["h_code"], "")
    _erw_select_lines.append(_opt(f["h_code"], f["display_name"], cn, f["gruppe"]))
_erw_select_lines.append('</select>\n')
_erw_select_html = "".join(_erw_select_lines)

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
{SELECT_CSS}
#erw-controls {{ display: none; }}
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
<div id="note-eichler" class="subtitle">No dot exceeds 50 percent.</div>
<div id="erw-controls">
{_erw_select_html}
</div>
<div id="chart"></div>
</div>
<script>
var EO_DATA  = {jdumps(_eo_data)};
var ERW_DATA = {jdumps(_erw_data)};
var ERW_AVG  = {jdumps(_erw_avg_vals)};
var C_MIT = '{C_MIT}', C_OHNE = '{C_OHNE}', C_GRAY = '{C_GRAY}';
var X_RANGE = {jdumps(X_RANGE_G6)};
var _REF_SHAPE = [{{type:'line', x0:0.5, x1:0.5, y0:0, y1:1,
                    yref:'paper', xref:'x', line:{{color:C_GRAY, dash:'dot', width:1}}}}];

function sendH() {{
  var h = document.body.scrollHeight || 500;
  window.parent.postMessage({{iframeHeight: h}}, '*');
}}

function makeLollipopTraces(items) {{
  var names = items.map(function(r) {{ return r.name; }});
  var lines = items.map(function(r) {{
    return {{type:'scatter', mode:'lines',
      x:[r.doc_const, r.doc_full], y:[r.name, r.name],
      line:{{color:C_GRAY, width:1}}, showlegend:false, hoverinfo:'skip'}};
  }});
  return lines.concat([
    {{x: items.map(function(r) {{ return r.doc_full; }}),  y: names,
      mode:'markers', name:'with stocks',
      marker:{{color:C_MIT,  size:10, symbol:'circle'}},
      hovertemplate:'%{{y}}: %{{x:.3f}}<extra>with stocks</extra>'}},
    {{x: items.map(function(r) {{ return r.doc_const; }}), y: names,
      mode:'markers', name:'without stocks',
      marker:{{color:C_OHNE, size:10, symbol:'diamond'}},
      hovertemplate:'%{{y}}: %{{x:.3f}}<extra>without stocks</extra>'}}
  ]);
}}

function makeEichlerTraces() {{
  return makeLollipopTraces(EO_DATA);
}}

function makeExtendedScatterTraces() {{
  var custom = ERW_DATA.map(function(r) {{ return r.name + ' (' + r.h_code + '), n=' + r.n; }});
  return [
    {{x: ERW_DATA.map(function(r) {{ return r.doc_full; }}),
      y: ERW_DATA.map(function(_, i) {{ return i; }}),
      mode:'markers', name:'with stocks',
      marker:{{color:C_MIT, size:7, symbol:'circle'}},
      customdata: custom,
      hovertemplate:'%{{customdata}}: %{{x:.3f}}<extra>with stocks</extra>'}},
    {{x: ERW_DATA.map(function(r) {{ return r.doc_const; }}),
      y: ERW_DATA.map(function(_, i) {{ return i; }}),
      mode:'markers', name:'without stocks',
      marker:{{color:C_OHNE, size:5, symbol:'diamond'}},
      customdata: custom,
      hovertemplate:'%{{customdata}}: %{{x:.3f}}<extra>without stocks</extra>'}}
  ];
}}

function makeExtendedLollipop(hcode) {{
  var firm = ERW_DATA.find(function(r) {{ return r.h_code === hcode; }});
  if (!firm) return makeExtendedScatterTraces();
  return makePairTraces([
    {{name: 'Average of 129 companies', doc_full: ERW_AVG.doc_full, doc_const: ERW_AVG.doc_const}},
    {{name: firm.name,                  doc_full: firm.doc_full,    doc_const: firm.doc_const}}
  ]);
}}

function makeExtendedLollipopNames(hcode) {{
  var firm = ERW_DATA.find(function(r) {{ return r.h_code === hcode; }});
  return ['Average of 129 companies', firm ? firm.name : ''];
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
      shapes: _REF_SHAPE
    }};
  }} else {{
    return {{
      height: {CHART_HEIGHT},
      margin: {{t: 20, b: 40, l: 50, r: 40}},
      legend: {{orientation: 'h', y: -0.12}},
      paper_bgcolor: '#fff', plot_bgcolor: '#fff',
      xaxis: {{range: X_RANGE, tickformat: '.0%', title: 'Hit rate'}},
      yaxis: {{title: 'rank (sorted by hit rate)', showticklabels: false}},
      shapes: _REF_SHAPE
    }};
  }}
}}

function makePairTraces(items) {{
  var lines = items.map(function(r, i) {{
    return {{type:'scatter', mode:'lines',
      x:[r.doc_const, r.doc_full], y:[i, i],
      line:{{color:C_GRAY, width:1}}, showlegend:false, hoverinfo:'skip'}};
  }});
  var names = items.map(function(r) {{ return r.name; }});
  return lines.concat([
    {{x: items.map(function(r) {{ return r.doc_full; }}),
      y: items.map(function(_, i) {{ return i; }}),
      mode:'markers', name:'with stocks',
      marker:{{color:C_MIT, size:10, symbol:'circle'}},
      customdata: names,
      hovertemplate:'%{{customdata}}: %{{x:.3f}}<extra>with stocks</extra>'}},
    {{x: items.map(function(r) {{ return r.doc_const; }}),
      y: items.map(function(_, i) {{ return i; }}),
      mode:'markers', name:'without stocks',
      marker:{{color:C_OHNE, size:10, symbol:'diamond'}},
      customdata: names,
      hovertemplate:'%{{customdata}}: %{{x:.3f}}<extra>without stocks</extra>'}}
  ]);
}}

function makePairLayout(names) {{
  var narrow = (window.innerWidth < 500);
  var xaxis = {{range: X_RANGE, tickformat: '.0%', title: 'Hit rate'}};
  if (narrow) {{ xaxis.tickvals = [0.4, 0.5, 0.6]; }}
  var annotations = names.map(function(name, i) {{
    return {{x: X_RANGE[0], y: i, xref: 'x', yref: 'y',
             text: name, xanchor: 'left', yanchor: 'bottom',
             showarrow: false, font: {{size: 11, color: '#222'}}}};
  }});
  return {{
    height: 300,
    margin: {{t: 20, b: 110, l: 20, r: 20}},
    legend: {{orientation: 'h', y: -0.40}},
    paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    xaxis: xaxis,
    yaxis: {{range: [-0.4, 1.8], showticklabels: false, title: ''}},
    shapes: _REF_SHAPE,
    annotations: annotations
  }};
}}

Plotly.newPlot('chart', makeEichlerTraces(), makeLayout('eichler'), {{responsive: true}});
setTimeout(sendH, 120);

function switchGroup(g) {{
  document.querySelectorAll('.toggle-btn').forEach(function(b) {{ b.classList.remove('active'); }});
  document.getElementById('btn-' + g).classList.add('active');
  document.getElementById('note-eichler').style.display = g === 'eichler' ? '' : 'none';
  document.getElementById('erw-controls').style.display  = g === 'extended' ? 'block' : 'none';
  if (g === 'extended') {{ document.getElementById('erw-select').value = ''; }}
  var traces = g === 'eichler' ? makeEichlerTraces() : makeExtendedScatterTraces();
  Plotly.react('chart', traces, makeLayout(g), {{responsive: true}});
  setTimeout(sendH, 80);
}}

document.getElementById('erw-select').addEventListener('change', function() {{
  var hcode = this.value;
  if (!hcode) {{
    Plotly.react('chart', makeExtendedScatterTraces(), makeLayout('extended'), {{responsive: true}});
  }} else {{
    Plotly.react('chart', makeExtendedLollipop(hcode),
                 makePairLayout(makeExtendedLollipopNames(hcode)), {{responsive: true}});
  }}
  setTimeout(sendH, 80);
}});
</script>
<script>
window.addEventListener('load', function() {{
  setTimeout(sendH, 120);
  var el = document.getElementById('chart');
  if (el && el.on) {{ el.on('plotly_afterplot', function() {{ setTimeout(sendH, 60); }}); }}
}});
</script>
</body>
</html>
""", encoding="utf-8")
print("  chart_5_je_aktie.html written")
print(f"  EO max doc: {eo_pair_df['doc_full'].max():.3f} (expect ~0.498)")
print(f"  ERW n_firms: {len(erw_p2_1j)} (expect 129), max: {erw_p2_1j['doc_full'].max():.3f} (expect 0.619)")


# ── index.html ─────────────────────────────────────────────────────────────────

print("index.html...")

EVENTS_LEGEND = f"""\
<div style="margin:8px 0 10px 0;font-size:0.78rem;color:#555;display:flex;flex-wrap:wrap;gap:14px;align-items:center;">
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

charts = [
    ("chart_6_voraus.html", "Does the Discount Lead the Yuan?",
     "The red line shows how the discount changed. "
     "The green line shows how the yuan developed one year later. "
     "If both move similarly, there may be a signal in the discount."),
    ("chart_1_abschlag_yuan.html", "Discount and Yuan since 2000",
     "The discount shows how much cheaper H-shares in Hong Kong are compared to the same shares on the mainland. "
     "The yuan rate is shown inverted: higher means stronger."),
    ("chart_2_abschlag_je_aktie.html", "Discount by Share",
     "Each line shows how strongly the discount of an individual share fluctuated over time."),
    ("chart_3_nachbau_eichler.html", "Replication vs. Eichler",
     "How often did the model get the direction right? 50 percent would be pure chance. "
     "'Constant only' means: without the stock signal."),
    ("chart_4_p1p2.html", "Forecast Accuracy: 2009 to Today (Version B)",
     "Version B uses only data that were available at the time of the forecast. "
     "This makes the test realistic."),
    ("chart_5_je_aktie.html", "Each Share at One Year (since Stock Connect 2014)",
     "Each dot shows how often the model correctly predicted the yuan's direction."),
]

cards = "\n".join(INDEX_CARD.format(heading=h, subtitle=s, src=src, version=_VERSION)
                  for src, h, s in charts)

_intro_paras = [
    'In his paper "Exchange rate expectations and the pricing of Chinese cross-listed stocks" '
    '(Journal of Banking &amp; Finance, 2011), Stefan Eichler argued that the price gap between '
    'Chinese shares in Hong Kong (H-shares) and on the mainland (A-shares) reveals where investors '
    'expect the yuan to go. He found that this gap predicts the yuan-dollar rate better than a random '
    'walk or forward rates, at least over long horizons. This project is an attempt to verify that finding.',
    "Eichler's results from 2005 to 2009 can be replicated. But the high hit rates at two and five "
    "years are not driven by the stocks: without them, the result is virtually identical. At those "
    "horizons, the model is simply tracking the yuan's appreciation trend of that era.",
    "As an extension, the calculations were carried forward to the end of 2026. In addition to the 17 "
    "of Eichler's 20 H-share pairs used here, 190 further pairs were added, almost every company "
    "listed in both markets.",
    "A simpler signal looks more promising. When H-shares become more expensive relative to A-shares "
    "over 12 months, the yuan tends to be stronger one year later. For the 190 added pairs, the "
    "direction was right in 78 percent of weeks since 2022, but in only 33 percent between mid-2017 "
    "and the end of 2021. Why it failed in those years is an open question.",
]
_fazit_html = "\n".join(f"<p>{p}</p>" for p in _intro_paras)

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
.header h2 {{ font-size: 1.0rem; color: #222; margin: 0 0 8px 0; }}
.header .section-events {{ margin-top: 22px; }}
.header .fazit {{ font-size: 0.85rem; line-height: 1.5; color: #444; max-width: 760px; }}
.header .fazit p {{ margin: 0 0 8px 0; }}
.cards {{ max-width: 900px; margin: 24px auto; padding: 0 16px; }}
.card {{ background: #fff; border-radius: 6px; border: 1px solid #e0e0e0;
         margin-bottom: 28px; padding: 16px 16px 12px 16px; }}
.card h2 {{ font-size: 1.0rem; margin: 0 0 4px 0; color: #222; }}
.card .subtitle {{ font-size: 0.82rem; color: #555; margin-bottom: 10px; line-height: 1.4; }}
.iframe-wrap {{ width: 100%; }}
.iframe-wrap iframe {{ width: 100%; border: none; display: block; min-height: 200px; }}
.open-link {{ display: inline-block; margin-top: 6px; font-size: 0.8rem; color: #42645F; text-decoration: none; }}
.open-link:hover {{ text-decoration: underline; }}
.footer {{ max-width: 900px; margin: 0 auto 32px auto; padding: 0 16px;
           font-size: 0.78rem; color: #888; line-height: 1.8; }}
@media (max-width: 480px) {{
  .card {{ padding: 10px 10px 8px 10px; }}
}}
</style>
<script>
function resizeIframe(obj) {{
  try {{
    if (!obj.contentDocument) return;
    obj.style.height = (obj.contentDocument.documentElement.scrollHeight) + 'px';
  }} catch(e) {{}}
}}
window.addEventListener('message', function(e) {{
  if (!e.data || !e.data.iframeHeight) return;
  var iframes = document.querySelectorAll('iframe');
  for (var i = 0; i < iframes.length; i++) {{
    try {{
      if (iframes[i].contentWindow === e.source) {{
        iframes[i].style.height = e.data.iframeHeight + 'px';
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
  <h2>Introduction</h2>
  <div class="fazit">{_fazit_html}</div>
  <h2 class="section-events">Key events</h2>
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


# ── plotly.min.js ──────────────────────────────────────────────────────────────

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


# ── Kontrollwerte ──────────────────────────────────────────────────────────────

print("\n=== Kontrollwerte ===")

_sig_check = sig_df[sig_df["mittwoch"] == pd.Timestamp("2026-12-23")]
for g_key, g_label, expected in [
    ("Eichler Original", "Eichler",  -0.1134),
    ("Erweitert",        "Extended", -0.0952),
]:
    row = _sig_check[_sig_check["gruppe"] == g_key]
    if not row.empty:
        val = row["signal"].values[0]
        ok  = abs(val - expected) < 0.001
        print(f"  Grafik 1 Signal 2026-12-23 {g_label}: {val:.4f} ({'OK' if ok else 'ABWEICHUNG'})")

for g_key, g_label, expected in [
    ("Eichler Original", "Eichler",  "2001-01-03"),
    ("Erweitert",        "Extended", "2006-05-10"),
]:
    first = sig_df[sig_df["gruppe"] == g_key]["mittwoch"].min()
    ok    = first == pd.Timestamp(expected)
    print(f"  Grafik 1 Erste Woche Signal {g_label}: {_dstr(first)} ({'OK' if ok else 'ABWEICHUNG'})")

print(f"  Grafik 1 Shift Eichler: sig_x[0]={_g1_data['eichler']['sig_x'][0]} (expect 2002-01-02)"
      f"  sig_x[-1]={_g1_data['eichler']['sig_x'][-1]} (expect 2027-12-22)")
print(f"  Grafik 1 Shift Extended: sig_x[0]={_g1_data['extended']['sig_x'][0]}"
      f"  yuan_x[-1]={_g1_data['extended']['yuan_x'][-1]} (expect 2026-12-23)")
_erw_neg = [(x, y) for x, y in zip(_g1_data["extended"]["sig_x"], _g1_data["extended"]["sig_y"]) if y < 0]
if _erw_neg:
    print(f"  Grafik 1 Extended erste neg. Woche (shifted): {_erw_neg[0][0]} {_erw_neg[0][1]:.4f} (expect ~2027-06-09)")

for g_label, last_val, expected in [
    ("EO",  float(_eo_avg.iloc[-1]["avg"]) * 100,  -53.3),
    ("ERW", float(_erw_avg.iloc[-1]["avg"]) * 100, -42.6),
]:
    ok = abs(last_val - expected) < 0.05
    print(f"  Grafik 2 Avg letzte Woche {g_label}: {last_val:.1f}% ({'OK' if ok else 'ABWEICHUNG'})")

for label, val, expected in [
    ("EO P2 1J mit",   _p2_eo_mit[idx_1j],   0.478),
    ("EO P2 1J ohne",  _p2_eo_ohne[idx_1j],  0.489),
    ("ERW P2 1J mit",  ERW_P2_B_MIT[idx_1j],  0.488),
    ("ERW P2 1J ohne", ERW_P2_B_OHNE[idx_1j], 0.499),
]:
    ok = abs(val - expected) < 0.001
    print(f"  Grafik 5 {label}: {val:.3f} ({'OK' if ok else 'ABWEICHUNG'})")

print(f"  Grafik 6 EO n={len(eo_pair_df)} max={float(eo_pair_df['doc_full'].max()):.3f}: "
      f"{'OK' if len(eo_pair_df)==17 and abs(float(eo_pair_df['doc_full'].max())-0.498)<0.001 else 'ABWEICHUNG'}")
print(f"  Grafik 6 ERW n={len(erw_p2_1j)} max={float(erw_p2_1j['doc_full'].max()):.3f}: "
      f"{'OK' if len(erw_p2_1j)==129 and abs(float(erw_p2_1j['doc_full'].max())-0.619)<0.001 else 'ABWEICHUNG'}")
print(f"  Grafik 6 ERW avg mit={_erw_avg_vals['doc_full']:.3f} (expect 0.497)"
      f"  ohne={_erw_avg_vals['doc_const']:.3f} (expect 0.515)")
_byd = erw_p2_1j[erw_p2_1j["h_code"].astype(str).str.zfill(5) == "01211"]
if not _byd.empty:
    print(f"  Grafik 6 BYD mit={float(_byd['doc_full'].iloc[0]):.3f} (expect 0.506)"
          f"  ohne={float(_byd['doc_const'].iloc[0]):.3f} (expect 0.496)")
_ccb = erw_p2_1j[erw_p2_1j["h_code"].astype(str).str.zfill(5) == "00939"]
if not _ccb.empty:
    print(f"  Grafik 6 CCB mit={float(_ccb['doc_full'].iloc[0]):.3f} (expect 0.484)"
          f"  ohne={float(_ccb['doc_const'].iloc[0]):.3f} (expect 0.492)")

print("\n=== Files ===")
for fname in ["index.html", "data_discounts.js", "chart_1_abschlag_yuan.html",
              "chart_2_abschlag_je_aktie.html", "chart_3_nachbau_eichler.html",
              "chart_4_p1p2.html", "chart_5_je_aktie.html", "chart_6_voraus.html"]:
    p = DOCS / fname
    sz = f"{p.stat().st_size // 1024} KB" if p.exists() else "MISSING"
    print(f"  {fname}: {sz}")

print("\nDone.")
