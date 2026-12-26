# Orchester und Geräusche

`orchestra` spielt eine geschriebene Partitur mit lokalen Aufnahmen einzelner Töne. Das Ergebnis ist eine WAV-Datei mit genau der Länge des Films, passend für `mix`. Es wird nichts geladen und keine Musik generiert. Dieselbe Partitur ergibt mit denselben Aufnahmen dieselbe Datei.

## Aufnahmen vorbereiten

Vorbereitet ist die Besetzung für [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE), ein Orchester unter CC0. Lade die Bibliothek selbst und behalte ihre Ordner bei. Einzelne Instrumente genügen.

```powershell
.\studio.cmd orchestra-index Klang\vsco --out Klang\vsco.json --json
```

Der Befehl misst jede Aufnahme: Beginn des Tons, Lautstärke und Tonhöhe. Bibliotheken zählen Oktaven verschieden. Ein ganzer Ordner richtet sich deshalb nach der Mehrheit seiner gemessenen Töne. `tuning` nennt je Ordner die Verschiebung und wie viele Aufnahmen übereinstimmen.

## Partitur

```yaml
version: 1
id: ankunft
fps: 24
frames: 240
beats: [0, 12, 24, 36, 48, 60, 72, 84, 96, 110, 124, 138, 152, 240]
voices:
  - {instrument: timpani-roll, at: 0, play: D3/8, swell_db: [-26, 0]}
  - {instrument: cellos-short, at: 0, play: 'D3!/.5 D3/.25 D3/.25', repeat: 8}
  - {instrument: horns, at: 8, play: 'D4+A4!/2 F4/2'}
sounds:
  - {file: klang/tor.wav, frame: 96, gain_db: 10, speed: 0.8}
hushes:
  - {frame: 200, until: 230, fade_s: 0.1}
```

`beats` enthält für jeden Schlag seine Bildnummer. Schläge dürfen verschieden lang sein, so folgt das Tempo dem Bild. Zwischen zwei Schlägen wird gleichmäßig geteilt.

| Schreibweise | Bedeutung |
|---|---|
| `D3/1` | Ton und Länge in Schlägen, `C4` ist das eingestrichene C |
| `D3+A3/0.5` | mehrere Töne gleichzeitig |
| `r/1` | Pause |
| `x/1` | Schlag ohne Tonhöhe, etwa Becken oder Trommel |
| `D3!/1`, `D3?/1` | betont, leise |

| Feld | Wirkung |
|---|---|
| `swell_db` | An- oder Abschwellen über die ganze Stimme, auch innerhalb eines langen Tons |
| `sounds` | Einzelne Aufnahmen ab einem Bild. Pfade gelten ab dem Ordner der Partitur |
| `hushes` | Das Orchester verstummt samt Nachhall, Geräusche laufen weiter |
| `room_s`, `loudness` | Nachhall in Sekunden, Ziel in LUFS |
| `instruments` | Eigene oder geänderte Instrumente: `files` als regulärer Ausdruck auf den Pfad, `held` für ausgehaltene Töne, `pitches` für Dateien ohne Notennamen |

Vorbereitete Instrumente: `horns`, `trumpets`, `trombones`, `tuba`, `violins`, `violas`, `cellos`, `basses` (ausgehalten), dazu `-short` für kurze Töne, bei Violinen, Bratschen und Celli `-tremolo`, bei Violinen, Celli und Bässen `-plucked`. Außerdem `trombone-fall`, `harp`, `bassoon`, `clarinet`, `glockenspiel`, `xylophone`, `timpani`, `timpani-roll`, `bass-drum`, `tenor-drum`, `gong`, `crash`, `cymbal-roll` und `anvil`.

## Ohne Hören prüfen

Der Bericht nennt Lautheit, Spitzenpegel und den Pegel jeder halben Sekunde. `review` meldet Töne, die mehr als vier Halbtöne von einer Aufnahme entfernt liegen, und Töne, die länger klingen sollen als ihre Aufnahme. Ob die Musik gefällt, entscheidet weiterhin jemand mit Ohren.

Die Tonhöhenmessung arbeitet bis etwa 28 Hz hinunter. Pauken haben unharmonische Obertöne, für die fünf VSCO-Pauken sind die Haupttöne deshalb fest hinterlegt.
