# Stoff im Wind

Eine [Fahne am Steg](../fixtures/wind/README.md) steigt am Mast hoch. Drei Tücher hängen an einem Balken und fangen nacheinander den Wind. Meridian berechnet die Bewegung der freien Kanten und Falten. Der Agent beschreibt die Befestigung, den Stoff und den Wind in der Szene.

## Vom Bild zur Fahne

- Nutze eine Gesamtansicht mit einem bekannten Maß für den Abstand der Ösen, Breite, Höhe und freien Platz um das Tuch. Schätze bei einer Bewegungsvorlage die Windrichtung aus der Auslenkung. Merke dir, wann der Wind einsetzt und wann sich der Stoff strafft.
- Nutze für einen Druck möglichst eine gerade, flache Vorderansicht ohne Falten, Beleuchtung oder perspektivische Verzerrung. Das Bild belegt das ganze ungeschnittene Rechteck. Die Rückseite zeigt den Druck spiegelverkehrt. Für einen einfarbigen Stoff genügt `color`.
- Ein Agent kann fertige Motive aus beliebigen Quellen anliefern. Registriere eine eigene Datei beispielsweise mit `python studio.py ref-add PROJEKT Motiv.png --role print --origin authored --rights own --credit "Eigenes Motiv" --use "Druck auf der Fahne" --bind --json`. Übernimm den Schlüssel aus `scene_references` als `params.print`. Bei Fremdmaterial passe Herkunft und Rechte an. Bei generierten Bildern gib Modell und Prompt an. Meridian prüft Datei und Prüfsumme. Die Rolle `study` bei den Rechten reicht für einen Druck nicht aus.
- Verwende ein RGB-Bild, etwa PNG oder JPEG. Transparenz wird vor dem Rendern über `color` gelegt. Für ausgeschnittene Kanten verwende `notch` und `fly_ratio`. Maximal 16 verschiedene Kombinationen aus Druck und Grundfarbe pro Set.

## Einbau

Der folgende Auszug gehört in eine vorhandene Szene mit mindestens 48 Bildern. Führe die Einträge mit `environment`, `objects` und `choreography` zusammen. `gusts` ist optional.

```yaml
environment:
  sun: [0.45, 0.3, -1]
  weather: {wind: [4.8, -0.5], gust: 0.72}
objects:
  - id: wimpel
    asset: set.cloth@1
    pos: [-1.4, 3.2, 0]
    params:
      size: [1.9, 0.93]
      fabric: linen
      color: 'ac392a'
      pin: left
      notch: 0.23
      fly_ratio: 0.78
choreography:
  marks: {aufwind: 12}
  gusts:
    - {target: wimpel, at: aufwind, duration: 36, factor: 1.5}
```

`pos` sitzt an der linken oberen Ecke. Die Breite läuft lokal in +X, die Höhe in −Y, die Vorderseite zeigt nach +Z. Alle Maße sind Meter. Die Aufhängung folgt einer normalen `motion` oder mit `attach` einem anderen Objekt. Der Mast, die Leine und die Ringe sind eigene Bauteile.

| Einsatz | Parameter | Wirkung |
| --- | --- | --- |
| Fahne | `pin: left` | Die linke Kante ist fest. `fly_ratio` bestimmt die Höhe am freien Ende, `notch` den Einschnitt als Breitenanteil. |
| Vorhang | `pin: top` | Die ganze Oberkante ist fest. Ein Wind quer zur Fläche bewegt den Saum. |
| Banner | `pin: corners` | Zwei feste Ecken. Bei 2 m Breite und `span: 0.9` stehen die Haken 1,80 m auseinander. |
| Schwere des Stoffs | `fabric: silk`, `linen` oder `canvas` | Seide reagiert leicht und lässt mehr Gegenlicht durch. Segeltuch ist schwerer und steifer. |
| Aufsetzen | `floor_y: 0.62` | Die freien Punkte treffen auf eine waagerechte Ebene bei Welt-Y = 0,62 m. |
| Vorschwingen | `settle_s: 1.5` | Vorlauf bei ruhender Halterung in Sekunden. 0 zeigt den frisch aufgespannten Zustand. |
| Gitter | `resolution: 34` | Zellen an der längeren Kante, 8 bis 80. Für eine Nahaufnahme mit 40 bis 50 beginnen. Änderungen können die Falten beeinflussen. |

