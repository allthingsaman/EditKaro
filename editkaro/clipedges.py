"""EK-020: the edges of every placed clip, and the same shot in two places (the last step of `broll --place`).

A clip could start or end on a flash of another shot (0.1-0.2 s), a black frame or a channel's end card: the search
finds its shots on a small copy of the video, and the place is often a little longer than the judge's trim. So the
seconds really used are read again from the sharp file, as small pictures, half a second more on each side:

  - a cut or black frames within EDGE_S of the start or the end: the clip moves inside its own shot, its place in the
    edit stays. When the shot is too short for the place, the clip gets shorter by what is missing, but only next to
    a moment with his face (never a new half-second hole before the next clip); else it is named, for another moment;
  - the same shot in two places (often from two uploads: smaller, darker, with bars) is named: he sees it as a repeat;
  - broll/all-clips-NN.jpg: the first, middle and last picture of every clip, as placed.

What was read is remembered (broll/edges/), so placing again reads only the clips that changed. Nothing is ever
taken out. settings "clip_edges": false: the clips exactly as chosen, as before.

EditKaro's shot finder (shots.py) isn't used here: it reads the whole file at full size, and in an upload whose frames
are repeated (a 24 fps film at 60 fps) every new frame looks like a cut to it.
"""
import hashlib
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .common import fmt_ts, rate

VERSION = 1             # of the measuring (another one: every clip is read again)
EDGE_S = 0.45           # a flash: at most this long at a clip's start or end ...
EDGE_SHARE = 0.2        # ... and at most this share of the clip (a quick burst with a cut in it is meant)
AROUND_S = 0.5          # read before and after the clip: the room to move it
LONGEST_S = 12.0        # of a longer clip only the first and the last seconds are looked at
W, H = 160, 90          # the small pictures
JUMP = 14.0             # a cut: the picture changes at least this much (0-255) ...
# ... and (its shapes less alike than, its jump more times the ones around it than): measured on 142 real clips
SURE = ((0.4, 1.5), (0.6, 2.0), (0.85, 4.0))
MAYBE = ((0.7, 1.3), (0.85, 2.5))
BLACK, INSIDE = 5.0, 12.0   # a black frame's brightness; a clip darker than INSIDE is a dark scene, nothing is black
SAME = 0.95             # two pictures this alike are the same shot (the same: 0.98-1.0; others: up to 0.91)
HOLE_S = 0.5            # his face for less than this between two clips is a flash of its own
SHORTEST_S = 0.8        # a clip is never made shorter than this
WORKERS = 4
SHEET_COLS, SHEET_ROWS = 3, 11


