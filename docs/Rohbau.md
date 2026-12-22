# Vom Foto zum begehbaren Rohbau

Wie hoch hängt das Dach über dem Wagen? Wie weit reichen die Leuchten? Wo könnte die Kamera für den Gegenblick stehen? Mit `blockout` kann ein Agent aus einer markierten Bildstudie ein erstes Set in Metern bauen und ohne GPU begehen. Dafür braucht er gerade Kanten, einen Höhenbezug und für jeden Bildpunkt eine begründete Annahme über seine Lage im Raum. Bei einem bereits gebauten Set ist die [Kameraprobe](Kameraprobe.md) über bekannte 3D-Punkte der kürzere Weg.

## Ein Beispiel aus dem Studio-Paket

Das [unbeschnittene Ausgangsbild](lark.png) stammt aus dem ersten Dreh. In der [Messdatei](../fixtures/laststop/lights.yaml) sind Kanten und markante Punkte dieses Bildes festgehalten. Aus dem Entwurf kennen wir zwei Maße. Das Rad hat 74 cm Durchmesser, die Leuchten liegen auf einer Höhe von 3,687 m. Der Rechner bekommt weder die Originalkamera noch das Modell. Die Abmessungen von verdeckten Teilen sind Schätzungen.

Führe in einer eingerichteten Kopie des Studios die folgenden Zeilen in PowerShell aus. Wähle für eine Wiederholung einen neuen Arbeitsordner. Die Bilder und Messtexte sind lokal vorhanden.

```powershell
$probe = '.work\licht'
New-Item -ItemType Directory -Path "$probe\foto" -Force | Out-Null
Copy-Item -LiteralPath docs\lark.png -Destination "$probe\foto\"
.\studio.cmd brief fixtures\laststop\Storyboard.md --images "$probe\foto" --id lightstudy --out "$probe\start" --json
.\studio.cmd schema blockout --json
.\studio.cmd blockout "$probe\start\brief.json" fixtures\laststop\lights.yaml --out "$probe\bau" --json
.\studio.cmd stage "$probe\bau\board.yaml" --cache "$probe\cache" --out "$probe\plan" --json
```

Öffne `bau/Blockout.html`. Vergleiche das Foto mit dem Entwurf. Wechsle zur räumlichen Ansicht, schwenke die Kamera und gehe zwischen den Bauteilen hindurch. Die Draufsicht hilft bei der Kontrolle der Tiefe. Die Datei verweist relativ auf das Bild im Studieneingang. Lasse diese Ordner beim Verschieben zusammen.

In dieser Probe entstehen acht Körper. Der vertikale Bildwinkel ergibt sich zu rund 57,59° gegenüber 58,3° beim Dreh. An der hinteren Radnabe und einer zurückgehaltenen Leuchte beträgt der größte Fehler 1,85 Pixel oder weniger bei 1920 × 1080. Diese beiden Kontrollen prüfen die Bildlage. Eine unbekannte Maßstabsänderung kann trotz guter Bildlage unentdeckt bleiben.

## Ein eigenes Foto vorbereiten

1. Verwende das vollständige, möglichst unverzerrte Bild. Die Rechnung setzt eine zentrierte Perspektivkamera, quadratische Pixel und aufrechte Architektur voraus. Beschnitt, extreme Weitwinkel, Panoramen und künstliche Bilder mit widersprüchlichen Fluchten können die Messung unbrauchbar machen.
2. Erzeuge [einen Eingang mit `brief`](LastStop.md). Übernimm die ID des Bildes aus `brief.json` als `source`. Lies die Pixel im Originalformat nach Berücksichtigung der EXIF-Ausrichtung ab. `[0, 0]` bezeichnet das Zentrum des linken oberen Pixels. X im Bild läuft nach rechts, Y nach unten. In der Welt zeigt Y nach oben.
3. Markiere je mindestens zwei räumlich getrennte, in Wirklichkeit parallele Kanten entlang der beiden rechtwinkligen horizontalen Richtungen. Trage ihre Endpunkte als `[x1, y1, x2, y2]` in `x_lines` und `z_lines` ein. Verwende möglichst lange Linien über das ganze Bild verteilt und ergänze `y_lines` für senkrechte Kanten. Bei schlecht bestimmbarer Brennweite hilft ein bekannter vertikaler Bildwinkel `fov` in Grad.
4. Wähle eine gut sichtbare Senkrechte für `scale`. `base` definiert den Ursprung am Boden, `top` den Punkt `datum` in `height_m` Metern Höhe. Nutze `basis: measured` für ein verlässliches Maß und `basis: assumed` für eine Schätzung. Die Angabe gilt nur für diese Senkrechte. Notiere jede weitere Annahme in der Messdatei.
5. Lege vor der Rechnung `max_error_px` und mehrere unabhängige Kontrollpunkte fest. Bei `checks` stammt die Raumposition aus der X- und Z-Koordinate bekannter Punkte sowie einer Höhe `level`. Nur der Vergleich nutzt den separat abgelesenen Wert `pixel`. Lass diese Pixel aus der Kalibrierung heraus.

