"""The moving page (EK-025 phase 2): a capture (editkaro/capture.py) as a clip. The real page comes in as a sheet, runs down to
the quoted line, comes closer, and a marker goes over the words while the rest gets darker; the strip with the source and
its date is there from the first picture to the last.

Every picture is cut out of the captured page itself (nothing is drawn but the marker, the shade and the strip), at the
place the camera is at that moment, to a part of a pixel, so it moves smoothly; a fast run down the page is smeared
the way a camera smears it. A line far down a long page: the run shows the first screens and the last ones, the middle
is jumped at the fastest moment. Drawn with OpenCV on the processor (small work a picture), written through
card.x264_or_card (`python run.py gpu`: 'proof-page').
"""
import hashlib
import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from .captions import letters
from .common import load_json, rate

VERSION = 1                     # of the way the clip looks (a new one: made again)
EXTRA_S = 0.6                   # the clip is this much longer than its place
SHORT, LONG = 3.5, 14.0         # seconds a clip can be
IN_S = 0.55                     # the sheet comes in
DRIFT = 0.012                   # the slow push over the whole clip, a second
YELLOW = (92, 230, 255)         # the marker (blue, green, red)
SHADE = 0.52                    # how bright the rest of the page stays under the marker's line
V_CLEAR = 0.50                  # EK-031: in a vertical video the marked words end above this part of its height, when they fit
DESK = (38, 32, 28)             # behind the sheet, when the page has no colour to give it
PAPER = (236, 233, 231)         # around and between the pages of a PDF


def size_of(pdir):
    """(width, height, pictures a second) of a project's timeline."""
    t = load_json(Path(pdir) / 'timeline.json', None) or load_json(Path(pdir) / 'project.json', {}) or {}
    return int(t.get('width') or 1920), int(t.get('height') or 1080), rate(t.get('fps'), '30/1')


def read(path):
    import cv2
    return cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)     # (a folder name in Hindi works too)


def _ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def _out(x):
    return 1 - (1 - min(1.0, max(0.0, x))) ** 4


# ---------------------------------------------------------------- the page's pictures

