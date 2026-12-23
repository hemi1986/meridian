# Lichtstreuung unter einer Oberfläche

Eine matte Kerze, ein Knopf aus milchigem Kunststoff oder eine dünne Schicht Wachs lässt Licht ein Stück in der Oberfläche wandern. Ein scharfer Reflex auf der äußeren Schicht kann darüber stehen bleiben. Verwende dafür an einer importierten GLB die optionalen Eigenschaften unter `extras.meridian`.

```json
{
  "extras": {
    "meridian": {
      "scatter_mm": [0.8, 0.46, 0.24]
    }
  }
}
```

Die Werte sind eine Testeinstellung. Bestimme reale Materialwerte anhand einer passenden Referenz mit bekannten Maßen und einer gut erkennbaren Schattenkante. Die Länge `d` je Farbkanal steuert die Abnahme des diffusen Anteils in Millimetern. 0 lässt den entsprechenden Kanal unverändert. Positive Werte können zwischen 0,001 und 20 liegen. Eine einzelne Zahl verwendet weiterhin den bisherigen Filter. Der Modellbericht zählt die Materialien mit dem neuen Profil unter `spectral_materials`.

## So prüfst du eine Aufnahme

- Kontrolliere, dass die Modellabmessungen in Metern stimmen. Vergleiche bei unveränderter Belichtung eine Nahaufnahme und eine zweite aus größerer Entfernung.
- Lege einen schmalen Schatten über das Objekt. Stelle eine andersfarbige Fläche knapp daneben. Der Schatten im streuenden Material soll weicher werden, das Nachbarteil soll seine eigene Farbe behalten.
- Rendere die [Filmkanäle](Filmkanaele.md) und vergleiche `diffusion` auf 0 und 1. Der Kanal enthält die signierte Änderung des diffusen Lichts. Die spiegelnde Schicht, kleine Glanzpunkte und Eigenleuchten bleiben im ursprünglichen Anteil. Der Wert 0 im Mischer entfernt die Änderung in derselben Belichtung.
- Prüfe bei Bewegung mehrere Bilder. Besonders aussagekräftig sind eine schmale Silhouette, eine schnell wandernde Schattenkante und eine Aufnahme mit sehr schrägem Blick.

## Rechnung

