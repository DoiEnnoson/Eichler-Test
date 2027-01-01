"""
05_fetch_all.py  —  Kurse und Wechselkurse für alle A/H-Paare laden

Liest config/pairs_all.csv. Speichert in data/raw/all/:
  h_{code}.csv           H-Share (Yahoo, Close + Volume)
  a_{code}.csv           A-Share (Yahoo, Close + Volume)
  splits_h_{code}.csv    H-Split-History
  splits_a_{code}.csv    A-Split-History
  fred_cny_usd.csv       CNY/USD (FRED DEXCHUS)
  fred_hkd_usd.csv       HKD/USD (FRED DEXHKUS)

H-Kürzel: fünfstellige H-Nummer → 4-stellig + .HK  (00168 → 0168.HK)
A-Kürzel: sechsstellige A-Nummer → .SS wenn mit 6 beginnend, sonst .SZ

Aufruf:
  python3 scripts/05_fetch_all.py           # alle Paare
  python3 scripts/05_fetch_all.py --pilot   # nur 6 Testpaare
"""

import argparse
import io
import time
import warnings
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

warnings.filterwarnings("ignore")

PILOT_H = {"00347", "00300", "01211", "00941", "00939", "03750"}

RAW_ALL = Path("data/raw/all")
RAW_ALL.mkdir(parents=True, exist_ok=True)

START   = "2000-01-01"
END_YF  = "2027-01-01"   # yfinance: exklusiv → lädt bis einschließlich 2026-12-31


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def h_ticker(h_nummer: str) -> str:
    """'00168' → '0168.HK' (auf 4 Stellen kürzen)"""
    return str(int(h_nummer)).zfill(4) + ".HK"


def a_ticker(a_nummer: str) -> str:
    """'600600' → '600600.SS',  '000898' → '000898.SZ'"""
    return a_nummer + (".SS" if a_nummer.startswith("6") else ".SZ")


def safe_fn(ticker: str) -> str:
    return ticker.replace(".", "_")


def fetch_yf(ticker: str, retries: int = 3) -> tuple:
    """
    Lädt Tageskurse mit bis zu 3 Versuchen (exponentiellem Backoff).
    Rückgabe: (DataFrame | None, status)
    status: 'geladen' | 'leer' | 'nicht erreichbar'
    """
    for attempt in range(retries):
        try:
            t  = yf.Ticker(ticker)
            df = t.history(start=START, end=END_YF, auto_adjust=False)
            if df.empty:
                return None, "leer"
            df = df[["Close", "Volume"]].copy()
            df.index = pd.to_datetime(df.index).tz_localize(None)
            df.index.name = "date"
            return df, "geladen"
        except Exception:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return None, "nicht erreichbar"


def fetch_splits(ticker: str, retries: int = 3) -> pd.Series:
    for attempt in range(retries):
        try:
            t      = yf.Ticker(ticker)
            splits = t.splits
            splits.index = pd.to_datetime(splits.index).tz_localize(None)
            return splits
        except Exception:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return pd.Series(dtype=float)


def fetch_fred(series_id: str, retries: int = 3) -> pd.DataFrame | None:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    for attempt in range(retries):
        try:
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            df = pd.read_csv(io.StringIO(resp.text))
            date_col = df.columns[0]
            df[date_col] = pd.to_datetime(df[date_col])
            df = df.set_index(date_col)
            df.columns = ["rate"]
            df = df[df["rate"].astype(str) != "."].copy()
            df["rate"] = df["rate"].astype(float)
            df.index.name = "date"
            return df
        except Exception:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return None


