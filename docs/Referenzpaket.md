# Bildreferenzen, Kameras und Bewegung aus Meridian

Ein Agent kann eine fertige Szene liefern oder Ausschnitte als Steuerdaten für ein externes Modell vorbereiten. Die Wahl des Modells, seine Formate, die Freigabe und jede Übertragung liegen beim Auftraggeber und dem ausführenden Agenten. Alle hier beschriebenen Schritte verwenden lokale Dateien. Die Referenzdaten sind eine separate Ausgabe. Sie verändern den Film nicht.

## Eine geprüfte Einstellung übergeben

Beginne mit einem aufgelösten Set oder einer Produktion. Die nächsten Befehle setzen den [Drehplan für NORDKAI](Nordkai.md) voraus. Für einen Test mit einer einzelnen Einstellung nutze bei `proxy` zusätzlich `--shots einfahrt`. Für die Vergleichsansicht wird der ganze Ablauf benötigt.

```powershell
$N = ".work/nord"
$C = "$N/cache"
$S = "$N/Drehplan/sets/terminal"
.\studio.cmd proxy $S --out "$N/Referenz" --guides --height 360 --near 0.16 --far 35 --gpu-duty 45 --cache $C --json
.\studio.cmd guides "$N/Referenz" --mask motor --out "$N/Zugmaske" --json
.\studio.cmd anchors $S --reference "$N/Referenz" --out "$N/Anker" --cache $C --profile master --samples 48 --rays 512 --atlas 2048 --hdr --gpu-duty 45 --extra 120,165,245,275 --json
```

- **Schnell ansehen.** Ohne `--guides` entstehen ein stummer Film, die Kamera pro Bild sowie das erste und letzte Vorschaubild jedes zusammenhängenden Abschnitts. Ein Ausschnitt mit einem einzigen Bild trägt beide Markierungen.
- **Rohdaten prüfen.** `guides PFAD` liest den Ordner oder dessen `reference.json` ohne GPU. Es prüft Dateihashes, Formate, Kameramatrizen, Bildabfolge und den Bezug zwischen PNG, Z, Objekt, Normale und Vektorfeld. Bei 360 Pixeln kurzer Kante können die Rohdaten eines kurzen Stücks bereits mehrere hundert Megabyte umfassen.
- **Auswahl freistellen.** Mit `--mask motor` gehören Türen und Radsätze dazu. `--mask left,right --solo` lässt nur die beiden angegebenen Objekte stehen. `--out` erzeugt einen neuen Ordner mit binären PNGs, `mask.json` und einer Ansicht als MP4. Im Beispiel bleibt die Maske in der Koffernahaufnahme schwarz, weil der Zug außerhalb des Bildes liegt. Verwende für Compositing die verlustfreien PNGs.
- **Hochwertige Bilder liefern.** `anchors` gleicht Szenenidentität, Geometrie, Format, Bildrate und alle Kameras ab. Der Filmrenderer berechnet nur die fehlenden Anfangs-, End- und Zusatzbilder. Mit `--cached-only` unterbleibt das Rendern. Exitcode 3 und `missing` zeigen fehlende Bilder. Wähle exakt dasselbe Profil einschließlich `--hdr` wie im Filmauftrag. Die ausgegebenen PNGs sind SDR. Für ein eigenständiges Paket mit der gesamten geprüften Vorschau füge `--portable` hinzu. Die Maske bleibt eine separat lieferbare Auswahl.
- **Mehrere Sets schneiden.** Verwende als Eingabe jeweils `Drehplan/production.yaml --edit`. Dann sind die Nummern Filmzeit, die Einstellungen heißen `shot-001` usw. Die Objektliste enthält z. B. `shop/motor`. Jede Probe protokolliert `world`, `source_shot` und `source_frame`. Eine wiederholte Einstellung beginnt erneut am Quellanfang.

## Datenvertrag der Version 1

