# Visuelle Selbstkontrolle · 0.7 in Entwicklung

`self-check` prüft einen vollständig aufgebauten Entwurf aus [design](Weltenbau.md). Das Studio vermisst die Szene und erzeugt auf der CPU kleine Bilder. Ein Agent oder ein Mensch beurteilt anschließend die Bildwirkung. Der Auftrag hat insgesamt zwei Korrekturrunden. Eine reine Sichtung verbraucht keine Runde.

## Beispiel in der Werkstatt

Die [Geschichte](../fixtures/fitting/Storyboard.md) fordert einen Akkuschrauber auf der Werkbank. In der [Regie](../fixtures/fitting/Regie.yaml) fehlt diese Auflage absichtlich. Der [Prüfplan](../fixtures/fitting/Pruefplan.yaml) enthält Maße und Bildvorgaben. Der Ort des Schraubers wird aus dem Storyboard abgeleitet. Das Beispiel baut das [Rezept](../fixtures/fitting/Akkuschrauber.kit.yaml) direkt und benötigt keine Fotos, Netzwerkverbindung oder GPU.

```powershell
python studio.py design fixtures/fitting/Storyboard.md --guide fixtures/fitting/Regie.yaml --out Arbeit/Start --json
python studio.py self-check Arbeit/Start --plan fixtures/fitting/Pruefplan.yaml --repair --out Arbeit/Vergleich --json
```

Öffne `Arbeit/Vergleich/Check.html`. Links ist der erste Versuch zu sehen, daneben die korrigierte Einstellung und die geometrische Maske. Prüfe in `check.json` die tatsächlich geänderten Felder unter `history[].edits`. In diesem Fall genügt `props.akkuschrauber.on` mit dem Wert `table`. Der zurückgegebene Pfad `design` zeigt nach erfolgreicher Änderung auf `Arbeit/Vergleich/revised`. Der ursprüngliche Entwurf bleibt bestehen.

## Erwartungen vorher festlegen

`python studio.py schema self-check --json` beschreibt die optionale Plandatei. Bewahre sie außerhalb des generierten Entwurfs auf. Alle Koordinaten und Abmessungen sind in Metern. Folgende Angaben illustrieren die verfügbaren Felder.

```yaml
version: 1
formats: [16x9, 9x16]
contact_m: 0.003
objects:
  akkuschrauber:
    on: table
    size_m: {width: 0.185, height: 0.18}
    tolerance: 0.08
shots:
  shot-001:
    subjects: [lamp]
    min_visible: 0.6
    min_area: 0.0005
    whole: true
    margin: 0.02
  shot-002: {whole: false}
```

- Ohne Plan verarbeitet Meridian alle Einstellungen in 16×9. Bei zwei Formaten werden beide inszenierten Kameras unabhängig vermessen und gesichtet.
- `size_m` enthält die bekannten Sollmaße. Breite, Höhe und Tiefe liegen entlang der lokalen X-, Y- und Z-Achsen vor der Drehung im Set. Die relative Toleranz 0,08 entspricht acht Prozent. Maße aus `props.ID.need` gelten ebenfalls. Angaben im Prüfplan haben pro Achse Vorrang. Ein unbekanntes Sollmaß bleibt als solches erkennbar.
- `on` bezeichnet den Boden mit `floor` oder die ID einer aufgelösten Auflage, etwa `table`. Bei Eigenmodellen prüft Meridian zusätzlich die vom Storyboard erkannten Beziehungen zu Werkbank, Tisch und Kommode. Ein widersprüchlicher oder unsicherer Text erfordert die Kontrolle des Agenten.
- Für platzierte Objekte misst Meridian die Unterkante im lokalen Koordinatensystem der Auflage. Mindestens ein Fußpunkt muss innerhalb der nutzbaren Fläche liegen. Der Standardabstand von 3 mm erlaubt kleine Modellabweichungen. Bei frei gesetzten Weltpositionen braucht die Prüfung eine bekannte Auflage. Die Bezugsfläche ist eben. Kleine Löcher in einer Tischplatte und die statische Standsicherheit sind gesondert zu beurteilen.
- Bei Überlappungen der räumlichen Hüllboxen über die Kontakttoleranz hinaus prüft Meridian die tatsächlichen Dreiecke der erfassten Requisiten paarweise. Ein Treffer liefert beide Objekt- und Flächennummern. Prüfe gewollte Kontaktstellen. Vollständig eingeschlossene Körper ohne sich schneidende Oberflächen, Kollisionen innerhalb eines Einzelmodells und nicht erfasste Umgebungsteile sind Grenzen dieser Messung.
- Die Zielobjekte der Kamera und die `must_see`-Motive sind automatisch enthalten. `subjects` ergänzt weitere Pflichtobjekte. Bei einem Anker gilt die Messung für sein Trägerobjekt. Für die Sichtbarkeit eines bestimmten kleinen Details verwende zusätzlich [proof](Abnahme.md) oder einen [Formvergleich](Formvergleich.md).
- `min_visible` ist der mindestens sichtbare Anteil der im Kamerabild liegenden Silhouette. `min_area` ist die Mindestfläche der isolierten Silhouette relativ zum gesamten Bild. `share` im Ergebnis gibt die tatsächlich sichtbare Fläche an. `whole` prüft den Bildrand. Standardmäßig ist dies für lokale Modelle aktiv. Bei einer gewollten Nahaufnahme eines Details verwende `whole: false` und `margin: 0`. Ein positiver Rand verlangt auf jeder Seite mehr als den angegebenen Anteil der jeweiligen Bildachse.

