"""
03_regression.py  —  Rollierende OLS nach Eichler + Schritt 5

Fassung A: Schätzfenster [t-52, t-1]. Look-ahead erlaubt (wie Eichler).
Fassung B: Schätzfenster [t-k-51, t-k]. Kein Look-ahead (echtzeit-fair).

Eichlers Zeitraum: Zielkurse 21.07.2005 bis 25.02.2009 (~125 Prognosen je Aktie).
LHS: konsekutive echte Stichtage aus der D-Reihe, kein Nearest-Neighbor.

Schritt 5:
  Periode I:  01.03.2009 bis 16.11.2014 (vor Stock Connect)
  Periode II: 17.11.2014 bis 30.12.2026 (ab Stock Connect)

Ausgabe:
  reports/KONTROLLE_EICHLER.md
  reports/ERGEBNIS_BIS_HEUTE.md
  data/processed/doc_stats_A.csv
"""

import bisect
import numpy as np
import pandas as pd
from pathlib import Path
import warnings

warnings.filterwarnings("ignore")

PROCESSED = Path("data/processed")
RAW       = Path("data/raw")
REPORTS   = Path("reports")
PROCESSED.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(exist_ok=True)

HORIZONS      = [4, 8, 26, 52, 104, 260]
HORIZON_NAMES = {4: "1 Monat", 8: "2 Monate", 26: "6 Monate",
                 52: "1 Jahr", 104: "2 Jahre", 260: "5 Jahre"}
TRAIN_WINDOW  = 52
MIN_OBS       = 20
ZERO_THR      = 1e-4   # |LHS| kleiner → Dollarbindungs-Woche

EICHLER_START = pd.Timestamp("2005-07-21")   # CNY-Float-Start
EICHLER_END   = pd.Timestamp("2009-02-25")   # Eichlers Datenende
P1_START      = pd.Timestamp("2009-03-01")
P1_END        = pd.Timestamp("2014-11-16")   # Vortag Stock Connect
P2_START      = pd.Timestamp("2014-11-17")   # Stock Connect
P2_END        = pd.Timestamp("2026-12-30")

EICHLER_TABLE1 = {4: 0.476, 8: 0.489, 26: 0.520, 52: 0.518, 104: 0.603, 260: 0.666}

# Hados unabhängige Nachrechnung — 1pp-Gate bezieht sich auf diese Werte
HADO_CHECK_MIT  = {4: 0.486, 8: 0.506, 26: 0.521, 52: 0.519, 104: 0.619, 260: 0.716}
HADO_CHECK_OHNE = {4: 0.480, 8: 0.526, 26: 0.500, 52: 0.492, 104: 0.620, 260: 0.720}

# ── Daten laden ───────────────────────────────────────────────────────────────

disc_df = pd.read_csv(PROCESSED / "discounts.csv", index_col=0, parse_dates=True)
disc_df.index = pd.to_datetime(disc_df.index).tz_localize(None)
print(f"discounts.csv: {disc_df.shape[1]} Paare, {len(disc_df)} Wochen")
D_all = {col: disc_df[col].dropna()
         for col in disc_df.columns if len(disc_df[col].dropna()) > 0}


def load_fred_rate(fname):
    df = pd.read_csv(RAW / fname)
    df[df.columns[0]] = pd.to_datetime(df[df.columns[0]])
    df = df.set_index(df.columns[0]).iloc[:, 0]
    df.index = df.index.tz_localize(None)
    return df.replace(".", np.nan).dropna().astype(float)


cny_raw  = load_fred_rate("fred_cny_usd.csv")
all_days = pd.date_range(cny_raw.index.min(), cny_raw.index.max(), freq="D")
cny      = cny_raw.reindex(all_days).ffill(limit=5)

# O(1)-Dict für Tageskurse (timezone-naiv)
cny_dict = {dt: float(v) for dt, v in cny.items() if not np.isnan(float(v))}


def get_s(dt):
    return cny_dict.get(dt, np.nan)


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def ols_np(x, y):
    if len(x) < 2:
        return np.nan, np.nan
    xm, ym = x.mean(), y.mean()
    d = ((x - xm) ** 2).sum()
    b = ((x - xm) * (y - ym)).sum() / d if d > 0 else 0.0
    return ym - b * xm, b


