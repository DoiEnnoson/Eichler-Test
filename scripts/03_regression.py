"""
03_regression.py  —  Rollierende OLS nach Eichler (Fassung A) + Kontrolle gegen Table 1

Fassung A: Schätzfenster [t-52, t-1]. Look-ahead erlaubt (wie Eichler).
Eichlers Zeitraum: alle t wo Zielkurs t+k bis EICHLER_END liegt.

Ausgabe:
  reports/KONTROLLE_EICHLER.md
  data/processed/doc_stats_A.csv
  data/processed/discounts.csv
"""

import pandas as pd
import numpy as np
from pathlib import Path
import warnings

warnings.filterwarnings("ignore")

RAW       = Path("data/raw")
PROCESSED = Path("data/processed")
REPORTS   = Path("reports")
PROCESSED.mkdir(parents=True, exist_ok=True)

HORIZONS      = [4, 8, 26, 52, 104, 260]   # Wochen
HORIZON_NAMES = ["1 Monat", "2 Monate", "6 Monate", "1 Jahr", "2 Jahre", "5 Jahre"]
TRAIN_WINDOW  = 52
MIN_OBS       = 20
EICHLER_END   = pd.Timestamp("2009-04-01")
ZERO_THR      = 0.0001    # |LHS| < threshold → Dollarbindungs-Woche

# Eichlers Table-1-Mittelwerte (17 Paare)
EICHLER_TABLE1 = {4: 0.476, 8: 0.489, 26: 0.520, 52: 0.518, 104: 0.603, 260: 0.666}

pairs = pd.read_csv("config/pairs.csv")

# ── Hilfsfunktionen ──────────────────────────────────────────────────────────

