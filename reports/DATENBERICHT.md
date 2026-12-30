# Datenbericht — Eichler-Test, Haltepunkt 2

Stand: 30. Dezember 2026 | 17 von 18 Paaren geladen

---

## Zusammenfassung

Geladen: 17 von 18 Paaren.

Northeast Electric Development (Nr. 18, A-Share 000585): AKShare-Eastmoney-Server rate-limited. Erfordert ca. 40 Minuten Wartezeit nach den vorherigen Anfragen. Download steht aus.

## Split-Test an drei Paaren

Ziel: Yahoo Finance Close (split-bereinigt) mit unangepassten Kursen aus AKShare vergleichen — für A-Shares und H-Shares.

**Ergebnis: ausstehend.** AKShare (Eastmoney-API) war zum Zeitpunkt des Tests rate-limited. Sowohl `stock_zh_a_hist_em` (A-Shares) als auch `stock_hk_hist_em` (H-Shares, Funktion korrekt erkannt) lieferten denselben Sperrfehler. Die Funktionsnamen stimmen (AKShare v1.21.3 verwendet `_em`-Varianten).

**Nachtrag erforderlich:** Split-Test läuft nach Ablauf der Rate-Limit-Sperre (mindestens 40 Minuten nach letztem Aufruf). Bis dahin wird ausschließlich Yahoo Finance verwendet.

**H-Share-Splits aus yfinance (dokumentiert):**

| Paar | H-Ticker | Splits laut yfinance |
|---|---|---|
| Angang Steel | 0347.HK | 2019-05-30 × 1.30 |
| Dongfang Electric | 1072.HK | 2010-05-17 × 2.00 |
| Guangzhou Shipyard International | 0317.HK | 2011-07-14 × 1.30 |
| Shandong Xinhua Pharmaceutical | 0719.HK | 2018-07-06 × 1.30 |
| Sinopec Shanghai Petrochemicals | 0338.HK | 2013-10-24 × 1.50 |
| Sinopec Yizheng Chemical Fibre | 1033.HK | 2013-11-07 × 1.50 |
| Yanzhou Coal Mining | 1171.HK | 2005-05-26 × 1.60; 2023-07-05 × 1.50; 2024-06-26 × 1.30 |

**A-Share-Splits aus yfinance (dokumentiert):**

| Paar | A-Ticker | Splits laut yfinance |
|---|---|---|
| Angang Steel | 000898.SZ | 2019-06-28 × 1.30 |
| Dongfang Electric | 600875.SS | 2010-07-02 × 2.00 |
| Guangzhou Shipyard International | 600685.SS | 2011-07-20 × 1.30 |
| Hisense Kelon | 000921.SZ | 2007-03-29 × 1.12 |
| Luoyang Glass | 600876.SS | 2006-06-07 × 1.42 |
| Maanshan Iron & Steel | 600808.SS | 2006-03-30 × 1.34 |
| Nanjing Panda Electronic | 600775.SS | 2006-09-08 × 1.35 |
| Shandong Xinhua Pharmaceutical | 000756.SZ | 2018-07-27 × 1.30 |
| Sinopec Shanghai Petrochemicals | 600688.SS | 2013-08-20 × 1.50; 2013-12-04 × 1.50 |
| Sinopec Yizheng Chemical Fibre | 600871.SS | 2013-11-21 × 1.50 |
| Tianjin Capital Environmental | 600874.SS | 2006-04-19 × 1.37 |
| Tsingtao Brewery | 600600.SS | 2006-12-19 × 1.18 |
| Yanzhou Coal Mining | 600188.SS | 2005-07-27 × 1.60; 2023-07-17 × 1.50; 2024-07-08 × 1.30 |

## Tabelle je Paar

