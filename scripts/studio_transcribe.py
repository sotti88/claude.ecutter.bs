#!/usr/bin/env python3
"""studio_transcribe.py: Wortzeiten fuer die Untertitel (faster-whisper, lokal).

  studio_transcribe.py in.mp4 words.json [--model small|large-v3] [--lang de]

Schreibt [{"w": "Wort", "s": 1.23, "e": 1.58}, ...] in Quellsekunden.
Audio wird als Array uebergeben (nicht als Dateipfad, die av-Version auf diesem Rechner ist inkompatibel).
Fortschritt: Zeilen "[stt] 42%".
"""
import sys, json, argparse, subprocess
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('dst')
ap.add_argument('--model', default='small'); ap.add_argument('--lang', default='de')
a = ap.parse_args()

raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.src, '-vn', '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'], capture_output=True).stdout
audio = np.frombuffer(raw, dtype=np.float32)
dur = len(audio) / 16000.0
print(f'[stt] Audio {dur:.1f} s, lade Modell {a.model} ...', flush=True)

from faster_whisper import WhisperModel
model = WhisperModel(a.model, device='cpu', compute_type='int8')
segs, _ = model.transcribe(audio, language=a.lang, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
words = []
for s in segs:
    for w in (s.words or []):
        t = w.word.strip()
        if t:
            words.append({'w': t, 's': round(w.start, 2), 'e': round(w.end, 2)})
    print(f'[stt] {int(min(100, s.end / max(dur, 1e-6) * 100))}%', flush=True)
json.dump(words, open(a.dst, 'w', encoding='utf-8'), ensure_ascii=False)
print(f'[stt] fertig: {len(words)} Woerter', flush=True)
