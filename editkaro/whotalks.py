"""EK-029: a talk between two people from two recordings: who talks when, so the viewer sees the one who talks.

Three signs, no new model:
  - a microphone each: whoever is louder in their own one;
  - the mouth: how much it moves, less how much the whole head moves (from ClipKaro's speakers.face_activity, same owner, MIT);
  - the voice: the moments where only one mouth moves teach what each voice sounds like, and that settles the unclear ones.
The two together say who talks every tenth of a second; a short "haan", "right" or "hmm" changes nothing.

`twoviews` turns it into views: the one who talks, a quarter of a second after the voice; both side by side in the first and the last
seconds, when both laugh or talk at once, and when they answer each other quickly; the listener for two seconds when their face says a
lot. When there is no mouth to see and one microphone for both, nobody can tell: both side by side all the way, and it says so.
"""
import subprocess
from pathlib import Path

import numpy as np

from .common import ROOT, load_json, save_json

TALK_V = 1
FPS = 10
SW, SH = 640, 360
FACE_EVERY = 5                  # the face is looked for in every fifth picture, its look read there too
SR = 16000
BANDS = 24
SMOOTH_S = 1.0
SWITCH = 14.0                   # another person needs about a second of clear signs
AFTER_S = 0.25                  # the picture changes this long after the voice does
SHORT_S = 1.2                   # a turn shorter than this is no turn
YES_S = 2.5                     # "haan haan, bilkul": no turn either, up to this long
OPEN_S = 4.0                    # both, at the start and the end
LAUGH_S = 1.0
BOTH_S = 1.5                    # both talk at once for this long
QUICK = (5, 10.0)               # this many turns in this many seconds: both
LOOK_ON, LOOK_UP = 0.6, 0.35    # the listener's smile or surprise, and how far it is above their usual look
LOOK_S = (0.7, 1.7)             # shown from this much before its strongest moment to this much after
LOOK_APART_S = 20.0
LOOK_EDGE_S = 3.0
CLEAR = 0.65                    # the voice must agree with the clear mouths at least this often to count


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


def mouth(prev, now, box):
    """How much the mouth moved between two grey pictures, less the rest of the face: 0 when only the head moves."""
    x, y, w, h = box

    def moved(a, b):
        y0, y1 = int(max(0, y + h * a)), int(min(prev.shape[0], y + h * b))
        x0, x1 = int(max(0, x + w * 0.2)), int(min(prev.shape[1], x + w * 0.8))
        if y1 - y0 < 3 or x1 - x0 < 3:
            return 0.0
        return float(np.abs(now[y0:y1, x0:x1] - prev[y0:y1, x0:x1]).mean())
    return max(0.0, moved(0.6, 1.05) - moved(0.1, 0.45))


def faces_moving(path, find=None, feel=None):
    """(mouth: how much it moves, look: {'happiness', 'surprise'}, share of pictures with a face) FPS times a second."""
    import cv2
    from . import gestures, vision
    find = find or (lambda img: vision.faces(img, 0.08))
    if feel is None:
        sess = gestures._session('expressions')
        feel = (lambda img, box: gestures.expressions(img, box, sess)) if sess is not None else lambda img, box: None
    move, look, prev, box, seen, n = [], [], None, None, 0, 0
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
        move.append(mouth(prev, grey, box) if prev is not None and box else np.nan)
        look.append(ex)
        prev = grey
    return np.array(move, np.float32), np.array(look, np.float32).reshape(-1, 2), seen / max(1, n)


# ---------------------------------------------------------------- the sound

