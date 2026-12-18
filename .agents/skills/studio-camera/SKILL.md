---
name: studio-camera
description: "Use for automatic camera moves, manual lens keyframes, subject tracking, depth of field, collision checks and 9:16 reframing in Meridian Studio."
---

# Meridian · Kamera

<!--STUDIO_ROOT-->

Lies `.\studio.cmd schema move --json` und prüfe mit `compile` die Objektmaße. Beschreibe je Schnitt den ersten und letzten Bildinhalt, die Blickführung und das entscheidende Ereignis.

## Automatische Kamera

Gib unter `auto` einen existierenden Zielanker, einen einschließenden Radius in Metern und die gewünschte Füllung der schmalen Bildachse an. Wähle `hold`, `orbit`, `approach`, `depart`, `cross` oder `crane`. `yaw`, `pitch`, `sweep`, `roll` und `fov` stehen in Grad. `travel` steuert bei seitlichen und vertikalen Fahrten die Weglänge in Motivradien, bei Zu- und Rückfahrt den relativen Abstand. `bias` verschiebt das Ziel im Bezugssystem des Ankers.

```yaml
- id: shot-001
  frames: 72
  note: Beide Instrumente über die Bewegung der Zeiger einführen.
  auto: {target: head:vu-l, mode: cross, bias: [.038,.021,0], radius: .072, travel: 1.55, yaw: -31, pitch: 16, fov: 34, fill: .82, iris_mm: 4.7}
```

Bei `auto` berechnet der Compiler eine eigene Hochformatlinse. Überschreibe sie bei Bedarf mit einem separaten `portrait`-Move. Ein rotierender Anker dreht die Kamera mit. Nutze für einen festen Blick auf eine rotierende Spule den unbewegten Anschluss der Maschine.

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
