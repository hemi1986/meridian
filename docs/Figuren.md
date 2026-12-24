# Eine Person ins Bild setzen

Entscheide pro Einstellung, welche Information die Produktion wirklich braucht. Ein nahes Gesicht mit vorgegebener Mimik und eine Figur, um die die Kamera frei herumfährt, benötigen unterschiedliche Eingaben.

| Ziel des Shots | Was der Agent liefert | Was Meridian übernimmt |
| --- | --- | --- |
| Einzelne Rollen wiederholt einsetzen | Private [Besetzung](Besetzung.md) und Platz in einer Gruppe | Übernahme der Laufwege und Einsätze auf ein aufrechtes Mixamo-Skelett |
| Gehweg, Warteschlange oder Gesprächsgruppe beleben | Boden, Richtung, Verteilung, Kleidung und Zeitfenster | [Statisten](Publikum.md) mit individuellen Schritten, Blicken und Gesten über `set.crowd@1` |
| Die sichtbare Darbietung erhalten | RGBA-Folge und optional gleich viele Tiefenbilder | Maßstab, Perspektive, räumliche Verdeckung, Beleuchtung, Schatten, Spiegelung und Zeit über `library.plate@1` |
| Blickwinkel, Pose oder Ausdruck ändern | Fertige GLB mit Skelett, Clips oder Morph-Zielen | Kontinuierliche Pose, Ausdruckskurven, Requisiten an Gelenken, dreidimensionale Licht- und Kamerawege über `library.actor@1` |
| Fremde Form oder Person untersuchen | Bilder oder Drehvideo | Stichproben, Zeiten und Herkunft über `study`. Der Agent begutachtet Lücken und bestellt die passenden Daten |
| Starre Requisite verwenden | Selbstständige GLB ohne Skin oder Morphs | Platziertes Objekt mit optionaler Bewegung über `library.glb@1` |

Die Darbietung, die Geometrie und die Rechte kommen vom Auftraggeber oder vom steuernden Agenten. Ob eine Kamera, ein externes Modell, ein Künstler oder mehrere Werkzeuge die Eingabe erzeugt haben, ist für die Renderlogik unerheblich. Meridian erzeugt aus einem Umlaufvideo kein steuerbares Abbild einer Person. Das Studio startet weder Bild- noch Videomodelle und braucht beim Rendern keinen Dienst.

## Ein Briefing aus dem Storyboard ableiten

Lies zuerst Timing, Bildrichtungen und Start- und Endzustand des Shots, bei CoreSlopper über `slots`. Berechne mit den tatsächlichen Zeitankern. Für 73 Bilder bei 24 Bildern pro Sekunde wird eine Dauer von 73/24 Sekunden benötigt. Der letzte Frame liegt bei 72/24 Sekunden. Bei einer Stereo-Tonspur mit 48 kHz entspricht das 146 000 Samples je Kanal. Verwende entweder die durchgehende Musik des Schnitts oder eine eigene passende PCM-WAV. Eine `.mplate` hat selbst keine Tonspur.

Eine brauchbare Bestellung für eine Aufnahme könnte so aussehen.

> Liefere eine zusammenhängende Drehung vom frontalen Lachen über das linke Profil und die Rückenansicht zurück zur Kamera. 73 Frames mit 24 fps und festem Ausschnitt. Weiches Hauptlicht von links oben, kühler Saum von hinten. Der Bildrahmen deckt auf der Ausgangsebene 1,06 m Höhe ab. Halte den Kopf mit Rand im Bild. Unterhalb der Hüfte wird ein Pult den Anschnitt verdecken. Liefere eine vollständige RGBA-Folge und, falls vorhanden, synchron kalibrierte Tiefenbilder. Nenne Herkunft, Freigabe und jeden Eingriff in die Identität.

