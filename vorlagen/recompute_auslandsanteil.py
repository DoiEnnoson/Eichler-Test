"""
Neuberechnung Auslandsanteil + HKMT-Anteil aus zygc_cache.json.
Kein neuer API-Abruf. Liest region_mapping.csv (wird hier generiert),
wendet kontextbasierte Logik an, prüft Testwerte, aktualisiert pairs_all.csv.
"""
import json, csv, sys, os, pandas as pd, re
from pathlib import Path

BASE   = Path(__file__).parent.parent
CACHE  = BASE / "config" / "cache" / "zygc_cache.json"
CSV_IN = BASE / "config" / "pairs_all.csv"
RMAP   = BASE / "config" / "region_mapping.csv"

# ---------------------------------------------------------------------------
# 1. Regionklassifikation
# ---------------------------------------------------------------------------

INLAND_LABELS = {
    # Generische Inland-Labels
    "境内", "境内地区", "境内收入", "境内销售", "境内业务", "境内其他", "境内其他地区",
    "境内(中国大陆地区)", "境内子公司", "境内收入",
    "国内", "国内地区", "国内市场", "国内业务", "国内其他地区", "国内销售",
    "中国", "中国地区", "中国境内", "中国大陆", "大陆", "大陆地区", "中国大陆地区",
    "中国大陆以内", "中国内地", "内销", "来源于本国", "全国范围", "全国范围内",
    # Speziell: Mainland + HK/Mac/TW in einem Label (User-Direktive: = Inland)
    "中国(除港澳台地区)", "中国(包括港澳台地区)", "中国(含港澳台)", "中国(除港澳地区)",
    "中国大陆及香港", "中国内地及中国香港",
    # Regionen / Makroregionen
    "东北地区", "东北区域", "东北", "西部地区", "西部区域", "西部",
    "西北地区", "西北区域", "西北", "西南地区", "西南区域", "西南",
    "中部地区", "中部区域", "华东地区", "华东区域", "华东片区", "华东",
    "华南地区", "华南区域", "华南片区", "华南", "华北地区", "华北区域", "华北片区", "华北",
    "华中地区", "华中区域", "华中战区", "华中", "东南地区", "东部区域",
    "南部区域", "北部区域", "中南地区", "南方区域",
    "华南战区", "华中战区", "华东战区", "华西战区", "华北战区",
    "长江三角洲", "长江三角洲地区", "长三角地区",
    "珠江三角洲", "珠江三角洲地区", "珠江三角洲及海西地区",
    "珠三角及海西地区", "珠三角", "珠江三角洲及海峡西岸",
    "环渤海地区", "京津冀地区", "津京冀地区", "中西部地区",
    # Provinzen / Städte
    "上海", "上海地区", "上海区域", "上海市",
    "北京", "北京地区", "北京区域", "北京市",
    "广东", "广东省", "广东地区", "广东区域", "广东省内其它地区", "广东省外地区",
    "江苏", "江苏省", "江苏地区",
    "山东", "山东省", "山东地区",
    "重庆", "重庆市", "重庆地区",
    "四川", "四川省", "四川地区", "四川区域", "四川省内", "四川省外",
    "浙江", "浙江省", "浙江地区",
    "河南", "河南省", "河南地区",
    "湖北", "湖北省", "湖北地区",
    "湖南", "湖南省",
    "辽宁", "辽宁省",
    "河北", "河北省",
    "安徽", "安徽省",
    "福建", "福建省",
    "江西", "江西省",
    "贵州", "贵州省",
    "甘肃", "甘肃省",
    "云南", "云南省",
    "陕西", "陕西省",
    "新疆", "新疆维吾尔自治区",
    "广西", "广西壮族自治区", "广西省",
    "内蒙古", "内蒙古自治区", "内蒙古地区",
    "西藏", "西藏自治区",
    "海南", "海南省", "海南地区",
    "吉林", "吉林省",
    "黑龙江", "黑龙江省",
    "青海", "青海省",
    "宁夏", "宁夏回族自治区",
    "天津", "天津市",
    "大连", "营口", "深圳", "南京地区", "深圳地区", "成都地区", "秦皇岛",
    "长沙地区", "川渝地区", "南通地区", "徐州地区", "浙江地区", "四川地区",
    # Haupt-Sitz / Inland-Subsidiaries
    "总行", "总部", "总部业务", "本部", "公司本部",
    "公司本部及境内子公司", "公司总部及境内子公司", "公司本部及子公司",
    "境内子公司", "境内子公司小计", "其他境内子公司", "境内收入", "国内业务",
    "来源于境内市场的对外交易收入",
    "国内运输",
    # Segment-Labels mit explizitem Inland-Bezug
    "物流及货运代理-中国大陆",
    "矿产贸易-中国", "矿山采掘及加工-中国", "其他-中国",
    "建材行业(自产品销售)-东部区域", "建材行业(自产品销售)-南部区域",
    "建材行业(自产品销售)-中部区域", "建材行业(自产品销售)-西部区域",
    "中国区",
    # Weitere
    "省内分支机构", "省外分支机构", "中国大陆以内",
    "来源于本国", "国内市场",
    # Regionale Schreibweisen
    "华东(不含上海)", "西部(不含重庆)", "华北(不含北京、天津)",
    "上海区域", "北京区域", "四川区域", "广东区域", "南京地区",
    "华南片区", "华东片区", "西南片区", "北方片区",
    "北部区域", "中部区域", "东部区域", "南部区域",
    "海外片区",  # explizit overseas, aber hier ist "海外片区" = Ausland → remove from INLAND!
    # Weitere bisher unklar eingestufte
    "中国其他地区", "华北区域(含北方大区)", "山西", "山西省", "广西区域",
}
# "海外片区" gehört zu AUSLAND, versehentlich oben → wird im AUSLAND-Set gesetzt
INLAND_LABELS.discard("海外片区")

