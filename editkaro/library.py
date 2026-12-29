"""The B-roll library's memory (010, phase 1): everything EditKaro learns about a clip, a GIF or a picture it found
online, kept in one database for every later video.

    python run.py library                 what it holds: sources, moments, people and films, the space, what is missing
    python run.py library --to-json       index.json and every map.json written from the database (an older EditKaro
                                          reads them: the way back)
    python run.py library --move --dry    what the move from the JSON files brings in, compared (writes nothing)
    python run.py library --move          bring index.json and the maps in again (after an older EditKaro changed them)
    python run.py library --check [--deep]   which files are missing, unknown or damaged (phase 2: library_files.py)
    python run.py library --space         the space by kind, and the 20 biggest sources
    python run.py library --clean [--yes] what could be deleted to free space (--yes: delete it; never a record)
    python run.py library --keep <source> never delete this source's files (--unkeep undoes it)
    python run.py library --searches [--person NAME]   the searches that worked and failed, by person (011 phase 5)
    python run.py library --low           the low-quality sources, with why, and the better copies found (EK-018)
    python run.py library --low <source> --why "filmed in a cinema"    mark one by hand (its name, title or link)
    python run.py library --not-low <source>    never call this source low quality, whatever was measured
    python run.py library --fresh [title] [--dry]   when a title was last checked for newer official videos, and what is new
                                          (EK-024, fresh.py)
    python run.py library --clearer [--dry]   the same shots found in an official video of the library (--undo; sameshot.py)
    python run.py library --not-same <source>   its clearer copy is not the same: it counts again
    python run.py library --who <source> "Hanuman (Dara Singh) in Ramayan (1987)"   who is in a link of yours (linknames.py)
    python run.py library --tree [--dry]  sorted by type, franchise, title and character (EK-023, librarytree.py): --dry shows
                                          what would be sorted where; --undo takes the sorting off again
    python run.py library --put <source or title> "<title, franchise or type>"   a correction by hand: it always wins
    python run.py library --sort-titles   EK-031: packets of the clips code could not sort, for the editkaro-library-sorter helpers;
                                          --take puts their sure answers on the shelves (--dry, --from <folder>); --undo (sorttitles.py)

What is kept: each source's record (where it came from, its title, licence, height, quality ...), the moments mapped
inside it (seconds, who, what happens, the mood, close or wide: its map), its shots, and where each project used it.
The videos and pictures stay files in the downloads folder (`~/.cache/editkaro/assets`, settings "asset_library").
Deleting a file never deletes what was learned about it; only a site's own terms remove a record (TMDB's 6 months,
Pixabay's day: assets.clean()).

Where: `~/.cache/editkaro/library.db` (settings "library_db"), next to the downloads folder, never inside it, so
deleting the downloads (or moving them to another drive) never touches the research. SQLite comes with Python: WAL
mode (several steps may write at once), one transaction per change, a copy before every B-roll search and `--place`
(library-backups/, the last 5). A downloads folder other than the one the settings name (the tests' own folders)
keeps its own database inside it.

The move: the first time the database is opened, index.json, every map.json and the shots in frames.json come in,
and everything is compared with the files before it is kept (else nothing is kept and the step stops). index.json
stays as it was (and a copy, index-before-library.json). Later, an index.json changed by an older EditKaro is brought
in again: merged, its values over the database's, nothing in the database deleted by it.

Why SQLite and not one JSON file rewritten on every change: docs/research.md, section 30.
"""
import argparse
import contextlib
import datetime
import json
import os
import re
import shutil
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from .common import fmt_size, load_json, save_json, settings

DB_NAME = 'library.db'
SCHEMA = 12                       # 12: EK-035, what a change of who is on screen was about (detail, value) and what code does by a rule (follows); 11: EK-024, when a title was last checked for newer footage, and the climbs; 10: EK-023, who said a label (by, made, why); 9: EK-018, low-quality marks and the better copies found; 8: the moments' meanings
BACKUPS_KEPT = 5
VIDEO_SUFFIXES = ('.mp4', '.webm', '.mkv', '.mov', '.gif')
STRETCH_KEYS = ('a', 'b', 'who', 'what', 'mood', 'shot', 'bad')
USE_KEYS = ('project', 'item', 'date')