Für ein steuerbares Modell bestelle zusätzlich eine metrische Standpose, die Bewegungen mit Namen und Dauer, benannte Knoten für Requisiten, die benötigten Gesichtsformen und eine Materialprobe in neutralem Licht. Lass dir eine Front-, eine Dreiviertel- und eine Profilaufnahme für die Sichtkontrolle geben.

## Aufnahme prüfen und verpacken

Ersetze im folgenden Beispiel die Eingabepfade und Rechteangaben. Führe Befehle vom Studio-Stamm aus. Unter Windows ruft `.\studio.cmd` die eingerichtete Python-Umgebung auf. Auf anderen Systemen gilt `python studio.py`. Prüfe stets Prozessstatus und `ok` in der JSON-Antwort.

```powershell
$p = 'projects\deck'
New-Item -ItemType Directory -Path $p
.\studio.cmd doctor --json
.\studio.cmd schema plate --json
.\studio.cmd describe library.plate@1 --json
.\studio.cmd pack-plate eingang\farbe --depth eingang\tiefe --fps 24 --out .work\drehung.mplate --json
.\studio.cmd inspect-plate .work\drehung.mplate --json
.\studio.cmd study .work\drehung.mplate --count 6 --columns 2 --out .work\bildfolge.jpg --json
.\studio.cmd ref-add $p .work\drehung.mplate --role plate --origin supplied --rights project --credit "Für diesen lokalen Film bereitgestellte Aufnahme" --use "Drehung mit verdeckter Unterkante im Aussichtsdeck" --bind --json
```

`project` ist für Material vorgesehen, das für diese Arbeit geliefert wurde. Die Angabe erteilt keine Veröffentlichungsrechte. Verwende für eigenes oder lizenziertes Material `own` beziehungsweise `licensed`. Für externe Erzeugung dokumentiere die Herkunft gemäß [Referenzen](Referenzen.md). `study` als Rechteangabe erlaubt eine Sichtung. Für den Einsatz als Renderquelle wird eine Freigabe benötigt.

### Dateien und Konventionen

- Jede PNG-Datei schließt vor der Endung mit einer ein- bis neunstelligen Zahl. Der Nummernbereich beginnt beliebig und ist lückenlos. Gleiche Nummern in Farbe und Tiefe beziehen sich auf denselben Aufnahmezeitpunkt. Bei fehlender Tiefe entfallen `--depth` und die positive Reliefhöhe.
- Farbe enthält 8 Bit pro Kanal in RGBA mit **geradem Alpha**. Fülle feine Farbkanten mit der Farbe des Motivs. Hinterlegte Studiowände oder ein bereits schwarzmattiertes Signal erzeugen Säume. Alle Bilder haben identische Maße.
- Die optionale Tiefe ist eine lineare Graustufenfolge mit 8 oder 16 Bit. Weiß liegt zur Kamera hin. Konvertiere inverse Entfernung oder nichtlineare Gerätewerte bereits vor der Anlieferung. Kalibriere den Wertebereich über die gesamte Einstellung. Fortgesetzte Tiefenwerte außerhalb der Silhouette stabilisieren Kanten. Verdeckte Oberflächen bleiben unbekannt.
- Zulässig sind 1 bis 20 000 Bilder, über 0 bis 240 fps, 2 bis 8192 Pixel pro Kante, höchstens 16 777 216 Pixel pro Bild und Seitenverhältnisse von 1∶8 bis 8∶1. Je PNG gelten höchstens 64 MiB, pro Aufnahme höchstens 32 GiB. Ein einzelnes Bild kann mit `speed: 0` gehalten werden.
- `pack-plate` schreibt den Header `plate.json` mit `version: 1`, `width`, `height`, `frames`, `fps` und `depth`. In einem ZIP ohne zusätzliche Kompression liegen `color/000000.png` bis zum letzten Bild und gegebenenfalls `depth/000000.png` usw. Die PNG-Bytes werden unverändert übernommen. Die Reihenfolge ist fest, die Archivzeiten sind konstant und die Rückgabe enthält SHA-256. Nutze den Befehl als Referenz für externe Lieferanten.
- `inspect-plate` öffnet alle Bilder und prüft jeden Eintrag. `bounds_px_xyxy` liefert den gemeinsamen belegten Bereich ab Alpha 128, mit exklusiver rechter und unterer Grenze. `touches_border` zählt die betroffenen Frames je Seite, `coverage` den kleinsten und größten belegten Flächenanteil. `empty_frames`, `opaque_frames` und `depth_range` helfen bei der Sichtung. Ein Anschnitt unten ist bei einem bewusst verdeckenden Pult sinnvoll. Eine vollständig leere Alphaebene kann einen falschen Export anzeigen.

