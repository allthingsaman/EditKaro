"""Maps that tell where (EK-032): a state that grows from year to year, the places of a story, a way from stop to stop.

    python run.py map <project>                 checks every map in maps.json (each border, place and way against its source) and draws
                                                a picture of each: output/<project>/maps/MP1.png. Without a maps.json: what the video
                                                could show on a map, and how maps.json is written
    python run.py map <project> --check         the same without the pictures;  --clip: the moving clips too, to look at
    python run.py map --find "Ottoman"          the old states whose borders are known, with their years
    python run.py map --get                     the map files, once (88 MB; --from <folder>: where they lie already)

Claude writes output/<project>/maps.json, one map per place in the video:

  {"maps": [
    {"id": "MP1", "anchor": {"line": "L12", "say": "the first words"}, "until": {"line": "L15", "say": "the last words"}, "title": "Sri Lanka's old kingdom",
     "years": [-250, 200, 900],             // or "year": 900, or "today": true (today's countries), or none of them: only coasts and rivers
     "things": [
       {"kind": "area", "name": "Anuradhapura Kingdom", "source": "cliopatria:Anuradhapura"},        // on a map of today: "naturalearth:India"
       {"kind": "place", "name": "Ayodhya", "label": "Ayodhya, Uttar Pradesh", "at": [26.79, 82.20], "say": "Ayodhya",
        "source": "https://en.wikipedia.org/wiki/Ayodhya", "quote": "a sentence of that page that names it"},
       {"kind": "place", "name": "Mumbai", "source": "naturalearth:Mumbai"},
       {"kind": "label", "name": "Palk Strait", "at": [10.0, 79.8], "source": "https://...", "quote": "..."},
       {"kind": "route", "stops": ["Ayodhya", "Chitrakoot"], "source": "https://...", "quote": "a sentence that names every stop"}]}]}

"say" (a thing, or {"year": 500, "say": "..."} in "years"): it comes on the word that names it; without it one after another. A label
in Hindi is fine. "view": {"middle": [lat, lon], "km": 3000} or a country's name shows more around it: places close
together need that (2000 km or so), else nobody sees where in the country they lie. "skip": true: this map stays out.

The rules, held by code (`check`):
    a source is a must         a border, a place, a label or a way without one stops the map, with its name. A border comes only from the two
                               files (never from a page, never drawn by hand); a way needs a page that names every stop, and is drawn as
                               dashes from stop to stop, because nobody knows the road
    the years                  a state's shape that holds in that year; none: the nearest within 25 years, and "about" on the screen; none
                               at all: no border, only the places
    then is not now            today's borders are never on a map of the past, and old borders never on a map of today
    India                      a map of today is drawn from the file for India's point of view only, and only while its outline holds the
                               seven places of mapdata.INDIA; from 1947 on no border of the old states' file is used

Off: settings "maps": false (maps.json is not read; a documentary has no maps, as before EK-032).
"""
import argparse
import html
import re
import urllib.parse
from pathlib import Path

import numpy as np

from . import mapdata, mapdraw
from .common import die, fmt_ts, load_json, project_dir, rate, save_json, settings

ID = re.compile(r'MP\d+$')
KINDS = ('area', 'place', 'label', 'route')
SHOW_S = (5.0, 22.0)            # a map is on screen this long (planned from what is on it)
TAIL_S = 3.0                    # its clip goes on this long after that: the camera is still moving when the next picture comes
NEAR_KM = 50.0                  # a place written further than this from where its source puts it is a mistake
FEW = 3                         # a sentence that proves something has this many words at least
MODERN = mapdata.MODERN
CLIO, EARTH = 'cliopatria:', 'naturalearth:'
CLIO_PAGE = 'https://github.com/Seshat-Global-History-Databank/cliopatria'
CLIO_LINE = (f'Old borders on the maps: Cliopatria (Seshat Global History Databank), {CLIO_PAGE}, CC BY 4.0 '
             '(https://creativecommons.org/licenses/by/4.0/), lines simplified. Borders of the past are approximate.')
EARTH_LINE = 'Maps: made with Natural Earth (https://www.naturalearthdata.com).'


def on(pdir=None):
    """Maps are used: settings "maps", and in this video once there is a maps.json."""
    return settings().get('maps', True) is not False and (pdir is None or (Path(pdir) / 'maps.json').is_file())


def load(pdir):
    got = load_json(Path(pdir) / 'maps.json', None) or {}
    return [m for m in (got.get('maps') if isinstance(got, dict) else got) or [] if isinstance(m, dict)]


def entry(pdir, mid):
    return next((m for m in load(pdir) if m.get('id') == mid), None)


# ---------------------------------------------------------------- years

def year_of(y):
    """A year as a number (1 BC = -1), from 1453, "1453", "600 BC", "300 AD"; or None."""
    if isinstance(y, dict):
        y = y.get('year')
    if isinstance(y, bool) or y is None:
        return None
    if isinstance(y, (int, float)):
        return int(y) or None
    m = re.fullmatch(r'\s*(-?\d{1,4})\s*(bce?|b\.c\.|ce|ad|a\.d\.|ईसा पूर्व)?\s*', str(y), re.I)
    if not m:
        return None
    n = int(m.group(1))
    return -abs(n) if (m.group(2) or '').lower() in ('bc', 'bce', 'b.c.', 'ईसा पूर्व') else n or None


