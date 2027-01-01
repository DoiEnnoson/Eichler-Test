"""
08_regression_erweitert.py  —  Eichlers Formel fuer Eichler Original und Erweitert

Laeuft zuerst Eichler Original (Kontrolle gegen ERGEBNIS_BIS_HEUTE.md, 1pp-Gate),
dann Erweitert. Bricht ab wenn Gate nicht bestanden.

Ausgabe:
  data/processed/trefferquoten_erweitert.csv  (nur Erweitert)
"""

import bisect
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

PROCESSED = Path("data/processed")
RAW_ALL   = Path("data/raw/all")
REPORTS   = Path("reports")
PROCESSED.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(exist_ok=True)

HORIZONS      = [4, 8, 26, 52, 104, 260]
HORIZON_NAMES = {4: "1 Monat", 8: "2 Monate", 26: "6 Monate",
                 52: "1 Jahr", 104: "2 Jahre", 260: "5 Jahre"}
TRAIN_WINDOW  = 52
MIN_OBS       = 52
MIN_FORECASTS = 30

P1_START = pd.Timestamp("2009-03-01")
P1_END   = pd.Timestamp("2014-11-16")
P2_START = pd.Timestamp("2014-11-17")
P2_END   = pd.Timestamp("2026-12-30")

SCENS = [
    ("p1_a", "A", P1_START, P1_END),
    ("p1_b", "B", P1_START, P1_END),
    ("p2_a", "A", P2_START, P2_END),
    ("p2_b", "B", P2_START, P2_END),
]

# Referenzwerte aus ERGEBNIS_BIS_HEUTE.md fuer 1pp-Gate (gepoolte DoC)
REF_P1 = {
    4:   (0.496, 0.459, 0.499, 0.451),
    8:   (0.473, 0.472, 0.476, 0.445),
    26:  (0.497, 0.490, 0.480, 0.465),
    52:  (0.548, 0.534, 0.451, 0.441),
    104: (0.529, 0.549, 0.479, 0.480),
    260: (0.528, 0.525, 0.458, 0.446),
}
REF_P2 = {
    4:   (0.472, 0.445, 0.499, 0.495),
    8:   (0.486, 0.488, 0.486, 0.475),
    26:  (0.500, 0.498, 0.494, 0.507),
    52:  (0.505, 0.513, 0.478, 0.489),
    104: (0.561, 0.567, 0.497, 0.506),
    260: (0.530, 0.530, 0.493, 0.497),
}


# ── FRED CNY laden ────────────────────────────────────────────────────────────

_cny_raw = pd.read_csv(RAW_ALL / "fred_cny_usd.csv", index_col=0, parse_dates=True)
_cny_raw.index = pd.to_datetime(_cny_raw.index).tz_localize(None)
_cny_s   = _cny_raw["rate"].replace(".", np.nan).dropna().astype(float)
_all_days = pd.date_range(_cny_s.index.min(), _cny_s.index.max(), freq="D")
_cny_ff  = _cny_s.reindex(_all_days).ffill(limit=5)
cny_dict = {dt: float(v) for dt, v in _cny_ff.items() if not np.isnan(float(v))}


def get_s(dt):
    return cny_dict.get(dt, np.nan)


# ── Kern-Funktionen (unveraendert aus 03_regression.py) ──────────────────────

def ols_np(x, y):
    if len(x) < 2:
        return np.nan, np.nan
    xm, ym = x.mean(), y.mean()
    d = ((x - xm) ** 2).sum()
    b = ((x - xm) * (y - ym)).sum() / d if d > 0 else 0.0
    return ym - b * xm, b


def precompute(d_series, k):
    dates = d_series.index
    vals  = d_series.values
    m     = len(dates) - 1
    lhs   = np.full(m, np.nan)
    delta = np.full(m, np.nan)
    td_k  = pd.Timedelta(weeks=k)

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
    n    = len(dates_sub)
    dl   = list(dates_sub)
    out  = []
    td_k = pd.Timedelta(weeks=k)

    tc_pos = bisect.bisect_left(dl, train_cutoff) if train_cutoff is not None else 0

    for i in range(n):
        t        = dates_sub[i]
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


# ── Discounts und Paare laden ─────────────────────────────────────────────────

disc_df = pd.read_csv(PROCESSED / "discounts_all.csv", dtype={"h_code": str})
disc_df["date"] = pd.to_datetime(disc_df["date"])

pairs_df = pd.read_csv("config/pairs_all.csv", dtype=str)
pairs_df["h_code"] = pairs_df["H-Nummer"].str.zfill(5)
name_map  = dict(zip(pairs_df["h_code"], pairs_df["Name"]))
gruppe_map = dict(zip(pairs_df["h_code"], pairs_df["Gruppe"]))


def run_gruppe(gruppe: str):
    valid = {h for h, g in gruppe_map.items() if g == gruppe}
    sub   = disc_df[disc_df["h_code"].isin(valid)].copy()
    print(f"\nGruppe '{gruppe}': {sub['h_code'].nunique()} Firmen, "
          f"{len(sub)} Discount-Zeilen")

    D_all: dict[str, pd.Series] = {}
    for h, grp in sub.groupby("h_code"):
        s = grp.set_index("date")["D"].sort_index()
        D_all[h] = s

    AR: dict[tuple, list] = {}
    for h, ds in D_all.items():
        for k in HORIZONS:
            lhs_v, delta_v, dsub = precompute(ds, k)
            for skey, fass, s0, s1 in SCENS:
                AR[(skey, h, k)] = rolling(dsub, lhs_v, delta_v, s0, s1, k, fass)

    return D_all, AR


