"""EK-035: what you changed about who is on screen, from your finished edit in DaVinci Resolve (`learn` calls this).

  a gaming video        your face large: taken out, longer, shorter, another way, or one you made large yourself
  two recordings        which of the two is seen, for how long, and where the small picture sits

`learn` compares clips. This compares what a viewer sees: at every frame the highest clip that is switched on (its track too) and not
see-through, and how it sits there (full, half, small in a corner), from the size, the place and the crop in the Inspector. Both
timelines are read by the moment of your recording, so a cut you made in between, or a moment that plays twice (the opening), changes
nothing. EditKaro's own reason for each picture stands beside every change ("a smile", "Ram talks"); the rules come from `viewrules`.

Resolve's scripts can't read a picture that moves inside a clip (keyframes; looked at again on 26 Dec 2026, version 21.2.1), nor look into
a compound clip: that is said as "something else is on the screen", and nothing is learned from it. A place EditKaro had blurred and that can be
read in your timeline is told as a warning, never as a wish.

settings "learn_views": false = as before EK-035 (which picture is seen is not compared).
"""
import re
from pathlib import Path

from . import viewrules
from .common import load_json, settings

LEAST_S = 0.5                     # a difference shorter than this is no change of view
LONGER_S = 0.4                    # his face large for at least this much longer or shorter
MOVED_S = 0.5                     # ... or this much earlier or later
WHOLE = 0.85                      # a picture on this share of the frame is a full one
SIZE = 0.15                       # the small picture is this much larger or smaller
LARGE, LARGE_H, SEEN = 1.3, 0.25, 0.6     # his webcam this much larger, at least this high, this much of it seen: his face large, by his own hand
LONG_S = 20.0                     # ... for longer than this it is another layout, not a reaction
CUT_OUT = 0.7                     # this much of a moment cut out of the video: its picture went with it, he didn't choose that
SHORT_VIEW_S = 6.0                # a view shorter than this that he made longer: he wants them to stay
NEAR_S = 1.0                      # a reaction this close to what he made large is its reason
SHOWN = 20                        # changes listed in learn.txt (all in changes.json)
FILE = re.compile(r'[\\/]views[\\/]([A-Z]\d+)(?:-(glide|jump|creep|behind)\.mp4$|[\\/]frames-)', re.I)
NESTED = re.compile(r'compound|multicam|fusion clip', re.I)
SEE_THROUGH = ('text', 'logo', 'effect', 'graphic', 'card')        # what EditKaro lays over a picture without hiding it


def on(timeline, cfg=None):
    """Is there anything here to compare: his face in a gaming video, or two recordings?"""
    cfg = settings() if cfg is None else cfg
    from .alongside import on as two
    return cfg.get('learn_views', True) is not False and bool(two(timeline) or (timeline.get('gaming') or {}).get('webcam'))


def _num(v, d=0.0):
    from .learn import num
    x = num(v)
    return d if x is None else x


def opaque(it):
    return it['enabled'] and _num(it['props'].get('Opacity'), 100.0) > 50


def level(it):
    return int(it['track'][1:])


def clock(t):
    t = int(round(max(0.0, t)))
    return f'{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}' if t >= 3600 else f'{t // 60}:{t % 60:02d}'


def secs(s):
    n = f'{s:.1f}'.rstrip('0').rstrip('.')
    return f'{n} second{"" if n == "1" else "s"}'


# ---------------------------------------------------------------- which picture a clip is

