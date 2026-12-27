"""2.0.0: learn from your finished edit in DaVinci Resolve.

    python run.py learn <project>                 compare your timeline in Resolve ("v1 my edit", saved with Workspace >
                                                  Scripts > EditKaro save my edit) with EditKaro's own ("v0 EditKaro -
                                                  don't touch"): learn/learn.txt (what you changed, the rules to offer,
                                                  the one-off changes) and learn/changes.json
    python run.py learn <project> --test          the test video: kept aside (its rules are parked, nothing goes into
                                                  the history), until after the test
    python run.py learn <project> --snapshot F    compare another saved file
    python run.py learn <project> --add 2,5       the rules you said yes to, into rules.md (parked after --test)
    python run.py learn <project> --add 2 --as "<your words>"    one rule, in your own words
    python run.py learn --parked                  the rules kept aside
    python run.py learn --unpark 3|all            parked rules into rules.md (after the test)
    python run.py learn --rules                   2.1.0: every rule with its reach and record (held, broke, votes against),
                                                  and the rules to offer from patterns (your yes: --rules --yes 2 --as
                                                  "..."; more in editkaro/rulefacts.py); --release-test lets the test
                                                  video's findings count
    python run.py learn <project> --asked "<his words>" --at "Beat 4"     2.1.0: a change he asked for in the chat (at
                                                  a storyboard, or after Resolve), kept with the line it was about in
                                                  the project's corrections (private, never on GitHub), for the
                                                  learning round (studio <project> --corrections)

What it compares: the cut (stretches of your recording you put back, or cut more: the words, the pauses), the zooms on
your face, every other clip (deleted, swapped, moved, shorter or longer, another moment of it, full screen or smaller,
turned off, louder or softer), what you added yourself (clips, titles you typed, sounds, music) and the notes (markers)
you left. The same change made several times (or to most clips of a kind) becomes a rule to offer: Claude asks you
about each one, and only your yes puts it into rules.md. A change made once is listed, never a rule. A rule that comes
back in a later video says so ("also in: ...").
"""
import argparse
import bisect
import datetime
import functools
import math
import os
import re
import statistics
from pathlib import Path

from . import common, findings, rulefacts
from .common import die, fmt_ts, load_json, project_dir, rate, save_json

MIN_STRETCH = 0.12          # s: a stretch of the recording shorter than this is frame rounding, not a change
EDGE = 0.05                 # s: a stretch this close to a cut belongs to that cut
MOVE_S = {'sound': 0.1, 'text': 0.25, 'effect': 0.25, 'graphic': 0.25, 'fun': 0.1}   # s: a clip moved by less stays where it was
MOVE_DEFAULT = 0.5
DUR_S, DUR_PART = 0.3, 0.10  # a clip is longer or shorter by at least 0.3 s and 10 %
SLIP_S = 0.5                # s: another moment of the same clip
ZOOM_OFF, ZOOM_ON, ZOOM_STEP = 1.005, 1.02, 0.03
PAIR_S = 20.0               # s: a clip found again this far from its place counts as the same clip
MUSIC_S = 15.0              # s: a sound of yours this long is music
ONCE_SHOWN = 40             # one-off changes listed in learn.txt (all in changes.json)
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff', '.gif')

CAT_WORDS = {               # (many, one)
    'broll': ('B-roll clips', 'B-roll clip'), 'picture': ('pictures', 'picture'), 'card': ('purple cards', 'purple card'),
    'text': ('text pop-ups', 'text pop-up'), 'sound': ('sound effects', 'sound effect'), 'music': ('music', 'music'),
    'effect': ('effects over the picture', 'effect over the picture'), 'graphic': ('animated graphics', 'animated graphic'),
    'view': ('large pictures of your face over the game', 'large picture of your face over the game'),
    'logo': ('the logo', 'the logo'), 'outro': ('the outro', 'the outro'), 'hold': ('the held last frame', 'the held last frame'),
    'break': ('the TV break after the cold open', 'the TV break after the cold open'),
    'fun': ('memes and jokes', 'meme or joke'),            # EK-040
    'other': ('other clips (generators, adjustment clips)', 'other clip'),
}
SINGLE = ('music', 'logo', 'outro', 'hold', 'break')     # one per video: one change is already a pattern
LAYOUT_WORDS = {'full': 'full-screen clips over your face', 'side': 'pictures beside you',
                'corner': 'small pictures in a corner', 'ring': 'rings, walls or piles of photos',
                'cover': 'clips covering your face'}
KIND_WORDS = {'retake': 'the earlier takes of a repeated line', 'restart': 'a line begun again (the restart)',
              'extra': 'a line said twice (the first time)', 'shorter': 'what you let go for the length',
              'dead air': 'the silences', 'lone word': 'a lone word',
              'cue': 'what you say to yourself (cues)', 'fumble': 'the fumbles', 'manual': 'what was cut by hand',
              'opening': 'the start before the first line', 'filler': 'the filler words', 'stutter': 'the stutters'}
SECTION = {'cut': 'Clean cut', 'jump': 'Clean cut', 'broll': 'B-roll and GIFs', 'picture': 'B-roll and GIFs',
           'card': 'B-roll and GIFs'}
PARKED_HEAD = ['# Rules kept aside (learned from the test video)',
               'Not used by EditKaro until they are moved into rules.md: python run.py learn --unpark all', '']


def out_dir(pdir, test=False):
    """learn/ in the project; the test video's results outside the project folder (the test must not read them)."""
    return (common.CACHE / 'learn-parked' / Path(pdir).name) if test else Path(pdir) / 'learn'


def parked_rules():
    return common.CACHE / 'learn-parked' / 'rules-parked.md'


def history_file():
    return common.CACHE / 'learn-history.json'


# ---------------------------------------------------------------- the file Resolve wrote

class _Lua:
    """A Lua table as Resolve writes it (bmd.writefile: a .setting file) or as EditKaro writes one (export.to_lua)."""
    NUM = re.compile(r'-?(?:0[xX][0-9a-fA-F]+|(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(?:#\w+)?|-?(?:inf|nan)\b', re.I)
    NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
    ESC = {'n': 10, 't': 9, 'r': 13, 'a': 7, 'b': 8, 'f': 12, 'v': 11, '\\': 92, '"': 34, "'": 39, '\n': 10}

    def __init__(self, text):
        self.s, self.i = text, 0

    def fail(self, what):
        raise ValueError(f'{what} at character {self.i}')

    def skip(self):
        s = self.s
        while self.i < len(s):
            if s[self.i] in ' \t\r\n﻿':
                self.i += 1
            elif s.startswith('--', self.i):
                m = re.match(r'--\[(=*)\[', s[self.i:])
                if m:
                    end = s.find(']' + m.group(1) + ']', self.i)
                    self.i = len(s) if end < 0 else end + len(m.group(1)) + 2
                else:
                    end = s.find('\n', self.i)
                    self.i = len(s) if end < 0 else end + 1
            else:
                break

    def peek(self):
        self.skip()
        return self.s[self.i] if self.i < len(self.s) else ''

    def value(self):
        c = self.peek()
        s = self.s
        if c == '{':
            return self.table()
        if c in '"\'':
            return self.string()
        if c == '[' and re.match(r'\[=*\[', s[self.i:]):
            return self.long_string()
        m = self.NUM.match(s, self.i)
        if m and (c.isdigit() or c in '-.'):
            self.i = m.end()
            t = m.group(0)
            if '#' in t or t.lower().lstrip('-') in ('inf', 'nan'):
                return None
            if t.lower().lstrip('-').startswith('0x'):
                return int(t, 16)
            v = float(t)
            return int(v) if re.fullmatch(r'-?\d+', t) else v
        m = self.NAME.match(s, self.i)
        if m:
            self.i = m.end()
            word = m.group(0)
            if word in ('true', 'false'):
                return word == 'true'
            if word == 'nil':
                return None
            if self.peek() == '(':                     # ordered() { ... } and the like: the table after it
                end = s.find(')', self.i)
                self.i = len(s) if end < 0 else end + 1
                if self.peek() == '{':
                    return self.table()
                return None
            if self.peek() == '{':                     # a Fusion tool: Name { ... }
                return self.table()
            return word
        self.fail(f'unexpected {c!r}')

    def string(self):
        s, q = self.s, self.s[self.i]
        self.i += 1
        out = bytearray()
        while True:
            if self.i >= len(s):
                self.fail('a string without its end')
            c = s[self.i]
            if c == q:
                self.i += 1
                return out.decode('utf-8', 'replace')
            if c == '\\':
                n = s[self.i + 1] if self.i + 1 < len(s) else ''
                if n in self.ESC:
                    out.append(self.ESC[n])
                    self.i += 2
                elif n == '\r':                        # a backslash before a Windows line end
                    out.append(10)
                    self.i += 3 if s[self.i + 2:self.i + 3] == '\n' else 2
                elif n.isdigit():
                    m = re.match(r'\d{1,3}', s[self.i + 1:])
                    out.append(int(m.group(0)) & 255)
                    self.i += 1 + len(m.group(0))
                elif n == 'x':
                    out.append(int(s[self.i + 2:self.i + 4], 16))
                    self.i += 4
                elif n == 'u':
                    m = re.match(r'u\{([0-9a-fA-F]+)\}', s[self.i + 1:])
                    out += chr(int(m.group(1), 16)).encode('utf-8')
                    self.i += 1 + len(m.group(0))
                elif n == 'z':
                    self.i += 2
                    while self.i < len(s) and s[self.i] in ' \t\r\n':
                        self.i += 1
                else:
                    out += n.encode('utf-8', 'surrogateescape')
                    self.i += 2
            else:
                out += c.encode('utf-8', 'surrogateescape')
                self.i += 1

    def long_string(self):
        m = re.match(r'\[(=*)\[', self.s[self.i:])
        close = ']' + m.group(1) + ']'
        start = self.i + len(m.group(0))
        end = self.s.find(close, start)
        if end < 0:
            self.fail('a long string without its end')
        self.i = end + len(close)
        body = self.s[start:end]
        return body[1:] if body.startswith('\n') else body

    def table(self):
        self.i += 1                                    # {
        named, pos, n = {}, {}, 0
        while True:
            c = self.peek()
            if c == '}':
                self.i += 1
                break
            if c in ',;':
                self.i += 1
                continue
            if c == '[' and not re.match(r'\[=*\[', self.s[self.i:]):
                self.i += 1
                key = self.value()
                if self.peek() != ']':
                    self.fail('"]" expected')
                self.i += 1
                if self.peek() != '=':
                    self.fail('"=" expected')
                self.i += 1
                val = self.value()
                (pos if isinstance(key, int) else named)[key if isinstance(key, int) else str(key)] = val
                continue
            m = self.NAME.match(self.s, self.i)
            if m:
                j = m.end()
                while j < len(self.s) and self.s[j] in ' \t\r\n':
                    j += 1
                if j < len(self.s) and self.s[j] == '=' and self.s[j:j + 2] != '==':
                    self.i = j + 1
                    named[m.group(0)] = self.value()
                    continue
            n += 1
            pos[n] = self.value()
        if not named:
            return [pos[k] for k in sorted(pos)]
        named.update(pos)
        return named


