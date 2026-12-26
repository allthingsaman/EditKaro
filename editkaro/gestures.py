"""Your face and hands (1.6.0): what code sees you do, ten times a second, for the reader and the effects.

    python run.py gestures <project>        measure (read runs it by itself) and print what it found

Until 1.6.0 the reader saw one picture of you per line, taken at the loudest word: a heart you made with your hands
for less than a second between two loud words was missed. Now code looks at your hands along every kept stretch of
your recording ten times a second (your expression five times) and finds:

    [hands: heart 0.6 s]        both hands curled into halves of a heart, the index tips touching
    [fists at chest 2.6 s]      two fists held at your chest (arms crossed, a salute)
    [thumbs up 1.1 s]           one hand, or "(both hands)"
    [hand on chest 1.8 s]       a flat hand resting low on your chest ("dil se"), not a hand that talks
    [hand on face 0.5 s]        a hand on your forehead or face
    [laughing face 0.6 s] [big smile] [surprised face]
Pointing and counting on fingers are left to the reader's pictures: from the front, a finger pointing at the camera
and one held up look alike to code.

A gesture counts only when it is held (HOLD_S), and every one is a hint for the reader, never an order. Where your
hands were goes with it (as shares of the picture), so an effect (hearts, love, a heartbeat: effects.py) comes out of
your hands.

The models (local, downloaded once into ~/.cache/editkaro/models; without one, that part is left out):
  - your hands: MediaPipe's hand models (Google, Apache 2.0) as the OpenCV model zoo converted them (Apache 2.0): a
    palm finder (4 MB) and the 21 points of each hand (4 MB), run with onnxruntime; the steps around them follow the
    zoo's demo (models/palm_detection_mediapipe, models/handpose_estimation_mediapipe);
  - your expression: HSEmotion's enet_b0_8_best_vgaf (EmotiEffLib, Apache 2.0, 16 MB); the expression part is
    copied from ClipKaro's clipper/reactions.py (same owner), with its tested thresholds.
Research: docs/research.md (section 23).
"""
import argparse
import subprocess
import time
from pathlib import Path

import numpy as np

from . import card as hw
from .common import load_json, project_dir, save_json

GESTURES_V = 1
SECONDS_PER_S = 0.2               # about this long per second of recording (5.5 minutes: about 2 minutes)
SAMPLE_FPS = 10.0                 # your hands, this often (a heart with both hands can last half a second, the fingers
EXPR_EVERY = 2                    # touching 0.2 s); your expression every 2nd picture (5 a second; ClipKaro reads 3)
GRAB_H = 720                      # frames are read at this height
PALM_IN, HAND_IN = 192, 224       # the two hand models' picture sizes
PALM_SCORE = 0.5                  # a palm at least this sure (the zoo's default)
HAND_SCORE = 0.8                  # a hand's 21 points at least this sure (the zoo's default)
NMS = 0.3
MAX_HANDS = 2
FACE_MIN = 0.05                   # faces smaller than this share of the picture's height are left out
BODY_UP, BODY_DOWN, BODY_WIDE = 0.8, 5.0, 3.2   # where your hands are looked for, in face heights: above the face's
                                  # top, below it, and to each side of its centre (more pixels for the palm finder)

# the expression (ClipKaro's reactions.py, tested there)
LABELS = ['anger', 'contempt', 'disgust', 'fear', 'happiness', 'neutral', 'sadness', 'surprise']
MARGIN = 0.12                     # the face crop is the face box grown by this share on each side
LAUGH_ON, SMILE_ON, SURPRISE_ON = 0.95, 0.85, 0.85   # happiness for a laughing face (a broad smile reaches 0.9:
                                  # ClipKaro), for a big smile; surprise (0.6 caught people mid-word: ClipKaro)
HIS_FACE = 0.6                    # a face smaller than this share of the video's usual face is not yours (a photo
                                  # on a screen behind you, a poster: in a test, a film star's photo on a screen read as happy)

# the gestures: rules on the 21 points, set on the owner's own recording (docs/research.md, section 23)
HOLD = {'heart': 0.3, 'fists at chest': 0.8, 'thumbs up': 0.4, 'hand on chest': 1.0, 'hand on face': 0.4,
        'laughing face': 0.4, 'big smile': 0.6, 'surprised face': 0.4}    # held at least this long (seconds)
