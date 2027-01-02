"""EK-054: a shelf of film lines for every kind of moment, and the one line that suits this scene.

    python run.py fun --shelf                          the kinds of moments, and how many lines stand on each
    python run.py fun --shelf "can't wait"             one shelf: every line, what it says, whom it talks about, his picks first
    python run.py fun --shelf --sort                   the clips nobody sorted yet, as packets for the helpers (editkaro-line-sorter); again: their answers
    python run.py fun --shelf --fill [kind]            what the shelves still miss is fetched, heard, and looked at once (beside the edit, by itself)
    python run.py fun <project> --shelves              the scenes of this video for two fresh choosers (editkaro-line-chooser); again: what they chose
    python run.py fun <project> --pick S3 "<film>, <the line>"      a line he names: looked for by its words, put on its shelf as his
    python run.py fun <project> --scene S3 first|no|never <id>      what he said about a clip for that scene

In a film review the words narrow the search by themselves (the character, his films). A funny moment has no such step, so this is it: the KIND of moment
(data/fun_kinds.json: staring, can't wait, hopes crushed ...). Every kind is a shelf of the gaming library. Searching, hearing and looking happen for a shelf, in
the background; while a video is edited nothing is searched.

Two questions, never one (his words, 1 January 2027: "all of them are good for that kind of scenario, but this specific scenario, the first one will suit better"):
which lines suit this kind of moment (the shelf), and which of them suits this scene (the choice). A "no" of his is about the scene and never throws a line off
its shelf; "never" does. One scene can carry two jokes, each at its own second and about somebody else: one about who
comes in, one about the faces of those who look. So a chooser names the second, whom the joke is about, and then the line.

Two choosers, the lines in another order for each. Both the same: taken. Not the same, or one of them says "none": the scene is OPEN: the better one stands there,
and he is asked on the watch page (or with the storyboard), when he likes: nothing waits for him.
The shelves are looked after by themselves when no video is edited (funcare.py: python run.py fun --shelf --care; "shelf_care": false = nothing of it, here neither).
Off: settings "film_shelves": false (or in project.json) = the editor chooses from the library alone, as before; "ask_film_lines": false = he is never asked.
"""
import datetime
import json
import random
import re
import shutil
import subprocess
import time
from pathlib import Path

from . import funlib, funmusic, funsame, modes
from .common import OUTPUT, ROOT, die, for_new, load_json, project_dir, save_json, settings

KINDS_FILE, LINES_FILE = ROOT / 'data' / 'fun_kinds.json', ROOT / 'data' / 'fun_lines.json'
ABOUT = {'us': 'the player and his friends: what they feel, how they look', 'them': 'the one they look at or talk to', 'it': 'the thing, or what just happened'}
SAID = ('first', 'yes', 'no', 'never')
CLIPS = ('full', 'clip', 'sticker')
PACKET = 150                    # clips a sorter reads in one go
LONGEST_S = 14.0                # a longer clip of a catalogue is no line
PACE_S = 2.5                    # between two files of the same page
OFFERED = 14                    # lines of one shelf a chooser reads
SHOTS = (-1.6, 0.0, 1.6, 3.6)   # the four pictures of a scene, in seconds from its moment
TILE, FACE_H, HEAD, ROWS = (384, 216), 150, 22, 4      # four pictures of a scene side by side, his webcam large under each
LETTERS = 'AB'                  # the two choosers
OFTEN, OFTEN_DAYS = 3, 120      # a line that stood in so many of his videos in so many days steps back on its shelf
TABLE = '''CREATE TABLE IF NOT EXISTS fun_said (
    thing TEXT NOT NULL, kind TEXT NOT NULL, project TEXT NOT NULL, scene TEXT NOT NULL,      -- S3: a scene of that video
    what TEXT, answer TEXT NOT NULL, day TEXT NOT NULL, PRIMARY KEY (thing, project, scene))'''


def _home():
    from . import fun
    return fun.home()


# ---------------------------------------------------------------- the kinds, and what stands on each

def kinds():
    return load_json(KINDS_FILE)['kinds']


def by_kind():
    return {k['id']: k for k in kinds()}


def kind_of(text):
    """The kind he means: its id, its name, or words out of it. None: no such one."""
    want, every = ' '.join(re.findall(r'\w+', str(text).lower().replace("'", ''))), kinds()
    for k in every:
        if want in (k['id'], ' '.join(re.findall(r'\w+', k['name'].lower().replace("'", '')))):
            return k['id']
    ws = set(want.split())
    best = max(every, key=lambda k: len(ws & set(re.findall(r'\w+', f"{k['id']} {k['name']} {k['means']}".lower().replace("'", '')))))
    return best['id'] if ws & set(re.findall(r'\w+', f"{best['id']} {best['name']} {best['means']}".lower().replace("'", ''))) else None


def on(pdir):
    """Are film lines chosen from the shelves in this video? Only one made to entertain, begun since the shelves are there."""
    from . import fun
    return fun.on(pdir) is True and fun.entertaining(pdir) and modes.value(pdir, 'film_shelves', settings()) is not False and for_new(pdir, 'film_shelves', settings())


def asks(pdir):
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    return p.get('ask_film_lines', settings().get('ask_film_lines', True)) is not False


def cared():
    """EK-054, second part: does the same line come only once, and do lines step back? settings "shelf_care": false = as before."""
    return settings().get('shelf_care', True) is not False


def said(kind=None, project=None):
    """[{'thing', 'kind', 'project', 'scene', 'what', 'answer', 'day'}]: what he said about a clip for a scene, the newest first."""
    with funlib._db() as con:
        con.execute(TABLE)
        rows = con.execute('SELECT thing, kind, project, scene, what, answer, day FROM fun_said ORDER BY day DESC, rowid DESC').fetchall()
    out = [dict(zip(('thing', 'kind', 'project', 'scene', 'what', 'answer', 'day'), r)) for r in rows]
    return [r for r in out if (kind is None or r['kind'] == kind) and (project is None or r['project'] == project)]


def say(thing, kind, answer, project='', scene='', what=''):
    """One word of his about one clip at one scene. "never" takes it off every shelf; "no" is only about this scene."""
    if answer not in SAID:
        die(f"one of {', '.join(SAID)}")
    with funlib._db(write=True) as con:
        con.execute(TABLE)
        con.execute('INSERT OR REPLACE INTO fun_said (thing, kind, project, scene, what, answer, day) VALUES (?, ?, ?, ?, ?, ?, ?)',
                    (thing, kind, project, scene, ' '.join(str(what).split())[:300], answer, datetime.datetime.now().isoformat(timespec='seconds')))
    if answer == 'never':
        funlib.mark([thing], state='gone')


