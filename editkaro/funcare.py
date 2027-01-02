"""EK-054, second part: the shelves of film lines are looked after, and only while no video is being edited.

    python run.py fun --shelf --care            now (by itself once a week: at the start of a session and after a finished video, when nothing else runs)
    python run.py fun --shelf --care --dry      only what it would do
    python run.py fun --shelf --care --undo     what it changed on clips that were there goes back (new clips stay)

A little every week, in this order:
1. Doubles. Two clips say the same line, and their pictures show the same scene: the better one stays on the shelf, the other steps behind it ("instead"). Nothing is deleted.
2. A look at clips nobody described yet: what the picture shows, whether it is poor (only an ear, a back, a wall), and where an end card begins: the clip ends before it.
3. A clearer copy for a poor one (under 480 lines, a website's sign over it, or a poor picture): searched by its words, taken when the same words are heard in it and its
   pictures show the same scene. The old one stays, behind it.
4. New lines for the shelves with the fewest good ones: searched with everyday words of such a moment (data/fun_kinds.json, "search"), only the titles; what is there already is
   dropped, a sorter leaves out what is no line anybody knows, and only the rest is fetched, heard and looked at.

Lines that stood in many of his videos step back by themselves (funshelves.often). Everything is written down in fun/care.json. settings.json "shelf_care": false = nothing of it.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import funlib, funsame
from . import funshelves as sh
from . import funstart as fs
from .common import OUTPUT, ROOT, load_json, save_json, settings

EVERY_DAYS = 7
QUIET_MIN = 30                # no command of an edit ran for so long: nobody is editing
WAIT_H = 5                    # it waits so long for a quiet moment, else it comes back with the next session
CLEAR_H = 480                 # lines of a clear picture
SAME = 0.8                    # so much of a clip is found in the other one: one of the two steps back (30 real pairs: the same scene 0.83 and more, another one 0)
SAME_COPY = 0.6               # ... of a clip that was searched by its words, for a copy (cropped ones lose some pictures)
FILLS, CLEARER = 0.7, 1.3     # the scene fills so much of the copy's width (1 = as in ours), and has so many more lines there: a scene that stands small in somebody's meme is no clearer copy
LOOKS, COPIES, LINES = 60, 12, 24     # clips looked at, poor ones with a search, new lines fetched, in one week
AGAIN_DAYS = 90               # a clip without a clearer copy is searched for again
ENOUGH = 25                   # a shelf with so many good lines needs no search
THIN, EACH = 5, 6             # so many shelves in one week, so many new lines for each
RESULTS = 25                  # of one search
LINE_S = (0.8, sh.LONGEST_S)
VIEWS = 3000                  # a clip fewer people saw is hardly a line everybody knows
FREE_GB = 20                  # with less room than this nothing is fetched
LOOK_TOGETHER = 4
NO_WORD = re.compile(r'(?i)\b(memes?|templates?|videos?|clips?|funny|comedy|status|shorts?|viral|trending|download|green ?screen|hd|full|no ?copyright|dialogues?|scene|movie|whatsapp|4k|1080p|720p)\b|[#@]\S+|\|.*$|[^\w\s\'?!,.-]')


def file_():
    return sh._home() / 'care.json'


def state():
    return load_json(file_(), {}) or {}


def note(**changes):
    doc = {**state(), **changes}
    file_().parent.mkdir(parents=True, exist_ok=True)
    save_json(file_(), doc)
    return doc


def days_since(day):
    from .funfill import _days
    return _days(day)


# ---------------------------------------------------------------- when

def busy():
    """Is a video being edited? A command of an edit runs right now (run.py's stopwatch has a file of its own for each), or one ended a moment ago: Claude or he thinks about the next."""
    own, now = os.environ.get('EDITKARO_CLOCK'), time.time()
    for f in Path(tempfile.gettempdir()).glob('editkaro-clock-*'):
        try:
            if str(f) != own and now - f.stat().st_mtime < 6 * 3600:
                return True
        except OSError:
            pass
    for f in OUTPUT.glob('*/timing.jsonl'):
        try:
            if now - f.stat().st_mtime < QUIET_MIN * 60:
                return True
        except OSError:
            pass
    return False


def played():
    """Does a game or DaVinci Resolve keep the graphics card busy? Then the care would take the processor from it: it waits. Looked at twice: our own hearing of a moment ago still shows."""
    from . import card
    if card.free():
        return False
    time.sleep(4)
    return not card.free()


def room():
    """Is there still room on this drive, and in the size the gaming library may have?"""
    from . import funfill
    return shutil.disk_usage(sh._home()).free > FREE_GB * 1e9 and funfill.mb() < 2 * funfill.MOST_MB


def running(s=None):
    from .funfill import alive
    s = state() if s is None else s
    return bool(s.get('pid')) and s['pid'] != os.getpid() and alive(s['pid']) and time.time() - float(s.get('beat') or 0) < 1800


def due():
    from . import funfill
    s = state()
    return sh.cared() and settings().get('film_shelves', True) is not False and funfill.allowed() and days_since(s.get('day')) >= EVERY_DAYS and not running(s) and bool(sh.usable())


def beside():
    """At the start of a session and after a finished video: a process of its own behind everything else. It waits until nobody edits. -> started?"""
    if os.environ.get('EDITKARO_LIBRARY') == 'off' or not due():
        return False
    log = open(sh._home() / 'care.log', 'w', encoding='utf-8')
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS} if sys.platform == 'win32' else {'start_new_session': True}
    subprocess.Popen([sys.executable, '-X', 'utf8', '-m', 'editkaro.fun', '--shelf', '--care', '--waiting'], cwd=str(ROOT), stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                     env={k: v for k, v in os.environ.items() if k != 'EDITKARO_CLOCK'}, **flags)
    return True


