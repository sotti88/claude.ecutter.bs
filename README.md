# Claude Video-Cutter und Cutter Studio

Ein Schnitt-System für Talking-Head-Videos mit zwei Teilen:

1. **Cutter Studio**: eine Oberfläche im Browser, die komplett auf deinem Rechner läuft. Zeitleiste, Schnitte setzen, Pausen finden, über 50 Effekte mit echter Vorschau, Schriften, Farben, Untertitel und Export. Kein Konto, keine Cloud.
2. **Video-Cutter-Agent mit Cockpit** (Original von [Sebastian Kauffmann / SKAILE](https://www.skool.com/skaile)): ein Claude-Code-Agent, der lange Videos automatisch vorschneidet und dir ein Cockpit zum Feinschnitt öffnet.

![Cutter Studio](docs/studio.jpg)

Gebaut von **Bianca Steinberger**. Mehr von mir: [biancasteinberger.at](https://biancasteinberger.at)

## Was das Cutter Studio kann

- **Schneiden** auf einer Zeitleiste mit Wellenform, mit der Maus oder per Tastatur (`I` und `O`). „Pausen finden“ schlägt Pausen vor, du nimmst sie einzeln oder alle auf einmal heraus. Im Reiter „Untertitel“ schneidest du Wörter direkt aus dem Text.
- **Über 50 Effekte** zum Anklicken (Orbit, Checkliste, Kommentar-Feld, Nachrichten, Timeline, Spotlight und viele mehr). Jeder Effekt hat eine echte Vorschau und lässt sich im Bild verschieben. Einige Effekte erscheinen hinter dem Kopf.
- **Marke**: 6 Farben und 3 Schriften pro Look, **50 fertige Farbkombinationen** zum Aussuchen, Brandboard als PDF oder Bild hochladen (Farben und Schriftnamen werden erkannt), alle Schriften deines Rechners, Google Fonts und eigene Schriftdateien.
- **Untertitel** mit lokaler Spracherkennung (Whisper), Titel und Zoom.
- **Standbild, Vorschau-Render und Final-Export** mit echten Effekten.
- **Schaufenster**: ein Vorführmodus, in dem sich das Studio selbst bedient, zum Abfilmen für Social Media.

Eine genaue Beschreibung steht in [STUDIO.md](STUDIO.md).

## Installation des Cutter Studios

Du brauchst **kein Claude Code** für das Studio. Wähle deine Anleitung: [Windows](#windows) oder [Mac](#mac).

**Das wird installiert:**

| Programm | Wofür | Kosten |
|---|---|---|
| Python 3.12 | führt das Studio aus | kostenlos |
| ffmpeg | liest und schreibt Videos | kostenlos |
| Git | lädt das Studio herunter (alternativ geht auch die ZIP-Datei) | kostenlos |

Plane etwa **5 GB freien Platz** ein. Dazu kommt einmalig ein Download des Spracherkennungs-Modells, wenn du zum ersten Mal Untertitel erzeugst (etwa 0,5 GB für „Schnell“, etwa 3 GB für „Genau“).

> **Stand der Tests:** Das Studio selbst läuft bei mir auf Windows 11. Die Installationsschritte unten sind die üblichen Standard-Wege und wurden nicht auf einem frisch eingerichteten Rechner durchgespielt. Die Mac-Anleitung habe ich nicht auf einem Mac getestet. Wenn etwas hakt, mach gern ein Issue auf, dann bessere ich nach.

### Windows

**Schritt 1: PowerShell öffnen.** Klicke auf das Startmenü, tippe `PowerShell` und öffne **Windows PowerShell**. In dieses Fenster kopierst du die Befehle unten. Jeder Befehl wird mit Enter ausgeführt.

**Schritt 2: Programme installieren.** Diese drei Befehle nacheinander eingeben. Bei Rückfragen mit `J` oder `Y` bestätigen:

```powershell
winget install Git.Git
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

Schließe danach das PowerShell-Fenster und öffne ein neues. Sonst kennt es die neuen Programme noch nicht. Prüfe, ob alles da ist:

```powershell
git --version
py -3.12 --version
ffmpeg -version
```

Bei jedem Befehl muss eine Versionsnummer erscheinen. Kommt „wird nicht erkannt“, starte den Rechner einmal neu und probiere es nochmal.

**Schritt 3: Studio herunterladen.**

```powershell
cd $HOME\Documents
git clone https://github.com/sotti88/claude.ecutter.bs.git
cd claude.ecutter.bs
```

Ohne Git geht es auch so: Auf GitHub auf **Code**, dann **Download ZIP** klicken, die ZIP-Datei entpacken (Rechtsklick, **Alle extrahieren**) und in PowerShell mit `cd` in den entpackten Ordner wechseln.

**Schritt 4: Pakete installieren.** Das dauert einige Minuten:

```powershell
py -3.12 -m venv .venv312
.venv312\Scripts\python.exe -m pip install -r requirements.txt
```

**Schritt 5: Effekte installieren.** Sie liegen als Zusatzpaket im Ordner `extras\effects` und brauchen eine eigene Umgebung:

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse extras\effects "$HOME\.claude\skills\effects"
cd "$HOME\.claude\skills\effects"
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -c "import mediapipe, cv2, PIL, numpy; print('READY')"
cd $HOME\Documents\claude.ecutter.bs
```

Am Ende muss `READY` erscheinen. Der letzte Befehl führt dich in den Studio-Ordner zurück. Wenn du das Studio woanders abgelegt hast, nimm dort deinen Pfad.

**Schritt 6: Studio starten.** Doppelklick auf **`Cutter-Studio-starten.bat`** im Ordner, oder in PowerShell:

```powershell
.\Cutter-Studio-starten.bat
```

Es öffnet sich ein schwarzes Fenster und dein Browser mit dem Studio auf `http://127.0.0.1:8765`. Das schwarze Fenster bleibt offen, solange du schneidest. Zum Beenden schließt du es.

### Mac

**Schritt 1: Terminal öffnen.** Drücke `Cmd` + `Leertaste`, tippe `Terminal` und drücke Enter. In dieses Fenster kopierst du die Befehle unten. Jeder Befehl wird mit Enter ausgeführt. Bei einer Passwort-Abfrage tippst du dein Mac-Passwort ein (es erscheinen keine Zeichen, das ist normal).

**Schritt 2: Programme installieren.** Zuerst Homebrew, der übliche Programm-Installer für den Mac. Falls du `brew` schon hast, überspringe den ersten Befehl:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Folge am Ende der Ausgabe den Zeilen „Next steps“, falls Homebrew welche anzeigt. Dann:

```bash
brew install git python@3.12 ffmpeg
```

Prüfe, ob alles da ist:

```bash
git --version
python3.12 --version
ffmpeg -version
```

**Schritt 3: Studio herunterladen.**

```bash
cd ~/Documents
git clone https://github.com/sotti88/claude.ecutter.bs.git
cd claude.ecutter.bs
```

Ohne Git geht es auch so: Auf GitHub auf **Code**, dann **Download ZIP** klicken, die ZIP-Datei per Doppelklick entpacken und im Terminal mit `cd` in den Ordner wechseln.

**Schritt 4: Pakete installieren.** Das dauert einige Minuten:

```bash
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements.txt
```

**Schritt 5: Effekte installieren.** Sie liegen als Zusatzpaket im Ordner `extras/effects`. Das mitgelieferte Setup-Skript baut die eigene Umgebung:

```bash
mkdir -p ~/.claude/skills
cp -R extras/effects ~/.claude/skills/effects
bash ~/.claude/skills/effects/scripts/setup.sh
```

Am Ende muss `READY` erscheinen.

**Schritt 6: Studio starten.**

```bash
.venv312/bin/python scripts/studio_server.py
```

Dein Browser öffnet sich mit dem Studio auf `http://127.0.0.1:8765`. Das Terminal-Fenster bleibt offen, solange du schneidest. Zum Beenden drückst du `Strg` + `C`.

Alternativ geht ein Doppelklick auf `Cutter-Studio-starten.command`. Zeigt der Mac „Zugriff verweigert“, führe einmal `chmod +x Cutter-Studio-starten.command` im Ordner aus. Fragt macOS nach einer Bestätigung, öffne die Datei mit Rechtsklick, **Öffnen**.

### Dein erstes Video

1. Lege den Ordner `videos` im Studio-Ordner an (falls er fehlt) und kopiere dein Video hinein. Du kannst im Studio auch einen beliebigen Pfad eintippen.
2. Öffne das Studio, klicke dein Video an. Beim ersten Öffnen erzeugt das Studio eine Vorschau und die Wellenform. Bei langen 4K-Videos dauert das einige Minuten.
3. Schneide, setze Effekte, wähle im Reiter **Marke** deine Farben und Schriften und klicke auf **Vorschau rendern** oder **Final exportieren**. Die Ergebnisse liegen im Ordner `work/studio/<video>/renders/`.

### Aktualisieren

Im Studio-Ordner ausführen, dann das Studio neu starten:

```bash
git pull
```

Hast du das Studio als ZIP geladen, lade die neue ZIP-Datei herunter und kopiere ihren Inhalt über den alten Ordner. Deine Videos und Projekte (Ordner `videos` und `work`) bleiben dabei erhalten. Hat sich die Datei `requirements.txt` geändert, wiederhole danach Schritt 4.

### Wenn etwas hakt

| Meldung oder Problem | Lösung |
|---|---|
| `py` oder `python3.12` wird nicht erkannt | PowerShell oder Terminal schließen und neu öffnen. Hilft das nicht, Rechner neu starten und Schritt 2 prüfen. |
| `No module named …` | Schritt 4 wiederholen. |
| „Effekte-Skill-venv nicht gefunden“ im Fenster | Schritt 5 wiederholen und prüfen, dass am Ende `READY` steht. |
| „Der Anschluss 8765 ist schon belegt“ | Es läuft schon ein Studio. Das Studio öffnet dann das laufende, ein zweites ist nicht nötig. |
| Die Seite sieht alt aus oder Knöpfe fehlen | Im Browser `Strg` + `F5` (Mac: `Cmd` + `Umschalt` + `R`) drücken. |
| Effekte zeigen nur eine Hinweiskarte | Schritt 5 fehlt oder ist nicht fertig. |

Alles läuft lokal. Eine Internet-Verbindung brauchen nur die einmaligen Downloads (Pakete, Spracherkennungs-Modell) und, wenn du es auswählst, das Laden einer Google-Schrift. Dabei wird nur der Schriftname übertragen.

## Video-Cutter-Agent und Cockpit (Original von Sebastian Kauffmann)

Zusätzlich zum Studio liegt hier der Claude-Code-Agent aus dem [claude-video-cutter von Sebastian Kauffmann / SKAILE](https://github.com/sebaskauf/claude-video-cutter). Er transkribiert lange Videos Wort für Wort, entscheidet redaktionell, was herausfliegt, schneidet sample-genau an echten Pausen, prüft jede Naht und öffnet am Ende das **Cut-Cockpit** im Browser.

Das ist ein eigener, größerer Teil mit eigener Einrichtung. Er braucht Claude Code (Abo), ein AssemblyAI-Konto für die Transkription und Python 3.12. Die Einrichtung steht in [INSTALL.md](INSTALL.md), sie ist an Claude Code gerichtet. Gib Claude Code in diesem Ordner den Auftrag „Lies die INSTALL.md und richte alles ein“. Der Stand des Agenten ist macOS-basiert, Windows ist für ihn in diesem Stand nicht unterstützt. Das Studio oben ist davon unabhängig und läuft auf beiden Systemen.

## Was drin ist

```
scripts/studio_server.py       Server des Cutter Studios
scripts/studio/                Oberfläche des Studios (HTML, CSS, JavaScript)
scripts/studio_*.py, fx_*.py   Render-Kette, Effekte, Untertitel, Marken-Look
extras/effects/                Effekte-Paket (Vibha Ramprakash, MIT)
assets/fonts/                  Schriften mit ihren Lizenzen
STUDIO.md                      Genaue Beschreibung des Studios
agent/, skills/                Video-Cutter-Agent und Phasen-Skills (Sebastian Kauffmann)
scripts/cockpit/               Das Cut-Cockpit
INSTALL.md                     Einrichtung des Agenten, gerichtet an Claude Code
```

## Grenzen

- Der Agent ist für **deutsche** Talking-Head- und Tutorial-Videos gemacht. Das Studio schneidet Videos in jeder Sprache, nur die Untertitel-Erkennung ist auf Deutsch eingestellt.
- Die Effekte sind für Hochformat-Videos (9:16) mit Gesicht im Bild gedacht.
- Der finale Render läuft auf dem Prozessor und dauert bei langen 4K-Videos entsprechend.
- Schau dir jedes fertige Video selbst an, bevor du es postest.

## Lizenz und Danksagung

MIT, siehe [LICENSE](LICENSE). Copyright 2026 **Bianca Steinberger** für das Cutter Studio und meine Erweiterungen, und 2026 **Sebastian Kauffmann / SKAILE** für den ursprünglichen Video-Cutter, auf dem das Projekt aufbaut. Sein Urheberrechtsvermerk muss nach der MIT-Lizenz in jeder Kopie erhalten bleiben. Das Effekte-Paket in `extras/effects` stammt von **Vibha Ramprakash** (MIT, eigene Lizenzdatei im Ordner). Die Schriften stehen unter der SIL Open Font License, die Lizenztexte liegen neben den Schriftdateien. Die 50 Farbkombinationen im Studio sind einer Farbliste von Visme nachempfunden.

Mehr von mir: [biancasteinberger.at](https://biancasteinberger.at)
