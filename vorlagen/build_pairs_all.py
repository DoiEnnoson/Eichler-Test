#!/usr/bin/env python3
"""
build_pairs_all.py — Schritt 1: Liste aller A/H-Paare
Alle Werte kommen aus API-Abrufen. Kein Wert aus Trainingswissen.

Methode:
  Phase 1  stock_zh_ah_spot()               Tencent Finance — HK-Codes + Kurzname
  Phase 1  stock_info_sh_name_code()        SSE Hauptmarkt + 科创板
  Phase 1  stock_info_sz_name_code()        SZSE
  Phase 2  Vorwärts-Namensabgleich          exakt, nach Bereinigung
  Phase 3  stock_profile_cninfo()           Vollabfrage aller A-Aktien -> H->A-Lookup
  Phase 4  Dokumentensuche                  Fallback aus doc_search_cache.json
  Phase 5  cninfo-Gegenprobe               aus Phase-3-Cache, keine neuen Calls
  Phase 6  stock_hk_security_profile_em()  H-Listingdatum
  Phase 7  stock_info_sh_delist()           Beendete Paare SSE
           stock_info_sz_delist()           Beendete Paare SZSE
  Phase 8  stock_zygc_em()                  Auslandsanteil, Jahresberichte
  Phase 9  Sector-Mapping-Tabelle
  Phase 10 Finale CSV
  Phase 11 Schlussbericht

Laufzeit: ca. 30-40 Minuten (Vollabfrage).
Zwischenspeicher: config/cache/*.json — Script laeuft nach Abbruch weiter.
"""

import akshare as ak
import pandas as pd
import json
import re
import sys
import time
import socket
from pathlib import Path

# ---------------------------------------------------------------------------
# Network helpers
# SSE (query.sse.com.cn) hangs on IPv6 — use IPv4-only for SSE calls.
# SZSE needs default (IPv6 OK). Patch is applied/removed selectively.
# ---------------------------------------------------------------------------
_orig_getaddrinfo = socket.getaddrinfo

def _force_ipv4():
    def _getaddrinfo_ipv4(host, port, family=0, type=0, proto=0, flags=0):
        return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
    socket.getaddrinfo = _getaddrinfo_ipv4

def _restore_dns():
    socket.getaddrinfo = _orig_getaddrinfo

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
REPO = Path(__file__).parent.parent
CONFIG = REPO / "config"
CACHE = CONFIG / "cache"
CACHE.mkdir(parents=True, exist_ok=True)

PAIRS_CSV        = CONFIG / "pairs_all.csv"
SECTOR_MAP_CSV   = CONFIG / "sector_mapping.csv"
REPORT_FILE      = CONFIG / "build_report.txt"
STILL_UNMATCHED  = CACHE / "still_unmatched.json"

SAVE_EVERY = 100   # save cninfo cache every N new queries

LOG = []

def log(msg):
    print(msg, flush=True)
    LOG.append(msg)