TABLES = """
CREATE TABLE IF NOT EXISTS meta (
    name TEXT PRIMARY KEY,
    value TEXT
);
-- one row per thing found online: a video, a GIF, a picture. `data` is its whole record, as index.json had it
-- (every field, also ones added later); the columns beside it are copies of the main fields, for searching.
CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,                 -- 'yt:<id>', 'dm:<id>', 'ia:<identifier>', 'x:<post>', 'web:<hash>', 'giphy:<id>', 'tmdb:...', 'wikimedia:...'
    platform TEXT,                       -- the record's "source": youtube, tmdb, wikimedia, giphy, x, web, pexels ...
    platform_id TEXT,
    url TEXT,
    title TEXT,
    creator TEXT,                        -- the channel, or the author
    official INTEGER,
    folder TEXT,                         -- inside the downloads folder
    file TEXT,
    duration REAL,
    best_height INTEGER,
    licence TEXT,
    credit_line TEXT,
    expires TEXT,                        -- a site's terms (TMDB: 6 months)
    discovered TEXT,                     -- the record's "fetched"
    status TEXT NOT NULL DEFAULT 'ok',   -- 'ok' | 'gone' | 'replaced' (phase 2)
    gone_why TEXT,
    replaced_by TEXT,
    gone_checked TEXT,                   -- the day the site was last asked (a gone video is asked again after 30 days)
    kept INTEGER NOT NULL DEFAULT 0,     -- `library --keep`: its files are never deleted by `library --clean`
    shots TEXT,                          -- [[start, end], ...] from frames.json: kept when the files go
    shots_fps REAL,
    data TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS sources_platform ON sources(platform);
-- 010 phase 2: the copies on this computer. Their own life: a file that goes only gets present = 0, never a deleted
-- record. checksum is BLAKE2b (Python's own); start_s / end_s are a piece's stretch of its source.
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    source TEXT REFERENCES sources(id) ON DELETE CASCADE,   -- empty: a file nobody knows
    kind TEXT NOT NULL,                  -- search (360p), piece, video, gif, picture, stock, frames, map, sheet, other
    path TEXT NOT NULL UNIQUE,           -- inside the downloads folder, with / slashes
    start_s REAL,
    end_s REAL,
    height INTEGER,
    duration REAL,
    bytes INTEGER,
    checksum TEXT,
    present INTEGER NOT NULL DEFAULT 1,
    verified TEXT,                       -- the day it was last read and found whole
    made TEXT
);
CREATE INDEX IF NOT EXISTS files_source ON files(source, kind);
-- a stretch worth using inside a source (its map). A newer map of a source keeps the old stretches (latest = 0).
CREATE TABLE IF NOT EXISTS moments (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    start_s REAL NOT NULL,
    end_s REAL NOT NULL,
    who TEXT,
    what TEXT,
    mood TEXT,
    shot TEXT,
    bad TEXT,
    made_by TEXT,                        -- 'gemini <model>' or 'claude' (a judge)
    made TEXT,
    latest INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS moments_source ON moments(source, latest, start_s);
-- where a project used a source. 010 phase 4 adds the columns below it (see _schema): where in the edit and in the
-- source, which line, the layout, the judge's reason and its status
CREATE TABLE IF NOT EXISTS uses (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    project TEXT,
    item TEXT,
    date TEXT,
    data TEXT NOT NULL,                  -- the use as index.json had it
    UNIQUE (source, data)
);
CREATE INDEX IF NOT EXISTS uses_project ON uses(project);
-- 011 phase 1: every mistake or good choice found in a video (editkaro/findings.py). One row each (`key` stops a
-- second copy when the files are read again). `test` marks the test video: kept, left out of any pattern.
CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    project TEXT NOT NULL,
    test INTEGER NOT NULL DEFAULT 0,
    found_by TEXT,                       -- check | critic | judge | you | final edit
    stage TEXT,                          -- cut, plan, research, search, judge, polish, critic, storyboards, final edit
    kind TEXT NOT NULL,                  -- one fixed list (findings.KINDS), 'good' and 'other'
    how_bad TEXT,                        -- must | should | could (the critic's)
    genre TEXT,                          -- the video's kind
    subjects TEXT,                       -- the person or film it was about
    item TEXT,                           -- the place or clip (P12)
    beat INTEGER,
    line TEXT,
    at_s REAL,
    source TEXT,                         -- the site of a search
    query TEXT,
    what TEXT,
    fix TEXT,                            -- what fixed it (his words when it was him)
    why TEXT,                            -- the cause, when known (phase 2)
    status TEXT NOT NULL DEFAULT 'open', -- open | fixed | skipped | on purpose
    rule TEXT,                           -- the rule it led to or went against (phase 2)
    round INTEGER,
    made TEXT
);
CREATE INDEX IF NOT EXISTS findings_kind ON findings(kind, project);
-- one row of measures for each video (learn --progress); a number the steps don't write yet stays empty
CREATE TABLE IF NOT EXISTS progress (
    project TEXT PRIMARY KEY,
    test INTEGER NOT NULL DEFAULT 0,
    genre TEXT,
    minutes REAL,
    critic_first REAL,
    critic_last REAL,
    critic_rounds INTEGER,
    must_fixes INTEGER,
    corrections INTEGER,
    per_10_min REAL,
    places INTEGER,
    places_filled INTEGER,
    filled_first_try INTEGER,
    searches INTEGER,
    searches_per_filled REAL,
    downloads_per_clip REAL,
    broll_minutes REAL,
    rules_given INTEGER,
    rules_held INTEGER,
    rules_broke INTEGER,
    repeated INTEGER,
    made TEXT
);
-- 010 phase 3, the library first: the people, characters, films and franchises that were looked for, their links
-- (a character played_by a person; a character in a film; a film part_of a franchise), what each source is about, and
-- what the researchers found for a person (kept for every later video). The words index (FTS5) is `words`, made in
-- _schema() (a computer without FTS5 simply has no word ranking).
CREATE TABLE IF NOT EXISTS subjects (
    id TEXT PRIMARY KEY,                 -- 'character:hanuman', 'person:dara-singh', 'film:ramayan-1987', 'franchise:...'
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    aliases TEXT,                        -- a JSON list: other spellings, Hindi letters
    note TEXT,
    made TEXT
);
CREATE TABLE IF NOT EXISTS subject_links (
    a TEXT NOT NULL,
    how TEXT NOT NULL,                   -- played_by | in | part_of
    b TEXT NOT NULL,
    PRIMARY KEY (a, how, b)
);
CREATE TABLE IF NOT EXISTS source_subjects (
    source TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    subject TEXT NOT NULL,
    PRIMARY KEY (source, subject)
);
CREATE TABLE IF NOT EXISTS research (
    id INTEGER PRIMARY KEY,
    subject TEXT NOT NULL,               -- the subject's key in that video's plan
    project TEXT NOT NULL,
    date TEXT,
    need TEXT,                           -- variety | exact | brief
    names TEXT,                          -- the names it was about, normalised, joined with |
    data TEXT NOT NULL DEFAULT '{}',     -- works, links, searches, items, not_found, notes, site
    UNIQUE (subject, project)
);
-- 011 phase 5, searches remembered (editkaro/queries.py): every search of a B-roll place, with how it did and, through
-- query_sources, which sources it found, which of them were picked and used (the `uses` above) and are still in his final
-- edit. `subjects` = the people who must be seen (normalised, sorted, joined with |); `need` = exact | intro | mood.
CREATE TABLE IF NOT EXISTS queries (
    id INTEGER PRIMARY KEY,
    project TEXT NOT NULL,
    item TEXT NOT NULL,
    subjects TEXT NOT NULL DEFAULT '',
    need TEXT NOT NULL DEFAULT '',
    site TEXT NOT NULL,
    text TEXT NOT NULL,
    step INTEGER,
    why TEXT,                            -- the step's name and reason (too broad, other name, fan words ...)
    results INTEGER,
    naming_all INTEGER,                  -- titles naming every person who must be seen
    naming_film INTEGER,
    kept INTEGER NOT NULL DEFAULT 0,
    downloaded INTEGER NOT NULL DEFAULT 0,
    picked INTEGER NOT NULL DEFAULT 0,   -- clips of this search the judge picked
    used INTEGER NOT NULL DEFAULT 0,     -- ... that were used in the edit
    in_final INTEGER,                    -- ... that are still in his finished edit (NULL: not known yet)
    test INTEGER NOT NULL DEFAULT 0,
    date TEXT,
    UNIQUE (project, item, site, text)
);
CREATE INDEX IF NOT EXISTS queries_who ON queries(subjects, need, site);
CREATE TABLE IF NOT EXISTS query_sources (
    query INTEGER NOT NULL REFERENCES queries(id) ON DELETE CASCADE,
    source TEXT NOT NULL,                -- a source's id (sources.id); a deleted record leaves this note
    moment INTEGER,                      -- the map's stretch that was picked (moments.id)
    start_s REAL,
    end_s REAL,
    picked INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0,
    in_final INTEGER,
    approx INTEGER NOT NULL DEFAULT 0,   -- 1: an older log did not say which search found it
    PRIMARY KEY (query, source)
);
-- 011 phase 2, rules with a reach (editkaro/rulefacts.py): the facts of the rules in rules.md, joined by the rule's number
-- (the words stay in rules.md). A row with no number is an offer he said no to (never offered again).
CREATE TABLE IF NOT EXISTS rules (
    id INTEGER PRIMARY KEY,
    num INTEGER UNIQUE,                  -- the rule's number (R12) in rules.md
    key TEXT,                            -- the offer it came from
    kind TEXT,                           -- the kind of mistake it is about (findings.KINDS); empty: not counted
    reach TEXT NOT NULL DEFAULT 'every video',   -- every video | kind:<genre> | subject:<name> | project:<name>
    stage TEXT,                          -- which helper's step: cut, plan, research, judge, polish, critic
    made TEXT,
    said TEXT,                           -- his own words ("always ...")
    evidence TEXT,                       -- a JSON list of lines
    status TEXT NOT NULL DEFAULT 'active',       -- active | changed | retired | declined
    replaced_by INTEGER,
    why TEXT,
    kept_votes INTEGER NOT NULL DEFAULT 0,       -- votes against already looked at (he said keep it)
    kept_broke INTEGER NOT NULL DEFAULT 0,
    updated TEXT
);
-- a rule given to a video: held (its mistake did not come back), broke (it did), or unknown
CREATE TABLE IF NOT EXISTS rule_uses (
    rule INTEGER NOT NULL,
    project TEXT NOT NULL,
    helper TEXT NOT NULL DEFAULT 'all',
    result TEXT NOT NULL,
    made TEXT,
    PRIMARY KEY (rule, project, helper)
);
-- a change of his that went against a rule
CREATE TABLE IF NOT EXISTS rule_votes (
    rule INTEGER NOT NULL,
    key TEXT NOT NULL,
    project TEXT,
    why TEXT,
    made TEXT,
    PRIMARY KEY (rule, key)
);
-- 010 phase 5, the search by meaning (editkaro/meaning.py): each moment's vector, made from its words by the meaning
-- model; `sig` names the words and the model (another one: made again)
CREATE TABLE IF NOT EXISTS meanings (
    moment INTEGER PRIMARY KEY,
    sig TEXT NOT NULL,
    vec BLOB NOT NULL                    -- 384 numbers, float16
);
-- EK-018 (editkaro/lowquality.py): a better clip was chosen where a low-quality moment of the library would have fitted.
-- scene = 1: the place asked for that exact scene, so the low moment is not offered for it again in any video;
-- 0 (a mood): only not at that place again
CREATE TABLE IF NOT EXISTS better_copies (
    low TEXT NOT NULL,                   -- the low-quality source, and the start of its moment
    start_s REAL NOT NULL,
    better TEXT NOT NULL,                -- the source chosen instead, and its seconds
    better_in REAL,
    better_out REAL,
    scene INTEGER NOT NULL DEFAULT 0,
    project TEXT NOT NULL,
    item TEXT NOT NULL,
    date TEXT,
    PRIMARY KEY (low, start_s, project, item)
);
-- EK-024 (editkaro/fresh.py): when the official channels were last asked about a title, and what they had
CREATE TABLE IF NOT EXISTS checks (
    title TEXT PRIMARY KEY,              -- 'film:ramayan-1987' (subjects.id)
    name TEXT,
    tmdb TEXT,                           -- 'movie/123' or 'tv/123'
    released TEXT,                       -- the day it came out, or will
    last TEXT,                           -- the day it was last checked
    newest TEXT,                         -- the date of the newest official video seen
    next TEXT,                           -- the day it is due again
    found TEXT                           -- the official videos the library does not have yet (a JSON list)
);
-- EK-024: a character whose best clip was not official yet, searched again in this video: how far they were then
CREATE TABLE IF NOT EXISTS climbs (
    who TEXT NOT NULL,                   -- the character or person (subjects.id), and the title they are in ('' = any)
    title TEXT NOT NULL DEFAULT '',
    project TEXT NOT NULL,
    date TEXT,
    step INTEGER,                        -- 0 filmed in a cinema, 1 low quality, 2 clear, 3 official (lowquality.STEPS)
    best TEXT,                           -- their best clip then
    query TEXT,                          -- the search ('' = nothing was searched)
    found TEXT,                          -- the videos it brought (a JSON list)
    PRIMARY KEY (who, title, project)
);
"""


