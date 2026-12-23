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

- Der Filter arbeitet auf aktuell sichtbaren Flächen. Zur Rückseite, unter eine undurchsichtige Abdeckung und quer durch ein Volumen kann er Licht nicht verfolgen. Dafür wäre eine Rechnung im Körper nötig.
- Der Test auf die Objektkennung arbeitet mit den Zeichenobjekten des Renderers. Im statischen Weltmesh können sich mehrere Bauteile eine Kennung und ein Material teilen. Eng aneinanderliegende parallele Flächen können sich dann trotz Tiefenprüfung beeinflussen.
- Grobe Texturen und stark projizierte geometrische Details können Bewegungsartefakte erzeugen. Das begrenzte Abtastraster ersetzt keine Messung am realen Material. Der mathematische Erhalt des mittleren Abstands gilt für das freie Profil vor Projektion, Bildschirmrand und Verdeckung.
- Bei aktiven drei Streulängen benötigt der Filmdurchgang einen zusätzlichen Oberflächenpuffer mit 16 Byte pro Pixel sowie eine kleine Tabelle pro Material. Für die Streuung an einem ganzen Set empfiehlt sich ein Test bei reduzierter Auflösung.