### Eine ausführbare Szene

Speichere den folgenden Inhalt als `projects/deck/studio/scene.yaml`. Tausche `r12345678` gegen den tatsächlichen Schlüssel aus `scene_references`. `--bind` hält Herkunft und Hash in `studio/studies.json`. Die Maße sind auf das Beispielbriefing ausgelegt.

```yaml
version: 1
id: deck
title: Aussichtsdeck
fps: 24
seed: 9172
environment:
  sun: [-0.83, 0.35, 0.20]
  ambient: [0.05, 0.08, 0.12]
  exposure: -0.35
  panels:
    - {pos: [-0.7, 2.1, 0.94], aim: [0, 1.4, 0], size: [0.8, 0.74], radiance: [8, 7, 6]}
  panes:
    - {attach: bay, pos: [0, 0, -0.155], size: [1.525, 1.23], corner: 0.334, reflectance: 0.034, roughness: 0.1}
objects:
  - id: bay
    asset: station.observation@1
    pos: [0.12, 1.36, -1.14]
    params: {width: 1.525, height: 1.23, corner: 0.334}
  - id: performer
    asset: library.plate@1
    pos: [0, 1.237, 0]
    params:
      source: r12345678
      height_m: 1.06
      pivot: [0.5, 0.5]
      camera_m: 2.48
      relief_m: 0.28
      rows: 168
      max_view_deg: 12
      shadow: 0.64
      relight: 0.18
      edge_light: 0.12
  - id: desk
    asset: station.console@1
    pos: [-0.015, 1.002, 0.402]
    rot: [0, -7, 0]
shots:
  - id: turn
    frames: 73
    subject: performer:middle
    note: Drehung hinter dem Pult
    camera:
      iris_mm: 14
      keys:
        - {t: 0, eye: [-0.35, 1.43, 2.65], aim: [0.04, 1.35, 0], fov: 23.7}
        - {t: 1, eye: [0.32, 1.38, 2.39], aim: [0.04, 1.35, 0], fov: 23.7}
    portrait:
      iris_mm: 17
      keys:
        - {t: 0, eye: [-0.19, 1.44, 2.6], aim: [0.02, 1.36, 0], fov: 24}
        - {t: 1, eye: [0.35, 1.39, 2.34], aim: [-0.01, 1.37, 0], fov: 22.8}
```

```powershell
.\studio.cmd validate $p --json
.\studio.cmd compile $p --json
.\studio.cmd inspect $p --frame 24 --json
.\studio.cmd check $p --strict --json
.\studio.cmd check $p --portrait --strict --json
.\studio.cmd preview $p --frames 0,12,24,36,48,60,72 --out .work\deck.jpg --json
.\studio.cmd preview $p --portrait --frames 0,12,24,36,48,60,72 --out .work\deck-hoch.jpg --json
```

Für einen eigenen Film verwende `produce` gemäß [Produktion](Produktion.md). Bei einer vorliegenden CoreSlopper-Episode lies [CoreSlopper](CoreSlopper.md). Im Schnitt ist `MeridianPlate` ein Wiedergabebaustein für fertige Videoclips. Die 3D-Daten verbleiben im Studio.

