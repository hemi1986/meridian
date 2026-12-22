# Restdruck · Wasser am Standrohr

In [pump-water.yaml](../fixtures/pump-water.yaml) verfolgt die Kamera sechs Sekunden lang einen einzigen Wasserlauf. Sie zeigt erst den Hahn W-06, dann die Rinne und zuletzt die Einschlagstelle. Die Kamera kann wechseln, während der Boden seinen Zustand behält. Beide Bildformate verwenden denselben Zeitverlauf.

## Die erste Probe

Die mitgelieferte [Halle](../fixtures/pump-hall.yaml) enthält alle Bauteile. Es werden keine Aufnahmen, Modelle oder Dienste von außen benötigt. Wähle einen neuen Zielordner.

```powershell
.\studio.cmd schema venue --json
.\studio.cmd describe works.wash@1 --json
.\studio.cmd stage fixtures\pump-water.yaml --out .work\auslauf --json
$set = '.work\auslauf\sets\intake-hall'
.\studio.cmd inspect $set --frame 0 --json
.\studio.cmd inspect $set --frame 76 --json
.\studio.cmd inspect $set --frame 129 --json
.\studio.cmd frame $set --frame 98 --height 720 --samples 48 --rays 192 --atlas 2048 --shutter 96 --out .work\einschlag.png --json
```

Der [Drehplan](Szenenbau.md) zeigt den festen Aufbau. Um die tatsächliche Wasseroberfläche zu beurteilen, rendere mit `frame`. Für Hochformat ergänzt du `--portrait` und wählst einen eigenen Dateinamen.

| Bilder bei 24 Bildern/s | Worauf achten? |
| --- | --- |
| 0–39 | Der Wasserstrahl setzt am Gewinde an. Die Pfütze ist bei Bild 0 bereits teilweise gefüllt. |
| 40–83 | Der Wasserfilm erreicht den Rost. Auf den Stegen und in den Öffnungen unterscheidet sich die Spiegelung. |
| 84–143 | Der Hahn versiegt bei 4,6 s. Das letzte Wasser braucht noch rund 0,218 s bis zum Aufprall. Die Ringe laufen weiter. |

## Eigene Anschlüsse

Übernimm nur die benötigten Felder aus diesem Ausschnitt. Die Koordinaten gehören zur mitgelieferten Halle. In einem anderen Set misst du Auslass und Rinnenkante neu.

```yaml
environment:
  runoff:
    source: wash:spout
    drain: [-4.18, 0, -0.122]
    drain_normal: [0, 1]
    fall_m: 0.057
    width: 1.65
    slope: 0.019
    bore_mm: 14
    flow_l_s: 0.235
    start_s: -9.1
    duration_s: 13.7
  boot_trails:
    - {start: [-4.16, -0.8], end: [0.65, 1.98], step_m: 0.54}
  haze: {center: [0, 2.6, 0], size: [12.48, 5.2, 15.4], extinction: 0.006, anisotropy: 0.28, albedo: "e9dfcf"}
  medium_shadows: true
```