### Tiefe und Volumen

| Eingabe unter `pins` | Geometrische Aussage |
| --- | --- |
| `{pixel: [618, 564]}` | Punkt am Boden bei Y = 0 |
| `{pixel: [380, 284], plane: 3.687}` | Punkt auf einer waagerechten Ebene in Metern |
| `{pixel: [735, 231], plane: light-a}` | Selbe Höhe wie `light-a` |
| `{pixel: [960, 478], x: nose}` | Gleiche X-Koordinate wie `nose` |
| `{pixel: [558, 535], z: origin}` | Gleiche Z-Koordinate wie der Ursprung |
| `{pixel: [508, 414], above: pump-a}` | Senkrecht über dem bekannten Fußpunkt `pump-a` |

`blocks` enthält achsenparallele Körper. Mit `at` und `opposite` bestimmst du gegenüberliegende Ecken im Grundriss. Bei `span: [Breite, Tiefe]` liegt der Mittelpunkt auf `at`. `base` und `top` sind absolute Höhen in Metern oder Namen von Punkten, deren Y-Koordinate gilt. Gib für `color` sechs Hexadezimalstellen als Zeichenkette an. Wähle mit `target` einen sichtbaren Körper vor der Kamera und mit `format` den gewünschten mittigen Bildausschnitt. Der Standard ist `16x9`.

## Mit der Messung weiterarbeiten

- Lies `ok`, `issues`, `controls` und `overlaps` aus `blockout.json`. Bei schlechter Kalibrierung oder Überschreitung der Toleranz überprüfe die Geometrie, die Zuordnung und den Maßstab. Geometrisch unlösbare Eingaben scheitern schon vor dem Bericht. Ein Lauf ohne Kontrollpunkte beweist keine Übereinstimmung an neuen Merkmalen.
- `plane_m_per_px` zeigt die größere der beiden lokalen Verschiebungen in Metern pro Pixel entlang der Bildachsen. Kamera, Maßstab und Ebene bleiben dabei fest. Ein Klick nahe dem Horizont kann in der Tiefe um einen halben Meter oder mehr verrutschen. Verwende dort bevorzugt sichtbare Oberkanten oder eine zweite Studie.
- `overlaps` meldet Paare, die sich auf jeder Achse um mehr als einen Millimeter überdecken. Das kann Absicht sein. Prüfe verdeckte Füße, Regalfächer und Verkehrswege im Grundriss. Bewegte Objekte bekommen später eine [eigene Durchfahrtsprobe](Abnahme.md).
- Bei Erfolg liefert `venue.yaml` das Set mit `kit.solid@1`. `board.yaml` dient als zweisekündige Kameraprobe. Das ursprüngliche Storyboard behält seine eigenen Zeiten und Aufträge. Übernimm belegte Maße und Positionen, ersetze die Körper durch detaillierte [Requisiten](Requisiten.md) und prüfe danach die Bilder aus weiteren Richtungen.

Die [zweite Messdatei](../fixtures/laststop/blockout.yaml) bezieht sich auf das [Vorplatzfoto von Nayuki](https://commons.wikimedia.org/wiki/File:Esso_gas_station_after_rain_%283970379878%29.jpg). Das externe Foto ist im Paket nur als Quellenverweis erfasst. Verwendet wurde eine 1280 × 889 Pixel große Fassung, mit einer angenommenen Durchfahrtshöhe von 4,5 m. Der Versuch ergab 14 Körper und maximal 5,66 Pixel Abweichung an drei zurückgehaltenen Bildpunkten. Verdeckte Tiefen und die absolute Größe bleiben offen. Die Messung entstand nach dem Film und diente der Erprobung des Werkzeugs.