class Files:
    """What every file of the two timelines is: the first recording, the second one, or his large face; and the moment of the first
    recording it shows (the time of words.json)."""

    def __init__(self, timeline, plan, rec):
        from .alongside import on as two
        from .export import lanes, v1_pieces
        from .learn import Recording, norm
        from .timeline import with_cold_open
        self.norm, self.rec, self.tog, self.W, self.H = norm, rec, two(timeline), int(timeline['width']), int(timeline['height'])
        media = timeline['media']
        beside = {k: {**m, 'kind': 'raw'} for k, m in media.items() if m.get('kind') == 'beside'} if self.tog else {}
        self.other = Recording({'fps': timeline['fps'], 'media': beside}, None) if beside else None
        self.pairs = self._pairs(timeline, media) if beside else {}
        self.copies, self.faces, self.through = {}, {}, set()                # a drawn or black-and-white copy: (who, its second at `start`, start, frame-sized)
        clips = {(int(c['track']), int(c['record'])): c for c in plan.get('clips') or [] if c.get('track_kind') == 'video'}
        shown = with_cold_open(timeline)
        for tr, n, _ in lanes(shown, 'video'):
            for it in v1_pieces(shown) if tr == 'V1' else shown['tracks'].get(tr) or []:
                c = clips.get((n, int(it['rec_f'])))
                if not c or it.get('hold') or it.get('outro') or it.get('cold_open_break'):
                    continue
                path, m = norm(c['path']), media.get(it.get('media')) or {}
                if it.get('view'):
                    self.faces[path] = (it['view'], it.get('move') or ('large' if tr != 'V2' else 'behind'))
                elif tr in ('V1', 'O1', 'O2') and not rec.his(c['path']) and not (self.other and self.other.his(c['path'])):
                    self.copies[path] = ('second' if it.get('media') in beside else 'first', float(it['src_in']), float(c.get('start') or 0), bool(it.get('closer')), m)

    def _pairs(self, timeline, media):
        """{a file of the second recording: [(its second, how long, the moment of the recording beside it)]}, as EditKaro laid them: under every piece
        of V1. (Read from the tracks, so it holds however many files each side has.)"""
        fps, out = self.rec.tl_fps, {}
        for it in timeline['tracks'].get('O1') or []:
            for v in timeline['tracks']['V1']:
                x, y = max(it['rec_f'], v['rec_f']), min(it['rec_f'] + it['len_f'], v['rec_f'] + v['len_f'])
                if y > x:
                    out.setdefault(self.norm(media[it['media']]['path']), []).append(
                        (float(it['src_in']) + (x - it['rec_f']) / fps, (y - x) / fps,
                         self.rec.words_time(media[v['media']]['path'], float(v['src_in']) + (x - v['rec_f']) / fps)))
        return out

    def beside_time(self, m, t):
        """The recording's moment while the second one's file m is at second t (outside of what EditKaro laid: from the nearest piece on)."""
        s, _, at = min(self.pairs.get(self.norm(m['path'])) or [(0.0, 0.0, 0.0)], key=lambda r: max(r[0] - t, t - r[0] - r[1], 0.0))
        return at + t - s

    def of(self, it):
        """{'who': 'first' | 'second' | 'face', 'at': the moment at its first frame, 'copy', 'id', 'how'}, or None: something else."""
        path = it.get('path')
        if it['kind'] != 'video' or not path:
            return None
        key = self.norm(path)
        if self.other and self.other.his(path):
            m = self.other.files[key][1]
            return {'who': 'second', 'at': self.beside_time(m, self.other.words_time(path, it['src'] / (it['fps'] or self.other.fps(path)))), 'copy': False, 'media': m}
        if self.rec.his(path):
            return {'who': 'first', 'at': self.rec.words_time(path, it['src'] / (it['fps'] or self.rec.fps(path))), 'copy': False, 'media': self.rec.files[key][1]}
        if key in self.copies:
            who, s, start, whole, m = self.copies[key]
            t = s + (it['src'] - start) / (it['fps'] or self.rec.tl_fps)
            return {'who': who, 'at': self.beside_time(m, t) if who == 'second' else self.rec.words_time(m['path'], t), 'copy': True, 'whole': whole, 'media': m}
        m = FILE.search(str(path))
        if key in self.faces or m:
            fid, how = self.faces.get(key) or (m.group(1).upper(), (m.group(2) or 'large').lower())
            return {'who': 'face', 'id': fid, 'how': how, 'copy': True}
        return None

    def rect(self, it, part=(0.0, 0.0, 1.0, 1.0)):
        """Where a clip (or a part of its picture, in shares) is on the screen: (x0, y0, x1, y1) in shares of the frame, before the frame cuts it;
        a crop in the Inspector counts."""
        from .sidebyside import fitted
        p, is_ = it['props'], it['is']
        z = _num(p.get('ZoomX'), 1.0) or 1.0
        zy = _num(p.get('ZoomY'), z) or z
        fw, fh = (1.0, 1.0) if is_['who'] == 'face' or is_.get('whole') else fitted(is_['media'], self.W, self.H)
        cx, cy = 0.5 + _num(p.get('Pan')) / self.W, 0.5 - _num(p.get('Tilt')) / self.H
        x0, x1 = max(part[0], _num(p.get('CropLeft')) / self.W), min(part[2], 1 - _num(p.get('CropRight')) / self.W)
        y0, y1 = max(part[1], _num(p.get('CropTop')) / self.H), min(part[3], 1 - _num(p.get('CropBottom')) / self.H)
        return cx + (x0 - 0.5) * fw * z, cy + (y0 - 0.5) * fh * zy, cx + (x1 - 0.5) * fw * z, cy + (y1 - 0.5) * fh * zy


def seen(r):
    """The part of a rectangle inside the frame, and its size (a share of the frame)."""
    x0, y0, x1, y1 = max(0.0, r[0]), max(0.0, r[1]), min(1.0, r[2]), min(1.0, r[3])
    return (x0, y0, x1, y1), max(0.0, x1 - x0) * max(0.0, y1 - y0)


def place(r):
    """"top left" ... for a small picture."""
    x, y = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    return ' '.join(w for w in ('top' if y < 0.42 else 'bottom' if y > 0.58 else '', 'left' if x < 0.42 else 'right' if x > 0.58 else '') if w) or 'in the middle'


# ---------------------------------------------------------------- what a viewer sees

def hides(it, files):
    """A clip that is no recording and covers the whole picture (B-roll): what is under it is not seen."""
    from .learn import box
    z, x, y = box(it)
    ext = Path(str(it['path'] or '').replace('\\', '/')).suffix.lower()
    return files.norm(it['path']) not in files.through and ext in ('.mp4', '.mov', '.mkv', '.webm', '.m4v', '.avi', '.jpg', '.jpeg') and z >= 0.97 and abs(x) < 50 and abs(y) < 50


