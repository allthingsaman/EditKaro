"""The shots of a video (Phase 2): every cut, a few frames of each shot, and how the picture moves inside a shot.

  - cuts: PySceneDetect (BSD) with its adaptive detector, which compares each frame with the frames around it, so a
    fast camera move or a flash is not taken for a cut. Shots as short as MIN_SHOT (a meme flash) are kept;
  - frames: one pass through the video with OpenCV, keeping only the frames asked for (just after a shot starts, its
    middle, just before it ends), so no video is held in memory;
  - motion: the first and last frames of a shot are matched (ORB points, a similarity transform): a steady change
    in size is a slow zoom (stills moving), a change in place a pan.
"""
import numpy as np

from .common import open_video

MIN_SHOT = 0.3            # seconds: a shot shorter than this is part of the one before (dissolves, flashes)
EDGE = 0.12               # seconds from a shot's start / end where its first / last frame is taken


def detect(video, min_shot=MIN_SHOT):
    """[(start, end)] seconds of every shot of a video file, and its frame rate."""
    from scenedetect import AdaptiveDetector, SceneManager, VideoStreamCv2
    stream = VideoStreamCv2(str(video))
    fps = float(stream.frame_rate) or 25.0
    sm = SceneManager()
    sm.auto_downscale = True
    sm.add_detector(AdaptiveDetector(min_scene_len=max(2, int(round(min_shot * fps)))))
    sm.detect_scenes(video=stream, show_progress=False)
    scenes = [(round(s.get_seconds(), 3), round(e.get_seconds(), 3)) for s, e in sm.get_scene_list(start_in_scene=True)]
    return scenes, fps


def times_for(shots, edge=EDGE):
    """The moments to grab per shot: (just after the start, the middle, just before the end)."""
    out = []
    for a, b in shots:
        e = min(edge, (b - a) / 4)
        out.append((a + e, (a + b) / 2, max(a + e, b - e)))
    return out


def shot_frames(video, shots, width=None):
    """Yield (shot number, first, middle, last) BGR frames, in order, in one pass through the video. width:
    shrink frames to this width (None: as they are)."""
    import cv2
    want = times_for(shots)
    cap = open_video(video)
    got, k = {}, 0
    flat = sorted((t, i, j) for i, ts in enumerate(want) for j, t in enumerate(ts))
    p = 0
    last_frame = None
    try:
        while p < len(flat):
            if not cap.grab():
                break
            t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            if t + 1e-3 < flat[p][0]:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                continue
            if width and frame.shape[1] != width:
                frame = cv2.resize(frame, (width, int(round(frame.shape[0] * width / frame.shape[1] / 2)) * 2),
                                   interpolation=cv2.INTER_AREA)
            last_frame = frame
            while p < len(flat) and flat[p][0] <= t + 1e-3:
                _, i, j = flat[p]
                got.setdefault(i, [None, None, None])[j] = frame
                p += 1
            while k in got and all(x is not None for x in got[k]):
                yield (k, *got.pop(k))
                k += 1
    finally:
        cap.release()
    while k < len(want):                     # the end of the file came first: reuse what there is
        fr = got.pop(k, [None, None, None])
        fill = next((x for x in fr if x is not None), last_frame)
        if fill is None:
            break
        yield (k, *[x if x is not None else fill for x in fr])
        k += 1


def motion(first, last, duration):
    """How the picture moves from a shot's first frame to its last: {'scale': end size / start size, 'zoom_per_s',
    'pan': [x, y] (shares of the frame per second), 'ok': matched well, 'change': how different the two frames are
    (mean difference, 0-255), 'residual': how different they still are once the zoom and pan are taken out}.
    A still picture (a photo, a poster, a meme), even zooming slowly, has a residual near 0; real footage, where
    people and things move, has a clearly higher one."""
    import cv2
    out = {'scale': 1.0, 'zoom_per_s': 0.0, 'pan': [0.0, 0.0], 'ok': False, 'change': None, 'residual': None}
    if first is None or last is None or duration <= 0:
        return out
    def small(img):
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
        return cv2.resize(g, (320, int(g.shape[0] * 320 / g.shape[1])), interpolation=cv2.INTER_AREA)
    a, b = small(first), small(last)
    ga, gb = cv2.GaussianBlur(a, (5, 5), 0).astype(np.float32), cv2.GaussianBlur(b, (5, 5), 0).astype(np.float32)
    out['change'] = out['residual'] = round(float(np.abs(ga - gb).mean()), 2)
    orb = cv2.ORB_create(600)
    ka, da = orb.detectAndCompute(a, None)
    kb, db = orb.detectAndCompute(b, None)
    if da is None or db is None or len(ka) < 12 or len(kb) < 12:
        return out
    matches = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db)
    if len(matches) < 12:
        return out
    pa = np.float32([ka[m.queryIdx].pt for m in matches])
    pb = np.float32([kb[m.trainIdx].pt for m in matches])
    m, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if m is None or inl is None or inl.sum() < max(10, 0.4 * len(matches)):
        return out
    scale = float(np.hypot(m[0, 0], m[1, 0]))
    h, w = a.shape[:2]
    # the move of the picture's centre, as a share of the frame
    cx, cy = w / 2, h / 2
    nx, ny = m[0, 0] * cx + m[0, 1] * cy + m[0, 2], m[1, 0] * cx + m[1, 1] * cy + m[1, 2]
    warped = cv2.warpAffine(ga, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    inner = (slice(int(h * 0.1), int(h * 0.9)), slice(int(w * 0.1), int(w * 0.9)))   # edges may be off-picture
    out['residual'] = round(float(np.abs(warped[inner] - gb[inner]).mean()), 2)
    out.update(scale=round(scale, 4), zoom_per_s=round((scale - 1.0) / duration, 4),
               pan=[round(float(nx - cx) / w / duration, 4), round(float(ny - cy) / h / duration, 4)], ok=True)
    return out


def thumb(img, width=220):
    import cv2
    return cv2.resize(img, (width, int(round(img.shape[0] * width / img.shape[1]))), interpolation=cv2.INTER_AREA)
