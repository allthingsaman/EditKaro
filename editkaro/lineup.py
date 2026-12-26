"""EK-036: lining up two recordings of the same moment when a side comes in parts: a camera that starts a new file every few minutes, a
screen recorder that was stopped and started again, or paused inside one file. `alongside.pair` uses it.

Every file of the second side is looked for in every file of the first one (`one_pair`): windows of its sound that are found again, and the
line through them (`alongside.one_line`). One line: both ran on. Two lines one after another: one of them was paused in between, and which
one the difference tells. The place is where the sound stops fitting the first line and starts fitting the second. Every stretch then goes
through `alongside.finish`: the sound itself, sample by sample, at its start, middle and end, within one picture.

`everything` puts the pairs together. The files check each other: two files of one side can't have run at the same time, nor swap places.
What doesn't fit is left out by name with the reason, and one moment is asked for; the order of the files is never changed silently.

-> [{'first': file of the first side, 'second': file of the second one, 'from', 'to' (seconds in the first one's file), 'shift', 'speed',
'checked', 'agree', 'pieces', 'how'}]: project.json "together" "map".
"""
import numpy as np

from .alongside import AGREE, CLEAR, FEWEST, SR, SURE, Finder, NoMatch, curves, exact, finish, one_line, pieces_of, seconds
from .common import own_clock

WINDOWS = 100                     # this many windows of a file, spread over all of it ...
WIN_S = 12.0
EDGE_S, EDGE_WIN_S = 60.0, 8.0    # ... and closer together near its start and its end, where the other file may begin or stop
LEAST_S = 12.0                    # a stretch needs this much sound that agrees (less: one moment is asked for)
SHORT_S, SHORT_SURE = 30.0, 0.45  # with less than this much, the sound must be more alike than usual
PAUSES = 10                       # more than this many in one file: it lost pictures here and there, not paused
BLOCK_S = 3.0                     # how well a line fits is measured over this long at a time
FITS = 0.15                       # a block fits a line: at least this alike ...
FITS_SHARE = 0.35                 # ... and at least this share of what is usual for the two
OFF_S = 4.0                       # this much talk that doesn't fit its line: something happened there
SAFE_S = 0.1                      # the last moment before a pause and the first one after it: this far from the place found
HOLDS_S = 2.0                     # near a pause a line is followed in steps of this much sound
UNSURE_S = 3.0                    # the place of a pause is known to this, or one moment is asked for
SAME_TIME_S = 0.5                 # two files of one side may share this much (a recorder that starts the next one early)
CLOCKS = 0.0002                   # the same two devices: their clocks differ by the same share
LOUD_DB = 8.0                     # somebody talks: this much above the room
FEW_S = 2.5                       # a few seconds at a file's edge are looked for too, when they are at least this long
AROUND_S = 1.5                    # a moment he names is looked for this far to both sides


