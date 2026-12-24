---
name: studio-assets
description: "Select and source Meridian props using requests.json, source-props and supplier catalogs. Prüft GLB-Maße, Achsen, Modellherkunft, Materialkarten, Rechte und die Wiederverwendung des lokalen Fundus."
---

# Meridian · 3D-Bibliothek

<!--STUDIO_ROOT-->

Bei `unresolved_exterior` darfst du den Fundus schon zusammenstellen. Prüfe nach `source-props` die Einträge unter `selected` in `selection.json`. Mehrere Wörter können auf dasselbe Modell verweisen. Kläre vor dem Platzieren, ob sie ein Objekt, mehrere Exemplare oder bereits enthaltene Teile beschreiben. Die offene Außenkulisse hält `ready` auch bei vollständiger Modellauswahl auf `false`.

Arbeite im Studio-Stamm. Inventar und Parameter kommen aus dem installierten Katalog.

```powershell
.\studio.cmd catalog --json
.\studio.cmd catalog --assets rail.motor@1,rail.axle@1 --out .work/fundus --json
.\studio.cmd describe ship.cargo@1 --json
.\studio.cmd describe library.glb@1 --json
.\studio.cmd study .\eingang\gehause.glb --json
```

Wenn Maße oder Anschlüsse entscheidend sind, öffne `Katalog.html` oder lies `catalog.json` aus dem neuen Ordner. Prüfe `low_m`, `high_m` und `anchors`. Das Beispiel unter `object` braucht eine eigene ID im Set. Die getrennten Anbauteile zählen zusätzlich. Lass `--assets` für den ganzen Katalog weg. Siehe `docs/Fundus.md`.

1. Zerlege das Bild in Hauptmodell, Funktionsteile und Umgebung. Vergleiche Form, Maßstab, Anker und benötigte Freiheitsgrade mit dem Katalog. Bevorzuge einen echten Generator mit passenden Anschlüssen. Einfache Körper lassen sich als `kit.solid@1` mit Elternbeziehungen zusammensetzen.
2. Prüfe bei Fremdmodellen die Herkunft und Freigabe. Verwende für `library.glb@1` eine eigenständige GLB-2.0-Datei mit Dreiecken, binärem Puffer, aktiver Szene und eingebetteten PNG- oder JPEG-Texturen. Unterstützt sind deckende und maskierte Metall-Rauheit-Materialien mit UV0, Grundfarbe, Normalen, Okklusion und Emission. Okklusion kann UV1 verwenden. Eine starre GLB bewegt sich als Einheit.
3. Bei Skins oder Morphs nutze `library.actor@1` und `studio-actor`. Eine freigestellte Darbietung mit fester Ansicht gehört zu `studio-plate`. Löse Kompression, stufenlose Transparenz und externe Pfade vor einer Übergabe im Autorenwerkzeug auf. Behalte das Original separat. Die Grenzen stehen in `docs/Vertraege.md`.

```powershell
.\studio.cmd ref-add projects\mein-film .\eingang\gehause.glb --role mesh --origin authored --rights own --credit "Eigenes Gehäusemodell" --use "Hauptgehäuse auf die Arbeitsplatte setzen" --bind --json
```

Setze im Objekt die erhaltene ID als `params.source` und zusätzlich in `refs` ein. Beispiel aus der mitgelieferten Tonbandmaschine

```yaml
- id: package
  asset: library.glb@1
  params: {source: rc11ef59d0154, origin: authored, scale: 1}
  pos: [.39, .05426, .214]
  rot: [0, -9, 0]
  refs: [rc11ef59d0154]
```

`origin: base` versetzt die Mitte der Unterseite auf den Ursprung. `center` verwendet die Mitte der umschließenden Box. `authored` bewahrt den exportierten Bezugspunkt. Prüfe nach `compile` die lokalen Maße und nach `inspect` die Weltlage. Vergleiche Vorder- und Rückseite, Lesbarkeit, Glanz und Kontakt mit der Auflage. Halte Dateihash und Maßannahmen fest.

## Alterung starrer GLB-Modelle

