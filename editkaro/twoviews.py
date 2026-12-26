"""EK-029: two recordings at once: which one the viewer sees, moment by moment, and why.

    python run.py views <project>                        what is seen when, what is blurred, and the words to change it
    options: --beat 4 guest          that beat of the storyboard: me | screen | only-screen | guest | both | whole | auto
             --show "1:20-1:40=me"   the same by the times of the edit ("whole": the screen not closer there)
             --corner "top left"     you always in this corner of the screen ("auto": the freest one)
             --size 0.35             how large you are there (a share of the picture's height)
             --leave E2              E2 stays readable       --hide "1:20-1:30=0.6,0.1,0.3,0.1"   blur a place yourself
             --talks "0:12=Ram"      who talks at one moment of the edit (a podcast: when EditKaro can't tell whose voice is whose, or has
                                     the two the wrong way round)
             --auto                  forget everything you said here

A tutorial (your camera and your screen): your screen, with you small in a free corner, while something happens there or you point
at it ("yahan click karo"); your face large in the opening, the goodbye, a joke, an opinion, and while nothing happens on the
screen; the screen alone when no corner is free. It goes closer to where you work, and e-mail addresses, keys and phone numbers
on it are blurred by themselves.
A podcast (two people): whoever talks (`whotalks`), both side by side when both talk or laugh, now and then the one who listens.

Every view stays at least about 3 seconds. What you say here is kept in views.json by the moment of your recording, so it stays
through a new cut. settings "auto_views": false = both lined up, you choose in DaVinci Resolve (a blur stays a blur).
"""
import argparse
import datetime
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import alongside, screenlook, sidebyside, viewrules
from .common import ROOT, die, fmt_ts, load_json, project_dir, rate, save_json, settings

HOLD_S = 3.0                    # a view stays at least this long
LEAST_S = 2.0                   # ... and never less than this, beside a view he asked for
IDLE_S = 4.0                    # nothing happens on the screen for this long, and nothing points at it: your face
READ_S = 8.0                    # ... a page that just opened is read first
LONG_S = 8.0                    # a line longer than this is looked at in parts
BUSY = 0.25                     # something happens on the screen for this share of a line: it is shown
NEAR_S = 3.0                    # "yahan" counts when something happens there this close
SNAP_S = 0.4                    # a change of view this close to a cut goes onto the cut
CORNER_NONE = 0.6               # a corner needed more than this by the screen itself: you are not in it
CORNER_MOVE = 5.0               # changing the corner costs this much: only when it is really in the way
CORNER_PARTS_S = 8.0
CORNER_FREE, CORNER_LIKED = 0.3, 0.6    # the corner his rule names: taken when no more than this of it is needed (EK-035)
CLOSER_LEAST_S = 3.5
CLOSER = (1.25, 1.6)            # the screen closer, at least and at most
WRITTEN = 12                    # a block this full of edges (0 to 100) has letters in it
STEP_S = 0.5
FACE_MARKS = {'setup': 'a joke', 'punchline': 'a joke', 'sarcasm': 'a cheeky aside', 'sincere': 'you mean it', 'cta': 'you ask them something',
              'shows': 'you show something to the camera', 'intro': 'you introduce someone'}
SAY = {'first': 'your face, full screen', 'second': 'your screen alone', 'corner': 'your screen, you small in the corner'}
WORDS = {'me': 'first', 'face': 'first', 'my face': 'first', 'camera': 'first', 'host': 'first', 'first': 'first',
         'screen': 'screen', 'corner': 'screen', 'both': 'both', 'only-screen': 'second', 'only screen': 'second', 'screen only': 'second',
         'guest': 'second', 'second': 'second', 'whole': 'whole', 'no zoom': 'whole', 'auto': 'auto'}


# ---------------------------------------------------------------- times

def raw_in(timeline, it):
    """The second a clip of V1 starts at. Of a first recording in several files (EK-036) they are counted through, one file after another
    ("zero": where its file starts on that count), so a moment he named stays his moment, also when a passage is moved."""
    return float(it['src_in']) + float((timeline['media'].get(it['media']) or {}).get('zero') or 0.0)


def raw_at(timeline, f):
    """The first recording's second at timeline frame f."""
    fps = rate(timeline['fps'])
    for it in timeline['tracks']['V1']:
        if it['rec_f'] <= f < it['rec_f'] + it['len_f']:
            return raw_in(timeline, it) + float(Fraction(f - it['rec_f']) / fps)
    last = timeline['tracks']['V1'][-1]
    return raw_in(timeline, last) + float(last['src_out']) - float(last['src_in'])


def frames_of(timeline, a, b):
    """[(first frame, last + 1)]: where the first recording's seconds a-b play in the edit."""
    fps, out = float(rate(timeline['fps'])), []
    for it in timeline['tracks']['V1']:
        s0 = raw_in(timeline, it)
        x = it['rec_f'] + int(round((max(a, s0) - s0) * fps))
        y = it['rec_f'] + int(round((min(b, s0 + it['len_f'] / fps) - s0) * fps))
        if y > x:
            if out and out[-1][1] == x:
                out[-1] = (out[-1][0], y)
            else:
                out.append((x, y))
    return out


def spans(rows, f0, f1, fps):
    """[(from, to, first frame)] the second recording's seconds that play in timeline frames f0-f1 (rows: its clips; several files are
    counted through, one after another, as `screenlook` keeps them)."""
    out = []
    for it in rows:
        a, b = max(f0, it['rec_f']), min(f1, it['rec_f'] + it['len_f'])
        if b > a:
            s = float(it['src_in']) + float(it.get('zero') or 0.0) + (a - it['rec_f']) / fps
            out.append((s, s + (b - a) / fps, a))
    return out


# ---------------------------------------------------------------- the lines of the clean cut

def units(pdir, timeline):
    """The whole edit cut at its lines (a long one at its longest breath): [{'n', 'ws', 'a', 'b'}] in clean seconds, no gaps."""
    from .polish import _lines, word_span
    words, rows = _lines(Path(pdir), timeline)
    out = []
    for ln, ws, a, b in rows:
        if a is None or b is None:
            continue
        todo = [ws]
        while todo:
            part = todo.pop(0)
            t = [word_span(timeline, words[k]) for k in part]
            x, y = t[0][0], t[-1][1]
            if x is None or y is None:
                continue
            if y - x > LONG_S:
                gaps = [(t[k + 1][0] - t[k][1], k + 1) for k in range(len(t) - 1) if t[k + 1][0] is not None and t[k][1] is not None
                        and t[k + 1][0] - x >= HOLD_S and y - t[k + 1][0] >= HOLD_S]
                if gaps and max(gaps)[0] > 0.1:
                    todo[:0] = [part[:max(gaps)[1]], part[max(gaps)[1]:]]
                    continue
            out.append({'n': ln['n'], 'ws': part, 'a': x, 'b': y})
    out.sort(key=lambda u: u['a'])
    total = float(timeline['duration'])
    if not out:
        return words, [{'n': None, 'ws': [], 'a': 0.0, 'b': total}]
    out[0]['a'] = 0.0
    for u, v in zip(out, out[1:]):
        u['said_end'], u['b'] = u['b'], v['a']
    out[-1]['said_end'], out[-1]['b'] = out[-1]['b'], total
    return words, [u for u in out if u['b'] - u['a'] > 0.05]


