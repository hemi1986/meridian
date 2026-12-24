# Morgenwind · Der Steg am See

Eine Böe läuft durch vier bedruckte Tücher. Das Set, die Halterungen, beide Drucke und alle Bewegungen sind im Beispiel enthalten. Die beiden Grafiken entstanden für dieses Beispiel und stehen wie die Szene unter der MIT-Lizenz von Meridian.

| Bilder bei 24 Bildern/s | Einstellung | Beobachtung |
| --- | --- | --- |
| 0–43 | Kranich | Die Aufhängung steigt um 47 cm und gibt 4,2 cm nach. Eine Welle läuft zur freien Kante der Fahne. |
| 44–77 | Blüten | Die Böe setzt bei Bild 38, 42 und 46 ein. Von links nach rechts hängen Seide, Leinen und Segeltuch. Nur die beiden Ecken des mittleren Tuchs sind fest. |
| 78–123 | Tor | Beim Zurückfahren sieht man beide Aufhängungen und das Tor im See. Die Fahne fängt eine weitere Böe. |

Die Tücher haben unterschiedliche Aufhängungen und Windstärken. Für einen direkten Materialvergleich setze bei allen drei Blütentüchern dieselben Werte für `size`, `pin`, `span`, `seed` und `wind_scale` und den Versatz `stagger` auf 0.

## Selbst drehen

Führe die Befehle im Studioordner aus. Wenn du das Projekt separat entpackt hast, ersetze `fixtures/wind` durch den Pfad zum entpackten Projekt.

```powershell
python studio.py plan fixtures/wind --timeline .work/Wind.html --json
python studio.py check fixtures/wind --strict --json
python studio.py render fixtures/wind --profile preview --height 720 --samples 12 --shutter 165 --atlas 2048 --rays 128 --gi hybrid --crf 15 --out .work/Wind --json
```

Mit einer eingerichteten Mesa-Umgebung steht die CPU-Variante als `python studio.py --llvmpipe render …` zur Verfügung. Der Film hat 124 Bilder und keinen Ton. Die Zeitleiste lässt sich mit `--film` beim Aufruf von `plan` an die fertige MP4 binden.

Für ein eigenes Motiv ändere die Referenz in [studio/scene.yaml](studio/scene.yaml). `rei.jpg` ist die Fahne, `hana.jpg` der Druck der drei Blütentücher. Für neue Dateien verwende `ref-add … --role print --bind` und die zurückgegebene Kennung. Ändere `environment.weather.wind`, um die Windrichtung für die ganze Szene zu wechseln. Die Einsätze stehen unter `choreography.gusts`.
