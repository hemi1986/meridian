---
name: studio-review
description: "Use for quality assurance, troubleshooting and acceptance of a Meridian render. Prüft Geometrie, sichtbare Bildfehler, Timing, Flackern, Inhalt und die tatsächlichen Ausgabedateien."
---

# Meridian · Bildprüfung

<!--STUDIO_ROOT-->

## Einen Entwurf vor dem Film prüfen

Lies die [Selbstkontrolle](../../../docs/Selbstkontrolle.md). Setze `self-check Entwurf --out Sichtung --json` ein. Mit `--plan` gibst du feste Erwartungen vor, mit `--repair` erlaubst du einen Korrekturversuch. Prüfe `issues`, `director`, `history`, `rounds_remaining` und die Bilder. Öffne jedes Vorschaubild und seine Maske. Verwechsle ein sichtbares Teilstück mit Randkontakt nicht mit einem vollständig sichtbaren Motiv. Lies die einzelnen Messwerte am Anfang, in der Mitte und am Ende.

Bewerte in `feedback.yaml` für jede Ansicht `material`, `wear`, `scale` und `light` mit `pass`, `issue` oder `pending`. Belege das Urteil in `note` an sichtbaren Details. Bei Mängeln schlage nur betroffene Felder in `changes` vor. Übernimm die Rückmeldung mit `self-check ENTWURF --previous Sichtung --feedback Sichtung/feedback.yaml --out Auswertung --json`. Setze für ENTWURF den zuletzt zurückgegebenen Pfad `design` ein. Bei Änderungen ergänze `--repair`. Rechne höchstens zwei Runden für alle Einstellungen zusammen. Neue Bilder brauchen eine neue Sichtung. Dokumentiere ungeklärte Punkte ausdrücklich. Die eigentliche Filmprüfung bleibt separat.

Stelle den genauen Renderbefehl aus den Einstellungen der Lieferung wieder her. Halte beim Lesen des Caches Profil, kurze Kante, Samples, GI-Modus, Strahlenzahl, Atlas, Format, Verschluss, Reflexionen und HDR-Auswahl gleich. Bewerte das tatsächlich dekodierte Ergebnis.

```powershell
$p = 'projects\orbital'
.\studio.cmd check $p --strict --json
.\studio.cmd status $p --profile master --samples 48 --rays 512 --json
.\studio.cmd review $p --profile master --samples 48 --rays 512 --out .work\luminanz.json --json
.\studio.cmd sheet $p --profile master --samples 48 --rays 512 --frames 238:242,286:290,323:326 --out .work\abnahme.jpg --json
```

## Handlung und sichtbare Wirkung prüfen

Nutze für externe Silhouetten und kontrollierte Merkmale den [Formvergleich](../../../docs/Formvergleich.md). Prüfe `groups.holdout` ausdrücklich. Bei leeren Kontrollgruppen ist die Abnahme auf die gelieferten Aufbauansichten beschränkt. Halte Verdeckungen und geometrische Fehler getrennt fest.

Nutze für eine belastete Sohle, einen Griff oder ein Scharnier [Kontaktmarken](../../../docs/Kontakt.md) und `kind: contact`. Wähle die sichtbare Auflageseite sorgfältig. Prüfe `gap_m` und `slip_m` pro Standphase, bei kleinen Auflagen zusätzlich `distance_m`. Vergleiche `contact.drift`, `contact.front` und `contact.back` mit den passenden Quellbildern. Die Prüfung erfasst ausschließlich die gewählten Punkte und ihre lokale Ebene.

Nutze für ein überprüfbares Storyboard `schema proof` und `docs/Abnahme.md`. Lege die erwarteten Endlagen, Toleranzen, Schaltzeiten und Bildbereiche vor der Überarbeitung fest. Eine leuchtende Reklame braucht getrennte Prüfungen für Schalter, Schrift, Spiegelung und eine unbeeinflusste Leuchte. Vergleiche bei Rädern Weg und Drehung sowie die Zeit nach dem Halt. Verwende `mask` für bewegte Motive und `region` für feste Ausschnitte. Bei Schnitten im Prüfzeitraum teile die Bildregel je Ansicht auf.

