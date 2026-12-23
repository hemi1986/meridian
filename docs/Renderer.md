# Bildberechnung und Kontrolle

Für die Abnahme von Materialänderungen gibt es eine [Lichtprobe mit drei Beleuchtungen](Lichtprobe.md). Für die Nachbearbeitung kannst du [Filmkanäle als Mehrkanal-EXR](Filmkanaele.md) ausgeben, im Browser abstimmen und auf der CPU neu mischen.

## Herkunft

Der Offline-Renderer führt Geometriebau, die Raumaufteilung per Bounding Volume Hierarchy (BVH) und den Lichttransport der Freizeitpark-Engine aus `work/src` weiter. Die Weiterentwicklung liegt eigenständig in `meridian`. Sie nutzt einen lokalen OpenGL-Kontext über ModernGL und eigene Shader. Das frühere Browser-Spiel bleibt erhalten. Der Browser dient dem Studio für die spätere Sichtung. Der Render selbst benötigt weder Browser noch Blender.

## Was wird wann berechnet

| Schritt | Wiederverwendbare Daten | Pro Einstellung, Bild oder Teilzeit |
| --- | --- | --- |
| Geometrie | Pro Objektgenerator, Parametern, Seed und dessen Code eine triangulierte Form | Transformationen über die absolute Zeit |
| Beschleunigung | Statische Geometrie im Weltraum, pro beweglichem Bauteil ein Baum in lokalen Koordinaten | Inverse Transformationen und Grenzen der bewegten Körper |
| Diffuses Licht | Vorberechnete hemisphärische Pfade pro Vertex, lokale Abschattung, Flächenleuchten und bis zu zwei diffuse Reflexionen | Im Standardmodus zusätzlicher Lichtkontakt zwischen benachbarten Körpern |
| Sicht und Sonne | Material- und Oberflächenkarten | Tiefenpass, direkte Schattenstrahlen, Glanz, gerichtete Reflexionsstrahlen und Sonnenfläche |
| Kamera | Spline-Kurven und subpixelgenaue Stichproben | Schärfeebene, Blendenposition, Verschlusszeit, Kamerapose und mitbewegte Geometrie |
| Erde | Globale Farb- und Wolkenkarten samt Auflösungsstufen | Kugelschnitt aus der Kamera, Atmosphäre, Tag-Nacht-Übergang, Wolkenversatz und Längendrift |
| Film | Reproduzierbare Gewichtung und feste Ausgabeprofile | Akkumulation in Fließkomma, Lichthöfe, Randabfall, Tonwerte und Korn |

Der Vorlauf in `shaders/bake.comp` wählt Richtungen passend zum Kosinus der Flächennormale und prüft an Treffpunkten die Sicht auf Sonnenlicht und Lichtkarten. Die Pfade laufen gegen die Dreiecke aus `bvh.py` und `shaders/rays.glsl`. Das Fernlicht der Erde nutzt eine gerichtete Füllung. Es ist eine Näherung des Lichts der gesamten Scheibe. Die hochaufgelöste Planetendarstellung wird separat berechnet.

## Nacht, Bewegungslicht und Regen

Die [Tankstelle](../fixtures/laststop/lark.yaml) kombiniert drei Arten von Licht. Die Geometrie der Leuchtstoffröhren bleibt sichtbar. Zu den Röhren gehören rechteckige Lichtquellen für den Asphalt und die Säulen. Die beiden Scheinwerfer sitzen an Anschlüssen des fahrenden Wagens.

- `environment.panels` nimmt bis zu 16 Rechtecke auf. Bei `attach` sind `pos` und `aim` lokal zum Objekt oder Anschluss angegeben. `cone_deg: [46, 19]` begrenzt den Lichtkegel horizontal und vertikal mit vollen Öffnungswinkeln. `specular` dämpft den Glanz der Hilfsfläche zwischen 0 und 1. Das vermeidet einen zweiten hellen Kasten neben einem reflektierten Glühdraht.
- `circuits` trennt bis zu vier schaltbare Gruppen. `objects` ordnet die leuchtenden Maschen zu, `panel.circuit` die zugehörigen Lichtquellen. Die diffuse Vorberechnung speichert für jeden Schaltkreis einen getrennten Lichtanteil. Die Kamera mischt die Beiträge mit dem aktuellen Pegel. Auch die sichtbare Emission und Reflexion werden geschaltet. Ein im Raum fahrender Scheinwerfer wird nicht an der Startposition in den Boden eingebacken. Ein starr befestigtes Licht kann an seinem eigenen starren Träger vorberechnet werden.
- `reflected_lights: true` prüft am reflektierten Treffer die lokale Beleuchtung einschließlich der Schatten. Das kostet weitere Strahlen. Besonders gut ist der Unterschied auf nassem Boden und Chrom zu sehen. `denoise` von 0 bis 1 gewichtet eine räumliche Rekonstruktion anhand der Streuung der Abtastungen vor der SDR- und PQ-Ausgabe. Kontrolliere Schrift, feine Kanten und Flimmern in Bewegung. Der Filter benutzt keine vorherigen Frames.

