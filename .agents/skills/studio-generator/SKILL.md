---
name: studio-generator
description: "Use for engine development when the Meridian catalog has no suitable geometry generator, primitive assembly or import route. Add a reusable versioned asset with typed parameters, anchors, deterministic geometry and tests."
---

# Meridian · Generatorentwicklung

<!--STUDIO_ROOT-->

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
