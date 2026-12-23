# Filmkanäle für die Nachbearbeitung

`passes` nimmt das Filmbild, seine Lichtanteile und Angaben zu den sichtbaren Oberflächen in derselben Belichtung auf. Damit kannst du eine Einstellung im Schnitt neu mischen und etwa das indirekte Licht etwas anheben oder den Dunst reduzieren. Für einen neuen Kamerawinkel, andere Schatten oder komplett andere Lichtquellen brauchst du einen neuen Render.

## Das Wasserwerk als Beispiel

Arbeite im Studio-Ordner nach der [Einrichtung](../README.md). Der erste Schritt stellt das Set auf der CPU zusammen. Die Planung listet die verfügbaren Kanäle und den Speicherbedarf vor der Kompression. Verwende für `stage` einen neuen Ordner.

```powershell
.\studio.cmd stage fixtures/pump-water.yaml --out .work/Wasser --json
$set = '.work/Wasser/sets/intake-hall'
$optionen = @('passes', $set, '--mask', 'wash', '--frames', '19,54,98', '--height', '432', '--samples', '8', '--rays', '64', '--atlas', '1024', '--shutter', '96')
.\studio.cmd @optionen --plan-only --json
```

Die drei Bilder beanspruchen vor Kompression zusammen etwa 143 MB. Der folgende Aufruf braucht die GPU. Alle Bilder liegen neben `passes.json` unter ihren Nummern von `000019.exr` bis `000098.exr`, jeweils mit eigenem Prüfprotokoll. In diesem Versuch sind die Lücken absichtlich. Für eine durchgehende Sequenz verwende etwa `--frames 0:24`. Ohne Angabe von `--frames` oder `--shots` wird das vollständige Projekt berechnet.

```powershell
$pass = '.work/Kanaele'
.\studio.cmd @optionen --gpu-duty 14 --out $pass --json
.\studio.cmd pass-view $pass --frame 19 --out .work/Mischer.html --json
```

Bei einer Unterbrechung denselben Renderbefehl wiederholen. Der Dateihash entscheidet für jedes Bild, ob es wiederholt wird. Verwende für eine geänderte Auswahl, eine neue Maske, Änderungen an Szene oder Renderverfahren einen neuen Ordner. Das verhindert, dass Bilder verschiedener Durchgänge unbemerkt in einer Sequenz landen.

## Mischen ohne 3D-Render

Öffne `Mischer.html` in einem aktuellen Browser. Der Betrachter enthält eine verkleinerte, linear gemittelte Kopie der Kanäle. Die farbigen Regler betreffen Licht und Effekte. Ein Klick auf den Namen schaltet einen Anteil aus oder wieder ein. Oben lassen sich Tiefe, Bewegung, Normalen und die Auswahl ansehen. Die Bewegungsdarstellung verwendet Mittelgrau für Ruhe, Rot für rechts und Grün für unten.

Mit „Look speichern“ bekommst du eine kleine JSON-Datei. Übergib sie an den Mischer. Die Datei enthält die Faktoren und den Schlüssel des zugrunde liegenden Durchgangs. Sie gilt für alle darin enthaltenen Bilder. Die zweite Variante zeigt, wie ein Agent direkt Werte vorgibt.

```powershell
.\studio.cmd mix-passes $pass --look "$HOME/Downloads/Meridian-000019.json" --out .work/Mischung --json
.\studio.cmd mix-passes $pass --gain bounce=1.18 --gain haze=0.65 --out .work/Variante --json
```

Beide Aufrufe rechnen auf der CPU. Die Dateien in der Ausgabe enthalten lineares RGB in voller Auflösung. Pro Einstellung entsteht zusätzlich eine einfache SDR-Vorschau ohne Objektiveffekte, Rauschfilter oder Körnung. Mit `--frame 19` kannst du zuerst ein einzelnes Bild testen. Für zwei Einstellungen mit verschiedenen Werten legst du zwei unabhängige Ausgaben an. Ein Wert von 1 übernimmt das Original, 0 entfernt den Anteil. Der Bereich für die Kommandozeile ist 0 bis 8. Das Browserpult reicht von 0 bis 250 Prozent.

