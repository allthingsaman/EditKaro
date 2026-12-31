"""The views of a gaming video (EK-028 phase 2): the game, his face large, the game closer.

  the game          with his webcam where it is: the normal picture, nothing to plan
  his face large    1 to 3 seconds, only where he really reacts (a laugh, a shock, right after a fail, both fists up), about
                    twice a minute at most, never before the fail's title was read; a line of the game's characters stays
                    sharp under his face (`letters`), and where his face would cover it, it stays small
  the game closer   120 to 150 % on what he talks about ("zooms" in polish.json with "where"); his webcam stays as it is

Who decides: code measures his reactions (`gaming.find`) and finds the seconds for each (`moments`); Claude looks at them
(game/faces.jpg) and answers every one in polish.json, "faces": {"F01": "large", "F02": "no"}. A made-up reaction is worse
than a missed one, so an answer that is missing stops `polish --check`. What he asks for himself: "F02": "asked", or a
place of his own, "H1": {"anchor": {"line": "L6", "say": "..."}, "s": 2}.

How it is laid (`lay`, called by `polish --build`), so that he can change it in Resolve:
  V1  the recording, untouched (a closer game is Resolve's own zoom)
  V2  a blurred, darker copy of the game, his webcam taken out of it ("F01 behind")
  V3  "Attempt 3" when he tries again after a fail
  V5  his webcam alone, see-through around it: large in the middle ("F01 face"), or as it was while the game is closer
      ("Z1 webcam"): a clip he can move, make smaller or delete
EK-030: mostly his face gets large another way, as edited gaming videos do it: the whole picture moves to his webcam ("glide",
"jump", "creep": facemoves.py), one clip on V2 ("F01"). The big one in the middle ("large") stays for the strongest one or two
(settings "gaming_face_moves": "large" = only that one, as before). A clear smile that is no reaction yet is a "maybe" (M01 ...):
the storyboard offers it with a button.
A webcam of 320 pixels is soft when it is large, so it gets at most half the picture's height (settings "gaming_face_size").
"""
import hashlib
import json
import math
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import facemoves as fm, gaming, viewrules
from .common import fmt_ts, load_json, own_where, rate, rebuild_all, save_json, settings

FACE_SIZE = 0.5                   # his face large: this share of the picture's height ...
FACE_CROP = 1.25                  # ... and this much closer inside the webcam (its own coloured ring falls away)
LONGEST, SHORTEST = 3.0, 1.0      # seconds
BEFORE, AFTER = 0.25, 0.35        # it comes this long before the grin starts and stays this long after it
PER_MIN, APART_S = 2, 8.0         # at most this many in any minute, at least this far apart
TITLE_S = 1.0                     # a fail screen's title is seen this long before his face covers it
NEAR_S, NEAR_FPS = 3.5, 4         # the game's words are read this often, this long around a reaction
LINE_GAP = 0.012                  # a line this far (a share of the height) under his large face can be read
WORD_A, WORD_B = 0.3, 0.4         # a story line seen on one of these pictures was there this long before and after
POP_S = 0.12                      # it grows in this fast, and then slowly on: PUSH closer by the end
PUSH = 0.03
GLOW = 0.045                      # a round webcam's ring glows this far outside it (a share of its width)
DARK = 0.72                       # the blurred game behind it, this bright
ZOOM = (1.2, 1.5)                 # the game closer
ZOOM_DEFAULT = 1.3
TRY_TEXT_S = 2.5                  # "Attempt 3" stays this long
LOADS_S = 8.0                     # a black picture that begins this soon after a fail belongs to it: the next try starts after it
AGAIN_S = 240.0                   # a task seen before a fail and again within this long after it: he tries it again
SOUNDS_PER_MIN, SOUND_LOWER_DB = 1, 5.0   # few and quiet: the game has its own
FILL_S = 20.0                     # a still of the game at least this often on the storyboard
KIND_WORDS = {'laugh': 'you laugh', 'shock': 'a shock', 'fail': 'right after the fail', 'cheer': 'both hands up',
              'asked': 'you asked for it', 'own': 'a strong moment', 'smile': 'a smile', 'dry': 'a dry line, in black and white'}
MAYBE_SAY = 'Make my face large here'         # what the button of a "maybe" writes in the feedback box


def on(timeline):
    return bool((timeline or {}).get('gaming'))


def zoom_span(look=None):
    """(least, most, the usual one) of a closer game: ZOOM, wide enough for what his gaming card says."""
    s = float((look or {}).get('zoom_scale', ZOOM_DEFAULT))
    return min(ZOOM[0], s), max(ZOOM[1], s), s


def sounds_per_min(timeline, cfg, default):
    """The cap on sound effects a minute: 1 in a gaming video, where the game has its own (settings "sounds_per_min" when lower)."""
    cap = float(cfg.get('sounds_per_min', default) or 0)
    return min(cap, SOUNDS_PER_MIN) if on(timeline) and cap > 0 else cap


def moves(cfg=None):
    """Does the picture move to his webcam (EK-030), or is his face only ever the big one in the middle, as before?"""
    return fm.on(settings() if cfg is None else cfg)


def face_views(timeline):
    """The clips that show his face large: the big one (V5), the moved picture (V2)."""
    tr = timeline['tracks']
    return sorted([it for it in tr.get('V5') or [] if it.get('view') and str(it['view'])[:1] != 'Z']
                  + [it for it in tr.get('V2') or [] if it.get('view') and it.get('move')], key=lambda it: it['rec_f'])


def centres(timeline):
    """{V1 index: (cx, cy)}: where he is in every piece: his webcam (what is drawn stays away from it)."""
    cam = timeline['gaming'].get('webcam')
    at = ((cam['x'] + cam['w'] / 2) / timeline['width'], (cam['y'] + cam['h'] / 2) / timeline['height']) if cam else None
    return {k: at for k in range(len(timeline['tracks']['V1']))}


def broll_tracks(timeline):
    """The tracks with only the B-roll on V2 (the blurred game behind his face is no clip anybody chose)."""
    tr = timeline['tracks']
    return {**tr, 'V2': [it for it in tr.get('V2') or [] if not it.get('view')]} if on(timeline) else tr


def plain(timeline):
    """The same timeline with only the B-roll on V2 (for what counts, measures or lists clips)."""
    return {**timeline, 'tracks': broll_tracks(timeline)} if on(timeline) else timeline


# ---------------------------------------------------------------- the seconds for his face

def near_words(pdir, project, spans, name='near.json', around=NEAR_S):
    """[(recording second, [the lines there], fail title or None, [the lines' boxes])] read NEAR_FPS times a second in and around
    every (a, b) of the recording. Each stretch is read once and kept in game/<name>: one moved zoom reads its own seconds again,
    not everybody's. (Until 31 Dec 2026 all three kinds of stretches were written into one file and threw each other out: every
    `polish --check` read a minute of pictures twice.)"""
    from . import gamescan
    scan = gamescan.fresh(pdir, 'scan.json')
    path = Path(pdir) / 'game' / name
    base = [gamescan.SCAN_V, scan and scan.get('key')]
    key = hashlib.md5(json.dumps([*base, [[round(v, 2) for v in s] for s in spans], around, NEAR_FPS]).encode()).hexdigest()
    old = load_json(path, {}) or {}
    if old.get('key') == key and 'rows' in old:          # (a file from before: as good as it was)
        return [tuple(r) for r in old['rows']]
    about = hashlib.md5(json.dumps([*base, around, NEAR_FPS, [[s['path'], s.get('size'), s['offset'], s['duration']] for s in project['sources']]], default=str).encode()).hexdigest()
    from .common import part_zero
    known = dict(old.get('spans') or {}) if old.get('about') == about else {}
    rows, seen, new = [], set(), False
    for a, b in spans:
        a, b = max(0.0, a - around), min(float(project['duration']) - 0.1, b + around)
        src = next((s for s in reversed(project['sources']) if a >= s['offset'] - 1e-6), project['sources'][0])
        b = min(b, float(src['offset']) + float(src['duration']) - 0.05)
        if b - a < 0.05:                                 # (it begins where its file ends: there is no picture to read)
            continue
        at = f'{a:.2f}-{b:.2f}'
        if at not in known:
            got = [[round(a + t, 2), gamescan.read_screen(img)] for t, img in _frames(src['path'], a - part_zero(src), b - a, NEAR_FPS, gamescan.W, gamescan.H)]
            if not got:                                  # (the recording can't be read: ask again next time)
                continue
            known[at], new = got, True
        for t, x in known[at]:
            if t not in seen:
                seen.add(t)
                rows.append((t, dict(x)))
    if new:
        save_json(path, {'about': about, 'spans': known})
    gamescan.short_lines([x for _, x in rows], [x for _, _, x in scan['shows']] if scan else ())
    return [(t, x.get('sub') or [], x.get('fail'), x.get('at') or []) for t, x in sorted(rows, key=lambda x: x[0])]


def _frames(path, start, length, fps, w, h):
    """(seconds from start, picture) `fps` times a second."""
    size = w * h * 3
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, start):.3f}', '-i', str(path), '-t', f'{length:.3f}', '-vf',
                          f'fps={fps},scale={w}:{h}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    k = 0
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield k / fps, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
        k += 1
    p.stdout.close()
    p.wait()


def story_rows(scan, rows):
    """[(recording second, [(line, box or None)])] of what the characters say: the rows of `near_words` without the tasks."""
    from . import gamecut
    tasks = [ln for _, ln in gamecut.screen_lines(scan['shows'])[1]] if scan else []
    out = [(r[0], [(ln, (r[3] if len(r) > 3 else [])[k:k + 1] or [None]) for k, ln in enumerate(r[1])
                   if not any(gamecut.alike(ln, x) for x in tasks)]) for r in rows]
    return [(t, [(ln, b[0]) for ln, b in lines]) for t, lines in out if lines]


