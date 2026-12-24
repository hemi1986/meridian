---
name: studio-world
description: "Use for a new scene or a layout change in Meridian Studio. Lege Weltachsen, metrische Maße, Setgrenzen, bewegliche Teile, Anschlüsse und Kontinuität als deklaratives Objektmodell fest."
---

# Meridian · Szenenbau

<!--STUDIO_ROOT-->

## Räume und Flure

Nutze für [Raumausstattung](../../../docs/Ausstattung.md) zuerst `dressing` in der Regie. Prüfe nach `design` die Einträge `dressing.placements` und `dressing.omitted_no_space` in `design.json` und die Sicht aus beiden Richtungen. Gib zusammen mit den Referenzen den Verwendungszweck an. Bei einer Sonderwelt kannst du die Ergänzungen mit `omit` eingrenzen oder mit `dressing: false` ausschalten. Verwende `--set-from` für denselben Aufbau in einem neuen Schnitt.

Vergleiche bei einer gemeinsamen Tür die Ansichten „durch die Tür“ und „Gegenblick zur Tür“. Bei mehreren Türen gib `shots.ID.target: hall:NAME` und den Winkel ausdrücklich an. Berichte, was automatisch erkannt wurde und welche Annahmen du selbst ergänzt hast.

Nutze bei einem unbekannten Innenraum [Grundriss](../../../docs/Grundriss.md), `schema floorplan --json` und `describe room.plan@1 --json`. Lege eine Übersicht, einen Gegenblick und bei Bedarf ein Detail der Fensterlaibung als lokale Studien beim Auftrag ab. Halte mindestens ein verlässliches Maß und die Blickrichtung jeder Aufnahme fest. Wenn Maße fehlen, markiere die Schätzung. `architecture: plan` fordert einen Vorschlag aus dem Storyboard an.

Kontrolliere `architecture.connections` und `service_offsets` im Szenenauftrag. Setze `main` an den Ursprung. Einmal pro gemeinsamer Wandöffnung genügt. Die Wandachsen beider Räume müssen übereinstimmen. Verwende `hall:ID` für eine Raum-, Öffnungs- oder Installationsaufnahme. Für den Gegenblick die Kamera wechseln und die Raumachsen beibehalten. Prüfe Torbreite, Lichteinfall, Türflügel und Fußweg aus beiden Richtungen. Auto-Platzierung belegt den Hauptraum. Für Nebenräume nutze `objects.ID.pos`.

Prüfe bei [montierten Modellen](../../../docs/Bauteile.md) den tatsächlichen Ursprung. Beim abgehängten Modell liegt er an der Decke. Für eine umgekippte Requisite setzt `rest_on: back` im Bauplan die Rückseite nach unten und den tiefsten Punkt auf y = 0. Die Außenmaße gelten in dieser Lage. Ziele für eine waagerechte Kamera auf die Objekt-ID. Ein Ziel wie `rollwagen:hub` übernimmt auch die gedrehte Ankerachse.

Entwirf eine zusammenhängende Welt im Studio-Stamm. Nutze `docs/Ablauf.md`, `docs/Vertraege.md` und `.\studio.cmd schema story --json`. Starte von einer leeren Datei, wenn das Motiv von den vorhandenen Beispielen abweicht.

Nutze beim [Szenenauftrag](../../../docs/Szenenauftrag.md) für jedes Pflichtobjekt eine dauerhafte ID aus `breakdown.json`. Prüfe Raummaße und ihre Herkunft, Vordergrund, Hintergrund, Zahl der Exemplare und Kontaktflächen. `support` bezeichnet eine Auflage. Eine Wandmontage mit offener Höhe braucht eine feste Weltposition in `objects.ID.pos`. Unterscheide von Meridian ergänzte Ausstattung von tatsächlich im Bild verlangten Gegenständen. Behalte das gemeinsame Set über alle Blickwinkel.

Für die [Selbstkontrolle](../../../docs/Selbstkontrolle.md) dokumentiere bekannte Sollmaße in Metern mit Toleranz und ausdrücklich gewünschte Auflagen unabhängig vom Entwurf. Prüfe Lücken, Einsinken und gemeldete Dreieckspaare. Unterscheide reale Durchdringung, gewollten Kontakt und fehlende Referenzmaße. Freie Weltpositionen brauchen bei gefordertem Bodenkontakt `on: floor` im Prüfplan.

