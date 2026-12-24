# Szenenauftrag und Geometriebaukasten

Die Eingabe ist eine [Zeittabelle](../fixtures/workshop/Storyboard.md). `breakdown` erzeugt eine Objektliste, Fundstellen, vorgeschlagene Einstellungen und eine bearbeitbare Regie. Ein Agent kann fehlende Objekte aus dem Fundus beziehen, selbst als Datenrezept beschreiben oder lokal als starres GLB liefern. Die Ausgabe passt in den üblichen Ablauf aus [Weltenbau](Weltenbau.md), Kameraplan und Filmrender.

Für offene Modellaufträge erzeugt `breakdown` eine Datei `requests.json`. [Modellbeschaffung](Modellbeschaffung.md) beschreibt den automatischen Abgleich mit lokalen und externen Katalogen sowie den Wiederaufbau ohne Netz.

## Vom Text zur Werkbank

Im Studio-Stamm mit Python 3.12 ausführen. Unter Windows kann `.\studio.cmd` den Teil `python studio.py` ersetzen. Jeder Ausgabeordner muss neu sein.

```powershell
python studio.py doctor --cpu --json
python studio.py breakdown fixtures/workshop/Storyboard.md --out Arbeit/Auftrag --json
python studio.py breakdown Arbeit/Auftrag/brief.json --guide fixtures/workshop/Regie.yaml --out Arbeit/Besetzung --json
python studio.py design Arbeit/Besetzung/breakdown.json --out Arbeit/Entwurf --preview-height 432 --json
```

1. **Auftrag lesen.** `ok` bestätigt einen erzeugten Bericht. Im ersten `Auftrag.html` fehlen der Lüfter und die Werkzeugtafel. Das Wort „Werkbank“ führt zum vorhandenen `set.table@1`. Der Ventilator steht darauf. Die Tafel braucht noch eine Position an der Wand. Die Quelle bleibt als geprüftes `brief.json` mit Zeittabelle und eventuellen Studien im Ordner.
2. **Lücken schließen.** Der Agent ergänzt `guide.yaml` oder gibt eine vollständige Regie mit denselben Objekt-IDs an. [Regie.yaml](../fixtures/workshop/Regie.yaml) ist die von Hand geschriebene Beispielantwort. Sie legt die Aufstellung, den Bildausschnitt und die beiden Rezepte fest. `breakdown` baut die ausgewählten Modelle, prüft Maße und Anker und legt sie mit SHA-256 im neuen Ordner ab. Die neue Regie verweist auf diese Dateien. Der ganze Ordner funktioniert ohne den ursprünglichen Modellfundus.
3. **Stellprobe.** Erst bei `ready: true` sind die erkannten Modell- und Aufstellaufträge erledigt. `design` prüft die Bindungen beim Einlesen erneut. `staged: true` bestätigt den technisch aufgestellten Entwurf. Lies `review`, öffne `Design.html` und kontrolliere beide Kamerapläne. Die JPEGs sind schnelle CPU-Vorschauen. Details der Oberfläche und des Lichts beurteilst du am Filmbild.

Wenn die Regie schon fertig vorliegt, genügt nach der ersten Analyse auch `python studio.py design Arbeit/Auftrag/breakdown.json --guide fixtures/workshop/Regie.yaml --out Arbeit/Direkt --json`. Ein vorhandenes `brief.json` bindet Bilder, ID, Credits und Bildrate. Verwende beim ersten Import aus Markdown einen eigenen Studienordner mit `--images` und bei Bedarf `--credits`. Gelieferte Bildbeobachtungen werden wie bei `design` verarbeitet.

## Eine Straße nach dem Regen

„Freitagabend. Der Regen ist gerade vorbei. Näher am Bordstein. Eine Limousine fährt vorbei.“ Bei dieser Beschreibung schlägt Meridian den Wagen als Kameraziel vor. Die Uhrzeit und die Regieanweisung bleiben unter `reading.states` nachvollziehbar. `condition.after_rain` bezeichnet die nasse Phase nach dem Regen. Ein Effekt wie „gebrochene Lichtstreifen auf der Fahrbahn“ beschädigt die Straße nicht.

Für erkennbare Außenaufnahmen ohne passenden automatischen Aufbau gilt Folgendes.

- `breakdown.json` enthält `setting: exterior`, `room_m: null` und den Hinweis `unresolved_exterior`. Meridian ergänzt keine Zimmermöbel. Die Analyse ist eine Entscheidungshilfe. `exterior` ist kein auswählbares Rezept für `guide.yaml`.
- `source-props` kann bereits Modelle auswählen. `ready` bleibt auch bei vollständigem Fundus falsch, bis die Umgebung geklärt ist. Prüfe, ob zwei Begriffe dieselbe Requisite meinen oder mehrere Exemplare verlangen. Eine Fassade kann ein Vordach schon enthalten.
- Passt ein Eintrag aus `design-library`, trage ihn unter `setting` in der Regie ein und wiederhole `breakdown` mit `brief.json` und `--guide` in einen neuen Ordner. Sonst baue ein [eigenes Set](Szenenbau.md) und verwende die gewählten [Modelle](Modellfundus.md) dort. Eine Kulisse wie ein Straßenzug erfordert eigene Geometrie.

