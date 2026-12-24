# Glas, Flüssigkeiten und Fensterschäden

Die [Apotheke](../fixtures/glass/studio/scene.yaml) ist ein vollständiges Beispiel mit zwei Blicken auf den Tisch und zwei auf die Scheiben. Alle vier Einstellungen verwenden dieselbe Geometrie und dasselbe Licht. Die gesamte Szene ist als YAML beschrieben.

```powershell
python studio.py describe set.glass@1 --json
python studio.py render fixtures/glass --profile preview --frames 24,72,120,168 --height 576 --samples 16 --atlas 2048 --rays 128 --gi hybrid --json
```

Für eine CPU-Aufnahme mit eingerichtetem Mesa setze `--llvmpipe` direkt vor `render`. Die schematische Planvorschau zeigt die Form und Aufstellung. Beurteile Durchsicht, Füllstand und Schatten im Filmbild.

## Vom Storyboard zum Gefäß

Ein Satz wie „Eine halbvolle grüne Glasflasche, ein Einmachglas und ein Trinkglas mit Wasser stehen auf dem Tisch“ liefert dem Agenten drei aufstellbare Objekte. Auch englische Bezeichnungen wie `bottle`, `vial`, `glass jar` und `tumbler` sind möglich. Eine Vorgabe der Regie hat Vorrang.

Liefere für eine konkrete Form eine gerade Seitenansicht mit einem bekannten Maß, eine schräge Ansicht von Mündung und Boden sowie ein Gegenlichtbild vor einem Fenster oder einem kontrastreichen Muster. Markiere für Flüssigkeiten zusätzlich die Höhe des Spiegels. Gib bei historischen Gefäßen Farbe, Verschluss und Etikett separat an. Der Agent liest die Maße aus den Referenzen und trägt sie in die Regie ein. Die automatische Worterkennung verwendet den Szenentext.

```yaml
version: 1
setting: interior
architecture: plan
density: bare
objects:
  table: {}
  bottle:
    on: table
    params:
      height: 0.195
      diameter: 0.091
      thickness_mm: 2.8
      color: "e18135"
      ior: 1.52
      fill: 0.48
      liquid_color: "f5feff"
      cap: cork
      label: true
      close_detail: true
  tumbler:
    on: table
    params: {fill: 0.64, liquid_color: "eca344"}
```

In einer frei beschriebenen Szene verwende `asset: set.glass@1`. Die Auflage liegt bei Y = 0. Die Anker `rim`, `water` und `label` bezeichnen Rand, Flüssigkeitshöhe und Etikettposition. Die Gläser können mit `attach: table:top` der Bewegung des Tisches folgen.

| Parameter | Bedeutung |
| --- | --- |
| `shape` | `bottle`, `jar` oder `tumbler` für Flasche, Vorratsglas oder Trinkglas |
| `height`, `diameter` | Höhe des Glaskörpers und Außendurchmesser in Metern vor `scale` |
| `thickness_mm` | Wandstärke am geraden Teil in Millimetern. Am Boden ist das Glas dicker. |
| `color` | Durchlassfarbe für 10 mm Glasweg als sRGB-Hexwert. `ffffff` ist farblos, `6ac497` grün, `e17e2f` braun. |
| `ior` | Brechungsindex des Festkörpers von 1,1 bis 2,0. Standard 1,52. |
| `fill` | Anteil der nutzbaren Innenhöhe zwischen 0 und 1. Eine verengte Schulter beeinflusst das Volumen. |
| `liquid_color` | Durchlassfarbe für 50 mm Flüssigkeit. Der Brechungsindex beträgt 1,333. |
| `cap`, `label` | `none`, `cork` oder `screw`. Das optionale Papieretikett trägt grafische Linien. Für lesbaren Text nutze [Beschriftung](Beschriftung.md). |
| `roughness`, `wear` | Streuung an der Wand und zusätzliche Mattierung durch Gebrauch. `close_detail: true` erhöht die Auflösung des Umfangs. |

Bei einer eigenen Glasform mit [portabler Geometrie](Requisiten.md) kann ein Generator `OPTICAL_GLASS` aus `meridian.generators.finishes` für geschlossene Körper mit nach außen gerichteten Normalen benutzen. Eine hohle Wand benötigt eine Innenfläche. `WET_GLASS` zeigt vom Glas in die Flüssigkeit, `MENISCUS` von dort in die Luft. Eine benetzte Innenwand ist eine gemeinsame Grenzfläche. Vermeide doppelte, übereinanderliegende Flächen. Das [Gefäßrezept](../meridian/generators/glassware.py) zeigt die Materialbelegung.