def quiet(hours=WAIT_H):
    """Waits until nobody edits or plays. -> False when that took too long"""
    from . import funfill
    end = time.monotonic() + hours * 3600
    while busy() or funfill.running() or played():
        if time.monotonic() > end:
            return False
        note(beat=time.time())
        time.sleep(60)
    return True


# ---------------------------------------------------------------- what is written into a clip's row, and back

def change(row, **new):
    """Writes these fields into a clip's row; what stood there before is kept for --undo."""
    now = next((r for r in funlib.rows() if r['id'] == row['id']), row)
    before = state().get('before') or {}
    mine = before.setdefault(row['id'], {})
    for k in new:
        mine.setdefault(k, now.get(k))
    note(before=before)
    return funlib.put({k: v for k, v in {**now, **new}.items() if v is not None})


def undo(say=print):
    """Every clip as it was before the care. -> how many"""
    before, rows = state().get('before') or {}, {r['id']: r for r in funlib.rows()}
    for i, old in before.items():
        if i in rows:
            funlib.put({k: v for k, v in {**rows[i], **old}.items() if v is not None})
    note(before={}, pairs={})
    say(f'-> {len(before)} clips are as they were (new ones stay; settings.json "shelf_care": false = no more of it)')
    return len(before)


# ---------------------------------------------------------------- 1. the same clip twice

def poor(r):
    """Why a better copy is looked for: 'small', 'sign', 'weak', or None."""
    return 'weak' if r.get('weak') else 'sign' if 'sign' in (r.get('tags') or []) else 'small' if r.get('h') and min(int(r['h']), int(r.get('w') or r['h'])) < CLEAR_H else None


def better(a, b, liked=()):
    """Which of two copies stays on the shelf: the one without a poor picture or a sign, the clear one, the one he took, the better known one, the shorter one."""
    def key(r):
        return (bool(r.get('weak')), 'sign' in (r.get('tags') or []), int(r.get('h') or 0) < CLEAR_H, r['id'] not in liked and not r.get('his'), -int(r.get('popular') or 0), float(r.get('s') or 99), r['id'])
    return sorted((a, b), key=key)


def doubles(say=print, dry=False, stop=lambda: False):
    """Two clips with the same words and the same scene: one steps behind the other. -> how many"""
    rows = [r for r in sh.usable() if Path(r['path']).exists()]
    liked, known, n = {s['thing'] for s in sh.said() if s['answer'] in ('first', 'yes')}, state().get('pairs') or {}, 0
    for g in funsame.groups(rows):
        for k, a in enumerate(g):
            for b in g[k + 1:]:
                name = '|'.join(sorted((a['id'], b['id'])))
                if name in known:
                    continue
                if stop():
                    return n
                known[name] = round(max(funsame.same_scene(a, b), funsame.same_scene(b, a)), 2)
                if not dry:
                    note(pairs=known, beat=time.time())
                if known[name] >= SAME:
                    good, other = better(a, b, liked)
                    say(f"{other['id']} is {good['id']} once more ({known[name]:.2f})")
                    n += 1
                    if not dry:
                        change(other, instead=good['id'])
    return n


# ---------------------------------------------------------------- 2. what nobody described yet