class MoveError(RuntimeError):
    """The move from the JSON files found a difference: nothing was kept."""


class NotInTests(RuntimeError):
    """A test opened the owner's own library: the tests never do (EDITKARO_LIBRARY=off, set by `run.py test`)."""


# ---------------------------------------------------------------- where it lives

def _configured_library():
    from . import assets
    return Path(settings().get('asset_library') or (assets.CACHE / 'assets'))


def _same(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return str(a) == str(b)


def is_main():
    """True for the owner's own library (not a test's folder)."""
    from . import assets
    return bool(settings().get('library_db')) or _same(assets.library(), _configured_library())


def _guard(path):
    """The tests never open the owner's own library (as they never use his keys): `run.py test` sets
    EDITKARO_LIBRARY=off, and a test that forgot to point assets.library at a folder of its own fails here."""
    if os.environ.get('EDITKARO_LIBRARY') == 'off' and is_main():
        raise NotInTests(f'a test opened your B-roll library ({path}): point assets.library at a folder of the test')


def db_path(lib=None):
    """settings "library_db", else ~/.cache/editkaro/library.db, next to the downloads folder. A downloads folder
    other than the settings' one (the tests point it at a folder of their own) keeps its database inside it."""
    from . import assets
    s = settings()
    if s.get('library_db'):
        return Path(s['library_db']).expanduser()
    lib = assets.library() if lib is None else lib
    configured = Path(s.get('asset_library') or (assets.CACHE / 'assets'))
    return assets.CACHE / DB_NAME if _same(lib, configured) else lib / DB_NAME


# ---------------------------------------------------------------- the connection

USES_COLUMNS = (
    ('uses', (('test', 'INTEGER NOT NULL DEFAULT 0'), ('genre', 'TEXT'), ('subjects', 'TEXT'), ('moment', 'INTEGER'),
              ('mood', 'TEXT'), ('edit_from', 'REAL'), ('edit_to', 'REAL'), ('source_in', 'REAL'), ('source_out', 'REAL'),
              ('line', 'TEXT'), ('line_text', 'TEXT'), ('layout', 'TEXT'), ('why', 'TEXT'), ('status', 'TEXT'),
              ('replaced_by', 'TEXT'), ('note', 'TEXT'), ('updated', 'TEXT'))),
    ('findings', (('use', 'INTEGER'), ('event', 'TEXT'),                   # the use it is about; approved, replaced ...
                  ('detail', 'TEXT'), ('value', 'REAL'))),                 # EK-035: 'smile', 'corner:top left' ... (viewrules.py), a number
    ('rules', (('detail', 'TEXT'), ('follows', 'TEXT'))),                  # EK-035: the same, and the JSON "set" code follows by itself
    ('better_copies', (('how', 'TEXT'),)),             # EK-024: 'same pictures' (sameshot.py), 'judge', 'you' (not the same)
)


LABEL_COLUMNS = (('subject_links', ('by', 'made')), ('source_subjects', ('by', 'why')))


def _schema(con):
    con.executescript(TABLES)
    have = {r[1] for r in con.execute('PRAGMA table_info(sources)')}      # a database of phase 1 (schema 2) gets the new
    for name, ddl in (('gone_checked', 'TEXT'), ('kept', 'INTEGER NOT NULL DEFAULT 0'),       # columns of phase 2 and
                      ('about', 'TEXT'), ('looked', 'TEXT'),                                   # of phase 3 (about, looked)
                      ('low', 'TEXT')):                    # EK-018: a mark by hand or by a judge, {'low', 'why', 'by', 'date'}
        if name not in have:
            con.execute(f'ALTER TABLE sources ADD COLUMN {name} {ddl}')
    for table, cols in USES_COLUMNS:                                      # 010 phase 4: a use's story, and a finding's link
        have = {r[1] for r in con.execute(f'PRAGMA table_info({table})')}
        for name, ddl in cols:
            if name not in have:
                con.execute(f'ALTER TABLE {table} ADD COLUMN {name} {ddl}')
    for table, cols in LABEL_COLUMNS:                                    # EK-023: who said a label: the sorting (tree), a plan, you
        have = {r[1] for r in con.execute(f'PRAGMA table_info({table})')}
        for name in cols:
            if name not in have:
                con.execute(f'ALTER TABLE {table} ADD COLUMN {name} TEXT')
    for ddl in ("CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(text, moment UNINDEXED, "
                "tokenize = \"unicode61 remove_diacritics 0 categories 'L* N* Co Mn Mc'\")",
                'CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(text, moment UNINDEXED)'):
        try:                                       # the word search of phase 3 (SQLite's FTS5; Hindi letters kept whole)
            con.execute(ddl)
            break
        except sqlite3.Error:
            continue
    con.execute(f'PRAGMA user_version = {SCHEMA}')


def has_words(con):
    """The words index exists in this database."""
    return con.execute("SELECT 1 FROM sqlite_master WHERE name = 'words'").fetchone() is not None


def has_fts():
    return True if sqlite3.sqlite_version_info >= (3, 9) else False


def _copy_before_schema(path, con, have):
    """EK-023: a library made by an older EditKaro is copied once before its tables get new columns
    (library-backups/before-schema-10.db, never pushed out by later copies). Nothing when it is new, or was copied."""
    if not have or not is_main():                      # (a new library; a folder of its own, as the tests')
        return
    out = Path(path).parent / 'library-backups' / f'before-schema-{SCHEMA}.db'
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix('.part')
    dst = sqlite3.connect(str(part))
    try:
        con.backup(dst)
    finally:
        dst.close()
    os.replace(part, out)


def _open(path):
    con = sqlite3.connect(str(path), timeout=30, isolation_level=None)   # transactions by hand (BEGIN IMMEDIATE)
    con.execute('PRAGMA busy_timeout = 30000')
    con.execute('PRAGMA foreign_keys = ON')
    have = con.execute('PRAGMA user_version').fetchone()[0]
    if have < SCHEMA:
        _copy_before_schema(path, con, have)
        con.execute('PRAGMA journal_mode = WAL')       # kept in the file: several steps may read and write at once
        _schema(con)
    con.execute('PRAGMA synchronous = NORMAL')         # safe with WAL: a power cut loses at most the last change
    return con


@contextlib.contextmanager
def _txn(con):
    """One change, all or nothing; a second writer waits its turn (BEGIN IMMEDIATE)."""
    con.execute('BEGIN IMMEDIATE')
    try:
        yield con
    except BaseException:
        con.execute('ROLLBACK')
        raise
    con.execute('COMMIT')


@contextlib.contextmanager
def connect(write=False):
    """The library's database, opened for one step and closed after it (Windows never finds it held open). The first
    time (and when an older EditKaro changed index.json since) the JSON files are brought in first."""
    from . import assets
    lib = assets.library()
    path = db_path(lib)
    _guard(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = _open(path)
    try:
        if _stamp(lib / 'index.json') not in ('', _meta(con, 'json_stamp')):
            _bring_in(con, lib)
        if write:
            with _txn(con):
                yield con
        else:
            yield con
    finally:
        con.close()


def _meta(con, name, default=None):
    r = con.execute('SELECT value FROM meta WHERE name = ?', (name,)).fetchone()
    return r[0] if r else default


def _set_meta(con, name, value):
    con.execute('INSERT INTO meta (name, value) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value',
                (name, value))


def _stamp(f):
    """The file's size and time ('' when there is none): index.json changed since it was last brought in."""
    try:
        st = os.stat(f)
    except OSError:
        return ''
    return f'{st.st_mtime_ns}:{st.st_size}'


# ---------------------------------------------------------------- records (index.json's "assets")

def _dump(x, sort=False):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'), sort_keys=sort)


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _sql(v):
    """A column's value: text, a number or nothing (anything else as its JSON text: the record itself stays whole)."""
    return v if v is None or isinstance(v, (str, int, float)) else _dump(v)


def _cols(aid, rec):
    plat, _, pid = str(aid).partition(':')
    off = rec.get('official')
    cols = {'platform': rec.get('source') or plat, 'platform_id': pid or None, 'url': rec.get('url'),
            'title': rec.get('title'), 'creator': rec.get('channel') or rec.get('author'),
            'official': None if off is None else int(bool(off)), 'folder': rec.get('folder'), 'file': rec.get('file'),
            'duration': _num(rec.get('duration')), 'best_height': rec.get('height') if isinstance(rec.get('height'), int)
            and not isinstance(rec.get('height'), bool) else None, 'licence': rec.get('licence'),
            'credit_line': rec.get('credit_line'), 'expires': rec.get('expires'), 'discovered': rec.get('fetched')}
    return {**{k: _sql(v) for k, v in cols.items()}, 'data': _dump(rec)}


def _put(con, aid, rec):
    """A record kept whole (its columns follow it); its shots, status and moments are left as they are."""
    cols = _cols(aid, {k: v for k, v in rec.items() if k != 'used'})
    names = ', '.join(cols)
    con.execute(f'INSERT INTO sources (id, {names}) VALUES (?{", ?" * len(cols)}) ON CONFLICT(id) DO UPDATE SET '
                + ', '.join(f'{k} = excluded.{k}' for k in cols), (aid, *cols.values()))


def _record(con, aid):
    r = con.execute('SELECT data FROM sources WHERE id = ?', (aid,)).fetchone()
    return json.loads(r[0]) if r else None


def _use_of(data):
    u = json.loads(data)
    return {**{k: u[k] for k in USE_KEYS if k in u}, **{k: v for k, v in u.items() if k not in USE_KEYS}}


def _uses(con, aid):
    return [_use_of(r[0]) for r in con.execute('SELECT data FROM uses WHERE source = ? ORDER BY id', (aid,))]


def _add_use(con, aid, u):
    """-> 1 when the use is new (the same place used again the same day is one use)."""
    if not isinstance(u, dict):
        return 0
    cur = con.execute('INSERT OR IGNORE INTO uses (source, project, item, date, data) VALUES (?, ?, ?, ?, ?)',
                      (aid, u.get('project'), u.get('item'), u.get('date'), _dump(u, sort=True)))
    return cur.rowcount


def index():
    """{'version': 1, 'assets': {id: record with its 'used' list}}: index.json as it was (a fresh copy each time)."""
    with connect() as con:
        out = {}
        for aid, data in con.execute('SELECT id, data FROM sources ORDER BY rowid'):
            out[aid] = {**json.loads(data), 'used': []}
        for aid, data in con.execute('SELECT source, data FROM uses ORDER BY id'):
            if aid in out:
                out[aid]['used'].append(_use_of(data))
    return {'version': 1, 'assets': out}


def get(aid):
    """One record with its 'used' list, or None."""
    with connect() as con:
        rec = _record(con, aid)
        return None if rec is None else {**rec, 'used': _uses(con, aid)}


def remember(aid, info):
    """A source's record, with these fields added or changed (None leaves a field as it is) -> the record."""
    with connect(write=True) as con:
        rec = _record(con, aid) or {}
        rec.update({k: v for k, v in info.items() if v is not None and k != 'used'})
        rec.setdefault('fetched', datetime.date.today().isoformat())
        _put(con, aid, rec)
        for u in info.get('used') or []:
            _add_use(con, aid, u)
        if not _has_shots(con, aid):
            _take_shots(con, aid, rec)
        return {**rec, 'used': _uses(con, aid)}


def save_all(ix):
    """index.json's whole dict written back: a changed or new record is kept, a new use added. Nothing is ever
    deleted here: a record left out stays (forget() is the only way out, for a site's terms)."""
    recs = (ix or {}).get('assets') or {}
    with connect(write=True) as con:
        have = dict(con.execute('SELECT id, data FROM sources'))
        for aid, a in recs.items():
            if not isinstance(a, dict):
                continue
            rec = {k: v for k, v in a.items() if k != 'used'}
            if have.get(aid) != _dump(rec):
                _put(con, aid, rec)
            for u in a.get('used') or []:
                _add_use(con, aid, u)


def forget(aid):
    """A record removed with its moments and uses: only when a site's terms say so (TMDB after 6 months)."""
    with connect(write=True) as con:
        con.execute('DELETE FROM sources WHERE id = ?', (aid,))


# ---------------------------------------------------------------- maps (a source's moments)

def _stretches(con, aid):
    """The latest map's rows, in the order they were kept (as map.json had them: research sorts them by time)."""
    return con.execute('SELECT start_s, end_s, who, what, mood, shot, bad, made_by, made FROM moments '
                       'WHERE source = ? AND latest = 1 ORDER BY id', (aid,)).fetchall()


def _as_map(rows):
    return {'version': 1, 'by': rows[0][7], 'made': rows[0][8],
            'stretches': [dict(zip(STRETCH_KEYS, r[:7])) for r in rows]}


def load_map(aid):
    """A source's map as map.json had it ({'version', 'by', 'made', 'stretches': [{a, b, who, what, mood, shot,
    bad}]}), or None."""
    with connect() as con:
        rows = _stretches(con, aid)
    return _as_map(rows) if rows else None


def _replace_map(con, aid, stretches, by, made):
    """-> the stretches kept (0: none, or the same map as before). The old ones stay, marked not latest."""
    st = _good(stretches)
    if not st:
        return 0
    old = _stretches(con, aid)
    if old and [dict(zip(STRETCH_KEYS, r[:7])) for r in old] == [{k: s.get(k) for k in STRETCH_KEYS} for s in st] \
            and old[0][7] == by:
        return 0
    con.execute('UPDATE moments SET latest = 0 WHERE source = ? AND latest = 1', (aid,))
    con.executemany('INSERT INTO moments (source, start_s, end_s, who, what, mood, shot, bad, made_by, made) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    [(aid, s.get('a'), s.get('b'), s.get('who'), s.get('what'), s.get('mood'), s.get('shot'),
                      s.get('bad'), by, made) for s in st])
    return len(st)