def readable(cam, W, H, cfg=None):
    """box -> True when a line there stays clear of his large face (then it is kept sharp under it)."""
    if not cam:
        return lambda box: False
    w, h = face_size(cam, W, H, cfg)
    x, y = (0.5 + PUSH) * w * 1.04 / W, (0.5 + PUSH) * h * 1.04 / H + LINE_GAP
    return lambda box: bool(box) and (box[1] >= 0.5 + y or box[3] <= 0.5 - y or box[0] >= 0.5 + x or box[2] <= 0.5 - x)


def closed(scan, rows, clear=lambda box: False):
    """[(a, b, why)] in recording seconds where his face never comes large: a line of the game's story it would cover (clear(box)
    False), a fail's title."""
    from . import gamecut
    out = [(t - WORD_A, t + WORD_B, 'story') for t, lines in story_rows(scan, rows) if not all(clear(b) for _, b in lines)]
    out += [(t - gamecut.STORY_BEFORE, t + gamecut.STORY_AFTER, 'story') for t, _ in gamecut.screen_lines(scan['shows'])[0]
            if not rows or not any(abs(t - r[0]) < 1.0 for r in rows)] if scan else []
    titles = [r[0] for r in rows if r[2]] + ([a for a, _, _ in gamecut.fails(scan)] if scan else [])
    first = []
    for t in sorted(titles):                            # (a title that stays is read once, at its start)
        if not first or t - first[-1][1] > 6.0:
            first.append([t, t])
        first[-1][1] = t
    return sorted(out + [(a - 0.3, a + TITLE_S, 'title') for a, _ in first])


def look_of(pdir):
    """EK-037: the lines of his gaming card in use for this video ({} = every number as it is written here and in facemoves.py)."""
    from . import stylekinds
    return stylekinds.in_use('gaming', pdir)


def window(r, piece, shut, stay=None):
    """The seconds (recording) his face is large for the reaction r inside `piece` (a, b), or a few words why not. stay: about this long,
    because a rule of his says so (EK-035); (at least, at most), because his gaming card does (EK-037)."""
    least, most = stay if isinstance(stay, (list, tuple)) else (stay or SHORTEST, stay or LONGEST)
    lo, hi = max(piece[0], r['a'] - BEFORE), min(piece[1], r['b'] + AFTER)
    free, at = [], piece[0]
    for a, b, _ in shut:                                # what is open inside the piece
        if a > at:
            free.append((at, min(a, piece[1])))
        at = max(at, b)
    if at < piece[1]:
        free.append((at, piece[1]))
    best = None
    for a, b in free:
        x, y = max(a, lo), min(b, hi)
        real = min(b, r['b']) - max(a, r['a'])          # how much of the reaction itself is seen
        if real < min(0.35, 0.6 * (r['b'] - r['a'])):
            continue
        if y - x < least:                               # a little longer after it, then before it
            y = min(b, x + least)
            x = max(a, y - least)
        if y - x < min(least, SHORTEST) - 0.02:
            continue
        score = (x <= r['peak'] <= y, real)
        if best is None or score > best[0]:
            if y - x > most:                            # a long laugh: its strongest seconds
                x = min(max(x, r['peak'] - most * 0.4), y - most)
                y = x + most
            best = (score, round(x, 2), round(y, 2))
    if best:
        return best[1], best[2]
    if any(a < r['b'] and b > r['a'] for a, b, why in shut if why == 'story'):
        return 'your face would cover a line of the game\'s characters'
    return 'no second free for it (a cut or the fail\'s title is there)'


def spread(ms, per_min=PER_MIN, apart=APART_S, no=(), whole=None):
    """At most `per_min` in any minute and `apart` s between two: the strongest stay, the others get a "why". no: the ids polish.json
    answers with "no": they take nobody's place. whole: (at most so many in the whole video, why), when his gaming card says how often."""
    kept = []
    for m in sorted((m for m in ms if m.get('b') is not None and not m['why'] and m.get('id') not in no),
                    key=lambda m: (bool(m.get('wanted')), m['kind'] in ('fail', 'cheer'), m['score'], m['b'] - m['a']), reverse=True):
        if any(abs(m['t'] - k['t']) < apart for k in kept):
            m['why'] = 'another one is too close'
        elif whole and len(kept) >= whole[0]:
            m['why'] = whole[1]
        elif any(sum(1 for k in kept + [m] if s <= k['t'] < s + 60.0) > per_min for s in [x['t'] for x in kept + [m]]
                 if s <= m['t'] < s + 60.0):
            m['why'] = f'already {per_min} within a minute'
        else:
            kept.append(m)
    return ms


def moments(pdir, timeline, project=None):
    """His reactions with the seconds his face could be large: [{'id', 'kind', 'score', 'rec', 't', 'a', 'b' (clean seconds,
    or None), 'why' ('' = nothing speaks against it), 'said'}]. The numbers count all his reactions in the recording, so a
    changed cut doesn't move them."""
    from . import gamescan
    project = project or load_json(Path(pdir) / 'project.json', {}) or {}
    rs = gaming.reactions(pdir)
    if not rs or not (timeline.get('gaming') or {}).get('webcam'):
        return []
    scan = gamescan.fresh(pdir, 'scan.json')
    rows = near_words(pdir, project, [(r['a'], r['b']) for r in rs])
    cam, W, H, cfg = timeline['gaming']['webcam'], timeline['width'], timeline['height'], settings()
    move = moves(cfg)
    look = look_of(pdir) if move else {}
    clear = fm.readable(cam, W, H, fm.scale_of(cam, W, H, share_of(cfg), look=look)) if move else readable(cam, W, H)
    shut = closed(scan, rows, clear)
    looks = (gamescan.fresh(pdir, 'face.json') or {}) if move else {}
    said = story_rows(scan, rows)
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    from .rulefacts import view_rules
    follow = view_rules(pdir)                           # EK-035: his own rules about his large face
    off, more, (stay, by) = follow.get('faces_off') or {}, follow.get('faces_more') or {}, follow.get('stay_s') or (None, None)
    out = []
    for n, r in enumerate(rs, 1):
        m = {'id': f'F{n:02d}', 'kind': r['kind'], 'score': r['score'], 'rec': r['peak'], 'span': [r['a'], r['b']], 'a': None, 'b': None, 't': None,
             'why': '', 'where': own_where(project.get('sources') or [], r['peak']),
             'said': ' '.join(w['w'] for w in words if r['a'] - 2.0 < w['e'] and w['s'] < r['b'] + 1.5)[:80]}
        out.append(m)
        piece = next((it for it in timeline['tracks']['V1'] if (it.get('rec_range') or (1, 0))[0] <= r['peak']
                      < (it.get('rec_range') or (1, 0))[1]), None)
        if not piece:
            m['why'] = 'cut out of the video'
            continue
        got = window(r, piece['rec_range'], shut, stay or look.get('face_s'))
        m['t'] = round(gaming.clean_of(timeline, r['peak']), 2)
        if isinstance(got, str):
            m['why'] = got
            continue
        shift = m['t'] - r['peak']
        m['a'], m['b'] = round(got[0] + shift, 2), round(got[1] + shift, 2)
        if stay:
            m.update(stay=stay, rules=[by])
        if m['kind'] in off:                            # (his click on one place, "asked", still wins)
            m.update(why=f"you want it so{viewrules.ends(off[m['kind']])}", rules=[off[m['kind']]])
        elif m['kind'] in more:
            m.update(wanted=more[m['kind']], rules=[*m.get('rules', []), more[m['kind']]])
        m['lines'] = [ln for _, ln in gaming.same_lines([(t, ln) for t, lines in said if got[0] <= t <= got[1] for ln, _ in lines])]
        if move:
            from . import gamecut
            m['offer'] = fm.offer(r, looks.get('samples') or [], 1 / float(looks.get('fps') or 8), gamecut.fails(scan) if scan else (), look)
            slow = look.get('creep_s', fm.CREEP_S)
            x = max([piece['rec_range'][0], r['peak'] - slow] + [b for a, b, _ in shut if a < r['peak'] and b > r['peak'] - slow])
            if r['peak'] - x >= fm.CREEP_LEAST:         # (room to creep up to it)
                m['creep'] = [round(x + shift, 2), round(max(m['b'], m['t'] + 0.6), 2)]
            elif m['offer'] == 'creep':
                m['offer'] = 'jump'
            how, rule = (follow.get('move') or {}).get(m['kind'], (None, None))
            if how in fm.MOVES and (how != 'creep' or m.get('creep')) and not m['why']:
                m.update(offer=how, move_rule=rule)
    no = {k for k, v in answers(load_json(Path(pdir) / 'polish.json')).items() if v == 'no'}
    if not move:
        return spread(out, no=no)
    together(out, looks.get('samples') or [], [(gaming.clean_of(timeline, a), why) for a, _, why in shut], stay or fm.TOGETHER_MOST)
    apart, often = look.get('face_apart_s', fm.APART_S), look.get('face_per_min')
    most = max(fm.PER_MIN, math.ceil(often or 0))       # (in one minute as many as always: he laughs when it is funny, not on a clock)
    whole = often and (max(1, round(often * float(timeline['duration']) / 60)), f'your gaming card: {often:g} a minute in the whole video')
    small = maybes(timeline, project, looks, rs, spread(out, most, apart, no, whole), shut, stay, look)
    for m in small:
        m.update({'stay': stay, 'rules': [by]} if stay else {})
        if 'smile' in more:                             # (he wants them: asked about like any reaction, no more in a minute than ever)
            m.update(wanted=more['smile'], rules=[*m.get('rules', []), more['smile']])
            m.pop('maybe')
        elif 'smile' in off:
            m.update(why=f"you want it so{viewrules.ends(off['smile'])}", rules=[off['smile']])
    if any(m.get('wanted') and not m.get('maybe') for m in small):      # (his rule is stronger than his card's number for the whole video)
        large = [m for m in out if m['b'] is not None and not m['why']]
        for m in sorted(small, key=lambda m: -m['score']):
            near = [k['t'] for k in large] + [m['t']]
            if any(sum(1 for t in near if s <= t < s + 60.0) > most for s in near if s <= m['t'] < s + 60.0) or \
                    any(abs(m['t'] - k['t']) < apart for k in large):
                m['why'] = f'already {most} within a minute, or one right beside it'
            else:
                large.append(m)
    return out + small


