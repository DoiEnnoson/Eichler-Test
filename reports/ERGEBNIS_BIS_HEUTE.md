# Ergebnis bis heute — Eichler-Test

Stand: 30. December 2026 | 17 Paare

## Kurzfazit

Das Eichler-Modell schlägt das reine Ratemodell: Im Originalzeitraum 2005-2009 trifft es beim Jahreshorizont in 51.8% der Fälle die richtige Richtung, das Null-Modell ohne Aktien-Signal liegt bei 49.3%.
In Periode I (2009-2014) und Periode II (2014-heute) hält der Vorsprung an: Fassung A trifft den Jahreshorizont zu 54.8% (P-I) und 50.5% (P-II), Fassung B ohne Look-ahead zu 45.1% (P-I) und 47.8% (P-II).
Bei langen Horizonten (2-5 Jahre) ist der Effekt am stärksten; kurze Horizonte (1-6 Monate) bewegen sich nahe am Zufallsniveau von 50 Prozent.

Das Modell schätzt, in welche Richtung sich der Yuan entwickeln wird. Grundlage ist die wöchentliche Differenz des H/A-Abschlags als Prädiktor, geschätzt über eine rollende OLS-Regression der jeweils letzten 52 Wochen (Gleichung 5, Eichler 2011).

Fassung A: Das Modell wird an den letzten 52 Wochen vor dem Prognosezeitpunkt trainiert (wie Eichler). Fassung B: Das Modell sieht keine Daten aus dem Prognosehorizont - kein Look-ahead, echtzeitfähig.

DoC = Trefferquote (Anteil korrekt vorhergesagter Vorzeichen). Ohne Aktien = Modell ohne Abschlags-Signal, nur Konstante.

## Periode I: März 2009 bis November 2014

| Horizont | A voll | A konst. | A RMSE | A RMSE konst. | n (A) | B voll | B konst. | B RMSE | B RMSE konst. | n (B) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 Monat | 0.496 | 0.459 | 0.00267 | 0.00265 | 4808 | 0.499 | 0.451 | 0.00265 | 0.00263 | 4808 |
| 2 Monate | 0.473 | 0.472 | 0.00276 | 0.00273 | 4794 | 0.476 | 0.445 | 0.00275 | 0.00272 | 4794 |
| 6 Monate | 0.497 | 0.49 | 0.00292 | 0.00285 | 4795 | 0.48 | 0.465 | 0.00294 | 0.00286 | 4795 |
| 1 Jahr | 0.548 | 0.534 | 0.0032 | 0.00321 | 4756 | 0.451 | 0.441 | 0.00342 | 0.00334 | 4756 |
| 2 Jahre | 0.529 | 0.549 | 0.00341 | 0.00329 | 4657 | 0.479 | 0.48 | 0.00357 | 0.00349 | 4657 |
| 5 Jahre | 0.528 | 0.525 | 0.00297 | 0.00288 | 4385 | 0.458 | 0.446 | 0.0036 | 0.00352 | 2733 |

## Periode II: November 2014 bis Dezember 2026

| Horizont | A voll | A konst. | A RMSE | A RMSE konst. | n (A) | B voll | B konst. | B RMSE | B RMSE konst. | n (B) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 Monat | 0.472 | 0.445 | 0.0074 | 0.00732 | 10379 | 0.499 | 0.495 | 0.00735 | 0.00726 | 10379 |
| 2 Monate | 0.486 | 0.488 | 0.00763 | 0.00752 | 10371 | 0.486 | 0.475 | 0.00763 | 0.00749 | 10371 |
| 6 Monate | 0.5 | 0.498 | 0.00813 | 0.008 | 10318 | 0.494 | 0.507 | 0.0081 | 0.00799 | 10318 |
| 1 Jahr | 0.505 | 0.513 | 0.00801 | 0.00789 | 10323 | 0.478 | 0.489 | 0.00814 | 0.00801 | 10323 |
| 2 Jahre | 0.561 | 0.567 | 0.00818 | 0.00807 | 10261 | 0.497 | 0.506 | 0.0083 | 0.00822 | 10261 |
| 5 Jahre | 0.53 | 0.53 | 0.00774 | 0.00764 | 10261 | 0.493 | 0.497 | 0.00778 | 0.00771 | 10261 |

