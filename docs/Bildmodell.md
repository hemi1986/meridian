# Modellierung nach Bildern · 0.7 in Entwicklung

`fit-prop` erzeugt eine starre, metrische Requisite für den [Modellfundus](Modellfundus.md). Der Agent legt das Objekt, den Maßstab, die verfügbaren Ansichten und die unsicheren Maße fest. Meridian baut die Geometrie, projiziert sie in die Bilder und misst die Abweichungen. Die Berechnung läuft lokal auf der CPU. Bilder können aus Aufnahmen oder von einem externen Modell stammen. Das Studio enthält keine Bildgenerierung und keine automatische Segmentierung.

## Vom Auftrag zum Modell

1. Prüfe je Hauptobjekt in `requests.json`, welches Detail im Film entscheidend ist. Lege eine Gesamtansicht, möglichst eine zusätzliche Richtung, ein bekanntes Maß und bei Bedarf ein Materialdetail ab. Notiere Quelle, Nutzungsrecht, Einheiten und Unsicherheiten. Bei generierten Bildern prüfe, ob Schrauben, Konturen und Abstände durchgehend zum selben Objekt gehören.
2. Reserviere **vor der Modellierung** eine weitere Perspektive als `holdout`. Ihre Kamera darf nur aus unabhängigen Messungen stammen. Bilder mit demselben Ausschnitt, andere Beleuchtungen und Spiegelungen sind kein neuer Blickwinkel.
3. Verwende für flache Bauteile `trace`. Bei einem räumlichen Aufbau verwende `recipe` und einen [Baukasten](Szenenauftrag.md). Bei freien Formen kann ein externer Dienst ein GLB für die [Modellbeschaffung](Modellbeschaffung.md) liefern.
4. Lege alle Eingaben unter dem Ordner der YAML-Datei ab. Wähle eine neue Ausgabe. Prüfe den Vergleich und übernimm das fertige Modell mitsamt Herkunft und Anker in die Regie.

```powershell
python studio.py schema prop-fit --json
python studio.py fit-prop Vorlagen/Fit.yaml --out Modell --json
python studio.py build-prop Modell/Fitted.kit.yaml --out Kopie.mprop --json
```

Der letzte Befehl ist optional. Er baut dieselbe Geometrie ohne Bilder nach. Halte die Eingaben, `fit.json` und `Fitted.kit.yaml` beim Projekt. Für die Inszenierung genügt `Fitted.mprop` mit einem Eintrag in `props.ID.mesh`. Prüfe `on: table` für ein Tischobjekt oder gib die gewünschte Auflage ausdrücklich an.

## Flaches Teil ohne Startrezept

Dieses Beispiel erwartet ein freigestelltes PNG. Die Strecke von 200 Pixeln entspricht im Objekt 20 cm. Der Nullpunkt liegt an der unteren Kante des Teils. Der Agent schätzt die Dicke zunächst auf 8 mm.

```yaml
version: 1
trace:
  view: front
  title: Halteblech
  depth_m: 0.008
  finish: {surface: steelwork, color: "787A77"}
assumptions: ["Dicke aus der Aufnahme nicht ablesbar."]
views:
  - id: front
    purpose: fit
    image: Blech.png
    credit: Eigene maßstäbliche Zeichnung
    camera:
      kind: ortho
      origin_px: [240, 380]
      ruler: [[140, 320], [340, 320]]
      length_m: 0.20
```

Meridian folgt der Außenkante, vereinfacht sie mit `simplify_px` (Standard 0,8 Pixel) und extrudiert die Kontur symmetrisch um Z = 0. Die Anker heißen `center` und `front`. Liefere eine gerade, vollständige Vorderansicht mit Hintergrundrand, einer zusammenhängenden Fläche und höchstens 256 Ecken nach Vereinfachung. Löcher, getrennte Teile und sich berührende Ecken erfordern ein eigenes Rezept. Ein von Hand gesetztes `outline` übernimmt Meridian direkt. Für eine seitliche Anpassung ergänze eine zweite `fit`-Ansicht mit entsprechendem Nullpunkt, `yaw: 90` und beispielsweise `vary: {depth: [0.004, 0.02]}` auf oberster Ebene. Ohne Seitenansicht bleibt die Dicke eine Annahme.

