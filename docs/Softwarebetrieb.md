# Filmbilder auf der CPU

Mit `--llvmpipe` kann ein Agent Licht, Schatten, Materialshader und EXR-Kanäle auf einem Rechner mit freier CPU und belegter Grafikkarte prüfen. Dieser Modus nutzt [Mesa LLVMpipe](https://docs.mesa3d.org/drivers/llvmpipe.html) als externen OpenGL-Renderer. Für ein Storyboard, das Erstellen von Geometrie, die Objektbibliothek und `--plan-only` reicht weiterhin die normale Python-Umgebung.

| Aufruf | Wirkung |
| --- | --- |
| `studio.cmd doctor --cpu --json` | Prüft Pakete und FFmpeg, öffnet kein OpenGL. |
| `studio.cmd --llvmpipe doctor --json` | Öffnet den externen Softwaretreiber. Erfordert den Renderer-Namen `llvmpipe` und mindestens OpenGL 4.3. |
| `studio.cmd doctor --json` | Prüft den standardmäßig aktiven Grafiktreiber. |

Der Schalter steht **vor** dem Unterbefehl. Er gilt für den einzelnen Studio-Aufruf. Fehlt Mesa oder meldet sich ein anderer Renderer, endet die Bildberechnung mit einem Fehler. Meridian startet in diesem Modus keinen weiteren Versuch auf dem Desktop-Treiber. Bei einem Fehler darf ein Agent die GPU nur mit entsprechender Freigabe verwenden.

## Windows

Verwende einen vertrauenswürdigen lokalen x64-Build von Mesa mit LLVMpipe. Der Test lief unter Windows mit der [portablen MSVC-Distribution 26.3.2](https://github.com/pal1000/mesa-dist-win/releases/tag/26.3.2). Prüfe Quelle und SHA-256 des Archivs vor Verwendung. Die beiden zusammengehörigen Dateien `opengl32.dll` und `libgallium_wgl.dll` können im externen Ordner `x64` bleiben. Weder das Systemverzeichnis noch die vorhandene Python-Installation benötigen eine Änderung. Die Bibliotheken gehören nicht ins Filmprojekt, in Bildreferenzen oder in die Studio-ZIP. Verwende ausschließlich das vom Betreiber bereitgestellte Verzeichnis.

```powershell
$env:MERIDIAN_MESA_DIR = 'D:\Werkzeuge\Mesa\x64'
$env:LP_NUM_THREADS = '1'
.\studio.cmd --llvmpipe doctor --json
```

Prüfe `ok`, `gpu`, `opengl`, `requested_device` und `software_threads`. Den historischen Schlüssel `gpu` verwendet auch der Bericht des Softwaretreibers für den exakten Gerätenamen. Die Voreinstellung für LLVMpipe ist ein Arbeitsthread. Weitere Arbeit entsteht beim Laden, bei der Geometrie, im Treiber und beim Codieren. `LP_NUM_THREADS` ist keine Obergrenze für die CPU-Auslastung des ganzen Projekts.

## Linux

Mit einer vorhandenen Mesa-Installation mit EGL und LLVMpipe kann `LP_NUM_THREADS=1 python studio.py --llvmpipe doctor --json` den Softwarepfad prüfen. Der Linux-Aufruf wurde über den Kontextvertrag getestet. Die Bildprüfung des Softwarebetriebs lief auf Windows.

## Erstes Vergleichsbild

Die mitgelieferte [Lichtprobe](Lichtprobe.md) erzeugt kleine Testprojekte. Diese Befehle setzen eine eingerichtete Python-Umgebung und unter Windows das oben gesetzte Treiberverzeichnis voraus.

```powershell
.\.venv\Scripts\python.exe -m tools.light_study .work/licht
.\studio.cmd --llvmpipe frame .work/licht/soft --frame 12 --height 216 --samples 4 --rays 64 --atlas 1024 --out .work/licht/Softbox.png --json
.\studio.cmd --llvmpipe passes .work/licht/soft --frames 12 --mask chart --height 216 --samples 4 --rays 64 --atlas 1024 --out .work/licht/Ebenen --json
.\studio.cmd pass-view .work/licht/Ebenen --frame 12 --out .work/licht/Mischer.html --json
```

Die schnelle Lichtprobe zeigt, ob die Kamera, die Ebenen und der Treiber zusammen funktionieren. Für ein Urteil über feinen Glanz vergleiche mehrere aufeinanderfolgende Bilder mit höherer Abtastung. Auch bei denselben Eingaben können sich Rundung, Texturfilterung und Laufzeit zwischen Geräten unterscheiden.

## Eine langsame Berechnung fortsetzen

Für die [Wiederaufnahme der Beleuchtung](Renderer.md#unterbrochene-lichtberechnung) starte denselben Befehl erneut und behalte den Cache. Auch bei einer kurzen Aufnahme kann der erste Beleuchtungsblock auf einem einzelnen CPU-Kern mehrere Minuten benötigen. Die Zeit hängt vor allem von der Geometrie, der Lichtzahl und den Strahlen ab. Der Arbeitsfortschritt ist erst nach der Rückgabe eines Blocks messbar.

## Getrennte Ausgabe

Gib `--llvmpipe` auch bei `status`, `review` und `resume` an, wenn du den Softwarelauf meinst. Lichtpuffer und Filmframes der expliziten CPU-Rechnung haben eigene Schlüssel. Das Set, die Geometrie und die Zeitachse bleiben gleich. Lege für Bilddateien, Schnittordner und `passes` unterschiedliche Ziele je Gerät an. Verwende bei einem Treiberwechsel oder einer Messung auf verschiedenen Rechnern zusätzlich getrennte `--cache`-Ordner.

Plane Speicher für den Hauptspeicher und die einzelnen OpenGL-Puffer ein. Ein kleineres Bild senkt den Bedarf für die Pixel. Die Geometrie und ihre Beschleunigungsstruktur bleiben gleich groß. Prüfe `ssbo_max`, bevor du ein großes Set auf einer Software-Implementierung renderst. Beginne mit einem Ausschnitt oder einem kleinen Testprojekt.

Im Softwarebetrieb schreibt das Studio jede berechnete Filmaufnahme samt Prüfsumme und gegebenenfalls den HDR-Daten vollständig auf die Platte, bevor das nächste Bild beginnt. Nach einem Abbruch übernimmt `resume` alle abgeschlossenen Bilder. Beim Standardbetrieb auf der GPU läuft das Schreiben parallel zum Rendern.

Mit `--checkpoint-samples 4` kann zusätzlich die [Belichtung innerhalb eines Bildes](Renderer.md#unterbrochene-belichtung) fortgesetzt werden. Der Schalter muss bei beiden Aufrufen gesetzt sein. Für lang laufende Proben lässt sich das Intervall bis auf eine Probe reduzieren.

Auch im Softwarebetrieb kann ein anderer Prozess eine [Pause](Renderer.md#auf-anforderung-pausieren) mit `--pause-file .work/halten` anfordern. Bei `--work-limit 8` beginnt Meridian je Aufruf höchstens acht weitere Lichtdurchgänge oder Kameraproben. Für die Wiederaufnahme nach Exitcode 75 dieselben Bildoptionen und dasselbe Grafikgerät verwenden.

Bei parallel laufendem Schnitt oder Bildgenerator nutze `--min-free-mib 6144`, wenn 6 GiB verfügbar bleiben sollen. Prüfe nach Exitcode 75 `reason` und `work.memory` in der Antwort. Die [RAM-Prüfung](Renderer.md#arbeitsspeicher-für-ein-anderes-projekt-freihalten) arbeitet an den Sicherungspunkten. Große Szenen können zwischen zwei Prüfungen mehr Speicher benötigen.