def read(path, first, count, fps):
    """`count` small pictures of a video from its frame number `first` on: (n, H, W, 3), fewer at the file's end."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, (first - 0.3) / fps):.4f}', '-i', str(path), '-an',
                        '-frames:v', str(count), '-vf', f'fps={fps:.6f},scale={W}:{H}:flags=area,format=rgb24',
                        '-f', 'rawvideo', '-'], capture_output=True)
    one = W * H * 3
    return np.frombuffer(r.stdout, np.uint8)[:len(r.stdout) // one * one].reshape(-1, H, W, 3)


def no_bars(g):
    """Grey pictures (n, rows, columns) without the black bars around them (bars make any two pictures look alike)."""
    lit = g.max(axis=0) > 14
    rows, cols = np.nonzero(lit.mean(axis=1) >= 0.5)[0], np.nonzero(lit.mean(axis=0) >= 0.5)[0]
    if len(rows) > g.shape[1] / 3 and len(cols) > g.shape[2] / 3:
        return g[:, rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    return g


def cuts(x, fps, maybe=False):
    """The numbers of the pictures that start another shot: a jump in light and colour, above the jumps around it (a
    drawn film changes this much with every drawing), to a picture with other shapes in it (a glow or a lightning
    keeps them) that stays another one (a blast doesn't). maybe: the doubtful ones too (a clip is only touched for a
    sure cut, but never given more room over a possible one)."""
    n = len(x)
    if n < 4:
        return []
    s = x.reshape(n, H // 5, 5, W // 5, 5, 3).mean(axis=(2, 4), dtype=np.float32)
    d = np.r_[0.0, np.abs(s[1:] - s[:-1]).mean(axis=(1, 2, 3))]
    g = no_bars(s.mean(axis=3)).reshape(n, -1)
    g = g - g.mean(axis=1, keepdims=True)
    g /= np.maximum(1e-3, np.linalg.norm(g, axis=1, keepdims=True))
    alike = np.r_[1.0, (g[1:] * g[:-1]).sum(axis=1)]
    wide, step = max(4, round(0.42 * fps)), max(2, round(0.08 * fps))
    out = []
    for k in np.nonzero(d > JUMP)[0]:
        near = np.sort(np.r_[d[max(1, k - wide):k], d[k + 1:k + 1 + wide]])[:-1]      # (one more cut may be near)
        times = d[k] / max(0.1, near[-1] if len(near) else 0.0)
        if any(alike[k] < a and times > t for a, t in (MAYBE if maybe else SURE)):
            out.append(int(k))
    for j, k in zip(out, out[1:]):                      # a blast: the picture after it is the one before it
        if k - j <= 0.35 * fps and np.abs(s[j - 1] - s[k]).mean() <= JUMP:
            out = [c for c in out if c not in (j, k)]
    return [k for k in out if np.abs(s[max(0, k - step)] - s[min(n - 1, k + step)]).mean() > JUMP]


def limits(x, k0, n, fps):
    """The clip is x[k0:k0 + n]. -> (lo, hi, why at its start, why at its end): the stretch of its own shot around it;
    why: None (that edge is clean), 'another shot' or 'black'."""
    k1 = min(k0 + n, len(x))
    most = int(min(EDGE_S * fps, EDGE_SHARE * n))
    c, near = cuts(x, fps), cuts(x, fps, maybe=True)
    at_start, at_end = [k for k in c if k0 < k <= k0 + most], [k for k in c if k1 - most <= k < k1]
    lo = at_start[-1] if at_start else max([k for k in near if k <= k0], default=0)
    hi = at_end[0] if at_end else min([k for k in near if k >= k1], default=len(x))
    why = ['another shot' if at_start else None, 'another shot' if at_end else None]
    # more room only in the clip's main shot: a clip that begins with half a second of another one must not get more
    # of that when its end moves
    parts = [max(lo, k0)] + [k for k in near if max(lo, k0) < k < min(hi, k1)] + [min(hi, k1)]
    long = [b - a for a, b in zip(parts, parts[1:])]
    if long and long[0] < max(long):
        lo = max(lo, k0)
    if long and long[-1] < max(long):
        hi = min(hi, k1)
    light = x.mean(axis=(1, 2, 3), dtype=np.float32)
    inside = float(np.median(light[k0 + most:max(k0 + most + 1, k1 - most)])) if k1 > k0 + most else 0.0
    if inside >= INSIDE:
        black = light < max(BLACK, 0.15 * inside)
        a, b = max(lo, k0), min(hi, k1)
        while a < min(hi, k0 + most) and black[a]:
            a, why[0] = a + 1, 'black'
        while b > max(lo, k1 - most) and black[b - 1]:
            b, why[1] = b - 1, 'black'
        lo = a if why[0] == 'black' else max([lo] + [int(k) + 1 for k in np.nonzero(black[lo:k0])[0] + lo])
        hi = b if why[1] == 'black' else min([hi] + [int(k) for k in np.nonzero(black[k1:hi])[0] + k1])
    return lo, hi, why[0], why[1]


def looks(x):
    """Each picture as a direction (18 x 32 grey, bars left out, its light and contrast taken away): two pictures of the
    same shot point the same way, whatever the upload. A nearly plain picture says nothing and is left out."""
    import cv2
    out = []
    for f in no_bars(x.mean(axis=3, dtype=np.float32)):
        v = cv2.resize(f, (32, 18), interpolation=cv2.INTER_AREA).ravel()
        v = v - v.mean()
        size = float(np.linalg.norm(v))
        if size / 24 > 6:
            out.append(v / size)
    return np.array(out, np.float32).reshape(-1, 576)


def measure(path, src_in, len_s, fps):
    """One clip read: {'i0' (its first frame), 'n', 'before', 'after' (frames of its own shot before its first and
    after its last one; negative: that many must go), 'why': [start, end]}, and its pictures as they would be then."""
    i0, n = int(round(src_in * fps)), max(1, math.ceil(len_s * fps - 0.01))
    first = max(0, i0 - int(AROUND_S * fps))
    last = i0 + n + int(AROUND_S * fps) + 1
    if last - first <= LONGEST_S * fps:
        x = read(path, first, last - first, fps)
        if len(x) < i0 - first + min(n, 4):
            return None, None
        k0 = i0 - first
        lo, hi, a, b = limits(x, k0, n, fps)
        got = {'i0': i0, 'n': n, 'before': k0 - lo, 'after': hi - (k0 + n), 'why': [a, b]}
        return got, x[max(lo, 0):hi]
    side = int(LONGEST_S / 2 * fps)                     # a long clip: its two ends (what is between is never moved out)
    x, y = read(path, first, side, fps), read(path, last - side, side, fps)
    if len(x) < side or len(y) < side // 2:
        return None, None
    k0, m = i0 - first, side - (i0 - first)
    lo, _, a, _ = limits(x, k0, m, fps)
    m2 = i0 + n - (last - side)
    _, hi, _, b = limits(y, 0, min(m2, len(y)), fps)
    return {'i0': i0, 'n': n, 'before': k0 - lo, 'after': hi - m2, 'why': [a, b]}, np.concatenate([x[lo:], y[:hi]])


def remembered(folder, path, src_in, len_s, fps):
    """measure, with its looks and three small pictures, kept in broll/edges/ -> (doc, looks, pictures, file)."""
    st = Path(path).stat()
    key = hashlib.sha1(f'{VERSION}|{Path(path).resolve()}|{st.st_size}|{st.st_mtime_ns}|{src_in:.3f}|{len_s:.4f}|{fps:.4f}'
                       .encode('utf-8')).hexdigest()[:16]
    f = Path(folder) / f'{key}.npz'
    if f.is_file():
        try:
            with np.load(f) as z:
                return json.loads(str(z['doc'])), z['looks'], z['pics'], f
        except (OSError, ValueError, KeyError):
            pass
    doc, x = measure(path, src_in, len_s, fps)
    if not doc or not len(x):
        return None, None, None, None
    every = np.unique(np.linspace(0, len(x) - 1, max(3, int(len(x) / fps * 5))).astype(int))
    like, pics = looks(x[every]), x[np.linspace(0, len(x) - 1, 3).astype(int)]
    f.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(f, doc=json.dumps(doc), looks=like, pics=pics)
    return doc, like, pics, f


def move(it, doc, fps, tl_fps, before_s, after_s):
    """Moves (or shortens) one clip on V2 off its flash. before_s, after_s: seconds of his face before and after it.
    -> (what was done: 'moved', 'shorter' or 'short' (nothing: the shot is too short), seconds the start moved)."""
    lo, hi = doc['i0'] - doc['before'], doc['i0'] + doc['n'] + doc['after']
    need = doc['n'] + (1 if hi - lo > doc['n'] else 0)  # (a frame to spare, for the rounding between frame rates)
    new, done = min(max(doc['i0'], lo), hi - need), 'moved'
    if hi - lo < doc['n']:
        gone = math.ceil((doc['n'] - (hi - lo)) / fps * tl_fps - 0.01)
        left = it['len_f'] - gone
        if left < SHORTEST_S * tl_fps or max(before_s, after_s) < HOLE_S:
            return 'short', 0.0
        if after_s < HOLE_S:                            # (his face comes before it: the clip starts a little later)
            it['rec_f'] += gone
            it['rec_in'] = round(it['rec_f'] / tl_fps, 6)
        it['len_f'], new, done = left, lo, 'shorter'
    was = it['src_in']
    it['src_in'] = math.floor(new / fps * 1000) / 1000  # (down, so that the frame itself is the first one shown)
    it['src_out'] = round(it['src_in'] + it['len_f'] / tl_fps, 3)
    return done, it['src_in'] - was


def tidy(pdir, timeline, credits, quiet=True):
    """Every clip on V2 checked, moved when it has to be, and compared with the others. credits: place's rows (their
    source_time and clean follow). -> lines to print."""
    folder = Path(pdir) / 'broll' / 'edges'
    tl_fps = float(rate(timeline['fps']))
    v2 = sorted(timeline['tracks'].get('V2') or [], key=lambda x: x['rec_f'])
    todo = [it for it in v2 if not it.get('still') and not it.get('ring') and not it.get('page') and not it.get('moment') and timeline['media'][it['media']].get('fps')
            and Path(timeline['media'][it['media']]['path']).is_file()]
    if not quiet and todo:
        print(f'-> looking at the first and last moments of {len(todo)} clip(s) ...', flush=True)

    def one(it):
        m = timeline['media'][it['media']]
        try:
            fps = float(rate(m['fps']))
            return fps, *remembered(folder, m['path'], float(it['src_in']), it['len_f'] / tl_fps, fps)
        except (OSError, ValueError, ZeroDivisionError):    # (a file that can't be read: qa says so)
            return None, None, None, None, None
    with ThreadPoolExecutor(WORKERS) as ex:
        read_all = {it['plan']: r for it, r in zip(todo, ex.map(one, todo))}
    keep = {r[4].name for r in read_all.values() if r[4]}
    for old in folder.glob('*.npz') if folder.is_dir() else ():
        if old.name not in keep:                        # (this step's own files, for clips no longer in the edit)
            old.unlink(missing_ok=True)
    said, moved, shorter, short = [], [], [], []
    for k, it in enumerate(v2):
        fps, doc = read_all.get(it['plan'], (None, None))[:2]
        if not doc or not any(doc['why']):
            continue
        a, b = it['rec_f'], it['rec_f'] + it['len_f']
        before = (a - max((x['rec_f'] + x['len_f'] for x in v2[:k]), default=0)) / tl_fps
        after = (min((x['rec_f'] for x in v2[k + 1:]), default=10 ** 9) - b) / tl_fps
        done, by = move(it, doc, fps, tl_fps, before, after)
        ends = [f"{-n / fps:.1f} s{' of black' if why == 'black' else ''} at its {side}" if n < -0.05 * fps else
                f"a frame{' of black' if why == 'black' else ''} at its {side}"
                for why, n, side in ((doc['why'][0], doc['before'], 'start'), (doc['why'][1], doc['after'], 'end')) if why]
        {'moved': moved, 'shorter': shorter, 'short': short}[done].append(f"{it['plan']} ({', '.join(ends)})")
        if done == 'short':
            continue
        for c in credits:
            if c.get('item') == it['plan'] and c.get('source_time'):
                s = c['source_time'][0] + by
                c['source_time'] = [round(s, 3), round(s + it['len_f'] / tl_fps, 3)]
                c['clean'] = [round(it['rec_f'] / tl_fps, 3), round((it['rec_f'] + it['len_f']) / tl_fps, 3)]
    if moved:
        said.append(f"-> {len(moved)} clip(s) moved off a flash of another shot or black: {', '.join(moved)}")
    if shorter:
        said.append(f"-> {len(shorter)} made a little shorter (the shot ends before its place does): {', '.join(shorter)}")
    said += [f'   NOTE {x}: another shot or black shows there, and its own shot is too short for its place: choose another '
             'moment or a shorter place' for x in short]
    for a, b in twice(timeline, todo, read_all):
        said.append(f"   NOTE the same shot twice: {a['plan']} ({fmt_ts(a['rec_f'] / tl_fps)}) and {b['plan']} "
                    f"({fmt_ts(b['rec_f'] / tl_fps)}): another moment for one of them, unless the repeat is meant")
    pages = sheet(pdir, timeline, v2, read_all, tl_fps)
    if pages:
        said.append(f"   every clip's first, middle and last picture: {pages[0]}" + (f' ... {pages[-1]}' if pages[1:] else ''))
    return said


def twice(timeline, items, read_all):
    """[(clip, clip)] that show the same shot. A clip that goes on in the next one (the same file, the next seconds, right
    after it) is one clip."""
    out = []
    for k, b in enumerate(items):
        for a in items[:k]:
            va, vb = read_all[a['plan']][2], read_all[b['plan']][2]
            if va is None or vb is None or not len(va) or not len(vb) or float((va @ vb.T).max()) < SAME:
                continue
            ma, mb = timeline['media'][a['media']], timeline['media'][b['media']]
            on = abs((mb.get('offset') or 0) + b['src_in'] - (ma.get('offset') or 0) - a['src_out']) < 0.6
            if ma.get('asset') == mb.get('asset') and on and 0 <= b['rec_f'] - (a['rec_f'] + a['len_f']) <= 1:
                continue
            out.append((a, b))
    return out


def sheet(pdir, timeline, v2, read_all, tl_fps):
    """broll/all-clips-NN.jpg: every picture chosen, in order, with its marker and time. -> their names."""
    from PIL import Image, ImageDraw, ImageOps
    for old in (Path(pdir) / 'broll').glob('all-clips-*.jpg'):
        old.unlink(missing_ok=True)
    rows = []
    for it in v2:
        pics = read_all.get(it['plan'], (None,) * 5)[3]
        if pics is None and it.get('still'):
            try:
                with Image.open(timeline['media'][it['media']]['path']) as img:
                    pics = [np.asarray(ImageOps.pad(ImageOps.exif_transpose(img).convert('RGB'), (W, H)))]
            except (OSError, ValueError):
                pics = None
        if pics is not None:
            rows.append((it, pics))
    names, per = [], SHEET_COLS * SHEET_ROWS
    for p in range(0, len(rows), per):
        part = rows[p:p + per]
        cw, ch = 3 * W + 12, H + 16
        page = Image.new('RGB', (cw * min(SHEET_COLS, len(part)), ch * math.ceil(len(part) / SHEET_COLS)), 'white')
        d = ImageDraw.Draw(page)
        for k, (it, pics) in enumerate(part):
            x, y = k % SHEET_COLS * cw, k // SHEET_COLS * ch
            for j, pic in enumerate(pics):
                page.paste(Image.fromarray(np.asarray(pic, np.uint8)), (x + j * (W + 1), y))
            d.text((x + 2, y + H + 2), f"{it['plan']}  {fmt_ts(it['rec_f'] / tl_fps)}  {it['len_f'] / tl_fps:.1f} s", fill='black')
        names.append(f'broll/all-clips-{p // per + 1:02d}.jpg')
        page.save(Path(pdir) / names[-1], quality=82)
    return names
