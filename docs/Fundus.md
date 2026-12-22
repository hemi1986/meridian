# Fundus

Mit `catalog` fragt ein Agent alle Generatoren ab. Die Option `--out` erzeugt einen lokalen Bildkatalog. Ein kompletter Durchlauf baut die Modelle auf der CPU. Er benötigt keine GPU, Filmdatei oder Netzwerkverbindung.

```powershell
.\studio.cmd catalog --json
.\studio.cmd catalog --out .work/fundus --json
.\studio.cmd catalog --assets rail.motor@1,rail.axle@1,rail.leaves@1 --out .work/triebwagen --json
.\studio.cmd describe rail.motor@1 --json
```

## Ein Objekt finden

Öffne `Katalog.html`. Suche etwa nach „Triebwagen“, `rail.motor` oder dem Anschluss `sill`. Wähle eine Ansicht und markiere den Anschluss. Seine Position und Drehung stehen in lokalen Metern und Grad unter dem Bild. Der Punkt kann hinter einer Wand liegen. Die maßstäbliche Leiste gehört zur aktuellen Ansicht. Füge das Objekt mit einer eigenen eindeutigen ID in die Liste `objects` des Sets ein. Angaben zu Achsen und weiteren nötigen Bauteilen stehen unter „Parameter und Bauhinweise“.

Beim ersten Öffnen siehst du die neueste enthaltene Version jedes Generators. „Alle Versionen“ blendet auch die älteren für bestehende Projekte ein. Ein Klick öffnet beispielsweise `Katalog.html#works.pump@2`. Kopiere bei der Weitergabe den ganzen Ausgabeordner mit seinem Unterordner `views`.

## Bauform und Oberfläche

Bei den [Formteilen](Formteile.md) zeigt der Katalog die im Beispiel vorhandenen Materialflächen. Die Auswahl erzeugt eine `finish_map` im kopierbaren Szenenausschnitt. Die Modellansicht zeigt die Ausgangsgeometrie. Beurteile die neue Oberfläche anschließend im Studiolicht. Bei einem Modellwechsel prüfe die verfügbaren Flächen erneut, da sie sich mit der Version ändern können.

In `catalog.json` nennt `refinement` die registrierte Nachfolgeform, falls vorhanden. `finish_slots` enthält die belegbaren Flächen des Beispiels. Bei extrem flachen Teilen kann eine exakt seitliche Ansicht schmaler als 1,5 Pixel werden. Dann kippt diese Ansicht um neun Grad. `tilt_deg`, `eye` und `project` gehören immer zum tatsächlich gespeicherten Bild.

## Straßenzüge zusammenstellen

Das [Marktbeispiel](../fixtures/nordkai/market.yaml) kombiniert eine Ladenzeile mit einem freistehenden Zeitungsstand und Straßenbäumen. Beim Zusammenstellen eigener Außenräume helfen diese Maße.

| Bauteil | Wahl der Parameter |
| --- | --- |
| `city.shops@1` | `bays` bestimmt die Breite in Feldern à 2,86 m. Plane je Geschäft mindestens zwei Felder. Bei `names: [BUCHHANDEL, FOTO, KAFFEE]` schließt `closed: [1]` das mittlere Geschäft mit einem Rollladen. Türen, Schilder und Auslagen haben eigene Anschlüsse, gezählt ab null. Die Front zeigt nach +Z. |
| `street.tree@1` | Die erste Gabelung liegt bei `clearance`, die Sollhöhe bei `height`. Lass dazwischen mindestens 2 m. `radius` ist der ungefähre Kronenradius. Setze `leaves: 0` für kahle Äste und `grate: false` für offene Erde. |
| `street.planter@1` | Holzfass, Blätter und einzelne Blüten. Mit `paint`, `leaf` und `flower` lässt sich die Farbpalette des Ortes aufgreifen. |
| `ground.leaves@1` | Verteilt `count` gefaltete Blätter in einem Feld von `width` × `depth` Metern. Das Feld auf einem ebenen Boden platzieren. Die Blätter ragen am Rand über ihre Ansatzpunkte hinaus. |

## Einen Drehort planen

`catalog.json` enthält dieselben Bauteile wie die Seite. `assets` ist eine Liste mit Versionsnamen unter `id`. Suche nach der ID anstelle einer Listenposition. `object` enthält ein nutzbares Beispiel, `defaults` die vollständigen Parameter des dargestellten Modells. Bei `kit.cable@1` sind Punktfolge und Radius Beispielwerte. Die drei Importwege unter `library.*` benötigen eine zugelieferte Datei und liefern deshalb Pflichtfelder ohne Maße oder Abbildungen.

```python
import json
from pathlib import Path

root = Path(".work/fundus")
index = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
parts = {p["id"]: p for p in index["assets"]}
motor = parts["rail.motor@1"]
print(motor["size_m"], motor["anchors"]["doors"])
print(motor["object"])
```

- `low_m` und `high_m` bezeichnen die lokalen Grenzen der erzeugten Dreiecke. `size_m` gibt die Differenz in X, Y, Z an. Anbauteile, Schwenkbereiche und Bewegungsbahnen sind darin noch nicht enthalten. Die Kupplungen des Triebwagens gehören zum Rumpf. Für einen 17,07 m langen Wagenkasten ergeben sich damit 18,32 m Gesamtlänge. Die vier Radsätze sind eigene Objekte.
- `views` enthält für jede Ansicht Bildpfad, Prüfsumme und `project`. Die Multiplikation der 2×4-Matrix mit `[x,y,z,1]` ergibt relative Bildkoordinaten, von der linken oberen Ecke aus nach rechts und unten. Für die Pixelposition multipliziere sie mit Breite und Höhe aus `size`. Die Projektion ist orthografisch.
- Die Abbildungen verwenden Dreiecke, Farbwerte und Beschriftungen des Generators unter festem Licht. Glas, Alterung im Materialshader, Spiegelung und räumliche Beleuchtung werden im Filmrenderer beurteilt. Bei geänderten Maßen, Zufallswerten oder Teilen kontrolliere das aufgebaute Set per [Drehplan](Szenenbau.md) und [Bewegungsprobe](Referenzpaket.md).
