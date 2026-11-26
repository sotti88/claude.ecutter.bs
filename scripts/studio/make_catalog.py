#!/usr/bin/env python3
"""Erzeugt catalog.json: die 51 Effekte des Effekte-Skills (+ library-widget) mit deutschen Namen und Optionen.

Parameter: (key, Label, Typ, Standard, Extra). Typen: text, lines (mit | verbunden), color, number, select, times, images.
brand=True: im Marken-Look (fx_brand.py), Farben/Schriften folgen dem Theme.
pos = grobe Lage fuer die schematische Vorschau, behind = nutzt die Personenmaske (hinter dem Kopf).
"""
import json, os


def T(k, l, d='', **x): return (k, l, 'text', d, x)
def L(k, l, d='', **x): return (k, l, 'lines', d, x)
def C(k, l, d='', **x): return (k, l, 'color', d, x)
def N(k, l, d, mn, mx, st, **x): return (k, l, 'number', d, dict(min=mn, max=mx, step=st, **x))
def S(k, l, d, opts, **x): return (k, l, 'select', d, dict(options=opts, **x))
def X(k, l, d='', **x): return (k, l, 'times', d, x)
def I(k='images', l='Bilder-Ordner', **x): return (k, l, 'images', '', x)


G_TXT, G_LST, G_IMG, G_CAM = 'Text & Schlagworte', 'Listen & Widgets', 'Reels & Bilder', 'Kamera & Look'
GRADES = [('moody', 'Moody'), ('bw', 'Schwarz-Weiß'), ('warm', 'Warm'), ('cool', 'Kühl'), ('pop', 'Pop')]
E = []


def add(id, label, group, desc, dur, pos, params=(), brand=False, behind=False):
    E.append(dict(id=id, label=label, group=group, desc=desc, dur=dur, pos=pos, brand=brand, behind=behind,
                  params=[dict(key=p[0], label=p[1], type=p[2], default=p[3], **p[4]) for p in params]))


# ---- Text & Schlagworte
add('backdrop-word', 'Wort hinter dem Kopf', G_TXT, 'Ein riesiges Wort faellt hinter dir ins Bild.', 2.5, 'behind',
    [T('text', 'Wort', 'FOKUS'), C('color', 'Farbe', ''),
     S('font', 'Schrift', 'bold', [('bold', 'Headline-Schrift'), ('serif', 'Akzent-Schrift'), ('didoneb', 'Text-Schrift fett')])], behind=True)
add('huge-strike', 'Wort durchgestrichen', G_TXT, 'Ein grosses Wort steht hinter dir, dann wird es durchgestrichen.', 3, 'behind',
    [T('text', 'Wort', 'STRESS'), N('at', 'Strich nach (s)', 0.6, 0.2, 5, 0.1)], behind=True)
add('crayon-write', 'Wort handgeschrieben', G_TXT, 'Ein Wachsstift schreibt dein Wort hinter den Kopf und unterstreicht es.', 3, 'behind',
    [T('text', 'Wort', 'Klarheit')], behind=True)
add('reject-stamp', 'Stempel', G_TXT, 'Ein grosser Stempel knallt aufs Bild.', 2, 'below',
    [T('text', 'Text', 'NICHT VON MIR'), C('color', 'Farbe', ''), N('angle', 'Winkel', 9, -30, 30, 1), N('y', 'Hoehe (0-1)', 0.7, 0, 1, 0.01)], brand=True)
add('tape-label', 'Klebestreifen', G_TXT, 'Ein Klebestreifen mit deiner Zeile landet auf der Brust.', 3, 'below',
    [T('text', 'Text', 'Dein Satz')], brand=True)
add('led-sign', 'Leuchtschrift', G_TXT, 'Das Licht geht aus, ein LED-Schild tippt sich hinter dir aus.', 4, 'behind',
    [L('text', 'Zeilen', 'Weniger|Aber besser'), C('color', 'Farbe', ''), N('push', 'Zoom-Push', 1.0, 1, 1.5, 0.05)], behind=True)
