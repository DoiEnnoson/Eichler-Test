"""
07_test_signal.py  —  Schritt 3: Testsignal berechnen und auswerten

Aufruf:
  python3 scripts/07_test_signal.py --gruppe "Eichler Original"
  python3 scripts/07_test_signal.py --gruppe "Erweitert"
"""

import argparse
import sys
from datetime import date as date_type, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

PROCESSED = Path("data/processed")
RAW_ALL   = Path("data/raw/all")
REPORTS   = Path("reports")
REPORTS.mkdir(exist_ok=True)


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def isoweek_str(d: pd.Timestamp) -> str:
    iso = d.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def mittwoch_of(iso_week: str) -> pd.Timestamp:
    year, wk = int(iso_week[:4]), int(iso_week[6:])
    return pd.Timestamp(date_type.fromisocalendar(year, wk, 3))


def ffill_rate(series: pd.Series, d: pd.Timestamp, limit: int = 5):
    """Letzter bekannter Wert <= d, max limit Tage alt.
    Gibt None zurueck wenn d jenseits des Reihenendes liegt."""
    if series.empty or d > series.index[-1]:
        return None
    window = series[series.index <= d]
    if window.empty:
        return None
    last_idx = window.index[-1]
    if (d - last_idx).days > limit:
        return None
    return float(window.iloc[-1])


