# Eine Kamera aus einer Bildstudie bestimmen

Der Bildpunkt auf einem Scheinwerfer lässt sich mit dem geometrischen Mittelpunkt der Leuchte im Set verbinden. Bei genügend passenden Punkten bestimmt `camera-fit`, wo die Kamera stand und welchen vertikalen Bildwinkel sie hatte. Der Agent wählt plausible Zuordnungen. Meridian berechnet die Projektion und meldet jede Abweichung getrennt.

[![Die Tankstelle mit der Leuchtreklame aus dem Blindversuch](lark.png)](../fixtures/laststop/camera-fit.yaml)

*Das unbeschnittene Bild 170 aus dem Blindversuch, 1920 × 1080. Die [zwölf Markierungen](../fixtures/laststop/camera-fit.yaml) wurden von Hand an diesem Bild abgelesen. Drei davon sind von der Schätzung ausgeschlossen.*

Ist das Set noch offen, kannst du mit `blockout` [erste Volumen aus einer Architekturstudie](Rohbau.md) ableiten. Die beiden Verfahren verwenden unterschiedliche Eingaben.

## Die Messung selbst ausführen

Dieses Beispiel arbeitet offline auf der CPU. Führe die folgenden Befehle in PowerShell im eingerichteten Studio-Stamm aus. Das Ausgangsbild ist unser eigenes Rendering. Die Studieneingabe gehört in eine separate Arbeitskopie des aufgelösten Sets. Die sieben externen Vorlagen des Schauplatzes sind für diese Probe entbehrlich.

```powershell
$probe = '.work\objektiv'
.\studio.cmd stage fixtures\laststop\board.yaml --out "$probe\dreh" --cache "$probe\cache" --json
New-Item -ItemType Directory -Path "$probe\ort\studio" -Force | Out-Null
Copy-Item -LiteralPath "$probe\dreh\sets\lark\references.yaml" -Destination "$probe\ort"
Copy-Item -LiteralPath "$probe\dreh\sets\lark\studio\scene.yaml" -Destination "$probe\ort\studio"
.\studio.cmd ref-add "$probe\ort" docs\lark.png --role camera --origin authored --rights study --credit "Blindversuch E" --use "Kameraprobe aus sichtbaren Anschlüssen" --bind --json
.\studio.cmd schema camera-fit --json
.\studio.cmd camera-fit "$probe\ort" fixtures\laststop\camera-fit.yaml --out "$probe\messung" --json
```

Öffne `messung/Fit.html`. Kreise geben beobachtete Punkte an, Kreuze ihre Rückprojektion. Große Abstände sind Hinweise auf falsch zugeordnete Punkte, Modellabweichungen oder ein unpassendes Kameramodell. Das Bild bleibt im Projektordner. Die Seite verweist darauf. `fit.json` enthält Quellhash, Maße, Abstände und die Kandidaten auch bei einer abgelehnten Messung.

Die Probe liefert bei neun Messpunkten einen quadratischen Mittelwert der Bildfehler von etwa 1,26 Pixeln. Die drei zurückgehaltenen Punkte liegen höchstens 1,67 Pixel daneben. Der vertikale Bildwinkel ist etwa 58,48 Grad. Im Vergleich zur ursprünglichen Kamera mit 58,3 Grad ist der Standort um knapp 3 cm versetzt. Der Rechenweg nutzt für die Pose der Objekte den Zeitpunkt 170. Die Referenzkamera dient erst nach der Messung als Kontrolle.

Zur Fehlersuche kann man in einer eigenen Kopie die X-Koordinate von `inner` von −4,605 m auf −1,55 m setzen. Das wählt die nächste Lampe unter dem Dach. Der Test meldet fast 147 Pixel Abweichung. Ein anderer Versuch mit der echten Pickup-Studie und dem ähnlich geformten Modell verfehlte eine Grenze von 25 Pixeln am Dach um weitere 24 Pixel. Für eine solche Vorlage eignen sich allgemeine Bildwirkung und Proportionen. Ein exakter Kameranachbau würde ein besser passendes Modell oder andere Bezugspunkte erfordern.

## Voraussetzungen für eine eigene Studie

