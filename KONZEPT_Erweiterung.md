# Konzept: Erweiterung auf alle A/H-Paare

Stand: 1. Januar 2027, freigegeben, V5

## 1. Ziel

Der Nachbau arbeitet mit 17 der 20 H-Aktien-Paare von Eichler. Jetzt kommt die Frage dazu, ob das Ergebnis an seiner Aktienauswahl liegt. Dafür wird dieselbe Rechnung mit allen anderen verfügbaren A/H-Paaren wiederholt.

Damit endet das Post-Mortem. Branchen, Ausrichtung und Baskets werden hier nur vorbereitet, untersucht werden sie im neuen Repo.

| Repo | Frage | Inhalt |
|---|---|---|
| Eichler-Test | Besteht Eichler, und lag es an seinen Aktien? | Nachbau, erweiterter Test, Schaltfläche auf der Website |
| Neues Repo | Wie entwickelt sich der CNY in einem Jahr von heute? | Branchen, Ausrichtung, Baskets, laufende Prognosen |

## 2. Aktiengruppen

- **Eichler Original:** die 17 Paare des Nachbaus.
- **Erweitert:** alle anderen Paare, ohne die 17. So werden zwei getrennte Gruppen verglichen. Diese Gruppe entscheidet den Test.

Die Liste umfasst 212 aktive und 4 beendete Paare. 207 davon haben Wochenwerte. Im Januar 2022 sind 109 Paare der Gruppe Erweitert mindestens ein Jahr alt, mit der Anlaufregel aus Abschnitt 5 etwas weniger. Beendete Paare fehlen, weil Yahoo für sie keine Kurse liefert.

## 3. Liste der Paare

Eine CSV-Datei, eine Zeile je Paar:

| Spalte | Inhalt |
|---|---|
| Name | englischer Firmenname |
| H-Nummer, A-Nummer | Börsennummern in Hongkong und Shanghai oder Shenzhen |
| Startdatum | erster Tag, an dem beide Aktien gehandelt wurden |
| Enddatum | nur bei Paaren, die es nicht mehr gibt |
| Branche | eine der sieben Gruppen aus Abschnitt 4 |
| Auslandsanteil 2021, Auslandsanteil 2025 | Anteil des Auslandsumsatzes in Prozent, laut Geschäftsbericht |
| Ausrichtung | Exportorientiert, Gemischt oder Binnenmarkt, nach dem Wert für 2025 |
| Eigentümer | Staat oder privat |
| Gruppe | Eichler Original oder Erweitert |
| Notiz | fehlende Daten, Namenswechsel, Besonderheiten |

Beendete Paare gehören dazu, soweit Kurse zu finden sind. Sonst bestünde die Liste nur aus Firmen, die überlebt haben.

## 4. Branchen und Ausrichtung

### Branchen

Sieben Gruppen:

1. Finanzen
2. Energie und Rohstoffe
3. Industrie, Bau und Immobilien
4. Verkehr und Versorger
5. Konsum und Autos
6. Gesundheit
7. Technologie und Telekom

Regeln:

- Grundlage ist eine bestehende Brancheneinteilung, die für alle Paare gleich gilt. CC nennt die Quelle.
- Jedes Paar gehört zu genau einer Gruppe.
- Gruppen mit weniger als acht Paaren werden mit einer verwandten zusammengelegt.
- Die Zuordnung steht fest, bevor gerechnet wird, und wird danach nicht mehr geändert.

### Ausrichtung: Export oder Binnenmarkt

Die Ausrichtung ist eine eigene Spalte neben der Branche. So lässt sich beides kombinieren, zum Beispiel Industrie mit viel gegen Industrie mit wenig Auslandsgeschäft.

| Gruppe | Umsatz im Ausland |
|---|---|
| Exportorientiert | ab 30 % |
| Gemischt | 10 bis unter 30 % |
| Binnenmarkt | unter 10 % |

