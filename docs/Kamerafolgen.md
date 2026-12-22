# Die Kamerafolge eines Storyboards planen

Der Agent wählt Schauplatz, Objekte, Handlungen und Bildwirkung. `coverage` sucht in der aufgebauten Geometrie nach passenden Fahrten, koppelt Hoch- und Querformat und bewertet die Schnittfolge. Die Originalszene und das Board bleiben erhalten.

## Den zweiten Schnitt des Piloten nachstellen

Für eine sofortige Sichtung liegt die vollständige [Kamera B](../projects/orbital/studio/kamera-b.yaml) als aufgelöste Alternative im Projekt. `.\studio.cmd preview projects\orbital\studio\kamera-b.yaml --profile draft --out .work\kamera-b.jpg --json` verwendet diesen Stand. Die folgenden Befehle planen die Kamera aus den Regieangaben erneut. Verwende einen neuen Ausgabeordner für die Suche.

```powershell
$p = 'projects\orbital'
.\studio.cmd slots $p --json
.\studio.cmd schema coverage --json
.\studio.cmd coverage $p --brief $p\studio\coverage.yaml --out .work\meine-kameras --json
.\studio.cmd preview .work\meine-kameras --cache $p\.meridian --profile draft --out .work\wide.jpg --json
.\studio.cmd preview .work\meine-kameras --cache $p\.meridian --profile draft --portrait --out .work\tall.jpg --json
.\studio.cmd run .work\meine-kameras --profile master --samples 32 --rays 512 --cache $p\.meridian --crf 14 --strict --out .work\kamera --json
```

Die [fünf Zeilen Regie](../projects/orbital/studio/coverage.yaml) ersetzen die von Hand gesetzten Kameraschlüssel im ersten Film. Der zweite Anflug zeigt den Frachter seitlich. Die erste und die letzte Totale zeigen die Station über der Erde. Der Zeitplan kommt vom unveränderten Storyboard. Mit `mix` kann dieselbe WAV-Datei wiederverwendet werden.

## Drei Wege zur Laufzeit

| `source` | Voraussetzungen und Ergebnis |
| --- | --- |
| `board` | Ein Set mit Objekten und Licht reicht aus. Der Agent liest `slots` und benennt die gewünschten Shots in der Reihenfolge des Schnitts. Das bestehende CoreSlopper-Board liefert Text und Dauer. Für eine gemischte Ebene ist der nullbasierte Index `layer` erforderlich. |
| `scene` | Ein aufgelöstes Projekt liefert Text, Dauer und Reihenfolge. Jede Einstellung bekommt genau einen Auftrag. Die Beispieldatei [gauge-takes.yaml](../fixtures/gauge-takes.yaml) verwendet diese Variante. |
| `brief` | Ein Set ohne Board und Kameras reicht aus. Das Briefing enthält `frames` und `note` für jede Einstellung. |

Für `board` und `brief` kommen die Objektbahnen aus dem Set. Sie bleiben auf ihrer absoluten, durchlaufenden Studiouhr. `board` reiht die ausgewählten Takes direkt aneinander. Soll sich ein Objekt in einer ausgelassenen Passage weiterbewegen, plane dafür den Anfangszustand der Folgeeinstellung oder drehe den fehlenden Abschnitt mit. Bei einer vorhandenen Bewegung, die erst an neue Schnittlängen angepasst werden muss, nutze `timing: stretch` in der [Storyboard-Anbindung](CoreSlopper.md) und anschließend `source: scene`.

### Beispiel für einen neuen Kameraplan

Speichere den folgenden Auftrag als `.work/ansichten.yaml` und benutze `fixtures/gauge.yaml` als Set. Die beiden dort existierenden Kameras werden für `source: brief` ignoriert.

```yaml
version: 1
source: brief
takes:
  - shot: shot-001
    frames: 72
    note: Die Kamera schwenkt um das ganze Instrument.
    target: housing
    include: [glow, hand]
    mode: orbit
    yaw: -23
    pitch: 12
    sweep: 33
    fill: .93
  - shot: shot-002
    frames: 48
    note: Die Kamera nähert sich dem Drehpunkt des Zeigers.
    target: housing
    include: [glow, hand]
    mode: approach
    yaw: 20
    pitch: 13
    radius: .68
    travel: .84
    fill: .95
```

```powershell
.\studio.cmd coverage fixtures\gauge.yaml --brief .work\ansichten.yaml --out .work\zeiger --json
.\studio.cmd check .work\zeiger --strict --json
.\studio.cmd run .work\zeiger --profile draft --out .work\testfilm --json
```

## Einstellungsgrößen und Anschlüsse