## Was die Bilder und Messwerte zeigen

Das Studio überprüft die Prüfsummen von Set, Bühne und Modellen. Es nutzt vorhandene passende CPU-Vorschauen und ergänzt fehlende Bilder, auch bei mehr als 20 Einstellungen. Für jede Einstellung werden Anfang, Mitte und Ende mit 192 × 108 Strahlen im Querformat oder 108 × 192 im Hochformat geprüft. Die Maske zur mittleren Aufnahme zeigt sichtbare Motivflächen in Türkis und verdeckte in Orange. In `views.ID.subjects` stehen die einzelnen Stichproben mit sichtbaren Pixeln, Bildrandabstand, den wichtigsten verdeckenden Modellen sowie Helligkeitsperzentilen der Vorschau. Die Kamerafreiraumprüfung kommt vom Bühnenaufbau.

Ein Motiv außerhalb der Bildgrenzen kann in den übrigen Messwerten trotzdem gut abschneiden. Prüfe deshalb immer den Rand und die Masken. Sehr kleine Teile fallen gelegentlich zwischen Strahlen. Spiegelbilder, Lichtbrechung, Bewegungsunschärfe, Partikel und das endgültige HDR-Licht verlangen die Sichtung des eigentlichen Films.

## Bewertung und Korrekturen

1. Öffne jedes Bild. Beurteile `material`, `wear`, `scale` und `light`. Vergleiche mit dem Storyboard, den Referenzen und den anderen Einstellungen. Für jede Ansicht mit Urteil ist ein konkreter Befund in `note` erforderlich. Zulässig sind `pending`, `pass` und `issue`.
2. Fülle `feedback.yaml` aus oder verwende die Eingabefelder in `Check.html` und speichere die lokale `Bewertung.json`. Beide Formate sind gleichwertig. Eine Bewertung ist über Prüfsummen an den Bericht und die Bilder gebunden.
3. Verwende den zurückgegebenen Entwurf mit der vorherigen Sichtung. Für das obige Beispiel nach erfolgreicher Korrektur lautet der Befehl wie folgt.

```powershell
python studio.py self-check Arbeit/Vergleich/revised --previous Arbeit/Vergleich --feedback Arbeit/Vergleich/feedback.yaml --out Arbeit/Urteil --json
```

4. Soll Meridian gezielt eine weitere Änderung versuchen, ergänze im selben Aufruf `--repair` und verwende einen neuen Ausgabeordner. Trage dafür bei einer konkreten Beanstandung unter `changes` im Bewertungsformular beispielsweise folgende Zeile ein.

```yaml
changes:
  - {view: shot-002-16x9, path: shots.shot-002.yaw, value: 15}
```

Diese Änderung setzt `scale: issue` mit einer Begründung zur perspektivischen Wirkung voraus. Verwende ausschließlich Felder, die den Befund betreffen.

| Befund | Erlaubte Änderung |
| --- | --- |
| Material | `objects.ID.color` |
| Alterung | `objects.ID.wear` oder `wear` |
| Größe und Perspektive | `objects.ID.at`, `on`, `pos`, `yaw` oder `shots.ID.radius`, `fill`, `yaw`, `pitch`, `bias`, `fov`, `sweep`, `travel` |
| Licht | `light` |

Nur im Bild geprüfte Motive und die jeweilige Einstellung sind adressierbar. Der modellabhängige Regie- und Bühnenbau validiert die Werte. Ein externes Modell übernimmt nicht automatisch Materialfelder eines eingebauten Generators. Dokumentiere etwa einen Fehler der Griffgeometrie, wenn der eingeschränkte Änderungssatz ihn nicht beheben kann.

Mit `--repair` bündelt Meridian pro Aufruf höchstens einen Änderungsversuch. Ohne Agentenvorgabe kommen eine eindeutig fehlende Auflage oder eine kleine Anpassung des Füllgrads bei expliziten Bildanforderungen in Betracht. Gesperrte Kameras, übernommene Sets und feste Bildvorgaben bleiben geschützt. Eine neue Anordnung anderer gemessener Gegenstände, geänderte Modellquellen oder zusätzliche technische Fehler führen zur Ablehnung. Bei Ablehnung bleibt der bisherige Entwurf aktiv. Eine erfolgreiche Änderung erfordert eine neue Sichtung.

## Ende und Übergabe

- `technical_ok` betrifft die automatischen Regeln. `ok` verlangt zusätzlich, dass keine bewertete Kategorie beanstandet wird. `ready` verlangt außerdem eine vollständige Bewertung. Ein Bild kann technisch bestehen und gestalterisch offen bleiben. Lies auch die von der Regie übernommenen Hinweise unter `director`.
- Exitcode 0 erlaubt die Fortsetzung einschließlich der noch ausstehenden Sichtung. Exitcode 3 meldet offene Fehler bei vorhandenem Bericht. Exitcode 2 meldet ungültige Eingaben.
- `rounds_remaining` zählt den Rest für den ganzen Auftrag. Abgelehnte Versuche und vorherige Versuche aus `--protect-views` zählen mit. Verwende immer die jüngste Auswertung und den darin genannten Entwurf. Nach zwei Versuchen bleiben die offenen Mängel in `issues` und `visual_issues`. Bei `action: limit` findet kein weiterer Neuaufbau statt.
- Bewahre den ersten Entwurf, alle Sichtungen und die finale Regie auf. Für Film, Timing und Vorkommnisse zwischen den Stichproben folgt die separate [Abnahme](Abnahme.md).
