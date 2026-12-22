# Freie Kamera im gebauten Set

Mit `tour` lässt sich ein vollständiges starres Set als einzelne HTML-Datei betrachten. Ein Agent kann die Probe liefern, ohne eine Installation oder einen Webserver vorauszusetzen. Die Bedienung funktioniert lokal in einem Browser mit WebGL 2 und `DecompressionStream`. Die Datei enthält die Dreiecke aus dem Set. Gib sie nur weiter, wenn die Modelle dafür freigegeben sind.

## Einsteigen

Das Beispiel verwendet die [Tankstelle](LastStop.md). Führe die Befehle in PowerShell im eingerichteten Studio-Stamm aus. Das erste Beispiel erzeugt die Datei allein auf der CPU. Im Browser übernimmt WebGL das Zeichnen.

```powershell
$probe = '.work\besuch'
.\studio.cmd stage fixtures\laststop\board.yaml --out "$probe\dreh" --cache "$probe\cache" --json
$ort = "$probe\dreh\sets\lark"
.\studio.cmd tour $ort --out "$probe\Set.html" --frame 60 --cache "$probe\cache" --json
```

Öffne `Set.html`. Für seitlich beleuchtete Innenräume lohnt sich eine zweite Fassung mit indirektem Licht. Sie verwendet den Lichttransport des Filmrenderers. Bei passendem Cache genügen die vorhandenen Daten. Für einen neuen Durchlauf brauchst du die GPU des Studios.

```powershell
.\studio.cmd tour $ort --out "$probe\Licht.html" --frame 60 --cache "$probe\cache" --rays 128 --gpu-duty 30 --json
```

Für ein Set mit eigener Hochformatkamera liefert `--portrait` deren Perspektive. Bei einer Produktion mit mehreren Sets ist der Zeitindex immer lokal zum gewählten Set. Verwende eine separate Datei pro Ort.

## Sehen und messen

| Bedienung | Wirkung |
| --- | --- |
| Kapitel oder `1` bis `9` | Im mittleren Bild einer Einstellung zur Filmkamera wechseln |
| Maus ziehen, `W A S D` | Umsehen und horizontal fliegen. Die Umschalttaste beschleunigt. |
| `Q` und `E` | Sinken und steigen |
| Mausrad | Vertikalen Bildwinkel ändern |
| `F` und `R` | Die aktuelle Kamera lösen und zur Filmkamera zurückkehren |
| Leertaste, Pfeile, Zeitleiste | Zeit abspielen, einzeln schalten oder direkt zu einem Bild gehen |
| Klick, danach Umschalt und Klick | Einen Punkt auf einem starren Dreieck bestimmen und die Strecke zum nächsten messen |
| `K` | Einen Kamerastand als JSON-Datei speichern |
| `H` | Kurzhilfe und Auflösungswahl öffnen |

Klicke ins Bild, um das Bauteil, sein Rezept und die belegte Oberfläche abzulesen. Bei der Messung triffst du die starre Fläche unter aufgedrucktem Text. Für eine maschinenlesbare Messung mit der Filmkamera verwende [`inspect --pixel` und `--surface-map`](Formteile.md#eine-stelle-im-bild-messen). Eine frei gewählte Ansicht kannst du dafür zuerst mit `K` speichern und mit `reframe` übernehmen.

Bei Bild 139 liegt in der Bildmitte die Zapfsäule `regular`. Wechsle im Freiflug auf Bild 188, um die erloschene Leuchtschrift aus einer anderen Perspektive zu sehen. Wenn du dich durch die Zeit bewegst, bleibt eine gelöste Kamera an Ort und Stelle. Für ein ruhendes Bild braucht das Studio keine dauernde Render-Schleife. Die Wiedergabe kann bei langsamen Geräten Zwischenbilder überspringen. Nutze die Einzelbildschaltung für die Kontrolle eines Schalters.

## Einen Blick im Filmrenderer ausprobieren

Speichere zwei Perspektiven mit `K` und lege sie als `anfang.json` und `ende.json` in `.work\besuch` ab. Für ein Fahrtenpaar verwende dieselbe Blende. Dafür kannst du in einer Einstellung im Freiflug zwei Standorte aufsuchen. Der Bildwinkel darf sich ändern.

```powershell
.\studio.cmd reframe $ort "$probe\anfang.json" --shot anflug --out "$probe\stand" --json
.\studio.cmd reframe $ort "$probe\anfang.json" --end "$probe\ende.json" --shot anflug --out "$probe\fahrt" --json
.\studio.cmd check "$probe\fahrt" --cache "$probe\cache" --json
.\studio.cmd frame "$probe\fahrt" --frame 35 --profile preview --out "$probe\test.png" --cache "$probe\cache" --gpu-duty 30 --json
```

`reframe` legt eine eigene aufgelöste Szenenkopie an. Für den gewählten Shot ersetzt es `camera` oder mit `--portrait` die Hochformatkamera. Die übrigen Kameras, alle Zeiten, die Modelle, Aktionen und Schalter bleiben erhalten. Die Ausgangsdatei und der Schnitt werden nicht überschrieben. Das Ergebnis enthält den neuen Stand, die Originalkennung, das Zeitfenster und die Prüfsummen der Kameradateien.

Ein gespeicherter Stand enthält zwei gleiche Kameraschlüssel in Weltkoordinaten, inklusive Blickrichtung, Bildwinkel, Rollwinkel, Belichtung, Fokusebene und Blende. Mit `--end` entstehen zwei verschiedene Schlüssel. Für komplexere Fahrten kannst du direkt eine vollständige Kamera in JSON oder YAML übergeben. Auch `camera.yaml` aus der [Kameraprobe](Kameraprobe.md) eignet sich als Eingabe. Überprüfe bei einem geänderten Motiv auch den Bildzielanker. Mit `--subject regular:dial` wählst du einen neuen Anker für die Bildprüfung der Einstellung.

Die Probe ist frei beweglich. Die Kamera kann eine Wand durchqueren. `reframe` prüft die Kamerawerte auch zwischen den Einzelbildern. Prüfe die Sicht auf das Motiv und Hindernisse mit `check`, `proxy` und der [Abnahme](Abnahme.md), bevor du die Kameraschlüssel in die endgültige Filmquelle übernimmst.

## Grenzen

- Meridian übergibt die tatsächlichen Dreiecke, Kameras und starren Posen zu jedem ganzen Filmbild. Schilder und Ziffern verwenden die Schriftkarten des Studios. Mit `--rays` werden das vorberechnete indirekte Licht und seine getrennten Schaltanteile platzsparend gespeichert. Die Echtzeitdarstellung vereinfacht Material, direkte Schatten, Nässe, Regen, Spiegelung und den fotografischen Look. Sie arbeitet ohne Ton und ohne Linsenunschärfe.
- Für die Messung zählt der erste geometrische Treffer. Eine transparente Fläche oder eine Schriftfläche kann näher liegen als das optisch erkennbare Objekt. Der Wert ist die Länge des Strahls. Die Tiefe in der [Schnittansicht](Nordkai.md) misst den Abstand entlang der optischen Achse. Beide stimmen im Bildzentrum überein.
- Das Feld `omitted` benennt weitere Vereinfachungen der konkreten Szene, etwa externe Texturen, Glasscheiben und Partikel. Sets mit verformten Figuren oder freigestellten Aufnahmeebenen benötigen `proxy`. Es gibt keine Übertragung an einen Dienst. Bei mehr als 256 MiB unkomprimierten Szenendaten muss die Vorschau auf eine kleinere Einheit begrenzt werden.
