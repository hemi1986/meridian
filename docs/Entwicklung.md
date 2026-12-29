# Meridian als Werkzeug für Agenten

## Statisten in der Filmwelt

Über die [Besetzung](Besetzung.md) kann ein Agent eine Rolle im bestehenden Set durch ein eigenes GLB mit passendem Skelett ersetzen. Eine Warteschlange lässt sich in einzelne Gehstrecken und Standzeiten aufteilen. Bei einer Übergabe gibt die Bahn der Requisite die Griffpunkte für beide Hände vor. `inspect` misst den verbleibenden Abstand. Die Fingerpose ist angenähert, eine physikalische Simulation des Greifens gibt es bisher nicht.

In der [Matinee](../fixtures/crowd/studio/scene.yaml) bewegen sich zwölf erwachsene Statisten mit demselben Zeitbezug über zwei Kameras. Ein Agent gibt Kostüme, Abstände und Wege vor. [Publikum](Publikum.md) beschreibt die Grenzen bei Nahaufnahmen, Hindernissen und engen Durchgängen. Für einen konkreten Menschen übernimmt Meridian [extern vorbereitete Darbietungen oder GLBs](Figuren.md).

## Stoff im Wind

In [Morgenwind](../fixtures/wind/README.md) folgt eine [Fahne](Stoff.md) dem Zug der Leine, drei Tücher hängen an einem Balken. Ein Agent kann das Motiv austauschen, die Aufhängung bewegen und Böen relativ zum Schnitt auslösen. Meridian berechnet die Falten für beide Bildrichtungen aus derselben Simulation. Die Kollision beschränkt sich auf eine optionale Bodenebene. Kleidung auf bewegten Körpern und Stoffkontakt untereinander sind offen.

## Animierte Filmwelten und Choreografie

Die [Parade](../fixtures/parade/README.md) zeigt eine gemeinsame [Choreografie](Choreografie.md) über drei Einstellungen. Fünf Pagen verwenden denselben Bewegungsclip mit zeitlich versetzten Bahnen. Die Schrittphase folgt der Wegstrecke. Eine zweite Kamera zeigt denselben Marsch von der Seite. Laternen hängen an den animierten Händen. Beim Salut folgen nacheinander die einzelnen Gesten, die Leuchtschrift und zwei Funkenfontänen.

Die Probe verwendet ein mechanisches Modell mit vorbereiteten Bewegungen. Einzelne Gelenke lassen sich über die vorhandenen Clips hinweg drehen, etwa für einen versetzten Blick zur Seite. Automatische Blickverfolgung, der Griff mehrerer Figuren an dieselbe Requisite und glaubwürdige Nahaufnahmen von Menschen sind weiter offen.

## Was ein Agent heute selbst erledigen kann

Eine Szene beginnt als Briefing, Storyboard oder als gesetztes 3D-Projekt. Die Entscheidungen zu Motiv, Bildaussage und Vorlagen trägt der ausführende Agent. Er kann in diesem Ordner Code schreiben oder ohne Änderungen am Renderer die Generatoren kombinieren. Die Arbeitsanweisungen sind [lokale Skills](../.agents/skills). Alle maschinellen Schritte laufen mit demselben Prozessaufruf. Es gibt keine Abhängigkeit von einem Gesprächsspeicher, einem Sprachmodell oder von CoreSlopper.

Bei [Last Stop](LastStop.md) bekam ein separater Agent ein Storyboard, sieben Bildstudien und das Studio im Stand 0.4. Er stellte ein eigenständiges Set mit elf neuen Rezepten zusammen. Der jetzige Arbeitsstand 0.5 enthält die überarbeitete Szene. Mit [transportablen Bauteilen](Requisiten.md), belegbaren Flächen, Stromkreisen, Regen und [Prüfaufträgen](Abnahme.md) sind dafür benötigte Fähigkeiten auch für andere Projekte verfügbar.

Der [Detaillierungsschritt](Formteile.md) arbeitet auf einem bemaßten Set. Er wählt festgelegte Versionen und Materialzuordnungen, formt geeignete Kanten und misst das Ergebnis erneut. Freie Bildinhalte und unbekannte Objekte müssen weiterhin aus den Vorlagen ausgewertet und modelliert werden.

Das ist am Pilotprojekt prüfbar. Die erste Inszenierung steuert die Kamera über von Hand gesetzte Schlüssel. Die [zweite Regie](Kamerafolgen.md) geht vom selben Set und Board aus und berechnet die Fahrten neu. Sie steuert HT-04 weiterhin zu A1 und Aurora zu B2. Die [Bandmaschine](../projects/bandmaschine/studio/scene.yaml) verwendet ein anderes Set, andere Generatoren, ein binäres Modell, Kamerabewegungen relativ zu lokalen Anschlüssen und drei Flächenleuchten.

