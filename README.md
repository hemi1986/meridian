# Meridian Studio

Meridian rendert lokal aus einer 3D-Szene und einem Kameraplan einen Film. Die Szenen stehen in YAML, die Geometrie entsteht in Code. Über dieselbe Kommandozeile können Menschen, Codex, andere Agenten und Schnittprogramme Aufnahmen planen, prüfen und rendern.

[![Ein Frachter im Anflug auf das Ringhabitat über der Erde](docs/orbital.jpg)](projects/orbital/studio/scene.yaml)

*ORBITAL, eine gerenderte Einstellung aus der enthaltenen [Raumstation](projects/orbital). [Bildquellen und Credits](docs/Quellen.md).*

[Version 0.2.0](https://github.com/hemi1986/meridian/releases/tag/v0.2.0) · [Für Agenten](AGENTS.md) · [Licht und HDR](docs/Renderer.md) · [Aufnahmen und Figuren](docs/Figuren.md) · [Schnittstelle](docs/Vertraege.md)

- Die Renderpipeline kombiniert vorberechnete indirekte Beleuchtung mit Strahlen für Schatten und Spiegelungen. Sie kann lineare EXR-Einzelbilder und Filme in SDR oder HDR10 ausgeben.
- Für Quer- und Hochformat lassen sich eigene Kamerafahrten planen. Die Aufnahmezeit bleibt beim Formatwechsel erhalten.
- Die CLI liefert maschinenlesbares JSON. Nach einer Unterbrechung kann Meridian bereits geprüfte Einzelbilder wiederverwenden.

**Das erste Projekt ist ORBITAL.** Ein Frachter und eine Fähre koppeln nacheinander an ein Ringhabitat über der Erde an. Die fünf Einstellungen teilen sich Raum, Zeit und Licht. **Stereo M** zeigt dieselbe Arbeitsweise in einem anderen Maßstab mit einer Bandmaschine in einem Aufnahmeraum. **Relay** entsteht aus einer [Bibliothek wiederverwendbarer Baugruppen](docs/Baugruppen.md). `fixtures/gauge.yaml` ist der kurze technische Funktionstest.

## Eine neue Szene ohne GPU planen

Dieser Abschnitt gilt für die Entwicklungsversion `0.3.0.dev1`. Die verlinkte Veröffentlichung `0.2.0` enthält den neuen Drehplan noch nicht.

Im eingerichteten Studio baut `stage` aus einem strukturierten Storyboard wiederverwendbare Drehorte. **RESTDRUCK** enthält zwei Räume eines Wasserwerks, ein bewegliches Ventil, ein Manometer, einen Leitstand und einen Dampfstoß. Eine zweite Folge übernimmt die Endstellungen der ersten. Für die Beispiele sind keine externen Eingaben nötig.

```powershell
.\studio.cmd doctor --cpu --json
.\studio.cmd stage fixtures\pump-story.yaml --out .work\akt-1 --json
.\studio.cmd stage fixtures\pump-return.yaml --match .work\akt-1\stage.json --carry --out .work\akt-2 --json
```

Öffne `.work\akt-1\Plan.html` im Browser. Wechsle mit `B` ins Bildfeld, mit `G` zum Grundriss und mit `V` ins andere Format. Ein Klick auf „Dampf“ in Einstellung 2 zeigt eine Stichprobe der Partikel. Die Leertaste startet und stoppt die technische Zeichnung. Die erzeugte `production.yaml` ist der Ausgangspunkt für einen späteren Render. [Szenenbau und Referenzen](docs/Szenenbau.md) und [Partikeleffekte](docs/Partikel.md) erklären die Eingaben.

## Figuren ab Version 0.2

Für eine gefilmte oder extern erzeugte Darbietung verarbeitet `library.plate@1` Bildfolgen mit Transparenz und optionalem Tiefenrelief. Die Aufnahme lebt auf einer Fläche im Raum. Die Kamera sollte in der Nähe der Aufnahmerichtung bleiben. Für freie Ansichten liest `library.actor@1` vorbereitete GLBs mit Gelenken, Animationsclips und optionalen Gesichtsformen. Beide Wege unterstützen Verdeckung, Schatten und Spiegelungen. Meridian erzeugt keine Figur aus einem Drehvideo. Auswahl, Eingabeformate, Grenzen und ein vollständiges Szenenbeispiel stehen in [Figuren](docs/Figuren.md).

Die Software für Freistellung, Tiefenschätzung und Bilderzeugung bleibt beim jeweiligen Produzenten. Für einen ersten Versuch mit Tiefenbildern stehen synthetische Eingaben in den [Tests](tests/test_plate.py) bereit.

## Erster Durchlauf

Öffne PowerShell im entpackten Studio-Ordner oder im Stamm des Git-Checkouts. Auf Windows installiert `setup.cmd` mit [uv](https://docs.astral.sh/uv/) die Python-3.12-Umgebung und prüft das Grafikgerät. Dafür ist beim ersten Aufruf ein Internetzugang erforderlich. Alle Beispielszenen und produktiven Texturen sind im Paket enthalten. Der Render läuft lokal.

Alternativ installiere in einer eigenen Python-3.12-Umgebung die Pakete mit `python -m pip install -r requirements.txt` und verwende `python studio.py`. FFmpeg kommt über `imageio-ffmpeg`.

```powershell
.\setup.cmd
.\studio.cmd doctor --json
.\studio.cmd run fixtures\gauge.yaml --profile draft --out .work\gauge --json
.\studio.cmd plan projects\orbital --json
.\studio.cmd preview projects\orbital --profile draft --frames 15,150,288,324,456,559 --out .work\probe.jpg --json
```

Ein eigener Film benötigt weder Webdienst noch API-Schlüssel. Die Grafikpipeline setzt OpenGL 4.3 mit Compute-Shadern und ausreichend Speicher für die Szene voraus. Getestet unter Windows mit einer RTX 5070 Ti, Python 3.12 und FFmpeg aus der mitgelieferten Paketliste. Die Beispiel-Szenen liegen lokal mitsamt ihren produktiven Texturen vor. Kamera-, Form- und Lichtstudien dürfen auch reine Links sein. Nur bei der Installation und beim bewussten Beschaffen neuer Medien wird ein Netzwerk benötigt.

## Mit einem Befehl zum Schnitt

Der kürzeste Weg zur Pilotfassung mit beiden Kamerarichtungen, Musik, Sichtungsseite und eigenem CoreSlopper-Projekt ist ab dem Studio-Ordner

```powershell
.\studio.cmd produce orbital.yaml --profile master --samples 48 --rays 512 --crf 14 --strict --out .work\mein-orbit --json
```

Der Film liegt danach unter `.work/mein-orbit/Studio.html` mit allen verlinkten Dateien daneben. Für eine erste Probe nutze `--profile draft` ohne die Überschreibungen für Samples und Rays und wähle einen anderen Ausgabeordner. Die [Produktionsanleitung](docs/Produktion.md) beschreibt beide Beispiele. Mit [archive.yaml](archive.yaml) wechselst du mitten im Film zwischen unabhängigen 3D-Sets.

## Einen Film beauftragen

Öffne den Ordner mit `studio.py` als Projektordner. Gib dem Agenten das Briefing, die lokalen Vorlagen oder Links, die zeitlichen Vorgaben und den Ausgabeort. Eine mögliche Arbeitsanweisung lautet

> Lies AGENTS.md und studio-director. Erzeuge in einem neuen Projekt eine kurze Einstellung einer bemalten, verwitterten Messkapsel. Nutze die seitliche Beleuchtung meiner ersten Referenz und die Linsenbewegung der zweiten. Plane die Modellierung und die Kamerafahrt, baue sie in Code, überprüfe einen Kontaktbogen und liefere 6 Sekunden bei 24 Bildern pro Sekunde im Quer- und Hochformat. Behalte das bestehende Projekt unverändert.

Der Agent analysiert Bedeutung, Stil, Referenzen, fehlende Objekte und Kontinuität. Er schreibt eine typisierte Eingabe und kann für neue Objektfamilien einen Generator ergänzen oder eigene GLBs einbinden. Das Studio kennt keinen eingebauten Sprachmodell-Anbieter. Ein beliebiger Satz allein bewirkt keine fertige Modellierung. Die [17 lokalen Skills](.agents/skills) beschreiben die einzelnen Arbeitsschritte. Zum projektlokalen Export steht `.\studio.cmd skills --dest PFAD\.agents\skills` bereit. Bestehende abweichende Skills werden geschützt. Andere Agenten können die Markdown-Dateien direkt lesen.

## Die Pilotfassung nachrechnen

```powershell
$p = 'projects\orbital'
.\studio.cmd run $p --profile master --samples 48 --rays 512 --crf 14 --strict --out .work\hd --json
.\studio.cmd mix .work\hd\orbital.mp4 $p\audio\song.wav --out .work\film.mp4 --json
.\studio.cmd run $p --profile master --samples 48 --rays 512 --portrait --crf 14 --strict --out .work\hoch --json
.\studio.cmd run $p --profile uhd --samples 64 --rays 768 --hdr --crf 14 --strict --out .work\uhd --json
.\studio.cmd handoff $p --from .work\hd --vertical .work\hoch --track $p\audio\song.wav --out .work\uebergabe --json
```

Ein Arbeitslauf führt räumliche Prüfungen, Geometrie, Beleuchtung, Einzelbilder, Bildkontrolle und Export zusammen. Im Ausgabeordner entstehen die stumme Gesamtsicht, einzelne Clips, `review.jpg`, `qa.json` und `manifest.json`. `--hdr` liefert zusätzlich einen stummen 10-Bit-HEVC-Master mit PQ. Mit `mix` kann auch dieser Master Ton erhalten. Eine Unterbrechung wird durch Wiederholen von `run` mit genau denselben Einstellungen fortgesetzt. Plane bei 4K HDR mehrere Gigabyte freien Platz für die Bildfolgen ein.

Das ursprüngliche Projekt unter `projects/orbital` ist absichtlich auch ein gewöhnliches CoreSlopper-Storyboard mit `source: footage`. Für die eigene Kameraführung ist die oben exportierte `MeridianPlate`-Fassung geeignet. Die [Anleitung zur Übergabe](docs/CoreSlopper.md) beschreibt beide Wege und den Windows-Patch für CoreSlopper 0.24.0.

## Wegweiser

| Anliegen | Einstieg |
| --- | --- |
| Ein neues Motiv, eine zweite Fassung, ein kompletter Durchlauf | [Ablauf](docs/Ablauf.md) |
| Storyboard, Bodenvermessung, Farbproben, wiederkehrende Sets und Anschlüsse | [Szenenbau](docs/Szenenbau.md) |
| Dampf, Rauch, Staub, Funken und ihre Sichtprüfung | [Partikeleffekte](docs/Partikel.md) |
| Mehrere Sets, automatischer Schnitt und beide Bildrichtungen in einem Auftrag | [Produktion](docs/Produktion.md) |
| Agenten, Referenzrollen, Aufnahmevorgaben, Promptbeispiele | [Referenzen](docs/Referenzen.md) |
| Viele Objekte aus einer Bibliothek, Beschriftungen, Kabel und Abstände | [Baugruppen](docs/Baugruppen.md) |
| Automatische Kamerafolgen aus einem Set und einem Board | [Kamerafolgen](docs/Kamerafolgen.md) |
| Aufnahme, Tiefenrelief, Gelenke und Gesichtsausdruck | [Figuren und Eingabedaten](docs/Figuren.md) |
| Szene, Kamera, Zeit, Anker, GLB und JSON | [Datenverträge](docs/Vertraege.md) |
| Aufnahme, GI, HDR, Renderprofile und Caches | [Renderer](docs/Renderer.md) |
| CoreSlopper, lokale Komponenten, Timing, QA | [CoreSlopper](docs/CoreSlopper.md) |
| Architektur, Tests, Ausbaustufen und Charaktere | [Entwicklung](docs/Entwicklung.md) |
| Bildquellen, Bearbeitungen und Nachweise | [Quellen](docs/Quellen.md) |

## Lizenz und Quellen

Der eigene Code und die Dokumentation stehen unter der [MIT-Lizenz](LICENSE). Die mitgelieferten CoreSlopper-Schemata haben einen [eigenen MIT-Hinweis](schemas/coreslopper/LICENSE). Für externe Medien gelten deren jeweilige Nutzungsbedingungen. Die [Quellenübersicht](docs/Quellen.md) trennt produktive Texturen und verlinkte Studien.

Die Erde nutzt [Blue Marble von Reto Stöckli, NASA GSFC](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography/) sowie die neu abgetastete, versetzte und neu beleuchtete Wolkenkarte von [Solar System Scope](https://www.solarsystemscope.com/textures/) unter [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Bewahre diese Angaben bei Weiterverwendung auf.
