"""What a joke of a gaming video breaks by standing where it does (1 Jan 2027, seen while two stream videos were made). It only names, `polish --check` says it, nothing is moved.

A stop while his face is still on its way to large: the movement freezes halfway (`on_the_way`).

Looked at and left out, because code can't tell (the numbers: docs/research.md, 1 Jan 2027): a stop just before a crash (the game is loud and moves all the time), and a large face on which
nothing is felt (half of the good ones measure like that too). The critic looks at the pictures.
"""
from . import facemoves as fm
from .common import fmt_ts

LANDS_S = 0.25           # his face is there, and stays this long before anything may stand still
EDGE_S = 0.1             # a stop this near to the view's first picture begins with it: nothing has moved yet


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
