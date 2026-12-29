"""2.1.0 (vision 010, phase 3): the library first. Before the internet is searched, every place of a new plan is asked of
the B-roll library (library.db): "has a moment that fits already been found for this person or film?"

    python run.py broll <project> --research --dry    what the research would search now, place by place (no helpers,
                                                      no downloads); the same list shows what the library already covers
    python run.py broll <project> --turned-down       places whose library moments the judges turned down: searched on
                                                      the internet right away (the judges then look at the new sheets)

The order for every place (the owner, 16 Dec 2026: a shortcut, never a replacement for the search):
  1. the library: a place with a good fit goes to the judge with its best 2-3 library moments, and no internet search;
  2. the internet, as before, for a place with no good fit, or whose library moments the judge turned down;
  3. him (the purple card and the to-do list), as before.

How a place's moments are chosen (spec 010, section D): the subject (the person, the other spellings, what is linked to
them: a character's actor, the film), the words (SQLite's full-text search over what each moment shows, with
data/library_words.txt adding related words, Hinglish too), the fit (research._fit: the mood against the video's,
close or wide, not marked bad; here also long enough for the line), and what happened before (a moment used in the last
3 videos moves down a little and says so; one a judge passed over says why; never blocked). The library only
suggests: the judge looks at the pictures and decides.

A person whose places all have a good fit skips the researchers (settings "library_first": false = as before).
Names are matched as whole words and by the kind of subject: "Ram" the character is looked for in who is on screen,
never in the words of what happens ("RAM" the memory), a film's name only in a source's title.

EK-018, the right person and the better copy (an edit's library covered 8 of 10 places with the wrong clip):
  - a moment is of a person when it names them whole; one shared first or last name counts only in that person's film
    (or when the title names them whole), and never when it is somebody else's name ("Ram Kumar" is not "Ram Gopal");
  - another role of the same actor is not this character, except in the place's own film;
  - a place is covered only by the full name, or by the character together with the film; and by that film when the plan
    names it in what to show;
  - a low-quality moment (lowquality.py) never covers: a better copy is searched first, the low one comes last;
  - before the internet, the library's own titles that name the place's film or person are looked through (by_title).
"""
import datetime
import functools
import json
import re
from pathlib import Path

from .common import DATA, film_of, load_json, save_json, settings

WORDS_FILE = DATA / 'library_words.txt'
COVER_FILE = 'research-library.json'        # in broll/research/: the answers of the people the library covers
GOOD_SCENE = 2.0         # a place that asks for an exact scene: two of its words in the moment's (research._score)
GOOD_MOOD = 1.5          # a place that asks for a mood: the person, in the video's mood (a light moment under a light video)
CROWD = 3                # a moment that names more people than this is a crowd: it still goes to the judge, but never counts as covering one person
SHOWN = 3                # the best library moments that go to the judge for a place
USED_LAST = 3            # a moment used in one of the last videos moves down ...
USED_DOWN = 0.5          # ... by this much
LOOKED_DOWN = 0.5        # a moment a judge passed over before: down by this much too
LINKED_UP = 0.5          # the source's title names a film linked to the subject
WORDS_UP = 1.0           # the best word match; each next one a little less
RRF_K = 60               # 010 phase 5: a place's moments ordered by words and by meaning, joined by Reciprocal Rank Fusion
MEANING_RESCUE = 0.5     # an exact scene in other words: the person's closest moment in meaning (cosine at least this) still
                         # goes to the judge, never counted as covering the place (the internet search still runs)
SHORT_ENOUGH = 0.6       # a moment shorter than this share of the line is never offered; shorter than the line: down a little
STOP = {'the', 'and', 'with', 'from', 'that', 'this', 'into', 'over', 'his', 'her', 'their', 'them', 'they', 'when',
        'while', 'what', 'shot', 'clip', 'scene', 'film', 'show', 'video', 'any', 'one', 'two', 'about', 'only', 'very',
        'moment', 'moments', 'being', 'some', 'where', 'there', 'here', 'also', 'like', 'just', 'its', 'has', 'have',
        'for', 'are', 'was', 'not', 'but', 'all', 'can', 'who', 'how', 'him', 'she', 'out', 'off', 'his'}
NO_MOMENTS = ('giphy:', 'tumblr:', 'klipy:', 'wikimedia:', 'tmdb:')
WEAK_NAME_WORDS = {'black', 'white', 'red', 'blue', 'green', 'dark', 'mighty', 'scarlet', 'captain', 'iron', 'little', 'big',
                   'great', 'super', 'golden', 'silver', 'agent', 'doctor', 'lady', 'king', 'queen', 'prince', 'princess',
                   'lord', 'young', 'old', 'miss', 'mister', 'professor'}   # a colour or a title is no name (a "black tank top")
NOT_A_SURNAME = WEAK_NAME_WORDS | STOP | {'baby', 'kid', 'teen', 'adult', 'evil', 'human', 'real', 'fake', 'dr', 'mr', 'mrs', 'ms'}
TITLES_SHOWN = 3         # EK-018: the library's own videos named for a place by their titles, at most this many
TITLE_NOISE = {'official', 'trailer', 'teaser', 'movie', 'full', 'best', 'edit', 'pack', 'scenes', 'moments', 'clips', 'hindi',
               'season', 'episode', 'part', 'marvel', 'studios', 'theaters', 'shows', 'walks', 'looks', 'face', 'facing', 'behind'}
TITLE_KINDS = {'trailer', 'teaser', 'official', 'season', 'episode', 'finale'}   # ... these count in the place's own film ("the trailer")
NAMES_KEPT = 1_000_000    # EK-023: a name is compared with each different "who" text once for the whole edit (2,802 texts, 150 names)
NO_BRANCH = (None, '', False)     # EK-023: (how far, another version, another title) of a source nobody can tell about
_words_cache = {}


def on():
    """settings "library_first" (default on): false = the research as before 2.1.0, the library never asked first."""
    return settings().get('library_first', True) is not False


def _norm(s):
    from .assets import _norm as n
    return n(s)


def _today():
    return datetime.date.today().isoformat()


@functools.lru_cache(maxsize=NAMES_KEPT)
def _whole(who, name):
    """`who` names this person whole: the name's words in order, or all of them in one part of it ("Devi Sita" for
    "Sita Devi")."""
    from .assets import names_it
    if names_it(who, name):
        return True
    words = set(_norm(name).split())
    return len(words) > 1 and any(words <= set(_norm(part).split()) for part in _people(who))


def _people(who):
    """The parts of a map's `who` that each name one person ("Ram, Sita (in the forest)" -> Ram | Sita | in the forest)."""
    from .library import WHO_SPLIT
    return [p for part in WHO_SPLIT.split(who or '') for p in re.split(r'[()\[\]]', part) if p.strip()]


@functools.lru_cache(maxsize=NAMES_KEPT)
def _shares_a_name(who, name):
    """One telling word of the name is in `who` (a first name, a surname; not a colour or a title), and it is not part of
    somebody else's name: the word beside it is no other name ("Ram Kumar" shares "Ram" with "Ram Gopal" and is not him)."""
    words = _norm(name).split()
    if any(w in WEAK_NAME_WORDS for w in words):       # "Mighty Thor" is not "Thor", "Black Widow" is not a black top:
        return False                                   # a name with a colour or a title in it must match whole
    telling = {w for w in words if len(w) >= 4}
    text = _norm(who)
    if not any(w in text for w in telling):            # (most texts: a quick no)
        return False

    def another_name(tok):
        w = (_norm(tok).split() or [''])[0]
        return tok[:1].isupper() and bool(w) and w not in words and w not in NOT_A_SURNAME
    for part in _people(who):
        toks = re.findall(r"[^\W\d_][^\s,]*", part)
        for i, t in enumerate(toks):
            if (_norm(t).split() or [''])[0] in telling and \
                    not any(another_name(toks[j]) for j in (i - 1, i + 1) if 0 <= j < len(toks)):
                return True
    return False


def names_moment(who, name, title='', films=()):
    """A moment's `who` names this person: the whole name (or an alias, asked for by itself); or one telling word of it, a
    surname or a first name, when the source's title names the person whole or a film they are in (EK-018: a shared
    first name alone put another person on the screen)."""
    if not who or not name:
        return False
    if _whole(who, name):
        return True
    return _shares_a_name(who, name) and (_titled(title, name) or any(_titled(title, f) for f in films if f))


@functools.lru_cache(maxsize=NAMES_KEPT)
def _titled(title, name, year=None):
    """A source's title names this film or person (assets.names_it, remembered: the same titles are asked for every place)."""
    from .assets import names_it
    return bool(title) and bool(name) and bool(names_it(title, name, year))


def place_film(item):
    """(title, year) of the film a place names, or (None, None)."""
    from .broll import _film_of
    return _film_of(item, None)


def in_its_film(item, title):
    """The source's title names the place's own film (a place without a film: False)."""
    film, year = place_film(item)
    return bool(film) and _titled(title, film, year)


@functools.lru_cache(maxsize=NAMES_KEPT)
def _shares_word(who, name):
    """Loosely the same name (one telling word in common): how a moment was matched before EK-018, for the dry run's words."""
    have = set(_norm(who).split())
    return any(w in have for w in _norm(name).split() if len(w) >= 4 and w not in WEAK_NAME_WORDS)


def _slug(s):
    return re.sub(r'[^a-z0-9]+', '-', _norm(s)).strip('-')[:50] or 'x'


