# Neue Sets aus Baugruppen

Ein Agent baut ein Motiv aus metrischen Teilen. Er setzt nur die Teile von Hand, deren Lage eine eigene gestalterische Entscheidung verlangt. Für Wiederholungen und zufällige Verteilung erzeugt `assembly` die vollständige Objektliste. Das funktioniert in einer eigenständigen Szene, zusammen mit einem externen Schnitt und im Auftrag für mehrere Sets.

Das [Bedienpult Relay](../fixtures/console.yaml) verwendet die [Bibliothek bench](../fixtures/studio/prefabs/bench.yaml). Das Pult ist rund 59 cm breit. Je sechs Kanäle sitzen in vier Reihen. 61 feine und 13 breite Striche gehören zur Skala. Auf der Werkbank liegen lose Unterlegscheiben und Kappen. Die drei Kamerafahrten beziehen sich auf dieselbe Welt mit 363 Objekten.

```powershell
.\studio.cmd schema assembly --json
.\studio.cmd schema prefabs --json
.\studio.cmd describe kit.panel@1 --json
.\studio.cmd describe kit.cable@1 --json
.\studio.cmd compile fixtures\console.yaml --json
.\studio.cmd check fixtures\console.yaml --portrait --json
.\studio.cmd preview fixtures\console.yaml --profile preview --frames 2,26,51,84,108,140 --out .work\relay.jpg --json
.\studio.cmd run fixtures\console.yaml --profile master --samples 96 --rays 512 --atlas 2048 --gi path --crf 14 --strict --out .work\relay-hd --json
```

## Von der Vorlage zum Plan

1. Bestimme reale Maße, Objektachsen, Haltepunkte, benötigte Bewegungen und freie Bereiche. Ein wiederholtes Objekt hat seinen Ursprung idealerweise am Fußpunkt oder an der Montagefläche.
2. Gib jedem wiederverwendbaren Teil einen lokalen Namen. Definiere die Teile einer Baugruppe in `assembly.prefabs`. Die erste Zeile ist ihre Wurzel. Weitere Teile hängen an vorherigen Teilen derselben Gruppe, etwa `attach: front:face`. Bewegungen und Materialparameter folgen dem normalen Objektschema.
3. Stehen mehrere Szenen oder Fassungen an, lege gemeinsame Gruppen in `studio/prefabs/<name>.yaml` unter dem Projektstamm ab. Das Dokument enthält `version: 1` und `prefabs`. `libraries: [bench]` lädt beispielsweise `studio/prefabs/bench.yaml`. Eine eigenständige Quelldatei wie `fixtures/console.yaml` hat hier `fixtures` als Projektstamm. Verweise in der Bibliothek müssen jeweils im aufrufenden Projekt vorhanden sein. Doppelte Definitionen werden abgelehnt.
4. Lege unter `placements` eine oder mehrere Anordnungen an. Jede hat eine eigene ID. Bei `attach` liegt die Anordnung im Koordinatensystem des übergeordneten Objekts oder Ankers. Erst wird die lokale Lage des einzelnen Bauteils ausgewertet, dann die Ausrichtung im Muster, zuletzt dessen `rot` und `pos`. Alle Drehungen erfolgen in Grad.
5. Prüfe mit `compile` und `inspect` die aufgelösten Namen, Größen und Positionen. Richte eine Kamera auf den Gegenstand, der wirklich im Bild sein soll. Im Pult folgt die erste Kamera `plugs-004-base`, der vierten Buchse. Ein Ziel auf der Mitte der Gerätefront ist im Hochformat bei dieser Nahaufnahme schon zu weit rechts.
6. Prüfe beide Formate mit `check` und schaue repräsentative Bilder an. `freeze` schreibt auf Wunsch eine unabhängige Momentaufnahme einschließlich aller erzeugten Objekte. Zum späteren Ändern der Muster die Quelldateien behalten.

## Lauffähige kleine Szene

Speichere diese Datei beispielsweise als `.work/sign.yaml` und prüfe sie mit `.\studio.cmd preview .work\sign.yaml --frames 0,23,47 --out .work\sign.jpg --json`.

