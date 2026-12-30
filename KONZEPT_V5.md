---
titel: Konzept für den Eichler-Nachbau auf GitHub
version: 5
datum: 2026-12-30
status: Entwurf — wartet auf Freigabe
---

# Konzept: Eichler-Nachbau auf GitHub

## Was dieses Dokument beschreibt

Dieses Konzept legt fest, wie Stefan Eichlers Studie von 2011 als GitHub-Repo nachgebaut und bis heute fortgeführt wird. Grundlage ist die Studie "Exchange rate expectations and the pricing of Chinese cross-listed stocks" (Journal of Banking & Finance 35, S. 443–455) sowie das Exzerpt `261224_EXZ_Eichler-Exchange-Rate-Cross-Listed_V5.md`.

Das Konzept arbeitet Punkt 1 des Projekts vollständig aus: Eichlers Methode nachbauen, bis heute ziehen, Ergebnisse auf einer GitHub Page zeigen. Punkt 2 (Aktienkorb-Experimente) steht am Ende als Ausblick.

Haltepunkte sind im Text markiert. An jedem Haltepunkt wartet das Projekt auf Hados Freigabe.

---

## Schritt 1: Aktienliste

### 1a Geprüfte Paare

Alle 18 Paare wurden gegen Yahoo Finance und AKShare getestet (Datumsreichweite, Firmennamen, Lücken). Die Prüfung bestätigt: H-Share und A-Share jedes Paares gehören zur selben Gesellschaft — der Firmenname ist auf beiden Seiten identisch.

**Datenstand der Prüfung: 30. Dezember 2026.**

Die Tabelle zeigt den aktuellen Firmennamen laut Yahoo Finance sowie Besonderheiten. Eichlers Originalname steht in Klammern, wenn die Firma heute anders heißt.

| Nr | Firma laut Eichler | H-Ticker | A-Ticker | Daten H ab | Daten A ab | Daten bis | Bemerkung |
|---|---|---|---|---|---|---|---|
| 1 | Angang Steel | 0347.HK | 000898.SZ | 2000-01-04 | 2000-01-03 | aktiv | — |
| 2 | Beiren Printing Machines | 0187.HK | 600860.SS | 2000-01-04 | 2000-01-03 | aktiv | Heute: Beijing Jingcheng Machinery Electric — Umbenennung. Für die Rechnung egal, A und H sind dieselbe Firma. |
| 3 | China Eastern Airlines | 0670.HK | 600115.SS | 2000-01-04 | 2000-01-03 | aktiv | — |
| 4 | Dongfang Electric | 1072.HK | 600875.SS | 2000-01-04 | 2000-01-03 | aktiv | — |
| 5 | Guangzhou Pharmaceutical | 0874.HK | 600332.SS | 2000-01-04 | 2001-02-06 | aktiv | Heute: Guangzhou Baiyunshan Pharmaceutical — Umbenennung; A-Share-Daten beginnen 7 Monate nach Stichtag Juli 2000 |
| 6 | Guangzhou Shipyard International | 0317.HK | 600685.SS | 2000-01-04 | 2000-01-03 | aktiv | Heute: CSSC Offshore & Marine Engineering — Umbenennung nach Übernahme durch Staatswerft CSSC |
| 7 | Hisense Kelon | 0921.HK | 000921.SZ | 2000-01-04 | 2000-01-03 | aktiv | Heute: Hisense Home Appliances Group — Umbenennung |
| 8 | Jiangsu Expressway | 0177.HK | 600377.SS | 2000-01-04 | 2001-01-16 | aktiv | A-Share-Daten beginnen 6 Monate nach Stichtag Juli 2000 |
| 9 | Luoyang Glass | 1108.HK | 600876.SS | 2000-01-04 | 2000-01-03 | aktiv | Heute: Triumph New Energy — Umbenennung. Vollständig einbeziehen; Umbenenndatum in config/pairs.csv eintragen. Für die Rechnung egal, A und H sind dieselbe Firma. |
| 10 | Maanshan Iron & Steel | 0323.HK | 600808.SS | 2000-01-04 | 2000-01-03 | aktiv | — |
| 11 | Nanjing Panda Electronic | 0553.HK | 600775.SS | 2000-01-04 | 2000-01-03 | aktiv | — |
| 12 | Shandong Xinhua Pharmaceutical | 0719.HK | 000756.SZ | 2000-01-04 | 2000-01-03 | aktiv | — |
| 13 | Sinopec Shanghai Petrochemicals | 0338.HK | 600688.SS | 2000-01-04 | 2000-01-03 | aktiv | — |
| 14 | Sinopec Yizheng Chemical Fibre | 1033.HK | 600871.SS | 2000-01-04 | 2000-01-03 | aktiv | Heute: Sinopec Oilfield Service — vollständiger Geschäftsbereich-Wechsel von Chemiefasern zu Ölfelddienstleistungen. Vollständig einbeziehen; Umbenenndatum in config/pairs.csv eintragen. Signal-Interpretation ab dem Umbenenndatum eingeschränkt. |
| 15 | Tianjin Capital Environmental | 1065.HK | 600874.SS | 2000-01-04 | 2000-01-03 | aktiv | — |
| 16 | Tsingtao Brewery | 0168.HK | 600600.SS | 2000-01-04 | 2000-01-03 | aktiv | — |
| 17 | Yanzhou Coal Mining | 1171.HK | 600188.SS | 2000-01-04 | 2000-01-03 | aktiv | Heute: Yankuang Energy Group — Umbenennung, kein Geschäftsbereich-Wechsel |
| 18 | Northeast Electric Development | 0042.HK | 000585.SZ (AKShare) | 2000-01-04 | 2000-01-03 | 2022-05-23 | A-Share delisted 2022; A-Share-Daten über AKShare bis letzten Handelstag. Historisches Paar, vollständig einbeziehen. |

