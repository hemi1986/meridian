# Requisiten und Pflegezustand

Meridian ergänzt den Raum nach der Aufstellung der Hauptmöbel. Die [Pförtnerloge](../fixtures/rooms/Regie.yaml) zeigt einen Empfang mit Telefon, Papierablage, Schlüsseln und Aushängen. Die Ausstattung bleibt im Gegenblick an ihrem Platz. Die Regie benötigt dafür nur `dressing: auto`.

## Vom Bild zur Regie

Lies zuerst den Zweck des Raums aus Titel und Storyboard. Vergleiche die freien Flächen und den Pflegezustand in der Übersicht, im Gegenblick und in einer passenden Materialstudie. Ein Agent kann die beobachteten Werte in die Regie übernehmen. Meridian wertet für diese Automatik deutsche und englische Textsignale aus. Es gibt keine automatische Bilderkennung der Gegenstände.

Bei neuen Innenräumen mit `room.plan@1` ist die Automatik aktiv, außer bei `density: bare`. Mit `dressing: auto` können auch bei `bare` kleine Requisiten hinzukommen. In anderen Innenräumen mit Boden sind freie Tische und Bodenbereiche nutzbar. Wandobjekte benötigen einen ungedrehten Grundriss am Ursprung. Bei `dressing: false` entfällt dieser ganze Schritt. Eine vorher gebaute `venue.yaml` ohne `dressing` bleibt beim erneuten Staging unverändert.

### Beispiel für eine volle, saubere Wohnung

```yaml
version: 1
setting: interior
architecture: plan
wear: 0.0
dressing:
  use: home
  amount: 0.85
  disorder: 0.24
  soil: 0.0
  litter: 0.0
  omit: [clock]
```

Nur angegebene Felder überschreiben die Ableitung aus dem Text. Die vier Intensitäten von 0 bis 1 beschreiben Tendenzen. Die tatsächlich verfügbare Fläche bestimmt die Anzahl.

| Feld | Wirkung |
| --- | --- |
| `use` | `office` für Büro und Empfang, `workshop` für Werkstatt, `home` für Wohnen, `care` für Behandlung und Labor, `shop` für Verkauf, `neutral` als allgemeine Auswahl |
| `amount` | Menge der Gebrauchsgegenstände. Bei 0 entfallen im Grundriss auch die frei vorgeschlagenen Hauptmöbel. Explizit gesetzte Objekte bleiben erhalten. |
| `disorder` | Winkel der Gegenstände, Ordnung von Zetteln und Hakenleisten |
| `soil` | Oberflächenschmutz, Ablagerungen und ab höheren Werten kleine Häufchen am Boden |
| `litter` | Lose Blätter, Zettel, Papierknäuel und bei beschädigtem Ausbau Splitter |
| `omit` | Liste der auszulassenden Zusätze. `papers` unterdrückt auch lose Formulare und Ablage, `tools` die Werkzeugwand, `books` oder `bottles` das bestückte Regal. |

`wear` und das Feld `floorplan.damage` für Bauschäden bleiben separat. Für einen gereinigten Altbau kann die Fassade beschädigt bleiben. Für eine intakte Variante eines vorhandenen Plans setze zusätzlich `floorplan.damage` und `wear` auf 0.

### Verfügbare Zusätze

- Auf Tisch und Schrank stehen je nach Nutzung `phone`, `organizer`, `pencils`, `papers`, `books`, `plant`, `tools` oder `bottles`.
- Für freie Wände gibt es `board`, `clock`, `hooks`, `shelf`, `print` und `rack`.
- Am Boden können `bin`, `basket`, `boxes` und `plant` stehen. Dazu kommen je nach Zustand `sheet`, `leaf`, `chips`, `litter` und `grit`.

## Einen Aufbau prüfen

```powershell
python studio.py breakdown fixtures/rooms/Storyboard.md --guide fixtures/rooms/Regie.yaml --out Arbeit/Auftrag --json
python studio.py design Arbeit/Auftrag/breakdown.json --out Arbeit/Loge --json
python studio.py describe set.dressing@1 --json
```

1. Kontrolliere in `Auftrag.html` die erkannte Nutzung und die vier Werte. Passe bei Bedarf die Eingaberegie an und plane in einem neuen Verzeichnis.
2. Prüfe in `design.json` unter `dressing` die Verteilung mit `counts` und die einzelnen Positionen mit `placements`. `omitted_no_space` benennt Requisiten ohne geeigneten Platz. Lose Reste werden nur an passenden Stellen verteilt. Die gesamte Gruppe ist auf 320 Einträge begrenzt. `omitted_budget` nennt gegebenenfalls den Überhang.
3. Kontrolliere Tischkanten, wichtige Vordergrundobjekte und Türdurchgänge in beiden Kameras. Ein identischer Seed und dieselbe Aufstellung ergeben dieselben Positionen. Mit `--cameras-from Arbeit/Loge/shoot/stage.json` vergleichst du Varianten. Mit `--set-from Arbeit/Loge` bleibt die gesamte Welt für einen Folgeschnitt erhalten.

## Grenzen

Die Flaschengruppen auf Tisch und Regal verwenden das [Glasrezept](Glas.md) mit reduziertem Umfangsdetail. Für einen bestimmten Füllstand oder eine Nahaufnahme gib `bottle` als eigenes Objekt an und verwende bei Bedarf `dressing.omit: [bottles]`.

Die freien Stellflächen stammen von festen Standardtischen und Schränken. Die Platzierung berücksichtigt reservierte Bereiche, belegte Rechtecke und die Öffnungen im Grundriss. Das ist eine Näherung für Hintergrundrequisiten. Kontrolliere ungewöhnliche Geometrie in der Kameraprobe. Die Schmutzschicht betrifft die prozeduralen Raum- und Einrichtungsoberflächen. Importierte Modelle behalten ihren eigenen Materialaufbau.

Alle Zusätze bilden zusammen `room-details` mit dem Rezept `set.dressing@1`. Ein Gegenstand mit eigener Bewegung, Nahaufnahme, Beschriftung oder präziser historischer Form gehört als [eigene Requisite](Requisiten.md) ins Inventar. Entferne sein allgemeines Gegenstück über `omit`. Bei einer Welt mit eigener Formensprache kann der Agent die Ausstattung abschalten und die Werkzeuge aus dem [Architekturbaukasten](Grundriss.md) weiterverwenden.
