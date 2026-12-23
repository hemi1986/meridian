# Bildanschluss aus einem vorhandenen Set

Im ersten Film füllt ein langer Schriftzug knapp ein Viertel des Bilds. Im nächsten Film steht an seiner Stelle ein kurzes Kürzel. Beide sollen im Schnitt gleich groß wirken, auch wenn die Kamera für den neuen Take näher heran muss.

Mit `shot-guide` nimmt ein Agent die Position und die sichtbare Länge direkt von der früheren Kamera ab. Das funktioniert, wenn das aufgelöste Meridian-Set vorhanden ist. Bei einer Bilddatei oder einem Ausschnitt aus einem Fremdvideo verwende [markierte Bildstudien](Bildgroesse.md).

## Beispiel mit zwei Storyboards

Alle folgenden Schritte laufen auf der CPU. Lege für eine Wiederholung eigene Ausgabeordner an. Die beiden Storyboards stehen unter [Bildaufteilung](../fixtures/nah/Bildaufteilung.md) und [Anschluss](../fixtures/nah/Anschluss.md).

```powershell
.\studio.cmd design fixtures/nah/Bildaufteilung.md --id kartei --out .work/alt --preview-height 360 --json
.\studio.cmd shot-guide .work/alt/shoot/sets/set --frame 71 --target dossier:label --span dossier:label_left dossier:label_right --out .work/blick --json
.\studio.cmd design fixtures/nah/Anschluss.md --id kartei --guide .work/blick/guide.yaml --out .work/neu --preview-height 360 --json
```

Prüfe bei jedem Aufruf Exitcode und `ok`. Öffne die beiden Dateien `Design.html` in den Ausgabeordnern und wähle jeweils die zweite Einstellung. Der erste Auftrag setzt „Schlüssel 17“ auf die obere Drittellinie. Im zweiten Auftrag lautet der Aufdruck „C7“ und die Fahrt dauert drei Sekunden. Die Kamera übernimmt die Bildposition und die projizierte Länge. Der Punkt an der Mitte des Schriftzugs bleibt die ganze Fahrt an derselben Stelle im Bild. Die Länge ist für das mittlere Bild festgelegt. Bei gerader Bildzahl gilt das frühere der zwei mittleren Bilder. Vergleiche hier Bild 71 mit Bild 83.

Für die Gegenprobe im zweiten Dreh verwende denselben Auftrag ohne die neue Regiedatei.

```powershell
.\studio.cmd design fixtures/nah/Anschluss.md --id kartei --out .work/frei --preview-height 360 --json
```

## Was soll gleich groß bleiben?

Beim Wechsel von einem langen Namen zu zwei Zeichen vergrößert ein Anschluss auf die Textlänge auch die Buchstaben. Im Beispiel misst „Schlüssel 17“ rund 93 mm und „C7“ rund 21 mm auf derselben Mappe. In der Nahaufnahme des Kürzels liegen die beiden Enden des Etiketts dann außerhalb des Bildes. Soll das Publikum dieselbe Mappe wiedererkennen, übertrage stattdessen den Abstand der beiden grünen Rahmenlinien.

```powershell
.\studio.cmd shot-guide .work/alt/shoot/sets/set --frame 71 --target dossier:label --span dossier:border_left dossier:border_right --out .work/rand --json
.\studio.cmd design fixtures/nah/Anschluss.md --id kartei --guide .work/rand/guide.yaml --out .work/rahmen --preview-height 360 --json
```

Diese Messpunkte gibt es bei `set.dossier@1`.

| Bildabsicht | Punkte hinter `--span` | Messung in der Welt |
| --- | --- | --- |
| Die ganze Zeile belegt gleich viel Platz | `dossier:label_left dossier:label_right` | Satzbreite des aktuellen Texts |
| Die Buchstaben wirken gleich hoch | `dossier:cap_top dossier:cap_bottom` | Nominelle Höhe der Großbuchstaben in der Mitte der Zeile |
| Der Rahmen bleibt gleich breit | `dossier:border_left dossier:border_right` | 154 mm zwischen den Seitenmitten |
| Der Rahmen bleibt gleich hoch | `dossier:border_top dossier:border_bottom` | 52 mm zwischen den Kantenmitten |

Auch bei einer senkrechten Strecke ist der Nenner die Bildbreite in Pixeln. Eine Strecke legt genau eine Länge fest. Blickwinkel, Verkürzung der anderen Achse und Bildrand können sich verändern. Einzelne Rundungen, Akzente und abgeriebene Stellen im Druck können von der nominellen Schrifthöhe abweichen.