# ---------------------------------------------------------------- related words (data/library_words.txt)

def related_words(path=None):
    """{word: {its related words}} from data/library_words.txt: a line "pyaar = love = romantic" makes the words in it
    related to each other. A missing file is fine."""
    path = Path(path or WORDS_FILE)
    try:
        stamp = (str(path), path.stat().st_mtime)
    except OSError:
        stamp = (str(path), None)
    if stamp in _words_cache:
        return _words_cache[stamp]
    out = {}
    try:
        for raw in path.read_text(encoding='utf-8').splitlines():
            ln = raw.strip()
            if not ln or ln.startswith('#') or '=' not in ln:
                continue
            group = [w.strip().lower() for w in ln.split('=') if w.strip()]
            for w in group:
                out.setdefault(w, set()).update(x for x in group if x != w)
    except OSError:
        pass
    _words_cache.clear()
    _words_cache[stamp] = out
    return out


def _tokens(text, skip=()):
    from .research import STOP as R_STOP
    seen, out = set(), []
    for w in re.findall(r'[^\W_]{3,}', str(text or '').lower()):
        if w in STOP or w in R_STOP or w in seen or w in skip:
            continue
        seen.add(w)
        out.append(w)
    return out


def fts_query(words, rel=None):
    """The full-text search for these words: each word OR its related words, all joined with OR (the more of them a
    moment has, the higher it ranks). None when there is nothing to ask."""
    rel = related_words() if rel is None else rel
    groups = []
    for w in words[:12]:
        alts = [w] + sorted(rel.get(w, ()))[:6]
        groups.append('(' + ' OR '.join('"' + a.replace('"', '') + '"' for a in alts) + ')')
    return ' OR '.join(groups) or None


# ---------------------------------------------------------------- subjects, their links, the researchers' answers

def _upsert_subject(con, sid, kind, name, aliases=()):
    row = con.execute('SELECT aliases FROM subjects WHERE id = ?', (sid,)).fetchone()
    have = json.loads(row[0]) if row and row[0] else []
    merged = list(dict.fromkeys(have + [a for a in aliases if a and a != name]))
    if row is None:
        con.execute('INSERT INTO subjects (id, kind, name, aliases, made) VALUES (?, ?, ?, ?, ?)',
                    (sid, kind, name, json.dumps(merged, ensure_ascii=False), _today()))
    elif merged != have:
        con.execute('UPDATE subjects SET aliases = ? WHERE id = ?', (json.dumps(merged, ensure_ascii=False), sid))


def _link(con, a, how, b):
    if how in ('part_of', 'is_a') and con.execute("SELECT 1 FROM subject_links WHERE a = ? AND how = ? AND by = 'you'",
                                                  (a, how)).fetchone():
        return                                           # EK-023: put by hand: that wins
    con.execute("INSERT OR IGNORE INTO subject_links (a, how, b, by, made) VALUES (?, ?, ?, 'plan', ?)", (a, how, b, _today()))


def plan_subjects(pdir):
    """The people, characters and films of a plan, with their other spellings and links, read from the plan alone ->
    ({id: (kind, name, [aliases])}, {(a, how, b)}). Nothing is written."""
    from . import broll, librarytree, searchsteps as ss
    pdir = Path(pdir)
    plan = load_json(pdir / 'plan.json', {}) or {}
    film = film_of(plan, load_json(pdir / 'project.json', {}))
    subs, links, versions = {}, set(), []
    for it in plan.get('items') or []:
        if it.get('dropped') or not broll.wants_footage(it):
            continue
        ch, actor = broll.who_of(it)
        title, year = broll._film_of(it, film)
        need = it.get('need') if isinstance(it.get('need'), dict) else {}
        ids = {}
        for kind, name in (('character', ch), ('person', actor)):
            if name:
                ids[kind] = f'{kind}:{_slug(name)}'
                subs[ids[kind]] = (kind, name, list(dict.fromkeys(subs.get(ids[kind], (0, 0, []))[2] + ss.variants(name, need))))
        if title:
            ids['film'] = 'film:' + _slug(f'{title} {year or ""}')
            subs[ids['film']] = ('film', f'{title} ({year})' if year else title, [title])
        if 'character' in ids and 'person' in ids:
            links.add((ids['character'], 'played_by', ids['person']))
        if 'character' in ids and 'film' in ids:
            links.add((ids['character'], 'in', ids['film']))
        fr = (it.get('subject') or {}).get('franchise') or ''
        for one in (fr if isinstance(fr, list) else re.split(r'\s+\+\s+', str(fr))) if 'film' in ids else []:
            if str(one).strip():                         # (a crossover names two: "A + B")
                fid = librarytree.franchise_id(one)
                subs[fid] = ('franchise', librarytree.franchise_name(one), [])
                links.add((ids['film'], 'part_of', fid))
        medium = librarytree.MEDIA.get(str((it.get('subject') or {}).get('medium') or '').strip().lower())
        if medium and 'film' in ids:                     # EK-023: a game or an anime, said by the planner
            subs[medium] = ('type', librarytree.TYPES[medium], [])
            links.add((ids['film'], 'is_a', medium))
        if len(ids) == 3 and librarytree.on():           # ... and who plays this character in this title: one version of him
            versions.append((ids['character'], ids['person'], ids['film']))
    names = {sid: x[1] for sid, x in subs.items()}
    for ch, actor, title in versions:
        vid, name = librarytree.version_row(names, ch, actor, title)
        subs[vid] = ('version', name, [])
        links |= {(vid, 'version_of', ch), (vid, 'in', title), (vid, 'played_by', actor)}
    return subs, links


def record_subjects(pdir, ask=True):
    """The people, characters and films of this plan kept in the library with their other spellings and their links
    (a character played_by a person; a character in a film; a film part_of a franchise) -> how many subjects. Adds,
    never deletes; a plan with nothing to keep, or a library that can't be written, is no stop. EK-023: its new titles
    get their branch (ask: TMDB and Wikidata, once for each title)."""
    from . import library, librarytree
    try:
        subs, links = plan_subjects(pdir)
        with library.connect(write=True) as con:
            for sid, (kind, name, aliases) in subs.items():
                _upsert_subject(con, sid, kind, name, aliases)
            for a, how, b in links:
                _link(con, a, how, b)
        librarytree.keep_up(ask)
        return sum(1 for kind, _n, _a in subs.values() if kind not in ('version', 'type'))
    except library.NotInTests:
        raise
    except Exception as e:
        print(f'   ! the people of this plan could not be kept in the library ({e}); the edit goes on', flush=True)
        return 0


def tag_sources(g, assets_):
    """A subject's sources (the pool) remembered as about that subject (source_subjects)."""
    from . import library
    try:
        with library.connect(write=True) as con:
            for name in g.get('names') or []:
                row = con.execute('SELECT id FROM subjects WHERE kind IN (?, ?) AND (lower(name) = ?)',
                                  ('character', 'person', name.lower())).fetchone()
                if row:
                    for aid in assets_:
                        con.execute('INSERT OR IGNORE INTO source_subjects (source, subject) VALUES (?, ?)', (aid, row[0]))
    except library.NotInTests:
        raise
    except Exception:
        return


def keep_answers(pdir):
    """The researchers' answers (research-NN.json) kept in the library for every later video -> how many subjects:
    what the person's best films are, the links, the searches, what was not found, with the date. One row for each
    person and video; again the same video = the row is replaced by the newer answer."""
    from . import library, research
    pdir = Path(pdir)
    n = 0
    try:
        subs = {g['key']: g for g in research.subjects(pdir)}
        with library.connect(write=True) as con:
            for f in sorted(research.rdir(pdir).glob('research-*.json')):
                if f.name == COVER_FILE:
                    continue
                for s in (load_json(f, {}) or {}).get('subjects') or []:
                    g = subs.get((s or {}).get('key'))
                    if not g:
                        continue
                    data = {k: s.get(k) for k in ('works', 'links', 'searches', 'items', 'not_found', 'notes', 'site')
                            if s.get(k)}
                    con.execute('INSERT INTO research (subject, project, date, need, names, data) VALUES (?, ?, ?, ?, ?, ?) '
                                'ON CONFLICT(subject, project) DO UPDATE SET date = excluded.date, need = excluded.need, '
                                'names = excluded.names, data = excluded.data',
                                (g['key'], pdir.name, _today(), s.get('need'),
                                 '|'.join(_norm(x) for x in g['names']), json.dumps(data, ensure_ascii=False)))
                    n += 1
    except library.NotInTests:
        raise
    except Exception as e:
        print(f'   ! the researchers\' answers could not be kept in the library ({e})', flush=True)
    return n


def earlier_research(names, skip_project=None):
    """The kept answers about this person or film from earlier videos, newest first: [{'project', 'date', 'need',
    'data'}]."""
    from . import library
    want = {_norm(x) for x in names if _norm(x)}
    out = []
    with library.connect() as con:
        for project, date, need, nm, data in con.execute(
                'SELECT project, date, need, names, data FROM research ORDER BY date DESC, id DESC'):
            if project != skip_project and want & set((nm or '').split('|')):
                out.append({'project': project, 'date': date, 'need': need, 'data': json.loads(data or '{}')})
    return out


# ---------------------------------------------------------------- about and looked: everything known about a source

def _notes(raw):
    try:
        x = json.loads(raw or '[]')
        return x if isinstance(x, list) else []
    except ValueError:
        return []


