# CoreSlopper anbinden

Getestet mit [CoreSlopper 0.24.0](https://github.com/hemi1986/coreslopper/tree/44634917f79dfed2470bbd58bc21d6020d0670d0). Das lokale Studio ist unabhängig installiert. Der Adapter nutzt die [mitgelieferten JSON-Schemata](../schemas/coreslopper/README.md) und die Zeitregeln dieser Version. Bei einem Versionswechsel sind die Schema- und Laufzeittests erneut durchzuführen.

## Wähle den passenden Übergang

| Ausgangspunkt | Vorgehen |
| --- | --- |
| Bestehender Schnitt mit freien Videopositionen | `slots`, `direct.yaml`, `board` und `run --stage-to` oder `publish` |
| Kompletter neuer Film aus 3D-Einstellungen | `handoff` mit einer oder zwei stummen Lieferungen und optional exakter PCM-Tonspur |
| Vorliegende Musik und ein freier Bereich innerhalb einer Episode | Nur die gewünschten Shots als `takes` aufnehmen. Andere Quellen bleiben bei CoreSlopper |
| Exakt gestalteter Ausschnitt | `MeridianPlate` im lokalen Motion-Kit verwenden |
| Exakt derselbe Videostrom, ohne Schnittfilter | `mix` auf den stummen Master anwenden |

**Warum ein eigener Baustein** Die [gewöhnliche Medienebene](https://github.com/hemi1986/coreslopper/blob/44634917f79dfed2470bbd58bc21d6020d0670d0/packages/remotion/src/components/MediaLayer.tsx) zoomt auf eingespielte Videos und überblendet sie mit einer Farbfläche. [MeridianPlate](../integrations/coreslopper/local/motion/MeridianPlate.tsx) spielt pro Einstellung eine stumme Datei ohne zusätzliche Bewegung im Bildausschnitt ab. Bei hochkantem Format wählt sie eine eigene Datei, wenn diese angegeben ist. Die globale Randabdunklung der [Musikvideo-Komposition](https://github.com/hemi1986/coreslopper/blob/44634917f79dfed2470bbd58bc21d6020d0670d0/packages/remotion/src/MusicVideo.tsx) und die erneute Videokodierung bleiben bestehen.

## Ein neues Projekt aus einem fertigen Film

Ab dem Studio-Ordner nach den beiden HD-Rendern aus dem [Einstieg](../README.md) erzeugt dieser Aufruf einen neuen lokalen Ordner.

```powershell
.\studio.cmd handoff projects\orbital --from .work\hd --vertical .work\hoch --track projects\orbital\audio\song.wav --out .work\schnitt --json
```

`--vertical` und `--track` sind optional. Die Hochformatlieferung muss zur Querformatlieferung gehören, einschließlich derselben Szene und Bildrate. Bei Angabe eines Tracks darf seine Länge höchstens um ein Sample abweichen. Bei der Erzeugung eines neuen Projekts werden die 3D-Einstellungen ohne Lücken aneinandergefügt. Der Befehl erzeugt symbolische Schnittabschnitte, `timing.json`, `project.yaml`, `style.yaml`, `characters.yaml` und `storyboard.yaml` sowie die Clips, eine Prüfliste und das lokale Motion-Kit. Ein vorhandener Ausgabeordner wird abgelehnt. `budget_usd: 1` erfüllt das positive Zahlenfeld der Vorlage. Bilder und Videos verwenden die Dummy-Anbieter des Projekts, die Musik wird lokal importiert. Für diesen Weg wird kein Generierungsdienst aufgerufen.

1. Nutze eine vorbereitete CoreSlopper-Arbeitskopie. Der Übergabeordner enthält `projects/orbital` und `local/motion` relativ zu deren Stamm. Die Remotion- und Node-Laufzeit selbst ist kein Teil des Übergabeordners.
2. Ist `projects/orbital` frei, kann das gesamte gleichnamige Unterverzeichnis übernommen werden. Halte die Dateistruktur einschließlich der Herkunftsnachweise zusammen. Nutze bei einer Namenskollision eine separate Arbeitskopie.
3. Ist `local/motion` frei, übernimm das mitgelieferte Verzeichnis vollständig. Existiert schon eine Registrierung, lege `MeridianPlate.tsx` daneben, füge die Deklaration `meridianPlate` aus [manifest.ts](../integrations/coreslopper/local/motion/manifest.ts) zur lokalen Definition hinzu und verbinde den Schlüssel `MeridianPlate` in [index.ts](../integrations/coreslopper/local/motion/index.ts) mit der React-Komponente. Prüfe, ob es einen Namenskonflikt gibt. Bestehende Komponenten bleiben erhalten. Siehe auch [lokale Motion-Kits](https://github.com/hemi1986/coreslopper/blob/44634917f79dfed2470bbd58bc21d6020d0670d0/docs/motion-kits.md).
4. Für den geprüften Quellcode-Workflow mit installierten Workspace-Abhängigkeiten gelten ab dem **CoreSlopper-Stamm** die folgenden lokalen Aufrufe.

```powershell
npm run cli -- validate projects/orbital --no-write
npm run cli -- render projects/orbital --format 16x9 --require-audio
npm run cli -- render projects/orbital --format 9x16 --require-audio
```

Verwende `--require-audio` bei vorhandenem Ton und das Format `9x16` bei vorhandener vertikaler Lieferung. CoreSlopper hat auch eine eigene Option `--frames 276-335` mit eingeschlossener Endgrenze. Derselbe Abschnitt lautet im Studio `--frames 276:336`.

## Ein vorhandenes Board beliefern

Ab dem **Studio-Stamm** zeigt dieses Beispiel die Anbindung des mitgelieferten, gewöhnlichen `footage`-Boards.

```powershell
$p = 'projects\orbital'
.\studio.cmd slots $p --json
.\studio.cmd suggest $p --json
.\studio.cmd board $p --json
.\studio.cmd check $p --strict --json
.\studio.cmd run $p --profile master --samples 48 --rays 512 --crf 14 --strict --out .work\hd --stage-to $p --json
```

Bei schon vorhandener Lieferung kann der letzte Schritt durch `.\studio.cmd publish $p --from .work\hd --target $p --json` ersetzt werden. Die lokale Veröffentlichung hat keine Netzwerkfunktion. `publish` prüft die Produktionskennung, die Hashwerte, die Auflösung, die Zeitleiste und jeden stummen Clip vor dem Kopieren. Das Board bleibt unverändert. Ein geänderter oder fremder Clip oder eine veränderte `.source.md`-Datei führt zum Abbruch. Die Zuordnung wird unter `studio/receipts` dokumentiert. Bei `MeridianPlate` mit zwei Richtungen gibt es einen getrennten Beleg für die Hochformatclips.

Der Agent darf vor einer ersten 3D-Datei `slots` ausführen. Die Ausgabe enthält die relevanten Positionen und Beschreibungen. In `studio/scene.yaml` stehen das Bühnenbild, die Anker, die Lichtquellen und optional Optiken. Die Zuordnung in `studio/direct.yaml` kann bestehende Linsen verwenden oder neue Bewegungen angeben.

```yaml
version: 1
timing: absolute
takes:
  - {shot: shot-003, lens: shot-003}
  - shot: shot-004
    auto: {target: liner, mode: orbit, radius: 8.84, bias: [0, 0.76, 6.82], yaw: -45, pitch: 20}
```

Dieser Ausschnitt zeigt die Syntax einer Teilbelegung. Bei `absolute` beginnt die kompakte 3D-Zeitachse beim ersten ausgewählten Take mit Bild null. Objektbewegungen müssen dazu passen. `stretch` verteilt Objektpfade und Dockereignisse abschnittsweise um. Dafür braucht jeder ursprüngliche Schnitt genau einen Take in derselben Reihenfolge. Drehraten und Frequenzen behalten ihre physikalischen Einheiten. Bei einem externen ClipIn oder einem verschobenen Zustand passe den Entwurf vor der Veröffentlichung an.

Bei `source: footage` wird das Feld `asset` verwendet. Bei `source: mixed` muss der Take mit `layer` auf eine explizite `footage`-Ebene zeigen. Der Index zählt ab null in der ursprünglichen Reihenfolge der Layer. Die Ebene und die Shot-Dauer werden nicht anhand eines Textes geraten. Bei unveränderter Kamera und zwei Bildrichtungen sieht ein selbstständiger Baustein im Shot so aus.

```yaml
source: motion
motion:
  component: MeridianPlate
  local:
    clip: assets/footage/orbital-shot-003.mp4
    portrait: assets/footage/orbital-shot-003-9x16.mp4
```

Die Ziele liegen direkt unter `assets/footage`, heißen unterschiedlich und enden auf `.mp4`. Die Zeitwerte stammen aus `storyboard.yaml` und den wirksamen Timing-Daten. `Board` liest den dort angegebenen Timingpfad oder `timing.effective.json`. Ohne Override kann es auf `timing.json` zurückfallen. Erzeuge bei vorhandenen Overrides zuerst das wirksame Timing in CoreSlopper. Erlaubt sind Zeit-, Abschnitts-, Zeilen-, Wort-, Beat- und Downbeat-Anker. Für eine gehaltene Zeile mit `edge: cue` erwartet `studio/cues.json` eine Zuordnung wie `{"zeile-a":{"held":true,"cue":0.42}}`. Der Wert ist relativ zum Zeilenbeginn. Der Adapter ersetzt keinen fehlenden Cue durch eine Vermutung.

## Getestete Windows-Anpassungen

Der eigentliche Test lief in einer isolierten Kopie des veröffentlichten Pakets 0.24.0. Dort scheiterten das Anlegen symbolischer Links ohne entsprechende Windows-Rechte und die Unix-Abfrage `which` bei der FFmpeg-Suche. Der beigefügte [Patch](coreslopper-windows.patch) kopiert unter Windows nur die benannten Dateien ins öffentliche Verzeichnis, deaktiviert das Anlegen von Symlinks beim Bundeln und verwendet `where.exe`. Die Anpassungen betreffen ausschließlich die lokale Quellcode-Laufzeit dieser Version. Ein vorgebautes CLI-Bundle übernimmt Änderungen an TypeScript-Dateien nicht automatisch.

```powershell
git apply --check PFAD\ZUM\STUDIO\docs\coreslopper-windows.patch
git apply PFAD\ZUM\STUDIO\docs\coreslopper-windows.patch
npm run typecheck
```

Wende den Patch bei demselben Fehler in einer dafür vorgesehenen Arbeitskopie mit passender Version an. Für die reine Übergabe und den eigenständigen Studio-Export ist er entbehrlich. Der Test hat keine Änderung an einem entfernten Repository vorgenommen.

## Lokaler Status und Quellen

`handoff` setzt `distribution: internal`. Eine bearbeitbare Übergabe ist noch keine Freigabe zur Veröffentlichung. Der 9:16-Film hat dieselben fünf Einstellungen wie das Querformat. CoreSlopper verlangt in einem für die Öffentlichkeit vorgesehenen Musikprojekt mit diesem Derivat unter Umständen drei Zeilenanfänge für eigene Shorts. Siehe die [Vorgaben für Short-Einstiege](https://github.com/hemi1986/coreslopper/blob/44634917f79dfed2470bbd58bc21d6020d0670d0/packages/core/src/release.ts). Plane diese Einstiege erst für ein entsprechendes Release. Das instrumentale Beispiel enthält keine erfundenen Liedzeilen. Produktionsmaterial wie Texturen und Modelle wird in `credits.json` neben `handoff.json` ausgewiesen. Bewahre die Quellenhinweise bei der Verwendung des Films auf.

## Nach dem Schnitt

`tools/compare_edits.py` vergleicht ein einfach zusammengesetztes Video mit der passenden Lieferung und der WAV-Referenz. Verwende für die vertikale Fassung das vertikale Manifest. Ein normaler CoreSlopper-Export enthält eine zweite Videokodierung und unter Umständen bewusste Gestaltungsänderungen. Werte daher auch die Nachbarbildprüfung und die Tonverschiebung aus.

```powershell
.\.venv\Scripts\python.exe tools\compare_edits.py .work\hd\manifest.json projects\orbital\audio\song.wav PFAD\16x9.mp4 --out .work\vergleich.json
```
