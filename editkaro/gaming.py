"""The views of a gaming video (EK-028): his face large when he really reacts, the game closer where he talks about it.

(built in phase 2; here: what counts as a reaction)
"""
from pathlib import Path

import numpy as np

from .common import load_json

# a reaction, from his expression 8 times a second (docs/research.md: measured on his own stream). A laugh or shock while he
# only talks must not count: a mouth open on "ee" reads as 0.6-0.9 happy for half a second, a real grin 0.95 and more.
LAUGH_ON, LAUGH_S = 0.95, 0.4     # happiness at least this, for this long
SHOCK_ON, SHOCK_S = 0.85, 0.3     # surprise
FAIL_ON, FAIL_S = 0.80, 0.35      # right after a fail screen less is enough: something did happen
FAIL_FROM, FAIL_TO = -2.0, 6.0    # ... from this long before the screen until this long after
CHEER_ON, CHEER_S = 0.50, 0.4     # both hands up beside his face, and at least a smile
BROLL_LINE = ('GAMING VIDEO: the game is the picture. Plan a clip only where he asks for one, or names another game, a film or a '
              'person and it helps to see it; never over a fight, a fail or what the game\'s characters say. No face covers.')
GAP_S = 0.26                      # one picture that missed it doesn't end it
JOIN_S = 1.5                      # two this close are one


def held_runs(ts, flags, hold, step, gap=GAP_S):
    """[(first index, last index)] of the runs of true flags at least `hold` s long, small gaps bridged."""
    out, start, last = [], None, None
    for i in range(len(flags) + 1):
        f = i < len(flags) and flags[i]
        if f:
            if start is None or ts[i] - ts[last] > gap + step:
                if start is not None and ts[last] - ts[start] + step >= hold - 1e-6:
                    out.append((start, last))
                start = i
            last = i
        elif i == len(flags) and start is not None and ts[last] - ts[start] + step >= hold - 1e-6:
            out.append((start, last))
    return out


def hands_up(s):
    """Both hands beside or above his face (the middle of each hand higher than his chin)."""
    face, hands = s.get('face'), s.get('hands') or []
    if not face or len(hands) < 2:
        return False
    chin = face[1] + 1.15 * face[3]
    return all(np.mean([p[1] for p in h]) < chin for h in hands[:2])


def find(samples, fps, fails=()):
    """[{'a', 'b', 'peak', 'kind': 'laugh' | 'shock' | 'fail' | 'cheer', 'score'}] in the samples' own times."""
    got = [s for s in samples if s.get('face') and s.get('ex')]
    if not got:
        return []
    ts = np.array([s['t'] for s in got])
    happy = np.array([s['ex'].get('happiness', 0.0) for s in got])
    shock = np.array([s['ex'].get('surprise', 0.0) for s in got])
    up = np.array([hands_up(s) for s in got])
    step, out = 1 / fps, []

    def add(kind, value, flags, hold):
        for i, j in held_runs(ts, flags, hold, step):
            k = i + int(np.argmax(value[i:j + 1]))
            out.append({'a': round(float(ts[i]), 2), 'b': round(float(ts[j]) + step, 2), 'peak': round(float(ts[k]), 2),
                        'kind': kind, 'score': round(float(value[k]), 2)})
    add('laugh', happy, happy >= LAUGH_ON, LAUGH_S)
    add('shock', shock, shock >= SHOCK_ON, SHOCK_S)
    near = np.zeros(len(ts), bool)
    for a, b, *_ in fails:
        near |= (ts >= a + FAIL_FROM) & (ts <= b + FAIL_TO)
    both = np.maximum(happy, shock)
    add('fail', both, near & (both >= FAIL_ON), FAIL_S)
    add('cheer', happy, up & (happy >= CHEER_ON), CHEER_S)
    out.sort(key=lambda r: r['a'])
    joined = []
    for r in out:
        if joined and r['a'] - joined[-1]['b'] <= JOIN_S:
            last = joined[-1]
            if r['score'] > last['score'] or (r['kind'] in ('fail', 'cheer') and last['kind'] == 'laugh'):
                last.update(kind=r['kind'], peak=r['peak'], score=r['score'])
            last['b'] = max(last['b'], r['b'])
        else:
            joined.append(dict(r))
    return joined


