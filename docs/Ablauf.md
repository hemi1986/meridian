# Vom Brief zum Film

Ein Projekt kann mitten in einem CoreSlopper-Storyboard liegen oder nur eine einzelne Szenendatei enthalten. Die folgende Arbeitsweise bleibt für beide Fälle gleich.

## 1 · Auftrag und Schnitt

Der Agent liest zuerst [studio-director](../.agents/skills/studio-director/SKILL.md). Er schreibt das Motiv in knappen, beobachtbaren Handlungen auf. Für jede Einstellung werden Anfang, Ende, Motiv, Größenmaßstab, Richtung der Bewegung, benötigte Requisiten und der Anschluss an die Folgeinstellung festgelegt. Bei einem vorhandenen Schnitt stammen die Bildzahlen aus `slots`. Das verhindert abweichende Rundung beim Umrechnen von Sekunden.

| Aufnahme in ORBITAL | Frameintervall | Erkennbarer Zustand |
| --- | --- | --- |
| 01 | 0 bis 119 | HT-04 im Vordergrund, bewohnter Ring vor der Erde |
| 02 | 120 bis 239 | Frachtcontainer ziehen vorbei, A1 wird erkennbar |
| 03 | 240 bis 359 | Kontakt 288, Greifer geschlossen 324 |
| 04 | 360 bis 503 | Aurora erreicht B2 bei 456, verriegelt bei 494 |
| 05 | 504 bis 575 | Beide Schiffe bleiben fest verbunden |

`projects/orbital/studio/direct.yaml` ordnet die vorbereiteten Optiken dem tatsächlichen Schnitt zu. Bei einem neuen Motiv lässt sich ein beliebiges Set über `objects` aufbauen und jede Einstellung mit `auto` planen. Wähle dafür die vorhandenen passenden Generatoren oder bringe ein GLB mit. Erfinde keine Registry-Namen. Fehlt ein Bauteil, definiert [studio-generator](../.agents/skills/studio-generator/SKILL.md) das Vorgehen für eine dauerhafte Erweiterung.

## 2 · Prüfe die Quellen

Lies [Referenzen](Referenzen.md) und ordne jeder Aufnahme einen Zweck zu. Nutze eine Formstudie für Silhouette und Bauteilgrenzen, einen Maßbezug für Abmessungen, Oberflächenstudien für Materialreaktion, eine Lichtvorlage für Kontrast und eine Filmstelle für die Bewegung. Nenne fehlende Blickwinkel. Das Ergebnis ist ein dokumentierter Satz von Entscheidungen, aus dem der Agent ein neues Set entwickelt. Die Laufzeit lädt ausschließlich lokal freigegebene Geometrie und Texturen.

## 3 · Lass den kleinsten Fall laufen

```powershell
.\studio.cmd catalog --json
.\studio.cmd describe kit.solid@1 --json
.\studio.cmd schema story --json
.\studio.cmd validate fixtures\gauge.yaml --json
.\studio.cmd compile fixtures\gauge.yaml --json
.\studio.cmd run fixtures\gauge.yaml --profile draft --out .work\gauge --json
```

[Die vollständige Datei](../fixtures/gauge.yaml) baut eine beleuchtete Messuhr aus einem Gehäuse, einem Ring und einem bewegten Zeiger. Die zwei Einstellungen brauchen nur 24 Frames. Eine Anleitung für eine neue Welt findet sich in [studio-world](../.agents/skills/studio-world/SKILL.md).

Für ein neues Projekt mit vorhandenen Studioteilen kopiert `init` das nötige Material in einen leeren Ordner. Der letzte Pfadteil ist der neue Projektname ohne Leerzeichen und Großbuchstaben. Die Szenen-ID innerhalb der Vorlage bleibt erhalten, damit man die Einstellung wiedererkennt. Ändere sie bei einem neuen Motiv mit den zugehörigen Dateizielen.

```powershell
.\studio.cmd init .work\meine-station --template orbital --json
.\studio.cmd init .work\mein-geraet --template bandmaschine --json
```

Ein völlig neues Motiv kann in einem leeren Ordner unmittelbar als `studio/scene.yaml` beginnen. `init` ist optional. Bei einem CoreSlopper-Projekt mit einem schon vorhandenen Board nutze [diesen Ablauf](CoreSlopper.md).

## 4 · Baue und prüfe das Set

Halte eine gemeinsame Welt für alle zusammenhängenden Einstellungen. Setze den lokalen Ursprung an die funktionale Verbindung eines Objekts, etwa an den Flansch einer Fähre. Befestige die beiden Schiffe an verschiedenen Port-Ankern. Halte den Zustand vor und nach jedem Kontakt überprüfbar. Die Generatoren bauen keine dreidimensionalen Motive aus den Referenzfotos heraus. Sie verwenden die übersetzten Merkmale und Maße aus dem Rezept.

