"""The text animations creators use (EK-043): words that spring in, open from a line, turn in from two sides, rise letter by letter; comic letters, a
glow, a gradient, a long shadow; the bars of a cinema film. Twelve movements as plain numbers, measured from twelve presets of a phone editing app the
owner chose (none of its files is here).

fun.py decides which text gets which ("motion" and "style" in polish.json), fundraw.py draws it as a see-through clip for Resolve, fun.stop_clip on a
picture that stands still. A text without both looks exactly as before; settings.json "text_animations": "simple" is the old look for every text.

A text comes in, stands still, and leaves: coming and going together take at most 40 % of its time, whatever the movement's own length.
"""
import math

import numpy as np

V = 2                          # a change of the drawing: every moving text is drawn again
FONTS = {'comic': 'Bangers-Regular.ttf', 'poster': 'LuckiestGuy-Regular.ttf'}
# size = next to today's letters; edge = the black line round them; shadow = a hard one, long = one that runs down to the right; space = air between the letters
# shade = no line but a soft shadow, as fundraw.spoken_picture draws it (the owner's review of 27 Dec 2026: "some black border ... very low level of editing")
STYLES = {
    'bold': {'colour': '#FFFFFF', 'edge': 0.0, 'shade': 0.13},
    'comic': {'colour': '#FFE14D', 'edge': 0.12, 'shadow': 0.07, 'size': 1.22},
    'poster': {'colour': '#FFFFFF', 'edge': 0.08, 'long': 0.55, 'size': 1.10},
    'glow': {'colour': '#5CE1FF', 'edge': 0.03, 'glow': 0.34},
    'gradient': {'colour': '#FFB02E', 'edge': 0.12, 'gradient': True, 'shadow': 0.04},
    'cinema': {'colour': '#FFFFFF', 'edge': 0.0, 'soft': 0.10, 'space': 0.14, 'size': 0.92},
}
IN_MOST, OUT_MOST, WORD_IN = 0.28, 0.12, 0.45       # of the text's time (a single word of an exchange is so short that it may take nearly half)
BLUR_PX, BLUR_EACH, BLUR_MOST, SHUTTER = 7.0, 9.0, 22, 0.6       # moving further than this in one picture: the average of pictures in between, one every 9 pixels
BAR, BARS_S = 0.115, 0.40                           # the film bars' height, and how fast they come


# ---------------------------------------------------------------- the curves

def bezier(x1, y1, x2, y2):
    """The curve every editing program has: from 0 to 1, pulled by two handles."""
    def at(x):
        if x <= 0 or x >= 1:
            return float(min(1, max(0, x)))
        a, b = 0.0, 1.0
        for _ in range(26):
            m = (a + b) / 2
            if 3 * (1 - m) ** 2 * m * x1 + 3 * (1 - m) * m * m * x2 + m ** 3 < x:
                a = m
            else:
                b = m
        m = (a + b) / 2
        return 3 * (1 - m) ** 2 * m * y1 + 3 * (1 - m) * m * m * y2 + m ** 3
    return at


def spring(swings=1.5, calm=4.5):
    """0 to 1, past it, and back: a spring that comes to rest at the end."""
    def at(x):
        x = min(1.0, max(0.0, x))
        return 1 - math.cos(2 * math.pi * swings * x) * math.exp(-calm * x) * (1 - x)
    return at


# ---------------------------------------------------------------- the movements