class Page:
    """The captured pictures as one page: every level is (pixels a unit, left, top, the picture)."""

    def __init__(self, rec, folder, W, H, start):
        import cv2
        self.cv2, self.folder, self.rec = cv2, Path(folder), rec
        self.w, self.h = float(rec['w']), float(rec['doc_h'])
        self.jump = (0.0, 0.0)                              # the part of a long page that is left out: from, to
        if rec.get('gap'):                                  # (the browser took no pictures there: capture/page.mjs)
            self.jump = tuple(rec['gap'])
        base = self._level([p for p in rec['pictures'] if not p.get('close')], start['s'])
        close = [p for p in rec['pictures'] if p.get('close')]
        self.levels = [base]
        full = self._level([p for p in rec['pictures'] if not p.get('close')], None)
        if full[0] > base[0] * 1.08:
            self.levels.append(full)
        if close:
            top = self._level(close, None)
            step = self.levels[-1][0] * 1.3
            while step < top[0] * 0.93:
                self.levels.append(self._smaller(top, step))
                step *= 1.3
            self.levels.append(top)

    def at(self, y):
        """The place of a height of the page once the middle is left out."""
        a, b = self.jump
        return y if y <= a else max(a, y - (b - a))

    def _smaller(self, level, s):
        k, x, y, img = level
        h, w = img.shape[:2]
        size = (max(1, round(w * s / k)), max(1, round(h * s / k)))
        return size[0] / (w / k), x, y, self.cv2.resize(img, size, interpolation=self.cv2.INTER_AREA)

    def _level(self, pictures, want):
        """The pictures laid on the page, at `want` pixels a unit (None: the finest they have)."""
        cv2 = self.cv2
        s = max(p['scale'] for p in pictures)
        s = min(want, s) if want else s
        a, b = self.jump
        close = bool(pictures[0].get('close'))
        paper = bool(self.rec.get('paper'))
        pad = 30 if paper else 0
        y0 = max(0.0, min(p['y'] for p in pictures) - pad) if close else 0.0
        y1 = min(self.h, max(p['y'] + p['h'] for p in pictures) + pad) if close else self.h
        top = self.at(y0)
        out = np.empty((max(1, math.ceil((self.at(y1) - top) * s)), max(1, round(self.w * s)), 3), np.uint8)
        out[:] = PAPER if paper else 255
        for p in pictures:
            if p['y'] >= a and p['y'] + p['h'] <= b:
                continue
            img = read(self.folder / p['file'])
            size = (max(1, round(p['w'] * s)), max(1, round(p['h'] * s)))
            if (img.shape[1], img.shape[0]) != size:
                img = cv2.resize(img, size, interpolation=cv2.INTER_AREA if size[0] < img.shape[1] else cv2.INTER_CUBIC)
            if paper:
                self._shadow(out, round(p['x'] * s), round((p['y'] - y0) * s), *size, s)
            rows = [(p['y'], min(p['y'] + p['h'], a)), (max(p['y'], b), p['y'] + p['h'])] if b > a else [(p['y'], p['y'] + p['h'])]
            for r0, r1 in rows:
                if r1 <= r0:
                    continue
                i0, i1 = round((r0 - p['y']) * s), round((r1 - p['y']) * s)
                o0, x0 = round((self.at(r0) - top) * s), round(p['x'] * s)
                part = img[i0:i1][:max(0, out.shape[0] - o0), :out.shape[1] - x0]
                out[o0:o0 + part.shape[0], x0:x0 + part.shape[1]] = part
        return s, 0.0, top, out

    def _shadow(self, out, x, y, w, h, s):
        """A soft shade around a sheet of paper."""
        cv2, r = self.cv2, max(3, int(14 * s))
        y0, y1, x0, x1 = max(0, y - 2 * r), min(out.shape[0], y + h + 2 * r), max(0, x - 2 * r), min(out.shape[1], x + w + 2 * r)
        k = 8
        m = np.zeros(((y1 - y0) // k + 1, (x1 - x0) // k + 1), np.float32)
        m[(y - y0) // k + r // k // 2:(y + h - y0) // k + 1, (x - x0) // k:(x + w - x0) // k + 1] = 1
        m = cv2.GaussianBlur(m, (0, 0), max(1.0, r / k))
        m = cv2.resize(m, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)[..., None]
        part = out[y0:y1, x0:x1]
        part[:] = (part * (1 - 0.28 * m)).astype(np.uint8)

    def view(self, cx, cy, s, W, H):
        """What the camera sees: the page around (cx, cy) at s pixels a unit, W x H; (picture, its sheet's edges x0, y0,
        x1, y1 in the picture)."""
        x0, y0, x1, y1 = cx - W / 2 / s, cy - H / 2 / s, cx + W / 2 / s, cy + H / 2 / s
        end = self.at(self.h)
        fit = [lv for lv in self.levels if lv[2] <= max(0.0, y0) + 0.6 and lv[2] + lv[3].shape[0] / lv[0] >= min(end, y1) - 0.6] or [self.levels[0]]
        lv = next((lv for lv in fit if lv[0] >= s * 0.999), fit[-1])
        k, lx, ly, img = lv
        f = s / k                                           # (never more than a step smaller: the levels see to that)
        m = np.float64([[f, 0, (lx - x0) * s + 0.5 * f - 0.5], [0, f, (ly - y0) * s + 0.5 * f - 0.5]])
        got = self.cv2.warpAffine(img, m, (W, H), flags=self.cv2.INTER_CUBIC, borderMode=self.cv2.BORDER_REPLICATE)
        return got, ((0 - x0) * s, (0 - y0) * s, (self.w - x0) * s, (end - y0) * s)


# ---------------------------------------------------------------- where the camera is

def path(rec, W, H, seconds):
    """The camera's way: {'start', 'end' ({cx, cy, vw}), 't': (in, the move starts, the move ends, the marker is done)}. All in
    the page's own units; vw is how much of its width is seen."""
    tall = H > W
    w, h = float(rec['w']), float(rec['doc_h'])
    q = rec.get('lines') or []
    vw0 = w / (0.94 if tall else 0.88) if not rec.get('paper') else w / 0.98
    if rec.get('photo') and not q:                           # a photo without a line to show: all of it
        vw0 = max(vw0, h * W / H / 0.96)
    vh0 = vw0 * H / W
    cy0 = h / 2 if h <= vh0 * 0.98 else vh0 * (0.5 - 0.07)
    head = rec.get('headline')
    if head and head[1] > (0.26 if tall else 0.55) * vh0:    # a tall banner above the headline: start at the headline
        cy0 = max(cy0, min(head[1] + (0.34 if tall else 0.22) * vh0, h - vh0 / 2))
    start = {'cx': w / 2, 'cy': cy0, 'vw': vw0}
    left = math.exp(-DRIFT * (seconds + EXTRA_S))            # what the slow push takes until the end
    t_in = IN_S
    if q:
        x0, x1 = min(b[0] for b in q), max(b[0] + b[2] for b in q)
        y0, y1 = min(b[1] for b in q), max(b[1] + b[3] for b in q)
        font = float(rec.get('font') or 16)
        share = letters(W, H) / W                            # EK-031: a vertical video: the words as large as its captions
        vw = max((x1 - x0) / (0.92 if tall else 0.80), (y1 - y0) * W / H / 0.46, font / (1.15 * share) if tall else font * W / H / 0.05) / left
        cx = (x0 + x1) / 2
        c0, _, cw, _ = rec.get('column') or (x0, 0, x1 - x0, 0)
        whole = cw / (0.94 if tall else 0.9) / left              # the text's whole lines, when they are big enough to read
        if vw < whole and c0 <= x0 and x1 <= c0 + cw and font / whole >= (0.97 * share if tall else 0.034 * H / W):
            vw, cx = whole, c0 + cw / 2
        vw = min(vw, vw0)
        vh = vw * H / W
        edge = c0 - 0.05 * vw                                    # else from their first word, when the marked words fit then
        if vw < whole * 0.99 and x1 <= edge + vw * 0.95 * left:
            cx = edge + vw / 2
        cx = min(max(cx, vw / 2 - 0.02 * w), w - vw / 2 + 0.02 * w) if vw < w else w / 2
        end = {'cx': cx, 'cy': (y0 + y1) / 2 + 0.05 * vh, 'vw': vw}
        if tall:                                                 # above the apps' buttons (right, lower half) and the captions
            half = (y1 - y0) / 2 / vh
            end['cy'] = (y0 + y1) / 2 + (0.5 - max(0.13 + half, min(0.38, V_CLEAR - half))) * vh
        away = abs(end['cy'] - cy0) / vh0
        hold = min(0.9, max(0.3, 0.13 * seconds))
        move = min(1.5, max(0.8, 0.75 + 0.12 * away))
        room = seconds - 1.6                                 # at least 1.6 s with the marker on
        k = min(1.0, room / (t_in + hold + move + 0.6))
        t1 = (t_in + hold) * k
        t2 = t1 + move * k
        t3 = t2 + min(1.1, max(0.4, 0.32 * len(q))) * k
        return {'start': start, 'end': end, 't': (t_in * k, t1, t2, t3)}
    end = dict(start)
    if h > vh0 * 1.25:                                       # nothing to highlight: a slow way down the first screen
        end['cy'] = min(cy0 + 0.22 * vh0, h - vh0 / 2)
    end['vw'] = vw0 * 0.95
    return {'start': start, 'end': end, 't': (t_in, t_in, seconds + EXTRA_S, None)}


def camera(way, t, page=None):
    """(cx, cy, vw) at a moment."""
    a, b = way['start'], way['end']
    t_in, t1, t2, _ = way['t']
    x = (t - t1) / max(1e-6, t2 - t1)
    go = _ease(x) if way['t'][3] is not None else min(1.0, max(0.0, x))
    near = _ease((x - 0.22) / 0.78) if way['t'][3] is not None else go       # first down the page, then closer
    at = page.at if page else (lambda y: y)
    vw = math.exp(math.log(a['vw']) * (1 - near) + math.log(b['vw']) * near) * math.exp(-DRIFT * t)
    cy = at(a['cy']) * (1 - go) + at(b['cy']) * go
    return a['cx'] * (1 - near) + b['cx'] * near, cy, vw


def letters_seen(rec, W, H, seconds):
    """How large the marked words' letters are in the picture, in pixels, once the marker is on (None: nothing is marked)."""
    way = path(rec, W, H, seconds)
    return round(float(rec.get('font') or 16) * W / camera(way, way['t'][3])[2], 1) if way['t'][3] is not None else None


def too_small(rec, W, H, seconds):
    """EK-031: [the letters' size, the captions'] in pixels when the marked words of a vertical video are clearly smaller than its
    captions (a long line of a PDF: a page of paper can't be laid out again), else None."""
    px = letters_seen(rec, W, H, seconds) if H > W else None
    return [round(px), round(letters(W, H))] if px and px < 0.8 * letters(W, H) else None


# ---------------------------------------------------------------- the strip

def strip(rec, W, H, accent=(255, 214, 0)):
    """The source and its dates: (the picture with its see-through part, x, y). Bottom left; in a vertical video higher up,
    over the app's own words and buttons."""
    from PIL import Image, ImageDraw
    from . import textdraw
    from .capture import strip_words
    from .polish import V_SAFE_X, V_SAFE_Y, font_for
    who, when = strip_words(rec)
    tall, unit = H > W, min(W, H)
    big, small = round(unit * (0.036 if tall else 0.034)), round(unit * (0.029 if tall else 0.0255))
    draw = ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    most = round(W * (V_SAFE_X[1] - V_SAFE_X[0]) if tall else W * 0.62) - 3 * big

    def fitted(words, size):
        f = font_for(words, size)
        while size > 0.7 * (big if words == who else small) and textdraw.length(draw, words, f) > most:
            size -= 1
            f = font_for(words, size)
        while len(words) > 12 and textdraw.length(draw, words, f) > most:
            words = words[:-2].rstrip(' ·.…') + '…'
        return words, f
    rows = [(*fitted(who, big), (255, 255, 255, 255), big)] + ([(*fitted(when, small), (206, 212, 220, 255), small)] if when else [])
    pad, gap, bar = round(big * 0.72), round(big * 0.42), max(4, round(big * 0.2))
    bw = int(max(textdraw.length(draw, w, f) for w, f, _, _ in rows)) + 2 * pad + bar
    bh = sum(size for _, _, _, size in rows) + gap * (len(rows) - 1) + 2 * round(pad * 0.8)
    img = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=round(big * 0.34), fill=(18, 21, 27, 250))
    d.rounded_rectangle((0, 0, bar + round(big * 0.34), bh - 1), radius=round(big * 0.34), fill=(*accent, 255))
    d.rectangle((bar, 0, bar + round(big * 0.34) + 1, bh - 1), fill=(18, 21, 27, 255))
    y = round(pad * 0.8)
    for words, f, fill, size in rows:
        box = d.textbbox((0, 0), 'Hg', font=f, anchor='la')
        textdraw.text(img, (bar + pad, y - box[1] + (size - (box[3] - box[1])) / 2), words, f, fill)
        y += size + gap
    if tall:
        return img, round(W * V_SAFE_X[0]), round(H * V_SAFE_Y[1]) - bh
    return img, round(W * 0.035), H - bh - round(H * 0.05)


# ---------------------------------------------------------------- the pictures

class Film:
    def __init__(self, rec, folder, W, H, fps, seconds, accent=(255, 214, 0)):
        import cv2
        self.cv2, self.rec, self.W, self.H = cv2, rec, W, H
        self.fps, self.seconds = Fraction(fps), seconds
        self.way = path(rec, W, H, seconds)
        st = dict(self.way['start'], s=W / self.way['start']['vw'])
        self.page = Page(rec, folder, W, H, st)
        pic, x, y = strip(rec, W, H, accent)
        a = np.asarray(pic).astype(np.float32)
        self.strip = (x, y, a[..., 2::-1] * (a[..., 3:] / 255), 1 - a[..., 3:] / 255)
        self.lines = [[b[0], self.page.at(b[1]), b[2], b[3]] for b in rec.get('lines') or []]
        self.desk = self._desk()
        self.dark = self._dark()

    @property
    def frames(self):
        return math.ceil((self.seconds + EXTRA_S) * self.fps)

    def _desk(self):
        """Behind the sheet: the page's own first screen, far out of focus and dark."""
        cv2 = self.cv2
        c = self.way['start']
        img, _ = self.page.view(c['cx'], self.page.at(c['cy']), self.W / c['vw'], self.W, self.H)
        small = cv2.GaussianBlur(cv2.resize(img, (64, 36), interpolation=cv2.INTER_AREA), (0, 0), 9).astype(np.float32)
        small = small * 0.16 + np.float32(DESK) * 0.75
        fall = 1 - 0.35 * np.linspace(-1, 1, 36, dtype=np.float32)[:, None, None] ** 2
        big = cv2.resize(small * fall, (self.W, self.H), interpolation=cv2.INTER_CUBIC)
        grain = np.random.default_rng(3).random((self.H, self.W, 1), np.float32) - 0.5     # (no stripes in a soft dark area)
        return np.clip(big + grain * 1.6 + 0.5, 0, 255).astype(np.uint8)

    def _dark(self):
        """Is the page dark where the words are (light letters)? The marker lights it up then, instead of colouring it."""
        if not self.lines:
            return False
        x, y, w, h = self.lines[0]
        s, lx, ly, img = self.page.levels[0]
        part = img[max(0, int((y - ly) * s)):int((y + h - ly) * s) + 1, max(0, int((x - lx) * s)):int((x + w - lx) * s) + 1]
        return bool(part.size) and float(np.median(part)) < 110

    def frame(self, n):
        t = float(n / self.fps)
        cv2, W, H = self.cv2, self.W, self.H
        cx, cy, vw = camera(self.way, t, self.page)
        s = W / vw
        came = 1 - _out(t / max(1e-6, self.way['t'][0]))
        cy -= came * 0.5 * H / s                                      # the sheet comes up from below
        before = camera(self.way, max(0.0, t - float(1 / self.fps)), self.page)
        was = 1 - _out(max(0.0, t - float(1 / self.fps)) / max(1e-6, self.way['t'][0]))
        fast = abs(cy - (before[1] - was * 0.5 * H / (W / before[2]))) * s * 0.5 if n else 0.0      # pixels, half a picture long
        smear = min(int(fast), H // 2)
        if smear >= 2:
            tall, (x0, y0, x1, y1) = self.page.view(cx, cy, s, W, H + 2 * smear)
            y0, y1 = y0 - smear, y1 - smear
            img = cv2.blur(tall, (1, smear | 1))[smear:smear + H]
        else:
            img, (x0, y0, x1, y1) = self.page.view(cx, cy, s, W, H)
        if self.lines:
            img = self._mark(img, t, cx, cy, s)
        if x0 > 0 or y0 > 0 or x1 < W or y1 < H:
            img = self._on_desk(img, x0, y0, x1, y1)
        elif not img.flags.writeable or not img.flags.c_contiguous:
            img = np.ascontiguousarray(img)
        x, y, colour, rest = self.strip
        h, w = colour.shape[:2]
        part = img[y:y + h, x:x + w]
        part[:] = np.clip(part * rest[:part.shape[0], :part.shape[1]] + colour[:part.shape[0], :part.shape[1]] + 0.5, 0, 255).astype(np.uint8)
        return img

    def _on_desk(self, img, x0, y0, x1, y1):
        """The sheet on the desk, with round corners and a soft shadow."""
        cv2, W, H = self.cv2, self.W, self.H
        r = 0.012 * W
        k = 8
        low = np.zeros((H // k + 1, W // k + 1), np.float32)
        a, b = (np.clip([x0, x1], -4 * r, W + 4 * r) / k), (np.clip([y0 + r * 0.6, y1 + r * 0.6], -4 * r, H + 4 * r) / k)
        cv2.fillPoly(low, [np.int32(np.float64([[a[0], b[0]], [a[1], b[0]], [a[1], b[1]], [a[0], b[1]]]) * 16)], 1.0, cv2.LINE_AA, 4)
        low = cv2.resize(cv2.GaussianBlur(low, (0, 0), max(1.0, 1.6 * r / k)), (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
        mask = np.zeros((H, W), np.uint8)
        cv2.fillPoly(mask, [_round(x0, y0, x1, y1, r, W, H)], 255, cv2.LINE_AA, 4)
        i0, i1 = (int(min(max(v, 0), H)) for v in (y0 + r + 1, y1 - r - 1))      # in between, the page itself is all there is
        j0, j1 = (int(min(max(v, 0), W)) for v in (x0 + r + 1, x1 - r - 1))
        out = img if img.flags.c_contiguous and img.flags.writeable else np.ascontiguousarray(img)
        for a, b, c, d in ((0, i0, 0, W), (max(i0, i1), H, 0, W), (i0, i1, 0, j0), (i0, i1, max(j0, j1), W)):
            if b > a and d > c:
                m = mask[a:b, c:d, None].astype(np.float32) / 255
                out[a:b, c:d] = out[a:b, c:d] * m + self.desk[a:b, c:d] * ((1 - 0.55 * low[a:b, c:d]) * (1 - m)) + 0.5
        return out

    def _mark(self, img, t, cx, cy, s):
        """The marker over the quoted words, line after line, and the shade on the rest."""
        cv2, W, H = self.cv2, self.W, self.H
        _, _, t2, t3 = self.way['t']
        t0 = t2 - 0.12
        if t <= t0:
            return img
        boxes = [((x - cx) * s + W / 2, (y - cy) * s + H / 2, w * s, h * s) for x, y, w, h in self.lines]
        shade = _ease((t - t0) / 0.6)
        k = 8                                                  # the shade is soft: worked out small
        low = np.zeros((H // k + 1, W // k + 1), np.float32)
        for x, y, w, h in boxes:
            g = 0.32 * h
            cv2.rectangle(low, (int((x - 1.4 * g) / k), int((y - g) / k)), (int((x + w + 1.4 * g) / k), int((y + h + g) / k)), 1.0, -1)
        low = cv2.GaussianBlur(low, (0, 0), max(1.2, 0.30 * boxes[0][3] / k))
        light = cv2.resize(1 - (1 - SHADE) * shade * (1 - low), (W, H), interpolation=cv2.INTER_LINEAR)
        out = cv2.multiply(img, cv2.merge([light] * 3), dtype=cv2.CV_8U)
        every = sum(b[2] for b in boxes)
        done = every * min(1.0, (t - t0) / max(1e-6, t3 - t0))
        for x, y, w, h in boxes:
            part = min(1.0, max(0.0, done / w))
            done -= w
            if part <= 0:
                break
            part = 1 - (1 - part) ** 2 if part < 1 else 1.0
            e = 0.14 * h
            xa, xb, ya, yb = x - 1.2 * e, x - 1.2 * e + (w + 2.4 * e) * part, y - 0.4 * e, y + h + 0.4 * e
            i0, i1, j0, j1 = max(0, int(ya) - 2), min(H, int(yb) + 3), max(0, int(xa) - 2), min(W, int(xb) + 3)
            if i1 <= i0 or j1 <= j0:
                continue
            mask = np.zeros((i1 - i0, j1 - j0), np.uint8)
            cv2.fillPoly(mask, [_round(xa - j0, ya - i0, xb - j0, yb - i0, min(1.6 * e, (xb - xa) / 2), j1 - j0, i1 - i0)], 255, cv2.LINE_AA, 4)
            m = mask[..., None].astype(np.float32) / 255
            under = out[i0:i1, j0:j1].astype(np.float32)
            col = np.float32(YELLOW) / 255
            lit = under + (255 - under) * col * 0.42 if self.dark else under * col
            out[i0:i1, j0:j1] = under * (1 - m) + lit * m + 0.5
        return out


def _round(x0, y0, x1, y1, r, W, H):
    """The corners of a box with round corners, for cv2.fillPoly with 4 bits after the point (far outside: cut)."""
    x0, x1 = max(x0, -3 * r - 8), min(x1, W + 3 * r + 8)
    y0, y1 = max(y0, -3 * r - 8), min(y1, H + 3 * r + 8)
    r = max(0.0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = []
    for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for d in range(0, 91, 10):
            g = math.radians(a + d)
            pts.append((cx + r * math.cos(g), cy + r * math.sin(g)))
    return np.round(np.float64(pts) * 16).astype(np.int32)


# ---------------------------------------------------------------- the clip

def make(rec, folder, W, H, fps, seconds, accent=None):
    """The clip of a capture -> its path (page-<8 letters>.mp4 in its folder; made once for the same page, size and length)."""
    from . import card
    folder = Path(folder)
    seconds = min(LONG, max(SHORT, float(seconds)))
    fps = Fraction(fps)
    if accent is None:
        from .colours import palette
        accent = palette(None, None)['accent']
    from .capture import strip_words
    sig = hashlib.md5(json.dumps([VERSION + (H > W), rec['sig'], rec.get('at'), strip_words(rec), W, H, str(fps), round(seconds, 2), list(accent)],
                                 ensure_ascii=False).encode()).hexdigest()[:8]
    out = folder / f'page-{sig}.mp4'
    if out.is_file():
        return out
    film = Film(rec, folder, W, H, fps, seconds, tuple(accent))
    tmp = folder / f'making-{sig}.mp4'
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r',
                            f'{fps.numerator}/{fps.denominator}', '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                            *card.x264_or_card('proof-page', H, 17, ('-pix_fmt', 'yuv420p')),
                            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart',
                            str(tmp)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for img in card.together(film.frame, range(film.frames)):
            enc.stdin.write(img.tobytes())
        enc.stdin.close()
    except (BrokenPipeError, OSError):
        pass
    with enc.stderr:
        err = enc.stderr.read().decode('utf-8', 'replace').strip()
    if enc.wait() != 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f'the page clip could not be written: {err[-300:]}')
    for old in folder.glob('page-????????.mp4'):
        old.unlink()
    tmp.replace(out)
    return out


def looks(clip, png, times, width=640):
    """A sheet with pictures of a clip at these seconds (to look at it without playing it)."""
    import cv2
    from .common import probe
    cap, tiles = cv2.VideoCapture(str(clip)), []
    fps = float(rate(probe(str(clip)).get('avg_frame_rate')))
    for t in times:
        cap.set(cv2.CAP_PROP_POS_FRAMES, round(t * fps))
        ok, img = cap.read()
        if ok:
            img = cv2.resize(img, (width, round(width * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA)
            cv2.putText(img, f'{t:.2f}', (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2, cv2.LINE_AA)
            tiles.append(img)
    cap.release()
    cols = 3
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[k:k + cols]) for k in range(0, len(tiles), cols)]
    cv2.imencode('.jpg', np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(str(png))
    return png