## Räumliches Objekt mit Startrezept

Das vollständige Beispiel besteht aus [Fit.yaml](../fixtures/fitting/Fit.yaml) und [Akkuschrauber.kit.yaml](../fixtures/fitting/Akkuschrauber.kit.yaml). Das Rezept allein funktioniert offline.

```powershell
python studio.py build-prop fixtures/fitting/Akkuschrauber.kit.yaml --out Start.mprop --json
```

Im Plan nennt `recipe` die lokale Rezeptdatei. `vary` enthält je unsicherem kontinuierlichem Parameter die untere und obere Grenze in den Einheiten des Rezepts. Der Startwert muss darin liegen. Halte bekannte Maße und ganze Stückzahlen fest. Kopple zusammengehörige Radien oder Auflagen über `$name` und `{param: name, factor: 0.5, offset: 0.002}`. Markiere Annahmen im Feld `assumptions`. An bildlich erkennbaren Modellankern helfen zusätzliche Punkte wie `points: {nose: [384, 211]}`. Verglichen wird die Projektion des Ankers. Seine Sichtbarkeit muss der Agent prüfen.

### Welche Daten gehören zu einer Ansicht?

- Verwende eine eindeutige `id`, `purpose: fit` oder `purpose: holdout`, eine Bilddatei `image`, einen `credit` und eine `camera`. Bilder sind aufrecht gelesene PNG, JPEG oder WebP mit höchstens 8.847.360 Pixeln. Pixelzentren zählen ab [0, 0] links oben. Rechts wächst u, unten wächst v.
- Liefere zur Aufnahme eine gleich große Schwarzweiß-PNG unter `mask`, eine von Hand geschlossene Außenkontur als `outline: [[u, v], ...]` oder ein PNG mit Alpha. Weiß beziehungsweise Alpha ab 128 zählt zum Objekt. Markiere den ganzen Gegenstand ohne Schlagschatten. Bei Verdeckungen brauchst du eine begründete Ergänzung der Silhouette oder eine andere Aufnahme. Kleine Details und Innenlöcher bleiben in einer Graustufenmaske erhalten.
- `kind: ortho` verwendet eine maßstäbliche Ansicht, zwei Messpunkte in `ruler`, deren Abstand `length_m` und den projizierten Modellnullpunkt `origin_px`. Bei Nullwinkeln blickt die Kamera aus +Z auf XY. `yaw: 90` blickt aus +X, positive `pitch` von oben. `roll` dreht die Kamera um die lokale Z-Achse. Alle Winkel sind in Grad. Bloße Perspektivfotos brauchen ein Kameramodell.
- `kind: solve` bestimmt die Kamera über die bestehende [Kamerakalibrierung](Kameraprobe.md). Nutze `marks` mit Paaren aus `pos_m: [x,y,z]` im festen Rezeptkoordinatensystem und `px: [u,v]` im Bild. Setze mindestens sechs räumlich verteilte Punkte. Bei einer einzigen Ebene sind mindestens vier Punkte und ein bekannter vertikaler Bildwinkel `vertical_fov_deg` nötig. Die Punkte müssen innerhalb von `tolerance_px` liegen, standardmäßig 2 Pixel. Die Kamera wird vor der Maßsuche eingefroren. Verstellbare Modellanker gehören in `points`.
- `kind: calibrated` übernimmt bekannte Objektposen. Verwende ein entzerrtes Bild, eine rechtshändige 3×3-Matrix `rotation` in Zeilen, `translation_m`, `focal_px: [fx,fy]` und `center_px: [cx,cy]`. Das System berechnet Kamerakoordinaten als R · X + t, mit X in Metern und den Kameraachsen rechts, unten, vorwärts. Danach gilt u = fx · x / z + cx und v = fy · y / z + cy.

### Was wird optimiert?

