---
name: studio-actor
description: "Use for an externally supplied GLB, a reusable cast, procedural walking and selected crowd roles. Handles cast-add, cast, Mixamo performance, clips, sockets and morph targets. Für eine gefilmte Bewegung auf einer Tiefenfläche nutze studio-plate."
---

# Meridian · Gelenke und Ausdruck

<!--STUDIO_ROOT-->

Verwende diesen Weg für eine frei wählbare Kamera, mehrere Posen oder eine gezielt animierte Figur. Lies `docs/Figuren.md` und `docs/Vertraege.md` im Studio-Stamm. Die Figur mit ihren Materialien und Verformungen muss als fertige GLB vorliegen. Ein Drehvideo dient als Referenz. Schätze nur durch das Material belegte Eigenschaften als verfügbar ein.

## Eine Rolle aus der Bibliothek einsetzen

1. Lies [Besetzung](../../../docs/Besetzung.md). Ermittle die verfügbare lokale Bibliothek und die Freigabe. Liste `python studio.py cast PFAD --json`. Vergleiche `tags`, `credit`, `rights`, `height_m` und Kostüm mit dem engsten Ausschnitt. Bei Bedarf registriere einen freigegebenen Game-Export mit `cast-add` außerhalb des Studio-Ordners.
2. Lies mit `inspect SET --frame 0 --json` die `crowds` und wähle den nullbasierten Platz. Nutze `python studio.py cast PFAD --scene SET --replace schlange:1 gast --out NEUES-SET --json`. Wiederhole `--replace` für weitere Rollen. Prüfe `assigned`, `omitted_prop` und `remaining_extras`. Das neue Set enthält private Modelle.
3. Nutze `performance` für Gehen, Nachrücken und Blickwechsel auf einer Ebene. Für einen mitgebrachten Clip entferne `performance`. Prüfe im Ergebnis unter `actors` die Schritte und Standphasen. Kontrolliere Schuhsohlen, überstehende Kleidung und Handkontakt in der tatsächlichen Kamera. Nutze für reine Statistengruppen [studio-crowd](../studio-crowd/SKILL.md).

Wenn `cast` ein `portrait` nennt, öffne das Bild für die visuelle Auswahl. Es kann Licht und Kostüm eines früheren Drehs zeigen. Beurteile die neue Einstellung mit einem eigenen Standbild.

## Anhalten und etwas entgegennehmen

