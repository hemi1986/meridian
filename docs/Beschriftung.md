# Wenn die Kamera eine Aufschrift lesen soll

Die [sechs Sekunden im Nachtarchiv](../fixtures/nah/Akte.md) kommen mit drei Zeilen Drehbuch aus. Auf dem Tisch liegt eine Aktenmappe mit dem Aufdruck „Schlüssel 17“. Die Lampe soll die Mappe treffen, der Bleistift rechts daneben liegen. Nach der Totalen folgen zwei Nahaufnahmen. Die Kamera zeigt zuerst die Schrift und dann die Spitze des Stifts.

## Den Versuch wiederholen

```powershell
.\studio.cmd design fixtures\nah\Akte.md --id kartei --out .work\kartei --preview-height 270 --json
.\studio.cmd preview .work\kartei\shoot\sets\set --frames 24,48,72,95,120 --height 540 --samples 16 --rays 128 --atlas 1024 --shutter 144 --out .work\seiten.png --json
.\studio.cmd preview .work\kartei\shoot\sets\set --portrait --frames 48,72,95 --height 540 --samples 16 --rays 128 --atlas 1024 --shutter 144 --out .work\hoch.png --json
```

Öffne `Design.html` und wähle die zweite Einstellung. Prüfe den Text und die beiden Formate. Die Schnellansicht dient der Einrichtung. Sichte die fertigen Filmbilder in der späteren Ausgabegröße. Durch die geringe Schärfentiefe kann etwa eine nahe Kante lesbar sein, während das entfernte Ende des Wortes schon verschwimmt.

## Was ein Agent angeben kann

Schreibe die Aufschrift in Anführungszeichen direkt zum Gegenstand. Beispiele sind `Eine Mappe mit der Aufschrift „Dienst 03“`, `Die Akte trägt die Aufschrift „Öl & Wasser“`, `A folder marked "Gate 7"` und `Detailaufnahme der Aufschrift „Dienst 03“ auf der Mappe`. Die Kamera findet auch `Detailfahrt über die Aufschrift auf der Aktenmappe`, wenn das Wort schon in einer früheren Zeile festgelegt ist. Der genaue Ausdruck bleibt in den Notizen erhalten. Inhalt in solchen Anführungszeichen steuert weder die Ausstattung noch die Wetter- oder Lichtregie.

Diese Grammatik benennt eine feste Mappe für die ganze Szene. Sie unterstützt deutsche und englische Bezeichnungen sowie die Anführungszeichen `"…"`, `„…“`, `“…”`, `«…»` und `»…«`. Für getrennte Mappen mit eigenen Texten wähle verschiedene Objekt-IDs in einer Regievorgabe und verwende die IDs als Kameraziele. Nenne in diesem Fall im Storyboard den Tisch und die Aufnahmen. Das allgemeine Wort „Mappe“ fordert das zusätzliche Standardobjekt `dossier` an.

```yaml
setting: archive
density: bare
objects:
  table: {}
  original:
    kind: dossier
    on: table
    params: {inscription: "Öl & Wasser", close_detail: true}
  copy:
    kind: dossier
    on: table
    params: {inscription: "Archiv 05", color: "945538", clip: false, close_detail: true}
shots:
  shot-001: {target: "original:label"}
  shot-002: {target: "copy:label"}
```

Gib IDs und Titel als Daten an. `inscription` unterstützt höchstens 22 Zeichen aus A bis Z, a bis z, den Ziffern, ÄÖÜäöüß, einfachen Zwischenräumen und `&'#()+./-`. In der Mitte ist jeweils ein Leerzeichen erlaubt. Die Großschreibung bleibt erhalten. Bei einer Vorlage in einem anderen Alphabet oder einer besonderen Wortmarke kann der Agent eine eigene beschriftete [Requisite](Modellfundus.md) liefern.

