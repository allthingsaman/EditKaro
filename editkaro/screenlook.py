"""EK-029: what happens on a screen recording: when something moves there and where, which corner is free, and what nobody should
read (an e-mail address, a key, a phone number, a message that pops up).

`pair` runs it once over the whole second recording and keeps it in alongside/screen.npz and alongside/private.json; `twoviews`
decides with it. Five small pictures a second, each compared with the one before in 48 x 27 blocks: no model for that part. The
words are read with the text reader the proof cards use, only where a page changed.

What is found private is blurred in the edit by itself, and shown to him: "leave E2 visible" takes it off again (never the other way
round: a key seen for one second is seen for good). The text itself is never written down whole, only its first letters.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

import numpy as np

from .common import load_json, save_json

LOOK_V = 2
FPS = 5
SW, SH = 480, 270
BLOCK = 10
COLS, ROWS = SW // BLOCK, SH // BLOCK        # 48 x 27
CELLS = COLS * ROWS
PIXEL = 16                      # a picture point changed by at least this much (0-255) ...
PER_BLOCK = 4                   # ... and at least this many of a block's 100: the block changed (the mouse is 6 to 8 wide)
CARET = 2                       # up to this many blocks blinking in one place: the text cursor, nothing happens
BIG = 0.08                      # this share of the blocks at once: another page, a window that opened, a scroll
EDGE = 22                       # a step in brightness that counts as something drawn there
KEY_BLOCKS = 5                  # the screen differs from the last one read by at least this many blocks: read again
KEY_GAP_S = 1.0
KEY_MAX_S = 4.0
MOST_KEYS = 400
TOAST_S = (1.0, 14.0)           # a message that pops up stays about this long
BEFORE_S = 0.4                  # a blur starts this much earlier and ends this much later than the text was there


# ---------------------------------------------------------------- the small pictures

def key_of(src):
    st = Path(src['path']).stat()
    return hashlib.md5(f"{LOOK_V}|{src['path']}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()


def pictures(path):
    """FPS small grey pictures a second of the whole recording."""
    from . import card
    read, vf = card.sampled('screen', path, FPS, SW, SH)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', *read, '-i', str(path), '-map', '0:v:0', '-an', '-vf', vf + ',format=gray',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=subprocess.PIPE)
    size = SW * SH
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield np.frombuffer(buf, np.uint8).reshape(SH, SW).astype(np.int16)
    p.stdout.close()
    p.wait()


def blocks(a, b):
    """Which blocks differ between two small pictures (ROWS x COLS, True / False)."""
    d = np.abs(a - b) > PIXEL
    return d.reshape(ROWS, BLOCK, COLS, BLOCK).sum(axis=(1, 3)) >= PER_BLOCK


def drawn(a):
    """How full each block is with edges (letters, lines, pictures), 0 to 100."""
    d = np.zeros(a.shape, bool)
    d[:, 1:] |= np.abs(np.diff(a, axis=1)) > EDGE
    d[1:] |= np.abs(np.diff(a, axis=0)) > EDGE
    return d.reshape(ROWS, BLOCK, COLS, BLOCK).sum(axis=(1, 3)).astype(np.uint8)


def look(frames):
    """The whole recording's small pictures -> {'ch': [n, ROWS, COLS] what changed since the picture before, 'ink': one `drawn` every
    two seconds, 'keys': the pictures worth reading}."""
    ch, ink, keys = [], [], []
    prev = read = None
    calm = 0
    for k, a in enumerate(frames):
        c = blocks(a, prev) if prev is not None else np.zeros((ROWS, COLS), bool)
        ch.append(c)
        if k % (2 * FPS) == 0:
            ink.append(drawn(a))
        calm = calm + 1 if c.sum() <= 3 else 0
        since = (k - keys[-1]) / FPS if keys else 99.0
        if read is None or (since >= KEY_GAP_S and (calm >= 2 or since >= KEY_MAX_S) and blocks(a, read).sum() >= KEY_BLOCKS):
            keys.append(k)
            read = a
        prev = a
    return {'ch': np.array(ch, bool).reshape(-1, ROWS, COLS), 'ink': np.array(ink, np.uint8).reshape(-1, ROWS, COLS), 'keys': keys}


class Screen:
    """What `look` found, asked by the second (of the second recording)."""

    def __init__(self, got, fps=FPS):
        self.ch, self.ink, self.keys, self.fps = got['ch'], got['ink'], [int(k) for k in got['keys']], fps
        self.n = len(self.ch)
        self.size = self.ch.reshape(self.n, -1).sum(axis=1) if self.n else np.zeros(0, int)
        self.act = self._active()

    def without(self, spots):
        """The same screen as if nothing happened in these places then: [(from, to, box)] (a message that pops up is not his work)."""
        ch = self.ch.copy()
        for a, b, box in spots:
            i, j = self.span(a, b)
            ch[i:j, region(box)] = False
        return Screen({'ch': ch, 'ink': self.ink, 'keys': self.keys}, self.fps)

    def _active(self):
        """Something really happens in this picture: not only the text cursor blinking where it blinked before."""
        act = self.size > 0
        recent = np.zeros((ROWS, COLS), np.int32)       # when each block changed last (picture number)
        recent[:] = -10 ** 6
        for k in np.flatnonzero(act):
            c = self.ch[k]
            if self.size[k] <= CARET and bool((k - recent[c] <= 3 * self.fps).all()):
                act[k] = False
            recent[c] = k
        return act

    def span(self, a, b):
        i = int(np.clip(np.floor(a * self.fps), 0, self.n))
        return i, int(np.clip(np.ceil(b * self.fps), i, self.n))

    def share(self, a, b):
        """How much of a-b something happens: 0 to 1 (a movement counts for the half second around it)."""
        i, j = self.span(a, b)
        if j <= i:
            return 0.0
        x = np.convolve(self.act[max(0, i - 2):j + 2].astype(int), np.ones(5, int), 'same') > 0
        return float(x[i - max(0, i - 2):][:j - i].mean())

    def first(self, a, b):
        """The second something first happens in a-b, or None."""
        i, j = self.span(a, b)
        k = np.flatnonzero(self.act[i:j])
        return (i + int(k[0])) / self.fps if len(k) else None

    def big(self, a, b):
        """[second]: another page, a window that opened, a scroll."""
        i, j = self.span(a, b)
        return [(i + int(k)) / self.fps for k in np.flatnonzero(self.size[i:j] >= BIG * CELLS)]

    def where(self, a, b, big=False):
        """The box (shares: x0, y0, x1, y1) of what happens in a-b without the page changes, or None."""
        i, j = self.span(a, b)
        ok = [k for k in range(i, j) if self.act[k] and (big or self.size[k] < BIG * CELLS)]
        if not ok:
            return None
        ys, xs = np.nonzero(self.ch[ok].any(axis=0))
        return xs.min() / COLS, ys.min() / ROWS, (xs.max() + 1) / COLS, (ys.max() + 1) / ROWS

    def busy(self, rect, a, b):
        """How much a part of the screen is needed in a-b: what moves there counts most, what is written there less."""
        x0, y0, x1, y1 = rect
        r = (slice(int(y0 * ROWS), max(int(y0 * ROWS) + 1, int(np.ceil(y1 * ROWS)))),
             slice(int(x0 * COLS), max(int(x0 * COLS) + 1, int(np.ceil(x1 * COLS)))))
        i, j = self.span(a, b)
        if j <= i:
            return 0.0
        moving = [k for k in range(i, j) if self.act[k] and self.size[k] < BIG * CELLS and self.ch[k][r].any()]
        moves = min(1.0, len(moving) / max(1.0, 0.1 * (j - i)))         # a tenth of the time there: fully needed
        ink = self.ink[int(a // 2):int(b // 2) + 1]
        written = float(np.minimum(1.0, ink[:, r[0], r[1]] / 18.0).mean()) if len(ink) else 0.0
        return moves + written

    def written(self, a, b):
        """How full each block is with letters and lines at any time in a-b (ROWS x COLS, 0 to 100)."""
        ink = self.ink[int(a // 2):int(b // 2) + 1]
        return ink.max(axis=0) if len(ink) else np.zeros((ROWS, COLS), np.uint8)


# ---------------------------------------------------------------- what nobody should read

EMAIL = re.compile(r'[\w.+-]{2,}\s?@\s?[A-Za-z0-9-]+\s?\.\s?[A-Za-z][\w.-]*')
PHONE = re.compile(r'(?<![\w.])(?:\+\s?\d{1,3}[\s-]?)?(?:[6-9]\d{4}[\s-]?\d{5}|\(?\d{3}\)?[\s-]\d{3}[\s-]\d{4})(?!\w)')
CARD = re.compile(r'(?<!\d)(?:\d{4}[\s-]){3}\d{4}(?!\d)')
KEY = re.compile(r'(?<![\w/])(?:sk|pk|rk|ghp|gho|xox[bap]|hf|AKIA|AIza|eyJ)[-_A-Za-z0-9]{10,}')
MIXED = re.compile(r'(?<![\w/.@-])[A-Za-z0-9_-]{20,}(?![\w/.@])')
CODE = re.compile(r'\b(?:otp|one[\s-]?time|verification|security code|login code|code is)\b', re.I)
LABEL = re.compile(r'\b(?:api[\s_-]?key|secret|access[\s_-]?token|token|password|passcode|pin|cvv|account (?:no|number)|card (?:no|number)|'
                   r'aadhaa?r|pan (?:no|number|card)|upi(?: id)?)\b', re.I)
KINDS = {'email': 'an e-mail address', 'phone': 'a phone number', 'card': 'a card number', 'key': 'a key or token', 'code': 'a one-time code',
         'field': 'a private field', 'message': 'a message that pops up', 'hand': 'a place you named'}


def masked(text, kind):
    """The text as it may be written down: enough to find it, not enough to use it."""
    t = re.sub(r'\s+', '', text)
    if kind == 'email':
        return t[:2] + '...@' + t.split('@')[-1]
    return '' if kind == 'code' else t[:3] + '...' if kind == 'key' else '...' + t[-2:]


def private(lines):
    """[(kind, the text with its middle left out, box)] among the lines read on one picture: [(text, (x0, y0, x1, y1))]."""
    out = []

    def add(kind, text, box, a=0, b=None):
        x0, y0, x1, y1 = box                            # (a long line: only the part that is private)
        n, b = max(1, len(text)), len(text) if b is None else b
        pad, up = 1.5 * (x1 - x0) / n, 0.2 * (y1 - y0)
        got = (max(0.0, x0 + (x1 - x0) * a / n - pad), max(0.0, y0 - up), min(1.0, x0 + (x1 - x0) * b / n + pad), min(1.0, y1 + up))
        out.append((kind, masked(text[a:b], kind), tuple(round(v, 4) for v in got)))
    for text, box in lines:
        found = False
        for kind, rx in (('email', EMAIL), ('card', CARD), ('phone', PHONE), ('key', KEY)):
            for m in rx.finditer(text):
                add(kind, text, box, *m.span())
                found = True
        if not found:
            for m in MIXED.finditer(text):              # a long run of letters and numbers that is no word
                s = m.group()
                if sum(c.isdigit() for c in s) >= 4 and sum(c.isalpha() for c in s) >= 4:
                    add('key', text, box, *m.span())
                    found = True
        if not found and CODE.search(text) and re.search(r'\d{3}[\s-]?\d{1,5}', text):
            add('code', text, box)
            found = True
        lab = LABEL.search(text)
        if found or not lab:
            continue
        rest = text[lab.end():].strip(' :=-')
        if value(rest):
            add('field', text, box, text.index(rest), len(text))
            continue
        x0, y0, x1, y1 = box
        near = [(t2, b2) for t2, b2 in lines if b2 is not box and (                              # on its right, or right below
                (abs((b2[1] + b2[3]) - (y0 + y1)) < (y1 - y0) and b2[0] > x1 - 0.01)
                or (y1 - 0.01 < b2[1] < y1 + 2.5 * (y1 - y0) and abs(b2[0] - x0) < 0.04))]
        near.sort(key=lambda r: (abs((r[1][1] + r[1][3]) - (y0 + y1)) > (y1 - y0), r[1][0]))
        if near and value(near[0][0]):
            add('field', near[0][0], near[0][1])
    return [r for r in out if r[0] != 'field' or not any(o[0] != 'field' and over(o[2], r[2]) > 0.6 for o in out)]     # (said once)


def value(text):
    """Something typed in, not a button ("Change") and not only dots."""
    t = text.strip()
    return len(t) >= 4 and ' ' not in t.strip() and bool(re.search(r'\d', t)) and not re.fullmatch(r'[•.*●·\s]+', t)


def read_big(img, reader=None):
    """Every line of text on a picture of a screen, read in parts so that small letters stay large enough."""
    if reader is None:
        from .vision import read_lines as reader
    H, W = img.shape[:2]
    nx, ny = min(3, max(1, int(np.ceil(W / 1100)))), min(3, max(1, int(np.ceil(H / 620))))
    out = []
    for i in range(ny):
        for j in range(nx):
            x0, x1 = max(0, int(W * (j / nx - 0.05))), min(W, int(W * ((j + 1) / nx + 0.05)))
            y0, y1 = max(0, int(H * (i / ny - 0.05))), min(H, int(H * ((i + 1) / ny + 0.05)))
            for text, (a, b, c, d) in reader(img[y0:y1, x0:x1]):
                box = ((x0 + a * (x1 - x0)) / W, (y0 + b * (y1 - y0)) / H, (x0 + c * (x1 - x0)) / W, (y0 + d * (y1 - y0)) / H)
                twin = next((k for k, (_, o) in enumerate(out) if over(box, o) > 0.4), None)     # (read twice, where two parts meet)
                if twin is None:
                    out.append((text, box))
                elif len(text) > len(out[twin][0]):
                    out[twin] = (text, box)
    return out


def over(a, b):
    """How much the smaller of two boxes lies in the other one, 0 to 1."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max(1e-9, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))


