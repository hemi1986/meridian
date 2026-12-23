# Form und Bewegung aus weiteren Ansichten prüfen

`shape-check` legt die Umrisse einer oder mehrerer gelieferter Masken über das Modell in derselben Pose und Kamera. Die Berechnung läuft auf der CPU. Du kannst einen starren Gegenstand, ein bewegliches GLB-Modell oder mehrere zusammengehörende Objekte prüfen.

## Was der liefernde Agent vorbereitet

1. Sichere schon vor dem Modellbau zusätzliche Blickwinkel. Markiere für den Aufbau verwendete Ansichten als `fit`. Bewahre die anderen für die Kontrolle als `holdout` auf. Nutze eine Ansicht, die in eine Korrektur eingeflossen ist, bei einer neuen unabhängigen Probe als `fit`. Dieselbe Datei lässt sich innerhalb eines Laufs auch nach Umbenennen nur für eine dieser beiden Gruppen verwenden.
2. Liefere je Blick eine PNG-Datei mit sichtbarem Vordergrund und Hintergrund. Wähle `alpha` für freigestellte Aufnahmen oder `mask` für reine Graustufen mit 1 oder 8 Bit. Werte ab 128 von 255 zählen zum Objekt. Für `isolated` enthält die Maske die ganze freigestellte Figur. Für `visible` zeigt die Maske nur die im Set sichtbaren Teile. Eine vordere Tür kann dafür ein Stück der Figur verdecken. Eine sichtbare Videoebene lässt sich mit `visible` noch nicht prüfen.
3. Verwende dieselbe Pose, Objektlage und Kamera wie in der Studienaufnahme. Kontrolliere Brennweite, Bildgröße und Beschnitt. Kalibriere bei Bedarf die [Kamera](Kameraprobe.md) anhand unabhängiger Messstellen. Korrigiere Objektivverzeichnung außerhalb von Meridian. Eine nachträgliche Verschiebung der Maske zur Verbesserung des Ergebnisses würde einen Lagefehler verbergen.
4. Übernimm die Masken als lokale Bildstudien in eine Arbeitskopie des Sets. Dokumentiere Herkunft, Rechte und Verwendung wie bei anderen [Referenzen](Referenzpaket.md). Originalbilder, Freistellung, Tiefenschätzung und Rekonstruktion verbleiben beim Lieferanten. Bewahre die Zuordnung zwischen Quellbild, Bildzeit und Maske auf. Das Studio lädt keine Modelle oder Bilddienste nach.

```powershell
.\studio.cmd ref-add SET profil.png --role geometry --origin supplied --rights study --credit "Kostümprobe" --use "Zurückgehaltene Seitenansicht der Standphase" --bind --json
.\studio.cmd schema shape-check --json
```

## Minimales Beispiel

Ersetze `r12345678` durch die bereitgestellte Referenzkennung. `subjects` enthält alle zu prüfenden Szenenobjekte. Nenne zum Beispiel ein separat montiertes Schwert ausdrücklich, wenn es in der Maske enthalten ist. Die Werte für die Überdeckung und die zulässige Konturabweichung sind Beispiele für diese Aufnahme.

```yaml
version: 1
subjects: [boot]
views:
  - id: profil
    reference: r12345678
    frame: 16
    portrait: false
    purpose: holdout
    channel: mask
    scope: visible
    min_iou: 0.97
    max_contour_px: 4
```

```powershell
.\studio.cmd shape-check SET Form.yaml --out Kontrolle --json
```

`frame` zählt ab null im betreffenden Set. Bei einem regulären Filmbild erkennt Meridian die Auflösung über die kurze Kante. `portrait: true` wählt die Hochformatkamera. Bei einem unskalierten Ausschnitt aus 1920 × 1080 mit Ursprung 420 Pixel von links und 130 von oben ergänze `window: {height: 1080, origin: [420, 130]}`. Die PNG-Datei bestimmt Breite und Höhe des Ausschnitts. Bei abweichendem Format ohne Angabe eines Fensters stoppt die Messung. Die ursprünglich verwendete kurze Kante muss gerade sein und zwischen 144 und 4320 Pixeln liegen. Pro PNG sind höchstens 4096 × 2160 Pixel Fläche möglich. Ein Prüflauf umfasst höchstens 128 Ansichten und 96 Millionen Pixel.

## Merkmale hinzufügen

Eine gute Überdeckung kann trotz verrutschter Augen, Schnürösen oder Gelenke bestehen. Verwende `inspect SET --frame N --height H --pixel X Y --json`, um auf einer klar sichtbaren Fläche eine [Marke](Kontakt.md) zu wählen. Vergleiche unter `surfaces.samples` die Felder `object`, `material_name` und `world_xyz_m`. Sichere das vollständige `pin` unter `marks`. Verwende als Sollwert die unabhängig beschriftete Position auf der Vorlage.

