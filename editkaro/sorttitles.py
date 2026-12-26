"""EK-031: the clips of the B-roll library that code could not sort get read by a helper, once each. A person knows that "Hanuman
burns Lanka, the last episode" is from the Ramayan serial; code only sees that no title stands there.

    python run.py library --sort-titles            packets of about 150 unsorted clips, for the editkaro-library-sorter helpers
    python run.py library --sort-titles --take     check their answers and put the sure ones on their shelves (--dry: only show)
          [--from <folder>]                        answers that lie in another folder (or the ones taken before)
    python run.py library --sort-titles --undo     take all of it off again

One packet line is a clip's title, its channel, and what the library knows of its moments (who, what happens). The answer says
which film, show, anime or game it is from (its franchise too), or that it is from none, or "not sure"; and what kind of video it
is when it is a fan edit, a scene pack, a fan dub or a reaction. Code then does what code can:
  - a title that is new to the library must be known to TMDB or Wikidata, by its name and year. A title nobody knows, two films of
    one name, or a game the helper called a film: the clip stays unsorted.
  - a franchise alone counts only when the library or data/franchises.txt knows it.
  - a clip put somewhere by hand, or sorted by the tree to another title meanwhile, is left alone.
  - a service that does not answer: the clip waits, its answer is kept, and the next --take asks again (no second reading).
A wrong shelf would hide a clip, so "not sure" stays "not sorted", and those are always looked at.

Fan dubs (fans put their own voices over it) and reactions (others watch it or talk about it) become the last choice, like a clip
filmed in a cinema (sources.low, `library --low` lists them, `--not-low` takes one back).

Kept: the labels (source_subjects, by 'read'), the reading itself (the table title_reads), and nothing else is touched: a copy of
the library first, everything counted and compared, all or nothing (librarytree._change).
"""
import datetime
import json
import math
import re
import shutil
from collections import Counter
from pathlib import Path

from . import librarytree as lt
from .common import OUTPUT

PACKET = 150                       # clips in one packet: about 6,000 tokens to read
WORTH = 30                         # so many new clips are worth a helper at the end of a video; fewer wait for the next one
KINDS = {'fan edit': 'fan edit', 'scene pack': 'scene pack', 'fan dub': 'fan dub', 'reaction': 'reaction'}
LAST = {'fan dub': 'a fan dub: other voices over it', 'reaction': 'a reaction: others watch it or talk about it'}
NOT_READ = ('tmdb:', 'page:', 'map:', 'pexels:', 'pixabay:')      # a film's number says it; a page and a stock clip are from no film
SMALL = ('giphy:', 'tumblr:', 'klipy:', 'wikimedia:')     # GIFs and photos: never a dub or a reaction
MAYBE = re.compile(r'\b(?:react(?:s|ed|ing|ion|ions|ors?)?|fan ?dub\w*|dub(?:s|bed|bing)?|parody|review(?:ed|s)?|explained|theory|'
                   r'breakdown|commentary|podcast)\b', re.I)      # on a shelf already: only its kind is asked
PATIENCE_S, PAUSE_S = 420, 30      # titles a service did not answer are asked again after a pause, while that helps, at most this long
SITE = {'yt': 'YouTube', 'dm': 'Dailymotion', 'ia': 'Internet Archive', 'x': 'X', 'web': 'web', 'giphy': 'GIF', 'tumblr': 'GIF',
        'klipy': 'GIF', 'wikimedia': 'photo'}
NOBODY = re.compile(r'(?:none|no ?(?:one|body)|nothing|unknown|[\W_]*)$', re.I)
WORDS_SHOWN, WHO_SHOWN, TITLE_SHOWN = 3, 4, 150
STATES = ('shelf', 'none', 'not sure', 'unknown', 'waits', 'kind')
TABLE = """CREATE TABLE IF NOT EXISTS title_reads (
    source TEXT PRIMARY KEY,
    state TEXT NOT NULL,                 -- shelf | none | not sure | unknown (nobody knows its title) | waits (nobody could be asked) | kind
    kind TEXT,                           -- fan edit | scene pack | fan dub | reaction
    who TEXT,                            -- who is in it, when its title does not say: "Hanuman (Dara Singh)"
    shelves TEXT,                        -- the helper's answer: [{"title", "year", "type", "franchise"}]
    why TEXT,
    by TEXT NOT NULL DEFAULT 'read',
    date TEXT
)"""


def folder():
    return OUTPUT / 'library-sort'


