"""EK-041 What an entertainment video has beyond memes: music that starts and stops with a moment, a look on the picture for a few seconds (the
fake-sad grey with rain, a colour, a picture that bends as in a funny mirror, an old film, a shake), a viewer's comment drawn as one, and the words on a meme that say who
it stands for. fun.py decides what comes where and calls this.

- Music: one file for each piece, at its level already: under his voice while he talks, nearer in his pauses ("level": "full" in a montage).
  It lies on A2, the video's stops pause it, and it ends dead when a joke follows ("until": "U7"), else with a short fade.
- A look: the picture on screen (his large face too), changed frame by frame, as one clip on V6 over the video. Take the clip away in Resolve
  and the plain picture is there.
- A comment: the words come from the stream's saved chat or from what he read out (fun.py refuses any other), the name is a grey bar.
"""
import hashlib
import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from .common import rate

LOOKS = ('sad', 'tint', 'bend', 'old', 'shake', 'bars')      # (the bars, EK-043: textmotion.py draws them over the video)
# music's loudest part next to his voice: under it, in his pauses, "full", "full" under it (27 Dec 2026: 3 dB more than at first: a tune's average lies 4 dB
UNDER_DB, PAUSE_DB, FULL_DB, FULL_TALK_DB = -9.0, -3.0, -1.0, -7.0      # under its loudest part, so it was 16 dB under him, the quiet track he doesn't want)
TO_709 = 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p'       # drawn pictures back to a recording's own colours
TAGS_709 = ('-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv')
JOIN_S = 0.6                   # a pause shorter than this doesn't bring the music up
MUSIC_S, MUSIC_MOST = 8.0, 60.0
BEFORE_HIT = 0.3               # music stops this long before the joke it leads to
TINTS = {'red': (255, 40, 30), 'green': (60, 255, 90), 'blue': (50, 120, 255), 'yellow': (255, 200, 40), 'purple': (170, 60, 255), 'pink': (255, 90, 170)}


# ---------------------------------------------------------------- music

LIVELY = ('chase', 'win', 'cold')      # these start where the tune is awake already, not on its soft beginning


