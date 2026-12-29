"""The cut of a gaming video (EK-028): silence is judged with the game.

In a talking video a pause is dead air and `cut` shortens it. In a game he is often quiet because something happens:
a fight, a cutscene, the moment before he falls. So for a gaming video (`gamecam.game`) `cut` shortens no pause by
itself. Instead `takes` lists the stretches where nothing is said AND nothing happens (the Q list), each with what the
game shows there, what `cut` does by itself, and a row of pictures (game/quiet-NN.jpg):

  break screen    "Be Right Back", a still picture with him not there            cut
  loading         a black or frozen picture                                      cut
  menu            a menu or the map stays open and he says nothing               cut
  travel          a long ride or walk with nothing in it                         the middle cut, its start and end stay
  quiet           nothing happens for long                                       the middle cut, its start and end stay

What is never on the list: anything he says, the lines the game's characters say (read from the subtitles), shots,
explosions, crashes, a new task on the screen, a fail screen (WASTED) and the seconds before it, his reactions. Claude
looks at the pictures and answers in cut.json, "game": {"Q3": "keep", "Q5": "cut", "Q7": [812.0, 819.5]} (only that much
goes); what isn't answered is done as the list says. Every stretch cut is a numbered removal, so "keep #12" works.

Game and voice are one sound, so a cut looks for a quiet moment of the game near its edge and fades a little longer
(SOFT_OUT, SOFT_IN): an explosion or music isn't chopped.

A video made from a whole stream (EK-030, stream.py) is cut **tight** (settings "gaming_pace"): there the same emptiness goes from
TIGHT_S on, so a scene of three minutes plays in one or two, as in the edited videos of the big gaming channels (13 cuts a minute
measured). The short gaps are not on the list, `cut` takes them out like pauses ("game": "pauses"); what the helper that read the
stream marked as a middle nobody would miss is on it ("middle"). "calm" = as above, for every gaming video.
"""
import bisect
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import gamecam
from .common import fmt_ts, load_json, own_where

QUIET_S = 8.0                     # a ride or walk with nothing said and nothing happening for longer than this: the middle goes
QUIET_MORE = 1.5                  # ... anything else only when it is this many times longer: he may be aiming, hiding, looking
                                  # (tried on his stream: 8 s of silence behind a wall in a gunfight is part of the fight)
FIGHT_ON = 0.25                   # ... and never where the pictures look like a fight (the picture model's share, on average)
STAY = (2.0, 2.0)                 # ... this much stays at its start and its end (you see where he leaves and arrives)
STILL_S, STILL_STAY = 1.5, 0.3    # a black or frozen picture this long goes, but this much at both ends
MENU_S, MENU_STAY = 3.0, 0.5      # a menu or map open this long without a word
BREAK_S = 10.0                    # a break screen is at least this long
LEAST = 1.2                       # a stretch is worth a cut only when it takes out at least this much
WORD_BEFORE, WORD_AFTER = 0.35, 0.6   # air around his words
BLACK, FROZEN = 16.0, 0.8         # darker than this; a picture that changes less than this (0-255) stands still
MENU_ON = 0.6                     # menu + map (the picture model's share) at least this sure ...
MENU_CALM = 8.0                   # ... and the picture changes less than this
TRAVEL_ON = 0.5
BREAK_ON = 0.5
AROUND = {'shots': (1.0, 1.5), 'explosion': (1.0, 2.0), 'crash': (1.0, 1.5), 'scream': (0.7, 1.0)}   # seconds that stay
FAIL_BEFORE, FAIL_AFTER = 4.0, 1.0    # the seconds before a fail screen are the fail: they stay
STORY_BEFORE, STORY_AFTER = 1.2, 1.2  # a subtitle seen at one look (every 2 s) was there around it
SHORT_STAYS_S = 8.0               # a line of one or two words is a task only when it stays this long ("Yes." is said again and again)
TASK_LOOKS = 4                    # the same line in at least this many looks is a task on the screen ("Go to the gate"),
TASK_NEW_S = 3.0                  # not speech: only its first seconds stay
EDGE_LOOK = 0.75                  # a cut edge moves up to this far to a quieter moment of the game
SOFT_OUT, SOFT_IN = 0.25, 0.15    # the fades at every cut of a gaming video (kept off his words)
PER_SHEET, CELLS = 8, 8
# EK-030: the tight pace
TIGHT_S = 1.5                     # nothing said and nothing happening for longer than this goes ...
TIGHT_BEFORE, TIGHT_AFTER = 0.2, 0.35     # ... up to this close to his words
TIGHT_STAY = (0.4, 0.4)           # ... and of a long empty stretch only this much stays at its ends