# ---------------------------------------------------------------- what was read

def _has(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE name = 'title_reads'").fetchone() is not None


def reads(con):
    """{source: {'state', 'kind', 'who', 'shelves', 'why'}} of every clip a helper read."""
    if not _has(con):
        return {}
    return {r[0]: {'state': r[1], 'kind': r[2], 'who': r[3], 'shelves': json.loads(r[4] or '[]'), 'why': r[5]}
            for r in con.execute('SELECT source, state, kind, who, shelves, why FROM title_reads ORDER BY rowid')}


def who_is_in(con):
    """{source: "Hanuman (Dara Singh)"}: the names a helper read, for the search by title (libraryfirst.Snapshot)."""
    return dict(con.execute("SELECT source, who FROM title_reads WHERE COALESCE(who, '') != ''")) if _has(con) else {}


def forget(con, aid):
    """One clip may be read again (its answer goes; its labels are the caller's)."""
    if _has(con):
        con.execute('DELETE FROM title_reads WHERE source = ?', (aid,))


# ---------------------------------------------------------------- the packets

def to_read(con, tree=None, read=None):
    """([clips without a shelf that nobody read], [clips on a shelf whose title sounds like a dub or a reaction]), each a row of the
    packet: {'id', 'line'}. A clip nobody knows a word about is left out: there is nothing to read."""
    from . import linknames
    tree, read = tree or lt.Tree(con), reads(con) if read is None else read
    seen = {}
    for src, who, what in con.execute("SELECT source, who, what FROM moments WHERE latest = 1 ORDER BY source, start_s"):
        w = seen.setdefault(src, (Counter(), []))
        w[0].update(x for x in map(str.strip, re.split(r'[,;/]', who or '')) if re.search(r'[^\W\d_]', x) and not NOBODY.match(x))
        if what and len(w[1]) < 40:
            w[1].append(what)
    new, kinds = [], []
    for aid, title, creator, duration, about, low, data in con.execute(
            'SELECT id, title, creator, duration, about, low, data FROM sources ORDER BY rowid'):
        if aid in read or aid.startswith(NOT_READ):
            continue
        rec = lt._json(data)
        name = _title(linknames.known_title(title, rec), creator)
        who, what = seen.get(aid) or (Counter(), [])
        notes = [str(n.get('text') or '') for n in _list(about)]
        have = tree.labels.get(aid) or {}
        if have:
            if not low and not aid.startswith(SMALL) and MAYBE.search(title or ''):
                kinds.append({'id': aid, 'line': _line(aid, duration, name, creator, who, [])})
        elif name or who or what or notes:
            new.append({'id': aid, 'line': _line(aid, duration, name, creator, who, notes[:1] + _spread(what, WORDS_SHOWN))})
    return new, kinds


def _list(raw):
    try:
        x = json.loads(raw) if raw else []
    except ValueError:
        return []
    return [n for n in x if isinstance(n, dict)] if isinstance(x, list) else []


def _spread(words, n):
    """n of them, from the start to the end."""
    return words if len(words) <= n else [words[round(k * (len(words) - 1) / (n - 1))] for k in range(n)]


def _title(title, creator):
    """What the site itself puts around a title goes ("GIF on GIPHY: ... (by Somebody)")."""
    t = ' '.join(str(title or '').split())
    t = re.sub(r'^(?:GIF on (?:GIPHY|Tumblr|KLIPY|Tenor)|post on X):\s*', '', t)
    t = re.sub(r'\s*-\s*Discover & S\w*(?: GIFs)?$', '', t)
    return re.sub(r'\s*\(by ' + re.escape(str(creator or '')) + r'\)$', '', t) if creator else t


def _line(aid, duration, name, creator, who, what):
    site = SITE.get(aid.split(':')[0], aid.split(':')[0])
    length = f' {int(duration // 60)}:{int(duration % 60):02d}' if duration else ''
    out = [site + length, name[:TITLE_SHOWN] + (f' (by {str(creator)[:40]})' if creator else '')]
    if who:
        out.append('who: ' + ', '.join(n for n, _ in who.most_common(WHO_SHOWN)))
    if what:
        out.append('what: ' + ' / '.join(' '.join(w.split())[:90] for w in what))
    return ' | '.join(out)


def _known(con, tree):
    """The names to write the same way: the library's titles with their year, its franchises, the people of his videos."""
    titles = sorted({tree.names[tree.same[s]] for s, t in tree.titles.items() if t['year']})
    fr = sorted({n for i, n in tree.names.items() if i.startswith('franchise:')} | set(lt.known_franchises()[0].values()))
    people = sorted(p['name'] for p in tree.people.values())
    return titles, fr, people


def packets(dry=False, say=None):
    """`library --sort-titles`: the packets in output/library-sort -> how many."""
    from . import library
    say, d = say or print, folder()
    if not library.db_path().exists():
        say('-> no B-roll library yet: it is made by the first B-roll search')
        return 0
    with library.connect() as con:
        tree, read = lt.Tree(con), reads(con)
        new, kinds = to_read(con, tree, read)
        titles, franchises, people = _known(con, tree)
        waits = sum(r['state'] == 'waits' for r in read.values())
    if not new:                                       # (a kind alone is worth no helper: it comes with the next new clips)
        say('-> every clip of the library that is not on a shelf was read once already' if read else '-> every clip is on its shelf')
        if waits:
            say(f'   {waits} wait for TMDB or Wikidata: python run.py library --sort-titles --take')
        return 0
    n = math.ceil((len(new) + len(kinds)) / PACKET)
    say(f'-> {len(new):,} clips of the library are on no shelf and nobody read their titles yet'
        + (f'; {len(kinds)} more sound like a dub or a reaction' if kinds else ''))
    if dry:
        say(f'   a dry run: {n} packet(s) of about {PACKET} would be written to {d}')
        return n
    waiting = sorted(d.glob('packet-*.json')) if d.is_dir() else []
    if waiting:
        say(f'!! {len(waiting)} answer(s) in {d} are not taken yet: python run.py library --sort-titles --take')
        return 0
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob('packet-*.txt'):
        f.unlink()
    rows, items = new + kinds, {}
    size, first_kind = math.ceil(len(rows) / n), len(new)
    for k in range(n):
        part = list(enumerate(rows, 1))[k * size:(k + 1) * size]
        items.update({str(i): r['id'] for i, r in part})
        a, b = [x for x in part if x[0] <= first_kind], [x for x in part if x[0] > first_kind]
        out = [f'PACKET {k + 1} of {n}: {len(part)} clips of the B-roll library that are on no shelf yet. Read them as '
               '.claude/agents/editkaro-library-sorter.md says.', '',
               'TITLES THE LIBRARY KNOWS (write them exactly like this): ' + ('; '.join(titles) or '-'),
               'FRANCHISES IT KNOWS: ' + ('; '.join(franchises) or '-'),
               'PEOPLE AND CHARACTERS OF HIS VIDEOS: ' + ('; '.join(people) or '-'), '',
               'CLIPS: number | where from, length | title (by the channel) | who is seen | what happens']
        out += [f"{i} | {r['line']}" for i, r in a]
        if b:
            out += ['', 'ON A SHELF ALREADY: only say it under "kinds" when it is a fan dub or a reaction']
            out += [f"{i} | {r['line']}" for i, r in b]
        out += ['', f'WRITE {(d / f"packet-{k + 1:02d}.json").as_posix()}']
        (d / f'packet-{k + 1:02d}.txt').write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')
    (d / 'packets.json').write_text(json.dumps({'version': 1, 'made': datetime.datetime.now().isoformat(timespec='seconds'),
                                                'new': first_kind, 'items': items}, indent=1), encoding='utf-8')
    say(f'   {n} packet(s): {d / "packet-01.txt"}' + (f' to packet-{n:02d}.txt' if n > 1 else ''))
    say('   one editkaro-library-sorter helper for each packet, then: python run.py library --sort-titles --take')
    return n


# ---------------------------------------------------------------- the answers

def _numbers(x):
    """[3, "7-9"] -> [3, 7, 8, 9]; a wrong entry -> ValueError."""
    out = []
    for v in x if isinstance(x, list) else [x]:
        m = re.fullmatch(r'\s*(\d+)\s*(?:-\s*(\d+)\s*)?', str(v)) if not isinstance(v, bool) else None
        if not m or m[2] and not 0 <= int(m[2]) - int(m[1]) < 1000:
            raise ValueError(f'"{v}" is no number of a clip')
        out += range(int(m[1]), int(m[2] or m[1]) + 1)
    return out


def _shelf(x):
    """One shelf of an answer, checked -> ({'title', 'year', 'type', 'franchise'}, None) or (None, what is wrong)."""
    if not isinstance(x, dict):
        return None, 'a shelf is no {"title", "year", "type", "franchise", "clips"}'
    title, fr = (' '.join(str(x.get(k) or '').split()) for k in ('title', 'franchise'))
    ty = lt.MEDIA.get(str(x.get('type') or '').strip().lower())
    if not ty:
        return None, f'"{title or fr or "a shelf"}" needs a "type": movies, anime or games'
    year = x.get('year')
    m = re.fullmatch(r'(.+?)\s*\((\d{4})\)', title)
    if m:
        title, year = m[1], year or int(m[2])
    if title and not (str(year or '').isdigit() and 1890 <= int(year) <= 2100):
        return None, f'"{title}" needs its year (or give only its franchise)'
    return {'title': title or None, 'year': int(year) if title else None, 'type': ty, 'franchise': fr or None}, None


def answers(d):
    """The answers in a folder -> ({source: {'shelves', 'state', 'kind', 'who'}}, [what is wrong, a line each], [the files taken]).
    A file with a mistake is not taken at all: its helper (or Claude) puts it right."""
    try:
        made = json.loads((d / 'packets.json').read_text(encoding='utf-8'))
        items, first_kind = {int(k): v for k, v in made['items'].items()}, int(made['new'])
    except (OSError, ValueError, KeyError, TypeError):
        return {}, [f'no packets in {d}: python run.py library --sort-titles makes them'], []
    out, problems, files = {}, [], []
    for txt in sorted(d.glob('packet-*.txt')):
        f = txt.with_suffix('.json')
        mine = [int(m[1]) for m in re.finditer(r'^(\d+) \| ', txt.read_text(encoding='utf-8'), re.M)]
        if not f.exists():
            problems.append(f'{f.name} is missing: its helper has not answered (its {len(mine)} clips stay as they are)')
            continue
        got, wrong = _answer(f, mine, first_kind)
        if wrong:
            problems.append(f'{f.name} NOT TAKEN: ' + '; '.join(wrong[:6]) + (f'; ... {len(wrong) - 6} more' if len(wrong) > 6 else ''))
            continue
        files.append(f)
        out.update({items[n]: a for n, a in got.items() if n in items})
    return out, problems, files


def _answer(path, mine, first_kind):
    """One answer file -> ({number: answer}, [what is wrong])."""
    try:
        x = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(x, dict):
            raise ValueError('no {...}')
    except (OSError, ValueError) as e:
        return {}, [f'not readable ({e})']
    out, wrong, ok = {n: {'shelves': [], 'state': None, 'kind': None, 'who': None} for n in mine}, [], set(mine)

    def clips(where, v):
        try:
            got = _numbers(v if v is not None else [])
        except ValueError as e:
            wrong.append(f'{where}: {e}')
            return []
        bad = [n for n in got if n not in ok]
        if bad:
            wrong.append(f'{where}: {", ".join(map(str, bad[:5]))} not in this packet')
        return [n for n in got if n in ok]
    for sh in x.get('shelves') or []:
        shelf, problem = _shelf(sh)
        if problem:
            wrong.append(problem)
            continue
        for n in clips(sh.get('title') or sh.get('franchise') or sh.get('type'), sh.get('clips')):
            out[n]['state'] = 'shelf'
            if shelf not in out[n]['shelves']:
                out[n]['shelves'].append(shelf)
    for key, state in (('none', 'none'), ('not_sure', 'not sure')):
        for n in clips(key, x.get(key)):
            if out[n]['state'] and out[n]['state'] != state:
                wrong.append(f'{n} is on a shelf and under "{key}"' if out[n]['shelves'] else f'{n} is under "none" and "not_sure"')
            out[n]['state'] = state
    for kind, v in (x.get('kinds') or {}).items():
        k = KINDS.get(re.sub(r'[\s_-]+', ' ', str(kind)).strip().lower())
        if not k:
            wrong.append(f'"{kind}" is no kind ({", ".join(KINDS)})')
            continue
        for n in clips(kind, v):
            out[n]['kind'] = k
    for n, names in (x.get('who') or {}).items():
        got = clips('who', [n])
        names = [' '.join(str(s).split()) for s in (names if isinstance(names, list) else [names]) if str(s or '').strip()]
        if any(len(s) > 60 for s in names):
            wrong.append(f'who of {n}: a name, not a sentence')
        for k in got:
            out[k]['who'] = ', '.join(names[:4]) or None
    for n in mine:
        if n > first_kind:
            out[n].update(state='kind', shelves=[])
    left = [n for n in mine if not out[n]['state']]
    if left:
        wrong.append(f'{len(left)} clip(s) have no answer: {", ".join(map(str, left[:12]))}{" ..." if len(left) > 12 else ""} '
                     '(a shelf, "none" or "not_sure" for each)')
    return out, wrong


# ---------------------------------------------------------------- checked, and put on the shelves

class Reading:
    """What the answers would write, worked out in memory. new: {source: answer}; the ones that waited for a service come along."""

    def __init__(self, con, new, say=None):
        old = reads(con)
        tree = lt.Tree(con)
        there = {aid: low for aid, low in con.execute('SELECT id, low FROM sources')}
        self.rows = {aid: dict(r) for aid, r in old.items() if r['state'] in ('waits', 'unknown') and aid in there}
        self.gone = [aid for aid in new if aid not in there]
        self.rows.update({aid: dict(r) for aid, r in new.items() if aid in there and (aid not in old or aid in self.rows)})
        for aid in [a for a in self.rows if lt.NONE in tree.labels.get(a, {}) or 'you' in tree.labels.get(a, {}).values()]:
            if self.rows[aid]['state'] != 'kind':                 # (he put it somewhere himself meanwhile)
                del self.rows[aid]
        self.asks, self.missed, answered = self._asks(con, tree), [], {}
        if self.asks:
            answered, self.missed = lt.look_up(list(self.asks), PATIENCE_S, say=say)
        stop = lt.time.time() + PATIENCE_S
        while self.missed and answered and lt.time.time() < stop - PAUSE_S:       # (not when nobody answers at all: no internet)
            if say:                                       # (without a TMDB key only Wikidata is left: it wants a slow pace)
                say(f'   {len(self.missed)} title(s) got no answer yet: asking again in {PAUSE_S} s ...')
            lt.time.sleep(PAUSE_S)
            more, still = lt.look_up(self.missed, stop - lt.time.time())
            answered.update(more)
            if not more:
                break
            self.missed = still
        # its own year: a helper's "2021" may be the year before it came out
        self.sorting = s = lt.Sorting(con, {(None, k[1], a.get('year') or k[2] if a.get('type') else k[2]): {**a, 'side': True}
                                            for k, a in answered.items()})
        self.tree, self.answers = s.tree, {k[1:]: a for k, a in answered.items()}
        self.silent = {a[1:3] for a in self.missed}
        self.labels, self.links, self.low, self.unknown, self.why = {}, {}, {}, Counter(), {}
        for aid, r in self.rows.items():
            self._place(aid, r)
            if r.get('kind') in LAST and not there.get(aid):
                self.low[aid] = LAST[r['kind']]
        self.tree._again()
        self.changed = {aid: r for aid, r in self.rows.items() if r != old.get(aid)}
        self.made = [sid for sid, row in s.subjects.items() if row[0] == 'film']

    def _asks(self, con, tree):
        """The titles nobody knows yet, each once, with the people seen in its clips (they tell two films of one name apart)."""
        asked, out = lt._json(lt._meta(con, 'tree_asked')), {}
        for aid, r in self.rows.items():
            for sh in r['shelves']:
                if not sh['title'] or _here(tree, sh['title'], sh['year']):
                    continue
                if r['state'] == 'unknown' and lt._days_old(asked.get(f"{lt._norm(sh['title'])} {sh['year']}")) < lt.ASK_AGAIN_DAYS:
                    continue
                key = (sh['title'], sh['year'])
                out.setdefault(key, [sh['type'] if sh['type'] == 'type:games' else None, []])[1].extend(_names(r['who']))
        return [(None, t, y, medium, tuple(dict.fromkeys(people)), 0) for (t, y), (medium, people) in out.items()]

    def _title_id(self, sh):
        """-> (the title's id, None) or (None, why not: 'waits', or in words)."""
        tree, ans = self.tree, self.answers.get((sh['title'], sh['year'])) or {}
        sid = next((s for s, t in tree.titles.items() if ans.get('type') and ans.get('id') and t['note'].get('id') == ans['id']), None) \
            or _here(tree, sh['title'], ans.get('year') or sh['year'])
        if not sid:
            return None, 'waits' if (sh['title'], sh['year']) in self.silent else ans.get('why') or 'nobody knows it'
        sid = tree.same.get(sid, sid)
        types = tree.is_a.get(sid) or set()
        if types and ('type:games' in types) != (sh['type'] == 'type:games'):
            return None, f"read as {lt.TYPES[sh['type']].lower()}, but it is known as {' and '.join(lt.TYPES[t].lower() for t in sorted(types))}"
        return sid, None

    def _place(self, aid, r):
        """One clip: its labels, or why it has none; r gets its state."""
        tree, want = self.tree, {}
        have = tree.labels.get(aid) or {}
        if r['state'] == 'none':
            want = {lt.NONE: 'read: of no film, anime or game'} if not have else {}
        for sh in r['shelves']:
            fid = lt.franchise_id(sh['franchise']) if sh['franchise'] else None
            known = fid and (fid in tree.names or lt._norm(sh['franchise']) in lt.known_franchises()[0])
            name = f"{sh['title']} ({sh['year']})" if sh['title'] else sh['franchise']
            sid, no = self._title_id(sh) if sh['title'] else (None, None)
            if no or not sh['title'] and sh['franchise'] and not known:
                r['state'], r['why'] = ('waits', f'{name}: nobody could be asked') if no == 'waits' else ('unknown', f"{name}: {no or 'no such franchise in the library'}")
                if r['state'] == 'unknown':
                    self.unknown[r['why']] += 1
                return
            if sid:
                want[sid] = 'read'
                if known and not tree.part_of.get(sid) and not any(a == sid and how == 'part_of' for (a, how, _b) in tree.links):
                    self._franchise(fid, sh['franchise'])          # (the services know the title, and not its franchise)
                    self.links[(sid, 'part_of', fid)] = lt.READ
                    tree.links[(sid, 'part_of', fid)] = lt.READ
                    tree.part_of[sid].add(fid)
            else:
                if known:
                    self._franchise(fid, sh['franchise'])
                    want[fid] = 'read'
                if not known or sh['type'] != 'type:movies':       # (only its type is sure: a game's scene is no film's)
                    self.sorting._subject(sh['type'], 'type', lt.TYPES[sh['type']])
                    want[sh['type']] = 'read'
        r['state'], r['why'] = ('shelf' if r['shelves'] else r['state']), None
        if have and not set(have) <= {tree.same.get(x, x) for x in want} | set(want):
            return                                                 # (the tree knows it as something else: its own rule is surer)
        for sub, why in want.items():
            if sub not in have:
                self.labels[(aid, sub)] = why
                tree.labels[aid][sub] = lt.READ

    def _franchise(self, fid, name):
        self.sorting._subject(fid, 'franchise', lt.franchise_name(name), level='series')

    def empty(self):
        return not (self.changed or self.labels or self.links or self.low or not self.sorting.empty())

    def write(self, con):
        """The changes, inside the caller's transaction."""
        self.sorting.write(con)
        for sid, (kind, name, aliases, note) in self.sorting.subjects.items():      # (a franchise only these clips name)
            con.execute('INSERT OR IGNORE INTO subjects (id, kind, name, aliases, note, made) VALUES (?, ?, ?, ?, ?, ?)',
                        (sid, kind, name, json.dumps(aliases, ensure_ascii=False), json.dumps(note, ensure_ascii=False), lt._today()))
        con.executemany('INSERT OR IGNORE INTO subject_links (a, how, b, by, made) VALUES (?, ?, ?, ?, ?)',
                        [(*ln, lt.READ, lt._today()) for ln in self.links])
        con.executemany('INSERT OR IGNORE INTO source_subjects (source, subject, by, why) VALUES (?, ?, ?, ?)',
                        [(*k, lt.READ, why) for k, why in self.labels.items()])
        for aid, why in self.low.items():
            con.execute('UPDATE sources SET low = ? WHERE id = ? AND low IS NULL',
                        (json.dumps({'low': True, 'why': why, 'by': lt.LOW_BY, 'date': lt._today()}, ensure_ascii=False), aid))
        con.executemany('INSERT OR REPLACE INTO title_reads (source, state, kind, who, shelves, why, by, date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                        [(aid, r['state'], r.get('kind'), r.get('who'), json.dumps(r['shelves'], ensure_ascii=False) if r['shelves'] else None,
                          r.get('why'), lt.READ, lt._today()) for aid, r in self.changed.items()])
        was = lt._json(lt._meta(con, 'titles_read'))
        lt._set_meta(con, 'titles_read', json.dumps({'made': list(dict.fromkeys((was.get('made') or []) + self.made)),
                                                     'asked': list(dict.fromkeys((was.get('asked') or []) + list(self.sorting.asked)))},
                                                    ensure_ascii=False))