Das Manifest `reference.json` enthält `scene`, `geometry`, `size` als Breite und Höhe, `fps`, `frames`, `portrait`, `objects`, `parents`, `samples` und SHA-256-Summen unter `files`. Die Namen in `objects` sind die Verknüpfung zwischen Varianten. Numerische IDs sind nur innerhalb der jeweiligen exportierten Zuordnung zu interpretieren. Die Reihenfolge der Einträge in `samples` ist die Reihenfolge im Vorschaufilm. Bei einer Teilmenge können die ursprünglichen Bildnummern Lücken enthalten.

**Kamera.** Die Matrix `K` bezieht sich auf Pixelmittelpunkte. Oben links liegt (0,0), X geht nach rechts, Y nach unten und die Kamera blickt entlang +Z. `camera_to_world` ist eine 4×4-Matrix für Spaltenvektoren. `z_m` ist die Tiefe auf dieser Achse. Ignoriere den Himmel mit Tiefe 0. Weder Objektivunschärfe noch Verschlussbewegung sind in der idealen Projektion enthalten.

```python
import json
from pathlib import Path
import numpy as np

root = Path(".work/nord/Referenz")
manifest = json.loads((root / "reference.json").read_text(encoding="utf-8"))
sample = next(s for s in manifest["samples"] if s["frame"] == 89)
cam = sample["camera"]
with np.load(root / sample["data"], allow_pickle=False) as data:
    v, u = np.argwhere(data["object_id"] == manifest["objects"]["motor"])[0]
    z = float(data["z_m"][v, u])
    xyz = z * np.linalg.solve(cam["K"], [u, v, 1])
    world_m = np.array(cam["camera_to_world"]) @ [*xyz, 1]
    if data["valid"][v, u]:
        destination_uv = [u, v] + data["flow_px"][v, u]
```

**Rohdaten.** Ein `data/NNNNNNN.npz` pro Bild enthält folgende Arrays, von oben nach unten geordnet.

| Feld | Typ und Form | Bedeutung |
| --- | --- | --- |
| `z_m` | float32 H×W | Kameratiefe in Metern ohne Beschränkung auf den PNG-Bereich |
| `object_id` | uint16 H×W | 0 für Himmel, sonst Nummer aus `objects` |
| `normal_world` | float16 H×W×3 | Zur Kamera orientierte Oberflächennormale im Weltkoordinatensystem, Himmel gleich null |
| `flow_px` | float32 H×W×2 | Verschiebung in Pixeln zum Folgebild, rechts und unten positiv |
| `valid` | bool H×W | Gültigkeit. Ein Vektor (0,0) allein unterscheidet Stillstand und Verdeckung nicht. |

`depth/NNNNNNN.png` ist einkanalig mit 16 Bit. 0 bedeutet Himmel, 65535 entspricht `near_m`, 1 entspricht `far_m`. Dazwischen gilt `Z = far − (code − 1) × (far − near) / 65534`. Die festen Grenzen verhindern ein Pumpen der Tiefenwerte zwischen Bildern. `outside_range` zählt begrenzte Werte. Verwende bei Bedarf die metrische Ebene und bestimme erst im externen Adapter, ob das Zielmodell inverse oder linear kodierte Tiefe braucht.

**Bewegung.** Die Rasterisierung projiziert den aktuellen Oberflächenpunkt mit der Kamera und der Geometrie des nächsten Bildes. Anschließend prüft sie Objekt-ID und Tiefe am nächsten Pixelmittelpunkt. Ein Pixel außerhalb des Bildes, ein verdeckter Punkt, eine Aufnahme auf Tiefengeometrie und ein Schnitt erhalten keine verlässliche Korrespondenz. Bei Schnitten, Lücken oder dem letzten Bild ist `next_frame` null. Im Rohformat bleiben ungültige Vektoren null. Die Prüfung ist eine Näherung an Konturen. Dünne Geometrie und schnell wechselnde Selbstverdeckung brauchen eine Sichtprüfung.