# A state is what a piece differs by from standing in its place: sx, sy (its width and height), dx, dy (in heights of the picture), deg, a (seen).
# by: what moves as one piece (line, row, half, word, letter); s = seconds; step = the next piece starts so much later; the signs of dx, dy and deg turn with
# every second piece where "sides" says so; out "whole": all pieces leave together. life = (how, how much): a swing or a wave that dies away.
MOVES = {
    'spring': {'by': 'line', 's': 0.40, 'from': {'sx': 0, 'sy': 0}, 'curve': spring(1.5, 5), 'out_s': 0.14, 'to': {'sx': 0, 'sy': 0, 'a': 0}, 'out_curve': bezier(.5, 0, 1, .6)},
    'open': {'by': 'line', 's': 0.46, 'from': {'sx': 0.55, 'sy': 0.03, 'a': 0.2}, 'curve': bezier(0, .81, .23, 1), 'out_s': 0.26, 'to': {'dy': 0.22, 'a': 0}, 'out_curve': bezier(1, 0, .56, 1)},
    'slide': {'by': 'line', 's': 0.34, 'from': {'dy': 0.19, 'a': 0}, 'curve': bezier(0, 1, .6, 1), 'out_s': 0.22, 'to': {'dy': 0.28, 'a': 0}, 'out_curve': bezier(1, 0, 1, 1)},
    'float': {'by': 'line', 's': 0.55, 'from': {'sx': .16, 'sy': .16, 'deg': 5, 'a': 0}, 'curve': spring(1.0, 5.5), 'out_s': 0.34, 'to': {'sx': .4, 'sy': .4, 'deg': -7.7, 'dy': 0.26, 'a': 0},
              'out_curve': bezier(.7, 0, .84, 0)},
    'zoom': {'by': 'line', 's': 0.50, 'from': {'sx': 0, 'sy': 0}, 'curve': bezier(.4, .1, .04, .92), 'out_s': 0.26, 'to': {'dy': 0.60, 'a': 0.6}, 'out_curve': bezier(.96, .08, .6, .89)},
    'wave': {'by': 'letter', 's': 0.50, 'step': 0.012, 'from': {'dx': 1.1}, 'curve': bezier(0, .73, .03, 1), 'out_s': 0.24, 'to': {'dx': -1.3}, 'out_curve': bezier(.8, 0, 1, .5), 'whole': True,
             'life': ('wave', 0.030), 'strong': True},
    'corners': {'by': 'word', 's': 0.50, 'step': 0.10, 'from': {'dx': -0.75, 'dy': -0.42, 'deg': 80}, 'sides': True, 'curve': spring(1.0, 5.5), 'out_s': 0.26, 'to': {'dy': -0.7}, 'whole': True,
                'out_curve': bezier(.8, 0, 1, .5), 'strong': True},
    'cross': {'by': 'half', 's': 0.46, 'step': 0.05, 'from': {'dy': -0.62, 'deg': 28}, 'sides': True, 'curve': bezier(.1, .8, .1, 1), 'out_s': 0.28, 'to': {'dx': -1.3, 'deg': -15},
              'out_curve': bezier(.9, 0, .9, .5), 'strong': True},
    'sides': {'by': 'half', 's': 0.55, 'from': {'dx': -0.95, 'deg': 107}, 'sides': True, 'curve': spring(1.0, 5), 'out_s': 0.2, 'to': {'sx': 0, 'sy': 0, 'a': 0}, 'whole': True,
              'out_curve': bezier(.5, 0, 1, .6), 'strong': True},
    'swing': {'by': 'line', 's': 0.46, 'from': {'dx': -1.05, 'deg': 62}, 'curve': bezier(.1, .42, .08, .95), 'out_s': 0.28, 'to': {'dy': 0.8, 'deg': -5.5}, 'out_curve': bezier(.9, 0, .9, .5),
              'life': ('swing', 5.0), 'strong': True},
    'letters': {'by': 'letter', 's': 0.24, 'step': 0.55, 'from': {'dy': 0.07, 'dx': 0.06, 'a': 0, 'sx': .6, 'sy': .6}, 'curve': bezier(.1, .8, .2, 1), 'out_s': 0.18, 'to': {'a': 0, 'dy': 0.03},
                'whole': True, 'out_curve': bezier(.5, 0, 1, 1), 'spread': True},
    'cinema': {'by': 'letter', 's': 0.42, 'step': 0.50, 'from': {'dx': 0.10, 'a': 0}, 'curve': bezier(0, .5, .1, 1), 'out_s': 0.30, 'to': {'sx': .72, 'sy': .72, 'a': 0}, 'whole': True,
               'out_curve': bezier(.77, .46, .39, .82), 'spread': True},
}
OLD = ('pop', 'rise', 'slide_left', 'slide_right', 'wobble', 'pulse', 'cut')       # fundraw.motion's own, still there
STRONG = tuple(k for k, m in MOVES.items() if m.get('strong'))
WHAT = {                       # the editor's input, one line each
    'spring': 'springs in from nothing: a punchline', 'open': 'opens from a thin line: a dry line, a correction', 'slide': 'comes up and drops out: an aside, calm',
    'float': 'soft, tilts and falls away: something silly or sad', 'zoom': 'grows and drops out: a number, a name', 'wave': 'flies in like a flag: joy, chaos',
    'corners': 'word by word from the corners: a big title', 'cross': 'two halves from above and below: a fight, a mission begins', 'sides': 'two halves spin in from both sides: absurd',
    'swing': 'swings in like a sign and falls: a fail, "wasted"', 'letters': 'letter by letter: a thought, a slow realisation', 'cinema': 'wide letters one by one: a hero moment, the time and the place'}