def precompute(d_series, k):
    """
    LHS(t,k) und ΔD(t) für alle t = d_series.index[i], i >= 1.
    t-1 = d_series.index[i-1] (vorheriger echter Stichtag, nicht Kalender-1W).
    t+k und (t-1)+k: genau k Kalenderwochen nach t bzw. t-1 in der CNY-Tagesserie.
    """
    dates = d_series.index
    vals  = d_series.values
    m     = len(dates) - 1
    lhs   = np.full(m, np.nan)
    delta = np.full(m, np.nan)

    td_k = pd.Timedelta(weeks=k)

    for i in range(1, len(dates)):
        t  = dates[i]
        tp = dates[i - 1]
        delta[i - 1] = vals[i] - vals[i - 1]

        St   = get_s(t)
        Stp  = get_s(tp)
        Stk  = get_s(t  + td_k)
        Stpk = get_s(tp + td_k)

        if np.isnan(St + Stp + Stk + Stpk) or St == 0 or Stp == 0:
            continue
        lhs[i - 1] = (Stk - St) / St - (Stpk - Stp) / Stp

    return lhs, delta, dates[1:]


def rolling(dates_sub, lhs, delta, start, end, k,
            fassung="A", window=TRAIN_WINDOW, min_obs=MIN_OBS):
    """
    Rollierende OLS. Filtert nach Zieldatum t+k (nicht Forecast-Datum t).
    start/end sind Zieldaten t+k.
    """
    n  = len(dates_sub)
    dl = list(dates_sub)
    out = []
    td_k = pd.Timedelta(weeks=k)

    for i in range(n):
        t = dates_sub[i]
        t_target = t + td_k
        if t_target < start or t_target > end:
            continue
        act = lhs[i]
        ddt = delta[i]
        if np.isnan(act) or np.isnan(ddt):
            continue

        if fassung == "A":
            t0 = max(0, i - window)
            t1 = i
        else:
            cutoff = t - pd.Timedelta(weeks=k)
            t1 = bisect.bisect_left(dl, cutoff)
            t0 = max(0, t1 - window)

        if t1 <= t0:
            continue

        xw = delta[t0:t1]
        yw = lhs[t0:t1]
        m  = ~(np.isnan(xw) | np.isnan(yw))
        xv, yv = xw[m], yw[m]
        if len(xv) < min_obs:
            continue

        a, b = ols_np(xv, yv)
        if np.isnan(a):
            continue

        out.append({
            "t":          t,
            "year":       t.year,
            "pred_full":  a + b * ddt,
            "pred_const": float(yv.mean()),
            "actual":     act,
        })
    return out


def doc(results):
    if not results:
        return np.nan, 0
    preds = np.array([r["pred_full"] for r in results])
    acts  = np.array([r["actual"]    for r in results])
    return float((np.sign(preds) == np.sign(acts)).mean()), len(preds)


def doc_const(results):
    if not results:
        return np.nan
    preds = np.array([r["pred_const"] for r in results])
    acts  = np.array([r["actual"]     for r in results])
    return float((np.sign(preds) == np.sign(acts)).mean())


def rmse(results):
    if not results:
        return np.nan
    preds = np.array([r["pred_full"] for r in results])
    acts  = np.array([r["actual"]    for r in results])
    return float(np.sqrt(np.mean((preds - acts) ** 2)))


def doc_nonzero(results, thr=ZERO_THR):
    if not results:
        return np.nan
    preds = np.array([r["pred_full"] for r in results])
    acts  = np.array([r["actual"]    for r in results])
    mask  = np.abs(acts) > thr
    if mask.sum() == 0:
        return np.nan
    return float((np.sign(preds[mask]) == np.sign(acts[mask])).mean())


# ── Hauptschleife ─────────────────────────────────────────────────────────────

print("\nRollierende OLS...")

# Zielkurse = Prognosezeitpunkte t (nicht Realisierungsdaten t+k).
# Für Eichler: t ∈ [EICHLER_START, EICHLER_END]; t+k kann über EICHLER_END hinausgehen.
SCENS = [
    ("eichler", "A", EICHLER_START, EICHLER_END),
    ("p1_a",    "A", P1_START,      P1_END),
    ("p1_b",    "B", P1_START,      P1_END),
    ("p2_a",    "A", P2_START,      P2_END),
    ("p2_b",    "B", P2_START,      P2_END),
]

AR = {}  # (skey, name, k) → list[dict]

