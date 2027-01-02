"""EK-041 The memes, sounds and music in the B-roll library: one row for each thing (what it is, the words said in it, the moments it fits, where
it is from), and which video used what, so two videos in a row don't get the same joke.

    python run.py library --memes [feeling]          everything, by feeling, with where each thing is from ("sad", "chase", ...)
    python run.py library --memes --find "<words>"   the ones with these words, this feeling or this moment
    python run.py library --memes --used <project>   what that video used
    python run.py library --memes --open             a page to look at them and hear them
    python run.py library --memes --remove           the fetched files away, after his yes (EK-049, funfill.py); a gaming video brings them back
    python run.py fun --undo-move                    back to the old list (shelf.json), as before EK-041

Two tables of library.db: fun_things and fun_uses. They were one JSON file (fun/shelf.json); it is brought in once, and stays beside it as
shelf-before-041.json. fun.py asks here for its shelf; what a thing is (a row) is the same as before. The files stay where they are (finished
videos point at them); new ones go to fun/<kind>/<feeling>/.

The order things are offered in: his own folder first; what his last three videos used comes later (EK-055: a version whose folder was deleted is no video;
`fun --forget-version <project>` says the same of one that is still there); what is going out of fashion ("fading")
comes last, and is never deleted. A thing he took out of two videos comes later too.
"""
import contextlib
import datetime
import functools
import json
import os
import re
import sqlite3
from pathlib import Path

from . import funmusic, lookfirst
from .common import CACHE, OUTPUT, fmt_ts, load_json, save_json

LAST_VIDEOS = 3               # what these used is offered later
TAKEN_OUT = 2                 # he took it out this often: later as well
KNOWN = 40                     # how well known a thing is when nothing says so (0 to 100: funfetch.known)
KINDS = {'full': 'fills the picture', 'clip': 'over the game', 'sticker': 'sticker', 'sound': 'sound', 'music': 'music'}
MOODS = ('sad', 'funny', 'chase', 'waiting', 'sneaking', 'win', 'love', 'suspense', 'cold')       # the feelings of a piece of music
TABLES = ('''CREATE TABLE IF NOT EXISTS fun_things (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, feeling TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '',        -- '' | fading (out of fashion: offered last) | gone (never offered again)
    source TEXT, added TEXT,
    seen TEXT,                             -- the last day a list of what is popular had it
    row TEXT NOT NULL)''',                 # everything else, as fun.py reads it (JSON)
          '''CREATE TABLE IF NOT EXISTS fun_uses (
    thing TEXT NOT NULL, project TEXT NOT NULL, use TEXT NOT NULL,     -- U3, his id in that video's polish.json
    t REAL, why TEXT, state TEXT NOT NULL DEFAULT 'in',                -- in | out (he took it out) | gone (a version that was thrown away)
    day TEXT NOT NULL, PRIMARY KEY (thing, project, use))''')


# ---------------------------------------------------------------- where it lives

def _home():
    from . import fun
    return fun.home()


def is_main():
    return _home() == CACHE / 'fun'


def in_json():
    """True after `fun --undo-move`: the old file is used again."""
    return (load_json(_home() / 'shelf.json', {}) or {}).get('use') == 'json'


@contextlib.contextmanager
def _db(write=False):
    """library.db; a shelf in another folder (the tests') keeps a small database of its own beside it."""
    from . import library
    if is_main():
        if os.environ.get('EDITKARO_LIBRARY') == 'off':
            raise library.NotInTests('a test opened your own shelf of memes: point fun.home at a folder of the test')
        with library.connect(write=True) as con:
            _tables(con)
            yield con
        return
    _home().mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(_home() / 'fun.db'), timeout=30, isolation_level=None)
    try:
        with library._txn(con):
            _tables(con)
            yield con
    finally:
        con.close()


def _tables(con):
    new = not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'fun_things'").fetchone()
    if new:
        for ddl in TABLES:
            con.execute(ddl)
        _bring_in(con)


def _bring_in(con):
    """The old shelf.json, once: every row, and which of the finished videos used what."""
    old = _home() / 'shelf.json'
    doc = load_json(old, {}) or {}
    for r in doc.get('rows') or []:
        _put(con, r)
    if doc.get('rows'):
        copy = old.with_name('shelf-before-041.json')
        if not copy.exists():
            save_json(copy, {k: v for k, v in doc.items() if k != 'use'})
        old.unlink(missing_ok=True)
    if is_main():
        for f in OUTPUT.glob('*/polish.json'):
            day = datetime.datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec='seconds')
            if (f.parent / 'timeline.json').exists():
                _uses(con, f.parent.name, [x for x in (load_json(f, {}) or {}).get('fun') or [] if isinstance(x, dict)], day)


