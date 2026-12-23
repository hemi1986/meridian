---
name: studio-references
description: "Use when planning, collecting, generating, inspecting or registering reference images and clips for a Meridian scene. Behandelt Realaufnahmen, lokale und Cloudmodelle, Nutzungsrechte, Zeitfenster und den Unterschied zwischen Studie und Renderdaten."
---

# Meridian · Referenzen

<!--STUDIO_ROOT-->

Beim [Szenenauftrag](../../../docs/Szenenauftrag.md) kannst du die Bilder beim ersten `breakdown` mit `--images` und `--credits` übergeben. Wähle pro Hauptmotiv eine klare Gesamtansicht, wenn möglich eine zweite Perspektive und ein Maß. Verknüpfe vorhandene Beobachtungen über die Objekt-ID der Regie. Verwende im nächsten Schritt das bereits gespeicherte `brief.json`. Die inhaltliche Zuordnung von Bild und Motiv übernimmt der Agent.

Bei der [Modellbeschaffung](../../../docs/Modellbeschaffung.md) erhält ein Lieferant den betroffenen Eintrag aus `requests.json`. Prüfe vor einer Weitergabe die enthaltenen Hinweise. Angebote benennen Quelle, Urheber, Bedingungen und Freigabe. Bei generierten Modellen gehören auch Modellbezeichnung und Prompt dazu. Markiere ungeklärte Rechte und behalte den Suchauftrag offen. Die Auswahl referenziert die konkrete Datei über SHA-256.

Bei `design` dürfen externe Agenten Beobachtungen gemäß `schema design --json` liefern. Rechtecke und Messstrecken beziehen sich auf das aufrecht angezeigte Bild. Nenne die genaue Datei oder ihre Studien-ID, ihre Rolle und die Annahme für den Maßstab. Prüfe in `Design.html` die markierte Fläche und den verwendeten Farbwert. [Anleitung und Beispiel](../../../docs/Weltenbau.md).

Lies `docs/Referenzen.md` im Studio-Stamm für Aufnahmepläne, Beispielprompts, Quellenangaben und die Aufteilung von realen und erzeugten Studien.

Bei geradliniger Architektur ohne Modell nutze [blockout](../../../docs/Rohbau.md). Bevorzuge einen vollständigen, schrägen Blick auf zwei Fassaden mit sichtbaren Fußpunkten. Markiere pro horizontaler Raumrichtung mehrere lange parallele Kanten. Miss eine eindeutige Senkrechte im Bild. Unterscheide `measured` und `assumed`. Behalte mehrere voneinander unabhängige Bildpunkte für `checks` zurück. Ein Stilfoto ohne eine plausible Geometrie bleibt eine Stilvorlage.

Wenn eine Vorlagenperspektive erhalten bleiben soll, sammle das vollständige, möglichst unverzerrte Einzelbild. Halte den Bezug einzelner Punkte zu feststehenden Teilen im Set fest. Bewahre Bildmaße, Beschnitt und bekannten vertikalen Bildwinkel. Der Skill `studio-camera` erklärt die Prüfung mit `camera-fit`. Bei rein stilistischen Vorlagen genügt eine begründete freie Kamera.

## Getaktetes Storyboard mit lokalen Bildern

Verwende `brief`, wenn die Schnittzeiten feststehen. Überführe frei formulierte Zeiten bei Bedarf in eine separate UTF-8-Kopie mit einer Markdown-Tabelle. Zwei Spalten tragen die Zeitspanne und das Bild. Beginne bei 0, schließe die Abschnitte lückenlos an und verwende die vereinbarte Bildrate. Beispiel für eine Zeile ist `| 0–2,5 | Die Hallentür schließt. |`.

```powershell
.\studio.cmd schema credit --json
.\studio.cmd brief eingang\Storyboard.md --images eingang\Bilder --credits eingang\quellen.yaml --id mein-film --fps 24 --out .work\quelle --json
```

`--credits` ist optional und ordnet jedem Dateinamen eine Studienrolle, Herkunft, Nutzung und Quellenangabe zu. Prüfe `Brief.html` und die Fotos in Originalgröße. Die Farbstatistik beschreibt das sichtbare Bild einschließlich seiner Belichtung. Nutze eine geeignete Fläche für Materialfarbe und vermesse nur bekannte Ebenen. Weise den Inhalts-IDs in `brief.json` konkrete `refs` zu. Begründe unpassende Bilder in `board.yaml` unter `omit_studies`. Bearbeite `board.yaml` und `venue.yaml`, halte die Originale und `brief.json` unverändert. Bei einem neuen Timing oder Ersatzfoto erzeuge einen neuen Eingang. Beispiele für die Zuordnung stehen in `docs/LastStop.md`.

