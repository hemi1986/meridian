# Welche Referenzen helfen

Eine Referenz bekommt eine konkrete Aufgabe. Für eine erste Probe reichen wenige gut ausgewählte Ansichten. Der Agent protokolliert, was er gesehen hat, wie sicher der Maßstab ist und welchen Teil davon er in Geometrie, Material, Zeit oder Kamera übersetzt.

| Gesuchte Entscheidung | Geeignete Aufnahme | Anwendung im Studio |
| --- | --- | --- |
| `geometry` | Vorder-, Seiten- und Rückansicht, zwei Dreiviertelansichten, möglichst wenig Verzerrung | Silhouette, Anschlüsse, funktionale Baugruppen und Details modellieren |
| `scale` | Zeichnung mit Maß, bekannte Tür, Person, Griff oder genormte Verbindung | Einen Meterbezug festlegen und weitere Größen plausibilisieren |
| `material` | Nahaufnahme derselben Oberfläche bei weichem Licht und bei Streiflicht | Rauigkeit, Lackdicke, Gebrauchsspuren, Glanzbreite und Fasen festlegen |
| `lighting` | Übersicht mit klarer Schattenkante, bedeckten Flächen und sichtbaren Glanzlichtern | Lichtrichtung, Füllung, Kontrast, Lichtkarten und Belichtung festlegen |
| `motion` | Kurzer unverdeckter Ablauf mit erkennbarem Kontakt und Ruhephase | Achse, Hub, Beschleunigung, Anschläge und Haltezeit in Frames übersetzen |
| `camera` | Kurzer zusammenhängender Ausschnitt mit Vorder- und Hintergrund | Perspektive, Blickrichtung, Parallaxe und Geschwindigkeit abschätzen |
| `continuity` | Anschlussbild aus voriger Einstellung, Zustandsbild oder freigegebene Figurentafel | Farben, Positionen, Markierungen und Zustand wiedererkennen |
| `mood` | Wenige stilprägende Ansichten mit einer klaren Aussage | Prioritäten für Licht, Detaildichte und Farbpalette bestimmen |
| `mesh` | Eigenständige GLB-Datei mit geklärter Nutzung | Als `library.glb@1` für starre Geometrie oder `library.actor@1` für Skins und Morphs platzieren |
| `plate` | Vorgefertigte `.mplate` mit RGBA und optionaler Tiefe | Als `library.plate@1` einbinden und Kamera, Bewegung und Verdeckung kontrollieren |
| `texture` | Equirektanguläre 2:1-Karte ab 512 × 256 | Als lokale Boden- oder Wolkenkarte von `environment.planet` laden |

Die ersten acht Rollen sind Studien. Der Agent sieht sie an und hält ihre Konsequenzen im Rezept fest. Sie werden nicht automatisch projiziert. `texture`, `mesh` und `plate` sind lokale Produktionsdateien. Für alle drei müssen SHA-256 und eine belegte Nutzung vorliegen. `own` steht für eigenes Material und `licensed` für lizenzierte Nutzung. `project` kennzeichnet bei `origin: supplied` vom Auftraggeber für diese Arbeit bereitgestelltes Material. Eine öffentliche Weitergabe ist daraus nicht abzuleiten.

## Sichtung vor dem Import

```powershell
.\studio.cmd study .\eingang\material.jpg --json
.\studio.cmd study .\eingang\anflug.mp4 --window 1.5 5.2 --count 10 --columns 5 --out .work\anflug.jpg --json
.\studio.cmd study .\eingang\drehung.mp4 --cycle --count 12 --columns 4 --out .work\drehung.jpg --json
.\studio.cmd study .\eingang\geraet.glb --json
```

`eingang` bezeichnet hier den tatsächlichen Medienordner. Die CLI versteht PNG, JPEG, WebP, TIFF, MP4, MOV, WebM und MKV sowie eingebettete GLB-Dateien und `.mplate`. Die Videovorschau verteilt die Aufnahmen zeitlich gleichmäßig. `--cycle` spart bei einem geschlossenen Umlauf die wiederholte Endansicht aus. Zeiten sind Sekunden ab Medienbeginn. Eine gleichförmige Drehung lässt sich daraus allein nicht ableiten. Die Hashwerte identifizieren Dateien. Sie sind kein Nachweis über deren Inhalt oder Lizenz.

## Aufnahme in ein Projekt

```powershell
$p = '.work\neues-set'
New-Item -ItemType Directory -Force -Path $p
.\studio.cmd ref-add $p .\eingang\material.jpg --role material --origin supplied --rights study --credit "Aufnahme aus dem Brief" --use "Breite des Glanzes und Kantenabrieb prüfen" --bind --json
.\studio.cmd ref-add $p --url "https://www.youtube.com/watch?v=JEpiTo5rERk" --window 70 141 --role camera --origin supplied --rights study --credit "sky stars, vom Auftraggeber verlinkter Vergleich" --use "Größenwirkung und Parallaxe eines Vordergrundobjekts studieren" --bind --json
.\studio.cmd ref-add $p .\eingang\geraet.glb --role mesh --origin authored --rights own --credit "Eigene Modellierung" --use "Gehäuse als starres Bauteil einbauen" --bind --json
```