```yaml
version: 1
id: sign
title: Reihenschaltung
seed: 30214
fps: 24
environment:
  sun: [-.32,.68,.59]
  ambient: [.038,.046,.054]
objects:
  - id: board
    asset: kit.panel@1
    params:
      size: [.45,.165,.012]
      color: "233f3c"
      labels:
        - {at: [0,.054], text: "BATTERY     04", height: .016}
assembly:
  version: 1
  prefabs:
    cell:
      - {id: bezel, asset: kit.solid@1, pos: [0,0,.003], params: {shape: cylinder, size: [.036,.036,.006], surface: alloy, color: "95653a"}}
      - {id: bulb, asset: kit.solid@1, attach: bezel, pos: [0,0,.002], params: {shape: ellipsoid, size: [.024,.024,.021], surface: light, color: "ec9e48"}}
  placements:
    - {id: row, type: grid, rows: 2, columns: 8, step: [.05,.046], skip: [5,14], prefab: cell, pos: [0,-.013,0], attach: "board:face"}
shots:
  - id: shot-001
    frames: 48
    note: Move past two empty slots.
    auto: {target: board, mode: orbit, radius: .15, pitch: 12, sweep: 45}
```

## Anordnungen

| Typ | Direkt verwendbare Angaben | Bedeutung |
| --- | --- | --- |
| `single` | `prefab: plug` | Eine Baugruppe am angegebenen Ort |
| `grid` | `columns: 6, rows: 4, step: [.04,.043], skip: [6]` | Um den Ursprung zentriertes XY-Raster. Beginn bei negativem X und Y. Zuerst ändert sich X. Nummern bleiben nach dem Auslassen stabil. |
| `ring` | `count: 61, radius: .064, start: -30, sweep: 240` | Kreis in XY. Start bei +X, positiv zu +Y. Im Vollkreis bleibt der letzte Punkt offen, auf einem Teilbogen stehen Teile an beiden Enden. `radial: false` erhält parallele Achsen. |
| `scatter` | `count: 30, size: [4,2], radius: .08, blocked: [[-.3,-1,.3,1]]` | In XZ verteilte Mittelpunkte. Jedes Teil belegt einen Kreis. Freizonen sind lokale Rechtecke in der Reihenfolge xmin, zmin, xmax, zmax. |

`twist: [-20,20]` dreht Einzelteile um die lokale Z-Achse, bei `scatter` um Y. Für Streuung ist der Vorgabebereich 0 bis 360 Grad, sonst 0. Die Grundebene lässt sich mit `rot` frei kippen. `prefab: [washer,washer,cap]` zieht für jeden Platz gleichverteilt aus den drei Einträgen. Unterschiedliche Varianten sollten dieselben lokalen Namen für spätere Anschlüsse enthalten.

**Beständigkeit.** Namen folgen `<Anordnung>-<Platz ab 001>-<Teil>` mit maximal 48 Zeichen. Der Szenen-Seed und die ID bestimmen getrennte Zufallsfolgen für Lage, Auswahl und Winkel. Eine geänderte Auswahl verschiebt keine Nachbargruppe. Standardmäßig teilen Instanzen derselben Baugruppe und desselben Teils den Geometrie-Seed. `vary_seed: true` variiert ihn je Platz. Eine am Teil gesetzte Zahl hat Vorrang. Unbewegliche Kopien werden für die Lichtberechnung in die Weltgeometrie übernommen. Das benötigt auch bei gleicher Ausgangsgeometrie zusätzlichen Speicher.

**Grenzen.** Eine Welt enthält höchstens 512 Objekte nach Auflösung. Bewegliche Teile mit vielen Nachkommen erhöhen die Zahl der einzelnen Zeichen- und Lichtabfragen. Der Streuradius muss die gesamte Baugruppe abdecken, auch bei einer Drehung. Die Prüfung umfasst die Kreise innerhalb derselben Anordnung sowie Grenzen und Freizonen. Für andere Objekte, schräge Flächen, Leitungen, Ränder und Durchdringungen prüft der Agent die Abmessungen und das Bild. Falls keine ausreichende Belegung gelingt, bricht der Versuch mit der erreichten Zahl ab. Ein Platz gilt dann nicht als fertig.

## Schrift und Leitungen

`kit.panel@1` baut eine Platte in XY mit `face` bei +Z und `back` bei −Z. `shape: disc` benötigt übereinstimmende Durchmesser in X und Y. `labels` setzt die Mitte jeder Beschriftung mit `at: [x,y]` in Metern. Die Zeichen stammen aus einem ASCII-Atlas in Großbuchstaben. Prüfe Platz zu Schrauben, Nachbartext und angesetzten Teilen. Für eigene Schriften und Illustrationen eignet sich ein GLB mit eigener Textur.

`kit.cable@1` interpoliert einen räumlichen Weg durch Stützpunkte und schließt die Enden. `radius` bestimmt den Außenradius in Metern. `start` und `end` übernehmen die lokalen Achsen. Der Verlauf ist eine feste Form. Ein bewegter Stecker zieht das andere Ende daher nur mit, wenn beide am selben bewegten Objekt befestigt sind. Prüfe Kurvenüberhöhung, Biegeradien und Auflage auf der Tischfläche.
