---
name: studio-assets
description: "Use to select a versioned Meridian asset, import a rigid GLB with PBR materials, set its pivot and scale or find missing asset capabilities. Prüft Dateibindung, Lizenz, Texturen und Anschlussmaße."
---

# Meridian · 3D-Bibliothek

<!--STUDIO_ROOT-->

Arbeite im Studio-Stamm. Inventar und Parameter kommen aus dem installierten Katalog.

```powershell
.\studio.cmd catalog --json
.\studio.cmd describe ship.cargo@1 --json
.\studio.cmd describe library.glb@1 --json
.\studio.cmd study .\eingang\gehause.glb --json
```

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

`origin: base` versetzt die Mitte der Unterseite auf den Ursprung. `center` verwendet die Mitte der umschließenden Box. `authored` bewahrt den exportierten Bezugspunkt. Prüfe nach `compile` die lokalen Maße und nach `inspect` die Weltlage. Vergleiche Vorder- und Rückseite, Lesbarkeit, Glanz und Kontakt mit der Auflage. Bei fehlender Funktion verwende `studio-generator`. Halte Dateihash und Maßannahmen fest.
