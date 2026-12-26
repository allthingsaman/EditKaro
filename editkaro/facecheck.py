"""Face quality (Phase 3): stretches of the clean cut where your face doesn't look good, for B-roll to cover.

The kept footage (V1 of timeline.json) is read at 360p, SAMPLE_FPS frames a second, through ffmpeg (never held in
memory). Each frame's biggest face (YuNet, with its five points: eyes, nose, mouth corners) is measured against
this video's own typical values (lighting and cameras differ, so no fixed numbers):

| Problem              | How                                                        | Flagged when (for at least) |
|----------------------|------------------------------------------------------------|-----------------------------|
| out of frame         | no face, or the face box cut by the frame's edge           | 0.5 s                       |
| turned away          | the nose far to one side of the eyes' middle               | 1.0 s                       |
| head up or down      | the nose's height between eyes and mouth, off its usual    | 1.0 s                       |
| blurred              | sharpness of the face area under half its usual            | 1.0 s                       |
| too far              | face height under 60 % of its usual                        | 1.0 s                       |
| too dark             | face brightness under 60 % of its usual                    | 1.0 s                       |

Eyes closed is not measured yet (it needs a face-landmark model: to research). Flags less than JOIN apart are
joined; stretches shorter than MIN_STRETCH are dropped (a cover that short looks jumpy).
Writes output/<project>/broll/face.json.
"""
import subprocess

import numpy as np

from .common import fmt_ts, save_json

SAMPLE_FPS = 4
HEIGHT = 360
AWAY = 0.35               # |nose - eyes' middle| / eye distance: turned away
PITCH = 0.15              # the nose's height ratio off its usual by this much: head up or down
BLUR = 0.5                # sharpness under this share of the usual
FAR = 0.6                 # face height under this share of the usual
DARK = 0.6                # face brightness under this share of the usual
NEED = {'out_of_frame': 0.5, 'turned_away': 1.0, 'head_up_down': 1.0, 'blur': 1.0, 'too_far': 1.0, 'too_dark': 1.0}
JOIN = 0.5
MIN_STRETCH = 0.8
WHY = {'out_of_frame': 'out of frame', 'turned_away': 'turned away', 'head_up_down': 'looking up or down (notes?)',
       'blur': 'blurred', 'too_far': 'too far away', 'too_dark': 'too dark'}


def frames(path, a, b, fps=SAMPLE_FPS, height=HEIGHT):
    """(source second, BGR frame) from a to b of a file, fps a second, height pixels high."""
    from .common import probe
    info = probe(str(path))
    W, H = int(info.get('width') or 0), int(info.get('height') or 0)
    if not W or not H:
        return
    w = int(W * height / H) // 2 * 2
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{a:.3f}', '-t', f'{max(0.05, b - a):.3f}', '-i', str(path),
                          '-an', '-vf', f'fps={fps},scale={w}:{height}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         stdout=subprocess.PIPE)
    size, n = w * height * 3, 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield a + n / fps, np.frombuffer(buf, np.uint8).reshape(height, w, 3)
            n += 1
    finally:
        p.stdout.close()
        p.wait()


def measure(img):
    """One frame's face facts, or None when there is no face."""
    import cv2
    from . import vision
    fs = vision.faces(img, min_h=0.05)
    if not fs:
        return None
    cx, cy, fh, row = fs[0]
    h, w = img.shape[:2]
    x, y, bw, bh = (float(v) for v in row[:4])
    edge = x <= 1 or y <= 1 or x + bw >= w - 1 or y + bh >= h - 1
    pts = [float(v) for v in row[4:14]]
    (rex, rey), (lex, ley), (nx, ny), (rmx, rmy), (lmx, lmy) = zip(pts[0::2], pts[1::2])
    eye_mid_x, eye_mid_y = (rex + lex) / 2, (rey + ley) / 2
    eye_d = max(1.0, float(np.hypot(lex - rex, ley - rey)))
    mouth_y = (rmy + lmy) / 2
    crop = img[max(0, int(y)):int(y + bh), max(0, int(x)):int(x + bw)]
    if crop.size == 0:
        return None
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    return {'edge': edge, 'size': fh, 'yaw': (nx - eye_mid_x) / eye_d,
            'pitch': (ny - eye_mid_y) / max(1.0, mouth_y - eye_mid_y),
            'sharp': float(cv2.Laplacian(g, cv2.CV_64F).var()), 'bright': float(g.mean())}