**Ausgefallen (kein vollständiges Paar möglich):**

| Firma | H-Ticker | A-Ticker | Bemerkung |
|---|---|---|---|
| Jingwei Textile Machines | 0350.HK — nicht gefunden | 000666.SZ (AKShare bis 2023-08-31) | H-Share-Daten fehlen vollständig. Kein Paar möglich. |
| Shenji Group Kumato | 0300.HK — seit Juli 2024 neues Unternehmen | 600806.SS (AKShare bis 2018-07-11) | Beide Seiten erloschen. Kein Paar möglich. |

**Daten-Lücken:** A-Share-Reihen zeigen durchschnittlich 44 Lücken von mehr als 7 Tagen je Reihe über 26 Jahre. Das entspricht dem chinesischen Feiertagskalender (Chinesisches Neujahrsfest ca. 7–10 Handelstage, Nationalfeiertags-Woche ca. 7 Handelstage). H-Share-Reihen zeigen keine vergleichbaren Lücken. Die Behandlung dieser Lücken ist in Schritt 3 geregelt.

### 1b Prüfvorgehen bei Ersteinrichtung und laufend

**Ersteinrichtung:** Jeder Ticker wird einmalig manuell gegen die HKEx-Suche (hkex.com.hk) und die SSE-/SZSE-Suche abgeglichen, um Umfirmierungen und Umbenenndaten zu dokumentieren. Das Ergebnis landet in `config/pairs.csv` mit den Feldern: Firma (Eichler-Name), H-Ticker, A-Ticker, Datenbeginn H, Datenbeginn A, Status (aktiv/historisch), Umbenenndatum falls vorhanden, Bemerkung.

**Laufend:** Das Download-Skript prüft nach jedem Lauf, ob der letzte verfügbare Datenpunkt maximal 5 Handelstage zurückliegt. Liegt er länger zurück, wird das Paar als "Ausfall" in `status.log` eingetragen und auf der Page sichtbar markiert.

**Delistings:** Ein delisted Paar wird nicht aus der Datenbank entfernt. Es bleibt bis zum letzten verfügbaren Handelstag im System. Prognosen, die über das Delisting-Datum hinausgehen, werden als unvollständig markiert und fließen nicht in die DoC-Statistik ein. Das ermöglicht eine vollständige Auswertung des historischen Zeitraums.

### 1c ADRs

ADRs werden weggelassen. Begründung siehe V1, unverändert.

---

**Haltepunkt 1: Aktienliste**

Hado bestätigt die 18 Paare und die zwei ausgefallenen Firmen. Erst nach Bestätigung geht es weiter.

