# Meridian als Werkzeug für Agenten

## Was ein Agent heute selbst erledigen kann

Eine Szene beginnt als Briefing, Storyboard oder als gesetztes 3D-Projekt. Die Entscheidungen zu Motiv, Bildaussage und Vorlagen trägt der ausführende Agent. Er kann in diesem Ordner Code schreiben oder ohne Änderungen am Renderer die Generatoren kombinieren. Die Arbeitsanweisungen sind [lokale Skills](../.agents/skills). Alle maschinellen Schritte laufen mit demselben Prozessaufruf. Es gibt keine Abhängigkeit von einem Gesprächsspeicher, einem Sprachmodell oder von CoreSlopper.

Das ist am Pilotprojekt prüfbar. Die erste Inszenierung steuert die Kamera über von Hand gesetzte Schlüssel. Die [zweite Regie](Kamerafolgen.md) geht vom selben Set und Board aus und berechnet die Fahrten neu. Sie steuert HT-04 weiterhin zu A1 und Aurora zu B2. Die [Bandmaschine](../projects/bandmaschine/studio/scene.yaml) verwendet ein anderes Set, andere Generatoren, ein binäres Modell, Kamerabewegungen relativ zu lokalen Anschlüssen und drei Flächenleuchten.

### Zuständigkeiten im Code

| Aufgabe | Quelle | Ergebnis |
| --- | --- | --- |
| Ein- und Ausgabe | `meridian/cli.py`, `io.py`, `spec.py` | Versionierte Verträge, eindeutige Schlüssel, lokale Pfade, eine JSON-Antwort pro Befehl |
| Projekt und Vorlagen | `project.py`, `workspace.py`, `studies.py`, `glb.py` | Medienprüfung, SHA-256, Kontaktbogen, Import eingebetteter Oberflächen, portable Momentaufnahme |
| Auftrag | `production.py` | Mehrere Sets, Auswahl von Einstellungen, gemeinsame Zeitachse und fertige Übergabe |
| [Szenenbau](Szenenbau.md) | `staging.py`, `venue.py`, `layout.py`, `floorplan.py` | Messungen, Bodenbelegung, Zeitachsen, wiederkehrende Sets und Offline-Drehplan |
| [Partikel](Partikel.md) | `effects.py`, `particle_pass.py`, `shaders/particles.*` | Bewegliche Quellen, analytische Flugbahnen, Sichttest und Streuung vor der Belichtung |
| Schnitt | `director.py`, `coreslopper.py`, `handoff.py` | Absolute Bildzeit, symbolische Anker, Linsen, Zuordnung und lokale Übergabe |
| Baugruppen | `assembly.py` | Bibliotheken, lokale Anschlüsse, wiederholte Bauteile und Abstände vor der Auflösung der Welt |
| Bau | `catalog.py`, `generators/`, `geo.py` | Versionierte Formen, Parameter, Montagepunkte und Dreiecke mit Werkstoffattributen |
| Bewegung | `motion.py`, `clearance.py` | Auswertbare Posen zu beliebigen Zeitpunkten, Kontakt und Greiferweg |
| Figuren | `plate.py`, `skin.py`, `deformation.py` | Abspielzeit, Tiefenrelief, Ausdrücke, Skelett, aktuelle Geometrie und Hüllboxen |
| Kamerawahl | `scout.py`, `coverage.py` | Geometrische Suche und gemeinsame Auswahl der beiden Bildrichtungen über den Schnitt |
| Licht | `bvh.py`, `light.py`, `shaders/` | Dreieckssuche, gebackene und aktuelle Lichtpfade, Materialreaktion und Kamerasignal |
| Aufnahme | `render.py`, `hdr.py`, `delivery.py`, `sound.py` | Lineares Einzelbild, Zwischenspeicher pro Bild, SDR, PQ, Clips, fertiger Film mit Ton |
| Prüfung | `quality.py`, `screen.py`, `viewer/`, `tools/compare_edits.py` | Raumprüfung, Helligkeits- und Sprungtest, lokale Filmsichtung und Schnittvergleich |

Ein neuer Generator erweitert den Katalog an einer definierten Stelle. Der [Generator-Skill](../.agents/skills/studio-generator/SKILL.md) beschreibt Typen, Einheiten, Oberfläche, Pose, Anker, Cache und Prüfszene. Verträge und Versionen sind in `schema` und `catalog` abfragbar. Aus einem Projektordner werden Daten gelesen. Generatorcode wird nur aus den installierten Studiomodulen importiert.

## Wiederholbare Entwicklung

Ab Studio-Stamm in PowerShell mit eingerichteter Umgebung ausführen.