def instead():
    """{a clip: the better copy of the same line that is offered in its place} (funcare.py writes it into the row; a copy whose file is lost counts for nothing)."""
    if not cared():
        return {}
    rows = {r['id']: r for r in funlib.rows()}
    out = {i: r['instead'] for i, r in rows.items() if r.get('instead') in rows and (rows[r['instead']].get('gone') or Path(rows[r['instead']]['path']).exists())}
    for i in out:                                            # (a better one of a better one)
        seen = {i}
        while out[i] in out and out[i] not in seen:
            seen.add(out[i])
            out[i] = out[out[i]]
    return {i: n for i, n in out.items() if n != i}


def often(project=None):
    """The clips that stood in OFTEN of his videos in the last months (this one aside; versions of one video are one)."""
    since, videos, new = (datetime.date.today() - datetime.timedelta(days=OFTEN_DAYS)).isoformat(), {}, instead()
    for u in funlib.counted():                            # (EK-055: a version that was thrown away is no video)
        if u['state'] == 'in' and str(u['day']) >= since and funmusic.video_of(u['project']) != funmusic.video_of(project):
            videos.setdefault(new.get(u['thing'], u['thing']), set()).add(funmusic.video_of(u['project']))
    return {i for i, v in videos.items() if len(v) >= OFTEN}


def usable(pdir=None):
    """The library's clips that may stand in this video."""
    from . import fun, funtone
    better = instead()
    rows = [r for r in fun.shelf() if r['kind'] in CLIPS and r.get('checked', True) and r.get('kinds') and r['id'] not in better]
    return funtone.shelf_for(pdir, rows) if pdir is not None else rows


def shelf(kind, pdir=None, rows=None):
    """The lines of one kind, the best first: new to his last videos and not in many of them, his first choices, what he liked, then the rest."""
    rows = [r for r in (usable(pdir) if rows is None else rows) if kind in r['kinds']]
    liked, project, new = {}, Path(pdir).name if pdir is not None else None, instead()
    for s in said(kind):
        if s['answer'] in ('first', 'yes'):
            i = new.get(s['thing'], s['thing'])
            liked[i] = max(liked.get(i, 0), 2 if s['answer'] == 'first' else 1)
    late, order = {new.get(i, i) for i in funlib.lately(project, versions=not cared())}, {r['id']: k for k, r in enumerate(funlib.in_order(rows, project))}
    back = often(project) if cared() else ()
    return sorted(rows, key=lambda r: (r['id'] in late, r['id'] in back, -liked.get(r['id'], 0), not r.get('his'), bool(r.get('weak')), r['kinds'].index(kind), order[r['id']]))


def once_each(shelves, most=OFFERED):
    """{kind: its lines}, so many of each; the same line out of two uploads stands there once, as the better one, on every shelf (two copies would split the choosers' votes)."""
    out, seen = {}, []
    for k, got in shelves.items():
        out[k] = []
        for r in got:
            r = (funsame.of(r['words'], seen, but=(r['id'],)) if r.get('words') and r not in seen else None) or r
            if r not in seen:
                seen.append(r)
            if r not in out[k]:
                out[k].append(r)
            if len(out[k]) == most:
                break
    return out


# ---------------------------------------------------------------- sorting: which clip stands on which shelf

def lines():
    """The lines that are looked for: EditKaro's own list, and what was sorted out of the pages he has (and the ones he named), kept beside the library."""
    from . import funstart as fs
    own = (load_json(_home() / 'lines.json', {}) or {}).get('things') or []
    have = {t['id'] for t in own}
    return [{**t, 'seen_first': True} for t in own + [t for t in fs.load(LINES_FILE) if t['id'] not in have]]


def keep_lines(new):
    """New lines into lines.json (the same id: the new one counts). -> how many"""
    f = _home() / 'lines.json'
    old = (load_json(f, {}) or {}).get('things') or []
    ids = {t['id'] for t in new}
    f.parent.mkdir(parents=True, exist_ok=True)
    save_json(f, {'things': [t for t in old if t['id'] not in ids] + list(new)})
    return len(new)


def unsorted(read=None):
    """What no sorter read yet: the library's clips, then the titles of the pages that publish clips (the title mostly is the line). [{'id', 'text', 'row' | 'hit'}]"""
    from . import funfetch, funfresh, funtone
    f = _home() / 'sorted.json'
    seen = set((load_json(f, {}) or {}).get('seen') or [])
    out = [{'id': r['id'], 'text': (f"\"{' '.join(str(r['words']).split())[:110]}\" · " if r.get('words') else '') + f"{r['name']}: {str(r['what'])[:120]}" + (' [double meaning]' if funtone.cheeky(r) else ''), 'row': r['id']}
           for r in funlib.rows() if r['kind'] in CLIPS and not r.get('gone') and not r.get('kinds') and r['id'] not in seen and Path(r['path']).exists()]
    src = funfetch.sources()
    have = {x['url'] for x in funfetch.state().values() if x.get('url')} | {t['url'] for t in lines() if t.get('url')}
    titles = {' '.join(sorted(re.findall(r'\w+', r['name'].lower()))) for r in funlib.rows()}
    if src.get('catalogues'):
        for x in funfresh.catalogue(src, read):
            key = ' '.join(sorted(re.findall(r'\w+', x['title'].lower())))
            if x['url'] in have or x['url'] in seen or key in titles or not 0.8 <= x['s'] <= LONGEST_S or len(x['title'].split()) < 2:
                continue
            titles.add(key)
            out.append({'id': x['url'], 'text': f"{x['title']} ({x['s']:.0f} s)", 'hit': {k: x[k] for k in ('url', 'title', 'page', 's', 'views')}})
    return out


def folder():
    return OUTPUT / 'line-sort'


def _told(f):
    return f.resolve().relative_to(ROOT).as_posix() if f.resolve().is_relative_to(ROOT) else f.resolve().as_posix()


