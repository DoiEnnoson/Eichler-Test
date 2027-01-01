"""
06_discounts_all.py  —  Abschläge für alle A/H-Paare berechnen und prüfen

Liest Tageskurse aus data/raw/all/ (erzeugt von 05_fetch_all.py).

Ausgabe:
  data/processed/discounts_all.csv    — date, iso_week, h_code, D
  reports/datenstatus_alle.csv        — eine Zeile je Paar
  reports/auffaelligkeiten_alle.csv   — alle Funde aus Prüfungen a–h
  reports/anzahl_paare_je_woche.csv   — brauchbare Paare je Woche (Abschnitt 8)
  reports/DATENBERICHT_ALLE.md        — Kurzbericht

Aufruf:
  python3 scripts/06_discounts_all.py           # alle Paare
  python3 scripts/06_discounts_all.py --pilot   # nur 6 Testpaare
"""

import argparse
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

PILOT_H = {"00347", "00300", "01211", "00941", "00939", "03750"}

RAW_ALL   = Path("data/raw/all")
PROCESSED = Path("data/processed")
REPORTS   = Path("reports")
PROCESSED.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(exist_ok=True)


# ── Ladefunktionen ────────────────────────────────────────────────────────────

def load_prices(path: Path) -> pd.DataFrame | None:
    """Lädt Close + Volume, entfernt Timezone, gibt None wenn Datei fehlt."""
    if not path.exists():
        return None
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df


def load_splits(path: Path) -> pd.Series:
    if not path.exists():
        return pd.Series(dtype=float)
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df.iloc[:, 0]


def load_fred(path: Path) -> pd.Series:
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df["rate"].replace(".", np.nan).dropna().astype(float)


def safe_fn(ticker: str) -> str:
    return ticker.replace(".", "_")


def h_ticker_from_num(h_nummer: str) -> str:
    return str(int(h_nummer)).zfill(4) + ".HK"


# ── Abschlags-Berechnung (inhaltlich unverändert aus 02_discounts.py) ─────────

def weekly_discounts(prices_h, prices_a, cny, hkd):
    """
    Gibt DataFrame [date, D] zurück.
    'date' ist das echte Datum des Stichtags (Mittwoch oder letzter gültiger Tag).
    Volume-Filter ist bereits in prices_h / prices_a angewendet.
    """
    df = pd.DataFrame({"h": prices_h, "a": prices_a,
                       "cny": cny, "hkd": hkd}).dropna()

    df["dow"] = df.index.dayofweek
    iso = df.index.to_series().dt.isocalendar()
    df["yw"] = (iso["year"].astype(str) + "-" +
                iso["week"].astype(str).str.zfill(2))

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
    wdf = pd.DataFrame(rows).set_index("date").sort_index().dropna()
    return wdf


# ── Prüfungs-Hilfsfunktionen ──────────────────────────────────────────────────

def circuit_limit(a_nummer: str, date: pd.Timestamp) -> float:
    """Tagesschwankungsgrenze für A-Aktien (Prüfung c)."""
    if a_nummer.startswith("688"):
        return 0.21
    if a_nummer.startswith("30"):
        return 0.21 if date >= pd.Timestamp("2020-08-24") else 0.11
    return 0.11  # 60xxxx und 00xxxx


def longest_gap(prices: pd.Series) -> int:
    """Größte Lücke in Kalendertagen zwischen aufeinanderfolgenden Handelstagen."""
    idx = prices.dropna().index.sort_values()
    if len(idx) < 2:
        return 0
    return int((idx[1:] - idx[:-1]).days.max())


def gaps_over(prices: pd.Series, threshold_days: int) -> list[dict]:
    """Alle Lücken > threshold_days. Gibt Liste von {start, end, days} zurück."""
    idx = prices.dropna().index.sort_values()
    result = []
    for i in range(1, len(idx)):
        gap = (idx[i] - idx[i - 1]).days
        if gap > threshold_days:
            result.append({"start": idx[i - 1].date(),
                           "end":   idx[i].date(),
                           "days":  gap})
    return result


