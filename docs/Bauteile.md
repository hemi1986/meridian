# Requisiten aus Bauteilen

Für eine bekannte Bauart zuerst `kit-library` aufrufen. Der Befehl nennt die mitgelieferten Rezepte, verfügbare Maße, Bauteile, Materialrollen und lokale Anschlüsse. Die Rezepte sind editierbare Daten. Ein eigener Generator lohnt sich bei einer ungewöhnlichen Freiform oder einer Verformung, die im Bild wirklich sichtbar wird.

## In drei Befehlen zum Wagen

Im Studio-Stamm mit der Meridian-Umgebung ausführen. Für jede Variante einen neuen Dateinamen wählen.

```powershell
python studio.py kit-library --json
python studio.py kit-library --starter cart --out Arbeit/Wagen.kit.yaml --json
python studio.py build-prop Arbeit/Wagen.kit.yaml --size width=0.90 --size height=0.875 --size depth=0.51 --set swivel=19 --out Arbeit/Wagen.mprop --json
```

`--size` setzt ein **Außenmaß** in Metern. Bei diesem Wagen ragt der Griff samt Rohrradius 74 mm seitlich vor. Die beiden Wannen werden für 90 cm Gesamtbreite folglich 82,6 cm breit. `--set width=0.90` würde dagegen die **Wannen** 90 cm breit machen. Beide Vorgaben für denselben Regler schließen sich aus. Prüfe `sizing`, `size_m` in X/Y/Z, `parameters`, `links_m` und `anchors`. Das bearbeitbare Rezept bleibt unverändert.

| Start | Beispiel | Anpassung |
| --- | --- | --- |
| `cart` | [Wagen mit Rollen](../fixtures/hardware/Wagen.kit.yaml) | Außenbreite, Höhe, Tiefe, `swivel` für die Stellung der Rollen |
| `bench` | [Liege mit Gelenken](../fixtures/hardware/Liege.kit.yaml) | Höhe, `tilt` für den Rücken, `spokes` für das Handrad |
| `lamp` | [Abgehängte Leuchte](../fixtures/hardware/Leuchte.kit.yaml) | Höhe ab Deckenanschluss, `tilt` für den Kopf. Zwei Reflektoren, fünf offene Durchbrüche, keine aktive Lichtquelle |

## Alterung und Schäden

Ein Wagen kann jahrelang rosten und trotzdem gerade stehen. Für einen frisch eingedrückten Rand brauchst du umgekehrt keinen Rost. `wear` und `damage` liegen jeweils zwischen 0 und 1. Beide beginnen bei 0. Das folgende Beispiel setzt die Spuren für eine Nahaufnahme bewusst stark.

```powershell
python studio.py build-prop fixtures/hardware/Wagen.kit.yaml --size width=0.90 --size height=0.875 --size depth=0.51 --wear 0.89 --damage 0.88 --aging-seed 378 --out Arbeit/Wagen-alt.mprop --json
```

Für einen ganzen Dreh ergänze die [Regie](../fixtures/hardware/Regie.yaml) **vor** `breakdown`. Füge bei der Leuchte nur die zusätzliche Zeile in ihren vorhandenen Eintrag ein. Ihre geringere Beschädigung ersetzt die allgemeine Vorgabe für dieses Modell.

```yaml
kit_aging: {wear: 0.89, damage: 0.88, seed: 378}
props:
  arbeitslicht:
    kit_aging: {wear: 0.83, damage: 0.68, seed: 378}
```

`kit_aging` gilt für Requisiten aus `.kit.yaml`. Die allgemeine Raumalterung `wear` in der Regie bleibt davon unabhängig. Verwende den ursprünglichen Katalog mit Rezepten für `source-props`. Prüfe danach `objects.rollwagen.model.aging` und `size_m` im neuen `breakdown.json`. In einem fertigen `.mprop` sind die Verformungen bereits gespeichert. Für eine andere Variante baue das Rezept erneut. Ein importiertes GLB erhält durch diese Option keine Schäden.

