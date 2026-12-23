# Eigene Modelle aus dem Storyboard auswählen

Ein Agent kann der Entwicklungsversion von `design` eine lokale Liste aus Begriffen, starren Modellen und Aufstellorten geben. Beispielhaft steht im Text „North Öldose“. Meridian legt dann eine eigene Dose auf eine passende Werkbank, richtet die Nahaufnahme auf die Beschriftung und nimmt das Modell mit ins Set. Die Datei enthält die Geometrie, die Herkunftsangaben stehen in der Regie. Ein anderes Projekt kann dieselbe Liste verwenden.

Für mehrere Angebote pro Motiv und einen transportablen Fundus siehe [Modellbeschaffung](Modellbeschaffung.md). Dort sind auch Einheiten, Quellachsen, der Auflagepunkt `foot`, Quellenangaben und optionaler HTTPS-Abruf erklärt.

## In wenigen Minuten auf der CPU ausprobieren

Die [Geschichte](../fixtures/fundus/Storyboard.md) hat drei Einstellungen. Die [Regie](../fixtures/fundus/Regie.yaml) verknüpft zwei Begriffe mit lokalen Beispielen. In PowerShell nach der Einrichtung im Studio-Stamm ausführen. Für einen erneuten Versuch einen frischen Ordner wählen.

```powershell
$F = '.work/nachtschicht'
New-Item -ItemType Directory -Path "$F/Modelle" -Force | Out-Null
Copy-Item -LiteralPath 'fixtures/fundus/Regie.yaml' -Destination $F
.\.venv\Scripts\python.exe -m tools.make_oiler "$F/Modelle/North.mprop"
.\.venv\Scripts\python.exe -m tools.make_carton "$F/Modelle/M26.glb"
.\studio.cmd design-library --guide "$F/Regie.yaml" --json
.\studio.cmd design fixtures/fundus/Storyboard.md --guide "$F/Regie.yaml" --id nacht --out "$F/Set" --preview-height 360 --json
.\studio.cmd produce "$F/Set/shoot/production.yaml" --plan-only --json
```

Nur die beiden ersten Python-Aufrufe stellen die Beispielobjekte her. Bei angelieferten Modellen entfällt dieser Schritt. Öffne `Set/Design.html` und prüfe alle drei Perspektiven, die Maße und den Nachweis der Herkunft unter den Objekt-IDs `north` und `magnet`. Die kleinen CPU-Bilder zeigen auch Schrift, Aufkleber, eingebettete GLB-Basisfarben und ausgestanzte Oberflächen. Feine Schrift kann bei dieser Auflösung verloren gehen. Entscheide über Licht, Reflexe, Tiefenschärfe, Nässe und die Lesbarkeit im Film anhand echter Einzelbilder.

Zum Vergleich kann die zweite Einstellung auf der GPU geprüft werden.

```powershell
.\studio.cmd frame "$F/Set/shoot/sets/set" --frame 95 --profile preview --out "$F/Etikett.png" --gpu-duty 16 --json
```

## Welchen Eingang braucht der Agent?

```yaml
version: 1
props:
  north:
    words: [North Öldose, North oil tin]
    on: table
    anchor: label
    mesh:
      file: Modelle/North.mprop
      origin: authored
      credit: "Meridian · tools.make_oiler · MIT"
      rights: licensed
      use: Die Dose steht auf der Werkbank. Ihr Etikett ist im zweiten Bild sichtbar.
```

