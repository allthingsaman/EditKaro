"""EK-023: the B-roll library sorted like a tree: type (movies and shows, anime, games) -> franchise -> title -> character or
person. A place of a new video looks in its own branch first, then wider.

    python run.py library --tree --dry      what would be sorted where (writes nothing)
    python run.py library --tree            sort what is new (a copy of the library first), then show the tree: how many clips
                                            each branch holds, what has no branch yet, and the thin branches
    python run.py library --tree --undo     take the sorting's labels off again (what you put by hand stays)
    python run.py library --put <source or title> "<title, franchise or type>"     a correction by hand: it always wins

Labels, not folders: one trailer belongs to many characters, and a crossover film sits in both its franchises. The labels are
rows in tables the library had already: a title is_a type and part_of a franchise (subject_links), a source is about a title
(source_subjects), each row with who said it (`by`: tree, plan, you). No clip, moment, use or search is touched: the sorting
counts and compares every table before and after, and puts everything back when anything else changed.

Only what is sure gets a label; the rest is "not sorted yet", is listed, and is always looked at, so a missing label hides
nothing. What is sure:
  - a source whose title names a known title: whole, not as the start of a longer one ("Ramayan 2"), and, for a name that is
    also a character's or a plain word, with its year, on its own between bars, or beside a person of that film;
  - a TMDB picture, by the film's number in its name (its words may lie: another film of that name); a franchise named in
    the source's title ("Star Wars", "MCU");
  - a title's branch from the plan, TMDB (one film or show of that name and year: its shared film world by its keyword, its
    collection), Wikidata (also games: its series), or from you.
Not used: the film kept with a source when it was found. That is the film of the VIDEO it was searched for, not of the clip.
What code can't be sure of ("Hanuman burns Lanka, the last episode") is read by a helper, once: sorttitles.py (EK-031, `library
--sort-titles`), its labels by 'read'. This sorting never touches them.

TMDB's answers are kept with their date, at most assets.TMDB_DAYS (its terms), then asked again. Settings "library_tree": false
= no branch is used and nothing is sorted, as before.
"""
import datetime
import functools
import hashlib
import json
import re
import shutil
import threading
import time
import urllib.error
from collections import Counter, defaultdict

from .common import DATA, settings

FRANCHISES_FILE = DATA / 'franchises.txt'
TYPES = {'type:movies': 'Movies and shows', 'type:anime': 'Anime', 'type:games': 'Games'}
NONE = 'type:none'                 # "--put <source> none": it belongs to no film, anime or game (by hand)
MEDIA = {'movie': 'type:movies', 'movies': 'type:movies', 'film': 'type:movies', 'films': 'type:movies', 'show': 'type:movies',
         'shows': 'type:movies', 'series': 'type:movies', 'movies and shows': 'type:movies', 'anime': 'type:anime',
         'game': 'type:games', 'games': 'type:games', 'video game': 'type:games'}
BRANCH_KINDS = ('film', 'franchise', 'type')
CORE_LEFT_OUT = ('subjects', 'subject_links', 'source_subjects', 'meta', 'title_reads')     # the only tables the sorting writes in
READ = 'read'                      # EK-031: a label a helper read out of the title and the moments' words (sorttitles.py)
ASK_AGAIN_DAYS = 30                # a title nobody could sort is asked again after this
AT_ONCE = 4                        # TMDB questions at the same time
TRIES = 12                         # some networks drop TMDB's address every second time
FAMOUS = 100                       # a film only a source's title names ("Ramayan (1987)") counts when this many people rated it
IN_AN_EDIT_S = 25                  # new titles of a plan are looked up for at most this long; the rest next time
SHOWN_TITLES, SHOWN_PEOPLE, SHOWN_UNSORTED, SHOWN_THIN = 14, 5, 12, 15
WIKIDATA = 'https://www.wikidata.org/w/api.php'
WIKIDATA_GAP_S = 1.0               # it says "too many" after about ten quick questions: one at a time, this far apart
OFFLINE_AFTER = 3                  # this many titles without any answer at all: no internet, the rest is asked next time
FROM_NAMES = {'tmdb': 'TMDB', 'wikidata': 'Wikidata', 'you': 'you', 'plan': 'a plan', 'library': 'the library', READ: 'a reading of the titles'}


class SortError(RuntimeError):
    """Something other than the labels changed while sorting: everything was put back."""


class Unreachable(RuntimeError):
    """A service did not answer: asked again next time (never kept as "not found")."""


def on():
    """settings "library_tree" (default on): false = every place searches the whole library at once, as before EK-023."""
    return settings().get('library_tree', True) is not False


def _today():
    return datetime.date.today().isoformat()


def _norm(s):
    from .assets import _norm as n
    return n(s)


def _slug(s):
    from .libraryfirst import _slug as f
    return f(s)


def _json(raw):
    try:
        x = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    return x if isinstance(x, dict) else {}


def _days_old(day):
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(str(day)[:10])).days
    except ValueError:
        return 10 ** 6


def expired(note):
    """A TMDB answer older than its terms allow (it is asked again, and not used meanwhile)."""
    from .assets import TMDB_DAYS
    return note.get('from') == 'tmdb' and _days_old(note.get('asked')) > TMDB_DAYS


# ---------------------------------------------------------------- the names of franchises

@functools.lru_cache(maxsize=4)
def _franchise_lines(stamp):
    names, short = {}, {}
    try:
        lines = FRANCHISES_FILE.read_text(encoding='utf-8').splitlines()
    except OSError:
        return names, short
    for raw in lines:
        parts = [p.strip() for p in raw.split('=') if p.strip()] if not raw.strip().startswith('#') else []
        for p in parts:
            names[_norm(p)] = parts[0]
            short[p] = parts[0]
    return names, short


def known_franchises():
    """({a name, normalised: the franchise's own name}, {a name as written: the same}) from data/franchises.txt."""
    try:
        stamp = FRANCHISES_FILE.stat().st_mtime
    except OSError:
        stamp = None
    return _franchise_lines((str(FRANCHISES_FILE), stamp))


def franchise_name(name):
    """One name for one franchise: "Ramayan Collection", "Ramayan (film series)" and "the Ramayan franchise" are "Ramayan"."""
    s = ' '.join(str(name or '').split())
    known = known_franchises()[0]
    if _norm(s) in known:
        return known[_norm(s)]
    s = re.sub(r'\s*\((?:film|video game|game|television|tv|anime|media)?\s*(?:series|franchise)\)$', '', s, flags=re.I)
    s = re.sub(r'^the\s+(.+?)\s+franchise$', r'\1', s, flags=re.I)
    s = re.sub(r'\s+(?:collection|franchise|film series)$', '', s, flags=re.I)
    return known.get(_norm(s), s)


def franchise_id(name):
    """One id for one franchise ("The Ramayan Collection" and "Ramayan" are the same)."""
    return 'franchise:' + _slug(re.sub(r'^the\s+(?=\S)', '', franchise_name(name), flags=re.I))


def franchises_named(title):
    """The franchises of data/franchises.txt that a title's own name holds (names of two words or more)."""
    t = f' {_norm(title)} '
    return [{'name': n, 'level': 'series'} for n in dict.fromkeys(own for name, own in known_franchises()[0].items()
                                                                  if ' ' in name and f' {name} ' in t)]


UNIVERSE = re.compile(r'\b(?:cinematic|extended|animated|movie|spy|cop|comedy) universe\b|\buniverse \(\w+\)$')


def universe_of(keyword):
    """A TMDB keyword that names a shared film world -> its name, else None ("parallel universe" is no franchise)."""
    k = ' '.join(str(keyword or '').lower().split())
    known = known_franchises()[0]
    if _norm(k) in known:
        return known[_norm(k)]
    if not UNIVERSE.search(k):
        return None
    return re.sub(r'\s*\(\w+\)$', '', re.sub(r'^the ', '', k)).title()


# ---------------------------------------------------------------- the questions (TMDB, Wikidata)

def _ask(url, params, timeout=8):
    from . import assets
    if assets._no_net_in_tests():
        raise Unreachable('no internet in the tests')
    return json.loads(assets._get(url, params, timeout=timeout))


def tmdb(path, **params):
    """TMDB's answer to one question, tried again at both its addresses. Unreachable when it never answers or there is no
    key; {} when it does not know."""
    from . import assets
    key = assets.key_of('tmdb')
    if not key:
        raise Unreachable('no TMDB key')
    for n in range(TRIES):
        try:
            return _ask(assets.TMDB_API[n % len(assets.TMDB_API)] + path, {'api_key': key, **params})
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            if e.code in (401, 403):
                raise Unreachable('TMDB did not accept the key')
            time.sleep(1.0 if e.code == 429 else 0.2)
        except Unreachable:
            raise
        except Exception:
            time.sleep(0.2)
    raise Unreachable('TMDB did not answer')


_wikidata_turn, _wikidata_last = threading.Lock(), [0.0]


def wikidata(**params):
    """Wikidata's answer to one question: one at a time, a second apart; when it says "too many", its own pause (Retry-After)
    is kept, once."""
    with _wikidata_turn:
        return _wikidata(params)


def _wikidata(params):
    from . import assets
    for again in (False, True):
        if not assets._no_net_in_tests():
            time.sleep(max(0.0, _wikidata_last[0] + WIKIDATA_GAP_S - time.time()))
        _wikidata_last[0] = time.time()
        try:
            got = _ask(WIKIDATA, {'format': 'json', **params}, timeout=15)
            if got.get('error'):                     # (it says so with a page that opens fine: never "nobody knows it")
                raise Unreachable(f"Wikidata: {got['error'].get('code')}")
            return got
        except urllib.error.HTTPError as e:
            wait = re.sub(r'\D', '', str((e.headers or {}).get('Retry-After') or '')) or '5'
            if e.code != 429 or again or int(wait) > 30:
                raise Unreachable(f'Wikidata: {e.code}')
            time.sleep(int(wait))
        except Unreachable:
            raise
        except Exception as e:
            raise Unreachable(f'Wikidata: {type(e).__name__}')


def _year(text):
    m = re.match(r'(\d{4})', str(text or ''))
    return int(m[1]) if m else None


def _claims(entity, prop):
    out = []
    for c in (entity.get('claims') or {}).get(prop) or []:
        v = ((c.get('mainsnak') or {}).get('datavalue') or {}).get('value')
        out.append(v.get('id') or v.get('time') if isinstance(v, dict) else v)
    return [x for x in out if x]


def _label(entity, what='labels'):
    """Its English name; for a name that is the same in every language Wikidata only keeps the one for all ("mul")."""
    x = (entity or {}).get(what) or {}
    return (x.get('en') or x.get('mul') or {}).get('value')


