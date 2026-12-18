---
name: studio-materials
description: "Use when a Meridian object looks synthetic, tiled, overly shiny, washed out or incorrectly textured. Wähle die passende Oberfläche, prüfe PBR-Kanäle, reale Kanten, Typografie und Abnutzung im finalen Bildmaßstab."
---

# Meridian · Materialien

<!--STUDIO_ROOT-->

Prüfe zuerst eine große Referenz derselben Oberfläche bei schrägem Lichteinfall. Lege fest, wo Metall freiliegt, wo Lack oder Isolierung darüber liegt und welche Teile regelmäßig angefasst werden.

## Zuordnung

- Nutze für `kit.solid@1` die Oberflächen aus `.\studio.cmd describe kit.solid@1 --json`. Angegebene Farben sind sechs hexadezimale sRGB-Ziffern ohne Raute. Setze sie in YAML in Anführungszeichen. Ein fester Weißabgleich erleichtert den Vergleich.
- Nutze bei importierten GLBs die metallisch-raue Materialdefinition des Modells. Grundfarbe und Emissionsfarbe sind Farbdaten. Rauheit, Metallanteil, Okklusion und Normalkarte sind Datenkanäle. Prüfe gedrehte Normalen und Nahtverläufe in Streiflicht. Eingebackene Schatten auf der Grundfarbe können bei neuer Beleuchtung doppelt erscheinen.
- Baue Fasen, offene Fugen, Anschlüsse, Griffe, Prägungen und alle Details, die die Silhouette oder den Schatten verändern, geometrisch. Halte Verschleiß und Kratzer im lokalen Koordinatensystem. Nutze das kleinste plausible Maß der Vorlage. Prüfe Schriftzeichen aus der finalen Kamera.
- Nimm Vorlagen für eine Oberflächenstudie als `material` auf. `texture` ist dem equirektangulären Planetenpaar vorbehalten. Importiere eigene Oberflächenkarten in dieser Version eingebettet in ein GLB.

## Probe unter identischen Bedingungen

```powershell
.\studio.cmd frame projects\orbital --frame 308 --profile master --samples 24 --out .work\greifer.png --json
.\studio.cmd frame projects\orbital --frame 308 --profile master --samples 24 --no-reflections --out .work\umgebung.png --json
```

Öffne beide Bilder. `--no-reflections` schaltet die Geometriestrahlen für Glanz aus, die Umgebungsnäherung bleibt aktiv. Vergleiche Metall und Lack am selben Rand, kontrolliere Flimmern in benachbarten Bildern. Ändere einen Parameter je Vergleich. Prüfe nach einer Korrektur immer auch die Totale und die bewegte Ansicht.
