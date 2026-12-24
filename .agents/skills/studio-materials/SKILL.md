---
name: studio-materials
description: "Use when a Meridian object looks synthetic, tiled, overly shiny, washed out or incorrectly textured. Wähle die passende Oberfläche, prüfe PBR-Kanäle, reale Kanten, Typografie und Abnutzung im finalen Bildmaßstab."
---

# Meridian · Materialien

<!--STUDIO_ROOT-->

Bei [3D-Schrift](../../../docs/Schrift.md) lege Vorderseite und Seitenflächen getrennt fest. Prüfe die Kanten schräg im Gegenlicht. `face: light` gibt der Front Leuchtkraft. Schalte bei Bedarf ein Panel für die Umgebung über denselben Lichtkreis und kontrolliere das lesbare Ergebnis mit Bloom und der vorgesehenen Belichtung.

## Transparente Materialien

Für Flaschen, Trinkgläser und Vorratsgläser nimm [Glas und Flüssigkeiten](../../../docs/Glas.md) und das Rezept `set.glass@1`. Wähle je eine Referenz für Seitenprofil und Gegenlicht. Schätze Wandstärke und Flüssigkeitshöhe getrennt. Prüfe in einem Filmstandbild die Brechung an einer Kante hinter dem Gefäß. Halte Gefäße mit `fill` aufrecht. Verwende für Scheiben im Grundriss `glazing` und `residue`. Prüfe bei `shattered`, ob Einschlag, Blickrichtung und Rahmen zueinander passen. Die [Apotheke](../../../fixtures/glass/studio/scene.yaml) zeigt die Einstellungen für alle vier Ansichten.

Prüfe zuerst eine große Referenz derselben Oberfläche bei schrägem Lichteinfall. Lege fest, wo Metall freiliegt, wo Lack oder Isolierung darüber liegt und welche Teile regelmäßig angefasst werden.

In der [Selbstkontrolle](../../../docs/Selbstkontrolle.md) bewerte Material und Alterung getrennt. Prüfe Glanz, Kantenlicht, Fugen und Gebrauchsspuren an Griffen und Auflagen. Vergleiche dasselbe Objekt über die Einstellungen. Benenne im Feld `note` die konkrete Stelle. Schlage nur dann `objects.ID.color` oder `objects.ID.wear` vor, wenn das gewählte Rezept sie unterstützt. Wenn der Eindruck aus der Geometrie kommt, dokumentiere den offenen Modellfehler.

## Zuordnung

- Nutze für `kit.solid@1` die Oberflächen aus `.\studio.cmd describe kit.solid@1 --json`. Angegebene Farben sind sechs hexadezimale sRGB-Ziffern ohne Raute. Setze sie in YAML in Anführungszeichen. Ein fester Weißabgleich erleichtert den Vergleich.
- Nutze bei importierten GLBs die metallisch-raue Materialdefinition des Modells. Grundfarbe und Emissionsfarbe sind Farbdaten. Rauheit, Metallanteil, Okklusion und Normalkarte sind Datenkanäle. Prüfe gedrehte Normalen und Nahtverläufe in Streiflicht. Eingebackene Schatten auf der Grundfarbe können bei neuer Beleuchtung doppelt erscheinen.
- Baue Fasen, offene Fugen, Anschlüsse, Griffe, Prägungen und alle Details, die die Silhouette oder den Schatten verändern, geometrisch. Halte Verschleiß und Kratzer im lokalen Koordinatensystem. Nutze das kleinste plausible Maß der Vorlage. Prüfe Schriftzeichen aus der finalen Kamera.
- Nimm Vorlagen für eine Oberflächenstudie als `material` auf. `texture` ist dem equirektangulären Planetenpaar vorbehalten. Importiere eigene Oberflächenkarten in dieser Version eingebettet in ein GLB.

## Vorhandene Flächen ausarbeiten

1. Lies `docs/Formteile.md`. Erzeuge für die relevanten Varianten `catalog --assets "layby.pump@1,layby.pump@2,kit.punch@1" --out .work/teile --json`. Lies `finish_slots` der tatsächlich gebauten Variante aus `compile`. Entscheide die Werkstoffart anhand der Referenzen. Helle Farbe allein sagt wenig über Metall, Kunststoff oder Lack.
2. Nutze `detail: {geometry: false}` im Set für einen reinen Materialdurchlauf. `detail: {}` wählt zusätzlich Folgemodelle mit eigenen Materialien und rundet geeignete Quader ab. Die möglichen Eingriffe, ihre Kombination und die Ausnahmen stehen in der Anleitung. Die CPU-Ansichten im Katalog zeigen die Ausgangsform.
3. Für einzelne starre Teile verwende `finish_map: {enamel: porcelain, chrome: brightwork}`, sofern beide Quellen tatsächlich vorkommen. Eine solche Vorgabe schützt das ganze Teil vor dem automatischen Wechsel. Das gilt auch für weitere Flächen an diesem Objekt. Nutze `edge_mm` am Generator für die gewünschte Kante. Bei `.mprop` sind die Kanten bereits geformt.
4. Prüfe Krümmung und Abrieb in einer Nahaufnahme, die Silhouette im Gegenlicht und die ruhende Oberfläche bei Kamerabewegung. Bei Regen auch Lichtreflex, Tropfengröße und Schatten auf der trockenen Seite sichten.

