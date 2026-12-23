# Klarlack auf einem importierten Modell

Eine abgegriffene lackierte Maschine kann unter einer scharfen Lichtkante die stumpfe Farbe des Gehäuses zeigen. Die GLB darf dafür [KHR_materials_clearcoat von Khronos](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_materials_clearcoat/README.md) mitbringen. Das gilt auch für Modelle mit Skelett und Morph-Zielen. Im Modellbericht bezeichnet `clearcoat_materials` die Zahl der Materialien mit positivem Faktor.

## Was ein Lieferant mitgeben kann

Ausschnitt aus einem glTF-Material für einen cremefarbenen Drehknopf mit seidenmatter Oberfläche unter klarem Lack.

```json
{
  "pbrMetallicRoughness": {
    "baseColorFactor": [0.61, 0.49, 0.33, 1],
    "metallicFactor": 0,
    "roughnessFactor": 0.68
  },
  "extensions": {
    "KHR_materials_clearcoat": {
      "clearcoatFactor": 0.9,
      "clearcoatRoughnessFactor": 0.16
    }
  }
}
```

Trage die Erweiterung beim Export unter `extensionsUsed` ein. Die GLB muss die Bilder selbst enthalten. Alle Karten des Lacks verwenden `TEXCOORD_0` und dieselben Wiederholungsregeln wie die Grundfarbe.

| Feld | Einsatz |
| --- | --- |
| `clearcoatFactor` | Gewicht von 0 bis 1. Ohne Angabe ist die Schicht aus. |
| `clearcoatTexture` | Rot multipliziert das Gewicht. Stelle abgeplatzte Bereiche schwarz. Die Ausschnittmaske des Bauteils bleibt davon unabhängig. |
| `clearcoatRoughnessFactor` | Rauheit von 0 bis 1. Kleine Werte ergeben enge Reflexe. |
| `clearcoatRoughnessTexture` | Grün multipliziert die Rauheit. Ohne Karte gilt der Faktor überall. |
| `clearcoatNormalTexture` | Eigene Normalenkarte im Tangentenraum mit optionalem `scale`. Liefere auch eine normale Grundkarte oder `NORMAL` und `TANGENT` mit. |

Stärke und Rauheit sind lineare Größen. Materialkarten für Glanz gehören daher als Daten in den Export. Prüfe bei fehlender Wirkung zuerst beide Faktoren. Die ältere Angabe `extras.meridian.coat` adressiert ausschließlich die Spiegelung von Flächenlichtern. Beide Ansätze zugleich auf demselben Material weist der Import zurück.

## Vergleich im Film

1. Stelle eine längliche Flächenleuchte so auf, dass sie sich in einer gewölbten Fläche spiegelt. Halte den ersten Blick fast senkrecht. Nimm eine zweite Einstellung von der Seite auf.
2. Vergleiche bei unveränderter Kamera die Variante mit und ohne Deckschicht. Die Lackkante soll sich mit dem Blick bewegen. Kratzer bleiben am Werkstück. Prüfe an einem selbstleuchtenden Teil die Kanäle `emission` und `reflection` in [passes](Filmkanaele.md).
3. Kontrolliere die eingebetteten Masken getrennt. Bei `MASK` darf ein Loch durch die Deckschicht weder verschwinden noch größer werden. Für `BLEND` und nicht eingebettete Texturen gelten die [Importgrenzen](Vertraege.md).

Die Filmkamera berechnet einen eigenen Glanz aus reflektierter Szene, Sonne und Flächenleuchten. Die Gewichtung hängt vom Blickwinkel ab und dämpft auch die darunterliegende Eigenemission. Für eine glatte Schicht mit vollem Gewicht beträgt die Gewichtung bei senkrechter Sicht vier Prozent. Bei schrägen Blickwinkeln steigt sie. Die Richtungswahl verwendet sichtbare GGX-Mikrofacetten nach [Dupuy und Benyoub](https://arxiv.org/abs/2306.05044).

Das Modell vernachlässigt die Dicke des Lacks und interne Mehrfachreflexionen zwischen Schicht und Untergrund. Die Filmabtastung begrenzt sehr enge Spitzen und berücksichtigt die Änderung der Normale über den Pixel. Sie leitet den Tangentenraum aus UVs und Geometrie ab und rekonstruiert die positive Z-Komponente der Lacknormale aus den gespeicherten X- und Y-Werten. Bei stark verzerrten UVs kann die Darstellung vom Exportprogramm abweichen. Die indirekte Vorberechnung, Spiegelbilder auf anderen Objekten und vereinfachte Vorschauen verwenden weiterhin die vereinfachten Materialwerte.

`tests/test_varnish.py` prüft die Belegung der Texturkanäle, Ausschnitte, fehlerhafte Kombinationen und das Leuchten einer verformbaren Modellfläche im linearen Filmbild.
