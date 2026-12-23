---
name: studio-camera
description: "Use for fitting a camera to a local image, automatic camera moves, manual lens keyframes, subject tracking, depth of field, collision checks and 9:16 reframing in Meridian Studio."
---

# Meridian · Kamera

<!--STUDIO_ROOT-->

Lies `.\studio.cmd schema move --json` und prüfe mit `compile` die Objektmaße. Beschreibe je Schnitt den ersten und letzten Bildinhalt, die Blickführung und das entscheidende Ereignis.

## Perspektive einer Bildstudie übernehmen

Wähle die Methode nach den verfügbaren Messungen. Bei parallelen Kanten, einer Höhenangabe und einem noch offenen Set beginne mit [blockout](../../../docs/Rohbau.md). Für ein bereits gebautes Set nutzt du die bekannten 3D-Punkte.

Bei einer passenden 3D-Geometrie und lokal gebundener Referenz nutze `schema camera-fit` und die [Kameraprobe im Studio](../../../docs/Kameraprobe.md). Markiere eindeutige Bildpunkte bei voller Auflösung. Ordne sie Anschlüssen oder Positionen in Metern zu. Verteile mindestens sechs Messpunkte im Raum und behalte weitere Merkmale mit `check: true` zur Kontrolle zurück. Bei einer ebenen Fläche brauchst du mindestens vier Punkte und den vertikalen Bildwinkel der Quelle. Setze die Toleranz vor der Messung.

```powershell
.\studio.cmd camera-fit .work\dreh\sets\ort messung.yaml --out .work\blick --json
```

Prüfe `offenders`, `worst_check_px`, Bildausschnitt und `Fit.html`. Ein falsch identifizierter Pfosten und abweichende Modellmaße haben verschiedene Ursachen. Suche die Ursache am Bild. Verwende bei ungeeigneten Vorlagen eine begründete freie Kamera. Übernimm nach erfolgreicher Messung `camera.yaml` für einen festen Blick oder `framing.yaml` relativ zum Ziel in den passenden Shot. Prüfe Bewegung und das zweite Format getrennt.

## Blick aus dem Browser übernehmen

Mit `.\studio.cmd tour ORT --frame 60 --out .work\Set.html --json` exportierst du eine [lokale 3D-Probe](../../../docs/Setbesuch.md). Ein Klick trifft Dreiecke, `K` speichert eine Kamera. Nutze `.\studio.cmd reframe ORT blick.json --shot einstellung --out .work\probe --json` für eine eigene Kopie. `--end zweiter.json` verbindet zwei feste Blicke mit gleicher Blende. `--portrait` wählt das Hochformat. Prüfe mit `check` und Einzelbildern die neue Sicht und den gesamten Weg.

## Automatische Kamera

Gib unter `auto` einen existierenden Zielanker, einen einschließenden Radius in Metern und die gewünschte Füllung der schmalen Bildachse an. Wähle `hold`, `orbit`, `approach`, `depart`, `cross` oder `crane`. `yaw`, `pitch`, `sweep`, `roll` und `fov` stehen in Grad. `travel` steuert bei seitlichen und vertikalen Fahrten die Weglänge in Motivradien, bei Zu- und Rückfahrt den relativen Abstand. `bias` verschiebt das Ziel im Bezugssystem des Ankers.

```yaml
- id: shot-001
  frames: 72
  note: Beide Instrumente über die Bewegung der Zeiger einführen.
  auto: {target: head:vu-l, mode: cross, bias: [.038,.021,0], radius: .072, travel: 1.55, yaw: -31, pitch: 16, fov: 34, fill: .82, iris_mm: 4.7}
```

Bei `auto` berechnet der Compiler eine eigene Hochformatlinse. Überschreibe sie bei Bedarf mit einem separaten `portrait`-Move. Ein rotierender Anker dreht die Kamera mit. Nutze für einen festen Blick auf eine rotierende Spule den unbewegten Anschluss der Maschine.

Für den [Aufdruck einer Akte](../../../docs/Beschriftung.md) verwende `dossier:label` und kontrolliere auch `label_left` und `label_right`. Eine Nahaufnahme bei `design` schützt diese Punkte automatisch. Prüfe `print_checks` im Quer- und Hochformat. Sichte mindestens Anfang, Mitte und Ende der Einstellung auf Kontrast und Bewegungsunschärfe. Die Spitze eines Bleistifts erreichst du über `pencil:tip`.

