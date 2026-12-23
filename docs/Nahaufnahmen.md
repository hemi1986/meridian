# Die Kamera am Tisch

Eine Einstellung zeigt das ganze Zimmer, die nächste streift den Rand einer Tasse. `design` liest vor dem Bau alle Einstellungen. Nennt das Storyboard die Tasse in einer Nahaufnahme, erhält sie eine feinere Form. Die Tischplatte darunter profitiert davon ebenfalls. Form, Abnutzung und Füllung gelten für die gesamte Szene. Ein Schnitt oder eine Änderung des Kamerabstands tauscht kein Modell aus.

## Eine Szene ausprobieren

[Nachtdienst](../fixtures/nah/Storyboard.md) dauert sieben Sekunden bei 24 Bildern pro Sekunde. Die [Regie](../fixtures/nah/Regie.yaml) gibt Raum, Licht, Kameras und einzelne Maße vor. Das Storyboard liefert den Hinweis auf Tee und die beiden Nahaufnahmen. Für das Beispiel werden weder Fotos noch externe Modelle benötigt.

```powershell
.\studio.cmd design fixtures\nah\Storyboard.md --guide fixtures\nah\Regie.yaml --id nachtdienst --out .work\tee --preview-height 180 --json
.\studio.cmd preview .work\tee\shoot\sets\set --frames 24,72,100,132,165 --height 540 --samples 16 --rays 128 --atlas 1024 --out .work\tee-blicke.png --json
```

Öffne `.work\tee\Design.html`. In `design.json` führt `analysis.close_detail_shots` die beteiligten Objekte und die auslösenden Einstellungen auf. Hier sind es `ledger` in Einstellung 2, `mug` in Einstellung 3 und `table` in beiden. `analysis.drinks.mug` enthält `tea`. Prüfe die endgültigen Werte unter `objects.<ID>.params`. Dort sind auch die Vorgaben der Regie und das gewählte Material berücksichtigt. Die schnelle Modellansicht hilft bei der Aufstellung. Nur die Filmkamera im zweiten Befehl zeigt die Brechung und den Glanz der Flüssigkeit.

Die [zweite Fassung](Anordnung.md) kommt mit dem Storyboard aus. Sie enthält eine räumliche Anweisung für Lampe, Buch und Tasse. Die Kameras und Positionen der Fassung mit Regie bleiben bei einem Wechsel der Eingabe eigenständige Varianten.

## Aufschrift und Stiftspitze

Im [Nachtarchiv](Beschriftung.md) enthält das Storyboard die exakte Aufschrift einer Aktenmappe. Die Kamera kann das Etikett über mehrere Einstellungen verfolgen und anschließend die Bleistiftspitze zeigen. `print_checks` enthält die projizierte Versalhöhe, die Verdeckung und die optische Unschärfe in beiden Formaten.

## Auftrag und Referenzen

1. Schreibe für einen wichtigen Gegenstand eine eigene Zeile im Storyboard. Zum Beispiel „Nahaufnahme der Tasse mit kaltem Kaffee“ oder „Close-up of a cup of tea“. Ein bloßes „Kaffeetasse“ legt den Inhalt nicht fest. Nutze bei mehreren Motiven `shots.shot-003.target` als eindeutiges Kameraziel. Ein Anker wie `mug:rim` bezeichnet das Objekt vor dem Doppelpunkt. Der Anker selbst muss in der Szene existieren.
2. Liefere für die Aufstellung eine schräge Übersicht und nach Möglichkeit eine zweite, unabhängige Ansicht. Markiere für [Bildpositionen](Bildpositionen.md) die Auflage, die Standflächen und die Richtung der Gegenstände. Dokumentiere angenommene Maße. Eine zusätzliche Gegenlichtaufnahme mit sichtbarem Rand, Henkel und Füllstand hilft dem Agenten bei der Materialwahl. Benenne Quelle und Nutzungsrechte auch bei extern erzeugtem Material.
3. Übertrage beobachtete Merkmale auf die Parameter in der Regie. Verwende etwa `shape: mug`, `surface: porcelain` und `wear: 0.6`. Ein Foto allein liefert weder die Rückseite des Gefäßes noch automatisch eine präzise Kopie der Glasur. Für eine bestimmte unverwechselbare Form verwende den [Modellfundus](Modellfundus.md).
4. Kontrolliere den Schatten unter dem Standring, den Abstand des Henkels, Licht im Inneren und den Kontakt des Buchs mit der Platte. Prüfe bei Gegenlicht auch die Spiegelung und den Übergang am Rand. Eine Einstellung ohne Sicht auf die Flüssigkeit kann für den gewünschten Effekt ungeeignet sein.

## Eingreifen und wiederholen

| Ziel | Eintrag im Regieplan |
| --- | --- |
| Automatische Auswahl im gesamten Auftrag abschalten | `auto_closeups: false` auf oberster Ebene |
| Ein einzelnes Buch ausnehmen | `objects.ledger.params.close_detail: false` |
| Ein Buch immer fein bauen | `objects.ledger.params.close_detail: true` |
| Feine Tasse leer halten | `objects.mug.params` mit `{close_detail: true, liquid: false}` |
| In eine Keramikschale Wasser geben | `objects.crock.params` mit `{close_detail: true, liquid: true, drink: water}` |
| Kaffee ausdrücklich vorgeben | `objects.mug.params.drink: coffee` |
| Tisch aus einzelnen Brettern | `objects.table.params` mit `{close_detail: true, surface: hardwood, joinery: timber}` |