add('scribble', 'Kritzel-Markierungen', G_TXT, 'Marker-Kritzel zeichnen sich um dich herum.', 3, 'side',
    [T('text', 'Beschriftung', 'Wichtig'), C('color', 'Farbe', '')])
add('headline-box', 'Zwei-Zeilen-Headline', G_TXT, 'Punch-in mit Headline, die zweite Zeile in einer Box.', 3, 'above',
    [L('text', 'Zeilen', 'Das Problem|ist nicht Zeit'), N('zoom', 'Zoom', 1.15, 1, 1.5, 0.05)])
add('split-headline', 'Headline-Karte schiebt dich nach unten', G_TXT,
    'Eine Headline-Karte faehrt von oben ein und schiebt dich in die untere Haelfte.', 4, 'above',
    [L('text', 'Zeilen', 'Drei Fehler|die dich Kunden kosten'), T('hl', 'Hervorgehobenes Wort', 'Kunden'), T('pill', 'Pille', '')])
add('red-collage', 'Collage mit Riesenwort', G_TXT, 'Schwarz-weiss, riesiges Wort dahinter, drei Zeilen knallen rein.', 4, 'behind',
    [T('text', 'Riesenwort', 'STOP'), L('lines', 'Zeilen', 'Nicht noch ein|Plan|der liegen bleibt'), T('tag', 'Tag', '')], behind=True)
add('pastel-word', 'Pastell-Raum mit Wort', G_TXT, 'Weicher Hintergrund, grosses Wort hinter dir, Profilkarte wird gefolgt.', 4, 'behind',
    [T('text', 'Wort', 'LEICHT'), T('name', 'Name', ''), T('handle', 'Handle', '')], behind=True)
add('cover-star', 'Magazin-Cover', G_TXT, 'Du wirst zum Magazin-Cover, Titel hinter dem Kopf.', 4, 'behind',
    [T('text', 'Titel', 'ELLE'), L('lines', 'Cover-Zeilen', 'Das Interview|Neu denken|Mut'), T('issue', 'Ausgabe', 'Nr. 11'), C('color', 'Farbe', ''),
     S('look', 'Look', '', [('', 'Standard'), ('editorial', 'Editorial')])], behind=True)
add('match-cut', 'Match-Cut Seiten', G_TXT, 'Nachrichtenseiten schneiden auf ein Wort, hinter dem Kopf fixiert.', 4, 'behind',
    [T('text', 'Wort', 'Reels'), C('color', 'Farbe', '')], brand=True, behind=True)
add('headline-wall', 'Headline-Wand', G_TXT, 'Eine Wand aus Headline-Karten baut sich hinter dir auf, davor eine Gesamtzahl.', 5, 'behind',
    [L('text', 'Headline::Meta', 'Das ist der Titel::DEINE MARKE|Zweiter Titel::Mindset'), T('total', 'Gesamtzahl', '12'),
     T('label', 'Beschriftung', 'Minuten *selbst* geschnitten'), N('count', 'Karten', 12, 4, 24, 1)], brand=True, behind=True)

# ---- Listen & Widgets
add('checklist', 'Checkliste (Glas)', G_LST, 'Aufgabenliste unter dem Kinn: jeder Schritt dreht, dann Haken.', 5, 'below',
    [L('text', 'Schritte', 'Eins|Zwei|Drei'), T('title', 'Titel', 'Währenddessen'), X('ticks', 'Haken bei (Sek.)', '', hint='leer = gleichmaessig')], brand=True)
add('todo', 'To-do-Karte', G_LST, 'Checklisten-Karte neben dem Kopf, hakt beim Sprechen ab.', 5, 'side',
    [L('text', 'Punkte', 'Hook|Story|Angebot'), T('title', 'Titel', 'To-do'), X('ticks', 'Haken bei (Sek.)', '', hint='leer = gleichmaessig')], brand=True)
