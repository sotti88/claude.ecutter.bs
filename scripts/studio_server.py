#!/usr/bin/env python3
"""studio_server.py: lokale Web-Oberflaeche ("Studio") fuer den Video-Cutter.

Start:   python scripts/studio_server.py            (oeffnet http://127.0.0.1:8765)
         python scripts/studio_server.py --port 9000 --no-browser

Nur Standardbibliothek, laeuft unter Windows und macOS. Rechenarbeit machen die vorhandenen Skripte:
  cut_simple.py (Schnitt) -> studio_post.py zoom -> studio_fx.py (51 Effekte, Skill-venv) -> studio_post.py text (Titel + Untertitel).
Projekte liegen unter work/studio/<id>/ (project.json, proxy.mp4, wave.json, words.json, renders/).
"""
import os, sys, re, json, time, math, glob, shutil, hashlib, threading, subprocess, argparse, mimetypes, webbrowser, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STUDIO = os.path.join(HERE, 'studio')
VIDEOS = os.path.join(ROOT, 'videos')
WORK = os.path.join(ROOT, 'work', 'studio')
USER_FONTS = os.path.join(WORK, '_fonts')
CUSTOM_FONTS = os.path.join(ROOT, 'assets', 'fonts', 'eigene')
LIBRARY = os.path.join(WORK, '_library.json')
FONT_DIRS = [os.path.join(ROOT, 'assets', 'fonts'), os.path.join(os.path.expanduser('~'), '.claude', 'skills', 'effects', 'fonts'), USER_FONTS]
SKILL_PY = os.path.join(os.path.expanduser('~'), '.claude', 'skills', 'effects', '.venv', 'Scripts' if os.name == 'nt' else 'bin', 'python.exe' if os.name == 'nt' else 'python')
VIDEO_EXT = ('.mp4', '.mov', '.m4v', '.mkv', '.webm', '.avi')
ENV = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
CATALOG = json.load(open(os.path.join(STUDIO, 'catalog.json'), encoding='utf-8'))
CAT = {e['id']: e for e in CATALOG['effects']}

FONT_LABELS = {
    'anton-regular': ('Anton', 'Headline, schmal & fett'), 'cormorantgaramond': ('Cormorant Garamond', 'Serif, elegant'),
    'cormorantgaramond-italic': ('Cormorant Garamond Kursiv', 'Akzent'), 'inter': ('Inter', 'Sans, neutral'),
    'montserrat': ('Montserrat', 'Sans, geometrisch'), 'pinyonscript-regular': ('Pinyon Script', 'Schreibschrift'),
    'playfairdisplay': ('Playfair Display', 'Didone-Serif'), 'playfairdisplay-italic': ('Playfair Display Kursiv', 'Didone kursiv'),
    'archivoblack-regular': ('Archivo Black', 'Wuchtige Sans'), 'instrumentserif-italic': ('Instrument Serif Kursiv', 'Serif kursiv'),
    'permanentmarker-regular': ('Permanent Marker', 'Marker-Handschrift'), 'spacemono-bold': ('Space Mono Bold', 'Monospace'),
}

JOBS, JOB_LOCK = {}, threading.Lock()
STARTED = time.time()
CODE_FILES = [os.path.join(HERE, n) for n in ('studio_server.py', 'studio_fx.py', 'studio_post.py', 'fx_brand.py', 'cut_simple.py')] + [os.path.join(STUDIO, 'catalog.json')]


def code_changed_since_start():
    return max((os.path.getmtime(f) for f in CODE_FILES if os.path.exists(f)), default=0) > STARTED + 1
RENDER_LOCK, STILL_LOCK, PREP_LOCK, CLIP_LOCK = threading.Lock(), threading.Lock(), threading.Lock(), threading.Lock()
PROBE_CACHE = {}


# ------------------------------------------------------------------ Helfer
def slug(s):
    return re.sub(r'[^a-z0-9]+', '_', s.lower()).strip('_')[:40] or 'video'


def pid_for(path):
    """Projekt-ID: Dateiname; liegt die Datei nicht im Ordner videos/, kommt ein Kuerzel des Pfads dazu (z. B. mehrere 'cut.mp4')."""
    stem = slug(os.path.splitext(os.path.basename(path))[0])
    if os.path.normcase(os.path.dirname(os.path.abspath(path))) == os.path.normcase(os.path.abspath(VIDEOS)):
        return stem
    return stem + '_' + hashlib.md5(os.path.normcase(os.path.abspath(path)).encode('utf-8')).hexdigest()[:6]


def ffprobe(path):
    st = os.stat(path)
    key = (path, st.st_mtime, st.st_size)
    if key in PROBE_CACHE:
        return PROBE_CACHE[key]
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,codec_name:format=duration',
                        '-of', 'json', path], capture_output=True, text=True)
    j = json.loads(r.stdout)
    s = j['streams'][0]
    n, d = s['r_frame_rate'].split('/')
    info = dict(w=int(s['width']), h=int(s['height']), fps=round(float(n) / float(d), 3), duration=float(j['format']['duration']), codec=s.get('codec_name', ''))
    PROBE_CACHE[key] = info
    return info


def pdir(pid):
    return os.path.join(WORK, pid)


def load_project(pid):
    return json.load(open(os.path.join(pdir(pid), 'project.json'), encoding='utf-8'))