def _wikidata_franchises(entity):
    """The franchise(s) a film, show or game belongs to: "media franchise", else "part of the series"."""
    ids = _claims(entity, 'P8345') or _claims(entity, 'P179')
    if not ids:
        return []
    got = wikidata(action='wbgetentities', ids='|'.join(dict.fromkeys(ids[:4])), props='labels', languages='en|mul').get('entities') or {}
    return [{'name': franchise_name(_label(e)), 'level': 'series'} for e in got.values() if _label(e)]


def _same_name(a, b):
    return bool(_norm(a)) and _norm(a) == _norm(b)


def ask_tmdb(title, year=None, people=(), votes=0):
    """A film's or a show's branch from TMDB -> an answer, or {'why'} when it is not sure (nothing of that name and year, or
    more than one: then the one with these people in it). A year inside a show's run counts ("season 2, 2023" of a show from
    2021). Without a year a name that is a whole franchise's ("Star Wars") is the franchise, not its first film."""
    hits = []
    if not year:
        for c in tmdb('/search/collection', query=title).get('results') or []:
            if _norm(re.sub(r'\s+collection$', '', str(c.get('name') or ''), flags=re.I)) == _norm(title):
                return {'type': 'type:movies', 'franchises': [{'name': franchise_name(c['name']), 'level': 'collection'}],
                        'title': title, 'year': None, 'id': f"collection/{c.get('id')}", 'from': 'tmdb'}
    movies = tmdb('/search/movie', query=title, **({'year': year} if year else {})).get('results') or []
    shows = tmdb('/search/tv', query=title).get('results') or []
    for kind, h in [('movie', x) for x in movies] + [('tv', x) for x in shows]:
        hits.append({'kind': kind, 'id': h.get('id'), 'names': [h.get('title') or h.get('name'), h.get('original_title') or
                     h.get('original_name')], 'year': _year(h.get('release_date') or h.get('first_air_date')),
                     'votes': h.get('vote_count') or 0})
    same = [h for h in hits if any(_same_name(n, title) for n in h['names'])]
    details = {}

    def detail(h):
        k = f"{h['kind']}/{h['id']}"
        if k not in details:
            details[k] = tmdb('/' + k, append_to_response='keywords,external_ids,credits')
        return details[k]
    if year:
        fits = [h for h in same if h['year'] == year] or [h for h in same if h['year'] and abs(h['year'] - year) == 1]
        if not fits:
            fits = [h for h in same if h['kind'] == 'tv' and h['year'] and h['year'] < year
                    <= (_year(detail(h).get('last_air_date')) or 0)]
        if not fits:                                 # "Ramayana" (2026) is "Ramayana: Part 1": the start of one title only
            fits = [h for h in hits if h['year'] == year and any(
                _norm(n).startswith(_norm(title) + ' ') and re.match(r'\s*[:\-]', str(n)[len(title):]) for n in h['names'] if n)]
    else:
        fits = same
    if votes:
        fits = [h for h in fits if h['votes'] >= votes]
    want = {_norm(p) for p in people} - {''}
    if 1 < len(fits) <= 4 and want:                  # two films of one name and year: the one his actor is in
        fits = [h for h in fits if want & {_norm(c.get('name')) for c in (detail(h).get('credits') or {}).get('cast') or []}] or fits
    if len(fits) == 1:
        h = fits[0]
        return {**_from_details(h, detail(h)), 'from': 'tmdb'}
    return {'why': f'{len(fits)} films or shows have this name' if fits else 'TMDB has no such film or show', 'from': 'tmdb'}


def _from_details(h, d):
    kw = [k.get('name') for k in (d.get('keywords') or {}).get('keywords') or (d.get('keywords') or {}).get('results') or []]
    fr = [{'name': u, 'level': 'universe'} for u in dict.fromkeys(universe_of(k) for k in kw) if u]
    coll = (d.get('belongs_to_collection') or {}).get('name')
    if coll:
        fr.append({'name': franchise_name(coll), 'level': 'collection'})
    genres = {g.get('name') for g in d.get('genres') or []}
    anime = 'anime' in kw or ('Animation' in genres and d.get('original_language') == 'ja')
    if not fr:                                       # "Rogue One: A Star Wars Story": its own name says it
        fr = franchises_named(d.get('title') or d.get('name') or '')
    qid, half = (d.get('external_ids') or {}).get('wikidata_id'), False
    if not fr and qid:                               # no world and no collection: Wikidata may know its franchise
        try:
            e = (wikidata(action='wbgetentities', ids=qid, props='claims').get('entities') or {}).get(qid) or {}
            fr = _wikidata_franchises(e)
        except Unreachable:
            half = True                              # (its type is known, its franchise is asked again next time)
    return {**({'half': True} if half else {}), 'type': 'type:anime' if anime else 'type:movies', 'franchises': _once(fr),
            'title': d.get('title') or d.get('name') or h['names'][0], 'year': h['year'],
            'last': _year(d.get('last_air_date')) if h['kind'] == 'tv' else None, 'id': f"{h['kind']}/{h['id']}",
            'cast': [(c.get('name'), c.get('character') or '') for c in (d.get('credits') or {}).get('cast') or []
                     if c.get('name')][:60]}


def _once(franchises):
    out = {}
    for f in franchises:
        out.setdefault(franchise_id(f['name']), f)
    return list(out.values())


def _wikidata_type(description):
    d = str(description or '').lower()
    if 'soundtrack' in d or 'episode' in d or 'song' in d or 'unreleased' in d or 'abandoned' in d:
        return None
    if re.search(r'\bvideo games?\b', d):
        return 'type:games'
    if re.search(r'\banime\b', d):
        return 'type:anime'
    return 'type:movies' if re.search(r'\b(film|(television|tv|web) (mini)?-?series|miniseries|documentary)\b', d) else None


BY_NUMBER = re.compile(r'movie/\d+')


def by_number(key):
    """EK-031: a film by TMDB's own number ("movie/11"), for the pictures that came from TMDB: from TMDB, else from Wikidata,
    which keeps that number too (no key needed)."""
    n = key.split('/')[1]
    try:
        d = tmdb('/' + key, append_to_response='keywords,external_ids,credits')
        if d.get('title'):
            h = {'kind': 'movie', 'id': int(n), 'names': [d['title']], 'year': _year(d.get('release_date'))}
            return {**_from_details(h, d), 'from': 'tmdb', 'side': True}
        first = {'why': f'TMDB has no film number {n} any more', 'from': 'tmdb'}
    except Unreachable as e:
        first = e
    found = (wikidata(action='query', list='search', srsearch=f'haswbstatement:P4947={n}', srlimit=2).get('query') or {}).get('search') or []
    qid = found[0].get('title') if len(found) == 1 else None
    e = (wikidata(action='wbgetentities', ids=qid, props='labels|descriptions|claims', languages='en|mul').get('entities') or {}).get(qid) or {} \
        if qid else {}
    name = _label(e)
    kind = _wikidata_type(_label(e, 'descriptions')) if name else None
    if not kind:
        if isinstance(first, Unreachable):
            raise first
        return first
    years = [int(y[1:5]) for y in _claims(e, 'P577') if re.match(r'[+-]\d{4}', str(y))]
    return {'type': kind, 'franchises': _once(_wikidata_franchises(e)), 'title': name, 'year': min(years) if years else None,
            'id': key, 'from': 'wikidata', 'side': True}


def ask_wikidata(title, year=None, medium=None):
    """A title's branch from Wikidata, mostly for games: exactly one film, show, anime or game of that name (and year)."""
    got = wikidata(action='wbsearchentities', search=title, language='en', type='item', limit=10).get('search') or []
    named = [x for x in got if _same_name(x.get('label'), title) or _same_name((x.get('match') or {}).get('text'), title)]
    named = [(x, t) for x in named if (t := _wikidata_type(x.get('description'))) and (not medium or t == medium)]
    if not named:
        return {'why': 'nobody knows a film, show or game of this name', 'from': 'wikidata'}
    ents = wikidata(action='wbgetentities', ids='|'.join(x['id'] for x, _ in named), props='claims').get('entities') or {}
    rows = []
    for x, t in named:
        e = ents.get(x['id']) or {}
        years = [int(y[1:5]) for y in _claims(e, 'P577') + _claims(e, 'P580') if re.match(r'[+-]\d{4}', str(y))]
        series = bool(re.search(r'\b(series|franchise)\b', str(x.get('description')).lower())) and t != 'type:movies'
        rows.append({'id': x['id'], 'type': t, 'year': min(years) if years else None, 'series': series, 'e': e})
    if year:
        fits = [r for r in rows if r['year'] == year] or [r for r in rows if r['year'] and abs(r['year'] - year) == 1]
    else:                                            # no year: one thing of this name, or a series and its first one
        fits = [r for r in rows if not r['series']] or rows
        if len({r['type'] for r in rows}) > 1:
            return {'why': 'a film, a show or a game: more than one has this name', 'from': 'wikidata'}
    if len(fits) != 1:
        return {'why': f'{len(fits)} films, shows or games have this name' if fits else 'none of this name from that year',
                'from': 'wikidata'}
    r = fits[0]
    fr = [{'name': franchise_name(title), 'level': 'series'}] if r['series'] else _wikidata_franchises(r['e'])
    return {'type': r['type'], 'franchises': _once(fr), 'title': title, 'year': r['year'] if not r['series'] else None,
            'id': r['id'], 'from': 'wikidata'}


def branch_of(title, year=None, medium=None, people=(), votes=0):
    """Where a title belongs: {'type', 'franchises': [{'name', 'level'}], 'title', 'year', 'id', 'from'}, two franchises for a
    crossover; or {'why'} when nobody is sure. TMDB first, then Wikidata (a game: Wikidata alone). Unreachable: asked again."""
    first = None
    if BY_NUMBER.fullmatch(title):
        return by_number(title)
    if medium != 'type:games':
        try:
            first = ask_tmdb(title, year, people, votes)
        except Unreachable as e:
            first = e
        if isinstance(first, dict) and first.get('type'):
            if medium and first['type'] != medium:
                first = {'why': f"the plan says {TYPES[medium]}, TMDB says {TYPES[first['type']]}", 'from': 'tmdb'}
            return first
    if isinstance(first, dict) and (votes or re.match(r'\d', first.get('why') or '')):
        return first                                 # (more than one of this name: Wikidata would not know which either)
    second = ask_wikidata(title, year, medium)
    if second.get('type') or not isinstance(first, Unreachable):
        return second
    raise first                                      # Wikidata does not know it, and TMDB could not be asked


# ---------------------------------------------------------------- the tree as it is kept