def packet(some, write=None):
    """What one sorter reads: {'N1': {'text': ...}}."""
    return '\n'.join([f'SHORT CLIPS, {len(some)} of them. Which kinds of moments does each one suit?', *([f'WRITE: {write}'] if write else []), '',
                      'THE KINDS OF MOMENTS (id: what happens there):', *(f"  {k['id']}: {k['name']}: {k['means']}" for k in kinds()), '', 'WHOM A LINE CAN BE ABOUT:', *(f'  {a}: {b}' for a, b in ABOUT.items()), '',
                      'THE CLIPS:', *(f"  {i}  {x['text']}" for i, x in some.items())]) + '\n'


def sort(say_=print, read=None):
    """`--shelf --sort`: packets for the sorters, or their answers taken. -> how many clips were put on a shelf (None: packets were written)"""
    d, asked = folder(), load_json(folder() / 'asked.json', {}) or {}
    if asked:
        return take_sorted(asked, say_)
    todo = unsorted(read)
    if not todo:
        say_('-> nothing to sort: every clip was read once')
        return 0
    d.mkdir(parents=True, exist_ok=True)
    for old in [*d.glob('packet-*')]:
        old.unlink()
    packets, names = {}, []
    for k in range(0, len(todo), PACKET):
        n = f'{k // PACKET + 1:02d}'
        some = {f'N{i}': x for i, x in enumerate(todo[k:k + PACKET], k + 1)}
        packets[n] = some
        (d / f'packet-{n}.txt').write_text(packet(some, _told(d / f'packet-{n}.json')), encoding='utf-8')
        names.append(_told(d / f'packet-{n}.txt'))
    save_json(d / 'asked.json', packets)
    say_(f'-> {len(todo)} clips nobody sorted yet, in {len(packets)} packet(s). Start one fresh editkaro-line-sorter helper for each, all at once: ' + '; '.join(f'"Input: {n}"' for n in names) + '. Then this command again')
    return None


def read_sorted(doc, asked):
    """One packet's answer, checked. -> ({N1: {...}}, [what is wrong])"""
    got, ids = doc.get('clips') if isinstance(doc, dict) else None, by_kind()
    if not isinstance(got, dict):
        return {}, ['the file needs {"clips": {"N1": {"kinds": ["staring"], "about": "us", "says": "..."}, ...}}']
    out, bad = {}, []
    for i, x in got.items():
        if i not in asked:
            bad.append(f'{i} is not in the packet')
        elif not isinstance(x, dict) or not isinstance(x.get('kinds'), list) or not 1 <= len(x['kinds']) <= 4 or any(k not in ids for k in x['kinds']):
            bad.append(f'{i}: "kinds" is a list of one to four of the kinds (leave the clip out when it suits none)')
        elif x.get('about') not in ABOUT:
            bad.append(f"{i}: \"about\" is one of {', '.join(ABOUT)}")
        elif len(str(x.get('says') or '').split()) < 2:
            bad.append(f'{i}: "says" is missing: what the line says, in plain English')
        else:
            out[i] = {'kinds': list(dict.fromkeys(x['kinds'])), 'about': x['about'], 'says': ' '.join(str(x['says']).split())[:160], 'words': ' '.join(str(x.get('words') or '').split())[:160], 'adult': x.get('adult') is True}
    return out, bad


def line_from(h, x):
    """A search result and what a sorter says about it, as a line that is known and waits to be fetched."""
    from . import fun
    k = by_kind()[x['kinds'][0]]
    return {'id': 'line-' + fun.slug(h['title'])[:34], 'kind': 'meme', 'name': h['title'], 'words': x['words'], 'what': x['says'], 'feeling': k['feeling'], 'moments': k['moments'], 'kinds': x['kinds'], 'about': x['about'],
            'says': x['says'], 's': min(5.0, float(h['s'] or 4)), 'search': [h['title']], 'tags': ['double'] if x['adult'] else [], 'url': h['url'], 'page': h['page'], 'views': h['views'], 'length': h['s'], **({'way': h['way']} if h.get('way') else {})}


def take_sorted(asked, say_=print):
    d, got, back = folder(), {}, 0
    for n, some in asked.items():
        f = d / f'packet-{n}.json'
        if not f.exists():
            say_(f'-> no answer yet for packet {n} ({_told(f)})')
            back += 1
            continue
        try:
            one, bad = read_sorted(load_json(f), some)
        except ValueError as err:
            one, bad = {}, [f'it is no good JSON ({err})']
        if bad:
            say_(f'-> packet {n} goes back to the SAME helper ({_told(f)}): ' + '; '.join(bad[:10]))
            back += 1
        got.update(one)
    if back:
        return None
    rows, every, new, n = {r['id']: r for r in funlib.rows()}, {i: x for some in asked.values() for i, x in some.items()}, [], 0
    for i, x in got.items():
        q = every[i]
        if q.get('row') in rows:
            r = rows[q['row']]
            funlib.put({**r, **{k: x[k] for k in ('kinds', 'about', 'says')}, **({'tags': sorted({*(r.get('tags') or []), 'double'})} if x['adult'] and not {'adult', 'double'} & set(r.get('tags') or []) else {})})
            n += 1
        elif q.get('hit') and x['words']:                    # (without a line that is said in it nobody can check that it is the right clip)
            new.append(line_from(q['hit'], x))
    taken, seen = set(), (load_json(_home() / 'sorted.json', {}) or {}).get('seen') or []
    new = [t for t in new if not (t['id'] in taken or taken.add(t['id']))]
    new, twice = apart(new)
    keep_lines(new)
    save_json(_home() / 'sorted.json', {'seen': sorted({*seen, *(x['id'] for x in every.values())}), 'day': datetime.date.today().isoformat()})
    (d / 'asked.json').unlink()
    say_(f'-> {n} clips of the library stand on their shelves, {len(new)} new lines are known and wait to be fetched (python run.py fun --shelf --fill); {len(every) - len(got)} suit no kind of moment' + (f', {len(twice)} are in the library already' if twice else ''))
    return n


# ---------------------------------------------------------------- filling: fetched, heard, looked at

def there():
    """The clips a new line is compared with: what is in the library, and what he never wants to see again."""
    never = {s['thing'] for s in said() if s['answer'] == 'never'}
    return [r for r in funlib.rows() if r['kind'] in CLIPS and (not r.get('gone') or r['id'] in never)]


def apart(new):
    """New lines: the ones that are really new, and the ones that are there already. -> ([line], {id: the clip that says the same})"""
    if not cared():
        return [*new], {}
    have, good, twice = there(), [], {}
    for t in new:
        if same := funsame.of(t.get('words') or t['name'], [*have, *good]):
            twice[t['id']] = same['id']
        else:
            good.append(t)
    return good, twice