| Paar | Datenbeginn | Datenende | Wochen | Splits H | Splits A | Sprünge >15% | Pausen >14 d H | Pausen >14 d A |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Angang Steel | 2000-01-04 | 2026-12-30 | 1383.0 | 1.0 | 1.0 | 40.0 | 0.0 | 0.0 |
| Beiren Printing Machines | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 0.0 | 65.0 | 0.0 | 0.0 |
| China Eastern Airlines | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 0.0 | 43.0 | 0.0 | 0.0 |
| Dongfang Electric | 2000-01-04 | 2026-12-30 | 1383.0 | 1.0 | 1.0 | 59.0 | 0.0 | 0.0 |
| Guangzhou Pharmaceutical | 2001-02-06 | 2026-12-30 | 1326.0 | 0.0 | 0.0 | 28.0 | 0.0 | 0.0 |
| Guangzhou Shipyard International | 2000-01-04 | 2026-12-30 | 1383.0 | 1.0 | 1.0 | 65.0 | 0.0 | 0.0 |
| Hisense Kelon | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 1.0 | 64.0 | 0.0 | 0.0 |
| Jiangsu Expressway | 2001-01-16 | 2026-12-30 | 1329.0 | 0.0 | 0.0 | 16.0 | 0.0 | 0.0 |
| Luoyang Glass | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 1.0 | 67.0 | 0.0 | 0.0 |
| Maanshan Iron & Steel | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 1.0 | 48.0 | 0.0 | 0.0 |
| Nanjing Panda Electronic | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 1.0 | 80.0 | 0.0 | 0.0 |
| Shandong Xinhua Pharmaceutical | 2000-01-04 | 2026-12-30 | 1383.0 | 1.0 | 1.0 | 43.0 | 0.0 | 0.0 |
| Sinopec Shanghai Petrochemicals | 2000-01-04 | 2026-12-30 | 1383.0 | 1.0 | 2.0 | 57.0 | 0.0 | 0.0 |
| Sinopec Yizheng Chemical Fibre | 2000-01-04 | 2026-12-30 | 1383.0 | 1.0 | 1.0 | 55.0 | 0.0 | 0.0 |
| Tianjin Capital Environmental | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 1.0 | 48.0 | 0.0 | 0.0 |
| Tsingtao Brewery | 2000-01-04 | 2026-12-30 | 1383.0 | 0.0 | 1.0 | 24.0 | 0.0 | 0.0 |
| Yanzhou Coal Mining | 2000-01-04 | 2026-12-30 | 1383.0 | 3.0 | 3.0 | 51.0 | 0.0 | 0.0 |
| Northeast Electric Development | — | — | — | — | — | — | — | A-Kurs fehlt |

## Abschlag aller Paare seit 2000

![Abschlag aller Paare](abschlag_alle_paare.png)

Die dünnen blauen Linien zeigen den wöchentlichen Abschlag je Paar. Die rote Linie ist der Mittelwert über alle Paare, die in der jeweiligen Woche Daten liefern (Mindest: 5 Paare).

## Auffälligkeiten

**Paare mit mehr als 5 Sprüngen über 15 Prozent in (1+D):**

- Angang Steel: 40.0 Sprünge
- Beiren Printing Machines: 65.0 Sprünge
- China Eastern Airlines: 43.0 Sprünge
- Dongfang Electric: 59.0 Sprünge
- Guangzhou Pharmaceutical: 28.0 Sprünge
- Guangzhou Shipyard International: 65.0 Sprünge
- Hisense Kelon: 64.0 Sprünge
- Jiangsu Expressway: 16.0 Sprünge
- Luoyang Glass: 67.0 Sprünge
- Maanshan Iron & Steel: 48.0 Sprünge
- Nanjing Panda Electronic: 80.0 Sprünge
- Shandong Xinhua Pharmaceutical: 43.0 Sprünge
- Sinopec Shanghai Petrochemicals: 57.0 Sprünge
- Sinopec Yizheng Chemical Fibre: 55.0 Sprünge
- Tianjin Capital Environmental: 48.0 Sprünge
- Tsingtao Brewery: 24.0 Sprünge
- Yanzhou Coal Mining: 51.0 Sprünge

**H-Shares mit Splits (Rückrechnung nötig):** Angang Steel, Dongfang Electric, Guangzhou Shipyard International, Shandong Xinhua Pharmaceutical, Sinopec Shanghai Petrochemicals, Sinopec Yizheng Chemical Fibre, Yanzhou Coal Mining

**Paare mit weniger als 1.000 Wochen** (kürzere effektive Laufzeit):


---

## Entscheidungen für Hado

1. **Split-Test nachtragen:** AKShare-Vergleich sobald Rate-Limit abläuft. Erst danach kann entschieden werden, ob AKShare als primäre A-Share-Quelle besser ist als Yahoo Finance.

2. **Northeast Electric (000585):** AKShare-Download steht aus. Sobald Sperre weg, nachholen.

3. **Splits mit Rückrechnungsbedarf:** Für alle Paare mit H-Share-Splits und A-Share-Splits, die an verschiedenen Tagen liegen, müssen die Wochen zwischen den Ereignissen gestrichen werden. Erst sichtbar nach dem Split-Test-Nachtrag.

