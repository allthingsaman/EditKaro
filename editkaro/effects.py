"""1.1.3 (the owner, 2026-12-12: "I have made a heart with my hand ... between my hands a heart coming, with a
heartwarming sound effect. It's just 1 or 2 seconds, but it makes a lot of effect"): small animations drawn over the
picture, on their own track (V5, "Effects").

Each one is a run of frame-sized see-through PNG pictures (polish/effects/<id>/f_0001.png ...). The EditKaro button
brings them into Resolve as one clip (Resolve's scripting imports a numbered run of pictures as one clip; PNG
transparency already carries the text pop-ups); the same animation as a ProRes 4444 .mov (see-through too) goes into
timeline.xml / timeline.otio and a saved video.

polish.json:
  "effects": [{"id": "E01", "kind": "hearts", "anchor": {"line": "L12", "say": "Bajrang Bali"},
               "where": [0.5, 0.7], "dur": 1.8, "why": "he makes a heart with his hands"}]
"where" is the spot in the recording's own picture (shares of its width and height: his hands), found by looking at a
frame; a zoomed piece (a punch-in, the jump zoom) moves it on screen, and the effect follows. The sound is a separate
"sfx" item (mood "love", "start": "effect E01": it starts with the animation).

The kinds:
- "hearts": a big heart grows out of that spot (his hands making a heart), beats twice while it rises and comes
  closer, small hearts fly out (the owner's heart gesture, 1.1.3);
- "love": the screen goes soft pink at its edges and hearts burst out of that spot to both sides and float up, more
  rising from the bottom (the owner's sixth look: a line of love for a character, "showing how simp I am", 1.1.4);
- "heartbeat": a heart glows on that spot (his hand on his heart) and beats, a pink ring going out with each beat
  (1.1.4)."""
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np

KINDS = ('hearts', 'love', 'heartbeat')
DUR_DEFAULT = 1.8              # seconds
DUR_RANGE = (0.6, 4.0)
HEART_H = 0.17                 # the big heart's height, a share of the frame's
RISE = 0.14                    # how far it rises, a share of the frame's height
CLOSER = 0.55                  # and how much bigger it gets: coming out to the screen
SMALL = 7                      # small hearts flying out around it
POP_S = 0.35                   # the big heart grows out of the hands this long
FADE_S = 0.35                  # and fades out this long at the end


def _ease_out_back(x, k=1.70158):
    x = min(1.0, max(0.0, x)) - 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2


