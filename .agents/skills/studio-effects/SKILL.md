---
name: studio-effects
description: "Direct deterministic rain, tyre spray, water runoff, haze, steam, smoke, dust and sparks in Meridian with timed emitters, moving nozzles, HDR scattering and camera checks. Nutze diesen Skill für Regen, Spritzwasser, Abfluss, Dunst, Dampf, Rauch, Schwebstaub und Funken an räumlichen Quellen oder für die Sichtprüfung eines wichtigen Details in einer Wolke."
---

# Meridian · Wasser, Luft und Partikel

<!--STUDIO_ROOT-->

Lies `docs/Partikel.md` und bei Wasser oder Dunst `docs/Wasserwerk.md`. Verwende im Studio-Stamm `.\studio.cmd` oder in der Python-3.12-Umgebung `python studio.py`. Hole den Datenvertrag mit `schema effect --json`. Lege nur Effekte an, deren Ursprung und Zeitpunkt sich aus dem Auftrag ergeben.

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

## Regen unter Dach und auf Fahrzeugen

Fordere für den zeitlichen Anschluss in einem [Folgeboard](../../../fixtures/laststop/return.yaml) mit `rain_after: {lark: 0}` den laufenden Regen an. Setze den Namen des Sets ein und gib die Pause in Sekunden an. Nutze `--match` und `--carry`. Prüfe Tropfenfall, Wellen und Laufspuren am Glas. Bleibt ein Rad am Schnitt in Bewegung, führe beide Shots im selben Set innerhalb einer Produktion. Die Bewegungsdaten für Sprühnebel und verdrängtes Wasser werden nur dort fortgeschrieben.

Lass `proof --phase motion` vor dem ersten Render den [Regenschutz im Grundriss](../../../docs/Abnahme.md#regenschutz-geometrisch-kontrollieren) messen. Lege je eine Fläche in einem geschützten und einem offenen Bereich fest. Nutze `kind: rain` mit `maximum: 0` für trockene Orte und `minimum: 1` für Bereiche unter freiem Himmel. Mit einer weiteren Probe direkt vor einem Fahrzeug erkennst du, ob es die Regenbahn während der Fahrt abschirmt. Beispiel in `fixtures/laststop/shelter.yaml`.

Wähle `environment.rain` für Niederschlag. Lege eine Box in Weltmetern mit `center` und `size` an. Berücksichtige Boden, Dach, Kameravorfeld und den Weg gegen den Wind. `wind` enthält die X- und Z-Geschwindigkeit, `speed` die positive Fallgeschwindigkeit in m/s. `mm_per_hour` steuert die Menge, `scattering` die Sichtbarkeit im Licht und `wetness` den Wasserfilm. Wähle die Auflösung der Abschattung nach der kleinsten wichtigen Dachkante. Der Schatten fällt entlang des Windes. Prüfe bei verdeckter Kamera außen, innen und direkt unter der Kante. Das Verfahren simuliert keine Ableitung durch Dachrinnen.

Für verdrängtes Wasser und Spritzer setze `wakes` an die Naben im unverdrehten Halterahmen. Nutze je Reifen den realen Radius, die Breite und den seitlichen Versatz. Prüfe Auflage auf ebener Straße, Spritzfächer vor dem Halt und ihr Abklingen danach. `layby.pavement@1` und die vier Kontakte unter `fixtures/laststop/lark.yaml` zeigen die Kopplung. Der Wasserstand in einer Pfütze ist eine eigene Oberfläche. Für Abfluss aus einem Anschluss nutze `runoff`.

## Wasser und Volumen

1. Lade `schema venue --json` und `describe works.wash@1 --json`. Für Wasser genügen ein fester Auslass, eine freie waagerechte Bodenfläche und eine gemessene Ablaufkante. Eine Referenz mit Maßstab und sichtbarer Rinne hilft bei der Einrichtung. Bitte bei einem fremden Set um konkrete Maße, wenn sie sich aus den räumlichen Daten nicht ermitteln lassen.
2. Lege `environment.runoff` im Set an. Nimm die Position des tatsächlichen Anschlusses aus dem aufgelösten Set. Bei `place` bezeichnet `at` die Umrissmitte, der lokale Ursprung kann davon abweichen. Gib `drain` in Weltmetern, `start_s` und `duration_s` in lokalen Sekunden an. Wähle `drain_normal` in Richtung der Rinne und `fall_m` höchstens so tief wie der freie Schacht. Lass Hindernisse aus dem Fließweg.
3. Verwende `fixtures/pump-water.yaml` als Ablaufbeispiel. Verifiziere in `inspect` die Position des Auslasses sowie `inlet_l`, `retained_l` und `drain_l`. Nach dem ersten Kontakt muss die zugeführte Menge mit der Summe der beiden anderen Werte übereinstimmen. Rechne nach Ende der Emission die Fallzeit hinzu.
4. Aktiviere `environment.medium_shadows` für dichte Dampf- oder Rauchwolken, `environment.haze` für eine begrenzte Schicht Luft. Setze `light_gain` nur bei `sparks` ein. Entferne eine als Platzhalter dienende Blitzlampe, falls das Funkenlicht sie ersetzt. Prüfe mindestens den Kontakt vor, während und nach dem Aufleuchten. Die Lichtwirkung ist direkt, der indirekte Cache bleibt unverändert.

## Gewitter

Trenne einen Lichtimpuls von einem sichtbaren Blitz. Für einen sichtbaren Kanal gib im Storyboard etwa „Um Sekunde 2 zuckt ein verzweigter Blitz am Himmel“ an. Im Set löst `visible_flashes` dieselbe Suche für ausdrücklich genannte Wetterzeiten aus. Lies `lightning` und `review` im Bericht. Wenn die Kameras keinen gemeinsamen Himmel zeigen, erhalte die freigegebenen Kameras und melde das fehlende Motiv. Prüfe Hauptimpuls und Nachleuchten in beiden Formaten. Die [Anleitung](../../../docs/Blitz.md) beschreibt die Prüfaufnahme und den festen Verlauf bei vorgegebenen Weltkoordinaten.

## Nach dem Regen

Trenne neue Tropfen, verbleibende Nässe und Windwellen. Die [Aufnahme am See](../../../docs/See.md) zeigt den Ablauf. Mit `environment.rain.end.at_s` setzt du das Ende auf der Wetteruhr. Kontrolliere mit `inspect` die Zeit und die Oberflächennässe vor, während und nach dem Ende. Prüfe bei `haze.reflections` auch den Horizont im Spiegelbild. Ein gestoppter Schauer darf weder frische Tropfen noch neue Einschlagringe erzeugen.