---

## Schritt 2: Kurse beschaffen

### 2a H-Share-Kurse (Hongkong)

**Quelle:** Yahoo Finance via `yfinance`. Codes mit führender Null (`0347.HK`). Ohne führende Null liefert Yahoo Finance für viele HK-Papiere leere Ergebnisse.

**Datumsreichweite:** ab Januar 2000 für alle 18 H-Shares bestätigt.

**Preisspalte:** `auto_adjust=False` beim Download, dann ausschließlich die Spalte `Close`. Diese Spalte enthält die tatsächlichen Marktschlusskurse in HKD — split-bereinigt, aber nicht dividendenbereinigt. Die Spalte `Adj Close` (dividendenbereinigt) bleibt ungenutzt.

**Was "split-bereinigt" bedeutet:** Yahoo Finance passt historische Preise nachträglich an, wenn ein Aktiensplit stattfindet, damit die Zeitreihe stetig bleibt. Das ist für das Eichler-Modell unerwünscht: Ein Split halbiert den Kurs real, und wenn A-Share und H-Share nicht am selben Tag splitten, zeigt die Differenz für eine Periode einen falschen Sprung. Wie damit umzugehen ist, steht in Schritt 3c.

**Ausweichquelle:** Stooq (stooq.com) — keine Registrierung, direkter CSV-Download. Nutzung nur wenn Yahoo Finance ausfällt.

### 2b A-Share-Kurse (Festland)

**Primärquelle:** Yahoo Finance, analog zu H-Shares (`.SS` für Shanghai, `.SZ` für Shenzhen), `auto_adjust=False`, Spalte `Close`.

**Ausweichquelle für delistete A-Shares:** AKShare via `ak.stock_zh_a_hist_em(symbol=..., adjust="")`. Liefert unangepasste Schlusskurse in CNY. Benötigt `pip install akshare`. Getestet für 000585, 000666, 600806 — alle drei liefern Daten bis zum letzten Handelstag.

### 2c Wechselkurse

**CNY/USD:** FRED-Datenbank der US-Notenbank, Reihe `DEXCHUS`. Abruf ohne API-Key direkt per CSV-URL:
```
https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXCHUS
```
Reicht bis 1981 zurück, deckt den gesamten Projektzeitraum ab. FRED ist die primäre Quelle für CNY/USD. Das CPR_SIGNAL-Repo dient nur zum Abgleich und als Datenquelle für die letzten verfügbaren Tage auf der Page, wenn FRED einen Lag hat.

**HKD/USD:** FRED, Reihe `DEXHKUS`, gleicher Abrufweg:
```
https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXHKUS
```
Eichler behandelt den HKD/USD-Kurs als nahezu konstant (PDF S. 445). Für den Nachbau wird der echte Tageskurs verwendet. Die Schwankung im Currency-Board-Band (7,75 bis 7,85) ist zwar gering, der echte Kurs ist aber der sauberere Ansatz, und FRED liefert ihn kostenfrei.

**CPR (PBoC-Fixing):** CPR_SIGNAL-Repo, `data/cpr.csv`. Nur auf der GitHub Page als Vergleichsgröße gezeigt, fließt nicht in die Eichler-Berechnung ein.

**Fehlende FRED-Werte:** An US-amerikanischen Feiertagen fehlt in FRED ein Tageswert. Fehlt der FRED-Wert am Stichtag (Mittwoch), wird der letzte verfügbare FRED-Wert derselben Woche verwendet. Gibt es in der gesamten Woche keinen FRED-Wert, entfällt die Woche.

---

**Haltepunkt 2: Datenbericht**

Nach dem Laden aller Kurse und vor der Berechnung gibt das Skript einen Bericht je Paar aus:

- Erkannte Splits mit Datum und Faktor je Seite (A und H getrennt)
- Wochen, in denen sich (1+D) gegenüber der Vorwoche um mehr als 15 Prozent ändert
- Handelspausen länger als 14 Tage auf A- oder H-Seite

Hado prüft den Bericht und gibt frei. Erst danach startet die Berechnung in Schritt 3.

---

## Schritt 3: Berechnung nach Eichler

### 3a Abschlag berechnen

