# Cutter Studio (Oberfläche)

Lokale Web-App für den Schnitt und die Effekt-Ebene. Läuft nur auf deinem Rechner (`127.0.0.1`), ohne Cloud.

## Starten

Windows: Doppelklick auf `Cutter-Studio-starten.bat`. Mac: `.venv312/bin/python scripts/studio_server.py` (oder `Cutter-Studio-starten.command`). Der Browser öffnet sich auf <http://127.0.0.1:8765>. Die genaue Installation steht in der README.
Beim ersten Öffnen eines Videos erzeugt das Studio ein 720p-Vorschauvideo und die Wellenform (bei langen 4K-Videos einige Minuten).

## Ablauf

1. **Video wählen**: Karte anklicken (Ordner `videos/`) oder einen Pfad eingeben.
2. **Schneiden** (Spur „Schnitt“, rot):
   - mit der Maus auf der Spur ziehen, oder `I` (Anfang) und `O` (Ende) drücken
   - „Pausen finden“ schlägt Pausen vor (Länge, Lautstärke-Schwelle und Rand einstellbar), einzeln anklicken oder „Alle übernehmen“
   - Stücke lassen sich an den Kanten ziehen, `Entf` stellt sie wieder her
   - „Schnitte überspringen“ spielt den Schnitt schon in der Vorschau ab
   - Im Reiter „Untertitel“ lassen sich Wörter anklicken und herausschneiden („Text-Schnitt“)
3. **Effekte**: links in der Liste anklicken, sie landen an der Abspielposition. In der Zeitleiste verschieben und an den Kanten ziehen. Rechts stehen die Optionen (Texte, Farben, Zahlen, Bilder, Haken-Zeiten).
   - Alle 51 Effekte des Effekte-Skills plus „Titel / Hook“ und „Zoom-Push“
   - Tag **Marke**: Effekt im Marken-Look, Farben und Schriften folgen dem Reiter „Marke“
   - Tag **hinter**: Effekt erscheint hinter dem Kopf (Personenmaske)
4. **Marke**: Voreinstellungen (Personal Brand, Old Money, Skill-Original), 6 Farben und je eine Schrift für Headline, Akzent und Text. Gilt für Titel, Untertitel und Effekte im Marken-Look.
   - **Brandboard hochladen**: PDF oder Bild in die Fläche ziehen. Das Studio liest Farben (Hex-Codes im Text, Farbfelder, sonst dominante Farben) und die Schriftnamen aus und zeigt, welche Schriften schon da sind. Nichts verlässt den Rechner.
   - **Marken-Looks**: 50 fertige Farbkombinationen (aus `Visme_50_Farbkombinationen_mit_HEX.xlsx`, einklappbar). „Verwenden“ verteilt die fünf Farben automatisch auf Haupt-, Dunkel-, Akzent- und Hell-Farbe. Neue Liste einlesen: `python scripts/studio/make_looks.py <datei.xlsx>`.
   - **Paletten**: Farbe anklicken und einer Rolle zuweisen, zwei anklicken für ein passendes Paar (dunklere = Hauptfarbe, hellere = Akzent, Dunkel/Hell werden abgeleitet), „Automatisch zuordnen“ verteilt alle. Paletten lassen sich speichern, Hex-Codes aus einer Nachricht kann man einfügen.
   - **Schriften**: Neben den Studio-Schriften stehen alle auf diesem Rechner installierten Schriften zur Wahl (Suchfeld, mindestens 2 Buchstaben). Fehlt eine Schrift aus dem Brandboard, lädt „Von Google Fonts laden“ sie (nur freie Schriften, braucht Internet, fragt vorher; übertragen wird nur der Schriftname). Bezahlschriften wie Gotham: Datei per „Eigene Schrift hinzufügen“ (.ttf/.otf). Heruntergeladene und hinzugefügte Schriften liegen in `work/studio/_fonts/`.
5. **Untertitel**: Wortzeiten lokal mit Whisper erzeugen („Schnell“ = small, „Genau“ = large-v3), Stil, Höhe, Größe, Schlüsselwörter einstellen.
6. **Prüfen**: „Echtes Standbild“ rendert die gewählte Stelle mit den echten Effekten. Die Vorschau im Player zeigt Titel, Untertitel und Zoom live, Effekte nur schematisch.
7. **Ausgabe**: „Vorschau rendern“ (720p, schnell) oder „Final exportieren“ (Auflösung und fps im Reiter „Export“). Ergebnisse liegen in `work/studio/<video>/renders/`.

## Echte Vorschau und eigene Dateien bei Effekten

