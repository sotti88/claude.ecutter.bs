#!/usr/bin/env python3
"""fx_overlay.py: Effekt-Ebene im Marken-Look (Querformat, 16:9).

Eigene Engine (numpy/cv2/PIL), unabhaengig vom Effekte-Skill. Liest ein fertig
geschnittenes Video (`src`), legt Glas-Boxen, Listen, Orbit-Fenster, Bilder und
Logo darueber und schreibt es neu (Ton wird uebernommen).

Zeiten im Plan = Sekunden der Ausgabe (= src). Designmasse in 1920x1080-Einheiten,
intern skaliert (S = Breite / 1920), damit Vorschau (1080p) und Final (4K) gleich aussehen.

Aufruf:
  python scripts/fx_overlay.py plan.json out.mp4 [--start S --dur D] [--crf 18 --preset medium]
  python scripts/fx_overlay.py plan.json --still 6.0,10.5 --outdir stills/   (nur Standbilder)
Fuer 'behind'-Elemente (Logo/Orbit hinter der Person) wird mediapipe benoetigt:
  ~/.claude/skills/effects/.venv/Scripts/python.exe verwenden.

Standard-Look: Burgund #6E1D1D, Weinrot #3E0F0F, Beige #EAD7C3,
Creme #F7F2E9, Taupe #A7A095, Salbei #B7BCAE. Schriften: Anton (Headline), Cormorant
Garamond kursiv (Akzent, `*wort*`), Cormorant Garamond (Fliesstext).
"""
import os, sys, json, math, subprocess, argparse, time
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = os.path.join(ROOT, 'assets', 'fonts')
SKILL = os.path.join(os.path.expanduser('~'), '.claude', 'skills', 'effects')


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


BURG = hexrgb('#6E1D1D'); WINE = hexrgb('#3E0F0F'); BEIGE = hexrgb('#EAD7C3')
CREME = hexrgb('#F7F2E9'); TAUPE = hexrgb('#A7A095'); SAGE = hexrgb('#B7BCAE')


def bgr(c):
    return (c[2], c[1], c[0])


class G:  # globale Skalierung
    S = 1.0


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def e_out(x):
    x = clamp(x); return 1 - (1 - x) ** 3


def e_io(x):
    x = clamp(x); return x * x * (3 - 2 * x)


def e_back(x, s=1.4):
    x = clamp(x); c = s + 1; return 1 + c * (x - 1) ** 3 + s * (x - 1) ** 2


def env(t, t0, t1, fin=0.5, fout=0.45):
    """(alpha, scale) fuer Ein-/Ausblenden mit leichtem Ueberschwingen."""
    ain = clamp((t - t0) / fin); aout = clamp((t1 - t) / fout)
    a = e_io(min(ain, aout))
    sc = (0.90 + 0.10 * e_back(ain)) * (1.0 + 0.03 * (1 - e_io(aout)))
    return a, sc


# ------------------------------------------------------------------ Schrift / Text
_FC = {}
_FILES = {'anton': 'Anton-Regular.ttf', 'corm': 'CormorantGaramond.ttf', 'cormi': 'CormorantGaramond-Italic.ttf'}


def font(kind, size, weight=None):
    size = max(4, int(round(size)))
    key = (kind, size, weight)
    if key not in _FC:
        f = ImageFont.truetype(os.path.join(FONTS, _FILES[kind]), size)
        if kind != 'anton' and weight:
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
        _FC[key] = f
    return _FC[key]


def parse(text):
    out = []
    for i, p in enumerate(text.split('*')):
        if p:
            out.append((p, i % 2 == 1))
    return out


def premult(img):
    a = np.asarray(img.convert('RGBA'), dtype=np.float32)
    al = a[..., 3:4] / 255.0
    out = np.empty_like(a)
    out[..., 0] = a[..., 2] * al[..., 0]; out[..., 1] = a[..., 1] * al[..., 0]; out[..., 2] = a[..., 0] * al[..., 0]
    out[..., 3] = a[..., 3]
    return np.clip(out, 0, 255).astype(np.uint8)