def _ease_in_out(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def heart_sprite(px):
    """A glossy red heart with a white edge and a soft pink glow (so it shows even over a red shirt): a px x px PIL
    RGBA image, the heart filling its middle (about 64 %)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    S = max(64, int(px) * 3)                             # drawn three times bigger, then made smaller: smooth edges
    t = np.linspace(0, 2 * np.pi, 720)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    x = (x - x.min()) / (x.max() - x.min())
    y = (y - y.min()) / (y.max() - y.min())
    m = 0.18
    pts = [(S * (m + (1 - 2 * m) * a), S * (m + (1 - 2 * m) * b * 0.92 + 0.04 * (1 - 2 * m))) for a, b in zip(x, y)]
    mask = Image.new('L', (S, S), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    edge = Image.new('L', (S, S), 0)
    ImageDraw.Draw(edge).line(pts + [pts[0]], fill=255, width=max(2, int(S * 0.035)), joint='curve')
    yy, xx = np.mgrid[0:S, 0:S] / float(S)
    g = np.clip(0.6 * yy + 0.4 * xx - 0.1, 0, 1)[..., None]
    top, bottom = np.array([255, 80, 110], float), np.array([200, 0, 40], float)
    heart = Image.fromarray((top * (1 - g) + bottom * g).astype(np.uint8), 'RGB').convert('RGBA')
    heart.putalpha(mask)
    shine = Image.new('L', (S, S), 0)                    # a soft white shine on the left lobe
    ImageDraw.Draw(shine).ellipse((S * 0.29, S * 0.27, S * 0.43, S * 0.39), fill=170)
    shine = ImageChops.multiply(shine.filter(ImageFilter.GaussianBlur(S * 0.022)), mask)
    heart = Image.alpha_composite(heart, Image.merge('RGBA', (*[Image.new('L', (S, S), 255)] * 3, shine)))
    white = Image.merge('RGBA', (*[Image.new('L', (S, S), 255)] * 3, edge))
    glow_a = ImageChops.lighter(mask, edge).filter(ImageFilter.GaussianBlur(S * 0.05)).point(lambda v: int(v * 0.75))
    glow = Image.merge('RGBA', (Image.new('L', (S, S), 255), Image.new('L', (S, S), 90), Image.new('L', (S, S), 150), glow_a))
    out = Image.alpha_composite(Image.alpha_composite(glow, white), heart)
    return out.resize((int(px), int(px)), Image.LANCZOS)


def _with_alpha(img, a):
    if a >= 0.999:
        return img
    r, g, b, al = img.split()
    from PIL import Image
    return Image.merge('RGBA', (r, g, b, al.point(lambda v: int(v * max(0.0, a)))))


def hearts_frames(W, H, fps, at, dur=DUR_DEFAULT, size=1.0, seed=7):
    """The hearts animation, frame by frame: yields (k, PIL RGBA W x H) for k = 0 .. n-1. at: (x, y) on screen, shares
    of the frame (where his hands are). A big heart grows out of that spot, beats twice while it rises and comes a
    little closer, small hearts fly out around it, then all fade."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    n = max(1, int(round(dur * float(fps))))
    big_px = int(H * HEART_H * size / 0.64 * (1 + CLOSER) * 1.15)        # the sprite at its biggest (the heart fills 64 % of it)
    big = heart_sprite(big_px)
    small_px = int(H * 0.07 * size / 0.64)
    small = heart_sprite(small_px)
    flyers = []
    for i in range(SMALL):
        ang = math.radians(rng.uniform(-165, -15))
        flyers.append({'t0': 0.18 + i * min(0.12, (dur - 0.9) / max(1, SMALL)), 'life': rng.uniform(0.75, 1.0),
                       'ang': ang, 'v': rng.uniform(0.28, 0.48) * H, 's': rng.uniform(0.6, 1.0),
                       'rot': rng.uniform(-25, 25), 'sway': rng.uniform(0.004, 0.012) * H, 'ph': rng.uniform(0, 6.28)})
    x0, y0 = at[0] * W, at[1] * H
    for k in range(n):
        t = k / float(fps)
        frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        fade = 1.0 if t < dur - FADE_S else max(0.0, (dur - t) / FADE_S)
        for f in flyers:                                 # the small ones behind the big one
            u = t - f['t0']
            if u < 0 or u > f['life']:
                continue
            p = u / f['life']
            dist = f['v'] * f['life'] * (1 - (1 - p) ** 2)   # fast out, slowing down
            fx = x0 + math.cos(f['ang']) * dist + math.sin(f['ph'] + 9 * u) * f['sway']
            fy = y0 + math.sin(f['ang']) * dist - 0.05 * H * p
            a = min(1.0, u / 0.08) * (1.0 if p < 0.6 else (1 - p) / 0.4) * fade
            px = max(4, int(small_px * f['s'] * (0.6 + 0.4 * min(1.0, u / 0.15))))
            sp = small.resize((px, px), Image.BICUBIC).rotate(f['rot'] * p, resample=Image.BICUBIC, expand=True)
            frame.alpha_composite(_with_alpha(sp, a), (int(fx - sp.width / 2), int(fy - sp.height / 2)))
        grow = 0.12 + 0.88 * _ease_out_back(t / POP_S)       # grows out of the hands
        rise = _ease_in_out((t - POP_S) / max(0.1, dur - POP_S))
        beat = 1 + 0.10 * sum(math.exp(-((t - c) / 0.06) ** 2) for c in (POP_S + 0.25, POP_S + 0.5))   # lub-dub
        s = grow * (1 + CLOSER * rise) * beat
        px = max(4, int(big_px / ((1 + CLOSER) * 1.15) * s))
        sp = big.resize((px, px), Image.BICUBIC)
        bx, by = x0 + 0.02 * W * rise, y0 - RISE * H * rise
        frame.alpha_composite(_with_alpha(sp, fade * min(1.0, t / 0.06 + 0.3)), (int(bx - px / 2), int(by - px / 2)))
        yield k, frame


LOVE_HEARTS = 14               # 1.1.4 "love": hearts bursting out of the spot
LOVE_RISERS = 10               # and rising from the bottom edge
LOVE_PINK = (255, 60, 140)     # the soft pink at the screen's edges
LOVE_EDGE = 0.42               # how strong that pink gets at the very edge


def _vignette(W, H):
    """A W x H float32 map, 0 in the middle, rising to 1 at the edges (an ellipse, like a vignette)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    v = np.clip((r - 0.38) / (1.0 - 0.38), 0, 1)
    return v * v * (3 - 2 * v)


def love_frames(W, H, fps, at, dur=1.6, size=1.0, seed=11):
    """The "love" animation (1.1.4, a line of love for a character: a simp moment), frame by frame: (k, PIL RGBA W x H). The edges of
    the screen turn soft pink, hearts burst out of the spot (at: shares of the frame) to the left and right, away from
    the face above it, and float up; more hearts rise from the bottom edge; everything fades at the end."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    n = max(1, int(round(dur * float(fps))))
    pink = np.zeros((H, W, 4), np.uint8)
    pink[..., :3] = LOVE_PINK
    vig = _vignette(W, H)
    small_px = int(H * 0.085 * size / 0.64)
    sprite = heart_sprite(small_px)
    x0, y0 = at[0] * W, at[1] * H
    flyers = []
    for i in range(LOVE_HEARTS):                         # out of the spot, to both sides, then up
        side = -1 if i % 2 == 0 else 1
        ang = math.radians(rng.uniform(-32, -4)) if side > 0 else math.radians(rng.uniform(-176, -148))
        flyers.append({'from': (x0, y0), 't0': i * min(0.05, (dur * 0.4) / LOVE_HEARTS), 'life': rng.uniform(0.9, 1.25),
                       'ang': ang, 'v': rng.uniform(0.55, 0.85) * W * 0.5, 'up': rng.uniform(0.08, 0.16) * H,
                       's': rng.uniform(0.55, 1.15), 'rot': rng.uniform(-30, 30), 'ph': rng.uniform(0, 6.28)})
    for i in range(LOVE_RISERS):                         # up from the bottom edge, at the sides of the screen
        x = rng.uniform(0.03, 0.3) if i % 2 == 0 else rng.uniform(0.7, 0.97)
        flyers.append({'from': (x * W, H * 1.05), 't0': rng.uniform(0.0, dur * 0.45), 'life': rng.uniform(1.0, 1.4),
                       'ang': -math.pi / 2, 'v': 0.0, 'up': rng.uniform(0.35, 0.6) * H, 's': rng.uniform(0.5, 1.0),
                       'rot': rng.uniform(-20, 20), 'ph': rng.uniform(0, 6.28)})
    fade_s = min(FADE_S, dur / 3)
    for k in range(n):
        t = k / float(fps)
        fade = 1.0 if t < dur - fade_s else max(0.0, (dur - t) / fade_s)
        glow = LOVE_EDGE * min(1.0, t / 0.25) * fade
        pink[..., 3] = (vig * glow * 255).astype(np.uint8)
        frame = Image.fromarray(pink.copy(), 'RGBA')
        for f in flyers:
            u = t - f['t0']
            if u < 0 or u > f['life']:
                continue
            p = u / f['life']
            out = 1 - (1 - min(1.0, p * 1.6)) ** 2          # fast out, then floating
            fx = f['from'][0] + math.cos(f['ang']) * f['v'] * out + math.sin(f['ph'] + 7 * u) * 0.01 * H
            fy = f['from'][1] + math.sin(f['ang']) * f['v'] * out - f['up'] * p
            a = min(1.0, u / 0.1) * (1.0 if p < 0.65 else (1 - p) / 0.35) * fade
            px = max(4, int(small_px * f['s'] * (0.5 + 0.5 * min(1.0, u / 0.2))))
            sp = sprite.resize((px, px), Image.BICUBIC).rotate(f['rot'] * p, resample=Image.BICUBIC, expand=True)
            frame.alpha_composite(_with_alpha(sp, a), (int(fx - sp.width / 2), int(fy - sp.height / 2)))
        yield k, frame


BEATS = 3                      # 1.1.4 "heartbeat": how many beats
BEAT_H = 0.13                  # the heart's height, a share of the frame's


def heartbeat_frames(W, H, fps, at, dur=1.5, size=1.0):
    """The "heartbeat" animation (1.1.4, his hand on his heart), frame by frame: (k, PIL RGBA).
    A heart glows on the spot, beats BEATS times (a quick double beat each, lub-dub), a soft pink ring going out with
    each beat, and fades."""
    from PIL import Image, ImageDraw, ImageFilter
    n = max(1, int(round(dur * float(fps))))
    big_px = int(H * BEAT_H * size / 0.64 * 1.25)
    heart = heart_sprite(big_px)
    x0, y0 = at[0] * W, at[1] * H
    pop = 0.18
    period = max(0.3, (dur - pop - FADE_S) / BEATS)
    beats = [pop + 0.05 + i * period for i in range(BEATS)]
    ring_px = int(H * 0.36 * size)
    fade_s = min(FADE_S, dur / 3)
    for k in range(n):
        t = k / float(fps)
        frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        fade = 1.0 if t < dur - fade_s else max(0.0, (dur - t) / fade_s)
        for c in beats:                                  # a ring going out with each beat
            u = t - c
            if 0 <= u <= 0.55:
                r = int(ring_px * (0.25 + 0.75 * (u / 0.55)))
                a = int(235 * (1 - u / 0.55) * fade)
                ring = Image.new('RGBA', (2 * r + 20, 2 * r + 20), (0, 0, 0, 0))
                ImageDraw.Draw(ring).ellipse((10, 10, 2 * r + 10, 2 * r + 10), outline=(255, 120, 170, a),
                                             width=max(4, int(H * 0.011)))
                ring = ring.filter(ImageFilter.GaussianBlur(max(1, H * 0.002)))
                frame.alpha_composite(ring, (int(x0 - r - 10), int(y0 - r - 10)))
        grow = 0.15 + 0.85 * _ease_out_back(t / pop)
        beat = 1 + sum(0.16 * math.exp(-((t - c) / 0.05) ** 2) + 0.09 * math.exp(-((t - c - 0.16) / 0.05) ** 2)
                       for c in beats)
        px = max(4, int(big_px / 1.25 * grow * beat))
        sp = heart.resize((px, px), Image.BICUBIC)
        frame.alpha_composite(_with_alpha(sp, 0.92 * fade * min(1.0, t / 0.05 + 0.3)), (int(x0 - px / 2), int(y0 - px / 2)))
        yield k, frame


def _sig(kind, W, H, fps, at, dur, size, mov):
    """2.1.0 (vision 009): a fingerprint of everything an effect's pictures depend on (this file's code too)."""
    import hashlib
    import json
    from fractions import Fraction
    fr = Fraction(fps).limit_denominator(100000)
    h = hashlib.md5(json.dumps([kind, int(W), int(H), f'{fr.numerator}/{fr.denominator}',
                                [round(float(v), 4) for v in at], round(float(dur), 3), round(float(size), 4),
                                bool(mov)]).encode())
    h.update(Path(__file__).read_bytes())
    return h.hexdigest()[:16]


def _kept(out_dir, sig):
    """The last build's result when it was made from the same fingerprint and its files are all there, else None."""
    import json
    try:
        old = json.loads((out_dir / 'made.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    got = old.get('got') or {}
    if old.get('sig') != sig or not got.get('last'):
        return None
    if not Path(got['pattern'] % int(got['last'])).is_file() or (got.get('mov') and not Path(got['mov']).is_file()):
        return None
    return {**got, 'cached': True}


def render(kind, out_dir, W, H, fps, at, dur=DUR_DEFAULT, size=1.0, mov=True, cache=True):
    """Draws one effect: out_dir/frames-<code>/f_0001.png ... and (mov) out_dir/frames-<code>.mov, ProRes 4444 with its
    see-through parts. -> {'pattern', 'first', 'last', 'frames', 'mov'}. 2.1.0 (vision 009): kept from the last build
    when nothing it depends on changed (out_dir/made.json; + 'cached': True), unless cache is false or settings
    "rebuild_all" is true. EK-020: the code is its fingerprint's: a changed effect is another file for Resolve."""
    import json
    from .common import rebuild_all
    out_dir = Path(out_dir)
    if kind not in KINDS:
        raise ValueError(f'unknown effect {kind!r} ({", ".join(KINDS)})')
    sig = _sig(kind, W, H, fps, at, dur, size, mov)
    if cache and not rebuild_all():
        got = _kept(out_dir, sig)
        if got:
            return got
    pics = out_dir / f'frames-{sig[:8]}'
    shutil.rmtree(pics, ignore_errors=True)
    pics.mkdir(parents=True)
    n = 0
    frames = {'hearts': hearts_frames, 'love': love_frames, 'heartbeat': heartbeat_frames}[kind]
    for k, img in frames(W, H, fps, at, dur, size):
        img.save(pics / f'f_{k + 1:04d}.png', compress_level=3)
        n = k + 1
    got = {'pattern': str(pics / 'f_%04d.png'), 'first': 1, 'last': n, 'frames': n, 'mov': None}
    if mov:
        from fractions import Fraction
        fr = Fraction(fps).limit_denominator(100000)
        out = pics.with_suffix('.mov')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', f'{fr.numerator}/{fr.denominator}', '-i',
                        str(pics / 'f_%04d.png'), '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le',
                        '-alpha_bits', '16', '-qscale:v', '1', '-vendor', 'apl0', str(out)], check=True)
        got['mov'] = str(out)
    (out_dir / 'made.json').write_text(json.dumps({'sig': sig, 'got': got}), encoding='utf-8')
    return got


def on_screen(point, zoom):
    """Where a spot of the recording's own picture (shares) shows on screen when its piece is zoomed (zoom: {'scale',
    'cx', 'cy'} as export.v1_pieces gives it, the spot (cx, cy) in the middle of the screen; None: as recorded)."""
    if not zoom:
        return float(point[0]), float(point[1])
    s = float(zoom['scale'])
    return 0.5 + s * (float(point[0]) - float(zoom['cx'])), 0.5 + s * (float(point[1]) - float(zoom['cy']))
