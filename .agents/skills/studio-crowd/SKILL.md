---
name: studio-crowd
description: "Use for placing walking extras, queues, waiting people and small conversation groups in Meridian. Erzeugt bewegte Statisten über set.crowd@1. Eine angelieferte Darbietung oder eine bestimmte Person übernimmt studio-actor oder studio-plate."
---

# Meridian · Publikum inszenieren

<!--STUDIO_ROOT-->

Lies den engsten Bildausschnitt im Storyboard. Soll die Handlung an der Haltung, dem Weg oder der Verteilung der Menschen zu erkennen sein, verwende `set.crowd@1`. Für ein wiedererkennbares Gesicht, Lippensynchronität oder den Griff nach einer Türklinke wähle den passenden [Figurenweg](../../../docs/Figuren.md).

## Von der Vorlage zum Set

1. Bestimme Bodenhöhe, Laufrichtung, freie Breite und den Bereich, den die Kamera lesen muss. Eine Übersicht liefert Maßstab und Dichte. Details zu Jacken, Hüten und Gepäck kommen aus einer Kostümreferenz oder aus der Regie.
2. Trenne Verkehrsrichtungen und Gesprächsgruppen. Lege pro Bahn ein Objekt mit fester ID und festem Seed an. Der Ursprung liegt in der ersten Reihe, weitere Reihen folgen entlang `−Z`. Die Personen gehen nach `+Z`. Drehe mit `rot: [0, 90, 0]` für Bewegung nach `+X`. Plane den Weg bis zum letzten Bild aller Einstellungen. Ein Schnitt setzt die Bewegung fort.
3. Verwende `formation: circle` für Gespräche, `rows` mit `columns` für nebeneinander Gehende und `queue` für eine Schlange. Nutze `speed_m_s` für durchgehendes Gehen oder `advances` für zeitversetztes Nachrücken. In [Matinee](../../../fixtures/crowd/studio/scene.yaml) findest du alle drei Fälle. Für eine Einzelperson genügt ein Objekt ohne `count`.
4. Übernimm [Kostüm und Timing](../../../docs/Publikum.md) über `cast`, `wardrobe` und `palette`. Halte den Seed eines ausgewählten Gastes und seine Kostümwerte für weitere Sets fest. Ein Schirm braucht zusätzlichen Raum auf Kopfhöhe.

Für den Einzelweg eines Gastes mit mehreren Stopps verwende `count: 1` und `walks`. Jeder Eintrag gibt `frame`, `duration`, `to: [x, z]` und `yaw_deg` im lokalen System an. Verschiebe beim Nachrücken die Startzeit der folgenden Gäste. Die genaue [Übergabe einer Requisite](../../../docs/Besetzung.md#eine-requisite-übergeben) erfordert ein passendes GLB-Skelett.

## Kurze Abnahme

Eine wiederkehrende Rolle kann mit [studio-actor](../studio-actor/SKILL.md) und [cast](../../../docs/Besetzung.md) den Platz `schlange:1` übernehmen. Der Index zählt ab null. Wähle die Person über `inspect`. Behalte `reserved` bei, damit dort keine zweite Figur steht. Überprüfe die neue Besetzung unter `actors` und die verbleibenden Personen unter `crowds`.

```powershell
python studio.py describe set.crowd@1 --json
python studio.py plan fixtures/crowd --timing --json
python studio.py inspect fixtures/crowd --frame 30 --json
```

Prüfe Exitcode und `ok`. Vergleiche `crowds.<id>` am Einsatz und am Ende. `local_m` und `look` beziehen sich auf das Gruppenobjekt. Prüfe Boden, Gegenverkehr und den engsten Durchgang an der bewegten Silhouette. Meridian hält die Standfüße lokal fest. Laufwege um Wände, andere Gruppen oder Fahrzeuge plant die Regie. Korrigiere zuerst Spur, Abstand oder Tempo. Begutachte den Zustandswechsel in der Kamera mit `studio-render` und `studio-review`.