## Fenster

Für einen [Grundriss](Grundriss.md) wähle je Öffnung `glazing: clear`, `frosted`, `cracked` oder `shattered`. Die letzte Variante hat ein Loch und einzelne modellierte Splitter auf dem Sims. `residue` von 0 bis 1 regelt Beläge unabhängig von den Schäden. `broken: true` behält seine bisherige Bedeutung und entfernt die ganze Scheibe.

Eine separat gesetzte Scheibe erlaubt auch einen gezielten Einschlag. Der lokale Ursprung von `impact` liegt links unten. Eine fehlende Vorgabe verwendet einen Punkt im oberen linken Bereich. `frost` bestimmt die Streuung des Hintergrunds. Ein Wert über 0 aktiviert ohne andere Angabe eine 4 mm starke Scheibe.

```yaml
environment:
  panes:
    - pos: [0, 1.75, -2]
      size: [1.32, 1.69]
      thickness_mm: 4.2
      absorption_m: [1.72, 0.35, 1.0]
      fracture: shattered
      impact: [0.37, 0.62]
      residue: 0.74
```

## Die Stärke einer Scheibe im Film

Bei einer Aufnahme durch ein schräges Fenster wandert ein naher Griff im Bild weiter als ein Baum in der Ferne. Die Angabe `thickness_mm` unter `environment.panes` schaltet diese Rechnung für die gewählte Scheibe ein. Die Voreinstellung 0 behält den bisherigen dünnen Durchgang. So kann die Kamera durch eine Vitrine schauen und die weiter entfernt aufgebauten Fenster im selben Bild kostengünstig behandeln.

```yaml
environment:
  panes:
    - pos: [0, 1.4, 0]
      rot: [0, 40, 0]
      size: [1.6, 1.4]
      reflectance: 0.04
      roughness: 0.023
      thickness_mm: 12
      absorption_m: [2.4, 0.4, 1.3]
```

`pos` legt den ersten Schnittpunkt auf der lokalen XY-Ebene fest. Die Dicke wird von dort in Blickrichtung ins Material gemessen, senkrecht zur Fläche. Plane diesen Platz hinter der Scheibe bis zum Motiv ein. Von der anderen Seite dient dieselbe Ebene als Eintritt. Die Größenangabe `size` bleibt in Metern. Mit `attach` kann die Ebene einer Tür oder einem Instrument folgen.

### So wählt man die Werte

1. Miss die Dicke an der Kante oder verwende die Abmessung des Bauteils. Gib Millimeter zwischen 0 und 500 an. Bei einer Vitrine kontrolliere die Position der Rückseite im Verhältnis zum dahinterliegenden Objekt.
2. `reflectance` ist der senkrechte Reflexionsanteil **einer Grenzfläche** in Luft. 0,04 entspricht einem Brechungsindex von 1,5. Bei klarem Material reflektieren beide Flächen zusammen in dieser Richtung etwa 7,69 Prozent.
3. `absorption_m` gibt pro Meter drei nichtnegative Werte in linearem RGB an. Die Vorgabe ist farblos. Aus der inneren Durchlässigkeit `T` auf dem Weg `s` in Metern ergibt sich jeder Koeffizient als `-ln(T) / s`. Trenne bei einer Messung zunächst Spiegelungen und den Lichtverlust an den Grenzflächen ab. Eine bereits belichtete Aufnahme mit unbekannter Farbkurve erlaubt nur eine Schätzung.
4. Prüfe mit `studio.cmd inspect SZENE --frame 0 --json` unter `slabs` die Sicht zur Scheibenmitte. Der Index zählt ab null. `distance_m` ist die einfache Weglänge im Glas, `lateral_m` der Versatz zwischen den parallelen Luftstrahlen. `reflectance` und `transmission` enthalten die drei Gewichte vor Verschmutzung und Streuung. Die Werte hängen von der Sicht zur Mitte ab und ersetzen keine Prüfung auf Sichtbarkeit oder Bildausschnitt.
5. Rendere zuerst dieselbe Aufnahme mit Dicke 0 ohne Absorption sowie mit dem gewählten Material. Prüfe eine schräge Kante vor einer hellen Fläche, dann eine nahezu senkrechte Einstellung. Bei Bewegung achte auf Rahmen, Bildrand und Verdeckungen. Die [Filmkanäle](Filmkanaele.md) halten die Farbänderung im Scheibenbeitrag fest.