def note_about(aid, text, by='judge', project=None):
    """What a source is as a whole (what it is, its vibe, who is in it, its quality), by whoever looked at it. Newest
    first, at most 3 kept (the same words are not added twice) -> True when kept."""
    from . import library
    text = ' '.join(str(text or '').split())[:300]
    if not text:
        return False
    with library.connect(write=True) as con:
        row = con.execute('SELECT about FROM sources WHERE id = ?', (aid,)).fetchone()
        if row is None:
            return False
        have = _notes(row[0])
        if any(n.get('text') == text for n in have):
            return False
        have.insert(0, {'text': text, 'by': by, 'project': project, 'date': _today()})
        con.execute('UPDATE sources SET about = ? WHERE id = ?', (json.dumps(have[:3], ensure_ascii=False), aid))
    return True


def note_looked(aid, why, project=None, item=None, by='judge'):
    """Something seen and not picked, and why ("the wrong person", "a studio logo"): a later video skips it, or picks
    it when that is what it needs. At most 12 kept; the same reason for the same place is not added twice."""
    from . import library
    why = ' '.join(str(why or '').split())[:200]
    if not why:
        return False
    with library.connect(write=True) as con:
        row = con.execute('SELECT looked FROM sources WHERE id = ?', (aid,)).fetchone()
        if row is None:
            return False
        have = _notes(row[0])
        if any(n.get('why') == why and n.get('project') == project and n.get('item') == item for n in have):
            return False
        have.insert(0, {'why': why, 'project': project, 'item': item, 'by': by, 'date': _today()})
        con.execute('UPDATE sources SET looked = ? WHERE id = ?', (json.dumps(have[:12], ensure_ascii=False), aid))
    return True


def notes_of(aid):
    """{'about': [..], 'looked': [..]} of a source."""
    from . import library
    with library.connect() as con:
        row = con.execute('SELECT about, looked FROM sources WHERE id = ?', (aid,)).fetchone()
    return {'about': _notes(row[0]), 'looked': _notes(row[1])} if row else {'about': [], 'looked': []}


def keep_judge_notes(pdir, judged, finds):
    """The judges' answers (judge-NN.json, already read) -> `about` and `looked` in the library. A judge may write
    "looked": [{"item", "c", "why"}] and "about": [{"c" or "source", "text"}]; with none of that, an item it picked
    nothing for (`pick: null` and a why) puts its why on the library video candidates shown for it. EK-018: an `about` with
    "low": "filmed in a cinema hall" marks that source as low quality (no number sees it). -> how many notes."""
    n = 0
    project = Path(pdir).name
    by_c = {}
    for iid, f in (finds or {}).items():
        for c in (f or {}).get('candidates') or []:
            by_c[(iid, c.get('c'))] = c
            by_c.setdefault(('*', c.get('c')), c)
    try:
        for d in judged:
            told = set()
            for x in d.get('looked') or []:
                c = by_c.get((x.get('item'), x.get('c')))
                if c and not c.get('still') and note_looked(c['asset'], x.get('why'), project, x.get('item')):
                    n += 1
                told.add(x.get('item'))
            for x in d.get('about') or []:
                ref = str(x.get('c') or x.get('source') or '')
                c = by_c.get(('*', ref))
                aid = c['asset'] if c else (ref if ':' in ref else None)
                if aid and note_about(aid, x.get('text'), 'judge', project):
                    n += 1
                if aid and isinstance(x.get('low'), str) and x['low'].strip():
                    from . import lowquality
                    n += lowquality.set_mark(aid, True, x['low'], by='a judge')
            for p in d.get('picks') or []:
                iid = p.get('item')
                if p.get('pick') or iid in told or not p.get('why'):
                    continue
                for c in ((finds or {}).get(iid) or {}).get('candidates') or []:
                    if c.get('library') and not c.get('still') and note_looked(c['asset'], p['why'], project, iid):
                        n += 1
    except Exception as e:
        if e.__class__.__name__ == 'NotInTests':
            raise
    return n


# ---------------------------------------------------------------- the snapshot: everything the ranking reads, once