Dieses Beispiel erweitert die YAML-Datei in einer Python-Umgebung des Studios. Das ausgewählte Pixel stammt aus dem gerenderten Querformat mit 640 × 360 Pixeln. Das Sollpaar bezieht sich auf die Koordinaten der gelieferten PNG-Datei, bei `window` also auf den Ausschnitt. Die Koordinaten bezeichnen Pixelzentren und beginnen bei null links oben. Die Marke kann auch aus einer anderen Einstellung desselben Modells stammen.

```python
import json
import subprocess
import sys
from pathlib import Path
from meridian.io import read, write_yaml

plan = read(Path("Form.yaml"))
cmd = [sys.executable, "studio.py", "inspect", "SET", "--frame", "16",
       "--height", "360", "--pixel", "317", "160", "--json"]
reply = json.loads(subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout)
point = reply["surfaces"]["samples"][0]
if not reply["ok"] or point["object"] != "boot" or point["material_name"] != "Grommet":
    raise ValueError("Auswahl kontrollieren")
plan["marks"] = {"oese": point["pin"]}
plan["views"][0].update(points={"oese": [316.5, 160]}, max_point_px=2.0)
output = Path("Form-mit-Merkmal.yaml")
if output.exists():
    raise FileExistsError(output)
write_yaml(output, plan)
```

Nutze mit der neuen Datei einen neuen Ausgabeordner. Die Prüfung erwartet für jedes angegebene Merkmal eine tatsächliche Sichtlinie bis zur gewählten Fläche. Verdeckt eine andere Stelle desselben Objekts den Punkt, schlägt die Messung ebenfalls fehl. Die Tiefentoleranz ist der größere Wert aus 0,25 mm und zwei Millionsteln der Entfernung. Nutze für regulär unsichtbare Punkte eine andere Ansicht. Du kannst eine Marke in beliebig vielen Ansichten verwenden.

## Das Ergebnis auswerten

- Öffne `Shape.html` lokal im Ausgabeordner. Türkisblau zeigt fehlende Fläche, Orange überstehende Fläche, helle Bereiche die Übereinstimmung. Verwende die Pfeiltasten zum Wechseln der Ansicht und die Tasten 1 bis 3 für Differenz, Vorlage und Modell. Mit einem Klick auf das Bild vergrößerst du die gewählte Stelle. Die Schaltfläche für den Zoom wechselt zwischen einfacher, doppelter und vierfacher Größe.
- `metrics.iou` ist die gemeinsame Fläche geteilt durch die Vereinigungsfläche. Die Prozentwerte für Überstand und fehlende Fläche beziehen sich jeweils auf die Vorlage. Die Außen- und Innenkanten der Binärmasken werden mit acht Nachbarn ermittelt. Die Bildgrenze gilt außen als Hintergrund. Für jeden Konturpunkt wird die Entfernung zur nächsten Gegenkontur gemessen. `contour_p95_px` verwendet das größere der beiden aufgerundeten 95. Perzentile. `max_px` hält die größte einzelne Abweichung fest. Kleine Details brauchen zusätzliche Merkmale.
- `points` liefert Sollwert, projizierte Position, Abstand in Pixeln, Sichtbarkeit sowie zuerst getroffenes Objekt und Material. `shape.json` enthält auch die Kamera, Prüfsummen und die Ergebnisse für Aufbau und Kontrolle. `ok` bedeutet, dass die angegebenen Ansichten alle vereinbarten Grenzen einhalten. Bei Prüfung ausschließlich mit `fit` bleibt `groups.holdout.views` null. Der Prüfer kann eine echte Unabhängigkeit der angelieferten Vorlagen nicht nachweisen.
- Exitcode 0 meldet bestandene Prüfungen. Bei Exitcode 3 liegen auswertbare Abweichungen vor, bei 2 ist der Auftrag ungültig. Bei einem leeren Modellbild wird die Konturabweichung als `null` ausgegeben und die Ansicht fällt durch. Der Ordner enthält die verwendeten Binärmasken. Beachte ihre Weitergaberechte.

Die Prüfung nutzt eine ungestörte Lochkamera am ganzzahligen Zeitpunkt. Sie berücksichtigt starre Bewegungen, Skelett, Morph-Ziele und Löcher in GLB-Masken. Gedruckte Überlagerungen, separate Glasscheiben, shaderbasierter Wind, Haare ohne Geometrie, Nebel, Bewegungsunschärfe und Tiefenschärfe beeinflussen die Messung nicht. Kontrolliere Beleuchtung, Haut, Blick und schlüssige Bewegung zusätzlich im Film.