AUSLAND_LABELS = {
    "境外", "境外地区", "境外收入", "境外销售", "境外业务", "境外及其他",
    "境外及附属机构", "境外(包括北美、欧洲、除中国大陆地区以外的亚洲地区)",
    "境外子公司及分支机构", "境外业务",
    "国外", "国外地区", "国外销售", "国外业务",
    "海外", "海外地区", "海外片区",
    "国际", "国际销售", "国际市场", "国际运输",
    "出口", "外销", "直接出口",
    "中国大陆以外", "中国大陆以外地区", "中国大陆以外地区和其他国家", "中国境外",
    "欧洲", "欧洲地区", "欧洲区", "欧美及大洋洲",
    "北美洲", "北美区", "美洲", "美洲地区", "美国", "美国区",
    "非洲",
    "大洋洲", "澳洲",
    "亚洲其他区域", "亚洲其他国家及地区(不包括中国)", "亚洲其他地区",
    "亚洲(不含中国)", "亚洲(不包括中国)", "亚洲(中国以外地区)", "亚洲等其他地区",
    "亚太地区",
    "亚洲",  # User-Direktive: "亚洲" als Ausland
    "其他国家和地区", "其他国家与地区", "其他国家/地区", "其他国家及地区", "其他国家",
    "其他国际地区",
    "来源于其他国家", "来源于境外市场的对外交易收入",
    "建材行业(自产品销售)-海外", "建材行业(自产品销售)-出口",
    "物流及货运代理-海外",
    "矿产贸易-中国境外", "矿山采掘及加工-刚果(金)", "矿山采掘及加工-巴西",
    "韩国", "日本区", "欧亚区",
    "国际销售", "国外销售", "国际业务",
    # 子公司-Subtotals (小计 = Summenzeile der Detail-Zeilen darunter)
    "境外子公司小计",
    # Compound AUSLAND+HKMT: gehen in Ausland-Bucket (kann nicht aufgespaltet werden)
    "香港及海外", "海外及香港地区", "港澳台及海外", "港澳及其他海外地区",
    "中国香港、中国澳门及海外", "外销(含港澳台地区)", "境外(海外、港澳台)",
    "境外子公司(含港澳)", "其他国家和中国香港、澳门及台湾",
    "中国大陆以外地区和其他国家",
    "亚洲其他国家及地区(不包括中国)",
    "欧洲及亚洲",  # Compound, aber primär international
    "其他国家或地区", "境外子公司",
    "亚洲其他区域",
    # weitere Varianten
    "国外地区", "境外地区", "境外收入",
    # Shipping / COSCO
    "亚太地区", "美洲地区", "欧洲地区", "其他国际地区",
}

HKMT_LABELS = {
    "港澳台地区", "中国香港澳门台湾", "中国港澳台",
    "香港", "中国香港", "香港地区",
    "台湾",
    "物流及货运代理-中国港澳台",
    "中国港澳台",
    "香港及海外",  # → eigentlich compound, aber ich lasse es hier raus (schon in AUSLAND)
}
# "香港及海外" ist compound → gehört zu AUSLAND, nicht HKMT
HKMT_LABELS.discard("香港及海外")