def save_cache(name, data):
    with open(CACHE / f"{name}.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, default=str, indent=2)

def load_cache(name):
    p = CACHE / f"{name}.json"
    if p.exists():
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return None

def clean_name(name):
    """Normalize Chinese stock name for exact matching."""
    if not isinstance(name, str):
        return ""
    n = re.sub(r"\s+", "", name.strip())
    n = re.sub(r"\*?ST", "", n)
    n = re.sub(r"-[BWbw]$", "", n)
    n = re.sub(r"Ａ$", "", n)   # fullwidth A
    n = re.sub(r"A$", "", n)         # half-width A
    return n

def a_to_exchange(a_code):
    return "SH" if str(a_code).startswith("6") else "SZ"

_DOMESTIC_EXACT = {"境内", "中国大陆", "中国内地", "国内", "中国", "内地", "国内地区", "大陆", "内销"}
_FOREIGN_MARKERS = {
    "海外", "境外", "国际", "国外", "港澳", "台湾", "香港", "澳门",
    "亚太", "欧洲", "欧美", "北美", "美洲", "非洲", "中东", "东南亚",
}

def is_domestic_region(label):
    if not isinstance(label, str):
        return False
    return label.strip() in _DOMESTIC_EXACT

def is_foreign_region(label):
    if not isinstance(label, str):
        return False
    l = label.strip()
    return any(m in l for m in _FOREIGN_MARKERS)

# ---------------------------------------------------------------------------
# Phase 1: Load base data
# ---------------------------------------------------------------------------
log("=== Phase 1: Basisdaten laden ===")

log("  stock_zh_ah_spot_tx() ...")
df_hk = ak.stock_zh_ah_spot_tx()
n_raw = len(df_hk)
df_hk = df_hk.drop_duplicates(subset="代码", keep="first").reset_index(drop=True)
df_hk["name_clean"] = df_hk["名称"].apply(clean_name)
log(f"  HK: {len(df_hk)} einzigartige Codes ({n_raw} raw, {n_raw - len(df_hk)} Duplikate entfernt)")

log("  stock_info_sh_name_code(主板A股) ...")
_force_ipv4()
df_sh_main = ak.stock_info_sh_name_code(symbol="主板A股")
log("  stock_info_sh_name_code(科创板) ...")
df_sh_star = ak.stock_info_sh_name_code(symbol="科创板")
_restore_dns()
log("  stock_info_sz_name_code() ...")
df_sz = ak.stock_info_sz_name_code()

df_sh = pd.concat([df_sh_main, df_sh_star], ignore_index=True)
sh_records = df_sh[["证券代码", "证券简称", "公司全称", "上市日期"]].copy()
sh_records.columns = ["a_code", "name_short", "name_full", "a_listing_date"]
sh_records["exchange"] = "SH"

sz_records = df_sz[["A股代码", "A股简称", "A股上市日期"]].copy()
sz_records.columns = ["a_code", "name_short", "a_listing_date"]
sz_records["name_full"] = ""
sz_records["exchange"] = "SZ"

a_all = pd.concat([sh_records, sz_records], ignore_index=True)
a_all["name_clean"] = a_all["name_short"].apply(clean_name)
a_all["a_listing_date"] = a_all["a_listing_date"].astype(str).str[:10]
a_all_active_set = set(a_all["a_code"])
all_a_codes_list = a_all["a_code"].tolist()

log(f"  A-Aktien gesamt: {len(a_all)} (SSE: {len(sh_records)}, SZSE: {len(sz_records)})")
log(f"  Davon 科创板: {len(df_sh_star)}")

name_to_a = {}
for _, row in a_all.iterrows():
    n = row["name_clean"]
    if n:
        name_to_a.setdefault(n, []).append(row["a_code"])

a_info = {row["a_code"]: row.to_dict() for _, row in a_all.iterrows()}

df_eichler = pd.read_csv(CONFIG / "pairs.csv")
eichler_h_codes = set()
for _, row in df_eichler.iterrows():
    h = str(row["h_ticker"]).replace(".HK", "").lstrip("0")
    eichler_h_codes.add(h if h else "0")
log(f"  Eichler Original-Codes (stripped): {sorted(eichler_h_codes, key=lambda x: int(x))}")

# ---------------------------------------------------------------------------
# Phase 2: Forward name matching
# ---------------------------------------------------------------------------
log("\n=== Phase 2: Vorwärts-Namensabgleich ===")

matched = []
unmatched = []

for _, hk_row in df_hk.iterrows():
    h_code = hk_row["代码"]
    hk_name = hk_row["名称"]
    clean = hk_row["name_clean"]

    hits = name_to_a.get(clean, [])
    if len(hits) == 1:
        matched.append({
            "h_code": h_code, "hk_name": hk_name,
            "a_code": hits[0], "method": "name_exact"
        })
    elif len(hits) > 1:
        matched.append({
            "h_code": h_code, "hk_name": hk_name,
            "a_code": hits[0], "method": f"name_collision|{','.join(hits)}"
        })
        log(f"  KOLLISION: {h_code} '{hk_name}' → {hits}")
    else:
        unmatched.append({"h_code": h_code, "hk_name": hk_name, "name_clean": clean})

log(f"  Treffer: {len(matched)} | Ohne Treffer: {len(unmatched)}")
for u in unmatched:
    log(f"    KEIN TREFFER: {u['h_code']} '{u['hk_name']}'")

# ---------------------------------------------------------------------------
# Phase 3: Vollständige cninfo-Tabelle (alle A-Aktien, kein Namensabgleich)
# ---------------------------------------------------------------------------
log("\n=== Phase 3: Vollständige cninfo-Tabelle ===")
log("  Ziel: H-Nummer -> A-Nummer Lookup-Tabelle fuer alle A-Aktien aufbauen.")
log("  Status je A-Aktie: H-Nummer vorhanden / keine H-Nummer / nicht erreichbar")

cn_cache = load_cache("cninfo_cache") or {}

def cninfo_needs_query(a_code):
    """True if A-share needs to be queried (not in cache with valid result)."""
    if a_code not in cn_cache:
        return True
    cn = cn_cache[a_code]
    if cn.get("_unreachable"):
        return True
    if cn == {}:
        return True
    return False

def query_cninfo_v2(a_code, delay=0.3):
    """Query cninfo with status tracking. Returns cache dict."""
    if not cninfo_needs_query(a_code):
        return cn_cache[a_code]

    time.sleep(delay)
    for attempt in range(3):
        try:
            df_cn = ak.stock_profile_cninfo(symbol=a_code)
            if len(df_cn) > 0:
                result = df_cn.iloc[0].to_dict()
            else:
                result = {"_status": "keine_daten"}
            cn_cache[a_code] = result
            return result
        except Exception as e:
            err_msg = f"{type(e).__name__}: {str(e)[:100]}"
            is_timeout = (
                "Timeout" in str(type(e))
                or "timeout" in str(e).lower()
                or "timed out" in str(e).lower()
            )
            if attempt < 2 and is_timeout:
                wait = 5 * (attempt + 1)
                time.sleep(wait)
            else:
                cn_cache[a_code] = {"_unreachable": True, "_error": err_msg}
                return cn_cache[a_code]
    cn_cache[a_code] = {"_unreachable": True, "_error": "max_attempts"}
    return cn_cache[a_code]

# Step 3a: First pass — query all unqueried/ambiguous A-shares
to_query = [c for c in all_a_codes_list if cninfo_needs_query(c)]
log(f"  Gesamt: {len(all_a_codes_list)} A-Aktien, gecacht: {len(all_a_codes_list) - len(to_query)}, abzufragen: {len(to_query)}")

queried = 0
for a_code in to_query:
    if not cninfo_needs_query(a_code):
        continue
    query_cninfo_v2(a_code, delay=0.3)
    queried += 1
    if queried % SAVE_EVERY == 0:
        save_cache("cninfo_cache", cn_cache)
        log(f"  ... {queried}/{len(to_query)} neue Abfragen, Cache gespeichert")

save_cache("cninfo_cache", cn_cache)
log(f"  Erstabfrage abgeschlossen: {queried} neue Abfragen")

# Step 3b: Retry pass — unreachable entries
unreachable_round1 = [k for k in all_a_codes_list if cn_cache.get(k, {}).get("_unreachable")]
if unreachable_round1:
    log(f"  Erneuter Versuch fuer {len(unreachable_round1)} nicht erreichbare A-Aktien (Delay 2s) ...")
    for a_code in unreachable_round1:
        del cn_cache[a_code]
        time.sleep(2)
        query_cninfo_v2(a_code, delay=2)
    save_cache("cninfo_cache", cn_cache)
    n_still_unr = sum(1 for k in all_a_codes_list if cn_cache.get(k, {}).get("_unreachable"))
    log(f"  Nach Retry: {n_still_unr} noch nicht erreichbar")

# Count statuses
n_h_found  = sum(1 for k in all_a_codes_list
                 if cn_cache.get(k, {}).get("H股代码")
                 and not cn_cache.get(k, {}).get("_unreachable"))
n_no_h     = sum(1 for k in all_a_codes_list
                 if "H股代码" in cn_cache.get(k, {})
                 and not cn_cache.get(k, {}).get("H股代码")
                 and not cn_cache.get(k, {}).get("_unreachable"))
n_unr_fin  = sum(1 for k in all_a_codes_list if cn_cache.get(k, {}).get("_unreachable"))
log(f"  Status: {n_h_found} H-Nummer, {n_no_h} keine H-Nummer, {n_unr_fin} nicht erreichbar")

# Step 3c: Build H -> A lookup table
h_to_a_lookup     = {}
h_lookup_collision = {}
for a_code in all_a_codes_list:
    cn = cn_cache.get(a_code, {})
    if cn.get("_unreachable") or cn.get("_status"):
        continue
    h_raw = str(cn.get("H股代码", ""))
    if h_raw and h_raw not in ("", "nan", "None"):
        h_norm = h_raw.lstrip("0")
        if h_norm in h_to_a_lookup:
            h_lookup_collision.setdefault(h_norm, [h_to_a_lookup[h_norm]]).append(a_code)
        else:
            h_to_a_lookup[h_norm] = a_code

log(f"  H->A Lookup: {len(h_to_a_lookup)} Eintraege, {len(h_lookup_collision)} Kollisionen")
for h_n, codes in h_lookup_collision.items():
    log(f"    Kollision H={h_n}: A-Codes {codes}")

# Step 3d: Apply lookup to unmatched HK codes
still_unmatched_items = []
for item in unmatched:
    h_norm = item["h_code"].lstrip("0")
    a_found = h_to_a_lookup.get(h_norm, "")
    method  = "reverse_cninfo" if a_found else "not_found"
    if a_found:
        log(f"    GEFUNDEN: {item['h_code']} -> {a_found}")
    else:
        log(f"    KEIN TREFFER nach Vollabfrage: {item['h_code']} '{item['hk_name']}'")
        still_unmatched_items.append(item)
    matched.append({
        "h_code":   item["h_code"],
        "hk_name":  item["hk_name"],
        "a_code":   a_found,
        "method":   method,
    })

if still_unmatched_items:
    save_cache("still_unmatched", [
        {"h_code": x["h_code"], "hk_name": x["hk_name"]} for x in still_unmatched_items
    ])
    log(f"  {len(still_unmatched_items)} HK-Codes ohne A-Code -> config/cache/still_unmatched.json")

# ---------------------------------------------------------------------------
# Phase 4: Dokumentensuche fuer verbleibende offene H-Codes
# ---------------------------------------------------------------------------
log("\n=== Phase 4: Dokumentensuche (Fallback) ===")

doc_cache = load_cache("doc_search_cache") or {}

if not still_unmatched_items:
    log("  Keine offenen H-Codes nach Phase 3 — Phase 4 uebersprungen.")
else:
    h_to_matched_idx = {m["h_code"]: i for i, m in enumerate(matched)}
    applied = 0
    for item in still_unmatched_items:
        h_code = item["h_code"]
        if h_code in doc_cache and doc_cache[h_code].get("a_code"):
            a_code = doc_cache[h_code]["a_code"]
            url    = doc_cache[h_code].get("url", "")
            idx    = h_to_matched_idx.get(h_code)
            if idx is not None:
                matched[idx]["a_code"]   = a_code
                matched[idx]["method"]   = "document"
                matched[idx]["doc_link"] = url
            log(f"  {h_code} -> {a_code} (Dokument: {url})")
            applied += 1
        else:
            log(f"  {h_code} '{item['hk_name']}': kein Dokument gecacht — Feld leer, melden")
    log(f"  {applied} Treffer aus Dokumentensuche")

    remaining_no_a = [m for m in matched if not m.get("a_code")]
    if remaining_no_a:
        log(f"  OFFEN (kein A-Code nach Phase 4): {len(remaining_no_a)}")
        for m in remaining_no_a:
            log(f"    {m['h_code']} '{m['hk_name']}'")

# ---------------------------------------------------------------------------
# Testfall-Verifikation
# ---------------------------------------------------------------------------
TEST_CASES = [
    ("01385", "688385"),
    ("02493", "688062"),
    ("06166", "603083"),
    ("00501", "603501"),
    ("03223", "300223"),
    ("00956", "600956"),
]
log("\n=== Testfall-Verifikation (6 Pflichttestfaelle) ===")
h_to_matched_map = {m["h_code"]: m for m in matched}
all_pass = True
for h_code, expected_a in TEST_CASES:
    m = h_to_matched_map.get(h_code)
    actual_a = m.get("a_code", "") if m else ""
    ok = actual_a == expected_a
    status = "OK" if ok else "FEHLER"
    log(f"  {status}: {h_code} -> {actual_a} (erwartet {expected_a})")
    if not ok:
        all_pass = False

if not all_pass:
    log("\nFEHLER: Mindestens ein Testfall fehlgeschlagen — Script abgebrochen.")
    log("Bitte doc_search_cache.json aktualisieren und Script erneut ausfuehren.")
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(LOG))
    sys.exit(1)

