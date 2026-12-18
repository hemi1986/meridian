# Einen Film mit einem Auftrag herstellen

Der Befehl `produce` ist der Einstieg für eine bereits geplante Produktion. Ein Agent schreibt den Auftrag als YAML oder JSON. Neben der Filmdatei entsteht ein lokaler Sichtungsplatz mit Clips, Kameradaten, Prüfergebnissen und auf Wunsch einer fertigen CoreSlopper-Übergabe. Die Arbeitskopie von CoreSlopper bleibt dabei unverändert.

## Einen bestehenden Auftrag ausführen

Alle Befehle gelten ab dem Studio-Stamm.

```powershell
.\studio.cmd doctor --json
.\studio.cmd schema production --json
.\studio.cmd produce orbital.yaml --profile master --samples 48 --rays 512 --crf 14 --strict --plan-only --json
.\studio.cmd produce orbital.yaml --profile master --samples 48 --rays 512 --crf 14 --strict --out .work\mein-orbit --json
```

`--plan-only` löst Quellen und Kameras auf, prüft die Geometrie, die Bildrichtungen, den Schnitt und die Dauer der Tonspur. Es kann dabei den Geometriecache anlegen. Ein erfolgreich geprüfter Plan meldet `ok: true` und `complete: false`. Ein ausgeführter Auftrag meldet `ok: true` und `complete: true`. Erfolg hängt von beiden Werten und dem Exitcode ab. Fortschrittsmeldungen laufen über stderr.

Für einen günstigen Durchlauf vor dem Master genügen `--profile draft` und ein eigener Ausgabeordner. Die Produktionsdatei [orbital.yaml](../orbital.yaml) enthält die Pilotregie und fünf Schnittpositionen. Für die automatische Kamera entferne die Kommentarzeichen vor `coverage` in einer Kopie auf derselben Verzeichnisebene. [archive.yaml](../archive.yaml) kombiniert Teile zweier Sets und fordert beide Bildrichtungen an.

```powershell
.\studio.cmd produce archive.yaml --profile draft --samples 3 --rays 128 --crf 15 --strict --out .work\mein-empfang --json
```

## Datenmodell

```yaml
version: 1
id: empfang
title: Empfangsstation
sets:
  orbit:
    project: projects/orbital
    coverage: projects/orbital/studio/coverage.yaml
  room:
    project: projects/bandmaschine
edit:
  - {world: orbit, shot: shot-001, label: Station}
  - {world: room, shot: shot-002, label: Empfang}
  - {world: orbit, shot: shot-003, label: Kontakt}
  - {world: room, shot: shot-003, label: Aufzeichnung}
portrait: true
coreslopper: true
```

