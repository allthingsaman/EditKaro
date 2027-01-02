"""How his face gets large in a gaming video (EK-030 phase 2): the whole picture moves towards his webcam, as in the edited videos
measured for it (docs/knowledge/gaming.md). The game stays in the picture, his face is 1.5 to 2.2 times as big.

  glide   0.35 s in, 0.3 s out, eased at both ends    a laugh, a joke, a word to the viewers
  jump    there in one frame, and back in one frame    a scream, a crash, rage
  creep   2 to 3 s, slowly, there when it happens     dread, a stare before a fail
  large   (EK-028) his webcam big in the middle over a blurred game: for the strongest one or two of a video

Code offers a movement from what it measured (`offer`), the helper that looks at the pictures decides. Settings
"gaming_face_moves": "large" = only the last one, as before EK-030.

A moved stretch is an opaque clip of its own above the recording (V2): in Resolve he deletes it and the normal picture is back.
(Resolve's scripts can't set a moving zoom on the Edit page: checked again on 25 Dec 2026, version 21.2.1.) It is worked on in the video's
own colours (YUV), so it can't change a shade, and its first and last picture are the recording's own.
What the game's characters say stays where it was, sharp: its letters are taken out of the picture that moves and laid back over it.
"""
import hashlib
import json
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from .common import load_json, rebuild_all, save_json

MOVES = ('glide', 'jump', 'creep')
WORDS = {'glide': 'the picture glides to your webcam', 'jump': 'the picture jumps to your webcam', 'creep': 'the picture creeps to your webcam',
         'large': 'big in the middle'}
IN_S, OUT_S = 0.35, 0.3
CREEP_S, CREEP_LEAST = 2.5, 1.5    # it takes this long; less room than CREEP_LEAST before it happens: no creep
MORE = 0.03                       # while it stays, it goes on this much closer
TIMES = (1.5, 2.2)                # his face gets this much bigger
STRONGER = 1.15                   # a jump (a scream, a crash) goes this much further than the others
CAM_MOST = 0.9                    # EK-037: his gaming card asks for more: his webcam at most this share of the height (his face about 45 %)
PER_MIN, APART_S = 3, 6.0         # at most this many in any minute, at least this far apart
TOGETHER_S, TOGETHER_MOST = 4.0, 6.0   # two reactions this near with a lively face between them are one, up to this long
LIVELY = 0.5
BIG_MOST = 2                      # the big one in the middle, in a whole video
GREY_APART = 180.0                # a dry line in black and white, at most once in this long
SMILE_ON, SMILE_S = 0.80, 0.4     # a clear smile that is no reaction yet: "maybe", he decides on the storyboard
MAYBE_MOST = 8
RISE, RISE_S = 0.5, 0.3           # a face that changes this much this fast: sudden
SHARP = 0.35


def on(cfg):
    return str((cfg or {}).get('gaming_face_moves', 'auto') or 'auto').lower() != 'large'


# ---------------------------------------------------------------- how far, how fast

# EK-037: `look` in the functions below = the lines of his gaming card in use for this video (stylekinds.in_use), {} or None without one:
# then every number is the one written above.

def scale_of(cam, W, H, share, move='jump', look=None):
    """How much closer the picture comes: his webcam gets about `share` of the picture's height, his face TIMES as big. (Without a
    movement: the furthest any of them goes.)"""
    more = (look or {}).get('jump_more', STRONGER) if move == 'jump' else 1.0
    if (look or {}).get('face_times'):
        return round(max(1.1, min(look['face_times'] * more, CAM_MOST * H / cam['h'])), 3)
    s = float(share) * min(H, W) / cam['h'] * more
    return round(min(TIMES[1], max(TIMES[0], s)), 3)


def target(cam, W, H, s):
    """The point (x, y) that stays where it is while the picture comes closer: at scale s his webcam is as near to the middle as
    the picture's edges allow. It is inside the picture, so nothing outside is ever seen."""
    w, h = W / s, H / s
    x = min(max(0.0, cam['x'] + cam['w'] / 2 - w / 2), W - w)
    y = min(max(0.0, cam['y'] + cam['h'] / 2 - h / 2), H - h)
    return min(W, x * s / (s - 1)), min(H, y * s / (s - 1))


