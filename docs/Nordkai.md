# NORDKAI · Mit Musik, Kamera und wiederkehrenden Sets drehen

[Der Ablauf](../fixtures/nordkai/arrival.yaml) erzählt in sechs Einstellungen von einem Zug, der seinen Bahnsteig erreicht. Das Schlussbild zeigt einen Koffer, der draußen bleibt. Die beiden Formate bekommen eigene Kameras. Ein vollständiger Durchlauf erzeugt 300 Bilder pro Format bei 24 Bildern pro Sekunde.

**Das Studio nimmt einen Auftrag als Daten entgegen.** Ein Agent kann diesen Auftrag aus einem Storyboard schreiben. Er übernimmt die gestalterische Auswahl, sichtet die Referenzen und entscheidet, welche Elemente zusammengehören. Meridian baut die Geometrie, prüft Kameras, berechnet Zeit und Licht und rendert lokal. Die folgenden Beispiele benötigen weder einen Modellzugang noch fremde Aufnahmen.

## Schneller Einstieg

Arbeite im Studio-Stamm nach der [Einrichtung](../README.md). Prüfe nach jedem Schritt Exitcode und `ok`. Wähle einen neuen Zielordner. Die ersten vier Studio-Befehle arbeiten ohne GPU. Für die stumme Variante lässt sich direkt `fixtures/nordkai/arrival.yaml` verwenden. Der optionale Musterautor schreibt eine eigene Klavierstimme und synthetische Fahrgeräusche als WAV sowie eine vollständige Kopie des Auftrags.

```powershell
$N = ".work/nord"
$C = "$N/cache"
.\studio.cmd doctor --cpu --json
.\.venv\Scripts\python.exe -m tools.nordkai --out "$N/Partitur"
.\studio.cmd cues "$N/Partitur/arrival.yaml" --json
.\studio.cmd stage "$N/Partitur/arrival.yaml" --out "$N/Drehplan" --cache $C --json
.\studio.cmd produce "$N/Drehplan/production.yaml" --plan-only --strict --cache $C --json
$S = "$N/Drehplan/sets/terminal"
.\studio.cmd doctor --json
.\studio.cmd proxy $S --out "$N/Probe" --height 360 --gpu-duty 45 --cache $C --json
.\studio.cmd mix "$N/Probe/proxy.mp4" "$N/Partitur/nordkai.wav" --out "$N/Probe-Ton.mp4" --json
```

Öffne `Drehplan/Plan.html` für Raumgrenzen und Sichtfelder. Sieh in der bewegten Probe auf Zeiger, Fahrt, Türen und Schnitte. `proxy` arbeitet mit den tatsächlichen Dreiecken, einem Schattenbild der Sonne und vereinfachter Schattierung. Es verwendet die Kamera in der Mitte des Verschlussintervalls. Für die Lichtabnahme und den Schärfezug sind Aufnahmen aus dem Filmrenderer nötig.

## Zeitplan und Handlung

Beat null ist die erste musikalische Marke. Alle Bereiche in den Filmspalten sind vorne eingeschlossen und hinten offen.

| Einstellung | Film | Beats | Prüfbild |
| --- | --- | --- | --- |
| zeit | 0–30 | 0–2 | Die Uhr steht fünf Sekunden vor dem Minutenwechsel. |
| einfahrt | 30–90 | 2–6 | Die Kamera schwenkt von einem festen Standpunkt aus mit. |
| bremsen | 90–135 | 6–9 | Bei Bild 120 steht der Wagen. Gleichzeitig steht der Sekundenzeiger oben. |
| einstieg | 135–210 | 9–14 | Das Signal ertönt bei 135. Die Türen fahren von Bild 150 bis 180 auseinander. |
| blick | 210–255 | 14–17 | Der Fokus verlagert sich von Bild 214 bis 244 auf den Griff des Koffers. |
| koffer | 255–300 | 17–20 | Die Kamera umkreist das gleiche Gepäckstück. |

