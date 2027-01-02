"""EK-052 The opening of a stream's video shows the event itself, with his reaction: never him talking about it or waiting for it.

    python run.py stream <video> --opening             every part of its opening looked at: what code measured in it, a sheet of pictures for
                                                       one fresh helper, and (run again) what that helper saw
    python run.py stream <video> --opening --move 2,4  these parts moved to where something happens in their scene (all: every weak one); 1=163.0: part 1
                                                       onto the moment at second 163.0 of the recording, 3=out: part 3 leaves. cut.json's "opening" is
                                                       written, `cut` builds it

The parts used to be found by his words (EK-030: "a loud line"), and a line about something is said before it or long after: the picture
showed a man who talks. Now:

  1. `signals`   what code can see and hear without knowing the game: the picture that suddenly moves more, a bang, a crash, a scream, a
                 "mission failed" on the screen, the game loud while nobody talks; and his answer within 4 seconds: his head jumps, a laugh or a
                 shock comes up in his face. The same numbers for a whole stream (streamscan.py) and for a video (gamescan.py).
  2. `placed`    a part of the choice names what is seen; code moves it to the nearest strong moment of the same scene, keeps his answer after
                 it, and refuses one in which nothing happens.
  3. `look`      before the build a fresh helper (editkaro-video-judge, JOB: OPENING) gets the pictures and nothing else: what do you see,
                 would you stay? A part that shows only a man who talks or waits goes back once.
  4. `trimmed`   every second earns its place (31 Dec 2026, his words): by something that happens, or by a good line. There is no length an
                 opening should have. The helper names the seconds that don't (the walk there, the dust after it, the same thing once more) and
                 code takes them off: never into a word, never a part he asked for himself, never the words of a part that is there for its line
                 ("line": true; the helper hears nothing). Settings "teaser_trim": false = the parts stay as long as they were chosen.

The numbers point, they never decide alone: a fall without a sound is seen by the reader ("show") and by the helper, not by them.
Only a stream's video: a film review keeps its opening letter by letter. The way back: settings "stream_teaser": "words".
"""
import hashlib
import json
from pathlib import Path

import numpy as np

from .common import OUTPUT, ROOT, die, fmt_ts, for_new, imwrite, load_json, own_clock, rate, save_json, settings, sound_key

R = 4                          # looks a second (as streamscan.FPS and gamescan.FPS)
SOUND = {'explosion': 1.0, 'crash': 1.0, 'scream': 0.8, 'shots': 0.4}      # shots are everywhere in some games
FAIL_S = 1.0                   # a fail screen: this long before and after it was read
ANSWER_S = 4.0                 # his answer comes within this much
SHOWN = 0.4                    # inside the reader's best seconds ("show"): somebody saw the pictures there
STRONG_PCT, STRONG = 90, 0.45  # a strong moment is higher than this share of the stream, and never less than this
PULL_S = 30.0                  # so many seconds away cost a moment as much as one that is stronger by 1
APART_S = 4.0                  # two moments nearer than this are one
BEFORE_S, AFTER_S = 2.0, 3.0   # a part shows this much before the event, and at least this much after it began ...
REACTION_S = 6.5               # ... and at most this much, for his answer
PART_S = 9.0                   # with his whole line after it a part is never longer
IN_IT = 0.8                    # the event lies inside a part when at least this much of it is still seen
SHEET, PIC_W = 6, 300          # pictures a part, this wide
MOVED_S = 1.0                  # less than this is no move
TRIES = 1                      # sent back once, then it is better left out
EVERY_S = 0.5                  # for the trim: a picture this often, each with its second
NEW = 0.3                      # his answer (`act`) is something new from here on
EDGE_S, MIDDLE_S = 0.4, 1.0    # less than this at an end, or in the middle, is not worth a cut
REST_S = 0.8                   # what stays of a part is at least this long
RUN_S, RUN_ON_S = 0.4, 1.5     # words closer than this are one line; a cut waits for its end, at most this long
ASIDE = 3                      # so many small words by themselves ("bhai kya hai?") are an aside, no line


def on(project):
    """Is the opening of this video chosen by what is seen? Only a stream's."""
    return (bool(project.get('stream')) or project.get('stream_whole') is not None) and str(settings().get('stream_teaser', 'seen')).lower() == 'seen'


def thrifty():
    """Do the seconds that show nothing leave the opening? (settings "teaser_trim"; false = the parts as they were chosen, as EK-052 made them)"""
    return settings().get('teaser_trim', True) is not False


def for_its_line(p):
    """Is a part there for what he says in it ("line": true)? Its picture alone never throws it out."""
    return thrifty() and bool(p.get('line'))


# ---------------------------------------------------------------- 1. what code sees and hears

def by_sight(w):
    """... and is there a picture to see it in? (w: a whole stream, stream.Whole)"""
    from .streamscan import seen
    return on(w.project) and seen(w.project)


def asked(w, name):
    """Did the helper that chose know that a part of the opening says what is seen? (a choice from before EK-052 only gets its parts moved)"""
    from .stream import folder as whole_folder
    f = whole_folder(w.pdir) / name
    return by_sight(w) and f.is_file() and any(ln.startswith('OPENING: ') for ln in f.read_text(encoding='utf-8').splitlines())


def whole(w):
    """The signals of a whole stream, once."""
    if getattr(w, 'sig', None) is None:
        w.sig = signals(of_stream(w.arrays, w.look), w.words)
    return w.sig


def _win(x, a, b, how=np.mean, empty=0.0):
    """how(x[i + a:i + b]) for every i, the ends shorter."""
    n, w = len(x), b - a
    if not n:
        return np.zeros(0)
    pad = np.concatenate([np.full(w, np.nan), np.asarray(x, float), np.full(w, np.nan)])
    rows = np.lib.stride_tricks.sliding_window_view(pad, w)[np.arange(n) + w + a]
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        out = {np.mean: np.nanmean, np.max: np.nanmax, np.median: np.nanmedian}.get(how, how)(rows, axis=1)
    return np.nan_to_num(out, nan=empty)


def _third(rows, axis):
    """The middle of the three highest: one odd look doesn't count."""
    return np.sort(np.nan_to_num(rows), axis=axis)[:, -3:].mean(axis=axis)


def _usual(x, half=240):
    """What is usual around each moment (the middle of a minute before and after it)."""
    n = len(x)
    if not n:
        return np.zeros(0)
    at = np.arange(0, n, 8)
    return np.interp(np.arange(n), at, [np.median(x[max(0, i - half):i + half + 1]) for i in at])


