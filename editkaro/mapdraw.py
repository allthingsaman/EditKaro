"""Draws a map as a moving clip (EK-032): flat land and sea, a state that grows from year to year, places, a dashed way, the year.

One projection (stereographic, seen from above the middle of the map), which keeps every shape right there: no country stretched. The
picture is drawn once, larger than the frame, and the camera comes closer to it the whole time; a state grows outwards from the border it
had before; places and stops come one after another (or on the words that name them: `at`, seconds). Nothing is decided here: maps.py hands
over a scene whose every thing has its source, and the years, the names and the source line stand on the screen as they come.

A scene: {'middle': (lon, lat), 'span': (width, height) in earth radii, 'lines': rings of today's countries (a map of today only), 'lit':
rings a little lighter, 'reservoirs': bool, 'areas': [{'label', 'steps': [rings, one per year]}], 'years': [{'text', 'about', 'at'}],
'places': [{'label', 'lon', 'lat', 'at', 'dot'}], 'routes': [{'points': [(lon, lat)], 'at'}], 'title', 'source', 'colours'}.
"""
import hashlib
import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import mapdata
from .common import rebuild_all

VERSION = 1
WIDE = 1.22                     # the camera begins this much further away, and comes closer until the end
KM = 6371.0                     # an earth radius
LEAST_KM = 900.0                # a map shows this much from side to side at least (one town alone would be a dot on nothing)
ROOM = (0.74, 0.66)             # what the map is about fills this share of the frame at most
GROW_S = 1.3                    # a state takes this long to its next border ...
STEP_S = 2.0                    # ... and a year stays on screen at least this long (maps.py counts with it)
DOT_S, WAY_S = 0.45, 1.6        # a place comes in; a way is drawn
SEA, LAND, LIT, COAST, WATER, RIVER, LINE = ((30, 22, 17), (72, 60, 48), (92, 78, 63), (122, 106, 90), (96, 72, 50), (134, 102, 72),
                                              (150, 136, 122))      # (BGR)
MORE = ((91, 114, 226), (120, 190, 120), (220, 140, 178))            # a third, a fourth and a fifth state on one map (BGR)
FAR = 6.0                       # points on the other side of the world: this many radii out, never back into the picture


def _cv2():
    import cv2
    return cv2


# ---------------------------------------------------------------- the projection

def _sphere(a):
    lon, lat = np.radians(np.asarray(a, np.float64).reshape(-1, 2)).T
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], 1)


def _frame_at(middle):
    lon, lat = np.radians(middle)
    return (_sphere([middle])[0], np.array([-math.sin(lon), math.cos(lon), 0.0]),
            np.array([-math.sin(lat) * math.cos(lon), -math.sin(lat) * math.sin(lon), math.cos(lat)]))


def flat(a, middle):
    """Points (lon, lat) on the plane of the map, in earth radii from its middle, y down."""
    c, east, north = _frame_at(middle)
    p = _sphere(a)
    x, y, cos = p @ east, p @ north, np.clip(p @ c, -1, 1)
    side = np.maximum(np.hypot(x, y), 1e-12)
    out = np.minimum(2 * np.tan(np.arccos(cos) / 2), FAR) / side
    out = np.where(side < 1e-9, 1.0, out)
    return np.stack([x * out, -y * out], 1)


def back(x, y, middle):
    """The (lon, lat) of a point of the plane."""
    c, east, north = _frame_at(middle)
    r = math.hypot(x, y)
    if r < 1e-12:
        return tuple(middle)
    a = 2 * math.atan(r / 2)
    p = math.cos(a) * c + math.sin(a) * (x / r * east - y / r * north)
    return math.degrees(math.atan2(p[1], p[0])), math.degrees(math.asin(max(-1, min(1, p[2]))))