- Die Grenzen sind gesetzt, nicht berechnet. Die genaue Zahl steht in der Liste, damit sie sich später verschieben lassen.
- Auslandsumsatz ist nicht dasselbe wie Export, denn auch Bauprojekte und Minen im Ausland zählen mit. Für den Yuan ist wichtig, ob die Firma Fremdwährung einnimmt.
- Zwei Jahre werden erfasst, weil sich der Anteil stark ändern kann. Fehlt ein Wert, bleibt das Feld leer und die Notiz nennt den Grund. Geschätzt wird nichts.
- Umsatz in Hongkong, Macau und Taiwan wird getrennt vermerkt, wenn der Bericht ihn getrennt ausweist.

Offene Frage für das neue Repo: Nach Eichlers Logik zeigt der Abschlag bei allen Firmen dieselbe Yuan-Erwartung, weil A- und H-Aktie dieselbe Firma sind. Ein Unterschied entsteht nur, wenn Anleger bei Exporteuren stärker auf den Yuan achten.

## 5. Der Test

**These:** Werden H-Aktien gegenüber A-Aktien über zwölf Monate teurer, ist der Yuan ein Jahr später eher stärker.

**Rechnung:**

1. Für jedes Paar die Änderung des Abschlags über zwölf Monate berechnen.
2. Daraus je Woche den einfachen Durchschnitt über alle Paare der Gruppe bilden.
3. Mit der Veränderung des Yuan in den folgenden zwölf Monaten vergleichen.

Die Änderung wird je Paar berechnet und erst dann gemittelt. Sonst springt der Durchschnitt jedes Mal, wenn eine neue Firma dazukommt. Die 17 Eichler-Paare werden zum Vergleich genauso gerechnet, ihre bisherigen Werte können sich dadurch leicht verschieben.

Unverändert gelten die Regeln des Nachbaus: nur Tage mit echten Kursen auf beiden Seiten, nichts auffüllen, Mittwoch als Stichtag oder der letzte gültige Tag der Woche, Splits wie bisher behandelt.

**Zusätzliche Regeln, festgelegt am 1. Januar 2027, vor dem Test:**

- **Anlaufregel:** Die ersten zwölf Wochen (84 Tage) nach dem gemeinsamen Startdatum zählen nicht, weder als heutiger Wert noch als Vergleichswert. Grund: Nach einem Börsenstart in China steigt die A-Aktie oft tagelang bis ans Limit. Der Abschlag ändert sich dann stark, ohne dass es mit dem Yuan zu tun hat. Beispiel: Holly Futures im August 2022. Die Regel gilt für beide Gruppen gleich.
- **Vergleichswert:** Genommen wird der Abschlag genau 52 Wochen vorher. Fehlt er, gilt der letzte Wert aus den vier Wochen davor. Fehlt auch dieser, zählt die Firma in dieser Woche nicht.
- **Änderung:** Abschlag heute minus Abschlag vor einem Jahr, in Prozentpunkten.
- **Mindestzahl:** Eine Woche zählt nur, wenn mindestens zehn Firmen der Gruppe einen Wert haben.
- **Yuan:** Kurs USDCNY von FRED am Mittwoch der Woche und 364 Tage später. Fehlt ein Tag, gilt der letzte Kurs davor, höchstens fünf Tage alt.
- **Richtungstreffer:** Der durchschnittliche Abschlag wird weniger negativ und der Yuan wird danach stärker, oder beides geht in die andere Richtung.
- **Keine Korrekturen von Hand:** Auffällige Kurssprünge bleiben in den Daten. Seit Mitte 2014 wurde kein einseitiger Split gefunden.

Die Datenprüfung war zu diesem Zeitpunkt abgeschlossen. Die Abschläge der Gruppe Erweitert waren dabei sichtbar, wurden aber nicht mit dem Yuan verglichen. Für die Gruppe Eichler Original war das Ergebnis schon bekannt.

**Zeiträume, getrennt ausgewiesen:**

| Zeitraum | Eichler Original, bisher |
|---|---|
| 2016 bis Mitte 2017 | 83 % |
| Mitte 2017 bis Ende 2021 | 27 % |
| ab 2022 | 84 % |