### Maßstab, Tiefe und Kamera

`height_m` misst die Höhe des gesamten Eingabebilds auf der mittleren Ebene. Ohne `width_m` folgt die Breite aus dem Seitenverhältnis. `pivot` gibt die Koordinate im Bild von links oben an, die bei Tiefe 0,5 auf `pos` zu liegen kommt. Standard ist die untere Mitte. +Y weist nach oben, +Z zur Aufnahmekamera. `top`, `middle` und `bottom` sind Höhenanker auf der senkrechten Linie durch den Pivot. Die Geometrie dreht sich nicht von selbst zum Betrachter.

Die normierte Tiefe `d` ergibt lokal `z = (d − 0,5) · relief_m`. Null Relief ergibt eine Ebene. Mit `camera_m` werden die Abstände von der Bildmitte in X und Y mit `1 − z / camera_m` multipliziert. Vom angenommenen Aufnahmezentrum aus behält das Motiv so seine Proportionen. Zu starkes Relief verzerrt besonders Nasenspitze, Ohr, Zähne und Haare. Beginne bei unbekannten Maßen mit einer flachen Probe. Steigere das Relief nach Abgleich mit einer kleinen seitlichen Kamerafahrt. `rows` bestimmt die Anzahl der Rasterzellen in der Höhe. Die Farbauflösung bleibt unabhängig davon.

`max_view_deg` ist die tolerierte Abweichung von der lokalen +Z-Achse, gesehen von der Bildmitte zur Kamera. `check` warnt beim Überschreiten und meldet eine Kamera hinter der sichtbaren Fläche als Fehler. Setze für eine Nahaufnahme zunächst einen kleinen Wert, etwa 10 bis 12 Grad. Wähle ihn nach Sichtprüfung des konkreten Takes. Bei einer großen Änderung des Blickwinkels braucht es eine passend gedrehte Aufnahme oder ein tatsächliches 3D-Modell. Ein Clip mit einer Drehung bietet pro Zeitpunkt nur genau eine Ansicht.

### Zeit, Licht und Kontrolle

- `start` bezeichnet das erste absolute Bild des Sets, `in_frame` den nullbasierten Start in der Eingabe. Für einen Ausgabeframe `i` ab `start` rückt der Eingang um `floor((i − start) · abs(speed) · fps_quelle / fps_set)` Bilder vor oder bei negativem `speed` zurück. Für Rückwärtslauf beispielsweise `in_frame: 72` und `speed: -1` verwenden. `speed: 0` hält den angegebenen Frame. Alle Teilbelichtungen eines Ausgabebildes verwenden für Farbe, Tiefe, Alpha, Schatten und Spiegelungen dasselbe Quellbild. Die Kamera und die räumliche Befestigung dürfen sich währenddessen bewegen. Das gilt auch beim ersten und letzten Bild eines Schnitts.
- `outside: hide` blendet die Aufnahme außerhalb dieses Bereichs aus. `hold` hält auch vor Beginn das gewählte Startbild und am Ende die letzte verfügbare Pose. `loop` wiederholt nach dem Start die gesamte Quelle zyklisch. Verwende es nur bei geprüftem Übergang. Die übrige Bewegung inklusive Kamera wird innerhalb der Belichtungszeit abgetastet.
- `transfer: display` ist für einen bereits gestalteten sRGB-Eindruck gedacht. Dabei wird die Helligkeitskurve des Studios näherungsweise rückgängig gemacht. `srgb` decodiert sRGB ohne diese Korrektur. `linear` verwendet direkt die normierten Kanalwerte. Keine dieser Optionen gewinnt ausgebrannte Bilddetails zurück. `exposure` ist ein Offset in Blendenstufen. `balance` sind drei Multiplikatoren für lineares RGB.
- `shadow` beeinflusst empfangene Schatten der Szene, `relight` die zusätzliche Gewichtung mit dem Licht der Szene, `edge_light` den Lichtsaum. Alle drei reichen von 0 bis 1. Bei 0 bleibt das ursprüngliche Licht erhalten. `cast: false` entfernt das Relief aus den sekundären Strahlen für Schatten, Reflexion und indirektes Licht. Die ursprünglichen Schatten auf der Aufnahme sind Teil der Farbe.
- `check` zählt unter `shots[].plates` die zeitlich aktiven Bilder in `active_frames`. `visible_frames` prüft die mögliche Lage im Kamerabereich anhand der Hüllbox. Eine vollständig abgedeckte Person oder eine leere Alphaebene kann diese Prüfung bestehen. Kontrolliere zusätzlich `unique_source_frames`, `max_angle_deg`, `inspect --frame`, eine bewegte Vorschau und Einzelbilder in Lieferauflösung. Prüfe Anschnitt, Haar- und Bewegungsränder vor hellen und dunklen Flächen. Vermeide einander durchdringende transparente Ebenen.