class Snapshot:
    """The library as the ranking reads it: moments of sources the video can use, who used what, the subjects and their
    links, the notes, and the full-text index (rebuilt when the moments change). Read once for a whole video."""

    def __init__(self, project=None, pdir=None):
        from . import library
        self.project = project
        self.moments, self.sources, self.recent, self.used = [], {}, [], {}
        self.subjects, self.links, self.fts = {}, [], False
        self._ranks, self._mvec, self._sims = {}, {}, {}
        self._them, self._theirs, self._roles, self.others = {}, {}, {}, {}
        self.tree, self._places, self._far, self._asked = None, {}, {}, (None, None)     # EK-023: the branches (librarytree.py)
        from . import librarytree, linknames, lowquality, sorttitles
        self.low_last, self.low, self.videos = lowquality.on(), {}, []
        self.climb, self.steps, self.heights = lowquality.climb_on(), {}, {}      # EK-024: how far each source is from the official one
        with library.connect() as con:
            who = sorttitles.who_is_in(con)                      # EK-031: who a helper read out of a title that names nobody
            for aid, title, official, folder, status, low, data in con.execute(
                    'SELECT id, title, official, folder, status, low, data FROM sources ORDER BY rowid'):
                rec = json.loads(data or '{}')
                g, why = lowquality.grade(aid, rec, low) if self.low_last else ('ok', '')
                if g == 'low':
                    self.low[aid] = why
                self.steps[aid], self.heights[aid] = lowquality.step(aid, rec, low), rec.get('height')
                names = linknames.known_title(title, rec)
                names = f'{names} ({who[aid]})'.strip() if aid in who else names
                if folder and names and not aid.startswith(NO_MOMENTS):        # (for by_title: videos with a title, or a
                    self.videos.append({'id': aid, 'title': names, 'official': bool(official), 'folder': folder,    # name)
                                        'status': status or 'ok', 'link': bool(linknames.said(rec))})
            self.better = lowquality.replaced(con) if self.low_last else {}
            for r in con.execute('SELECT id, kind, name, aliases FROM subjects'):
                self.subjects[r[0]] = {'id': r[0], 'kind': r[1], 'name': r[2], 'aliases': json.loads(r[3] or '[]')}
            self.links = [ln for ln in con.execute('SELECT a, how, b FROM subject_links').fetchall()
                          if not ln[0].startswith('version:')]         # (the versions are the tree's)
            if librarytree.on():
                self.tree = librarytree.Tree(con)
            for r in con.execute('SELECT id, title, official, status, platform, folder, about, looked, data FROM sources '
                                 'WHERE id IN (SELECT DISTINCT source FROM moments WHERE latest = 1)'):
                if r[0].startswith(NO_MOMENTS):          # (a picture or a GIF has no moments to offer)
                    continue
                self.sources[r[0]] = {'id': r[0], 'title': linknames.known_title(r[1], json.loads(r[8] or '{}')),
                                      'official': bool(r[2]), 'status': r[3] or 'ok',
                                      'platform': r[4], 'folder': r[5], 'about': _notes(r[6]), 'looked': _notes(r[7])}
            for r in con.execute('SELECT id, source, start_s, end_s, who, what, mood, shot, bad FROM moments '
                                 'WHERE latest = 1 ORDER BY id'):
                if r[1] in self.sources:
                    self.moments.append({'id': r[0], 'source': r[1], 's': {'a': r[2], 'b': r[3], 'who': r[4] or '',
                                         'what': r[5] or '', 'mood': r[6] or 'other', 'shot': r[7] or '', 'bad': r[8] or ''}})
            order = con.execute('SELECT project, MAX(date) FROM uses GROUP BY project ORDER BY MAX(date) DESC').fetchall()
            self.recent = [p for p, _ in order if p and p != project][:USED_LAST]
            for src, proj, item, date in con.execute('SELECT source, project, item, date FROM uses ORDER BY date DESC, id DESC'):
                self.used.setdefault(src, []).append({'project': proj, 'item': item, 'date': date})
        if pdir is not None:
            self.add_plan(pdir)
        self._index_words()
        self._index_meaning()

    def add_plan(self, pdir):
        """The plan's own people, characters and films with their links, in memory (nothing is written): a dry run knows
        that a character is played by this actor before anything was kept."""
        subs, links = plan_subjects(pdir)
        for sid, (kind, name, aliases) in subs.items():
            cur = self.subjects.get(sid)
            if cur:
                cur['aliases'] = list(dict.fromkeys(cur['aliases'] + aliases))
            else:
                self.subjects[sid] = {'id': sid, 'kind': kind, 'name': name, 'aliases': aliases}
        self.links = list(set(map(tuple, self.links)) | {ln for ln in links if not ln[0].startswith('version:')})
        if self.tree:
            self.tree.add(subs, links)
            self._places, self._far, self._asked = {}, {}, (None, None)

    # ---- EK-023: the branches

    def place(self, item):
        """The branch a place asks for (librarytree.Tree.place), or None: no title named, or settings "library_tree": false."""
        if not self.tree:
            return None
        if self._asked[0] is not item:                    # (the same place, asked for each of its moments)
            key = json.dumps([item.get('subject'), item.get('need')], sort_keys=True, ensure_ascii=False)
            if key not in self._places:
                self._places[key] = {**x, 'key': key} if (x := self.tree.place(item)) else None
            self._asked = (item, self._places[key])
        return self._asked[1]

    def branch_of(self, item, aid):
        """(how far a source is from a place, or None when nobody can tell; why it shows another version of its character or
        ''; surely another title?): librarytree.Tree, remembered."""
        place = self.place(item)
        if place is None:
            return NO_BRANCH
        far = self._far.setdefault(place['key'], {})
        if aid not in far:
            far[aid] = (self.tree.tier(place, aid), self.tree.other_version(place, aid), self.tree.another_title(place, aid))
        return far[aid]

    def other_version(self, item, aid, who):
        """Why this moment is another version of the place's character ('' = it may be offered): never when the moment names
        the place's own actor."""
        from .broll import who_of
        why = self.branch_of(item, aid)[1]
        return '' if why and (actor := who_of(item)[1]) and _whole(who or '', actor) else why

    def its_film(self, item, aid, title, film=None):
        """This source is of the place's own film: its label says so, else its title names the film."""
        far, _why, another = self.branch_of(item, aid)
        if far == 0 or another:
            return far == 0
        return _titled(title, film) if film else in_its_film(item, title)

    # ---- the full-text index

    def _index_words(self):
        from . import library
        stamp = f'{len(self.moments)}:{self.moments[-1]["id"] if self.moments else 0}:{len(self.subjects)}'
        try:
            with library.connect() as con:
                if library._meta(con, 'words_stamp') == stamp and library.has_words(con):
                    self.fts = True
                    return
            if not library.has_fts():
                return
            alias = self._alias_text()
            rows = []
            for m in self.moments:
                s, src = m['s'], self.sources[m['source']]
                extra = ' '.join(alias.get(_norm(w), '') for w in re.split(r'[,;/&]| and ', s['who']) if w.strip())
                rows.append((' '.join([s['what'], s['who'], s['mood'], s['shot'], src['title'], extra]), m['id']))
            with library.connect(write=True) as con:
                con.execute('DELETE FROM words')
                con.executemany('INSERT INTO words (text, moment) VALUES (?, ?)', rows)
                library._set_meta(con, 'words_stamp', stamp)
            self.fts = True
        except library.NotInTests:
            raise
        except Exception:
            self.fts = False

    def _alias_text(self):
        out = {}
        for sub in self.subjects.values():
            if sub['kind'] in ('person', 'character'):
                text = ' '.join([sub['name']] + sub['aliases'])
                for nm in [sub['name']] + sub['aliases']:
                    out[_norm(nm)] = text
        return out

    def _index_meaning(self):
        """010 phase 5: each moment's vector (meaning.py), kept in the database, made only for new or changed moments.
        Nothing when settings "library_meaning" is false or the model can't be had: words alone, as before."""
        from . import library, meaning
        if not self.moments or not meaning.on():
            return
        rows = [(m['id'], meaning.moment_text(m['s'], self.sources[m['source']]['title'])) for m in self.moments]
        try:
            with library.connect() as con:
                self._mvec = meaning.vectors(con, rows)
        except library.NotInTests:
            raise
        except Exception as e:
            print(f'   ! the search by meaning is left out ({type(e).__name__}: {str(e)[:120]}): words alone', flush=True)
            self._mvec = {}

    def meanings_for(self, item, names, films=()):
        """010 phase 5: {moment id: cosine} of the moments that name these people, to this place's words; {} without
        the search by meaning."""
        key = (item.get('id'), item.get('what'))
        if key in self._sims or not self._mvec:
            return self._sims.get(key, {})
        from . import meaning
        named = [m['id'] for m in self._of_them(item, names, films)[0] if m['id'] in self._mvec]
        text = ' '.join([item.get('what') or '', item.get('also_ok') or ''] + list(item.get('look_for') or [])).strip()
        q = meaning.embed([text], 'query') if named and text else None
        self._sims[key] = {mid: float(self._mvec[mid] @ q[0]) for mid in named} if q is not None else {}
        return self._sims[key]

    def ranks(self, item, own=()):
        """{moment id: position} of the moments whose words match this place, best first (BM25)."""
        key = (item.get('id'), item.get('what'))
        if key in self._ranks:
            return self._ranks[key]
        from . import library
        own = {w for x in own for w in _tokens(x)}
        words = _tokens(' '.join([item.get('what') or '', item.get('also_ok') or ''] + list(item.get('look_for') or [])), own)
        q, out = fts_query(words), {}
        if q and self.fts:
            try:
                with library.connect() as con:
                    for k, (mid,) in enumerate(con.execute(
                            'SELECT moment FROM words WHERE words MATCH ? ORDER BY bm25(words) LIMIT 300', (q,))):
                        out[mid] = k
            except Exception as e:
                if e.__class__.__name__ == 'NotInTests':
                    raise
        self._ranks[key] = out
        return out

    # ---- subjects

    def _find(self, name, kinds):
        n = _norm(name)
        if not n:
            return None
        for sub in self.subjects.values():
            if sub['kind'] in kinds and n in {_norm(x) for x in [sub['name']] + sub['aliases']}:
                return sub
        return None

    def names_for(self, g):
        """(who-names, film titles) for a subject of the plan: the names, their other spellings, the person a character
        is played by (and the characters a person plays), the films they are in. A name is kept as the kind it was
        recorded as: films go to the titles, people and characters to the names."""
        from . import searchsteps as ss
        names = list(g.get('names') or [])
        films = [t for t, _ in g.get('films') or [] if t]
        has_actor = any(self._find(nm, ('person',)) for nm in names)
        extra = []
        for nm in list(names):
            extra += ss.variants(nm, {})[1:]
            sub = self._find(nm, ('person', 'character'))
            if not sub:
                continue
            extra += sub['aliases']
            for a, how, b in self.links:
                if how == 'played_by' and a == sub['id'] and b in self.subjects and not has_actor:
                    extra += [self.subjects[b]['name']] + self.subjects[b]['aliases']      # (a character the plan gives no
                elif how == 'played_by' and b == sub['id'] and a in self.subjects:         # actor for: every actor's footage;
                    extra += [self.subjects[a]['name']] + self.subjects[a]['aliases']      # with an actor: his own only)
                if how == 'in' and a == sub['id'] and b in self.subjects:
                    films.append(re.sub(r'\s*\(\d{4}\)$', '', self.subjects[b]['name']))
        names += [x for x in extra if x and _norm(x)]
        return list(dict.fromkeys(names)), list(dict.fromkeys(films))

    def rivals(self, g):
        """(the other actors who played this group's character, the actors of this group): a source titled with a rival
        and not with the group's own actor is somebody else's Jean Grey."""
        mine = [nm for nm in g.get('names') or [] if self._find(nm, ('person',))]
        others = []
        for nm in g.get('names') or []:
            sub = self._find(nm, ('character',))
            if not sub:
                continue
            for a, how, b in self.links:
                if how == 'played_by' and a == sub['id'] and b in self.subjects:
                    p = self.subjects[b]
                    if _norm(p['name']) not in {_norm(x) for x in mine}:
                        others += [p['name']] + p['aliases']
        return others, mine

    def other_roles(self, item):
        """EK-018: the names of the other characters this place's actor plays, normalised: the actor's Ravan is not his
        Vibhishan. Two characters of one actor in the same film are one person under two names, so they stay."""
        from . import searchsteps as ss
        from .broll import who_of
        ch, actor = who_of(item)
        key = (ch, actor)
        if key in self._roles:
            return self._roles[key]
        out = set()
        me = self._find(actor, ('person',)) if ch and actor else None
        if me:
            mine = self._find(ch, ('character',))
            in_films = {}
            for a, how, b in self.links:
                if how == 'in':
                    in_films.setdefault(a, set()).add(b)
            here = in_films.get(mine['id'], set()) if mine else set()
            for a, how, b in self.links:
                if how != 'played_by' or b != me['id'] or a not in self.subjects or (mine and a == mine['id']):
                    continue
                if not here & in_films.get(a, set()):
                    out |= {_norm(x) for x in [self.subjects[a]['name']] + self.subjects[a]['aliases']}
            own = [ch, actor] + ss.variants(ch, {}) + me['aliases'] + (mine['aliases'] if mine else [])
            out -= {_norm(x) for x in own} | {''}              # ('': a name in Devanagari letters)
        self._roles[key] = frozenset(out)
        return self._roles[key]

    def is_them(self, item, who, title, names, films=()):
        """This moment shows the place's person (names_moment for each of their names); another role of the actor only in
        the place's own film."""
        return bool(who) and self._asks(item, names, films)(who, title)

    def _asks(self, item, names, films=()):
        """is_them() for one place: f(who, title) -> bool, every answer remembered (places that ask for the same person in
        the same film share them: a plan has 140 places, a library thousands of moments)."""
        roles = self.other_roles(item)
        key = (roles, place_film(item) if roles else None, tuple(names), tuple(films))
        if key not in self._them:
            memo, mine = {}, [x for x in names if x and _norm(x) not in roles]
            others = [x for x in names if x and _norm(x) in roles]

            def ask(who, title):
                k = (who, title)
                if k not in memo:
                    if who not in memo:               # (the same who text comes in many videos: its names compared once)
                        memo[who] = (any(_whole(who, x) for x in mine), [x for x in mine if _shares_a_name(who, x)],
                                     any(_whole(who, x) for x in others))
                    whole, shared, other = memo[who]
                    memo[k] = bool(who) and (whole or any(names_moment(who, x, title, films) for x in shared) or
                                             other and in_its_film(item, title))
                return memo[k]
            self._them[key] = ask
        return self._them[key]

    def _of_them(self, item, names, films=()):
        """(the library's moments that show this place's person, the first who-text that only shares a word of the name):
        looked through once for every person and film a plan asks for (EK-023), not once for every place."""
        ask = self._asks(item, names, films)
        if ask not in self._theirs:
            mine, other = [], None
            for m in self.moments:
                who = m['s']['who']
                if who and ask(who, self.sources[m['source']]['title']):
                    mine.append(m)
                elif who and other is None and any(_shares_word(who, x) for x in names if x):
                    other = who
            self._theirs[ask] = (mine, other)
        return self._theirs[ask]

    def sure_of(self, item, s, title, films=(), aid=None):
        """EK-018: enough to cover a place without looking further: the person's full name (on screen or in the title), or
        the character together with the film (a character's one name, "Hanuman", is played by many). A place that says
        its film in what to show also needs that film."""
        from .broll import who_of
        ch, actor = who_of(item)
        film, _year = place_film(item)
        who, here = s.get('who') or '', self.its_film(item, aid, title) if aid else in_its_film(item, title)
        if film and _titled(item.get('what') or '', film) and not here:
            return False
        if actor and (_whole(who, actor) or _titled(title, actor)):
            return True
        if ch and len(_norm(ch).split()) > 1 and _whole(who, ch) and not (aid and self.branch_of(item, aid)[0] == 2):
            return True                                         # (EK-023: not a namesake from another franchise)
        return here or (not film and any(_titled(title, f) for f in films if f)) or not (ch or actor)

    # ---- EK-018: low quality last, and the library's own titles

    def is_low(self, aid):
        """Why this source is low quality ('' when it isn't, or with settings "library_low_last": false)."""
        return self.low.get(aid, '')

    def measured(self, aid):
        """is_low(), after measuring a source nobody measured yet (once; it is about to cover a place)."""
        if self.low_last and aid not in self.low:
            from . import library, lowquality
            try:
                why = lowquality.measure(aid)
            except library.NotInTests:
                raise
            except Exception:
                why = ''                                  # (a file that can't be read: as if it was never measured)
            if why:
                self.low[aid] = why
        return self.is_low(aid)

    def better_copy(self, aid, a, item):
        """The source that was chosen instead of this low-quality moment, when it is not to be offered here again: at this
        very place, or (surely the same scene) anywhere, as long as the better one can still be had. None = offer it. EK-024: a
        clear moment too, when an official video of the library shows the very same pictures (sameshot.py)."""
        from . import lowquality
        low = self.is_low(aid)
        for b in self.better.get((aid, round(float(a), 2)), []) if low or self.climb else []:
            if not low and b.get('how') != 'same pictures' or b.get('how') == 'same pictures' and not self.climb:
                continue
            here = b['project'] == self.project and b['item'] == item.get('id')
            if b.get('how') == 'same pictures' and (self.is_low(b['better']) or not lowquality.not_smaller(
                    self.heights.get(b['better']), self.heights.get(aid))):
                continue                                          # (measured since: it is no clearer than the old one)
            if (here or b['scene']) and (b['better'] not in self.sources or self.usable(b['better'])[0]):
                return b['better']
        return None

    def low_link(self, item, names, films=()):
        """EK-024: a low-quality link of his that was given for this place's person (linknames.py) and that nobody has mapped yet,
        as the low moment that comes last here: a better copy is searched first. None when there is none on this computer."""
        from . import assets
        film, year = place_film(item)
        for v in self.videos if self.climb else []:
            if not (v['link'] and self.is_low(v['id']) and v['id'] not in self.sources and v['status'] == 'ok'):
                continue
            if not any(_titled(v['title'], x) for x in names if x) or self.branch_of(item, v['id'])[1] or \
                    (film and not self.its_film(item, v['id'], v['title'])):
                continue
            folder = assets.library() / v['folder']
            if (folder / 'video.mp4').exists() or (folder / 'search.mp4').exists():
                dur = float(item.get('dur', 3.0) or 3.0)
                return {'asset': v['id'], 'title': v['title'], 'a': 0.0, 'b': dur, 'low': self.is_low(v['id']), 'link': True,
                        's': {'a': 0.0, 'b': dur, 'who': '', 'what': str(item.get('what') or ''), 'mood': 'other'}}
        return None

    def best_step(self, item, names, films=()):
        """EK-024: how far the library got for this place's person, in this place's branch: (the best step, that source) of
        the moments that show them and his links with their name; (None, None) when it has nothing of them."""
        best = (None, None)
        theirs = [m['source'] for m in self._of_them(item, names, films)[0] if not m['s']['bad']
                  and not self.other_version(item, m['source'], m['s']['who'])]
        theirs += [v['id'] for v in self.videos if v['link'] and any(_titled(v['title'], x) for x in names if x)]
        for aid in dict.fromkeys(theirs):
            if self.branch_of(item, aid)[0] == 2 or (aid in self.sources and not self.usable(aid)[0]):
                continue
            if best[0] is None or self.steps.get(aid, 2) > best[0]:
                best = (self.steps.get(aid, 2), aid)
        return best

    def by_title(self, item, names, films=(), skip=(), n=TITLES_SHOWN):
        """EK-018: the library's own videos whose title names this place's film or person and shares a word with what it
        asks for ("the trailer" too, in the place's own film), or names both, or is an official video of the film:
        [{'asset', 'title', 'official'}], best first (19 clips of one edit came from videos the library had already,
        never mapped, and were searched on the internet again). Only what is on this computer; a low-quality one never."""
        from . import assets
        film, year = place_film(item)
        roles = self.other_roles(item)
        own = [x for x in names if x and _norm(x) not in roles]
        mine = {w for x in own + [film or ''] for w in _tokens(x)}
        asked = ' '.join([item.get('what') or '', item.get('also_ok') or ''] + list(item.get('look_for') or [])
                         + [str(q) for q in (item.get('search') or [])])
        want = set(_tokens(asked, mine))
        want, kinds = want - TITLE_NOISE - TITLE_KINDS, want & TITLE_KINDS
        exact = bool(film) and _titled(item.get('what') or '', film)      # the place says its film: only that film's videos
        got = []
        for v in self.videos:
            if v['id'] in skip or v['status'] != 'ok' or self.is_low(v['id']):
                continue
            if self.branch_of(item, v['id'])[1]:
                continue                                  # EK-023: another version of the character (the game's)
            of_film = bool(film) and self.its_film(item, v['id'], v['title'])
            of_them = any(_titled(v['title'], x) for x in own)
            if not (of_film or (of_them and not exact)):
                continue
            has = set(_tokens(v['title'], mine))
            words = len(want & has) + (len(kinds & has) if of_film else 0)
            if not words and not (of_film and (of_them or v['official'])):
                continue
            got.append((words + 2 * of_film + of_them, v['official'], v))
        got.sort(key=lambda x: (-x[0], not x[1]))
        out = []
        for _, _, v in got:
            folder = assets.library() / v['folder']
            if (folder / 'search.mp4').exists() or (folder / 'video.mp4').exists():
                out.append({'asset': v['id'], 'title': v['title'], 'official': v['official']})
                if len(out) >= n:
                    break
        return out

    # ---- a moment's place in the ranking

    def usable(self, aid):
        """A gone source with no piece or copy left on this computer is never offered (its place gets the normal
        search). -> (usable, gone)."""
        from . import assets
        src = self.sources[aid]
        if src['status'] != 'gone':
            return True, False
        folder = assets.library() / src['folder'] if src.get('folder') else None
        has = bool(folder and folder.is_dir() and (any(folder.glob('piece-*.mp4')) or (folder / 'search.mp4').exists()))
        return has, not has

    def history(self, aid):
        """('used in ramayan-review (2026-12-10)' or '', moved down?) for the last videos only."""
        rec = [u for u in self.used.get(aid, []) if u.get('project') in self.recent]
        if not rec:
            old = [u for u in self.used.get(aid, []) if u.get('project') and u.get('project') != self.project]
            return (f"used in {old[0]['project']} ({old[0].get('date') or '?'})" if old else ''), False
        return f"used in {rec[0]['project']} ({rec[0].get('date') or '?'}), one of your last {USED_LAST} videos", True

    def moment_bonus(self, aid, s, item, own=(), mid=None, films=()):
        """-> (the points added to the fit, a note for the judge), or (None, why) when the moment is never offered."""
        ok, _ = self.usable(aid)
        if not ok:
            return None, 'gone'
        dur = float(item.get('dur', 3.0) or 3.0)
        length = float(s['b']) - float(s['a'])
        if length < SHORT_ENOUGH * dur:
            return None, 'too short'
        pts, notes = 0.0, []
        if length < dur:
            pts -= 0.5
        if mid is None:
            mid = next((m['id'] for m in self.moments if m['source'] == aid and abs(m['s']['a'] - s['a']) < 0.01), None)
        pos = self.ranks(item, own).get(mid)
        if pos is not None:
            pts += max(0.0, WORDS_UP - 0.1 * pos)
            notes.append('words match')
        title = self.sources[aid]['title']
        if any(_titled(title, f) for f in films if f):
            pts += LINKED_UP
        used, down = self.history(aid)
        if used:
            notes.append(used)
        if down:
            pts -= USED_DOWN
        looked = [n for n in self.sources[aid]['looked'] if n.get('project') != self.project]
        if looked:
            pts -= LOOKED_DOWN
            notes.append(f'looked at before and passed over: "{looked[0].get("why")}" ({looked[0].get("project") or "?"})')
        if self.tree and (said := self.tree.said(self.place(item), aid)):      # EK-023: the judge sees another franchise at once
            notes.append(said)
        about = self.sources[aid]['about']
        if about:
            notes.append(f'about the video: {about[0].get("text")}')
        return pts, '; '.join(notes)

    def rank(self, item, names, films, playful, taken=None, n=SHOWN, rivals=((), ())):
        """The best library moments for one place: [{'asset', 'title', 'a', 'b', 'fit', 'total', 'note', 's', 'mid'}],
        best first, and the gone sources whose moments would have fit ([aid]). A moment already offered to another place
        of the subject (taken) goes down by 1, as in the maps' own ranking. 010 phase 5, with the search by meaning: the
        moments that pass are ordered by their points (words, mood, used before ...) and by their meaning together
        (Reciprocal Rank Fusion: each order has an equal say; 'meaning' in each); the points, and so whether a place
        counts as covered, stay as before. An exact scene in other words: the person's closest moment in meaning
        (MEANING_RESCUE) still goes to the judge ('meaning_only': never covering the place). EK-018: a low-quality moment
        ('low': why) comes after all the others, one of them past the first n; a moment that shares a name and is somebody
        else's is left out (its words in self.others, for the dry run). EK-023: the place's own branch first: the moments of
        its title and the ones not sorted yet, then its franchise, then everything; it goes wider until a branch has a good
        one, and the wider ones only fill up what is left of n."""
        from . import research
        taken = taken if taken is not None else set()
        gone, light = [], playful
        other_actors, my_actors = rivals
        film = str((item.get('subject') or {}).get('title') or '')
        sims, (theirs, other) = self.meanings_for(item, names, films), self._of_them(item, names, films)
        if other:
            self.others.setdefault(item.get('id'), other)

        def entry(m):
            """One moment as the judge would get it, or None when it is never offered to this place."""
            aid, s = m['source'], m['s']
            title = self.sources[aid]['title']
            if any(_titled(title, r) for r in other_actors) and not any(_titled(title, x) for x in my_actors):
                return None                               # another actress's Jean Grey: not this place's
            if self.other_version(item, aid, s['who']):
                return None                               # EK-023: the game's, for a place about the film
            fit = research._fit(item, title, {**s, 'a': s['a'], 'b': s['b']}, names, light)
            alone = fit is None and self.by_meaning_alone(item, names, aid, s, title, films)
            if alone:
                fit = 1.0                                 # 010 phase 5: that scene in other words
            if fit is None or self.better_copy(aid, s['a'], item):
                return None
            pts, note = self.moment_bonus(aid, s, item, names, m['id'], films)
            if pts is None:
                if note == 'gone' and aid not in gone:
                    gone.append(aid)
                return None
            total = fit + pts - (1.0 if (aid, s['a']) in taken else 0.0)
            if m['id'] in sims:
                note = '; '.join(x for x in (note, f"meaning {sims[m['id']]:.2f}" + (' (by meaning alone)' if alone else ''))
                                 if x)
            return {'asset': aid, 'title': title, 'a': s['a'], 'b': s['b'], 'fit': round(fit, 2),
                    'total': round(total, 2), 'note': note, 's': s, 'mid': m['id'],
                    'film_ok': not film or self.its_film(item, aid, title, film), 'meaning': sims.get(m['id']),
                    'meaning_only': alone, 'sure': self.sure_of(item, s, title, films, aid), 'low': self.is_low(aid)}
        parts, found = [[]], False
        for group in self._by_branch(item, theirs):
            got = [(k, c) for k, m in group if (c := entry(m))]
            if found:
                parts.append(got)
            else:
                parts[0] += got
            found = found or any(self.branch_of(item, c['asset'])[0] is not None and (c['asset'], c['a']) not in taken
                                 and good(item, c) for _k, c in got)
            if found and sum(not c['low'] for part in parts for _k, c in part) >= n:
                break
        out = []
        for part in parts:                                # (the library's own order among equals, as ever)
            part = [c for _k, c in sorted(part, key=lambda x: (-x[1]['total'], x[0]))]
            out += join_meaning(part, lambda c: c['meaning'], lambda c: c['total']) if sims else part
        low = sorted((c for c in out if c['low']), key=lambda c: -self.steps.get(c['asset'], 1) if self.climb else 0)
        return [c for c in out if not c['low']][:n] + low[:1], gone

    def _by_branch(self, item, moments):
        """EK-023: these moments, nearest branch first, each with its place in the library's order: the place's own title
        and what is not sorted yet; its franchise; the rest. All in one for a place that names no title."""
        groups = ([], [], [])
        for k, m in enumerate(moments):
            groups[self.branch_of(item, m['source'])[0] or 0].append((k, m))
        return [g for g in groups if g]

    def mid_at(self, aid, a):
        """The moment id of a source's stretch that starts at a (a map's stretch -> the library's moment)."""
        if not hasattr(self, '_mid_index'):
            self._mid_index = {(m['source'], round(float(m['s']['a']), 2)): m['id'] for m in self.moments}
        return self._mid_index.get((aid, round(float(a), 2)))

    def meaning_at(self, item, names, aid, a, films=()):
        mid = self.mid_at(aid, a)
        return self.meanings_for(item, names, films).get(mid) if mid is not None else None

    def by_meaning_alone(self, item, names, aid, s, title='', films=()):
        """010 phase 5: this stretch is the person's closest moment in meaning to an exact scene whose words it doesn't
        share (MEANING_RESCUE): it still goes to the judge, never covering the place."""
        from . import research
        sims = self.meanings_for(item, names, films)
        if not sims or item.get('clip_kind') != 'scene' or s.get('bad'):
            return False
        mid = self.mid_at(aid, s['a'])
        closest = max(sims, key=sims.get)
        return mid == closest and sims[closest] >= MEANING_RESCUE and research.fits_source(item, title, s)