for name, ds in D_all.items():
    print(f"  {name}...")
    for k in HORIZONS:
        lhs_v, delta_v, dsub = precompute(ds, k)
        for skey, fass, s0, s1 in SCENS:
            AR[(skey, name, k)] = rolling(
                dsub, lhs_v, delta_v, s0, s1, k, fass
            )

print("Fertig.\n")

# ── KONTROLLE_EICHLER.md ──────────────────────────────────────────────────────

# DoC per Paar für Eichler-Periode
pair_names = list(D_all.keys())

rows_doc = []
for k in HORIZONS:
    kname = HORIZON_NAMES[k]
    all_preds_full, all_preds_c, all_acts = [], [], []
    per_pair = []

    for name in pair_names:
        res = AR[("eichler", name, k)]
        if len(res) < 5:
            per_pair.append((name, np.nan, np.nan, 0))
            continue
        d_full, n = doc(res)
        d_nz      = doc_nonzero(res)
        per_pair.append((name, round(d_full, 3), round(d_nz, 3), n))
        all_preds_full.extend([r["pred_full"]  for r in res])
        all_preds_c.extend(   [r["pred_const"] for r in res])
        all_acts.extend(      [r["actual"]     for r in res])

    pair_docs = [d for _, d, _, _ in per_pair if not np.isnan(d)]
    mean_doc  = np.mean(pair_docs) if pair_docs else np.nan

    if all_preds_full:
        d_pool, n_pool = doc(
            [{"pred_full": p, "actual": a}
             for p, a in zip(all_preds_full, all_acts)]
        )
        d_const = (np.sign(np.array(all_preds_c)) == np.sign(np.array(all_acts))).mean()
        n_zero  = int(np.sum(np.abs(np.array(all_acts)) <= ZERO_THR))
    else:
        d_pool = d_const = np.nan
        n_pool = n_zero = 0

    abw = round((mean_doc - EICHLER_TABLE1[k]) * 100, 1) if not np.isnan(mean_doc) else None
    rows_doc.append({
        "k": k, "kname": kname,
        "eichler":   EICHLER_TABLE1[k],
        "mean_doc":  round(mean_doc, 3) if not np.isnan(mean_doc) else None,
        "pool_doc":  round(d_pool,  3) if not np.isnan(d_pool)  else None,
        "const_doc": round(d_const, 3) if not np.isnan(d_const) else None,
        "n":         n_pool,
        "n_zero":    n_zero,
        "abw_pp":    abw,
        "per_pair":  per_pair,
    })

doc_df = pd.DataFrame([{
    "Horizont": r["kname"], "k": r["k"],
    "Eichler": r["eichler"], "Unser_Mittel": r["mean_doc"],
    "Gepoolte_DoC": r["pool_doc"], "NurKonstante": r["const_doc"],
    "n": r["n"], "n_Dollarbindung": r["n_zero"], "Abw_pp": r["abw_pp"],
} for r in rows_doc])
doc_df.to_csv(PROCESSED / "doc_stats_A.csv", index=False)

# Kontrolle 1pp-Gate gegen Hados unabhängige Nachrechnung
print("=== Vergleich mit Eichler Table 1 und Hados Nachrechnung ===")
gate_failed = False
for r in rows_doc:
    k      = r["k"]
    h_mit  = HADO_CHECK_MIT[k]
    h_ohne = HADO_CHECK_OHNE[k]
    md     = r["mean_doc"]
    cd     = r["const_doc"]
    abw_mit  = round((md - h_mit)  * 100, 1) if md  is not None else None
    abw_ohne = round((cd - h_ohne) * 100, 1) if cd is not None else None
    flag = ""
    if abw_mit is not None and abs(abw_mit) > 1:
        flag = " ← >1pp !"
        gate_failed = True
    if abw_ohne is not None and abs(abw_ohne) > 1:
        flag += " (konst. >1pp !)"
        gate_failed = True
    print(f"  {r['kname']:12s}: Eichler={r['eichler']:.3f} | "
          f"Unser={md} vs Hado_mit={h_mit} (Abw={abw_mit}pp) | "
          f"Konst={cd} vs Hado_ohne={h_ohne} (Abw={abw_ohne}pp){flag}")

if gate_failed:
    print("\nGATE NICHT BESTANDEN — Abweichung > 1pp. Anhalten und melden.")
else:
    print("\nGate bestanden (alle Horizonte ≤ 1pp Abweichung vs Hados Werte).")