# ---------------------------------------------------------------- a tutorial

def wants(us, words, table, scr, base, fps, marks):
    """What each part of the edit asks for: adds 'want' ('first' | 'screen'), 'why', 'strong' to the units."""
    from .arrange import said

    def seen(a, b):
        return spans(base, int(round(a * fps)), int(round(b * fps)), fps)

    def share(a, b):
        ss = seen(a, b)
        long = sum(y - x for x, y, _ in ss)
        return sum(scr.share(x, y) * (y - x) for x, y, _ in ss) / long if long else 0.0

    def moved(a, b):
        return any(scr.first(x, y) is not None for x, y, _ in seen(a, b))

    def opened(a, b):
        return any(scr.big(x, y) for x, y, _ in seen(a, b))
    before = None                                       # the last part that showed the screen
    for k, u in enumerate(us):
        a, b = u['a'], u['b']
        has = sum(y - x for x, y, _ in seen(a, b)) >= 0.98 * (b - a)
        show, me, point = (said(words, u['ws'], table, kind) for kind in ('show', 'me', 'point'))
        mark = (marks.get(u['n']) or ('',))[0]
        act = share(a, b) if has else 0.0
        u['act'] = act
        want = None
        if not has:
            want = ('first', 'the screen was not recorded here', True)
        elif show and not (k == 0 and act < BUSY):
            want = ('screen', f'you say "{show}"', True)
        elif k == 0:
            want = ('first', 'the opening', True)
        elif k == len(us) - 1 and act < BUSY:
            want = ('first', 'the goodbye', True)
        elif mark in FACE_MARKS and act < 0.6:
            want = ('first', FACE_MARKS[mark], True)
        elif me and act < 0.6:
            want = ('first', f'you say what you think ("{me}")', True)
        elif point and moved(max(0.0, a - NEAR_S), b + NEAR_S):
            want = ('screen', f'you say "{point}"', True)
        elif act >= BUSY:
            want = ('screen', 'something happens on the screen', False)
        elif point and before is not None:
            want = ('screen', f'you say "{point}"', False)
        if want:
            u['want'], u['why'], u['strong'] = want
            before = u if u['want'] == 'screen' else None
    k = 0
    while k < len(us):                                  # the quiet parts: together, between two that know what they want
        if 'want' in us[k]:
            k += 1
            continue
        j = k
        while j < len(us) and 'want' not in us[j]:
            j += 1
        prev, nxt = us[k - 1] if k else None, us[j] if j < len(us) else None
        long = us[j - 1]['b'] - us[k]['a']
        on = prev is not None and prev['want'] == 'screen'
        reading = READ_S if on and opened(max(prev['a'], prev['b'] - 4.0), prev['b']) else IDLE_S
        stay = on and (long < reading if nxt is None or nxt['want'] == 'screen' else long < HOLD_S)
        for u in us[k:j]:
            u.update({'want': 'screen', 'why': prev['why'], 'strong': False} if stay else
                     {'want': 'first', 'why': 'you talk, nothing happens on the screen', 'strong': False})
        k = j
    return us


def joined(rows):
    """Neighbours that show the same become one."""
    out = []
    for c in rows:
        p = out[-1] if out else None
        if p and p['view'] == c['view'] and p.get('corner') == c.get('corner') and kept(p) == kept(c):
            p['f1'] = c['f1']
            p['strong'] = p.get('strong') or c.get('strong')
        else:
            out.append(dict(c))
    return out


def kept(c):
    """A view that stays as it is: he asked for it, or it is the listener's short look (whotalks)."""
    return bool(c.get('yours') or c.get('fixed'))


def settle(rows, least):
    """No view shorter than `least` frames (one he asked for stays as it is): one that matters takes the time from its
    neighbour, any other goes into it."""
    rows = joined([c for c in rows if c['f1'] > c['f0']])
    while len(rows) > 1:
        short = [k for k, c in enumerate(rows) if not kept(c) and c['f1'] - c['f0'] < least]
        if not short:
            break
        k = min(short, key=lambda i: rows[i]['f1'] - rows[i]['f0'])
        c, moved = rows[k], False
        need = least - (c['f1'] - c['f0'])
        for j in (k + 1, k - 1) if c.get('strong') else ():
            if 0 <= j < len(rows) and not kept(rows[j]) and rows[j]['f1'] - rows[j]['f0'] - need >= least:
                if j > k:
                    c['f1'] += need
                    rows[j]['f0'] += need
                else:
                    c['f0'] -= need
                    rows[j]['f1'] -= need
                moved = True
                break
        if not moved:
            near = [j for j in (k - 1, k + 1) if 0 <= j < len(rows)]
            j = max(near, key=lambda i: (not kept(rows[i]), rows[i]['f1'] - rows[i]['f0']))
            if j < k:
                rows[j]['f1'] = c['f1']
            else:
                rows[j]['f0'] = c['f0']
            rows.pop(k)
        rows = joined(rows)
    return rows


def snapped(rows, timeline, fps):
    """A change of view close to a cut goes onto the cut: two jumps become one."""
    cuts = [it['rec_f'] for it in timeline['tracks']['V1']][1:]
    for a, b in zip(rows, rows[1:]):
        near = min(cuts, key=lambda c: abs(c - a['f1']), default=None)
        if near is not None and abs(near - a['f1']) <= SNAP_S * fps and a['f0'] < near < b['f1']:
            a['f1'] = b['f0'] = near
    return rows


# ---------------------------------------------------------------- what he said

def answers(pdir):
    return load_json(Path(pdir) / 'views.json', {}) or {}


def keep(pdir, got):
    save_json(Path(pdir) / 'views.json', {**got, 'when': datetime.datetime.now().isoformat(timespec='seconds')})


def overlaid(rows, timeline, said):
    """His own choices over the ones made here."""
    for x in said.get('show') or []:
        if x['view'] == 'whole':
            continue
        for a, b in frames_of(timeline, x['a'], x['b']):
            out = []
            for c in rows:
                if c['f1'] <= a or c['f0'] >= b:
                    out.append(c)
                    continue
                if c['f0'] < a:
                    out.append({**c, 'f1': a})
                if c['f1'] > b:
                    out.append({**c, 'f0': b})
            out.append({'f0': a, 'f1': b, 'view': x['view'], 'why': 'you asked for it', 'yours': True})
            rows = sorted(out, key=lambda c: c['f0'])
    return rows


def there_only(rows, base, total, fps, least, why, alone=()):
    """The first recording wherever the second one was not running (it started later, or stopped sooner): whoever talks, and also over his own
    choice, because there is no picture to show. alone: where only the second one ran (no first recording to hold on to right before)."""
    return only(rows, gaps(base, total), total, least, 'first', why, {b for _, b in alone})


def gaps(base, total):
    """[(first frame, last + 1)] of the edit where the second recording was not running."""
    gone, at = [], 0
    for it in sorted(base, key=lambda it: it['rec_f']):
        if it['rec_f'] > at:
            gone.append((at, it['rec_f']))
        at = max(at, it['rec_f'] + it['len_f'])
    if at < total:
        gone.append((at, total))
    return gone