# ── Hauptprogramm ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gruppe", required=True,
                        help='"Eichler Original" oder "Erweitert"')
    args = parser.parse_args()
    gruppe = args.gruppe

    # Discounts laden
    disc = pd.read_csv(PROCESSED / "discounts_all.csv", dtype={"h_code": str})
    disc["date"] = pd.to_datetime(disc["date"])

    # Paare: Gruppe und Startdatum
    pairs_df = pd.read_csv("config/pairs_all.csv", dtype=str)
    pairs_df["h_code"] = pairs_df["H-Nummer"].str.zfill(5)
    pairs_df["sd"]     = pd.to_datetime(pairs_df["Startdatum"], errors="coerce")
    gruppe_map = dict(zip(pairs_df["h_code"], pairs_df["Gruppe"]))
    sd_map     = dict(zip(pairs_df["h_code"], pairs_df["sd"]))

    valid = {h for h, g in gruppe_map.items() if g == gruppe}
    if not valid:
        sys.exit(f"Gruppe '{gruppe}' nicht gefunden.")

    disc = disc[disc["h_code"].isin(valid)].copy()
    print(f"Gruppe '{gruppe}': {disc['h_code'].nunique()} Firmen mit Daten, "
          f"{len(disc)} Discount-Zeilen")

    # Anlaufregel: erste 84 Tage nach Startdatum streichen
    cutoff = {h: sd + timedelta(days=84)
              for h, sd in sd_map.items() if pd.notna(sd)}
    disc["_cut"] = disc["h_code"].map(cutoff)
    disc = disc[
        disc["date"] >= disc["_cut"].fillna(pd.Timestamp("1900-01-01"))
    ].drop(columns=["_cut"])
    print(f"Nach Anlaufregel (84 Tage): {len(disc)} Zeilen")

    # FRED CNY laden
    cny_raw = pd.read_csv(RAW_ALL / "fred_cny_usd.csv", index_col=0,
                          parse_dates=True)
    cny_raw.index = pd.to_datetime(cny_raw.index).tz_localize(None)
    cny = cny_raw["rate"].replace(".", np.nan).dropna().astype(float).sort_index()
    print(f"FRED CNY: {cny.index.min().date()} bis {cny.index.max().date()}")

    # Pro Firma: iso_week -> D (letzter Wert je Woche, falls Duplikate)
    firm_w: dict[str, dict[str, float]] = {}
    for h, grp in disc.groupby("h_code"):
        firm_w[h] = dict(zip(grp["iso_week"], grp["D"]))

    all_weeks = sorted(disc["iso_week"].unique())
    print(f"ISO-Wochen mit Daten: {len(all_weeks)}")
    print()

    # ── Signal ────────────────────────────────────────────────────────────────
    signal_rows = []
    for iso_w in all_weeks:
        wed          = mittwoch_of(iso_w)
        yuan_vorher  = ffill_rate(cny, wed)
        yuan_danach  = ffill_rate(cny, wed + timedelta(days=364))

        deltas = []
        for h, wd in firm_w.items():
            d_h = wd.get(iso_w)
            if d_h is None:
                continue
            # Vergleichswert: W-52 bis W-56 (ueber Montage, nicht Wochennummern)
            d_c = None
            for off in [364, 371, 378, 385, 392]:
                cw = isoweek_str(wed - timedelta(days=off))
                if cw in wd:
                    d_c = wd[cw]
                    break
            if d_c is None:
                continue
            deltas.append(d_h - d_c)

        if len(deltas) < 10:
            continue

        signal_rows.append({
            "gruppe":      gruppe,
            "iso_week":    iso_w,
            "mittwoch":    wed,
            "firmen":      len(deltas),
            "signal":      float(np.mean(deltas)),
            "yuan_vorher": yuan_vorher,
            "yuan_danach": yuan_danach,
        })

    sig_df = pd.DataFrame(signal_rows)
    print(f"Signal-Wochen (min. 10 Firmen, Vergleichswert vorhanden): {len(sig_df)}")

    # Yuan-Veraenderung: + heisst staerkerer Yuan (DEXCHUS faellt)
    has_both = sig_df["yuan_vorher"].notna() & sig_df["yuan_danach"].notna()
    sig_df["yuan_change"] = np.where(
        has_both,
        -(sig_df["yuan_danach"] / sig_df["yuan_vorher"] - 1),
        np.nan,
    )

    # ── Auswertung je Zeitraum ────────────────────────────────────────────────
    PERIODS = [
        ("2016-Mitte 2017",  pd.Timestamp("2016-01-01"), pd.Timestamp("2017-06-30")),
        ("Mitte 2017-2021",  pd.Timestamp("2017-07-01"), pd.Timestamp("2021-12-31")),
        ("ab 2022",          pd.Timestamp("2022-01-01"), pd.Timestamp("9999-12-31")),
    ]

    hdr = (f"{'Zeitraum':<18} {'W':>5}  {'Firmen':>8}  "
           f"{'Treffer':>8}  {'Korr':>6}  "
           f"{'immer gl.':>10}  {'lauft w.':>10}")
    print(hdr)
    print("-" * len(hdr))

    results = []
    for label, t0, t1 in PERIODS:
        kdf = sig_df[
            (sig_df["mittwoch"] >= t0) &
            (sig_df["mittwoch"] <= t1) &
            sig_df["yuan_change"].notna()
        ].copy()
        if kdf.empty:
            print(f"  {label:<16}  —")
            continue

        n     = len(kdf)
        min_f = int(kdf["firmen"].min())
        max_f = int(kdf["firmen"].max())

        treffer = int((
            ((kdf["signal"] > 0) & (kdf["yuan_change"] > 0)) |
            ((kdf["signal"] < 0) & (kdf["yuan_change"] < 0))
        ).sum())
        tq   = treffer / n
        corr = float(kdf["signal"].corr(kdf["yuan_change"]))

        n_pos = int((kdf["yuan_change"] > 0).sum())
        n_neg = int((kdf["yuan_change"] < 0).sum())
        vgl1  = max(n_pos, n_neg) / n

        vgl2_hit = 0
        for _, r in kdf.iterrows():
            w      = r["mittwoch"]
            y_now  = ffill_rate(cny, w)
            y_prev = ffill_rate(cny, w - timedelta(days=364))
            if y_now is None or y_prev is None:
                continue
            past = -(y_now / y_prev - 1)
            fut  = r["yuan_change"]
            if (past > 0 and fut > 0) or (past < 0 and fut < 0):
                vgl2_hit += 1
        vgl2 = vgl2_hit / n

        fs = f"{min_f}-{max_f}" if min_f != max_f else str(min_f)
        print(f"  {label:<16}  {n:>4}  {fs:>8}  "
              f"{tq:>8.1%}  {corr:>6.2f}  "
              f"{vgl1:>10.1%}  {vgl2:>10.1%}")

        results.append({
            "label": label, "n": n, "min_f": min_f, "max_f": max_f,
            "tq": tq, "corr": corr, "vgl1": vgl1, "vgl2": vgl2,
        })

    print()

    # ── Phase-1-Check (nur Eichler Original) ──────────────────────────────────
    if gruppe == "Eichler Original":
        EXPECTED = [
            # (label, n, fmin, fmax, tq, corr, vgl1, vgl2)
            ("2016-Mitte 2017",  76, 13, 17, 0.829,  0.83, 0.566, 0.434),
            ("Mitte 2017-2021", 230, 13, 17, 0.252, -0.42, 0.600, 0.409),
            ("ab 2022",         203, 17, 17, 0.833,  0.84, 0.567, 0.547),
        ]
        print("Phase-1-Kontrollwerte (Toleranz: ±1 PP, ±0,01 Korr., ±2 Wochen):")
        all_ok = True
        for (exp_label, exp_n, exp_fmin, exp_fmax,
             exp_tq, exp_corr, exp_vgl1, exp_vgl2) in EXPECTED:
            r = next((x for x in results if x["label"] == exp_label), None)
            if r is None:
                print(f"  {exp_label}: FEHLT")
                all_ok = False
                continue
            n_ok  = abs(r["n"]    - exp_n)    <= 2
            tq_ok = abs(r["tq"]   - exp_tq)   <= 0.01
            c_ok  = abs(r["corr"] - exp_corr) <= 0.01
            v1_ok = abs(r["vgl1"] - exp_vgl1) <= 0.01
            v2_ok = abs(r["vgl2"] - exp_vgl2) <= 0.01
            ok    = n_ok and tq_ok and c_ok and v1_ok and v2_ok
            flag  = "OK" if ok else "ABWEICHUNG"
            print(f"  {exp_label}: {flag}")
            if not n_ok:
                print(f"    Wochen:   ist {r['n']}, erwartet {exp_n} +/- 2")
            if not tq_ok:
                print(f"    Treffer:  ist {r['tq']:.1%}, erwartet {exp_tq:.1%} +/- 1 PP")
            if not c_ok:
                print(f"    Korr.:    ist {r['corr']:.2f}, erwartet {exp_corr:.2f} +/- 0,01")
            if not v1_ok:
                print(f"    Vgl1:     ist {r['vgl1']:.1%}, erwartet {exp_vgl1:.1%} +/- 1 PP")
            if not v2_ok:
                print(f"    Vgl2:     ist {r['vgl2']:.1%}, erwartet {exp_vgl2:.1%} +/- 1 PP")
            if not ok:
                all_ok = False

        if all_ok:
            print("\nPhase 1 bestanden.")
        else:
            print("\nPhase 1 NICHT bestanden — anhalten, Ursache pruefen.")
            _save_csv(sig_df, gruppe)
            sys.exit(1)

    # ── Urteil (nur Erweitert) ────────────────────────────────────────────────
    if gruppe == "Erweitert":
        ab = next((r for r in results if r["label"] == "ab 2022"), None)
        if ab:
            bestanden = (ab["tq"] >= 0.70
                         and ab["tq"] > ab["vgl1"]
                         and ab["tq"] > ab["vgl2"])
            verdict = "BESTANDEN" if bestanden else "NICHT BESTANDEN"
            print(f"URTEIL: {verdict}")
            print(f"  Trefferquote ab 2022:           {ab['tq']:.1%}")
            print(f"  Vergleich 1 (immer gleich):     {ab['vgl1']:.1%}")
            print(f"  Vergleich 2 (lauft weiter):     {ab['vgl2']:.1%}")
            print()

    _save_csv(sig_df, gruppe)
    return sig_df, results


def _save_csv(sig_df: pd.DataFrame, gruppe: str):
    out_path = PROCESSED / "signal_wochen.csv"
    out = sig_df[["gruppe", "mittwoch", "firmen", "signal",
                  "yuan_vorher", "yuan_danach"]].copy()
    out["mittwoch"] = pd.to_datetime(out["mittwoch"]).dt.strftime("%Y-%m-%d")

    if out_path.exists():
        existing = pd.read_csv(out_path)
        existing = existing[existing["gruppe"] != gruppe]
        out = pd.concat([existing, out], ignore_index=True)

    out.to_csv(out_path, index=False)
    print(f"signal_wochen.csv: {len(out)} Zeilen geschrieben.")


if __name__ == "__main__":
    main()