def read_setting(text):
    """A Lua table (.setting file) -> Python: lists for tables with only positions, dicts otherwise."""
    p = _Lua(text)
    v = p.value()
    return v


def as_list(v):
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        return [v[k] for k in sorted(k for k in v if isinstance(k, int))]
    return []


def num(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, str):                              # "59.94 fps" and the like
        m = re.match(r'\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)', v)
        v = m.group(1) if m else None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def read_snapshot(path):
    data = read_setting(Path(path).read_text(encoding='utf-8', errors='surrogateescape'))
    if not isinstance(data, dict) or data.get('kind') != 'snapshot':
        die(f'{path} is not a saved edit (Workspace > Scripts > EditKaro save my edit makes one)')
    return data


def names_for(pdir):
    plan = load_json(Path(pdir) / 'resolve' / 'edit.json', {}) or {}
    return [n for n in dict.fromkeys([plan.get('project'), Path(pdir).name]) if n]


def snapshots(pdir):
    """[(path, data)] of the saved edits of this project's Resolve project, newest first."""
    from .export import snapshots_dir
    pats = [re.compile(r'^' + re.escape(n) + r'(?: \(\d+\)| \d+)?$', re.I) for n in names_for(pdir)]
    out = []
    d = snapshots_dir()
    for f in sorted(d.glob('*.setting') if d.exists() else [], key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            data = read_snapshot(f)
        except (ValueError, SystemExit):
            continue
        if any(p.match(str(data.get('project') or '')) for p in pats):
            out.append((f, data))
    return out


def fresh(pdir):
    """True when a saved edit of this project is newer than its last export (the Resolve files)."""
    edit = Path(pdir) / 'resolve' / 'edit.json'
    got = snapshots(pdir)
    return bool(got) and (not edit.exists() or got[0][0].stat().st_mtime >= edit.stat().st_mtime)


# ---------------------------------------------------------------- the clips

def norm(p):
    """One spelling per file (2.1.1: where it really is: a folder moved to another drive with a link left behind, a
    short Windows name, both name the same file)."""
    return _real(str(p)) if p else None


@functools.lru_cache(maxsize=4096)
def _real(p):
    return os.path.normcase(os.path.realpath(os.path.normpath(p)))


def snapshot_items(tl):
    """[{track, kind, rec, dur, src, fps, path, name, text, props, enabled}] of a saved timeline (frames from its start)."""
    start = num(tl.get('start')) or 0
    out = []
    for tr in as_list(tl.get('tracks')):
        kind = 'audio' if tr.get('kind') == 'audio' else 'video'
        track = ('A' if kind == 'audio' else 'V') + str(int(num(tr.get('index')) or 1))
        off = tr.get('enabled') is False
        for x in as_list(tr.get('items')):
            if not isinstance(x, dict) or num(x.get('start')) is None:
                continue
            s, e = num(x.get('start')), num(x.get('end'))
            dur = num(x.get('duration')) or ((e - s) if e is not None else 0)
            src = num(x.get('src_start'))
            props = x.get('props') if isinstance(x.get('props'), dict) else {}
            out.append({'track': track, 'kind': kind, 'rec': int(round(s - start)), 'dur': int(round(dur)),
                        'src': src if src is not None else (num(x.get('left')) or 0.0), 'fps': num(x.get('fps')),
                        'path': x.get('path') or None, 'name': str(x.get('name') or ''), 'text': x.get('text'),
                        'props': {k: v for k, v in props.items() if isinstance(k, str)},
                        'enabled': x.get('enabled') is not False and not off, 'nested': bool(x.get('nested'))})
    return out


def plan_items(plan):
    """EditKaro's v0 from the Resolve files themselves (when the saved edit doesn't hold it)."""
    return [{'track': ('A' if c['track_kind'] == 'audio' else 'V') + str(c['track']), 'kind': c['track_kind'],
             'rec': int(c['record']), 'dur': int(c['frames']), 'src': float(c.get('start') or 0), 'fps': None,
             'path': c['path'], 'name': c.get('name') or '', 'text': None,
             'props': {**(c.get('transform') or {}), **(c.get('crop') or {})},
             'enabled': not c.get('off'), 'voice': bool(c.get('voice'))} for c in plan.get('clips') or []]


class Recording:
    """Where a clip of your recording (its file, edit copy or blurred copy) is in the recording's own time (the time of
    words.json and removals.json)."""

    def __init__(self, timeline, sources):
        self.tl_fps = float(rate(timeline['fps']))
        self.files = {}
        for m in timeline['media'].values():
            if m.get('kind') != 'raw':
                continue
            for key, how in (('path', 'file'), ('edit_copy', 'copy'), ('blur_copy', 'blur')):
                if m.get(key):
                    self.files.setdefault(norm(m[key]), (how, m))
        self.parts = [(norm(s['path']), float(s.get('in', 0.0)), float(s.get('duration') or 1e9), float(s.get('offset', 0.0)))
                      for s in sources or [] if s.get('path')]

    def his(self, path):
        return bool(path) and norm(path) in self.files

    def fps(self, path):
        how, m = self.files[norm(path)]
        return float(rate(m['fps'])) if how == 'file' and m.get('fps') else self.tl_fps

    def words_time(self, path, t):
        how, m = self.files[norm(path)]
        cmap = m.get('blur_copy_map') if how == 'blur' else m.get('edit_copy_map') if how == 'copy' else None
        if cmap:                                        # a copy of the kept stretches only: back to the file's time
            def away(r):
                return 0.0 if r[2] - 1e-6 <= t <= r[2] + (r[1] - r[0]) + 1e-6 else min(abs(t - r[2]), abs(t - r[2] - (r[1] - r[0])))
            r = min(cmap, key=away)
            t = r[0] + (t - r[2])
        f = norm(m['path'])
        cands = [p for p in self.parts if p[0] == f]
        if not cands:
            return t
        inside = [p for p in cands if p[1] - 1e-6 <= t < p[1] + p[2]] or \
                 [p for p in cands if p[1] - EDGE <= t < p[1] + p[2] + EDGE]
        p = inside[0] if inside else min(cands, key=lambda p: min(abs(t - p[1]), abs(t - p[1] - p[2])))
        return t - p[1] + p[3]


def talk_spans(items, rec, fps):
    """[{rec, dur, a, b, item}]: your recording's clips, a-b in the recording's time."""
    out = []
    for it in items:
        if it['kind'] != 'video' or not it['enabled'] or not rec.his(it['path']):
            continue
        cfps = it['fps'] or rec.fps(it['path'])
        a = rec.words_time(it['path'], it['src'] / cfps)
        out.append({'rec': it['rec'], 'dur': it['dur'], 'a': a, 'b': a + it['dur'] / fps, 'item': it})
    return sorted(out, key=lambda s: s['rec'])


def union(spans, gap):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def minus(xs, ys):
    out = []
    for a, b in xs:
        cur = a
        for c, d in ys:
            if d <= cur or c >= b:
                continue
            if c > cur:
                out.append([cur, c])
            cur = max(cur, d)
        if cur < b:
            out.append([cur, b])
    return out


class Mapper:
    """A moment of EditKaro's v0 -> the same moment of your v1, through your recording (a clip of v0 cut more or less
    before it moves with it: that is not a move)."""

    def __init__(self, s0, fps0, s1, fps1):
        self.s0, self.s1, self.fps0, self.fps1 = s0, s1, fps0, fps1

    def __call__(self, f0):
        if not self.s0 or not self.s1:
            return f0 * self.fps1 / self.fps0
        extra = 0.0                                     # frames past the nearest piece (before the first, after the last)
        sp = next((s for s in self.s0 if s['rec'] <= f0 < s['rec'] + s['dur']), None)
        if sp:
            wt = sp['a'] + (f0 - sp['rec']) / self.fps0
        else:
            sp = min(self.s0, key=lambda s: min(abs(f0 - s['rec']), abs(f0 - s['rec'] - s['dur'])))
            if f0 >= sp['rec'] + sp['dur']:
                wt, extra = sp['b'] - 1e-6, f0 - (sp['rec'] + sp['dur'])
            else:
                wt, extra = sp['a'], f0 - sp['rec']
        sec0 = (f0 - extra) / self.fps0
        inside = [s for s in self.s1 if s['a'] - 1e-6 <= wt < s['b']]
        if inside:                                      # (a moment played twice, as in a cold open: the nearer one)
            f1 = min((s['rec'] + (wt - s['a']) * self.fps1 for s in inside), key=lambda f: abs(f / self.fps1 - sec0))
        else:                                           # you cut it: where the cut is
            near = min(self.s1, key=lambda s: (min(abs(wt - s['a']), abs(wt - s['b'])), abs(s['rec'] / self.fps1 - sec0)))
            f1 = near['rec'] if wt < near['a'] else near['rec'] + near['dur']
        return f1 + extra * self.fps1 / self.fps0

    def where(self, wt, hint):
        """Your v1's second where the recording's moment wt plays (the one nearest hint seconds), or None."""
        inside = [s for s in self.s1 if s['a'] - EDGE <= wt <= s['b'] + EDGE]
        if not inside:
            return None
        return round(min(((s['rec'] + (min(max(wt, s['a']), s['b']) - s['a']) * self.fps1) / self.fps1 for s in inside),
                         key=lambda t: abs(t - hint)), 2)


# ---------------------------------------------------------------- what each clip of v0 is

def category(track, it, media):
    m = media.get(it.get('media')) or {}
    if it.get('stop') or it.get('graphic') == 'fun' or it.get('mood') == 'fun':      # EK-040: a meme, a joke, a stop, their sound
        return 'fun'
    if it.get('cold_open_break') or m.get('kind') == 'break':
        return 'break'
    if it.get('outro'):
        return 'outro'
    if it.get('hold'):
        return 'hold'
    if it.get('view'):                                  # EK-028: his face large in a gaming video
        return 'view'
    if m.get('kind') == 'raw':
        return 'talk'
    if it.get('kind') in ('music_bed', 'fun_music'):
        return 'music'
    if it.get('graphic'):
        return 'graphic'
    if it.get('kind') in ('text', 'logo', 'effect'):
        return it['kind']
    if it.get('mood') or track == 'A3':
        return 'sound'
    if track == 'A2':
        return 'music'
    if it.get('plan') or track == 'V2':
        return 'picture' if it.get('still') and not it.get('plan') else 'broll'
    return 'picture'


def meanings(timeline):
    """{track: [info]} of the edit as the Resolve files show it (the cold open in front), for naming v0's clips."""
    from .export import v1_pieces
    from .timeline import with_cold_open
    shown = with_cold_open(timeline)
    media, zooms, out = shown['media'], shown.get('zooms') or [], {}
    for p in v1_pieces(shown):
        info = {'cat': category('V1', p, media), 'label': p.get('label') or p.get('name') or '', 'rec_f': p['rec_f'],
                'len_f': p['len_f']}
        if info['cat'] == 'talk':
            z = next((z for z in zooms if z['f0'] <= p['rec_f'] and p['rec_f'] + p['len_f'] <= z['f1']
                      and z['scale'] > 1.0), None)
            info['zoom'] = (z.get('kind') or 'punch') if z else ('jump' if p.get('zoom') else None)
        out.setdefault('V1', []).append(info)
    from .export import lanes
    number = {tr: ('V' if kind == 'video' else 'A') + str(k) for kind in ('video', 'audio') for tr, k, _ in lanes(shown, kind)}
    for tr, items in shown['tracks'].items():
        if tr in ('V1', 'A1', 'O1', 'O2', 'OA'):            # (EK-029: the second recording's tracks are left out below)
            continue
        for it in items:
            out.setdefault(number.get(tr, tr), []).append({'cat': category(tr, it, media), 'rec_f': it['rec_f'], 'len_f': it['len_f'],
                                           'label': it.get('label') or it.get('name') or '', 'layout': it.get('layout'),
                                           'mood': it.get('mood'), 'plan': it.get('plan'), 'text': it.get('text')})
    return out


def guess(it, rec, fps):
    """What a clip is from itself alone (yours, or one of v0 the Resolve files don't name)."""
    if rec.his(it['path']):
        return 'talk'
    if 'STILL NEEDED' in it['name'] or (it['path'] and 'placeholders' in Path(str(it['path']).replace('\\', '/')).parts):
        return 'card'
    if it['kind'] == 'audio':
        return 'music' if it['dur'] / fps >= MUSIC_S else 'sound'
    if not it['path']:
        return 'text' if it.get('text') else 'other'
    return 'picture' if Path(it['path']).suffix.lower() in IMAGE_EXT else 'broll'


def name_v0(items, means, rec, fps):
    for it in items:
        cands = [m for m in means.get(it['track'], []) if abs(m['rec_f'] - it['rec']) <= 2]
        m = min(cands, key=lambda m: (abs(m['rec_f'] - it['rec']), abs(m['len_f'] - it['dur'])), default=None)
        if m:
            it.update({k: v for k, v in m.items() if k not in ('rec_f', 'len_f')})
            if not it.get('label'):
                it['label'] = it['name']
        else:
            it['cat'] = guess(it, rec, fps)
            it['label'] = it['name']
        if it['cat'] != 'talk' and rec.his(it['path']):
            it['cat'] = 'talk'
        elif guess(it, rec, fps) == 'card':
            it['cat'] = 'card'


def calibrate(items0, items1, plan):
    """Resolve's source frames -> the ones EditKaro wrote, per file, learned from EditKaro's own timeline (a Resolve
    that counts them another way, or from 1, is corrected). -> the files corrected."""
    clips = {}
    for c in plan.get('clips') or []:
        clips.setdefault((('A' if c['track_kind'] == 'audio' else 'V') + str(c['track']), int(c['record'])), c)
    pairs = {}
    for it in items0:
        c = clips.get((it['track'], it['rec']))
        if c and it['path'] and norm(c['path']) == norm(it['path']) and not c.get('still'):
            pairs.setdefault(norm(it['path']), []).append((float(it['src']), float(c['start'])))
    fixed = []
    for path, ps in pairs.items():
        ps.sort()
        k = 1.0
        if len(ps) >= 2 and ps[-1][0] - ps[0][0] > 10:
            k = (ps[-1][1] - ps[0][1]) / (ps[-1][0] - ps[0][0])
            k = 1.0 if abs(k - 1.0) < 0.01 or k <= 0 else k
        c = statistics.median(b - k * a for a, b in ps)
        if k == 1.0 and abs(c) <= 1.0:
            continue
        for it in items0 + items1:
            if norm(it['path']) == path:
                it['src'] = k * float(it['src']) + c
        fixed.append(path)
    return fixed


def linked_sounds(items, rec, voices):
    """The sound of a clip already counted by its picture: your voice (the recording or the cleaned voice), a video
    clip's own sound."""
    pics = {norm(it['path']) for it in items if it['kind'] == 'video' and it['path']}
    return [it for it in items if it['kind'] == 'audio' and (rec.his(it['path']) or norm(it['path']) in voices
                                                             or norm(it['path']) in pics or it.get('voice'))]


# ---------------------------------------------------------------- the comparison

def words_in(words, starts, a, b):
    i = max(0, bisect.bisect_left(starts, a - 5.0))
    out = []
    while i < len(words) and words[i]['s'] < b:
        w = words[i]
        d = max(1e-3, w['e'] - w['s'])
        if min(b, w['e']) - max(a, w['s']) >= 0.5 * d:
            out.append(w)
        i += 1
    return out


def line_of(sentences, t):
    best = None
    for s in sentences:
        if s['s'] - EDGE <= t:
            best = s
        if s['s'] > t:
            break
    return best


def compare_cut(s0, s1, words, sentences, removals, fps0, mapper):
    gap = 1.5 / fps0
    k0 = union([(s['a'], s['b']) for s in s0], gap)
    k1 = union([(s['a'], s['b']) for s in s1], gap)
    starts = [w['s'] for w in words]
    cut_r = [(r, (r.get('cut') or r['range'])) for r in removals if not r.get('restored') and r.get('kind') != 'unsure-kept']

    def described(a, b):
        ws = words_in(words, starts, a, b)
        ln = line_of(sentences, ws[0]['s'] if ws else a)
        return ws, (f"L{ln['n']}" if ln else None)

    back, more = [], []
    for a, b in minus(k1, k0):
        if b - a < MIN_STRETCH:
            continue
        ws, ln = described(a, b)
        hit = [(min(b, d) - max(a, c), r) for r, (c, d) in cut_r if min(b, d) - max(a, c) > 0.5 * min(b - a, d - c)]
        kinds = [r['kind'] for _, r in sorted(hit, key=lambda x: -x[0])]
        edge = any(abs(a - y) <= EDGE or abs(b - x) <= EDGE for x, y in k0)
        back.append({'a': round(a, 3), 'b': round(b, 3), 'seconds': round(b - a, 2), 'line': ln,
                     'text': ' '.join(w['w'] for w in ws), 'removals': [r['num'] for _, r in hit],
                     'kind': kinds[0] if kinds else ('words' if ws else 'room'), 'edge': edge,
                     'at': mapper.where(a, 0.0)})
    for a, b in minus(k0, k1):
        if b - a < MIN_STRETCH:
            continue
        ws, ln = described(a, b)
        inside = any(abs(y - a) <= EDGE for x, y in k1) and any(abs(x - b) <= EDGE for x, y in k1)
        whole = [s for s in sentences if s['s'] < b and s['e'] > a and s.get('i1') is not None and words and
                 all(a - EDGE <= words[i]['s'] and words[i]['e'] <= b + EDGE for i in range(s['i0'], min(s['i1'] + 1, len(words))))]
        left = None
        if not ws:
            before = [w for w in words if w['e'] <= a + EDGE]
            after = [w for w in words if w['s'] >= b - EDGE]
            if before and after:
                left = round(max(0.0, (after[0]['s'] - before[-1]['e']) - (b - a)), 2)
        more.append({'a': round(a, 3), 'b': round(b, 3), 'seconds': round(b - a, 2), 'line': ln,
                     'text': ' '.join(w['w'] for w in ws), 'kind': 'words' if ws else ('pause' if inside else 'tighter'),
                     'lines': [f"L{s['n']}" for s in whole], 'left': left,
                     'at': mapper.where(a - 1e-3, 0.0) or mapper.where(b + 1e-3, 0.0)})
    return back, more


def zoom_of(it):
    z = num((it.get('props') or {}).get('ZoomX'))
    return z if z is not None else 1.0


def compare_zooms(s0, s1, fps0, fps1):
    out = []
    for s in s0:
        it = s['item']
        best = None
        for t in s1:
            ov = min(s['b'], t['b']) - max(s['a'], t['a'])
            if ov >= 0.5 * (s['b'] - s['a']):
                key = (-round(ov, 2), abs(t['rec'] / fps1 - s['rec'] / fps0))
                if best is None or key < best[0]:
                    best = (key, t)
        if not best:
            continue
        z0, z1 = zoom_of(it), zoom_of(best[1]['item'])
        kind = it.get('zoom') or (None if z0 <= ZOOM_OFF else 'jump' if z0 < 1.1 else 'punch')
        change = None
        if z0 > ZOOM_OFF and z1 <= ZOOM_OFF:
            change = 'off'
        elif z0 <= ZOOM_OFF and z1 > ZOOM_ON:
            change = 'added'
        elif z0 > ZOOM_OFF and z1 > ZOOM_OFF and abs(z1 - z0) >= ZOOM_STEP:
            change = 'changed'
        out.append({'kind': kind, 'z0': round(z0, 3), 'z1': round(z1, 3), 'change': change,
                    'at': round(best[1]['rec'] / fps1, 2), 'seconds': round(s['dur'] / fps0, 2)})
    return out


def volume(it):
    for k, v in (it.get('props') or {}).items():
        if re.search(r'volume|gain|level', k, re.I) and num(v) is not None:
            return num(v)
    return None


def box(it):
    p = it.get('props') or {}
    return num(p.get('ZoomX')) or 1.0, num(p.get('Pan')) or 0.0, num(p.get('Tilt')) or 0.0


def compare_clips(v0, v1, mapper, fps0, fps1, width, height):
    """Every clip that isn't your recording: kept, changed, deleted, swapped; and yours."""
    def key(it):
        return norm(it['path']) if it['path'] else 'text:' + str(it.get('text') or it['name'])
    left = [it for it in v1]
    pairs = []
    for kind in ('video', 'audio'):
        a_list = [it for it in v0 if it['kind'] == kind]
        b_list = [it for it in v1 if it['kind'] == kind]
        by = {}
        for b in b_list:
            by.setdefault(key(b), []).append(b)
        cands = []
        for a in a_list:
            same = by.get(key(a), [])
            for b in same:
                cost = abs(b['rec'] / fps1 - mapper(a['rec']) / fps1)
                only = len(same) == 1 and sum(1 for x in a_list if key(x) == key(a)) == 1
                if cost <= PAIR_S or only:
                    cands.append((cost, id(a), id(b), a, b))
        used_a, used_b = set(), set()
        for cost, ia, ib, a, b in sorted(cands, key=lambda c: c[0]):
            if ia in used_a or ib in used_b:
                continue
            used_a.add(ia)
            used_b.add(ib)
            pairs.append((a, b))
    paired_a = {id(a) for a, _ in pairs}
    paired_b = {id(b) for _, b in pairs}
    deleted = [a for a in v0 if id(a) not in paired_a]
    added = [b for b in left if id(b) not in paired_b]
    changes = []

    def at(b):
        return round(b['rec'] / fps1, 2)

    for a, b in pairs:
        cat = a['cat']
        base = {'cat': cat, 'label': a.get('label') or a['name'], 'at': at(b), 'layout': a.get('layout'),
                'mood': a.get('mood'), 'track': a['track']}
        if not b['enabled'] and a['enabled']:
            changes.append({**base, 'change': 'off'})
            continue
        shift = (b['rec'] - mapper(a['rec'])) / fps1
        if abs(shift) >= MOVE_S.get(cat, MOVE_DEFAULT):
            changes.append({**base, 'change': 'moved', 'seconds': round(shift, 2)})
        d0, d1 = a['dur'] / fps0, b['dur'] / fps1
        if abs(d1 - d0) >= max(DUR_S, DUR_PART * d0):
            changes.append({**base, 'change': 'longer' if d1 > d0 else 'shorter', 'from': round(d0, 2), 'to': round(d1, 2)})
        if a['kind'] == 'video' and a['path'] and Path(a['path']).suffix.lower() not in IMAGE_EXT:
            cf = a['fps'] or b['fps'] or fps0
            if abs(b['src'] - a['src']) / cf >= SLIP_S:
                changes.append({**base, 'change': 'another moment', 'seconds': round((b['src'] - a['src']) / cf, 2)})
        if a['kind'] == 'video':
            (z0, x0, y0), (z1, x1, y1) = box(a), box(b)
            full0 = z0 >= 0.97 and abs(x0) < 0.05 * width and abs(y0) < 0.05 * height
            full1 = z1 >= 0.97 and abs(x1) < 0.05 * width and abs(y1) < 0.05 * height
            if full1 and not full0:
                changes.append({**base, 'change': 'full screen'})
            elif full0 and not full1:
                changes.append({**base, 'change': 'smaller'})
            elif abs(z1 - z0) >= 0.05 or abs(x1 - x0) >= 0.05 * width or abs(y1 - y0) >= 0.05 * height:
                changes.append({**base, 'change': 'bigger' if z1 > z0 + 0.02 else 'smaller' if z1 < z0 - 0.02 else 'moved on screen'})
        else:
            g0, g1 = volume(a), volume(b)
            if g1 is not None and abs(g1 - (g0 or 0.0)) >= 1.0:
                changes.append({**base, 'change': 'louder' if g1 > (g0 or 0.0) else 'softer', 'db': round(g1 - (g0 or 0.0), 1)})
    swaps = []
    for a in sorted(deleted, key=lambda a: a['rec']):
        ea = mapper(a['rec'])
        eb = mapper(a['rec'] + a['dur'])
        best = None
        for b in added:
            if b['kind'] != a['kind'] or (b['kind'] == 'video' and not b['path'] and a['cat'] != 'text'):
                continue
            ov = min(eb, b['rec'] + b['dur']) - max(ea, b['rec'])
            if ov >= 0.5 * max(1, min(eb - ea, b['dur'])) and (best is None or ov > best[0]):
                best = (ov, b)
        if best:
            b = best[1]
            added.remove(b)
            swaps.append((a, b))
    for a, b in swaps:
        deleted.remove(a)
        changes.append({'cat': a['cat'], 'label': a.get('label') or a['name'], 'at': at(b), 'layout': a.get('layout'),
                        'mood': a.get('mood'), 'track': a['track'],
                        'change': 'filled' if a['cat'] == 'card' else 'swapped',
                        'with': b.get('text') or (Path(b['path']).name if b['path'] else b['name'])})
    gone = [{'cat': a['cat'], 'label': a.get('label') or a['name'], 'at': round(mapper(a['rec']) / fps1, 2),
             'layout': a.get('layout'), 'mood': a.get('mood'), 'track': a['track'], 'change': 'deleted'}
            for a in deleted]
    yours = [{'cat': b['cat'], 'at': at(b), 'track': b['track'], 'seconds': round(b['dur'] / fps1, 2),
              'what': b.get('text') or (Path(b['path']).name if b['path'] else b['name'])} for b in added]
    return changes + gone, yours, len(pairs)


# ---------------------------------------------------------------- the patterns

def _pct(x):
    return f'{x * 100:.0f} %'


def patterns(doc, v0_counts, removals):
    """The rules to offer: [{key, section, text (the rule), why (what you did), n, N}]. A rule's text has no brackets:
    rules.md keeps its origin in brackets after it."""
    out = []

    def add(key, section, text, why, n, N=None):
        out.append({'key': key, 'section': section, 'text': text, 'why': why, 'n': n, 'N': N})

    def cap(s):
        return s[0].upper() + s[1:]

    back, more = doc['cut']['back'], doc['cut']['more']
    nums = {k for s in back for k in s['removals']}
    by_kind = {}
    for r in removals:
        if not r.get('restored') and r.get('kind') != 'unsure-kept':
            by_kind.setdefault(r.get('kind'), []).append(r['num'])
    for kind, ks in sorted(by_kind.items(), key=lambda x: str(x[0])):
        n = sum(1 for k in ks if k in nums)
        if n >= 2 and n >= 0.5 * len(ks):
            what = KIND_WORDS.get(kind, f'what EditKaro calls "{kind}"')
            add(f'cut:keep:{kind}', 'Clean cut', f"Keep {what}: don't cut it", f'you put back {n} of {len(ks)}', n, len(ks))
    pauses = [s for s in more if s['kind'] == 'pause']
    if len(pauses) >= 3:
        lefts = [s['left'] for s in pauses if s['left'] is not None]
        add('cut:pauses', 'Clean cut',
            f'Cut the pauses shorter: about {statistics.median(lefts):.1f} s at most' if lefts else 'Cut the pauses shorter',
            f'you cut {len(pauses)} more pauses, about {statistics.mean(s["seconds"] for s in pauses):.1f} s each', len(pauses))
    tight = [s for s in more if s['kind'] == 'tighter']
    if len(tight) >= 3:
        add('cut:tighter', 'Clean cut', 'Cut closer to the words',
            f'you trimmed about {statistics.mean(s["seconds"] for s in tight):.2f} s more at {len(tight)} cuts', len(tight))
    room = [s for s in back if s['kind'] == 'room' and s['edge']]
    if len(room) >= 3:
        add('cut:room', 'Clean cut', 'Leave a little more room around the words at a cut',
            f'you added about {statistics.mean(s["seconds"] for s in room):.2f} s at {len(room)} cuts', len(room))
    small = {}
    for s in more:
        ws = re.findall(r"[\w']+", s['text'].lower())
        if s['kind'] == 'words' and 1 <= len(ws) <= 2:
            for w in ws:
                small[w] = small.get(w, 0) + 1
    for w, n in sorted(small.items(), key=lambda x: -x[1]):
        if n >= 2:
            add(f'cut:word:{w}', 'Clean cut', f'Cut "{w}" when it only fills a gap', f'you cut it {n} times', n)
    zs = doc['zooms']
    for kind, sec, words in (('punch', 'Polish', 'punch-in zooms'), ('jump', 'Clean cut', 'jump zooms between pieces')):
        mine = [z for z in zs if z['kind'] == kind]
        off = [z for z in mine if z['change'] == 'off']
        if len(off) >= (2 if kind == 'punch' else 3) and len(off) >= 0.5 * len(mine):
            add(f'zoom:off:{kind}', sec, f'No {words}' if len(off) == len(mine) else f'Fewer {words}',
                f'you took out {"all " + str(len(mine)) if len(off) == len(mine) else f"{len(off)} of {len(mine)}"}',
                len(off), len(mine))
        ch = [z for z in mine if z['change'] == 'changed']
        if len(ch) >= 3:
            up = [z for z in ch if z['z1'] > z['z0']]
            side = up if len(up) >= 0.75 * len(ch) else [z for z in ch if z['z1'] < z['z0']]
            if len(side) >= 0.75 * len(ch):
                add(f'zoom:size:{kind}', sec, f"{cap(words)} at about {_pct(statistics.median(z['z1'] for z in side))}",
                    f"EditKaro's were about {_pct(statistics.median(z['z0'] for z in side))}; you changed {len(side)}",
                    len(side))
    added = [z for z in zs if z['change'] == 'added']
    if len(added) >= 3:
        add('zoom:more', 'Polish', f'More zooms on your face, at about {_pct(statistics.median(z["z1"] for z in added))}',
            f'you added {len(added)}', len(added))
    ch = doc['clips']
    for cat, N in sorted((k, v) for k, v in v0_counts.items() if isinstance(k, str)):
        if cat in ('talk', 'card'):
            continue
        many, one = CAT_WORDS.get(cat, (cat, cat))
        sec = SECTION.get(cat, 'Polish')
        gone = [c for c in ch if c['cat'] == cat and c['change'] in ('deleted', 'off')]
        d = len(gone)
        if (cat in SINGLE and d >= 1) or (d >= 2 and d >= 0.5 * N):
            if cat in SINGLE and N == 1:
                add(f'del:{cat}', sec, f'No {one}', 'you took it out', d, N)
            else:
                add(f'del:{cat}', sec, f'No {many}' if d == N else f'Fewer {many}',
                    f'you deleted all {N}' if d == N else f'you deleted {d} of {N}', d, N)
        if cat == 'sound' and d < N:
            moods = {}
            for c in gone:
                if c.get('mood'):
                    moods.setdefault(c['mood'], []).append(c)
            for mood, g in sorted(moods.items()):
                total = v0_counts.get(('mood', mood), 0)
                if len(g) >= 2 and len(g) == total:
                    add(f'del:sound:{mood}', 'Polish', f'No "{mood}" sounds', f'you deleted all {total}', len(g), total)
        if cat == 'broll' and d < N:
            for layout, words in LAYOUT_WORDS.items():
                total = v0_counts.get(('layout', layout), 0)
                g = [c for c in gone if c.get('layout') == layout]
                if len(g) >= 2 and len(g) >= 0.5 * total:
                    add(f'del:broll:{layout}', sec, f'Fewer {words}', f'you deleted {len(g)} of {total}', len(g), total)
        moved = [c for c in ch if c['cat'] == cat and c['change'] == 'moved']
        if len(moved) >= 3:
            early = [c for c in moved if c['seconds'] < 0]
            later = [c for c in moved if c['seconds'] > 0]
            for side, how in ((early, 'earlier'), (later, 'later')):
                if len(side) >= 0.75 * len(moved):
                    m = statistics.median(abs(c['seconds']) for c in side)
                    add(f'move:{cat}:{how}', sec, f'{cap(many)} about {m:.2f} s {how}',
                        f'you moved {len(side)} of {N}', len(side), N)
        lens = [c for c in ch if c['cat'] == cat and c['change'] in ('longer', 'shorter')]
        if len(lens) >= 3:
            for how in ('shorter', 'longer'):
                side = [c for c in lens if c['change'] == how]
                if len(side) >= 0.75 * len(lens):
                    add(f'len:{cat}:{how}', sec,
                        f'{cap(many)} {how}: about {statistics.median(c["to"] for c in side):.1f} s',
                        f"EditKaro's were about {statistics.median(c['from'] for c in side):.1f} s; you changed "
                        f'{len(side)} of {N}', len(side), N)
        for change, text in (('full screen', 'full screen more often'), ('smaller', 'smaller, beside you')):
            cs = [c for c in ch if c['cat'] == cat and c['change'] == change]
            if len(cs) >= 2:
                add(f'box:{cat}:{change}', sec, f'{cap(many)} {text}', f'you changed {len(cs)} of {N}', len(cs), N)
        vols = [c for c in ch if c['cat'] == cat and c['change'] in ('louder', 'softer')]
        if vols and (len(vols) >= 2 or cat in SINGLE):
            for how in ('softer', 'louder'):
                side = [c for c in vols if c['change'] == how]
                if len(side) >= 0.75 * len(vols):
                    add(f'vol:{cat}:{how}', sec,
                        f'{cap(many)} about {abs(statistics.median(c["db"] for c in side)):.0f} dB {how}',
                        f'you changed {len(side)}', len(side))
    yours = {}
    for y in doc['yours']:
        yours.setdefault(y['cat'], []).append(y)
    for cat, ys in sorted(yours.items()):
        if cat == 'talk':
            continue
        many = CAT_WORDS.get(cat, (cat, cat))[0]
        names = ', '.join(f'"{y["what"]}"' for y in ys[:3]) + (' ...' if len(ys) > 3 else '')
        if cat == 'music':
            add('add:music', 'Polish', 'A music bed under your voice', f'you added {names}', len(ys))
        elif cat == 'text' and len(ys) >= 2:
            add('add:text', 'Polish', 'More text on screen', f'you typed {len(ys)} titles: {names}', len(ys))
        elif len(ys) >= 2:
            add(f'add:{cat}', SECTION.get(cat, 'Polish'), f'More {many}', f'you added {len(ys)} yourself: {names}', len(ys))
    return out


def once(doc):
    """The changes no rule covers: [(seconds in your v1, line)]."""
    out = []
    for s in doc['cut']['back']:
        if s['kind'] not in ('room',):
            what = f'"{s["text"]}"' if s['text'] else f'{s["seconds"]:.1f} s without words'
            out.append((s['at'], f'the cut: you put back {s["line"] + " " if s["line"] else ""}{what} '
                                 f'({s["kind"]}, {s["seconds"]:.1f} s)'))
    for s in doc['cut']['more']:
        if s['kind'] == 'words':
            whole = f' (the whole line{"s" if len(s["lines"]) > 1 else ""} {", ".join(s["lines"])})' if s['lines'] else ''
            out.append((s['at'], f'the cut: you cut {s["line"] + " " if s["line"] else ""}"{s["text"]}"{whole}'))
    for z in doc['zooms']:
        if z['change']:
            out.append((z['at'], f'zoom ({z["kind"] or "none"}): {_pct(z["z0"])} -> {_pct(z["z1"])}'))
    for c in doc['clips']:
        what = CAT_WORDS.get(c['cat'], (c['cat'], c['cat']))[1]
        extra = {'moved': lambda c: f' {abs(c["seconds"]):.2f} s {"earlier" if c["seconds"] < 0 else "later"}',
                 'longer': lambda c: f' ({c["from"]:.1f} -> {c["to"]:.1f} s)', 'shorter': lambda c: f' ({c["from"]:.1f} -> {c["to"]:.1f} s)',
                 'another moment': lambda c: f' ({c["seconds"]:+.1f} s into it)', 'swapped': lambda c: f' for "{c["with"]}"',
                 'filled': lambda c: f' with "{c["with"]}"', 'louder': lambda c: f' ({c["db"]:+.0f} dB)',
                 'softer': lambda c: f' ({c["db"]:+.0f} dB)'}.get(c['change'], lambda c: '')(c)
        out.append((c['at'], f'{what}: {c["change"]}{extra}: "{c["label"][:70]}"'))
    for y in doc['yours']:
        out.append((y['at'], f'yours: {CAT_WORDS.get(y["cat"], (y["cat"], y["cat"]))[1]} "{y["what"]}" ({y["seconds"]:.1f} s)'))
    for m in doc['markers']:
        out.append((m['at'], f'your note ({m.get("color") or "marker"}): {m.get("name") or ""} {m.get("note") or ""}'.strip()))
    return sorted(((a if a is not None else 0.0), t) for a, t in out)


# ---------------------------------------------------------------- the history (later videos say "also in")

def history():
    return load_json(history_file(), {}) or {}


def remember(project, proposals):
    h = history()
    h.setdefault('projects', {})[project] = {'at': datetime.datetime.now().isoformat(timespec='seconds'),
                                             'keys': {p['key']: p['text'] for p in proposals}}
    save_json(history_file(), h)


def also_in(key, project, h):
    return [n for n, v in (h.get('projects') or {}).items() if n != project and key in (v.get('keys') or {})]


# ---------------------------------------------------------------- learn

def learn(pdir, snapshot=None, test=False, quiet=False):
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json')
    plan = load_json(pdir / 'resolve' / 'edit.json')
    if not timeline or not plan:
        die(f'{pdir.name} has no Resolve files yet (python run.py export {pdir.name}): nothing to compare with')
    if snapshot:
        path = Path(os.path.expanduser(snapshot)).resolve()
        if not path.exists():
            die(f'no such file: {path}')
        data = read_snapshot(path)
    else:
        got = snapshots(pdir)
        if not got:
            die(f'no saved edit of {pdir.name} yet. In DaVinci Resolve, with your finished timeline open: Workspace > '
                f'Scripts > EditKaro save my edit; then run this again')
        path, data = got[0]
    edit = pdir / 'resolve' / 'edit.json'
    notes = []
    if edit.stat().st_mtime > path.stat().st_mtime + 1:
        notes.append('your saved edit is older than the last export: if you changed it since, save it again in Resolve')
    tls = [t for t in as_list(data.get('timelines')) if isinstance(t, dict)]
    v1 = next((t for t in tls if t.get('role') == 'v1'), None)
    v0 = next((t for t in tls if t.get('role') == 'v0'), None)
    if not v1:
        die(f'{path.name} holds no timeline of yours')
    project = load_json(pdir / 'project.json', {}) or {}
    rec = Recording(timeline, project.get('sources'))
    tl_fps = float(rate(timeline['fps']))
    fps1 = num(v1.get('fps')) or tl_fps
    items1 = snapshot_items(v1)
    if v0:
        items0, fps0, v0_from = snapshot_items(v0), num(v0.get('fps')) or tl_fps, v0.get('name')
        if abs(len(items0) - len(plan.get('clips') or [])) > max(3, 0.1 * len(plan.get('clips') or [])):
            notes.append(f'EditKaro\'s timeline in Resolve ({len(items0)} clips) is not the last export '
                         f'({len(plan.get("clips") or [])} clips): compared with the one in Resolve')
    else:
        items0, fps0, v0_from = plan_items(plan), tl_fps, 'the Resolve files (EditKaro\'s timeline was not in the project)'
    from .alongside import resolve_tracks
    from . import viewlearn
    second = resolve_tracks(timeline)                   # EK-029: the second recording's tracks
    seen = viewlearn.Views(timeline, plan, rec, pdir) if viewlearn.on(timeline) else None      # EK-035: who is on screen
    if second and not seen:
        items0, items1 = ([x for x in items if x['track'] not in second] for items in (items0, items1))
        notes.append('two recordings at once: which of the two is shown is not compared')
    voices = {norm(c['path']) for c in plan.get('clips') or [] if c.get('voice')}
    if v0:
        fixed = calibrate(items0, items1, plan)
        if fixed:
            notes.append(f'Resolve counts the clip frames of {len(fixed)} file(s) its own way: corrected from '
                         "EditKaro's timeline in Resolve")
    if seen:
        items0, items1 = seen.split(items0, items1, second)
    name_v0(items0, meanings(timeline), rec, fps0)
    talks = {norm(it['path']) for it in items0 if it['cat'] == 'talk' and it['path']}
    for it in items1:                                   # (the opening's black-and-white copies are his recording too)
        it['cat'] = 'talk' if it['kind'] == 'video' and norm(it['path']) in talks else guess(it, rec, fps1)
    for items in (items0, items1):
        drop = {id(x) for x in linked_sounds(items, rec, voices)}
        items[:] = [x for x in items if id(x) not in drop]
    s0, s1 = talk_spans(items0, rec, fps0), talk_spans(items1, rec, fps1)
    views = []
    if seen:
        seen.ready(fps0, fps1)
        views = seen.changes()
        # (a picture gone under the screen: its words are still there. Filled in both timelines, or what EditKaro did itself would look like his)
        s0, s1 = (sorted(s + seen.holes(s, mine), key=lambda x: x['rec']) for s, mine in ((s0, False), (s1, True)))
    mapper = Mapper(s0, fps0, s1, fps1)
    words = load_json(pdir / 'transcript' / 'words.json') or []
    sentences = load_json(pdir / 'transcript' / 'sentences.json') or []
    removals = load_json(pdir / 'removals.json') or []
    back, more = compare_cut(s0, s1, words, sentences, removals, fps0, mapper)
    told = (seen.own | seen.boxes()) if seen else set()  # (told as a change of who is on screen: not a second time)
    zooms = compare_zooms(s0, [s for s in s1 if id(s['item']) not in told], fps0, fps1)
    o0 = [x for x in items0 if x['cat'] != 'talk']
    o1 = [x for x in items1 if x['cat'] != 'talk' and id(x) not in told]
    media_fps = {norm(m['path']): float(rate(m['fps'])) for m in timeline['media'].values() if m.get('fps') and m.get('path')}
    for it in o0 + o1:
        it['fps'] = it['fps'] or media_fps.get(norm(it['path']))
    clips, yours, n_pairs = compare_clips(o0, o1, mapper, fps0, fps1, timeline['width'], timeline['height'])
    m0 = {(int(m['frame']), str(m['name'])) for m in plan.get('markers') or []}
    def frame(m, tl):                                   # from the timeline's start (a Resolve that counts from 01:00:00:00 too)
        f, start = num(m.get('frame')) or 0, num((tl or {}).get('start')) or 0
        return f - start if start and f >= start and f >= (num((tl or {}).get('end')) or 0) - start else f
    if v0:
        m0 = {(int(frame(m, v0)), str(m.get('name'))) for m in as_list(v0.get('markers')) if isinstance(m, dict)}
    markers = [{'at': round(frame(m, v1) / fps1, 2), 'color': m.get('color'), 'name': m.get('name'), 'note': m.get('note')}
               for m in as_list(v1.get('markers')) if isinstance(m, dict)
               and not any(abs(f - frame(m, v1)) <= 1 and n == str(m.get('name')) for f, n in m0)]
    counts = {}
    for x in o0:
        counts[x['cat']] = counts.get(x['cat'], 0) + 1
        if x.get('mood'):
            counts[('mood', x['mood'])] = counts.get(('mood', x['mood']), 0) + 1
        if x.get('layout'):
            counts[('layout', x['layout'])] = counts.get(('layout', x['layout']), 0) + 1
    doc = {'project': pdir.name, 'made': datetime.datetime.now().isoformat(timespec='seconds'), 'test': bool(test),
           'snapshot': str(path), 'saved': data.get('made'), 'resolve': data.get('resolve'), 'v1': v1.get('name'),
           'v0': v0_from, 'notes': notes, 'cut': {'back': back, 'more': more}, 'zooms': zooms, 'clips': clips,
           'yours': yours, 'markers': markers, 'kept_clips': n_pairs, 'views': views}
    plain = {k: v for k, v in counts.items() if isinstance(k, str)}
    props = patterns(doc, counts, removals)
    h = history()
    for k, p in enumerate(props, 1):
        p['num'] = k
        p['also_in'] = [] if test else also_in(p['key'], pdir.name, h)
    doc['proposals'] = props
    doc['counts'] = plain
    doc['once'] = [{'at': a, 'what': t} for a, t in once(doc)]
    out = out_dir(pdir, test)
    out.mkdir(parents=True, exist_ok=True)
    save_json(out / 'changes.json', doc)
    text = report(doc)
    (out / 'learn.txt').write_text(text + '\n', encoding='utf-8')
    if not test:
        remember(pdir.name, props)
    if not quiet:
        print(text)
        print(f'\n   (all of it: {out / "changes.json"})')
    kept = findings.collect_safe(pdir)                   # 2.1.0: what he changed is kept as findings (the test video's
                                                         # too, marked: its changes.json is in the learn-parked folder)
    if kept and kept[0] and views and not quiet:
        offer = rulefacts.view_offers_line()             # EK-035
        print(f'   {offer}' if offer else "   (who is on screen: a rule is offered at the third place or in the second video, never from one change)")
    from . import queries
    queries.mark_final_safe(pdir)                        # 011 phase 5: the searches whose clip is still in his edit
    return doc


def summary_lines(doc):
    back, more = doc['cut']['back'], doc['cut']['more']
    out = []
    if back or more:
        words = [s for s in more if s['kind'] == 'words']
        out.append(f"the cut: you put back {len(back)} stretch{'es' if len(back) != 1 else ''} "
                   f"({sum(s['seconds'] for s in back):.1f} s) and cut {len(more)} more "
                   f"({sum(s['seconds'] for s in more):.1f} s: {len(words)} with words, {len(more) - len(words)} pauses or edges)")
    zc = [z for z in doc['zooms'] if z['change']]
    if zc:
        out.append('zooms on your face: ' + ', '.join(f"{sum(1 for z in zc if z['change'] == c)} {w}" for c, w in
                                                       (('off', 'taken out'), ('added', 'added'), ('changed', 'changed'))
                                                       if any(z['change'] == c for z in zc)))
    cats = {}
    for c in doc['clips']:
        cats.setdefault(c['cat'], {}).setdefault(c['change'], 0)
        cats[c['cat']][c['change']] += 1
    for cat, chs in sorted(cats.items()):
        many = CAT_WORDS.get(cat, (cat, cat))[0]
        out.append(f'{many}: ' + ', '.join(f'{n} {ch}' for ch, n in sorted(chs.items(), key=lambda x: -x[1])))
    if doc['yours']:
        ys = {}
        for y in doc['yours']:
            ys[y['cat']] = ys.get(y['cat'], 0) + 1
        out.append('you added: ' + ', '.join(f'{n} {CAT_WORDS.get(c, (c, c))[1 if n == 1 else 0]}' for c, n in ys.items()))
    if doc['markers']:
        out.append(f"your notes in Resolve (markers): {len(doc['markers'])}")
    return out


def report(doc):
    head = [f"What you changed in Resolve: {doc['project']}" + ('  (the test video: kept aside)' if doc['test'] else ''),
            f"   your timeline \"{doc['v1']}\" (saved {str(doc.get('saved') or '?').replace('T', ' ')[:16]}) against "
            f"EditKaro's \"{doc['v0']}\""]
    from . import viewlearn
    head += [f'   ! {n}' for n in doc['notes'] + viewlearn.warnings(doc)]
    lines, views = summary_lines(doc), viewlearn.lines_of(doc)
    if not lines and not views:
        return '\n'.join(head + ['   You changed nothing EditKaro can see: nothing to learn this time.'])
    out = head + [f'   {ln}' for ln in lines] + (['', *views] if views else [])
    props = doc['proposals']
    where = 'to the rules kept aside until after the test' if doc['test'] else 'to rules.md'
    if props:
        out += ['', f"Rules to offer (Claude asks you about each one; only your yes adds it, {where}):"]
        for p in props:
            also = f"   also in: {', '.join(p['also_in'])}" if p['also_in'] else ''
            out.append(f"   {p['num']}. [{p['section']}] {p['text']}  ({p['why']}){also}")
        out.append(f"   (your yes: python run.py learn {doc['project']} --add {'1' if len(props) == 1 else '1,2'}; "
                   'one in your own words: --add 1 --as "...")')
    else:
        out += ['', 'No rule to offer: no change came back often enough (each is listed below).']
    rest = doc['once']
    if rest:
        out += ['', f'Change by change (in your v1; never a rule by itself){"" if len(rest) <= ONCE_SHOWN else f", the first {ONCE_SHOWN} of {len(rest)}"}:']
        out += [f"   {fmt_ts(x['at']):>8}  {x['what']}" for x in rest[:ONCE_SHOWN]]
    return '\n'.join(out)


# ---------------------------------------------------------------- the rules he says yes to

def latest(pdir):
    """The newest comparison of this project: (doc, test?)."""
    got = [(load_json(d / 'changes.json'), d) for d in (out_dir(pdir), out_dir(pdir, True)) if (d / 'changes.json').exists()]
    got = [(doc, d) for doc, d in got if doc]
    if not got:
        die(f'nothing learned from {Path(pdir).name} yet: python run.py learn {Path(pdir).name}')
    doc, _ = max(got, key=lambda x: x[0].get('made') or '')
    return doc


def add(pdir, which, words=None, park=False):
    from . import studio
    doc = latest(pdir)
    props = {p['num']: p for p in doc.get('proposals') or []}
    try:
        nums = [int(x) for x in str(which).replace(' ', '').split(',') if x]
    except ValueError:
        die('--add takes rule numbers from learn.txt, like 2 or 1,3')
    bad = [n for n in nums if n not in props]
    if bad:
        die(f"no rule {', '.join(map(str, bad))} in the last comparison of {doc['project']} (there are {len(props)})")
    if words and len(nums) != 1:
        die('--as goes with one rule: --add 2 --as "..."')
    parked = park or doc.get('test')
    path = parked_rules() if parked else studio.RULES
    if parked:
        path.parent.mkdir(parents=True, exist_ok=True)
    out = []
    for n in nums:
        p = props[n]
        origin = (f"learned from your edit of {doc['project']} in Resolve: {p.get('why', '')}"
                  + (f"; offered as: {p['text']}" if words else ''))
        num_ = studio.add_rule(words or p['text'], p['section'], origin, path=path, head=PARKED_HEAD if parked else None)
        out.append(num_)
        if not parked:
            try:                                          # 011 phase 2: the rule's record (reach: every video until said)
                rulefacts.note_new(num_, evidence=origin)
            except Exception:                             # noqa: BLE001 (the rule is written; its record can wait)
                pass
        print(f"-> R{num_} [{p['section']}] {words or p['text']}" + ('  (kept aside until after the test)' if parked else ''))
    print(f'   in {path}')
    return out


def show_parked():
    from . import studio
    rules = [r for r in studio.read_rules(parked_rules()) if not r['retired']]
    if not rules:
        print('-> no rules kept aside')
        return rules
    print(f'-> {len(rules)} rule(s) kept aside (not used until moved: python run.py learn --unpark all):')
    for r in rules:
        print(f"   R{r['num']} [{r['section']}] {r['text']}  ({r['origin']})")
    return rules


def unpark(which):
    from . import studio
    rules = [r for r in studio.read_rules(parked_rules()) if not r['retired']]
    pick = rules if str(which) == 'all' else [r for r in rules if str(r['num']) in str(which).replace(' ', '').split(',')]
    if not pick:
        die('no such rule kept aside (python run.py learn --parked lists them)')
    for r in pick:
        n = studio.add_rule(r['text'], r['section'], f"kept aside from {r['origin']}", path=studio.RULES)
        print(f"-> R{n} [{r['section']}] {r['text']}  (now in rules.md)")
    rest = [r for r in rules if r not in pick]
    studio.write_rules(rest, parked_rules(), head=PARKED_HEAD)
    return pick


def asked(pdir, words, at=None, stage=None, kind=None):
    """2.1.0 (the owner, 2026-12-14: the changes he asks for after the edit "you would keep that in your file which you
    have designed for my personalized settings, which will not go on GitHub, and that you will use to learn"): one
    change he asked for in the chat, with the line it was about, into studio/corrections.jsonl (output/ is never
    uploaded), where the learning round reads it with his studio corrections. at: "L34", "Beat 7" (of the storyboard
    before B-roll when the stage says "first" or "before", else of the final storyboard), a time of the edit
    ("3:10"), or nothing. -> the record."""
    import json
    from .common import load_json
    from .edits import parse_time
    from .studio import _lines, line_at
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json', {}) or {}
    lid, say, t = None, '', None
    a = str(at or '').strip()
    m = re.match(r'(?i)^(place|beat)\s*(\d+)$', a)
    if re.match(r'(?i)^L\d+$', a):
        lid = a.upper()
        ln = _lines(pdir).get(lid)
        ws = load_json(pdir / 'transcript' / 'words.json', []) or []
        say = ' '.join(w['w'] for w in ws[ln['i0']:ln['i1'] + 1])[:160] if ln and ws else ''
    elif m:
        sd = pdir / 'storyboard'
        early = m.group(1).lower() == 'place' or re.search(r'(?i)first|before', str(stage or '')) \
            or not (sd / 'beats.json').exists()
        got = load_json(sd / ('first.json' if early else 'beats.json'), {}) or {}
        p = next((p for p in got.get('beats') or [] if p.get('n') == int(m.group(2))), None)
        if p:
            t, lid, say = p.get('t'), p.get('line'), str(p.get('words') or '')[:160]
    elif a:
        t = parse_time(a)
        if timeline:
            lid, say = line_at(pdir, timeline, t)
    rec = {'when': datetime.datetime.now().isoformat(timespec='seconds'), 'project': pdir.name, 'kind': 'asked',
           'action': stage or 'asked', 'target': a or None, 'to': str(words).strip(), 'had': {},
           'context': {'line': lid, 'say': say, **({'t': t} if t is not None else {})}}
    if kind:                                             # 2.1.0 (vision 011): the kind of finding, picked by Claude
        rec['finding_kind'] = kind
    (pdir / 'studio').mkdir(parents=True, exist_ok=True)
    with open(pdir / 'studio' / 'corrections.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print(f"-> kept for learning: \"{rec['to'][:80]}\"" + (f" ({a}{', ' + lid if lid and lid != a else ''})" if a else ''))
    findings.collect_safe(pdir)
    return rec


def main():
    ap = argparse.ArgumentParser(prog='run.py learn', description=__doc__.split('\n\n')[0])
    ap.add_argument('project', nargs='?')
    ap.add_argument('--test', action='store_true', help='the test video: its rules kept aside, nothing in the history')
    ap.add_argument('--snapshot', help='a saved edit (.setting) of your choosing')
    ap.add_argument('--add', help='the rules you said yes to, by number (1,3)')
    ap.add_argument('--as', dest='words', help='with --add: one rule in your own words')
    ap.add_argument('--park', action='store_true', help='with --add: keep it aside instead of rules.md')
    ap.add_argument('--parked', action='store_true', help='the rules kept aside')
    ap.add_argument('--unpark', help='rules kept aside into rules.md: a number, 1,3 or all')
    ap.add_argument('--asked', metavar='WORDS', help='2.1.0: a change he asked for in the chat, kept for learning')
    ap.add_argument('--at', help='with --asked: "L34", "Beat 7" (with --stage "first storyboard": of the storyboard '
                                 'before B-roll) or a time of the edit ("3:10")')
    ap.add_argument('--stage', choices=('plan', 'first storyboard', 'storyboard', 'after resolve'),
                    help='with --asked: when he asked')
    ap.add_argument('--findings', action='store_true',
                    help='2.1.0: what was found in the videos, by kind (with a project: its files are read in first)')
    ap.add_argument('--progress', action='store_true', help='2.1.0: the measures, video by video')
    ap.add_argument('--kind', help='with --findings: only this kind; with --asked: the kind of finding it is (the list: '
                                   'editkaro/findings.py)')
    ap.add_argument('--person', help='with --findings: only findings that name this person or film')
    ap.add_argument('--rules', action='store_true',
                    help='2.1.0: the rules with their reach and record, and the rules to offer from patterns')
    ap.add_argument('--yes', metavar='N', help='with --rules: your yes to offer N (with --as: in your words)')
    ap.add_argument('--no', metavar='N', help='with --rules: your no to offer N (never offered again)')
    ap.add_argument('--keep', type=int, metavar='R', help='with --rules: keep rule R as it is (after an offer to change it)')
    ap.add_argument('--change', type=int, metavar='R', help='with --rules: a better rule in rule R\'s place (--as, --reach)')
    ap.add_argument('--retire', type=int, metavar='R', help='with --rules: retire rule R (--why); it stays listed')
    ap.add_argument('--link', type=int, metavar='R', help='with --rules: give an older rule a record (--kind, --reach)')
    ap.add_argument('--reach', help='with --change or --link: every video, kind:review, subject:Hanuman, project:name')
    ap.add_argument('--why', default='', help='with --retire, --against: why')
    ap.add_argument('--against', type=int, metavar='R', help='with a project: this video went against rule R')
    ap.add_argument('--section', help='with --yes: Clean cut, B-roll and GIFs or Polish')
    ap.add_argument('--forget', action='store_true', help='with a name: take a made-up video (a test, a demo) out of the '
                                                          'findings; never one whose folder is in output/')
    ap.add_argument('--release-test', action='store_true', help="the test video's findings may count towards patterns")
    ap.add_argument('--hold-test', action='store_true', help="the test video's findings do not count (the default)")
    a = ap.parse_args()
    if a.forget:
        if not a.project:
            die('--forget needs the name of the made-up video: python run.py learn <name> --forget')
        n = findings.forget(a.project)
        print(f'-> {a.project}: {n} findings taken out (a copy of the library was made first)')
        return
    if a.release_test or a.hold_test:
        rulefacts.set_released(a.release_test)
        print("-> the test video's findings " + ('now count towards patterns' if a.release_test else 'are left out of patterns'))
        return
    if a.rules:
        try:
            if a.yes:
                n = rulefacts.accept(a.yes, a.words, a.section)
                print(f'-> R{n} added to rules.md (and its record kept)' + ('. The next video it speaks for follows it by itself; the '
                      f'storyboard says "(your rule R{n})"' if rulefacts.followed(n) else ''))
            elif a.no:
                rulefacts.decline(a.no)
                print('-> left out; it will not be offered again')
            elif a.keep:
                rulefacts.keep(a.keep)
                print(f'-> R{a.keep} stays as it is')
            elif a.change:
                if not a.words:
                    die('--change R needs the better rule: --as "..."')
                had = rulefacts.followed(a.change)
                n = rulefacts.change(a.change, a.words, a.reach, a.why or 'changed')
                print(f'-> R{n} written; R{a.change} retired (changed to R{n})' + ('. Code had followed the old one by itself; the new words '
                      'only Claude can read, so Claude will watch for it' if had and not rulefacts.followed(n) else ''))
            elif a.retire:
                rulefacts.retire(a.retire, a.why or 'you changed your mind')
                print(f'-> R{a.retire} retired (kept in rules.md, listed with why)')
            elif a.link:
                if not a.kind:
                    die('--link R needs --kind <the kind of mistake it is about>')
                rulefacts.link(a.link, a.kind, a.reach or rulefacts.EVERY)
                print(f'-> R{a.link} has a record now')
        except rulefacts.RuleError as e:
            die(str(e))
        print(rulefacts.report())
        return
    if a.against:
        if not a.project:
            ap.error('which project? python run.py learn <project> --against R')
        try:
            rulefacts.vote(project_dir(a.project).name, a.against, a.why)
        except rulefacts.RuleError as e:
            die(str(e))
        print(f'-> noted: {a.project} went against R{a.against}')
        return
    if a.progress:
        print(findings.progress_text())
        return
    if a.findings:
        if a.project:
            n, new = findings.collect(project_dir(a.project))
            print(f'-> {a.project}: {n} findings read in ({new} new)')
        print(findings.report(a.kind, a.person, project_dir(a.project).name if a.project else None))
        return
    if a.parked:
        show_parked()
        return
    if a.unpark:
        unpark(a.unpark)
        return
    if not a.project:
        ap.error('which project? python run.py learn <project>')
    pdir = project_dir(a.project)
    if a.asked:
        asked(pdir, a.asked, a.at, a.stage, a.kind)
        return
    if a.add:
        add(pdir, a.add, a.words, park=a.park or a.test)
        return
    learn(pdir, a.snapshot, test=a.test)


if __name__ == '__main__':
    main()
