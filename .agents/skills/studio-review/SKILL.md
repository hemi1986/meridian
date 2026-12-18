---
name: studio-review
description: "Use for quality assurance, troubleshooting and acceptance of a Meridian render. Prüft Geometrie, sichtbare Bildfehler, Timing, Flackern, Inhalt und die tatsächlichen Ausgabedateien."
---

# Meridian · Bildprüfung

<!--STUDIO_ROOT-->

Stelle den genauen Renderbefehl aus den Einstellungen der Lieferung wieder her. Halte beim Lesen des Caches Profil, kurze Kante, Samples, GI-Modus, Strahlenzahl, Atlas, Format, Verschluss, Reflexionen und HDR-Auswahl gleich. Bewerte das tatsächlich dekodierte Ergebnis.

```powershell
$p = 'projects\orbital'
.\studio.cmd check $p --strict --json
.\studio.cmd status $p --profile master --samples 48 --rays 512 --json
.\studio.cmd review $p --profile master --samples 48 --rays 512 --out .work\luminanz.json --json
.\studio.cmd sheet $p --profile master --samples 48 --rays 512 --frames 238:242,286:290,323:326 --out .work\abnahme.jpg --json
```

## Bildprüfung

1. Kontrolliere Projekt, Auflösung, Bildrate, Bildzahl, Anzahl der Clips und Zeitbereiche gegen den Auftrag. Vergleiche SHA-256 der Dateien mit `manifest.json`. Prüfe insbesondere den letzten Frame und den ersten Frame nach jedem Schnitt. Prüfe die Hochformatkamera separat.
2. Prüfe bei `qa.json` die Warnungen, das Ergebnis je Shot, die Bewegungsstrecke, die Anzahl der Bilder außerhalb des Bildrands und bei Andockvorgängen Kontakt, Verriegelung, Drift und mechanische Freigängigkeit. Fehlende, beschädigte und flache Bilder erfordern eine Korrektur. Ein Helligkeitssprung kann eine beabsichtigte Spiegelung sein. Sieh die Nachbarbilder an.
3. Vergleiche mit der jeweiligen Referenz. Achte auf Verhältnis von Objekt und Umgebung, Maßstab der Oberflächen, Lichtrichtung, Verdeckung, lesbare Kennzeichen, Detailrauschen, Schattenkontakt, Schärfe und plausibles Gewicht der Bewegung. Spiele auch die Bewegung selbst ab. Bei verfügbarer Videoanalyse sieh mehrere zusammenhängende Intervalle an.
4. Ordne Probleme einer Ursache zu. Kontaktfehler gehören in Geometrie und Kinematik, springende Blickrichtungen in die Kamera, falsche Schattierung in Licht oder Material. Für ein unterabgetastetes Glanzlicht teste mehr Samples an zwei benachbarten Frames. Prüfe die betroffene Stelle nach der Korrektur und anschließend den gesamten Durchlauf.

Berichte Befunde mit Projekt, Shot, Frame, sichtbarem Symptom, Ursache, Korrektur und erneuter Prüfung. Trenne technische Prüfung von der kreativen Beurteilung. Bestätige eine HDR-Sichtabnahme nur nach Prüfung auf einem geeigneten Display.
