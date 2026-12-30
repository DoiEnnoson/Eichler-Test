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
MIN_OBS       = 52   # erste 52 Wochen nur zum Schätzen, danach rollend
MIN_FORECASTS = 30   # Mindestanzahl Prognosen je Paar für Horizont-Mittelwert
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
            fassung="A", window=TRAIN_WINDOW, min_obs=MIN_OBS,
            train_cutoff=None):
    """
    Rollierende OLS. Filtert nach Zieldatum t+k (nicht Forecast-Datum t).
    start/end sind Zieldaten t+k.
    train_cutoff: frühestes erlaubtes Trainings-Datum τ (Fassung A, Eichler-Szenario).
    Setzt τ+k >= EICHLER_START durch: tc = EICHLER_START - k Wochen.
    """
    n  = len(dates_sub)
    dl = list(dates_sub)
    out = []
    td_k = pd.Timedelta(weeks=k)

    # Erster Index mit dates_sub[i] >= train_cutoff
    tc_pos = bisect.bisect_left(dl, train_cutoff) if train_cutoff is not None else 0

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
            t0 = max(tc_pos, i - window)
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


def rmse_const(results):
    if not results:
        return np.nan
    preds = np.array([r["pred_const"] for r in results])
    acts  = np.array([r["actual"]     for r in results])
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
            # Eichler: Trainingswochen τ nur mit τ+k >= EICHLER_START
            tc = (EICHLER_START - pd.Timedelta(weeks=k)) if skey == "eichler" else None
            AR[(skey, name, k)] = rolling(
                dsub, lhs_v, delta_v, s0, s1, k, fass, train_cutoff=tc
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

    # Mittelwert nur über Paare mit >= MIN_FORECASTS Prognosen
    pair_docs = [d for _, d, _, n2 in per_pair if not np.isnan(d) and n2 >= MIN_FORECASTS]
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
    if abw is not None and abs(abw) > 5:
        flag = " !"
        bestanden = False
    lines.append(
        f"| {r['kname']} | {r['eichler']:.3f} | {r['mean_doc']} | "
        f"{r['pool_doc']} | {r['const_doc']} | {r['n']} | "
        f"{r['n_zero']} | {abw}{flag} |\n"
    )

lines.append("\n")
if bestanden:
    lines.append("**Ergebnis: Kein Horizont weicht mehr als 5 Prozentpunkte ab. Toleranz: 5 Prozentpunkte.**\n\n")
else:
    lines.append("**Ergebnis: Mindestens ein Horizont weicht mehr als 5 Prozentpunkte ab (markiert mit !).**\n\n")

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
    """Tabelle: Fassung A/B × full/const × Horizont, mit RMSE für beide Modelle."""
    rows = []
    for k in horizons:
        kname = HORIZON_NAMES[k]
        res_a = []
        res_b = []
        for name in pair_names:
            res_a.extend(AR[(skey_a, name, k)])
            res_b.extend(AR[(skey_b, name, k)])

        da_full,  na = doc(res_a)
        da_const      = doc_const(res_a)
        rmse_a_full   = rmse(res_a)
        rmse_a_c      = rmse_const(res_a)
        db_full,  nb  = doc(res_b)
        db_const      = doc_const(res_b)
        rmse_b_full   = rmse(res_b)
        rmse_b_c      = rmse_const(res_b)

        rows.append({
            "k": k, "kname": kname,
            "a_full":   round(da_full, 3)     if not np.isnan(da_full)     else None,
            "a_const":  round(da_const, 3)    if not np.isnan(da_const)    else None,
            "a_rmse":   round(rmse_a_full, 5) if not np.isnan(rmse_a_full) else None,
            "a_rmse_c": round(rmse_a_c, 5)   if not np.isnan(rmse_a_c)   else None,
            "na":       na,
            "b_full":   round(db_full, 3)     if not np.isnan(db_full)     else None,
            "b_const":  round(db_const, 3)    if not np.isnan(db_const)    else None,
            "b_rmse":   round(rmse_b_full, 5) if not np.isnan(rmse_b_full) else None,
            "b_rmse_c": round(rmse_b_c, 5)   if not np.isnan(rmse_b_c)   else None,
            "nb":       nb,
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

# Fassung B, 1J, je Paar und Periode (ersetzt jährliche Fassung-A-Tabelle)
def pair_doc_b_1j(skey_b, pair_names, k=52):
    result = {}
    for name in pair_names:
        res = AR[(skey_b, name, k)]
        if len(res) >= 5:
            d_full, n = doc(res)
            d_c = doc_const(res)
            result[name] = (round(d_full, 3), round(d_c, 3), n)
        else:
            result[name] = (None, None, len(res))
    return result

pair_b_p1 = pair_doc_b_1j("p1_b", pair_names)
pair_b_p2 = pair_doc_b_1j("p2_b", pair_names)

# ── forecasts_p1p2.csv — Einzelprognosen für P1 und P2 (Fassung B) ───────────
fc_rows = []
for period_label, skey_a, skey_b in [("P1", "p1_a", "p1_b"), ("P2", "p2_a", "p2_b")]:
    for name in pair_names:
        for k in HORIZONS:
            td_k = pd.Timedelta(weeks=k)
            for fassung, skey in [("A", skey_a), ("B", skey_b)]:
                for r in AR[(skey, name, k)]:
                    fc_rows.append({
                        "pair":              name,
                        "period":            period_label,
                        "fassung":           fassung,
                        "horizon_weeks":     k,
                        "forecast_date":     r["t"].date(),
                        "target_date":       (r["t"] + td_k).date(),
                        "lhs_actual":        round(r["actual"], 6),
                        "lhs_pred_full":     round(r["pred_full"], 6),
                        "lhs_pred_const":    round(r["pred_const"], 6),
                        "sign_correct_full":  int(np.sign(r["pred_full"]) == np.sign(r["actual"])),
                        "sign_correct_const": int(np.sign(r["pred_const"]) == np.sign(r["actual"])),
                    })

fc_df = pd.DataFrame(fc_rows)
fc_df.to_csv(PROCESSED / "forecasts_p1p2.csv", index=False)
print(f"forecasts_p1p2.csv gespeichert: {len(fc_df)} Zeilen.")

# Markdown schreiben
lines = []
lines.append("# Ergebnis bis heute — Eichler-Test\n\n")
lines.append(f"Stand: {P2_END.strftime('%d. %B %Y')} | 17 Paare\n\n")

lines.append("## Kurzfazit\n\n")
lines.append(
    "Eichlers Ergebnisse von 2005 bis 2009 lassen sich nachbauen. Die hohen\n"
    "Trefferquoten auf zwei und fünf Jahre kommen aber nicht von den Aktien: Ohne\n"
    "sie ist das Ergebnis praktisch gleich. Das Modell folgt dort dem damaligen\n"
    "Aufwertungstrend des Yuan.\n\n"
)
lines.append(
    "Auf ein Jahr lag das Modell in Eichlers Zeitraum bei 51,8 Prozent, ohne\n"
    "Aktien bei 49,3 Prozent. Mit nur damals bekannten Daten (Fassung B) sind es\n"
    "seit November 2014 47,8 Prozent, ohne Aktien 48,9 Prozent. Keine der 17\n"
    "Aktien kommt dort über 50 Prozent.\n\n"
)
lines.append(
    "In Fassung B ist der Prognosefehler mit Aktien auf allen Horizonten größer\n"
    "als ohne. In dieser Form taugt das Modell nicht zur Prognose des Yuan.\n\n"
)

for period_label, s0, s1, prows in [
    ("Periode I: März 2009 bis November 2014", P1_START, P1_END, p1_rows),
    ("Periode II: November 2014 bis Dezember 2026", P2_START, P2_END, p2_rows),
]:
    lines.append(f"## {period_label}\n\n")

    lines.append(
        "| Horizont | A voll | A konst. | A RMSE | A RMSE konst. | n (A) | "
        "B voll | B konst. | B RMSE | B RMSE konst. | n (B) |\n"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|\n")
    for r in prows:
        lines.append(
            f"| {r['kname']} | {fmt(r['a_full'])} | {fmt(r['a_const'])} | "
            f"{fmt(r['a_rmse'])} | {fmt(r['a_rmse_c'])} | {r['na']} | "
            f"{fmt(r['b_full'])} | {fmt(r['b_const'])} | "
            f"{fmt(r['b_rmse'])} | {fmt(r['b_rmse_c'])} | {r['nb']} |\n"
        )
    lines.append("\n")

# Fassung B, 1J, je Paar, Periode I und II (ersetzt jährliche Fassung-A-Tabelle)
lines.append("## Trefferquote je Aktie (1-Jahres-Horizont, Fassung B)\n\n")
lines.append(
    "MIT = Modell mit Abschlags-Signal. OHNE = Nur Konstante (historisches Mittel). "
    "n = Anzahl Prognosen.\n\n"
)
lines.append("| Paar | P-I MIT | P-I OHNE | P-I n | P-II MIT | P-II OHNE | P-II n |\n")
lines.append("|---|---|---|---|---|---|---|\n")

for name in pair_names:
    d1f, d1c, n1 = pair_b_p1[name]
    d2f, d2c, n2 = pair_b_p2[name]
    s1f = f"{d1f:.3f}" if d1f is not None else "—"
    s1c = f"{d1c:.3f}" if d1c is not None else "—"
    s2f = f"{d2f:.3f}" if d2f is not None else "—"
    s2c = f"{d2c:.3f}" if d2c is not None else "—"
    lines.append(f"| {name} | {s1f} | {s1c} | {n1} | {s2f} | {s2c} | {n2} |\n")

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