def together(ms, samples, shut, most=fm.TOGETHER_MOST):
    """Two reactions fm.TOGETHER_S apart with a lively face between them become one, the second says so."""
    last = None
    for m in (m for m in ms if m['b'] is not None and not m['why']):
        if last and 0 <= m['a'] - last['b'] < fm.TOGETHER_S and m['b'] - last['a'] <= most \
                and not any(t is not None and last['b'] <= t <= m['a'] for t, _ in shut) and fm.lively(samples, last['span'][1], m['span'][0]):
            last.setdefault('own', [last['a'], last['b']])
            last['b'], last['score'] = m['b'], max(last['score'], m['score'])
            m['why'] = f"one with {last['id']}"
        else:
            last = m


def maybes(timeline, project, looks, rs, ms, shut, stay=None, look=None):
    """Clear smiles that are no reaction yet, as `moments` lists them: the strongest few, far from what is large already. He says yes
    to one with a button on the storyboard. The numbers count all of them in the recording."""
    out, look = [], look or {}
    apart = look.get('face_apart_s', fm.APART_S)
    for n, (a, b, peak, score) in enumerate(fm.smiles(looks.get('samples') or [], looks.get('fps') or 8, rs), 1):
        piece = next((it for it in timeline['tracks']['V1'] if (it.get('rec_range') or (1, 0))[0] <= peak < (it.get('rec_range') or (1, 0))[1]), None)
        got = window({'a': a, 'b': b, 'peak': peak}, piece['rec_range'], shut, stay or look.get('face_s')) if piece else ''
        if isinstance(got, str):
            continue
        t = gaming.clean_of(timeline, peak)
        if any(m['b'] is not None and not m['why'] and m['a'] - apart < t < m['b'] + apart for m in ms):
            continue
        out.append({'id': f'M{n:02d}', 'kind': 'smile', 'maybe': True, 'score': score, 'rec': peak, 'span': [a, b], 'why': '', 'offer': 'glide', 't': round(t, 2),
                    'a': round(got[0] + t - peak, 2), 'b': round(got[1] + t - peak, 2), 'where': own_where(project.get('sources') or [], peak), 'said': ''})
    best = sorted(out, key=lambda m: m['score'] * min(2.0, m['span'][1] - m['span'][0]), reverse=True)[:fm.MAYBE_MOST]
    return sorted(best, key=lambda m: m['t'])


def tries(pdir, timeline):
    """His fails and whether he tries again: [{'id': 'X1', 'title', 't' (clean), 'next' (clean second the next try starts, or
    None), 'again': the same task is on the screen before and after it}]."""
    from . import gamecut, gamescan
    scan = gamescan.fresh(pdir, 'scan.json')
    if not scan:
        return []
    fails = gamecut.fails(scan)
    tasks = [(t, ln) for t, _, x in scan['shows'] for ln in x.get('sub') or []]
    _, stays = gamecut.screen_lines(scan['shows'])
    fps, dark = scan['fps'], scan['dark']
    out = []
    for n, (a, b, title) in enumerate(fails, 1):
        edge = fails[n][0] if n < len(fails) else a + AGAIN_S
        back = fails[n - 2][1] if n > 1 else a - AGAIN_S
        before = {ln for _, ln in stays if any(back < t < a and gamecut.alike(x, ln) for t, x in tasks)}
        after = {ln for _, ln in stays if any(b < t < min(edge, b + AGAIN_S) and gamecut.alike(x, ln) for t, x in tasks)}
        t = b + 1.0                                     # the next try starts after the title and the black picture (loading)
        for x, y in gamecut.runs_of([d < gamecut.BLACK for d in dark], 0.0, 1 / fps):
            if x < t + LOADS_S and y > t and y - x >= 0.4:
                t = y + 0.25
        nxt = next((c for k in range(40) if (c := gaming.clean_of(timeline, t + 0.5 * k)) is not None), None) \
            if int(t * fps) < len(dark) else None
        out.append({'id': f'X{n}', 'title': title, 't': gaming.clean_of(timeline, a), 'next': None if nxt is None else round(nxt, 2),
                    'again': bool(before & after) or bool(after and any(gamecut.alike(x, y) for x in before for y in after))})
    return out


def attempts(ts, said):
    """[(clean second, number)] of the "Attempt N" words. said: polish.json "attempts": {"X1": true | false | "new"} or false
    (none at all); what isn't answered: only when the same task came back."""
    if said is False:
        return []
    said = {str(k).upper(): v for k, v in said.items()} if isinstance(said, dict) else {}
    out, n = [], 1
    for x in ts:
        v = said.get(x['id'], x['again'])
        if v is True:                                   # (a try whose start was cut out counts too: 2, then 4)
            n += 1
            if x['next'] is not None:
                out.append((x['next'], n))
        else:                                           # "new" or false: something else starts, the count too
            n = 1
    return out


# ---------------------------------------------------------------- what Claude sees and writes

def sheet(pdir, timeline, ms, name='faces.jpg'):
    """game/faces.jpg: a row per reaction: the game there, then his webcam larger, five times from just before it to just after."""
    import cv2
    from .common import imwrite, open_video, part_zero
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    cam, path = timeline['gaming']['webcam'], Path(pdir) / 'game' / name
    path.unlink(missing_ok=True)
    if not ms or not cam:
        return None
    th, bar = 216, 24
    gw, fw = 384, int(th * cam['w'] / cam['h'])
    out = np.full((len(ms) * (th + bar), gw + 5 * (fw + 4), 3), 18, np.uint8)
    caps = {}
    for r, m in enumerate(ms):
        y = r * (th + bar)
        head = f"{m['id']}  {m['kind']}  " + (f"{fmt_ts(m['a'])}-{fmt_ts(m['b'])}" if m['a'] is not None else fmt_ts(m['t'] or 0)) \
            + ('' if not m['why'] else '   not large: ' + m['why']) \
            + (f"   (stays readable: {' / '.join(m['lines'])[:70]})" if m.get('lines') and not m['why'] else '')
        cv2.putText(out, head.encode('ascii', 'replace').decode(), (6, y + 17), 0, 0.5, (90, 220, 255), 1, cv2.LINE_AA)
        a, b = m['span'][0] - 0.3, m['span'][1] + 0.3
        for k, t in enumerate([m['rec']] + [a + (b - a) * j / 4 for j in range(5)]):
            t = max(0.0, t)
            src = next((s for s in reversed(project['sources']) if t >= s['offset'] - 1e-6), project['sources'][0])
            cap = caps.get(src['path']) or caps.setdefault(src['path'], open_video(src['path']))
            cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t - part_zero(src)) * 1000)
            ok, img = cap.read()
            if not ok:
                continue
            if k == 0:
                out[y + bar:y + bar + th, :gw] = cv2.resize(img, (gw, th), interpolation=cv2.INTER_AREA)
            else:
                c = img[cam['y']:cam['y'] + cam['h'], cam['x']:cam['x'] + cam['w']]
                x = gw + 4 + (k - 1) * (fw + 4)
                out[y + bar:y + bar + th, x:x + fw] = cv2.resize(c, (fw, th), interpolation=cv2.INTER_CUBIC)
    for cap in caps.values():
        cap.release()
    imwrite(path, out, [1, 86])
    return path


def polish_lines(pdir, timeline):
    """The gaming part of polish-input.txt."""
    ms, ts, look = moments(pdir, timeline), tries(pdir, timeline), look_of(pdir)
    least, most, usual = zoom_span(look)
    L = ['GAMING VIDEO: three views (the polish skill, "A gaming video"). The game with his webcam is the normal picture: calm '
         'moments get nothing. "zooms": only where his words point at something you can see in the game, each with "where": [x, y] '
         f'(shares of the picture) and "scale" {least:g}-{most:g}. No words behind him, no hearts, no music (the game has its own) '
         f'unless he asked; at most {SOUNDS_PER_MIN} sound a minute.']
    L += card_lines(pdir, timeline, look)
    if ms and moves():
        sheet(pdir, timeline, ms)
        L += move_lines(ms)
    elif ms:
        sheet(pdir, timeline, ms)
        L.append('HIS REACTIONS, measured. LOOK at game/faces.jpg and answer EVERY one marked "?" in polish.json, "faces": '
                 '{"F01": "large", "F02": "no"}: large only when you see a real laugh, shock or cheer about what just happened; '
                 'teeth while he talks are none. A made-up reaction is worse than a missed one.')
        for m in ms:
            when = f"{fmt_ts(m['a'])}-{fmt_ts(m['b'])}" if m['a'] is not None else fmt_ts(m['t']) if m['t'] is not None else '-'
            L.append(f"  {m['id']} {'?' if not m['why'] else 'no:'} {when} {m['kind']} {m['score']:.2f}"
                     + (f" ({m['why']})" if m['why'] else '') + f"  \"{m['said']}\""
                     + (f"  [the game says meanwhile, it stays readable under his face: \"{' / '.join(m['lines'])[:90]}\"]"
                        if m.get('lines') and not m['why'] else ''))
    elif timeline['gaming'].get('webcam'):
        L.append('HIS REACTIONS: none strong enough. His face stays small.')
    if ts:
        L.append('FAILS: ' + '; '.join(f"{x['id']} {x['title'].upper()}" + (f" at {fmt_ts(x['t'])}" if x['t'] is not None else '')
                                       + (f", the next try from {fmt_ts(x['next'])}" if x['next'] is not None else '')
                                       + (' (the same task again)' if x['again'] else ' (the same task was not seen again)') for x in ts)
                 + '. "Attempt 2" shows when the next try starts, by itself only after "the same task again"; "attempts": '
                 '{"X1": true} he tries the same thing again, false = no, "new" = something else starts.')
    from . import fun                                   # EK-040: memes, captions, freezes, black cuts
    L += fun.lines(pdir, timeline)
    from .stream import jump_line
    L += jump_line(load_json(Path(pdir) / 'project.json') or {}, timeline)
    h = gaming.happened(pdir, timeline)
    if h['story']:
        L.append('THE GAME\'S CHARACTERS SAY (nothing covers or cuts these): ' + ' | '.join(
            f'{fmt_ts(t)} "{ln[:60]}"' for t, ln in gaming.same_lines(h['story'])[:60]))
    return L


