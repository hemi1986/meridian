# Eigene Requisiten und belegbare Flächen

Eine fertige Kanne bekommt zwei Anschlüsse. Die Kamera kann das Etikett anvisieren, ein Deckel sitzt am Hals. Bei der Aufnahme reichen die Dreiecke und die Namen der Anschlüsse. Der Agent kann sein Modell in einem getrennten Arbeitsordner entwickeln.

Mit einem getakteten Storyboard kann die Entwicklungsversion die passende Requisite aus einem [lokalen Modellfundus](Modellfundus.md) auswählen und platzieren. Die folgenden Beispiele zeigen dir auch die manuelle Einrichtung.

### Die richtige Übergabe wählen

| Ausgangsmaterial | Übergabe |
| --- | --- |
| Starre Form mit Meridian-Werkstoffen | Eigene Datei `.mprop` mit `library.prop@1` |
| Vorhandene Modelle mit extern erstellten Texturen oder Skelett | [Binäres glTF](Vertraege.md) im unterstützten Umfang |
| Mehrteilige Maschine, mitbewegtes Licht | Getrennte Objekte und Anschlüsse in der Szene. Für die Kopplung `attach`, `motion` und Lichtkreise verwenden |
| Parametrische Form für viele zukünftige Sets | Nach den [Regeln für Generatoren](../.agents/skills/studio-generator/SKILL.md) im Studio versionieren |

## Ein vollständiger kleiner Dreh

Im Studio-Stamm in PowerShell mit eingerichtetem `.venv` ausführen. Für einen zweiten Lauf einen neuen Zielordner wählen. [Das Beispiel](../tools/make_oiler.py) baut beide Seiten aus Metall, Falzen, Gewinde, Verschluss und Druck. Hier ist das Modell eigener Beispielcode. Bei anderem Material müssen Herkunft, Berechtigung und Credit zum tatsächlichen Eingang passen.

```powershell
$ort = '.work\praxis'
New-Item -ItemType Directory -Path "$ort\werkstatt" -Force | Out-Null
.\.venv\Scripts\python.exe -m tools.make_oiler "$ort\oel.mprop"
.\studio.cmd study "$ort\oel.mprop" --json
.\studio.cmd ref-add "$ort\werkstatt" "$ort\oel.mprop" --role mesh --origin authored --rights own --credit "Eigenes Modell, Beispiel aus Meridian" --use "Öldosen auf einer Arbeitsplatte" --bind --json
```

`study` prüft die Datei und meldet Maße, Werkstoffe, Anker und Dreiecke. `ref-add` kopiert die Daten, erzeugt einen Schlüssel aus dem SHA-256 und bindet die Herkunft. Vergleiche den tatsächlichen Schlüssel mit `r54091526190c` und ersetze bei einer Abweichung beide Vorkommen im Beispiel.

Speichere `.work/praxis/werkstatt/werkbank.yaml` in UTF-8 neben `references.yaml`.

```yaml
version: 1
seed: 4187
environment:
  sun: [-0.5, 0.6, 0.45]
  panels:
    - {pos: [0.25, 1.53, 0.56], aim: [0, 0.95, 0], size: [0.89, 0.46], radiance: [4, 3.6, 3.2]}
objects:
  - id: platte
    asset: kit.solid@1
    pos: [0, 0.87, 0]
    params: {surface: enamel, color: "285557", size: [1.32, 0.06, 0.69]}
surfaces:
  vorrat:
    on: platte
    size: [1.10, 0.47]
    height: 0.25
    gap: 0.015
    items:
      - id: kanne
        asset: library.prop@1
        params: {source: r54091526190c}
        refs: [r54091526190c]
        count: 3
        yaw_jitter: 12
```

Der Auftrag steht in `.work/praxis/werkstatt/board.yaml`.

```yaml
version: 1
id: motor-oil
title: Werkbank
fps: 24
deliver_portrait: false
sets: {raum: werkbank.yaml}
shots:
  - shot: vorrat
    world: raum
    frames: 48
    note: Vom Etikett zur Reihe der Dosen.
    target: kanne-001:label
    include: [kanne-002, kanne-003]
    radius: 0.39
    yaw: 16
    pitch: 13
    mode: cross
    travel: 0.4
```

```powershell
.\studio.cmd stage "$ort\werkstatt\board.yaml" --cache "$ort\cache" --out "$ort\film" --json
.\studio.cmd produce "$ort\film\production.yaml" --profile preview --gpu-duty 30 --cache "$ort\cache" --out "$ort\probe" --json
```

