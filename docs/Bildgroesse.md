# Motivgröße aus einer Bildvorlage

Meridian kann beim Dreh die sichtbare Länge einer Schriftzeile aus einem früheren Bild übernehmen. Die Kamera darf die Perspektive wechseln. Die Größe der Mappe und des Aufdrucks in der Welt bleibt gleich. Liegt das frühere Set vollständig vor, übernimmt [shot-guide](Anschluss.md) diese Messung automatisch.

## Ohne Bilddatei ausprobieren

Kopiere den folgenden Auftrag nach `Breite.yaml`. Die Strecke von `label_left` bis `label_right` bezeichnet den gedruckten Text. Für einen [Anschluss auf den Rahmen](Anschluss.md#was-soll-gleich-groß-bleiben) verwende `border_left` und `border_right`. Für die nominelle Höhe der Großbuchstaben stehen `cap_top` und `cap_bottom` bereit.

```yaml
version: 1
shots:
  shot-002:
    target: dossier:label
    screen: {at: [0.50, 0.50], basis: anchor}
    span:
      anchors: [dossier:label_left, dossier:label_right]
      width: 0.24
    portrait:
      span:
        anchors: [dossier:label_left, dossier:label_right]
        width: 0.43
```

```powershell
python studio.py design fixtures/nah/Akte.md --id kartei --guide Breite.yaml --out Breite --preview-height 360
```

Öffne `Breite/Design.html#shot-002-16x9`. Im Querformat misst der Aufdruck 24 Prozent der Bildbreite, im Hochformat 43 Prozent. Die grüne Linie zeigt die beiden tatsächlich projizierten Messpunkte, der orange Kreis das Kameraziel. Mit „Bildraster“ lassen sich die Markierungen ausblenden.

## Position und Größe aus einem Foto

1. Verwende ein eigenes Foto, ein extern geliefertes Standbild oder einen früheren Render. Für ein Video wählt der Agent das Einzelbild und protokolliert dessen Zeitpunkt. Gib für jede Studie die tatsächliche Herkunft, Rechte und Verwendung an. Das [Quellenbeispiel](Bildaufteilung.md#einen-punkt-aus-einer-bildstudie-übernehmen) verwendet `Vorlagen/Weit.png` und `Vorlagen/Hoch.png` mit der Rolle `camera` und `rights: study`.
2. Miss in der vollständig sichtbaren, aufrecht gedrehten Datei die Motivmitte und zwei wiedererkennbare Punkte mit passendem Anker am Modell. Wähle möglichst weit auseinanderliegende sichtbare Enden auf der Oberfläche. Teile X durch die Bildbreite und Y durch die Höhe, jeweils von links oben gemessen. Eingebrannte Balken und Beschnitt verändern das Ergebnis.
3. Das Beispiel `Schrift.yaml` bezieht sich auf zwei frühere Aufnahmen von „Schlüssel 17“. Die Breite wurde am Anfang des S und am Ende der 7 etwa auf halber Buchstabenhöhe abgelesen. Im Querformat waren das ungefähr (364, 275,5) und (593, 264,5) bei 960 × 540 Pixeln. Trage für eigene Bilder deine Messwerte ein.

```yaml
version: 1
observations:
  - source: Weit.png
    screens:
      - shot: shot-002
        target: dossier:label
        point: [0.50, 0.50]
        span:
          anchors: [dossier:label_left, dossier:label_right]
          points: [[0.3791667, 0.5101852], [0.6177083, 0.4898148]]
  - source: Hoch.png
    screens:
      - shot: shot-002
        target: dossier:label
        format: portrait
        point: [0.50, 0.50]
        span:
          anchors: [dossier:label_left, dossier:label_right]
          points: [[0.2833333, 0.5057292], [0.7111111, 0.4942708]]
shots:
  shot-002:
    target: dossier:label
    yaw: -24
    pitch: 59
    arc: 0
    pitch_arc: 0
    fill: 0.46
    fov: 27
```

```powershell
python studio.py design fixtures/nah/Akte.md --id kartei --images Vorlagen --credits Quellen.yaml --guide Schrift.yaml --out Schrift --preview-height 360
```

Als Kontrollversuch kannst du unter beiden `screens`-Einträgen jeweils den Block `span` mit den beiden Unterzeilen weglassen. Wähle für den Vergleich einen anderen Ausgabeordner. Die Vorgabe für die Mitte bleibt gleich, die Größe ergibt sich dann aus den üblichen Kameraeinstellungen.

## Was wird gemessen?

- Die Länge ist der euklidische Abstand auf dem Sensor geteilt durch die Bildbreite. Auch ein diagonaler Strich zählt mit seiner ganzen Länge. Aus den normierten Koordinaten und den aufrechten Bildmaßen folgt `sqrt(Δu² + (Δv × Höhe / Breite)²)`. Markierungen sind Schätzungen. Bei 960 Pixeln Breite können zwei um je einen Pixel verschobene Endpunkte schon etwa 0,21 Prozentpunkte Unterschied machen.
- Die Strecke legt weder Neigung noch Ausrichtung oder Position ihrer Endpunkte einzeln fest. Der eigene `point` steuert die Lage des Zielankers. Zusätzliche Vorgaben für die Seitenreihenfolge gehören in `left_of`. Für die Rekonstruktion einer Kamerapose aus mehreren bekannten Punkten gibt es `camera-fit`. Für physische Abmessungen einer ebenen Fläche siehe [Bildmaße](Bildmasse.md).
- Pro Take und Format ist eine Strecke möglich. Das Hochformat übernimmt keine Strecke aus dem Querformat. Bei einem Bild mit `edge: both` oder ohne `edge` gilt die Länge in der Mitte des Takes, bei gerader Bildzahl im früheren der beiden mittleren Bilder. Mit `edge: start` oder `edge: end` gilt sie am betreffenden Ende der Fahrt. Für die Position werden dabei weiter beide Enden benötigt.
- Im direkten Auftrag kann `span.frame` auch `start`, `middle`, `end` oder ein lokaler Bildindex ab null sein. Auf der Raumkarte siehst du die Fahrt. Eine Messlinie in der Bildvorschau erscheint nur, wenn der gewählte Messzeitpunkt mit dem Vorschaubild übereinstimmt. Für Sicht über den gesamten Take nenne die Punkte zusätzlich in `must_see`.
- Die Suche berechnet pro Kamerarichtung einen Abstand für die gesamte Fahrt. Sie benutzt die echte Projektion mit Schwenk, Neigung, Rollwinkel und Bildwinkel des gewählten Formats. Die Bewegung kann danach die Größe natürlich verändern. Der Ausgangswert für `radius` aus dem Kameraplan wird dabei angepasst. Gib im Regieauftrag für dieselbe Ansicht entweder einen festen `radius` oder eine `span` an. Bei sehr schrägen Perspektiven oder bewegten Zielen findet die begrenzte Suche unter Umständen keine brauchbare Lösung.
- Messstrecken unter 0,5 Prozent der Bildbreite werden abgelehnt. Beide Enden müssen im Messbild sichtbar sein und den Bildrandabstand einhalten. Bei zu knapper Kamerafreiheit, einem Hindernis, unzureichender Durchsicht oder widersprüchlichen Vorgaben kann der Auftrag scheitern. Ein mit `--cameras-from` gesperrter Blick wird nur geprüft. Bei `span_width` verfehlt er die geforderte Größe.

## Prüfen

In `design.json` enthält `span_checks.<Take>.landscape` bzw. `portrait` den Sollwert `expected`, die nach der Auswahl erneut projizierte Länge `actual`, deren absolute Abweichung `error` und die zwei Punktpositionen `uv`. Das Feld `frame` zählt im zugehörigen Set, `local_frame` ab Anfang des Takes. Im Drehbericht stehen dieselben Werte unter `shots[].lenses.<Format>.span`. Die numerische Toleranz von 0,00000001 gilt für die Projektion zur zeitlichen Mitte der Belichtung. Perspektivische Verzerrung, Bewegungsunschärfe, Rasterung und ungenaue Quellenmarken können die im Film wahrgenommene Größe beeinflussen.
