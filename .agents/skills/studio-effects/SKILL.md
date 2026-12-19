---
name: studio-effects
description: "Direct deterministic steam, smoke, dust and sparks in Meridian with timed emitters, moving nozzles, HDR scattering and camera checks. Nutze diesen Skill für Dampf, Rauch, Schwebstaub und Funken an räumlichen Quellen oder für die Sichtprüfung eines wichtigen Details in einer Wolke."
---

# Meridian · Partikel

<!--STUDIO_ROOT-->

Lies `docs/Partikel.md`. Verwende im Studio-Stamm `.\studio.cmd` oder in der Python-3.12-Umgebung `python studio.py`. Hole den Datenvertrag mit `schema effect --json`. Lege nur Effekte an, deren Ursprung und Zeitpunkt sich aus dem Auftrag ergeben.

1. Wähle `steam` für ausströmenden Dampf, `smoke` für eine länger aufsteigende Rauchfahne, `dust` für kleine schwebende Partikel in einem Volumen oder `sparks` für schnell abkühlende Funken. Notiere Emissionszeit, Wind, Maßstab und gewünschtes Verhalten nach dem Schnitt. Diese Modelle berechnen keine Strömung um Wände.
2. Binde die Quelle über `attach` an einen realen Anschluss. Prüfe mit `describe ASSET --json` die positive Richtung und die Ausdehnung. Nutze `pos` und `rot` als lokale Korrektur. Lege bei Staub ein Quellvolumen über `extent` und bei schon vorhandenem Staub einen Vorlauf über `warmup` fest. `velocity` ist lokal, `wind` gilt in der Welt.
3. Verwende eindeutige Namen. In `stage` gehören `effects` zur Einstellung und verwenden deren Bildnummern. In `scene.yaml` gelten absolute Bildnummern des Sets. `stop` ist exklusiv. Der Rest einer Wolke bleibt bis zum Lebensende sichtbar. Lass die Uhr bei einer Rückkehr ins Set weiterlaufen. Prüfe zeitliche Sprünge bei einer neuen Folge gesondert.
4. Lege den wichtigen Bildpunkt in `must_see` auf die sichtbare Oberfläche. Setze bei Bedarf `safe_margin` und `min_transmission`. Wenn Dampf eine Beschriftung verdeckt, ändere Emissionszeit, Blickwinkel, Luftzug oder Dichte. Prüfe anschließend die Bedeutung im Bild erneut.
5. Baue einen Drehplan. Überprüfe `Plan.html` im Bildfeld und `stage.json` unter `shots[].lenses`. Prüfe bei `inspect` den lokalen Zeitpunkt vor dem Ausstoß, währenddessen und danach. Stelle sicher, dass Ort, Teilchenzahl, Ausbreitung und Abklingen plausibel sind. Die Sichtprüfung besteht aus Geometrie und einer Schätzung der Lichtdurchlässigkeit.

```powershell
.\studio.cmd stage fixtures\pump-story.yaml --out .work\ventil --json
.\studio.cmd inspect .work\ventil\sets\intake-hall --frame 92 --json
.\studio.cmd inspect .work\ventil\sets\intake-hall --frame 102 --json
.\studio.cmd inspect .work\ventil\sets\intake-hall --frame 114 --json
```

Bei einem beauftragten Bildtest mit `studio-render` und `studio-review` zusätzlich Verdeckung, Helligkeit, Unschärfe und Flackern in zwei aufeinanderfolgenden Bildern prüfen. Bei einer reinen Planung ohne Render enden. Benenne offene Grenzen bei Glas, Volumenschatten, Reflexionen und physikalischen Kollisionen.