# ── Phase A: Eichler Original — Kontrolle gegen ERGEBNIS_BIS_HEUTE.md ────────

print("=" * 60)
print("Phase A: Eichler Original — Kontrolle (1pp-Gate)")
print("=" * 60)

D_eo, AR_eo = run_gruppe("Eichler Original")

print("\n  Horizont  | P1 A voll  A konst  B voll  B konst | P2 A voll  A konst  B voll  B konst")
print("  " + "-" * 95)

gate_ok = True
for k in HORIZONS:
    res_p1_a = [r for h in D_eo for r in AR_eo[("p1_a", h, k)]]
    res_p1_b = [r for h in D_eo for r in AR_eo[("p1_b", h, k)]]
    res_p2_a = [r for h in D_eo for r in AR_eo[("p2_a", h, k)]]
    res_p2_b = [r for h in D_eo for r in AR_eo[("p2_b", h, k)]]

    p1_af, _ = doc(res_p1_a); p1_ac = doc_const(res_p1_a)
    p1_bf, _ = doc(res_p1_b); p1_bc = doc_const(res_p1_b)
    p2_af, _ = doc(res_p2_a); p2_ac = doc_const(res_p2_a)
    p2_bf, _ = doc(res_p2_b); p2_bc = doc_const(res_p2_b)

    ref1 = REF_P1[k]
    ref2 = REF_P2[k]
    abw1 = [abs(v - r) * 100 for v, r in zip([p1_af, p1_ac, p1_bf, p1_bc], ref1)]
    abw2 = [abs(v - r) * 100 for v, r in zip([p2_af, p2_ac, p2_bf, p2_bc], ref2)]
    flag1 = " !" if any(a > 1.0 for a in abw1) else ""
    flag2 = " !" if any(a > 1.0 for a in abw2) else ""
    if flag1 or flag2:
        gate_ok = False

    kn = HORIZON_NAMES[k]
    print(f"  {kn:8s}  | "
          f"{p1_af:.3f}  {p1_ac:.3f}  {p1_bf:.3f}  {p1_bc:.3f}{flag1:2s} | "
          f"{p2_af:.3f}  {p2_ac:.3f}  {p2_bf:.3f}  {p2_bc:.3f}{flag2:2s}")

if gate_ok:
    print("\nGate bestanden (alle Abweichungen <= 1 PP).")
else:
    print("\nGATE NICHT BESTANDEN — Abweichung > 1 PP. Erweitert wird nicht gerechnet.")
    raise SystemExit(1)

# ── Phase B: Erweitert ────────────────────────────────────────────────────────

print("\n" + "=" * 60)
print("Phase B: Erweitert")
print("=" * 60)

D_erw, AR_erw = run_gruppe("Erweitert")

# Gepoolte Ergebnisse ausgeben
print("\n  Horizont  | P1 A voll  A konst  B voll  B konst (n_A) | P2 A voll  A konst  B voll  B konst (n_B)")
print("  " + "-" * 105)

for k in HORIZONS:
    res_p1_a = [r for h in D_erw for r in AR_erw[("p1_a", h, k)]]
    res_p1_b = [r for h in D_erw for r in AR_erw[("p1_b", h, k)]]
    res_p2_a = [r for h in D_erw for r in AR_erw[("p2_a", h, k)]]
    res_p2_b = [r for h in D_erw for r in AR_erw[("p2_b", h, k)]]

    p1_af, n1a = doc(res_p1_a); p1_ac = doc_const(res_p1_a)
    p1_bf, _   = doc(res_p1_b); p1_bc = doc_const(res_p1_b)
    p2_af, n2a = doc(res_p2_a); p2_ac = doc_const(res_p2_a)
    p2_bf, _   = doc(res_p2_b); p2_bc = doc_const(res_p2_b)

    kn = HORIZON_NAMES[k]
    print(f"  {kn:8s}  | "
          f"{p1_af:.3f}  {p1_ac:.3f}  {p1_bf:.3f}  {p1_bc:.3f} ({n1a:5d}) | "
          f"{p2_af:.3f}  {p2_ac:.3f}  {p2_bf:.3f}  {p2_bc:.3f} ({n2a:5d})")

# Trefferquoten je Firma speichern
tq_rows = []
for h in D_erw:
    name = name_map.get(h, h)
    for skey, fass, s0, s1 in SCENS:
        for k in HORIZONS:
            res = AR_erw[(skey, h, k)]
            if len(res) >= MIN_FORECASTS:
                d_full, n = doc(res)
                d_c = doc_const(res)
            else:
                d_full = d_c = np.nan
                n = len(res)
            periode = "P1" if "p1" in skey else "P2"
            tq_rows.append({
                "h_code":          h,
                "name":            name,
                "periode":         periode,
                "fassung":         fass,
                "horizont_wochen": k,
                "doc_full":        round(d_full, 4) if not np.isnan(d_full) else None,
                "doc_const":       round(d_c,    4) if not np.isnan(d_c)    else None,
                "n_prognosen":     n,
            })

tq_df = pd.DataFrame(tq_rows)
tq_df.to_csv(PROCESSED / "trefferquoten_erweitert.csv", index=False)
print(f"\ntrefferquoten_erweitert.csv: {len(tq_df)} Zeilen gespeichert.")
