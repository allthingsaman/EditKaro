"""EK-041 "Look at this before you upload" (his words, 27 Dec 2026: "you don't have to left out these things ... you could just tell me on the
storyboard too"). Nothing of his own stream goes out because it is rough, about a religion or a caste, or has a double meaning, and a meme with a
child or another site's sign in it may be used. Each such place gets one line instead: when it plays in the finished video, what it is, why he may
want to look. He watches every video before he uploads it; this list says where to look first.

Three sources, one list:
  the scenes of a stream     the reader's "check": [["1:04:51", "why"]] (project.json "stream", "scenes")
  the memes used             the marks of the shelf's row ("tags": child, sign, blood, religion, double, adult; an owner known to be strict), and the
                             written jokes with "tone": "adult"
  the editor                 polish.json "look_first": [{"anchor": {"line": "L12", "say": "..."}, "why": "..."}]
It is shown at the top of the storyboard, in storyboard.txt, and after `final`. It never stops anything.
"""
import re
from pathlib import Path

from .common import fmt_ts, load_json, norm_token

MARKS = {'child': 'a child is in this clip',
         'sign': "another site's or channel's name lies over this clip",
         'blood': 'blood or a death in this clip (a film, a show or a game)',
         'religion': 'a religious person, sign or word is in this clip',
         'double': 'a double meaning in this clip',
         'adult': 'a cheeky clip'}
CHEEKY = (MARKS['double'], MARKS['adult'], 'a cheeky joke')
MANY = 3                       # more cheeky places than this: one line with all their times (EK-053: a video that lives from them)
NEAR_S = 3.0                   # a marked second that was cut out: the kept one this near is told instead
HEARING = re.compile(r'\b(mis-?heard|heard|hear|written|spelled|spelt|caption|transcript)\b', re.I)      # a mark about how a word was written down, not about what it says
HEARD_NEAR_S = 20.0            # ... and the corrected word is this near
SAME_S = 2.0                   # the same reason twice within ...: one line


def marks_of(row):
    """Why he may want to look at this meme, in words ([] for most of them)."""
    row = row or {}
    out = [MARKS[t] for t in row.get('tags') or [] if t in MARKS]
    return out + (['its owner is known to be strict: a claim on the video is likelier'] if row.get('strict') else [])


def of_fun(jobs):
    """`fun.lay`'s jobs -> the rows kept in timeline['look_first']."""
    return [{'t': round(float(j['t']), 3), 'what': f"the {'sound' if j['row']['kind'] in ('sound', 'music') else 'meme'} {j['row']['name']} ({j['id']})", 'why': why}
            for j in jobs if j.get('row') for why in marks_of(j['row'])] + \
           [{'t': round(float(j['t']), 3), 'what': f"{' '.join(str(j.get('text') or j['kind']).replace('|', ' ').split())[:60]} ({j['id']})", 'why': CHEEKY[2]} for j in jobs if j.get('tone') == 'adult' and j['kind'] != 'meme']


def of_plan(items, anchor):
    """polish.json "look_first" -> (rows, problems)."""
    rows, problems = [], []
    for k, x in enumerate(items or [], 1):
        why = str((x or {}).get('why') or '').strip() if isinstance(x, dict) else ''
        if not why:
            problems.append(f'look_first {k}: {{"anchor": {{"line", "say"}}, "why": "what he should look at"}}')
            continue
        at = anchor(x.get('anchor') or {})
        if isinstance(at, str):
            problems.append(f'look_first {k}: {at}')
        elif at:                                             # (None: cut out of the video, nothing to look at)
            rows.append({'t': at['t'], 'what': f"you say \"{(x.get('anchor') or {}).get('say') or ''}\"" if (x.get('anchor') or {}).get('say') else '', 'why': why})
    return rows, problems


def kept_near(timeline, t, a, b):
    """The clean second of recording second t, or of the nearest kept one within NEAR_S inside a..b; None when all of it was cut out."""
    from .gaming import clean_of
    for step in range(int(NEAR_S * 4) + 1):
        for x in dict.fromkeys((t + step / 4, t - step / 4)):
            if a <= x <= b and (c := clean_of(timeline, x)) is not None:
                return c
    return None


def answered(t, why, words):
    """Was a mark about a word that was heard wrong, and the word is corrected by now? why must speak of the hearing and name the word as it was; a
    joke about a religion stays a joke about a religion, whatever word in it was corrected."""
    if not HEARING.search(why):
        return False
    said = {norm_token(x).strip("'") for x in why.split()}
    return any(w.get('was') and abs(w['s'] - t) <= HEARD_NEAR_S and {norm_token(x) for x in str(w['was']).split()} - {''} <= said and norm_token(w['was']) != norm_token(w['w']) for w in words)


def of_scenes(project, timeline, words=()):
    """The stream reader's marks, where they are still in the video (words: the transcript, a mark about a misheard word goes with its correction)."""
    out = []
    for r in ((project or {}).get('stream') or {}).get('scenes') or []:
        a, b = r.get('range') or (None, None)
        if a is None or b is None:
            continue
        for t, why in r.get('check') or []:
            if t is not None and not answered(float(t), str(why), words) and (c := kept_near(timeline, float(t), a, b)) is not None:
                out.append({'t': round(c, 3), 'what': r.get('what') or '', 'why': str(why)})
    return out


def begins(timeline, r):
    """Where a row plays in the finished video. A meme that stops the video begins where the video stops, not where it goes on."""
    from .timeline import later, rate, stops_of
    at, stops = later(timeline, r['t']), stops_of(timeline, finished=True)
    own = next((k for k, s in enumerate(stops) if r['what'].endswith(f"({s.get('id')})")), None)
    if own is None:
        return at
    return round(at - sum(int(s['len_f']) for s in stops[own:] if s['f'] == stops[own]['f']) / float(rate(timeline['fps'])), 6)


def rows(pdir, timeline):
    """[{'t' (clean second), 'at' (the second in the finished video), 'what', 'why'}] in time order."""
    got = sorted(of_scenes(load_json(Path(pdir) / 'project.json', {}), timeline, load_json(Path(pdir) / 'transcript' / 'words.json') or []) + list(timeline.get('look_first') or []), key=lambda r: r['t'])
    out = []
    for r in got:
        if not any(x['why'].lower() == r['why'].lower() and r['t'] - x['t'] <= SAME_S for x in out):
            out.append({**r, 'at': begins(timeline, r)})
    naughty = [r for r in out if r['why'] in CHEEKY]
    if len(naughty) > MANY:                                 # (one line, at the first of them: twenty lines would hide the others)
        one = {**naughty[0], 'why': f'cheeky jokes and clips I added, {len(naughty)} of them: ' + ', '.join(fmt_ts(r['at']) for r in naughty), 'what': ''}
        out = [one if r is naughty[0] else r for r in out if r is naughty[0] or r not in naughty]
    return out


def line(r):
    return f"{fmt_ts(r['at'])} {r['why']}" + (f" ({r['what']})" if r.get('what') else '')


def lines(pdir, timeline=None, head='LOOK AT THIS BEFORE YOU UPLOAD: '):
    """The list for a text or the terminal; [] when there is nothing."""
    timeline = timeline or load_json(Path(pdir) / 'timeline.json', {}) or {}
    return [head + line(r) for r in rows(pdir, timeline)] if (timeline.get('tracks') or {}).get('V1') else []