def load_prices(code, side):
    fname = RAW / f"{side}_{str(code).replace('.','_')}.csv"
    if not fname.exists():
        return None
    df = pd.read_csv(fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    if "Volume" in df.columns:
        df = df[df["Volume"] > 0]
    return df["Close"]


def load_fred(fname):
    df = pd.read_csv(RAW / fname, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    s = df["rate"].replace(".", np.nan).dropna().astype(float)
    return s


def build_weekly(prices_h, prices_a, cny, hkd):
    """
    Baut wöchentliche D-Reihe. Index = echtes Datum (Mittwoch oder letzter gültiger Tag).
    """
    df = pd.DataFrame({"h": prices_h, "a": prices_a,
                       "cny": cny, "hkd": hkd}).dropna()
    df["dow"] = df.index.dayofweek
    iso = df.index.to_series().dt.isocalendar()
    df["yw"] = iso["year"].astype(str) + "-" + iso["week"].astype(str).str.zfill(2)

    rows = []
    for yw, grp in df.groupby("yw"):
        row = grp[grp["dow"] == 2].iloc[-1] if 2 in grp["dow"].values else grp.iloc[-1]
        d_val = (float(row["h"]) / float(row["hkd"])) / \
                (float(row["a"]) / float(row["cny"])) - 1
        rows.append({"date": row.name, "D": d_val})

    if not rows:
        return pd.Series(dtype=float, name="D")
    wdf = pd.DataFrame(rows).set_index("date").sort_index()["D"].dropna()
    return wdf


def ols_simple(x, y):
    """OLS: y = a + b*x. Gibt (a, b) zurück."""
    n = len(x)
    if n < 2:
        return np.nan, np.nan
    xm, ym = x.mean(), y.mean()
    b = np.sum((x - xm) * (y - ym)) / np.sum((x - xm) ** 2) if np.sum((x - xm) ** 2) > 0 else 0.0
    a = ym - b * xm
    return a, b


def compute_doc(predictions, actuals, zero_thr=ZERO_THR):
    """DoC über alle Paare (Dicts). Gibt (doc_all, doc_nonzero, n_all, n_nonzero, n_zero)."""
    preds = np.array(predictions)
    acts  = np.array(actuals)
    nonzero = np.abs(acts) > zero_thr
    n_all     = len(preds)
    n_nonzero = nonzero.sum()
    n_zero    = n_all - n_nonzero
    if n_all == 0:
        return np.nan, np.nan, 0, 0, 0
    doc_all = (np.sign(preds) == np.sign(acts)).mean()
    doc_nz  = (np.sign(preds[nonzero]) == np.sign(acts[nonzero])).mean() if n_nonzero > 0 else np.nan
    return doc_all, doc_nz, n_all, n_nonzero, n_zero


# ── Wechselkurse laden ───────────────────────────────────────────────────────

cny_raw = load_fred("fred_cny_usd.csv")
hkd_raw = load_fred("fred_hkd_usd.csv")
all_days = pd.date_range(cny_raw.index.min(), cny_raw.index.max(), freq="D")
cny = cny_raw.reindex(all_days).ffill(limit=5)
hkd = hkd_raw.reindex(all_days).ffill(limit=5)

# CNY als Wochenserie (Mittwoch, ffill innerhalb der Woche)
cny_weekly = cny.resample("W-WED").last().ffill(limit=1)

# ── Abschläge je Paar laden / berechnen ─────────────────────────────────────

print("Berechne wöchentliche Abschläge...")
D_all = {}

for _, pair in pairs.iterrows():
    name   = pair["name_eichler"]
    h_tick = pair["h_ticker"]
    a_code = str(pair["a_ticker"]).split(".")[0]

    h_prices = load_prices(h_tick.replace(".", "_"), "h")
    a_prices = load_prices(a_code, "a")
    if h_prices is None or a_prices is None:
        print(f"  {name}: Daten fehlen, überspringe")
        continue

    d_series = build_weekly(h_prices, a_prices, cny, hkd)
    if d_series.empty:
        print(f"  {name}: keine Wochenwerte")
        continue
    D_all[name] = d_series
    print(f"  {name}: {len(d_series)} Wochen ({d_series.index[0].date()} bis {d_series.index[-1].date()})")

# Abschläge als CSV speichern
disc_df = pd.DataFrame(D_all)
disc_df.index.name = "date"
disc_df.to_csv(PROCESSED / "discounts.csv")
print(f"\ndiscounts.csv: {disc_df.shape[1]} Paare, {len(disc_df)} Wochen")

# ── Rollierende OLS (Fassung A, Eichler-Zeitraum) ───────────────────────────

print("\nRollierende OLS (Fassung A)...")

# LHS-Reihe für CNY: [S(t+k)-S(t)]/S(t) - [S(t-1+k)-S(t-1)]/S(t-1)
# S = CNY/USD (DEXCHUS: CNY per USD)
# Wir brauchen S als Wochenserie mit echtem Index

# CNY auf Wochenbasis (Mittwoch) für alle verfügbaren Daten
cny_w = cny.resample("W-WED").last().ffill(limit=2).dropna()

def lhs(S, t_idx, k):
    """LHS von Gleichung (5) für Stichtag t_idx und Horizont k Wochen."""
    # Positionen im cny_w Index
    pos_t = cny_w.index.get_indexer([t_idx], method="nearest")[0]
    if pos_t < 1 or pos_t + k >= len(cny_w) or pos_t - 1 + k >= len(cny_w):
        return np.nan
    St    = cny_w.iloc[pos_t]
    St1   = cny_w.iloc[pos_t - 1]
    Stk   = cny_w.iloc[pos_t + k]
    St1k  = cny_w.iloc[pos_t - 1 + k]
    if St == 0 or St1 == 0:
        return np.nan
    return (Stk - St) / St - (St1k - St1) / St1


# Für jedes Paar, jeden Horizont: Prognosen sammeln
# Ergebnis: dict[pair][k] = [(pred, actual), ...]
results = {name: {k: {"preds": [], "acts": []} for k in HORIZONS} for name in D_all}
results_const = {name: {k: {"preds": [], "acts": []} for k in HORIZONS} for name in D_all}

for name, d_series in D_all.items():
    # ΔD-Reihe
    delta_d = d_series.diff().dropna()

    for k in HORIZONS:
        for i in range(TRAIN_WINDOW, len(d_series)):
            t_date = d_series.index[i]

            # Nur Eichler-Zeitraum: Zielkurs t+k muss vor EICHLER_END liegen
            # Für Fassung A: Zielkurs = t + k Wochen
            # Approximation: k Wochen = k * 7 Tage
            t_plus_k = t_date + pd.Timedelta(weeks=k)
            if t_plus_k > EICHLER_END:
                continue

            # LHS berechnen
            act = lhs(cny_w, t_date, k)
            if np.isnan(act):
                continue

            # Trainingsdaten [t-52, t-1]
            train_dates = d_series.index[max(0, i - TRAIN_WINDOW):i]
            x_train = []
            y_train = []
            for td in train_dates:
                dd = delta_d.get(td, np.nan)
                if np.isnan(dd):
                    continue
                # LHS für Trainingswoche
                td_pos = list(d_series.index).index(td)
                td_plus_k = td + pd.Timedelta(weeks=k)
                y_act = lhs(cny_w, td, k)
                if np.isnan(y_act) or np.isnan(dd):
                    continue
                x_train.append(dd)
                y_train.append(y_act)

            if len(x_train) < MIN_OBS:
                continue

            x_arr = np.array(x_train)
            y_arr = np.array(y_train)

            # Volle Regression: pred = a + b * ΔD(t)
            a_hat, b_hat = ols_simple(x_arr, y_arr)
            dd_t = delta_d.get(t_date, np.nan)
            if np.isnan(dd_t) or np.isnan(a_hat):
                continue
            pred_full = a_hat + b_hat * dd_t
            results[name][k]["preds"].append(pred_full)
            results[name][k]["acts"].append(act)

            # Nur-Konstante-Modell: pred = mean(y_train)
            pred_const = np.mean(y_arr)
            results_const[name][k]["preds"].append(pred_const)
            results_const[name][k]["acts"].append(act)

# ── DoC berechnen ────────────────────────────────────────────────────────────

print("Berechne DoC...")

rows_doc = []
for k, kname in zip(HORIZONS, HORIZON_NAMES):
    all_preds, all_acts = [], []
    all_preds_c, all_acts_c = [], []
    per_pair = []

    for name in D_all:
        p = results[name][k]["preds"]
        a = results[name][k]["acts"]
        if len(p) < 5:
            per_pair.append({"Paar": name, "Horizont": kname, "n": len(p),
                             "DoC": np.nan, "DoC_nonzero": np.nan})
            continue
        d_all, d_nz, n, n_nz, n_z = compute_doc(p, a)
        per_pair.append({"Paar": name, "Horizont": kname, "n": n,
                         "DoC": round(d_all, 3), "DoC_nonzero": round(d_nz, 3)})
        all_preds.extend(p)
        all_acts.extend(a)

        pc = results_const[name][k]["preds"]
        ac = results_const[name][k]["acts"]
        all_preds_c.extend(pc)
        all_acts_c.extend(ac)

    # Mittelwert-DoC über alle Paare (wie Eichler Table 1)
    pair_docs = [r["DoC"] for r in per_pair if not np.isnan(r.get("DoC", np.nan))]
    mean_doc = np.mean(pair_docs) if pair_docs else np.nan

    # Gepoolte DoC
    doc_pool, doc_pool_nz, n_pool, n_pool_nz, n_pool_z = compute_doc(all_preds, all_acts)
    doc_const, doc_const_nz, _, _, _ = compute_doc(all_preds_c, all_acts_c)

    rows_doc.append({
        "Horizont":       kname,
        "k":              k,
        "Eichler":        EICHLER_TABLE1[k],
        "Unser_Mittel":   round(mean_doc, 3) if not np.isnan(mean_doc) else "—",
        "Gepoolte_DoC":   round(doc_pool, 3) if not np.isnan(doc_pool) else "—",
        "NurKonstante":   round(doc_const, 3) if not np.isnan(doc_const) else "—",
        "n_Prognosen":    n_pool,
        "n_Dollarbindung": n_pool_z,
        "Abw_pp":         round((mean_doc - EICHLER_TABLE1[k]) * 100, 1) if not np.isnan(mean_doc) else "—",
    })

doc_df = pd.DataFrame(rows_doc)
doc_df.to_csv(PROCESSED / "doc_stats_A.csv", index=False)

# Per-Paar-Tabelle für KONTROLLE_EICHLER.md
pair_rows_all = []
for k, kname in zip(HORIZONS, HORIZON_NAMES):
    for name in D_all:
        p = results[name][k]["preds"]
        a = results[name][k]["acts"]
        if len(p) >= 5:
            d_all, d_nz, n, n_nz, n_z = compute_doc(p, a)
            pair_rows_all.append({
                "Paar": name, "Horizont": kname, "k": k,
                "n": n, "DoC": round(d_all, 3), "DoC_nonzero": round(d_nz, 3)
            })

pair_doc_df = pd.DataFrame(pair_rows_all)

# ── KONTROLLE_EICHLER.md ─────────────────────────────────────────────────────

lines = []
lines.append("# Kontrolle gegen Eichler Table 1\n\n")
lines.append("Fassung A (Eichler-Methode, Look-ahead erlaubt). ")
lines.append(f"Eichlers Zeitraum: Zielkurse bis {EICHLER_END.date()}.\n\n")
lines.append("DoC = Anteil korrekt vorhergesagter Richtungen.\n")
lines.append("DoC_nonzero = wie DoC, ohne Wochen mit CNY-Stillstand (|LHS| < 0,01 Prozent).\n\n")

# Vergleichstabelle
lines.append("## Vergleich mit Eichlers Table 1\n\n")
lines.append("| Horizont | Eichler | Unser Mittel | Gepoolte DoC | Nur Konstante | n | n Dollarbindung | Abw. (pp) |\n")
lines.append("|---|---|---|---|---|---|---|---|\n")

bestanden = True
for _, row in doc_df.iterrows():
    abw = row["Abw_pp"]
    flag = ""
    if abw != "—":
        if abs(float(abw)) > 5:
            flag = " !"
            bestanden = False
    lines.append(
        f"| {row['Horizont']} | {row['Eichler']:.3f} | {row['Unser_Mittel']} | "
        f"{row['Gepoolte_DoC']} | {row['NurKonstante']} | {row['n_Prognosen']} | "
        f"{row['n_Dollarbindung']} | {abw}{flag} |\n"
    )

lines.append("\n")
if bestanden:
    lines.append("**Ergebnis: Kontrolle bestanden.** Alle Horizonte weichen weniger als 5 Prozentpunkte ab.\n\n")
else:
    lines.append("**Ergebnis: Mindestens ein Horizont weicht mehr als 5 Prozentpunkte ab (markiert mit !).**\n\n")
    lines.append("Prüfkaskade: (1) Close statt Adj Close? (2) Stichtag stimmt? (3) Erste Differenzen? (4) CNY/USD-Reihe korrekt?\n\n")

# Trefferquote je Paar
lines.append("## Trefferquote je Paar und Horizont\n\n")
# Pivot: Paare als Zeilen, Horizonte als Spalten
if not pair_doc_df.empty:
    pivot = pair_doc_df.pivot(index="Paar", columns="Horizont", values="DoC")
    # Spalten in richtiger Reihenfolge
    ordered_cols = [n for n in HORIZON_NAMES if n in pivot.columns]
    pivot = pivot[ordered_cols]
    lines.append("| Paar | " + " | ".join(ordered_cols) + " |\n")
    lines.append("|---" * (len(ordered_cols) + 1) + "|\n")
    for paar, prow in pivot.iterrows():
        vals = [f"{v:.3f}" if not np.isnan(v) else "—" for v in prow]
        lines.append(f"| {paar} | " + " | ".join(vals) + " |\n")
    lines.append("\n")

# Mittelzeile
lines.append("**Mittelwert je Horizont (unsere Berechnung):**\n\n")
lines.append("| " + " | ".join(HORIZON_NAMES) + " |\n")
lines.append("|" + "---|" * len(HORIZON_NAMES) + "\n")
our_means = []
for k, kname in zip(HORIZONS, HORIZON_NAMES):
    row = doc_df[doc_df["k"] == k].iloc[0] if len(doc_df[doc_df["k"] == k]) > 0 else None
    our_means.append(str(row["Unser_Mittel"]) if row is not None else "—")
lines.append("| " + " | ".join(our_means) + " |\n\n")

lines.append("**Eichler (Table 1):**\n\n")
lines.append("| " + " | ".join(HORIZON_NAMES) + " |\n")
lines.append("|" + "---|" * len(HORIZON_NAMES) + "\n")
eichler_vals = [f"{EICHLER_TABLE1[k]:.3f}" for k in HORIZONS]
lines.append("| " + " | ".join(eichler_vals) + " |\n\n")

lines.append("---\n\n")
lines.append(f"Datengrundlage: {len(D_all)} Paare, Fassung A, Schätzfenster 52 Wochen, Mindestbeobachtungen {MIN_OBS}.\n")

with open(REPORTS / "KONTROLLE_EICHLER.md", "w") as f:
    f.writelines(lines)

print(f"\nKONTROLLE_EICHLER.md gespeichert.")
print(f"doc_stats_A.csv gespeichert.")
