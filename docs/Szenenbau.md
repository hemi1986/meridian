# Vom Storyboard zum Drehplan

**RESTDRUCK** spielt in einem Wasserwerk. Eine Pumpe läuft aus, ein Schalter wird gedreht, der Druck fällt. Die zweite Folge setzt mit genau diesen Stellungen wieder ein. Alle Bauteile dieses Beispiels entstehen aus Code. Abmessungen, Farben und Bewegung sind für die Geschichte gesetzt. Für den Bau ist keine Bildvorlage nötig.

Ein Agent trifft die gestalterischen Entscheidungen und beschreibt Handlung und Drehort in YAML. Meridian vermisst die fertigen Bauteile, verteilt sie auf der Grundfläche, berechnet Bewegungen, sucht Kameras und prüft die Einstellungen. Das funktioniert lokal und ohne Bildmodell.

## Erstes Projekt ohne GPU

Im eingerichteten Studio-Stamm in PowerShell ausführen. Die Ausgabeordner müssen neu sein. Unter Linux ersetzt `python studio.py` den Aufruf von `.\studio.cmd`.

```powershell
.\studio.cmd doctor --cpu --json
.\studio.cmd stage fixtures\pump-story.yaml --out .work\akt-1 --cache .work\bau --json
.\studio.cmd produce .work\akt-1\production.yaml --strict --plan-only --profile draft --cache .work\bau --json
.\studio.cmd stage fixtures\pump-return.yaml --out .work\akt-2 --cache .work\bau --match .work\akt-1\stage.json --carry --json
```

Öffne `.work\akt-1\Plan.html`. Wähle Einstellung 2 und klicke auf „Dampf“. Der Griff des Rads dreht sich nach links, am Ventil liegen die blauen Partikelmarken. Der Schwenk zum Leitstand trennt zwei Aufnahmen derselben Pumpe. Nach dem Wechsel in Einstellung 4 folgt der Druckzeiger.

| Bedienung | Wirkung |
| --- | --- |
| `1` bis `9` oder Liste | Einstellung auswählen |
| `B` und `G` | Zwischen schematischem Bildfeld und Grundriss wechseln |
| `V` | Die zweite Kamerafahrt zum selben Filmbild sehen |
| Leertaste, Pfeiltasten, Zeitleiste | Abspielen, anhalten, um ein Bild weiterschalten oder springen |
| Bewegungszeile | Zur Endstellung springen |
| Effektzeile | Zur Mitte der Emission im Bildfeld springen |

Die Zeichnung zeigt vereinfachte Kanten der angegebenen Motive, auch die verdeckten. Importierte Modelle und Aufnahmen erscheinen im Bildfeld als Quader. Der Grundriss zeigt die Umrisse zu Beginn des Sets. Die Kamera, die beweglichen Teile und die Effektmarken sind abgetastet. Der Freiraumtest und die Prüfung von `must_see` laufen unabhängig davon auf der 3D-Geometrie. Erst ein Bildtest kann Licht, Oberflächen, Spiegelungen und den Eindruck in Bewegung beurteilen.

## Eingaben und Ergebnisse

| Datei | Aufgabe |
| --- | --- |
| [pump-story.yaml](../fixtures/pump-story.yaml) | Reihenfolge, Dauer, Handlung, Motiv und Kamerawunsch für vier Einstellungen |
| [pump-hall.yaml](../fixtures/pump-hall.yaml) | Pumpenhalle mit freiem Mittelgang, seitlicher Sonne, zwei Maschinen und Werkzeug |
| [pump-control.yaml](../fixtures/pump-control.yaml) | Eigener Raum mit Schaltschrank und anderer Beleuchtung |
| [waterworks.yaml](../fixtures/studio/prefabs/waterworks.yaml) | Zusammengehörige Bauteile, hier Körper, Rad und Zeiger oder Schaltfeld und Schalter |
| [pump-return.yaml](../fixtures/pump-return.yaml) | Zweite Folge mit zwei geforderten Anschlusswerten |
| [pump-fault.yaml](../fixtures/pump-fault.yaml) | Unabhängige Variante im Leitstand mit Funken und Rauch |
| `stage.json` im Ziel | Zuordnung von Filmzeit, lokaler Zeit, Objekt-IDs, Abmessungen, Messwerten, Einstellungen und Anschlüssen |
| `sets/<name>/studio/scene.yaml` | Vollständiges Set mit absoluter lokaler Zeit, beiden Kameras und sämtlichen Parametern |
| `sets/<name>/coverage.json` und `takes.yaml` | Kandidaten, Entscheidungen und gewählte Fahrten |
| `sets/<name>/snapshot.json` | Prüfsummen der aufgelösten Eingaben |
| `production.yaml` | Eigenständige [Produktion](Produktion.md) in Quer- und Hochformat. Eine externe Schnittanbindung ist deaktiviert. |

