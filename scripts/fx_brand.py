#!/usr/bin/env python3
"""fx_brand.py: Effekte-Skill (51 Effekte) im Marken-Look.

Laedt den Effekte-Skill (~/.claude/skills/effects/scripts/fx.py) unveraendert als Modul und
ersetzt die Effekte, die im Original Claude-/Vibha-gebrandet sind (Orange, Gelb, Rot, Inter,
@vibha.in.progress), durch Brand-Versionen. Tracking, Personen-Maske ("hinter dem Kopf"),
Plan-JSON und Rendering kommen weiter aus dem Skill.

Standard-Look: Burgund #6E1D1D, Dunkles Weinrot #3E0F0F, Warmes Beige #EAD7C3, Creme #F7F2E9,
Taupe #A7A095, Salbei-Grau #B7BCAE. Schriften: Anton (Headline), Cormorant Garamond Italic
(Akzent, `*wort*`), Cormorant Garamond (Fliesstext). Panels: Glas (Weinrot, ca. 70 % deckend).

Aufruf wie fx.py, aber mit der Skill-venv (mediapipe):
  ~/.claude/skills/effects/.venv/Scripts/python.exe scripts/fx_brand.py --plan plan.json in.mp4 out.mp4 [--width 1080]
  ... --still 1.2,3.5   (nur Standbilder, Ziel = out.png)

Ueberschriebene Effekte: headline-wall, reject-stamp, checklist, todo, tier-list (look=glass),
timeline, countdown-flip, orbit, comment-box, library-widget (neu); match-cut mit deutschem Text.
"""
import os, sys, math, random, importlib.util
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.join(os.path.expanduser('~'), '.claude', 'skills', 'effects', 'scripts', 'fx.py')
_spec = importlib.util.spec_from_file_location('fx', SKILL)
fx = importlib.util.module_from_spec(_spec); sys.modules['fx'] = fx; _spec.loader.exec_module(fx)

# ------------------------------------------------------------------ Marke
def hexrgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
BURG, WINE, BEIGE = hexrgb('#6E1D1D'), hexrgb('#3E0F0F'), hexrgb('#EAD7C3')
CREME, TAUPE, SAGE = hexrgb('#F7F2E9'), hexrgb('#A7A095'), hexrgb('#B7BCAE')

FD = os.path.join(ROOT, 'assets', 'fonts')
_A, _C, _CI = (os.path.join(FD, n) for n in ('Anton-Regular.ttf', 'CormorantGaramond.ttf', 'CormorantGaramond-Italic.ttf'))
fx.FONT.update(bold=_A, anton=_A, serif=_CI, didonei=_CI, didone=_C, didoneb=_C, mono=_C, hand=_CI,
               ui=_C, uim=_C, uib=_C, mont=_C, monts=_C, montb=_C)
fx.WGHT.clear()
fx.WGHT.update(ui=(500,), uim=(600,), uib=(700,), serif=(500,), didonei=(500,), mont=(500,), monts=(600,), montb=(700,))
fx._fc.clear()

fx.MATCH_TXT = ('ein Take rein und alle Schnitte zurück bevor die Wäsche trocken war früher Stunden mit Pausen und '
                'Versprechern am Computer verbracht jetzt läuft die Timeline von allein kein CapCut keine Technik nur '
                'Internet und ein Abo die Reels sehen immer gleich aus Farben Schriften Style sitzen Feierabend '
                'ohne Frust und Nerven').split()

clamp, ease_out, ease_io, ease_back, fade, pop = fx.clamp, fx.ease_out, fx.ease_inout, fx.ease_back, fx.fade, fx.pop
place, comp, rrect, shadowed, cached = fx.place, fx.comp, fx.rrect, fx.shadowed, fx.cached
A = lambda col, a=255: tuple(col) + (a,)


def font(kind, size): return fx.font(kind, size)


def txt(im, xy, s, kind, size, col, a=255, anchor='lm'):
    ImageDraw.Draw(im).text(xy, s, font=font(kind, size), fill=A(col, a), anchor=anchor)


def bglass(c, w, h, r, cx, cy, amt=0.72, tint=WINE):
    """Glas-Panel in Weinrot: unscharfer Hintergrund + Marken-Tint (amt = Deckkraft des Tints)."""
    return fx.glass(c, w, h, r, cx, cy, amt=amt, tint=tint, blur=max(10, int(c.W / 45)), alpha=255, liquid=False)


