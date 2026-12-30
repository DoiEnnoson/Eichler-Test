# Kontrolle gegen Eichler Table 1

Fassung A (Eichler-Methode, Look-ahead erlaubt). Eichlers Zeitraum: 2005-07-21 bis 2009-02-25.

DoC = Anteil korrekt vorhergesagter Richtungen (Vorzeichen).
DoC_nonzero = wie DoC, ohne Wochen mit CNY-Stillstand (|LHS| < 0,01 Prozent).

## Vergleich mit Eichlers Table 1

| Horizont | Eichler | Unser Mittel | Gepoolte DoC | Nur Konstante | n | n Dollarbindung | Abw. (pp) |
|---|---|---|---|---|---|---|---|
| 1 Monat | 0.476 | 0.482 | 0.483 | 0.474 | 2619 | 108 | 0.6 |
| 2 Monate | 0.489 | 0.514 | 0.515 | 0.536 | 2634 | 136 | 2.5 ! |
| 6 Monate | 0.520 | 0.547 | 0.533 | 0.543 | 2645 | 139 | 2.7 ! |
| 1 Jahr | 0.518 | 0.553 | 0.553 | 0.545 | 2696 | 154 | 3.5 ! |
| 2 Jahre | 0.603 | 0.62 | 0.619 | 0.641 | 2805 | 232 | 1.7 ! |
| 5 Jahre | 0.666 | 0.711 | 0.711 | 0.712 | 2907 | 272 | 4.5 ! |

**Ergebnis: Mindestens ein Horizont weicht mehr als 1 Prozentpunkt ab (markiert mit !).**

## Trefferquote je Paar und Horizont

| Paar | 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre | n (1M) |
|---|---|---|---|---|---|---|---|
| Angang Steel | 0.500 | 0.480 | 0.494 | 0.562 | 0.594 | 0.718 | 176 |
| Beiren Printing Machines | 0.446 | 0.494 | 0.565 | 0.520 | 0.648 | 0.727 | 177 |
| China Eastern Airlines | 0.420 | 0.538 | 0.544 | 0.532 | 0.630 | 0.712 | 157 |
| Dongfang Electric | 0.512 | 0.550 | 0.518 | 0.580 | 0.601 | 0.722 | 168 |
| Guangzhou Pharmaceutical | 0.489 | 0.457 | 0.546 | 0.540 | 0.607 | 0.705 | 174 |
| Guangzhou Shipyard International | 0.537 | 0.534 | 0.543 | 0.531 | 0.598 | 0.689 | 175 |
| Hisense Kelon | — | — | 0.789 | 0.533 | 0.653 | 0.707 | 1 |
| Jiangsu Expressway | 0.488 | 0.567 | 0.512 | 0.582 | 0.631 | 0.707 | 170 |
| Luoyang Glass | 0.475 | 0.477 | 0.556 | 0.581 | 0.630 | 0.740 | 61 |
| Maanshan Iron & Steel | 0.509 | 0.500 | 0.474 | 0.532 | 0.599 | 0.712 | 173 |
| Nanjing Panda Electronic | 0.424 | 0.523 | 0.542 | 0.549 | 0.621 | 0.706 | 158 |
| Shandong Xinhua Pharmaceutical | 0.500 | 0.556 | 0.553 | 0.547 | 0.592 | 0.712 | 170 |
| Sinopec Shanghai Petrochemicals | 0.538 | 0.471 | 0.555 | 0.561 | 0.648 | 0.699 | 173 |
| Sinopec Yizheng Chemical Fibre | 0.445 | 0.552 | 0.526 | 0.566 | 0.602 | 0.706 | 173 |
| Tianjin Capital Environmental | 0.445 | 0.511 | 0.503 | 0.561 | 0.634 | 0.706 | 173 |
| Tsingtao Brewery | 0.476 | 0.527 | 0.548 | 0.554 | 0.629 | 0.723 | 168 |
| Yanzhou Coal Mining | 0.509 | 0.489 | 0.532 | 0.572 | 0.622 | 0.695 | 173 |

**Mittelwert je Horizont:**

| 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre |
|---|---|---|---|---|---|
| 0.482 | 0.514 | 0.547 | 0.553 | 0.62 | 0.711 |

**Eichler (Table 1):**

| 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre |
|---|---|---|---|---|---|
| 0.476 | 0.489 | 0.520 | 0.518 | 0.603 | 0.666 |

---

## Hinweise

- Hisense Kelon (H): H-Aktie von Juni 2005 bis Januar 2009 ausgesetzt. Kaum Prognosen bei kurzen Horizonten im Eichler-Zeitraum.
- Luoyang Glass: sehr wenige Handelswochen im Eichler-Zeitraum, daher geringe Prognoseanzahl.
- Northeast Electric Development: AKShare-Datenfehler, kein A-Kurs geladen. 17 statt 18 Paare.
- LHS: konsekutive echte Stichtage aus der D-Reihe. Kein Nearest-Neighbor auf cny_w.
- Filter: Prognosen nach Zieldatum t+k, nicht nach Forecast-Datum t.

Datengrundlage: 17 Paare, Fassung A, Schätzfenster 52 Wochen, Mindestbeobachtungen 20.