Das radiale Modell nach Christensen und Burley setzt sich aus zwei exponentiellen Verteilungen zusammen. Eine [Beschreibung im Referenzrenderer PBRT](https://github.com/mmp/pbrt-v3/blob/master/src/materials/disney.cpp) zeigt das normalisierte Profil. Meridian verwendet die Länge `d` direkt. Die integrierte Verteilung hat einen mittleren Abstand von `2,5 d`. Die Länge gibt daher keine feste äußere Grenze für die Wirkung an.

`diffusion.py` berechnet pro Material eine Tabelle mit zwanzig Abständen. Die Knoten folgen den Quantilen der gemischten Verteilung der aktiven Kanäle. Für jeden Farbkanal integriert Meridian auf den Intervallen die Energie und das erste radiale Moment. Die Aufteilung auf benachbarte Knoten enthält auch die verbleibende Energie des letzten Intervalls bis ins Unendliche. Eine so vorbereitete Tabelle gilt für alle Objektlagen und Kameraeinstellungen.

Im Film liegen die Abtastpunkte in der Tangentialebene der geometrischen Normale. Für jede Kameraprobe werden sie mit deren Projektion, Blendenposition und Bildversatz abgebildet. Die vier Bildnachbarn eines Tastpunkts erhalten eigene Prüfungen für Material, Zeichenobjekt, Tiefe und Neigung. Abgelehnte Nachbarn fallen aus der Normierung. Das hält eine gleichmäßig beleuchtete Oberfläche auch am Rand konstant.

## Grenzen

- Der Filter arbeitet auf aktuell sichtbaren Flächen. Für Licht von der Gegenseite gibt es zusätzlich die [Durchleuchtung geschlossener Körper](#gegenlicht-durch-einen-geschlossenen-körper).
- Der Test auf die Objektkennung arbeitet mit den Zeichenobjekten des Renderers. Im statischen Weltmesh können sich mehrere Bauteile eine Kennung und ein Material teilen. Eng aneinanderliegende parallele Flächen können sich dann trotz Tiefenprüfung beeinflussen.
- Grobe Texturen und stark projizierte geometrische Details können Bewegungsartefakte erzeugen. Das begrenzte Abtastraster ersetzt keine Messung am realen Material. Der mathematische Erhalt des mittleren Abstands gilt für das freie Profil vor Projektion, Bildschirmrand und Verdeckung.
- Bei aktiven drei Streulängen benötigt der Filmdurchgang einen zusätzlichen Oberflächenpuffer mit 16 Byte pro Pixel sowie eine kleine Tabelle pro Material. Für die Streuung an einem ganzen Set empfiehlt sich ein Test bei reduzierter Auflösung.

## Gegenlicht durch einen geschlossenen Körper

Bei einem Relief aus hellem Wachs oder Porzellan kann die Rückseite außerhalb des Bildes liegen. Mit `extras.meridian.translucency` erhält ein Teil der diffusen Farbe sein Licht durch den Körper. Der Filmrenderer misst dazu den Weg im Material. Eine glatte Vorderseite ohne Aufdruck kann so im Gegenlicht ein Muster aus der Wandstärke zeigen.

```json
{
  "extras": {
    "meridian": {
      "translucency": {
        "length_mm": [2.033, 1.86, 1.635],
        "strength": 0.734
      },
      "scatter_mm": [0.184, 0.143, 0.126]
    }
  }
}
```

Die Werte sind eine künstlerische Einstellung für ein kleines Relief. Der Herkunftsbericht einer GLB nennt die Zahl der Materialien mit aktiver Durchleuchtung unter `translucent_materials`.

1. Liefere jede durchleuchtete GLB-Fläche als volle, geschlossene Dreiecksgeometrie mit nach außen gerichteter Orientierung. Du kannst dieselbe Position für getrennte Normalen oder UV-Nähte wiederholen. Die Kanten müssen danach paarweise mit entgegengesetztem Umlauf vorliegen. Verwende pro geschlossenem Teil ein GLB-Primitive und `alphaMode: OPAQUE`. Der Import prüft die Ausgangsform. Kontrolliere bei einer Animation, ob die Oberfläche an den Extremstellungen intakt bleibt.
2. Gib `length_mm` als drei Abklinglängen in Millimetern an. Bei einem Weg von einer Abklinglänge bleiben etwa 37 Prozent der eingestrahlten Leistung übrig. Positive Werte liegen zwischen 0,001 und 100 mm. Der Wert 0 lässt eine Farbe im ursprünglichen diffusen Anteil.
3. Mit `strength` wählst du den Anteil des diffusen Lichts zwischen 0 und 1, den der Körper über den Weg von der Gegenseite erhalten soll. Der übrige Teil bleibt auf der Vorderseite. Metalle haben im Grundmaterial keinen diffusen Anteil. `strength` gleich 0 oder drei Längen gleich 0 deaktivieren die Funktion.
4. Lege eine rechteckige Lichtquelle hinter das Modell. Prüfe dieselbe Kamera mit und ohne Gegenlicht. Teste eine teilweise Abschattung und einen schrägen Blick. Mit `passes` liegt der durchgeleuchtete Grundanteil unter `direct`. Eine zusätzliche Glättung mit `scatter_mm` bleibt im signierten Kanal `diffusion`. Das Abschalten dieses Kanals schaltet nur die Glättung aus.

### Lichtweg

Der Renderer folgt von der sichtbaren Stelle einem Strahl in Richtung der Lichtquelle. Er sucht den nächstliegenden Treffer im aktuellen Dreiecksbaum. Die getroffene Rückseite muss zur selben Zeicheninstanz und zum gleichen Material gehören und zur Lichtquelle weisen. Ein zweiter Strahl prüft die Strecke bis zur Lichtquelle auf Hindernisse. Eine weitere Falte desselben Körpers kann den Eintritt verdecken. Eine Blende hinter einer Flächenleuchte unterbricht den Strahl zur Leuchte nicht.

Für die Strecke `s` innerhalb des Materials und die Länge `d` verwendet der Renderer `exp(−s/d)` gemäß [Beer’s law in Physically Based Rendering](https://pbr-book.org/4ed/Volume_Scattering/Transmittance). Die Leistung wird zusätzlich durch Fresnel-Terme, die Flächenausrichtung und den gewählten Anteil begrenzt. Die diffuse Auskopplung an der Vorderseite ist eine Näherung. Der Ansatz der Dickenmessung bei Gegenlicht findet sich auch bei [d’Eon und Luebke, GPU Gems 3, Kapitel 14](https://developer.nvidia.com/gpugems/gpugems3/part-iii-rendering/chapter-14-advanced-techniques-realistic-real-time-skin). Meridian misst die Strecke im 3D-Modell bei der aktuellen Zeitprobe.

### Kontrollmessung

`tests/test_translucency.py` prüft vier Platten mit 0,24, 2, 6 und 12 mm Dicke, eine separate Blende und eine verformte Probe vor einer Flächenleuchte. Ein weiterer Test vergleicht den Shader an 256 Einfallsrichtungen mit einer unabhängigen Rechnung. Er prüft auch Materialwechsel, Lampenabstand, verkehrte Orientierung und eine abweichende Zeicheninstanz.

### Grenzen der Durchleuchtung

Ein einzelner geradliniger Abschnitt berücksichtigt Sonne, Flächenleuchten und ausgewählte leuchtende Partikel. Das Beleuchtungsfeld für indirektes Licht bleibt unverändert. Die Rechnung umfasst weder mehrfache Streuung im Volumen noch Brechung oder ein sichtbares Hintergrundbild. Fehlende, spiegelverkehrte oder einander durchdringende Flächen können das Ergebnis ungültig machen. Bei statisch zusammengefassten Bauteilen mit demselben Material ist die Prüfung auf Zeicheninstanz gröber als eine Prüfung einzelner Körper. Der Suchabstand endet nach 16 der längsten Abklinglängen. Sehr kleine Abstände weit vom Weltursprung können unter die numerische Trennschwelle fallen.
