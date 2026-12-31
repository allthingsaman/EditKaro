"""1 January 2027: a scene of a stream's video that begins after the thing it is about.

A helper reads a scene by its words, so it begins with the first line: "What happened?" The hit that made him ask lies a few seconds earlier, in a
stretch nobody chose, and a viewer sees a man on the road and never why. Code names such a scene, where the list gets his yes and in `takes` and `cut`:

    ! S7 begins 8 s after something hard in the game (0:42:36 of the stream) that is not in the video, and he asks "kya hua": show it

Both must be there, or nothing is said:

  1. the scene needs a cause: he asks what happened with its first words, or it is a scene about something that went wrong and that is on the screen
     from its first moment on;
  2. in the seconds before it that don't play in the video the game did something hard: the picture jumps, a bang, a crash, a fail screen
     (`opening.signals`, the same numbers the opening is chosen by), harder than nearly all of this stream.

Measured on the 246 scenes of eleven finished videos: it speaks once, where a viewer really asked. One of the two alone is no reason: a game does
something hard before every third scene. It only names: nothing is added, and the seconds are for whoever edits to choose, with the pictures of them in
starts/. The way to show them: "stream" in plan.json (streamclip.py). A line that is answered is not said again: by such a clip, or by cut.json
"starts_ok": [7] (it is fine as it is).
"""
import re
from pathlib import Path

import numpy as np

from .common import fmt_ts, load_json, own_clock

BEFORE_S = 12.0                # so far before a scene the cause is looked for
LEAST_S = 1.5                  # a gap shorter than this hides nothing
EDGE_S = 2.0                   # what lies this near the start is the start itself (a signal looks two seconds ahead)
ASK_S = 1.5                    # he asks at once: later the question may be about what the scene itself shows
AT_ONCE_S = 1.5                # what went wrong is on the screen from the scene's first moment on
HARD_PCT, HARD = 93, 0.3       # harder than this share of the stream, and never less than this
PICS = 12                      # pictures of the seconds before
ASKS = re.compile(r"\b(?:kya+\s+(?:ho|hu)\s*(?:raha+|rahi|rahe|gaya+|gya|gayi|gai)"
                  r"|kya+\s+hu(?:a+|wa)|kya+\s+tha\s+(?:yah|ye|yeh|vah|wo|woh)"
                  r"|kaise\s+(?:hua+|ho\s+(?:gaya+|gya|gayi|gai)|gir\s+(?:gaya+|gya|gayi|gai))"
                  r"|what\s+(?:happened|just\s+happened|the\s+hell|was\s+that|is\s+happening|is\s+going\s+on))\b", re.I)


def asked(words, a):
    """What he asks in the first seconds of a scene that begins at a, or ''."""
    said = ' '.join(re.sub(r'[^\w\s]', '', str(w['w'])) for w in words if a - 0.2 <= w['s'] < a + ASK_S)
    m = ASKS.search(re.sub(r'\s+', ' ', said))
    return m.group(0) if m else ''


def find(sig, words, rows):
    """[{'n', 'a', 'from', 'peak', 'ask'}]: the scenes (in their order, seconds of the stream) that begin after what they are about."""
    from .opening import R
    game, out = np.asarray(sig['game'], float), []
    if not len(game):
        return out
    hard = max(HARD, float(np.percentile(game, HARD_PCT)))
    for r in rows:
        a = float(r['a'])
        lo = max([0.0, a - BEFORE_S, *(float(x['b']) for x in rows if x is not r and x['a'] < a and x['b'] <= a + 1.0)])
        if a - lo < LEAST_S or any(x is not r and x['a'] < a < x['b'] - 1.0 for x in rows):
            continue
        ask = asked(words, a)
        seen = min((x for x, y, *_ in r.get('show') or [] if y > a), default=None)
        if not ask and not (r.get('kind') == 'fail' and seen is not None and seen - a <= AT_ONCE_S):
            continue
        i, j = int(lo * R), int((a - EDGE_S) * R) + 1
        part = game[i:j]
        if len(part) and part.max() >= hard:
            out.append({'n': r['n'], 'a': round(a, 2), 'from': round(lo, 2), 'peak': round((i + int(part.argmax())) / R, 2), 'ask': ask})
    return out


