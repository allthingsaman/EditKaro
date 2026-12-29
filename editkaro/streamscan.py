"""A whole live stream looked at quickly (EK-030): marks for the helpers that read it, never decisions.

    python run.py stream <link or file> --to 10        runs it by itself (stream/scan.npz, stream/looks.json, stream/pics/)

`gamescan.py` looks at a game closely, 20 s of work a minute: 51 minutes for a stream of two and a half hours. Here the whole
stream is read once in about 5 to 8 minutes, by the processor and the graphics card's video reader side by side:

  4 times a second   how much the game's picture changes, how much the webcam moves, how dark it is
  twice a second     the webcam alone, for his face: a big smile, a shocked face (the model of gestures.py)
  every 4 seconds    one picture (stream/pics/), whose words are read: WASTED, "Be Right Back", what the characters say
  the sound          how loud, and shots, explosions, crashes, screams, laughs

`breaks` finds the break screens (nobody is there and nothing moves, or their words are on it), `marks` writes the rest as short
notes between his lines. They only point: measured on a professional's edit of a 2 h 26 min stream, loudness told what he kept
from what he dropped in 70 of 100 cases, how much was said in 53 and laughs in 56 (50 = guessing). The choice is made by
helpers that understand what happens (stream.py).

The reading in pieces by processor and card together is copied from ClipKaro's clipper/eagleeye.py, how a break screen is told
from a pause menu from its clipper/kind.py (same owner).
"""
import json
import os
import queue
import re
import subprocess
import threading
import time
from pathlib import Path

import numpy as np

from . import card
from .common import fmt_ts, imread, load_json, save_json

SCAN_V = 1
FPS = 4                           # movement and brightness, this often
W, H = 192, 108                   # ... on pictures this big
CHUNK_S = 600                     # seconds of stream one reader takes at a time
LOOK_S = 4.0                      # a picture this often, LW wide
LW, LH = 960, 540
FACE_FPS, FACE_W = 2.0, 320       # the webcam alone, this often, this wide
SMILE_ON, SHOCK_ON = 0.80, 0.60   # the expression model at least this sure, twice in a row
STILL = 3.0                       # a picture that changes less than this (0-255, the middle of 10 s) stands still
BREAK_S = 30.0                    # a break screen lasts at least this long
BREAK_TALK = 0.25                 # ... with words over at most this share of it
LOUD_DB = 7.0                     # this much louder than the two minutes around: a mark
JUMP = 5.0                        # the webcam moves this many times more than in the two minutes around: a mark
APART_S = 12.0                    # two marks of one kind are at least this far apart


def folder(pdir):
    return Path(pdir) / 'stream'


def _key(project):
    from .gamecam import webcam
    return json.dumps([SCAN_V, [[s['path'], s.get('size'), s['duration']] for s in project['sources']], webcam(project)], sort_keys=True)


def seen(project):
    """Is there a picture to look at (a sound file alone is read by its words and its sound)?"""
    return all(int(s.get('width') or 0) > 0 for s in project['sources'])


# ---------------------------------------------------------------- the picture, once

def _command(src, a, length, k, cam, out, gpu, threads):
    """ffmpeg reading one piece: grey small pictures to the pipe, a picture every LOOK_S and the webcam into files."""
    vf, read = f'fps={FPS}', ['-threads', str(threads), '-skip_loop_filter', 'all', '-flags2', 'fast']
    if gpu:
        read, vf = card.sampled('recording', src, FPS, W, H)
        vf = vf.rsplit(',scale=', 1)[0]
    n, W0 = 3 if cam else 2, None
    graph = (f'[0:v]{vf},split={n}' + ''.join(f'[s{i}]' for i in range(n)) + ';'
             f'[s0]scale={W}:{H}:flags=area,format=gray[g];'
             f"[s1]select='eq(mod(n\\,{int(LOOK_S * FPS)})\\,0)',scale={LW}:{LH}:flags=area[p]")
    tail = ['-map', '[p]', '-fps_mode', 'passthrough', '-q:v', '4', '-start_number', '0', str(out / f'c{k:03d}-%04d.jpg')]
    if cam:
        fh = int(round(FACE_W * cam['h'] / cam['w'] / 2)) * 2
        graph += (f";[s2]select='eq(mod(n\\,{int(FPS / FACE_FPS)})\\,0)',crop={cam['w']}:{cam['h']}:{cam['x']}:{cam['y']},"
                  f'scale={FACE_W}:{fh}:flags=area[c]')
        tail += ['-map', '[c]', '-fps_mode', 'passthrough', '-c:v', 'mjpeg', '-q:v', '3', str(out / f'cam-{k:03d}.avi')]
    return ['ffmpeg', '-v', 'error', '-nostdin', '-y', *read, '-ss', f'{a:.3f}', '-t', f'{length:.3f}', '-i', str(src), '-an', '-sn',
            '-filter_complex', graph, '-map', '[g]', '-f', 'rawvideo', '-', *tail]


