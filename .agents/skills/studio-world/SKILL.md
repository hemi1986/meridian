---
name: studio-world
description: "Use for a new scene or a layout change in Meridian Studio. Lege Weltachsen, metrische Maße, Setgrenzen, bewegliche Teile, Anschlüsse und Kontinuität als deklaratives Objektmodell fest."
---

# Meridian · Szenenbau

<!--STUDIO_ROOT-->

Entwirf eine zusammenhängende Welt im Studio-Stamm. Nutze `docs/Ablauf.md`, `docs/Vertraege.md` und `.\studio.cmd schema story --json`. Starte von einer leeren Datei, wenn das Motiv von den vorhandenen Beispielen abweicht.

## Raum und Kontinuität

- Bestimme aus einer belastbaren Größenangabe mindestens ein Referenzmaß. Notiere Schätzungen getrennt. Nutze Meter, Sekunden, Grad, eine rechtshändige Welt mit +Y nach oben und +Z zur Vorderseite. Lokale Transformationen folgen X, Y, Z. Eine Drehung um +Z bewegt +X nach +Y.
- Bestimme Vorder-, Mittel- und Hintergrund sowie mindestens einen freien Weg für die Kamera. Plane Randansichten, reflektierte Rückseiten und den Platz für Bewegungen ein. Verwende getrennte Maßstäbe nur dort, wo sie ausdrücklich angegeben sind, etwa Kilometer im Planetenmodell.
- Gib jedem wiederkehrenden Objekt eine stabile ID. Nutze `attach: eltern-ID:anker`, lokale `pos` und `rot` statt kopierter Weltkoordinaten. Frage die vorhandenen Anker mit `describe` ab. Fixiere einen Objekt-Seed, wenn Varianten beim Umbenennen erhalten bleiben müssen. Ein Objekt mit beweglichem Vorfahren bleibt beweglich.
- Mache den Objektzustand über Schnittgrenzen hinweg eindeutig. Bei einem wiederverwendeten Set wechselt die Kamera. Für einen echten Ortswechsel eignen sich getrennte Projekte und einzelne Clips.

## Viele Bauteile platzieren

Lies `docs/Baugruppen.md` und `fixtures/console.yaml` für wiederverwendbare Teile. Nutze `schema assembly` für die Angaben einer Szene und `schema prefabs` für eine Bibliothek im Projekt. Ein Objekt mit eigener Bedeutung bekommt einen Namen und eigene Anschlusskoordinaten. Wiederholte Untergruppen wie Sitzreihen, Fensterrahmen oder Verschraubungen brauchen einen lokalen Ursprung und feste IDs je Teil. `grid` und `ring` nutzen die XY-Ebene, `scatter` die XZ-Ebene. Lege für Streuung einen Radius um das gesamte Teil und gesperrte Rechtecke an. Prüfe Kontakt und Durchdringungen zwischen Gruppen im Bild.

Erhalte die IDs der Anordnungen über alle Schnitte. Ziele bei Nahaufnahmen auf den sichtbaren Teil wie `plugs-004-base`. `compile` gibt die aufgelösten Namen aus. `freeze` schreibt einen getrennten, unabhängigen Stand. Belasse die editierbaren Baugruppen und ihre Bibliothek im Quellprojekt.

## Bau und Abnahme

```powershell
.\studio.cmd catalog --json
.\studio.cmd describe station.terminal@1 --json
.\studio.cmd validate projects\orbital --json
.\studio.cmd compile projects\orbital --json
.\studio.cmd inspect projects\orbital --frame 288 --json
.\studio.cmd check projects\orbital --json
```

`compile` liefert die lokalen Geometriegrenzen je Objekt, Dreiecke, Materialien und die aufgelöste Szene. Prüfe die Weltmatrizen über `inspect`. Vergleiche Achsen, Abmessungen, Auflagepunkte und Abstände. Fehlende Anker und Zyklen sind Eingabefehler. Korrigiere sie in der Quelldatei. Prüfe Durchdringungen und frei schwebende Gegenstände zusätzlich im Bild. Die durchgehende Kollisionsprüfung der Greifer deckt nur den eingebauten Andockmechanismus ab.

Gib an die Kamera die Objekt-IDs, Zielanker, ungefähren Motivradien, freie Richtungen und Aktionsfenster weiter.