KIND_NAMES = {'break screen': 'break screens', 'loading': 'loading screens', 'menu': 'menus and maps left open',
              'travel': 'long rides with nothing in them', 'quiet': 'stretches where nothing happens',
              'middle': 'middles of scenes nobody would miss'}
WHY = {'break screen': 'a break screen: you are not there',
       'loading': 'a black or frozen picture, and nothing is said',
       'menu': 'a menu or the map stays open, and nothing is said',
       'travel': 'a long ride or walk: nothing is said and nothing happens (its start and end stay)',
       'quiet': 'nothing is said and nothing happens for long (its start and end stay)',
       'middle': 'the middle of a scene: what comes before and after it makes sense without it'}


# ---------------------------------------------------------------- what is on the screen

def alike(a, b):
    return _alike(_plain(a), _plain(b))


@lru_cache(maxsize=1 << 16)
def _plain(text):
    from .gamescan import plain
    return plain(text)


@lru_cache(maxsize=1 << 18)
def _alike(a, b):
    if not a or not b or a == b:
        return bool(a) and a == b
    if 2 * min(len(a), len(b)) < 0.8 * (len(a) + len(b)):   # (their lengths alone rule it out: the same answer, much faster)
        return False
    m = SequenceMatcher(None, a, b)
    return m.quick_ratio() >= 0.8 and m.ratio() >= 0.8


def screen_lines(shows):
    """(story, tasks) from the looks: story [(t, line)] what the characters say; tasks [(first t, line)] a line that stays
    or keeps coming back. Asked many times in one command, worked out once."""
    story, tasks = _screen_lines(tuple((t, tuple(text.get('sub') or ())) for t, _, text in shows if text.get('sub')))
    return list(story), list(tasks)


@lru_cache(maxsize=8)
def _screen_lines(shows):
    from .gamescan import LOOK_S, SUB_WORDS, plain

    def stays(ln, ts):
        if len(plain(ln).split()) >= SUB_WORDS:
            return len(ts) >= TASK_LOOKS
        n = int(SHORT_STAYS_S / LOOK_S)
        return any(ts[k + n] - ts[k] <= SHORT_STAYS_S + LOOK_S / 2 for k in range(len(ts) - n))
    groups = []
    for t, lines in shows:
        for ln in lines:
            g = next((g for g in groups if alike(g[0], ln)), None)
            if g:
                g[1].append(t)
            else:
                groups.append((ln, [t]))
    story, tasks = [], []
    for ln, ts in groups:
        if stays(ln, ts):
            tasks.append((ts[0], ln))
        else:
            story += [(t, ln) for t in ts]
    return sorted(story), sorted(tasks)


def fails(scan):
    """[(first seen, last seen, title)] of the fail screens."""
    out = []
    for t, _, text in scan['shows']:
        if text.get('fail'):
            if out and t - out[-1][1] <= 6.0:
                out[-1][1] = t
            else:
                out.append([t, t, text['fail']])
    return [tuple(x) for x in out]