def cam_at(cam, W, H, s, whole=None):
    """Where his webcam is on the screen at scale s: (x0, y0, x1, y1), shares. whole: the scale the movement goes to, when s is on the way there."""
    fx, fy = target(cam, W, H, whole or s)
    x, y = fx * (1 - 1 / s), fy * (1 - 1 / s)
    return tuple(round(v, 4) for v in ((cam['x'] - x) * s / W, (cam['y'] - y) * s / H, (cam['x'] + cam['w'] - x) * s / W,
                                       (cam['y'] + cam['h'] - y) * s / H))


def _ease(x):
    """0 to 1, slow at both ends."""
    x = np.clip(x, 0.0, 1.0)
    return np.where(x < 0.5, 4 * x ** 3, 1 - (2 - 2 * x) ** 3 / 2)


def scales(move, n, fps, s, arrive=None, cut_after=False, look=None):
    """The scale of each of n frames. arrive: the frame a creep is there; cut_after: the recording is cut right after it, so it
    stays to the end and the cut itself brings the normal picture back."""
    fps, k, look = float(fps), np.arange(n, dtype=float), look or {}
    out = 1.0 if move == 'jump' or cut_after else _ease((n - k) / (look.get('out_s', OUT_S) * fps + 1))
    if move == 'jump':
        come, there = np.ones(n), 0
    elif move == 'creep':
        there = max(1, n - 1 if arrive is None else arrive)
        x = np.clip((k + 1) / (there + 1), 0, 1)
        come = x * x * (3 - 2 * x)
    else:
        there = max(1, round(look.get('glide_s', IN_S) * fps))
        come = _ease((k + 1) / (there + 1))
    e = np.minimum(come, out) if move != 'creep' else come * out
    on_ = 1 + MORE * np.clip((k - there) / max(1.0, n - there), 0, 1)
    return (s * on_) ** e


# ---------------------------------------------------------------- which one

def sudden(samples, r, step):
    """Did his face change from one moment to the next when the reaction r (recording seconds) started?"""
    near = [(s['t'], max(s['ex'].get('happiness', 0.0), s['ex'].get('surprise', 0.0))) for s in samples
            if s.get('ex') and r['a'] - 0.8 <= s['t'] <= r['a'] + 0.5]
    return any(b[1] - a[1] >= RISE and b[0] - a[0] <= RISE_S + step for k, a in enumerate(near) for b in near[k + 1:])


def offer(r, samples, step, fails=(), look=None):
    """The movement for a reaction: what code would do."""
    if (look or {}).get(f"move_{r['kind']}"):           # EK-037: as in the videos he chose
        return look[f"move_{r['kind']}"]
    before = [a for a, *_ in fails if r['peak'] - 0.5 <= a <= r['peak'] + 6.0]
    if before and r['kind'] in ('shock', 'fail'):       # his face knew it before the screen said so
        return 'creep'
    if r['kind'] == 'shock' or r['kind'] == 'fail' and sudden(samples, r, step):
        return 'jump'
    return 'glide'


def smiles(samples, fps, reactions):
    """[(a, b, peak, score)] clear smiles that are no reaction: the "maybe" list (recording seconds)."""
    from .gaming import held_runs
    got = [s for s in samples if s.get('face') and s.get('ex')]
    if not got:
        return []
    ts, happy = np.array([s['t'] for s in got]), np.array([s['ex'].get('happiness', 0.0) for s in got])
    out = []
    for i, j in held_runs(ts, happy >= SMILE_ON, SMILE_S, 1 / fps):
        a, b, k = float(ts[i]), float(ts[j]) + 1 / fps, i + int(np.argmax(happy[i:j + 1]))
        if not any(r['a'] - 2.0 < b and r['b'] + 2.0 > a for r in reactions):
            out.append((round(a, 2), round(b, 2), round(float(ts[k]), 2), round(float(happy[k]), 2)))
    return out


def lively(samples, a, b):
    """Does his face stay lively from a to b (recording seconds)?"""
    some = [max(s['ex'].get('happiness', 0.0), s['ex'].get('surprise', 0.0)) for s in samples if s.get('ex') and a <= s['t'] <= b]
    return not some or float(np.median(some)) >= LIVELY


def readable(cam, W, H, s):
    """box -> True when a line of the game there doesn't run over his large webcam (then it stays, sharp)."""
    x0, y0, x1, y1 = cam_at(cam, W, H, s * (1 + MORE))
    return lambda box: bool(box) and (box[1] >= y1 or box[3] <= y0 or box[0] >= x1 or box[2] <= x0)


