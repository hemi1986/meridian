---
name: studio-animation
description: "Use for choreography across shots, cloth simulation, flags, curtains, wind, walk cycles, mechanical sets, synchronized lights, camera, particles, 3D titles and docking in Meridian. Plane Fahnen, Vorhänge, Böen und Gruppeneinsätze mit gemeinsamen Zeitmarken."
---

# Meridian · Animation

<!--STUDIO_ROOT-->

## Eine Filmwelt dirigieren

Für koordinierte Hintergrundfiguren führt [studio-crowd](../studio-crowd/SKILL.md) durch `set.crowd@1`. Die Zeitpunkte unter `advances` sind absolute Filmbilder, die Spur jedes Objekts erscheint im Regieplan.

1. Lies [Choreografie](../../../docs/Choreografie.md) und `schema choreography --json`. Notiere aus dem Storyboard je Einsatz Ziel, Startpose, Endpose, Zeit, Kontakt und Kamerawinkel. Verwende eine Gesamtansicht mit Maßstab, ein seitliches Kontaktbild und bei Bewegungsreferenzen die Quellbildrate und die entscheidenden Bilder. Dokumentiere Annahmen bei fehlenden Ansichten.
2. Nutze `choreography` in Szene, Set oder Regie. Wähle `marks` relativ zum Schnitt für Ereignisse im Bild und absolute Setbilder für feste Einsätze. Fasse Teile mit `groups` aus einer Platzierung oder einer geordneten ID-Liste zusammen. Beschreibe `moves` ab lokalem Bild 0. Leite mit `stagger` und `reverse` eine Folge aus demselben Bewegungsablauf ab. Die [Parade](../../../fixtures/parade/studio/scene.yaml) zeigt zwei spiegelbildliche Lichtfächer.
3. Prüfe angelieferte GLBs mit `study` und `studio-actor`. Starte die erste Pose bei Bild 0. Verwende `stride_m` nur für einen vermessenen, am Ort laufenden Zyklus mit gerader lokaler Z-Bahn. Gib den Weg für den ganzen Zyklus an. Lege bei einer Gruppe den Versatz auf die Bahnen oder die späteren Clipwechsel. Prüfe, dass ein Stopp in eine plausible Standpose fällt. Für eine zusätzliche Geste oder einen Blick zur Seite lege eine reine Drehung mit `joint` auf den Clip.
4. Binde `lights`, `title_starts`, `effects` und `cameras` an dieselben Marken. Kontrolliere die aufgelösten Einsätze mit `plan PROJEKT --timing --timeline .work/Regie.html --json`. Bei Setproduktionen stehen die Quellmarken in `stage.json`. Prüfe einen kritischen Kontakt mit `inspect` und, falls nötig, derselben Bildnummer aus einer zweiten Perspektive mit `reframe`.
5. Verwende zur Übergabe die bearbeitbare Quelle samt referenzierten Modellen. Ergänze bei Bedarf `--film VIDEO.mp4` für die Regieansicht. Halte den relativen Pfad zum Film bei der Weitergabe stabil. Nach einem Umschnitt aktualisiere Zeitplan und Vorschau.

## Eine Übergabe inszenieren

