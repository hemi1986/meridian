# Änderungen

## 0.9.0 – 2026-12-29

- **Orchester.** `orchestra` spielt eine geschriebene Partitur bildgenau mit lokalen Aufnahmen, `orchestra-index` misst die Bibliothek dafür ein. Die Anleitung steht in [Orchester und Geräusche](https://github.com/hemi1986/meridian/blob/main/docs/Orchester.md) (#1).
- **Zu leise Partituren.** `orchestra` meldet eine nicht messbar leise Partitur, statt eine stumme Datei zu schreiben (#3).
- **Kameraprobe.** `camera-fit` fand bei Messpunkten in einer Ebene je nach Lage und Betriebssystem eine falsche Kamera (#5).
- **Grafikkartenmiete.** `python -m tools.vast` rendert auf einer gemieteten Grafikkarte bei Vast.ai, holt auch bei aufgebrauchtem Budget die fertigen Bilder zurück und beendet die Miete. Auswahl, Kosten und Grenzen stehen in [Grafikkartenmiete](https://github.com/hemi1986/meridian/blob/main/docs/Grafikkartenmiete.md) (#2).
- **Container.** Ein `Dockerfile` baut Meridian mit Python, Mesa und `ssh`, für Filme auf der CPU und gemietete Grafikkarten. Die Anleitung steht in [Meridian im Container](https://github.com/hemi1986/meridian/blob/main/docs/Container.md) (#4).
- **Docker-Image zum Herunterladen.** Zu jeder Version liegt ein fertiges Image für amd64 und arm64 unter `ghcr.io/hemi1986/meridian`. Mit Docker unter Windows ist es noch nicht ausprobiert (#6).

## Ältere Fassungen

Die Änderungen bis 0.8.0 stehen bei den [Releases auf GitHub](https://github.com/hemi1986/meridian/releases).
