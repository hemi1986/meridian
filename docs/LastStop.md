# Last Stop · Von sieben Fotos zum Dreh

Eine Tankstelle um zwei Uhr morgens. Durch das offene Tor der Werkstatt fällt der Blick auf einen alten Pickup. Der Wagen fährt vor, die Neonreklame flackert zweimal und erlischt. Im nassen Asphalt muss das Licht in denselben Bildern verschwinden.

Das [Storyboard](../fixtures/laststop/Storyboard.md) umfasst fünf Einstellungen, 288 Bilder und zwölf Sekunden. Der [Bauplan](../fixtures/laststop/lark.yaml) beschreibt einen gemeinsamen Ort. Die [Aufnahmen](../fixtures/laststop/board.yaml) steuern Fahrt, Schärfe und Schalter. Ein [separater Anschluss](../fixtures/laststop/return.yaml) schaut hinter den Waren im Kassenfenster hervor.

## Den fertigen Entwurf ausprobieren

Verwende die eingerichtete Python-3.12-Umgebung aus dem [Studio-Stamm](../README.md). Die Beispiele laufen in PowerShell. Auf anderen Plattformen ersetze `.\studio.cmd` durch `python studio.py`. Wähle je Fassungsstand einen freien Zielordner und behalte den Cache bei. Die Bilder aus dem Netz sind zum Nachbauen des Beispiels entbehrlich. Der Katalog enthält die fertigen Bauteile.

```powershell
.\studio.cmd doctor --cpu --json
.\.venv\Scripts\python.exe -m tools.laststop --out .work\nacht\quelle
.\studio.cmd stage .work\nacht\quelle\board.yaml --cache .work\nacht\cache --out .work\nacht\dreh --json
.\studio.cmd produce .work\nacht\dreh\production.yaml --cache .work\nacht\cache --plan-only --json
```