Die Kamera prüft den Abstand zu den endlichen Glasflächen einschließlich bewegter Befestigungen, bevor sie die vordere Schnittebene festlegt. So kann eine Scheibe dicht vor dem Objektiv sichtbar bleiben, selbst wenn erst in mehreren Metern Entfernung eine feste Wand steht.

### Rechnung und Grenzen

Die Brechung am Eintritt folgt dem Snelliusschen Gesetz. Die Gewichtung verwendet für beide Polarisationsrichtungen getrennte Fresnel-Terme, exponentielle Absorption entlang des Weges und die geometrische Summe inkohärenter interner Reflexionen. Die ausgetretenen Strahlen verlaufen wieder parallel zur ursprünglichen Richtung. Grundlage für Brechung und Reflexion ist [Physically Based Rendering, Specular Reflection and Transmission](https://pbr-book.org/4ed/Reflection_Models/Specular_Reflection_and_Transmission).

Vor jeder dicken Scheibe kopiert der Renderer die bisherige lineare Farbe und Tiefe der laufenden Kameraprobe. Er sucht die verschobene Bildposition mit bis zu vier Tiefenabfragen und verwirft ungeeignete Nachbarn bei der Filterung. Bei einer Abdeckung vor der Scheibe, fehlender Tiefeninformation am Bildrand oder einer unplausiblen Projektion dient die ursprüngliche Farbe als Rückfall. Die Reflexion folgt weiter der eingestellten Spiegelqualität. Tropfen und Schlieren verändern Glanz und Streuung, die Brechung verwendet die ebene Grundfläche.

Bei planen Scheiben verwendet die Brechung ausschließlich die bereits vorhandenen Bilddaten. Es rekonstruiert keine verdeckten Rückseiten, seitlichen Glaskanten, räumlich getrennten Geisterbilder oder Brennlinien am Boden. Bei übereinanderliegenden transparenten Ebenen bleibt die Tiefeninformation der deckenden Geometrie maßgeblich. Dicke und Färbung verändern weder die vorberechnete Beleuchtung noch die Kollisionsform, die Objektmaske oder die Bewegungsvektoren hinter dem Glas. Verwende für die Freigabe den Filmdurchgang. Die vereinfachten Vorschauen können abweichen.

`tests/test_glass.py` prüft Energie, Filterung, alte Eingabedateien und mit `MERIDIAN_GPU_TESTS=1` den projizierten Versatz einer Lichtkante in zwei Entfernungen und beiden Neigungen. Die auffällige Dicke von 84 Millimetern in dieser Messung trennt das Signal auch im kleinen Prüfbild von Rundungsfehlern.

## Bildkontrolle und Grenzen

- Prüfe im Gegenlicht die Verschiebung des Hintergrunds über und unter dem Flüssigkeitsspiegel. Drehe für eine zweite Ansicht die Kamera so weit, dass Rand und Boden getrennt lesbar sind.
- Die Kamera verfolgt bis zu zwölf Grenzflächen pro Pfad. Die Brechung verwendet die tatsächlichen Dreiecke und deren interpolierte Normalen. Lichtabsorption hängt von der Weglänge ab. Verdeckte oder außerhalb des Bilds liegende Treffer erhalten eine vereinfachte Strahlbeleuchtung.
- Farbige direkte Schatten und schwache innere Reflexionen sind Näherungen. Es gibt keine fokussierten Kaustiken. Das indirekte Licht behandelt Glas als durchlässig. Die Mehrkanalausgabe führt die optische Ebene unter `panes`.
- Die Flüssigkeit ist an das Gefäß gebunden. Halte gefüllte Gefäße aufrecht. Schwenken, Ausgießen, Schwappen und dynamisches Zerbrechen sind eigene Simulationen. Risse und Löcher der Fensterscheibe sind ortsfest im Material. Fremde Modelle behalten ihre bisherigen Materialien.