def region(box):
    m = np.zeros((ROWS, COLS), bool)
    m[int(box[1] * ROWS):max(int(box[1] * ROWS) + 1, int(np.ceil(box[3] * ROWS))),
      int(box[0] * COLS):max(int(box[0] * COLS) + 1, int(np.ceil(box[2] * COLS)))] = True
    return m


def stays(scr, box, k):
    """(from, to) in seconds: how long what is in this box at picture k stands there: until half of it changes at once."""
    m = region(box)
    many = scr.ch[:, m].sum(axis=1) >= max(1.0, 0.5 * m.sum())
    if m.sum() <= 3:                                    # (so small that the mouse passing by is half of it: only with a new page)
        many &= scr.size >= 12
    before, after = np.flatnonzero(many[:k + 1]), np.flatnonzero(many[k + 1:])
    return (float(before[-1]) / scr.fps if len(before) else 0.0,
            float(k + 1 + after[0]) / scr.fps if len(after) else scr.n / scr.fps)


def messages(scr):
    """[(from, to, box)]: something that pops up near an edge on the right and goes again: a message from a program."""
    out, k = [], 1
    while k < scr.n - scr.fps:
        got = _patch(scr, k)
        if not got:
            k += 1
            continue
        m = region(got)
        for j in range(k + int(TOAST_S[0] * scr.fps), min(scr.n, k + int(TOAST_S[1] * scr.fps))):
            inside = scr.ch[j][m].mean()
            if inside > 0.12:
                back = _patch(scr, j)
                if back and over(got, back) > 0.7 and 0.5 < _area(got) / _area(back) < 2.0:
                    out.append((k / scr.fps, (j + 3) / scr.fps, got))
                    k = j + 3
                break
        k += 1
    return out


