# Dampf, Rauch, Staub und Funken

Eine Quelle ist ein räumliches Ereignis mit einem bestimmten Beginn und Ende. Gib ihr einen eindeutigen Namen und einen Ort. Der Zufall hängt vom Seed, der Quelle und der laufenden Nummer des Teilchens ab. Die Kamera, die Abspielrichtung und die Reihenfolge der berechneten Bilder ändern die Bewegung nicht.

## Ein Ventil mit kurzem Dampfstoß

Im [Storyboard des Wasserwerks](../fixtures/pump-story.yaml) dreht das Rad ab dem sechsten Bild der zweiten Einstellung. Während der Drehung öffnet sich die Entlastung. Am Ventil entsteht Dampf, der nach links abzieht. Der Austritt ist am Modell befestigt.

```yaml
effects:
  - id: relief
    kind: steam
    attach: "intake:vent"
    start: 21
    stop: 40
    wind: [-0.22, 0.035, -0.05]
    life: 1.35
```

Im Storyboard steht `effects` innerhalb der Einstellung. In der aufgelösten `studio/scene.yaml` steht es auf der obersten Ebene der Szene. Aus Bild 21 bis vor Bild 40 wird dort für die Pumpe Bild 93 bis vor Bild 112. `stop` beendet den Ausstoß. Die frei fliegenden Teilchen bleiben erhalten und lösen sich nach ihrer eigenen Lebenszeit auf. Der Zeitpunkt kommt aus dem Storyboard. Änderungen der Radbewegung lösen den Effekt nicht automatisch aus.

```powershell
.\studio.cmd schema effect --json
.\studio.cmd describe works.pump@1 --json
.\studio.cmd stage fixtures\pump-story.yaml --out .work\ventil --json
.\studio.cmd inspect .work\ventil\sets\intake-hall --frame 92 --json
.\studio.cmd inspect .work\ventil\sets\intake-hall --frame 102 --json
.\studio.cmd inspect .work\ventil\sets\intake-hall --frame 114 --json
```

`effects.relief` enthält unter anderem `emitting`, `live`, `origin_m` und bei aktiven Teilchen die räumlichen Grenzen. Die Anzahl ist die der gesamten Quelle, einschließlich Teilchen außerhalb des Kamerabilds. Prüfe im [Drehplan](Szenenbau.md) über `B` und `V` die Position des Auslasses und den Raum, in den die Wolke zieht.

## Eine alternative Einstellung mit Funken und Rauch

Für den [Kontaktfehler](../fixtures/pump-fault.yaml) bleibt der Leitstand an derselben Stelle. Die Alternative startet mit den Schaltern in ihrer Grundstellung. Der linke Griff dreht sich bis Bild 16. Am unteren rechten Kontakt entstehen ab Bild 15 Funken, ab Bild 17 Rauch. Öffne den Drehplan und wähle eine der beiden Effektzeilen.

```powershell
.\studio.cmd stage fixtures\pump-fault.yaml --match .work\ventil\stage.json --out .work\kontakt --json
```

## Ausgangswerte

| `kind` | Einsatz | Teilchen pro Sekunde | Maximale Lebensdauer | Startradius |
| --- | --- | ---: | ---: | ---: |
| `steam` | Heller, zunächst schneller Strahl, der sich ausdehnt | 64 | 1,75 s | 24 mm |
| `smoke` | Langsamer, dunkler Auftrieb, breitere Fahne | 42 | 4,5 s | 54 mm |
| `dust` | Kleine, langsam sinkende Partikel im Gegenlicht | 160 | 6,5 s | 1,65 mm |
| `sparks` | Leuchtende Teilchen mit Schwerkraft und Abkühlung | 95 | 0,9 s | 2,6 mm |

- Verwende `rate`, `life` und `radius` zum Überschreiben der Ausgangswerte. `life` ist in Sekunden und `radius` in Metern angegeben. Die Größen und Lebenszeiten einzelner Teilchen variieren innerhalb des Modells. Die Dichte hängt auch von der Anzahl gleichzeitig aktiver Teilchen ab.
- `density` ist ein Faktor für die optische Dicke. `tint` ist ein sechsstelliger sRGB-Farbwert ohne Raute. `seed` kann die Folge für einen Effekt über verschiedene Sets festlegen.
- `attach` bindet die Quelle an ein Objekt oder einen Anker. `pos` und `rot` sind dann lokal. Ohne Bindung gilt die Welt. `extent` gibt die volle Breite, Höhe und Tiefe des Quellvolumens an. Standard ist ein Punkt. `velocity` ist die mittlere Anfangsgeschwindigkeit im lokalen System, `wind` die Luftgeschwindigkeit im Weltsystem, jeweils in Metern pro Sekunde.
- `warmup` erzeugt bei Beginn einen Altersmix wie nach der angegebenen Zahl von Sekunden. Bei bewegten Quellen gilt während des Vorlaufs die erste Pose. Für eine aufsteigende Wolke aus einem neu geöffneten Ventil bleibt der Wert null.
- Bei kurzen Funkenstößen eine ausreichende Rate wählen. Für einen Ausstoß mit weniger als einem Teilchen im statistischen Mittel kann ein einzelner Durchlauf leer bleiben. Die Engine prüft eine konservative Obergrenze von 8192 gleichzeitig aktiven Teilchen und maximal 128 Quellen je Szene.

