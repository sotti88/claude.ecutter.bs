#!/usr/bin/env python3
"""Effekt-Ebene fuer geschnittene Talking-Head-Videos (hochkant 1080x1920).

Setzt auf einem fertigen Schnitt auf (Quelle + EDL-Segment + Proxy-Audio) und
rendert in EINEM Durchgang: Zoom-Choreografie, Wort-fuer-Wort-Untertitel mit
Hot-Word, Hook-Titel, Betonungs-Stamps, Fortschritts-Liste, animierte
Mini-B-Roll-Karten (Balken-Vergleich, Ungleich-Karte) und Muenz-Burst.

Alles wird aus work/<name>/effects_plan.json gesteuert (Zeiten in
Ausgabe-/Proxy-Sekunden) — der Plan ist von Hand editierbar.

Aufruf:
  python scripts/effects_layer.py work/img6313/effects_plan.json OUT.mp4 [--start S --dur D]
"""
import json, math, os, subprocess, sys, argparse
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caption_style import load_style

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FD = os.path.join(ROOT, "assets", "fonts")
# Old-Money-Look (2026-11-10): "Money" = fette Didone (Playfair 900) fuer Hooks und
# Hervorhebungen, "Old" = Schreibschrift (Pinyon) NUR fuer Hervorhebungen.
MONEY = os.path.join(_FD, "PlayfairDisplay.ttf")
SCRIPT = os.path.join(_FD, "PinyonScript-Regular.ttf")
FONT_BLACK = MONEY  # Standard-Schrift
SCRIPT_K = 1.7      # Schreibschrift wirkt kleiner -> optisch angleichen

# Kaffee-/Burgund-Palette (RGB)
SAND = (217, 185, 145)
BURGUNDY = (64, 1, 6)
WINE = (38, 1, 1)
BROWN = (64, 40, 20)
BLACKBROWN = (13, 12, 0)
COSMOS = (85, 8, 22)
ROSEWOOD = (106, 4, 15)
KOBICHA = (110, 60, 25)
SMOKY = (17, 7, 3)
WHITE = SAND   # "weisse" Schrift ist im neuen Look Sand
PINK = ROSEWOOD  # alte Namen -> neue Farben
GOLD = SAND

# ---------------------------------------------------------------- easing

# ---------------------------------------------------------------- easing
def clamp01(x): return 0.0 if x < 0 else 1.0 if x > 1 else x
def e_out(x): x = clamp01(x); return 1 - (1 - x) ** 3
def e_io(x): x = clamp01(x); return x * x * (3 - 2 * x)
def e_back(x):
    x = clamp01(x); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
EASE = {"out": e_out, "io": e_io, "back": e_back}

# ---------------------------------------------------------------- Sprites
_font_cache = {}
def font(size, path=FONT_BLACK):
    k = (int(size), path)
    if k not in _font_cache:
        f = ImageFont.truetype(path, int(size))
        if path == MONEY:
            f.set_variation_by_axes([900])
        _font_cache[k] = f
    return _font_cache[k]

_sprite_cache = {}
def to_premult_bgra(img_rgba):
    a = np.asarray(img_rgba, dtype=np.uint8).copy()
    alpha = a[..., 3:4].astype(np.float32) / 255.0
    a[..., :3] = (a[..., :3].astype(np.float32) * alpha).astype(np.uint8)
    return a[..., [2, 1, 0, 3]]  # RGBA -> BGRA


def parse_segments(text):
    """'ÜBELST *frustriert*' -> [('ÜBELST ', False), ('frustriert', True)] (*..* = Schreibschrift)."""
    return [(p, i % 2 == 1) for i, p in enumerate(text.split("*")) if p != ""]