IGNORIEREN_LABELS = {
    "其他(补充)", "其它", "其他",
    "抵销", "抵消", "内部抵销数", "内部交易抵销", "分部间抵销", "分部间抵消",
    "终止经营业务",
    "建材行业(贸易业务)",
    "直营", "线上",
    "物业管理公司",
    "其他地区分支机构",
    "未分配项目",
    "其他非物流业务",
    "地区",
    "其他主营业务",
    "附属机构",
    "其它地区",
    # Org-Labels ohne klaren Geo-Bezug
    "总部业务",
}

# DERIVED: "其他", "其他地区", "其他区域" etc. → Ausland wenn whole-China-Zeile vorhanden
DERIVED_LABELS = {
    "其他地区", "其他区域", "其它地区",
}
# Note: "其他" (plain) liegt bereits in IGNORIEREN; wir verschieben es zu DERIVED
IGNORIEREN_LABELS.discard("其他")
DERIVED_LABELS.add("其他")

# Whole-China-Labels für DERIVED-Prüfung
WHOLE_CHINA_LABELS = {
    "中国", "中国地区", "中国境内", "中国大陆", "大陆", "大陆地区", "中国大陆地区",
    "境内", "国内", "中国内地", "来源于本国", "全国范围", "全国范围内",
    "中国(除港澳台地区)", "中国(包括港澳台地区)", "中国(含港澳台)", "中国(除港澳地区)",
    "中国大陆及香港", "中国内地及中国香港", "中国区", "中国大陆以内",
    "国内市场", "国内业务",
}

def classify_label(label, all_labels_in_entry=None):
    """Gibt 'Inland', 'Ausland', 'HK-Macau-Taiwan', 'ignorieren', 'unklar' zurück."""
    if not isinstance(label, str):
        return "ignorieren"
    l = label.strip()

    # 其中:* = ignorieren
    if l.startswith("其中:") or l.startswith("其中："):
        return "ignorieren"

    if l in INLAND_LABELS:
        return "Inland"
    if l in AUSLAND_LABELS:
        return "Ausland"
    if l in HKMT_LABELS:
        return "HK-Macau-Taiwan"
    if l in IGNORIEREN_LABELS:
        return "ignorieren"

    # DERIVED: Ausland nur wenn whole-China-Zeile vorhanden
    if l in DERIVED_LABELS:
        if all_labels_in_entry and any(x.strip() in WHOLE_CHINA_LABELS for x in all_labels_in_entry):
            return "Ausland"
        else:
            return "Inland"  # default bei rein provinzieller Aufgliederung

    return "unklar"


# ---------------------------------------------------------------------------
# 2. region_mapping.csv schreiben
# ---------------------------------------------------------------------------

def build_region_mapping(zygc_cache):
    """Erstellt region_mapping.csv mit Klassifikation aller vorkommenden Labels."""
    from collections import Counter
    all_labels = Counter()
    for entry in zygc_cache.values():
        if not entry or not isinstance(entry, dict):
            continue
        for row in entry.get("regions", []):
            lbl = row.get("主营构成", "")
            if lbl:
                all_labels[lbl.strip()] += 1

    rows = []
    for lbl, cnt in sorted(all_labels.items()):
        klasse = classify_label(lbl, all_labels_in_entry=None)
        notiz = ""
        if lbl in DERIVED_LABELS:
            klasse = "abgeleitet"
            notiz = "Ausland wenn ganz-China-Zeile vorhanden, sonst Inland"
        rows.append({"label": lbl, "klasse": klasse, "haeufigkeit": cnt, "notiz": notiz})

    df = pd.DataFrame(rows, columns=["label", "klasse", "haeufigkeit", "notiz"])
    df.to_csv(RMAP, index=False, encoding="utf-8-sig")
    print(f"region_mapping.csv: {len(df)} Labels -> {RMAP}")
    # Summary
    for k in ["Inland", "Ausland", "HK-Macau-Taiwan", "ignorieren", "unklar", "abgeleitet"]:
        n = len(df[df["klasse"] == k])
        print(f"  {k:<20} {n:3d}")
    unklar = df[df["klasse"] == "unklar"]["label"].tolist()
    if unklar:
        print(f"  UNKLAR Labels: {unklar}")