## Licht von Funken und Schatten von Wolken

Für einen Kurzschluss kann `light_gain` direkt auf einer Quelle vom Typ `sparks` stehen. Der Wert skaliert das Licht, das die Umgebung erreicht. Bei null bleiben nur die sichtbaren Funken. Im [Kontaktfehler](../fixtures/pump-fault.yaml) steht er auf 16. Prüfe mindestens ein Bild vor dem Ausstoß, ein Bild in der hellsten Phase und ein Bild nach dem Erlöschen. Eine zusätzliche, dauerhaft leuchtende Fläche am selben Kontakt kann das Ergebnis verfälschen.

Meridian gewichtet die Quellen nach Farbe, Alter, Radius und optischer Dichte. Pro Zeitprobe tragen bis zu acht ausgewählte Funken zur Beleuchtung von Oberflächen und Teilchen bei. Jeder Lichtweg reicht bis zur jeweiligen Quelle. Die Auswahl erfolgt nach dem geschätzten Lichtanteil der Funken. Auch eine Quelle außerhalb des Kamerabilds kann eine sichtbare Fläche beleuchten.

Mit `environment.medium_shadows: true` erhalten Dampf und Rauch für jede Zeitprobe eine gemeinsame räumliche Suchstruktur. Sie schwächen den Weg von Sonne, Flächenleuchten und Funken zu Oberflächen und anderen Teilchen. Die Schattenberechnung integriert die glatte Teilchendichte. Feine Wirbel werden auf dem Kamerastrahl ergänzt. Schwebstaub und Funken werfen keine eigenen Volumenschatten. Für eine begrenzte Schicht gleichmäßiger Luft im Gegenlicht verwende [haze](Wasserwerk.md).

## Rechenweg und Grenzen

Die CPU wertet die Bewegung für den gewünschten Zeitpunkt einschließlich Bruchteilen von Bildern aus. Mit dem Austritt merken sich die Teilchen die aktuelle Lage und Richtung der Quelle. Der Weg folgt linearer Luftreibung, Auftrieb oder Schwerkraft und einer zeitabhängigen Auslenkung. Das erlaubt verteilte Einzelbilder, getrennte Hochformataufnahmen und die Wiederaufnahme einer Produktion.

Der Renderer ordnet die Teilchen je Linsenprobe nach Tiefe. Er integriert die Dichte kugelförmiger Volumenelemente vom Kamerapunkt bis zur nächsten Oberfläche. Das abgefragte Tiefenbild verwendet die jeweilige Kamera samt Linsen- und Zeitversatz. Bei Dampf und Rauch variiert die Dichte im lokalen 3D-Raum. Das Licht wird am Teilchenzentrum mit Schattenstrahlen zur Sonne und zu den Flächenleuchten geschätzt. Die Streuung ist im Gegenlicht stärker. Funken geben Licht additiv ab. Der Pass liegt vor Belichtungsintegration, Bloom, Farbkurve und HDR-Ausgabe.

Für die Kamerasuche verwendet Meridian eine vereinfachte Näherung derselben Dichte ohne Feinstruktur. Sie schätzt die Durchlässigkeit auf der Strecke zu `must_see`. Bei klarer Luft liegt sie bei 1. Ein Wert von 0,55 entspricht einer geschätzten Direktlichtdurchlässigkeit von 55 Prozent. Das ist keine Garantie für den Lesekontrast im fertigen Bild.

Die Teilchen haben keine Strömungssimulation mit Festkörperkollisionen. Lege daher Quelle, Wind, Größe und Lebensdauer so fest, dass die Wolke nicht durch Wände reicht. Die vorberechnete diffuse Beleuchtung und indirekte Spiegelstrahlen enthalten die Teilchen nicht. Überschneidungen mit Glas oder freigestellten Darbietungen werden nach der Tiefe der jeweiligen Mittelpunkte sortiert. Prüfe solche Übergänge gezielt im Bild. Für eine Aufnahme im Weltraum sind Auftrieb und Rauchverhalten dieser Voreinstellungen nur für einen Innenraum mit Luft sinnvoll.