def card_lines(pdir, timeline, look):
    """EK-037: what his gaming card changes, for polish-input.txt (nothing without one)."""
    from . import stylekinds
    said = stylekinds.used_line('gaming', pdir, 'his')
    if not said:
        return []
    zooms_ = f' "zooms": at most {zooms_most(timeline, look)} in this video, "scale" {look.get("zoom_scale", ZOOM_DEFAULT):g} unless the spot needs another.' \
        if 'zoom_per_min' in look or 'zoom_scale' in look else ''
    return [f'This video is {said}. He said yes to these numbers; code keeps them (how many, how large, how long, how fast), you still choose which '
            f'moments are worth it.{zooms_}']


def zooms_most(timeline, look):
    """How many times the game comes closer in the whole video, or None when nobody says (his gaming card does)."""
    v = (look or {}).get('zoom_per_min')
    return None if v is None else max(1, round(v * float(timeline['duration']) / 60))


def move_lines(ms):
    """His reactions for polish-input.txt when the picture can move to his webcam (EK-030)."""
    L = ['HIS REACTIONS, measured. LOOK at game/faces.jpg and answer EVERY one marked "?" in polish.json, "faces": {"F01": "glide", "F02": '
         '"no"}. How his face gets large: "glide" = the picture moves to his webcam in a third of a second (a laugh, a joke, a word to the '
         'viewers); "jump" = there in one frame (a scream, a crash, rage); "creep" = slowly over 2-3 s, there when it happens (dread, a '
         f'stare before it goes wrong); "large" = big in the middle over the blurred game, at most {fm.BIG_MOST} in the whole video, for its '
         'strongest moment; "no" = he only talks, or it is nothing (teeth while he talks are no laugh). Code offers one after each; look, '
         'then decide. A made-up reaction is worse than a missed one; three in a row of the same kind look like a machine.',
         f'A dry line said with a straight face (the reader marked it "sarcasm"): "D1": {{"anchor": {{...}}, "move": "jump", "grey": true}} = his '
         f'face large in black and white, at most once in {fm.GREY_APART / 60:.0f} minutes.']
    for m in ms:
        when = f"{fmt_ts(m['a'])}-{fmt_ts(m['b'])}" if m['a'] is not None else fmt_ts(m['t']) if m['t'] is not None else '-'
        if m.get('maybe'):
            L.append(f"  {m['id']} maybe {when} a smile {m['score']:.2f}  \"{m['said']}\"  ["
                     + ('answer it only when you see a real laugh; else his storyboard offers it to him' if not m['why'] else
                        f"no: he wants no large face for a smile{viewrules.ends(m['rules']).replace('your', 'his')}") + ']')
            continue
        L.append(f"  {m['id']} {'?' if not m['why'] else 'no:'} {when} {m['kind']} {m['score']:.2f}" + (f" ({m['why']})" if m['why'] else
                 f" [code would: {m.get('offer', 'glide')}" + ('' if m.get('creep') else '; no room to creep') + ']') + f"  \"{m['said']}\""
                 + (f"  [the game says meanwhile, it stays readable: \"{' / '.join(m['lines'])[:90]}\"]" if m.get('lines') and not m['why'] else '')
                 + (f"  [he wants his face large for {viewrules.FOR[m['kind']].replace('my', 'his')}: \"no\" only when it is none"
                    f"{viewrules.ends(m['wanted']).replace('your', 'his')}]" if m.get('wanted') and not m['why'] else '')
                 + (f"  [always \"{m['offer']}\" for this{viewrules.ends(m['move_rule']).replace('your', 'his')}]" if m.get('move_rule') and not m['why'] else ''))
    return L


def answers(plan):
    a = (plan or {}).get('faces')
    return {str(k).upper(): v for k, v in a.items()} if isinstance(a, dict) else {}


def chosen(pdir, timeline, plan, ms=None):
    """The moments his face is large: [moment], from Claude's answers and what he asked for (a "faces" entry with "at", as
    `check` found its words)."""
    said, move = answers(plan), moves()
    ms = moments(pdir, timeline) if ms is None else ms
    yes = ('large', *(fm.MOVES if move else ()))
    out = [with_move(m, said[m['id']], move) for m in ms if m['a'] is not None
           and (said.get(m['id']) == 'asked' or said.get(m['id']) in yes and not m['why'])]
    total = float(timeline['duration'])
    for k, v in said.items():
        if isinstance(v, dict) and v.get('at'):
            how = v.get('move') if v.get('move') in yes else 'glide' if move else 'large'
            s = min(fm.TOGETHER_MOST if how in fm.MOVES else LONGEST, max(SHORTEST, float(v.get('s') or 2.0)))
            a = max(0.0, float(v['at']['t']) - 0.1)
            it = next((x for x in timeline['tracks']['V1'] if _sec(timeline, x['rec_f']) <= a < _sec(timeline, x['rec_f'] + x['len_f'])), None)
            b = min(total, a + s, _sec(timeline, it['rec_f'] + it['len_f']) if it else total)
            if b - a >= 0.5:
                out.append({'id': k, 'kind': 'dry' if v.get('grey') else 'asked' if v.get('asked') else 'own', 'score': 1.0, 'a': round(a, 2), 'b': round(b, 2), 't': a, 'why': '',
                            'said': '', 'move': how, 'grey': bool(v.get('grey')) and how in fm.MOVES})
    out.sort(key=lambda m: m['t'])
    kept = []
    for m in out:
        back = kept[-1]['b'] + 0.3 if kept else 0.0
        if m.get('move') == 'creep' and m['a'] < back:  # (it creeps from where the one before ends, or it glides)
            m = {**m, 'a': round(back, 2)} if m['t'] - back >= fm.CREEP_LEAST else {**m, 'move': 'glide', 'a': round(max(back, m['t'] - 0.6), 2)}
        if not kept or kept[-1]['b'] <= m['a'] and m['b'] - m['a'] >= 0.5:
            kept.append(m)
    return kept


def with_move(m, said, move):
    """The moment m the way it was answered: its movement, and the seconds that belong to it."""
    how = 'large' if not move else m.get('offer') or 'glide' if said == 'asked' else said
    if said == 'asked':
        m = {**m, 'rules': []}                          # (he wants this one, whatever he says about the others)
    elif said in fm.MOVES and m.get('move_rule'):         # EK-035: his rule for this kind of reaction ("large" and "asked" stay)
        how = m['offer']
        m = {**m, 'rules': [*m.get('rules', []), m['move_rule']]}
    m = {**m, 'move': how}
    if how == 'creep':
        if m.get('creep'):
            m['a'], m['b'] = m['creep']
        else:
            m['move'] = 'glide'
    elif how == 'large' and move:
        a, b = m.get('own') or [m['a'], m['b']]
        m['a'], m['b'] = a, min(b, a + (m.get('stay') or LONGEST))
    return m


def _sec(timeline, f):
    return float(Fraction(f) / rate(timeline['fps']))