def missing(kind=None):
    """The lines that are known and not in the library yet; the thinnest shelf first."""
    rows = funlib.rows()
    starts = {r.get('start') for r in rows} | {r['id'] for r in rows}
    counts = {k['id']: sum(k['id'] in (r.get('kinds') or []) and not r.get('gone') for r in rows) for k in kinds()}
    todo = [t for t in lines() if t['id'] not in starts and (kind is None or kind in t['kinds'])]
    if cared():                                              # (without the ones that are there under another name, or that nobody could find three times)
        from . import funfill
        from . import funstart as fs
        todo = fs.wanted(todo, funfill.state())
    return sorted(todo, key=lambda t: (not t.get('his'), min(counts.get(k, 0) for k in t['kinds']), t.get('url') is None))


def tools(doc, say_=print):
    """funfill's own tools; a line whose clip is known already is not searched for."""
    from . import funfetch, funfill
    from . import funstart as fs
    t, last = funfill.tools(doc, say_), [0.0]

    def search(thing, words):
        if thing.get('url'):
            return [{'url': thing['url'], 'title': thing['name'], 's': thing.get('length') or 0, 'views': thing.get('views') or 0, 'way': thing.get('way') or 'page', 'page': thing.get('page')}]
        return funfill.search(thing, words)

    def fetch(thing, hit):
        if hit['way'] != 'page':
            return funfill.fetch(thing, hit)
        time.sleep(max(0.0, PACE_S - (time.monotonic() - last[0])))
        last[0], f = time.monotonic(), funfetch.home() / f"first-{thing['id']}.mp4"
        data = funfetch.read(hit['url'])
        if not funfetch.is_media(data, '.mp4'):
            raise OSError('no video')
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        return f
    return fs.Tools(search, fetch, t.look, t.hear, t.put, more=lambda thing: [] if thing.get('url') else t.more(thing), sign=t.sign, say=say_, keep=t.keep)


def fill(kind=None, most=None, say_=print):
    """`--shelf --fill`. -> the line for him"""
    from . import funfill
    every, twice = apart(missing(kind))
    if twice:                                                # (written down, so that nobody asks for it again)
        funfill.note(things={**(funfill.state().get('things') or {}), **{i: {'is': 'no', 'why': f'the same line is in the library already: {r}'} for i, r in twice.items()}})
        say_(f'{len(twice)} of the lines are there already under another name: not fetched')
    every = every[:most]
    return funfill._some(every, 'film lines', 'no new film line was found this time', say_, tools)


def due():
    """Is there something to fetch, and has nobody tried in the last days?"""
    from . import funfill
    s = funfill.state()
    return funfill.allowed() and settings().get('film_shelves', True) is not False and not funfill.running(s) and funfill._days(s.get('shelves')) >= 7 and bool(funlib.rows()) and bool(missing())


def beside():
    """A video made to entertain begins: the shelves are filled beside it. -> started?"""
    from . import funfill
    if not due() or cared() and funfill.state().get('shelves'):      # (EK-054, second part: only the very first time; after that while nobody edits, funcare.py)
        return False
    funfill.note(shelves=datetime.date.today().isoformat())
    funfill.start_process('--shelf')
    print('-> film lines for the shelves of the gaming library are fetched beside this (the edit does not wait)', flush=True)
    return True


def report(kind=None):
    """`--shelf`: the kinds with their numbers, or one shelf."""
    rows = usable()
    if kind is None:
        n = {k['id']: sum(k['id'] in r['kinds'] for r in rows) for k in kinds()}
        known = missing()
        wait = {k['id']: sum(k['id'] in t['kinds'] for t in known) for k in kinds()}
        todo = sum(r['kind'] in CLIPS and not r.get('gone') and not r.get('kinds') for r in funlib.rows())
        return [f'{len(rows)} clips on {len(n)} shelves:', *(f"  {n[k['id']]:>3}  {k['id']:<14} {k['name']}" + (f"   ({wait[k['id']]} more are known, not fetched yet)" if wait[k['id']] else '') for k in kinds()),
                *([f'{todo} clips stand on no shelf (they suit no such moment, or nobody sorted them yet: python run.py fun --shelf --sort)'] if todo else [])]
    k, L = by_kind()[kind], said(kind)
    out = [f"{k['name'].upper()} ({k['means']})"]
    for r in shelf(kind, rows=rows):
        his = [s['answer'] for s in L if s['thing'] == r['id']]
        out.append(f"  {r['id']}: {line_of(r)}" + (f"   <- his {'first choice' if 'first' in his else 'pick'}" if {'first', 'yes'} & set(his) else ''))
    return out if len(out) > 1 else [*out, '  nothing stands here yet: python run.py fun --shelf --fill ' + kind]


def line_of(r):
    words = ' '.join(str(r.get('words') or '').split())
    return (f'"{words[:120]}"' if words else r['name']) + f" = {r.get('says') or r['what']} [about {r.get('about') or 'it'}; {r.get('s') or 0:.0f} s" + (f"; the picture shows little: {r['weak']}" if r.get('weak') else '') + ']'


# ---------------------------------------------------------------- one video: its scenes, for the choosers

def path(pdir, name=''):
    d = Path(pdir) / 'polish' / 'shelves'
    return d / name if name else d


def scenes(pdir):
    """The editor's list (polish/shelves/scenes.json): ([{'id', 'anchor', 'after', 'what', 'kinds'}], [what is wrong])."""
    try:
        got = (load_json(path(pdir, 'scenes.json'), {}) or {}).get('scenes')
    except (ValueError, AttributeError) as err:
        return [], [f'scenes.json is no good JSON ({err})']
    if not isinstance(got, list) or not got:
        return [], ['no scenes.json yet']
    ids, out, bad, seen = by_kind(), [], [], set()
    for n, x in enumerate(got, 1):
        i = str(x.get('id') or f'S{n}') if isinstance(x, dict) else f'S{n}'
        if not isinstance(x, dict) or not isinstance(x.get('anchor'), dict):
            bad.append(f'{i}: "anchor" is missing ({{"line": "L12", "say": "his word"}} or {{"event": "F03"}})')
        elif not re.fullmatch(r'S\d+', i) or i in seen:
            bad.append(f'{i}: "id" is S1, S2 ..., each once')
        elif len(str(x.get('what') or '').split()) < 4:
            bad.append(f'{i}: "what" is missing: what is to be seen and who feels what, one plain sentence, no joke')
        elif not isinstance(x.get('kinds'), list) or not 1 <= len(x['kinds']) <= 3 or any(k not in ids for k in x['kinds']):
            bad.append(f"{i}: \"kinds\" is a list of one to three of: {', '.join(ids)}")
        else:
            out.append({**x, 'id': i})
        seen.add(i)
    return out, bad