def save_project(pid, proj):
    p = os.path.join(pdir(pid), 'project.json')
    tmp = p + '.tmp'
    json.dump(proj, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


SYSTEM_FONT_DIRS = [d for d in [
    os.path.join(os.environ.get('WINDIR', ''), 'Fonts') if os.environ.get('WINDIR') else '',
    os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Windows', 'Fonts') if os.environ.get('LOCALAPPDATA') else '',
    '/Library/Fonts', '/System/Library/Fonts', os.path.expanduser('~/Library/Fonts')] if d]
SKIP_FONT = re.compile(r'(?i)(wingdings|webdings|symbol|marlett|mdl2|fluent icons|segoeicons|holomdl|bookshelf|extra|reference specialty|emoji|ocr|barcode)')
_FONTS = None
REGULAR_STYLES = ('regular', 'book', 'roman', 'normal', 'medium')


def fonts(refresh=False):
    """Alle waehlbaren Schriften: Studio (assets, Skill), hinzugefuegte und die auf diesem Rechner installierten (src=system)."""
    global _FONTS
    if _FONTS is not None and not refresh:
        return _FONTS
    from PIL import ImageFont
    out, seen = [], set()
    dirs = [(d, 'studio' if i < 2 else 'user') for i, d in enumerate(FONT_DIRS)] + [(d, 'system') for d in SYSTEM_FONT_DIRS]
    for d, src in dirs:
        rec = src != 'system'
        pat = os.path.join(d, '**', '*') if rec else os.path.join(d, '*')
        for p in sorted(glob.glob(pat + '.ttf', recursive=rec) + glob.glob(pat + '.otf', recursive=rec)):
            fid = os.path.splitext(os.path.basename(p))[0].lower()
            if fid in seen:
                continue
            fam, style = '', ''
            try:
                fam, style = ImageFont.truetype(p, 12).getname()
            except Exception:
                if src == 'system':
                    continue
            if src == 'system' and SKIP_FONT.search(fam or fid):
                continue
            seen.add(fid)
            if fid in FONT_LABELS:
                label, note = FONT_LABELS[fid]
            else:
                stem = os.path.splitext(os.path.basename(p))[0]
                label = fam if (fam and (style or '').lower() in REGULAR_STYLES + ('',)) else (f'{fam} {style}'.strip() if fam else stem)
                note = ''
            if src == 'studio' and os.path.normpath(p).startswith(os.path.normpath(CUSTOM_FONTS)):
                src_ = 'custom'
            else:
                src_ = src
            out.append(dict(id=fid, label=label, note=note, family=fam or label, style=style or '', file=os.path.basename(p), path=p, src=src_))
    _FONTS = out
    return out


def font_path(fid):
    for f in fonts():
        if f['id'] == fid:
            return f['path']
    return None


def font_file(name):
    for f in fonts():
        if f['file'] == name:
            return f['path']
    return None


def install_fonts(name, data):
    """Legt Schriften dauerhaft als Standard ab (assets/fonts/eigene). Nimmt .zip (alle .ttf/.otf darin), .ttf oder .otf."""
    import zipfile, io
    from PIL import ImageFont
    os.makedirs(CUSTOM_FONTS, exist_ok=True)
    added = []

    def put(fname, blob):
        fn = re.sub(r'[^\w.\[\]-]', '_', os.path.basename(fname))
        dst = os.path.join(CUSTOM_FONTS, fn)
        n = 1
        while os.path.exists(dst) and open(dst, 'rb').read() != blob:   # gleicher Name, anderer Inhalt
            stem, ext = os.path.splitext(fn)
            dst = os.path.join(CUSTOM_FONTS, f'{stem}_{n}{ext}')
            n += 1
        open(dst, 'wb').write(blob)
        try:
            ImageFont.truetype(dst, 20)
        except Exception:
            os.remove(dst)
            return
        added.append(os.path.basename(dst))

    if name.lower().endswith('.zip'):
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ValueError('Das ZIP lässt sich nicht öffnen')
        total = 0
        for info in z.infolist():
            n = info.filename
            if info.is_dir() or '__MACOSX' in n or os.path.basename(n).startswith('.'):
                continue
            total += info.file_size
            if total > 400_000_000:
                raise ValueError('ZIP ist zu gross (max. 400 MB entpackt)')
            low = n.lower()
            if low.endswith(('.ttf', '.otf')):
                put(n, z.read(info))
            elif re.search(r'(ofl|licen[sc]e|copying)[^/]*\.txt$', low):   # Lizenztexte mitnehmen
                lic = os.path.join(CUSTOM_FONTS, re.sub(r'[^\w.-]', '_', os.path.splitext(name)[0]) + '_' + re.sub(r'[^\w.-]', '_', os.path.basename(n)))
                open(lic, 'wb').write(z.read(info))
    else:
        put(name, data)
    if not added:
        raise ValueError('In dieser Datei wurde keine lesbare Schrift (.ttf/.otf) gefunden')
    fonts(refresh=True)
    return added


def google_font(family):
    """Laedt eine Schrift aus dem oeffentlichen Google-Fonts-Repository (github.com/google/fonts). Gibt (neue Dateien) zurueck."""
    import urllib.request, urllib.error
    d = re.sub(r'[^a-z0-9]', '', family.lower())
    if not d:
        raise RuntimeError('Schriftname fehlt')
    files = None
    for lic in ('ofl', 'apache', 'ufl'):
        try:
            req = urllib.request.Request(f'https://api.github.com/repos/google/fonts/contents/{lic}/{d}', headers={'User-Agent': 'cutter-studio', 'Accept': 'application/vnd.github+json'})
            with urllib.request.urlopen(req, timeout=15) as r:
                files = json.loads(r.read().decode('utf-8'))
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise RuntimeError(f'Google Fonts nicht erreichbar (Code {e.code})')
        except Exception as e:
            raise RuntimeError('Keine Verbindung zu Google Fonts. Bitte Internet pruefen oder die Datei selbst hochladen.')
    if not files:
        raise RuntimeError(f'„{family}“ gibt es nicht bei Google Fonts (vermutlich eine Bezahlschrift). Bitte die Datei (.ttf/.otf) hochladen.')
    ttf = [f for f in files if f.get('type') == 'file' and f['name'].lower().endswith('.ttf')]
    if not ttf:
        raise RuntimeError('Keine Schriftdateien gefunden')
    os.makedirs(USER_FONTS, exist_ok=True)
    added, total = [], 0
    for f in ttf[:16]:
        total += f.get('size', 0)
        if total > 40_000_000:
            break
        fn = re.sub(r'[^\w.-]', '_', f['name'])
        dst = os.path.join(USER_FONTS, fn)
        if not os.path.exists(dst):
            req = urllib.request.Request(f['download_url'], headers={'User-Agent': 'cutter-studio'})
            with urllib.request.urlopen(req, timeout=60) as r, open(dst, 'wb') as out:
                shutil.copyfileobj(r, out)
        added.append(os.path.splitext(fn)[0].lower())
    fonts(refresh=True)
    return added


def default_project(path, info):
    return dict(
        video=path, w=info['w'], h=info['h'], fps=info['fps'], duration=info['duration'],
        cuts=[], effects=[], zooms=[], titles=[],
        captions=dict(on=True, y=0.74, size=0.062, style='box', per_page=3, upper=False, keys='', font='head'),
        theme=dict(preset='personal-brand',
                   colors=dict(primary='#6A1F2B', dark='#1A1A1A', accent='#D9CFC4', light='#F6F3EE', taupe='#8B7E72', sage='#B7BCAE'),
                   fonts=dict(head='playfairdisplay', accent='playfairdisplay-italic', body='montserrat'), brand=True),
        export=dict(width=1080, fps=30))


# ------------------------------------------------------------------ Jobs
def new_job(kind, pid):
    jid = f'{kind}-{int(time.time() * 1000) % 10**10}'
    job = dict(id=jid, kind=kind, pid=pid, status='queued', progress=0.0, stage='Warte ...', log=[], result=None, proc=None, cancel=False)
    with JOB_LOCK:
        JOBS[jid] = job
    return job


def job_public(j):
    return {k: v for k, v in j.items() if k not in ('proc', 'cancel')}


def kill_tree(proc):
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
        else:
            proc.kill()
    except Exception:
        pass


class Cancelled(Exception):
    pass


def run_cmd(job, cmd, stage, lo, hi, total_s=None):
    """Startet einen Prozess, liest die Ausgabe und mappt den Fortschritt auf [lo, hi]."""
    if job['cancel']:
        raise Cancelled()
    job['stage'] = stage
    job['progress'] = lo
    job['log'].append('> ' + ' '.join(os.path.basename(c) if os.path.isabs(c) and i < 2 else c for i, c in enumerate(cmd))[:240])
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ENV, text=True, encoding='utf-8', errors='replace', cwd=ROOT)
    job['proc'] = p
    pat1, pat2, pat3, pat4 = re.compile(r'\[\w+\] (\d+)/(\d+)'), re.compile(r'([\d.]+)s / ([\d.]+)s'), re.compile(r'out_time_(?:ms|us)=(\d+)'), re.compile(r'\[stt\] (\d+)%')
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        if not line:
            continue
        frac = None
        if m := pat1.search(line):
            frac = int(m.group(1)) / max(1, int(m.group(2)))
        elif m := pat2.search(line):
            frac = float(m.group(1)) / max(0.1, float(m.group(2)))
        elif m := pat3.search(line):
            if total_s:
                frac = int(m.group(1)) / 1e6 / total_s
        elif m := pat4.search(line):
            frac = int(m.group(1)) / 100.0
        if frac is not None:
            job['progress'] = lo + (hi - lo) * max(0.0, min(1.0, frac))
        elif not line.startswith(('out_time', 'bitrate', 'total_size', 'speed', 'progress', 'frame=', 'fps=', 'stream_', 'dup_', 'drop_')):
            tail.append(line)
            if 'WARNING' not in line and 'INFO:' not in line and not line.startswith('W0000'):
                job['log'].append(line[:300])
                del job['log'][:-60]
    p.wait()
    job['proc'] = None
    if job['cancel']:
        raise Cancelled()
    if p.returncode != 0:
        raise RuntimeError(f'{stage} fehlgeschlagen (Code {p.returncode}): ' + ' | '.join(tail[-4:]))
    job['progress'] = hi