def fit(points, shape=(16, 9), least_km=LEAST_KM):
    """(middle, span) of the map that shows these points (lon, lat) with room around them, in a frame of this shape."""
    p = _sphere(points)
    m = p.mean(0)
    m = m / max(np.linalg.norm(m), 1e-9)
    middle = (math.degrees(math.atan2(m[1], m[0])), math.degrees(math.asin(max(-1, min(1, m[2])))))
    for _ in range(4):
        q = flat(points, middle)
        lo, hi = q.min(0), q.max(0)
        middle = back(*((lo + hi) / 2), middle)
    q = flat(points, middle)
    w, h = q.max(0) - q.min(0)
    ratio = shape[0] / shape[1]
    wide = max(w / ROOM[0], h / ROOM[1] * ratio, least_km / KM * min(1.0, max(ratio, 0.6)))
    return middle, (wide, wide / ratio)


def outline_points(shape_rings):
    """The points a shape is fitted by: its rings without the small far ones (an island must not shrink the whole map)."""
    size = [abs(_area(r)) for r in shape_rings]
    most = max(size, default=0)
    got = [r for r, s in zip(shape_rings, size) if s >= most * 0.04]
    return np.concatenate(got) if got else np.zeros((0, 2))


def _area(r):
    a = np.asarray(r, np.float64)
    x, y = a[:, 0] * np.cos(np.radians(a[:, 1])), a[:, 1]
    return float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) / 2)


# ---------------------------------------------------------------- lines on the sheet

def _dense(a, step=1.0):
    """More points on long straight stretches (a border along a parallel is a curve on the map)."""
    a = np.asarray(a, np.float64)
    gap = np.abs(np.diff(a, axis=0)).max(1) if len(a) > 1 else np.zeros(0)
    if not len(gap) or gap.max() <= step:
        return a
    n = np.maximum(1, np.ceil(gap / step)).astype(int)
    at = np.concatenate([[0], np.cumsum(n)])
    k = np.arange(at[-1] + 1)
    return np.stack([np.interp(k, at, a[:, 0]), np.interp(k, at, a[:, 1])], 1)


def _clip(a, box):
    """A ring cut to the box (x0, y0, x1, y1), side by side."""
    for axis, edge, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        if len(a) < 3:
            return a[:0]
        d = (a[:, axis] - edge) * sign
        b, e = np.roll(a, -1, 0), np.roll(d, -1)
        inside, crosses = d >= 0, (d >= 0) != (e >= 0)
        if inside.all():
            continue
        t = np.where(crosses, d / np.where(d - e == 0, 1, d - e), 0)[:, None]
        cut = a + (b - a) * t
        both = np.stack([a, cut], 1).reshape(-1, 2)
        a = both[np.stack([inside, crosses], 1).reshape(-1)]
    return a


