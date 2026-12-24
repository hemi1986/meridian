# Statisten und Menschenmengen

Mit `set.crowd@1` bevölkert eine Regie einen Gehweg, stellt eine Warteschlange auf oder lässt mehrere Menschen im Gespräch zusammenstehen. Jede Person hat ein räumliches Modell mit 17 Gelenktransformationen, Haut, Haaren, Schuhen und Kleidung. Ein Objekt genügt auch für eine einzelne Person. Die [Matinee](../fixtures/crowd/studio/scene.yaml) ist ein vollständiges Set für diese drei Situationen. Es läuft offline, ohne Modelldownload oder Bildgenerator.

## Vom Storyboard zur Position

Bei einer engeren Kamera lassen sich [einzelne Plätze mit externen Figuren besetzen](Besetzung.md). Der ursprüngliche Platzindex zählt auch nach einem Wechsel. In `reserved` stehen die bereits belegten Indizes ab null.

Eine Regieanweisung wie „Das Foyer öffnet. Fünf Wartende rücken mit kurzem Abstand nach. Ein Passant kreuzt das Bild“ braucht zwei freie Spuren. In einem bestehenden `studio/scene.yaml` stehen unter `objects` zum Beispiel diese Einträge.

```yaml
- id: gaeste
  asset: set.crowd@1
  seed: 56
  pos: [0, 0, 0]
  rot: [0, -90, 0]
  params:
    count: 5
    spacing_m: 0.94
    wardrobe: classic
    cast:
      - {outfit: coat, hat: fedora, carry: ticket, color: '384555', height_m: 1.83}
      - {outfit: dress, hat: none, carry: bag, color: '9c463e', gaze_deg: 29}
    advances:
      - {frame: 4, duration: 22, distance_m: 0.55, stagger: 6}
- id: quer
  asset: set.crowd@1
  seed: 72
  pos: [-2.4, 0, 1.8]
  rot: [0, 90, 0]
  params:
    speed_m_s: 1.36
    cast: [{outfit: suit, hat: cap, carry: case, color: '384655'}]
```

Die Wartenden schauen nach `−X` und stehen hintereinander bei wachsendem X. Person eins startet in Bild 4, die letzte in Bild 28. Mit Bild 50 haben alle ihren neuen Platz erreicht. Der Passant geht von links nach rechts. Bei 24 Bildern pro Sekunde ist er in Bild 48 genau 2,72 Meter weiter. Die Zeit bezieht sich auf den ganzen Film, auch bei einer neuen Kamera oder einer einzeln berechneten Aufnahme.

## Aufstellung und Bewegung

| Parameter | Wirkung |
| --- | --- |
| `pos` und `rot` am Objekt | Y ist die Höhe der Schuhsohlen. Vorwärts liegt lokal bei `+Z`. Die Drehung um Y legt die Spur fest. |
| `count` | 1 bis 48 Personen je Objekt. Für verschiedene Geschwindigkeiten, Blickachsen und Abstände mehrere Objekte verwenden. |
| `formation` | `queue` stellt die Vorderperson an den Ursprung. `rows` zentriert die erste Reihe am Ursprung und verteilt `columns` Plätze. Weitere Reihen folgen nach `−Z`. `circle` stellt mindestens zwei Personen um den Ursprung mit Blick nach innen. |
| `spacing_m` und `jitter_m` | Abstand der Mittelpunkte und Radius des zufälligen Versatzes. Nach dem Versatz müssen rechnerisch mindestens 60 cm zwischen den Mittelpunkten bleiben. `jitter_m: 0` hält das Raster exakt. |
| `speed_m_s` | Stetige Bewegung ab Bild 0 auf einer ebenen, geraden Bahn. Der Gangzyklus folgt dem zurückgelegten Weg. |
| `advances` | Liste kurzer Bewegungen aus dem Stand mit je zwei Schritten. `frame` ist der Start der ersten Reihe, `duration` die Dauer pro Person in Bildern, `distance_m` die Strecke und `stagger` die Verzögerung je Reihe in Bildern. |
| `energy` | Stärke der Nebenbewegungen von 0 bis 1,5. Bei 0 bleiben geplante Schritte erhalten. |