def reactions(pdir, project=None):
    """His reactions in recording seconds, from what `takes` measured ([] without a webcam or a look)."""
    from . import gamecut, gamescan
    face, scan = gamescan.fresh(pdir, 'face.json'), gamescan.fresh(pdir, 'scan.json')
    if not face:
        return []
    return find(face['samples'], face['fps'], gamecut.fails(scan) if scan else ())


# ---------------------------------------------------------------- the game's moments in the edit

def clean_of(timeline, t):
    """The clean second of recording second t, or None when that moment was cut out."""
    from fractions import Fraction
    from .common import rate
    fps = rate(timeline['fps'])
    for it in timeline['tracks']['V1']:
        a, b = it.get('rec_range') or (None, None)
        if a is not None and a <= t < b:
            return float(Fraction(it['rec_f']) / fps) + (t - a)
    return None


def happened(pdir, timeline):
    """What the game shows and he does, in clean seconds: {'fails': [(t, title)], 'story': [(t, line)], 'tasks': [(t, line)],
    'sounds': [(t, kind)], 'reactions': [{... 'a', 'b', 'peak' clean, 'rec' the recording's peak}]}."""
    from . import gamecut, gamescan
    scan = gamescan.fresh(pdir, 'scan.json')
    if not scan:
        return {'fails': [], 'story': [], 'tasks': [], 'sounds': [], 'reactions': []}

    def move(rows):
        return [(round(c, 2), what) for t, what in rows if (c := clean_of(timeline, t)) is not None]
    story, tasks = gamecut.screen_lines(scan['shows'])
    out = {'fails': move([(a, t) for a, _, t in gamecut.fails(scan)]), 'story': move(story), 'tasks': move(tasks),
           'sounds': move([((a + b) / 2, k) for a, b, k, _ in scan['sounds'] if k != 'music']), 'reactions': []}
    for r in reactions(pdir):
        c = clean_of(timeline, r['peak'])
        if c is not None:
            out['reactions'].append({**r, 'rec': r['peak'], 'a': round(c - (r['peak'] - r['a']), 2),
                                     'b': round(c + (r['b'] - r['peak']), 2), 'peak': round(c, 2)})
    return out


def same_lines(rows, gap=4.0):
    """Story lines seen at several looks said once: [(first t, line)]."""
    from .gamecut import alike
    out = []
    for t, ln in rows:
        if any(alike(ln, x) and t - at <= 12.0 for at, x in out[-3:]):
            continue
        out.append((t, ln))
    return out


def reader_lines(pdir, timeline):
    """What the reader is told about the game (clean times)."""
    from .common import fmt_ts
    h = happened(pdir, timeline)
    cam = timeline['gaming'].get('webcam')
    L = ['GAMING VIDEO: each picture shows the whole game' + (' and, under it, his webcam larger' if cam else ' (he is not in '
         'the picture)') + '. The openings, jokes and marks are about what happens in the game and what he says to it.']
    if h['fails']:
        L.append('FAIL SCREENS: ' + ', '.join(f'{t.upper()} at {fmt_ts(at)}' for at, t in h['fails']))
    if h['reactions']:
        L.append('HIS REACTIONS (his face, measured; look at the picture): ' + ', '.join(
            f"{r['kind']} {fmt_ts(r['a'])}-{fmt_ts(r['b'])}" for r in h['reactions']))
    if h['sounds']:
        L.append('LOUD IN THE GAME: ' + ', '.join(f'{k} {fmt_ts(t)}' for t, k in h['sounds'][:40]))
    if h['tasks']:
        L.append('TASKS ON THE SCREEN: ' + ', '.join(f'"{ln}" from {fmt_ts(t)}' for t, ln in h['tasks'][:20]))
    if h['story']:
        L.append('THE GAME\'S CHARACTERS SAY (subtitles): ' + ' | '.join(
            f'{fmt_ts(t)} "{ln[:80]}"' for t, ln in same_lines(h['story'])[:60]))
    return L
