---
name: studio-generator
description: "Build missing rigid Meridian props as parameterized .kit.yaml recipes and reusable .mprop models. Nutze diesen Skill für den Geometriebaukasten, neue Requisiten und eigene Katalogrezepte."
---

# Meridian · Generatorentwicklung

<!--STUDIO_ROOT-->

## Eine fehlende Requisite aus einem Szenenauftrag bauen

Prüfe zuerst `objects.ID.parts` und den Textbeleg. Integriere zugeordnete Rollen oder Griffe ins Hauptmodell. Ein ausdrücklich angefordertes loses Teil benötigt eine eigene ID. Für Wände, Türen, Fenster, Beläge, Rohre, Heizkörper und Kabel nutze zuerst den [Architekturbaukasten](../../../docs/Grundriss.md). Das Beispiel `fixtures/rooms` benötigt keinen Projektcode.

Prüfe `kit-library --json` vor eigenem Python. `recipes` zeigt verstellbare Vorlagen, `components` die Bauteile mit Materialrollen und lokalen Anschlüssen. Bei passender Bauart nutze den Katalog `fixtures/hardware/Katalog.yaml` oder kopiere ein [Rezept](../../../docs/Bauteile.md) ins Projekt.

```powershell
python studio.py kit-library --starter cart --out Arbeit/Wagen.kit.yaml --json
python studio.py build-prop Arbeit/Wagen.kit.yaml --size width=0.90 --set swivel=19 --out Arbeit/Wagen.mprop --json
```

Mit `socket: foot-*` und `pivot: mount` hängt eine Rollendefinition an allen passenden Anschlüssen. Verbinde gleich viele Start- und Endpunkte über `links`. Prüfe `links_m` und benenne für Anker an Wiederholungen die konkrete `instance` ab null. Für Materialvarianten ordne `accents` den vorhandenen `finishes` zu. `--set` steuert Einzelmaße oder Winkel. `--size` fordert über `sizing` ein Außenmaß samt Anbauteilen. Gib es bei der Beschaffung in `props.ID.need.size_m` an. Für gekippte Posen nutze `rest_on` und kontrolliere Bodenkontakt sowie Blickrichtung. Behalte die YAML-Quelle, die gewählten Parameter und die geprüfte Ausgabe.

Öffne den [Szenenauftrag](../../../docs/Szenenauftrag.md) und `schema kit --json`. Prüfe die ID, wichtigste Einstellung, Auflage und bekannte Maße. Baue einen starren Gegenstand mit `finishes`, `parts` und `anchors`. Lege den Fuß auf y = 0, gib Gruppen gemeinsame Achsen und wiederhole Schrauben oder Streben mit `grid` oder `radial`. Verknüpfe Kameraziele mit eindeutigen Eltern. Verwende deklarierte Zahlen über `$name` für Varianten.

Für [Modellierung nach Bildern](../../../docs/Bildmodell.md) lies `schema prop-fit --json`. Bei konstanter Dicke nutze `trace` mit maßstäblicher Frontansicht. Für ein räumliches Objekt baue nur aus den Anpassungsansichten ein Startrezept. Kopple zusammengehörige Maße über `{param: breite, factor: 0.5, offset: -0.003}`. Gib in `vary` enge plausible Grenzen für kontinuierliche Maße an. Prüfe `fit-prop Vorlagen/Fit.yaml --out Modell --json` und `fit.json`. Übergib `Fitted.mprop` zur Inszenierung. Sichere `Fitted.kit.yaml` für Änderungen. Falls du die Kontrolle zur Korrektur nutzt, reserviere ein neues unberührtes Bild.

Für die [Modellbeschaffung](../../../docs/Modellbeschaffung.md) kann ein lokaler Katalogeintrag direkt ein `.kit.yaml` benennen. Verwende im Katalog die Prüfsumme des erzeugten `.mprop`. Bewahre das Rezept für Varianten separat auf. Das weiterverwendbare Modell braucht keine Python-Datei aus dem Lieferprojekt.

Nutze `build-prop Modell.kit.yaml --out Modell.mprop --json` und prüfe `lower`, `upper`, `size_m`, `anchors` sowie die Anzahl der Instanzen. Für eine Variante ergänze z. B. `--set tilt=5` und wähle eine neue Ausgabedatei. Verweise aus der Regie direkt auf das Rezept oder auf die fertige Datei. Das Beispiel `fixtures/workshop/Ventilator.kit.yaml` enthält den vollständigen Aufbau. Prüfe eine zweite Ansicht mit demselben Modell.

## Abgenutzte und beschädigte Teile bauen