Bei [importierten GLB-Modellen](Modellbeschaffung.md#alterung-von-glb-modellen) übernimmt `glb_aging` die Alterung. Dort kannst du ganze Materialien anhand ihrer Nummer im GLB schützen.

Für einen einzelnen Bauplan steht `aging` auf derselben Ebene wie `parts`. Hier bleiben die Rollen und die Streben des Wagens unbeschädigt und sauber.

```yaml
aging: {wear: 0.89, damage: 0.88, seed: 378, protect: [wheels, posts]}
```

- **Oberfläche** · `wear` verstärkt Spuren an Kanten, Druckstellen und Befestigungen. Der Filmrenderer zeigt je nach Material unter anderem abgeplatzten Lack, Rost, Oxid auf Zink oder Abrieb am Leder. Die Vorschau des Modells zeigt die grobe Färbung.
- **Form** · `damage` drückt Wannenränder und Polster ein, verbiegt Griffe, Flansche und lange dünne Streben und kann eine Fassung an einer Öffnung anheben. Kästen und Platten aus Keramik, Stein oder Hartholz können an einer Ecke ausbrechen. Platten mit Ausschnitten sind von diesem Bruch ausgenommen. Andere Formen behalten ihre Kontur.
- **Ausnahmen** · `protect` enthält IDs aus `parts` und `links`. Ein geschütztes Teil schließt seine Kinder und Wiederholungen ein. Verbindungsstreben separat aufführen. Benutze modellabhängige IDs nur im passenden Rezept oder in `props.ID.kit_aging`.
- **Anschluss** · Ohne `aging.seed` gilt der Seed des Rezepts. Halte für Anschlussaufnahmen auch den Szenen-Seed fest. `rest_on` dreht den bereits beschädigten Gegenstand. Gleiche Bauteile behalten ihre Dellen über mehrere Einstellungen. Ein neuer Seed liefert eine andere Verteilung.

Prüfe die Silhouette, die Standfläche und offene Durchbrüche in einer schrägen Ansicht. Für ein Vergleichsbild halte Kamera, Licht und Objektpositionen fest. Eine automatische Aufstellung kann sich an den geänderten Außenkanten orientieren. Die Schäden sind statisch. Ein Sturz oder das Fortschreiten der Korrosion wird nicht simuliert.

## Eine umgekippte Variante

```powershell
python studio.py build-prop Arbeit/Wagen.kit.yaml --rest-on back --size width=0.90 --size height=0.51 --size depth=0.875 --out Arbeit/Gefallen.mprop --json
```

Im Rezept ist das oberste Feld `rest_on: back` gleichwertig. `left`, `right`, `front`, `back`, `top` oder `bottom` bezeichnen die Seite, die zum Boden zeigen soll. Meridian dreht Geometrie, Normalen und Anker starr zusammen, zentriert die horizontalen Grenzen und setzt den tiefsten Punkt auf y = 0. Ohne Angabe bleibt der ursprüngliche Bezugspunkt erhalten, etwa an der Decke. Die Außenmaße beziehen sich auf die fertige Lage. Beim Wagen auf der Rückseite tauschen Höhe und Tiefe ihre Rollen. `--set` bezieht sich weiterhin auf die Bauparameter.

Für einen waagerechten Kamerablick in der Regie `target: rollwagen` setzen. `target: rollwagen:centre` übernimmt auch die Drehung des Ankers. Das ist sinnvoll, wenn die Kamera mit dem Bauteil kippen soll. Prüfe die Auflage im Bild. Die feste Pose simuliert weder den Sturz noch ein stabiles Gleichgewicht.

## Vom Storyboard zum aufgestellten Set

[Storyboard](../fixtures/hardware/Storyboard.md) und [Regie](../fixtures/hardware/Regie.yaml) beschreiben drei Einstellungen in einer Werkhalle. Die Regie legt Funktion, Zielmaße, Positionen und Kamera fest. Der [Katalog](../fixtures/hardware/Katalog.yaml) liefert die drei Baupläne. Das Beispiel braucht keine eigenen Projekt-Skripte oder Downloads.

```powershell
python studio.py breakdown fixtures/hardware/Storyboard.md --guide fixtures/hardware/Regie.yaml --out Arbeit/Plan --json
python studio.py source-props Arbeit/Plan/breakdown.json --catalog fixtures/hardware/Katalog.yaml --out Arbeit/Modelle --json
python studio.py design Arbeit/Modelle/breakdown.json --out Arbeit/Entwurf --json
python studio.py self-check Arbeit/Entwurf --out Arbeit/Sichtung --json
```

1. Prüfe Exitcode und `ok`. Nach dem ersten Schritt sollen drei Modelle fehlen. Vergleiche `missing`, `needs_placement` und die erkannten Motive mit dem Storyboard.
2. `source-props` reicht `props.ID.need.size_m` an anpassbare lokale Rezepte weiter. `selection.json` erklärt die Wahl. `breakdown.json` enthält unter `objects.rollwagen.model.sizing` die gemessenen und die angeforderten Werte. Maße ohne Regler bleiben Auswahlkriterien mit der geforderten Toleranz. Bei unterschiedlichen Varianten bleiben die gebauten Dateien im Fundus einzeln adressierbar. Der neue `catalog.yaml` verweist auf die fertigen Modelle. Für spätere Umbauten auch die ursprünglichen Rezepte aufheben.
3. Bei `ready: true` den neuen Auftrag aus `Modelle` inszenieren. Die Arbeitsleuchte hängt mit `objects.arbeitslicht.pos` an der Decke. Bei Bodenobjekten gibt `at` den Ort auf dem Boden an. Nach `staged: true` die Ansichten in `Design.html` und `Sichtung/Check.html` ansehen. `technical_ok` prüft nur die messbaren Vorgaben. Proportionen, Alterung und Epochenbezug bleiben Sichtentscheidungen.

## Ein eigenes Rezept zusammensetzen

Meter, lokale XYZ-Winkel in Grad, +Y nach oben, +Z nach vorn. `schema kit --json` liefert die Feldtypen. `kit-library --json` zeigt für die Standardmaße in `components` je ein verwendbares `shape` und die Anschlüsse mit `pos` und `rot`. Im Rezept folgt der Anschluss den tatsächlichen Maßen. Die folgenden Zeilen stammen aus dem Aufbau des Wagens. `lower` und `upper` sind die zwei Wannen.

```yaml
parts:
  wheels:
    parent: lower
    socket: foot-*
    pivot: mount
    shape: {kind: caster, height: $clearance, swivel: $swivel}
    finish: zinc
    accents: {tyre: tyre, hub: steel}
links:
  posts:
    start: {parent: lower, socket: post-*}
    end: {parent: upper, socket: foot-*}
    radius: 0.013
    finish: steel
    collar: zinc
anchors:
  hub: {parent: wheels, socket: axle, instance: 0}
```

- `socket` wählt den Anschluss am Elternteil. `pivot` wählt den eigenen Anschluss, der dort liegen soll. Versatz und Drehung beziehen sich auf den gewählten Elternanschluss. Ein lokales `repeat` wird pro Elternanschluss angewendet. Ohne `pivot` zählt der eigene Ursprung.
- Ein abschließender Stern wählt alle Anschlüsse mit diesem Präfix in Definitionsreihenfolge. `foot-*` durchläuft links vorn, links hinten, rechts vorn, rechts hinten. `instance: 0` wählt den ersten Treffer nach der Auflösung der Eltern und ihrer Anschlüsse. Ein exportierter Anker braucht genau einen Treffer.
- `links` verbindet gleich viele Start- und Endpunkte paarweise. `pos` verschiebt einen Endpunkt, die Richtung ergibt sich aus dem Paar. Ein optionaler `collar` nennt die Oberfläche der beiden Hülsen. Identische Endpunkte, unbekannte Anschlüsse und ungleiche Anzahlen brechen den Bau ab.
- `sizing: {width: width, height: shelf, depth: depth}` verbindet die aufrechten Modellachsen mit unabhängigen Parametern. Ein zusätzlicher Zentimeter am Regler muss genau einen Zentimeter am entsprechenden Außenmaß ergeben. Meridian misst die gesamte Baugruppe, korrigiert einmal und misst erneut. Bei gekoppelten Maßen oder stark veränderter Silhouette kann das scheitern. Dann Parameter bewusst setzen oder [an Referenzbilder anpassen](Bildmodell.md).

| Bauteil | Wichtige Anschlüsse | Materialrollen in `accents` |
| --- | --- | --- |
| `tray` · Wanne | `well`, `lip`, `left`, `right`, `foot-*`, `post-*` | – |
| `caster` · Lenkrolle | `mount`, `axle`, `contact` | `tyre`, `hub` |
| `pull` · Bügelgriff | `base`, `grip`, `left`, `right` | `collar` |
| `handwheel` · Handrad | `hub`, `grip`, `front`, `back` | `hub` |
| `hinge` · Scharnier | `pin`, `left`, `right` folgt `opening` | `screw`, `pin` |
| `cushion` · Polster | `base`, `top`, `left`, `right` | `seam` |
| `flange` · Lochflansch | `front`, `back`, `hole-1` bis `hole-N` | – |

`box`, `panel` und `cylinder` bieten die sechs Seitenmitten mit unveränderten lokalen Achsen. `tube` bietet `start` und `end`. Die Rollen in `accents` verweisen auf Einträge in `finishes`. Ohne Angabe gelten die Vorgaben der Komponente.

Das Ergebnis ist ein starres `.mprop`. Für einen bewegten Dreh Teile als getrennte Objekte mit `attach` anlegen. Die Prüfung kontrolliert keine beliebigen Überschneidungen innerhalb einer Requisite. Ungewöhnliche Einzelstücke lassen sich über [eigene Generatoren](Requisiten.md) und denselben Modellfundus ergänzen.