## Regie und Timing

`weather.wind` gibt die Grundströmung im Weltkoordinatensystem als [X, Z] in m/s vor. Ohne Wetter verwendet die Simulation `rain.wind`, sonst herrscht Windstille. `weather.gust` bestimmt die laufende Turbulenz von 0 bis 1. `wind_scale` skaliert den Wind lokal, etwa auf 0,25 für einen geschützten Durchgang. Auch ohne Wind wirken Schwerkraft und die Bewegung der Halterung.

`choreography.gusts` steuert einzelne Tücher oder eine geordnete Gruppe. Ein Einsatz läuft ab `at` über `duration` Bilder, mindestens zwei. Der Wind steigt weich bis zum Faktor `factor` in der Mitte an und kehrt zum Grundwert zurück. Ein Wert unter 1 erzeugt eine Flaute. Aus Windstille entsteht durch einen Faktor allein kein Wind. Der Einsatz verändert nur die angesprochenen Tücher. Die Stoffbewegung folgt verzögert. Plane bei einem gewünschten Enthüllungsbild etwas Vorlauf ein.

```yaml
choreography:
  marks: {schnitt: {shot: blumen}}
  groups: {flowers: [hana, hana-b, hana-c]}
  gusts:
    - {target: flowers, at: {mark: schnitt, offset: -6}, stagger: 4, duration: 23, factor: 2.1}
```

Im [Beispiel](../fixtures/wind/studio/scene.yaml) liegt der Schnitt bei Bild 44. Die drei Einsätze beginnen in Bild 38, 42 und 46. Pro Stoff darf immer nur ein Einsatz laufen. Im aufgelösten Set steht jeder Einsatz unter `params.gusts` mit `frame`, `duration` und `factor`. Ein Schnitt innerhalb des Sets unterbricht die Simulation nicht.

## Prüfen und wiederverwenden

```powershell
python studio.py describe set.cloth@1 --json
python studio.py plan fixtures/wind --timing --timeline .work/Regie.html --json
python studio.py inspect fixtures/wind --frame 51 --json
python studio.py check fixtures/wind --strict --json
```

Die Spur **Stoff** der Regieansicht zeigt die Windintervalle und markiert die Mitte. Ein Klick springt zum Anfang. `inspect` meldet im Abschnitt `cloth` die nominelle Strömung mit den gewählten Faktoren, das Punktgitter, die Position eines Punkts in der Mitte des rechten Rands und die größte relative Längendehnung der horizontalen und vertikalen Gitterkanten. Für den optischen Eindruck prüfe den kurzen Ausschnitt in Bewegung. `proxy` nutzt die verformte Geometrie, `render` ergänzt Webstruktur, Säume und Gegenlicht. Die begehbare `tour` ist für starre Kulissen ausgelegt.

Meridian rechnet mit Schwerkraft, Luftwiderstand, Druck entlang der Flächennormalen und Abstandsbedingungen für Zug, Scherung und Biegung. Die Kamera kann unabhängig wechseln. `.meridian/cloth` speichert Abschnitte mit Positionen und Geschwindigkeiten. Beim ersten Sprung zu einem späten Bild berechnet Meridian die nötige Vorgeschichte. Änderungen an Kamera oder Druck brauchen bei gleichem Schnitt und gleicher Physik keine neue Simulation. Ein neues Set beginnt mit eigenem Vorlauf.

Die Materialvorgaben sind filmische Näherungen. Es gibt keine Selbstkollision, keine Kollision mit Personen, Masten oder anderen Stoffen und kein Zerreißen. Prüfe deshalb den Schwenkraum und setze das Tuch mit etwas Abstand vor eine Wand. Für eng anliegende Kleidung auf animierten Figuren ist dieses Modell ungeeignet.