def find_asym_splits(splits_h: pd.Series, splits_a: pd.Series,
                     window_days: int = 90) -> list[dict]:
    """
    Splits, die nur auf einer Seite vorkommen (kein Partner innerhalb window_days
    mit gleichem Faktor auf der anderen Seite).
    """
    result = []
    delta  = pd.Timedelta(days=window_days)

    for dt, factor in splits_h.items():
        if splits_a.empty:
            result.append({"side": "H", "date": dt, "factor": factor})
            continue
        nearby = splits_a[(splits_a.index >= dt - delta) &
                          (splits_a.index <= dt + delta)]
        if nearby.empty or not (nearby - factor).abs().lt(0.05).any():
            result.append({"side": "H", "date": dt, "factor": factor})

    for dt, factor in splits_a.items():
        if splits_h.empty:
            result.append({"side": "A", "date": dt, "factor": factor})
            continue
        nearby = splits_h[(splits_h.index >= dt - delta) &
                          (splits_h.index <= dt + delta)]
        if nearby.empty or not (nearby - factor).abs().lt(0.05).any():
            result.append({"side": "A", "date": dt, "factor": factor})

    return result


def d_change_around(wdf: pd.DataFrame, split_date: pd.Timestamp) -> str:
    """(1+D)-Änderung in der Woche vor und nach dem Split-Datum."""
    if wdf.empty:
        return "n/a"
    dates  = wdf.index.sort_values()
    before = dates[dates < split_date]
    after  = dates[dates >= split_date]
    if before.empty or after.empty:
        return "n/a"
    d_before = wdf.loc[before[-1], "D"]
    d_after  = wdf.loc[after[0],  "D"]
    chg = (1 + d_after) / (1 + d_before) - 1
    return f"{chg:+.1%}"


