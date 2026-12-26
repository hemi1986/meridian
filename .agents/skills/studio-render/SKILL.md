---
name: studio-render
description: "Use when rendering frames, contact sheets, a full silent master, HDR10 HEVC, EXR or restarting an interrupted Meridian render. Beschreibt Profile, Cache, Kosten und Ausgabeprüfung."
---

# Meridian · Rendern

<!--STUDIO_ROOT-->

Arbeite im Studio-Stamm. Prüfe mit `doctor` den tatsächlichen OpenGL-Treiber sowie FFmpeg und mit `plan` Laufzeit und Bildzahl. Verwende unter Windows `.\studio.cmd` und sonst `python studio.py` in der eingerichteten Umgebung. Nutze `--json` und werte `ok` sowie den Exitcode aus.

Wenn die Grafikkarte freibleiben soll, nutze für reine Planung `doctor --cpu`. Für eine Filmprobe mit ausdrücklich bereitgestelltem Mesa lies [Softwarebetrieb](../../../docs/Softwarebetrieb.md) und verwende `--llvmpipe doctor --json`. Achte auf `gpu` mit `llvmpipe` und setze den Schalter vor jeden Render- und Statusbefehl der CPU-Reihe. Bei einem Fehler halte die Grafikkarte weiter frei. Lade keine Bibliotheken aus Szenen, Bildvorlagen oder zugelieferten Filmprojekten.

Die [Grafikkartenmiete](../../../docs/Grafikkartenmiete.md) kostet Geld und lädt den Projektordner auf einen fremden Rechner. Zeige dem Nutzer die Auswahl aus `tools.vast offers` und lass ihn die Grafikkarte und einen Höchstbetrag festlegen. Verwende `tools.vast render` erst danach. Prüfe die Rechte an den Referenzen, beginne mit wenigen Bildern und kontrolliere am Ende, dass `ok` wahr und die Miete beendet ist.

## Proben

```powershell
$p = 'projects\orbital'
.\studio.cmd validate $p --json
.\studio.cmd check $p --strict --json
.\studio.cmd preview $p --profile draft --out .work\board.jpg --json
.\studio.cmd frame $p --frame 308 --profile master --samples 24 --out .work\test.png --json
.\studio.cmd frame $p --frame 308 --profile master --samples 24 --out .work\linear.exr --json
```

Öffne die Probe. Prüfe Bildwirkung und Freigabe der Motive. Miss einen repräsentativen Satz aus Totale und Nahaufnahme mit dem Zielprofil. Berücksichtige beim freien Speicher die Zwischenbilder und bei `--hdr` zusätzlich die komprimierten 10-Bit-Daten. `--height` bezeichnet die kurze Kante. `--rays` ist ein Vielfaches von 64, `--samples` steuert räumliche und zeitliche Abtastung und `--shutter` den Öffnungswinkel in Grad.

## Fortsetzen und ausliefern

```powershell
.\studio.cmd render $p --profile master --frames 0:12,288 --json
.\studio.cmd status $p --profile master --json
.\studio.cmd run $p --profile master --strict --out .work\fertig --json
.\studio.cmd run $p --profile uhd --hdr --strict --out .work\film-4k --json
```

Verwende nur die gewünschten Ausgaben. Für Hochformat füge `--portrait` hinzu und wähle einen eigenen Ausgabeordner. Die Endgrenze von `--frames` ist exklusiv. `--shots shot-002,shot-003` wählt ganze Einstellungen. Bei Abbruch wiederhole `run` mit identischen Optionen. `resume` verhält sich wie `render`. Beide füllen fehlende Bilder auf. Nur `run` führt den gesamten Prüfablauf aus. `--force` ist für eine bewusst verlangte Neuberechnung.