Nutze `checklist.yaml` aus `stage` als Ausgangspunkt. Lies `stage.json` auf `checklist.omitted`. Passe Sichtbarkeitsannahmen bei Silhouetten und Verdeckungen an. Ergänze für den Auftrag unabhängige Regeln in einer eigenen Datei. `draft: true` lässt die Prüfung auch bei `ok` vorläufig. `passage` untersucht tatsächliche Oberflächen gegen benannte Hindernisse. Beziehe auf der Fahrt auch dunkle oder im Bild verdeckte Zäune, Säulen und Wände ein. Drehende Teile brauchen eigene Regeln mit `mode: samples`. `pose` prüft den Versatz zur Grundstellung am bewegten Träger. `response` vergleicht das Bild vor, bei und nach einem harten Wechsel. `reflection` grenzt die Messung der sichtbaren Quellmaske auf eine ebene Spiegelfläche ein. Leere Messpunkte brauchen eine andere Aufnahme oder eine geeignete regionale Prüfung.

1. Prüfe mit `proof PRODUKTION REGELN --edit --phase motion --json` die Objekt- und Lichtwerte ohne GPU. Für eine einzelne Szene entfällt `--edit`.
2. Erzeuge eine durchgehende `proxy`-Folge mit `--guides`. Verwende `--phase guides --guides ORDNER` für die belegte Fläche. Masken folgen der Geometrie. Spiegelglanz, Rauch und bewegte Tropfen lassen sich am Filmbild prüfen.
3. Übernimm `--proof REGELN` bei `anchors`. Mit `proof … --phase stills --guides ORDNER --anchors BILDER` siehst du die Wirkung auf ausgesuchten PNGs. Prüfe die vom Auftrag abhängigen Bildentscheidungen zusätzlich mit eigenen Augen.
4. Übergebe `proof` abschließend `--guides ORDNER --movie FILM/production.json`. Prüfe `verified`. Bei `partial` stehen Stichproben unter `sampled` und ausstehende Regeln unter `pending`. Bei Fehlern lies `inspect`. Kontrolliere die bezeichneten Quellbilder, ändere die Ursache und wiederhole die betroffene Stufe samt nachfolgenden Prüfungen. Behalte einen fehlerhaften Beispielstand samt Messwerten, wenn er den Unterschied nachvollziehbar macht.