add('apple-toggles', 'iPhone-Schalter', G_LST, 'Eine Einstellungs-Karte schaltet Zeile fuer Zeile auf an.', 4, 'above',
    [L('text', 'Zeilen', 'Ruhe|Klarheit|Zeit'), X('ticks', 'Schalten bei (Sek.)', '', hint='leer = automatisch'), C('color', 'Farbe', '')],
    )
add('liquid-glass-graph', 'Glas-Kurve mit Zahl', G_LST, 'Glas-Karte: Kurve steigt, Zahl zaehlt hoch.', 4, 'below',
    [T('text', 'Beschriftung', 'Reichweite'), T('from', 'Von', '12K'), T('to', 'Bis', '197K'), C('color', 'Farbe', ''),
     S('look', 'Look', '', [('', 'Standard'), ('bento', 'Bento')])], brand=True)
add('over-the-shoulder-zoom', 'Ecken-Zoom mit zwei Grafiken', G_LST,
    'Kamera schiebt in eine Ecke, Glas-Grafik poppt neben dem Kopf, dann die andere Ecke.', 7, 'side',
    [L('text', 'Zwei Beschriftungen', 'Follower|Aufrufe'), L('to', 'Zwei Zahlen', '197K|672K'), N('zoom', 'Zoom', 2.0, 1.2, 2, 0.1)])
add('glass-widgets', 'Glas-Widgets', G_LST, 'Milchglas-Widgets und Mini-Artefakte schweben um den Kopf.', 5, 'side',
    [T('text', 'Grosse Zahl', '1.2K'), T('name', 'Name', ''), T('handle', 'Handle', ''),
     S('look', 'Look', '', [('', 'Voll'), ('simple', 'Schlicht (3 Widgets)')])])
add('library-widget', 'Bibliothek-Widget', G_LST, 'Glas-Widget mit Kachel-Mosaik neben dem Kopf.', 4, 'side',
    [T('text', 'Text', ''), T('title', 'Titel', 'Bibliothek')], brand=True)
add('the-bill', 'Kassenbon', G_LST, 'Anweisungen werden wie ein Kassenbon gedruckt.', 5, 'above',
    [L('text', 'Zeilen', 'Hook schreiben|Szenen planen|Posten')], brand=True)
add('timeline', 'Editing-Timeline', G_LST, 'Dunkler Film-Look mit Timeline, REC-Timecode und Playhead.', 5, 'full',
    [T('text', 'Titel', 'Rohschnitt'), T('sub', 'Untertitel', ''), T('tc', 'Timecode', '')], brand=True)
add('tier-list', 'Tier-Liste', G_LST, 'Eine Tier-Liste faellt ein, ein Begriff fliegt in die oberste Stufe.', 5, 'below',
    [T('title', 'Titel', 'Die *Reihenfolge*'), L('items', 'Begriffe (je Zeile eins)', 'Idee|Skript|Dreh|Schnitt|Reel'), S('look', 'Look', 'glass', [('glass', 'Glas'), ('', 'Voll')])], brand=True)
add('messages', 'iMessage-Nachrichten', G_LST, 'Nachrichten poppen nacheinander auf und stapeln sich.', 5, 'below',
    [L('text', 'Nachrichten', 'Hast du kurz Zeit?|Das musst du sehen!'), T('title', 'Titel', 'Nachrichten'), N('y', 'Hoehe (0-1)', 0.6, 0, 1, 0.01)], brand=True)
add('comment-box', 'Kommentar-Feld', G_LST, 'Ein Kommentar-Sheet tippt dein Wort, postet es, Herz und Antwort.', 5, 'above',
    [T('text', 'Wort', 'INFO')], brand=True)
add('countdown-flip', 'Countdown 3-2-1', G_LST, 'Flip-Uhr ueber dem Kopf zaehlt runter.', 3, 'above',
    [N('from', 'Start bei', 3, 2, 10, 1)], brand=True)