STYLE_WHAT = {'bold': "clear letters with a soft shadow", 'comic': 'comic letters, yellow: jokes', 'poster': 'fat letters with a long shadow: titles', 'glow': 'white with a coloured glow: night, magic, a win',
              'gradient': 'a colour that runs into another: money, a win', 'cinema': 'thin air between the letters: serious on purpose'}


def simple():
    """settings.json "text_animations": "simple": every text as before EK-043."""
    from .common import settings
    return str(settings().get('text_animations', 'full')).lower() in ('simple', 'false', 'off')


def moves(job):
    """Is this text one of the new ones? (Without "motion" from MOVES and without "style" it is drawn as before.)"""
    return not simple() and (job.get('motion') in MOVES or job.get('style') in STYLES)


# ---------------------------------------------------------------- the letters

def font_of(style, text, px):
    """The style's own font when it has every letter; Hindi letters and all other styles: polish.font_for, as always."""
    from .common import ROOT
    from .polish import font_covers, font_for, has_devanagari
    name = FONTS.get(style)
    if name and not has_devanagari(text) and font_covers(ROOT / 'assets' / 'fonts' / name, text):
        from PIL import ImageFont
        try:
            return ImageFont.truetype(str(ROOT / 'assets' / 'fonts' / name), px)
        except OSError:
            pass
    if 'shade' in STYLES.get(style, {}):
        from .fundraw import letters_font
        return letters_font(text, px)
    return font_for(text, px)


def _wide(text, font, space):
    from PIL import Image, ImageDraw

    from . import textdraw
    d = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    return textdraw.length(d, text, font) + space * max(0, len(text) - 1)


KICKER_GAP = 0.18      # the air between a title and the small line above it, in the title's letter heights


def rows_of(text, W, H, size, style, most_w=0.86):
    """(font, pixels, [row]): on one line, or on two when it is too long; smaller when two are too long as well."""
    st = STYLES[style]
    px = max(20, int(size * H * st.get('size', 1.0)))
    words = text.split() or ['']
    while True:
        font, sp = font_of(style, text, px), st.get('space', 0) * px
        if _wide(' '.join(words), font, sp) <= most_w * W:
            return font, px, [' '.join(words)]
        two = min(([' '.join(words[:k]), ' '.join(words[k:])] for k in range(1, len(words))), key=lambda r: max(_wide(x, font, sp) for x in r), default=[words[0]])
        if max(_wide(x, font, sp) for x in two) <= most_w * W or px <= 20:
            return font, px, two
        px = int(px * 0.92)


def size_of(text, W, H, size, style=None, kicker=None):
    """(width, height) in shares of the picture, as it will be drawn (a title with its small line counts that line twice: it stays in the middle)."""
    st = STYLES[style := style if style in STYLES else 'bold']
    font, px, rows = rows_of(text, W, H, size, style)
    asc, desc = font.getmetrics()
    more = 2 * (st['edge'] + max(st.get('shadow', 0), st.get('long', 0))) * px
    return (max(_wide(r, font, st.get('space', 0) * px) for r in rows) + more) / W, ((asc + desc) * 0.98 * len(rows) + (1.4 * size * H if kicker else 0)) / H


def _parts(row, by, font, space, hindi):
    """[(text, x)] of one row: what moves by itself, and where it starts."""
    if by == 'letter' and not hindi:                        # (Hindi letters hang together: word by word)
        return [(c, _wide(row[:k], font, space) + (space if k else 0)) for k, c in enumerate(row) if not c.isspace()]
    if by in ('letter', 'word'):
        out, at = [], 0
        for w in row.split():
            at = row.index(w, at)
            out.append((w, _wide(row[:at], font, space) + (space if at else 0)))
            at += len(w)
        return out
    return [(row, 0.0)]


def _shifted(a, dx, dy):
    out = np.zeros_like(a)
    h, w = a.shape
    if dy < h and dx < w:
        out[dy:, dx:] = a[:h - dy, :w - dx]
    return out