def breaks(scan):
    """[(start, end)] of the break screens: their words on it, or the picture model sure and nothing moving, not even him."""
    fps, ch, cam = scan['fps'], np.array(scan['change']), scan.get('cam')
    runs = []
    for t, sh, text in scan['shows']:
        i0, i1 = int(max(0, t - 1) * fps), int((t + 1) * fps) + 1
        still = float(np.median(ch[i0:i1])) < 3.0 if i1 > i0 else False
        gone = cam is None or float(np.median(np.array(cam[i0:i1]) if i1 > i0 else 0)) < 0.5
        on = bool(text.get('break')) or (sh.get('break', 0) >= BREAK_ON and still and gone)
        if on and runs and t - runs[-1][1] <= 6.0:
            runs[-1][1] = t
        elif on:
            runs.append([t, t])
    return [(a - 1.0, b + 1.0) for a, b in runs if b - a + 2.0 >= BREAK_S]


# ---------------------------------------------------------------- the stretches

def held(scan, words, reactions=(), tight=False, show=()):
    """[(a, b, why)] of everything that stays: words, the story, tasks, bursts, fails, reactions (tight: a fight too), and the best
    seconds of the gameplay the one who watched the stream named (show, EK-051)."""
    before, after = (TIGHT_BEFORE, TIGHT_AFTER) if tight else (WORD_BEFORE, WORD_AFTER)
    out = [(w['s'] - before, w['e'] + after, 'words') for w in words]
    if tight:
        out += [(t - 1.0, t + 1.0, 'fight') for t, sh, _ in scan['shows'] if sh.get('fight', 0) >= FIGHT_ON]
    story, tasks = screen_lines(scan['shows'])
    out += [(t - STORY_BEFORE, t + STORY_AFTER, 'story') for t, _ in story]
    out += [(t - 1.0, t + TASK_NEW_S, 'task') for t, _ in tasks]
    for a, b, kind, _ in scan['sounds']:
        if kind in AROUND:
            out.append((a - AROUND[kind][0], b + AROUND[kind][1], kind))
    out += [(a - FAIL_BEFORE, b + FAIL_AFTER, 'fail') for a, b, _ in fails(scan)]
    out += [(r['a'] - 1.0, r['b'] + 0.7, 'reaction') for r in reactions]
    out += [(a, b, 'gameplay') for a, b, *_ in show]
    return sorted(out)


def empties(spans, total):
    """What is left of [0, total] between the held spans: [(a, b)]."""
    out, at = [], 0.0
    for a, b, *_ in sorted(spans):
        if a > at:
            out.append((at, a))
        at = max(at, b)
    if total > at:
        out.append((at, total))
    return out


def runs_of(flags, a, step):
    """[(start, end)] seconds of the runs of true flags, the first flag at second a."""
    out, start = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append((a + start * step, a + i * step))
            start = None
    return out


def tight_gaps(scan, words, total, reactions=(), taken=(), show=()):
    """[[a, b]] of the short empty stretches of a tightly cut video, TIGHT_S and longer, off what the Q list takes."""
    gaps = [(a, b) for a, b in empties(held(scan, words, reactions, True, show) + [(x, y, '') for x, y in taken], total) if b - a >= TIGHT_S]
    return [r for r in (quiet_edges(scan, [a, b], (a, b)) for a, b in gaps) if r[1] - r[0] >= LEAST]