add('select-resize', 'Markieren & vergroessern', G_LST, 'Eine Auswahlbox greift deine Zahl, ein Cursor zieht sie groesser.', 3, 'above',
    [T('text', 'Zahl', '2X')])

# ---- Reels & Bilder
add('orbit', 'Orbit', G_IMG, 'Deine Reels kreisen um den Kopf: vorne unten, hinten oben.', 4, 'side',
    [I(), N('count', 'Anzahl', 6, 2, 12, 1), N('speed', 'Tempo', 1.0, 0.3, 3, 0.1), N('size', 'Groesse', 1.0, 0.5, 2, 0.1)], brand=True, behind=True)
add('noise', 'Reels stapeln sich', G_IMG, 'Reels stapeln sich hinter dem Kopf, eins alle 0,25 s.', 4, 'behind',
    [I(), N('size', 'Groesse', 1.0, 0.5, 2, 0.1)], behind=True)
add('lineup', 'Kachel-Fächer', G_IMG, 'Nummerierte Kacheln faechern sich ueber dem Kopf auf.', 4, 'above',
    [L('text', 'Kacheln', 'Hook|Story|Beweis|Angebot')], brand=True)
add('carousel-spin', '3D-Karussell', G_IMG, 'Deine Reels drehen sich im 3D-Karussell und bremsen ab.', 4, 'side',
    [I(), N('count', 'Anzahl', 8, 3, 16, 1), N('size', 'Groesse', 1.0, 0.5, 2, 0.1), N('turns', 'Umdrehungen', 1.5, 0.5, 4, 0.1)], behind=True)
add('fan-build', 'Karten-Fächer', G_IMG, 'Deine Cover werden nacheinander zu einem Faecher hinter dem Kopf.', 4, 'behind',
    [I(), N('count', 'Anzahl', 13, 5, 20, 1)], behind=True)
add('phone-fan', 'Handy-Fächer', G_IMG, 'Reels faechern sich wie Handys unter einer Headline.', 4, 'below',
    [I(), L('text', 'Headline', 'Meine besten|Reels')])
add('profile-wall', 'Profil-Wand', G_IMG, 'Dein Raster fuellt die Wand hinter dir, ein Zaehler tickt hoch.', 4, 'behind',
    [I(), N('count', 'Anzahl', 12, 6, 30, 1), T('label', 'Beschriftung', 'Reels')], behind=True)
add('place-in-grid', 'In das Profil-Raster', G_IMG, 'Du schrumpfst in die Mitte deines 3x3-Rasters, 8 Reels poppen drumherum.', 5, 'full',
    [I(), L('views', '9 Aufrufzahlen', '12K|8K|44K|3K|19K|7K|101K|5K|23K')])
add('check-pills', 'Karo-Raum mit Pillen', G_IMG, 'Karopapier-Raum, Reel-Boards dahinter, ein Cursor klickt Pillen an.', 4, 'behind',
    [L('text', 'Pillen', 'Hook|Story|CTA'), I()], behind=True)
add('broll-split', 'Split-Screen B-Roll', G_IMG, 'B-Roll oben mit Preis-Sticker, du unten.', 4, 'full',
    [I(), T('text', 'Sticker', '0 €')])
add('reel-frame', 'Reel-Rahmen', G_IMG, 'Dein Video schrumpft zu einer Instagram-Reel-Karte.', 4, 'full',
    [T('text', 'Handle', '@deinname')])
add('shortcut-rain', 'Tastatur-Regen', G_IMG, 'Tastaturtasten regnen hinter dir herunter.', 4, 'behind',
    [L('text', 'Tasten', 'Strg|C|V|Z'), N('count', 'Anzahl', 18, 6, 40, 1)], behind=True)

# ---- Kamera & Look
add('slow-push', 'Langsamer Push-in', G_CAM, 'Ruhige Kamerafahrt auf dein Gesicht, der Raum verschwimmt.', 5, 'cam',
    [N('zoom', 'Zoom', 1.3, 1.1, 2, 0.05), N('blur', 'Unschärfe', 1.0, 0, 3, 0.1)])