class Tree:
    """The branches as the library holds them, read once: titles with their type and franchises, what each source is about,
    the versions of the characters."""

    def __init__(self, con):
        cols = {r[1] for r in con.execute('PRAGMA table_info(subject_links)')}
        by = 'by' if 'by' in cols else "NULL"
        self.titles, self.names, self.notes, self.people = {}, {}, {}, {}
        for sid, kind, name, aliases, note in con.execute('SELECT id, kind, name, aliases, note FROM subjects ORDER BY rowid'):
            self._subject(sid, kind, name, json.loads(aliases or '[]'), _json(note))
        self.links = {(a, how, b): w for a, how, b, w in con.execute(f'SELECT a, how, b, {by} FROM subject_links')}
        self.labels = defaultdict(dict)
        for src, sub, w in con.execute(f'SELECT source, subject, {by} FROM source_subjects'):
            if sub.split(':', 1)[0] in BRANCH_KINDS:
                self.labels[src][sub] = w
        self._again()

    def _subject(self, sid, kind, name, aliases, note):
        self.names[sid], self.notes[sid] = name, note
        if kind == 'film':
            m = re.fullmatch(r'(.+?)\s*\((\d{4})\)', name)
            self.titles[sid] = {'id': sid, 'title': m[1] if m else name, 'year': int(m[2]) if m else None,
                                'aliases': aliases, 'note': note}
        elif kind in ('person', 'character'):
            self.people[sid] = {'id': sid, 'kind': kind, 'name': name, 'aliases': aliases}

    def add(self, subs, links):
        """A plan's people, titles and links, in memory (a dry run)."""
        for sid, (kind, name, aliases) in subs.items():
            if sid not in self.names:
                self._subject(sid, kind, name, aliases, {})
        for ln in links:
            self.links.setdefault(ln, 'plan')
        self._again()

    def is_whole(self, sid):
        """A "title" that is a whole franchise's name ("Ramayan", no year, a film series of that name)."""
        return str(self.titles.get(sid, {}).get('note', {}).get('id') or '').startswith('collection/')

    def _again(self):
        by_id = {}
        self.same = {}                               # two rows of one show ("season 1", "season 2") are one title: the row
        for sid, t in self.titles.items():           # with the show's own year stands for it
            key = t['note'].get('id')
            if key and not str(key).startswith('collection/') and (key not in by_id or t['year'] == t['note'].get('year')
                                                                   != self.titles[by_id[key]]['year']):
                by_id[key] = sid
        for sid, t in self.titles.items():
            self.same[sid] = by_id.get(t['note'].get('id'), sid)
        self.part_of, self.is_a, self.versions = defaultdict(set), defaultdict(set), defaultdict(dict)
        stale = {sid for sid, t in self.titles.items() if expired(t['note'])}
        in_, played = defaultdict(set), defaultdict(set)
        for (a, how, b), w in self.links.items():
            if how in ('part_of', 'is_a') and not (w == 'tree' and a in stale):
                (self.part_of if how == 'part_of' else self.is_a)[self.same.get(a, a)].add(b)
            elif how == 'in' and a.startswith('version:'):
                in_[a].add(self.same.get(b, b))
            elif how == 'played_by' and a.startswith('version:'):
                played[a].add(b)
        for (a, how, b) in self.links:
            if how == 'version_of':
                self.versions[b][a] = {'titles': in_[a], 'actors': played[a]}
        self._branches = {}

    # ---- a title's and a source's branch

    def upward(self, ids):
        """(titles, franchises, types) of these labels, each title with the franchises and the type it belongs to."""
        titles = {self.same.get(i, i) for i in ids if i in self.titles}
        fr = {i for i in ids if i.startswith('franchise:')}
        types = {i for i in ids if i in TYPES}
        for t in titles:
            fr |= self.part_of.get(t, set())
            types |= self.is_a.get(t, set()) & set(TYPES)
        for f in list(fr):
            if not titles:                           # a source that only names the franchise: its type, when it has just one
                kinds = {x for t, fs in self.part_of.items() if f in fs for x in self.is_a.get(t, ())}
                types |= kinds if len(kinds) == 1 else set()
        return frozenset(titles), frozenset(fr), frozenset(types)

    def branch(self, aid):
        """A source's branch, or None when it is not sorted yet."""
        if aid not in self._branches:
            ids = [i for i in self.labels.get(aid, ()) if i != NONE]
            self._branches[aid] = self.upward(ids) if ids else None
        return self._branches[aid]

    def find_title(self, title, year=None, medium=None):
        """The library's title for a name and year -> its id, or None. Without a year: only when just one title has the name."""
        ids = {self.same[sid] for sid, t in self.titles.items()
               if any(_same_name(a, title) for a in (t['title'], _base_title(t['title']), *t['aliases']))
               and (not year or not t['year'] or t['year'] == year or (t['note'].get('last') and
                    t['note'].get('year', 0) <= year <= t['note']['last']))
               and (not medium or not self.is_a.get(self.same[sid]) or medium in self.is_a[self.same[sid]])}
        if year and len(ids) > 1:
            ids = {i for i in ids if self.titles[i]['year'] == year} or ids
        return ids.pop() if len(ids) == 1 else None

    def place(self, item):
        """The branch of a place of a plan: {'titles', 'franchises', 'types', 'character', 'actor'}, or None when it names no
        title (then every version of the character may be used)."""
        from .broll import who_of
        from .libraryfirst import place_film
        title, year = place_film(item)
        if not title:
            return None
        subj = item.get('subject') or {}
        medium = MEDIA.get(str(subj.get('medium') or '').strip().lower())
        sid = self.find_title(title, year, medium)
        titles, fr, types = self.upward([sid]) if sid else (frozenset(), frozenset(), frozenset())
        ch, actor = who_of(item)
        return {'titles': titles, 'franchises': fr, 'types': types | ({medium} if medium else set()),
                'character': f'character:{_slug(ch)}' if ch else None, 'actor': f'person:{_slug(actor)}' if actor else None}

    # ---- how far a source is from a place

    def tier(self, place, aid):
        """0 the same title, 1 the same franchise, 2 another franchise or type; None: nobody can tell (not sorted, only a
        franchise's name in its title and not this one: it may be a crossover, or a place that names no title)."""
        b = self.branch(aid)
        if b is None or not place or not (place['titles'] or place['types']):
            return None
        titles, fr, types = b
        if titles & place['titles']:
            return 0
        if fr & place['franchises']:
            return 0 if any(self.is_whole(t) for t in place['titles']) else 1       # (the place names the whole franchise)
        if titles:
            return 2 if not place['titles'] or all(self._differ(a, p) for a in titles for p in place['titles']) else None
        return 2 if 'you' in self.labels.get(aid, {}).values() else None

    def _differ(self, a, b):
        """Two titles that are surely not one: another name, or another year and no show that ran in both."""
        x, y = self.titles[a], self.titles[b]
        if self.is_whole(a) or self.is_whole(b):
            return False
        if not _same_name(_base_title(x['title']), _base_title(y['title'])):
            return True
        if _base_title(x['title']) != x['title'] or _base_title(y['title']) != y['title']:
            return False                             # ("Ramayan, season 2": one show, its year is the season's)
        (a0, a1), (b0, b1) = (((t['note'].get('year') or t['year'] or 0), t['note'].get('last') or t['note'].get('year') or t['year'] or 9999)
                              for t in (x, y))
        return bool(x['year'] and y['year']) and max(a0 - b1, b0 - a1) > 1

    def another_title(self, place, aid):
        """This source is surely of another title than the place names (another name, or another year)."""
        b, far = self.branch(aid), self.tier(place, aid)
        return bool(b and b[0] and place and place['titles']) and (
            far == 2 or far == 1 and all(self._differ(a, p) for a in b[0] for p in place['titles']))

    def other_version(self, place, aid):
        """Why this source shows another version of the place's character ('' when it doesn't, or nobody can tell): the
        place names a title, and the source is surely of another type (the game, not the film), or surely of the same
        character played by somebody else."""
        b = self.branch(aid)
        if b is None or not place or not (place['titles'] or place['types']):
            return ''
        titles, _fr, types = b
        if titles & place['titles']:
            return ''
        if types and place['types'] and not types & place['types']:
            return f'from {TYPES[sorted(types)[0]].lower()}'
        ch = place['character']
        if not titles or not ch or ch not in self.versions or not self.another_title(place, aid):
            return ''
        if place['actor'] and any(place['actor'] in (self.titles[t]['note'].get('cast') or []) for t in titles):
            return ''                                # (his own actor is in that film too)
        mine, others = set(), {}
        for v in self.versions[ch].values():
            if (place['actor'] in v['actors']) if place['actor'] and v['actors'] else (v['titles'] & place['titles']):
                mine |= v['titles']
            elif v['actors'] and v['titles']:        # (a version nobody knows the actor of is never called another one)
                for t in v['titles']:
                    others.setdefault(t, v)
        if mine and not titles & mine and all(t in others for t in titles):
            v = others[sorted(titles)[0]]
            return 'with ' + ', '.join(sorted(self.names.get(p, p) for p in v['actors']))
        return ''

    def words(self, aid):
        """A source's branch in words: "Movies and shows > Ramayan stories > Ramayan (1987)"."""
        b = self.branch(aid)
        if b is None:
            return ''
        titles, fr, types = b
        top = sorted(fr, key=lambda f: (LEVELS.index(self.notes.get(f, {}).get('level') or 'series'), f))[:2]
        return ' > '.join(x for x in (' + '.join(TYPES[t] for t in sorted(types)), ' + '.join(self.names.get(f, f) for f in top),
                                      ' + '.join(self.names.get(t, t) for t in sorted(titles)[:2])) if x)

    def said(self, place, aid):
        """The judge's words about a source's branch: "of Ramayan (1987)", or that it comes from another franchise."""
        k, b = self.tier(place, aid), self.branch(aid)
        if b is None:
            return ''
        name = ' + '.join(self.names.get(t, t) for t in sorted(b[0])[:2]) or ' + '.join(self.names.get(f, f) for f in sorted(b[1])[:2])
        if k == 2 and name:
            return f'ANOTHER {"FRANCHISE" if b[1] and place["franchises"] else "TITLE"} than this place asks for: {name}'
        return f'of {name}' if name else ''


LEVELS = ('universe', 'series', 'collection')


# ---------------------------------------------------------------- what a source's title names, surely

YEAR = re.compile(r'\b(19[2-9]\d|20[0-4]\d)\b')
TOKEN = re.compile(r'[^\W_]+|&')
SEGMENT = re.compile(r'\s*[|｜•·]\s*|\s+[-–—]+\s+|[()\[\]{}"“”]|:\s')
GAME_WORDS = {'gameplay', 'walkthrough', 'playthrough', 'cutscene', 'cutscenes', 'ps4', 'ps5', 'xbox', 'videogame', 'fortnite',
              'minecraft', 'roblox', 'dlc'}
ANOTHER_THING = GAME_WORDS | {'lego', 'cartoon', 'animated', 'animation', 'comic', 'comics', 'toy', 'toys', 'parody', 'anime'}
FILLER = {'marvel', 'studios', 'studio', 's', 'the', 'official', 'trailer', 'trailers', 'teaser', 'clip', 'clips', 'movie', 'film',
          'movies', 'series', 'show', 'scene', 'scenes', 'hd', 'uhd', 'hdr', 'imax', 'tv', 'season', 'episode', 'ep', 'final', 'new',
          'full', 'hindi', 'english', 'in', 'on', 'of', 'from', 'disney', 'plus', 'netflix', 'prime', 'video', 'hbo', 'original', 'web',
          'finale', 'part', 'bluray', 'blu', 'ray', 'remastered', 'song', 'songs', 'featurette', 'bts', 'blooper', 'bloopers'}
