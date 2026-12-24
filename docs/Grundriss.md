# Vom Storyboard zum Raum

Mit dem [Storyboard der Pförtnerloge](../fixtures/rooms/Storyboard.md) und der [kurzen Regie](../fixtures/rooms/Regie.yaml) entsteht ein Raum mit angrenzendem Flur. Der Text liefert die Maße des Hauptraums, die Fensterzahl, Fliesen, Installationen und eine offene Flügeltür. Die Regie legt Gestaltung, Hof, Möbelpositionen und Kamera fest. Der Generator wählt unter anderem die Flurtiefe, die Fensterbreite und den Heizkörperplatz.

## Erster Durchlauf

Für [Glas und Fensterschäden](Glas.md) dient `glazing` am Fenster. Setze `cracked` für Sprünge, `shattered` für ein Loch mit Splittern oder `frosted` für Milchglas. Mit `residue` bestimmst du die Verschmutzung. `broken: true` entfernt wie bisher die ganze Verglasung.

Die Loge verwendet `density: bare` für die vorgegebenen Möbel und `dressing: auto` für die [kleinen Requisiten und Verschmutzung](Ausstattung.md). Verwende `dressing: false` für einen Vergleich ohne diese Ergänzungen. Ein neuer Grundriss bekommt ohne Schadenshinweis und ohne Regievorgabe intakte Wände und Fliesen.

Für den vollautomatischen Durchlauf lass beim ersten Kommando `--guide fixtures/rooms/Regie.yaml` weg. Bei einer einzigen offenen Verbindung ordnet die Regie „durch die Tür“ und „Gegenblick zur Tür“ zwei Seiten derselben Öffnung zu. Das Beispiel lässt sich so mit dem Storyboard allein aufbauen. Der Hof, die genauen Kamerawinkel und die festen Möbelplätze kommen erst mit der Regie hinzu. Verwende für den Vergleich zwei getrennte Ausgabeordner.

```sh
python studio.py breakdown fixtures/rooms/Storyboard.md --guide fixtures/rooms/Regie.yaml --out Arbeit/Loge --json
python studio.py design Arbeit/Loge/breakdown.json --out Arbeit/Set --json
python studio.py schema floorplan --json
python studio.py describe room.plan@1 --json
```

Öffne zuerst `Arbeit/Loge/Auftrag.html`. Prüfe vor allem die Trennwand, die Fensterseite und die Zuordnung der Einbauten. Lies unter `reading` in `breakdown.json` die Zeilen- und Einstellungsnummern nach. `architecture.plan` enthält den Vorschlag. `connections` nennt die Räume an beiden Seiten einer Öffnung, `service_offsets` die aufgelösten Einbaupositionen und `anchors` die Kameraziele. Die Maße in der Skizze sind Wandachsmaße.

Für eine Änderung bearbeite `floorplan` in der Regie. Erzeuge in einem neuen Ordner einen Auftrag mit `breakdown Arbeit/Loge/brief.json --guide Arbeit/Loge/guide.yaml --out Arbeit/Variante --json`. Ein vorhandener Grundriss hat Vorrang. Mit `architecture: plan` ohne `floorplan` lässt sich ein neuer Vorschlag anfordern. Bei expliziten Daten gehören Fenster unter `floorplan.openings`. Falls du auch `room` angibst, müssen die Maße übereinstimmen.

Bei einem allgemeinen Innenraum reicht als Auslöser schon ein Flur mit Tür. Alternativ braucht es mindestens drei verschiedene Ausbauhinweise, darunter Tür oder Fenster. Explizite Räume, Archiv, Werkhalle und Außenwelten behalten ihre eigenen Regeln. Bei Unsicherheit setzt der Agent `setting: interior` und `architecture: plan`. Fehlen Maße, beträgt der Vorschlag 8 × 7 × 3,62 m. Wiederholte Erwähnungen in Folgeschnitten meinen zunächst dasselbe Bauteil. Eine Angabe wie „links zwei Fenster“ liefert Seite und Zahl. Bei mehreren verschiedenartigen Verbindungen oder unklarem Seitenwechsel trägt der Agent die einzelnen Öffnungen ein.

## Drei Räume mit versetztem Anbau