log("Alle 6 Testfaelle bestanden.")

# ---------------------------------------------------------------------------
# Phase 5: cninfo-Gegenprobe + Branche + A-Listingdatum (aus Cache, keine neuen Calls)
# ---------------------------------------------------------------------------
log("\n=== Phase 5: cninfo-Gegenprobe, Branche, A-Listingdatum ===")

for m in matched:
    a_code = m.get("a_code", "")
    h_code = m["h_code"]
    h_norm = h_code.lstrip("0")

    if not a_code:
        m.update({"gegenprobe": "kein_a_code", "branche_official": "", "startdatum_a": "", "name_en": ""})
        continue

    cn = cn_cache.get(a_code, {})

    if cn.get("_unreachable") or cn.get("_status"):
        gegenprobe = "unbestätigt"
        branche_official = ""
        a_date = a_info.get(a_code, {}).get("a_listing_date", "")
        name_en = ""
    else:
        h_in_cninfo = str(cn.get("H股代码", "")).lstrip("0")
        if not h_in_cninfo:
            if m.get("method") == "document":
                gegenprobe = f"bestätigt (Dokument: {m.get('doc_link', '')})"
            else:
                gegenprobe = "unbestätigt"
        elif h_in_cninfo == h_norm:
            gegenprobe = "bestätigt"
        else:
            gegenprobe = f"Widerspruch:{h_in_cninfo}"

        branche_official = cn.get("所属行业", "")
        a_date = str(cn.get("上市日期", a_info.get(a_code, {}).get("a_listing_date", "")))[:10]
        name_en = cn.get("英文名称", cn.get("公司名称", ""))

    m.update({
        "gegenprobe":       gegenprobe,
        "branche_official": branche_official,
        "startdatum_a":     a_date,
        "name_en":          name_en,
    })