def without_camera(timeline):
    """[(first frame, last + 1)] where only the second recording was running (EK-036): V1 plays the second one itself there."""
    out = []
    for it in timeline['tracks']['V1']:
        if alongside.no_camera(timeline['media'].get(it.get('media'))):
            if out and out[-1][1] == it['rec_f']:
                out[-1] = (out[-1][0], it['rec_f'] + it['len_f'])
            else:
                out.append((it['rec_f'], it['rec_f'] + it['len_f']))
    return out


def only(rows, gone, total, least, view, why, new=()):
    """The rows with nothing but `view` in the stretches `gone`: there is no other picture there. It is held a moment before a stretch, so it
    never flashes; after it when the stretch begins the video or lies on a frame of `new`."""
    def cut_out(rows, gone):
        out = []
        for c in rows:
            at = c['f0']
            for a, b in gone:
                a, b = max(a, at), min(b, c['f1'])
                if b <= a or c['view'] == view:
                    continue
                if a > at:
                    out.append({**c, 'f0': at, 'f1': a})
                out.append({'f0': a, 'f1': b, 'view': view, 'why': why, 'fixed': True})
                at = b
            if at < c['f1']:
                out.append({**c, 'f0': at})
        return out
    if not gone or all(c['view'] == view for c in rows):
        return rows
    held = [(a, min(total, a + least)) if a == 0 or a in new else (max(0, b - least), b) for a, b in gone]     # (never a flash of it)
    return cut_out(settle(cut_out(rows, [(min(a, x), max(b, y)) for (a, b), (x, y) in zip(gone, held)]), least), gone)


# ---------------------------------------------------------------- the corner, and closer

def corners(rows, scr, base, boxes, said, fps, rule=(None, None)):
    """Gives every 'screen' stretch its corner, or none where the screen needs them all: 'corner' or 'second'. rule (EK-035): (the corner he
    likes, or 'none', its number): that one wherever it is mostly free."""
    fixed = said.get('corner') if said.get('corner') in sidebyside.CORNERS else None
    todo = []
    for c in rows:
        if c['view'] != 'screen':
            todo.append(c)
            continue
        cuts = [c['f0']]                                # a long stretch: the corner may change where a new page opens
        for x, y, f in spans(base, c['f0'], c['f1'], fps):
            for s in scr.big(x, y):
                g = f + int(round((s - x) * fps))
                if g - cuts[-1] >= CORNER_PARTS_S * fps and c['f1'] - g >= CORNER_PARTS_S * fps:
                    cuts.append(g)
        todo += [{**c, 'f0': a, 'f1': b} for a, b in zip(cuts, [*cuts[1:], c['f1']])]
    states = [fixed] if fixed else [*sidebyside.CORNERS, None]
    lean = {n: 0.04 * k for k, n in enumerate(sidebyside.CORNERS)}
    like, num = (None, None) if fixed else rule
    best = {s: (0.0, []) for s in states}
    for c in todo:
        if c['view'] != 'screen':
            continue
        ss = spans(base, c['f0'], c['f1'], fps)
        long = sum(y - x for x, y, _ in ss) or 1.0
        cost = {None: CORNER_NONE * long}
        for n in sidebyside.CORNERS:
            cost[n] = sum((scr.busy(boxes[n], x, y) + lean[n]) * (y - x) for x, y, _ in ss)
            if n == like and cost[n] <= CORNER_FREE * long:
                cost[n] -= CORNER_LIKED * long
        if like == 'none':                              # (a stretch he asked for himself keeps its corner)
            cost = {n: v if (n is None) != bool(c.get('yours')) else 1e6 for n, v in cost.items()}
        new = {}
        for s in states:
            p = min(states, key=lambda q: best[q][0] + (0 if q == s or not best[q][1] else CORNER_MOVE if q and s else CORNER_MOVE / 2))
            step = 0 if p == s or not best[p][1] else CORNER_MOVE if p and s else CORNER_MOVE / 2
            new[s] = (best[p][0] + step + cost[s], best[p][1] + [s])
        best = new
    picks = iter(min(best.values(), key=lambda v: v[0])[1])
    for c in todo:
        if c['view'] == 'screen':
            n = next(picks)
            c.update({'view': 'corner', 'corner': n} if n else {'view': 'second'})
            if num and like == (n or 'none') and not c.get('yours'):
                c.setdefault('rule', num)
            elif not n and not c.get('yours'):
                c['why'] += '; no corner is free'
    return joined(todo)


def closer(c, scr, base, fps, face, whole=()):
    """Where the screen goes closer in one stretch: [{'f0', 'f1', 'x', 'y', 'w'}]. face: the corner you are in (shares), or None."""
    step = max(1, int(round(STEP_S * fps)))
    out, cur = [], None

    def close(page=None):                               # page: the frame another page opens: not closer there any more
        nonlocal cur
        if cur:
            a = max(c['f0'], cur['a'] - int(0.3 * fps))
            b = min(c['f1'], cur['b'] + int(1.2 * fps), page or c['f1'])
            if a - c['f0'] <= 0.6 * fps:
                a = c['f0']
            if c['f1'] - b <= 0.8 * fps:
                b = c['f1']
            if b - a >= CLOSER_LEAST_S * fps and cur['n'] >= 3:
                ink = [scr.written(x, y) for x, y, _ in spans(base, a, b, fps)]
                got = _frame_for(cur['box'], face, np.max(ink, axis=0) if ink else None)
                if got:
                    out.append({'f0': a, 'f1': b, 'x': got[0], 'y': got[1], 'w': got[2]})
        cur = None
    for a in range(c['f0'], c['f1'], step):
        b = min(c['f1'], a + step)
        ss = spans(base, a, b, fps)
        page = [f + int((s - x) * fps) for x, y, f in ss for s in scr.big(x, y)]
        if page or any(x < b and a < y for x, y in whole):
            close(page[0] if page else None)
            continue
        boxes = [w for w in (scr.where(x, y) for x, y, _ in ss) if w]
        if not boxes:
            if cur and a - cur['b'] > 2.5 * fps:
                close()
            continue
        box = _around(boxes)
        if cur:
            both = _around([cur['box'], box])
            if max(both[2] - both[0], both[3] - both[1]) <= 0.5:
                cur.update(box=both, b=b, n=cur['n'] + 1)
                continue
            close()
        if max(box[2] - box[0], box[3] - box[1]) <= 0.5:
            cur = {'box': box, 'a': a, 'b': b, 'n': 1}
    close()
    for p, q in zip(out, out[1:]):                      # two close together: from one to the other, not out and in
        if q['f0'] - p['f1'] < 2 * fps:
            p['f1'] = q['f0'] = max(p['f0'] + int(CLOSER_LEAST_S * fps), min(p['f1'], q['f0']))
    return [z for z in out if z['f1'] - z['f0'] >= 2 * fps]


def _around(boxes):
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)