def text_of(r):
    return f"{r['name']}: {r.get('says') or r['what']}" + (f". Words: {r['words']}" if r.get('words') else '')


def look(most=LOOKS, say=print, stop=lambda: False):
    """Clips of the shelves without a description: what their picture shows. -> (how many were looked at, {id: why somebody should look})"""
    from concurrent.futures import ThreadPoolExecutor

    from . import funfetch, funfill
    todo = [r for r in sh.usable() if not r.get('shows') and not r.get('mine') and r.get('moves', True) and Path(r['path']).exists()][:most]
    packs, n, check = [todo[i:i + funfetch.AT_ONCE] for i in range(0, len(todo), funfetch.AT_ONCE)], 0, {}

    def one(job):
        k, some = job
        return None if stop() else funfill.asked([r['path'] for r in some], [text_of(r) for r in some], say, k, [(r.get('in'), r.get('out')) for r in some])
    with ThreadPoolExecutor(LOOK_TOGETHER) as ex:
        for some, got in zip(packs, ex.map(one, enumerate(packs))):
            note(beat=time.time())
            for j, r in enumerate(some, 1):
                if x := (got or {}).get(j):
                    n += 1
                    new, a = funfill.seen_of(x), float(r.get('in') or 0.0)
                    card, s = float(x.get('card') if x.get('card') is not None else -1), float(r.get('s') or 0)
                    if 0.6 < card < s - 0.25 and (real := funfill.card_from(r['path'], a + card, a + s, a)):
                        card = real - a                       # (an end card: the clip ends before it, the file stays as it is)
                    else:
                        card = -1
                    if card > 0.6:
                        new.update({'in': round(a, 2), 'out': round(a + card, 2), 's': round(card, 2)})
                    change(r, **new)
                    if x.get('child'):
                        check[r['id']] = 'a child in it?'
                    if not x['right']:
                        check[r['id']] = f"is it what its name says? it shows: {new.get('shows')}"
            say(f'{n} of {len(todo)} looked at')
    return n, check


# ---------------------------------------------------------------- 3. a clearer copy of a poor one

def copy_of(r):
    """The thing that is looked for: this clip once more, clearer."""
    words = ' '.join(str(r['words']).split())
    return {'id': ('hd-' + r['id'])[:44], 'kind': 'meme', 'name': r['name'], 'words': words, 'what': r['what'], 'feeling': r['feeling'], 'moments': r.get('moments') or [], 'kinds': r['kinds'], 'about': r.get('about') or 'it',
            'says': r.get('says') or r['what'], 's': min(6.0, float(r.get('s') or 3.0)), 'search': list(dict.fromkeys([f"{words} meme template", f"{r['name']} meme hd"])), 'tags': [t for t in r.get('tags') or [] if t != 'sign'],
            'copy_of': r['id'], 'why': poor(r), **({'his': True} if r.get('his') else {}), **({'seen_first': True} if poor(r) == 'weak' else {})}


def copy_tools(doc, say):
    """funfill's tools; a file is only worth hearing when it is clearer than ours and shows the same scene (a poor picture: another one, and somebody looks at it)."""
    from . import funfill
    t, rows = funfill.tools(doc, say), {r['id']: r for r in funlib.rows()}
    now = {}

    def search(thing, words):
        now['thing'] = thing
        return [h for h in funfill.search(thing, words) if h['s'] <= fs.LONGEST_S][:8]

    def fetch(thing, hit):
        now['thing'] = thing
        if now.setdefault(thing['id'], 0) >= 4:              # (four files for one clip are enough)
            raise OSError('no clearer copy among the first four')
        now[thing['id']] += 1
        return funfill.fetch(thing, hit)

    def facts(f):
        old, x = rows[now['thing']['copy_of']], t.look(f)
        if min(x['h'], x['w']) < CLEAR_H:
            raise OSError('not clearer')
        if now['thing']['why'] != 'weak':
            share, size = funsame.compare(old, {'path': str(f), 's': min(40.0, x['s']), 'w': x['w'], 'h': x['h']})
            if share < SAME_COPY:
                raise OSError('another scene')
            if size < FILLS or now['thing']['why'] == 'small' and size * x['w'] / max(1, int(old.get('w') or 1)) < CLEARER:
                raise OSError('the scene is not larger in it')
        return x

    def put(thing, hit, f, cut, facts_):
        if thing.get('marked'):
            raise OSError('a sign lies over it')
        return funfill.put(thing, hit, f, cut, facts_)
    return fs.Tools(search, fetch, facts, t.hear, put, more=lambda thing: [], sign=t.sign, say=say, keep=t.keep)