Ersetze Urheber- und Rechteangaben durch die tatsächlichen Verhältnisse. `ref-add` kann vor der ersten Szenendatei laufen. Es kopiert die lokalen Daten unter `assets/references` und pflegt `references.yaml`. Mit `--bind` wird die Zuordnung unter `studio/studies.json` hinterlegt. Ohne diese Option liefere den zurückgegebenen Rollenblock unter `references` in `studio/scene.yaml` mit. Eine bereits definierte Rolle bleibt bestehen. Referenziere die zurückgegebene ID am passenden Objekt oder Shot unter `refs` und bei einem GLB zusätzlich unter `params.source`. Vermeide konkurrierende Deklarationen für dieselbe ID. Prüfe mit `references` und `validate`. Für Änderungen an den eigentlichen Dateibytes verwende eine neue ID.

Eine URL ohne lokale Datei erhält den Status `link-only`. Die CLI lädt sie nie selbst herunter. Der Agent prüft eine erreichbare Quelle mit den dafür verfügbaren Mitteln und nennt unzugängliche Stellen. Für Studien aus Videos reichen oft Zeitfenster und beschriebene Beobachtungen. Produktionsmodelle, Filmaufnahmen und Planetentexturen müssen lokal vorliegen. Überprüfe vor einer Weitergabe, ob reine Studien im Projektordner enthalten sind. Auch `freeze` kopiert die zum Rezept gehörenden lokalen Studien.

## Echte und erzeugte Aufnahmen kombinieren

Nutze reale Fotos als Maß- und Materialbezug. Lokale oder cloudbasierte Bildmodelle eignen sich für Varianten einer eigenen Formensprache oder eine Lichtidee. Ein Video kann eine neue Kamerabewegung oder einen Bewegungsrhythmus erproben. Halte pro generierter Studie `origin: local-model` oder `origin: cloud-model`, Modellbezeichnung, tatsächlichen Prompt, bei Verfügbarkeit Seed, gewählte Variante, Dateihash und Nutzungszweck fest. Dieselbe Eingabe mit demselben Seed ist bei einem Modellwechsel kein verlässlicher Ersatz für die archivierte Datei. Meridian sendet selbst keine Medien an solche Dienste.

**Beispiel für einen Entwurf**

> Entwickle drei Ansichten derselben zivilen orbitalen Versorgungsfähre, die Kabine links und ein schmaler Kopplungsflansch rechts. Zeige eine linke Seite, die Stirnseite und die Rückseite bei neutraler langer Brennweite. Behalte Fensterzahl, Türen und Ausleger unverändert. Matte weiße Hitzeschutzplatten, dunkelgraue Wartungsfelder, eine schmale rostrote Kennlinie. Weiches weißes Studiolicht, leerer Hintergrund, ohne Schrift.

**Beispiel für eine Bewegungsstudie**

> Sechs Sekunden, feste Kamera im Schrägprofil des Kopplungsrings. Ein Frachter bremst auf den letzten Zentimetern gleichmäßig ab. Nach dem Kontakt halten die beiden Stirnflächen still. Acht auseinanderstehende Greifer bewegen sich radial nach innen und bleiben hinter dem Flansch stehen. Unveränderte Kameraposition, gleichbleibende Sonne, keine Schnitte.

Prüfe jede Ansicht gegen die anderen. Wenn die Geometrie zwischen Bildern wechselt, bestimme eine bevorzugte Ansicht und kennzeichne die übrigen nur als Ideenskizzen. Bei ORBITAL entstehen Platten, Verriegelung, Logos und Bewegung in Code. Die [Quellen](Quellen.md) dokumentieren, welche Vorlagen tatsächlich verwendet wurden.

## 360-Grad-Figuren

Für die Sichtung einer Figur nutze [studio-character-reference](../.agents/skills/studio-character-reference/SKILL.md). Ein ruhiger Umlauf, ein zweiter leicht erhöhter Blick und Aufnahmen von Gesicht, Händen und Haaren helfen besonders. Die ganze Figur sollte mit etwas Rand sichtbar bleiben. Eine einfarbige Fläche ist gut segmentierbar. Transparenz allein löst keine Verdeckungen. Wähle eine lockere A-Pose mit Abstand zwischen Armen und Rumpf, getrennten Beinen, gleichbleibendem Ausdruck und diffusem Licht.

Halte Änderungen des Motivs von Änderungen der Kameraposition getrennt. Eine stabile Grundform, bereinigte Farbkarten, ein Skelett, Gewichte und korrekt verformbare Gelenke sind eigene Arbeitsschritte. Für festgelegte Darbietungen liefert ein externer Agent RGBA-Bilder und gegebenenfalls die Tiefe. Für veränderbare Posen liefert er eine vorbereitete GLB. [Figuren und Eingabedaten](Figuren.md) erläutert beide Wege.
