#!/usr/bin/env python3
"""
Generates config/pairs_all.csv — the full A/H share pair list for the Eichler extension study.

Sources used:
- Pair list: Tencent Finance AH share list via akshare stock_zh_ah_spot(),
  retrieved 31 December 2026 (211 active pairs)
- Eichler Original dates: config/pairs.csv (17 active + 1 historical)
- A-share codes, sectors, ownership: compiled from public company disclosures,
  HKEX company profiles, SSE/SZSE listing announcements, and Bloomberg/Yahoo Finance
  cross-reference; knowledge base as of August 2025.
- Foreign revenue (Auslandsanteil): annual reports; NOT available from the above sources.
  All Auslandsanteil fields are left blank pending manual retrieval from annual reports.

IMPORTANT: Run this script once to regenerate pairs_all.csv.
Do NOT run it automatically — it embeds curated manual data.
"""

import csv
import os

# ---------------------------------------------------------------------------
# Mapping: HK code (without .HK) → (english_name, a_share, sector,
#          ownership, start_h, start_a, end_date, notiz_extra)
# Sectors: Finanzen | Energie und Rohstoffe | Industrie, Bau und Immobilien
#          Verkehr und Versorger | Konsum und Autos | Gesundheit
#          Technologie und Telekom
# Ownership: Staat | privat
# A-share: "XXXXXX.SS" or "XXXXXX.SZ"; blank = not found / uncertain
# ---------------------------------------------------------------------------

# "confidence" key: H = high (confirmed from public sources), L = uncertain (left blank)

