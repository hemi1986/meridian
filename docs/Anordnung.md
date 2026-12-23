# Möbel im Raum und Requisiten im Licht

„Unter der Schreibtischlampe liegt ein Buch. Rechts neben dem Buch steht eine Tasse mit Tee.“ Diese beiden Sätze legen die Gruppe fest. [Das kurze Storyboard](../fixtures/nah/Automatik.md) nennt außerdem das Nachtarchiv, eine Fahrt am Einband und den Blick in die Tasse. Für die erste Fassung reichen die drei Einstellungen.

## Vom Text zum Bild

```powershell
.\studio.cmd design fixtures\nah\Automatik.md --id nachtdienst --out .work\ablage --preview-height 432 --json
.\studio.cmd preview .work\ablage\shoot\sets\set --frames 24,72,132 --height 720 --samples 32 --rays 128 --atlas 1024 --shutter 144 --out .work\ablage.png --json
```

Der erste Aufruf läuft auf der CPU. Öffne `.work\ablage\Design.html#surface`. Schalte von der Lichtachse zum Abstand und vergrößere den Ausschnitt. Die Koordinaten beziehen sich auf die Ablage. Das Buch bleibt rechts oder links der Tasse, auch wenn die Kamera gegenübersteht und die Seiten im Bild vertauscht sind. Der zweite Aufruf erzeugt Filmbilder mit der regulären Lichtberechnung. Für den [Softwarebetrieb](Softwarebetrieb.md) steht `--llvmpipe` vor `preview`.

Prüfe bei einer Wiederholung `design.json` und `shoot/stage.json`. Im Beispiel ist die Szene sieben Sekunden lang. Die drei Ziele sind Tischplatte, Buch und Tasse. Der Henkel gehört zur gemessenen Breite der Tasse.

| Feld im Szenenbuch | Was der Agent daran prüft |
| --- | --- |
| `analysis.placement_cues` | Welcher Satz oder welche Regievorgabe hat die Anordnung ausgelöst? Enthält der Eintrag ein `skipped`? |
| `prop_lighting.ledger` | Wo liegt die optische Achse auf Höhe der Oberkante? `on_target` prüft das umschließende Rechteck. |
| `prop_lighting.ledger.axis_hit` | Welches Objekt trifft der Strahl aus der Mitte der Lichtquelle zuerst? `target` bestätigt einen Treffer an den tatsächlichen Dreiecken der Gruppe. |
| `prop_lighting.ledger.probe` | Wie gut ist die Leuchtfläche von der Mitte der Auflage aus sichtbar? Prüfe `relative_light`, `unblocked_light` und den gewichteten Anteil `visibility` zusammen. |
| `prop_neighbours.mug` | Stimmen Seite, Abstand und Versatz? `matched` verlangt die richtige Seite und höchstens 4 cm Abstand von der Wunschposition. |
| `tabletops.table` | Wo liegen die gemessenen Hüllen, Sperrflächen und Ränder nach dem Bau? Alle Längen stehen in Metern. |
| `floor_plan` | Wo stehen die Möbel bei einer Anweisung für den Boden? `items` enthält die gedrehten Hüllen, `keep_clear_m` die frei zu haltenden Flächen. |
| `analysis.review` | Welche Stellen erfordern eine Entscheidung oder eine Bildkontrolle? Das gilt auch bei erfolgreichem Bau. |

## Gezielt eingreifen

Formuliere pro Satz einen Zusammenhang zwischen zwei bekannten Gegenständen. „Ein Buch liegt unter der Lampe“, „Links neben dem Buch steht eine Tasse“, „A book lies under the lamp“ und „The cup sits beside the book“ sind Beispiele. `beside` ohne Seite lässt beide Richtungen zu. Einfache Verneinungen, widersprüchliche Seiten in verschiedenen Einstellungen und zyklische Abhängigkeiten liefern keinen verlässlichen Auftrag. Schreibe solche Wünsche ausdrücklich in die Regie. Verwende für ein bestimmtes Exemplar die Objekt-ID.

```yaml
auto_relations: false
objects:
  lamp: {yaw: 19, params: {lit: true}}
  ledger: {lit_by: lamp, params: {count: 1}}
  mug: {beside: ledger, side: left}
```

Speichere die Angaben zum Beispiel als `.work\links.yaml`. Ergänze beim ersten Aufruf `--guide .work\links.yaml` und wähle einen neuen Ausgabeordner. Zum Vergleich mit einer ungebundenen Aufstellung genügt eine Regiedatei mit der ersten Zeile. `auto_relations: false` schaltet die Ableitung aus dem Text und den Vorschlag für die Sitzposition im Lesesaal ab. Ausdrückliche Angaben in `objects` gelten weiter. Die automatische [Detailstufe](Nahaufnahmen.md) hat einen eigenen Schalter.