## Was der Agent kontrolliert

- `reading` trennt Architektur, Bauteile, Zustände und räumliche Aussagen. Im Satz „Ein Gerätewagen mit rostigen Rädern“ wandern die Räder unter `objects.geraetewagen.parts` und mit dem Wagen in die Modellanfrage. Ein ausdrücklich gelistetes Ersatzrad bleibt eine eigene Requisite. Titel von Quellenabschnitten wie „Bildnachweise“ beenden die Auswertung dieser Textpassage. Der ursprüngliche Text bleibt im Projekt.
- Prüfe im [Grundriss](Grundriss.md) die Öffnungen und die Anschlüsse zu den Nachbarräumen. `reading.relations` enthält Hinweise wie „darüber“ mit dem vermuteten Bezugsobjekt. Eine aufgehängte Leuchte braucht weiterhin eine geprüfte Montagehöhe. Nur konkrete Aufstellregeln unter `relations` und die Regie steuern die Platzierung. Im Zweifel die ID ausdrücklich unter `props` anlegen.

Markdown-Abschnitte wie `## Bildnachweise`, `## Quellen` oder `## Image credits` einschließlich Unterüberschriften werden bei der Objekterkennung übersprungen. Die Zeilennummern bleiben erhalten. Beginne die nächste Regieanweisung unter einer gleich- oder höherstehenden Überschrift. Übergib die Referenzen und ihre Rechte weiterhin getrennt.

- `breakdown.json` enthält `room_m` in der Reihenfolge Breite, Tiefe, Höhe, `room_source`, `condition`, `seed`, `objects`, `relations`, `shots`, `excluded` und `review`. Bildintervalle sind am Ende offen. Der Guide hat Vorrang. Ein Raummaß wie „Raum 8 × 7 × 3,8 m“ gilt für Innenräume innerhalb der Grenzen von `schema design`. Widersprüchliche oder unzulässige Maße erscheinen zur Prüfung.
- In `objects` kennzeichnen `reason` und `evidence` die Herkunft. `context` und `setting` sind Vorschläge des Studios. Mit `density: bare` lässt sich die automatische Ergänzung reduzieren. `priority` bezeichnet Nahaufnahme, Hauptmotiv oder Hintergrund. `model.status` unterscheidet `stock`, `local` und `missing`. Prüfe vor allem fehlende oder irrtümlich erkannte Hauptmotive.
- Die Erkennung nutzt den Wortschatz, lokale Satzmuster auf Deutsch und Englisch und Angaben des Agenten. Freier Text bleibt mehrdeutig. Vergleiche jede Einstellung mit ihren `subjects` und dem Ziel. Ergänze schwierige Begriffe im Storyboard auf einer eigenen Zeile wie `Objekte: Bandmaschine, Messschieber` oder `Hintergrund: Sicherungskasten`. Eine explizite Objektliste und kurze Aliasphrasen in `props.ID.words` sind verlässlicher als verschachtelte Sätze. Dokumentiere unterschiedliche Bezeichnungen für dasselbe Objekt als Aliase. Ein falsch erkanntes Objekt lässt sich nach Prüfung über `exclude` ausnehmen, seine Aliasdefinition bleibt dafür erhalten.
- Benenne eine Auflage mit `on` oder eine freie Position mit `pos` in `objects.ID`. „An der Wand“ legt keine eindeutige Höhe fest. Die Wand und alle festen Anschlüsse müssen im Bild kontrolliert werden. Bei verwechslungsgefährdeten Begriffen, neuen IDs oder Textänderungen einen neuen Auftrag erzeugen. Das Studio bewahrt die ausgewählten Requisiten als starre Modelle. Ein Parameterwechsel erfordert einen neuen Bau.
- Die inhaltliche Interpretation externer Fotos, die Wahl einer passenden Objektform und die Qualitätsentscheidung liegen beim Agenten. Keine Bilddienste, Downloads oder Projekt-Skripte sind für diesen Weg nötig.

## Rezept für eine Requisite

Bei Hinweisen auf eine hängende Requisite kann `needs_placement` den Eintrag `suspended` liefern. Bestätige eine Montage mit `objects.ID.pos` am tatsächlichen Modellursprung. Bei einer Leuchte mit Deckenanschluss gehört dorthin die Höhe der Decke. Prüfe, ob eine allgemeine Bezeichnung wie „Lampe“ dasselbe Objekt meint, und ordne sie bei Bedarf über `props.ID.words` zu.

