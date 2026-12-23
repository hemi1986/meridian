# Weltenbau aus Storyboard und Bildstudien

Mit `design` erstellt ein Agent einen ersten Drehplan und ein wiederverwendbares Set. In 0.6.0 ist das eine Vorschau. Die Wortlisten, Maße und Baugruppen sind Teil des Studios. Das Ergebnis lässt sich als YAML bearbeiten und mit `stage` wieder aufbauen.

## Das Bergdorf ausprobieren

Starte im Studio-Ordner nach [der Einrichtung](../README.md). Der [Beispieltext](../fixtures/valley/Storyboard.md) reicht für den ersten Durchgang. Die ersten drei Befehle benötigen keine Grafikkarte.

```powershell
.\studio.cmd design-library --json
.\studio.cmd design fixtures/valley/Storyboard.md --id ame --out .work/bergdorf --json
.\studio.cmd produce .work/bergdorf/shoot/production.yaml --plan-only --json
.\studio.cmd frame .work/bergdorf/shoot/sets/set --frame 127 --profile preview --gpu-duty 16 --out .work/bach.png --json
```

Öffne `.work/bergdorf/Design.html` für die Übersicht. Fünf Einstellungen führen von den Dächern zum Bach, zum Schrein, über die Schwelle und in den Innenraum. Die CPU-Bilder zeigen Geometrie, Farbverteilung und Bildaufbau. Kontrolliere Wasser, Reflexionen, Wind, Regen und Licht in gerenderten Bildern und kurzen Bewegungsproben. Mit `--gpu-duty` begrenzt du den durchschnittlichen Arbeitsanteil beim Rendern. Einzelne Lastspitzen bleiben möglich.

Für ein anderes Storyboard am [vorhandenen Drehort](Nachdreh.md) verwende `design --set-from` mit dem früheren Entwurfsordner. Der Ort behält seine Bauweise, Aufstellung und Beleuchtung. Meridian wählt die Kameras für den neuen Schnitt separat aus.

## Einen eigenen Auftrag vorbereiten

1. Übernimm die Zeitspalten aus dem Beispiel. Beschreibe je Einstellung Motiv, sichtbare Handlung und Kamerabewegung. Das Studio gleicht deutsche und englische Wörter mit der Bibliothek ab. Mit `design-library --json` prüfst du, welche Motive, Objekte und Parameter es kennt.
2. Gib lokale Bilder mit `--images Bilder` und optional ihre Nachweise mit `--credits Credits.json` an. Alternativ übergibst du eine geprüfte `brief.json` aus [der Recherche](LastStop.md). Bildmodelle und die Beschaffung der Bilder bleiben außerhalb des Studios.
3. Verwende pro Versuch einen neuen Ausgabeordner. `--draft-only` stoppt beim Entwurf. `--preview-height 0` überspringt die CPU-Bilder. Im vollständigen Lauf entstehen `venue.yaml` für den Ort, `board.yaml` für den Dreh, `guide.yaml` für die Vorgaben und `design.json` für die Entscheidungen. `shoot/production.yaml` steuert die Ausgabe.
4. Prüfe den Rückgabecode, `ok`, alle Hinweise in `review` und jede Kamerafahrt. Prüfe auch das Verhältnis von Gegenständen zur Umgebung. Wenn der Katalog ein Motiv oder eine Handlung nicht abdeckt, ergänze den Bauplan mit [Baugruppen](Baugruppen.md) oder [eigenen Requisiten](Requisiten.md). Nutze den gleichen Ort für spätere Aufnahmen und prüfe die Identität mit `stage --match`.

## Eigene Objekte auswählen

Gib mit `props` in der Regie die Namen der Gegenstände, lokale Dateien, zulässige Nutzung und geeignete Auflagen an. `design-library --guide Regie.yaml --json` prüft den vollständigen [Modellfundus](Modellfundus.md). `design` wählt aus den positiven Hinweisen und den Vorgaben der Regie. Ein Objekt mit einem bestimmten Etikett lässt sich über einen Anker der gelieferten Datei anvisieren. Eine Bildmessung kann die Größe eines starren GLB-Modells bestimmen. Für die spätere Wiederholung enthält das erzeugte Set die verwendeten Modelle und deren Prüfsummen.