# ── Hauptprogramm ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true",
                        help="Nur die 6 Testpaare verarbeiten")
    args = parser.parse_args()

    pairs = pd.read_csv("config/pairs_all.csv", dtype=str)

    # Startdatum-Mapping für "relevant"-Klassifizierung in add_fund()
    startdatum_map = {}
    for _, _r in pairs.iterrows():
        _h = _r["H-Nummer"]
        _sd = str(_r.get("Startdatum", "")).strip()
        startdatum_map[_h] = pd.Timestamp(_sd) if _sd and _sd != "nan" else None

    if args.pilot:
        pairs = pairs[pairs["H-Nummer"].isin(PILOT_H)].copy()
        print(f"PILOT-Modus: {len(pairs)} Paare\n")
    else:
        print(f"Vollständiger Lauf: {len(pairs)} Paare\n")

    # ── Eichler-Referenz für Prüfung a ────────────────────────────────────────
    ref_pairs = pd.read_csv("config/pairs.csv", dtype=str)
    # h_ticker in pairs.csv: "0347.HK" → H-Nummer: str(int("0347")).zfill(5) = "00347"
    ref_map = {}   # H-Nummer (5-stellig) → name_eichler
    for _, r in ref_pairs.iterrows():
        htick  = r["h_ticker"]                      # z.B. "0347.HK"
        hcode  = htick.split(".")[0]                # "0347"
        h_num  = str(int(hcode)).zfill(5)           # "00347"
        ref_map[h_num] = r["name_eichler"]

    # Referenz-Abschläge laden (wide → long)
    ref_disc = pd.read_csv("data/processed/discounts.csv",
                           index_col=0, parse_dates=True)
    ref_disc.index = pd.to_datetime(ref_disc.index).tz_localize(None)

    # ── Wechselkurse laden + ffill ────────────────────────────────────────────
    cny_raw = load_fred(RAW_ALL / "fred_cny_usd.csv")
    hkd_raw = load_fred(RAW_ALL / "fred_hkd_usd.csv")
    all_days = pd.date_range(cny_raw.index.min(), cny_raw.index.max(), freq="D")
    cny = cny_raw.reindex(all_days).ffill(limit=5)
    hkd = hkd_raw.reindex(all_days).ffill(limit=5)

    print(f"Wechselkurse: CNY bis {cny_raw.index.max().date()}, "
          f"HKD bis {hkd_raw.index.max().date()}")

    # ── Ergebniscontainer ─────────────────────────────────────────────────────
    all_discounts   = []    # für discounts_all.csv
    status_rows     = []    # für datenstatus_alle.csv
    auffaellig_rows = []    # für auffaelligkeiten_alle.csv

    def add_fund(pruefung, h_num, name, seite, datum, wert, bemerkung=""):
        sd = startdatum_map.get(h_num)
        datum_str = str(datum)
        if sd is None or datum_str in ("", "-"):
            relevant = "ja"
        else:
            try:
                relevant = "nein" if pd.Timestamp(datum_str) < sd else "ja"
            except Exception:
                relevant = "ja"
        auffaellig_rows.append({
            "Pruefung":  pruefung,
            "H-Nummer":  h_num,
            "Name":      name,
            "Seite":     seite,
            "Datum":     datum_str,
            "Wert":      str(wert),
            "Bemerkung": bemerkung,
            "relevant":  relevant,
        })

    # ── Schleife über alle Paare ──────────────────────────────────────────────
    for _, row in pairs.iterrows():
        h_num  = row["H-Nummer"]
        a_num  = str(row["A-Nummer"]).zfill(6)
        name   = row["Name"]
        gruppe = row["Gruppe"]

        tick_h = h_ticker_from_num(h_num)
        fn_h   = safe_fn(tick_h)

        # Startdaten aus CSV (können leer sein für alte Paare)
        sd_h_str = row.get("Startdatum_H", "")
        sd_a_str = row.get("Startdatum_A", "")
        ed_str   = row.get("Enddatum", "")

        sd_h = pd.Timestamp(sd_h_str) if pd.notna(sd_h_str) and sd_h_str else None
        sd_a = pd.Timestamp(sd_a_str) if pd.notna(sd_a_str) and sd_a_str else None
        ed   = pd.Timestamp(ed_str)   if pd.notna(ed_str)   and ed_str   else None

        # Rohdaten laden
        raw_h = load_prices(RAW_ALL / f"h_{fn_h}.csv")
        raw_a = load_prices(RAW_ALL / f"a_{a_num}.csv")

        status_h = "geladen" if raw_h is not None else \
                   ("leer" if (RAW_ALL / f"h_{fn_h}.csv").exists() else "nicht erreichbar")
        status_a = "geladen" if raw_a is not None else \
                   ("leer" if (RAW_ALL / f"a_{a_num}.csv").exists() else "nicht erreichbar")

        if raw_h is None or raw_a is None:
            status_rows.append({
                "H-Nummer": h_num, "Name": name, "Gruppe": gruppe,
                "Status_H": status_h, "Status_A": status_a,
                "Erster_Kurs_H": "", "Erster_Kurs_A": "",
                "Letzter_Kurs_H": "", "Letzter_Kurs_A": "",
                "Wochen": 0,
                "Entfernte_Tage_H": 0, "Entfernte_Tage_A": 0,
                "Abgeschnittene_Tage_H": 0, "Abgeschnittene_Tage_A": 0,
                "Laengste_Pause_H": 0, "Laengste_Pause_A": 0,
            })
            continue

        # ── Datumschnitte zählen ──────────────────────────────────────────────
        # Abgeschnittene Tage = Zeilen, die außerhalb des gültigen Zeitraums liegen
        cut_h = 0
        cut_a = 0

        if sd_h is not None and sd_h > pd.Timestamp("2000-01-01"):
            cut_h += int((raw_h.index < sd_h).sum())
        if ed is not None:
            cut_h += int((raw_h.index > ed).sum())

        if sd_a is not None and sd_a > pd.Timestamp("2000-01-01"):
            cut_a += int((raw_a.index < sd_a).sum())
        if ed is not None:
            cut_a += int((raw_a.index > ed).sum())

        # Datumschnitte anwenden
        ph = raw_h["Close"].copy()
        vh = raw_h["Volume"].copy()
        pa = raw_a["Close"].copy()
        va = raw_a["Volume"].copy()

        if sd_h is not None:
            ph = ph[ph.index >= sd_h]
            vh = vh[vh.index >= sd_h]
        if sd_a is not None:
            pa = pa[pa.index >= sd_a]
            va = va[va.index >= sd_a]
        if ed is not None:
            ph = ph[ph.index <= ed]
            vh = vh[vh.index <= ed]
            pa = pa[pa.index <= ed]
            va = va[va.index <= ed]

        # Volume-Filter (entfernte Tage = Pausentage ohne echten Handel)
        rem_h = int((vh == 0).sum())
        rem_a = int((va == 0).sum())

        ph_filt = ph[vh > 0]
        pa_filt = pa[va > 0]

        if ph_filt.empty or pa_filt.empty:
            status_rows.append({
                "H-Nummer": h_num, "Name": name, "Gruppe": gruppe,
                "Status_H": "leer nach Filter", "Status_A": "leer nach Filter",
                "Erster_Kurs_H": "", "Erster_Kurs_A": "",
                "Letzter_Kurs_H": "", "Letzter_Kurs_A": "",
                "Wochen": 0,
                "Entfernte_Tage_H": rem_h, "Entfernte_Tage_A": rem_a,
                "Abgeschnittene_Tage_H": cut_h, "Abgeschnittene_Tage_A": cut_a,
                "Laengste_Pause_H": 0, "Laengste_Pause_A": 0,
            })
            continue

        # Abschläge berechnen
        wdf = weekly_discounts(ph_filt, pa_filt, cny, hkd)

        # Prüfung b — erster Kurs vs. Erstnotiz ──────────────────────────────
        for side, prices_filt, sd in [("H", ph_filt, sd_h), ("A", pa_filt, sd_a)]:
            if prices_filt.empty:
                continue
            first_kurs = prices_filt.index.min()
            ref_date   = max(sd, pd.Timestamp("2000-01-01")) if sd else pd.Timestamp("2000-01-01")
            gap_days   = (first_kurs - ref_date).days
            if gap_days > 10:
                add_fund("b", h_num, name, side, first_kurs.date(),
                         f"{gap_days} Tage",
                         f"Startdatum_{side}: {ref_date.date()}")

        # Prüfung c — Tagesschwankungsgrenze A-Aktien ─────────────────────────
        if len(pa_filt) > 1:
            pa_sorted  = pa_filt.sort_index()
            valid_idx  = pa_sorted.index

            # Ersten 10 Handelstage nach Erstnotiz auslassen
            skip_until = valid_idx[min(10, len(valid_idx) - 1)]

            for i in range(1, len(pa_sorted)):
                date_curr = pa_sorted.index[i]
                if date_curr <= skip_until:
                    continue
                date_prev = pa_sorted.index[i - 1]
                chg = pa_sorted.iloc[i] / pa_sorted.iloc[i - 1] - 1
                limit = circuit_limit(a_num, date_curr)
                if abs(chg) > limit:
                    # Handelspause davor?
                    gap = (date_curr - date_prev).days
                    bem = f"Limit ±{limit:.0%}"
                    if gap > 1:
                        bem += f"; Lücke in den Yahoo-Daten oder Handelspause {gap} Tage davor"
                    add_fund("c", h_num, name, "A", date_curr.date(),
                             f"{chg:+.1%}", bem)

        # Prüfung d — Tagessprünge H-Aktien > 30 % ───────────────────────────
        if len(ph_filt) > 1:
            ph_sorted = ph_filt.sort_index()
            for i in range(1, len(ph_sorted)):
                date_curr = ph_sorted.index[i]
                date_prev = ph_sorted.index[i - 1]
                chg = ph_sorted.iloc[i] / ph_sorted.iloc[i - 1] - 1
                if abs(chg) > 0.30:
                    gap = (date_curr - date_prev).days
                    bem = "ungeklärt"
                    if gap > 1:
                        bem = f"Handelspause {gap} Tage davor; ungeklärt"
                    add_fund("d", h_num, name, "H", date_curr.date(),
                             f"{chg:+.1%}", bem)

        # Prüfung e — Splits ──────────────────────────────────────────────────
        splits_h = load_splits(RAW_ALL / f"splits_h_{fn_h}.csv")
        splits_a = load_splits(RAW_ALL / f"splits_a_{a_num}.csv")
        asym = find_asym_splits(splits_h, splits_a, window_days=90)
        for sp in asym:
            chg_str = d_change_around(wdf, sp["date"])
            add_fund("e", h_num, name, sp["side"], sp["date"].date(),
                     f"×{sp['factor']:.2f}",
                     f"(1+D)-Änderung: {chg_str}")

        # Prüfung f — Wochensprünge > 25 % in (1+D) ──────────────────────────
        if len(wdf) >= 2:
            op = 1 + wdf["D"]
            ratio = op / op.shift(1)
            chg   = ratio - 1
            for date, val in chg.items():
                if pd.isna(val):
                    continue
                if abs(val) > 0.25:
                    add_fund("f", h_num, name, "-", date.date(),
                             f"{val:+.1%}", "")

        # Prüfung g — unplausibler Median-Abschlag ────────────────────────────
        if not wdf.empty:
            med = wdf["D"].median()
            if med < -0.90 or med > 0.50:
                add_fund("g", h_num, name, "-", "-",
                         f"Median D = {med:.3f}", "")

        # Prüfung h — Handelspausen > 60 Tage ────────────────────────────────
        for side, prices_filt in [("H", ph_filt), ("A", pa_filt)]:
            for gap in gaps_over(prices_filt, threshold_days=60):
                add_fund("h", h_num, name, side, gap["start"],
                         f"{gap['days']} Tage",
                         f"bis {gap['end']}")

        # Prüfung a — Abgleich mit 17 Eichler-Firmen ─────────────────────────
        if h_num in ref_map:
            eichler_name = ref_map[h_num]
            if eichler_name in ref_disc.columns:
                ref_col = ref_disc[eichler_name].dropna()
                for date, d_new in wdf["D"].items():
                    if date not in ref_col.index:
                        continue
                    d_old = ref_col.loc[date]
                    diff  = abs(d_new - d_old)
                    if diff > 0.001:
                        add_fund("a", h_num, name, "-", date.date(),
                                 f"diff={diff:.5f}",
                                 f"neu={d_new:.6f} alt={d_old:.6f}")

        # ISO-Woche für discounts_all.csv (nur wenn Daten vorhanden)
        if not wdf.empty:
            iso = wdf.index.to_series().dt.isocalendar()
            wdf["iso_week"] = (iso["year"].astype(str) + "-W" +
                               iso["week"].astype(str).str.zfill(2))
            wdf["h_code"]   = h_num
            all_discounts.append(wdf[["iso_week", "h_code", "D"]].reset_index())

        # Statustabelle
        status_rows.append({
            "H-Nummer":            h_num,
            "Name":                name,
            "Gruppe":              gruppe,
            "Status_H":            status_h,
            "Status_A":            status_a,
            "Erster_Kurs_H":       ph_filt.index.min().date(),
            "Erster_Kurs_A":       pa_filt.index.min().date(),
            "Letzter_Kurs_H":      ph_filt.index.max().date(),
            "Letzter_Kurs_A":      pa_filt.index.max().date(),
            "Wochen":              len(wdf),
            "Entfernte_Tage_H":    rem_h,
            "Entfernte_Tage_A":    rem_a,
            "Abgeschnittene_Tage_H": cut_h,
            "Abgeschnittene_Tage_A": cut_a,
            "Laengste_Pause_H":    longest_gap(ph_filt),
            "Laengste_Pause_A":    longest_gap(pa_filt),
        })

        print(f"  {h_num} {name}: {len(wdf)} Wochen")

    # ── discounts_all.csv ─────────────────────────────────────────────────────
    if all_discounts:
        disc_df = pd.concat(all_discounts, ignore_index=True)
        disc_df = disc_df.rename(columns={"date": "date"})
        disc_df["date"] = disc_df["date"].dt.strftime("%Y-%m-%d")
        # Nummern immer als Text (fünfstellig)
        disc_df["h_code"] = disc_df["h_code"].astype(str).str.zfill(5)
        disc_df = disc_df[["date", "iso_week", "h_code", "D"]]
        disc_df.to_csv(PROCESSED / "discounts_all.csv", index=False)
        print(f"\ndiscounts_all.csv: {len(disc_df)} Zeilen")

    # ── datenstatus_alle.csv ──────────────────────────────────────────────────
    status_df = pd.DataFrame(status_rows)
    status_df.to_csv(REPORTS / "datenstatus_alle.csv", index=False)

    # ── auffaelligkeiten_alle.csv ─────────────────────────────────────────────
    auf_df = pd.DataFrame(auffaellig_rows)
    if not auf_df.empty:
        auf_df = auf_df[["Pruefung", "H-Nummer", "Name", "Seite",
                          "Datum", "Wert", "Bemerkung", "relevant"]]
    auf_df.to_csv(REPORTS / "auffaelligkeiten_alle.csv", index=False)

    # ── anzahl_paare_je_woche.csv (Abschnitt 8) ───────────────────────────────
    if all_discounts:
        _count_brauchbare(disc_df, pairs, REPORTS)

    # ── DATENBERICHT_ALLE.md ──────────────────────────────────────────────────
    _write_report(status_df, auf_df, disc_df if all_discounts else pd.DataFrame(),
                  cny_raw, hkd_raw, args.pilot, pairs)