def measure(grey, keep, inner):
    """(game change, webcam change, brightness) of grey pictures (n, H, W); the first changes are NaN: nothing before them."""
    n = len(grey)
    game, his, bright = np.full(n, np.nan, np.float32), np.full(n, np.nan, np.float32), np.zeros(n, np.float32)
    for a in range(0, n, 240):                          # a minute at a time: little memory
        f = grey[max(0, a - 1):a + 240].astype(np.int16)
        bright[a:a + 240] = f[1 if a else 0:][:, keep].mean(1)
        if len(f) > 1:
            d = np.abs(f[1:] - f[:-1])
            game[max(1, a):a + 240] = d[:, keep].mean(1)
            if inner is not None:
                his[max(1, a):a + 240] = d[:, inner[0], inner[1]].mean((1, 2))
    return game, his, bright


def scan(pdir, project, quiet=False):
    """stream/scan.npz (change, cam, bright: FPS a second over the whole recording) and stream/pics/B001.jpg ... every LOOK_S.
    Kept until the stream or the webcam's place changes."""
    from .gamecam import webcam
    from .gamescan import inner_of, mask_of
    d, key = folder(pdir), _key(project)
    f = d / 'scan.npz'
    if f.exists():
        with np.load(f, allow_pickle=False) as z:
            if str(z['key']) == key:
                return {k: z[k] for k in ('change', 'cam', 'bright')}
    d.mkdir(parents=True, exist_ok=True)
    total = float(project['duration'])
    steps = int(np.ceil(total * FPS)) + FPS
    out = {k: np.full(steps, np.nan, np.float32) for k in ('change', 'cam', 'bright')}
    if not seen(project):
        np.savez_compressed(f, key=np.array(key), **out)
        return out
    cam, work = webcam(project), d / 'work'
    pics = d / 'pics'
    for old in (work, pics):
        for x in old.glob('*') if old.is_dir() else ():
            x.unlink()
        old.mkdir(exist_ok=True)
    todo, jobs = queue.Queue(), []
    for s in project['sources']:
        a = 0.0
        while a < float(s['duration']) - 0.5:
            jobs.append((len(jobs), s, a, min(CHUNK_S, float(s['duration']) - a)))
            a += CHUNK_S
    for j in jobs:
        todo.put(j)
    workers = [(False, max(2, (os.cpu_count() or 4) - 4))] + ([(True, 0)] if card.ffmpeg_args('recording', project['sources'][0]['path'])['read'] else [])
    lock, state, t0 = threading.Lock(), {'done': 0.0, 'errors': []}, time.time()
    if not quiet:
        print(f'-> looking through {fmt_ts(total).split(".")[0]} of stream, quickly ({"the graphics card and " if len(workers) > 1 else ""}the '
              'processor) ...', flush=True)

    def one(job, gpu, threads):
        k, s, a, length = job
        r = subprocess.run(_command(s['path'], float(s.get('in') or 0.0) + a, length, k, cam, work, gpu, threads), capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode('utf-8', 'replace').strip()[-300:] or f'ffmpeg stopped ({r.returncode})')
        n = len(r.stdout) // (W * H)
        grey = np.frombuffer(r.stdout, np.uint8, count=n * W * H).reshape(n, H, W)
        inside = inner_of(cam, int(s['width']), int(s['height']), W, H) if cam else None
        got = measure(grey, mask_of(cam, int(s['width']), int(s['height']), W, H), inside)
        i0 = int(round((float(s['offset']) + a) * FPS))
        with lock:
            for name, v in zip(('change', 'cam', 'bright'), got):
                m = min(len(v), steps - i0)
                out[name][i0:i0 + m] = v[:m]
            state['done'] += length
            if not quiet:
                print(f"   {state['done'] / total:.0%} ({time.time() - t0:.0f} s)", flush=True)

    def take(gpu, threads):
        while True:
            try:
                job = todo.get_nowait()
            except queue.Empty:
                return
            try:
                one(job, gpu, threads)
            except Exception as e:
                if gpu:                                 # the card can't read it: the processor takes its pieces
                    todo.put(job)
                    return
                state['errors'].append(f'{fmt_ts(job[2])}: {e}')
    ts = [threading.Thread(target=take, args=w, daemon=True) for w in workers]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    take(*workers[0])                                   # (what the card gave back after the processor was done)
    if state['errors']:
        print(f"   ! {len(state['errors'])} piece(s) of the stream could not be read: {state['errors'][0]}", flush=True)
    for k, s, a, length in jobs:                        # one row of pictures over all pieces: B<n> is at (n - 1) * LOOK_S
        for i, p in enumerate(sorted(work.glob(f'c{k:03d}-*.jpg'))):
            n = int(round((float(s['offset']) + a) / LOOK_S)) + i + 1
            p.replace(pics / f'B{n:04d}.jpg')
    np.savez_compressed(f, key=np.array(key), **out)
    if not quiet:
        print(f'   done ({time.time() - t0:.0f} s)', flush=True)
    return out