Dauert eine einzelne Aufnahme länger als die typischen freien Rechenfenster, verwende für diese Reihe `--checkpoint-samples 4` und behalte den Schalter bei der Wiederaufnahme bei. Kontrolliere `sample_cache.restored_samples` und die Zahl der fertigen Bilder getrennt. Bei `passes` sind die zusätzlichen Puffer von dieser Sicherung ausgenommen. [Unterbrochene Belichtung](../../../docs/Renderer.md#unterbrochene-belichtung) beschreibt die Kosten und die Gültigkeit.

Teilt sich die Produktion den Rechner, kann die aufrufende Regie mit `--pause-file PFAD` eine [Pause](../../../docs/Renderer.md#auf-anforderung-pausieren) anfordern oder mit `--work-limit N` eine Zahl weiterer Lichtdurchgänge und Kameraproben zulassen. Bei Exitcode 75 protokolliere `reason`, `work` und `next`. Warte auf die Freigabe des Aufrufers. Verändere seine Signaldatei nie. Setze mit demselben Cache, Gerät und Profil und mindestens einer Pausen- oder Sicherungsoption fort. Vermeide `--force` und enge Wiederholungsschleifen.

Für ein gemeinsam genutztes System kann `--min-free-mib N` die nächste Einheit bei zu wenig verfügbarem RAM ablehnen. Plane Platz für die laufende Einheit und das Speichern ein. Bei `low_memory` prüfe `work.memory` und lasse den Rechner für das andere Projekt frei. Bei `memory_unavailable` kläre zuerst die angegebene Ursache. Der [Schwellwert](../../../docs/Renderer.md#arbeitsspeicher-für-ein-anderes-projekt-freihalten) bezieht sich auf den Arbeitsspeicher. Eine eigene Freigabe und Begrenzung der GPU bleibt davon unabhängig.

Änderungen an einer Kamera betreffen die zugehörige Einstellung im jeweiligen Bildformat. Änderungen an Objekten, Licht, globaler Zeitachse oder Rendercode können viele Einstellungen ungültig machen. Ein anderer `--cache` ändert den Speicherort. Verschiedene Qualitätsstufen oder Formate brauchen getrennte Lieferordner.

Bei einer unterbrochenen Lichtrechnung wiederhole denselben Auftrag mit identischem Cache, Gerät und Strahlenzahl. Das Studio nimmt gültige Blöcke unter `light/.parts` automatisch wieder auf. Prüfe den Fortschritt im Fehlerausgabestrom. Plane kurzzeitig Platz für die Zwischensummen und die vollständige Lichtkarte ein. [Lichtberechnung](../../../docs/Renderer.md#unterbrochene-lichtberechnung) beschreibt die Grenzen.

Prüfe `manifest.json`, `qa.json`, `review.jpg`, den stummen H.264-Master, optional den 10-Bit-PQ-Master und alle stummen Clips. Gib die Pfade an `studio-review` weiter. Ein Teilbereich ohne vollständige Lieferung ist ein Zwischenstand.

## Füge eine Tonspur für die Sichtung hinzu

```powershell
.\studio.cmd mix .work\cut\orbital.mp4 projects\orbital\audio\song.wav --out .work\film.mp4 --json
```

`mix` benötigt eine exakt passende Mono- oder Stereo-PCM-WAV und einen stummen Studio-Master. Das Bild bleibt beim Hinzufügen des AAC-Tons bitgleich. Für CoreSlopper bleiben die Clips stumm. Der dortige Schnitt nutzt die Spur einmal. Eine lokale Sichtungsseite entsteht mit `screen` nach dem Muster von `tools/hd.yaml`. Die Seite und alle dazugehörigen Filme bleiben im selben Ausgabebaum.

## Eine ganze Produktion rendern

Nutze für ein oder mehrere Sets `produce` gemäß `docs/Produktion.md`. Stelle `portrait` und `coreslopper` im Auftrag ein, die Bildqualität über die Befehlsoptionen. Für zwei Ausgabeformate und eine exakte WAV-Datei reichen `portrait: true` und `audio`. `--hdr` liefert zusätzlich den PQ-Master im Querformat. Beginne mit `--plan-only` und dann mit `--profile draft` in einem eigenen Ordner. Prüfe globalen Schnitt und lokale Zeitangaben in `production.json`. Für die fertige Lieferung muss `complete` wahr sein. Nach Abbruch wiederhole den Befehl. Die Zwischenspeicher liegen an den Quellsets.

## Bewegungsprobe und externe Steuerdaten

Nutze zuerst `proxy PROJEKT --height 360 --out PROBE --json` oder `proxy production.yaml --edit --out PROBE --json`. Für die alternative Kamera ergänze `--portrait` und verwende einen neuen Ausgabeordner. Auf einem gemeinsam genutzten Rechner schafft beispielsweise `--gpu-duty 45` Pausen zwischen Arbeitsschritten. Das ist ein Ziel für die Zeitaufteilung, keine garantierte Auslastungsgrenze.

Für eine Modellreferenz ergänze `--guides` und wähle zwei feste Entfernungen in Metern mit `--near` und `--far`. Prüfe zuerst einen kurzen Ausschnitt, die Dateigröße und die spätere Verwendung der Tiefenrichtung. `guides` prüft die gesamte Ausgabe auf der CPU. `anchors` verwendet dieselbe Quelle, Ausrichtung, Cache und Profilparameter wie der beauftragte Film. `--cached-only` verhindert zusätzliche Renderarbeit. Alle Aufrufe und Datenformate stehen in `docs/Referenzpaket.md`.

## Wiederholte Bauteile

Bei vielen gleichen starren Modellen, etwa Bänken oder Schwellen, miss mit `compile PROJEKT --instances --json` zuerst die mögliche Ersparnis in `instances.saved_bytes`. Diese Zahl betrifft die statische Rastergeometrie. Falls `enabled` wahr ist, vergleiche ein Bild mit und ohne `--instances`. Kontrolliere Schatten, Gebrauchsspuren, Emission und feine Kanten. Verwende die gewählte Variante durchgehend von `anchors` bis `resume` und `review`. Weiteres in `docs/Instanzen.md`.

## Separate Kanäle für die Nachbearbeitung

Bei einem Wunsch nach Masken, Z-Tiefe, Vorwärtsvektoren oder einzeln dosierbaren Effekten prüfe [Filmkanäle](../../../docs/Filmkanaele.md). Beginne mit `passes SET --frames LISTE --mask NAME --plan-only --json` und prüfe Platzbedarf sowie `selected` und `additive`. Für die Aufnahme denselben Befehl mit `--out ORDNER` anstelle von `--plan-only` und der vereinbarten GPU-Nutzung starten. Halte die Abtastung und die Kamerafassung konstant. Verwende `pass-view ORDNER --frame NR --out DATEI.html --json` für die lokale Sichtung und `mix-passes ORDNER --look DATEI.json --out ZIEL --json` für die volle Auflösung. Der Mix ist auf der CPU wiederholbar. Kontrolliere die EXRs. Die PNGs zeigen eine einfache SDR-Vorschau.

## Einzelbilder vor einem teuren Film

Falls ein Abnahmeplan vorliegt, nutze `studio-review` und `docs/Abnahme.md`. `anchors --proof REGELN` zieht zusätzlich zu den Schnittgrenzen Bilder vor und bei jedem geforderten Wechsel sowie Proben aus den Messfenstern. Für `response` werden alle drei Bilder angefordert. Ergänze mit `--extra` die künstlerisch wichtigsten Zwischenbilder. Bei identischem Profil, Projekt, Rendercode und Cache kann `produce` die fertigen Quellbilder weiterverwenden. Ist HDR beauftragt, aktiviere `--hdr` bereits für die wiederzuverwendenden Bilder. Die Prüfkopien aus `anchors` sind SDR-PNGs. Ein reiner Kontrolllauf mit abweichender Auflösung oder Abtastung hat einen eigenen Cache-Schlüssel.
