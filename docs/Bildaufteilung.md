# Bildaufteilung mit Storyboard und Fotovorlage

Mit einer Bildposition gibst du an, wo das Kameraziel im Schnitt stehen soll. Meridian dreht die Kamera während der Aufnahme. Das Modell steht weiter am selben Platz. Querformat und Hochformat bekommen je eine eigene Kamera.

## Drei Einstellungen ausprobieren

```powershell
python studio.py design fixtures/nah/Bildaufteilung.md --id kartei --out Beispiel-Bild --preview-height 360
```

[Das Storyboard](../fixtures/nah/Bildaufteilung.md) spielt im selben Raum wie [das Nachtarchiv](../fixtures/nah/Akte.md). Öffne `Beispiel-Bild/Design.html` und schalte zwischen den Formaten um. Das Raster zeigt den gewählten Punkt im Vorschaubild. Bei einer Bewegung verbindet die gestrichelte Linie den offenen Startkreis mit dem gefüllten Endpunkt. Das Bild ist eine Stichprobe nahe der zeitlichen Mitte. Im [Raumplan](Kamerafolgen.md) unter `shoot/Plan.html` kannst du die Kamera über die ganze Einstellung verfolgen. Die Projektion im Plan beruht auf einer vereinfachten Drahtansicht mit bis zu 97 regulären Stützstellen pro Fahrt.

| Einstellung | Anweisung | Kameraziel | Ergebnis |
| --- | --- | --- | --- |
| 1 | Der Tisch bleibt im linken Bilddrittel. | `table:top` | Ein Drittel von links auf halber Höhe |
| 2 | Die Schrift bleibt auf der oberen Drittellinie. | `dossier:label` | Mittig und ein Drittel von oben |
| 3 | Die Spitze wandert vom linken ins rechte Bilddrittel. | `pencil:tip` | Sanfter Schwenk bei stehendem Stift |

Für räumliche Beziehungen schreibe etwa „rechts neben der Mappe“. Für eine Bildposition verwende „im rechten Bilddrittel“, „in der Bildmitte“ oder „auf der unteren Drittellinie“. Zu den englischen Formen gehören „in the left third of the frame“ und „from the left third of the frame to the right third“. Der Parser kennt eine begrenzte Menge solcher Formulierungen. Er liest nur die jeweilige Einstellungszeile und ignoriert Zitate, lokale Verneinungen und Wünsche wie „das rechte Bilddrittel frei lassen“. Für gezielte Freiflächen solltest du den Bildpunkt selbst wählen und den Hintergrund im fertigen Bild prüfen.

Bei genau einem erkannten Objekt zusammen mit der Bildangabe wird dieses Objekt als Ziel bevorzugt. Andernfalls gilt das Ziel der normalen Motivwahl. Widersprechen sich die Positionen, erscheint `conflicting_composition` in der Sichtung. Wenn Ziel und genanntes Motiv auseinanderfallen, meldet Meridian `composition_subject`. Prüfe vor dem Rendern `targets`, `analysis.composition_cues` und `analysis.review` in `design.json`. Mit `auto_composition: false` schaltest du nur die Auswertung dieser Textangaben aus.

## Pro Format Regie führen

Werte zwischen 0 und 1 beziehen sich auf die volle Bildfläche. Der Ursprung liegt links oben, X wächst nach rechts, Y nach unten. Diese Datei `Blick.yaml` legt für die zweite Einstellung zwei Bildpositionen fest. Die erste Kamera verschiebt den Aufdruck nach rechts. Für die zweite Kamera bleibt er auf einer Höhe knapp oberhalb der Bildmitte.

```yaml
version: 1
shots:
  shot-002:
    target: dossier:label
    screen: {at: [0.41, 0.47], to: [0.56, 0.47], basis: anchor}
    portrait:
      screen: {at: [0.50, 0.42], basis: anchor}
      safe_margin: 0.05
```