def _cuts(ink, cx, cy, w):
    """How many of the closer picture's four sides cut through something written (0 to 4)."""
    rows, cols = ink.shape
    x0, y0, x1, y1 = cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2
    r = slice(int(y0 * rows), max(int(y0 * rows) + 1, int(np.ceil(y1 * rows - 1e-6))))
    c = slice(int(x0 * cols), max(int(x0 * cols) + 1, int(np.ceil(x1 * cols - 1e-6))))
    n = 0.0
    for at, size, line in ((x0, cols, lambda k: ink[r, k]), (x1, cols, lambda k: ink[r, k]), (y0, rows, lambda k: ink[k, c]), (y1, rows, lambda k: ink[k, c])):
        if 0.004 < at < 0.996:
            n += min(1.0, float((line(min(size - 1, int(at * size))) > WRITTEN).sum()) / 2)
    return n


def _frame_for(box, face, ink=None):
    """(middle x, middle y, width) of the closer picture for what happens in a box: clear of you in the corner, and if it can be with no word
    cut at its sides (ink: `Screen.written`); or None."""
    x0, y0, x1, y1 = box
    least = min(1 / CLOSER[0], max(1 / CLOSER[1], 1.5 * max(x1 - x0, y1 - y0)))

    def hidden(cx, cy, w):
        if not face:
            return 0.0
        t = ((x0 - cx) / w + 0.5, (y0 - cy) / w + 0.5, (x1 - cx) / w + 0.5, (y1 - cy) / w + 0.5)
        ix, iy = min(t[2], face[2]) - max(t[0], face[0]), min(t[3], face[3]) - max(t[1], face[1])
        return max(0.0, ix) * max(0.0, iy) / max(1e-6, (t[2] - t[0]) * (t[3] - t[1]))
    best = None
    for w in np.linspace(least, 1 / CLOSER[0], 4) if least < 1 / CLOSER[0] - 0.01 else [least]:
        cx = min(max((x0 + x1) / 2, w / 2), 1 - w / 2)
        cy = min(max((y0 + y1) / 2, w / 2), 1 - w / 2)
        for gx in [cx, *np.linspace(w / 2, 1 - w / 2, 17)]:
            for gy in [cy, *np.linspace(w / 2, 1 - w / 2, 17)]:
                if x0 < gx - w / 2 - 0.01 or x1 > gx + w / 2 + 0.01 or y0 < gy - w / 2 - 0.01 or y1 > gy + w / 2 + 0.01 or hidden(gx, gy, w) > 0.05:
                    continue
                cost = 0.5 * (abs(gx - cx) + abs(gy - cy)) / w + (w - least) + (0.2 * _cuts(ink, gx, gy, w) if ink is not None else 0.0)
                if best is None or cost < best[0] - 1e-9:
                    best = (cost, float(gx), float(gy), float(w))
    return tuple(round(v, 4) for v in best[1:]) if best else None


def pages(c, scr, base, fps):
    """One stretch in parts: a new one where a cut took out the moment another page opened. (Across it the picture doesn't glide: it is a
    cut, and what was closer on the old page is nothing on the new one.)"""
    at = [c['f0']]
    for p, q in zip(base, base[1:]):
        s = sorted((float(p['src_in']) + p['len_f'] / fps, float(q['src_in'])))
        other = p.get('media') != q.get('media')        # (EK-036: another file of the screen: another page)
        if at[-1] < q['rec_f'] < c['f1'] and (other or s[1] - s[0] > 1 / fps and scr.big(*(v + float(q.get('zero') or 0.0) for v in s))):
            at.append(q['rec_f'])
    return [{**c, 'f0': a, 'f1': b} for a, b in zip(at, [*at[1:], c['f1']])]


def path_keys(zs, c, fps):
    """The closer picture's way through one stretch: [[frame, x, y, width]]."""
    ease, full, out = int(round(sidebyside.EASE_S * fps)), [0.5, 0.5, 1.0], []
    for k, z in enumerate(zs):
        at = [z['x'], z['y'], z['w']]
        prev = zs[k - 1] if k and zs[k - 1]['f1'] == z['f0'] else None
        nxt = zs[k + 1] if k + 1 < len(zs) and zs[k + 1]['f0'] == z['f1'] else None
        if prev:
            out.append([z['f0'] + ease, *at])
        elif z['f0'] == c['f0']:
            out.append([z['f0'], *at])
        else:
            out += [[z['f0'], *full], [z['f0'] + ease, *at]]
        if nxt or z['f1'] == c['f1']:
            out.append([z['f1'], *at])
        else:
            out += [[z['f1'] - ease, *at], [z['f1'], *full]]
    return out


# ---------------------------------------------------------------- what nobody should read

def private(pdir, said):
    """[{'id', 'kind', 'text', 'spots', 'blurred'}]: found on the screen, and named by him ("--hide")."""
    leave = set(said.get('leave') or [])
    out = [{**x, 'blurred': x['id'] not in leave} for x in screenlook.items(pdir)]
    for k, h in enumerate(said.get('hide') or [], 1):
        out.append({'id': f'H{k}', 'kind': 'hand', 'text': '', 'spots': [[h['a'], h['b'], h['box']]], 'blurred': f'H{k}' not in leave})
    return out


# ---------------------------------------------------------------- the whole of it, onto the timeline

def face_of(pdir, m):
    """(middle x, middle y, height) of the face in a recording, as shares, from 12 of its pictures (kept); None: no face."""
    f = Path(pdir) / 'alongside' / 'faces.json'
    got = load_json(f, {}) or {}
    st = Path(m['path']).stat() if Path(m['path']).is_file() else None
    if not st:
        return None
    key = f"{Path(m['path']).name}|{st.st_size}|{int(st.st_mtime)}"
    if key not in got:
        import cv2
        from .gamecam import pictures
        from .vision import faces
        rows = []
        for img in pictures(m['path'], float(m['duration']), 12):
            k = min(1.0, 960 / img.shape[1])
            seen = faces(cv2.resize(img, None, fx=k, fy=k) if k < 1 else img, 0.05)
            rows += [seen[0][:3]] if seen else []
        got[key] = [round(float(v), 4) for v in np.median(np.array(rows), axis=0)] if len(rows) >= 3 else None
        f.parent.mkdir(parents=True, exist_ok=True)
        save_json(f, got)
    return tuple(got[key]) if got[key] else None