Ein möglicher Ausschnitt aus `environment` mit Regen in einem begrenzten Teil des Sets ist

```yaml
rain:
  center: [0, 4, 0]
  size: [36, 11, 34]
  wind: [0.72, -0.19]
  speed: 7.7
  mm_per_hour: 38
  scattering: 3.2
  wetness: 0.95
  resolution: 2048
```

`wind` gibt die Geschwindigkeiten in X und Z an, `speed` die Fallgeschwindigkeit in m/s. Die Tiefenkarte in Fallrichtung berücksichtigt Geometrie, bewegliche Objekte und die separaten Scheiben. `resolution` von 512 bis 4096 in Zweierpotenzen bestimmt die räumliche Genauigkeit. Bei feinen Dachrändern erst die Ausdehnung des Regengebiets prüfen. Ein kleines Vordach in einem riesigen Regengebiet belegt zu wenige Texel.

Bei `rain.offset_s` über null beginnen fallende Tropfen, ihr Abprall, Ringe und Strömung auf dem Asphalt sowie laufende Tropfen auf Scheiben später in derselben deterministischen Folge. Die Zeit gilt in Sekunden. Wind, Raum, Seed und Auflösung gehören zum Aufbau. Die Regentextur wird für die aktuelle Geometrie neu bestimmt. Die [Folgeproduktion](Szenenbau.md) kann die Zeit aus `stage.json` übernehmen. Der Setbesuch nutzt den Versatz in seiner vereinfachten Darstellung.

Sprühnebel und Druckspuren der Reifen werden aus den letzten Radstellungen berechnet. Dieser Bewegungsverlauf wird bei einem neuen Projekt nicht übernommen. Ein Anschluss im Bremsvorgang braucht daher dieselbe Produktion oder eine eigene Anfahrt. Der Versatz verändert weder die lokale Zeitleiste der Figuren noch die der übrigen Partikel.

Die sichtbare Streuung der Tropfen und die Nässe der Flächen lassen sich getrennt dosieren. Die Niederschlagsrate steuert die Menge des dargestellten Regens. Der Aufwand ist auf 320.000 Streifen pro Abtastung begrenzt. Die optische Darstellung approximiert Tropfengröße, Verschlusszeit, Schärfentiefe und Spritzkontakt. Auf dünnen Scheiben kann `beads` zusätzlich Tropfen abbilden. Für die Oberflächen von Straße und Karosserie sind die verwendeten Materialien entscheidend.

Für bis zu 32 Radkontakte unter `rain.wakes` gib `attach`, einen lokalen Mittelpunkt `pos`, `radius` und `width` in Metern an. Der Bezugspunkt sitzt am ungedrehten Radträger. Das Studio tastet den Weg bei 120 Hz ab. Ein kurzer Verlauf der Positionen verdrängt den Wasserfilm am Boden. Vorher abgegebene Tropfen fliegen nach dem Bremsen weiter. Der Zustand lässt sich in beliebiger Bildreihenfolge aus der Animation berechnen. Das Verfahren setzt einen annähernd ebenen Boden voraus. Einen gerichteten Wasserlauf aus einem Leck beschreibt [`runoff`](Wasserwerk.md).

## Beschichtete Formteile