def text_sprite(text, size, fill=WHITE, stroke=0, stroke_fill=BLACKBROWN, box=None,
                pad=(40, 20), radius=26, max_w=None, path=FONT_BLACK, script_fill=None):
    """Rich-Text-Sprite: Money-Serif + Schreibschrift-Segmente (*wort*), Grundlinie gemeinsam."""
    key = (text, size, fill, stroke, stroke_fill, box, pad, radius, max_w, path, script_fill)
    if key in _sprite_cache:
        return _sprite_cache[key]
    segs = parse_segments(text)
    d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    sz = size
    while True:
        fonts = [font(sz * (SCRIPT_K if sc else 1.0), SCRIPT if sc else path) for _, sc in segs]
        widths = [d.textlength(t, font=f) for (t, _), f in zip(segs, fonts)]
        tw = int(sum(widths))
        inner = tw + (pad[0] * 2 if box else 0)
        if max_w is None or inner <= max_w or sz <= 24:
            break
        sz = int(sz * 0.93)
    asc = max(f.getmetrics()[0] for f in fonts)
    desc = max(f.getmetrics()[1] for f in fonts)
    m = 26
    W = tw + (pad[0] * 2 if box else 0) + 2 * m
    H = (asc + desc) + (pad[1] * 2 if box else 0) + 2 * m
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    if box:
        dr.rounded_rectangle([m, m, W - m, H - m], radius=radius, fill=tuple(box) + (255,))
    x = m + (pad[0] if box else 0)
    y0 = m + (pad[1] if box else 0)
    for (t, sc), f, w in zip(segs, fonts, widths):
        y = y0 + asc - f.getmetrics()[0]
        col = (script_fill or fill) if sc else fill
        sw = stroke if not sc else (stroke if box else max(stroke, 3))
        dr.text((x, y), t, font=f, fill=tuple(col) + (255,), stroke_width=sw,
                stroke_fill=tuple(stroke_fill) + (255,))
        x += w
    sp = to_premult_bgra(img)
    _sprite_cache[key] = sp
    return sp