def _here(tree, title, year):
    """The library's title of this name and year -> its id, or None. "Ramayan" kept without a year is the whole franchise, never the
    film of 2026."""
    sid = tree.find_title(title, year)
    return None if sid and tree.is_whole(sid) else sid


def _names(who):
    return [n.strip() for x in re.split(r',\s*', who or '') for n in re.split(r'[()]', x) if n.strip()]


def take(where=None, dry=False, say=None):
    """`library --sort-titles --take`: the answers checked and put on their shelves -> (the Reading or None, all taken?)."""
    from . import library
    say, d = say or print, Path(where) if where else folder()
    path = library.db_path()
    if not path.exists():
        say('-> no B-roll library yet')
        return None, False
    with library.connect() as con:
        waits = sum(r['state'] == 'waits' for r in reads(con).values())
    new, problems, files = answers(d) if where or not waits or (d / 'packets.json').exists() else ({}, [], [])
    for p in problems:
        say(f'!! {p}')
    if not new and not waits:
        return None, not problems
    con = lt._read_only(path) if dry else library._open(path)
    try:
        r = Reading(con, new, say)
        if r.empty():
            say('-> nothing new: every answer is on its shelf already')
        elif dry:
            _tell(r, say, dry=True)
            say('-> a dry run: nothing was written')
        else:
            copy = lt.backup_before('before-titles')
            lt._same_copy(copy, con)
            con.execute(TABLE)
            before, after = lt._change(con, r.write, ('tree', lt.READ))
            _tell(r, say)
            say('   counted before and after, nothing lost: ' + ', '.join(
                f'{after[t]:,} {t}' for t in ('sources', 'moments', 'uses', 'queries', 'files') if t in after))
            say(f'   a copy of the library from before: {copy}')
            say('   the way back: python run.py library --sort-titles --undo')
    finally:
        con.close()
    if files and not dry and not where:                            # (kept: --from <that folder> puts them back after an --undo)
        done = d / f'taken-{datetime.datetime.now():%Y%m%d-%H%M%S}'
        done.mkdir()
        for f in [*files, *(f.with_suffix('.txt') for f in files)]:
            shutil.move(str(f), done / f.name)
        shutil.copy2(d / 'packets.json', done / 'packets.json')
        if not any(d.glob('packet-*.txt')):
            (d / 'packets.json').unlink()
        say(f'   the answers are kept in {done}')
    return r, not problems


