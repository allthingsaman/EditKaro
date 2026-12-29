"""Gaming videos (EK-028): is this recording a game, and where is your webcam in it?

    python run.py gamecam <project>                    what EditKaro thinks, with a picture (gamecam.jpg)
    python run.py gamecam <project> --box 1580,380,326,326 [--round]   the webcam is here (pixels from the top left)
    python run.py gamecam <project> --no-webcam        a game, but you are not in the picture
    python run.py gamecam <project> --normal           not a gaming video: edit it as a normal one
    python run.py gamecam <project> --again            look at the recording again

`ingest` runs it by itself. In a gaming video the game fills the picture and you sit in it, small (a round or square
webcam) or not at all. So the edit works another way: silence is judged with the game (`gamecut.py`), your face is
looked for inside the webcam only, nothing zooms on every other piece, the room behind you is not blurred, and your
face comes large only when you really react (`gaming.py`).

How it is found (24 pictures of the recording, a few seconds):
  1. a small face that stays in the same spot near a side in at least half of the pictures. A game character moves, and
     you in front of a camera are bigger or in the middle;
  2. the webcam's border around it: a circle, or straight edges that stay while the game changes;
  3. the rest of the picture changes a lot from one picture to the next (a room behind you doesn't);
  4. the rest looks like a game, not like a desktop, slides or a film (the picture model of the B-roll search).
A game without a webcam (no steady face at all, and 3 and 4) can't be told from an animated film, so it stays a normal
video, as everything that isn't clear, and a line says so with the command that makes it a gaming video.

project.json: "genre": "gaming", "webcam": {"x", "y", "w", "h", "shape": "circle" | "rect"} (pixels) or false (none),
"gaming": true, or false for a video you want edited as a normal one. settings.json "gaming": false = never.

The finding of the webcam (steps 1 and 2) is copied from ClipKaro's clipper/facecam.py (same owner) and made smaller.
"""
import argparse
import os
from pathlib import Path

import numpy as np

from .common import die, load_json, open_video, project_dir, save_json, settings

SAMPLES = 24                      # pictures looked at
FACE_W = 640                      # faces are looked for in pictures this wide
SMALL_FACE = 0.2                  # a webcam's face is at most this share of the picture's height
MIDDLE = (0.28, 0.72)             # ... and its centre is outside this part of the width
STEADY = 0.03                     # the same spot: within this share of the width
SEEN = 0.5                        # in at least this share of the pictures
EDGE_MIN, EDGE_RATIO = 4.0, 2.5   # a border: this mean brightness step, and this many times the area's median
CAMERA_SHAPES = (16 / 9, 4 / 3)
MOVES = 12.0                      # the picture outside the webcam changes at least this much between two pictures (0-255)
GAME_ON = 0.5                     # at least this share of the pictures looks like a game
LOOKS = {'game': ['a screenshot of a video game', 'gameplay of a video game seen from behind the character',
                  'a first person video game with a map and health bar on the screen', 'a 3D rendered video game scene'],
         'screen': ['a computer desktop with windows and icons', 'a slide of a presentation with text',
                    'a web page in a browser', 'a software program with menus and buttons'],
         'real': ['a photo of a real place', 'a person talking to the camera in a room', 'a scene from a film',
                  'a photo of a street or a landscape', 'a news programme on television']}


# ---------------------------------------------------------------- the switch

def on(cfg=None):
    """settings.json "gaming" (default on): false = every video is edited as a normal one."""
    v = (settings() if cfg is None else cfg).get('gaming', True)
    return v is not False and str(v).lower() not in ('false', 'off', 'no', '0')


def game(where, cfg=None):
    """What a gaming video needs to know, or None for every other video: {'cam': the webcam box or None}.
    where: the project folder, or project.json's content. (A project marked "gaming" before EK-028 has no "webcam" yet:
    it stays as it was until `gamecam` looks at it.)"""
    pj = where if isinstance(where, dict) else load_json(Path(where) / 'project.json', {}) or {}
    if pj.get('genre') != 'gaming' or 'webcam' not in pj or pj.get('gaming') is False or not on(cfg):
        return None
    return {'cam': pj['webcam'] or None}


def webcam(where, cfg=None):
    """The webcam's box of a gaming video ({'x', 'y', 'w', 'h', 'shape'} in pixels), else None."""
    return (game(where, cfg) or {}).get('cam')


# ---------------------------------------------------------------- finding the webcam (ClipKaro's facecam.py)

