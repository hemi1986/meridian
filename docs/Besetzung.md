# Wiederkehrende Rollen besetzen

Plane die Menschen auf einer Bühne zunächst als [Statisten](Publikum.md). Bei einer nahen Kamerafahrt kannst du einzelne Personen durch vollständige 3D-Modelle mit eigenen Proportionen, Materialien und Kleidung ersetzen. Das erfordert keine für die Szene geschriebenen Bewegungsdateien.

## Eine private Bibliothek anlegen

Lege die Bibliothek außerhalb des Studio-Verzeichnisses ab. Ein Ordner pro Rolle enthält das unveränderte angelieferte Modell `actor.glb` und die lesbare Karte `role.yaml`. Wähle eine stabile ID und sprechende Merkmale wie Kleiderfarbe, Beruf oder Epoche. Die ID bleibt über verschiedene Filmprojekte hinweg gleich. Eine andere Garderobe erhält eine eigene ID.

Für die folgenden Befehle ist eine für den jeweiligen Einsatz freigegebene GLB erforderlich. Alle Pfade sind Beispiele. Die Studio-Distribution enthält keine Humanoit-Projekte oder fremden Charakterpakete.

```powershell
python studio.py prepare-glb ../Atelier/Gast.glb --json
python studio.py study ../Atelier/Gast.glb --json
python studio.py cast-add ../Besetzung ../Atelier/Gast.glb --id gast --name "Gast im roten Mantel" --tag mantel --tag rot --credit "Produktion Abendfilm, Freigabe für diesen Film" --rights project --json
python studio.py cast ../Besetzung --tag mantel --tag rot --json
```

`cast-add` prüft die Gelenkketten und Grundpose, legt eine neue Kopie an und schreibt eine Prüfsumme. Eine vorhandene ID wird abgewiesen. `cast` prüft beim Auflisten die Quelldateien der ausgewählten Rollen gegen die gespeicherten Prüfsummen. Mehrere Tags müssen alle zutreffen. Die Karte nennt außerdem Größe einschließlich Schuhen und Frisur, Geometrieumfang, Materialzahl, Gelenke, Morph-Ziele und Clipnamen. `height_m` beschreibt die Vorlage in Ruhe. Der Gang kann die Kopfhöhe verändern.

Eine projektgebundene Freigabe lässt sich mit `--rights project` kennzeichnen. Für ein lizenziertes Modell gibt es `--rights licensed`. Lies `credit` und prüfe vor dem Einsatz die Freigabe für deine Produktion. Ein Tag oder eine Prüfsumme bescheinigt keine Nutzungsrechte. Auch der neue Projektordner enthält die verwendeten 3D-Modelle. Gib ihn nur weiter, wenn das ausdrücklich erlaubt ist.

Lege bei Bedarf ein Standbild als `portrait.png` in den Rollenordner neben `role.yaml`. Die Rollenliste nennt dann unter `portrait` den lokalen Bildpfad. Vergleiche Kleidung, Frisur und Silhouette anhand dieses Bildes. Die Vorschau bleibt in der Bibliothek und die Prüfsumme gilt nur für die GLB.

## Einen Platz neu besetzen

```powershell
python studio.py inspect fixtures/crowd --frame 12 --json
python studio.py cast ../Besetzung --scene fixtures/crowd --replace schlange:1 gast --out ../Matinee-Gast --json
python studio.py inspect ../Matinee-Gast --frame 12 --json
python studio.py plan ../Matinee-Gast --timing --json
```

Der Index beginnt bei null. `schlange:1` ist die zweite Person. Für ein Einzelobjekt reicht die ID. Mehrere `--replace` können in demselben Aufruf stehen. Die Quelle bleibt erhalten. Das Ziel muss ein neuer Ordner außerhalb von Set und Bibliothek sein. Meridian kopiert nur die ausgewählten Rollen und die bisherigen Referenzen. Das Ergebnis ist ein aufgelöstes Projekt mit `studio/scene.yaml`, das ohne Editor und ohne Pfad zur Bibliothek funktioniert.

