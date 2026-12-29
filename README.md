# Meridian Studio

Meridian rendert lokal aus einer 3D-Szene und einem Kameraplan einen Film. Die Szenen stehen in YAML, die Geometrie entsteht in Code. Über dieselbe Kommandozeile können Menschen, Codex, andere Agenten und Schnittprogramme Aufnahmen planen, prüfen und rendern.

**[Meridian Studio 0.9.0 herunterladen](https://github.com/hemi1986/meridian/releases/download/v0.9.0/Meridian-Studio-0.9.0.zip)** · [Release und Prüfsumme](https://github.com/hemi1986/meridian/releases/tag/v0.9.0) · [Installation](#erster-durchlauf) · [Für Agenten](AGENTS.md) · [Schnittstelle](docs/Vertraege.md)

[![Ein Frachter im Anflug auf das Ringhabitat über der Erde](docs/orbital.jpg)](projects/orbital/studio/scene.yaml)

*ORBITAL, eine gerenderte Einstellung aus der enthaltenen [Raumstation](projects/orbital). [Bildquellen und Credits](docs/Quellen.md).*

## Neu in 0.9.0

Mit Docker läuft Meridian ohne eigene Installation von Python und Mesa. Das fertige Image für PCs und für Macs mit Apple-Chip liegt unter `ghcr.io/hemi1986/meridian:0.9.0`. [Container](docs/Container.md) zeigt den Render auf der CPU.

Für einen ganzen Film in hoher Qualität kannst du eine [Grafikkarte mieten](docs/Grafikkartenmiete.md). `python -m tools.vast` kopiert den Film auf eine Karte bei Vast.ai, rendert dort mit festem Budget, holt die Bilder zurück und beendet die Miete.

Das [Orchester](docs/Orchester.md) spielt eine geschriebene Partitur bildgenau mit lokalen Aufnahmen. Agenten steigen über [studio-music](.agents/skills/studio-music/SKILL.md) ein.

## Neu in 0.8.0

Mit [Wegmarken und Griffpunkten](docs/Besetzung.md#anhalten-und-nachrücken) können Darsteller abbremsen, warten und sich beim Nachrücken drehen. Zwei Darsteller können dieselbe Requisite an verschiedenen Punkten gleichzeitig halten. Die Vorschau zeigt im Regieplan die Einsätze, `inspect` meldet den Abstand zur Hand.

Über die [lokale Besetzung](docs/Besetzung.md) kannst du einzelne Statisten durch eigene Figuren ersetzen. `cast-add` registriert eine freigegebene GLB, `cast` übernimmt die ausgewählten Rollen in eine Kopie des Sets. Die Figuren gehen mit ihren eigenen Beinlängen und behalten die Einsätze über den Schnitt hinweg. Der [Agentenleitfaden](.agents/skills/studio-actor/SKILL.md) beschreibt den Einsatz.

Für [Statisten und Menschenmengen](docs/Publikum.md) steht `set.crowd@1` bereit. In der [Matinee](fixtures/crowd/studio/scene.yaml) rückt eine Schlange nach, drei Menschen unterhalten sich und zwei Reihen kreuzen das Bild. Probiere `python studio.py plan fixtures/crowd --timing --json`. Agenten steigen über [studio-crowd](.agents/skills/studio-crowd/SKILL.md) ein.

Für [extern gelieferte Figuren](docs/Figuren.md) unterstützt der GLB-Import jetzt gemeinsame Texturtransformationen. `prepare-glb` listet Materialien auf und prüft auf Wunsch eine separate Kopie mit ausgewählten Haarausschnitten, Hautstreuung oder Faserreflexen. Die mitgelieferten Statisten eignen sich für Stellproben und Hintergrundrollen. Externe Figuren, Editoren und private Aufnahmen bleiben außerhalb des Pakets.

## Neu in 0.7.0

Für einen ersten Auftrag starte nach der Installation mit `python studio.py breakdown fixtures/workshop/Storyboard.md --out Arbeit/Auftrag --json`. Öffne `Arbeit/Auftrag/Auftrag.html`. Dort siehst du die erkannten Motive, die Kameraziele und die noch fehlenden Modelle. Die [Anleitung](docs/Szenenauftrag.md) führt von diesem Bericht zur Stellprobe.

Bei einer Straße oder einem anderen erkannten Außenort ohne passenden Aufbau meldet die Analyse `exterior`. Die Modellsuche kann beginnen. Für die Kulisse braucht es noch eine Regieentscheidung. Bei „Näher am Bordstein. Eine Limousine fährt vorbei.“ bleibt der Bordstein im Inventar und die Analyse schlägt den Wagen als Kameraziel vor.

### Animation und Materialien

[Stoff im Wind](docs/Stoff.md) bewegt Fahnen, Wimpel und Vorhänge als 3D-Geometrie. In [Morgenwind](fixtures/wind/README.md) steigt am See eine bedruckte Fahne am Mast auf. Dann erfasst eine Böe drei Tücher nacheinander. Mit `python studio.py describe set.cloth@1 --json` findest du die Maße, Stoffe, Befestigungen und den Anschluss für ein eigenes Motiv.

[Choreografie](docs/Choreografie.md) verbindet Figuren, Kulissen, Licht, Schrift, Partikel und Kamera über gemeinsame Zeitmarken. Bei der [Parade vor dem Kino](fixtures/parade/README.md) gibt ein vorbeifahrender Wagen den Blick auf fünf marschierende Pagen frei. Ein einziges GLB enthält alle drei Bewegungsclips. `python studio.py plan fixtures/parade --timeline .work/Regie.html --json` erzeugt die lokale Regieansicht.

[Animierte 3D-Schrift](docs/Schrift.md) fliegt als Wort, Zeile, Buchstabe oder ganzer Block auf eine Tafel oder frei durch die Szene. Im [Kino Nova](fixtures/nova/studio/scene.yaml) treffen die Wörter nacheinander auf der Fassade ein. Der zweite Schriftzug dreht sich vor der Kamera und fliegt wieder ab. Die sechs Sekunden sind mit `titles`, der Kamerabahn und Lichtkreisen in einer YAML-Datei beschrieben.

[Glas und Flüssigkeiten](docs/Glas.md) nutzen geformte Innen- und Außenwände, Lichtbrechung und einen einstellbaren Füllstand. Die [Apotheke](fixtures/glass/studio/scene.yaml) zeigt vier Ansichten von farbigem Glas, Flüssigkeiten, Milchglas und einer eingeschlagenen Scheibe.

Die [automatische Raumausstattung](docs/Ausstattung.md) setzt Requisiten auf freie Flächen und ergänzt auf Wunsch Staub, Papier oder Splitter. Nutzung, Menge, Unordnung, Verschmutzung und lose Reste sind getrennt steuerbar. So kann eine Werkstatt voll und sauber oder ein Büro fast leer und staubig sein.

Der [Architekturbaukasten](docs/Grundriss.md) erzeugt verbundene Räume, ausgesparte Türen und Fenster sowie Installationen. Beim [Beispiel Pförtnerloge](fixtures/rooms/Storyboard.md) reichen Storyboard und [Regie](fixtures/rooms/Regie.yaml) für den Blick vom Flur in die Loge und zurück. `Auftrag.html` zeigt den vorgeschlagenen Grundriss und die Zuordnung von Bauteilen zu Requisiten.

### Szenenbau und Modellierung

Der [Szenenauftrag und Geometriebaukasten](docs/Szenenauftrag.md) führt vom Storyboard über eine Objektliste bis zum aufgestellten Set. In der [Werkstatt](fixtures/workshop/Storyboard.md) entstehen ein verstellbarer Ventilator und eine gelochte Werkzeugtafel aus zwei YAML-Rezepten. Die fertigen Modelle lassen sich in andere Projekte übernehmen.

Mit `python studio.py kit-library --json` findest du [sieben mechanische Bauteile und drei veränderbare Modelle](docs/Bauteile.md). Im [Beispiel](fixtures/hardware/Storyboard.md) baut Meridian eine Liege, einen Rollwagen und eine abgehängte Leuchte aus einem lokalen Katalog. Rollen, Streben und Kameraziele folgen den Maßen. Die Breite des Wagens schließt den Griff ein.

Für [Alterung und Schäden](docs/Bauteile.md#alterung-und-schäden) kannst du im Baukasten Abrieb und Rost getrennt von Dellen, Knicken und Ausbrüchen einstellen. Eine Vorgabe in der Regie reicht für mehrere Requisiten. Der gleiche Seed erhält die Schäden beim Umlegen eines Modells.

Auch [importierte GLB-Modelle lassen sich altern und verformen](docs/Modellbeschaffung.md#alterung-von-glb-modellen). Im [Tonarchiv](projects/bandmaschine/Kartons.md) entstehen aus einer einzigen Datei eine saubere und eine beschädigte Schachtel. Die [Regie](projects/bandmaschine/Kartons.yaml) legt beide Zustände ohne eigenes Skript fest.

Mit der [automatischen Modellbeschaffung](docs/Modellbeschaffung.md) wählt Meridian passende Requisiten nach Funktion, echten Maßen und Detailbedarf. Die [Miniaturwerkstatt](fixtures/sourcing/Storyboard.md) zeigt den Weg vom Auftrag über ein externes GLB bis zum zweiten Aufbau aus dem lokalen Fundus.

Für [Modellierung nach Bildern](docs/Bildmodell.md) gibt es `fit-prop`. Eine maßstäbliche Frontkontur genügt für ein flaches Teil. Bei komplexen Formen passt Meridian die Maße eines Baukastens an mehrere Ansichten an. Eine zurückgehaltene Aufnahme prüft das Ergebnis. Das [Akkuschrauber-Rezept](fixtures/fitting/Akkuschrauber.kit.yaml) lässt sich auch ohne die externen Fotos direkt bauen.

Die [visuelle Selbstkontrolle](docs/Selbstkontrolle.md) prüft den Aufbau und jede Einstellung auf der CPU. `self-check` erzeugt Vorschaubilder, Masken und konkrete Befunde. Mit `--repair` entsteht bei Bedarf ein neuer Entwurf. Das [Werkstattbeispiel](fixtures/fitting/Storyboard.md) enthält absichtlich eine fehlende Auflage.

## Wiederverwendung und Licht in 0.6.1

**[Meridian Studio 0.6.1](https://github.com/hemi1986/meridian/releases/tag/v0.6.1)** · Diese Fassung enthält den [Modellfundus](docs/Modellfundus.md), den Vergleich [identischer Kamerafahrten bei versetzten Motiven](docs/Weltenbau.md#die-kamera-bei-einer-maßänderung-stehen-lassen), [Instanzen](docs/Instanzen.md) und die [Lichtprobe](docs/Lichtprobe.md). Figuren und Requisiten lassen sich mit [Kontaktmarken](docs/Kontakt.md) und einem [Formvergleich](docs/Formvergleich.md) vor dem Filmrender prüfen. Nasse Objekte hinterlassen [Abdrücke auf ebenen Flächen](docs/Abdruck.md). Das Studio platziert [Blitze](docs/Blitz.md) im freien Himmel beider Kameras. Das [Seeufer](docs/See.md) bringt einen verwitterten Anleger mit [geknotetem Hanfseil](docs/See.md#ein-knoten-in-der-nahaufnahme), Windwellen und langsam trocknende Oberflächen mit. [Gegenlicht durch Wachs und Porzellan](docs/Streuung.md#gegenlicht-durch-einen-geschlossenen-körper) folgt der Wandstärke im Modell. Langsame Filmaufnahmen lassen sich [mitten im Bild fortsetzen](docs/Renderer.md#unterbrochene-belichtung) und [auf Anforderung pausieren](docs/Renderer.md#auf-anforderung-pausieren).

Für [Nahaufnahmen am Tisch](docs/Nahaufnahmen.md) baut `design` Tassen, Bücher und Holzplatten passend zum Storyboard. [Nachtdienst](fixtures/nah/Storyboard.md) zeigt den Ablauf an einer sieben Sekunden langen Szene. Mit [drei Storyboardzeilen](fixtures/nah/Automatik.md) kannst du außerdem die [automatische Aufstellung](docs/Anordnung.md) testen. Das Szenenbuch zeigt den ersten Treffer der Lampenachse und den Platz für die Tasse.

Im [Nachtarchiv](fixtures/nah/Akte.md) setzt Meridian einen vorgegebenen Aufdruck auf eine Aktenmappe und platziert den Bleistift rechts daneben. Die [Kontrolle der Schrift](docs/Beschriftung.md) misst in jeder Einstellung mit Etikett als Kameraziel die Sicht und die Schärfe in beiden Formaten.

Das [zweite Storyboard für das Archiv](fixtures/nah/Bildaufteilung.md) führt die Stiftspitze vom linken ins rechte Bilddrittel. Die [Bildaufteilung](docs/Bildaufteilung.md) lässt sich auch anhand markierter Fotovorlagen für beide Formate steuern. Zwei weitere Markierungen geben die [Größe des Motivs im Bild](docs/Bildgroesse.md) vor. Für [Anschlussaufnahmen](docs/Anschluss.md) überträgt `shot-guide` die Position und Größe eines Motivs direkt aus einem früheren Dreh. Bei knappem Arbeitsspeicher kannst du [einen langen Renderlauf automatisch pausieren lassen](docs/Renderer.md#arbeitsspeicher-für-ein-anderes-projekt-freihalten).

Für [Magazin West](fixtures/nah/Lesesaal.md) entstehen ein [Lesesaal](docs/Lesesaal.md) und die Höfe vor seinen Fenstern. Fünf Einstellungen führen vom Schreibtisch zum Katalog und zurück zur Tür. Im Szenenbuch siehst du die Abstände der Möbel und welche Teile des Raums in beiden Formaten sichtbar bleiben.

Für einen [Nachdreh am gleichen Ort](docs/Nachdreh.md) braucht der Agent den früheren Entwurfsordner und einen neuen Zeitplan. Mit `design --set-from` übernimmt er Ausstattung, Material und Licht und plant neue Kamerafahrten. Die [Wiedervorlage](fixtures/nah/Wiedervorlage.md) und der [Gegenblick aus dem Bergdorf](fixtures/valley/Gegenblick.md) zeigen zwei Beispiele.

Bei kleinen Quellen wie Glühfäden und Leuchtschriften kannst du im Filmrenderer [leuchtende Dreiecke direkt abtasten](docs/Leuchtflaechen.md). Das Beispiel vergleicht dieselbe Aufnahme mit und ohne die zusätzlichen Lichtproben.

## Film und Ausgabe

[Licht und HDR](docs/Renderer.md) · [Aufnahmen und Figuren](docs/Figuren.md) · [Schnittstelle](docs/Vertraege.md)

- Die Renderpipeline kombiniert vorberechnete indirekte Beleuchtung mit Strahlen für Schatten und Spiegelungen. Sie kann lineare EXR-Einzelbilder und Filme in SDR oder HDR10 ausgeben.
- Für Quer- und Hochformat lassen sich eigene Kamerafahrten planen. Die Aufnahmezeit bleibt beim Formatwechsel erhalten.
- Die CLI liefert maschinenlesbares JSON. Nach einer Unterbrechung kann Meridian bereits geprüfte Einzelbilder wiederverwenden.

**Das erste Projekt ist ORBITAL.** Ein Frachter und eine Fähre koppeln nacheinander an ein Ringhabitat über der Erde an. Die fünf Einstellungen teilen sich Raum, Zeit und Licht. **Stereo M** zeigt dieselbe Arbeitsweise in einem anderen Maßstab mit einer Bandmaschine in einem Aufnahmeraum. **Relay** entsteht aus einer [Bibliothek wiederverwendbarer Baugruppen](docs/Baugruppen.md). `fixtures/gauge.yaml` ist der kurze technische Funktionstest.

## Wasser und Wetter in 0.6.0

Der [Wasserlauf](docs/Wasserwerk.md) zeigt fließendes Wasser vom Standrohr bis zur Rinne. [LAST STOP](docs/LastStop.md) enthält regennasse Flächen, Pfützen, Reifenspuren und bewegte Lichtquellen. Für eine Waldszene gibt es jetzt einen [Bach mit Strömung](docs/Weltenbau.md), windbewegte Vegetation, Nebel und zeitlich gesetzte Blitze.

```powershell
.\studio.cmd stage fixtures/pump-water.yaml --out .work/lauf --json
.\studio.cmd produce .work/lauf/production.yaml --out .work/lauf-film --profile preview --gpu-duty 20 --json
```

Der neue Befehl `design` ist eine Vorschau für den [automatischen Szenenbau](docs/Weltenbau.md). Er erzeugt aus einer Zeittabelle und optionalen lokalen Fotos ein bearbeitbares Set mit Kameraplan, Bildstudien und CPU-Vorschaubildern.

```powershell
.\studio.cmd design fixtures/valley/Storyboard.md --id ame --out .work/bergdorf --json
```

In der Entwicklungsversion prüft `design` die Hausfüße am Bachbett. Für [Vergleiche bei gleicher Kamera](docs/Weltenbau.md#varianten-mit-derselben-kamera-drehen) unterstützen `design` und `stage` den Schalter `--cameras-from` mit einem vorherigen `stage.json`. `camera-check` spielt anschließend [die Belichtung beider Fassungen](docs/Weltenbau.md#kamerafahrten-während-der-belichtung-prüfen) auf der CPU durch. Für die [Fahrt ins Haus](docs/Weltenbau.md#die-kamera-im-haus) kann das Studio dem Storyboard folgen und gewebte Tatami, Vertäfelungen und beschädigte Putzwände mit freiliegendem Bambusgeflecht bauen. Mit [`measure`](docs/Bildmasse.md) prüfst du Maße aus einer schrägen Aufnahme an einer unabhängigen Kontrollstrecke, bevor `design` sie in das Set übernimmt. Mit [Bildpositionen](docs/Bildpositionen.md) setzt Meridian Gegenstände auf eine Auflage und überprüft ihre Position und Richtung aus einer zweiten Ansicht.

## Nachtfahrt im Regen

[LAST STOP](docs/LastStop.md) führt von einem [Storyboard](fixtures/laststop/Storyboard.md) und sieben Bildstudien zu einem zwölfsekündigen Film. Ein alter Pickup fährt im Regen an eine Tankstelle. Beim Ausfall der Reklame verschwindet das Rot aus der Pfütze. Der letzte Blick führt durch die Werkstatt nach draußen. Eine weitere Kamera besucht später denselben Ort.

```powershell
.\studio.cmd stage fixtures/laststop/board.yaml --out .work/lark-plan --json
.\studio.cmd proof .work/lark-plan/production.yaml --edit fixtures/laststop/proof.yaml --phase motion --out .work/lark-test --json
.\studio.cmd produce .work/lark-plan/production.yaml --profile preview --out .work/lark-film --gpu-duty 30 --json
```

Das Set aktiviert mit `detail: {}` die [Formteile und Oberflächen](docs/Formteile.md). Das Studio misst den Aufbau, wechselt geeignete Modelle, belegt vorhandene Materialflächen und kontrolliert die Platzierung erneut. In der Nahaufnahme siehst du dadurch offene Radhäuser, geprägte Deckel und die Zählrollen der Zapfsäulen. Lösche die Zeile in einer Kopie des Sets für eine Vergleichsfassung. Die acht neuen `kit`-Rezepte lassen sich unabhängig vom Film verwenden. Im Setbesuch zeigt ein Klick das Material. Für Agenten gibt es [Einzelmessungen und Materialkarten](docs/Formteile.md#eine-stelle-im-bild-messen) mit `inspect --pixel` oder `--surface-map`.

Die ersten beiden Schritte laufen auf der CPU. `stage` schlägt in `checklist.yaml` eigene Prüfungen aus dem Drehplan vor. Der zweite Befehl nutzt die unabhängigen Sollwerte der Beispielproduktion. Der letzte erzeugt einen stummen Probefilm. Für die [Abnahme](docs/Abnahme.md) mit Geräuschen, Messungen, Kontrollbildern und HDR gibt es einen getrennten Ablauf. Der Beispieldreh enthält alle benötigten Modelle und läuft offline. Die [Aufnahmen zur Recherche](fixtures/laststop/Bildnachweise.md) sind verlinkt.

Für ein eigenes Projekt richtet `brief` die Zeitachse und lokale Bildstudien ein. Ein Agent wertet diese aus, schreibt die Baupläne und modelliert fehlende Formen. [Neue Requisiten](docs/Requisiten.md) lassen sich außerhalb des Studios bauen und in einer Szene als Daten laden. Meridian belegt Ablagen, prüft Kameras, berechnet Licht und Bewegung und misst die festgelegten Ziele. Eine inhaltliche und ästhetische Sichtung bleibt Teil der Regie.

Mit [tour und reframe](docs/Setbesuch.md) kannst du dich im fertigen Set umsehen, einen Kamerastand speichern und ihn in einer separaten Fassung des Films ausprobieren. Die 3D-Ansicht liegt in einer einzigen HTML-Datei und läuft ohne Server.

Schon vor dem Modellieren lässt sich aus einem Architekturfoto ein [begehbarer Rohbau](docs/Rohbau.md) gewinnen. Markiere dafür gerade Kanten und eine Höhe. `blockout` berechnet die Perspektive, bestimmt Maße und erzeugt einen eigenen Kameratest. Eine vollständig lokale Übung liegt bei.

Mit einer [Bildstudie und zwölf markierten Punkten](docs/Kameraprobe.md) lässt sich die Perspektive des Blindversuchs neu bestimmen. Der Befehl `camera-fit` liefert Standort, Blickrichtung, Bildwinkel und Abweichungen für jeden Punkt.

## Musik und Referenzpakete aus 0.4

[Orchester und Geräusche](docs/Orchester.md) spielt eine geschriebene Partitur bildgenau mit lokalen Instrumentaufnahmen. Vorbereitet ist die freie Bibliothek VSCO 2 Community Edition.

[NORDKAI](docs/Nordkai.md) verbindet eine alte Bahnsteighalle, einen einfahrenden Triebwagen und einen Schärfezug zum zurückgelassenen Gepäck. Die beiden Kameras teilen sich einen Zeitplan mit 20 Schlägen. [Frühschicht](fixtures/nordkai/early.yaml) verwendet dieselben Bauteile im Depot und auf einem Marktplatz. Die Szenen sind in Code und YAML gebaut. Der optionale Musterautor erzeugt Musik und Geräusche lokal.

```powershell
.\studio.cmd doctor --json
.\studio.cmd cues fixtures/nordkai/arrival.yaml --json
.\studio.cmd stage fixtures/nordkai/arrival.yaml --out .work/nord-plan --json
.\studio.cmd proxy .work/nord-plan/production.yaml --edit --out .work/nord-probe --height 360 --gpu-duty 45 --json
```

Der letzte Befehl erzeugt eine schnelle, stumme Geometrieprobe. Für die beleuchtete Fassung mit WAV und HDR folge dem [vollständigen Beispiel](docs/Nordkai.md). Das [Referenzpaket](docs/Referenzpaket.md) liefert Kameras, metrische Tiefe, Bewegungsvektoren, Masken sowie Anfangs- und Endbilder für andere Werkzeuge. `compare` stellt sie in einem lokalen Player neben den Film. Mit `--measure` zeigt der Player die Tiefenskala und Bewegungsrichtungen und liest einzelne Bildpunkte aus. Über `probe` erhält ein Agent die Weltposition einer sichtbaren Fläche direkt als JSON. Meridian ruft keine Bild- oder Videomodelle auf.

Mit dem [Fundus](docs/Fundus.md) findest du ein Modell anhand seiner Form, Abmessungen oder Anschlüsse. `.\studio.cmd catalog --out .work/fundus --json` zeichnet die Bauteile aus vier Blickwinkeln und liefert eine lokale Seite sowie JSON für Agenten.

## Eine neue Szene ohne GPU planen

Ab Version 0.3.0 baut `stage` aus einem strukturierten Storyboard wiederverwendbare Drehorte. **RESTDRUCK** enthält zwei Räume eines Wasserwerks, ein bewegliches Ventil, ein Manometer, einen Leitstand und einen Dampfstoß. Eine zweite Folge übernimmt die Endstellungen der ersten. Der [Kontaktfehler](docs/Partikel.md) zeigt eine alternative Einstellung mit Funken und Rauch. Für die Beispiele sind keine externen Eingaben nötig.

Die [detaillierte Pumpenhalle](docs/Szenenbau.md#details-im-wasserwerk) enthält verschraubte Gussgehäuse, ein Manometer hinter Glas und Drahtglasfenster. Im [Materialsystem](docs/Renderer.md#oberflächen-des-wasserwerks) bleiben Lackschäden und Kratzer bei einer Drehung am Werkstück. Die bisherigen Vorlagen mit `@1` lassen sich weiterhin laden.

Der [sechssekündige Wasserlauf](docs/Wasserwerk.md) führt vom Standrohr bis zur Ablaufrinne. Drei Kameras teilen sich denselben Wasserstand. Dunst, gegenseitige Abschattung von Dampf und Rauch sowie Licht von fliegenden Funken lassen sich getrennt einschalten. Das Beispiel [pump-water.yaml](fixtures/pump-water.yaml) enthält Quer- und Hochformat.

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

Bei belegter GPU kann eine vorhandene Mesa-Installation die Filmschritte auf der CPU ausführen. [Softwarebetrieb](docs/Softwarebetrieb.md) zeigt die Prüfung mit `--llvmpipe doctor`, ein kleines Bild und den EXR-Mischer.

Fehlt eine schnelle Grafikkarte, kannst du für einen Render eine mieten: `python -m tools.vast offers` zeigt Karten und Preise bei Vast.ai, `render` rechnet auf der ausgesuchten. [Grafikkartenmiete](docs/Grafikkartenmiete.md) beschreibt Auswahl, Kosten und was dabei hochgeladen wird.

Mit Docker brauchst du weder Python noch Mesa. [Container](docs/Container.md) zeigt den Render auf der CPU und die Miete aus demselben Image.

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
| Ein weiteres Storyboard am selben Drehort, Modellvergleich nach einem Update | [Nachdreh](docs/Nachdreh.md) |
| Eigene Modelle über Begriffe im Storyboard auswählen und aufstellen | [Modellfundus](docs/Modellfundus.md) |
| Dampf, Rauch, Staub, Funken und ihre Sichtprüfung | [Partikeleffekte](docs/Partikel.md) |
| Wasserlauf, Ablaufkante, Trittspuren und Dunst | [Wasserwerk](docs/Wasserwerk.md) |
| Licht, Regen und Nebel neu mischen, Tiefe, Bewegungsvektoren und Masken als EXR | [Filmkanäle](docs/Filmkanaele.md) |
| Mehrere Sets, automatischer Schnitt und beide Bildrichtungen in einem Auftrag | [Produktion](docs/Produktion.md) |
| Agenten, Referenzrollen, Aufnahmevorgaben, Promptbeispiele | [Referenzen](docs/Referenzen.md) |
| Viele Objekte aus einer Bibliothek, Beschriftungen, Kabel und Abstände | [Baugruppen](docs/Baugruppen.md) |
| Automatische Kamerafolgen aus einem Set und einem Board | [Kamerafolgen](docs/Kamerafolgen.md) |
| Aufnahme, Tiefenrelief, Gelenke und Gesichtsausdruck | [Figuren und Eingabedaten](docs/Figuren.md) |
| Szene, Kamera, Zeit, Anker, GLB und JSON | [Datenverträge](docs/Vertraege.md) |
| Aufnahme, GI, HDR, Renderprofile und Caches | [Renderer](docs/Renderer.md) |
| Speicher für wiederkehrende Bauteile messen und im Film teilen | [Instanzen](docs/Instanzen.md) |
| CoreSlopper, lokale Komponenten, Timing, QA | [CoreSlopper](docs/CoreSlopper.md) |
| Architektur, Tests, Ausbaustufen und Charaktere | [Entwicklung](docs/Entwicklung.md) |
| Änderungen je Fassung | [Änderungen](CHANGELOG.md) |
| Eine neue Fassung veröffentlichen | [Release](docs/Release.md) |
| Bildquellen, Bearbeitungen und Nachweise | [Quellen](docs/Quellen.md) |

## Lizenz und Quellen

Der eigene Code und die Dokumentation stehen unter der [MIT-Lizenz](LICENSE). Die mitgelieferten CoreSlopper-Schemata haben einen [eigenen MIT-Hinweis](schemas/coreslopper/LICENSE). Für externe Medien gelten deren jeweilige Nutzungsbedingungen. Die [Quellenübersicht](docs/Quellen.md) trennt produktive Texturen und verlinkte Studien.

Die Erde nutzt [Blue Marble von Reto Stöckli, NASA GSFC](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography/) sowie die neu abgetastete, versetzte und neu beleuchtete Wolkenkarte von [Solar System Scope](https://www.solarsystemscope.com/textures/) unter [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Bewahre diese Angaben bei Weiterverwendung auf.
