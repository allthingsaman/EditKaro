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
"""
import datetime
import json
import re
from pathlib import Path

from .common import DATA, load_json, save_json, settings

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
_words_cache = {}


def on():
    """settings "library_first" (default on): false = the research as before 2.1.0, the library never asked first."""
    return settings().get('library_first', True) is not False


def _norm(s):
    from .assets import _norm as n
    return n(s)


def _today():
    return datetime.date.today().isoformat()


def names_moment(who, name):
    """A moment's `who` names this person: the whole name, an alias, or one telling word of it (a surname or a first
    name; not a colour or a title: "Black" in "a black tank top" names nobody)."""
    from .assets import names_it
    if not who or not name:
        return False
    if names_it(who, name):
        return True
    words = _norm(name).split()
    if any(w in WEAK_NAME_WORDS for w in words):       # "Mighty Thor" is not "Thor", "Black Widow" is not a black top:
        return False                                   # a name with a colour or a title in it must match whole
    have = set(_norm(who).split())
    return any(w in have for w in words if len(w) >= 4)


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
    con.execute('INSERT OR IGNORE INTO subject_links (a, how, b) VALUES (?, ?, ?)', (a, how, b))


def plan_subjects(pdir):
    """The people, characters and films of a plan, with their other spellings and links, read from the plan alone ->
    ({id: (kind, name, [aliases])}, {(a, how, b)}). Nothing is written."""
    from . import broll, searchsteps as ss
    pdir = Path(pdir)
    plan = load_json(pdir / 'plan.json', {}) or {}
    film = plan.get('film') or (load_json(pdir / 'project.json', {}) or {}).get('film') or {}
    subs, links = {}, set()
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
            ids['film'] = f'film:{_slug(f"{title} {year or ""}")}'
            subs[ids['film']] = ('film', f'{title} ({year})' if year else title, [title])
        if 'character' in ids and 'person' in ids:
            links.add((ids['character'], 'played_by', ids['person']))
        if 'character' in ids and 'film' in ids:
            links.add((ids['character'], 'in', ids['film']))
        fr = str((it.get('subject') or {}).get('franchise') or '').strip()
        if fr and 'film' in ids:
            fid = f'franchise:{_slug(fr)}'
            subs[fid] = ('franchise', fr, [])
            links.add((ids['film'], 'part_of', fid))
    return subs, links


def record_subjects(pdir):
    """The people, characters and films of this plan kept in the library with their other spellings and their links
    (a character played_by a person; a character in a film; a film part_of a franchise) -> how many subjects. Adds,
    never deletes; a plan with nothing to keep, or a library that can't be written, is no stop."""
    from . import library
    try:
        subs, links = plan_subjects(pdir)
        with library.connect(write=True) as con:
            for sid, (kind, name, aliases) in subs.items():
                _upsert_subject(con, sid, kind, name, aliases)
            for a, how, b in links:
                _link(con, a, how, b)
        return len(subs)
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
    nothing for (`pick: null` and a why) puts its why on the library video candidates shown for it. -> how many notes."""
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
        with library.connect() as con:
            for r in con.execute('SELECT id, kind, name, aliases FROM subjects'):
                self.subjects[r[0]] = {'id': r[0], 'kind': r[1], 'name': r[2], 'aliases': json.loads(r[3] or '[]')}
            self.links = con.execute('SELECT a, how, b FROM subject_links').fetchall()
            for r in con.execute('SELECT id, title, official, status, platform, folder, about, looked, data FROM sources '
                                 'WHERE id IN (SELECT DISTINCT source FROM moments WHERE latest = 1)'):
                if r[0].startswith(NO_MOMENTS):          # (a picture or a GIF has no moments to offer)
                    continue
                self.sources[r[0]] = {'id': r[0], 'title': r[1] or '', 'official': bool(r[2]), 'status': r[3] or 'ok',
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
        self.links = list(set(map(tuple, self.links)) | links)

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

    def meanings_for(self, item, names):
        """010 phase 5: {moment id: cosine} of the moments that name these people, to this place's words; {} without
        the search by meaning."""
        key = (item.get('id'), item.get('what'))
        if key in self._sims or not self._mvec:
            return self._sims.get(key, {})
        from . import meaning
        named = [m['id'] for m in self.moments if m['id'] in self._mvec and any(names_moment(m['s']['who'], x) for x in names)]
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
        from .assets import names_it
        if any(names_it(title, f) for f in films if f):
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
        (MEANING_RESCUE) still goes to the judge ('meaning_only': never covering the place)."""
        from . import research
        from .assets import names_it
        taken = taken if taken is not None else set()
        out, gone = [], []
        other_actors, my_actors = rivals
        film = str((item.get('subject') or {}).get('title') or '')
        sims = self.meanings_for(item, names)
        for m in self.moments:
            aid, s = m['source'], m['s']
            if not any(names_moment(s['who'], x) for x in names):
                continue
            title = self.sources[aid]['title']
            if any(names_it(title, r) for r in other_actors) and not any(names_it(title, x) for x in my_actors):
                continue                                  # another actress's Jean Grey: not this place's
            fit = research._fit(item, title, {**s, 'a': s['a'], 'b': s['b']}, names, playful)
            alone = fit is None and self.by_meaning_alone(item, names, aid, s, title)
            if alone:
                fit = 1.0                                 # 010 phase 5: that scene in other words
            if fit is None:
                continue
            pts, note = self.moment_bonus(aid, s, item, names, m['id'], films)
            if pts is None:
                if note == 'gone' and aid not in gone:
                    gone.append(aid)
                continue
            total = fit + pts - (1.0 if (aid, s['a']) in taken else 0.0)
            if m['id'] in sims:
                note = '; '.join(x for x in (note, f"meaning {sims[m['id']]:.2f}" + (' (by meaning alone)' if alone else ''))
                                 if x)
            out.append({'asset': aid, 'title': title, 'a': s['a'], 'b': s['b'], 'fit': round(fit, 2),
                        'total': round(total, 2), 'note': note, 's': s, 'mid': m['id'],
                        'film_ok': not film or bool(names_it(title, film)), 'meaning': sims.get(m['id']),
                        'meaning_only': alone})
        out.sort(key=lambda x: -x['total'])
        if sims:
            out = join_meaning(out, lambda c: c['meaning'], lambda c: c['total'])
        return out[:n], gone

    def mid_at(self, aid, a):
        """The moment id of a source's stretch that starts at a (a map's stretch -> the library's moment)."""
        if not hasattr(self, '_mid_index'):
            self._mid_index = {(m['source'], round(float(m['s']['a']), 2)): m['id'] for m in self.moments}
        return self._mid_index.get((aid, round(float(a), 2)))

    def meaning_at(self, item, names, aid, a):
        mid = self.mid_at(aid, a)
        return self.meanings_for(item, names).get(mid) if mid is not None else None

    def by_meaning_alone(self, item, names, aid, s, title=''):
        """010 phase 5: this stretch is the person's closest moment in meaning to an exact scene whose words it doesn't
        share (MEANING_RESCUE): it still goes to the judge, never covering the place."""
        from . import research
        sims = self.meanings_for(item, names)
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