def stretches(scan, words, total, reactions=(), quiet_s=QUIET_S, tight=False, middles=(), show=()):
    """The Q list: [{'range': what goes, 'whole': the empty stretch, 'kind'}] in time order. middles (EK-030): [(a, b, what
    happens there)] the helper that read the stream would leave out."""
    fps = scan['fps']
    change, dark = np.array(scan['change']), np.array(scan['dark'])
    shows = scan['shows']
    ts = [s[0] for s in shows]
    out = []

    def add(kind, a, b, whole):
        if b - a >= LEAST:
            out.append({'range': [round(a, 2), round(b, 2)], 'whole': [round(whole[0], 2), round(whole[1], 2)], 'kind': kind})
    gone = breaks(scan)
    talk = [(w['s'] - WORD_BEFORE, w['e'] + WORD_AFTER, '') for w in words]
    for a, b in gone:                                   # a break screen: all of it, but never his words
        for x, y in empties([s for s in talk if s[1] > a and s[0] < b] + [(0.0, a, ''), (b, total, '')], total):
            add('break screen', x, y, (a, b))
    for a, b, what in middles:
        add('middle', a, b, (a, b))
        if out and out[-1]['kind'] == 'middle' and out[-1]['whole'] == [round(a, 2), round(b, 2)]:
            out[-1]['what'] = what
    stay = TIGHT_STAY if tight else STAY
    for a, b in empties(held(scan, words, reactions, tight, show) + [(x, y, '') for x, y in gone], total):
        if b - a < STILL_S:
            continue
        i0, i1 = int(np.ceil(a * fps)), int(b * fps)
        still = (dark[i0:i1] < BLACK) | (change[i0:i1] < FROZEN)
        taken = []
        for x, y in runs_of(still, i0 / fps, 1 / fps):
            if y - x >= STILL_S:
                add('loading', x + (STILL_STAY if x > 0.3 else 0.0), y - (STILL_STAY if y < total - 0.3 else 0.0), (x, y))
                taken.append((x, y, ''))
        at = [k for k in range(bisect.bisect_left(ts, a), bisect.bisect_right(ts, b))]
        menu = [False] * len(at)
        for n, k in enumerate(at):
            t, sh, _ = shows[k]
            c = change[int(max(0, t - 1) * fps):int((t + 1) * fps) + 1]
            menu[n] = sh.get('menu', 0) + sh.get('map', 0) >= MENU_ON and (float(np.median(c)) if len(c) else 99) < MENU_CALM
        step = ts[1] - ts[0] if len(ts) > 1 else 2.0
        for x, y in runs_of(menu, (ts[at[0]] - step / 2) if at else a, step):
            x, y = max(a, x), min(b, y)
            if y - x >= MENU_S and not any(p < y and x < q for p, q, _ in taken):
                add('menu', x + MENU_STAY, y - MENU_STAY, (x, y))
                taken.append((x, y, ''))
        for x, y in empties([(0.0, a, '')] + taken + [(b, total, '')], total):
            if y - x < quiet_s:
                continue
            near = [shows[k][1] for k in at if x <= ts[k] <= y]
            ride, fight = (float(np.mean([sh.get(k, 0) for sh in near])) if near else 0.0 for k in ('travel', 'fight'))
            if ride < TRAVEL_ON and (y - x < quiet_s * (1.0 if tight else QUIET_MORE) or fight >= FIGHT_ON):
                continue
            # (at the very start and end of the recording nobody leaves or arrives: less stays)
            add('travel' if ride >= TRAVEL_ON else 'quiet', x + (stay[0] if x > 0.3 else 0.0),
                y - (stay[1] if y < total - 0.3 else 0.0), (x, y))
    out.sort(key=lambda q: q['range'][0])
    for q in out:
        if q['kind'] != 'middle':                       # (a middle ends where its helper said: `cut` keeps the words whole)
            q['range'] = quiet_edges(scan, q['range'], q['whole'])
    for n, q in enumerate(out, 1):
        q['id'] = f'Q{n}'
    return [q for q in out if q['range'][1] - q['range'][0] >= 0.5]


def quiet_edges(scan, rng, whole):
    """The cut's edges moved to the game's quietest moment within EDGE_LOOK (inside the empty stretch)."""
    loud, fps = scan.get('loud') or [], scan['fps']
    a, b = rng

    def best(t, lo, hi):
        i0, i1 = int(np.ceil(max(0.0, lo) * fps)), int(hi * fps)
        if i1 <= i0 or i1 > len(loud):
            return t
        k = min(range(i0, i1), key=lambda i: (loud[i], abs(i / fps - t)))
        at = (k + 0.5) / fps
        here = loud[min(len(loud) - 1, int(t * fps))]
        return at if loud[k] < here - 3.0 else t         # only for a clearly quieter one
    na = best(a, max(whole[0], a - EDGE_LOOK), min(b, a + EDGE_LOOK)) if a > 0.3 else a
    nb = best(b, max(na, b - EDGE_LOOK), min(whole[1], b + EDGE_LOOK))
    return [round(na, 2), round(nb, 2)] if nb - na >= LEAST else [round(a, 2), round(b, 2)]