Nutze im [Lesesaal](../../../docs/Lesesaal.md) die Ziele `hall:center`, `hall:shelves`, `hall:index`, `hall:left_window`, `hall:right_window` und `hall:entrance`. Für die Details prüfe in `room_checks` je Format die schwächste Stelle `weakest` und am Fenster `court_minimum`. Bei `room_visibility` kontrolliere das genannte Filmbild. Der Test misst die geometrische Sicht durch die Öffnung. Sichte die Spiegelung in der Scheibe gesondert.

## Vergleich nach einer Änderung am Set

Bei gleicher Fahrt und geändertem Material oder Modell verwende `design` oder `stage` mit `--cameras-from` und dem vorherigen `stage.json`. Behalte Bildrate, Ziele und Zeitplan bei. Für Berichte aus Meridian 0.6.0 muss der frühere Ordner `sets` neben dem Bericht liegen.

```powershell
.\studio.cmd stage board.yaml --cameras-from .work\vorher\stage.json --out .work\nachher --json
```

Prüfe `ok`, `cameras_from_sha256` und die `camera_sha256` beider Formate je Einstellung. Bei Verdeckung stehen im Kamerabericht unter `landscape.failure` oder `portrait.failure` das erste betroffene Setbild, der Pflichtpunkt, das Hindernis und die Trefferposition in Metern. Behebe die Ursache oder plane eine eigenständige Variante mit neuer Kamera. Vergleiche gerenderte Proben bei identischer Zeit, Qualität und Beleuchtung. Die Prüfung gilt für die ganzzahligen Bilder. [Weltenbau](../../../docs/Weltenbau.md) beschreibt den Ablauf.