Mit `schema score --json` erhält ein Agent den vollständigen Vertrag. In einem Storyboard mit `music` geben die Einstellungen ihre Länge in `beats` an. Das bestehende [Storyboard mit Bildern](Szenenbau.md) funktioniert weiterhin. Der folgende Ausschnitt zeigt den Takt und eine schnittübergreifende Bewegung.

```yaml
music:
  bpm: 96
  audio: nordkai.wav
  marks: {halt: 8, chime: 9, release: 10, open: 12}
  actions:
    - {world: terminal, object: motor, start: 0, end: 8, pos: [0,0,15], curve: brake}
    - {world: terminal, object: left, start: 10, end: 12, pos: [-.665,0,0], curve: ease}
    - {world: terminal, object: right, start: 10, end: 12, pos: [.665,0,0], curve: ease}
```

- **Zeitquelle.** Wähle `bpm` mit optionalem `offset_s` oder streng steigende `times_s` in Sekunden einschließlich der Schlussgrenze. Ein Auftakt vor Beat null gehört zur ersten Einstellung. Zwischen zwei angegebenen Schlägen werden Bruchteile linear interpoliert.
- **Rundung.** Zuerst wird jede absolute Zeit als Bruch berechnet, dann auf das nächstgelegene Bild gerundet. Bei Gleichstand gewinnt das spätere Bild. Jeder Schnitt braucht mindestens zwei Bilder. `cues` meldet die Grenzen und Rundungsfehler in Millisekunden. `marks` dienen der Ansicht und Prüfung. Die Aktionen nennen die Zeit explizit.
- **Objekte.** `music.actions` verwendet absolute Beats. Das gleiche Set muss für die gesamte Aktion aktiv bleiben. `pos` und `rot` sind Zielwerte relativ zur Grundpose im lokalen System. Nach dem Ende bleibt die Pose erhalten. Bei einem zweiten Vorgang desselben Objekts gib die nächste Zielpose an. Die Bewegung kann mehrere Kameras verbinden.
- **Kamera und Fokus.** `move_beats` und `focus_beats` liegen innerhalb der jeweiligen Einstellung. Ein Fenster, das genau am Schnitt schließt, landet auf dem letzten sichtbaren Bild. Für `hold` entfällt das Fahrfenster. `lock_eye_at: 1` fixiert die Kamerabasis an der letzten Position des Bezugspunkts. Das Ziel bleibt beweglich. In einer normalen Szene beschreibt `window: {start: 0.1, end: 0.9}` den entsprechenden normierten Zeitbereich.
- **Optik.** `focus: {source: motor:view, target: bag:handle}` mit `focus_beats: [.25,2.25]` verschiebt die Schärfe in Dioptrien. Die Entfernung ist die Tiefe entlang der Blickachse. Wähle ein positives `iris_mm`, damit die Änderung sichtbar ist. Ein Fokuspunkt hinter der Linse scheidet aus.
- **Partikel.** `start` und `stop` von `shots[].effects` sind lokale Beats, das Ende ist exklusiv. `life` und `warmup` behalten die Einheit Sekunden, `rate` beschreibt Teilchen pro Sekunde.
- **Kurven.** `brake` erreicht die Endlage mit Geschwindigkeit null, `launch` beginnt im Stillstand und `ease` bremst an beiden Rändern. `linear` fährt gleichförmig. Auf einem direkt geschriebenen `path` bestimmt der jeweilige Zielschlüssel die ankommende Kurve. Ohne Angabe verwendet ein normaler Pfad weiterhin PCHIP.

## Eine eigene Aufnahme als Taktquelle

```powershell
.\studio.cmd schema score --json
.\studio.cmd rhythm "$N/Partitur/nordkai.wav" --fps 24 --out "$N/Taktprobe" --json
```