Für jedes Paar i und jeden Handelstag t (Stichtag: Mittwoch, Begründung in 3b):

```
D(i,t) = [P_H(i,t) / HKD_USD(t)] / [P_A(i,t) / CNY_USD(t)] − 1
```

Dabei ist `HKD_USD(t)` der FRED-Tageskurs und `CNY_USD(t)` der FRED-Tageskurs für CNY je USD. `P_H` in HKD, `P_A` in CNY. Ergebnis dimensionslos.

### 3b Wochenstichtag und Handelstage (aktualisiert 30.12.2026)

Ein Kurstag zählt nur, wenn an diesem Tag sowohl A-Share als auch H-Share mit Volume > 0 gehandelt wurden. Yahoo Finance trägt an Handelspausen den zuletzt bekannten Schlusskurs ein, ohne dass Handel stattgefunden hat. Diese Tage werden vor der Berechnung gefiltert.

Stichtag ist der Mittwoch. Fallback: letzter gültiger Tag der Woche (mit Volume > 0 auf beiden Seiten). Gibt es in einer Woche keinen solchen gemeinsamen Handelstag, existiert diese Woche nicht. Keine Auffüllung, keine Interpolation.

Die Veränderung des Abschlags ΔD(i,t) = D(i,t) − D(i,t−1) wird zum letzten vorhandenen Wochenwert gerechnet, unabhängig davon, ob Wochen dazwischen fehlen. Eine fehlende Woche bricht die Sequenz nicht.

Der Horizont k zählt in Kalenderwochen ab dem Stichtag. Fehlt am Zieltag der Wechselkurs, gilt der letzte verfügbare FRED-Wert davor (ffill max 5 Handelstage).

Der Bericht gibt je Paar aus: wie viele Tage wegen Volume = 0 entfernt wurden und die längste Handelspause. Wird bei keinem Paar etwas entfernt, wird das explizit vermerkt.

### 3c Splits (aktualisiert 30.12.2026)

Die Hauptberechnung verwendet Yahoo `Close` ohne Rückrechnung. Splits, die auf beiden Seiten (A und H) in derselben Woche stattfinden, kürzen sich im Abschlag heraus. Kein Eingriff nötig.

**Asymmetrische Splits** (nur auf einer Seite oder an verschiedenen Tagen) verschieben die Höhe des Abschlags für alle Wochen danach. Sie werden im Datenbericht aufgelistet. Für die Grafik werden die Kurse der betroffenen Seite vor dem Splitdatum mit dem Faktor multipliziert, damit die Kurve stetig bleibt.

Yahoo Finance kann Splits übersehen, insbesondere Gratisaktienausgaben aus der chinesischen Aktienreform von 2006. Bekannter Prüffall: Sinopec Yizheng Chemical Fibre (A-Share 600871.SS), August 2013. Eine Woche mit übersehener Korrektur fällt automatisch aus der Rechnung (Sprung > 15 Prozent in (1+D)).

**Split-Test (AKShare):** Der Vergleich Yahoo vs. AKShare (unangepasste Kurse) steht noch aus — AKShare war zum Zeitpunkt des ersten Laufs rate-limited. Der Test kommt in einem eigenen Schritt.

Das Skript listet nach dem Laden alle asymmetrischen Splits je Paar auf.

### 3d Impliziter Erwartungskurs

```
S_exp(i,t) = S_t / (1 + D(i,t))
```

Dieser Wert wird auf der GitHub Page je Aktie und als Mittelwert gezeigt — als Momentaufnahme, keine Prognose. Der Niveauwert ist nicht als absoluter Wechselkurs zu interpretieren (Exzerpt, Claudes Analyse).

### 3e Prognosegleichung

Eichlers Modell testet, ob die wöchentliche Änderung des Abschlags die Änderung der Wechselkursbewegung auf k Perioden voraussagt (Exzerpt, Section 4; PDF S. 446):

```
[S_{t+k} - S_t]/S_t − [S_{t-1+k} - S_{t-1}]/S_{t-1}
    = a_i^k + b_i^k × [D(i,t) − D(i,t-1)] + u(i,t,k)
```

**Rollendes Schätzfenster:** 52 Wochen. **Sechs Horizonte:** 4, 8, 26, 52, 104, 260 Wochen (1 Monat bis 5 Jahre).