def good(item, cand):
    """A library moment that fits well enough to skip the internet for this place: a scene of a named film must come
    from that film (the title names it); a mood only has to be the person, in the video's mood."""
    if not cand or cand.get('meaning_only'):            # (010 phase 5: found by its meaning alone: the judge sees it,
        return False                                    # the internet search still runs)
    from .library import WHO_SPLIT
    if len([x for x in WHO_SPLIT.split(cand['s'].get('who') or '') if x.strip()]) > CROWD:
        return False                                   # a shot of a crowd is no moment of one person
    if item.get('clip_kind') == 'scene':
        return cand['total'] >= GOOD_SCENE and cand.get('film_ok', True)
    return cand['total'] >= GOOD_MOOD


def cover(pdir, snap=None):
    """What the library covers of a plan: {subject key: {'show', 'places': {id: {'best': a moment or None, 'good': bool,
    'gone': [source ids]}}, 'covered': every place has a good moment, a different one each}}."""
    from . import research
    snap = snap or Snapshot(Path(pdir).name, pdir)
    light = research.playful(pdir)
    out = {}
    for g in research.subjects(pdir):
        names, films = snap.names_for(g)
        taken, places = set(), {}
        for it in sorted(g['items'], key=lambda x: float(x.get('at', 0) or 0)):
            top, gone = snap.rank(it, names, films, light, taken, n=SHOWN * 2, rivals=snap.rivals(g))
            best = next((c for c in top if (c['asset'], c['a']) not in taken and good(it, c)), None)   # a different moment
            if best:                                                                                  # for each place
                taken.add((best['asset'], best['a']))
            places[it['id']] = {'best': best, 'good': best is not None, 'top': top[:SHOWN], 'gone': gone}
        out[g['key']] = {'show': g['show'], 'places': places, 'names': names,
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
    srcs = {}
    for m in snap.moments:
        if any(_mentions(m['s']['who'], x) for x in names):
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
    return out[:18]


def _mentions(text, name):
    from .research import mentions
    return mentions(text, name)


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
    answers, only = [], []
    for key, v in cov.items():
        only += [i for i, p in v['places'].items() if p['good']]
        if v['covered']:
            answers.append({'key': key, 'need': subs[key]['need'], 'library_first': True, 'links': [], 'searches': [],
                            'notes': 'the library covers every place of this subject: no web research was done'})
    if not only:
        path.unlink(missing_ok=True)
        return [], []
    path.parent.mkdir(parents=True, exist_ok=True)
    save_json(path, {'subjects': answers, 'library_only': sorted(only), 'made': _today()})
    return [a['key'] for a in answers], sorted(only)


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
    from . import research
    return {s['key'] for s in (load_json(research.rdir(pdir) / COVER_FILE, {}) or {}).get('subjects') or []}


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
        if not any(names_moment(s.get('who'), x) for x in item_names):
            return None, 'not named'
        title = snap.sources[aid]['title']
        if any(names_it(title, r) for r in other_actors) and not any(names_it(title, x) for x in my_actors):
            return None, 'another actor'
        return snap.moment_bonus(aid, s, item, item_names, None, films)

    def meaning(aid, s, item):                        # 010 phase 5: for research.map_candidates
        return snap.meaning_at(item, item_names, aid, s['a']) if aid in snap.sources else None

    def alone(aid, s, item):
        return aid in snap.sources and any(names_moment(s.get('who'), x) for x in item_names) and \
            snap.by_meaning_alone(item, item_names, aid, s, snap.sources[aid]['title'])
    adjust.meaning, adjust.alone = meaning, alone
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
    if not cands:
        return None
    for k, c in enumerate(cands, 1):
        c['c'] = f'C{k}'
        c['library'] = True
        c['q'] = {}
    return {'status': 'weak', 'loose': False, 'candidates': cands, 'suggest': cands[0]['c'], 'library_only': True,
            'tried': [{'source': 'library', 'query': ', '.join(names[:2]), 'results': len(cands)}]}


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
    film = plan.get('film') or (load_json(Path(pdir) / 'project.json', {}) or {}).get('film') or {}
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
    n_skip = 0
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
                gone = f" (the library's {', '.join(p['gone'][:2])} is gone from the internet)" if p['gone'] else ''
                say(f"    {it['id']} {str(it.get('what') or '')[:50]}: no good library moment{gone}: searched on the internet")
        n_skip += 1 if (v['covered'] and on()) else 0
    helpers_before = -(-len(subs) // research.PER_HELPER)
    researched = [k for k, v in cov.items() if not (v['covered'] and on())]
    helpers_after = -(-len(researched) // research.PER_HELPER)
    web_before = len(subs) * (research.SEARCHES_MAX + 4) + _planned_searches(pdir, all_items)
    web_after = len(researched) * (research.SEARCHES_MAX + 4) + _planned_searches(pdir, left_items if on() else all_items)
    nums = {'places': len(all_items), 'covered': len(all_items) - len(left_items) if on() else 0, 'subjects': len(subs),
            'skipped': n_skip, 'helpers_before': helpers_before, 'helpers_after': helpers_after,
            'searches_before': web_before, 'searches_after': web_after}
    say(f"-> {nums['covered']} of {nums['places']} place(s) have a library moment (the judge decides); "
        f"{n_skip} of {nums['subjects']} subject(s) skip the web research")
    say(f"-> researcher helpers: {helpers_before} before, {helpers_after} now; internet searches planned (at most): "
        f"{web_before} before, {web_after} now")
    return nums
