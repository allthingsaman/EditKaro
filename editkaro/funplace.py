"""What a joke of a gaming video breaks by standing where it does (1 Jan 2027, seen while two stream videos were made).

EK-055 (2 Jan 2027): a written line never lies on his large face. Code kept it away already, and it still happened twice in one video, for two reasons: a stop shows the picture
just BEFORE its second (his face was large there, and "not any more" a frame later), and a long line is wider than its design's usual size. So the picture that really stands counts
(`shown`), and the line is measured after it is drawn (`off_face`): on his face, it goes to the next usual place of its design that is free, else to any free one. `"where"` always wins.
Settings "joke_off_face": "new" (the default), true, or false: as before.

The rest only names, `polish --check` says it, nothing is moved:

A stop while his face is still on its way to large: the movement freezes halfway (`on_the_way`).

Looked at and left out, because code can't tell (the numbers: docs/research.md, 1 Jan 2027): a stop just before a crash (the game is loud and moves all the time), and a large face on which
nothing is felt (half of the good ones measure like that too). The critic looks at the pictures.
"""
from pathlib import Path

from . import facemoves as fm
from .common import fmt_ts, for_new, rate, settings

LANDS_S = 0.25           # his face is there, and stays this long before anything may stand still
EDGE_S = 0.1             # a stop this near to the view's first picture begins with it: nothing has moved yet
FLAT = 0.25              # a line this flat also has the upper edge of the picture ("top-high"): twice it was put there by hand
ON_IT = 0.04             # this share of a written line on his large face: it lies on it
LARGE = 1.1              # from here on his face is larger than it always is


def on(pdir):
    return for_new(pdir, 'joke_off_face', settings())


def shown(j, fps):
    """(from, how long): the clean seconds of the picture a written joke stands on: a stop holds the one just before it (fun.stop_clip)."""
    return (max(0.0, j['t'] - 1.5 / float(fps)), 0.0) if j['stop'] else (j['t'], j['s'])