## Was ein Agent aus den Fotos übernehmen kann

Mit [Bildpositionen](Bildpositionen.md) überträgt `design` die Standflächen und Richtungen benannter Gegenstände auf eine Auflage. Eine Aufnahme unter `pin` bestimmt die Position. Eine andere unter `verify` misst die Abweichung. Prüfe in `Design.html` auch den Blick auf das fertig eingerichtete Set.

```powershell
.\studio.cmd schema design --json
.\studio.cmd design Auftrag/brief.json --guide Regie.yaml --out .work/fassung-b --json
```

Die automatische Palette vergleicht Farbtöne aus den Studien im Oklab-Farbraum mit den Materialfarben. Ein Agent kann gezielt Bildflächen wählen, Maße schätzen und die Ausstattung korrigieren. [Beobachtungen.yaml](../fixtures/valley/Beobachtungen.yaml) zeigt die Eingabe für acht konkrete Studien. Diese Fotos liegen dem Paket nicht bei. Ersetze die Namen und Koordinaten durch die deiner eigenen Bilder.

```yaml
version: 1
setting: valley
observations:
  - source: Veranda.jpg
    subjects: [house]
    note: Die markierte Stelle zeigt eine verwitterte, diffus beleuchtete Diele.
    samples:
      - {slot: wood, rect: [0.35, 0.45, 0.49, 0.50], strength: 0.76}
```

Die Koordinaten beziehen sich auf das aufrecht angezeigte Bild. Links oben ist `(0, 0)`, rechts unten `(1, 1)`. Ein Rechteck enthält die linke, obere, rechte und untere Kante. Meide Glanzlichter und tiefe Schatten. Prüfe die markierte Fläche in `Design.html`.

Für eine Messung markierst du eine Strecke bekannter Länge (`baseline`, `baseline_m`) und eine zweite Strecke (`span`) möglichst in derselben Bildebene. Beschreibe in `assumption`, wie du den Maßstab bestimmt hast. Bei schrägem Blick auf eine Ebene nutze die [Vierpunktmessung mit Gegenprobe](Bildmasse.md). `measure` prüft die Beobachtung vor dem Setbau. Für eine genauere Rekonstruktion gibt es [camera-fit](Kameraprobe.md) und [blockout](Rohbau.md).

## Das Motiv im Bild platzieren

Wenn ein Storyboard Motiv und Bilddrittel in derselben Anweisung nennt, bevorzugt Meridian dieses Motiv als Kameraziel. Für Vorgaben in Prozent oder Punkte auf aufrecht ausgerichteten Fotos nutze [Bildaufteilung](Bildaufteilung.md). Für ein Bild aus mehreren Blickwinkeln braucht jeder Blick eine eigene Vorgabe. Prüfe das Szenenbuch für beide Formate. Der Raumplan zeichnet den Zielpunkt bei einem Schwenk mit.

## Einen Lesesaal einrichten

Der [Lesesaal](Lesesaal.md) bringt mit `setting: archive` eine Regalwand, Sprossenfenster, einen Holzboden und zwei Außenhöfe mit. Beschreibe Ansichten des Raums in eigenen Einstellungen. Stelle die wichtigen Gegenstände in kurzen Sätzen zueinander und sieh in `Design.html#surface` nach, wo der Sitz steht. Prüfe `room_checks` getrennt nach Bildformat. Für frühere Aufträge mit der Werkhalle gib zusätzlich `architecture: works` an.

## Objekte in der Nahaufnahme