SHOWN_AS_TITLE = {'official', 'trailer', 'teaser', 'season', 'episode', 'series', 'finale', 'featurette'}
OWN_S = re.compile(r"[’']\s?s\b", re.I)
LONGER_NUMBER = re.compile(r"^\W{0,3}(?:(?:part|vol|volume|chapter)\b|(?:\d{1,2}|ii|iii|iv|v|vi|vii|viii|ix)\b(?![:.%/]\d))", re.I)
LONGER_WORDS = re.compile(r"^(?:\s*:\s*(?!official|trailer|teaser|season|episode|scene|clip|the movie)[^\W_]|\s*(?:&|and|x|vs\.?|v)\s)", re.I)


def _toks(text):
    """[(word, start, end)] of a text, spelled as names are compared ("Dr." is "doctor")."""
    out = []
    for m in TOKEN.finditer(text or ''):
        for w in _norm(m.group()).split():
            out.append(('doctor' if w == 'dr' else w, m.start(), m.end()))
    return out


def _joined(name):
    return ''.join(w for w, _, _ in _toks(name))


def _spans(toks, want):
    """Where these words stand in a text, written together or not ("Spider-Man", "Spiderman"): [(first, last word)]."""
    out = []
    for i in range(len(toks)):
        got = ''
        for j in range(i, len(toks)):
            got += toks[j][0]
            if len(got) >= len(want):
                if got == want:
                    out.append((i, j))
                break
            if not want.startswith(got):
                break
    return out


def clean_title(title):
    """A GIF site's own words around its title taken off."""
    t = re.sub(r'^\s*(?:GIF|post) on \w+\s*:\s*', '', title or '')
    t = re.sub(r'\s*\(by [^()]*\)\s*$', '', t)
    return re.sub(r'\bGIF by .*$', '', t)


class Namer:
    """The known titles and franchises, ready to be found in a source's title. Only sure names count."""

    def __init__(self, tree):
        self.tree = tree
        people = {_joined(n) for p in tree.people.values() for n in [p['name']] + p['aliases']} - {''}
        self.entries = []
        # EK-031: a title that only came in with a picture's number or a helper's reading, and is in no plan yet: a short name of it
        # ("X-Men", "Flowers") counts only with its year, so one more title never moves other clips
        named = {x for (a, _how, b), w in tree.links.items() if w not in ('tree', READ) for x in (a, b)}
        side = {sid for sid, t in tree.titles.items() if t['note'].get('side') and sid not in named}
        for sid, t in tree.titles.items():
            note = t['note']
            names = {t['title'], *t['aliases'], *([note['title']] if note.get('title') else [])}
            for name in names:
                words = [w for w, _, _ in _toks(name)]
                the = words[:1] == ['the'] and len(words) > 1
                words = words[1:] if the else words
                joined = ''.join(words)
                if len(joined) < 3:
                    continue
                self.entries.append({'sid': tree.same[sid], 'want': joined, 'the': the, 'own_s': bool(OWN_S.search(name)), 'side': sid in side,
                                     'year': t['year'] or note.get('year'),
                                     'last': note.get('last'), 'hero': joined in people or bool(note.get('hero')),
                                     'plain': len(words) <= 2 or joined in people, 'types': tree.is_a.get(tree.same[sid], set())})
        self.entries.sort(key=lambda e: -len(e['want']))
        self.by_picture = {str(t['note']['id']).split('/')[1]: tree.same[sid] for sid, t in tree.titles.items()
                           if str(t['note'].get('id') or '').startswith('movie/')}
        self.franchises = []
        for name, own in known_franchises()[1].items():                  # the short forms, as written ("MCU")
            if franchise_id(own) in tree.names:
                self.franchises.append((name if len(name) <= 5 and name.isupper() else None, _joined(name), franchise_id(own), True))
        for fid, name in tree.names.items():
            if fid.startswith('franchise:') and len(_norm(name).split()) > 1 and _joined(name) not in people \
                    and not tree.notes.get(fid, {}).get('hero'):
                self.franchises.append((None, _joined(name), fid, tree.notes.get(fid, {}).get('level') == 'universe'))
        self.companions = defaultdict(set)                                 # title -> the people and characters in it
        for (a, how, b) in tree.links:
            if how == 'in' and a in tree.people and b in tree.titles:
                self.companions[tree.same[b]].add(_joined(tree.people[a]['name']))
        for sid, t in tree.titles.items():
            for p in t['note'].get('cast') or []:
                if p in tree.people:
                    self.companions[tree.same[sid]].add(_joined(tree.people[p]['name']))

    def titles_in(self, text):
        """{title id: why} of the titles this text surely names."""
        from . import assets
        text = clean_title(text)
        toks = _toks(text)
        whole = ''.join(w for w, _, _ in toks)
        words = {w for w, _, _ in toks}
        taken, found, groups = [], {}, {}
        for e in self.entries:
            if e['want'] in whole:
                for i, j in _spans(toks, e['want']):
                    groups.setdefault((i, j), []).append(e)
        for (i, j), es in sorted(groups.items(), key=lambda kv: (-(toks[kv[0][1]][2] - toks[kv[0][0]][1]), kv[0])):
            if any(i <= b and a <= j for a, b in taken):       # inside a longer title that is named here
                continue
            taken.append((i, j))
            sure = {}
            for e in es:
                why = self._sure(text, toks, words, i, j, e)
                if why and (e['sid'] not in sure or why == 'year'):
                    sure[e['sid']] = why
            if len(sure) > 1:                                  # two of one name: only the year tells them apart
                sure = {s: w for s, w in sure.items() if w == 'year'}
            elif sure and len({e['sid'] for e in es if not e['side'] or e['sid'] in sure}) > 1 and 'year' not in sure.values():
                sure = {}
            if len(sure) == 1:
                found.update(sure)
        if not found and assets.DEVANAGARI.search(text):       # a title in Hindi letters: by its sound, with the year
            years = {int(y) for y in YEAR.findall(text)}
            for e in self.entries:
                t = self.tree.titles[e['sid']]
                if e['year'] in years and assets._names_by_sound(text, t['title']):
                    found[e['sid']] = 'year'
        return found

    def _sure(self, text, toks, words, i, j, e):
        """Why this name in this text is surely this title ('' when it is not sure)."""
        start, end = toks[i][1], toks[j][2]
        years = [int(m[1]) for m in YEAR.finditer(text) if not start <= m.start() < end]
        year, last = e['year'], e['last'] or e['year']
        exact = bool(year) and any(year <= y <= last for y in years)
        if years and year and not exact and not any(abs(y - year) <= 1 for y in years):
            return ''                                          # another year in it: a remake, an older film
        other = words & ANOTHER_THING - {w for k in range(i, j + 1) for w in (toks[k][0],)}
        if other and not ('type:games' in e['types'] and other <= GAME_WORDS) and not ('type:anime' in e['types'] and
                                                                                        other <= {'anime', 'animated', 'animation'}):
            return ''
        if OWN_S.search(text[start:end]) and not e['own_s']:
            return ''                                          # "the Vanar's" is not "The Vanars"
        rest = text[end:]
        if LONGER_NUMBER.match(rest) or (e['plain'] and LONGER_WORDS.match(rest)):
            return ''                                          # the start of a longer title: "Ramayan 2", "Ramayan: The Legend"
        if not e['plain']:
            return 'name'
        if exact:
            return 'year'
        if e['side']:
            return ''
        before = toks[i - 1][0] if i else ''
        if before == 'new' or (e['the'] and before != 'the'):   # "the New Vanars" are others; "Vanars" may be any film of theirs
            return ''
        a = max([m.end() for m in SEGMENT.finditer(text) if m.end() <= start], default=0)
        b = min([m.start() for m in SEGMENT.finditer(text) if m.start() >= end], default=len(text))
        around = {w for w, s, t in toks if a <= s and t <= b and not start <= s < end}
        alone = all(w in FILLER or 'type:games' in e['types'] and w in GAME_WORDS or w.isdigit() or re.fullmatch(r'\d+k|\d+p|s\d+e?\d*', w) for w in around)
        if e['hero']:
            return 'alone' if alone and words & SHOWN_AS_TITLE else ''
        if alone:
            return 'alone'
        whole = ''.join(w for w, _, _ in toks[:i]) + ' ' + ''.join(w for w, _, _ in toks[j + 1:])
        return 'person' if any(len(c) >= 6 and c in whole for c in self.companions.get(e['sid'], ())) else ''

    def franchises_in(self, text):
        """{franchise id: why} of the franchises this text names (only when it names no known title). A collection's name may be
        a hero's too: it counts only beside a year or a word like "trailer" or "episode"."""
        text = clean_title(text)
        toks = _toks(text)
        words = {w for w, _, _ in toks}
        if words & ANOTHER_THING:
            return {}
        about_a_film = bool(words & (SHOWN_AS_TITLE | {'movie', 'film', 'saga'}) or YEAR.search(text))
        whole = ''.join(w for w, _, _ in toks)
        out = {}
        for exact, want, fid, always in self.franchises:
            if not (always or about_a_film):
                continue
            if exact:
                if re.search(rf'(?<![^\W_]){re.escape(exact)}(?![^\W_])', text):
                    out[fid] = 'franchise'
            elif want in whole and _spans(toks, want):
                out[fid] = 'franchise'
        return out

    def labels_of(self, aid, title):
        """{label id: why} of a source, only what is sure."""
        if aid.startswith('tmdb:'):
            sid = self.by_picture.get(aid.split(':')[1])
            return {sid: 'picture'} if sid else {}
        got = self.titles_in(title)
        return dict(list(got.items())[:6]) if got else self.franchises_in(title)


# ---------------------------------------------------------------- the sorting

def _has_by(con):
    return 'by' in {r[1] for r in con.execute('PRAGMA table_info(subject_links)')}


def _base_title(title):
    """"Ramayan, season 2" and "Ramayan (trailers)" are about "Ramayan"."""
    return re.split(r',\s|\s\(', str(title or ''))[0].strip()