def start_job(job, fn, lock):
    def run():
        with lock:
            if job['cancel']:
                job['status'] = 'cancelled'
                return
            job['status'] = 'running'
            try:
                job['result'] = fn(job)
                job['status'] = 'done'
                job['progress'] = 1.0
            except Cancelled:
                job['status'] = 'cancelled'
            except Exception as e:  # noqa
                job['status'] = 'error'
                job['stage'] = str(e)
                job['log'].append('FEHLER: ' + str(e))
    threading.Thread(target=run, daemon=True).start()


# ------------------------------------------------------------------ Vorbereitung: Proxy + Wellenform
def prep(job):
    pid = job['pid']
    proj = load_project(pid)
    d = pdir(pid)
    src = proj['video']
    info = ffprobe(src)
    proxy = os.path.join(d, 'proxy.mp4')
    if not os.path.exists(proxy):
        tmp = os.path.join(d, 'proxy_tmp.mp4')
        vf = "scale='if(gte(iw,ih),-2,720)':'if(gte(iw,ih),720,-2)',fps=30"
        run_cmd(job, ['ffmpeg', '-y', '-v', 'error', '-nostats', '-progress', 'pipe:1', '-i', src, '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
                      '-g', '10', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', tmp], 'Vorschau-Video erzeugen', 0.0, 0.85, info['duration'])
        os.replace(tmp, proxy)
    if not os.path.exists(os.path.join(d, 'wave.json')):
        job['stage'] = 'Wellenform berechnen'
        job['progress'] = 0.88
        import numpy as np
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-vn', '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True).stdout
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        step = 80  # 10 ms
        n = len(a) // step
        a = a[:n * step].reshape(n, step) if n else np.zeros((0, step), np.float32)
        peak = np.abs(a).max(axis=1) if n else np.zeros(0)
        rms = np.sqrt((a ** 2).mean(axis=1)) if n else np.zeros(0)
        db = 20 * np.log10(np.maximum(rms, 1e-5))
        json.dump(dict(rate=100, peak=[int(min(255, v * 255 * 1.0)) for v in peak], db=[int(max(0, min(180, (x + 90) * 2))) for x in db]),
                  open(os.path.join(d, 'wave.json'), 'w'))
    return dict(ok=True)


# ------------------------------------------------------------------ Zeit-Mapping
def keep_from_cuts(duration, cuts):
    """Gibt die behaltenen Stuecke [(s, e)] zurueck (Quellsekunden)."""
    cs = sorted((max(0.0, c['s']), min(duration, c['e'])) for c in cuts if c['e'] - c['s'] > 0.01)
    keep, t = [], 0.0
    for s, e in cs:
        if s > t + 0.02:
            keep.append((t, s))
        t = max(t, e)
    if duration > t + 0.02:
        keep.append((t, duration))
    return keep


def make_mapper(keep):
    def f(t):
        acc = 0.0
        for s, e in keep:
            if t < s:
                return acc
            if t <= e:
                return acc + (t - s)
            acc += e - s
        return acc
    return f


def kept(t, keep):
    return any(s <= t <= e for s, e in keep)


# ------------------------------------------------------------------ Plaene bauen
def theme_files(pid, proj, d):
    th = proj['theme']
    fo = {k: font_path(v) or '' for k, v in th.get('fonts', {}).items()}
    theme = dict(brand=th.get('brand', True), colors=th['colors'], fonts=fo)
    p = os.path.join(d, 'theme.json')
    json.dump(theme, open(p, 'w', encoding='utf-8'))
    return theme, p


def build_fx_plan(proj, mp, theme, d, shift=None, limit=None):
    """Effekt-Plan in Ausgabezeit. mp = Zeit-Mapper. limit = (t0, t1) schneidet auf ein Fenster (Standbild)."""
    plan, skipped = [], []
    for e in sorted(proj['effects'], key=lambda x: x['start']):
        spec = CAT.get(e['fx'])
        if not spec:
            continue
        a, b = mp(e['start']), mp(e['end'])
        if b - a < 0.3:
            skipped.append(spec['label'])
            continue
        item = dict(fx=e['fx'], start=round(a, 3), end=round(b, 3))
        for p in spec['params']:
            v = (e.get('opts') or {}).get(p['key'], '')
            if v in ('', None):
                if p['key'] == 'color' and e['fx'] == 'backdrop-word':
                    item['color'] = theme['colors']['primary']
                continue
            if p['type'] == 'times':
                ts = [float(x) for x in str(v).replace(',', '.').split('|') if x.strip()]
                if not ts:
                    continue
                m = [mp(t) for t in ts]
                v = '|'.join(f'{x:.3f}' for x in m)
            elif p['type'] == 'images':
                v = str(v)
            elif p['type'] == 'number':
                v = float(v)
            item[p['key']] = v
        for k in ('dx', 'dy'):   # Position verschieben (Anteil der Bildbreite/-hoehe)
            try:
                v = float((e.get('opts') or {}).get(k, 0) or 0)
            except (TypeError, ValueError):
                v = 0.0
            if abs(v) > 1e-4:
                item[k] = round(max(-0.6, min(0.6, v)), 4)
        plan.append(item)
    return plan, skipped


def build_post_plan(proj, mp, keep, words, theme):
    zooms, titles = [], []
    for z in proj.get('zooms', []):
        a, b = mp(z['start']), mp(z['end'])
        if b - a > 0.3:
            zooms.append(dict(t0=a, t1=b, zoom=float(z.get('zoom', 1.08)), fx=float(z.get('fx', 0.5)), fy=float(z.get('fy', 0.38))))
    for t in proj.get('titles', []):
        a, b = mp(t['start']), mp(t['end'])
        if b - a > 0.3 and t.get('text'):
            titles.append(dict(t0=a, t1=b, **{k: v for k, v in t.items() if k not in ('id', 'start', 'end')}))
    cap = dict(proj.get('captions', {}))
    cap['keys'] = [k.strip() for k in str(cap.get('keys', '')).split(',') if k.strip()]
    cap['words'] = [dict(w=w['w'], s=mp(w['s']), e=mp(w['e'])) for w in words if kept((w['s'] + w['e']) / 2, keep)]
    return dict(theme=dict(colors=theme['colors'], fonts=theme['fonts']), zooms=zooms, titles=titles, captions=cap)


def load_words(pid):
    p = os.path.join(pdir(pid), 'words.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else []


# ------------------------------------------------------------------ Rendern
def render(job, mode, width, fps):
    pid = job['pid']
    proj = load_project(pid)
    d = pdir(pid)
    rd = os.path.join(d, 'renders')
    os.makedirs(rd, exist_ok=True)
    py = sys.executable
    info = ffprobe(proj['video'])
    dur = info['duration']
    preview = mode == 'preview'
    src = os.path.join(d, 'proxy.mp4') if preview else proj['video']
    if not os.path.exists(src):
        raise RuntimeError('Vorschau-Video fehlt noch, bitte kurz warten.')
    keep = keep_from_cuts(dur, proj['cuts'])
    if not keep:
        raise RuntimeError('Es bleibt nichts uebrig: alles ist herausgeschnitten.')
    short_src = min(info['w'], info['h'])
    short = 0 if preview else min(int(width), short_src)
    stem = slug(os.path.splitext(os.path.basename(proj['video']))[0])
    tag = {'preview': 'vorschau', 'cut': 'schnitt', 'final': 'final'}[mode]
    cut_out = os.path.join(rd, f'{stem}_cut_{tag}.mp4')
    cmd = [py, os.path.join(HERE, 'cut_simple.py'), src, cut_out, '--start', f'{keep[0][0]:.4f}', '--end', f'{keep[-1][1]:.4f}',
           '--crf', '22' if preview else '14', '--preset', 'veryfast' if preview else 'medium', '--fps', str(fps if not preview else 30)]
    if short:
        cmd += ['--short', str(short)]
    for (s0, e0), (s1, e1) in zip(keep, keep[1:]):
        cmd += ['--cut', f'{e0:.4f}-{s1:.4f}']
    has_fx, has_zoom = bool(proj['effects']), bool(proj.get('zooms'))
    has_text = bool(proj.get('titles')) or (proj['captions'].get('on') and bool(load_words(pid)))
    if mode == 'cut':   # "Nur Schnitt": keine Effekte, Zooms, Titel, Untertitel
        has_fx = has_zoom = has_text = False
    stages = 1 + has_zoom + has_fx + has_text
    span = 1.0 / stages
    idx = 0
    run_cmd(job, cmd, 'Schnitt', 0.0, span, None)
    idx += 1
    kmap = json.load(open(cut_out + '.map.json'))
    keep2 = [tuple(x) for x in kmap]
    mp = make_mapper(keep2)
    theme, theme_p = theme_files(pid, proj, d)
    words = load_words(pid)
    post = build_post_plan(proj, mp, keep2, words, theme)
    post_p = os.path.join(d, 'post_plan.json')
    json.dump(post, open(post_p, 'w', encoding='utf-8'), ensure_ascii=False)
    cur = cut_out
    crf, preset = ('20', 'veryfast') if preview else ('16', 'medium')
    skipped = []
    if has_zoom:
        out = os.path.join(rd, f'{stem}_zoom_{tag}.mp4')
        run_cmd(job, [py, os.path.join(HERE, 'studio_post.py'), 'zoom', cur, out, post_p, '--crf', crf, '--preset', preset], 'Zoom', idx * span, (idx + 1) * span)
        cur = out; idx += 1
    if has_fx:
        plan, skipped = build_fx_plan(proj, mp, theme, d)
        plan_p = os.path.join(d, 'fx_plan.json')
        json.dump(dict(effects=plan), open(plan_p, 'w', encoding='utf-8'), ensure_ascii=False)
        out = os.path.join(rd, f'{stem}_fx_{tag}.mp4')
        w_fx = 720 if preview else (short or short_src)
        if plan:
            run_cmd(job, [SKILL_PY, os.path.join(HERE, 'studio_fx.py'), '--theme', theme_p, '--plan', plan_p, cur, out, '--width', str(w_fx)], 'Effekte', idx * span, (idx + 1) * span)
            cur = out
        idx += 1
    if has_text:
        out = os.path.join(rd, f'{stem}_{tag}.mp4')
        run_cmd(job, [py, os.path.join(HERE, 'studio_post.py'), 'text', cur, out, post_p, '--crf', crf, '--preset', preset], 'Titel & Untertitel', idx * span, (idx + 1) * span)
        cur = out
    final = os.path.join(rd, f'{stem}_{tag}.mp4')
    if cur != final:
        shutil.copyfile(cur, final)
    out_dur = sum(e - s for s, e in keep2)
    return dict(url=f'/media/{pid}/renders/{os.path.basename(final)}', file=final, duration=out_dur, skipped=skipped, mode=mode)


def render_still(job, t):
    """Echt-Vorschau: kurzer Ausschnitt um t aus dem Proxy -> Zoom -> Effekte (Standbild) -> Titel/Untertitel."""
    pid = job['pid']
    proj = load_project(pid)
    d = pdir(pid)
    sd = os.path.join(d, 'still')
    os.makedirs(sd, exist_ok=True)
    py = sys.executable
    proxy = os.path.join(d, 'proxy.mp4')
    t0 = max(0.0, t - 4.0)
    loc = t - t0
    clip = os.path.join(sd, 'clip.mp4')
    run_cmd(job, ['ffmpeg', '-y', '-v', 'error', '-ss', f'{t0:.3f}', '-t', '5.5', '-i', proxy, '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20', '-c:a', 'aac', clip], 'Ausschnitt', 0.0, 0.1)
    mp = lambda x: x - t0  # noqa  (Standbild ignoriert Schnitte)
    theme, theme_p = theme_files(pid, proj, d)
    words = load_words(pid)
    post = build_post_plan(proj, mp, [(0, 1e9)], words, theme)
    for z in post['zooms']:
        z['t0'], z['t1'] = z['t0'], z['t1']
    post_p = os.path.join(sd, 'post_plan.json')
    json.dump(post, open(post_p, 'w', encoding='utf-8'), ensure_ascii=False)
    cur = clip
    if post['zooms']:
        out = os.path.join(sd, 'clip_zoom.mp4')
        run_cmd(job, [py, os.path.join(HERE, 'studio_post.py'), 'zoom', cur, out, post_p, '--crf', '20', '--preset', 'ultrafast'], 'Zoom', 0.1, 0.3)
        cur = out
    png = os.path.join(sd, 'frame.png')
    plan, skipped = build_fx_plan(proj, mp, theme, d)
    plan = [p for p in plan if p['end'] > loc - 0.5 and p['start'] < loc + 0.5]
    if plan:
        plan_p = os.path.join(sd, 'fx_plan.json')
        json.dump(dict(effects=plan), open(plan_p, 'w', encoding='utf-8'), ensure_ascii=False)
        run_cmd(job, [SKILL_PY, os.path.join(HERE, 'studio_fx.py'), '--theme', theme_p, '--plan', plan_p, cur, png, '--still', f'{loc:.3f}', '--width', '720'], 'Effekte', 0.3, 0.85)
    else:
        run_cmd(job, ['ffmpeg', '-y', '-v', 'error', '-ss', f'{loc:.3f}', '-i', cur, '-frames:v', '1', png], 'Bild', 0.3, 0.85)
    if post['titles'] or (post['captions'].get('on') and post['captions']['words']):
        out = os.path.join(sd, 'frame_t.png')
        run_cmd(job, [py, os.path.join(HERE, 'studio_post.py'), 'text', png, out, post_p, '--at', f'{loc:.3f}'], 'Titel & Untertitel', 0.85, 1.0)
        png = out
    final = os.path.join(sd, f'still_{int(time.time())}.png')
    shutil.copyfile(png, final)
    for old in glob.glob(os.path.join(sd, 'still_*.png')):
        if old != final and time.time() - os.path.getmtime(old) > 120:
            os.remove(old)
    return dict(url=f'/media/{pid}/still/{os.path.basename(final)}', t=t)


def render_clip(job, eid):
    """Echte Vorschau EINES Effekts: kurzer Ausschnitt (Effektfenster +/- 0,6 s) aus dem Vorschau-Video mit genau diesem Effekt."""
    pid = job['pid']
    proj = load_project(pid)
    d = pdir(pid)
    e = next((x for x in proj['effects'] if x['id'] == eid), None)
    if not e:
        raise RuntimeError('Effekt nicht gefunden')
    proxy = os.path.join(d, 'proxy.mp4')
    if not os.path.exists(proxy):
        raise RuntimeError('Vorschau-Video fehlt noch, bitte kurz warten.')
    dur = ffprobe(proj['video'])['duration']
    t0 = max(0.0, e['start'] - 0.6)
    t1 = min(dur, e['end'] + 0.6)
    cd = os.path.join(d, 'clips')
    os.makedirs(cd, exist_ok=True)
    clip = os.path.join(cd, f'{eid}_src.mp4')
    run_cmd(job, ['ffmpeg', '-y', '-v', 'error', '-ss', f'{t0:.3f}', '-t', f'{t1 - t0:.3f}', '-i', proxy, '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20', '-c:a', 'aac', clip],
            'Ausschnitt', 0.0, 0.08)
    theme, theme_p = theme_files(pid, proj, d)
    plan, _ = build_fx_plan(dict(proj, effects=[e]), lambda x: x - t0, theme, d)
    if not plan:
        raise RuntimeError('Der Effekt ist zu kurz fuer eine Vorschau.')
    plan_p = os.path.join(cd, f'{eid}_plan.json')
    json.dump(dict(effects=plan), open(plan_p, 'w', encoding='utf-8'), ensure_ascii=False)
    out = os.path.join(cd, f'{eid}_{int(time.time())}.mp4')
    run_cmd(job, [SKILL_PY, os.path.join(HERE, 'studio_fx.py'), '--theme', theme_p, '--plan', plan_p, clip, out, '--width', '540'], 'Effekt wird gerechnet', 0.08, 1.0)
    for old in glob.glob(os.path.join(cd, f'{eid}_*.mp4')):
        if old not in (out, clip):
            try: os.remove(old)
            except OSError: pass
    return dict(url=f'/media/{pid}/clips/{os.path.basename(out)}', duration=t1 - t0, effect_start=e['start'] - t0, effect_end=e['end'] - t0)


def transcribe(job, model):
    pid = job['pid']
    proj = load_project(pid)
    d = pdir(pid)
    run_cmd(job, [sys.executable, os.path.join(HERE, 'studio_transcribe.py'), proj['video'], os.path.join(d, 'words.json'), '--model', model], 'Transkription (' + model + ')', 0.0, 1.0)
    return dict(words=len(load_words(pid)))



# ------------------------------------------------------------------ Updates (nur wenn scripts/studio/update.json existiert)
UPDATE_CFG = os.path.join(STUDIO, 'update.json')
_UPD = dict(t=0.0, data=None)


def git(*args, timeout=30):
    env = dict(ENV, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never')   # nie nach einem Login fragen, im Zweifel still scheitern
    r = subprocess.run(['git', '-C', ROOT, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, env=env)
    return r.returncode, (r.stdout or '').strip(), (r.stderr or '').strip()


def update_cfg():
    if not os.path.exists(UPDATE_CFG) or not shutil.which('git') or not os.path.isdir(os.path.join(ROOT, '.git')):
        return None
    try:
        return json.load(open(UPDATE_CFG, encoding='utf-8'))
    except Exception:
        return None


def update_info(force=False):
    cfg = update_cfg()
    if not cfg or not cfg.get('enabled', True):
        return dict(enabled=False, zip=zip_mode(), version=read_version())
    if not force and _UPD['data'] and time.time() - _UPD['t'] < 600:
        return _UPD['data']
    remote, branch = cfg.get('remote', 'origin'), cfg.get('branch', 'main')
    info = dict(enabled=True, zip=False, version=read_version(), behind=0, subjects=[], dirty=False, error=None, branch=branch, auto=bool(cfg.get('auto')))
    try:
        rc, out, err = git('fetch', '--quiet', remote, branch, timeout=25)
        if rc != 0:
            info['error'] = 'Keine Verbindung zu GitHub oder kein Zugriff'
        else:
            rc, n, _ = git('rev-list', '--count', f'HEAD..{remote}/{branch}')
            info['behind'] = int(n or 0) if rc == 0 else 0
            if info['behind']:
                _, lg, _ = git('log', '--format=%s', '-n', '8', f'HEAD..{remote}/{branch}')
                info['subjects'] = lg.splitlines()
            _, st, _ = git('status', '--porcelain', '--untracked-files=no')
            info['dirty'] = bool(st)
    except Exception as e:  # noqa
        info['error'] = str(e)[:160]
    _UPD.update(t=time.time(), data=info)
    return info


def _req_hash():
    p = os.path.join(ROOT, 'requirements.txt')
    return hashlib.md5(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else ''


def apply_update(job=None):
    """git pull --ff-only (nie ueberschreiben), danach Pakete nur wenn sich requirements.txt geaendert hat."""
    cfg = update_cfg() or {}
    remote, branch = cfg.get('remote', 'origin'), cfg.get('branch', 'main')
    _, st, _ = git('status', '--porcelain', '--untracked-files=no')
    if st:
        raise RuntimeError('Im Ordner wurden Dateien veraendert. Das Update wird nicht automatisch eingespielt, damit nichts verloren geht.')
    before = _req_hash()
    if job:
        job['stage'] = 'Neue Version holen'; job['progress'] = 0.15
    rc, out, err = git('pull', '--ff-only', remote, branch, timeout=180)
    if rc != 0:
        raise RuntimeError('Update nicht moeglich: ' + (err or out)[:200])
    if _req_hash() != before:
        req = os.path.join(ROOT, 'requirements.txt')
        if job:
            run_cmd(job, [sys.executable, '-m', 'pip', 'install', '-q', '-r', req], 'Pakete aktualisieren', 0.4, 0.95)
        else:
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-r', req], timeout=900)
    _UPD.update(t=0.0, data=None)
    return dict(ok=True)


# ------------------------------------------------------------------ Update aus einer ZIP-Datei (Ordner ohne git)
VERSION_FILE = os.path.join(STUDIO, 'version.txt')
UPD_ZIP = os.path.join(WORK, '_update', 'neu.zip')
ZIP_TOP_OK = ('scripts', 'assets', 'skills', 'agent', 'docs', 'extras')                                  # nur diese Ordner (plus Dateien im Hauptordner)
ZIP_PROTECT = {'.env', '.git', '.venv', '.venv312', 'venv', 'brand', 'work', 'videos', '.claude'}      # gehoert der Person, wird nie angefasst


def read_version():
    try:
        return open(VERSION_FILE, encoding='utf-8').read().strip() or 'unbekannt'
    except Exception:
        return 'unbekannt'


def ver_key(v):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})(?:\.(\d+))?', v or '')
    return tuple(int(x or 0) for x in m.groups()) if m else None


def zip_mode():
    """Updates per ZIP gibt es nur dort, wo update.json liegt und kein git-Ordner ist."""
    return os.path.exists(UPDATE_CFG) and not os.path.isdir(os.path.join(ROOT, '.git'))


def zip_target(rel):
    """Zielpfad fuer einen Eintrag der ZIP-Datei, None = ueberspringen. Unsichere Pfade brechen alles ab."""
    rel = rel.replace('\\', '/')
    parts = [p for p in rel.split('/') if p]
    if not parts or rel.startswith('/') or re.match(r'^[A-Za-z]:', rel) or '..' in parts:
        raise RuntimeError('Unsicherer Pfad in der ZIP-Datei: ' + rel)
    top = parts[0]
    if top.lower() in ZIP_PROTECT or (len(parts) == 1 and top.lower().startswith('.env') and top != '.env.example'):
        return None
    if '__pycache__' in parts or rel.lower().startswith('assets/fonts/eigene/'):
        return None
    if len(parts) > 1 and top not in ZIP_TOP_OK:
        return None
    dest = os.path.normpath(os.path.join(ROOT, *parts))
    if os.path.commonpath([dest, os.path.normpath(ROOT)]) != os.path.normpath(ROOT):
        raise RuntimeError('Unsicherer Pfad in der ZIP-Datei: ' + rel)
    return dest


def zip_inspect(fp):
    import zipfile
    if not zipfile.is_zipfile(fp):
        raise RuntimeError('Das ist keine ZIP-Datei.')
    with zipfile.ZipFile(fp) as zf:
        names = [n.replace('\\', '/') for n in zf.namelist()]
        hit = [n for n in names if n.endswith('scripts/studio_server.py') and n.count('/') <= 2]
        if not hit:
            raise RuntimeError('Das ist nicht die ZIP-Datei vom Cutter (scripts/studio_server.py fehlt). Bitte die richtige ZIP-Datei waehlen.')
        prefix = hit[0][:-len('scripts/studio_server.py')]
        newv = 'unbekannt'
        for n in zf.namelist():
            if n.replace('\\', '/') == prefix + 'scripts/studio/version.txt':
                newv = zf.read(n).decode('utf-8', 'replace').strip() or 'unbekannt'
        count = sum(1 for n in names if n.startswith(prefix) and not n.endswith('/'))
    cur = read_version()
    a, b = ver_key(newv), ver_key(cur)
    return dict(ok=True, new_version=newv, current_version=cur, newer=bool(a and (not b or a > b)), prefix=prefix, files=count)


def apply_zip(job=None):
    """Spielt die geprueft abgelegte ZIP-Datei ein: nur bekannte Ordner, nie .env/brand/work/videos/Python-Umgebung."""
    import zipfile
    info = zip_inspect(UPD_ZIP)
    prefix = info['prefix']
    before = _req_hash()
    changed, skills = 0, False
    with zipfile.ZipFile(UPD_ZIP) as zf:
        plan = []
        for i in zf.infolist():
            n = i.filename.replace('\\', '/')
            if n.startswith(prefix) and not n.endswith('/'):
                dest = zip_target(n[len(prefix):])      # prueft zuerst ALLES, bevor etwas geschrieben wird
                if dest:
                    plan.append((i, dest, n[len(prefix):]))
        if job:
            job['stage'] = 'Dateien einspielen'
        for k, (i, dest, rel) in enumerate(plan):
            data = zf.read(i)
            if os.path.exists(dest) and open(dest, 'rb').read() == data:
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            tmp = dest + '.neu'
            with open(tmp, 'wb') as f:
                f.write(data)
            os.replace(tmp, dest)
            changed += 1
            if rel.split('/')[0] in ('skills', 'agent'):
                skills = True
            if job and k % 20 == 0:
                job['progress'] = 0.1 + 0.6 * k / max(1, len(plan))
    if _req_hash() != before:
        req = os.path.join(ROOT, 'requirements.txt')
        if job:
            run_cmd(job, [sys.executable, '-m', 'pip', 'install', '-q', '-r', req], 'Pakete aktualisieren', 0.7, 0.95)
        else:
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-r', req], timeout=900)
    try:
        os.remove(UPD_ZIP)
    except OSError:
        pass
    return dict(ok=True, changed=changed, version=info['new_version'], skills=skills)


def restart_self(quiet=False):
    """Startet das Studio mit denselben Argumenten neu (ohne neuen Browser-Tab) und beendet den alten Prozess."""
    if os.environ.get('STUDIO_WRAPPER'):      # gestartet ueber die Start-Datei: sie startet bei Code 75 (ohne Browser) / 76 (mit Browser) selbst neu
        os._exit(75 if quiet else 76)
    args = [sys.executable] + sys.argv
    if quiet and '--no-browser' not in args:
        args.append('--no-browser')
    env = dict(os.environ, STUDIO_UPDATED='1')
    subprocess.Popen(args, cwd=ROOT, env=env)
    os._exit(0)


# ------------------------------------------------------------------ HTTP
class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'Studio/1.0'

    def log_message(self, *a):
        pass

    # --- Hilfen
    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(b)

    def _err(self, msg, code=400):
        self._json(dict(error=msg), code)

    def _host_ok(self):
        h = (self.headers.get('Host') or '').split(':')[0]
        return h in ('127.0.0.1', 'localhost', '[::1]')

    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return self.rfile.read(n) if n else b''

    def _file(self, path, ctype=None, cache=False):
        if not os.path.isfile(path):
            return self._err('nicht gefunden', 404)
        size = os.path.getsize(path)
        ctype = ctype or mimetypes.guess_type(path)[0] or 'application/octet-stream'
        rng = self.headers.get('Range')
        start, end, code = 0, size - 1, 200
        if rng and (m := re.match(r'bytes=(\d*)-(\d*)', rng)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            elif m.group(2):
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            code = 206
        if start > end:
            self.send_response(416); self.send_header('Content-Range', f'bytes */{size}'); self.send_header('Content-Length', '0'); self.end_headers()
            return
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(end - start + 1))
        self.send_header('Cache-Control', 'max-age=3600' if cache else 'no-store')
        if code == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        try:
            with open(path, 'rb') as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (ConnectionError, OSError):
            pass

    # --- GET
    def do_GET(self):
        if not self._host_ok():
            return self._err('forbidden', 403)
        u = urllib.parse.urlparse(self.path)
        path, q = u.path, urllib.parse.parse_qs(u.query)
        try:
            if path in ('/', '/index.html'):
                return self._file(os.path.join(STUDIO, 'index.html'), 'text/html; charset=utf-8')
            if re.fullmatch(r'/[\w-]+\.(js|css|json)', path):
                return self._file(os.path.join(STUDIO, path[1:]))
            if path == '/api/version':
                return self._json(dict(started=STARTED, stale=code_changed_since_start(), pid=os.getpid(), effects=len(CATALOG['effects'])))
            if path == '/api/update':
                return self._json(update_info(force=bool(q.get('force'))))
            if path == '/api/catalog':
                return self._json(CATALOG)
            if path == '/api/fonts':
                return self._json([{k: v for k, v in f.items() if k != 'path'} for f in fonts()])
            if path.startswith('/fonts/'):
                p = font_file(os.path.basename(urllib.parse.unquote(path)))
                if p:
                    return self._file(p, 'font/otf' if p.lower().endswith('.otf') else 'font/ttf', cache=True)
                return self._err('nicht gefunden', 404)
            if path == '/api/videos':
                return self._json(self.list_videos())
            if path == '/api/wave':
                p = os.path.join(pdir(q['pid'][0]), 'wave.json')
                return self._file(p, 'application/json')
            if path == '/api/words':
                return self._json(load_words(q['pid'][0]))
            if path == '/api/assets':
                pid = q['pid'][0]
                folder = os.path.normpath(q['folder'][0])
                root = os.path.normpath(os.path.join(pdir(pid), 'assets'))
                out = []
                if folder.startswith(root + os.sep) and os.path.isdir(folder):
                    rel = os.path.relpath(folder, pdir(pid)).replace(os.sep, '/')
                    for n in sorted(os.listdir(folder)):
                        if n.endswith('.thumb.jpg') or not re.search(r'(?i)\.(png|jpe?g|webp|mp4|mov|m4v|webm)$', n):
                            continue
                        vid = bool(re.search(r'(?i)\.(mp4|mov|m4v|webm)$', n))
                        th = os.path.splitext(n)[0] + '.thumb.jpg'
                        use = th if vid and os.path.exists(os.path.join(folder, th)) else n
                        out.append(dict(name=n, kind='video' if vid else 'image', url=f'/media/{pid}/{rel}/{urllib.parse.quote(use)}'))
                return self._json(out)
            if path == '/api/palettes':
                return self._json(json.load(open(LIBRARY, encoding='utf-8')) if os.path.exists(LIBRARY) else [])
            if path == '/api/job':
                j = JOBS.get(q['id'][0])
                return self._json(job_public(j)) if j else self._err('unbekannt', 404)
            if path.startswith('/media/'):
                parts = path[len('/media/'):].split('/', 1)
                pid, rel = parts[0], urllib.parse.unquote(parts[1]) if len(parts) > 1 else ''
                full = os.path.normpath(os.path.join(pdir(pid), rel))
                if not full.startswith(os.path.normpath(pdir(pid)) + os.sep):
                    return self._err('forbidden', 403)
                return self._file(full)
            return self._err('nicht gefunden', 404)
        except KeyError as e:
            return self._err(f'Parameter fehlt: {e}')
        except Exception as e:  # noqa
            return self._err(str(e), 500)

    def list_videos(self):
        out = []
        if os.path.isdir(VIDEOS):
            for n in sorted(os.listdir(VIDEOS)):
                p = os.path.join(VIDEOS, n)
                if os.path.isfile(p) and n.lower().endswith(VIDEO_EXT):
                    try:
                        info = ffprobe(p)
                    except Exception:
                        continue
                    pid = pid_for(p)
                    out.append(dict(path=p, name=n, size=os.path.getsize(p), mtime=os.path.getmtime(p), pid=pid,
                                    has_project=os.path.exists(os.path.join(pdir(pid), 'project.json')), **info))
        return out

    # --- POST
    def do_POST(self):
        if not self._host_ok() or self.headers.get('X-Studio') != '1':
            return self._err('forbidden', 403)
        u = urllib.parse.urlparse(self.path)
        path, q = u.path, urllib.parse.parse_qs(u.query)
        try:
            if path == '/api/upload':
                pid, folder = q['pid'][0], slug(q.get('folder', ['bilder'])[0])
                raw = os.path.basename(q['name'][0])
                m = re.search(r'(?i)\.(png|jpe?g|webp|gif|mp4|mov|m4v|webm)$', raw)
                if not m:
                    hint = ' (HEIC-Fotos bitte vorher als JPG exportieren)' if raw.lower().endswith(('.heic', '.heif')) else ''
                    return self._err('Dieser Dateityp geht nicht: ' + raw + '. Erlaubt sind JPG, PNG, WebP, GIF, MP4, MOV, M4V, WebM' + hint)
                stem = re.sub(r'[^\w.()-]+', '_', raw[:m.start()]).strip('._') or 'datei'
                name = stem[:80] + raw[m.start():].lower()
                n = int(self.headers.get('Content-Length') or 0)
                if n > 400_000_000:
                    return self._err('Datei zu gross (max. 400 MB). Bitte kuerzen oder verkleinern.')
                dst = os.path.join(pdir(pid), 'assets', folder)
                os.makedirs(dst, exist_ok=True)
                fp = os.path.join(dst, name)
                with open(fp, 'wb') as f:
                    f.write(self._body())
                if re.search(r'(?i)\.(mp4|mov|m4v|webm)$', name):   # Vorschaubild fuer die Kacheln
                    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '1', '-i', fp, '-frames:v', '1', '-vf', 'scale=320:-2',
                                    os.path.join(dst, os.path.splitext(name)[0] + '.thumb.jpg')], capture_output=True)
                return self._json(dict(folder=dst, files=sorted(os.listdir(dst))))
            if path == '/api/update_zip_check':      # Roh-Upload der ZIP-Datei (vor der JSON-Auswertung)
                if not zip_mode():
                    return self._err('ZIP-Updates sind hier nicht aktiviert')
                if int(self.headers.get('Content-Length') or 0) > 400_000_000:
                    return self._err('Die Datei ist zu gross fuer die Cutter-ZIP.')
                os.makedirs(os.path.dirname(UPD_ZIP), exist_ok=True)
                with open(UPD_ZIP, 'wb') as f:
                    f.write(self._body())
                try:
                    return self._json(zip_inspect(UPD_ZIP))
                except Exception as e:  # noqa
                    os.remove(UPD_ZIP)
                    return self._err(str(e))
            if path == '/api/brandboard':
                name = os.path.basename(q['name'][0])
                if not re.search(r'\.(pdf|png|jpe?g|webp)$', name, re.I):
                    return self._err('Bitte ein PDF oder Bild (PNG, JPG, WebP) hochladen')
                data = self._body()
                if len(data) > 60_000_000:
                    return self._err('Datei zu gross (max. 60 MB)')
                up = os.path.join(WORK, '_uploads')
                os.makedirs(up, exist_ok=True)
                fp = os.path.join(up, 'brandboard' + os.path.splitext(name)[1].lower())
                open(fp, 'wb').write(data)
                import studio_brand
                res = studio_brand.analyze(fp, fonts())
                res['name'] = os.path.splitext(name)[0]
                return self._json(res)
            if path == '/api/font':
                name = os.path.basename(q['name'][0])
                if not re.search(r'\.(ttf|otf|zip)$', name, re.I):
                    return self._err('Bitte eine Schrift als .zip, .ttf oder .otf hochladen')
                try:
                    added = install_fonts(name, self._body())
                except ValueError as e:
                    return self._err(str(e))
                return self._json(dict(added=added, fonts=[{k: v for k, v in f.items() if k != 'path'} for f in fonts()]))
            body = json.loads(self._body() or b'{}')
            if path == '/api/gfont':
                try:
                    added = google_font(str(body['family']).strip())
                except RuntimeError as e:
                    return self._err(str(e))
                return self._json(dict(added=added, fonts=[{k: v for k, v in f.items() if k != 'path'} for f in fonts()]))
            if path == '/api/palettes':
                os.makedirs(WORK, exist_ok=True)
                json.dump(body['palettes'], open(LIBRARY, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                return self._json(dict(ok=True))
            if path == '/api/open':
                p = body['path']
                if not os.path.isfile(p) or not p.lower().endswith(VIDEO_EXT):
                    return self._err('Videodatei nicht gefunden')
                pid = pid_for(p)
                os.makedirs(pdir(pid), exist_ok=True)
                pj = os.path.join(pdir(pid), 'project.json')
                if os.path.exists(pj):
                    proj = load_project(pid)
                    proj['video'] = p
                else:
                    proj = default_project(p, ffprobe(p))
                    save_project(pid, proj)
                d = pdir(pid)
                st = dict(proxy=os.path.exists(os.path.join(d, 'proxy.mp4')), wave=os.path.exists(os.path.join(d, 'wave.json')),
                          words=os.path.exists(os.path.join(d, 'words.json')))
                job = None
                if not (st['proxy'] and st['wave']):
                    job = new_job('prep', pid)
                    start_job(job, prep, PREP_LOCK)
                return self._json(dict(pid=pid, project=proj, status=st, job=job['id'] if job else None))
            if path == '/api/save':
                save_project(body['pid'], body['project'])
                return self._json(dict(ok=True))
            if path == '/api/words':
                json.dump(body['words'], open(os.path.join(pdir(body['pid']), 'words.json'), 'w', encoding='utf-8'), ensure_ascii=False)
                return self._json(dict(ok=True))
            if path == '/api/transcribe':
                job = new_job('stt', body['pid'])
                start_job(job, lambda j: transcribe(j, body.get('model', 'small')), PREP_LOCK)
                return self._json(dict(job=job['id']))
            if path == '/api/render':
                save_project(body['pid'], body['project'])
                job = new_job('render', body['pid'])
                mode = body.get('mode', 'preview')
                start_job(job, lambda j: render(j, mode, int(body.get('width', 1080)), int(body.get('fps', 30))), RENDER_LOCK)
                return self._json(dict(job=job['id']))
            if path == '/api/still':
                save_project(body['pid'], body['project'])
                job = new_job('still', body['pid'])
                start_job(job, lambda j: render_still(j, float(body['t'])), STILL_LOCK)
                return self._json(dict(job=job['id']))
            if path == '/api/clip':
                save_project(body['pid'], body['project'])
                job = new_job('clip', body['pid'])
                start_job(job, lambda j: render_clip(j, body['effect_id']), CLIP_LOCK)
                return self._json(dict(job=job['id']))
            if path == '/api/asset_delete':
                folder = os.path.normpath(body['folder'])
                root = os.path.normpath(os.path.join(pdir(body['pid']), 'assets'))
                name = os.path.basename(body['name'])
                if not folder.startswith(root + os.sep):
                    return self._err('forbidden', 403)
                for n in (name, os.path.splitext(name)[0] + '.thumb.jpg'):
                    fp = os.path.join(folder, n)
                    if os.path.isfile(fp):
                        os.remove(fp)
                return self._json(dict(ok=True))
            if path == '/api/update_zip_apply':
                if not zip_mode() or not os.path.exists(UPD_ZIP):
                    return self._err('Keine geprueft abgelegte ZIP-Datei vorhanden')
                job = new_job('update', '')
                start_job(job, apply_zip, PREP_LOCK)
                return self._json(dict(job=job['id']))
            if path == '/api/update_apply':
                if not update_cfg():
                    return self._err('Updates sind hier nicht aktiviert')
                job = new_job('update', '')
                start_job(job, apply_update, PREP_LOCK)
                return self._json(dict(job=job['id']))
            if path == '/api/restart':
                threading.Timer(0.8, lambda: restart_self(quiet=True)).start()
                return self._json(dict(ok=True))
            if path == '/api/cancel':
                j = JOBS.get(body['id'])
                if j:
                    j['cancel'] = True
                    if j.get('proc'):
                        kill_tree(j['proc'])
                return self._json(dict(ok=True))
            if path == '/api/reveal':
                f = body['file']
                if os.path.normpath(f).startswith(os.path.normpath(WORK)) and os.path.exists(f):
                    if os.name == 'nt':
                        subprocess.Popen(['explorer', '/select,', os.path.normpath(f)])
                    elif sys.platform == 'darwin':
                        subprocess.Popen(['open', '-R', f])
                return self._json(dict(ok=True))
            return self._err('nicht gefunden', 404)
        except KeyError as e:
            return self._err(f'Parameter fehlt: {e}')
        except Exception as e:  # noqa
            return self._err(str(e), 500)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true')
    a = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    cfg = update_cfg()
    if cfg and cfg.get('auto') and not os.environ.get('STUDIO_UPDATED'):
        info = update_info(force=True)
        if info.get('behind') and not info.get('dirty'):
            print(f"Neue Version gefunden ({info['behind']} Aenderung(en)), wird eingespielt ...", flush=True)
            try:
                apply_update()
                print('Update fertig, Studio startet neu ...', flush=True)
                restart_self()
            except Exception as e:  # noqa
                print('Automatisches Update nicht moeglich:', e, flush=True)
    ThreadingHTTPServer.allow_reuse_address = (os.name != 'nt')   # Windows: sonst koennen zwei Server denselben Port belegen
    try:
        srv = ThreadingHTTPServer(('127.0.0.1', a.port), H)
    except OSError:
        url = f'http://127.0.0.1:{a.port}/'
        try:   # laeuft hier schon ein Studio? Dann einfach dieses im Browser oeffnen
            import urllib.request
            json.loads(urllib.request.urlopen(url + 'api/version', timeout=3).read().decode('utf-8'))
            print(f'Das Studio laeuft schon. Es wird im Browser geoeffnet: {url}', flush=True)
            if not a.no_browser:
                webbrowser.open(url)
            return
        except Exception:  # noqa
            pass
        sys.exit(f'Der Anschluss {a.port} ist schon von einem anderen Programm belegt. Schliesse es (oder starte mit --port 8800) und versuche es nochmal.')
    srv.daemon_threads = True
    url = f'http://127.0.0.1:{a.port}/'
    print(f'Studio laeuft: {url}   (Strg+C beendet)', flush=True)
    if not os.path.exists(SKILL_PY):
        print('Hinweis: Effekte-Skill-venv nicht gefunden, die 51 Effekte brauchen', SKILL_PY, flush=True)
    if not a.no_browser and not os.environ.get('STUDIO_NO_BROWSER'):   # nach einem Klick-Update laedt die offene Seite sich selbst neu
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