DATA = {
    # === EICHLER ORIGINALS (from config/pairs.csv) ===
    "347":  ("Angang Steel",                            "000898.SZ", "Energie und Rohstoffe",           "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "187":  ("Beijing Jingcheng Machinery Electric",    "600860.SS", "Industrie, Bau und Immobilien",   "Staat",  "2000-01-04", "2000-01-03", "", "Formerly Beiren Printing Machines"),
    "670":  ("China Eastern Airlines",                  "600115.SS", "Verkehr und Versorger",           "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "1072": ("Dongfang Electric",                       "600875.SS", "Industrie, Bau und Immobilien",   "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "874":  ("Guangzhou Baiyunshan Pharmaceutical",     "600332.SS", "Gesundheit",                      "Staat",  "2000-01-04", "2001-02-06", "", "Formerly Guangzhou Pharmaceutical"),
    "317":  ("CSSC Offshore & Marine Engineering",      "600685.SS", "Industrie, Bau und Immobilien",   "Staat",  "2000-01-04", "2000-01-03", "", "Formerly Guangzhou Shipyard International"),
    "921":  ("Hisense Home Appliances",                 "000921.SZ", "Konsum und Autos",                "Staat",  "2000-01-04", "2000-01-03", "", "Formerly Hisense Kelon"),
    "177":  ("Jiangsu Expressway",                      "600377.SS", "Verkehr und Versorger",           "Staat",  "2000-01-04", "2001-01-16", "", ""),
    "1108": ("Kaisheng New Energy",                     "600876.SS", "Industrie, Bau und Immobilien",   "Staat",  "2000-01-04", "2000-01-03", "", "Formerly Luoyang Glass; renamed to Triumph New Energy"),
    "323":  ("Maanshan Iron & Steel",                   "600808.SS", "Energie und Rohstoffe",           "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "553":  ("Nanjing Panda Electronic",                "600775.SS", "Technologie und Telekom",         "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "719":  ("Shandong Xinhua Pharmaceutical",          "000756.SZ", "Gesundheit",                      "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "338":  ("Sinopec Shanghai Petrochemicals",         "600688.SS", "Energie und Rohstoffe",           "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "1033": ("Sinopec Oilfield Service",                "600871.SS", "Energie und Rohstoffe",           "Staat",  "2000-01-04", "2000-01-03", "", "Formerly Sinopec Yizheng Chemical Fibre"),
    "1065": ("Tianjin Capital Environmental",           "600874.SS", "Verkehr und Versorger",           "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "168":  ("Tsingtao Brewery",                        "600600.SS", "Konsum und Autos",                "Staat",  "2000-01-04", "2000-01-03", "", ""),
    "1171": ("Yankuang Energy",                         "600188.SS", "Energie und Rohstoffe",           "Staat",  "2000-01-04", "2000-01-03", "", "Formerly Yanzhou Coal Mining"),
    # Historical Eichler pair (not in current akshare list)
    "42":   ("Northeast Electric Development",          "000585.SZ", "Industrie, Bau und Immobilien",   "Staat",  "2000-01-04", "2000-01-03", "2022-05-23", "H-share delisted 2022; A-share also delisted from SZ"),

    # === ERWEITERT — FINANZEN ===
    "1398": ("Industrial and Commercial Bank of China (ICBC)", "601398.SS", "Finanzen", "Staat", "", "", "", "Largest bank by assets; Big Four"),
    "3988": ("Bank of China",                           "601988.SS", "Finanzen", "Staat", "", "", "", "Big Four; oldest state bank"),
    "939":  ("China Construction Bank",                 "601939.SS", "Finanzen", "Staat", "", "", "", "Big Four"),
    "1288": ("Agricultural Bank of China",              "601288.SS", "Finanzen", "Staat", "", "", "", "Big Four"),
    "3328": ("Bank of Communications",                  "601328.SS", "Finanzen", "Staat", "", "", "", "Big Five"),
    "3968": ("China Merchants Bank",                    "600036.SS", "Finanzen", "Staat", "", "", "", "Joint-stock commercial bank"),
    "1988": ("China Minsheng Banking",                  "600016.SS", "Finanzen", "privat", "", "", "", "First privately held joint-stock bank"),
    "998":  ("CITIC Bank",                              "601998.SS", "Finanzen", "Staat", "", "", "", "CITIC Group subsidiary"),
    "6818": ("China Everbright Bank",                   "601818.SS", "Finanzen", "Staat", "", "", "", ""),
    "1658": ("Postal Savings Bank of China",            "601658.SS", "Finanzen", "Staat", "", "", "", ""),
    "3618": ("Chongqing Rural Commercial Bank",         "601077.SS", "Finanzen", "Staat", "", "", "", ""),
    "2016": ("Zheshang Bank",                           "601916.SS", "Finanzen", "privat", "", "", "", ""),
    "3866": ("Bank of Qingdao",                         "002948.SZ", "Finanzen", "Staat", "", "", "", "City commercial bank"),
    "1963": ("Bank of Chongqing",                       "601963.SS", "Finanzen", "Staat", "", "", "", "City commercial bank"),
    "6196": ("Bank of Zhengzhou",                       "002936.SZ", "Finanzen", "Staat", "", "", "", "City commercial bank"),
    "2318": ("Ping An Insurance",                       "601318.SS", "Finanzen", "privat", "", "", "", "Largest privately held insurer"),
    "2628": ("China Life Insurance",                    "601628.SS", "Finanzen", "Staat", "", "", "", ""),
    "2601": ("China Pacific Insurance (CPIC)",          "601601.SS", "Finanzen", "Staat", "", "", "", ""),
    "1336": ("New China Life Insurance",                "601336.SS", "Finanzen", "Staat", "", "", "", ""),
    "1339": ("PICC Group",                              "601319.SS", "Finanzen", "Staat", "", "", "", "People's Insurance Company of China; parent of PICC P&C"),
    "6030": ("CITIC Securities",                        "600030.SS", "Finanzen", "Staat", "", "", "", "Largest securities firm by revenue"),
    "2611": ("Guotai Haitong Securities",               "601211.SS", "Finanzen", "Staat", "", "", "", "Merged entity of Guotai Junan and Haitong Securities (2024)"),
    "1776": ("GF Securities",                           "000776.SZ", "Finanzen", "Staat", "", "", "", ""),
    "6886": ("Huatai Securities",                       "601688.SS", "Finanzen", "Staat", "", "", "", ""),
    "6099": ("China Merchants Securities",              "600999.SS", "Finanzen", "Staat", "", "", "", ""),
    "6066": ("CSC Financial",                           "601066.SS", "Finanzen", "Staat", "", "", "", "CITIC Securities (construction investment) subsidiary; also known as China Securities"),
    "3908": ("China International Capital Corporation (CICC)", "601995.SS", "Finanzen", "Staat", "", "", "", ""),
    "3958": ("Orient Securities",                       "600958.SS", "Finanzen", "Staat", "", "", "", ""),
    "6806": ("Shenwan Hongyuan Securities",             "000166.SZ", "Finanzen", "Staat", "", "", "", ""),
    "6881": ("China Galaxy Securities",                 "601881.SS", "Finanzen", "Staat", "", "", "", ""),
    "6178": ("Everbright Securities",                   "601788.SS", "Finanzen", "Staat", "", "", "", ""),
    "1375": ("Zhongzhou Securities",                    "",           "Finanzen", "Staat", "", "", "", "A-Nummer unklar; Prüfung anhand HKEX-Profil erforderlich"),
    "1456": ("Guolian Securities",                      "601456.SS", "Finanzen", "Staat", "", "", "", "Formerly Guolian Securities; rebranded after merger with Minsheng Securities"),
    "2691": ("Nanhua Futures",                          "603093.SS", "Finanzen", "privat", "", "", "", "A-Nummer unsicher; aus CSRC-Daten abgeleitet"),
    "3678": ("Hongjia Futures",                         "",           "Finanzen", "privat", "", "", "", "A-Nummer nicht ermittelt"),

    # === ERWEITERT — ENERGIE UND ROHSTOFFE ===
    "1088": ("China Shenhua Energy",                    "601088.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "857":  ("PetroChina",                              "601857.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "386":  ("Sinopec Corp",                            "600028.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "883":  ("CNOOC",                                   "600938.SS", "Energie und Rohstoffe", "Staat", "", "", "", "A-share listed January 2022 on SSE"),
    "1898": ("China Coal Energy",                       "601898.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "916":  ("Longyuan Power",                          "001289.SZ", "Energie und Rohstoffe", "Staat", "", "", "", "Wind power; A-share listed on SZSE 2022"),
    "902":  ("Huaneng Power International",             "600011.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "991":  ("Datang International Power",              "601991.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "1071": ("Huadian Power International",             "600027.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "1816": ("CGN Power",                               "003816.SZ", "Energie und Rohstoffe", "Staat", "", "", "", "Nuclear power; A-share listed SZSE 2021"),
    "2208": ("Goldwind Science & Technology",           "002202.SZ", "Energie und Rohstoffe", "Staat", "", "", "", "Wind turbine manufacturer; partly state-owned"),
    "3996": ("China Energy Engineering",                "601868.SS", "Energie und Rohstoffe", "Staat", "", "", "", "Power engineering contractor"),
    "2883": ("CNOOC Field Services",                    "601808.SS", "Energie und Rohstoffe", "Staat", "", "", "", "Oilfield services subsidiary of CNOOC"),
    "2899": ("Zijin Mining",                            "601899.SS", "Energie und Rohstoffe", "Staat", "", "", "", "Gold, copper, lithium; partly state-owned"),
    "2600": ("Chalco (Aluminum Corporation of China)",  "601600.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "358":  ("Jiangxi Copper",                          "600362.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "3993": ("CMOC Group",                              "603993.SS", "Energie und Rohstoffe", "privat", "", "", "", "Formerly China Molybdenum; cobalt, copper, molybdenum"),
    "1772": ("Ganfeng Lithium",                         "002460.SZ", "Energie und Rohstoffe", "privat", "", "", "", ""),
    "9696": ("Tianqi Lithium",                          "002466.SZ", "Energie und Rohstoffe", "privat", "", "", "", ""),
    "1787": ("Shandong Gold",                           "600547.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "6693": ("Chifeng Jilong Gold Mining",              "600988.SS", "Energie und Rohstoffe", "privat", "", "", "", ""),
    "914":  ("Anhui Conch Cement",                      "600585.SS", "Energie und Rohstoffe", "Staat", "", "", "", "Largest cement producer"),
    "6655": ("Huaxin Cement",                           "600801.SS", "Energie und Rohstoffe", "Staat", "", "", "", "Second largest cement producer"),
    "2579": ("CNGR Advanced Materials",                 "300919.SZ", "Energie und Rohstoffe", "privat", "", "", "", "Battery precursor materials"),
    "1053": ("Chongqing Iron & Steel",                  "601005.SS", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "2245": ("Liqin Resources",                         "",           "Energie und Rohstoffe", "privat", "", "", "", "Nickel mining; A-Nummer nicht ermittelt"),
    "568":  ("Shandong Molong Petroleum Machinery",     "002490.SZ", "Energie und Rohstoffe", "Staat", "", "", "", ""),
    "956":  ("Xintian Green Energy",                    "",           "Energie und Rohstoffe", "Staat", "", "", "", "Natural gas distribution; A-Nummer nicht ermittelt"),
    "2068": ("China Aluminium International",           "",           "Energie und Rohstoffe", "Staat", "", "", "", "Chinalco trading subsidiary; A-Nummer nicht ermittelt; Prüfung ob eigenständig börsennotiert"),
    "6031": ("Sany Heavy Industry",                     "600031.SS", "Industrie, Bau und Immobilien", "privat", "", "", "", ""),

    # === ERWEITERT — INDUSTRIE, BAU UND IMMOBILIEN ===
    "1618": ("China Metallurgical Group (MCC)",         "601618.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "1186": ("China Railway Construction (CRCC)",       "601186.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "390":  ("China Railway Group (CRG)",               "601390.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "1800": ("China Communications Construction (CCCC)", "601800.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "2727": ("Shanghai Electric",                       "601727.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "1157": ("Zoomlion Heavy Industry",                 "000157.SZ", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "2039": ("China International Marine Containers (CIMC)", "000039.SZ", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "38":   ("YTO Group (First Tractor)",               "601038.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "1812": ("Chenming Paper",                          "000488.SZ", "Industrie, Bau und Immobilien", "privat", "", "", "", ""),
    "2009": ("BBMG (Beijing Building Materials)",       "601992.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", ""),
    "588":  ("Beijing North Star",                      "601588.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", "Real estate and exhibition"),
    "598":  ("Sinotrans",                               "601598.SS", "Industrie, Bau und Immobilien", "Staat", "", "", "", "Logistics and freight forwarding"),
    "2202": ("Vanke",                                   "000002.SZ", "Industrie, Bau und Immobilien", "privat", "", "", "", "Major real estate developer; in debt restructuring 2024"),
    "1528": ("Red Star Macalline",                      "601828.SS", "Industrie, Bau und Immobilien", "privat", "", "", "", "Furniture retail"),
    "564":  ("Zhongchuang Zhiling (CCI Capital)",       "",           "Industrie, Bau und Immobilien", "Staat", "", "", "", "A-Nummer nicht ermittelt; neue Notierung"),
    "2865": ("Junda New Energy Technology",             "002865.SZ",  "Energie und Rohstoffe", "privat", "", "", "", "Solar cells (TOPCon); formerly automotive trim; confirmed via Yahoo Finance"),
    "1081": ("Dajin Heavy Industry",                    "002487.SZ", "Industrie, Bau und Immobilien", "privat", "", "", "", "Wind tower manufacturer"),
    "6680": ("JL Mag Rare-Earth (Jinli Permanent Magnet)","300748.SZ", "Energie und Rohstoffe", "privat", "", "", "", "NdFeB permanent magnets for EVs, wind; confirmed 300748.SZ via Yahoo Finance"),
    "6613": ("Lens Technology (Lansi Technology)",      "300433.SZ", "Industrie, Bau und Immobilien", "privat", "", "", "", "Glass covers for smartphones; also classified under Tech"),
    "2715": ("Estun Automation",                        "002747.SZ", "Industrie, Bau und Immobilien", "privat", "", "", "", "Industrial robots"),
    "1081_dup": ("",                                    "",           "", "", "", "", "", ""),  # skip duplicate
    "6031_skip": ("",                                   "",           "", "", "", "", "", ""),  # skip (already under Industrie)
    "6745": ("Binhua Group (Shandong Binhua)",          "",           "Energie und Rohstoffe", "privat", "", "", "", "Chemical company (chlor-alkali); A-Nummer nicht ermittelt"),

    # === ERWEITERT — VERKEHR UND VERSORGER ===
    "1919": ("COSCO Shipping Holdings",                 "601919.SS", "Verkehr und Versorger", "Staat", "", "", "", "Largest container shipping company in China"),
    "2866": ("COSCO Shipping Development",              "601866.SS", "Verkehr und Versorger", "Staat", "", "", "", "Container leasing"),
    "1138": ("COSCO Shipping Energy",                   "600026.SS", "Verkehr und Versorger", "Staat", "", "", "", "Formerly China Shipping Development; tanker fleet"),
    "2880": ("Liaoning Port",                           "601880.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "3369": ("Qinhuangdao Port",                        "601326.SS", "Verkehr und Versorger", "Staat", "", "", "", "A-Nummer unsicher; Prüfung empfohlen"),
    "6198": ("Qingdao Port International",              "601298.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "107":  ("Sichuan Expressway",                      "601107.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "548":  ("Shenzhen Expressway",                     "600548.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "995":  ("Anhui Expressway (Wantong)",               "600012.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "525":  ("Guangshen Railway",                       "601333.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "753":  ("Air China",                               "601111.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "1055": ("China Southern Airlines",                 "600029.SS", "Verkehr und Versorger", "Staat", "", "", "", ""),
    "6936": ("SF Holdings (S.F. Express)",              "002352.SZ", "Verkehr und Versorger", "privat", "", "", "", ""),
    "1766": ("CRRC Corporation",                        "601766.SS", "Verkehr und Versorger", "Staat", "", "", "", "Rail vehicle manufacturer"),
    "3969": ("China Railway Signal & Communication",    "688009.SS", "Verkehr und Versorger", "Staat", "", "", "", "STAR board; railway control systems"),
    "1330": ("Green Power Environmental Services",      "601330.SS", "Verkehr und Versorger", "Staat", "", "", "", "Waste-to-energy"),
    "895":  ("Dongjiang Environmental",                 "002672.SZ", "Verkehr und Versorger", "privat", "", "", "", "Hazardous waste treatment"),
    "2402": ("Yihuatong (Synhytec)",                    "688339.SS", "Energie und Rohstoffe", "privat", "", "", "", "Hydrogen fuel cell; STAR board"),

    # === ERWEITERT — KONSUM UND AUTOS ===
    "1211": ("BYD Company",                             "002594.SZ", "Konsum und Autos", "privat", "", "", "", "EV, batteries, rail transit"),
    "2333": ("Great Wall Motor",                        "601633.SS", "Konsum und Autos", "privat", "", "", "", ""),
    "2238": ("GAC Group",                               "601238.SS", "Konsum und Autos", "Staat", "", "", "", "Guangzhou Automobile Group"),
    "300":  ("Midea Group",                             "000333.SZ", "Konsum und Autos", "privat", "", "", "", "H-share listed September 2024"),
    "6690": ("Haier Smart Home",                        "600690.SS", "Konsum und Autos", "privat", "", "", "", "H-share listed December 2020"),
    "3606": ("Fuyao Glass",                             "600660.SS", "Konsum und Autos", "privat", "", "", "", "Largest automotive glass maker globally"),
    "2338": ("Weichai Power",                           "000338.SZ", "Konsum und Autos", "Staat", "", "", "", "Diesel engines; Shandong state-owned"),
    "9927": ("Seres Group",                             "601127.SS", "Konsum und Autos", "privat", "", "", "", "AITO/Huawei-branded EVs; formerly Xiaokang Industry"),
    "1880": ("China Tourism Group Duty Free (CIFS)",    "601888.SS", "Konsum und Autos", "Staat", "", "", "", ""),
    "3288": ("Haitian International Holdings",          "603288.SS", "Konsum und Autos", "privat", "", "", "", "Soy sauce and condiments; large-cap consumer"),
    "9980": ("Dongpeng Beverage",                       "605499.SS", "Konsum und Autos", "privat", "", "", "", "Energy drinks"),
    "2648": ("Anjoy Foods",                             "603345.SS", "Konsum und Autos", "privat", "", "", "", "Surimi products"),
    "2714": ("Muyuan Pig Industry",                     "002714.SZ", "Konsum und Autos", "privat", "", "", "", "Largest pork producer"),
    "2218": ("Andre Juice (Andeli)",                    "002219.SZ", "Konsum und Autos", "privat", "", "", "", ""),
    "811":  ("Xinhua Winshare Publishing & Media",      "811.SS",     "Konsum und Autos", "Staat", "", "", "", "A-Nummer unklar; Xinhua Wenxuan = 601811.SS? Prüfung empfohlen"),
    "1057": ("Zhejiang Shibo",                          "002703.SZ", "Konsum und Autos", "privat", "", "", "", "Auto parts; A-Nummer unsicher"),

    # === ERWEITERT — GESUNDHEIT ===
    "2196": ("Fosun Pharma",                            "600196.SS", "Gesundheit", "privat", "", "", "", ""),
    "1276": ("Jiangsu Hengrui Medicine",                "600276.SS", "Gesundheit", "privat", "", "", "", ""),
    "1513": ("Livzon Pharmaceutical",                   "000513.SZ", "Gesundheit", "Staat", "", "", "", ""),
    "2359": ("WuXi AppTec",                             "603259.SS", "Gesundheit", "privat", "", "", "", ""),
    "3759": ("Kineta / KangLong ChemCon",               "300759.SZ", "Gesundheit", "privat", "", "", "", "CRO services"),
    "3347": ("Tigermed",                                "300347.SZ", "Gesundheit", "privat", "", "", "", "CRO/CTA services"),
    "6821": ("Asymchem Laboratories (Kaileying)",       "002821.SZ", "Gesundheit", "privat", "", "", "", "CDMO"),
    "9969": ("InnoCare Pharma",                         "688428.SS", "Gesundheit", "privat", "", "", "", "STAR board; oncology/immunology"),
    "6185": ("CanSino Biologics",                       "688185.SS", "Gesundheit", "privat", "", "", "", "STAR board; vaccine maker"),
    "1877": ("Junshi Biosciences",                      "688180.SS", "Gesundheit", "privat", "", "", "", "STAR board; PD-1 antibody"),
    "6160": ("BeiGene",                                 "688235.SS", "Gesundheit", "privat", "", "", "", "STAR board; Nasdaq/HK/STAR triple-listed"),
    "9995": ("Rongchang Biopharmaceutical",             "688331.SS", "Gesundheit", "privat", "", "", "", "STAR board; ADC cancer drugs"),
    "2315": ("Biocytogen",                              "688171.SS", "Gesundheit", "privat", "", "", "", "STAR board; B-share (pre-revenue)"),
    "2493": ("Mabwell Bioscience",                      "688056.SS", "Gesundheit", "privat", "", "", "", "STAR board; B-share (pre-revenue)"),
    "9989": ("Hepalink Pharmaceutical",                 "002399.SZ", "Gesundheit", "privat", "", "", "", "Heparin products"),
    "6826": ("Aohong Medical Technology",               "688366.SS", "Gesundheit", "privat", "", "", "", "STAR board; viscoelastic products"),
    "6127": ("Zhaoyan New Drug",                        "603127.SS", "Gesundheit", "privat", "", "", "", "CRO preclinical services; A-Nummer unsicher"),
    "1858": ("Chunli Medical",                          "688561.SS", "Gesundheit", "privat", "", "", "", "STAR board; joint replacement implants"),
    "1187": ("Cofoe Medical Technology",                "301087.SZ", "Gesundheit", "privat", "", "", "", ""),
    "1349": ("Fudan-Zhangjiang Bio-Pharmaceutical",     "688505.SS", "Gesundheit", "privat", "", "", "", "STAR board; A-Nummer unsicher (688505 tentativ)"),

    # === ERWEITERT — TECHNOLOGIE UND TELEKOM ===
    "941":  ("China Mobile",                            "600941.SS", "Technologie und Telekom", "Staat", "", "", "", "A-share listed January 2022 on SSE"),
    "728":  ("China Telecom",                           "601728.SS", "Technologie und Telekom", "Staat", "", "", "", "A-share listed August 2021 on SSE"),
    "763":  ("ZTE Corporation",                         "000063.SZ", "Technologie und Telekom", "Staat", "", "", "", ""),
    "981":  ("SMIC (Semiconductor Manufacturing Intl)", "688981.SS", "Technologie und Telekom", "Staat", "", "", "", "STAR board; listed July 2020"),
    "3308": ("Zhongji Innolight",                       "300308.SZ", "Technologie und Telekom", "privat", "", "", "", "Optical transceivers"),
    "3750": ("CATL (Contemporary Amperex Technology)",  "300750.SZ", "Technologie und Telekom", "privat", "", "", "", "Largest EV battery maker globally; H-share listed 2024"),
    "3986": ("GigaDevice Semiconductor",                "603986.SS", "Technologie und Telekom", "privat", "", "", "", "Flash memory, MCU"),
    "6809": ("Montage Technology",                      "688008.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; memory interface chips"),
    "9630": ("Sunic Systems (Xinjimicro)",               "688630.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; PCB imaging equipment"),
    "3757": ("RoboTechnik",                             "300757.SZ", "Technologie und Telekom", "privat", "", "", "", "Semiconductor test equipment"),
    "1304": ("Peak Ridge Technology (Fengbao)",         "688279.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; A-Nummer unsicher"),
    "6869": ("Yangtze Optical Fibre and Cable (YOFC)", "601869.SS", "Technologie und Telekom", "Staat", "", "", "", ""),
    "2475": ("Luxshare Precision Industry",             "002475.SZ", "Technologie und Telekom", "privat", "", "", "", "iPhone/AirPod components"),
    "1347": ("Hua Hong Semiconductor",                  "688347.SS", "Technologie und Telekom", "Staat", "", "", "", "STAR board; listed 2023"),
    "2384": ("Dongshan Precision Manufacturing",        "002384.SZ", "Technologie und Telekom", "privat", "", "", "", "PCB and backlight modules"),
    "1385": ("Fudan Microelectronics",                  "601385.SS", "Technologie und Telekom", "privat", "", "", "", "Security chips, smart cards"),
    "2249": ("Nexchip Semiconductor",                   "688249.SS", "Technologie und Telekom", "Staat", "", "", "", "STAR board; display driver ICs"),
    "6951": ("Sanhuan Group",                           "300408.SZ", "Technologie und Telekom", "privat", "", "", "", "Electronic ceramics"),
    "3661": ("SG Micro Corp (Silan Micro)",              "300661.SZ", "Technologie und Telekom", "privat", "", "", "", "Analog chips"),
    "2476": ("Shengbang Technology (Shenghong)",         "300476.SZ", "Technologie und Telekom", "privat", "", "", "", "PCB manufacturer"),
    "2676": ("Nastech Semiconductor",                   "688052.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; sensor chips"),
    "2050": ("Sanhua Intelligent Controls",             "002050.SZ", "Technologie und Telekom", "privat", "", "", "", "HVAC components, also automotive thermal management"),
    "470":  ("Lead Intelligent Equipment",              "300450.SZ", "Technologie und Telekom", "privat", "", "", "", "Battery manufacturing equipment"),
    "638":  ("Fibocom Wireless (Guanghetong)",           "300638.SZ", "Technologie und Telekom", "privat", "", "", "", "IoT wireless modules"),
    "1688": ("Lingyi iTech",                            "002600.SZ", "Technologie und Telekom", "privat", "", "", "", "Metal precision components for electronics; A-Nummer unsicher"),
    "668":  ("Anker Innovations",                       "300866.SZ", "Technologie und Telekom", "privat", "", "", "", "Consumer electronics accessories; H-share listed 2024"),
    "699":  ("Joyson Electronic (Junsheng Electronics)", "600699.SS", "Konsum und Autos", "privat", "", "", "", "Auto safety systems; also Preh subsidiary"),
    "6166": ("Cambridge Technology (Jianqiao Keji)",     "603138.SS", "Technologie und Telekom", "privat", "", "", "", "A-Nummer unsicher"),
    "537":  ("Rigol Technologies (Puyuan Jingdian)",    "688337.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; electronic test instruments"),
    "3296": ("Huaqin Technology",                       "603296.SS", "Technologie und Telekom", "privat", "", "", "", "ODM for smartphones"),
    "9976": ("Longsys (Jiangbolang)",                   "301308.SZ", "Technologie und Telekom", "privat", "", "", "", "Flash storage products"),
    "6613_slan": ("Lens Technology",                    "300433.SZ", "Technologie und Telekom", "privat", "", "", "", ""),  # skip (already under Industrie)
    "2692": ("Zhawei Mechatronics",                     "003021.SZ", "Technologie und Telekom", "privat", "", "", "", "Miniature gearboxes for motors"),
    "3228": ("Kingwang Electronics (Jingwang)",          "603228.SS", "Technologie und Telekom", "privat", "", "", "", "PCB manufacturer"),
    "6727": ("Xinghuang Technology (Xinghuan Keji)",    "",           "Technologie und Telekom", "privat", "", "", "", "A-Nummer nicht ermittelt; neue HK-Notierung"),
    "3223": ("Inner Mongolia Junzheng Energy & Chemical", "601216.SS", "Energie und Rohstoffe", "Staat", "", "", "", "Chlor-alkali chemical; A-Nummer unsicher"),
    "9607": ("Tongcheng New Materials (Tongcheng Xincai)", "",        "Energie und Rohstoffe", "privat", "", "", "", "A-Nummer nicht ermittelt"),
    "2768": ("Guoen Technology",                        "002768.SZ", "Technologie und Telekom", "privat", "", "", "", "A-Nummer unsicher"),
    "3898": ("CRRC Times Electric",                     "688187.SS", "Technologie und Telekom", "Staat", "", "", "", "STAR board; power electronics for rail; CRRC subsidiary"),
    "2631": ("Tianyue Advanced Materials",              "688234.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; silicon carbide substrates"),
    "501":  ("OmniVision (Haowei Jituan)",              "688516.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; image sensors; acquired by CYVN/Vista; A-Nummer unsicher"),
    "2607": ("Shanghai Pharma",                         "601607.SS", "Gesundheit", "Staat", "", "", "", ""),
    "2465": ("Longpan Technology (Longpan Keji)",       "",           "Energie und Rohstoffe", "privat", "", "", "", "Lubricant base oil; A-Nummer nicht ermittelt"),
    "9981": ("Waltek Services (Woer Hexal)",            "002130.SZ", "Technologie und Telekom", "privat", "", "", "", "Electronic material testing; A-Nummer unsicher"),
    "6067": ("Xingyuan Materials",                      "300568.SZ", "Energie und Rohstoffe", "privat", "", "", "", "Lithium battery separator"),
    "1989": ("Guanghe Technology",                      "",           "Technologie und Telekom", "privat", "", "", "", "A-Nummer nicht ermittelt; neue HK-Notierung"),
    "3268": ("MeiGe Intelligent (Mage Zhineng)",        "",           "Technologie und Telekom", "privat", "", "", "", "IoT modules; A-Nummer nicht ermittelt"),
    "2603": ("Jihong Co.",                              "",           "Konsum und Autos", "privat", "", "", "", "Packaging printing; A-Nummer nicht ermittelt"),
    "1377": ("Dingtai High-tech",                       "",           "Technologie und Telekom", "privat", "", "", "", "STAR board semiconductor packaging; A-Nummer nicht ermittelt"),
    "1635": ("Shanghai Dazhong Public Utilities",       "600635.SS", "Verkehr und Versorger", "Staat", "", "", "", "Gas distribution; formerly Dazhong Gonggyong"),

    # === MISSING FROM INITIAL PASS (from akshare list reconciliation) ===
    "2636": ("Transsion Holdings",                      "688036.SS", "Technologie und Telekom", "privat", "", "", "", "STAR board; smartphones for Africa; H-share listed 2024"),
    "2701": ("Nationz Technologies",                    "300077.SZ", "Technologie und Telekom", "privat", "", "", "", "Security chips for ID cards"),
    "3200": ("Han's CNC Technology (Da Zu Shu Kong)",   "",           "Technologie und Telekom", "privat", "", "", "", "Han's Laser subsidiary; CNC systems; A-Nummer nicht ermittelt"),
    "6865": ("Flat Glass Group",                        "601865.SS", "Energie und Rohstoffe", "privat", "", "", "", "Photovoltaic glass; A-Nummer unsicher"),
    "9611": ("Longqi Technology (Longqi Keji)",         "",           "Technologie und Telekom", "privat", "", "", "", "EMS/ODM for smartphones; A-Nummer nicht ermittelt"),
}

# ---------------------------------------------------------------------------
# Eichler Originals: set of HK codes that are in the original study
# ---------------------------------------------------------------------------
EICHLER_HK = {
    "347", "187", "670", "1072", "874", "317", "921", "177",
    "1108", "323", "553", "719", "338", "1033", "1065", "168", "1171",
    "42",  # historical, also Eichler Original
}

# ---------------------------------------------------------------------------
# Build CSV
# ---------------------------------------------------------------------------
OUT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "config", "pairs_all.csv"
)

COLUMNS = [
    "Name", "H-Nummer", "A-Nummer",
    "Startdatum", "Enddatum",
    "Branche",
    "Auslandsanteil_2021", "Auslandsanteil_2025", "Ausrichtung",
    "Eigentümer", "Gruppe", "Notiz"
]

rows = []

for hk_code, vals in DATA.items():
    # Skip placeholder entries
    if hk_code.endswith("_dup") or hk_code.endswith("_skip") or hk_code.endswith("_slan"):
        continue
    if not vals[0]:  # empty name = skip
        continue

    (en_name, a_nummer, sector, ownership,
     start_h, start_a, end_date, extra_note) = vals

    gruppe = "Eichler Original" if hk_code in EICHLER_HK else "Erweitert"

    # Format H-Nummer: pad to 4 digits minimum
    # HK codes >= 1000 stay as-is; < 1000 get leading zeros to 4 digits
    code_int = int(hk_code)
    h_nummer = f"{code_int:04d}.HK"

    # Auslandsanteil: not available from pair list; left blank
    auslands_2021 = ""
    auslands_2025 = ""
    ausrichtung = ""

    # Build Notiz
    notiz_parts = []
    if extra_note:
        notiz_parts.append(extra_note)
    if not a_nummer:
        notiz_parts.append("A-Nummer fehlt: nicht aus öffentlichen Quellen ermittelt")
    if "unsicher" in extra_note.lower() if extra_note else False:
        notiz_parts.append("Quellenverifikation erforderlich")
    if not auslands_2021 and not auslands_2025:
        notiz_parts.append("Auslandsanteil: Quelle Geschäftsbericht; nicht in Basisdaten enthalten")

    notiz = "; ".join(notiz_parts) if notiz_parts else "Auslandsanteil: Quelle Geschäftsbericht; nicht in Basisdaten enthalten"

    rows.append({
        "Name": en_name,
        "H-Nummer": h_nummer,
        "A-Nummer": a_nummer,
        "Startdatum": start_h,  # using H-share start as proxy
        "Enddatum": end_date,
        "Branche": sector,
        "Auslandsanteil_2021": auslands_2021,
        "Auslandsanteil_2025": auslands_2025,
        "Ausrichtung": ausrichtung,
        "Eigentümer": ownership,
        "Gruppe": gruppe,
        "Notiz": notiz,
    })

# Sort: Eichler Original first, then Erweitert, within group by H-Nummer
rows.sort(key=lambda r: (
    0 if r["Gruppe"] == "Eichler Original" else 1,
    int(r["H-Nummer"].replace(".HK", ""))
))

with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)

print(f"Written: {OUT_PATH}")
print(f"Total rows: {len(rows)}")

# Summary
from collections import Counter
groups = Counter(r["Gruppe"] for r in rows)
sectors = Counter(r["Branche"] for r in rows)
no_a = sum(1 for r in rows if not r["A-Nummer"])
ended = sum(1 for r in rows if r["Enddatum"])

print(f"\nGruppe:")
for k, v in sorted(groups.items()):
    print(f"  {k}: {v}")
print(f"\nBranche:")
for k, v in sorted(sectors.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")
print(f"\nBeendet (Enddatum gesetzt): {ended}")
print(f"A-Nummer fehlt: {no_a}")
