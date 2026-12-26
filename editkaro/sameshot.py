"""EK-024: is this the same shot, in another upload? A clearer copy counts as the same moment only when its pictures say so.

    python run.py library --clearer [--dry]        the whole library: which moments of unofficial or low-quality videos an
                                                    official video of the library shows too (no internet)
    python run.py library --clearer --undo          forget those links
    python run.py library --not-same <source>       this one is not the same: its clip counts again

How: every video of the library has fingerprints of its frames already (moments.fingerprint: SigLIP 2, three in each shot and
one a second in long ones). A moment's frames are laid over the other video's at every shift that could fit; the same shot
agrees nearly whole, frame after frame, at one shift. Nothing is downloaded and no model runs: it is arithmetic on numbers
that are there.

The limits were measured on the owner's library (25 Dec 2026: 1,500 unofficial moments against 187 official videos; from a
mean of 0.97 on, all 70 pairs whose film was known were of one film; from 0.965 two were not). The other copy must also be free
of title cards and fades there: a trailer cuts them in between. When it is not sure, it is not the same.
"""
import datetime
import json

import numpy as np

SAME = 0.97              # the mean likeness of a moment's frames with the other video's, at one shift
CLOSE = 0.95             # ... and this many of them ...
SHARE = 0.8              # ... (this share) at least this close: all of 3 or 4 frames, all but one of 5
LEAST = 3                # a moment with fewer good frames can't be told
NEAR_S = 0.6             # two frames this close in time (after the shift) are compared
TEXT = 0.12              # a frame with this much writing on it is a title card, a dark one a fade: not compared
HOW = 'same pictures'    # better_copies.how
KEPT = 300               # videos whose numbers stay in memory
_prints = {}


def _load(aid, rec):
    """(the model's name, the frames' seconds, their fingerprints, the seconds of its title cards and fades) of a library
    source, or None."""
    from . import library
    from .common import load_json
    d = library.frames_folder(rec or {})
    if d is None or not (d / 'frames.npy').exists() or not (d / 'frames.json').exists():
        return None
    stamp = (d / 'frames.npy').stat().st_mtime_ns
    if (aid, stamp) in _prints:
        return _prints[(aid, stamp)]
    try:
        meta, p = load_json(d / 'frames.json') or {}, np.load(d / 'frames.npy').astype(np.float32)
        rows = meta['frames']
        ok = np.array([not r['dark'] and r['text'] < TEXT for r in rows], bool)
        if len(rows) != len(p) or not ok.any():
            return None
        p = p[ok] / (np.linalg.norm(p[ok], axis=1, keepdims=True) + 1e-9)
        t = np.array([r['t'] for r in rows], np.float32)
        got = (meta.get('model'), t[ok], p, t[~ok])
    except (ValueError, KeyError, OSError, TypeError):
        return None
    if len(_prints) > KEPT:
        _prints.clear()
    _prints[(aid, stamp)] = got
    return got


def compare(mine, other, a, b):
    """The stretch a-b of one video in another one: {'at': its start there, 'like': the mean likeness, 'frames'} or None.
    mine, other: _load(); two models' numbers can't be compared."""
    if not mine or not other or mine[0] != other[0]:
        return None
    (_, t, p, _), (_, to, po, cards) = mine, other
    here = (t >= a - 0.05) & (t <= b + 0.05)
    if here.sum() < LEAST or len(to) < LEAST:
        return None
    t, sims = t[here], p[here] @ po.T
    if (sims.max(axis=1) >= CLOSE).mean() < SHARE:
        return None
    best = None
    for shift in {round(float(x), 1) for x in to[sims.argmax(axis=1)] - t}:
        near = np.abs((t[:, None] + shift) - to[None, :]) <= NEAR_S
        s = np.where(near, sims, -1.0).max(axis=1)
        found = s[s > -1.0]
        if len(found) < LEAST or (s >= CLOSE).mean() < SHARE or ((cards > a + shift - 0.05) & (cards < b + shift - 0.05)).any():
            continue
        got = (float(found.mean()), len(found), shift)
        best = max(best or got, got)
    if best is None or best[0] < SAME:
        return None
    return {'at': round(max(0.0, float(a) + best[2]), 2), 'like': round(best[0], 3), 'frames': best[1]}


def _related(tree, a, b):
    """The two sources may be of one title: the same title or franchise, or nobody knows of one of them."""
    x, y = (tree.branch(a), tree.branch(b)) if tree else (None, None)
    if not x or not y:
        return True
    return bool(x[0] & y[0] or x[1] & y[1]) if (x[0] or x[1]) and (y[0] or y[1]) else True