def save_map(aid, stretches, by, made=None):
    """A source's map kept (stretches already checked: research.clean_stretches) -> how many stretches."""
    with connect(write=True) as con:
        if _record(con, aid) is None:
            return 0
        _replace_map(con, aid, stretches, by, made or datetime.date.today().isoformat())
    return len(_good(stretches))


def mapped():
    """[(id, record)] of the sources with a map, in the order they were found."""
    with connect() as con:
        return [(aid, json.loads(data)) for aid, data in con.execute(
            'SELECT id, data FROM sources WHERE id IN (SELECT DISTINCT source FROM moments WHERE latest = 1) '
            'ORDER BY rowid')]


# ---------------------------------------------------------------- shots (from frames.json)

def frames_folder(rec):
    """Where a source's fingerprint (frames.json, frames.npy) lives: its folder, or next to its video file (a GIF:
    giphy/<id>.mp4 -> giphy/<id>/)."""
    from . import assets
    if rec.get('folder'):
        return assets.library() / rec['folder']
    f = rec.get('file')
    if f and Path(f).suffix.lower() in VIDEO_SUFFIXES:
        return assets.library() / Path(f).with_suffix('')
    return None


def _has_shots(con, aid):
    r = con.execute('SELECT shots FROM sources WHERE id = ?', (aid,)).fetchone()
    return bool(r and r[0])