def year_words(y):
    return f'{-y} BC' if y < 0 else str(y) if y >= 1000 else f'{y} AD'


# ---------------------------------------------------------------- the pages that prove a place or a way

def _plain(s):
    return mapdata.plain(re.sub(r'\[\w{1,4}\]', ' ', str(s or '')))          # ("[12]", "[a]": a page's own footnotes)


def _on_page(text):
    """A page's words twice: as they stand, and without what is in brackets ("Ayodhya (Hindi: ..., pronounced ...) is a city")."""
    bare = str(text or '')
    for _ in range(3):                                  # (brackets inside brackets)
        bare = re.sub(r'\([^()]*\)', ' ', bare)
    return f'{_plain(text)} | {_plain(bare)}'


def quotes_of(x):
    q = x.get('quote') or x.get('quotes') or []
    return [str(s).strip() for s in ([q] if isinstance(q, str) else q) if str(s).strip()]


def _wiki(url):
    m = re.match(r'https?://([a-z-]+)(?:\.m)?\.wikipedia\.org/wiki/([^?#]+)', str(url), re.I)
    return (m.group(1), urllib.parse.unquote(m.group(2)).replace('_', ' ')) if m else None


def open_page(url):
    """{'title', 'text', 'at': (lat, lon) or None} of a page. Wikipedia tells its text and where the thing lies by itself."""
    import json
    from .assets import _get
    wiki = _wiki(url)
    if wiki:
        got = json.loads(_get(f'https://{wiki[0]}.wikipedia.org/w/api.php', {
            'action': 'query', 'format': 'json', 'formatversion': 2, 'redirects': 1, 'prop': 'extracts|coordinates', 'explaintext': 1,
            'titles': wiki[1]}))
        page = ((got.get('query') or {}).get('pages') or [{}])[0]
        if page.get('missing') or not page.get('extract'):
            raise OSError('there is no such page')
        c = (page.get('coordinates') or [{}])[0]
        return {'title': page.get('title'), 'text': page['extract'], 'at': (c['lat'], c['lon']) if 'lat' in c else None}
    raw = _get(url, timeout=40)[:6_000_000].decode('utf-8', 'replace')
    title = re.search(r'<title[^>]*>(.*?)</title>', raw, re.I | re.S)
    raw = re.sub(r'<(script|style|noscript)\b.*?</\1>|<!--.*?-->', ' ', raw, flags=re.I | re.S)
    raw = re.sub(r'</?(?:p|div|br|li|td|th|tr|h\d|section|article|ul|ol|table)\b[^>]*>', ' ', raw, flags=re.I)
    return {'title': html.unescape(title.group(1)).strip()[:200] if title else '', 'text': html.unescape(re.sub(r'<[^>]+>', '', raw)), 'at': None}


def _pages(pdir):
    return Path(pdir) / 'maps' / 'pages.json'


def _key(url, q):
    return f'{url} | {_plain(q)}'


def ask_pages(pdir, maps):
    """Opens every page a map names and looks for its sentence there (the only step that uses the internet). What was found stays in
    maps/pages.json; a page that did not open is tried again the next time."""
    from .proof import check_source
    seen = load_json(_pages(pdir), {}) or {}
    todo = {}
    for m in maps:
        for x in m.get('things') or []:
            url = str((x or {}).get('source') or '')
            if url.lower().startswith('http'):
                for q in quotes_of(x):
                    if (seen.get(_key(url, q)) or {}).get('state') != 'said':
                        todo.setdefault(url, []).append(q)
    for url, qs in todo.items():
        good, why = check_source(url)
        page = None
        try:
            page = open_page(good) if good else None
        except Exception as e:                          # (a site that refuses, a dead link, no internet)
            why = f'{type(e).__name__}: {e}'[:160]
        text = _on_page(page['text']) if page else ''
        for q in qs:
            seen[_key(url, q)] = {'state': 'closed', 'why': why} if page is None else \
                {'state': 'said' if _plain(q) in text else 'missing', 'title': page['title'], 'at': page['at']}
    if todo:
        save_json(_pages(pdir), seen)
    return seen


# ---------------------------------------------------------------- one map, checked

def km(a, b):
    """The distance between two (lat, lon)."""
    p, q = mapdraw._sphere([(a[1], a[0])])[0], mapdraw._sphere([(b[1], b[0])])[0]
    return float(np.arccos(np.clip(p @ q, -1, 1)) * mapdraw.KM)


def _point(at):
    try:
        lat, lon = float(at[0]), float(at[1])
    except (TypeError, ValueError, IndexError, KeyError):
        return None
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


