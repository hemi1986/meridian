# Vom Storyboard zum Drehplan

**RESTDRUCK** spielt in einem Wasserwerk. Eine Pumpe läuft aus, ein Schalter wird gedreht, der Druck fällt. Die zweite Folge setzt mit genau diesen Stellungen wieder ein. Alle Bauteile dieses Beispiels entstehen aus Code. Abmessungen, Farben und Bewegung sind für die Geschichte gesetzt. Für den Bau ist keine Bildvorlage nötig.

Ein Agent trifft die gestalterischen Entscheidungen und beschreibt Handlung und Drehort in YAML. Meridian vermisst die fertigen Bauteile, verteilt sie auf der Grundfläche, berechnet Bewegungen, sucht Kameras und prüft die Einstellungen. Das funktioniert lokal und ohne Bildmodell.

## Mit Storyboard und Fotos beginnen

[Last Stop](LastStop.md) zeigt den vollständigen Einstieg mit `brief`, einem zweispaltigen Storyboard und zugeordneten Studien. Die Dateien in `fixtures/laststop` enthalten einen fertig modellierten Schauplatz und eine eigenständige Folge. Der einfache Arbeitsablauf für andere Projekte ist

1. Plane die Maße und Blickachsen anhand der Quellen. Bestimme, welche Formen aus der Nähe und welche von hinten funktionieren müssen. Halte die Bezüge je Objekt und Einstellung in `refs` fest.
2. Baue Gelände, Träger und wichtige Objekte. Unter `surfaces` kannst du [Arbeitsplatten und Regale](Requisiten.md) mit einzeln adressierbaren Teilen bestücken. Das Einpassen erfolgt im lokalen Koordinatensystem des Trägers.
3. Definiere die dauerhafte Grundstellung im Set. Verwende im Board `initial` für die erste Einstellung und `actions` mit `world` für Bewegungen über Schnitte hinweg. Zielwerte sind Versätze zur Grundstellung. Der [Pickup](../fixtures/laststop/board.yaml) beginnt bei `pos: [0, 0, -12.4]`. Seine Bremsung verläuft von Filmbild 66 bis 120 mit `curve: brake` in die Nullstellung. Bei Bild 72 wechselt die Kamera. Im ganzen Intervall muss dasselbe Set aktiv sein. Die Bewegungen eines Objekts dürfen sich nicht überlagern. Im einzelnen Shot bleiben `actions` ohne `world` relativ zum Shotanfang.
4. Eine Schaltgruppe steht in `environment.circuits`. Der erste Pegel heißt `initial`. Die Liste `switches` am Shot verwendet die Felder `circuit`, `frame`, `level` und optional `curve`. Der Frame ist nullbasiert und lokal zum Shot. Bei `step` gilt der Pegel für die ganze Belichtung des genannten Bilds. `linear` interpoliert bis zum genannten Zielzeitpunkt. Für ein bereits aufgelöstes Set oder eine freie Szene sind `keys` direkt am Stromkreis möglich.
5. Lege vor dem großen Render einen [Prüfplan](Abnahme.md) an. Schaltzeiten und Endstellungen lassen sich bereits ohne Filmbilder prüfen. Vergleiche danach Licht, Reflex und eine unveränderte Kontrollfläche getrennt.

Eine Folgeszene kann mit `--match vorher/stage.json --carry` die Endstellungen und Pegel des Vorgängers übernehmen. `requires` und `requires_lights` prüfen den gewünschten Start. Das [Kassenfenster](../fixtures/laststop/return.yaml) fordert den angehaltenen Wagen und den stromlosen Schriftzug ausdrücklich an. Mit `rain_after: {lark: 0}` läuft dort der Regen über die Produktionsgrenze weiter.

## Details im Wasserwerk

Für neue Aufnahmen verwendet das Beispiel die zweite Fassung von Halle, Pumpen, Handrädern, Zeigern, Schaltern, Lampen und Kisten. `hall: {}` und die früheren `@1`-Bauteile bleiben verfügbar. Bei einer laufenden Folge behalte die Versionen aus dem bisherigen Set bei. Eine neue Geometrie kann die automatische Platzierung und die berechneten Kamerabahnen verändern.

| Bauteil | Einbau |
| --- | --- |
| `room.works@2` | Setze `hall: {asset: room.works@2}` zusammen mit `floor`. Die Rinne verläuft über die X-Achse bei Z = 0. Die Markierungen liegen bei X = ±0,783 m. |
| `works.pump@2` | Stelle die Maschine auf Y = 0. Befestige `works.wheel@2` an `shaft`, `works.pointer@2` an `dial` und den Dampf an `vent`. Der Druckzeiger und das Rad drehen lokal um Z. |
| `works.cabinet@1` | Die Tür zeigt nach +Z. Setze `works.fascia@1` mit der halben Plattendicke vor `face`. Montiere `works.selector@2` und `works.pilot@2` an der Vorderseite der Platte. Der Griff `works.lever@2` sitzt auf `spindle`. Der Funkenursprung ist `contact`. |
| `works.case@2` | Der Boden der Kufen liegt bei Y = 0. Die Anker heißen `grip` und `top`. |