def _ink(text, font, px, style, colour, space):
    """One piece: (what lies under it, its face), both premultiplied RGBA of the same size, and the pad around the text."""
    import cv2
    from PIL import Image

    from . import textdraw
    st = STYLES[style]
    e = int(round(px * st['edge']))
    long, hard = int(px * st.get('long', 0)), int(px * st.get('shadow', 0))
    pad = 2 * e + 4 + max(long, hard, int(2.4 * px * st.get('glow', 0)), int(3 * px * st.get('soft', 0)), int(2.2 * px * st.get('shade', 0)))
    asc, desc = font.getmetrics()
    w, h = int(_wide(text, font, space)) + 2 * pad + 2, asc + desc + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if space and len(text) > 1:
        for k, c in enumerate(text):
            textdraw.text(im, (pad + _wide(text[:k], font, space) + (space if k else 0), pad), c, font, (255, 255, 255, 255))
    else:
        textdraw.text(im, (pad, pad), text, font, (255, 255, 255, 255))
    a = np.array(im.getchannel('A'))
    rgb = np.array([int(colour[k:k + 2], 16) for k in (1, 3, 5)], np.float32)
    under = np.zeros((h, w, 4), np.uint8)
    ring = cv2.GaussianBlur(cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * e + 1, 2 * e + 1))), (0, 0), 0.8) if e else a

    def lay(mask, col):                                     # col over what is there
        m = mask.astype(np.float32)[..., None] / 255
        under[..., :3] = (np.array(col, np.float32) * m + under[..., :3] * (1 - m)).astype(np.uint8)
        under[..., 3] = (255 * m[..., 0] + under[..., 3] * (1 - m[..., 0])).astype(np.uint8)
    if long:                                                # (each step doubles it: ring, ring moved by 1, by 2, by 4 ...)
        run, k = ring.copy(), 1
        while k < long:
            run = np.maximum(run, _shifted(run, min(k, long - k), min(k, long - k)))
            k *= 2
        lay((run * 0.55).astype(np.uint8), (0, 0, 0))
    if st.get('soft'):
        lay(cv2.convertScaleAbs(cv2.GaussianBlur(a, (0, 0), px * st['soft']), alpha=0.9), (0, 0, 0))
    if st.get('shade'):
        r = max(1, int(round(px * st['shade'])))
        wide = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
        near, far = (cv2.GaussianBlur(x.astype(np.float32), (0, 0), px * s) for x, s in ((a, 0.03), (wide, 0.075)))
        lay(np.clip(0.55 * near + 0.5 * far, 0, 215).astype(np.uint8), (0, 0, 0))
    if st.get('glow'):
        for s, much in ((0.34, 1.0), (0.11, 0.95)):
            lay(cv2.convertScaleAbs(cv2.GaussianBlur(ring, (0, 0), px * s * st['glow'] / 0.34), alpha=much), rgb)
    if hard:
        lay(_shifted(ring, int(hard * 0.75), hard), (0, 0, 0))
    if e:
        lay(ring, (0, 0, 0) if not st.get('glow') else rgb * 0.35)
    f = a.astype(np.float32)[..., None] / 255
    if st.get('gradient'):                                  # light at the top, the colour, darker and redder at the foot
        y = np.clip((np.arange(h, dtype=np.float32) - pad - 0.2 * asc) / max(1.0, 0.85 * asc), 0, 1)[:, None, None]
        top, foot = rgb + (255 - rgb) * 0.75, rgb * np.array([0.98, 0.45, 0.55], np.float32)
        col = np.where(y < 0.45, top + (rgb - top) * y / 0.45, rgb + (foot - rgb) * (y - 0.45) / 0.55)
    else:
        col = np.array([255, 255, 255], np.float32) if st.get('glow') else rgb
    face = np.zeros((h, w, 4), np.uint8)
    face[..., :3], face[..., 3] = (f * col).astype(np.uint8), a
    return under, face, pad


def pieces(text, W, H, size, style='bold', colour=None, by='line', most_w=0.86):
    """The text cut into what moves by itself. -> ([{under, face, x, y (its middle, from the middle of the text), side}], width, height)"""
    from .polish import has_devanagari
    style = style if style in STYLES else 'bold'
    font, px, rows = rows_of(text, W, H, size, style, most_w)
    st, hindi = STYLES[style], has_devanagari(text)
    colour, space = colour or st['colour'], st.get('space', 0) * px
    asc, desc = font.getmetrics()
    step = (asc + desc) * 0.98
    if by == 'half' and len(rows) == 1 and len(rows[0].split()) > 1:      # one line: its first words and its last ones
        ws = rows[0].split()
        k = min(range(1, len(ws)), key=lambda k: abs(len(' '.join(ws[:k])) - len(' '.join(ws[k:]))))
        cut = [(' '.join(ws[:k]), 0.0), (' '.join(ws[k:]), _wide(' '.join(ws[:k]) + ' ', font, space) + space)]
    else:
        cut = None
    out, wide, tall = [], max(_wide(r, font, space) for r in rows), step * len(rows)
    for j, r in enumerate(rows):
        left = -_wide(r, font, space) / 2
        for t, x in cut or _parts(r, by, font, space, hindi):
            under, face, pad = _ink(t, font, px, style, colour, space)
            h, w = face.shape[:2]
            out.append({'under': under, 'face': face, 'x': left + x - pad + w / 2, 'y': -tall / 2 + j * step - pad + h / 2, 'side': -1 if len(out) % 2 else 1})
    if by == 'line' and len(out) == 2:                      # (both lines as one piece, turning around one middle)
        for p in out:
            p['one'] = True
    return out, wide + 2 * st['edge'] * px, tall


