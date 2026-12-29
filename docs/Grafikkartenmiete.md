# Grafikkartenmiete

Ohne passende Grafikkarte rechnet Meridian mit [LLVMpipe](Softwarebetrieb.md) auf der CPU. Für einen ganzen Film in hoher Qualität kannst du stattdessen bei [Vast.ai](https://vast.ai) stundenweise eine Grafikkarte mieten. Du suchst die Karte aus, `tools.vast` erledigt den Rest: Es kopiert Meridian und deinen Ordner dorthin, startet `render`, holt die Ergebnisse zurück und beendet die Miete. Der Teil unter `meridian/` bleibt lokal und kennt den Dienst nicht.

## Vorbereiten

Lade bei Vast.ai nur wenig mehr Guthaben auf, als Budget und [Datenverkehr](#kosten) zusammen ergeben. Mehr als das Guthaben kannst du nicht verlieren. Reicht es nicht, hält der Dienst die Karte mitten im Render an. Hinterlege dafür keine Kreditkarte, sonst bucht er von selbst nach. Lege einen API-Schlüssel an und setze ihn als Umgebungsvariable `VAST_API_KEY`.

Das Werkzeug braucht Python 3.12 und `ssh`, keine weiteren Pakete. Beides steckt auch im [Container](Container.md). Den SSH-Schlüssel für die Verbindung erzeugt es selbst und löscht ihn am Ende. Mit `--identity` nimmt es einen eigenen ohne Passphrase, die `.pub`-Datei liegt daneben.

## Grafikkarte aussuchen

```powershell
python -m tools.vast offers
python -m tools.vast offers --gpu RTX_5090 --country DE,NL,NO
```

`offers` mietet nichts. Ohne `--gpu` zeigt es von jeder Grafikkarte das günstigste Angebot mit Nummer, Speicher, Stundenpreis und Land, mit `--gpu` die zehn günstigsten Angebote dieser Karte. `--max-price 0.5` und `--min-vram 24` grenzen weiter ein, `--json` liefert dasselbe für Programme.

Der Preis enthält 40 GB Speicherplatz. Bis ein Film fertig ist, liegen dort alle seine Bilder, in 4K etwa 10 MB je Bild und mit HDR mehr. Für mehr als zwei Minuten in 4K miete deshalb mehr, etwa mit `--disk 100` bei `offers` und `render`. Reicht der Platz nicht, bricht das Werkzeug schon nach den ersten Bildern ab und nennt einen passenden Wert.

## Mieten und rendern

Miete genau ein Angebot über seine Nummer:

```powershell
python -m tools.vast render Kurzfilm --offer 12345678 --out .work\miete --budget 2 -- --profile master
```

Oder nenne nur die Karte, dann nimmt das Werkzeug ihr günstigstes Angebot:

```powershell
python -m tools.vast render Kurzfilm --gpu RTX_4090 --out .work\miete --budget 2 -- --profile master
```

Eins von beiden ist Pflicht. Alles nach `--` geht unverändert an `studio.py render`. Beginne mit wenigen Bildern, zum Beispiel `-- --profile master --frames 0:3`, und rechne die Zeit aus `render.json` hoch. Eine solche Auswahl ergibt keinen Film, die Bilder kommen einzeln zurück.

Teilen sich mehrere Projekte einen Ordner, nenne sie einzeln. Sie laufen nacheinander auf derselben Grafikkarte:

```powershell
python -m tools.vast render Reihe --film teil-1 --film teil-2 --gpu RTX_4090 --out .work\miete --budget 3 --frames -- --height 1080 --samples 16
```

Je Film entstehen in `--out` der Ordner `render` und `render.json`, mit `--frames` vor dem `--` auch die Einzelbilder unter `frames`. `doctor.json` nennt die Grafikkarte. Meldet sich dort nur LLVMpipe, bricht der Lauf ab.

Manche Vermieter richten den Treiber nur zum Rechnen ein, OpenGL fehlt dann. Manche Angebote sind schon vergeben und stehen trotzdem noch in der Liste. Mit `--gpu` probiert das Werkzeug das nächste Angebot derselben Karte, höchstens vier. Mit `--offer` bricht es ab, und du suchst ein anderes aus. Die Zeit dafür zählt zum Budget.

## Wenn der Film nicht fertig wird

Ist das Budget aufgebraucht, tritt ein Fehler auf oder drückst du Strg+C, holt das Werkzeug alle bis dahin fertigen Bilder nach `frames`. Erst ein zweites Strg+C bricht auch das Kopieren ab.

Das Werkzeug misst dafür die Verbindung und rechnet hoch, wann der Film fertig ist. Reicht das Budget nicht, warnt es früh und hört rechtzeitig auf, damit die fertigen Bilder noch ankommen. `ok` ist dann `false`. Reicht es nur noch für den fertigen Film und nicht mehr für alle Einzelbilder, rechnet es weiter und sagt es dir. Brichst du danach ab, gehen Bilder verloren.

Mit derselben Fassung von Meridian und denselben Optionen rechnet eine Grafikkarte in deinem Computer mit diesen Bildern weiter. Eine neue Miete und `--llvmpipe` fangen von vorn an:

```powershell
python studio.py render Kurzfilm --profile master --cache .work\miete --out .work\film
```

Hast du Filme mit `--film` genannt, gehört ihr Name dazu, etwa `--cache .work\miete\teil-2`.

## Kosten

`--budget` ist die Obergrenze für die Miete in US-Dollar, auch wenn das Werkzeug mehrere Karten ausprobiert. Der Datenverkehr kommt hinzu, höchstens 0,02 $ je GB.

Dafür sorgt das Werkzeug:

- Fehler auf deinem Computer meldet es vor der Miete, etwa einen falschen Ordner, fehlende Schreibrechte in `--out` oder zu wenig Guthaben. Ist Meridian mit seinen Paketen installiert, prüft es auch den Film und die Optionen nach `--`.
- Die Miete endet nach dem Render, nach einem Fehler und nach Strg+C. Es fragt so lange nach, bis sie nicht mehr in der Liste steht.
- Ist das Budget aufgebraucht, beendet die Karte sich auch selbst, falls dein Computer aus ist. Diese Sicherung läuft, sobald die Karte gestartet ist, meist nach wenigen Minuten. Ohne sie wird nicht gerendert.
- Würde das Hochladen mehr als die Hälfte des Budgets kosten, bricht es gleich ab.
- Nach einem Verbindungsabbruch versucht es mehrere Minuten lang erneut und kopiert nur, was noch fehlt.

Darauf achtest du:

- **Computer wach lassen.** Schläft er ein, wartet die fertige Karte auf ihn und kostet weiter. Ist das Budget vorher aufgebraucht, sind die Ergebnisse verloren.
- **Mit Strg+C beenden.** Schließt du unter Windows nur das Fenster, läuft die Miete bis zum Ende des Budgets weiter.
- **Budget vorsichtig wählen.** Eine hängende Grafikkarte erkennt das Werkzeug nicht. Dann ist im schlimmsten Fall das ganze Budget weg.
- **Nach einer Fehlermeldung nachsehen.** `python -m tools.vast down` beendet alle Mieten dieses Werkzeugs, auch eine, die gerade rendert. Andere bleiben unberührt. Was noch läuft, zeigt [cloud.vast.ai](https://cloud.vast.ai/instances/).

## Was du hochlädst

Die gemietete Grafikkarte steckt im Rechner einer fremden Person, die auf die Daten zugreifen könnte. Lade nur Material hoch, das du weitergeben darfst. Der ganze angegebene Ordner wird kopiert, ohne `.env`- und `.pem`-Dateien, `.git`, `.ssh` und Caches. Führt ein Link aus dem Ordner hinaus oder zu etwas, das nicht kopiert wird, bricht der Lauf vor der Miete ab. Der API-Schlüssel bleibt auf deinem Computer.
