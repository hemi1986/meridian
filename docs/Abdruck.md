# Feuchte Abdrücke

Eine nasse Sohle auf einer Stufe, ein abgestellter Becher oder ein Handschuh an einer Tür können eine Spur auf einer ebenen, **undurchsichtigen** Oberfläche hinterlassen. Der Abdruck folgt dem tragenden Bauteil.

## In drei Bildern prüfen

Die [Nabe](../fixtures/impression.yaml) sinkt auf eine Werkbank und wird wieder angehoben. Die Bohrung in der Mitte bleibt trocken. Im ersten Bild wandert der Schatten des ankommenden Rings noch über das Holz.

```powershell
.\studio.cmd compile fixtures/impression.yaml --json
.\studio.cmd inspect fixtures/impression.yaml --frame 71 --height 180 --pixel 160 90 --json
.\studio.cmd preview fixtures/impression.yaml --frames 6,21,58 --columns 3 --height 270 --cell 480 --samples 12 --atlas 1024 --rays 64 --shutter 100 --instances --out .work/Werkbank.jpg --json
```

Die ersten beiden Befehle laufen auf der CPU. Mit [Mesa](Softwarebetrieb.md) kann auch `preview` auf der CPU laufen. Der Kontakt reicht im Beispiel von 13,75 bis 26,25 Bildern. Auf der Fläche von rund 157 cm² sieht man in Bild 58 noch einen Teil der Feuchtigkeit. Der Schatten ist dann mit der Nabe weitergewandert.

## Eigener Drehort

1. Stelle das trockene Set mit den tatsächlichen Bewegungen fertig. Prüfe Rutschen und Abstand mit [Kontaktmarken](Kontakt.md). Wähle eine freie Ansicht der Stelle, etwa nach dem Abheben. Die Kamera blickt auf die Seite, die später nass wird.
2. Ermittle mit `inspect SET --frame N --height H --pixel X Y --json` die Stelle etwa in der Mitte der künftigen Spur. Kontrolliere Objekt, Position und Normale in `surfaces.samples`. Kopiere das vollständige `pin` nach `support`. Eine neu modellierte Auflage braucht eine neue Marke.
3. Ergänze einen Eintrag in `environment.impressions` des Sets. `source` bezeichnet **ein Objekt** im Set, etwa den animierten Stiefel. Bei einem Rig werden die Dreiecke mit den Gewichten der Gelenke und den Formänderungen der jeweiligen Zeit verformt. Bei einer Baugruppe müssen die tragenden Teile einzeln benannt werden.
4. Übernimm aus dem folgenden Beispiel nur die passenden Parameter. Die Marke gehört zur konkreten Werkbank. Zeiten zählen ab null in der **lokalen Zeit des Drehorts**. Ein Gegenschnitt in eine andere Welt verbraucht in diesem Set keine Bilder.

```yaml
impressions:
- id: rim
  source: hub
  support:
    object: board
    triangle: 4
    weights: [0.4979138310174699, 0.0015275471331121404, 0.500558621849418]
    side: 1
    mesh_sha256: f7e98aa9b06a529dd3d3a668c9216de4e6de30b127a64b7b87801e3f6d60fa51
  start: 10
  stop: 31
  substeps: 4
  size_m: 0.26
  resolution: 256
  reach_mm: 0.35
  strength: 0.96
  half_life_s: 2.9
```

| Feld | Bedeutung |
| --- | --- |
| `start`, `stop` | Erstes erfasstes Bild und exklusive Endgrenze. Nach dem Ende trocknet die Spur weiter. |
| `substeps` | 1 bis 8 gleichmäßig verteilte Proben pro Bild. Pro Spur sind insgesamt bis zu 128 Proben möglich. |
| `size_m` | Kantenlänge des Quadrats um die Marke in Metern. Bei einem Profil mit 30 cm Länge sind etwa 40 cm ein guter Anfang. |
| `resolution` | 128, 256 oder 512 Zellen pro Kante. Teile die Kantenlänge in Millimetern durch den Wert, um die Rasterweite zu erhalten. |
| `reach_mm` | Abstand der Kontaktzone beiderseits der gewählten Ebene in Millimetern. Die Nabe hat eine schmale Fase. Ein kleiner Wert hält die Bohrung und den Übergang scharf. |
| `strength` | Maximale Feuchtigkeit von über 0 bis 1. |
| `half_life_s` | Zeit in Sekunden bis zur Halbierung nach dem letzten belegten Zeitschritt. |