def _count_brauchbare(disc_df: pd.DataFrame, pairs: pd.DataFrame,
                      reports_dir: Path):
    """
    Abschnitt 8: Anzahl brauchbarer Paare je ISO-Woche.
    Brauchbar = aktueller Wert vorhanden UND Wert 52 Wochen vorher
                (oder letzter verfügbarer aus 4 Wochen davor).
    Nur Anzahl, keine Deltas.
    """
    # pairs_all Gruppe-Mapping
    gruppe_map = dict(zip(pairs["H-Nummer"].str.zfill(5), pairs["Gruppe"]))

    # Pivot: iso_week × h_code
    pivot = disc_df.pivot_table(index="iso_week", columns="h_code",
                                values="D", aggfunc="first")
    pivot = pivot.sort_index()
    all_weeks = list(pivot.index)

    rows = []
    for w_idx, week in enumerate(all_weeks):
        current_vals = pivot.loc[week].dropna()
        count_orig   = 0
        count_ext    = 0

        for h_code, _ in current_vals.items():
            # Suche Jahreswert: exakt W-52, sonst letzter in W-56 bis W-53
            target_pos = w_idx - 52
            if target_pos < 0:
                continue
            # Fenster: W-56 bis W-52 (inkl.)
            window_start = max(0, w_idx - 56)
            window_end   = w_idx - 52          # inkl.
            candidates   = []
            for wi in range(window_start, window_end + 1):
                wk = all_weeks[wi]
                if h_code in pivot.columns and pd.notna(pivot.at[wk, h_code]):
                    candidates.append(wk)
            if not candidates:
                continue

            g = gruppe_map.get(h_code, "")
            if "Eichler" in g:
                count_orig += 1
            else:
                count_ext += 1

        rows.append({"iso_week": week,
                     "Eichler_Original": count_orig,
                     "Erweitert": count_ext,
                     "Gesamt": count_orig + count_ext})

    count_df = pd.DataFrame(rows)
    count_df.to_csv(reports_dir / "anzahl_paare_je_woche.csv", index=False)
    print(f"anzahl_paare_je_woche.csv: {len(count_df)} Wochen")