- `assigned` enthält die Zuordnung von Platz zu neuer Objekt-ID und Modellreferenz. Bei mehreren Auftritten derselben Rolle teilen sich die Instanzen eine Referenz. Jede Instanz erhält ihre eigene Pose.
- Die Gruppe behält ihre ursprüngliche Reihenfolge und Abstände. `reserved` markiert besetzte Plätze, damit dort keine zweite Figur steht. Sind alle Plätze belegt, entfällt die bisherige Gruppe. Die erste neue Figur übernimmt dann die bisherige Objekt-ID.
- Startposition, Richtung, Geschwindigkeit, zeitversetzte Schritte, Blickvorgabe und Bewegungsseed kommen aus der Vorlage. Körpergröße und Kostüm kommen aus der GLB. Die neue Schrittlänge folgt den tatsächlichen Beinen. Die Schrittphase kann sich ändern.
- `omitted_prop` meldet zurückgelassenes Zubehör. Für eine Tasche oder ein Ticket braucht die Rolle eine passende Requisite an einem [Handgelenk](Figuren.md) und eine Griffkontrolle. Prüfe bei breiter Kleidung auch den Abstand zum Nachbarn.

## Was die Figur spielen kann

Ein Agent kann die neue Rolle im aufgelösten Set wie jedes `library.actor@1`-Objekt bearbeiten. Die folgenden Parameter gehören in dessen `params`. Die erfundene Referenz-ID muss durch `assigned[].source` ersetzt werden.

```yaml
source: r123456
performance:
  seed: 5612
  energy: 0.8
  gaze_deg: -16
  blink: true
  advances:
    - {frame: 24, duration: 22, distance_m: 0.47}
sockets:
  blick: {joint: mixamorigHead, follow: position}
```

Für durchgehendes Gehen ersetze `advances` durch `speed_m_s: 1.32`. Ein leerer Eintrag `performance: {}` ergibt eine stehende, atmende Figur. `gesture: talk` ergänzt Gesprächsgesten, `gesture: ticket` hebt eine Hand. Die Füße stehen auf der lokalen Ebene Y = 0. Der Weg verläuft entlang der lokalen +Z-Achse. Das System löst Knie und Standbein für die Beinlängen der Figur. Es gibt keine automatische Navigation oder Stoffkollision. Bei Handkontakt, Treppen oder Dialog empfiehlt sich ein dafür erstellter Clip.

`blink` setzt vorhandene `eyeBlinkLeft`- und `eyeBlinkRight`-Kanäle auf allen passenden Teilen gemeinsam. Explizite `expressions` haben Vorrang. `inspect` liefert unter `actors` die zurückgelegte Strecke `travel_m` und den Fußkontakt `planted` in der Reihenfolge rechts, links. Für eine vorgegebene Darbietung entferne `performance` und trage [Clips und Drehungen](Figuren.md) ein. Die beiden Antriebe und eine zusätzliche Objektbahn können sonst dieselbe Verschiebung doppelt anwenden.

## Modelleingang und Grenzen

Erwartet wird eine aufrechte A- oder T-Pose in Metern, Y nach oben, Blick nach +Z und linke Körperseite nach +X. Die gemeinsamen Gelenknamen sind `Hips`, `Spine`, `Head` und beidseitig `UpLeg`, `Leg`, `Foot`, `Arm`, `ForeArm`, `Hand` mit `Left` oder `Right`. Zulässig sind durchgehend die Präfixe `mixamorig`, `mixamorig:` oder keines. Zusätzliche Gelenke werden mitgeführt. Ein beliebiges Skelett mit anderen Achsen oder eine sitzende Grundpose erfordern externe Aufbereitung.

Für [Humanoit](Figuren.md#humanoit-als-externer-editor) nutze einen texturierten Game-Export mit Mixamo-Namen. Eine geschlossene Frisur mit festen Brauen und Wimpern ist unkompliziert, kann im harten Gegenlicht aber wie eine feste Kappe wirken. Prüfe das Gesicht bei der tatsächlichen Bildgröße. Eine externe Aufnahme bleibt eine Option für erkennbare Mimik.

Nutze hoch aufgelöste Figuren dort, wo die Kamera ihre Details tatsächlich sieht. Jede bewegte Figur braucht eine eigene Verformung und Schattengeometrie. Bei einem Überblick genügen oft ein oder zwei detaillierte Rollen im Vordergrund. Wähle vor einem langen Film ein Bild mit besonders engem Kontakt und eines mit der größten Gesichtsfläche.
