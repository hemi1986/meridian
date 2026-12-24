# Eingaben und Schnittstellen

## Vom Auftrag zum Dreh

`describe set.cloth@1` beschreibt [Tücher](Stoff.md) mit einem optionalen Druck über `role: print`. Die Grafik braucht eine lokale Bilddatei, Prüfsumme und Nutzungsrechte. `choreography.gusts` wird in `params.gusts` je Stoff aufgelöst. `inspect` meldet unter `cloth` die Position des freien Rands in lokalen Metern, das Gitter, die nominelle Windgeschwindigkeit in Weltkoordinaten X/Z und die größte relative Dehnung der Gitterkanten.

`schema choreography` beschreibt gemeinsame Einsätze für `story`, `venue` und `design`. `plan PROJEKT --timing --json` meldet die Schnitte, Marken und aufgelösten Spuren des Sets mit eingeschlossenen Bildgrenzen. `--timeline DATEI.html` schreibt die [Regieansicht](Choreografie.md). `--film VIDEO.mp4` verknüpft einen lokalen Film mit gleicher Bildrate und Länge. Die aufgelöste `scene` enthält gewöhnliche Bewegungen und konkrete Zeiten.

`schema title` beschreibt einen Eintrag in `titles` für `schema story`, `schema venue` und `schema design`. Bei der Auflösung entstehen [Schriftkörper](Schrift.md) mit `kit.type@1` und gewöhnlichen Bewegungspfaden. `schema scene` beschreibt diesen aufgelösten Stand. Eine externe Schrift verwendet `role: font` und eine gebundene lokale TTF- oder OTF-Datei.

`schema shape-check` beschreibt den [Formvergleich](Formvergleich.md) mit gelieferten Masken. `shape-check SET PLAN --out ORDNER --json` liefert `Shape.html` und `shape.json`. `groups.fit` und `groups.holdout` trennen Aufbau und Kontrolle.

Bei `inspect --pixel` enthält `surfaces.samples[].pin` die [Kontaktmarke](Kontakt.md) eines getroffenen Szenenobjekts. `proof` übernimmt diese Daten als `point` und `support` für `kind: contact`. Messungen verwenden Meter und nullbasierte Bildnummern.

- `brief` übernimmt ein [zeitlich gegliedertes Markdown-Storyboard](LastStop.md) und prüft lokale Standbilder. `schema credit` bezieht sich auf einen Bildnachweis. Die ganze Eingabedatei ordnet diese Nachweise den Dateinamen zu. `schema brief` beschreibt `brief.json`. Der Dreh kann das Dokument mit `brief: brief.json` an den ursprünglichen Auftrag binden.
- `blockout` liest `brief.json` und die [Bildmarken](Rohbau.md) nach `schema blockout`. Der Bericht hält Höhenbezug, Kontrollfehler und Überschneidungen getrennt fest. Bei erfolgreicher Prüfung erhältst du zusätzlich `board.yaml` und `venue.yaml` für einen eigenen Probedreh.
- `tour` übergibt das starre Set als [lokale WebGL-Probe](Setbesuch.md). `reframe` übernimmt eine Kamera mit `keys` oder ein Paar fester Blicke und gibt eine separate, aufgelöste Szenenkopie aus. Die Bildnummern beziehen sich auf das einzelne Set.
- `camera-fit` liest ein aufgelöstes Set und eine [Messung](Kameraprobe.md) nach `schema camera-fit`. Bei erfolgreicher Prüfung liefert `camera` die Kameraschlüssel, gegebenenfalls `framing` den Ausschnitt für ein Storyboard.
- `schema stage` beschreibt den Schnitt, `schema venue` die Räume, Ablagen und zugehörigen Objekte. Details zu Anfangszustand, Bewegungen und Anschlüssen stehen im [Szenenbau](Szenenbau.md). `schema scene` gilt für das aufgelöste Set.
- `study` und `ref-add` erkennen starre [Requisiten](Requisiten.md) als `mesh`. `library.prop@1` nimmt den Schlüssel als `params.source`. `freeze --props` gibt in `packed` die Anzahl der umgewandelten Objekte und in `kept` die noch benötigten Rezepte zurück.
- `schema proof` beschreibt einen [Prüfauftrag](Abnahme.md). `proof --phase motion` prüft Bewegungen und Schaltzeiten, `guides` ergänzt die Masken, `stills` wertet ausgewählte beleuchtete Bilder aus. `stage` liefert zusätzlich einen optionalen Vorschlag in `checklist.yaml`. Die Zusammenfassung `stage.json.checklist` gibt Zahl, Arten und ausgelassene Vorschläge an. Bei `draft: true` und bei einem Teiltest ist `verified` falsch. `passage` prüft den Kontakt starrer Dreiecksflächen entlang einer Fahrt oder in einzelnen Lagen. `pose` vergleicht den lokalen Versatz. `response` prüft drei benachbarte Belichtungen eines schnellen Wechsels. Eine `reflection` benötigt eine Quellmaske und einen ebenen Empfänger. Für die Gesamtabnahme gelten `ok`, `verified`, `pending` und `failed` gemeinsam. Die Auswertung des gelieferten Videos verwendet die SDR-Fassung.