# ---------------------------------------------------------------- where each piece is at a second

STILL = {'sx': 1.0, 'sy': 1.0, 'dx': 0.0, 'dy': 0.0, 'deg': 0.0, 'a': 1.0}


def _between(state, x, side=1):
    """x = 0: the state, 1: in its place (further: a spring's swing past it)."""
    out = {}
    for k, still in STILL.items():
        v = state.get(k, still)
        if side < 0 and k in ('dx', 'dy', 'deg'):
            v = -v
        out[k] = v + (still - v) * x
    out['a'] = min(1.0, max(0.0, out['a']))
    return out


def times(name, n, dur, word=False):
    """(seconds one piece needs to come, seconds between two pieces, seconds to leave), made to fit the text's time."""
    m = MOVES[name]
    step = m.get('step', 0.0) / max(1, n - 1) if m.get('spread') else m.get('step', 0.0)
    whole = m['s'] + step * (n - 1)
    most = (WORD_IN if word else IN_MOST / (1.25 if m.get('life') else 1.0)) * dur
    k = min(1.0, most / whole)
    out = 0.0 if word and dur < 0.5 else min(m['out_s'], OUT_MOST * dur)
    return m['s'] * k, step * k, out


def state(name, i, n, side, t, dur, word=False):
    """(the piece's own state, the state of all of them together) at second t of a text that is there for `dur` seconds."""
    m = MOVES[name]
    s, step, out = times(name, n, dur, word)
    x = (t - i * step) / s if s else 1.0
    own = _between(m['from'], m['curve'](x) if x > 0 else 0.0, side if m.get('sides') else 1)
    if x <= 0 and n > 1:
        own['a'] = 0.0
    if 'a' in m['from'] and x > 0:                           # (it is seen in the first third of its way)
        own['a'] = min(1.0, m['from']['a'] + (1 - m['from']['a']) * 3 * x)
    if m.get('life'):
        end = 1.25 * (s + step * (n - 1))
        left = max(0.0, 1 - t / end) ** 1.5 if end else 0.0
        how, much = m['life']
        if how == 'wave':
            own['dy'] += much * left * math.sin(2 * math.pi * (2.2 * t / max(0.2, end) - i / 6))
        else:
            own['deg'] += much * left * math.sin(2 * math.pi * 2.0 * t / max(0.2, end))
    together = dict(STILL)
    if out and t > dur - out:
        gone = m['out_curve']((t - (dur - out)) / out)
        leaves = _between(m['to'], 1 - gone, 1 if m.get('whole') else side)
        if m.get('whole'):
            together = leaves
        else:
            own = {k: own[k] * leaves[k] if k in ('sx', 'sy', 'a') else own[k] + leaves[k] for k in STILL}
    return own, together


def _matrix(st, cx, cy, H, w, h):
    """The piece's picture (w x h) turned and stretched around its middle, which comes to cx, cy and the state's way from there."""
    r = math.radians(-st['deg'])
    c, s = math.cos(r), math.sin(r)
    a = np.array([[c * st['sx'], -s * st['sy']], [s * st['sx'], c * st['sy']]])
    at = np.array([cx + st['dx'] * H, cy + st['dy'] * H]) - a @ np.array([w / 2, h / 2])
    return np.vstack([np.hstack([a, at[:, None]]), [0, 0, 1]])


