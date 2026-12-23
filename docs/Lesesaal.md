# Ein Lesesaal für fünf Einstellungen

[Magazin West](../fixtures/nah/Lesesaal.md) ist ein Beispiel mit je zwei Sekunden für die Totale, die Regalwand, einen Messinggriff, das rechte Fenster und den Blick zurück zur Tür. Die zehn Sekunden bei 24 Bildern pro Sekunde nutzen ein gemeinsames Set. Das Beispiel braucht zum Aufbau nur die fünf Bildbeschreibungen und das Studio.

```powershell
.\studio.cmd design fixtures\nah\Lesesaal.md --id lesesaal --out .work\saal --preview-height 270 --json
.\studio.cmd preview .work\saal\shoot\sets\set --frames 24,72,120,168,216 --height 540 --samples 16 --rays 128 --atlas 1024 --shutter 144 --out .work\saal.png --json
```

Der erste Aufruf erzeugt ein Szenenbuch mit CPU-Studien. Öffne `.work\saal\Design.html` und vergleiche es mit den Filmbildern des zweiten Aufrufs. Für den [Softwarebetrieb](Softwarebetrieb.md) steht `--llvmpipe` vor `preview`. Die Studien zeigen die Aufteilung, die Filmkamera liefert unter anderem das Glas und die Spiegelungen.

## Architektur und Ausstattung

`setting: archive` wählt den Saal. `architecture: archive` erlaubt denselben Bau mit der Ausstattung eines anderen Innenraums. Für die Hallenform bisheriger Archivaufträge wähle `architecture: works`. Lass eine alte, gesetzte Szene für einen exakten Vergleich im zugehörigen Studiostand. Die Umstellung betrifft den Neubau durch `design`.

| Regie | Wirkung |
| --- | --- |
| `room: [8.8, 9.4, 3.78]` | Breite, Tiefe und Höhe in Metern. Rückwand, Fensterlaibungen, Türen und feste Schränke bleiben außerhalb der frei belegbaren Bodenfläche. |
| `shelf_fill: 0.78` | Füllung zwischen 0 und 1. Das Studio verteilt Buchreihen und Kartons auf ganze Abschnitte. Der Wert gibt die gewünschte Füllung an. |
| `shelf_lights: false` | Schaltet die Leuchten an der Regalwand aus. Die Schirme bleiben im Modell. Die Tischlampe hat ihren eigenen Schalter. |
| `windows: false` | Schließt die seitlichen Wände. Nimm die Fensterziele aus dem Auftrag. |
| `courtyard: false` | Lässt beide Straßenzüge weg. Die Fenster können offen für den Blick in den Himmel bleiben. Ein Hof setzt Fenster voraus. |
| `density: bare` | Ohne Ergänzung durch die normale Raumausstattung. Die Fächer bleiben standardmäßig leer. Ein gezielt genannter Gegenstand und sein nötiger Unterbau bleiben möglich. |

Im normalen Archiv steht ein Holztisch mit einem Hocker vor dem Katalog. Im [Aufstellungsplan](Anordnung.md) steht dafür `basis: context`. Ein ausdrücklich genannter oder gemessener Hocker erhält seine eigene Anweisung. Zusätzliche Schränke lassen sich weiterhin mit `drawers` bestellen. Wer eine bestimmte Zahl braucht, gibt sie mit `count` an. Beim Blick durch die Sprossenfenster stehen dort Gebäude mit separaten Fensterrahmen, Balkonen, Dachaufbauten und seitlichen Flügeln. Abends wechseln einzelne Scheiben auf leuchtende Flächen. Der Hof dient der Sicht aus dem Saal. Für eine Fahrt auf Straßenhöhe braucht der Agent einen eigenen Außenaufbau.

## Ziele und Sichtprobe

| Ziel in `shots` | Bildbeschreibung |
| --- | --- |
| `hall:center` | Totale im Lesesaal |
| `hall:shelves` | Seitliche Fahrt an der Regalwand |
| `hall:index` | Detail des Katalogfachs |
| `hall:right_window` oder `hall:left_window` | Blick am Sprossenfenster |
| `hall:entrance` | Rückblick zur Eingangstür |

Benenne bei einem Blick auf das Gebäude das Bauteil einzeln. Enthält die Einstellung zugleich lose Requisiten, gib das Ziel gegebenenfalls ausdrücklich an. Bei einer Regie für [Magazin West](../fixtures/nah/Lesesaal.md) sieht das etwa so aus.

```yaml
setting: archive
shelf_fill: 0.51
objects:
  stool: {beside: table, side: left}
shots:
  shot-004: {target: "hall:left_window"}
```

Speichere diese Datei als `.work\west.yaml` und ergänze beim ersten Aufruf `--guide .work\west.yaml` mit einem neuen Ausgabeordner. Die Messwerte findest du in `design.json` unter `room_checks`. Das Studio prüft pro Bild und Format 391 gleichmäßig verteilte Sehstrahlen am Bildzeitpunkt. Für die vier Detailziele wird jeweils ein Bereich abgegrenzt. Der nächste Treffer muss dort liegen. Beim Fenster zählt der Durchblick durch die Öffnung. Mauer und Sprossen verdecken Teile davon. Die Totale hat keine Mindestfläche für ein Bauteil.

- `minimum` ist der kleinste Anteil im Verlauf der Einstellung. `weakest` benennt den ersten entsprechenden Bildindex, beginnend bei 0.
- Unter 2,4 Prozent erscheint `room_visibility` in `analysis.review`. `first_failures.feature` nennt den ersten betroffenen Bildindex.
- Am Fenster zählt `court_minimum` die sichtbaren Treffer auf dem zugehörigen Hof. `no_court` meldet, dass über die gesamte Einstellung kein Strahl den vorhandenen Hof durch die Öffnung traf.
- Prüfe das schwächste Bild auch im Film. Schärfe, Spiegelungen, Scheibenbelag und Bewegungsunschärfe können etwas verdecken. Eine sichtbare Schubladenfront allein belegt die Lesbarkeit der Nummer noch nicht.

## Vorlagen und Grenzen

Als visuelle Orientierung für Holz, Regale und Fenstereinteilung dienten Aufnahmen der [Blackstone Library](https://www.silverpetrucelli.com/blackstone-library-branford) und der [Universität Oxford](https://www.philosophy.ox.ac.uk/the-ppe-centenary-visiting-professorship-lectures). Maße und Aufteilung sind ein eigener Entwurf. Die Geometrie, die Buchrücken, die Türbeschläge und die Nummernschilder entstehen im Code. Das Beispiel enthält keine Bilddatei dieser Gebäude. Für ein konkretes Vorbild liefere die [Bildquellen, Maße und Kontrollen](Weltenbau.md#was-ein-agent-aus-den-fotos-übernehmen-kann) getrennt mit.

Der Grundriss ist rechteckig, die Tür geschlossen. Die gebauten Buchreihen und die Schlüssel gehören zur Architektur. Für einen herausgezogenen Band, einen bewegten Schlüssel oder eine Hand am Griff braucht die Einstellung ein eigenes Objekt. Die Figur und eine eventuelle Bildaufbereitung liefert der ausführende Agent extern.