Die automatische Auswahl berücksichtigt Nahaufnahme, Makro, Detailfahrt und entsprechende englische Begriffe. Ein vorhandenes Kameraziel grenzt die Auswahl ein. Ein zugehöriger Holztisch kann auch ohne den Begriff „Tisch“ im Bildtext einbezogen werden. Bei Metall bleibt die bisherige Platte erhalten. Fremde Modelle bleiben unverändert.

Die Inhaltsangabe im Text gilt für `mug` in der erkannten Nahaufnahme. Explizite Regievorgaben gewinnen. `drink: tea` und `drink: coffee` setzen `liquid` und `close_detail` voraus und aktivieren beide, wenn sie fehlen. Widersprüchliche explizite Vorgaben führen zu einem Fehler. Fordern zwei Einstellungen im selben Set für dieselbe Tasse verschiedene Getränke, erscheint `conflicting_drinks` in der Prüfung. Entscheide den Inhalt in der Regie oder verwende für den Wechsel zwei Sets.

Lege zum Vergleich eine Kopie von `Regie.yaml` mit zusätzlicher Zeile `auto_closeups: false` an. Nutze ein neues Zielverzeichnis und halte für den Vergleich die Kameras im Raum fest.

```powershell
.\studio.cmd design fixtures\nah\Storyboard.md --guide .work\Grundform.yaml --id nachtdienst --out .work\grund --cameras-from .work\tee\shoot\stage.json --lock-mounts --preview-height 0 --json
.\studio.cmd camera-check .work\tee\shoot\stage.json .work\grund\shoot\stage.json --format both --samples 16 --shutter 144 --json
```

Achte auch auf explizit gesetzte Füllungen. Wenn die Auswahl abgeschaltet wird, entfällt die automatische Interpretation des Tees. Der Bildvergleich zeigt dann sowohl den Modellwechsel als auch die Füllung. Wer die Wirkung eines einzelnen Werkstoffs prüfen möchte, ändert nur diesen Parameter. Verwende dieselbe Auflösung, Belichtungszeit und Anzahl der Lichtpfade.

## Was Geometrie und Licht leisten

Bei stark gealterten Keramikgefäßen treten kleine dunkle Punkte, dünne Linien und matte Bereiche in der Glasur hervor. Helle Scherbenflächen richten sich nach den tatsächlich ausgebrochenen Stellen am Rand. Die Holzplatte bekommt Riefen und aufgeraute Stellen entlang der Fasern. Über `wear` dosierst du die Spuren pro Gegenstand. Die zusätzlichen Alterungseffekte setzen bei der Keramik oberhalb von 0,55 und auf der Holzplatte oberhalb von 0,57 ein. Für einen direkten Vergleich ändere nur einen Gegenstand und halte Kamera, Licht, Startwert und Renderprofil fest.

Die [Lichtprobe am Tisch](Leuchtflaechen.md) verwendet dasselbe Storyboard. Sie zeigt, wie du die vorberechnete Beleuchtung kleiner Lichtquellen getrennt vom Material prüfen kannst.

- `set.table@1` baut feine Hartholzplatten mit gerundeten Kanten. Bei einzelnen Brettern liegt unter der Fuge eine Feder. Holzfasern, Gebrauchsspuren, matte Ringe und nasse Stellen folgen der lokalen Oberfläche. Nässe verändert die Reflexion direkt auf dem Holz.
- `set.ledger@1` baut Deckel, Rücken und Papierlagen. An der Schnittkante sind die Seiten in Lagen zusammengefasst. Das Material zeichnet die engen Linien bei ausreichender Bildauflösung.
- `set.crock@1` formt Außenwand, Innenwand, Fuß und bei der Tasse den Henkel. An beschädigter Glasur kommt der Scherben zum Vorschein. Die Oberfläche der Flüssigkeit steigt am Innenrand an. Kaffee kann kleine Luftblasen tragen.
- Der Filmshader bricht den Blickstrahl an der Flüssigkeitsoberfläche. Er prüft die veränderte Richtung gegen die Dreiecke der Szene und schwächt Licht abhängig von der Weglänge und der eingestellten Flüssigkeit ab. Zum Schutz vor einem erneuten Treffer auf derselben Oberfläche beginnt die Suche 0,12 mm entlang des gebrochenen Strahls. Die Dämpfung berücksichtigt die volle Strecke. Eine Verschiebung entlang der Flächennormalen würde bei schräger Sicht die Kante eines eingetauchten Objekts versetzen. Die Austrittsebene für die Beleuchtung ist angenähert. Der Brechungsindex entspricht Wasser, die Farbdämpfung ist gestalterisch gewählt. Die freie Oberfläche bleibt relativ zum aufrechten Gefäß fest. Schwappen, fokussierte Lichtmuster und mehrfache innere Reflexionen sind darin nicht simuliert.
- Das Studio speichert die ursprünglichen Lichtproben. Beim Laden einer feinen Oberfläche tauschen verbundene Nachbarn indirektes Licht aus. Dreiecksfläche, Abstand, Normalen und Abschattung begrenzen den Austausch. An engen Kontakten zählt der relative Unterschied in der Abschattung besonders stark. Pro Farbkanal und Lichtkreis bleibt die flächengewichtete Summe erhalten. Bei 128 Pfaden laufen fünf Durchgänge, oberhalb von 640 entfällt dieser Schritt. Das Verfahren verwendet keine früheren Filmbilder. Es löst weder fehlende Beleuchtung noch eine zu grobe Modellierung.

Zur Orientierung dienten die [Darstellung der Brechung in Physically Based Rendering](https://pbr-book.org/4ed/Reflection_Models/Specular_Reflection_and_Transmission) und die [Beispiele zu Spuren auf Holz bei Fine Woodworking](https://images.taunton.com/downloads/FW1299_StartWWFinishing.pdf#page=21). Das Beispiel enthält eigene Geometrie und prozedurale Werkstoffe.
