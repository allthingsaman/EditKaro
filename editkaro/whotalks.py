"""EK-029: a talk between two people from two recordings: who talks when, so the viewer sees the one who talks.

With a microphone each: whoever is louder in their own one. With one for both, two questions, two answers:
  - when does another voice talk? Every half second of speech becomes a voice print (WeSpeaker's ResNet34, 26 MB, CC BY 4.0: one
    small model that knows voices, not words, so the language doesn't matter), and the prints fall into two groups;
  - whose voice is it? The voice that is louder in one camera's own sound belongs there; else the person who moves along with it (the
    mouth and the head follow the sound, the hands move while one talks): looked at over the whole talk, so a face from the side is enough.
When the second question has no clear answer nothing is guessed: one moment is asked for ("who talks at 0:12?"), with a picture of both
faces while that voice talks (alongside/who.jpg): Claude can mostly answer it from the picture and the words.

`twoviews` turns it into views: the one who talks, a quarter of a second after the voice; both side by side in the first and the last
seconds, when both laugh or talk at once, and when they answer each other quickly; the listener for two seconds when their face says a
lot. A short "haan", "right" or "hmm" changes nothing.
"""
import subprocess
from pathlib import Path

import numpy as np

from . import viewrules
from .common import ROOT, fmt_ts, load_json, save_json

TALK_V = 3
FPS = 15
SW, SH = 640, 360
GRID = 7                        # the face and a little around it in 7 x 7 parts
FACE_EVERY = 8                  # the face is looked for in every eighth picture, its look read there too
SR = 16000
PRINT_S, PRINT_HOP_S = 1.5, 0.5
BATCH = 16
ALIKE = 0.6                     # two groups of voice prints more alike than this are one voice
FEWEST = 10                     # a voice: at least this many prints (5 s)
OWN_DB = 2.0                    # a voice this much louder in one camera's own sound belongs to it
CLEAR = 3.0                     # whose voice it is, by the faces: this many times the noise (5 minutes of faces from the side: 2)
BLOCK_S = 5.0
SWITCH = 14.0                   # another person needs about half a second of clear signs
AFTER_S = 0.25                  # the picture changes this long after the voice does
SHORT_S = 1.2                   # a turn shorter than this is no turn
YES_S = 2.5                     # "haan haan, bilkul": no turn either, up to this long
BREATH_S = 0.8                  # a change goes to the longest breath this close
OPEN_S = 4.0                    # both, at the start and the end
LAUGH_S = 1.0
BOTH_S = 1.5                    # both talk at once for this long
QUICK = (5, 10.0)               # this many turns in this many seconds: both
LOOK_ON, LOOK_UP = 0.6, 0.35    # the listener's smile or surprise, and how far it is above their usual look
LOOK_S = (0.7, 1.7)             # shown from this much before its strongest moment to this much after
LOOK_APART_S = 20.0
LOOK_EDGE_S = 3.0


class CantTell(Exception):
    """Who talks can't be told; the text says why. at: a moment to ask about, when that would settle it."""

    def __init__(self, why, at=None, more=()):
        super().__init__(why)
        self.at, self.more = at, list(more)             # (more: other moments of the same voice)


# ---------------------------------------------------------------- the pictures

def _pictures(path):
    from . import card
    read, vf = card.sampled('recording', path, FPS, SW, SH)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', *read, '-i', str(path), '-map', '0:v:0', '-an', '-vf', vf, '-f', 'rawvideo', '-pix_fmt',
                          'bgr24', '-'], stdout=subprocess.PIPE)
    size = SW * SH * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield np.frombuffer(buf, np.uint8).reshape(SH, SW, 3)
    p.stdout.close()
    p.wait()


def moved(prev, now, box):
    """How much each of GRID x GRID parts of the face and a little around it changed between two grey pictures (box: x, y, width, height)."""
    import cv2
    x, y, w, h = box
    half = 0.75 * max(w, h)
    x0, x1 = int(max(0, x + w / 2 - half)), int(min(prev.shape[1], x + w / 2 + half))
    y0, y1 = int(max(0, y + h / 2 - half)), int(min(prev.shape[0], y + h / 2 + half))
    if x1 - x0 < GRID or y1 - y0 < GRID:
        return np.full(GRID * GRID, np.nan, np.float32)
    a, b = (cv2.resize(p[y0:y1, x0:x1], (8 * GRID, 8 * GRID), interpolation=cv2.INTER_AREA) for p in (prev, now))
    return np.abs(b - a).reshape(GRID, 8, GRID, 8).mean(axis=(1, 3)).reshape(-1)