def _tell(r, say, dry=False):
    n = Counter(x['state'] for x in r.rows.values())
    clips = {}
    for aid in [a for a, x in r.changed.items() if x['state'] == 'shelf']:       # (by the reading, or by the tree with a new title's name)
        for sub in r.tree.labels.get(aid) or ():
            if sub != lt.NONE and (sub in lt.TYPES or sub.split(':')[0] in ('film', 'franchise')):
                clips.setdefault(r.tree.same.get(sub, sub), set()).add(aid)
    say(('-> would sort: ' if dry else '-> read and sorted: ') + f"{len(set().union(*clips.values()) if clips else ()):,} clip(s) on "
        f"{len(clips)} shelves; {n['none']:,} of no film, anime or game; {n['not sure'] + n['unknown']:,} not sure (they stay unsorted "
        'and are always looked at)' + (f"; {n['waits']:,} wait for TMDB or Wikidata" if n['waits'] else ''))
    top = sorted(clips.items(), key=lambda kv: -len(kv[1]))
    for sub, got in top[:12 if not dry else len(top)]:
        say(f'     {r.tree.names.get(sub, sub)}: {len(got)}' + (' (new in the library)' if sub in r.made else ''))
    if len(top) > 12 and not dry:
        say(f'     ... and {len(top) - 12} more')
    if r.low:
        kinds = Counter(r.rows[a]['kind'] for a in r.low)
        say('   the last choice now, like a clip filmed in a cinema: ' + ', '.join(f'{k} {v}(s)' for v, k in kinds.items()))
    for why, k in r.unknown.most_common(20):
        say(f'   left unsorted: {why} ({k} clip(s))')
    if r.missed:
        say(f'   {len(r.missed)} title(s) could not be asked (no internet, or no TMDB key and Wikidata does not know them): '
            'their clips wait, the next --take asks again')
    if r.gone:
        say(f'   {len(r.gone)} clip(s) are not in the library any more')