def lay(pdir, project, timeline, quiet=True):
    """alongside.lay's second half: the views, the corner, what goes closer and what is blurred, on O1 and O2."""
    tog, note = alongside.together(project), timeline['together']
    base = [dict(it) for it in timeline['tracks']['O1']]
    fps, W, H = float(rate(timeline['fps'])), int(timeline['width']), int(timeline['height'])
    total = int(timeline['frames'])
    if not base or not total or not timeline['tracks']['V1']:
        return timeline
    said, tutorial = answers(pdir), tog['kind'] == 'tutorial'
    alone = without_camera(timeline)
    firsts = [m for m in (timeline['media'][it['media']] for it in timeline['tracks']['V1']) if not alongside.no_camera(m)]
    m1 = firsts[0] if firsts else timeline['media'][timeline['tracks']['V1'][0]['media']]
    here = all(Path(m['path']).is_file() for m in [*firsts, m1, *(m for m in timeline['media'].values() if alongside.is_beside(m))])
    auto = settings().get('auto_views', True) is not False
    from .rulefacts import view_rules
    follow = view_rules(pdir)                           # EK-035: his own rules about who is seen; what he said for this video is stronger
    said = {'size': viewrules.number(follow, 'corner_size', None), **said}
    rows = [{'f0': 0, 'f1': total, 'view': 'first', 'why': 'you choose the views yourself ("auto_views": false)' if not auto else ''}]
    scr = (screenlook.run(pdir, alongside.seconds_of(tog), quiet) if here else screenlook.load(pdir)) if tutorial else None
    if scr:                                             # a message that pops up is not what you do there
        scr = scr.without([s for x in screenlook.items(pdir) if x['kind'] == 'message' for s in x['spots']])
    face1 = face_of(pdir, m1)
    boxes = {}
    if auto and tutorial and scr:
        from .arrange import order_words
        from .reader import line_marks
        words, us = units(pdir, timeline)
        us = viewrules.no_face(wants(us, words, order_words(ROOT / 'data' / 'look_words.txt'), scr, base, fps, line_marks(pdir)), follow)
        edges = [0, *[int(round(u['a'] * fps)) for u in us[1:]], total]
        rows = [{'f0': a, 'f1': b, 'view': u['want'], 'why': u['why'], 'strong': u['strong'], **({'rule': u['rule']} if u.get('rule') else {})}
                for u, a, b in zip(us, edges, edges[1:])]
        rows = snapped(viewrules.held(rows, settle, HOLD_S, follow, fps), timeline, fps)
    elif auto and not tutorial:
        from .whotalks import cells
        rows = snapped(viewrules.held(cells(pdir, timeline, tog, base, fps), settle, HOLD_S, follow, fps), timeline, fps)
    if auto:
        rows = settle(overlaid(rows, timeline, said), int(round(LEAST_S * fps)))
        rows = there_only(rows, base, total, fps, int(round(LEAST_S * fps)),
                          'the screen was not recorded here' if tutorial else f"{note['names'][1]}'s camera was not running here", alone)
    rows = only(rows, alone, total, int(round(LEAST_S * fps)), 'second',      # (last, and also with "auto_views" off: V1 has no other picture)
                'your camera was off here' if tutorial else f"{note['names'][0]}'s camera was off here")
    size = min(0.6, max(0.12, float(said.get('size') or sidebyside.CORNER_H)))
    if tutorial:
        boxes = {n: sidebyside.corner_box(face1, m1, W, H, n, size) for n in sidebyside.CORNERS}
        if scr:
            rects = {n: sidebyside.seen_at(b, m1, W, H) for n, b in boxes.items()}
            rows = corners([{**c, 'view': 'screen'} if c['view'] == 'both' else c for c in rows], scr, base, rects, said, fps,
                           follow.get('corner') or (None, None))
        else:
            rows = [{**c, 'view': 'corner', 'corner': 'bottom right'} if c['view'] in ('screen', 'both') else c for c in rows]
    else:
        rows = [{**c, 'view': 'second'} if c['view'] == 'screen' else c for c in rows]
    for k, c in enumerate(rows, 1):
        c['id'] = f'W{k}'
        c.pop('strong', None)
        c.pop('fixed', None)
    note['views'] = rows
    # closer to where he works
    zs, keys = [], []
    whole = [s for x in said.get('show') or [] if x['view'] == 'whole' for s in frames_of(timeline, x['a'], x['b'])]
    if scr and auto:
        for c in rows:
            if c['view'] in ('corner', 'second'):
                for part in pages(c, scr, base, fps):
                    got = closer(part, scr, base, fps, rects.get(c.get('corner')), whole)
                    zs += got
                    keys += [path_keys(got, part, fps)] * len(got)
    for k, z in enumerate(zs, 1):
        z['id'] = f'C{k}'
    note['closer'] = zs
    note['private'] = _tracks(pdir, timeline, tog, rows, zs, keys, private(pdir, said) if tutorial else [], boxes, size, W, H, fps, here)
    return timeline


def _tracks(pdir, timeline, tog, rows, zs, keys, hide, boxes, size, W, H, fps, here):
    """O1 and O2 from the views. -> the private places the video shows: [{'id', 'kind', 'text', 'f0', 'f1', 'blurred'}]"""
    from fractions import Fraction as F
    base, told = [dict(it) for it in timeline['tracks']['O1']], []
    cuts = {c['f0'] for c in rows} | {z[k] for z in zs for k in ('f0', 'f1')}
    places = []                                         # (first frame, last + 1, from, to, box) of every blur in the edit
    for x in hide:
        for a, b, box in x['spots']:
            for s0, s1, f in spans(base, 0, int(timeline['frames']), fps):
                lo, hi = max(a, s0), min(b, s1)
                if hi - lo <= 0.02:
                    continue
                fa, fb = f + int(np.floor((lo - s0) * fps)), min(int(timeline['frames']), f + int(np.ceil((hi - s0) * fps)))
                if x['blurred']:
                    cuts |= {fa, fb}
                    places.append((fa, fb, a, b, box))
                for c in rows:                          # told only where the screen is seen
                    u, v = max(fa, c['f0']), min(fb, c['f1'])
                    if v <= u or c['view'] == 'first':
                        continue
                    last = next((t for t in told if t['id'] == x['id'] and u - t['f1'] < fps), None)
                    if last:
                        last['f1'] = max(last['f1'], v)
                    else:
                        told.append({'id': x['id'], 'kind': x['kind'], 'text': x['text'], 'f0': u, 'f1': v, 'blurred': x['blurred']})

    def cell(f):
        return next(c for c in rows if c['f0'] <= f < c['f1'])
    both, placed = any(c['view'] == 'both' for c in rows), {}

    def box_of(mid, where):
        """The box of a recording there: each file by its own face (the camera may have been moved between two of them)."""
        if (mid, where) not in placed:
            m = timeline['media'][mid]
            face = face_of(pdir, m) if here or not alongside.is_beside(m) else None
            placed[mid, where] = sidebyside.half_box(face, m, W, H, where) if where in ('left', 'right') else \
                sidebyside.corner_box(face, m, W, H, where, size)
        return placed[mid, where]
    out = []
    for it in alongside.twins(timeline, tog, sorted(cuts)):
        c = cell(it['rec_f'])
        it['enabled'] = c['view'] != 'first'
        if c['view'] == 'both':
            it.update(layout='half', box=box_of(it['media'], 'right'))
        s0, zero = float(it['src_in']), float(it.get('zero') or 0.0)     # (the blur and the way closer: in the file's own seconds)
        want = {}
        spots = [[round(a - zero, 3), round(b - zero, 3), list(box)] for fa, fb, a, b, box in places if fa < it['rec_f'] + it['len_f'] and it['rec_f'] < fb]
        if spots:
            want['hide'] = spots
        if it['enabled'] and any(z['f0'] <= it['rec_f'] < z['f1'] for z in zs):
            z, way = next((z, way) for z, way in zip(zs, keys) if z['f0'] <= it['rec_f'] < z['f1'])
            i = [k for k, (f, *_) in enumerate(way) if z['f0'] <= f <= z['f1']]
            i = range(max(0, i[0] - 1), min(len(way), i[-1] + 2)) if i else ()
            want['keys'] = [[round(s0 + (way[k][0] - it['rec_f']) / fps, 4), *way[k][1:]] for k in i]
        if want:
            it['closer'] = want
        out.append(it)
    timeline['tracks']['O1'] = out
    small = []
    for it in timeline['tracks']['V1']:
        a, b = it['rec_f'], it['rec_f'] + it['len_f']
        if alongside.no_camera(timeline['media'].get(it['media'])):     # no camera there; what is blurred is so below too
            spots = [s for o in out if a <= o['rec_f'] < b for s in (o.get('closer') or {}).get('hide') or []]
            it.pop('closer', None)
            if spots:
                it['closer'] = {'hide': [s for k, s in enumerate(spots) if s not in spots[:k]]}
            continue
        edges = sorted({a, b} | {c['f0'] for c in rows if a < c['f0'] < b})
        for x, y in zip(edges, edges[1:]):
            c = cell(x)
            if both and c['view'] != 'both' or not both and not boxes:
                continue
            box = box_of(it['media'], 'left' if both else c.get('corner') or _near_corner(rows, c))
            p = sidebyside._piece(it, x, y, F(rate(timeline['fps'])))
            small.append({'media': it['media'], 'src_in': round(p['src_in'], 6), 'src_out': round(p['src_out'], 6), 'rec_f': x, 'len_f': y - x,
                          'rec_in': round(x / fps, 6), 'layout': 'half' if both else 'corner', 'box': box,
                          'enabled': c['view'] in ('both', 'corner')})
    if any(p['enabled'] for p in small):
        timeline['tracks']['O2'] = small
    told.sort(key=lambda t: t['f0'])
    return told


