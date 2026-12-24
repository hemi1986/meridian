# Quellen und Mitwirkende

## Statisten

Das [Kopfnetz](../meridian/generators/head.json) für `set.crowd@1` basiert auf dem Kopf des [MakeHuman-Grundmodells](https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/makehuman/data/3dobjs/base.obj) von Data Collection AB, Joel Palmius und Jonas Hauquier. Die [Lizenz der Modelldaten](https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/LICENSE.md#c-the-license-for-the-bundled-assets) ist CC0 1.0. Für die Filmstatisten wurde der Kopf isoliert, über räumliche Cluster vereinfacht und in Millimetern gespeichert. Quelle und Prüfsumme des Ausgangsmodells stehen im Datensatz. Körper, Kleidung, Haare, Gewichte und Gangberechnung entstehen in Meridian. Humanoit und externe Charakterpakete werden separat bereitgestellt, wenn eine Produktion sie verwendet.

## ORBITAL · Arrival at Meridian Station

Konzept, Entwurf der Raumstation und Fahrzeuge, 3D-Geometrie, Materialien, Bewegungen, Schriftfelder, Kamera und Instrumentalmusik entstanden für diesen Pilotfilm in Meridian Studio. Die Raumstation ist fiktiv. Die Anflugkurven und Anschlüsse sind für die Inszenierung gebaut. Es handelt sich um keine Missionssimulation.

**Bei Nutzung der Bilder und der Filme bitte die folgenden Angaben zur Erde erhalten.**

- **Land und Wasser** aus [Blue Marble Next Generation mit Topografie, Juli](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography/), Reto Stöckli, NASA Earth Observatory, NASA Goddard Space Flight Center. [Quelldatei mit 21.600 × 10.800 Pixeln](https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography/july/world.topo.200407.3x21600x10800.jpg). Für die Textur neu abgetastet, auf die Erdkugel projiziert und in der Szene beleuchtet.
- **Wolken** aus [8K Earth clouds, Solar System Scope](https://www.solarsystemscope.com/textures/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Quelldatei](https://www.solarsystemscope.com/textures/download/8k_earth_clouds.jpg). Für die Wolkenschicht neu abgetastet, versetzt, um zusätzliche Strukturen ergänzt und in der Szene neu beleuchtet. Die Lizenz bezieht sich auf die Wolkenkarte.

Der Pilot nutzt folgende **Studien**. Die Fotografien oder Videobilder sind keine Bildebenen im Film.

| Gedanklicher Bezug | Quellen |
| --- | --- |
| Proportionen, Härte der Schatten, Metall und Photovoltaik | [NASA, ISS066-E-079893, ISS aus der Crew Dragon](https://www.nasa.gov/image-article/station-pictured-from-spacex-crew-dragon-5/) |
| Anflug und Flanschgeometrie | [NASA, ISS058-E-027328, Dragon nähert sich Harmony](https://www.nasa.gov/image-article/uncrewed-spacex-crew-dragon-spacecraft-approach-stations-harmony-module-6/) |
| Anschlüsse, Wärmeschutz und Zielmarken | [NASA über ESA, STS-108, Space Shuttle Docking Port](https://www.esa.int/media/space-shuttle-docking-port) |
| Größenwirkung durch Vordergrundbewegung und Lage der Erde im Bild | [sky stars, Codex 6.3 Rendered This Space Elevator](https://www.youtube.com/watch?v=JEpiTo5rERk&t=70s), betrachteter Abschnitt ab 01:10 bis etwa 02:21 |

Die Studioprojekte protokollieren den jeweiligen Zweck und die Herkunft pro ID. Dateibasierte Medien haben SHA-256-Fingerabdrücke. Verwende Links auf Studien als Quellenangabe. Kläre vor einer eigenen Veröffentlichung fremder Originaldateien deren Nutzungsbedingungen.

Die Instrumentalspur liegt als Stereodatei in 48 kHz vor. Sie entsteht aus dem Skript `tools/score.py`. Die Geräusche und Impulse sind Gestaltungselemente. Sie simulieren keine Schallausbreitung im Vakuum.

## Stereo M · Two track

Die Bandmaschine, Bedienelemente, der Karton, das Gehäuse und das Zimmer sind eigene Entwürfe. Der Karton ist ein lokales, in `tools/make_carton.py` erzeugtes glTF-Modell. Dieser technische Kurzfilm ist stumm.

- [Museum of Magnetic Sound Recording, Studer / ReVox B77](https://museumofmagneticsoundrecording.org/RecordersStuderReVoxB77.html) diente zur Einordnung der Größenverhältnisse von Spulen und Anzeigen.
- [Modern Recording, November 1979, Gerätebesprechung](https://www.worldradiohistory.com/Archive-All-Audio/Archive-Modern-Recording/70s/Modern-Recording-1979-11.pdf#page=76) diente als Maßbezug für Band, Spulen und Transportgeschwindigkeit.

## Technische Bezugspunkte

- Der geometrische Baukasten, die hierarchische Raumsuche und Teile des Lichttransports haben ihren Ursprung im lokalen Freizeitparkprojekt *The Last Ride*. Der Studiorenderer hat einen eigenen Offline-Ablauf.
- Für den Schnitt wurde [CoreSlopper 0.24.0](https://github.com/hemi1986/coreslopper/tree/44634917f79dfed2470bbd58bc21d6020d0670d0) über das lokale [Motion-Kit](https://github.com/hemi1986/coreslopper/blob/44634917f79dfed2470bbd58bc21d6020d0670d0/docs/motion-kits.md) verwendet. Die übernommenen Schemata samt MIT-Hinweisen stehen unter `schemas/coreslopper` im Studio. Die Programme selbst werden separat installiert.
- Die Szenen nutzen eine eingeschränkte Auswahl aus [glTF 2.0 von Khronos](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html). Die HDR-Ausgabe bezieht sich auf [ITU-R BT.2100](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.2100-3-202502-I%21%21PDF-E.pdf), [ITU-R BT.2087](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.2087-0-201510-I%21%21PDF-E.pdf) und die [x265-Dokumentation](https://x265.readthedocs.io/en/latest/cli.html#cmdoption-hdr10-opt).

## Technische Figurentests

Für ergänzende Kompatibilitätsprüfungen wurden außerhalb des Studio-Pakets die Khronos-Beispiele [RiggedSimple](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/RiggedSimple), [RiggedFigure](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/RiggedFigure) von Cesium, [MorphPrimitivesTest](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/MorphPrimitivesTest) von ft-lab und Frank Galligan und [MorphStressTest](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/MorphStressTest) von Analytical Graphics, Inc. verwendet. Die mitgelieferte Testsuite erzeugt ihre eigenen kleinen Modelle. Weder diese Beispiele noch Gewichte externer Bildmodelle werden mit dem Studio ausgeliefert.