class Checked:
    """A map of maps.json held against its sources: `problems` (then it is not shown), `notes`, and what is drawn."""

    def __init__(self, m, pages=None):
        self.m, self.pages = m, pages or {}
        self.problems, self.notes, self.rows = [], [], []           # rows: (thing, source, what code found) for him and the critic
        self.areas, self.places, self.routes, self.abouts = [], [], [], {}
        self.id = str(m.get('id') or '?')
        self.years()
        things = m.get('things') or []
        if not isinstance(things, list) or not all(isinstance(x, dict) for x in things):
            self.problems.append('"things" must be a list')
            return
        if not things:
            self.problems.append('nothing is on it: "things" is empty')
        for x in sorted(things, key=lambda x: x.get('kind') == 'route'):       # (a way knows its stops by their names)
            self.thing(x)
        if not self.problems and not (self.areas or self.places):
            self.problems.append('nothing is left to draw')

    def years(self):
        m = self.m
        told = [k for k in ('today', 'year', 'years') if m.get(k) not in (None, False, [])]
        self.today, self.ys, self.year_says = bool(m.get('today')), [], []
        if len(told) > 1:
            self.problems.append(f'only one of {", ".join(told)}: a map shows today, a year, or a row of years')
        given = m.get('years') if isinstance(m.get('years'), list) else [m['year']] if m.get('year') is not None else []
        for y in given:
            n = year_of(y)
            if n is None:
                self.problems.append(f'"{y}" is not a year')
            else:
                self.ys.append(n)
                self.year_says.append(y.get('say') if isinstance(y, dict) else None)
        if self.ys != sorted(set(self.ys)):
            self.problems.append('the years must go forwards, each once')

    # -- the things
    def thing(self, x):
        name, kind = str(x.get('name') or '').strip(), x.get('kind')
        if kind == 'route':
            name = name or ' to '.join(str(s) for s in x.get('stops') or [])
        what = f'{kind or "thing"} "{name or "?"}"'
        if kind not in KINDS:
            self.problems.append(f'{what}: kind must be one of {", ".join(KINDS)}')
        elif not name:
            self.problems.append(f'a {kind} without a name')
        elif not str(x.get('source') or '').strip():
            self.problems.append(f'{what} has no source: nothing without a source is drawn')
        else:
            getattr(self, kind)(x, name, str(x['source']).strip(), what)

    def area(self, x, name, source, what):
        label = str(x.get('label') or name)
        if source.startswith(EARTH):
            if not self.today:
                self.problems.append(f'{what}: today\'s borders are not drawn on a map of the past (or say "today": true)')
                return
            n = mapdata.country(source[len(EARTH):].strip())
            if n is None:
                self.problems.append(f'{what}: no country of today is called "{source[len(EARTH):].strip()}" in the file')
                return
            self.areas.append({'label': label, 'steps': [mapdata.shape('countries', n)]})
            self.rows.append((label, 'Natural Earth, today', ''))
        elif source.startswith(CLIO):
            self.old_state(x, label, source[len(CLIO):].strip(), what)
        else:
            self.problems.append(f'{what}: a border comes only from "{CLIO}<name>" or, today, "{EARTH}<country>", never from a page: '
                                 'show the place instead')

    def old_state(self, x, label, state, what):
        said = re.fullmatch(r'(.+?):\s*(-?\d{1,4})', state)
        state, from_year = (said.group(1).strip(), int(said.group(2))) if said else (state, None)
        if self.today or not self.ys:
            self.problems.append(f'{what}: an old border needs its "year" (or "years"): it is never drawn on a map of today')
            return
        known = mapdata.states(state)
        if not known:
            near = '; '.join(f'{n} ({year_words(a)} to {year_words(b)})' for n, a, b, _ in mapdata.like(state, 4))
            self.problems.append(f'{what}: no state is called "{state}" in the borders\' file' + (f'. There are: {near}' if near else
                                 '. Look with: python run.py map --find "<a part of the name>"'))
            return
        steps, found = [], []
        for y in self.ys:
            b = mapdata.border(state, y) if y < MODERN else None
            if y >= MODERN:
                self.notes.append(f'{label} in {y}: from {MODERN} on no old border is drawn (for today: "today": true)')
            elif b is None:
                self.notes.append(f'{label} in {year_words(y)}: no border is known within {mapdata.NEAR_YEARS} years, so none is drawn')
            steps.append(mapdata.shape('borders', b['n']) if b else None)
            if b:
                found.append(b)
                if b['about']:
                    self.abouts.setdefault(y, set()).add(b['about'])
        if not found:
            return
        if from_year is not None and not any(b['from'] <= from_year <= b['to'] for b in found):
            self.problems.append(f'{what}: the source names the shape of {from_year}, the map shows '
                                 + ', '.join(f"{b['from']} to {b['to']}" for b in found))
            return
        self.areas.append({'label': label, 'steps': steps, 'old': True})
        told = '; '.join(f"{'about ' if b['about'] else ''}{year_words(b['about'] or y)} (its shape of {year_words(b['from'])} to {year_words(b['to'])})"
                         for y, b in zip([y for y, s in zip(self.ys, steps) if s], found))
        self.rows.append((label, f'Cliopatria: {state}', told))

    def place(self, x, name, source, what, dot=True):
        at, label = _point(x.get('at')), str(x.get('label') or name)
        if x.get('at') is not None and at is None:
            self.problems.append(f'{what}: "at" is [latitude, longitude], like [28.61, 77.21]')
            return
        told = ''
        if source.startswith(EARTH):
            town, _, land = source[len(EARTH):].partition(',')
            got = mapdata.towns(town.strip(), land.strip() or None)
            if at:
                got = [t for t in got if km(at, (t[1], t[2])) <= NEAR_KM]
            if not got:
                self.problems.append(f'{what}: the towns\' file has no "{source[len(EARTH):].strip()}"' + (' near where it is written' if at else '')
                                     + ': take a page that names it, with its sentence')
                return
            if not at and len({(t[3], t[4]) for t in got}) > 1 and not land:
                self.notes.append(f'{label}: there is more than one; taken: {got[0][0]}, {got[0][4]}, {got[0][3]}')
            at, told = (got[0][1], got[0][2]), f'{got[0][0]}, {got[0][4]}, {got[0][3]}'
            if mapdata.plain(got[0][0]) not in mapdata.plain(f'{name} {label}'):
                self.notes.append(f'{label} stands where {got[0][0]} lies today')
        elif source.lower().startswith('http'):
            page = self.said(x, [name], source, what)
            if page is None:
                return
            if page.get('at'):
                if at and km(at, page['at']) > NEAR_KM:
                    self.problems.append(f"{what}: written {km(at, page['at']):.0f} km from where its own page puts it "
                                         f"({page['at'][0]:.2f}, {page['at'][1]:.2f})")
                    return
                at = at or tuple(page['at'])
            elif at:
                self.notes.append(f'{label}: where it stands on the map is not in its source: look whether the dot is right')
            if at is None:
                self.problems.append(f'{what}: its page does not tell where it lies: add "at": [latitude, longitude]')
                return
        else:
            self.problems.append(f'{what}: "{source}" is not a source (a page\'s address with its sentence, or "{EARTH}<town>")')
            return
        self.places.append({'name': name, 'label': label, 'lat': at[0], 'lon': at[1], 'dot': dot, 'say': x.get('say')})
        self.rows.append((label, source if source.startswith('http') else 'Natural Earth', told or f'{at[0]:.2f}, {at[1]:.2f}'))

    def label(self, x, name, source, what):
        self.place(x, name, source, what, dot=False)

    def route(self, x, name, source, what):
        stops = [str(s).strip() for s in x.get('stops') or [] if str(s).strip()]
        if len(stops) < 2:
            self.problems.append(f'{what}: a way has two "stops" at least')
            return
        if not source.lower().startswith('http'):
            self.problems.append(f'{what}: a way needs a page that names its stops')
            return
        by = {mapdata.plain(k): p for p in self.places for k in (p['name'], p['label'])}
        lost = [s for s in stops if mapdata.plain(s) not in by]
        if lost:
            self.problems.append(f'{what}: {", ".join(lost)} is not a place of this map (each stop is a "place" with its own source)')
            return
        if self.said(x, stops, source, what) is None:
            return
        self.routes.append({'points': [(by[mapdata.plain(s)]['lon'], by[mapdata.plain(s)]['lat']) for s in stops],
                            'stops': [by[mapdata.plain(s)]['label'] for s in stops], 'say': x.get('say'), 'source': source})
        self.rows.append((' -> '.join(stops), source, 'the way: dashes from stop to stop, the road itself is not known'))

    def said(self, x, names, url, what):
        """The page's facts when its sentences name all the names; None (with the problem written down) when they don't."""
        qs = quotes_of(x)
        if not qs or any(len(_plain(q).split()) < FEW for q in qs):
            self.problems.append(f'{what}: "quote" is missing: the sentence of {url} that names it')
            return None
        states = [self.pages.get(_key(url, q)) or {} for q in qs]
        titles = ' '.join(str(s.get('title') or '') for s in states)
        spelled = [str(a) for a in x.get('also') or []]
        text = _plain(' '.join(qs) + ' ' + titles)
        lost = [n for n in names if not any(_plain(v) in text for v in [n, *(spelled if len(names) == 1 else [])])]
        if lost:
            self.problems.append(f'{what}: its sentence does not name {", ".join(lost)} (spelled another way there? "also": ["..."])')
            return None
        wrong = [q for q, s in zip(qs, states) if s.get('state') == 'missing']
        if wrong:
            self.problems.append(f'{what}: this sentence is not on {url}: "{wrong[0][:90]}"')
            return None
        shut = [s for s in states if s.get('state') != 'said']
        if shut:
            why = shut[0].get('why')
            self.notes.append(f'{what}: its page was not read by code yet' + (f' ({why})' if why else '') + f': {url}')
        return next((s for s in states if s.get('at')), {})

    # -- what stands on the screen
    def shown_years(self):
        """[(its words, is it "about")] for each year: with one state on the map, the year its border is really of."""
        one = sum(1 for a in self.areas if a.get('old')) == 1
        near = [self.abouts.get(y) for y in self.ys]
        return [(year_words(next(iter(n)) if n and one else y), bool(n)) for y, n in zip(self.ys, near)]

    def source_line(self):
        if any(a.get('old') for a in self.areas):
            near = [w for w, about in self.shown_years() if about]
            line = 'Borders: Cliopatria' + (f', about {near[0]}' if len(near) == 1 and len(self.ys) == 1 else '')
        else:
            line = 'Map: Natural Earth'
        sites = sorted({urllib.parse.urlsplit(r['source']).netloc.removeprefix('www.') for r in self.routes})
        return line + (f'. Route: {", ".join(sites)}' if sites else '')

    def words(self):
        """What it shows, in one line."""
        if self.m.get('title'):
            head = str(self.m['title'])
        else:
            head = ', '.join([a['label'] for a in self.areas] + [p['label'] for p in self.places][:4]) or 'a map'
        when = 'today' if self.today else ', '.join(('about ' if about else '') + w for w, about in self.shown_years())
        return head + (f' ({when})' if when else '')

    def needs_s(self):
        """How long it must be seen for all of it to come in and be read."""
        years = len(self.ys) if self.areas else min(1, len(self.ys))
        s = 1.5 + max(years * mapdraw.STEP_S, 0.8 * len(self.places)) + 1.6 * len(self.routes) + 1.0
        return round(min(SHOW_S[1], max(SHOW_S[0], s)), 1)


