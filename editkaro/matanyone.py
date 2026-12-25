"""EK-022 phase 2: the better outline model for the background blur, MatAnyone-E. Off unless settings.local.json says
"background_blur_model": "matanyone-e" and its three files are on this computer. NON-COMMERCIAL USE ONLY (the makers'
licence, S-Lab License 1.0): EditKaro neither ships nor downloads it. How to get the files: docs/usage.md, "blur".

It keeps a raised hand that today's model loses, and it doesn't take a dark bag behind you for a part of you. Today's
model (bgblur.py) stays: it finds the first outline this one starts from, and it takes over (one line says so) when the
files are missing, the card can't or has no room, the picture is not 16:9, or this model loses you.

This file is EditKaro's own: it only knows what goes into the three graphs and what comes out.

    begin   a picture and an outline of you in it   -> what the model makes of them           (once, at one good moment)
    look    a picture, the last look, the memory    -> your outline in it, and the next state (every look)
    keep    the last look                           -> one new page for the memory            (every KEEP_EVERY looks)

The memory has five pages. The first one is the good moment and is never written over, so a bad start would stay for the
whole video: `good_moment` looks for a picture whose outline holds none of the room. The other four are the latest ones.
"""
import os
import time
from pathlib import Path

import numpy as np

from . import card as hw
from .common import CACHE, load_json, save_json, settings

NAME = 'matanyone-e'                # settings "background_blur_model"
FOLDER = CACHE / 'models' / NAME
GRAPHS = ('begin', 'look', 'keep')
LICENCE = ('the outline model MatAnyone-E: (c) S-Lab, S-Lab License 1.0, for NON-COMMERCIAL use only '
           '(github.com/Shuyun-Wang/MatAnyone-E). You switched it on in settings.local.json')
KEEP_EVERY = 5                      # looks between two new pages of the memory
SETTLE = 10                         # the good moment is looked at this many times more, each time from its last outline
RECALL = 0.15                       # the share of the memory's coarse places that is compared with each picture
ROOM_MB = 1500                      # what it needs on the card (measured: 1.4 GB at 1280 x 720)
MOMENTS = 40                        # moments looked at for a good one, when the wall was learned earlier
START_VERSION = 1                   # of the way the good moment is found


class Stopped(RuntimeError):
    """The model can't go on: today's model does this stretch. lost: it lost him there (else the card stopped, and another
    run can do better)."""

    def __init__(self, why, lost=False):
        super().__init__(why)
        self.lost = lost


# ---------------------------------------------------------------- can it be used?

def chosen(cfg=None):
    return str((settings() if cfg is None else cfg).get('background_blur_model', '')).strip().lower() == NAME


def files_missing():
    return [f'{g}.onnx' for g in GRAPHS if not (FOLDER / f'{g}.onnx').is_file()]


def version():
    """Its name in what a copy was made with (other files = another model)."""
    f = FOLDER / 'look.onnx'
    return f'{NAME}-{f.stat().st_size}' if f.is_file() else NAME


def fits(w, h):
    """The graphs are made for one shape of picture: 16:9."""
    return abs(w / h - 16 / 9) < 0.01


def why_not(w=16, h=9, cfg=None):
    """'' when this model can do a recording of w x h here; else the reason in plain words. Loads nothing."""
    cfg = settings() if cfg is None else cfg
    gone = files_missing()
    if gone:
        return f'its files are not here ({", ".join(gone)} in {FOLDER})'
    if not fits(w, h):
        return f'it is made for 16:9 pictures, this recording is {w} x {h}'
    if os.name != 'nt' or os.environ.get('EDITKARO_CARD') == 'off' or cfg.get('background_blur_gpu', True) is False:
        return 'it needs the graphics card (on Windows)'
    return ''


def has_room(now=None):
    """Is there room for it on the card now? (Another make of card doesn't say: tried.)"""
    now = now or hw.state()
    return not now or now['total_mb'] - now['used_mb'] >= ROOM_MB


def say_licence():
    """The licence line, once on this computer."""
    said = FOLDER / 'licence-said.txt'
    if not said.exists():
        print(f'   {LICENCE}', flush=True)
        said.write_text(f"{LICENCE}\n{time.strftime('%Y-%m-%d')}\n", encoding='utf-8')


def open_model(cfg=None, quiet=False):
    """The model on the card, or None (one line says why). Only asked for when it is chosen."""
    reason = why_not(cfg=cfg)
    if not reason:
        part = hw.provider(quiet)
        now = hw.state()
        if part != 'DmlExecutionProvider':
            reason = 'the graphics card can not be used'
        elif not has_room(now):
            reason = (f"the graphics card has no room ({now['total_mb'] - now['used_mb']} MB free, it needs {ROOM_MB}): close "
                      'DaVinci Resolve and games, then start again for the better one')
        else:
            try:
                model = Model(part)
                say_licence()
                hw.used('outline-fine', True)
                return model
            except Exception as e:                      # a broken file, an old driver, no memory left
                reason = f'it could not be loaded ({type(e).__name__})'
    if not quiet:
        print(f'   ! the better outline model is not used: {reason}. Today\'s model does it', flush=True)
    return None


