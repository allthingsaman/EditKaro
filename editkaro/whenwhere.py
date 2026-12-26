"""Dates, places and a line of years in a documentary (EK-032 phase 3).

    the reader marks a line   {"line": "L12", "mark": "when", "note": "1453 · Constantinople"}
    polish.json "graphics"    {"id": "G1", "kind": "when", "anchor": {...}, "words": {"date": "1453", "place": "Constantinople"}}
                              {"id": "G2", "kind": "years", "anchor": {...}, "words": {"title": "The 18 days"}, "unit": "day", "now": 10,
                               "points": [{"at": 1, "label": "The war begins"}, {"at": 10, "label": "Bhishma falls"}, {"at": 18, ...}]}
                              {"id": "G5", "kind": "years", "anchor": {...}, "again": "G2", "now": 13}   the same line, further along

Only what he says, or what a proof he accepted says: a date or a place nobody said is a mistake that looks like a fact, so it
stops the plan with a clear message. Said in other words ("terahvein din" for day 13)? "said": "L31" names the line.
The line of years keeps its true distances; where two points would sit too close, the long stretches are shortened and shown broken (//).
"""
import re
from pathlib import Path

from .common import genre_of, load_json, norm_token, sound_key

POINTS = (3, 8)
LABEL_MAX = 34
UNITS = {'year': '', 'day': 'Day ', 'month': 'Month ', 'age': 'Age '}
ROOM = 0.10                  # two points at least this share of the line apart (their years are readable beside each other)
BREAK = 0.15                 # a broken stretch is this long
SMALL = {'about', 'around', 'circa', 'c', 'bce', 'bc', 'ce', 'ad', 'day', 'din', 'year', 'saal', 'the', 'of', 'in', 'and', 'month', 'age',
         'century', 'th', 'st', 'nd', 'rd'}

READER_LINE = ('DATES AND PLACES (a documentary): add {"line": "L12", "mark": "when", "note": "1453 · Constantinople"} where he says when or where '
               'something happens (a year, a day of the story, a city), beside the line\'s other mark if it has one: only what he says there, the '
               'date first, then "·" and the place as it is spelled in English. A name said again a moment later needs no second one.')


def on(pdir):
    """Are dates and places marked and drawn? In a documentary, and in every video that is only a voice."""
    pdir = Path(pdir)
    return genre_of(pdir) == 'documentary' or bool((load_json(pdir / 'project.json', {}) or {}).get('voice_only'))


def _num(line):
    m = re.match(r'\s*[Ll]?(\d+)\s*$', str(line if line is not None else ''))
    return int(m.group(1)) if m else None


def marks(pdir):
    """{line number: "1453 · Constantinople"} from the reader, with the approved plan's changes ("none" takes it away)."""
    out = {}
    for name in ('read/reader.json', 'brief.json'):
        doc = load_json(Path(pdir) / name, {}) or {}
        for x in doc.get('marks' if name == 'brief.json' else 'lines') or []:
            n = _num(x.get('line'))
            if n is None:
                continue
            if x.get('mark') == 'when' and str(x.get('note') or '').strip():
                out[n] = str(x['note']).strip()
            elif name == 'brief.json' and x.get('mark') in (None, '', 'none', 'plain'):
                out.pop(n, None)
    return out


def problems_of(doc):
    """What is wrong with the `when` marks in read/reader.json (for `read --check`)."""
    return [f"{x.get('line')}: a when mark needs \"note\" (\"1453 · Constantinople\": only what he says there)"
            for x in doc.get('lines') or [] if x.get('mark') == 'when' and not str(x.get('note') or '').strip()]


def summary_lines(doc):
    return [f"WHEN {x.get('line')}: {x.get('note')}" for x in doc.get('lines') or [] if x.get('mark') == 'when']