## Lokale starre Modelle und Größen aus Fotos

Für [Modellierung nach Bildern](../../../docs/Bildmodell.md) sammle pro Hauptobjekt eine Gesamtansicht, eine andere Perspektive, ein sicheres Maß und gegebenenfalls ein Materialdetail. Lege vor dem Modellieren ein eigenes Bild als `holdout` zurück. Liefere je Ansicht das Original, Credit, eine deckungsgleiche Ganzmaske, eine Außenkontur oder ein freigestelltes PNG und die Kameradaten. Trenne unveränderliche Messpunkte für `solve` von variablen Modellankern in `points`. Dokumentiere Verdeckungen und angenommene Maße. Eine generierte Ansicht kann Proportionen ändern.

Verwende [Modellfundus](../../../docs/Modellfundus.md) für eigene starre GLB- oder MProp-Dateien in `design`. Trenne `observations[].subjects` einer Bildstudie von `props.<id>.mesh` mit eigenen Angaben zu Herkunft und Nutzungsrechten. Belege die Zuordnung zwischen Bild und Modell. Wenn du eine GLB-Größe aus dem Foto ableitest, wähle genau eine Achse und eine Referenzstrecke in vergleichbarer Tiefe. Lass `scale` weg und prüfe `measured_m`, `unscaled_m` und `size_m`. Native MProp-Dateien haben feste metrische Maße.

## Formuliere den Zweck vor der Suche

1. Schreibe pro ungelöster Frage einen erkennbaren Bildtest. Beispielhaft kann eine Halterung in der Seitenansicht frei über den Flansch laufen, das Metall im Gegenlicht feine Kratzer zeigen oder der Planet über zwei Schnitte dieselbe Lichtrichtung halten.
2. Sammle für ein Hauptobjekt nach Möglichkeit eine Totale mit Maßbezug, zwei ergänzende Winkel, ein Oberflächendetail und eine Rückseite. Nutze für Kamerafahrt und Bewegung je ein kurzes, relevantes Zeitfenster. Entscheide ausdrücklich, welche Merkmale trotz abweichender Fotos bindend bleiben.
3. Verwende selbst erstelltes oder freigegebenes Material, reale Quellen oder Ausgaben lokaler bzw. externer Bild- und Videomodelle. Halte Anbieter, Modellversion, Prompt, Seed, Seitenverhältnis und Änderungen fest, soweit bekannt. Übertrage private Vorlagen nur bei entsprechender Freigabe an externe Dienste.
4. Prüfe jede Datei mit `study` und öffne das Ergebnis. Zeitlich gleiche Abstände garantieren keine gleichen Blickwinkel. Stelle bei Videos Szenenwechsel, Verformungen und Kamerabewegungen fest. Erfasse einen unzugänglichen Link als ungeprüft.

```powershell
$p = 'projects\mein-film'
.\studio.cmd schema reference --json
.\studio.cmd study .\eingang\fahrt.mp4 --window 2 6 --count 9 --columns 3 --out .work\fahrt.jpg --json
.\studio.cmd ref-add $p .\eingang\fahrt.mp4 --role camera --origin supplied --rights study --window 2 6 --credit "Vom Auftraggeber bereitgestellte Fahrt" --use "Geschwindigkeit und Verdeckung am Schwenkpunkt vergleichen" --bind --json
.\studio.cmd references $p --json
```

`ref-add` benötigt einen vorhandenen Projektordner. Es darf vor dem ersten Entwurf laufen. Mit `--bind` speichert es die Rolle in `studio/studies.json`. Ohne diese Option füge die ausgegebene Zuordnung unter `references` in `studio/scene.yaml` ein. Verwende die ID in `refs` passender Objekte oder Shots. Ein reiner Link ist mit `--url` und ohne lokalen Pfad möglich. Er wird nie abgerufen.

