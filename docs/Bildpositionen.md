# Gegenstände aus zwei Bildstudien platzieren

Wenn aus mehreren Blickwinkeln derselbe Tisch auftaucht, sollte das Buch bei der Kamerafahrt an seinem Platz bleiben. `measure` entzerrt die markierte Fläche einer Bildvorlage. `design` setzt die Gegenstände in lokalen Metern auf die Platte und kann den Aufbau aus einer weiteren Aufnahme gegenprüfen. Die Ausgabe ist ein normales 3D-Set mit Auflagen, Ankern und Kameras. Ein Agent benennt die Gegenstände und liefert die Bildmarken. Die Rechnungen laufen auf der CPU.

## Die Aufnahmen wählen

- Verwende zwei Blicke auf dieselbe Anordnung. Eine gute Vorlage zeigt vier Ecken eines möglichst großen Rechtecks mit bekannter Breite und Tiefe. Halte die zweite Aufnahme für die Kontrolle zurück. Bei extern erzeugten Bildern achte besonders auf hinzugekommene Objekte und geänderte Abstände.
- Notiere vier Eckpunkte pro Bild. Beginne immer an derselben physischen Ecke hinten links auf der Platte. Es folgen hinten rechts, vorn rechts und vorn links. Auf dem aufrecht gedrehten Foto liegen sie im Uhrzeigersinn. Verwende die [Bildkonvention und Nachweise](Bildmasse.md) für `observations`.
- Die Mitte einer Standfläche bezieht sich auf das umschließende Rechteck des gedrehten Objekts entlang der Achsen der Auflage. Bei einer Tasse zählt auch der Henkel. Wähle den Punkt **in der Auflageebene**. Eine Markierung auf dem Tassenrand würde eine andere Tiefe beschreiben. Ist die Standfläche verborgen, nutze eine Ansicht mit besserem Einblick, vorher eingemessene Marken oder einen ausdrücklich gesetzten Platz.
- Zur Orientierung dient ein Pfeil parallel zur lokalen positiven X-Achse des Modells. Die beiden Punkte dürfen an beliebiger Stelle auf derselben Ebene liegen. Längere Strecken verringern den Einfluss einzelner Pixel. Prüfe bei externen Modellen die Achsen in der [3D-Ansicht](Setbesuch.md).

## Die Regie anlegen

Das folgende Rechenbeispiel verwendet einen Tisch von zwei Metern Breite und einem Meter Tiefe. Für eine eigene Aufnahme ersetze alle Bildkoordinaten. Alle Einträge unter `pin` beziehen sich auf Objekt-IDs aus `design-library`, `objects` oder dem [Modellfundus](Modellfundus.md).

```yaml
version: 1
setting: interior
density: bare
observations:
  - source: Tisch.png
    planes:
      holz:
        width_m: 2
        height_m: 1
        basis: measured
        assumption: Außenmaße der Tischplatte mit Bandmaß geprüft.
        corners: [[0.10, 0.20], [0.90, 0.20], [0.90, 0.80], [0.10, 0.80]]
        layout:
          on: table
          match_top: true
          pin:
            ledger:
              center: [0.38, 0.56]
              axis: [[0.26, 0.50], [0.50, 0.50]]
              max_shift_m: 0.007
              max_turn_deg: 2
            mug:
              center: [0.72, 0.44]
  - source: Seite.png
    planes:
      holz:
        width_m: 2
        height_m: 1
        basis: measured
        assumption: Gleiche Außenmaße und dieselbe linke hintere Ecke.
        corners: [[0.20, 0.25], [0.80, 0.25], [0.90, 0.75], [0.10, 0.75]]
        layout:
          on: table
          verify:
            ledger:
              center: [0.39411765, 0.51470588]
              axis: [[0.26, 0.75], [0.74, 0.75]]
              tolerance_m: 0.005
              tolerance_deg: 1.5
```

`ledger` liegt 30 cm links und 10 cm vor der Tischmitte. Der Pfeil zeigt entlang der Tischkante. Die zweite Aufnahme verwendet ein Trapez. Die Umkehrung der projektiven Abbildung bringt den gemessenen Punkt wieder an dieselbe Stelle. Der Abgleich erfolgt in Metern und Grad. Eine Fehlermeldung unterbricht den Aufbau vor der Ausgabe. Lege die Toleranzen nach dem Bildmaßstab und dem geplanten Bildausschnitt fest.

## Ausführen und nachprüfen

```powershell
.\studio.cmd measure Bilder/Tisch.png --guide Regie.yaml --out Tisch.html --json
.\studio.cmd measure Bilder/Seite.png --guide Regie.yaml --out Seite.html --json
.\studio.cmd design Storyboard.md --id kontor --images Bilder --guide Regie.yaml --out Versuch-01 --preview-height 0 --json
```