def signals(g, words=()):
    """{'game', 'him', 'score'}: 0 to 1, 0 to 1 and both together, for every quarter second of g (`of_stream` or `of_video`)."""
    n = len(g['change'])
    if not n:
        return {'game': np.zeros(0), 'him': np.zeros(0), 'score': np.zeros(0)}
    talk = np.zeros(n, bool)
    for w in words:
        talk[max(0, int(w['s'] * R) - 1):int(w['e'] * R) + 2] = True
    pad = np.pad(np.nan_to_num(np.asarray(g['change'], float)), 2, mode='edge')      # (a hard cut is one look: the middle of five leaves it out)
    soft = np.median(np.stack([pad[i:n + i] for i in range(5)]), 0)
    rise = np.clip((_win(soft, 0, 8) - _win(soft, -12, -1, empty=np.inf)) / max(6.0, float(np.percentile(soft, 75))), 0, 1)
    loud = np.nan_to_num(np.asarray(g['loud'], float), nan=-90.0)                     # (the game's sound: where he talks it is his voice)
    bang = np.clip((_win(np.where(talk, -90.0, loud), 0, 4, np.max, -90.0) - _usual(loud) - 6) / 12, 0, 1)
    snd = np.zeros(n)
    for a, b, k, v in g['sounds']:
        q = slice(max(0, int(a * R) - 1), int(b * R) + 1)
        snd[q] = np.maximum(snd[q], SOUND.get(k, 0.0) * min(1.0, float(v) * 1.2))
    for t in g['fails']:
        snd[max(0, int((t - FAIL_S) * R)):int((t + FAIL_S) * R)] = 1.0
    game = np.clip(np.maximum(snd, 0.6 * rise + 0.4 * bang), 0, 1)
    cam = np.nan_to_num(np.asarray(g['cam'], float))
    now, before = _win(cam, 0, 6, np.max), _win(cam, -14, -1, np.max, np.inf)      # (its first second has nothing before it to be more than)
    jerk = np.clip((now / np.maximum(_usual(cam), 2.0) - 3) / 5, 0, 1) * np.clip(now / np.maximum(before, 1.0) - 1, 0, 1)
    face = np.asarray(g['face'], float)
    comes = np.clip((_win(face, 0, 8, _third) - 0.8) / 0.15, 0, 1) * (_win(face, -10, -1, np.median) < 0.6)
    act = np.maximum(jerk, comes)
    k = int(ANSWER_S * R)
    late = np.interp(np.arange(k), [0, 3, k - 1], [1.0, 1.0, 0.6])                    # (the sooner the answer, the surer it is one)
    ahead = np.lib.stride_tricks.sliding_window_view(np.concatenate([act, np.zeros(k - 1)]), k)
    him = (ahead * late).max(axis=1)
    return {'game': game, 'him': him, 'act': act, 'score': 0.9 * game + 0.7 * him + 0.6 * game * him}


def _faces(rows, n):
    out = np.zeros(n)
    for t, *v in rows:
        i = min(n - 1, max(0, int(t * R)))
        out[i] = max(out[i], *v)
    return out


def of_stream(arrays, look):
    """What a whole stream was measured for (stream/scan.npz and looks.json)."""
    n = len(arrays['change'])
    loud = np.repeat(np.asarray(look.get('loud') or [], float), R)[:n]                 # (its sound was measured once a second)
    return {'change': arrays['change'], 'cam': arrays['cam'], 'loud': np.pad(loud, (0, n - len(loud)), constant_values=-90.0),
            'face': _faces(look.get('face') or [], n), 'sounds': look.get('sounds') or [],
            'fails': [t for t, x in look.get('text') or [] if x.get('fail')]}


def of_video(pdir):
    """What a video was measured for (game/scan.json and face.json), or None when it wasn't."""
    from . import gamescan
    scan, face = gamescan.fresh(pdir, 'scan.json'), gamescan.fresh(pdir, 'face.json')
    if not scan or not scan.get('change'):
        return None
    n = len(scan['change'])
    loud = np.asarray(scan.get('loud') or [], float)[:n]
    rows = [(s['t'], s['ex'].get('happiness', 0.0), s['ex'].get('surprise', 0.0)) for s in (face or {}).get('samples') or [] if s.get('ex')]
    return {'change': np.asarray(scan['change'], float), 'cam': np.asarray(scan.get('cam') or np.zeros(n), float), 'loud': np.pad(loud, (0, n - len(loud)), constant_values=-90.0),
            'face': _faces(rows, n), 'sounds': [x for x in scan.get('sounds') or [] if x[2] != 'music'], 'fails': [t for t, _, x in scan.get('shows') or [] if x.get('fail')]}


def strong(sig):
    """From here on a moment is strong in this stream."""
    return max(STRONG, float(np.percentile(sig['score'], STRONG_PCT))) if len(sig['score']) else STRONG


def moments(sig, a, b, show=(), skip=(), most=6):
    """The strong moments of a..b, the best first: [{'t', 'score', 'game', 'him', 'seen': in the reader's best seconds}]."""
    lo, hi, need = max(0, int(a * R)), min(len(sig['score']), int(b * R)), strong(sig)
    if hi <= lo:
        return []
    ts = np.arange(lo, hi) / R
    inside = np.zeros(hi - lo, bool)
    for x, y, *_ in show:
        inside |= (ts >= x) & (ts <= y)
    gone = np.zeros(hi - lo, bool)
    for x, y, *_ in skip:
        gone |= (ts >= x - 0.5) & (ts <= y)
    s, out = np.where(gone, -1.0, sig['score'][lo:hi]), []
    for i in np.argsort(-(s + SHOWN * inside), kind='stable'):
        if len(out) >= most:
            break
        if s[i] >= need and all(abs(ts[i] - m['t']) >= APART_S for m in out):
            out.append({'t': round(float(ts[i]), 2), 'score': round(float(s[i] + SHOWN * inside[i]), 2), 'game': round(float(sig['game'][lo + i]), 2),
                        'him': round(float(sig['him'][lo + i]), 2), 'seen': bool(inside[i])})
    return out


def reason(m):
    """What code saw at a moment, in words."""
    has = [w for w, v in (('something happens in the game', m['game']), ('he reacts', m['him'])) if v >= 0.35]
    return ' and '.join(has) or ('one of the best seconds of its scene' if m.get('seen') else 'a little of both')


# ---------------------------------------------------------------- 2. a part on the event

