---
name: studio-character-reference
description: "Use for a character turntable, 360-degree reference video or multi-view capture intended for a rigged 3D figure. Prüft Abdeckung, Pose, Haar, Kleidung und Lücken. Beschreibt die Trennung von Sichtung, Rekonstruktion und Rigging."
---

# Meridian · Figurenreferenz

<!--STUDIO_ROOT-->

Bewerte die Eignung eines Drehvideos für eine bewegliche Figur. Unterscheide eine sichtbare Eigenbewegung des Körpers von einer echten Änderung des Blickwinkels. Melde nur tatsächlich beobachtete Merkmale.

```powershell
.\studio.cmd study .\eingang\turntable.mp4 --count 12 --columns 4 --cycle --out .work\turntable.jpg --json
```

## Prüfe die Aufnahmen

1. Öffne das Kontaktblatt und bei Bedarf kurze Teilfenster. Markiere tatsächlich sichtbare Vorderseite, linkes und rechtes Profil, Rücken und beide Dreiviertelansichten mit Zeiten. Gleiche Anfang und Ende ab. Prüfe, ob Logos, Stoffnähte, Gesichtsform, Hände und Haaransatz stabil bleiben.
2. Erfasse Bildgrenzen und Verdeckungen pro Körperzone. Trenne Schulter, Ellbogen, Hände, Becken, Knie, Schuhe, Haar und lose Kleidung. Schätze fehlende Körperteile ausdrücklich als zu ergänzende Bereiche ein. Ein transparentes Bild erleichtert die Maske. Es ergänzt keine verdeckte Geometrie.
3. Empfehle für eine neue Aufnahme eine ruhige A-Pose mit leicht abstehenden Armen, offenen Fingern, getrennten Füßen, neutralem Gesicht und konstanter, weicher Beleuchtung. Kopf und Schuhe bleiben mit Rand im Bild. Halte Brennweite, Abstand und Höhe konstant. Ergänze einen erhöhten und tieferen Durchgang sowie eigene Detailansichten für Gesicht, Hände und Haare.
4. Verwende den örtlichen Clip bei Bedarf über `studio-references` als `geometry` oder `continuity`. Bewahre die Originaldatei lokal. Dokumentiere welche Merkmale als Identität erhalten bleiben und welche neu gestaltet werden dürfen.

## Übergabe an eine Rekonstruktion

Lege getrennte Referenzgruppen für Aufbau und unabhängige Kontrolle an. Fordere zu jedem Prüfzeitpunkt PNG-Masken oder Alphabilder, Angaben zu Kamera und Beschnitt und gegebenenfalls beschriftete Merkmale mit Pixelkoordinaten an. Dokumentiere, welche Bilder der Modelllieferant gesehen hat. Übergib nach dem Import einen [Formvergleich](../../../docs/Formvergleich.md) mit `purpose: fit` und `purpose: holdout`. Prüfe die Anzahl verschiedener Kontrollquellen. Verschiebe Ansichten nach einer Korrektur aus der Kontrollgruppe in die Aufbaugruppe.

Eine produktionsfähige Figur braucht konsistente Ansichten, Segmentierung, Kamera- oder Posenschätzung, eine gemeinsame neutrale Form, retopologisierte Gelenkbereiche, beleuchtungsarme Texturen, Skelett, Gewichte und je nach Aufgabe Mimik sowie Haar- und Stoffbewegung. Prüfe nach dem Rigging Schulterrotation, Kniebeuge, Handgriff, Gehzyklus und eine neue Kamerahöhe. Vergleiche Silhouette und Gelenkverformung mit den Vorlagen.

Meridian rekonstruiert aus der Aufnahme kein neues Rig. Prüfe als Nächstes das Ziel der Einstellung.

- Für eine exakt vorgegebene Darbietung mit begrenzter Kamera wähle `studio-plate`. Bestelle die tatsächliche Bewegung, Freistellung und gegebenenfalls eine abgestimmte Tiefenfolge beim externen Lieferanten.
- Für andere Posen und frei wählbare Ansichten wähle `studio-actor`. Prüfe das angelieferte Modell auf Skelett, Clips, Gewichte und die gewünschten Gesichtsformen.
- Wenn ausschließlich eine Referenz vorliegt, liefere das Kontaktblatt, beobachtete Ansichten und Lücken sowie eine konkrete Materialanforderung für den nächsten Schritt. Die Einzelheiten stehen in `docs/Figuren.md`.