# Forecast counts
print("\n=== Prognosen je Aktie (Eichler-Zeitraum, k=4W) ===")
for name in pair_names:
    n4 = len(AR[("eichler", name, 4)])
    n52 = len(AR[("eichler", name, 52)])
    print(f"  {name:45s}: 1M={n4:3d}  1J={n52:3d}")

# Markdown schreiben
lines = []
lines.append("# Kontrolle gegen Eichler Table 1\n\n")
lines.append("Fassung A (Eichler-Methode, Look-ahead erlaubt). ")
lines.append(f"Eichlers Zeitraum: {EICHLER_START.date()} bis {EICHLER_END.date()}.\n\n")
lines.append("DoC = Anteil korrekt vorhergesagter Richtungen (Vorzeichen).\n")
lines.append("DoC_nonzero = wie DoC, ohne Wochen mit CNY-Stillstand (|LHS| < 0,01 Prozent).\n\n")

lines.append("## Vergleich mit Eichlers Table 1\n\n")
lines.append("| Horizont | Eichler | Unser Mittel | Gepoolte DoC | Nur Konstante | n | n Dollarbindung | Abw. (pp) |\n")
lines.append("|---|---|---|---|---|---|---|---|\n")

bestanden = True
for r in rows_doc:
    abw = r["abw_pp"]
    flag = ""
    if abw is not None and abs(abw) > 1:
        flag = " !"
        bestanden = False
    lines.append(
        f"| {r['kname']} | {r['eichler']:.3f} | {r['mean_doc']} | "
        f"{r['pool_doc']} | {r['const_doc']} | {r['n']} | "
        f"{r['n_zero']} | {abw}{flag} |\n"
    )

lines.append("\n")
if bestanden:
    lines.append("**Ergebnis: Kontrolle bestanden.** Alle Horizonte weichen weniger als 1 Prozentpunkt ab.\n\n")
else:
    lines.append("**Ergebnis: Mindestens ein Horizont weicht mehr als 1 Prozentpunkt ab (markiert mit !).**\n\n")

# Trefferquote je Paar
lines.append("## Trefferquote je Paar und Horizont\n\n")
lines.append("| Paar | " + " | ".join(HORIZON_NAMES[k] for k in HORIZONS) + " | n (1M) |\n")
lines.append("|" + "---|" * (len(HORIZONS) + 2) + "\n")

for name in pair_names:
    vals = []
    for k in HORIZONS:
        per = next((d for n, d, _, _ in rows_doc[HORIZONS.index(k)]["per_pair"] if n == name), np.nan)
        vals.append(f"{per:.3f}" if not np.isnan(per) else "—")
    n1m = len(AR[("eichler", name, 4)])
    lines.append(f"| {name} | " + " | ".join(vals) + f" | {n1m} |\n")

lines.append("\n")

# Mittelzeile
lines.append("**Mittelwert je Horizont:**\n\n")
lines.append("| " + " | ".join(HORIZON_NAMES[k] for k in HORIZONS) + " |\n")
lines.append("|" + "---|" * len(HORIZONS) + "\n")
means = [str(r["mean_doc"]) for r in rows_doc]
lines.append("| " + " | ".join(means) + " |\n\n")

lines.append("**Eichler (Table 1):**\n\n")
lines.append("| " + " | ".join(HORIZON_NAMES[k] for k in HORIZONS) + " |\n")
lines.append("|" + "---|" * len(HORIZONS) + "\n")
lines.append("| " + " | ".join(f"{EICHLER_TABLE1[k]:.3f}" for k in HORIZONS) + " |\n\n")

lines.append("---\n\n")
lines.append("## Hinweise\n\n")
lines.append("- Hisense Kelon (H): H-Aktie von Juni 2005 bis Januar 2009 ausgesetzt. "
             "Kaum Prognosen bei kurzen Horizonten im Eichler-Zeitraum.\n")
lines.append("- Luoyang Glass: sehr wenige Handelswochen im Eichler-Zeitraum, daher geringe Prognoseanzahl.\n")
lines.append("- Northeast Electric Development: AKShare-Datenfehler, kein A-Kurs geladen. 17 statt 18 Paare.\n")
lines.append(f"- LHS: konsekutive echte Stichtage aus der D-Reihe. "
             f"Kein Nearest-Neighbor auf cny_w.\n")