def _take_shots(con, aid, rec):
    """The shots in a source's frames.json kept with its record -> 1 when kept."""
    d = frames_folder(rec)
    fr = load_json(d / 'frames.json') if d and (d / 'frames.json').exists() else None
    shots = (fr or {}).get('shots')
    if not shots:
        return 0
    con.execute('UPDATE sources SET shots = ?, shots_fps = ? WHERE id = ?', (_dump(shots), _num(fr.get('fps')), aid))
    return 1


def shots(aid):
    """A source's shots [[start, end]] ([] when not known): kept with its record, so they stay when its files go."""
    with connect() as con:
        r = con.execute('SELECT shots, data FROM sources WHERE id = ?', (aid,)).fetchone()
        if not r:
            return []
        if r[0]:
            return json.loads(r[0])
        with _txn(con):                                 # fingerprinted after it was remembered: kept from now on
            _take_shots(con, aid, json.loads(r[1]))
        r = con.execute('SELECT shots FROM sources WHERE id = ?', (aid,)).fetchone()
        return json.loads(r[0]) if r and r[0] else []


# ---------------------------------------------------------------- the move from the JSON files

def _good(stretches):
    """A map's stretches that have their seconds (a damaged one is left out, never a stop)."""
    return [s for s in stretches or [] if isinstance(s, dict) and all(
        isinstance(s.get(k), (int, float)) and not isinstance(s.get(k), bool) for k in ('a', 'b'))]


def _file_map(lib, rec):
    """A source's map.json as the JSON era kept it (None when there is none, or it can't be read)."""
    mf = lib / rec['folder'] / 'map.json' if rec.get('folder') else None
    try:
        m = load_json(mf, None) if mf and mf.exists() else None
    except (ValueError, OSError):
        return None
    return m if isinstance(m, dict) and _good(m.get('stretches')) else None


