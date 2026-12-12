"""1.2.0: how good a found video looks, in numbers the judge reads next to the pictures (the owner: "do not select a
low-quality clip just because its content is relevant ... evaluate the resolution, sharpness, compression, whether the
watermark interferes with the important subject"; docs/knowledge/broll-research.md, section 4).

Measured once per source on its small search copy (360p) and kept in the asset library's index:
- `height`: the best picture the source has (from YouTube's own list of formats, or the file);
- `detail`: how much fine detail its pictures keep, compared with themselves (each frame against the same frame at
  half size): 0.19-0.30 on sharp sources, under 0.16 when the real picture is about half the copy's size or less (an
  old upload blown up). Measured this way, a dark trailer and a bright one compare fairly (a plain sharpness number
  doesn't: it is low on every dark film);
- `mark`: a channel's watermark or logo: edges that stay in one place, in a corner, while the pictures change around
  them (black bars cut away first). Never removed or hidden: only named, so the judge can prefer a clean clip.
"""
from pathlib import Path

import numpy as np

SAMPLES = 16                # frames looked at, spread over the source
SOFT = 0.16                 # `detail` under this: soft
MARK = 0.004                # a corner whose edges stay put this much: a mark
STEADY = 0.002              # ... unless the middle stays put too (an interview's still room, not a logo)
REGIONS = {'top-left': (0, 1 / 4, 0, 3 / 10), 'top-right': (0, 1 / 4, 7 / 10, 1),
           'bottom-left': (3 / 4, 1, 0, 3 / 10), 'bottom-right': (3 / 4, 1, 7 / 10, 1)}


def sample(video, n=SAMPLES):
    """n frames spread over a video (5 % to 95 %), as BGR arrays."""
    import cv2
    from .common import open_video
    cap = open_video(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    out = []
    try:
        for k in range(n if total else 0):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (0.05 + 0.9 * k / max(1, n - 1))))
            ok, f = cap.read()
            if ok:
                out.append(f)
    finally:
        cap.release()
    return out


def _gray(frames, w=640):
    import cv2
    return np.stack([cv2.cvtColor(cv2.resize(f, (w, max(2, int(round(w * f.shape[0] / f.shape[1]))))),
                                  cv2.COLOR_BGR2GRAY) for f in frames]).astype(np.float32)


def bars(g):
    """(top, bottom, left, right) of the picture inside black bars, from a stack of grey frames."""
    med, sd = np.median(g, axis=0), g.std(axis=0)
    H, W = med.shape
    dark_r = (med.mean(axis=1) < 22) & (sd.mean(axis=1) < 4)
    dark_c = (med.mean(axis=0) < 22) & (sd.mean(axis=0) < 4)
    t, b, l, r = 0, H, 0, W
    while t < H // 3 and dark_r[t]:
        t += 1
    while b > H * 2 // 3 and dark_r[b - 1]:
        b -= 1
    while l < W // 3 and dark_c[l]:
        l += 1
    while r > W * 2 // 3 and dark_c[r - 1]:
        r -= 1
    return t + 2, b - 2, l + 2, r - 2


def detail(g):
    """The median share of fine detail a frame keeps, against itself at half size (see the top); None when every
    frame is dark."""
    import cv2
    vals = []
    for x in g:
        if x.mean() < 30:
            continue
        h, w = x.shape
        rt = cv2.resize(cv2.resize(x, (w // 2, h // 2), interpolation=cv2.INTER_AREA), (w, h), interpolation=cv2.INTER_CUBIC)
        coarse = cv2.GaussianBlur(x, (0, 0), 4)
        vals.append(float(np.abs(x - rt).mean() / (np.abs(x - coarse).mean() + 1e-3)))
    return round(float(np.median(vals)), 3) if vals else None


def mark(g):
    """The corner holding a watermark or logo, or None."""
    import cv2
    if len(g) < 6:
        return None
    edges = np.stack([cv2.Canny(x.astype(np.uint8), 60, 160) > 0 for x in g]).mean(axis=0) >= 0.7
    H, W = edges.shape
    mid = float(edges[H * 3 // 8:H * 5 // 8, W * 3 // 8:W * 5 // 8].mean())
    if mid > STEADY:                                     # the whole picture stands still: can't tell
        return None
    hits = {k: float(edges[int(a * H):int(b * H), int(c * W):int(d * W)].mean()) for k, (a, b, c, d) in REGIONS.items()}
    found = [k for k, v in sorted(hits.items(), key=lambda kv: -kv[1]) if v >= MARK]
    return found[0] if 0 < len(found) <= 2 else None


def measure(video):
    """{'detail', 'soft', 'mark'} of a video file (its search copy), or {} when it can't be read."""
    frames = sample(video)
    if not frames:
        return {}
    g = _gray(frames)
    t, b, l, r = bars(g)
    g = g[:, t:b, l:r] if b - t > 20 and r - l > 20 else g
    d = detail(g)
    return {'detail': d, 'soft': d is not None and d < SOFT, 'mark': mark(g)}


def of(asset_id, video, height=None):
    """The quality of a source, measured once and kept in the asset index (with its height when given)."""
    from . import assets
    ix = assets.index()
    a = ix['assets'].get(asset_id) or {}
    if 'quality' in a and (height is None or a.get('height')):
        return {**a['quality'], 'height': a.get('height')}
    q = measure(video) if video and Path(video).exists() else {}
    assets.remember(asset_id, quality=q, **({'height': height} if height and not a.get('height') else {}))
    return {**q, 'height': a.get('height') or height}


def words(q):
    """The judge's words for a quality: '1080p, sharp', '720p, soft (blown up?), a mark top-right'."""
    if not q:
        return ''
    out = [f"{q['height']}p"] if q.get('height') else []
    if q.get('soft'):
        out.append('soft (an old or blown-up picture?)')
    elif q.get('detail') is not None:
        out.append('sharp')
    if q.get('mark'):
        out.append(f"a mark {q['mark']}")
    return ', '.join(out)


def rank_key(q):
    """Sorting a list of right-looking candidates: soft, marked and low ones after the clean, sharp, high ones."""
    q = q or {}
    return (bool(q.get('soft')), bool(q.get('mark')), -(q.get('height') or 0) if (q.get('height') or 0) < 720 else 0)
