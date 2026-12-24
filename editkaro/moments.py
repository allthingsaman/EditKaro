"""Finding the moment inside a long source (Phase 3): which shot of a trailer shows "Batman walking in the rain".

1. a small copy (360p) is split into shots (shots.py; trailers cut very fast, so shots as short as 0.4 s count);
2. three frames per shot (at 15 %, 50 % and 85 % of it) and one a second inside shots longer than 4 s; near-black
   frames (fades) and frames mostly covered by text (title cards) are marked, and left out unless asked for;
3. each frame's SigLIP 2 fingerprint (vision.py) is saved in the asset library, so a source is processed once,
   ever (`frames.npy` + `frames.json` next to it);
4. each description (`look_for`, `also_ok`) is scored against every frame; a shot scores its best frame; `z` says
   how far a shot stands out from the source's typical shot (its score minus the source's middle score, divided
   by the usual spread), so scores from different sources can be compared;
5. candidates: the best shots across the sources tried, at least 2 s apart, each with a suggested trim (the
   item's length, centred on the best frame, kept inside the shot) and a strength: strong (z >= STRONG and clearly
   ahead of the next), weak (z >= WEAK), else none. The thresholds are to be calibrated on real items (docs).
"""
import json
from pathlib import Path

import numpy as np

from .common import load_json, save_json
from .vision import FULL, SMALL

MIN_SHOT = 0.4
DARK = 14.0               # a frame darker than this (mean, 0-255) is a fade
TEXT_FRAME = 0.12         # text covering this share of the frame: a title card
STRONG, WEAK = 3.0, 2.0   # z (how far a shot stands out) for a strong / weak match: starting values
LEAD = 0.4                # a strong match must lead the next candidate by this much z
APART = 2.0               # candidates at least this far apart (seconds)


def frame_times(shots):
    out = []
    for k, (a, b) in enumerate(shots):
        d = b - a
        ts = [a + d * f for f in (0.15, 0.5, 0.85)]
        if d > 4.0:
            ts += [a + x for x in np.arange(1.0, d - 0.5, 1.0)]
        out += [(round(t, 3), k) for t in sorted(set(round(t, 3) for t in ts))]
    return out


def fingerprint(video, folder, read_text=True):
    """_fingerprint(), with its time and its pictures counted for the next search's estimate (EK-017)."""
    from . import estimate
    with estimate.measured('picture'):
        return _fingerprint(video, folder, read_text)


def _fingerprint(video, folder, read_text=True):
    """{'shots': [[a, b]], 'frames': [{t, shot, dark, text}], 'prints': (n, 768) array} for a source, made once
    and kept in `folder` (frames.json + frames.npy). 2.1.2: one made by the small model is made again on the graphics
    card when it is there (only the pictures' fingerprints: its shots and title cards stay)."""
    import cv2
    from . import estimate, shots as shotlib, vision
    from .common import open_video
    folder = Path(folder)
    meta, npy = folder / 'frames.json', folder / 'frames.npy'
    old = load_json(meta)
    redo = None
    if old and old.get('model') in (SMALL, FULL) and npy.exists():
        if old['model'] == FULL or not Path(video).exists() or vision.print_model() != FULL:
            return {**old, 'prints': np.load(npy)}
        redo = old
    if redo:
        found, fps = redo['shots'], redo['fps']
        want = [(r['t'], r['shot']) for r in redo['frames']]
    else:
        found, fps = shotlib.detect(video, min_shot=MIN_SHOT)
        want = frame_times(found)
    cap = open_video(video)
    imgs, rows, p = [], [], 0
    try:
        while p < len(want):
            if not cap.grab():
                break
            t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            if t + 1e-3 < want[p][0]:
                continue
            ok, fr = cap.retrieve()
            while p < len(want) and want[p][0] <= t + 1e-3:
                if ok:
                    small = cv2.resize(fr, (224, 224), interpolation=cv2.INTER_AREA)
                    dark = float(fr.mean()) < DARK
                    area = vision.read_text(fr)[0] if read_text and not dark and not redo else 0.0
                    imgs.append(small)
                    rows.append({'t': want[p][0], 'shot': want[p][1], 'dark': dark, 'text': round(float(area), 3)})
                p += 1
    finally:
        cap.release()
    if redo and len(imgs) != len(redo['frames']):   # another copy of the video by now: all of it again
        meta.unlink()
        return _fingerprint(video, folder, read_text)
    rows = redo['frames'] if redo else rows
    prints = vision.image_prints(imgs)
    estimate.count('pictures', len(imgs))
    if prints is None:
        return {**redo, 'prints': np.load(npy)} if redo else None
    folder.mkdir(parents=True, exist_ok=True)
    np.save(npy, prints.astype(np.float16))
    doc = {'model': vision.print_model(), 'fps': fps, 'shots': [list(s) for s in found], 'frames': rows}
    save_json(meta, doc)
    return {**doc, 'prints': prints}