def flags(samples):
    """samples: [(t, facts or None)] -> ({t: [problems]}, the video's usual values)."""
    got = [f for _, f in samples if f]
    if not got:
        return {t: ['out_of_frame'] for t, _ in samples}, {}
    ref = {k: float(np.median([f[k] for f in got])) for k in ('size', 'pitch', 'sharp', 'bright')}
    out = {}
    for t, f in samples:
        why = []
        if f is None or f['edge']:
            why.append('out_of_frame')
        else:
            if abs(f['yaw']) > AWAY:
                why.append('turned_away')
            if abs(f['pitch'] - ref['pitch']) > PITCH:
                why.append('head_up_down')
            if f['sharp'] < BLUR * ref['sharp']:
                why.append('blur')
            if f['size'] < FAR * ref['size']:
                why.append('too_far')
            if f['bright'] < DARK * ref['bright']:
                why.append('too_dark')
        out[t] = why
    return out, {k: round(v, 3) for k, v in ref.items()}


def stretches(flagged, step=1.0 / SAMPLE_FPS):
    """{t: [problems]} -> [(start, end, [problems])] long enough to matter, joined across short gaps."""
    times = sorted(flagged)
    runs = []
    for kind, need in NEED.items():
        cur = None
        for t in times + [None]:
            on = t is not None and kind in flagged[t]
            if on and cur and t - cur[1] <= step + 1e-6:
                cur[1] = t
            elif on:
                if cur and cur[1] - cur[0] + step >= need - 1e-6:
                    runs.append((cur[0], cur[1] + step, kind))
                cur = [t, t]
            else:
                if cur and cur[1] - cur[0] + step >= need - 1e-6:
                    runs.append((cur[0], cur[1] + step, kind))
                cur = None
    runs.sort()
    joined = []
    for a, b, k in runs:
        if joined and a - joined[-1][1] <= JOIN:
            joined[-1] = (joined[-1][0], max(joined[-1][1], b), joined[-1][2] | {k})
        else:
            joined.append((a, b, {k}))
    return [(round(a, 2), round(b, 2), sorted(ks)) for a, b, ks in joined if b - a >= MIN_STRETCH]


def check(pdir, timeline, quiet=False):
    """face.json for a project: the stretches of the clean cut where the face doesn't look good."""
    items = timeline['tracks']['V1']
    samples, where = [], {}
    for it in items:
        m = timeline['media'][it['media']]
        if m.get('kind') not in (None, 'raw') or m.get('side'):         # (EK-036: his camera was off there)
            continue
        for t, img in frames(m['path'], it['src_in'], it['src_out']):
            clean = it['rec_in'] + (t - it['src_in'])
            rec = it['rec_range'][0] + (t - it['src_in'])
            samples.append((round(clean, 3), measure(img)))
            where[round(clean, 3)] = round(rec, 3)
    fl, ref = flags(samples)
    found = stretches(fl)
    out = []
    for k, (a, b, why) in enumerate(found, 1):
        out.append({'id': f'F{k}', 'clean': [a, b], 'src': [where.get(a, a), where.get(round(b - 1.0 / SAMPLE_FPS, 3), b)],
                    'why': why, 'note': f"{' + '.join(WHY[w] for w in why)} for {b - a:.1f} s"})
    doc = {'version': 1, 'sampled_fps': SAMPLE_FPS, 'reference': ref, 'samples': len(samples),
           'eyes_closed': 'not measured yet', 'stretches': out}
    save_json(pdir / 'broll' / 'face.json', doc)
    if not quiet:
        print(f'   face check: {len(samples)} moments read, {len(out)} stretch(es) where the face could be covered')
        for s in out[:12]:
            print(f"     {s['id']} {fmt_ts(s['clean'][0])}-{fmt_ts(s['clean'][1])}  {s['note']}")
    return doc