Prüfe zuerst `python studio.py kit-library --json`. [Requisiten aus Bauteilen](Bauteile.md) zeigt den Einsatz von Rollen, Wannen, Griffen, Scharnieren, Handrädern, Polstern und Lochflanschen. Nutze `socket` am Elternteil, `pivot` am Kind und `links` für Streben. `sizing` verbindet ein Außenmaß mit einem Bauparameter. `rest_on` stellt das Modell auf eine gewählte Seite.

Das vollständige Beispiel besteht aus [Ventilator.kit.yaml](../fixtures/workshop/Ventilator.kit.yaml) und [Lochwand.kit.yaml](../fixtures/workshop/Lochwand.kit.yaml). Die Dateien sind unabhängig. Für eine Variante des Lüfters reichen zwei Parameter.

Bei einem konkreten Bildvorbild verwende [Modellierung nach Bildern](Bildmodell.md). `fit-prop` baut aus einer flachen Frontkontur ein Rezept oder passt gewählte Maße eines vorhandenen Rezepts an.

```powershell
python studio.py schema kit --json
python studio.py build-prop fixtures/workshop/Ventilator.kit.yaml --set tilt=5 --set spokes=16 --out Arbeit/Luefter.mprop --json
```

Eine kleine Scheibe mit sechs Stiften kann so aussehen.

```yaml
version: 1
title: Flansch
parameters: {pins: 6}
finishes:
  body: {surface: cast, color: "52635e"}
  pin: {surface: brass, color: "ba9c67"}
parts:
  disc:
    finish: body
    shape: {kind: turn, stations: [[-0.01, 0.08], [0.01, 0.08]], bore: 0.018, edge: 0.002}
  studs:
    parent: disc
    pos: [0, 0.06, 0.016]
    repeat: {kind: radial, count: $pins}
    finish: pin
    shape: {kind: cylinder, radius: 0.005, depth: 0.012, segments: 6}
anchors:
  front: {parent: disc, pos: [0, 0, 0.01]}
```

| Feld oder Form | Bedeutung |
| --- | --- |
| `parameters` | Endliche Zahlen. `$name` übernimmt den Wert. `{param: breite, factor: 0.5, offset: -0.003}` ergibt die halbe Breite abzüglich 3 mm. Der Faktor ist standardmäßig 1, der Versatz 0. `--set` überschreibt einen vorhandenen Namen. |
| `parts` | Schlüssel sind stabile IDs. Ohne `shape` und `finish` entsteht eine Gruppe. Jeder Teil kann einen `parent` besitzen. Ein Bauteil kann vor seinem Elternteil stehen. |
| `pos`, `rot` | Lokale Meter und Grad, X dann Y dann Z. Y zeigt nach oben. Der Fuß eines Tischobjekts liegt auf y = 0. |
| `box`, `cylinder`, `ring` | Quader mit materialabhängiger Kantenrundung, Zylinder entlang Z und Ring um Z. `edge_mm` überschreibt die Rundung für geeignete Quader. `wire` ist der Drahtradius. |
| `extrude`, `turn` | Einfacher XY-Umriss mit Dicke um z = 0 oder Drehprofil mit aufsteigenden Paaren [z, Außenradius], Bohrung `bore` und Endradius `edge`. |
| `tube`, `panel` | Raumkurve aus `points` mit Radius und optionaler kubischer Interpolation `smooth`. Geformte Platte mit gerundeten Kanten und optionalem Raster echter Durchbrüche in `holes`. |
| `repeat` | `grid` zentriert ein Raster aus `counts` und `step` um die lokale Position. `radial` verteilt Position und Orientierung um die Elternachse. Winkelabstand = `sweep / count`. Eine wiederholte Gruppe vervielfältigt alle Kinder. |
| `anchors` | Montagepunkte und Kameraziele. Sie folgen dem Elternteil und brauchen eine eindeutige Instanz. Im Guide zum Beispiel `target: tischventilator:hub`. |

Grenzen je Modell sind 512 Teildefinitionen, 512 Verbindungseinträge, 4.096 expandierte Teile einschließlich Gruppen und Verbindungen, 800.000 Vertices und 1,5 Millionen Dreiecke vor der Endprüfung. Dreiecke einzelner Solids werden zusammengefügt. Es findet keine automatische Kollisionsprüfung zwischen Teilen innerhalb der Requisite statt. Für einen konkreten Sitz nutze gemeinsame Achsen und geprüfte Maße.

Im [Modellfundus](Modellfundus.md) kann `props.ID.mesh.file` relativ zur Regie eine `.kit.yaml`, `.mprop` oder `.glb` bezeichnen. Auch selbst erstellte Modelle brauchen Herkunft, Nutzungsrecht, Credit und Verwendungszweck. Die Prüfsumme eines Rezepts im Guide gilt für das gebaute `.mprop`. Bewahre das Rezept separat für weitere Varianten auf. Für eine spätere Einstellung genügt das gebaute Modell mit seinen Anschlüssen und dem zugehörigen Herkunftsnachweis.