### 3f Look-ahead — zwei Fassungen

**Fassen A: Wie Eichler (rückwärtsgewandt)**

Die rollende OLS bei Horizont k zum Zeitpunkt t schätzt die Koeffizienten a und b aus den 52 Wochen τ ∈ [t−52, t−1]. Die abhängige Variable für jede Trainingswoche τ ist der realisierte Wechselkurs bei τ+k. Für die letzte Trainingswoche τ = t−1 liegt der Zielkurs bei t−1+k — das ist für Horizonte ab 2 Wochen in der Zukunft. Die Koeffizienten für die Prognose bei t sind also mit Wechselkursdaten geschätzt, die am Tag t noch unbekannt waren.

Das ist kein Fehler in Eichlers Methodik für eine rückwärtsgewandte Studie: Er fragt, ob das Signal historisch informativ war. Für den Nachbau ist Version A daher korrekt.

**Fassung B: Ehrlich real-time**

Für eine Prognose, die zum Zeitpunkt t tatsächlich hätte abgegeben werden können, darf der Zielkurs S_{τ+k} für keine Trainingswoche τ in der Zukunft liegen. Das bedeutet: τ+k ≤ t, also τ ≤ t−k. Das Schätzfenster endet nicht bei t, sondern bei t−k. Es umfasst die 52 Wochen [t−k−51, t−k].

Für den 5-Jahreshorizont (k=260): Die Koeffizienten werden aus Daten geschätzt, die mindestens 5 Jahre zurückliegen. Die erste mögliche Prognose entsteht erst nach 52+260 = 312 Wochen (ca. 6 Jahre) ab Datenbeginn.

**Zeitraumzuordnung:** Prognosen werden nach dem Datum des Zielkurses (t+k) eingeteilt, nicht nach dem Prognosedatum (t). Eine Prognose, die 2010 abgegeben wurde und einen 5-Jahres-Zielkurs für 2015 hatte, erscheint in der Auswertung unter "Zielkurs 2015". Das ermöglicht den direkten Vergleich von Fassung A und B: Beide Fassungen treffen für denselben Zielkurs unterschiedliche Prognosen.

Das Repo berechnet beide Fassungen und weist sie getrennt aus. Auf der GitHub Page wird Fassung B als "Echtzeitprognose" präsentiert, Fassung A als "Eichler-Methode (Replikation)".

### 3g Dollarbindung und fehlende Kursbewegung

Vor dem Float-Start am 21. Juli 2005 sowie in der Phase von 2008 bis 2010 war der Yuan de facto an den US-Dollar gebunden. In diesen Perioden änderte sich der CNY/USD-Kurs über viele Wochen nicht. Die linke Seite von Gleichung (5) ist dann genau null: weder positiv noch negativ. Eine Prognose kann keine richtige Richtung treffen, weil es keine gibt.

Wochen ohne Kursänderung werden deshalb nicht als Treffer oder Fehlschläge gezählt, sondern gesondert ausgewiesen. Als "ohne Kursänderung" gilt eine Woche, wenn der Absolutwert der linken Seite von Gleichung (5) kleiner als 0,01 Prozent ist. Der Anteil solcher Wochen wird in den Ergebnistabellen je Horizont und Periode als eigene Spalte geführt.

---

## Schritt 4: Kontrolle gegen Eichlers Table 1

Nach Implementierung der Fassung A wird das Ergebnis gegen Eichlers Table 1 geprüft. Die Zielbereiche (Arbeitsauftrag, am Seitenbild geprüft):

| Horizont | Eichler (Mittelwert der 17 Paare) |
|---|---|
| 1 Monat | 0,476 |
| 2 Monate | 0,489 |
| 6 Monate | 0,520 |
| 1 Jahr | 0,518 |
| 2 Jahre | 0,603 |
| 5 Jahre | 0,666 |

(Northeast Electric vorerst ausgeschlossen — AKShare-Daten ausstehend; Vergleich erfolgt mit 17 Paaren.)

**Bestandene Kontrolle:** Das qualitative Muster stimmt (kurz ~50 Prozent, lang ~65 Prozent), und der Mittelwert je Horizont weicht höchstens 5 Prozentpunkte von Eichlers Mittelwert ab.