Nutze für [Alterung und Schäden](../../../docs/Bauteile.md#alterung-und-schäden) das Originalrezept. Probiere etwa `build-prop fixtures/hardware/Wagen.kit.yaml --wear 0.75 --damage 0.4 --aging-seed 378 --out Arbeit/Gebraucht.mprop --json`. Lege für wiederholte Builds `aging` im Rezept ab. Mit `protect` bleiben ausgewählte Gruppen samt Kindern intakt. Gib geschützte `links` separat an. Verwende beim Umlegen dasselbe Rezept und denselben Seed. Prüfe am fertigen Modell `aging`, `size_m`, Auflage und offene Durchbrüche. Für eine neue Variante starte wieder von `.kit.yaml`.

## Zuerst eine Form aus Maßen prüfen

Öffne `docs/Formteile.md` und `describe`. Prüfe für ein Gehäuse `kit.press@1` oder `kit.punch@1`, für einen Körper mit wechselnden Querschnitten `kit.loft@1`, für ein Drehteil `kit.turn@1` und für einen Riemen `kit.belt@1`. `kit.letters@1` bildet erhabene Buchstaben und `kit.neon@1` eine gebogene Röhre mit Halterungen. `kit.slab@1` liefert eine Platte mit Gebrauchsspuren. Verwende gemeinsam bekannte Maßbezüge und prüfe aus der Rückansicht, ob eine Öffnung wirklich frei ist.

Bringt ein neuer Generator ein vorhandenes Rezept auf einen höheren Detailstand, gib ihm eine eigene Version. Registriere eine automatische Ersetzung in `catalog.REFINEMENTS` nur bei übereinstimmenden Parametern, Ankern und Bewegungsachsen. Prüfe Platzierung, Kollisionen, Licht und beide Seiten einer Schnittstelle. Ergänze die Builder-Abhängigkeiten für die Cache-Identität und einen Test für das alte Rezept.

Für beschriftete Akten und Schreibstifte stehen [zwei Rezepte](../../../docs/Beschriftung.md) bereit. Verwende `set.dossier@1` mit `inscription` und `set.pencil@1` mit `close_detail`. Die Schrift gehört zur Geometrie. Lege verschiedene Aufschriften an verschiedenen Objekten fest. Prüfe die Buchstaben im Gegenlicht und in einer nahen Ansicht.

## Eigenes Modell für einen Film

Ein unbekannter Gegenstand kann als starre Projektdatei hinzukommen. Prüfe Katalog, verfügbare Baugruppen und Maße. Sind die passenden Formen neu, zeichne sie außerhalb des Studio-Pakets mit `meridian.geo` und `meridian.generators.hardware`. `tools/make_oiler.py` zeigt eine geschlossene Dose mit Schrift und zwei Ankern. Verwende den Studio-Interpreter und lege das Autorenmodul in deinem Projekt ab. Übergib `forge.make` die Baufunktion, einen festen Seed und die Anker in lokalen Metern und Grad. Halte den Quelltext neben dem Projekt. Nur dessen Datenausgabe geht an den Renderer.

```powershell
.\.venv\Scripts\python.exe -m tools.make_oiler .work\oiler.mprop
.\studio.cmd study .work\oiler.mprop --json
.\studio.cmd ref-add .work\quelle .work\oiler.mprop --role mesh --origin authored --rights own --credit "Eigener Bau aus dem Studio-Beispiel" --use "Öldose auf der Werkbank" --bind --json
```

Setze im Set `asset: library.prop@1`. Verwende die erhaltene ID als `params.source` und in `refs`. Prüfe mit `compile` und `inspect` die Maße, Materialnummern, Vorderseite und Anker. Löse fahrende oder drehbare Teile als eigene Objekte mit `attach`. Teste eine Nahaufnahme und die Rückseite. Verwende für ein fremdes GLB mit Texturen `studio-assets`. Details stehen in `docs/Requisiten.md`.

## Wiederverwendbare Rezepte im Studio

Arbeite am Quellcode des Studios, wenn eine benötigte Funktion als wiederverwendbares Bauteil sinnvoll ist. Prüfe vorher `catalog`, `describe`, die Möglichkeiten einer Baugruppe aus vorhandenen Bauteilen und den Import nach `studio-assets`. Für die Änderung muss der Auftrag die Weiterentwicklung des Studios umfassen.

1. Definiere Zweck, reale Maße, Ursprung, Vorderseite, Einbaupunkte, Abhängigkeiten, erwartete Nahaufnahme und maximale Varianten. Lege eine Versionskennung wie `instrument.dial@1` fest. Erhalte vorhandene Verträge, wenn der neue Aufbau inkompatibel wäre.
2. Lege ein typisiertes Parametermodell auf Basis von `Record` in `meridian/catalog.py` an. Verwende obere und untere Grenzen sowie einen Modellvalidator für zusammenhängende Maße. Ein unmöglicher Aufbau soll beim Validieren scheitern.
3. Implementiere eine reine Baufunktion unter `meridian/generators/`. Beispiele sind `recorder.py` für Millimeterdetails und `station.py` für modulare Segmente. Arbeite in Metern und nutze die bereitgestellten Geometriefunktionen sowie den beim Bau gesetzten Seed. Erzeuge lokale Punkte, Einheitsnormalen, UVs und gültige Dreiecke. Halte Zufall, Datum und Dateipfade des Rechners aus der Motivauswahl heraus. Vermeide Laufzeitcode in Projektdateien.
4. Registriere eine `Recipe` mit `schema`, `build`, verständlicher Beschreibung und aus denselben Maßen berechneten Ankern. Lege bewegliche Unterteile als getrennte Objekte an. Prüfe bei weiteren Geometrieabhängigkeiten den Cache-Schlüssel in `Project.mesh` und `Profile.key`. Erweitere bei neuen Materialtypen Oberflächenshader und die Transportkoeffizienten zusammen.
5. Schreibe Tests für dieselbe Geometrie bei gleichem Seed, erwartete Abmessungen, korrekte Auflage und Anker, Grenzwerte, Bildprüfung aus der Gegenrichtung und bewusst ungültige Kombinationen. Vergleiche zwei getrennte Renderaufrufe und Bildreihenfolge. Prüfe auch das bisherige Hauptprojekt.

```powershell
.\studio.cmd describe audio.recorder@1 --json
.\studio.cmd compile projects\bandmaschine --json
.\studio.cmd preview projects\bandmaschine --profile draft --out .work\regression.jpg --json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Dokumentiere die neue Fähigkeit im Katalog mit einem lauffähigen Beispiel, dem zulässigen Parameterraum und sichtbaren Einschränkungen. Prüfe anschließend den eigentlichen Filmauftrag.