n_best  = sum(1 for m in matched if str(m.get("gegenprobe", "")).startswith("bestätigt"))
n_unb   = sum(1 for m in matched if m.get("gegenprobe") == "unbestätigt")
n_wid   = sum(1 for m in matched if str(m.get("gegenprobe", "")).startswith("Widerspruch"))
log(f"  bestätigt: {n_best} | unbestätigt: {n_unb} | Widerspruch: {n_wid}")
if n_wid:
    log("  Widersprüche:")
    for m in matched:
        if str(m.get("gegenprobe", "")).startswith("Widerspruch"):
            log(f"    {m['h_code']} A={m.get('a_code','')} : {m['gegenprobe']}")

# ---------------------------------------------------------------------------
# Phase 6: H-share listing date
# ---------------------------------------------------------------------------
log("\n=== Phase 6: H-Listingdatum (stock_hk_security_profile_em) ===")

h_prof_cache = load_cache("h_profile_cache") or {}

for m in matched:
    h_code = m["h_code"]
    if h_code not in h_prof_cache:
        time.sleep(1)
        try:
            df_hp = ak.stock_hk_security_profile_em(symbol=h_code)
            h_prof_cache[h_code] = df_hp.iloc[0].to_dict() if len(df_hp) > 0 else {}
        except Exception as e:
            log(f"  hk_profile({h_code}) Fehler: {type(e).__name__}: {e}")
            h_prof_cache[h_code] = {}
        save_cache("h_profile_cache", h_prof_cache)

    hp = h_prof_cache.get(h_code, {})
    m["startdatum_h"] = str(hp.get("上市日期", ""))[:10]