Die Trefferquote wird zweimal ausgewiesen: einmal über alle Wochen und einmal ohne die Wochen ohne Kursänderung (Abschnitt 3g). Da nicht bekannt ist, wie Eichler diese Wochen behandelt hat, ermöglicht der Vergleich beider Auswertungen eine Einschätzung der Sensitivität.

**Bei Abweichung:** Prüfkaskade in dieser Reihenfolge — (1) Wird die Spalte `Close` und nicht `Adj Close` verwendet? (2) Stimmt der Wochenstichtag auf beiden Seiten überein? (3) Werden erste Differenzen auf beiden Seiten der Gleichung gebildet? (4) Stimmt die CNY/USD-Reihe mit dem Float-Beginn am 21. Juli 2005 überein? Erst wenn alle vier Punkte bestätigt sind, wird die Abweichung als offene Frage an Hado gemeldet.

---

**Haltepunkt 3: Nachbau-Kontrolle**

Hado vergleicht die DoC-Tabellen mit Eichlers Table 1 und gibt frei.

---

## Schritt 5: Bis heute ziehen

Nach bestandener Kontrolle wird dieselbe rollierende Regression auf den gesamten Zeitraum bis heute ausgedehnt. Drei Perioden, eingeteilt nach Zielkursdatum:

1. Eichlers Testzeitraum: Zielkurse zwischen Mitte 2006 und Februar 2009
2. Post-Eichler bis Stock Connect: Zielkurse März 2009 bis 16. November 2014
3. Seit Stock Connect: Zielkurse ab 17. November 2014

**Vergleichsmaßstäbe:**

Alle Vergleiche beziehen sich auf dieselbe Größe: die linke Seite von Gleichung (5), also die Änderung der Abwertungsrate über k Perioden.

Wichtigster Maßstab ist Gleichung (5) ohne Abschlag — nur die Konstante a, kein b-Term. Dieser Maßstab zeigt, wie viel der Mittelwert der abhängigen Variablen allein erklärt. Was das Eichler-Modell darüber hinaus leistet, kommt ausschließlich vom Abschlagsignal.

Zwei weitere Maßstäbe:

- **Random Walk:** keine Richtungsprognose, DoC = 0,5.
- **"Kurs läuft weiter wie im letzten Jahr"** (Momentum): hat eine Richtung und damit eine Trefferquote.

Für alle vier Modelle (Eichler, Nur-Konstante, Momentum, Random Walk) werden DoC und RMSE ausgewiesen. "Kurs bleibt gleich" hat keine DoC, fließt aber in den RMSE ein.

---

**Haltepunkt 4: Ergebnisse vor Page-Bau**

Hado sieht die DoC-Tabellen für alle drei Perioden und entscheidet, was auf der Page gezeigt wird.

---

## Schritt 6: Repo-Struktur

**Repo-Name:** `Eichler-Test`, zunächst privat. Öffentlich wird es erst mit der GitHub Page.

**Rohkurse:** Werden nicht ins öffentliche Repo eingecheckt. Der GitHub Action lädt sie bei jedem Lauf neu herunter — das funktioniert im Dauerbetrieb ohne weiteres Setup. Für ein schnelleres erstmaliges Aufsetzen ohne vollständigen Neu-Download gibt es zwei Optionen: (a) privates Repo `eichler-raw-data` als dauerhafter Cache; (b) lokaler Mac-Ordner, aus dem das Skript liest, bevor es den Download startet. **Entscheidung offen.**

**Ordnerstruktur:**

```
Eichler-Test/
├── config/
│   └── pairs.csv           # Aktienpaare: Firma, Ticker, Status, Datenbeginn, Bemerkung
├── data/
│   ├── raw/                # gitignored — heruntergeladene Rohkurse
│   └── processed/
│       ├── discounts.csv   # Wöchentliche Abschläge je Paar
│       ├── signal.csv      # Mittelwert-Signal
│       ├── doc_stats_A.csv # DoC-Statistiken Fassung A (Eichler)
│       ├── doc_stats_B.csv # DoC-Statistiken Fassung B (Echtzeit)
│       └── splits.log      # Erkannte Split-Ereignisse je Paar
├── scripts/
│   ├── 01_fetch.py         # Kurse laden (Yahoo Finance + FRED + AKShare)
│   ├── 02_discounts.py     # Abschläge berechnen, Splits erkennen
│   ├── 03_rolling_ols.py   # Rollierende Regression + DoC, Fassungen A und B
│   └── 04_page.py          # GitHub-Page-Daten aktualisieren
├── docs/
│   └── index.html          # GitHub Pages
├── .github/
│   └── workflows/
│       └── update.yml      # Täglicher Lauf nach HK-Börsenschluss (ca. 23 Uhr UTC)
└── KONZEPT_V5.md
```

