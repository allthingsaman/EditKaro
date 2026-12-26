"""EK-037: how an edited gaming video is edited, measured by code (`stylekinds.py` makes the card from it).

Everything here is counted in the pictures and the sound, nothing is guessed by a model that "watches" (docs/knowledge/gaming.md: one
called nearly every movement sudden, while the pictures of the same video show sudden, quick and slow ones). One look at every frame of
the video, small, and a second one around each moment:

  the player      `gamecam` finds the webcam; the face most often inside it is his. A face somewhere else counts only when it is the same
                  person (a character of the game was once counted as the player: never again)
  a large face    his face at least RISE times its usual height for RISE_S or longer. The room behind him in the webcam tells an edit from a
                  man who leans forward: it stays where it was when he only leans in
  how it came     the height in every frame around it, laid against EditKaro's own movements (facemoves.py): the seconds found are the ones
                  EditKaro's movement needs to look the same. Two frames or less: a jump; up to GLIDE_S: a glide; longer: a creep
  what grew       the game beside him, before and after: the whole picture, or only his webcam (said in the card, it changes nothing)
  what was before a fail on the screen, a scream, a laugh, something loud, up to BEFORE_S earlier
  the game closer the whole picture is larger from one frame to the next, his webcam moved with it (the game's own camera never moves that),
                  and his face is not the point. (A slow one, or the game alone, can't be told from the game's own camera: not counted)
  black, grey,    the whole picture with his webcam in it: the game alone can't do that, so an editor did
  stopped
  candidates      a picture that fills the screen without his webcam (a meme? a cutscene?), words that come and go (a joke? the game's?):
                  code can't tell, a helper looks at them and says so (labels.json)

Not measured: the editor's sounds (nobody can tell them from the game's own by code).
"""
import subprocess
from pathlib import Path

import numpy as np

from . import card as hw
from .common import save_json

V = 1
WIDE = 854                     # the pictures are read at most this wide
LOOK_S = 0.2                   # faces are looked for this often ...
READ_S = 1.0                   # ... and words on the screen
FIRST_LOOKS = 48               # pictures looked at first: where he sits, who he is
FACE_LEAST = 0.03              # a face smaller than this share of the height is left out
RISE, RISE_S = 1.25, 0.4       # his face this much larger than usual, this long: a moment
RISE_ONLY = 1.45               # ... this much, when nothing behind him stands still (then leaning in can't be told from an edit)
HOLE_S = 0.6                   # not seen for this long inside it: the same moment
LONGEST_S = 12.0               # larger for longer than this: another way his webcam is laid, no moment
LIKE_HIM = 0.30                # a face elsewhere is his from this likeness on (SFace says 0.36 for good pictures; this one is small)
JUMP_FRAMES, GLIDE_S = 2, 0.6
SEEN_LEAST = 0.6               # his face found in fewer looks than this: a larger download is worth it
AROUND_S = 20.0                # his usual height is taken from the looks this near (he sits closer after an hour)
BEFORE_S, AFTER_S = 1.5, 0.5   # what brought it: heard this long before it, or this short after its start
FAIL_BEFORE, FAIL_AFTER = 6.0, 4.0        # a fail screen this near belongs to it (gaming.FAIL_FROM, facemoves.offer)
LOUDER_DB = 8.0
STEP_ON = 1.08                 # the game closer from one frame to the next, by at least this
STEP_BACK_S = 10.0             # ... and back within this long
CAM_JUMPS = 12.0               # his webcam's place changed this much in one frame (0-255): the picture was moved or cut, he did not do that
BLACK_ON, BLACK_S = 26.0, (0.12, 4.0)     # (black is 16 in a video's own numbers)
GREY_ON, GREY_S = 2.5, (0.3, 8.0)
STOP_ON, STOP_CAM, STOP_S = 0.12, 0.05, (0.4, 6.0)      # (a living webcam is never this still, a game's menu is)
CUTAWAY_S = (0.4, 6.0)
TEXT_S = 5.0                   # words that stay longer belong to the screen
TEXT_HIGH = 0.035              # smaller ones too
CANDIDATES = 40                # at most this many for the helper to look at
SOUNDS = {'laugh': [13, 15, 16, 17, 18], 'scream': [6, 9, 11]}        # YAMNet (checked 26 Dec 2026: Laughter .. Chuckle; Shout, Yell, Screaming)
SOUND_ON = {'laugh': 0.3, 'scream': 0.35}


# ---------------------------------------------------------------- the pictures

def frames(path, fps, w, h, a=0.0, dur=None):
    """(second, the picture as YUV 4:2:0, h * 3 / 2 rows of w) of every frame."""
    p = subprocess.Popen(['ffmpeg', '-v', 'error', *(['-ss', f'{a:.4f}'] if a > 0 else []), *(['-t', f'{dur:.4f}'] if dur else []), '-i', str(path), '-an',
                          '-vf', f'fps={fps},scale={w}:{h}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, bufsize=w * h * 6)
    size, k = w * h * 3 // 2, 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield a + k / float(fps), np.frombuffer(buf, np.uint8).reshape(h * 3 // 2, w)
            k += 1
    finally:
        p.stdout.close()
        p.wait()


def bgr(yuv):
    import cv2
    return cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR_I420)


def size_of(info):
    """(width, height) the pictures are read at: as they are, at most WIDE wide, both even."""
    k = min(1.0, WIDE / info['width'])
    return int(info['width'] * k) // 2 * 2, int(info['height'] * k) // 2 * 2


def moved(a, b, out=()):
    """How picture b (grey) differs from picture a when it is the same view, only closer or moved: {'s': scale, 'at': the point (x, y as
    shares) that stayed, 'sure': the share of the points that agree}, or None when it is another view. out: boxes left out (shares)."""
    import cv2
    h, w = a.shape[:2]
    mask = np.full((h, w), 255, np.uint8)
    for x0, y0, x1, y1 in out:
        mask[max(0, int(y0 * h)):max(0, int(y1 * h)), max(0, int(x0 * w)):max(0, int(x1 * w))] = 0
    orb = cv2.ORB_create(1000, fastThreshold=7)
    ka, da = orb.detectAndCompute(a, mask)
    kb, db = orb.detectAndCompute(b, None)
    if da is None or db is None or len(ka) < 15 or len(kb) < 15:
        return None
    m = [x for x in cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db) if x.distance < 50]
    if len(m) < 15:
        return None
    pa, pb = np.float32([ka[x.queryIdx].pt for x in m]), np.float32([kb[x.trainIdx].pt for x in m])
    M, ok = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=2.0, maxIters=3000)
    if M is None or ok is None or int(ok.sum()) < 15:
        return None
    s, sure = float(np.hypot(M[0, 0], M[1, 0])), float(ok.sum()) / len(m)
    if abs(np.degrees(np.arctan2(M[1, 0], M[0, 0]))) > 1.5 or sure < 0.15 or not 0.3 < s < 3.5:
        return None
    at = (float(M[0, 2] / (1 - s) / w), float(M[1, 2] / (1 - s) / h)) if abs(s - 1) > 0.03 else None
    return {'s': s, 'at': at, 'sure': sure}


