# Die gleiche Kamerafahrt unter drei Lichtern

Die Lichtprobe ist ein reproduzierbarer Test für Änderungen an Material, Reflexion und Kamera. Die Bühne besteht aus einem Hohlkehlenhintergrund, zwei Metallkugeln und drei neutralen Feldern. Die beiden Kugeln sind 45 cm groß und haben dieselbe Grundfarbe. Nur ihre Rauheit unterscheidet sich. Links ist sie 0,59 und rechts 0,16. Die Felder in der Mitte haben von oben nach unten 80, 18 und 2,5 Prozent lineare Grundfarbe. Wie hell sie im Film erscheinen, hängt von der jeweiligen Beleuchtung ab.

## Wie Meridian polierte Flächen berechnet

Bei einer glänzenden Oberfläche trägt oft nur ein kleiner Teil einer großen Leuchte zum hellsten Reflex bei. Eine einzelne zufällig gewählte Stelle der Lichtquelle kann den Reflex deshalb leicht verfehlen. Meridian kombiniert für den Glanz der Grundschicht zwei Schätzungen pro Kameraprobe.

1. Wähle eine Richtung zur Leuchte, bei nahen Leuchten gleichverteilt im Raumwinkel und sonst gleichverteilt auf ihrer Fläche.
2. Wähle eine Richtung aus den sichtbaren GGX-Mikrofacetten und prüfe, ob sie eine Leuchte trifft. Die Richtung lässt sich für alle rechteckigen Leuchten wiederverwenden. Der [Shader](../meridian/shaders/ggx_cap.glsl) folgt der Konstruktion mit Kugelkappen von [Dupuy und Benyoub](https://arxiv.org/abs/2306.05044).
3. Für jede Richtung bestimmen beide Wahrscheinlichkeitsdichten im selben Raumwinkel ihren Anteil. Bei Dichten `p` und `q` erhält der erste Schätzer das Gewicht `p² / (p² + q²)`. Die zweite Schätzung verwendet den umgekehrten Anteil am eigenen Treffpunkt. Beide testen auf Verdeckung und die Lichtdurchlässigkeit im Strahlweg.

Der [Oberflächenshader](../meridian/shaders/surface.frag) nutzt die Kombination bei einer Rauheit unter 0,54 und ausreichender scheinbarer Größe der Leuchte. Für Fasern, vollständig überlagernde Wasserfilme, direktes Sonnenlicht, Klarlack und diffuse Beiträge gelten eigene Berechnungen. Der [Integrationstest](../tests/test_glints.py) vergleicht den tatsächlichen Shader mit einer unabhängigen numerischen Flächenintegration, auch bei einem Blickwinkel von 82° und abgeschwächter Einstrahlung.

## Die Fahrt nachstellen

Starte in einem eingerichteten Studio. Alle Modelle und Studioprojekte entstehen lokal aus [dem Messaufbau](../tools/light_chart.py). Der erste Aufruf erstellt ein Set in direktem Sonnenlicht, eines unter einer Softbox sowie eine dritte Variante mit warmem Streiflicht und kühlem Aufheller. Der Vorgang lädt keine Fotos und benötigt für die Planung keine Grafikkarte.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m tools.light_study .work/licht
```

Die Ausgabe enthält die Kennungen der drei Projekte, den Hash des GLB-Modells und die ausgewerteten Kamerapfade über 25 aufeinanderfolgende Bilder. Wenn sich ein Kamerapfad unterscheidet, bricht der Versuch ab. Im Ordner liegen drei gewöhnliche Projekte (`sun`, `soft`, `edge`). Wiederhole den Versuch nur in einem Testordner. Die Eingabedateien dort werden für jeden Aufruf neu geschrieben.

## Filmprobe und Messung

```powershell
& $python -m tools.light_study .work/licht --render --height 288 --samples 8 --reference-samples 96 --rays 128 --gpu-duty 14
```

Der zweite Aufruf braucht die GPU. Der Wert für `--gpu-duty` ist ein Ziel für die mittlere Arbeitszeit beim Abtasten. Im berechneten Bild bleibt die Samplezahl erhalten. Der Film läuft mit 24 Bildern pro Sekunde, ohne zusätzliche Körnung, Bloom, Defokus oder zeitliche Unschärfe. In dieser Anordnung sind feine Helligkeitsschwankungen gut erkennbar.

- Für jede Beleuchtung entstehen 25 SDR-Bilder mit zugehörigen Messwerten aus den linearen und den PQ-Bildern. Die Bilder 9 bis 15 werden mit mehr Samples erneut berechnet. Die Bildfolgen und Messdateien liegen unter `runs`. Der Aufruf meldet die Pfade zu `study.json` und `chart.png`. Beim Fortsetzen werden gespeicherte Bilder und Messdaten auf den korrekten Lauf und ihre Prüfsummen kontrolliert.
- Das mittlere Bild wird noch einmal berechnet. Bei abweichenden Bytes im linearen Bild, in SDR oder PQ oder bei vertauschter Helligkeitsreihenfolge der Felder schlägt die technische Prüfung fehl. Ein positives `valid` allein bewertet den Bildlook nicht.
- Vergleiche zunächst `chart.png`. Prüfe, wie sich Form, Intensität und Breite der Glanzlichter zwischen den beiden Metalloberflächen unterscheiden. `lobe_ratio` beschreibt das Verhältnis der sehr hellen Stellen, gemessen am 99,9. Perzentil der beiden Flächen. Ein Wert reicht zur Beurteilung einer Reflexion nicht aus.

## Zwei Versionen vergleichen

Erzeuge mit gleichem Aufbau und gleichen Einstellungen eine zweite Studie. Verwende die beiden gemeldeten `study.json`-Pfade.

```powershell
& $python -m tools.light_compare PFAD_A/study.json PFAD_B/study.json --out .work/vergleich/Licht.html --label-a "Ausgang" --label-b "Variante"
```

Öffne `Licht.html` lokal. Die Datei enthält beide Fahrten, die sieben aufwendigeren Bilder der Variante B und die Messwerte. Daneben landet `Licht.metrics.json` für einen maschinellen Vergleich. Die Bilder lassen sich vor und zurück abspielen. Wechsle zwischen den drei Lichtlagen und den Ausschnitten oder bewege die Zeitmarke mit den Pfeiltasten. Die Taste „Referenzbereich“ springt in die Mitte. Die Wiedergabe ist für die Sichtung verlangsamt. Zum sicheren Vergleich müssen Kamera, Geometrie, Beleuchtung, Auflösung und Profil der beiden Fahrten gleich sein. Der Betrachter ist für 144 bis 1080 Zeilen und höchstens 240 MiB eingebettete Vorschaubilder ausgelegt.

Die Messung folgt festen Punkten der Oberfläche mit Abstand zu den Rändern. Die Lage wird mit der tatsächlichen Kamera jedes Einzelbilds projiziert. Der [Geometrietest](../tests/test_light_study.py) prüft die Treffpunkte für alle 25 Bilder. Bei HDR wird der PQ-Wert zuerst je Farbkanal in Licht zurückgerechnet und dann die Helligkeit in cd/m² interpoliert.

| Feld im Bericht | Bedeutung |
| --- | --- |
| `log_rmse` | Wurzel des mittleren quadrierten Unterschieds von `log₂(Y + 0,01)` zur Referenz. Die Konstante dämpft die Wirkung sehr dunkler Stellen. |
| `temporal_log_rmse` | Entsprechender Wert für Änderungen dieses Fehlers von einem Bild zum nächsten am gleichen Oberflächenpunkt. |
| `nits_rmse` und `temporal_nits_rmse` | Dieselben Vergleiche in absoluten Helligkeitseinheiten des HDR-Signals vor der Videokodierung. |
| `bias_nits` | Mittlere vorzeichenbehaftete Abweichung zur Referenz. |
| `seconds` | Median der gemessenen Bildzeiten ohne erstes Bild. Enthält gewählte Wartezeiten und kann durch andere Prozesse beeinflusst werden. |

Eine echte Glanzwanderung erscheint auch in der Referenz. Erst der verbleibende Unterschied geht in die zeitliche Messung ein. Im Einzelbericht ist es die höher abgetastete Referenz des eigenen Laufs. Im direkten Vergleich ist es für beide Verfahren die gleiche Referenz aus B. Auch darin können Rauschen und systematische Fehler stecken. Prüfe daher die Standbilder, die Bewegung und gegebenenfalls eine unabhängige Lichtberechnung. Das SDR-Vorschaubild im Browser ersetzt keine Sichtung auf einem HDR-Display.

Für eine Gegenprobe vertausche A und B, passe die Beschriftung an und schreibe in eine neue Datei. Dadurch wechselt die gemeinsame Referenz. Prüfe, ob sich die Reihenfolge nach Bildfehler und Unruhe auch dann bestätigt. Die hohen Abtastraten werden nur für sieben mittlere Bilder gerechnet. Außerhalb dieses Bereichs ist die Sichtung qualitativ.