FACES = ('laughing face', 'big smile', 'surprised face')
KINDS_LINE = ('hands: heart (both hands, fingertips touching), fists at chest (arms crossed, a salute), thumbs up, '
              'hand on chest, hand on face; laughing face, big smile, surprised face')
STRAIGHT, BENT, CURLED = 50, 70, 100   # a finger's bend (degrees): straight below, bent above, curled above
TOUCH = 0.35                      # two fingertips closer than this (face heights) touch
THUMB_LONG = 0.25                 # a thumbs up: the thumb stretched at least this long (a loose fist's: 0.17-0.23)
CHEST_DY, CHEST_STILL = 0.9, 1.0  # a hand on your chest: at least this far below your chin (face heights; hands
                                  # that talk are higher) and moving at most this much a second
GAP_S = 0.25                      # a moment goes on over one picture that missed it
OVERLAP_S = 0.3                   # a moment marks every line it overlaps this long

_ANCHORS = None


# ---------------------------------------------------------------- the models

def _session(name):
    from . import vision
    try:
        return vision._session(name)
    except Exception:
        return None


def anchors():
    """The palm finder's 2016 anchor points (MediaPipe's: a 24x24 grid with 2 each, a 12x12 grid with 6 each)."""
    global _ANCHORS
    if _ANCHORS is None:
        out = []
        for grid, per in ((24, 2), (12, 6)):
            for y in range(grid):
                for x in range(grid):
                    out += [[(x + .5) / grid, (y + .5) / grid]] * per
        _ANCHORS = np.array(out, np.float64)
    return _ANCHORS


def palms(img, sess=None):
    """[(score, box [x1, y1, x2, y2], 7 palm points (7, 2))] in the picture's pixels, surest first."""
    import cv2
    sess = sess or _session('palm')
    if sess is None:
        return []
    h, w = img.shape[:2]
    r = PALM_IN / max(h, w)
    nh, nw = max(1, int(h * r)), max(1, int(w * r))
    top, left = (PALM_IN - nh) // 2, (PALM_IN - nw) // 2
    x = cv2.copyMakeBorder(cv2.resize(img, (nw, nh)), top, PALM_IN - nh - top, left, PALM_IN - nw - left,
                           cv2.BORDER_CONSTANT, value=(0, 0, 0))
    x = cv2.cvtColor(x, cv2.COLOR_BGR2RGB).astype(np.float32)[None] / 255.0
    deltas, logits = sess.run(None, {sess.get_inputs()[0].name: x})
    score = 1 / (1 + np.exp(-logits[0, :, 0].astype(np.float64)))
    d = deltas[0].astype(np.float64) / PALM_IN
    a = anchors()
    scale = max(h, w)
    bias = np.array([left, top], np.float64) / r
    centre = (d[:, :2] + a) * scale - bias
    half = d[:, 2:4] * scale / 2
    boxes = np.concatenate([centre - half, centre + half], 1)
    pts = (d[:, 4:18].reshape(-1, 7, 2) + a[:, None, :]) * scale - bias
    idx = np.flatnonzero(score >= PALM_SCORE)
    if not len(idx):
        return []
    rects = [[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])] for b in boxes[idx]]
    keep = cv2.dnn.NMSBoxes(rects, score[idx].tolist(), PALM_SCORE, NMS)
    keep = [int(idx[int(k)]) for k in np.array(keep).reshape(-1)]
    return sorted([(float(score[k]), boxes[k], pts[k]) for k in keep], key=lambda p: -p[0])


