---
name: studio-lighting
description: "Use to light a Meridian scene with sun, planet, switched circuits, headlights or area emitters, compare GI options, bake lighting and assess highlights in SDR, PQ and linear EXR."
---

# Meridian · Licht und HDR

<!--STUDIO_ROOT-->

Arbeite aus dem Studio-Stamm. Vergleiche mindestens ein helles Detail, eine abgeschattete Fläche und einen Gegenlichtblick. Halte Kamera, Abtastung und Zeit gleich. Wähle die Lichtrichtung anhand der Schatten der realen Referenz.

## Beleuchtung

- `environment.sun` zeigt von der Oberfläche zur Sonne. Die Länge ist unerheblich, der Nullvektor ist unzulässig. `sun_rgb`, `fill`, `ambient` und `panels[].radiance` sind lineare RGB-Tripel. `sky` ist eine hexadezimale sRGB-Farbe. Erhöhe Schattenlicht nur mit nachvollziehbarer Quelle.
- Für einen Planeten verwende `ground` und `clouds` als zwei gepinnte `texture`-Referenzen mit 2:1-Seitenverhältnis. `direction` zeigt zum Zentrum. `altitude_km` und `radius_km` bestimmen die scheinbare Größe. Prüfe den Terminator gegen die Sonnenseite der nahen Objekte.
- Setze bis zu 16 einseitige rechteckige Lichtquellen als `panels`. `pos` und `aim` definieren Lage und Richtung, `size` die Seiten in Metern. Passe Lichtgröße und Abstand an die Schattenbreite an. Eine sichtbare Leuchte benötigt eigene Geometrie. Siehe `projects/bandmaschine/studio/scene.yaml`.
- `exposure` und `ev` einer Kamera addieren sich in Blendenstufen. `bloom` streut einen Anteil des Bildlichts. Ein heller Saum ersetzt keine indirekte Beleuchtung.

## Schaltbares Licht und Regen

Verknüpfe eine sichtbare leuchtende Fläche und ihre Lichtkarte mit derselben `environment.circuits`-ID. Trenne Gehäuse und leuchtendes Objekt. Bis zu vier Stromkreise teilen sich die Geometrie, jeder erhält einen eigenen Lichtanteil. `initial` ist die Anfangshelligkeit. `switches` am Shot verwenden relative ganzzahlige Bilder und `level`. `step` schaltet mit Beginn des bezeichneten Bildes, `linear` ermöglicht eine Blende. Prüfe die Röhre, den indirekt beleuchteten Empfänger und das Spiegelbild genau einen Frame vor und beim Wechsel. Kontrolliere eine unabhängige Lichtquelle als Vergleich. Ist das Spiegelbild auf einer ebenen Fläche wichtig, gib im Shot `reflector` mit `receiver` und bei Bedarf lokalem `point` und `normal` an. Nur bei sichtbarer Quelle lässt sich aus einem Steuerraster ein Suchbereich für das Spiegelbild berechnen. Sieh die Reflexion und die Quelle direkt vor, bei und nach dem Schalten an.

Bei Scheinwerfern gilt `cone_deg` für die beiden vollen Öffnungswinkel. `specular` dämpft den Glanz der Lichtkarte, falls die Leuchte bereits sichtbar modelliert ist. `reflected_lights` berücksichtigt direkte Beleuchtung am zweiten Treffer. `haze.local_lights` gibt Lichtkarten eine Wirkung in der Luft. Siehe `docs/LastStop.md`.

## Schätze Rechenaufwand und Rauschen

- Wenn eine kleine sichtbare Leuchtfläche fleckiges indirektes Licht erzeugt, teste [zusätzliche Flächenproben](../../../docs/Leuchtflaechen.md). Setze `sample_emitters: true` in der Vorgabe für `design` oder unter `environment` in der Szenenquelle. Vergleiche zwei getrennte Projekte mit identischem Seed, Kameraweg und Renderprofil. Lies `emissive_triangles` im Bericht von `bake` und beurteile in `preview` die angestrahlte Fläche, einen verdeckten Punkt und einen Hintergrundbereich. Protokolliere die zusätzliche Rechenzeit. Bei gleichem Zeitbudget prüfe auch die Basis mit mehr Pfaden. Die Option wirkt innerhalb des jeweiligen lokalen Strahlbaums.

```powershell
.\studio.cmd bake projects\orbital --rays 256 --json
.\studio.cmd frame projects\orbital --frame 308 --gi hybrid --rays 256 --samples 24 --out .work\kontakt.png --json
.\studio.cmd frame projects\orbital --frame 308 --gi path --rays 256 --samples 96 --out .work\pfade.png --json
.\studio.cmd frame projects\orbital --frame 308 --profile master --out .work\kontakt.exr --json
```

`baked` verwendet vorberechnetes indirektes Licht pro Vertex. Bewegliche Teile werden separat in der Endlage angenähert. `hybrid` prüft zusätzlich Kontakte zwischen bewegten und festen Körpern bis 3,5 m. `path` verfolgt die diffuse Streuung für die aktuelle Pose mit bis zu zwei Oberflächenwechseln. Direkte Sichtbarkeit und Glanz werden pro Teilbild ausgewertet. Für kleine, bewegliche Lichtempfänger und wechselnde Verdeckungen vergleiche `path` mit genügend Samples.

EXR enthält belichtetes lineares RGB vor der Filmkurve. Nutze `--hdr` beim Filmexport für einen separaten PQ-Master. Verifiziere Spitzen, dunkle Bereiche und Tonwerte zusätzlich auf einem geeigneten Display, wenn eine verbindliche HDR-Abnahme verlangt ist. Siehe `docs/Renderer.md`.

## Pumpenhalle und bewegte Lichtquellen

Lies `docs/Wasserwerk.md` und `docs/Partikel.md`. Nimm vor der Lichtabstimmung Blickrichtung, Einfallsseite, Abstand zur Wand und das Motiv auf. Referenzen aus demselben Winkel helfen, Glanz und Schatten zu trennen. Setze `environment.haze` nur in der benötigten Weltbox. Prüfe mit einer Gegenlichtaufnahme und der Gegenrichtung, ob die Konturen erhalten bleiben. Bei `medium_shadows` können Wolken Licht auch außerhalb des Kamerabilds abfangen. Ein Funken mit `light_gain` erzeugt direktes Licht pro Zeitprobe. Prüfe es am Empfänger, etwa am lackierten Schalthebel. Halte den übrigen Aufbau konstant und dokumentiere zusätzliche Lichtkarten für gesonderte Detailaufnahmen.

Bei Gewittern prüfe das Licht zuerst am Gegenstand, dann den sichtbaren [Blitz](../../../docs/Blitz.md) und dessen Reflexion. Für die Stärke der Beleuchtung nutze `strength`, für den Kanal `bolt.radiance`. Bei einer neuen Einstellung hält `stage --match` die einmal gewählte Richtung fest. Prüfe vor und nach dem Hauptimpuls die HDR-Spitzen und die Konturen.
