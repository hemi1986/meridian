# Gewitter im Bild

## Was die Einstellung braucht

„Um Sekunde 2 erhellt ein Blitz den Wald“ ruft einen Lichtimpuls ab. „Um Sekunde 2 erhellt ein verzweigter Blitz am Himmel den Wald“ verlangt zusätzlich einen realen Verlauf im Raum. Zeitangaben beziehen sich auf den Anfang des Films. Ob die Kamera dafür genug vom Himmel sieht, prüft `design` nach der Wahl beider Objektive. Bei einer ausdrücklichen Wettervorgabe in der Regie hat `weather` Vorrang.

Für die Regie genügt eine Wetterstudie mit Horizont, Helligkeitsverhältnis und Wolkenuntergrenze. Ein zweites Bild mit spiegelndem Wasser hilft bei der Schätzung von Wellengang und Glanz. Das sind visuelle Vorgaben. Die Lage im Raum kommt aus dem Set. Eine fremde Blitzaufnahme muss nicht als Bildebene in den Film.

## Erst einen Kontrollspiegel aufnehmen

```powershell
.\studio.cmd inspect fixtures/lightning.yaml --frame 12 --json
.\studio.cmd preview fixtures/lightning.yaml --frames 9,12,15 --columns 3 --height 270 --cell 480 --samples 8 --atlas 1024 --rays 64 --shutter 72 --out .work/Blitz.jpg --json
```

Die [Prüfszene](../fixtures/lightning.yaml) hält die Kamera knapp über einer waagerechten Scheibe fest. Bei Bild 9 ist die Entladung noch dunkel. Bei Bild 12 leuchtet der Kanal samt Spiegelbild auf. In Bild 15 folgt ein schwächerer Impuls auf derselben Bahn. `inspect` berechnet `bolts` mit Stärke, Uhrzeit, Prüfsumme des Verlaufs, Weltkoordinaten und Bildpositionen der Enden. `trunk_in_frame` zählt die Projektionen im Bild vor der Verdeckung. Der vollständige Verlauf wird im Renderer sichtbar. Die schnelle CPU-Stellprobe zeigt lediglich den Aufbau. Für eine Prüfung ohne Grafikkarte eignet sich [llvmpipe](Softwarebetrieb.md).

## Den Verlauf festlegen

Ein fester Verlauf gehört zur Wettervorgabe im Set oder zur Szene selbst.

```yaml
environment:
  sun: [-0.06, 0.32, -1]
  weather:
    clouds: 1
    flashes:
      - at_s: 0.5
        strength: 0.19
        decay_s: 0.057
        echo_s: 0.128
        bolt:
          cloud_m: [-114, 538, -1720]
          ground_m: [42, -24, -1520]
          radius_m: 0.68
          radiance: 248
          branches: 12
          wander: 0.115
          seed: 138
```

- Die Zeit läuft in Sekunden auf der Wetteruhr. `rain.offset_s` verschiebt auch den Blitz. Die Hauptentladung steigt in 16 ms an. Der schwächere Folgeimpuls beginnt mit dem gleichen Vorlauf vor `at_s + echo_s`. Die Belichtungszeit kann beide Maxima abschwächen.
- `cloud_m` und `ground_m` sind Weltpunkte in Metern. Y zeigt nach oben. Der Fußpunkt darf unter dem Horizont verschwinden. Der Höhenunterschied beträgt mindestens fünf Meter. Die Simulation ist für einen fernen Kanal am Himmel ausgelegt.
- `branches` erzeugt bis zu 24 Seitenäste mit feinen Verzweigungen. Null lässt nur den Hauptast übrig. `wander` bestimmt die seitliche Abweichung. Form und Verzweigungen folgen den Startwerten von Szene und Blitz. Ein anderer Helligkeitswert verschiebt keinen Knick.
- `radius_m` ist die optische Breite als Standardabweichung eines Gaußprofils. `radiance` steuert dessen Leuchtdichte in linearen Szenenwerten. `strength` ändert zusätzlich das Licht auf den Gegenständen. Stimme erst die Beleuchtung, dann die Breite und den Kern ab.

## Die Position suchen lassen

In einer `venue.yaml` verwendet `visible_flashes: [0.5]` auf der obersten Ebene denselben Zeitpunkt wie `environment.weather.flashes`. Lass dort `bolt` weg. `stage` schlägt auf Grundlage der beiden Bildfelder bis zu 104 Richtungen vor und testet jeweils 65 Punkte des Hauptkanals an den Dreiecken der Szene. Das geschieht für Maximum und Nachleuchten in beiden Formaten. Im Maximum müssen je Format sieben aufeinanderfolgende Punkte und mindestens 4,6 % vertikale Bildhöhe frei sein. Zusätzliche Strahlen zu beiden Seiten und unterhalb des Verlaufs prüfen die ersten 64 m. Das Studio bevorzugt einen Blitz, der etwas Abstand zu Dachkanten und anderen nahen Konturen hält. `open_margin` zählt die sichtbaren Punkte mit freiem Umfeld.

In `stage.json` stehen unter `sets.<Name>.lightning` die geprüften Richtungen als Anzahl, der gewählte Verlauf, die Anteile im Bild und die längste zusammenhängende Strecke. `placed` bedeutet, dass beide Objektive die Vorgaben erfüllen. `no_common_sky` erhält das Aufleuchten und meldet das fehlende Himmelsfenster. `outside` bezeichnet einen Zeitpunkt außerhalb der Aufnahme. Das Werkzeug verschiebt dafür weder die Kamera noch eine Kulisse. Bei `design` enthält `design.json` dieselben Entscheidungen und gegebenenfalls einen Prüfhinweis.

`stage --match` übernimmt die bereits freigegebene Richtung, auch wenn sie in der neuen Einstellung hinter einem Dach liegt. In diesem Fall lautet der Status `matched_hidden`. Bei erfolgreicher Sichtprüfung steht dort `matched`. Wurde nur Licht freigegeben, bleibt es bei `matched_light_only`. Um eine neue Position zu suchen, erstelle bewusst eine neue Fassung ohne `--match`. Über `--cameras-from` lassen sich dabei die Kameras festhalten.

## Grenzen

Der Blitz ist ein verzweigter Verlauf im dreidimensionalen Fernfeld. Der erste sichtbare Oberflächentreffer begrenzt den Blick. Glas, Lack und Wasser sehen den Kanal entlang ihrer freien Reflexionsstrahlen. Eine Wolkenaufhellung folgt dem oberen Ende. Die gerichtete Lichtquelle und das vorübergehende Himmelslicht folgen der bestehenden Wetterkurve. Die vorberechnete indirekte Beleuchtung bleibt stabil. Eine physikalische Entladung an einem nahen Metallobjekt, explosionsartige Effekte, Donner und ein neues indirektes Lichtfeld pro Bild sind separate Aufgaben.

Die Sichtprüfung arbeitet mit Geometrieproben. Dünnes Laub, Wind, Regen, Nebel, Bewegungsunschärfe und den tatsächlichen Kontrast kontrollierst du anschließend im Filmlicht. Plane bei starkem Flackern eine Prüfung der fertigen Schnittfolge ein.