- `target` bezeichnet einen Objektursprung oder einen Montagepunkt wie `tug:center`. `include` erweitert die Geometrie, die zum Motiv zählt. Die einzelnen Teile einer Maschine sind für die Sichtbarkeitsprüfung sonst möglicherweise gegenseitige Hindernisse.
- Ohne `radius` schätzt der Rechner eine umschließende Kugel im lokalen Zielsystem über bis zu sieben Posen. Für eine Nahaufnahme gib einen passenden Anker, den gewünschten Radius in Metern und bei Bedarf den Versatz `bias` an. Der Zielanker selbst muss im Bild bleiben.
- `yaw` und `pitch` bezeichnen den Wunschblick im lokalen System, `arc` die erlaubte seitliche Abweichung pro Seite. `mode`, `fill`, `sweep`, `travel`, `roll`, `fov` und `iris_mm` entsprechen [Move](Vertraege.md).
- `left_of: [alpha, 'tug:center']` prüft an jedem Frame, dass beide Punkte vor der Kamera liegen und der erste mindestens ein Prozent der Bildbreite links vom zweiten projiziert wird. Das ordnet die Bewegungsachse. Der zweite Anker darf dabei außerhalb des Bildrands liegen. Soll ein Kontakt die beiden Punkte zusammenführen, beziehe die Achse auf die weiter auseinanderliegenden Körpermitten.
- Die Suche bewertet pro Format bis zu 27 Richtungen. Der Sichttest beginnt mit 527 Strahlen pro Probe. Bei weniger als drei Treffern auf der unverdeckten Silhouette folgt ein Raster mit 4743 Strahlen. Die Sichtprüfung verwendet weiterhin alle Hindernisse. Er belohnt freie Sicht, belegte Bildfläche und vorhandenes Direktlicht. Schatten werden gegen die Szene geprüft. Für die Flächenlichter wird ihr Mittelpunkt abgetastet.
- Pro Format verbleiben höchstens fünf Kandidaten nach der Prüfung aller Kamerapositionen und Verbindungen. Aus bis zu 25 Paaren pro Schnitt wählt dynamische Programmierung einen gemeinsamen Pfad. Sie berücksichtigt Blickrichtung beider Formate, sehr ähnliche Folgebilder und plötzliche Richtungswechsel bei wiederkehrenden Objekten. Die Bewertungen sind filmische Heuristiken. Extreme Perspektiven, Unschärfe, Spiegelungen und verdeckte Schriften brauchen weiterhin eine Sichtung.

## Hochformat gezielt gestalten

Für `coverage`, `stage` und musikalische Storyboards kann eine Einstellung unter `portrait` eine abweichende Kadrierung bekommen. Im Querformat zeigt die Kamera etwa den Kiosk aus der Nähe. Im Hochformat muss auch die danebenstehende Uhr sichtbar bleiben. Dieser Ausschnitt aus [Frühschicht](../fixtures/nordkai/early.yaml) legt das fest.

```yaml
target: kiosk:till
must_see: [kiosk:sign, kiosk:counter]
radius: 2.251
fill: .825
portrait:
  radius: 2.98
  fill: .856
  bias: [.179,.66,0]
  fov: 39
  pitch: -.5
  yaw: 6
  must_see: [clock:face]
  safe_margin: .123
```

Die Zusatzfelder `radius`, `fill`, `bias`, `fov`, `pitch`, `yaw` und `iris_mm` ersetzen ausschließlich die entsprechenden Werte der hohen Kamera. Wie bei der allgemeinen Suche ist `fov` der Ausgangswert. Für 9:16 multipliziert Meridian ihn mit 1,35 und begrenzt auf 82 Grad. `must_see` ergänzt die gemeinsamen Anker. Von beiden Mindestabständen zum Bildrand gilt der größere Wert. Die Sichtprüfung bezieht sich auf den jeweiligen Punkt. Verlange für breite Motive mehrere Anker oder ergänze den Bildrand. Bewegungsart, Motiv, Fokusziel und Zeitfenster bleiben gleich. Die Kamerasuche wählt innerhalb der zugelassenen Winkel. Das vollständige Ergebnis steht in `takes.yaml`.

## Ergebnis prüfen

Im neuen Ausgabeordner stehen `studio/scene.yaml` mit aufgelösten Kameras, die verwendeten Referenzen, `coverage.yaml`, die Ranglisten samt Wahl in `coverage.json` und `snapshot.json` mit Hashwerten. `takes.yaml` enthält die vorgeschlagenen Regieanweisungen. Eine bestätigte Alternative für ein Board kann als `studio/direct.yaml` übernommen werden, wenn die Bindung zu den geschnittenen Medien passt. Der schnellere Weg für eine alternative Einstellung ist ein eigener Render des neuen Ordners mit anschließender `publish`-Prüfung gegen das Board.

Bei `ok: false` und `blocked` enthält die Ausgabe die abgelehnten Einstellungen und Gründe. Es entsteht kein halbfertiges Zielprojekt. Prüfe bei `framing_or_screen_order` zuerst die Position des Zielankers und die Kameraseite. Prüfe bei `obscured_or_small` die Größe, die Sicht und die Gruppierung. Bei `travel_or_clearance` ändere die Kameradistanz oder das Set. Verändere nur den betreffenden Auftrag und wiederhole die Suche.