- `sets` verbindet kurze, selbst gewählte Namen mit Projektordnern oder einzelnen Szenendateien. Alle Medien- und Projektpfade sind relativ zum Ordner des Auftrags. Sie dürfen weder absolut sein noch diesen Ordner verlassen. Lege den Auftrag oberhalb seiner beteiligten Sets an.
- `coverage` ist der optionale Pfad zu einem [Kamerabriefing](Kamerafolgen.md). Die Aufnahme wird dann aus den Objekten, dem Timing und diesem Briefing abgeleitet. Sonst gelten die Kameras des Sets.
- `edit` legt die Reihenfolge ganzer Quellshots fest. Der Agent kann sie auslassen, umordnen und wiederholen. Die Beschriftung `label` betrifft die Sichtungsseite. `note` überschreibt die Beschreibung der Einstellung. Bei einem einzigen Set und fehlender Schnittliste gilt die ursprüngliche Reihenfolge.
- Die Produktion übernimmt den Bildtakt aus dem ersten Set. Alle verwendeten Sets benötigen denselben Bildtakt und müssen die Raumprüfung bestehen. Die Zeit in einem Shot entspricht der Aufnahme im jeweiligen Ursprungsprojekt. Eine Wiederholung zeigt denselben Bewegungsabschnitt. Die Kennung im neuen Schnitt wird ab `shot-001` hochgezählt. `production.json` enthält für jede Einstellung Quellwelt, Originalshot, lokales Startbild und Länge.
- `portrait: true` erzeugt eine eigene zweite Kamerafassung. Dafür müssen die Quellszenen Hochformat unterstützen. Die Material- und Lichtdaten sind gemeinsam. `--hdr` erzeugt zusätzlich das Querformat als HEVC Main 10 in BT.2100 PQ. Die Formate für den CoreSlopper-Schnitt bleiben H.264 in SDR.
- `audio` ist der optionale Pfad zu einer Mono- oder Stereo-PCM-WAV-Datei mit 16, 24 oder 32 Bit. Die Dauer muss der gesamten Schnittfolge entsprechen, bis auf höchstens ein Sample. Ohne Tonspur ist der Film stumm. Es findet kein Dehnen, Auffüllen oder automatisches Erfinden von Ton statt.
- `credit` enthält bei Bedarf einen kurzen öffentlichen Begleittext. Er steht auf der Sichtungsseite und bei Tonmischung auch als MP4-Kommentar. Trage keinen privaten Prompt ein. Für Produktionsmedien kommen die Quellenhinweise aus den Referenzdaten hinzu.
- `coreslopper` aktiviert die gebrauchsfertige Übergabe und ist standardmäßig aktiv. Für eine vorhandene Episode mit Titeln, mehreren Videoebenen oder anderen Szenen verwende [slots und publish](CoreSlopper.md). `produce` erzeugt einen neuen geraden Schnitt.

## Wiederaufnahme und Kontrolle

1. Plane und prüfe eine kleine Fassung. Falls die Bildwirkung noch nicht stimmt, korrigiere Welt, Bildausschnitt oder Lichtquelle im passenden Set und lege einen neuen Ausgabeordner fest. Die unveränderten Bilder bleiben im jeweiligen Zwischenspeicher.
2. Führe für den Master denselben Auftrag mit den gewünschten Renderoptionen aus. Das Studio gruppiert die benötigten Bilder nach Welt und rendert mehrfach vorkommende Bilder innerhalb der gleichen Einstellung einmal. Es erzeugt Clips und schließt die Übergabe erst nach den Prüfungen ab.
3. Wiederhole nach einem Abbruch denselben Befehl. Vorhandene Bilder werden gegen ihre Belege geprüft. Bei einem vollständig vorliegenden Ordner wird die Dateiliste geprüft und `reused: true` gemeldet. Eine andere Produktionskennung oder ein verändertes Ergebnis verlangt ein neues Ausgabeziel. So bleibt ein bearbeiteter Schnitt erhalten.
4. Öffne `Studio.html` zusammen mit den Unterordnern. V wechselt zwischen den beiden zuletzt gewählten Bildfassungen, die Pfeile gehen bildweise vor und zurück. Zu den Einstellungen gibt es passende stumme Clips. Im ungeschnittenen Stationsablauf sind auch die Abstände und Verriegelungszeiten sichtbar. Bei einem Schnitt aus mehreren Welten entfallen diese globalen Anzeigen.
5. Die Unterordner `16x9` und gegebenenfalls `9x16` enthalten die stummen Master, Einzelclips, Prüfergebnisse, Kontaktbögen und Manifeste. `CoreSlopper` enthält die Übergabe. Das Verzeichnis `cameras` dokumentiert automatisch ermittelte Bildausschnitte. Falls eine Tonspur vorhanden ist, liegen die abspielbaren Filme mit Ton direkt neben `Studio.html`.

Die Kamerasuche und die formale Prüfung erfassen keinen erzählerischen Zusammenhang. Der Agent prüft vor der Übergabe Kontinuität, sichtbare Fehler, beabsichtigte Effekte und Quellenangaben.