# ---------------------------------------------------------------- the pictures

def parts(timeline, f0, n):
    """[(file, its second, frames, recording second)] of timeline frames f0 .. f0 + n, one a piece of V1."""
    fps, out, f = Fraction(timeline['fps']), [], f0
    for it in sorted(timeline['tracks']['V1'], key=lambda x: x['rec_f']):
        if it['rec_f'] + it['len_f'] <= f or f >= f0 + n:
            continue
        if it['rec_f'] > f:                             # (a hole: nothing to move after it)
            break
        k, m = f - it['rec_f'], min(it['rec_f'] + it['len_f'], f0 + n) - f
        out.append((timeline['media'][it['media']]['path'], float(it['src_in']) + float(k / fps), m,
                    float((it.get('rec_range') or (0.0,))[0]) + float(k / fps)))
        f += m
    return out


def _pictures(path, t, n, W, H, fps):
    """n pictures (H*3/2 x W, YUV 4:2:0) from second t, frame on frame with the timeline (as `gameviews._read`)."""
    size, last, k = W * H * 3 // 2, None, 0
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t - 0.5 / float(fps)):.6f}', '-i', str(path), '-vf',
                          f'scale={W}:{H},setpts=PTS-STARTPTS,fps={fps.numerator}/{fps.denominator}', '-frames:v', str(n), '-an', '-f', 'rawvideo',
                          '-pix_fmt', 'yuv420p', '-'], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    try:
        while k < n:
            buf = p.stdout.read(size)
            if len(buf) == size:
                last = np.frombuffer(buf, np.uint8).reshape(H * 3 // 2, W)
            elif last is None:
                raise RuntimeError(f'no picture at {t:.2f} s of {path}')
            yield last
            k += 1
    finally:
        p.stdout.close()
        p.wait()


def _tags(path):
    """The colour names written in the recording, for the clip made from it (without them a player could show another shade)."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=color_space,color_primaries,color_transfer',
                        '-of', 'json', str(path)], capture_output=True, text=True, encoding='utf-8', stdin=subprocess.DEVNULL)
    got = ((json.loads(r.stdout or '{}').get('streams') or [{}])[0]) if r.returncode == 0 else {}
    return [x for flag, k in (('-colorspace', 'color_space'), ('-color_primaries', 'color_primaries'), ('-color_trc', 'color_transfer'))
            if got.get(k) and got[k] not in ('unknown', 'reserved', 'gbr') for x in (flag, got[k])]


def _planes(yuv, W, H):
    q = H // 2 * (W // 2)
    flat = yuv.reshape(-1)
    return yuv[:H], flat[W * H:W * H + q].reshape(H // 2, W // 2), flat[W * H + q:W * H + 2 * q].reshape(H // 2, W // 2)


def closer(yuv, s, fx, fy, W, H, sharp=SHARP):
    """One picture at scale s around (fx, fy), a little sharper the closer it is."""
    import cv2
    y, u, v = _planes(yuv, W, H)
    x0, y0, k = fx * (1 - 1 / s), fy * (1 - 1 / s), 1 / s
    flags = cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP
    big = cv2.warpAffine(y, np.float32([[k, 0, x0 + 0.5 * k - 0.5], [0, k, y0 + 0.5 * k - 0.5]]), (W, H), flags=flags, borderMode=cv2.BORDER_REPLICATE)
    if sharp and s > 1.02:
        a = sharp * min(1.0, (s - 1) / 0.5)
        big = cv2.addWeighted(big, 1 + a, cv2.GaussianBlur(big, (0, 0), 1.1 * s), -a, 0)
    # (the colours are half as wide and high; each sits on the left of its two pixels, between its two lines)
    M = np.float32([[k, 0, (x0 + 0.5 * k - 0.5) / 2], [0, k, (y0 + k - 1) / 2]])
    return big, *(cv2.warpAffine(c, M, (W // 2, H // 2), flags=flags, borderMode=cv2.BORDER_REPLICATE) for c in (u, v))


def lines_kept(yuv, boxes, W, H):
    """What the game's characters say, for one picture: (the picture without its letters, a function that lays them back)."""
    import cv2
    from .gameviews import letters
    x0, y0 = max(0, int(min(b[0] for b in boxes) * W) - 24) // 2 * 2, max(0, int(min(b[1] for b in boxes) * H) - 24) // 2 * 2
    x1, y1 = min(W, int(max(b[2] for b in boxes) * W) + 24) // 2 * 2, min(H, int(max(b[3] for b in boxes) * H) + 24) // 2 * 2
    y, u, v = _planes(yuv, W, H)
    here, half = y[y0:y1, x0:x1], (slice(y0 // 2, y1 // 2), slice(x0 // 2, x1 // 2))
    m = 0.008
    pic = letters(np.dstack([here] * 3), [((b[0] - m) * W - x0, (b[1] - m) * H - y0, (b[2] + m) * W - x0, (b[3] + m) * H - y0) for b in boxes])
    ink, a = pic[..., 0].astype(np.float32), pic[..., 3].astype(np.float32) / 255
    gone = cv2.dilate((a > 0.12).astype(np.float32), np.ones((5, 5), np.uint8))        # the letters and their edge, filled from around
    some = cv2.GaussianBlur(1 - gone, (0, 0), 9) + 1e-3
    fill = cv2.GaussianBlur(here.astype(np.float32) * (1 - gone), (0, 0), 9) / some
    clean = yuv.copy()
    clean[y0:y1, x0:x1] = np.where(gone > 0, fill, here).astype(np.uint8)
    a2 = cv2.resize(a, (a.shape[1] // 2, a.shape[0] // 2), interpolation=cv2.INTER_AREA)
    colours = [c[half].astype(np.float32).copy() for c in (u, v)]

    def back(big, *small):
        big[y0:y1, x0:x1] = np.clip(big[y0:y1, x0:x1] * (1 - a) + ink * a, 0, 255).astype(np.uint8)
        for c, own in zip(small, colours):
            c[half] = np.clip(c[half] * (1 - a2) + own * a2, 0, 255).astype(np.uint8)
    return clean, back


def draw(out, pieces, ss, cam, W, H, fps, s, rows=(), grey=False):
    """The moved stretch as a silent clip: pieces from `parts`, ss a scale a frame, rows from `gameviews.story_rows`. Kept while
    nothing changed. -> its path"""
    from . import card
    from .gameviews import NEAR_FPS
    out, n = Path(out), sum(p[2] for p in pieces)
    near = 1.0 / NEAR_FPS
    rows = [(t, [b for _, b in lines if b]) for t, lines in rows if any(r - near < t < r + m / float(fps) + near for _, _, m, r in pieces)]
    sig = hashlib.md5(json.dumps([[[p, round(t, 5), m] for p, t, m, _ in pieces], [round(float(x), 5) for x in ss], cam, W, H, str(fps), rows, grey]).encode()
                      + Path(__file__).read_bytes()).hexdigest()
    note = out.with_suffix('.json')
    if not rebuild_all() and out.is_file() and (load_json(note, {}) or {}).get('sig') == sig:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    fx, fy = target(cam, W, H, s)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H}', '-framerate',
                          f'{fps.numerator}/{fps.denominator}', '-i', 'pipe:0', '-an', *card.x264_or_card('polish-video', H, 17, ('-pix_fmt', 'yuv420p')),
                          *_tags(pieces[0][0]), '-color_range', 'tv', '-movflags', '+faststart',
                          str(out)], stdin=subprocess.PIPE)
    k = 0
    try:
        for path, t, m, rec in pieces:
            for j, yuv in enumerate(_pictures(path, t, m, W, H, fps)):
                sec = rec + j / float(fps)
                boxes = [b for r, bs in rows if abs(r - sec) <= near for b in bs]
                back = None
                if boxes:
                    yuv, back = lines_kept(yuv, boxes, W, H)
                y, u, v = closer(yuv, float(ss[k]), fx, fy, W, H)
                if grey:
                    u, v = np.full_like(u, 128), np.full_like(v, 128)
                if back:
                    y, u, v = (x if x.flags.writeable else x.copy() for x in (y, u, v))
                    back(y, u, v)
                p.stdin.write(y.tobytes() + u.tobytes() + v.tobytes())
                k += 1
    finally:
        p.stdin.close()
        p.wait()
    if p.returncode or k != n:
        out.unlink(missing_ok=True)
        raise RuntimeError(f'{out.name} was not written')
    save_json(note, {'sig': sig})
    return out