def check(pdir, ask=False):
    """[Checked] for every map of maps.json. ask: open the pages now (`map`), else what was found before counts."""
    maps = load(pdir)
    pages = ask_pages(pdir, maps) if ask else load_json(_pages(pdir), {}) or {}
    out, seen = [], set()
    if any(m.get('today') for m in maps):
        mapdata.need()
        mapdata.check_india()                           # (before every map of today)
    for m in maps:
        c = Checked(m, pages)
        if not ID.match(c.id) or c.id in seen:
            c.problems.append(f'"id" must be MP and a number, each once (now "{c.id}")')
        if not (m.get('anchor') or {}).get('line'):
            c.problems.append('"anchor" is missing: {"line": "L12", "say": "..."}')
        seen.add(c.id)
        out.append(c)
    return out


# ---------------------------------------------------------------- when each thing comes

def _said_at(say, at, until, timeline, words, lines):
    """The clean second these words are said while the map is on screen (or None)."""
    from .broll import anchor_kept, find_words, word_kept, word_span
    for ln in lines:
        span = find_words(words, ln, say, kept=lambda i: word_kept(timeline, words[i]))
        if span and anchor_kept(timeline, words, span):
            t = word_span(timeline, words[span[0]])[0]
            if t is not None and at - 1.0 <= t <= until + 0.5:
                return t - at
    return None


