---
name: studio-coreslopper
description: "Use when integrating Meridian and CoreSlopper. Liest das Projekt und Zeitanker, bindet footage oder eine mixed-Ebene, liefert stumme lokale Einzelclips mit Herkunftsbelegen und schützt vorhandenes Material."
---

# Meridian · CoreSlopper

<!--STUDIO_ROOT-->

Öffne im Studio-Stamm zuerst `docs/CoreSlopper.md`. Setze `$p` auf das Ziel mit `project.yaml`, `storyboard.yaml` und dem tatsächlich verwendeten Timing. Das Studio lädt weder Zugangsdaten noch eine Anbieter-API.

```powershell
$p = 'projects\orbital'
.\studio.cmd slots $p --json
.\studio.cmd schema direction --json
.\studio.cmd suggest $p --json
.\studio.cmd board $p --json
```

1. `slots` funktioniert bereits vor dem ersten Szenenentwurf. Lies Beschreibungen, Bildzahlen, Rate, Abmessungen, Dateiziele und Ebenen. Prüfe zusätzlich `style.yaml`, `characters.yaml` und die angrenzenden Schnitte. Arbeite an den freigegebenen `footage`-Positionen oder einer expliziten `footage`-Ebene eines `mixed`-Shots. Lasse andere Quellen und Overlays in CoreSlopper.
2. Halte die Quelle der Zeitanker fest. Verwende das wirksame Timing und bei gehaltenen Bibliothekszeilen die aufgelösten Cues in `studio/cues.json`. Lasse Sekunden, Offsets und Schnittgrenzen durch `Board` umrechnen. Die Endgrenze ist exklusiv.
3. Schreibe die Welt nach `studio/scene.yaml`. Entwirf für einen neuen Film eine eigene Szene. Erzeuge in `studio/direct.yaml` pro gewünschtem Schnitt genau einen Take in zeitlicher Reihenfolge. `lens` wählt eine definierte Kamera, `auto` beschreibt eine neue Fahrt. Bei `mixed` gehört der nullbasierte Index in `layer`. Ein Vorschlag von `suggest` richtet nur Slots aneinander aus. Prüfe die Motive vor der Übernahme.
4. Nutze `timing: stretch` bei gleicher Zahl von Quell- und Zielshots, um absolute Pfad- und Dockereignisse abschnittsweise umzurechnen. `timing: absolute` belässt die Bewegung auf der kompakt aneinandergehängten 3D-Zeitachse. Bei Lücken im Board plane den gewünschten Zeitsprung ausdrücklich ein.
5. Prüfe `board` und `check`. Alle Ziele müssen unterschiedlich sein und direkt unter `assets/footage` liegen. Für eine fremde Zielmappe zusätzlich `board --target` benutzen. Für ein neues, separates Board liefert `board --new --out` eine Datei mit absoluten Zeitankern. Prüfe Abschnittsnamen und Audio, bevor du diese im Zielprojekt verwendest.

```powershell
.\studio.cmd run $p --profile master --samples 48 --rays 512 --crf 14 --strict --out .work\cut --stage-to $p --json
.\studio.cmd publish $p --from .work\cut --target $p --json
```

Die zweite Zeile zeigt die getrennte, wiederholbare Übergabe einer vorhandenen Lieferung. Beide Wege schreiben nur lokale Dateien. Kontrolliere die fünf Beispielclips am Pfad aus dem Board, die Nachweise `.source.md` und `studio/receipts/*.json`. Bei geändertem oder fremdem Material erhalte die vorhandenen Dateien und wähle freie Ziele. Starte die projektübliche CoreSlopper-Validierung, wenn die CLI verfügbar ist. Unterscheide einen erfolgreichen Clip-Import vom fertigen Schnitt mit Ton und Overlays. Die portable Ausgabe bleibt stumm.

## Erhalte die Bildgestaltung

CoreSlopper 0.24.0 zoomt gewöhnliche `footage`-Clips und legt eine Farbfläche darüber. Wenn die Kamera schon im Render festliegt, verwende den lokalen Baustein `MeridianPlate` in `integrations/coreslopper/local/motion`. Die globale Vignette von CoreSlopper bleibt erhalten. `slots` erkennt diese Komponente. `motion.local.clip` benennt den horizontalen Clip. `motion.local.portrait` benennt bei Bedarf einen unabhängig gerenderten vertikalen Clip. Das Studio exportiert nur in die dazugehörigen Ziele.

Für einen eigenständigen Schnitt aus fertigen Einstellungen erzeuge ein neues, leeres Ziel unter einem bisher unbenutzten Pfad. Das folgende Beispiel setzt die erste Lieferung oben voraus.

```powershell
.\studio.cmd handoff $p --from .work\cut --track projects\orbital\audio\song.wav --out .work\schnittprojekt --json
```

`--vertical .work\hochformat` nimmt optional eine separate Lieferung mit identischer Zeitachse auf. Ohne `--track` bleibt die Ausgabe stumm. Dieser Befehl erzeugt ein neues durchgehendes Projekt mit symbolischen Schnittgrenzen. Verwende für ein bestehendes Storyboard mit Musik und fremden Szenen `publish`. Vermeide beim Einbinden der Komponenten, eine vorhandene lokale Registrierung zu überschreiben. Lies die Zusammenführung in `docs/CoreSlopper.md`. Prüfe Bild und Ton nach dem Rendern des Schnitts erneut.

Bei `handoff` entsteht ein internes Schnittprojekt. Prüfe `credits.json` bei produktiv übernommenen Medien. Die zweite Bildrichtung ist eine gleich lange Alternative. Eine öffentliche Kampagne mit eigenen Short-Einstiegen muss gesondert geplant werden. Im Test mit dem Pilotfilm waren beide Formate bei 24 Bildern pro Sekunde bild- und tonsynchron. Die zusätzliche Kodierung und die Randabdunklung sind im Vergleich mit dem Studio-Master sichtbar.