def stretch(sig, t, words=(), lo=0.0, hi=1e9):
    """(from, to) of a part around the event at t: a breath before it, his answer after it, no word cut in two."""
    a, b, i = t - BEFORE_S, t + AFTER_S, int(t * R)
    act = sig['act'][i:i + int(REACTION_S * R)] if 'act' in sig else np.zeros(0)
    if len(act) and act.max() >= 0.3:                       # (his answer to its end, while it is still half of what it was)
        b = max(b, min(t + REACTION_S, t + (int(np.flatnonzero(act >= act.max() / 2)[-1]) + 6) / R))
    said = [w for w in words if w['e'] > t - 0.2 and w['s'] < t + REACTION_S]
    if said and said[0]['s'] < b + 0.5:                     # the line he answers with stays whole, when it is short
        end = said[0]['e']
        for w in said[1:]:
            if w['s'] - end > 0.6:
                break
            end = w['e']
        b = max(b, end + 0.15) if end + 0.15 - a <= PART_S else b
    return whole_words(max(lo, a), min(hi, b), words, t)


def whole_words(a, b, words, t):
    """The edges out of the middle of a word: the beginning before it (after a long one), the end after it (before a long one)."""
    for w in words:
        if w['s'] < a - 0.02 < w['e'] - 0.06 and w['e'] < t:
            a = w['s'] - 0.04 if a - w['s'] <= 0.6 else w['e'] + 0.02
        if w['s'] + 0.06 < b < w['e']:
            b = w['e'] + 0.08 if w['e'] - b <= 1.0 else w['s'] - 0.02
    return round(a, 2), round(b, 2)


def held_in(m, a, b):
    """Does the event at m lie inside a..b, with enough of it still to see?"""
    return a - 0.25 <= m['t'] <= b - IN_IT


def new_until(sig, words, b, y):
    """How far past b it is worth going, at most to y: to the end of his answer, or of the line that is being said. Nothing of the two in it: b."""
    act = np.asarray(sig['act'][int(b * R):int(y * R) + 1]) if 'act' in sig else np.zeros(0)
    ends = [b + (int(np.flatnonzero(act >= NEW)[-1]) + 3) / R] if len(act) and act.max() >= NEW else []
    ends += [w['e'] + 0.15 for w in words if w['s'] < y and b < w['e'] <= y + 0.05]
    return whole_words(b, min(y, max(ends)), words, b)[1] if ends else b


def place(sig, a, b, scene, words=()):
    """One part a..b of a scene ({'a', 'b', 'show', 'skip'}). -> (from, to, the event or None, 'stays' | 'moved' | 'still')
    still: nothing strong in the whole scene, and nobody saw anything there either. (A stream in which code finds nothing strong at all, a card
    game, a black picture: its numbers say nothing, so nothing is moved or refused.)"""
    if not len(sig['score']) or sig['score'].max() < strong(sig):
        return a, b, None, 'stays'
    show, skip = scene.get('show') or [], scene.get('skip') or []
    found = moments(sig, scene['a'], scene['b'], show, skip, most=40)
    inside = [m for m in found if held_in(m, a, b)]
    if inside:
        m = max(inside, key=lambda m: m['score'])
        x, y = stretch(sig, m['t'], words, scene['a'], scene['b'])
        if thrifty():
            y = new_until(sig, words, b, y)
        if y > b + 0.3 and max(b, y) - a <= PART_S:         # his answer comes after the end that was named
            return a, y, m, 'stays'
        return a, b, m, 'stays'
    if found:
        def near(m):
            return m['score'] - max(0.0, a - m['t'], m['t'] - b) / PULL_S
        m = max(found, key=near)
        x, y = stretch(sig, m['t'], words, scene['a'], scene['b'])
        return x, y, m, 'moved'
    seen = any(min(b, y) - max(a, x) >= 1.0 for x, y, *_ in show)
    return a, b, None, 'stays' if seen else 'still'


def clock(t):
    """A time of the stream with its tenth, for a file code reads again: 1:04:51.3"""
    return f'{own_clock(t)}.{int((max(0.0, t) + 1e-6) * 10) % 10}'


def placed(sig, parts, rows, words=()):
    """The opening of a stream's choice on its events. -> (the parts, [what is wrong], [what was moved])"""
    from .stream import seconds_of
    out, bad, told = [], [], []
    for x in parts:
        s, e = seconds_of(x.get('at')), seconds_of(x.get('to'))
        r = next((r for r in rows if r['a'] - 3 <= s and e <= r['b'] + 3), None)
        if not r or for_its_line(x):
            out.append(x)
            continue
        a, b, m, how = place(sig, s, e, r, words)
        if how == 'still':
            best = best_of(sig, [q for q in rows if q['n'] != r['n']])
            bad.append(f"\"opening\": nothing happens in the picture at {x['at']} (S{r['n']}): a viewer sees a man who talks. Take a moment you can see"
                       + (': ' + '; '.join(best) if best else ''))
            continue
        new = {**x, 'at': clock(a) if abs(a - s) > 0.05 else x['at'], 'to': clock(b) if abs(b - e) > 0.05 else x['to']}
        if how == 'moved' or b - e > MOVED_S:
            told.append(f"the opening's \"{(x.get('seen') or x.get('say') or '')[:60]}\" plays from {new['at']} to {new['to']} (it said {x['at']} to {x['to']}): "
                        + (f'there {reason(m)}' if how == 'moved' else 'his reaction is in it too'))
            new['said'] = ' '.join(w['w'] for w in words if w['s'] >= a - 0.05 and w['e'] <= b + 0.05)
        out.append(new)
    return out, bad, told


def best_of(sig, rows, most=4):
    """The strongest moments of some scenes, one each, in words."""
    got = []
    for r in rows:
        m = moments(sig, r['a'], r['b'], r.get('show') or [], r.get('skip') or [], most=1)
        if m:
            got.append((m[0]['score'], m[0], r))
    got.sort(key=lambda x: -x[0])
    return [f"S{r['n']} at {own_clock(m['t'])}, {reason(m)} ({r['what'][:60]})" for _, m, r in got[:most]]


CHOOSE = ('OPENING: by what is SEEN. Each part is a moment in which something happens in the picture (it falls, it blows up, it breaks, he is hit, he gets away) with his reaction right after '
          'it: "seen" says what a viewer sees there, "reaction" what he does then. Never him talking about it, asking about it or waiting for it. "say" only when he says something in it. '
          '"BEST TO SEE" under a scene: where code measured that something happens, a pointer, never a must')


EARNS = (' Every second of it earns its place, by something that happens or by a good line: the walk there, a pause, the dust after it, the same thing once more stay out. There is no length it '
         'should have. A part that is there for its line, whatever the picture shows: "line": true, with "say"')


def choose():
    """The line about the opening in the input of the helper who chooses."""
    return CHOOSE + ('.' + EARNS if thrifty() else '')