def shot_scores(fp, texts, want_text=False):
    """Per shot: (best score over its frames and the descriptions, the best frame's time), and the z of each."""
    from . import vision
    tp = vision.text_prints(list(texts))
    if tp is None or fp is None or not len(fp['frames']):
        return None
    sims = (np.asarray(fp['prints'], np.float32) @ tp.T).max(axis=1)
    n = len(fp['shots'])
    best = np.full(n, -1.0)
    at = np.zeros(n)
    for s, row in zip(sims, fp['frames']):
        if row['dark'] or (row['text'] >= TEXT_FRAME and not want_text):
            continue
        if s > best[row['shot']]:
            best[row['shot']] = float(s)
            at[row['shot']] = row['t']
    ok = best > -1
    if not ok.any():
        return None
    mid = float(np.median(best[ok]))
    spread = float(np.median(np.abs(best[ok] - mid))) * 1.4826 or 0.01
    z = np.where(ok, (best - mid) / spread, -9.0)
    return best, at, z


def trim(shot, at, dur, total=None):
    """A piece `dur` long, centred on `at`, kept inside the shot (shorter when the shot is shorter)."""
    a, b = shot
    d = min(dur, b - a)
    s = min(max(a, at - d / 2), b - d)
    return round(s, 3), round(s + d, 3)


def candidates(sources, texts, dur, want_text=False, n=6):
    """sources: [{'asset', 'title', 'official', 'fp'}]. -> ([candidate], strength): the best shots across them."""
    found = []
    for src in sources:
        sc = shot_scores(src['fp'], texts, want_text)
        if sc is None:
            continue
        best, at, z = sc
        for k in np.argsort(-z)[:n * 2]:
            if z[k] <= -9:
                continue
            shot = src['fp']['shots'][k]
            a, b = trim(shot, at[k], dur)
            found.append({'asset': src['asset'], 'title': src.get('title'), 'official': bool(src.get('official')),
                          'in': a, 'out': b, 'shot': [round(shot[0], 3), round(shot[1], 3)], 'at': round(float(at[k]), 3),
                          'score': round(float(best[k]), 4), 'z': round(float(z[k]), 2)})
    found.sort(key=lambda c: (-c['z'], not c['official']))
    picked = []
    for c in found:
        if all(c['asset'] != p['asset'] or abs(c['at'] - p['at']) >= APART for p in picked):
            picked.append(c)
        if len(picked) >= n:
            break
    for k, c in enumerate(picked, 1):
        c['c'] = f'C{k}'
    return picked, strength(picked)


def strength(picked):
    if not picked:
        return 'none'
    top = picked[0]['z']
    nxt = picked[1]['z'] if len(picked) > 1 else -9
    if top >= STRONG and top - nxt >= LEAD:
        return 'strong'
    return 'weak' if top >= WEAK else 'none'


def still_scores(images, texts):
    """Pictures (TMDB, Wikimedia, stock frames): [(image, score, z)] best first, z within this set."""
    import cv2
    from . import vision
    from .common import imread
    ok = [(im, imread(im['file'])) for im in images]
    ok = [(im, img) for im, img in ok if img is not None]
    if not ok:
        return []
    prints = vision.image_prints([cv2.resize(img, (224, 224), interpolation=cv2.INTER_AREA) for _, img in ok])
    tp = vision.text_prints(list(texts))
    if prints is None or tp is None:
        return []
    s = (prints @ tp.T).max(axis=1)
    mid = float(np.median(s))
    spread = float(np.median(np.abs(s - mid))) * 1.4826 or 0.01
    out = [(im, round(float(v), 4), round((float(v) - mid) / spread, 2)) for (im, _), v in zip(ok, s)]
    return sorted(out, key=lambda x: -x[1])