# ---------------------------------------------------------------------------
# 3. Auslandsanteil neu berechnen
# ---------------------------------------------------------------------------

def compute_ratios(a_code, year, zygc_cache):
    """
    Gibt dict zurück: {
        'ausland': float|None,  # % pure foreign (gerundet 2 Dezimalen)
        'hkmt':    float|None,  # % HK/Mac/TW
        'status':  str          # 'ok', 'kein Ausland ausgewiesen', 'keine Daten'
    }
    """
    # Cache-Key ermitteln
    if a_code.startswith("6") or a_code.startswith("688") or a_code.startswith("9"):
        prefix = "SH"
    elif a_code.startswith("0") or a_code.startswith("3"):
        prefix = "SZ"
    else:
        prefix = "SH"

    # SZSE 003xxx, 002xxx etc. → SZ
    if a_code[:1] in ("0", "3"):
        prefix = "SZ"
    elif a_code[:1] in ("6",):
        prefix = "SH"
    elif a_code.startswith("688") or a_code.startswith("9"):
        prefix = "SH"

    cache_key = f"{prefix}{a_code}_{year}"
    entry = zygc_cache.get(cache_key)

    if not entry or not isinstance(entry, dict):
        return {"ausland": None, "hkmt": None, "status": "keine Daten"}

    regions = entry.get("regions", [])
    if not regions:
        return {"ausland": None, "hkmt": None, "status": "keine Daten"}

    all_labels = [r.get("主营构成", "") for r in regions]

    # Erste Klassifizierungs-Runde: alle Zeilen bewerten
    classified_rows = []
    for row in regions:
        lbl = row.get("主营构成", "").strip()
        ratio = row.get("收入比例", 0.0)
        if ratio is None:
            ratio = 0.0
        try:
            ratio = float(ratio)
        except (TypeError, ValueError):
            ratio = 0.0
        klasse = classify_label(lbl, all_labels_in_entry=all_labels)
        classified_rows.append((lbl, ratio, klasse))

    # Doppelzählungsschutz: 境内/境外子公司小计 sind Summenzeilen; wenn sie vorhanden sind
    # und total > 1.05, zählen die Provinz-Detailzeilen darunter doppelt → überspringen.
    total_cl = sum(r for _, r, k in classified_rows if k in ("Inland", "Ausland", "HK-Macau-Taiwan"))
    has_inland_subtotal  = any(lbl == "境内子公司小计" and k == "Inland"  for lbl, _, k in classified_rows)
    has_ausland_subtotal = any(lbl == "境外子公司小计" and k == "Ausland" for lbl, _, k in classified_rows)

    inland_sum  = 0.0
    ausland_sum = 0.0
    hkmt_sum    = 0.0
    any_classified = False

    for lbl, ratio, klasse in classified_rows:
        # Detailzeilen unter 小计 bei Doppelzählung überspringen
        if total_cl > 1.05:
            if has_inland_subtotal and klasse == "Inland" and lbl != "境内子公司小计":
                continue
            if has_ausland_subtotal and klasse == "Ausland" and lbl != "境外子公司小计":
                continue

        if klasse == "Inland":
            inland_sum += ratio
            any_classified = True
        elif klasse == "Ausland":
            ausland_sum += ratio
            any_classified = True
        elif klasse == "HK-Macau-Taiwan":
            hkmt_sum += ratio
            any_classified = True
        # ignorieren / unklar: überspringen

    if not any_classified:
        return {"ausland": None, "hkmt": None, "status": "keine Daten"}

    if ausland_sum == 0.0 and hkmt_sum == 0.0 and inland_sum > 0.0:
        return {"ausland": "kein Ausland ausgewiesen", "hkmt": None, "status": "kein Ausland ausgewiesen"}

    # Normalisierung: nur wenn Inland-Zeilen vorhanden (Divisor = alle klassifizierten Zeilen)
    # Ohne Inland-Zeilen (rein exportorientierte Firmen): Rohwert verwenden
    total_classified = inland_sum + ausland_sum + hkmt_sum
    if inland_sum > 0.0 and total_classified > 0.0:
        ausland_pct = round((ausland_sum / total_classified) * 100, 2)
        hkmt_pct    = round((hkmt_sum    / total_classified) * 100, 2)
    else:
        ausland_pct = round(ausland_sum * 100, 2)
        hkmt_pct    = round(hkmt_sum    * 100, 2)

    # Clamp
    ausland_pct = max(0.0, min(100.0, ausland_pct))
    hkmt_pct    = max(0.0, min(100.0, hkmt_pct))

    return {
        "ausland": ausland_pct,
        "hkmt":    hkmt_pct if hkmt_pct > 0.0 else None,
        "status":  "ok",
    }


