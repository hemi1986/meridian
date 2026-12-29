# Meridian im Container

Das [Dockerfile](../Dockerfile) baut ein Image mit Python, Mesa und `ssh`. Auf dem Computer genügt damit Docker. Im Container rechnet Meridian auf der [CPU](Softwarebetrieb.md). Für einen ganzen Film kannst du von dort aus eine [Grafikkarte mieten](Grafikkartenmiete.md).

```powershell
docker build -t meridian .
```

Ohne Git-Checkout baut Docker auch direkt aus dem Repository. Hinter `#` steht der gewünschte Commit, damit bleibt der Stand fest:

```powershell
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