def polish_line(pdir):
    """The polish input's line: the dates and places the reader marked ('' when there are none)."""
    got = marks(pdir) if on(pdir) else {}
    if not on(pdir):
        return ''
    said = '; '.join(f'L{n} {t}' for n, t in sorted(got.items())) or 'none marked'
    return (f'DATES AND PLACES: {said}. A `when` graphic for the ones the viewer needs to follow the story (the first time a place or a year '
            'comes up, a jump in time), not for each; 3 or more years or days he goes through: one `years` line that comes back further along '
            '("again": its id). Only what he says there: `polish --check` stops anything else.')


# ---------------------------------------------------------------- was it said?

def _keys(text):
    """The words of a text by their sound, numbers as they are; small words left out."""
    out = set()
    for w in re.split(r'[\s·,/()–-]+', str(text or '')):
        t = norm_token(w)
        if t and t not in SMALL and w.lower() not in SMALL:
            out.add(t if t.isdigit() else sound_key(t))
    return {k for k in out if k}


class Said:
    """What the video says, line by line, and what the proofs he accepted say."""

    def __init__(self, pdir):
        pdir = Path(pdir)
        when = marks(pdir)
        self.lines = {}
        for ln in load_json(pdir / 'transcript' / 'sentences.json') or []:
            self.lines[ln['n']] = _keys(ln.get('text')) | _keys(when.get(ln['n']))
        self.proofs = set()
        for e in (load_json(pdir / 'proof.json', {}) or {}).get('facts') or []:
            if e.get('state') == 'ready':
                self.proofs |= _keys(' '.join(str(e.get(k) or '') for k in ('claim', 'said', 'title')))

    def near(self, text, line, by=2):
        """Is every word of `text` said in this line or the ones beside it (or in an accepted proof)?"""
        have = set(self.proofs)
        for n in range((line or 0) - by, (line or 0) + by + 1):
            have |= self.lines.get(n, set())
        return _keys(text) <= have

    def anywhere(self, text):
        return _keys(text) <= self.proofs.union(*self.lines.values())


def _by_line(it, said):
    """The line he names as the evidence ("said": "L31"), when there is such a line."""
    n = _num(it.get('said'))
    return n is not None and (said is None or n in said.lines)


# ---------------------------------------------------------------- the checks (graphics.check calls them)

def check(it, items, said=None):
    """The problems of one `when` or `years` graphic. said: a Said, or None (nothing to compare with)."""
    return when_problems(it, said) if it.get('kind') == 'when' else years_problems(it, items, said)


def when_problems(it, said):
    name, words = it.get('id') or 'when', it.get('words') or {}
    text = [str(words.get(k) or '').strip() for k in ('date', 'place')]
    if not any(text):
        return [f'{name}: a when card needs "words": {{"date": ...}} or {{"place": ...}} (or both)']
    line = _num((it.get('anchor') or {}).get('line'))
    if said is None or line is None or _by_line(it, said):
        return []
    return [f'{name}: "{t}" is not said at L{line}: only a date or a place he says there, or one from a proof he accepted (he says it in '
            'other words? "said": "L..." names the line)' for t in text if t and not said.near(t, line)]


def points_of(it, items):
    """The points of a `years` line: its own, or those of the one it shows "again" (None: no such line)."""
    if it.get('again'):
        first = next((x for x in items or [] if x.get('id') == it['again'] and x.get('kind') == 'years'), None)
        return points_of(first, None) if first and first is not it else None
    return it.get('points')


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool)


