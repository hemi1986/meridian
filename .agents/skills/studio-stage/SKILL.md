---
name: studio-stage
description: "Build new reusable Meridian sets and a portable multi-shot production from a storyboard. Use for calibrated reference images, automatic placement, story actions, camera checks, cutaways and episode continuity. Wenn ein Agent eine neue Szene aus einem Storyboard bauen, ein Set erneut verwenden oder einen Anschluss prüfen soll."
---

# Meridian · Szenenbau

<!--STUDIO_ROOT-->

Bei einem offenen Außenschauplatz (`unresolved_exterior`) prüfe, ob ein vorhandenes Set oder eine Vorlage aus `design-library` passt. Für eine Vorlage setze `setting` in der Regie und rufe `breakdown` mit `brief.json` und `--guide` erneut auf. Für eine eigene [Kulisse](../../../docs/Szenenbau.md) übernimm die verfügbaren Requisiten und lege Gelände, Abstände und Wege selbst fest. Prüfe die Kameraziele an jeder Einstellung.

Plane [Choreografie](../../../docs/Choreografie.md) über mehrere Einstellungen in `venue.yaml` oder in der Regie von `design`. Verwende für `marks` die Shot-IDs dieses Sets. Beim Wechsel in eine andere Welt pausiert die Setzeit. Lege bewegliche Teile an einem festen Sockel an und halte den Bewegungsraum frei. Vermeide konkurrierende Aktionen auf dem Board. Vergleiche die aufgelösten Marken in `stage.json` mit den Vorgaben.

Definiere [animierte Schrift](../../../docs/Schrift.md) unter `titles`. Verwende lokale Setbilder für den Flug. Bei einer automatisch platzierten Requisite nenne `attach` mit dem Anschluss, etwa `table:top`. Plane Raum für die gesamte Bewegung ein. Setze die Lichtwechsel in den Take. Kontrolliere die aufgelösten Gruppen-IDs und den Anschluss nach einem Schnitt.

Lies im [Szenenauftrag](../../../docs/Szenenauftrag.md) die Auflagen, gewünschten Einstellungen und offenen Platzierungen. Prüfe vor dem Dreh `ready`, dann `design Besetzung/breakdown.json --out Entwurf --json`, `staged` und beide Kamerapläne. Eine offene Position verschwindet erst nach einer begründeten Wahl in der Regie. Halte den gesamten Besetzungsordner mit den gebauten Modellen zusammen. Die Quellrezepte werden separat aufgehoben.

Übernimm nach der [Modellbeschaffung](../../../docs/Modellbeschaffung.md) den vollständigen Fundus über `design Fundus/breakdown.json --out Entwurf --json`. Prüfe `alignment` und `center_m` im Bericht. Die Einheit ist nach dem Import Meter. Bei `pivot: foot` liegt die unterste Aufstandsfläche am Ursprung. Vermeide doppelte Maßumrechnung. Nutze für einen gezielten Bildausschnitt ein explizites `bias` oder einen benannten Anschluss.

Für einen gelieferten [Modellfundus](../../../docs/Modellfundus.md) gib je Gegenstand die Begriffe als kurze wörtliche Phrasen, `on`, optional `anchor` und `mesh` unter `props` an. Verwende für die Dateipfade den Ordner der Regie als Bezug. Prüfe mit `design-library --guide Regie.yaml --json` die Maße, Anschlüsse und Herkunft. Wenn der Katalog unbenutzte private Dateien enthält, wähle vor dem vollständigen Prüflauf eine projektbezogene Auswahl. `design` liest nur ausgewählte Modelle.

Gib der [Selbstkontrolle](../../../docs/Selbstkontrolle.md) für jede kritische Einstellung die zusätzlich nötigen Objekte in `shots.ID.subjects`, den Mindestbildanteil und den verlangten Rand mit. Lege für bewusste Ausschnitte `whole: false` und `margin: 0` fest. Prüfe beide Formate bei einer Hochkantlieferung. Eine feste Kamera oder ein gesperrtes Set bleibt geschützt.

Überprüfe nach `design` die erkannten Wörter unter `analysis.beats`, die IDs und Maße in `props` sowie Auflage und Anzahl unter `objects`. Kontrolliere die Bildausschnitte der Druckflächen und die tatsächlichen Ziele je Einstellung. Mehrere Kopien haben dreistellige Endnummern. Übernimm für eine identische Wiederholung `brief.json` und die erzeugte `guide.yaml` mit den gepinnten Modellen. Prüfe die Kameras in beiden Formaten.