def _put(con, r):
    state = 'gone' if r.get('gone') or r.get('out') is True else str(r.get('state') or '')
    con.execute('INSERT INTO fun_things (id, kind, feeling, state, source, added, seen, row) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET '
                'kind = excluded.kind, feeling = excluded.feeling, state = excluded.state, source = excluded.source, added = excluded.added, '
                'seen = COALESCE(excluded.seen, seen), row = excluded.row',
                (r['id'], r['kind'], r['feeling'], state, r.get('source'), r.get('added'), r.get('seen'), json.dumps(r, ensure_ascii=False)))


def _row(rec):
    r = json.loads(rec[0])
    r.pop('state', None)
    if rec[1] == 'gone':
        r['gone'] = True
    elif rec[1]:
        r['state'] = rec[1]
    if rec[2]:
        r['seen'] = rec[2]
    return r


# ---------------------------------------------------------------- the things

_HELD = None


@contextlib.contextmanager
def once():
    """While a plan is checked the library is read once (31 Dec 2026: `polish --check` read all of it up to 240 times). Nothing writes it
    meanwhile; after it, everything is read afresh."""
    global _HELD
    if _HELD is not None:                                   # (a check inside a check: the same reading)
        yield
        return
    _HELD = {}
    try:
        yield
    finally:
        _HELD = None


def _held(f):
    @functools.wraps(f)
    def asked(*a, **k):
        if _HELD is None:
            return f(*a, **k)
        key = (f.__name__, a, tuple(sorted(k.items())))
        if key not in _HELD:
            _HELD[key] = f(*a, **k)
        got = _HELD[key]
        return dict(got) if isinstance(got, dict) else [dict(x) for x in got]      # (a caller may write into its own)
    return asked


@_held
def rows():
    """[row] of everything collected, the ones taken off too ('gone')."""
    from .library import NotInTests
    if in_json():
        return (load_json(_home() / 'shelf.json', {}) or {}).get('rows') or []
    if not is_main() and not (_home() / 'fun.db').exists() and not (_home() / 'shelf.json').exists():
        return []
    try:
        with _db() as con:
            return [_row(x) for x in con.execute('SELECT row, state, seen FROM fun_things ORDER BY feeling, id')]
    except NotInTests:
        return []


def put(row):
    """Writes one row (its id is its key)."""
    if in_json():
        doc = load_json(_home() / 'shelf.json', {}) or {}
        rows_ = [r for r in doc.get('rows') or [] if r['id'] != row['id']] + [row]
        save_json(_home() / 'shelf.json', {**doc, 'rows': sorted(rows_, key=lambda r: (r['feeling'], r['id']))})
        return row
    with _db(write=True) as con:
        _put(con, row)
    return row


def mark(ids, state=None, seen=None):
    """A new state ('' | fading | gone) or the day it was last seen popular, for these. -> how many changed."""
    if in_json() or not ids:
        return 0
    n = 0
    with _db(write=True) as con:
        for i in ids:
            if state is not None:
                n += con.execute('UPDATE fun_things SET state = ? WHERE id = ? AND state != ?', (state, i, state)).rowcount
            if seen:
                n += con.execute("UPDATE fun_things SET seen = ? WHERE id = ? AND COALESCE(seen, '') != ?", (seen, i, seen)).rowcount
    return n


def folder_for(kind, feeling):
    """Where a new file goes: fun/<kind>/<feeling>/."""
    d = _home() / {'full': 'clips', 'clip': 'clips', 'sticker': 'stickers', 'sound': 'sounds', 'music': 'music'}.get(kind, 'other') / feeling
    d.mkdir(parents=True, exist_ok=True)
    return d


def undo_move():
    """`fun --undo-move`: the list as a file again, with everything in it now; the tables stay, unused."""
    if in_json():
        return None
    got = rows()
    save_json(_home() / 'shelf.json', {'v': 1, 'use': 'json', 'rows': got})
    return len(got)