def things():
    """The copies that are looked for or wait for a look (funfill.known asks for them)."""
    return list((state().get('copies') or {}).values())


def link(say=print):
    """A copy that came in takes the place of the poor one. -> how many"""
    from . import funfill
    book, rows, n = funfill.state().get('things') or {}, {r['id']: r for r in funlib.rows()}, 0
    for t in things():
        row, old = rows.get((book.get(t['id']) or {}).get('row')), rows.get(t['copy_of'])
        if row and old and not row.get('gone') and not old.get('instead') and not row.get('weak'):
            funlib.put({**row, 'popular': max(int(row.get('popular') or 0), int(old.get('popular') or 0)), **({'strict': old['strict']} if old.get('strict') else {})})
            change(old, instead=row['id'])
            say(f"{old['id']} ({old.get('w')} x {old.get('h')}, {t['why']}) has a clearer copy: {row['id']} ({row.get('w')} x {row.get('h')})")
            n += 1
    return n


def copies(most=COPIES, say=print, stop=lambda: False):
    """Poor clips with a line get a clearer copy. -> how many"""
    from . import funfill
    asked = state().get('copies') or {}
    todo = [r for r in sh.usable() if poor(r) and not r.get('mine') and len(''.join(funsame.sound(r.get('words') or ''))) >= funsame.SHORT and days_since((asked.get(copy_of(r)['id']) or {}).get('day')) >= AGAIN_DAYS and Path(r['path']).exists()]
    liked = {s['thing'] for s in sh.said() if s['answer'] in ('first', 'yes')}
    todo.sort(key=lambda r: (r['id'] not in liked and not r.get('his'), -int(r.get('popular') or 0)))
    new = [copy_of(r) for r in todo[:most]]
    if not new:
        return 0
    note(copies={**asked, **{t['id']: {**t, 'day': datetime.date.today().isoformat()} for t in new}})
    book = funfill.state().get('things') or {}
    if old := [t['id'] for t in new if (book.get(t['id']) or {}).get('is') == 'missing']:      # (searched for months ago: it may have come since)
        funfill.note(things={**book, **{i: {**book[i], 'tries': 0} for i in old}})
    funfill._some(new, 'clearer copies', 'no clearer copy was found this time', say, copy_tools, 2 * funfill.MOST_MB, stop, told=True)
    return link(say)


# ---------------------------------------------------------------- 4. new lines for the thinnest shelves

def ready(rows=None):
    """{kind: how many good lines it has for the next video}: clear, no sign, not in his last videos, not stepped back."""
    rows = sh.usable() if rows is None else rows
    used = {*funlib.lately(versions=False), *sh.often()}
    return {k['id']: sum(k['id'] in r['kinds'] and r['id'] not in used and not poor(r) for r in rows) for k in sh.kinds()}


def titles(kind, say=print, turn=0, search=None):
    """Short videos with a line in the title, for one kind: what nobody read yet and what isn't in the library. -> [{'id', 'text', 'hit'}]"""
    from . import funfill
    words, out = sh.by_kind()[kind].get('search') or [], []
    seen, have = {*(state().get('read') or []), *(t['url'] for t in sh.lines() if t.get('url'))}, sh.there()
    for q in [words[(turn + k) % len(words)] for k in range(min(2, len(words)))]:
        try:
            hits = (search or funfill.videos)(q, RESULTS)
        except fs.Refused:
            raise
        except Exception as e:
            say(f'! {kind}: {str(e)[:100]}')
            continue
        for h in hits:
            line = ' '.join(NO_WORD.sub(' ', h['title']).split())
            if h['url'] in seen or not LINE_S[0] <= h['s'] <= LINE_S[1] or h['views'] < VIEWS or len(line.split()) < 2 or fs.OTHERS.search(h['title']) or funsame.of(line, [*have, *out]):
                continue
            seen.add(h['url'])
            out.append({'id': h['url'], 'kind': 'meme', 'name': line, 'words': line, 'text': f"{h['title']} ({h['s']:.0f} s)", 'hit': {**{k: h[k] for k in ('url', 'title', 's', 'views')}, 'page': h['url'], 'way': h['way']}})
    return out