def of_list(pdir, doc):
    """The same for a stream's list: only with what was measured already (nothing is measured for it)."""
    from . import opening
    f, look = Path(pdir) / 'stream' / 'scan.npz', load_json(Path(pdir) / 'stream' / 'looks.json')
    if not f.is_file() or not look:
        return []
    try:
        words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
        with np.load(f, allow_pickle=False) as z:
            sig = opening.signals(opening.of_stream({k: z[k] for k in ('change', 'cam')}, look), words)
    except (OSError, KeyError, ValueError):                 # (measured by an older version, or half written)
        return []
    return find(sig, words, [r for r in doc.get('rows') or [] if r.get('take')])


def line(x, pics=None):
    """One of them, in words."""
    return (f"S{x['n']} begins {x['a'] - x['peak']:.0f} s after something hard in the game (about {own_clock(x['peak'])} of the stream) that is not in the video"
            + (f", and he asks \"{x['ask']}\"" if x['ask'] else ", and what went wrong is on the screen from its first moment on") + ': does a viewer see why? '
            + (f'The seconds before it: {pics}. ' if pics else '')
            + f'To show it: plan.json "stream": [from, to], seconds {x["from"]:.0f} to {x["a"]:.0f} of the stream, over its first line')


def keep(pdir, dst, found):
    """What the video's project remembers of them (project.json "stream": "begins_after"), with a sheet of the seconds before each."""
    from .common import save_json
    if not found:
        return []
    stream, p = load_json(Path(pdir) / 'project.json') or {}, load_json(Path(dst) / 'project.json')
    starts = {s['n']: s['range'][0] for s in p['stream']['scenes']}
    for x in found:
        x['at'] = starts.get(x['n'])
        try:
            x['pics'] = sheet(pdir, stream, x, Path(dst) / 'starts' / f"S{x['n']}.jpg")
        except Exception:                                   # a sheet is a help, never a reason to stop
            x['pics'] = None
    p['stream']['begins_after'] = found
    save_json(Path(dst) / 'project.json', p)
    return [line(x, f"output/{Path(dst).name}/{x['pics']}" if x['pics'] else None) for x in found]


def sheet(pdir, project, x, f):
    """The pictures of the seconds before a scene, each with its second of the stream. -> its name in the project, or None."""
    import cv2
    from .common import imwrite
    from .opening import PIC_W, SHEET, frames_of
    times = np.linspace(x['from'], x['a'] - 0.1, PICS)
    pics = frames_of(pdir, project, times)
    if not any(p is not None for p in pics):
        return None
    h = next(p.shape[0] for p in pics if p is not None)
    cells = []
    for t, p in zip(times, pics):
        c = cv2.resize(p, (PIC_W, h)) if p is not None else np.zeros((h, PIC_W, 3), np.uint8)
        cv2.rectangle(c, (0, 0), (84, 24), (0, 0, 0), -1)
        cv2.putText(c, f'{t:.1f}', (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 230, 255), 2, cv2.LINE_AA)
        cells.append(c)
    Path(f).parent.mkdir(parents=True, exist_ok=True)
    imwrite(f, np.concatenate([np.concatenate(cells[i:i + SHEET], 1) for i in range(0, len(cells), SHEET)], 0), [1, 85])
    return f'starts/{Path(f).name}'


def open_ones(pdir, project):
    """The ones nobody answered yet: no clip of those seconds in plan.json, and cut.json doesn't say it is fine."""
    rows = (project.get('stream') or {}).get('begins_after') or []
    if not rows:
        return []
    from .streamclip import span
    cut = load_json(Path(pdir) / 'cut.json')
    fine = (cut.get('starts_ok') if isinstance(cut, dict) else None) or []
    plan = load_json(Path(pdir) / 'plan.json')
    shown = [s for it in ((plan.get('items') if isinstance(plan, dict) else None) or []) if isinstance(it, dict) and (s := span(it))]
    return [x for x in rows if x['n'] not in fine and not any(a < x['a'] and b > x['from'] for a, b in shown)]


def lines(pdir, project):
    """What `takes` and `cut` say about it."""
    return [f"   ! {line(x, f'output/{Path(pdir).name}/' + x['pics'] if x.get('pics') else None)} (recording {fmt_ts(x['at'])}). Fine as it is: "
            f"cut.json \"starts_ok\": [{x['n']}]" for x in open_ones(pdir, project) if x.get('at') is not None]