class Sheet:
    """The large picture the camera looks at: the frame at the end of the move, and what is around it at the beginning."""

    def __init__(self, middle, span, W, H):
        self.middle, self.px = middle, W / span[0]
        self.w, self.h = int(math.ceil(W * WIDE / 2)) * 2 + 8, int(math.ceil(H * WIDE / 2)) * 2 + 8
        self.box = (-60.0, -60.0, self.w + 60.0, self.h + 60.0)

    def xy(self, a):
        return flat(a, self.middle) * self.px + (self.w / 2, self.h / 2)

    def _near(self, p):
        x0, y0, x1, y1 = self.box
        lo, hi = p.min(0), p.max(0)
        return hi[0] >= x0 and lo[0] <= x1 and hi[1] >= y0 and lo[1] <= y1

    def areas(self, rings):
        """Rings as whole numbers for cv2 (sixteenths of a pixel), cut to the sheet and thinned."""
        cv2, out = _cv2(), []
        for r in rings:
            p = self.xy(_dense(r))
            if not self._near(p):
                continue
            p = _clip(p, self.box)
            if len(p) >= 3:
                p = cv2.approxPolyDP(p.astype(np.float32).reshape(-1, 1, 2), 0.4, True)
                if len(p) >= 3:
                    out.append(np.round(p * 16).astype(np.int32))
        return out

    def lines(self, rings, closed=True):
        """Lines the same way: only their stretches near the sheet, without the cut along the 180th meridian."""
        cv2, out = _cv2(), []
        x0, y0, x1, y1 = self.box
        for r in rings:
            a = _dense(r)
            p = self.xy(a)
            if len(p) < 2 or not self._near(p):
                continue
            seam = (np.abs(a[:, 0]) > 179.98) | (a[:, 1] < -89.9)
            lo, hi = np.minimum(p[:-1], p[1:]), np.maximum(p[:-1], p[1:])
            keep = (hi[:, 0] >= x0) & (lo[:, 0] <= x1) & (hi[:, 1] >= y0) & (lo[:, 1] <= y1) & ~(seam[:-1] & seam[1:])
            edge = np.flatnonzero(np.diff(np.concatenate([[False], keep, [False]]).astype(np.int8)))
            for a0, a1 in zip(edge[::2], edge[1::2]):
                q = cv2.approxPolyDP(p[a0:a1 + 1].astype(np.float32).reshape(-1, 1, 2), 0.4, False)
                out.append(np.round(q * 16).astype(np.int32))
        return out

    def mask(self, rings):
        """1 where the rings are (a ring inside another is a hole), 0 elsewhere, soft edges."""
        m = np.zeros((self.h, self.w), np.uint8)
        got = self.areas(rings)
        if got:
            _cv2().fillPoly(m, got, 255, _cv2().LINE_AA, 4)
        return m.astype(np.float32) / 255

    def strokes(self, rings, thick):
        m = np.zeros((self.h, self.w), np.uint8)
        got = self.lines(rings)
        if got:
            _cv2().polylines(m, got, False, 255, max(1, int(round(thick))), _cv2().LINE_AA, 4)
        return m.astype(np.float32) / 255


def _over(img, colour, alpha):
    """A flat colour over a picture (float32), by alpha."""
    a = alpha[..., None]
    img *= 1 - a
    img += a * np.asarray(colour, np.float32)
    return img


# ---------------------------------------------------------------- the scene

