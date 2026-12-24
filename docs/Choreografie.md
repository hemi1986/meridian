# Eine Filmwelt choreografieren

Bei der [Parade vor dem Kino](../fixtures/parade/README.md) setzen sich fünf Pagen nacheinander in Bewegung. Der Schnitt wechselt mitten im Marsch die Perspektive. Im Finale grüßen die Pagen im Abstand von drei Bildern. Ein gemeinsamer Einsatz steuert die Funken, den Lichtwechsel und das Schild.

Meridian löst die Anweisungen einmal in Bahnen, Clipwechsel, Kamerazeiten und Lichtverläufe auf. Jedes Bild lässt sich direkt anspringen. Ein Agent kann eine neue Einstellung aus demselben Set drehen, ohne die Bewegungen noch einmal zu programmieren.

## Vom Storyboard zum Einsatz

Für [Stoffe im Wind](Stoff.md) adressiert `choreography.gusts` eine Fahne oder eine geordnete Gruppe. `at`, `duration` und `stagger` laufen in Bildern des Sets. `factor` steuert den Wind in der Mitte des Einsatzes. Die Regieansicht zeigt die einzelnen Intervalle auf der Spur **Stoff**.

1. Notiere pro Einstellung Länge, Bildrate, handelnde Objekte, Start- und Endzustand. Verwende für die räumliche Planung eine Gesamtansicht mit einem bekannten Maß. Für Kontakte helfen eine seitliche Ansicht und Bilder vor, während und nach dem Aufsetzen. Bei Videovorlagen dokumentiere die Bildnummern in der Quelle und rechne sie auf die Zielbildrate um.
2. Lege für wiederkehrende Teile ein [Prefab](Baugruppen.md) an. Nenne den bewegten Teil und die mitgeführten Kinder. Ein Wagen braucht beispielsweise eine eigene Bahn, die Räder übernehmen die Wegstrecke.
3. Verwende für verformbare Figuren ein [freigegebenes GLB](Figuren.md) mit den benötigten Clips. Prüfe mit `study` Gelenknamen, Clipdauer und Maße. Lege bei einem Gehzyklus auch die Vorwärtsrichtung, die Kontaktphase und den Weg je vollständigem Zyklus fest.
4. Setze `choreography` in `studio/scene.yaml`, in der Setdefinition `venue.yaml` oder in der Regie für `design`. Wähle gemeinsame Zeitmarken für Ereignisse, die beim Umschnitt zusammenbleiben müssen. Der vollständige [Quelltext der Parade](../fixtures/parade/studio/scene.yaml) zeigt alle Kanäle.

## Eine Gruppe auf die Bühne schicken

Der folgende Auszug setzt die Platzierung `pages` mit dem Teil `body` und die Einstellung `finale` aus der Parade voraus.

```yaml
choreography:
  marks:
    march: 8
    salute: {shot: finale}
  groups:
    formation: {placement: pages, part: body}
  moves:
    advance:
      - {frame: 0}
      - {frame: 8, pos: [0, 0, 0.1875], curve: launch}
      - {frame: 64, pos: [0, 0, 2.8125], curve: linear}
      - {frame: 72, pos: [0, 0, 3], curve: brake}
  actions:
    - {target: formation, move: advance, at: march, stagger: 2}
  clips:
    - {target: formation, at: 0, clip: March, loop: true, stride_m: 1}
    - {target: formation, at: salute, clip: Salute, stagger: 3, blend: 3}
```

`marks` zählt ab Bild 0 des Sets. `{shot: finale, frame: 20}` liegt 20 Bilder nach dem Schnitt ins Finale. Ohne `frame` gilt das erste Bild der Einstellung. In einem Board zählen für die Setzeit nur die Einstellungen dieser Welt. Für `at` sind eine Bildnummer, eine Marke oder ein Versatz wie `{mark: salute, offset: -3}` zulässig.

`groups` akzeptiert eine geordnete Liste von Objekt-IDs wie `[motor, rotor]` oder eine Auswahl aus `assembly.placements`. `placement` nennt die Platzierung, `part` die lokale ID im Prefab. Ausgelassene Plätze entfallen. `reverse: true` kehrt die Reihenfolge um. `stagger` verzögert jeden weiteren Einsatz um die angegebene Zahl von Bildern.

`moves` beschreibt lokale Posen in Metern und Grad ab Bild 0 der Bewegung. Pro Ziel gilt ein durchgehender Pfad. Die letzte Pose eines Abschnitts muss zur ersten Pose des nächsten passen. In Pausen wird die Endpose gehalten. `repeat` zählt alle Durchläufe und verlangt bei Wiederholung eine geschlossene Bewegung. Pro Objekt sind nach dem Auflösen maximal 256 Schlüssel zulässig. Verwende für einen fest platzierten Sockel ein bewegliches Kind. Eine bereits definierte `motion` bleibt geschützt.

## Schritte und Gegenstände

Ein Clip beginnt für jede Figur bei Bild 0 ohne Überblendung. Weitere Clips können verzögert beginnen und über `blend` Bilder in die vorherige Bewegung übergehen. `offset_s` wählt den Zeitpunkt im Clip. `phase_step_s` addiert pro Gruppenmitglied weitere Sekunden. Das eignet sich für unterschiedlich versetzte, zyklische Bewegungen.