## Musik und Referenzdaten

[Musik und Regie](Nordkai.md) beschreibt `rhythm`, `cues` und das Score-Schema. Die Rückgabe `ok: true` bei `rhythm` bezieht sich auf die Analyse. Erst `detected: true` enthält einen Rastervorschlag. [Das Referenzpaket](Referenzpaket.md) dokumentiert `proxy`, `guides`, `anchors`, `probe` und `compare`. `--edit` liest die Uhr eines ganzen Schnitts. Einheiten, Formate und Gültigkeitsmasken gehören zum Vertrag.

## CLI

`studio.cmd` leitet die Argumente an `studio.py` weiter. Relative CLI-Pfade beziehen sich auf das Arbeitsverzeichnis des Aufrufers. Medienpfade in einem Projekt beziehen sich auf dessen Projektordner. Die Eingabe kann eine Projektmappe mit `studio/scene.yaml`, eine eigenständige YAML-Datei oder eine JSON-Datei sein. Mit `--json` erscheint eine kompakte JSON-Antwort auf stdout. Fortschrittsmeldungen erscheinen auf stderr.

| Exitcode | Bedeutung |
| --- | --- |
| 0 | Befehl ausgeführt. Bei `render` und `run` zusätzlich `complete` prüfen |
| 2 | Ungültiger Aufruf, Eingabefehler, Medien- oder Laufzeitfehler. Siehe `error`, `message` und ggf. `issues` |
| 3 | Prüfauftrag mit negativem Ergebnis. Siehe `report`, `warnings`, `errors` oder Ergebnisse der Kamerasuche |
| 75 | Freiwillige Pause vor der nächsten Arbeitseinheit. `paused` ist wahr. Vor der Wiederaufnahme `reason` prüfen und [die Freigabe abwarten](Renderer.md#auf-anforderung-pausieren) |
| 130 | Abbruch über die Tastatur. Gültige Zwischenergebnisse bleiben nutzbar |

```powershell
.\studio.cmd --help
.\studio.cmd run --help
.\studio.cmd schema brief --json
.\studio.cmd schema credit --json
.\studio.cmd schema blockout --json
.\studio.cmd schema camera-fit --json
.\studio.cmd schema stage --json
.\studio.cmd schema venue --json
.\studio.cmd schema proof --json
.\studio.cmd schema story --json
.\studio.cmd schema score --json
.\studio.cmd schema compare --json
.\studio.cmd schema scene --json
.\studio.cmd schema assembly --json
.\studio.cmd schema prefabs --json
.\studio.cmd schema direction --json
.\studio.cmd schema move --json
.\studio.cmd schema reference --json
.\studio.cmd catalog --json
.\studio.cmd describe library.glb@1 --json
```

`story` beschreibt die Eingabe mit expliziten oder automatisch konstruierten Kameras. `assembly` und `prefabs` beschreiben [Baugruppen und ihre Anordnungen](Baugruppen.md). `scene` beschreibt das aufgelöste Ergebnis. `direction` verbindet einen externen Schnitt mit vorhandenen oder neuen Kameras. `describe` enthält das Parameterschema des konkreten Generators. Dessen Felder werden beim Aufbau des Objektgraphen geprüft. Verwende echtes JSON oder ausgeschriebene YAML-Daten. Doppelte Schlüssel, YAML-Aliase, nicht endliche Zahlen in den Szenenfeldern, unbekannte Assets oder unbekannte Rezeptfelder lösen Fehler aus.

## Minimaler neuer Film

```yaml
version: 1
id: instrument
title: Messkopf im Streiflicht
fps: 24
seed: 1801
environment:
  sun: [-0.71, 0.62, 0.36]
  fill: [0.2, 0.25, 0.33]
  panels:
    - {pos: [1, 1, 2], aim: [0, 0, 0], size: [0.7, 0.3], radiance: [6, 5, 4]}
objects:
  - id: body
    asset: kit.solid@1
    params: {shape: casing, size: [0.65, 0.38, 0.28], surface: alloy, color: "787c7e"}
  - id: dial
    asset: kit.solid@1
    attach: body
    pos: [0, 0, 0.15]
    params: {shape: torus, size: [0.20, 1, 0.014], surface: steel, color: "ced0cc"}
  - id: needle
    asset: kit.solid@1
    attach: dial
    pos: [0, 0, 0.012]
    params: {shape: box, size: [0.17, 0.008, 0.006], surface: paint, color: "e74934"}
    motion: {type: oscillate, axis: z, amplitude: 38, hz: 0.62}
shots:
  - id: shot-001
    frames: 72
    note: Von der Front zum Lichtreflex auf dem Drehring.
    auto: {target: body, mode: orbit, radius: 0.37, yaw: -10, pitch: 16, sweep: 33}
```

Speichere das Beispiel bei Bedarf als `studio/scene.yaml` eines neuen Projekts. Das Beispiel prüft den Datenvertrag. Für eine Nahaufnahme mit Produktionsdetail braucht das Hauptmotiv zusätzlich Beschriftung, Befestigungen, funktionale Baugruppen und passende Materialdaten.

## Raum und Objekte

- Version 1, ganzzahlige Bildrate von 1 bis 120, Seed von 0 bis 4294967295. Namen beginnen mit einem Kleinbuchstaben, haben maximal 48 Zeichen und erlauben danach Kleinbuchstaben, Ziffern, Bindestrich und Unterstrich. Reservierte Gerätenamen sind für Szene und Shots gesperrt. CoreSlopper schränkt die Shot-ID auf `shot-001` bis zum dreistelligen Format ein.
- Die Szene verwendet Meter, Grad, +Y als Oben und ein rechtshändiges Koordinatensystem. Lokale Transformationen sind `Rz · Ry · Rx` und eine Verschiebung. Eine aktive Objektbewegung wird im lokalen Koordinatensystem angehängt. Eine bewegte Elterninstanz nimmt ihre Kinder mit. Rotation und Translation sind starr. Für eine Größenänderung nutze Generatorparameter.
- `id` und `asset` sind pro Objekt erforderlich. `params`, `pos`, `rot`, `seed`, `motion`, `attach` und `refs` ergänzen den Aufbau. Ein fester Objekt-Seed kann den automatisch aus Szenen-Seed und Objekt-ID abgeleiteten Seed ersetzen. Ein Anker lautet `objekt` oder `objekt:anschluss`. Die genauen Namen liefert `plan` am aufgelösten Objekt.
- Die Oberflächen von `kit.solid@1` sind `paint`, `steel`, `foil`, `glass`, `light`, `alloy`, `tile`, `grille`, `coat` und `fibre`. Farbe als sechs hexadezimale sRGB-Ziffern ohne Raute notieren und in Anführungszeichen setzen. Der Zylinder verwendet X als Durchmesser und Z als Länge. Der Torus verwendet X als Mittelliniendurchmesser und Z als Rohrdurchmesser. `glass` bezeichnet einen reflektierenden Materialtyp.
- Das Format erlaubt bis zu 512 Objekte und 1000 Shots. Die praktische Grenze hängt von Polygonzahl, bewegten Teilkörpern, Texturen, GPU, Treiber und verfügbarer Zeit ab. Die angegebenen Obergrenzen garantieren keinen freien Speicher.

## Bewegungen

| Typ | Eingabe und Bedeutung |
| --- | --- |
| `path` | Mindestens zwei streng aufsteigende ganzzahlige `frame`-Werte mit `pos` und `rot`. Monotone stückweise kubische Interpolation pro Kanal. Außerhalb des Intervalls wird der Randwert gehalten. Winkel bei Bedarf über 360° fortschreiben |
| `spin` | `axis` und `degrees_sec`. Gleichförmige Rotation aus der absoluten Framezeit |
| `oscillate` | `axis`, `amplitude` in Grad, `hz` und optional `phase` und `harmonic`. Für die VU-Zeiger des zweiten Sets |
| `roll` | `speed_m_s` und Radius des Bandwickels bestimmen die Drehgeschwindigkeit. Anschlüsse am Rekorder müssen zum Wickel passen |
| `dock` | Schiff an einem aktiven `port:face` mit neutraler Einbaupose. `start`, `align`, `final`, `contact` und `locked` steigen streng an. `from_m`, `align_m` und `final_m` fallen streng ab. `lateral` und `attitude` gehen zum Endanflug auf null |

Die ganze Szene hat eine gemeinsame Bildzeit. Die Kamera kann bei jedem Schnitt wechseln. Jedes Bild lässt sich ohne Simulation der vorherigen Bilder auswerten. `inspect --frame N` liefert homogene 4×4-Matrizen einschließlich benannter Anker, Kamera und Zustände der Anschlüsse.

## Kamera und Schnitte

- Ein Shot benötigt `id`, `frames` ab 2 und `note`. Beim Aufruf von `run` ist das letzte Bild einer Einstellung `Start + frames - 1`. Ein Intervall `0:12` umfasst die Bilder 0 bis 11. Die Auswahl `--frames 0:12:3,18` ergibt 0, 3, 6, 9 und 18.
- `auto` beschreibt `target`, `radius` und einen Kameramodus. `hold`, `orbit`, `approach`, `depart`, `cross` und `crane` stehen zur Wahl. `fill` ist die gewünschte Füllung der schmalen Bildachse. `bias` verschiebt den Mittelpunkt in den Koordinaten des Ziels. `travel` wirkt bei Zu- und Rückfahrt relativ zur Distanz, bei Kran- und Querfahrt in Radien. Eine separate Hochformatoptik wird daraus berechnet. `portrait` kann eigene Parameter festlegen.
- `camera.keys` erlaubt 2 bis 64 Stützpunkte mit streng steigendem `t` von 0 bis 1. `eye`, `aim` und vertikaler `fov` in Grad sind erforderlich. `ev`, `roll`, `focus_m` und `iris_mm` sind weitere Möglichkeiten. Setze `focus_m` entweder überall oder nirgends. `iris_mm` ist der Eintrittspupillendurchmesser für die ganze Optik. `eye_on` und `aim_on` geben unabhängige Anker an. Eine manuelle Kamera braucht für Hochformat eigene `portrait.keys`.
- `subject` dient der Projektionsprüfung eines Punkts. `scout` prüft zusätzlich die Sichtbarkeit tatsächlicher Geometrie zu mehreren Zeitpunkten. `refs` dokumentiert Studien. `layer` bezeichnet bei einem eingebetteten Clip den nullbasierten Index in der unumsortierten `layers`-Liste eines Mischshots.

## Darbietungen und Figuren

Für [Statisten](Publikum.md) siehe `describe set.crowd@1`. Die Auswertung liefert `inspect.crowds` pro Objekt in dessen lokalen Koordinaten. `plan --timing` enthält die Zeitpunkte der ersten und letzten Schritte je Reihe.

Für `.mplate` gelten `schema plate` und `describe library.plate@1`. Der Header beschreibt das Archiv, die Objektparameter beschreiben die Platzierung und den Player. Für Skins oder Morphs verwende `describe library.actor@1`. Die [Anleitung für Figuren](Figuren.md) enthält Zeitbezug, Schwellwerte, Prüfungen und Beispielparameter.

## GLB

Nutze binäres [glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) mit eingebettetem Puffer und eingebetteten PNG- oder JPEG-Texturen. Die Laufzeit verarbeitet TRIANGLES, Node-Transformationen, Vertexfarben, Normalen und Metallic-Roughness-Materialien. Sie liest Grundfarbe, Normalen, Okklusion, Rauigkeit, Metallanteil und Emission. Texturkanal 0 kann für alle Karten verwendet werden. Eine Okklusionskarte darf Kanal 1 und einen eigenen Wrap-Modus haben. Alle übrigen Karten eines Materials brauchen kompatible Wrap-Modi. Unterstützt werden `KHR_materials_emissive_strength` und [KHR_materials_clearcoat](Klarlack.md).

`OPAQUE` und `MASK` sind zulässig. Die Alphaprüfung verwendet Vertexfarbe, Grundfarbe und `alphaCutoff`. Deckende Ausschnitte gelten für die Kamera und die Strahlen. Für einzelne `BLEND`-Materialien mit harten Konturen kann [prepare-glb](Figuren.md#transparenz-und-materialanpassungen) eine separate `MASK`-Kopie schreiben. Echte Teiltransparenz, Draco und externe Ressourcen benötigen vorherige Aufbereitung. Sparse-Accessors werden nur bei Morph-Deltas unterstützt. Grenzen pro GLB sind 256 MiB, zwei Millionen eingelesene Vertices über die Nodes und zwei Millionen Dreiecke. Pro Szene sind bis zu 128 importierte Materialien vorgesehen.

Der Import berücksichtigt [KHR_texture_transform](https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos/KHR_texture_transform) in der Reihenfolge Skalierung, Rotation und Versatz. Alle gemeinsam abgetasteten Karten eines Materials verwenden `TEXCOORD_0` mit derselben Transformation. Die Occlusion Map darf abweichen und `TEXCOORD_1` nutzen. `texCoord` innerhalb der Erweiterung hat Vorrang. Eine Normalenkarte darf bei gleichem Wrap-Modus ihren eigenen Maßstab und Versatz haben, wenn beide Skalierungen positiv sind, keine Drehung vorliegt und die Klarlackschicht keine eigene Normalenkarte hat. Damit kann ein Gewebe feiner als das aufgedruckte Muster sein.

Bei [Figuren](Besetzung.md) mit geteilten Stoffnetzen übernimmt der Import für eine indizierte Materialgruppe mit Normalen ohne Morph-Ziele nur die tatsächlich verwendeten Zeilen. Positionen und Hautgewichte werden gemeinsam umnummeriert. Alle Dreiecke bleiben erhalten. Vor der Verdichtung sind über alle Materialgruppen bis zu zwölf Millionen Quellzeilen zulässig, pro Positionsfeld höchstens zwei Millionen.

Zwei Texturarrays je Kanal reservieren jeweils bis zu 16 Megatexels. Die regulären Ebenen nutzen je nach Profil und Materialzahl bis zu 2048 Pixel pro Kante. Die größten Quellen erhalten bevorzugt eine separate Ebene mit bis zu 4096 Pixeln pro Kante. Bei gleicher Auflösung entscheidet die Reihenfolge der Materialien. Die Option `--atlas` begrenzt beide Auflösungen. Masken verwenden einen eigenen Atlas.

### Optionale Oberflächeneigenschaften

Ein Material in der GLB kann unter `extras.meridian` weitere optische Eigenschaften angeben. Die drei Einträge sind optional und haben den Standardwert 0. Die üblichen PBR-Werte bleiben für andere glTF-Programme erhalten.

| Feld | Bereich | Verwendung |
|---|---|---|
| `scatter_mm` | 0 bis 20 oder drei Werte | Als einzelne Zahl der bisherige Radius in Millimetern. Ein Array `[R, G, B]` wählt das [metrische Profil](Streuung.md) mit drei Streulängen. Je Kanal 0 oder 0,001 bis 20 mm. |
| `translucency` | Objekt mit `length_mm` und `strength` | [Gegenlicht](Streuung.md#gegenlicht-durch-einen-geschlossenen-körper) für geschlossene Körper. Drei Weglängen je 0 oder 0,001 bis 100 mm und ein Anteil von 0 bis 1. Erfordert `OPAQUE`. |
| `fiber` | 0 bis 1 | Gewicht gerichteter Glanzlichter. Die U-Achse der ersten UV-Koordinaten muss in Faserrichtung verlaufen. |
| `coat` | 0 bis 1 | Stärke einer glatten, spiegelnden Deckschicht für die rechteckigen Lichtquellen. |

Ein Material für lackiertes Holz kann etwa `"extras": {"meridian": {"coat": 0.32}}` enthalten. Werte für unterschiedliche Oberflächen gehören in deren jeweiliges Material. Die Berechnung und ihre Grenzen sind im [Renderer](Renderer.md) beschrieben.

Nach `ref-add --role mesh --bind` nutze das Asset `library.glb@1` mit `params.source` gleich der zurückgegebenen ID, `origin` gleich `authored`, `base` oder `center` und positivem `scale`. Kontrolliere Maße und Einbauort mit `study`, `compile` und einer Gegenansicht. Siehe das Beispiel [Bandmaschine](../projects/bandmaschine/studio/scene.yaml).
