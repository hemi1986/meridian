# Lichtspiele Nova · Die große Parade

Ein grüner Wagen gibt den Blick auf fünf mechanische Kinopagen frei. Sie marschieren drei Meter vor, bleiben stehen und grüßen nacheinander. Hinter ihnen fahren zwei Lichtfächer aus. Die Buchstaben landen auf der Fassade, das Schild leuchtet auf und die Funken beginnen.

Die [Regie](studio/scene.yaml) bestimmt alle Einsätze im selben Set. Der [Portier](assets/references/portier.glb) ist ein eigens für Meridian gebautes mechanisches Modell mit den Bewegungen `Drive`, `March` und `Salute`. Fahrer und Pagen verwenden dieselbe Datei. Das Beispiel und sein Modell stehen unter der MIT-Lizenz von Meridian Studio.

## Ausprobieren

Im Studio-Stamm zeigt `$p` auf das Beispiel. Beim separaten Projekt gib dort den entpackten Ordner `Parade` an.

```powershell
$p = 'fixtures/parade'
python studio.py plan $p --timing --timeline .work/Regie.html --json
python studio.py inspect $p --frame 96 --json
python studio.py reframe $p "$p/Seite.yaml" --shot zug --out .work/Seite --json
```

`Seite.yaml` ersetzt nur die Kamera der zweiten Einstellung in einer neuen Kopie. Vergleiche Bild 55 beider Projekte. Die fünf Laternen hängen in beiden Ansichten an denselben Handgelenken.

## Ändern

- Ändere bei `Salute` den Abstand `stagger` von 3 auf 1. In der Zeitleiste liegen die fünf Einsätze dann bei Bild 90 bis 94.
- Setze `flash` im Finale von 20 auf 26. Schild, Lichtwechsel, Funken und der kurze Impuls des Kinonamens rücken gemeinsam um sechs Bilder nach hinten.
- Ersetze den Text über der Eingangstür. Prüfe bei mehr Buchstaben die verfügbare Breite und den Landetermin des letzten Zeichens.

Die Szene hat 156 Bilder bei 24 Bildern pro Sekunde. Eine Vorschau mit der lokalen Renderumgebung erhältst du so.

```powershell
python studio.py render $p --profile preview --height 576 --samples 10 --shutter 150 --atlas 1024 --rays 128 --gi hybrid --crf 15 --out .work/Film --json
python studio.py plan $p --timeline .work/Regie.html --film .work/Film/parade.mp4 --json
```

Lege für Varianten neue Ausgabeordner an. Für eine CPU-Aufnahme mit eingerichtetem Mesa setze `--llvmpipe` vor `render`.
