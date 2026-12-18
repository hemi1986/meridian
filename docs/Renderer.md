# Bildberechnung und Kontrolle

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

## Wahl des indirekten Lichts

- `--gi baked` nutzt die vorberechnete diffuse Lösung. Sie eignet sich gut bei stillen Sets mit bewegter Kamera. Bewegliche Teile werden für ihren eigenen Baum in der Ausgangslage gebacken. Ihr Einfluss auf die entfernte Umgebung bleibt dabei angenähert.
- `--gi hybrid` ist die Voreinstellung. Sie korrigiert im Bereich bis 3,5 Meter den Kontakt mit anderen Körpern durch Strahlen gegen deren aktuelle Pose. Im Weltraumfilm hilft das nah an Flansch und Greifern.
- `--gi path` berechnet zusätzlich das diffuse Licht aus sichtbaren Oberflächen in der aktuellen Geometrie pro Stichprobe mit bis zu zwei diffusen Reflexionen. Das hilft bei bewegten Teilen vor einer beleuchteten Wand. Der Modus erfordert mehr Samples gegen Rauschen. Direkte Sicht, Materialauswertung, Reflexionen, Verdeckung und Filterung bleiben Bestandteile der eigenen hybriden Pipeline. Die Bandmaschine verwendet diesen Modus.

Der Algorithmus zielt auf überzeugende Videobilder bei reproduzierbarer Zeit. Geometrische Näherungen für indirekte Oberflächen, die endliche Länge der Pfade und die Materialmodelle begrenzen die physikalische Genauigkeit. Für ein sich bewegendes großes Licht oder eine wechselnde Tageszeit müsste sich auch die vorberechnete Beleuchtung ändern. Bei animierten Skins verändert sich die sichtbare Oberfläche in jeder Teilzeit. Der statische Lichtcache beschreibt hier die Startpose. Nutze für starke Verformung und wechselnden Kontakt `--gi path`.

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

Das Verfahren schätzt die Lichtverteilung auf sichtbaren Flächen. Dünne Ohren im Gegenlicht, verdeckte Partien und verschiedene Oberflächen mit ähnlichen projizierten Radien sind Grenzfälle. Für die Durchleuchtung eines Volumens wäre eine zusätzliche Lösung nötig.

Bei Fasern bestimmt die erste UV-Achse die Richtung zweier unterschiedlich breiter Glanzlichter. Die klare Deckschicht prüft den reflektierten Strahl gegen die Flächenleuchten und testet die Sichtbarkeit im Raum. So wandert etwa ein Reflex auf einer gewölbten Linse mit Kamera und Objekt. Für diese Effekte werden ausschließlich Geometrie, Material und Licht der Szene gebraucht.

## Bewegte Aufnahmen und Figuren

Die [Eingabe für Figuren](Figuren.md) entscheidet, welche Größen sich während der Verschlusszeit ändern.

- Für `library.plate@1` liest `plate.py` das zeitlich passende Bild und die optionale Tiefe per geprüftem Dateizugriff. Das Relief verschiebt ein Gitter entlang der Aufnahmestrahlen. Tangenten aus der Nachbarschaft liefern die Normalen. Jedes Quellbild behält seine eigene Bewegungsunschärfe. Die Filmkamera und die Welt bewegen sich während der Belichtung weiter. Die RGB-Werte werden in lineares Licht überführt, vor dem Filtern mit Alpha multipliziert und nach der Tiefenprüfung gegen den Vordergrund eingeblendet. Derselbe Linsenpunkt, dieselbe Blende und dieselbe Farbverarbeitung gelten für Szene und Aufnahme.
- Für sekundäre Strahlen verwendet das Studio die aktuelle Dreiecksgeometrie. Pro Dreieck tastet es die Farbe und die Belegung im Schwerpunkt ab. Alpha über 0,48 zählt dort als belegt. Das ist eine Näherung für Reflexion, indirektes Licht und Schatten. Filigrane Kanten erfordern ausreichend Gitterzellen. Im Kameraweg erhält `plate.frag` die kontinuierliche Transparenz der Farbtextur. Der Ausgangston ist bereits beleuchtet. Einstellbare Korrekturen berücksichtigen Flächenleuchten, Sonne, Schatten aus der Umgebung und Kantenlicht. Eine rückseitige Ansicht existiert bei dieser Darstellung nicht.
- Fenster in `environment.panes` und Aufnahmen werden nach Entfernung sortiert. Plane diese transparenten Schichten räumlich getrennt. Für komplexe Überkreuzungen und echte Brechung reicht die Sortierung ganzer Flächen nicht aus. Das Fenster zeigt Reflexionen gemäß Position, Sichtwinkel und Rauheit.
- Für `library.actor@1` wertet `skin.py` die Animationskanäle einschließlich Morph-Gewichten zu Bruchteilen eines Frames aus. Ausdrücke überschreiben einzelne Gewichte. Die Methode addiert Formdeltas vor der linearen Mischung der Gelenktransformationen. Die Gelenkanker für Kamera und Requisiten folgen derselben Pose. `deformation.py` aktualisiert die Dreiecke und die Grenzen der räumlichen Suche, ohne den Baum bei jeder Pose neu aufzubauen. Auch bewegte Oberflächen werfen im aktuellen Zustand Schatten. Für maskierte GLB-Materialien gilt der Alphatest sowohl bei der Tiefenprüfung als auch in der Strahlverfolgung.
- Die vorberechnete Beleuchtung enthält keine vollständige Pose für jeden Zeitpunkt. Beurteile für bewegte Motive auch `--gi path`. Für einen Vergleich unterschiedlicher Quellen halte Kamera, Licht, Belichtung, Bildfolge, Maßstab und Qualitätsparameter gleich. Die Dynamik eines in SDR aufgenommenen Gesichts bleibt auch in einem PQ-Master begrenzt.