### Zuständigkeiten im Code

| Aufgabe | Quelle | Ergebnis |
| --- | --- | --- |
| [Choreografie](Choreografie.md) | `choreography.py`, `skin.py`, `timing.py` | Gruppeneinsätze, Wegsteuerung für Gehzyklen und eine lokale Zeitleiste mit Filmvorschau |
| [Animierte 3D-Schrift](Schrift.md) | `titles.py`, `generators/lettering.py`, `motion.py` | Maßhaltige Schriftkörper mit Bühnenpositionen, Zeitmarken und Flugkurven |
| Ein- und Ausgabe | `meridian/cli.py`, `io.py`, `spec.py` | Versionierte Verträge, eindeutige Schlüssel, lokale Pfade, eine JSON-Antwort pro Befehl |
| [Formteile](Formteile.md) | `detail.py`, `generators/forming.py`, `generators/finishes.py`, `shaders/coatings.glsl` | Geometrie, Materialbelegung, Kanten und Maßvergleich |
| [Szenenauftrag](LastStop.md) | `briefing.py` | Zeitplan in ganzen Bildern, lokale Bildstudien mit Herkunft und Kontrolle ihrer Verwendung |
| [Raumplanung](Grundriss.md) | `scene_reading.py`, `room_plan.py`, `generators/architecture.py` | Textbelege, Wandanschlüsse, Öffnungen, Ausbau und Kameraziele |
| [Raumausstattung](Ausstattung.md) | `decor.py`, `decor_layout.py`, `generators/decor.py` | Nutzung, Zustand, belegte Flächen und zusätzliche Requisiten |
| [Glas und Flüssigkeit](Glas.md) | `generators/glassware.py`, `glass.py`, `shaders/optical.frag`, `shaders/pane.frag` | Brechung und Absorption an geformten Grenzflächen, Streuung und Schäden an Scheiben |
| [Requisiten](Requisiten.md) | `forge.py`, `dressing.py`, `workspace.py` | Geprüfte starre Modelle, Auflagen und belegte Räume, Übertragung ohne das Bauprogramm |
| [Sichtprüfung](Abnahme.md) | `checklist.py`, `mirror.py`, `proof.py` | Prüfentwurf, Sollwerte, Spiegelflächen, Bildfolgen an Schaltzeiten, auffällige Frames und betroffene Quelldateien |
| [Regenschutz](Abnahme.md#regenschutz-geometrisch-kontrollieren) | `shelter.py` | Wind, Dach, Scheiben und bewegte Abschattung im Grundriss |
| [Gewitter](Blitz.md) | `weather.py`, `skyline.py`, `bolts.py`, `shaders/bolts.glsl` | Wetteruhr, Sichtlinien beider Kameras und Verlauf einer Entladung in Himmel und Reflexion |
| [See und Ufer](See.md) | `generators/waterside.py`, `lake.py`, `shaders/waves.glsl`, `shaders/waterline.glsl` | Steg, Uferwald, Wasserstand, Windwellen und Spiegelwege im Dunst |
| [Fahrweg](Abnahme.md#eine-einfahrt-vor-dem-render-prüfen) | `passage.py`, `clearance.py`, `pathmap.py` | Dreieckskontakt bei Fahrten, Zwischenlagen gedrehter Teile, maßstäblicher Grundriss |
| [Regen und Licht](Renderer.md) | `rain.py`, `light.py`, `shaders/wet.glsl` | Abschirmung im Wind, Reifenspuren, Tropfen und getrennte Lichtanteile |
| Projekt und Vorlagen | `project.py`, `workspace.py`, `studies.py`, `glb.py` | Medienprüfung, SHA-256, Kontaktbogen, Import eingebetteter Oberflächen, portable Momentaufnahme |
| [Musik und Regie](Nordkai.md) | `rhythm.py`, `score.py` | Optionaler Pulsvorschlag, explizite Zeitmarken, Bewegungsfenster, Fokus und Schnitt |
| [Orchester](Orchester.md) | `orchestra.py` | Messung lokaler Aufnahmen, Partitur auf Bildnummern, Raumklang, Lautheit und Bericht |
| [Bewegte Vorschau](Referenzpaket.md) | `proxy.py`, `animatic.py`, `shaders/proxy.*` | Kamera und Objektbewegung für einzelne Welten und komplette Schnitte |
| [Kontrollbilder](Referenzpaket.md) | `guides.py`, `anchors.py`, `measure.py`, `compare.py`, `viewer/compare.*` | Masken, Kalibrierung, geprüfte Einzelbilder, Rückprojektion, Bewegungsfeld und lokaler Vergleich |
| Auftrag | `production.py` | Mehrere Sets, Auswahl von Einstellungen, gemeinsame Zeitachse und fertige Übergabe |
| [Szenenbau](Szenenbau.md) | `staging.py`, `venue.py`, `layout.py`, `floorplan.py` | Messungen, Bodenbelegung, Zeitachsen, wiederkehrende Sets und Offline-Drehplan |
| [Nachdreh](Nachdreh.md) | `continuation.py`, `model_record.py` | Frühere Ausstattung mit neuer Regie, Prüfung der Modelldaten und Anker bei einer geänderten Generatorfassung |
| [Partikel](Partikel.md) | `effects.py`, `particle_pass.py`, `shaders/particles.*` | Bewegliche Quellen, analytische Flugbahnen, Sichttest und Streuung vor der Belichtung |
| Schnitt | `director.py`, `coreslopper.py`, `handoff.py` | Absolute Bildzeit, symbolische Anker, Linsen, Zuordnung und lokale Übergabe |
| Baugruppen | `assembly.py` | Bibliotheken, lokale Anschlüsse, wiederholte Bauteile und Abstände vor der Auflösung der Welt |
| Bau | `catalog.py`, `generators/`, `geo.py` | Versionierte Formen, Parameter, Montagepunkte und Dreiecke mit Werkstoffattributen |
| [Fundus](Fundus.md) | `indexer.py`, `viewer/indexer.*` | Vier orthografische CPU-Ansichten pro erzeugbarem Modell, lokale Maße, Montagepunkte und Einfügebeispiele |
| Bewegung | `motion.py`, `clearance.py` | Auswertbare Posen zu beliebigen Zeitpunkten, Kontakt und Greiferweg |
| Figuren | `plate.py`, `skin.py`, `deformation.py` | Abspielzeit, Tiefenrelief, Ausdrücke, Skelett, aktuelle Geometrie und Hüllboxen |
| [Rohbau](Rohbau.md) | `ruler.py`, `blockout.py` | Kanten und Höhenbezug einer einzelnen Bildstudie, räumliche Maße mit Kontrollen, begehbare Vorschau und eigenes Probeset |
| [Setbesuch](Setbesuch.md) | `tour.py` | Offline-Ansicht von starren Sets, freie Kamera und Streckenmessung, Speichern und Wiederverwenden von Perspektiven |
| [Kameraprobe](Kameraprobe.md) | `resection.py`, `alignment.py` | Kameralage und Objektiv aus Bildpunkten, getrennte Kontrollen, Schlüssel und Zielausschnitt |
| Kamerawahl | `scout.py`, `coverage.py` | Geometrische Suche und gemeinsame Auswahl der beiden Bildrichtungen über den Schnitt |
| Licht | `bvh.py`, `light.py`, `shaders/` | Dreieckssuche, gebackene und aktuelle Lichtpfade, Materialreaktion und Kamerasignal |
| Aufnahme | `render.py`, `hdr.py`, `delivery.py`, `sound.py` | Lineares Einzelbild, Zwischenspeicher pro Bild, SDR, PQ, Clips, fertiger Film mit Ton |
| Prüfung | `quality.py`, `screen.py`, `viewer/`, `tools/compare_edits.py` | Raumprüfung, Helligkeits- und Sprungtest, lokale Filmsichtung und Schnittvergleich |
| Grafikkartenmiete | `tools/vast.py` | Auswahl und Miete einer Grafikkarte, Render mit Budget, einziger Netzzugriff außerhalb des Studios |
| [Container](Container.md) | `Dockerfile` | Python, Mesa und `ssh` in einem Image, Render auf der CPU oder einer gemieteten Grafikkarte |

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

Bei jedem PR und jedem Push auf `main` prüft die CI den Code mit `ruff`, führt die normale Suite unter Linux und Windows aus und baut das Quellpaket. Die GPU-Prüfung läuft dort nicht. Trage sichtbare Änderungen unter `Unreleased` in [CHANGELOG.md](../CHANGELOG.md) ein. [Release](Release.md) beschreibt den Weg zu einer neuen Fassung.

Die Steuerung einer erzeugten Sichtungsseite lässt sich optional mit Node und `node tests/viewer.mjs PFAD/Studio.html` prüfen. Der Test lädt die Metadaten des Programms und simuliert Eingaben am aktuellen Playercode. Er prüft Schnittpunkte, Vor- und Rücksprung, Linsen, Clipzuordnung, Tonzustand und schnelle Wechsel während des Ladens. Browserdarstellung und Videodekodierung prüft er damit nicht. Für die Bedienung im Browser stellt `python tests/player_fixture.py` synthetische Testbilder auf der lokalen Loopback-Adresse bereit.

Der separate Integrationstest mit CoreSlopper steht in [CoreSlopper.md](CoreSlopper.md). Die Ergebnisse der Filmproduktion liegen außerhalb des Quellarchivs. Große Caches und temporäre Arbeitskopien sind keine Voraussetzung für eine Neuinstallation.

## Grenzen und nächste Bauabschnitte

1. **Wiederverwendbare Sets.** Im [Bahnhof](Nordkai.md) und auf dem Markt teilen sich starre Kopien im Film auf Wunsch die Rastergeometrie. [Instanzen](Instanzen.md) beschreibt die Messung mit `compile --instances`, den Vergleich einzelner Bilder und die Grenzen der Ersparnis. Die vollständige Welt bleibt für Lichtberechnung, Werkstoffe und Kollisionsprüfung erhalten. Prüfe vor einem Wechsel der Voreinstellung auch Bildabweichungen, tatsächlichen Speicherbedarf und Zeit auf weiteren GPUs.
2. **Licht und Aufnahme.** Die [Lichtprobe](Lichtprobe.md) misst dieselbe Fahrt über eine Graukarte und zwei metallische Oberflächen unter drei Beleuchtungen. Mit den [Filmkanälen](Filmkanaele.md) lassen sich Licht und Effekte in der Nachbearbeitung dosieren. Tiefe, Objektmaske und Bewegung stammen hier von der Filmkamera. Die Vektoren folgen auch verformten Körpern und tragen eine getrennte Sichtprüfung anhand der Tiefe im Folgebild. [Glas](Glas.md) verwendet die Tiefe der laufenden Kameraprobe zur Brechung an parallelen Flächen. [Klarlack](Klarlack.md) unterstützt eigene Materialkarten von GLB-Modellen. Die [Streuung](Streuung.md) verteilt diffuses Licht zwischen sichtbaren Punkten unter Berücksichtigung von Abstand, Neigung und Material. Für [Gegenlicht durch geschlossene Körper](Streuung.md#gegenlicht-durch-einen-geschlossenen-körper) führt ein Strahl zur abgewandten Oberfläche und weiter bis zur Lichtquelle. Mehrfache Volumenstreuung bleibt offen. Die [Softwareprüfung](Softwarebetrieb.md) erlaubt kleine Filmproben bei belegter GPU.
3. **Figuren im Film.** Seit Version 0.2 spielt Meridian extern gelieferte Aufnahmen mit Tiefenrelief sowie GLBs mit Skelett, mehreren Clips, Gelenkankern und Morph-Zielen. Die aktuellen Oberflächen aktualisieren auch die Beschleunigungsstruktur für Strahlen. Mit [Kontaktmarken](Kontakt.md) lassen sich Rutschen und Abstand zur Auflage an frei gewählten Punkten auf der verformten Geometrie messen. [Feuchte Spuren](Abdruck.md) folgen den verformten Dreiecken auf der Auflage. Dabei wird zusätzlich die tiefste Stelle über der Kontaktregion ausgewertet. Reproduzierbare Tests stehen in `tests/test_plate.py`, `tests/test_skin.py`, `tests/test_contact.py` und `tests/test_impressions.py`. Die Abnahme eines konkreten Darstellers braucht zusätzlich Sicht- und Bewegungsproben. [Figuren](Figuren.md) beschreibt die zulässigen Aufnahmen und Modelle.
4. **Vorbereitung außerhalb des Studios.** Sichte die Aufnahme mit [studio-character-reference](../.agents/skills/studio-character-reference/SKILL.md). Ein externer Lieferant übernimmt bei Bedarf Freistellung, stabile Tiefenwerte, Rekonstruktion und Rigging. Übergib fertige Artefakte. Die Wahl des Werkzeugs bleibt beim liefernden Agenten. Das Studio führt keine generativen Workflows aus.
5. **Figurenabnahme.** Halte mehrere Ansichten aus dem Eingabevideo zurück. Vergleiche Silhouette und Gesichtsmerkmale aus diesen Winkeln mit [shape-check](Formvergleich.md). Das Werkzeug überprüft auch die Sichtbarkeit. Beleuchte anschließend den Körper von der Gegenseite und teste einen völlig anderen Bewegungsablauf. Kontrolliere Beugung von Ellenbogen und Knien, Finger und Kleidung. Erst damit ist die Figur in einer 3D-Welt sinnvoll wiederverwendbar.

Zu animierbaren Menschen aus einem einzelnen Video sind [iHuman](https://pramishp.github.io/iHuman/index.html) und [HUGS](https://openaccess.thecvf.com/content/CVPR2024/papers/Kocabas_HUGS_Human_Gaussian_Splats_CVPR_2024_paper.pdf) interessante Forschungsbeispiele. Eine darstellbare, verformbare Punktrepräsentation und ein portables, bereinigtes Produktionsmodell mit Rig haben unterschiedliche Anforderungen. Die automatische Rekonstruktion aus Video gehört zur externen Vorbereitung. Das Studio importiert fertig aufbereitete Figuren und Aufnahmen.