add('lean-in', 'Punch-in auf ein Wort', G_CAM, 'Schneller Zoom auf ein Wort.', 1.2, 'cam',
    [N('zoom', 'Zoom', 1.3, 1.1, 2, 0.05), N('speed', 'Tempo', 1.0, 0.3, 3, 0.1)])
add('locked-on', 'Gesichts-Fokus', G_CAM, 'Eckklammern rasten am Gesicht ein, die Kamera folgt.', 3, 'cam',
    [N('zoom', 'Zoom', 1.35, 1.1, 2, 0.05), T('text', 'Tag', '')])
add('spotlight', 'Spotlight', G_CAM, 'Licht aus, nur du bleibst hell.', 4, 'full',
    [T('text', 'Leuchtwort', ''), C('color', 'Farbe', ''), N('push', 'Zoom-Push', 1.0, 1, 1.5, 0.05),
     S('look', 'Look', '', [('', 'Standard'), ('sparkle', 'Glitzer')])], behind=True)
add('moody', 'Farb-Look', G_CAM, 'Ein Farb-Grading ueber das Video.', 4, 'full', [S('grade', 'Look', 'moody', GRADES)])
add('swipe', 'Vorher/Nachher-Schieber', G_CAM, 'Ein Schieber wischt ueber das Bild: vorher / nachher.', 3, 'full',
    [S('grade', 'Nachher-Look', 'moody', GRADES)])
add('dot-reveal', 'Punkt-Reveal', G_CAM, 'Das Bild baut sich aus leuchtenden Punkten auf.', 3, 'full',
    [C('color', 'Farbe', ''), N('cell', 'Punktgroesse', 12, 6, 40, 1)])
add('rabbit-hole', 'Kaninchenbau', G_CAM, 'Das Bild tunnelt sich in sich selbst, drehend.', 3, 'full',
    [N('ratio', 'Verhaeltnis', 0.8, 0.5, 0.95, 0.01), N('speed', 'Tempo', 1.0, 0.3, 3, 0.1), N('spin', 'Drehung', 1.0, 0, 3, 0.1)])
add('uninstall', 'Glitch-Uninstall', G_CAM, 'Ein glitchiger Balken zerlegt das Bild.', 3, 'full',
    [T('text', 'Text', 'Alte Gewohnheit')], brand=True)
add('pause-point', 'Standbild + Pfeil', G_CAM, 'Bild friert ein, ein handgezeichneter Pfeil zeigt auf dich.', 3, 'side',
    [T('text', 'Beschriftung', 'Das bin ich'), C('color', 'Farbe', ''), N('label_x', 'Label-X (0-1)', 0.7, 0, 1, 0.01)])
add('wave-trim', 'Wellenform-Trim', G_CAM, 'Stille Teile deiner Stimme werden auf dem Bildschirm weggeschnitten.', 4, 'above', [])
add('tap', 'Folgen-Button', G_CAM, 'Ein Folgen-Button poppt auf und wechselt zu "Folge ich".', 3, 'side',
    [X('at', 'Wechsel bei (Sek.)', ''), N('x', 'Position X', 0.5, 0, 1, 0.01), N('y', 'Position Y', 0.8, 0, 1, 0.01), C('color', 'Farbe', '')])

# Zeit-Optionen: abs = absolute Videosekunden (werden auf die Schnittzeit umgerechnet)
TIMES = {'todo': {'ticks': 'abs'}, 'checklist': {'ticks': 'abs', 'starts': 'abs'}, 'tap': {'at': 'abs'}, 'apple-toggles': {'ticks': 'rel'}}
for e in E:
    for p in e['params']:
        if p['type'] == 'times':
            p['mode'] = TIMES.get(e['id'], {}).get(p['key'], 'abs')

out = dict(effects=E, groups=[G_TXT, G_LST, G_IMG, G_CAM])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'catalog.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(E), 'Effekte')