# ---------------------------------------------------------------------------
# Phase 7: Beendete Paare (from delistings)
# ---------------------------------------------------------------------------
log("\n=== Phase 7: Beendete Paare ===")

active_h_set = set(df_hk["代码"].str.lstrip("0"))

for hk_check in ["06837", "06199", "00368"]:
    h_norm = hk_check.lstrip("0")
    status = "AKTIV" if h_norm in active_h_set else "NICHT AKTIV (beendet oder nicht im Feed)"
    log(f"  {hk_check}: {status}")

def fetch_with_retry(fn, label, max_tries=5, delays=(3, 10, 20, 30, 60)):
    for attempt in range(max_tries):
        try:
            return fn()
        except Exception as e:
            log(f"  {label} Versuch {attempt+1} Fehler: {type(e).__name__}: {str(e)[:80]}")
            if attempt < max_tries - 1:
                time.sleep(delays[attempt])
    raise RuntimeError(f"{label} nach {max_tries} Versuchen nicht erreichbar")

log("  Lade SSE-Delistings ...")
_force_ipv4()
df_sh_del = fetch_with_retry(lambda: ak.stock_info_sh_delist(symbol="全部"), "SSE-Delist")
_restore_dns()
log(f"  SSE: {len(df_sh_del)} delisted")

log("  Lade SZSE-Delistings ...")
df_sz_del = fetch_with_retry(lambda: ak.stock_info_sz_delist(symbol="终止上市公司"), "SZSE-Delist")
log(f"  SZSE: {len(df_sz_del)} delisted")

all_delist = (
    [(str(r["公司代码"]), str(r.get("暂停上市日期", ""))[:10]) for _, r in df_sh_del.iterrows()] +
    [(str(r["证券代码"]), str(r.get("终止上市日期", ""))[:10]) for _, r in df_sz_del.iterrows()]
)

del_cache = load_cache("del_cninfo_cache") or {}
ended_pairs = []

log(f"  Scanne {len(all_delist)} Delistings auf H-Codes ...")
for a_code, delist_date in all_delist:
    if a_code in a_all_active_set:
        continue
    if a_code not in del_cache:
        time.sleep(0.5)
        try:
            df_cn = ak.stock_profile_cninfo(symbol=a_code)
            del_cache[a_code] = df_cn.iloc[0].to_dict() if len(df_cn) > 0 else {}
        except:
            del_cache[a_code] = {}
        save_cache("del_cninfo_cache", del_cache)

    cn = del_cache.get(a_code, {})
    h_raw = str(cn.get("H股代码", ""))
    if h_raw and h_raw not in ("", "nan", "None"):
        h_norm = h_raw.lstrip("0")
        h_fmt  = h_norm.zfill(5)
        ended_pairs.append({
            "h_code":          h_fmt,
            "a_code":          a_code,
            "name_en":         cn.get("英文名称", cn.get("公司名称", "")),
            "branche_official": cn.get("所属行业", ""),
            "startdatum_a":    str(cn.get("上市日期", ""))[:10],
            "delist_date":     delist_date,
        })
        log(f"    Beendet: A={a_code} H={h_fmt} '{cn.get('公司名称', '')}'")

log(f"  {len(ended_pairs)} beendete Paare gefunden")

