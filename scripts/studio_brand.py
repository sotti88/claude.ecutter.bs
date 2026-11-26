#!/usr/bin/env python3
"""studio_brand.py: Farben und Schriften aus einem Brandboard (PDF oder Bild) lesen.

PDF  : Hex-Codes und RGB-Angaben im Text (am zuverlaessigsten), gefuellte Flaechen (Farbfelder), eingebettete
       Schriftnamen, notfalls dominante Farben der gerenderten Seiten.
Bild : dominante Farben (Median-Cut), keine Schrifterkennung.
analyze(path, known_fonts) -> {"colors": [{"hex": "#6E1D1D", "src": "text|fill|image"}], "fonts": [{"name", "match"}]}
"""
import re, os
from PIL import Image

SUBSET = re.compile(r'^[A-Z]{6}\+')
WEIGHTS = re.compile(r'(?i)[-_ ]?(regular|bold|semibold|extrabold|black|light|medium|italic|oblique|thin|book|roman|condensed|variable|\d{3})+$')


def hexof(r, g, b):
    return '#%02X%02X%02X' % (max(0, min(255, int(round(r)))), max(0, min(255, int(round(g)))), max(0, min(255, int(round(b)))))


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def dist(a, b):
    ra, rb = rgb(a), rgb(b)
    return sum((x - y) ** 2 for x, y in zip(ra, rb)) ** 0.5


def dedupe(items, thr):
    out = []
    for h, src in items:
        if not any(dist(h, o[0]) < thr for o in out):
            out.append((h, src))
    return out


def quantize(img, n=10):
    img = img.convert('RGB')
    img.thumbnail((256, 256))
    q = img.quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[:n * 3]
    counts = sorted(q.getcolors(), reverse=True)
    return [(hexof(*pal[i * 3:i * 3 + 3]), c) for c, i in counts]


def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def clean_family(name):
    """'ABCDEF+PlayfairDisplay-Bold' -> 'Playfair Display'"""
    n = WEIGHTS.sub('', SUBSET.sub('', name))
    n = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', n).replace('-', ' ').replace('_', ' ')
    n = re.sub(r'\s?(PSMT|MT|PS)$', '', n.strip())
    return n.strip()


REGULAR = ('regular', 'book', 'roman', 'normal', 'medium', '')


def match_font(name, known):
    """Sucht die passende Schrift unter den vorhandenen: erst exakter Name, dann Familie (bevorzugt Regular)."""
    full = norm(SUBSET.sub('', name))
    fam = norm(clean_family(name))
    for f in known:
        if full in (norm(f['label']), norm(f['id']), norm(f.get('family', '') + f.get('style', ''))):
            return f['id']
    cands = [f for f in known if len(fam) >= 3 and norm(f.get('family') or f['label']) == fam]
    if not cands:
        cands = [f for f in known if len(fam) >= 4 and (norm(f['id']).startswith(fam) or norm(f['label']).startswith(fam))]
    if not cands:
        return None
    cands.sort(key=lambda f: (0 if (f.get('style', '').lower() in REGULAR) else 1, 0 if '[' in f['file'] else 1, len(f['id'])))
    return cands[0]['id']


def analyze_pdf(path, known_fonts):
    try:
        import pymupdf
    except ImportError:
        raise RuntimeError('Zum Lesen von PDFs fehlt das Paket pymupdf. Einmal installieren: pip install pymupdf (oder als Bild/Screenshot hochladen)')
    doc = pymupdf.open(path)
    texts, fills, fonts = [], {}, []
    for pno, page in enumerate(doc):
        if pno >= 8:
            break
        t = page.get_text()
        for m in re.finditer(r'#([0-9a-fA-F]{6})\b', t):
            texts.append(('#' + m.group(1).upper(), 'text'))
        for m in re.finditer(r'(?i)\bR\s*[:=]?\s*(\d{1,3})\s*[,/ ]\s*G\s*[:=]?\s*(\d{1,3})\s*[,/ ]\s*B\s*[:=]?\s*(\d{1,3})', t):
            if all(int(x) <= 255 for x in m.groups()):
                texts.append((hexof(*map(int, m.groups())), 'text'))
        for m in re.finditer(r'(?i)RGB\s*[:(]?\s*(\d{1,3})[\s,/]+(\d{1,3})[\s,/]+(\d{1,3})', t):
            if all(int(x) <= 255 for x in m.groups()):
                texts.append((hexof(*map(int, m.groups())), 'text'))
        for f in page.get_fonts():
            n = SUBSET.sub('', f[3] or '')
            if n and n not in fonts:
                fonts.append(n)
        try:
            for d in page.get_drawings():
                c = d.get('fill')
                r = d.get('rect')
                if c and r and len(c) >= 3:
                    area = r.width * r.height
                    if 150 < area < page.rect.width * page.rect.height * 0.9:
                        h = hexof(c[0] * 255, c[1] * 255, c[2] * 255)
                        fills[h] = fills.get(h, 0) + area
        except Exception:
            pass
    colors = dedupe(texts, 3)
    fill_sorted = [(h, 'fill') for h, _ in sorted(fills.items(), key=lambda kv: -kv[1])]
    for it in dedupe(fill_sorted, 14):
        if not any(dist(it[0], c[0]) < 14 for c in colors):
            colors.append(it)
    if len(colors) < 3:
        for pno in range(min(3, len(doc))):
            pix = doc[pno].get_pixmap(matrix=pymupdf.Matrix(0.6, 0.6))
            img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
            for h, _ in quantize(img, 10):
                if not any(dist(h, c[0]) < 26 for c in colors):
                    colors.append((h, 'image'))
    return colors, fonts


def analyze(path, known_fonts):
    ext = os.path.splitext(path)[1].lower()
    fonts = []
    if ext == '.pdf':
        colors, fonts = analyze_pdf(path, known_fonts)
    else:
        img = Image.open(path)
        colors = dedupe([(h, 'image') for h, _ in quantize(img, 12)], 26)
    # fast reines Weiss/Schwarz-Rauschen am Ende, Hauptfarben zuerst: Reihenfolge bleibt, Maximal 12
    colors = colors[:12]
    return dict(colors=[dict(hex=h, src=s) for h, s in colors],
                fonts=[dict(name=n, family=clean_family(n), match=match_font(n, known_fonts)) for n in fonts])