Bei zusammengehörigen Requisiten beschreibt ein kurzer Satz die [Anordnung auf der Ablage oder im Raum](Anordnung.md). Die Gruppe aus Lampe, Buch und Tasse lässt sich in `Design.html#surface` vermessen. Prüfe `prop_lighting` und `prop_neighbours`, bevor du die Kamera festlegst.

`design` prüft vor der Einrichtung, welche Einstellungen feine Geometrie brauchen. [Die Kamera am Tisch](Nahaufnahmen.md) zeigt die Auswahl bei Geschirr, Büchern und Arbeitsplatten, die Grenzen der Texterkennung und einen Vergleich bei unveränderter Kamerafahrt. Unter `analysis.close_detail_shots` steht, aus welcher Zeile eine Anforderung stammt. Im Haus kann die Nahaufnahme einer Schale auch die zugehörige Tischplatte ändern. Überprüfe nach einem Wechsel die Auflagen erneut.

## Die Kamera im Haus

Enthält ein Auftrag im Bergtal die Wörter `Tatami`, `Washitsu`, `Komai` oder `Igusa`, verfeinert `design` den Innenraum des Haupthauses. `design.json` führt unter `analysis.washitsu` die auslösenden Einstellungen auf. `brief` zeigt, ob die Beschreibung vor der Tabelle bereits einen Hinweis enthält. Bei verneinten Begriffen bleibt diese Automatik aus. Das Motiv bleibt für sämtliche Einstellungen erhalten, auch beim Blick durch die Tür. Die entfernten Häuser behalten ihre einfache Bauweise.

Im folgenden Ausschnitt legt die Regie die Entscheidung selbst fest. Die übrigen Teile der Regiedatei bleiben unverändert.

```yaml
objects:
  house:
    params:
      washitsu: true
      wear: 0.81
```

`washitsu: false` erhält die frühere Fassung. `detailed: false` nimmt das Haus aus der automatischen Auswahl. Der ausdrückliche Auftrag `washitsu: true` setzt `detailed: true` voraus. Ein vorhandenes `rural.house@1` mit unveränderten Parametern behält seine Bauweise.

- Das Studio unterteilt ein Feld von 1,82 m in zwei Einheiten zu je 91 cm. Es belegt jede Einheit genau einmal und vermeidet Kreuzfugen. In einem Haus mit sieben Feldern Breite und fünf Feldern Tiefe sind zwei quadratische Matten nötig. Das sind Maße dieses Rezepts.
- Der Stoff an den beiden langen Kanten schließt bündig mit dem gewebten Belag ab. Die Matten liegen 2 mm auseinander. Die Oberkante des Bodens liegt wie bisher bei `y = 0` im Haus. Für einen schmalen Fuß direkt an einer Fuge lohnt sich eine Sichtprüfung in der Nahaufnahme.
- Für die Stellfläche der Tatami setzt `design` die zulässige Fuge `joint_width_m` auf 0,0075 m. Ein Prüfpunkt in einer Fuge braucht auf beiden Seiten nachgewiesene Dreiecke unter dem Objekt. Die Suche verläuft längs, quer und auf beiden Diagonalen. Die Kanten der ebenen Auflage liegen wegen der Rundungen bis zu 5,2 mm auseinander, diagonal an einer T-Fuge bis zu 7,36 mm. `stage.json` hält solche Überbrückungen als `joints` am platzierten Objekt fest. Andere Stellflächen prüfen standardmäßig ohne Fugentoleranz. Der zulässige Höchstwert ist 8 mm. Die fünf Prüfpunkte beurteilen die Grundfläche. Prüfe für einzelne schmale Füße den Kontakt gesondert.
- Balken und Ausstattung behalten ihre Lage. Die Bretter unterhalb des Putzes erhalten abgerundete Kanten und vereinzelte Astlöcher. An den Schnittstellen zwischen Putz und Holz verdichten sich die Verfärbungen. Bei starker Abnutzung können Kanten ausbrechen. Dahinter liegen eine Schicht Lehm mit freiliegenden Strohenden und ein schräg verschnürtes Geflecht aus zwei Lagen gespaltener Bambusstreifen. Kleine Stücke des Belags bleiben am Wandfuß außerhalb der Stellfläche liegen. Die Schäden entstehen beim Aufbau. Während der Aufnahme fallen keine weiteren Stücke herunter.
- `inspect --pixel` kann zwischen `woven_rush`, `mat_binding`, `lime_finish`, `earth_plaster` und `wood_lining` unterscheiden. Eine flache Kamerafahrt über den Boden und ein seitlicher Blick in eine Bruchkante machen Abstände und Schichtstärke sichtbar.