def scene_line(sig, r):
    """Under a scene of choose-input.txt: where something happens in it."""
    if r['strength'] < 3 or r['kind'] == 'nothing':
        return ''
    got = sorted(moments(sig, r['a'], r['b'], r.get('show') or [], r.get('skip') or [], most=3), key=lambda m: m['t'])
    return ' BEST TO SEE: ' + '; '.join(f"{own_clock(m['t'])} ({reason(m)})" for m in got) + '.' if got else ''


# ---------------------------------------------------------------- 3. the opening of a video, looked at before the build

def folder(pdir):
    return Path(pdir) / 'opening'


def parts_of(pdir):
    """The opening as it stands: cut.json's, or before there is a cut the one the stream's choice gave. -> [{'range', 'say', ...}]"""
    from .stream import opening_lines
    cut = load_json(Path(pdir) / 'cut.json', {}) or {}
    op = cut.get('opening') or {}
    if cut and op:
        return (op.get('parts') or ([op] if op.get('range') else [])) if op.get('kind') == 'cold_open' else []
    return opening_lines(pdir)


def scene_at(project, a, b):
    """The scene of a video a stretch lies in, as `place` wants it; its middles that go are its "skip"."""
    s = project.get('stream') or {}
    best = max(s.get('scenes') or [], key=lambda r: min(b, r['range'][1]) - max(a, r['range'][0]), default=None)
    if best is None:
        return {'n': 0, 'a': max(0.0, a - 20), 'b': b + 20, 'show': [], 'skip': [], 'what': '', 'strength': 3, 'kind': 'story'}
    lo, hi = best['range']
    return {**best, 'a': lo, 'b': hi, 'show': [r for r in s.get('show') or [] if r[1] > lo and r[0] < hi], 'skip': [r for r in s.get('middles') or [] if r[1] > lo and r[0] < hi]}


def verdicts(pdir, project=None, sig=None, words=None):
    """What code says of every part: [{'n', 'a', 'b', 'how', 'event', 'to': the stretch it would play, 'scene', 'part'}], or None when
    the video was not measured yet."""
    pdir = Path(pdir)
    project = project or load_json(pdir / 'project.json') or {}
    words = words if words is not None else load_json(pdir / 'transcript' / 'words.json') or []
    if sig is None:
        g = of_video(pdir)
        if g is None:
            return None
        sig = signals(g, words)
    timeline, out, parts = load_json(pdir / 'timeline.json') or {}, [], parts_of(pdir)
    eyes = load_json(folder(pdir) / 'seen.json', {}) or {} if thrifty() else {}
    happens = {x['part'] for x in eyes.get('parts') or [] if x.get('happens')} if eyes.get('about') == _about(parts) else set()
    for n, p in enumerate(parts, 1):
        a, b = (float(v) for v in p['range'][:2])
        scene = scene_at(project, a, b)
        if timeline.get('tracks'):                           # (what the cut left out can't open the video)
            scene['skip'] = [*scene['skip'], *_out_of(timeline, scene['a'], scene['b'])]
        x, y, m, how = (a, b, None, 'asked') if p.get('asked') else (a, b, None, 'line') if for_its_line(p) else place(sig, a, b, scene, words)
        if n in happens and how != 'asked':                  # (somebody looked at exactly these pictures: that counts more than a measure)
            x, y, how = a, b, 'line' if how == 'line' else 'stays'
        out.append({'n': n, 'a': a, 'b': b, 'how': how, 'event': m, 'to': [x, y], 'scene': scene, 'part': p})
    return out


def _out_of(timeline, a, b):
    """The stretches of a..b (recording) that the cut left out."""
    out, at = [], a
    for it in sorted((it for it in timeline['tracks']['V1'] if it.get('rec_range')), key=lambda it: it['rec_range'][0]):
        x, y = it['rec_range']
        if y <= a or x >= b:
            continue
        if x - at > 0.3:
            out.append((at, x - 0.5, ''))
        at = max(at, y)
    return out + ([(at, b, '')] if b - at > 0.3 else [])


def _where(project, t):
    from .common import own_time
    return own_clock(own_time(project['sources'], t)[1]) if project.get('sources') else fmt_ts(t)


def lines(pdir, rows, project):
    """What code says of the opening, a line a part."""
    out = []
    for r in rows:
        p, m = r['part'], r['event']
        what = p.get('seen') or p.get('say') or ''
        head = f"{r['n']}. {_where(project, r['a'])} to {_where(project, r['b'])} of the stream (recording {r['a']:.1f}-{r['b']:.1f}): \"{what[:80]}\""
        if r['how'] == 'still':
            out.append(f'{head}\n   PROBLEM nothing happens in the picture, in the whole scene: take another moment')
        elif r['how'] == 'moved':
            out.append(f"{head}\n   PROBLEM nothing happens in the picture in it. Near it something does, at {_where(project, m['t'])} (recording {m['t']:.1f}): {reason(m)}"
                       f". It would play {r['to'][0]:.1f}-{r['to'][1]:.1f}")
        elif r['how'] == 'asked':
            out.append(f'{head}\n   his own wish: it stays as it is')
        elif r['how'] == 'line':
            out.append(f"{head}\n   it is there for its line: \"{str(p.get('say') or '')[:80]}\"")
        elif r['to'][1] - r['b'] > 0.3:
            out.append(f"{head}\n   NOTE {reason(m)} at recording {m['t']:.1f}; it ends before his reaction does: {r['to'][0]:.1f}-{r['to'][1]:.1f} would hold it")
        else:
            out.append(f'{head}\n   fine: ' + (reason(m) if m else 'code measured nothing against it') + (f" at recording {m['t']:.1f}" if m else ''))
    return out


def others(sig, project, rows, timeline=None, most=8):
    """The strongest moments of the whole video that are not in the opening yet, one a scene."""
    got = []
    for s in (project.get('stream') or {}).get('scenes') or []:
        r = scene_at(project, *s['range'])
        skip = [*r['skip'], *(_out_of(timeline, r['a'], r['b']) if (timeline or {}).get('tracks') else [])]
        for m in moments(sig, r['a'], r['b'], r['show'], skip, most=1):
            if not any(q['to'][0] - 1 <= m['t'] <= q['to'][1] + 1 for q in rows):
                got.append((m['score'] + 0.1 * s['strength'], m, s))
    got.sort(key=lambda x: -x[0])
    return [f"   recording {m['t']:.1f} ({_where(project, m['t'])} of the stream): {reason(m)}; {s['what'][:90]}" for _, m, s in got[:most]]