Im Drehplan sind die Exemplare `kanne-001` bis `kanne-003` einzeln adressierbar. Der erste Anschluss heißt `kanne-001:label`. Der Dateischlüssel ist für alle drei Exemplare gleich.

## Wann passt ein Objekt auf die Ablage?

- Die Einheit ist ein Meter, die lokale Höhe läuft entlang +Y. `on` nennt einen starren Träger oder einen Anschluss wie `regal:oben`. Ohne Angabe von `origin` gilt die Oberkante mittig über den Geometriegrenzen. Bei einem Anschluss gilt dessen Ursprung. Bei überstehenden Pfosten oder Griffen setze die Auflagehöhe explizit.
- Die rechteckige Nutzfläche `size` wird entlang X und Z gemessen. `height` ist die lichte Höhe. `gap` regelt den Abstand. Dieselben Mittel wie [auf dem Boden](Szenenbau.md) erlauben feste Positionen, Zonen, gesperrte Bereiche, entzerrte Pixelpositionen und gesäte Streuung.
- Die Studiofunktion misst die gedrehte Geometrie der ganzen Baugruppe. Die Unterkante sitzt auf der Platte. Fünf Prüfstellen müssen auf waagerechten Dreiecken liegen. Einbauten des Trägers und bereits belegte Bereiche auf demselben Träger werden mit konservativen Hüllboxen berücksichtigt. Eine Platte darf kleine Fugen haben. Dies ist ein Platzierungstest und keine statische Belastungsrechnung. Unabhängige Hindernisse außerhalb des Trägers weiter mit Freiflächen und Sichtproben absichern.
- Beim Verschieben und Drehen des Trägers folgen die Gegenstände. Bewegte Unterteile müssen in der geprüften Hülle bleiben. Für einen umkippenden Kanister ist eine eigene Animation mit entsprechendem Freiraum sinnvoll.

## Aus einem eigenen Bauprogramm

Ein Agent kann den Inhalt von [`tin`](../tools/make_oiler.py) durch seine eigene Zeichnungsfunktion ersetzen. `forge.make(path, draw, title=..., seed=..., params=..., anchors=...)` führt sie im Prozess des Autors aus. Alternativ übernimmt `forge.save(path, vertices, triangles, title=..., anchors=...)` fertige Felder. Für eine zweite Version ist ein neuer Dateiname nötig. Überprüfe fremden Python-Code vor dem Ausführen. Projektdateien im Renderer enthalten keine importierbaren Erweiterungen.

Der Leser [`meridian/forge.py`](../meridian/forge.py) prüft `MRDPROP1` in dieser Reihenfolge. Alle Zahlen liegen in Little Endian vor.

| Abschnitt | Inhalt |
| --- | --- |
| Kopf `<8sIII` | Acht ASCII-Bytes `MRDPROP1`, Länge der Beschreibung in Bytes, Vertexzahl, Dreieckszahl |
| Beschreibung | UTF-8-JSON mit `title` und optional bis zu 192 lokalen Posen unter `anchors`. Bis 131.072 Bytes |
| Vertices | Je zwölf Float32 mit XYZ, Einheitsnormale, UV, linearem RGB von 0 bis 1,5 und ganzzahligem Werkstoff. Bis zwei Millionen Vertices |
| Dreiecke | Je drei nullbasierte Int32-Indizes. Ein Werkstoff pro Dreieck. Bis drei Millionen Dreiecke |

Die Datei enthält keine externen Pfade. Ein Material muss in der Liste des Lesers stehen. Die UV-Koordinaten müssen zum verwendeten Shader passen. Ungültige Indizes, degenerierte Flächen, ungültige Zahlen und überzählige Bytes führen zum Abbruch. Die Zuordnung der Werkstoffe erfordert die passenden Studiowerkstoffe am Ziel.

## Eine gebaute Welt bewahren

```powershell
.\studio.cmd freeze "$ort\film\sets\raum" --props --out "$ort\raum-mobil" --cache "$ort\cache" --json
```

`props.json` verzeichnet pro Objekt die Umwandlung oder den Grund für die Beibehaltung. Prüfe `kept` und die mitgelieferten Dateien, bevor du den Ordner weitergibst. Quelldateien und Rechte verschwinden durch Umwandlung nicht. Der Export sichert die Set-Geometrie, die Posen, die benannten Anschlüsse und den Lichtaufbau. Bewahre für ein ganzes Projekt auch `production.yaml`, Ton, Prüfplan und die veränderbaren Baupläne getrennt auf. Eine spätere Änderung des Radstands gehört ins ursprüngliche Modell.

Siehe [Last Stop](LastStop.md) für das vollständige Set und [Abnahme](Abnahme.md) für den Vergleich nach dem Übertragen.
