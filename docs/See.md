# NAGI · Der letzte Anleger

Ein Steg, ein Torii im Wasser, ein Gewitter in der Ferne. Dieses [Storyboard](../fixtures/shore/Storyboard.md) ergibt fünf Einstellungen an einem Ort. Bei 24 Bildern pro Sekunde liegen zwischen erster und letzter Klappe zwölf Sekunden.

## Erste Aufnahme

Starte im Studio-Ordner. Für den Entwurf und die Prüfung des Drehplans genügt die CPU.

```powershell
.\studio.cmd design fixtures/shore/Storyboard.md --id nagi --out .work/nagi --json
.\studio.cmd produce .work/nagi/shoot/production.yaml --plan-only --json
.\studio.cmd inspect .work/nagi/shoot/sets/set --frame 24 --json
```

Öffne `.work/nagi/Design.html`. Die kleinen CPU-Ansichten helfen bei der Kamerawahl. Für die optische Prüfung rendere mit dem Filmrenderer. Der Schalter `--gpu-duty 14` begrenzt das Zeitbudget der Grafikbefehle. Kurze Lastspitzen bleiben möglich. Für eine Aufnahme ohne Grafikkarte siehe [Softwarebetrieb](Softwarebetrieb.md).

```powershell
.\studio.cmd preview .work/nagi/shoot/sets/set --frames 7,24,96,144,191,280 --columns 3 --cell 544 --height 306 --samples 9 --shutter 63 --rays 64 --atlas 1024 --gpu-duty 14 --out .work/nagi-quer.jpg --json
.\studio.cmd frame .work/nagi/shoot/sets/set --portrait --frame 24 --height 414 --samples 21 --shutter 68 --rays 64 --atlas 1024 --gpu-duty 14 --out .work/nagi-hoch.png --json
```

| Bild | Worauf achten? |
| --- | --- |
| 7 und 24 | Der Blitz sollte neben dem Tor stehen. Der Bergrücken verdeckt das untere Ende. Im Hochformat Abstand zum Dach prüfen. |
| 96 | Der Mastwurf am Pfosten zeigt zwei Durchgänge unter der schrägen Wicklung. Auf den Planken ist der letzte Regen zu sehen. |
| 144 | Die Wasserlinie wandert an der alten dunklen Spur auf und ab. Die Reflexionen knicken am Pfosten ein. |
| 191 | Kleine Wellen müssen sich bei einer Kamerafahrt über die Oberfläche bewegen. Bei einer stehenden Kamera zusätzlich zwei Zeiten vergleichen. |
| 280 | Die Kamera entfernt sich. Kappe, Pfosten und Ufer behalten dieselben Proportionen und Gebrauchsspuren. |

## Welche Studien braucht der Agent?

Eine frontale Aufnahme hilft bei der Proportion, ein seitlicher Blick bei der Tiefenstaffelung. Beurteile Wind, Wolken und Reflexe separat. Liefere die Dateien als Agent von außen an. Geometrie, Wellen, Licht und Kameras entstehen als Code. Es gibt keinen eingebauten Bildgenerator.

Die optionale Messprobe verwendet zwei unveränderte Originale. Die Bilder liegen außerhalb des Studio-Pakets. Lege sie unter den angegebenen Namen in `.work/SeeFotos` ab. Verwende für eigene Fotos eigene Angaben zu Quellen, Rechten und Bildpunkten.

