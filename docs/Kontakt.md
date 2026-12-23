# Rutscht der Schuh auf der Stufe?

Ein Gelenk kann am vorgesehenen Ort bleiben, während sich das verformte Material darunter verschiebt. Prüfe deshalb Punkte direkt auf dem Modell. Die CPU folgt dem Dreieck auch nach einem Schnitt oder wenn die Kamera es aus dem Blick verliert.

## Zwei Stellen wählen

Betrachte ein unverzerrtes Einzelbild in der Größe der geplanten Aufnahme. Wähle eine Stelle nahe der Unterkante der Sohle und eine ebene Stelle auf der Trittfläche. Die Punkte dürfen aus unterschiedlichen Bildern desselben Sets stammen. Sichtbare Seitenflächen eines Absatzes können einige Millimeter höher liegen als die Unterseite. Für einen exakten Unterseitenpunkt kannst du zuerst eine weitere Kamera in einer Kopie des Projekts verwenden.

```powershell
.\studio.cmd inspect SET --frame 12 --height 1080 --pixel 965 661 --pixel 890 702 --json
```

Zähle ab null von links oben. `--portrait` verwendet die Hochformatkamera. Kontrolliere `object`, `world_xyz_m` und `normal_world` unter `surfaces.samples`. Kopiere pro Treffer den vollständigen Eintrag `pin`. Er enthält Objekt, Dreiecksnummer im Modell, drei baryzentrische Gewichte, die zum Betrachter zeigende Seite und einen Fingerabdruck der Geometrie. Ein Treffer auf dem Hintergrund hat keine Marke. Der Strahl überspringt Druckauflagen und berücksichtigt Löcher in GLB-Texturen mit Alphatest. Der CPU-Texturfilter kann an feinen Maskenrändern abweichen.

## Standphase prüfen

Dieses Beispiel setzt ein vorhandenes Set mit 48 Bildern bei 24 Bildern pro Sekunde voraus. Ersetze Objektkennungen, Pixel und Grenzen gemäß den sichtbaren Stellen und der Regie. Die vier Werte für den Bildausschnitt beziehen sich hier auf 1920 × 1080. Die Regel läuft im Intervall `[12, 31)`. Das Anheben des Fußes beginnt im Beispiel bei Bild 31.

```python
import json
import subprocess
import sys
from pathlib import Path

args = [sys.executable, "studio.py", "inspect", "SET", "--frame", "12", "--height", "1080",
        "--pixel", "965", "661", "--pixel", "890", "702", "--json"]
run = subprocess.run(args, stdout=subprocess.PIPE, check=True)
answer = json.loads(run.stdout)
a, b = answer["surfaces"]["samples"]
if not answer["ok"] or (a["object"], b["object"]) != ("boot", "step"):
    raise ValueError("Auswahl kontrollieren")
pair = dict(kind="contact", point=a["pin"], support=b["pin"], start=12, stop=31)
rules = dict(version=1, fps=24, frames=48, checks=[
    dict(pair, id="shoe-height", metric="gap_m", maximum=0.005),
    dict(pair, id="shoe-slide", metric="slip_m", maximum=0.003),
])
with Path("kontakt.json").open("x", encoding="utf-8") as f:
    json.dump(rules, f, indent=2)
```

```powershell
.\studio.cmd proof SET kontakt.json --phase motion --out Sichtung --json
```

Für eine geschnittene Produktion ergänze `--edit`, verwende den Produktionspfad und zähle `frames`, `start` und `stop` im fertigen Schnitt. Die Regel muss in derselben Welt bleiben. Beim Stand auf der Stufe verwende nur die Bilder mit anliegender Sohle. Für das Abrollen kann der Ballen eine eigene Marke mit späterem Ende bekommen.

| Messung in Metern | Bedeutung |
| --- | --- |
| `gap_m` | Betrag der senkrechten Entfernung zur Ebene des Auflagedreiecks |
| `penetration_m` | Tiefe hinter der gewählten Seite dieser Ebene, davor null |
| `slip_m` | Seitliche Verschiebung seit dem ersten geprüften Bild in den mitbewegten Achsen der Auflage |
| `distance_m` | Direkter Abstand zwischen den beiden Marken im Raum |

Die Ebene reicht über die Ränder des Dreiecks hinaus. Nutze bei schmalen Auflagen auch `distance_m`. Die erste Dreieckskante gibt eine Tangente vor. Die zweite Tangente steht senkrecht zur ersten und zur gewählten Normale. Eine gemeinsame starre Drehung beider Punkte ergibt keinen zusätzlichen Schlupf. Bei einer sich dehnenden Auflage können sich auch diese Abstände ändern.

## Bericht lesen

`Proof.html` zeigt den seitlichen Weg von oben und die Höhe über die Zeit. Orange markiert die größte Verschiebung und die extremen Höhen. Ein gestrichelter Kreis markiert bei `slip_m` die zulässige Verschiebung. `proof.json` enthält unter `checks[].contact` die Punkte mit der größten und kleinsten Messung (`highest` und `lowest`), den Extrema des vorzeichenbehafteten Abstands (`front` und `back`) und dem größten Versatz (`drift`). `frame` ist die Bildnummer im Schnitt, `source_frame` die Bildnummer des Sets. `signed_gap_m` ist auf der gewählten Vorderseite positiv. Die Übersicht `path` zeigt bei langen Aufnahmen eine Auswahl einschließlich der Extremwerte. `samples` und die Grenzprüfung erfassen jedes ganze Bild.

Die Marken bleiben bei Kamerafahrten, neuen Clipzeiten und Lageänderungen gültig. Ändert sich die Geometrie, wähle beide Punkte erneut. Bei einer Figur bindet die Marke die GLB-Datei samt Maßstab. Der Prüfer berechnet nur die benötigten Dreiecksecken mit den Skinning- und Morph-Funktionen des Renderers.

Die Prüfung beschreibt zwei ausgewählte Stellen. Für eine ganze, starre Karosserie verwende zusätzlich [passage](Abnahme.md#eine-einfahrt-vor-dem-render-prüfen). Für die Wirkung im Bild prüfe auch benachbarte Filmaufnahmen. Zwischenzeiten des Verschlusses, Wind im Shader, Partikel, Brechung und Videoebenen bleiben außerhalb dieser Messung. `inspect --pixel` verlangt ein Set ohne Videoebenen. Die Prüfung erzeugt weder eine Gehbewegung noch eine automatische Gegenbewegung der Gelenke.

Für [feuchte Abdrücke](Abdruck.md) kann die Marke der tragenden Fläche auch die Mitte eines kleinen Messfelds bestimmen. `compile` meldet dann die tiefsten Eckpunkte der aufsetzenden Geometrie in diesem Bereich, auch beim Anheben und Abrollen.