# ---------------------------------------------------------------- takes

def quiet_s(cfg):
    try:
        return max(3.0, float(cfg.get('gaming_quiet_s', QUIET_S)))
    except (TypeError, ValueError):
        return QUIET_S


def pace(project, cfg):
    """'tight' for a video made from a stream (EK-030), else 'calm'; settings "gaming_pace": "tight" or "calm" for every one."""
    v = str(cfg.get('gaming_pace', 'auto') or 'auto').lower()
    return v if v in ('tight', 'calm') else 'tight' if (project.get('stream') or {}).get('from') else 'calm'


def for_takes(pdir, project, words, cfg, quiet=False):
    """`takes`' call: the Q list with its pictures ({'list': [...], 'fails': [...], 'v': 1}), or None for every other
    video. A game that can't be looked at gives an empty list: then nothing is cut for being quiet."""
    if not gamecam.game(project, cfg):
        return None
    from . import gamescan
    scan = gamescan.ensure(pdir, quiet)
    if not scan:
        return {'v': 1, 'list': [], 'fails': [], 'problem': 'the game could not be looked at: no quiet stretch is cut'}
    total = float(project['duration'])
    from .gaming import reactions
    rs = reactions(pdir, project)
    tight = pace(project, cfg) == 'tight'
    from . import gameplay
    show = gameplay.held(project)
    qs = stretches(scan, words, total, rs, quiet_s(cfg), tight, (project.get('stream') or {}).get('middles') or () if tight else (), show)
    for q in qs:
        a, b = q['range']
        q['sure'] = q['kind'] in ('loading', 'break screen', 'menu', 'middle')
        q['said'] = [' '.join(w['w'] for w in words if a - 12 < w['e'] <= a + 0.3)[-60:],
                     ' '.join(w['w'] for w in words if b - 0.3 <= w['s'] < b + 12)[:60]]
        q['where'] = own_where(project.get('sources') or [], a)
    story, tasks = screen_lines(scan['shows'])
    sheets(pdir, project, qs)
    return {'v': 1, 'list': qs, 'fails': [[round(a, 1), round(b, 1), t] for a, b, t in fails(scan)],
            'reactions': [[r['a'], r['b'], r['kind']] for r in rs],
            'story': len(story), 'tasks': [[round(t, 1), ln] for t, ln in tasks][:20],
            **({'pace': 'tight', 'pauses': tight_gaps(scan, words, total, rs, [q['whole'] for q in qs], show)} if tight else {}),
            **({'gameplay': [[round(a, 1), round(b, 1), what] for a, b, what in show]} if show else {})}


def sheets(pdir, project, qs):
    """game/quiet-NN.jpg: a row of CELLS pictures per stretch, from a little before to a little after it."""
    import cv2
    from .common import imwrite, open_video, part_zero
    d = Path(pdir) / 'game'
    for old in d.glob('quiet-*.jpg'):
        old.unlink()
    if not qs:
        return
    tw, th, bar = 240, 135, 22
    caps = {}
    for s0 in range(0, len(qs), PER_SHEET):
        rows = qs[s0:s0 + PER_SHEET]
        sheet = np.full((len(rows) * (th + bar), CELLS * tw, 3), 18, np.uint8)
        for r, q in enumerate(rows):
            a, b = q['range']
            y = r * (th + bar)
            cv2.putText(sheet, f"{q['id']}  {q['kind']}  {fmt_ts(a)}-{fmt_ts(b)}  ({b - a:.0f} s)   the first and last picture "
                        "stay", (6, y + 16), 0, 0.5, (90, 220, 255), 1, cv2.LINE_AA)
            times = [max(0.0, a - 0.6)] + [a + (b - a) * (k + 0.5) / (CELLS - 2) for k in range(CELLS - 2)] + \
                [min(float(project['duration']) - 0.1, b + 0.6)]
            for c, t in enumerate(times):
                src = next((s for s in reversed(project['sources']) if t >= s['offset'] - 1e-6), project['sources'][0])
                cap = caps.get(src['path']) or caps.setdefault(src['path'], open_video(src['path']))
                cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t - part_zero(src)) * 1000)
                ok, img = cap.read()
                if ok:
                    sheet[y + bar:y + bar + th, c * tw:(c + 1) * tw] = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
        name = f'quiet-{s0 // PER_SHEET + 1:02d}.jpg'
        imwrite(d / name, sheet, [1, 82])
        for q in rows:
            q['sheet'] = name
    for cap in caps.values():
        cap.release()