# ---------------------------------------------------------------- the player

def player(path, duration, W, H, find, prints):
    """{'cam': his webcam (shares x0, y0, x1, y1), 'sure': a part of it that is never the game, 'shape', 'face': (cx, cy, height) at rest, 'print'}, or
    None without a face that stays."""
    import cv2
    from . import gamecam, vision
    pics = [cv2.resize(p, (W, H), interpolation=cv2.INTER_AREA) for p in gamecam.pictures(path, duration, FIRST_LOOKS)]
    if len(pics) < 6:
        return None
    per = [[f for f in find(p) if f[2] >= FACE_LEAST] for p in pics]
    cam, _ = gamecam.find_webcam(pics, lambda img, *_: find(img))
    steady = None
    if cam:
        box = (cam['x'] / W, cam['y'] / H, (cam['x'] + cam['w']) / W, (cam['y'] + cam['h']) / H)
        inside = [(k, f) for k, fs in enumerate(per) for f in fs if box[0] <= f[0] <= box[2] and box[1] <= f[1] <= box[3] and f[2] < 0.95 * (box[3] - box[1])]
        if len(inside) >= 4:
            steady = tuple(float(v) for v in np.median([f[:3] for _, f in inside], axis=0))
    if not steady:
        got = gamecam.steady_face([[(f[0] * W, f[1] * H, f[2] * H) for f in fs] for fs in per], W)
        if not got or got[2] / H > gamecam.SMALL_FACE:
            return None
        steady, fh = (got[0] / W, got[1] / H, got[2] / H), got[2]
        box = (max(0.0, (got[0] - 1.5 * fh) / W), max(0.0, (got[1] - 1.3 * fh) / H), min(1.0, (got[0] + 1.5 * fh) / W), min(1.0, (got[1] + 2.0 * fh) / H))
        cam = None
    got = [p for k, fs in enumerate(per) for f in fs if near(f, steady) and (p := prints(pics[k], f)) is not None]
    his = None
    if got:
        gids = vision.groups(got, 0.35)
        most = max(set(gids), key=gids.count)
        his = np.sum([p for p, g in zip(got, gids) if g == most], axis=0)
        his = his / (np.linalg.norm(his) or 1)
    (cx, cy, fh), across = steady, steady[2] * H / W     # (without a border the box is a guess with some of the game in it: only his face is sure)
    sure = box if cam else (max(0.0, cx - 0.6 * across), max(0.0, cy - 0.6 * fh), min(1.0, cx + 0.6 * across), min(1.0, cy + 0.6 * fh))
    return {'cam': box, 'sure': sure, 'border': bool(cam), 'shape': (cam or {}).get('shape'), 'face': steady, 'print': his}


def near(face, rest, much=1.0):
    """Is this face where he sits, and about as large as usual?"""
    return abs(face[0] - rest[0]) < 0.6 * rest[2] * much and abs(face[1] - rest[1]) < 0.7 * rest[2] * much and 0.6 * rest[2] < face[2] < 1.2 * rest[2]


# ---------------------------------------------------------------- one look at every frame

