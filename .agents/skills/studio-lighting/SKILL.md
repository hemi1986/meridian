---
name: studio-lighting
description: "Use to light a Meridian scene with sun, planet, ambient or area emitters, compare GI options, bake lighting and assess highlights in SDR, PQ and linear EXR."
---

# Meridian · Licht und HDR

<!--STUDIO_ROOT-->

Arbeite aus dem Studio-Stamm. Vergleiche mindestens ein helles Detail, eine abgeschattete Fläche und einen Gegenlichtblick. Halte Kamera, Abtastung und Zeit gleich. Wähle die Lichtrichtung anhand der Schatten der realen Referenz.

## Beleuchtung

- `environment.sun` zeigt von der Oberfläche zur Sonne. Die Länge ist unerheblich, der Nullvektor ist unzulässig. `sun_rgb`, `fill`, `ambient` und `panels[].radiance` sind lineare RGB-Tripel. `sky` ist eine hexadezimale sRGB-Farbe. Erhöhe Schattenlicht nur mit nachvollziehbarer Quelle.
- Für einen Planeten verwende `ground` und `clouds` als zwei gepinnte `texture`-Referenzen mit 2:1-Seitenverhältnis. `direction` zeigt zum Zentrum. `altitude_km` und `radius_km` bestimmen die scheinbare Größe. Prüfe den Terminator gegen die Sonnenseite der nahen Objekte.
- Setze bis zu acht einseitige rechteckige Lichtquellen als `panels`. `pos` und `aim` definieren Lage und Richtung, `size` die Seiten in Metern. Passe Lichtgröße und Abstand an die Schattenbreite an. Eine sichtbare Leuchte benötigt eigene Geometrie. Siehe `projects/bandmaschine/studio/scene.yaml`.
- `exposure` und `ev` einer Kamera addieren sich in Blendenstufen. `bloom` streut einen Anteil des Bildlichts. Ein heller Saum ersetzt keine indirekte Beleuchtung.

## Schätze Rechenaufwand und Rauschen

```powershell
.\studio.cmd bake projects\orbital --rays 256 --json
.\studio.cmd frame projects\orbital --frame 308 --gi hybrid --rays 256 --samples 24 --out .work\kontakt.png --json
.\studio.cmd frame projects\orbital --frame 308 --gi path --rays 256 --samples 96 --out .work\pfade.png --json
.\studio.cmd frame projects\orbital --frame 308 --profile master --out .work\kontakt.exr --json
```

`baked` verwendet vorberechnetes indirektes Licht pro Vertex. Bewegliche Teile werden separat in der Endlage angenähert. `hybrid` prüft zusätzlich Kontakte zwischen bewegten und festen Körpern bis 3,5 m. `path` verfolgt die diffuse Streuung für die aktuelle Pose mit bis zu zwei Oberflächenwechseln. Direkte Sichtbarkeit und Glanz werden pro Teilbild ausgewertet. Für kleine, bewegliche Lichtempfänger und wechselnde Verdeckungen vergleiche `path` mit genügend Samples.

EXR enthält belichtetes lineares RGB vor der Filmkurve. Nutze `--hdr` beim Filmexport für einen separaten PQ-Master. Verifiziere Spitzen, dunkle Bereiche und Tonwerte zusätzlich auf einem geeigneten Display, wenn eine verbindliche HDR-Abnahme verlangt ist. Siehe `docs/Renderer.md`.