def to_ask(con, tree, again=False):
    """The titles whose branch nobody asked for yet: [(title id or None, title, year, type or None, its people, how famous it must
    be)]. The films of his plans, the films the researchers named, and the ones a source's title names with their year (both
    kept only when TMDB or Wikidata knows them)."""
    out, asked = [], _json(_meta(con, 'tree_asked'))
    for sid, t in tree.titles.items():
        note = t['note']
        hand = {how for (a, how, _b), w in tree.links.items() if a == sid and w == 'you'}
        if {'is_a', 'part_of'} <= hand:
            continue
        fresh = note.get('asked') and not expired(note) and not note.get('half') and (note.get('id') or _days_old(note['asked']) < ASK_AGAIN_DAYS)
        if fresh and not again:
            continue
        medium = next((b for (a, how, b), w in tree.links.items() if a == sid and how == 'is_a' and w != 'tree'), None)
        chars = {a for (a, how, b) in tree.links if how == 'in' and b == sid}
        people = tuple(sorted({tree.names[b] for (a, how, b) in tree.links if how == 'played_by' and a in chars and b in tree.names}))
        out.append((sid, _base_title(t['title']), t['year'], medium, people, 0))
    seen = {(_norm(a[1]), a[2]) for a in out}
    for (data,) in con.execute('SELECT data FROM research'):
        for w in _json(data).get('works') or []:
            title, year = _base_title((w or {}).get('title')), _year((w or {}).get('year'))
            key = f'{_norm(title)} {year}'
            if title and year and (_norm(title), year) not in seen and not tree.find_title(title, year) and \
                    (again or _days_old(asked.get(key)) >= ASK_AGAIN_DAYS):
                seen.add((_norm(title), year))
                out.append((None, title, year, None, (), 0))
    namer, numbers = Namer(tree), {}
    for (aid,) in con.execute("SELECT id FROM sources WHERE id LIKE 'tmdb:%' ORDER BY rowid"):     # EK-031: a picture's film, by its number
        n = aid.split(':')[1]
        if n.isdigit() and n not in namer.by_picture and not tree.labels.get(aid):
            numbers[f'movie/{n}'] = True
    out += [(None, key, None, None, (), 0) for key in numbers if again or _days_old(asked.get(f'{_norm(key)} None')) >= ASK_AGAIN_DAYS]
    for aid, title in con.execute('SELECT id, title FROM sources WHERE title IS NOT NULL ORDER BY rowid'):
        if any(tree.labels.get(aid) or {}) or not YEAR.search(title) or aid.startswith('tmdb:') or namer.labels_of(aid, title):
            continue
        for name, year in named_with_year(title):
            key = f'{_norm(name)} {year}'
            if (_norm(name), year) not in seen and not tree.find_title(name, year) and \
                    (again or _days_old(asked.get(key)) >= ASK_AGAIN_DAYS):
                seen.add((_norm(name), year))
                out.append((None, name, year, None, (), FAMOUS))
    return out


OWN_WORDS = re.compile(r"^(?:marvel(?: studios| television)?[’']?s?|disney[’']?s|dc[’']?s)\s+(?=\S)|"
                       r"\s+(?:official|final|teaser|theatrical|trailer|teasers?|clips?|movie clip|bloopers|scene pack|#?\d)+\b.*$", re.I)


def named_with_year(text):
    """The names a source's title writes with a year right after them ("Ramayan (1987)"): [(name, year)], at most 2."""
    out = []
    for m in re.finditer(r'\s*[(\[](?:new |movie |film )?((?:19|20)\d\d)[)\]]', clean_title(text), re.I):
        before = SEGMENT.split(clean_title(text)[:m.start()])[-1]
        name = OWN_WORDS.sub('', before.strip()).strip(' "\'“”’:,')
        words = [w for w, _, _ in _toks(name)]
        if words and len(words) <= 9 and not all(w in FILLER or w.isdigit() for w in words):
            out.append((name, int(m[1])))
    return out[:2]


def look_up(asks, limit_s=None, say=None):
    """The answers of TMDB and Wikidata, a few at a time -> {(title id, title, year): answer}, and what could not be asked."""
    from concurrent.futures import ThreadPoolExecutor, wait
    stop, silent, heard = time.time() + (limit_s or 10 ** 6), [], []

    def one(ask):
        if time.time() > stop or (len(silent) >= OFFLINE_AFTER and not heard):
            raise Unreachable('no time left, or no internet')
        try:
            ans = branch_of(*ask[1:])
        except Unreachable:
            silent.append(ask)
            raise
        heard.append(ask)
        return ans
    answers, missed = {}, []
    if not asks:
        return answers, missed
    if say:
        say(f'   asking TMDB and Wikidata about {len(asks)} title(s) ...')
    ex = ThreadPoolExecutor(AT_ONCE)
    try:
        jobs = {ex.submit(one, a): a for a in asks}
        wait(jobs, timeout=limit_s)
        for f, a in jobs.items():
            if not f.done():
                missed.append(a)
                continue
            try:
                answers[a[:3]] = f.result()
            except Exception:                            # (no key, no internet, too slow: asked again next time)
                missed.append(a)
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
    return answers, missed


def _meta(con, name):
    r = con.execute('SELECT value FROM meta WHERE name = ?', (name,)).fetchone()
    return r[0] if r else None


class Sorting:
    """What the sorting would write, worked out in memory: new titles and franchises, links, labels. Nothing is written here."""

    def __init__(self, con, answers=None):
        self.tree = tree = Tree(con)
        self.subjects, self.notes = {}, {}                       # new rows; notes of rows that are there
        self.add_links, self.drop_links = {}, set()
        self.add_labels, self.drop_labels = {}, set()
        self.asked, self.unsure = {}, {}
        for (sid, title, year), ans in (answers or {}).items():
            self._answer(sid, title, year, ans)
        for sid, t in list(tree.titles.items()):
            if expired(t['note']):                               # older than TMDB's terms allow, and no new answer: forgotten
                self._unlink(sid, ('part_of', 'is_a'))
                self._note(sid, {})
        self._same_titles()
        self._versions(con)
        tree._again()
        self._label(con)

    def _subject(self, sid, kind, name, aliases=(), **note):
        if sid in self.tree.names:
            return
        note = {**note, 'tree': True}
        self.subjects[sid] = (kind, name, list(aliases), note)
        self.tree._subject(sid, kind, name, list(aliases), note)

    def _note(self, sid, note):
        """A title's note; what was there and is no longer said goes, a row the tree made stays marked as its own."""
        note = {k: v for k, v in note.items() if v not in (None, [], False)}
        note.update({k: True for k in ('tree', 'side') if self.tree.notes.get(sid, {}).get(k)})
        if note == self.tree.notes.get(sid):
            return
        if sid in self.subjects:
            self.subjects[sid] = (*self.subjects[sid][:3], note)
        else:
            self.notes[sid] = note
        self.tree.notes[sid] = note
        if sid in self.tree.titles:
            self.tree.titles[sid]['note'] = note

    def _link(self, a, how, b, made=None):
        if (a, how, b) not in self.tree.links:
            self.tree.links[(a, how, b)] = 'tree'
            self.drop_links.discard((a, how, b)) if (a, how, b) in self.drop_links else \
                self.add_links.__setitem__((a, how, b), made or _today())

    def _unlink(self, sid, hows):
        """The tree's own earlier links of a title go (a new answer replaces them); his and the plan's stay."""
        for ln in [ln for ln, w in self.tree.links.items() if ln[0] == sid and ln[1] in hows and w == 'tree']:
            del self.tree.links[ln]
            if ln in self.add_links:
                del self.add_links[ln]
            else:
                self.drop_links.add(ln)

    def _answer(self, sid, title, year, ans):
        """One answer of TMDB or Wikidata: the title's type, its franchises and its note."""
        tree = self.tree
        if sid is None:                                          # a film a researcher named: kept only when it is known
            self.asked[f'{_norm(title)} {year}'] = _today()
            if not ans.get('type'):
                return
            sid = next((s for s, t in tree.titles.items() if ans.get('id') and t['note'].get('id') == ans['id']), None)
            if sid:
                return                                           # (another name of a title that is here already)
            if BY_NUMBER.fullmatch(title):                       # EK-031: a picture's film: its own name and year
                title, year = ans['title'], ans.get('year')
                if not year or tree.find_title(title, year):
                    return                                       # (a title of that name and year is here, and not surely this one)
            sid = f'film:{_slug(f"{title} {year}")}'
            self._subject(sid, 'film', f'{title} ({year})', [title], **({'side': True} if ans.get('side') else {}))
        if not ans.get('type'):
            self._unlink(sid, ('part_of', 'is_a'))
            self._note(sid, {'asked': _today(), 'from': ans.get('from'), 'why': ans.get('why')})
            return
        heroes = {_joined(x) for _n, ch in ans.get('cast') or [] for x in re.split(r'\s*/\s*|\s*\(', ch) if x} - {''}
        cast = {_norm(n) for n, _ch in ans.get('cast') or []}
        here = sorted(p for p, x in tree.people.items() if x['kind'] == 'person' and _norm(x['name']) in cast)
        self._unlink(sid, ('part_of', 'is_a'))
        self._note(sid, {'id': ans.get('id'), 'title': ans.get('title'), 'year': ans.get('year'), 'last': ans.get('last'),
                         'from': ans.get('from'), 'asked': _today(), 'half': ans.get('half'), 'cast': here,
                         'hero': _joined(re.sub(r'^the ', '', title, flags=re.I)) in heroes})
        by_hand = {how for (a, how, _b), w in tree.links.items() if a == sid and w == 'you'}
        if 'is_a' not in by_hand:
            self._subject(ans['type'], 'type', TYPES[ans['type']])
            self._link(sid, 'is_a', ans['type'])
        for f in ans.get('franchises') or [] if 'part_of' not in by_hand else []:
            fid = franchise_id(f['name'])
            self._subject(fid, 'franchise', franchise_name(f['name']), level=f.get('level'), **{'from': ans.get('from')},
                          **({'hero': True} if _joined(f['name']) in heroes else {}))
            self._link(sid, 'part_of', fid)

    def _same_titles(self):
        """What the library knows itself: a title without a year ("Ramayan") that has exactly one title of its name with a
        sorted branch, takes that one's."""
        tree = self.tree
        tree._again()
        for sid, t in list(tree.titles.items()):
            if t['year'] or t['note'].get('id') or tree.part_of.get(sid) or tree.is_a.get(sid):
                continue
            twins = {tree.same[s]: x for s, x in tree.titles.items() if s != sid and x['year'] and x['note'].get('id')
                     and _same_name(x['title'], t['title'])}
            if len(twins) == 1:
                other, x = twins.popitem()
                self._unlink(sid, ('part_of', 'is_a'))
                self._note(sid, {**{k: x['note'].get(k) for k in ('id', 'title', 'year', 'last', 'cast', 'hero')},
                                 'from': x['note'].get('from'), 'asked': x['note'].get('asked')})
                for (a, how, b) in [ln for ln in tree.links if ln[0] == other and ln[1] in ('part_of', 'is_a')]:
                    self._link(sid, how, b)

    def _versions(self, con):
        """The versions of each character: one for each actor (else one for each title nobody knows the actor of), with its
        titles. Only what is sure: a character with one actor; with several, the actor TMDB's cast of the film names."""
        tree = self.tree
        in_, played = defaultdict(set), defaultdict(set)
        for (a, how, b) in tree.links:
            if a.startswith('character:') and how == 'in':
                in_[a].add(b)
            elif a.startswith('character:') and how == 'played_by':
                played[a].add(b)
        placed = {(ch, t) for ch, vs in tree.versions.items() for v in vs.values() for t in v['titles']}
        for ch, films in in_.items():
            for t in films:
                if (ch, tree.same.get(t, t)) in placed:
                    continue
                cast = set(tree.titles[t]['note'].get('cast') or []) if t in tree.titles else set()
                actors = played[ch] & cast or (played[ch] if len(played[ch]) == 1 else set())
                if len(actors) == 1 or not played[ch]:
                    actor = next(iter(actors), None)
                    vid, name = version_row(tree.names, ch, actor, t)
                    self._subject(vid, 'version', name)
                    self._link(vid, 'version_of', ch)
                    self._link(vid, 'in', t)
                    if actor:
                        self._link(vid, 'played_by', actor)

    def _label(self, con):
        """Every source's labels as they should be now; only the difference is written. A source labelled by hand is left."""
        tree, namer, self.why = self.tree, Namer(self.tree), {}
        self.titles = dict(con.execute('SELECT id, title FROM sources ORDER BY rowid'))
        for aid, title in self.titles.items():
            have = tree.labels.get(aid) or {}
            if any(w == 'you' for w in have.values()):
                continue
            want = namer.labels_of(aid, title or '')
            for sub in [s for s, w in have.items() if w == 'tree' and s not in want]:
                self.drop_labels.add((aid, sub))
                del tree.labels[aid][sub]
            for sub, why in want.items():
                self.why[(aid, sub)] = why
                if sub not in have:
                    self.add_labels[(aid, sub)] = why
                    tree.labels[aid][sub] = 'tree'
        tree._again()

    def empty(self):
        return not (self.subjects or self.notes or self.add_links or self.drop_links or self.add_labels or self.drop_labels
                    or self.asked)

    def write(self, con):
        """The changes, inside the caller's transaction."""
        for sid, (kind, name, aliases, note) in self.subjects.items():
            con.execute('INSERT OR IGNORE INTO subjects (id, kind, name, aliases, note, made) VALUES (?, ?, ?, ?, ?, ?)',
                        (sid, kind, name, json.dumps(aliases, ensure_ascii=False), json.dumps(note, ensure_ascii=False), _today()))
        for sid, note in self.notes.items():
            con.execute('UPDATE subjects SET note = ? WHERE id = ?', (json.dumps(note, ensure_ascii=False) if note else None, sid))
        con.executemany("DELETE FROM subject_links WHERE a = ? AND how = ? AND b = ? AND by = 'tree'", sorted(self.drop_links))
        con.executemany("INSERT OR IGNORE INTO subject_links (a, how, b, by, made) VALUES (?, ?, ?, 'tree', ?)",
                        [(*ln, made) for ln, made in self.add_links.items()])
        con.executemany("DELETE FROM source_subjects WHERE source = ? AND subject = ? AND by = 'tree'", sorted(self.drop_labels))
        con.executemany("INSERT OR IGNORE INTO source_subjects (source, subject, by, why) VALUES (?, ?, 'tree', ?)",
                        [(*k, why) for k, why in self.add_labels.items()])
        for sid, note in con.execute("SELECT id, note FROM subjects WHERE kind = 'franchise'").fetchall():
            if _json(note).get('tree') and _alone(con, sid):                 # (no title of it is left)
                con.execute('DELETE FROM subjects WHERE id = ?', (sid,))
        if self.asked:
            _set_meta(con, 'tree_asked', json.dumps({**_json(_meta(con, 'tree_asked')), **self.asked}, ensure_ascii=False))


