#!/usr/bin/env python3
"""cut_simple.py: einfacher Schnitt (Start/Ende trimmen, Zwischenstuecke rausnehmen), bildgenau, 6 ms Audio-Fades.
usage: cut_simple.py in.mp4 out.mp4 --start 0.10 --end 51.75 --cut 18.55-18.79 --cut ...  (Quellsekunden)
Optional (fuer die Studio-Vorschau): --short 720 (kurze Bildseite), --crf 12, --preset fast, --fps 30.
Schreibt out.mp4.map.json mit den behaltenen Stuecken (fuer Quell->Neu-Zeitumrechnung)."""
import argparse, json, subprocess
ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--start', type=float, default=0.0)
ap.add_argument('--end', type=float, required=True); ap.add_argument('--cut', action='append', default=[])
ap.add_argument('--short', type=int, default=0); ap.add_argument('--crf', default='12'); ap.add_argument('--preset', default='fast')
ap.add_argument('--fps', type=int, default=30); a = ap.parse_args()
fr = lambda t: round(t * a.fps) / a.fps
cuts = sorted((fr(float(x.split('-')[0])), fr(float(x.split('-')[1]))) for x in a.cut)
keep, t = [], fr(a.start)
for c0, c1 in cuts:
    if c0 > t:
        keep.append((t, c0))
    t = max(t, c1)
if fr(a.end) > t:
    keep.append((t, fr(a.end)))
f = []; n = len(keep)
scale = ''
if a.short:
    scale = f",scale='if(gte(iw,ih),-2,{a.short})':'if(gte(iw,ih),{a.short},-2)'"
for i, (s, e) in enumerate(keep):
    f.append(f"[0:v]trim=start={s:.4f}:end={e:.4f},setpts=PTS-STARTPTS{scale}[v{i}]")
    d = e - s
    f.append(f"[0:a]atrim=start={s:.4f}:end={e:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.006,afade=t=out:st={max(d - 0.006, 0):.4f}:d=0.006[a{i}]")
f.append(''.join(f'[v{i}][a{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=1[v][a]')
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', a.src, '-filter_complex', ';'.join(f), '-map', '[v]', '-map', '[a]', '-r', str(a.fps),
                '-c:v', 'libx264', '-crf', a.crf, '-preset', a.preset, '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', a.dst], check=True)
json.dump(keep, open(a.dst + '.map.json', 'w'))
print('kept', [(round(s, 2), round(e, 2)) for s, e in keep])