def check(pdir, timeline, plan, anchor=None):
    """(problems, notes) of polish.json's gaming parts. anchor(it) finds an entry's words (polish._anchor)."""
    problems, notes = [], []
    raw, cam = plan.get('faces'), timeline['gaming'].get('webcam')
    ms = moments(pdir, timeline)
    ids = {m['id']: m for m in ms}
    if raw is not None and not isinstance(raw, dict):
        return ['"faces" must be {"F01": "large" | "no"}'], notes
    said, move = answers(plan), moves()
    yes = ('large', *(fm.MOVES if move else ()))
    for k, v in said.items():
        if isinstance(v, dict):
            got = anchor(v.get('anchor')) if anchor else None
            if not cam:
                problems.append(f'faces {k}: there is no webcam in this video')
            elif isinstance(got, str):
                problems.append(f'faces {k}: {got}')
            elif got is None:
                notes.append(f'faces {k}: its words were cut out of the clean video: skipped')
            else:
                raw[next(x for x in raw if str(x).upper() == k)]['at'] = got
            if v.get('move') is not None and v['move'] not in yes:
                problems.append(f"faces {k}: \"move\" is one of {', '.join(yes)}")
        elif k not in ids:
            problems.append(f'faces: there is no {k} (polish-input.txt lists them)')
        elif v not in (*yes, 'no', 'asked'):
            problems.append(f"faces {k}: " + ', '.join(f'"{x}"' for x in yes) + ', "no", or "asked" (he asked for it)')
        elif v == 'creep' and ids[k]['a'] is not None and not ids[k].get('creep'):
            problems.append(f'faces {k}: no room to creep up to it there (a cut, or the fail\'s title): "glide" or "jump"')
        elif v in (*yes, 'asked') and ids[k]['a'] is None or v in yes and ids[k]['why']:
            problems.append(f"faces {k}: not large there: {ids[k]['why']}" + ('' if ids[k]['a'] is None else
                            ' ("asked" when he asked for it himself)'))
    missing = [m['id'] for m in ms if not m['why'] and not m.get('maybe') and m['id'] not in said]
    if missing:
        problems.append(f"faces: look at game/faces.jpg and answer {', '.join(missing)}: " + ('"glide", "jump", "creep" or "large"' if move else '"large"')
                        + ' only for a real reaction, else "no"')
    if move:
        big = [k for k, v in said.items() if v == 'large' or isinstance(v, dict) and v.get('move') == 'large' and not v.get('asked')]
        if len(big) > fm.BIG_MOST:
            problems.append(f"faces: \"large\" (big in the middle) at most {fm.BIG_MOST} times in a video, {', '.join(big)} are {len(big)}: the others "
                            '"glide", "jump" or "creep"')
        grey = sorted((v['at']['t'], k) for k, v in said.items() if isinstance(v, dict) and v.get('grey') and v.get('at') and not v.get('asked'))
        problems += [f'faces {b}: black and white again {y - x:.0f} s after {a}: at most once in {fm.GREY_APART / 60:.0f} minutes'
                     for (x, a), (y, b) in zip(grey, grey[1:]) if y - x < fm.GREY_APART]
        from .rulefacts import view_rules
        off = view_rules(pdir).get('faces_off') or {}
        problems += [f"faces {k}: he wants no large face for {viewrules.FOR[x].replace('my', 'his')}{viewrules.ends(off[x]).replace('your', 'his')}: leave it out"
                     for k, v in said.items() if isinstance(v, dict) and not v.get('asked') for x in ['dry' if v.get('grey') else 'own'] if x in off]
        dry = dry_lines(pdir)
        problems += [f'faces {k}: black and white only on a line the reader marked "sarcasm" (or "asked": true, when he asked)' for _, k in grey
                     if str((said[k].get('anchor') or {}).get('line')) not in dry]
    if isinstance(plan.get('attempts'), dict):
        have = {x['id'] for x in tries(pdir, timeline)}
        for k, v in plan['attempts'].items():
            if str(k).upper() not in have or v not in (True, False, 'new'):
                problems.append(f'attempts {k}: must name a fail (X1 ...) with true, false or "new"')
    story, look = zoom_lines(pdir, timeline, plan), look_of(pdir)
    least, most, usual = zoom_span(look)
    cap, own = zooms_most(timeline, look), [z for z in plan.get('zooms') or [] if not z.get('asked')]
    if cap is not None and len(own) > cap:
        problems.append(f"zooms: {len(own)}, and his gaming card says {look['zoom_per_min']:g} a minute: at most {cap} in this video, take the weakest out "
                        '("asked": true on one he asked for himself)')
    for k, z in enumerate(plan.get('zooms') or [], 1):
        name = z.get('id') or f'zoom {k}'
        w = z.get('where')
        if not (isinstance(w, (list, tuple)) and len(w) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in w)):
            problems.append(f'{name}: "where": [x, y] in a gaming video (0-1): what he talks about, seen in the game')
            continue
        s = z.get('scale', usual)
        if not isinstance(s, (int, float)) or not least <= s <= most:
            problems.append(f'{name}: "scale" must be {least:g}-{most:g}')
            continue
        if place(w, s, cam, timeline['width'], timeline['height'], most) is None:
            problems.append(f'{name}: the webcam covers that spot when the game is closer: leave it out')
        if z.get('at'):
            a, b = z['at']['t'], zoom_end(z)
            hit = [(t, ln) for t, ln in story if a - 0.1 < t < b + 0.1]
            if hit:
                problems.append(f'{name}: the game\'s characters speak there ("{hit[0][1][:40]}", {fmt_ts(hit[0][0])}-{fmt_ts(hit[-1][0])}) '
                                f'and a closer picture ({fmt_ts(a)}-{fmt_ts(b)}) cuts their words off: "s", other words, or leave it out')
    if plan.get('zooms') and not any('"where"' in p for p in problems) and closer_sheet(pdir, timeline, plan):
        notes.append('zooms: look at game/closer.jpg (start, middle, end of each): what he talks about must be inside the box in all '
                     'three; the game\'s camera turned away: "s": 1 to 4 (seconds), another "where", or leave it out')
    for g in plan.get('graphics') or []:
        if g.get('kind') == 'behind':
            problems.append(f"{g.get('id', 'a graphic')}: no words behind his head in a gaming video (he sits in the webcam)")
    if plan.get('effects'):
        notes.append('effects: they are drawn over his hands in a talking video; in a gaming video leave them out unless he asked')
    if any(s.get('music') for s in plan.get('sections') or []):
        notes.append('music: the game has its own sound; a music bed under it only when he asked')
    return problems, notes


def dry_lines(pdir):
    """The lines the reader marked as dry ("sarcasm")."""
    doc = load_json(Path(pdir) / 'read' / 'reader.json', {}) or {}
    return {str(x.get('line')) for x in doc.get('lines') or [] if isinstance(x, dict) and x.get('mark') == 'sarcasm'}


# ---------------------------------------------------------------- the game closer

def place(where, scale, cam, W, H, most=ZOOM[1]):
    """(scale, cx, cy) of a closer game around `where` that keeps his webcam out of the picture (it is laid back over it as it
    was), or None when that can't be done by a scale of at most `most`."""
    x, y = float(where[0]), float(where[1])

    def inside(s, x, y):
        h = 0.5 / s
        return min(max(x, h), 1 - h), min(max(y, h), 1 - h)
    if not cam:
        return (float(scale), *(round(v, 4) for v in inside(scale, x, y)))
    left, top, wide, high = still_box(cam, W, H)        # (with the glow of its ring)
    a, b, c, d = left / W, (left + wide) / W, top / H, (top + high) / H
    best = None
    s = float(scale)
    while s <= most + 1e-9:
        h = 0.5 / s
        cx, cy = inside(s, x, y)
        if cx + h <= a or cx - h >= b or cy + h <= c or cy - h >= d:
            best = (round(s, 3), round(cx, 4), round(cy, 4))
            break
        for nx, ny in ((a - h, cy), (b + h, cy), (cx, c - h), (cx, d + h)):     # moved just clear of the webcam
            if h - 1e-9 <= nx <= 1 - h + 1e-9 and h - 1e-9 <= ny <= 1 - h + 1e-9 and abs(nx - x) < h * 0.9 and abs(ny - y) < h * 0.9:
                far = abs(nx - x) + abs(ny - y)
                if best is None or far < best[3]:
                    best = (round(s, 3), round(nx, 4), round(ny, 4), far)
        if best:
            break
        s += 0.01
    return best[:3] if best else None


def rec_spans(timeline, a, b):
    """The recording seconds [(a, b)] shown between two clean seconds, a part per kept piece."""
    out = []
    for it in timeline['tracks']['V1']:
        s0, r0 = _sec(timeline, it['rec_f']), it['rec_range'][0]
        x, y = max(a, s0), min(b, s0 + _sec(timeline, it['len_f']))
        if y > x:
            out.append((r0 + x - s0, r0 + y - s0))
    return out


def zoom_lines(pdir, timeline, plan):
    """[(clean second, line)] of what the game's characters say while the game would be closer, read NEAR_FPS times a second."""
    from . import gamescan
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    spans = [s for z in plan.get('zooms') or [] if z.get('at') for s in rec_spans(timeline, z['at']['t'], zoom_end(z))]
    scan = gamescan.fresh(pdir, 'scan.json')
    if not scan or not spans or not project.get('sources'):
        return []
    rows = story_rows(scan, near_words(pdir, project, spans, 'near-zooms.json', 0.3))
    return [(round(c, 2), lines[0][0]) for t, lines in rows if (c := gaming.clean_of(timeline, t)) is not None]


def zoom_end(z):
    if isinstance(z.get('s'), (int, float)):            # Claude saw the game's camera turn away from it
        return z['at']['t'] + min(4.0, max(1.0, float(z['s'])))
    return min(max(float(z['at']['t_end']), z['at']['t'] + 1.5), z['at']['t'] + 4.0)


def closer_sheet(pdir, timeline, plan, name='closer.jpg'):
    """game/closer.jpg: a row per closer game: its whole picture at the start, the middle and the end, a box around what will
    be seen (the game's own camera may turn away from it meanwhile)."""
    import cv2
    from .common import imwrite, open_video
    path, W, H, cam = Path(pdir) / 'game' / name, timeline['width'], timeline['height'], timeline['gaming'].get('webcam')
    path.unlink(missing_ok=True)
    rows, fps, w, h, (_, most, usual) = [], rate(timeline['fps']), 480, 270, zoom_span(look_of(pdir))
    for k, z in enumerate(plan.get('zooms') or [], 1):
        got = place(z['where'], float(z.get('scale', usual)), cam, W, H, most) if z.get('at') and z.get('where') else None
        if not got:
            continue
        row = np.full((h + 24, 3 * w + 8, 3), 18, np.uint8)
        a, b, seen = z['at']['t'], zoom_end(z), 0
        cv2.putText(row, f"{z.get('id') or f'zoom {k}'}  {fmt_ts(a)}-{fmt_ts(b)}  {got[0]:.0%}  {z.get('why', '')}".encode('ascii', 'replace').decode(),
                    (6, 17), 0, 0.5, (90, 220, 255), 1, cv2.LINE_AA)
        for j, t in enumerate((a + 0.05, (a + b) / 2, b - 0.1)):
            f = int(t * float(fps))
            it = next((x for x in timeline['tracks']['V1'] if x['rec_f'] <= f < x['rec_f'] + x['len_f']), None)
            if not it:
                continue
            cap = open_video(timeline['media'][it['media']]['path'])
            cap.set(cv2.CAP_PROP_POS_MSEC, (float(it['src_in']) + (f - it['rec_f']) / float(fps)) * 1000)
            ok, img = cap.read()
            cap.release()
            if not ok:
                continue
            img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
            s, cx, cy = got
            cv2.rectangle(img, (int((cx - 0.5 / s) * w), int((cy - 0.5 / s) * h)), (int((cx + 0.5 / s) * w) - 1, int((cy + 0.5 / s) * h) - 1),
                          (90, 220, 255), 2)
            cv2.circle(img, (int(z['where'][0] * w), int(z['where'][1] * h)), 5, (0, 0, 255), -1)
            row[24:, j * (w + 4):j * (w + 4) + w] = img
            seen += 1
        rows += [row] if seen else []
    if not rows:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    imwrite(path, np.vstack(rows), [1, 86])
    return path