def after_cut(pdir, project):
    """`cut`'s lines about the opening of a stream's video ([] = nothing to say)."""
    if not project.get('stream') or not on(project):
        return []
    rows = verdicts(pdir, project)
    if not rows:
        return []
    weak = [r for r in rows if r['how'] in ('moved', 'still')]
    out = [f"-> the opening: {len(rows)} part(s)" + (f", {sum(r['b'] - r['a'] for r in rows):.1f} s" if thrifty() else '') + (f", in {len(weak)} of them nothing happens in the picture ({', '.join(str(r['n']) for r in weak)})" if weak else ', something happens in each')]
    if weak or waits(pdir, project):
        out.append(f'   next: python run.py stream {Path(pdir).name} --opening   (what is seen in every part, before B-roll and polish)')
    return out


# ---------------------------------------------------------------- the fresh look

def _about(parts):
    return hashlib.md5(json.dumps([[round(float(v), 1) for v in p['range'][:2]] for p in parts]).encode()).hexdigest()[:12]


def waits(pdir, project=None):
    """Is a fresh look at this opening still missing? EK-055: a video finished before this look was there (31 Dec 2026) is not called unfinished for it: asked are
    the ones begun since, and every opening somebody began to look at."""
    project = project or load_json(Path(pdir) / 'project.json') or {}
    if not for_new(pdir, 'opening_look') and not any((folder(pdir) / f).exists() for f in ('seen.json', 'asked.json')):
        return False
    parts = parts_of(pdir)
    if not project.get('stream') or not on(project) or not parts or (load_json(folder(pdir) / 'seen.json', {}) or {}).get('about') == _about(parts):
        return False
    from . import gamescan                                  # (a recording nobody can look at has nothing to be seen)
    return gamescan.fresh(pdir, 'scan.json') is not None


def laid_over(pdir, timeline, t, w=PIC_W):
    """The picture at second t of the recording when a clip of the edit lies over it (V2: a slow replay, his face large): that is what the opening shows there. None:
    nothing does, or its file is gone."""
    from .broll import clean_at
    c = clean_at(timeline, t) if (timeline.get('tracks') or {}).get('V2') and all('rec_range' in it for it in timeline['tracks'].get('V1') or []) else None
    if c is None:
        return None
    f = int(c * float(rate(timeline['fps'])) + 1e-6)
    over = [it for it in timeline['tracks']['V2'] if it['rec_f'] <= f < it['rec_f'] + it['len_f'] and it.get('enabled') is not False and it.get('hook') is not False
            and Path((timeline['media'].get(it.get('media')) or {}).get('path') or '?').exists()]
    if not over:
        return None
    import cv2
    from .storyboard import still
    pic = np.asarray(still(pdir, {**timeline, 'tracks': {'V1': timeline['tracks']['V1'], 'V2': over}, 'markers': [], 'stops': []}, c).convert('RGB'))[:, :, ::-1]
    return cv2.resize(pic, (w, int(round(pic.shape[0] * w / pic.shape[1]))), interpolation=cv2.INTER_AREA)


def frames_of(pdir, project, times, w=PIC_W):
    """The pictures the opening shows at these seconds of the recording."""
    import subprocess
    from .common import own_time, part_zero
    out, timeline = [], load_json(Path(pdir) / 'timeline.json', {}) or {}
    for t in times:
        if (pic := laid_over(pdir, timeline, t, w)) is not None:
            out.append(pic)
            continue
        src = own_time(project['sources'], t)[0]
        out.append(_decoded(subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-ss', f'{max(0.0, t - part_zero(src)):.3f}', '-i', str(src['path']), '-frames:v', '1',
                                            '-vf', f'scale={w}:-2', '-f', 'image2pipe', '-c:v', 'mjpeg', '-'], capture_output=True).stdout))
    return out


def _decoded(data):
    import cv2
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None