def picture(pdir, t):
    """The picture nearest to second t, or None."""
    n = int(round(max(0.0, t) / LOOK_S)) + 1
    d = folder(pdir) / 'pics'
    return next((p for k in (0, 1, -1, 2, -2) if (p := d / f'B{n + k:04d}.jpg').is_file()), None)


# ---------------------------------------------------------------- what is written on it, his face, the sound

def looks(pdir, project, quiet=False):
    """stream/looks.json: {'text': [[t, {...read_screen}]], 'face': [[t, happiness, surprise]], 'loud': dB a second, 'sounds':
    [[a, b, kind, score]]}."""
    from .gamescan import bursts, read_screen, short_lines
    d, key = folder(pdir), _key(project)
    old = load_json(d / 'looks.json', {}) or {}
    if old.get('key') == key:
        return old
    t0, text = time.time(), []
    if seen(project):
        if not quiet:
            print('-> reading what is written in the game, and your face ...', flush=True)
        arrays = scan(pdir, project, quiet)
        last = None
        for p in sorted((d / 'pics').glob('B*.jpg')):
            t = (int(p.stem[1:]) - 1) * LOOK_S
            i = int(t * FPS)
            near = arrays['change'][max(0, i - 8):i + 9]
            if text and last is not None and len(near) and float(np.nanmax(np.nan_to_num(near))) < 0.6:
                text.append([t, dict(last)])            # (nothing moved: the same words are still there)
                continue
            img = imread(p)
            last = read_screen(img) if img is not None else {}
            text.append([t, last])
        short_lines([x for _, x in text])
    out = {'key': key, 'text': [r for r in text if r[1]], 'face': face(pdir, project), 'loud': loudness(Path(pdir) / 'audio16k.wav'),
           'sounds': [[round(float(a), 2), round(float(b), 2), k, round(float(s), 2)] for a, b, k, s in bursts(Path(pdir) / 'audio16k.wav')]}
    save_json(d / 'looks.json', out)
    if not quiet:
        print(f'   done ({time.time() - t0:.0f} s)', flush=True)
    return out


def face(pdir, project):
    """[[t, happiness, surprise]] of the webcam FACE_FPS times a second (pictures without a face left out), from the pieces
    `scan` kept (deleted once they are read: stream/face.json has the answer)."""
    import cv2
    from . import gestures, vision
    work, out, note = folder(pdir) / 'work', [], folder(pdir) / 'face.json'
    old = load_json(note, {}) or {}
    if old.get('key') == _key(project):
        return old['rows']
    files = sorted(work.glob('cam-*.avi')) if work.is_dir() else []
    if files and gestures._session('expressions') is not None:
        starts, k = {}, 0
        for s in project['sources']:
            a = 0.0
            while a < float(s['duration']) - 0.5:
                starts[k] = float(s['offset']) + a
                k, a = k + 1, a + CHUNK_S

        def pictures():
            for f in files:
                cap, n = cv2.VideoCapture(str(f)), 0
                while True:
                    ok, img = cap.read()
                    if not ok:
                        break
                    yield starts.get(int(f.stem[4:]), 0.0) + n / FACE_FPS, img
                    n += 1
                cap.release()

        def one(x):
            t, img = x
            fs = vision.faces(img, min_h=0.12)
            ex = gestures.expressions(img, tuple(float(v) for v in fs[0][3][:4])) if fs else None
            return [round(t, 1), ex['happiness'], ex['surprise']] if ex else None
        out = [r for r in card.together(one, pictures()) if r]
        save_json(note, {'key': _key(project), 'rows': out})
    for f in files:
        f.unlink(missing_ok=True)
    return out