**Fehlererkennung:** Nach jedem Lauf schreibt das Skript eine `status.log` mit Datumsstempel, Anzahl geladener Paare und Liste der Ausfall-Paare. Die Page zeigt diesen Status sichtbar.

---

## Schritt 7: GitHub Page

**Aufbau:** Statische HTML-Seite, aus den berechneten Daten generiert.

**Inhalt:**

1. Aktienliste mit Ticker, letztem Datenpunkt, Status (aktiv/historisch) und etwaigen Umbenenndaten.
2. Abschlag je Aktie und als Mittelwert — tagesaktuell. Zeitreihe der letzten 52 Wochen.
3. Impliziter Erwartungskurs S_exp je Paar und Mittelwert, daneben CNY/USD-Spot (FRED) und CPR (CPR_SIGNAL). Kontext, keine Prognose.
4. Trefferquoten: DoC-Statistiken für Fassung A und B, für alle drei Zeitabschnitte, nach Horizont. Farbige Markierung: grün wenn statistisch signifikant über 0,5; grau wenn nicht signifikant; rot wenn signifikant darunter.
5. Vergleich mit Eichlers Table 1: Wo liegen die aktuellen Fassung-A-Werte relativ zu den Originalspannen?

**Was nicht gezeigt wird:** Keine Prognose-Linie als verschobener CNY-Kurs. Eichlers Modell sagt die Änderung der Abwertungsrate voraus, nicht den absoluten Kurs. Die Fassung B zeigt für den aktuellen Zeitpunkt lediglich die Richtungsprognose: erwartet das Modell steigende oder sinkende Abwertungsrate?

---

## Schritt 8: Ausblick auf die Experimente

Wenn der Nachbau abgeschlossen ist, folgt Punkt 2: alle A/H-Paare aufnehmen, die an HKEx und SSE/SZSE gleichzeitig notieren.

Eichlers Modell gibt in seiner jetzigen Form eine Richtungsprognose für die Änderung der Abwertungsrate, nicht dafür, ob der Yuan in einem Jahr stärker oder schwächer ist. Um letzteres zu sagen, bräuchte man entweder das Niveau des Abschlags als Signal (das funktioniert laut Exzerpt, Claudes Analyse, nicht zuverlässig) oder eine andere Transformation der Gleichung. Um letzteres zu sagen, ist die gesuchte Größe die Kursveränderung selbst: (S[t+k]−S[t])/S[t]. Sie unterscheidet sich von der linken Seite von Gleichung (5), die eine Differenz zweier solcher Veränderungen ist. Eine mögliche Erweiterung: (S[t+k]−S[t])/S[t] direkt als abhängige Variable nehmen und sowohl die Höhe als auch die Veränderung des Abschlags als Signale testen. Ob das empirisch trägt, ist eine offene Frage, die in Punkt 2 getestet werden kann.

Das Problem des Overfittings bei vielen Paaren: Jedes neue Paar erhöht die Wahrscheinlichkeit von Zufallstreffern. Gegenmaßnahme: Paare, die außerhalb des Eichler-Subsamples liegen, werden in einer getrennten Experimentdatenbank geführt. Ihre Ergebnisse fließen nicht in die Haupt-DoC-Tabelle ein, bis ein unabhängiger Validierungszeitraum bestätigt.

---

## Entscheidungen für Hado

Folgende Punkte sind noch offen:

1. **Rohkurse-Cache:** Privates Repo `eichler-raw-data` oder lokaler Mac-Ordner — damit der GitHub Action beim erstmaligen Setup nicht den gesamten Datensatz neu lädt. Für den laufenden Betrieb ist kein Cache nötig.
