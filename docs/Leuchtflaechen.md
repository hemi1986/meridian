# Licht von kleinen Leuchtflächen

Eine Leuchtröhre im Schild ist im fertigen Bild hell. Ihr Licht auf dem lackierten Rahmen kann trotzdem Flecken zeigen. Ein Richtungsstrahl aus dem Rahmen trifft das dünne Glasrohr nur selten. Mit `sample_emitters: true` sucht die Lichtberechnung zusätzlich einen Punkt auf einem leuchtenden Dreieck und prüft, ob der Weg frei ist.

## Vergleich am selben Tisch

Die [Vorgabe](../fixtures/nah/Leuchtflaechen.yaml) schaltet genau diese Option ein. Erzeuge zwei getrennte Projekte mit derselben Kennung und denselben drei Zeilen [Storyboard](../fixtures/nah/Automatik.md). Der erste Aufruf verwendet die Standardbeleuchtung. Der zweite ergänzt die Flächenproben.

```powershell
.\studio.cmd design fixtures\nah\Automatik.md --id nachtdienst --out .work\basis --preview-height 0 --json
.\studio.cmd design fixtures\nah\Automatik.md --id nachtdienst --guide fixtures\nah\Leuchtflaechen.yaml --out .work\licht --preview-height 0 --json
.\studio.cmd bake .work\licht\shoot\sets\set --rays 128 --cache .work\cache --json
.\studio.cmd preview .work\basis\shoot\sets\set --frames 24,72,132 --height 540 --samples 16 --rays 128 --atlas 1024 --cache .work\cache --out .work\basis.png --json
.\studio.cmd preview .work\licht\shoot\sets\set --frames 24,72,132 --height 540 --samples 16 --rays 128 --atlas 1024 --cache .work\cache --out .work\licht.png --json
```

Prüfe bei jedem Schritt den Exitcode und `ok`. Der Bericht von `bake` nennt bei aktivierter Option in `emissive_triangles` die Anzahl der auswählbaren Dreiecke über die eindeutigen Beschleunigungsstrukturen. Die Zahl zählt auch verdeckte Flächen. Bei null lohnt sich die Option für diese Aufnahme nicht.

In einem bestehenden Szenenentwurf gehört der Schalter unter `environment.sample_emitters`. In der Vorgabe für `design` steht er direkt auf der obersten Ebene. Die Standardstellung ist aus. Die Regievorschau in `Design.html` verwendet eine separate schnelle CPU-Berechnung. Für den Vergleich brauchst du die beiden `preview`-Bilder aus dem Filmrenderer.

## Was wird anders?

- Jedes auswählbare Dreieck erhält ein Gewicht aus Fläche und linearer Helligkeit. Ein Punkt auf dem gewählten Dreieck wird gleichmäßig über seine Fläche verteilt. Der erste Treffer auf dem Weg muss das gewählte Dreieck sein. Maskierte Aussparungen, fremde Schattenwerfer und andere Teile derselben Leuchte zählen dabei.
- Die gewöhnliche Richtung folgt weiter dem Kosinus der Flächennormale. Beide Vorschläge dürfen dieselbe Quelle finden. Ihre Anteile hängen davon ab, wie wahrscheinlich dieser Weg mit der jeweiligen Methode ist. So bleibt der Erwartungswert beim Wechsel der Methode erhalten.
- Die Abfrage läuft am ersten Messpunkt und nach bis zu zwei diffusen Reflexionen. Das Licht landet im zugehörigen Lichtkreis. Sonnenlicht, Flächenlichter aus `panels` und die Abschattung der Umgebung verwenden ihre bisherigen Stichproben.
- Jeder Pfad kostet bis zu drei zusätzliche Sichtprüfungen. Vergleiche bei knappem Zeitbudget auch die Basis mit einer höheren Pfadzahl. Stark verdeckte Röhren, sehr große Leuchtflächen und sehr viele verstreute Quellen können den Vorteil verkleinern. Die Option erhöht die Leistung der Lampe nicht.

## Grenzen

Die Berechnung verwendet die jeweiligen lokalen Strahlbäume. Der statische Raum bildet üblicherweise einen gemeinsamen Baum. Eine frei bewegte Leuchtreklame in einem eigenen Baum beleuchtet den statischen Raum auf diesem Weg nicht. Für bewegte Lichtquellen eignet sich eine mitgeführte Lichtfläche aus `panels`. Bei einem importierten Modell hängt die Leuchtstärke des Dreiecks von der für das indirekte Licht ausgewerteten Materialprobe ab.

Die sichtbare Glasur, Spiegelungen, Bewegungsunschärfe, Wetter und die dynamischen Strahlen der Kamera werden beim Filmbild berechnet. Der Schalter betrifft die vorberechnete diffuse Beleuchtung. Bei einer scharfen, wandernden Reflexion hilft er nur begrenzt. Siehe auch [Renderer und Wiederaufnahme](Renderer.md) und [Lichtproben](Lichtprobe.md).

## Kontrolle der Berechnung

`tests/test_mesh_lights.py` vergleicht den Rechenkern mit einem unabhängig integrierten Rechteck in mehreren Entfernungen und mit einer zweiten Reflexion über eine Decke. Weitere Fälle verdecken die Quelle ganz oder teilweise, drehen die Fläche um und trennen verschiedenfarbige Lichtkreise. Eine Pause nach 64 von 128 Pfaden prüft die exakte Wiederaufnahme.