### Glanz und helle Konturen eingrenzen

Eine Aufnahme enthält das Licht des Drehorts. Der Shader kennt die Farbe, die Transparenz und das Relief. Haut, Stoff und Haar besitzen auf dieser Fläche keine getrennten Parameter für Rauheit und Glanz. Eine weiße Jacke vor einem dunklen Fenster zeigt deshalb besonders deutlich, wenn sich schon vorhandene Spitzlichter, zusätzliches Licht und ein heller Rand überlagern.

1. Vergleiche dasselbe Quellbild, den freigestellten Ausschnitt und das gerenderte Bild. Behalte Kamera, Zeit, Belichtung und Farbübertragung für alle Probeaufnahmen bei. Prüfe je ein Bild mit heller und dunkler Umgebung.
2. Setze für die erste Probe `relight: 0` und `edge_light: 0`. Lasse `shadow` und `cast` unverändert. Bleibt ein heller Saum, kontrolliere die RGB-Werte an halbtransparenten Haaren, die Alphakonvention und das ursprüngliche Gegenlicht. Prüfe zusätzlich eine Aufnahme mit `bloom: 0` in der Umgebung.
3. Erhöhe zuerst `relight`, beispielsweise auf 0,10. Prüfe, ob die modellierte Richtung des Lichts zur Quelle passt. Ergänze bei Bedarf wenig `edge_light`, etwa 0,04. Das sind Startwerte für den Vergleich. Beurteile sie in Bewegung, besonders wenn sich das geschätzte Relief von Bild zu Bild ändert.
4. Bei überstrahlten hellen Flächen prüfe die Quellbelichtung und `transfer`. Bleibt ein Glanzfleck bereits im unbearbeiteten Video sichtbar, kann die Szene seine ursprüngliche Materialfarbe nur schätzen. Eine weicher beleuchtete Aufnahme erleichtert die spätere Abstimmung.

## Ein bewegliches 3D-Modell steuern

Nutze den [Formvergleich](Formvergleich.md) für zurückgehaltene Blickwinkel mit maßstäblichen PNG-Masken. Die Messung trennt Kontur, Projektion einzelner Merkmale und Sichtbarkeit.

Verfolge [Kontaktpunkte](Kontakt.md) am verformten Modell mit `inspect --pixel` und `proof --phase motion`. Setze getrennte Regeln für die Standphase und die Phase des Abrollens.

Arbeite mit den tatsächlichen Daten aus `study`. Für den folgenden Ausschnitt benötigt die GLB zwei benannte Animationen, einen eindeutigen Knoten `Head` und ein Ziel `Blink` auf dem Knoten `Face`. Die GLB gehört zum Projekt. Ein Agent darf fehlende Gelenke und Gesichtsformen beim Schreiben der Szene nicht voraussetzen.