Die Filme `depth.mp4` und `flow.mp4` sind Kontrollansichten. Im Bewegungsfilm zeigen Rot und Grün die horizontalen und vertikalen Geschwindigkeiten bis ±32 Pixel pro Bild, Blau die Gültigkeit. Die Vorschau lässt Glas, Reflexionen, den Planeten, Wasserlauf, Partikel, indirektes Licht, Bewegungs- und Schärfeunschärfe weg. Ein Modell, das spiegelnde Details oder Haare durch transparente Flächen verfolgen soll, braucht zusätzliche Referenzen.

## Eine Oberfläche im Bild untersuchen

Mit `probe` kann ein Agent an einem Bildpunkt die Lage im Raum ermitteln. Die Abfrage liest auf der CPU nur die benötigten Stichproben, prüft deren Prüfsummen, die Kamera und die Beziehungen zwischen den Kanälen. Für die Abnahme des vollständigen Pakets bleibt zusätzlich `guides` nötig.

```powershell
.\studio.cmd probe "$N/Referenz" --frame 72 --pixel 320 180 --follow 4 --json
```

Wähle die Nummer aus `samples[].frame` und die ganzzahligen Koordinaten im Raster der Referenz. Im Querformat mit 640 × 360 Pixeln beginnt das Raster links oben bei (0, 0). Dieselben Koordinaten in der Full-HD-Datei ergeben einen anderen Bildausschnitt. Im Beispiel liegt das erste Pixel auf dem Triebwagen.

| Feld pro Messpunkt | Bedeutung |
| --- | --- |
| `object`, `object_id` | Name und Nummer der sichtbaren Geometrie. Bei Himmel sind sie `null` und 0. |
| `world`, `source_shot`, `source_frame` | Zuordnung zum Set eines Schnitts. Bei einem einzelnen Projekt bleibt `world` leer. |
| `z_m`, `distance_m` | Tiefe entlang der optischen Achse sowie Länge des Sichtstrahls bis zur Fläche. Am Bildrand können die Werte deutlich voneinander abweichen. |
| `world_xyz_m`, `normal_world` | Rückprojektion des Pixelzentrums mit der exportierten Kameramatrix in Metern und Normale im Set. Am Himmel fehlen beide. |
| `valid`, `flow_px` | Gültigkeit und Verschiebung zum nächsten Referenzbild. Bei fehlender Entsprechung bleibt der Vektor der Abfrage leer. |

`--follow 4` nimmt bis zu vier weitere Stichproben. Jeder Schritt landet auf dem nächstgelegenen gültig projizierten Pixel. Die Rundung kann bei feinen Strukturen und Bewegungen unter einem Pixel zu Abweichungen führen. `stop` unterscheidet `limit` für die gewählte Länge, `sky` für den Himmel, `boundary` für Schnitt, Lücke oder Ende sowie `invalid` für ungültige Bewegung. Für die präzise Animation eines Bauteils nutze dessen 3D-Anker.

## Zweite Kamera und gemeinsamer Player

```powershell
.\studio.cmd proxy $S --portrait --out "$N/Referenz-Hoch" --guides --height 360 --near 0.16 --far 35 --gpu-duty 45 --cache $C --json
.\studio.cmd guides "$N/Referenz-Hoch" --mask motor --out "$N/Zugmaske-Hoch" --json
.\studio.cmd anchors $S --portrait --reference "$N/Referenz-Hoch" --out "$N/Anker-Hoch" --cache $C --profile master --samples 48 --rays 512 --atlas 2048 --gpu-duty 45 --extra 120,165,245,275 --json
Copy-Item -LiteralPath tools/nordkai-compare.yaml -Destination "$N/Regie.yaml"
.\studio.cmd schema compare --json
.\studio.cmd compare "$N/Regie.yaml" --out "$N/Regie.html" --json
.\studio.cmd compare "$N/Regie.yaml" --measure --out "$N/Vergleich.html" --json
```

