"""1 January 2027: a meme begins with its first bright picture.

    python run.py fun --bright          every clip of the library looked at once: which ones come up out of black, and for how long (written down with them)
    python run.py fun --bright --dry    ... only said, nothing written

Some clips begin with a few black pictures or fade up for half a second. On a page of memes nobody notices; in a video that stops for the clip the screen goes dark first, and the joke is late. Code measures where the first
bright picture is (`fun.measure`, so every new clip has it), and a video begun from 1 January 2027 on starts there:

  - what is silent there goes, picture and sound;
  - where somebody speaks already, nothing of the sound goes: the first bright picture stands until the clip reaches it. No word is lost, and voice and lips meet right after it.

The clip's file is never touched, and neither are the seconds its row had. A clip that is dark on purpose (white words on black, a night scene) stays as it is. Settings "meme_bright_start": "new" (the default), true, or false: as before.
"""
import subprocess

import numpy as np

from .common import for_new, settings

FPS, W, H = 30, 64, 36         # looked at so often, in so small pictures
READ_S = 3.0                   # the first seconds of a clip tell how bright it gets
DARK, LIGHT = 60, 100          # the brightest parts (0 to 255): of a first picture that is dark, and of a clip that has light in it at all
ENOUGH = 0.6                   # so much of its later light is a bright picture
MOST_S = 1.0                   # dark for longer than this is how the clip is meant
EARLY_S = 0.06                 # the sound begins this much before its first word
_KNOWN = {}


def first_bright(light, mean):
    """Seconds until the first bright picture (0.0: it is bright at once, or dark on purpose). light, mean: the brightest parts and the middle of each picture."""
    light, mean = np.asarray(light, float), np.asarray(mean, float)
    late = slice(min(FPS, len(light) // 2), None)
    if len(light) < 10 or light[0] >= DARK or np.median(light[late]) < LIGHT:
        return 0.0
    good = (light >= ENOUGH * np.median(light[late])) & (mean >= ENOUGH * np.median(mean[late]))
    k = int(np.argmax(good)) if good.any() else len(good)
    return round(k / FPS, 2) if 0 < k <= MOST_S * FPS else 0.0


def look(path, a=0.0, s=None):
    """The same of a file, from second a on (never raises: a clip that can't be read stays as it is)."""
    try:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{float(a or 0.0):.3f}', '-t', f'{min(READ_S, float(s or READ_S)):.3f}', '-i', str(path), '-an', '-vf', f'fps={FPS},scale={W}:{H}:flags=area',
                            '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    except OSError:
        return 0.0
    x = np.frombuffer(r, np.uint8, count=len(r) // (W * H) * W * H).reshape(-1, W * H)
    return first_bright(np.percentile(x, 98, axis=1), x.mean(axis=1)) if len(x) else 0.0


def of(row):
    """What is known of a row, else looked at now (once in this program: `fun --bright` writes it down for good)."""
    if isinstance(row.get('bright_s'), (int, float)):
        return float(row['bright_s'])
    key = (row['path'], row.get('in'), row.get('s'))
    if key not in _KNOWN:
        _KNOWN[key] = look(row['path'], row.get('in'), row.get('s'))
    return _KNOWN[key]


def on(pdir):
    return for_new(pdir, 'meme_bright_start', settings())


def begun(row, other=None):
    """The row as a new video plays it: from its first bright picture on. other: a sound of the shelf is heard with it, not its own."""
    b = of(row) if row.get('kind') == 'full' else 0.0
    if b <= 0:
        return row
    own = bool(row.get('sound')) and not other
    first = float(row.get('from_s') or 0.0)
    skip = round(min(b, max(0.0, first - EARLY_S)) if own else b, 2)
    skip = skip if skip >= 0.05 else 0.0
    if float(row.get('s') or 0.0) - skip < 0.6:             # (nothing would be left of it)
        return row
    out = {**row, 'in': round(float(row.get('in') or 0.0) + skip, 2), 'bright_s': round(b - skip, 2)}
    if row.get('s'):
        out['s'] = round(float(row['s']) - skip, 2)
        out['out'] = round(float(row.get('out') or (float(row.get('in') or 0.0) + float(row['s']))), 2)
    out.update({k: round(max(0.0, float(row[k]) - skip), 3) for k in ('from_s', 'peak_s') if row.get(k) is not None})
    if out['bright_s'] >= 0.05:
        out['hold'] = out['bright_s']
    return out


def later(row, begin):
    """The same clip from a later second on ("begin"): only its last words, when the rest holds the video up (two strangers, 1 January 2027:
    "five seconds are too long in front of a door that is just opening"). None: less than half a second would be left."""
    begin = round(float(begin), 2)
    left = round(float(row.get('s') or 0.0) - begin, 2)
    if begin <= 0:
        return row
    if left < 0.5:
        return None
    a = float(row.get('in') or 0.0)
    out = {**row, 'in': round(a + begin, 2), 's': left, 'out': round(float(row.get('out') or a + float(row['s'])), 2)}
    out.update({k: round(max(0.0, float(row[k]) - begin), 3) for k in ('from_s', 'peak_s', 'bright_s') if row.get(k) is not None and not isinstance(row[k], bool)})
    return out


def command(dry=False, say=print):
    """`fun --bright`: the clips that were in the library before this was measured. -> how many come up out of black"""
    from . import fun, funlib
    todo = [r for r in funlib.rows() if r.get('kind') == 'full' and not r.get('gone') and r.get('out') is not True and not isinstance(r.get('bright_s'), (int, float))]
    from pathlib import Path
    todo = [r for r in todo if Path(r['path']).exists()]
    found = 0
    for k, r in enumerate(todo, 1):
        b = look(r['path'], r.get('in'), r.get('s'))
        if b:
            found += 1
            held = begun({**r, 'bright_s': b}).get('hold')
            say(f"   {r['id']}: dark for {b:.2f} s" + (f', its first bright picture stands for {held:.2f} s (somebody speaks already)' if held else ', silent there: it goes'))
        if not dry:
            fun.save({**r, 'bright_s': b})
        if k % 50 == 0:
            say(f'   {k} of {len(todo)} looked at')
    say(f"-> {len(todo)} clip(s) looked at, {found} come up out of black" + (' (nothing written: --dry)' if dry else ''))
    return found