def times(c, dur, when=None):
    """When each year, place and way comes, in seconds of the map: on the word that names it (when(say) -> second), else one after another."""
    when = when or (lambda say: None)
    end = max(1.0, dur - 0.9)
    n = max(1, len(c.ys))
    step = min(3.2, max(1.0, (dur - 0.8) / n))
    ys = []
    for k in range(len(c.ys)):
        said = when(c.year_says[k]) if c.year_says[k] else None
        t = max(0.15, said if said is not None else 0.15 + (ys[-1] + step - 0.15 if ys else 0))
        ys.append(round(min(end, max(t, ys[-1] + 0.8 if ys else 0)), 3))
    gap = min(0.8, dur * 0.55 / max(1, len(c.places)))
    first, places = (1.2 if c.areas else 0.5), []
    for k, p in enumerate(c.places):
        said = when(p['say']) if p.get('say') else None
        places.append(round(min(end, max(0.1, said if said is not None else first + k * gap)), 3))
    ways = []
    by = {(p['lon'], p['lat']): t for p, t in zip(c.places, places)}
    for r in c.routes:
        said = when(r['say']) if r.get('say') else None
        last = max(by[q] for q in r['points']) + 0.4
        ways.append(round(min(end, max(said if said is not None else last, 0.1)), 3))
    return ys, places, ways