def redo_move():
    """`fun --move`: the tables again, with what the file has now."""
    doc = load_json(_home() / 'shelf.json', {}) or {}
    if doc.get('use') != 'json':
        return None
    (_home() / 'shelf.json').unlink()
    with _db(write=True) as con:
        for r in doc.get('rows') or []:
            _put(con, r)
    return len(doc.get('rows') or [])


# ---------------------------------------------------------------- which video used what

def _uses(con, project, items, day, times=None):
    con.execute("DELETE FROM fun_uses WHERE project = ? AND state = 'in'", (project,))
    for k, x in enumerate(items, 1):
        if x.get('item'):
            use = str(x.get('id') or f'U{k}')
            con.execute("INSERT INTO fun_uses (thing, project, use, t, why, state, day) VALUES (?, ?, ?, ?, ?, 'in', ?) ON CONFLICT(thing, project, use) DO UPDATE SET "
                        "t = excluded.t, why = excluded.why, state = 'in', day = excluded.day", (x['item'], project, use, (times or {}).get(use), x.get('why'), day))


def used(project, items, times=None):
    """What a video uses now (`polish --build`): [{'id', 'item', 'why'}], times {id: seconds}. What he took out stays written down."""
    if in_json():
        return
    try:
        with _db(write=True) as con:
            _uses(con, project, items, datetime.datetime.now().isoformat(timespec='seconds'), times)
    except Exception:                                        # (a memory that can't be written never stops an edit)
        pass


def taken_out(project, items):
    """He took these out of a video."""
    if in_json():
        return
    day = datetime.datetime.now().isoformat(timespec='seconds')
    try:
        with _db(write=True) as con:
            for x in items:
                if x.get('item'):
                    con.execute("INSERT INTO fun_uses (thing, project, use, why, state, day) VALUES (?, ?, ?, ?, 'out', ?) ON CONFLICT(thing, project, use) DO UPDATE SET "
                                "state = 'out', day = excluded.day", (x['item'], project, str(x.get('id') or ''), x.get('why'), day))
    except Exception:
        pass


@_held
def uses(project=None):
    """[{'thing', 'project', 'use', 't', 'why', 'state', 'day'}], the newest first."""
    from .library import NotInTests
    if in_json() or (not is_main() and not (_home() / 'fun.db').exists()):
        return []
    try:
        with _db() as con:
            cur = con.execute('SELECT * FROM fun_uses' + (' WHERE project = ?' if project else '') + ' ORDER BY day DESC, t', (project,) if project else ())
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
    except NotInTests:
        return []


def thrown_away(projects):
    """Of these projects the versions nobody ever saw (EK-055): their folder is gone, and no finished video of them is kept in "finished-videos" beside the
    output folder. (`cleanup --all` keeps a finished project's folder.) No folder of any of them there: another output folder, or its drive is away: none."""
    projects = {str(p) for p in projects}
    gone = {p for p in projects if not (OUTPUT / p).is_dir()}
    if not gone or gone == projects:
        return set()
    kept, home = '', OUTPUT.resolve().parent / 'finished-videos'
    for x in home.rglob('*') if home.is_dir() else ():
        kept += f'\n{x.name}'
        if x.suffix.lower() == '.json' and x.stat().st_size < 2_000_000:
            kept += '\n' + x.read_text(encoding='utf-8', errors='replace')
    return {p for p in gone if not re.search(rf'(?<![\w-]){re.escape(p)}(?!\w|-(?!upload|final))', kept)}


@_held
def counted():
    """`uses` without the versions that were thrown away: what somebody may have seen in a video of his."""
    every = uses()
    gone = thrown_away({u['project'] for u in every if u['state'] == 'in'})
    return [u for u in every if u['state'] != 'gone' and not (u['state'] == 'in' and u['project'] in gone)]


def forget_version(project):
    """`fun --forget-version <project>`: what this version used counts for no later video, whatever lies in its folder. The rows stay, what he took out of it
    stays, and built again it counts again. -> how many rows"""
    if in_json():
        return 0
    with _db(write=True) as con:
        return con.execute("UPDATE fun_uses SET state = 'gone' WHERE project = ? AND state = 'in'", (project,)).rowcount