Ein vorliegender Schnittplan oder gemessene Zeiten haben Vorrang. Bei unbekanntem Tempo schätzt `rhythm` aus spektralen Änderungen ein gleichmäßiges Pulsraster. Die Suche prüft 60–180 BPM, ein bekannter Wert lässt sich mit `--bpm` von 40 bis 240 vorgeben. Die Startphase wird geschätzt. Prüfe `detected`, den ersten Schlag, die Alternative bei halbem oder doppeltem Tempo und den Schlusspunkt. `pulse_score` ist ein Korrelationsmaß. Eine Taktart, ein musikalischer Auftakt oder eine inhaltliche Handlung lassen sich daraus nicht sicher ableiten.

Bei `detected: true` enthält `music.yaml` einen **Vorschlag zum Einfügen** ins Storyboard. Lege dieses neben die WAV oder passe `music.audio` relativ zum Storyboard an. Der Vorschlag endet bei der Aufnahmedauer. Ordne die in `beats` gezählten Intervalle vollständig den Einstellungen zu. Wenn `audio_fits` falsch ist, bereite die Datei im externen Schnitt bildgenau vor. Das Studio fügt weder Stille ein noch ändert es die Wiedergabegeschwindigkeit. Bei `detected: false` bleibt ein Bericht, ein Agent sollte das Timing selbst angeben. Für Rubato oder Tempowechsel nutze bestätigte Schlagzeiten und das [zweite Beispiel](../fixtures/nordkai/early.yaml).

Ein lokaler Mix ist optional. Er muss eine PCM-WAV mit einem oder zwei Kanälen, 16, 24 oder 32 Bit und 8 bis 192 kHz sein. Die Dauer darf höchstens ein Sample von der Bildfolge abweichen. Die MIDI-ähnlichen Noten des Musterautors stehen nur in `tools/nordkai.py`. Das Studio erwartet fertige Tondateien.

## Kulissen und Maßstab

Einheiten sind Meter, Y geht nach oben. Änderungen an Farben und Abständen erfolgen in [hall.yaml](../fixtures/nordkai/hall.yaml). `catalog` und `describe rail.motor@1` liefern die vollständigen Parameter und Anker. Wiederkehrende Teile behalten bei gleichem Seed und gleichen Parametern ihre Geometrie.

| Element | Zusammenbau und Prüfpunkte |
| --- | --- |
| `hall.vault@1`, `hall.suspension@1` | Gleiche Felderzahl `bays` und Traufhöhe `eave` wählen. Jedes Feld misst 5,4 m in Z. Die Halle braucht eigenen Boden. |
| `rail.platform@1`, `rail.track@1` | Die Plattform wächst vom Rand in +X. Die zweite Seite dreht um 180°. Den Schienenkopf 1,10 m unter der Bahnsteigoberkante setzen. |
| `rail.motor@1` | Front in +Z, Drehpunkt auf Schienenhöhe. Bei `opening: true` zwei `rail.leaves@1` mit identischer Lackierung an `motor:doors` montieren. Die drei Türpaare auf der +X-Seite haben einen gemeinsamen Hub. |
| `rail.axle@1` | Je ein Radsatz an `axle-0` bis `axle-3`. Mit `motion: {type: axle, radius: .45}` ergibt sich die Drehung aus dem Z-Weg des angetriebenen Wagens geteilt durch den Radius. Der Wagen fährt auf einem geraden lokalen Z-Pfad. Für eine abgestellte Garnitur das Rad ohne Bewegung einsetzen. |
| `street.clock@1`, `street.second@1` | Zifferblatt über `hour` und `minute` setzen. Die Sekundenzeiger an `hand` und `reverse` drehen mit −6°/s um die lokale Z-Achse. Stunden- und Minutenzeiger bleiben fest. |
| `city.block@1`, `street.kiosk@1`, `street.sign@1` | Häuserfront und Ausgabefenster zeigen in +Z. Die Fassaden bilden Hintergrundkulissen ohne eingerichtete Wohnungen. Für Schrift die erlaubten Zeichen aus `describe` verwenden. |
| `street.bench@1`, `street.bin@1`, `press.paper@1` | Die Fußpunkte liegen bei Y = 0. Die Zeitung auf `seat` oder `counter` legen. |
| `luggage.cart@1`, `luggage.case@1` | Gepäck an `deck` befestigen. `face`, `handle`, `lift` oder `tag` je nach Bildaussage wählen. |