- Der Player zeigt nur bei etwa zehn Effekten (Orbit, Checkliste, Stempel, Wort hinter dem Kopf, Glas-Kurve, Countdown, Leuchtschrift, Nachrichten, Klebeband, Kommentar-Feld) eine animierte Vereinfachung. Bei allen anderen steht nur eine Hinweiskarte.
- Im Inspektor jedes Effekts gibt es **„▶ Echte Vorschau“**: ein kurzer Clip (540 px) mit genau diesem Effekt, deinen Farben, Schriften, Texten und Dateien. Beim Hinzufügen eines Effekts ohne Live-Animation startet er automatisch im Hintergrund (je nach Effekt 30 bis 90 Sekunden), danach erscheint „▶ Echte Vorschau ansehen“.
- Effekte mit Bildern (Orbit, Karussell, Reel-Wand und weitere): **Bilder oder Videos wählen** oder per Drag & Drop in das Feld ziehen. Die Dateien erscheinen als Kacheln (✕ entfernt eine), und der Orbit im Player nutzt sie sofort. JPG, PNG, WebP, GIF, MP4, MOV, M4V, WebM bis 400 MB; Sonderzeichen im Dateinamen sind kein Problem. HEIC-Fotos vorher als JPG exportieren.

- **Position verschieben:** Bei Effekten, die um den Kopf herum erscheinen (über dem Kopf, unter dem Kinn, neben dem Kopf, hinter dem Kopf), kannst du den Effekt im Player mit der Maus ziehen (Hinweis „✥ Effekt im Bild ziehen“ unten im Bild) oder die Schieberegler „Position verschieben“ im Inspektor nutzen. „Zurücksetzen“ stellt die Automatik wieder her. Vollbild-Effekte (Farb-Looks, Zooms) lassen sich nicht verschieben.

## Schaufenster (zum Abfilmen)

Der Knopf **„Schaufenster“** in der Kopfzeile lässt das Studio sich selbst vorführen, etwa 40 Sekunden lang, ohne dass du etwas klickst:
Pausen finden und herausschneiden, dann eine schnelle Montage mit 12 Takten à 1,9 Sekunden. Die Bühne ist dafür groß, die Zeitleiste schlank. In jedem Takt wechseln Marken-Look, Headline-, Akzent- und Text-Schrift, Titeltext, Titelstil und Effekt (Orbit, Checkliste, Stempel, Wort hinter dem Kopf, Glas-Kurve, Countdown, Leuchtschrift, Nachrichten), dazu kommt pro Takt ein Farbwisch, ein Einschlag und Konfetti in den Markenfarben. Danach Untertitel in drei Stilen und am Ende das fertige Video.
Ein sichtbarer Mauszeiger wählt dabei links den Effekt aus der Liste und rechts Look und Schrift. Zusätzlich schneidet der Zeiger in beiden Varianten zwei Sätze auf der Schnitt-Spur heraus, zieht einen Effekt im Bild an eine andere Stelle und zoomt per „Zoom-Push“ rein und wieder raus (Dauer dadurch etwa 50 Sekunden). Nach einem 3-2-1-Countdown läuft alles automatisch. `Esc` beendet, danach ist das Projekt wie vorher (die Vorführung arbeitet auf einer Kopie und speichert nichts). Der Schalter „Ton“ spielt den Originalton mit ab.
Neben dem Knopf wählst du die **Variante**: 1 (warm und elegant) oder 2 (kühle Farb-Looks, kräftigere Schriften, andere Effekt-Reihenfolge und Texte, anderer Wisch). In Variante 2 markiert der Mauszeiger zusätzlich zwei Sätze auf der Schnitt-Spur und schneidet sie sichtbar heraus. Für Variante 2 ist das Video `work\lv_20261116150432\cut.mp4` vorbereitet.
Für den besten Effekt vorher Untertitel erzeugen (Reiter „Untertitel“). Liegt unter `work/studio/<video>/demo/result.mp4` ein fertiges Video, wird es am Ende gezeigt.
Die Effekte im Player sind animierte Live-Nachbauten (`fxlive.js`, im Look deiner Marke). Das echte Ergebnis liefert „Echtes Standbild“ bzw. der Render.

## Tasten

| Taste | Aktion |
|---|---|
| Leertaste | Abspielen / Pause |
| ← / → | ein Bild zurück / vor (mit Umschalt: 1 s) |
| I / O | Schnitt-Anfang / -Ende setzen |
| Entf | Auswahl löschen (Schnitt wiederherstellen) |
| Strg+Z / Strg+Umschalt+Z | Rückgängig / Wiederholen |
| Strg + Mausrad | Zeitleiste zoomen |

## Technik

- `scripts/studio_server.py`: Server und Render-Ketten (nur Standardbibliothek)
- `scripts/studio/`: Oberfläche (`index.html`, `style.css`, `*.js`), `catalog.json` wird von `make_catalog.py` erzeugt
- Renderkette: `cut_simple.py` (Schnitt) → `studio_post.py zoom` → `studio_fx.py` (Effekte-Skill, Skill-venv mit mediapipe) → `studio_post.py text` (Titel, Untertitel)
- `studio_fx.py` legt Farben und Schriften über `fx_brand.py` bzw. den Skill; `studio_transcribe.py` erzeugt die Wortzeiten
- Projekte (Schnitte, Effekte, Marke) liegen in `work/studio/<video>/project.json` und werden automatisch gespeichert
- Zeiten im Projekt sind Quellzeiten; beim Rendern werden sie auf die Schnittzeit umgerechnet

Nicht enthalten: die Elemente aus `fx_overlay.py` (Scribble-Pillen, Icon-Pillen, Orbit-Clip-Fenster im Querformat) laufen weiter über deren Plan-JSON.