MORE = """

TWO MORE THINGS for each clip, because these are search results and most of them are NO such line:
- "known": 3 = a line that many people of 24 in India know by heart from a film, a show or a meme, 2 = a real line that is funny when it is shouted into a game, 1 = any sentence, a title that tells
  what happens in a clip, a scene of a serial, a news title, a song. Be strict: most are 1.
- "said": true when the title holds the words as they are SAID in the clip, false when it only describes it."""


def by_gemini(text, say=print, turn=0):
    """A packet for the sorters read by Gemini (only titles of public videos). -> its answer as the helper would write it, or None"""
    from . import assets, gemini
    from .funlearn import refused, ways
    keys = assets.keys_now('gemini')
    if not keys:
        return None
    rules = (ROOT / '.claude' / 'agents' / 'editkaro-line-sorter.md').read_text(encoding='utf-8').split('---', 2)[2]
    rules = rules[:rules.index('Write the file the')].replace('Read the input file you were given, all of it. ', '')
    t, yes = {'type': 'string'}, {'type': 'boolean'}
    fields = {'n': t, 'kinds': {'type': 'array', 'items': {'type': 'string', 'enum': [k['id'] for k in sh.kinds()]}}, 'about': {'type': 'string', 'enum': list(sh.ABOUT)}, 'says': t, 'words': t, 'adult': yes, 'known': {'type': 'integer'}, 'said': yes}
    schema = {'type': 'object', 'required': ['clips'], 'properties': {'clips': {'type': 'array', 'items': {'type': 'object', 'required': list(fields), 'properties': fields}}}}
    for key, m in ways(keys, 5, turn):
        gemini._LIMIT.end = time.monotonic() + 100
        try:
            got = gemini.parse_json(gemini.text_of(gemini._call('POST', f'{gemini.API}/v1beta/interactions', {
                'model': m, 'store': False, 'input': [{'type': 'text', 'text': rules + MORE + '\n\n' + text}], 'response_format': {'type': 'text', 'mime_type': 'application/json', 'schema': schema}}, k=key)))
        except Exception as e:
            refused(keys, key, m, e)
            continue
        finally:
            gemini._LIMIT.end = None
        return {'clips': {str(x.get('n')): x for x in got.get('clips') or [] if isinstance(x, dict)}}
    say('! Gemini had no time to sort the titles: next week')
    return None


def new_lines(most=LINES, say=print, stop=lambda: False, search=None, sort=None):
    """The thinnest shelves get new lines. -> {kind: how many came}"""
    from . import funfill
    have, done = ready(), state().get('searched') or {}
    thin = sorted((k for k, n in have.items() if n < ENOUGH and sh.by_kind()[k].get('search')), key=lambda k: (have[k], k))[:THIN]
    every = {}
    for k in thin:
        if stop():
            break
        turn = int((done.get(k) or {}).get('turn') or 0)
        try:
            for x in titles(k, say, turn, search):
                if not funsame.of(x['name'], list(every.values())):
                    every[f'N{len(every) + 1}'] = {**x, 'for': k}
        except fs.Refused:
            say('! the video site refuses for now: the other shelves next week')
            break
        done[k] = {'day': datetime.date.today().isoformat(), 'turn': turn + 2}
        note(beat=time.time())
    if not every:
        note(searched=done)
        return {}
    got = (sort or by_gemini)(sh.packet(every), say)
    if got is None:
        return {}
    rows, _ = sh.read_sorted(got, every)
    strong = {i: int((got['clips'].get(i) or {}).get('known') or 1) for i in rows if (got['clips'].get(i) or {}).get('said', True) is not False and rows[i]['words']}
    want, count = [], {}
    for i in sorted((i for i, n in strong.items() if n >= 2), key=lambda i: (-strong[i], -every[i]['hit']['views'])):
        k = next((k for k in rows[i]['kinds'] if k in thin), None)
        if k and count.get(k, 0) < EACH and len(want) < most:
            count[k] = count.get(k, 0) + 1
            want.append(i)
    new, _ = sh.apart([sh.line_from(every[i]['hit'], {**rows[i], 'kinds': sorted(rows[i]['kinds'], key=lambda k: k not in thin)}) for i in want])
    new = list({t['id']: t for t in new}.values())
    say(f'{len(every)} titles for {", ".join(thin)}: {len(rows)} could stand on a shelf, {len(new)} are worth fetching')
    sh.keep_lines(new)
    note(searched=done, read=sorted({*(state().get('read') or []), *(x['id'] for x in every.values())}))
    before = {r['id'] for r in funlib.rows()}
    if new:
        funfill._some([t for t in sh.lines() if t['id'] in {x['id'] for x in new}], 'film lines', 'no new film line was found this time', say, sh.tools, 2 * funfill.MOST_MB, stop, told=True)
    came = [r for r in funlib.rows() if r['id'] not in before]
    return {k: n for k in thin if (n := sum(r['kinds'][0] == k for r in came if r.get('kinds')))}


