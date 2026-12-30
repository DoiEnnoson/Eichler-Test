# Kontrolle gegen Eichler Table 1

Fassung A (Eichler-Methode, Look-ahead erlaubt). Eichlers Zeitraum: Zielkurse bis 2009-04-01.

DoC = Anteil korrekt vorhergesagter Richtungen.
DoC_nonzero = wie DoC, ohne Wochen mit CNY-Stillstand (|LHS| < 0,01 Prozent).

## Vergleich mit Eichlers Table 1

| Horizont | Eichler | Unser Mittel | Gepoolte DoC | Nur Konstante | n | n Dollarbindung | Abw. (pp) |
|---|---|---|---|---|---|---|---|
| 1 Monat | 0.476 | 0.432 | 0.434 | 0.393 | 6258 | 3294 | -4.4 |
| 2 Monate | 0.489 | 0.441 | 0.442 | 0.438 | 6193 | 3383 | -4.8 |
| 6 Monate | 0.520 | 0.481 | 0.482 | 0.476 | 5938 | 3067 | -3.9 |
| 1 Jahr | 0.518 | 0.521 | 0.522 | 0.51 | 5561 | 2666 | 0.3 |
| 2 Jahre | 0.603 | 0.541 | 0.541 | 0.552 | 4822 | 1924 | -6.2 ! |
| 5 Jahre | 0.666 | 0.708 | 0.707 | 0.709 | 2553 | 243 | 4.2 |

**Ergebnis: Mindestens ein Horizont weicht mehr als 5 Prozentpunkte ab (markiert mit !).**

Prüfkaskade: (1) Close statt Adj Close? (2) Stichtag stimmt? (3) Erste Differenzen? (4) CNY/USD-Reihe korrekt?

## Trefferquote je Paar und Horizont

| Paar | 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre |
|---|---|---|---|---|---|---|
| Angang Steel | 0.470 | 0.439 | 0.477 | 0.551 | 0.532 | 0.707 |
| Beiren Printing Machines | 0.406 | 0.458 | 0.489 | 0.541 | 0.547 | 0.710 |
| China Eastern Airlines | 0.406 | 0.456 | 0.499 | 0.521 | 0.538 | 0.707 |
| Dongfang Electric | 0.460 | 0.452 | 0.486 | 0.526 | 0.532 | 0.712 |
| Guangzhou Pharmaceutical | 0.441 | 0.402 | 0.488 | 0.508 | 0.548 | 0.726 |
| Guangzhou Shipyard International | 0.428 | 0.445 | 0.487 | 0.516 | 0.527 | 0.694 |
| Hisense Kelon | 0.368 | 0.411 | 0.490 | 0.485 | 0.568 | 0.694 |
| Jiangsu Expressway | 0.422 | 0.445 | 0.481 | 0.549 | 0.541 | 0.736 |
| Luoyang Glass | 0.410 | 0.428 | 0.435 | 0.514 | 0.560 | 0.720 |
| Maanshan Iron & Steel | 0.461 | 0.448 | 0.460 | 0.496 | 0.530 | 0.707 |
| Nanjing Panda Electronic | 0.429 | 0.420 | 0.455 | 0.519 | 0.520 | 0.701 |
| Shandong Xinhua Pharmaceutical | 0.436 | 0.477 | 0.507 | 0.526 | 0.512 | 0.707 |
| Sinopec Shanghai Petrochemicals | 0.459 | 0.418 | 0.520 | 0.517 | 0.561 | 0.699 |
| Sinopec Yizheng Chemical Fibre | 0.438 | 0.455 | 0.484 | 0.542 | 0.536 | 0.707 |
| Tianjin Capital Environmental | 0.438 | 0.460 | 0.468 | 0.524 | 0.560 | 0.701 |
| Tsingtao Brewery | 0.426 | 0.443 | 0.472 | 0.496 | 0.536 | 0.713 |
| Yanzhou Coal Mining | 0.446 | 0.435 | 0.481 | 0.533 | 0.557 | 0.688 |

**Mittelwert je Horizont (unsere Berechnung):**

| 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre |
|---|---|---|---|---|---|
| 0.432 | 0.441 | 0.481 | 0.521 | 0.541 | 0.708 |

**Eichler (Table 1):**

| 1 Monat | 2 Monate | 6 Monate | 1 Jahr | 2 Jahre | 5 Jahre |
|---|---|---|---|---|---|
| 0.476 | 0.489 | 0.520 | 0.518 | 0.603 | 0.666 |

---

Datengrundlage: 17 Paare, Fassung A, Schätzfenster 52 Wochen, Mindestbeobachtungen 20.
