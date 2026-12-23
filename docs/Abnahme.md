# Bewegungen und Bilder am Schnitt prüfen

Eine Lampe kann im Szenenplan aus sein und im fertigen Bild noch leuchten. Bei [Last Stop](LastStop.md) floss in der ersten Arbeitskopie ein Teil der vorherigen Belichtung in die Aufnahme hinein. Nur die getrennte Prüfung von Schalter, Leuchtschrift, Wasser und Dachlicht deckte den Fehler auf.

`proof` misst konkrete Erwartungen auf der Zeitachse der ausgewählten Fassung. Der Agent schreibt die Erwartungen in eine YAML-Datei. Nutze `schema proof --json` und den [vollständigen Beispielplan](../fixtures/laststop/proof.yaml). Die Prüfung läuft auf der CPU. `proxy` und `anchors` erzeugen die dafür nötigen Bilddaten auf der GPU.

## Ein Prüfplan für vier Arbeitsstände

Die folgenden Befehle setzen den [Drehplan mit Ton](LastStop.md#den-fertigen-entwurf-ausprobieren) voraus. Verwende neue Zielordner und halte das Profil bei der Wiederverwendung des Caches gleich. Du kannst einen vorhandenen Drehplan mit `--edit` prüfen, für ein direktes Szenenprojekt lässt du `--edit` weg und nimmst den Projektpfad.

```powershell
$film = '.work\nacht\dreh\production.yaml'
$regeln = 'fixtures\laststop\proof.yaml'
$cache = '.work\nacht\cache'
$masken = '.work\nacht\masken'
$probe = '.work\nacht\bilder'
.\studio.cmd proof $film $regeln --edit --phase motion --cache $cache --out .work\nacht\bewegung --json
.\studio.cmd proxy $film --edit --guides --height 288 --gpu-duty 30 --cache $cache --out $masken --json
.\studio.cmd proof $film $regeln --edit --phase guides --guides $masken --cache $cache --out .work\nacht\sicht --json
```

| Stand | Messung | Noch zu klären |
| --- | --- | --- |
| `motion` | Pose und Lichtpegel in jedem geforderten Bild | Sichtbarkeit und Pixel |
| `guides` | Zusätzlich die projizierte Fläche der Objekte | Glanz, Schatten, Farbe, Kontrast |
| `stills` | Zusätzlich Film-PNGs aus ausgewählten Zeitpunkten | Restliche Bilder und tatsächliche Kodierung |
| `final` | Alle angeforderten Messungen in allen geforderten Intervallen | Künstlerische Sichtung und gegebenenfalls HDR-Sichtabnahme |

`anchors --proof` wählt zu den Segmentgrenzen Anfang, Mitte und Ende der relevanten Bildintervalle und beide Seiten der festgelegten Signalwechsel. `--extra` ergänzt andere interessante Ansichten. Im Beispiel ergeben sich 30 unterschiedliche Bilder, mit den sechs Vergleichszeitpunkten insgesamt 35. Ein reiner Maskenwert benötigt kein hochwertiges Standbild.

```powershell
$profil = @('--profile','master','--height','432','--samples','12','--rays','128','--atlas','2048','--gpu-duty','30')
.\studio.cmd anchors $film --edit --reference $masken --proof $regeln --extra 60,92,139,170,198,248 --cache $cache --out $probe @profil --json
.\studio.cmd proof $film $regeln --edit --phase stills --guides $masken --anchors $probe --cache $cache --out .work\nacht\stichprobe --json
.\studio.cmd produce $film --cache $cache --out .work\nacht\film @profil --crf 13 --json
.\studio.cmd proof $film $regeln --edit --guides $masken --movie .work\nacht\film\production.json --cache $cache --out .work\nacht\abnahme --json
```

Für eine größere Ausgabe wähle vor `anchors` und `produce` dasselbe neue Profil und neue Ziele. Zum Beispiel

```powershell
$profil = @('--profile','master','--height','1080','--samples','96','--rays','512','--atlas','2048','--gpu-duty','29','--hdr')
```

`production.json` kontrolliert die Zuordnung zum Schnitt, die Geometrie und den Hash des abgenommenen SDR-Films. Die Ausrichtung folgt den Masken und ist ohne diese horizontal. Eine direkt übergebene H.264-MP4 ist auch möglich. In diesem Fall protokolliert das Studio den Filmhash und überprüft Takt, Format und Länge. Eine Bindung des Videos an einen Exportbeleg fehlt dann. Die Bildmessung erfolgt ausschließlich auf dem 8-Bit-SDR-Ergebnis.

## Vom Storyboard zum ersten Prüfplan

Wenn unabhängige Masken vorliegen, beurteile Kontur und sichtbare Merkmale zuerst mit dem [Formvergleich](Formvergleich.md). Bei derselben Figur in mehreren Bewegungen lassen sich dabei dieselben Marken weiterverwenden.

`stage` schreibt neben `production.yaml` einen Vorschlag in `checklist.yaml`. Er entsteht allein aus dem Drehplan. Das Studio liest dafür keine Testbilder. Ein fehlender Vorschlag oder ausgelassene Prüfungen sind bei `checklist` in `stage.json` vermerkt. Pro Plan gibt es höchstens 256 Regeln und zwei Millionen Einzelmessungen.

- Das Kameraziel muss in der Mitte der Einstellung wenigstens einen kleinen sichtbaren Anteil und mindestens einen schwachen Helligkeitswert aufweisen. Bei einer beabsichtigten Silhouette oder einem Zwischenschnitt ist diese Annahme zu prüfen.
- Der lokale Abstand zur erwarteten Pose muss an den Endpunkten einer Aktion und während des Halts stimmen. `translation_error_m` und `rotation_error_deg` vergleichen mit `expected` relativ zur Grundstellung des Objekts am aktuellen Träger. Die Form einer Fahrt zwischen den Endpunkten benötigt eigene Regeln.
- Für Lichtkreise kontrolliert der Plan die gehaltenen Pegel. Bei einem isolierten harten Wechsel innerhalb derselben Einstellung misst er zusätzlich die sichtbaren Leuchtflächen im Bild. Unmittelbar benachbarte Wechsel, Überblendungen, Schnitte und Lichtkarten ohne sichtbaren Sender erfordern eine eigene Prüfung.
- Bei einer expliziten Schärfefahrt prüft der Entwurf beide Ebenen an beiden Enden. Bei einem festen Fokusziel kontrolliert er den Unschärfekreis entlang der Fahrt.

Für `Last Stop` ergeben sich 41 Vorschläge. Der erste CPU-Lauf prüft 21 davon, darunter neun zur Optik.

```powershell
$entwurf = '.work\nacht\dreh\checklist.yaml'
.\studio.cmd proof $film $entwurf --edit --phase motion --cache $cache --out .work\nacht\vorschlag --json
.\studio.cmd proof $film $entwurf --edit --guides $masken --movie .work\nacht\film\production.json --cache $cache --out .work\nacht\kontrolle --json
```

`draft: true` setzt immer `partial: true` und `verified: false`. Lies die Vorschläge und entscheide, welche Erwartungen zum Auftrag gehören. Kopiere sinnvolle Regeln in einen eigenen Prüfplan. Ergänze unabhängige Beobachtungen, etwa den gemessenen Radumfang und die unbeteiligte Dachbeleuchtung. Halte den Plan vor der Korrektur fest. Der Prüfplan des Beispiels enthält 21 von Hand formulierte Regeln. Einige decken denselben Vorgang aus einer anderen Perspektive ab.

## Schärfe am Motiv messen

Eine Fahrt von der Pfütze zum Vordach ist in der fertigen Optik erst dann gut lesbar, wenn die beiden Ebenen sich sichtbar unterscheiden. Bei einer sehr kleinen Blendenöffnung können sich die Entfernungen im Plan ändern und beide Motive scharf bleiben. Für solche Fälle vergleicht `kind: focus` schon vor dem Rendern die Schärfeebene der aktiven Kamera und die aktuelle Position des Zielpunkts.

`metric: coc_px` gibt den **Durchmesser** des geometrischen Unschärfekreises in Pixeln an. Bei `height: 1080` ist das der Durchmesser im 1080 Zeilen hohen Referenzbild. Er hängt von der Entfernung entlang der Kameraachse ab. Der Abstand zur Kamera im Raum wäre bei einem Motiv nahe am Bildrand eine falsche Messgröße. Ein größerer Durchmesser bedeutet stärkere Unschärfe. `height` kann unabhängig von der Auflösung der weiter unten verwendeten Bildmasken gewählt werden. `portrait: true` prüft die eigenständige Hochformatkamera. Ohne diese Angabe wird die Querformatkamera geprüft.

`metric: plane_error_m` misst den absoluten Abstand zur Schärfeebene in Metern, unabhängig von der Blende. So lässt sich prüfen, ob der Fokus bei einer Kamerafahrt etwa auf dem Glas einer Anzeige bleibt. Die Messung gilt für den Mittelpunkt des jeweiligen Filmbildes. Sie sagt nichts über Sichtbarkeit, Kontrast, Bewegungsunschärfe während der Belichtung oder Glas vor dem Motiv aus. Ein Punkt hinter der Kamera lässt sich nicht prüfen. Verwende ein Intervall, in dem seine Tiefe positiv ist.

Der Vergleich am [Vorplatz](../fixtures/laststop/focus.yaml) prüft drei Einstellungen. Der [Blick von der Kasse](../fixtures/laststop/cashier.yaml) kombiniert Schärfe, Regenschutz, Standposition, sichtbare Bildflächen und Messungen im fertigen Film. Eine Öldose ist nur dann ein guter Ausgangspunkt für die Kamerafahrt, wenn sie im Bild bleibt. Nutze dazu `kind: picture` mit der Maske der Dose. Prüfe die bedruckte Seite im Render.

Die Kasse muss vorab gemäß [Anschluss und Rückkehr](LastStop.md#anschluss-und-rückkehr) gebaut sein. Für den letzten Schritt wird auch der kleine Folgefilm benötigt.

```powershell
.\studio.cmd proof $film fixtures\laststop\focus.yaml --edit --phase motion --cache $cache --out .work\nacht\schaerfe --json
$kasse = '.work\nacht\kasse\production.yaml'
.\studio.cmd proxy $kasse --edit --guides --height 288 --gpu-duty 30 --cache $cache --out .work\nacht\kassenmasken --json
.\studio.cmd proof $kasse fixtures\laststop\cashier.yaml --edit --guides .work\nacht\kassenmasken --phase guides --cache $cache --out .work\nacht\erster-blick --json
.\studio.cmd proof $kasse fixtures\laststop\cashier.yaml --edit --guides .work\nacht\kassenmasken --movie .work\nacht\anschluss\production.json --cache $cache --out .work\nacht\letzter-blick --json
```

Beim automatischen Vorschlag für einen Schärfewechsel muss die scharf gestellte Ebene zu Beginn und am Ende jeweils höchstens 0,5 Pixel Durchmesser ergeben. An der jeweils anderen Ebene soll der Wert mindestens 0,75 Pixel erreichen. Diese beiden Werte sind erste Prüfvorschläge für 1080 Zeilen. Entscheide sie nach Motiv, Blende und Lieferformat. Eine durchgehend scharf gewünschte Ebene kann über die gesamte Dauer geprüft werden. Der Vorschlag bleibt ein Entwurf, auch wenn sämtliche Tests bestehen.

## Licht und Spiegelung verfolgen

Bei einer ebenen reflektierenden Fläche trägt der Autor im Shot `reflector: {receiver: road}` ein. So erhält der Entwurf für einen geeigneten Schalter auch eine Messung des Widerscheins. Im Prüfplan selbst heißt das Feld `reflection`. Es ist sowohl mit `picture` als auch mit `response` kombinierbar.

```yaml
- id: licht-auf-asphalt
  kind: response
  start: 172
  stop: 175
  mask: script
  children: false
  reflection:
    receiver: road
    point: [0, 0, 0]
    normal: [0, 1, 0]
    tolerance_m: 0.04
    spread: 0.015
  direction: fall
  minimum_change: 0.06
  max_residual: 0.25
```

`mask` nennt das sichtbare Quellobjekt. `point` und `normal` beschreiben die Spiegelebene in lokalen Koordinaten des Empfängers. Aus Kameramatrix und Tiefe der sichtbaren Quellpixel berechnet das Studio deren virtuelle Position hinter der Ebene. Nach der Projektion lässt es seitlich einen Saum von `spread` mal Bildhöhe zu und behält nur sichtbare Pixel des Empfängers, die nahe genug an der Ebene liegen und deren Normale dazu passt. Das Studio misst die Helligkeit in der fertigen SDR-Aufnahme. Der Suchbereich kann andere Lichtquellen enthalten. Verdeckung der Quelle, Spiegel außerhalb des Blickfelds, gekrümmte Flächen oder eine starke Verzerrung erfordern andere Messbereiche.

`response` prüft genau drei Bilder ohne Schnitt. Hier wird beim Wechsel in Bild 173 verglichen, wie hell der Bereich in den Bildern 172, 173 und 174 ist. Voreingestellt ist das 85. Perzentil der Helligkeit. Bei `fall` muss der Wert vom ersten bis zum dritten Bild um mindestens 0,06 fallen, bei `rise` entsprechend zunehmen. Die Differenz von Bild zwei zu Bild drei darf höchstens 25 Prozent dieses Sprungs betragen. Leere Bereiche oder eine schwache Wirkung lassen den Test scheitern. So wird auch eine zu lange Belichtung am Schaltzeitpunkt sichtbar. `anchors --proof` fordert für diese Regeln alle drei Bilder an.

## Eine prüfbare Regel

Alle Bildnummern beginnen bei null. `stop` ist exklusiv. `cuts` enthält die ersten Bilder der nachfolgenden Einstellungen. Zeitabhängige Messungen laufen nach der endgültigen Schnittreihenfolge. Eine Zustandsprüfung bleibt innerhalb derselben Welt.

```yaml
version: 1
fps: 24
frames: 288
cuts: [72, 120, 168, 216]
checks:
  - id: halt
    kind: motion
    target: pickup
    metric: travel_m
    start: 120
    stop: 288
    maximum: 0.001
  - id: spiegel
    kind: picture
    metric: red
    region: [0.513, 0.827, 0.708, 0.988]
    percentile: 85
    start: 168
    stop: 216
    threshold: 0.19
    sequence: [1, 0, 1, 0, 1, 0]
    changes: [173, 176, 181, 183, 188]
    hint: Prüfe Röhre, Lichtkarte und Empfänger an beiden Seiten des Wechsels.
```

- **Bewegung** · `travel_m` summiert den zurückgelegten Weg, `turn_deg` die jeweils kleinsten Winkel zwischen aufeinanderfolgenden Posen. Die Winkelmessung ist bei mehr als 180° pro Bild mehrdeutig. `distance_m` misst den Abstand zu `relative_to` in jedem Bild. Für andere Messungen bestimmt `relative_to` den lokalen Bezug. `ground` projiziert Strecken auf die lokale XZ-Ebene.
- **Stromkreis** · `kind: circuit` und `circuit: sign` kontrollieren die Sollpegel der Szene. Prüfe bei reflektiertem Licht getrennt die betroffenen Flächen im Bild.
- **Maske** · `mask` bezeichnet eine Objekt-ID im aktiven Set. `children` schließt standardmäßig angehängte Teile ein. `area` misst den sichtbaren Anteil der Maske an der gewählten Region in den Steuerrasterbildern. Verdeckungen folgen deren Geometrie. Ein völlig verdecktes Ziel hat Fläche null. Bei Photometrie ist eine leere Maske ein fehlender Messwert, der die Regel scheitern lässt.
- **Bildregion** · `region` ist `[links, oben, rechts, unten]` in Bildanteilen mit Ursprung links oben. `luma` gewichtet R′, G′, B′ mit 0,2126, 0,7152 und 0,0722. `contrast` ist die Differenz der 95. und 5. Perzentile. `red` misst den positiven Überschuss von Rot über den größeren der anderen Kanäle. `green` und `blue` folgen derselben Regel. Ohne `percentile` wird bei Farbe und Helligkeit gemittelt. Die Werte beziehen sich auf kodierte Pixel in 0 bis 1.
- **Zeit** · `minimum` und `maximum` sind inklusive. Bei einer `sequence` definiert `threshold` die Schwelle für den Wert 1. `changes` gibt optional die exakten Wechsel nach dem Anfangszustand an. Ohne Wechselzeiten lässt sich eine mehrstufige Folge erst am vollständigen Verlauf belegen. Bei stark wandernden Bildteilen verwende die Maske oder kürzere feste Intervalle.

Mit [Kontaktmarken](Kontakt.md) lässt sich schon in der Phase `motion` beobachten, ob ein Schuh auf einer bewegten Trittfläche wegrutscht oder ein Finger durch den Griff dringt. Die Prüfung folgt auch Dreiecken einer verformten GLB-Figur.

## Eine Einfahrt vor dem Render prüfen

Im ersten Entwurf von Last Stop verlief ein Zaun durch den Pickup. Aus der tiefen Straßenkamera war er kaum zu erkennen. Der Agent änderte daraufhin die Einfahrt. Der [Fahrwegtest](../fixtures/laststop/passage.yaml) lässt sich an beiden Modellen wiederholen. Er vergleicht Karosserie, Vorderachse und Hinterachse mit sechs getrennten Festkörpern.

```powershell
.\studio.cmd proof $film fixtures\laststop\passage.yaml --edit --phase motion --cache $cache --out .work\nacht\einfahrt --json
```

```yaml
- id: einfahrt
  kind: passage
  target: pickup
  against: [edge, shelter, shop, regular, super, pylon]
  start: 0
  stop: 121
  section_m: 0.932
```

- `mode: sweep` prüft die Dreiecke am ersten Zeitpunkt und auf allen geraden Wegstücken bis einschließlich Bild 120. Dafür müssen beide Körper und alle Träger ihre Orientierung behalten. Bei Pfaden prüft das Studio über deren kubische Koeffizienten, ob die relative Bahn zwischen den Zeitpunkten auf der Verbindungsstrecke liegt. Bremsen und Anfahren sind zulässig. Eine Kurve außerhalb der Strecke ergibt eine Eingabemeldung. Die Kollision selbst wird mit den Trennachsen der Dreiecke berechnet. Anliegende Flächen zählen mit.
- `mode: samples` vergleicht auch gedrehte starre Teile an einzelnen Zeitpunkten. `substeps: 3` nimmt zwei Zwischenlagen und den folgenden ganzzahligen Zeitpunkt hinzu. So prüft das Beispiel je Achse 361 Lagen. Eine kurze Berührung dazwischen kann unentdeckt bleiben. Im Grundriss zeigt die gestrichelte Linie den Weg der Hüllboxmitte.
- Wähle die Hindernisse ausdrücklich. Die Fahrbahn darf die Reifen tragen. Nenne jedes unabhängig bewegte Teil in einer eigenen Regel. `target` und `against` beziehen sich auf die einzelnen Modelle ohne Kinder. Die Prüfung umfasst deren starre Dreiecksflächen außer den Markierungen `INK` und `LABEL`. Sie erfasst weder vollständig eingeschlossene Körper ohne Flächenkontakt noch separate Glasebenen, Darsteller, Wetter oder Partikel.
- `section_m` bestimmt ausschließlich die Höhe des horizontalen Schnitts in der Grafik von `Proof.html`. Die Kollisionsrechnung verwendet immer die gesamte Geometrie. Der Grundriss zeigt die erste geprüfte Lage oder einen gefundenen Kontakt. Die Kontur kann bei sehr hoher Dichte vereinfacht sein.
- Im Bericht steht je Intervall die Anzahl der berührten Hindernisse. `first_failure` nennt das ganzzahlige Bild am Ende des ersten betroffenen Intervalls. Unter `passage.witnesses` stehen bis zu 32 Beispiele mit Objekt, beiden Dreiecksindizes und `contact_frame`. Diese Angabe belegt einen Kontakt in Filmzeit. Die Reihenfolge der gefundenen Flächen garantiert keinen exakten Erstkontakt.

Ein Agent kann schon beim Schreiben des Storyboards in einer Aktion `passage: {against: [gate, post]}` setzen. `stage` schlägt dann automatisch eine passende Regel über die Aktion einschließlich ihrer Endlage vor. Bei Bedarf stehen auch `mode`, `substeps` und `section_m` zur Verfügung. Erst `proof` führt den Test aus. Ein Lösen oder Verschieben der Teile bleibt eine Entscheidung des Agenten.

## Regenschutz geometrisch kontrollieren

Es genügt ein kleines Gebiet mit klarer Erwartung. Über der Werkbank soll das Dach den direkten Regen abhalten. Auf dem Wasser davor soll er ankommen. Bei der Einfahrt wechselt der Schutz vorübergehend, weil der Wagen die fallenden Tropfen abfängt.

```powershell
.\studio.cmd proof $film fixtures\laststop\shelter.yaml --edit --phase motion --cache $cache --out .work\nacht\regen --json
```

```yaml
- id: vordach
  kind: rain
  start: 0
  stop: 288
  center: [0, 1.56, 0]
  size: [9, 5.4]
  grid: [45, 27]
  maximum: 0
```

`center` ist die Mitte der horizontalen Prüffläche in Weltmetern. `size` und `grid` stehen für die Ausdehnung und die Anzahl der Zellen entlang X und Z. Die Regel misst pro ganzem Bild den Anteil direkt erreichbarer Zellmitten. `maximum: 0` fordert Schutz und `minimum: 1` freien Himmel entlang des Fallvektors. Für zeitweiligen Schutz kannst du auch `threshold`, `sequence` und `changes` verwenden. Wähle eine Messhöhe knapp über dem Gegenstand oder Boden. Eine Fläche jenseits der Regenbox wird abgewiesen.

Der Test kommt ohne GPU aus. Von denselben Rastermitten wie bei der Regenabschattung verfolgt er den Weg gegen den Wind bis oberhalb des Volumens. Dreiecke, starre Bewegungen und Scheiben mit abgerundeten Ecken werden berücksichtigt. `Proof.html` zeigt den Grundriss über die geprüfte Zeit. Zeige auf eine Zelle, um Ort und Dauer abzulesen. `rain.open_frames` in `proof.json` enthält die Anzahl offener Bilder je Zelle. Die erste Zeile liegt bei kleinem Z. Wenn `texels` kleiner ist als `cells`, treffen mehrere Proben dieselbe Tiefenzelle. Erhöhe bei Bedarf die Auflösung in `environment.rain`.

Im [Prüfplan der Tankstelle](../fixtures/laststop/shelter.yaml) bleiben 1.215 Punkte unter dem Vordach und 136 über der Werkbank in allen 288 Bildern geschützt. Alle 336 Punkte an der Pfütze sind erreichbar. Die 99 Punkte auf der Zufahrt unterschreiten in Bild 9 den Grenzwert für freien Himmel und überschreiten ihn wieder in Bild 49. Eine weitere Karte erfasst den ganzen Hof.

Die Messung betrifft die direkte Flugbahn. Sie liefert keine Aussage zu Sichtbarkeit im Licht, Spritzern oder bereits nassen Flächen. Die geometrische Prüfung überspringt dünne Aufdrucke und verlangt starre Sets ohne maskierte Importmaterialien. An Dreieckskanten kann die Rasterung im Renderer ein anderes Ergebnis liefern. Untersuche im Zweifel die betroffene Stelle mit einer zweiten räumlichen Probe und kontrolliere das gerenderte Bild.

## Mit einem Fehler weiterarbeiten

`ok` gilt für den gewählten Aufruf. `verified` wird erst wahr, wenn alle Regeln eines freigegebenen Plans vollständig erfüllt sind. Eine Stichprobe meldet `partial` und listet die betroffenen Regeln unter `sampled`. Noch fehlende Messungen heißen `pending`. Bei einem reinen Bewegungsplan kann die Prüfung ohne Video vollständig sein.

Bei Exitcode 3 lies `proof.json`. `inspect` enthält das Filmbild, den Namen der Einstellung, das Set, die lokale Bildnummer und die betroffenen Regeln. `first_failure` nennt den ersten eindeutig falschen Wert. Eine falsche Reihenfolge ohne Sollzeiten hat unter Umständen keinen eindeutigen Fehlerzeitpunkt. Die vollständigen Werte und Hinweise stehen bei den einzelnen Regeln. Exitcode 2 steht für ein Problem mit den Eingaben, etwa unpassende Masken, eine veränderte PNG oder eine falsche Bildrate.

1. Untersuche das konkrete Bild und seine Nachbarn. Vergleiche Zustand, Maske und Pixel. Bei korrekter Kamera und falscher Wirkung überprüfe Reflexion, Beleuchtung und Sichtverdeckung.
2. Korrigiere im Autorenprojekt. Ändere einen Sollwert nur, wenn der Auftrag oder die Messstelle selbst falsch abgebildet war. Erhalte den ersten Bericht, damit sich die Korrektur nachvollziehen lässt.
3. Baue einen neuen Drehplan, sobald sich Kamera, Quelle oder Szene ändern. Erzeuge passende neue Steuerraster. Im unveränderten Set kann eine reine Lichtberechnung mit denselben Geometriedaten verglichen werden, sofern alle Identitäten übereinstimmen.
4. Überprüfe nach der Korrektur den fertigen Export. Sieh zusätzlich die Bewegungen, Kontakte, Strukturen und den Ton. Die Regeln entscheiden allein über die ausdrücklich gemessenen Eigenschaften.