def loudness(wav):
    """dB of every second (the loudest quarter of it)."""
    try:
        import soundfile as sf
        info = sf.info(str(wav))
    except Exception:
        return []
    out, q = [], info.samplerate // 4
    for x in sf.blocks(str(wav), blocksize=info.samplerate * 60, dtype='float32'):
        n = len(x) // q
        r = np.sqrt((x[:n * q].reshape(n, q) ** 2).mean(1) + 1e-12)
        r = np.concatenate([r, np.full(-n % 4, 1e-6)]).reshape(-1, 4).max(1)
        out += [round(float(v), 1) for v in np.maximum(-90.0, 20 * np.log10(r + 1e-9))]
    return out


# ---------------------------------------------------------------- the break screens

def _seconds(x, how=np.nanmedian):
    n = len(x) // FPS
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        return how(np.asarray(x[:n * FPS], np.float32).reshape(n, FPS), axis=1)


def breaks(arrays, look, words, total):
    """[(a, b)] of the break screens: the picture stands still (or their words are on it) for BREAK_S or more, almost nothing is
    said and he isn't in the webcam. Without pictures: a long silence."""
    from .gamecut import runs_of
    n = int(total)
    talk = np.zeros(n + 1)
    for w in words:
        talk[max(0, int(w['s'])):min(n, int(w['e'])) + 1] = 1
    loud = np.asarray((look.get('loud') or [])[:n], np.float32)
    here = np.zeros(n + 1)
    for t, *_ in look.get('face') or []:
        here[min(n, int(t))] = 1
    change = _seconds(arrays['change']) if np.isfinite(arrays['change']).any() else None
    if change is not None:
        change = np.nan_to_num(np.pad(change, (0, max(0, n - len(change))))[:n], nan=0.0)
        calm = np.array([np.median(change[max(0, i - 5):i + 6]) for i in range(n)]) < STILL
        told = np.zeros(n, bool)
        for t, x in look.get('text') or []:
            if x.get('break'):
                told[max(0, int(t - LOOK_S)):int(t + LOOK_S) + 1] = True
        gone = ~np.array([here[max(0, i - 3):i + 4].any() for i in range(n)])
        flags = told | (calm & gone if here.any() else calm)     # (he sits there: a pause menu, a calm scene of the game, no break)
    elif len(loud):
        flags = np.pad(loud < -55.0, (0, max(0, n - len(loud))), constant_values=True)
    else:
        return []
    joined = []
    for a, b in runs_of(flags, 0.0, 1.0):
        if joined and a - joined[-1][1] <= 6.0:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    out = []
    for a, b in joined:
        i, j = int(a), int(b)
        if b - a < BREAK_S or talk[i:j].mean() > BREAK_TALK:
            continue
        out.append((float(a), float(min(b, total))))
    return out


def in_break(t, gone):
    return any(a <= t < b for a, b in gone)


# ---------------------------------------------------------------- the marks

def _around(x, half=60):
    """The middle value of the minute before and after each second."""
    n = len(x)
    step = 5                                            # (every fifth second is enough for a slow curve)
    mid = np.array([np.median(x[max(0, i - half):i + half + 1]) for i in range(0, n, step)])
    return np.interp(np.arange(n), np.arange(0, n, step), mid) if n else np.zeros(0)


def _tops(score, on, apart=APART_S):
    """[(second, value)] of the peaks at least `on`, the strongest first kept, `apart` seconds between two."""
    kept = []
    for t in np.argsort(-score, kind='stable'):
        if score[t] < on:
            break
        if all(abs(int(t) - k) >= apart for k, _ in kept):
            kept.append((int(t), float(score[t])))
    return sorted(kept)