def scene(c, W, H, dur, when=None, colours=None):
    """What mapdraw draws, from a checked map."""
    mapdata.need()
    ys, ps, rs = times(c, dur, when)
    view, focus = c.m.get('view'), []
    for a in c.areas:
        focus += [mapdraw.outline_points(s) for s in a['steps'] if s is not None]
    focus += [np.array([(p['lon'], p['lat'])], np.float64) for p in c.places]
    least = mapdraw.LEAST_KM
    if isinstance(view, str) and mapdata.country(view) is not None:             # (only how much is seen: it draws nothing)
        focus.append(mapdraw.outline_points(mapdata.shape('countries', mapdata.country(view))))
    if isinstance(view, dict) and _point(view.get('middle')):
        lat, lon = _point(view['middle'])
        wide = min(20000.0, max(200.0, float(view.get('km') or 3000))) / mapdraw.KM
        middle, span = (lon, lat), (wide, wide * H / W)
    else:
        middle, span = mapdraw.fit(np.concatenate(focus), (W, H), least)
    lit = []
    if c.today:
        for n in range(len(mapdata.facts('countries'))):
            s = mapdata.shape('countries', n)
            if any(mapdata.holds(s, p['lon'], p['lat']) for p in c.places if p['dot']):
                lit += s
    shown = c.shown_years()
    title = str(c.m.get('title') or '')
    if not c.places and len(c.areas) == 1 and _plain(title) == _plain(str(c.areas[0]['label'])):
        title = ''                                      # (the state's own name stands on it: once is enough)
    return {'middle': middle, 'span': span, 'lines': mapdata.rings('countries') if c.today else None, 'lit': lit, 'reservoirs': c.today,
            'areas': [{'label': a['label'], 'steps': a['steps']} for a in c.areas],
            'years': [{'text': w, 'about': about, 'at': t} for (w, about), t in zip(shown, ys)],
            'places': [{**{k: p[k] for k in ('label', 'lon', 'lat', 'dot')}, 'at': t} for p, t in zip(c.places, ps)],
            'routes': [{'points': r['points'], 'at': t} for r, t in zip(c.routes, rs)],
            'title': title, 'source': c.source_line(), **({'colours': colours} if colours else {})}


def _colours(pdir):
    from .colours import palette
    try:
        p = palette(pdir)
        return {k: tuple(p[k]) for k in ('accent', 'accent2') if p.get(k)}
    except Exception:                                   # (no brand yet)
        return None


# ---------------------------------------------------------------- in the plan and on V2

def _checked(pdir, mid):
    m = entry(pdir, mid)
    return Checked(m, load_json(_pages(pdir), {}) or {}) if m else None


def into_plan(pdir, plan):
    """The maps as places of plan.json (type `map`), made again from maps.json each time; called by `broll --check` before its own
    checks. Off, or taken out of maps.json: gone again."""
    items = plan.get('items') or []
    mine = {it.get('id'): it for it in items if it.get('type') == 'map'}
    if not mine and not on(pdir):
        return plan
    keep = [it for it in items if it.get('type') != 'map']
    there = {it.get('id') for it in keep}               # (he gave a page of his own for this place: it shows that, not the map)
    for m in load(pdir) if on(pdir) else []:
        if m.get('id') in there or m.get('skip') or not (m.get('anchor') or {}).get('line') or not ID.match(str(m.get('id') or '')):
            continue
        try:
            c = _checked(pdir, m['id'])
            what, need, why = c.words(), c.needs_s(), '; '.join(c.problems)
        except mapdata.Missing as e:
            what, need, why = str(m.get('title') or 'a map'), SHOW_S[0], str(e)
        dur = float(m.get('dur') or need)
        old = mine.get(m['id']) or {}
        keep.append({'id': m['id'], 'type': 'map', 'anchor': dict(m['anchor']), 'lag': 0.0, 'dur': dur,
                     'dur_range': [round(max(3.0, dur * 0.7), 2), round(dur + 1.5, 2)], 'priority': 1, 'sure': True, 'layout': 'full',
                     'what': f'Map: {what}', **({'until': dict(m['until'])} if m.get('until') else {}), **({'not_shown': why} if why else {}),
                     'needs_s': need, **{k: old[k] for k in ('dropped', 'removed_by_you') if k in old}})
    plan['items'] = keep
    return plan


def plan_notes(items):
    """A map whose words are over before all of it has come in (`broll --check`)."""
    return [f"{it['id']} at {fmt_ts(float(it['at']))}: {float(it['dur']):.0f} s for a map that needs {float(it['needs_s']):.0f}: its years or "
            f'places rush by. Fewer of them, or a later "until"' for it in items
            if it.get('type') == 'map' and not it.get('dropped') and not it.get('not_shown') and 'at' in it
            and float(it.get('dur') or 0) < 0.75 * float(it.get('needs_s') or 0)]


def searched(it):
    """Does the B-roll search look for this place? (A map is drawn from its own sources.)"""
    return it.get('type') != 'map'


def turn(it):
    """Which place gets its room first when two overlap (broll.lay_out): a map (0), then what must be there, then the rest. A map was
    sourced on purpose; a picture beside it can be shorter."""
    return 0 if it.get('type') == 'map' else it.get('priority', 2)


def candidate(pdir, it):
    """The map's clip, as `broll --place` takes a file of his: placed as it is, never judged. None when it can't be shown (`why_not`)."""
    from . import proofclip
    from .common import probe
    pdir = Path(pdir)
    try:
        c = _checked(pdir, it['id']) if on(pdir) else None
        if c is None or c.problems:
            return None
        if c.today:
            mapdata.check_india()
        W, H, fps = proofclip.size_of(pdir)
        dur = float(it.get('dur') or c.needs_s())
        timeline = load_json(pdir / 'timeline.json') or {}
        words = load_json(pdir / 'transcript' / 'words.json') or []
        lines = load_json(pdir / 'transcript' / 'sentences.json') or []
        at = float(it.get('at') or 0)
        s = scene(c, W, H, dur, lambda say: _said_at(say, at, at + dur, timeline, words, lines), _colours(pdir))
        clip = mapdraw.clip(s, pdir / 'maps', it['id'], W, H, fps, dur + TAIL_S)
    except mapdata.Missing:
        return None
    long = float(probe(str(clip)).get('duration') or 0)
    return {'c': 'map', 'asset': f'map:{pdir.name}/{it["id"]}', 'title': c.words(), 'official': True, 'yours': True, 'z': 99.0, 'score': 1.0,
            'licence': 'a map drawn by EditKaro from the sources named with it', 'video': str(clip), 'in': 0.0, 'out': round(min(long, dur), 3),
            'shot': [0.0, round(long, 3)]}