`stage --plan-only` gibt den Plan als JSON zurück und schreibt kein Projekt. Bei `--out` erscheint der Projektordner erst nach erfolgreicher Prüfung aller Sets. Ein explizites `--cache` darf zwischen Versuchen wiederverwendet werden. Es enthält kompiliertes Material und gehört getrennt von der Auslieferung auf die lokale Platte.

## Ein eigenes Set in zwei Dateien

Speichere diese erste Datei als `lager.yaml` in einem neuen Arbeitsordner. Die Grundfläche von 10 × 12 Metern ist um den Ursprung zentriert. Die Einheiten sind Meter und Grad, Y zeigt nach oben, +Z nach vorn. Die vier Zahlen einer Freizone stehen für linke, hintere, rechte und vordere Grenze. Die Kisten werden auf den fertigen Bodennetzen ausgerichtet.

```yaml
version: 1
seed: 309
floor:
  size: [10, 12]
  height: 4.8
  gap: 0.12
  keep_clear: [[-0.8, -6, 0.8, 6]]
hall: {wall: "b2a693", stripe: "345454"}
environment:
  sun: [-0.85, 0.33, 0.26]
  ambient: [0.023, 0.033, 0.046]
place:
  - {id: probe, asset: works.case@1, at: [1.85, -1.5], yaw: -12, params: {tag: A-17}}
  - {id: lager, asset: works.case@1, zone: back-left, count: 6}
```

Speichere daneben `film.yaml`. Der Agent benennt ein beobachtbares Ziel. `note` ist die Regieanweisung, die übrigen Felder steuern die Ausführung.

```yaml
version: 1
id: lager
title: Die letzte Lieferung
fps: 24
sets: {depot: lager.yaml}
shots:
  - shot: find
    world: depot
    frames: 72
    note: Die Kamera nähert sich der einzelnen Kiste mit der Nummer A-17.
    target: probe
    mode: approach
    yaw: -8
    pitch: 14
    front_deg: 33
    fill: 0.72
```

Rufe `.\studio.cmd stage PFAD\film.yaml --out .work\lager --json` auf. Nutze für Varianten den gleichen Setnamen und eine neue Zieldatei. Alle Setpfade liegen unter dem Storyboard-Ordner. Bibliotheken und die Referenzverwaltung liegen relativ zur jeweiligen Setdatei.

## Ausstattung und Bewegung

