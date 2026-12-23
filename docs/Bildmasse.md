# Maße aus einem schrägen Foto

`measure` prüft markierte Maße einer lokalen Aufnahme auf der CPU. `design` übernimmt dieselben Werte beim Setbau. Ein Agent markiert die Punkte und begründet den Maßstab. Meridian übernimmt die numerische Auswertung. Das funktioniert auch mit einer extern erzeugten Bildstudie. Bei widersprüchlicher Perspektive lohnt sich eine zweite Vorlage.

## Wahl des Verfahrens

Um Objekte auf einer gemeinsamen Fläche zu platzieren, siehe [Gegenstände aus zwei Bildstudien](Bildpositionen.md). Eine zweite Aufnahme kann den Platz und die Ausrichtung überprüfen.

| Vorlage | Vorgehen |
| --- | --- |
| Zwei parallele Strecken bei fast gleicher Entfernung | `baseline` und `baseline_m` mit `span` vergleichen. Das Verhältnis gilt nur bei vergleichbarer perspektivischer Verkürzung. |
| Ein bekanntes Rechteck und das Motiv liegen in einer Ebene | Vier Eckpunkte unter `planes` angeben und `span` auf dieser Ebene messen. Auch schräge Strecken sind möglich. |
| Das Motiv ragt deutlich vor oder hinter die Referenz | Eine eigene Ebene markieren oder [den Rohbau mit Raumachsen](Rohbau.md) verwenden. |
| Das Modell und seine 3D-Punkte liegen bereits vor | Die [Kamera an die Bildpunkte anpassen](Kameraprobe.md). |

## Die Veranda in AME