| Datei | Herkunft | Verwendung |
| --- | --- | --- |
| `Ashi.jpg` | [Guilhem Vellut, Torii on Lake Ashi @ Hakone Shrine](https://commons.wikimedia.org/wiki/File:Torii_on_Lake_Ashi_%40_Hakone_Shrine_%2813776878594%29.jpg) · [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | `mood` erlaubt Längenmessungen und Farbfelder im selben Bild. |
| `HakoneTorii.jpg` | [Fg2, HakoneTorii](https://commons.wikimedia.org/wiki/File:HakoneTorii.jpg) · gemeinfrei | `material` für Laub und Wasser. |

```powershell
.\studio.cmd design fixtures/shore/Storyboard.md --id nagi --images .work/SeeFotos --credits fixtures/shore/Credits.json --guide fixtures/shore/Beobachtungen.json --out .work/nagi-messung --json
```

Die [Beobachtungen](../fixtures/shore/Beobachtungen.json) geben vier Farbflächen und zwei waagerechte Messlinien im aufrecht ausgerichteten Bild vor. Für die Kulisse nehmen wir 5,20 m Länge des unteren Querbalkens an. Auf dem 3968 × 2976 Pixel großen Foto stehen 1503 Pixel Öffnung zu 2820 Pixel Balkenlänge. Daraus folgen 2,7715 m für die Öffnung. Die tatsächliche Größe vor Ort ist unbekannt. `design.json` führt das Maß unter `objects.gate.dimensions.opening` und die Farbfelder unter `observations` auf.

Ein veränderter Pfostenabstand verschiebt auch den Anker der Nahaufnahme. Bei [gleichen Kameras](Weltenbau.md) vergleicht Meridian die ausgewerteten Bildfolgen und meldet jede Abweichung.

### Den Pfosten versetzen

Das erste Set verwendet beide Fotos ohne manuelle Messpunkte. Beim zweiten Set ändern sich Farbe und Öffnung. Beide Kameras behalten den ursprünglichen Blick. Die Bilder bei Frame 144 zeigen den Unterschied am rechten Pfosten. Verwende für die Bildprobe dieselben Einstellungen in beiden Ordnern.

```powershell
.\studio.cmd design fixtures/shore/Storyboard.md --id nagi --images .work/SeeFotos --credits fixtures/shore/Credits.json --out .work/nagi-frei --json
.\studio.cmd design fixtures/shore/Storyboard.md --id nagi --images .work/SeeFotos --credits fixtures/shore/Credits.json --guide fixtures/shore/Beobachtungen.json --cameras-from .work/nagi-frei/shoot/stage.json --lock-mounts --out .work/nagi-fest --json
```

Kontrolliere `locked_mounts` und die zehn Kameraprüfsummen beider Berichte. Für diese Geometrie liegt die Pfostenachse etwa 8,4 cm näher an der Mitte. Farbänderungen ergeben sich auch aus den vier Messfeldern. Für einen reinen Maßvergleich entferne in einer eigenen Kopie der Beobachtungen die Farbfelder und alle Einträge ohne Messlinie.

## Regie am Ufer

`design` versteht „Bergsee“, „Bootsanleger“ und „lake“. Mit `setting: shore` in der [Regie](Weltenbau.md) lässt sich das Set ausdrücklich wählen. Ein Holzsteg ist am See ein Anleger und im Bergtal eine Brücke. Das Torii erhält am See Stützen und einen eigenen Anstrich. Mit `objects.lake.params.chop` bestimmst du die Höhe und Steigung der Wellen. Null ergibt glattes Wasser. `weather.wind` dreht die Laufrichtung, der Seed legt die Phasen fest. Eine eigene Wettervorgabe enthält auch die gewünschten [Blitze](Blitz.md).

```yaml
version: 1
setting: shore
density: normal
objects:
  lake:
    params: {span: 570, chop: 0.53, phase: 1.8}
  pier:
    params: {width: 2.16, length: 7.84, height: 0.54, line: true, hitch: true}
  gate:
    params: {height: 4.52, opening: 2.77}
  ridge:
    params: {radius: 119, relief: 22, trees: 4650, detail: 2}
  crate:
    on: pier
    at: [0.18, 1.91]
```

Alle Maße sind Meter. See und Berghänge teilen sich den Ursprung. Die Wasserfläche muss den innersten Hügelring vollständig abdecken. Der Anleger beginnt am äußeren Ende und wächst entlang seiner lokalen Z-Achse. Kisten und eigene [Requisiten](Modellfundus.md) ruhen auf `pier:top`. Für Einstellungen stehen auch `pier:tie`, `gate:opening`, `gate:waterline`, `ridge:shore` und `lake:ripple` zur Verfügung. Der See bleibt horizontal und ortsfest. Eine Drehung um Y und ein anderer Wasserstand sind möglich.

## Regenende und Trocknung

„Nach dem Regen“ erzeugt einen nassen Ort ohne neue Tropfen. Für einen Übergang im Bild steht in `venue.yaml` oder `studio/scene.yaml` unter `environment` das Regenvolumen.

```yaml
rain:
  center: [0, 6, 0]
  size: [49, 19, 44]
  mm_per_hour: 32
  wetness: 0.92
  end: {at_s: 4, fade_s: 2, dry_half_life_s: 180}
```

Bis Sekunde 2 fällt die volle Menge, bei Sekunde 3 die Hälfte. Ab Sekunde 4 bleiben Tropfen und frische Einschlagringe aus. Die benetzte Fläche hat dann noch ihre ursprüngliche Stärke. Bei Sekunde 184 bleiben 46 %. `inspect` meldet den aktuellen Wert und die Wetterzeit inklusive `offset_s`. Für Anschlussaufnahmen wird die Uhr mit `--match`, `--carry` und `rain_after` weitergeführt. Ohne `end` bleibt der Regen konstant. Die Haltezeit ist eine Regievorgabe. Wetter und Trocknung hängen allein von der Zeit ab, auch beim Rückwärtsspringen.

## Was wird vorbereitet?

Die Geometrie von Steg, Bergen und Tor wird einmal gebaut. Die Ruhefläche dient als Bezug für indirektes Licht und Sichtstrahlen. Meridian schneidet die festen Dreiecke am Wasserstand und legt die Linien in einem Suchbaum ab. Der Filmrenderer nutzt sie für die Neigung dicht am Holz und kurze zurücklaufende Wellen. Die Näherung berücksichtigt feste Gegenstände. Bewegte Boote und Schwimmkörper erfordern eine eigene Simulation.

Die Wellen folgen der Aufteilung in geometrische und kürzere optische Wellen, wie sie Mark Finch in [Effective Water Simulation from Physical Models](https://developer.nvidia.com/gpugems/gpugems/part-i-natural-effects/chapter-1-effective-water-simulation-physical-models) beschreibt. Meridian berechnet 22 Richtungsanteile mit Wellenlängen von 4,27 m bis 1,9 cm. Die acht längsten verschieben das Gitter in Farb-, Tiefen- und Bewegungspass. Die Neigungen aller 22 gehen in die Spiegelung ein. Unterhalb eines Pixels wandert ihre Varianz in die Breite des Glanzes.

Mit `haze.reflections: true` durchläuft auch der reflektierte Strahl die Luft bis zum nächsten Treffer oder Volumenende. Himmel und Sonne liefern die Näherung für das Streulicht im Spiegelbild. Lokale Leuchten streuen nur auf dem ersten Weg. Wellen brechen weder an Stränden noch schütten sie Wasser auf den Steg. Der [Bach](Weltenbau.md) und die [Rinne](Wasserwerk.md) besitzen eigene Strömungsmodelle.

## Ein Knoten in der Nahaufnahme

Im Storyboard fährt die Kamera an einem nassen Hanfseil und seinem Knoten vorbei. Für solche Hinweise wählt `design` das Rezept `rural.pier@2` mit gespaltenen Pfosten und vernieteten Metallkappen und setzt `objects.pier.params.hitch` auf `true`. Die gleiche Wahl trifft es bei „Mastwurf“ oder „clove hitch“. Eine Beschreibung des Windes in Knoten allein ändert den Steg nicht. Die Regie hat das letzte Wort. Ohne entsprechende Hinweise oder die Option `hitch` bleibt das frühere Rezept `rural.pier@1` aktiv. Mit `hitch: false` bleibt die einfache Wicklung erhalten, mit `line: false` entfällt das Seil. Eine ausdrückliche Kombination aus `line: false` und `hitch: true` führt zu einer Fehlermeldung.

Das lange Seil läuft vom Auge am zweiten Pfosten um den Endpfosten herum. Die beiden inneren Windungen liegen unter der schrägen Kreuzung. Das lose Ende tritt seitlich aus und hängt zum Wasser. Die Silhouette der Umschlingung orientiert sich am [Mastwurf, USCG PTC Developer, CC0](https://commons.wikimedia.org/wiki/File:Clove_Hitch_-_ABoK_11_-_USCG.jpg). Das Foto zeigt ein blaues Geflecht auf einem hellen Rundholz. Das Hanfseil im Set folgt der Materialvorgabe des Storyboards. Der Verlauf ist für die Abbildung konstruiert. Kräfte, Seilzug und Reibung werden nicht simuliert.

`pier:tie` zeigt auf die vordere Kreuzung. Kontrolliere ihre Sichtbarkeit in beiden Bildformaten. Mit `--cameras-from` und `--lock-mounts` lässt sich die frühere Kamerafahrt beibehalten, auch wenn der Zielpunkt durch den neuen Knoten verrückt wurde. Für den Vergleich mit einer bereits gebauten Szene muss der Ausgangsplan neben seinem Set liegen, wenn ihm die gespeicherten Aufhängungen fehlen.

Die drei Stränge drehen sich entlang der Bogenlänge um eine mitgeführte Achse. Die Geometrie enthält die erhabene Wicklung, abstehende Fasern, einen kleinen Takling und das ausgefranste Ende. Im Film folgt der Glanz den einzelnen Garnen. Die feinste Zeichnung wird mit zunehmendem Abstand ausgeblendet. `tests/test_cordage.py` prüft an sechs Kombinationen aus Länge und Durchhang die Abstände der Strangachsen. Weitere Prüfungen betreffen die Ausrichtung der Dreiecke und die Wiederholbarkeit der Aufnahme.

### Fasern für eine Nahaufnahme

Enthält dieselbe Einstellung ein geknotetes Seil und einen Hinweis wie „Nah“, „Makro“ oder „Detail“, vermerkt `design` ihre Kennung unter `analysis.fibre_detail_shots` in `design.json`. Der erste Abschnitt der Leine zwischen Knoten und Öse erhält `fibre_detail: true`. Die Änderung gilt für das gesamte Set, einschließlich Gegenschuss und Spiegelung. Die Kamera kann zwischen zwei Winkeln schneiden, ohne dass das Seil sein Modell wechselt. Ein explizites anderes Kameraziel in der Regie hat Vorrang.

Die drei Litzen folgen ihren bisherigen Mittellinien. Zusätzliche Querschnitte führen die Kurven zwischen den Stützstellen fort. Lose Fasern sind schmale, spitz auslaufende Dreiecksnetze mit im Seil eingebetteten Ansätzen. Die verbleibende Feinzeichnung verwendet drei unregelmäßige Garnlagen um die Litze. Der Shader blendet die feinsten Linien aus, sobald sie für die Aufnahme zu dicht stehen. Das Studio setzt diese Technik nur am vorderen Seilabschnitt ein. Sie simuliert weder einzelne Pflanzenzellen noch deren Bewegung im Wind.

Vergleiche bei knapper Rechenzeit das gleiche Bild mit dem folgenden Eintrag in der Regiedatei.

```yaml
objects:
  pier:
    params:
      hitch: true
      fibre_detail: false
```

`fibre_detail: true` benötigt einen Knoten. Die Einstellung `hitch: false` verhindert auch die automatische Verfeinerung. Das leichtere Modell verwendet `hemp`, die verfeinerte Litze `spun_hemp`. Kontrolliere den Materialnamen in der 3D-Probe und rendere dasselbe Bild mit identischem Verschluss und identischen Proben. In einer weiten Einstellung kann der Unterschied gering ausfallen. Behalte den Vergleich mit `camera-check` und zähle die Dreiecke beider Varianten, bevor du dich entscheidest.