Bei einer Maßkorrektur kann der Zielanker mitwandern. Soll die Kamera am bisherigen Ort bleiben, übernimm `--cameras-from` mit `--lock-mounts`. Halte bei früheren Fassungen als `0.6.1.dev6` den Ordner `sets` daneben bereit. Prüfe `locked_mounts` für beide Formate und alle Kameraprüfsummen. Bewegliche Ziele und animierte Schärfepunkte bleiben an ihre Bewegungen gebunden. Beurteile zusätzlich die Schärfe am verschobenen Motiv. Ein unveränderter Fokus kann jetzt davor oder dahinter liegen. [Beispiel mit Messpunkten](../../../docs/See.md#den-pfosten-versetzen)

Bei einem A/B-Vergleich mit Bewegungsunschärfe spiele vor dem Render beide Sets durch. Nutze zum Beispiel `camera-check A/shoot/stage.json B/shoot/stage.json --samples 21 --shutter 90 --json`. Ersetze beide Werte durch das geplante Aufnahmeprofil. Behalte je Bericht auch den Ordner `sets`. Prüfe bei Exitcode 3 die betroffene Kamera und `first_difference` im [Belichtungsvergleich](../../../docs/Weltenbau.md#kamerafahrten-während-der-belichtung-prüfen).

## Manuelle Kamera

Gib unter `camera.keys` mindestens Anfang und Ende mit `t` von 0 bis 1, `eye`, `aim` und vertikalem `fov` an. Über `eye_on` und `aim_on` können Auge und Ziel verschiedene Bezugssysteme verwenden. Standardfokus ist die Entfernung zum Ziel. Gib bei einer Schärfeverlagerung `focus_m` an jedem Key an. `iris_mm` ist der Eintrittspupillendurchmesser. Reduziere ihn bei zu starker Unschärfe. Setze `subject` für die Prüfung des projizierten Motivankers. Für Hochformat ist ein eigener Satz `portrait.keys` erforderlich.

```powershell
.\studio.cmd inspect projects\orbital --frame 398 --portrait --json
.\studio.cmd check projects\orbital --portrait --strict --json
.\studio.cmd preview projects\orbital --profile draft --portrait --out .work\hoch.jpg --json
```

Kontrolliere auf der Übersicht Anschnitte, Rollsprünge, Scheinbewegungen, Geometrie vor dem Motiv und den Übergang in die nächste Einstellung. Eine korrekte Projektion des Zielpunkts sagt wenig über verdeckte Gesichter oder Schriften aus. Öffne kritische Einzelbilder, passe den kleinsten betroffenen Kamerabereich an und prüfe beide Formate erneut.

## Probiere einen Blickwinkel aus

Mit `scout` lassen sich Fahrten für eine schon definierte Einstellung testen. Beginne mit einem normalen Objekt. Ohne expliziten Radius schätzt der Code den Mittelpunkt und den Radius über die Bewegung. Für ein Detail nutze einen Anker mit `--radius`. Mit `--include` gehören weitere Objekt-IDs zum Motiv.

```powershell
.\studio.cmd scout projects\orbital --shot shot-004 --subject liner --yaw 55 --pitch 20 --fov 29 --fill 0.94 --out .work\fahrt.yaml --variant .work\variante --json
.\studio.cmd preview .work\variante --cache projects\orbital\.meridian --shots shot-004 --profile draft --out .work\fahrt.jpg --json
.\studio.cmd preview .work\variante --cache projects\orbital\.meridian --shots shot-004 --profile draft --portrait --out .work\hochfahrt.jpg --json
```

Wähle für den Vorschlag eine neue Datei und für die Variante ein freies Verzeichnis. `--arc` begrenzt die Abweichung vom bevorzugten Azimut je Seite. Vergleiche die belegte Bildfläche, die freie Sicht und die geschätzte direkte Beleuchtung der sichtbaren Dreiecke. Die Suche prüft höchstens sieben Zeitpunkte auf Verdeckung und die Kamerawege über alle Bilder. Achte beim Abspielen besonders auf dazwischenliegende Verdeckungen und Achssprünge zwischen den Schnitten. Der ausgegebene Take lässt sich in `studio/direct.yaml` übernehmen. Für ein eigenständiges Storyboard übertrage die beiden Bewegungen in `auto` und `portrait`.

## Gemeinsam über mehrere Schnitte planen

Bei einem neuen Set arbeite zuerst mit `schema coverage`. Nutze `source: board` und `slots`, wenn CoreSlopper die Zeiten liefert. Ohne Board gilt `source: brief` mit `frames` und `note` je Take. Eine Variante einer vorhandenen Szenenfolge verwendet `source: scene`. Bestimme pro Einstellung mindestens `shot` und `target`. Setze `left_of` für eine vorgeschriebene Bewegungsachse. Nenne weitere Teile des Motivs in `include`. Verfügt das Set noch über keine Kameras, sind `board` und `brief` die passenden Wege.

```powershell
.\studio.cmd coverage projects\orbital --brief projects\orbital\studio\coverage.yaml --out .work\zweite-regie --json
.\studio.cmd preview .work\zweite-regie --profile draft --cache projects\orbital\.meridian --out .work\zweite-regie.jpg --json
```

Prüfe die Auswahl über `coverage.json` und das Kontaktblatt beider Richtungen. Übernimm `takes.yaml` nur, wenn der Inhalt zum Board passt. Bei `blocked` prüfe die in den abgelehnten Einstellungen genannten Hindernisse. Lies für Bedingungen und Grenzen `docs/Kamerafolgen.md`.

## Fahrt und Schärfe getrennt planen

Kontrolliere die [Schärfe am Motiv](../../../docs/Abnahme.md#schärfe-am-motiv-messen) mit `proof --phase motion` und `kind: focus` vor der Beleuchtungsprobe. Nutze `metric: coc_px` mit der Bildhöhe der Lieferung für die Größe des Unschärfekreises und `plane_error_m` für den Abstand zur Schärfeebene. Prüfe bei einem Schärfewechsel beide Ebenen vor und nach dem Übergang. Ein fast geschlossener Blendenkreis kann die Fahrt unsichtbar machen. Sieh das Motiv in der Maske und einer Filmprobe an.

Setze bei einem vorbeifahrenden Motiv `lock_eye_at: 1` für die Basis am Endpunkt des Zielankers. In `mode: hold` schwenkt der Blick mit, während das Stativ am Ort bleibt. Bei einer Fahrt steuert `window` den normierten Bereich, in einer Partitur steuert `move_beats` den lokalen Beatbereich. Plane die Schärfe auf einen eigenen Anker mit `focus.target`, optionalem `source` und `focus_beats` oder `focus.window`. Kontrolliere beide Entfernungen und eine Zwischenlage mit positiver Blendenöffnung. `proxy` zeigt den geometrischen Ausschnitt. Die Schärfentiefe wird im Filmrenderer beurteilt.

Für `score`, `story` und `coverage` kannst du unter `portrait` den Ausschnitt mit `radius`, `bias`, `fill`, `yaw`, `pitch`, `fov` oder `iris_mm` anpassen. Ergänze bei Bedarf `must_see` und erhöhe `safe_margin` für Motive am Bildrand. Grundbewegung, Zeitpunkt und gemeinsame Sichtbedingungen bleiben erhalten. Prüfe beide Fassungen wie in `docs/Kamerafolgen.md`.

Die Kamerasuche tastet eine sehr kleine Silhouette bei Bedarf dichter ab. Prüfe bei verdeckter Schrift die Ausrichtung, den Abstand und die tatsächlich zusammengehörenden Teile in `include`. Halte den entscheidenden Schriftanker unter `must_see`. Der Suchbericht zählt feinere Proben unter `refined_frames`.

Für [Bildpositionen](../../../docs/Bildaufteilung.md) gib in `screen.at` den normierten Start und bei einem Schwenk in `screen.to` das Ende an. Links oben ist der Ursprung. Verwende `basis: anchor`, wenn der Motivanker selbst eine Markierung treffen soll. Der Standard `aim` berücksichtigt den Zielversatz. Erhalte mit `portrait.screen` den eigenen Ausschnitt der zweiten Kamera. Prüfe in `stage.json` für beide Kameras die Projektionen unter `shots[].lenses`, die Sicht der entscheidenden Anker unter `must_see` und die Schärfe. Bei `screen_position` kollidiert die Position mit einer festgelegten Fahrt. Ändere nur mit passender Regievorgabe die Fahrt. Ein Zielpunkt kann hinter einem Objekt liegen, obwohl die Projektion stimmt.

Für eine [Größenvorgabe](../../../docs/Bildgroesse.md) gib in `span.anchors` zwei sichtbare Messpunkte an, in `span.width` ihren Pixelabstand geteilt durch die Bildbreite und in `span.frame` den lokalen Messzeitpunkt. Für das Hochformat verwende `portrait.span`. Wähle im Regieauftrag pro Ansicht entweder `radius` oder `span`. Die Suche löst den Abstand für die gesamte Fahrt. Bei `span_width` prüfe die Vorlage und eventuell festgelegte Kameras. Wechsle für eine gesperrte Fahrt die Kamera nur nach ausdrücklicher Regieanweisung.

Für eine frühere Aufnahme im selben Studio verwende [shot-guide](../../../docs/Anschluss.md) mit dem absoluten Quellbild, `--target` und optional `--span A B`. Wähle mit `--into` den Zieltake. Prüfe anschließend bei `span_checks` die tatsächlich gelösten Längen und `lens_trials`. Bei `adapt_lens: true` dürfen nach einem erfolglosen Versuch andere Bildwinkel geprüft werden. Soll der Winkel unverändert bleiben, setze den Schalter in beiden Strecken auf `false` und gib die Kamerawerte vor.

Beim [Nachdreh](../../../docs/Nachdreh.md) am selben Ort kombiniere diesen Regieeintrag mit `design --set-from`. Die zweite Aufnahme kann sich in Dauer, Position im Schnitt und Brennweite unterscheiden. Wenn der Auftrag nur die Aufstellung festlegt, lass die Kameras frei wählen.

Kläre beim Wechsel eines Aufdrucks, welches Merkmal den Schnitt trägt. Bei `set.dossier@1` misst `label_left` bis `label_right` die ganze Zeile. Für die Wiedererkennung derselben Mappe miss `border_left` bis `border_right`. Für gleiche Schrifthöhe miss `cap_top` bis `cap_bottom`. Verfolge die gewählte Strecke und prüfe den übrigen Bildrand in beiden Formaten.