def _bring_in(con, lib, quiet=None, force=False):
    """index.json, the maps and the shots brought in (inside one transaction), then compared. -> counts (None when
    another step brought it in meanwhile)."""
    first = _meta(con, 'json_stamp') is None
    src = lib / 'index.json'
    with _txn(con):
        stamp = _stamp(src)
        if not force and stamp == _meta(con, 'json_stamp'):
            return None
        n = _import(con, lib)
        problems = verify(con, lib)
        if problems:
            raise MoveError('the B-roll library could not move into its database (nothing was kept; index.json and '
                            'the maps are as they were): ' + '; '.join(problems[:5])
                            + (f' (and {len(problems) - 5} more)' if len(problems) > 5 else ''))
        _set_meta(con, 'json_stamp', stamp)
        now = datetime.datetime.now().isoformat(timespec='seconds')
        _set_meta(con, 'moved' if first else 'brought_in', _dump({'at': now, 'from': str(src), **n}))
    if first:
        keep = lib / 'index-before-library.json'
        if not keep.exists():
            shutil.copy2(src, keep)                    # the day of the move, as it was (the way back)
    if quiet is None:
        quiet = not is_main()
    if not quiet:
        print(f"-> the B-roll library {'moved into' if first else 'brought in again from index.json:'} "
              f"{db_path()}: {n['sources']} sources, {n['moments']} moments in {n['maps']} maps, {n['shots']} shot "
              f"lists, {n['uses']} uses (index.json stays as it was)", flush=True)
    return n


def _import(con, lib):
    """Records (merged: the file's values over the database's), uses, the maps (a different map replaces the
    database's, which is kept as not latest) and the shots. -> counts."""
    ix = load_json(lib / 'index.json', {}) or {}
    n = {'sources': 0, 'uses': 0, 'maps': 0, 'moments': 0, 'shots': 0}
    for aid, a in ((ix.get('assets') or {}) if isinstance(ix, dict) else {}).items():
        if not isinstance(a, dict):
            continue
        rec = {k: v for k, v in a.items() if k != 'used'}
        cur = _record(con, aid)
        merged = {**(cur or {}), **rec}
        if cur != merged:
            _put(con, aid, merged)
        n['sources'] += 1
        for u in a.get('used') or []:
            n['uses'] += _add_use(con, aid, u)
        m = _file_map(lib, merged)
        if m:
            _replace_map(con, aid, m['stretches'], m.get('by'), m.get('made'))
            n['maps'] += 1
            n['moments'] += len(_good(m['stretches']))
        n['shots'] += _take_shots(con, aid, merged)    # frames.json, when there, is the truth about the shots
    return n


def verify(con, lib):
    """index.json and the maps compared with the database: every record with the same fields and values, every use,
    every map's stretches, every frames.json's shots. -> [differences] ([] when all came in)."""
    ix = load_json(lib / 'index.json', {}) or {}
    out = []
    for aid, a in ((ix.get('assets') or {}) if isinstance(ix, dict) else {}).items():
        if not isinstance(a, dict):
            continue
        rec = _record(con, aid)
        if rec is None:
            out.append(f'{aid}: no record')
            continue
        diff = [k for k, v in a.items() if k != 'used' and rec.get(k) != v]
        if diff:
            out.append(f'{aid}: {", ".join(diff)} differ')
        want = {_dump(u, sort=True) for u in a.get('used') or [] if isinstance(u, dict)}
        have = {r[0] for r in con.execute('SELECT data FROM uses WHERE source = ?', (aid,))}
        if want - have:
            out.append(f'{aid}: {len(want - have)} use(s) missing')
        m = _file_map(lib, rec)
        if m:
            got = [dict(zip(STRETCH_KEYS, r[:7])) for r in _stretches(con, aid)]
            if got != [{k: s.get(k) for k in STRETCH_KEYS} for s in _good(m['stretches'])]:
                out.append(f'{aid}: its map differs')
        d = frames_folder(rec)
        fr = load_json(d / 'frames.json', None) if d and (d / 'frames.json').exists() else None
        if fr and fr.get('shots'):
            r = con.execute('SELECT shots FROM sources WHERE id = ?', (aid,)).fetchone()
            if not r or not r[0] or json.loads(r[0]) != json.loads(_dump(fr['shots'])):
                out.append(f'{aid}: its shots differ')
    return out


def dry_run(lib=None):
    """The move tried on a copy in memory: -> (counts, differences, what the files hold). Writes nothing."""
    from . import assets
    lib = Path(lib or assets.library())
    con = sqlite3.connect(':memory:', isolation_level=None)
    try:
        con.execute('PRAGMA foreign_keys = ON')
        _schema(con)
        with _txn(con):
            n = _import(con, lib)
        problems = verify(con, lib)
    finally:
        con.close()
    ix = load_json(lib / 'index.json', {}) or {}
    recs = ix.get('assets') or {}
    files = {'records': len(recs), 'use records': sum(len(a.get('used') or []) for a in recs.values()),
             'distinct uses': sum(len({_dump(u, sort=True) for u in a.get('used') or []}) for a in recs.values()),
             'maps': 0, 'stretches': 0, 'frames.json': 0, 'maps without a record': 0}
    folders = {a.get('folder') for a in recs.values() if a.get('folder')}
    for m in lib.rglob('map.json'):
        files['maps'] += 1
        try:
            files['stretches'] += len((load_json(m, {}) or {}).get('stretches') or [])
        except (ValueError, OSError, AttributeError):
            files['maps that cannot be read'] = files.get('maps that cannot be read', 0) + 1
        if m.parent.relative_to(lib).as_posix() not in folders:
            files['maps without a record'] += 1
    files['frames.json'] = sum(1 for _ in lib.rglob('frames.json'))
    return n, problems, files


# ---------------------------------------------------------------- backups and the way back

def backup(keep=BACKUPS_KEPT):
    """A copy of the database (SQLite's own backup, safe while it is used) in library-backups/, the last `keep`
    kept. -> its path (None when there is no database yet)."""
    path = db_path()
    _guard(path)
    if not path.exists():
        return None
    d = path.parent / 'library-backups'
    d.mkdir(parents=True, exist_ok=True)
    out = d / f'library-{datetime.datetime.now():%Y%m%d-%H%M%S}.db'
    if not out.exists():
        src, dst = sqlite3.connect(str(path), timeout=30), sqlite3.connect(str(out))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
    for old in sorted(d.glob('library-*.db'))[:-keep]:
        old.unlink(missing_ok=True)
    return out


def to_json():
    """index.json and the maps (map.json in each source's folder still on disk) written from the database, for an
    older EditKaro (the way back). The day-of-the-move file stays as index-before-library.json. -> (records, maps)."""
    from . import assets
    lib = assets.library()
    _guard(db_path(lib))
    ix = index()
    maps = {}
    with connect() as con:
        for (aid,) in con.execute('SELECT DISTINCT source FROM moments WHERE latest = 1').fetchall():
            maps[aid] = _as_map(_stretches(con, aid))
    n_maps = 0
    for aid, m in maps.items():
        folder = (ix['assets'].get(aid) or {}).get('folder')
        if folder and (lib / folder).is_dir():
            save_json(lib / folder / 'map.json', m)
            n_maps += 1
    save_json(lib / 'index.json', ix)
    con = _open(db_path(lib))                           # (not connect(): written by us, never brought in again)
    try:
        with _txn(con):
            _set_meta(con, 'json_stamp', _stamp(lib / 'index.json'))
    finally:
        con.close()
    return len(ix['assets']), n_maps


