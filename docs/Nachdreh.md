# Einen früheren Drehort wiederverwenden

Ein zweites Storyboard braucht oft nur den Bleistift und den Blick zur Tür. Mit `design --set-from` bleiben der Schreibtisch, das Etikett, die Möbel, die Höfe vor den Fenstern und das Licht aus dem ersten Dreh erhalten. Die Kameras können ihre Richtung, Brennweite, Reihenfolge und Dauer ändern.

## Ein Nachdreh im Archiv

Führe die Befehle im Studioordner aus. Lege für Wiederholungen neue Ausgabeordner an. Die Beispiele benötigen nur die CPU.

```powershell
.\studio.cmd design fixtures/nah/Bildaufteilung.md --id kartei --out .work/archiv --cache .work/baum --preview-height 270 --json
.\studio.cmd design fixtures/nah/Wiedervorlage.md --id rueckkehr --set-from .work/archiv --out .work/zweiter --cache .work/baum --preview-height 270 --json
.\studio.cmd produce .work/zweiter/shoot/production.yaml --plan-only --json
```

Öffne beide Szenenbücher `Design.html`. In [Wiedervorlage](../fixtures/nah/Wiedervorlage.md) gibt es keine Angaben zur Einrichtung und zur Aufschrift. Die neue Fahrt beginnt an der Stiftspitze. Das Etikett trägt immer noch „Schlüssel 17“. Die letzte Kamera schaut zur Eingangstür.

Kontrolliere Exitcode, `ok`, `staged`, `review` und `reused_set.verified`. Im Feld `reused_set` stehen die Prüfsummen von Entwurf, Drehplan, Bauplan und ursprünglichem Text. `signature` ist die erwartete Kennung des physischen Aufbaus unter dem laufenden Studio. Sie muss mit `stage.signature` im neuen `design.json` übereinstimmen. Das Studio prüft auch die einzelnen Aufstellungen, Auflagen, Bodenmaße, anfänglichen Lichtpegel und die Anzahl der Modelle und Dreiecke.

Für eine dritte Folge kannst du `.work/zweiter` direkt als Quelle verwenden. Das Studio kopiert die benötigten Bildstudien und ausgewählten Modelle mit ihren Nachweisen. Die Kameraeinstellungen, ungenutzten Dateien neben dem Storyboard und Zwischenspeicher des ersten Drehs gehören nicht zur Folgeszene. Die Quelldateien bleiben unverändert.

## Was muss der Agent übergeben?