Eine Requisite bleibt über die Schnittgrenzen hinweg dasselbe Objekt. Stelle sie auf eine eigene Bahn und führe die Hände der beiden Darsteller mit [`performance.reach`](../../../docs/Besetzung.md#eine-requisite-übergeben) an die Griffpunkte. Markiere im Drehplan den gemeinsamen Kontakt. Zeige das Loslassen und danach die Requisite in der empfangenden Hand.

## Fahnen und Vorhänge bewegen

1. Lies [Stoff im Wind](../../../docs/Stoff.md) und `describe set.cloth@1 --json`. Nutze eine Ansicht mit Maßstab für die Halter und bei einer Bewegungsvorlage die Windrichtung, Dauer und Auslenkung. Registriere ein freigegebenes flaches Motiv mit `ref-add --role print --bind`. Ohne Datei reicht `color`.
2. Setze den Ursprung oben links. Wähle `pin: left` am Mast, `top` an der Schiene oder `corners` mit `span` für Durchhang. Die Befestigung folgt `attach`. Halte Platz zur Wand und zu anderen Tüchern frei. Am Körper getragene Kleidung benötigt ein eigenes Verfahren.
3. Lege `environment.weather.wind` in Welt-X/Z fest. Für eine Reihe wie in [Morgenwind](../../../fixtures/wind/README.md) kombiniere `choreography.groups` mit `gusts` und `stagger`. Wähle den Windbeginn vor dem gewünschten Bild. Das Tuch reagiert verzögert.
4. Kontrolliere die Spur `cloth` mit `plan PROJEKT --timing --json` und die freien Enden mit `inspect PROJEKT --frame N --json`. Prüfe den kurzen Ausschnitt mit Bewegung einschließlich der Rückseite, wenn sie im Film sichtbar wird. Nutze `proxy` oder `render` für die Verformung.

## Schrift in der Welt animieren

1. Prüfe [3D-Schrift](../../../docs/Schrift.md) und `schema title --json`. Erfasse bei einem Referenzclip je Wort die Eintrittsrichtung, die anfängliche Drehung, das erste lesbare Bild und den Abgang. Besorge für ein festes Schild eine Ansicht der Montagefläche, die Größe in Metern und die Blickrichtung. Verwende eine freigegebene lokale Schrift über `ref-add --role font --bind` oder die mitgelieferte Grundschrift.
2. Setze `titles` in Szene, Set oder Regie. Wähle `by: word` für zusammenhängende Wörter und `by: letter` für eine Folge einzelner Buchstaben. Gib `max_width` passend zur freien Breite und `attach` relativ zum Träger an. Prüfe bei `compile` die Tiefe zur Front sowie Ober- und Unterlängen.
3. Berechne `enter.start` als Landebild minus `duration`. Nutze eine Liste der Startbilder für einzelne Zeitmarken oder `stagger` für gleichmäßige Abstände. `arc` legt die Abweichung vom geraden Weg auf halber Strecke fest. Ohne `exit` bleibt das Wort am Ziel.
4. Richte während des Anflugs die Kamera auf den Träger. Für die spätere Nahaufnahme wähle die aufgelöste Gruppe, etwa `name-02`. Besichtige vor dem Render die entfernte Pose, die Mitte des Flugs, die Landung und einen Gegenblick. Prüfe Lichtkreise, Schatten und die Haltezeit am dekodierten Film. Das [Beispiel](../../../fixtures/nova/studio/scene.yaml) lässt sich ohne zusätzliche Dateien rendern.

## Bewegungen einrichten

Lege vor der Programmierung die beobachtbaren Zustände, Achsen, Abstände und Zeitpunkte fest. Lasse die Rate und die absoluten Framegrenzen durch `plan` oder `slots` anzeigen. Verwende ganzzahlige, nullbasierte Frame-Indizes für Objektereignisse. Beim Retiming eines CoreSlopper-Boards prüfe die aufgelösten Ereignisse erneut.

Plane für eine Fahrt konkrete Hindernisse ein. `passage: {against: [gate, post]}` in einer Aktion liefert einen Vorschlag für `proof --phase motion`. `sweep` erfasst bei geraden Verschiebungen auch dünne Hindernisse zwischen Bildern. Für drehende Teile verwende `mode: samples` und passende `substeps`. Prüfe jedes angebundene Teil separat. Nutze den Grundriss und die Dreiecksnummern in `passage.witnesses`. Siehe `fixtures/laststop/passage.yaml` und `docs/Abnahme.md`.

## Wähle die Bewegung

- `spin` dreht mit `degrees_sec` um `axis`. `oscillate` verwendet `amplitude` und `phase` in Grad, `hz` und optional einen Anteil `harmonic`. Für sichtbare Zeiger, die einen bestimmten Ton verfolgen müssen, setze die tatsächlich gemessenen Ereignisse als Pfad.
- `path` benötigt eine streng ansteigende Liste `keys` aus `frame`, `pos` und `rot`. Außerhalb des Intervalls bleibt die letzte erreichbare Pose erhalten. Rotationen sind fortlaufende Eulerwinkel. Gib eine volle Umdrehung als 360 Grad an. Der Interpolator arbeitet pro Komponente und berechnet jede Zeit unabhängig.
- `roll` leitet die Drehgeschwindigkeit der Spule aus `speed_m_s` und `pack` ab. Gleiche die Wickelradien mit den beiden Einstellungen der Bandmaschine ab. Das kurze Beispiel hält die Radien konstant.
- `dock` benötigt `ship.cargo@1` oder `ship.ferry@1` am Anschluss `port-ID:face` eines `port.active@1`. Die lokale Grundpose ist null. Pro Port ist ein Anflug vorgesehen. Aus `from_m`, `align_m` und `final_m` entsteht eine monoton abnehmende Annäherung. Lege `start`, `align`, `final`, `contact` und `locked` in dieser Reihenfolge fest. Die Greifer folgen automatisch. Der Dockvorgang ist eine kontrollierte Kinematik.

```powershell
.\studio.cmd plan projects\orbital --json
.\studio.cmd inspect projects\orbital --frame 288 --json
.\studio.cmd check projects\orbital --strict --json
.\studio.cmd preview projects\orbital --frames 287,288,289,306,323,324,325 --out .work\lock.jpg --json
```

Prüfe für jedes Ereignis die vorherige, exakte und nächste Pose. Vergleiche seitlichen Versatz, Orientierung, Geschwindigkeit, Restabstand und anschließende Drift. Bei einem Dock kontrolliere `sweep_pairs` und `clear_pairs` sowie die Einfärbung der Anzeige in der Nahaufnahme. `inspect` gibt die Pose vor zeitlicher Belichtungsintegration zurück. Verwende `--shutter 0` für eine scharfe technische Einzelbildprobe.

## Über Schnitte und in die nächste Folge

Eine Bewegung, die zur Handlung einer Folge gehört, lässt sich direkt im Board festhalten. In `fixtures/laststop/board.yaml` beginnt der Wagen aus `initial.lark.pickup.pos`. Die erste Aktion fährt gleichmäßig, die zweite bremst über den Schnitt bis zur Zielpose. `actions` auf Boardebene nutzen absolute Filmbilder, `shots[].actions` relative Bilder. Die Endpunkte der Bewegungen sind sichtbar. Lasse keine Überlappungen für dasselbe Teil entstehen. Das bewegte Set muss während einer solchen Aktion durchgehend aktiv bleiben. Die Radrotation folgt der lokalen Z-Verschiebung einschließlich der Öffnungspose.

Steht der Wagen in der Folge, lasse die Fahrt im neuen Board weg. Fordere die Pose mit `requires` und gegebenenfalls das Licht mit `requires_lights` an. Verwende `stage --match VORFOLGE/stage.json --carry`. Ein dauerhaft in der Setdatei festgelegter `motion`-Pfad würde seine eigene Uhr neu starten. Prüfe die letzte und erste Matrix und bei Rädern auch die Orientierung. `proof` kann Weg und Drehung relativ zum Fahrzeug über einen ganzen Abschnitt messen.

## Fahrwege, Radsätze und Schaltpunkte

Ein Zielschlüssel kann die eingehende Kurve mit `curve` festlegen. Wähle `brake` für gleichmäßiges Abbremsen, `launch` zum Anfahren, `ease` für zwei ruhende Enden und `linear` bei konstanter Geschwindigkeit. NORDKAI verwendet einen Z-Pfad und `motion: {type: axle, radius: .45}` für passend montierte Räder. Bei feststehenden Fahrzeugen entfällt die Bewegung. Platziere Leuchten in lokalen Koordinaten mit `environment.panels[].attach`. Prüfe, dass sie dem Wagen folgen und beim Vorbeifahren kein Licht im Hintergrund zurücklassen.

Bei musikalischer Zeitbasis laufen die Objektaktionen auf der durchgehenden Uhr eines Sets. Prüfe nach `cues` mit `inspect` und einer Bewegungsprobe den Anfang, beide Seiten jedes Schnitts, die Endlage und das ruhende Folgeintervall. Der erste und letzte Zeitpunkt einer Aktion sind sichtbare Posen.

## Feuchte Spuren beim Abheben

Für einen Abdruck auf einer starren Ebene verwende [die Kontaktfläche](../../../docs/Abdruck.md). Übernimm `support` mit `inspect --pixel`, sobald der Punkt im Bild frei liegt. `source` ist die Kennung des aufsetzenden Objekts. In `fixtures/impression.yaml` bleibt nach dem Abheben der Metallnabe ein Ring auf der Werkbank. Lege die Aufnahmezeiten in der lokalen Zeit des Sets fest und prüfe auf der CPU `contact_frames`, `printed_cm2`, `sampled` und den Abstand zur Auflage. Lasse die Kamera im Anschluss lang genug auf der Spur stehen.
