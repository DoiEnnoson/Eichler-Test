# Ergebnis bis heute — Eichler-Test

Stand: 30. December 2026 | 17 Paare

Das Modell schätzt, in welche Richtung sich der Yuan entwickeln wird. Grundlage ist die wöchentliche Differenz des H/A-Abschlags als Prädiktor, geschätzt über eine rollende OLS-Regression der jeweils letzten 52 Wochen (Gleichung 5, Eichler 2011).

Fassung A: Das Modell wird an den letzten 52 Wochen vor dem Prognosezeitpunkt trainiert (wie Eichler). Fassung B: Das Modell sieht keine Daten aus dem Prognosehorizont — kein Look-ahead, echtzeitfähig.

DoC = Trefferquote (Anteil korrekt vorhergesagter Vorzeichen). Ohne Aktien = Modell ohne Abschlags-Signal, nur Konstante.

## Periode I: März 2009 bis November 2014

| Horizont | A voll | A konst. | A RMSE | n (A) | B voll | B konst. | B RMSE | n (B) |
|---|---|---|---|---|---|---|---|---|
| 1 Monat | 0.496 | 0.459 | 0.00267 | 4808 | 0.499 | 0.451 | 0.00265 | 4808 |
| 2 Monate | 0.473 | 0.472 | 0.00276 | 4794 | 0.476 | 0.445 | 0.00275 | 4794 |
| 6 Monate | 0.497 | 0.49 | 0.00292 | 4795 | 0.48 | 0.465 | 0.00294 | 4795 |
| 1 Jahr | 0.548 | 0.534 | 0.0032 | 4756 | 0.451 | 0.441 | 0.00342 | 4756 |
| 2 Jahre | 0.529 | 0.549 | 0.00341 | 4657 | 0.479 | 0.48 | 0.00357 | 4657 |
| 5 Jahre | 0.528 | 0.525 | 0.00297 | 4385 | 0.468 | 0.458 | 0.00364 | 3239 |

## Periode II: November 2014 bis Dezember 2026

| Horizont | A voll | A konst. | A RMSE | n (A) | B voll | B konst. | B RMSE | n (B) |
|---|---|---|---|---|---|---|---|---|
| 1 Monat | 0.472 | 0.445 | 0.0074 | 10379 | 0.499 | 0.495 | 0.00735 | 10379 |
| 2 Monate | 0.486 | 0.488 | 0.00763 | 10371 | 0.486 | 0.475 | 0.00763 | 10371 |
| 6 Monate | 0.5 | 0.498 | 0.00813 | 10318 | 0.494 | 0.507 | 0.0081 | 10318 |
| 1 Jahr | 0.505 | 0.513 | 0.00801 | 10323 | 0.478 | 0.489 | 0.00814 | 10323 |
| 2 Jahre | 0.561 | 0.567 | 0.00818 | 10261 | 0.497 | 0.506 | 0.0083 | 10261 |
| 5 Jahre | 0.53 | 0.53 | 0.00774 | 10261 | 0.493 | 0.497 | 0.00778 | 10261 |

## Trefferquote je Aktie und Jahr (1-Jahres-Horizont, Fassung A)

Perioden I und II zusammengefasst. n = Anzahl Prognosen im Jahr.