lines.append(f"- Filter: Prognosen nach Zieldatum t+k, nicht nach Forecast-Datum t.\n\n")
lines.append(f"Datengrundlage: {len(D_all)} Paare, Fassung A, "
             f"Schätzfenster {TRAIN_WINDOW} Wochen, Mindestbeobachtungen {MIN_OBS}.\n")

with open(REPORTS / "KONTROLLE_EICHLER.md", "w") as f:
    f.writelines(lines)
print("\nKONTROLLE_EICHLER.md gespeichert.")

# ── ERGEBNIS_BIS_HEUTE.md — Schritt 5 ────────────────────────────────────────

def period_table(skey_a, skey_b, pair_names, horizons=HORIZONS):
    """Tabelle: Fassung A/B × full/const × Horizont."""
    rows = []
    for k in horizons:
        kname = HORIZON_NAMES[k]
        # Alle Paare zusammenfassen
        res_a = []
        res_b = []
        for name in pair_names:
            res_a.extend(AR[(skey_a, name, k)])
            res_b.extend(AR[(skey_b, name, k)])

        da_full,  na = doc(res_a)
        da_const      = doc_const(res_a)
        rmse_a        = rmse(res_a)
        db_full,  nb  = doc(res_b)
        db_const      = doc_const(res_b)
        rmse_b        = rmse(res_b)

        rows.append({
            "k": k, "kname": kname,
            "a_full":  round(da_full, 3)  if not np.isnan(da_full)  else None,
            "a_const": round(da_const, 3) if not np.isnan(da_const) else None,
            "a_rmse":  round(rmse_a, 5)   if not np.isnan(rmse_a)   else None,
            "na":      na,
            "b_full":  round(db_full, 3)  if not np.isnan(db_full)  else None,
            "b_const": round(db_const, 3) if not np.isnan(db_const) else None,
            "b_rmse":  round(rmse_b, 5)   if not np.isnan(rmse_b)   else None,
            "nb":      nb,
        })
    return rows


def fmt(v):
    return str(v) if v is not None else "—"


def annual_doc_table(skey_a, pair_names, k=52):
    """Trefferquote je Paar und Jahr, Fassung A, Horizont k."""
    # Sammle (name, year, pred_full, actual) pro Paar
    year_data = {}  # name → {year → (preds, acts)}
    all_years = set()
    for name in pair_names:
        year_data[name] = {}
        for r in AR[(skey_a, name, k)]:
            yr = r["year"]
            all_years.add(yr)
            if yr not in year_data[name]:
                year_data[name][yr] = ([], [])
            year_data[name][yr][0].append(r["pred_full"])
            year_data[name][yr][1].append(r["actual"])
    return year_data, sorted(all_years)


# Periode I und II auswerten
p1_rows = period_table("p1_a", "p1_b", pair_names)
p2_rows = period_table("p2_a", "p2_b", pair_names)

# Jährliche Trefferquote (k=52, Fassung A, Perioden kombiniert)
# Für P1 und P2 zusammen (alle post-Eichler)
year_data_p1, years_p1 = annual_doc_table("p1_a", pair_names, k=52)
year_data_p2, years_p2 = annual_doc_table("p2_a", pair_names, k=52)
# Kombinieren
year_data_all = {}
for name in pair_names:
    year_data_all[name] = {}
    for src in [year_data_p1[name], year_data_p2[name]]:
        for yr, (pp, aa) in src.items():
            if yr not in year_data_all[name]:
                year_data_all[name][yr] = ([], [])
            year_data_all[name][yr][0].extend(pp)
            year_data_all[name][yr][1].extend(aa)
all_years_combined = sorted(set(years_p1) | set(years_p2))

# Markdown schreiben
lines = []
lines.append("# Ergebnis bis heute — Eichler-Test\n\n")
lines.append(f"Stand: {P2_END.strftime('%d. %B %Y')} | 17 Paare\n\n")
lines.append(
    "Das Modell schätzt, in welche Richtung sich der Yuan entwickeln wird. "
    "Grundlage ist die wöchentliche Differenz des H/A-Abschlags als Prädiktor, "
    "geschätzt über eine rollende OLS-Regression der jeweils letzten 52 Wochen "
    "(Gleichung 5, Eichler 2011).\n\n"
)
lines.append(
    "Fassung A: Das Modell wird an den letzten 52 Wochen vor dem Prognosezeitpunkt "
    "trainiert (wie Eichler). Fassung B: Das Modell sieht keine Daten aus dem "
    "Prognosehorizont — kein Look-ahead, echtzeitfähig.\n\n"
)
lines.append("DoC = Trefferquote (Anteil korrekt vorhergesagter Vorzeichen). ")
lines.append("Ohne Aktien = Modell ohne Abschlags-Signal, nur Konstante.\n\n")

