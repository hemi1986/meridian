# Weltenbau aus Storyboard und Bildstudien

Mit `design` erstellt ein Agent einen ersten Drehplan und ein wiederverwendbares Set. In 0.6.0 ist das eine Vorschau. Die Wortlisten, Maße und Baugruppen sind Teil des Studios. Das Ergebnis lässt sich als YAML bearbeiten und mit `stage` wieder aufbauen.

## Das Bergdorf ausprobieren

Starte im Studio-Ordner nach [der Einrichtung](../README.md). Der [Beispieltext](../fixtures/valley/Storyboard.md) reicht für den ersten Durchgang. Die ersten drei Befehle benötigen keine Grafikkarte.

```powershell
.\studio.cmd design-library --json
.\studio.cmd design fixtures/valley/Storyboard.md --id ame --out .work/bergdorf --json
.\studio.cmd produce .work/bergdorf/shoot/production.yaml --plan-only --json
.\studio.cmd frame .work/bergdorf/shoot/sets/set --frame 127 --profile preview --gpu-duty 16 --out .work/bach.png --json
```

Öffne `.work/bergdorf/Design.html` für die Übersicht. Fünf Einstellungen führen von den Dächern zum Bach, zum Schrein, über die Schwelle und in den Innenraum. Die CPU-Bilder zeigen Geometrie, Farbverteilung und Bildaufbau. Kontrolliere Wasser, Reflexionen, Wind, Regen und Licht in gerenderten Bildern und kurzen Bewegungsproben. Mit `--gpu-duty` begrenzt du den durchschnittlichen Arbeitsanteil beim Rendern. Einzelne Lastspitzen bleiben möglich.

## Einen eigenen Auftrag vorbereiten

1. Übernimm die Zeitspalten aus dem Beispiel. Beschreibe je Einstellung Motiv, sichtbare Handlung und Kamerabewegung. Das Studio gleicht deutsche und englische Wörter mit der Bibliothek ab. Mit `design-library --json` prüfst du, welche Motive, Objekte und Parameter es kennt.
2. Gib lokale Bilder mit `--images Bilder` und optional ihre Nachweise mit `--credits Credits.json` an. Alternativ übergibst du eine geprüfte `brief.json` aus [der Recherche](LastStop.md). Bildmodelle und die Beschaffung der Bilder bleiben außerhalb des Studios.
3. Verwende pro Versuch einen neuen Ausgabeordner. `--draft-only` stoppt beim Entwurf. `--preview-height 0` überspringt die CPU-Bilder. Im vollständigen Lauf entstehen `venue.yaml` für den Ort, `board.yaml` für den Dreh, `guide.yaml` für die Vorgaben und `design.json` für die Entscheidungen. `shoot/production.yaml` steuert die Ausgabe.
4. Prüfe den Rückgabecode, `ok`, alle Hinweise in `review` und jede Kamerafahrt. Prüfe auch das Verhältnis von Gegenständen zur Umgebung. Wenn der Katalog ein Motiv oder eine Handlung nicht abdeckt, ergänze den Bauplan mit [Baugruppen](Baugruppen.md) oder [eigenen Requisiten](Requisiten.md). Nutze den gleichen Ort für spätere Aufnahmen und prüfe die Identität mit `stage --match`.

## Was ein Agent aus den Fotos übernehmen kann

```powershell
.\studio.cmd schema design --json
.\studio.cmd design Auftrag/brief.json --guide Regie.yaml --out .work/fassung-b --json
```

Die automatische Palette vergleicht Farbtöne aus den Studien im Oklab-Farbraum mit den Materialfarben. Ein Agent kann gezielt Bildflächen wählen, Maße schätzen und die Ausstattung korrigieren. [Beobachtungen.yaml](../fixtures/valley/Beobachtungen.yaml) zeigt die Eingabe für acht konkrete Studien. Diese Fotos liegen dem Paket nicht bei. Ersetze die Namen und Koordinaten durch die deiner eigenen Bilder.

```yaml
version: 1
setting: valley
observations:
  - source: Veranda.jpg
    subjects: [house]
    note: Die markierte Stelle zeigt eine verwitterte, diffus beleuchtete Diele.
    samples:
      - {slot: wood, rect: [0.35, 0.45, 0.49, 0.50], strength: 0.76}
```

Die Koordinaten beziehen sich auf das aufrecht angezeigte Bild. Links oben ist `(0, 0)`, rechts unten `(1, 1)`. Ein Rechteck enthält die linke, obere, rechte und untere Kante. Meide Glanzlichter und tiefe Schatten. Prüfe die markierte Fläche in `Design.html`.

Für eine Messung markierst du eine Strecke bekannter Länge (`baseline`, `baseline_m`) und eine zweite Strecke (`span`) möglichst in derselben Bildebene. Beschreibe in `assumption`, wie du den Maßstab bestimmt hast. Starke Perspektive verfälscht das Verhältnis. Für eine genauere Rekonstruktion gibt es [camera-fit](Kameraprobe.md) und [blockout](Rohbau.md).

## Grenzen der Vorschau

Die Vorlagen decken Bergtal, Gewächshaus, Werkstatt, Pumpenraum, Archiv und Innenraum ab. Das Studio kann zusätzliche Motive anhand eines Fotos allein nicht frei modellieren. Die Bachoberfläche, Strömung und Schaumspuren werden prozedural erzeugt. Wasser flutet keine angrenzenden Räume. Das Gewitter verändert das Licht, ein verzweigter Blitz am Himmel ist separat zu inszenieren. Die vorberechnete indirekte Beleuchtung bleibt während der Windbewegung stabil.
