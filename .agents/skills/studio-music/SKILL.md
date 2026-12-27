---
name: studio-music
description: "Compose and play a frame-accurate orchestral film score in Meridian from local instrument recordings, with sound effects, crescendos, silences and a report that can be checked without listening. Nutze diesen Skill für Filmmusik, Orchester, Trailer-Musik, Geräusche, Tonmischung und Einsätze, die genau auf ein Bild fallen sollen."
---

# Meridian · Musik und Orchester

<!--STUDIO_ROOT-->

Lies `docs/Orchester.md`. Verwende im Studio-Stamm `.\studio.cmd` oder in der Python-3.12-Umgebung `python studio.py`. Hole den Datenvertrag mit `schema orchestra --json`. Meridian lädt keine Klänge und erfindet keine Musik. Die Noten schreibst du, die Aufnahmen liegen lokal vor.

1. Kläre die Klänge. Verwende nur Aufnahmen mit passender Lizenz und notiere Quelle und Lizenz im Projekt. Für die CC0-Bibliothek VSCO 2 Community Edition sind Besetzung und Sitzplätze vorbereitet. Vergleiche nach dem Laden die Dateigrößen mit der Quelle, unvollständige Dateien klingen abgeschnitten.
2. Miss die Bibliothek einmal mit `orchestra-index`. Prüfe `unreadable` und unter `tuning`, ob `agree` nahe an `measured` liegt.
3. Liste die Ereignisse im Bild mit ihren Bildnummern auf, etwa Einschläge, Schritte, Schnitte und Titel. Lege daraus `beats` fest, eine Bildnummer je Schlag. Das Tempo darf sich ändern. Wichtige Ereignisse gehören auf ganze Schläge.
4. Plane den Bogen vor den Noten. Eine leise Stelle direkt vor dem Höhepunkt wirkt stärker als ein weiteres Instrument. Setze dafür `swell_db` und `hushes` ein.
5. Schreibe die Stimmen von unten nach oben: Bass und Pauke, treibende kurze Streicher, Akkorde im Blech, zuletzt die Melodie. Halte je Schlag eine Harmonie ein. Schreibe die Partitur bei längeren Filmen mit einem kleinen Skript.
6. Ergänze Geräusche unter `sounds`. Tiefer abgespielt (`speed` um 0,6) wird aus einem Tierlaut ein großes Wesen.
7. Spiele die Partitur mit `orchestra` und prüfe den Bericht: `loudness_lufs`, die Kurve `level_db_half_seconds` gegen den geplanten Bogen und jede Meldung in `review`.
8. Lege die Spur mit `mix` unter das stumme Video. Melde ausdrücklich, wenn niemand den Ton angehört hat. Der Bericht prüft Stimmung, Pegel und Zeit, aber keinen Geschmack.

```powershell
.\studio.cmd orchestra-index Klang\vsco --out Klang\vsco.json --json
.\studio.cmd orchestra Film\Partitur.yaml --library Klang\vsco --index Klang\vsco.json --out .work\musik.wav --json
.\studio.cmd mix .work\film.mp4 .work\musik.wav --out .work\film-mit-ton.mp4 --json
```
