# Grafikkartenmiete

Ohne passende Grafikkarte rechnet Meridian mit [LLVMpipe](Softwarebetrieb.md) auf der CPU. Für einen ganzen Film in hoher Qualität kannst du stattdessen bei [Vast.ai](https://vast.ai) stundenweise eine Grafikkarte mieten. Du suchst die Karte aus, `tools.vast` erledigt den Rest: Es kopiert Meridian und deinen Ordner dorthin, startet `render`, holt die Ergebnisse zurück und beendet die Miete. Der Teil unter `meridian/` bleibt lokal und kennt den Dienst nicht.

## Vorbereiten

Lade bei Vast.ai nur so viel Guthaben auf, wie du ausgeben willst. Eine hinterlegte Kreditkarte belastet der Dienst von selbst, wenn es leer ist. Lege einen API-Schlüssel an und setze ihn als Umgebungsvariable `VAST_API_KEY`.

Das Werkzeug braucht Python 3.12 und `ssh`, keine weiteren Pakete. Beides steckt auch im [Container](Container.md). Den SSH-Schlüssel für die Verbindung erzeugt es selbst und löscht ihn am Ende. Mit `--identity` nimmt es einen eigenen ohne Passphrase, die `.pub`-Datei liegt daneben.

## Grafikkarte aussuchen

```powershell
python -m tools.vast offers
python -m tools.vast offers --gpu RTX_5090 --country DE,NL,NO
```

`offers` mietet nichts. Ohne `--gpu` zeigt es von jeder Grafikkarte das günstigste Angebot mit Nummer, Speicher, Stundenpreis und Land, mit `--gpu` die zehn günstigsten Angebote dieser Karte. Der Preis enthält die 40 GB Speicherplatz, die das Werkzeug mietet. `--max-price 0.5` und `--min-vram 24` grenzen weiter ein, `--json` liefert dasselbe für Programme.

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

Endet das Rendern vorher, weil das Budget aufgebraucht ist, ein Fehler auftritt oder du Strg+C drückst, holt das Werkzeug alle bis dahin fertigen Bilder nach `frames`. Mit derselben Fassung von Meridian und denselben Optionen rechnet jede andere Grafikkarte damit weiter, `--llvmpipe` dagegen fängt von vorn an:

```powershell
python studio.py render Kurzfilm --profile master --cache .work\miete --out .work\film
```

Hast du Filme mit `--film` genannt, gehört ihr Name dazu, etwa `--cache .work\miete\teil-2`. Ein zweites Strg+C bricht auch das Kopieren ab. Die Miete endet trotzdem.

Manche Vermieter richten den Treiber nur zum Rechnen ein, OpenGL fehlt dann. Manche Angebote sind schon vergeben und stehen trotzdem noch in der Liste. Mit `--gpu` probiert das Werkzeug das nächste Angebot derselben Karte, höchstens vier. Mit `--offer` bricht es ab, und du suchst ein anderes aus. Die Zeit dafür zählt zum Budget.

## Kosten

- `--budget` ist die Obergrenze für die Miete in US-Dollar, über alle ausprobierten Karten hinweg. Fünf Minuten vor dem Ende endet das Rendern, und das Werkzeug holt, was fertig ist. `ok` ist dann `false`. Reichen die fünf Minuten für sehr viele große Bilder nicht, behältst du die schon kopierten. Filme kommen vor Einzelbildern.
- Der Datenverkehr kommt hinzu. Angeboten werden nur Karten, bei denen er höchstens 0,02 $ je GB kostet.
- Was auf deinem Computer schiefgehen kann, meldet das Werkzeug vor der Miete: ein fehlendes `ssh`, ein falscher Ordner, kein Schreibrecht in `--out`. Ist Meridian mit seinen Paketen installiert, prüft es auch den Film und die Optionen nach `--`.
- Die Miete endet auch nach einem Fehler und nach Strg+C. Das Werkzeug fragt so lange nach, bis sie nicht mehr in der Liste steht, ohne Internet bis zum Ende des Budgets. Unter Windows beende es nie über das Schließen des Fensters: Dafür lässt Windows keine Zeit, und die Miete läuft weiter.
- Fällt die Verbindung aus, versucht das Werkzeug es mehrere Minuten lang erneut und kopiert nur, was noch fehlt. Schlägt das Einrichten einer Karte fehl, kommt mit `--gpu` die nächste dran.
- Zusätzlich beendet die Miete sich beim Erreichen des Budgets selbst, auch wenn dein Computer aus ist. Bevor das Werkzeug rendert, prüft es, ob diese Sicherung läuft und die Miete beenden darf. Sonst gibt es die Karte zurück. Solange die Karte noch startet, meist wenige Minuten, gibt es die Sicherung noch nicht.
- Lass deinen Computer bis zum Ende wach. Schläft er ein, wartet die fertige Karte auf ihn, und du bezahlst sie. Ist das Budget vorher aufgebraucht, sind die Ergebnisse verloren.
- Ob eine Grafikkarte hängt, erkennt das Werkzeug nicht. Wähle das Budget so, dass du es notfalls ganz verlieren kannst.
- `python -m tools.vast down` beendet übrig gebliebene Mieten dieses Werkzeugs, auch eine, die gerade noch rendert. Andere bleiben unberührt. Prüfe nach einer Fehlermeldung zusätzlich auf [cloud.vast.ai](https://cloud.vast.ai/instances/), dass nichts mehr läuft.

## Was du hochlädst

Die gemietete Grafikkarte steckt im Rechner einer fremden Person, die auf die Daten zugreifen könnte. Lade nur Material hoch, das du weitergeben darfst. Der ganze angegebene Ordner wird kopiert, ohne `.env`-Dateien, `.git` und Caches. Ein Link, der aus dem Ordner hinaus oder auf etwas davon Ausgenommenes führt, bricht den Lauf vor der Miete ab. Deine SSH-Einstellungen gelten für die Verbindung nicht, der fremde Rechner bekommt weder deinen SSH-Agent noch Umgebungsvariablen. Der API-Schlüssel bleibt auf deinem Computer.