# ---------------------------------------------------------------- what it holds

SPACE_KINDS = (('360p copies (to look through)', lambda p: p.name == 'search.mp4'),
               ('pieces (full quality, used)', lambda p: p.name.startswith('piece-')),
               ('fingerprints', lambda p: p.name in ('frames.json', 'frames.npy', 'map.json')),
               ('GIFs', lambda p: p.parts[-2:-1] in (('giphy',), ('tumblr',), ('klipy',))),
               ('videos from links', lambda p: p.name == 'video.mp4'),
               ('stock clips', lambda p: p.parts[-2:-1] == ('stock',)),
               ('pictures', lambda p: p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp')))
PLATFORMS = {'youtube': 'YouTube', 'dailymotion': 'Dailymotion', 'archive': 'Internet Archive', 'tmdb': 'TMDB', 'wikimedia': 'Wikimedia', 'giphy': 'GIPHY', 'tumblr': 'Tumblr', 'klipy': 'KLIPY', 'x': 'X', 'web': 'web', 'page': 'pages shown as proof',
             'pexels': 'Pexels', 'pixabay': 'Pixabay'}


def space(lib):
    """{kind: bytes} of the files in the downloads folder."""
    out = Counter()
    for root, _, files in os.walk(lib):
        for f in files:
            p = Path(root) / f
            try:
                size = p.stat().st_size
            except OSError:
                continue
            rel = p.relative_to(lib)
            kind = next((k for k, test in SPACE_KINDS if test(rel)), 'other')
            out[kind] += size
    return out


def on_disk(lib, rec):
    """Its files are there: its folder, or its file."""
    if rec.get('folder'):
        return (lib / rec['folder']).exists()
    if rec.get('file'):
        return (lib / rec['file']).exists()
    return True


WHO_SPLIT = re.compile(r'\s*(?:,|;|&|/|\band\b|\bwith\b|\+)\s*', re.I)


def report():
    """What the library holds, in a few lines."""
    from . import assets
    lib = assets.library()
    with connect() as con:
        rows = con.execute('SELECT id, platform, official, status, data FROM sources').fetchall()
        n_mom = con.execute('SELECT COUNT(*), COUNT(DISTINCT source) FROM moments WHERE latest = 1').fetchone()
        n_meaning = con.execute('SELECT COUNT(*) FROM meanings WHERE moment IN (SELECT id FROM moments WHERE latest = 1)'
                                ).fetchone()[0]
        moods = Counter(dict(con.execute('SELECT mood, COUNT(*) FROM moments WHERE latest = 1 GROUP BY mood')))
        who = Counter()
        for (w,) in con.execute('SELECT who FROM moments WHERE latest = 1'):
            for name in WHO_SPLIT.split(w or ''):
                name = name.strip(' .')
                if len(name) >= 3 and name.lower() not in ('none', 'nobody', 'unknown', 'no one', 'n/a'):
                    who[name] += 1
        uses = con.execute('SELECT COUNT(*), COUNT(DISTINCT project) FROM uses').fetchone()
        by_project = con.execute('SELECT project, COUNT(DISTINCT source) FROM uses GROUP BY project '
                                 'ORDER BY MAX(date) DESC').fetchall()
        moved = _meta(con, 'moved')
        n_sub = con.execute("SELECT COUNT(*) FROM subjects WHERE kind IN ('person', 'character', 'film')").fetchone()
        sorted_ = _meta(con, 'tree')
        n_res = con.execute('SELECT COUNT(*), COUNT(DISTINCT subject) FROM research').fetchone()
        n_notes = con.execute("SELECT COUNT(*) FROM sources WHERE about IS NOT NULL AND about != '[]'").fetchone()[0], \
            con.execute("SELECT COUNT(*) FROM sources WHERE looked IS NOT NULL AND looked != '[]'").fetchone()[0]
    plats = Counter(PLATFORMS.get(p, p or '?') for _, p, _, _, _ in rows)
    gone = sum(1 for r in rows if r[3] == 'gone')
    missing = [r[0] for r in rows if not on_disk(lib, json.loads(r[4]))]
    films = sorted({re.sub(r'\s*\((backdrop|poster)\)$', '', json.loads(r[4]).get('title') or '')
                    for r in rows if r[1] == 'tmdb'} - {''})
    size = space(lib)
    db = db_path()
    print(f'The B-roll library: {db} ({fmt_size(db.stat().st_size) if db.exists() else "new"}); '
          f'its files: {lib}')
    print(f"  sources: {len(rows)}" + (' (' + ', '.join(f'{v} {k}' for k, v in plats.most_common()) + ')' if rows else '')
          + f", {sum(1 for r in rows if r[2])} official")
    print(f'  moments: {n_mom[0]} in {n_mom[1]} mapped sources'
          + (' (' + ', '.join(f'{k or "?"} {v}' for k, v in moods.most_common(6)) + ')' if moods else ''))
    from . import meaning
    print(f'  search by meaning: ' + (f'{n_meaning} of the {n_mom[0]} moments have theirs (the others the next time the '
                                       'library is searched)' if meaning.on() else 'off (settings "library_meaning")'))
    if who:
        print('  people seen most: ' + ', '.join(f'{k} ({v})' for k, v in who.most_common(10)))
    if films:
        print(f'  films with pictures: {len(films)} (' + ', '.join(films[:8]) + (' ...' if len(films) > 8 else '') + ')')
    print(f'  used: {uses[0]} places in {uses[1]} project(s)'
          + (' (' + ', '.join(f'{p or "?"} {n} sources' for p, n in by_project[:6]) + ')' if by_project else ''))
    print(f'  space: {fmt_size(sum(size.values()))}'
          + (' (' + ', '.join(f'{k} {fmt_size(v)}' for k, v in size.most_common()) + ')' if size else ''))
    print(f'  missing from disk: {len(missing)}' + (' (their records and moments stay; ' + ', '.join(missing[:5])
                                                     + (' ...' if len(missing) > 5 else '') + ')' if missing else ''))
    print(f'  gone from the internet: {gone}')
    if n_sub[0] or n_res[0] or any(n_notes):
        print(f'  kept for later videos: {n_sub[0]} people, characters and films, {n_res[0]} researcher answer(s) '
              f'about {n_res[1]} subject(s); {n_notes[0]} source(s) described as a whole, {n_notes[1]} with a reason it was passed over')
    print('  sorted by franchise: ' + (f"since {json.loads(sorted_)['at'][:10]} (python run.py library --tree)" if sorted_ else
                                       'not yet (python run.py library --tree --dry shows what would be sorted where)'))
    if moved:
        m = json.loads(moved)
        print(f"  moved from index.json and the maps on {m['at'][:10]} (the old file: "
              f"{lib / 'index-before-library.json'})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--to-json', action='store_true', help='write index.json and the maps from the database')
    ap.add_argument('--move', action='store_true', help='bring index.json and the maps in (again)')
    ap.add_argument('--dry', action='store_true', help='with --move, --tree, --fresh or --clearer: only show what would be done')
    ap.add_argument('--check', action='store_true', help='which files are missing, unknown or damaged (phase 2)')
    ap.add_argument('--deep', action='store_true', help='with --check: read every checksum again')
    ap.add_argument('--space', action='store_true', help='the space by kind and the 20 biggest sources')
    ap.add_argument('--clean', action='store_true', help='what could be deleted to free space (deletes nothing)')
    ap.add_argument('--yes', action='store_true', help='with --clean or --memes --remove: delete that list (the owner said yes)')
    ap.add_argument('--remove', action='store_true', help='EK-049: with --memes: the fetched memes, sounds and music away (it shows the size and asks); the next gaming video brings them back')
    ap.add_argument('--keep', metavar='SOURCE', help='never delete this source\'s files')
    ap.add_argument('--unkeep', metavar='SOURCE', help='undo --keep')
    ap.add_argument('--searches', action='store_true', help='011 phase 5: the searches that worked and failed, by person')
    ap.add_argument('--person', metavar='NAME', help='with --searches: only this person')
    ap.add_argument('--history', metavar='NAME', help='010 phase 4: the story of a video, or of a person\'s clips, use by use')
    ap.add_argument('--low', nargs='?', const='', metavar='SOURCE',
                    help='EK-018: the low-quality sources, with why; with a source (its name, title or link): mark it')
    ap.add_argument('--why', metavar='WORDS', help='with --low SOURCE: why ("filmed in a cinema")')
    ap.add_argument('--tree', action='store_true', help='EK-023: sort what is new by type, franchise and title, and show the tree')
    ap.add_argument('--fresh', nargs='?', const='', metavar='TITLE',
                    help='EK-024: when a title was last checked for newer official videos, and what is new (asks now)')
    ap.add_argument('--clearer', action='store_true',
                    help='EK-024: the moments of unofficial or low-quality videos that an official video of the library shows too')
    ap.add_argument('--not-same', dest='not_same', metavar='SOURCE', help='its clearer copy is not the same: it counts again')
    ap.add_argument('--who', nargs=2, metavar=('SOURCE', 'NAMES'),
                    help='who is in a link of yours: "Hanuman (Dara Singh) in Ramayan (1987)", or none')
    ap.add_argument('--file', metavar='VIDEO', help='with --who: the video of that link, when the library does not have it')
    ap.add_argument('--undo', action='store_true', help='with --tree, --sort-titles or --clearer: take it off again')
    ap.add_argument('--again', action='store_true', help='with --tree: ask TMDB and Wikidata about every title again')
    ap.add_argument('--put', nargs=2, metavar=('SOURCE', 'WHERE'),
                    help='a source or a title put under a title, franchise or type by hand')
    ap.add_argument('--sort-titles', dest='sort_titles', action='store_true',
                    help='EK-031: the clips code could not sort, in packets for the helpers that read their titles')
    ap.add_argument('--take', action='store_true', help='with --sort-titles: check the helpers\' answers and use them')
    ap.add_argument('--from', dest='from_', metavar='FOLDER', help='with --sort-titles --take: the answers in another folder')
    ap.add_argument('--memes', nargs='?', const='', metavar='FEELING', help='EK-041: the memes, sounds and music, by feeling')
    ap.add_argument('--find', metavar='WORDS', help='with --memes: the ones with these words')
    ap.add_argument('--used', metavar='PROJECT', help='with --memes: what this video used')
    ap.add_argument('--open', action='store_true', help='with --memes: a page to look at them and hear them')
    ap.add_argument('--not-low', dest='not_low', metavar='SOURCE', help='never call this source low quality')
    a = ap.parse_args()
    if a.memes is not None or a.used or a.find:
        from . import funlib
        if a.remove:
            from . import funfill
            funfill.remove(a.yes)
            return
        if a.open:
            import webbrowser
            f = funlib.page()
            webbrowser.open(f.as_uri())
            print(f'-> {f}')
            return
        print('\n'.join(funlib.report(a.memes or None, a.find, a.used)))
        return
    if a.fresh is not None:
        from . import fresh
        fresh.report(a.fresh or None, dry=a.dry)
        return
    if a.clearer or a.not_same:
        from . import lowquality, sameshot
        if a.clearer:
            sameshot.command(a.dry, a.undo)
            return
        with connect() as con:
            aid, problem = lowquality.source_id(con, a.not_same)
        print(problem or f'-> {aid}: {sameshot.undo(aid)} moment(s) count again as they did, whatever was found clearer')
        return
    if a.who:
        from . import linknames
        linknames.by_hand(*a.who, file=a.file)
        return
    if a.sort_titles:
        from . import sorttitles
        if code := sorttitles.command(a):
            sys.exit(code)
        return
    if a.tree or a.put:
        from . import librarytree
        if a.put:
            librarytree.put(*a.put)
        elif a.undo:
            librarytree.undo()
        else:
            librarytree.sort(dry=a.dry, again=a.again)
            from . import funlib
            print('\n'.join(funlib.tree_lines()))
        return
    if a.low is not None or a.not_low:
        from . import lowquality
        if a.not_low:
            lowquality.mark(a.not_low, low=False)
        elif a.low:
            lowquality.mark(a.low, a.why)
        else:
            print(lowquality.listing())
        return
    if a.history:
        from . import usestory
        print(usestory.history(a.history))
        return
    if a.searches:
        from . import queries
        print(queries.report(a.person))
        return
    if a.check or a.space or a.clean or a.keep or a.unkeep:
        from . import library_files
        library_files.main(sys.argv[1:])
        return
    if a.move and a.dry:
        n, problems, files = dry_run()
        print('-> the move, tried on a copy in memory (nothing written):')
        print('   the files: ' + ', '.join(f'{v} {k}' for k, v in files.items()))
        print('   brought in: ' + ', '.join(f'{v} {k}' for k, v in n.items()))
        print('   ' + ('everything compared: the same' if not problems else
                       f'{len(problems)} difference(s): ' + '; '.join(problems[:10])))
        return
    if a.move:
        from . import assets
        lib = assets.library()
        if not (lib / 'index.json').exists():
            print(f'-> no index.json in {lib}: nothing to bring in')
            return
        path = db_path()
        _guard(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        con = _open(path)                              # (not connect(): it would bring it in by itself first)
        try:
            n = _bring_in(con, lib, quiet=True, force=True)
        finally:
            con.close()
        print('-> brought in from index.json and the maps (merged: nothing in the database was deleted): '
              + ', '.join(f'{v} {k}' for k, v in n.items()))
        return
    if a.to_json:
        recs, maps = to_json()
        from . import assets
        print(f'-> {assets.library() / "index.json"}: {recs} records, and {maps} map.json files, from the database')
        return
    report()


if __name__ == '__main__':
    main()