def _crop_pad(img, box, for_rotation):
    """The zoo demo's crop around a palm box (shifted, enlarged, padded to a square)."""
    import cv2
    wh = box[1] - box[0]
    box = box + (np.array([0.0, 0.0]) if for_rotation else np.array([0.0, -0.4])) * wh
    centre = box.sum(0) / 2
    half = (box[1] - box[0]) * (4 if for_rotation else 3) / 2
    box = np.array([centre - half, centre + half]).astype(np.int32)
    box[:, 0] = np.clip(box[:, 0], 0, img.shape[1])
    box[:, 1] = np.clip(box[:, 1], 0, img.shape[0])
    img = img[box[0][1]:box[1][1], box[0][0]:box[1][0]]
    side = int(np.linalg.norm(img.shape[:2]) if for_rotation else max(img.shape[:2]))
    ph, pw = side - img.shape[0], side - img.shape[1]
    left, top = pw // 2, ph // 2
    img = cv2.copyMakeBorder(img, top, ph - top, left, pw - left, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    return img, box, box[0] - np.array([left, top])


def hand(img, palm, sess=None):
    """(21 points (21, 2) in the picture's pixels, sureness) of the hand at a palm, or None. The points: 0 the wrist;
    1-4 the thumb, 5-8 the index, 9-12 the middle, 13-16 the ring and 17-20 the little finger (tip last)."""
    import cv2
    sess = sess or _session('hand')
    if sess is None:
        return None
    _, box, pts = palm
    if img.size == 0:
        return None
    crop, pbox, bias = _crop_pad(img, np.array(box, np.float64).reshape(2, 2), True)
    if crop.size == 0:
        return None
    crop = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
    pbox = pbox - bias
    lm = np.array(pts, np.float64) - bias
    p1, p2 = lm[0], lm[2]                     # the palm's base and the middle finger's base: turn the hand upright
    rad = np.pi / 2 - np.arctan2(-(p2[1] - p1[1]), p2[0] - p1[0])
    rad = rad - 2 * np.pi * np.floor((rad + np.pi) / (2 * np.pi))
    angle = float(np.rad2deg(rad))
    centre = pbox.sum(0) / 2
    m = cv2.getRotationMatrix2D((float(centre[0]), float(centre[1])), angle, 1.0)
    turned = cv2.warpAffine(crop, m, (crop.shape[1], crop.shape[0]))
    hom = np.c_[lm, np.ones(len(lm))]
    rlm = np.array([hom @ m[0], hom @ m[1]])
    rbox = np.array([rlm.min(1), rlm.max(1)])
    crop2, rbox, _ = _crop_pad(turned, rbox, False)
    if crop2.size == 0:
        return None
    blob = cv2.resize(crop2, (HAND_IN, HAND_IN), interpolation=cv2.INTER_AREA).astype(np.float32)[None] / 255.0
    marks, conf = sess.run(None, {sess.get_inputs()[0].name: blob})[:2]
    conf = float(conf[0][0])
    if conf < HAND_SCORE:
        return None
    p = marks[0].reshape(-1, 3)[:, :2].astype(np.float64)
    scale = (rbox[1] - rbox[0]) / HAND_IN
    p = (p - HAND_IN / 2) * max(scale)
    p = p @ cv2.getRotationMatrix2D((0, 0), angle, 1.0)[:, :2]
    rc = np.array([[m[0][0], m[1][0]], [m[0][1], m[1][1]]])
    tc = np.array([m[0][2], m[1][2]])
    inv = np.c_[rc, [-(rc[0] @ tc), -(rc[1] @ tc)]]
    c2 = np.append(rbox.sum(0) / 2, 1)
    p = p + np.array([c2 @ inv[0], c2 @ inv[1]]) + bias
    return p, conf


def expressions(img, box, sess=None):
    """{'happiness': p, 'surprise': p, ...} of the face in box (x, y, w, h) of a BGR picture (ClipKaro's)."""
    import cv2
    sess = sess or _session('expressions')
    if sess is None:
        return None
    h, w = img.shape[:2]
    x, y, bw, bh = box
    mx, my = bw * MARGIN, bh * MARGIN
    x0, y0 = int(max(0, x - mx)), int(max(0, y - my))
    x1, y1 = int(min(w, x + bw + mx)), int(min(h, y + bh + my))
    face = img[y0:y1, x0:x1]
    if face.size == 0:
        return None
    rgb = cv2.cvtColor(cv2.resize(face, (224, 224)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    rgb = (rgb - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    logits = sess.run(None, {sess.get_inputs()[0].name: rgb.transpose(2, 0, 1)[None]})[0][0]
    e = np.exp(logits - logits.max())
    p = e / e.sum()
    return {k: round(float(v), 3) for k, v in zip(LABELS, p)}


# ---------------------------------------------------------------- one picture

def body_box(face_row, w, h):
    """Where your hands are looked for (x0, y0, x1, y1): around and below your face; the whole picture without one."""
    if face_row is None:
        return 0, 0, w, h
    x, y, fw, fh = (float(v) for v in face_row[:4])
    cx = x + fw / 2
    x0, x1 = max(0, int(cx - BODY_WIDE * fh)), min(w, int(cx + BODY_WIDE * fh))
    y0, y1 = max(0, int(y - BODY_UP * fh)), min(h, int(y + BODY_DOWN * fh))
    return x0, y0, x1, y1


def look(img, expression=True):
    """What one picture shows: {'face': [x, y, w, h] or None, 'ex': {...} or None, 'hands': [[[x, y] * 21], ...]},
    everything as shares of the picture's width and height."""
    import cv2
    from . import vision
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(2, w // 2), max(2, h // 2)), interpolation=cv2.INTER_AREA)
    fs = vision.faces(small, min_h=FACE_MIN)        # half size: a face on camera is big (45 ms -> 8 ms a picture)
    row = np.array([float(v) * 2 for v in fs[0][3][:4]]) if fs else None
    out = {'face': None, 'ex': None, 'hands': []}
    if row is not None:
        x, y, fw, fh = (float(v) for v in row[:4])
        out['face'] = [round(x / w, 4), round(y / h, 4), round(fw / w, 4), round(fh / h, 4)]
        ex = expressions(img, (x, y, fw, fh)) if expression else None
        if ex:
            out['ex'] = {k: ex[k] for k in ('happiness', 'surprise', 'neutral', 'sadness')}
    x0, y0, x1, y1 = body_box(row, w, h)
    body = img[y0:y1, x0:x1]
    for score, box, pts in palms(body)[:MAX_HANDS]:
        got = hand(img, (score, box + np.array([x0, y0, x0, y0]), pts + np.array([x0, y0])))
        if got is not None:
            p = got[0] / np.array([w, h])
            out['hands'].append([[round(float(a), 4), round(float(b), 4)] for a, b in p])
    return out


# ---------------------------------------------------------------- what a picture shows (the rules)

def _bend(u, v):
    """The angle (degrees) between two directions: about 0 for a straight finger, over 90 for a curled one."""
    c = float(u @ v) / (float(np.linalg.norm(u) * np.linalg.norm(v)) + 1e-9)
    return float(np.degrees(np.arccos(np.clip(c, -1.0, 1.0))))


def shape(hand, face, ar):
    """One hand's facts, in face heights (the same measure across framings): 'dx' its middle to the side of your
    face's middle, 'dy' below your chin (negative: in front of the face), 'bend' of the thumb and the four fingers
    (the OpenCV zoo demo's angles), 'points' the direction the index points (degrees, 90 = up), 'p' the 21 points,
    'inside' whether the thumb and fingers are in the picture."""
    p = np.array(hand, np.float64)
    inside = bool((p[1:] > 0.005).all() and (p[1:] < 0.995).all())     # the thumb and fingers (a wrist may be lower)
    p[:, 0] *= ar                                      # both axes in picture heights
    fx, fy, fw, fh = face
    fh = max(fh, 1e-3)
    p = p / fh
    cx, chin = (fx + fw / 2) * ar / fh, (fy + fh) / fh
    bend = [_bend(p[2] - p[0], p[4] - p[3])] + [_bend(p[k + 1] - p[0], p[k + 3] - p[k + 2]) for k in (5, 9, 13, 17)]
    c = p[[0, 5, 9, 13, 17]].mean(0)                   # the palm's middle (where the rules measure from)
    d = p[8] - p[5]
    return {'dx': float(c[0] - cx), 'dy': float(c[1] - chin), 'bend': bend, 'c': c, 'p': p, 'inside': inside,
            'seen': p[5:].mean(0),                     # the knuckles and fingers: where an effect goes (a wrist can be
            'points': float(np.degrees(np.arctan2(-d[1], d[0])))}   # below the picture)


def _share(pt, face, ar):
    """A point in face heights back to shares of the picture."""
    fh = max(face[3], 1e-3)
    return [round(float(pt[0]) * fh / ar, 3), round(float(pt[1]) * fh, 3)]


def thumb_up(f):
    p, b = f['p'], f['bend']
    v = p[4] - p[2]
    return (f['inside'] and b[0] < 35 and min(b[1:]) > CURLED and v[1] < 0 and abs(v[0]) < 0.7 * abs(v[1])
            and float(np.linalg.norm(v)) >= THUMB_LONG and p[4][1] <= p[:, 1].min() + 1e-9)


def poses(s, usual_face):
    """{kind: where} of one picture: what your hands and face are doing in it ('heart-pose' / 'heart-touch' are the
    heart's two halves; 'flat-low' a flat hand low on your chest, judged with its neighbours in moments())."""
    out = {}
    face = s.get('face')
    if not face or face[3] < HIS_FACE * usual_face:
        return out
    ar = s.get('ar') or 16 / 9
    hs = [shape(h, face, ar) for h in s.get('hands') or []]
    if len(hs) == 2:
        a, b = hs
        curled = all(f['bend'][1] > BENT and f['bend'][2] > 90 and f['bend'][0] < 60 for f in hs)
        if (curled and a['dx'] * b['dx'] < 0 and all(-0.3 <= f['dy'] <= 1.5 for f in hs)
                and not any(thumb_up(f) for f in hs)):
            tips = np.array([a['p'][4], a['p'][8], b['p'][4], b['p'][8]])
            out['heart-pose'] = _share(tips.mean(0), face, ar)
            if np.linalg.norm(a['p'][8] - b['p'][8]) < TOUCH:
                out['heart-touch'] = out['heart-pose']
        if (all(min(f['bend'][1:]) > 130 and f['bend'][0] > 60 for f in hs)
                and all(-0.4 <= f['dy'] <= 1.2 and abs(f['dx']) < 1.3 for f in hs)):
            out['fists at chest'] = _share((a['seen'] + b['seen']) / 2, face, ar)
    ups = [f for f in hs if thumb_up(f)]
    if ups:
        out['thumbs up'] = _share(ups[0]['p'][4], face, ar)
        out['thumbs'] = len(ups)
    for f in hs:
        b = f['bend']
        if (max(b[1:4]) < STRAIGHT and b[4] < BENT and abs(f['dx']) < 0.8 and f['dy'] >= 0.6
                and abs(f['points'] - 90) >= 25 and not -135 < f['points'] < -45):   # not up (hands together), not down
            out['flat-low'] = {'where': _share(f['seen'], face, ar), 'dy': f['dy'], 'c': f['c'].tolist()}
        if f['dy'] < -0.1 and abs(f['dx']) < 0.6:
            out['hand on face'] = _share(f['seen'], face, ar)
    ex = s.get('ex')
    if ex:
        x, y, fw, fh = face
        mid = [round(x + fw / 2, 3), round(y + fh / 2, 3)]
        if ex.get('happiness', 0) >= LAUGH_ON:
            out['laughing face'] = mid
        elif ex.get('happiness', 0) >= SMILE_ON:
            out['big smile'] = mid
        if ex.get('surprise', 0) >= SURPRISE_ON:
            out['surprised face'] = mid
    return out


def _groups(ts, gap, step):
    """Times close together -> [(first index, last index)] (a gap of `gap` s joins; a picture lasts `step` s)."""
    out, start = [], None
    for i, t in enumerate(ts):
        if start is None:
            start = i
        elif t - ts[i - 1] > gap + step:
            out.append((start, i - 1))
            start = i
    if start is not None:
        out.append((start, len(ts) - 1))
    return out


def moments(samples, fps=SAMPLE_FPS):
    """[{'kind', 'a', 'b' (clean seconds), 'peak', 'where' [x, y] (shares of the picture), 'f' (file second at the
    peak)}]: what you did, held long enough, in the order you did it."""
    faces = sorted(s['face'][3] for s in samples if s.get('face'))
    if not faces:
        return []
    usual = faces[len(faces) // 2]
    step = 1 / fps
    seen = [(s, poses(s, usual)) for s in samples]
    out = []

    def add(kind, hits, peak_at=None, extra=None):
        ts = [s['t'] for s, _ in hits]
        st = step * EXPR_EVERY if kind in FACES else step
        for i, j in _groups(ts, GAP_S if kind not in FACES else GAP_S + step, st):
            a, b = ts[i], ts[j] + st
            if b - a < HOLD[kind] - 1e-6:
                continue
            run = hits[i:j + 1]
            k = next((n for n, (s, ps) in enumerate(run) if peak_at and peak_at in ps), len(run) // 2)
            s, ps = run[k]
            where = ps.get(kind) if kind != 'hand on chest' else ps['flat-low']['where']
            m = {'kind': kind, 'a': round(a, 2), 'b': round(b, 2), 'peak': s['t'], 'where': where, 'f': s['f']}
            if extra:
                m.update(extra(run))
            if m is not None:
                out.append(m)

    for kind in ('fists at chest', 'hand on face') + FACES:
        add(kind, [(s, ps) for s, ps in seen if kind in ps])
    add('thumbs up', [(s, ps) for s, ps in seen if 'thumbs up' in ps],
        extra=lambda run: {'hands': 2} if sum(ps.get('thumbs', 1) for _, ps in run) > 1.5 * len(run) else {})
    hearts = [(s, dict(ps, heart=ps['heart-pose'])) for s, ps in seen if 'heart-pose' in ps]
    n0 = len(out)
    add('heart', hearts, peak_at='heart-touch', extra=lambda run: {'touch': any('heart-touch' in ps for _, ps in run)})
    out[n0:] = [m for m in out[n0:] if m.pop('touch')]
    flats = [(s, dict(ps, **{'hand on chest': ps['flat-low']['where']})) for s, ps in seen if 'flat-low' in ps]
    n0 = len(out)
    add('hand on chest', flats, extra=lambda run: {'still': _still(run, step)})
    out[n0:] = [m for m in out[n0:] if m.pop('still')]
    return sorted(out, key=lambda m: m['a'])


def _still(run, step):
    """A flat hand that rests low on your chest (not a hand that talks): low enough and nearly still."""
    dys = sorted(ps['flat-low']['dy'] for _, ps in run)
    cs = [(s['t'], np.array(ps['flat-low']['c'])) for s, ps in run]
    moves = sorted(float(np.linalg.norm(c1 - c0)) / max(step, t1 - t0) for (t0, c0), (t1, c1) in zip(cs, cs[1:]))
    return dys[len(dys) // 2] >= CHEST_DY and bool(moves) and moves[len(moves) // 2] <= CHEST_STILL


# ---------------------------------------------------------------- the recording

def frames(path, a, b, fps=SAMPLE_FPS):
    """(file second, BGR frame) from a to b seconds of a file, fps a second, GRAB_H high (decoded on the NVIDIA card
    where it can be)."""
    from .common import probe
    try:
        info = probe(str(path))
        W, H = int(info['width']), int(info['height'])
    except (SystemExit, Exception):
        return
    k = min(1.0, GRAB_H / H)
    w, h = int(W * k) // 2 * 2, int(H * k) // 2 * 2
    read, vf = hw.sampled('recording', path, fps, w, h)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', *read, '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', str(path),
                          '-an', '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield a + n / fps, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            n += 1
    finally:
        p.stdout.close()
        p.wait()


def pieces(timeline):
    """[(media path, file second in, file second out, clean second in)] of the kept stretches of your recording."""
    from fractions import Fraction
    from .common import rate
    fps = rate(timeline['fps'])
    out = []
    for it in timeline['tracks']['V1']:
        m = timeline['media'].get(it['media']) or {}
        if m.get('kind') not in (None, 'raw') or m.get('side'):         # (EK-036: his camera was off there)
            continue
        t0 = float(Fraction(it['rec_f']) / fps)
        n = float(Fraction(it['len_f']) / fps)
        out.append((m['path'], float(it['src_in']), float(it['src_in']) + n, t0))
    return out


def _key(path, a, b):
    return f'{Path(path).name}|{a:.3f}|{b:.3f}'


def measure(pdir, quiet=False, again=False):
    """Every kept stretch of your recording at SAMPLE_FPS -> read/face-hands.json, kept per stretch: after a change to
    the cut only the new stretches are looked at. Returns the samples for the cut as it is now (see samples())."""
    from .reader import read_dir
    timeline = load_json(Path(pdir) / 'timeline.json')
    if not timeline:
        return None
    if timeline.get('gaming'):                           # EK-028: inside the webcam only, looked at when the cut was made
        return samples(pdir)
    path = read_dir(pdir) / 'face-hands.json'
    old = load_json(path, {}) or {}
    have = {} if again or old.get('v') != GESTURES_V or old.get('fps') != SAMPLE_FPS else \
        {x['key']: x for x in old.get('pieces') or []}
    ps = pieces(timeline)
    todo = [p for p in ps if _key(p[0], p[1], p[2]) not in have]
    if todo and [_session(k) for k in ('palm', 'hand', 'expressions')] == [None] * 3:     # (all three opened here,
                                                                                          # before the threads)
        if not quiet:
            print('   (your face and hands skipped: the models could not be downloaded)')
        return None
    t0 = time.time()
    total = sum(b - a for _, a, b, _ in todo)
    if todo and not quiet:
        print(f'-> looking at your face and hands: {total:.0f} s of the recording, {SAMPLE_FPS:.0f} pictures a second '
              f'(about {max(1, round(total * SECONDS_PER_S / 60))} min) ...', flush=True)
    done, last = 0.0, time.time()
    for src, a, b, _ in todo:
        have[_key(src, a, b)] = {'key': _key(src, a, b), 'ar': round(16 / 9, 4), 'samples': []}

    def one(x):                                         # one picture (EK-016: several at once, the answers the same)
        key, k, t, img = x
        s = look(img, expression=k % EXPR_EVERY == 0)
        s['f'] = round(t, 2)
        return key, t, s, img.shape[1] / img.shape[0]

    def pictures(src, a, b):
        for k, (t, img) in enumerate(frames(src, a, b)):
            yield _key(src, a, b), k, t, img
    streams = [(lambda p=p: pictures(*p[:3])) for p in todo]
    for key, t, s, ar in hw.together(one, hw.ahead(streams)):
        have[key]['samples'].append(s)
        have[key]['ar'] = round(ar, 4)
        done += 1 / SAMPLE_FPS
        if not quiet and time.time() - last > 30:
            print(f'   your face and hands: {min(1.0, done / total):.0%}', flush=True)
            last = time.time()
    keep = [have[_key(p[0], p[1], p[2])] for p in ps if _key(p[0], p[1], p[2]) in have]
    if todo or len(keep) != len(old.get('pieces') or []):
        save_json(path, {'v': GESTURES_V, 'fps': SAMPLE_FPS, 'pieces': keep,
                         'seconds': round((old.get('seconds') or 0) + time.time() - t0, 1)})
    return samples(pdir)


def samples(pdir):
    """[{'t' clean second, 'f' file second, 'face', 'ex', 'hands'}] for the cut as it is now, from what was measured
    (stretches not measured yet are left out: nothing is looked at here)."""
    timeline = load_json(Path(pdir) / 'timeline.json')
    if (timeline or {}).get('gaming'):
        return in_webcam(pdir, timeline)
    got = load_json(Path(pdir) / 'read' / 'face-hands.json', {}) or {}
    if not timeline or got.get('v') != GESTURES_V:
        return []
    have = {x['key']: x for x in got.get('pieces') or []}
    out = []
    for src, a, b, clean in pieces(timeline):
        x = have.get(_key(src, a, b)) or {}
        for s in x.get('samples') or []:
            out.append(dict(s, t=round(clean + s['f'] - a, 2), ar=x.get('ar') or 16 / 9))
    return out


def in_webcam(pdir, timeline):
    """EK-028: samples() of a gaming video, from game/face.json (his face and hands inside the webcam, as shares of the whole
    picture); [] without a webcam: a face in the game is not his."""
    from . import gamescan
    doc = gamescan.fresh(pdir, 'face.json') or {}
    by = {}
    for s in doc.get('samples') or []:
        by.setdefault(s['part'], []).append(s)
    out = []
    ar = timeline['width'] / timeline['height']
    parts = [m.get('part', 0) for it in timeline['tracks']['V1']
             if (m := timeline['media'].get(it['media']) or {}).get('kind') in (None, 'raw')]
    for (src, a, b, clean), part in zip(pieces(timeline), parts):
        out += [dict(s, t=round(clean + s['f'] - a, 2), ar=ar) for s in by.get(part, []) if a <= s['f'] < b]
    return out


def on(pdir):
    """Code looks at your face and hands: project.json, else settings, "gestures" (default on). EK-032: never for a voice alone."""
    from .common import settings
    pj = load_json(Path(pdir) / 'project.json', {}) or {}
    if pj.get('voice_only'):
        return False
    v = pj.get('gestures')
    if v is None:
        v = settings().get('gestures', True)
    return v is not False and str(v).lower() not in ('false', 'off', 'no', '0')


def ensure(pdir, quiet=False):
    """The samples for the clean cut as it is now (the new stretches looked at first), or None when switched off or
    impossible."""
    if not on(pdir):
        return None
    return measure(pdir, quiet=quiet)


# ---------------------------------------------------------------- held moments

def runs(flags, fps, hold, gap=1):
    """[(first index, last index)] of the runs where flags[i] is true, a gap of up to `gap` pictures bridged, at least
    `hold` seconds long (a run of k pictures lasts k / fps)."""
    out, start, last = [], None, None
    for i, f in enumerate(list(flags) + [False] * (gap + 1)):
        if f:
            if start is None:
                start = i
            last = i
        elif start is not None and i - last > gap:
            if (last - start + 1) / fps >= hold - 1e-6:
                out.append((start, last))
            start = None
    return out


def lines_of(m, spans, near=1.0):
    """The line numbers a moment belongs to: every line it overlaps by OVERLAP_S or more (a salute held from the end
    of one line through the next marks both: the words tell which it goes with), else the line holding its peak, else
    the nearest within `near` s."""
    got = [n for n, a, b in spans if min(b, m['b']) - max(a, m['a']) >= min(OVERLAP_S, (m['b'] - m['a']) / 2)]
    if got:
        return got
    for n, a, b in spans:
        if a - 0.3 <= m['peak'] <= b + 0.3:
            return [n]
    best = min(((min(abs(m['peak'] - a), abs(m['peak'] - b)), n) for n, a, b in spans), default=None)
    return [best[1]] if best and best[0] <= near else []


def label(m):
    """How a moment reads next to the words: 'hands: heart 0.6 s', 'thumbs up (both hands) 0.5 s' ..."""
    what = {'heart': 'hands: heart'}.get(m['kind'], m['kind']) + (' (both hands)' if m.get('hands') == 2 else '')
    return f"{what} {m['b'] - m['a']:.1f} s"


def marks_for(found, spans):
    """{line number: ['hands: heart 0.6 s', ...]} for the reader's input; each moment gets 'line' (where its picture
    goes: the line holding its peak, else its first) and 'lines'."""
    out = {}
    for m in found:
        ns = lines_of(m, spans)
        if not ns:
            continue
        peak = [n for n, a, b in spans if n in ns and a - 0.3 <= m['peak'] <= b + 0.3]
        m['lines'], m['line'] = ns, (peak or ns)[0]
        for n in ns:
            out.setdefault(n, []).append(label(m))
    return out


EFFECT_FOR = {'heart': 'hearts', 'hand on chest': 'heartbeat'}   # the effect a gesture asks for (effects.py)


def found(pdir):
    """What you did, with its lines, for the cut as it is now, from what was already measured (nothing is looked at
    here: `read` measures). [] when switched off or not measured."""
    if not on(pdir):
        return []
    got = samples(pdir)
    if not got:
        return []
    from .polish import _lines
    timeline = load_json(Path(pdir) / 'timeline.json')
    _, rows = _lines(pdir, timeline)
    ms = moments(got)
    marks_for(ms, [(ln['n'], a, b) for ln, _, a, b in rows])
    return [m for m in ms if m.get('line') is not None]


def hands_line(pdir, ms=None):
    """The polish input's line: where your hands did something (an effect's "where" comes from here)."""
    from .common import fmt_ts
    ms = [m for m in (found(pdir) if ms is None else ms) if m['kind'] not in FACES]
    if not ms:
        return None
    return ('YOUR HANDS (code saw them, 10 times a second; an effect anchored on one of these lines gets its "where" '
            'from here when you leave "where" out): ' + '; '.join(
                f"{'/'.join(f'L{n}' for n in m['lines'])} {fmt_ts(m['peak'])} {label(m)} at {m['where']}"
                + (f" ({EFFECT_FOR[m['kind']]}?)" if m['kind'] in EFFECT_FOR else '') for m in ms))


def where_for(effect, ms):
    """(where, the moment) for an effect without "where": the hand moment on its anchor's line (the one whose effect
    matches first), else None."""
    try:
        n = int(str((effect.get('anchor') or {}).get('line', '')).strip().lstrip('Ll'))
    except ValueError:
        return None
    on_line = [m for m in ms if m['kind'] not in FACES and n in (m.get('lines') or [])]
    on_line.sort(key=lambda m: EFFECT_FOR.get(m['kind']) != effect.get('kind'))
    return (on_line[0]['where'], on_line[0]) if on_line else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--again', action='store_true', help='look at every stretch again')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    got = measure(pdir, again=a.again)
    if not got:
        print('nothing looked at (no clean cut yet, or the models could not be downloaded)')
        return
    found = moments(got)
    print(f"-> {len(got)} pictures looked at; {len(found)} moment(s):")
    from .common import fmt_ts
    for m in found:
        print(f"   {fmt_ts(m['a'])}-{fmt_ts(m['b'])}  {m['kind']}" + (f"  at {m['where']}" if m.get('where') else ''))


if __name__ == '__main__':
    main()