def closed_box(it):
    """A compound clip, a nested timeline: it is in the media pool and has no file, so nobody can tell what it shows."""
    return it['kind'] == 'video' and not it.get('path') and not it.get('text') and bool(it.get('nested') or NESTED.search(it['name']))


def picture(over, files):
    """The view of the clips over one frame (the highest first)."""
    small, full = [], None
    for it in over:
        is_ = it.get('is')
        if is_ is None:
            if closed_box(it) and not small:
                return {'view': 'else'}
            if hides(it, files):
                return {'view': 'hidden'}
            continue
        if is_['who'] == 'face':
            continue
        r, area = seen(files.rect(it))
        whole = area >= WHOLE or not any(_num(it['props'].get(k)) for k in ('CropLeft', 'CropRight', 'CropTop', 'CropBottom', 'Pan', 'Tilt')) \
            and _num(it['props'].get('ZoomX'), 1.0) >= 0.97
        if whole:
            full = it
            break
        if area > 0.005 and not any(s['is']['who'] == is_['who'] for s, _, _ in small):
            small.append((it, r, area))
    raw = any(x['is']['who'] == 'second' and not x['is']['copy'] for x in [s for s, _, _ in small] + ([full] if full else []))
    if len(small) == 2 and min(a for _, _, a in small) >= 0.2 and sum(a for _, _, a in small) >= 0.6:
        return {'view': 'both', 'raw': raw}
    small = [s for s in small if not full or s[0]['is']['who'] != full['is']['who']]
    if full and small:
        it, r, _ = small[0]
        return {'view': 'corner' if it['is']['who'] == 'first' else 'small second', 'place': place(r), 'size': round(r[3] - r[1], 3), 'raw': raw}
    if full or small:
        return {'view': (full or small[0][0])['is']['who'], 'raw': raw}
    return {'view': 'none'}


def shown(items, files):
    """[(first frame, last + 1, view)]: the whole timeline, cut wherever a clip starts or ends."""
    clips = sorted((it for it in items if it['kind'] == 'video' and it['dur'] > 0 and opaque(it)), key=lambda it: it['rec'])
    edges = sorted({e for it in clips for e in (it['rec'], it['rec'] + it['dur'])})
    out, live, k = [], [], 0
    for a, b in zip(edges, edges[1:]):
        while k < len(clips) and clips[k]['rec'] <= a:
            live.append(clips[k])
            k += 1
        live = [it for it in live if it['rec'] + it['dur'] > a]
        out.append((a, b, picture(sorted(live, key=level, reverse=True), files)))
    return out


def same(p, q):
    """Is it the same picture?"""
    if p['view'] != q['view']:
        return False
    return 'place' not in p or p['place'] == q['place'] and abs(q['size'] / max(1e-6, p['size']) - 1) < SIZE


# ---------------------------------------------------------------- the same moment in both

def under(items, fps):
    """[{rec, dur, a, b, item}]: the moment of the recording under every frame, from the lowest clip that knows it (switched off or not)."""
    from .learn import minus
    out = []
    for it in sorted((x for x in items if (x.get('is') or {}).get('who') in ('first', 'second')), key=lambda x: (level(x), x['rec'])):
        for x, y in minus([[it['rec'], it['rec'] + it['dur']]], sorted([s['rec'], s['rec'] + s['dur']] for s in out)):
            a = it['is']['at'] + (x - it['rec']) / fps
            out.append({'rec': x, 'dur': y - x, 'a': a, 'b': a + (y - x) / fps, 'item': it})
    return sorted(out, key=lambda s: s['rec'])


def plays(spans, t):
    """The frames (exact) where the recording's moment t plays, in the order of the timeline."""
    return [s['rec'] + (t - s['a']) * s['dur'] / (s['b'] - s['a']) for s in spans if s['a'] - 1e-6 <= t < s['b'] - 1e-6]


def partner(p1, p0, k, fps1, fps0):
    """The one of the plays p1 that is play k of p0: in their order when there are as many, else the nearest."""
    return p1[k] if len(p1) == len(p0) else min(p1, key=lambda f: abs(f / fps1 - p0[k] / fps0))


def together(s0, s1, fps0, fps1):
    """[(frame in v1, end, frame in v0, the moment)]: every stretch both timelines show, in the order of v1."""
    out = []
    for s in s1:
        cuts = sorted({s['a'], s['b']} | {v for o in s0 for v in (o['a'], o['b']) if s['a'] < v < s['b']} |
                      {v for o in s1 for v in (o['a'], o['b']) if o is not s and s['a'] < v < s['b']})
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 0.5 / fps1:
                continue
            mid = (a + b) / 2
            here = s['rec'] + (mid - s['a']) * fps1
            p1, p0 = plays(s1, mid), plays(s0, mid)
            if not p0:
                continue                                # (he put it back: EditKaro had chosen nothing there)
            k = min(range(len(p1)), key=lambda i: abs(p1[i] - here)) if p1 else 0
            f0 = p0[k] if len(p0) == len(p1) else min(p0, key=lambda f: abs(f / fps0 - here / fps1))
            half = (b - a) / 2
            out.append((int(round(here - half * fps1)), int(round(here + half * fps1)), f0 - half * fps0, a))
    return out