def years_problems(it, items, said):
    name = it.get('id') or 'years'
    pts = points_of(it, items)
    if pts is None and it.get('again'):
        return [f'{name}: "again" names no years line ({it["again"]})']
    if not isinstance(pts, list) or not POINTS[0] <= len(pts) <= POINTS[1]:
        return [f'{name}: a years line has {POINTS[0]} to {POINTS[1]} "points": [{{"at": 1453, "label": "..."}}, ...] '
                f'({len(pts) if isinstance(pts, list) else 0} here)']
    out = []
    if it.get('unit', 'year') not in UNITS:
        out.append(f"{name}: \"unit\" must be one of {', '.join(UNITS)}")
    for p in pts:
        if not isinstance(p, dict) or not _whole(p.get('at')) or (p['at'] == 0 and it.get('unit', 'year') == 'year'):
            return out + [f'{name}: every point needs "at": a whole year (326 BCE is -326; there was no year 0), or the number of the day']
        if len(str(p.get('label') or '')) > LABEL_MAX:
            out.append(f"{name}: \"{p['label']}\" is longer than {LABEL_MAX} letters (shorten it)")
    ats = [p['at'] for p in pts]
    for a, b in zip(ats, ats[1:]):
        if b <= a:
            out.append(f"{name}: the points are out of order: {show(b, it)} comes after {show(a, it)} in the list; write them from the oldest "
                       'to the newest, each once')
    if it.get('now') not in ats:
        out.append(f"{name}: \"now\" must be one of its points ({', '.join(str(a) for a in ats)}): the one he is talking about")
    if said is not None and not it.get('again'):
        for p in pts:
            if not said.anywhere(show(p['at'], it)) and not _by_line(p, said):
                out.append(f"{name}: {show(p['at'], it)} is not said in the video, nor in a proof he accepted: take the point out, or name the "
                           'line where he says it in other words ("said": "L...")')
    return out


# ---------------------------------------------------------------- the line

def show(at, it):
    """-326 -> "326 BCE", 13 with "unit": "day" -> "Day 13"."""
    unit = it.get('unit', 'year')
    return (f'{-at} BCE' if at < 0 else str(at)) if unit == 'year' else f'{UNITS.get(unit, "")}{at}'


def spread(ats, room=ROOM, broken=BREAK):
    """Where the points sit on the line (0 to 1), and which stretches are broken: ([x], [index of the stretch]). The true distances
    as long as every two neighbours have room; else the longest stretches are shortened, one after another, until they do."""
    gaps = [b - a - (1 if a < 0 < b else 0) for a, b in zip(ats, ats[1:])]     # (years: 1 BCE is followed by 1)
    n = len(gaps)
    room, broken = min(room, 0.9 / n), min(broken, 0.95 / n)
    cut = set()

    def shares():
        left = [g for k, g in enumerate(gaps) if k not in cut]
        rest = 1.0 - broken * len(cut)
        return [broken if k in cut else rest * g / sum(left) for k, g in enumerate(gaps)]
    while min(shares()) < room - 1e-9 and len(cut) < n - 1:
        most = max(g for k, g in enumerate(gaps) if k not in cut)
        same = [k for k, g in enumerate(gaps) if g == most and k not in cut]
        if len(same) == n - len(cut):                       # all that are left are the same: they share what is left
            break
        cut |= set(same)
    xs, at = [0.0], 0.0
    for s in shares():
        at += s
        xs.append(round(at, 4))
    xs[-1] = 1.0
    return xs, sorted(cut)


def data(it, items):
    """What the page needs of a `years` line; it starts where the same line stood the last time it was seen."""
    pts = points_of(it, items)
    ats = [p['at'] for p in pts]
    first = next((x for x in items or [] if x.get('id') == it.get('again')), None) or it
    xs, cut = spread(ats)
    to = ats.index(it['now'])
    before = [x for x in items or [] if x is not it and x.get('kind') == 'years' and (x is first or x.get('again') == first.get('id'))
              and (x.get('at') or {}).get('t', -1) < (it.get('at') or {}).get('t', 0) and x.get('now') in ats]
    last = max(before, key=lambda x: x['at']['t']) if before else None
    return {'points': [{'x': x, 'show': show(p['at'], first), 'label': str(p.get('label') or '')} for x, p in zip(xs, pts)], 'breaks': cut,
            'from': ats.index(last['now']) if last else max(0, to - 1), 'to': to, 'again': bool(last),
            **({} if (it.get('words') or {}).get('title') or first is it else {'title': (first.get('words') or {}).get('title') or ''})}
