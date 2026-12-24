# Animierte 3D-Schrift

Im [Kino Nova](../fixtures/nova/studio/scene.yaml) drehen sich zwei Wörter von den Seiten auf das Vordach. Sieben Leuchtbuchstaben folgen einzeln. Während die Kamera zurückfährt, bleibt der Filmtitel auf der Tafel. Vor dem Eingang erscheint ein zweiter Schriftzug und fliegt wieder ab. Die sechs Sekunden bestehen aus einer durchgehenden Kamerafahrt.

```powershell
python studio.py schema title --json
python studio.py plan fixtures/nova --json
python studio.py inspect fixtures/nova --frame 47 --json
python studio.py render fixtures/nova --profile preview --height 576 --samples 10 --shutter 156 --atlas 1024 --rays 128 --gi hybrid --crf 15 --out .work/nova-film --json
```

Mit eingerichtetem Mesa setze für einen CPU-Render `--llvmpipe` vor `render`. Eine schnelle Bewegungsprobe gelingt mit `--height 270 --samples 4 --rays 64`. Bei starkem Drehen zeigen zusätzliche zeitliche Proben den Flug besser.

## Ein Wort im richtigen Moment landen lassen

Trage `titles` neben `objects` in `studio/scene.yaml` oder in der Setdatei für `stage` ein. Für `design` kann die Regie dieselbe Liste enthalten. Dieser Ausschnitt setzt zwei Wörter auf die Vorderseite einer vorhandenen Platte mit der ID `display` und dem Anschluss `front`.

```yaml
titles:
  - id: premiere
    text: "HEUTE ABEND"
    attach: display:front
    pos: [0, 0, 0.012]
    height: 0.34
    max_width: 2.92
    depth: 0.068
    face: light
    color: "ffb25d"
    sides: brass
    side_color: "c98749"
    by: word
    enter:
      start: [2, 11]
      duration: 10
      offset: [-3.6, -1.2, 1.8]
      turn: [78, -22, -18]
      arc: [0, 0.58, 0.3]
      alternate: true
```

Beide Einsätze sind nullbasiert. Die Wörter landen in den Bildern 12 und 21. Rechne von einer vorgegebenen **Landung** die Flugdauer zurück. Bei `start: 2` und `stagger: 9` erhältst du dieselben Einsätze. Eine Liste ersetzt die Staffelung und darf auch die Reihenfolge umkehren. Die Nummern beziehen sich auf die Uhr des Sets. Beim Schnitt innerhalb derselben Welt läuft sie weiter.

Das Ziel ist die ruhende Pose `pos` und `rot` in Metern und Grad. Ohne `attach` liegt sie im Weltkoordinatensystem. Bei einem bewegten Träger folgen die gesamte Bahn und die geparkte Beschriftung seiner Bewegung. Die Schrift steht in der lokalen XY-Ebene, die Vorderseite zeigt nach +Z. Die Rückseite liegt bei Z = 0. Die Y-Mitte orientiert sich an der Versalhöhe. Prüfe bei Unterlängen, Umlauten und Satzzeichen die realen Grenzen mit `compile`.

`offset` und `turn` beschreiben die entfernte Pose relativ zur Landung. `arc` gibt den zusätzlichen Versatz in Metern auf halbem Weg an. Die Höhe der Kurve bezieht sich auf den zurückgelegten Weg. `alternate: true` spiegelt an jedem zweiten Einsatz den seitlichen Versatz, den seitlichen Bogen und die Drehungen um Y und Z. Mit `exit` erhält der Titel einen Abflug mit denselben Feldern. Ohne `exit` bleibt die Schrift. Der Standard bremst beim Ankommen und beschleunigt beim Abflug. Weitere Kurven sind `ease` und `linear`.

**Die Körper existieren vor und nach dem Flug.** Lege die entfernte Pose außerhalb der sichtbaren Bühne an. Kontrolliere sie auch in anderen Kameras, Spiegeln und Schatten. Nutze bei engen Passagen `mode: samples` mit Teilbildern für Drehungen und Bögen. Überprüfe die Einschläge mit `--shutter 0` und die endgültige Lesbarkeit mit der vorgesehenen Belichtungszeit.

## Layout und Material

