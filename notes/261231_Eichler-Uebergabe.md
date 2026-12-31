# Übergabe Eichler-Test — 31.12.2026

## Projektstatus

GitHub-Repo: `DoiEnnoson/Eichler-Test`
Branch: `main`, letzter Commit: `9201162`

**pairs_all.csv** (`config/pairs_all.csv`): vollständig aufgebaut.

| Metrik | Wert |
|---|---|
| Zeilen gesamt | 216 |
| Aktive Paare | 212 |
| Beendete Paare | 4 |
| Gruppe Eichler Original | 17 |
| Gruppe Erweitert | 195 |
| Gegenprobe bestätigt | 212 |

Ausrichtung aktiver Paare (2025):

| Ausrichtung | n |
|---|---|
| Exportorientiert | 71 |
| Gemischt | 41 |
| Binnenmarkt | 86 |
| leer (kein Cache) | 14 |

## Beendete Paare

| H | A | Name | Enddatum | Quelle |
|---|---|---|---|---|
| 00042 | 000585 | Northeast Electric Development | 2022-05-23 | cninfo |
| 06837 | 600837 | Haitong Securities | 2025-03-04 | hkexnews 2025022801547.pdf |
| 06199 | 601299 | China CNR Corporation | 2015-05-20 | hkexnews ltn20150518007.pdf |
| 00368 | 000618 | Jilin Chemical Industrial | 2006-01-23 | SEC h00283exv99wxayx17y.htm |

## Spaltenstruktur pairs_all.csv

```
Name | H-Nummer | A-Nummer | Startdatum_H | Startdatum_A | Startdatum | Enddatum
Branche_Official | Branche | Auslandsanteil_2021 | HKMT_2021 | Auslandsanteil_2025 | HKMT_2025
Ausrichtung | Eigentümer | Gruppe | Gegenprobe | Zygc_Regionen_2025 | Notiz
```

Ausrichtungsschwellen (kombiniert Ausland + HKMT): >= 30% Exportorientiert, >= 10% Gemischt, < 10% Binnenmarkt.

## Lücken je Spalte (aktive Paare)

| Spalte | Leer | Grund |
|---|---|---|
| Auslandsanteil_2021 | 40 (19%) | kein zygc-Cache für 2021 |
| Auslandsanteil_2025 | 14 (7%) | kein Cache vorhanden |
| Ausrichtung | 14 (7%) | identisch mit 2025-Lücke |
| HKMT 2021/2025 | ~204 | normal, die meisten Firmen ohne HK/Mac/TW-Linie |
| Eigentümer | 212 (100%) | kein API-Zugang, laut Auftrag leer lassen |

## Ausrichtungsänderungen 2021 → 2025

Datei: `reports/AUSRICHTUNG_2021_2025.csv`

- 145 Firmen mit Daten in beiden Jahren (Methode: `kein Ausland ausgewiesen` = kein Datum)
- 45 Wechsel der Ausrichtungskategorie
- Ohne Nanhua Futures: 144 Firmen, 44 Wechsel

## Schlüsselskripte

### build_pairs_all.py (11 Phasen)

Baut `pairs_all.csv` vollständig neu auf. Datenquellen: akshare (`stock_zh_ah_spot_tx`, `stock_info_sh/sz_name_code`, cninfo), zygc-Cache für Auslandsanteile.

Phasen:
1. Basisdaten Tencent-Feed (H-Nummern)
2. Vorwärts-Namensabgleich A-Nummern
3. Vollständige cninfo-Tabelle (H→A-Lookup)
4. Dokumentensuche Fallback
5. Gegenprobe + Branche + A-Listingdatum
6. H-Listingdatum
7. Beendete Paare (SSE/SZSE-Delist-Listen)
8. Auslandsanteil (zygc)
9. Sector-Mapping
10. Finale CSV
11. Schlussbericht

Laufzeit: 20–40 Minuten (abhängig von Cache-Stand). Cache unter `config/cache/` (lokal, nicht im Repo).