## Den richtigen Teil treffen

Nutze für ein starres Set `inspect <Set> --frame N --height 1080 --pixel X Y --json`. Nimm die kurze Kante der tatsächlichen Aufnahme, für das Hochformat zusätzlich `--portrait`. Bild und Pixel beginnen bei null. Übernimm aus `surfaces.samples` die Objektkennung, `material` und die ursprüngliche `finish_slot` für die Zuordnung. Bei `null` kann diese Fläche keine freie Neubelegung erhalten. Die Treffer gelten für die Grundfläche unter dem Druck. In Spiegelungen findest du die reflektierende Fläche. Prüfe im Zweifel mehrere Punkte abseits der Kanten. Für größere Vergleiche gibt es die [Flächenkarte](../../../docs/Formteile.md#eine-stelle-im-bild-messen) über `--surface-map messung.npz`. Beurteile Licht, Bewegungsunschärfe und Glanz im fertigen Film.

## Maschinen und Gebäude

- Probiere bei Gehäusen `cast` für Gusseisen oder `enamel` für Lack. Setze `brass` und `copper` nur dort ein, wo das Metall zu sehen ist. Für Formteile eignen sich `phenolic` und `gum`. Verwende bei Wänden `masonry` oder `ceramic`. Fugen folgen den lokalen Achsen in Metern.
- Bei wiederkehrenden Aufnahmen behalte Set-Seed, Objekt-ID und gegebenenfalls den Objekt-Seed bei. Prüfe bei einer Drehung, ob ein markanter Abplatzer dem Werkstück folgt. Vergleiche ein Bild vor und nach der Bewegung sowie dieselbe Position nach einem Zeitsprung.
- Wähle für den detaillierten Werkraum `hall: {asset: room.works@2}`. Der Abschnitt „Details im Wasserwerk“ in `docs/Szenenbau.md` zeigt die Glaspositionen. Die Schutzscheiben stehen unter `environment.panes`. Übernimm sie bei einer Kopie der Baugruppe mit den passenden Objekt-IDs.

- Bei schrägen Durchblicken mit nahen Kanten setze unter `environment.panes` die gemessene `thickness_mm` und gegebenenfalls `absorption_m` in linearem RGB pro Meter. Prüfe mit `inspect --frame N --json` die Werte `slabs`, danach zwei echte Filmbilder mit schräger und gerader Sicht. Lies [Glas](../../../docs/Glas.md) zu Platzbedarf, Bildrand und Verdeckungen.

## Nasse Flächen

`asphalt`, `puddle` und `carpaint` reagieren unterschiedlich auf `environment.rain`. Baue eine begrenzte Wasserfläche mit flachem Übergang und einem kleinen Höhenunterschied zum Untergrund. Vermeide zwei koplanare Schichten. Die Spuren auf dem Fahrzeug bleiben nach der Einfahrt unter ein Dach am Lack haften. `environment.panes[].beads` steuert Resttropfen auf Glas. Prüfe das Detail mit fahrender Kamera, auch an dünnen Lichtkanten. Bei störendem Monte-Carlo-Rauschen vergleiche zwei direkte Nachbarbilder und teste `environment.denoise` zwischen 0 und 1. Die Rekonstruktion wirkt bei mehreren Samples und benötigt keine Vorgängerbilder.

## Importierter Klarlack

Prüfe bei einer gelieferten GLB den Eintrag `clearcoat_materials` im Modellbericht. Bei `KHR_materials_clearcoat` sind die Deckung, Rauheit und Oberflächennormale des Lacks von denen des Grundmaterials unabhängig. Lass die ältere Angabe `extras.meridian.coat` dort aus. Prüfe [Lack im Film](../../../docs/Klarlack.md) mit einem großen Licht im Reflex, einer seitlichen Kamera und einer Version ohne Beschichtung. Kontrolliere Geometrie, Belichtung und Abnutzung bei unveränderter Kamera.

## Licht unter einer Oberfläche

Verwende an einer maßstäblichen GLB `extras.meridian.scatter_mm` als Array dreier Längen nur bei einem passenden durchscheinenden Material. Prüfe [Streuung](../../../docs/Streuung.md) an einer scharfen Lichtkante und an einem farbigen Nachbarteil in zwei Entfernungen. In `passes` zeigt der signierte Kanal `diffusion` die Änderung. Schalte ihn im Mischer auf null, um die Grundbeleuchtung mit demselben Bild zu prüfen.

Soll Gegenlicht durch das Material scheinen, prüfe die Richtungen und die tatsächliche Wandstärke. Wähle für eine geschlossene GLB-Fläche [`extras.meridian.translucency`](../../../docs/Streuung.md#gegenlicht-durch-einen-geschlossenen-körper) mit `length_mm` für RGB und `strength`. Prüfe mit unveränderter Kamera die leuchtende und die verdeckte Seite einer Probe. Kontrolliere bei Bewegung auch das Bild nach der stärksten Verformung und die Wiederholung der Ausgangslage. Beschreibe `scatter_mm` und den Lichtdurchgang getrennt.

## Probe unter identischen Bedingungen

```powershell
.\studio.cmd frame projects\orbital --frame 308 --profile master --samples 24 --out .work\greifer.png --json
.\studio.cmd frame projects\orbital --frame 308 --profile master --samples 24 --no-reflections --out .work\umgebung.png --json
```

Öffne beide Bilder. `--no-reflections` schaltet die Geometriestrahlen für Glanz aus, die Umgebungsnäherung bleibt aktiv. Vergleiche Metall und Lack am selben Rand, kontrolliere Flimmern in benachbarten Bildern. Ändere einen Parameter je Vergleich. Prüfe nach einer Korrektur immer auch die Totale und die bewegte Ansicht.

## Gebrauchte Gegenstände

Prüfe bei [starren GLB-Importen](../../../docs/Modellbeschaffung.md#alterung-von-glb-modellen) die Originaltexturen vor jeder zusätzlichen Alterung. `study` nennt die lokalen `aging_slots`. Bei lackiertem Blech kann ein niedriger Metallwert die intakte Beschichtung beschreiben. Wähle dafür etwa `surfaces: {m0: painted-metal}` in `props.ID.glb_aging`. Schütze separat modellierte Beschriftungen mit `protect: [m1]`, falls die betreffende Datei diese Materialnummer hat. Prüfe am gebogenen Rand die Silhouette, Naht, Rauheit und Spiegelung. Eine Druckgrafik und ihr Träger im selben Material lassen sich über die Nummer nur gemeinsam schützen.

Trenne bei [Baukastenmodellen](../../../docs/Bauteile.md#alterung-und-schäden) in der Referenz Lackverlust und tatsächliche Schäden an der Silhouette. Setze in der Regie etwa `kit_aging: {wear: 0.65, damage: 0, seed: 378}` für einen gebrauchten, geraden Gegenstand. Erhöhe `damage` nur bei sichtbaren Verformungen. Prüfe im Filmbild unter Streiflicht eine Befestigung, eine Kante und eine unbeanspruchte Fläche. Das Modell speichert die Form, der Renderer ergänzt die feinen Materialspuren.

Liefere für eine [Nahaufnahme am Tisch](../../../docs/Nahaufnahmen.md) neben der Aufsicht eine schräge Ansicht bei Streiflicht. Prüfe Kanten und Fugen sowie die Standfläche im selben Maßstab. Nutze `close_detail` gezielt an Hartholz, Buch oder Geschirr. Für eine gefüllte Tasse kontrolliere `liquid` und `drink`, den Meniskus an der Wand und den Blick über den Henkel. Am Modell kann `mug:water` die Mitte der Flüssigkeit markieren. Verwende für die Füllung ein aufrechtes Gefäß. Bei verdächtigen Flecken vergleiche an derselben Stelle eine Aufnahme mit 128 und eine mit 1.024 Lichtpfaden. Halte die Zahl der Kameraproben fest und prüfe dunkle Fugen getrennt von der freien Fläche.

Beurteile die Brechung im Filmbild. Lege für eine optische Kontrolle eine kleine, klar begrenzte Marke in ein ruhendes, aufrechtes Gefäß und vergleiche die sichtbare Kante trocken und unter Wasser aus derselben schrägen Richtung. Halte Kamera, Objektposition und Bildformat fest. `tests/test_vessel.py` enthält eine Gegenprobe für den Rand und die Mitte einer Scheibe.