- Pro Gegenstand ist eine Beziehung möglich. Beide Partner brauchen dieselbe Standfläche und jeweils ein Exemplar. Ein Stapel Bücher kann als eine Gruppe gelten. `ledger.params.count` bestimmt die Zahl der darin enthaltenen Bücher.
- Ein mit `at` oder anhand einer [Bildmessung](Bildpositionen.md) festgelegter Mittelpunkt bleibt erhalten. Sind beide Positionen fest, lässt die Textauswertung sie mit `fixed_positions` stehen. Für eine Prüfung an festen Positionen verwende ausdrückliche Beziehungen. Ein echter Konflikt zwischen festen Körpern, Auflage und Sperrfläche kann den Bau verhindern.
- Nur eine eingeschaltete Tischlampe mit eigener Flächenquelle kommt als `lit_by` infrage. Mehrere Lampen brauchen eine eindeutige ID. `above_light` bedeutet, dass die Oberkante bis an die Lichtquelle reicht oder darüber hinausragt. `missed_surface` kennzeichnet einen Treffer in der Hülle, bei dem der Strahl das Modell verfehlt oder vorher etwas anderes trifft.
- Ein externer Agent liefert bei Bedarf fertige Modelle über den [Modellfundus](Modellfundus.md) und zugehörige Bildmessungen. Die Textauswertung arbeitet mit festen Begriffen und kurzen deutschen und englischen Satzmustern. Eine beliebige Anweisung in natürlicher Sprache kann unbekannte Zusammenhänge enthalten.

## Möbel vor und hinter dem Tisch

Im [Lesesaal](Lesesaal.md) ergibt sich die Sitzposition standardmäßig aus der Ausstattung. Für ein bestimmtes Bild gib den Satz „Vor dem Tisch steht ein Hocker“ oder „A stool stands behind the desk“ ins Storyboard. Für eine eindeutige Vorgabe setze einen Eintrag in der Regie.

```yaml
objects:
  table: {at: [0.35, -0.41], yaw: 26}
  stool: {beside: table, side: front, yaw: -13}
```

Die Seiten gehören zur jeweiligen Fläche. Rechts ist `right` oder +X, links `left` oder −X, vorn `front` oder +Z und hinten `back` oder −Z. Ein gedrehter Tisch auf dem Boden behält die Raumachsen für die Lage des Hockers. Auf seiner Platte drehen sich die Achsen für Buch und Tasse mit. Ohne Seite sucht Meridian rechts oder links.

Die Wunschposition lässt den größeren Wert aus 3,6 cm und dem Mindestabstand der Standfläche zwischen den gedrehten Hüllen. Prüfe in `prop_neighbours` die wirkliche Seite und den Abstand `gap_m`. `error_m` ist die Abweichung vom gewünschten Mittelpunkt. Ein Versatz von mehr als 4 cm oder eine andere Seite führt zu `off_target`. Gesperrte Wege und feste Mittelpunkte bleiben dabei erhalten. `lit_by` setzt eine gemeinsame Ablage mit Lampe voraus.

## Wie die Prüfung rechnet

Zuerst misst das Studio die gedrehten Modelle. Es berechnet den Schnitt der Lampenachse mit der Oberkante des gewünschten Objekts. Für den Platz unter der Lampe zählen alle Dreiecke, die bis zur Höhe des Gegenstands einschließlich des Mindestabstands hinabreichen. Bei einer schrägen Kante bleibt das ganze Dreieck erhalten. Für den Nachbarn prüft das Studio den Umriss in 64 Richtungen einschließlich des vorgeschriebenen Abstands. Rundungen lassen sich so besser nutzen. Diese Prüfung kann weiterhin eine tatsächlich freie Lücke verwerfen.

Eine bewegliche Lampe mit einem Ziel und einem Nachbarn kann als Gruppe verschoben werden. Das Studio prüft seitliche Kandidaten, zulässige Tiefenintervalle und den Treffer am Modell. Eine vorgegebene Zone ist verbindlich. Die vorgeschlagene Standardzone der Lampe ist eine Präferenz. Für mehrere Gruppen, weitere Nachbarn und besonders enge Auflagen greift die allgemeine Platzsuche. Kontrolliere solche Ergebnisse immer im Szenenbuch.

In einer starren Welt prüft das Studio anschließend den ersten Treffer in der aufgebauten Szene und 25 Punkte auf einer waagerechten Messfläche knapp über dem Modell. Sie decken die mittleren 60 Prozent der Hülle in beiden Richtungen ab. Jeder Punkt sieht 25 Stellen auf der Lampe. Die Probe berücksichtigt Richtung, Abstand, Leuchtfläche, Lichtfarbe, Schaltzustand, Kegel und Verdeckung. Sie beschreibt den direkten Beitrag an einer weißen Streufläche in relativen Einheiten. Glanz, Einbandfarbe, Licht von Fenstern und indirekte Reflexionen verändern das Filmbild. Bei bewegten Szenen weist `unchecked_motion` auf die nötige Filmprobe hin.

Wiederhole nach einer Änderung den Aufbau mit derselben Quelle, derselben Regie, demselben Seed und derselben Studio-Version. Bei einer Ortsänderung folgt die automatische Kamera dem Motiv. Für eine reine Material- oder Lichtprüfung halte zusätzlich die [Kamera fest](Weltenbau.md#die-kamera-bei-einer-maßänderung-stehen-lassen) und vergleiche die Belichtungsproben.