## Zurückspulen und trocknen

Der CPU-Durchlauf projiziert die tatsächlichen Dreiecke in ein vordefiniertes Quadrat auf der Auflage. Für jeden Zellmittelpunkt werden Tiefe und Anwesenheit des Empfängers geprüft. Jedes Bit im Zwischenspeicher steht für eine Kontaktzeit. Der Shader sucht zum Zeitpunkt einer Kameraprobe die letzte gültige Berührung. So bleiben Einzelframes, beide Filmformate und ein nach einer Pause fortgesetzter Film unabhängig von der Reihenfolge. Eine erneute Berührung frischt die belegten Stellen auf. Bei mehreren Abdrücken zählt an jedem Ort der höchste Wert.

Der Werkstoff dunkelt ab, wird glatter und zeigt abhängig von der Blickrichtung andere Reflexe. Regen und bereits vorhandenes Wasser behalten die jeweils stärkere Wirkung. Schatten und Fugen bleiben an der wirklichen Geometrie. Die vorab berechnete indirekte Beleuchtung bleibt unverändert. Ein Abdruck trägt weder Höhe noch Flüssigkeitsvolumen und erzeugt keine Strömung.

## Messwerte für die Abnahme

`compile --json` schreibt die Messungen auch ins lokale Projektmanifest. Prüfe unter `impressions` jeden Auftrag.

- `printed_cm2` ist die Vereinigung der jemals berührten Zellen. `contact_frames` zeigt die tatsächlichen Kontaktzeiten, einschließlich Zwischenbildern. Bei leerer Liste zuerst Animation, Orientierung der Marke und Größe des Ausschnitts prüfen.
- `sampled` enthält pro Zeitpunkt die momentane Kontaktfläche `touching_cm2` und die Höhe des tiefsten Modellpunkts über einer belegten Rasterzelle. `lowest_vertex` nennt das Minimum des ganzen Intervalls. Die Höhe ist in Millimetern und auf der gewählten Seite positiv. Ein negativer Wert kann auf Eindringen hinweisen. `null` bedeutet, dass kein geprüfter Eckpunkt über dem erfassten Teil der Auflage lag. Ein großes Dreieck kann trotzdem einen Teil der Fläche berühren. Diese Messung prüft die Eckpunkte zu den gewählten Zeiten. Schmale Kanten und Momente dazwischen können ihr entgehen.
- Bei `at_border` reicht mindestens eine belegte Zelle bis an den äußeren Rand. Vergrößere das Quadrat oder verschiebe seinen Mittelpunkt und prüfe erneut. `texel_mm` und `bytes` geben Auflösung und Speicher des Zeitrasters an.
- `inspect --frame N --json` liefert zusätzlich `peak` und `equivalent_cm2`. Letzteres ist die mit der verbliebenen Feuchtigkeit gewichtete Fläche im gewählten Bild. Vor dem ersten Kontakt sind beide Werte null.

## Grenzen

Bis zu acht Felder sind pro Set möglich. Das größte belegt 4 MiB auf der Grafikkarte. Nutze ebene, starre Bauteile. Eine bewegte Plattform darf sich verschieben und drehen. Die Oberfläche wird im Bereich von 0,55 mm um die Trägerebene erfasst. Eine gekrümmte Stufe, eine nachgebende Matratze oder ein Steinweg brauchen eine andere Übertragung. Die Rasterung verwendet opake Dreiecke. Aufgedruckte Schichten und Flächen mit Alphatest werden ausgelassen. Videoplatten, Partikel, durchsichtige Scheiben und Wasserflächen aus getrennten Renderdurchgängen nehmen keine Spur auf. Sehr dünne Rillen brauchen ein dichteres Raster. Bei langen Fahrten die tatsächlichen Kontaktphasen in einzelne Felder teilen.