# ---------------------------------------------------------------- off again

def take_off(con):
    """Everything the reading wrote goes, inside the caller's transaction -> how many clips. A title only it brought in goes too,
    unless a plan, a link or he himself uses it by now."""
    if not _has(con):
        return 0
    was = lt._json(lt._meta(con, 'titles_read'))
    con.execute('DELETE FROM source_subjects WHERE by = ?', (lt.READ,))
    con.execute('DELETE FROM subject_links WHERE by = ?', (lt.READ,))
    for aid, low in con.execute('SELECT id, low FROM sources WHERE low IS NOT NULL').fetchall():
        if lt._json(low).get('by') == lt.LOW_BY:
            con.execute('UPDATE sources SET low = NULL WHERE id = ?', (aid,))
    for sid in was.get('made') or []:
        if con.execute("SELECT 1 FROM subject_links WHERE (a = ? OR b = ?) AND COALESCE(by, '') != 'tree' UNION "
                       "SELECT 1 FROM source_subjects WHERE subject = ? AND COALESCE(by, '') != 'tree'", (sid, sid, sid)).fetchone():
            continue
        con.execute("DELETE FROM source_subjects WHERE subject = ? AND by = 'tree'", (sid,))
        con.execute("DELETE FROM subject_links WHERE (a = ? OR b = ?) AND by = 'tree'", (sid, sid))
        con.execute('DELETE FROM subjects WHERE id = ?', (sid,))
    for sid, note in con.execute("SELECT id, note FROM subjects WHERE kind IN ('franchise', 'type')").fetchall():
        if lt._json(note).get('tree') and lt._alone(con, sid):
            con.execute('DELETE FROM subjects WHERE id = ?', (sid,))
    gone = set(was.get('asked') or [])
    lt._set_meta(con, 'tree_asked', json.dumps({k: v for k, v in lt._json(lt._meta(con, 'tree_asked')).items() if k not in gone},
                                               ensure_ascii=False))
    n = con.execute('SELECT COUNT(*) FROM title_reads').fetchone()[0]
    con.execute('DELETE FROM title_reads')
    con.execute("DELETE FROM meta WHERE name = 'titles_read'")
    return n