def _write_report(status_df: pd.DataFrame, auf_df: pd.DataFrame,
                  disc_df: pd.DataFrame, cny_raw: pd.Series,
                  hkd_raw: pd.Series, pilot: bool, pairs: pd.DataFrame):
    n_total      = len(status_df)
    n_mit_wochen = int((pd.to_numeric(status_df["Wochen"], errors="coerce")
                        .fillna(0).astype(int) > 0).sum()) if not status_df.empty else 0

    pruef_counts   = {}
    pruef_relevant = {}
    pruef_vor      = {}
    if not auf_df.empty:
        pruef_counts = auf_df.groupby("Pruefung").size().to_dict()
        if "relevant" in auf_df.columns:
            pruef_relevant = (auf_df[auf_df["relevant"] == "ja"]
                              .groupby("Pruefung").size().to_dict())
            pruef_vor      = (auf_df[auf_df["relevant"] == "nein"]
                              .groupby("Pruefung").size().to_dict())

    lines = []
    modus = "PILOT (6 Paare)" if pilot else "Vollständig"
    lines.append(f"# Datenbericht alle Paare — Eichler-Test ({modus})\n\n")
    lines.append(f"Stand: 2027-01-01 | "
                 f"{n_mit_wochen} von {n_total} Paaren haben Wochenwerte\n\n")
    lines.append(f"Wechselkurse bis: CNY {cny_raw.index.max().date()}, "
                 f"HKD {hkd_raw.index.max().date()}\n\n")
    lines.append("---\n\n")

    # Paare ohne Wochenwerte
    if not status_df.empty:
        zero_df = status_df[
            pd.to_numeric(status_df["Wochen"], errors="coerce").fillna(0).astype(int) == 0
        ]
        if not zero_df.empty:
            pairs_idx = pairs.set_index("H-Nummer") if not pairs.empty else pd.DataFrame()
            n_zero = len(zero_df)
            lines.append(f"## {n_zero} Paare ohne Wochenwerte\n\n")
            lines.append("| H-Nummer | Name | Grund |\n")
            lines.append("|---|---|---|\n")
            for _, r in zero_df.iterrows():
                h_num_r  = r["H-Nummer"]
                enddatum = ""
                if not pairs_idx.empty and h_num_r in pairs_idx.index:
                    ed_val = pairs_idx.at[h_num_r, "Enddatum"]
                    enddatum = "" if pd.isna(ed_val) else str(ed_val).strip()
                if enddatum:
                    grund = f"beendet — Enddatum {enddatum}; A oder H nicht erreichbar"
                elif str(r.get("Status_H", "")) == "nicht erreichbar":
                    grund = "H nicht erreichbar — neu notiert, noch nicht im Yahoo-Feed"
                else:
                    letzter = str(r.get("Letzter_Kurs_H", "")).strip()
                    grund = f"unvollständig — Yahoo liefert H nur mit Datum {letzter}"
                lines.append(f"| {h_num_r} | {r['Name']} | {grund} |\n")
            lines.append("\n---\n\n")

    # Statustabelle
    lines.append("## Status je Paar\n\n")
    cols = ["H-Nummer", "Name", "Gruppe", "Status_H", "Status_A",
            "Erster_Kurs_H", "Letzter_Kurs_H", "Wochen",
            "Entfernte_Tage_H", "Entfernte_Tage_A",
            "Abgeschnittene_Tage_H", "Abgeschnittene_Tage_A"]
    lines.append("| " + " | ".join(cols) + " |\n")
    lines.append("| " + " | ".join(["---"] * len(cols)) + " |\n")
    for _, r in status_df.iterrows():
        vals = [str(r.get(c, "—")) for c in cols]
        lines.append("| " + " | ".join(vals) + " |\n")
    lines.append("\n")

    # Prüfungs-Zusammenfassung
    lines.append("## Prüfungen a–h — Anzahl Funde\n\n")
    lines.append("| Prüfung | Beschreibung | Funde gesamt | davon relevant | vor Startdatum |\n")
    lines.append("|---|---|---|---|---|\n")
    desc = {
        "a": "Abgleich Eichler-Referenz (Toleranz 0,001)",
        "b": "Erster Kurs mehr als 10 Tage nach Erstnotiz",
        "c": "Unmögliche Tagesschwankung A-Aktie (Limit überschritten)",
        "d": "Tagessprung H-Aktie > 30 %",
        "e": "Asymmetrischer Split (nur eine Seite)",
        "f": "Wochensprung (1+D) > 25 %",
        "g": "Median-Abschlag außerhalb –90 % / +50 %",
        "h": "Handelspause > 60 Kalendertage",
    }
    for p, d in desc.items():
        n    = pruef_counts.get(p, 0)
        nrel = pruef_relevant.get(p, 0)
        nvor = pruef_vor.get(p, 0)
        lines.append(f"| {p} | {d} | {n} | {nrel} | {nvor} |\n")
    lines.append("\n")

    # Brauchbare Paare — Stichproben-Zeilen
    count_path = REPORTS / "anzahl_paare_je_woche.csv"
    if count_path.exists():
        cnt = pd.read_csv(count_path)
        stichproben = ["2016-W01", "2017-W27", "2022-W01"]
        last_week   = cnt["iso_week"].iloc[-1] if len(cnt) else ""
        if last_week:
            stichproben.append(last_week)
        lines.append("## Brauchbare Paare (Stichproben)\n\n")
        lines.append("| Woche | Eichler Original | Erweitert | Gesamt |\n")
        lines.append("|---|---|---|---|\n")
        for w in stichproben:
            sub = cnt[cnt["iso_week"] == w]
            if sub.empty:
                lines.append(f"| {w} | — | — | — |\n")
            else:
                r = sub.iloc[0]
                lines.append(f"| {w} | {int(r['Eichler_Original'])} | "
                              f"{int(r['Erweitert'])} | {int(r['Gesamt'])} |\n")
        lines.append("\n")

    # Ungeklärte Funde
    if not auf_df.empty:
        ungeklaert = auf_df[auf_df["Bemerkung"].str.contains("ungeklärt", na=False)]
        if not ungeklaert.empty:
            lines.append("## Ungeklärte Funde\n\n")
            lines.append("| Prüfung | H-Nummer | Name | Datum | Wert |\n")
            lines.append("|---|---|---|---|---|\n")
            for _, r in ungeklaert.iterrows():
                lines.append(f"| {r['Pruefung']} | {r['H-Nummer']} | "
                              f"{r['Name']} | {r['Datum']} | {r['Wert']} |\n")
            lines.append("\n")

    with open(REPORTS / "DATENBERICHT_ALLE.md", "w", encoding="utf-8") as f:
        f.writelines(lines)
    print("DATENBERICHT_ALLE.md geschrieben.")


if __name__ == "__main__":
    main()