def why_not(pdir, it):
    """Why a map of the plan is not on screen, in simple words."""
    if not on(pdir):
        return 'maps are off (settings "maps")'
    try:
        c = _checked(pdir, it['id'])
        if c is None:
            return 'it is not in maps.json any more'
        return '; '.join(c.problems) or 'no room next to the pictures around it'
    except mapdata.Missing as e:
        return str(e)


def waiting(pdir, items, placed):
    return [(it, why_not(pdir, it)) for it in items if it.get('type') == 'map' and it.get('id') not in placed and not it.get('dropped')
            and not it.get('removed_by_you')]


def place_lines(pdir, items, timeline):
    """What `broll --place` says about the maps it could not show."""
    from .proofpages import placed_ids
    return [f"NOTE {it['id']}: no map there: {why}" for it, why in waiting(pdir, items, placed_ids(timeline))]


def todo_lines(pdir, items, timeline, shift=0.0):
    from .proofpages import placed_ids
    rows = waiting(pdir, items, placed_ids(timeline))
    return ['## Maps I could not show'] + [f"- [ ] {it['id']} at {fmt_ts(float(it.get('at') or 0) + shift)}, {it.get('what')}: {why}"
                                           for it, why in rows] + [''] if rows else []


def is_map(timeline, v):
    return str(((timeline.get('media') or {}).get(v.get('media')) or {}).get('asset') or '').startswith('map:')


def credit(pdir, it, row):
    """A placed map's row for credits.md, with where each thing of it comes from."""
    c = _checked(pdir, it['id'])
    links = sorted({s for _, s, _ in c.rows if s.startswith('http')}) if c else []
    return {**row, 'title': it.get('what') or 'a map', 'film': None, 'source_time': None, 'url': None,
            'map': {'old': bool(c and any(a.get('old') for a in c.areas)), 'links': links}}


def description_lines(credits):
    """The maps' lines for the video's description: the borders' licence asks for its line."""
    got = [c['map'] for c in credits if c.get('map')]
    links = sorted({u for g in got for u in g['links']})
    return ([CLIO_LINE] if any(g['old'] for g in got) else []) + ([EARTH_LINE] if got else []) + \
        (['Where the places and ways on the maps come from: ' + ', '.join(links)] if links else [])


# ---------------------------------------------------------------- the storyboards and the critic