# ---------------------------------------------------------------- all of it

def plan():
    """`--dry`: what the next care would do."""
    rows = sh.usable()
    have = ready(rows)
    thin = sorted((k for k, n in have.items() if n < ENOUGH), key=lambda k: have[k])[:THIN]
    bad = [poor(r) for r in rows if poor(r) and r.get('words')]
    pairs = sum(len(g) * (len(g) - 1) // 2 for g in funsame.groups(rows))
    s = state()
    return [f"THE SHELVES: {len(rows)} lines. Last looked after: {s.get('day') or 'never'}" + (f" ({s['line']})" if s.get('line') else ''),
            f'  the same line twice: {pairs} pairs (their pictures decide)', f"  nobody said what the picture shows: {sum(not r.get('shows') for r in rows)} clips, {LOOKS} a week",
            f"  poor: {len(bad)} ({bad.count('small')} under {CLEAR_H} lines, {bad.count('sign')} with a sign, {bad.count('weak')} with a picture that shows little), {COPIES} a week get a search",
            f"  stepped back (in {sh.OFTEN} or more of his videos): {len(sh.often() & {r['id'] for r in rows})}", '  the thinnest shelves, good lines for the next video: ' + ', '.join(f'{k} {have[k]}' for k in thin)]


def care(say=print, waiting=False, again=False, most=None):
    """A week's care. waiting: started by itself: it waits for a quiet moment, and stops as soon as somebody edits. -> the line for him"""
    if running():
        return 'the shelves are being looked after right now'
    if not waiting and not again and busy():
        return 'a video is being edited: the shelves wait until it is done (--again: all the same)'
    note(pid=os.getpid(), beat=time.time())
    stop, n, came, check, looked = (lambda: not again and (busy() or waiting and played())), {}, {}, {}, 0
    k = 1 if most is None else most

    def step(what):
        nonlocal came, looked
        if what == 'doubles':
            n[what] = doubles(say, stop=stop)
        elif what == 'look':
            looked, more = look(int(LOOKS * k), say, stop)
            check.update(more)
        elif what == 'copies':
            n[what] = copies(int(COPIES * k), say, stop) if room() else 0
        elif room():
            came = new_lines(int(LINES * k), say, stop)
    try:
        for what in ('doubles', 'look', 'copies', 'lines'):
            if waiting and not quiet():
                return 'somebody edits or plays all the time: the shelves wait for the next session'
            say(f"-- {dict(doubles='the same clip twice', look='what the pictures show', copies='clearer copies', lines='new lines for the thinnest shelves')[what]}")
            step(what)
    finally:
        note(pid=None)
    def many(k, one, more):
        return f'{k} {one if k == 1 else more}' if k else ''
    bits = [many(sum(came.values()), 'new film line', 'new film lines') + (f" ({', '.join(f'{i} {c}' for i, c in came.items())})" if came else ''), many(n.get('copies'), 'clearer copy', 'clearer copies'), many(n.get('doubles'), 'double put behind', 'doubles put behind')]
    line = ', '.join(b for b in bits if b)
    line = f'the shelves of film lines were looked after: {line}' if line else 'the shelves of film lines were looked after: nothing new this week'
    if check:
        line += f"; look at these once: {'; '.join(f'{i} ({w})' for i, w in list(check.items())[:6])}" + (f' and {len(check) - 6} more' if len(check) > 6 else '')
    note(day=datetime.date.today().isoformat(), line=line, told=False, look_at=check)
    return line


def tell():
    """The line of the last care, once; nothing when nothing came."""
    s = state()
    if not s.get('line') or s.get('told', True) or running(s):
        return None
    note(told=True)
    return s['line'] if 'nothing new' not in s['line'] or s.get('look_at') else None


def command(a, out=print):
    """`run.py fun --shelf --care`"""
    if a.undo:
        undo(out)
    elif a.dry:
        print('\n'.join(plan()))
    elif not sh.cared():
        print('the shelves are not looked after: settings.json "shelf_care" is false')
    else:
        print('-> ' + care(out, a.waiting, a.again))


if __name__ == '__main__':
    print(json.dumps(plan(), ensure_ascii=False, indent=1))