Pro Gruppe gilt eine Bewegungsart. Kreise bleiben am Ort. Eine zusätzliche `motion` am Gruppenobjekt würde die Standfüße verschieben und wird abgewiesen. Auf einer bewegten Plattform kann `attach` die Gruppe als Ganzes mitnehmen.

Für den Weg einer einzelnen Person mit Anhalten, Warten und Drehen gibt es [`walks`](Besetzung.md#anhalten-und-nachrücken). Trage die Liste direkt bei `set.crowd@1` unter `params` ein. Die markierte Figur kann später mit `cast` in eine GLB-Rolle überführt werden. Dabei bleibt ihr Weg erhalten.

## Wiederkehrende Gesichter und Kostüme

`wardrobe: everyday` verwendet vor allem Jacken, Pullover und Mäntel. `classic` wählt Anzüge, Kleider, Mäntel und Hüte. `palette` begrenzt die zufälligen Hauptfarben auf eine Liste sechsstelliger RGB-Hexwerte. Ein expliziter Eintrag in `cast` hat Vorrang.

Die Reihenfolge in `cast` entspricht den Plätzen ab der ersten Reihe. `{}` lässt einen Platz automatisch besetzen. Ein Eintrag kann die folgenden Werte setzen.

| Feld | Auswahl |
| --- | --- |
| `seed` | Eigene Zahl von 0 bis 4294967295. Bei einem Wechsel von Gruppe oder Set wieder mitgeben. |
| `height_m` | Nominelle Körpergröße von 1,42 bis 2,12 Metern. Haltung, Schuhe, Haare und Hut beeinflussen die sichtbare Höhe. |
| `outfit` | `coat`, `dress`, `suit`, `jacket`, `sweater` |
| `hat` | `none`, `fedora`, `pillbox`, `cap` |
| `carry` | `none`, `ticket`, `bag`, `case`, `umbrella` |
| `color`, `skin` und `hair` | Hauptfarbe der Kleidung, Hautton und Haarfarbe als Hexwerte in Anführungszeichen. |
| `gaze_deg` | Grunddrehung des Kopfes zwischen −65 und +65 Grad. Positiv zeigt zur lokalen `+X`-Seite. |

`inspect` liefert für jeden Platz den verwendeten Seed. Bei einem Anschluss dieselben Vorgaben und dieselbe Studio-Version verwenden. Eine neue Mantelfarbe ändert weder Schrittphase noch Körpergröße.

## Abnahme vor dem Film

```powershell
python studio.py describe set.crowd@1 --json
python studio.py validate fixtures/crowd --json
python studio.py plan fixtures/crowd --timing --json
python studio.py inspect fixtures/crowd --frame 30 --json
```

Im Regieplan zeigen die `crowd`-Spuren Anzahl, Formation und Zeitpunkte des Nachrückens. `inspect` liefert bei `crowds.schlange` für jede Person die Position `local_m`, Blickrichtung `look`, Vorwärtsstrecke `travel_m` und die beiden Bodenkontakte `planted`. Position und Blickrichtung gelten im Koordinatensystem des Gruppenobjekts. Dessen aktuelle Weltmatrix steht unter `objects.schlange`.

Prüfe vor allem die engste Begegnung, die ersten Schritte und den Anschluss über den Schnitt. Ein offener Schirm hat rund 1,18 Meter Durchmesser und liegt seitlich versetzt über der Hand. Gepäck und Mäntel brauchen Platz. Abstände zwischen Gruppen, Hindernissen und Treppen überprüft die Regie. Die Bewegungen sind analytisch, ohne automatische Navigation oder Kollisionserkennung. Die Kleidung folgt den Gelenken. Extreme Überlagerungen bleiben möglich.

## Wann die Besetzung wechseln sollte

Die Modelle sind erwachsene Statisten für Totalen und Halbtotalen. Ihre Blicke, Schritte, Körperhaltungen und Handbewegungen werden aus Seed und Filmzeit berechnet. Für eine lesbare Mimik, einen Dialog oder eine bestimmte Identität verwende eine [extern gelieferte Figur oder Darbietung](Figuren.md). Das [Beispiel mit einem externen Charaktereditor](Figuren.md#humanoit-als-externer-editor) zeigt die Übergabe. Die [Quellen](Quellen.md) dokumentieren das vereinfachte Kopfnetz.
