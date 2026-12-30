"""
01_fetch.py  —  Kurse und Wechselkurse laden
Schritt 2 des Eichler-Nachbaus.

Speichert in data/raw/:
  h_<ticker>.csv       H-Share-Tageskurse (Yahoo, unadjusted Close)
  a_<ticker>.csv       A-Share-Tageskurse (Yahoo oder AKShare, unadjusted)
  splits_h_<ticker>.csv  Split-History H-Share
  splits_a_<ticker>.csv  Split-History A-Share (soweit verfügbar)
  fred_cny_usd.csv     CNY/USD Tageskurse (FRED DEXCHUS)
  fred_hkd_usd.csv     HKD/USD Tageskurse (FRED DEXHKUS)

Führt außerdem den Split-Test an drei Paaren durch (A und H):
  split_test_report.txt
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
    ticker = row["h_ticker"]
    out = RAW / f"h_{ticker.replace('.','_')}.csv"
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
        # Split-History speichern
        splits = t.splits
        if not splits.empty:
            splits.to_csv(RAW / f"splits_h_{ticker.replace('.','_')}.csv")
        print(f"  {ticker}: {len(df)} Zeilen, {splits.shape[0] if not splits.empty else 0} Splits")
    except Exception as e:
        print(f"  {ticker}: FEHLER — {e}")

# ── 2. A-Share-Kurse ─────────────────────────────────────────────────────────

print("\nLade A-Share-Kurse...")
for _, row in pairs.iterrows():
    source  = row["a_source"]
    a_raw   = str(row["a_ticker"])
    ticker_yahoo = a_raw + (".SS" if a_raw.startswith("6") else ".SZ") if source == "yahoo" else a_raw
    out = RAW / f"a_{a_raw}.csv"
    if out.exists():
        print(f"  {a_raw}: bereits vorhanden, überspringe")
        continue

    if source == "yahoo":
        try:
            t = yf.Ticker(ticker_yahoo)
            df = t.history(start=START, end=END, auto_adjust=False)
            if df.empty:
                print(f"  {a_raw} (yahoo): LEER")
                continue
            df = df[["Close", "Volume"]].copy()
            df.index.name = "date"
            df.to_csv(out)
            splits = t.splits
            if not splits.empty:
                splits.to_csv(RAW / f"splits_a_{a_raw}.csv")
            print(f"  {a_raw} (yahoo): {len(df)} Zeilen, {splits.shape[0] if not splits.empty else 0} Splits")
        except Exception as e:
            print(f"  {a_raw} (yahoo): FEHLER — {e}")

    elif source == "akshare":
        try:
            sym = a_raw.zfill(6)
            df = ak.stock_zh_a_hist_em(symbol=sym, period="daily",
                                        start_date=START.replace("-",""),
                                        end_date=END.replace("-",""),
                                        adjust="")
            if df.empty:
                print(f"  {a_raw} (akshare): LEER")
                continue
            df = df.rename(columns={"日期": "date", "收盘": "Close", "成交量": "Volume"})
            df = df[["date", "Close", "Volume"]].set_index("date")
            df.index = pd.to_datetime(df.index)
            df.to_csv(out)
            print(f"  {a_raw} (akshare): {len(df)} Zeilen")
        except Exception as e:
            print(f"  {a_raw} (akshare): FEHLER — {e}")

# ── 3. FRED-Wechselkurse ─────────────────────────────────────────────────────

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
        df = pd.read_csv(io.StringIO(resp.text), parse_dates=["DATE"], index_col="DATE")
        df.columns = ["rate"]
        df = df[df["rate"] != "."].copy()
        df["rate"] = df["rate"].astype(float)
        df.to_csv(out)
        print(f"  {series_id}: {len(df)} Zeilen ({df.index[0].date()} bis {df.index[-1].date()})")
    except Exception as e:
        print(f"  {series_id}: FEHLER — {e}")

# ── 4. Split-Test an drei Paaren (A und H) ───────────────────────────────────

print("\nSplit-Test an drei Paaren...")
TEST_PAIRS = [
    {"name": "Angang Steel",    "h": "0347.HK", "a_yahoo": "000898.SZ", "a_ak": "000898"},
    {"name": "Tsingtao Brewery","h": "0168.HK", "a_yahoo": "600600.SS", "a_ak": "600600"},
    {"name": "Maanshan Iron",   "h": "0323.HK", "a_yahoo": "600808.SS", "a_ak": "600808"},
]

report_lines = ["Split-Test an drei Paaren\n" + "="*50 + "\n"]
report_lines.append("Ziel: Vergleich Yahoo Close (split-bereinigt) mit AKShare (unangepasst) für A-Shares UND H-Shares.\n")

# AKShare HK-Funktion ermitteln
ak_hk_func = None
try:
    # Versuche stock_hk_hist
    test_hk = ak.stock_hk_hist(symbol="00347", period="daily",
                                start_date="20200101", end_date="20201231", adjust="")
    if not test_hk.empty:
        ak_hk_func = "stock_hk_hist"
        report_lines.append("AKShare HK-Funktion: stock_hk_hist — verfügbar\n")
except Exception as e:
    report_lines.append(f"AKShare stock_hk_hist: nicht verfügbar ({e})\n")
    try:
        test_hk2 = ak.stock_hk_daily(symbol="00347", adjust="")
        if not test_hk2.empty:
            ak_hk_func = "stock_hk_daily"
            report_lines.append("AKShare HK-Funktion: stock_hk_daily — verfügbar\n")
    except Exception as e2:
        report_lines.append(f"AKShare stock_hk_daily: nicht verfügbar ({e2})\n")
        report_lines.append("HINWEIS: Kein AKShare-Zugriff auf HK-Kurse. H-Share-Vergleich nicht möglich.\n")

for tp in TEST_PAIRS:
    report_lines.append(f"\n--- {tp['name']} ---\n")

    # A-Share: Yahoo vs AKShare
    try:
        yf_a = yf.Ticker(tp["a_yahoo"]).history(start="2010-01-01", end="2026-12-31", auto_adjust=False)["Close"]
        yf_a.index = pd.to_datetime(yf_a.index).tz_localize(None)

        ak_a = ak.stock_zh_a_hist_em(symbol=tp["a_ak"].zfill(6), period="daily",
                                      start_date="20100101", end_date="20261231", adjust="")
        ak_a = ak_a.rename(columns={"日期": "date", "收盘": "Close"})
        ak_a["date"] = pd.to_datetime(ak_a["date"])
        ak_a = ak_a.set_index("date")["Close"]

        common_a = yf_a.index.intersection(ak_a.index)
        ratio_a = (yf_a.loc[common_a] / ak_a.loc[common_a]).dropna()
        mean_r = ratio_a.mean()
        std_r  = ratio_a.std()
        big_diff = (ratio_a - mean_r).abs() > 3 * std_r
        report_lines.append(f"  A-Share ({tp['a_yahoo']}): {len(common_a)} gemeinsame Tage\n")
        report_lines.append(f"  Yahoo/AKShare-Ratio: Mittel={mean_r:.6f}, StdAbw={std_r:.6f}\n")
        report_lines.append(f"  Tage mit Ratio-Sprung > 3σ: {big_diff.sum()}\n")
        if big_diff.sum() > 0:
            report_lines.append(f"  Erste Sprünge: {ratio_a[big_diff].head(5).to_string()}\n")
        if abs(mean_r - 1.0) < 0.001 and std_r < 0.005:
            report_lines.append("  Ergebnis A: Yahoo und AKShare stimmen überein.\n")
        else:
            report_lines.append(f"  Ergebnis A: ABWEICHUNG. Ratio-Mittel ≠ 1.0 (Differenz: {abs(mean_r-1.0):.4f}). Yahoo evtl. falsch angepasst.\n")
    except Exception as e:
        report_lines.append(f"  A-Share-Vergleich fehlgeschlagen: {e}\n")

    # H-Share: Yahoo vs AKShare (falls verfügbar)
    if ak_hk_func:
        try:
            yf_h = yf.Ticker(tp["h"]).history(start="2010-01-01", end="2026-12-31", auto_adjust=False)["Close"]
            yf_h.index = pd.to_datetime(yf_h.index).tz_localize(None)

            hk_sym = tp["h"].replace(".HK","").zfill(5)
            if ak_hk_func == "stock_hk_hist":
                ak_h_df = ak.stock_hk_hist(symbol=hk_sym, period="daily",
                                            start_date="20100101", end_date="20261231", adjust="")
            else:
                ak_h_df = ak.stock_hk_daily(symbol=hk_sym, adjust="")

            # Spaltenname normalisieren
            date_col = [c for c in ak_h_df.columns if "日期" in c or "date" in c.lower()][0]
            close_col = [c for c in ak_h_df.columns if "收盘" in c or "close" in c.lower()][0]
            ak_h_df[date_col] = pd.to_datetime(ak_h_df[date_col])
            ak_h = ak_h_df.set_index(date_col)[close_col].astype(float)

            common_h = yf_h.index.intersection(ak_h.index)
            ratio_h = (yf_h.loc[common_h] / ak_h.loc[common_h]).dropna()
            mean_rh = ratio_h.mean()
            std_rh  = ratio_h.std()
            big_diffh = (ratio_h - mean_rh).abs() > 3 * std_rh
            report_lines.append(f"  H-Share ({tp['h']}): {len(common_h)} gemeinsame Tage\n")
            report_lines.append(f"  Yahoo/AKShare-Ratio: Mittel={mean_rh:.6f}, StdAbw={std_rh:.6f}\n")
            report_lines.append(f"  Tage mit Ratio-Sprung > 3σ: {big_diffh.sum()}\n")
            if abs(mean_rh - 1.0) < 0.001 and std_rh < 0.005:
                report_lines.append("  Ergebnis H: Yahoo und AKShare stimmen überein.\n")
            else:
                report_lines.append(f"  Ergebnis H: ABWEICHUNG. Ratio-Mittel ≠ 1.0 (Differenz: {abs(mean_rh-1.0):.4f}). Yahoo evtl. falsch angepasst.\n")
        except Exception as e:
            report_lines.append(f"  H-Share-Vergleich fehlgeschlagen: {e}\n")
    else:
        report_lines.append("  H-Share: AKShare-Vergleich nicht möglich (keine HK-Funktion gefunden).\n")

report_lines.append("\n" + "="*50 + "\n")
report_lines.append("Empfehlung wird in 02_report.py ausgewertet.\n")

with open(RAW / "split_test_report.txt", "w") as f:
    f.writelines(report_lines)

print("\nSplit-Test abgeschlossen. Ergebnis: data/raw/split_test_report.txt")
print("\nFetch abgeschlossen.")
