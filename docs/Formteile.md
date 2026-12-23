# Formteile und Oberflächen

Wie bekommt eine vorhandene Szene gefalzte Kanten, offene Radhäuser und Emaille, während der Wagen dieselbe Kurve fährt? In [LAST STOP](LastStop.md) genügt dafür eine Zeile im [Set](../fixtures/laststop/lark.yaml).

```yaml
detail: {}
```

`stage` liest die Zeile auf oberster Ebene der Set-Datei. Lässt du sie weg, behalten die Bauteile ihre angegebenen Versionen. Das Ergebnis des Durchlaufs steht explizit in `sets/<ort>/studio/scene.yaml`. Der Renderauftrag braucht nur dieses aufgelöste Set. Die ursprüngliche Bauanleitung bleibt separat erhalten.

## Den Aufbau kontrollieren

1. Plane die Einstellung zuerst mit den benötigten Maßen, Ankern und Bewegungen. Lege für Dinge, die Platz brauchen, `place` oder `surfaces` mit Freizonen an. Freihändig gesetzte `objects` gehören bei Bedarf zusätzlich in eine [Durchfahrtsprüfung](Abnahme.md#eine-einfahrt-vor-dem-render-prüfen).
2. Ergänze `detail: {}` und baue in einen neuen Ordner. Betrachte `sets.<ort>.detail.parts` in `stage.json`. Pro bearbeitetem Bauteil stehen dort Rezept, Eingriffe und Dreiecke davor und danach. `stock` und `result` enthalten die gemessenen lokalen Grenzen `lower_m` und `upper_m` und die belegbaren Flächen unter `finish_slots`. `translation_m` führt verschobene lokale Objektursprünge in Metern auf. Ein leeres Objekt bedeutet, dass keiner gewandert ist. Höhe und Außenmaße können sich trotzdem ändern.
3. Vergleiche `placements`, `surfaces`, Durchfahrt und die projizierten Zielpunkte. Ein unveränderter Objektursprung garantiert keine identische Kamera. Bei automatischer Kamerawahl können die neuen Außenmaße die Wahl beeinflussen. Vergleiche für einen kontrollierten Versuch auch die fertigen `shots` und Objektbewegungen, prüfe die Kameraabstände und halte Zeit, Licht, Blende und Renderprofil fest.
4. Übernimm für einen Anschluss die neue `stage.json` mit `--match` und bei fortlaufender Handlung `--carry`. Ein Set mit geänderter Geometrie hat eine eigene Signatur. Den zweiten Dreh auf denselben Materialstand bringen.

Öffne im lokalen `Plan.html` unter der Zeitleiste **Formteile und Materialien**. Wähle eine ID, vergleiche Maße und Materialnamen und nutze **Im Grundriss zeigen**. Die violette Kontur zeigt das Bauteil am Anfang der Szene. Ist der Fußabdruck nur eine Linie, bleibt die Markierung deaktiviert. Bei Bewegungen gilt die Höhe der Kamera am gewählten Filmbild.

Eine feinere Einstellung kann so aussehen. Verwende bei `keep` die tatsächlichen IDs der expandierten Szene.

```yaml
detail:
  geometry: true
  materials: true
  edge_mm: 2.4
  lock_layout: true
  keep: [pickup, front, rear]
```

- **Form.** `geometry` wählt explizit registrierte Folgemodelle mit demselben Parameterschema und denselben Anschlüssen. Bei `layby` haben `pickup`, `axle`, `tyres`, `pump`, `neon`, `marquee`, `stock`, `oil`, `garage` und `canopy` ein solches Paar von `@1` zu `@2`. Zu einem Folgemodell gehören seine eigenen Materialien. Versionen desselben bewegten Verbunds gemeinsam prüfen.
- **Kanten.** Für weitere starre Generatoren gilt `edge_mm` als gewünschter Rundungsradius für geeignete Quader. Das Studio begrenzt ihn auf 18 Prozent der kürzesten Seite. Dünne Bleche, Stücke mit eigenen Texturkoordinaten, rechteckige Lichtflächen und Glas bleiben erhalten. `edge_mm: 0` in `detail` schaltet diese automatischen Kanten ab. Formteile haben weiterhin ihre eigenen Radien.
- **Material.** `materials` steuert die Ersetzungen an vorhandenen Flächen, wenn der Durchlauf kein Folgemodell einsetzt. Für einen reinen Materialtest verwende `detail: {geometry: false}`. Für einen vollständig vorgegebenen Materialvergleich verwende `finish_map` direkt am Objekt.
- **Platz.** Bei `lock_layout: true` setzt das Studio die X- und Z-Ursprünge des ersten gültigen Aufbaus fest, misst die neuen Formen und richtet ihre Unterseite wieder auf dem Boden oder Regal aus. Eine Kollision im Platzierungsplan bricht den Bau ab. `false` erlaubt eine neue Packung innerhalb derselben Zonen. Manuelle Marken und gesperrte Flächen bleiben bindend. Passte schon die Ausgangsform nicht hinein, kann die kleinere neue Version trotzdem passen. Dann steht die alte Fehlermeldung unter `source_layout_error` und `translation_m` ist `null`.
- **Ausnahmen.** `keep` und bereits vorhandene `finish_map`-Angaben schützen ein Objekt vor dem gesamten automatischen Durchlauf. Ein ausdrücklich gesetzter positiver `edge_mm`-Wert am Bauteil bleibt erhalten. Externe Modelle erhalten keine automatische Änderung.

## Flächen zuweisen

```powershell
.\studio.cmd catalog --assets "layby.pump@1,layby.pump@2,kit.punch@1,kit.letters@1,kit.slab@1" --out .work\teile --json
.\studio.cmd describe kit.punch@1 --json
```

Öffne `Katalog.html` und wähle den Materialnamen auf der linken Seite der Zuordnung. In `catalog.json` liefert `refinement` die nächste Bauart und `finish_slots` die verfügbaren Flächen des gezeigten Beispiels. Die CPU-Ansichten bleiben bei einer Auswahl gleich. Kopiere das Ergebnis als YAML und rendere es im Licht deines Sets. Bei anderer Ausstattung sind die tatsächlichen `finish_slots` aus `compile` maßgeblich. Eine fehlende Quelle ist ein Fehler.

```yaml
objects:
  - id: gehause
    asset: kit.solid@1
    pos: [0, 0.21, 0]
    params: {size: [0.72, 0.42, 0.28], surface: enamel, color: "296866"}
    edge_mm: 7
    finish_map: {enamel: porcelain}
```

Eine Zuordnung gilt für alle Flächen dieses Quelltyps an genau diesem Objekt. Alle Paare greifen gleichzeitig. Farbe und Maße bleiben gleich. `edge_mm` wirkt bereits bei der Erzeugung. `finish_map` kann danach auch eine starre `.mprop`-Datei neu belegen. `freeze --props` speichert die geformten, belegten Dreiecke mit ihren lokalen Ankern.

| Vorhandene Fläche | Automatische Wahl | Sichtprobe |
| --- | --- | --- |
| `carpaint` | `lacquer` | Schmaler Lichtsaum über breiterer Reflexion, Spritzer am Schweller |
| `enamel` | `porcelain` | Emaille mit Durchrieb an der umgelegten Kante |
| `chrome` | `brightwork` | Poliertes Metall, feine Kratzer im Glanz |
| `gum` | `vulcanized` | Matte Profilblöcke, kleine nasse Spitzlichter |
| `livery` | `pressed` | Lackiertes Blech mit unregelmäßiger Alterung |
| `walnut` | `hardwood` | Holzmaserung längs der lokalen X-Achse |

Für Faltschachteln und Dosen gibt es außerdem `cardstock` und `tinplate`. Das Studio trifft die automatische Auswahl anhand der eingebauten Materialnummern. Aus einem beliebigen grauen Quader lässt sich die tatsächliche Werkstoffart nicht verlässlich ermitteln. Gib für solche Flächen eine Zuordnung vor. Schriftaufdrucke, Lampen, Wasser und Glas haben eigene Aufgaben und bleiben geschützt.

## Eine Stelle im Bild messen

Wie findest du heraus, ob der Glanz am Griff vom Metall oder vom Gummi kommt? Nutze den [Setbesuch](Setbesuch.md#sehen-und-messen) oder gib die Bildpunkte im Studio an. Für diese Probe genügt die CPU. Die Dateien entstehen unter dem gewählten Arbeitsordner.

```powershell
$probe = '.work\materialprobe'
.\studio.cmd stage fixtures\laststop\board.yaml --out "$probe\dreh" --cache "$probe\cache" --json
$ort = "$probe\dreh\sets\lark"
.\studio.cmd inspect $ort --frame 139 --height 1080 --pixel 640 108 --pixel 1440 638 --pixel 420 660 --surface-map "$probe\139.npz" --cache "$probe\cache" --json
```

`--pixel X Y` ist wiederholbar. Pro Aufruf lassen sich bis zu 256 Punkte angeben. Zähle ab null von links oben im unbeschnittenen Bild. `--height` bezeichnet wie beim Rendern die kurze Kante. Die Vorgabe ist 1080. Nutze `--portrait` für die zweite Kamera. `--frame` bezieht sich auf das aufgelöste Set. Die drei Beispiele liegen im gleichen Querformatbild.

| X | Y | Objekt | Material |
| --- | --- | --- | --- |
| 640 | 108 | `regular` | `porcelain` am roten Gehäuse |
| 1440 | 638 | `regular` | `vulcanized` am Griff |
| 420 | 660 | `pickup` | `lacquer` an der Tür |

Unter `surfaces.samples` stehen Objekt, Rezept, Dreieck, lokale und weltweite Position in Metern und die zur Kamera orientierte Flächennormale. `material` nennt die fertige Oberfläche. `finish_slot` liefert den Quellnamen für `finish_map`. Dadurch kannst du auch eine bereits geänderte Fläche erneut bearbeiten. Bei einem geschützten Material bleibt der Eintrag `null`. Bei einem Fehltreffer ist `object` gleich `null`.

`--surface-map` schreibt unabhängig von einzelnen Proben eine neue NPZ-Datei. Das Materialraster enthält je Bildpunkt eine Objektkennung, eine Materialnummer und die ursprüngliche Zuordnung. Das folgende Beispiel liest den Griff aus.

```python
import json
import numpy as np

with np.load(".work/materialprobe/139.npz", allow_pickle=False) as data:
    meta = json.loads(data["metadata"].item())
    x, y = 1440, 638
    ident = int(data["object_id"][y, x])
    if ident:
        code = str(data["material_id"][y, x])
        source = str(data["finish_slot"][y, x])
        print(meta["objects"][str(ident)], meta["materials"][code], meta["slots"].get(source))
```

`object_id` ist eine vorzeichenlose 16-Bit-Zahl. 0 bedeutet Hintergrund. `material_id` und `finish_slot` verwenden jeweils acht Bit. Material 0 ist eine gültige Farbe. Bei `finish_slot` bedeutet 255, dass die Fläche geschützt ist. Vergleiche zwischen zwei Builds über die Objektnamen. Die numerische Objektkennung gilt nur zusammen mit der Tabelle in `metadata`.

Die Messung verwendet die erste Oberfläche im Pixelzentrum zum ganzzahligen Bildzeitpunkt. Sie überspringt Druckauflagen, separate Fensterscheiben, Wetter und Partikel. In der Spiegelung einer Leuchtreklame triffst du auf den nassen Boden. Bei Unschärfe, Bewegung und schmalen Kanten können mehrere sichtbare Oberflächen zum endgültigen Farbwert beitragen. Prüfe deshalb Nachbarpunkte und vergleiche die fertige Aufnahme.

`--pixel` berücksichtigt auch Skelett, Morph-Ziele und ausgeschnittene GLB-Texturen. `material_name` nennt den Materialnamen aus der GLB-Datei, sofern er vorliegt. Treffer auf benannten Objekten enthalten eine [Kontaktmarke](Kontakt.md) unter `pin`. `--surface-map` ist auf starre Sets beschränkt und behandelt maskierte Dreiecke als geschlossen. Bei bewegten Videoebenen nutze `proxy --guides` und `probe` für die Objektkennung.

## Formen aus Maßen

Maße in `params` sind Meter, die Vorderseite liegt in Richtung +Z. Jedes der acht Rezepte hat ein ausführbares Standardbeispiel. Rufe `describe` für Grenzwerte und Anker auf.

| Rezept | Eingabe und Verwendung |
| --- | --- |
| `kit.press@1` | Gepresstes Gehäuse mit `size`, Eckenradius `corner` und Umbug `edge`. |
| `kit.punch@1` | Dasselbe mit echten Durchbrüchen. `holes` enthält je Öffnung `[x, y, Breite, Höhe, Radius]` am engsten Querschnitt. Die Anschlüsse heißen `opening1`, `opening2` usw. |
| `kit.loft@1` | Gerundete Karosserie. `sections` enthält aufsteigend `[z, Breite, Höhe, Radius, x, y]`. `ends: false` lässt die Enden offen. |
| `kit.turn@1` | Drehteil um Z. `stations` enthält aufsteigend `[z, Außenradius]`. `bore` ist der Radius der durchgehenden Bohrung. |
| `kit.belt@1` | Außen umlaufender Riemen. `wheels` enthält `[x, y, Kontaktradius]` gegen den Uhrzeigersinn, von +Z gesehen. Die Räder selbst separat ergänzen. |
| `kit.letters@1` | Erhabene Großbuchstaben aus druckbarem ASCII. Die Rückseite sitzt bei Z = 0. `height` und `depth` steuern die Abmessungen. |
| `kit.neon@1` | Glasrohr entlang `points` in XY mit Biegeradius `bend` und Abstand `stand` zur Rückwand. Für einen Ring den Startpunkt wiederholen. Als eigenes Objekt in den Lichtkreis aufnehmen. |
| `kit.slab@1` | Platte mit Oberseite bei Y = 0. `surface: sealer` für versiegelten Beton, `hardwood` für eine Werkbank. Bei Beton enthält `tracks` je Spur `[x, seitliche Auslenkung, Reifenbreite]` entlang Z. |

```yaml
objects:
  - id: blende
    asset: kit.punch@1
    pos: [0, 1.24, 0]
    params:
      size: [0.8, 0.46, 0.058]
      corner: 0.058
      edge: 0.009
      holes: [[-0.18, 0, 0.22, 0.13, 0.023], [0.18, 0, 0.22, 0.13, 0.023]]
      surface: pressed
      color: "135555"
  - id: marke
    asset: kit.letters@1
    attach: blende:front
    pos: [0, -0.148, 0]
    params: {text: OIL, height: 0.073, depth: 0.011, surface: tinplate}
  - id: boden
    asset: kit.slab@1
    seed: 33
    params:
      size: [4.6, 0.1, 5]
      stains: 15
      tracks: [[-0.72, 0.045, 0.23], [0.72, 0.045, 0.23]]
```

## Was bei der Aufnahme noch gerechnet wird

Beim Bauen entstehen Schnitte, Kanten, Profile und Wickelwege. Die Änderung der Flächennormalen pro Meter liefert an den neuen Beschichtungen ein Maß für die Krümmung. So kann an der Außenseite einer Falz mehr Metall durchscheinen. Bei einer Drehung reisen die lokalen Koordinaten mit dem Teil. Form und Verteilung der Flecken sowie die seitliche Lage der Reifenspuren entstehen vorab im Raster der Platte. Bei der Aufnahme berechnet der Shader aus diesen Werten, dem Blickwinkel, dem Regen und dem Licht die jeweils sichtbaren Poren, Tropfen und Spiegelungen. Die Reifenspuren auf `kit.slab` sind vorgegebene Gebrauchsspuren. Eine Fahrzeugbahn erzeugt sie nicht automatisch.

Zur Sichtung gehören flache Lichtwinkel, ein Gegenschuss und zwei benachbarte Bilder in Bewegung. Prüfe, ob die Kontur sauber ausläuft, ob die Kratzer bei einer Drehung am Blech bleiben und ob eine Röhre nach dem Ausschalten noch als Körper sichtbar ist. Der [Setbesuch](Setbesuch.md) zeigt eine vereinfachte Materialvorschau. Für den Glanz und die Glaswirkung zählt das Filmbild.