def _area(b):
    return (b[2] - b[0]) * (b[3] - b[1])


def _patch(scr, k):
    """The box of what changes in the half second from picture k, when it is one patch the size and place of a message."""
    if not scr.size[k] or scr.size[k - 1] > 6:
        return None
    c = scr.ch[k:k + 3].any(axis=0)
    ys, xs = np.nonzero(c)
    b = (xs.min() / COLS, ys.min() / ROWS, (xs.max() + 1) / COLS, (ys.max() + 1) / ROWS)
    fill = c.sum() / max(1, (xs.max() + 1 - xs.min()) * (ys.max() + 1 - ys.min()))
    ok = 0.10 <= b[2] - b[0] <= 0.42 and 0.045 <= b[3] - b[1] <= 0.35 and b[2] > 0.88 and (b[1] < 0.2 or b[3] > 0.8) and fill > 0.3
    return b if ok else None


def find(scr, grab, reader=None, quiet=True):
    """[{'id', 'kind', 'text' (masked), 'spots': [[from, to, box]]}] in the second recording's seconds. grab(t) -> the picture there."""
    keys = scr.keys if len(scr.keys) <= MOST_KEYS else [scr.keys[int(i)] for i in np.linspace(0, len(scr.keys) - 1, MOST_KEYS)]
    items = []
    for n, k in enumerate(keys):
        if not quiet and n and n % 40 == 0:
            print(f'   reading the screen: {n}/{len(keys)}', flush=True)
        img = grab(k / scr.fps)
        if img is None:
            continue
        for kind, text, box in private(read_big(img, reader)):
            a, b = stays(scr, box, k)
            same = next((it for it in items if it['kind'] == kind and it['text'] == text), None)
            if not same:
                same = {'kind': kind, 'text': text, 'spots': []}
                items.append(same)
            last = next((s for s in same['spots'] if over(s[2], box) > 0.6 and a <= s[1] + 0.5 and b >= s[0] - 0.5), None)
            if last:
                last[0], last[1] = min(last[0], a), max(last[1], b)
                last[2] = tuple(round(f(p, q), 4) for f, p, q in zip((min, min, max, max), last[2], box))
            else:
                same['spots'].append([a, b, box])
    for it in items:                                    # it moved (a scroll): both places and the way between, while it moves
        it['spots'].sort(key=lambda s: s[0])
        for p, q in zip(list(it['spots']), it['spots'][1:]):
            if 0 <= q[0] - p[1] <= 3.0:
                it['spots'].append([p[1], q[0], tuple(round(f(x, y), 4) for f, x, y in zip((min, min, max, max), p[2], q[2]))])
        it['spots'].sort(key=lambda s: s[0])
    for a, b, box in messages(scr):
        items.append({'kind': 'message', 'text': '', 'spots': [[a, b, tuple(round(v, 4) for v in box)]]})
    for m in [it for it in items if it['kind'] == 'message']:           # what stands in a message is one thing with it
        a, b, box = m['spots'][0]
        inside = [it for it in items if it is not m and all(a - 1 <= s[0] and s[1] <= b + 1 and over(s[2], box) > 0.8 for s in it['spots'])]
        if inside:
            m['text'] = 'with ' + ' and '.join(dict.fromkeys(KINDS[it['kind']] for it in inside))
            items = [it for it in items if not any(it is x for x in inside)]
    items.sort(key=lambda it: it['spots'][0][0])
    for n, it in enumerate(items, 1):
        it['id'] = f'E{n}'
        it['spots'] = [[round(max(0.0, a - BEFORE_S), 2), round(b + BEFORE_S, 2), list(box)] for a, b, box in it['spots']]
    return items