```yaml
version: 1
setting: interior
density: bare
floorplan:
  height: 3.5
  damage: 0.48
  frame: "534f40"
  rooms:
    main: {size: [8, 6], lining: tile, dado: 1.65, floor: tile}
    flur: {at: [0, 4.2], size: [8, 2.4], lining: panel, floor: stone}
    lager: {at: [5.5, -1], size: [3, 4], lining: paper, floor: wood}
  openings:
    eingang: {side: front, width: 1.8, kind: door}
    nebenraum: {side: right, offset: -1, kind: passage, width: 1.2}
    hof: {side: left, offset: -0.5, kind: window, width: 2.4, sill: 1, height: 1.95}
  services:
    heizung: {side: left, kind: radiator, width: 1.75, offset: -0.5}
    strang: {side: back, kind: pipes, width: 5.2}
    leitung: {room: flur, side: front, kind: cable, width: 4.4}
```

- Ein Meter ist eine Welteinheit. Y zeigt nach oben, der Boden liegt bei Y = 0. `main` liegt mittig bei X/Z = 0/0. `size` bedeutet Breite und Tiefe, `at` bezeichnet den Mittelpunkt in X und Z. Für einen Anbau müssen sich zwei Rechtecke an ihren Wandachsen treffen. Das Lager beginnt bei X = 5,5 − 1,5 = 4 m. Dort endet der Hauptraum.
- `front` liegt bei +Z, `back` bei −Z, `left` bei −X und `right` bei +X. `offset` zählt ab der jeweiligen Wandmitte immer in Richtung +X oder +Z. Ohne `room` gehört ein Eintrag zu `main`. Die Wand ist 18,2 cm dick. Jede Seite bekommt ihren eigenen Belag. Plane mindestens 19 cm Abstand zu Ecken und Wandanschlüssen ein.
- Definiere jede geteilte Öffnung einmal. `door` erhält ab 1,36 m Breite zwei Flügel. `closed: true` stellt sie geschlossen dar. `passage` lässt den Durchgang frei. Bei `window` ist `sill` die Höhe der Unterkante. `broken: true` lässt das Glas weg und beschädigt den Rahmen. Intakte Fenster bekommen im Set die vorhandene Glasfläche mit Verschmutzung und bei Regen Tropfen. `courtyard: true` in der Regie ergänzt die Straßenseite am ersten Außenfenster in alphabetischer ID-Reihenfolge.
- Für `lining` gibt es Putz (`plaster`), Fliesen (`tile`), Tapete (`paper`) und Holzvertäfelung (`panel`). `dado` bestimmt die Höhe der Fliesen oder der Vertäfelung. Nutze `wall`, `trim` und `paving` für lokale Farben in sechsstelliger sRGB-Hexschreibweise. `damage` reicht von 0 bis 1 und steuert Bruchstellen, fehlende Fliesen und abgelösten Putz. Der Seed hält die Verteilung für denselben Bauplan stabil.
- Rohrpaare, Kabel und Heizkörper erhalten ohne `offset` einen freien Abschnitt auf der gewählten Wand. Mit `y` setzt du ihre Montagehöhe. Feste Positionen müssen passen. Für einen automatisch ausgelassenen Vorschlag erscheint `check_service_position`. Kontrolliere Türen, Möbel und Sichtachsen zusätzlich in der Kameraprobe.

## Kamera und Wiederverwendung

Die Ziele heißen z. B. `hall:main`, `hall:flur`, `hall:eingang` und `hall:heizung`. An einem Wandziel zeigt die lokale +Z-Achse in den zugeordneten Raum. Wähle für den Blick vom Flur in den Hauptraum am Eingang der Beispielregie `yaw: 180`. Für den Gegenblick benutze denselben Aufbau. `design` erzeugt `Design.html` und `shoot/Plan.html`. Eine weitere Einstellung kann mit `design Nachaufnahme.md --set-from Arbeit/Set --out Arbeit/Nachaufnahme --json` das geprüfte Set wiederverwenden.

Eine Grundfläche fasst bis zu zwölf verbundene rechteckige Räume mit gemeinsamer Deckenhöhe und zusammen 1600 m². Es gibt bis zu 16 Fenster. Beachte das gesamte Lichtbudget von 16 Flächenleuchten einschließlich der Außenfenster. Automatisch gepackte Möbel stehen in `main`. Für andere Räume gib die Weltposition über `objects.ID.pos` an. Bei mehreren Räumen begrenzt das Rechteck des Hauptraums die Kamera nicht. Prüfe bei langen Fahrten die Wände entlang des Weges. Die Vorschau zeigt Stichproben. Freie Kurven, Treppen, bewegte Türflügel und eine Vermessung aus ungekennzeichneten Fotos sind hier nicht enthalten.