### recompute_auslandsanteil.py

Neuberechnung Auslandsanteil + HKMT aus `config/cache/zygc_cache.json` ohne neue API-Abrufe. Schreibt auch `config/region_mapping.csv`.

**Normalisierungsformel:**
- Wenn `inland_sum > 0`: `ausland_pct = ausland_sum / (inland_sum + ausland_sum + hkmt_sum) * 100`
- Wenn `inland_sum == 0` (rein exportorientiert, z.B. Yutong Bus): Rohwert * 100

**Doppelzählungsschutz (境内/境外子公司小计):**
- `境外子公司小计` = Ausland, `境内子公司小计` = Inland
- Diese sind Summenzeilen; die Provinzdetailzeilen darunter würden doppelt zählen
- Trigger: wenn `total_classified > 1.05` und 小计-Zeilen vorhanden, Provinzzeilen überspringen
- Testfall: Nanhua Futures (02691) — 2025: 55%, Exportorientiert

**Label-Klassifikation:**
- `config/region_mapping.csv` enthält alle 369 vorkommenden Labels mit Klasse
- DERIVED-Labels (`其他`, `其他地区` etc.): Ausland nur wenn ganz-China-Zeile im selben Eintrag vorhanden, sonst Inland
- `其中:*`-Präfix = immer ignorieren

**14 Testfälle** (halten bei Mismatch an):

| H | Jahr | Ausland% | HKMT% |
|---|---|---|---|
| 01211 | 2025 | 39 | — |
| 01108 | 2025 | 0 | — |
| 01800 | 2025 | 22 | — |
| 01347 | 2025 | 18 | — |
| 00981 | 2025 | 14 | — |
| 00763 | 2025 | 33 | — |
| 02068 | 2025 | 25 | — |
| 06865 | 2025 | 32 | — |
| 00317 | 2025 | 43 | — |
| 02636 | 2025 | 98 | — |
| 03988 | 2025 | 5 | 19 |
| 01211 | 2021 | 30 | — |
| 01800 | 2021 | 14 | — |
| 02691 | 2025 | 55 | — |

## Hilfsdateien

| Datei | Inhalt |
|---|---|
| `config/sector_mapping.csv` | 47 chinesische Branchen → 7 Gruppen (Finanzen, Technologie, Energie, ...) |
| `config/region_mapping.csv` | 369 Regions-Labels → Inland/Ausland/HK-Mac-TW/ignorieren/abgeleitet |
| `config/cache/` | Lokal, nicht im Repo (.gitignore). cninfo_cache.json (~15 MB), zygc_cache.json (~2 MB). |
| `reports/AUSRICHTUNG_2021_2025.csv` | Ausrichtungsvergleich 2021 vs. 2025 |

## Branchen-Mapping (Gruppe)

| Gruppe | n |
|---|---|
| Industrie, Bau und Immobilien | 43 |
| Technologie und Telekom | 41 |
| Finanzen | 35 |
| Energie und Rohstoffe | 31 |
| Verkehr und Versorger | 26 |
| Gesundheit | 19 |
| Konsum und Autos | 17 |

## Offene Punkte / Nächste Schritte

- **Eigentümer-Spalte**: noch leer (kein API-Zugang verfügbar)
- **14 Firmen ohne Auslandsanteil_2025**: kein zygc-Cache vorhanden, müssten manuell oder per neuem API-Abruf ergänzt werden
- **Schritt 2 (Kursanalyse)**: Abschlag-Berechnungen laufen bereits via `02_discounts.py`
- **Website**: 6 Charts live unter `docs/index.html`

## Lesehilfe für neue Session

```bash
# Alle Paare neu aufbauen (benötigt Internet + Cache)
python3 scripts/build_pairs_all.py

# Nur Auslandsanteile neu berechnen (kein Internet nötig, Cache muss lokal vorliegen)
python3 scripts/recompute_auslandsanteil.py
```