```powershell
.\studio.cmd describe library.actor@1 --json
.\studio.cmd study eingang\crew.glb --json
.\studio.cmd ref-add $p eingang\crew.glb --role mesh --origin supplied --rights project --credit "Modell der Produktion für diesen Film" --use "Blick und Augenbewegung am Pult" --bind --json
```

Setze nach dem Einbinden bei `source` die zurückgemeldete ID ein. Passe die Weltposition und das Kameraziel an die Standpose an. Entferne optionale Felder, die für das Modell entfallen.

```yaml
- id: crew
  asset: library.actor@1
  pos: [0, 0, 0]
  params:
    source: r12345678
    scale: 1
    cues:
      - {frame: 0, clip: Idle, loop: true}
      - {frame: 48, clip: Turn, blend: 8}
    sockets:
      focus: {joint: Head, follow: position}
    expressions:
      - node: Face
        target: Blink
        interpolation: smooth
        keys:
          - {frame: 0, value: 0}
          - {frame: 58, value: 0}
          - {frame: 60, value: 1}
          - {frame: 63, value: 0}
```

Die Figur kann auf derselben Zeitleiste wie eine Aufnahme stehen. `scale` multipliziert ihre metrischen Abmessungen. `cues` startet bei Bild 0 ohne Überblendung. Der Abspielzeitpunkt in Sekunden ist `offset_s + (Bild − frame) · speed / fps_set`. Er wird bei `loop` auf die Cliplänge abgebildet, sonst an den Enden gehalten. Für `blend` Bilder laufen beide Clips weiter. Vermeide überlappende Übergänge und eine doppelte Translation durch Weltbahn und Clip.

Bei `stride_m` gilt für den Clip eine wegabhängige Zeit von `offset_s + (Z(Bild) − Z(frame)) · Cliplänge / stride_m`. Gib die Strecke je vollständigem Gehzyklus in Metern am skalierten Modell an. Nutze einen am Ort laufenden Clip mit `loop: true` und `speed: 1` auf einer geraden lokalen Z-Bahn. Im Stand friert die Pose ein. Für anhaltende Gesten wechsle in einen weiteren Clip. Die [Choreografie](Choreografie.md) steuert auch Gruppen und gestaffelte Übergänge.

Mit `crew:focus` folgt die Kamera der Position des Kopfes. `follow: pose` nimmt auch die Rotation eines Gelenks mit, etwa für eine Requisite an der Hand. Eine Ausdruckskurve ersetzt nur die Gewichte des genannten Zielkanals. Schlüsselzeiten steigen streng an, der erste und letzte Wert gelten bis zum Rand des Sets. `step` hält, `linear` mischt proportional und `smooth` bremst an den Schlüsseln ab. Ohne Clips gilt die vom Autor gespeicherte Grundpose. `inspect --frame` zeigt die aktiven Clips, Übergänge und Gewichte.

Für ein Gesicht in Großaufnahme braucht es ein dafür erstelltes Modell, passende Oberflächen und die erforderlichen Bewegungsdaten. Meridian übernimmt kein fremdes Laufzeit-Rig, keine automatische Lippenbewegung aus Ton, keine einzelnen dynamischen Haarsträhnen und keine gewebespezifische Hautsimulation. Prüfe mit der konkreten GLB eine Nahaufnahme bei wechselndem Licht, einen Lidschluss, Profil und Gegenansicht sowie eine physisch andere Bewegung. Abstrakte Funktionstests belegen lediglich, dass die Daten verarbeitet werden.