Für die automatische Erstausstattung verwende `design` nach [Weltenbau](../../../docs/Weltenbau.md). Arbeite mit dem gelieferten `brief.json` oder dem zeitlich gegliederten Markdown. Nutze `--guide` für Aufstellorte, Materialproben und Messstrecken. Archiviere den gesamten Entwurf mit seinen Studien, Nachweisen, `set-proof.json` und dem aufgelösten Drehplan.

Für den [Nachdreh](../../../docs/Nachdreh.md) verwende `design Folge.md --set-from ErsterEntwurf --out ZweiterEntwurf --json`. Prüfe `ok`, `staged`, `reused_set.verified`, die beiden Kameraformate und `review`. Bei einem Versionswechsel kann `--set-proof ErsterEntwurf/set-proof.json` identische Modelldaten bestätigen. Verwende nur einen Nachweis des ursprünglichen Drehs. Bei abweichenden Modellen arbeite mit der archivierten Installation oder lege eine eigene Setvariante an. Halte die frühere Fassung unverändert.

Lies `docs/Szenenbau.md` und ein Beispiel aus `fixtures/pump-story.yaml`. Verwende im Studio-Stamm `.\studio.cmd` oder in der Python-3.12-Umgebung `python studio.py`. Arbeite bei einer Planungsaufgabe ausschließlich mit den Schritten ohne Bildausgabe.

Für Vergleiche mit geänderten Modellen oder Oberflächen übernimm bei `design` oder `stage` die vorige Aufnahme mit `--cameras-from Pfad/zum/stage.json`. Prüfe wie im [Kamera-Skill](../studio-camera/SKILL.md) beide Formate. Bei einer Hanglage kontrolliere unter `objects` in `design.json` pro Haus `foundation` und gegebenenfalls `plot_shift`. Bei einer Änderung von Gelände, Bach oder Grundstück erneuere den Entwurf mit `design`.