def music_start(path, mood=None):
    """The second a tune begins for the ear: past the silence and a slow fade in; for a chase or a win, where it is loud for the first time."""
    from .polish import SR, _decode
    x = _decode(path)
    step = SR // 10
    loud = np.sqrt(np.mean(np.square(x[:len(x) // step * step].reshape(-1, step)), axis=1)) if len(x) >= step else np.zeros(1)
    want = (0.7 if mood in LIVELY else 0.35) * float(np.percentile(loud, 90))
    return round(max(0.0, int(np.argmax(loud > want)) / 10 - 0.05), 2) if want > 0 else 0.0


def levels(n, start, speech, full, sr):
    """The level (dB next to his voice) at each of n samples of a piece that starts at clean second `start`."""
    talk, rest = (FULL_TALK_DB, FULL_DB) if full else (UNDER_DB, PAUSE_DB)
    pts = [(0.0, rest)]
    joined = []
    for a, b in sorted(speech):
        if joined and a - joined[-1][1] < JOIN_S:
            joined[-1][1] = max(b, joined[-1][1])
        else:
            joined.append([a, b])
    for a, b in joined:
        a, b = a - start, b - start
        if b <= 0 or a >= n / sr:
            continue
        pts += [(a - 0.12, rest), (a, talk), (b, talk), (b + 0.4, rest)]
    pts.sort(key=lambda p: p[0])
    t = np.arange(n, dtype=np.float32) / sr
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts]).astype(np.float32)


def write_music(row, start, length, speech, out, full=False, dead=False):
    """The piece as the timeline plays it: its level against his words in it. -> path"""
    import soundfile as sf

    from .polish import SR, VOICE_LUFS, max_momentary
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f"{float(row.get('in') or 0.0):.3f}", '-t', f'{length + 0.1:.3f}', '-i', row['path'], '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32)
    x = x[:len(x) // 2 * 2].reshape(-1, 2)
    n = int(round(length * SR))
    if not len(x):
        raise RuntimeError('no sound in it')
    if len(x) < n:                                       # (a short piece, played again)
        x = np.tile(x, (n // len(x) + 1, 1))
    x = x[:n]
    loud = max_momentary(row['path'], float(row.get('in') or 0.0), length)      # (this stretch: a tune that grows starts far under its loudest part)
    if loud is None or loud < -45:
        loud = row.get('max_m') if row.get('max_m') is not None else -14.0
    gain = levels(n, start, speech, full, SR) + VOICE_LUFS - float(loud)
    env = np.power(10.0, gain / 20)
    a, b = min(n, int(0.06 * SR)), min(n, int((0.02 if dead else min(0.9, length / 4)) * SR))
    env[:a] *= np.linspace(0, 1, a, dtype=np.float32)
    env[n - b:] *= np.cos(np.linspace(0, np.pi / 2, b, dtype=np.float32))
    y = np.clip(x * env[:, None], -0.98, 0.98)
    sf.write(str(out), y, SR, subtype='PCM_16')
    return out


# ---------------------------------------------------------------- the picture on screen, frame by frame

def pictures(timeline, f0, n, W, H):
    """RGB pictures of clean frames f0 ... as the video shows them: a full-screen clip or his large face (V2), else the recording with its zoom."""
    from .graphics import _frames, _segments, _src_t, _work_size, to_screen
    fps, last, k = rate(timeline['fps']), np.zeros((H, W, 3), np.uint8), 0
    v2 = sorted((it for it in timeline['tracks'].get('V2') or [] if it.get('layout', 'full') == 'full'), key=lambda it: it['rec_f'])
    f, end = f0, f0 + n
    while f < end:
        over = next((it for it in v2 if it['rec_f'] <= f < it['rec_f'] + it['len_f']), None)
        if over:
            cnt = min(end, over['rec_f'] + over['len_f']) - f
            m = timeline['media'][over['media']]
            got = _frames(m['path'], over['src_in'] + float(Fraction(f - over['rec_f']) / fps), cnt, W, H, fps)
            zoom = None
        else:
            nxt = min([it['rec_f'] for it in v2 if it['rec_f'] > f] + [end])
            seg = next(iter(_segments(timeline, f, nxt - f)), None)
            if seg is None or seg[1] > f:                    # (no picture of the recording there)
                yield last
                f += 1
                continue
            p, a, cnt = seg
            m = timeline['media'][p['media']]
            sw, sh = _work_size(m)
            got, zoom = _frames(m['path'], _src_t(timeline, p, a), cnt, max(sw, W), max(sh, H) if sw >= W else int(round(sh * W / sw)), fps), p.get('zoom')
        k = 0
        for rgb in got:
            last = to_screen(rgb, zoom, W, H) if zoom or rgb.shape[:2] != (H, W) else rgb
            yield last
            k += 1
            if k == cnt:
                break
        for _ in range(cnt - k):                             # (the file ended a frame early)
            yield last
        f += cnt


# ---------------------------------------------------------------- the looks

def _drops(img, k, W, H, fps, drops, snow):
    import cv2
    t = k / float(fps)
    layer = np.zeros((H // 2, W // 2), np.uint8)
    for x, y, v, size in drops:
        yy = (y + v * t) % 1.15 - 0.08
        if snow:
            xx = (x + 0.012 * math.sin(2 * t + 40 * x)) % 1.0
            cv2.circle(layer, (int(xx * W / 2), int(yy * H / 2)), max(1, int(size * H / 420)), 235, -1, cv2.LINE_AA)
        else:
            x1, y1 = int(x * W / 2 - 3), int(yy * H / 2)
            cv2.line(layer, (x1, y1), (x1 - int(0.10 * size * H / 24), y1 + int(size * H / 24)), 150, 1, cv2.LINE_AA)
    a = cv2.merge([cv2.resize(layer, (W, H), interpolation=cv2.INTER_LINEAR)] * 3)
    return cv2.add(cv2.multiply(img, 255 - a, scale=1 / 255), cv2.convertScaleAbs(a, alpha=235 / 255))


def _edge_dark(W, H, much=0.45):
    """255 in the middle, darker to the edges, as an 8-bit picture to multiply with."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = ((x / W - 0.5) ** 2 + (y / H - 0.5) ** 2) * 2
    return np.repeat((255 * (1 - much * np.clip(d, 0, 1))).astype(np.uint8)[..., None], 3, 2)


def _bent(img, much, t, grid):
    """The whole picture as a funny mirror shows it: it swings in waves. (Never his face alone: this is a joke with the picture, not a changed face.)"""
    import cv2
    H, W = img.shape[:2]
    x, y = grid
    a = much * 0.022 * H
    s = 1 / 1.06                                             # (a little nearer, so that no edge is seen)
    mx = (x - W / 2) * s + W / 2 + a * np.sin(2 * math.pi * (1.6 * y / H + 0.9 * t))
    my = (y - H / 2) * s + H / 2 + a * np.sin(2 * math.pi * (1.1 * x / H - 0.7 * t))
    return cv2.remap(img, (mx + np.zeros_like(y)).astype(np.float32), (my + np.zeros_like(x)).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def look_frames(pics, job, W, H, fps):
    """The pictures with the look on them. job: {"look", "s", "colour", "weather", "text", "words": RGBA}"""
    import cv2
    kind, n = job['look'], max(1, int(round(job['s'] * float(fps))))
    rng = np.random.default_rng(7)
    weather = job.get('weather', 'rain') if kind == 'sad' else job.get('weather')
    drops = [(rng.random(), rng.random(), (rng.random() * 0.12 + 0.10) if weather == 'snow' else rng.random() * 0.7 + 1.5, rng.random() + 0.6)
             for _ in range(110 if weather == 'snow' else 230)] if weather in ('rain', 'snow') else []
    dark = _edge_dark(W, H, 0.5) if kind in ('sad', 'old') else _edge_dark(W, H, 0.18) if kind == 'tint' else None
    colour = TINTS.get(job.get('colour'), TINTS['red'])
    light = np.arange(256, dtype=np.float32) / 255
    paint = [np.clip(c * (0.25 + 0.95 * light) * 0.55, 0, 255).astype(np.uint8) for c in colour]
    scratch = [(rng.random(), rng.random()) for _ in range(6)]
    grid = (np.arange(W, dtype=np.float32)[None, :], np.arange(H, dtype=np.float32)[:, None])
    words = job.get('words')
    for k, img in enumerate(pics):
        if k >= n:
            break
        come, t = min(1.0, (k + 1) / (0.25 * float(fps))), k / float(fps)
        if kind in ('sad', 'old', 'tint'):
            grey = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
            if kind == 'sad':
                full = cv2.convertScaleAbs(cv2.merge([grey] * 3), alpha=0.92)
            elif kind == 'old':
                much = 0.92 * (0.93 + 0.07 * math.sin(31 * t) * math.sin(17 * t))
                full = cv2.merge([cv2.convertScaleAbs(grey, alpha=much * c) for c in (1.05, 0.93, 0.74)])
            else:
                full = cv2.addWeighted(img, 0.45, cv2.merge([cv2.LUT(grey, x) for x in paint]), 1.0, 0)
            full = cv2.multiply(full, dark, scale=1 / 255)
            out = full if come >= 1 else cv2.addWeighted(img, 1 - come, full, come, 0)
            if kind == 'old':
                for j, (x, p) in enumerate(scratch):
                    if math.sin(9 * t + 20 * p) > 0.55:
                        at = int(((x + 0.01 * int(8 * t + j)) % 1) * W)
                        cv2.line(out, (at, 0), (at, H), (205, 190, 160), 1)
        elif kind == 'bend':
            out = _bent(img, come, t, grid)
        else:                                                # shake: hard at first, then calm
            much = max(0.0, 1 - t / max(0.2, job['s'])) * 0.018 * H
            s = 1.05
            dx, dy = much * math.sin(83 * t + 1), much * math.sin(97 * t)
            out = cv2.warpAffine(img, np.array([[s, 0, W * (1 - s) / 2 + dx], [0, s, H * (1 - s) / 2 + dy]], np.float32), (W, H), borderMode=cv2.BORDER_REPLICATE)
        if drops:
            out = _drops(out, k, W, H, fps, drops, weather == 'snow')
        if words is not None:
            out = put(out, words, job.get('words_at') or (0.5, 0.82))
        yield out


def put(page, pic, at):
    """RGBA pic laid on an RGB page, its middle at `at` (shares)."""
    H, W = page.shape[:2]
    h, w = min(H, pic.shape[0]), min(W, pic.shape[1])
    pic = pic[:h, :w]
    x, y = int(min(max(0, at[0] * W - w / 2), W - w)), int(min(max(0, at[1] * H - h / 2), H - h))
    a = pic[..., 3:].astype(np.uint16)
    page = page.copy()
    page[y:y + h, x:x + w] = ((pic[..., :3] * a + page[y:y + h, x:x + w] * (255 - a)) // 255).astype(np.uint8)
    return page


def make_look(job, timeline, f0, out_dir, name):
    """The look as a clip of its own (H.264, no sound). -> (path, frames)"""
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    n = min(max(1, int(round(job['s'] * float(fps)))), timeline['frames'] - f0)
    under = [(it['media'], it['rec_f'], it['len_f'], it.get('src_in'), it.get('zoom')) for tr in ('V1', 'V2') for it in timeline['tracks'].get(tr) or []
             if it['rec_f'] < f0 + n and it['rec_f'] + it['len_f'] > f0]
    sig = hashlib.md5(json.dumps([4, {k: v for k, v in job.items() if k != 'words'}, f0, n, W, H, str(fps), under, timeline.get('zooms')], sort_keys=True, default=str).encode()).hexdigest()[:8]
    out = Path(out_dir) / f'{name}-{sig}.mp4'
    if out.exists():
        return out, n
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', f'{fps.numerator}/{fps.denominator}', '-i', '-', '-an', '-vf', TO_709,
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '15', *TAGS_709, str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for page in look_frames(pictures(timeline, f0, n, W, H), job, W, H, fps):
            p.stdin.write(np.ascontiguousarray(page).tobytes())
    except (BrokenPipeError, OSError):
        pass
    err = p.communicate()[1]
    if p.returncode or not out.exists():
        out.unlink(missing_ok=True)
        raise RuntimeError((err or b'').decode('utf-8', 'replace').strip()[-300:] or 'ffmpeg failed')
    return out, n


# ---------------------------------------------------------------- a viewer's comment, and who a meme stands for

def comment_picture(text, W, H, size=0.042):
    """A comment as the site draws one: a round picture without a face, a grey bar where the name was, the words. -> RGBA"""
    from PIL import Image, ImageDraw

    from . import textdraw
    from .polish import font_for
    px = max(16, int(size * H))
    font = font_for(text, px)
    probe = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    most, rows, now = int(0.40 * W), [], ''
    for w in text.split():
        if now and textdraw.length(probe, f'{now} {w}', font) > most:
            rows.append(now)
            now = w
        else:
            now = f'{now} {w}'.strip()
    rows = (rows + [now])[:4]
    asc, desc = font.getmetrics()
    step, pad, head = int((asc + desc) * 1.08), int(px * 0.7), int(px * 1.9)
    wide = max(int(max(textdraw.length(probe, r, font) for r in rows)), int(px * 7))
    w, h = head + wide + 3 * pad, pad * 2 + int(px * 1.25) + step * len(rows) + int(px * 1.15)
    im = Image.new('RGBA', (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 2 * w - 1, 2 * h - 1), int(px * 1.1), fill=(255, 255, 255, 250))
    r = int(head * 0.9)
    d.ellipse((2 * pad, 2 * pad, 2 * pad + 2 * r, 2 * pad + 2 * r), fill=(126, 87, 194, 255))
    d.ellipse((2 * pad + int(r * 0.62), 2 * pad + int(r * 0.34), 2 * pad + int(r * 1.38), 2 * pad + int(r * 1.10)), fill=(236, 230, 246, 255))
    d.pieslice((2 * pad + int(r * 0.3), 2 * pad + int(r * 1.18), 2 * pad + int(r * 1.7), 2 * pad + int(r * 2.6)), 180, 360, fill=(236, 230, 246, 255))
    x = pad * 2 + head
    d.rounded_rectangle((2 * x, 2 * pad + int(px * 0.3), 2 * x + int(px * 8.4), 2 * pad + int(px * 1.7)), int(px * 0.5), fill=(188, 192, 200, 255))      # the name: a bar
    y = 2 * (h - pad - int(px * 0.62))
    for k, up in enumerate((True, False)):                   # thumbs up and down, no number
        cx, s = 2 * x + int(px * (0.7 + 3.2 * k)), int(px * 0.42)
        a = (cx - s, y + s, cx + s, y + s, cx, y - s) if up else (cx - s, y - s, cx + s, y - s, cx, y + s)
        d.polygon(a, outline=(110, 114, 122, 255), width=max(2, px // 12))
    im = im.resize((w, h), Image.LANCZOS)
    for k, line in enumerate(rows):
        textdraw.text(im, (x, pad + int(px * 1.15) + k * step), line, font, (24, 26, 30, 255))
    return np.array(im)


def labels_of(job):
    """[(text, (cx, cy))]: "label": "Chat", or up to three: [{"text": "Me", "at": [0.3, 0.2]}, ...]."""
    got = job.get('label')
    if not got:
        return []
    if isinstance(got, str):
        return [(got, (0.5, 0.11))]
    return [(str(x['text']), tuple(float(v) for v in x.get('at') or (0.5, 0.11))) for x in got[:3] if isinstance(x, dict) and x.get('text')]


def on_top(pics, label, W, H):
    """Pictures of a clip over the game with the label above them. -> (pictures, how many pixels were added on top)"""
    from .fundraw import words_picture
    lab = words_picture(label, W, H, 0.062, '#FFFFFF', 0.4)
    lh, lw = lab.shape[:2]
    out = []
    for p in pics:
        h, w = p.shape[:2]
        page = np.zeros((h + lh, max(w, lw), 4), np.uint8)
        x = (page.shape[1] - w) // 2
        page[lh:, x:x + w] = p
        x = (page.shape[1] - lw) // 2
        page[:lh, x:x + lw] = lab
        out.append(page)
    return out, lh


# ---------------------------------------------------------------- may this comment be shown?

def nearly(a, b):
    """How much of comment a is in b, by its words (0 to 1)."""
    from .common import norm_token
    aa = [t for t in (norm_token(w) for w in str(a).split()) if t]
    bb = {t for t in (norm_token(w) for w in str(b).split()) if t}
    if not aa:
        return 0.0

    def there(t):
        return t in bb or any(len(t) > 3 and len(x) > 3 and (t.startswith(x[:4]) or x.startswith(t[:4])) for x in bb)
    return sum(there(t) for t in aa) / len(aa)


def real_comment(text, said, chat):
    """'chat', 'said' or None: the saved chat has these words, or he read them out (said: his words around that moment)."""
    if any(nearly(text, m) >= 0.75 and nearly(m, text) >= 0.5 for m in chat):
        return 'chat'
    return 'said' if nearly(text, said) >= 0.7 else None
