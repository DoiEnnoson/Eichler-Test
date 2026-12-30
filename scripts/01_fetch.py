"""
01_fetch.py  —  Kurse und Wechselkurse laden (zusammengeführt aus 01_fetch.py + 01b_fetch_fix.py)

Speichert in data/raw/:
  h_<code>.csv           H-Share-Tageskurse (Yahoo, Close + Volume)
  a_<code>.csv           A-Share-Tageskurse (Yahoo oder AKShare, Close + Volume)
  splits_h_<code>.csv    Split-History H-Share (yfinance)
  splits_a_<code>.csv    Split-History A-Share (yfinance, soweit verfügbar)
  fred_cny_usd.csv       CNY/USD Tageskurse (FRED DEXCHUS)
  fred_hkd_usd.csv       HKD/USD Tageskurse (FRED DEXHKUS)

Northeast Electric (000585) wird übersprungen — kein AKShare bis Rate-Limit-Freigabe.
Split-Test kommt in einem eigenen Schritt.
"""

import pandas as pd
import yfinance as yf
import akshare as ak
import requests
import io
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

RAW = Path("data/raw")
RAW.mkdir(parents=True, exist_ok=True)

START = "2000-01-01"
END   = "2026-12-31"

pairs = pd.read_csv("config/pairs.csv")

# ── 1. H-Share-Kurse via Yahoo Finance ──────────────────────────────────────

print("Lade H-Share-Kurse (Yahoo Finance)...")
for _, row in pairs.iterrows():
    ticker = row["h_ticker"]              # z.B. "0347.HK" — vollständig in pairs.csv
    code   = ticker.replace(".", "_")     # Dateiname-safe
    out    = RAW / f"h_{code}.csv"
    if out.exists():
        print(f"  {ticker}: bereits vorhanden")
        continue
    try:
        t = yf.Ticker(ticker)
        df = t.history(start=START, end=END, auto_adjust=False)
        if df.empty:
            print(f"  {ticker}: LEER")
            continue
        df = df[["Close", "Volume"]].copy()
        df.index.name = "date"
        df.to_csv(out)
        splits = t.splits
        if not splits.empty:
            splits.to_csv(RAW / f"splits_h_{code}.csv")
        print(f"  {ticker}: {len(df)} Zeilen, {len(splits)} Splits")
    except Exception as e:
        print(f"  {ticker}: FEHLER — {e}")

# ── 2. A-Share-Kurse ─────────────────────────────────────────────────────────

print("\nLade A-Share-Kurse...")
for _, row in pairs.iterrows():
    source  = row["a_source"]
    a_tick  = str(row["a_ticker"])        # z.B. "000898.SZ" — vollständig in pairs.csv
    a_code  = a_tick.split(".")[0]        # numerischer Code für Dateinamen
    out     = RAW / f"a_{a_code}.csv"
    if out.exists():
        print(f"  {a_code}: bereits vorhanden")
        continue

    if source == "yahoo":
        try:
            t = yf.Ticker(a_tick)         # Ticker als-is — kein doppelter Suffix
            df = t.history(start=START, end=END, auto_adjust=False)
            if df.empty:
                print(f"  {a_code} ({a_tick}): LEER")
                continue
            df = df[["Close", "Volume"]].copy()
            df.index.name = "date"
            df.to_csv(out)
            splits = t.splits
            if not splits.empty:
                splits.to_csv(RAW / f"splits_a_{a_code}.csv")
            print(f"  {a_code} ({a_tick}): {len(df)} Zeilen, {len(splits)} Splits")
        except Exception as e:
            print(f"  {a_code} ({a_tick}): FEHLER — {e}")

    elif source == "akshare":
        # Northeast Electric (000585): übersprungen bis AKShare-Sperre aufgehoben
        print(f"  {a_code} (akshare): übersprungen (AKShare-Sperre, manuell nachholen)")

# ── 3. FRED-Wechselkurse ─────────────────────────────────────────────────────

print("\nLade FRED-Wechselkurse...")
for series_id, fname in [("DEXCHUS", "fred_cny_usd.csv"), ("DEXHKUS", "fred_hkd_usd.csv")]:
    out = RAW / fname
    if out.exists():
        print(f"  {series_id}: bereits vorhanden")
        continue
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        df = pd.read_csv(io.StringIO(resp.text))
        date_col = df.columns[0]          # "observation_date" oder "DATE" — flexibel
        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col)
        df.columns = ["rate"]
        df = df[df["rate"].astype(str) != "."].copy()
        df["rate"] = df["rate"].astype(float)
        df.index.name = "date"
        df.to_csv(out)
        print(f"  {series_id}: {len(df)} Zeilen ({df.index[0].date()} bis {df.index[-1].date()})")
    except Exception as e:
        print(f"  {series_id}: FEHLER — {e}")

print("\nFetch abgeschlossen.")