## Raum und Kontinuität

- Bestimme aus einer belastbaren Größenangabe mindestens ein Referenzmaß. Notiere Schätzungen getrennt. Nutze Meter, Sekunden, Grad, eine rechtshändige Welt mit +Y nach oben und +Z zur Vorderseite. Lokale Transformationen folgen X, Y, Z. Eine Drehung um +Z bewegt +X nach +Y.
- Bestimme Vorder-, Mittel- und Hintergrund sowie mindestens einen freien Weg für die Kamera. Plane Randansichten, reflektierte Rückseiten und den Platz für Bewegungen ein. Verwende getrennte Maßstäbe nur dort, wo sie ausdrücklich angegeben sind, etwa Kilometer im Planetenmodell.
- Gib jedem wiederkehrenden Objekt eine stabile ID. Nutze `attach: eltern-ID:anker`, lokale `pos` und `rot` statt kopierter Weltkoordinaten. Frage die vorhandenen Anker mit `describe` ab. Fixiere einen Objekt-Seed, wenn Varianten beim Umbenennen erhalten bleiben müssen. Ein Objekt mit beweglichem Vorfahren bleibt beweglich.
- Mache den Objektzustand über Schnittgrenzen hinweg eindeutig. Bei einem wiederverwendeten Set wechselt die Kamera. Für einen echten Ortswechsel eignen sich getrennte Projekte und einzelne Clips.
- Bei [`--set-from`](../../../docs/Nachdreh.md) erbt das neue Storyboard den geprüften Ort. Mach die Einrichtung und Bemaßung im ersten Entwurf. Die Folgeszene erlaubt neue Kameraaufträge und Bildmarken. Gib neue Kamerastudien mit `--images` und Herkunftsangaben ausdrücklich an. Kontrolliere, ob die bisherige Detailstufe eine engere Kamera erlaubt.

Für einen ersten [Rohbau aus Bildmarken](../../../docs/Rohbau.md) nutze `schema blockout`. Nimm bei verdeckten Füßen eine begründete Ebene oder eine Senkrechte an. Prüfe `plane_m_per_px` und `overlaps`, dann gehe durch `Blockout.html`. Ersetze die einfachen Körper aus der Probeszene unter Erhalt der belegten Maße und der freien Wege. Prüfe alle neu erschlossenen Ansichten.

## Viele Bauteile platzieren

Lies `docs/Baugruppen.md` und `fixtures/console.yaml` für wiederverwendbare Teile. Nutze `schema assembly` für die Angaben einer Szene und `schema prefabs` für eine Bibliothek im Projekt. Ein Objekt mit eigener Bedeutung bekommt einen Namen und eigene Anschlusskoordinaten. Wiederholte Untergruppen wie Sitzreihen, Fensterrahmen oder Verschraubungen brauchen einen lokalen Ursprung und feste IDs je Teil. `grid` und `ring` nutzen die XY-Ebene, `scatter` die XZ-Ebene. Lege für Streuung einen Radius um das gesamte Teil und gesperrte Rechtecke an. Prüfe Kontakt und Durchdringungen zwischen Gruppen im Bild.

Erhalte die IDs der Anordnungen über alle Schnitte. Ziele bei Nahaufnahmen auf den sichtbaren Teil wie `plugs-004-base`. `compile` gibt die aufgelösten Namen aus. `freeze` schreibt einen getrennten, unabhängigen Stand. Belasse die editierbaren Baugruppen und ihre Bibliothek im Quellprojekt.

## Auf Möbeln und in Regalen

Lies für räumliche Angaben [Licht und Anordnung](../../../docs/Anordnung.md). Verwende pro Objekt entweder `lit_by: lamp` oder `beside: ledger` mit einer der Seiten `left`, `right`, `front` oder `back`. Richte Möbel im [Lesesaal](../../../docs/Lesesaal.md) in Bodenachsen aus. Ein gedrehter Tisch hat auf seiner Oberseite eigene Achsen. Eine Textvorgabe kann bei mehreren Lampen oder festen Mittelpunkten ausfallen. Kontrolliere `analysis.placement_cues`, `prop_lighting`, `prop_neighbours` und `analysis.review`. Nutze `auto_relations: false` für einen getrennten Versuch mit denselben Gegenständen. Verändere dafür keine gemessenen Positionen.