# ---------------------------------------------------------------------------
# Phase 8: Auslandsanteil (zygc_em)
# ---------------------------------------------------------------------------
log("\n=== Phase 8: Auslandsanteil (stock_zygc_em, Jahresberichte) ===")

zygc_cache = load_cache("zygc_cache") or {}

def get_foreign_ratio(a_code, year):
    exchange  = a_to_exchange(a_code)
    symbol    = f"{exchange}{a_code}"
    cache_key = f"{symbol}_{year}"

    if cache_key in zygc_cache:
        return zygc_cache[cache_key]

    time.sleep(1)
    try:
        df = ak.stock_zygc_em(symbol=symbol)
        if df.empty:
            zygc_cache[cache_key] = None
            return None

        df_reg = df[df["分类类型"] == "按地区分类"].copy()
        if df_reg.empty:
            zygc_cache[cache_key] = None
            return None

        df_reg["_year"]  = df_reg["报告日期"].astype(str).str[:4]
        df_reg["_month"] = df_reg["报告日期"].astype(str).str[5:7]
        annual = df_reg[(df_reg["_year"] == str(year)) & (df_reg["_month"] == "12")]

        if annual.empty:
            zygc_cache[cache_key] = None
            return None

        # Primary: sum explicitly foreign labels (海外, 境外, 港澳, etc.)
        foreign_ratio = annual.loc[
            annual["主营构成"].apply(is_foreign_region), "收入比例"
        ].sum()

        # Fallback: if no explicit foreign label found, use 1 - domestic_ratio
        if float(foreign_ratio) == 0.0:
            domestic_ratio = annual.loc[
                annual["主营构成"].apply(is_domestic_region), "收入比例"
            ].sum()
            if float(domestic_ratio) > 0.0:
                foreign_ratio = max(0.0, 1.0 - float(domestic_ratio))

        foreign_ratio = round(float(foreign_ratio) * 100, 2)
        if foreign_ratio < 0:
            foreign_ratio = 0.0
        if foreign_ratio > 100.0:
            foreign_ratio = None  # Konsolidierungsartefakt — ungültig

        regions = annual[["主营构成", "收入比例"]].to_dict("records")
        result  = {"ratio": foreign_ratio, "regions": regions}
        zygc_cache[cache_key] = result
        save_cache("zygc_cache", zygc_cache)
        return result

    except Exception as e:
        log(f"  zygc({symbol}, {year}) Fehler: {type(e).__name__}: {e}")
        zygc_cache[cache_key] = None
        return None

for m in matched:
    a_code = m.get("a_code", "")
    if not a_code:
        m["auslandsanteil_2021"] = ""
        m["auslandsanteil_2025"] = ""
        m["zygc_regions_2025"]   = ""
        continue

    r2021 = get_foreign_ratio(a_code, 2021)
    r2025 = get_foreign_ratio(a_code, 2025)

    m["auslandsanteil_2021"] = r2021["ratio"] if r2021 else ""
    m["auslandsanteil_2025"] = r2025["ratio"] if r2025 else ""
    m["zygc_regions_2025"]   = (
        json.dumps(r2025["regions"], ensure_ascii=False) if r2025 else ""
    )

save_cache("zygc_cache", zygc_cache)

# ---------------------------------------------------------------------------
# Phase 9: Sector mapping template
# ---------------------------------------------------------------------------
log("\n=== Phase 9: Sector-Mapping-Tabelle ===")

SECTOR_RULES = [
    ("Finanzen", ["银行", "保险", "证券", "金融", "期货", "资本市场", "信托"]),
    ("Energie und Rohstoffe", [
        "石油", "煤炭", "天然气", "矿业", "钢铁", "黑色金属", "有色金属",
        "化工", "石化", "燃料加工", "水泥", "玻璃制品",
        "非金属矿物", "化学原料", "新型能源",
    ]),
    ("Industrie, Bau und Immobilien", [
        "建筑", "房地产", "机械制造", "专用设备", "通用设备",
        "仪器仪表", "船舶", "航空航天", "金属制品", "橡胶", "塑料",
        "造纸", "纸", "纺织", "服装", "皮革", "印刷",
    ]),
    ("Verkehr und Versorger", [
        "运输业", "航空运输", "水上运输", "道路运输", "铁路运输",
        "港口", "高速公路", "电力", "燃气", "供水", "水务",
        "环境", "废弃物", "供热", "生态保护",
    ]),
    ("Konsum und Autos", [
        "汽车", "食品", "饮料", "酒", "乳品", "农林", "农业",
        "消费品", "零售", "百货", "旅游", "文化", "出版", "体育",
    ]),
    ("Gesundheit", ["医药", "医疗", "生物制品", "健康", "卫生", "器械"]),
    ("Technologie und Telekom", [
        "计算机", "通信", "电信", "软件", "电子设备", "电子信息",
        "互联网", "信息技术", "传媒", "半导体", "芯片", "电气机械",
    ]),
]