# ── Hauptprogramm ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true",
                        help="Nur die 6 Testpaare laden")
    args = parser.parse_args()

    pairs = pd.read_csv("config/pairs_all.csv", dtype=str)

    if args.pilot:
        pairs = pairs[pairs["H-Nummer"].isin(PILOT_H)].copy()
        print(f"PILOT-Modus: {len(pairs)} Paare\n")
    else:
        print(f"Vollständiger Lauf: {len(pairs)} Paare\n")

    status_rows = []

    # ── H-Share-Kurse ─────────────────────────────────────────────────────────
    print("Lade H-Share-Kurse...")
    for _, row in pairs.iterrows():
        h_num  = row["H-Nummer"]
        tick   = h_ticker(h_num)
        fn     = safe_fn(tick)
        out    = RAW_ALL / f"h_{fn}.csv"

        if out.exists():
            df = pd.read_csv(out)
            status = "geladen (Cache)"
            n = len(df)
        else:
            df, status = fetch_yf(tick)
            n = len(df) if df is not None else 0
            if df is not None:
                df.to_csv(out)
            # Splits
            splits = fetch_splits(tick)
            if not splits.empty:
                splits.to_csv(RAW_ALL / f"splits_h_{fn}.csv", header=["ratio"])
            time.sleep(1.5)

        label = f"  {tick}: {status}" + (f", {n} Zeilen" if n else "")
        print(label)
        status_rows.append({"H-Nummer": h_num, "Seite": "H",
                             "Ticker": tick, "Status": status})

    # ── A-Share-Kurse ─────────────────────────────────────────────────────────
    print("\nLade A-Share-Kurse...")
    for _, row in pairs.iterrows():
        h_num  = row["H-Nummer"]
        a_num  = str(row["A-Nummer"]).zfill(6)
        tick   = a_ticker(a_num)
        out    = RAW_ALL / f"a_{a_num}.csv"

        if out.exists():
            df = pd.read_csv(out)
            status = "geladen (Cache)"
            n = len(df)
        else:
            df, status = fetch_yf(tick)
            n = len(df) if df is not None else 0
            if df is not None:
                df.to_csv(out)
            splits = fetch_splits(tick)
            if not splits.empty:
                splits.to_csv(RAW_ALL / f"splits_a_{a_num}.csv", header=["ratio"])
            time.sleep(1.5)

        label = f"  {tick}: {status}" + (f", {n} Zeilen" if n else "")
        print(label)
        status_rows.append({"H-Nummer": h_num, "Seite": "A",
                             "Ticker": tick, "Status": status})

    # ── FRED-Wechselkurse ─────────────────────────────────────────────────────
    print("\nLade FRED-Wechselkurse...")
    for series_id, fname in [("DEXCHUS", "fred_cny_usd.csv"),
                              ("DEXHKUS", "fred_hkd_usd.csv")]:
        out = RAW_ALL / fname
        if out.exists():
            print(f"  {series_id}: bereits vorhanden")
            continue
        df = fetch_fred(series_id)
        if df is not None:
            df.to_csv(out)
            print(f"  {series_id}: {len(df)} Zeilen "
                  f"({df.index[0].date()} bis {df.index[-1].date()})")
        else:
            print(f"  {series_id}: nicht erreichbar")

    # ── Abschlussmeldung ──────────────────────────────────────────────────────
    sdf = pd.DataFrame(status_rows)
    n_ok    = sdf["Status"].str.startswith("geladen").sum()
    n_leer  = (sdf["Status"] == "leer").sum()
    n_nicht = (sdf["Status"] == "nicht erreichbar").sum()

    print(f"\nFertig: {n_ok} geladen, {n_leer} leer, {n_nicht} nicht erreichbar")
    if n_leer or n_nicht:
        print("Fehlende Ticker:")
        miss = sdf[sdf["Status"].isin(["leer", "nicht erreichbar"])]
        for _, r in miss.iterrows():
            h_row = pairs[pairs["H-Nummer"] == r["H-Nummer"]]
            name  = h_row["Name"].values[0] if len(h_row) else "?"
            print(f"  {r['Ticker']}  ({name}, {r['Status']})")


if __name__ == "__main__":
    main()