def watch(path, fps, W, H, who, find, prints, read):
    """What every frame says: {'lum', 'col', 'diff' (how bright, how coloured, how different from the one before: a number a frame) and the same of
    his webcam (`sure`), 'camlum', 'camcol', 'camd'; 'steps': [(second, scale, point)], 'looks': [{'t', 'faces': [(cx, cy, height, likeness or
    None)], 'mini'}], 'lines': [(second, [(text, box)])]}."""
    import cv2
    lum, col, diff, camlum, camcol, camd, steps, looks, lines = [], [], [], [], [], [], [], [], []
    every, reads = max(1, round(LOOK_S * fps)), max(1, round(READ_S * fps))
    cam = who['cam'] if who else None
    sw, sh = 160, max(2, round(160 * H / W))
    last = last_small = last_him = None

    def pixels(b):
        return slice(int(b[1] * H), max(int(b[3] * H), int(b[1] * H) + 8)), slice(int(b[0] * W), max(int(b[2] * W), int(b[0] * W) + 8))
    if cam:
        all_, sure = pixels(cam), pixels(who['sure'])
        half = tuple(slice(s.start // 2, s.stop // 2) for s in sure)
    for k, (t, yuv) in enumerate(frames(path, fps, W, H)):
        y, uv = yuv[:H], yuv[H:]
        small = cv2.resize(y, (sw, sh), interpolation=cv2.INTER_AREA).astype(np.float32)
        lum.append(float(np.percentile(small, 98)))
        both = uv.reshape(2, H // 2, W // 2)             # (the two colours, one after the other)
        col.append(float(np.abs(both[:, ::4, ::4].astype(np.int16) - 128).mean()))
        him = cv2.resize(y[sure], (48, 36), interpolation=cv2.INTER_AREA).astype(np.float32) if cam else None
        camlum.append(float(np.percentile(him, 90)) if cam else 0.0)
        camcol.append(float(np.abs(both[(slice(None), *half)].astype(np.int16) - 128).mean()) if cam else 0.0)
        d = float(np.abs(small - last_small).mean()) if last_small is not None else 0.0
        diff.append(d)
        camd.append(float(np.abs(him - last_him).mean()) if cam and last_small is not None else 0.0)
        if last is not None and d > 4.0 and d > 2.5 * float(np.median(diff[-14:-1])):
            got = moved(last, y, [cam] if cam else ())
            steps.append((t, round(got['s'], 4) if got else None, got and got['at']))
        if k % every == 0:
            img, faces = bgr(yuv), []
            for f in [f for f in find(img) if f[2] >= FACE_LEAST][:5]:
                like = None
                if who and who['print'] is not None and not near(f, who['face']):
                    p = prints(img, f)
                    like = None if p is None else round(float(np.dot(p, who['print'])), 3)
                faces.append((round(f[0], 4), round(f[1], 4), round(f[2], 4), like))
            looks.append({'t': t, 'faces': faces, 'mini': cv2.resize(y[all_], (48, 36), interpolation=cv2.INTER_AREA) if cam else None})
            if read and k % reads < every:
                lines.append((t, read(img)))
        last, last_small, last_him = y, small, him
    return {'n': len(lum), 'lum': np.array(lum), 'col': np.array(col), 'diff': np.array(diff), 'camlum': np.array(camlum), 'camcol': np.array(camcol),
            'camd': np.array(camd), 'steps': steps, 'looks': looks, 'lines': lines}


# ---------------------------------------------------------------- his face: usual, larger

def track(looks, who):
    """His face at every look: [(height, cx, cy) or None], and his usual height around it."""
    rest, out = who['face'], []
    for x in looks:
        his = [f for f in x['faces'] if near(f, rest, 1.6) or f[3] is not None and f[3] >= LIKE_HIM or who['print'] is None and f[2] > rest[2]]
        out.append(max(((f[2], f[0], f[1]) for f in his), default=None))
    ts = np.array([x['t'] for x in looks])
    calm = np.array([f[0] if f and near((f[1], f[2], f[0]), rest, 1.6) else np.nan for f in out])
    base = np.full(len(out), rest[2])
    got = np.nonzero(np.isfinite(calm))[0]
    if len(got):
        for k in range(len(out)):
            a, b = np.searchsorted(ts[got], [ts[k] - AROUND_S, ts[k] + AROUND_S])
            if b - a >= 10:
                base[k] = float(np.median(calm[got[a:b]]))
    return out, base


def behind_him(looks, his, base):
    """(score a look: how much the room behind him in the webcam's place has changed, the level from which it is not there any more), or (None,
    None) when nothing in the webcam stands still (a cut-out player over the game)."""
    minis = [x['mini'] for x in looks]
    if not minis or minis[0] is None:
        return None, None
    M = np.stack(minis).astype(np.float32)
    calm = [k for k, f in enumerate(his) if f and f[0] < 1.12 * base[k]]
    if len(calm) < 12:
        return None, None
    ref = np.median(M[calm[::max(1, len(calm) // 400)]], axis=0)
    spread = np.median(np.abs(M[calm[::max(1, len(calm) // 400)]] - ref), axis=0)
    still = spread <= min(6.0, max(1.5, float(np.percentile(spread, 35))))
    if still.mean() < 0.1:
        return None, None
    score = np.median(np.abs(M[:, still] - ref[still]), axis=1)
    return score, max(6.0, 4 * float(np.median(score[calm])))


def spells(looks, his, base, room, level, who):
    """[(first look, last look, 'large' | 'leans' | 'game')] of the stretches where his face is larger than usual: large by an edit, because he leans in,
    or because the picture came closer to something else in the game."""
    least = RISE if room is not None else RISE_ONLY
    big = [bool(f and f[0] >= least * base[k]) for k, f in enumerate(his)]
    hole, out, k = int(HOLE_S / LOOK_S), [], 0
    while k < len(big):
        if not big[k]:
            k += 1
            continue
        a = last = k
        while k < len(big) and k - last <= hole:
            last = k if big[k] else last
            k += 1
        n = last - a + 1
        if n * LOOK_S < RISE_S or n * LOOK_S > LONGEST_S:
            continue
        inside = [i for i in range(a, last + 1) if his[i] and big[i]]
        if room is not None and np.median(room[inside]) < level:
            out.append((a, last, 'leans'))
            continue
        cx, cy = float(np.median([his[i][1] for i in inside])), float(np.median([his[i][2] for i in inside]))
        r = who['face']
        out.append((a, last, 'game' if np.hypot(cx - 0.5, cy - 0.5) > np.hypot(r[0] - 0.5, r[1] - 0.5) + 0.04 else 'large'))
    return out


# ---------------------------------------------------------------- how it came

def _cubic(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x < 0.5, 4 * x ** 3, 1 - (2 - 2 * x) ** 3 / 2)


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def ramp(ts, hs, fps, shape):
    """(when it starts, how long it takes, how many times as large at its end) of the rise in the heights hs, as a movement of this shape; None without
    enough of them. Every start and every length is tried."""
    ts, z = np.asarray(ts, float), np.log(np.asarray(hs, float))
    if len(ts) < 8:
        return None
    z = np.array([np.median(z[max(0, k - 1):k + 2]) for k in range(len(z))])
    lengths = sorted({max(1, round(1.09 ** k)) for k in range(int(np.log(4.2 * fps) / np.log(1.09)) + 1)})
    keep = np.ones(len(ts), bool)
    best = None
    for _ in range(2):                                  # (once more without the frames that are far off: a face read wrongly)
        t, v, best = ts[keep], z[keep], None
        starts = np.arange(t[0] - 1 / fps, t[-1], 1 / fps)
        for n in lengths:
            E = shape((t[None, :] - starts[:, None]) * fps / n)
            em, vm = E.mean(1, keepdims=True), v.mean()
            var = ((E - em) ** 2).sum(1)
            b = ((E - em) * (v - vm)).sum(1) / np.maximum(var, 1e-9)
            err = (((E - em) * b[:, None] - (v - vm)) ** 2).sum(1)
            err[(var < 1e-6) | (b <= 0)] = np.inf
            k = int(np.argmin(err))
            if best is None or err[k] < best[0] * 0.999:
                best = (float(err[k]), float(starts[k]), n, float(b[k]), float(vm - b[k] * em[k, 0]))
        if not np.isfinite(best[0]):
            return None
        off = np.abs(best[4] + best[3] * shape((ts - best[1]) * fps / best[2]) - z)
        keep = off <= max(0.06, 3 * float(np.median(off)))
        if keep.sum() < 8:
            break
    return best[1], best[2] / fps, float(np.exp(best[3]))


def movement(ts, hs, fps):
    """{'t', 's': seconds, 'times', 'how'} of a rise: laid against a glide, and against a creep when it is slower than a glide."""
    got = ramp(ts, hs, fps, _cubic)
    if got and got[1] > GLIDE_S:
        got = ramp(ts, hs, fps, _smooth) or got
    if not got:
        return None
    n = round(got[1] * fps)
    return {'t': got[0], 's': got[1], 'times': got[2], 'how': 'jump' if n <= JUMP_FRAMES else 'glide' if got[1] <= GLIDE_S else 'creep'}


def closely(path, fps, W, H, who, looks, his, base, spell, before, after, find):
    """Every frame around one large face: {'t', 'end', 'from', 'to', 'times', 'in', 'in_s', 'out', 'out_s', 'grew'}, or None when it can't be read. before,
    after: the seconds its neighbours end and begin."""
    import cv2
    a, b, _ = spell
    inside = [i for i in range(a, b + 1) if his[i]]
    ta, tb = looks[a]['t'], looks[b]['t']
    rh, rest = float(np.median(base[a:b + 1])), who['face']
    top = max(inside, key=lambda i: his[i][0])
    large = his[top]
    calm = next((looks[i]['t'] for i in range(a - 1, -1, -1) if his[i] and his[i][0] < 1.06 * base[i]), ta)
    lo, hi = max(0.0, before + 0.05, ta - 3.6, calm - 0.9), min(after - 0.05, tb + 1.6)
    full = [looks[i]['t'] for i in inside if his[i][0] >= rh + 0.9 * (large[0] - rh)]
    dull = (full[0] + 1.2, full[-1] - 1.2)              # (while it only stays large nothing is to be measured)
    ts, hs, greys, some = [], [], [], []

    def expected(h):
        u = (h - rh) / max(1e-6, large[0] - rh)
        return rest[0] + u * (large[1] - rest[0]), rest[1] + u * (large[2] - rest[1])
    for t, yuv in frames(path, fps, W, H, lo, hi - lo):
        if ta <= t <= tb and (not some or t - some[-1][0] >= LOOK_S - 1e-3):
            some.append((t, yuv.copy()))
        if dull[0] < t < dull[1]:
            continue
        greys.append((t, cv2.resize(yuv[:H], (W // 2, H // 2), interpolation=cv2.INTER_AREA)))
        got = [(abs(f[0] - e[0]) + abs(f[1] - e[1]), f[2]) for f in find(bgr(yuv)) if f[2] >= FACE_LEAST for e in [expected(f[2])]]
        far, h = min(got, default=(1.0, 0.0))
        if far < 0.14 and h > 0.6 * rh:
            ts.append(t)
            hs.append(h)
    if len(ts) < 8:
        return None
    ts, hs = np.array(ts), np.array(hs)
    calm = np.array([np.median(hs[max(0, k - 2):k + 3]) for k in range(len(hs))])
    mid = (ts >= ta - 0.3) & (ts <= tb + 0.3)
    if not mid.any():
        return None
    high = ts[mid & (calm >= rh + 0.93 * (np.percentile(calm[mid], 95) - rh))]
    up, down = ts <= min(high[-1], high[0] + 1.2), ts >= max(high[0], high[-1] - 0.8)
    came = movement(ts[up], hs[up], fps)
    went = movement(-ts[down][::-1], hs[down][::-1], fps) if ts[-1] > tb else None
    if not came or came['times'] < 1.1:
        return None
    came['times'] = how_large(came, [x for x in some if high[0] <= x[0] <= high[-1]], ts, hs, rh, expected, find)
    if came['times'] < 1.1:                             # (measured well he was never larger)
        return None
    out = {'t': round(came['t'], 3), 'end': round(-went['t'], 3) if went and went['times'] > 1.1 else round(tb + LOOK_S, 3), 'from': round(rh, 4),
           'to': round(rh * came['times'], 4), 'times': round(came['times'], 3), 'in': came['how'], 'in_s': round(came['s'], 3),
           'out': went['how'] if went and went['times'] > 1.1 else None, 'out_s': round(went['s'], 3) if went and went['times'] > 1.1 else None}
    out['grew'] = grew(greys, out['t'], out['t'] + out['in_s'], who['cam'], out['times'])
    return out if out['end'] - out['t'] >= 0.3 else None


def how_large(came, some, ts, hs, rh, expected, find):
    """How many times as large he is at the end of the movement. The face finder says a little too much for a large face (measured 26 Dec 2026: 2.0
    times read as 2.2), so a few of the large pictures are made small again by what was found, and his face is measured at its usual size."""
    import cv2
    times, done = came['times'], came['t'] + came['s']
    was = hs[(ts >= came['t'] - 0.7) & (ts < came['t'])]
    was, more = float(np.median(was)) if len(was) >= 5 else rh, []
    some = [x for x in some if x[0] >= done - 0.02] or some[-3:]
    for t, yuv in sorted(some, key=lambda x: abs(x[0] - done - 0.3))[:5]:
        img = bgr(yuv)
        H, W = img.shape[:2]
        w, h = round(W / times), round(H / times)
        page = np.full_like(img, 96)
        page[:h, :w] = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
        ex, ey = expected(was * times)
        got = [f[2] for f in find(page) if abs(f[0] * times - ex) + abs(f[1] * times - ey) < 0.14]
        if got:
            more.append(max(got) / was)
    fix = float(np.median(more)) if more else 1.0
    return times * fix if 0.7 < fix < 1.3 else times


def grew(greys, a, b, cam, times):
    """'picture' when the game beside him came closer with him, 'webcam' when only he did, else 'unsure': the way is gone in small steps, so the
    game's own movement between two of them is small."""
    near_ = [g for t, g in greys if a - 0.06 <= t <= b + 0.06]
    if len(near_) < 2:
        return 'unsure'
    pick = [near_[int(k)] for k in np.unique(np.linspace(0, len(near_) - 1, min(len(near_), 14)).round())]
    total, lost = 0.0, 0                                # (a step that can't be read adds nothing: then 'only his webcam' is never said)
    for x, y in zip(pick, pick[1:]):
        got = moved(x, y, [cam])
        total += np.log(got['s']) if got else 0.0
        lost += got is None
    part = total / np.log(times)
    return 'picture' if part >= 0.55 else 'webcam' if part <= 0.25 and not lost else 'unsure'


# ---------------------------------------------------------------- the rest of the picture

def runs(flags, fps, least, most):
    """[(second, seconds)] of the runs of true flags of this length."""
    out, k = [], 0
    while k < len(flags):
        if not flags[k]:
            k += 1
            continue
        a = k
        while k < len(flags) and flags[k]:
            k += 1
        if least - 1e-6 <= (k - a) / fps <= most:
            out.append((round(a / fps, 2), round((k - a) / fps, 2)))
    return out


def whole_picture(path, sig, fps, W, H):
    """(black, stopped, grey): the whole picture, his webcam too, was black, stood still, or lost its colour: [(second, seconds)]."""
    end = sig['n'] / fps

    def inside(rows):
        return [(t, s) for t, s in rows if t > 1.0 and t + s < end - 1.0]
    dark = (sig['lum'] < BLACK_ON) & (sig['camlum'] < BLACK_ON)
    black = inside(runs(dark, fps, *BLACK_S))
    still = inside(runs((sig['diff'] < STOP_ON) & (sig['camd'] < 4 * STOP_CAM) & ~dark, fps, *STOP_S))
    still = [(t, s) for t, s in still if sig['camd'][int(t * fps) + 1:int((t + s) * fps)].mean() < STOP_CAM]
    usual = float(np.median(sig['camcol']))              # (his webcam lost its colour too: a game's own grey screen leaves it as it is)
    grey = inside(runs((sig['col'] < GREY_ON) & (sig['camcol'] < 0.35 * usual) & ~dark, fps, *GREY_S)) if usual > GREY_ON else []
    running = []
    for t, s in grey:                                   # (a stopped picture may creep closer meanwhile: compared without that)
        if any(t < x + y and t + s > x for x, y in still):
            still = [(min(x, t), max(x + y, t + s) - min(x, t)) if t < x + y and t + s > x else (x, y) for x, y in still]
        elif stands_still(path, fps, W, H, t + 0.08, t + s - 0.08):
            still.append((t, s))
        else:
            running.append((t, s))
    return black, sorted((round(a, 2), round(b, 2)) for a, b in still), running


def stands_still(path, fps, W, H, a, b):
    """Is the picture at b still the one of a (closer or not)?"""
    from .shots import motion
    x, y = (next((bgr(yuv) for _, yuv in frames(path, fps, W, H, t, 0.5)), None) for t in (a, max(a + 0.1, b)))
    got = motion(x, y, max(0.1, b - a))
    return got['residual'] is not None and got['residual'] <= 1.5


def closer(sig, fps, taken, home):
    """[(second, seconds or None, scale)]: the whole picture closer from one frame to the next, his webcam with it, until his webcam is back in its
    place. taken: the stretches (a, b) his face is large, or the picture stood still (theirs). home(t): is his webcam in its place right after t? (It is
    while the game's own camera comes closer: 16 of those in one video, 26 Dec 2026.)"""
    out = []
    steps = [x for x in sig['steps'] if not any(a <= x[0] <= b for a, b in taken) and sig['camd'][int(round(x[0] * fps))] >= CAM_JUMPS]
    for k, (t, s, _) in enumerate(steps):
        if s is None or not STEP_ON <= s <= 2.5 or home(t) or out and out[-1][1] is not None and t < out[-1][0] + out[-1][1]:
            continue
        end = next((u for u, r, _ in steps[k + 1:] if u - t <= STEP_BACK_S and (r is None or r < 1 / 1.04) and home(u)), None)
        out.append((round(t, 2), round(end - t, 2) if end else None, round(s, 3)))
    return out


def cutaways(looks, his, room, level, sig, fps, busy):
    """[(second, seconds)] where a picture fills the screen and his webcam isn't there: it comes and goes with a cut."""
    if room is None:
        return []
    away = [f is None and room[k] >= level and not any(a <= looks[k]['t'] < b for a, b in busy) for k, f in enumerate(his)]
    cuts = [t for t, s, _ in sig['steps'] if s is None or not 0.94 < s < 1.06]
    out = []
    for t, s in runs(away, 1 / LOOK_S, CUTAWAY_S[0], CUTAWAY_S[1]):
        first = min((c for c in cuts if t - 0.35 <= c <= t + 0.15), key=lambda c: abs(c - t), default=None)
        last = min((c for c in cuts if t + s - 0.35 <= c <= t + s + 0.35), key=lambda c: abs(c - t - s), default=None)
        if first is not None and last is not None and last - first >= 0.3:
            out.append((round(first, 2), round(last - first, 2)))
    return out


def cuts_a_minute(sig, fps, busy):
    """How often the picture is cut, about: his webcam and the game jump in the same frame, once (the game's own picture changes all the time; busy: the
    stretches where the picture itself was moved, black or stopped)."""
    camd, diff = sig['camd'], sig['diff']
    if not camd.any():
        return None
    at, last = [], -10.0
    for t, s, _ in sig['steps']:
        k = int(round(t * fps))
        if k >= len(camd) - 2 or any(a - 0.15 <= t <= b + 0.15 for a, b in busy) or s is not None and not 0.94 < s < 1.06:
            continue
        beside = max(float(np.median(camd[max(0, k - 14):k])) if k else 0.0, float(camd[k - 1]), float(camd[k + 1]))
        if camd[k] > max(4.0, 3 * beside) and diff[k] > 4 and t - last > 0.25:
            at.append(t)
            last = t
    return round(len(at) / max(1e-6, len(camd) / fps / 60), 2)


def words_shown(lines, cam):
    """[(second, seconds, text, box)] of the words that come and go outside his webcam: not the ones that stay, small ones, or lines of one row where
    the text changes all the time (subtitles)."""
    from .gamecut import alike
    from .gamescan import plain
    out = []
    for t, got in lines:
        for text, box in got:
            p = plain(text)
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            if len(p.replace(' ', '')) < 3 or box[3] - box[1] < TEXT_HIGH or cam and cam[0] <= cx <= cam[2] and cam[1] <= cy <= cam[3]:
                continue
            old = next((o for o in reversed(out[-60:]) if t - o['last'] <= 2.2 * READ_S and abs((o['box'][1] + o['box'][3]) / 2 - cy) < 0.08 and alike(o['text'], text)), None)
            if old:
                old['last'] = t
            else:
                out.append({'t': t, 'last': t, 'text': text, 'box': box})
    rows = {}
    for o in out:
        rows.setdefault((round((o['box'][1] + o['box'][3]) / 2 / 0.05), round((o['box'][3] - o['box'][1]) / 0.02)), []).append(o)
    same = {id(o) for os in rows.values() if len({plain(o['text']) for o in os}) >= 15 for o in os}
    often = [o['text'] for o in out if o['last'] - o['t'] > TEXT_S]
    return [(round(o['t'], 2), round(o['last'] - o['t'] + READ_S, 2), o['text'], o['box']) for o in out if id(o) not in same and o['last'] - o['t'] <= TEXT_S
            and not any(alike(o['text'], x) for x in often)]


# ---------------------------------------------------------------- what brought it

def heard(wav, seconds):
    """[(a, b, 'laugh' | 'scream' | 'loud')] in the sound."""
    from . import sound
    out = []
    if not wav or not Path(wav).exists():
        return out
    try:
        times, sc = sound.class_scores(wav, SOUNDS)
    except Exception:                                   # noqa: BLE001 (without the sound model: only what is loud)
        times = None
    if times is not None:
        out += [(a, b, k) for k, on in SOUND_ON.items() for a, b, _ in sound.spans(times, sc[k], on, 0.0)]
    from .gamescan import FPS, loudness
    db = np.array(loudness(wav, int(seconds * FPS) + 1))
    for k in range(int(3 * FPS), len(db)):
        if db[k] - np.median(db[k - int(3 * FPS):k]) >= LOUDER_DB and db[k] > -40 and (not out or out[-1][2] != 'loud' or k / FPS - out[-1][0] > 1.0):
            out.append((k / FPS, k / FPS + 0.5, 'loud'))
    return sorted(out)


def fails_in(lines):
    """[second] of the fail screens (the words and the place `gamescan` knows)."""
    from .gamescan import read_screen
    out = []
    for t, got in lines:
        if got and read_screen(None, lambda _, got=got: got).get('fail') and (not out or t - out[-1] > 6.0):
            out.append(t)
    return out


def brought(m, sounds, fails):
    """What came just before a large face: 'fail', 'shock' (a scream), 'laugh', 'loud' or None."""
    if any(m['t'] - FAIL_BEFORE <= f <= m['end'] + FAIL_AFTER for f in fails):
        return 'fail'
    near_ = {k for a, b, k in sounds if a <= m['t'] + m['in_s'] + AFTER_S and b >= m['t'] - BEFORE_S}
    return next((name for k, name in (('scream', 'shock'), ('laugh', 'laugh'), ('loud', 'loud')) if k in near_), None)


# ---------------------------------------------------------------- one video

def measure(path, wav=None, find=None, prints=None, read=None, say=print):
    """All of it for one video: what `stylekinds` makes its lines from. find, prints, read: the models (the tests bring their own)."""
    from . import vision
    from .common import probe
    if find is None:
        def find(img):
            return vision.faces(img, FACE_LEAST)
        prints = vision.fingerprint
        read = vision.read_lines
    prints = prints or (lambda *_: None)
    info = probe(str(path))
    W, H = size_of(info)
    fps, seconds = min(60.0, round(float(info['fps']), 3)), float(info['duration'])
    if seconds > 3600:
        say(f'   ({seconds / 3600:.1f} hours long: this takes a while)')
    who = player(path, seconds, W, H, find, prints)
    say('   ' + ('his webcam found' if who and who['border'] else 'his face found, his webcam has no clear border' if who else 'NO player found: only the whole picture is measured')
        + '; every frame ...')
    sig = watch(path, fps, W, H, who, find, prints, read)
    seconds = sig['n'] / fps
    black, stopped, grey = whole_picture(path, sig, fps, W, H)
    out = {'v': V, 'kind': 'gaming', 'duration': round(seconds, 2), 'fps': fps, 'lines_high': info['height'], 'player': bool(who)}
    moments, leans, away, zooms, room, busy = [], [], [], [], None, []
    sounds, fails = heard(wav, seconds), fails_in(sig['lines'])
    if who:
        his, base = track(sig['looks'], who)
        room, level = behind_him(sig['looks'], his, base)
        found = spells(sig['looks'], his, base, room, level, who)
        # (a stopped picture counts only where he is seen: with his webcam out of the picture it can be the game's own menu)
        stopped = [(t, s) for t, s in stopped if any(f is not None for f in his[max(0, int(t / LOOK_S) - 1):int(t / LOOK_S) + 2])]
        ends = [(sig['looks'][a]['t'], sig['looks'][b]['t']) for a, b, _ in found]
        say(f"   his face {len([1 for f in his if f]) / max(1, len(his)):.0%} of the time; {len(found)} stretch(es) where it is larger: every frame around them ...")

        def one(k):
            if found[k][2] != 'large':
                return None
            before = ends[k - 1][1] if k else 0.0
            after = ends[k + 1][0] if k + 1 < len(ends) else seconds
            return closely(path, fps, W, H, who, sig['looks'], his, base, found[k], before, after, find)
        got = list(hw.together(one, range(len(found)), 3))
        for k, m in enumerate(got):
            if m and any(m['t'] < x + s and m['end'] > x for x, s in stopped):       # (a stopped picture that creeps to his face is that, not this)
                continue
            if m:
                moments.append({**m, 'before': brought(m, sounds, fails)})
        leans = [(round(a, 2), round(b - a, 2)) for (a, b), f in zip(ends, found) if f[2] == 'leans']
        taken = [(m['t'], m['end']) for m in moments]
        zooms = closer(sig, fps, [(a - 0.3, b + 0.3) for a, b in taken] + [(a - 0.05, a + s + 0.05) for a, s in stopped],
                       lambda t: room[min(len(room) - 1, int(t / LOOK_S) + 1)] < level) if room is not None else []
        busy = [(a, a + s) for a, s in (*black, *stopped, *grey)] + [(a, a + (s or 0.0)) for a, s, _ in zooms] + taken
        away = cutaways(sig['looks'], his, room, level, sig, fps, busy)
        out.update(seen=round(len([1 for f in his if f]) / max(1, len(his)), 3), face=[round(v, 4) for v in who['face']], webcam=[round(v, 4) for v in who['cam']],
                   border=who['border'], room=room is not None, not_read=sum(1 for f, m in zip(found, got) if f[2] == 'large' and not m))
    texts = words_shown(sig['lines'], who['cam'] if who else None)
    texts = sorted(sorted(texts, key=lambda x: x[3][1] - x[3][3])[:CANDIDATES])
    out.update(moments=[{'id': f'G{k}', **m} for k, m in enumerate(moments, 1)], leans=leans, closer=zooms, black=black, stopped=stopped, grey=grey,
               away=[(f'C{k}', *x) for k, x in enumerate(away[:CANDIDATES], 1)], texts=[(f'T{k}', *x) for k, x in enumerate(texts, 1)],
               cuts_per_min=cuts_a_minute(sig, fps, busy + [(m['end'] - (m['out_s'] or 0), m['end']) for m in moments]) if who else None, fails=[round(f, 1) for f in fails])
    return out


# ---------------------------------------------------------------- the numbers of one video

def numbers(doc, labels=None):
    """What one video says about each line of the card (stylekinds.LINES): {name: {'count': how many, 'minutes': of how many minutes} |
    {'values': [...]} | {'which': {movement: how many}}}; a line that isn't there wasn't measured. labels: what the helper saw."""
    lab, minutes = labels or {}, doc['duration'] / 60
    no = {k for k, v in (lab.get('moments') or {}).items() if str(v).lower() in ('no', 'false')}
    ms = [m for m in doc.get('moments') or [] if m['id'] not in no]
    fast = [m for m in ms if m['in'] != 'creep']
    out = {}
    if doc.get('player'):                               # (without him in the picture the game's own black, stopped or grey screen looks the same)
        out.update({
            'fun_freeze': {'count': len(doc['stopped']), 'minutes': minutes}, 'fun_black': {'count': len(doc['black']), 'minutes': minutes},
            'freeze_s': {'values': [s for _, s in doc['stopped']]}, 'black_s': {'values': [s for _, s in doc['black']]},
            'face_per_min': {'count': len(ms), 'minutes': minutes},
            'face_apart_s': {'values': [round(b['t'] - a['t'], 2) for a, b in zip(ms, ms[1:])]},
            'face_s': {'values': [round(m['end'] - m['t'], 2) for m in fast]},
            'face_times': {'values': [m['times'] for m in ms if m['in'] != 'jump']},
            'jump_more': {'values': [m['times'] for m in ms if m['in'] == 'jump'], 'against': [m['times'] for m in ms if m['in'] != 'jump']},
            'glide_s': {'values': [m['in_s'] for m in ms if m['in'] == 'glide']},
            'out_s': {'values': [m['out_s'] for m in ms if m.get('out') == 'glide']},
            'creep_s': {'values': [m['in_s'] for m in ms if m['in'] == 'creep']}})
        if doc.get('room'):                             # (only a room that stands still behind him tells the picture's movement from the game's)
            out.update({'zoom_per_min': {'count': len(doc['closer']), 'minutes': minutes}, 'zoom_scale': {'values': [s for _, _, s in doc['closer']]}})
        for kind in ('laugh', 'shock', 'fail'):
            got = [m['in'] for m in ms if m.get('before') == kind]
            out[f'move_{kind}'] = {'which': {k: got.count(k) for k in ('jump', 'glide', 'creep') if got.count(k)}}
    if labels is not None:                              # (only somebody who looked can say what these are)
        away, texts = {x[0]: x[2] for x in doc.get('away') or []}, lab.get('texts') or {}
        memes = [k for k, v in (lab.get('pictures') or {}).items() if v == 'meme' and k in away]
        out['fun_meme'], out['meme_s'] = {'count': len(memes), 'minutes': minutes}, {'values': [away[k] for k in memes]}
        out['fun_joke'] = {'count': sum(1 for v in texts.values() if v == 'joke'), 'minutes': minutes}
    return out


def also(doc, labels=None):
    """What is said beside the lines and changes nothing."""
    ms = doc.get('moments') or []
    return {'grew': {k: sum(1 for m in ms if m['grew'] == k) for k in ('picture', 'webcam', 'unsure')}, 'moves': {k: sum(1 for m in ms if m['in'] == k) for k in ('jump', 'glide', 'creep')},
            'leans': len(doc.get('leans') or []), 'grey': len(doc.get('grey') or []), 'cuts_per_min': doc.get('cuts_per_min'), 'seen': doc.get('seen')}


def summed(extras):
    """`also` of every video in one."""
    out = {'leans': sum(x['leans'] for x in extras), 'grey': sum(x['grey'] for x in extras)}
    for part in ('grew', 'moves'):
        out[part] = {k: sum(x[part].get(k, 0) for x in extras) for k in extras[0][part]}
    cuts = [x['cuts_per_min'] for x in extras if x.get('cuts_per_min') is not None]
    return {**out, 'cuts_per_min': round(float(np.median(cuts)), 1) if cuts else None}


def also_words(x):
    """The line under the table."""
    if not x:
        return ''
    n, L = sum(x['moves'].values()), []
    if n:
        L.append(f"{n} large face{'s' if n != 1 else ''}: " + ', '.join(f'{v} {k}' for k, v in x['moves'].items() if v))
        L.append(f"the whole picture came closer {x['grew']['picture']} times, only the webcam {x['grew']['webcam']} times" + (f" ({x['grew']['unsure']} not clear)" if x['grew']['unsure'] else ''))
    if x['leans']:
        L.append(f"he leaned in himself {x['leans']} times (not counted)")
    if x['grey']:
        L.append(f"black and white {x['grey']} times")
    if x['cuts_per_min'] is not None:
        L.append(f"about {x['cuts_per_min']:g} cuts a minute (settings \"gaming_pace\")")
    return 'Also seen, it changes nothing: ' + '; '.join(L) + '.' if L else ''


# ---------------------------------------------------------------- what the helper gets

def packet(wd, path, doc, name):
    """input.txt and sheets/ for the helper: a row of pictures for every large face and every candidate. -> how many rows"""
    import shutil
    import cv2
    from .common import fmt_ts, imwrite, open_video
    wd = Path(wd)
    sheets = wd / 'sheets'
    shutil.rmtree(sheets, ignore_errors=True)
    sheets.mkdir(parents=True)
    w, h = 240, max(2, round(240 * 9 / 16))
    cap = open_video(path)
    pic = {}

    def at(t):
        if t not in pic:
            cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
            ok, img = cap.read()
            pic[t] = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA) if ok else np.zeros((h, w, 3), np.uint8)
        return pic[t]

    def sheet(rows, kind):
        made = []
        for n in range(0, len(rows), 10):
            page = []
            for head, ts in rows[n:n + 10]:
                bar = np.full((20, 5 * w, 3), 25, np.uint8)
                cv2.putText(bar, head.encode('ascii', 'replace').decode()[:120], (5, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (90, 220, 255), 1, cv2.LINE_AA)
                page += [bar, np.hstack([at(t) for t in ts])]
            made.append(f'sheets/{kind}-{n // 10 + 1:02d}.jpg')
            imwrite(wd / made[-1], np.vstack(page), [cv2.IMWRITE_JPEG_QUALITY, 82])
        return made
    L = [f"GAMING VIDEO {name}, {fmt_ts(doc['duration']).split('.')[0]}: how it is edited, measured by code. Say what code can't "
         '(.claude/agents/editkaro-style-analyst.md, "A gaming video").', '']
    G = [(f"{m['id']}  {fmt_ts(m['t'])}  {m['times']:.2f} times  {m['in']} {m['in_s']:.2f} s  {m['end'] - m['t']:.1f} s  before: {m['before'] or '-'}",
          [m['t'] - 0.3, m['t'] + m['in_s'] / 2, m['t'] + m['in_s'] + 0.05, (m['t'] + m['end']) / 2, m['end'] + 0.3]) for m in doc.get('moments') or []]
    if len(G) > CANDIDATES:                             # (enough to see whether code was right)
        G = G[::max(1, len(G) // CANDIDATES)][:CANDIDATES]
    C = [(f'{i}  {fmt_ts(t)}  {s:.1f} s', [t - 0.3, t + 0.1, t + s / 2, t + s - 0.1, t + s + 0.3]) for i, t, s in doc.get('away') or []]
    T = [(f'{i}  {fmt_ts(t)}  {s:.0f} s  "{text[:60]}"', [t - 1.2, t + 0.1, t + s / 2, t + s - 0.6, t + s + 0.8]) for i, t, s, text, _ in doc.get('texts') or []]
    for title, rows, kind in (('LARGE FACES (his face larger than usual by an edit; "no" when it is somebody else, or nothing was edited)', G, 'faces'),
                              ('PICTURES THAT FILL THE SCREEN WITHOUT HIS WEBCAM ("meme", "clip", "game", "other")', C, 'pictures'),
                              ('WORDS THAT COME AND GO ("joke", "title", "said", "game", "other")', T, 'texts')):
        L += [f'{title}: ' + (', '.join(sheet(rows, kind)) if rows else 'none')] + [f'  {head}' for head, _ in rows] + ['']
    cap.release()
    (wd / 'input.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
    return len(G) + len(C) + len(T)


PICTURES = ('meme', 'clip', 'game', 'other')
TEXTS = ('joke', 'title', 'said', 'game', 'other')


def wrong_labels(doc, labels):
    """What is wrong in a helper's labels.json: [words]."""
    out = []
    have = {'moments': {m['id'] for m in doc.get('moments') or []}, 'pictures': {x[0] for x in doc.get('away') or []}, 'texts': {x[0] for x in doc.get('texts') or []}}
    for part, ids in have.items():
        got = labels.get(part) or {}
        if not isinstance(got, dict):
            out.append(f'"{part}" must be {{"id": "word"}}')
            continue
        ok = {'moments': ('no', 'yes'), 'pictures': PICTURES, 'texts': TEXTS}[part]
        out += [f'{part}: there is no {k}' for k in got if k not in ids] + [f'{part} {k}: one of {", ".join(ok)}' for k, v in got.items() if k in ids and v not in ok]
        if part != 'moments' and ids - set(got):
            out.append(f"{part}: not looked at: {', '.join(sorted(ids - set(got), key=lambda x: int(x[1:])))}")
    return out


def one_video(wd, name, path, wav=None):
    """kind.json, input.txt and the sheets of one video. -> kind.json's content"""
    doc = measure(path, wav, say=lambda s: print(s, flush=True))          # (seen while it works, also in a file)
    save_json(Path(wd) / 'kind.json', doc)
    n = packet(wd, path, doc, name)
    print(f"   {len(doc['moments'])} large face(s) in {doc['duration'] / 60:.1f} min, {len(doc['closer'])} time(s) the game closer, {len(doc['black'])} black, "
          f"{len(doc['stopped'])} stopped; {len(doc['leans'])} time(s) he only leaned in; {n} row(s) for the helper")
    return doc


def main():
    """python -m editkaro.gamestyle <work folder> <name> <video>: one video in a process of its own (the models leave the memory after it)."""
    import sys
    wd, name, path = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    wav = wd / 'audio16k.wav'
    one_video(wd, name, path, wav if wav.exists() else None)


if __name__ == '__main__':
    main()