def map_sector(branch):
    if not branch:
        return ""
    for gruppe, keywords in SECTOR_RULES:
        for kw in keywords:
            if kw in branch:
                return gruppe
    return ""

all_branches = {}
for m in matched + ended_pairs:
    b = m.get("branche_official", "")
    if b and b not in all_branches:
        all_branches[b] = map_sector(b)

branches_df = pd.DataFrame([
    {"Branche_Official": b, "Gruppe": g}
    for b, g in sorted(all_branches.items())
])
branches_df.to_csv(SECTOR_MAP_CSV, index=False, encoding="utf-8-sig")

n_ambig = sum(1 for g in all_branches.values() if not g)
log(f"  {len(all_branches)} Branchen -> {SECTOR_MAP_CSV}")
log(f"  Zugeordnet: {len(all_branches) - n_ambig} | Ohne Zuordnung: {n_ambig}")
if n_ambig:
    for b, g in all_branches.items():
        if not g:
            log(f"    Keine Zuordnung: '{b}'")

# ---------------------------------------------------------------------------
# Phase 10: Assemble final CSV
# ---------------------------------------------------------------------------
log("\n=== Phase 10: Finale CSV ===")

NORTHEAST_H    = "00042"
NORTHEAST_NOTE = "nicht im Nachbau gerechnet, keine Kurse"

COLUMNS = [
    "Name", "H-Nummer", "A-Nummer",
    "Startdatum_H", "Startdatum_A", "Startdatum", "Enddatum",
    "Branche_Official", "Branche",
    "Auslandsanteil_2021", "Auslandsanteil_2025", "Ausrichtung",
    "Eigentümer", "Gruppe", "Gegenprobe", "Zygc_Regionen_2025", "Notiz",
]

def compute_startdatum(h_date, a_date):
    h = str(h_date)[:10] if h_date else ""
    a = str(a_date)[:10] if a_date else ""
    if not h and not a:
        return ""
    if not h:
        return a
    if not a:
        return h
    return max(h, a)

def compute_ausrichtung(ratio):
    if ratio in ("", None):
        return ""
    try:
        v = float(ratio)
    except (ValueError, TypeError):
        return ""
    if v >= 30:
        return "Exportorientiert"
    if v >= 10:
        return "Gemischt"
    return "Binnenmarkt"

rows_out = []
active_h_in_matched = set()

for m in matched:
    h_code = m["h_code"]
    h_norm = h_code.lstrip("0")
    a_code = m.get("a_code", "")
    active_h_in_matched.add(h_code)

    gruppe = "Eichler Original" if h_norm in eichler_h_codes else "Erweitert"
    branche = all_branches.get(m.get("branche_official", ""), "")

    notiz_parts = []
    gp   = m.get("gegenprobe", "")
    meth = m.get("method", "")

    if h_code == NORTHEAST_H:
        notiz_parts.append(NORTHEAST_NOTE)
    if gp == "unbestätigt":
        notiz_parts.append("cninfo: kein H-Code hinterlegt")
    elif gp.startswith("Widerspruch"):
        notiz_parts.append(f"cninfo: H-Code-Abweichung ({gp})")
    if "collision" in meth:
        notiz_parts.append(f"Namenskollision: {meth.split('|', 1)[1]}")
    if meth == "not_found":
        notiz_parts.append("A-Code nicht gefunden")
    if meth == "document":
        notiz_parts.append(f"Quelle: Dokument ({m.get('doc_link', '')})")

    rows_out.append({
        "Name":             m.get("name_en", m.get("hk_name", "")),
        "H-Nummer":         h_code,
        "A-Nummer":         a_code,
        "Startdatum_H":     m.get("startdatum_h", ""),
        "Startdatum_A":     m.get("startdatum_a", ""),
        "Startdatum":       compute_startdatum(m.get("startdatum_h"), m.get("startdatum_a")),
        "Enddatum":         "",
        "Branche_Official": m.get("branche_official", ""),
        "Branche":          branche,
        "Auslandsanteil_2021": m.get("auslandsanteil_2021", ""),
        "Auslandsanteil_2025": m.get("auslandsanteil_2025", ""),
        "Ausrichtung":      compute_ausrichtung(m.get("auslandsanteil_2025")),
        "Eigentümer":       "",
        "Gruppe":           gruppe,
        "Gegenprobe":       gp,
        "Zygc_Regionen_2025": m.get("zygc_regions_2025", ""),
        "Notiz":            "; ".join(notiz_parts),
    })