class Views:
    """One comparison: `split` the clips, then `faces` and `views`, each a list of changes."""

    def __init__(self, timeline, plan, rec, pdir):
        self.tl, self.pdir, self.files = timeline, Path(pdir), Files(timeline, plan, rec)
        self.cam = (timeline.get('gaming') or {}).get('webcam')
        self.tog = self.files.tog
        self.own = set()                                # the clips that are his face large, by his own hand

    def split(self, items0, items1, second):
        """The clips `learn` compares as before: without the views' own. second: the second recording's tracks in EditKaro's timeline."""
        for items in (items0, items1):
            for it in items:
                it['is'] = self.files.of(it)
        self.v0, self.v1 = ([it for it in items if it['kind'] == 'video'] for items in (items0, items1))
        other = self.files.other

        def mine(it, tracks):
            who = (it['is'] or {}).get('who')
            if it['kind'] == 'audio':
                return it['track'] in tracks or bool(other and other.his(it['path']))
            return it['track'] in tracks or who in ('face', 'second') or who == 'first' and it['track'] != 'V1'
        return [it for it in items0 if not mine(it, second)], [it for it in items1 if not mine(it, ())]

    def ready(self, fps0, fps1):
        self.fps0, self.fps1 = fps0, fps1
        self.s0, self.s1 = under(self.v0, fps0), under(self.v1, fps1)
        self.files.through = {self.files.norm(it['path']) for it in self.v0 if it['path'] and it.get('cat') in SEE_THROUGH}
        return self

    def holes(self, s1, mine=True):
        """What plays where V1 has no clip of his recording (he deleted or switched off the picture that is not seen anyway; EK-036: his camera
        was off and the second recording is on V1): the words are still there. Spans for `learn`'s comparison of the cut, in his timeline or
        in EditKaro's."""
        from .learn import minus
        clips, spans, fps = (self.v1, self.s1, self.fps1) if mine else (self.v0, self.s0, self.fps0)
        have = sorted([s['rec'], s['rec'] + s['dur']] for s in s1)
        there = sorted([it['rec'], it['rec'] + it['dur']] for it in clips if (it['is'] or {}).get('who') in ('first', 'second') and opaque(it))
        out = []
        for s in spans:
            whole = [[s['rec'], s['rec'] + s['dur']]]
            for x, y in minus(minus(whole, minus(whole, there)), have):
                if y - x >= 2:
                    a = s['a'] + (x - s['rec']) / fps
                    out.append({**s, 'rec': x, 'dur': y - x, 'a': a, 'b': a + (y - x) / fps})
        return out

    def left(self, a, b):
        """How much of the recording's stretch a-b is still in his edit (0 to 1)."""
        from .learn import union
        spans = union([(s['a'], s['b']) for s in self.s1], 1.5 / self.fps0)
        return sum(max(0.0, min(b, d) - max(a, c)) for c, d in spans) / max(1e-6, b - a)

    # ------------------------------------------------------------ his face large (a gaming video)

    def clips_of(self, items):
        """{id: [clip]} of his large face, the pictures that carry it (not the blurred game behind it, not the small webcam)."""
        out = {}
        for it in items:
            is_ = it['is'] or {}
            if is_.get('who') == 'face' and is_['id'][0] != 'Z' and is_['how'] != 'behind':
                out.setdefault(is_['id'], []).append(it)
        return {k: sorted(v, key=lambda it: it['rec']) for k, v in out.items()}

    def by_hand(self, items, spans, fps):
        """[(frame, end, from, to, clips, cut out)]: where the recording itself is laid so that his webcam is large."""
        from .learn import minus
        if not self.cam:
            return []
        c, W, H = self.cam, self.files.W, self.files.H
        part = (c['x'] / W, c['y'] / H, (c['x'] + c['w']) / W, (c['y'] + c['h']) / H)
        far = (abs(part[0] + part[2] - 1) + abs(part[1] + part[3] - 1)) / 2
        above = [it for it in items if opaque(it) and ((it['is'] or {}).get('who') == 'face' or it['is'] is None and hides(it, self.files))]
        out = []
        for it in sorted((x for x in items if (x['is'] or {}).get('who') == 'first' and opaque(x)), key=lambda x: x['rec']):
            r = self.files.rect(it, part)
            (x0, y0, x1, y1), area = seen(r)
            z = _num(it['props'].get('ZoomX'), 1.0)
            whole = (part[2] - part[0]) * (part[3] - part[1]) * z * (_num(it['props'].get('ZoomY'), z) or z)
            if z < LARGE or y1 - y0 < max(LARGE_H, LARGE * SEEN * (part[3] - part[1])) or area < SEEN * whole \
                    or (abs(x0 + x1 - 1) + abs(y0 + y1 - 1)) / 2 > far:
                continue
            cut = any(_num(it['props'].get(k)) > 1 for k in ('CropLeft', 'CropRight', 'CropTop', 'CropBottom'))
            for x, y in minus([[it['rec'], it['rec'] + it['dur']]], sorted([o['rec'], o['rec'] + o['dur']] for o in above if level(o) > level(it))):
                last = out[-1] if out else None
                if last and x - last[1] <= 0.3 * fps:
                    last[1] = max(last[1], y)
                    last[4].append(it)
                else:
                    out.append([x, y, 0.0, 0.0, [it], cut])
        for o in out:
            o[2], o[3] = self.moment(spans, o[0]), self.moment(spans, o[1] - 1) + 1 / fps
        return [tuple(o) for o in out if o[1] - o[0] >= LEAST_S * fps]

    @staticmethod
    def moment(spans, f):
        """The moment of the recording at frame f."""
        s = min(spans, key=lambda s: 0 if s['rec'] <= f < s['rec'] + s['dur'] else min(abs(f - s['rec']), abs(f - s['rec'] - s['dur'])))
        return s['a'] + (f - s['rec']) * (s['b'] - s['a']) / s['dur']

    def faces(self):
        """The changes of his large face: one for each moment."""
        if not self.cam or not self.s0 or not self.s1:
            return []
        from .gameviews import KIND_WORDS, answers
        code = {v: k for k, v in KIND_WORDS.items()}
        why = {it['view']: code.get(it.get('why'), 'own') for tr in ('V2', 'V5') for it in self.tl['tracks'].get(tr) or [] if it.get('view') and it.get('why')}
        why.update({k: 'asked' for k, v in answers(load_json(self.pdir / 'polish.json', {})).items() if v == 'asked'})
        was, now = self.clips_of(self.v0), self.clips_of([it for it in self.v1 if opaque(it)])
        old = self.by_hand(self.v0, self.s0, self.fps0)
        hand = [h for h in self.by_hand(self.v1, self.s1, self.fps1) if not any(min(h[3], o[3]) - max(h[2], o[2]) > 0.5 * (h[3] - h[2]) for o in old)]
        self.own = {id(it) for h in hand for it in h[4]}
        out, taken = [], set()
        for fid, clips in was.items():
            out += self._one(fid, clips, now.get(fid) or [], why.get(fid, 'own'), hand, taken)
        seen_ = noticed(self.pdir)
        for k, (x, y, a, b, _, cut) in enumerate(hand):
            if k in taken:
                continue
            near = max(((min(b, r[2] + NEAR_S) - max(a, r[1] - NEAR_S), r) for r in seen_), default=(0, None), key=lambda v: v[0])
            fid, kind = (near[1][0], near[1][3]) if near[0] > 0 else (f'own@{a:.0f}', 'nothing')
            out.append(self._row('face added', x, y - x, id=fid, why=kind, was='your webcam small', now='your face large, by your own hand',
                                 finding=('missed_reaction', kind) if y - x <= LONG_S * self.fps1 else None))
        return out

    def _row(self, kind, at, dur, finding=None, **more):
        r = {'at': round(max(0, at) / self.fps1, 2), 'seconds': round(dur / self.fps1, 2), 'kind': kind, **more}
        if finding and finding[1]:
            r['finding'], r['detail'] = finding[:2]
            if len(finding) > 2:
                r['value'] = round(finding[2], 2)
        return r

    def _one(self, fid, clips, mine, why, hand, taken):
        """The changes of one moment (its clip may play twice: in the opening too)."""
        opening = int((self.tl.get('cold_open') or {}).get('len_f') or 0)
        rows = []
        for k, it in enumerate(clips):
            a, b = self.moment(self.s0, it['rec']), self.moment(self.s0, it['rec'] + it['dur'] - 1) + 1 / self.fps0
            mid = (a + b) / 2
            p0, p1 = plays(self.s0, mid), plays(self.s1, mid)
            here = it['rec'] + it['dur'] / 2
            if len(p1) < len(p0) and it['rec'] < opening:
                continue                                # (he took out the opening's copy of the moment)
            left = self.left(a, b)
            f1 = partner(p1, p0, min(range(len(p0)), key=lambda i: abs(p0[i] - here)), self.fps1, self.fps0) if p0 and p1 else None
            rows.append({'it': it, 'a': a, 'b': b, 'left': left, 'mid': f1, 'opening': it['rec'] < opening, 'got': []})
        for it in mine:                                 # every one of his to the place it was made for
            start = it['rec'] - it['src'] / (it['fps'] or self.fps1) * self.fps1
            cost = [(abs(start - self._starts(r)), r) for r in rows if r['mid'] is not None]
            if cost:
                far, r = min(cost, key=lambda c: c[0])
                r['got'].append((far, start - self._starts(r), it))
        out = []
        for r in rows:
            it, dur = r['it'], r['it']['dur'] / self.fps0
            if r['mid'] is None and not r['got'] or not r['got'] and r['left'] < 1 - CUT_OUT:
                continue                                # cut out of the video with its words
            at = (r['mid'] if r['mid'] is not None else 0) - it['dur'] / 2 * self.fps1 / self.fps0
            base = {'id': fid, 'why': why, 'move': it['is']['how'], 'opening': r['opening']}
            if not r['got']:
                h = next((k for k, h in enumerate(hand) if min(h[3], r['b']) - max(h[2], r['a']) > 0.3 * (r['b'] - r['a'])), None)
                if h is not None:
                    taken.add(h)
                    how = 'large' if hand[h][5] else 'jump'
                    out.append(self._row('face another way', hand[h][0], hand[h][1] - hand[h][0], was='your face large', now='your face large, your own way', **base,
                                         finding=('reaction_move', f'{why}:{how}') if why != 'asked' and how != base['move'] else None))
                elif any(closed_box(x) and opaque(x) and x['rec'] <= at + it['dur'] / 2 < x['rec'] + x['dur'] for x in self.v1):
                    out.append(self._row('else', at, it['dur'], was='your face large', now='something else', **base))
                else:
                    out.append(self._row('face gone', at, it['dur'] * self.fps1 / self.fps0, was='your face large', now='your webcam small', **base,
                                         finding=('made_up_reaction', why) if why != 'asked' else None))
                continue
            _, shift, first = min(r['got'], key=lambda g: g[0])
            n = sum(g[2]['dur'] for g in r['got']) / self.fps1
            start = min(g[2]['rec'] for g in r['got'])
            if abs(n - dur) >= LONGER_S and abs(n - dur * r['left']) >= LONGER_S:
                how = 'longer' if n > dur else 'shorter'
                out.append(self._row(f'face {how}', start, n * self.fps1, was=round(dur, 2), now=round(n, 2), **base,
                                     finding=('reaction_length', how, n) if why != 'asked' else None))
            elif abs(shift) / self.fps1 >= MOVED_S:
                out.append(self._row('face moved', start, n * self.fps1, was=0, now=round(shift / self.fps1, 2), **base))
            else:
                from .learn import box
                (z0, x0, y0), (z1, x1, y1) = box(it), box(first)
                if abs(z1 - z0) >= 0.05 or abs(x1 - x0) >= 0.03 * self.files.W or abs(y1 - y0) >= 0.03 * self.files.H:
                    out.append(self._row('face placed', start, n * self.fps1, was='', now='bigger' if z1 > z0 + 0.02 else 'smaller' if z1 < z0 - 0.02 else 'moved', **base))
        main = [r for r in out if not r['opening']]
        if main:                                        # one moment is one change: the opening's copy goes with it
            return main[:1]
        for r in out[:1]:
            r.pop('finding', None)                      # only in the opening: his choice for the teaser, not about this reaction
        return out[:1]

    def _starts(self, r):
        """Where in his edit the picture of a moment would start, had he left it."""
        it = r['it']
        return r['mid'] - it['dur'] / 2 * self.fps1 / self.fps0 - it['src'] / (it['fps'] or self.fps0) * self.fps1

    # ------------------------------------------------------------ which of two recordings

    def planned(self, t):
        """EditKaro's own row (views in timeline.json) at the recording's moment t."""
        from .twoviews import view_at
        for it in self.tl['tracks']['V1']:
            a = self.files.rec.words_time(self.tl['media'][it['media']]['path'], float(it['src_in']))
            f = it['rec_f'] + (t - a) * self.files.rec.tl_fps
            if it['rec_f'] - 0.5 <= f < it['rec_f'] + it['len_f'] - 0.5:
                return view_at(self.tl, int(round(f))) or {}, int(round(f))
        return {}, None

    def _strips(self):
        """[{'f0', 'f1' (his frames), 'was', 'now', 'id', 'why', 'clean'}]: every stretch both show, cut where either changes."""
        see0, see1 = shown(self.v0, self.files), shown(self.v1, self.files)
        out, k = [], self.fps1 / self.fps0
        for x, y, f0, t in together(self.s0, self.s1, self.fps0, self.fps1):
            edges = sorted({x, y} | {v for a, b, _ in see1 for v in (a, b) if x < v < y}
                           | {v for a, b, _ in see0 for v in (int(round(x + (a - f0) * k)), int(round(x + (b - f0) * k))) if x < v < y})
            for a, b in zip(edges, edges[1:]):
                mid = (a + b) / 2
                now = next((p for u, v, p in see1 if u <= mid < v), {'view': 'none'})
                was = next((p for u, v, p in see0 if u <= f0 + (mid - x) / k < v), {'view': 'none'})
                row, clean = self.planned(t + (mid - x) / self.fps1)
                out.append({'f0': a, 'f1': b, 'was': was, 'now': now, 'id': row.get('id'), 'why': row.get('why') or '', 'yours': row.get('yours'), 'clean': clean})
        return sorted(out, key=lambda r: r['f0'])

    def views(self):
        """The changes of who is seen: one for each stretch (EditKaro's view, his view), and the blurred places he uncovered."""
        if not self.tog or not self.s0 or not self.s1:
            return []
        runs, bare = [], []
        for r in self._strips():
            if r['clean'] is not None and r['now'].get('raw') and not r['was'].get('raw'):
                bare.append(r)
            last = runs[-1] if runs else None
            if last and r['f0'] - last['f1'] <= 2 and last['id'] == r['id'] and same(last['was'], r['was']) and same(last['now'], r['now']):
                last['f1'] = r['f1']
            else:
                runs.append(dict(r))
        least = LEAST_S * self.fps1
        runs = [r for r in runs if r['f1'] - r['f0'] >= 2]
        out = []
        for k, r in enumerate(runs):
            if same(r['was'], r['now']) or r['now']['view'] == 'hidden' or r['was']['view'] == 'none' or r['f1'] - r['f0'] < least:
                continue
            near = [runs[j] for j in (k - 1, k + 1) if 0 <= j < len(runs) and max(runs[j]['f0'] - r['f1'], r['f0'] - runs[j]['f1']) <= 2]
            grown = next((n for n in near if same(n['was'], n['now']) and same(n['now'], r['now']) and n['id'] != r['id']), None)
            stays = any(n is not r and n['id'] == r['id'] and same(n['was'], n['now']) and n['f1'] - n['f0'] >= least for n in runs)
            out.append(self._view(r, grown if stays else None))
        return out + self._bare(bare)

    def _view(self, r, grown):
        base = {'id': r['id'], 'why': r['why'], 'was': r['was']['view'], 'now': r['now']['view']}
        for side in ('was', 'now'):
            if r[side].get('place'):
                base[f'{side}_place'], base[f'{side}_size'] = r[side]['place'], r[side]['size']
        at, n = r['f0'], r['f1'] - r['f0']
        if r['now']['view'] in ('else', 'none'):
            return self._row('else', at, n, **base)
        if grown:                                       # the view beside it only starts sooner or stays longer
            long = (grown['f1'] - grown['f0'] + n) / self.fps1
            return self._row('view longer', at, n, stays=round(long, 2), **base,
                             finding=('wrong_view', 'longer', long) if (long - n / self.fps1) < SHORT_VIEW_S and not r['yours'] else None)
        if r['was']['view'] == r['now']['view']:        # the same view: the small picture sits elsewhere
            if r['was']['place'] != r['now']['place']:
                four = len(r['now']['place'].split()) == 2
                return self._row('corner moved', at, n, **base, finding=('covers_work', f"corner:{r['now']['place']}") if four and not r['yours'] else None)
            how = 'bigger' if r['now']['size'] > r['was']['size'] else 'smaller'
            return self._row('corner size', at, n, **base, finding=('covers_work', f'corner:{how}', r['now']['size']) if not r['yours'] else None)
        return self._row('view', at, n, **base, finding=None if r['yours'] else self._about(r))

    def _about(self, r):
        """(kind of finding, detail) of another view than EditKaro's, or None: nothing a rule could say."""
        was, now, code = r['was']['view'], r['now']['view'], viewrules.code(r['why'])
        if self.tog['kind'] == 'tutorial':
            if was == 'corner' and now == 'second':
                return 'covers_work', 'corner:none'
            if was == 'first' and now in ('corner', 'second') and code in viewrules.FACE:
                return 'wrong_view', f'face:{code}'
            if was in ('corner', 'second') and now == 'first':
                return 'wrong_view', f'back:{code}' if code in viewrules.FACE else f'screen:{code or "works"}'
            return None
        if was == 'both' and now in ('first', 'second') and code in viewrules.BOTH:
            return 'wrong_view', f'both:{code}'
        if code == 'listener':
            return 'wrong_view', 'listener:less'
        if code == 'talks' and {was, now} == {'first', 'second'}:
            return 'wrong_view', 'listener:more'
        if code == 'talks' and now == 'both':
            return 'wrong_view', 'both:more'
        return None

    def _bare(self, rows):
        """The blurred places that can be read in his timeline: a warning, never something to learn."""
        out = []
        for p in self.tog.get('private') or []:
            if not p.get('blurred'):
                continue
            hit = []
            for r in rows:
                start = r['clean'] - (r['f1'] - r['f0']) / 2                # (the clean video's frame where the strip starts)
                a, b = max(p['f0'], start), min(p['f1'], start + r['f1'] - r['f0'])
                hit += [(r['f0'] + a - start, r['f0'] + b - start)] if b - a >= 1 else []
            if hit:
                out.append(self._row('uncovered', hit[0][0], hit[-1][1] - hit[0][0], id=p['id'], why=p['kind'], was='blurred', now='can be read'))
        return out

    def nested(self):
        """Compound clips that swallowed the recordings themselves: nothing can be said about what they show."""
        from .learn import minus
        have = [[s['rec'], s['rec'] + s['dur']] for s in self.s1]
        return [self._row('else', x, y - x, id=None, why='', was='', now='else') for it in self.v1 if closed_box(it) and opaque(it)
                for x, y in minus([[it['rec'], it['rec'] + it['dur']]], have) if y - x >= LEAST_S * self.fps1]

    def boxes(self):
        """The compound clips told as "something else is on the screen": not a second time among his own clips."""
        return {id(it) for it in self.v1 if closed_box(it) and opaque(it)}

    def changes(self):
        """All of it in the order of his edit, each with its line for learn.txt."""
        rows = sorted(self.faces() + self.views() + self.nested(), key=lambda r: (r['at'], r['kind']))
        said = set()
        for r in rows:
            r['text'] = line(r, (self.tog or {}).get('names') or ['Camera 1', 'Camera 2'], (self.tog or {}).get('kind'), said)
        return rows