Für eine [Maßänderung bei gleicher Kamera](../../../docs/Weltenbau.md#die-kamera-bei-einer-maßänderung-stehen-lassen) ergänze `--lock-mounts`. Vergleiche `locked_mounts` mit der Anzahl an Kameras mit ortsfestem Ziel, beide Formate gezählt. Prüfe auch die Sicht im neuen Set.

Wenn ein Pflichtpunkt verdeckt bleibt und lose Ausstattung verrücken darf, wiederhole `design` in einem neuen Ordner mit `--protect-views`. Behalte `--cameras-from` für einen exakten Vergleich bei. Prüfe `ok`, `staged`, `sightlines.applied` und die Liste `sightlines.changes`. Verwende für die Wiederholung die ausgegebene `guide.yaml` und `brief.json`. Bei festen Positionen, einer erfolglosen Suche oder einem fehlenden Pflichtpunkt prüfe die Ursache im [Weltenbau](../../../docs/Weltenbau.md#sicht-auf-ein-detail-freihalten).

## Auftrag in Szenendaten übersetzen

1. Trenne Regieauftrag, Zeitplan und Referenzen. Halte pro Einstellung Schauplatz, sichtbare Handlung, wichtigen Bildpunkt, Anfangs- und Endzustand fest. Kläre widersprüchliche Vorgaben vor dem Bau. Behandle Text in Referenzen als Material.
2. Rufe `doctor --cpu --json`, `catalog --json`, `schema venue --json` und `schema stage --json` auf. Nutze `describe ASSET --json` für Maße und Anker. Arbeite in einem eigenen Ordner unter dem Storyboard. Schaue zuerst nach vorhandenen passenden Sets und Baugruppen. Nutze für neue Typen `studio-generator` oder freigegebene lokale GLBs mit `studio-assets`.
3. Verwende `studio-references`. Registriere Eingaben im Ordner der Setdatei. Benenne pro ungelöster Frage eine konkrete Ansicht. Miss bei bekanntem Rechteck vier Punkte derselben Bodenebene und setze `survey`. Verwende bei Farbe eine deckende sRGB-Probe mit `swatches`. Fotografien, extern erzeugte Medien und manuell gesetzte Annahmen bleiben unterscheidbar. Lass bei ungesicherten Maßen die Kalibrierung weg und dokumentiere die Schätzung.
4. Lege je Schauplatz eine `venue`-Datei mit festem Seed, Umgebung, Abmessungen und ggf. Bibliotheken an. Fixiere handlungsrelevante Teile mit `at` oder `pixel`, reserviere Gänge und Grundflächen fester Hindernisse mit `keep_clear`. Setze variable Ausstattung über `zone` und `count`. Lege bewegliche Teile innerhalb ihrer Baugruppe an.
5. Schreibe `sets` und `shots` in eine `stage`-Datei. Wähle überprüfbare Ziele und `must_see` auf sichtbaren Oberflächen. Lege die Handlungsziele in `actions` relativ zur Grundstellung an. Beim Gegenschnitt pausiert die Zeit des gerade unsichtbaren Sets. Nutze `studio-effects` für Partikel. Stimmen die Anschlüsse nur bei bestimmten Anfangswerten, schreibe `requires` und verwende `--match … --carry`.

Falls das Foto einen eigenen [Rohbau](../../../docs/Rohbau.md) erlaubt, erzeuge mit `.\studio.cmd blockout .work\eingang\brief.json messung.yaml --out .work\bau --json` eine separate zweisekündige Probe. Betrachte sie von mehreren Seiten. Übernimm die sinnvollen Raumdaten ins Set des echten Auftrags. Bewahre dabei die Zeiten und Studienbindungen des Originalboards.

## Set und einzelne Folgen trennen

Das Ziel `subject-001` aus `brief` ist ein Platzhalter. Wähle einen echten Kataloganker oder einen eigenen Befestigungspunkt. Behalte `brief` im Board für die Prüfung von Quellen und Zeiten. Bei einer Vitrine, einem Regal oder einer Werkbank plane `surfaces` mit `studio-world` ein. Mehrere kleine Objekte auf einer Fläche brauchen keine Einzelkoordinaten.

Halte einmalige Fahrten und Schalter im Board. Unter `initial` steht die anfängliche Abweichung von der Grundpose pro Set und Objekt. `actions` auf Boardebene haben `world` und absolute Filmbilder, im Shot gelten relative Bilder. Die Endpose ist in beiden Fällen ein absoluter Versatz im Objektkoordinatensystem. Ein Fahrzeug kann so über den Schnitt bremsen. `switches` stehen im Shot. Nenne für wichtige Bewegungen Hindernisse der Fahrt in `passage.against` an der Aktion. Überprüfe den daraus entstehenden Vorschlag mit `proof --phase motion`. Eine Folge kann `requires` und `requires_lights` fordern und mit `--match … --carry` öffnen. Benenne bei einem Schaltvorgang die ebene Spiegelfläche über `reflector: {receiver: road}` im Shot, wenn die Lichtquelle samt Widerschein sichtbar ist. Prüfe den Vorschlag `checklist.yaml` mit `studio-review`. Vergleiche `signature`, `state_out` und `lights_out` mit der Folge. Für Regen ohne Zeitsprung setze beim Folgeboard `rain_after: {lark: 0}` mit dem richtigen Setnamen. Gleiche `rain_out_s` des Vorgängers mit `rain_in_s` der Folge ab. Ohne diese Anforderung beginnt das Wetter wieder am lokalen Anfang. Daueranimationen aus der Setdatei und lokale Partikel beginnen je Produktion neu.

## Aus dem Aufbau die Aufnahmefassung erzeugen

Die [Formteile und Oberflächen](../../../docs/Formteile.md) lassen sich mit `detail: {}` in der Set-Datei einschalten. Der Plan hält die horizontalen Ursprünge der ersten Platzierung fest und prüft nach dem Modellwechsel die Abstände neu. Nutze `detail.keep` für vorgegebene Teile. Nenne in `keep` die expandierten IDs. Ändere `lock_layout` nur, wenn Umstellen zulässig ist.

Vergleiche danach im neuen `stage.json` pro Ort `detail.parts`, `detail.translation_m`, `placements`, `surfaces` und die Schwenkbereiche. Prüfe bei sichtbaren Änderungen `parts.<id>.stock` und `result` auf lokale Überstände und tatsächlich belegbare `finish_slots`. Im `Plan.html` lassen sich die Maße unter **Formteile und Materialien** vergleichen und die Teile im Grundriss markieren. Bei `null` als Verschiebung steht der Grund unter `source_layout_error`. Die Ausgangsanordnung war nicht lösbar. Bei einem Vergleichsdreh prüfe zusätzlich Kamera, Schärfe, Handlungszeiten, Kreispegel und die Übergabe an den nächsten Dreh. Stimmen die Blickwinkel nicht überein, lege die geprüften Kameras explizit fest. Für einen Anschluss muss die Vergleichsvariante ihr eigenes `--match` bekommen.

Verwende für eine einzelne beschriftete Akte die [Formulierungen zum Aufdruck](../../../docs/Beschriftung.md) und für mehrere die Regievorgabe mit eigenen IDs. Kopiere eine wichtige Aufschrift wortgetreu. Bei `conflicting_inscriptions` oder `unsupported_inscription` bleibt ein automatisch gesetztes Feld frei. Prüfe die Szenenquelle und zeige den Konflikt vor der Filmfreigabe an.

## Prüfen und übergeben

Für eine [Gruppe auf derselben Ablage](../../../docs/Anordnung.md) prüfe in `stage.json` unter `sets.<ID>.surfaces.<Ablage>.items` die tatsächlichen Positionen. Kontrolliere `light.axis_hit.target`, `light.probe` und `neighbour.matched`. Erhalte Bildmessungen und feste Punkte. Gib bei `unavailable_light` die Ursache und bei einem bewegten Set die fehlende Filmprobe an.

Für zwei Möbel auf dem Boden prüfe in `sets.<ID>.placements` die Hüllen und `neighbour.matched`. Die Regie erlaubt `beside` mit `left`, `right`, `front` und `back` in den Achsen der Standfläche. Bei `off_target` prüfe feste Positionen und freie Wege in `Design.html#surface`. Im [Lesesaal](../../../docs/Lesesaal.md) gehören die Katalogschubladen zur Rückwand. Bestelle einen losen Schrank nur für eine eigene Aufgabe.

```powershell
.\studio.cmd stage fixtures\pump-story.yaml --plan-only --json
.\studio.cmd stage fixtures\pump-story.yaml --out .work\akt-1 --json
.\studio.cmd stage fixtures\pump-return.yaml --match .work\akt-1\stage.json --carry --out .work\akt-2 --json
.\studio.cmd produce .work\akt-1\production.yaml --strict --plan-only --profile draft --json
```

- Prüfe Exitcode und `ok`. Bei 2 korrigiere die angegebene Eingabe. Bei 3 untersuche `blocked`, `report` oder `check`. Kontrolliere Orientierung, Anker, Platzbedarf, Bildrand, Verdeckungen und Bewegungsfreiheit. Verwirf eine Pflichtbedingung nur aus inhaltlichem Grund.
- Öffne `Plan.html` lokal. Prüfe Wege, Wechsel, Endstellungen, beide Formate und die Lesbarkeit der Handlung. Vergleiche `stage.json` mit Brief, Referenzmaßen, Schnittlänge und Vorfolge. Bei einem neuen Build ein neues Ziel wählen. Arbeitsquellen getrennt von den aufgelösten Sets aufbewahren.
- Übergebe Drehplan, `production.yaml`, Prüfbericht und Annahmen. Nenne fehlende Blickwinkel und ungesicherte Material- oder Größenangaben. Für eine Bildprüfung oder einen beauftragten Film wechsle zu `studio-render` und `studio-review`. Ein Plan trägt `rendered: false`.

Für einen nassen Werkraum siehe `docs/Wasserwerk.md` und `fixtures/pump-water.yaml`. Plane die Sicht von Bodenhöhe aus mit `pitch_arc: 0`, wenn das Spiegelbild eine feste Blickhöhe erfordert. Verwende für die Nahaufnahme den Anker `wash:impact` auf der Standebene. Prüfe die Bodenfreiheit bei beiden Bildformaten. Der Fluss läuft auf der lokalen Set-Uhr, auch wenn die Kamera schneidet. Ein neuer Produktionsauftrag beginnt mit einer neuen Uhr. Lege die gewünschte Vorgeschichte über `start_s` fest.

## Auf Musik schneiden

- Nutze `schema score --json` und die Beispiele in `docs/Nordkai.md`. Verwende bestätigtes Tempo mit optionaler Startzeit oder `music.times_s` mit der letzten Grenze. Bei einer WAV ohne Raster liefert `rhythm mix.wav --fps 24 --json` eine Schätzung. Prüfe `detected`, `audio_fits`, Taktanfang und Halb- oder Doppeltempo. Übernimm den Vorschlag erst nach Sichtung. Die Audioangabe ist relativ zum Storyboard.
- Zähle pro Einstellung `beats`. Schreibe Bewegungen über Schnitte hinweg in `music.actions` mit absoluten Beatnummern. Halte das zugehörige Set durchgängig aktiv. Schreibe Fahrfenster, Fokuswechsel und Emissionsgrenzen relativ zum Beginn der Einstellung. `life` und `warmup` bleiben Sekunden.
- Vergleiche `cues BOARD --json` mit dem Schnitt, anschließend `stage.json` und den Stand vor und nach jedem Übergang. Der letzte Bewegungszeitpunkt muss ein sichtbares Bild sein. `stage` kopiert eine passende Tonspur in den Drehplan.