Für einen Weg mit Stopps setze `performance.walks` mit lokalen XZ-Zielen und der Blickrichtung des Körpers am Ende jedes Abschnitts. Plane eine Pause zwischen Ankunft und nächstem Einsatz ein. Stelle die Requisite als eigenes starres Objekt mit einer einzigen Bahn auf. Weise beiden Figuren je einen Griffpunkt über `performance.reach` zu. Die nehmende Hand fasst zu, bevor die gebende loslässt. Prüfe [die Teilung der Requisite](../../../docs/Besetzung.md#eine-requisite-übergeben), `holding`, `gap_m` und im Bild beide Daumen und die Auflagefläche. Bei verdecktem Kontakt wechsle den Blickwinkel.

## Prüfe die tatsächlichen Daten

Für eine Gruppe ohne individuelle Darbietungen verwende [studio-crowd](../studio-crowd/SKILL.md). Bei externen Figuren prüfe [Export und Materialgrenzen](../../../docs/Figuren.md#humanoit-als-externer-editor). Leere `clips` bedeuten, dass der Export keine abrufbare Filmbewegung enthält. Mit `prepare-glb Rolle.glb --json` siehst du die Materialnummern und Alpha-Modi. Prüfe `BLEND`, Haarflächen und die beim Export fehlenden Lichteffekte. Wähle nur für geeignete Materialien `--mask`, `--scatter`, `--fiber` oder `--fallback`. Speichere Grenzen und Materialentscheidungen mit der Arbeitskopie und prüfe sie im geplanten Licht.

```powershell
$p = 'projects\mein-film'
.\studio.cmd doctor --json
.\studio.cmd describe library.actor@1 --json
.\studio.cmd study eingang\figur.glb --json
```

Für [Ensembles](../../../docs/Choreografie.md) brauchst du pro Figur eine eigene ID. Verwende dieselbe GLB für mehrere Instanzen. Bestimme bei einem Gehzyklus die Strecke zwischen zwei aufeinanderfolgenden Bodenkontakten desselben Fußes. Ein am Ort laufender Clip mit `loop: true` und `stride_m` folgt der lokalen Z-Bahn. Prüfe die Standphase beim Bremsen. Für eine gehaltene Requisite verwende einen benannten Anschluss mit `follow: pose` und überprüfe den Griff aus einer zweiten Perspektive.

Für einen zusätzlichen Blick oder eine kleine Geste nutze `actions[].joint` mit dem genauen Gelenknamen aus `study`. Drehe mit `rot` in den lokalen Gelenkachsen. Beginne und ende mit Nullwinkeln, damit die zusätzliche Drehung aus der laufenden Pose heraus und wieder in sie zurückführt. Wiederverwendbare Beispiele stehen in [Choreografie](../../../docs/Choreografie.md).

- Prüfe eingebettete Geometrie und Texturen, `skinned`, `joints`, `clips` in Sekunden, `morphs` mit Knoten und Zielnamen, `masked_materials` und Maße. Eine Figur mit Morph-Zielen kann ohne Skelett funktionieren. Für einen starren Körper ohne Verformungen gilt `library.glb@1`.
- Fordere bei Bedarf eine metrische glTF-2.0-Binärdatei mit Y nach oben, TRIANGLES, vollständigen Bindungen und eigener Grundpose an. Verwende eingebettete PNG/JPEG-Karten und deckende oder binär maskierte Materialien. Exportiere die für die Handlung benötigten Bewegungen als benannte Clips und Ausdrücke als Morph-Ziele mit klaren Namen. Simulationsdaten, Groom-Haar oder ein anderes Laufzeit-Rig brauchen eine geeignete externe Aufbereitung.
- Prüfe Verwendung und Quellen. Rechte und Urheberangaben im Beispiel gelten nur bei entsprechender Freigabe. Modifiziere die angelieferte Datei außerhalb des Studios nur im Rahmen des Auftrags.

```powershell
.\studio.cmd ref-add $p eingang\figur.glb --role mesh --origin supplied --rights project --credit "Modell der Produktion für diesen Film" --use "Spielbare Figur für den Blick zum Fenster" --bind --json
```

## Lege die Regie fest

Ersetze die ID durch den Schlüssel aus `scene_references`. Verwende exakt die gelieferten Namen. Lösche die optionalen Blöcke, die die Figur oder die Einstellung nicht benötigt. Der folgende Ausschnitt ist ein Strukturbeispiel. Er setzt zwei Clips, ein Gelenk und eine Gesichtsform voraus.

```yaml
- id: crew
  asset: library.actor@1
  pos: [0, 0, 0]
  params:
    source: r12345678
    scale: 1
    cues:
      - {frame: 0, clip: Idle, loop: true}
      - {frame: 48, clip: Turn, blend: 8}
    sockets:
      focus: {joint: Head, follow: position}
    expressions:
      - node: Face
        target: Blink
        interpolation: smooth
        keys:
          - {frame: 0, value: 0}
          - {frame: 58, value: 0}
          - {frame: 60, value: 1}
          - {frame: 63, value: 0}
```

`frame` verwendet absolute Bilder des Quellsets. Der erste Cue beginnt bei 0. Ein Clip läuft ab `offset_s` mit `speed`. Ohne Schleife hält die letzte Pose. Der Übergang beginnt am neuen Cue und dauert `blend` Bilder. Die beiden Clips laufen dabei weiter. Vermeide doppelte Fortbewegung durch Root Motion und eine zusätzliche Weltbahn.

Eine explizite Ausdruckskurve ersetzt nur den genannten Zielkanal des Knotens. Vor und nach ihren Schlüsseln hält der erste oder letzte Wert. Nutze `step`, `linear` oder `smooth`. Ohne Clip gilt die Grundpose einschließlich ihrer voreingestellten Gewichte. Leite keine Mundbewegung automatisch aus einer Tonspur ab. Für Lippenbewegung braucht der Agent einen Clip oder zeitlich abgestimmte Kurven der tatsächlich vorhandenen Mundformen.

`crew:focus` kann als `subject` oder `aim_on` dienen. Für eine Requisite am Handgelenk verwende einen eigenen Socket mit `follow: pose` und platziere das Objekt an diesem Anker. Prüfe Maßstab, lokalen Achsensinn und den Abstand zur Haut.

## Bereite Nahaufnahmen vor

Vergleiche Konturen und wichtige Merkmale in [zurückgehaltenen Ansichten](../../../docs/Formvergleich.md). Lege mit `schema shape-check` die Grenzen vor der Korrektur fest. Kontrolliere bei `inspect --pixel` neben der Objektkennung auch `material_name`. Verwende für verdeckte Teile andere Blickwinkel. Prüfe neue Körperhaltungen mit derselben GLB-Datei.

Lass die Figur in einem externen Werkzeug anpassen. Übergib ein lokales, freigegebenes GLB mit Haut, Kleidung und den Clips für den Shot. Halte Editor, Rohreferenzen und lizenzierte Modelle aus der Videoauslieferung heraus. Eine Rundumaufnahme hilft bei Silhouette, Frisur und Kostüm. Für das Gesicht helfen zusätzlich eine scharfe frontale Ansicht mit entspannter Mimik und ein seitliches Bild bei ähnlicher Brennweite. Bezeichne ein nach diesen Bildern angepasstes Modell als Annäherung.

Für Makrodetails prüfe die [Materialwerte](../../../docs/Vertraege.md#optionale-oberflächeneigenschaften) direkt in den GLB-Materialien. Richte bei Haarbändern die U-Achse entlang der Strähne aus. Lasse die Bewegung langer Haare und die Verformung der Kleidung vor dem Import auf das Skelett übertragen. Miss die Abstände zwischen Hand und Requisite in der bewegten Pose. Renderteile müssen denselben Takt und dieselbe Linseneinstellung verwenden.

## Prüfe die Bewegung

Miss wichtige Kontakte mit [zwei Oberflächenmarken](../../../docs/Kontakt.md). Prüfe auf dem unverzerrten Bild mit `inspect SET --frame N --height H --pixel X Y --json` die genaue Objektkennung. Sichere `surfaces.samples[].pin` an Sohle und Standfläche. Miss `gap_m` und `slip_m` in getrennten `contact`-Regeln für die jeweilige Standphase. Bei Zehen, Fingern und drehenden Teilen passe die Zeiträume an. Eine freie Bewegung gehört außerhalb dieser Intervalle.

Soll eine nasse Sohle beim Abheben eine [feuchte Spur](../../../docs/Abdruck.md) hinterlassen, übernimm die Marke der ebenen Auflage in `environment.impressions[].support`. Setze `source` auf die Figur. Beziehe Aufsetzen und Abrollen ein. Prüfe mit `compile` die Kontaktzeiten, `at_border` und `lowest_vertex.height_mm`. Korrigiere eindringende Geometrie in der Bewegung. Kontrolliere jeweils ein Bild vor, während und nach dem Kontakt. Eine gewölbte oder verformbare Auflage erfordert eine andere Lösung.

1. Nutze `validate`, `compile`, `inspect --frame` und `check --strict` jeweils mit Projektpfad und `--json`. Kontrolliere unter `actors` aktive Clipzeit, Übergang und wirksame Morph-Gewichte. Die AABB aus `study` beschreibt die Quelldaten. Für die Aufnahme zählt die aktuelle verformte Pose.
2. Rendere zusätzlich zu Front, Profil und Gegenansicht kurze Folgen vor, während und nach dem Übergang. Kontrolliere Augenlider, Blick, Lippe und Zahnkontakt in Originalauflösung, dazu Schulter, Hände, Gelenke, Stoff und Kontakt zum Boden. Vergleiche Figur, Schatten und Spiegelbild am selben Zeitpunkt. Prüfe beide Formate separat.
3. Benenne konkret, welche Bewegung aus dem Modell stammt und welche Kurven die Regie gesetzt hat. Beurteile Fotorealismus anhand des gerenderten Films. Ein bestandener Import belegt nur die technische Lesbarkeit. Bei fehlendem hochwertigen Rig und festgelegter Darbietung kann `studio-plate` eine geeignete Alternative sein.