def pictures(path, duration, n=SAMPLES, start=0.0):
    """n BGR pictures spread over [start, start + duration] of a file."""
    import cv2
    cap, out = open_video(path), []
    for k in range(n):
        cap.set(cv2.CAP_PROP_POS_MSEC, (start + duration * (k + 0.5) / n) * 1000)
        ok, img = cap.read()
        if ok:
            out.append(img)
    cap.release()
    return out


def small_faces(img, find=None):
    """[(centre x, centre y, height)] of the faces in a picture, in its own pixels."""
    import cv2
    from . import vision
    H, W = img.shape[:2]
    k = min(1.0, FACE_W / W)
    small = cv2.resize(img, (max(1, int(W * k)), max(1, int(H * k)))) if k < 1 else img
    return [(cx * W, cy * H, h * H) for cx, cy, h, _ in (find or vision.faces)(small, 0.02)]


def steady_face(per_picture, W):
    """The face that is in the same spot in most pictures: (cx, cy, height, [numbers of those pictures]) or None."""
    tol, best = STEADY * W, None
    for faces in per_picture:
        for c in faces:
            hits = []
            for i, fs in enumerate(per_picture):
                near = [f for f in fs if abs(f[0] - c[0]) < tol and abs(f[1] - c[1]) < tol]
                if near:
                    hits.append((i, near[0]))
            if best is None or len(hits) > len(best):
                best = hits
    if not best or len(best) < max(4, SEEN * len(per_picture)):
        return None
    cx, cy, fh = (float(v) for v in np.median(np.array([h[1] for h in best]), axis=0))
    return cx, cy, fh, [i for i, _ in best]