| Eingabe | Verhalten |
| --- | --- |
| Ein eindeutiger Aufdruck im Storyboard | `analysis.inscriptions.dossier` übernimmt den Text und `objects.dossier.params.inscription` setzt ihn am Modell |
| Widerspruch zwischen Einstellungen | Das Etikett bleibt frei. `analysis.review` meldet `conflicting_inscriptions` mit Fundstellen |
| Unpassende Zeichen oder eine zu lange Zeile | `unsupported_inscription` in der Sichtung. Eine fehlerhafte direkte Vorgabe lehnt die Typprüfung ab |
| Eigene Vorgabe in `objects.dossier.params.inscription` | Sie hat Vorrang. Bei abweichendem Text folgt `inscription_overridden` |
| Ersetzte Requisite ohne Druckfläche | `no_print_surface` in der Sichtung |

## Objekte und Material

`set.dossier@1` hat einen 22,8 × 31,6 cm großen Deckel mit Falz, Leinenrücken, Messingstiften, Lagen, zwei Registern und optionaler Büroklammer. `set.pencil@1` bildet einen 16,96 cm langen Sechskantstift mit Holz, Mine, Hülse und Radierer. Die Nahaufnahmen schalten `close_detail` für das jeweilige Objekt und die unterstützende Holzplatte ein. Mit `auto_closeups: false` oder einer expliziten Vorgabe am Objekt lässt sich die Auswahl ändern.

Die Buchstaben bestehen aus Dreiecken auf der Vorderseite. Auch die Löcher in B und 8 bleiben offen. Die Form bleibt über alle Einstellungen im Set erhalten. Die Kamera kann `label`, `label_left` und `label_right` an der Akte sowie `tip` und `eraser` am Stift adressieren. Die Nahaufnahme des Etiketts prüft während der Kamerasuche die Sicht auf die Mitte und beide Enden. Bei einer expliziten abweichenden Kamera oder eigenen `must_see`-Angaben hat die Regie Vorrang.

Bei Nahaufnahmen ergeben sich Papierfasern, Gebrauchsspuren, Feuchtigkeitsränder und der Abrieb der Lackschicht aus dem lokalen Koordinatensystem des Gegenstands. `wear` reicht von 0 bis 1. `clip: false` lässt Klammer und Rostabdruck weg. Die Farbfelder der Mappe heißen `color`, `cloth`, `paper` und `ink`. Eine Bildstudie kann Papier und Stoff über die Farbrollen `paper` und `frame` beeinflussen. Der Agent liest einen gewünschten Text aus der Referenz selbst ab und gibt ihn ausdrücklich mit.

## Was die Kontrolle aussagt

Bei einer eingerichteten Einstellung mit dem Ziel `:label` und vorhandenem Text liefert `design.json` unter `print_checks` eine Messung pro Einstellung. Sie wird auch bei `--preview-height 0` ausgeführt. Ein Entwurf ohne eingerichtete Kameras enthält keine Messung.

| Feld je Format | Auswertung über alle ganzzahligen Filmbilder |
| --- | --- |
| `size_px`, `frames` | Bezugsraster 1.920 × 1.080 oder 1.080 × 1.920 und Anzahl geprüfter Bilder |
| `cap_px` | Kleinste projizierte Versalhöhe an beiden Enden der Zeile, senkrecht zur Grundlinie |
| `margin` | Kleinster relativer Abstand der Begrenzung der Druckfläche zum Bildrand |
| `obscured` | Größter Anteil verdeckter Druckfläche. Pro Druckdreieck geht ein Strahl zum Schwerpunkt. Die Flächen gewichten das Ergebnis |
| `blur_px` | Größter optischer Unschärfekreis an den vier Ecken der Zeile nach dem dünnen Linsenmodell |
| `first_failures` | Erstes betroffenes Bild je Warnung in der gemeinsamen Zeitleiste |

Ein Hinweis `print_visibility` erscheint bei weniger als 18 Pixeln Versalhöhe, weniger als 2,5 Prozent Abstand zum Bildrand, mehr als einem Prozent verdeckter Druckfläche, einem Unschärfekreis über zwölf Prozent der Versalhöhe oder einer abgewandten oder umgedrehten Schrift. Diese Grenzen dienen der Sichtung. Ein Agent sollte gerade bei einem wichtigen Namen das gerenderte Ergebnis auf Schreibweise und Kontrast prüfen. Die Messung erfasst weder eine optische Zeichenerkennung noch Bewegungsunschärfe, Reflexe, Verdeckungen durch Wetter oder Brechung in einer vorgeschalteten Glasscheibe.