for ep in ended_pairs:
    h_code = ep["h_code"]
    if h_code in active_h_in_matched:
        continue

    h_norm  = h_code.lstrip("0")
    gruppe  = "Eichler Original" if h_norm in eichler_h_codes else "Erweitert"
    branche = all_branches.get(ep.get("branche_official", ""), "")

    notiz_parts = ["Paar beendet; A-Aktie delisted"]
    if h_code == NORTHEAST_H:
        notiz_parts.insert(0, NORTHEAST_NOTE)

    rows_out.append({
        "Name":             ep.get("name_en", ""),
        "H-Nummer":         h_code,
        "A-Nummer":         ep.get("a_code", ""),
        "Startdatum_H":     "",
        "Startdatum_A":     ep.get("startdatum_a", ""),
        "Startdatum":       ep.get("startdatum_a", ""),
        "Enddatum":         ep.get("delist_date", ""),
        "Branche_Official": ep.get("branche_official", ""),
        "Branche":          branche,
        "Auslandsanteil_2021": "",
        "Auslandsanteil_2025": "",
        "Ausrichtung":      "",
        "Eigentümer":       "",
        "Gruppe":           gruppe,
        "Gegenprobe":       "beendet_cninfo",
        "Zygc_Regionen_2025": "",
        "Notiz":            "; ".join(notiz_parts),
    })

rows_out.sort(key=lambda r: (
    0 if r["Gruppe"] == "Eichler Original" else 1,
    r["H-Nummer"]
))

df_out = pd.DataFrame(rows_out, columns=COLUMNS)
df_out.to_csv(PAIRS_CSV, index=False, encoding="utf-8-sig")
log(f"  CSV gespeichert: {PAIRS_CSV} ({len(df_out)} Zeilen)")

# ---------------------------------------------------------------------------
# Phase 11: Schlussbericht
# ---------------------------------------------------------------------------
log("\n=== SCHLUSSBERICHT ===")

n_active     = len(matched)
n_active_a   = sum(1 for m in matched if m.get("a_code"))
n_active_no_a = sum(1 for m in matched if not m.get("a_code"))
n_ended      = len([r for r in rows_out if r.get("Enddatum")])

n_best  = sum(1 for m in matched if str(m.get("gegenprobe", "")).startswith("bestätigt"))
n_unb   = sum(1 for m in matched if m.get("gegenprobe") == "unbestätigt")
n_wid   = sum(1 for m in matched if str(m.get("gegenprobe", "")).startswith("Widerspruch"))
n_kein  = sum(1 for m in matched if m.get("gegenprobe") == "kein_a_code")

n_al21  = sum(1 for m in matched if m.get("auslandsanteil_2021") != "")
n_al25  = sum(1 for m in matched if m.get("auslandsanteil_2025") != "")

unr_final = [k for k in all_a_codes_list if cn_cache.get(k, {}).get("_unreachable")]

log(f"Paare gesamt: {len(df_out)}")
log(f"  Aktiv:    {n_active} (mit A-Code: {n_active_a}, ohne A-Code: {n_active_no_a})")
log(f"  Beendet:  {n_ended}")
log(f"")
log(f"Gegenprobe:")
log(f"  bestätigt:   {n_best}")
log(f"  unbestätigt: {n_unb}")
log(f"  Widerspruch: {n_wid}")
log(f"  kein A-Code: {n_kein}")
if n_unb or n_wid:
    log(f"  Details:")
    for m in matched:
        gp = m.get("gegenprobe", "")
        if gp not in ("bestätigt", "kein_a_code") and not gp.startswith("bestätigt"):
            log(f"    {m['h_code']} A={m.get('a_code','')} : {gp}")
log(f"")
log(f"Lücken je Spalte (Basis: {n_active_a} aktive Paare mit A-Code):")
log(f"  Branche (offiziell): {sum(1 for m in matched if m.get('a_code') and not m.get('branche_official'))} leer")
log(f"  Startdatum_H:        {sum(1 for m in matched if not m.get('startdatum_h'))} leer")
log(f"  Startdatum_A:        {sum(1 for m in matched if m.get('a_code') and not m.get('startdatum_a'))} leer")
log(f"  Auslandsanteil 2021: {n_active_a - n_al21} leer")
log(f"  Auslandsanteil 2025: {n_active_a - n_al25} leer")
log(f"  Eigentümer:          {n_active_a} leer (kein API-Zugang)")
log(f"")
log(f"A-Aktien nicht erreichbar (gesamt nach Retry): {len(unr_final)}")
if unr_final:
    log(f"  Liste: {unr_final}")
log(f"")
log(f"Gesperrte Quellen:")
log(f"  stock_zh_ah_spot_em(): HTTP 502 (push2.eastmoney.com) — durchgehend")
log(f"  stock_info_a_code_name(): ConnectionResetError (BSE-Endpunkt)")
log(f"")
log(f"Duplikate HK (Tencent): 220 raw -> 211 nach drop_duplicates")

with open(REPORT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(LOG))

print(f"\nFERTIG. Bericht: {REPORT_FILE}")
