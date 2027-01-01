"""
02_discounts.py  —  Abschläge berechnen, DATENBERICHT.md + Grafik erzeugen

Regeln (Stand: 30.12.2026):
- Kurstag gilt nur wenn Volume > 0 auf BEIDEN Seiten (H und A).
  Yahoo trägt an Pausentagen den letzten bekannten Kurs ein; diese Tage fliegen raus.
- Stichtag je Woche: Mittwoch. Fallback: letzter gültiger Tag der Woche.
- Wochenwert = echter Schlusskurs am Stichtag. Kein Auffüllen.
- Fehlende FRED-Werte: letzter verfügbarer davor (ffill max 5 Tage).
- ΔD: D(t) − D(t−1) über aufeinanderfolgenden echten Wochen.
  Eine fehlende Woche bricht die Sequenz nicht — nach einer Pause wird zum
  letzten verfügbaren Wochenwert verglichen.
- Sprünge > 15 Prozent in (1+D) als CSV exportiert; Top 10 im Bericht.
- Splits: nur asymmetrische Splits (eine Seite, nicht beide) auflisten.
  Keine Rückrechnung in der Hauptberechnung — gleiche Splits kürzen sich heraus.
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

def load_prices(ticker_or_code, side):
    """Lädt Tageskurse aus data/raw/. side: 'h' oder 'a'."""
    fname = RAW / f"{side}_{str(ticker_or_code).replace('.','_')}.csv"
    if not fname.exists():
        return None
    df = pd.read_csv(fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    # Volume > 0 — nur echte Handelstage
    if "Volume" in df.columns:
        df = df[df["Volume"] > 0]
    return df["Close"].rename(ticker_or_code)


def load_fred(fname):
    df = pd.read_csv(RAW / fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    s = df["rate"].replace(".", np.nan).dropna().astype(float)
    return s


def load_splits(code, side):
    fname = RAW / f"splits_{side}_{str(code).replace('.','_')}.csv"
    if not fname.exists():
        return pd.Series(dtype=float, name="ratio")
    df = pd.read_csv(fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df.iloc[:, 0]


def weekly_discounts(prices_h, prices_a, cny, hkd):
    """
    Gibt DataFrame mit Spalten [date, D] zurück.
    'date' ist das echte Datum des Stichtags (Mittwoch oder letzter gültiger Tag).
    Volume-Filter ist bereits in prices_h / prices_a angewendet.
    """
    df = pd.DataFrame({"h": prices_h, "a": prices_a,
                       "cny": cny, "hkd": hkd}).dropna()

    df["dow"] = df.index.dayofweek   # 0=Mo, 2=Mi, 4=Fr
    # ISO-Jahr + ISO-Woche als Gruppierschlüssel (nur für groupby, nicht als Index)
    iso = df.index.to_series().dt.isocalendar()
    df["yw"] = iso["year"].astype(str) + "-" + iso["week"].astype(str).str.zfill(2)

    rows = []
    for yw, grp in df.groupby("yw"):
        if 2 in grp["dow"].values:
            row = grp[grp["dow"] == 2].iloc[-1]
        else:
            row = grp.iloc[-1]
        d_val = (float(row["h"]) / float(row["hkd"])) / \
                (float(row["a"]) / float(row["cny"])) - 1
        rows.append({"date": row.name, "D": d_val})

    if not rows:
        return pd.DataFrame(columns=["date", "D"])

    wdf = pd.DataFrame(rows).set_index("date").sort_index()
    wdf = wdf.dropna()
    return wdf


def detect_removed_days(prices_h_raw, prices_a_raw, prices_h_filt, prices_a_filt):
    """Zählt entfernte Tage (Volume=0) und längste Pause."""
    removed_h = len(prices_h_raw) - len(prices_h_filt) if prices_h_raw is not None else 0
    removed_a = len(prices_a_raw) - len(prices_a_filt) if prices_a_raw is not None else 0

    def longest_pause(prices):
        if prices is None or len(prices) < 2:
            return 0
        idx = prices.dropna().index.sort_values()
        if len(idx) < 2:
            return 0
        gaps = (idx[1:] - idx[:-1]).days
        return int(gaps.max()) if len(gaps) > 0 else 0

    return removed_h, removed_a, longest_pause(prices_h_filt), longest_pause(prices_a_filt)


def detect_jumps(wdf, threshold=0.15):
    """
    Zählt und gibt Wochen zurück, in denen sich (1+D) um mehr als threshold ändert.
    Gibt DataFrame zurück: [date_prev, date_curr, D_prev, D_curr, change_pct]
    """
    if wdf.empty or len(wdf) < 2:
        return pd.DataFrame()
    one_plus = 1 + wdf["D"]
    ratio = one_plus / one_plus.shift(1)
    chg = ratio - 1
    mask = chg.abs() > threshold
    if not mask.any():
        return pd.DataFrame()
    dates_curr = wdf.index[mask]
    dates_prev = [wdf.index[wdf.index.get_loc(d) - 1] for d in dates_curr]
    rows = []
    for dp, dc in zip(dates_prev, dates_curr):
        rows.append({
            "date_prev": dp.date(),
            "date_curr": dc.date(),
            "D_prev":    round(wdf.loc[dp, "D"], 6),
            "D_curr":    round(wdf.loc[dc, "D"], 6),
            "change_pct": round(chg.loc[dc] * 100, 2),
        })
    return pd.DataFrame(rows)


def asymmetric_splits(splits_h, splits_a):
    """
    Gibt Splits zurück, die nur auf einer Seite vorkommen (asymmetrisch).
    'Gleich' = innerhalb 7 Tage und gleichem Faktor.
    """
    result = []
    if splits_h.empty and splits_a.empty:
        return result
    # Splits H prüfen
    for dt, factor in splits_h.items():
        matched = False
        if not splits_a.empty:
            close_a = splits_a[
                (splits_a.index >= dt - pd.Timedelta(days=7)) &
                (splits_a.index <= dt + pd.Timedelta(days=7))
            ]
            if not close_a.empty and abs(close_a.iloc[0] - factor) < 0.1:
                matched = True
        if not matched:
            result.append({"side": "H", "date": dt.date(), "factor": factor})
    # Splits A prüfen
    for dt, factor in splits_a.items():
        matched = False
        if not splits_h.empty:
            close_h = splits_h[
                (splits_h.index >= dt - pd.Timedelta(days=7)) &
                (splits_h.index <= dt + pd.Timedelta(days=7))
            ]
            if not close_h.empty and abs(close_h.iloc[0] - factor) < 0.1:
                matched = True
        if not matched:
            result.append({"side": "A", "date": dt.date(), "factor": factor})
    return result


# ── Wechselkurse laden + ffill ───────────────────────────────────────────────

cny_raw = load_fred("fred_cny_usd.csv")
hkd_raw = load_fred("fred_hkd_usd.csv")

all_days = pd.date_range(cny_raw.index.min(), cny_raw.index.max(), freq="D")
cny = cny_raw.reindex(all_days).ffill(limit=5)
hkd = hkd_raw.reindex(all_days).ffill(limit=5)

# ── Schleife über alle Paare ─────────────────────────────────────────────────

report_rows   = []
weekly_all    = {}     # name → wdf mit echten Daten
jumps_all     = {}     # name → jumps DataFrame

for _, pair in pairs.iterrows():
    name   = pair["name_eichler"]
    h_tick = pair["h_ticker"]
    a_tick = str(pair["a_ticker"])
    a_code = a_tick.split(".")[0]

    # Rohdaten ohne Volume-Filter (für Differenz-Berechnung)
    def load_raw(code, side):
        fname = RAW / f"{side}_{str(code).replace('.','_')}.csv"
        if not fname.exists():
            return None
        df = pd.read_csv(fname, index_col=0, parse_dates=True)
        df.index = pd.to_datetime(df.index).tz_localize(None)
        return df["Close"]

    h_prices_raw = load_raw(h_tick.replace(".", "_"), "h")
    a_prices_raw = load_raw(a_code, "a")
    h_prices = load_prices(h_tick.replace(".", "_"), "h")
    a_prices = load_prices(a_code, "a")

    if h_prices is None:
        report_rows.append({"Paar": name, "Fehler": "H-Kurs fehlt"})
        continue
    if a_prices is None:
        report_rows.append({"Paar": name, "Fehler": "A-Kurs fehlt"})
        continue

    splits_h = load_splits(h_tick.replace(".", "_"), "h")
    splits_a = load_splits(a_code, "a")

    # Statistiken
    rem_h, rem_a, pause_h, pause_a = detect_removed_days(
        h_prices_raw, a_prices_raw, h_prices, a_prices)

    if rem_h == 0 and rem_a == 0:
        pass  # Prüfung nach Schleife

    wdf   = weekly_discounts(h_prices, a_prices, cny, hkd)
    jumps = detect_jumps(wdf)
    asym  = asymmetric_splits(splits_h, splits_a)

    weekly_all[name] = wdf
    jumps_all[name]  = jumps

    h_start = h_prices.dropna().index.min().date()
    h_end   = h_prices.dropna().index.max().date()
    a_start = a_prices.dropna().index.min().date()
    a_end   = a_prices.dropna().index.max().date()
    start   = max(h_start, a_start)
    end     = min(h_end,   a_end)

    report_rows.append({
        "Paar":           name,
        "Datenbeginn":    str(start),
        "Datenende":      str(end),
        "Wochen":         len(wdf),
        "Rem. H":         rem_h,
        "Rem. A":         rem_a,
        "Längste Pause H": pause_h,
        "Längste Pause A": pause_a,
        "Sprünge >15%":   len(jumps),
        "Asym. Splits":   len(asym),
        "Split-Details":  "; ".join(f"{s['side']} {s['date']} ×{s['factor']:.2f}" for s in asym),
    })

table_df = pd.DataFrame(report_rows)

# ── Prüfung: Wurden überhaupt Tage entfernt? ────────────────────────────────

total_rem = table_df.get("Rem. H", pd.Series([0])).fillna(0).astype(int).sum() + \
            table_df.get("Rem. A", pd.Series([0])).fillna(0).astype(int).sum()
if total_rem == 0:
    print("HINWEIS: Kein einziger Tag wurde wegen Volume=0 entfernt.")
    print("Yahoo scheint für alle Paare tatsächliche Volume-Daten zu liefern.")
    print("Volume-Filter aktiv, aber wirkungslos. Bitte manuell prüfen.")

# ── Jumps-CSV exportieren ────────────────────────────────────────────────────

all_jumps = []
for name, jdf in jumps_all.items():
    if jdf.empty:
        continue
    jdf = jdf.copy()
    jdf.insert(0, "Paar", name)
    all_jumps.append(jdf)

if all_jumps:
    jumps_csv = pd.concat(all_jumps, ignore_index=True)
    jumps_csv = jumps_csv.sort_values("change_pct", key=abs, ascending=False)
    jumps_csv.to_csv(REPORTS / "sprünge_alle_paare.csv", index=False)
    print(f"Sprünge-CSV: {len(jumps_csv)} Einträge gespeichert.")

# ── Grafik ───────────────────────────────────────────────────────────────────

fig, ax = plt.subplots(figsize=(14, 7))

for name, wdf in weekly_all.items():
    if wdf.empty:
        continue
    ax.plot(wdf.index, wdf["D"].values,
            linewidth=0.5, alpha=0.5, color="#1a6b9a")

# Mittelwert
all_dates = sorted(set.union(*[set(w.index) for w in weekly_all.values() if not w.empty]))
mean_dates, mean_vals = [], []
for d in all_dates:
    vals = [w.loc[d, "D"] for w in weekly_all.values() if d in w.index]
    if len(vals) >= 5:
        mean_dates.append(d)
        mean_vals.append(np.mean(vals))

if mean_dates:
    ax.plot(mean_dates, mean_vals, linewidth=2, color="#c0392b",
            label="Mittelwert (mind. 5 Paare)", zorder=5)

ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
ax.xaxis.set_major_locator(mdates.YearLocator(2))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_ylabel("H/A-Abschlag D")
n_valid = sum(1 for r in report_rows if "Fehler" not in r)
ax.set_title(f"H/A-Abschlag — {n_valid} Paare seit 2000 (Volume-gefiltert)")
ax.legend(fontsize=9)
ax.grid(axis="y", linewidth=0.4, alpha=0.5)
plt.tight_layout()
plt.savefig(REPORTS / "abschlag_alle_paare.png", dpi=150)
plt.close()

# ── DATENBERICHT.md schreiben ────────────────────────────────────────────────

n_loaded = sum(1 for r in report_rows if "Fehler" not in r)
n_total  = len(report_rows)

lines = []
lines.append("# Datenbericht — Eichler-Test, Haltepunkt 2 (aktualisiert)\n\n")
lines.append(f"Stand: 30. Dezember 2026 | {n_loaded} von {n_total} Paaren geladen\n\n")
lines.append("Kurstag zählt nur wenn Volume > 0 auf beiden Seiten. ")
lines.append("Yahoo-Pausentage (alter Kurs, kein Handel) werden entfernt.\n\n")
lines.append("---\n\n")

# Haupttabelle
display_cols = ["Paar", "Datenbeginn", "Datenende", "Wochen",
                "Rem. H", "Rem. A", "Längste Pause H", "Längste Pause A",
                "Sprünge >15%", "Asym. Splits"]
lines.append("## Tabelle je Paar\n\n")
lines.append("| " + " | ".join(display_cols) + " |\n")
lines.append("| " + " | ".join(["---"] * len(display_cols)) + " |\n")

for _, row in table_df.iterrows():
    fehler = row.get("Fehler")
    if pd.notna(fehler) and str(fehler) not in ("nan", ""):
        lines.append(f"| {row['Paar']} | — | — | — | — | — | — | — | — | {fehler} |\n")
    else:
        vals = []
        for c in display_cols:
            v = row.get(c, "—")
            vals.append("—" if str(v) in ("nan", "NaT", "") else str(v))
        lines.append("| " + " | ".join(vals) + " |\n")

lines.append("\n")

# Volume-Prüfung
if total_rem == 0:
    lines.append("**Volume-Filter:** Kein einziger Tag wurde entfernt. ")
    lines.append("Yahoo liefert offenbar nur echte Handelstage (Volume > 0 überall). ")
    lines.append("Der Filter ist aktiv, bleibt aber wirkungslos.\n\n")
else:
    lines.append(f"**Volume-Filter:** Insgesamt {total_rem} Tage wegen Volume = 0 entfernt.\n\n")

# Asymmetrische Splits
asym_rows = table_df[table_df.get("Asym. Splits", pd.Series(0)).fillna(0).astype(int) > 0]
if not asym_rows.empty:
    lines.append("## Asymmetrische Splits (nur eine Seite)\n\n")
    lines.append("Diese Splits verschieben die Höhe des Abschlags. ")
    lines.append("Für die Grafik: Kurse der betreffenden Seite vor dem Datum × Faktor korrigieren.\n\n")
    lines.append("| Paar | Split-Details |\n")
    lines.append("|---|---|\n")
    for _, row in asym_rows.iterrows():
        lines.append(f"| {row['Paar']} | {row.get('Split-Details', '—')} |\n")
    lines.append("\n")

# Top-10-Sprünge
if all_jumps:
    top10 = jumps_csv.head(10).copy()
    lines.append("## Sprünge über 15 Prozent — Top 10\n\n")
    lines.append("Vollständige Liste: `reports/sprünge_alle_paare.csv`\n\n")
    lines.append("| Paar | Vorwoche | Aktuelle Woche | D vorher | D nachher | Änderung % | Vermutliche Ursache |\n")
    lines.append("|---|---|---|---|---|---|---|\n")
    for _, jrow in top10.iterrows():
        chg = jrow["change_pct"]
        # Automatische Ursachenvermutung
        dp = pd.Timestamp(jrow["date_prev"])
        if dp.year <= 2005:
            cause = "Vorfloat-Periode, starke Yuan-Bindung"
        elif 2008 <= dp.year <= 2009:
            cause = "Finanzkrise"
        elif 2015 <= dp.year <= 2016:
            cause = "Abwertungsschock Aug. 2015"
        elif 2020 <= dp.year <= 2021:
            cause = "Covid-19"
        else:
            cause = "prüfen"
        lines.append(f"| {jrow['Paar']} | {jrow['date_prev']} | {jrow['date_curr']} | "
                     f"{jrow['D_prev']:.4f} | {jrow['D_curr']:.4f} | {chg:.1f} | {cause} |\n")
    lines.append("\n")

# Grafik
lines.append("## Abschlag aller Paare seit 2000\n\n")
lines.append("![Abschlag aller Paare](abschlag_alle_paare.png)\n\n")

# Entscheidungen
lines.append("---\n\n")
lines.append("## Offene Entscheidungen\n\n")
lines.append("1. Split-Test (AKShare vs. Yahoo): Ausstehend bis AKShare-Sperre aufgehoben.\n\n")
lines.append("2. Northeast Electric (000585): Vorerst weggelassen, Rechnung läuft mit 17 Paaren.\n\n")
lines.append("3. Rohkurse-Cache: Offen.\n\n")

with open(REPORTS / "DATENBERICHT.md", "w") as f:
    f.writelines(lines)

print(f"\nDATENBERICHT.md gespeichert ({n_loaded}/{n_total} Paare).")
print("Grafik: reports/abschlag_alle_paare.png")
print("Sprünge-CSV: reports/sprünge_alle_paare.csv")
