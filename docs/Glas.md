# Die Stärke einer Scheibe im Film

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

## So wählt man die Werte

1. Miss die Dicke an der Kante oder verwende die Abmessung des Bauteils. Gib Millimeter zwischen 0 und 500 an. Bei einer Vitrine kontrolliere die Position der Rückseite im Verhältnis zum dahinterliegenden Objekt.
2. `reflectance` ist der senkrechte Reflexionsanteil **einer Grenzfläche** in Luft. 0,04 entspricht einem Brechungsindex von 1,5. Bei klarem Material reflektieren beide Flächen zusammen in dieser Richtung etwa 7,69 Prozent.
3. `absorption_m` gibt pro Meter drei nichtnegative Werte in linearem RGB an. Die Vorgabe ist farblos. Aus der inneren Durchlässigkeit `T` auf dem Weg `s` in Metern ergibt sich jeder Koeffizient als `-ln(T) / s`. Trenne bei einer Messung zunächst Spiegelungen und den Lichtverlust an den Grenzflächen ab. Eine bereits belichtete Aufnahme mit unbekannter Farbkurve erlaubt nur eine Schätzung.
4. Prüfe mit `studio.cmd inspect SZENE --frame 0 --json` unter `slabs` die Sicht zur Scheibenmitte. Der Index zählt ab null. `distance_m` ist die einfache Weglänge im Glas, `lateral_m` der Versatz zwischen den parallelen Luftstrahlen. `reflectance` und `transmission` enthalten die drei Gewichte vor Verschmutzung und Streuung. Die Werte hängen von der Sicht zur Mitte ab und ersetzen keine Prüfung auf Sichtbarkeit oder Bildausschnitt.
5. Rendere zuerst dieselbe Aufnahme mit Dicke 0 ohne Absorption sowie mit dem gewählten Material. Prüfe eine schräge Kante vor einer hellen Fläche, dann eine nahezu senkrechte Einstellung. Bei Bewegung achte auf Rahmen, Bildrand und Verdeckungen. Die [Filmkanäle](Filmkanaele.md) halten die Farbänderung im Scheibenbeitrag fest.

Die Kamera prüft den Abstand zu den endlichen Glasflächen einschließlich bewegter Befestigungen, bevor sie die vordere Schnittebene festlegt. So kann eine Scheibe dicht vor dem Objektiv sichtbar bleiben, selbst wenn erst in mehreren Metern Entfernung eine feste Wand steht.

## Rechnung und Grenzen

Die Brechung am Eintritt folgt dem Snelliusschen Gesetz. Die Gewichtung verwendet für beide Polarisationsrichtungen getrennte Fresnel-Terme, exponentielle Absorption entlang des Weges und die geometrische Summe inkohärenter interner Reflexionen. Die ausgetretenen Strahlen verlaufen wieder parallel zur ursprünglichen Richtung. Grundlage für Brechung und Reflexion ist [Physically Based Rendering, Specular Reflection and Transmission](https://pbr-book.org/4ed/Reflection_Models/Specular_Reflection_and_Transmission).

Vor jeder dicken Scheibe kopiert der Renderer die bisherige lineare Farbe und Tiefe der laufenden Kameraprobe. Er sucht die verschobene Bildposition mit bis zu vier Tiefenabfragen und verwirft ungeeignete Nachbarn bei der Filterung. Bei einer Abdeckung vor der Scheibe, fehlender Tiefeninformation am Bildrand oder einer unplausiblen Projektion dient die ursprüngliche Farbe als Rückfall. Die Reflexion folgt weiter der eingestellten Spiegelqualität. Tropfen und Schlieren verändern Glanz und Streuung, die Brechung verwendet die ebene Grundfläche.

Das Verfahren sieht ausschließlich die bereits vorhandenen Bilddaten. Es rekonstruiert keine verdeckten Rückseiten, seitlichen Glaskanten, räumlich getrennten Geisterbilder oder Brennlinien am Boden. Bei übereinanderliegenden transparenten Ebenen bleibt die Tiefeninformation der deckenden Geometrie maßgeblich. Dicke und Färbung verändern weder die vorberechnete Beleuchtung noch die Kollisionsform, die Objektmaske oder die Bewegungsvektoren hinter dem Glas. Verwende für die Freigabe den Filmdurchgang. Die vereinfachten Vorschauen können abweichen.

`tests/test_glass.py` prüft Energie, Filterung, alte Eingabedateien und mit `MERIDIAN_GPU_TESTS=1` den projizierten Versatz einer Lichtkante in zwei Entfernungen und beiden Neigungen. Die auffällige Dicke von 84 Millimetern in dieser Messung trennt das Signal auch im kleinen Prüfbild von Rundungsfehlern.