for period_label, s0, s1, prows in [
    ("Periode I: März 2009 bis November 2014", P1_START, P1_END, p1_rows),
    ("Periode II: November 2014 bis Dezember 2026", P2_START, P2_END, p2_rows),
]:
    lines.append(f"## {period_label}\n\n")

    lines.append(
        "| Horizont | A voll | A konst. | A RMSE | n (A) | "
        "B voll | B konst. | B RMSE | n (B) |\n"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|\n")
    for r in prows:
        lines.append(
            f"| {r['kname']} | {fmt(r['a_full'])} | {fmt(r['a_const'])} | "
            f"{fmt(r['a_rmse'])} | {r['na']} | "
            f"{fmt(r['b_full'])} | {fmt(r['b_const'])} | "
            f"{fmt(r['b_rmse'])} | {r['nb']} |\n"
        )
    lines.append("\n")

# Jährliche Trefferquote (k=52, Fassung A, Perioden I+II kombiniert)
lines.append("## Trefferquote je Aktie und Jahr (1-Jahres-Horizont, Fassung A)\n\n")
lines.append("Perioden I und II zusammengefasst. n = Anzahl Prognosen im Jahr.\n\n")

# Nur Jahre ab 2009 (P1-Start) mit mind. 3 Prognosen für mind. 5 Paare zeigen
display_years = []
for yr in all_years_combined:
    if yr < 2009:
        continue
    n_pairs_with_data = sum(
        1 for name in pair_names
        if yr in year_data_all[name] and len(year_data_all[name][yr][0]) >= 3
    )
    if n_pairs_with_data >= 5:
        display_years.append(yr)

if display_years:
    lines.append("| Paar | " + " | ".join(str(y) for y in display_years) + " |\n")
    lines.append("|" + "---|" * (len(display_years) + 1) + "\n")
    for name in pair_names:
        vals = []
        for yr in display_years:
            if yr in year_data_all[name]:
                pp, aa = year_data_all[name][yr]
                if len(pp) >= 3:
                    d = (np.sign(np.array(pp)) == np.sign(np.array(aa))).mean()
                    vals.append(f"{d:.2f}")
                else:
                    vals.append("—")
            else:
                vals.append("—")
        lines.append(f"| {name} | " + " | ".join(vals) + " |\n")
    lines.append("\n")

lines.append("## Einschränkungen\n\n")
lines.append(
    "- Hisense Kelon (H) von Juni 2005 bis Januar 2009 ausgesetzt. "
    "Im Eichler-Zeitraum kaum Prognosen bei kurzen Horizonten. "
    "Ab Periode I vollständig dabei.\n"
)
lines.append(
    "- Northeast Electric Development: A-Kurs nicht abrufbar (AKShare-Sperre). "
    "Rechnung mit 17 statt 18 Paaren.\n"
)
lines.append(
    "- Dollarbindungsperioden (vor Juli 2005 und Juli 2008 bis Juni 2010): "
    "LHS nahe null. In Periode I können frühe Trainingswochen diese Phase enthalten, "
    "was die Schätzqualität für kurze Horizonte leicht dämpft.\n"
)
lines.append(
    "- Bei sehr langen Horizonten (k=260 Wochen = 5 Jahre) verkürzt sich der "
    "nutzbare Zeitraum am Ende, weil die Zielkurse noch nicht realisiert sind.\n"
)
lines.append(
    "- Fassung B benötigt mindestens k Wochen Vorlauf, bis das erste Trainings-"
    "fenster gefüllt ist. Bei k=260 beginnen Prognosen erst nach 2019.\n\n"
)

lines.append(f"Datengrundlage: {len(D_all)} Paare, "
             f"Schätzfenster {TRAIN_WINDOW} Wochen, Mindestbeobachtungen {MIN_OBS}.\n")

with open(REPORTS / "ERGEBNIS_BIS_HEUTE.md", "w") as f:
    f.writelines(lines)
print("ERGEBNIS_BIS_HEUTE.md gespeichert.")
print(f"doc_stats_A.csv gespeichert.")