def look(aids=None):
    """The official videos (aids; None: all of the library's) that show a moment the library has only from an unofficial or
    a low-quality video -> [{'low', 'a', 'b', 'words', 'better', 'at', 'like', 'frames'}], the best official one for each
    moment. Reads only. A few new videos: a second or two; the whole library: a minute."""
    from . import library, librarytree, lowquality
    with library.connect() as con:
        recs = {aid: (json.loads(data or '{}'), low) for aid, data, low in con.execute('SELECT id, data, low FROM sources')}
        rows = con.execute("SELECT source, start_s, end_s, who, what, mood, shot FROM moments WHERE latest = 1 "
                           "AND COALESCE(bad, '') = ''").fetchall()
        no = {(low, round(a, 2)) for low, a in con.execute("SELECT low, start_s FROM better_copies WHERE how = 'you'")}
        tree = librarytree.Tree(con) if librarytree.on() else None
    steps = {aid: lowquality.step(aid, rec, low) for aid, (rec, low) in recs.items()}
    official = [a for a in (recs if aids is None else aids) if steps.get(a) == lowquality.OFFICIAL]
    there, out, theirs = {}, {}, {}
    for new in official:
        got = _load(new, recs[new][0])
        if got:
            there.setdefault(got[0], []).append((new, got))
    walls = {m: np.concatenate([got[2] for _, got in xs]) for m, xs in there.items()}       # all the official frames at once
    for r in rows:
        if steps.get(r[0], lowquality.OFFICIAL) < lowquality.OFFICIAL and (r[0], round(r[1], 2)) not in no:
            theirs.setdefault(r[0], []).append(r)
    for src, moments in theirs.items() if there else ():
        mine = _load(src, recs[src][0])
        if not mine or mine[0] not in walls:
            continue
        close, k = mine[2] @ walls[mine[0]].T >= CLOSE, 0
        for new, got in there[mine[0]]:
            n = len(got[1])
            hits, k = close[:, k:k + n].any(axis=1), k + n
            if hits.sum() < LEAST - 1 or not _related(tree, src, new) or not lowquality.not_smaller(
                    recs[new][0].get('height'), recs[src][0].get('height')):
                continue
            for _src, a, b, who, what, mood, shot in moments:
                same, key = compare(mine, got, a, b), (src, round(a, 2))
                if same and (key not in out or same['like'] > out[key]['like']):
                    out[key] = {'low': src, 'a': round(a, 2), 'b': round(b, 2), 'better': new, 'step': steps[src], **same,
                                'words': {'who': who, 'what': what, 'mood': mood, 'shot': shot}}
    return sorted(out.values(), key=lambda x: (x['step'], x['low'], x['a']))


def link(pairs, project=''):
    """The pairs kept (better_copies: the clearer one comes instead from now on). An official video nobody has mapped yet gets
    the moment's words at its own seconds, so it is found; a real map takes their place. -> how many are new."""
    from . import library
    n, today, borrowed = 0, datetime.date.today().isoformat(), {}
    with library.connect(write=True) as con:
        for p in pairs:
            end = round(p['at'] + p['b'] - p['a'], 2)
            old = con.execute('SELECT better FROM better_copies WHERE low = ? AND start_s = ? AND how = ?',
                              (p['low'], p['a'], HOW)).fetchall()
            if old != [(p['better'],)]:
                con.execute('DELETE FROM better_copies WHERE low = ? AND start_s = ? AND how = ?', (p['low'], p['a'], HOW))
                con.execute('INSERT OR REPLACE INTO better_copies (low, start_s, better, better_in, better_out, scene, project, '
                            'item, date, how) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?)',
                            (p['low'], p['a'], p['better'], p['at'], end, project or '', '*', today, HOW))
                n += 1
            own = con.execute('SELECT made_by FROM moments WHERE source = ? AND latest = 1 LIMIT 1', (p['better'],)).fetchone()
            if own is None or str(own[0]).startswith(HOW):
                borrowed.setdefault(p['better'], []).append((p, end))
        for aid, ps in borrowed.items():
            have = [r[0] for r in con.execute('SELECT start_s FROM moments WHERE source = ? AND latest = 1', (aid,))]
            for p, end in ps:
                if any(abs(p['at'] - a) < 1.0 for a in have):
                    continue
                have.append(p['at'])
                w = p['words']
                con.execute('INSERT INTO moments (source, start_s, end_s, who, what, mood, shot, bad, made_by, made) '
                            "VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?)",
                            (aid, p['at'], end, w['who'], w['what'], w['mood'], w['shot'], f"{HOW} as {p['low']}", today))
    return n


def undo(source=None):
    """The links by pictures forgotten (all, or one source's: then never made again) -> how many moments."""
    from . import library
    with library.connect(write=True) as con:
        if source:
            rows = con.execute('SELECT DISTINCT start_s FROM better_copies WHERE low = ?', (source,)).fetchall()
            con.execute("UPDATE better_copies SET how = 'you', scene = 0 WHERE low = ?", (source,))
            con.execute('UPDATE moments SET latest = 0 WHERE made_by = ?', (f'{HOW} as {source}',))
            return len(rows)
        n = con.execute('DELETE FROM better_copies WHERE how = ?', (HOW,)).rowcount
        con.execute('DELETE FROM moments WHERE made_by LIKE ?', (f'{HOW} as %',))
        return n


def borrowed(m):
    """This map only has words lent by the same pictures elsewhere: the video still waits for its own map."""
    return bool(m) and str(m.get('by') or '').startswith(HOW)


def command(dry=False, back=False):
    """`library --clearer [--dry | --undo]`."""
    from . import library
    from .common import fmt_ts
    if back:
        print(f'-> {undo()} link(s) by pictures forgotten: every clip counts as it did before')
        return
    pairs = look()
    with library.connect() as con:
        titles = dict(con.execute('SELECT id, title FROM sources'))
    print(f'-> {len(pairs)} moment(s) of unofficial or low-quality videos are in an official video of your library too'
          + (' (nothing written)' if dry else ''))
    by = {}
    for p in pairs:
        by.setdefault((p['low'], p['better']), []).append(p)
    for (low, better), ps in sorted(by.items(), key=lambda kv: -len(kv[1])):
        p = ps[0]
        print(f'   {low} "{str(titles.get(low) or "")[:50]}": {len(ps)} moment(s), clearer in {better} '
              f'"{str(titles.get(better) or "")[:50]}" (for example {fmt_ts(p["a"])} is {fmt_ts(p["at"])} there)')
    if not dry:
        n = link(pairs)
        print(f'-> {n} new link(s): the official one is offered first now; the old clips stay, and come back when it goes. '
              'Take it back: python run.py library --clearer --undo (one of them: --not-same <source>)')