# ---------------------------------------------------------------- kept in the project

def picture(path, t):
    """The picture of a recording at second t (BGR), or None."""
    from .common import open_video
    import cv2
    cap = open_video(path)
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
    ok, img = cap.read()
    cap.release()
    return img if ok else None


def run(pdir, seconds, quiet=False):
    """Looks at the screen recording once (kept until the file changes). -> Screen. seconds: its file, or its files one after another
    (EK-036): each is looked at once (screen-1.npz, private-1.json ...), and kept together as one screen, counted through
    (alongside.zeros), with one private list."""
    d = Path(pdir) / 'alongside'
    d.mkdir(parents=True, exist_ok=True)
    seconds = [seconds] if isinstance(seconds, dict) else list(seconds)
    if len(seconds) == 1:
        return _look_at(d, seconds[0], '', quiet)
    from .alongside import zeros
    at, keys = zeros(seconds), [key_of(s) for s in seconds]
    key = hashlib.md5('|'.join(f'{k} {z}' for k, z in zip(keys, at)).encode()).hexdigest()
    if (d / 'screen.npz').exists() and (load_json(d / 'private.json', {}) or {}).get('key') == key:
        return load(pdir)
    scrs = [_look_at(d, s, f'-{n}', quiet) for n, s in enumerate(seconds, 1)]
    scr = one_after_another(scrs, at)
    _keep(d / 'screen.npz', scr)
    lists = [(load_json(d / f'private-{n}.json', {}) or {}).get('items') or [] for n in range(1, len(seconds) + 1)]
    save_json(d / 'private.json', {'key': key, 'items': one_list(lists, at)})
    return scr


