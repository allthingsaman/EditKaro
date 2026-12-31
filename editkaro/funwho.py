"""1 January 2027: the same person in three memes of one video. `polish --check` names it once, nothing is changed: three clips of one man in six minutes are a running joke when they are meant so, and look like a small
library when they are not.

Who is in a clip: the name its description begins with ("Comedian Ravi Das stands ..."), or his face: the main face of each clip as a fingerprint (the two small models EditKaro uses for the player's own face; never
downloaded for this). Two clips are the same person when the same name is said, or when the faces are very much alike; a third one joins such a pair when its face is alike. Measured on the 379 clips of the library: from a
likeness of 0.6 on it is nearly always the same person, 0.45 to 0.6 is him with a hat, or somebody who looks like him; so a likeness alone counts from 0.6 on, and a lower one only for a clip that joins two others.
"""
import re
from pathlib import Path

import numpy as np

from .common import fmt_ts, load_json, save_json

MANY = 3                       # so many different clips of one person are named
SURE, MORE = 0.6, 0.5          # two faces are one person by themselves; another one joins them (the mean of its likenesses)
NEAR, HARDLY = 0.45, 0.25      # one joins two clips that say the same name: like one of them, and not far from the other (the mean)
LOOKS = 10                     # pictures of a clip that are looked at
SEEN, BIG = 0.3, 0.14          # his face is in so much of the clip, and so high in the picture
V = 1
NAME = re.compile(r"^(?:(?:The|An?|Indian|Pakistani|American|Bollywood|Famous|Young|Old|Politician|Actor|Actress|Comedian|Comic|Cricketer|Singer|Host|Journalist|Anchor|YouTuber|Streamer|Coach|PM|President|Minister|Captain) )*"
                  r"((?:[A-Z][\w.'-]+ ){1,3})(?=[a-z])")


def name_of(row):
    """The person a clip's description begins with, or ''."""
    m = NAME.match(str(row.get('what') or ''))
    got = m.group(1).split() if m else []
    return ' '.join(got) if len(got) >= 2 else ''


def faces_of(row):
    """[fingerprint] of the one or two people a clip is about (the ones who are large in it for a while)."""
    from . import gameviews, vision
    a = float(row.get('in') or 0.0)
    long = max(0.3, float(row.get('out') or a + float(row.get('s') or 3.0)) - a)
    w0, h0 = row.get('w') or 640, row.get('h') or 360
    w = 640 if w0 >= h0 else 360
    prints, seen, n = [], [], 0
    for _, img in gameviews._frames(row['path'], a, long, min(4.0, LOOKS / long), w, int(round(w * h0 / w0 / 2)) * 2):
        n += 1
        for f in vision.faces(img, 0.10)[:3]:
            p = vision.fingerprint(img, f)
            if p is not None:
                prints.append(p)
                seen.append((n, f[2]))
    out, groups = [], vision.groups(prints)
    for g in set(groups):
        own = [k for k, x in enumerate(groups) if x == g]
        share, high = len({seen[k][0] for k in own}) / n, float(np.mean([seen[k][1] for k in own]))
        if share >= SEEN and high >= BIG:
            m = np.mean([prints[k] for k in own], axis=0)
            out.append((share * high, m / np.linalg.norm(m)))
    return [m for _, m in sorted(out, key=lambda x: -x[0])[:2]]


def known_faces(pdir, rows):
    """{id: [fingerprint]} of these clips, each looked at once (polish/fun-faces.json). {} without the two models."""
    from . import vision
    if not (vision.here('yunet') and vision.here('sface')):
        return {}
    path = Path(pdir) / 'polish' / 'fun-faces.json'
    old, out, new = load_json(path, {}) or {}, {}, False
    for r in rows:
        key = f"{V} {r.get('path')} {r.get('in')} {r.get('out')} {r.get('s')}"
        if (old.get(r['id']) or {}).get('key') != key:
            try:
                got = faces_of(r)
            except Exception:                    # (a clip that can't be read: nobody is known in it)
                got = []
            old[r['id']], new = {'key': key, 'faces': [[round(float(x), 4) for x in p] for p in got]}, True
        out[r['id']] = [np.array(p) for p in old[r['id']]['faces']]
    if new:
        save_json(path, {i: v for i, v in old.items() if i in out})
    return out


def people(rows, faces):
    """[(name or '', [clip ids])]: who is in more than one of these clips. rows: different clips. It is people that are compared, not clips: two men may stand in one of them."""
    names = {r['id']: name_of(r) for r in rows}
    who = [(i, p) for i in names for p in (faces.get(i) or [None])]           # (somebody in a clip: the clip, his face; the first one of a clip is the one its description names)
    called = [names[i] if k == 0 or who[k - 1][0] != i else '' for k, (i, _) in enumerate(who)]
    groups = [[k for k in range(len(who)) if called[k] == n] for n in dict.fromkeys(filter(None, called))]
    groups += [[k] for k in range(len(who)) if not called[k]]
    name = lambda g: next((called[k] for k in g if called[k]), '')                                      # noqa: E731

    def one(a, b):
        """How sure two groups are one person (0.0: no)."""
        if name(a) and name(b) or {who[k][0] for k in a} & {who[k][0] for k in b}:                      # (two names; two people of one clip)
            return 0.0
        v = [float(who[x][1] @ who[y][1]) for x in a for y in b if who[x][1] is not None and who[y][1] is not None]
        if not v:
            return 0.0
        sure_name = max(sum(bool(called[k]) for k in g) for g in (a, b)) > 1
        ok = np.mean(v) >= (SURE if len(a) == len(b) == 1 else MORE) or sure_name and max(v) >= NEAR and np.mean(v) >= HARDLY
        return float(np.mean(v)) if ok else 0.0
    while True:
        best = max(((one(a, b), i, j) for i, a in enumerate(groups) for j, b in enumerate(groups[:i])), default=(0.0, 0, 0))
        if not best[0]:
            break
        groups[best[2]] = groups[best[2]] + groups[best[1]]
        del groups[best[1]]
    return [(name(g), [i for i in names if any(who[k][0] == i for k in g)]) for g in groups if len(g) > 1]


def notes(pdir, jobs):
    """The line for `polish --check`: one person in three clips or more, or nothing."""
    memes = [j for j in jobs if j['kind'] == 'meme' and (j.get('row') or {}).get('kind') in ('full', 'clip') and not j.get('running')]
    rows = {j['row']['id']: j['row'] for j in memes}
    if len(rows) < MANY:
        return []
    out = []
    for name, ids in people(list(rows.values()), known_faces(pdir, rows.values())):
        if len(ids) >= MANY:
            at = [f"{j['id']} {fmt_ts(j['t'])}" for j in memes if j['row']['id'] in ids]
            out.append(f"{len(ids)} clips {f'of the same person ({name})' if name else 'that seem to show the same person'}: {', '.join(at)}. Good when it is meant as a running joke; else another clip for one of them")
    return out
