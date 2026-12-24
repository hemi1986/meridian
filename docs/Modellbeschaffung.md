# Modelle automatisch beschaffen

Ein Agent gibt die Aufgabe vor und stellt einen oder mehrere Kataloge bereit. Meridian prüft die passenden Kandidaten, beschafft bei Bedarf eine freigegebene Datei und übernimmt das gewählte Modell in einen transportablen Szenenauftrag. Ein späterer Dreh kann komplett offline laufen. Der Renderer startet keine Anbieterprogramme. Quellen, Modellkataloge, Referenzbilder und Storyboards bleiben lokal.

## Lokale Baupläne nach Maß

Der [Bauteilkatalog](../fixtures/hardware/Katalog.yaml) bietet drei lokale Rezepte an. Bei `.kit.yaml` passt Meridian die in `sizing` deklarierten Maße an `props.ID.need.size_m` an. Die fertigen Außenmaße zählen für die Auswahl. `selection.json` nennt die gemessenen Werte, den ursprünglichen Kandidaten und für angepasste Modelle eine Varianten-ID. Ein festgelegter SHA-256-Wert muss zum gebauten `.mprop` passen. Der exportierte Katalog enthält feste Varianten. Die [Anleitung mit Beispiel](Bauteile.md) zeigt den vollständigen Ablauf.

## Alterung von GLB-Modellen

Für einen ersten Versuch brauchst du das mitgelieferte [Storyboard](../projects/bandmaschine/Kartons.md) und die [Regie](../projects/bandmaschine/Kartons.yaml). Beide Schachteln beziehen sich auf dieselbe Datei. Das Archivexemplar bleibt intakt, das Fundstück bekommt Druckstellen und eine stumpfe Oberfläche.

```powershell
python studio.py study projects/bandmaschine/assets/references/rc11ef59d0154.glb --json
python studio.py design projects/bandmaschine/Kartons.md --guide projects/bandmaschine/Kartons.yaml --out Arbeit/Kartons --preview-height 180 --json
python studio.py compile Arbeit/Kartons/shoot/sets/set --json
```

In `study` zeigt `aging_slots` die aktiven Materialien. `m0` ist Material Nummer 0 aus der Datei. Der Name und die Zuordnung bleiben erhalten, wenn weitere Modelle ins Set kommen. Das Beispiel erkennt „Printed board“ als `paper`. Die Erkennung verwendet Materialnamen und PBR-Eigenschaften. Ein Name wie „Material.001“ gibt wenig Aufschluss. Bei `auto` entscheidet der Renderer anhand des Metallwerts an der jeweiligen Texturstelle. Prüfe deshalb die Zuordnung am Modell.

### Regie für einen Agenten

Setze `glb_aging` vor `breakdown` oder `design` auf die oberste Ebene der Regie. Ein kompletter Eintrag unter `props.ID.glb_aging` ersetzt die allgemeine Vorgabe für dieses Modell. Die folgenden Zeilen zeigen einen Ausschnitt für ein Gehäuse mit zwei Materialien.

```yaml
glb_aging: {wear: 0.53, damage: 0.12, seed: 378}
props:
  gehaeuse:
    glb_aging:
      wear: 0.78
      damage: 0.65
      seed: 901
      surfaces: {m0: painted-metal}
      protect: [m1]
```

- **Oberfläche** · `wear` von 0 bis 1 regelt Schmutz, abgeriebenen Lack, Oxidation und Glanz. Prüfe feine Spuren im gerenderten Bild. Die CPU-Vorschau zeigt die Form und die grobe Färbung.
- **Form** · `damage` von 0 bis 1 setzt lokale Dellen und Knicke. Die Stärke hängt von Modellgröße, Material und Position ab. Auflage und Übergänge zu geschützten Teilen begrenzen den Eingriff. Mit `damage: 0` bleibt die Geometrie unverändert.
- **Wiederholung** · Bei gleichem Modell, gleicher Ausrichtung im Import, gleichen Maßen und identischen Einstellungen bleiben die Schäden am Objekt. Verwende für Anschlussaufnahmen denselben `seed` und denselben Szenen-Seed. Gib einem weiteren Exemplar für andere Dellen einen eigenen Seed. Ohne Alterungs-Seed gilt 0.
- **Materialwahl** · `surfaces` akzeptiert `auto`, `painted-metal`, `steel`, `zinc`, `copper`, `wood`, `stone`, `plastic`, `leather`, `fabric`, `paper` und `rubber`. Verwende `protect` für unversehrte Materialien. Die IDs sind dateispezifisch. Ein Etikett innerhalb derselben Farbtextur lässt sich damit nicht separat ausschließen.