- **Begriffe** bestehen aus einem bis fünf Wörtern. Nutze Namen, die im Text vorkommen, und bei Bedarf Singular, Plural und Übersetzungen. Großschreibung, Umlaute und Akzente werden vereinheitlicht. Ein abgedeckter Ausdruck ersetzt die Treffer seiner Einzelwörter. Am selben Wortanfang gewinnt der längste Ausdruck. Eine Verneinung oder ein Satzwechsel beendet ihn. Eindeutige IDs und Begriffe verhindern eine zufällige Wahl. Platzhalter und reguläre Ausdrücke sind ausgeschlossen.
- **Auswahl** erfolgt über eine positive Erwähnung im Storyboard, ein beobachtetes Objekt in `observations[].subjects`, einen expliziten Eintrag unter `objects` oder ein Kameraziel in `shots`. `Ohne North Öldose` allein lädt die Dose nicht. `exclude: [north]` schließt sie für das Set aus. Ein Gegenstand bleibt über den ganzen Dreh am selben Ort. Plane eine Zustandsänderung separat, wenn er zwischendurch entfernt werden soll.
- **Aufstellung** erfolgt auf `floor`, `table`, `drawers` oder im Bergdorf auf `room`. Eine benötigte Werkbank oder Schubladenkommode wird ergänzt. Im Bergdorf führt die freie Bodenbelegung in das Haupthaus. `objects.north` darf die Aufstellung mit `on`, `count`, `zone`, `yaw`, `at` oder `pos` präzisieren. `at` ist ein einzelner lokaler Punkt in Metern auf der Fläche. `pos` setzt ein einzelnes Objekt mit absolutem Ursprung. Mehrere Kopien bekommen IDs wie `north-001`. Verwende für ein bestimmtes Etikett etwa `target: "north-002:label"`. Ist ein Aufstellort belegt oder zu klein, prüfe die Rückmeldung und `Plan.html`.
- **Native Dateien** im Format `.mprop` haben Maße in Metern, feste Werkstoffe, einen eigenen Ursprung und gegebenenfalls benannte Anker. Mit `anchor` wählst du den bevorzugten Bildpunkt. Unter `props.north` ist beispielsweise `finish_map: {brass: copper}` möglich. Tausche nur tatsächlich vorhandene Oberflächen. Ohne diese Anweisung bleibt der Werkstoff erhalten. Die Herstellung eigener Dateien beschreibt [Requisiten](Requisiten.md).
- **Starre GLB-Dateien** folgen dem [Importvertrag](Vertraege.md). Ihre Bilder müssen eingebettet sein. `pivot` wählt `base`, `center` oder `authored`. `scale` skaliert alle drei Achsen gleich. Alternativ gib eine einzelne [Bildmessung](Weltenbau.md) für `width`, `height` oder `depth` an. Verwende eine bekannte, nahe am Gegenstand liegende Strecke mit vergleichbarer Verkürzung. Dokumentiere die Annahme. Der Bericht hält die ursprünglichen Maße, das ausgewertete Maß und die Skalierung fest. Skelette, Gesichtsformen und bewegliche Teile benötigen einen eigenen Aufbau.
- **Herkunft** steht unter `mesh`. Nenne `origin`, `use`, `credit` und `rights` passend zur Nutzung. Als Nutzungsgrund kommen `own`, `licensed` und bei zugeliefertem Material `project` infrage. `local-model` und `cloud-model` verlangen zusätzlich `model` und `prompt`. `seed` ist optional. Ein Bild, das nur als Studie vorliegt, bleibt eine Studie. Lokale und externe Erzeugungsverfahren liegen beim Lieferanten. Meridian öffnet ausschließlich unterstützte Dateien im Ordner der Regie oder darunter.

## Kontrolle und Wiederholung

`design-library --guide` prüft ausdrücklich alle in der Regie angegebenen Dateien. Unter `props` findest du pro vorhandener Datei die Prüfsumme, Maße, Anker und Anzahl der Dreiecke. `design` lädt nur die für diesen Auftrag ausgewählten Modelle. Es legt verifizierte Kopien unter `assets/references` ab und setzt in der erzeugten `guide.yaml` relative Pfade und `sha256`. Ein zuvor eingetragener Hash ist bindend. Zwei Einträge, die auf dieselben Bytes verweisen, teilen sich die Datei und benötigen übereinstimmende Nachweise.

Eine unbenutzte Datei fehlt im Set. Bei verneinten oder ausgeschlossenen Begriffen kann die reine Wortliste zur Wiederholung erhalten bleiben. Für einen späteren anderen Auftrag verwende wieder die ursprüngliche Regie. Beachte beim Weitergeben eines Sets, dass Modellkopien und zugehörige Nachweise enthalten sind.

```powershell
.\studio.cmd design "$F/Set/brief.json" --guide "$F/Set/guide.yaml" --cameras-from "$F/Set/shoot/stage.json" --out "$F/Wiederholung" --json
```

Vergleiche bei unveränderter Umgebung `signature`, die Kameraprüfungen und die Prüfsummen unter `files` in `design.json`. Das gebaute Set kann auch direkt über `stage` und `produce` genutzt werden. Die Auswahl der Modelle ist regelbasiert. Ein unbekannter Gegenstand braucht ein passendes Modell oder ein neues Rezept.