def blit(frame, sp, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    """Premultiplied BGRA-Sprite mit Skalierung/Drehung/Alpha auf frame (BGR uint8)."""
    if alpha <= 0.003 or scale <= 0.01:
        return
    h, w = sp.shape[:2]
    if abs(scale - 1) > 1e-3 or abs(rot) > 1e-3:
        M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, scale)
        cos, sin = abs(M[0, 0]), abs(M[0, 1])
        nw, nh = int(h * sin + w * cos) + 2, int(h * cos + w * sin) + 2
        M[0, 2] += nw / 2 - w / 2
        M[1, 2] += nh / 2 - h / 2
        sp = cv2.warpAffine(sp, M, (nw, nh), flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        h, w = sp.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    fx0, fy0 = max(x0, 0), max(y0, 0)
    fx1, fy1 = min(x0 + w, frame.shape[1]), min(y0 + h, frame.shape[0])
    if fx1 <= fx0 or fy1 <= fy0:
        return
    s = sp[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0].astype(np.float32)
    roi = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    a = (s[..., 3:4] / 255.0) * alpha
    roi = s[..., :3] * alpha + roi * (1 - a)
    frame[fy0:fy1, fx0:fx1] = np.clip(roi, 0, 255).astype(np.uint8)


def pop(lt, dur, t_in=0.28, t_out=0.2):
    """(scale, alpha) fuer Ein-/Ausblendung mit Overshoot. lt = Zeit seit Start."""
    if lt < 0 or lt > dur:
        return 0.0, 0.0
    s = 0.55 + 0.45 * e_back(lt / t_in)
    a = clamp01(lt / 0.10)
    rest = dur - lt
    if rest < t_out:
        k = rest / t_out
        a *= k
        s *= 0.92 + 0.08 * k
    return s, a

# ---------------------------------------------------------------- Zoom
def zoom_at(events, t):
    prev = 1.0
    for ev in events:
        t0, z, dur, ease = ev
        if t < t0:
            return prev
        if t < t0 + dur:
            return prev + (z - prev) * EASE[ease]((t - t0) / max(dur, 1e-6))
        prev = z
    return prev

# ---------------------------------------------------------------- Untertitel
KEYS_DEFAULT = {"hildegard", "kohle", "schlechter", "frustriert", "einfach", "relevant", "autorität", "nichts"}


def norm(w): return w.strip(".,?!—-:;\"' ").lower()


def build_words(plan, base):
    ws = json.load(open(os.path.join(base, plan["captions"]["words"]), encoding="utf-8"))
    off = plan["offset"]
    fixes = plan["captions"].get("fix", {})
    out = []
    n = plan["captions"].get("n_words", len(ws))
    for x in ws[:n]:
        txt = fixes.get(x["text"], x["text"])
        end = x["end"] - off
        # Whisper zieht Startzeiten nach Pausen zu frueh -> Start aus Ende + typischer Dauer
        est = 0.10 + 0.065 * len(norm(txt))
        st = max(x["start"] - off, end - est)
        out.append({"t": txt, "s": st, "e": end})
    return out


def build_pages(words):
    pages, cur = [], []
    for w in words:
        if cur and sum(len(x["t"]) for x in cur) + len(w["t"]) > 17:
            pages.append(cur); cur = []
        cur.append(w)
        brk = w["t"][-1] in ".,?!—:;" or len(cur) >= 3
        if brk:
            pages.append(cur); cur = []
    if cur:
        pages.append(cur)
    return pages


def caption_sprite(page, active, style, keys, W):
    """Untertitel-Seite: Money-Serif in natuerlicher Schreibweise, Schluesselwoerter in
    Schreibschrift, aktives Wort auf Rosewood-Box."""
    key = ("cap", tuple(w["t"] for w in page), active)
    if key in _sprite_cache:
        return _sprite_cache[key]
    base = 70
    items = [(w["t"], norm(w["t"]) in keys, i == active) for i, w in enumerate(page)]
    d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    k = 1.0
    while True:
        fonts = [font(base * k * (SCRIPT_K if kw else 1.0), SCRIPT if kw else MONEY) for _, kw, _ in items]
        widths = [d.textlength(t, font=f) for (t, _, _), f in zip(items, fonts)]
        space = d.textlength(" ", font=font(base * k, MONEY)) * 1.1 + 14
        total = sum(widths) + space * (len(items) - 1) + 40
        if total <= W - 80:
            break
        k *= 0.94
    asc = max(f.getmetrics()[0] for f in fonts)
    desc = max(f.getmetrics()[1] for f in fonts)
    m = 26
    SW, SH = int(total + 2 * m), int(asc + desc + 2 * m + 10)
    img = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    x = m + 20
    for (txt, kw, is_act), f, tw in zip(items, fonts, widths):
        y = m + 5 + asc - f.getmetrics()[0]
        if is_act:
            dr.rounded_rectangle([x - 14, m, x + tw + 14, m + asc + desc + 10], radius=16,
                                 fill=ROSEWOOD + (255,))
        dr.text((x, y), txt, font=f, fill=SAND + (255,), stroke_width=(3 if kw else 4) if not is_act else 0,
                stroke_fill=BLACKBROWN + (255,))
        x += tw + space
    sp = to_premult_bgra(img)
    _sprite_cache[key] = sp
    return sp

# ---------------------------------------------------------------- Karten
_bg = None
def card_bg(W, H):
    global _bg
    if _bg is None:
        t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        top = np.array(SMOKY[::-1], np.float32); bot = np.array(BURGUNDY[::-1], np.float32)
        g = (top * (1 - t) + bot * t) * np.ones((1, W, 1), np.float32)
        # weicher Pink-Glow oben rechts
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        glow = np.exp(-(((xx - W * 0.85) ** 2 + (yy - H * 0.12) ** 2) / (2 * 380 ** 2)))[..., None]
        g += glow * np.array(ROSEWOOD[::-1], np.float32) * 0.9
        _bg = np.clip(g, 0, 255).astype(np.uint8)
    return _bg.copy()


def rbar(img, x, y, w, h, col):
    """Gerundeter Balken (anti-aliased)."""
    if w < h:
        w = h
    r = h // 2
    cv2.rectangle(img, (x + r, y), (x + w - r, y + h), col, -1, cv2.LINE_AA)
    cv2.circle(img, (x + r, y + r), r, col, -1, cv2.LINE_AA)
    cv2.circle(img, (x + w - r, y + r), r, col, -1, cv2.LINE_AA)


def paste_text(img, text, size, cx, cy, **kw):
    blit(img, text_sprite(text, size, **kw), cx, cy)


def draw_bars_card(img, t, c):
    W, H = img.shape[1], img.shape[0]
    paste_text(img, c["title"], 76, W / 2, 250, fill=SAND, max_w=960)
    maxw = 800
    rows = c["rows"]
    y0 = 380
    for r_i, row in enumerate(rows):
        y = y0 + r_i * 480
        lt = clamp01((t - row["t"]) / 0.45)
        ls = text_sprite(row["label"], 62, fill=SAND)
        blit(img, ls, 70 + ls.shape[1] / 2, y, alpha=clamp01(lt * 3))
        for b_i, (name, val, col) in enumerate(row["bars"]):
            by = y + 110 + b_i * 170
            grow = e_out((t - row["t"] - 0.12 * b_i) / 0.9)
            if grow > 0:
                rbar(img, 70, by, int(maxw * val * grow), 80, tuple(col[::-1]))
                ts = text_sprite(name, 52, fill=SAND)
                blit(img, ts, 70 + ts.shape[1] / 2, by - 34, alpha=clamp01(grow * 4))


def draw_neq_card(img, t, c):
    W, H = img.shape[1], img.shape[0]
    # oben
    s, a = pop(t - c["top"][1], 99, 0.35)
    blit(img, text_sprite(c["top"][0], 78, fill=BURGUNDY, box=SAND, max_w=940, radius=40), W / 2, 420, s, a)
    # Ungleich-Zeichen: Slam
    lt = t - c["neq_t"]
    if lt >= 0:
        k = e_back(lt / 0.22)
        sc = 2.4 - 1.4 * k if lt < 0.22 else 1.0
        shake = 0
        if 0.22 <= lt < 0.5:
            shake = math.sin(lt * 90) * 10 * (1 - (lt - 0.22) / 0.28)
        blit(img, text_sprite("≠", 330, fill=SAND, stroke=0, path=FONT_BLACK), W / 2 + shake, 700, sc, clamp01(lt / 0.08))
    s, a = pop(t - c["bot"][1], 99, 0.35)
    blit(img, text_sprite(c["bot"][0], 78, fill=SAND, box=ROSEWOOD, max_w=940, radius=40), W / 2, 990, s, a)


def draw_card(t, c, W, H, raw, face):
    img = card_bg(W, H)
    (draw_bars_card if c["type"] == "bars" else draw_neq_card)(img, t, c)
    # Facecam-Kreis unten
    fx, fy = face
    rw, rh = raw.shape[1], raw.shape[0]
    half = int(rw * 0.30)
    cx, cy = int(fx * rw), int(fy * rh)
    cx = min(max(cx, half), rw - half); cy = min(max(cy, half), rh - half)
    crop = raw[cy - half:cy + half, cx - half:cx + half]
    D = 360
    crop = cv2.resize(crop, (D, D), interpolation=cv2.INTER_AREA)
    mask = np.zeros((D, D), np.uint8)
    cv2.circle(mask, (D // 2, D // 2), D // 2 - 6, 255, -1, cv2.LINE_AA)
    sp = np.zeros((D + 16, D + 16, 4), np.uint8)
    cv2.circle(sp, ((D + 16) // 2, (D + 16) // 2), D // 2 + 4, SAND[::-1] + (255,), -1, cv2.LINE_AA)
    sp[8:8 + D, 8:8 + D, :3] = np.where(mask[..., None] > 0, crop, sp[8:8 + D, 8:8 + D, :3])
    sp[..., :3] = (sp[..., :3].astype(np.float32) * (sp[..., 3:4] / 255.0)).astype(np.uint8)
    blit(img, sp, W / 2, 1600)
    return img


def draw_burst(frame, t, t0, at):
    lt = t - t0
    if lt < 0 or lt > 1.4:
        return
    rng = np.random.RandomState(7)
    for i in range(18):
        ang = rng.uniform(0, 2 * math.pi); sp = rng.uniform(260, 620); r0 = rng.uniform(12, 26)
        k = clamp01(lt / 1.2)
        x = at[0] + math.cos(ang) * sp * e_out(k)
        y = at[1] + math.sin(ang) * sp * e_out(k) + 260 * k * k
        alpha = 1 - k
        if alpha <= 0:
            continue
        ov = frame.copy()
        cv2.circle(ov, (int(x), int(y)), int(r0), GOLD[::-1], -1, cv2.LINE_AA)
        cv2.circle(ov, (int(x), int(y)), int(r0), (235, 215, 185), 3, cv2.LINE_AA)
        frame[:] = cv2.addWeighted(ov, alpha, frame, 1 - alpha, 0)

# ---------------------------------------------------------------- Glas-Design
_mask_cache = {}
def rr_mask(w, h, r):
    k = (w, h, r)
    if k not in _mask_cache:
        S = 3
        m = Image.new("L", (w * S, h * S), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w * S - 1, h * S - 1], r * S, fill=255)
        _mask_cache[k] = np.asarray(m.resize((w, h), Image.LANCZOS), np.float32) / 255.0
    return _mask_cache[k]


_ring_cache = {}
def glass_ring(w, h, r):
    k = (w, h, r)
    if k not in _ring_cache:
        img = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([4, 4, w + 3, h + 3], r, outline=SAND + (95,), width=2)
        d.rounded_rectangle([7, 7, w, h], max(r - 3, 2), outline=(255, 245, 230, 28), width=1)
        _ring_cache[k] = to_premult_bgra(img)
    return _ring_cache[k]


def glass_panel(frame, cx, cy, w, h, r, alpha=1.0, dy=0.0, tint=BURGUNDY, tint_a=0.55):
    """Milchglas-Karte: Hintergrund weichgezeichnet + Burgund-Tint, Sand-Rand, weicher Schatten."""
    if alpha <= 0.01:
        return
    FH, FW = frame.shape[:2]
    w, h, r = int(w), int(h), int(r)
    x0 = min(max(int(round(cx - w / 2)), 0), FW - w)
    y0 = min(max(int(round(cy - h / 2 + dy)), 0), FH - h)
    pad = 36
    if pad <= x0 and x0 + w + pad <= FW and pad <= y0 and y0 + h + pad <= FH:
        big = np.zeros((h + 2 * pad, w + 2 * pad), np.float32)
        big[pad + 14:pad + 14 + h, pad:pad + w] = rr_mask(w, h, r) * 0.38 * alpha
        big = cv2.GaussianBlur(big, (0, 0), 14)
        reg = frame[y0 - pad:y0 + h + pad, x0 - pad:x0 + w + pad].astype(np.float32)
        frame[y0 - pad:y0 + h + pad, x0 - pad:x0 + w + pad] = (reg * (1 - big[..., None])).astype(np.uint8)
    reg = frame[y0:y0 + h, x0:x0 + w]
    small = cv2.resize(reg, (max(8, w // 5), max(8, h // 5)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 5)
    blur = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    tint_bgr = np.array(tint[::-1], np.float32)
    mix = blur * (1 - tint_a) + tint_bgr * tint_a
    mix += np.linspace(16, 0, h, dtype=np.float32)[:, None, None]
    m = (rr_mask(w, h, r) * alpha)[..., None]
    frame[y0:y0 + h, x0:x0 + w] = np.clip(reg.astype(np.float32) * (1 - m) + mix * m, 0, 255).astype(np.uint8)
    blit(frame, glass_ring(w, h, r), x0 + w / 2, y0 + h / 2, alpha=alpha)
    return x0, y0


def _blend(frame, drawfn, a):
    ov = frame.copy()
    drawfn(ov)
    frame[:] = cv2.addWeighted(ov, a, frame, 1 - a, 0)


def draw_glass_checklist(frame, t, c):
    """Glas-Checkliste: Ring dreht sich beim aktiven Punkt, dann Haken in Sand."""
    H, W = frame.shape[:2]
    t0, t1 = c["t"]
    lt = t - t0
    k_in = e_out(lt / 0.45)
    a = min(k_in, e_out((t1 - t) / 0.3))
    if a <= 0.01:
        return
    items = c["items"]
    n = len(items)
    cw, rh, hh = int(W * 0.88), 108, 116
    ch = hh + rh * n + 26
    cx, y_top = W / 2, c["y"]
    dy = (1 - k_in) * 60
    pos = glass_panel(frame, cx, y_top + ch / 2, cw, ch, 40, alpha=a, dy=dy)
    if pos is None:
        return
    x0, y0 = pos
    done_n = sum(t >= it[1] for it in items)
    hs = text_sprite(c["title"], 62, fill=SAND)
    blit(frame, hs, x0 + 34 + hs.shape[1] / 2 - 26, y0 + hh / 2, alpha=a)
    cs = text_sprite(f"{done_n} / {n}", 46, fill=SAND)
    blit(frame, cs, x0 + cw - 34 - cs.shape[1] / 2 + 26, y0 + hh / 2, alpha=a * 0.8)
    _blend(frame, lambda o: cv2.line(o, (x0 + 30, y0 + hh), (x0 + cw - 30, y0 + hh), SAND[::-1], 2, cv2.LINE_AA), a * 0.35)
    for i, (label, ti) in enumerate(items):
        yy = int(y0 + hh + 14 + rh * i + rh / 2)
        xx = int(x0 + 62)
        start = items[i - 1][1] if i else t0 + 0.3
        if t >= ti:
            q = e_back((t - ti) / 0.28)
            rr = int(26 * (0.6 + 0.4 * q))
            def tick(o, xx=xx, yy=yy, rr=rr):
                cv2.circle(o, (xx, yy), rr, SAND[::-1], -1, cv2.LINE_AA)
                pts = np.array([(xx - rr * 0.45, yy + rr * 0.02), (xx - rr * 0.1, yy + rr * 0.38), (xx + rr * 0.5, yy - rr * 0.34)], np.int32)
                cv2.polylines(o, [pts], False, BURGUNDY[::-1], 5, cv2.LINE_AA)
            _blend(frame, tick, a)
            la = 1.0
        elif t >= start:
            a0 = (t * 540) % 360
            def spin(o, xx=xx, yy=yy, a0=a0):
                cv2.circle(o, (xx, yy), 26, (200, 190, 180), 3, cv2.LINE_AA)
                cv2.ellipse(o, (xx, yy), (26, 26), 0, a0, a0 + 100, SAND[::-1], 5, cv2.LINE_AA)
            _blend(frame, spin, a * 0.9)
            la = 0.85
        else:
            _blend(frame, lambda o, xx=xx, yy=yy: cv2.circle(o, (xx, yy), 26, SAND[::-1], 3, cv2.LINE_AA), a * 0.35)
            la = 0.45
        ls = text_sprite(label, 56, fill=SAND, max_w=cw - 170)
        blit(frame, ls, x0 + 62 + 48 + ls.shape[1] / 2 - 26, yy, alpha=a * la)


def draw_glass_pill(frame, t, st):
    H, W = frame.shape[:2]
    t0, t1 = st["t"]
    if not (t0 <= t <= t1):
        return
    _, a = pop(t - t0, t1 - t0, 0.30, 0.25)
    if a <= 0.01:
        return
    sp = text_sprite(st["text"], st.get("size", 80), fill=SAND, max_w=900)
    w, h = sp.shape[1] + 44, sp.shape[0] + 8
    dy = (1 - e_out((t - t0) / 0.4)) * 46
    cx, cy = W / 2 + st.get("dx", 0), st.get("y", 960)
    glass_panel(frame, cx, cy, w, h, h // 2, alpha=a, dy=dy)
    blit(frame, sp, cx, cy + dy, alpha=a)


# ---------------------------------------------------------------- Haupt
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan"); ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--dur", type=float, default=None)
    ap.add_argument("--crf", default="17")
    args = ap.parse_args()

    plan = json.load(open(args.plan, encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(args.plan))
    W, H = plan["size"]; FPS = plan["fps"]
    total = plan["dur"]
    start = args.start
    dur = min(args.dur or total - start, total - start)
    n_frames = int(round(dur * FPS))
    DW, DH = int(W * 1.25), int(H * 1.25)

    words = build_words(plan, base)
    pages = build_pages(words)
    keys = set(plan["captions"].get("keys", KEYS_DEFAULT))
    cap_on = plan["captions"].get("on", True)
    style = load_style({})
    face = plan["face"]
    cards = plan.get("cards", [])
    stamps = plan.get("stamps", [])
    tracker = plan.get("tracker")
    hook = plan.get("hook")
    zev = [tuple(e) for e in plan["zoom"]]

    src = os.path.join(ROOT, plan["src"]) if not os.path.isabs(plan["src"]) else plan["src"]
    audio = os.path.join(ROOT, plan["audio"]) if not os.path.isabs(plan["audio"]) else plan["audio"]

    dec = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-ss", f"{plan['offset'] + start:.4f}", "-i", src, "-t", f"{dur:.4f}",
         "-vf", f"scale={DW}:{DH}:flags=bicubic,fps={FPS}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
        stdout=subprocess.PIPE, bufsize=DW * DH * 3 * 2)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-ss", f"{start:.4f}", "-t", f"{dur:.4f}", "-i", audio, "-map", "0:v", "-map", "1:a",
         "-c:v", "libx264", "-preset", "medium", "-crf", args.crf, "-pix_fmt", "yuv420p",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out],
        stdin=subprocess.PIPE)

    fsz = DW * DH * 3
    for i in range(n_frames):
        t = start + i / FPS
        buf = dec.stdout.read(fsz)
        if len(buf) < fsz:
            break
        raw = np.frombuffer(buf, np.uint8).reshape(DH, DW, 3)

        # --- Zoom
        z = zoom_at(zev, t)
        z = max(z, 1.0)
        cw, ch = DW / z, DH / z
        cx = min(max(face[0] * DW, cw / 2), DW - cw / 2)
        cy = min(max(face[1] * DH, ch / 2), DH - ch / 2)
        x0, y0 = int(round(cx - cw / 2)), int(round(cy - ch / 2))
        crop = raw[y0:y0 + int(round(ch)), x0:x0 + int(round(cw))]
        frame = cv2.resize(crop, (W, H), interpolation=cv2.INTER_AREA if cw >= W else cv2.INTER_LINEAR)

        # --- B-Roll-Karten
        for c in cards:
            t0, t1 = c["t"]
            if t0 <= t <= t1:
                lt = t - t0
                k_in = e_out(lt / 0.3); k_out = e_out((t1 - t) / 0.25)
                a = min(k_in, k_out)
                card = draw_card(t, c, W, H, raw, face)
                sc = 1.0 + 0.05 * (1 - a)
                if sc > 1.001:
                    M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, sc)
                    card = cv2.warpAffine(card, M, (W, H), flags=cv2.INTER_LINEAR)
                frame = cv2.addWeighted(card, a, frame, 1 - a, 0)

        # --- Hook
        if hook and hook["t"][0] <= t <= hook["t"][1]:
            for li, line in enumerate(hook["lines"]):
                lt = t - hook["t"][0] - hook["delay"][li]
                s, a = pop(lt, hook["t"][1] - hook["t"][0] - hook["delay"][li], 0.32, 0.25)
                if a > 0:
                    sp = (text_sprite(line, 84, fill=SAND, box=BURGUNDY, max_w=980, radius=34) if li == 0 else
                          (text_sprite(line, 84, fill=BURGUNDY, box=SAND, max_w=980, radius=34) if hook.get("box_all") else text_sprite(line, 76, fill=SAND, stroke=8, max_w=980)))
                    blit(frame, sp, W / 2, hook["y"] + li * hook.get("step", 150), s, a, rot=(-2.0 if li == 0 else 0))

        # --- Fortschritts-Liste
        if tracker and tracker["t"][0] <= t <= tracker["t"][1]:
            items = tracker["items"]
            exit_k = clamp01((tracker["t"][1] - t) / 0.3)
            for ii, (label, ti) in enumerate(items):
                lt = t - ti
                if lt < 0:
                    continue
                done = ii + 1 < len(items) and t >= items[ii + 1][1]
                s = 0.6 + 0.4 * e_back(lt / 0.3)
                a = clamp01(lt / 0.12) * exit_k
                sp = text_sprite(f"{ii + 1}  {label}" + ("  ✓" if False else ""), 52,
                                 fill=BURGUNDY if not done else SAND,
                                 box=SAND if not done else BROWN, radius=30, pad=(34, 14), max_w=900)
                xoff = sp.shape[1] / 2 + 50
                slide = (1 - e_out(lt / 0.3)) * -200
                blit(frame, sp, xoff + slide, tracker["y"] + ii * 100, s, a)

        # --- Glas-Checklisten
        for gc in plan.get("glass", []):
            if gc["t"][0] <= t <= gc["t"][1]:
                draw_glass_checklist(frame, t, gc)

        # --- Stamps
        for st in stamps:
            t0, t1 = st["t"]
            if st.get("glass"):
                draw_glass_pill(frame, t, st)
                continue
            if t0 <= t <= t1:
                s, a = pop(t - t0, t1 - t0, 0.30, 0.2)
                sp = text_sprite(st["text"], st.get("size", 84), fill=SAND if not st.get("gold") else BURGUNDY,
                                 box=ROSEWOOD if not st.get("gold") else SAND, max_w=960, radius=34)
                blit(frame, sp, W / 2 + st.get("dx", 0), st.get("y", 430), s, a, rot=st.get("rot", -3))
        if plan.get("burst"):
            draw_burst(frame, t, plan["burst"]["t"], plan["burst"]["at"])

        # --- Untertitel
        if cap_on:
            for pi, pg in enumerate(pages):
                p0 = pg[0]["s"]
                nxt = pages[pi + 1][0]["s"] if pi + 1 < len(pages) else 1e9
                p1 = min(nxt, pg[-1]["e"] + 0.30)
                if p0 <= t < p1:
                    act = max([k for k, w in enumerate(pg) if w["s"] <= t] or [0])
                    sp = caption_sprite(pg, act, style, keys, W)
                    lt = t - p0
                    s = 0.9 + 0.1 * e_back(lt / 0.12)
                    cy_cap = plan["captions"].get("y", 1280)
                    for wa, wb, wy in plan["captions"].get("y_windows", []):
                        if wa <= t <= wb:
                            cy_cap = wy
                    blit(frame, sp, W / 2, cy_cap, s, 1.0)
                    break

        enc.stdin.write(frame.tobytes())
        if i % 150 == 0:
            print(f"[fx] {i}/{n_frames}", flush=True)

    enc.stdin.close(); enc.wait(); dec.stdout.close(); dec.wait()
    print("[fx] fertig:", args.out)


if __name__ == "__main__":
    main()