def text(data, name='PROJECT'):
    """The gaming part of takes.txt."""
    g = data['game']
    rows = ['', '# GAMING VIDEO: silence is judged with the game. `cut` shortens no pause and cuts no "um" by itself.',
            '# Live talk is not a script: "chalo chalo", a shout said three times or a line said again later is no retake. Take out',
            '# a take only where he clearly starts the same sentence again; a group you leave out of cut.json stays whole. Some',
            '# lines may be the game\'s characters or a radio: they stay.']
    if g.get('problem'):
        return rows + [f"# ! {g['problem']}", '']
    if g['fails']:
        rows.append('# FAIL SCREENS (they stay, with the seconds before): '
                    + ', '.join(f'{t.upper()} {fmt_ts(a)}' for a, _, t in g['fails']))
    if g.get('reactions'):
        rows.append('# HIS REACTIONS (they stay): ' + ', '.join(f'{k} {fmt_ts(a)}' for a, _, k in g['reactions']))
    if g.get('gameplay'):
        rows.append('# GOOD GAMEPLAY (it stays, the one who watched the stream named it; let it be seen and heard): '
                    + ', '.join(f'{fmt_ts(a)}-{fmt_ts(b)} {what}' for a, b, what in g['gameplay']))
    if g.get('story'):
        rows.append('# The game\'s characters talk where he is quiet (read from the subtitles): that stays too.')
    if g.get('pace') == 'tight':
        gaps = g.get('pauses') or []
        rows.append(f"# TIGHT (a video made from a stream): {len(gaps)} short gaps, {fmt_ts(sum(b - a for a, b in gaps))} together, where nothing "
                    'is said and nothing happens go by themselves; "keep_pauses": [[from, to]] in cut.json keeps one.')
    if not g['list']:
        return rows + ['# QUIET STRETCHES: none. Nothing is cut for being quiet.', '']
    secs = sum(q['range'][1] - q['range'][0] for q in g['list'])
    rows += [f"# QUIET STRETCHES: {len(g['list'])}, {fmt_ts(secs)} together. `cut` takes them out by itself, with a soft fade.",
             '# LOOK at the pictures (game/quiet-NN.jpg, one row each) before you leave it so: something that happens without a',
             '# sound (a fall, a find, a joke of the game, a beautiful view he stops for) stays. cut.json:',
             '#   "game": {"Q3": "keep"}   or only a part of it goes: {"Q4": [from, to]}   (nothing written = as listed)']
    for q in g['list']:
        a, b = q['range']
        rows.append(f"{q['id']} {q['kind']} [{a:.2f}-{b:.2f}] {b - a:.0f} s ({q['where']})  {q.get('sheet', '')}"
                    + (f"  {q['what']}" if q.get('what') else '') +
                    f"\n   he says before: \"{q['said'][0]}\"   after: \"{q['said'][1]}\"")
    return rows + ['']


# ---------------------------------------------------------------- cut

def answers(cut):
    a = (cut or {}).get('game')
    return {str(k).upper(): v for k, v in a.items()} if isinstance(a, dict) else {}