Bei einer Anordnung aus Fotos nutze [Bildpositionen](../../../docs/Bildpositionen.md). Die vier Messpunkte müssen dasselbe Rechteck auf der Auflage markieren. Bei `layout.match_top: true` übernimmt der Generator die Maße der ganzen Tischplatte oder des Kommodendeckels. Markiere bei kleineren Bezugsflächen die Lage mit `origin_m` und `yaw_deg`. Nutze stabile IDs unter `pin` und `verify`. Führe `design` vollständig aus. Prüfe `objects.<ID>.placement.checks`, `placement.staged` und `stage.json`. Lasse die belegte Fläche und die Sicht aus beiden Formaten prüfen. Bei Konflikten prüfe zuerst Bildpunkte, Maßstab, lokale Achsen und Modellgröße.

Verwende `surfaces` im `venue` für eine horizontale Fläche an einem Objekt oder Anker. Arbeite lokal in Metern. `origin` liegt in der Mitte der tragenden Oberseite, `size` ist Breite und Tiefe, `height` die freie Höhe bis zum nächsten Fach. Plane `gap` und `keep_clear` für Kanten, Aufsteller und Träger. Wähle `zone` und `count` je Artikelgruppe. Ein fester Seed erhält die Anordnung. `fixtures/laststop/lark.yaml` zeigt drei Regalfächer und eine Arbeitsplatte.

Prüfe in `stage.json` unter `sets.<Name>.surfaces` die erzeugten IDs und tatsächlichen Grenzen. Bei fehlendem Kontakt kontrolliere zuerst die normale Richtung des Ankers und die Höhe des Bodens. Bei Platzmangel prüfe Hindernisse, Aufstellfläche und Anzahl. Die Stützproben und die Prüfung auf Überschneidungen bleiben Näherungen. Schau auch durch die Rückseite und in den Spiegel. Aufgedruckte Etiketten, seitliche Fugen und Böden sollen aus der jeweiligen Kamera räumlich stimmen.

## Bau und Abnahme