Die [Beispieldatei](../tools/nordkai-compare.yaml) erwartet den fertigen Film im Unterordner `Film`. Für eine frühe Sichtung entfallen `film`, der Link zu `Film/Studio.html` und noch fehlende `mask`- oder `anchors`-Einträge. Eine einzige Ansicht in `views` genügt. Alle Medien liegen unter dem Ordner der YAML. Die Seite läuft über relative Links ohne Internetverbindung. Bei einer Weitergabe verschiebe die Ordner gemeinsam.

Wähle einen Kontrollkanal und ziehe die Trennlinie direkt im Bild. Mit dem Regler ganz links siehst du die Grundansicht, ganz rechts den Kontrollkanal. Leertaste startet und pausiert, Pfeiltasten schalten ein Bild weiter oder zurück, Umschalt+Pfeil springt eine Sekunde, L wiederholt die Einstellung, M schaltet den Ton und F das Vollbild. Die Nummerntasten wählen die sichtbaren Kanäle in Reihenfolge. Die Referenzprüfung erfordert den vollständigen Schnitt des Drehplans in unveränderter Reihenfolge. Die Wiedergabe im Browser dient der Sichtung. Nutze für pixelgenaue Vergleiche die nummerierten Dateien und die jeweiligen Kameramatrizen.

### Regie mit Messpunkten

Die optionale Fassung mit `--measure` prüft alle Messdaten noch einmal und legt neben `Vergleich.html` den Ordner `Vergleich.Messung` an. Für diese Variante braucht jede Ansicht eine vollständige Referenz aus `proxy --guides`. Sie benötigt mehr Zeit und Speicherplatz auf dem Datenträger. Alle Rohdateien und ihre Prüfsummen bleiben erhalten. Die einfache Fassung ohne diese Option ist auch ohne Tiefen- und Bewegungsebenen möglich.

1. Wähle **Tiefe** und ziehe die Trennlinie über den Zug. Die Farbskala reicht logarithmisch von nah bis fern. Schwarz bleibt für den Himmel reserviert. Die Grenzen sind innerhalb einer Kamera für die ganze Folge fest.
2. Wähle **Bewegung** und springe zum Öffnen der Türen. Farbton und weiße Pfeile zeigen die Richtung im Bild, die Helligkeit steigt mit dem Betrag. Die Farben sättigen bei 7,5 Vorschaupixeln pro Bild. Ab ungefähr 0,12 Pixeln pro Bild erscheint am Mittelpunkt einer Rasterzelle ein Pfeil. Die Länge dient der Lesbarkeit. Ruhende Flächen sind grau. Fehlende Werte und Schnittgrenzen sind schwarz.
3. **P** oder **Messpunkt** pausiert den Film. Zeige auf eine Fläche, auch in der Filmansicht. Ein Klick fixiert die Position im Bild. Pfeil links und rechts wechseln das Bild. P oder Wiedergabe beendet die Messung. Die Werte kommen aus der scharfen Geometrieprobe und können insbesondere an Glas, Partikeln und bewegungsunscharfen Kanten vom sichtbaren Film abweichen.

Der Player lädt jeweils nur die Messdaten eines Bilds aus dem lokalen Unterordner und prüft sie vor der Anzeige. Die Objektkennung bleibt exakt. Die Anzeige rundet die Tiefe auf 1/2048 einer Verdopplung und die Bewegung auf 1/16 Vorschaupixel. Die Pfeile und Farben sind reine Sichtungshilfen. Für Berechnungen verwende `probe` oder die ursprünglichen Arrays. Falls ein Browser das Laden lokaler Unterseiten oder die Dekompression sperrt, stehen die CLI-Abfrage und beide Kontrollfilme weiter zur Verfügung.