def faces_moving(path, find=None, feel=None):
    """(`moved` FPS times a second and, as its last number, how much of the whole picture moved, look: [happiness, surprise], share of
    pictures with a face) of one recording."""
    import cv2
    from . import gestures, vision
    find = find or (lambda img: vision.faces(img, 0.08))
    if feel is None:
        sess = gestures._session('expressions')
        feel = (lambda img, box: gestures.expressions(img, box, sess)) if sess is not None else lambda img, box: None
    move, look, prev, tiny, box, seen, n = [], [], None, None, None, 0, 0
    ex = (0.0, 0.0)
    for k, img in enumerate(_pictures(path)):
        grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if k % FACE_EVERY == 0:
            got = find(img)
            n += 1
            box = tuple(float(v) for v in got[0][3][:4]) if got else None
            seen += bool(got)
            e = feel(img, box) if box else None
            ex = (e.get('happiness', 0.0), e.get('surprise', 0.0)) if e else (0.0, 0.0)
        face = moved(prev, grey, box) if prev is not None and box else np.full(GRID * GRID, np.nan, np.float32)
        small = cv2.resize(grey, (SW // 4, SH // 4), interpolation=cv2.INTER_AREA)
        move.append(np.append(face, float((np.abs(small - tiny) > 10).mean()) if tiny is not None else 0.0))
        look.append(ex)
        prev, tiny = grey, small
    return np.array(move, np.float32).reshape(-1, GRID * GRID + 1), np.array(look, np.float32).reshape(-1, 2), seen / max(1, n)


# ---------------------------------------------------------------- the sound

def loudness(x):
    """How loud it is (dB) FPS times a second."""
    x = np.asarray(x, np.float32)
    n = int(len(x) / SR * FPS)
    at = np.round(np.arange(n + 1) * SR / FPS).astype(int)
    if not n:
        return np.zeros(0, np.float32)
    s = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    return (10 * np.log10((s[at[1:]] - s[at[:-1]]) / np.diff(at) + 1e-10)).astype(np.float32)


_MEL = {}


def sound_shape(x, bands=80):
    """The sound as the voice model was taught it: 80 pitches, 100 times a second (what Kaldi calls fbank: 25 ms windows, Hamming)."""
    size, hop, n_fft = 400, 160, 512
    if len(x) < size:
        return np.zeros((0, bands), np.float32)
    if not _MEL:
        def mel(f):
            return 1127 * np.log(1 + f / 700)
        lo, hi, at = mel(20.0), mel(SR / 2), mel(np.arange(n_fft // 2) * SR / n_fft)
        d = (hi - lo) / (bands + 1)
        m = np.zeros((bands, n_fft // 2 + 1), np.float32)
        for k in range(bands):
            m[k, :-1] = np.clip(np.minimum((at - lo - k * d) / d, (lo + (k + 2) * d - at) / d), 0, None)
        _MEL.update(m=m, w=(0.54 - 0.46 * np.cos(2 * np.pi * np.arange(size) / (size - 1))).astype(np.float32))
    f = np.lib.stride_tricks.sliding_window_view(np.asarray(x, np.float32) * 32768, size)[::hop]
    f = f - f.mean(axis=1, keepdims=True)
    f = np.concatenate([f[:, :1] * 0.03, f[:, 1:] - 0.97 * f[:, :-1]], axis=1) * _MEL['w']
    return np.log(np.maximum((np.abs(np.fft.rfft(f, n_fft)) ** 2) @ _MEL['m'].T, 1.1920929e-07)).astype(np.float32)


def voice_exam(session):
    x = np.random.default_rng(0).normal(0, 1, (BATCH, 150, 80)).astype(np.float32)
    return [session.run(None, {'feats': x})[0]]


def open_model(again=False):
    """The small model that knows voices, on the card or the processor, whichever is faster here; None without its file."""
    from . import card, vision
    path = vision.model_file('who')
    return card.model(path, 'who', voice_exam, vision._options, again) if path else None


def voice_prints(x, session):
    """(prints, their middles in seconds): one for every PRINT_S of the sound where somebody talks."""
    n, hop = int(PRINT_S * 100), int(PRINT_HOP_S * 100)
    loud = loudness(x)
    talk = loud > np.percentile(loud, 95) - 22 if len(loud) else loud > 0
    prints, at, todo, when = [], [], [], []

    def go():
        m = len(todo)
        got = session.run(None, {'feats': np.stack(todo + [todo[-1]] * (BATCH - m))})[0][:m]
        prints.extend(got / np.maximum(1e-9, np.linalg.norm(got, axis=1, keepdims=True)))
        at.extend(when)
        todo.clear()
        when.clear()
    for a in range(0, len(x), 60 * SR):                 # (a minute at a time, and the window that reaches over)
        s = sound_shape(x[a:a + 60 * SR + int(PRINT_S * SR)])
        for k in range(0, min(60 * 100, len(s) - n + 1), hop):
            t = a / SR + k / 100
            if talk[int(t * FPS):int((t + PRINT_S) * FPS)].mean() < 0.5:
                continue
            todo.append(s[k:k + n] - s[k:k + n].mean(axis=0))
            when.append(t + PRINT_S / 2)
            if len(todo) == BATCH:
                go()
    if todo:
        go()
    return np.array(prints, np.float32).reshape(len(at), -1), np.array(at, np.float32)


# ---------------------------------------------------------------- whose voice when

def two_voices(prints):
    """(for every print how much more it is like voice A than like voice B, how alike the two voices are); (None, 1.0): one voice only."""
    if len(prints) < 2 * FEWEST:
        return None, 1.0
    rng, found = np.random.default_rng(0), []
    mid = prints.mean(axis=0)
    far = np.argsort(prints @ mid)[:max(FEWEST // 2, len(prints) // 20)]
    for k in range(24):
        c = prints[rng.choice(len(prints), 2, False)] if k else np.stack([mid, prints[far].mean(axis=0)])
        who = None
        for _ in range(50):
            c = c / np.maximum(1e-9, np.linalg.norm(c, axis=1, keepdims=True))
            new = np.argmax(prints @ c.T, axis=1)
            if who is not None and (new == who).all():
                break
            who = new
            c = np.stack([prints[who == j].sum(axis=0) if (who == j).any() else c[j] for j in (0, 1)])
        if min(np.bincount(who, minlength=2)) >= FEWEST:
            found.append((float((prints * c[who]).sum()), float(c[0] @ c[1]), c))
    good = [f for f in found if f[1] <= ALIKE]
    if not good:
        return None, min((f[1] for f in found), default=1.0)
    _, alike, c = max(good, key=lambda f: f[0])
    d = prints @ (c[0] - c[1])
    return d / max(1e-6, float(np.median(np.abs(d)))), alike


def _steady(v, s=2.0):
    """v less its own mean over s seconds around, in its own spread."""
    k = max(1, int(s * FPS))
    one = np.convolve(np.ones(len(v)), np.ones(k), 'same')
    if v.ndim == 1:
        v = v - np.convolve(v, np.ones(k), 'same') / one
    else:
        v = np.stack([c - np.convolve(c, np.ones(k), 'same') / one for c in v.T], axis=1)
    return v / (v.std(axis=0) + 1e-6)


def _follows(move, loud, rows, most=15000):
    """How well a face's movement tells the loudness in these moments: one number for every BLOCK_S (learned from the other ones)."""
    rows = rows[(rows >= 3) & (rows < len(loud) - 3)][:most]
    part = rows // int(BLOCK_S * FPS)
    names = np.unique(part)
    if len(names) < 4:
        return {}
    f = np.concatenate([move[rows + s] for s in (-3, -2, -1, 0, 1, 2)], axis=1)       # (the mouth opens a little before the sound)
    fold = np.searchsorted(names, part) % 4
    out = {}
    for t in range(4):
        a, b = fold != t, fold == t
        w = np.linalg.solve(f[a].T @ f[a] + 1000 * np.eye(f.shape[1]), f[a].T @ loud[rows[a]])
        p = f[b] @ w
        p = (p - p.mean()) / (p.std() + 1e-9)
        for n in np.unique(part[b]):
            k = part[b] == n
            if k.sum() >= FPS:
                out[int(n)] = float((p[k] * loud[rows[b][k]]).mean())
    return out


def _t(v):
    """How far a mean is from nothing, counted in its own noise."""
    v = np.asarray(v, float)
    return float(v.mean() / (v.std(ddof=1) / np.sqrt(len(v)) + 1e-9)) if len(v) >= 4 else 0.0


def whose(v1, v2, loud, a, b=None):
    """Which face goes with which voice: above 0: voice A is the first camera's, below: the second one's; the size counts in noise.
    v1, v2: how the two move (`faces_moving`); a, b: the moments of each voice (b None: only one voice)."""
    y = _steady(np.maximum(loud, np.percentile(loud, 5)))
    f1, f2 = (_steady(np.log1p(np.nan_to_num(v[:, :-1]))) for v in (v1, v2))
    signs = []
    for rows, way in ((a, 1), (b, -1)):
        if rows is None:
            continue
        p, q = _follows(f1, y, rows), _follows(f2, y, rows)
        signs.append(way * _t([p[k] - q[k] for k in p if k in q]))
    if b is not None:                                   # and who moves more while they talk
        for v, way in ((v1, 1), (v2, -1)):
            m = np.sqrt(np.nan_to_num(v[:, -1]))        # (the whole picture: the hands count too)
            m = m - np.convolve(m, np.ones(60 * FPS), 'same') / np.convolve(np.ones(len(m)), np.ones(60 * FPS), 'same')
            block = [np.array([m[r[r // int(BLOCK_S * FPS) == n]].mean() for n in np.unique(r // int(BLOCK_S * FPS))]) for r in (a, b)]
            if min(map(len, block)) >= 4:
                signs.append(way * float((block[0].mean() - block[1].mean()) / np.sqrt(sum(x.var(ddof=1) / len(x) for x in block) + 1e-9)))
    return float(np.sum(signs) / np.sqrt(len(signs))) if signs else 0.0


def path_of(score, talk):
    """Who talks at every moment, 1 or 2, from a score (1: surely the first, -1: surely the second): changes only when the signs are
    clear for about half a second (the cheapest way through)."""
    e = np.where(talk, 15.0 / FPS * score, 0.0)
    cost, back = np.zeros((len(e), 2)), np.zeros((len(e), 2), int)
    for k in range(len(e)):
        prev = cost[k - 1] if k else np.zeros(2)
        for s, own in enumerate((-e[k], e[k])):
            stay, move = prev[s], prev[1 - s] + SWITCH
            back[k, s] = s if stay <= move else 1 - s
            cost[k, s] = min(stay, move) + own
    out = np.zeros(len(e), int)
    if len(e):
        out[-1] = int(np.argmin(cost[-1]))
        for k in range(len(e) - 1, 0, -1):
            out[k - 1] = back[k, out[k]]
    return out + 1


def runs(flags):
    """[(first, last + 1)] of the stretches that are true."""
    f = np.flatnonzero(np.diff(np.concatenate([[0], np.asarray(flags, int), [0]])))
    return list(zip(f[::2].tolist(), f[1::2].tolist()))


def turns(who, talk, words, yes):
    """[(from, to, 1 | 2)] in seconds, without the short ones and the "haan"s. yes(words of a turn) -> only a sign of listening."""
    rows, edges = [], [0, *(np.flatnonzero(np.diff(who)) + 1).tolist(), len(who)]
    for a, b in zip(edges, edges[1:]):
        t = np.flatnonzero(talk[a:b])
        if len(t):
            rows.append([(a + int(t[0])) / FPS, (a + int(t[-1]) + 1) / FPS, int(who[a])])
    gaps = [(y['s'] - x['e'], x['e'], y['s']) for x, y in zip(words, words[1:]) if y['s'] - x['e'] >= 0.12]
    for p, q in zip(rows, rows[1:]):                    # a change of voice goes to the longest breath close to it
        near = [g for g in gaps if abs((g[1] + g[2]) / 2 - q[0]) <= BREATH_S and p[0] < g[1] and g[2] < q[1]]
        if near and q[0] - p[1] < BREATH_S:
            _, p[1], q[0] = max(near)
    keep = []
    for k, (a, b, w) in enumerate(rows):
        said = [x['w'] for x in words if a - 0.1 <= (x['s'] + x['e']) / 2 <= b + 0.1]
        between = 0 < k < len(rows) - 1
        if between and (b - a < SHORT_S or b - a <= YES_S and said and yes(said)):
            continue
        if keep and keep[-1][2] == w:
            keep[-1][1] = b
        else:
            keep.append([a, b, w])
    return [tuple(r) for r in keep]


# ---------------------------------------------------------------- the project

def _key(pj):
    from . import alongside
    tog = pj['together']
    st = [Path(s['path']).stat() for s in (*firsts(pj), *alongside.seconds_of(tog))]
    got = [TALK_V, *[f'{s.st_size}-{int(s.st_mtime)}' for s in st]]
    if tog.get('map') is None:
        return [*got, round(tog['shift'], 4), round(tog['speed'], 7)]
    return [*got, *[[s['first'], s['second'], *[round(float(s[k]), 4) for k in ('from', 'to', 'shift')], round(float(s['speed']), 7)] for s in tog['map']]]


def firsts(pj):
    """Every file of the first recording."""
    from .alongside import firsts_of
    return firsts_of(pj['together']) or [pj['sources'][0]]


def run(pdir, pj, quiet=False):
    """What both recordings show and sound like, once (alongside/talk.npz), in the first recording's time (several files, EK-036: counted
    through, alongside.zeros): how the faces move and look FPS times a second, how loud each one's own sound is, and the voice prints when
    there is one microphone for both."""
    from . import alongside
    import soundfile as sf
    d = Path(pdir) / 'alongside'
    d.mkdir(parents=True, exist_ok=True)
    f, key = d / 'talk.npz', _key(pj)
    if f.exists() and (load_json(d / 'talk.json', {}) or {}).get('key') == key:
        with np.load(str(f)) as z:
            return {k: z[k] for k in z.files}
    tog, mine, theirs = pj['together'], firsts(pj), alongside.seconds_of(pj['together'])
    zero = alongside.zeros(mine)
    n = int(np.ceil((zero[-1] + float(mine[-1].get('file_duration') or mine[-1]['duration'])) * FPS))
    if not quiet:
        print('-> who talks when: the faces and the voices of both ...', flush=True)
    seen1, seen2 = ([faces_moving(s['path']) for s in files] for files in (mine, theirs))
    rows = []                                           # (which of our pictures, the file of the second one, its picture there)
    for s in alongside.stretches(tog):
        z = zero[s['first']]
        k = np.arange(n) if s['from'] is None else np.arange(int(np.ceil((z + s['from']) * FPS - 0.5)), min(n, int(np.ceil((z + s['to']) * FPS - 0.5))))
        rows.append((k, s['second'], np.round((((k + 0.5) / FPS - z) - s['shift']) * s['speed'] * FPS - 0.5).astype(int)))

    def there(files, fill):
        out = np.full((n, *files[0].shape[1:]), fill, np.float32)
        for k, no, at in rows:
            ok = (at >= 0) & (at < len(files[no]))
            out[k[ok]] = files[no][at[ok]]
        return out

    def here(files, fill):
        out = np.full((n, *files[0].shape[1:]), fill, np.float32)
        for v, z in zip(files, zero):
            i = int(round(z * FPS))
            out[i:i + len(v)] = v[:n - i]
        return out
    x, _ = sf.read(str(Path(pdir) / 'audio16k.wav'), dtype='float32')
    x = alongside.sound_counted(pj, x if x.ndim == 1 else x[:, 0], SR, int(n / FPS * SR))
    own = lambda files: [loudness(alongside.decode(s['path'], s.get('mic_track'))) for s in files]      # noqa: E731
    e = np.stack([here(own(mine), -90), there(own(theirs), -90)], axis=1)
    apart = (tog.get('mics') or {}).get('apart_db', 0) >= alongside.FAR_DB
    prints, when = np.zeros((0, 1), np.float32), np.zeros(0, np.float32)
    if not apart:
        session = open_model()
        if session is None:
            print('   ! the small model that knows voices (26 MB) could not be fetched: run it again with internet', flush=True)
        else:
            prints, when = voice_prints(x, session)
    s1, s2 = (float(np.average([s[2] for s in seen], weights=[max(1, len(s[0])) for s in seen])) for seen in (seen1, seen2))
    got = {'m1': here([s[0] for s in seen1], np.nan).astype(np.float16), 'm2': there([s[0] for s in seen2], np.nan).astype(np.float16),
           'l1': here([s[1] for s in seen1], 0), 'l2': there([s[1] for s in seen2], 0), 'loud': _long(loudness(x), n), 'mics': e, 'apart': np.array(apart), 'prints': prints.astype(np.float16), 'at': when,
           'faces': np.array([s1, s2], np.float32)}
    np.savez_compressed(str(f), **got)
    if prints.size or apart:                            # (without the model: looked at again the next time)
        save_json(d / 'talk.json', {'key': key, 'faces': [round(s1, 2), round(s2, 2)]})
    return got


def _long(v, n):
    out = np.full(n, -90, np.float32)
    out[:min(n, len(v))] = v[:n]
    return out


def talking(got, words):
    """When somebody talks: the words, or without a transcript how loud it is."""
    n = len(got['loud'])
    if words:
        t = np.zeros(n, bool)
        for w in words:
            t[max(0, int(w['s'] * FPS)):int(np.ceil(w['e'] * FPS))] = True
        return t
    loud = got['loud']
    return loud > np.percentile(loud, 95) - 22


def smooth(x, s):
    """The mean over s seconds around every moment."""
    k = np.ones(max(1, int(round(s * FPS))))
    return np.convolve(x, k, 'same') / np.convolve(np.ones(len(x)), k, 'same')


def who_talks(got, words, told=None):
    """(who: 1 | 2 FPS times a second, talk: somebody talks, both: both at once, how: in words). told: (second, 1 | 2), what he said about one
    moment. CantTell when nobody can."""
    talk = talking(got, words)
    e, n = got['mics'].astype(float), len(talk)
    ok = (e > -89).all(axis=1)
    if bool(got['apart']):
        a, b = e[:, 0], e[:, 1]
        even = float(np.percentile(a[ok], 95) - np.percentile(b[ok], 95)) if ok.any() else 0.0
        d = smooth(a - b - even, 0.4)
        both = (np.minimum(a - even, b) > np.percentile(b, 95) - 14) & (np.abs(d) < 4)
        return path_of(np.clip(d / 5, -1, 1), talk), talk, both, 'each has a microphone'
    none, at = np.zeros(n, bool), got['at'].astype(float)
    if not len(at):
        raise CantTell('the voices could not be compared')
    d, alike = two_voices(got['prints'].astype(np.float32))
    t = (np.arange(n) + 0.5) / FPS
    k = np.clip(np.searchsorted(at, t), 1, len(at) - 1)
    close = np.minimum(np.abs(t - at[k - 1]), np.abs(t - at[k])) < 1.2 * PRINT_HOP_S
    sure = np.interp(t, at, d) if d is not None else np.ones(n)         # above: voice A there, below: voice B
    a, b = (np.flatnonzero((way * sure > 0.4) & talk & close) for way in (1, -1))
    way, how = 0, ''
    if told:
        i = int(np.argmin(np.abs(at - told[0])))
        way, how = (1 if (d is None or d[i] > 0) == (told[1] == 1) else -1), 'you said who talks at one moment'
    if not way and d is not None and min(np.count_nonzero(ok[a]), np.count_nonzero(ok[b])) >= 2 * FPS:
        more = float(np.median((e[:, 0] - e[:, 1])[a[ok[a]]]) - np.median((e[:, 0] - e[:, 1])[b[ok[b]]]))
        if abs(more) >= OWN_DB:
            way, how = (1 if more > 0 else -1), 'which camera hears each voice louder'
    if not way and min(got['faces']) >= 0.4:
        z = whose(got['m1'].astype(np.float32), got['m2'].astype(np.float32), got['loud'], a, b if d is not None else None)
        if abs(z) >= CLEAR:
            way, how = (1 if z > 0 else -1), 'who moves with each voice'
    if not way:
        best = [int(i) for i in np.argsort(-d if d is not None else np.abs(at - at.mean()))]      # moments of voice A, the clearest first
        apart = []
        for i in best:
            if all(abs(at[i] - x) >= 4 for x in apart) and (d is None or d[i] > 0.4):
                apart.append(float(at[i]))
        raise CantTell('the two voices are clear, but not which face each one belongs to' if d is not None else
                       'only one voice talks, and it is not clear whose', apart[0], apart[1:6])
    if d is None:
        return np.full(n, 1 if way > 0 else 2), talk, none, 'only one voice talks: ' + how
    score = np.interp(t, at, np.clip(1.5 * d, -1, 1))
    return path_of(way * score, talk), talk, none, 'the two voices, and ' + how


def looks(look):
    """[(second, how strong, 'laughs' | 'is surprised')] where a listener's face says a lot more than usual, strongest first."""
    out = []
    for k, word in enumerate(('laughs', 'is surprised')):
        x = smooth(look[:, k], 0.5)
        usual = np.array([np.median(x[max(0, i - 30 * FPS):i + 30 * FPS]) for i in range(0, len(x), FPS)]) if len(x) else x
        up = x - np.repeat(usual, FPS)[:len(x)] if len(x) else x
        for a, b in runs((x >= LOOK_ON) & (up >= LOOK_UP)):
            if b - a >= 0.4 * FPS:
                p = a + int(np.argmax(x[a:b]))
                out.append((p / FPS, float(up[p]), word))
    return sorted(out, key=lambda r: -r[1])


def listens_only(table):
    """A test for `turns`: the words are only signs of listening ("haan", "right", "sahi baat hai")."""
    from .common import norm_token, sound_key
    ones = {k for ph in table.get('yes') or [] for k in ph}

    def yes(said):
        keys = [k for k in (sound_key(norm_token(w)) for w in said) if k]
        return bool(keys) and all(k in ones for k in keys)
    return yes


def cells(pdir, timeline, tog, base, fps):
    """The views of a podcast for `twoviews.lay`: [{'f0', 'f1', 'view', 'why', 'fixed'}] over the whole timeline."""
    from . import alongside
    from .arrange import order_words
    from .rulefacts import view_rules
    total, names = int(timeline['frames']), timeline['together']['names']
    side = [{'f0': 0, 'f1': total, 'view': 'both', 'why': 'who talks could not be told: both, all the way'}]
    pj = load_json(Path(pdir) / 'project.json', {}) or {}
    if not pj.get('sources') or not all(Path(s['path']).is_file() for s in (*firsts(pj), *alongside.seconds_of(tog))):
        return [{**side[0], 'view': 'first', 'why': ''}]
    got = run(pdir, pj)
    words = alongside.counted(pj, load_json(Path(pdir) / 'transcript' / 'words.json') or [])
    from .twoviews import answers, frames_of
    said = answers(pdir).get('talks')
    try:
        who, talk, both, how = who_talks(got, words, (said['at'], said['who']) if said else None)
    except CantTell as e:
        clear = [(m, f) for m in ([e.at, *e.more] if e.at is not None else []) for f in frames_of(timeline, m, m + 0.04)[:1]]
        ask = f'Say who when: python run.py views {Path(pdir).name} --show "0:10-0:30={names[0]}"'
        if clear:
            m, (f, _) = clear[0]
            line = ' '.join(w['w'] for w in words if m - 3 <= w['s'] <= m + 3)
            sheet = faces_sheet(pdir, pj, [m for m, _ in clear], names)
            ask = (f'Who talks at {fmt_ts(f / fps)} of the edit' + (f' ("... {line} ...")' if line else '') + '? python run.py views '
                   f'{Path(pdir).name} --talks "{fmt_ts(f / fps)}={names[0]}"  (or {names[1]})' + (f'\n     both faces while that voice talks: {sheet}'
                                                                                                 if sheet else ''))
        print(f'   ! who talks: {e}. Both are side by side until it is known.\n     {ask}', flush=True)
        return side
    print(f'   who talks: from {how}', flush=True)
    rows = turns(who, talk, words, listens_only(order_words(ROOT / 'data' / 'look_words.txt')))
    laughs = [(x['s'], x['e']) for x in alongside.counted(pj, [{'s': a, 'e': b} for a, b in _laughs(pdir)]) if x['e'] - x['s'] >= LAUGH_S]
    return views(rows, laughs, [(a / FPS, b / FPS) for a, b in runs(both) if b - a >= BOTH_S * FPS], (looks(got['l1']), looks(got['l2'])),
                 timeline, names, fps, base, view_rules(pdir))


def faces_sheet(pdir, pj, moments, names):
    """alongside/who.jpg: both people, three pictures each, at moments where one of the two voices talks: whose mouth is it?"""
    import cv2
    from .alongside import seconds_of, where, zeros
    from .screenlook import picture
    tog, rows, mine = pj['together'], [], firsts(pj)
    zero = zeros(mine)

    def first(t):
        k = max(i for i, z in enumerate(zero) if t >= z or not i)
        return mine[k]['path'], t - zero[k]

    def second(t):
        if tog.get('map') is None:
            return tog['second']['path'], (t - tog['shift']) * tog['speed']
        at = where(tog, *first(t))
        return (seconds_of(tog)[at[0]]['path'], at[1]) if at else None
    moments = [m for m in moments if all(second(m + s) for s in (-0.25, 0.25))][:4]
    if not moments:
        return None
    for of in (first, second):
        row = []
        for m in moments:
            for s in (-0.25, 0.0, 0.25):
                img = picture(*of(m + s))
                if img is None:
                    return None
                h = 240
                row.append(cv2.resize(img, (int(img.shape[1] * h / img.shape[0]), h), interpolation=cv2.INTER_AREA)[:, :])
        w = min(p.shape[1] for p in row)
        row = [p[:, (p.shape[1] - w) // 2:(p.shape[1] - w) // 2 + w] for p in row]
        rows.append(np.vstack([np.hstack(row[k:k + 6]) for k in range(0, len(row), 6) if len(row[k:k + 6]) == 6 or len(row) < 6]))
    for r, name in zip(rows, names):
        cv2.rectangle(r, (0, 0), (18 * len(name) + 20, 34), (0, 0, 0), -1)
        cv2.putText(r, name.encode('ascii', 'replace').decode(), (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    w = min(r.shape[1] for r in rows)
    out = Path(pdir) / 'alongside' / 'who.jpg'
    cv2.imencode('.jpg', np.vstack([r[:, :w] for r in rows]))[1].tofile(str(out))
    return out


def _laughs(pdir):
    return [(float(x['s']), float(x['e'])) if isinstance(x, dict) else (float(x[0]), float(x[1]))
            for x in (load_json(Path(pdir) / 'sounds.json', {}) or {}).get('laughter') or []]


def views(rows, laughs, at_once, faces, timeline, names, fps, base, follow=None):
    """The views from the turns [(from, to, 1 | 2)] (seconds of the first recording), the laughs, both at once and the looks. follow: his
    own rules (EK-035, viewrules.together): no side by side for one of its reasons, the listener less or more often."""
    follow, ruled = follow or {}, []                    # (ruled: the frames where both would be there without a rule of his)
    alone = {{'quick': 5, 'at_once': 4, 'laugh': 3, 'start': 6, 'end': 7}[k]: r for k, r in (follow.get('both_off') or {}).items()}
    total = int(timeline['frames'])
    what = np.zeros(total, int)                         # 1, 2: who talks; 3 ...: both, and why
    why = {1: f'{names[0]} talks', 2: f'{names[1]} talks', 3: 'both laugh', 4: 'both talk at once', 5: 'they answer each other quickly',
           6: 'the start: both of them', 7: 'the end: both of them', 0: ''}
    quick = []
    for k in range(len(rows) - QUICK[0] + 1):
        if rows[k + QUICK[0] - 1][0] - rows[k][0] <= QUICK[1]:
            quick.append((rows[k][0], rows[k + QUICK[0] - 1][1]))
    from .twoviews import raw_in
    raw = np.zeros(total)
    for it in timeline['tracks']['V1']:
        raw[it['rec_f']:it['rec_f'] + it['len_f']] = raw_in(timeline, it) + np.arange(it['len_f']) / fps
    starts = np.array([r[0] for r in rows] or [0.0])
    k = np.clip(np.searchsorted(starts, raw - AFTER_S, 'right') - 1, 0, None)
    what[:] = np.array([r[2] for r in rows] or [1])[k]
    for n, spans in ((5, quick), (4, at_once), (3, laughs)):
        for a, b in spans:
            here = (raw >= a - (0.3 if n == 3 else 0)) & (raw <= b + (0.7 if n == 3 else 0.3))
            if n in alone:
                ruled.append((here, alone[n]))
            else:
                what[here] = n
    from .twoviews import HOLD_S, frames_of, settle, spans as there
    open_f = int(OPEN_S * fps)
    for a, b, n in ((0, open_f, 6), (total - open_f, total, 7)) if total > 5 * open_f else ():
        if sum(y - x for x, y, _ in there(base, a, b, fps)) > (b - a - 0.5) / fps:      # (both cameras were running all that time)
            if n in alone:
                ruled.append(((np.arange(total) >= a) & (np.arange(total) < b), alone[n]))
            else:
                what[a:b] = n
    edges = [0, *(np.flatnonzero(np.diff(what)) + 1).tolist(), total]
    out = [{'f0': a, 'f1': b, 'view': {1: 'first', 2: 'second'}.get(int(what[a]), 'both'), 'why': why[int(what[a])], 'strong': int(what[a]) in (3, 6, 7)}
           for a, b in zip(edges, edges[1:])]
    for c in out:
        got = next((r for here, r in ruled if here[c['f0']:c['f1']].any()), None) if c['view'] != 'both' else None
        c.update({'rule': got} if got else {})
    out = viewrules.held(out, settle, HOLD_S, follow, fps)
    apart, often = follow.get('listener') or (None, None)
    apart_s = viewrules.LISTENER_APART_S.get(apart, LOOK_APART_S)
    seen = sorted([(t, s, w, 1) for t, s, w in faces[0]] + [(t, s, w, 2) for t, s, w in faces[1]], key=lambda r: -r[1])
    used, usual = [], []                                # (usual: the ones that would be there without a rule of his)
    for t, _, word, p in seen:                          # the listener, for a moment, when their face says a lot
        at = frames_of(timeline, t - LOOK_S[0], t + LOOK_S[1])
        if len(at) != 1 or at[0][1] - at[0][0] < (sum(LOOK_S) - 0.2) * fps or any(abs(at[0][0] - u) < apart_s * fps for u in used):
            continue
        a, b = at[0]
        c = next((c for c in out if c['f0'] + LOOK_EDGE_S * fps <= a and b + LOOK_EDGE_S * fps <= c['f1']), None)
        if not c or c.get('fixed') or c['view'] != ('second' if p == 1 else 'first') or p == 2 and not there(base, a, b, fps):
            continue
        more = {'rule': often} if any(abs(a - u) < LOOK_APART_S * fps for u in usual) else {}
        used.append(a)
        usual += [] if more else [a]
        out[out.index(c):out.index(c) + 1] = [{**c, 'f1': a}, {'f0': a, 'f1': b, 'view': 'first' if p == 1 else 'second',
                                                               'why': f'{names[p - 1]} {word} while {names[2 - p]} talks', 'fixed': True, **more}, {**c, 'f0': b}]
    return out