Bei eigenem Set steht dieselbe Einstellung unter `params.aging` an der Instanz von `library.glb@1`. In einer Kopie der [Bandmaschine](../projects/bandmaschine/studio/scene.yaml) kannst du etwa beim Objekt `package` dessen `params` ersetzen.

```yaml
params:
  source: rc11ef59d0154
  aging: {wear: 0.82, damage: 0.90, seed: 378}
```

### Abnahme und Grenzen

`source-props` prüft die tatsächlichen Außenmaße und das Dreiecksbudget nach der Verformung. Prüfe `selection.json` und im neuen `breakdown.json` den Eintrag `objects.ID.model.aging`. Die Quelldatei bleibt unter ihrer ursprünglichen SHA-256 im Katalog. Zur Wiederverwendung des Zustands die Regie oder das fertige Set aufheben. Im kompilierten Set zeigt `meshes.ID.aging` unter anderem `slots`, `source_triangles`, `max_shift_m` und bei Treffern `strength_scale`. Ein Wert unter 1 zeigt, dass Meridian die Delle zum Schutz schmaler Dreiecke begrenzt hat.

Meridian verfeinert bei Bedarf lange Dreieckskanten in der Nähe eines Treffers. Die Interpolation erhält die Farb- und Okklusionskoordinaten und die Deckkraft. Ab 155.000 Dreiecken verwendet das Modell für die Verformung sein bestehendes Netz. Maskierte, leuchtende und lichtdurchlässige Materialien sind geschützt. Skins und Morphs gehören zu `library.actor@1`. Schäden an starren Modellen sind statisch. Es gibt keine Bruchsimulation oder automatische Anpassung separat montierter Zubehörteile. Prüfe daher auch den Sitz angrenzender Gegenstände. Für Baupläne aus `.kit.yaml` gilt weiterhin [kit_aging](Bauteile.md#alterung-und-schäden).

## Eine echte GLB-Lieferung ausprobieren

Die [Zeittabelle](../fixtures/sourcing/Storyboard.md) verlangt eine Modelllaterne auf der Werkbank. Die [Regie](../fixtures/sourcing/Regie.yaml) kennt Funktion, zwei Zielmaße, drei benötigte Texturkarten und das Dreiecksbudget. Der [Beispielkatalog](../fixtures/sourcing/Katalog.yaml) nennt das Objekt auf Englisch. Die Funktion `street-light` verbindet beide Seiten.

Im Studio-Stamm mit Python 3.12 ausführen. Für jeden Lauf einen neuen Ausgabeordner wählen. Der zweite Befehl erlaubt ausdrücklich den Abruf des GLB von einem Host. Ohne `--fetch-from` arbeitet das Studio nur mit lokalen Dateien.

```powershell
python studio.py breakdown fixtures/sourcing/Storyboard.md --id miniatur --guide fixtures/sourcing/Regie.yaml --out Arbeit/Auftrag --json
python studio.py source-props Arbeit/Auftrag/breakdown.json --catalog fixtures/sourcing/Katalog.yaml --fetch-from raw.githubusercontent.com --out Arbeit/Fundus --json
python studio.py source-props Arbeit/Auftrag/breakdown.json --catalog Arbeit/Fundus/catalog.yaml --out Arbeit/Offline --json
python studio.py design Arbeit/Offline/breakdown.json --out Arbeit/Werkstatt --preview-height 360 --json
```

Der dritte Schritt zeigt die Wiederverwendung des neuen Fundus. Für einen direkten Dreh genügt `design Arbeit/Fundus/breakdown.json` mit einem neuen Ausgabeziel. Für den vollständig lokalen Einstieg kannst du die geprüfte `Lantern.glb` neben eine Kopie des Beispielkatalogs legen und den Host-Schalter weglassen.

**Modellnachweis** · [Lantern von Microsoft und sbtron, 2017](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/Lantern) aus den Khronos glTF Sample Assets. Die [Metadaten](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/main/Models/Lantern/metadata.json) nennen CC0-1.0. Der Katalog verwendet die unkomprimierte GLB-Fassung. Die Binärdatei wird separat beschafft. Die Miniaturgröße von rund 25,66 cm ist eine Entscheidung für dieses Set.

## Arbeitsablauf für Agenten

1. **Auftrag prüfen.** Lies `Auftrag.html` und die offenen Einträge in `requests.json`. Prüfe, ob die Wörter tatsächlich dasselbe Motiv bezeichnen. Ergänze bei Bedarf im Guide unter `props.ID.need` die Kriterien. Erzeuge für geänderte Vorgaben mit `breakdown Auftrag/brief.json --guide Regie.yaml --out Auftrag2 --json` ein neues Anforderungspaket, bevor du es weitergibst.
2. **Lokal suchen.** Übergebe eine oder mehrere Dateien mit `--catalog`. Jeder Eintrag hat eine eindeutige ID, die Modellpfade sind relativ zum jeweiligen Katalog. Das Studio liest nur Kandidaten mit passender Funktion, wörtlicher Bezeichnung oder passender Auftrags-ID. Verwende für einen bereits bekannten Lieferanten auch dessen eigene Antwortdatei.
3. **Lücken weitergeben.** Ein externer Dienst oder ein anderer Agent braucht nur den betroffenen Eintrag in `requests.json`. Der Auftrag enthält Maße, Qualitätsstufe, Objekt-ID, Bildrollen, benötigte Texturen und den Schlüssel `request`. Prüfe den Inhalt vor der Weitergabe. Das Studio verschickt ihn nicht selbst. Eine Antwort ist ein normaler Katalog mit lokalen Dateien oder direkt abrufbaren, fest gepinnten Modellen. `schema model-catalog --json` beschreibt das Format. Für eine Einzelantwort kann der Lieferant den exakten `request`-Wert statt Suchbegriffen verwenden. Ein solcher Treffer gilt nur für diese Anfrage.
4. **Entscheidung lesen.** `ok` bestätigt den Lauf. `ready` berücksichtigt fehlende Modelle und offene Aufstellungen. Bei `ready: false` zeigen `selection.json` und `Auftrag.html` die konkreten Ablehnungsgründe. `requests.json` enthält nur den Restbedarf. Du kannst direkt mit dem neuen `breakdown.json` und weiteren Katalogen fortfahren. Bei einem Gleichstand nutze nach Sichtung `props.ID.need.prefer` für die Kandidaten-ID. Alle Prüfungen gelten weiter.
5. **Übernehmen.** Halte den gesamten Ergebnisordner zusammen. `catalog.yaml` enthält lokale Pfade und Prüfsummen der beschafften Modelle. Mit `design` prüfst du Aufstellung und Kameras, danach `staged`, `review` und die Ansichten. Andere Kamerapositionen bleiben möglich. Für eine neue Modellauswahl gehe auf den ursprünglichen unbesetzten Auftrag zurück.

## Anforderungen und Angebot

Beispiel für einen Eintrag in der Regie ohne gebundenes Modell.

```yaml
props:
  modelllaterne:
    words: [Modelllaterne, miniature street light]
    on: table
    need:
      function: street-light
      size_m: {height: 0.26, width: 0.155}
      tolerance: 0.06
      maps: [base, normal, mr]
      min_texture_px: 1024
      max_triangles: 30000
```

Beispiel für einen separaten lokalen Katalog. Die Dateien, Herkunft und Freigabe müssen zum eigenen Projekt passen.

```yaml
version: 1
models:
  lantern-2017:
    file: Lantern.glb
    words: [street lantern]
    functions: [street-light]
    detail: hero
    unit: cm
    pivot: foot
    up: "+y"
    front: "+z"
    source: https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/Lantern
    terms: CC0-1.0
    credit: "Lantern · Microsoft, sbtron (2017)"
    origin: supplied
    rights: licensed
```

- **Funktion und Detailgrad.** Gibt der Auftrag eine `function` vor, muss der Katalog sie führen. Ohne Funktionsvorgabe werden vollständige normalisierte Wortgruppen verglichen. Eine gezielte Antwort mit `request` bindet direkt an die Anfrage. Die minimale Detailstufe folgt aus `background`, `main` oder `hero` der Einstellungen. `need.detail` kann sie ändern. Die Stufe ist eine Lieferantenangabe. Die optische Beurteilung anhand des Bildes bleibt beim Agenten.
- **Größe.** `size_m` enthält beliebige bekannte Achsen aus `width`, `height`, `depth`. Die relative Abweichung darf je Achse höchstens `tolerance` betragen, standardmäßig 0,10. Die Werte filtern. Für ein bewusstes Skalieren am GLB nutze `unit` mit `m`, `cm`, `mm`, `in` oder `ft` und optional den einheitlichen Faktor `scale`. Alternativ ist eine einzelne bekannte Bildmessung möglich. `.mprop` und [Baukästen](Szenenauftrag.md) verwenden ihre konstruierten Maße in Metern.
- **Achsen und Auflage.** `up` und `front` sind unterschiedliche vorzeichenbehaftete Quellachsen. Meridian dreht Positionen und Normalen nach +Y oben und +Z vorn. `pivot: foot` verwendet die Mitte der Aufstandsfläche im untersten Tausendstel der Höhe. `base` nimmt die Mitte der gesamten Ausdehnung auf Bodenniveau. `center` und `authored` sind für bewusst fixierte Modelle geeignet. Die Kamera berücksichtigt den Abstand von Objektmitte und Auflagepunkt. Ein explizites `bias` oder ein benannter Anker hat Vorrang.
- **Materialien.** Bei GLB prüft Meridian eingebettete, tatsächlich belegte Materialkarten, UVs und das unterstützte Format. `base` ist die Grundfarbe, `mr` Metallic/Roughness, `normal` die Normalenkarte, `ao` die Umgebungsverdeckung und `hot` die Emission. `min_texture_px` verlangt je angeforderter Kartenart mindestens eine verwendete Textur mit dieser kurzen Kante. Ohne Kartenliste gilt der Wert für die Grundfarbe. Ein implizites Ersatzmaterial scheidet für `hero` aus. Bei prozeduralen Materialien verwende geeignete geometrische Kriterien.
- **Auswahl.** Ein passendes lokales Modell hat Vorrang vor einem Download. Innerhalb einer Gruppe zählen zuerst konkrete Antworten oder passende Bezeichnungen, dann die kleinste maximale Maßabweichung, die zur Aufgabe passende Detailstufe und schließlich weniger Dreiecke. Gleichwertige Kandidaten bleiben offen.
- **Herkunft.** Benötigt werden `origin`, `credit`, `source`, `terms` und eine dokumentierte Freigabe über `rights`. Für `project` muss der Lieferant `origin: supplied` und die passende `project`-ID angeben. Verwende dafür eine eindeutige ID beim ersten Import. Bei generierten Modellen gehören auch `model` und `prompt` dazu. Die Prüfung kontrolliert die Angaben. Ob die Rechte im Einzelfall ausreichen, muss der Lieferant oder Projektverantwortliche bestätigen.
- **Abruf.** Eine lokale Datei hat Vorrang. `download` ist ausschließlich für direkte HTTPS-Links auf GLB oder MProp mit erwarteter SHA-256 vorgesehen. Prüfe Katalog und Host vor `--fetch-from`. Keine Weiterleitungen, Passwörter, URL-Parameter oder Anbieter-Skripte. Pro Aufruf sind bis zu 16 Dateien, 256 MiB je Datei und 512 MiB insgesamt möglich. Rezeptdateien bleiben lokal. Bei einem lokalen Rezept bezieht sich eine angegebene Prüfsumme auf das gebaute MProp. Nur ausgewählte Modelle gelangen ins Set.

Die Auswahl ist in `breakdown.json` festgehalten. `guide.yaml` und `assets/references` enthalten die zum erneuten Bauen notwendigen Daten. Der Entwurf bewahrt Quellenangaben, importierte Maße und Prüfsummen in `design.json` und im Referenzregister. Bei abweichenden Bytes, Achsen oder Freigabedaten stoppt der erneute Aufbau aus dem beschafften Auftrag.
