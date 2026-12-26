"""Which way of writing down words is how fast, and what does it lose? A tool for whoever builds EditKaro (EK-034), not for an edit.

    python -m editkaro.wordsbench <sound file> --from 300 --to 900 --way quick --out result.json      one way, one piece
    python -m editkaro.wordsbench --compare careful.json quick.json [...]                               against the first

A result holds the seconds, the pieces heard, the words and the memory on the card. Lost = a sentence of the first result (three
words or more, heard with an average sureness of 0.6 or more) of which fewer than half the words are found, by their sound, within
two seconds. (The idea of a bench beside the program is ClipKaro's clipper/asrbench.py, same owner.)
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from . import gpu
from . import transcribe as tr
from .common import sound_key

SR = tr.SR
NEAR_S = 2.0
SURE = 0.6
WAYS = {                                   # name -> (the model, how, beam, at once)
    'careful': ('prime', 'careful', 5, 1),
    'prime-pieces': ('prime', 'pieces', 5, 1),
    'prime-batched': ('prime', 'batched', 5, 4),
    'quick': ('apex', 'listen', 5, 1),            # what the stream really uses: windows, and what was jumped over once more
    'quick-pieces': ('apex', 'pieces', 5, 1),
    'quick-pieces-1': ('apex', 'pieces', 1, 1),
    'quick-windows': ('apex', 'windows', 5, 1),
    'quick-windows-1': ('apex', 'windows', 1, 1),
    'quick-batched-4': ('apex', 'batched', 5, 4),
    'quick-batched-8': ('apex', 'batched', 5, 8),
    'quick-batched-8-1': ('apex', 'batched', 1, 8),
}


def models():
    from .quickwords import QUICK_MODEL
    return {'prime': tr.HINGLISH_MODEL, 'apex': QUICK_MODEL}


def card_memory():
    try:
        r = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, encoding='utf-8',
                           errors='replace')
        return int(r.stdout.split()[0])
    except (OSError, ValueError, IndexError):
        return 0


def hear(audio, way, model_at=None):
    """-> {'words', 'seconds', 'pieces', 'memory_mb', 'load_s'} of one way."""
    from faster_whisper import WhisperModel
    from . import quickwords as qw
    name, how, beam, batch = WAYS[way]
    gpu.enable_nvidia_libs()
    t0 = time.time()
    if how == 'careful':
        words = tr._transcribe_once(audio, tr.HINGLISH_MODEL, tr.HINGLISH, 'cuda', 'int8_float16', None)
        return {'words': words, 'seconds': round(time.time() - t0, 1), 'pieces': 0, 'memory_mb': card_memory(), 'load_s': 0.0}
    at = model_at or (qw.model_at() if name == 'apex' else tr.model_path(models()[name]))
    if how == 'listen':
        words = qw.listen(audio)[0]
        return {'words': words, 'seconds': round(time.time() - t0, 1), 'pieces': 0, 'memory_mb': card_memory(), 'load_s': 0.0}
    model = WhisperModel(at, device='cuda', compute_type='int8_float16')
    load = time.time() - t0
    t0 = time.time()
    if how == 'pieces':
        words = tr.decode_in_pieces(model, audio, 'hi', beam, tr.HINGLISH_PROMPT)
        n = 0
    else:
        clips = qw.windows(qw.speech(audio))
        n = len(clips)
        words = qw.decode(model, audio, clips, beam, batch if how == 'batched' else 1)
    return {'words': words, 'seconds': round(time.time() - t0, 1), 'pieces': n, 'memory_mb': card_memory(), 'load_s': round(load, 1)}


def lost(base, other):
    """[{'s', 'e', 'text', 'found'}]: the sentences of `base` that `other` doesn't have."""
    keys = [(w['s'], sound_key(w['w'])) for w in other]
    starts = np.array([k[0] for k in keys]) if keys else np.zeros(0)
    out = []
    for s in tr.sentences([dict(w) for w in base]):
        mine = [w for w in base if s['s'] - 0.01 <= w['s'] and w['e'] <= s['e'] + 0.01]
        k = [sound_key(w['w']) for w in mine]
        k = [x for x in k if x]
        if len(k) < 3 or np.mean([w.get('p', 1.0) for w in mine]) < SURE:
            continue
        a, b = np.searchsorted(starts, [s['s'] - NEAR_S, s['e'] + NEAR_S])
        there = [keys[i][1] for i in range(a, b)]
        found = sum(1 for x in k if x in there)
        if found < len(k) / 2:
            out.append({'s': s['s'], 'e': s['e'], 'text': ' '.join(w['w'] for w in mine), 'found': f'{found}/{len(k)}', 'heard': len(there)})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sound', nargs='?')
    ap.add_argument('--from', dest='a', type=float, default=0.0)
    ap.add_argument('--to', dest='b', type=float, default=None)
    ap.add_argument('--way', choices=list(WAYS))
    ap.add_argument('--model', help='a folder with the model, instead of the name')
    ap.add_argument('--out')
    ap.add_argument('--compare', nargs='+')
    ap.add_argument('--show', action='store_true', help='--compare: the lost sentences too')
    a = ap.parse_args()
    if a.compare:
        base = json.loads(Path(a.compare[0]).read_text(encoding='utf-8'))
        n = len(lost(base['words'], []))
        for f in a.compare:
            r = json.loads(Path(f).read_text(encoding='utf-8'))
            gone = lost(base['words'], r['words']) if f != a.compare[0] else []
            back = len(lost(r['words'], base['words'])) if f != a.compare[0] else 0
            print(f"{Path(f).stem:34} {r['seconds']:6.1f} s  {len(r['words']):5} words  lost {len(gone):3} of {n} sentences  "
                  f"{back:3} sentences the first doesn't have  {r['memory_mb']} MB")
            for x in gone if a.show else ():
                print(f"      {x['s']:7.1f}  {x['found']:6} {x['text']}")
        return
    import soundfile as sf
    with sf.SoundFile(a.sound) as f:
        f.seek(int(a.a * f.samplerate))
        audio = f.read(int(((a.b or len(f) / f.samplerate) - a.a) * f.samplerate), dtype='float32')
    r = hear(audio, a.way, a.model)
    r.update(way=a.way, sound=a.sound, a=a.a, b=a.b)
    if a.out:
        Path(a.out).write_text(json.dumps(r, ensure_ascii=False), encoding='utf-8')
    print(f"{a.way}: {r['seconds']} s (+{r['load_s']} s to load), {r['pieces']} pieces, {len(r['words'])} words, {r['memory_mb']} MB on the card")


if __name__ == '__main__':
    main()