def join_meaning(entries, meaning_of, points_of):
    """010 phase 5: entries in their points order -> the same entries, those with a meaning (meaning_of(entry): a cosine,
    or None) ordered again among their own places by their points and their meaning together (Reciprocal Rank Fusion,
    an equal say each). A tie goes to more points, and with equal points (the words can't tell) to the closer meaning.
    An entry with no meaning (a new source, never a library moment) keeps its place."""
    slots = [k for k, e in enumerate(entries) if meaning_of(e) is not None]
    if len(slots) < 2:
        return list(entries)
    score = {k: 1.0 / (RRF_K + r) for r, k in enumerate(slots)}
    for r, k in enumerate(sorted(slots, key=lambda k: -meaning_of(entries[k]))):
        score[k] += 1.0 / (RRF_K + r)
    order = sorted(slots, key=lambda k: (-round(score[k], 9), -points_of(entries[k]), -meaning_of(entries[k])))
    out = list(entries)
    for slot, k in zip(slots, order):
        out[slot] = entries[k]
    return out


def good(item, cand, any_quality=False):
    """A library moment that fits well enough to skip the internet for this place: a scene of a named film must come
    from that film (the title names it); a mood only has to be the person, in the video's mood. EK-018: surely this person
    (Snapshot.sure_of), and never a low-quality one (any_quality=True: would it, if it looked better?)."""
    if not cand or cand.get('meaning_only'):            # (010 phase 5: found by its meaning alone: the judge sees it,
        return False                                    # the internet search still runs)
    if not cand.get('sure', True) or (cand.get('low') and not any_quality):
        return False
    look = (item.get('need') or {}).get('look')         # EK-019: a look he names: only a moment whose words show that look
    if look:
        from .searchsteps import shows_look
        if not shows_look(look, ' '.join([cand['s'].get('who') or '', cand['s'].get('what') or ''])):
            return False
    from .library import WHO_SPLIT
    if len([x for x in WHO_SPLIT.split(cand['s'].get('who') or '') if x.strip()]) > CROWD:
        return False                                   # a shot of a crowd is no moment of one person
    if item.get('clip_kind') == 'scene':
        return cand['total'] >= GOOD_SCENE and cand.get('film_ok', True)
    return cand['total'] >= GOOD_MOOD


