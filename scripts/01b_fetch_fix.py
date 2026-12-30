"""
01b_fetch_fix.py  —  Ergänzt fehlende Daten aus 01_fetch.py:
  - A-Share-Kurse (Yahoo Finance, Ticker bereits mit Suffix in CSV)
  - Northeast Electric (AKShare, mit Retry)
  - FRED-Wechselkurse (Spalte observation_date)
"""

import pandas as pd
import yfinance as yf
import akshare as ak
import requests
import io
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

RAW = Path("data/raw")
START = "2000-01-01"
END   = "2026-12-31"

pairs = pd.read_csv("config/pairs.csv")

# ── 1. A-Share-Kurse (Yahoo) — a_ticker hat bereits Exchange-Suffix ──────────

print("Lade A-Share-Kurse (Yahoo Finance)...")
for _, row in pairs.iterrows():
    if row["a_source"] != "yahoo":
        continue
    ticker = str(row["a_ticker"])          # z.B. "000898.SZ" — bereits vollständig
    out = RAW / f"a_{ticker.split('.')[0]}.csv"
    if out.exists():
        print(f"  {ticker}: bereits vorhanden, überspringe")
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
            splits.to_csv(RAW / f"splits_a_{ticker.split('.')[0]}.csv")
        print(f"  {ticker}: {len(df)} Zeilen, {splits.shape[0] if not splits.empty else 0} Splits")
    except Exception as e:
        print(f"  {ticker}: FEHLER — {e}")

# ── 2. Northeast Electric A-Share (AKShare, mit Retry) ───────────────────────

print("\nLade Northeast Electric A-Share (AKShare)...")
out_ne = RAW / "a_000585.csv"
if not out_ne.exists():
    for attempt in range(5):
        try:
            df = ak.stock_zh_a_hist_em(symbol="000585", period="daily",
                                        start_date="20000101",
                                        end_date="20261231",
                                        adjust="")
            if df.empty:
                print("  000585: LEER")
                break
            df = df.rename(columns={"日期": "date", "收盘": "Close", "成交量": "Volume"})
            df = df[["date", "Close", "Volume"]].set_index("date")
            df.index = pd.to_datetime(df.index)
            df.to_csv(out_ne)
            print(f"  000585 (akshare): {len(df)} Zeilen")
            break
        except Exception as e:
            print(f"  000585 Versuch {attempt+1}/5: {e}")
            if attempt < 4:
                print(f"  Warte 90 Sekunden...")
                time.sleep(90)
else:
    print("  000585: bereits vorhanden, überspringe")

# ── 3. FRED-Wechselkurse (Spalte: observation_date) ─────────────────────────

print("\nLade FRED-Wechselkurse...")
for series_id, fname in [("DEXCHUS", "fred_cny_usd.csv"), ("DEXHKUS", "fred_hkd_usd.csv")]:
    out = RAW / fname
    if out.exists():
        print(f"  {series_id}: bereits vorhanden, überspringe")
        continue
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        df = pd.read_csv(io.StringIO(resp.text))
        # Spaltenname flexibel behandeln
        date_col = df.columns[0]
        rate_col = df.columns[1]
        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col)
        df.columns = ["rate"]
        df = df[df["rate"].astype(str) != "."].copy()
        df["rate"] = df["rate"].astype(float)
        df.to_csv(out)
        print(f"  {series_id}: {len(df)} Zeilen ({df.index[0].date()} bis {df.index[-1].date()})")
    except Exception as e:
        print(f"  {series_id}: FEHLER — {e}")

print("\nFertig.")