def zooms(timeline, plan, faces, report, look=None):
    """timeline["zooms"] of a gaming video (none by itself), cut at the pieces of V1 and never under his large face."""
    fps, out, (_, most, usual) = rate(timeline['fps']), [], zoom_span(look)
    cam = timeline['gaming'].get('webcam')

    def frame(t):
        return int(round(Fraction(t).limit_denominator(100000) * fps))
    last = 0
    for k, z in enumerate(plan.get('zooms') or []):
        if not z.get('at'):
            continue
        got = place(z['where'], float(z.get('scale', usual)), cam, timeline['width'], timeline['height'], most)
        f0, f1 = max(last, frame(z['at']['t'])), frame(zoom_end(z))
        for m in faces:
            a, b = frame(m['a']), frame(m['b'])
            if a < f1 and b > f0:
                f0, f1 = (f0, a) if a - f0 >= f1 - b else (b, f1)
        if not got or f1 - f0 < frame(0.8):
            report.append(f"the game closer {z.get('id') or k + 1}: no room there: left out")
            continue
        last = f1
        for it in timeline['tracks']['V1']:
            a, b = max(f0, it['rec_f']), min(f1, it['rec_f'] + it['len_f'])
            if b > a:
                out.append({'f0': a, 'f1': b, 'scale': got[0], 'cx': got[1], 'cy': got[2], 'kind': 'punch',
                            'why': z.get('why', ''), 'beat': k, 'game': True})
    return sorted(out, key=lambda z: z['f0'])


# ---------------------------------------------------------------- the pictures

def _disc(cam, w, h, soft=1.0):
    """The webcam's own shape as a mask (h x w, 0-1): a circle, or a square with round corners."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
    if cam.get('shape') == 'circle':
        d = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)) * min(w, h) / 2
        return np.clip((min(w, h) / 2 - 1.0 - d) / soft + 0.5, 0, 1)
    r = 0.06 * min(w, h)
    dx, dy = np.maximum(np.abs(xx - w / 2) - (w / 2 - r), 0), np.maximum(np.abs(yy - h / 2) - (h / 2 - r), 0)
    return np.clip((r - 1.0 - np.hypot(dx, dy)) / soft + 0.5, 0, 1)


def _read(path, t, n, fps, vf, w, h):
    """n pictures (h x w x 3, RGB) from second t of a file, frame on frame with the timeline (half a frame early, so the picture
    at t is the first one; its own time then counts from 0, else it would come twice and he would be a frame late)."""
    half = 0.5 / float(fps)
    p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t - half):.6f}', '-i', str(path), '-vf',
                        f'{vf},setpts=PTS-STARTPTS,fps={fps.numerator}/{fps.denominator}', '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                       capture_output=True, check=True).stdout
    size = w * h * 3
    got = [np.frombuffer(p[k * size:(k + 1) * size], np.uint8).reshape(h, w, 3) for k in range(len(p) // size)]
    return got + [got[-1]] * (n - len(got)) if got else []


def _write(frames, out_dir, sig, W, H, fps):
    """RGBA pictures as out_dir/frames-<sig>/f_0001.png ... and one see-through .mov (as effects.render does)."""
    from PIL import Image
    from . import card
    out_dir = Path(out_dir)
    pics = out_dir / f'frames-{sig[:8]}'
    shutil.rmtree(out_dir, ignore_errors=True)
    pics.mkdir(parents=True)

    def save(x):
        Image.fromarray(x[1]).save(pics / f'f_{x[0]:04d}.png', compress_level=2)
        return x[0]
    n = max(card.together(save, enumerate(frames, 1)), default=0)
    mov = pics.with_suffix('.mov')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', f'{fps.numerator}/{fps.denominator}', '-i', str(pics / 'f_%04d.png'),
                    '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-alpha_bits', '16', '-qscale:v', '3',
                    '-vendor', 'apl0', str(mov)], check=True)
    return {'pattern': str(pics / 'f_%04d.png'), 'first': 1, 'last': n, 'frames': n, 'mov': str(mov)}


def share_of(cfg=None):
    """His large webcam as a share of the picture's height (settings "gaming_face_size")."""
    try:
        share = float((settings() if cfg is None else cfg).get('gaming_face_size', FACE_SIZE))
    except (TypeError, ValueError):
        share = FACE_SIZE
    return min(max(0.25, share), 0.9)


def face_size(cam, W, H, cfg=None):
    """(width, height) of his large webcam in pixels."""
    h = share_of(cfg) * min(H, W)
    w = h * cam['w'] / cam['h']
    k = min(1.0, 0.9 * W / w)
    return int(w * k) // 2 * 2, int(h * k) // 2 * 2


def large_frames(cams, cam, W, H, w, h, fps):
    """The large face, frame by frame (H x W x 4): a white edge, a soft shadow, a quick grow at the start, then slowly closer."""
    import cv2
    edge, pad = max(3, int(h * 0.011)), int(h * 0.12)
    pw, ph = w + 2 * pad, h + 2 * pad
    disc = _disc(cam, w, h)
    ring = np.zeros((ph, pw), np.float32)
    ring[pad - edge:ph - pad + edge, pad - edge:pw - pad + edge] = _disc(cam, w + 2 * edge, h + 2 * edge)
    shadow = cv2.GaussianBlur(np.roll(ring, int(h * 0.015), 0), (0, 0), h * 0.035) * 0.6
    out_a = np.clip(ring + shadow * (1 - ring), 0, 1)
    n = len(cams)
    bw, bh = min(W, int(pw * (1 + PUSH)) // 2 * 2 + 4), min(H, int(ph * (1 + PUSH)) // 2 * 2 + 4)     # all it ever covers
    x0, y0 = (W - bw) // 2, (H - bh) // 2
    for k, c in enumerate(cams):
        rgb = np.zeros((ph, pw, 3), np.float32)         # times its alpha: black shadow, white edge, him inside it
        rgb += ring[..., None] * 255
        inner = rgb[pad:pad + h, pad:pad + w]
        rgb[pad:pad + h, pad:pad + w] = inner * (1 - disc[..., None]) + c.astype(np.float32) * disc[..., None]
        t = k / float(fps)
        x = min(1.0, (t + 0.5 / float(fps)) / POP_S)
        s = (0.86 + 0.14 * (1 - (1 - x) ** 3)) * (1 + PUSH * k / max(1, n))
        M = np.float32([[s, 0, W / 2 - x0 - s * pw / 2], [0, s, H / 2 - y0 - s * ph / 2]])
        pic = cv2.warpAffine(np.dstack([rgb, out_a * 255]).astype(np.float32), M, (bw, bh), flags=cv2.INTER_LINEAR)
        a = pic[..., 3:4]
        rgb8 = np.where(a > 0.5, pic[..., :3] / np.maximum(a, 1e-3) * 255, 0)
        full = np.zeros((H, W, 4), np.uint8)
        full[y0:y0 + bh, x0:x0 + bw] = np.dstack([np.clip(rgb8, 0, 255), np.clip(a * min(1.0, 0.4 + x), 0, 255)]).astype(np.uint8)
        yield full


def still_box(cam, W, H):
    """(x, y, w, h) cut out for his webcam as it is: a round one with the glow of its ring, a square one as it is."""
    g = int(round(cam['w'] * GLOW)) if cam.get('shape') == 'circle' else 0
    x, y = max(0, cam['x'] - g), max(0, cam['y'] - g)
    return x, y, min(W, cam['x'] + cam['w'] + g) - x, min(H, cam['y'] + cam['h'] + g) - y


def still_frames(cams, cam, W, H):
    """His webcam as it is, at its own place, nothing around it but its own glow (while the game is closer)."""
    x, y, w, h = still_box(cam, W, H)
    if cam.get('shape') == 'circle':
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
        r = min(cam['w'], cam['h']) / 2
        d = np.hypot(xx + x - cam['x'] - cam['w'] / 2, yy + y - cam['y'] - cam['h'] / 2)
        disc = np.clip(1 - (d - r) / max(1.0, cam['w'] * GLOW), 0, 1) ** 1.5
    else:
        disc = _disc(cam, w, h)
    disc = (disc * 255).astype(np.uint8)
    for c in cams:
        out = np.zeros((H, W, 4), np.uint8)
        out[y:y + h, x:x + w] = np.dstack([c, disc])
        yield out


def make(kind, out_dir, media, item, f0, n, cam, W, H, fps, cfg=None):
    """Draws "large" or "webcam" for n frames from timeline frame f0 of the V1 clip `item`. Kept while nothing changed.
    -> effects.render's result."""
    out_dir = Path(out_dir)
    t = float(item['src_in']) + float(Fraction(f0 - item['rec_f']) / fps)
    w, h = face_size(cam, W, H, cfg) if kind == 'large' else (cam['w'], cam['h'])
    st = Path(media['path']).stat() if Path(media['path']).is_file() else None
    sig = hashlib.md5(json.dumps([kind, media['path'], st and st.st_size, round(t, 5), n, cam, W, H, str(fps), w, h]).encode()
                      + Path(__file__).read_bytes()).hexdigest()
    old = load_json(out_dir / 'made.json', {}) or {}
    got = old.get('got') or {}
    if old.get('sig') == sig and not rebuild_all() and got.get('mov') and Path(got['mov']).is_file() \
            and Path(got['pattern'] % got['last']).is_file():
        return {**got, 'cached': True}
    if kind == 'large':
        cw, ch = cam['w'] / FACE_CROP, cam['h'] / FACE_CROP
        x, y = cam['x'] + (cam['w'] - cw) / 2, cam['y'] + (cam['h'] - ch) * 0.45
        vf = (f'crop={int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{int(x)}:{int(y)},scale={w}:{h}:flags=lanczos,'
              'unsharp=7:7:0.6:7:7:0.0')
        cams = _read(media['path'], t, n, fps, vf, w, h)
        got = _write(large_frames(cams, cam, W, H, w, h, fps), out_dir, sig, W, H, fps)
    else:
        x, y, w, h = still_box(cam, W, H)
        cams = _read(media['path'], t, n, fps, f'crop={w}:{h}:{x}:{y}:exact=1', w, h)
        got = _write(still_frames(cams, cam, W, H), out_dir, sig, W, H, fps)
    save_json(out_dir / 'made.json', {'sig': sig, 'got': got})
    return got


def letters(img, boxes):
    """Only the letters of a subtitle inside `boxes` (x0, y0, x1, y1 in pixels) of a picture (h x w x 3, RGB), with a soft dark
    edge around them: (h x w x 4). What is brighter than its surroundings and as thin as a letter is one."""
    import cv2
    h, w = img.shape[:2]
    light = img.max(axis=2)
    a = np.zeros((h, w), np.float32)
    for x0, y0, x1, y1 in boxes:
        x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1) + 1), min(h, int(y1) + 1)
        if x1 - x0 < 4 or y1 - y0 < 4:
            continue
        k = max(5, int((y1 - y0) * 0.45)) | 1
        part = light[y0:y1, x0:x1]
        thin = cv2.morphologyEx(part, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
        a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], np.clip((thin.astype(np.float32) - 36) / 60, 0, 1))
    dark = np.clip(cv2.GaussianBlur(cv2.dilate(a, np.ones((5, 5), np.uint8)), (0, 0), 3.5) * 1.2, 0, 1) * 0.7
    alpha = a + dark * (1 - a)
    rgb = img.astype(np.float32) * (a / np.maximum(alpha, 1e-3))[..., None]
    return np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)