@_held
def lately(project=None, n=LAST_VIDEOS, versions=True):
    """{thing: the video that used it} in his last n videos, this one aside. EK-045: for music two versions of one video are one video (his
    last three "videos" were three versions of the same one). EK-054: versions=False: for everything. EK-055: a version that was thrown away is no video."""
    got, seen, every = {}, {}, counted()
    music = {r['id'] for r in rows() if r['kind'] == 'music'} if every and funmusic.on() else set()

    def near(name, own, which):
        names = seen.setdefault(which, [])
        if name == own or name not in names and len(names) == n:
            return False
        if name not in names:
            names.append(name)
        return True
    for u in every:
        if u['state'] == 'in':
            video = near(funmusic.video_of(u['project']), funmusic.video_of(project), 'videos') if music or not versions else None
            as_before = near(u['project'], project, 'projects') if versions else video
            video = as_before if video is None else video
            if video if u['thing'] in music else as_before:
                got.setdefault(u['thing'], u['project'])
    return got


def in_order(rows_, project=None):
    """The rows as they are offered: his own first, new to his last videos before used ones; the ones with another site's sign on
    them, the ones with a poor picture ("weak") or a better copy (EK-054: "instead") and the ones going out of fashion last."""
    late, out, every = lately(project), {}, uses()
    for u in every:
        if u['state'] == 'out':
            out[u['thing']] = out.get(u['thing'], 0) + 1

    def key(r):
        return (r.get('state') == 'fading', bool(r.get('instead')), 'sign' in (r.get('tags') or []) or bool(r.get('weak')), r['id'] in late or out.get(r['id'], 0) >= TAKEN_OUT, not r.get('mine'), -int(r['popular'] if r.get('popular') is not None else KNOWN), r['id'])
    got = sorted(rows_, key=key)
    music = [r for r in got if r['kind'] == 'music']
    if not music or not funmusic.on():
        return got
    music = iter(funmusic.order(music, counted(), late, {i for i, n in out.items() if n >= TAKEN_OUT}, project))      # EK-045: the least used first, not two of one maker in a row
    return [next(music) if r['kind'] == 'music' else r for r in got]


# ---------------------------------------------------------------- library --memes

def count(rows_):
    """'312 clips and stickers, 160 sounds, 42 pieces of music'."""
    n = {k: sum(r['kind'] == k for r in rows_) for k in KINDS}
    return f"{n['full'] + n['clip'] + n['sticker']} clips and stickers, {n['sound']} sounds, {n['music']} pieces of music"


def report(feeling=None, find=None, project=None):
    """The lines of `library --memes`."""
    from . import fun
    every = fun.shelf()
    if project:
        by, L = {r['id']: r for r in fun.shelf(everything=True)}, []
        got = uses(project)
        L.append(f'{project} used {sum(u["state"] == "in" for u in got)} of the memes, sounds and music:' if got else f'nothing written down for {project}')
        for u in got:
            r = by.get(u['thing'], {})
            L.append(f"   {fmt_ts(u['t']) if u['t'] is not None else '':<8}{u['use']:<5}{u['thing']}: {r.get('what', '')}" + {'out': ' (you took it out)', 'gone': ' (a version that was thrown away: it counts for nothing)'}.get(u['state'], ''))
        return L
    got = every
    if find:
        got = fun.find(find, every)
    if feeling:
        got = [r for r in got if r['feeling'] == feeling.lower() or feeling.lower() in (r.get('moments') or [])]
    late = lately()
    fading = sum(r.get('state') == 'fading' for r in got)
    L = ['MEMES, SOUNDS AND MUSIC: ' + count(got) + (f'; {fading} going out of fashion' if fading else '')]
    if not (find or feeling):
        for f in sorted({r['feeling'] for r in got}):
            these = [r for r in got if r['feeling'] == f]
            some = ', '.join(r['id'] for r in in_order(these)[:6])
            L.append(f'   {f:<10}{count(these)}: {some}' + (' ...' if len(these) > 6 else ''))
        L.append('one feeling: python run.py library --memes sad; words: --memes --find "bhaag"; to look and listen: --memes --open')
        return L
    for r in in_order(got):
        more = [f"used in {late[r['id']]}" if r['id'] in late else '', 'going out of fashion' if r.get('state') == 'fading' else '', *lookfirst.marks_of(r),
                f"fits: {', '.join(r['moments'])}" if r.get('moments') else '', f"from: {r.get('source')}"]
        L.append('   ' + fun.line_of(r) + (f" \"{r['words']}\"" if r.get('words') else ''))
        L.append('        ' + '; '.join(x for x in more if x))
    return L