Die [Regiedatei](../fixtures/valley/Tuer.yaml) und die [Quellenangabe](../fixtures/valley/Quelle.yaml) beziehen sich auf das Originalfoto [Japanese House – Engawa von Emzett85](https://commons.wikimedia.org/wiki/File:Japanese_House_-_Engawa.jpg) unter [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Die Datei mit 3.872 × 2.592 Pixeln liegt separat vor. Im Beispiel heißt sie `Bilder/02-Schwelle.jpg`. Der Prüfbefehl liest diese Datei. Die HTML-Ansicht enthält eine verkleinerte Kopie, Markierungen und eine wählbare Entzerrung. Beachte bei einer Weitergabe die Bedingungen der Vorlage.

```powershell
.\studio.cmd measure Bilder/02-Schwelle.jpg --guide fixtures/valley/Tuer.yaml --credits fixtures/valley/Quelle.yaml --out Tuer.html --json
.\studio.cmd design fixtures/valley/Storyboard.md --images Bilder --credits fixtures/valley/Quelle.yaml --guide fixtures/valley/Tuer.yaml --id ame --out Schwelle --preview-height 0 --json
```

Lege für dieses Beispiel nur das genannte Foto in `Bilder`. Für ein bereits registriertes Set kannst du die Beobachtung in dessen Regiedatei übernehmen. `--source` wählt bei der Einzelprüfung eine abweichende Studien-ID aus. Der optionale SHA-256-Wert an der Beobachtung bindet die Messung an genau eine Datei. Er bleibt auch nach einer Umbenennung gültig. `--credits` kann eine YAML- oder JSON-Tabelle wie bei `design` sein und liefert Quelle, Rolle und Urheber für die Prüfseite.

Das rechte Papierfeld erhält die Modellmaße 77,4 × 163 cm. Diese Annahme folgt aus dem 85 cm breiten Modellflügel und seinen Rahmenleisten. Das linke Feld dient als Gegenprobe, unter der Annahme gleicher Bauweise. Für die freien Rahmenkanten ergeben sich 1,4691 m lichte Breite. Durch den vorderen Pfosten ist die rechte Kante zum Teil verdeckt. Verwende den Wert als Vorschlag für die Szene. Der Kontrollwert 0,7861 m liegt rund 12 mm über der angenommenen Breite des zweiten Feldes. Der gewählte Prüfplan erlaubt hier 40 mm.

## Markierungen für eine andere Aufnahme

1. Verwende ein möglichst scharfes Foto mit geraden Linien und geringer Objektivverzeichnung. Bei starkem Weitwinkel liefere eine außerhalb des Studios entzerrte Aufnahme und setze alle Punkte auf dieser Fassung neu.
2. Miss in der aufrechten EXIF-Ansicht. Der Ursprung liegt links oben. Teile horizontale Koordinaten durch die Breite und vertikale durch die Höhe des aufrechten Originals. Alle `[u, v]` liegen zwischen 0 und 1.
3. Definiere unter `observations[].planes` einen eindeutigen Namen. Die vier `corners` folgen dem Rechteck im Uhrzeigersinn. Die erste Seite entspricht `width_m`, die zweite `height_m`. Verwende die Längen am echten Objekt oder bezeichne sie als Modellvorgabe. Setze `basis` auf `measured` oder `assumed` und erläutere beides in `assumption`.
4. Lege unter `checks` nach Möglichkeit eine zusätzliche bekannte Strecke mit `id`, `span`, `expected_m` und `tolerance_m` fest. Ihre Endpunkte müssen vom Rechenweg unabhängig sein. Das Studio verwendet die Strecke ausschließlich zur Kontrolle. Die Kanten und Diagonalen der Kalibrierung selbst sind als Kontrolle ausgeschlossen.
5. Setze unter `measurements` je Ziel `object`, `field`, `plane` und `span`. Gib pro Feld nur eine Messung oder einen festen Parameter vor. `design` prüft beim Aufbau zusätzlich die Grenzen des gewählten Rezepts. Die gleiche Übertragung funktioniert bei passenden [eigenen Requisiten](Modellfundus.md).
6. Prüfe in `measure` die grünen Kanten, die orange Messstrecke und die violetten Kontrollen. Vergleiche Foto und Entzerrung. Mit zwei Klicks kannst du eine Hilfslinie ziehen und den ausgegebenen Abschnitt für `span` übernehmen. Nur die Einträge der Regiedatei bestimmen den Auftrag. Starte die Prüfung nach jeder Änderung erneut.

## Auswertung

Die [ebene Homographie](https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html) bildet das Einheitsquadrat auf den Bildausschnitt ab. Meridian löst die acht Gleichungen mit NumPy, rechnet die Messpunkte in die Ebene zurück und skaliert beide Achsen getrennt in Metern. Die Kontrolle wirkt sich auf den ermittelten Maßstab nicht aus. Eine andere Tiefe, eine falsche Seitenlänge oder ein gebogener Rahmen können selbst bei scharfen Eckpunkten zu großen Abweichungen führen.

- `value_m` enthält das auf 0,1 mm gerundete Maß für den Bau. Die Nachkommastellen beschreiben das Rechenformat. `endpoints_m` enthält die Lage in der Ebene, bezogen auf Ecke 1.
- `shift_m` ist die größte beobachtete Längenänderung in 24 Einzelversuchen. Einer der vier Eckpunkte oder einer der beiden Streckenpunkte bewegt sich jeweils um einen Pixel nach links, rechts, oben oder unten im Original. Mehrere gleichzeitig fehlerhafte Punkte und falsche Maßannahmen sind darin nicht enthalten. `max_shift_m` kann eine eigene Grenze für die Messung oder eine Kontrolle setzen.
- Punkte außerhalb des Rechtecks benötigen für die jeweilige Strecke `allow_extrapolation: true`. Prüfe die gemeinsame Ebene besonders sorgfältig. Ein Horizontdurchgang, ein konkaves oder fast kantenständig gesehenes Rechteck und eine Strecke unter drei Pixeln sind unzulässig.
- `measure` liefert bei erfüllten Vorgaben Exitcode 0. Bei verfehlter Kontrolle, überschrittener Empfindlichkeit oder nicht zugelassener Extrapolation meldet es Exitcode 3, `ok: false` und die betroffenen Strecken. Die Prüfseite bleibt verfügbar. Ungültige Eingaben ergeben Exitcode 2. `design` lehnt eine fehlgeschlagene Messung vor dem Setbau ab. Bei angenommenem Maßstab, fehlender Gegenprobe oder zugelassener Extrapolation steht ein Hinweis in `analysis.review`.
- Die Messung arbeitet in Originalgröße. Die lokale Sichtkopie ist auf 2.560 Pixel Kantenlänge begrenzt und enthält keine übernommenen EXIF-Daten. `--out` erfordert eine neue HTML-Datei. Lasse den Schalter für eine reine JSON-Prüfung weg.