```powershell
.\studio.cmd doctor --json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:MERIDIAN_GPU_TESTS = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Die normale Suite prüft unter anderem die Schemata, ungültige Eingaben, neue Sets ohne vorhandene Kameras, Timing, Rigs, Flanschabstände, Blickrichtungen, eine geplante Schnittfolge, Signalkurven, den EXR-Datenstrom und die saubere Einbettung von Text in die Sichtungsseite. Die GPU-Prüfung benötigt einen echten OpenGL-Kontext und FFmpeg. Sie erzeugt eine kurze Bildfolge absichtlich unvollständig, rendert rückwärts nach, beschädigt Testdateien im temporären Verzeichnis und stellt sie über den Cache wieder her. Dann prüft sie beide Bildformate, den HDR-Stream, Ton, den Player und die Übergabe. Sie installiert und startet kein fremdes Schnittprogramm.

Die Steuerung einer erzeugten Sichtungsseite lässt sich optional mit Node und `node tests/viewer.mjs PFAD/Studio.html` prüfen. Der Test lädt die Metadaten des Programms und simuliert Eingaben am aktuellen Playercode. Er prüft Schnittpunkte, Vor- und Rücksprung, Linsen, Clipzuordnung, Tonzustand und schnelle Wechsel während des Ladens. Browserdarstellung und Videodekodierung prüft er damit nicht. Für die Bedienung im Browser stellt `python tests/player_fixture.py` synthetische Testbilder auf der lokalen Loopback-Adresse bereit.

Der separate Integrationstest mit CoreSlopper steht in [CoreSlopper.md](CoreSlopper.md). Die Ergebnisse der Filmproduktion liegen außerhalb des Quellarchivs. Große Caches und temporäre Arbeitskopien sind keine Voraussetzung für eine Neuinstallation.

## Grenzen und nächste Bauabschnitte

1. **Wiederverwendbare Sets.** Jedes Set enthält eine durchgehende Welt. Im [Bedienpult](Baugruppen.md) sind die ersten wiederverwendbaren Baugruppen, Raster, Kreise und Freizonen im Einsatz. Eine Produktion kann Einstellungen mehrerer Sets schneiden. Ein Agent muss für ein neues Motiv die passenden Objekte wählen, neu modellieren oder importieren. Als nächster Ausbau eignen sich große Fassaden, Räume und Straßen mit gemeinsam genutzten GPU-Instanzen. Statische Kopien werden aktuell in die Weltgeometrie übernommen. Abnahme durch drei verschiedene Sets aus denselben Bauteilen mit jeweils eigener Materialalterung. Keine Kamera darf durch dünne Wände gelangen.
2. **Licht und Aufnahme.** Die schnelle Betriebsart verwendet separat vorberechnetes indirektes Licht für bewegte Teile mit Nahbereichskorrektur. Der teurere Pfad berechnet diffuse Bounces aktuell. Für Produktaufnahmen und Figuren fehlen noch unter anderem Glasbrechung, Mehrschichtlack, Unterhautstreuung und Filmkanäle für die Nachbearbeitung. Abnahme mit einer Graukarte und identischer Kamerafahrt über grobe und polierte Materialien bei drei Lichtlagen. Prüfe Rauschen und zeitliche Stabilität mit Einzelbildern und in Bewegung.
3. **Figuren im Film.** Version 0.2 spielt extern gelieferte Aufnahmen mit Tiefenrelief sowie GLBs mit Skelett, mehreren Clips, Gelenkankern und Morph-Zielen. Die aktuellen Oberflächen aktualisieren auch die Beschleunigungsstruktur für Strahlen. Reproduzierbare Tests stehen in `tests/test_plate.py` und `tests/test_skin.py`. Die Abnahme eines konkreten Darstellers braucht zusätzlich Sicht- und Bewegungsproben. [Figuren](Figuren.md) beschreibt die zulässigen Aufnahmen und Modelle.
4. **Vorbereitung außerhalb des Studios.** Sichte die Aufnahme mit [studio-character-reference](../.agents/skills/studio-character-reference/SKILL.md). Ein externer Lieferant übernimmt bei Bedarf Freistellung, stabile Tiefenwerte, Rekonstruktion und Rigging. Übergib fertige Artefakte. Die Wahl des Werkzeugs bleibt beim liefernden Agenten. Das Studio führt keine generativen Workflows aus.
5. **Figurenabnahme.** Halte mehrere Ansichten aus dem Eingabevideo zurück. Vergleiche Silhouette und Gesichtsmerkmale aus diesen Winkeln, beleuchte den Körper von der Gegenseite und teste einen völlig anderen Bewegungsablauf. Kontrolliere Beugung von Ellenbogen und Knien, Finger und Kleidung. Erst damit ist die Figur in einer 3D-Welt sinnvoll wiederverwendbar.

Zu animierbaren Menschen aus einem einzelnen Video sind [iHuman](https://pramishp.github.io/iHuman/index.html) und [HUGS](https://openaccess.thecvf.com/content/CVPR2024/papers/Kocabas_HUGS_Human_Gaussian_Splats_CVPR_2024_paper.pdf) interessante Forschungsbeispiele. Eine darstellbare, verformbare Punktrepräsentation und ein portables, bereinigtes Produktionsmodell mit Rig haben unterschiedliche Anforderungen. Die automatische Rekonstruktion aus Video gehört zur externen Vorbereitung. Das Studio importiert fertig aufbereitete Figuren und Aufnahmen.