def best_and_low(snap, item, top, taken=()):
    """(the best of these moments that covers the place, or None; the low-quality one that would have, when none does).
    EK-018: a source nobody measured yet is measured before it covers anything."""
    low = None
    for c in top:                                             # a different moment for each place
        if (c['asset'], c['a']) in taken or not good(item, c, any_quality=True):
            continue
        c['low'] = c['low'] or snap.measured(c['asset'])
        if not c['low']:
            return c, None
        low = low or c
    return None, low


def cover(pdir, snap=None):
    """What the library covers of a plan: {subject key: {'show', 'places': {id: {'best': a moment or None, 'good': bool,
    'gone': [source ids], 'low': the low-quality moment that would have fitted, or None, 'titles': the library's own
    videos named for it by their titles}}, 'covered': every place has a good moment, a different one each}}."""
    from . import research
    snap = snap or Snapshot(Path(pdir).name, pdir)
    light = research.playful(pdir)
    out = {}
    for g in research.subjects(pdir):
        names, films = snap.names_for(g)
        taken, places = set(), {}
        for it in sorted(g['items'], key=lambda x: float(x.get('at', 0) or 0)):
            top, gone = snap.rank(it, names, films, light, taken, n=SHOWN * 2, rivals=snap.rivals(g))
            best, low = best_and_low(snap, it, top, taken)
            if best:
                taken.add((best['asset'], best['a']))
            elif not low:
                low = snap.low_link(it, names, films)
            places[it['id']] = {'best': best, 'good': best is not None, 'top': top[:SHOWN], 'gone': gone,
                                'low': low,
                                'titles': [] if best else snap.by_title(it, names, films)}
        out[g['key']] = {'show': g['show'], 'places': places, 'names': names, 'films': films,
                         'covered': bool(places) and all(p['good'] for p in places.values())}
    return out


