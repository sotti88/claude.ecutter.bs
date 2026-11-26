#!/usr/bin/env python3
"""studio_post.py: Zoom-Pushes, Titel/Hooks und Untertitel fuer das Studio (numpy/cv2/PIL).

  studio_post.py zoom in.mp4 out.mp4 post.json          ruhige Zoom-Pushes
  studio_post.py text in.mp4 out.mp4 post.json          Titel + Untertitel ueber das Video
  studio_post.py text in.png out.png post.json --at 2.0 dasselbe fuer EIN Standbild (Zeit = --at)

post.json (Zeiten in Sekunden des Eingangsvideos):
  {"theme": {"colors": {primary, dark, accent, light}, "fonts": {head, accent, body}},
   "zooms":    [{"t0": 3, "t1": 7, "zoom": 1.08, "fx": 0.5, "fy": 0.38}],
   "titles":   [{"t0": 0, "t1": 3, "text": "Das *Geheimnis*", "style": "box|glass|light|plain", "y": 0.2, "size": 0.075}],
   "captions": {"on": true, "words": [{"w": "Hallo", "s": 0.1, "e": 0.4}], "y": 0.72, "size": 0.062, "style": "box|color|plain",
                "per_page": 3, "upper": false, "keys": ["wort"], "font": "head|body"}}
`*wort*` in Titeln = Akzent-Schrift (kursiv) in Akzent-Farbe.
"""
import os, sys, json, math, subprocess, argparse
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(os.path.dirname(HERE), 'assets', 'fonts')


# ------------------------------------------------------------------ Helfer
def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def e_out(x):
    x = clamp(x); return 1 - (1 - x) ** 3


def e_io(x):
    x = clamp(x); return x * x * (3 - 2 * x)


def e_back(x, s=1.5):
    x = clamp(x); c = s + 1; return 1 + c * (x - 1) ** 3 + s * (x - 1) ** 2


_FC = {}


def font(path, size, weight=600):
    key = (path, int(size), weight)
    if key not in _FC:
        f = ImageFont.truetype(path, max(6, int(size)))
        try:
            vals = []
            for ax in f.get_variation_axes():
                nm = ax['name'].decode() if isinstance(ax['name'], bytes) else str(ax['name'])
                if 'eight' in nm:
                    vals.append(max(ax['minimum'], min(ax['maximum'], weight)))
                elif 'ptical' in nm:
                    vals.append(max(ax['minimum'], min(ax['maximum'], 24)))
                else:
                    vals.append(ax['default'])
            f.set_variation_by_axes(vals)
        except Exception:
            pass
        _FC[key] = f
    return _FC[key]


def premult(img):
    a = np.asarray(img.convert('RGBA'), dtype=np.float32)
    al = a[..., 3:4] / 255.0
    out = np.empty_like(a)
    out[..., 0] = a[..., 2] * al[..., 0]; out[..., 1] = a[..., 1] * al[..., 0]; out[..., 2] = a[..., 0] * al[..., 0]
    out[..., 3] = a[..., 3]
    return np.clip(out, 0, 255).astype(np.uint8)


