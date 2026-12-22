# Wiederholte Bauteile im Filmrenderer

Eine Bank am Fenster und dieselbe Bank unter dem Vordach können sich die Geometrie teilen. Jede behält ihren Standort, ihre Schatten und ihr eigenes indirektes Licht. Diese Option der Entwicklungsversion heißt `--instances`. Der normale Renderweg bleibt die Voreinstellung.

## Erst auf der CPU messen

Ein Beispiel mit sechzehn gleichen Bänken aus [NORDKAI](Nordkai.md) verwendet die Kameras aus dem Storyboard. Führe die Befehle im Studio-Stamm nach der Einrichtung aus. Wähle für den ersten Befehl einen frischen Ausgabeordner.

```powershell
$N = '.work/bankprobe'
$C = '.work/puffer'
.\studio.cmd stage fixtures/nordkai/arrival.yaml --out $N --cache $C --json
$p = "$N/sets/terminal"
.\studio.cmd compile $p --instances --cache $C --json
```

Unter `instances` stehen die Größen in Byte. `raster_bytes` umfasst die statischen Vertex-, Index- und gegebenenfalls zusätzlichen Koordinatenpuffer der normalen Aufnahme. `packed_bytes` berücksichtigt auch die Transformationen, Indexattribute und indirekten Zeichenbefehle der Variante. `saved_bytes` ist die Differenz. `light_bytes` bleibt separat. Eine Auswertung dieser drei unveränderten Sets ergibt folgende Zahlen.

| Set | Starre Objekte | Unterschiedliche Meshes | Normal | Geteilt | Ersparnis |
| --- | ---: | ---: | ---: | ---: | ---: |
| `arrival / terminal` | 54 | 39 | 86.224.608 | 73.517.244 | 14,74 % |
| `early / shop` | 81 | 63 | 79.484.484 | 77.802.352 | 2,12 % |
| `early / plaza` | 420 | 268 | 61.168.272 | 52.689.968 | 13,86 % |

Die Rechnung beschreibt einen Teil der GPU-Puffer eines geladenen Sets. Texturen, Strahlensuche, Licht, bewegte Teile, Bildziele und Treiber belegen zusätzlich Speicher. `enabled: false` bedeutet, dass es keine Wiederholungen gibt oder der Zusatzaufwand die Ersparnis aufzehren würde. Dann verwendet die Aufnahme den normalen Weg.

## Zwei Bilder gegeneinander prüfen

```powershell
.\studio.cmd frame $p --frame 0 --profile draft --cache $C --out "$N/normal.png" --json
.\studio.cmd frame $p --frame 0 --profile draft --instances --cache $C --out "$N/geteilt.png" --json
```

Prüfe insbesondere Streulicht im Schatten, Kanten, Spiegelbilder, schaltbare Leuchten und Gebrauchsspuren. Verwende für `anchors`, `produce`, `render`, `status`, `resume`, `review` und `run` dieselbe Wahl. Die Bildschlüssel sind getrennt. Das vorberechnete Licht kann bei unveränderter Geometrie und identischen Einstellungen weiterverwendet werden. Für `bake` ist keine zusätzliche Option nötig.

## Was tatsächlich geteilt wird

- Nur starre Kopien mit identischem Mesh-Schlüssel teilen ein Rastermodell. Unterschiedliche Varianten, animierte Teile und Darsteller bleiben getrennt. Die vollständige Welt bleibt für Lichttransport, Reflexionsstrahlen, Sicht- und Abstandsprüfungen erhalten.
- Der Tiefen- und der Farbpass verwenden dieselben Transformationen. Der Vertex-Shader transformiert lokale Vertices mit doppelter Genauigkeit und liest das Licht über die ursprüngliche Vertexnummer. Die bisherigen Materialkoordinaten bleiben erhalten.
- Eine Einreichung pro statischem Durchgang (`submissions_per_pass`) kann mehrere indirekte Befehle (`commands_per_pass`) enthalten. Direkt aufeinanderfolgende identische Kopien teilen einen Befehl. Weiter auseinanderliegende Wiederholungen teilen Daten, behalten aber die Reihenfolge der Dreiecke bei. So bleiben auch übereinanderliegende Flächen geordnet.
- Der optionale Pfad braucht zwei im Vertex-Shader lesbare Speicherblöcke, mindestens zehn Bindepunkte und ausreichend große einzelne Blöcke für die Licht- und Platzierungsdaten. Bei einer Grenzüberschreitung meldet der Renderer den Grund. Lass `--instances` dann bei allen Aufrufen weg.

`tests/test_instances.py` vergleicht auf der CPU die Reihenfolge und die Zuordnung aller Attribut- und Lichtdaten einer gemischten Szene. Die optionale GPU-Probe prüft drei Zeiten mit Regen, Bewegung und Stromkreisen vor der Belichtung, nach der SDR-Ausgabe und in PQ. Prüfe neue Geräte mit einem kurzen Ausschnitt. Abhängig vom Treiber können Rundungsunterschiede auftreten. Eine Speicherersparnis garantiert keine kürzere Renderzeit.