| Paar | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Angang Steel | 0.55 | 0.67 | 0.55 | 0.48 | 0.51 | 0.58 | 0.46 | 0.50 | 0.49 | 0.43 | 0.56 | 0.48 | 0.58 | 0.42 | 0.48 | 0.55 | 0.52 |
| Beiren Printing Machines | 0.50 | 0.61 | 0.45 | 0.42 | 0.55 | 0.57 | 0.50 | 0.53 | 0.53 | 0.44 | 0.63 | 0.44 | 0.56 | 0.44 | 0.48 | 0.61 | 0.52 |
| China Eastern Airlines | 0.58 | 0.61 | 0.59 | 0.52 | 0.51 | 0.45 | 0.49 | 0.48 | 0.45 | 0.49 | 0.52 | 0.52 | 0.58 | 0.34 | 0.50 | 0.63 | 0.48 |
| Dongfang Electric | 0.51 | 0.63 | 0.57 | 0.32 | 0.47 | 0.55 | 0.48 | 0.51 | 0.51 | 0.42 | 0.60 | 0.52 | 0.58 | 0.36 | 0.52 | 0.61 | 0.42 |
| Guangzhou Pharmaceutical | 0.57 | 0.61 | 0.63 | 0.45 | 0.52 | 0.55 | 0.49 | 0.52 | 0.44 | 0.46 | 0.58 | 0.44 | 0.58 | 0.38 | 0.44 | 0.53 | 0.54 |
| Guangzhou Shipyard International | 0.61 | 0.65 | 0.51 | 0.52 | 0.45 | 0.35 | 0.53 | 0.52 | 0.44 | 0.38 | 0.57 | 0.54 | 0.60 | 0.42 | 0.54 | 0.55 | 0.52 |
| Hisense Kelon | 0.40 | 0.55 | 0.57 | 0.50 | 0.52 | 0.51 | 0.42 | 0.52 | 0.47 | 0.43 | 0.62 | 0.48 | 0.60 | 0.42 | 0.52 | 0.59 | 0.52 |
| Jiangsu Expressway | 0.61 | 0.63 | 0.55 | 0.42 | 0.51 | 0.51 | 0.48 | 0.50 | 0.43 | 0.47 | 0.44 | 0.40 | 0.58 | 0.48 | 0.48 | 0.51 | 0.56 |
| Luoyang Glass | 0.61 | 0.45 | 0.45 | 0.52 | 0.53 | 0.50 | 0.45 | 0.51 | 0.57 | 0.41 | 0.55 | 0.48 | 0.62 | 0.42 | 0.40 | 0.55 | 0.52 |
| Maanshan Iron & Steel | 0.59 | 0.61 | 0.57 | 0.32 | 0.47 | 0.43 | 0.40 | 0.56 | 0.53 | 0.45 | 0.52 | 0.48 | 0.58 | 0.38 | 0.60 | 0.37 | 0.48 |
| Nanjing Panda Electronic | 0.53 | 0.67 | 0.57 | 0.52 | 0.49 | 0.45 | 0.54 | 0.62 | 0.47 | 0.45 | 0.50 | 0.50 | 0.56 | 0.38 | 0.52 | 0.61 | 0.50 |
| Shandong Xinhua Pharmaceutical | 0.55 | 0.63 | 0.53 | 0.60 | 0.50 | 0.49 | 0.48 | 0.48 | 0.49 | 0.45 | 0.60 | 0.46 | 0.58 | 0.42 | 0.52 | 0.57 | 0.56 |
| Sinopec Shanghai Petrochemicals | 0.61 | 0.63 | 0.49 | 0.56 | 0.48 | 0.49 | 0.48 | 0.50 | 0.43 | 0.41 | 0.54 | 0.56 | 0.58 | 0.44 | 0.54 | 0.61 | 0.52 |
| Sinopec Yizheng Chemical Fibre | 0.55 | 0.63 | 0.51 | 0.46 | 0.40 | 0.42 | 0.44 | 0.52 | 0.43 | 0.57 | 0.58 | 0.48 | 0.58 | 0.50 | 0.42 | 0.53 | 0.50 |
| Tianjin Capital Environmental | 0.53 | 0.63 | 0.53 | 0.48 | 0.49 | 0.49 | 0.46 | 0.56 | 0.45 | 0.47 | 0.56 | 0.48 | 0.56 | 0.42 | 0.50 | 0.65 | 0.52 |
| Tsingtao Brewery | 0.63 | 0.65 | 0.53 | 0.38 | 0.47 | 0.47 | 0.46 | 0.52 | 0.43 | 0.49 | 0.56 | 0.56 | 0.58 | 0.42 | 0.58 | 0.53 | 0.56 |
| Yanzhou Coal Mining | 0.55 | 0.63 | 0.55 | 0.48 | 0.45 | 0.51 | 0.46 | 0.52 | 0.43 | 0.47 | 0.54 | 0.42 | 0.58 | 0.38 | 0.50 | 0.51 | 0.54 |

## Einschränkungen

- Hisense Kelon (H) von Juni 2005 bis Januar 2009 ausgesetzt. Im Eichler-Zeitraum kaum Prognosen bei kurzen Horizonten. Ab Periode I vollständig dabei.
- Northeast Electric Development: A-Kurs nicht abrufbar (AKShare-Sperre). Rechnung mit 17 statt 18 Paaren.
- Dollarbindungsperioden (vor Juli 2005 und Juli 2008 bis Juni 2010): LHS nahe null. In Periode I können frühe Trainingswochen diese Phase enthalten, was die Schätzqualität für kurze Horizonte leicht dämpft.
- Bei sehr langen Horizonten (k=260 Wochen = 5 Jahre) verkürzt sich der nutzbare Zeitraum am Ende, weil die Zielkurse noch nicht realisiert sind.
- Fassung B benötigt mindestens k Wochen Vorlauf, bis das erste Trainings-fenster gefüllt ist. Bei k=260 beginnen Prognosen erst nach 2019.

Datengrundlage: 17 Paare, Schätzfenster 52 Wochen, Mindestbeobachtungen 20.