def undo(say=None):
    """`library --sort-titles --undo` -> how many clips are off their shelves."""
    from . import library
    say = say or print
    with library.connect() as con:
        n = len(reads(con))
        if not n:
            say('-> no title was read yet: nothing to take off')
            return 0
        copy = lt.backup_before('before-undo')
        lt._change(con, take_off, ('tree', lt.READ))
    say(f'-> the reading of {n:,} clip(s) is taken off again: their shelves, the titles only it brought in, and the marks of the fan '
        'dubs and reactions; what you put by hand stays')
    kept = sorted(folder().glob('taken-*')) if folder().is_dir() else []
    if kept:
        say(f'   the answers are still there: python run.py library --sort-titles --take --from "{kept[-1]}"')
    say(f'   a copy from before this: {copy}')
    return n


# ---------------------------------------------------------------- what the lists say

def reminder():
    """For the end of a video (`final`): one line when enough new clips wait to be read, else ''. Never a stop."""
    from . import library
    try:
        if not lt.on() or not library.db_path().exists():
            return ''
        with library.connect() as con:
            n = len(to_read(con)[0]) if lt.started(con) else 0
    except Exception:
        return ''
    return f'next: {n} new clips of the B-roll library are on no shelf yet (python run.py library --sort-titles: a helper reads their titles, once)' \
        if n >= WORTH else ''


def lines(con, tree, read):
    """For `library --tree`: the kinds, and what waits."""
    out, kinds = [], Counter(r['kind'] for r in read.values() if r['kind'])
    if kinds:
        out.append('Known by reading their titles: ' + ', '.join(f'{kinds[k]} {k}(s)' for k in KINDS if kinds[k])
                   + ' (fan dubs and reactions are the last choice)')
    if waits := sum(r['state'] == 'waits' for r in read.values()):
        out.append(f'{waits:,} clip(s) were read and wait for TMDB or Wikidata: python run.py library --sort-titles --take')
    if new := len(to_read(con, tree, read)[0]):
        out.append(f'{new:,} clip(s) nobody read yet: python run.py library --sort-titles (a helper reads their titles, once each)')
    return out


def command(a):
    """`library --sort-titles` and its options -> the exit code."""
    if a.undo:
        undo()
        return 0
    if a.take:
        return 0 if take(a.from_, a.dry)[1] else 1
    packets(a.dry)
    return 0