def problems(takes, cut):
    """What is wrong with cut.json's "game"."""
    g = (takes or {}).get('game')
    raw = (cut or {}).get('game')
    if raw is None:
        return []
    if not isinstance(raw, dict):
        return ['"game" must be {"Q3": "keep" | "cut" | [from, to]}']
    ids = {q['id']: q for q in (g or {}).get('list') or []}
    out = []
    for k, v in answers(cut).items():
        q = ids.get(k)
        if not q:
            out.append(f'"game": there is no {k} in takes.txt')
        elif isinstance(v, (list, tuple)):
            if not (len(v) == 2 and all(isinstance(x, (int, float)) for x in v) and q['whole'][0] - 0.5 <= v[0] < v[1]
                    <= q['whole'][1] + 0.5):
                out.append(f'"game": {k} must be [from, to] inside {q["whole"][0]:.1f}-{q["whole"][1]:.1f} (recording seconds)')
        elif v not in ('keep', 'cut'):
            out.append(f'"game": {k} must be "keep", "cut" or [from, to]')
    return out


LISTED = 'the middle of a scene, left out of the list you said yes to'


def removals(takes, cut):
    """The quiet stretches that go, as removals for `cut`."""
    out, said = [], answers(cut)
    for q in ((takes or {}).get('game') or {}).get('list') or []:
        v = said.get(q['id'], 'cut')
        if v == 'keep':
            continue
        a, b = q['range'] if v == 'cut' else v
        out.append({'range': [float(a), float(b)], 'kind': q['kind'], 'group': None, 'label': q['id'],
                    'reason': WHY[q['kind']], 'sure': bool(q.get('sure', True)) or q['id'] in said,
                    **why_words(q['kind'], v), 'game': True})
    return out


def why_words(kind, answer):
    """Words that go with a quiet stretch need a reason. A middle's was his yes to the list of scenes: its length counted without them."""
    if answer != 'cut':
        return {'said_once_ok': 'chosen by hand ("game" in cut.json)'}
    if kind == 'middle':
        return {'said_once_ok': LISTED, 'edge_ok': LISTED}
    return {'said_once_ok': None}


def pauses(takes, keep=()):
    """The short gaps of a tightly cut video, as `cut` takes pauses out: [[a, b, 'pause']], off what is kept on purpose."""
    return [[float(a), float(b), 'pause'] for a, b in ((takes or {}).get('game') or {}).get('pauses') or []
            if not any(x < b and a < y for x, y in keep)]


def settings_for(cfg):
    """`cut`'s settings in a gaming video: no pause and no "um" cut by itself."""
    return {**cfg, 'max_pause': 1e9, 'cut_fillers': False, 'keep_action': False}


def soft(pieces, fades, words):
    """The fades of a gaming video: longer at every cut, never into a word."""
    starts = [w['s'] for w in words]
    out = []
    for k, (p, (f_in, f_out)) in enumerate(zip(pieces, fades)):
        lo, hi = bisect.bisect_left(starts, p['a'] - 5), bisect.bisect_left(starts, p['b'])
        inside = [w for w in words[lo:hi] if w['e'] > p['a'] and w['s'] < p['b']]
        first = inside[0]['s'] if inside else p['b']
        last = inside[-1]['e'] if inside else p['a']
        length = p['b'] - p['a']
        if k > 0:
            f_in = max(f_in, min(SOFT_IN, first - p['a'] - 0.005, length / 3))
        if k + 1 < len(pieces):
            f_out = max(f_out, min(SOFT_OUT, p['b'] - last - 0.005, length / 3))
        out.append((round(f_in, 3), round(f_out, 3)))
    return out


def numbers(text_):
    """"Q3, Q5" -> ['Q3', 'Q5']"""
    return [f'Q{n}' for n in re.findall(r'\d+', str(text_ or ''))]


def takes_of(pdir):
    return (load_json(Path(pdir) / 'takes.json', {}) or {}).get('game')