def bands(x):
    """The shape of the voice FPS times a second: BANDS loudnesses (dB) without how loud it is, and the loudness itself."""
    n = SR // FPS
    x = np.asarray(x, np.float32)
    x = x[:len(x) // n * n]
    if not len(x):
        return np.zeros((0, BANDS), np.float32), np.zeros(0, np.float32)
    edges = 700 * (10 ** (np.linspace(2595 * np.log10(1 + 90 / 700), 2595 * np.log10(1 + 7000 / 700), BANDS + 1) / 2595) - 1)
    f = np.fft.rfftfreq(n, 1 / SR)
    pick = [np.flatnonzero((f >= a) & (f < max(b, a + SR / n))) for a, b in zip(edges, edges[1:])]
    out, loud = [], []
    w = np.hanning(n).astype(np.float32)
    for k in range(0, len(x), n * 600):                 # (a minute at a time)
        part = x[k:k + n * 600].reshape(-1, n)
        p = np.abs(np.fft.rfft(part * w)) ** 2
        b = 10 * np.log10(np.stack([p[:, i].mean(axis=1) for i in pick], axis=1) + 1e-9)
        loud.append(10 * np.log10((part ** 2).mean(axis=1) + 1e-10))
        out.append(b - b.mean(axis=1, keepdims=True))
    return np.concatenate(out).astype(np.float32), np.concatenate(loud).astype(np.float32)


def smooth(x, s=SMOOTH_S):
    """The mean over s seconds around every moment (gaps left out)."""
    k = max(1, int(round(s * FPS)))
    ok = np.isfinite(x)
    c = np.ones(k)
    top = np.convolve(np.where(ok, x, 0.0), c, 'same')
    return top / np.maximum(np.convolve(ok.astype(float), c, 'same'), 1e-6)


def as_long(x, n, fill=0.0):
    out = np.full((n, *x.shape[1:]), fill, np.float32)
    out[:min(n, len(x))] = x[:n]
    return out


def mouths(m1, m2, talk):
    """Which mouth moves more, -1 (the second one's) to 1 (the first one's): each against its own calm and its own talking."""
    out = []
    for m in (m1, m2):
        s = smooth(np.log1p(m))
        v = s[talk & np.isfinite(s)]
        if len(v) < 20:
            return None
        lo, hi = np.percentile(v, [10, 90])
        out.append((s - lo) / max(1e-3, hi - lo))
    return np.clip(out[0] - out[1], -1, 1)


def voices(b, clear, talk):
    """What the clear moments teach: a score like `mouths` from the sound alone, and how often it agrees with them. b: `bands`,
    clear: 1 / -1 / 0 (who talks for sure, 0: not clear)."""
    x = np.stack([smooth(b[:, k]) for k in range(b.shape[1])] + [np.sqrt(np.maximum(0, smooth(b[:, k] ** 2) - smooth(b[:, k]) ** 2))
                                                                 for k in range(b.shape[1])], axis=1)
    who = np.flatnonzero(talk & (clear != 0))
    if min(int((clear[who] == 1).sum()), int((clear[who] == -1).sum())) < 40:
        return np.zeros(len(b)), 0.0
    x = (x - x[talk].mean(axis=0)) / (x[talk].std(axis=0) + 1e-6)

    def teach(rows):
        a, c = x[rows][clear[rows] == 1], x[rows][clear[rows] == -1]
        if min(len(a), len(c)) < 15:
            return None
        cov = np.cov(a.T) + np.cov(c.T)
        w = np.linalg.solve(cov + 0.5 * np.trace(cov) / len(cov) * np.eye(len(cov)), a.mean(axis=0) - c.mean(axis=0))
        s = x @ w
        mid = (s[rows][clear[rows] == 1].mean() + s[rows][clear[rows] == -1].mean()) / 2
        return (s - mid) / (s[talk].std() + 1e-6)
    part = (who // (20 * FPS)) % 2                      # (taught on every other 20 seconds, checked on the rest)
    agree = []
    for k in (0, 1):
        s = teach(who[part != k])
        if s is not None and (part == k).any():
            rows = who[part == k]
            agree += [np.mean(np.sign(s[rows][clear[rows] == c]) == c) for c in (1, -1) if (clear[rows] == c).any()]
    s = teach(who)
    return (np.clip(s / 1.5, -1, 1), float(np.mean(agree))) if s is not None and agree else (np.zeros(len(b)), 0.0)


def path_of(score, talk):
    """Who talks at every moment, 1 or 2, from a score (1: surely the first, -1: surely the second): changes only when the signs are
    clear for about a second (the cheapest way through)."""
    e = np.where(talk, 1.5 * score, 0.0)
    cost = np.zeros((len(e), 2))
    back = np.zeros((len(e), 2), int)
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
    tog, main = pj['together'], pj['sources'][0]
    st = [Path(p).stat() for p in (main['path'], tog['second']['path'])]
    return [TALK_V, *[f'{s.st_size}-{int(s.st_mtime)}' for s in st], round(tog['shift'], 4), round(tog['speed'], 7)]


def run(pdir, pj, quiet=False):
    """What both recordings show and sound like, once (alongside/talk.npz): the mouths and looks 10 times a second in the first
    recording's time, the voice's shape, and who is louder in their own microphone."""
    from . import alongside
    import soundfile as sf
    d = Path(pdir) / 'alongside'
    d.mkdir(parents=True, exist_ok=True)
    f, key = d / 'talk.npz', _key(pj)
    if f.exists() and (load_json(d / 'talk.json', {}) or {}).get('key') == key:
        with np.load(str(f)) as z:
            return {k: z[k] for k in z.files}
    tog, main = pj['together'], pj['sources'][0]
    n = int(np.ceil(float(main.get('file_duration') or main['duration']) * FPS))
    if not quiet:
        print('-> who talks when: the mouths, the looks and the voices of both ...', flush=True)
    m1, l1, s1 = faces_moving(main['path'])
    m2, l2, s2 = faces_moving(tog['second']['path'])
    at = np.round(((np.arange(n) + 0.5) / FPS - tog['shift']) * tog['speed'] * FPS - 0.5).astype(int)      # the second one's picture there
    ok = (at >= 0) & (at < len(m2))
    m2b, l2b = np.full(n, np.nan, np.float32), np.zeros((n, 2), np.float32)
    m2b[ok], l2b[ok] = m2[at[ok]], l2[at[ok]]
    x, _ = sf.read(str(Path(pdir) / 'audio16k.wav'), dtype='float32')
    b, loud = bands(x if x.ndim == 1 else x[:, 0])
    del x
    e = np.full((n, 2), -90.0, np.float32)
    if (tog.get('mics') or {}).get('apart_db', 0) >= alongside.FAR_DB:
        e[:, 0] = as_long(bands(alongside.decode(main['path'], main.get('mic_track')))[1], n, -90)
        v = bands(alongside.decode(tog['second']['path'], tog['second'].get('mic_track')))[1]
        ok = (at >= 0) & (at < len(v))
        e[ok, 1] = v[at[ok]]
    got = {'m1': as_long(m1, n, np.nan), 'm2': m2b, 'l1': as_long(l1, n), 'l2': l2b, 'b': as_long(b, n), 'loud': as_long(loud, n, -90), 'mics': e,
           'faces': np.array([s1, s2], np.float32)}
    np.savez_compressed(str(f), **got)
    save_json(d / 'talk.json', {'key': key, 'faces': [round(s1, 2), round(s2, 2)]})
    return got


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


def who_talks(got, words):
    """(who: 1 | 2 every tenth of a second, talk: somebody talks, both: both at once, how: in words) or None when nobody can tell."""
    talk = talking(got, words)
    e = got['mics']
    if (e > -89).any():
        a, b = e[:, 0], e[:, 1]
        even = float(np.percentile(a, 95) - np.percentile(b, 95))
        d = smooth(a - b - even, 0.4)
        both = np.minimum(a - even, b) > np.percentile(b, 95) - 14
        both &= np.abs(d) < 4
        return path_of(np.clip(d / 5, -1, 1), talk), talk, both, 'each has a microphone'
    none = np.zeros(len(talk), bool)
    if min(got['faces']) < 0.4:
        return None
    m = mouths(got['m1'], got['m2'], talk)
    if m is None:
        return None
    score, how = m, 'whose mouth moves'
    for _ in range(3):                                  # the clear moments teach the voices, the voices make more moments clear
        v = np.abs(score[talk])
        if not len(v):
            return None
        hi = max(0.25, float(np.percentile(v, 60)))
        clear = np.where(score >= hi, 1, np.where(score <= -hi, -1, 0))
        s, agree = voices(got['b'], clear, talk)
        if agree < CLEAR:
            break
        score, how = np.clip(0.5 * m + min(1.0, 1.6 * agree - 0.6) * s, -1, 1), f'whose mouth moves and whose voice it is ({agree:.0%} clear)'
    return path_of(score, talk), talk, none, how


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
    from .arrange import order_words
    total, names = int(timeline['frames']), timeline['together']['names']
    side = [{'f0': 0, 'f1': total, 'view': 'both', 'why': 'who talks could not be told: both, all the way'}]
    pj = load_json(Path(pdir) / 'project.json', {}) or {}
    if not pj.get('sources') or not Path(pj['sources'][0]['path']).is_file() or not Path(tog['second']['path']).is_file():
        return [{**side[0], 'view': 'first', 'why': ''}]
    got = run(pdir, pj)
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    told = who_talks(got, words)
    if not told:
        print('   ! nobody can tell who talks here (a face is not seen well enough, and there is one microphone for both): both are '
              f'side by side all the way. Say who when: python run.py views {Path(pdir).name} --show "0:10-0:30={names[0]}"', flush=True)
        return side
    who, talk, both, how = told
    print(f'   who talks: from {how}', flush=True)
    rows = turns(who, talk, words, listens_only(order_words(ROOT / 'data' / 'look_words.txt')))
    laughs = [(a, b) for a, b in _laughs(pdir) if b - a >= LAUGH_S]
    return views(rows, laughs, [(a / FPS, b / FPS) for a, b in runs(both) if b - a >= BOTH_S * FPS], (looks(got['l1']), looks(got['l2'])),
                 timeline, names, fps, base)


def _laughs(pdir):
    return [(float(x['s']), float(x['e'])) if isinstance(x, dict) else (float(x[0]), float(x[1]))
            for x in (load_json(Path(pdir) / 'sounds.json', {}) or {}).get('laughter') or []]


def views(rows, laughs, at_once, faces, timeline, names, fps, base):
    """The views from the turns [(from, to, 1 | 2)] (seconds of the first recording), the laughs, both at once and the looks."""
    total = int(timeline['frames'])
    what = np.zeros(total, int)                         # 1, 2: who talks; 3 ...: both, and why
    why = {1: f'{names[0]} talks', 2: f'{names[1]} talks', 3: 'both laugh', 4: 'both talk at once', 5: 'they answer each other quickly',
           6: 'the start: both of them', 7: 'the end: both of them', 0: ''}
    quick = []
    for k in range(len(rows) - QUICK[0] + 1):
        if rows[k + QUICK[0] - 1][0] - rows[k][0] <= QUICK[1]:
            quick.append((rows[k][0], rows[k + QUICK[0] - 1][1]))
    raw = np.zeros(total)
    for it in timeline['tracks']['V1']:
        raw[it['rec_f']:it['rec_f'] + it['len_f']] = float(it['src_in']) + np.arange(it['len_f']) / fps
    starts = np.array([r[0] for r in rows] or [0.0])
    k = np.clip(np.searchsorted(starts, raw - AFTER_S, 'right') - 1, 0, None)
    what[:] = np.array([r[2] for r in rows] or [1])[k]
    for n, spans in ((5, quick), (4, at_once), (3, laughs)):
        for a, b in spans:
            what[(raw >= a - (0.3 if n == 3 else 0)) & (raw <= b + (0.7 if n == 3 else 0.3))] = n
    open_f = int(OPEN_S * fps)
    if total > 5 * open_f:
        what[:open_f], what[-open_f:] = 6, 7
    edges = [0, *(np.flatnonzero(np.diff(what)) + 1).tolist(), total]
    out = [{'f0': a, 'f1': b, 'view': {1: 'first', 2: 'second'}.get(int(what[a]), 'both'), 'why': why[int(what[a])], 'strong': int(what[a]) in (3, 6, 7)}
           for a, b in zip(edges, edges[1:])]
    from .twoviews import HOLD_S, frames_of, settle, spans as there
    out = settle(out, int(round(HOLD_S * fps)))
    seen = sorted([(t, s, w, 1) for t, s, w in faces[0]] + [(t, s, w, 2) for t, s, w in faces[1]], key=lambda r: -r[1])
    used = []
    for t, _, word, p in seen:                          # the listener, for a moment, when their face says a lot
        at = frames_of(timeline, t - LOOK_S[0], t + LOOK_S[1])
        if len(at) != 1 or at[0][1] - at[0][0] < (sum(LOOK_S) - 0.2) * fps or any(abs(at[0][0] - u) < LOOK_APART_S * fps for u in used):
            continue
        a, b = at[0]
        c = next((c for c in out if c['f0'] + LOOK_EDGE_S * fps <= a and b + LOOK_EDGE_S * fps <= c['f1']), None)
        if not c or c.get('fixed') or c['view'] != ('second' if p == 1 else 'first') or p == 2 and not there(base, a, b, fps):
            continue
        used.append(a)
        out[out.index(c):out.index(c) + 1] = [{**c, 'f1': a}, {'f0': a, 'f1': b, 'view': 'first' if p == 1 else 'second',
                                                               'why': f'{names[p - 1]} {word} while {names[2 - p]} talks', 'fixed': True}, {**c, 'f0': b}]
    return out