Prüfe für einen Schärfewechsel mit [`focus`](../../../docs/Abnahme.md#schärfe-am-motiv-messen) den Unschärfekreis in der Zielauflösung an beiden Motiven. Vergleiche die gewählte Ebene mit den Masken und den entsprechenden Ausschnitten im Film. Stimmen die Abstände und sind trotzdem beide Ebenen scharf, prüfe die Blendenöffnung.

## Bildprüfung

Bei einer Änderung der Lichtberechnung vergleiche zuerst die [Lichtprobe](../../../docs/Lichtprobe.md). Die Planung mit `python -m tools.light_study AUSGABE` braucht keine GPU. Wähle für den Vergleich der beiden Versionen dieselbe Kamera, Auflösung, Abtastung und GI. Gleiche die Fehler in Bewegung mit der tatsächlichen Bildfolge ab. Berichte die verwendete Referenz und die getrennten Befunde für matte und polierte Flächen. Ein positives `valid` allein ist keine visuelle Abnahme.

1. Kontrolliere Projekt, Auflösung, Bildrate, Bildzahl, Anzahl der Clips und Zeitbereiche gegen den Auftrag. Vergleiche SHA-256 der Dateien mit `manifest.json`. Prüfe insbesondere den letzten Frame und den ersten Frame nach jedem Schnitt. Prüfe die Hochformatkamera separat.
2. Prüfe bei `qa.json` die Warnungen, das Ergebnis je Shot, die Bewegungsstrecke, die Anzahl der Bilder außerhalb des Bildrands und bei Andockvorgängen Kontakt, Verriegelung, Drift und mechanische Freigängigkeit. Fehlende, beschädigte und flache Bilder erfordern eine Korrektur. Ein Helligkeitssprung kann eine beabsichtigte Spiegelung sein. Sieh die Nachbarbilder an.
3. Vergleiche mit der jeweiligen Referenz. Achte auf Verhältnis von Objekt und Umgebung, Maßstab der Oberflächen, Lichtrichtung, Verdeckung, lesbare Kennzeichen, Detailrauschen, Schattenkontakt, Schärfe und plausibles Gewicht der Bewegung. Spiele auch die Bewegung selbst ab. Bei verfügbarer Videoanalyse sieh mehrere zusammenhängende Intervalle an.
4. Ordne Probleme einer Ursache zu. Kontaktfehler gehören in Geometrie und Kinematik, springende Blickrichtungen in die Kamera, falsche Schattierung in Licht oder Material. Für ein unterabgetastetes Glanzlicht teste mehr Samples an zwei benachbarten Frames. Prüfe die betroffene Stelle nach der Korrektur und anschließend den gesamten Durchlauf.

Für Regen in einem starren Set kontrolliere mit `kind: rain` die Wege gegen die Fallrichtung. Prüfe mindestens eine trockene und eine offene Fläche. `rain.open_frames` und die Karte in `Proof.html` zeigen, wo und wie lange der Regen hinkommt. Spritzwasser und Sichtbarkeit im Licht beurteile am Film.

Berichte Befunde mit Projekt, Shot, Frame, sichtbarem Symptom, Ursache, Korrektur und erneuter Prüfung. Trenne technische Prüfung von der kreativen Beurteilung. Bestätige eine HDR-Sichtabnahme nur nach Prüfung auf einem geeigneten Display.

Bei [Mehrkanal-EXRs](../../../docs/Filmkanaele.md) kontrolliere die RGB-Summe und `peak_error` sowie die Maske an feinen Kanten. Prüfe `motion.valid` an jedem Schnitt und `coverage.Y` vor jeder Tiefenmessung. An Verdeckungen vergleiche `motion.valid` mit `motion.visible`. Ein geometrisch gültiger Vektor kann unter der neuen Vordergrundfläche enden. Glas, Effekte, Wasserlauf und Videoebenen verwenden eigene Farbanteile. Sie liefern keine deckende Z-Maske. Kontrolliere den Look zuerst am selben Originalbild. Starke Abweichungen können negative Werte erzeugen oder Wechselwirkungen sichtbar lassen.

## Bilder, Modellreferenzen und Ton abgleichen

Für `fit-prop` öffne [Bildmodell](../../../docs/Bildmodell.md), `Fit.html` und `fit.json`. Prüfe vor allem die Ansicht mit `purpose: holdout`, Randkontakt, lokale Fehler, `search.at_bound`, `search.no_observed_effect` und `depth_estimated`. Eine gute Überdeckung belegt nur die Silhouette aus den geprüften Richtungen. Prüfe Material und kleine Anbauteile am inszenierten Objekt. Melde bei `verified: false` den fehlenden oder fehlgeschlagenen unabhängigen Nachweis.

Prüfe `guides ORDNER --json`, die Anzahl der Abschnitte und die Clipping-Zahlen der Tiefenbilder. Stelle die Maske mit `guides ORDNER --mask OBJEKT --out AUSWAHL --json` her. Kontrolliere Vordergrund, Verdeckung, Anbauteile, Ausschnitte und ausdrücklich auch Bilder, auf denen das Objekt fehlt. Bewerte Bewegungen nur dort, wo `valid` gesetzt ist. An Schnitten muss das Feld leer bleiben. Die Kontrollfilme dienen der Sichtprüfung, Modelladapter verwenden die Rohdaten.

Für eine konkrete Fläche nutze `probe ORDNER --frame BILD --pixel X Y --follow 4 --json` mit ganzzahligen Pixeln der Referenz. Prüfe Objektname, Tiefe, Weltposition und Abbruchgrund. Nutze `compare Regie.yaml --measure --out Vergleich.html --json` für die Sichtung mit Meterskala und Pfeilen. Mit P lässt sich ein Pixel untersuchen. Halte den zusätzlichen Ordner `Vergleich.Messung` bei der Seite. Das Messwerkzeug zeigt die Geometrieprobe auch über dem fertigen Film. Prüfe Glas und Partikel zusätzlich im Render.

Vergleiche bei einem vollständigen Drehplan die beiden Kameras und Spuren mit `compare Regie.yaml --out Regie.html --json`. Teste Bildschritte um einen Beat, den Wechsel auf Hochformat und den Schärfezug. Nutze die Standbilder für genaue Geometrie und den Film für Glas, Partikel, Licht und Unschärfe. Prüfe die Tonlänge in Samples und den Sitz der Geräusche im fertigen Schnitt. Die Schätzung von `rhythm` ersetzt keine Schnittfreigabe. Hinweise und Grenzen stehen in `docs/Referenzpaket.md`.

Für zwei Fassungen mit festgehaltener Kamerafahrt protokolliere `camera-check` mit derselben Probenzahl, demselben Verschlusswinkel und denselben Formaten wie im Film. Nenne `frame_checks` und `sample_checks` getrennt. Prüfe bei Abweichungen zusätzlich `first_difference.film_frame` und die größte Abweichung pro Einstellung. Eine gleiche Kameraspur erlaubt weiterhin andere Verdeckungen oder Reflexionen.