def line_strip(path, t, n, rec, rows, W, H, fps):
    """The lines of the game's characters over n frames from second t of the file (`rec` in the recording), cut out sharp:
    (x, y, w, h, the pictures' bytes, RGBA), or None. rows: `story_rows`."""
    near = 1.0 / NEAR_FPS
    rows = [(s, [b for _, b in lines if b]) for s, lines in rows]
    boxes = [b for _, bs in rows for b in bs]
    if not boxes:
        return None
    mx, my = 0.008, 0.008                               # a little around it (what is read is cut close to the letters)
    x0 = max(0, int((min(b[0] for b in boxes) - mx) * W) - 16) // 2 * 2
    y0 = max(0, int((min(b[1] for b in boxes) - my) * H) - 16) // 2 * 2
    w = (min(W, int((max(b[2] for b in boxes) + mx) * W) + 16) - x0) // 2 * 2
    h = (min(H, int((max(b[3] for b in boxes) + my) * H) + 16) - y0) // 2 * 2
    out = []
    for k, img in enumerate(_read(path, t, n, fps, f'crop={w}:{h}:{x0}:{y0}:exact=1', w, h)):
        s = rec + k / float(fps)
        here = {tuple(b) for r, bs in rows if abs(r - s) <= near for b in bs}
        out.append(letters(img, [((b[0] - mx) * W - x0, (b[1] - my) * H - y0, (b[2] + mx) * W - x0, (b[3] + my) * H - y0) for b in here]))
    return (x0, y0, w, h, b''.join(x.tobytes() for x in out)) if out else None


def behind(out, media, item, f0, n, cam, W, H, fps, rows=()):
    """The game blurred and darker, his webcam taken out of it: a silent clip of n frames. What the game's characters say
    meanwhile (rows: `story_rows`) stays sharp in its own place. Kept while nothing changed."""
    from . import card
    out = Path(out)
    t = float(item['src_in']) + float(Fraction(f0 - item['rec_f']) / fps)
    x, y = max(1, cam['x'] - 6), max(1, cam['y'] - 6)
    w, h = min(W - 2 - x, cam['w'] + 12), min(H - 2 - y, cam['h'] + 12)
    vf = (f'delogo=x={x}:y={y}:w={w}:h={h},scale={W // 8 // 2 * 2}:{H // 8 // 2 * 2}:flags=area,gblur=sigma=5,'
          f'scale={W}:{H}:flags=bicubic,colorchannelmixer=rr={DARK}:gg={DARK}:bb={DARK},'
          f'setpts=PTS-STARTPTS,fps={fps.numerator}/{fps.denominator}')
    rec = float((item.get('rec_range') or (0.0,))[0]) + float(Fraction(f0 - item['rec_f']) / fps)
    rows = [r for r in rows if rec - 1.0 / NEAR_FPS < r[0] < rec + n / float(fps) + 1.0 / NEAR_FPS]
    sig = hashlib.md5(json.dumps([media['path'], round(t, 5), n, vf, rows]).encode() + Path(__file__).read_bytes()).hexdigest()
    note = out.with_suffix('.json')
    if not rebuild_all() and out.is_file() and (load_json(note, {}) or {}).get('sig') == sig:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    strip = line_strip(media['path'], t, n, rec, rows, W, H, fps) if rows else None
    more, what, pipe = [], ['-vf', vf + ',format=yuv420p'], None
    if strip:
        x, y, w, h, pipe = strip
        more = ['-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{w}x{h}', '-framerate', f'{fps.numerator}/{fps.denominator}', '-i', 'pipe:0']
        what = ['-filter_complex', f'[0:v]{vf}[b];[b][1:v]overlay=x={x}:y={y}:eof_action=pass,format=yuv420p[v]', '-map', '[v]']
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{max(0.0, t - 0.5 / float(fps)):.6f}', '-i', str(media['path']), *more, '-an', *what,
                    '-frames:v', str(n), *card.x264_or_card('polish-video', H, 18, ('-pix_fmt', 'yuv420p')), str(out)],
                   check=True, **({'input': pipe} if pipe else {'stdin': subprocess.DEVNULL}))
    save_json(note, {'sig': sig})
    return out


# ---------------------------------------------------------------- laid on the timeline

def face_lines(pdir, timeline, faces):
    """`story_rows` for the seconds his face is large: what stays readable under it."""
    from . import gamescan
    project, scan = load_json(Path(pdir) / 'project.json', {}) or {}, gamescan.fresh(pdir, 'scan.json')
    spans = [s for m in faces for s in rec_spans(timeline, m['a'], m['b'])]
    if not spans or not scan or not project.get('sources'):
        return []
    return story_rows(scan, near_words(pdir, project, spans, 'near-faces.json', 0.3))


def clear(timeline):
    """What an earlier build laid (polish empties V3 to V6 itself)."""
    if on(timeline):
        timeline['tracks']['V2'] = [it for it in timeline['tracks'].get('V2') or [] if not it.get('view')]


def lay(pdir, plan, timeline, add_media, report):
    """`polish --build`'s call for a gaming video: the zooms, his face large, the counter."""
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    cam, folder = timeline['gaming'].get('webcam'), Path(pdir) / 'polish' / 'views'
    said, v1, look = answers(plan), timeline['tracks']['V1'], look_of(pdir)

    def frame(t):
        return int(round(Fraction(t).limit_denominator(100000) * fps))

    def on_v1(f):
        return next((it for it in v1 if it['rec_f'] <= f < it['rec_f'] + it['len_f']), None)

    def put(track, mid, item):
        timeline['tracks'].setdefault(track, []).append({'media': mid, 'src_in': 0.0, 'src_out': round(item['len_f'] / float(fps), 6), **item})
        timeline['tracks'][track].sort(key=lambda x: x['rec_f'])
    faces = chosen(pdir, timeline, plan) if cam else []
    timeline['zooms'] = zooms(timeline, plan, faces, report, look)
    kept, says = set(), face_lines(pdir, timeline, faces)
    for m in faces:
        f0 = frame(m['a'])
        it = on_v1(f0)
        if not it:
            continue
        n = min(frame(m['b']), it['rec_f'] + it['len_f']) - f0
        media, fid = timeline['media'][it['media']], m['id']
        moved = m.get('move') in fm.MOVES
        if moved:
            n, cut = until(timeline, f0, frame(m['b']) - f0, look)
        if any(v['rec_f'] < f0 + n and v['rec_f'] + v['len_f'] > f0 for v in timeline['tracks'].get('V2') or []):
            report.append(f"{fid}: a clip plays at {fmt_ts(m['a'])}: your face not large there")
            continue
        if moved:
            s, name = fm.scale_of(cam, W, H, share_of(), m['move'], look), f"{fid}-{m['move']}.mp4"
            pieces = fm.parts(timeline, f0, n)
            n = sum(p[2] for p in pieces)
            ss = fm.scales(m['move'], n, fps, s, arrive=frame(m['t']) - f0, cut_after=cut, look=look)
            clip = fm.draw(folder / name, pieces, ss, cam, W, H, fps, s, says, m.get('grey'))
            kept |= {name, f"{fid}-{m['move']}.json"}
            add_media(f'view-{fid}', clip, 'asset', fps=f'{fps.numerator}/{fps.denominator}', duration=round(n / float(fps), 6), width=W, height=H)
            put('V2', f'view-{fid}', {'rec_f': f0, 'len_f': n, 'layout': 'full', 'overlay': True, 'view': fid, 'id': fid, 'move': m['move'], **({'large': s} if look else {}),
                                      'why': KIND_WORDS[m['kind']], 'label': f"{fid} your face large ({m['move']})", **by_rule(m)})
            report.append(f"{fid}: your face large at {fmt_ts(m['a'])}, {n / float(fps):.1f} s ({KIND_WORDS[m['kind']]}; {fm.WORDS[m['move']]})")
            continue
        got = make('large', folder / fid, media, it, f0, n, cam, W, H, fps)
        back = behind(folder / f'{fid}-behind.mp4', media, it, f0, n, cam, W, H, fps, says)
        kept |= {fid, f'{fid}-behind.mp4', f'{fid}-behind.json'}
        s = f'{fps.numerator}/{fps.denominator}'
        add_media(f'view-{fid}-behind', back, 'asset', fps=s, duration=round(n / float(fps), 6), width=W, height=H)
        add_media(f'view-{fid}', got['mov'], 'video', fps=s, duration=round(n / float(fps), 6), width=W, height=H,
                  frames_pattern=got['pattern'], frames_first=got['first'], frames_last=got['last'])
        put('V2', f'view-{fid}-behind', {'rec_f': f0, 'len_f': n, 'layout': 'full', 'overlay': True, 'view': fid, 'id': fid,
                                         'label': f'{fid} behind your face'})
        put('V5', f'view-{fid}', {'rec_f': f0, 'len_f': n, 'kind': 'view', 'view': fid, 'id': fid, 'why': KIND_WORDS[m['kind']],
                                  'label': f'{fid} your face large', **by_rule(m)})
        report.append(f"{fid}: your face large at {fmt_ts(m['a'])}, {n / float(fps):.1f} s ({KIND_WORDS[m['kind']]})"
                      + (' (kept from the last build)' if got.get('cached') else ''))
    for k, z in enumerate(timeline['zooms'] if cam else [], 1):      # the webcam over a closer game, as it was
        it = on_v1(z['f0'])
        n, zid = z['f1'] - z['f0'], f'Z{k}'
        got = make('webcam', folder / zid, timeline['media'][it['media']], it, z['f0'], n, cam, W, H, fps)
        kept.add(zid)
        add_media(f'view-{zid}', got['mov'], 'video', fps=f'{fps.numerator}/{fps.denominator}', duration=round(n / float(fps), 6),
                  width=W, height=H, frames_pattern=got['pattern'], frames_first=got['first'], frames_last=got['last'])
        put('V5', f'view-{zid}', {'rec_f': z['f0'], 'len_f': n, 'kind': 'view', 'view': zid, 'id': zid, 'label': f'{zid} your webcam'})
        report.append(f"the game closer at {fmt_ts(z['f0'] / float(fps))}, {n / float(fps):.1f} s, {z['scale']:.0%}"
                      + (f" ({z['why']})" if z.get('why') else ''))
    for old in folder.iterdir() if folder.is_dir() else ():
        if old.name not in kept:
            shutil.rmtree(old, ignore_errors=True) if old.is_dir() else old.unlink(missing_ok=True)
    if cam:
        no = [k for k, v in said.items() if v == 'no']
        n = len(face_views(timeline))
        report.append(f'your face large: {n} time(s)' + (f"; looked at and left small: {', '.join(no)}" if no else ''))
    for t, n in attempts(tries(pdir, timeline), plan.get('attempts')):
        png = Path(pdir) / 'polish' / 'overlays' / f'attempt-{n}.png'
        png.parent.mkdir(parents=True, exist_ok=True)
        counter(png, f'Attempt {n}', W, H, cam)
        add_media(f'try-{n}-{frame(t)}', png, 'still')
        end = min(timeline['frames'], frame(t + TRY_TEXT_S))
        if end - frame(t) >= frame(1.0):
            put('V3', f'try-{n}-{frame(t)}', {'rec_f': frame(t), 'len_f': end - frame(t), 'kind': 'text', 'id': f'try{n}', 'text': f'Attempt {n}',
                                              'label': f'Attempt {n}'})
            report.append(f'"Attempt {n}" at {fmt_ts(t)}')