def noticed(pdir):
    """[(id, from, to, kind)]: what EditKaro saw in his face, large or not (recording seconds): the reactions F01 ..., the smiles M01 ..."""
    from . import facemoves, gamescan, gaming
    try:
        look, rs = gamescan.fresh(pdir, 'face.json') or {}, gaming.reactions(pdir)
        out = [(f'F{n:02d}', r['a'], r['b'], r['kind']) for n, r in enumerate(rs, 1)]
        return out + [(f'M{n:02d}', a, b, 'smile') for n, (a, b, *_) in enumerate(facemoves.smiles(look.get('samples') or [], look.get('fps') or 8, rs), 1)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


# ---------------------------------------------------------------- in words

MADE = {'glide': 'glide to it', 'jump': 'jump to it', 'creep': 'creep to it'}


def line(r, names, kind, said):
    """One change in plain words. said: the reasons named so far ("Again for a smile")."""
    k, why = r['kind'], viewrules.A.get(r.get('why'), r.get('why') or '')
    if k == 'uncovered':
        from .screenlook import KINDS
        return (f"{KINDS.get(r['why'], 'something private')} on your screen ({r['id']}) can be read there: EditKaro had blurred it. "
                'Look at it before you upload')
    if k == 'else':
        return ("something else is on the screen (a compound clip? EditKaro can't look into one), nothing learned from it" if r['now'] != 'none' else
                'neither of your recordings is on the screen, nothing learned from it')
    if k.startswith('face'):
        where = ' in the opening' if r.get('opening') else ''
        if k == 'face gone':
            again = r['why'] in said
            said.add(r['why'])
            if r['why'] == 'asked':
                return f'your face stays small{where}. You had asked for it large'
            return f'your face stays small{where}. ' + (f'Again for {why}' if again else f'EditKaro had made it large for {why}')
        if k == 'face added':
            return f"your face is large, {secs(r['seconds'])}. EditKaro had left it small: {why}"
        if k == 'face another way':
            return 'your face gets large your own way. EditKaro had ' + (f"let the picture {MADE[r['move']]}" if r['move'] in MADE else 'shown it big in the middle') + f' ({why})'
        if k == 'face moved':
            return f"your large face comes {secs(abs(r['now']))} {'later' if r['now'] > 0 else 'earlier'}{where} ({why})"
        if k == 'face placed':
            return f"your large face is {'in another place' if r['now'] == 'moved' else r['now']}{where} ({why})"
        return f"your face stays large {secs(r['now'])}{where}, not {secs(r['was'])} ({why})"
    tutorial = kind == 'tutorial'
    small = 'your small picture' if tutorial else f'the small picture of {names[0]}'
    if k == 'corner moved':
        return f"{small} is now {r['now_place']}. It was {r['was_place']}"
    if k == 'corner size':
        return f"{small} is {'bigger' if r['now_size'] > r['was_size'] else 'smaller'}: {r['now_size']:.0%} of the height, it was {r['was_size']:.0%}"
    if tutorial:
        name = {'first': 'your face', 'second': 'your screen alone', 'corner': 'your screen, you small in the corner', 'both': 'your face and your screen side by side',
                'small second': 'your face, the screen small'}
    else:
        name = {'first': names[0], 'second': names[1], 'both': f'{names[0]} and {names[1]} side by side', 'corner': f'{names[1]}, {names[0]} small in the corner',
                'small second': f'{names[0]}, {names[1]} small in the corner'}
    now, was = (name.get(r[x], r[x]) for x in ('now', 'was'))
    because = r.get('why') or ''
    if k == 'view longer':
        return f"{now} stays {secs(r['seconds'])} longer. EditKaro had shown {was} there"
    if not tutorial and viewrules.code(because) == 'talks' and r['was'] in ('first', 'second'):
        listens = r['now'] in ('first', 'second')
        return f"{now} is shown{' while listening' if listens else ''}. EditKaro had shown {was}, who talks"
    verb = 'is' if r['now'] != 'both' else 'are'
    return f'{now} {verb} shown. EditKaro had shown {was}' + (f': {because}' if because else '')


def lines_of(doc):
    """The part of learn.txt: "Who is on screen"."""
    rows = [r for r in doc.get('views') or [] if r['kind'] != 'uncovered']
    if not rows:
        return []
    out = [f"Who is on screen (you changed {len(rows)} place{'s' if len(rows) != 1 else ''})"]
    out += [f"- {clock(r['at'])} {r['text']}." for r in rows[:SHOWN]]
    return out + ([f'  ... and {len(rows) - SHOWN} more (learn/changes.json)'] if len(rows) > SHOWN else [])


def warnings(doc):
    return [f"{clock(r['at'])} {r['text']}" for r in doc.get('views') or [] if r['kind'] == 'uncovered']