# ---------------------------------------------------------------------------
# 4. Ausrichtung (kombiniert Ausland + HKMT)
# ---------------------------------------------------------------------------

def compute_ausrichtung(ausland_val, hkmt_val):
    def to_f(v):
        if v is None or v == "" or not isinstance(v, (int, float, str)):
            return None
        if isinstance(v, str) and v == "kein Ausland ausgewiesen":
            return 0.0
        try:
            return float(v)
        except (ValueError, TypeError):
            return None

    a = to_f(ausland_val)
    h = to_f(hkmt_val)
    if a is None and h is None:
        return ""
    total = (a or 0.0) + (h or 0.0)
    if total >= 30:
        return "Exportorientiert"
    if total >= 10:
        return "Gemischt"
    return "Binnenmarkt"


# ---------------------------------------------------------------------------
# 5. Testwerte
# ---------------------------------------------------------------------------

TEST_CASES = [
    # (H-Code, year, expected_ausland_rounded, expected_hkmt_rounded_or_None)
    ("01211", 2025, 39,  None),
    ("01108", 2025,  0,  None),
    ("01800", 2025, 22,  None),
    ("01347", 2025, 18,  None),
    ("00981", 2025, 14,  None),
    ("00763", 2025, 33,  None),
    ("02068", 2025, 25,  None),
    ("06865", 2025, 32,  None),
    ("00317", 2025, 43,  None),
    ("02636", 2025, 98,  None),
    ("03988", 2025,  5,  19),
    ("01211", 2021, 30,  None),
    ("01800", 2021, 14,  None),
    # Nanhua Futures: 境外/境内子公司小计 als Subtotals, Provinzzeilen ignorieren
    ("02691", 2025, 55,  None),
]


# ---------------------------------------------------------------------------
# 6. Hauptprogramm
# ---------------------------------------------------------------------------