Für einen am Ort animierten Lauf steuert `stride_m` die Clipphase über den zurückgelegten Weg. Bei `stride_m: 1` entspricht ein Meter einem vollständigen Zyklus mit beiden Füßen. Die lokale Z-Bahn liefert auch beim Bremsen, Anfahren und Rückwärtslauf den Abspielzeitpunkt. Im Stand bleibt die jeweilige Pose erhalten. Stelle die Figur mit ihrer Grunddrehung in Laufrichtung. Es gelten `loop: true`, `speed: 1` und eine rein lokale Z-Verschiebung ohne Drehung im Pfad. Messe die Schrittlänge am skalierten Modell. Ein Clip mit eingebauter Vorwärtsfahrt würde doppelt verschieben.

Die Laterne im Beispiel hängt am Anschluss `body:palm` des Gelenks `Glove.L`. Ein solcher Anschluss führt die Requisite mit. Der Clip bestimmt Fingerhaltung und Kontakt. Für Übergaben, Treppen, Hindernisse oder einen gemeinsam getragenen Gegenstand muss die passende Bewegung separat vorliegen. Meridian berechnet hier weder inverse Kinematik noch Wege um Hindernisse.

## Während des Marschs den Kopf drehen

Ein Agent kann einen Blick zur Seite direkt im Set animieren. Ergänze in der Parade den Eintrag `glance` unter den vorhandenen `moves` und den Einsatz unter `actions`.

```yaml
moves:
  glance:
    - {frame: 0}
    - {frame: 8, rot: [6, 43, -5], curve: ease}
    - {frame: 14, rot: [6, 43, -5]}
    - {frame: 23, curve: ease}
actions:
  - {target: formation, joint: Head, at: {mark: runway, offset: -9}, move: glance, stagger: 3}
```

Die fünf Köpfe drehen sich ab den Bildern 35, 38, 41, 44 und 47. `joint` benötigt den eindeutigen Namen eines beweglichen Gelenks aus `study`. Die Drehung in Grad wirkt in dessen lokalen Achsen auf die bereits gemischte Pose. Die Schlüssel enthalten nur Drehungen. Ein letzter Schlüssel mit Nullwinkeln führt zurück zur jeweiligen Clippose. Untergeordnete Gelenke und montierte Requisiten folgen der Drehung. Kontrolliere die Achsen am gelieferten Rig und prüfe mit `inspect` die Winkel in `turns`. Ein Blickziel im Raum wird dabei nicht automatisch verfolgt.

## Licht, Schrift, Effekte und Kamera

| Feld | Einsatz in der [Parade](../fixtures/parade/studio/scene.yaml) |
| --- | --- |
| `lights` | `circuit` nennt einen vorhandenen Lichtkreis. `step` schaltet im Zielbild, `linear` blendet vom vorherigen Wert zum Zielwert. Pro Kreis und Bild gilt ein Wert. Die Liste `environment.circuits[].objects` akzeptiert auch Gruppen. Nenne einen geteilten Titel direkt mit seiner Titel-ID, um alle Zeichen zu schalten. |
| `title_starts` | Der Einsatz verschiebt die in `titles` definierten Zeiten von `enter` und `exit` gemeinsam. Die Buchstaben von PARADE starten ab Bild 87 und landen bis Bild 109. |
| `effects` | `start` und `stop` sind relativ zu `at`. Ab `stop` werden keine neuen Partikel erzeugt. Eine Fontäne bei `flash` mit `stop: 20` emittiert in den Bildern 110 bis 129. |
| `cameras` | `finale: [salute, wide]` begrenzt die Kamerafahrt auf die Bilder 90 bis 146. Vorher und danach hält die Kamera die jeweilige Bahnpose. Beide Grenzen liegen innerhalb derselben Einstellung. Das gilt auch für die zugehörige Hochkantkamera. |

## Zeitleiste und zweite Perspektive

```powershell
$p = 'fixtures/parade'
python studio.py schema choreography --json
python studio.py plan $p --timing --out .work/Zeiten.json --timeline .work/Regie.html --json
python studio.py inspect $p --frame 96 --json
python studio.py reframe $p "$p/Seite.yaml" --shot zug --out .work/Seite --json
```

`--timing` liefert Zeitmarken, Schnitte und die aufgelösten Spuren je Objekt. `first` und `last` sind jeweils eingeschlossen. Ein Balken zeigt das Zeitintervall des gewählten Clips oder des Pfads einschließlich seiner Haltephasen. `stage` speichert die benannten Marken in `stage.json` im jeweiligen Set. In einer aufgelösten Kopie bleiben die konkreten Zeiten erhalten. Nutze das Quellprojekt, um die Marken zu verschieben.

Die lokale Regieansicht erlaubt den Sprung zu einer Marke, das Filtern der Spuren und die Einzelbildschaltung mit den Pfeiltasten. Die Leertaste startet und pausiert die Wiedergabe. Nach dem Rendern lässt sich ein Film gleicher Länge und Bildrate verknüpfen.

```powershell
python studio.py plan $p --timeline .work/Film/Regie.html --film .work/Film/parade.mp4 --json
```

Lege HTML und Video zur Weitergabe im selben Ordner ab. Die Prüfung umfasst Bildzahl, Bildrate und Dauer. Prüfe selbst, ob der gewählte Schnitt zur dargestellten Szene gehört. Zum Vergleich der Perspektiven genügt zunächst Bild 55 der beiden Projekte. Für den Anschluss im Film achte auf Fußkontakt, mitgeführte Gegenstände und die Bewegung über die Schnittgrenzen 43/44 und 89/90 hinweg.
