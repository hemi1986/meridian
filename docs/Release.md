# Release

## 1. Vorbereiten

Lege einen Branch `release-0.9.0` an und öffne dafür einen PR `Release 0.9.0`:

1. Erhöhe `__version__` in `meridian/__init__.py`. Solange Meridian bei `0.x` steht, erhöhen neue Funktionen und inkompatible Änderungen die mittlere Zahl, Korrekturen die letzte.
2. Benenne in `CHANGELOG.md` den Abschnitt `## Unreleased` um, zum Beispiel in `## 0.9.0 – 2027-01-15`. Er wird zum Text des Releases. Verlinke Anleitungen darin mit voller Adresse, sonst führen die Links auf der Releaseseite ins Leere.
3. Aktualisiere in `README.md` den Downloadlink und die Neuerungen.
4. Führe auf einem Computer mit Grafikkarte die Tests mit `MERIDIAN_GPU_TESTS=1` aus. Die CI hat keine.

## 2. Veröffentlichen

Der Tag veröffentlicht. Setze ihn nach dem Merge auf den aktuellen Stand von `main`:

```sh
git switch main
git pull
git tag -a v0.9.0 -m "Meridian Studio 0.9.0"
git push origin v0.9.0
gh run watch
```

`.github/workflows/release.yml` vergleicht den Tag mit `__version__` und dem Downloadlink, liest den Abschnitt aus `CHANGELOG.md`, führt die Tests aus und baut das Paket mit `tools.package`. Danach entsteht das GitHub-Release mit `Meridian-Studio-0.9.0.zip` und `SHA256SUMS.txt`. Schlägt ein Schritt fehl, wird nichts veröffentlicht.

Zum Schluss baut der Ablauf das [Docker-Image](Container.md) für amd64 und arm64 und lädt es als `ghcr.io/hemi1986/meridian:0.9.0` und `latest` hoch. Vorher muss `doctor` in beiden Images laufen. Scheitert nur dieser Teil, bleibt das Release bestehen. Starte ihn dann mit `gh run rerun --failed` neu.

## 3. Prüfen

Lade beide Dateien in einen leeren Ordner und vergleiche die Prüfsumme:

```sh
gh release download v0.9.0
sha256sum -c SHA256SUMS.txt
```

Unter macOS heißt der Befehl `shasum -a 256 -c SHA256SUMS.txt`. Entpacke das Paket und starte `doctor --json`. Das Image prüfst du ohne Anmeldung bei GitHub:

```sh
docker logout ghcr.io
docker run --rm --network none ghcr.io/hemi1986/meridian:0.9.0 python studio.py --llvmpipe doctor --json
```

Das Image ist öffentlich wie das Repository. Meldet Docker beim ersten Mal trotzdem `denied`, stelle es unter **Packages → meridian → Package settings** auf öffentlich.