1. Binde ein lokales Standbild als Studie ein. Beachte die [Angaben zu Herkunft und Nutzung](Referenzen.md). Nimm den Schlüssel aus `ref-add` oder aus dem [Briefing](LastStop.md). `source` bezeichnet eine in diesem Set registrierte Bildstudie. Ein reiner Link reicht nicht.
2. Wähle eine bekannte räumliche Konfiguration. `frame` ist ein Bild im lokalen Set. `on: pickup:hub` nutzt die Lage eines vorhandenen Anschlusses. `pos` ist der Versatz in dessen lokalen Achsen in Metern. Mit `on: shelter` gilt das Objektkoordinatensystem, ohne `on` die Welt. Verwende eindeutige Merkmale wie eine Schraubenmitte, einen Pfostenfuß oder eine bestimmte Ecke. Glanzlichter und Silhouetten wandern oft mit dem Blickwinkel.
3. Verwende Pixelzentren des originalgroßen, nach EXIF ausgerichteten Bildes. Die erste Position links oben ist `[0, 0]`. X wächst nach rechts, Y nach unten. Berücksichtige bei Vorschauen Maßstab, Beschnitt und schwarze Ränder. Verteile die Punkte über das Bild und in die Tiefe.
4. Bei freiem Objektiv müssen mindestens sechs Messpunkte in unterschiedlichen Tiefen vorliegen. Verwende möglichst mehr als das Minimum. Bei einer einzigen Ebene sind mindestens vier Punkte und ein bekannter vertikaler Bildwinkel `fov` der Eingangsstudie in Grad erforderlich. Eine Angabe auf dem Objektiv in Millimetern genügt dafür allein nicht.
5. Lege sichtbare Merkmale für eine separate Prüfung mit `check: true` zurück. Diese Punkte steuern weder Brennweite noch Pose. Wähle `max_error_px` vor der Messung nach der Zeichengenauigkeit und der Größe des Motivs. Die Grenze gilt für jeden Punkt, auch für die Kontrollen. Untersuche Ausreißer zuerst am Modell und in der Aufnahme.

## Was wird geschätzt?

Der Löser verwendet ein Lochkameramodell mit mittigem Hauptpunkt, quadratischen Pixeln und unverzerrten Geraden. Gleichmäßiger Maßstab und eine gemeinsame Perspektive sind Voraussetzungen. Markante Weitwinkelverzeichnung, nachträglich entzerrte Fassaden, asymmetrisch beschnittene Fotos und widersprüchliche Perspektiven in generierten Bildern können die Ergebnisse verfälschen.

Ein linearer Ansatz liefert aus mehreren deterministisch gewählten Punktgruppen Kandidaten. Der Löser sucht eine rechtshändige Drehung mit positiven Tiefen und verfeinert Lage und gegebenenfalls Brennweite auf den Bildfehlern. Ein robuster Verlust reduziert den Einfluss falscher Punkte beim Suchen. Die Abnahme verwendet alle einzelnen Abstände. `lens_sensitivity_deg_per_px` zeigt näherungsweise, wie stark sich der freie Bildwinkel bei einem Pixel Messunsicherheit ändern kann. Bei über fünf Grad pro Pixel liefert das Studio wegen der instabilen Geometrie keine Kameradatei.

Das Feld `format` ist `16x9` oder `9x16`. Der Ausgabeausschnitt ist mittig und formatfüllend. `in_crop` zeigt an, welche markierten Punkte dabei im Bild bleiben. Die Genauigkeit bezieht sich auf das Quellbild. Wichtige Merkmale für das Zielformat zusätzlich mit `must_see` und einer Sichtprobe absichern.

## Die Messung in eine neue Szene übernehmen

- Mit [reframe](Setbesuch.md) kannst du den Blick aus `camera.yaml` direkt an einer separaten Kopie des Sets erproben.
- Bei Erfolg liefert `camera.yaml` zwei identische Schlüssel für eine in der Welt feststehende Kamera. Setze den Inhalt an die Stelle von `camera` in einer einzelnen Einstellung. Für das Hochformat verwende `portrait`. Stelle Fokus, Blende und Bewegung getrennt ein.
- Ist `target` angegeben und liegen die Parameter im Bereich einer automatischen Einstellung, enthält `framing.yaml` die zusätzlichen Felder für einen Shot im Storyboard. Ergänze `world`, `shot`, `frames` und `note`. Beim gewählten Ziel ist die Kamera relativ zu dessen Pose definiert. Sie folgt einem bewegten Träger. Die Suche ist mit `arc: 0` und `pitch_arc: 0` auf diese Richtung begrenzt. Ein vertikaler Abgleich verwendet die automatische Hochformatlinse. Prüfe das zweite Format gesondert.
- Der Test schätzt den Blick für den angegebenen Zeitpunkt. Mit `stage` und `proof` folgen die Prüfung von Kollisionen, Blickfreiheit, Bewegung und [Bildwirkung](Abnahme.md). Akzeptierte Pixelabstände garantieren keine freie Fahrt während eines ganzen Shots.

Wenn die Grenze überschritten wird, endet der Befehl mit Status 3 und liefert Bericht und Sichtungsseite. Bei ungültiger oder nicht eindeutig lösbarer Eingabe endet er mit Status 2. Behalte das ursprüngliche Bild, die Zuordnungen und den Fehlerbericht bei. Verwende für die zweite Messung einen freien Ausgabeordner.