def one_after_another(scrs, at):
    """Several screens as one: each starts at its second `at` (whole pairs of seconds)."""
    n = int(round(at[-1] * FPS)) + scrs[-1].n
    ch, ink = np.zeros((n, ROWS, COLS), bool), np.zeros(((n + 2 * FPS - 1) // (2 * FPS), ROWS, COLS), np.uint8)
    keys = []
    for scr, z in zip(scrs, at):
        i, j = int(round(z * FPS)), int(round(z / 2))
        ch[i:i + scr.n] = scr.ch[:n - i]
        ink[j:j + len(scr.ink)] = scr.ink[:len(ink) - j]
        keys += [k + i for k in scr.keys]
    return Screen({'ch': ch, 'ink': ink, 'keys': keys})


def one_list(lists, at):
    """The private things of several files as one list with running numbers; the same address in two files is one thing."""
    out = []
    for items, z in zip(lists, at):
        for it in items:
            spots = [[round(a + z, 2), round(b + z, 2), list(box)] for a, b, box in it['spots']]
            same = next((o for o in out if it['text'] and it['kind'] != 'message' and (o['kind'], o['text']) == (it['kind'], it['text'])), None)
            if same:
                same['spots'] += spots
            else:
                out.append({'kind': it['kind'], 'text': it['text'], 'spots': spots})
    out.sort(key=lambda it: it['spots'][0][0])
    return [{**it, 'id': f'E{n}'} for n, it in enumerate(out, 1)]


def _keep(f, scr):
    np.savez_compressed(str(f), ch=np.packbits(scr.ch, axis=None), n=len(scr.ch), ink=scr.ink, keys=np.array(scr.keys, int))


def _look_at(d, second, no, quiet):
    """One file, looked at once (no: '' or its number)."""
    key, f = key_of(second), d / f'screen{no}.npz'
    if f.exists() and (load_json(d / f'private{no}.json', {}) or {}).get('key') == key:
        return _read(f)
    if not quiet:
        print(f"-> looking at your screen recording{' ' + second['name'] if no else ''} ({int(second['duration'] // 60)}:{int(second['duration'] % 60):02d}): where something "
              'happens, and what nobody should read ...', flush=True)
    scr = Screen(look(pictures(second['path'])))
    _keep(f, scr)
    items = find(scr, lambda t: picture(second['path'], t + 0.05), quiet=quiet)
    save_json(d / f'private{no}.json', {'key': key, 'items': items})
    return scr


def load(pdir):
    """The Screen kept in the project, or None."""
    f = Path(pdir) / 'alongside' / 'screen.npz'
    return _read(f) if f.exists() else None


def _read(f):
    with np.load(str(f)) as z:
        n = int(z['n'])
        ch = np.unpackbits(z['ch'], count=n * CELLS).astype(bool).reshape(n, ROWS, COLS)
        return Screen({'ch': ch, 'ink': z['ink'], 'keys': z['keys'].tolist()})


def items(pdir):
    return (load_json(Path(pdir) / 'alongside' / 'private.json', {}) or {}).get('items') or []