Für Lack, Emaille, Chrom und Gummi unterstützt der Renderer [lokal verankerte Materialien](Formteile.md#flächen-zuweisen). Der Bauplan kann bestimmte Flächen mit `finish_map` neu belegen. `kit.slab@1` erhält eigene Kanäle für Öl und Reifenspuren. Der [Ablauf](Formteile.md#was-bei-der-aufnahme-noch-gerechnet-wird) trennt vorher berechnete Formen und Flecken von den blickabhängigen Reflexionen.

## Oberflächen des Wasserwerks

`textures.wear_field` erzeugt pro Szenen-Seed eine wiederverwendbare Karte aus örtlichen Materialschwankungen, Kratzern und zwei Höhenableitungen. Für jedes Objekt bleiben seine ursprünglichen metrischen Koordinaten erhalten, auch wenn Meridian mehrere feste Teile zu einem Netz zusammenfasst. Der Shader `industrial.glsl` liest die Karte aus drei Richtungen. Kanten, Einbuchtungen, Werkzeugspuren und die Ausrichtung einer Fläche beeinflussen die Mischung von Lack, Grundierung, blankem Metall und Korrosion. Die Wahl der Oberfläche steht bei `kit.solid@1` und `kit.panel@1` in `params.surface`.

Die indirekte Beleuchtung verwendet die mittleren diffusen Anteile der Werkstoffe. Beim Rendern berechnet Meridian für jede sichtbare Stelle die lokale Rauheit, die veränderte Oberflächennormale und den Metallanteil. Die vorhandenen feuchten Stellen in `room.works@2` liegen fest im Bodenkoordinatensystem. Ihre Spiegelung folgt dem Blickwinkel. `environment.runoff` reserviert bei Bedarf einen Bereich für [fließendes Wasser](Wasserwerk.md) mit eigener Geometrie und zeitabhängiger Oberfläche. Bei den Fliesen und Ziegeln entsteht der Fugeneindruck über die Schattierung. Das Entwässerungsgitter, die Rippen, Schrauben und Ventilöffnungen bestehen aus Dreiecken.

Die optionale Luftbox `environment.haze` integriert zwei Punkte je Kamerastrahl und Teilbild zwischen Eintritt und erster Oberfläche. Die Punkte folgen der abgeschnittenen exponentiellen Verteilung der optischen Tiefe. Schattenstrahlen zur Sonnenscheibe berücksichtigen feste und bewegliche Geometrie. Der Pass kombiniert das gestreute Licht und die verbleibende Transmission in linearem HDR vor Belichtung und Filmkurve. [Volumenschatten und Funkenlicht](Partikel.md) wirken auf die direkte Beleuchtung und ändern den GI-Cache der Geometrie nicht.

Für `environment.panes` aktiviert `wired: [Spalten, Reihen]` Drahtglas mit Schlieren, Randablagerungen und unterschiedlich matten Feldern. Die Gitterlinien werden über die projizierte Pixelbreite gemittelt. Die Scheiben beeinflussen Kamerastrahlen. Die festen Rahmen werfen Schatten. Das feine Drahtgeflecht, die Rückstände und die Scheiben gehen nicht in die indirekte Beleuchtung ein.

[Klarlack auf GLB-Modellen](Klarlack.md) kann einen eigenen Glanz über einer rauen Grundfläche tragen. Die Beschichtung beeinflusst auch die sichtbare Eigenemission. Für eine Prüfung an einem Instrument vergleiche die Lichtkante und das Leuchten im selben [EXR](Filmkanaele.md).

## Bepflanzung im Straßenraum

Ein Blatt besteht aus gefalteten Dreiecken mit eigener Mittelrippe und einer zweiten, feineren Aderstruktur im Material `LEAF` (29). Der Filmshader blendet diese Details unterhalb der Pixelgröße aus. Bei Gegenlicht prüft er von der sonnenzugewandten Seite aus die freie Sicht zur Sonne. Das durch dieses Blatt gefilterte Sonnenlicht trägt zur sichtbaren Rückseite bei. Andere Blätter werfen dabei und beim Vorberechnen des indirekten Lichts undurchlässige Schatten. Der Effekt simuliert einen einzelnen Durchgang durch ein Blatt.

Bei `BARK` (30) folgen die Furchen dem Umfang und der Länge des Astes. Die Geometrie bleibt während einer Fahrt fest. Bewegungen in der Kontrollspur ergeben sich hier aus der Kamera. Wind auf Partikelquellen bringt die Pflanzen nicht zum Schwingen. Der [Fundus](Fundus.md) beschreibt die Parameter.

## Wahl des indirekten Lichts

- `--gi baked` nutzt die vorberechnete diffuse Lösung. Sie eignet sich gut bei stillen Sets mit bewegter Kamera. Bewegliche Teile werden für ihren eigenen Baum in der Ausgangslage gebacken. Ihr Einfluss auf die entfernte Umgebung bleibt dabei angenähert.
- `--gi hybrid` ist die Voreinstellung. Sie korrigiert im Bereich bis 3,5 Meter den Kontakt mit anderen Körpern durch Strahlen gegen deren aktuelle Pose. Im Weltraumfilm hilft das nah an Flansch und Greifern.
- `--gi path` berechnet zusätzlich das diffuse Licht aus sichtbaren Oberflächen in der aktuellen Geometrie pro Stichprobe mit bis zu zwei diffusen Reflexionen. Das hilft bei bewegten Teilen vor einer beleuchteten Wand. Der Modus erfordert mehr Samples gegen Rauschen. Direkte Sicht, Materialauswertung, Reflexionen, Verdeckung und Filterung bleiben Bestandteile der eigenen hybriden Pipeline. Die Bandmaschine verwendet diesen Modus.

Der Algorithmus zielt auf überzeugende Videobilder bei reproduzierbarer Zeit. Geometrische Näherungen für indirekte Oberflächen, die endliche Länge der Pfade und die Materialmodelle begrenzen die physikalische Genauigkeit. Für ein sich bewegendes großes Licht oder eine wechselnde Tageszeit müsste sich auch die vorberechnete Beleuchtung ändern. Bei animierten Skins verändert sich die sichtbare Oberfläche in jeder Teilzeit. Der statische Lichtcache beschreibt hier die Startpose. Nutze für starke Verformung und wechselnden Kontakt `--gi path`.

Bei schmalen Röhren und kleinen Lichtquellen kann `environment.sample_emitters: true` die Streuung des indirekten Lichts senken. Plane zusätzliche Sichtprüfungen ein. Vergleiche mit der [Probe im Nachtarchiv](Leuchtflaechen.md).

## Unterbrochene Lichtberechnung

Für die Wiederverwendung einer fertigen Lichtkarte zählt der Inhalt der Lichtrechnung. Meridian prüft Positionen und Normalen der Empfänger, Strahlbaum, Dreiecke, Lichtkreise, Masken, Ausrichtung, Lichtquellen, Pfadzahl, Rechenkern und Gerät. Eine geänderte Beschreibung eines Bauteils kann eine neue Geometrieprüfung auslösen. Bleiben die Eingaben der Lichtrechnung identisch, darf der Renderer die Lichtkarte weiterverwenden. Der Prüfschlüssel für ein ganzes Filmbild enthält zusätzliche Angaben wie den Kameraweg und das sichtbare Material. Die erste Berechnung nach dem Umstieg auf dieses Schlüsselformat benötigt einen neuen Lichtdurchlauf.

Beim Speichern schreibt Meridian zuerst die vollständigen Daten in eine temporäre Datei im Zielordner. Blockiert ein Windows-Leser kurz das Ersetzen des letzten Standes, folgen bis zu sechs weitere Versuche mit insgesamt höchstens 1,26 Sekunden Wartezeit. Bleibt die Sperre bestehen, meldet der Aufruf den Fehler. Die bisherige Datei bleibt erhalten.

Bei einem Abbruch während der indirekten Beleuchtung starte denselben Befehl mit demselben Cache erneut. Das gilt auch für `bake`, `frame`, `passes` und die Filmproduktion. Sobald für ein Modell mehr als eine Rechenladung nötig ist, sichert das Studio die bereits fertig summierten Blöcke unter `light/.parts` im Cache. Enthält ein Block mehrere langsame Durchgänge, wird nach einem abgeschlossenen Durchgang auch die Zwischensumme gesichert, sobald mindestens vier Sekunden seit der letzten Sicherung verstrichen sind. Ein einzelner aktiver Aufruf des Grafiktreibers kann länger dauern.

Jeder Punkt sammelt wie bisher 64 Strahlen pro Durchgang in derselben Reihenfolge mit 32-Bit-Fließkommazahlen. Ein Zwischenstand gilt nur für dieselbe Lichtrechnung, denselben Shader, Treiber, Gerätetyp, dieselben Abmessungen, denselben Block und dieselbe Zahl von Durchgängen. Vor Verwendung prüft Meridian Größe, Fortschritt, gültige Zahlen und den an diese Daten gebundenen SHA-256-Wert. Fehlerhafte Blöcke werden neu berechnet. Nach dem vollständigen Schreiben der Lichtkarte samt Prüfsumme entfallen die zugehörigen temporären Blöcke.

Für eine große Lichtkarte können kurzzeitig ungefähr zwei Kopien auf dem Datenträger liegen. Bei abgebrochenen Rechnungen bleiben die gesicherten Teile bis zur Wiederaufnahme im Cache. Der Fortschritt im Fehlerausgabestrom zählt berechnete und wiederverwendete Blöcke. Der Maschinenbericht und der Bildinhalt enthalten keine laufzeitabhängigen Zeitstempel aus der Wiederaufnahme. Die Aufnahme eines einzelnen Filmframes beginnt nach einem Abbruch weiterhin mit der ersten Kameraprobe.

## Unterbrochene Belichtung

Bei einem langsamen Einzelbild kann Meridian die bisherige Belichtung auf die Platte schreiben. Ein Beispiel für eine Szene mit bewegtem Zeiger und HDR-Ausgabe im [Softwarebetrieb](Softwarebetrieb.md) unter Windows folgt hier. Die erste Zeile startet die Aufnahme. Verwende die zweite nach einem Abbruch.

```powershell
.\studio.cmd --llvmpipe render fixtures/gauge.yaml --frames 3 --height 540 --samples 24 --rays 64 --atlas 1024 --hdr --checkpoint-samples 4 --json
.\studio.cmd --llvmpipe resume fixtures/gauge.yaml --frames 3 --height 540 --samples 24 --rays 64 --atlas 1024 --hdr --checkpoint-samples 2 --json
```

`--checkpoint-samples N` speichert jeweils nach N weiteren Proben ab Bildbeginn die lineare RGBA-Summe in voller 32-Bit-Genauigkeit. N darf zwischen 1 und 255 liegen. Nach der letzten Probe wird direkt das fertige Bild geschrieben. Ein Wert von 4 bei 24 Proben führt also zu fünf Zwischenspeicherungen. Ein Speicherintervall ab der Zahl der Proben erzeugt keine neue Zwischensumme. Ohne den Schalter arbeitet die Aufnahme nur mit fertigen Bildern. Die gesonderte Sicherung der Lichtblöcke läuft unabhängig davon.

Wiederhole nach einer Pause denselben Filmauftrag im selben Cache mit aktiviertem Schalter. Du kannst das Intervall ändern. Bildformat, Kamera, Szene, Zeit, Licht, Gerät, Treiber und Qualität müssen zusammenpassen. Meridian prüft den Bildschlüssel, die Gerätekennung, Maße, Probenzahl, Dateigröße, endliche Werte und eine SHA-256-Prüfsumme über Kopf und Puffer. Nach dem Laden setzt die nächste Probe mit ihrer ursprünglichen Nummer und Zeit auf der unveränderten Summe auf. `--force` beginnt die ausgewählten Bilder wieder bei Probe eins.

Die Datei unter `samples/<Schlüssel>/<Bild>.msum` zählt bei `status` weiterhin als fehlendes Bild. Beim Film verschwindet sie nach dem Schreiben von PNG, gegebenenfalls PQ-Daten und gültigem Beleg. Für `frame` ist die fertige Datei maßgeblich. Eine unvollständige oder falsche Summe wird übersprungen. In der JSON-Antwort zeigt `sample_cache` das Intervall `every`, die Anzahl der gespeicherten Stände `saved`, die verworfenen Eingaben `ignored` sowie `restored_frames` und `restored_samples` aus diesem Aufruf.

Der Schalter gilt für `frame`, `run`, `produce`, `render`, `resume`, `preview` und `anchors`. Die gleichzeitigen [Filmkanäle](Filmkanaele.md) haben weitere Puffer und bleiben ausgenommen. Die Sicherung erfordert eine Rückleseoperation und 16 Byte je Pixel zuzüglich 92 Byte pro Datei. Bei 1920 × 1080 sind das rund 31,6 MiB je Stand. Beim atomaren Ersetzen können zwei Stände gleichzeitig Platz belegen. Wähle das Intervall nach der Dauer einer Probe und dem verfügbaren Speicher. Bei kurzen GPU-Bildern ist der Zeitaufwand der Sicherung oft größer als der Gewinn durch eine Wiederaufnahme.

## Auf Anforderung pausieren

Eine externe Regie kann Renderzeit in kleinen Abschnitten vergeben. Dieses Beispiel berechnet zwei HDR-Bilder. Pro Aufruf werden höchstens vier neue Einheiten gestartet.

```powershell
.\studio.cmd render fixtures/gauge.yaml --frames 3,4 --height 144 --samples 5 --rays 128 --atlas 1024 --hdr --work-limit 4 --pause-file .work/halten --json
```

- Eine Einheit ist ein Durchgang mit 64 GI-Pfaden für bis zu 8192 Vertices oder eine Kameraprobe eines Bildes. Bereits gespeicherte Ergebnisse zählen nicht. Die Kosten einer Einheit hängen von Szene und Auflösung ab. `--gpu-duty` kann zusätzlich die Rechenzeit verteilen.
- `--work-limit N` gilt für den gesamten Aufruf über alle Sets und Formate. N muss eine positive ganze Zahl sein. Ist die letzte Einheit genau die letzte benötigte, schließt das Studio den Auftrag ab.
- `--pause-file PFAD` kann auch allein stehen. Der Aufrufer legt das Signal an und entfernt es bei Freigabe. Bereits beim Start prüft Meridian, ob es existiert. Dann folgen Prüfungen vor dem Öffnen des Grafikgeräts und vor jeder Einheit. Das Studio liest weder den Inhalt noch verändert es die Datei. Relative Pfade beginnen im Aufrufordner.
- `--min-free-mib N` prüft den verfügbaren physischen Arbeitsspeicher. Unterhalb von N MiB startet keine weitere Einheit. Der Wert muss eine positive ganze Zahl sein.
- Die laufende Einheit darf fertig werden. Das Studio schreibt bei einer angeforderten Pause die bisherige Summe auf die Platte und gibt den Grafik-Kontext frei. Vorbereitungen auf der CPU und die Endkodierung können länger dauern. Für harte Prozessabbrüche ist zusätzlich `--checkpoint-samples` sinnvoll.

Bei Exitcode 75 zeigt `reason` den Auslöser `pause_file`, `work_limit`, `low_memory` oder `memory_unavailable`. `phase` ist `startup`, `context`, `irradiance` oder `exposure`. `next` nennt bei der Lichtberechnung `mesh`, den ersten Vertex `start`, `batch_pass` und `passes`. Bei der Belichtung nennt es `shot`, `frame`, `sample` und `samples`. Die Zählung der Proben und Durchgänge beginnt bei eins. Frames und Vertices beginnen bei null. `work` enthält `limit`, `used`, `irradiance` und `exposure`. `sample_cache.every` ist ohne regelmäßige Sicherung `null`.

Warte auf die nächste Freigabe. Wiederhole dann den Aufruf mit unverändertem Projekt, Grafikgerät, Cache und Bildprofil. Behalte mindestens eine der Optionen `--work-limit`, `--pause-file`, `--min-free-mib` oder `--checkpoint-samples` bei, damit eine angefangene Belichtung geladen wird. Das Budget darf sich ändern. `--force` verwirft den bisherigen Fortschritt der gewählten Bilder bei jedem Aufruf. Vermeide diesen Schalter bei einer Folge kurzer Zeitfenster. Für eine vollständige Neuberechnung über mehrere Fenster eignet sich ein neuer `--cache`-Ordner.

Die drei Pausenoptionen gelten für `bake`, `frame`, `preview`, `anchors`, `render`, `resume`, `run` und `produce`. Bei aktivierter Pausensteuerung wird der Schreibvorgang pro Bild abgewartet. So ist vor der Rückgabe einer Pause auch eine fehlgeschlagene Speicherung bekannt.

### Arbeitsspeicher für ein anderes Projekt freihalten

Bei einem parallelen Videoschnitt kann das Studio zum Beispiel bei weniger als 6 GiB verfügbarem RAM pausieren.

```powershell
.\studio.cmd render fixtures/gauge.yaml --frames 3,4 --height 144 --samples 5 --rays 128 --atlas 1024 --hdr --min-free-mib 6144 --json
.\studio.cmd resume fixtures/gauge.yaml --frames 3,4 --height 144 --samples 5 --rays 128 --atlas 1024 --hdr --min-free-mib 6144 --json
```

Der zweite Aufruf ist für den Fall gedacht, dass der erste mit Exitcode 75 aufhört und später wieder ausreichend RAM verfügbar ist. Wähle den Schwellwert so, dass noch Platz für die laufende Einheit und für das Sichern des Zwischenstands bleibt. Die Kontrolle bindet keinen Speicher und begrenzt weder den VRAM noch die Auslastung der Grafikkarte. Für eine ausdrückliche Unterbrechung durch eine andere Anwendung verwende zusätzlich `--pause-file`.

- `work.memory.min_free_mib` ist der gewünschte Schwellwert. Bei genau diesem Wert darf die Arbeit weitergehen.
- `available_mib` ist der letzte Messwert, `lowest_mib` der kleinste gültige Wert seit Aufrufbeginn und `checks` die Zahl der Leseversuche. Die Werte werden auf ganze MiB abgerundet. Ohne den Schalter entfällt diese Messung.
- Das Studio prüft beim Start, vor dem Öffnen des Grafikgeräts, vor der nächsten Einheit und gegebenenfalls in den Wartezeiten von `--gpu-duty`. Auch ein kurzer Engpass während einer Wartezeit löst vor der nächsten Einheit `low_memory` aus. Ist der Auftrag schon fertig, wird er regulär abgeschlossen.
- Bei `memory_unavailable` enthält `work.memory.error` die Ursache. Prüfe erst das Betriebssystem und die Datenquelle. Ein unlesbarer Messwert gibt keinen weiteren Arbeitsabschnitt frei.
- Windows liefert [ullAvailPhys](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/ns-sysinfoapi-memorystatusex). Unter Linux liest das Studio [MemAvailable](https://docs.kernel.org/filesystems/proc.html) aus `/proc/meminfo`. Linux schätzt den ohne Auslagerung nutzbaren Speicher. Beide Werte können sich zwischen den Messzeitpunkten ändern. In Containern kann das Limit für den einzelnen Prozess niedriger sein.

Ein anderer Agent kann den Schwellwert je Aufruf verändern. Er gehört wie das Arbeitslimit zur Ausführung und beeinflusst den Inhalt der Bilder und die Gültigkeit gespeicherter Proben nicht. Meridian startet nach einer Pause keinen eigenen Hintergrundprozess.

## Profile

| Profil | Querformat | Bildsamples | Pfade pro Vertex | maximale Kartenbreite für den Planeten |
| --- | --- | --- | --- | --- |
| `draft` | 640 × 360 | 2 | 64 | 2048 |
| `preview` | 1280 × 720 | 4 | 128 | 4096 |
| `master` | 1920 × 1080 | 16 | 256 | 8192 |
| `uhd` | 3840 × 2160 | 16 | 512 | 8192 |

Für ORBITAL wurden die Standardwerte auf 48 Samples und 512 Pfade in Full HD sowie auf 64 Samples und 768 Pfade in UHD erhöht. `--portrait` vertauscht die Maße und nutzt die dafür entworfene Kamera. `--height` gibt die kurze Seite an, gerade von 144 bis 4320. `--samples` erlaubt 1 bis 256, `--rays` Vielfache von 64 bis 4096. `--shutter` gibt den Öffnungswinkel von 0 bis 360 Grad an. Der Standard sind 144 Grad. `--no-reflections` eignet sich zur Ursachenanalyse. Größere Werte und extreme Auflösungen benötigen mehr Speicher und Zeit.

Ein Tiefenpass verwirft verdeckte Fragmente vor den teuren Lichtabfragen. Für jede Probe werden Versatz im Bildpunkt, Zeitpunkt, Sonnenrichtung und Blendenpunkt in Code bestimmt. Bei 24 fps und 144° belichtet die Kamera ungefähr 1/60 s. Die Abtastung bleibt an der jeweiligen Schnittgrenze. Ein einzelnes Bild kann unabhängig vom vorigen berechnet werden. Zeitliche Bewegungsunschärfe entsteht durch den Verlauf der Transformationen im Verschlussintervall.

## Farbe und Ausgabe

Die primären Farbwerte sind linear. Die Kamera addiert die Teilbilder in einem 32-Bit-Fließkommapuffer. `frame --out bild.exr` schreibt die belichtete lineare Summe als RGB-HALF vor den Effekten der Filmkurve. Im EXR können Werte deutlich über 1 enthalten sein. `frame --out bild.png` liefert die entwickelte SDR-Ansicht.

**SDR** verwendet eine eigene Kurve für Glanzlichter und Sättigung, danach die sRGB-Kennlinie. Die MP4 enthält H.264 mit 8 Bit 4:2:0, begrenztem Videobereich, BT.709-Primärfarben und BT.709-Matrix, mit der Transferfunktion IEC 61966-2-1 gekennzeichnet. Die Einzelclips entstehen unmittelbar aus den PNG-Folgen. Der Master übernimmt deren Bilddaten ohne zweiten Kompressionsdurchgang.

**HDR** wird über `--hdr` beim Rendern eingeschaltet. Ein eigener Ausgang des Film-Shaders verarbeitet die lineare Summe vor der SDR-Kurve, rechnet auf lineare BT.2020-Primärfarben um und entwickelt auf ein virtuelles Ziel mit 1000 cd/m² Spitze. Ein linearer neutraler Wert von 1 entspricht ungefähr 203 cd/m². Es folgen die PQ-Kennlinie, 16-Bit-Zwischenwerte, 10-Bit-Quantisierung, begrenzter Y′CbCr-Bereich, mittig abgetastete 4:2:0-Farbdifferenz und HEVC Main 10. Spitzen- und Bildmittelwerte werden am unkomprimierten Signal vor der Videoquantisierung bestimmt. Die Metadaten beschreiben das virtuelle Ziel. Monitor, Betriebssystem und Player müssen HDR tatsächlich aktivieren. Eine HDR-Abnahme am kalibrierten Monitor steht separat an.

**Ton** wird im Schnitt festgelegt. `tools/score.py` erzeugt den instrumentalen Beispieltrack in 48 kHz Stereo und seine Energiekurve für `projects/orbital`. Die Geräusche an den Kontakten sind akustische Gestaltung. Die WAV-Datei ist im Beispiel enthalten. Ein erneuter Aufruf des Skripts schreibt die Spur und die Energiewerte im angegebenen Beispielprojekt neu. `mix` prüft die exakte Tonlänge und die Bildpakete vor und nach dem Hinzufügen von AAC mit 320 kbit/s. Verwende für CoreSlopper die stummen Clips.

## Prüfungen und Wiederaufnahme

```powershell
$p = 'projects\orbital'
.\studio.cmd render $p --profile preview --frames 276:336 --json
.\studio.cmd status $p --profile preview --json
.\studio.cmd review $p --profile preview --frames 276:336 --json
.\studio.cmd sheet $p --profile preview --frames 276,287,288,306,324,335 --out .work\kupplung.jpg --json
.\studio.cmd run $p --profile preview --out .work\film --json
```

`render` oder `resume` mit einem Teilbereich füllt den Cache und meldet `complete: false`. `run` mit dem gesamten Bereich stellt die Lieferung fertig. `--strict` macht Prüfwarnungen bei `check` und `run` zu Sperren. Bei einer gewollten gehaltenen Einstellung kann ein Warnhinweis auf identische Bilder sachlich richtig sein. Untersuche das konkrete Ereignis. Eine vollständige Zustandsprüfung verlangt immer dieselben Profilparameter wie der Render. `sheet` arbeitet ausschließlich mit vorhandenen geprüften Bildern. Pro Kontaktblatt sind höchstens 200 Bilder möglich.

`check` prüft die Kamera an jedem Bild und in Teilschritten auf den Verbindungslinien im lokalen Objektraum. Es sucht im Bereich von 0,129 m nach Geometrie. Die Prüfung deckt Bewegungs- und Rollsprünge, den projizierten Zielpunkt sowie spezielle Bedingungen der Kupplung ab. Der Greiferpfad wird kontinuierlich gegen beide angrenzenden Körper geprüft. Die 32 Paare im Beispiel entsprechen zwei Ports, acht Greifern pro Port und zwei beteiligten Körpern. Diese Tests bilden keine universelle Starrkörperphysik.

`review` kontrolliert Bilddateien mit Hash, Mittelwert, Helligkeitsverteilung und Abweichungen zwischen benachbarten Bildern innerhalb jedes Shots. Die Prüfung erkennt viele technische Fehler, die semantische Prüfung bleibt beim Agenten. `tools/compare_edits.py` kann bei einer geraden Aneinanderreihung zweier Filme alle Bilder auf einer reduzierten RGB-Prüffläche von 224 × 126 und die Tonlage in der Originalabtastrate vergleichen. Titel, Logos oder ein anderer absichtlicher Schnitt brauchen andere Kriterien.

Der Cache liegt unter `.meridian` oder dem explizit gewählten `--cache`. Er wird nach Geometrie, Strahlbeschleunigung, Beleuchtung, Shots und Videoexport getrennt. Wird nur die horizontale Kamera einer Einstellung geändert, können andere Einstellungen und die Hochformatkamera gültig bleiben. Ein unverändert kopiertes Rezept ist auf derselben getesteten Umgebung reproduzierbar. Abweichende Treiber, GPU-Architekturen, Schriftarten und Encoder können andere Bytes ergeben. Das Studio erzwingt keine Bitgleichheit zwischen verschiedenen Maschinen.

## Licht auf importierten Oberflächen

Die optionalen [Materialwerte](Vertraege.md#optionale-oberflächeneigenschaften) wirken für statische und bewegte GLB-Dateien. Die GPU projiziert den Streuradius anhand von Abstand, Auflösung und Bildwinkel. Bei aktiver Streuung speichert sie den diffusen Lichtanteil separat. Für jede Abtastung des Verschlusses verteilt `diffuse.frag` diesen Anteil in der Bildebene. Die drei Farbkanäle nutzen unterschiedliche Reichweiten. Unterschiede im projizierten Radius schwächen den Einfluss der Nachbarn ab. Spiegelnde Details bleiben scharf.

Bei drei Millimeterwerten in `scatter_mm` projiziert das [metrische Streuprofil](Streuung.md) die Tastpunkte aus der lokalen Tangentialebene ins Kamerabild. Die zusätzlichen Flächendaten werden nur bei aktivem Profil angelegt. Im Filmkanal `diffusion` ist der Unterschied vor und nach der Streuung sichtbar.

Das Verfahren schätzt die Lichtverteilung auf sichtbaren Flächen. Dünne Ohren im Gegenlicht, verdeckte Partien und verschiedene Oberflächen mit ähnlichen projizierten Radien sind Grenzfälle. Für die Durchleuchtung eines Volumens wäre eine zusätzliche Lösung nötig.

Bei Fasern bestimmt die erste UV-Achse die Richtung zweier unterschiedlich breiter Glanzlichter. Die klare Deckschicht prüft den reflektierten Strahl gegen die Flächenleuchten und testet die Sichtbarkeit im Raum. So wandert etwa ein Reflex auf einer gewölbten Linse mit Kamera und Objekt. Für diese Effekte werden ausschließlich Geometrie, Material und Licht der Szene gebraucht.

## Bewegte Aufnahmen und Figuren

Die [Eingabe für Figuren](Figuren.md) entscheidet, welche Größen sich während der Verschlusszeit ändern.

- Für `library.plate@1` liest `plate.py` das zeitlich passende Bild und die optionale Tiefe per geprüftem Dateizugriff. Das Relief verschiebt ein Gitter entlang der Aufnahmestrahlen. Tangenten aus der Nachbarschaft liefern die Normalen. Jedes Quellbild behält seine eigene Bewegungsunschärfe. Die Filmkamera und die Welt bewegen sich während der Belichtung weiter. Die RGB-Werte werden in lineares Licht überführt, vor dem Filtern mit Alpha multipliziert und nach der Tiefenprüfung gegen den Vordergrund eingeblendet. Derselbe Linsenpunkt, dieselbe Blende und dieselbe Farbverarbeitung gelten für Szene und Aufnahme.
- Für sekundäre Strahlen verwendet das Studio die aktuelle Dreiecksgeometrie. Pro Dreieck tastet es die Farbe und die Belegung im Schwerpunkt ab. Alpha über 0,48 zählt dort als belegt. Das ist eine Näherung für Reflexion, indirektes Licht und Schatten. Filigrane Kanten erfordern ausreichend Gitterzellen. Im Kameraweg erhält `plate.frag` die kontinuierliche Transparenz der Farbtextur. Der Ausgangston ist bereits beleuchtet. Einstellbare Korrekturen berücksichtigen Flächenleuchten, Sonne, Schatten aus der Umgebung und Kantenlicht. Eine rückseitige Ansicht existiert bei dieser Darstellung nicht.
- Fenster in `environment.panes` und Aufnahmen werden nach Entfernung sortiert. Plane diese transparenten Schichten räumlich getrennt. [Scheiben mit Dicke](Glas.md) berechnen Versatz und Färbung anhand von Blickwinkel, Weglänge und der aktuellen Bildtiefe. Bei überkreuzten Schichten oder verdeckten Rückseiten fehlen die Daten für eine vollständige Rekonstruktion.
- Für `library.actor@1` wertet `skin.py` die Animationskanäle einschließlich Morph-Gewichten zu Bruchteilen eines Frames aus. Ausdrücke überschreiben einzelne Gewichte. Die Methode addiert Formdeltas vor der linearen Mischung der Gelenktransformationen. Die Gelenkanker für Kamera und Requisiten folgen derselben Pose. `deformation.py` aktualisiert die Dreiecke und die Grenzen der räumlichen Suche, ohne den Baum bei jeder Pose neu aufzubauen. Auch bewegte Oberflächen werfen im aktuellen Zustand Schatten. Für maskierte GLB-Materialien gilt der Alphatest sowohl bei der Tiefenprüfung als auch in der Strahlverfolgung.
- Die vorberechnete Beleuchtung enthält keine vollständige Pose für jeden Zeitpunkt. Beurteile für bewegte Motive auch `--gi path`. Für einen Vergleich unterschiedlicher Quellen halte Kamera, Licht, Belichtung, Bildfolge, Maßstab und Qualitätsparameter gleich. Die Dynamik eines in SDR aufgenommenen Gesichts bleibt auch in einem PQ-Master begrenzt.