## Bedeutung der Daten

Das Format ist [OpenEXR mit benannten Kanälen](https://openexr.com/en/latest/OpenEXRFileLayout.html), 32-Bit-Gleitkomma und verlustfreier ZIP-Kompression. Die Ebenen sind linear in den Primärfarben von Rec.709 nach Belichtung, vor der Umwandlung zu SDR oder HDR10. Als Ausgangswert für die Mischung dient das Original. Addiere für jeden veränderten Anteil `(Faktor − 1) × Kanal`. So bleibt das Original bei unveränderten Reglern exakt erhalten. Die Beiträge summieren sich innerhalb der Gleitkommagenauigkeit zum Filmbild. Die größte absolute Differenz steht pro Bild in `peak_error`.

| Kanal | Inhalt |
| --- | --- |
| `R G B` | Filmbild im linearen Speicher des Renderers |
| `sky` | Unverdeckter Hintergrund, einschließlich Himmel oder Planet |
| `direct` | Direkte Beleuchtung der sichtbaren Oberflächen einschließlich direkter Glanzlichter |
| `bounce` | Diffuse indirekte Beleuchtung aus der gewählten GI-Betriebsart |
| `reflection` | Spiegelung der Umgebung und Deckschicht. Direkt gesampelte Glanzlichter bleiben in `direct`. |
| `emission` | Sichtbares Eigenleuchten der Oberflächen |
| `diffusion` | Änderung durch Streuung unter einer GLB-Oberfläche. Negative Werte markieren abgegebenes, positive empfangenes Licht. |
| `runoff` | Dynamischer Wasserlauf und Tropfen des Auslaufs. Bach und Pfützen aus Oberflächenmaterialien gehören zu den normalen Lichtanteilen. |
| `rain` | Sichtbare Niederschlags- und Aufprallspuren. Die Nässe an Oberflächen und Regentropfen an Fenstern haben eigene Materialberechnungen. |
| `particles` | Sichtbare Partikel wie Dampf, Rauch und Funken |
| `panes`, `plates` | Scheiben und extern gelieferte bewegliche Aufnahmen |
| `haze` | Räumlicher Dunst nach den anderen Durchgängen |

Effekte sind Differenzen zwischen dem jeweiligen Bildstand davor und danach. Sie sind teilweise negativ. Das ist zum Beispiel richtig, wenn der Nebel eine helle Lichtquelle abdunkelt. Eine Änderung entfernt keine bereits entstandenen Schatten, Spiegelungen oder Lichtbeiträge auf benachbarten Objekten. Der Mischer kann keine von allen Durchgängen verdeckten Details rekonstruieren. Starke Eingriffe können negative Farbwerte erzeugen. Das lineare EXR behält sie bei.

### Geometrie, Maske und Bewegung

Diese Kanäle kommen aus dem Tiefendurchgang der Filmkamera inklusive des tatsächlichen Verschlusses, der Blende, des Windes und von Ausschnitten über Alphatests. Sie beziehen sich auf die vorderste deckende Geometrie. Bewegte Videoebenen, Niederschlag, Volumen, Scheiben und nachträglich gezeichneter Auslauf verändern den Farbbeitrag. Sie schreiben hier keine eigenen Oberflächenwerte.

| Kanal | Einheit und Gültigkeit |
| --- | --- |
| `coverage.Y` | Anteil der Kameraproben mit Treffer. Himmel hat 0. |
| `mask.Y` | Anteil der Kameraproben auf der Auswahl. `--mask housing,hand` nimmt auch montierte Teile mit. `--no-children` beschränkt die Maske auf die genauen Objektnamen. Ohne Auswahl ist die Maske schwarz. |
| `depth.Z` | Mittlere positive Entfernung entlang der Kameraachse in Metern über alle Treffer. Bei leerem Hintergrund 0. An Kanten können mehrere Tiefen beteiligt sein. |
| `normal.X/Y/Z` | Gemittelte, normalisierte Geometrienormale im Weltkoordinatensystem. Materialdetails aus Normalmaps sind ausgenommen. |
| `motion.X/Y` | Mittlere Verschiebung in Pixeln zur entsprechenden Kameraprobe des Folgebilds. Rechts und unten sind positiv. |
| `motion.valid` | Anteil mit Vorwärtsvektor innerhalb der folgenden Kamera. Bei späterer Verdeckung bleibt der eigentliche Vektor erhalten. |
| `motion.visible` | Anteil mit passender Tiefe an der vorausberechneten Stelle im Folgebild. Der Wert beträgt höchstens `motion.valid`. Bei einem Schnitt sind beide Werte null. |

### Bewegte Geometrie und Verdeckung

Film und Vorschau berechnen die Verschiebung schon an den Eckpunkten im homogenen Clipraum. Erst am sichtbaren Bildpunkt wandeln sie die perspektivisch interpolierte Differenz in Pixel um. Dadurch ergibt eine ruhende Wand bei identischer Kamera exakt null Bewegung. Eine echte Bewegung unterhalb eines Pixels bleibt im Rahmen der Gleitkommagenauigkeit erhalten. Es gibt keine Schwelle, die kleine Vektoren pauschal verwirft.

Für eine Kontrolle wähle dieselbe Kamerapose und dieselbe Geometrie zu beiden Zeitpunkten. Prüfe nur Flächen mit gültigem Vektor. Schalte danach eine langsame Fahrt auf dieselbe Fläche ein. Ein kleiner Ausschlag kann in der farbigen Vorschau wie Stillstand aussehen. Lies dafür die numerischen Werte aus der EXR-Datei. Die Vorschau verwendet ein Lochkameramodell, während der Film pro Belichtung auch die Position auf der Linse berücksichtigt.

Zu jeder Kameraprobe wird dieselbe Position auf der Blende und innerhalb des nächsten Verschlussintervalls verwendet. Das funktioniert auch bei einzeln aus einer Sequenz herausgegriffenen Bildern. Starre Körper folgen ihrer Objektbewegung, Blätter derselben Windfunktion, Glieder und Morph-Ziele den künftigen Positionen der entsprechenden Eckpunkte. Eine zweite, reine Tiefenaufnahme prüft die deckende Szene inklusive ausgeschnittener Transparenz an diesem Zeitpunkt. Diese Arbeit fällt ausschließlich bei `passes` an.

Die Ansicht **Bewegung** zeigt den Vektor. **Gültigkeit** zeigt, wo man ihn überhaupt berechnen kann. **Folgebild** zeigt, wie viel der gewichteten Nachbarschaft am Ziel dazu passt. Bei einer vorbeifahrenden Tür kann sich eine stehende Wand dahinter also mit gültigem Nullvektor im nächsten Bild vollständig verdeckt finden. Für eine konservative Wiederverwendung von Bilddaten verlange ein hohes `motion.visible` und prüfe zusätzlich den tatsächlichen Farbwechsel.

Der Test vergleicht den Kehrwert der Tiefe mit der lokalen Neigung des vorausberechneten Dreiecks an den vier benachbarten Pixelzentren. Zwischen eng beieinanderliegenden Flächen, an Silhouetten und an stark gekrümmten Stellen kann er sich irren. Die Vektoren mitteln gültige Beiträge aller Proben. Zwei gegensätzlich bewegte Objekte in einem Pixel brauchen getrennte Einstellungen oder zusätzliche Masken. Spiegelbilder, Lichtblitze, transparente Schichten und Nebel können sich unabhängig von der Geometrie ändern.

Die Vorschau verkleinert die Daten vor der Anzeige. Verwende für numerische Messungen die EXRs. Für große Projekte beachte `frame_bytes_raw` und `total_bytes_raw` aus der Planung. `extra_texture_bytes` schätzt die Größe der zusätzlichen Vollbildpuffer. `extra_skin_bytes` erfasst den zusätzlichen Vertexpuffer für künftige Posen. Texturen der Szene, Auswahltabelle, vorberechnetes Licht, Treiber und CPU-Arbeitsspeicher kommen dazu.