Ein Licht unter `environment.panels` kann mit `attach` auf einem Objekt oder Anker sitzen. Position und Ziel sind dann lokal. Eine bewegte Leuchte darf beim Vorberechnen der Halle keinen ortsfesten Lichtfleck einbrennen. Das direkte Licht folgt der Montage. Der Reflexions- und Beleuchtungsaufwand von automatisch gesetzten Scheiben entfällt bei Flächen außerhalb des Bildfelds.

### Zweiter Dreh mit denselben Bauteilen

```powershell
$F = ".work/frueh"
.\.venv\Scripts\python.exe -m tools.nordkai --early --out "$F/Partitur"
.\studio.cmd stage "$F/Partitur/early.yaml" --out "$F/Drehplan" --cache $C --json
.\studio.cmd proxy "$F/Drehplan/production.yaml" --edit --out "$F/Probe" --height 360 --gpu-duty 45 --cache $C --json
.\studio.cmd mix "$F/Probe/proxy.mp4" "$F/Partitur/fruehschicht.wav" --out "$F/Probe-Ton.mp4" --json
```

[Frühschicht](../fixtures/nordkai/early.yaml) wechselt vom [Depot](../fixtures/nordkai/depot.yaml) zum [Markt](../fixtures/nordkai/market.yaml). Der blaue Wagen steht in einer kürzeren Halle. Im Schaltkasten stecken Bauteile aus dem Wasserwerk. Vor dem Kiosk steht ein [Postrad](../fixtures/nordkai/studio/prefabs/postrad.yaml). Der [kleine Baukasten](../tools/postrad.py) zeigt, wie ein Agent aus Rohren, Ringen und Platten eine eigene Baugruppe mit wiederholbaren Abmessungen erzeugt. Die vorliegende YAML funktioniert ohne diesen Autor. Laternen, Poller und Verteiler stehen in [district.yaml](../fixtures/nordkai/studio/prefabs/district.yaml).

Bei mehreren Drehorten akzeptieren `proxy` und `anchors` mit `--edit` die Produktionsdatei. `--shots shot-002` wählt dann die zweite Einstellung im Film. Die Bildnummern beziehen sich auf den Schnitt. Für die Masken erhalten Objekte den Namen des Sets als Präfix, etwa `shop/motor` oder `plaza/kiosk`. Getrennte Set-Uhren, Wiederholungen und harte Schnitte bleiben erhalten.

Die vier Einstellungen umfassen 151 Bilder. Der Schalter schließt bei Bild 12. Der Wechsel auf den Markt erfolgt bei Bild 75, die Fahrt um den Kiosk beginnt bei Bild 112. Das Postrad besteht aus 211 Teilen. Nach der Auflösung der Baugruppen enthält das Depot 84 und der Markt 422 Objekte. Mit den folgenden Einstellungen entsteht der zweite Vergleich einschließlich beider Bildrichtungen und der zugehörigen Masken.

```powershell
$Edit = "$F/Drehplan/production.yaml"
$Q = @("--profile", "preview", "--samples", "24", "--rays", "192", "--height", "720", "--atlas", "2048", "--gpu-duty", "45")
.\studio.cmd produce $Edit --out "$F/Film" --cache $C @Q --crf 14 --strict --json
foreach ($suffix in @("", "-Hoch")) {
    $camera = @()
    if ($suffix) { $camera = @("--portrait") }
    .\studio.cmd proxy $Edit --edit @camera --guides --height 360 --near 0.16 --far 42 --out "$F/Referenz$suffix" --gpu-duty 45 --cache $C --json
    .\studio.cmd guides "$F/Referenz$suffix" --mask "shop/power-001-body,shop/motor,plaza/post-001-crank" --out "$F/Maske$suffix" --json
    .\studio.cmd anchors $Edit --edit @camera --reference "$F/Referenz$suffix" --out "$F/Anker$suffix" --cache $C --cached-only @Q --extra "11,14,24,44,58,87,98,125,133" --json
}
Copy-Item -LiteralPath tools/early-compare.yaml -Destination "$F/Regie.yaml"
.\studio.cmd compare "$F/Regie.yaml" --out "$F/Regie.html" --json
.\studio.cmd compare "$F/Regie.yaml" --out "$F/Vergleich.html" --measure --json
.\studio.cmd probe "$F/Referenz" --frame 87 --pixel 320 180 --json
```