Wenn der gesamte Ort erhalten bleiben soll, gib beim neuen Aufruf von `design` zusätzlich [`--set-from`](Nachdreh.md) mit dem früheren Entwurfsordner an. Verwende dann ein Storyboard mit demselben Aufdruck. Die Variante „C7“ oben baut absichtlich eine andere Mappe.

## Welche Daten bekommt der Agent?

- Wähle mit `--frame` einen absoluten Bildindex ab null innerhalb des übergebenen Sets. Wenn der fertige Schnitt mehrere Sets enthält, entnimm die lokale Zeit dem Drehplan. Die Quelle muss für diese Einstellung zwei Kameras enthalten.
- Gib als `--target` einen benannten, sichtbaren Punkt auf einer Oberfläche an. Die Namen findest du mit `inspect` unter `objects`. Viele Modellursprünge liegen im Inneren des Körpers. Verwende beispielsweise `dossier:label` statt des Mittelpunkts der ganzen Mappe.
- Das optionale Paar `--span A B` überträgt den Abstand zweier sichtbarer Anker, gemessen in Anteilen der Bildbreite. Die Anker müssen auch im neuen Set existieren. Ohne das Paar wird nur der Bildpunkt übertragen.
- Standardmäßig wählt der Auftrag die laufende Nummer der Aufnahme im Quellset. Bei anderer Schnittfolge gib mit `--into shot-004` die Zielaufnahme im neuen Storyboard an.
- `guide.yaml` enthält nur den Regieeintrag für diese Einstellung. Er legt die Anker, deren Sichtbarkeit und beide Bildpositionen fest. Verwende den Eintrag separat oder übernimm ihn in die vorhandene Regie. Erhalte dort die übrigen Angaben zu Objekten, Licht und Bildquellen. Verwende pro Format genau eine Größenvorgabe und löse Konflikte mit vorhandenen Bildmarken auf.
- `capture.json` enthält Quellaufnahme, Zeit, Kennungen der Szene und Geometrie, beide Bildwinkel und die tatsächlichen Messungen mit normierten Punkten, Tiefe und geschätzter Durchsicht. Die Prüfsumme `guide_sha256` bindet diesen Bericht an die gelieferte Datei. Ohne `--out` erscheinen die Daten nur in der JSON-Antwort unter `guide` und `measurement`. Der gemeinsame Geometriecache kann dabei ergänzt werden.

## Wie die Objektivwahl funktioniert

Bei einem Anschluss mit Länge setzt `shot-guide` in beiden Strecken `adapt_lens: true`. Meridian sucht zuerst mit dem vorgesehenen Bildwinkel. Nur wenn kein einziger zulässiger Blick übrig bleibt, versucht es schrittweise längere und kürzere Brennweiten aus derselben Richtungssuche. Jeweils die erste erfolgreiche Suche zählt. Quer- und Hochformat werden getrennt entschieden. Zu jedem Versuch gehören die normale Sichtprüfung, der Weg zur nächsten Kameraposition und der Abstand zu Hindernissen.

Im Szenenbuch siehst du bei einem Wechsel die Bildwinkel unter „Objektivwahl“. Unter `span_checks.<Einstellung>.<Format>.lens_trials` in `design.json` stehen die geprüften vertikalen Bildwinkel, die verworfenen Varianten und die Zahl der in die engere Wahl genommenen Blicke. Die Suche endet nach fünf geeigneten Kameras je Winkel. Bei einer von Hand gesetzten Strecke ist die Anpassung standardmäßig aus. Lösche den Schalter in beiden Strecken oder setze ihn auf `false`, wenn der vorgegebene Bildwinkel verbindlich ist. Eine mit `--cameras-from` gesperrte Fahrt wird in jedem Fall nur geprüft.

## Grenzen

Die Messung verwendet die 3D-Projektion zur Mitte der Belichtung. Sie prüft beide Formate auf 2,5 Prozent Abstand zum Bildrand, die Sichtstrahlen gegen die Geometrie und mindestens 55 Prozent geschätzte Durchsicht durch Partikel und Nebel. Die Mindestlänge beträgt 0,5 Prozent der Bildbreite. Bei fehlenden, verdeckten oder zu kleinen Merkmalen entsteht kein Auftrag. Der Agent soll dann den Quellzeitpunkt und die Anker prüfen.

Die Übernahme sichert keine identische Perspektive, Bewegungsunschärfe, Brechung hinter Glas oder Lesbarkeit. Prüfe deshalb zuerst die Größenwerte im Drehplan und dann die Wirkung im Film. Für eine unveränderte Kamerafahrt verwende [die vorhandenen Kameras](Weltenbau.md#die-kamera-bei-einer-maßänderung-stehen-lassen).