- `objects` übernimmt gewöhnliche Studioobjekte mit expliziter Pose. `assembly` übernimmt die [Baugruppen](Baugruppen.md). `place` nutzt vermessene Grundflächen und bewegt jede Gruppe als Ganzes. Für frei platzierte Schauspieler, Aufnahmen oder einen aktiven Dockingport verwende `objects`.
- `hall: {}` baut einen Werkraum passend zum Boden. Die zulässigen Spannweiten stehen in `describe room.works@1`. Ein Grundriss allein erzeugt keine sichtbare Halle. Bei anderen Räumen können eigene Bauteile, Generatoren oder freigegebene GLBs die Raumhülle stellen.
- `at: [x,z]` ist die Mitte des gemessenen achsenparallelen Umrisses einer ganzen Gruppe in Grundstellung. `yaw` dreht um die Y-Achse. `pixel` ist die Alternative nach einer Bodenvermessung. Feste Positionen sind Einzelplätze.
- `zone` legt das bevorzugte Drittel für den Mittelpunkt fest. Zur Wahl stehen `back-left`, `back`, `back-right`, `left`, `center`, `right`, `front-left`, `front`, `front-right` und `any`. Eine Anweisung mit `count: 3` und der ID `box` bildet `box-001` bis `box-003`. Kinder einer Gruppe heißen etwa `intake-wheel`.
- Der Algorithmus setzt erst feste Plätze, dann große und räumlich eingeschränkte Teile. Seed und Name bestimmen die Folge der Kandidaten. Der Algorithmus kann zurückgehen und prüft bis zu 50.000 Vorschläge. Eine erfolglose Suche beweist keine Unmöglichkeit. Verkürze die Reihe, ändere die Zone oder stelle mehr Platz bereit.
- Die bewegten Hüllen der automatisch platzierten Gruppen dürfen einander sowie `keep_clear` und die Raumgrenzen nicht verletzen. Der Test verwendet konservative Boxen bei ganzen Bildern. Bei Türen und Auszügen genug Platz zum Öffnen vorsehen. Reserviere die Standflächen von manuellen `objects`, `assembly` und festen baulichen Hindernissen gesondert mit `keep_clear`. Das Verfahren prüft keine Kollisionen innerhalb einer Baugruppe.
- `actions` setzen einen lokalen Versatz relativ zur modellierten Grundstellung. `start` und `end` sind Bilder der Einstellung, das Ziel gilt auf `end`. Ein Wert von 112 Grad gefolgt von 0 dreht zur Grundstellung zurück. Ziele halten bis zum nächsten Einsatz. Steuere für `place` ein montiertes Kind. Verwende pro Objekt entweder die Bewegung des Sets oder einen Auftrag im Storyboard.
- `effects` starten [Dampf, Rauch, Staub und Funken](Partikel.md). Der Ausstoß endet vor `stop`. Teilchen klingen danach aus.

## Reale und extern erzeugte Referenzen

Ein Lageplan oder Foto aus schräger Sicht kann Positionen liefern, sofern ein eindeutig vermessenes Rechteck derselben Ebene sichtbar ist. Eine Materialaufnahme kann den Farbton eines Anstrichs liefern. Das menschliche oder maschinelle Auge des steuernden Agenten wählt die richtigen Punkte, die Maße und den bedeutenden Ausschnitt. Die Kalibrierung kann ein unbekanntes Maß, Linsenverzeichnung, Schatten oder die Weißbalance nicht aus einem Einzelbild zurückgewinnen.

1. Sichere eine Aufnahme mit den vier Bodenecken, der realen Breite und der Tiefe. Für eine andere Oberfläche wähle eine gleichmäßig beleuchtete, möglichst neutrale Nahaufnahme als RGB- oder RGBA-Bild in sRGB. Bei Bewegung zusätzlich Start, Ende und ein Zeitfenster festlegen.
2. Registriere nur freigegebene Dateien. Gib für selbst erstellte Skizzen `authored`, für reales Material `real`, für angelieferte Vorlagen `supplied` an. Bei `local-model` und `cloud-model` ergänze `--model`, `--prompt` und soweit bekannt `--seed`. Erzeugung und Aufbereitung bleiben beim Lieferanten. Beachte [Referenzrollen und Freigaben](Referenzen.md).
3. Nutze für die Messung die IDs aus `scene_references` der jeweiligen Antwort. Mit `--bind` speichert Meridian die Rolle in `studio/studies.json` beim Set. Eine URL ohne lokale Datei reicht zum Messen nicht.

```powershell
$set = '.work\mein-set'
.\studio.cmd ref-add $set .\eingang\boden.png --role scale --origin supplied --rights study --use "Bodenecken und Standorte vermessen" --credit "Bereitgestellter Lageplan" --bind --json
.\studio.cmd ref-add $set .\eingang\lack.png --role material --origin supplied --rights study --use "Farbton der Kiste bestimmen" --credit "Bereitgestelltes Farbmuster" --bind --json
```