def _over(page, pic, m, alpha, W, H):
    """A premultiplied picture laid on a premultiplied page through matrix m. -> the box it touched, or None"""
    import cv2
    h, w = pic.shape[:2]
    c = m[:2] @ np.array([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1]], np.float64)
    x0, y0 = (max(0, int(math.floor(v)) - 1) for v in c.min(1))
    x1, y1 = (min(q, int(math.ceil(v)) + 2) for v, q in zip(c.max(1), (W, H)))
    if x1 <= x0 or y1 <= y0 or abs(np.linalg.det(m[:2, :2])) < 1e-5 or alpha <= 0.004:
        return None
    m = m[:2].copy()
    m[:, 2] -= (x0, y0)
    got = cv2.warpAffine(pic, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    if alpha < 1:
        got = cv2.convertScaleAbs(got, alpha=alpha)
    part = page[y0:y1, x0:x1]
    keep = cv2.merge([255 - got[..., 3]] * 4)
    page[y0:y1, x0:x1] = cv2.add(got, cv2.multiply(part, keep, scale=1 / 255))
    return x0, y0, x1, y1


def _join(a, b):
    return b if a is None else a if b is None else (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


class Text:
    """One text with its movement: `page(t)` is the premultiplied picture at second t, `still(t)` whether it stands."""

    def __init__(self, text, W, H, size, motion=None, style=None, colour=None, at=(0.5, 0.5), dur=2.0, word=False, most_w=0.86):
        self.W, self.H, self.dur, self.word = W, H, dur, word
        self.name = motion if motion in MOVES else None
        self.old = None if self.name else motion or 'pop'    # (a new style with one of the movements of before)
        self.parts, w, h = pieces(text, W, H, size, style or 'bold', colour, MOVES[self.name]['by'] if self.name else 'line', most_w)
        air = 0.035
        self.at = (min(max(at[0] * W, w / 2 + air * W), W - w / 2 - air * W) if w < W * (1 - 2 * air) else W / 2,
                   min(max(at[1] * H, h / 2 + air * H), H - h / 2 - air * H))
        self.box = (self.at[0] - w / 2, self.at[1] - h / 2, self.at[0] + w / 2, self.at[1] + h / 2)       # where it rests
        self.size = (w, h)

    def ink(self):
        """(first, last) row of the picture that has something of it where it rests: its letters with their edge, not the font's empty room."""
        rows = []
        for p in self.parts:
            seen = np.where((np.maximum(p['face'][..., 3], p['under'][..., 3]) > 160).any(1))[0]
            if len(seen):
                rows += [self.at[1] + p['y'] - p['face'].shape[0] / 2 + r for r in (seen[0], seen[-1])]
        return (min(rows), max(rows)) if rows else (self.box[1], self.box[3])

    def places(self, t):
        """[(piece, matrix, seen)] at second t."""
        out, one = [], any(p.get('one') for p in self.parts)
        n = 1 if one else len(self.parts)
        for i, p in enumerate(self.parts):
            h, w = p['face'].shape[:2]
            if self.name:
                own, group = state(self.name, 0 if one else i, n, p['side'], t, self.dur, self.word)
            else:
                from .fundraw import motion
                s, dx, dy, deg, a = motion(self.old, t, self.dur if not self.word else 9.0)
                own, group = STILL, {'sx': s, 'sy': s, 'dx': dx * self.size[0] / self.H, 'dy': dy * self.size[1] / self.H, 'deg': deg, 'a': a}
            if one and self.name:
                own, group = STILL, {**{k: own[k] * group[k] for k in ('sx', 'sy', 'a')}, **{k: own[k] + group[k] for k in ('dx', 'dy', 'deg')}}
            m = _matrix(group, *self.at, self.H, 0, 0) @ _matrix(own, p['x'], p['y'], self.H, w, h)
            out.append((p, m, own['a'] * group['a']))
        return out

    def far(self, t0, t1):
        """How many pixels the corner that moves most moves between two seconds."""
        most = 0.0
        for (p, a, sa), (_, b, sb) in zip(self.places(t0), self.places(t1)):
            h, w = p['face'].shape[:2]
            c = np.array([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1]], np.float64)
            if max(sa, sb) > 0.02:
                most = max(most, float(np.abs((a - b)[:2] @ c).max()))
        return most

    def _one(self, t):
        page, box, spots = np.zeros((self.H, self.W, 4), np.uint8), None, self.places(t)
        for layer in ('under', 'face'):                      # (all shadows and edges first: no letter's edge lies on its neighbour)
            for p, m, a in spots:
                box = _join(box, _over(page, p[layer], m, a, self.W, self.H))
        return page, box

    def page(self, t, fps):
        """(premultiplied RGBA, box) of the picture that starts at t; one that moves fast is the average of a few in between."""
        far = self.far(t, t + SHUTTER / fps) if t + 1 / fps < self.dur else self.far(max(0.0, t - SHUTTER / fps), t)
        if far < BLUR_PX:
            return self._one(t)
        import cv2
        n, box, total, out = int(min(BLUR_MOST, max(4, far / BLUR_EACH))), None, np.zeros((self.H, self.W, 4), np.float32), np.zeros((self.H, self.W, 4), np.uint8)
        for k in range(n):
            page, b = self._one(t + SHUTTER / fps * k / n)
            if b:
                x0, y0, x1, y1 = b
                cv2.accumulate(np.ascontiguousarray(page[y0:y1, x0:x1]), part := np.ascontiguousarray(total[y0:y1, x0:x1]))
                total[y0:y1, x0:x1] = part
                box = _join(box, b)
        if box:
            x0, y0, x1, y1 = box
            out[y0:y1, x0:x1] = cv2.convertScaleAbs(np.ascontiguousarray(total[y0:y1, x0:x1]), alpha=1 / n)
        return out, box


def straight(page, box):
    """Premultiplied -> what a see-through file holds (the colour whole, the see-through part apart)."""
    if box:
        import cv2
        x0, y0, x1, y1 = box
        part = np.ascontiguousarray(page[y0:y1, x0:x1])
        a = part[..., 3]
        page[y0:y1, x0:x1] = cv2.merge([*cv2.split(cv2.divide(part[..., :3].copy(), cv2.merge([a] * 3), scale=255)), a])
    return page


# ---------------------------------------------------------------- the bars

def bars_at(t, dur, closed):
    """How far the bars are in (0 to 1) at second t. closed: they meet in the middle (a title); else a film's bars."""
    s = min(BARS_S, 0.2 * dur)
    return min(bezier(0, 0, 0, 1)(t / s), bezier(0, 0, 0, 1)((dur - t) / s)) if s else 1.0


def _bars(page, t, dur, closed):
    """Black at the top and the bottom, under the text (premultiplied)."""
    H = page.shape[0]
    n = int(round(bars_at(t, dur, closed) * (0.5 if closed else BAR) * H))
    if n:
        for part in (page[:n], page[H - n:]):
            part[..., 3] = 168 if closed else 255


# ---------------------------------------------------------------- what fundraw and the stops call

def pages(job, W, H, fps):
    """The premultiplied pictures of a text job: [(page, box)], the same object while nothing moves. job: {'dur', 'cx', 'cy', 'h', 'motion', 'style',
    'colour', 'text' or 'list' (one exchange: [[from, to, word]]), 'bars': True (they meet behind a title) or 'film'}"""
    fps, dur = float(fps), job['dur']
    n = max(1, int(round(dur * fps)))
    bars, at = job.get('bars'), (job['cx'], job['cy'])
    word = bool(job.get('list'))
    todo = job['list'] if word else [[0.0, dur, job['text']]] if job.get('text') else []
    if bars and not word and todo:                           # (the bars first, then the title; it leaves before they open)
        s = 0.7 * min(BARS_S, 0.2 * dur)
        todo = [[s, dur - 0.5 * s, job['text']]]
    kicker = None
    if job.get('kicker'):                                    # the small line above the title
        kicker = (0.5 * todo[0][0], dur, job['kicker'])
    made, last = {}, (None, None)

    def text_of(a, b, x, small=False):
        key = (a, x, small)
        if key not in made:
            if len(made) > 6:
                made.clear()
            big = made.get((todo[0][0], todo[0][2], False)) if small and todo else None
            def draw(place):
                return Text(x, W, H, job['h'] * (0.42 if small else 1.0), 'slide' if small else job.get('motion'), 'bold' if small else job.get('style'), None if small else job.get('colour'),
                            place, b - a, word, job.get('most_w', 0.86))
            made[key] = draw(at)
            if big:                                          # (over the title's letters, never on them: a font can be higher than it says)
                own = made[key]
                made[key] = draw((big.at[0] / W, (big.ink()[0] - KICKER_GAP * job['h'] * H - own.ink()[1] + own.at[1]) / H))
        return made[key]
    empty = np.zeros((H, W, 4), np.uint8)
    for k in range(n):
        t = k / fps
        now = [x for x in todo if x[0] <= t < x[1]][:1]
        texts = [(text_of(*x), t - x[0]) for x in now]
        if kicker and now:
            texts.append((text_of(*kicker, True), t - kicker[0]))
        key = (round(bars_at(t, dur, bars is True), 4) if bars else 0, [(id(x), [(np.round(m[:2], 3).tolist(), round(a, 3)) for _, m, a in x.places(u)]) for x, u in texts])
        if key == last[0]:
            yield last[1]
            continue
        if not texts and not bars:
            got = (empty, None)
        elif len(texts) == 1 and not bars:
            got = texts[0][0].page(texts[0][1], fps)
        else:
            page, box = np.zeros((H, W, 4), np.uint8), None
            if bars:
                _bars(page, t, dur, bars is True)
                box = (0, 0, W, H)
            for x, u in texts:
                p, b = x.page(u, fps)
                if b:
                    _lay(page, p, b)
                    box = _join(box, b)
            got = (page, box)
        last = (key, got)
        yield got


def _lay(page, pic, box):
    """A premultiplied picture over a premultiplied page (or over a plain RGB one)."""
    import cv2
    x0, y0, x1, y1 = box
    n, top = page.shape[2], pic[y0:y1, x0:x1]
    keep = cv2.merge([255 - top[..., 3]] * n)
    page[y0:y1, x0:x1] = cv2.add(np.ascontiguousarray(top[..., :n]), cv2.multiply(np.ascontiguousarray(page[y0:y1, x0:x1]), keep, scale=1 / 255))


def frames(job, W, H, fps):
    """The see-through pictures fundraw.make writes, the same object while the text stands."""
    last, out = None, None
    for got in pages(job, W, H, fps):
        if got is not last:
            out = straight(got[0].copy(), got[1])
            last = got
        yield out


def on(pics, job, W, H, fps):
    """RGB pictures (a frozen picture, a black card) with the moving text on them."""
    for pic, (page, box) in zip(pics, pages(job, W, H, fps)):
        if box:
            pic = np.array(pic)
            _lay(pic, page, box)
        yield pic


# ---------------------------------------------------------------- what is checked

def check(jobs):
    """(problems, notes) for the texts of polish.json "fun": a name nobody knows; the same movement twice in a row, too many big ones, no time to read."""
    problems, notes = [], []
    texts = [j for j in jobs if (j.get('text') or j.get('list')) and j['kind'] in ('joke', 'words', 'title', 'freeze', 'black', 'endcard', 'look')]
    for j in texts:
        if j.get('motion') and j['motion'] not in MOVES and j['motion'] not in OLD:
            problems.append(f"{j['id']}: no movement \"{j['motion']}\": one of {', '.join(MOVES)} (or {', '.join(OLD)})")
        if j.get('style') and j['style'] not in STYLES:
            problems.append(f"{j['id']}: no style \"{j['style']}\": one of {', '.join(STYLES)}")
    new = [j for j in texts if j.get('motion') in MOVES]
    for a, b in zip(new, new[1:]):
        if a['motion'] == b['motion'] and not (a.get('running') and b.get('running')) and b['t'] - a['t'] < 90:
            notes.append(f"{b['id']}: \"{b['motion']}\" again, right after {a['id']}: another movement?")
    big = [j for j in new if j['motion'] in STRONG]
    if len(big) > 2 and len(big) > len(texts) / 3:
        notes.append(f"{len(big)} of {len(texts)} texts have a big movement ({', '.join(j['id'] for j in big)}): one in three at most, the calm ones are the normal case")
    for j in texts:
        if j.get('text') and j.get('motion') in MOVES:
            need = 0.4 + 0.055 * len(j['text'])              # (about 18 letters a second)
            rest = j['s'] * (1 - IN_MOST - OUT_MOST) if j['s'] < 2.2 else j['s'] - 0.8
            if rest < need:
                notes.append(f"{j['id']}: \"{j['text'][:40]}\" stands still for {rest:.1f} s only, reading it takes about {need:.1f} s: a longer \"s\", fewer words")
    return problems, notes


def lines():
    """The editor's input: the names, and when."""
    if simple():
        return []
    return ['HOW A TEXT MOVES ("motion" and "style" on a joke, words, title, freeze, black or endcard; without them it only pops): '
            + '; '.join(f'{k}{" (big)" if k in STRONG else ""} = {v}' for k, v in WHAT.items()) + '. STYLES: ' + '; '.join(f'{k} = {v}' for k, v in STYLE_WHAT.items())
            + '. The movement says the feeling: never the same twice in a row, at most one text in three with a big one, one style for one kind of joke in the whole video (a video with six '
            'looks has none). "colour" goes with every style.']