def _held(rows, on, value):
    """[(a, b)] of an expression seen at least twice in a row."""
    out = []
    for t, *v in rows:
        if v[value] < on:
            continue
        if out and t - out[-1][1] <= 1.5 / FACE_FPS + 0.01:
            out[-1][1] = t
        else:
            out.append([t, t])
    return [(a, b + 1 / FACE_FPS) for a, b in out if b > a]


def marks(pdir, arrays, look, sounds, gone, total):
    """[(second, what code saw or heard there)] in time order, the break screens left out."""
    n, out = int(total), []
    loud = np.asarray((look.get('loud') or [])[:n], np.float32)
    if len(loud) > 30:
        out += [(t, f'loud +{v:.0f} dB') for t, v in _tops(loud - _around(loud), LOUD_DB)]
    for kind in ('shots', 'explosion', 'crash', 'scream'):
        spans = []
        for a, b, k, _ in look.get('sounds') or []:
            if k != kind:
                continue
            if spans and a - spans[-1][1] <= APART_S:
                spans[-1][1] = b
            else:
                spans.append([a, b])
        out += [(a, kind + (f' for {b - a:.0f} s' if b - a >= 3 else '')) for a, b in spans]
    out += [(e[0], f'laughter {e[1] - e[0]:.0f} s (heard)') for e in (sounds or {}).get('laughter') or []]
    if np.isfinite(arrays['cam']).any():
        cam = np.nan_to_num(_seconds(arrays['cam'], np.nanmax))[:n]
        out += [(t, 'the webcam jumps') for t, _ in _tops(cam / np.maximum(_around(cam), 0.8), JUMP)]
    rows = look.get('face') or []
    out += [(a, f'a big smile {b - a:.0f} s') for a, b in _held(rows, SMILE_ON, 0)]
    out += [(a, f'a shocked face {b - a:.0f} s') for a, b in _held(rows, SHOCK_ON, 1)]
    last, told = None, set()
    for t, x in look.get('text') or []:
        if x.get('fail') and (last is None or t - last > 12.0):
            out.append((t, f"{x['fail'].upper()} on the screen"))
        last = t if x.get('fail') else last
        for ln in x.get('sub') or []:
            short = re.sub(r'\W+', ' ', ln.lower()).strip()
            if short and short not in told:             # (a line that stays, or a task that keeps coming back, once)
                out.append((t, f'the game says: "{ln[:90]}"'))
                told.add(short)
    return sorted((round(float(t), 1), what) for t, what in out if not in_break(t, gone))


# ---------------------------------------------------------------- how long a stretch plays

def spans_kept(a, b, words, look, tight, show=()):
    """[(from, to)] of a..b that stay when the stretch is cut tightly (gamecut.py's "tight" pace with what is known of the whole
    stream): his words, the game's own lines, what is loud in it, his smiles, the best seconds of its gameplay (show, EK-051); a gap
    shorter than `tight` stays too."""
    held = [(w['s'] - 0.2, w['e'] + 0.35) for w in words if w['e'] > a and w['s'] < b]
    held += [(x - 1.0, y + 1.5) for x, y, k, _ in look.get('sounds') or [] if k != 'music' and y > a and x < b]
    held += [(t - 1.2, t + 1.2) for t, x in look.get('text') or [] if (x.get('sub') or x.get('fail')) and a <= t <= b]
    held += [(x - 0.5, y + 0.5) for v, on in ((0, SMILE_ON), (1, SHOCK_ON)) for x, y in _held([r for r in look.get('face') or [] if a <= r[0] <= b], on, v)]
    held += [(s[0], s[1]) for s in show]
    out = []
    for x, y in sorted((max(a, x), min(b, y)) for x, y in held):
        if y <= x:
            continue
        if out and x - out[-1][1] <= tight:
            out[-1][1] = max(out[-1][1], y)
        else:
            out.append([x, y])
    return [(x, y) for x, y in out]


def plays(a, b, words, look, tight, skip=(), show=()):
    """About how many seconds of a..b stay in the video."""
    at, total = a, 0.0
    for x, y in [*sorted(skip), (b, b)]:
        if x > at:
            total += sum(q - p for p, q in spans_kept(at, min(x, b), words, look, tight, show))
        at = max(at, y)
    return round(total, 1)