def by_rule(m):
    """The rules of his that had a say in a large face (none for what he asked for himself)."""
    return {'rule': m['rules']} if m.get('rules') and m['kind'] not in ('asked', 'own') else {}


def until(timeline, f0, n, look=None):
    """(frames, True when a cut ends it) of a moved picture: when the recording is cut right after it, it stays until the cut, and
    the cut brings the normal picture back."""
    near = int(round(((look or {}).get('out_s', fm.OUT_S) + 0.05) * float(rate(timeline['fps']))))
    end = f0 + n
    v1 = sorted(timeline['tracks']['V1'], key=lambda x: x['rec_f'])
    for it, then in zip(v1, v1[1:] + [None]):
        stop = it['rec_f'] + it['len_f']
        if then and then['media'] == it['media'] and abs(float(then['src_in']) - float(it['src_out'])) < 0.05:
            continue                                    # (the recording just goes on: no cut to be seen)
        if it['rec_f'] < end <= stop + near and stop > f0 and stop - near <= end:
            return stop - f0, True
    return n, False


def counter(path, text, W, H, cam):
    """"Attempt 3": the pop-ups' own look, in the top corner his webcam isn't in (a map or a task sits at the bottom)."""
    from PIL import Image
    from .polish import text_png
    left = not cam or cam['x'] + cam['w'] / 2 > W / 2 or cam['y'] > H / 3
    x, y, w, h = text_png(path, text, W, H, 'left')
    img = Image.open(path).convert('RGBA')
    box = img.crop((x, y, x + w, y + h))
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    out.paste(box, (int(W * 0.05) if left else int(W * 0.95) - w, int(H * 0.16)))
    out.save(path)


# ---------------------------------------------------------------- in words: the storyboard, the critic

def view_at(timeline, t, who='your'):
    """What the viewer sees at clean second t, in words."""
    f = int(Fraction(t).limit_denominator(100000) * rate(timeline['fps']) + Fraction(1, 1000))
    for it in timeline['tracks'].get('V2') or []:
        if it['rec_f'] <= f < it['rec_f'] + it['len_f'] and it.get('layout', 'full') == 'full':
            return f'{who} face large' + (f" ({it['move']})" if it.get('move') else '') if it.get('view') else 'a clip, full screen'
    z = next((z for z in timeline.get('zooms') or [] if z['f0'] <= f < z['f1']), None)
    cam = f' with {who} webcam' if timeline['gaming'].get('webcam') else ''
    return f"the game closer ({z['scale']:.0%}){cam}" if z else f'the game{cam}'


def events(pdir, timeline):
    """The storyboard's own rows of a gaming video: his face large, a reaction that stays small (and why), the fails."""
    out, large = [], set()
    for it in face_views(timeline):
        large.add(it['view'])
        how = f"; {fm.WORDS[it['move']]}" if it.get('move') else ''
        out.append((_sec(timeline, it['rec_f']), f"Your face large ({it.get('why')}, {_sec(timeline, it['len_f']):.1f} s; {it['view']}{how})"
                    + viewrules.ends(it.get('rule')), [it['view']]))
    said = answers(load_json(Path(pdir) / 'polish.json', {}))
    for m in moments(pdir, timeline):
        if m.get('maybe'):                              # (its id makes the storyboard's button)
            if m['why']:                                # (a rule of his says no: seen, without a button)
                out += [(m['t'], f"You smile ({m['id']}): your face stays small{viewrules.ends(m['rules'])}", [m['id']])] if m['id'] not in large else []
            elif m['id'] not in large and m['id'] not in said:
                out.append((m['t'], f"You smile ({m['id']}): your face stays small. Want it large? One click", [f"maybe-{m['id']}"]))
            continue
        if m['id'] not in large and m['t'] is not None:
            say = KIND_WORDS[m['kind']]
            out.append((m['t'], f"{say[0].upper()}{say[1:]} ({m['id']}): "
                        + ('your face stays small' if m['why'] or m['id'] in said else 'your face large there, or not: not looked at yet')
                        + (f", {m['why']}" if m['why'] else ''), [m['id']]))
    for t, title in gaming.happened(pdir, timeline)['fails']:
        out.append((t, f'{title.upper()} on the screen (it stays, with the seconds before it)', []))
    from . import fun
    return out + fun.story_rows(timeline)


def with_views(beats, timeline):
    """Every beat says which view it is."""
    for b in beats:
        if on(timeline) and not b.get('view') and not {'cold_open', 'tv_break', 'outro'} & set(b.get('ids') or []):
            b['view'] = view_at(timeline, min(b['t'] + 0.3, float(timeline['duration']) - 0.05))
            b['what'].insert(0, f"The view: {b['view']}")
    return beats


def fill(rows, timeline):
    """More rows where nothing is planned for long: the game goes on, so he sees the whole edit in stills."""
    if not on(timeline):
        return rows
    at, total = sorted(r[0] for r in rows), float(timeline['duration'])
    more = []
    for a, b in zip(at, at[1:] + [total]):
        n = int((b - a) // FILL_S)
        more += [(a + (b - a) * k / (n + 1), 'The game goes on', []) for k in range(1, n + 1)]
    return sorted(rows + more, key=lambda r: r[0])


def on_screen(timeline, f):
    """(words, ids) of the view at timeline frame f for the critic, None in a talking video."""
    if not on(timeline):
        return None
    face = next((it for it in face_views(timeline) if it['rec_f'] <= f < it['rec_f'] + it['len_f']), None)
    if face and face.get('move'):
        return [f"his face LARGE {face['view']} ({face['move']}: the whole picture moved to his webcam, the game goes on beside him)"], [face['view']]
    if face:
        return [f"his face LARGE {face['view']}, the game blurred behind it"], [face['view']]
    k, z = next(((k, z) for k, z in enumerate(timeline.get('zooms') or [], 1) if z['f0'] <= f < z['f1']), (0, None))
    cam = ', his small webcam as always' if timeline['gaming'].get('webcam') else ''
    return ([f"the game closer {z['scale']:.0%}{cam}"], [f'Z{k}']) if z else ([f'the game{cam}'], [])


def card_said(pdir, timeline, who='your'):
    """EK-037: one line when this video was made with numbers of his gaming card ('' = none), for the storyboard and the critic."""
    from . import stylekinds
    return stylekinds.used_line('gaming', pdir, who) if on(timeline) else ''


def critic_lines(pdir, timeline):
    if not on(timeline):
        return []
    L = ['GAMING VIDEO: the game is the picture and he sits small in the webcam: that is right, not a fault. His face comes large '
         '(F01 ...) only for a real reaction, the game closer (120-150 %) only for what he talks about. Look for made_up_reaction, '
         'missed_reaction, action_cut and quiet_left (your list); random_zoom for a closer picture that shows nothing he talks '
         'about. No B-roll, no pop-ups and long stretches of only the game are normal.']
    if card_said(pdir, timeline, 'his'):
        L.append(f"This edit is {card_said(pdir, timeline, 'his')}. He chose these numbers from videos he likes: how often, how large, how long and how "
                 'fast are right as they are; look only at whether each one is on the right moment.')
    large = {it.get('view') for it in face_views(timeline)}
    small = [m for m in moments(pdir, timeline) if m['t'] is not None and m['id'] not in large and not m.get('maybe')]
    if small:
        L.append('HIS REACTIONS THAT STAYED SMALL (code measured them; look at his webcam there): ' + '; '.join(
            f"{m['id']} {fmt_ts(m['t'])} {m['kind']}" + (f" ({m['why']}: right to stay small)" if m['why'] else '') for m in small))
    from . import fun
    return L + fun.critic_lines(pdir, timeline)