| Feld | Wirkung |
| --- | --- |
| `by` | `word` bewegt ganze Wörter, `letter` einzelne sichtbare Zeichen, `line` Zeilen und `block` den gesamten Satz. Ein Leerzeichen erhält keinen eigenen Einsatz. |
| `text` | Maximal 128 Zeichen und acht Zeilen. Setze einen Zeilenwechsel mit `"ZEILE 1\nZEILE 2"` oder einem YAML-Block `|-`. Verwende einzelne Leerzeichen innerhalb einer Zeile. |
| `height`, `depth` | Versalhöhe und Tiefe in Metern. `max_width` verkleinert die Vorderansicht proportional und erhält die Tiefe. |
| `tracking`, `leading`, `align` | Sichtbarer Zeichenabstand und Zeilenabstand in Versalhöhen. Kürzere Zeilen sitzen mit `left`, `center` oder `right` im gemeinsamen Block. |
| `width_scale`, `weight`, `slant` | Breitenfaktor, zusätzliche Strichstärke von 0 bis 11 bei 240 Pixel Schriftgröße und Neigung in Grad. |
| `face`, `sides` | Getrennte Materialien für Vorderseite sowie Rahmen und Rücken. Beispiele sind `porcelain`, `lacquer`, `brass` und `copper`. Die Vorderseite kann mit `light` leuchten. |

Meridian misst die Zeichen vor der Aufteilung. Eine andere Gruppierung erhält das gleiche Schriftbild. Aus `premiere` werden in Lesereihenfolge `premiere` und `premiere-02`, jeweils mit `:front` und `:back`. Die ID ohne Nummer steuert als Kameraziel die erste Gruppe. Ein Lichtkreis, der die Titel-ID unter `objects` nennt, schaltet alle Gruppen gemeinsam. Für getrennte Lichtfarben oder unterschiedliche Schaltpunkte verwende mehrere Titel. Für gezielten Lichtschein auf der Umgebung kann ein Panel über denselben Kreis geschaltet werden.

Für einen einzelnen Schriftkörper unter `objects` verwende `asset: kit.type@1` mit den typografischen Feldern unter `params`. Position, Montage und frei gesetzte `motion`-Pfade gehören wie bei anderen Requisiten ans Objekt. `arc` an einem Pfadschlüssel gilt für das ankommende Segment mit `curve: brake`, `launch`, `linear` oder `ease`. `freeze` schreibt aufgelöste Körper, Bahnen und gebundene Dateien in ein neues Projekt.

## Vom Storyboard zur Nahaufnahme

Im Beispiel steht ein Tisch im Büro. Die erste Einstellung zeigt das Ankommen. Der zweite Schnitt zeigt nur die Ziffer. Der Agent trägt Text und Zeiten nach dem Storyboard in die Regie ein.

```yaml
setting: interior
architecture: plan
density: bare
titles:
  - id: label
    text: "Ab 8"
    height: 0.10
    attach: table:top
    pos: [0, 0.06, -0.11]
    enter: {start: 1, duration: 12, stagger: 4, offset: [0, 1, 0.3]}
shots:
  shot-001: {target: "table:top", mode: hold, radius: 0.41, yaw: 0, pitch: 14, bias: [0, 0.07, -0.11]}
  shot-002: {target: label-02}
```

Für einen ruhigen Blick während der Bewegung wähle den Anschluss am Träger als Kameraziel und gib den Versatz mit `bias` vor. Wird eine fliegende Gruppe selbst zum Ziel, fährt die Kamera mit. Eine nachträglich montierte Schrift vergrößert die Stellfläche eines automatisch angeordneten Gegenstands nicht. Prüfe freien Flugraum und die Blickrichtung in beiden Formaten.

## Eigene Schriftdatei

Die mitgelieferte Grundschrift braucht keinen externen Dienst. Für eine andere Form verwende eine lokale TTF- oder OTF-Datei bis 16 MiB. Prüfe die Freigabe für den Film und getrennt die Erlaubnis zur Weitergabe der Datei. Registriere eine freigegebene Schrift im Szenen- oder Setordner und übernimm die zurückgegebene ID als `font` am Titel.

```powershell
python studio.py ref-add MeinSet Pfad/Schrift.ttf --role font --origin supplied --rights licensed --credit "Familie und Urheber" --use "Leuchtschrift am Eingang" --bind --json
```

Die Quelle bleibt über ihren Inhaltshash gebunden. `freeze` kopiert die Schrift mit. Beim automatischen Entwurf mit einer eigenen Datei kannst du zuerst `design --draft-only` verwenden, dann `ref-add` im entstandenen Setordner ausführen, `font` in `venue.yaml` ergänzen und mit `stage` drehen.

Für eine Bildvorlage helfen eine gerade Ansicht, ein Maß der Tafel und ein schräges Bild der Kanten. Für eine Bewegungsreferenz genügen Ansichten beim Anflug, beim ersten lesbaren Bild und nach dem Kameraschwenk mit den jeweiligen Zeiten. Die genaue Schreibweise kommt aus dem Auftrag. Das Studio setzt einzelne Zeichen anhand ihrer Konturen. Verbundene Schreibschriften, komplexe Ligaturen, Leserichtungswechsel, Stoffverformung und automatisches Ablesen von Liedtext oder Rhythmus sind außerhalb dieser Funktion.