def _ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _middle_of(mask, k=4):
    """The point of a shape furthest from its border (where its name stands), or None. k: looked at this much smaller."""
    cv2 = _cv2()
    small = cv2.resize(mask, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA) if k > 1 else mask
    d = cv2.distanceTransform((small > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    y, x = np.unravel_index(int(d.argmax()), d.shape)
    return (int(x) * k + k // 2, int(y) * k + k // 2) if d[y, x] > 0 else None


def _order(old, new, seed):
    """0..1 for every pixel of `new`: when it is reached as the shape grows out of `old` (or out of its middle), equal steps of area."""
    cv2 = _cv2()
    k = 0.5
    a, b = (cv2.resize(m, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if m is not None else None for m in (old, new))
    start = (a > 0.5) if a is not None and (a > 0.5).any() else np.zeros(b.shape, bool)
    if not start.any():
        y, x = (int(seed[1] * k), int(seed[0] * k)) if seed else (b.shape[0] // 2, b.shape[1] // 2)
        start[min(max(y, 0), b.shape[0] - 1), min(max(x, 0), b.shape[1] - 1)] = True
    d = cv2.distanceTransform((~start).astype(np.uint8), cv2.DIST_L2, 5)
    fresh = d[(b > 0.05) & ~start]
    if not len(fresh):
        return np.zeros(new.shape, np.float32)
    marks = np.percentile(fresh, np.linspace(0, 100, 101))
    marks = np.maximum.accumulate(marks + np.arange(101) * 1e-6)
    o = np.interp(d, marks, np.linspace(0, 1, 101)).astype(np.float32)
    o[start] = 0
    return cv2.resize(o, (new.shape[1], new.shape[0]), interpolation=cv2.INTER_LINEAR)


class Scene:
    def __init__(self, spec, W, H, seconds):
        self.s, self.W, self.H, self.D = spec, W, H, float(seconds)
        self.u = min(W, H) / 1080                       # sizes are given for a picture 1080 pixels high
        from .colours import EDITKARO, to_rgb
        c = {**{k: to_rgb(v) for k, v in EDITKARO.items()}, **(spec.get('colours') or {})}
        self.accent = tuple(float(v) for v in c['accent'][::-1])
        self.colours = [self.accent, tuple(float(v) for v in c['accent2'][::-1]), *MORE]        # one for each state
        self.sheet = Sheet(tuple(spec['middle']), tuple(spec['span']), W, H)
        self._ground()
        self._states()
        self._names()
        self._words()
        self.kept = (None, None)

    # -- what stands still
    def _ground(self):
        cv2, sh, u = _cv2(), self.sheet, self.u
        land = sh.mask(mapdata.rings('land'))
        big = self.s['span'][0] * KM                    # the wider the map, the fewer rivers and lakes (small ones are only specks)
        least = 9 if big < 2500 else 6 if big < 6000 else 3
        lakes = sh.mask(mapdata.rings('lakes', lambda f: (self.s.get('reservoirs') or f['kind'] != 'Reservoir') and (f['rank'] or 0) <= least))
        self.land = land * (1 - lakes)
        img = np.empty((sh.h, sh.w, 3), np.float32)
        img[:] = SEA
        glow = cv2.GaussianBlur(cv2.resize(land, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA), (0, 0), 9 * u)
        _over(img, WATER, cv2.resize(glow, (sh.w, sh.h), interpolation=cv2.INTER_LINEAR) * 0.45)       # shallow water
        _over(img, LAND, self.land)
        if self.s.get('lit'):
            _over(img, LIT, sh.mask(self.s['lit']) * self.land)
        rivers = mapdata.rings('rivers', lambda f: 'Canal' not in f['kind'] and (f['rank'] or 0) <= least)
        _over(img, RIVER, sh.strokes(rivers, 1.8 * u) * 0.8 * land)
        _over(img, COAST, sh.strokes(mapdata.rings('land'), 1.6 * u) * 0.9)
        if self.s.get('lines'):
            _over(img, LINE, sh.strokes(self.s['lines'], 1.8 * u) * 0.85 * np.maximum(land, 0.25))
        self.ground = img

    # -- the states and their years
    def _states(self):
        """For each year the finished picture of the land and its states; for each change, when a pixel is reached (`order`)."""
        cv2, sh = _cv2(), self.sheet
        areas = self.s.get('areas') or []
        self.pictures, self.changes, before = [], [], [None] * len(areas)
        self.areas = [{'label': a.get('label'), 'where': None} for a in areas]
        small = [[] for _ in areas]
        for n in range(max([1, len(self.s.get('years') or []), *[len(a['steps']) for a in areas]])):
            img, order, lost = self.ground.copy(), None, None
            for k, a in enumerate(areas):
                rings, colour = a['steps'][n], self.colours[k % len(self.colours)]
                old, new = before[k], None
                if rings:
                    new = sh.mask(rings) * self.land
                    _over(img, colour, new * 0.58)
                    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, int(3.2 * self.u) | 1),) * 2)
                    edge = cv2.morphologyEx(new.astype(np.float32), cv2.MORPH_GRADIENT, k3)      # (around its land: an old
                    # border is drawn roughly in its file, and a second line out at sea looked like a mistake)
                    _over(img, tuple(min(255.0, v * 0.55 + 115) for v in colour), edge * 0.95)
                    if new.max() > 0.5:
                        small[k].append(cv2.resize(new, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA))
                    o = _order(old, new, _middle_of(new))
                    order = o if order is None else np.minimum(order, o)
                if old is not None:
                    gone = old > 0.5 if new is None else (old > 0.5) & (new < 0.5)
                    lost = gone if lost is None else lost | gone
                before[k] = new
            self.pictures.append(np.clip(img, 0, 255).astype(np.uint8))
            self.changes.append(self._change(n, order, lost))
        for a, got in zip(self.areas, small):
            where = got and (_middle_of(np.minimum.reduce(got), 1) or _middle_of(got[-1], 1))
            if where:                                   # its name stands where the state was in all of its years, else in the last one
                a['where'] = tuple(v * 4 + 2 for v in where)

    def _change(self, n, order, lost):
        """(box, the picture before, order) of what differs between the year before and this one, or None."""
        was = self.pictures[n - 1] if n else np.clip(self.ground, 0, 255).astype(np.uint8)
        diff = (was != self.pictures[n]).any(2)
        if (order is None and lost is None) or not diff.any():
            return None
        ys, xs = np.flatnonzero(diff.any(1)), np.flatnonzero(diff.any(0))
        y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
        o = np.full(diff.shape, -1, np.float32) if order is None else order
        if lost is not None:                            # what a state lost fades away everywhere at once (-1)
            o = np.where(lost, np.float32(-1), o)
        return (y0, y1, x0, x1), was[y0:y1, x0:x1].astype(np.float32), o[y0:y1, x0:x1].copy()

    def _land_at(self, n, grown):
        """The land and its states while year n comes in."""
        img = self.pictures[n].copy()
        if grown >= 1 or self.changes[n] is None:
            return img
        (y0, y1, x0, x1), was, order = self.changes[n]
        p = _ease(grown)
        share = np.where(order < 0, p, np.clip((p * 1.06 - order) / 0.06, 0, 1)).astype(np.float32)[..., None]
        part = img[y0:y1, x0:x1]
        part[:] = (was + (part.astype(np.float32) - was) * share).astype(np.uint8)
        return img

    # -- names that must not lie on each other
    def _names(self):
        from PIL import Image
        from . import textdraw
        from .polish import font_for
        sh, u = self.sheet, self.u
        W, H = self.W, self.H
        x0, y0 = (sh.w - W) / 2, (sh.h - H) / 2
        safe = (x0 + 30 * u, y0 + 30 * u, x0 + W - 30 * u, y0 + H - (60 if W >= H else 330) * u)
        head = (x0, y0, x0 + (W * 0.36 if W >= H else W), y0 + (0.24 if W >= H else 0.17) * H) if self.s.get('title') or self.s.get('years') else None
        taken, self.names = [head] if head else [], []
        spots = [(p, *sh.xy([(p['lon'], p['lat'])])[0]) for p in self.s.get('places') or []]
        taken += [(x - 12 * u, y - 12 * u, x + 12 * u, y + 12 * u) for p, x, y in spots if p.get('dot', True)]

        def put(words, size, choices, colour, at, area=False):
            f = font_for(words, max(12, int(round(size * u))))
            w, h = self._size(words, f)
            best = None
            for n, (cx, cy) in enumerate(choices(w, h)):
                r = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                hit = sum(max(0, min(r[2], q[2]) - max(r[0], q[0])) * max(0, min(r[3], q[3]) - max(r[1], q[1])) for q in taken)
                out = max(0, safe[0] - r[0]) + max(0, r[2] - safe[2]) + max(0, safe[1] - r[1]) + max(0, r[3] - safe[3])
                cost = hit / (w * h) * 10 + out / 20 + n * 0.01
                if best is None or cost < best[0]:
                    best = (cost, r)
            r = best[1]
            taken.append(r)
            pad = int(14 * u) + 4
            pic = Image.new('RGBA', (int(w) + 2 * pad, int(h) + 2 * pad), (0, 0, 0, 0))
            textdraw.text(pic, (pic.width // 2, pic.height // 2), words, f, (*colour, 255), anchor='mm')
            self.names.append({'pic': self._shadow(pic), 'x': int(round(r[0] - pad)), 'y': int(round(r[1] - pad)), 'at': at, 'area': area})

        for p, x, y in spots:
            if p.get('dot', True):
                gap = 24 * u
                put(p['label'], 34, lambda w, h, x=x, y=y: [(x + gap + w / 2, y), (x - gap - w / 2, y), (x, y - gap - h / 2), (x, y + gap + h / 2),
                                                            (x + gap + w / 2, y - h * 0.8), (x + gap + w / 2, y + h * 0.8), (x - gap - w / 2, y - h * 0.8),
                                                            (x - gap - w / 2, y + h * 0.8)], (255, 255, 255), p['at'])
            else:
                put(p['label'], 32, lambda w, h, x=x, y=y: [(x, y)], (188, 204, 216), p['at'])
        for a in self.areas:
            if a['label'] and a['where']:
                x, y = a['where']
                put(a['label'], 44, lambda w, h, x=x, y=y: [(x, y), (x, y - h * 1.3), (x, y + h * 1.3), (x + w * 0.7, y), (x - w * 0.7, y),
                                                            (x, y - h * 2.6), (x, y + h * 2.6)], (255, 255, 255), 0.5, area=True)
        self.spots = spots

    @staticmethod
    def _size(words, f):
        from PIL import Image, ImageDraw
        b = ImageDraw.Draw(Image.new('L', (4, 4))).textbbox((0, 0), words, font=f, anchor='mm')
        return b[2] - b[0] + 4, b[3] - b[1] + 4

    def _shadow(self, pic):
        """(BGR, alpha) of a picture of words over its own soft shadow."""
        cv2 = _cv2()
        a = np.asarray(pic, np.float32)
        ink = a[..., 3] / 255
        soft = np.clip(cv2.GaussianBlur(ink, (0, 0), 5 * self.u) * 1.7, 0, 0.8)
        alpha = ink + soft * (1 - ink)
        return a[..., 2::-1] * (ink / np.maximum(alpha, 1e-6))[..., None], alpha

    # -- the title, the year and the source: they stand on the frame, not on the map
    def _words(self):
        from PIL import Image
        from . import textdraw
        from .polish import font_for
        W, H, u, tall = self.W, self.H, self.u, self.H > self.W

        def layer(rows):
            img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            for words, size, x, y, colour in rows:
                f = font_for(words, max(11, int(round(size * u))))
                while size > 14 and self._size(words, f)[0] > W - 2 * x:
                    size -= 2
                    f = font_for(words, max(11, int(round(size * u))))
                textdraw.text(img, (x, y), words, f, (*colour, 255), anchor='la')
            bgr, alpha = self._shadow(img)
            ys, xs = np.flatnonzero((alpha > 0.004).any(1)), np.flatnonzero((alpha > 0.004).any(0))
            y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1          # (only the part with words, so a frame is quick)
            return (bgr[y0:y1, x0:x1].copy(), alpha[y0:y1, x0:x1].copy()), int(x0), int(y0)
        left, top = int(W * 0.05), int(H * (0.055 if not tall else 0.075))
        title, source = str(self.s.get('title') or ''), str(self.s.get('source') or '')
        self.fixed = [layer([(title, 46, left, top, (255, 255, 255))])] if title else []
        if source:                                      # small, at the very bottom; in a vertical video above the app's own buttons
            self.fixed.append(layer([(source, 21, left, int(H * 0.957) if not tall else int(H * 0.80), (176, 190, 200))]))
        ytop = top + int((62 if title else 0) * u)
        accent = tuple(int(v) for v in self.accent[::-1])
        self.years = []
        for y in self.s.get('years') or []:
            rows = [('about', 34, left, ytop, (200, 210, 218))] if y.get('about') else []
            rows.append((y['text'], 104, left, ytop + int((40 if y.get('about') else 0) * u), accent))
            self.years.append({'at': y['at'], 'pic': layer(rows)})

    # -- one picture
    def _state_at(self, t):
        """What has come until t, as numbers that stay the same while nothing changes (so the sheet is only drawn when it does)."""
        years = self.s.get('years') or [{'at': 0.0}]
        n = max((k for k, y in enumerate(years) if t >= y['at'] - 1e-6), default=0)
        grown = 1.0 if t >= self.D - 0.05 else min(1.0, max(0.0, (t - years[n]['at']) / GROW_S))
        dots = tuple(round(min(1.0, max(0.0, (t - p['at']) / DOT_S)), 3) for p in self.s.get('places') or [])
        ways = tuple(round(min(1.0, max(0.0, (t - r['at']) / WAY_S)), 3) for r in self.s.get('routes') or [])
        names = tuple(round(min(1.0, max(0.0, (t - x['at']) / DOT_S)), 3) for x in self.names)
        return n, round(grown, 3), dots, ways, names

    def _draw(self, state):
        n, grown, dots, ways, names = state
        img = self._land_at(n, grown)
        for r, share in zip(self.s.get('routes') or [], ways):
            self._way(img, r, _ease(share))
        for (q, x, y), share in zip(self.spots, dots):
            if share > 0 and q.get('dot', True):
                self._dot(img, x, y, share)
        for x, share in zip(self.names, names):
            if share > 0:
                self._paste(img, x['pic'], x['x'], x['y'], _ease(share))
        return img

    def _dot(self, img, x, y, share):
        cv2, u = _cv2(), self.u
        c = (int(round(x * 16)), int(round(y * 16)))
        s = 1 + 0.5 * math.sin(math.pi * min(1, share))
        cv2.circle(img, c, int(12 * u * s * 16 * min(1, share * 2)), (18, 14, 12), -1, cv2.LINE_AA, 4)
        cv2.circle(img, c, int(10 * u * s * 16 * min(1, share * 2)), (255, 255, 255), -1, cv2.LINE_AA, 4)
        cv2.circle(img, c, int(6 * u * s * 16 * min(1, share * 2)), self.accent, -1, cv2.LINE_AA, 4)

    def _way(self, img, r, share):
        """A way as dashes from stop to stop, along the shortest line on the globe (never a road nobody knows)."""
        if share <= 0:
            return
        cv2, u = _cv2(), self.u
        pts = [_great(a, b) for a, b in zip(r['points'], r['points'][1:])]
        q = self.sheet.xy(np.concatenate(pts))
        far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        end, dash, gap = far[-1] * share, 20 * u, 13 * u
        layer = np.zeros(img.shape[:2], np.uint8)
        a = 0.0
        while a < end:
            b = min(a + dash, end)
            k = np.linspace(a, b, 5)
            seg = np.stack([np.interp(k, far, q[:, 0]), np.interp(k, far, q[:, 1])], 1)
            cv2.polylines(layer, [np.round(seg * 16).astype(np.int32).reshape(-1, 1, 2)], False, 255, max(2, int(round(5 * u))), cv2.LINE_AA, 4)
            a += dash + gap
        ys, xs = np.flatnonzero(layer.any(1)), np.flatnonzero(layer.any(0))
        if not len(ys):
            return
        pad = int(14 * u) + 2
        y0, y1, x0, x1 = max(0, ys[0] - pad), ys[-1] + pad, max(0, xs[0] - pad), xs[-1] + pad
        m = layer[y0:y1, x0:x1].astype(np.float32) / 255
        part = img[y0:y1, x0:x1].astype(np.float32)
        _over(part, (10, 8, 6), cv2.GaussianBlur(m, (0, 0), 4 * u) * 0.8)
        img[y0:y1, x0:x1] = _over(part, (255, 255, 255), m).astype(np.uint8)

    @staticmethod
    def _paste(img, pic, x, y, share):
        bgr, alpha = pic
        x0, y0, x1, y1 = max(0, x), max(0, y), min(img.shape[1], x + bgr.shape[1]), min(img.shape[0], y + bgr.shape[0])
        if x0 >= x1 or y0 >= y1:
            return
        a = (alpha[y0 - y:y1 - y, x0 - x:x1 - x] * share)[..., None]
        part = img[y0:y1, x0:x1]
        part[:] = np.clip(part * (1 - a) + bgr[y0 - y:y1 - y, x0 - x:x1 - x] * a, 0, 255).astype(np.uint8)

    def frame(self, t):
        """The picture at t seconds, BGR."""
        cv2 = _cv2()
        state = self._state_at(t)
        if self.kept[0] != state:
            self.kept = (state, self._draw(state))
        x = min(1.0, max(0.0, t / max(self.D, 0.1)))
        z = 1 / WIDE + (1 - 1 / WIDE) * (1 - (1 - x) ** 1.8)         # quick at first, then slower and slower, never still
        sh = self.sheet
        m = np.array([[z, 0, self.W / 2 - z * sh.w / 2], [0, z, self.H / 2 - z * sh.h / 2]], np.float64)
        img = cv2.warpAffine(self.kept[1], m, (self.W, self.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        for pic in self.fixed:
            self._paste(img, *pic, 1.0)
        n = state[0]
        if self.years:
            share = 1.0 if t >= self.D - 0.05 else min(1.0, max(0.0, (t - self.years[n]['at']) / 0.35))
            if n and share < 1:
                self._paste(img, *self.years[n - 1]['pic'], 1 - share)
            self._paste(img, *self.years[n]['pic'], share)
        return img


def _great(a, b, n=40):
    """Points along the shortest way on the globe from a to b (lon, lat)."""
    p, q = _sphere([a])[0], _sphere([b])[0]
    w = math.acos(max(-1, min(1, float(p @ q))))
    if w < 1e-9:
        return np.array([a, b], np.float64)
    k = np.linspace(0, 1, n)[:, None]
    v = (np.sin((1 - k) * w) * p + np.sin(k * w) * q) / math.sin(w)
    return np.degrees(np.stack([np.arctan2(v[:, 1], v[:, 0]), np.arcsin(np.clip(v[:, 2], -1, 1))], 1))


# ---------------------------------------------------------------- files

def _key(spec, *more):
    def plain(x):
        if isinstance(x, np.ndarray):
            return hashlib.md5(x.tobytes()).hexdigest()
        return str(x)
    return hashlib.md5(json.dumps([VERSION, mapdata.VERSION, spec, *more], sort_keys=True, default=plain).encode()).hexdigest()[:10]


def still(spec, path, W=960, H=540, seconds=8.0):
    """The map as it stands at its end, as a picture -> path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _cv2().imencode(path.suffix or '.png', Scene(spec, W, H, seconds).frame(seconds))[1].tofile(str(path))
    return path


def clip(spec, folder, stem, W, H, fps, seconds):
    """The map as a moving clip -> its path (kept from the last build when nothing in it changed)."""
    from .stillmove import codec_args
    fps = Fraction(fps)
    args, ext = codec_args(H)
    out = Path(folder) / f'{stem}-{_key(spec, W, H, str(fps), round(seconds, 3), ext)}{ext}'
    if out.exists() and not rebuild_all():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    scene, tmp = Scene(spec, W, H, seconds), out.with_name('tmp-' + out.name)
    rate = f'{fps.numerator}/{fps.denominator}'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', rate, '-i', '-',
                          *args, '-r', rate, str(tmp)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for k in range(max(1, int(round(seconds * float(fps))))):
            p.stdin.write(scene.frame(k / float(fps)).tobytes())
        p.stdin.close()
    except OSError:
        pass
    err = p.stderr.read().decode('utf-8', 'replace')
    if p.wait() != 0 or not tmp.exists():
        raise RuntimeError(f'the map {stem} could not be made into a clip: {err[-300:]}')
    for old in out.parent.glob(f'{stem}-??????????{ext}'):
        old.unlink()
    tmp.replace(out)
    return out