def sketch(pdir, it, path):
    """The storyboard before B-roll: the map itself, as it will stand at its end (nothing has to be searched for it), or None."""
    if it.get('type') != 'map' or it.get('not_shown'):
        return None
    try:
        c = _checked(pdir, it['id'])
        from .proofclip import size_of
        W, H, _ = size_of(pdir)
        k = 960 / max(W, H)
        return mapdraw.still(scene(c, W, H, float(it.get('dur') or c.needs_s()), None, _colours(pdir)), path, int(W * k) // 2 * 2, int(H * k) // 2 * 2)
    except (mapdata.Missing, AttributeError):
        return None


def beat_words(pdir, v, it):
    """The storyboard's words for a map on V2 (None for any other picture): what it shows, each source, and what is only "about"."""
    if (it or {}).get('type') != 'map':
        return None
    secs = float((v.get('src_out') or 0) - (v.get('src_in') or 0)) or float(it.get('dur') or 0)      # (as long as it really is there)
    if it.get('not_shown'):
        return f"Map {it['id']}: NOT DRAWN: {it['not_shown']} ({secs:.0f} s)."
    try:
        c = _checked(pdir, it['id'])
    except mapdata.Missing as e:
        return f"Map {it['id']}: {it.get('what')} ({e})."
    if c is None:
        return f"Map {it['id']}: {it.get('what')}."
    rows = '; '.join(f'{name}: {src}' + (f' ({told})' if told else '') for name, src, told in c.rows)
    return (f"Map {it['id']}: {c.words()}, full screen, {secs:.0f} s. Where it comes from: {rows}."
            + (' Look at these: ' + '; '.join(c.notes) + '.' if c.notes else ''))


def critic_lines(pdir, timeline):
    """The critic's head: what each map on screen says, and its sources (checked by code)."""
    plan = {it.get('id'): it for it in (load_json(Path(pdir) / 'plan.json', {}) or {}).get('items') or []}
    rows = [(v, plan[v['plan']]) for v in timeline['tracks'].get('V2') or [] if is_map(timeline, v) and v.get('plan') in plan and not v.get('fill')]
    if not rows:
        return []
    out = ['MAPS ON SCREEN (every border, place and way was held against its source by code). Look for what code can\'t see: a name spelled wrong, '
           'a place in the wrong land or in the sea, two names on each other, a year or a name that is not what he says there: `map_wrong`:']
    return out + [f"   {fmt_ts(float(v.get('rec_in') or 0))} {beat_words(pdir, v, it)}" for v, it in rows]


# ---------------------------------------------------------------- the command

def candidates(pdir):
    """What the video could show on a map: the dates and places the reader marked."""
    from . import whenwhere
    lines = {ln['n']: ln.get('text') or '' for ln in load_json(Path(pdir) / 'transcript' / 'sentences.json') or []}
    return [f'  L{n} {t}   | "{lines.get(n, "")[:90]}"' for n, t in sorted(whenwhere.marks(pdir).items())]


def planner_lines(pdir):
    """The B-roll planner's line: where a map already is ([] without one)."""
    if not on(pdir):
        return []
    got = [f"{m['id']} from {(m.get('anchor') or {}).get('line')}" + (f" to {m['until'].get('line') or (m.get('anchor') or {}).get('line')}" if m.get('until') else '')
           + (f" ({m['title']})" if m.get('title') else '') for m in load(pdir) if ID.match(str(m.get('id') or '')) and not m.get('skip')]
    return [f'MAPS (EditKaro draws them itself, full screen; plan no picture on the words they cover): {"; ".join(got)}'] if got else []


def report(pdir, cs):
    bad = 0
    for c in cs:
        a = (c.m.get('anchor') or {}).get('line')
        print(f"{c.id} at {a}: {c.words()}" + (f'  ({c.needs_s():.0f} s)' if not c.problems else ''))
        for name, src, told in c.rows:
            print(f'     {name}: {src}' + (f'  ({told})' if told else ''))
        for p in c.problems:
            print(f'   PROBLEM {p}')
            bad += 1
        for n in c.notes:
            print(f'   NOTE {n}')
    return bad


def find(words, year=None):
    got = mapdata.like(words)
    if not got:
        print(f'no old state with "{words}" in its name (try one word, in English)')
    for name, a, b, n in got:
        one = mapdata.border(name, year) if year else None
        print(f'  {CLIO}{name}   {year_words(a)} to {year_words(b)}, {n} shape{"s" if n != 1 else ""}' + (
            '' if year is None else f"; {year_words(year)}: " + ('no border' if one is None else f"about {year_words(one['about'])}" if one['about'] else 'yes')))


def main():
    ap = argparse.ArgumentParser(prog='run.py map', description='maps for a documentary: borders, places and ways, each with its source')
    ap.add_argument('project', nargs='?')
    ap.add_argument('--check', action='store_true', help='only check maps.json')
    ap.add_argument('--clip', action='store_true', help='the moving clips too, to look at before the storyboard')
    ap.add_argument('--get', action='store_true', help='fetch the map files once (88 MB)')
    ap.add_argument('--from', dest='folder', help='with --get: a folder the files are in already')
    ap.add_argument('--again', action='store_true', help='with --get: fetch them again')
    ap.add_argument('--find', metavar='WORDS', help='old states whose borders are known')
    ap.add_argument('--year', help='with --find: is there a border for this year?')
    a = ap.parse_args()
    if a.get:
        mapdata.get(a.folder, a.again)
        return
    if settings().get('maps', True) is False:
        die('maps are off (settings "maps": false)')
    try:
        if a.find:
            mapdata.need()
            return find(a.find, year_of(a.year))
        if not a.project:
            die('which project? python run.py map <project>   (or --get, --find "Ottoman")')
        pdir = project_dir(a.project)
        if not (pdir / 'maps.json').is_file():
            rows = candidates(pdir)
            print('No maps.json yet. ' + ('What the video says about when and where:' if rows else 'The reader marked no date and no place in this video.'))
            print('\n'.join(rows))
            print('A map is worth it where the viewer must know WHERE: a story that moves, a state that grows, a place he can\'t picture. '
                  'Two or three in 10 minutes. Claude writes output/<project>/maps.json (how: the top of editkaro/maps.py), then this command again.')
            return
        mapdata.need()
        cs = check(pdir, ask=True)
        bad = report(pdir, cs)
        if not a.check:
            from .proofclip import size_of
            W, H, fps = size_of(pdir)
            for c in cs:
                if c.problems:
                    continue
                s = scene(c, W, H, c.needs_s(), None, _colours(pdir))
                k = 1280 / max(W, H)
                print(f"   -> {mapdraw.still(s, pdir / 'maps' / f'{c.id}.png', int(W * k) // 2 * 2, int(H * k) // 2 * 2)}")
                if a.clip:
                    print(f"   -> {mapdraw.clip(s, pdir / 'maps' / 'look', c.id, W, H, rate(fps), c.needs_s())}")
        if bad:
            die(f'{bad} problem(s): a map with one is not drawn')
        print(f'[ok] {len(cs)} map(s). Next: python run.py broll {pdir.name} --check puts them into the plan')
    except mapdata.Missing as e:
        die(str(e))


if __name__ == '__main__':
    main()
