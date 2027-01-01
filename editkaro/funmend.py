"""EK-053: a joke that is taken out leaves a hole. Three clips went out of a video in its last rounds of repairs because the critic or a viewer found them
weak; nothing came instead, and the owner missed them ("you have used less amount of clips").

`keep()` writes down at every `polish --build` what the fun layer has (polish/fun-built.json, by the recording's own time, so a changed cut moves nothing);
`notes()` tells at `polish --check` what was there before and is gone, with nothing else within NEAR_S of its place: another thing for that moment, or the
reason: polish.json "taken_out": {"U2": "his own face is funnier"}. A note, never a stop: a scene that is funnier alone stays alone. A place that
went out of the cut with its joke asks for nothing. `fun <project> --out U7` is somebody's wish and counts as a reason.
"""
from fractions import Fraction
from pathlib import Path

from .common import fmt_ts, load_json, rate, save_json

KINDS = ('meme', 'joke', 'freeze', 'black', 'emoji', 'comment', 'look')      # what makes somebody laugh: words, music and sounds are part of another thing
NEAR_S = 8.0


def path_of(pdir):
    return Path(pdir) / 'polish' / 'fun-built.json'


def rec_of(timeline, t):
    """The recording's second that plays at the clean second t (None: between two pieces, or a cold open)."""
    fps = rate(timeline['fps'])
    for it in (timeline.get('tracks') or {}).get('V1') or []:
        a, b = it.get('rec_range') or (None, None)
        at = float(Fraction(it['rec_f']) / fps)
        if a is not None and at - 1e-6 <= t < at + float(Fraction(it['len_f']) / fps):
            return a + (t - at)
    return None


def _same(a, b):
    """The same thing: the same clip, or the same words (an id is only a number: a list made again gives it to another joke)."""
    return a['kind'] == b['kind'] and (a['item'] == b['item'] if a['kind'] == 'meme' else a['text'] == b['text'])


def _rows(timeline, jobs):
    from .funjokes import norm
    out = []
    for j in jobs:
        if j['kind'] in KINDS and (t := rec_of(timeline, j['t'])) is not None:
            out.append({'id': j['id'], 'kind': j['kind'], 'item': j.get('item') or '', 'text': norm(j.get('text')), 'rec': round(t, 2), 'say': str(j.get('text') or j.get('item') or j['kind'])[:60]})
    return out


def holes(pdir, timeline, jobs, plan=None):
    """(what the edit has now, what is gone with nothing near its place)."""
    from .gaming import clean_of
    now, doc, told = _rows(timeline, jobs), load_json(path_of(pdir), {}) or {}, set(((plan or {}).get('taken_out') or {}))
    old, gone = [*(doc.get('gone') or []), *(doc.get('now') or [])], []
    for x in old:
        if x['id'] in told or any(_same(x, y) and abs(x['rec'] - y['rec']) < 60 for y in now) or any(_same(x, y) and abs(x['rec'] - y['rec']) < NEAR_S for y in gone):
            continue                                        # (said why, still there or only moved, or told already)
        if clean_of(timeline, x['rec']) is None or any(abs(x['rec'] - y['rec']) <= NEAR_S for y in now):
            continue
        gone.append(x)
    return now, gone


def keep(pdir, timeline, jobs, plan):
    now, gone = holes(pdir, timeline, jobs, plan)
    path_of(pdir).parent.mkdir(parents=True, exist_ok=True)
    save_json(path_of(pdir), {'now': now, 'gone': gone})


def notes(pdir, timeline, jobs, plan):
    from .gaming import clean_of
    return [f"{x['id']} \"{x['say']}\" went out at {fmt_ts(clean_of(timeline, x['rec']))} and nothing came instead: another thing for that moment (python run.py fun --find ...), or why it is better alone: "
            f"polish.json \"taken_out\": {{\"{x['id']}\": \"...\"}}" for x in holes(pdir, timeline, jobs, plan)[1]]
