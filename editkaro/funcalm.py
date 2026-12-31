"""1 January 2027: where a written joke stands when nobody named a place: the calmer one of its usual places.

Each design has one, two or three places where it usually stands (`jokes.DESIGNS`, "at"). Until now the first free one was taken, whatever was behind it: letters over the lights and the number plate of a car while the sky
above it was empty, white letters on a white wall. In a video begun from 1 January 2027 on code looks at the picture behind those places:

  - another usual place is taken only when it is much calmer there (few details, little that moves);
  - letters that stand on the picture itself (no card of their own) never go to a light ground, and leave one when another usual place is dark.

Only among the places that are free anyway (his webcam and the game's own writing stay seen), never the middle, never a place that is not usual for the design: measured on 128 jokes of four finished videos, "the calmest free
place of all" was nearly always the back of the player's own figure. `"where"` on the entry always wins. What a joke talks about is not known here: a list on a phone is calm, and words may still lie over it; that is what the
storyboard, the critic and "where" are for. Settings "joke_calm_place": "new" (the default), true, or false: as before.
"""
import cv2
import numpy as np

from .common import for_new, settings

W, H = 320, 180                # looked at in so small pictures
MUCH = 0.62                    # another place is taken when it has at most this share of the first one's details and movement
CALM = 4.0                     # behind the first place it is calm enough: nothing to win
LETTERS = ('line', 'dry')      # designs without a card behind their words
TOO_LIGHT, DARK_ENOUGH = 160, 130      # the ground behind white letters (0 to 255)


def on(pdir):
    return for_new(pdir, 'joke_calm_place', settings())


def small(img):
    """A picture (RGB) as this module looks at it."""
    return cv2.resize(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)


def behind(pics, box):
    """(unrest, light) of the picture behind a box (shares: left, top, right, bottom): details plus what moves from picture to picture."""
    x0, y0, x1, y1 = (int(min(max(v, 0.0), 1.0) * n) for v, n in zip(box, (W, H, W, H)))
    cut = np.s_[y0:max(y1, y0 + 2), x0:max(x1, x0 + 2)]
    detail = np.mean([cv2.magnitude(cv2.Sobel(p, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(p, cv2.CV_32F, 0, 1) / 8)[cut].mean() for p in pics])
    moves = np.mean([np.abs(a - b)[cut].mean() for a, b in zip(pics, pics[1:])]) if len(pics) > 1 else 0.0
    return float(detail + moves), float(np.mean([p[cut].mean() for p in pics]))


def choose(design, rows):
    """The place to take. rows: [(name, unrest, light)] of its free usual places, the first one is where it stands without this module."""
    first, letters = rows[0], design in LETTERS
    if letters and first[2] > TOO_LIGHT:
        dark = [r for r in rows[1:] if r[2] <= DARK_ENOUGH]
        return min(dark, key=lambda r: r[1])[0] if dark else first[0]
    if first[1] <= CALM:
        return first[0]
    calm = [r for r in rows[1:] if r[1] <= MUCH * first[1] and not (letters and r[2] > max(DARK_ENOUGH, first[2]))]
    return min(calm, key=lambda r: r[1])[0] if calm else first[0]


def free(w, h, avoid, names, places):
    """[(name, box)]: which of these places cover as little of `avoid` as the best of all `places` does, in their order."""
    out = {}
    for n, (cx, cy) in places.items():
        cx, cy = min(max(cx, w / 2 + 0.02), 1 - w / 2 - 0.02), min(max(cy, h / 2 + 0.03), 1 - h / 2 - 0.03)
        b = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        out[n] = b, sum(m * max(0.0, min(b[2], x1) - max(b[0], x0)) * max(0.0, min(b[3], y1) - max(b[1], y0)) / (w * h) for (x0, y0, x1, y1), m in avoid)
    least = min(bad for _, bad in out.values())
    return [(n, out[n][0]) for n in names if n in out and out[n][1] <= least + 0.02]


def place(design, usual, w, h, avoid, places, pictures):
    """The name of a better usual place for this joke, or None (it stays where it stands today). places: {name: (cx, cy)}, today's order; pictures(): what is on screen meanwhile (RGB)."""
    names = [n for n in usual or () if n != 'center']
    if len(names) < 2:
        return None
    rows = free(w, h, avoid, names, places)
    if len(rows) < 2 or rows[0][0] != next(iter(places)):        # (its first place is taken: today's rule finds the next one)
        return None
    pics = [small(p) for p in pictures()]
    got = choose(design, [(n, *behind(pics, b)) for n, b in rows]) if pics else rows[0][0]
    return got if got != rows[0][0] else None