Meridian baut pro Versuch das reale Dreiecksnetz und rastert die Silhouette beidseitig. Die Suche minimiert über alle Anpassungsansichten den Mittelwert von 1 − IoU plus dem mittleren Fehler der markierten Anker geteilt durch die Bilddiagonale des Objekt-Rechtecks. IoU ist Schnittfläche geteilt durch Vereinigungsfläche. Die Suche variiert die Maße in stabiler Reihenfolge mit schrumpfender Schrittweite. Sie ist lokal. Gute Startwerte und ein plausibles Rezept sind wichtig.

`budget` begrenzt die Varianten einschließlich Start und verworfener Geometrie auf standardmäßig 81, höchstens 401. `search_side` begrenzt die längere Suchseite auf standardmäßig 640 Pixel. Die Endmessung nutzt die Originalgröße und den beidseitigen [Formvergleich](Formvergleich.md). Erst nach Abschluss der Suche liest das Studio die zurückgehaltenen Bilder und Masken.

## Ergebnis prüfen

- `Fit.html` zeigt Vorlage, Start und Ergebnis. Hell bedeutet Deckung, Blau fehlt am Modell, Orange steht über. Bei Ankern verbindet eine Linie die Messung mit der Projektion. Die Seite verlinkt Originale relativ auf demselben Laufwerk. Sie kopiert keine Fotos.
- `fit.json` enthält Eingabeprüfsummen, Parameter, angenommene Maße, Suchverlauf, Grenzwerte und Fehler je Bild. Prüfe `at_bound` und `no_observed_effect` unter `search`. Eine Grenzlage kann auf zu enge Maße oder ein unpassendes Profil hinweisen. Bei `touches_frame` zählt nur der Bildausschnitt.
- `ok` verlangt je Ansicht einen IoU-Wert von mindestens `min_iou` (0,80), einen beidseitigen Konturfehler am 95. Perzentil bis `max_contour_px` (12) und bei Markierungen maximal `max_point_px` (6). Lege die Grenzen vorab je Bild fest. Bei verfehlter Messung bleiben Entwurf und Bericht mit Exitcode 3 zur Prüfung erhalten. Ungültige Eingaben liefern Exitcode 2.
- `verified` verlangt zusätzlich eine erfolgreiche Kontrolle mit mindestens 5° Abstand zu jeder Anpassungsrichtung. Identische Bilddateien oder identische Masken aus der Anpassung werden als Kontrolle abgewiesen. Das ersetzt keine Prüfung der tatsächlichen Unabhängigkeit. Wer eine Kontrollansicht zur Nacharbeit nutzt, braucht danach eine neue.
- `depth_estimated` steht bei einer Ansicht oder fehlender Winkelbasis auf wahr. Verdeckte Flächen bleiben geschätzt. Die Messung belegt weder die Oberflächenqualität noch eine eindeutige räumliche Rekonstruktion.

## Bildquellen des Maßbeispiels

Der Beispieldatensatz ist [YCB-Video im BOP-Benchmark](https://bop.felk.cvut.cz/datasets/) von Xiang et al. Die Bilder sind separat im Archiv `ycbv_test_bop19.zip` unter [BOP / YCB-V](https://huggingface.co/datasets/bop-benchmark/ycbv/tree/main) verfügbar. Lege neben den beiden YAML-Dateien die folgenden Paare aus `test/Szene/rgb/Bild.png` und `test/Szene/mask/Bild_Instanz.png` ab. Verwende als Dateinamen jeweils `ID-rgb.png` und `ID-mask.png`.

| ID | Szene | Bild | Instanz | Aufgabe |
| --- | --- | --- | --- | --- |
| front | 000054 | 001550 | 000003 | Anpassung |
| side | 000056 | 001062 | 000003 | Anpassung |
| base | 000050 | 001263 | 000004 | Anpassung |
| check | 000059 | 000567 | 000004 | Kontrolle |

Das Beispiel verwendet Objekt 15, die vollständigen annotierten Silhouetten einschließlich verdeckter Bereiche und kalibrierte Posen im Koordinatensystem des Rezepts. Die Masken beruhen auf dem Datensatzmodell. Ein eigener Scan, das Originalnetz und Bildtexturen sind für den Bau nicht eingebunden. Der Vergleich prüft die Geometrie unter diesen günstigen Messbedingungen.
