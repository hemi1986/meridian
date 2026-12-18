# ORBITAL in CoreSlopper öffnen

Dieser Ordner ist die Übergabe für einen neuen lokalen Schnitt in [CoreSlopper 0.24.0](https://github.com/hemi1986/coreslopper/tree/44634917f79dfed2470bbd58bc21d6020d0670d0). Er enthält fünf stumme Einstellungen in jeweils zwei Bildrichtungen und die zugehörige 24 Sekunden lange Stereospur. Die beiden Fassungen laufen mit 24 Bildern pro Sekunde. Eine Installation des 3D-Studios ist für den Schnitt entbehrlich.

1. Verwende eine Arbeitskopie von CoreSlopper mit installierten Abhängigkeiten, FFmpeg und Remotion-Browser. Übernimm `projects/orbital` als **neues** Projekt. Falls dieser Name bereits belegt ist, verwende für den Test eine freie Arbeitskopie.
2. Übernimm `local/motion` in den Stamm der Arbeitskopie. Falls dort schon eigene Komponenten liegen, füge die Komponente `MeridianPlate.tsx` und die einzelnen Einträge für `MeridianPlate` aus `manifest.ts` und `index.ts` zu deinen bestehenden Dateien hinzu. Ersetze keine fremden Registrierungen.
3. Starte die folgenden Befehle im CoreSlopper-Stamm. Die lokale Komponente nutzt je nach Bildformat die passende Kamera.

```powershell
npm run cli -- validate projects/orbital --no-write
npm run cli -- render projects/orbital --format 16x9 --require-audio
npm run cli -- render projects/orbital --format 9x16 --require-audio
```

Die Ausgabe liegt im Projekt unter `renders`. Die Projektkonfiguration markiert den Schnitt als intern. Der eingetragene positive Budgetwert erfüllt das CoreSlopper-Schema. Die fertigen Clips brauchen keinen Bild- oder Videodienst. Die Zeitleiste ist instrumental. Der Schnitt enthält weder Liedtext noch künstlich eingefügte Short-Einstiege.

Auf Windows benötigte die verwendete Quellcode-Laufzeit Anpassungen für die Suche nach FFmpeg und den lokalen Dateizugriff. Prüfe bei den beschriebenen Fehlern den beigefügten Patch mit `git apply --check PFAD\coreslopper-windows.patch` und beachte den Abschnitt über Windows in der Studio-Anleitung. Änderungen an TypeScript wirken sich auf ein vorgebautes CLI-Bundle erst nach dessen Neubau aus.

`handoff.json` enthält Prüfsummen aller Produktionsdateien zur Zeit der Übergabe. Die Medienherkunft steht in `credits.json`, den Begleitdateien zu jedem Clip und [Quellen.md](Quellen.md). Die Bedienungsanleitung und der optionale Patch liegen dem Archiv zusätzlich bei.