def main():
    # Cache laden
    with open(CACHE) as f:
        zygc = json.load(f)
    print(f"zygc_cache: {len(zygc)} Einträge")

    # region_mapping.csv schreiben
    build_region_mapping(zygc)

    # pairs_all.csv laden
    df = pd.read_csv(CSV_IN, dtype=str)
    print(f"\npairs_all.csv: {len(df)} Zeilen")

    # H-Nummer → A-Nummer mapping
    h_to_a = dict(zip(df["H-Nummer"].str.strip(), df["A-Nummer"].str.strip()))

    # Testwerte verifizieren
    print("\n=== Testfall-Verifikation ===")
    all_pass = True
    for (h, year, exp_a, exp_h) in TEST_CASES:
        a_code = h_to_a.get(h, "")
        if not a_code:
            print(f"  FEHLER: H={h} nicht in CSV")
            all_pass = False
            continue
        res = compute_ratios(a_code, year, zygc)
        actual_a = res["ausland"]
        actual_h = res["hkmt"]

        # Runden für Vergleich
        def rounded(v):
            if v is None or v == "kein Ausland ausgewiesen":
                return 0
            return round(float(v))

        ok_a = (rounded(actual_a) == exp_a)
        ok_h = (exp_h is None) or (rounded(actual_h) == exp_h)
        ok   = ok_a and ok_h

        mark = "OK" if ok else "FEHLER"
        h_part = f", HKMT={rounded(actual_h)} (erw. {exp_h})" if exp_h is not None else ""
        print(f"  {mark}: H={h} {year} Ausland={rounded(actual_a)}% (erw. {exp_a}%){h_part}  [{res['status']}]")

        if not ok:
            all_pass = False

    if not all_pass:
        print("\nMindestens ein Testfall fehlgeschlagen — anhalten.")
        sys.exit(1)
    print("Alle Testfälle bestanden.\n")

    # Alle Paare neu berechnen
    ausland_2021 = []
    ausland_2025 = []
    hkmt_2021    = []
    hkmt_2025    = []
    ausrichtung  = []

    for _, row in df.iterrows():
        a_code = str(row.get("A-Nummer", "")).strip()
        h_code = str(row.get("H-Nummer", "")).strip()

        if not a_code or a_code == "nan":
            ausland_2021.append("")
            ausland_2025.append("")
            hkmt_2021.append("")
            hkmt_2025.append("")
            ausrichtung.append("")
            continue

        r21 = compute_ratios(a_code, 2021, zygc)
        r25 = compute_ratios(a_code, 2025, zygc)

        def fmt(v):
            if v is None:
                return ""
            if v == "kein Ausland ausgewiesen":
                return "kein Ausland ausgewiesen"
            return str(round(float(v), 2))

        a21_v = r21["ausland"]
        a25_v = r25["ausland"]
        h21_v = r21["hkmt"]
        h25_v = r25["hkmt"]

        ausland_2021.append(fmt(a21_v))
        ausland_2025.append(fmt(a25_v))
        hkmt_2021.append(fmt(h21_v))
        hkmt_2025.append(fmt(h25_v))
        ausrichtung.append(compute_ausrichtung(a25_v, h25_v))

    df["Auslandsanteil_2021"] = ausland_2021
    df["Auslandsanteil_2025"] = ausland_2025
    df["HKMT_2021"]           = hkmt_2021
    df["HKMT_2025"]           = hkmt_2025
    df["Ausrichtung"]         = ausrichtung

    # Zygc_Regionen_2025 aktualisieren (zeigt jetzt Klasse + Ratio)
    zygc_regions = []
    for _, row in df.iterrows():
        a_code = str(row.get("A-Nummer", "")).strip()
        if not a_code or a_code == "nan":
            zygc_regions.append("")
            continue
        prefix = "SZ" if a_code[:1] in ("0","3") else "SH"
        key = f"{prefix}{a_code}_2025"
        entry = zygc.get(key)
        if not entry or not isinstance(entry, dict):
            zygc_regions.append("")
            continue
        all_labels = [r.get("主营构成","") for r in entry.get("regions", [])]
        parts = []
        for r in entry.get("regions", []):
            lbl   = r.get("主营构成", "").strip()
            ratio = r.get("收入比例", 0.0)
            klasse = classify_label(lbl, all_labels_in_entry=all_labels)
            parts.append(f"{lbl}={ratio:.4f}[{klasse[:2]}]")
        zygc_regions.append("; ".join(parts))
    df["Zygc_Regionen_2025"] = zygc_regions

    # Spaltenreihenfolge aktualisieren
    COL_ORDER = [
        "Name", "H-Nummer", "A-Nummer",
        "Startdatum_H", "Startdatum_A", "Startdatum", "Enddatum",
        "Branche_Official", "Branche",
        "Auslandsanteil_2021", "HKMT_2021", "Auslandsanteil_2025", "HKMT_2025",
        "Ausrichtung", "Eigentümer", "Gruppe", "Gegenprobe",
        "Zygc_Regionen_2025", "Notiz",
    ]
    # Fehlende Spalten auffüllen
    for c in COL_ORDER:
        if c not in df.columns:
            df[c] = ""
    df = df[COL_ORDER]

    df.to_csv(CSV_IN, index=False)
    print(f"pairs_all.csv gespeichert: {len(df)} Zeilen, {len(df.columns)} Spalten")

    # Statistiken
    df_a = df[df["A-Nummer"].notna() & (df["A-Nummer"] != "") & (df["A-Nummer"] != "nan")]
    n_a25 = df_a[df_a["Auslandsanteil_2025"].notna() & (df_a["Auslandsanteil_2025"] != "")
                  & (df_a["Auslandsanteil_2025"] != "nan")]
    n_kein = len(df_a[df_a["Auslandsanteil_2025"] == "kein Ausland ausgewiesen"])
    n_leer = len(df_a) - len(n_a25)
    print(f"\nAuslandsanteil_2025: {len(n_a25)} belegt, davon {n_kein} 'kein Ausland ausgewiesen', {n_leer} leer")

    n_hkmt = len(df_a[df_a["HKMT_2025"].notna() & (df_a["HKMT_2025"] != "") & (df_a["HKMT_2025"] != "nan")])
    print(f"HKMT_2025: {n_hkmt} Einträge > 0")

    # Ausrichtung-Statistik
    for v in ["Exportorientiert", "Gemischt", "Binnenmarkt", ""]:
        n = len(df[df["Ausrichtung"] == v])
        label = v if v else "(leer)"
        print(f"Ausrichtung {label:<20}: {n}")


if __name__ == "__main__":
    main()