```powershell
python studio.py design fixtures/nah/Bildaufteilung.md --id kartei --guide Blick.yaml --out Beispiel-Regie --preview-height 360
```

- Ohne `to` bleibt die Position fest. Bei einer Fahrt fährt der Bildpunkt an beiden Enden weich an bzw. aus. Im Kameraplan begrenzt ein vorhandenes `window` auch diesen Schwenk.
- Standard ist `basis: aim`. Das bezeichnet den Blickpunkt nach einem Versatz durch `bias` oder die Schätzung der Motivmitte. Mit `basis: anchor` landet der Ursprung des benannten Ankers am gewünschten Bildpunkt. Die für den Standort verwendete Geometrie und der gewählte Versatz bleiben erhalten.
- Eine Regievorgabe für `screen` gilt für beide Formate. Mit `portrait.screen` änderst du die Wirkung im Hochformat separat. Eine explizite Vorgabe geht der sprachlichen Anweisung vor. Die automatische Suche wählt weiter unter zulässigen Kamerastandorten. Nutze `--cameras-from` für eine vollständig identische frühere Aufnahme. Eine neue Position, die diese Aufnahme verfehlt, blockiert den Auftrag mit `screen_position`. Die Meldung enthält das erste abweichende Bild, Soll und Ist.
- Die Bildposition steuert den Zielpunkt. Um die Ränder eines Etiketts, den Griff einer Tür oder ein zweites Objekt freizuhalten, verwende zusätzlich `must_see`. Meridians Kamerasuche prüft dort die Strahlen zu den Ankern sowie `safe_margin` und `min_transmission`. `portrait.must_see` ergänzt die Liste nur im Hochformat. Das Paar `left_of` legt die Reihenfolge zweier Anker von links nach rechts fest. `front_deg` begrenzt den Winkel zur positiven lokalen Z-Achse des Ziels. Zu knappe Randabstände können jede zulässige Aufnahme ausschließen.

## Einen Punkt aus einer Bildstudie übernehmen

Gib dem ausführenden Agenten die lokale Bilddatei, ihre Herkunft und die genaue Bedeutung des markierten Punkts. Eine Aufnahme darf aus einer Kamera, einem externen Bildmodell oder einem früheren Render stammen. Für ein Bild aus einem Modell gehören Modellbezeichnung und Prompt in die Quellenangabe. Bei bewegten Vorlagen gib die ausgewählten Einzelbilder und ihre Zeitpunkte mit. Meridian lädt keine Medien nach.

Beispiel für `Quellen.yaml` mit einem eigenen Standbild in `Vorlagen/Weit.png` und einem zweiten in `Vorlagen/Hoch.png`. Trage die tatsächliche Herkunft ein. Für diesen Studieneingang ist `rights: study` auch bei eigenen Dateien die Kennzeichnung für die Verwendung als Vorlage. Es werden keine Bildpixel als Modellmaterial übernommen.

```yaml
Weit.png:
  role: camera
  origin: authored
  rights: study
  credit: Eigenes Archivbild im Querformat
  use: Position der Mitte des Etiketts im Querformat
Hoch.png:
  role: camera
  origin: authored
  rights: study
  credit: Eigenes Archivbild im Hochformat
  use: Position der Mitte des Etiketts im Hochformat
```

Für `Punkte.yaml` miss am aufrecht dargestellten Bild, nachdem die EXIF-Drehung angewandt wurde. Teile den Abstand des Punkts von der linken und der oberen Bildkante durch die jeweilige Bildgröße. Bei ganzzahligen Pixelindizes ab null liegt die Pixelmitte bei `[(x+0.5)/Breite, (y+0.5)/Höhe]`. Eine Vorschau mit schwarzen Balken, ein Beschnitt oder ein gedrehter Rohsensor erfordern eine Umrechnung. Die Beispielwerte beziehen sich näherungsweise auf die Mitte einer kleinen Papiermarke in zwei Totalen.

