# Kontrolle gegen Eichler Table 1

Fassung A (Eichler-Methode, Look-ahead erlaubt). Eichlers Zeitraum: 2005-07-21 bis 2009-02-25.

DoC = Anteil korrekt vorhergesagter Richtungen (Vorzeichen).
DoC_nonzero = wie DoC, ohne Wochen mit CNY-Stillstand (|LHS| < 0,01 Prozent).

## Vergleich mit Eichlers Table 1

| Horizont | Eichler | Unser Mittel | Gepoolte DoC | Nur Konstante | n | n Dollarbindung | Abw. (pp) |
|---|---|---|---|---|---|---|---|
| 1 Monat | 0.476 | 0.486 | 0.487 | 0.479 | 1787 | 89 | 1.0 |
| 2 Monate | 0.489 | 0.506 | 0.505 | 0.527 | 1802 | 56 | 1.7 ! |
| 6 Monate | 0.520 | 0.521 | 0.521 | 0.497 | 1794 | 27 | 0.1 |
| 1 Jahr | 0.518 | 0.518 | 0.517 | 0.493 | 1819 | 51 | 0.0 |
| 2 Jahre | 0.603 | 0.619 | 0.615 | 0.617 | 1921 | 65 | 1.6 ! |
| 5 Jahre | 0.666 | 0.716 | 0.716 | 0.72 | 2063 | 185 | 5.0 ! |

**Ergebnis: Mindestens ein Horizont weicht mehr als 1 Prozentpunkt ab (markiert mit !).**

## Trefferquote je Paar und Horizont

| Paar | 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre | n (1M) |
|---|---|---|---|---|---|---|---|
| Angang Steel | 0.516 | 0.472 | 0.484 | 0.516 | 0.593 | 0.720 | 124 |
| Beiren Printing Machines | 0.408 | 0.492 | 0.576 | 0.472 | 0.645 | 0.726 | 125 |
| China Eastern Airlines | 0.410 | 0.519 | 0.519 | 0.491 | 0.612 | 0.720 | 105 |
| Dongfang Electric | 0.526 | 0.530 | 0.517 | 0.547 | 0.612 | 0.726 | 116 |
| Guangzhou Pharmaceutical | 0.549 | 0.463 | 0.549 | 0.516 | 0.595 | 0.710 | 122 |
| Guangzhou Shipyard International | 0.553 | 0.532 | 0.520 | 0.504 | 0.582 | 0.688 | 123 |
| Hisense Kelon | — | — | — | — | 0.698 | 0.704 | 0 |
| Jiangsu Expressway | 0.492 | 0.546 | 0.508 | 0.559 | 0.629 | 0.723 | 118 |
| Luoyang Glass | 0.556 | 0.462 | 0.552 | 0.566 | 0.637 | 0.736 | 9 |
| Maanshan Iron & Steel | 0.545 | 0.508 | 0.471 | 0.496 | 0.575 | 0.712 | 121 |
| Nanjing Panda Electronic | 0.462 | 0.534 | 0.554 | 0.489 | 0.634 | 0.704 | 106 |
| Shandong Xinhua Pharmaceutical | 0.475 | 0.521 | 0.534 | 0.508 | 0.624 | 0.728 | 118 |
| Sinopec Shanghai Petrochemicals | 0.545 | 0.475 | 0.496 | 0.521 | 0.637 | 0.702 | 121 |
| Sinopec Yizheng Chemical Fibre | 0.438 | 0.541 | 0.504 | 0.545 | 0.589 | 0.712 | 121 |
| Tianjin Capital Environmental | 0.405 | 0.484 | 0.512 | 0.512 | 0.633 | 0.720 | 121 |
| Tsingtao Brewery | 0.483 | 0.521 | 0.543 | 0.509 | 0.600 | 0.744 | 116 |
| Yanzhou Coal Mining | 0.479 | 0.451 | 0.529 | 0.545 | 0.625 | 0.696 | 121 |

**Mittelwert je Horizont:**

| 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre |
|---|---|---|---|---|---|
| 0.486 | 0.506 | 0.521 | 0.518 | 0.619 | 0.716 |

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

Datengrundlage: 17 Paare, Fassung A, Schätzfenster 52 Wochen, Mindestbeobachtungen 52.