def version_row(names, ch, actor, title):
    """A version's id and name: "Ravan (Arvind Trivedi)", or "Ravan (Ramayan (1987))" when nobody knows who plays him."""
    key = actor or title
    return (f"version:{ch.split(':', 1)[1]}--{key.split(':', 1)[1]}"[:120],
            f'{names.get(ch, ch)} ({names.get(key, key)})')


def _alone(con, sid):
    """Nothing in the library is linked to this subject."""
    return not con.execute('SELECT 1 FROM subject_links WHERE a = ? OR b = ? UNION SELECT 1 FROM source_subjects WHERE subject = ?',
                           (sid, sid, sid)).fetchone()


def _set_meta(con, name, value):
    con.execute('INSERT INTO meta (name, value) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value',
                (name, value))


# ---------------------------------------------------------------- safe: counted, compared, a copy, undone

def counts(con):
    """{table: rows} of the whole library (the word index's own inner tables left out)."""
    names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                                       "AND name NOT LIKE 'words\\_%' ESCAPE '\\' ORDER BY name")]
    return {n: con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names}


def _content(con, own=('tree',)):
    """A fingerprint of every row the sorting may not touch: each table outside CORE_LEFT_OUT whole, and in the label tables
    every row that is not its own (own: whose rows it may write; the reading of the titles, EK-031, also marks the fan dubs
    and reactions as the last choice)."""
    out, theirs = {}, ', '.join(f"'{w}'" for w in own)
    for name in counts(con):
        if name in ('words', 'meta'):
            continue
        q = f'SELECT * FROM "{name}" ORDER BY rowid'
        if name == 'subjects':
            q = "SELECT id, kind, name, aliases, made FROM subjects WHERE COALESCE(note, '') NOT LIKE '%\"tree\": true%' ORDER BY rowid"
        elif name in CORE_LEFT_OUT:
            q = f"SELECT * FROM \"{name}\" WHERE COALESCE(by, '') NOT IN ({theirs}) ORDER BY rowid"
        h = hashlib.blake2b(digest_size=16)
        rows = con.execute(q)
        low = next((k for k, c in enumerate(rows.description) if c[0] == 'low'), None) if name == 'sources' and READ in own else None
        for row in rows:
            if low is not None and _json(row[low]).get('by') == LOW_BY:
                row = (*row[:low], None, *row[low + 1:])
            h.update(repr(row).encode('utf-8', 'surrogatepass'))
        out[name] = h.hexdigest()
    return out


LOW_BY = 'its title was read'       # who marked a fan dub or a reaction as the last choice (sources.low, "by")


def backup_before(tag='before-tree'):
    """A copy of the library before the labels change (SQLite's own backup), beside the other copies (library-backups/) under a
    name of its own, so the copies of later searches never push it out: the first one is kept for good, with the 2 newest."""
    import sqlite3
    from . import library
    path = library.db_path()
    library._guard(path)
    d = path.parent / 'library-backups'
    d.mkdir(parents=True, exist_ok=True)
    out = d / f'{tag}-{datetime.datetime.now():%Y%m%d-%H%M%S-%f}.db'
    src, dst = sqlite3.connect(str(path), timeout=30), sqlite3.connect(str(out))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    for f in sorted(d.glob(f'{tag}-*.db'))[1:-2]:
        f.unlink(missing_ok=True)
    return out


def _change(con, write, own=('tree',)):
    """write(con) in one transaction; every table counted and compared before and after: a clip, moment, use, search or a label
    that is not the tree's own that changed puts everything back. -> (counts before, counts after)."""
    from . import library
    with library._txn(con):
        before, was = counts(con), _content(con, own)
        write(con)
        after, now = counts(con), _content(con, own)
        bad = [f'{t} ({before.get(t)} -> {after.get(t)})' for t in before
               if t not in CORE_LEFT_OUT and before[t] != after.get(t)]
        bad += [t for t in was if was[t] != now.get(t) and not any(b.startswith(f'{t} (') for b in bad)]
        if bad:
            raise SortError('something other than the labels changed, so everything was put back as it was: ' + ', '.join(bad))
    return before, after


def _same_copy(copy, con):
    """The copy can be opened and holds as many rows of everything as the library: no copy, no change."""
    c = _read_only(copy, still=True) if copy else None
    try:
        if c is None or c.execute('PRAGMA quick_check').fetchone()[0] != 'ok' or counts(c) != counts(con):
            raise SortError('the copy of the library could not be made whole, so nothing was changed')
    finally:
        if c is not None:
            c.close()


def _read_only(path, still=False):
    """still=True: a copy nobody writes in (SQLite then leaves no files beside it)."""
    import sqlite3
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro{'&immutable=1' if still else ''}", uri=True, timeout=30)


def sort(dry=False, again=False, say=None):
    """`library --tree` -> the Sorting (None when there is no library yet)."""
    from . import library
    say = say or print
    path = library.db_path()
    library._guard(path)
    if not path.exists():
        say('-> no B-roll library yet: it is made by the first B-roll search')
        return None
    if dry:
        con = _read_only(path)                       # (not even its columns are changed)
    else:
        with library.connect() as con:               # brings an older library up to date first (with its own copy)
            pass
        con = library._open(path)
    try:
        tree = Tree(con)
        answers, missed = look_up(to_ask(con, tree, again), say=say)
        s = Sorting(con, answers)
        s.missed = missed
        if dry:
            _say_changes(s, say, dry=True)
            show(con, s.tree, say)
            say('-> a dry run: nothing was written. Sort it: python run.py library --tree')
            return s
        if s.empty():
            say('-> nothing new to sort' + _missed_words(missed))
        else:
            copy = backup_before()
            _same_copy(copy, con)
            before, after = _change(con, s.write)
            with library._txn(con):
                _set_meta(con, 'tree', json.dumps({'at': datetime.datetime.now().isoformat(timespec='seconds'), 'backup': str(copy)}))
            _say_changes(s, say)
            say('   counted before and after, nothing lost: ' + ', '.join(
                f'{after[t]:,} {t}' for t in ('sources', 'moments', 'uses', 'queries', 'files') if t in after)
                + '; the labels: ' + ', '.join(f'{t} {before[t]:,} -> {after[t]:,}' for t in CORE_LEFT_OUT[:3]))
            say(f'   a copy of the library from before: {copy}')
            say('   the way back: python run.py library --tree --undo   (or settings "library_tree": false: the labels stay, unused)')
        if not _meta(con, 'tree'):
            with library._txn(con):
                _set_meta(con, 'tree', json.dumps({'at': datetime.datetime.now().isoformat(timespec='seconds')}))
        show(con, Tree(con), say)
        return s
    finally:
        con.close()