Der Messbericht zeigt sowohl das Original als auch die entzerrte Ansicht. Mit **Frei messen → Standfläche und Drehung** liefert der erste Klick ein kopierbares `center`. Der zweite und dritte Klick setzen Anfang und Ende der `axis`. Klicke den Wert an und kopiere das JSON-Objekt unter die entsprechende ID in der Regie. Das Fenster ändert die Datei auf der Festplatte nicht. Bei der Gegenprobe ergänze `tolerance_m` und für einen Pfeil auch `tolerance_deg`.

`measure` prüft nur das ausgewählte Bild. Die Gegenprobe erfordert beide Bilder und läuft mit `design`. `--draft-only` prüft die Messungen und erstellt den Entwurf. Die vollständige Ausführung prüft, ob der Aufbau wirklich auf die Fläche passt. Eine Kollision, eine unterbrochene Auflage oder eine gesperrte Zone kann den Aufbau verhindern. `--protect-views` darf so gesetzte Gegenstände nicht beiseiteschieben.

## Koordinaten und Grenzen

- Der Ursprung der Auflage liegt in ihrer Mitte. X zeigt nach rechts, Z nach vorn. Ein positiver Winkel um Y dreht die X-Achse in Richtung des negativen Z. `layout.origin_m` versetzt die Mitte des markierten Rechtecks in diesem XZ-System. `layout.yaw_deg` dreht dessen Bezugsachsen. So kann auch eine kleine, bekannte Matte zur Referenz für einen größeren Tisch oder für `floor` dienen.
- `match_top: true` setzt bei `set.table@1` Breite und Tiefe der Platte. Bei `set.drawers@1` gehören sieben Millimeter Überstand an jeder Seite zum Deckel. Die Einstellung verwendet die ganze Platte mit Ursprung in der Mitte und ohne Drehversatz. Bei `false` bleibt die Abmessung des Trägers unberührt. Die Dicke, Höhe und Lage des Trägers kommen aus der Regie oder dem Generator.
- Verwende `on: room` für den Wohnraum im Bergdorf, `on: pier` für den Steg, `on: floor` für den Fußboden eines Innenraums oder die ID einer verfügbaren Ablage. `pin` benötigt eine einzelne ID, ohne konkurrierende Angaben für `pos`, `at`, `zone` oder eine abweichende Auflage. Bei `axis` entfällt ein manuelles `yaw`. Eine Ausrichtung ohne Pfeil kommt aus der üblichen Regie.
- Alle Kontaktmarken und ihre Achsen liegen innerhalb des Bezugsrechtecks. Die Drehung hat eine Richtung. Ein umgedrehter Pfeil kann eine Abweichung von 180 Grad verursachen. Die Berechnung berücksichtigt den Übergang von +180 zu −180 Grad.
- `max_shift_m` und `max_turn_deg` begrenzen die größte Änderung bei Verschiebung jeweils eines Bildpunkts um ein Pixel im Original. Vier Ecken und der Mittelpunkt ergeben 20 Varianten, mit zwei Richtungsmarken sind es 28. Mehrere gleichzeitig fehlerhafte Punkte können größere Abweichungen erzeugen.
- Für jedes Objekt gibt es eine führende Aufnahme. Weitere Aufnahmen unter `verify` beurteilen seine Lage unabhängig. Meridian erkennt identische Dateiinhalte anhand der Prüfsumme. Der Agent prüft, ob es sich wirklich um unterschiedliche Ansichten derselben Szene handelt. Lege die Herkunft in `--credits` und optional die Bindung an eine bestimmte Datei mit `sha256` fest.
- In `design.json` steht unter `objects.<ID>.placement` die führende Messung, unter `checks` der Abstand in Metern, die Abweichung der Richtung und die Rückprojektion in das Kontrollbild. `error_px` ist dabei in Pixeln der Originalaufnahme angegeben. `staged` dokumentiert den tatsächlichen Mittelpunkt nach der Auflageprüfung. Alle Werte bleiben lokal zur Auflage, auch wenn der Tisch in der Welt schräg steht.

Die Tests in `tests/test_photo_layout.py` vergleichen bekannte Projektionen mit einem gebauten Set und prüfen die Geometrie am Auflagepunkt. `tests/test_metrology.py` behandelt die Entzerrung und die Orientierung der Fotos. Optional prüft `node tests/measure.mjs Tisch.html` die Auswahl, die Darstellung der Zeichen und die Übernahme eigener Punkte in die Regie. Verwende dafür einen Messbericht mit Platzierungen.
