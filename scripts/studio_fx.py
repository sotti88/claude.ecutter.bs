#!/usr/bin/env python3
"""studio_fx.py: Effekte-Skill (51 Effekte) mit waehlbaren Farben und Schriften.

Duenner Wrapper fuer fx_brand.py / fx.py: laedt die Engine, legt die Marken-Farben und
-Schriften aus --theme theme.json darueber und ruft dann fx.main() auf (gleiche Argumente
wie fx.py: --plan plan.json in.mp4 out.mp4 [--still 1.2,3.5] [--width 1080]).
Mit der Skill-venv starten (mediapipe):  ~/.claude/skills/effects/.venv/Scripts/python.exe

theme.json:
  {"brand": true,                      # false = Original-Look des Skills (Farben/Schriften unveraendert)
   "colors": {"primary":"#6E1D1D","dark":"#3E0F0F","accent":"#EAD7C3","light":"#F7F2E9","taupe":"#A7A095","sage":"#B7BCAE"},
   "fonts":  {"head":"<ttf>","accent":"<ttf>","body":"<ttf>"}}
"""
import os, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

theme = {}
if '--theme' in sys.argv:
    i = sys.argv.index('--theme')
    theme = json.load(open(sys.argv[i + 1], encoding='utf-8'))
    del sys.argv[i:i + 2]

if theme.get('brand', True):
    import fx_brand as B
    fx = B.fx
else:
    import importlib.util
    B = None
    spec = importlib.util.spec_from_file_location('fx', os.path.join(os.path.expanduser('~'), '.claude', 'skills', 'effects', 'scripts', 'fx.py'))
    fx = importlib.util.module_from_spec(spec); sys.modules['fx'] = fx; spec.loader.exec_module(fx)

def _movable(fn):
    """dx/dy (Anteil von Breite/Hoehe): verschiebt den Bezugspunkt (Gesicht) und x/y-Optionen, der Effekt wandert mit."""
    def wrapped(c, e):
        try:
            dx, dy = float(e.o.pop('dx', 0) or 0), float(e.o.pop('dy', 0) or 0)
        except (TypeError, ValueError):
            dx = dy = 0.0
        if not dx and not dy:
            return fn(c, e)
        ox, oy, o = c.fx, c.fy, dict(e.o)
        c.fx, c.fy = ox + dx * c.W, oy + dy * c.H
        for k, d_ in (('x', dx), ('y', dy)):
            if k in e.o:
                try: e.o[k] = max(0.0, min(1.0, float(e.o[k]) + d_))
                except (TypeError, ValueError): pass
        try:
            return fn(c, e)
        finally:
            c.fx, c.fy = ox, oy
            e.o.clear(); e.o.update(o)
    return wrapped


for _k, (_fn, _d) in list(fx.EFFECTS.items()):
    fx.EFFECTS[_k] = (_movable(_fn), _d)

HEAD_KINDS = ('bold', 'anton')
ACCENT_KINDS = ('serif', 'didonei', 'hand')
BODY_KINDS = ('ui', 'uim', 'uib', 'mont', 'monts', 'montb', 'didone', 'didoneb', 'mono')
KIND_W = {'ui': 500, 'uim': 600, 'uib': 700, 'mont': 500, 'monts': 600, 'montb': 700, 'serif': 500, 'didonei': 500,
          'didone': 500, 'didoneb': 800, 'bold': 800, 'anton': 400, 'hand': 500, 'mono': 500}


def hexrgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def apply_fonts(fonts):
    from PIL import ImageFont
    for kinds, key in ((HEAD_KINDS, 'head'), (ACCENT_KINDS, 'accent'), (BODY_KINDS, 'body')):
        p = fonts.get(key)
        if p and os.path.exists(p):
            for k in kinds:
                fx.FONT[k] = p
    cache = {}

    def font(kind, size):
        key = (kind, int(size))
        if key not in cache:
            f = ImageFont.truetype(fx.FONT[kind], max(6, int(size)))
            try:
                vals = []
                for ax in f.get_variation_axes():
                    nm = ax['name'].decode() if isinstance(ax['name'], bytes) else str(ax['name'])
                    if 'eight' in nm:
                        vals.append(max(ax['minimum'], min(ax['maximum'], KIND_W.get(kind, 500))))
                    elif 'ptical' in nm:
                        vals.append(max(ax['minimum'], min(ax['maximum'], 24)))
                    else:
                        vals.append(ax['default'])
                f.set_variation_by_axes(vals)
            except Exception:
                pass  # statische Schrift
            cache[key] = f
        return cache[key]
    fx.font = font
    fx._fc.clear()


if theme.get('brand', True) and B is not None:
    c = theme.get('colors', {})
    for attr, key in (('BURG', 'primary'), ('WINE', 'dark'), ('BEIGE', 'accent'), ('CREME', 'light'), ('TAUPE', 'taupe'), ('SAGE', 'sage')):
        if c.get(key):
            setattr(B, attr, hexrgb(c[key]))
    apply_fonts(theme.get('fonts', {}))

if __name__ == '__main__':
    fx.main()