def text_sprite(text, size, color, kind='corm', weight=600, accent=None, tracking=0.0, upper=False,
                shadow=0.5, accent_kind='cormi', accent_scale=1.12, accent_weight=600):
    """size in Designeinheiten. Liefert (premult BGRA, Basislinie-Offset)."""
    S = G.S; sz = size * S
    items = []
    for s_, acc in parse(text):
        if acc:
            items.append((s_, font(accent_kind, sz * accent_scale, accent_weight), accent or color))
        else:
            items.append((s_.upper() if upper else s_, font(kind, sz, weight), color))
    asc = max(f.getmetrics()[0] for _, f, _ in items); desc = max(f.getmetrics()[1] for _, f, _ in items)
    trk = tracking * S
    wt = sum(f.getlength(s_) + trk * len(s_) for s_, f, _ in items)
    pad = int(sz * 0.30)
    Wc = int(wt + 2 * pad); Hc = int(asc + desc + 2 * pad)
    img = Image.new('RGBA', (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    x = float(pad)
    for s_, f, col in items:
        if trk:
            for ch in s_:
                d.text((x, pad + asc), ch, font=f, fill=col + (255,), anchor='ls'); x += f.getlength(ch) + trk
        else:
            d.text((x, pad + asc), s_, font=f, fill=col + (255,), anchor='ls'); x += f.getlength(s_)
    if shadow:
        sh = Image.new('L', (Wc, Hc), 0); ds = ImageDraw.Draw(sh)
        x = float(pad)
        for s_, f, col in items:
            if trk:
                for ch in s_:
                    ds.text((x, pad + asc + sz * 0.04), ch, font=f, fill=255, anchor='ls'); x += f.getlength(ch) + trk
            else:
                ds.text((x, pad + asc + sz * 0.04), s_, font=f, fill=255, anchor='ls'); x += f.getlength(s_)
        sh = sh.filter(ImageFilter.GaussianBlur(sz * 0.07)).point(lambda v: int(v * shadow))
        base = Image.new('RGBA', (Wc, Hc), (30, 6, 6, 0)); base.putalpha(sh)
        img = Image.alpha_composite(base, img)
    return premult(img)


# ------------------------------------------------------------------ Masken / Blit / Glas
_MC = {}


def rrect_mask(w, h, r, inset=0.0, blur=0.0):
    key = (w, h, round(r, 1), round(inset, 1), round(blur, 1))
    if key in _MC:
        return _MC[key]
    k = 3
    im = Image.new('L', (w * k, h * k), 0); d = ImageDraw.Draw(im)
    ins = inset * k
    d.rounded_rectangle([ins, ins, w * k - 1 - ins, h * k - 1 - ins], radius=max(1, (r - inset) * k), fill=255)
    im = im.resize((w, h), Image.LANCZOS)
    m = np.asarray(im, dtype=np.float32) / 255.0
    if blur > 0:
        m = cv2.GaussianBlur(m, (0, 0), blur)
    if len(_MC) > 200:
        _MC.clear()
    _MC[key] = m
    return m


def blit(frame, spr, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if alpha <= 0.004 or scale <= 0.01:
        return
    h, w = spr.shape[:2]
    if abs(scale - 1) > 1e-3:
        nw = max(1, int(round(w * scale))); nh = max(1, int(round(h * scale)))
        spr = cv2.resize(spr, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        h, w = nh, nw
    if abs(rot) > 0.05:
        diag = int(math.hypot(w, h)) + 4
        M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, 1.0)
        M[0, 2] += (diag - w) / 2; M[1, 2] += (diag - h) / 2
        spr = cv2.warpAffine(spr, M, (diag, diag), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        h, w = spr.shape[:2]
    x0 = int(round(cx - w / 2)); y0 = int(round(cy - h / 2))
    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(frame.shape[1], x0 + w), min(frame.shape[0], y0 + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    s = spr[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0].astype(np.float32)
    a = (s[..., 3:4] / 255.0) * alpha
    roi = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    frame[fy0:fy1, fx0:fx1] = np.clip(roi * (1 - a) + s[..., :3] * alpha, 0, 255).astype(np.uint8)


def glass(frame, x, y, w, h, r, opacity=0.5, tint=BURG, tint_k=0.72, blur=16.0, shadow=0.30, ring=0.55):
    """Durchsichtiges Glas: Hintergrund unscharf + Burgund-Toenung, Creme-Rand, weicher Schatten."""
    S = G.S
    x0 = int(round(x)); y0 = int(round(y)); w = int(round(w)); h = int(round(h)); r = max(2.0, r)
    Hh, Ww = frame.shape[:2]
    if w < 8 or h < 8 or opacity <= 0.004:
        return
    m_full = rrect_mask(w, h, r)
    # Schatten
    if shadow > 0:
        pad = int(34 * S)
        sx0, sy0 = max(0, x0 - pad), max(0, y0 - pad + int(10 * S))
        sx1, sy1 = min(Ww, x0 + w + pad), min(Hh, y0 + h + pad + int(10 * S))
        if sx1 > sx0 and sy1 > sy0:
            big = np.zeros((h + 2 * pad, w + 2 * pad), np.float32)
            big[pad:pad + h, pad:pad + w] = m_full
            big = cv2.GaussianBlur(big, (0, 0), 16 * S)
            oy = int(10 * S)
            # Fenster in 'big'-Koordinaten
            bx0 = sx0 - (x0 - pad); by0 = sy0 - (y0 - pad + oy)
            sm = big[by0:by0 + (sy1 - sy0), bx0:bx0 + (sx1 - sx0)]
            if sm.shape[0] == sy1 - sy0 and sm.shape[1] == sx1 - sx0:
                reg = frame[sy0:sy1, sx0:sx1].astype(np.float32)
                frame[sy0:sy1, sx0:sx1] = np.clip(reg * (1 - shadow * opacity * 1.6 * sm[..., None]), 0, 255).astype(np.uint8)
    fx0, fy0 = max(0, x0), max(0, y0); fx1, fy1 = min(Ww, x0 + w), min(Hh, y0 + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    mx0, my0 = fx0 - x0, fy0 - y0
    roi = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    rh, rw = roi.shape[:2]
    small = cv2.resize(roi, (max(2, rw // 4), max(2, rh // 4)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), blur * S / 4)
    blurred = cv2.resize(small, (rw, rh), interpolation=cv2.INTER_LINEAR)
    tb = np.array(bgr(tint), np.float32)
    tinted = blurred * (1 - tint_k) + tb * tint_k
    m = m_full[my0:my0 + rh, mx0:mx0 + rw][..., None]
    # sanftes Licht oben
    grad = np.linspace(1.0, 0.0, h, dtype=np.float32)[my0:my0 + rh][:, None, None] ** 2
    tinted = tinted + grad * 22.0
    out = roi * (1 - m * opacity) + tinted * (m * opacity)
    if ring > 0:
        rm = (m_full - rrect_mask(w, h, r, inset=1.7 * S))[my0:my0 + rh, mx0:mx0 + rw][..., None]
        rm = np.clip(rm, 0, 1) * ring * min(1.0, opacity * 1.6)
        out = out * (1 - rm) + np.array(bgr(CREME), np.float32) * rm
    frame[fy0:fy1, fx0:fx1] = np.clip(out, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ Icons / Striche
def _ss(size, fn):
    k = 4; n = int(size * k)
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fn(d, n)
    return im.resize((int(size), int(size)), Image.LANCZOS)


def check_sprite(size, prog, fill=BEIGE, tick=WINE):
    def fn(d, n):
        d.ellipse([n * 0.04, n * 0.04, n * 0.96, n * 0.96], fill=fill + (255,))
        pts = [(n * 0.28, n * 0.52), (n * 0.44, n * 0.68), (n * 0.73, n * 0.34)]
        L1 = math.dist(pts[0], pts[1]); L2 = math.dist(pts[1], pts[2]); tot = L1 + L2; cur = prog * tot
        w = max(2, int(n * 0.085))
        seg = []
        if cur > 0:
            f1 = min(1, cur / L1); seg.append((pts[0], (pts[0][0] + (pts[1][0] - pts[0][0]) * f1, pts[0][1] + (pts[1][1] - pts[0][1]) * f1)))
        if cur > L1:
            f2 = min(1, (cur - L1) / L2); seg.append((pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) * f2, pts[1][1] + (pts[2][1] - pts[1][1]) * f2)))
        for a, b in seg:
            d.line([a, b], fill=tick + (255,), width=w)
            for p in (a, b):
                d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=tick + (255,))
    return premult(_ss(size, fn))


def disc_icon(kind, size, prog=1.0, fill=BEIGE, ink=WINE):
    """Scheibe mit Symbol: phone, wifi, bulb."""
    def fn(d, n):
        d.ellipse([n * 0.03, n * 0.03, n * 0.97, n * 0.97], fill=fill + (255,))
        w = max(3, int(n * 0.055))
        if kind == 'phone':
            d.rounded_rectangle([n * 0.33, n * 0.18, n * 0.67, n * 0.82], radius=n * 0.07, outline=ink + (255,), width=w)
            d.line([n * 0.44, n * 0.26, n * 0.56, n * 0.26], fill=ink + (255,), width=w)
            d.ellipse([n * 0.46, n * 0.70, n * 0.54, n * 0.78], fill=ink + (255,))
        elif kind == 'wifi':
            cx, cy = n * 0.5, n * 0.68
            for i, rr in enumerate((0.40, 0.28, 0.16)):
                if prog * 3 > i * 0.9:
                    d.arc([cx - n * rr, cy - n * rr, cx + n * rr, cy + n * rr], 225, 315, fill=ink + (255,), width=w)
            d.ellipse([cx - n * 0.045, cy - n * 0.045, cx + n * 0.045, cy + n * 0.045], fill=ink + (255,))
        elif kind == 'bulb':
            d.ellipse([n * 0.30, n * 0.18, n * 0.70, n * 0.58], outline=ink + (255,), width=w)
            d.line([n * 0.42, n * 0.66, n * 0.58, n * 0.66], fill=ink + (255,), width=w)
            d.line([n * 0.44, n * 0.75, n * 0.56, n * 0.75], fill=ink + (255,), width=w)
            d.line([n * 0.46, n * 0.42, n * 0.50, n * 0.54, n * 0.54, n * 0.42], fill=ink + (255,), width=max(2, w // 2))
    return premult(_ss(size, fn))


def scribble_points(wd, seed=0, amp=3.0):
    rng = np.random.RandomState(seed)
    n = 46; u = np.linspace(0, 1, n)
    ph = rng.uniform(0, 6.28, 2)
    y1 = amp * np.sin(u * 2 * math.pi * 1.4 + ph[0]) + 0.5 * amp * np.sin(u * 2 * math.pi * 3.3 + ph[1])
    p1 = np.stack([u * wd, y1], 1)
    u2 = np.linspace(1, 0.18, n)
    y2 = 5.2 * G.S + amp * 0.9 * np.sin(u2 * 2 * math.pi * 1.9 + ph[1]) + 0.4 * amp * np.sin(u2 * 2 * math.pi * 4.1 + ph[0])
    p2 = np.stack([u2 * wd, y2], 1)
    return np.concatenate([p1, p2], 0)


_SC = {}


def scribble_sprite(wd, prog, seed, color, width):
    q = int(clamp(prog) * 26)
    key = (int(wd), q, seed, color, round(width, 1))
    if key in _SC:
        return _SC[key]
    if len(_SC) > 400:
        _SC.clear()
    S = G.S; hgt = int(18 * S)
    k = 3; im = Image.new('RGBA', (int(wd) * k, hgt * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    pts = scribble_points(wd, seed, amp=2.6 * S)
    pts = pts + np.array([0, hgt * 0.35])
    n_use = max(2, int(len(pts) * q / 26.0))
    pp = [(float(x) * k, float(y) * k) for x, y in pts[:n_use]]
    if q > 0 and len(pp) > 1:
        wk = max(2, int(width * k))
        d.line(pp, fill=color + (255,), width=wk, joint='curve')
        for p in (pp[0], pp[-1]):
            d.ellipse([p[0] - wk / 2, p[1] - wk / 2, p[0] + wk / 2, p[1] + wk / 2], fill=color + (255,))
    im = im.resize((int(wd), hgt), Image.LANCZOS)
    _SC[key] = premult(im)
    return _SC[key]


# ------------------------------------------------------------------ Bilder
def img_card_sprite(path, w_units, radius=22, feather=7, frame_color=None, pad=0):
    S = G.S
    im = Image.open(path).convert('RGB')
    w = int(w_units * S); h = int(round(w * im.height / im.width))
    im = im.resize((w, h), Image.LANCZOS)
    m = rrect_mask(w, h, radius * S, inset=feather * S * 0.9, blur=feather * S * 0.55)
    arr = np.asarray(im, dtype=np.float32)
    out = np.zeros((h, w, 4), np.float32)
    out[..., 0] = arr[..., 2] * m; out[..., 1] = arr[..., 1] * m; out[..., 2] = arr[..., 0] * m; out[..., 3] = m * 255
    return np.clip(out, 0, 255).astype(np.uint8)


def clip_window_sprite(frame_bgr, w, h, radius, feather, ring=True):
    S = G.S
    fr = cv2.resize(frame_bgr, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
    m = rrect_mask(w, h, radius, inset=feather * 0.9, blur=feather * 0.55)
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = fr * m[..., None]; out[..., 3] = m * 255
    if ring:
        rm = np.clip(rrect_mask(w, h, radius, inset=feather * 0.9) - rrect_mask(w, h, radius, inset=feather * 0.9 + 2.0 * S), 0, 1)
        rm = cv2.GaussianBlur(rm, (0, 0), 0.8 * S) * 0.6
        cb = np.array(bgr(CREME), np.float32)
        out[..., :3] = out[..., :3] * (1 - rm[..., None]) + cb * rm[..., None] * 1.0
        out[..., 3] = np.maximum(out[..., 3], rm * 255)
    return np.clip(out, 0, 255).astype(np.uint8)


def logo_sprite(path, height_units):
    """Logo (cremefarbene Platte auf Weiss, unscharfer Pixelrand) -> weiche Ellipsen-Maske."""
    S = G.S
    im = Image.open(path).convert('RGBA')
    arr = np.asarray(im, dtype=np.float32)
    a = arr[..., :3].copy(); al = arr[..., 3] / 255.0
    # Pixel-Treppen im Rand glaetten, Farbe ausserhalb mit Creme fuellen (kein schwarzer Saum)
    cream = np.array([244, 235, 224], np.float32)
    a = np.where(al[..., None] > 0.25, a, cream)
    mask = cv2.GaussianBlur(al.astype(np.float32), (0, 0), 9.0)
    mask = np.clip((mask - 0.12) / 0.88, 0, 1)
    ys, xs = np.where(mask > 0.02)
    pad = 6
    x0, y0, x1, y1 = max(0, xs.min() - pad), max(0, ys.min() - pad), min(a.shape[1], xs.max() + pad), min(a.shape[0], ys.max() + pad)
    a = a[y0:y1, x0:x1]; mask = mask[y0:y1, x0:x1]
    th = int(height_units * S); tw = int(round(th * a.shape[1] / a.shape[0]))
    a = cv2.resize(a, (tw, th), interpolation=cv2.INTER_AREA); mask = cv2.resize(mask, (tw, th), interpolation=cv2.INTER_AREA)
    out = np.zeros((th, tw, 4), np.float32)
    out[..., 0] = a[..., 2] * mask; out[..., 1] = a[..., 1] * mask; out[..., 2] = a[..., 0] * mask; out[..., 3] = mask * 255
    return np.clip(out, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ Elemente
class Ctx:
    pass


class Element:
    behind_phase = False

    def __init__(self, d, ctx):
        self.t0, self.t1 = d['t']
        self.d = d

    def active(self, t):
        return self.t0 - 0.01 <= t <= self.t1 + 0.01

    def needs_matte(self, t):
        return False

    def behind(self, ctx, frame, t):
        pass

    def front(self, ctx, frame, t):
        pass


class Checklist(Element):
    """Glas-Checkliste neben dem Gesicht; Zeilen erscheinen nacheinander, Haken zeichnen sich."""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        S = ctx.S; sz = d.get('size', 46)
        self.items = d['items']; self.at = d['at']
        self.rows = [text_sprite(it, sz, CREME, 'corm', 700, accent=BEIGE) for it in self.items]
        self.title = text_sprite(d['title'], d.get('title_size', 30), BEIGE, 'anton', tracking=3, upper=True, shadow=0.35) if d.get('title') else None
        self.icon = int(sz * 0.92 * S)
        tw = max(r.shape[1] for r in self.rows)
        self.pad = 34 * S; self.rowh = sz * 1.5 * S
        self.w = self.pad * 2 + self.icon + 16 * S + tw * 0.92
        th = (self.title.shape[0] + 6 * S) if self.title is not None else 0
        self.th = th
        self.h = self.pad * 1.55 + th + self.rowh * len(self.rows) - self.rowh * 0.1
        self.cx = d['cx'] * S; self.cy = d['cy'] * S

    def front(self, ctx, frame, t):
        S = ctx.S
        a, sc = env(t, self.t0, self.t1)
        if a <= 0.004:
            return
        w, h = self.w * sc, self.h * sc
        left = self.cx - w / 2; top = self.cy - h / 2
        glass(frame, left, top, w, h, 30 * S * sc, opacity=0.50 * a)
        oy = top + (self.pad * 0.85 + self.th * 0.5) * sc if self.title is not None else top
        if self.title is not None:
            blit(frame, self.title, self.cx, top + (self.pad * 0.8 + self.title.shape[0] * 0.5) * sc, sc, a)
        for i, row in enumerate(self.rows):
            ra = e_out((t - self.at[i]) / 0.5) * a
            if ra <= 0.004:
                continue
            ry = top + (self.pad * 0.85 + self.th + self.rowh * (i + 0.5)) * sc
            slide = (1 - e_out((t - self.at[i]) / 0.5)) * 18 * S
            ix = left + (self.pad + self.icon / 2) * sc + slide
            prog = e_out((t - self.at[i] - 0.25) / 0.45)
            blit(frame, check_sprite(self.icon, round(prog * 8) / 8.0), ix, ry, sc, ra)
            blit(frame, row, ix + (self.icon / 2 + 16 * S + row.shape[1] * 0.46) * sc * 1.0, ry, sc * 0.92, ra)


class Pills(Element):
    """Scribble-Liste: Glas-Pillen links/rechts neben dem Kopf, Wort in Anton, Kritzel-Unterstrich zeichnet sich."""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        S = ctx.S; sz = d.get('size', 46)
        self.items = d['items']; self.sprites = []
        for it in self.items:
            spr = text_sprite(it['text'], sz, CREME, 'anton', accent=BEIGE, tracking=1.4, upper=True, accent_scale=1.5, accent_weight=600)
            self.sprites.append(spr)
        self.padx = 40 * S; self.pady = 22 * S

    def front(self, ctx, frame, t):
        S = ctx.S
        for i, (it, spr) in enumerate(zip(self.items, self.sprites)):
            ti = it['at']; to = it.get('out', self.t1)
            a, sc = env(t, ti, to, 0.45, 0.4)
            if a <= 0.004:
                continue
            w = (spr.shape[1] * 0.96 + 2 * self.padx) * sc; h = (spr.shape[0] * 0.80 + 2 * self.pady) * sc
            cx = it['cx'] * S; cy = it['cy'] * S + 6 * S * math.sin((t - ti) * 1.1 + i)
            glass(frame, cx - w / 2, cy - h / 2, w, h, h / 2, opacity=0.50 * a)
            blit(frame, spr, cx, cy - 2 * S * sc, sc * 0.96, a)
            pr = e_io((t - ti - 0.35) / 0.9)
            if pr > 0:
                wd = (spr.shape[1] * 0.82) * sc
                sp = scribble_sprite(wd, pr, i + 3, BEIGE, 4.2 * S)
                blit(frame, sp, cx, cy + h * 0.5 - 12 * S * sc, 1.0, a)


class IconStack(Element):
    """Glas-Pillen mit Symbol: Handy, Internet, Bereitschaft zu lernen (pop-in pro Wort)."""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        S = ctx.S
        self.items = d['items']; self.sprites = []
        for it in self.items:
            self.sprites.append(text_sprite(it['text'], it.get('size', 56), CREME, 'anton', accent=BEIGE, tracking=1.5, upper=True, accent_scale=1.45))
        self.ico = int(96 * S)

    def front(self, ctx, frame, t):
        S = ctx.S
        for i, (it, spr) in enumerate(zip(self.items, self.sprites)):
            ti = it['at']; a, sc = env(t, ti, self.t1, 0.5, 0.45)
            if a <= 0.004:
                continue
            w = (self.ico + 34 * S + spr.shape[1] * 0.94 + 56 * S) * sc; h = (self.ico + 36 * S) * sc
            cx = it['cx'] * S; cy = it['cy'] * S + 5 * S * math.sin((t - ti) * 1.2 + i * 1.7)
            glass(frame, cx - w / 2, cy - h / 2, w, h, h / 2, opacity=0.50 * a)
            prog = clamp((t - ti - 0.15) / 0.8)
            ic = disc_icon(it['icon'], self.ico, prog)
            pulse = 1.0 + 0.04 * math.sin((t - ti) * 5.0) * e_out((t - ti) / 0.6)
            ix = cx - w / 2 + (18 * S + self.ico / 2) * sc
            blit(frame, ic, ix, cy, sc * pulse, a)
            tx = ix + (self.ico / 2 + 16 * S + spr.shape[1] * 0.47) * sc
            blit(frame, spr, tx, cy - 2 * S * sc, sc * 0.94, a)


class Cards(Element):
    """Bilder (Testimonial / Zahlen) als weich auslaufende Karten neben dem Gesicht."""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        S = ctx.S
        self.cards = []
        for c in d['cards']:
            spr = img_card_sprite(c['file'], c['w'], feather=c.get('feather', 7))
            self.cards.append((c, spr))

    def front(self, ctx, frame, t):
        S = ctx.S
        for i, (c, spr) in enumerate(self.cards):
            ti = c['at']; to = c.get('out', self.t1)
            fin = c.get('fin', 0.55); fout = c.get('fout', 0.5)
            a, sc = env(t, ti, to, fin, fout)
            if 'pop' in c:   # schnelles "Aufploppen": startet kleiner, ueberschwingt kurz
                ain = clamp((t - ti) / fin); aout = clamp((to - t) / fout)
                sc = (c['pop'] + (1 - c['pop']) * e_back(ain)) * (1.0 + 0.03 * (1 - e_io(aout)))
            if a <= 0.004:
                continue
            cx = c['cx'] * S; cy = c['cy'] * S + 5 * S * math.sin((t - ti) * 0.9 + i * 2.0)
            hh, ww = spr.shape[:2]
            if c.get('frame', False):
                pad = 18 * S
                w = (ww + 2 * pad) * sc; h = (hh + 2 * pad) * sc
                glass(frame, cx - w / 2, cy - h / 2, w, h, 30 * S * sc, opacity=c.get('frame_opacity', 0.50) * a)
            else:
                # weicher Schatten fuer die Karte
                w = ww * sc; h = hh * sc
                glass(frame, cx - w / 2 + 6 * S, cy - h / 2 + 6 * S, w - 12 * S, h - 12 * S, 24 * S * sc, opacity=0.0001, shadow=0.0)
            blit(frame, spr, cx, cy, sc, c.get('opacity', 0.92) * a, rot=c.get('tilt', 0))


class Logo(Element):
    """Logo hinter der Person (Personenmaske), ca. 50 % deckend."""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        self.spr = logo_sprite(d['file'], d.get('height', 800))
        self.cx = d.get('cx', 960) * ctx.S; self.cy = d.get('cy', 520) * ctx.S
        self.op = d.get('opacity', 0.5)

    def needs_matte(self, t):
        return self.active(t)

    def behind(self, ctx, frame, t):
        a, sc = env(t, self.t0, self.t1, 0.55, 0.6)
        sc = 0.82 + (sc - 0.9) * 1.6 if t < (self.t0 + self.t1) / 2 else sc * 1.0
        blit(frame, self.spr, self.cx, self.cy, sc, self.op * a)


class Orbit(Element):
    """Zwei Clip-Fenster kreisen um den Kopf: oben hinter ihr, unten davor; 50 % durchsichtig, weiche Kanten."""

    def __init__(self, d, ctx):
        super().__init__(d, ctx)
        S = ctx.S
        self.wins = []
        wh = int(d.get('h', 330) * S); ww = int(wh * 9 / 16)
        for c in d['clips']:
            cap = cv2.VideoCapture(c['file'])
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            cap.set(cv2.CAP_PROP_POS_MSEC, c['ss'] * 1000.0)
            frames = []
            n = int(math.ceil((self.t1 - self.t0 + 0.3) * 30))
            step = max(1, int(round(fps / 30.0)))
            k = 0
            while len(frames) < n:
                ok, fr = cap.read()
                if not ok:
                    break
                if k % step == 0:
                    frames.append(clip_window_sprite(fr, ww, wh, 26 * S, 9 * S))
                k += 1
            cap.release()
            self.wins.append({'frames': frames, 'th0': c['th0'], 'sx': c['sx'] * S, 'ax': c.get('ax', 60) * S,
                              'ay': c.get('ay', 110) * S, 'rot': c.get('rot', 5)})
        self.cy = d['cy'] * S
        self.omega = d.get('omega', 0.30)
        self.op = d.get('opacity', 0.55)

    def _pose(self, w, t):
        """Kreist/pendelt in einer kleinen Schleife seitlich neben dem Kopf (nie vor dem Gesicht)."""
        th = math.radians(w['th0']) + 2 * math.pi * self.omega * (t - self.t0)
        x = w['sx'] + w['ax'] * math.cos(th)
        y = self.cy + w['ay'] * math.sin(th)
        dep = math.sin(th)
        sc = 0.88 + 0.16 * (dep + 1) / 2
        return x, y, sc, w['rot'] * math.cos(th)

    def front(self, ctx, frame, t):
        a, sc0 = env(t, self.t0, self.t1, 0.6, 0.5)
        if a <= 0.004:
            return
        # kleinere Fenster zuerst, damit die "vorderen" oben liegen
        order = sorted(self.wins, key=lambda w: self._pose(w, t)[2])
        for w in order:
            x, y, sc, rot = self._pose(w, t)
            fr = w['frames']
            if not fr:
                continue
            idx = min(len(fr) - 1, int(max(0.0, t - self.t0) * 30))
            blit(frame, fr[idx], x, y, sc * (0.9 + 0.1 * sc0), self.op * a, rot=rot)


TYPES = {'checklist': Checklist, 'pills': Pills, 'icons': IconStack, 'cards': Cards, 'logo': Logo, 'orbit': Orbit}


# ------------------------------------------------------------------ Personenmaske
class Matte:
    def __init__(self):
        import mediapipe as mp
        from mediapipe.tasks.python import vision
        from mediapipe.tasks.python.core.base_options import BaseOptions
        self.mp = mp
        self.seg = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_path=os.path.join(SKILL, 'models', 'selfie_segmenter.tflite')),
            running_mode=vision.RunningMode.VIDEO, output_confidence_masks=True, output_category_mask=False))
        self.prev = None; self.last_ms = -1

    @staticmethod
    def _guided(I, p, r=8, eps=2e-3):
        box = lambda x: cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1))
        mI, mp_ = box(I), box(p); a = (box(I * p) - mI * mp_) / (box(I * I) - mI * mI + eps); b = mp_ - a * mI
        return np.clip(box(a) * I + box(b), 0, 1)

    def __call__(self, bgr_frame, t):
        H, W = bgr_frame.shape[:2]
        sw = 960; sh = int(round(sw * H / W))
        small = cv2.resize(bgr_frame, (sw, sh), interpolation=cv2.INTER_AREA)
        rgb = np.ascontiguousarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
        ms = max(int(t * 1000), self.last_ms + 1); self.last_ms = ms
        img = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        m = self.seg.segment_for_video(img, ms).confidence_masks[-1].numpy_view().astype(np.float32)
        m = m.reshape(m.shape[0], m.shape[1])
        if m.shape != (sh, sw):
            m = cv2.resize(m, (sw, sh))
        m = self._guided(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255, m)
        m = np.clip((m - 0.5) * 1.6 + 0.5, 0, 1)
        if self.prev is not None:
            m = 0.7 * m + 0.3 * self.prev
        self.prev = m
        return cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]


# ------------------------------------------------------------------ Gesicht
def find_face(src, W, H, n=14):
    """Median der Gesichtsposition (cx, cy, Breite) in Pixeln, mit YuNet aus dem Effekte-Skill."""
    try:
        cap = cv2.VideoCapture(src)
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        sw = 960; sh = int(round(sw * H / W))
        fd = cv2.FaceDetectorYN.create(os.path.join(SKILL, 'models', 'yunet.onnx'), '', (sw, sh), 0.6, 0.3, 20)
        res = []
        for i in range(n):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (i + 0.5) / n))
            ok, fr = cap.read()
            if not ok:
                continue
            fr = cv2.resize(fr, (sw, sh))
            _, f = fd.detect(fr)
            if f is not None and len(f):
                r = max(f, key=lambda r: r[2] * r[3])
                res.append(((r[0] + r[2] / 2) / sw * W, (r[1] + r[3] / 2) / sh * H, r[2] / sw * W))
        cap.release()
        if res:
            a = np.array(res); return tuple(np.median(a, 0))
    except Exception as e:
        print('[fx] Gesichtserkennung fehlgeschlagen:', e, file=sys.stderr)
    return (W * 0.52, H * 0.28, W * 0.065)


# ------------------------------------------------------------------ Laufzeit
def probe(src):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,duration',
                        '-of', 'json', src], capture_output=True, text=True)
    s = json.loads(r.stdout)['streams'][0]
    n, dd = s['r_frame_rate'].split('/')
    return int(s['width']), int(s['height']), float(n) / float(dd), float(s.get('duration', 0))


def build(plan, W, H, fps, src):
    G.S = W / 1920.0
    ctx = Ctx(); ctx.S = G.S; ctx.W = W; ctx.H = H; ctx.fps = fps
    fx, fy, fw = find_face(src, W, H)
    if plan.get('face'):
        fx, fy, fw = plan['face'][0] * W, plan['face'][1] * H, plan['face'][2] * W
    ctx.face = (fx, fy, fw)
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    els = []
    for d in plan['elements']:
        d = json.loads(json.dumps(d))
        # relative Dateipfade (Repo-Root oder Plan-Ordner)
        def fix(p):
            if os.path.isabs(p) or os.path.exists(p):
                return p
            for b in (ROOT, base):
                q = os.path.join(b, p)
                if os.path.exists(q):
                    return q
            return p
        if 'file' in d: d['file'] = fix(d['file'])
        for c in d.get('cards', []): c['file'] = fix(c['file'])
        for c in d.get('clips', []): c['file'] = fix(c['file'])
        els.append(TYPES[d['type']](d, ctx))
    return ctx, els


def compose(ctx, els, frame, t, matte):
    act = [e for e in els if e.active(t)]
    if not act:
        return frame
    behind = [e for e in act if e.needs_matte(t)]
    if behind:
        orig = frame.copy()
        for e in behind:
            e.behind(ctx, frame, t)
        m = matte(orig, t)
        f32 = frame.astype(np.float32); o32 = orig.astype(np.float32)
        frame = np.clip(f32 * (1 - m) + o32 * m, 0, 255).astype(np.uint8)
    for e in act:
        e.front(ctx, frame, t)
    return frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('plan'); ap.add_argument('out', nargs='?')
    ap.add_argument('--start', type=float, default=0.0); ap.add_argument('--dur', type=float, default=0.0)
    ap.add_argument('--crf', type=int, default=18); ap.add_argument('--preset', default='medium')
    ap.add_argument('--still', default=''); ap.add_argument('--outdir', default='.')
    a = ap.parse_args()
    plan = json.load(open(a.plan, encoding='utf-8-sig'))
    src = plan['src']
    if not os.path.isabs(src) and not os.path.exists(src):
        src = os.path.join(ROOT, src)
    W, H, fps, dur_src = probe(src)
    ctx, els = build(plan, W, H, fps, src)
    need_matte = any(e.needs_matte(t) for e in els for t in (e.t0 + 0.3,))
    matte = Matte() if any(isinstance(e, (Logo, Orbit)) for e in els) else None
    print(f'[fx] {W}x{H} @ {fps:g} fps, Gesicht {tuple(round(v) for v in ctx.face)}, {len(els)} Elemente', flush=True)

    if a.still:
        os.makedirs(a.outdir, exist_ok=True)
        for ts in a.still.split(','):
            t = float(ts)
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, t - 0.0):.3f}', '-i', src, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                               capture_output=True)
            fr = np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3).copy()
            # Zustand bis zu t einspielen (Matte benoetigt Verlauf nur grob)
            if matte: matte.prev = None
            fr = compose(ctx, els, fr, t, matte)
            p = os.path.join(a.outdir, f'still_{t:07.2f}.png')
            cv2.imwrite(p, fr)
            print('[fx] Standbild', p, flush=True)
        return

    start = a.start; total = dur_src - start if a.dur <= 0 else a.dur
    dec = ['ffmpeg', '-v', 'error', '-ss', f'{start:.3f}', '-i', src, '-t', f'{total:.3f}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-']
    enc = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', f'{fps:g}', '-i', '-',
           '-ss', f'{start:.3f}', '-t', f'{total:.3f}', '-i', src, '-map', '0:v', '-map', '1:a?',
           '-c:v', 'libx264', '-preset', a.preset, '-crf', str(a.crf), '-pix_fmt', 'yuv420p', '-profile:v', 'high',
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
           '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', '-shortest', a.out]
    pd = subprocess.Popen(dec, stdout=subprocess.PIPE, bufsize=W * H * 3 * 2)
    pe = subprocess.Popen(enc, stdin=subprocess.PIPE)
    n = 0; fb = W * H * 3; t0 = time.time()
    buf = bytearray(fb)
    try:
        while True:
            got = pd.stdout.readinto(buf)
            if got < fb:
                # ggf. Rest nachlesen
                while got < fb:
                    more = pd.stdout.readinto(memoryview(buf)[got:])
                    if not more:
                        break
                    got += more
                if got < fb:
                    break
            fr = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
            t = start + n / fps
            fr = compose(ctx, els, fr, t, matte)
            pe.stdin.write(fr.tobytes())
            n += 1
            if n % 600 == 0:
                print(f'[fx] {n} Frames ({t:.1f} s), {n / (time.time() - t0):.1f} fps', flush=True)
    finally:
        pe.stdin.close(); pe.wait(); pd.stdout.close(); pd.wait()
    print(f'[fx] FERTIG {a.out} ({n} Frames, {time.time() - t0:.0f}s)', flush=True)


if __name__ == '__main__':
    main()