Als Bauvorbilder dienen die [Beschreibung des Tatamihandwerks bei Cultural Heritage Online](https://online.bunka.go.jp/index.php/heritages/detail/171215) und die [Dokumentation des japanischen Building Research Institute zu Bambus und Lehm](https://www.kenken.go.jp/japanese/information/information/event/shaeic/pps/ab17#page=4). Die Details sind modellierte Näherungen.

## Gelände und Auflager

Für `valley` setzt das Studio die Häuser auf Terrassen. Automatisch ergänzte Häuser können seitlich ausweichen, wenn eine andere Terrasse ihren Platz benötigt. Das erste Haus und von dir angegebene Standorte bleiben stehen. Bei eigenen `ground.params.pads` bestimmst du die Terrassen selbst. Kontrolliere die Ränder besonders bei schräg stehenden Gebäuden. Zu kleine Grundstücke und ein durch den Fußboden ragender Hang können den Entwurf sperren.

Nach dem Aushub des Bachbetts misst `design` die Bodenhöhe an jedem Pfosten und am Trittstein. Es verwendet die Dreiecke des fertigen Bodengitters einschließlich der Wege. Ragt eine Veranda über die Böschung, entstehen längere Holzstützen mit Streben. `Design.html` zeigt die Ergebnisse im Inventar. In `design.json` stehen je Haus unter `foundation` die Anzahl der geprüften Punkte, die Zahl der verlängerten Auflager und die größte Verlängerung in Metern. `plot_shift` beschreibt eine automatische Verschiebung in X und Z.

Passe Standort, Hausgröße und Bachlauf im Entwurf an und führe `design` erneut aus. Wenn du das abgeleitete `venue.yaml` direkt änderst, bleiben die dort gespeicherten Werte für `footings` erhalten. Diese Liste enthält für jede Pfostenreihe von links nach rechts die Verlängerung vorne, an der Schwelle und hinten, zum Schluss die des Trittsteins. Die Prüfung deckt diese Punkte ab. Ein freier Weg von der Brücke zur Haustür und die Ränder der Dacheindeckung brauchen weiterhin eine Sichtkontrolle.

## Varianten mit derselben Kamera drehen

Verwende für einen Materialvergleich die Kamera des ersten Aufbaus. Das folgende Beispiel setzt den Versuch aus dem ersten Abschnitt voraus. Speichere eine Kopie von `guide.yaml` unter `.work/holz.yaml` und ergänze dort für eine wärmere Probe `palette: {wood: "956444"}`.

```powershell
.\studio.cmd design .work/bergdorf/brief.json --guide .work/holz.yaml --cameras-from .work/bergdorf/shoot/stage.json --out .work/holz --json
.\studio.cmd stage .work/holz/board.yaml --cameras-from .work/bergdorf/shoot/stage.json --plan-only --json
```

`--cameras-from` übernimmt die Kameraparameter beider Formate aus `stage.json`. Bildrate, Setnamen, Ziele, Reihenfolge und Bildintervalle müssen gleich bleiben. Die übernommenen Fahrten haben Vorrang vor neuen Kameraempfehlungen. Meridian prüft Sichtbedingungen und Freiraum am geänderten Set erneut. Für jede Einstellung vergleicht es die tatsächlich berechneten Kamerapositionen, Blickziele, Ausrichtungen, Bildwinkel, Schärfeabstände, Blenden und Belichtungswerte an jedem ganzen Bild. Zwischenbilder und gerenderte Pixel sind eigene Prüfaufgaben.

Erst bei `ok: true` und passendem `cameras_from_sha256` ist der Vergleich gültig. Die einzelnen Prüfsummen stehen unter `sets.<Ort>.checks.<Format>.shots[].camera_sha256`. Bei einem älteren Bericht aus 0.6.0 muss der unveränderte Ordner `sets` neben `stage.json` liegen. Für neu erzeugte Berichte genügen die Kameraangaben und Prüfsummen in `stage.json`. Verwende für exakte Vergleiche dieselbe Rechenumgebung.

Ein verschobener Zielanker kann bei identischen Einstellungen eine andere Aufnahme ergeben. In diesem Fall stoppt der Vergleich. Verdeckt eine neue Strebe einen Pflichtpunkt, nennt `design.json` unter `failure.report` die betroffene Kamera und bei einem Sichttreffer das erste betroffene Setbild, den Punkt und das Hindernis. Ändere das Objekt oder plane bewusst eine neue Fahrt ohne `--cameras-from`. Für die Identität des gesamten Ortes gibt es weiterhin `stage --match`. Ein Entwurf mit `--draft-only` hat keine Kameraprüfung.

### Die Kamera bei einer Maßänderung stehen lassen

Soll der Pfosten im Bild wandern, während die Kamera ihre Fahrt behält? Ergänze `--lock-mounts` wie im [Vergleich am Anleger](See.md#den-pfosten-versetzen). Meridian speichert zu jeder Kamera in `stage.json` den ursprünglichen Bezugsrahmen mit Orientierung und Position. Bei feststehenden Kamerazielen wird die Kurve in ihrem alten Koordinatensystem abgetastet. So bleiben auch eine Fahrt mit Schwenk und eine Schärfeverlagerung zwischen ortsfesten Punkten reproduzierbar.

Der Wert `locked_mounts` zählt festgehaltene Kameras über beide Formate. Fünf Einstellungen mit fünf festen Zielen ergeben zehn. Ziele an bewegten Objekten und bewegliche Schärfepunkte folgen weiter ihrer Animation. Die Prüfung umfasst auch deren Kameras. Ein Unterschied an einem einzigen ganzen Bild bricht den Vergleich ab. Die Prüfung der neuen Sichtlinien bleibt aktiv. Bei einer erneuten Übernahme bleibt die gespeicherte Basis erhalten.

Für Berichte vor `0.6.1.dev6` braucht die Option den unveränderten ursprünglichen Ordner `sets` neben `stage.json`. Das Studio vergleicht dessen Projektkennung mit der des Berichts. Spätere Dateien enthalten den Bezugsrahmen pro Format unter `shots[].lenses.<Format>.mount`. Dort steht `null` bei einem animierten Ziel. Zum erneuten Ausrichten auf einen verschobenen Pfosten lasse beide Schalter weg und erzeuge eine neue Aufnahme.

### Kamerafahrten während der Belichtung prüfen

Für einen Bildvergleich mit Bewegungsunschärfe können gleiche Positionen am Bildanfang zu wenig sein. Eine andere Kurve kann zwischen zwei Bildern ausscheren und im nächsten wieder dieselbe Position erreichen. Übernimm Probenzahl und Verschlusswinkel aus dem geplanten Dreh. Das folgende Beispiel nutzt 21 Proben und 90 Grad pro Bild.

```powershell
.\studio.cmd camera-check .work/alt/shoot/stage.json .work/neu/shoot/stage.json --samples 21 --shutter 90 --json
```

Beide `stage.json` benötigen jeweils ihre unveränderten `sets`. Die Prüfung wertet die echten Kameras einschließlich animierter Aufhängungen und Schärfepunkte aus. Sie prüft auch die gespeicherten Projektkennungen und vorhandenen Prüfsummen der betrachteten Bildfolgen. Alternativ kannst du zwei einzelne Projektordner, Szenendateien oder fertige `production.yaml` mit festem Schnitt verwenden. Plane eine angeforderte `coverage` vor dem Vergleich und gib die erzeugten Sets an. Weltbezeichnungen, Einstellungen, Reihenfolge, Bildrate und Zeitbereiche müssen übereinstimmen.

Die Vorgabe prüft beide Bildformate bei einer Probe pro Bild. Mit `--format 16x9` oder `--format 9x16` wählst du eine einzelne Spur. `frame_checks` zählt die ganzzahligen Kamerastände. `sample_checks` zählt zusätzlich jede Probe im Belichtungsfenster. Dabei nutzt der Vergleich dieselben Zeitpunkte wie der Film, einschließlich der Verschiebung am Anfang und Ende einer Einstellung. Bei einer einzigen Probe oder null Grad liegen alle Proben auf dem ganzzahligen Zeitpunkt. Die Prüfsummen umfassen Position, Ziel, Blickrichtung, Bildhochachse, Bildwinkel, Schärfeabstand, Blendenradius und Belichtung als ungerundete 64-Bit-Werte.

- Bei Exitcode `0` stimmen alle geprüften Kamerastände bitweise überein. Für eine Einstellung mit abweichender Beleuchtung können die Kamerawerte vollständig gleich sein.
- Bei Exitcode `3` zeigt `first_difference` das erste abweichende Filmbild ab 0. `sample` zählt ab 1 und ist bei der ganzzahligen Prüfung `null`. `local_time` misst die Zeit in Bildern ab Setbeginn. `tracks[].max_delta` führt die größten Abstände pro Feld in Metern, Grad oder Belichtungsstufen sowie die euklidischen Abstände der Richtungsvektoren auf.
- Bei Exitcode `2` korrigiere zuerst Eingaben, Zeitplan oder veraltete Zuordnungen.

Die Prüfung öffnet keinen Grafikkontext. Sie vergleicht die Kamera in Weltkoordinaten. Sichtlinien, Kollisionen, die tatsächlich gerasterten Bildpunkte sowie Abweichungen zwischen unterschiedlichen Verschlusswinkeln prüfst du gesondert. Nutze anschließend `check` und eine gerenderte Stichprobe für beide Varianten.

## Sicht auf ein Detail freihalten

Bei Kameraangaben unter `shots` stehen unter `must_see` die Punkte, die während einer Einstellung zwingend sichtbar bleiben sollen. Für das Tor zum Schrein setzt der Bergdorfentwurf zum Beispiel die Glocke und die Vorderseiten der Laternen voraus. Sind alle Kameravorschläge für eine Ansicht unbrauchbar, kann das Studio begrenzt in die Dekoration eingreifen.

```powershell
.\studio.cmd design .work/bergdorf/brief.json --guide .work/holz.yaml --cameras-from .work/bergdorf/shoot/stage.json --protect-views --out .work/freie-sicht --json
```

`--protect-views` geht auch ohne festgelegte Kameras. Die freie Suche nach einem Kamerapaar läuft zuerst. Wenn die Aufnahme bereits funktioniert, bleiben Entwurf und Geometrie unverändert.

- Bei einer Verdeckung untersucht Meridian den Weg von der Kamera zum verdeckten Punkt. Die andere Bildrichtung und weitere Pflichtpunkte derselben Einstellung gehen in den Vorschlag ein. Die Vorauswahl nutzt höchstens 8.192 Sichtlinien. Sehr lange Einstellungen werden dafür ausgedünnt.
- Auf einer Ablage sucht Meridian für Einzelstücke nach dem nächsten freien Platz in der gleichen Zone. Befestigte Gegenstände, vorgegebene Positionen, Gruppen und direkte Kameraziele bleiben erhalten. Für die Suche gelten die gemessenen Außenmaße und Abstände zu den übrigen Gegenständen. Der angenommene Mittelpunkt steht danach als `at` in der neuen Regie.
- Am Schrein dürfen die fünf Papierstreifen auf ihrem Seil verrücken. Meridian verschiebt möglichst wenige Befestigungen und behält Reihenfolge und Mindestabstand bei. Die fünf Zahlen unter `objects.gate.params.ribbons` bezeichnen Knoten auf dem Seil von 5 bis 43 in Abständen von mindestens vier Schritten. Eigene Knotenvorgaben gelten als fest.
- Die Vorschläge werden in höchstens zwei vollständigen Neuaufbauten geprüft. Erst wenn auch die Nachbarpositionen erhalten sind, die Sichttests beider Formate an allen ganzen Bildern bestehen und gegebenenfalls sämtliche Kameraprüfsummen übereinstimmen, wird ein Vorschlag übernommen. Bei Fehlschlag erhältst du den ursprünglichen Entwurf und die erste Fehlermeldung. Die Quelldateien bleiben unverändert. Die [Selbstkontrolle](Selbstkontrolle.md) rechnet diese Versuche auf die zwei Korrekturrunden des Auftrags an.

Prüfe in `Design.html` die übernommenen Änderungen. In `design.json` stehen sie unter `sightlines.changes`. Unter `sightlines.attempts` stehen auch abgelehnte Versuche mit Einstellung, Bildrichtung, erster betroffener Bildnummer und Hindernis. Nur `applied: true` kennzeichnet einen geänderten Aufbau. Mit der neuen `guide.yaml`, dem exportierten `brief.json` und gegebenenfalls der ursprünglichen Kamera lassen sich die Änderungen ohne erneute Suche nach freien Positionen reproduzieren.

Verdeckungen außerhalb der Pflichtpunkte, etwa eine Hand vor einer Aufschrift, bleiben eine eigene Sichtaufgabe. Das Verfahren kann an einem belegten Tisch, einer festen Strebe, einer verdeckten Fläche ohne brauchbare Grundansicht oder einer zu dichten Nebelwand scheitern.

## Grenzen der Vorschau

Mit `--preview-height 360` erzeugt `design` auf der CPU für bis zu 20 Einstellungen je eine Modellansicht. Sie zeigt das mittlere Bild der Einstellung. `--preview-height 0` überspringt diesen Schritt. Die Regie kann in `Design.html` so die Aufstellung prüfen und sich für ein Motiv entscheiden. Die Lichtprobe setzt eine starre Szene voraus. Für die endgültige Wirkung von Glanz, Brechung und Schatten dient ein Filmbild derselben Kamera.

Die Vorschau verteilt Richtungen für das indirekte Licht in Gruppen von vier mal vier Pixeln. Bei leuchtenden Dreiecken schickt sie zusätzlich einen Strahl zu einem Punkt auf einer der Leuchtflächen. Fläche und Helligkeit bestimmen die Wahrscheinlichkeit. Trifft der Strahl vorher auf eine undurchsichtige Wand, bleibt der Beitrag aus. Bei einem Treffer teilen sich die zufällige Richtung und der gezielte Strahl den Beitrag im Verhältnis ihrer Wahrscheinlichkeitsdichten. Das verhindert doppelte Helligkeit bei großen Lichtquellen und reduziert helle Sprenkel bei kleinen. Eine Spiegelung in einer festen Richtung behält die volle Leuchtdichte. Die separate Lichtberechnung des Films bleibt davon unabhängig.

Die Vorlagen decken Bergtal, [Seeufer](See.md), Gewächshaus, Werkstatt, Pumpenraum, Archiv und Innenraum ab. Das Studio kann zusätzliche Motive anhand eines Fotos allein nicht frei modellieren. Die Bachoberfläche, Strömung und Schaumspuren werden prozedural erzeugt. Wasser flutet keine angrenzenden Räume. Ein [sichtbarer Blitz](Blitz.md) braucht einen gemeinsamen freien Himmelsausschnitt in beiden Formaten. Die vorberechnete indirekte Beleuchtung bleibt während der Windbewegung stabil.