| Vorhaben | Eingabe |
| --- | --- |
| Am selben Ort eine andere Handlung filmen | Neuer Zeitplan als Markdown oder `brief.json`, dazu `--set-from` mit dem vollständigen früheren Entwurfsordner oder dessen `design.json` |
| Zusätzlich die Abbildung einer früheren Aufnahme treffen | Mit [shot-guide](Anschluss.md) den Anker und eine Strecke in der alten Aufnahme bestimmen. Den Kameraauftrag im neuen Durchgang mit `--guide` verwenden. |
| Ein neues Kamerafoto berücksichtigen | Bei Markdown neue Fotos ausdrücklich über `--images` und den Nachweis über `--credits` übergeben. Im Kameraauftrag die [Bildmarken](Bildaufteilung.md) unter `observations[].screens` setzen. |
| Dieselbe Kamera bei einem Umbau wiederholen | [Kameraübernahme](Weltenbau.md#die-kamera-bei-einer-maßänderung-stehen-lassen) mit `--cameras-from` und bei Bedarf `--lock-mounts` verwenden. |
| Bewegungen, Schalter und Wetter zeitlich fortsetzen | Für den zeitlichen Anschluss den [Drehplan](Szenenbau.md) mit `stage --match`, `--carry`, erforderlichen Anfangswerten und bei Bedarf `rain_after` nutzen. |

Mit `--set-from` liest Meridian bei Markdown standardmäßig keine zusätzlichen Bilddateien aus dem Ordner des neuen Drehtexts. Das ist wichtig, wenn dort Probeaufnahmen einer anderen Produktion liegen. Bei einem neuen `brief.json` gelten die darin ausgewiesenen Bilder. Vorhandene Stoffe, Farbproben und Maße bleiben erhalten. Frühere Bildmarken gehören zum alten Schnitt und werden für die neuen Aufnahmen verworfen. Ein identisches Bild muss dieselben Quellenangaben tragen.

Die zusätzliche Regie darf `shots`, `auto_composition` und neue Bildmarken enthalten. Ein Zuschlag zum Objektbestand, ein Umbau oder eine andere Lichtvorgabe erfordern eine eigene Setvariante. Für einen Ausschnitt aus demselben Set sind `--protect-views` und `--draft-only` ungeeignet. Das Studio muss den tatsächlich gebauten Drehort ohne Umräumen prüfen. Es meldet bekannte, aber fehlende Gegenstände und anders lautende Aufdrucke. Unbekannte Formulierungen und Wünsche wie „ohne Lampe“ brauchen eine Sichtung. Prüfe bei einer Nahaufnahme, ob der früher gebaute Gegenstand aus der Nähe genug Details zeigt.

## Noch einmal durch die Schiebetür schauen

```powershell
.\studio.cmd design fixtures/valley/Storyboard.md --id ame --out .work/dorf --cache .work/baum --preview-height 270 --json
.\studio.cmd design fixtures/valley/Gegenblick.md --id gegenlicht --set-from .work/dorf --out .work/gegenblick --cache .work/baum --preview-height 270 --json
```

[Gegenlicht](../fixtures/valley/Gegenblick.md) verwendet die Hütte, den Bach und den Schrein des ersten Drehs. Die Weltzeit beginnt bei diesem Nachdreh von vorn. Geometrie, Materialbelegung und Ausgangslicht sind gebunden. Die Filmwiedergabe hängt zusätzlich von Kameraposition, Bewegungsphase, Shadern, Belichtung und Abtastung ab. Beurteile Regen, Wind, Wasser und Lichtwechsel an einer Bewegungsprobe.

## Wenn das Studio zwischen den Drehs aktualisiert wurde

Eine neue Fassung eines Generators kann die Kennung eines Modells ändern, auch wenn sie für diese Parameter ein identisches Dreiecksnetz liefert. Die normale Setprüfung bleibt streng. Ein erfolgreiches `design` speichert dafür ab 0.6.1.dev26 eine zusätzliche Datei `set-proof.json`. Hebe sie mit dem gesamten Entwurf auf. Ein Agent kann damit einen Vergleich ausdrücklich anfordern.

```powershell
.\studio.cmd design fixtures/nah/Wiedervorlage.md --id erneut --set-from .work/archiv --set-proof .work/archiv/set-proof.json --out .work/vergleich --cache .work/baum --json
```

Der Nachweis gehört zur früheren Installation und zum früheren Dreh. Verwende nur Nachweise aus einer vertrauenswürdigen Produktion. Eine Prüfsumme allein bestätigt die Herkunft einer Datei nicht. Das Studio vergleicht die Modellnamen, Scheitelpunkte samt Normalen und Materialdaten, Flächenindizes, Zusatzkanäle, Lichtkreise und die Transformationsmatrizen der Bezugspunkte am ersten Bild. Danach rekonstruiert es die frühere Setkennung und berechnet aus dem früheren aufgelösten Set den erwarteten Wert unter den heutigen Generatoren. Erst danach wird der neue Dreh aufgebaut und gegen diesen Wert geprüft. Die ursprünglichen Dateien und Kennungen bleiben erhalten. Unter `reused_set.model_check` findest du `source_signature`, `signature`, die Zahlen der geprüften Modelle und Matrizen, die Prüfsumme des Nachweises und die Liste `revised` der geänderten Generatorkennungen.

Ein Nachweis lässt sich in der ursprünglichen Studiofassung in eine neue JSON-Datei exportieren.

```powershell
.\studio.cmd set-proof .work/archiv --out .work/pruefung.json --cache .work/baum --json
```

Für eine ältere, dir bekannte Installation ohne diesen Befehl kannst du die einzelne Datei [model_record.py](../meridian/model_record.py) aus dieser Fassung als `set_proof.py` **neben die frühere** `studio.py` kopieren. Verwende dafür einen freien Dateinamen und die damalige Python-Umgebung. Im Ordner dieser früheren Installation lautet der Aufruf beispielsweise

```powershell
.\.venv\Scripts\python.exe -B set_proof.py .work/archiv --out .work/pruefung.json --cache .work/baum
```

Prüfe auch dort Exitcode und `ok`. Der Helfer benötigt einen aufgelösten Entwurf mit unverändertem `venue.yaml`, Drehplan und Szene und einem kompatiblen Studio. Wenn die benötigte frühere Fassung fehlt oder sich Daten im Modell geändert haben, bleibt der Nachdreh gesperrt. Verwende dann die archivierte Installation oder baue eine neue Fassung des Orts auf und vergleiche die Bilder. Ein erfolgreicher Modellvergleich belegt die untersuchten Daten des Sets. Materialshader, Animationen und fertige Filmpixel müssen separat geprüft werden.