# ---------------------------------------------------------------- the researchers: who is skipped, what they are told

def _fmt(t):
    from .common import fmt_ts
    return fmt_ts(t)


def skip_project_of(pdir):
    return Path(pdir).name if pdir else None


def library_lines(pdir, g, cov, snap):
    """The ALREADY IN YOUR LIBRARY part of a subject's researcher input: earlier research on the person, the sources
    by mood, the ones gone, and the places the library already covers (a few lines, never the whole history)."""
    from collections import Counter
    names = cov['names']
    out, same = [], earlier_research(g['names'], skip_project=Path(pdir).name)[:2]
    for r in same:
        d = r['data']
        works = ', '.join(f"{w.get('title')} ({w.get('year')})" if w.get('year') else str(w.get('title'))
                          for w in (d.get('works') or [])[:3])
        out.append(f"  ALREADY IN YOUR LIBRARY, earlier research ({r['date']}, {r['project']}): "
                   + (f'best works: {works}; ' if works else '')
                   + f"{len(d.get('links') or [])} link(s), searches: "
                   + ('; '.join(f'"{q}"' for q in (d.get('searches') or [])[:3]) or 'none')
                   + (f"; not found then: {str(d['not_found'])[:120]}" if d.get('not_found') else ''))
    from . import queries                  # 011 phase 5: the searches that worked and the ones not to run again (4 lines at most)
    out += queries.researcher_lines(list(g['names']) + list(names), skip_project_of(pdir))
    srcs, who_asks = {}, {}
    for it in g.get('items') or [{}]:                      # (one place for each person and film asked for)
        who_asks.setdefault(json.dumps(it.get('subject'), sort_keys=True), it)
    who_asks = list(who_asks.values())
    for m in snap.moments:
        title = snap.sources[m['source']]['title']
        if any(snap.is_them(it, m['s']['who'], title, names, cov.get('films') or ()) for it in who_asks):
            srcs.setdefault(m['source'], []).append(m['s'])
    if srcs:
        moods = Counter(s['mood'] for ss_ in srcs.values() for s in ss_)
        used = {p['project'] for a in srcs for p in snap.used.get(a, []) if p.get('project')}
        out.append(f"  ALREADY IN YOUR LIBRARY: {len(srcs)} source(s), {sum(len(v) for v in srcs.values())} moment(s) of "
                   f"{' / '.join(g['names'])} (" + ', '.join(f'{k} {v}' for k, v in moods.most_common(4)) + f'), used in {len(used)} video(s)')
        for aid, ms in sorted(srcs.items(), key=lambda kv: -len(kv[1]))[:3]:
            src = snap.sources[aid]
            ok, _ = snap.usable(aid)
            out.append(f"    - \"{src['title'][:70]}\" ({'official' if src['official'] else 'fan or unofficial'}), {len(ms)} moment(s)"
                       + ('' if ok else f", GONE from the internet and no copy here"))
        gone = [a for a in srcs if not snap.usable(a)[0]]
        if gone:
            out.append(f"    gone, not usable: {len(gone)} source(s) (the places that wanted them need other sources)")
    done = [i for i, p in cov['places'].items() if p['good']]
    left = [i for i, p in cov['places'].items() if not p['good']]
    if done:
        best = cov['places'][done[0]]['best']
        out.append(f"    already covered by the library: {', '.join(done)} (for example {done[0]}: \"{best['title'][:50]}\" "
                   f"{_fmt(best['a'])}-{_fmt(best['b'])}, {best['s']['mood']})")
    if left and (done or srcs):
        out.append(f"    NOT covered, search the web only for these: {', '.join(left)}")
    low = [(i, p['low']) for i, p in cov['places'].items() if p.get('low')]
    if low:
        out.append('    only a low-quality copy in the library, find the same moment in better quality, official uploads '
                   'first: ' + '; '.join(f"{i} ({c['s']['what'][:60]})" for i, c in low[:4]))
    return out[:19]


def skipped(pdir, snap=None):
    """The subjects the researchers are not needed for: their places all have a good library moment. {} with
    "library_first": false."""
    if not on():
        return {}
    cov = cover(pdir, snap)
    return {k: v for k, v in cov.items() if v['covered']}


def write_cover(pdir, snap=None, cov=None):
    """broll/research/research-library.json: the answers of the skipped people (no links, no searches: their pool is the
    library's) and the places that go to the judge with library moments alone -> (skipped keys, library-only ids).
    Removed when there is nothing in it (or library_first is off)."""
    from . import research
    path = research.rdir(pdir) / COVER_FILE
    if not on():
        path.unlink(missing_ok=True)
        return [], []
    cov = cov or cover(pdir, snap or Snapshot(Path(pdir).name, pdir))
    subs = {g['key']: g for g in research.subjects(pdir)}
    alone = research.mode(pdir) == 'library'
    asked = {s.get('key') for f in path.parent.glob('research-*.json') if f.name != COVER_FILE
             for s in (load_json(f, {}) or {}).get('subjects') or [] if isinstance(s, dict)} if alone else set()      # (a researcher's answer wins)
    answers, only = [], []
    for key, v in cov.items():
        only += [i for i, p in v['places'].items() if p['good']]
        if v['covered']:
            answers.append({'key': key, 'need': subs[key]['need'], 'library_first': True, 'links': [], 'searches': [],
                            'notes': 'the library covers every place of this subject: no web research was done'})
        elif alone and key not in asked:
            answers.append(_alone(subs[key]))
    if not only and not answers:
        path.unlink(missing_ok=True)
        return [], []
    path.parent.mkdir(parents=True, exist_ok=True)
    save_json(path, {'subjects': answers, 'library_only': sorted(only), 'made': _today()})
    return [a['key'] for a in answers], sorted(only)


def _alone(g):
    """EK-048: the answer of a subject nobody researched ("research": "library"): no links; its places are searched by their steps."""
    return {'key': g['key'], 'need': g['need'], 'links': [], 'searches': [],
            'notes': 'no researcher in this mode: the library, then the search steps'}


def without_researchers(pdir, again=False):
    """EK-048, "research": "library": code gives every subject its answer, so the search goes the library's way without a helper. What
    is answered stays as it is (a researcher's answer from before the mode changed too: a changed answer would be searched
    again); only new subjects are added. -> (the subjects the library covers, all subjects)."""
    from . import research
    subs = research.subjects(pdir)
    if not on():
        return 0, len(subs)
    path = research.rdir(pdir) / COVER_FILE
    have = {} if again else research.load(pdir)
    new = [g for g in subs if g['key'] not in have]
    if new:
        record_subjects(pdir)
        cov = cover(pdir, Snapshot(Path(pdir).name, pdir))
        old = {} if again else load_json(path, {}) or {}
        write_cover(pdir, cov={g['key']: cov[g['key']] for g in (subs if again else new)})
        made = load_json(path, {}) or {}
        if old:
            keep = {s['key']: s for s in [*(old.get('subjects') or []), *(made.get('subjects') or [])]}
            save_json(path, {'subjects': list(keep.values()), 'library_only': sorted({*(old.get('library_only') or []), *(made.get('library_only') or [])}),
                             'made': _today()})
    return len(skipped_keys(pdir) & {g['key'] for g in subs}), len(subs)


def library_only_ids(pdir):
    """The places that go to the judge with library moments alone (from the research folder's file; made again when
    the file is missing and the research is deep)."""
    from . import research
    if not on():
        return set()
    f = research.rdir(pdir) / COVER_FILE
    if not f.exists():
        write_cover(pdir)
    return set((load_json(f, {}) or {}).get('library_only') or [])


def skipped_keys(pdir):
    """The subjects the library covers whole (no web research for them)."""
    from . import research
    return {s['key'] for s in (load_json(research.rdir(pdir) / COVER_FILE, {}) or {}).get('subjects') or [] if s.get('library_first')}


# ---------------------------------------------------------------- the search of a library-only place

def adjuster(snap, item_names, films, rivals=((), ())):
    """The function research.map_candidates calls for each moment of a pool source from the library: its extra points
    and note, or None when the moment is never offered (the person is not named in it, another actress's film, a source
    that is gone, too short)."""
    from .assets import names_it
    other_actors, my_actors = rivals

    def adjust(aid, s, item):
        if aid not in snap.sources:
            return 0.0, ''
        title = snap.sources[aid]['title']
        if not snap.is_them(item, s.get('who'), title, item_names, films):
            return None, 'not named'
        if snap.better_copy(aid, s['a'], item):
            return None, 'a better copy was found'
        if snap.other_version(item, aid, s.get('who')):
            return None, 'another version of the character'
        if any(names_it(title, r) for r in other_actors) and not any(names_it(title, x) for x in my_actors):
            return None, 'another actor'
        return snap.moment_bonus(aid, s, item, item_names, None, films)

    def meaning(aid, s, item):                        # 010 phase 5: for research.map_candidates
        return snap.meaning_at(item, item_names, aid, s['a'], films) if aid in snap.sources else None

    def alone(aid, s, item):
        return aid in snap.sources and snap.is_them(item, s.get('who'), snap.sources[aid]['title'], item_names, films) and \
            snap.by_meaning_alone(item, item_names, aid, s, snap.sources[aid]['title'], films)
    adjust.meaning, adjust.alone, adjust.low = meaning, alone, snap.is_low
    adjust.far = lambda aid, item: snap.branch_of(item, aid)[0] == 2        # EK-023: surely another franchise: offered last
    return adjust