```powershell
$p = 'projects\orbital'
.\studio.cmd plan $p --out .work\plan.json --json
.\studio.cmd inspect $p --frame 288 --json
.\studio.cmd inspect $p --frame 324 --json
.\studio.cmd check $p --strict --json
.\studio.cmd check $p --strict --portrait --json
```

Prüfe für das wichtige Objekt ein Bild aus der Nähe und eine Gegenansicht. Ein gemaltes Hintergrundbild könnte die Gegenansicht nicht liefern. Die Erde erhält ihre Form aus einer separaten Kugel mit Atmosphäre und Wolkenschicht.

## 5 · Finde eine Kamera

Für einen ganzen Schnitt plane alle Einstellungen mit [coverage](Kamerafolgen.md). Die Einzelprüfung mit `scout` eignet sich für eine schwierige Einstellung oder einen zweiten Blickwinkel.

```powershell
.\studio.cmd scout $p --shot shot-004 --subject liner --mode orbit --yaw 55 --pitch 20 --fov 29 --fill 0.94 --out .work\idee.yaml --variant .work\fahrt --json
.\studio.cmd preview .work\fahrt --shots shot-004 --profile draft --cache projects\orbital\.meridian --out .work\fahrt.jpg --json
.\studio.cmd preview .work\fahrt --shots shot-004 --portrait --profile draft --cache projects\orbital\.meridian --out .work\fahrt-hoch.jpg --json
```

Der Suchlauf probiert pro Format bis zu 27 Richtungen um den gewünschten Azimut. Er testet an höchstens sieben Zeitpunkten zunächst je 527 Strahlen gegen die realen Dreiecke, vergleicht sichtbare und verdeckte Motivfläche, schätzt die direkte Beleuchtung der Treffer und überprüft die besten Fahrten auf Hindernisse. Bei weniger als drei Treffern auf der unverdeckten Motivfläche folgt eine feinere Probe mit 4743 Strahlen. Andere Teile des Motivs lassen sich mit `--include` in die Zielgruppe aufnehmen. Bei kleinen Details gib `--subject head:vu-l --radius 0.101` statt des gesamten Objekts an.

Die Ausgabedatei enthält einen Vorschlag für `takes`. `--variant` schreibt eine unabhängige aufgelöste Projektkopie. Der Agent wählt eine passende Variante nach Sichtung und kümmert sich um Bildrichtung, dramatische Wirkung, verdeckte Gesichter oder Zeichen und die Lage des Motivs im vorigen Schnitt. Ein gewünschter Schattenriss kann eine bewusste Abweichung vom Helligkeitskriterium erfordern. Für eine solche Fahrt sind explizite Keys geeignet.

## 6 · Freigabe und Ausgabe

```powershell
.\studio.cmd preview $p --profile preview --frames 15,150,287,288,306,324,456,494,562 --out .work\licht.jpg --json
.\studio.cmd frame $p --profile master --samples 48 --rays 512 --frame 288 --out .work\kontakt.exr --json
.\studio.cmd freeze $p --out .work\stand-eins --json
.\studio.cmd run $p --profile master --samples 48 --rays 512 --crf 14 --strict --out .work\hd --json
```

Das lineare EXR eignet sich zur Beurteilung einzelner Lichter. `freeze` speichert die aufgelöste Szene und die erforderlichen Medien. Es speichert keine Arbeitsumgebung, keinen Modellanbieter und keine Stände weiterer Schnittprogramme. Halte zusätzlich die Version des Studios fest.

Lies `qa.json` und das Kontaktblatt. Prüfe Schnitte bildweise und bei normaler Geschwindigkeit. Halte Abweichungen mit Shot-ID und Frame fest. Ändere die engste passende Quelle, etwa Licht, Anker oder Optik. Wiederhole anschließend den gesamten technischen Lauf. Erst `complete: true` und `ok: true` beim vollständigen `run` bestätigen eine Lieferung. Prüfe zusätzlich den zusammengesetzten Film.

Zum Vergleich mit der ersten Produktion verwendet das zweite Set denselben Befehl mit einer anderen Lichtoption.

```powershell
.\studio.cmd run projects\bandmaschine --profile master --samples 128 --rays 512 --atlas 2048 --gi path --crf 14 --strict --out .work\stereo --json
```

Für eine Sichtungsseite wähle in einer Kopie von `tools/hd.yaml` die tatsächlich vorhandenen Filme. `project` wird relativ zur Konfiguration gelesen. `delivery`, `file` und `links` sind relativ zum Ausgabeordner der Seite. Das Beispiel nimmt die ausgelieferten Ordner und Filme der HD-Fassung an. `screen` prüft Format, Bildzahl, Zuordnung und Masterprüfsumme. Die Seite enthält eigene Miniaturen und Messwerte. Beim Verschieben müssen ihre verlinkten Videodateien mitgenommen werden.