def over(base, draw_fn):
    """Zeichnet halbtransparent auf eine Ebene und legt sie per alpha_composite ueber `base`."""
    ov = Image.new('RGBA', base.size, (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(ov)); base.alpha_composite(ov); return base


def tt(s, size, kind, col, **kw): return fx.text_img(s, size, kind, col, **kw)


def lst(v, t0=0.0):
    return [float(x) - t0 for x in str(v).split('|')]


# ------------------------------------------------------------------ 1 Headline-Wall
@fx.effect('headline-wall', 'Wand aus Headline-Karten hinter dem Kopf, dann Gesamtzahl davor (Brand)')
def brand_wall(c, e):
    W, H = c.W, c.H; u = W / 1080; al = fade(c, e)
    items = [x.split('::') for x in e.o.get('text', 'Das ist der Titel::DEINE MARKE').split('|')]
    looks = [(CREME, WINE, BURG), (BURG, CREME, BEIGE), (BEIGE, WINE, BURG), (WINE, BEIGE, CREME)]
    def hcard(i):
        title, meta = (items[i % len(items)] + [''])[:2]; bg, fg, ac = looks[i % len(looks)]
        cw = int(W * 0.54); f = font('anton', cw * 0.098); lines, cur = [], ''
        for w_ in title.upper().split(' '):
            tst = (cur + ' ' + w_).strip()
            if f.getlength(tst) > cw * 0.84 and cur: lines.append(cur); cur = w_
            else: cur = tst
        lines.append(cur); lh = cw * 0.125; chh = int(cw * 0.08 + lh * len(lines) + cw * 0.17)
        im = rrect(cw, chh, cw * 0.055, A(bg)); d = ImageDraw.Draw(im)
        for j, ln in enumerate(lines): d.text((cw * 0.08, cw * 0.065 + j * lh), ln, font=f, fill=A(fg))
        my = chh - cw * 0.085; r_ = cw * 0.022
        d.ellipse([cw * 0.08, my - r_, cw * 0.08 + 2 * r_, my + r_], fill=A(ac))
        d.text((cw * 0.08 + 4 * r_, my), (meta or 'DEINE MARKE').upper(), font=font('uib', cw * 0.05), fill=A(fg, 190), anchor='lm')
        return shadowed(im, 14, 8, 105)
    N = int(e.o.get('count', 12))
    cards = cached(e, 'cards', lambda: [hcard(i) for i in range(N)])
    pos = cached(e, 'pos', lambda: [(random.Random(i * 7 + 1).uniform(0.22, 0.78), random.Random(i * 7 + 2).uniform(0.07, 0.40),
                                      random.Random(i * 7 + 3).uniform(-8, 8)) for i in range(N)])
    gap = float(e.o.get('gap', 0.07))
    for i in range(N):
        t0 = i * gap
        if c.lt < t0: break
        x, y, r = pos[i]; kk = ease_back((c.lt - t0) / 0.22)
        place(c, cards[i], x * W, y * H, 0.55 + 0.45 * kk, r, al * clamp((c.lt - t0) / 0.06), behind=True)
    t1 = N * gap + 0.1
    if c.lt > t1:
        a = tt(e.o.get('total', '0'), 120 * u, 'anton', CREME); b = fx.rich(e.o.get('label', 'Minuten *selbst* geschnitten'), 46 * u, 'uib', CREME, BEIGE, 'serif')
        pw = int(a.width + b.width + 34 * u); ph = int(max(a.height, b.height) + 8 * u)
        pill = rrect(pw, ph, ph * 0.3, A(BURG, 246))
        pill.alpha_composite(a, (int(10 * u), (ph - a.height) // 2)); pill.alpha_composite(b, (int(a.width + 4 * u), (ph - b.height) // 2 + int(2 * u)))
        place(c, shadowed(pill, 18, 8, 110), W / 2, max(c.fy + c.fw * 1.8, H * 0.6), 0.6 + 0.4 * pop(c, t1, 0.3), -3,
              al * clamp((c.lt - t1) / 0.08), guard=True)


# ------------------------------------------------------------------ 2 Reject-Stamp
@fx.effect('reject-stamp', 'Stempel knallt aufs Bild (Brand)')
def brand_stamp(c, e):
    word = e.o.get('text', 'NICHT VON MIR').upper()
    def build():
        t = fx.fit_text(word, c.W * 0.60, 'anton', 200, fill=BURG); pad = int(t.height * 0.16)
        im = Image.new('RGBA', (t.width + 4 * pad, t.height + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        bw = max(6, pad // 2)
        d.rounded_rectangle([3, 3, im.width - 4, im.height - 4], 18, fill=A(CREME, 240), outline=A(BURG), width=bw)
        d.rounded_rectangle([3 + bw + 6, 3 + bw + 6, im.width - 4 - bw - 6, im.height - 4 - bw - 6], 10, outline=A(BURG, 150), width=2)
        im.alpha_composite(t, (2 * pad, pad))
        a = np.asarray(im.split()[3], np.float32) * np.clip(np.random.default_rng(3).uniform(0.62, 1.6, (im.height, im.width)), 0, 1)
        im.putalpha(Image.fromarray(a.astype(np.uint8)))
        return im
    st = cached(e, 's', build)
    k = clamp(c.lt / 0.16); sc = 2.3 - 1.3 * k * k
    if 0.16 < c.lt < 0.45:
        a = (0.45 - c.lt) / 0.29 * c.W * 0.012; rnd = np.random.default_rng(int(c.t * 30))
        M = np.float32([[1, 0, rnd.uniform(-a, a)], [0, 1, rnd.uniform(-a, a)]])
        c.img = cv2.warpAffine(c.img, M, (c.W, c.H), borderMode=cv2.BORDER_REFLECT)
    y = clamp(float(e.o['y']) * c.H if 'y' in e.o else c.fy + c.fw * 2.7, 0, c.H * 0.85)
    place(c, shadowed(st, 10, 6, 90), c.W / 2, y, sc, float(e.o.get('angle', 9)), k * clamp((e.d - c.lt) / 0.2), guard=True)


# ------------------------------------------------------------------ 3 Checklist
@fx.effect('checklist', 'Glas-Checkliste unter dem Kinn: Schritt dreht, dann Haken (Brand)')
def brand_checklist(c, e):
    W, H = c.W, c.H; u = W / 1080; al = fade(c, e)
    rows = e.o.get('text', 'Eins|Zwei|Drei').split('|'); n = len(rows)
    done_at = lst(e.o['ticks'], e.start) if 'ticks' in e.o else [0.3 + max(0.4, e.d - 0.55) * (i + 1) / n for i in range(n)]
    starts = lst(e.o['starts'], e.start) if 'starts' in e.o else [0.3] + done_at[:-1]
    cw = W * 0.86; rh = 104 * u; hh = 120 * u; chh = hh + rh * n + 30 * u
    y0 = min(max(c.fy + c.fw * 1.35, H * 0.42), H * 0.93 - chh); cy = y0 + chh / 2 + (1 - ease_out(c.lt / 0.35)) * H * 0.12
    g = bglass(c, cw, chh, 40 * u, W / 2, cy); d = ImageDraw.Draw(g)
    d.text((48 * u, hh / 2), e.o.get('title', 'Währenddessen'), font=font('serif', 62 * u), fill=A(CREME), anchor='lm')
    nd = sum(c.lt >= t for t in done_at)
    d.text((cw - 40 * u, hh / 2), f'{nd}/{n}', font=font('anton', 34 * u), fill=A(BEIGE), anchor='rm')
    d.line([(36 * u, hh), (cw - 36 * u, hh)], fill=A(BEIGE, 70), width=max(1, int(2 * u)))
    for i, label in enumerate(rows):
        y = hh + 15 * u + rh * i + rh / 2; x = 62 * u; r_ = 25 * u
        if c.lt >= done_at[i]:
            q = ease_back((c.lt - done_at[i]) / 0.25); rr = r_ * (0.6 + 0.4 * q)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=A(CREME)); fx.tick(d, x - rr * 0.5, y - rr * 0.45, rr, A(BURG), w=int(5 * u))
            fc = A(CREME)
        elif c.lt >= starts[i]:
            a0 = (c.lt * 540) % 360; d.ellipse([x - r_, y - r_, x + r_, y + r_], outline=A(CREME, 70), width=int(5 * u))
            d.arc([x - r_, y - r_, x + r_, y + r_], a0, a0 + 100, fill=A(BEIGE), width=int(5 * u)); fc = A(CREME)
        else:
            d.ellipse([x - r_, y - r_, x + r_, y + r_], outline=A(CREME, 90), width=int(4 * u)); fc = A(CREME, 120)
        d.text((x + 52 * u, y), label.upper(), font=font('anton', 42 * u), fill=fc, anchor='lm')
    place(c, shadowed(g, 24, 12, 120), W / 2, cy, 1, 0, al * clamp(c.lt / 0.12), guard=True)


# ------------------------------------------------------------------ 4 To-Do
@fx.effect('todo', 'Checklisten-Karte neben dem Kopf, hakt beim Sprechen ab (Brand)')
def brand_todo(c, e):
    items = e.o.get('text', 'Eins|Zwei').split('|'); n = len(items)
    ticks = lst(e.o['ticks'], e.start) if e.o.get('ticks') else [e.d * (i + 1) / (n + 1) for i in range(n)]
    cw = int(c.W * float(e.o.get('width', 0.46))); lh = int(cw * 0.19); pad = int(cw * 0.085); head = int(cw * 0.24)
    ch = pad + head + lh * n + pad
    im = rrect(cw, ch, cw * 0.075, A(CREME, 246)); d = ImageDraw.Draw(im)
    ti = fx.rich(e.o.get('title', 'Das *brauchst* du'), cw * 0.125, 'uib', WINE, BURG, 'serif')
    im.alpha_composite(ti, (int(pad * 0.55), int(pad * 0.45)))
    d.line([(pad, pad + head - lh * 0.12), (cw - pad, pad + head - lh * 0.12)], fill=A(TAUPE, 160), width=2)
    for i, it in enumerate(items):
        y = pad + head + lh * i + lh / 2; r_ = lh * 0.3; x = pad + r_
        d.ellipse([x - r_, y - r_, x + r_, y + r_], outline=A(TAUPE), width=3)
        if c.lt >= ticks[i]:
            k = ease_out((c.lt - ticks[i]) / 0.25); rr = r_ * (0.55 + 0.45 * k)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=A(BURG)); fx.tick(d, x - rr * 0.5, y - rr * 0.46, rr, A(CREME), w=max(3, int(r_ * 0.2)))
        d.text((pad + r_ * 2 + lh * 0.28, y), it.upper(), font=font('anton', lh * 0.42), fill=A(WINE), anchor='lm')
    side = e.o.get('side', 'right')
    x = c.W * 0.04 + cw / 2 if side == 'left' else c.W * 0.96 - cw / 2
    place(c, shadowed(im, 14, 8, 90), x, max(ch / 2 + c.H * 0.05, c.fy - c.fw * 1.4), 0.82 + 0.18 * ease_back(c.lt / 0.3), 0,
          clamp(c.lt / 0.12) * clamp((e.d - c.lt) / 0.2), guard=True)


# ------------------------------------------------------------------ 5/7 Tier-List
@fx.effect('tier-list', 'Tier-List: Stufen 1-5, Begriffe fliegen der Reihe nach rein (Brand, look=glass)')
def brand_tier(c, e):
    W, H = c.W, c.H; u = W / 1080; al = fade(c, e)
    items = [x for x in str(e.o.get('items', 'Eins|Zwei|Drei')).split('|') if x.strip()] or ['Eins']; n = len(items)
    times = lst(e.o['times'], e.start) if e.o.get('times') else [0.5 + max(0.6, e.d - 1.2) * i / max(n, 1) for i in range(n)]
    times = (times + [times[-1]] * n)[:n]
    glassy = e.o.get('look') == 'glass'
    ttl = cached(e, 'ttl', lambda: fx.rich(e.o.get('title', 'Die *Reihenfolge*'), W * 0.105, 'anton', *((CREME, BEIGE) if e.o.get('dark') else (WINE, BURG)), 'serif', shadow=0))
    if ttl.width > W * 0.92: ttl = ttl.resize((int(W * 0.92), int(ttl.height * W * 0.92 / ttl.width)), Image.LANCZOS)
    place(c, ttl, W / 2, max(ttl.height * 0.6, c.fy - c.fw * 1.65), 0.9 + 0.1 * ease_out(c.lt / 0.3), 0, al * clamp(c.lt / 0.15), behind=True)
    cw = int(W * 0.78); rh = int(W * 0.088); pad = int(W * 0.014); chh = pad * 2 + rh * n + pad * (n - 1)
    chip = [(BURG, CREME), (WINE, CREME), (BEIGE, WINE), (TAUPE, WINE), (SAGE, WINE)]
    amt = 0.5 if glassy else 0.74
    top = min(H * 0.95 - chh, max(c.fy + c.fw * 1.4, H * 0.45)); by = top + chh / 2 + (1 - ease_back(c.lt / 0.35)) * H * 0.12; bx = W / 2
    g = bglass(c, cw, chh, W * 0.03, bx, by, amt=amt)
    def draw(d):
        for i in range(n):
            y = pad + i * (rh + pad); col, tc = chip[i % 5]
            d.rounded_rectangle([pad, y, pad + rh, y + rh], rh * 0.18, fill=A(col))
            d.text((pad + rh / 2, y + rh / 2 + 1), str(i + 1), font=font('anton', rh * 0.52), fill=A(tc), anchor='mm')
            d.rounded_rectangle([pad * 2 + rh, y, cw - pad, y + rh], rh * 0.18, fill=A(CREME, 34 if glassy else 28), outline=A(CREME, 70), width=2)
    over(g, draw)
    place(c, shadowed(g, 18, 10, 110), bx, by, 1, 0, al * clamp(c.lt / 0.12), guard=True)
    f = font('anton', rh * 0.40)
    for i, it in enumerate(items):
        if c.lt < times[i]: continue
        pw = f.getlength(it.upper()) + rh * 0.7; pill = shadowed(rrect(pw, rh * 0.68, rh * 0.34, A(CREME)), 8, 4, 100)
        ImageDraw.Draw(pill).text((pill.width / 2, pill.height / 2 + 1), it.upper(), font=f, fill=A(WINE), anchor='mm')
        tx = bx - cw / 2 + pad * 3 + rh + (pill.width) / 2 - 14; ty = by - chh / 2 + pad + i * (rh + pad) + rh / 2
        q = ease_back((c.lt - times[i]) / 0.45); sx, sy = W * 1.05, ty - H * 0.04
        place(c, pill, sx + (tx - sx) * q, sy + (ty - sy) * q, 1.2 - 0.2 * clamp(q), 14 * (1 - clamp(q)), al * clamp((c.lt - times[i]) / 0.1), guard=True)


# ------------------------------------------------------------------ 6 Timeline
@fx.effect('timeline', 'Burgund-Film-Look mit Editing-Timeline, Timecode und Playhead (Brand)')
def brand_timeline(c, e):
    W, H = c.W, c.H; k = fx.ramp(c, e, 0.2, 0); m = c.m[..., None]; al = fade(c, e)
    lum = (c.img @ np.float32([0.299, 0.587, 0.114]))[..., None]
    bg = np.clip(lum * np.float32([0.56, 0.17, 0.17]) + 0.02, 0, 1); you = np.clip(c.img * np.float32([1.03, 0.93, 0.9]), 0, 1)
    c.img = c.img * (1 - k) + (you * m + bg * (1 - m)) * k; fx.vignette(c, 0.45 * k)
    sl = (1 - ease_out(c.lt / 0.35)) * W * 0.08; tb = clamp(c.lt / 0.15) * al
    secs = 18 + int(c.lt * 3)
    rec = tt(f"{e.o.get('tc', 'REC')}  00:{secs:02d}", W * 0.034, 'anton', BEIGE)
    dot = Image.new('RGBA', (int(rec.height * 0.34),) * 2, (0, 0, 0, 0)); ImageDraw.Draw(dot).ellipse([0, 0, dot.width - 1, dot.width - 1], fill=A(CREME))
    comp(c, dot, W * 0.065 - sl, H * 0.075 + (rec.height - dot.height) / 2, tb * (1.0 if int(c.lt * 2.5) % 2 == 0 else 0.35), guard=True)
    comp(c, rec, W * 0.065 + dot.width * 1.5 - sl, H * 0.075, tb, guard=True)
    ti = cached(e, 'ti', lambda: tt(e.o.get('text', "LOS GEHT'S"), W * 0.14, 'anton', CREME, shadow=10))
    comp(c, ti, W * 0.055 - sl, H * 0.075 + rec.height * 0.85, tb, guard=True)
    su = cached(e, 'su', lambda: tt(e.o.get('sub', 'die Timeline'), W * 0.058, 'serif', BEIGE, shadow=6))
    comp(c, su, W * 0.065 - sl, H * 0.075 + rec.height * 0.85 + ti.height * 0.88, tb, guard=True)
    pw, phh = int(W * 0.9), int(H * 0.19); py = H * 0.755 + (1 - ease_out((c.lt - 0.1) / 0.35)) * H * 0.3
    lay = rrect(pw, phh, W * 0.03, (36, 8, 8, 215), A(BEIGE, 110), 2); d = ImageDraw.Draw(lay)
    for j in range(4): d.text((pw * (0.05 + 0.3 * j), phh * 0.12), f'00:0{j}', font=font('anton', W * 0.026), fill=A(TAUPE), anchor='lm')
    clips = [(r, a, b) for r, segs in enumerate([[(0.04, 0.24), (0.26, 0.5), (0.53, 0.76), (0.79, 0.96)], [(0.04, 0.3), (0.33, 0.45), (0.48, 0.7)],
                                                  [(0.04, 0.55), (0.6, 0.96)]]) for a, b in segs]
    p = 0.04 + 0.92 * clamp(c.lt / (e.d * 0.95)); ph_x = pw * p
    glow = Image.new('RGBA', (pw, phh), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    for r, a, b in clips:
        y0 = phh * (0.27 + 0.235 * r); x0, x1 = pw * a, pw * b; on = pw * a < ph_x
        d.rounded_rectangle([x0, y0, x1, y0 + phh * 0.17], phh * 0.04, fill=A(BEIGE) if on else A(BURG))
        if on: gd.rounded_rectangle([x0, y0, x1, y0 + phh * 0.17], phh * 0.04, fill=A(BEIGE, 170))
    d.line([(ph_x, phh * 0.2), (ph_x, phh * 0.97)], fill=A(CREME), width=max(3, W // 300))
    gd.line([(ph_x, phh * 0.2), (ph_x, phh * 0.97)], fill=A(CREME), width=max(8, W // 100))
    from PIL import ImageFilter
    lay = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(W // 90)), lay)
    comp(c, lay, (W - pw) / 2, py, al, guard=True)


# ------------------------------------------------------------------ 8 Glas-Widget "Bibliothek"
@fx.effect('library-widget', 'Glas-Widget mit Kachel-Mosaik "Bibliothek" neben dem Kopf (Brand)')
def brand_library(c, e):
    W, H = c.W, c.H; u = W / 1080; al = fade(c, e)
    S = int(W * 0.28); SH = S * 1.24; cx = W - 24 * u - S / 2; cy = max(SH / 2 + H * 0.05, c.fy - c.fw * 0.45)
    g = bglass(c, S, SH, S * 0.1, cx, cy, amt=0.62)
    def draw(d):
        cols = [BURG, BEIGE, TAUPE, SAGE, CREME, BURG, SAGE, BEIGE, WINE]
        gx0, gy0 = S * 0.12, S * 0.27; cell = (S - 2 * gx0 - 2 * S * 0.035) / 3
        for i in range(9):
            r_, c_ = divmod(i, 3); q = ease_back((c.lt - 0.25 - 0.06 * i) / 0.3)
            if q <= 0: continue
            sz = cell * clamp(q, 0, 1.08); x = gx0 + c_ * (cell + S * 0.035) + (cell - sz) / 2; y = gy0 + r_ * (cell + S * 0.035) + (cell - sz) / 2
            d.rounded_rectangle([x, y, x + sz, y + sz], cell * 0.2, fill=A(cols[i], 235))
    over(g, draw)
    d = ImageDraw.Draw(g)
    d.text((S * 0.12, S * 0.14), e.o.get('title', 'BIBLIOTHEK').upper(), font=font('anton', S * 0.11), fill=A(CREME), anchor='lm')
    d.text((S * 0.12, SH - S * 0.09), e.o.get('text', 'für deine Videos'), font=font('serif', S * 0.1), fill=A(BEIGE), anchor='lm')
    place(c, shadowed(g, 16, 8, 100), cx, cy + bob(c), 0.7 + 0.3 * pop(c, 0.0, 0.35), 0, al * clamp(c.lt / 0.1), guard=True)


def bob(c): return 5 * math.sin(c.lt * 3.0)


# ------------------------------------------------------------------ 9 Countdown-Flip
@fx.effect('countdown-flip', '3-2-1 Flip-Clock ueber dem Kopf (Brand)')
def brand_countdown(c, e):
    n0 = int(e.o.get('from', 3)); seg = e.d / n0
    i = min(n0 - 1, int(c.lt / seg)); cur, prev = n0 - i, n0 - i + 1
    f = clamp((c.lt - i * seg) / 0.3) if i > 0 else 1.0
    tw, th = int(c.W * 0.25), int(c.W * 0.31)
    def half(num, top):
        im = rrect(tw, th, tw * 0.1, A(BURG)); d = ImageDraw.Draw(im)
        d.text((tw / 2, th / 2 + th * 0.03), str(num), font=font('anton', th * 0.66), fill=A(CREME), anchor='mm')
        return im.crop((0, 0, tw, th // 2)) if top else im.crop((0, th // 2, tw, th))
    hv = cached(e, 'h', lambda: {(n, t): half(n, t) for n in range(0, n0 + 2) for t in (True, False)})
    im = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    im.paste(hv[(cur, True)], (0, 0)); im.paste(hv[(prev if f < 1 else cur, False)], (0, th // 2))
    if f < 0.5:
        h = max(1, int(th / 2 * (1 - 2 * f))); im.paste(hv[(prev, True)].resize((tw, h)), (0, th // 2 - h))
    elif f < 1:
        h = max(1, int(th / 2 * (2 * f - 1))); im.paste(hv[(cur, False)].resize((tw, h)), (0, th // 2))
    ImageDraw.Draw(im).line([(0, th // 2), (tw, th // 2)], fill=A(WINE), width=5)
    y = max(th / 2 + c.H * 0.04, c.fy - c.fw * 2.3)
    place(c, shadowed(im, 16, 10, 120), c.W / 2 * 0.6 + c.fx * 0.4, y, 0.7 + 0.3 * ease_back(c.lt / 0.3), 0, clamp((e.d - c.lt) / 0.2), behind=True)
    la = float(e.o.get('label_at', e.d * 0.55))
    if e.o.get('label') and c.lt >= la:
        u = c.W / 1080; lab = fx.rich(e.o['label'], 58 * u, 'uib', CREME, BEIGE, 'serif')
        pw, ph = lab.width + 56 * u, lab.height + 24 * u; g = bglass(c, pw, ph, ph / 2, c.W / 2, c.fy + c.fw * 1.9, amt=0.7)
        g.alpha_composite(lab, (int((pw - lab.width) / 2), int((ph - lab.height) / 2)))
        place(c, shadowed(g, 12, 6, 90), c.W / 2, c.fy + c.fw * 1.9, 0.7 + 0.3 * pop(c, la, 0.3), 0, clamp((c.lt - la) / 0.1) * clamp((e.d - c.lt) / 0.2), guard=True)


# ------------------------------------------------------------------ 10 Orbit
class ClipReader:
    """Liest ein Reel fortlaufend (ein Frame pro Render-Frame); springt nur, wenn noetig."""
    def __init__(self, path, offset):
        self.cap = cv2.VideoCapture(path); self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1; self.off = int(offset * self.fps); self.cur = -10 ** 6; self.last = None

    def get(self, t):
        idx = (self.off + int(round(t * self.fps))) % self.n
        if idx == self.cur: return self.last
        if idx != self.cur + 1: self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = self.cap.read()
        if not ok:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0); ok, fr = self.cap.read()
        self.cur = idx
        if ok: self.last = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        return self.last


@fx.effect('orbit', 'Reels kreisen um den Kopf: vorne unten, hinten oben (Brand, Reels laufen als Video)')
def brand_orbit(c, e):
    K = int(e.o.get('count', 6)); cw = int(c.W * float(e.o.get('size', 0.2))); op = float(e.o.get('opacity', 0.86))
    clips = e.o.get('clips')
    if clips:
        rd = cached(e, 'rd', lambda: [ClipReader(os.path.join(ROOT, clips[i % len(clips)]), 1.0 + 9.0 * (i // len(clips)) + 2.0 * (i % len(clips))) for i in range(K)])
        cards = [fx.card(r.get(c.lt), cw) for r in rd]
    else:
        cards = cached(e, 'cards', lambda: [fx.card(im, cw) for im in e.cards])
    intro, out = ease_out(c.lt / 0.4), clamp((e.d - c.lt) / 0.25)
    rx, ry = c.W * 0.38 * intro, max(c.fw * 1.5, c.H * 0.1); oy = c.fy + c.fw * 0.9
    items = [(math.sin(i * 2 * math.pi / K + c.lt * float(e.o.get('speed', 1.9))), i * 2 * math.pi / K + c.lt * float(e.o.get('speed', 1.9)), i) for i in range(K)]
    for depth, th, i in sorted(items):
        place(c, cards[i % len(cards)], c.fx + rx * math.cos(th), oy + ry * math.sin(th), (0.78 + 0.24 * (depth + 1) / 2) * (0.5 + 0.5 * intro),
              -6 * math.cos(th), op * out * clamp(c.lt / 0.15), behind=depth < 0, guard=depth >= 0)


# ------------------------------------------------------------------ 11 Comment-Box
def emoji(ch, size):
    k = (ch, int(size))
    if k not in _emo:
        try:
            f = ImageFont.truetype('C:/Windows/Fonts/seguiemj.ttf', 109)
            im = Image.new('RGBA', (200, 200), (0, 0, 0, 0)); ImageDraw.Draw(im).text((20, 10), ch, font=f, embedded_color=True)
            im = im.crop(im.getbbox()); _emo[k] = im.resize((int(size), max(1, int(size * im.height / im.width))), Image.LANCZOS)
        except Exception:
            _emo[k] = None
    return _emo[k]
_emo = {}


@fx.effect('comment-box', 'Kommentar-Sheet ueber dem Kopf tippt dein Wort, postet, Herz und Antwort (Brand)')
def brand_comment(c, e):
    W, H = c.W, c.H; u = W / 1080; al = fade(c, e)
    word = e.o.get('text', 'CUTTER'); handle = e.o.get('handle', 'deinname'); reply = e.o.get('reply', 'Alle Infos sind unterwegs'); chip = e.o.get('chip', 'Cutter-Infos')
    t_type = float(e.o['type_at']) - e.start if 'type_at' in e.o else 0.3
    t_post = float(e.o['post_at']) - e.start if 'post_at' in e.o else t_type + 0.06 * len(word) + 0.1
    t_heart, t_rep = t_post + 0.25, t_post + 0.4
    sw, sh = 740 * u, 450 * u
    sheet = rrect(sw, sh, 30 * u, A(WINE, 248)); d = ImageDraw.Draw(sheet)
    white, grey = A(CREME), A(TAUPE)
    d.rounded_rectangle([sw / 2 - 32 * u, 14 * u, sw / 2 + 32 * u, 20 * u], 3 * u, fill=A(TAUPE, 160))
    d.text((sw / 2, 50 * u), 'Kommentare', font=font('uib', 34 * u), fill=white, anchor='mm')
    d.line([(0, 80 * u), (sw, 80 * u)], fill=A(BURG), width=max(1, int(2 * u)))
    def avatar(sz):
        a = Image.new('RGBA', (int(sz), int(sz)), (0, 0, 0, 0)); ad = ImageDraw.Draw(a)
        ad.ellipse([0, 0, sz - 1, sz - 1], fill=A(BEIGE)); ad.text((sz / 2, sz / 2), 'L', font=font('anton', sz * 0.55), fill=A(WINE), anchor='mm'); return a
    if c.lt < t_post:
        d.text((sw / 2, 190 * u), 'Schreib den ersten Kommentar.', font=font('serif', 30 * u), fill=grey, anchor='mm')
    else:
        q = ease_out((c.lt - t_post) / 0.25); oy = (1 - q) * -20 * u; a8 = int(255 * clamp(q * 1.5))
        av = avatar(46 * u); av.putalpha(av.split()[3].point(lambda v: v * a8 // 255)); sheet.alpha_composite(av, (int(26 * u), int(100 * u + oy)))
        d.text((88 * u, 108 * u + oy), 'du', font=font('uib', 26 * u), fill=A(CREME, a8), anchor='lm')
        d.text((88 * u + 40 * u, 108 * u + oy), 'jetzt', font=font('uim', 24 * u), fill=A(TAUPE, a8), anchor='lm')
        d.text((86 * u, 128 * u + oy), word, font=font('anton', 50 * u), fill=A(CREME, a8))
        d.text((88 * u, 196 * u + oy), 'Antworten', font=font('uim', 22 * u), fill=A(TAUPE, a8), anchor='lm')
        hk = ease_back((c.lt - t_heart) / 0.3)
        if hk > 0:
            hh = fx.heart(30 * u * hk, (205, 78, 88)); sheet.alpha_composite(hh, (int(sw - 46 * u - hh.width / 2), int(130 * u - hh.height / 2)))
        rk = ease_out((c.lt - t_rep) / 0.25)
        if rk > 0:
            ra = int(255 * clamp(rk * 1.5)); ry = 226 * u + (1 - rk) * 16 * u; rx = 88 * u
            fc = fx.face_chip(c, e, 34 * u); fc.putalpha(fc.split()[3].point(lambda v: v * ra // 255)); sheet.alpha_composite(fc, (int(rx), int(ry)))
            d.text((rx + 46 * u, ry + 8 * u), handle, font=font('uib', 24 * u), fill=A(CREME, ra), anchor='lm')
            d.text((rx + 46 * u + font('uib', 24 * u).getlength(handle + ' ') + 6 * u, ry + 8 * u), 'Autorin', font=font('uim', 21 * u), fill=A(TAUPE, ra), anchor='lm')
            d.text((rx + 46 * u, ry + 38 * u), reply, font=font('uim', 28 * u), fill=A(CREME, ra), anchor='lm')
            ck = ease_back((c.lt - t_rep - 0.12) / 0.3)
            if ck > 0:
                ct = tt(chip, 26 * u, 'uib', WINE); lk = emoji('🔗', 22 * u)
                cw_ = ct.width + (lk.width + 4 * u if lk is not None else 0) + 12 * u
                cp = rrect(cw_, ct.height * 0.9, ct.height * 0.45, A(BEIGE)); x0 = 6 * u
                if lk is not None: cp.alpha_composite(lk, (int(x0 + 4 * u), int((cp.height - lk.height) / 2))); x0 += lk.width + 4 * u
                cp.alpha_composite(ct, (int(x0), int((cp.height - ct.height) / 2)))
                cp = cp.resize((max(1, int(cp.width * (0.6 + 0.4 * ck))), max(1, int(cp.height * (0.6 + 0.4 * ck)))))
                sheet.alpha_composite(cp, (int(rx + 46 * u), int(ry + 62 * u)))
    ey = sh - 122 * u
    for j, ch in enumerate(['❤️', '🙌', '🔥', '👏', '😍', '😮']):
        im = emoji(ch, 36 * u)
        if im is not None: sheet.alpha_composite(im, (int(36 * u + j * (sw - 72 * u - 36 * u) / 5), int(ey)))
    iy = sh - 78 * u
    sheet.alpha_composite(avatar(48 * u), (int(22 * u), int(iy)))
    d.rounded_rectangle([82 * u, iy, sw - 22 * u, iy + 48 * u], 24 * u, fill=A((92, 36, 36)))
    typed = word[:int(clamp((c.lt - t_type) / (0.06 * len(word) + 0.2)) * len(word) + 1e-3)] if c.lt < t_post and c.lt >= t_type else ''
    fw_ = font('anton', 28 * u)
    if typed:
        d.text((104 * u, iy + 24 * u), typed, font=fw_, fill=white, anchor='lm')
        if int(c.lt * 4) % 2: d.rectangle([104 * u + fw_.getlength(typed) + 3 * u, iy + 10 * u, 106 * u + fw_.getlength(typed) + 3 * u, iy + 38 * u], fill=A(BEIGE))
    else:
        d.text((104 * u, iy + 24 * u), f'Kommentieren als {handle} ...', font=font('serif', 26 * u), fill=grey, anchor='lm')
    pressed = t_post - 0.08 <= c.lt < t_post
    d.text((sw - 44 * u, iy + 24 * u), 'Posten', font=font('uib', 28 * u), fill=A(BEIGE) if (typed and not pressed) else (A(CREME) if pressed else A(TAUPE)), anchor='rm')
    sheet = shadowed(sheet, 22, 10, 120)
    bottom = c.fy - c.fw * 0.5; top = bottom - sheet.height; s = 1.0
    if top < H * 0.02: s = max(0.6, (bottom - H * 0.02) / sheet.height)
    cy = bottom - sheet.height * s / 2 + 3 * u * math.sin(c.lt * 3.2)
    place(c, sheet, W / 2 * 0.5 + c.fx * 0.5, cy, s * (0.85 + 0.15 * ease_back(c.lt / 0.3)), 1.2, al * clamp(c.lt / 0.1), behind=True)



# ------------------------------------------------------------------ lineup (nummerierte Kacheln im Bogen)
@fx.effect('lineup', 'Nummerierte Kacheln faechern sich ueber dem Kopf auf (Brand)')
def brand_lineup(c, e):
    names = e.o.get('text', 'Eins|Zwei|Drei').split('|'); tw = int(c.W * (0.145 if e.o.get('layout') == 'row' else 0.13))
    def tile(i, name):
        im = rrect(tw, int(tw * 1.3), tw * 0.16, A(WINE, 238), A(BEIGE, 140), 2); d = ImageDraw.Draw(im)
        num = tt(f'{i + 1:02d}', tw * 0.46, 'serif', BEIGE); im.alpha_composite(num, ((tw - num.width) // 2, int(tw * 0.02)))
        f = font('anton', tw * 0.17)
        while f.getlength(name.upper()) > tw * 0.86 and f.size > 8: f = font('anton', f.size - 1)
        d.text((tw / 2, tw * 0.95), name.upper(), font=f, fill=A(CREME), anchor='mm')
        return shadowed(im, 8, 5, 90)
    tiles = cached(e, 'tiles', lambda: [tile(i, n) for i, n in enumerate(names)])
    n = len(tiles); outer = math.ceil(n / 2 + 0.5); inner = n - outer
    cx, cy = c.W / 2 * 0.6 + c.fx * 0.4, c.fy + c.fw * 0.3; slots = []
    if e.o.get('layout') == 'row':
        step = c.W * 0.93 / n; y = max(tw * 0.65 + c.H * 0.012, c.fy - c.fw * 1.45)
        slots = [(c.W * 0.035 + step * (k + 0.5), y, (-3 if k % 2 else 3)) for k in range(n)]
    else:
        for row, cnt, R in ((0, outer, c.W * 0.47), (1, inner, c.W * 0.33)):
            for k in range(cnt):
                a = math.pi * (0.94 - 0.88 * k / max(1, cnt - 1)); slots.append((cx + R * math.cos(a), cy - R * math.sin(a) * 1.05, math.degrees(a - math.pi / 2) * 0.3))
    out = clamp((e.d - c.lt) / 0.2)
    for i, (x, y, r) in enumerate(slots[:n]):
        t0 = float(e.o.get('gap', 0.12)) * i
        if c.lt < t0: continue
        k = ease_back((c.lt - t0) / 0.3)
        place(c, tiles[i], x, y + (1 - k) * 40, 0.5 + 0.5 * k, r, clamp((c.lt - t0) / 0.1) * out, behind=True)


# ------------------------------------------------------------------ the-bill (Kassenbon)
@fx.effect('the-bill', 'Anweisungen werden wie ein Kassenbon gedruckt (Brand)')
def brand_bill(c, e):
    lines = e.o.get('text', 'BON|Eins|Zwei|SUMME').split('|')
    def build():
        pw = int(c.W * 0.54); lh = int(pw * 0.1); pad = int(pw * 0.08); h = pad * 2 + lh * (len(lines) + 1)
        im = Image.new('RGBA', (pw, h), A(CREME)); d = ImageDraw.Draw(im)
        for i, ln in enumerate(lines):
            y = pad + lh * i + (lh if i == len(lines) - 1 else 0)
            if i == len(lines) - 1:
                for x in range(pad, pw - pad, 14): d.line([(x, y - lh * 0.45), (x + 7, y - lh * 0.45)], fill=A(WINE, 150), width=2)
            if i in (0, len(lines) - 1): d.text((pad, y), ln.upper(), font=font('anton', lh * 0.7), fill=A(BURG))
            else: d.text((pad, y), ln, font=font('uib', lh * 0.74), fill=A(WINE))
        return im
    rec = cached(e, 'r', build); slot_y, sw = c.H * 0.045, c.W * 0.62
    max_h = max(80, c.fy - c.fw * 1.0 - slot_y); s = min(1.0, max_h / rec.height)
    pr = ease_io(c.lt / (e.d * 0.75)); L = int(rec.height * pr); al = clamp((e.d - c.lt) / 0.25); cx = c.W / 2
    if L > 2:
        paper = rec.crop((0, 0, rec.width, L)); z = 14; jag = Image.new('RGBA', (rec.width, L + z), (0, 0, 0, 0)); jag.paste(paper, (0, 0))
        ImageDraw.Draw(jag).polygon([(x, L) for x in range(0, rec.width + 1, 2 * z)] + [(rec.width, L)] + [(x + z, L + z) for x in range(rec.width - 2 * z, -1, -2 * z)], fill=A(CREME))
        paper = shadowed(jag, 10, 6, 90)
        if s < 1: paper = paper.resize((int(paper.width * s), int(paper.height * s)), Image.BILINEAR)
        comp(c, paper, cx - paper.width / 2, slot_y - 10 * s, al, behind=True)
    slot = rrect(sw, c.H * 0.03, c.H * 0.015, A(WINE), A(BURG), 3)
    place(c, shadowed(slot, 10, 6, 140), cx, slot_y, alpha=al * clamp(c.lt / 0.15), behind=True)


# ------------------------------------------------------------------ liquid-glass-graph (Zahl zaehlt hoch, Kurve steigt)
@fx.effect('liquid-glass-graph', 'Glas-Karte mit steigender Kurve und hochzaehlender Zahl (Brand)')
def brand_graph(c, e):
    from PIL import ImageFilter
    q = ease_out(c.lt / 0.4); al = fade(c, e) * clamp(c.lt / 0.12)
    if al <= 0: return
    W = c.W; cw, ch = int(W * 0.74), int(W * 0.46); sc = 0.88 + 0.12 * q
    cx = W / 2; cy = min(c.H - ch * 0.62, c.fy + c.fw * 2.7) + (1 - q) * W * 0.08
    gw, gh = int(cw * sc), int(ch * sc); im = bglass(c, gw, gh, gh * 0.12, cx, cy, amt=0.68)
    lay = Image.new('RGBA', (gw, gh), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); pad = gw * 0.07
    g = ease_io((c.lt - 0.25) / max(0.3, e.d * 0.72))
    lab = e.o.get('text', 'WEGE').upper(); x = pad
    for chh in lab:
        d.text((x, pad * 1.1), chh, font=font('uib', gw * 0.055), fill=A(BEIGE)); x += font('uib', gw * 0.055).getlength(chh) + gw * 0.012
    a, _, _ = fx.num_parts(e.o.get('from', '0')); b, suf, dp = fx.num_parts(e.o.get('to', '21'))
    sx = f'{a + (b - a) * g:.{dp}f}{suf}'; f = font('anton', gw * 0.2)
    d.text((gw - pad - f.getlength(sx), pad * 0.45), sx, font=f, fill=A(CREME))
    x0, x1, y0, y1 = pad, gw - pad, gh - pad * 0.9, gh * 0.4
    yc = lambda u_: y0 - (y0 - y1) * (u_ ** 1.5) + math.sin(u_ * 13) * gh * 0.018 * (1 - u_)
    pts = [(x0 + (x1 - x0) * j / 60, yc(j / 60)) for j in range(int(60 * g) + 1)]; col = BEIGE
    for j in range(1, 4):
        yy = y0 - (y0 - y1) * j / 3.4; d.line([(x0, yy), (x1, yy)], fill=A(CREME, 40), width=max(1, int(gw * 0.002)))
    if len(pts) > 1:
        lw = max(4, int(gw * 0.012)); area = Image.new('RGBA', (gw, gh), (0, 0, 0, 0))
        ImageDraw.Draw(area).polygon(pts + [(pts[-1][0], y0), (x0, y0)], fill=A(col, 60)); lay.alpha_composite(area)
        glow = Image.new('RGBA', (gw, gh), (0, 0, 0, 0)); ImageDraw.Draw(glow).line(pts, fill=A(col), width=lw * 3, joint='curve')
        lay.alpha_composite(glow.filter(ImageFilter.GaussianBlur(lw * 2))); ImageDraw.Draw(lay).line(pts, fill=A(col), width=lw, joint='curve')
        hx, hy = pts[-1]; r_ = lw * 1.9; ImageDraw.Draw(lay).ellipse([hx - r_, hy - r_, hx + r_, hy + r_], fill=A(CREME), outline=A(col), width=max(2, lw // 2))
    im.alpha_composite(lay)
    place(c, shadowed(im, max(10, W // 70), W // 90, 90), cx, cy, alpha=al, guard=True)


# ------------------------------------------------------------------ uninstall (Glitch + Ladebalken)
@fx.effect('uninstall', 'Glitchiger Balken zerlegt das Bild (Brand)')
def brand_uninstall(c, e):
    p = clamp(c.lt / e.d); g = p ** 1.6; rnd = np.random.default_rng(int(c.t * 30)); sh = int(g * c.W * 0.025)
    if sh: c.img = np.stack([np.roll(c.img[..., 0], sh, 1), c.img[..., 1], np.roll(c.img[..., 2], -sh, 1)], -1)
    for _ in range(int(2 + g * 10)):
        y0 = int(rnd.uniform(0, c.H)); hh = int(rnd.uniform(8, 60)); off = int(rnd.uniform(-1, 1) * g * c.W * 0.08); c.img[y0:y0 + hh] = np.roll(c.img[y0:y0 + hh], off, 1)
    if p > 0.82:
        q = (p - 0.82) / 0.18; f = 1 + int(q * 40); small = cv2.resize(c.img, (max(1, c.W // f), max(1, c.H // f)), interpolation=cv2.INTER_AREA)
        c.img = cv2.resize(small, (c.W, c.H), interpolation=cv2.INTER_NEAREST) * (1 - 0.6 * q)
    bw, bh = int(c.W * 0.74), int(c.W * 0.22); im = rrect(bw, bh, 26, A(CREME, 244)); d = ImageDraw.Draw(im)
    d.text((bw * 0.06, bh * 0.27), e.o.get('text', 'Limit wird verbraucht ...'), font=font('anton', bh * 0.2), fill=A(WINE), anchor='lm')
    d.rounded_rectangle([bw * 0.06, bh * 0.54, bw * 0.94, bh * 0.7], 10, fill=A(BEIGE))
    d.rounded_rectangle([bw * 0.06, bh * 0.54, bw * 0.06 + bw * 0.88 * max(0.03, ease_io(p)), bh * 0.7], 10, fill=A(BURG))
    d.text((bw * 0.94, bh * 0.86), f'{int(ease_io(p) * 100)}%', font=font('anton', bh * 0.15), fill=A(TAUPE), anchor='rm')
    place(c, shadowed(im, 16, 8, 120), c.W / 2, c.H * float(e.o.get('y', 0.55)), 0.8 + 0.2 * ease_back(c.lt / 0.3), 0, clamp(c.lt / 0.1))


# ------------------------------------------------------------------ messages (Nachrichten poppen auf)
def msg_bubble(c, y, title, body, a):
    from PIL import ImageFilter
    u = c.W / 2160; w, h = int(1880 * u), int(330 * u); y0 = int(y - h / 2)
    if a <= 0 or y0 + h < 0 or y0 > c.H: return
    s = 0.82 + 0.18 * ease_back(a); ww, hh = int(w * s), int(h * s); xs, ys = (c.W - ww) // 2, int(y - hh / 2)
    halo = Image.new('RGBA', (ww + int(240 * u), hh + int(240 * u)), (0, 0, 0, 0)); p = int(120 * u)
    ImageDraw.Draw(halo).rounded_rectangle([p - 30 * u, p - 30 * u, p + ww + 30 * u, p + hh + 30 * u], int(100 * u), fill=A(CREME, int(200 * clamp(a * 2))))
    comp(c, halo.filter(ImageFilter.GaussianBlur(56 * u)), xs - p, ys - p)
    gx0, gy0, gx1, gy1 = max(0, xs), max(0, ys), min(c.W, xs + ww), min(c.H, ys + hh)
    if gx1 <= gx0 or gy1 <= gy0: return
    reg = cv2.GaussianBlur(c.img[gy0:gy1, gx0:gx1], (0, 0), 20 * u); yy = np.linspace(0, 1, gy1 - gy0, dtype=np.float32)[:, None, None]
    reg = reg * (1 - 0.8) + np.float32(CREME) / 255 * 0.8 + (1 - yy) * 0.05
    mk = Image.new('L', (ww, hh), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, ww - 1, hh - 1], int(70 * u * s), fill=255)
    mk = np.asarray(mk, np.float32)[gy0 - ys:gy1 - ys, gx0 - xs:gx1 - xs, None] / 255 * clamp(a * 2.5)
    dst = c.img[gy0:gy1, gx0:gx1]; dst[:] = dst * (1 - mk) + np.clip(reg, 0, 1) * mk
    lay = Image.new('RGBA', (ww, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); v = s * u; al = int(255 * clamp(a * 2.5))
    d.rounded_rectangle([1, 1, ww - 2, hh - 2], int(70 * v), outline=A(BEIGE, int(200 * clamp(a * 2.5))), width=max(1, int(3 * v)))
    ic = int(160 * v); icon = rrect(ic, ic, 40 * v, A(BURG, al)); di = ImageDraw.Draw(icon)
    di.ellipse([30 * v, 34 * v, 130 * v, 114 * v], fill=A(CREME, al)); di.polygon([(44 * v, 102 * v), (36 * v, 130 * v), (72 * v, 110 * v)], fill=A(CREME, al))
    lay.alpha_composite(icon, (int(56 * v), int(70 * v)))
    d.text((262 * v, 70 * v), title.upper(), font=font('anton', 66 * v), fill=A(BURG, al)); d.text((262 * v, 162 * v), body, font=font('uib', 84 * v), fill=A(WINE, al))
    comp(c, lay, xs, ys)


@fx.effect('messages', 'Nachrichten poppen nacheinander auf (Brand)')
def brand_messages(c, e):
    msgs = e.o.get('text', 'Hallo|Welt').split('|'); title = e.o.get('title', 'Nachricht'); n = len(msgs); u = c.W / 2160
    pops = [float(t) - e.start for t in str(e.o['times']).split('|')] if e.o.get('times') else [0.13 + i * min(0.4, e.d * 0.75 / max(1, n)) for i in range(n)]
    bottom = c.H * float(e.o.get('y', 0.61)); out = fade(c, e, 0.2)
    for k in range(n):
        if c.lt < pops[k]: continue
        newer = sum(ease_out(clamp((c.lt - pops[j]) / 0.17)) for j in range(k + 1, n) if c.lt >= pops[j])
        msg_bubble(c, bottom - 165 * u - newer * 365 * u, title, msgs[k], clamp((c.lt - pops[k]) / 0.17) * out)


# ------------------------------------------------------------------ tape-label (Klebestreifen auf der Brust)
@fx.effect('tape-label', 'Klebestreifen mit deiner Zeile landet auf der Brust (Brand)')
def brand_tape(c, e):
    k = pop(c, 0.05, 0.25) * fade(c, e)
    if k <= 0: return
    def tape():
        S = int(c.W * 0.075); t = tt(e.o.get('text', 'Dein Text'), S, 'serif', WINE)
        w, h = int(t.width + S * 0.6), int(t.height + S * 0.2); o = max(4, S // 9)
        im = Image.new('RGBA', (w + o, h + o), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([o, o, w + o - 1, h + o - 1], fill=A(BURG)); d.rectangle([0, 0, w - 1, h - 1], fill=A(BEIGE))
        im.alpha_composite(t, ((w - t.width) // 2, (h - t.height) // 2)); return im
    im = cached(e, 'tape', tape)
    place(c, im, c.W / 2, clamp(c.fy + c.fw * float(e.o.get('dy', 1.6)), c.H * 0.45, c.H * 0.72), 0.85 + 0.15 * k, -2, clamp(k * 1.5), guard=True)


if __name__ == '__main__':
    fx.main()