def find_for(item, extra):
    """The finds entry of a place that goes to the judge with library moments alone, or None when the library has nothing
    to show after all (then the place is searched as usual)."""
    from . import research
    snap = extra.get('snapshot')
    pool = [p for p in extra.get('pool') or [] if p.get('library')]
    if not pool or snap is None:
        return None
    names = extra.get('names') or []
    films = extra.get('films') or []
    texts = [t for t in (item.get('look_for') or []) + list(extra.get('look_for') or []) if t]
    cands = research.map_candidates({**item, 'look_for': texts}, pool, names, extra.get('playful', True),
                                    extra.get('taken'), n=SHOWN,
                                    adjust=adjuster(snap, names, films, extra.get('rivals') or ((), ())))
    cands = [c for c in cands if not c.get('low')]      # EK-018: never a low-quality one before the internet was searched
    if not cands:
        return None
    for c in cands:
        c['library'] = True
        c['q'] = {}
    cands = beside(item, texts, extra, cands)
    for k, c in enumerate(cands, 1):
        c['c'] = f'C{k}'
    return {'status': 'weak', 'loose': False, 'candidates': cands, 'suggest': cands[0]['c'], 'library_only': True,
            'tried': [{'source': 'library', 'query': ', '.join(names[:2]), 'results': len(cands)}]}


def beside(item, texts, extra, cands):
    """EK-024: the library's moments with this place's newer (or official) videos among them, the best moment of each: the
    judge sees both and chooses; the place stays covered."""
    from . import broll, moments, research
    new = [p for p in extra.get('pool') or [] if p.get('fresh') and not p.get('library') and item.get('id') in (p.get('for') or ())]
    add, dur = [], float(item.get('dur', 3.0) or 3.0)
    for p in new:
        got = research.map_candidates({**item, 'look_for': texts}, [p], extra.get('names') or [], extra.get('playful', True), n=1)
        got = got or moments.candidates([p], texts or [item.get('what', '')], dur, n=1)[0]
        add += [{**c, 'video': p['video'], 'found': True, 'fresh': p['fresh'], 'q': {}} for c in got[:1]]
    return broll._into_top(cands, add, (), broll.SHEET_SHOWN, keep_others=2) if add else cands


def turned_down(pdir):
    """The places that went to the judges with library moments alone, and whose judge answer is "none of these" (or a
    rejection): their reasons are kept (`looked`), and they are listed to be searched on the internet right away ->
    [ids]. A place the judges have not answered yet, or picked (even "not sure"), is not in it."""
    from . import broll
    pdir = Path(pdir)
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    picks = broll.merge_picks(pdir)
    plan = load_json(pdir / 'plan.json', {}) or {}
    items = {it['id']: it for it in plan.get('items') or []}
    out = []
    for iid, f in finds.items():
        if not f.get('library_only') or iid not in items:
            continue
        v = broll.verdict(items[iid], f, picks)
        if v['state'] != 'rejected':
            continue
        out.append(iid)
        for c in f.get('candidates') or []:
            if c.get('library') and not c.get('still'):
                try:
                    note_looked(c['asset'], v.get('why') or 'the judge turned the library moments down', pdir.name, iid)
                except Exception as e:
                    if e.__class__.__name__ == 'NotInTests':
                        raise
    return out


def mark_turned_down(pdir, ids):
    """The places searched on the internet after the judges turned the library down stay marked, so they are never
    library-only again."""
    path = Path(pdir) / 'broll' / 'finds.json'
    finds = load_json(path, {}) or {}
    for iid in ids:
        if iid in finds:
            finds[iid]['library_turned_down'] = True
            finds[iid].pop('library_only', None)
    save_json(path, finds)


def replaced(pdir, picks=None):
    """A place whose earlier library source is gone and was never offered: when another source is chosen for it, that
    source is recorded as the gone one's `replaced_by` -> how many."""
    from . import broll, library_files
    pdir = Path(pdir)
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    picks = picks or broll.merge_picks(pdir)
    plan = load_json(pdir / 'plan.json', {}) or {}
    items = {it['id']: it for it in plan.get('items') or []}
    n = 0
    for iid, f in finds.items():
        if not f.get('library_gone') or iid not in items:
            continue
        v = broll.verdict(items[iid], f, picks)
        if v['state'] == 'pick' and v.get('cand') and not v['cand'].get('still'):
            for aid in f['library_gone']:
                if aid != v['cand']['asset']:
                    library_files.set_replaced(aid, v['cand']['asset'])
                    n += 1
    return n


# ---------------------------------------------------------------- the dry run

def _planned_searches(pdir, items):
    """How many internet searches the places would make at least: their first step and the other steps the ladder knows
    before any result, and the fan searches (a count from the plan; the real run stops early when the first step is
    enough)."""
    from . import broll, searchsteps as ss
    plan = load_json(Path(pdir) / 'plan.json', {}) or {}
    film = film_of(plan, load_json(Path(pdir) / 'project.json', {}))
    n = 0
    for it in items:
        need = it.get('need') if isinstance(it.get('need'), dict) and not ss.check_need(it['need']) else None
        steps = 1
        if need:
            own, trailers = broll._queries(it, film)
            try:
                steps += len(ss.Ladder(need, own=own + trailers, names=()).preview())
            except Exception:
                pass
        n += steps + len(broll.fan_queries(it))
    return n


def dry_run(pdir, say=None):
    """`broll <project> --research --dry`: what the library covers and what would still be searched; nothing is written,
    no helper runs, nothing is downloaded -> a dict of the numbers."""
    from . import research
    say = say or print
    pdir = Path(pdir)
    if not on():
        say('-> settings "library_first" is false: the research ignores the library (as before 2.1.0)')
    snap = Snapshot(pdir.name, pdir)
    cov = cover(pdir, snap)
    subs = {g['key']: g for g in research.subjects(pdir)}
    all_items = [it for g in subs.values() for it in g['items']]
    left_items = []
    n_skip = n_low = 0
    for key, v in cov.items():
        g = subs[key]
        tag = 'skips the web research: every place has a library moment' if v['covered'] and on() else \
            'is researched on the web'
        say(f"{g['show']}: {sum(1 for p in v['places'].values() if p['good'])} of {len(v['places'])} place(s) covered; {tag}")
        for it in g['items']:
            p = v['places'][it['id']]
            if p['good'] and on():
                b = p['best']
                say(f"    {it['id']} {str(it.get('what') or '')[:50]}: library, \"{b['title'][:48]}\" {_fmt(b['a'])}-{_fmt(b['b'])} "
                    f"({b['s']['mood']}, fit {b['total']})" + (f"; {b['note']}" if b['note'] else ''))
            else:
                left_items.append(it)
                head = f"    {it['id']} {str(it.get('what') or '')[:50]}: "
                gone = f" (the library's {', '.join(p['gone'][:2])} is gone from the internet)" if p['gone'] else ''
                other = snap.others.get(it['id']) if not p['top'] and not gone else None
                other = f" (\"{other[:40]}\" in the library is another person, or another film's)" if other else ''
                if p.get('low') and on():
                    n_low += 1
                    say(f"{head}better quality searched first; the library's \"{p['low']['title'][:48]}\" "
                        f"{_fmt(p['low']['a'])}-{_fmt(p['low']['b'])} comes last (low quality: {p['low']['low']})")
                else:
                    say(f'{head}not covered: no good library moment{gone}{other}: searched on the internet')
                if p.get('titles') and on():
                    say('        in the library by title, looked through first: '
                        + ', '.join(f"\"{t['title'][:60]}\"" for t in p['titles']))
        n_skip += 1 if (v['covered'] and on()) else 0
    helpers_before = -(-len(subs) // research.PER_HELPER)
    researched = [k for k, v in cov.items() if not (v['covered'] and on())]
    helpers_after = -(-len(researched) // research.PER_HELPER)
    web_before = len(subs) * (research.SEARCHES_MAX + 4) + _planned_searches(pdir, all_items)
    web_after = len(researched) * (research.SEARCHES_MAX + 4) + _planned_searches(pdir, left_items if on() else all_items)
    nums = {'places': len(all_items), 'covered': len(all_items) - len(left_items) if on() else 0, 'subjects': len(subs),
            'skipped': n_skip, 'helpers_before': helpers_before, 'helpers_after': helpers_after,
            'searches_before': web_before, 'searches_after': web_after, 'low': n_low}
    say(f"-> {nums['covered']} of {nums['places']} place(s) have a library moment (the judge decides); "
        f"{n_skip} of {nums['subjects']} subject(s) skip the web research"
        + (f'; {n_low} place(s) have only a low-quality one: a better copy is searched first' if n_low else ''))
    say(f"-> researcher helpers: {helpers_before} before, {helpers_after} now; internet searches planned (at most): "
        f"{web_before} before, {web_after} now")
    return nums