def _times(pdir, timeline, rows, words=None):
    """{'S1': its clean second}, and what is wrong: by the same rules as a thing of the fun layer that never moves."""
    from . import fun, funjokes
    words = words if words is not None else load_json(Path(pdir) / 'transcript' / 'words.json') or []
    plan = {'fun': [{'id': x['id'], 'kind': 'flash', 'anchor': x['anchor'], 'after': x.get('after') or 0.0} for x in rows]}
    jobs, bad, _ = fun.resolve(pdir, plan, timeline, funjokes.anchors(pdir, timeline, words), words)
    return {j['id']: j['t'] for j in jobs}, bad


def pictures(pdir, timeline, rows):
    """scenes-1.jpg ...: a row for each scene: four pictures of it, and under each his webcam, large. -> ([the pages' names], is there a webcam?)"""
    import cv2
    import numpy as np

    from . import funjokes
    d, (w, h), cam, end = path(pdir), TILE, (timeline.get('gaming') or {}).get('webcam'), float(timeline['duration']) - 0.05
    for old in d.glob('scenes-*.jpg'):
        old.unlink()
    high = h + (FACE_H if cam else 0)

    def fit(img, W, H):
        out = np.zeros((H, W, 3), np.uint8)
        k = min(W / img.shape[1], H / img.shape[0])
        small = cv2.resize(img, (max(1, int(img.shape[1] * k)), max(1, int(img.shape[0] * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        y, x = (H - small.shape[0]) // 2, (W - small.shape[1]) // 2
        out[y:y + small.shape[0], x:x + small.shape[1]] = small
        return out
    pages = []
    for r in rows:
        strip = np.full((HEAD + high, 4 * w, 3), 30, np.uint8)
        for k, at in enumerate(SHOTS):
            t = min(max(0.0, r['t'] + at), end)
            cv2.putText(strip, f"{r['id']}.{k + 1}   {funjokes.stamp(t)}", (k * w + 8, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            img = funjokes.still(pdir, timeline, t)
            if img is None:
                continue
            strip[HEAD:HEAD + h, k * w:(k + 1) * w] = fit(img, w, h)
            if cam:
                x, y = max(0, int(cam['x'])), max(0, int(cam['y']))
                face = img[y:y + int(cam['h']), x:x + int(cam['w'])]
                if face.size:
                    strip[HEAD + h:HEAD + high, k * w:(k + 1) * w] = fit(face, w, FACE_H)
        pages.append(strip)
    names = []
    for n in range(0, len(pages), ROWS):
        names.append(f'scenes-{n // ROWS + 1}.jpg')
        cv2.imencode('.jpg', cv2.cvtColor(np.concatenate(pages[n:n + ROWS], 0), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 84])[1].tofile(d / names[-1])
    return names, bool(cam)


def ask(pdir, say_=print):
    """Writes the two inputs for the choosers."""
    from . import funjokes, funtone, gameheard
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json') or die(f'no edit yet: python run.py cut {pdir.name}')
    rows, bad = scenes(pdir)
    words = load_json(pdir / 'transcript' / 'words.json') or []
    at, more = _times(pdir, timeline, rows, words) if rows and not bad else ({}, [])
    if bad or more:
        die(f'{_told(path(pdir, "scenes.json"))}: ' + '; '.join([*bad, *more][:12]) + '\n' + '\n'.join(how(pdir)))
    rows = sorted(({**x, 't': at[x['id']]} for x in rows if x['id'] in at), key=lambda x: x['t'])
    every, d = usable(pdir), path(pdir)
    with funlib.once():
        shelves = {k: shelf(k, pdir, every) for k in dict.fromkeys(k for x in rows for k in x['kinds'])}
    shelves = once_each(shelves) if cared() else {k: got[:OFFERED] for k, got in shelves.items()}
    for k in [k for k, got in shelves.items() if not got]:
        say_(f'   (nothing stands on the shelf "{k}" yet)')
    rows = [x for x in rows if any(shelves[k] for k in x['kinds'])]
    if not rows:
        die('no shelf has a line for these scenes yet: python run.py fun --shelf --fill')
    pages, cam = pictures(pdir, timeline, rows)
    his, names, game = {}, by_kind(), gameheard.spoken(pdir, timeline)
    better = instead()
    for s in said():
        his.setdefault(better.get(s['thing'], s['thing']), []).append(s)
    asked = {'day': datetime.date.today().isoformat(), 'scenes': {x['id']: {k: x.get(k) for k in ('anchor', 'after', 'what', 'kinds', 't')} for x in rows}, 'codes': {}}
    for n, letter in enumerate(LETTERS):
        mix = random.Random(f'{pdir.name}{letter}{len(rows)}')
        things = list({r['id']: r for got in shelves.values() for r in got}.values())
        mix.shuffle(things)
        code = {r['id']: f'{letter}{i:02d}' for i, r in enumerate(things, 1)}
        asked['codes'][letter] = {c: i for i, c in code.items()}
        L = ['FILM LINES FOR THE SCENES OF ONE GAMING VIDEO.', f'WRITE: {_told(path(pdir, f"choice-{letter.lower()}.json"))}', f'PICTURES: {", ".join(_told(d / p) for p in pages)}',
             f"{len(rows)} scenes. A row of the pictures for each: four pictures of it (S1.1 to S1.4), " + ('and under each one the faces in the webcam at that second, large.' if cam else 'from just before it to a little after.'),
             'THE VIEWERS: adults of about 24 in India who came to laugh.' + (' THIS VIDEO IS FOR ADULTS (18+): at a scene with a flirt or a double meaning the bolder line first, when it says what is there.' if funtone.for_adults(pdir) else ''), '',
             'WHOM A JOKE CAN BE ABOUT:', *(f'  {a}: {b}' for a, b in ABOUT.items()), '', 'THE SHELVES (each line: its words = what it says [whom it is about; seconds]):']
        for k, got in shelves.items():
            some = [*got]
            mix.shuffle(some)
            L.append(f"  {k} ({names[k]['means']}):")
            for r in some:
                notes = [f"the creator took it where: {s['what']}" if s['answer'] in ('first', 'yes') else f"the creator did not want it where: {s['what']}" for s in his.get(r['id'], []) if s['what'] and s['answer'] != 'never'][:2]
                L.append(f"    {code[r['id']]}  {line_of(r)}" + (f" ({'; '.join(notes)})" if notes else ''))
        L += ['', 'THE SCENES:']
        for x in rows:
            before, after = funjokes.around(words, timeline, x['t'])
            L += ['', f"{x['id']}  {funjokes.stamp(x['t'])}  {' '.join(str(x['what']).split())}", f"    shelves: {', '.join(x['kinds'])}", f"    said before: \"{' '.join(before)}\"" if before else '    said before: nothing for a while']
            if ln := ' / '.join([ln for a, b, ln in game if x['t'] - 6 < b and a < x['t'] + 1.5][-2:]):
                L.append(f'    in the game: "{ln}"')
            L.append(f"    said after: \"{' '.join(after)}\"" if after else '    said after: nothing for some seconds')
        (d / f'choose-{letter.lower()}.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
        path(pdir, f'choice-{letter.lower()}.json').unlink(missing_ok=True)
    save_json(d / 'asked.json', asked)
    say_(f'-> {len(rows)} scenes, {len(asked["codes"]["A"])} lines from {len(shelves)} shelves. Start TWO fresh editkaro-line-chooser helpers, both at once, each with its line and not a word more: '
         + ' and '.join(f'"Input: {_told(d / f"choose-{x.lower()}.txt")}"' for x in LETTERS) + f'. Then this command again: python run.py fun {pdir.name} --shelves')


# ---------------------------------------------------------------- their answers, and the two put together

def read(doc, asked, letter):
    """One chooser's answer, checked. -> ({'S1': [{'shot', 'about', 'first', 'second', 'why'}]}, [what is wrong]); a line that is only near the scene, or says it once more, is none."""
    got, codes = doc.get('scenes') if isinstance(doc, dict) else None, asked['codes'][letter]
    if not isinstance(got, dict):
        return {}, ['the file needs {"scenes": {"S1": [{"picture": 2, "about": "us", "first": "A07", "second": null, "fits": "here", "why": "..."}], "S2": []}}']
    out, bad = {}, [f'{i} is not in the input' for i in got if i not in asked['scenes']]
    for i in asked['scenes']:
        beats = got.get(i)
        if not isinstance(beats, list) or len(beats) > 2:
            bad.append(f'{i} has no answer: a list of none, one or two jokes')
            continue
        mine = []
        for b in beats:
            if not isinstance(b, dict) or b.get('picture') not in range(1, len(SHOTS) + 1):
                bad.append(f'{i}: "picture" is the number 1 to {len(SHOTS)} of the picture on which the line stands')
            elif b.get('about') not in ABOUT:
                bad.append(f"{i}: \"about\" is one of {', '.join(ABOUT)}")
            elif b.get('first') not in codes or b.get('second') not in (None, *codes):
                bad.append(f'{i}: "first" is the code of one line ({letter}01 ...), "second" another one or null; nothing fits: an empty list')
            elif b.get('fits') not in ('here', 'near', 'again'):
                bad.append(f'{i}: "fits" is "here" (the line says what is seen or felt at this second), "near" or "again" (it only says once more what was just said or seen)')
            elif len(str(b.get('why') or '').split()) < 3:
                bad.append(f'{i}: "why" is missing: one sentence')
            elif b['fits'] == 'here':
                mine.append({'shot': b['picture'], 'about': b['about'], 'first': codes[b['first']], 'second': codes.get(b.get('second')), 'why': ' '.join(str(b['why']).split())[:300]})
        if len(mine) == 2 and mine[0]['about'] == mine[1]['about']:
            bad.append(f'{i}: two jokes in one scene are about different people ("about"); else only the better one')
        out[i] = mine
    return out, bad


def together(a, b):
    """What the two choosers say about one scene. -> ([{'about', 'shot', 'item', 'others', 'sure', 'why'}]); sure: both took the same line."""
    out, pairs, mine, theirs = [], [], [*a], [*b]
    same = (lambda x, y: x['first'] == y['first'], lambda x, y: x['about'] == y['about'], lambda x, y: x['first'] == y['second'] or y['first'] == x['second'],
            lambda x, y: True)                               # (each saw another side of the scene: one joke, and the question which)
    for fits in same:
        for x in [*mine]:
            if y := next((y for y in theirs if fits(x, y)), None):
                mine.remove(x)
                theirs.remove(y)
                pairs.append((x, y))
    for x, y in [*pairs, *((x, None) for x in mine + theirs)]:
        points = {}
        for z in (x, y):
            for c, n in ((z['first'], 2), (z['second'], 1)) if z else ():
                if c:
                    points[c] = points.get(c, 0) + n
        order = sorted(points, key=lambda c: -points[c])      # (the same number of points: the first one's own first choice)
        best = next(z for z in (x, y) if z and order[0] in (z['first'], z['second']))
        out.append({'about': best['about'], 'shot': best['shot'], 'item': order[0], 'others': order[1:4], 'sure': bool(y) and x['first'] == y['first'], 'alone': y is None, 'why': best['why']})
    if any(x['sure'] for x in out):                          # (a second joke only one of them saw, beside one they agree on: no question for him)
        out = [x for x in out if x['sure'] or not x['alone']]
    return sorted(out, key=lambda x: x['shot'])


def take(pdir, say_=print):
    """The choosers' answers put together into chosen.json. -> True, or False when something goes back"""
    pdir, asked, got = Path(pdir), load_json(path(pdir, 'asked.json')), {}
    for letter in LETTERS:
        f = path(pdir, f'choice-{letter.lower()}.json')
        try:
            got[letter], bad = read(load_json(f), asked, letter) if f.exists() else ({}, ['no answer yet'])
        except ValueError as err:
            got[letter], bad = {}, [f'it is no good JSON ({err})']
        if bad:
            say_(f'-> back to the SAME helper ({_told(f)}): ' + '; '.join(bad[:10]))
            return False
    out, used = [], set()
    for i, q in asked['scenes'].items():
        beats = together(got['A'][i], got['B'][i])
        for n, b in enumerate(beats):
            free = [c for c in (b['item'], *b['others']) if c not in used]
            if not free:
                continue
            b = {**b, 'item': free[0], 'others': free[1:], 'sure': b['sure'] and free[0] == b['item']}      # (one clip once in a video)
            used.add(b['item'])
            out.append({'id': i if not n else f'{i}b', 'scene': i, 'kind': next((k for k in q['kinds'] if k in kinds_of(b['item'])), q['kinds'][0]), 'what': q['what'], 'anchor': q['anchor'],
                        'after': round(float(q.get('after') or 0) + max(0.0, SHOTS[b['shot'] - 1]), 2), **{k: b[k] for k in ('about', 'item', 'others', 'sure', 'why')}})
    save_json(path(pdir, 'chosen.json'), {'day': datetime.datetime.now().isoformat(timespec='seconds'), 'chosen': out, 'none': [i for i in asked['scenes'] if not any(x['scene'] == i for x in out)]})
    path(pdir, 'asked.json').replace(path(pdir, 'asked-taken.json'))
    say_('\n'.join(result(pdir)))
    return True


def kinds_of(item):
    return next((r.get('kinds') or [] for r in funlib.rows() if r['id'] == item), [])


def chosen(pdir):
    return (load_json(path(pdir, 'chosen.json'), {}) or {}).get('chosen') or []


def result(pdir):
    """What was chosen, each ready for polish.json."""
    doc, rows = load_json(path(pdir, 'chosen.json'), {}) or {}, {r['id']: r for r in funlib.rows()}
    L = [f"FILM LINES: {len(doc.get('chosen') or [])} for the scenes of this video, {sum(not x['sure'] for x in doc.get('chosen') or [])} of them open (the two choosers did not agree: he is asked, nothing waits):"]
    for x in doc.get('chosen') or []:
        r = rows.get(x['item']) or {'name': x['item'], 'what': ''}
        L.append(f"  {x['id']}{'' if x['sure'] else ' (open)'}  {' '.join(str(x['what']).split())}\n      {line_of(r)}: {x['why']}\n      "
                 + json.dumps({'kind': 'meme', 'item': x['item'], 'anchor': x['anchor'], 'after': x['after'], 'shelf': x['id'], 'why': x['why']}, ensure_ascii=False))
        for o in x['others']:
            if o in rows:
                L.append(f'      or {o}: {line_of(rows[o])}')
    if doc.get('none'):
        L.append(f"  no line fits: {', '.join(doc['none'])}: a written joke, his face, or nothing")
    L.append('Each goes into "fun" with an id of its own ("shelf" stays on it). A line about "us" stands on his face: when it is large there ("faces"), the line comes right after it; the strongest one or two can have the faces beside the clip ("with_faces": "right" or "left" = the side the one in the clip looks or points to). A scene with a line gets no written joke beside it. '
             'Two lines in one scene stand at two different seconds.')
    return L


# ---------------------------------------------------------------- what the editor reads and is told

def how(pdir):
    return [f'Write {_told(path(pdir, "scenes.json"))}: {{"scenes": [{{"id": "S1", "anchor": {{"line": "L12", "say": "his word"}}, "after": 0.4, "what": "who does what, and who feels what, one plain sentence, no joke", "kinds": ["caught"]}}]}}',
            '  every moment that is funny or could be, with the kinds of moments it is (one to three): ' + '; '.join(f"{k['id']} = {k['means']}" for k in kinds())]


def lines_for(pdir):
    """The part of polish-input.txt ([] when it is switched off: the input as before)."""
    if not on(pdir):
        return []
    name = Path(pdir).name
    if path(pdir, 'chosen.json').exists():
        return result(pdir)
    return [f'FILM LINES (EK-054), before the other jokes: which line from a film would a friend shout here? You don\'t choose it out of the list below: you name the scenes, two fresh choosers see them with their shelves. '
            f'python run.py fun {name} --shelves', *how(pdir)]


def check(pdir, plan):
    """`polish --check`'s notes, never a stop."""
    from . import funtone
    if not on(pdir):
        return []
    name, items, out = Path(pdir).name, [x for x in plan.get('fun') or [] if isinstance(x, dict)], []
    if not path(pdir, 'chosen.json').exists():
        return [f'nobody chose film lines for this video yet: python run.py fun {name} --shelves']
    there, gone = {x.get('shelf') for x in items}, plan.get('taken_out') or {}
    if lost := [x['id'] for x in chosen(pdir) if x['id'] not in there and x['id'] not in gone]:
        out.append(f"a film line was chosen and is not in the video: {', '.join(lost)}: put it in, or say why not: \"taken_out\": {{\"{lost[0]}\": \"why\"}}")
    if funtone.for_adults(pdir):
        by, rows = by_kind(), {r['id']: r for r in funlib.rows()}
        cheeky = {x.get('shelf') for x in items if x.get('tone') == 'adult' or funtone.cheeky(rows.get(x.get('item')))}
        want = [x['id'] for x in chosen(pdir) if by.get(x['kind'], {}).get('adult') and x['id'] not in cheeky]
        if want:
            out.append(f"this video is 18+, and these flirty scenes have no adult line or joke (\"tone\": \"adult\"): {', '.join(want)}. Fine when the line there is the funnier one")
    return out


# ---------------------------------------------------------------- he is asked, and what he says

def open_ones(pdir):
    """The open scenes with what may stand there, for the watch page: [{'id', 't' (the finished video's second), 'what', 'lines': [{'id', 'text', 'now', 'file'}]}]; [] when he is not to be asked."""
    pdir = Path(pdir)
    if not path(pdir, 'chosen.json').exists() or not asks(pdir) or not on(pdir):
        return []
    from . import funjokes
    answered, rows = {s['scene'] for s in said(project=pdir.name)}, {r['id']: r for r in funlib.rows() if not r.get('gone')}
    plan = {x.get('shelf'): x for x in (load_json(pdir / 'polish.json', {}) or {}).get('fun') or [] if isinstance(x, dict) and x.get('shelf')}
    where = {c['id']: c['a'] for c in funjokes.clips(pdir)}
    out = []
    for x in chosen(pdir):
        there = plan.get(x['id'])
        if x['sure'] or x['id'] in answered or not there or there.get('asked') or str(there.get('id')) not in where:      # ("asked": he named this line himself)
            continue
        got = [{'id': i, 'text': ' '.join(str(rows[i].get('words') or rows[i]['name']).split()), 'now': i == there.get('item'), 'file': rows[i]['path']} for i in dict.fromkeys([there.get('item'), x['item'], *x['others']]) if i in rows and Path(rows[i]['path']).exists()]
        if len(got) > 1:
            out.append({'id': x['id'], 't': where[str(there['id'])], 'what': x['what'], 'lines': got[:4]})
    return out


def small(pdir, item, src):
    """A clip of a question as a small mp4 in the project, so that the page can play it. -> its path"""
    out = path(pdir) / 'ask' / f'{item}.mp4'
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-t', '12', '-vf', 'scale=480:-2', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '27', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', str(out)], capture_output=True)
        if r.returncode:
            shutil.copyfile(src, out)
    return out


WORD = {'this one': 'first', 'not here': 'no', 'never': 'never'}
LINE = re.compile(r'film line (S\d+b?), (this one|not here|never): .*\[([\w-]+)\]\s*$', re.I)


def note_of(scene, word, text, item, at=''):
    """What a button of the page writes into his feedback."""
    return f'{at} film line {scene}, {word}: "{text}" [{item}]'.strip()


def from_page(pdir, text):
    """His feedback: what he said about film lines, kept. -> lines for Claude"""
    pdir, out, known = Path(pdir), [], {x['id']: x for x in chosen(pdir)}
    for ln in str(text).splitlines():
        m = LINE.search(ln)
        if m and m[1] in known:
            out.append(answer(pdir, m[1], WORD[m[2].lower()], m[3]))
    return out


def answer(pdir, scene, word, item):
    """One answer of his for one scene. -> what is to do now"""
    pdir = Path(pdir)
    x = next((x for x in chosen(pdir) if x['id'] == scene), None) or die(f'no scene {scene} in {pdir.name}')
    if not any(r['id'] == item for r in funlib.rows()):
        die(f'no {item} in the library')
    say(item, x['kind'], word, pdir.name, scene, x['what'])
    there = next((f for f in (load_json(pdir / 'polish.json', {}) or {}).get('fun') or [] if isinstance(f, dict) and f.get('shelf') == scene), {})
    at = f" ({there['id']})" if there.get('id') else ''
    if word in ('first', 'yes'):
        return f'  {scene}{at}: he wants {item} there' + (': it is there already, nothing to do' if there.get('item') == item else f': "item": "{item}" in polish.json, then --build') + '. Kept for scenes like it'
    return f'  {scene}{at}: not {item}' + (' (and never again)' if word == 'never' else ' in this scene; it stays on its shelf') + (': another of its lines, or none' if there.get('item') == item else '')


def _named(row, film):
    """Is this clip from the film he named, by all that is written about it?"""
    words = set(funsame.sound(' '.join(str(row.get(k) or '') for k in ('name', 'what', 'from', 'source', 'words'))))
    return all(w in words for w in funsame.sound(film))


def pick(pdir, scene, text, say_=print, again=False):
    """A line he names himself: "<film>, <the line>". One that is there already is taken from the library (again: looked for all the same). -> its id in the list of lines"""
    from . import fun, funfill
    pdir = Path(pdir)
    film, _, words = str(text).partition(',')
    film, words = (film.strip(), words.strip()) if words.strip() else ('', film.strip())
    if len(words.split()) < 2:
        die('"<film>, <the line as it is said>": by its words it is found')
    rows, _ = scenes(pdir)
    x = next((r for r in [*chosen(pdir), *rows] if r['id'] == scene), None)
    kind = x.get('kind') or x['kinds'][0] if x else kind_of(scene) or die(f'no scene {scene} in {pdir.name}, and no kind of moment of that name')
    k, tid = by_kind()[kind], 'his-' + fun.slug(words)[:34]

    def ready(row):
        say(row['id'], kind, 'first', pdir.name if x else '', scene if x else '', x['what'] if x else '')
        say_(f"   it is {row['id']}" + (f": {json.dumps({'kind': 'meme', 'item': row['id'], 'anchor': x['anchor'], 'after': x.get('after') or 0, 'shelf': scene, 'asked': True}, ensure_ascii=False)}" if x else ''))
    if row := not again and cared() and funsame.of(words, [r for r in usable() if Path(r['path']).exists()]):
        funlib.put({**row, 'kinds': list(dict.fromkeys([*row['kinds'], kind])), 'his': True})
        say_(f"-> this line is in the library already: {line_of(row)}" + ('' if not film or _named(row, film) else f'. Nothing says that it is from "{film}": look at it ({row["path"]}), and --again looks for another one'))
        ready(row)
        return row['id']
    keep_lines([{'id': tid, 'kind': 'meme', 'name': words[:1].upper() + words[1:], 'words': words, 'what': f'{words} ({film})' if film else words, 'feeling': k['feeling'], 'moments': k['moments'], 'kinds': [kind], 'about': 'us', 'says': words, 's': 4,
                 'search': list(dict.fromkeys([f'{words} {film} meme template'.replace('  ', ' '), f'{words} meme template', f'{film} {words}'.strip()])), 'tags': [], 'his': True}])
    say_('-> ' + funfill._some([t for t in lines() if t['id'] == tid], 'of his lines', 'that line was not found: another way to write it?', say_, tools))
    row = next((r for r in funlib.rows() if r.get('start') == tid), None)
    if row:
        ready(row)
    return tid


def command(a):
    """`run.py fun --shelf ...`, `fun <project> --shelves | --pick | --scene`"""
    from . import funfill

    def out(x):
        print('   ' + x if not x.startswith(('->', ' ', 'FILM')) else x, flush=True)
    if a.care:
        from . import funcare
        funcare.command(a, out)
        return
    if a.shelf is not None:
        kind = (kind_of(a.shelf) or die(f'no kind of moment "{a.shelf}": python run.py fun --shelf')) if a.shelf else None
        if a.sort:
            sort(out)
        elif a.fill:
            print('-> ' + (fill(kind, a.many, out) if not funfill.running() else 'something is being collected right now: python run.py fun --fill --status'))
        else:
            print('\n'.join(report(kind)))
        return
    pdir = project_dir(a.project or die('which video? python run.py fun <project> --shelves'))
    if a.pick:
        pick(pdir, a.pick[0], a.pick[1], out, a.again)
    elif a.scene:
        print(answer(pdir, a.scene[0], a.scene[1], a.scene[2]))
    elif not on(pdir):
        die('film lines are not chosen from the shelves in this video: it is not made to entertain, was begun before 1 January 2027, or is without them ("film_shelves", its mode)')
    elif path(pdir, 'asked.json').exists() and not a.again:
        take(pdir, out)
    elif path(pdir, 'chosen.json').exists() and not a.again:
        print('\n'.join(result(pdir)))
    else:
        ask(pdir, out)