Lege für Nahaufnahmen die Bewegungen von Zopf, Kleidung und Accessoires außerhalb des Studios an. Bake ihre sekundären Gelenke im selben Clip wie den Körper. Bei einem Blinzeln müssen Wimpern und Lidkante zueinander passen. Teste den ersten Körperkontakt mit einer Requisite am Einzelbild vor, während und nach der Berührung. Für Haut, Haar und spiegelnde Augen stehen [optionale Oberflächeneigenschaften](Vertraege.md#optionale-oberflächeneigenschaften) zur Verfügung.

Die Kurzfassungen für Agenten stehen in [studio-plate](../.agents/skills/studio-plate/SKILL.md) und [studio-actor](../.agents/skills/studio-actor/SKILL.md). Die Materialgrenzen stehen in [Verträge](Vertraege.md) und die Abtastung im [Renderer](Renderer.md).

## Humanoit als externer Editor

Für eine erkennbare Nebenrolle lohnt sich eine eigene, freigegebene GLB. Ein [Beispiel für einen Editor](https://github.com/azakhary/humanoit) ist Humanoit. Die folgenden Verweise beziehen sich auf den Quellstand vom 24. Dezember 2026. Editor, Ausgangskörper, private Dateien und Zugang zum Editor bleiben bei der Produktion. Meridian liest das fertige Modell. Für eine gewöhnliche Warteschlange reicht [studio-crowd](../.agents/skills/studio-crowd/SKILL.md).

1. **Die Rolle besetzen.** Nutze vor dem Rigging den Abschnitt [Make a crowd from one base](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/mcp/SKILL.md#make-a-crowd-from-one-base). Beginne mit einer im Editor enthaltenen Grundfigur ohne Rig, importierte Identität oder zusätzliche Körper-Layer. Pausiere die Wiedergabe. `humanoit_vary` entwirft bei gleicher Ausgangsfigur und gleichen Parametern reproduzierbare Varianten. Wähle die Vorlage mit dem passenden Körperbau, halte bei Bedarf Größe oder andere Maße fest und ändere für jede Rolle den Seed. Prüfe das Vorschaubild vor `humanoit_apply_variation`. Speichere Ausgangsfigur, Optionen und übernommene Werte. Der Seed bezieht sich auf diesen Editor und ist unabhängig vom Seed des Meridian-Statisten.
2. **Die Silhouette sichern.** Für [Körper](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/skills/humanoit-body/SKILL.md) und [Gesicht](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/skills/humanoit-face/SKILL.md) eignen sich gleichmäßig beleuchtete Vorder-, Profil- und Dreiviertelansichten derselben Person. Prüfe Mundschluss und Augenlider in Bewegung. Bei [Haaren](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/skills/humanoit-hair/SKILL.md) zählen Scheitel, Kontur und Nacken. Für [Kleidung](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/skills/humanoit-clothing/SKILL.md) prüfe Ärmel, Saum und innere Schichten in der extremsten tatsächlichen Pose. Eine frontale Referenz allein belegt die Rückseite nicht.
3. **Den Export wählen.** Nach der [Editoranleitung](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/docs/editor.md#save-rig-and-export) übernimmt `Rigged model` die aktuelle Pose. Für eine Bewegung im Editor einen Animationsclip auswählen und `Export animation rig` verwenden. Beim [Game-Export](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/docs/game-engines.md) die Texturen eingebettet lassen. Diese Variante setzt die Figur auf die neutrale A-Pose zurück. `hair: "shell"` und `cards: "solid"` geben eine geschlossene Frisur und feste Brauen und Wimpern aus. So gehen einzelne Haare und weiche Konturen verloren. Prüfe, wie nah die Kamera kommt. Die Lichtstreuung der Haut, Tränenkante, blickabhängige Brechung am Auge und Teile der Haarbeleuchtung aus dem Editor gehen beim Export verloren. Kontrolliere die Datei mit `python studio.py study Rolle.glb --json`. Vergleiche `size_m`, `joints`, `clips` und `morphs` mit dem Auftrag. Ein Skelett ohne Clip enthält noch keinen Gang. Für eine aufrechte Pose kann `turns` einzelne vorhandene Gelenke bewegen.
4. **In der Einstellung beurteilen.** Übernimm das Modell als `library.actor@1`. Prüfe Blick, Kontaktschatten, Haaransatz und Mantelsaum in der vorgesehenen Bildgröße. Vergleichbare Maße und Texturen ersetzen keine überzeugende Darbietung. Für ein gespieltes Gesicht im engen Ausschnitt kann eine extern angelieferte Aufnahme sinnvoller sein.

Für einen ersten Gang mit dem Game-Export kannst du die [Besetzung](Besetzung.md) verwenden. Meridian passt die Schritte an die Beinlänge der Figur an. Für Nahaufnahmen lohnt sich ein zweiter Export mit texturierten Haarflächen. Lasse dazu die Optionen `hair` und `cards` beim texturierten Game-Export weg. Prüfe Materialnamen und Indizes erneut. Die Haarflächen können im selben Projekt an einer anderen Stelle in der Materialliste stehen als die geschlossene Frisur.

## Transparenz und Materialanpassungen

`prepare-glb` ohne Änderungen liest das Materialverzeichnis der lokalen GLB. Prüfe `slots`, `alpha`, `extensions` und `required`. Die Liste allein bestätigt noch keinen erfolgreichen Import. Wenn `study` kontinuierliche Transparenz meldet, entscheide pro Material, ob ein harter Umriss akzeptabel ist. Das folgende Beispiel nimmt zwei freigestellte Haarflächen mit den Nummern 3 und 4 an.

```powershell
python studio.py prepare-glb Eingang.glb --json
python studio.py prepare-glb Eingang.glb --mask 3 0.25 --mask 4 0.25 --out Arbeitskopie.glb --json
```

Der zweite Befehl erzeugt eine **neue** Datei, ändert die gelisteten `BLEND`-Materialien auf `MASK` und prüft das Ergebnis mit dem GLB-Importer. Die eingebetteten Binärdaten bleiben bytegleich. Die Bildwirkung ändert sich, weil die Deckkraft am Schwellwert auf vollständig sichtbar oder unsichtbar springt. Vergleiche die Silhouette im Gegenlicht. Für Glas, durchscheinenden Stoff und weiche Übergänge eignet sich dieser Schritt nicht. Übrige `BLEND`-Materialien blockieren den Import weiterhin. Texturtransformationen liest Meridian direkt gemäß [GLB-Vertrag](Vertraege.md#glb).

Für `Fitted cards` ist `0.24` ein erster Schwellwert nach [Humanoits Anleitung](https://github.com/azakhary/humanoit/blob/31ebd492d41543327421d4ff33850549b15a675b/docs/game-engines.md#masked-hair). Bei optionaler Anisotropie kannst du am selben Index `--fallback` mit `--fiber` kombinieren. Der Glanz kommt dann aus Meridians Fasermodell. Die eigene Richtungskarte des Editors geht dabei verloren. Belasse das Original im Atelier.

Weitere Entscheidungen kannst du in denselben Kopiervorgang aufnehmen. Wähle die Nummern immer anhand der konkreten Datei.

- `--scatter 0 0.80 0.46 0.24` hinterlegt für Material 0 die Streulängen für Rot, Grün und Blau in Millimetern. Das sind Beispielwerte für eine Lichtprobe. Beachte den [Materialvertrag](Vertraege.md#optionale-oberflächeneigenschaften) und prüfe Schattenseite, Ohren und den Übergang zum Hals.
- `--fiber 8 0.35` legt die Stärke gerichteter Reflexe bei einem geeigneten Haar- oder Textilmaterial fest. Prüfe den Glanz bei einer Drehung.
- `--fallback 1 2` entfernt an den gewählten Materialien optionale Erweiterungen für Transmission, Volumen, Brechungsindex und Anisotropie. Es bleiben das Grundmaterial und unterstützte Klarlackeigenschaften. Dadurch können Augen anders aussehen. `converted` nennt die weggefallenen Erweiterungen. Als erforderlich deklarierte Erweiterungen bleiben geschützt. Schlägt die Prüfung fehl, wird keine Kopie veröffentlicht.