`tools.laststop` ist ein externer Autorenschritt für dieses Beispiel. Er baut drei originale Stereospuren für Regen, Antrieb und Relais mit 48 kHz aus festen Seeds und denselben Bewegungs- und Schaltzeiten. Der Mix bleibt beim Projekt. Die [optischen Prüfungen](Abnahme.md#schärfe-am-motiv-messen) vergleichen die Schärfe an den Motiven der Kamerafahrten. Für die spätere Einstellung hinter der Kasse entsteht `kasse.wav` mit Leerlauf hinter Glas, Regen auf der Fensterleiste und dem leisen Brummen der Lampe. Ohne Ton reicht `stage fixtures\laststop\board.yaml` mit denselben Optionen. `Plan.html` und `stage.json` enthalten Kameras, Quellen, Schaltzeiten, räumliche Prüfungen und Endzustand. Für die kurze Bewegungsprobe, den fertigen Film und die automatischen Bildprüfungen siehe [Abnahme](Abnahme.md).

## Was der erste Agent bekam

Der erste Versuch fand mit einem separaten Agenten ohne vorherigen Chat in einer isolierten Kopie von 0.4.0.dev1 statt. Vorlagen waren die Geschichte und [sieben reale Bildstudien](../fixtures/laststop/Bildnachweise.md). Zum Werkzeug gehörten Quellcode, Beispiele, Skills und die lokale Laufzeit. Den Bau fehlender Objekte in Code durfte der Agent selbst übernehmen. Während dieses Versuchs blieben Rendering, Shader, Datenverträge und Skills unverändert.

Der Agent erfand Lark Bend, konstruierte elf eigene Rezepte und nutzte vorhandene Werkstattobjekte. Nach mehreren Bildproben lieferte er eine Bewegungsprobe und sechs Filmstandbilder. Der durchgängige stumme Vergleichsfilm entstand anschließend mit denselben Quellen. Alle sechs Standbilder bei 1920 × 1080, 28 Samples, 128 Lichtpfaden und hybrider GI stimmen mit den entsprechenden Bildern dieser Fassung überein. Das ist ein Test der selbstständigen Arbeit eines programmierenden Agenten. Fünf Ansichten der Tankstelle lagen dem Studio vorher nicht als fertige Szene vor.

Der mitgelieferte Stand enthält die **Überarbeitung für 0.5**. Alle fünf Kameras, die 12,4 m Anfahrt und der Schnitt sind erhalten. Inzwischen sind der Regen im Raum, Schaltkreise, Bewegung über Schnittgrenzen, die Bestückung von Ablagen, tragbare Requisiten und der Abnahmeplan allgemeine Studiofunktionen. Der Name, die Beschilderung und die charakteristischen Formen dieser Tankstelle bleiben szenenspezifisch.

## Einen anderen Schauplatz entwickeln

Nimm eine UTF-8-Datei mit einer zweispaltigen Markdown-Tabelle. Zeiträume beginnen bei null und schließen lückenlos aneinander an. Minuten und Sekunden wie `0:02,5` sind ebenfalls möglich. Die absolute Schnittzeit wird nur einmal auf ein Bild gerundet. Jedes Bildintervall umfasst mindestens zwei Frames. Bei musikalischem Timing siehe [Nordkai](Nordkai.md).

```markdown
# Nachtschicht

| Sekunden | Bild |
| --- | --- |
| 0–2,5 | Die rote Arbeitsleuchte spiegelt sich im nassen Boden. |
| 2,5–4 | Der Schalter fällt. Nur die weiße Deckenlampe bleibt an. |
```

```powershell
.\studio.cmd schema credit --json
.\studio.cmd brief eingang\Storyboard.md --images eingang\Bilder --credits eingang\quellen.yaml --fps 24 --id nachtschicht --out .work\quellen --json
.\studio.cmd catalog --json
.\studio.cmd describe layby.pickup@1 --json
.\studio.cmd schema venue --json
.\studio.cmd schema stage --json
```

`brief` liest bis zu 128 Standbilder direkt im angegebenen Verzeichnis. Unterstützt sind PNG, JPEG, WebP und TIFF. Ohne `--images` gilt der Ordner des Storyboards. `--credits` akzeptiert eine optionale Zuordnung vom genauen Dateinamen zu [Rolle und Herkunft](../fixtures/laststop/credits.yaml). Eigene oder extern erzeugte Bilder sind möglich. Beschreibe bei `local-model` und `cloud-model` Modell und Prompt, bei bekannter Zufallsfolge auch den Seed. Die Erzeugung bleibt beim liefernden Agenten.

Bei Bildern ohne vorab mitgelieferten Nachweis trage Rolle, Herkunft, Nutzung und Datei-Hash für die verwendeten Schlüssel in `studio/studies.json` beim Brief ein. Die [Anleitung zu Referenzen](Referenzen.md) erklärt die Felder. Bei unbekannten Nutzungsrechten bleibt das Bild eine Studie.

Öffne `Brief.html`, prüfe die Originalansichten und ordne jeder Bildstudie eine Aufgabe zu. Helligkeitsperzentile, helle Farben und Palette dienen als Vergleichspunkte. Aus einer Aufnahme mit unbekannter Kamera lässt sich kein verlässliches Längenmaß oder Reflexionsvermögen ablesen.

| Frage | Beobachtung im Versuch | Übertragung |
| --- | --- | --- |
| Wo liegt das Licht? | Leuchtdach vor dunklem Straßenrand, hohe Kontraste | Leuchten, Lichtkarten, Entfernung, warmes und kühles Licht getrennt einstellen |
| Was sieht die tiefe Kamera? | Gebrochene helle Streifen auf nassem Vorplatz | Kamerahöhe, Bodenrelief, Glätte und Ausdehnung der Pfütze prüfen |
| Welche Teile behalten ihre Identität? | Zweifarbiges Fahrerhaus, Radstand, Rundungen, Zahlenrollen | Maße schätzen, Modell mit festen Ankern bauen, Rückseite ausarbeiten |
| Woran erkennt man die Werkstatt? | Motorheber, Werkzeug, Stapel, sichtbare Benutzung | Ablagen, Gänge und Verdeckungen aus dem Gegenblick planen |

Die erzeugten YAML-Dateien sind Gerüste. Der Agent baut die Geometrie, bestimmt den Raum und ersetzt jedes `subject-…` durch ein wirkliches Kameraziel. Behalte `brief: brief.json`, referenziere Studien über ihre `refs` und begründe bewusst ausgelassene Bilder in `omit_studies`. `stage` prüft Zeiten, ursprüngliche Dateien und Zuordnung. Es überprüft keine semantische Ähnlichkeit. Ein Austausch der Vorlagen erfordert einen neuen Eingang. Der ausführbare öffentliche Beispieldreh verwendet die Quellen als Linknachweise. Die lokalen Bild-IDs aus `brief` hängen vom Dateiinhalt ab.

## Den Ort bauen

Für einen neuen Schauplatz mit geraden Fluchten kann `blockout` aus den Markierungen auf einer Bildstudie einen [begehbaren Rohbau](Rohbau.md) erzeugen. Die kurze Probe ist unabhängig vom Timing des Films. Das Werkzeug wurde nach dem Blindversuch an einem Vorplatzfoto und an einem Einzelbild aus dem Film erprobt. Für ein bestehendes Set kann `camera-fit` die [Kamera anhand von Korrespondenzpunkten](Kameraprobe.md) bestimmen.

- Nutze für fehlende starre Bauteile [eigene Requisiten](Requisiten.md). Große und bewegliche Teile erhalten eigene IDs. Vordach, Werkstatt und Zapfsäulen bleiben dieselben Objekte in beiden Blickrichtungen.
- Über `detail: {}` im Set werden [Formteile und Oberflächen](Formteile.md) automatisch ausgearbeitet. Der Vergleich mit derselben Datei ohne diese Zeile zeigt die Unterschiede bei derselben Szene. Im Auslieferungsbeispiel wechseln 66 Objekte auf Folgemodelle. Neun weitere erhalten Materialzuweisungen, davon sieben auch abgerundete Kanten. Bei allen 83 Objekten bleiben die Ursprünge erhalten.
- `layby.pickup@1` und `layby.pickup@2` fahren in lokalem +Z. `front` und `rear` sind Anschlusspunkte. Die Räder mit 0,37 m Radius drehen sich über `motion.type: axle` aus der Verschiebung. Die Scheinwerfer hängen an `headlamp` und `lamp`. Jeder Reifen erhält einen Spritzkontakt am ungedrehten Träger.
- Überprüfe die Einfahrt mit dem [Fahrwegtest](Abnahme.md#eine-einfahrt-vor-dem-render-prüfen). Die separate Datei `passage.yaml` prüft auch den Zaun, die Tankinseln und die Werkstatt. Die Fahrbahn bleibt als tragende Fläche ausgenommen.
- `surfaces` bestückt die Arbeitsplatte und drei Regale im lokalen Koordinatensystem. Die 52 Artikel und zwei Öldosen sind eigenständige Teile. Die Stützen gehören zum Baukörper. Der Kassenblick nutzt denselben räumlichen Aufbau wie die Außenaufnahme.
- Für den dunklen Vorplatz gelten [Licht, Regen und Oberflächen](Renderer.md). Der Regen folgt einer Windrichtung. Das Dach schirmt ihn ab. Pfützenform und Abfluss sind getrennte Aufgaben. Der Niederschlag füllt keine simulierte Kanalisation.

Der Drehplan liefert zusätzlich zu den Kameras einen [Prüfvorschlag](Abnahme.md#vom-storyboard-zum-ersten-prüfplan). Im vierten Bildauftrag benennt `reflector` die Straße als Spiegelfläche. Das Studio berechnet die erwarteten Bildbereiche getrennt für jedes der fünf Schaltsignale aus der sichtbaren Schrift, der Kameraposition und der Tiefe.

Über die Tankstelle führt eine [eigene Regenprobe](Abnahme.md#regenschutz-geometrisch-kontrollieren). Der Prüfplan enthält Werkbank, Dach, Pfütze, Einfahrt und den gesamten Hof. `proof --phase motion` führt die Prüfung vor dem ersten Render aus.

## Eine eigene Kamera ausprobieren

Betrachte den [Schauplatz im Browser](Setbesuch.md) mit `tour`. Vergleiche die Ansicht von der Straße und den Blick aus der Werkstatt. Speichere einen eigenen Blickwinkel und lade ihn über `reframe` in eine separate Kopie.

## Anschluss und Rückkehr

Im ersten Board steht der Pickup relativ zur Grundstellung bei `[0, 0, -12.4]`. Ab Bild 66 läuft die Bremsung bis Bild 120 über den Schnitt bei 72 hinweg. Die Schaltzeiten 5, 8, 13, 15 und 20 in der vierten Einstellung entsprechen den Filmbildern 173, 176, 181, 183 und 188. Die Pegel sind 0, 1, 0, 1, 0. Der letzte Blick aus der Werkstatt hält die Dunkelheit.

```powershell
.\studio.cmd stage .work\nacht\quelle\return.yaml --match .work\nacht\dreh\stage.json --carry --cache .work\nacht\cache --out .work\nacht\kasse --json
.\studio.cmd produce .work\nacht\kasse\production.yaml --profile preview --gpu-duty 30 --cache .work\nacht\cache --out .work\nacht\anschluss --json
```

`--match` vergleicht den physischen Aufbau. `--carry` übernimmt die letzten Storyboard-Posen und Lichtpegel. `requires` und `requires_lights` fordern den erwarteten Anschluss ein. Der zweite Film dauert drei Sekunden und gehört nicht zu den zwölf Sekunden des Hauptfilms. Im [Board](../fixtures/laststop/return.yaml) fordert `rain_after: {lark: 0}` einen direkten Regenanschluss an. Vergleiche `sets.lark.rain_out_s` im ersten Plan mit `sets.lark.rain_in_s` im zweiten. Beide Werte sind 12 Sekunden, der zweite Plan endet bei 15 Sekunden. Die Regenbahnen, die Wellen auf dem Asphalt und die Tropfen auf den Scheiben laufen mit dieser Zeit. Die Reifenspur und der Sprühnebel an den Rädern nutzen die lokale Bewegungsgeschichte. Der Pickup steht schon sieben Sekunden still. Beim Schnitt mitten in der Fahrt gehören beide Einstellungen in dieselbe Produktion.