Die Zahlen sind Richtungstreffer.

**Maßstab, festgelegt am 31. Dezember 2026, vor der Rechnung:** Die These besteht, wenn die Gruppe Erweitert ab 2022 beide Bedingungen erfüllt:

- Die Richtung stimmt in mindestens 70 Prozent der Wochen.
- Der Wert liegt über zwei einfachen Regeln ohne Aktien: „immer dieselbe Richtung“ (gezählt wird die bessere der beiden) und „der Yuan läuft weiter wie in den letzten zwölf Monaten“.

Gezählt werden alle Wochen ab Januar 2022, bei denen der Yuan-Kurs zwölf Monate später schon bekannt ist.

**Grenze:** Ab 2022 gibt es nur etwa vier voneinander unabhängige Jahresprognosen, weil sich die Wochenwerte überlappen. Ein bestandener Test heißt deshalb: nicht widerlegt. Ein Beweis ist er nicht.

**Zusätzlich** läuft Eichlers eigene Formel für die Gruppe Erweitert, mit und ohne Aktien, wie im Nachbau. Das liefert die Trefferquoten für die Website. Über die These entscheidet es nicht.

Der Test läuft genau einmal. Das Ergebnis wird aufgeschrieben, auch wenn es schlecht ausfällt.

## 6. Website

| Grafik | Änderung |
|---|---|
| 12-Monats-Signal gegen Yuan | Schaltfläche „Eichler Original / Erweitert“ |
| Abschlag und Yuan seit 2000 | Schaltfläche |
| Trefferquoten seit 2009 | Schaltfläche |
| Nachbau gegen Eichler, 2005 bis 2009 | bleibt, denn seine Zahlen gelten nur für seine Aktien |
| Abschlag je Aktie | Auswahlfeld statt Legende |
| Trefferquote je Aktie | Auswahlfeld |

- Beim Umschalten bleiben die Achsen gleich, damit der Unterschied sichtbar ist.
- Neben der Grafik steht, wie viele Paare gerade eingerechnet sind. Vor allem in den frühen Jahren sind es wenige.
- Die Website bleibt englisch. Die Beschriftung der Grafiken macht Hado.
- Rohkurse von Yahoo kommen nicht ins öffentliche Repo.

## 7. Später, im neuen Repo

Erst wenn der Test abgeschlossen ist, wird mit Branchen und Baskets gearbeitet. Jeder Basket braucht vorher eine Begründung, zum Beispiel:

- Exportorientierte gegen Binnenmarkt-Firmen
- Staatskonzerne gegen Private
- Banken und Versicherer gegen den Rest

Alle ausprobierten Baskets werden notiert, auch die schlechten. Nur so ist erkennbar, ob ein guter Treffer bei der Zahl der Versuche auch durch Zufall zu erwarten war. Dazu kommt die Regel aus der Notiz: keine Prognose, solange der Yuan fest am Dollar hängt.

## 8. Ablauf

| Schritt | Ergebnis | Danach | Status |
|---|---|---|---|
| 1. Liste aller Paare mit Branche, Ausrichtung und Startdatum | CSV-Datei | Anhalten, Prüfung | erledigt |
| 2. Kurse laden und prüfen | Bericht: welche Paare brauchbar sind, welche fehlen | Anhalten, Prüfung | erledigt |
| 3. Test einmal rechnen | Ergebnis der Gruppen je Zeitraum | Anhalten, Prüfung | |
| 4. Schaltfläche und Auswahlfelder | Website | Anhalten, Hado beschriftet | |
| 5. Eichler-Test abschließen | fertiges Repo | neues Repo beginnt | |

## 9. Änderungen

| Version | Datum | Änderung |
|---|---|---|
| V4 | 31.12.2026 | Freigabe, Maßstab von 70 Prozent festgelegt |
| V5 | 01.01.2027 | Anlaufregel von zwölf Wochen, genaue Rechenregeln für den Test, Zahlen zum Datenbestand |