def _near_corner(rows, c):
    """The corner you are in just before or after a stretch without one (switched on by hand in Resolve: no jump)."""
    k = next(i for i, r in enumerate(rows) if r is c)
    for d in range(1, len(rows)):
        for j in (k - d, k + d):
            if 0 <= j < len(rows) and rows[j].get('corner'):
                return rows[j]['corner']
    return 'bottom right'


def again(pdir, timeline):
    """The views once more (`polish --build`: the reader has marked the jokes and opinions since the cut). In the same timeline."""
    if alongside.on(timeline):
        alongside.lay(pdir, load_json(Path(pdir) / 'project.json', {}) or {}, timeline)
    return timeline


# ---------------------------------------------------------------- in words: the storyboard, the critic, the helpers

def words_for(timeline, c):
    """A view in plain words."""
    n = timeline['together']['names']
    if timeline['together']['kind'] == 'tutorial':
        return SAY[c['view']] + (f" ({c['corner']})" if c.get('corner') else '')
    return {'first': f'{n[0]}, full screen', 'second': f'{n[1]}, full screen', 'both': f'{n[0]} and {n[1]} side by side'}[c['view']]


def running(timeline):
    """What was running when, in one line: "0:00-3:10 both, 3:10-4:05 only your camera (the screen was not recorded)". '' when both ran all the
    way, and in every other video."""
    tog = alongside.on(timeline)
    if not tog:
        return ''
    total, fps = int(timeline['frames']), float(rate(timeline['fps']))
    holes, alone = gaps(timeline['tracks'].get('O1') or [], total), without_camera(timeline)
    holes = [h for h in holes if h[1] - h[0] > 0.5 * fps]       # (a few pictures at a file's edge or a pause are nothing to tell)
    if not holes and not alone:
        return ''
    n = tog['names']
    tutorial = tog['kind'] == 'tutorial'
    say = {'first': f'only {n[0]} (the screen was not recorded)' if tutorial else f"only {n[0]} ({n[1]}'s camera was off)",
           'second': f'only {n[1]} (your camera was off)' if tutorial else f"only {n[1]} ({n[0]}'s camera was off)", 'both': 'both'}
    rows, at = [], 0
    for a, b, what in sorted([(a, b, 'first') for a, b in holes] + [(a, b, 'second') for a, b in alone]):
        rows += [(at, a, 'both')] if a > at else []
        rows.append((a, b, what))
        at = b
    rows += [(at, total, 'both')] if at < total else []
    return ', '.join(f'{fmt_ts(a / fps)}-{fmt_ts(b / fps)} {say[what]}' for a, b, what in rows)


def view_at(timeline, f):
    """The view at timeline frame f, or None."""
    tog = alongside.on(timeline)
    return next((c for c in (tog or {}).get('views') or [] if c['f0'] <= f < c['f1']), None)


def hides_you(timeline):
    """[(first frame, last + 1)]: where the first recording's whole picture is not seen (the second one, or both in halves)."""
    return [(c['f0'], c['f1']) for c in (alongside.on(timeline) or {}).get('views') or [] if c['view'] != 'first']


def side_of_text(timeline, f, side):
    """The pop-up's side at frame f: not over you in a lower corner."""
    c = view_at(timeline, f) or {}
    return {'bottom left': 'right', 'bottom right': 'left'}.get(c.get('corner'), side)


def events(timeline):
    """The storyboard's rows: every change of view, the screen closer, what is blurred."""
    tog = alongside.on(timeline)
    if not tog:
        return []
    fps, out = float(rate(timeline['fps'])), []
    for c in tog['views']:
        w = words_for(timeline, c)
        out.append((c['f0'] / fps, w[0].upper() + w[1:] + (f" ({c['why']})" if c.get('why') else '') + viewrules.ends(c.get('rule')), [c['id']]))
    for z in tog.get('closer') or []:
        out.append((z['f0'] / fps, f"Your screen closer ({1 / z['w']:.0%}), where you work ({z['id']})", [z['id']]))
    for p in tog.get('private') or []:
        what = screenlook.KINDS.get(p['kind'], 'something private') + (f" ({p['text']})" if p['text'] else '')
        out.append((p['f0'] / fps, f"{p['id']}: {what} on your screen, " + (f'blurred ("leave {p["id"]} visible" if it is fine)' if p['blurred']
                                                                               else 'left visible, as you said'), [p['id']]))
    return out


def with_views(beats, timeline):
    """Every beat says which view it is (the boxes of the page: "Beat 4: show the guest")."""
    tog = alongside.on(timeline)
    if not tog:
        return beats
    fps = float(rate(timeline['fps']))
    at = {z['id']: z['f0'] / fps + sidebyside.EASE_S + 0.1 for z in tog.get('closer') or []}
    at.update({p['id']: p['f0'] / fps + 0.6 for p in tog.get('private') or []})
    for b in beats:
        ids = set(b.get('ids') or [])
        if b.get('view') or {'cold_open', 'tv_break', 'outro'} & ids:
            continue
        c = view_at(timeline, int(min(b['t'] + 0.3, float(timeline['duration']) - 0.05) * fps))
        if c:
            b['view'] = words_for(timeline, c)
            if c['id'] not in ids:
                b['what'].insert(0, f"The view: {b['view']}")
        if 'still_t' not in b and ids & set(at):        # (closer: when it is there; a blur: when it is on)
            t = max(at[i] for i in ids if i in at)
            if t < b['end'] - 0.1:
                b['still_t'] = round(t, 3)
    return beats