def undo(say=None):
    """`library --tree --undo`: every label, link, franchise and title the sorting made is taken off, what a helper read in the
    titles too (EK-031); his own (--put) and the plans' stay, and no clip is touched. New titles are not sorted by themselves
    again until the next --tree."""
    from . import library, sorttitles
    say = say or print
    with library.connect() as con:
        copy, read = backup_before('before-undo'), len(sorttitles.reads(con))

        def off(c):
            sorttitles.take_off(c)
            c.execute("DELETE FROM source_subjects WHERE by = 'tree'")
            c.execute("DELETE FROM subject_links WHERE by = 'tree'")
            for sid, note in c.execute("SELECT id, note FROM subjects WHERE note IS NOT NULL").fetchall():
                if not _json(note).get('tree'):
                    if _json(note).get('asked'):
                        c.execute('UPDATE subjects SET note = NULL WHERE id = ?', (sid,))
                elif _alone(c, sid):
                    c.execute('DELETE FROM subjects WHERE id = ?', (sid,))
            c.execute("DELETE FROM meta WHERE name IN ('tree', 'tree_asked')")
        before, after = _change(con, off, ('tree', READ))
    say('-> the sorting is undone: ' + ', '.join(f'{t} {before[t]:,} -> {after[t]:,}' for t in CORE_LEFT_OUT[:3])
        + '; what you put by hand stays, every clip, moment and use too')
    if read:
        say(f'   {read:,} clip(s) a helper had read are off their shelves too (their answers stay in {sorttitles.folder()}: '
            'library --sort-titles --take --from <that folder> puts them back)')
    say(f'   a copy from before this: {copy}')


# ---------------------------------------------------------------- during an edit

def started(con):
    """The library was sorted once (or is new): new titles and sources are sorted by themselves from then on."""
    return bool(_meta(con, 'tree'))


def keep_up(ask=False, say=None):
    """New titles and sources sorted by themselves during an edit (after the first --tree): ask=True also asks TMDB and Wikidata
    about the plan's new titles, for IN_AN_EDIT_S at most. Never a stop: what goes wrong is tried again next time. -> how many
    labels are new."""
    from . import library
    if not on():
        return 0
    try:
        with library.connect() as con:
            if not started(con):                     # (a new library is sorted from its first video on)
                if con.execute('SELECT 1 FROM sources LIMIT 1').fetchone():
                    return 0
                with library._txn(con):
                    _set_meta(con, 'tree', json.dumps({'at': datetime.datetime.now().isoformat(timespec='seconds'), 'new': True}))
            tree = Tree(con)
            answers, _missed = look_up(to_ask(con, tree) if ask else [], IN_AN_EDIT_S)
            s = Sorting(con, answers)
            if s.empty():
                return 0
            _change(con, s.write)
            return len(s.add_labels)
    except library.NotInTests:
        raise
    except Exception as e:
        (say or print)(f'   ! the library\'s tree could not be brought up to date ({type(e).__name__}: {str(e)[:120]}); the edit goes on')
        return 0


# ---------------------------------------------------------------- by hand

def _where(con, tree, words):
    """What he wrote as a branch -> (label id, a new subject row or None), or (None, a line saying what to write)."""
    w = ' '.join(str(words or '').split())
    if w.lower() in ('none', 'nothing'):
        return NONE, (NONE, 'type', 'no film, anime or game')
    if w.lower() in MEDIA:
        return MEDIA[w.lower()], (MEDIA[w.lower()], 'type', TYPES[MEDIA[w.lower()]])
    m = re.fullmatch(r'(.+?)\s*\((\d{4})\)', w)
    title, year = (m[1], int(m[2])) if m else (w, None)
    fid = franchise_id(w)
    if not year and (fid in tree.names or re.search(r'\bfranchise$', w, re.I)):
        return fid, (fid, 'franchise', franchise_name(w))
    sid = tree.find_title(title, year)
    if sid:
        return sid, None
    same = sorted({tree.names[tree.same[s]] for s, t in tree.titles.items() if _same_name(t['title'], title)})
    if same and not year:
        return None, f'-> more than one title is called "{title}": write its year ({", ".join(same)})'
    if not year:
        return None, (f'-> no title or franchise "{w}" in the library: write a new title with its year ("{w} (2026)"), or a new '
                      f'franchise as "{w} franchise"')
    sid = f'film:{_slug(f"{title} {year}")}'
    return sid, (sid, 'film', f'{title} ({year})')


def put(name, where, say=None):
    """`library --put <source or title> "<title, franchise or type>"`: by hand, over whatever the sorting said, for good ("A + B":
    both; "auto": what you put is forgotten, the sorting decides again). -> True when it was written."""
    from . import library, lowquality, sorttitles
    say = say or print
    with library.connect() as con:
        tree = Tree(con)
        ids, new, auto = [], [], str(where or '').strip().lower() == 'auto'
        for part in re.split(r'\s+\+\s+', str(where or '').strip()) if not auto else []:
            sid, row = _where(con, tree, part)
            if sid is None:
                say(row)
                return False
            ids.append(sid)
            new += [row] if row else []
        m = re.fullmatch(r'(.+?)\s*\((\d{4})\)', str(name).strip())
        title = tree.find_title(m[1], int(m[2])) if m else tree.find_title(str(name).strip())
        aid, problem = (None, None) if title else lowquality.source_id(con, name)
        if not title and (not aid or con.execute('SELECT 1 FROM sources WHERE id = ?', (aid,)).fetchone() is None):
            say(problem or f'-> no source or title "{name}" in the library')
            return False
        if title and any(i.startswith('film:') for i in ids):
            say(f'-> {tree.names[title]} is a title: put it under a franchise or a type (movies, anime, games)')
            return False

        def write(c):
            for sid, kind, nm in new:
                c.execute('INSERT OR IGNORE INTO subjects (id, kind, name, aliases, note, made) VALUES (?, ?, ?, ?, NULL, ?)',
                          (sid, kind, nm, '[]', _today()))
            if auto and title:
                c.execute("DELETE FROM subject_links WHERE a = ? AND how IN ('part_of', 'is_a') AND by = 'you'", (title,))
                c.execute('UPDATE subjects SET note = NULL WHERE id = ?', (title,))         # (asked again by the next --tree)
            elif auto:
                c.execute("DELETE FROM source_subjects WHERE source = ? AND by = 'you'", (aid,))
                sorttitles.forget(c, aid)                                                 # (its title may be read again)
            elif title:
                for how in {'is_a' if i.startswith('type:') else 'part_of' for i in ids}:
                    c.execute('DELETE FROM subject_links WHERE a = ? AND how = ?', (title, how))
                c.executemany("INSERT OR REPLACE INTO subject_links (a, how, b, by, made) VALUES (?, ?, ?, 'you', ?)",
                              [(title, 'is_a' if i.startswith('type:') else 'part_of', i, _today()) for i in ids if i != NONE])
            else:
                c.execute("DELETE FROM source_subjects WHERE source = ? AND (subject LIKE 'film:%' OR subject LIKE 'franchise:%' "
                          "OR subject LIKE 'type:%')", (aid,))
                c.executemany("INSERT INTO source_subjects (source, subject, by, why) VALUES (?, ?, 'you', 'by hand')",
                              [(aid, i) for i in dict.fromkeys(ids)])
        with library._txn(con):
            write(con)
        names = dict(con.execute('SELECT id, name FROM subjects'))
    if auto:
        say(f'-> {names.get(title) if title else aid}: what you put by hand is forgotten; python run.py library --tree sorts it again')
        return True
    say(f"-> {names.get(title) if title else aid}: {' + '.join(names.get(i, i) for i in ids)} (by hand: the sorting never changes it)")
    return True


# ---------------------------------------------------------------- what is shown

def _missed_words(missed):
    return f' ({len(missed)} title(s) could not be asked now: TMDB or Wikidata did not answer; run it again later)' if missed else ''


def _say_changes(s, say, dry=False):
    titles = [k for k, v in s.subjects.items() if v[0] == 'film']
    if not s.add_labels and not s.drop_labels:
        n = len({a for a, how, _b in s.add_links if how in ('part_of', 'is_a')} | set(s.notes))
        say(('-> no new source to sort' + (f"; {n} title(s) {'would get' if dry else 'got'} their franchise or type" if n else ''))
            + _missed_words(getattr(s, 'missed', [])))
        return
    say(('-> would sort: ' if dry else '-> sorted: ') + f"{len({a for a, _ in s.add_labels})} source(s) under "
        f"{len({b for _, b in s.add_labels})} title(s) and franchise(s)"
        + (f', {len(titles)} title(s) new in the library' if titles else '')
        + (f', {len(s.drop_labels)} label(s) taken off' if s.drop_labels else '') + _missed_words(getattr(s, 'missed', [])))
    if dry:
        by_label = defaultdict(list)
        for (aid, sub), why in s.add_labels.items():
            by_label[sub].append((aid, why))
        for sub, got in sorted(by_label.items(), key=lambda kv: -len(kv[1])):
            say(f'   {s.tree.names.get(sub, sub)}: {len(got)}')
            for aid, why in [g for g in got if not g[0].startswith('tmdb:')][:3]:
                say(f'       {aid}  "{str(s.titles.get(aid) or "")[:76]}"  ({WHY.get(why, why)})')


WHY = {'name': 'its whole name', 'year': 'its name and year', 'alone': 'its name on its own', 'person': 'its name and someone in it',
       'picture': 'TMDB\'s number', 'franchise': 'the franchise\'s name'}


def _clips(con):
    """What the lists count: {source: (moments, official, videos?)} and the sources' titles."""
    n = dict(con.execute('SELECT source, COUNT(*) FROM moments WHERE latest = 1 GROUP BY source'))
    return [(aid, title or '', bool(off), n.get(aid, 0)) for aid, title, off in
            con.execute('SELECT id, title, official FROM sources ORDER BY rowid')]


def moments_of(con, tree):
    """{person or character id: [(source, start, end)]}: whose moments these are, by the library's own rule (a whole name; one
    name of it in that person's film). An actor's name counts for a character only when he plays no other one; "Hulk" is not
    in "Red Hulk"."""
    from .libraryfirst import _people, _shares_a_name, _whole, names_moment
    actors, plays, films = defaultdict(set), defaultdict(set), defaultdict(set)
    for (a, how, b) in tree.links:
        if a in tree.people and how == 'played_by' and b in tree.people:
            actors[a].add(b)
            plays[b].add(a)
        elif a in tree.people and how == 'in' and b in tree.titles:
            films[a].add(tree.titles[b]['title'])
    persons = {_norm(p['name']) for p in tree.people.values() if p['kind'] == 'person'}
    names = {}
    for pid, p in tree.people.items():
        own = [n for n in dict.fromkeys([p['name']] + p['aliases']) if _norm(n) and (p['kind'] == 'person' or _norm(n) not in persons)]
        names[pid] = own + [tree.people[x]['name'] for x in sorted(actors[pid]) if len(plays[x]) == 1]
    inside = {(a, b) for a in names for b in names if a != b and f" {_norm(tree.people[a]['name'])} " in f" {_norm(tree.people[b]['name'])} "}
    titles, whole, memo, out = dict(con.execute('SELECT id, title FROM sources')), {}, {}, defaultdict(list)

    def named(who):
        got, not_them = {}, set()
        for part in _people(who):
            here = {pid for pid, ns in names.items() if any(_whole(part, n) for n in ns)}
            for pid in here:
                if any((pid, other) in inside for other in here):
                    not_them.add(pid)
                else:
                    got[pid] = True
        for pid, ns in names.items():
            if pid not in got and pid not in not_them and any(_shares_a_name(who, n) for n in ns):
                got[pid] = False                         # (one name of it: only in their own film)
        return got
    for src, a, b, who in con.execute("SELECT source, start_s, end_s, who FROM moments WHERE latest = 1 AND COALESCE(bad, '') = ''"):
        if not who or src.startswith(('giphy:', 'tumblr:', 'klipy:')):
            continue
        if who not in whole:
            whole[who] = named(who)
        for pid, sure in whole[who].items():
            if not sure:
                k = (who, pid, src)
                if k not in memo:
                    memo[k] = any(names_moment(who, n, titles.get(src) or '', tuple(sorted(films[pid]))) for n in names[pid])
                if not memo[k]:
                    continue
            out[pid].append((src, a, b))
    return out