# ---------------------------------------------------------------- the model

class Model:
    """The graphs on the card, all three until the end of the run. Closing one while another model is open on the card (today's)
    ends the whole program at that model's next picture (DirectML 1.24.4, 25 Dec 2026): so nothing is closed alone, close() is
    for all of it, and today's model is opened again after it."""

    def __init__(self, part='DmlExecutionProvider', folder=None):
        self.part, self.folder = part, Path(folder or FOLDER)
        self.look, self.keep, self.begin = self.open('look'), self.open('keep'), self.open('begin')
        self.takes = {i.name: (tuple(i.shape), np.dtype(KINDS[i.type])) for s in (self.look, self.keep) for i in s.get_inputs()}
        self.size = self.takes['image'][0][2:]                                      # (height, width) of its pictures
        self.pages = {o.name: tuple(o.shape) for o in self.keep.get_outputs() if f'mem_{o.name}' in self.takes}

    def open(self, name):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.log_severity_level = 3
        so.enable_mem_pattern = False                   # DirectML's own requirements; and never a device number: the default
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL    # is the fast card, 0 can be the small one in the processor
        s = ort.InferenceSession(str(self.folder / f'{name}.onnx'), so, providers=[self.part, 'CPUExecutionProvider'])
        if self.part not in s.get_providers():
            raise RuntimeError('the card refused it')
        return s

    def close(self):
        self.look = self.keep = self.begin = None

    def ask(self, graph, have):
        """One graph with what it asks for out of `have` -> {output: array}."""
        out = [o.name for o in graph.get_outputs()]
        try:
            return dict(zip(out, graph.run(out, {i.name: have[i.name] for i in graph.get_inputs()})))
        except Exception as e:
            raise Stopped(f'the graphics card stopped in it ({type(e).__name__})') from e


KINDS = {'tensor(float)': np.float32, 'tensor(float16)': np.float16, 'tensor(uint8)': np.uint8, 'tensor(int32)': np.int32}
# what a look (or keep) leaves behind -> what the next one asks for
PASSED_ON = {'sensory_out': 'sensory', 'uncert_next': 'last_uncert', 'msk_value': 'last_msk_value', 'mask16': 'last_mask16',
             'mask_lv2': 'last_mask_lv2', 'msk_value_lv2': 'last_msk_value_lv2', 'obj_mem_out': 'obj_mem', 'obj_values': 'obj_values'}
FOR_KEEP = ('msk_value', 'mask16', 'key', 'shrink_root')            # ... and what `keep` reads of the last look


class Finder:
    """You in the pictures of one recording: Finder(model, picture, outline) learns the good moment; then, for every stretch,
    rewind() and a call per picture: rgb -> your outline (0-255, the picture's size). watch (bgblur.Watch): sees what this model
    misses, a hand that comes in from the side; it is shown to the model once, and followed from there."""
    warm = 1                        # (the first picture of a stretch needs no repeating: the memory knows him)

    def __init__(self, model, rgb, mask, watch=None):
        self.m, self.watch, self.shown = model, watch, 0
        self.have = {name: np.zeros(shape, kind) for name, (shape, kind) in model.takes.items()}
        self.forget()
        self.learn(rgb, mask)
        self.have['first'][:] = 1
        for _ in range(SETTLE + 1):
            out = self.see()
            self.forget()
            self.remember(out)
        self.have['first'][:] = 0
        self.start = ({k: v.copy() for k, v in self.have.items()}, self.learned)
        self.looks = 0

    def learn(self, rgb, mask):
        """This is you in this picture: a new page of the memory."""
        self.have['image'] = self.small(rgb)
        kind = KINDS[next(i.type for i in self.m.begin.get_inputs() if i.name == 'mask')]
        got = self.m.ask(self.m.begin, {'image': self.have['image'],
                                        'mask': (self.fit(mask).astype(np.float32) / 255)[None, None].astype(kind)})
        self.pass_on(got)
        self.remember(got)

    def fit(self, pic):
        import cv2
        h, w = self.m.size
        return pic if pic.shape[:2] == (h, w) else cv2.resize(pic, (w, h), interpolation=cv2.INTER_AREA)

    def small(self, rgb):
        return np.ascontiguousarray(self.fit(rgb).transpose(2, 0, 1)[None])

    def forget(self):
        """An empty memory. A place nobody wrote yet carries a 1 in the last channel of its features."""
        self.learned = 0
        self.have['obj_mem'][:] = 0
        for name, shape in self.m.pages.items():
            table = self.have[f'mem_{name}']
            table[:] = 0
            if name.startswith('feat'):
                table[(slice(None), -1) if self.by_row(name) else (-1, slice(None))] = 1

    def by_row(self, name):
        """Is a table one row a place (else one column a place)? The side that is longer in the memory than in a page."""
        return self.have[f'mem_{name}'].shape[0] != self.m.pages[name][0]

    def pass_on(self, out):
        for a, b in PASSED_ON.items():
            if a in out:
                self.have[b] = out[a]

    def see(self):
        out = self.m.ask(self.m.look, self.have)
        self.pass_on(out)
        return out

    def remember(self, out):
        """The last look as a page of the memory: the first page once, then the other four in turn."""
        got = self.m.ask(self.m.keep, {**self.have, **{k: out[k] for k in FOR_KEEP}})
        self.pass_on(got)
        for name in self.m.pages:
            table, new = self.have[f'mem_{name}'], got[name]
            if not self.by_row(name):
                table, new = table.T, new.T
            n = len(new)
            room = len(table) // n                      # (pages in the memory)
            page = self.learned if self.learned < room else 1 + (self.learned - 1) % (room - 1)
            table[page * n:(page + 1) * n] = new
            if name == 'feat_lv2':                      # the coarse places compared with a picture: all of one page, then a share
                full = min(self.learned + 1, room)
                self.have['mem_keep'][:] = n if full == 1 else max(1, round(full * n * RECALL))
        self.learned += 1

    def rewind(self):
        """Back to the good moment: the beginning of a stretch."""
        have, self.learned = self.start
        self.have = {k: (v.copy() if k.startswith('mem_') else v) for k, v in have.items()}
        self.looks = 0
        if self.watch is not None:
            self.watch.rewind()
        return self

    def __call__(self, rgb):
        import cv2
        h, w = rgb.shape[:2]

        def as_big(a):
            return a if a.shape == (h, w) else cv2.resize(a, (w, h), interpolation=cv2.INTER_CUBIC)
        self.have['image'] = self.small(rgb)
        out = self.see()
        a = as_big(out['outline'][0, 0])
        missed = self.watch(rgb, a) if self.watch is not None else None
        if missed is not None:                          # (your outline with what it left out)
            self.learn(rgb, cv2.max(a, missed))
            out = self.see()
            a = cv2.max(as_big(out['outline'][0, 0]), missed)
            self.shown += 1
        self.looks += 1
        if self.looks % KEEP_EVERY == 0:
            self.remember(out)
        return a


