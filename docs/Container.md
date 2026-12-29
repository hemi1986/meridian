# Meridian im Container

Zu jeder Version ab 0.9.0 gibt es ein Image mit Python, Mesa und `ssh`, für PCs und für Macs mit Apple-Chip. Auf dem Computer genügt damit Docker. Im Container rechnet Meridian auf der [CPU](Softwarebetrieb.md). Für einen ganzen Film kannst du von dort aus eine [Grafikkarte mieten](Grafikkartenmiete.md).

Hole die gewünschte Version und gib ihr den kurzen Namen, den die Befehle unten verwenden:

```powershell
docker pull ghcr.io/hemi1986/meridian:0.9.0
docker tag ghcr.io/hemi1986/meridian:0.9.0 meridian
```

`latest` statt der Nummer ist die neueste Version. Für ein Projekt, das später noch genauso rechnen soll, nimm die Nummer.

Den Stand dazwischen baust du mit dem [Dockerfile](../Dockerfile) selbst, aus einem Checkout oder direkt aus dem Repository. Hinter `#` steht der gewünschte Commit:

```powershell
docker build -t meridian .
docker build -t meridian https://github.com/hemi1986/meridian.git#COMMIT
```

## Rendern

Der Ordner mit deinen Filmen kommt als `/film` in den Container. Netz braucht ein Render nicht:

```powershell
docker run --rm --network none -v ${PWD}:/film meridian python studio.py --llvmpipe doctor --json
docker run --rm --network none -v ${PWD}:/film meridian python studio.py --llvmpipe render /film/Kurzfilm --out /film/fertig --json
```

## Grafikkarte mieten

Setze `VAST_API_KEY` in deiner Umgebung. `-e` ohne Wert reicht den Schlüssel weiter, ohne dass er im Befehl steht. Diese Befehle brauchen Netz:

```powershell
docker run --rm -e VAST_API_KEY meridian python -m tools.vast offers
docker run --rm -it -e VAST_API_KEY -v ${PWD}:/film meridian python -m tools.vast render /film/Kurzfilm --gpu RTX_4090 --out /film/miete --budget 2 -- --profile master
```

Beende einen laufenden Render mit Strg+C. Das Werkzeug holt dann alle fertigen Bilder und beendet die Miete. `docker stop` lässt dafür nur zehn Sekunden Zeit. Wird der Container vorher beendet, räumt `python -m tools.vast down` auf. Sonst endet die Miete beim Erreichen des Budgets.

## Dateirechte unter Linux

Der Container schreibt als Benutzer 1000. Hat dein Konto eine andere Nummer, gib ihm im Filmordner Schreibrechte. Die Ergebnisse gehören danach diesem Benutzer, mit `sudo chown -R $(id -u) miete` übernimmst du sie. Docker Desktop unter Windows und macOS regelt das selbst.