def blit(frame, spr, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.004 or scale <= 0.01:
        return
    h, w = spr.shape[:2]
    if abs(scale - 1) > 1e-3:
        nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        spr = cv2.resize(spr, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        h, w = nh, nw
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(frame.shape[1], x0 + w), min(frame.shape[0], y0 + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    s = spr[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0].astype(np.float32)
    a = (s[..., 3:4] / 255.0) * alpha
    roi = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    frame[fy0:fy1, fx0:fx1] = np.clip(roi * (1 - a) + s[..., :3] * alpha, 0, 255).astype(np.uint8)


class Theme:
    def __init__(self, d):
        c = d.get('colors', {})
        f = d.get('fonts', {})
        self.primary = hexrgb(c.get('primary', '#6E1D1D')); self.dark = hexrgb(c.get('dark', '#3E0F0F'))
        self.accent = hexrgb(c.get('accent', '#EAD7C3')); self.light = hexrgb(c.get('light', '#F7F2E9'))
        dflt = lambda n: os.path.join(FONTS, n)
        self.head = f.get('head') or dflt('Anton-Regular.ttf')
        self.acc = f.get('accent') or dflt('CormorantGaramond-Italic.ttf')
        self.body = f.get('body') or dflt('CormorantGaramond.ttf')


# ------------------------------------------------------------------ Zoom
def zoom_at(zooms, t):
    z = 1.0
    for it in zooms:
        d = max(it['t1'] - it['t0'], 0.1)
        u = (t - it['t0']) / d
        if u < 0 or u > 1:
            continue
        if u < 0.55:
            k = e_io(u / 0.55)
        elif u < 0.75:
            k = 1.0
        else:
            k = 1 - e_io((u - 0.75) / 0.25)
        z = max(z, 1 + (it['zoom'] - 1) * k)
    return z


def apply_zoom(frame, zooms, t):
    z = zoom_at(zooms, t)
    if z <= 1.0005:
        return frame
    H, W = frame.shape[:2]
    it = max((i for i in zooms if i['t0'] <= t <= i['t1']), key=lambda i: i['zoom'])
    cw, ch = W / z, H / z
    cx = min(max(it.get('fx', 0.5) * W, cw / 2), W - cw / 2)
    cy = min(max(it.get('fy', 0.4) * H, ch / 2), H - ch / 2)
    x0, y0 = int(round(cx - cw / 2)), int(round(cy - ch / 2))
    crop = frame[y0:y0 + int(round(ch)), x0:x0 + int(round(cw))]
    return cv2.resize(crop, (W, H), interpolation=cv2.INTER_CUBIC)


# ------------------------------------------------------------------ Text-Sprites
def rich_runs(text, th, size, base_col, acc_col, base_font, base_w=700):
    """'Das *Geheimnis*' -> [(text, font, color)] ; *..* = Akzent-Schrift (kursiv, etwas groesser)."""
    runs = []
    for i, part in enumerate(text.split('*')):
        if not part:
            continue
        if i % 2 == 1:
            runs.append((part, font(th.acc, size * 1.1, 600), acc_col))
        else:
            runs.append((part, font(base_font, size, base_w), base_col))
    return runs


def wrap_lines(text, th, size, max_w, base_font, base_w):
    """Zeilenumbruch auf Wortebene; '\n' erzwingt Umbruch. Gibt Liste von Zeilen (Run-Listen) zurueck."""
    dummy = ImageDraw.Draw(Image.new('RGBA', (4, 4)))
    lines = []
    for raw in text.split('\n'):
        words, cur, in_acc = raw.split(' '), [], False
        cur_txt = ''
        for w in words:
            trial = (cur_txt + ' ' + w).strip()
            runs = rich_runs(trial, th, size, (0, 0, 0), (0, 0, 0), base_font, base_w)
            wd = sum(dummy.textlength(t, font=f) for t, f, _ in runs)
            if wd > max_w and cur_txt:
                lines.append(cur_txt); cur_txt = w
            else:
                cur_txt = trial
        lines.append(cur_txt)
    return lines


def title_sprite(tt, W, th, bg_patch=None):
    style = tt.get('style', 'box')
    size = tt.get('size', 0.075) * W
    base_font = th.head if tt.get('font', 'head') == 'head' else th.body
    base_w = 700
    upper = tt.get('upper', style != 'plain')
    text = tt['text'].upper() if upper else tt['text']
    # *akzent* bleibt, aber Gross-/Kleinschreibung der Akzentwoerter lassen
    if upper:
        text = '*'.join(p if i % 2 == 1 else p.upper() for i, p in enumerate(tt['text'].split('*')))
    max_w = W * 0.86 - (0.1 * size * 2)
    lines = wrap_lines(text, th, size, max_w, base_font, base_w)
    if style == 'light':
        txt_col, acc_col, box_col = th.dark, th.primary, th.light
    elif style == 'glass':
        txt_col, acc_col, box_col = th.light, th.accent, th.primary
    elif style == 'plain':
        txt_col, acc_col, box_col = th.light, th.accent, None
    else:
        txt_col, acc_col, box_col = th.light, th.accent, th.primary
    if tt.get('color'):
        txt_col = hexrgb(tt['color'])
    if tt.get('box_color'):
        box_col = hexrgb(tt['box_color'])
    dummy = ImageDraw.Draw(Image.new('RGBA', (4, 4)))
    rows = []
    for ln in lines:
        runs = rich_runs(ln, th, size, txt_col, acc_col, base_font, base_w)
        wd = sum(dummy.textlength(t, font=f) for t, f, _ in runs)
        asc = max(f.getmetrics()[0] for _, f, _ in runs); desc = max(f.getmetrics()[1] for _, f, _ in runs)
        rows.append((runs, wd, asc, desc))
    lh = max(a + d for _, _, a, d in rows) * 1.02
    tw = max(r[1] for r in rows); th_ = lh * len(rows)
    padx, pady = size * 0.55, size * 0.30
    m = int(size * 0.5)
    bw, bh = int(tw + 2 * padx), int(th_ + 2 * pady)
    Wc, Hc = bw + 2 * m, bh + 2 * m
    img = Image.new('RGBA', (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    if style in ('box', 'light'):
        d.rounded_rectangle([m, m, m + bw, m + bh], radius=size * 0.32, fill=box_col + (255,))
    elif style == 'glass':
        d.rounded_rectangle([m, m, m + bw, m + bh], radius=size * 0.38, fill=box_col + (150,),
                            outline=th.accent + (120,), width=max(2, int(size * 0.025)))
    elif style == 'plain':
        # weicher Schatten fuer Lesbarkeit
        sh = Image.new('L', (Wc, Hc), 0); ds = ImageDraw.Draw(sh)
        y = m + pady
        for runs, wd, asc, desc in rows:
            x = m + padx + (tw - wd) / 2
            for t, f, col in runs:
                ds.text((x, y + asc), t, font=f, fill=200, anchor='ls'); x += d.textlength(t, font=f)
            y += lh
        sh = sh.filter(ImageFilter.GaussianBlur(size * 0.08))
        base = Image.new('RGBA', (Wc, Hc), th.dark + (0,)); base.putalpha(sh)
        img = Image.alpha_composite(base, img); d = ImageDraw.Draw(img)
    y = m + pady
    for runs, wd, asc, desc in rows:
        x = m + padx + (tw - wd) / 2
        for t, f, col in runs:
            d.text((x, y + asc), t, font=f, fill=col + (255,), anchor='ls')
            x += d.textlength(t, font=f)
        y += lh
    return premult(img), (style == 'glass')


def glass_under(frame, spr, cx, cy, alpha, th):
    """Milchglas-Effekt: Bereich hinter der Glas-Karte weichzeichnen (vor dem Blit)."""
    h, w = spr.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(frame.shape[1], x0 + w), min(frame.shape[0], y0 + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    roi = frame[fy0:fy1, fx0:fx1]
    small = cv2.resize(roi, (max(2, roi.shape[1] // 6), max(2, roi.shape[0] // 6)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 3)
    blur = cv2.resize(small, (roi.shape[1], roi.shape[0]), interpolation=cv2.INTER_LINEAR)
    m = (spr[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0, 3:4].astype(np.float32) / 255.0) * alpha
    frame[fy0:fy1, fx0:fx1] = np.clip(roi * (1 - m) + blur * m, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ Untertitel
def norm(w):
    return w.strip(".,?!—-:;\"'()… ").lower()


def build_pages(words, per_page):
    pages, cur = [], []
    for w in words:
        if cur and (len(cur) >= per_page or sum(len(x['t']) for x in cur) + len(w['t']) > 18):
            pages.append(cur); cur = []
        cur.append(w)
        if w['t'][-1] in '.?!:;' or len(cur) >= per_page:
            pages.append(cur); cur = []
    if cur:
        pages.append(cur)
    return pages


class Captions:
    def __init__(self, cfg, W, th):
        self.cfg, self.W, self.th = cfg, W, th
        self.on = cfg.get('on', True) and bool(cfg.get('words'))
        words = []
        for x in cfg.get('words', []):
            txt = x['w'].strip()
            if not txt:
                continue
            end = x['e']
            est = 0.10 + 0.065 * len(norm(txt))
            words.append({'t': txt, 's': max(x['s'], end - est), 'e': end})
        self.pages = build_pages(words, int(cfg.get('per_page', 3)))
        self.keys = {norm(k) for k in cfg.get('keys', []) if k}
        self.cache = {}

    def sprite(self, pi, active):
        key = (pi, active)
        if key in self.cache:
            return self.cache[key]
        cfg, th, W = self.cfg, self.th, self.W
        page = self.pages[pi]
        size = cfg.get('size', 0.062) * W
        style = cfg.get('style', 'box')
        base_font = th.head if cfg.get('font', 'head') == 'head' else th.body
        upper = cfg.get('upper', False)
        dummy = ImageDraw.Draw(Image.new('RGBA', (4, 4)))
        k = 1.0
        while True:
            items = []
            for i, w in enumerate(page):
                kw = norm(w['t']) in self.keys
                txt = w['t'].upper() if upper else w['t']
                f = font(th.acc, size * k * 1.12, 600) if kw else font(base_font, size * k, 700)
                items.append((txt, f, kw, i == active))
            widths = [dummy.textlength(t, font=f) for t, f, _, _ in items]
            space = size * k * 0.42
            total = sum(widths) + space * (len(items) - 1) + size * k * 0.6
            if total <= W * 0.92 or k < 0.4:
                break
            k *= 0.93
        asc = max(f.getmetrics()[0] for _, f, _, _ in items); desc = max(f.getmetrics()[1] for _, f, _, _ in items)
        m = int(size * 0.5)
        SW, SH = int(total + 2 * m), int(asc + desc + 2 * m)
        img = Image.new('RGBA', (SW, SH), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        x = m + size * k * 0.3
        stroke = max(2, int(size * 0.07))
        for (txt, f, kw, act), wd in zip(items, widths):
            y = m + asc
            if act and style == 'box':
                d.rounded_rectangle([x - size * 0.2, m - size * 0.04, x + wd + size * 0.2, m + asc + desc + size * 0.04],
                                    radius=size * 0.26, fill=th.primary + (255,))
                col = th.light
                d.text((x, y), txt, font=f, fill=col + (255,), anchor='ls')
            else:
                col = th.accent if (kw or (act and style == 'color')) else th.light
                d.text((x, y), txt, font=f, fill=col + (255,), anchor='ls', stroke_width=stroke, stroke_fill=th.dark + (255,))
            x += wd + space
        self.cache[key] = premult(img)
        return self.cache[key]

    def draw(self, frame, t):
        if not self.on:
            return
        H = frame.shape[0]
        cy = self.cfg.get('y', 0.72) * H
        for pi, pg in enumerate(self.pages):
            p0 = pg[0]['s']
            nxt = self.pages[pi + 1][0]['s'] if pi + 1 < len(self.pages) else 1e9
            p1 = min(nxt, pg[-1]['e'] + 0.30)
            if p0 <= t < p1:
                act = max([k for k, w in enumerate(pg) if w['s'] <= t] or [0])
                s = 0.92 + 0.08 * e_back((t - p0) / 0.14)
                blit(frame, self.sprite(pi, act), self.W / 2, cy, s, 1.0)
                return


class TextLayer:
    def __init__(self, plan, W):
        self.th = Theme(plan.get('theme', {}))
        self.titles = plan.get('titles', [])
        self.W = W
        self.cap = Captions(plan.get('captions', {}), W, self.th)
        self.tcache = {}

    def draw(self, frame, t):
        H, W = frame.shape[:2]
        for i, tt in enumerate(self.titles):
            if not (tt['t0'] <= t <= tt['t1']):
                continue
            if i not in self.tcache:
                self.tcache[i] = title_sprite(tt, W, self.th)
            spr, is_glass = self.tcache[i]
            lt, rest = t - tt['t0'], tt['t1'] - t
            sc = 0.6 + 0.4 * e_back(lt / 0.32)
            a = clamp(lt / 0.12) * (clamp(rest / 0.25) if rest < 0.25 else 1.0)
            if rest < 0.25:
                sc *= 0.94 + 0.06 * clamp(rest / 0.25)
            cy = tt.get('y', 0.2) * H
            if is_glass:
                glass_under(frame, spr if sc == 1 else cv2.resize(spr, None, fx=sc, fy=sc), W / 2, cy, a * 0.9, self.th)
            blit(frame, spr, W / 2, cy, sc, a)
        self.cap.draw(frame, t)


# ------------------------------------------------------------------ Video-Schleife
def probe(src):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,nb_frames:format=duration',
                        '-of', 'json', src], capture_output=True, text=True)
    j = json.loads(r.stdout)
    s = j['streams'][0]
    n, dd = s['r_frame_rate'].split('/')
    return int(s['width']), int(s['height']), float(n) / float(dd), float(j['format'].get('duration', 0))


def run_video(src, dst, fn, crf='17', preset='medium', label='post'):
    W, H, fps, dur = probe(src)
    fb = W * H * 3
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE, bufsize=fb * 2)
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', f'{fps:g}', '-i', '-',
                            '-i', src, '-map', '0:v', '-map', '1:a?', '-c:v', 'libx264', '-preset', preset, '-crf', crf, '-pix_fmt', 'yuv420p',
                            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                            '-c:a', 'copy', '-shortest', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    n, total = 0, max(1, int(dur * fps))
    buf = bytearray(fb)
    try:
        while True:
            got = dec.stdout.readinto(buf)
            while 0 < got < fb:
                more = dec.stdout.readinto(memoryview(buf)[got:])
                if not more:
                    break
                got += more
            if got < fb:
                break
            frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
            frame = fn(frame, n / fps)
            enc.stdin.write(frame.tobytes())
            n += 1
            if n % 30 == 0:
                print(f'[{label}] {n}/{total}', flush=True)
    finally:
        enc.stdin.close(); enc.wait(); dec.stdout.close(); dec.wait()
    print(f'[{label}] fertig {dst}', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=['zoom', 'text']); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('plan')
    ap.add_argument('--at', type=float, default=0.0); ap.add_argument('--crf', default='17'); ap.add_argument('--preset', default='medium')
    a = ap.parse_args()
    plan = json.load(open(a.plan, encoding='utf-8'))
    still = a.src.lower().endswith(('.png', '.jpg', '.jpeg'))
    if a.stage == 'zoom':
        zooms = plan.get('zooms', [])
        run_video(a.src, a.dst, lambda f, t: apply_zoom(f, zooms, t), a.crf, a.preset, 'zoom')
        return
    if still:
        fr = cv2.imread(a.src)
        layer = TextLayer(plan, fr.shape[1])
        layer.draw(fr, a.at)
        cv2.imwrite(a.dst, fr)
        print('[text] fertig', a.dst)
        return
    W, H, fps, dur = probe(a.src)
    layer = TextLayer(plan, W)
    run_video(a.src, a.dst, lambda f, t: (layer.draw(f, t), f)[1], a.crf, a.preset, 'text')


if __name__ == '__main__':
    main()