# ---------------------------------------------------------------- the good moment

def moment_score(small, alpha, plate):
    """How bad a picture is to start from (0 = perfect): the room in your outline (by the learned wall), the pixels the model
    is unsure about, loose pieces, you at the sides or the top. small, alpha (0-255): half size."""
    import cv2
    from . import bgblur
    you = alpha > 127
    size = max(1, int(you.sum()))
    room = 0
    if plate is not None:
        wall = bgblur.wall_match(small, alpha, plate) > 230
        room = int(cv2.morphologyEx((you & wall).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).sum())
    unsure = int(((alpha > 25) & (alpha < 230)).sum())
    _, _, st, _ = cv2.connectedComponentsWithStats(you.astype(np.uint8))
    loose = max(0, int((st[1:, 4] > 125).sum()) - 1)
    return room / size + 0.5 * unsure / size + 0.01 * loose + 0.1 * float(you[0].mean() + you[:, 0].mean() + you[:, -1].mean())


def good_moment(sess, src, spans, W, H, plate, seen=None):
    """One picture of the recording to start from -> (its second, the picture, your outline in it: 0 or 255), or None when
    he is nowhere. seen: [(second, half-size picture, half-size outline)] when the wall was just learned from them."""
    import cv2
    from . import bgblur
    if not seen:
        seen = list(bgblur.looked_at(sess, src, spans, MOMENTS, W, H))
    ranked = sorted((moment_score(small, alpha, plate), t) for t, small, alpha in seen)
    for _, t in ranked[:3]:
        m, rgb, alpha = bgblur.Matte(sess), None, None
        for rgb in bgblur.pictures_near(src, t, W, H):
            alpha = m(rgb)
        if alpha is None or not bgblur.has_person(alpha):
            continue
        mask = ((bgblur.shape(alpha, rgb, plate) > 0.5) * 255).astype(np.uint8)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (10, 10))                 # (small holes in him closed)
        return t, rgb, cv2.erode(cv2.dilate(mask, k), k)
    return None


def start(pdir, model, sess, src, spans, W, H, plate, seen=None, quiet=False):
    """The Finder of a recording, from its good moment (kept in blur/start-<name>.npz for the next run); None when there is no
    picture of him to start from."""
    f = Path(pdir) / 'blur' / f'start-{Path(src).stem}.npz'
    st = os.stat(src)
    key = np.array([st.st_size, int(st.st_mtime), START_VERSION, W, H], np.int64)
    got = None
    if f.exists():
        try:
            z = np.load(f)
            got = (float(z['t']), z['rgb'], z['mask']) if np.array_equal(z['key'], key) else None
        except (OSError, ValueError, KeyError):
            pass
    if got is None:
        got = good_moment(sess, src, spans, W, H, plate, seen)
        if got is None:
            return None
        f.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(f, key=key, t=got[0], rgb=got[1], mask=got[2])
        if not quiet:
            from .common import fmt_ts
            print(f'   the better model starts from {Path(src).name} at {fmt_ts(got[0])}', flush=True)
    from .bgblur import Watch
    return Finder(model, got[1], got[2], Watch(sess, plate))