`texture`, `mesh` und `plate` liefern direkt verwendbare Renderdaten. Sie brauchen eine lokale Datei mit SHA-256 und belegter Freigabe über `own`, `licensed` oder für zweckgebunden angeliefertes Material `origin: supplied` mit `rights: project`. Bei bewegten Aufnahmen lies `studio-plate`. Für animierte GLBs nutze `studio-actor`. `study` dient der visuellen Analyse. Gib Entscheidungen über Maßstab, Materialien oder Licht als konkrete Studio-Parameter weiter. Fehlende Ansichten und unsichere Maße gehören in den Übergabebericht.

## Kombinierte Studien

Wenn dasselbe Foto Längen und Farben belegen soll, verwende die Rolle `mood`. Wähle für ein einfaches Längenverhältnis zwei annähernd parallele Messstrecken in ähnlicher Tiefe. Halte den angenommenen Maßstab unter `assumption` fest. Miss Farbflächen unter vergleichbarem Licht, getrennt von Glanz und Schatten. Das [Beispiel am See](../../../docs/See.md) verwendet zwei externe Fotos, vier Farbfelder und eine Öffnungsbreite samt Messannahme.

Bei schrägen Ansichten einer ebenen Fläche nutze [Bildmaße](../../../docs/Bildmasse.md). Gib unter `observations[].planes` vier Eckpunkte im Uhrzeigersinn, reale Breite und Höhe, `basis` und `assumption` an. Halte eine bekannte Strecke als unabhängige Kontrolle zurück. Führe `measure FOTO --guide Regie.yaml --out Messung.html --json` vor `design` aus. Vergleiche die Linien im Foto und in der Entzerrung. Prüfe `ok`, `checks`, `shift_m` und `extrapolated`. Setze die Toleranzen nach dem Motiv. Die Begutachtung einer extern erzeugten Vorlage umfasst auch ihre perspektivische Konsistenz. Bei unsicherer Tiefe liefere eine zweite Studie. `--out` enthält eine Bildkopie. Beachte die Rechte und verwende bei Bedarf `--credits`.

Wenn dieselben Gegenstände in mehreren Einstellungen am selben Platz stehen sollen, nutze [Bildpositionen](../../../docs/Bildpositionen.md). Markiere vier Ecken pro Ebene in identischer physischer Reihenfolge. Setze `layout.on` auf die ID der Auflage. Markiere je Gegenstand unter `layout.pin` die Mitte seiner waagerechten Hüllfläche im Auflageniveau. Wähle für `axis` zwei Punkte in derselben Ebene in Richtung der lokalen positiven X-Achse des Gegenstands. Beschaffe bei verdeckter Standfläche eine weitere Ansicht oder gib den Platz manuell vor. Nutze das Werkzeug **Standfläche und Drehung** in `measure` für die Koordinaten. Prüfe die Pixelempfindlichkeit. Verwende für `layout.verify` ein zurückgehaltenes Bild und begründe die Toleranzen vor der Auswertung. Eine Einzelmessung prüft keine andere Aufnahme.

Für eine [Kameravorlage](../../../docs/Bildaufteilung.md#einen-punkt-aus-einer-bildstudie-übernehmen) liefere lokale, aufrecht ausgerichtete Bilder mit Herkunft, Rechten und `role: camera`. Miss Positionen am ganzen Bild. Gib unter `observations[].screens` jeweils `shot`, genaues `target`, normiertes `point: [x, y]` sowie `format: landscape` oder `portrait` an. Bei einer Fahrt verbinde genau je eine Start- und Endmarke über `edge`. Halte den Zeitpunkt eines Videostandbilds im Quellennachweis fest. Kontrolliere die Bildmarke im Szenenbuch und wähle für eine Längenmessung eine eigene Kalibrierung. Kameravorlagen fließen nicht in die automatische Farbsuche ein.

Für die [Größe im Kamerabild](../../../docs/Bildgroesse.md) markiere zusätzlich zu `point` unter `screens[].span.points` zwei sichtbare Enden auf derselben aufrechten Vorlage. Ordne in `span.anchors` die zugehörigen Oberflächenanker zu. Dies misst eine relative Strecke im Bild. Physische Abmessungen benötigen weiterhin eine Skala. Hinterlege pro Take und Format höchstens eine Strecke. Bei Start- und Endbildern gehört sie zu dem Ende, an dem die Länge stimmen soll.

Liegt das frühere [Drehset](../../../docs/Anschluss.md) vor, miss den Punkt und optional die Strecke direkt über `shot-guide`. Bewahre die Quellkennung und `capture.json` zusammen mit der neuen `guide.yaml` auf. Benutze bei einem externen Bild die manuell gesetzten Punkte.