class Ear:
    """What is kept of one file's sound: its loudness curves, how loud it is, and the sound itself (on the disk) for the last check."""

    def __init__(self, x):
        self.x, self.s = x, len(x) / SR
        step, piece = SR // 20, SR * 60
        rows, top = [], 0.0
        for k in range(0, len(x) // step * step, piece):
            y = np.asarray(x[k:min(k + piece, len(x) // step * step)], np.float32)
            top = max(top, float(np.abs(y).max()))
            rows.append(10 * np.log10(np.mean(y.reshape(-1, step) ** 2, axis=1) + 1e-10))
        self.db = np.concatenate(rows) if rows else np.zeros(0, np.float32)
        self.silent = top < 1e-4
        self.c = curves(x) if not self.silent else np.zeros((0, 10), np.float32)
        lo, hi = (np.percentile(self.db, (10, 95)) if len(self.db) else (0.0, 0.0))
        self.said = self.db > max(lo + LOUD_DB, hi - 30) if hi - lo > LOUD_DB else np.ones(len(self.db), bool)

    def talk(self, a, b):
        """The share of a-b (seconds) where something is said."""
        x = self.said[max(0, int(a * 20)):max(0, int(np.ceil(b * 20)))]
        return float(x.mean()) if len(x) else 0.0

    def quiet(self, t, way, most):
        """From second t on (way 1) or back (-1): where the silence there ends, at most this far."""
        k = int(round(t * 20))
        while abs(k / 20 - t) < most and 0 <= (n := k if way > 0 else k - 1) < len(self.said) and not self.said[n]:
            k += way
        return k / 20 if abs(k / 20 - t) >= 0.05 else t


# ---------------------------------------------------------------- one file in another

def look(a, b, spans=None):
    """Windows of the shorter file found in the longer one: [(second in a, second in b, how alike, how clear)], each at its middle.
    spans: only these stretches of the shorter one, close together."""
    swap = len(b.c) > len(a.c)
    hay, needle = (b, a) if swap else (a, b)
    win, edge = (int(w / seconds(1)) for w in (min(WIN_S, max(EDGE_WIN_S, needle.s / 5)), EDGE_WIN_S))
    n, todo = len(needle.c), set()
    if n < edge or len(hay.c) < edge:
        return []
    if spans is None:
        todo |= {(k, win) for k in pieces_of(needle.c, win, WINDOWS)}
        near = int(EDGE_S / seconds(1))
        spans = [(0, seconds(min(n, near))), (seconds(max(0, n - near)), seconds(n))]
    hop = int(2.0 / seconds(1))
    for x, y in spans:
        i, j = max(0, int(x / seconds(1))), min(n, int(y / seconds(1)))
        todo |= {(k, edge) for k in range(i, max(i + 1, j - edge + 1), hop) if k + edge <= n}
    finder, out = Finder(hay.c, win), []
    for k, w in sorted(todo):
        mid = seconds(w) / 2
        if needle.talk(seconds(k), seconds(k + w)) < 0.15:
            continue
        got = finder.find(needle.c[k:k + w])
        if got:
            x, y = seconds(got[0]) + mid, seconds(k) + mid
            out.append((y, x, got[1], got[2], seconds(w)) if swap else (x, y, got[1], got[2], seconds(w)))
    return out


def covered(on):
    """How many seconds of sound the windows of a line speak for."""
    total, end = 0.0, -1e9
    for p in sorted(on, key=lambda p: p[1]):
        a, b = p[1] - p[4] / 2, p[1] + p[4] / 2
        total += max(0.0, b - max(a, end))
        end = max(end, b)
    return total


def enough(on):
    """Windows on one line that can't be chance."""
    s = covered(on)
    return len(on) >= FEWEST and s >= LEAST_S - 0.5 and (s >= SHORT_S or float(np.median([p[2] for p in on])) >= SHORT_SURE)


def lines_in(pts):
    """The lines the found windows lie on, one after another in time: [{'shift', 'speed', 'on'}]. NoMatch when the same sound fits in more
    than one place."""
    out, rest = [], sorted(pts)
    while len(rest) >= FEWEST and len(out) <= 3 * PAUSES:
        got = one_line(rest)
        if not got or len(got[2]) < FEWEST:
            break
        on = got[2]
        rest = [p for p in rest if p not in on]
        if enough(on):
            out.append({'shift': got[0], 'speed': got[1], 'on': sorted(on)})
    return in_order(out)


def in_order(lines):
    """The lines that can be true together: time goes forward in both files. The strongest way through; NoMatch when what is left out is
    nearly as strong."""
    lines = sorted(lines, key=lambda ln: ln['on'][0][0])
    weight = [len({round(p[1]) for p in ln['on']}) for ln in lines]

    def after(p, q):
        return all(q['on'][0][k] >= p['on'][-1][k] - 2.0 for k in (0, 1))
    best, came = list(weight), [None] * len(lines)
    for j in range(len(lines)):
        for i in range(j):
            if after(lines[i], lines[j]) and best[i] + weight[j] > best[j]:
                best[j], came[j] = best[i] + weight[j], i
    if not lines:
        return []
    k, keep = int(np.argmax(best)), []
    while k is not None:
        keep.append(k)
        k = came[k]
    for j, ln in enumerate(lines):
        rivals = [weight[i] for i in keep if j not in keep and not (after(lines[i], ln) or after(ln, lines[i]))]
        if rivals and weight[j] >= 0.5 * min(rivals) and weight[j] >= 2 * FEWEST:
            raise NoMatch(f"the same sound comes more than once (at {own_clock(ln['on'][0][0])} too), so its place is not clear")
    return [lines[k] for k in reversed(keep)]


# ---------------------------------------------------------------- how well a line fits, moment by moment

def alike(a, b, line, by='second'):
    """For every look (100 a second) of one file: how much the other one sounds the same under this line (the sum over all pitches), and
    how much sound there is to compare. by: whose looks."""
    shift, speed = line['shift'], line['speed']
    k = np.arange(len(b.c) if by == 'second' else len(a.c))
    t = seconds(k)
    at = np.round((t / speed + shift if by == 'second' else (t - shift) * speed) / seconds(1)).astype(int)
    mine, other = (b.c, a.c) if by == 'second' else (a.c, b.c)
    ok = (at >= 0) & (at < len(other))
    m, e = np.zeros(len(k), np.float32), np.zeros(len(k), np.float32)
    for i in range(0, len(k), 1 << 16):                 # (in pieces: hours fit in the memory)
        j = slice(i, i + (1 << 16))
        x, y = mine[j][ok[j]], other[at[j][ok[j]]]
        m[j][ok[j]] = (x * y).sum(axis=1)
        e[j][ok[j]] = np.sqrt((x ** 2).sum(axis=1) * (y ** 2).sum(axis=1))
    return m, e


def blocks(a, b, line, lo, hi):
    """[(second of the first file, how alike 0-1, is something said)] every second of lo-hi (the first one's), each over BLOCK_S."""
    m, e = alike(a, b, line, 'first')
    m, e = np.concatenate([[0.0], np.cumsum(m)]), np.concatenate([[0.0], np.cumsum(e)])
    out, half = [], int(BLOCK_S / 2 / seconds(1))
    for t in np.arange(lo + BLOCK_S / 2, hi - BLOCK_S / 2 + 0.01, 1.0):
        k = int(t / seconds(1))
        i, j = max(0, k - half), min(len(m) - 1, k + half)
        s = (t - line['shift']) * line['speed']
        said = max(a.talk(t - BLOCK_S / 2, t + BLOCK_S / 2), b.talk(s - BLOCK_S / 2, s + BLOCK_S / 2)) >= 0.4
        out.append((float(t), float((m[j] - m[i]) / max(1e-6, e[j] - e[i])), said))
    return out


def misfits(rows, usual):
    """[(from, to)]: where something is said for OFF_S and longer and the line doesn't fit."""
    out, bad = [], None
    limit = max(FITS, FITS_SHARE * usual)
    for t, r, said in rows:
        if r >= limit:
            bad = None
        elif said:
            bad = bad or [t, t]
            bad[1] = t
            if bad[1] - bad[0] >= OFF_S and (not out or out[-1] is not bad):
                out.append(bad)
    return [(x - BLOCK_S / 2, y + BLOCK_S / 2) for x, y in out]


def odd_places(a, b, line, lo, hi):
    """Where something is said and the line doesn't fit: ([(from, to)] in the first one's seconds, how many seconds of talk fit, of how many)."""
    rows = blocks(a, b, line, lo, hi)
    said = [r for _, r, talk in rows if talk]
    usual = float(np.median(said)) if said else 1.0
    return misfits(rows, usual), sum(r >= max(FITS, FITS_SHARE * usual) for r in said), len(said)


# ---------------------------------------------------------------- the place of a pause

def change(a, b, p, q, same=()):
    """Between two lines one after another: who was paused, and where. -> {'who': 'first' | 'second', 'lo', 'hi' (seconds of the one that ran
    into the pause: the place lies between them), 'at' (the likeliest)}. NoMatch when it can't be told within UNSURE_S. same: moments he
    named: up to there the one line holds, or from there on the other."""
    who = 'second' if q['shift'] > p['shift'] else 'first'      # (more of the first one passed than of the second: the second stood still)
    k = 1 if who == 'second' else 0
    #                                                     (a window may lie over the pause: from the start of the last one to the end of the first)
    i, j = (int((ln['on'][n][k] + d * ln['on'][n][4] / 2) / seconds(1)) for ln, n, d in ((p, -1, -1), (q, 0, 1)))
    i, j = max(0, i), min(len(b.c if k else a.c), j)
    whole = [alike(a, b, ln, who) for ln in (p, q)]
    m1, m2 = (m[i:j] for m, _ in whole)
    s = np.concatenate([[0.0], np.cumsum(m1)]) + (m2.sum() - np.concatenate([[0.0], np.cumsum(m2)]))
    top = float(s.max())
    good = max(1.0, float(np.percentile(np.maximum(m1, m2), 75)))
    near = np.flatnonzero(s >= top - 6 * good)          # (six looks of clear sound decide it)
    lo, hi, at = (seconds(i + int(x)) for x in (near[0], near[-1], np.argmax(s)))
    ear = b if k else a
    ends = [seconds(holds(ear, *whole[n], ln, *way)) for n, (ln, way) in enumerate(((p, (i, j)), (q, (j, i))))]
    if ends[1] - ends[0] > 0.5:                         # (music or noise over the pause: neither line fits there, so no place in it is sure)
        lo, hi = max(seconds(i), min(lo, ends[0] - HOLDS_S / 2)), min(seconds(j), max(hi, ends[1] + HOLDS_S / 2))
    room = max(0.0, UNSURE_S - (hi - lo)) / 2            # (nothing is said there: the room's own noise tells no place)
    lo, hi = max(seconds(i), ear.quiet(lo, -1, room)), min(seconds(j), ear.quiet(hi, 1, room))
    for m in same:
        if off_line(p, m) <= off_line(q, m):
            lo = max(lo, m[k])
        else:
            hi = min(hi, m[k])
    if lo > hi:
        raise NoMatch(f"the moment you gave and the sound don't fit together near {own_clock(p['on'][-1][0])}, where one of them was paused: check it")
    if hi - lo > UNSURE_S and ear.talk(lo, hi) * (hi - lo) > UNSURE_S / 2:
        raise NoMatch(f"one of them was paused near {own_clock(p['on'][-1][0])}, but the exact place is not clear: name a moment just before "
                      'or just after it')
    return {'who': who, 'lo': lo, 'hi': hi, 'at': min(max(at, lo), hi)}


def holds(ear, m, e, line, i, j):
    """How far a line goes on fitting from look i towards look j: the last look before more than a second of talk that sounds different. m, e:
    `alike` of the line, by the looks of this ear."""
    win, way, ok = int(HOLDS_S / seconds(1)), 1 if j > i else -1, i
    usual = float(np.median([p[2] for p in line['on']]))
    for t in range(i, j + way, way * 25):
        x, y = max(0, min(t, t - way * win)), min(len(m), max(t, t - way * win))
        if ear.talk(seconds(x), seconds(y)) < 0.4 or m[x:y].sum() >= max(FITS, 0.5 * usual) * e[x:y].sum():
            ok = t
        elif abs(t - ok) > 1.2 / seconds(1):
            break
    return ok


def _in_first(line, t):
    return t / line['speed'] + line['shift']


def _in_second(line, t):
    return (t - line['shift']) * line['speed']


def off_line(line, m):
    """How far a moment (second of the first, second of the second) lies beside a line, in seconds."""
    return abs(_in_second(line, m[0]) - m[1])


def bounds(a, b, lines, same=()):
    """Where each line holds, in the first one's seconds: [(from, to)], and the pauses between them."""
    rows, pauses = [[max(0.0, lines[0]['shift']), None]], []
    for p, q in zip(lines, lines[1:]):
        c = change(a, b, p, q, same)
        lo, hi, at = c['lo'] - SAFE_S, c['hi'] + SAFE_S, c['at']
        if c['who'] == 'second':                        # it stood still at its second `at`: the first one ran on alone
            c['gap'] = (_in_first(p, at), _in_first(q, at))
            rows[-1][1] = _in_first(p, lo)
            rows.append([_in_first(q, hi), None])
        else:                                           # the first one stood still: the second one ran on alone (told: from the last moment
            c['gap'] = (_in_second(p, at), _in_second(q, at))       # both were surely there to the next one, so no word falls between them)
            c['alone'], c['cut'] = (_in_second(p, lo), _in_second(q, hi)), (lo, hi)
            rows[-1][1] = lo
            rows.append([hi, None])
        pauses.append(c)
    last = lines[-1]
    rows[-1][1] = min(a.s, _in_first(last, b.s))
    return [tuple(r) for r in rows], pauses


# ---------------------------------------------------------------- a pair

def without(span, taken):
    """What is left of a stretch when others are taken out of it, each at least a window long."""
    out = [span]
    for x, y in taken:
        out = [p for u, v in out for p in (((u, min(v, x)), (max(u, y), v)) if x < y else ((u, v),)) if p[1] - p[0] >= EDGE_WIN_S]
    return out


def more_lines(a, b, lines, good):
    """Looks closer where something is said and no line fits (a short stretch between two pauses, a pause near the end). -> the lines anew."""
    swap = len(b.c) > len(a.c)                          # (the windows are taken from the shorter file: its seconds)
    for _ in range(3):
        rows = []
        for n, ln in enumerate(lines):
            lo = max(0.0, ln['shift']) if n == 0 else (lines[n - 1]['on'][-1][0])
            hi = min(a.s, _in_first(ln, b.s)) if n == len(lines) - 1 else lines[n + 1]['on'][0][0]
            got = blocks(a, b, ln, lo, hi)
            inside = [r for t, r, said in got if said and ln['on'][0][0] <= t <= ln['on'][-1][0]]
            usual = float(np.median(inside)) if inside else 0.5
            rows += [(x, y, ln) for x, y in misfits(got, usual)]
        spans, k = [], 0 if swap else 1
        for x, y, ln in rows:                           # (a little around it, in the seconds of the file the windows come from)
            u, v = (x, y) if swap else (_in_second(ln, x), _in_second(ln, y))
            ours = [(p['on'][0][k] + EDGE_WIN_S, p['on'][-1][k] - EDGE_WIN_S) for p in lines if p is not ln]
            spans += without((u - EDGE_WIN_S, v + EDGE_WIN_S), ours)        # (what another line explains needs no second look)
        spans = spans[:12]
        if not spans:
            return lines
        have = {(round(p[0], 2), round(p[1], 2)) for p in good}
        new = [p for p in look(a, b, spans) if p[2] >= SURE and p[3] >= CLEAR and (round(p[0], 2), round(p[1], 2)) not in have]
        if not new:
            return lines
        good += new
        again = lines_in(good)
        if len(again) == len(lines):
            return again
        lines = again
    return lines


def one_pair(a, b, fps, same=()):
    """Every stretch where these two files ran together: ([{'from', 'to', 'shift', 'speed', 'checked', 'agree', 'pieces', 'how'}], the pauses
    between them). NoMatch with the reason when there is none, or when something about them is not clear. same: [(second of the first,
    second of the second)], moments he named: they count more than anything the sound says."""
    if same and (a.silent or b.silent or min(a.s, b.s) < EDGE_WIN_S):
        return [his_word(a, b, same)], []
    if a.silent or b.silent:
        raise NoMatch(f"the {'second' if b.silent else 'first'} recording is silent")
    if min(a.s, b.s) < EDGE_WIN_S:
        raise NoMatch('one of them is under 8 seconds long: too short to tell')
    pts = look(a, b)
    good = [p for p in pts if p[2] >= SURE and p[3] >= CLEAR]
    if same:
        near = [p for m in same for p in around(a, b, m)]
        pts, good = pts + near, sorted({(round(p[0], 2), round(p[1], 2)): p for p in good + near}.values())
    lines = lines_in(good)
    if same and not lines:
        return [his_word(a, b, same)], []
    for m in same:
        if not any(off_line(ln, m) <= AROUND_S for ln in lines):
            lines = with_his(a, b, lines, m)
    if not lines:
        raise NoMatch('no part of the second recording\'s sound was found in the first one' if not good else
                      'the few parts that sound alike don\'t fit together')
    lines = more_lines(a, b, lines, good)
    if len(lines) > PAUSES + 1:
        raise NoMatch(f'they come apart in {len(lines) - 1} places: one of them lost pictures here and there, and one '
                      'moment would be right only around itself')
    where, pauses = bounds(a, b, lines, same)
    out = []
    for ln, (lo, hi) in zip(lines, where):
        if ln.get('how'):                               # (too short for the sound alone: his word, made exact as far as the sound can)
            out.append({'from': round(max(0.0, lo), 5), 'to': round(hi, 5), 'shift': round(ln['shift'], 5), 'speed': ln['speed'], 'checked': [],
                        'agree': 0, 'pieces': 0, 'how': ln['how']})
            continue
        out.append(settled(a, b, ln, lo, hi, fps, [p for p in pts if lo <= p[0] <= hi], len(lines) > 1))
        if same:
            out[-1]['how'] = out[-1]['how'].replace('by the sound', 'by the moment you gave, then by the sound')
    return out, pauses


def his_word(a, b, same):
    """Without sound to compare his moment decides alone (two of them, far apart: the clock's speed too)."""
    from .alongside import by_hand
    got = by_hand(np.zeros(0, np.float32), np.zeros(0, np.float32), same, 25.0)
    return {'from': round(max(0.0, got['shift']), 5), 'to': round(min(a.s, _in_first(got, b.s)), 5), **got}


def with_his(a, b, lines, m):
    """His moment lies on no line the sound shows. After (or before) them it is a stretch of its own, too short to be found by itself; inside one
    of them the sound knows better: NoMatch."""
    for ln in lines:
        first, last = ln['on'][0], ln['on'][-1]
        apart = all(m[k] < first[k] for k in (0, 1)) or all(m[k] > last[k] for k in (0, 1))
        if not apart or any(fits_at(a, b, ln, t) for t in (m[0], _in_first(ln, m[1]))):
            raise NoMatch(f"the moment you gave ({own_clock(m[0])} = {own_clock(m[1])}) and the sound don't fit together: check it")
    return sorted([*lines, near_moment(a, b, m, lines[0]['speed'])], key=lambda ln: ln['on'][0][0])


def fits_at(a, b, line, t):
    """Do the two sound the same around the first one's second t, under this line?"""
    rows = [r for _, r, said in blocks(a, b, line, max(0.0, line['shift'], t - BLOCK_S), min(a.s, _in_first(line, b.s), t + BLOCK_S)) if said]
    return bool(rows) and float(np.median(rows)) >= max(FITS, FITS_SHARE * float(np.median([p[2] for p in line['on']])))


def near_moment(a, b, m, speed):
    """The line through a moment he named, made exact by the few seconds around it when they sound the same in both."""
    room = int(AROUND_S / seconds(1))
    for long in (EDGE_WIN_S, 5.0, FEW_S):
        w = int(long / seconds(1))
        k = min(max(0, int((m[1] - long / 2) / seconds(1))), len(b.c) - w)
        i = max(0, int((seconds(k) - m[1] + m[0]) / seconds(1)) - room)
        if k < 0 or len(a.c[i:]) < w or b.talk(seconds(k), seconds(k) + long) < 0.3:
            continue
        got = Finder(a.c[i:i + w + 2 * room], w).find(b.c[k:k + w])
        if not got or got[1] < SHORT_SURE:
            continue
        y = seconds(k) + 0.15
        shift = seconds(got[0] + i) - seconds(k) / speed
        off = exact(a.x, b.x, y / speed + shift, y, length=min(4.0, long - 0.3))
        return {'shift': shift + (off or 0.0), 'speed': speed, 'on': [(seconds(got[0] + i) + long / 2, seconds(k) + long / 2, got[1], CLEAR, long)],
                'how': 'by the moment you gave, then by the sound'}
    return {'shift': m[0] - m[1] / speed, 'speed': speed, 'on': [(*m, 1.0, CLEAR, 1.0)], 'how': 'by the moment you gave'}


def around(a, b, moment):
    """Windows found within AROUND_S of the moment he named, however many places sound like it."""
    line, out = {'shift': moment[0] - moment[1], 'speed': 1.0}, []
    win, room = int(EDGE_WIN_S / seconds(1)), int(AROUND_S / seconds(1))
    lo, hi = max(0.0, _in_second(line, 0.0)), min(b.s, _in_second(line, a.s))
    for y in np.linspace(lo, max(lo, hi - EDGE_WIN_S), 60):
        k, i = int(y / seconds(1)), int(_in_first(line, y) / seconds(1)) - room
        if i < 0 or i + win + 2 * room > len(a.c) or k + win > len(b.c):
            continue
        got = Finder(a.c[i:i + win + 2 * room], win).find(b.c[k:k + win])
        if got and got[1] >= SURE:
            out.append((seconds(got[0] + i) + EDGE_WIN_S / 2, seconds(k) + EDGE_WIN_S / 2, got[1], CLEAR, EDGE_WIN_S))
    return out


def settled(a, b, line, lo, hi, fps, seen, part):
    """One stretch, checked to the sample (`alongside.finish`) and over all of its length: enough of what is said there must fit."""
    shift, speed = line['shift'], line['speed']
    a0, b0 = max(0.0, lo - 1.0) if part else 0.0, max(0.0, _in_second(line, lo) - 1.0) if part else 0.0
    a1, b1 = (min(a.s, hi + 1.0), min(b.s, _in_second(line, hi) + 1.0)) if part else (a.s, b.s)
    a0, b0 = int(a0 * SR) / SR, int(b0 * SR) / SR
    move = b0 / speed - a0                              # (the two bits count from their own start)
    on = [(p[0] - a0, p[1] - b0, *p[2:4]) for p in line['on'] if a0 <= p[0] <= a1]
    got = finish(a.x[int(a0 * SR):int(a1 * SR)], b.x[int(b0 * SR):int(b1 * SR)], shift + move, speed, fps, on, len(seen), 'by the sound')
    back = b0 / got['speed'] - a0
    got['shift'] = round(got['shift'] - back, 5)
    for c in got['checked']:
        c['at'] = round(c['at'] + a0, 2)
    odd, fits, said = odd_places(a, b, got, lo, hi)
    if fits < AGREE * said:
        raise NoMatch(f"only {fits} of {said} seconds of talk sound the same in both")
    return {'from': round(max(lo, got['shift'], 0.0), 5), 'to': round(min(hi, a.s, _in_first(got, b.s)), 5), **got, **({'odd': odd} if odd else {})}


# ---------------------------------------------------------------- all files of both sides

def everything(a, b, fps, same=None, names=None, known=None, tell=None):
    """Every file of the second side (b: Ears) looked for in every file of the first one (a). same: {(file of the first, file of the second):
    [his moments]}. names: (the first side's file names, the second's), for the reasons. known: what earlier runs found, {(i, j): result of
    `pair_of`}, filled on the way (and ('few', i, j): what `few_seconds` found). -> {'map', 'pauses', 'open': [{'side', 'file', 'why'}], 'order': None or (first side's, second side's
    right order), 'told': [lines worth saying]}"""
    known = {} if known is None else known
    same = same or {}
    names = names or ([f'camera {k + 1}' for k in range(len(a))], [f'screen {k + 1}' for k in range(len(b))])
    todo = [(i, j) for j in range(len(b)) for i in range(len(a))]
    for n, (i, j) in enumerate(todo):
        if tell and len(todo) > 1:
            tell(n, len(todo), i, j)
        if (i, j) not in known or same.get((i, j)):
            known[i, j] = pair_of(a[i], b[j], fps, same.get((i, j)) or ())
    whole = {k: v for k, v in known.items() if len(k) == 2}      # (`few_seconds` keeps its own there too)
    found = {k: [dict(s) for s in v['map']] for k, v in whole.items() if v.get('map')}
    why = {k: v['why'] for k, v in whole.items() if not v.get('map')}
    told = refuse_the_impossible(found, why, names)
    if few_seconds(a, b, found, known):
        told += refuse_the_impossible(found, why, names)
    rows = sorted(({'first': i, 'second': j, **s} for (i, j), v in found.items() for s in v), key=lambda s: (s['first'], s['from']))
    told += clocks(rows) + [f"{names[0][s['first']]} and {names[1][s['second']]}: from {own_clock(x)} to {own_clock(y)} they sound different"
                            for s in rows for x, y in s.pop('odd', [])]
    pauses = [{'first': i, 'second': j, **p} for (i, j) in found for p in known.get((i, j), {}).get('pauses') or []]
    return {'map': rows, 'pauses': pauses, 'open': unplaced(a, b, found, why, names), 'order': right_order(rows, len(a), len(b)), 'told': told}


def pair_of(a, b, fps, same=()):
    """`one_pair` as it is kept: {'map', 'pauses'} or {'why'}."""
    try:
        got, pauses = one_pair(a, b, fps, same)
    except NoMatch as e:
        return {'why': str(e)}
    return {'map': got, 'pauses': [{'who': p['who'], **{k: round(float(p[k]), 3) for k in ('lo', 'hi', 'at')},
                                    **{k: [round(float(x), 3) for x in p[k]] for k in ('gap', 'alone', 'cut') if k in p}}
                                   for p in pauses]}


def _b_range(s):
    return _in_second(s, s['from']), _in_second(s, s['to'])


def refuse_the_impossible(found, why, names):
    """Two files of one side can't have run at the same time: what shares a moment (a recorder that starts the next file a little early) meets
    in the middle of it, what shares more is a wrong place, and the weaker one of the two is taken out."""
    told = []
    while True:
        rows = [(k, s) for k, v in found.items() for s in v]
        clash = None
        for side in (0, 1):
            by = {}
            for k, s in rows:
                by.setdefault(k[side], []).append(((s['from'], s['to']) if side == 0 else _b_range(s), k, s))
            for own, got in by.items():
                got.sort(key=lambda r: r[0])
                for (p, kp, sp), (q, kq, sq) in zip(got, got[1:]):
                    both = p[1] - q[0]
                    if both <= 0 or kp == kq:
                        continue
                    if both <= SAME_TIME_S:
                        mid = (p[1] + q[0]) / 2
                        sp['to'], sq['from'] = (mid, mid) if side == 0 else (_in_first(sp, mid), _in_first(sq, mid))
                    else:
                        clash = clash or (side, own, both, *sorted(((sp['to'] - sp['from'], kp), (sq['to'] - sq['from'], kq))))
        if not clash:
            return told
        side, own, both, (_, weak), (_, strong) = clash
        other = 1 - side
        why[weak] = (f"it would have run at the same time as {names[other][strong[other]]} for {own_clock(both)} (both seem to belong to "
                     f"{names[side][own]}): that can't be")
        del found[weak]


def few_seconds(a, b, found, known):
    """A screen file that began a few seconds before the camera changed its file (or stopped a few seconds after): too little to be found in a
    whole file, but its neighbour tells where to look. -> were there any"""
    new = False
    for j in range(len(b)):
        mine = sorted(((s, i) for (i, k), v in found.items() if k == j for s in v), key=lambda r: _b_range(r[0]))
        for edge, end in (((mine[0], 0), (mine[-1], 1)) if mine else ()):
            s, i = edge
            other = i - 1 if end == 0 else i + 1
            if not 0 <= other < len(a) or (other, j) in found or a[other].silent:
                continue
            lo, hi = (0.0, _b_range(s)[0]) if end == 0 else (_b_range(s)[1], b[j].s)
            if hi - lo < FEW_S:
                continue
            key = ('few', other, j)
            if key not in known:
                known[key] = {'map': [got] if (got := heard_there(a[other], b[j], lo, hi, end, s['speed'])) else []}
            if known[key]['map']:
                found[other, j] = [dict(known[key]['map'][0])]
                new = True
    return new


def heard_there(a, b, lo, hi, end, speed):
    """Seconds lo-hi of the second file b, looked for at the end (end 0) or the start (1) of the first one's file a. Only a clear answer counts:
    very alike, in one place, and the sound itself agrees to the sample at two moments. -> the stretch or None"""
    room = hi - lo
    x0, x1 = (max(0.0, a.s - 2 * room - 1.0), a.s) if end == 0 else (0.0, min(a.s, 2 * room + 1.0))
    i, j = (min(len(a.c), int(x / seconds(1))) for x in (x0, x1))
    for part in (1.0, 0.7, 0.45):                       # (a part of it may be lost between the two files)
        long = min(EDGE_WIN_S, part * room - 0.2)
        y = lo + 0.1 if end == 0 else hi - 0.1 - long   # its start was running with the file before, its end with the one after
        if long < FEW_S - 0.5 or b.talk(y, y + long) < 0.3:
            continue
        k, w = int(y / seconds(1)), int(long / seconds(1))
        got = Finder(a.c[i:j], w).find(b.c[k:k + w]) if j - i > w and k + w <= len(b.c) else None
        if not got or got[1] < 0.55 or got[2] < CLEAR:
            continue
        shift = seconds(got[0] + i) - seconds(k) / speed
        offs = [exact(a.x, b.x, (y + d) / speed + shift, y + d, length=min(1.5, long / 2)) for d in (0.15, long / 2 - 0.05, long - min(1.5, long / 2) - 0.15)]
        offs = [o for o in offs if o is not None]
        if len(offs) < 2 or np.ptp(offs) > 0.01 or abs(offs[0]) > 0.04:
            continue
        shift += float(np.median(offs))
        return {'from': round(max(0.0, shift), 5), 'to': round(min(a.s, b.s / speed + shift), 5), 'shift': round(shift, 5), 'speed': speed,
                'checked': [{'where': 'start', 'at': round((y / speed) + shift, 2), 'off_ms': round(float(np.ptp(offs)) * 1000, 1)}], 'agree': 1, 'pieces': 1,
                'how': 'by the sound of a few seconds, to the sample'}
    return None


def clocks(rows):
    """The same two devices: their clocks differ by the same share in every stretch that is long enough to tell."""
    long = [s for s in rows if s['to'] - s['from'] >= 120 and s['agree']]
    if len(long) < 2:
        return []
    a, b = min(long, key=lambda s: s['speed']), max(long, key=lambda s: s['speed'])
    if b['speed'] - a['speed'] <= CLOCKS:
        return []
    return [f"the two clocks don't differ by the same share everywhere ({(a['speed'] - 1) * 3600:+.1f} s and {(b['speed'] - 1) * 3600:+.1f} s in an "
            'hour): look at the picture and the sound together near the end of each file']


def right_order(rows, n1, n2):
    """The order in which the files of each side were recorded, as the sound shows it: None when it is the one given, else (the first side's,
    the second one's). Files that never met stay where he put them."""
    nodes = [(0, k) for k in range(n1)] + [(1, k) for k in range(n2)]
    links = {n: [] for n in nodes}
    for s in rows:
        links[0, s['first']].append(((1, s['second']), s['shift']))          # (its start, on the clock of the other one)
        links[1, s['second']].append(((0, s['first']), -s['shift']))
    group, at = {}, {}
    for n in nodes:                                     # files that hang together get a place on one clock
        if n in group or not links[n]:
            continue
        group[n], at[n], todo = n, 0.0, [n]
        while todo:
            x = todo.pop()
            for y, d in links[x]:
                if y not in group:
                    group[y], at[y] = n, at[x] + d
                    todo.append(y)
    groups = sorted({group[n] for n in group}, key=lambda g: min(k for (side, k), h in group.items() if h == g and side == 0))
    out = []
    for side, count in ((0, n1), (1, n2)):
        mine = [k for k in range(count) if (side, k) in group]
        placed = [k for g in groups for k in sorted((k for k in mine if group[side, k] == g), key=lambda k: at[side, k])]
        if side == 0 and all([k for k in mine if group[0, k] == g] == [k for k in placed if group[0, k] == g] for g in groups):
            placed = mine                               # (two groups that lie in each other's gaps: his order holds)
        new = iter(placed)
        out.append([next(new) if (side, k) in group else k for k in range(count)])
    return None if out == [list(range(n1)), list(range(n2))] else tuple(out)


def unplaced(a, b, found, why, names):
    """The files that found no place, each with the reason that tells most."""
    out = []
    for side, ears in ((0, a), (1, b)):
        for k, ear in enumerate(ears):
            if any(key[side] == k for key in found):
                continue
            reasons = [w for key, w in sorted(why.items()) if key[side] == k]
            what = 'it is silent' if ear.silent else 'it is under 8 seconds long: too short to tell' if ear.s < EDGE_WIN_S else \
                next((w for w in reasons if not any(x in w for x in ('silent', 'no part of', 'under 8', 'the few parts'))),
                     f"no part of its sound was found in {'any file' if len(names[1 - side]) > 1 else names[1 - side][0]} of the other side")
            out.append({'side': ('first', 'second')[side], 'file': k, 'why': what})
    return out