def part_sheet(pics, name, f):
    """All pictures of one part, six a row, each with its second."""
    import cv2
    h = next((p.shape[0] for p in pics if p is not None), 170)
    cells = []
    for k, p in enumerate(pics):
        c = cv2.resize(p, (PIC_W, h)) if p is not None else np.zeros((h, PIC_W, 3), np.uint8)
        cv2.rectangle(c, (0, 0), (52, 24), (0, 0, 0), -1)
        cv2.putText(c, f'{k * EVERY_S:.1f}', (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 230, 255), 2, cv2.LINE_AA)
        cells.append(c)
    cells += [np.zeros((h, PIC_W, 3), np.uint8)] * (-len(cells) % SHEET)
    head = np.full((26, PIC_W * SHEET, 3), 32, np.uint8)
    cv2.putText(head, name, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    f.parent.mkdir(parents=True, exist_ok=True)
    imwrite(f, np.concatenate([head, *(np.concatenate(cells[i:i + SHEET], 1) for i in range(0, len(cells), SHEET))], 0), [1, 85])
    return f


def sheet(pics, names, f):
    """One row of pictures a part, its number over it."""
    import cv2
    h = next((p.shape[0] for row in pics for p in row if p is not None), 170)
    rows = []
    for name, row in zip(names, pics):
        head = np.full((26, PIC_W * SHEET, 3), 32, np.uint8)
        cv2.putText(head, name, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        rows += [head, np.concatenate([cv2.resize(p, (PIC_W, h)) if p is not None else np.zeros((h, PIC_W, 3), np.uint8) for p in row], 1)]
    f.parent.mkdir(parents=True, exist_ok=True)
    imwrite(f, np.concatenate(rows, 0), [1, 85])
    return f


def look_input(pdir, project, parts):
    """opening/look-input.txt and its sheet: the pictures of every part, and nothing about them."""
    d = folder(pdir)
    if thrifty():
        for old in d.glob('part-*.jpg'):
            old.unlink()
        files = []
        for k, p in enumerate(parts, 1):
            a, b = (float(v) for v in p['range'][:2])
            times = np.minimum(a + 0.02 + np.arange(max(1, int(np.ceil((b - a) / EVERY_S)))) * EVERY_S, b - 0.05)
            files.append(part_sheet(frames_of(pdir, project, times), f'PART {k}   {b - a:.1f} s', d / f'part-{k}.jpg'))
        L = ['JOB: OPENING', f'A gaming video on YouTube begins with these {len(parts)} short part(s), one after the other. The round or small picture in a corner is the man who plays.',
             f'PICTURES: one file a part, a picture every {EVERY_S:g} s, its second in the corner (0.0 = where the part begins):', *(f'   part {k}: {told_at(f)}' for k, f in enumerate(files, 1)),
             'SECONDS: say for each part which of its seconds don\'t earn their place ("out")', '', f"WRITE: {told_at(d / 'look.json')}"]
        (d / 'look-input.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
        (d / 'look.json').unlink(missing_ok=True)
        return d / 'look-input.txt'
    pics = [frames_of(pdir, project, np.linspace(p['range'][0] + 0.05, p['range'][1] - 0.15, SHEET)) for p in parts]
    sheet(pics, [f'PART {k}   {p["range"][1] - p["range"][0]:.1f} s' for k, p in enumerate(parts, 1)], d / 'sheet.jpg')
    L = ['JOB: OPENING', f'A gaming video on YouTube begins with these {len(parts)} short part(s), one after the other. The round or small picture in a corner is the man who plays.',
         f"PICTURES: {told_at(d / 'sheet.jpg')} (one row a part, {SHEET} pictures of it from its first to its last moment)", '', f"WRITE: {told_at(d / 'look.json')}"]
    (d / 'look-input.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
    (d / 'look.json').unlink(missing_ok=True)
    return d / 'look-input.txt'


def told_at(f):
    """A file as a helper is told it (morevideos.told: a trial with its own output folder never points into the real one)."""
    f = Path(f)
    return f'output/{f.relative_to(OUTPUT).as_posix()}' if OUTPUT == ROOT / 'output' and OUTPUT in f.parents else f.resolve().as_posix()


def one_picture(answer):
    """look.json with [1.5, 1.5], one single picture that shows nothing, written as what it means: the half second until the next picture."""
    for x in (answer.get('parts') if isinstance(answer, dict) and isinstance(answer.get('parts'), list) else []):
        for q in x.get('out') or [] if isinstance(x, dict) and isinstance(x.get('out'), list) else []:
            if isinstance(q, list) and len(q) >= 2 and all(isinstance(v, (int, float)) for v in q[:2]) and q[0] == q[1]:
                q[1] = q[0] + EVERY_S
    return answer


def check_look(answer, n):
    """What is wrong with look.json."""
    parts = answer.get('parts') if isinstance(answer, dict) else None
    if not isinstance(parts, list):
        return ['"parts" is missing: [{"part": 1, "see": "...", "happens": true, "stay": true, "why": "..."}]']
    got, bad = {x.get('part'): x for x in parts if isinstance(x, dict)}, []
    for k in range(1, n + 1):
        x = got.get(k)
        if not x or not str(x.get('see') or '').strip() or not isinstance(x.get('happens'), bool) or not isinstance(x.get('stay'), bool):
            bad.append(f'part {k} needs "see" (what the pictures show), "happens" and "stay" (true or false)')
        elif thrifty() and (not isinstance(x.get('out', []), list) or any(not (isinstance(q, list) and len(q) >= 2 and all(isinstance(v, (int, float)) for v in q[:2]) and q[1] > q[0]) for q in x.get('out', []))):
            bad.append(f'part {k}: "out" is a list of [from, to, "what is there"] in the seconds of its pictures, [] when every second is worth it')
    return bad


# ---------------------------------------------------------------- every second earns its place

def asides(runs, written=''):
    """Which of these runs of words [[from, to, text]] are only an aside (EK-055): at most three words, all of them small ones ("bhai kya hai?"), none of them
    what stands written over the part. Nothing else is said in the part: then they are its line, and no aside."""
    from .unclear import small
    there = {sound_key(w) for w in str(written or '').split()}
    some = [r for r in runs if len(r[2].split()) <= ASIDE and all(small(w) for w in r[2].split()) and not (there and all(sound_key(w) in there for w in r[2].split()))]
    return some if len(some) < len(runs) else []


def trimmed(a, b, out, words=(), line=False, his=None, written=None):
    """What stays of a part a..b (recording) without the seconds `out` ([from, to], from the part's beginning): [(from, to)], [] = nothing of it.
    No word is cut in two, and a line that is being said is said to its end. line: all he says in it stays. his(text, second): is a
    line his, and not one of somebody in the game (those are only kept off the middle of a word)? A hole in the middle makes two parts.
    written: what stands over the part in large letters ('' = nothing): an aside of small words keeps no second of it any more (None = as before EK-055)."""
    said = [w for w in words if w['e'] > a + 0.05 and w['s'] < b - 0.05]
    runs = []                                               # (a line he is in the middle of is said to its end)
    for w in said:
        if runs and w['s'] - runs[-1][1] <= RUN_S:
            runs[-1][1:] = [w['e'], f"{runs[-1][2]} {w['w']}"]
        else:
            runs.append([w['s'], w['e'], w['w']])
    side = asides(runs, written) if written is not None else []
    runs = [r for r in runs if r not in side and (not his or his(r[2], r[0]))]
    own = [w for w in said if not any(s - 0.01 <= w['s'] and w['e'] <= e + 0.01 for s, e, _ in side)]
    holes = []
    for x, y, *_ in sorted(out, key=lambda q: q[0]):
        x, y = a + float(x), a + float(y)
        x, y = a if x - a < EDGE_S else x, b if b - y <= EVERY_S + 0.1 else y      # (the last picture is up to half a second before the end)
        for s, e, _ in runs:
            if s < x < e and e - x <= RUN_ON_S:
                x = e + 0.1
            if s < y < e and y < b and y - s <= RUN_ON_S:
                y = s - 0.1
        for s, e, _ in side:                                # (half of an aside is worse than none: a hole that nearly holds it takes it whole)
            x = max(a, s - 0.05) if s < x < e and x - s <= EVERY_S else x
            y = min(b, e + 0.05) if s < y < e and e - y <= EVERY_S else y
        if k := next((k for k, w in enumerate(said, 1) if w['s'] < x < w['e']), 0):
            x = min([said[k - 1]['e'] + 0.05, *(max(w['s'], said[k - 1]['e']) for w in said[k:k + 1])])
        if y < b and (k := next((k for k, w in enumerate(said, 1) if w['s'] < y < w['e']), 0)):
            y = max([said[k - 1]['s'] - 0.05, *(min(w['e'], said[k - 1]['s']) for w in said[max(0, k - 2):k - 1])])
        if holes and x <= holes[-1][1] + 0.05:
            holes[-1][1] = max(y, holes[-1][1])
        elif y > x:
            holes.append([x, y])
    if line and own:
        lo, hi = own[0]['s'] - 0.15, own[-1]['e'] + 0.25
        holes = [h for x, y in holes for h in ([x, min(y, lo)], [max(x, hi), y]) if h[1] > h[0]]
    stay, at = [], a
    for x, y in holes:
        if y - x < (EDGE_S if x <= a + 0.01 or y >= b - 0.01 else MIDDLE_S):
            continue
        stay, at = stay + ([(at, x)] if x > at else []), y
    stay = stay + ([(at, b)] if b > at + 0.01 else [])
    return [(round(x, 2), round(y, 2)) for x, y in stay if y - x >= REST_S or line and any(w['s'] >= x - 0.05 and w['e'] <= y + 0.05 for w in said)]


def written_over(p):
    """What stands in large letters over a part of the opening: the words written down for it, '' = none."""
    return p['words'] if isinstance(p.get('words'), str) else ''


def take_off(pdir, got, rows):
    """The seconds the helper named leave cut.json's opening, and so does a part of which nothing is left. -> (its answers with the new numbers, [what was done], is cut.json another one)"""
    from . import gamescan
    from .gamecut import screen_lines
    from .stream import with_lines
    from .teaser import is_his
    from .unclear import small
    pdir, aside = Path(pdir), for_new(pdir, 'teaser_small_words')
    words, cut = load_json(pdir / 'transcript' / 'words.json') or [], load_json(pdir / 'cut.json') or {}
    story = screen_lines((gamescan.fresh(pdir, 'scan.json') or {}).get('shows') or [])[0]

    def his(text, t):
        return is_his(text, t, story)
    old, new, eyes, told, changed = parts_of(pdir), [], [], [], False
    for x in got:
        r, p = rows[x['part'] - 1], old[x['part'] - 1]
        a, b, line, out = r['a'], r['b'], r['how'] == 'line', x.get('out') or []
        theirs = line and not any(w['e'] > a + 0.05 and w['s'] < b - 0.05 for w in words)      # (somebody in the game says it: no word of it is in the transcript, so nothing here knows where it ends)
        stay = [(a, b)] if r['how'] == 'asked' or theirs else trimmed(a, b, out, words, line or bool(p.get('words')), his, written_over(p) if aside else None) if x['happens'] or line else []
        if x['happens'] and not stay or line and not stay:
            stay = [(a, b)]
        named, gone = ('; '.join(f'{float(q[0]):.1f}-{float(q[1]):.1f}' + (f' {q[2]}' if len(q) > 2 else '') for q in some)
                       for some in (out, [q for q in out if not any(s < a + (float(q[0]) + float(q[1])) / 2 < e for s, e in stay)]))
        whole = [w for w in words if w['s'] >= a - 0.05 and w['e'] <= b + 0.05]
        if stay == [(a, b)]:
            new.append(p)
            eyes.append({**x, 'part': len(new)})
            if out:
                told.append(f"part {x['part']} stays whole (named were {named}): " + ('his own wish' if r['how'] == 'asked' else 'it is there for a line somebody in the game says' if theirs else 'it is there for its line' if line else 'too little to cut, or his words lie over it'))
            continue
        changed = True
        for s, e in stay:
            part = {**{k: v for k, v in p.items() if k not in ('from', 'to', 'range', 'say', 'tail')}, **with_lines(pdir, s, e), 'was': p.get('was') or [a, b, p.get('say') or '']}
            if len(stay) > 1 and not part['say']:
                part.pop('words', None)
            new.append(part)
            eyes.append({**x, 'part': len(new), 'out': []})
        lost = ' '.join(w['w'] for w in whole if not any(s - 0.05 <= w['s'] and w['e'] <= e + 0.05 for s, e in stay))
        told.append(f"part {x['part']}: " + (f"{b - a:.1f} s -> {sum(e - s for s, e in stay):.1f} s" + (f' in {len(stay)} pieces' if len(stay) > 1 else '') + f', without {gone or named}' if stay else 'it leaves, nothing is seen to happen in it')
                    + (f'   (with it goes "{lost[:90]}": a line a stranger should hear? "line": true on that part of cut.json, its "was" is where it stood)' if lost and his(lost, a)
                       else f'   (with it goes "{lost[:90]}", small words over nothing new)' if aside and lost and all(small(w) for w in lost.split()) else ''))
    if changed and new:
        keep = {k: v for k, v in cut['opening'].items() if k not in ('from', 'to', 'range', 'say', 'parts')}
        save_json(pdir / 'cut.json', {**cut, 'opening': {**keep, 'parts': new}})
    elif not new:                                            # (an opening of nothing is no opening: they stay, and he is told)
        return got, ['nothing is seen to happen in any part: they stay as they are. Another moment for them (the list above)'], False
    return eyes, told, changed


def wishes(text, rows):
    """What --move asks for: "all", "2,4", "1=163.0", "3=out" -> {number: None (its own event) | seconds | 'out'}"""
    from .stream import seconds_of
    if str(text).strip().lower() == 'all':
        return {r['n']: None for r in rows if r['how'] == 'moved' or r['how'] == 'stays' and r['to'][1] - r['b'] > 0.3}
    out, known = {}, {r['n'] for r in rows}
    for x in str(text).replace(' ', '').split(','):
        n, _, to = x.partition('=')
        at = 'out' if to.lower() == 'out' else seconds_of(to) if to else None
        if not n.isdigit() or int(n) not in known or to and at is None:
            die(f'--move {x}: a part of the opening by its number (1 to {len(rows)}), or 1=163.0 (a second of the recording), or 1=out')
        out[int(n)] = at
    return out


def seen_at(project, t):
    """What happens at second t of the recording, as the reader of the stream wrote it down."""
    s = scene_at(project, t, t + 0.1)
    return next((str(r[2]) for r in s['show'] if r[0] <= t <= r[1] and len(r) > 2), '') or s.get('what') or 'what happens there'


def written(pdir, moves):
    """These parts written into cut.json's opening at their new places. moves: {number: (from, to, what is seen there or '') | 'out'}"""
    from .stream import with_lines
    pdir = Path(pdir)
    cut = load_json(pdir / 'cut.json')
    if not cut or (cut.get('opening') or {}).get('kind') != 'cold_open':
        die('cut.json has no opening of several moments yet: write it first (the skill: "The opening")')
    op, parts = cut['opening'], [dict(p) for p in parts_of(pdir)]
    for n, to in moves.items():
        if to == 'out':
            continue
        a, b, seen = to
        p = parts[n - 1]
        parts[n - 1] = {**{k: v for k, v in p.items() if k not in ('from', 'to', 'range', 'say', 'tail')}, **with_lines(pdir, a, b),
                        'seen': seen or p.get('seen') or 'what happens there', 'was': p.get('was') or [*p['range'][:2], p.get('say') or '']}
    parts = [p for n, p in enumerate(parts, 1) if moves.get(n) != 'out']
    if not parts:
        die('that leaves no opening at all: take another moment for one of them')
    keep = {k: v for k, v in op.items() if k not in ('from', 'to', 'range', 'say', 'parts')}
    save_json(pdir / 'cut.json', {**cut, 'opening': {**keep, 'parts': parts}})
    return parts


def report(pdir, move=None, hear=None):
    """`stream <video> --opening`: what code says, what a second ear hears in the lines that stand large (EK-055; hear: a made-up one for the tests), then
    what a fresh pair of eyes says."""
    from . import hearagain
    pdir = Path(pdir)
    project = load_json(pdir / 'project.json') or {}
    if not project.get('stream'):
        done = [(load_json(f, {}) or {}).get('video') for f in sorted(pdir.glob('stream*.json'))]
        done = [v for v in done if v]
        die(f'--opening looks at a video made from a stream: python run.py stream {done[0] if done else "<the video>"} --opening')
    if not on(project):
        print('-> settings "stream_teaser" is "words": the opening is chosen by what he says, as before EK-052. Nothing to look at')
        return
    parts = parts_of(pdir)
    if not parts:
        print('-> this video has no opening of its own (cut.json "opening"): nothing to look at')
        return
    words = load_json(pdir / 'transcript' / 'words.json') or []
    g = of_video(pdir)
    if g is None:
        die(f'the game was not looked at yet: python run.py takes {pdir.name} first')
    sig, timeline = signals(g, words), load_json(pdir / 'timeline.json') or {}
    rows = verdicts(pdir, project, sig, words)
    if move:
        can = {}
        for n, at in wishes(move, rows).items():
            r = rows[n - 1]
            if at == 'out':
                can[n] = at
            elif at is not None:                            # (a moment of his own, or from the list below)
                s = scene_at(project, at, at + 0.1)
                can[n] = (*stretch(sig, at, words, s['a'], s['b']), seen_at(project, at))
            elif r['how'] != 'still' and (abs(r['to'][0] - r['a']) > 0.05 or abs(r['to'][1] - r['b']) > 0.05):
                can[n] = (*r['to'], r['part'].get('seen') or seen_at(project, r['event']['t']))
            else:
                print(f'NOTE part {n} stays: ' + (f'nothing strong in its scene; --move {n}=<a second of the list below>' if r['how'] == 'still' else 'it is on its event already'))
        if can:
            written(pdir, can)
            print(f"-> written into cut.json: {', '.join(f'{n} leaves' if to == 'out' else f'{n} plays recording {to[0]:.1f}-{to[1]:.1f}' for n, to in can.items())}   (`cut` builds it)")
            rows = verdicts(pdir, project, sig, words)
            parts = parts_of(pdir)
    print(f'THE OPENING OF {pdir.name}: {len(rows)} part(s), {sum(r["b"] - r["a"] for r in rows):.0f} s')
    print('\n'.join(lines(pdir, rows, project)))
    more = others(sig, project, rows, timeline)
    if more:
        print('OTHER MOMENTS where something happens, the strongest first (code points, look before you take one):\n' + '\n'.join(more))
    weak = [r['n'] for r in rows if r['how'] in ('moved', 'still')]
    if weak:
        can = [r['n'] for r in rows if r['how'] == 'moved']
        print(f'next: python run.py stream {pdir.name} --opening --move ' + (','.join(map(str, can)) + '   (onto the event near them), or ' if can else '')
              + f'"{weak[0]}=<second>"   (another moment, a second of the recording), "{weak[0]}=out"   (it leaves)')
        return
    hearagain.listen(pdir, timeline, hear)
    if say := hearagain.lines(pdir, timeline):
        print('\n'.join(say))
    d, about = folder(pdir), _about(parts)
    state = load_json(d / 'seen.json', {}) or {}
    if state.get('about') == about:
        print('-> looked at already: ' + '; '.join(f"{x['part']}. {x['see']}" for x in state['parts']) + ''.join(f'\n   {t}' for t in state.get('trimmed') or []))
        return
    asked = (load_json(d / 'asked.json', {}) or {}).get('about')
    answer = one_picture(load_json(d / 'look.json')) if asked == about else None
    if answer is None:
        f = look_input(pdir, project, parts)
        save_json(d / 'asked.json', {'about': about, 'back': (load_json(d / 'asked.json', {}) or {}).get('back', 0)})
        print(f'next: one fresh editkaro-video-judge helper looks at the pictures, with this and not one word more: "Input: {told_at(f)}"; then this command again')
        return
    if bad := check_look(answer, len(parts)):
        print('\n'.join(f'PROBLEM {x}' for x in bad))
        die('mend opening/look.json (the helper that wrote it), then run this again')
    taken(pdir, answer, about, rows)


def taken(pdir, answer, about, rows):
    """The helper's answer: fine, or sent back once."""
    d = folder(pdir)
    asked = load_json(d / 'asked.json', {}) or {}
    got = sorted((x for x in answer['parts'] if x.get('part') in {r['n'] for r in rows}), key=lambda x: x['part'])
    for x in got:
        how = rows[x['part'] - 1]['how']
        print(f"   {x['part']}. seen: {x['see']}" + ('' if x['happens'] else '   (it is there for its line: it stays)' if how == 'line' else '   PROBLEM nothing happens in it') + ('' if x['stay'] else f"   (would not stay: {x.get('why') or 'no reason given'})"))
    empty = [x['part'] for x in got if not x['happens'] and rows[x['part'] - 1]['how'] not in ('asked', 'line')]
    if empty and asked.get('back', 0) < TRIES:
        save_json(d / 'asked.json', {**asked, 'back': asked.get('back', 0) + 1})
        print(f"next: part {', '.join(map(str, empty))} shows only a man who talks or waits. Take another moment for it once (the list above), then this again"
              + ('   (a line a stranger should hear? "line": true on that part of cut.json: it stays for it)' if thrifty() else ''))
        return
    if thrifty():
        got, told, changed = take_off(pdir, got, rows)
        parts = parts_of(pdir)
        save_json(d / 'seen.json', {'about': _about(parts), 'parts': got, 'empty': [], **({'trimmed': told} if told else {})})
        print('\n'.join(f'   {t}' for t in told) + ('\n' if told else '') + f"-> the opening plays {sum(float(p['range'][1]) - float(p['range'][0]) for p in parts):.1f} s in {len(parts)} part(s)"
              + ('; written into cut.json, `cut` builds it' if changed else ', every second of it was looked at'))
        return
    save_json(d / 'seen.json', {'about': about, 'parts': got, 'empty': empty})
    if empty:
        print(f"NOTE part {', '.join(map(str, empty))} still shows nothing that happens: leave it out of the opening (a shorter one is better), or keep it when you know why")
    else:
        print('-> the opening is fine: something happens in every part')