```yaml
version: 1
observations:
  - source: Weit.png
    screens:
      - {shot: shot-002, target: dossier:label, point: [0.414, 0.468]}
  - source: Hoch.png
    screens:
      - {shot: shot-002, target: dossier:label, point: [0.346, 0.481], format: portrait}
shots:
  shot-002:
    target: dossier:label
    portrait: {radius: 0.112}
```

```powershell
python studio.py design fixtures/nah/Akte.md --id kartei --guide Punkte.yaml --images Vorlagen --credits Quellen.yaml --out Beispiel-Foto --preview-height 360
```

1. Wähle als `source` den vollständigen Dateinamen oder die Studien-ID. Ein optionaler `sha256` neben `source` bindet eine ganz bestimmte Fassung. Der Bericht hält die tatsächlich gelesene Prüfsumme, die ausgerichteten Bildmaße und die Position in Pixeln fest. Jede Bildstudie wird dem passenden Take zugeordnet.
2. Prüfe, dass `target` exakt zum Ziel des Takes passt. Eine Markierung verwendet immer `basis: anchor`. Sie beschreibt die normierte Lage dieses Ankers im neuen Bild. Perspektive, Maßstab, Brennweite und die Form eines Gegenstands lassen sich daraus allein nicht bestimmen. Mit zwei zusätzlichen Messpunkten kannst du die [Motivgröße im Bild](Bildgroesse.md) vorgeben. Für Längen und Gegenstände auf einer Ebene siehe [Bildmaße](Bildmasse.md).
3. Für eine Fahrt beschreibe den Start mit `edge: start` und das Ende mit `edge: end`. Die Punkte können aus verschiedenen Bildern stammen. Ohne `edge` gilt der Punkt für die gesamte Fahrt. Meridian meldet fehlende oder doppelte Enden, nicht passende Ziele und widersprüchliche Vorgaben für dasselbe Format vor dem Aufbau.
4. Eine Bildmarkierung gilt nur im angegebenen Format. Ohne `format` ist das Querformat gemeint. Das andere Format folgt seiner eigenen Vorgabe oder dem Storyboard. Fehlt beides, bleibt der Blickpunkt im Zentrum. Eine reine Kameravorlage verändert die automatische Materialpalette nicht. Eine ausdrücklich gewählte Farbprobe verlangt zusätzlich eine passende Rolle wie `mood`.
5. Klicke im Szenenbuch auf den Studienlink und vergleiche die orange Markierung mit der Vorlage. Unter der Studie bringt dich die Schaltfläche zur entsprechenden Einstellung und ihrem Format zurück.

## Was die Kontrolle belegt

`composition_checks` in `design.json` und `shots[].lenses[Format].composition` in `stage.json` enthalten die Prüfung pro Format. Meridian projiziert den Zielpunkt im dreidimensionalen Raum an jedem ganzzahligen Bildindex der gewählten Fahrt erneut. Bei einem offenen Verschluss liegen die Teilbelichtungen zeitlich dazwischen. Am Schnittrand hält der Renderer das Belichtungsintervall innerhalb der Einstellung. `max_error_uv` ist die größte Abweichung einer der zwei normierten Koordinaten. Drei Stichproben zeigen Werte am Anfang, nahe der Mitte und am Ende. `uv` ist die gemessene Zielposition, `anchor` die Projektion des Motivankers. Beide können bei `basis: aim` voneinander abweichen.

Die Schärfeebene durch das Ziel richtet sich nach dessen Tiefe entlang der optischen Achse. Explizite Fokusentfernungen und Schärfewechsel haben weiter Vorrang. Bewegungsunschärfe, Verdeckung, Randbeschnitt einer Fläche und die Lesbarkeit kleiner Schrift brauchen eine eigene Prüfung. Kontrolliere dazu [Schrift](Beschriftung.md), [Kamerafahrten](Weltenbau.md#kamerafahrten-während-der-belichtung-prüfen) und mindestens eine echte Filmprobe.