def on_screen(timeline, f):
    """(words, ids) of the view at timeline frame f for the critic, None in every other video."""
    tog = alongside.on(timeline)
    if not tog or not tog.get('views'):
        return None
    c = view_at(timeline, f)
    if not c:
        return [], []
    z = next((z for z in tog.get('closer') or [] if z['f0'] <= f < z['f1']), None)
    p = [x for x in tog.get('private') or [] if x['f0'] <= f < x['f1']]
    return ([words_for(timeline, c).replace('your', 'his').replace('you ', 'he ') + (f", closer {1 / z['w']:.0%} ({z['id']})" if z else '')]
            + [f"{x['id']} {'blurred' if x['blurred'] else 'visible, he said so'}" for x in p], [c['id'], *([z['id']] if z else []), *[x['id'] for x in p]])


def _running_line(timeline):
    """For the helpers: where one of the two was not recorded, so nobody calls it a mistake."""
    got = running(timeline)
    return ['WHAT WAS RECORDED WHEN: ' + got.replace('your', 'his') + '. Where one was not recorded the other one is seen: that is right. Where '
            'his camera was off there is no face to read.'] if got else []


def reader_lines(timeline):
    tog = alongside.on(timeline)
    if not tog:
        return []
    n = tog['names']
    if tog['kind'] == 'tutorial':
        return ['TWO RECORDINGS AT ONCE: a tutorial. The pictures here are his camera; his screen recording runs beside it and code chooses '
                'which is seen. Your marks help it: his face is shown full screen on setup, punchline, sarcasm, sincere, intro, shows and cta '
                'lines (mark a real opinion as sincere), his screen on the rest. Don\'t ask for a clip where he explains something on his screen.',
                *_running_line(timeline)]
    return [f'TWO RECORDINGS AT ONCE: a talk between {n[0]} and {n[1]}. The pictures here are the first camera ({n[0]}); code shows whoever '
            'talks. The words of both are in the lines. Mark jokes, strong lines and sincere moments as always.', *_running_line(timeline)]


def broll_lines(timeline):
    tog = alongside.on(timeline)
    if not tog:
        return []
    if tog['kind'] == 'tutorial':
        return ['TWO RECORDINGS AT ONCE: his screen recording is the picture for everything he does on it. A clip only over the parts where '
                'his face is full screen, never while he works on his screen: ' + _when(timeline, 'first') + '.']
    return ['TWO RECORDINGS AT ONCE: a talk between two people. Few clips: only for something named that the viewer must see, never over a '
            'laugh or an answer that matters.']


def polish_lines(timeline):
    tog = alongside.on(timeline)
    if not tog:
        return []
    return ['TWO RECORDINGS AT ONCE: code chooses the view and goes closer on his screen. Punch-ins only where the first recording is full '
            'screen: ' + _when(timeline, 'first') + ('. Pop-ups beside his screen: short, and only what the screen does not say itself.'
                                                     if tog['kind'] == 'tutorial' else f". A name for each person the first time they are seen: {', '.join(tog['names'])}.")]


def changes(timeline):
    """The clean seconds where something new is seen (polish.change_times): the views, the screen closer; his screen moves by itself."""
    tog, fps, out = alongside.on(timeline), float(rate(timeline['fps'])), []
    for c in (tog or {}).get('views') or []:
        out.append(c['f0'] / fps)
        if tog['kind'] == 'tutorial' and c['view'] != 'first':
            out += list(np.arange(c['f0'] / fps, c['f1'] / fps, 5.0))
    return out + [z['f0'] / fps for z in (tog or {}).get('closer') or []]


def _when(timeline, view):
    fps = float(rate(timeline['fps']))
    got = [f"{fmt_ts(c['f0'] / fps)}-{fmt_ts(c['f1'] / fps)}" for c in alongside.on(timeline).get('views') or [] if c['view'] == view]
    return ', '.join(got[:40]) + (' ...' if len(got) > 40 else '') or 'nowhere'


def critic_lines(timeline):
    tog = alongside.on(timeline)
    if not tog or not tog.get('views'):
        return []
    if tog['kind'] == 'tutorial':
        L = ['TWO RECORDINGS AT ONCE: a tutorial: his camera and his screen. Right: his screen while he works or points at it, he small in a corner '
             'that hides nothing, the picture closer where he works; his face full screen for the opening, opinions, jokes and the goodbye. '
             'Look for wrong_view (he explains something on the screen and it is not shown, or his screen stands still for long while '
             'he only talks), covers_work (he in the corner, a pop-up or a graphic hides what he points at) and private_seen (an e-mail '
             'address, a key, a phone number or a message that can be read: always a must).']
    else:
        L = [f"TWO RECORDINGS AT ONCE: a talk between {tog['names'][0]} and {tog['names'][1]}. Right: whoever talks is seen, both side by side when both talk "
             'or laugh, now and then the one who listens. Look for wrong_view (someone talks for long and the other one is shown).']
    L += _running_line(timeline)
    left = [p for p in tog.get('private') or [] if not p['blurred']]
    if left:
        L.append('HE SAID THESE MAY BE READ: ' + ', '.join(p['id'] for p in left))
    return L


# ---------------------------------------------------------------- the command

def view_named(word, timeline):
    """'me', "guest", a person's name ... -> the view."""
    w = ' '.join(str(word).lower().replace('_', ' ').split()).strip(' ."\'')
    w = w.removeprefix('show ').removeprefix('the ').removeprefix('only the ')
    names = [n.lower() for n in timeline['together']['names']]
    got = WORDS.get(w) or WORDS.get(w.replace(' ', '-')) or ('first' if w == names[0] else 'second' if w == names[1] else None)
    if not got:
        die(f'"{word}": say me, screen, only-screen, guest, both, whole or auto' + (f', or {names[0]} / {names[1]}' if
                                                                                      timeline['together']['kind'] == 'podcast' else ''))
    return got


def tell(pdir, timeline, view, a, b):
    """Keeps "this view from clean second a to b" by the moments of the first recording."""
    fps = float(rate(timeline['fps']))
    fa, fb = int(round(a * fps)), min(int(round(b * fps)), int(timeline['frames']))
    if fb - fa < 1:
        die('that is no stretch of the video')
    got, spots = answers(pdir), []
    for it in timeline['tracks']['V1']:
        x, y = max(fa, it['rec_f']), min(fb, it['rec_f'] + it['len_f'])
        if y > x:
            s = raw_in(timeline, it) + (x - it['rec_f']) / fps
            spots.append((s, s + (y - x) / fps))
    rows = got.get('show') or []
    for s0, s1 in spots:                                # what he said before about this moment is gone
        new = []
        for r in rows:
            if (r['view'] == 'whole') != (view == 'whole') and view != 'auto' or r['b'] <= s0 + 0.02 or r['a'] >= s1 - 0.02:
                new.append(r)
                continue
            new += [{**r, 'b': s0}] if r['a'] < s0 - 0.02 else []
            new += [{**r, 'a': s1}] if r['b'] > s1 + 0.02 else []
        rows = new
    if view != 'auto':
        rows += [{'a': round(s0, 3), 'b': round(s1, 3), 'view': view} for s0, s1 in spots]
    keep(pdir, {**got, 'show': sorted(rows, key=lambda r: r['a'])})