def circle(frames, cx, cy, fh):
    """(x, y, radius) of a round webcam around the face, or None."""
    import cv2
    H, W = frames[0].shape[:2]
    r0, r1 = int(0.9 * fh), int(2.4 * fh)
    pad = r1 + 10
    x0, y0 = max(0, int(cx - pad)), max(0, int(cy - pad))
    x1, y1 = min(W, int(cx + pad)), min(H, int(cy + pad))
    found = []
    for f in frames:
        roi = cv2.medianBlur(cv2.cvtColor(f[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), 5)
        c = cv2.HoughCircles(roi, cv2.HOUGH_GRADIENT, dp=1.2, minDist=10 * r1, param1=120, param2=40, minRadius=r0,
                             maxRadius=r1)
        for x, y, r in (c[0] if c is not None else []):
            if np.hypot(x + x0 - cx, y + y0 - cy) < 0.6 * fh:
                found.append((x + x0, y + y0, r))
                break
    if len(found) < max(2, len(frames) // 3):
        return None
    pts = np.array(found)
    mid = np.median(pts, axis=0)
    # (circles all over the place are the game's: a webcam's ring stays)
    if np.median(np.abs(pts - mid)) > 0.06 * mid[2] + 2:
        return None
    return tuple(float(v) for v in mid)


def _edge(profile, lo, hi):
    """The strongest edge in profile[lo:hi] (an index) when it clearly stands out there, else None."""
    lo, hi = max(0, int(lo)), min(len(profile), int(hi))
    if hi - lo < 5:
        return None
    seg = profile[lo:hi]
    k = int(np.argmax(seg))
    if seg[k] < EDGE_MIN or seg[k] < EDGE_RATIO * float(np.median(seg)):
        return None
    return lo + k


def framed(frames, per_picture, W, H):
    """The box of a square webcam (one person or two): the small faces near one side show where it is, its border, an
    edge in the same place in every picture while the game changes, gives the box. None without two borders."""
    import cv2
    small = [(i, f) for i, fs in enumerate(per_picture) for f in fs
             if f[2] < SMALL_FACE * H and not MIDDLE[0] * W < f[0] < MIDDLE[1] * W]
    best = None
    for left in (True, False):
        pts = [(i, f) for i, f in small if (f[0] < W / 2) == left]
        if not pts:
            continue
        ymed = float(np.median([f[1] for _, f in pts]))
        band = [(i, f) for i, f in pts if abs(f[1] - ymed) < 0.08 * H]
        seen = {i for i, _ in band}
        if best is None or len(seen) > len(best[1]):
            best = (left, seen, band)
    if not best or len(best[1]) < max(4, 0.35 * len(frames)):
        return None
    left, _, band = best
    xs, ys = [f[0] for _, f in band], [f[1] for _, f in band]
    fh = float(np.median([f[2] for _, f in band]))
    rx0, rx1 = min(xs) - 1.6 * fh, max(xs) + 1.6 * fh
    ry0, ry1 = min(ys) - 1.4 * fh, max(ys) + 2.2 * fh
    gx = gy = None
    for f in frames:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
        ex, ey = np.abs(np.diff(g, axis=1)), np.abs(np.diff(g, axis=0))
        gx, gy = (ex, ey) if gx is None else (gx + ex, gy + ey)
    gx, gy = gx / len(frames), gy / len(frames)
    cols = gx[int(max(0, ry0)):int(min(H, ry1))].mean(axis=0)
    if left:
        inner, outer = _edge(cols, max(xs) + 0.3 * fh, rx1 + fh), _edge(cols, rx0 - fh, min(xs) - 0.3 * fh)
        x0, x1 = (outer + 1 if outer is not None else max(0.0, rx0)), (inner + 1 if inner is not None else rx1)
    else:
        inner, outer = _edge(cols, rx0 - fh, min(xs) - 0.3 * fh), _edge(cols, max(xs) + 0.3 * fh, rx1 + fh)
        x0, x1 = (inner + 1 if inner is not None else rx0), (outer + 1 if outer is not None else min(W, rx1))
    xa, xb = int(max(0, x0)), int(min(W, x1))
    rows = gy[:, xa:xb].mean(axis=1) if xb - xa > 10 else np.zeros(H - 1)
    top, bottom = _edge(rows, ry0 - fh, min(ys) - 0.5 * fh), _edge(rows, max(ys) + 0.8 * fh, ry1 + fh)
    y0 = top + 1 if top is not None else max(0.0, ry0)
    y1 = bottom + 1 if bottom is not None else min(H, ry1)
    if sum(e is not None for e in (inner, top, bottom)) < 2:
        return None
    if y1 - y0 > 0.8 * (x1 - x0):                       # taller than a camera's picture: a line of the game was taken for
        for r in CAMERA_SHAPES:                         # its border; look where a 16:9 or 4:3 picture would end
            want, tol = (x1 - x0) / r, max(4.0, 0.03 * (x1 - x0))
            e = _edge(rows, y0 + want - 1 - tol, y0 + want - 1 + tol) if top is not None else None
            if e is not None and e + 1 > max(ys):
                y1 = e + 1
                break
            e = _edge(rows, y1 - want - 1 - tol, y1 - want - 1 + tol) if bottom is not None else None
            if e is not None and e + 1 < min(ys):
                y0 = e + 1
                break
    w, h = x1 - x0, y1 - y0
    if not (0.08 * W <= w <= 0.45 * W and 0.1 * H <= h <= 0.6 * H):
        return None
    return {'x': float(x0), 'y': float(y0), 'w': float(w), 'h': float(h), 'shape': 'rect'}


def clamp(cam, W, H):
    """The box in whole pixels inside the picture, its sides even."""
    x, y = max(0, int(round(cam['x']))), max(0, int(round(cam['y'])))
    w, h = min(W - x, int(round(cam['w']))) // 2 * 2, min(H - y, int(round(cam['h']))) // 2 * 2
    return {'x': x, 'y': y, 'w': w, 'h': h, 'shape': cam.get('shape', 'rect')}


def find_webcam(frames, find=None):
    """(the webcam's box or None, why): 'round', 'square', 'no border', 'you' (a normal video: a big face or one in the
    middle), 'no face'."""
    if len(frames) < 6:
        return None, 'no face'
    H, W = frames[0].shape[:2]
    per = [small_faces(f, find) for f in frames]
    face = steady_face(per, W)
    if face and (face[2] > SMALL_FACE * H or MIDDLE[0] * W < face[0] < MIDDLE[1] * W):
        return None, 'you'
    if face:
        cx, cy, fh, at = face
        c = circle([frames[i] for i in at], cx, cy, fh)
        if c:
            x, y, r = c
            return clamp({'x': x - r, 'y': y - r, 'w': 2 * r, 'h': 2 * r, 'shape': 'circle'}, W, H), 'round'
    box = framed(frames, per, W, H)
    if box:
        return clamp(box, W, H), 'square'
    return None, 'no border' if face else 'no face'


# ---------------------------------------------------------------- is the rest a game

def without(img, cam):
    """The picture with the webcam painted over in the middle grey of the picture."""
    out = img.copy()
    if cam:
        out[cam['y']:cam['y'] + cam['h'], cam['x']:cam['x'] + cam['w']] = np.array(img.reshape(-1, 3).mean(0), np.uint8)
    return out


def changes(frames, cam):
    """How much the picture outside the webcam changes from one picture to the next (the middle value, 0-255)."""
    import cv2
    small = [cv2.resize(cv2.cvtColor(without(f, cam), cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA)
             .astype(np.float32) for f in frames]
    d = [float(np.abs(b - a).mean()) for a, b in zip(small, small[1:])]
    return float(np.median(d)) if d else 0.0


def looks(frames, cam, ask=None):
    """The share of the pictures (outside the webcam) that look like a game, or None without the picture model."""
    from . import vision
    if ask is None and not cam and not (vision.here('siglip-vision') or vision.here('siglip-vision-card')):
        return 0.0                                      # (never a big download just to ask it about a vlog)
    imgs = [without(f, cam) for f in frames[::2]]
    got = (ask or (lambda p: vision.scores(vision.image_prints(p), LOOKS)))(imgs)
    if not got:
        return None
    return float(np.mean([max(s, key=s.get) == 'game' for s in got]))


def decide(frames, find=None, ask=None, stream=False):
    """{'gaming': True | False | None (maybe), 'webcam': box or False, 'why': a few words}. stream (EK-030): he said it is a live stream:
    a webcam with a border over a picture that moves is enough (his own stream of 20 Dec: a new game looks so real that the picture
    model called 1 picture of 24 a game)."""
    cam, how = find_webcam(frames, find)
    if how == 'you' or len(frames) < 6:
        return {'gaming': False, 'webcam': False, 'why': 'you fill the picture'}
    moves = changes(frames, cam)
    if moves < MOVES:
        return {'gaming': False, 'webcam': False, 'why': 'the picture around you stands still'}
    if stream and cam:
        return {'gaming': True, 'webcam': cam, 'why': 'a live stream with your webcam over it'}
    share = looks(frames, cam, ask)
    if share is None:
        return {'gaming': None, 'webcam': cam or False, 'why': 'the picture model is missing'}
    if share < GAME_ON:
        return {'gaming': False, 'webcam': False, 'why': 'it does not look like a game'}
    if how == 'no border':                              # a face that stays, and no border: a full-screen camera in a corner
        return {'gaming': None, 'webcam': False, 'why': 'your webcam has no clear border'}
    if not cam:                                         # (an animated film looks like a game to the model: tried)
        return {'gaming': None, 'webcam': False, 'why': 'it looks like a game, but there is no webcam in it'}
    return {'gaming': True, 'webcam': cam, 'why': f'{share:.0%} of the pictures look like a game'}


# ---------------------------------------------------------------- the project

def where_words(cam, W, H):
    """"round, at the right edge" """
    cx, cy = (cam['x'] + cam['w'] / 2) / W, (cam['y'] + cam['h'] / 2) / H
    across = 'left' if cx < 0.4 else 'right' if cx > 0.6 else 'middle'
    up = 'top' if cy < 0.33 else 'bottom' if cy > 0.67 else ''
    return f"{'round' if cam['shape'] == 'circle' else 'square'}, " + (f'{up} {across}' if up else f'at the {across} edge')


def line(pj):
    """What is said to him, one line."""
    cam, name = pj.get('webcam'), pj.get('name')
    got = (f"-> a gaming video: the game with your webcam in it ({where_words(cam, pj['width'], pj['height'])}, "
           f"{cam['w']} x {cam['h']})" if cam else '-> a gaming video, without your webcam in the picture')
    return (got + '. Silence is judged with the game, and nothing zooms by itself.\n'
            f'   Not right? python run.py gamecam {name} --normal (a normal video), --no-webcam, or --box x,y,w,h '
            '(--round). The picture: gamecam.jpg')


def sheet(pdir, pj, img):
    """gamecam.jpg: one picture of the recording with the webcam marked."""
    import cv2
    from .common import imwrite
    out, cam = img.copy(), pj.get('webcam')
    if cam:
        if cam['shape'] == 'circle':
            r = cam['w'] // 2
            cv2.circle(out, (cam['x'] + r, cam['y'] + r), r, (0, 0, 255), 5)
        else:
            cv2.rectangle(out, (cam['x'], cam['y']), (cam['x'] + cam['w'], cam['y'] + cam['h']), (0, 0, 255), 5)
    h = 540
    imwrite(Path(pdir) / 'gamecam.jpg', cv2.resize(out, (int(out.shape[1] * h / out.shape[0]) // 2 * 2, h)))


def look(pdir, quiet=False, find=None, ask=None):
    """Looks at the recording and writes what it is into project.json ("genre" only when nobody set one)."""
    path = Path(pdir) / 'project.json'
    pj = load_json(path, {}) or {}
    srcs = pj.get('sources') or []
    if not srcs:
        die('no recording in this project yet')
    src = max(srcs, key=lambda s: float(s['duration']))
    frames = pictures(src['path'], float(src['duration']), start=float(src.get('in') or 0.0))
    got = decide(frames, find, ask, bool(pj.get('stream_whole')))
    pj = load_json(path, {}) or {}
    pj['gamecam'] = {'gaming': got['gaming'], 'why': got['why']}
    if got['gaming'] and pj.get('genre') in (None, 'gaming'):
        pj.update(genre='gaming', webcam=got['webcam'], gaming=True)
    save_json(path, pj)
    if got['gaming'] and pj.get('genre') == 'gaming':
        sheet(pdir, pj, frames[len(frames) // 2])
        print(line(pj), flush=True)
    elif got['gaming'] is None:
        print(f"   maybe a gaming video ({got['why']}): it is edited as a normal one. If it is a game: python run.py gamecam "
              f"{Path(pdir).name} --no-webcam, or --box x,y,w,h (where your webcam is; --round)", flush=True)
    elif not quiet:
        print(f"-> not a gaming video ({got['why']}): edited as a normal one")
    return pj


def after_ingest(pdir):
    """`ingest`'s call: once a project, in a process of its own (the picture model leaves the card's memory again)."""
    import subprocess
    import sys
    pj = load_json(Path(pdir) / 'project.json', {}) or {}
    if os.environ.get('EDITKARO_GAMECAM') == 'off' or not on() or 'gamecam' in pj or 'webcam' in pj or pj.get('genre') not in (None, 'gaming'):
        return
    from .common import ROOT
    r = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'editkaro.gamecam', str(pdir), '--quiet'], cwd=str(ROOT),
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace')
    if r.returncode == 0 and r.stdout.strip():
        print(r.stdout.rstrip(), flush=True)
    first_set(pdir)


def first_set(pdir):
    """EK-049: the first gaming video brings the gaming library's first set; no other kind of video ever does."""
    if game(pdir) is not None:
        from . import funfill
        funfill.beside(pdir)


def set_by_hand(pdir, box=None, round_=False, none=False, normal=False):
    path = Path(pdir) / 'project.json'
    pj = load_json(path, {}) or {}
    if normal:
        pj['gaming'] = False
        if pj.get('genre') == 'gaming':                 # what the video is about is decided again, as for every video
            pj['genre'] = None
        save_json(path, pj)
        print(f"-> {pj['name']} is edited as a normal video. Next: python run.py takes {pj['name']}")
        return pj
    if box:
        x, y, w, h = box
        if max(box) <= 1.0:                             # shares of the picture
            x, w, y, h = x * pj['width'], w * pj['width'], y * pj['height'], h * pj['height']
        cam = clamp({'x': x, 'y': y, 'w': w, 'h': h, 'shape': 'circle' if round_ else 'rect'}, pj['width'], pj['height'])
        if cam['w'] < 40 or cam['h'] < 40:
            die('that box is outside the picture, or too small. Four numbers from the top left corner: x,y,width,height')
        pj['webcam'] = cam
    if none:
        pj['webcam'] = False
    pj.update(genre='gaming', gaming=True, gamecam={'gaming': True, 'why': 'you said so'})
    save_json(path, pj)
    src = pj['sources'][0]
    frames = pictures(src['path'], float(src['duration']), 1, float(src.get('in') or 0.0))
    if frames:
        sheet(pdir, pj, frames[0])
    print(line(pj))
    return pj


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--box', help='where the webcam is: x,y,width,height in pixels (or shares of the picture, 0 to 1)')
    ap.add_argument('--round', action='store_true', help='with --box: the webcam is round')
    ap.add_argument('--no-webcam', action='store_true', help='a game without your webcam in the picture')
    ap.add_argument('--normal', action='store_true', help='not a gaming video: edit it as a normal one')
    ap.add_argument('--again', action='store_true', help='look at the recording again')
    ap.add_argument('--quiet', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.box or a.no_webcam or a.normal:
        box = None
        if a.box:
            try:
                box = [float(v) for v in a.box.replace(' ', '').split(',')]
                assert len(box) == 4
            except (ValueError, AssertionError):
                die('--box needs four numbers: x,y,width,height (example: --box 1580,380,326,326 --round)')
        set_by_hand(pdir, box, a.round, a.no_webcam, a.normal)
        first_set(pdir)
        return
    pj = load_json(pdir / 'project.json', {}) or {}
    if not on():
        print('"gaming" is false in settings.json: every video is edited as a normal one')
        return
    if a.again or 'gamecam' not in pj:
        look(pdir, a.quiet)
    elif game(pj):
        print(line(pj))
    else:
        print(f"-> edited as a normal video ({(pj.get('gamecam') or {}).get('why')}). A game? --again, --box or --no-webcam")


if __name__ == '__main__':
    main()