Die Glasscheibe des Manometers ist ein eigenes optisches Element. Gib die tatsächliche Objekt-ID in `attach` an. Bei der Pumpe `intake` zeigt beispielsweise `intake:dial` auf die Mitte der Skala. Ergänze im bestehenden `environment` den folgenden Eintrag.

```yaml
panes:
  - attach: 'intake:dial'
    pos: [0, 0, 0.0128]
    size: [0.225, 0.225]
    corner: 0.1125
    reflectance: 0.046
    roughness: 0.043
    residue: 0.54
```

In [pump-hall.yaml](../fixtures/pump-hall.yaml) sitzen zwei weitere Scheiben hinter den Fensterprofilen. `wired: [30, 4]` beschreibt 30 Felder nebeneinander und vier übereinander. Bei anderer Raumgröße nutze für jede Längsseite die Tiefe D als Scheibenbreite, H − 2,09 m als Scheibenhöhe und (H + 0,89 m) / 2 als Y-Mitte. X liegt bei ±(Breite / 2 + 0,505 m). Drehe die Flächen um jeweils 90 Grad nach innen. Die Zahl der Spalten ergibt sich aus sechs Feldern pro Abschnitt, mit `max(3, round(D / 2.8))` Abschnitten.

Für einen direkten Vorher-Nachher-Vergleich dupliziere die aufgelöste `studio/scene.yaml`. Wechsle dort die Bauteile und das zugehörige Glas. Behalte Kamera, Posen, Beleuchtung, Effekte, Seeds und Renderprofil bei. Prüfe den Neubau separat mit `stage`. So kannst du die neue automatische Kamerawahl unabhängig vom Bildvergleich beurteilen.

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
| [pump-water.yaml](../fixtures/pump-water.yaml) | Drei Ansichten desselben Wasserlaufs vom Hahn bis zum Nachlaufen am Rost |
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
- `environment.runoff`, `boot_trails` und `haze` gehören zum [gesamten Set](Wasserwerk.md). Ein neuer Schnitt innerhalb desselben Sets unterbricht das Fließen nicht.
- `pitch_arc` legt fest, welche Abweichung vom gewünschten Höhenwinkel die Kamerasuche oben und unten testet. Der Standard ist 17°. Mit `pitch_arc: 0` bleibt ein bodennaher Blick erhalten. Mit `arc: 0` zusätzlich bleibt auch die Blickrichtung in der Horizontalen fest. Beim Einzelaufruf von `scout` heißt der Schalter `--pitch-arc`.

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

Für einen Wetteranschluss gib auf Boardebene `rain_after` an. Jeder Schlüssel bezeichnet ein wiederkehrendes Set. Der Wert ist die Pause in Sekunden nach dessen letztem Zeitintervall. So setzt `rain_after: {deck: 0.25}` den Regen eine Viertelsekunde später fort. Der Wert null schließt direkt an. Voraussetzung sind `--match`, `--carry` und ein früherer Plan mit `rain_out_s` für dieses Set. Das Studio bricht bei fehlender Zeitangabe im vorherigen Plan ab. Fehlt der Auftrag `rain_after` im neuen Board, beginnt der Regen wie gewohnt bei `environment.rain.offset_s`, standardmäßig null.

Prüfe in `stage.json` pro Set `rain_in_s` und `rain_out_s`. Der erste Wert entspricht dem Beginn des ersten lokalen Bildes. Der zweite bezeichnet die nächste Bildgrenze nach dem letzten Intervall. Weitergerechnet wird in Sekunden, auch wenn sich die Bildrate ändert. Bei einem Zwischenschnitt zu einem anderen Set pausiert die lokale Zeit. Siehe [Regen](Renderer.md#nacht-bewegungslicht-und-regen) für den Umfang des Anschlusses.

`front_deg` begrenzt den Winkel zur lokalen +Z-Richtung des Ziels. `must_see` verlangt eine freie Sichtlinie zu benannten **Oberflächenpunkten** in jedem ganzen Bild. `safe_margin` legt den Mindestabstand zum Rand als Anteil der jeweiligen Bildachse fest. `min_transmission` legt fest, wie viel Licht geschätzt durch die Teilchen zum Prüfpunkt gelangen muss. Standard sind 2,5 Prozent Abstand und 55 Prozent Durchlässigkeit. Der schlechteste Wert pro Anker und Format steht unter `shots[].lenses.<format>.landmarks`. Bei gegebener Grundfläche muss die Kamera standardmäßig in deren Raum bleiben. `camera_inside: false` hebt diese zusätzliche Grenze auf.

Für einen Agenten gelten die Schemas aus `schema stage`, `schema venue`, `schema effect` und `schema prefabs`. Die [Anleitung für den Szenenbau](../.agents/skills/studio-stage/SKILL.md) enthält den Prüfablauf. Exitcode 0 kennzeichnet einen erfolgreichen Schritt, 2 einen Eingabefehler, 3 einen blockierten Plan. Für die spätere Aufnahme verwende die erzeugte `production.yaml` im normalen [Produktionsablauf](Produktion.md).