In der [Vergleichsansicht](Referenzpaket.md) zeigt der Kanal „Maske“ auch die jeweiligen Kindobjekte. Prüfe am Übergang von Bild 74 auf 75, dass die Bewegungsspur über den Ortswechsel hinweg ungültig ist. Die Filmstills stammen aus dem Cache des obigen Filmauftrags. Mit `--cached-only` bricht das Studio bei einer Lücke oder einem abweichenden Profil ab.

Bei 640 × 360 Pixeln im Querformat liegt der letzte Messpunkt auf `plaza/post-001-flap`, der Klappe der Ledertasche. Die Tiefe liegt bei rund 1,596 m. Öffne `Vergleich.html`, springe mit der dritten Einstellung zum Postrad und gehe bis Bild 87. Mit **P** lässt sich derselbe Punkt im Browser prüfen.

## Fertiger Film

```powershell
.\studio.cmd produce "$N/Drehplan/production.yaml" --out "$N/Film" --cache $C --profile master --samples 48 --rays 512 --atlas 2048 --gpu-duty 45 --crf 14 --hdr --strict --json
```

Die Beispielproduktion liefert einen Browserfilm mit Ton pro Format und mit `--hdr` zusätzlich eine horizontale HEVC-Fassung mit 10 Bit und PQ. Der Player in `Film/Studio.html` verwendet SDR. Die langen Renderläufe sind über denselben Auftrag mit identischem Profil und Cache fortsetzbar. Wähle zum schnellen Einstieg `--profile preview` ohne überschreibende Qualitätsparameter. Die Zahl der Abtastungen und das HDR-Flag gehören zum Cache-Schlüssel.

Mit `--gpu-duty 45` fügt Meridian zwischen Samples, Lichtblöcken und Vorschaubildern Pausen ein. Die Zahl ist ein prozentualer Zeitanteil. Die tatsächliche GPU-Auslastung kann kurzzeitig darüber liegen. Geräteeinstellungen und Bilddaten bleiben unverändert. Ohne Option läuft die Berechnung ohne eingeplante Pausen.

Die [Anleitung für Referenzdaten](Referenzpaket.md) ergänzt die Produktion um Tiefenbilder, Bewegungsvektoren, Masken, Referenzbilder und eine interaktive Vergleichsansicht.

## Fotostudien

Die [Halle am Hackeschen Markt](https://www.bahnbilder.de/bild/deutschland~s-bahnen-und-regionalstadtbahnen~s-bahn-berlin-stationen/734726/die-bahnsteighalle-des-s-bahnhofes-berlin-hackescher.html) diente als Orientierung für Bogenrippen, Fensterhöhe und Bahnsteigmaßstab. Bei der Gestaltung des Wagens halfen die [historischen Züge der Berliner S-Bahn](https://sbahn.berlin/das-unternehmen/fahrzeugpark/historische-zuege/), [Ansichten der Triebwagenfronten](https://www.bahnbilder.de/name/galerie/kategorie/deutschland~e-triebwagen--94-80-~br-0-475-et-165-dr-275-s-bahn-berlin.html) und [Maßangaben zum ET 165](https://de.wikipedia.org/wiki/DR-Baureihe_ET_165). Bahnhof, Anschriften, Fahrzeug und Ton sind eigene Entwürfe. Die Fotos dienen der Anschauung und sind im Paket nicht enthalten.