- `source` ist ein festes Objekt oder ein fester Anker. Beim Standrohr liegt `spout` an der unteren Öffnung. `impact` markiert den Punkt direkt darunter auf der Standebene. Das Rad hat den Anker `wheel`. Die Kamera kann diese Punkte direkt anvisieren.
- `drain` bezeichnet einen Punkt an der offenen Kante in Weltkoordinaten XYZ. Y ist die Höhe der Bodenoberfläche. Verwende 4 cm bis 8 m Fallhöhe und 18 cm bis 8 m horizontale Strecke. Lasse die Fläche zwischen Auftreffpunkt und Ablauf frei.
- Normalerweise steht die Kante quer zur Strecke. Für eine vorhandene Rinne gibst du mit `drain_normal` eine XZ-Richtung vom Boden in die Rinne an. In dieser Richtung braucht das Wasser mindestens 18 cm Weg. Der seitliche Versatz darf 48 % von `width` erreichen. `fall_m` verlängert den Film hinter der Kante um bis zu 25 cm nach unten. Lass den Wert auf null, wenn dort kein offener Schacht ist.
- `width` begrenzt das Rechenfeld auf 0,45 bis 4 m. `slope` liegt zwischen 0 und 0,04. Hier bedeutet 0,019 ein Gefälle von 1,9 %. Der hydraulische Untergrund bildet kleine Rinnen und Unebenheiten ab. Die Kollisionsgeometrie des Bodens bleibt unverändert.
- `bore_mm` gibt den Durchmesser an, `flow_l_s` die mittlere Fördermenge in Litern pro Sekunde. Die Strömung pulsiert um diesen Wert. Wähle 4–40 mm und höchstens 0,6 l/s. Die mittlere Austrittsgeschwindigkeit darf 4 m/s erreichen.
- `start_s` und `duration_s` zählen Sekunden auf der lokalen Uhr des Sets. Ein negativer Start füllt die Pfütze vor dem ersten Bild. Der Hahn kann 0,05 bis 120 s laufen. Eine neue Produktion startet ihre eigene Set-Uhr, auch wenn sie starre Posen übernimmt.
- Bis zu vier `boot_trails` setzen abwechselnde linke und rechte Sohlenabdrücke auf waagerechten Estrich. `start` und `end` verwenden XZ-Koordinaten. `level` setzt die Höhe, `step_m` die Schrittlänge und `strength` die Stärke von 0 bis 1. Die Abdrücke sind fest angelegte Materialspuren.

## Was wird wann berechnet?

Geometrie, Materialstruktur und die Grundbeleuchtung der festen Bauteile können im Cache bleiben. Die Wassermenge wird auf der CPU mit 96 Schritten pro Sekunde fortgeschrieben. Zwei Nachbarzellen teilen sich immer denselben Durchfluss. Eine Begrenzung aller Abflüsse einer Zelle verhindert negative Füllstände. Zwischenstände erlauben Sprünge auf der Zeitleiste. `inspect` gibt die Bilanz am nächsten Rechenschritt unter `runoff` aus.

```text
inlet_l = retained_l + drain_l
```

Die Bilanz beginnt am Aufprall. Wasser in der Luft und die sichtbaren Spritzer werden dabei nicht zusätzlich gezählt. Der Renderer interpoliert die beiden benachbarten Zustände für jede Verschlusszeitprobe. Er baut den Wasserfilm, den fallenden Strahl und die Spritzer als Geometrie auf. Brechung, Glanz und Spiegelungen hängen vom Blickwinkel ab. Die Strahlbreite folgt der Fallgeschwindigkeit. Kleine Wellen und Schaum entstehen als Schattierungsdetails.

Der Solver ist für eine einzelne flache Leckage pro Set ausgelegt. Er kennt eine offene Kante und drei geschlossene Seiten. Er ermittelt das Gefälle aus den Eingaben und prüft keine Hindernisse im Fließweg. Das Modell berechnet weder ein Rohrnetz noch das Umströmen einzelner Steine. 30 Sekunden nach dem letzten Aufprall hält es den letzten Bodenstand fest. Der Film erscheint in der Kamerasicht. Sekundärstrahlen anderer Oberflächen und die vorberechnete indirekte Beleuchtung enthalten das dynamische Wasser nicht.

## Licht und Kameraführung

Für Lichtstrahlen in staubiger Luft begrenzt `haze` die Luft auf eine Weltbox. `center` ist die Mitte, `size` die volle Ausdehnung in Metern. `extinction` beschreibt die Schwächung pro Meter. Bei 0,006 bleiben über zehn Meter rund 94 % des direkten Bildsignals übrig. Eine positive `anisotropy` verstärkt das Gegenlicht. Die Sonne wird je Teilbild durch die tatsächliche Geometrie abgeschattet. Das Modell nähert eine einzelne Streuung an. Es wirkt auf die Sicht zur Kamera und fließt in die Prüfung von `must_see` ein.

Für eng begrenzte Wolken und das Licht von Funken siehe [Partikel](Partikel.md). Eine bodennahe Kamera profitiert von `pitch_arc: 0`. Damit kann die Kamerasuche seitliche Alternativen testen, ohne den eingestellten Höhenwinkel zu verlassen. Prüfe den Abstand zum Boden, die Öffnung am Hahn, den Übergang in die Rinne und mindestens ein Bild nach dem Versiegen im endgültigen Format.