def beat_span(pdir, timeline, n):
    """(from, to) in clean seconds of beat n of the storyboard he looks at (the newest one)."""
    d = Path(pdir) / 'storyboard'
    files = [f for f in (d / 'beats.json', d / 'first.json') if f.is_file()]
    if not files:
        die(f'no storyboard yet: python run.py storyboard {Path(pdir).name}, or use --show "1:20-1:40=me"')
    bs = (load_json(max(files, key=lambda f: f.stat().st_mtime), {}) or {}).get('beats') or []
    b = next((b for b in bs if b['n'] == int(n)), None) or die(f'there is no beat {n} (1 to {len(bs)})')
    return float(b['t']), max(float(b['end']), min(float(b['t']) + LEAST_S, float(timeline['duration'])))


def _span(text, timeline):
    """"1:20-1:40" or "1:20" (until the view changes) -> clean seconds."""
    from .edits import parse_time
    a, sep, b = text.strip().partition('-')
    a = parse_time(a.strip())
    if sep:
        return a, parse_time(b.strip())
    fps = float(rate(timeline['fps']))
    c = view_at(timeline, int(a * fps)) or die(f'{text} is after the end of the video')
    return a, max(c['f1'] / fps, a + LEAST_S)


def show(pdir, timeline):
    tog, fps = alongside.on(timeline), float(rate(timeline['fps']))
    if not tog.get('views'):
        print('-> no views: the second recording has nothing for this edit')
        return
    total = float(timeline['duration'])
    print(f"-> {Path(pdir).name}: {fmt_ts(total)}, {len(tog['views'])} views")
    for c in tog['views']:
        print(f"   {c['id']:<4} {fmt_ts(c['f0'] / fps)}-{fmt_ts(c['f1'] / fps)}  {words_for(timeline, c)}" + (f"  ({c['why']})" if c.get('why') else ''))
    if running(timeline):
        print('   recorded: ' + running(timeline))
    share = {}
    for c in tog['views']:
        share[c['view']] = share.get(c['view'], 0) + (c['f1'] - c['f0']) / fps / total
    print('   ' + ', '.join(f"{words_for(timeline, {'view': v})} {s:.0%}" for v, s in sorted(share.items(), key=lambda x: -x[1])))
    for z in tog.get('closer') or []:
        print(f"   {z['id']:<4} {fmt_ts(z['f0'] / fps)}-{fmt_ts(z['f1'] / fps)}  the screen closer, {1 / z['w']:.0%}")
    for p in tog.get('private') or []:
        print(f"   {p['id']:<4} {fmt_ts(p['f0'] / fps)}-{fmt_ts(p['f1'] / fps)}  {screenlook.KINDS.get(p['kind'])}"
              + (f" ({p['text']})" if p['text'] else '') + (f': BLURRED (views {Path(pdir).name} --leave {p["id"]} to show it)' if p['blurred'] else ': left visible'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--beat', nargs=2, action='append', metavar=('N', 'VIEW'))
    ap.add_argument('--show', action='append', metavar='"1:20-1:40=me"')
    ap.add_argument('--corner')
    ap.add_argument('--size', type=float)
    ap.add_argument('--leave', action='append', metavar='E2')
    ap.add_argument('--blur', action='append', metavar='E2', help='blur it again after --leave')
    ap.add_argument('--hide', action='append', metavar='"1:20-1:30=x,y,w,h"')
    ap.add_argument('--talks', metavar='"0:12=Ram"')
    ap.add_argument('--auto', action='store_true')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    timeline = load_json(pdir / 'timeline.json') or die(f'no timeline.json: python run.py cut {pdir.name} first')
    if not alongside.on(timeline):
        die(f'{pdir.name} has one recording. Two at once: python run.py pair "<camera>" "<screen or second camera>"')
    if a.auto:
        (pdir / 'views.json').unlink(missing_ok=True)
    for n, word in a.beat or []:
        tell(pdir, timeline, view_named(word, timeline), *beat_span(pdir, timeline, n))
    for x in a.show or []:
        when, sep, word = x.rpartition('=')
        if not sep:
            die(f'--show "{x}": write it as "1:20-1:40=me"')
        tell(pdir, timeline, view_named(word, timeline), *_span(when, timeline))
    got = answers(pdir)
    if a.corner:
        name = ' '.join(a.corner.lower().replace('-', ' ').split())
        name = name if name in sidebyside.CORNERS else ' '.join(reversed(name.split()))
        if name not in sidebyside.CORNERS and a.corner.lower() != 'auto':
            die('--corner: ' + ', '.join(sidebyside.CORNERS) + ' or auto')
        got['corner'] = None if a.corner.lower() == 'auto' else name
    if a.size:
        got['size'] = a.size
    if a.talks:
        from .edits import parse_time
        when, sep, word = a.talks.rpartition('=')
        who = view_named(word, timeline) if sep else None
        if who not in ('first', 'second') or timeline['together']['kind'] != 'podcast':
            die(f'--talks "{a.talks}": in a podcast, a moment of the edit and who talks there: "0:12={timeline["together"]["names"][0]}"')
        got['talks'] = {'at': round(raw_at(timeline, int(parse_time(when.strip()) * float(rate(timeline['fps'])))), 3), 'who': 1 if who == 'first' else 2}
    known = {x['id'] for x in private(pdir, got)}
    for x in [*(a.leave or []), *(a.blur or [])]:
        if x.upper() not in known:
            die(f'{x}: not one of the places found on your screen ({", ".join(sorted(known)) or "none"})')
    got['leave'] = sorted((set(got.get('leave') or []) | {x.upper() for x in a.leave or []}) - {x.upper() for x in a.blur or []})
    for x in a.hide or []:
        when, _, box = x.rpartition('=')
        try:
            x0, y0, w, h = (float(v) for v in box.split(','))
        except ValueError:
            die(f'--hide "{x}": write it as "1:20-1:30=0.6,0.1,0.3,0.1": the times, then the place: from the left, from the top, how wide, '
                'how high, as shares of your screen')
        s0, s1 = _span(when, timeline)
        fps = float(rate(timeline['fps']))
        for p, q, _ in spans(timeline['tracks']['O1'], int(s0 * fps), int(np.ceil(s1 * fps)), fps):
            got.setdefault('hide', []).append({'a': round(p, 3), 'b': round(q, 3), 'box': [x0, y0, min(1.0, x0 + w), min(1.0, y0 + h)]})
    changed = any((a.auto, a.beat, a.show, a.corner, a.size, a.leave, a.blur, a.hide, a.talks))
    if changed:
        keep(pdir, got)
    alongside.lay(pdir, load_json(pdir / 'project.json'), timeline, quiet=False)
    save_json(pdir / 'timeline.json', timeline)
    show(pdir, timeline)
    if changed:
        print(f'next: python run.py storyboard {pdir.name}   (the stills again), then export')


if __name__ == '__main__':
    main()