Lies in `study DATEI.glb --json` die `aging_slots`. Prüfe für jede aktive Materialnummer den Namen, `surface` und `reason`. Wenn das Storyboard Schäden verlangt, ergänze vor `breakdown` die [Alterung](../../../docs/Modellbeschaffung.md#alterung-von-glb-modellen) in der Regie, etwa `glb_aging: {wear: 0.62, damage: 0.24, seed: 378}`. Für ein abweichendes Objekt ersetzt `props.ID.glb_aging` die globale Vorgabe. Trage dateispezifische `surfaces` und `protect` nur dort ein. Verwende bei einem bereits aufgebauten `library.glb@1` im Set `params.aging`.

Kontrolliere nach `source-props` die tatsächliche Dreieckszahl, Auflage und Außenmaße sowie `objects.ID.model.aging`. Die SHA-256 gilt weiterhin für das ursprüngliche GLB. Sichere für den nächsten Dreh auch die Regie. Das [Beispiel mit zwei Kartons](../../../projects/bandmaschine/Kartons.yaml) zeigt zwei Zustände derselben Quelle.

## Offene Objektaufträge beschaffen

Nutze die [Modellbeschaffung](../../../docs/Modellbeschaffung.md) und `schema model-catalog --json`. Beschreibe je fehlender Objekt-ID die erforderliche Funktion und bekannte Maße in `props.ID.need`. Ergänze nach Bedarf `maps`, `min_texture_px`, `max_triangles` und `detail`. Prüfe `requests.json` und gleiche zuerst lokale Modelle mit `source-props Auftrag/breakdown.json --catalog Katalog.yaml --out Fundus --json` ab. Mehrere Kataloge lassen sich gemeinsam durchsuchen.

Passt kein Katalogeintrag zum konkreten Vorbild, gib das Messpaket an [studio-generator](../studio-generator/SKILL.md) für [fit-prop](../../../docs/Bildmodell.md). Registriere bei Bedarf `Fitted.kit.yaml` samt Prüfsumme des gebauten `Fitted.mprop`. Bewahre Herkunft von Vorlagen, Modell und Material getrennt auf. Für freie Formen funktioniert weiterhin ein extern erstelltes GLB.

Bei Lücken kann ein Lieferant einen weiteren Katalog zum betroffenen `request` liefern. Prüfe Quelle, Rechte, Freigabe und Hash vor einem externen Abruf. Ein Download braucht pro Aufruf `--fetch-from HOST`. Der Katalog selbst erteilt keine Freigabe. Verwende für unklare Angebote die Ablehnungsgründe in `selection.json`. Prüfe bei Gleichstand die Bilder, bevor du `need.prefer` auf eine ID setzt.

Kontrolliere im Ergebnis `ready`, `needs_placement`, reale Maße, die verwendeten Materialkarten und den Auflagepunkt. Nutze bei überhängender Geometrie `pivot: foot`. Ein gelieferter Fundus lässt sich mit `--catalog Fundus/catalog.yaml` wiederverwenden. Gib den ganzen Ordner weiter, wenn die Rechte das erlauben.

Prüfe für offene IDs des [Szenenauftrag](../../../docs/Szenenauftrag.md) zuerst Funktion, Maßstab und Silhouette. Verwende bei einem passenden Modell den lokalen Fundus. Technische Formen lassen sich mit `schema kit` und `studio-generator` konstruieren. Stelle `mesh.file` relativ zur Regie auf `.kit.yaml`, `.mprop` oder `.glb` und dokumentiere die Rechte für jedes Objekt. Bei einem Rezept gehört die SHA-256 zum gebauten Modell. Für freie Formen kann der Lieferant ein starres GLB bereitstellen. Lass ungelöste IDs offen.

Für selbst konstruierte Requisiten mit Studio-Materialien und Ankern siehe `studio-generator`. Ein `.mprop` enthält Dreiecke und Anschlüsse in den ursprünglichen Modellkoordinaten. Verwende `library.prop@1` mit `params.source` und `refs`. Eine Größenkorrektur gehört in den Bau der Requisite. Mit `freeze SET --props --out ZIEL` kannst du bereits gebaute starre Teile für eine andere Installation sichern. Prüfe `props.json` auf verbleibende Spezialrezepte und halte Quelldateien und Rechtevermerke beim Projekt. Auch Studien können in der eingefrorenen Kopie enthalten sein.

Zum Katalog gehören `layby.pavement@1`, `layby.garage@1`, `layby.pickup@1` und weitere unabhängige Teile. Das Beispiel in `docs/LastStop.md` beschreibt die Montage. Vergleiche bei Rädern den angegebenen Radius mit der tatsächlichen Nabenhöhe.

## Verkehr und öffentliche Räume

Nutze `docs/Nordkai.md`, `fixtures/nordkai/hall.yaml`, `depot.yaml` und `market.yaml` als Maßbeispiele. Kopiere bei Baugruppen die verwendeten Bibliotheken unter `studio/prefabs` mit. Setze zuerst Schiene, Bahnsteigkante und Bodenhöhe fest. Gleiche Wagen, Türfarbe, Radsatzradius, Bahnsteigabstand und Montageachsen ab. Wähle bei `rail.motor@1` die Option `opening` nur zusammen mit zwei Türbauteilen. Die parametrischen Häuser sind von außen eingerichtete Fassaden. Nutze für einen Gegenschuss ins Gebäude ein ausgebautes Zimmer.

Für eine Einkaufsstraße nutze `city.shops@1` mit mindestens zwei Feldern pro Laden. Zähle geschlossene Läden und die Anker ab null. Setze `street.tree@1`, `street.planter@1` und `ground.leaves@1` auf die Bodenhöhe. Kontrolliere in beiden Kameras die Durchsicht auf Schilder und die Höhe der Äste. Der Katalog zeigt die Standardmaße, die gebaute Szene enthält die konkrete Verzweigung.

`tools/postrad.py` zeigt die deterministische Konstruktion einer eigenen Baugruppe aus versionierten Grundkörpern. `studio/prefabs/postrad.yaml` im Beispiel ist direkt ladbar. Der Agent kann so ein Detail hinzufügen, ohne die Renderpipeline oder das Ausführungsformat zu erweitern.