def _recent_uses(con, last):
    order = [p for (p,) in con.execute('SELECT project FROM uses WHERE project IS NOT NULL GROUP BY project ORDER BY MAX(date) DESC')]
    used = defaultdict(list)
    for src, project, a, b in con.execute('SELECT source, project, source_in, source_out FROM uses'):
        if project in order[:last]:
            used[src].append((a, b))
    return used


def thin(con, tree=None):
    """The weak branches: [{'id', 'name', 'branch', 'clips', 'sources', 'low', 'why': [...]}] of the people and characters of his
    videos (a version of a character on its own, when it has more than one) with no clip, only low-quality clips, no official
    one, or only clips used in the last USED_LAST videos. The worst first. A list for him and for the search of newer footage:
    nothing is searched here."""
    from . import lowquality
    from .libraryfirst import USED_LAST
    tree = tree or Tree(con)
    low = lowquality.grades(con)
    official = {aid for (aid,) in con.execute('SELECT id FROM sources WHERE official = 1')}
    used, out = _recent_uses(con, USED_LAST), []

    def fresh(m):
        return not any(a is None or b is None or (m[1] < b and m[2] > a) for a, b in used.get(m[0], ()))

    def look(sid, name, branch, ms):
        why = []
        if not ms:
            why.append('no clip yet')
        elif all(m[0] in low for m in ms):
            why.append('only low-quality clips')
        if ms and not any(m[0] in official for m in ms):
            why.append('no official clip')
        if ms and not any(fresh(m) for m in ms):
            why.append(f'only clips used in your last {USED_LAST} videos')
        if why:
            out.append({'id': sid, 'name': name, 'branch': branch, 'clips': len(ms), 'sources': len({m[0] for m in ms}),
                        'low': sum(m[0] in low for m in ms), 'why': why})
    for sid, _who, name, branch, ms in branches_of_people(con, tree):
        look(sid, name, branch, ms)
    return sorted(out, key=lambda x: (-('no clip yet' in x['why']) - ('only low-quality clips' in x['why']), -len(x['why']), x['clips'], x['name']))


def branches_of_people(con, tree):
    """[(id, the character's or person's id, name, the titles they are in, their moments)] of the people and characters of his
    videos: a character's version on its own when there is more than one; an actor only when no character of his is known."""
    theirs, out, in_ = moments_of(con, tree), [], defaultdict(set)
    for (a, how, b) in tree.links:
        if how == 'in' and a in tree.people:
            in_[a].add(tree.same.get(b, b))
    for pid, p in tree.people.items():
        if p['kind'] == 'person' and any(how == 'played_by' and b == pid and a in tree.people for (a, how, b) in tree.links):
            continue                                 # (an actor is looked at as the character he plays)
        ms, versions = theirs.get(pid, []), tree.versions.get(pid, {})
        if len(versions) > 1:
            for vid, v in versions.items():
                mine = [m for m in ms if (br := tree.branch(m[0])) and br[0] & v['titles']]
                out.append((vid, pid, tree.names.get(vid, vid), ', '.join(sorted(tree.names.get(t, t) for t in v['titles'])[:2]), mine))
        else:
            out.append((pid, pid, p['name'], ', '.join(sorted(tree.names.get(t, t) for t in in_[pid])[:2]), ms))
    return out


def show(con, tree, say=None):
    """The tree: each branch with its sources and moments, what has no branch yet, and the thin branches."""
    say = say or print
    from . import sorttitles
    clips = _clips(con)
    per = defaultdict(lambda: [0, 0])
    unsorted_, n_none, n_nothing, read = [], 0, 0, sorttitles.reads(con)
    title_fr = {t: tree.part_of.get(t, set()) for t in {tree.same[s] for s in tree.titles}}
    # a collection under a shared world is a level under it, unless one of its films is in no shared world
    level = {f: tree.notes.get(f, {}).get('level') for f in tree.names if f.startswith('franchise:')}
    top = {}
    for t, fs in title_fr.items():
        worlds = {f for f in fs if level.get(f) != 'collection'}
        top[t] = worlds or fs
    whole = {t for t in title_fr if tree.is_whole(t)}         # ("Ramayan" without a year: the franchise itself, no film of it)
    alone = {f for t, fs in top.items() if t not in whole for f in fs}
    alone |= {f for t in whole for f in top[t] if not any(f in fs for o, fs in title_fr.items() if o not in whole)}
    for aid, title, _off, n in clips:
        b = tree.branch(aid)
        if b is None or not any(b):
            if NONE in tree.labels.get(aid, ()):              # (by hand, or read: it belongs to nothing)
                n_none += tree.labels[aid][NONE] != READ
                n_nothing += tree.labels[aid][NONE] == READ
            else:
                unsorted_.append((aid, title, n))
            continue
        mine = {f for t in b[0] for f in title_fr.get(t, set()) & alone} | (set(b[1]) if not b[0] else set())
        for x in {*b[0], *b[2], *((f, ty) for f in mine for ty in b[2] or ('type:movies',))}:
            per[x][0] += 1
            per[x][1] += n
    who = defaultdict(Counter)
    for pid, ms in moments_of(con, tree).items():
        if tree.people[pid]['kind'] == 'character':
            for src, _a, _b in ms:
                b = tree.branch(src)
                for t in (b[0] if b else ()):
                    who[t][tree.people[pid]['name']] += 1

    def num(x):
        return f'{per[x][0]:,} source(s), {per[x][1]:,} moment(s)'

    def titles_of(f, ty):
        return sorted((t for t, fs in title_fr.items() if (f in fs if f else not fs) and ty in tree.is_a.get(t, ()) and per[t][0]),
                      key=lambda t: (-per[t][1], -per[t][0], tree.names[t]))

    def line(t, f):
        also = sorted(tree.names[x] for x in top.get(t, ()) if x != f and x in alone) if f else []
        coll = sorted(tree.names[x] for x in title_fr.get(t, ()) if x not in alone)
        people = ', '.join(f'{n} {k}' for n, k in who[t].most_common(SHOWN_PEOPLE))
        say(f"      {tree.names[t]}: {num(t)}" + (f'; {people}' if people else '') + (f"; collection {', '.join(coll)}" if coll else '')
            + (f"; also in {', '.join(also)}" if also else ''))
    total = len(clips)
    say(f'The B-roll library as a tree ({total:,} sources, {sum(c[3] for c in clips):,} moments; {total - len(unsorted_):,} sorted):')
    for ty, ty_name in TYPES.items():
        franchises = sorted({f for t, fs in title_fr.items() if ty in tree.is_a.get(t, ()) for f in fs & alone}
                            | {x[0] for x in list(per) if isinstance(x, tuple) and x[1] == ty},
                            key=lambda f: (-per[(f, ty)][1], -per[(f, ty)][0], f))
        if not per[ty][0] and not any(per[(f, ty)][0] for f in franchises):
            continue
        say(f'  {ty_name}: {num(ty)}')
        for f in franchises:
            if not per[(f, ty)][0]:
                continue
            say(f'    {tree.names[f]}: {num((f, ty))}')
            ts = titles_of(f, ty)
            for t in ts[:SHOWN_TITLES]:
                line(t, f)
            if len(ts) > SHOWN_TITLES:
                say(f'      ... and {len(ts) - SHOWN_TITLES} more title(s)')
        ts = titles_of(None, ty)
        if ts:
            say('    on their own (no franchise):')
            for t in ts[:SHOWN_TITLES]:
                line(t, None)
    lonely = [t for t in title_fr if not tree.is_a.get(t)]
    if lonely:
        say(f'  Titles nobody could sort yet: {len(lonely)} (give a franchise or a type by hand: library --put "<title>" "<franchise>")')
        for t in lonely[:SHOWN_UNSORTED]:
            say(f"      {tree.names[t]}: {tree.titles[t]['note'].get('why') or 'not asked yet'}" + (f' ({num(t)})' if per[t][0] else ''))
    people = {_joined(n) for p in tree.people.values() for n in [p['name']] if len(_norm(n).split()) > 1}
    named = [u for u in unsorted_ if any(p in _joined(clean_title(u[1])) for p in people)]
    videos = [u for u in unsorted_ if u[2]]
    say(f'  Not sorted yet: {len(unsorted_):,} source(s), {len(videos)} of them with moments ({sum(u[2] for u in videos):,} moments). '
        f'They are always looked at. {len(named):,} of them name a person or a character of your videos, but no film.')
    for aid, title, n in sorted(videos, key=lambda u: -u[2])[:SHOWN_UNSORTED]:
        say(f'      {aid}  "{title[:80]}"  {n} moment(s)')
    if len(videos) > SHOWN_UNSORTED:
        say(f'      ... and {len(videos) - SHOWN_UNSORTED} more with moments')
    if n_none:
        say(f'  Put under nothing by hand: {n_none:,} source(s)')
    if n_nothing:
        say(f'  Of no film, anime or game (a person at an event, an interview, a song): {n_nothing:,} source(s)')
    for ln in sorttitles.lines(con, tree, read):
        say('  ' + ln)
    if unsorted_:
        say('      sort one by hand: python run.py library --put <source> "<title (year), franchise or type>"')
    weak = thin(con, tree)
    say(f'  Thin branches: {len(weak)} (who needs more or better clips before a next video)' if weak else '  Thin branches: none')
    for x in weak[:SHOWN_THIN]:
        say(f"      {x['name']}" + (f" ({x['branch']})" if x['branch'] and x['branch'] not in x['name'] else '') + f": {'; '.join(x['why'])}"
            + (f" ({x['clips']} clip(s) in {x['sources']} source(s))" if x['clips'] else ''))
    if len(weak) > SHOWN_THIN:
        say(f'      ... and {len(weak) - SHOWN_THIN} more')
    if any(n.get('from') == 'tmdb' for n in tree.notes.values()):
        say('  Who belongs where: TMDB and Wikidata. This product uses the TMDB API but is not endorsed or certified by TMDB.')
    if not on():
        say('  settings "library_tree" is false: the search does not use the branches now')