Nutze die [CPU-Vorschau](../../../docs/Weltenbau.md#grenzen-der-vorschau) für Position und Bildausschnitt. Eine kleine Leuchtfläche wird schon beim Entwurf gezielt abgetastet. Überprüfe vor einer Materialänderung einen verdächtigen Lichtfleck mit `frame` am selben Bild und in derselben Kamera. Eine besonders helle Stelle in der Modellansicht allein belegt keinen Fehler im Film.

Eine [3D-Probe](../../../docs/Setbesuch.md) lässt dich den Gegenblick frei untersuchen. `tour` erzeugt HTML mit allen starren Dreiecken. Verwende die Kamera und Messfunktion als räumliche Kontrolle. Licht, Wetter und Oberflächen prüfst du separat im Filmrenderer.

```powershell
.\studio.cmd catalog --json
.\studio.cmd describe station.terminal@1 --json
.\studio.cmd validate projects\orbital --json
.\studio.cmd compile projects\orbital --json
.\studio.cmd inspect projects\orbital --frame 288 --json
.\studio.cmd check projects\orbital --json
```

`compile` liefert die lokalen Geometriegrenzen je Objekt, Dreiecke, Materialien und die aufgelöste Szene. Prüfe die Weltmatrizen über `inspect`. Vergleiche Achsen, Abmessungen, Auflagepunkte und Abstände. Fehlende Anker und Zyklen sind Eingabefehler. Korrigiere sie in der Quelldatei. Prüfe Durchdringungen und frei schwebende Gegenstände zusätzlich im Bild. Die durchgehende Kollisionsprüfung der Greifer deckt nur den eingebauten Andockmechanismus ab.

Gib an die Kamera die Objekt-IDs, Zielanker, ungefähren Motivradien, freie Richtungen und Aktionsfenster weiter.

## Vom Raum zum Gegenstand

Lies bei einer Nahaufnahme am Tisch [Die Kamera am Tisch](../../../docs/Nahaufnahmen.md). Benenne das Hauptmotiv und bei Gefäßen den Inhalt in der betreffenden Storyboardzeile. Nutze bei mehreren Gegenständen `shots.<ID>.target`. Prüfe `analysis.close_detail_shots`, `analysis.drinks`, den endgültigen Inhalt unter `objects.<ID>.params` und die Auflagen nach dem Bau. Behandle `conflicting_drinks` als offene Anschlussfrage. Eine andere Füllung in derselben Tasse erfordert einen bewussten Wechsel im Dreh. Mache eine Filmprobe unter seitlichem Licht und kontrolliere das Set am Anfang und Ende der Fahrt.

## Tatami und Lehmwände

Bei einer Fahrt in ein verlassenes Bergdorf prüfe, ob die Vorlage im Haus Tatami, Einfassungen aus Stoff oder ein freiliegendes Bambusgeflecht zeigt. Liefere dem Studio eine Ansicht vom Eingang und nach Möglichkeit eine schräge Aufnahme der Schadstelle. Dokumentiere angenommene Maße getrennt von beobachteten Verhältnissen. In `valley` setzt `design` für passende Raumbegriffe `house.params.washitsu`. [Die Kamera im Haus](../../../docs/Weltenbau.md#die-kamera-im-haus) beschreibt die Einstellung. Prüfe Bodenfugen, Möbelkontakt und Verdeckungen über die ganze Fahrt. Behalte dafür die ursprüngliche Kamera auch im Hochformat bei. Prüfe bei Möbeln auf Matten die `joints` in `stage.json`. Eine Auflage über einer Fuge erfordert beidseitige Unterstützung. Kontrolliere schmale Füße im Detail.

## Seeufer

Für ein offenes Gewässer mit Steg und Wald verwende `setting: shore`. Lies [See und Ufer](../../../docs/See.md). Liefere `lake` und `ridge` mit demselben Ursprung, `pier` und `gate` auf der Ruhehöhe. Die Länge des Anlegers verläuft vom seeseitigen Ende in lokaler +Z-Richtung. Stelle Gegenstände mit `on: pier` auf die Bohlen. Prüfe mindestens eine Totale und einen Blick knapp über der Wasserlinie. Bei einem stehenden Gewässer gehört der Wellengang zu `objects.lake.params.chop`. Verwende für einen abwärts fließenden Bach das Bergtal.

Für eine Nahaufnahme am nassen Hanfseil prüfe `objects.pier.params.hitch` und `pier:tie`. [Ein Knoten in der Nahaufnahme](../../../docs/See.md#ein-knoten-in-der-nahaufnahme) zeigt, wie die Kreuzung, das lose Ende und die Materialvorgabe zusammengehören. Prüfe bei einem Variantenvergleich, ob du den Ort der Kamera über `--lock-mounts` festhalten willst.

Prüfe für Nahaufnahmen `analysis.fibre_detail_shots` und den endgültigen Wert von `objects.pier.params.fibre_detail`. Bewerte die Mehrkosten im Vergleich mit `hitch: true` und `fibre_detail: false` am gleichen Bild. Erhalte innerhalb eines Sets eine einzige Geometrie auch beim Wechsel der Kamera.

Trenne [Bildplatzierung](../../../docs/Bildaufteilung.md) und Anordnung der Möbel. Verwende für die Bildposition `shots.<id>.screen.at` und optional `to` oder pro Foto eine Markierung unter `observations[].screens`. Die Richtung gilt pro Take. Prüfe `analysis.composition_cues` und das tatsächlich gewählte Ziel. Nutze bei `conflicting_composition` oder `composition_subject` eine ausdrückliche Zuordnung von Ziel und Bildpunkt. Mit `auto_composition: false` bleibt die Auswertung von Textpositionen aus. Eine andere Bildposition allein ist kein Grund, den Raum neu auszustatten.

Nutze für die [Motivgröße](../../../docs/Bildgroesse.md) im Bild eine sichtbare Strecke zwischen zwei Ankern am vorhandenen Modell. Lass die in Metern festgelegte Welt unverändert. Prüfe im Bericht die ausgewählte Strecke und die Signatur des Sets. Zum Schutz der Strecke in jedem Bild der Fahrt füge beide Messpunkte zu `must_see` hinzu.