def tree_lines():
    """The branch `library --tree` shows under the films and games."""
    from . import fun
    got = fun.shelf()
    if not got:
        return []
    L = ['', f'MEMES, SOUNDS AND MUSIC ({count(got)})']
    for f in sorted({r['feeling'] for r in got}):
        L.append(f"   {f}: {count([r for r in got if r['feeling'] == f])}")
    return L + ['   (python run.py library --memes)']


def page(out=None):
    """A page to look at everything and hear it (it plays from this computer, nothing is online). -> its path"""
    import html
    from . import fun
    out = Path(out or OUTPUT / 'library-fun' / 'shelf.html')
    got, late = fun.shelf(), lately()
    e = html.escape

    def card(r):
        url = Path(r['path']).resolve().as_uri()
        at = f"#t={r['in']},{r['out']}" if isinstance(r.get('in'), (int, float)) and isinstance(r.get('out'), (int, float)) else ''
        if r['kind'] in ('sound', 'music'):
            show = f'<audio controls preload="none" src="{e(url)}{at}"></audio>'
        elif Path(r['path']).suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.gif'):
            show = f'<img loading="lazy" src="{e(url)}" alt="">'
        else:
            show = f'<video controls preload="none" src="{e(url)}{at}"></video>'
        bits = [KINDS[r['kind']], f"{r['s']:g} s" if r.get('s') else '', f"used in {late[r['id']]}" if r['id'] in late else '', 'going out of fashion' if r.get('state') == 'fading' else '',
                *lookfirst.marks_of(r)]
        return (f'<article data-k="{r["kind"]}" data-t="{e(" ".join([r["id"], r["name"], r["what"], r.get("words") or "", *(r.get("moments") or [])]).lower())}">{show}'
                f'<b>{e(r["name"])}</b><p>{e(r.get("words") or r["what"])}</p><small>{e(", ".join(b for b in bits if b))}</small><small>{e(r["id"])}</small></article>')
    body = ''.join(f'<section><h2>{e(f)} <i>{len(these)}</i></h2><div>{"".join(card(r) for r in in_order(these))}</div></section>'
                   for f in sorted({r['feeling'] for r in got}) for these in [[r for r in got if r['feeling'] == f]])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f'''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Memes, sounds and music</title>
<style>body{{margin:0;padding:24px;background:#15171c;color:#eceef2;font:15px/1.45 "Segoe UI",sans-serif}}h1{{margin:0 0 4px}}h2{{margin:32px 0 12px;text-transform:capitalize}}h2 i{{color:#8b93a3;font-style:normal;font-size:.7em}}
nav{{position:sticky;top:0;background:#15171c;padding:12px 0;display:flex;gap:8px;flex-wrap:wrap;z-index:2}}input,button{{background:#232730;color:inherit;border:1px solid #39404d;border-radius:6px;padding:8px 12px;font:inherit}}button[aria-pressed=true]{{background:#e8b84a;color:#15171c}}
section>div{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}}article{{background:#1e222a;border-radius:8px;padding:10px;display:flex;flex-direction:column;gap:4px;min-width:0}}
video,img{{width:100%;aspect-ratio:16/9;object-fit:contain;background:#0d0f13;border-radius:4px}}audio{{width:100%}}p{{margin:0}}small{{color:#9aa3b3;overflow-wrap:anywhere}}[hidden]{{display:none!important}}</style>
<h1>Memes, sounds and music</h1><div>{e(count(got))}. To take one out for good, tell Claude its last line ("take this one off the shelf").</div>
<nav><input id="q" type="search" placeholder="Search words or a moment" aria-label="Search"><button data-k="" aria-pressed="true">All</button><button data-k="full clip sticker">Clips</button><button data-k="sound">Sounds</button><button data-k="music">Music</button></nav>
{body}<script>
let k='';const q=document.getElementById('q'),bs=[...document.querySelectorAll('nav button')];
function go(){{const w=q.value.toLowerCase().trim();for(const s of document.querySelectorAll('section')){{let n=0;for(const a of s.querySelectorAll('article')){{const on=(!k||k.split(' ').includes(a.dataset.k))&&a.dataset.t.includes(w);a.hidden=!on;n+=on}}s.hidden=!n}}}}
q.oninput=go;for(const b of bs)b.onclick=()=>{{k=b.dataset.k;bs.forEach(x=>x.setAttribute('aria-pressed',x===b));go()}};
document.addEventListener('play',e=>{{for(const m of document.querySelectorAll('audio,video'))if(m!==e.target)m.pause()}},true);
</script></html>''', encoding='utf-8')
    return out
