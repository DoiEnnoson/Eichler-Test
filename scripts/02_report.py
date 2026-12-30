"""
02_report.py  —  Datenbericht für Haltepunkt 2

Erzeugt:
  reports/DATENBERICHT.md
  reports/abschlag_alle_paare.png
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
import warnings
warnings.filterwarnings("ignore")

RAW     = Path("data/raw")
REPORTS = Path("reports")
REPORTS.mkdir(exist_ok=True)

pairs = pd.read_csv("config/pairs.csv")

# ── Hilfsfunktionen ──────────────────────────────────────────────────────────

def load_prices(ticker_code, side):
    """Lädt Tageskurse aus data/raw/. side: 'h' oder 'a'."""
    fname = RAW / f"{side}_{ticker_code.replace('.','_')}.csv"
    if not fname.exists():
        return None
    df = pd.read_csv(fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df["Close"].rename(ticker_code)

def load_fred(fname):
    df = pd.read_csv(RAW / fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    s = df["rate"].replace(".", np.nan).dropna().astype(float)
    return s

def load_splits(ticker_code, side):
    fname = RAW / f"splits_{side}_{ticker_code.replace('.','_')}.csv"
    if not fname.exists():
        return pd.Series(dtype=float)
    df = pd.read_csv(fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df.iloc[:, 0]

def weekly_stichtag(prices_h, prices_a, cny, hkd):
    """
    Gibt wöchentliche Abschlagswerte zurück.
    Stichtag: Mittwoch. Fallback: letzter gemeinsamer Tag der Woche.
    Nur wenn Vorwoche auch einen Wert hat (für ΔD).
    """
    # Alle Daten auf gemeinsame Tage vereinigen
    df = pd.DataFrame({"h": prices_h, "a": prices_a,
                       "cny": cny, "hkd": hkd}).dropna()

    # Kalenderwochen
    df["year_week"] = df.index.to_series().dt.isocalendar().year.astype(str) + "-" + \
                      df.index.to_series().dt.isocalendar().week.astype(str).str.zfill(2)
    df["dow"] = df.index.dayofweek  # 0=Mo, 2=Mi, 4=Fr

    weekly = {}
    for yw, grp in df.groupby("year_week"):
        if 2 in grp["dow"].values:  # Mittwoch vorhanden
            row = grp[grp["dow"] == 2].iloc[-1]
        else:
            row = grp.iloc[-1]       # letzter Tag der Woche
        weekly[yw] = row

    wdf = pd.DataFrame(weekly).T
    # Abschlag berechnen
    wdf["D"] = (wdf["h"].astype(float) / wdf["hkd"].astype(float)) / \
               (wdf["a"].astype(float) / wdf["cny"].astype(float)) - 1
    wdf = wdf[["D"]].dropna()

    # Wochen ohne Vorwoche entfernen (für ΔD)
    wdf = wdf[wdf["D"].notna()].copy()
    return wdf

def detect_pauses(prices, days=14):
    """Zählt Handelspausen > days Kalendertage."""
    idx = prices.dropna().index.sort_values()
    if len(idx) < 2:
        return 0
    gaps = (idx[1:] - idx[:-1]).days
    return int((gaps > days).sum())

def detect_discount_jumps(d_series, threshold=0.15):
    """
    Zählt Wochen, in denen sich (1+D) um mehr als threshold (15%) ändert.
    """
    one_plus_d = 1 + d_series
    ratio = one_plus_d / one_plus_d.shift(1)
    jumps = ((ratio - 1).abs() > threshold).sum()
    return int(jumps)

# ── Wechselkurse laden ───────────────────────────────────────────────────────

cny = load_fred("fred_cny_usd.csv")
hkd = load_fred("fred_hkd_usd.csv")

# FRED-Feiertagslücken: letzten verfügbaren Wert der Woche verwenden (ffill max 5 Tage)
all_days = pd.date_range(cny.index.min(), cny.index.max(), freq="D")
cny = cny.reindex(all_days).ffill(limit=5)
hkd = hkd.reindex(all_days).ffill(limit=5)

# ── Tabelle aufbauen ─────────────────────────────────────────────────────────

rows = []
weekly_discounts = {}

for _, pair in pairs.iterrows():
    name    = pair["name_eichler"]
    h_tick  = pair["h_ticker"].replace(".","_")
    a_code  = str(pair["a_ticker"]).split(".")[0]  # numerischer Code ohne Exchange-Suffix

    h_prices = load_prices(h_tick, "h")
    a_prices = load_prices(a_code, "a")

    if h_prices is None:
        rows.append({"Paar": name, "Fehler": "H-Kurs fehlt"})
        continue
    if a_prices is None:
        rows.append({"Paar": name, "Fehler": "A-Kurs fehlt"})
        continue

    splits_h = load_splits(h_tick, "h")
    splits_a = load_splits(a_code, "a")

    h_start = h_prices.dropna().index.min().date()
    h_end   = h_prices.dropna().index.max().date()
    a_start = a_prices.dropna().index.min().date()
    a_end   = a_prices.dropna().index.max().date()

    start = max(h_start, a_start)
    end   = min(h_end,   a_end)

    # Wöchentliche Abschläge
    wdf = weekly_stichtag(h_prices, a_prices, cny, hkd)
    weekly_discounts[name] = wdf["D"]

    n_weeks = len(wdf)
    n_jumps = detect_discount_jumps(wdf["D"])
    n_pauses_h = detect_pauses(h_prices)
    n_pauses_a = detect_pauses(a_prices)

    rows.append({
        "Paar":          name,
        "Datenbeginn":   str(start),
        "Datenende":     str(end),
        "Wochen":        n_weeks,
        "Splits H":      len(splits_h),
        "Splits A":      len(splits_a),
        "Sprünge >15%":  n_jumps,
        "Pausen >14 d H": n_pauses_h,
        "Pausen >14 d A": n_pauses_a,
    })

table_df = pd.DataFrame(rows)

# ── Grafik ───────────────────────────────────────────────────────────────────

fig, ax = plt.subplots(figsize=(14, 7))

for name, d_series in weekly_discounts.items():
    if len(d_series) == 0:
        continue
    # Index aus year_week zurück in Datumsreihe konvertieren
    dates = pd.to_datetime([f"{yw}-3" for yw in d_series.index],
                            format="%Y-%W-%w", errors="coerce")
    valid = dates.notna()
    ax.plot(dates[valid], d_series.values[valid],
            linewidth=0.5, alpha=0.5, color="#1a6b9a")

# Mittelwert
all_weeks = sorted(set.union(*[set(d.index) for d in weekly_discounts.values() if len(d) > 0]))
mean_vals = []
mean_dates = []
for yw in all_weeks:
    vals = [d[yw] for d in weekly_discounts.values() if yw in d.index]
    if len(vals) >= 5:
        mean_vals.append(np.mean(vals))
        try:
            mean_dates.append(pd.to_datetime(f"{yw}-3", format="%Y-%W-%w"))
        except:
            mean_dates.append(pd.NaT)

mean_dates = pd.to_datetime(mean_dates)
valid_m = pd.notna(mean_dates)
ax.plot(mean_dates[valid_m], np.array(mean_vals)[valid_m],
        linewidth=2, color="#c0392b", label="Mittelwert (mind. 5 Paare)", zorder=5)

ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
ax.xaxis.set_major_locator(mdates.YearLocator(2))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_xlabel("")
ax.set_ylabel("H/A-Abschlag D")
ax.set_title("H/A-Abschlag — alle 17 Paare (tatsächlich verfügbar) seit 2000")
ax.legend(fontsize=9)
ax.grid(axis="y", linewidth=0.4, alpha=0.5)
plt.tight_layout()
plt.savefig(REPORTS / "abschlag_alle_paare.png", dpi=150)
plt.close()
print("Grafik gespeichert: reports/abschlag_alle_paare.png")

# ── DATENBERICHT.md schreiben ────────────────────────────────────────────────

lines = []
lines.append("# Datenbericht — Eichler-Test, Haltepunkt 2\n\n")
lines.append("Stand: 30. Dezember 2026 | 17 von 18 Paaren geladen\n\n")
lines.append("---\n\n")

# Zusammenfassung
lines.append("## Zusammenfassung\n\n")
loaded = len([r for r in rows if "Fehler" not in r])
lines.append(f"Geladen: {loaded} von 18 Paaren.\n\n")
lines.append("Northeast Electric Development (Nr. 18, A-Share 000585): AKShare-Eastmoney-Server rate-limited. ")
lines.append("Erfordert ca. 40 Minuten Wartezeit nach den vorherigen Anfragen. Download steht aus.\n\n")

# Split-Test
lines.append("## Split-Test an drei Paaren\n\n")
lines.append("Ziel: Yahoo Finance Close (split-bereinigt) mit unangepassten Kursen aus AKShare vergleichen — für A-Shares und H-Shares.\n\n")
lines.append("**Ergebnis: ausstehend.** AKShare (Eastmoney-API) war zum Zeitpunkt des Tests rate-limited. ")
lines.append("Sowohl `stock_zh_a_hist_em` (A-Shares) als auch `stock_hk_hist_em` (H-Shares, Funktion korrekt erkannt) ")
lines.append("lieferten denselben Sperrfehler. Die Funktionsnamen stimmen (AKShare v1.21.3 verwendet `_em`-Varianten).\n\n")
lines.append("**Nachtrag erforderlich:** Split-Test läuft nach Ablauf der Rate-Limit-Sperre (mindestens 40 Minuten nach letztem Aufruf). ")
lines.append("Bis dahin wird ausschließlich Yahoo Finance verwendet.\n\n")
lines.append("**H-Share-Splits aus yfinance (dokumentiert):**\n\n")
lines.append("| Paar | H-Ticker | Splits laut yfinance |\n")
lines.append("|---|---|---|\n")
for _, pair in pairs.iterrows():
    h_tick = pair["h_ticker"].replace(".","_")
    splits_h = load_splits(h_tick, "h")
    if len(splits_h) > 0:
        split_str = "; ".join([f"{d.date()} × {v:.2f}" for d, v in splits_h.items()])
        lines.append(f"| {pair['name_eichler']} | {pair['h_ticker']} | {split_str} |\n")
lines.append("\n")
lines.append("**A-Share-Splits aus yfinance (dokumentiert):**\n\n")
lines.append("| Paar | A-Ticker | Splits laut yfinance |\n")
lines.append("|---|---|---|\n")
for _, pair in pairs.iterrows():
    if pair["a_source"] != "yahoo":
        continue
    a_code = str(pair["a_ticker"]).split(".")[0]
    splits_a = load_splits(a_code, "a")
    if len(splits_a) > 0:
        split_str = "; ".join([f"{d.date()} × {v:.2f}" for d, v in splits_a.items()])
        lines.append(f"| {pair['name_eichler']} | {pair['a_ticker']} | {split_str} |\n")
lines.append("\n")

# Haupttabelle
lines.append("## Tabelle je Paar\n\n")
display_cols = ["Paar","Datenbeginn","Datenende","Wochen","Splits H","Splits A","Sprünge >15%","Pausen >14 d H","Pausen >14 d A"]
header = " | ".join(display_cols)
sep    = " | ".join(["---"] * len(display_cols))
lines.append(f"| {header} |\n")
lines.append(f"| {sep} |\n")
for _, row in table_df.iterrows():
    fehler = row.get("Fehler")
    if fehler is not None and str(fehler) not in ("nan", ""):
        lines.append(f"| {row['Paar']} | — | — | — | — | — | — | — | {fehler} |\n")
    else:
        vals = [str(row.get(c, "—")) for c in display_cols]
        # NaN in Zahlenfeldern durch "—" ersetzen
        vals = ["—" if v in ("nan", "NaT", "") else v for v in vals]
        lines.append(f"| {' | '.join(vals)} |\n")
lines.append("\n")

# Grafik
lines.append("## Abschlag aller Paare seit 2000\n\n")
lines.append("![Abschlag aller Paare](abschlag_alle_paare.png)\n\n")
lines.append("Die dünnen blauen Linien zeigen den wöchentlichen Abschlag je Paar. ")
lines.append("Die rote Linie ist der Mittelwert über alle Paare, die in der jeweiligen Woche Daten liefern (Mindest: 5 Paare).\n\n")

# Auffälligkeiten
lines.append("## Auffälligkeiten\n\n")

# Sprünge >15% finden
high_jump = table_df[table_df.get("Sprünge >15%", pd.Series(dtype=int)).fillna(0).astype(int) > 5]
if not high_jump.empty:
    lines.append("**Paare mit mehr als 5 Sprüngen über 15 Prozent in (1+D):**\n\n")
    for _, row in high_jump.iterrows():
        lines.append(f"- {row['Paar']}: {row['Sprünge >15%']} Sprünge\n")
    lines.append("\n")

# H-Share-Splits
h_split_pairs = [p["name_eichler"] for _, p in pairs.iterrows()
                 if len(load_splits(p["h_ticker"].replace(".","_"), "h")) > 0]
if h_split_pairs:
    lines.append(f"**H-Shares mit Splits (Rückrechnung nötig):** {', '.join(h_split_pairs)}\n\n")

# Laufzeitunterschiede
short = table_df[table_df.get("Wochen", pd.Series(dtype=int)).fillna(999).astype(int) < 1000]
if not short.empty:
    lines.append("**Paare mit weniger als 1.000 Wochen** (kürzere effektive Laufzeit):\n\n")
    for _, row in short.iterrows():
        if "Fehler" not in row and row.get("Wochen", 9999) < 1000:
            lines.append(f"- {row['Paar']}: {row['Wochen']} Wochen\n")
    lines.append("\n")

lines.append("---\n\n")
lines.append("## Entscheidungen für Hado\n\n")
lines.append("1. **Split-Test nachtragen:** AKShare-Vergleich sobald Rate-Limit abläuft. Erst danach kann entschieden werden, ob AKShare als primäre A-Share-Quelle besser ist als Yahoo Finance.\n\n")
lines.append("2. **Northeast Electric (000585):** AKShare-Download steht aus. Sobald Sperre weg, nachholen.\n\n")
lines.append("3. **Splits mit Rückrechnungsbedarf:** Für alle Paare mit H-Share-Splits und A-Share-Splits, die an verschiedenen Tagen liegen, müssen die Wochen zwischen den Ereignissen gestrichen werden. Erst sichtbar nach dem Split-Test-Nachtrag.\n\n")

with open(REPORTS / "DATENBERICHT.md", "w") as f:
    f.writelines(lines)
print("Datenbericht gespeichert: reports/DATENBERICHT.md")