Für ein Beispiel mit 12 × 10 Metern und einem 1000 × 800 Pixel großen Lageplan können diese Felder in einer Setdatei stehen. Ersetze die Platzhalter-IDs sowie die Messwerte. Die Reihenfolge der Ecken ist hinten links, hinten rechts, vorn rechts, vorn links. Der Pixelursprung liegt oben links.

```yaml
floor:
  size: [12, 10]
  height: 4.5
  survey:
    source: r111111111111
    corners: [[200, 150], [800, 150], [945, 730], [55, 730]]
place:
  - {id: probe, asset: works.case@1, pixel: [643, 570]}
swatches:
  - {source: r222222222222, object: probe, field: color, box: [25, 30, 65, 75]}
```

Die vier Ecken definieren eine projektive Abbildung auf den Boden. Markiere für `pixel` die **Mitte der Standfläche**. Die Farbprobe nimmt pro Kanal den Median aller vollständig deckenden Pixel im gewählten Rechteck. Rechts und unten ist die Grenze exklusiv. Transparente Bereiche, fremde Rollen und geänderte Prüfsummen werden verworfen. Prüfe den übernommenen Farbwert unter `sets.<name>.swatches`. Ein Farbmuster liefert weder Rauheit noch eine vollständige Textur.

Die aufgelösten Projektordner enthalten Kopien der verwendeten lokalen Referenzen. Prüfe sie vor einer Weitergabe gesondert. Auch der Drehplan enthält Beschreibungen, Messwerte, Anker und eine reduzierte Darstellung der Geometrie.

## Kontinuität und Kamerawahl

In RESTDRUCK sind die ersten beiden Einstellungen der Halle die Filmbilder 0 bis 119. Der Leitstand belegt 120 bis 167. Das nächste Bild der Halle ist Filmbild 168 und lokal Bild 120. `film` und `local` in `stage.json` enthalten jeweils Anfang und exklusive Endgrenze. `cut_id` entspricht der späteren Schnitt-ID. Jede Welt hat eine eigene Uhr. Für mehrere Kameras auf dieselbe gleichzeitig weiterlaufende Handlung verwende ein gemeinsames Set.

`--match vorher/stage.json` vergleicht wiederkehrende Setnamen, Geometrie, Aufbau, Boden, Licht und Seed. Zusätzliche Orte sind erlaubt. Stimmen die Daten nicht überein, schlägt der Auftrag fehl. `--carry` übernimmt zusätzlich die letzte Pose der gesteuerten `actions` aus `state_out`. Mit `requires` lassen sich benötigte Anfangswerte festschreiben. Ausströmende Partikel, laufende Videos, Skelettclips und freie Bewegungsfunktionen starten mit der neuen Weltzeit. Der Vergleich gilt für denselben Generatorstand.

`front_deg` begrenzt den Winkel zur lokalen +Z-Richtung des Ziels. `must_see` verlangt eine freie Sichtlinie zu benannten **Oberflächenpunkten** in jedem ganzen Bild. `safe_margin` legt den Mindestabstand zum Rand als Anteil der jeweiligen Bildachse fest. `min_transmission` legt fest, wie viel Licht geschätzt durch die Teilchen zum Prüfpunkt gelangen muss. Standard sind 2,5 Prozent Abstand und 55 Prozent Durchlässigkeit. Der schlechteste Wert pro Anker und Format steht unter `shots[].lenses.<format>.landmarks`. Bei gegebener Grundfläche muss die Kamera standardmäßig in deren Raum bleiben. `camera_inside: false` hebt diese zusätzliche Grenze auf.

Für einen Agenten gelten die Schemas aus `schema stage`, `schema venue`, `schema effect` und `schema prefabs`. Die [Anleitung für den Szenenbau](../.agents/skills/studio-stage/SKILL.md) enthält den Prüfablauf. Exitcode 0 kennzeichnet einen erfolgreichen Schritt, 2 einen Eingabefehler, 3 einen blockierten Plan. Für die spätere Aufnahme verwende die erzeugte `production.yaml` im normalen [Produktionsablauf](Produktion.md).