def _scale(v, whole, f, timeline, look):
    """How much closer the picture is at the frame f of a moved view."""
    from . import gameviews
    n = int(v['len_f'])
    cut = gameviews.until(timeline, int(v['rec_f']), n, look)[1]
    return float(fm.scales(v['move'], n, rate(timeline['fps']), whole, arrive=n // 2, cut_after=cut, look=look)[min(max(0, f - int(v['rec_f'])), n - 1)])


def _cam_at(cam, W, H, s, whole):
    """facemoves.cam_at while the picture is still on its way to the scale `whole`. (Here and not there: a changed letter in that file draws the face views of every
    finished video anew.)"""
    fx, fy = fm.target(cam, W, H, whole)
    x, y = fx * (1 - 1 / s), fy * (1 - 1 / s)
    return (cam['x'] - x) * s / W, (cam['y'] - y) * s / H, (cam['x'] + cam['w'] - x) * s / W, (cam['y'] + cam['h'] - y) * s / H


def large_face(timeline, t, s, look=None):
    """Where his face is large between the clean seconds t and t + s: a box in shares of the picture, None when it isn't. s = 0: in the one picture of t, as large as it is there
    (at the end of a glide it is small again)."""
    from . import gameviews
    cam, W, H, fps = (timeline.get('gaming') or {}).get('webcam'), timeline['width'], timeline['height'], float(rate(timeline['fps']))
    if not cam:
        return None
    a, boxes = int(round(t * fps)), []                       # (the very picture fun.picture_at takes)
    for v in gameviews.face_views(timeline):
        if v['rec_f'] < max(a + 1, (t + s) * fps) and a < v['rec_f'] + v['len_f']:
            if v.get('move'):
                whole = v.get('large') or fm.scale_of(cam, W, H, gameviews.share_of(), v['move'])
                now = whole if s else _scale(v, whole, a, timeline, look)
                if now >= LARGE:
                    boxes.append(_cam_at(cam, W, H, now, whole))
            else:                                            # (the big one in the middle)
                w, h = (x / n for x, n in zip(gameviews.face_size(cam, W, H), (W, H)))
                boxes.append((0.5 - w / 2, 0.5 - h / 2, 0.5 + w / 2, 0.5 + h / 2))
    return tuple(pick(x[k] for x in boxes) for k, pick in enumerate((min, min, max, max))) if boxes else None


def to_keep(timeline, j, face, story):
    """What must stay seen where a written joke stands: fun.avoid_at, with his webcam as large as it is in that picture."""
    from . import fun
    t, s = shown(j, rate(timeline['fps']))
    cam, W, H = (timeline.get('gaming') or {}).get('webcam'), timeline['width'], timeline['height']
    rest = [x for x in fun.avoid_at(timeline, t, s, story) if x[0] == fun.STORY_BAND]
    return ([(face or (cam['x'] / W, cam['y'] / H, (cam['x'] + cam['w']) / W, (cam['y'] + cam['h']) / H), 3.0)] if cam else []) + rest


def letters(drawn, W, H):
    """The box of what is really written of a drawn joke, in shares: its solid points, without the glow and the shadow around them."""
    import cv2
    import numpy as np
    x, y, w, h = drawn['region']
    try:
        pic = cv2.imdecode(np.frombuffer((Path(drawn['folder']) / f"s_{drawn['at'][int(0.7 * len(drawn['at']))]:05d}.png").read_bytes(), np.uint8), cv2.IMREAD_UNCHANGED)
        solid = pic[..., 3] >= 200
        ys, xs = np.flatnonzero(solid.any(axis=1)), np.flatnonzero(solid.any(axis=0))
        x, y, w, h = x + int(xs[0]), y + int(ys[0]), int(xs[-1] - xs[0]) + 1, int(ys[-1] - ys[0]) + 1
    except (OSError, ValueError, TypeError, IndexError, cv2.error):      # (a picture that can't be read: the whole drawn piece)
        pass
    return x / W, y / H, (x + w) / W, (y + h) / H


def share_on(box, face):
    """How much of a box lies on his face (0 to 1)."""
    both = max(0.0, min(box[2], face[2]) - max(box[0], face[0])) * max(0.0, min(box[3], face[3]) - max(box[1], face[1]))
    return both / max(1e-9, (box[2] - box[0]) * (box[3] - box[1]))


def off_face(box, face, avoid, usual, places):
    """Where a written line goes that lies on his large face: the name of the place, None = it stands well, '' = nowhere is free. box: what is really written; usual: its
    design's places; places: {name: (cx, cy)}, the order of today; avoid: what else must stay seen, [(box, how bad)]. Never the middle of the picture."""
    if not face or share_on(box, face) <= ON_IT:
        return None
    w, h = box[2] - box[0], box[3] - box[1]

    def at(name):
        cx, cy = places[name]
        cx, cy = min(max(cx, w / 2 + 0.02), 1 - w / 2 - 0.02), min(max(cy, h / 2 + 0.03), 1 - h / 2 - 0.03)
        return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    here = sum(m * share_on(box, x) for x, m in avoid if x != face)
    free = [n for n in dict.fromkeys((*(usual or ()), *(('top-high',) if h <= FLAT else ()), *places)) if n in places and n != 'center' and share_on(at(n), face) <= ON_IT]
    return next((n for n in free if sum(m * share_on(at(n), x) for x, m in avoid if x != face) <= here + 0.02), free[0] if free else '')


def arrives(view, look=None):
    """Seconds from the first picture of a large face until it is there."""
    how = view.get('move')
    if how == 'creep':
        return max(0.0, float(view['t']) - view['a'])
    return 0.0 if how == 'jump' else float((look or {}).get('glide_s', fm.IN_S))


def on_the_way(jobs, views, place, look=None):
    """The stops that fall into the first moment of a large face. place(t) -> where the video may stop at t or after it."""
    out = []
    for j in (x for x in jobs if x.get('stop')):
        v = next((v for v in views if EDGE_S < j['t'] - v['a'] < min(arrives(v, look) + LANDS_S, v['b'] - v['a'] - 0.1)), None)
        if v is None:
            continue
        q = place(v['b'])
        out.append(f"{j['id']}: the video stops at {fmt_ts(j['t'])}, {j['t'] - v['a']:.1f} s after his face began to get large there ({v['id']}): the movement freezes halfway. "
                   + (f"Better when it is over: {fmt_ts(q)} (\"after\" {q - j['t']:.1f} more), " if q is not None else 'Better when it is over, ') + f"or just before {fmt_ts(v['a'])}")
    return out


def notes(pdir, plan, timeline, jobs, place):
    """The lines for `polish --check` (fun._check has the jobs; plan's "faces" know their words by then)."""
    from . import gameviews
    if not jobs or not (timeline.get('gaming') or {}).get('webcam'):
        return []
    return on_the_way(jobs, gameviews.chosen(pdir, timeline, plan), place, gameviews.look_of(pdir)) if any(j['stop'] for j in jobs) else []
