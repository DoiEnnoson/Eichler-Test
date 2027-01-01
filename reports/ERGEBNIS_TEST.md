# Ergebnis des Tests

Stand: 1. Januar 2027

**BESTANDEN** — Erweitert, ab 2022: 77,8 Prozent Treffer. Vergleich 1 (immer gleich): 56,7 Prozent. Vergleich 2 (läuft weiter): 54,7 Prozent.

## Signaltest je Gruppe und Zeitraum

| Zeitraum | Gruppe | Wochen | Firmen | Treffer | Korrelation | immer gleich | läuft weiter |
|---|---|---|---|---|---|---|---|
| 2016 bis Mitte 2017 | Eichler Original | 76 | 13–17 | 82,9 % | 0,83 | 56,6 % | 43,4 % |
| 2016 bis Mitte 2017 | Erweitert | 76 | 59–66 | 76,3 % | 0,66 | 56,6 % | 43,4 % |
| Mitte 2017 bis Ende 2021 | Eichler Original | 230 | 13–17 | 25,2 % | −0,42 | 60,0 % | 40,9 % |
| Mitte 2017 bis Ende 2021 | Erweitert | 230 | 62–107 | 33,0 % | −0,46 | 60,0 % | 40,9 % |
| ab 2022 | Eichler Original | 203 | 17 | 83,3 % | 0,84 | 56,7 % | 54,7 % |
| ab 2022 | Erweitert | 203 | 107–131 | 77,8 % | 0,74 | 56,7 % | 54,7 % |

## Reihenfolge der Commits

| Datei | Commit | Inhalt |
|---|---|---|
| KONZEPT_Erweiterung.md V5 | 8a077ea | Rechenregeln festgelegt, vor dem Test |
| scripts/07_test_signal.py | eab0755 | Testprogramm geprüft, vor dem Test |

Das Testprogramm wurde erst nach dem Konzept ins Repo aufgenommen. Der Lauf auf Erweitert folgte nach dem Commit des Programms.

## Hinweis zur Aussagekraft

Ab 2022 gibt es nur etwa vier voneinander unabhängige Jahresprognosen, weil sich die Wochenwerte überlappen. Ein bestandener Test heisst deshalb: nicht widerlegt. Ein Beweis ist er nicht.

## Eichlers Formel für die Gruppe Erweitert

Gepoolte Trefferquoten (DoC) für alle 190 Firmen der Gruppe Erweitert. Fassung A: Schätzfenster mit Look-ahead. Fassung B: Schätzfenster ohne Look-ahead. Mit = mit Abschlags-Signal. Ohne = nur Konstante.

### Periode I: März 2009 bis November 2014

| Horizont | A mit | A ohne | B mit | B ohne | n (A) |
|---|---|---|---|---|---|
| 1 Monat | 48,8 % | 45,5 % | 49,8 % | 43,7 % | 13 454 |
| 2 Monate | 47,5 % | 48,4 % | 46,5 % | 42,5 % | 13 303 |
| 6 Monate | 49,4 % | 48,6 % | 46,3 % | 45,0 % | 12 676 |
| 1 Jahr | 53,0 % | 52,1 % | 45,8 % | 46,2 % | 11 677 |
| 2 Jahre | 51,0 % | 53,9 % | 47,9 % | 50,1 % | 9 551 |
| 5 Jahre | 54,0 % | 52,2 % | 45,6 % | 42,2 % | 4 417 |

### Periode II: November 2014 bis Dezember 2026

| Horizont | A mit | A ohne | B mit | B ohne | n (A) |
|---|---|---|---|---|---|
| 1 Monat | 47,8 % | 44,6 % | 50,4 % | 50,0 % | 59 786 |
| 2 Monate | 48,6 % | 48,4 % | 49,1 % | 48,7 % | 59 446 |
| 6 Monate | 49,3 % | 49,9 % | 49,5 % | 51,0 % | 57 973 |
| 1 Jahr | 50,7 % | 51,8 % | 48,8 % | 49,9 % | 56 196 |
| 2 Jahre | 55,8 % | 57,2 % | 48,9 % | 49,3 % | 52 045 |
| 5 Jahre | 52,1 % | 51,7 % | 51,5 % | 51,4 % | 40 146 |

## Ungeklärtes

Keine offenen Punkte.
