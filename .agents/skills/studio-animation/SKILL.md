---
name: studio-animation
description: "Use for deterministic rigid-body motion, docking, roll rates, pivots, oscillations and timing in Meridian. Teste Posen vor und nach jedem Ereignis und sichere die mechanischen Übergänge ab."
---

# Meridian · Animation

<!--STUDIO_ROOT-->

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