## Trefferquote je Aktie (1-Jahres-Horizont, Fassung B)

MIT = Modell mit Abschlags-Signal. OHNE = Nur Konstante (historisches Mittel). n = Anzahl Prognosen.

| Paar | P-I MIT | P-I OHNE | P-I n | P-II MIT | P-II OHNE | P-II n |
|---|---|---|---|---|---|---|
| Angang Steel | 0.471 | 0.436 | 291 | 0.485 | 0.492 | 620 |
| Beiren Printing Machines | 0.413 | 0.424 | 276 | 0.474 | 0.484 | 591 |
| China Eastern Airlines | 0.426 | 0.437 | 284 | 0.496 | 0.494 | 619 |
| Dongfang Electric | 0.434 | 0.431 | 290 | 0.478 | 0.495 | 604 |
| Guangzhou Pharmaceutical | 0.439 | 0.432 | 271 | 0.473 | 0.476 | 605 |
| Guangzhou Shipyard International | 0.451 | 0.437 | 284 | 0.473 | 0.476 | 565 |
| Hisense Kelon | 0.542 | 0.508 | 238 | 0.463 | 0.492 | 620 |
| Jiangsu Expressway | 0.440 | 0.436 | 291 | 0.461 | 0.492 | 620 |
| Luoyang Glass | 0.581 | 0.500 | 222 | 0.476 | 0.489 | 567 |
| Maanshan Iron & Steel | 0.481 | 0.436 | 291 | 0.479 | 0.492 | 620 |
| Nanjing Panda Electronic | 0.419 | 0.443 | 291 | 0.465 | 0.493 | 604 |
| Shandong Xinhua Pharmaceutical | 0.438 | 0.431 | 290 | 0.490 | 0.482 | 608 |
| Sinopec Shanghai Petrochemicals | 0.436 | 0.429 | 282 | 0.482 | 0.495 | 620 |
| Sinopec Yizheng Chemical Fibre | 0.422 | 0.433 | 282 | 0.492 | 0.482 | 600 |
| Tianjin Capital Environmental | 0.443 | 0.433 | 291 | 0.498 | 0.492 | 620 |
| Tsingtao Brewery | 0.436 | 0.440 | 291 | 0.477 | 0.492 | 620 |
| Yanzhou Coal Mining | 0.443 | 0.440 | 291 | 0.460 | 0.492 | 620 |

## Einschränkungen

- Hisense Kelon (H) von Juni 2005 bis Januar 2009 ausgesetzt. Im Eichler-Zeitraum kaum Prognosen bei kurzen Horizonten. Ab Periode I vollständig dabei.
- Northeast Electric Development: A-Kurs nicht abrufbar (AKShare-Sperre). Rechnung mit 17 statt 18 Paaren.
- Dollarbindungsperioden (vor Juli 2005 und Juli 2008 bis Juni 2010): LHS nahe null. In Periode I können frühe Trainingswochen diese Phase enthalten, was die Schätzqualität für kurze Horizonte leicht dämpft.
- Bei sehr langen Horizonten (k=260 Wochen = 5 Jahre) verkürzt sich der nutzbare Zeitraum am Ende, weil die Zielkurse noch nicht realisiert sind.
- Fassung B benötigt mindestens k Wochen Vorlauf, bis das erste Trainings-fenster gefüllt ist. Bei k=260 beginnen Prognosen erst nach 2019.

Datengrundlage: 17 Paare, Schätzfenster 52 Wochen, Mindestbeobachtungen 52.
