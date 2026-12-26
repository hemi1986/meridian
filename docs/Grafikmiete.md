# Gemietete Grafikkarte

Ohne passende Grafikkarte rechnet Meridian mit [LLVMpipe](Softwarebetrieb.md) auf der CPU. Für einen ganzen Film in hoher Qualität kann `tools.vast` stattdessen für kurze Zeit einen Rechner bei [Vast.ai](https://vast.ai) mieten. Das Werkzeug kopiert Meridian und einen Ordner dorthin, startet `render`, holt die Ergebnisse zurück und löscht den Rechner wieder. Der Teil unter `meridian/` bleibt lokal und kennt den Dienst nicht.

## Vorbereiten

1. Lege bei Vast.ai ein Guthaben und einen API-Schlüssel an. Setze ihn als Umgebungsvariable `VAST_API_KEY`.
2. Halte einen SSH-Schlüssel ohne Passphrase bereit, mit der `.pub`-Datei daneben. Vorgabe ist `~/.ssh/id_ed25519`, ein anderer geht mit `--identity`.

Das Werkzeug braucht Python 3.12 und `ssh`, keine weiteren Pakete.

## Rendern

```powershell
python -m tools.vast offers --max-price 0.5
python -m tools.vast render Kurzfilm --out .work\miete --budget 2 -- --profile master
```

`offers` mietet nichts. `render` nimmt das günstigste passende Angebot oder das mit `--offer`. `--country DE,NL,NO` schränkt die Länder ein, `--gpu` die Karten. Alles nach `--` geht unverändert an `studio.py render`. Beginne mit wenigen Bildern, zum Beispiel `-- --profile master --frames 0:3`, und rechne die Zeit aus `render.json` hoch.

Teilen sich mehrere Projekte einen Ordner, nenne sie einzeln. Sie laufen nacheinander auf demselben Rechner:

```powershell
python -m tools.vast render Reihe --film teil-1 --film teil-2 --out .work\miete --budget 3 --frames -- --height 1080 --samples 16
```

Je Film entstehen in `--out` der Ordner `render` und `render.json`, mit `--frames` vor dem `--` auch die Einzelbilder. `doctor.json` nennt die Grafikkarte. Meldet sich dort nur LLVMpipe, bricht der Lauf ab.

Manche Vermieter richten den Grafiktreiber nur zum Rechnen ein, OpenGL fehlt dann. Startet ein Rechner nicht oder kann er nicht zeichnen, löscht das Werkzeug ihn und nimmt den nächsten, höchstens vier nacheinander. Die Zeit dafür zählt zum Budget.

## Kosten

- `--budget` ist die Obergrenze für die Miete in US-Dollar. Fünf Minuten vor dem Ende endet das Rendern, und das Werkzeug holt, was fertig ist. `ok` ist dann `false`.
- Der Datenverkehr kommt hinzu. Berücksichtigt werden nur Rechner mit höchstens 0,02 $ je GB.
- Der Rechner wird auch nach einem Fehler oder Strg+C gelöscht. Verliert dein Computer die Verbindung, löscht der Rechner sich beim Erreichen des Budgets selbst.
- `python -m tools.vast down` löscht übrig gebliebene Rechner dieses Werkzeugs. Andere bleiben unberührt.

## Was du hochlädst

Der Rechner gehört einer fremden Person, die auf die Daten zugreifen könnte. Lade nur Material hoch, das du weitergeben darfst. Der ganze angegebene Ordner wird kopiert, ohne `.env`-Dateien, `.git` und Caches. Ein Link, der aus dem Ordner hinausführt, führt zum Abbruch. Der API-Schlüssel bleibt auf deinem Computer.
