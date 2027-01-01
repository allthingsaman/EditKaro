"""EK-045 What people in India laugh about now: a short list for the editor of a gaming video, looked up again before a stream is edited.

    python run.py fun --now                     the list: how each one is used, where it was seen, since when, and which are old by now
    python run.py fun --now --look              code's own weekly look (funlook.py: viewers' words, editors' clips, the sounds played most)
    python run.py fun --now --ask [<project>]   the packet for the helper (editkaro-trend-scout), now
    python run.py fun --popular                 takes the helper's answer in: this list, and the clips and sounds in it for the library

Who does what: code looks once a week (funlook.py). Before a stream's edit it writes output/trend-scout/input.txt with what it saw; ONE helper reads it,
opens a few pages of the web and writes found.json next to it. Code checks that (checked): two places that have nothing to do with each other, pages that
open, the pages' own dates, nothing older than 60 days "rising". A "how" the helper only guessed
makes the thing wait ("waits"): it is on the list, the editor never gets it, and the next helper is asked to find out. What nobody saw for 30 days is "old" by itself (state_of). The list is fun/now.json on this
computer, with the names of the places; none of it is part of EditKaro.

One helper for two things: what it finds goes into the list, and a clip or a sound among it into the library as well (EK-049's funfill.take_popular).

The editor reads it in polish-input.txt ("WHAT PEOPLE LAUGH ABOUT NOW", lines()): only where the moment fits; none is fine. A trend used in polish.json has "now": "N3"
and its "why" says why it fits there; the storyboard shows both. Only in a video made to entertain; never in any other kind of video.
Off: settings "fun_now": false (the editor's input is then what it was before, letter by letter).
"""
import datetime
import html
import os
import re
import urllib.error
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import fun, funlib, funlook
from . import funstart as fs
from .common import OUTPUT, ROOT, load_json, save_json, settings
from .funlook import clean, days_since, today

RISING_DAYS = 60                # older than this is no news any more
OLD_DAYS = 30                   # nobody saw it for so long: old
PLACES = 2
MOST = 30                       # of one answer
OFFER = 20                      # lines for the editor
PAGES, GAME_PAGES = 14, 4       # the helper's limit: searches and pages together
KINDS = ('phrase', 'format', 'sound', 'news')
STATES = ('rising', 'everywhere', 'old')
NEVER = {'child', 'death', 'hate', 'explicit', 'under_18'}       # (what EditKaro itself never adds: docs/knowledge/gaming.md; a cheeky one is marked "adult", EK-053)
GUESSED = 'how people use it is only guessed, no page said it'
WAIT_H = 6                      # so long a packet waits for its answer before a new one is written


def file_():
    return fun.home() / 'now.json'


def home():
    """Where the helper reads and writes: in output/, the only place where a helper may save something without a question (access.py)."""
    return OUTPUT / 'trend-scout'


def doc():
    return load_json(file_(), {}) or {}


def allowed():
    """Is the list wanted at all?"""
    cfg = settings()
    return cfg.get('fun_now', True) is not False and cfg.get('gaming_fun', True) not in (False, None)


def moments():
    return [r['moment'] for r in fun.moments()]


# ---------------------------------------------------------------- the list

def last_of(x):
    return max((str(s.get('day') or '') for s in x.get('seen') or []), default='')


def state_of(x):
    """'rising', 'everywhere' or 'old', as of today: the helper's word, which time can only make older."""
    if x.get('state') == 'old' or days_since(last_of(x)) > OLD_DAYS:
        return 'old'
    return 'everywhere' if x.get('state') == 'rising' and days_since(x.get('since')) > RISING_DAYS else x.get('state') if x.get('state') in STATES else 'everywhere'


def items():
    return [{**x, 'state': state_of(x)} for x in doc().get('items') or []]


def by_id(k):
    return next((x for x in items() if x['id'] == str(k)), None)


def sound(x):
    return ''.join(fs.keys(x.get('words') or x.get('name') or ''))


def same(a, b):
    """Two names or lines for the same thing."""
    return bool(a and b) and (a == b or min(len(a), len(b)) >= 6 and fs.alike(a, b) > 0.86)


def is_it(x, y):
    mine = {''.join(fs.keys(w)) for w in (x.get('name'), x.get('words')) if w}
    return any(same(a, b) for a in mine for b in {''.join(fs.keys(w)) for w in (y.get('name'), y.get('words')) if w})


def since_of(x):
    """'5 Dec', or 'about 5 Dec' when no page or line that was read has that day."""
    return ('about ' if x.get('about') else '') + day_of(x.get('since'))


def day_of(iso):
    try:
        d = datetime.date.fromisoformat(str(iso)[:10])
        return f'{d.day} {d:%b}' + (f' {d.year}' if d.year != today().year or days_since(iso) > 300 else '')
    except ValueError:
        return '?'


# ---------------------------------------------------------------- the video's game

def game_key(text):
    from .heardnames import key
    return key(text)


def about(pdir):
    """What is known of the video's game: (its name or '', the words that may name it: the project's name and titles)."""
    from .heardnames import about_of
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    choice = load_json(Path(pdir) / 'stream' / 'choice.json', {}) or {}
    words = [Path(pdir).name.replace('-', ' '), p.get('title'), p.get('video_name'), (p.get('stream') or {}).get('title'), (p.get('stream') or {}).get('story'), choice.get('title'), choice.get('story')]
    return about_of(pdir)[1], [str(w).strip() for w in dict.fromkeys(words) if w and not re.fullmatch(r'[\w-]{11}', str(w).strip())]       # (a video's id says nothing)


def is_about(games, pdir):
    """Does the video play one of these games? By the project's own words."""
    name, words = about(pdir)
    text = [game_key(w) for w in (name, *words) if w]
    return any(len(k := game_key(g)) >= 3 and any(k in t for t in text) for g in games or [])


def games_known():
    return sorted({g for x in doc().get('items') or [] for g in x.get('games') or []} | set(doc().get('games') or {}))


# ---------------------------------------------------------------- the packet for the helper

def evidence(look, have):
    """What code saw, each with a number the helper can name: {'C1': {'text', 'places': [{'where', 'url', 'day', 'of'}]}}. of: two of the same are one place."""
    out, watch = {}, 'https://www.youtube.com/watch?v='
    fresh = days_since(look.get('day')) <= 14
    for k, p in enumerate(look.get('phrases') or [] if fresh else [], 1):
        out[f'C{k}'] = {'text': f"\"{p['text']}\": {p['people']} people under videos of {p['channels']} channel(s), {day_of(p['day'])}" + (f", first seen {day_of(p['first'])}" if days_since(p.get('first')) > 3 else '') + f". Like: \"{p['like']}\"",
                        'places': [{'where': f"viewers' comments under gaming videos of {p['channels']} channels" if p['channels'] > 1 else f"viewers' comments under a video of {p['channel']}", 'url': watch + p['video'], 'day': p['day'],
                                    'of': 'comments' if p['channels'] > 1 else f"channel {p['channel']}"}]}
    for k, x in enumerate((look.get('used') or [])[:45] if fresh else [], 1):
        out[f'V{k}'] = {'text': f"\"{x['words']}\"" + (f" ({x['name']})" if x['name'] and x['name'].lower() != x['words'].lower() else '') + f", {x['kind'].replace('_', ' ')}, {x['moment'].replace('_', ' ')}, {day_of(x['day'])}"
                        + (f", {len(x['videos'])} videos of {len(x['channels'])} channel(s)" if len(x['videos']) > 1 else '') + (f"; before it: {x['before']}" if x['before'] else ''),
                        'places': [{'where': f'a new gaming video of {c}', 'url': watch + x['video'], 'day': x['day'], 'of': f'channel {c}'} for c in x['channels'][:3]]}
    for k, x in enumerate(look.get('sounds') or [] if fresh else [], 1):
        out[f'S{k}'] = {'text': f"{x['text']}: number {x['rank']}" + (' (new in the list)' if x.get('new') else f" (was {x['was']})" if x.get('was') and x['was'] != x['rank'] else ''),
                        'places': [{'where': 'the list of the sounds played most in India', 'url': x['page'], 'day': x['day'], 'of': 'sounds'}]}
    for k, x in enumerate(look.get('searched') or [] if fresh else [], 1):
        out[f'F{k}'] = {'text': f"{x['text']} ({day_of(x['day'])}): {' / '.join(x['news'])}", 'places': [{'where': 'the most searched things of the day in India', 'url': x['url'], 'day': x['day'], 'of': 'searches'}]}
    n = 0
    for t in (load_json(fun.home() / 'popular.json', {}) or {}).get('things') or []:       # (found by an earlier helper for the library: names and pages, nobody wrote down yet how it is used)
        places = [s for s in t.get('seen') or [] if days_since(s.get('day')) <= RISING_DAYS]
        if len(places) >= PLACES and not any(is_it(t, x) for x in have):
            n += 1
            out[f'P{n}'] = {'text': f"{t['name']}" + (f" \"{t['words']}\"" if t.get('words') and t['words'].lower() != t['name'].lower() else '') + f": {t['what']} ({'; '.join(day_of(s['day']) for s in places)})",
                            'places': [{**s, 'of': fs.place_of(s)[0]} for s in places], 'clip': {k: t[k] for k in ('kind', 'words', 'what', 'feeling', 's', 'search', 'tags') if k in t}}
    return out


def _where(name):
    return f'output/trend-scout/{name}' if OUTPUT == ROOT / 'output' else (home() / name).resolve().as_posix()


def packet(pdir=None, only_game=False):
    """Writes input.txt and evidence.json. -> how the helper is told the input"""
    d, have, look = home(), items(), funlook.doc()
    d.mkdir(parents=True, exist_ok=True)
    if (d / 'found.json').exists():
        (d / 'found.json').replace(d / 'found-before.json')
    ev = {} if only_game else evidence(look, have)
    name, words = about(pdir) if pdir else ('', [])
    day = today()
    pages = GAME_PAGES if only_game else PAGES
    L = [f'WHAT DO PEOPLE IN INDIA LAUGH ABOUT NOW? Today is {day.isoformat()}. A day before {(day - datetime.timedelta(days=RISING_DAYS)).isoformat()} is too old for "rising".',
         f'LIMIT: at most {pages} searches and pages together. ' + ('ONLY this game: what happened to it lately and what players joke about it (kind "news", or its own phrases). At most 5 things; the rest is known.' if only_game else
                                                                    'Stop earlier when you have about 25 sure things. What code saw below is half of the work already.'),
         'THE VIDEO THIS IS FOR: ' + (f'the game {name}. ' if name else '') + ('; '.join(f'"{w[:160]}"' for w in words[:5]) if words else 'any funny Hindi or Hinglish gaming video'),
         f"\"moments\" are from: {', '.join(moments())}", f"\"feeling\" (in \"clip\") is one of: {', '.join(fun.FEELINGS)}"]
    titles = [f"{v['title'][:80]} ({day_of(v['day'])})" for v in look.get('videos') or []] if not only_game else []
    if titles:
        L.append('NEW GAMING VIDEOS (their titles): ' + '; '.join(titles[:30]))
    for letter, head in (('C', 'WHAT SEVERAL VIEWERS WRITE under them (names of games and players among it are no jokes: leave those out)'), ('V', "WHAT THEIR EDITORS PUT IN (a machine's list: the words are mostly right, the names often not)"),
                         ('S', 'SOUNDS PLAYED MOST in India today'), ('F', 'SEARCHED MOST in India today, about games'),
                         ('P', 'FOUND BY AN EARLIER HELPER, two dated places each: read already, no page needed; only "how", "since" and "state" are missing')):
        rows = [f"  {k} {x['text']}" for k, x in ev.items() if k[0] == letter]
        if rows:
            L += [head + ':', *rows]
    if not only_game and (jokes := look.get('liked')) and days_since(look.get('day')) <= 14:
        L += ['COMMENTS PEOPLE LIKED MOST (how they joke now; one person each, so no place by itself):', *[f"  \"{x['text']}\" ({x['likes']} likes)" for x in jokes]]
    if guessed := [x for x in have if x.get('waits') == GUESSED and x['state'] != 'old'] if not only_game else []:
        L += ['HOW THESE ARE USED IS ONLY GUESSED, so nobody may use them yet. When a page or a line tells you: {"again": "N3", "how": "...", "seen": [that page]}:', *[f"  {x['id']} {x['name']}: {x['how'][:140]}" for x in guessed]]
    if have:
        L.append('ON THE LIST ALREADY (only when you see one again on your way: {"again": "N3", "seen": [...], "state": "..."}; never look for them): '
                 + '; '.join(f"{x['id']} {x['name']} ({x['state']}, last seen {day_of(last_of(x))})" for x in have))
    out = home() / 'found.json'
    L.append(f'WRITE {out if OUTPUT != ROOT / "output" else _where("found.json")}')
    (d / 'input.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
    save_json(d / 'evidence.json', {'day': day.isoformat(), 'at': datetime.datetime.now().isoformat(timespec='seconds'), 'for': Path(pdir).name if pdir else None, 'game': name, 'only_game': only_game, 'saw': ev})
    return _where('input.txt')


def waiting():
    """A packet that is out and not answered yet (the last hours)."""
    e = load_json(home() / 'evidence.json', {}) or {}
    try:
        return bool(e) and not e.get('taken') and datetime.datetime.now() - datetime.datetime.fromisoformat(e['at']) < datetime.timedelta(hours=WAIT_H)
    except (KeyError, ValueError):
        return False


def needed(pdir=None):
    """'all', 'game' (the list is fresh, this game's news are not in it) or None."""
    d = doc()
    if days_since(d.get('day')) >= float(settings().get('fun_now_days', 7)):
        return 'all'
    if pdir and days_since(d.get('day')) >= 1:
        name, words = about(pdir)
        if (name or words) and not is_about([g for g, day in (d.get('games') or {}).items() if days_since(day) <= OLD_DAYS], pdir):
            return 'game'
    return None


def ask(pdir=None, always=False, shelf_only=False):
    """The line that has the helper started, when a fresh list is needed. Before a stream's edit, and when a first gaming library begins (EK-049). -> [lines]"""
    if not (allowed() or shelf_only) or os.environ.get('EDITKARO_LIBRARY') == 'off' and funlib.is_main():      # (a test never writes into his output)
        return []
    if (home() / 'found.json').exists() and waiting():
        return ['-> the trend scout has answered: python run.py fun --popular']
    if waiting() and not always:
        return [f'   (the editkaro-trend-scout helper is asked already: "Input: {_where("input.txt")}"; when it is done: python run.py fun --popular. Nothing waits for it)']
    want = 'all' if always or shelf_only else needed(pdir)
    if not want:
        return []
    if want == 'all' and funlook.running() and not always:
        return ['   (what viewers write and editors use now is being read beside this; the trend scout is asked for in the next step)']
    f = packet(pdir, want == 'game')
    return [f'WHAT PEOPLE LAUGH ABOUT NOW: start one editkaro-trend-scout helper beside the edit ("Input: {f}"), then python run.py fun --popular. Nothing waits for it. No web search here: leave it out.']


# ---------------------------------------------------------------- the check of its answer

DATE = r'(\d{4}-\d\d-\d\d)'
PUBLISHED = (rf'"datePublished"\s*:\s*"{DATE}', rf'(?:property|name|itemprop)="(?:article:published_time|datePublished|publish-date|og:published_time)"[^>]*content="{DATE}', rf'content="{DATE}[^"]*"[^>]*(?:property|name|itemprop)="(?:article:published_time|datePublished)"',
             rf'"(?:uploadDate|dateCreated)"\s*:\s*"{DATE}', rf'<time[^>]*datetime="{DATE}')
CHANGED = (rf'"dateModified"\s*:\s*"{DATE}', rf'(?:property|name|itemprop)="(?:article:modified_time|dateModified|og:updated_time)"[^>]*content="{DATE}')


def dates(page):
    """(the day a page says it was published, the day it was changed), None where it says nothing."""
    def first(some):
        return next((m[1] for p in some if (m := re.search(p, page, re.I)) and days_since(m[1]) < 10 ** 5), None)
    a, b = first(PUBLISHED), first(CHANGED)
    return a or b, max(a or '', b or '') or None


def open_page(url, read=None):
    """('ok', the page) | ('gone', why) | ('shut', why: the site lets no program in; nothing is known)"""
    from . import funfetch
    try:
        return 'ok', (read or funfetch.read)(url, timeout=15, most=6).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return ('gone' if e.code in (404, 410) else 'shut'), str(e.code)
    except Exception as e:
        return 'shut', f'{type(e).__name__}: {str(e)[:60]}'


def names_it(x, page):
    """Does the page speak of it? None = it has too little text to tell. Tried with 18 things and their 35 pages (29 Dec 2026): 35 of 41 right pairs
    are seen (the others are Hindi pages that call it something else), and 6 % of the wrong ones: so one place of a thing has to name it, not every one."""
    from .unclear import is_ordinary
    text = re.sub(r'<(script|style)\b.*?</\1>|<[^>]+>', ' ', page, flags=re.S | re.I)
    got = fs.keys(html.unescape(text))
    if len(got) < 150:
        return None
    line, there = ''.join(got), set(got)
    for w in (x.get('words'), re.sub(r'\(.*?\)', '', str(x.get('name') or ''))):
        ks = fs.keys(w or '')
        if ks and (''.join(ks) in line or len(ks) > 3 and any(''.join(ks[i:i + 3]) in line for i in range(len(ks) - 2)) or len(ks) in (2, 3) and all(k in there for k in ks)):
            return True
    rare = {fs.key(w) for f in ('name', 'words') for w in re.split(r'[^\w]+', str(x.get(f) or '')) if w and not is_ordinary(w)}
    return any(len(k) >= 5 and k in there for k in rare)


def places_of(x, saw, pages):
    """Where it was seen, with each page's own date. -> ([place], [what is wrong with a place])"""
    out, wrong = [], []
    for s in x.get('seen') or []:
        if not isinstance(s, dict):
            continue
        if s.get('from'):
            e = saw.get(str(s['from']).strip())
            out += [dict(p) for p in e['places']] if e else []
            wrong += [] if e else [f"there is no {s['from']}"]
            continue
        url, day = str(s.get('url') or ''), str(s.get('day') or '')[:10]
        host = fs.place_of(s)[0]
        if not host or not url.startswith('http') or not 0 <= days_since(day) < 10 ** 5:
            wrong.append('a place without an address or a day')
            continue
        how, page = pages.get(url) or ('shut', '')
        if how == 'gone':
            wrong.append(f'{host}: no such page')
            continue
        p = {'where': clean(s.get('where') or host, 90), 'url': url, 'day': day, 'of': host}
        if how == 'ok':
            if names_it(x, page) is False:
                p['unnamed'] = True
            a, b = dates(page)
            if a and not (days_since(b) - 1 <= days_since(day) <= days_since(a) + 1) and 0 <= days_since(a) < 10 ** 5:
                p.update(day=a, said=day)                    # (the page's own date counts, not the helper's)
        else:
            p['shut'] = True
        out.append(p)
    return out, wrong


def apart(places):
    """How many of them have nothing to do with each other."""
    return len({p['of'] for p in places})


def checked(answer, saw, shelf=(), read=None):
    """The helper's answer, checked. -> (the good ones, [(again: an id, its places, its state, how it is used when that was only guessed before)], [(name, why not)])"""
    rows = [x for x in (answer.get('items') if isinstance(answer, dict) else answer) or [] if isinstance(x, dict)]
    urls = sorted({str(s.get('url')) for x in rows for s in x.get('seen') or [] if isinstance(s, dict) and str(s.get('url') or '').startswith('http') and not s.get('from')})
    with ThreadPoolExecutor(6) as ex:
        pages = dict(zip(urls, ex.map(lambda u: open_page(u, read), urls)))
    good, again, bad, known = [], [], [], set(moments())
    for x in rows:
        if x.get('again'):
            old = by_id(x['again'])
            places, _ = places_of({**(old or {}), 'seen': x.get('seen')}, saw, pages)
            if old and (places or x.get('state') == 'old'):
                how = clean(x.get('how') or '', 320) if places and not x.get('guessed') and not all(p.get('unnamed') for p in places) else ''
                again.append((old['id'], places, x.get('state') if x.get('state') in STATES else None, how if len(how) >= 15 else ''))
            continue
        name = clean(x.get('name') or '', 60)
        if not name:
            continue
        places, wrong = places_of(x, saw, pages)
        last = max((p['day'] for p in places), default='')
        marks = {str(t).lower() for t in x.get('tags') or []} | {str(t).lower() for t in (x.get('clip') or {}).get('tags') or []}
        why = (f"\"kind\" must be one of {', '.join(KINDS)}" if x.get('kind') not in KINDS else 'how it is used is missing' if len(clean(x.get('how') or '')) < 15
               else f"seen in {apart(places)} place(s), not in {PLACES}" + (f" ({'; '.join(dict.fromkeys(wrong))})" if wrong else '') if apart(places) < PLACES
               else 'no page of it names it' if all(p.get('unnamed') for p in places)
               else f'EditKaro adds nothing like that ({", ".join(sorted(marks & NEVER))})' if marks & NEVER else 'there twice' if any(is_it(x, y) for y in good) else '')
        if why:
            bad.append((name, why))
            continue
        since = str(x.get('since') or '')[:10]
        first = min(p['day'] for p in places)
        since = since if days_since(since) < 10 ** 5 and since <= first else first
        waits = GUESSED if x.get('guessed') else clean(x.get('waits') or '', 120)
        new = {'name': name, 'kind': x['kind'], 'words': clean(x.get('words') or '', 120), 'how': clean(x['how'], 320), 'state': x.get('state') if x.get('state') in STATES else 'everywhere', 'since': since,
               'moments': [m for m in x.get('moments') or [] if m in known][:5], 'games': [clean(g, 40) for g in x.get('games') or []][:4], 'seen': sorted(places, key=lambda p: p['day'])[-5:]}
        new.update({'about': True} if since < first else {}, **({'waits': waits} if waits else {}))           # (a day before every page and line that was read: somebody's word only)
        if new['state'] == 'rising' and (days_since(since) > RISING_DAYS or days_since(last) > OLD_DAYS):
            new['state'] = 'everywhere'
        if it := next((r['id'] for r in shelf if is_it(new, r)), None):
            new['item'] = it
        good.append(new)
        if len(good) == MOST:
            break
    return good, again, bad


def merged(old, good, again, day):
    """The list with what was found now. Nothing leaves it: what is old stays, as old."""
    out = [dict(x) for x in old]

    def seen(a, b):
        rows = {(p['url'], p['day']): p for p in [*a, *b]}
        return sorted(rows.values(), key=lambda p: p['day'])[-6:]
    for k, places, state, how in again:
        x = next(y for y in out if y['id'] == k)
        x.update(seen=seen(x['seen'], places), **({'state': state} if state else {}))
        if how and x.get('waits') == GUESSED:
            x.update(how=how)
            x.pop('waits')
    n = max([int(x['id'][1:]) for x in out if re.fullmatch(r'N\d+', x['id'])], default=0)
    for g in good:
        x = next((y for y in out if is_it(g, y)), None)
        if x:
            about = (x if x['since'] <= g['since'] else g).get('about')
            sure = {k: x[k] for k in ('how', 'moments')} if g.get('waits') == GUESSED and not x.get('waits') else {}        # (what was read stays over what is guessed)
            both = {**x, **g, **sure, 'since': min(x['since'], g['since']), 'seen': seen(x['seen'], g['seen']), 'about': about, 'waits': None if sure else x.get('waits') if x.get('waits') not in (None, GUESSED) else g.get('waits')}
            x.clear()
            x.update({k: v for k, v in both.items() if v is not None})
        else:
            n += 1
            out.append({'id': f'N{n}', 'added': day, **g})
    return out


def clips_of(rows, good, saw):
    """The things to fetch among the good ones that the library doesn't have: what the helper wrote about the clip, over what an earlier helper wrote."""
    out, want = [], {g['name']: g for g in good if not g.get('item') and g.get('waits') in (None, GUESSED)}       # (a clip shows itself, however people use it)
    for x in rows:
        g = want.pop(clean(x.get('name') or '', 60), None) if not x.get('again') else None
        if not g:
            continue
        before = next((c for s in x.get('seen') or [] if isinstance(s, dict) and (c := (saw.get(str(s.get('from'))) or {}).get('clip'))), {})
        clip = {**before, **(x['clip'] if isinstance(x.get('clip'), dict) else {})}
        if clip:
            out.append({'words': g['words'], **clip, 'name': g['name'], 'moments': g['moments'], 'seen': g['seen']})
    return out


def take(say=print, read=None):
    """The helper's answer: checked, into the list; its clips and sounds to the library's list of things to fetch. -> (new on the list, to fetch)"""
    from . import funfill
    d = home()
    try:
        got, e = load_json(d / 'found.json', None), load_json(d / 'evidence.json', {}) or {}
    except ValueError as err:                                # (a comma too many: a second to mend, a whole search to do again)
        say(f'{_where("found.json")} is no good JSON ({err}): mend that place, then this again')
        return 0, 0
    if got is None:
        say(f'nothing written yet: {_where("found.json")}')
        return 0, 0
    got = got if isinstance(got, dict) else {'items': got}
    day, saw = today().isoformat(), e.get('saw') or {}
    good, again, bad = checked(got, saw, [r for r in funlib.rows() if not r.get('gone') and r['kind'] != 'music'], read)
    if allowed():
        old = doc()
        games = {**(old.get('games') or {}), **({clean(g, 40): day} if (g := got.get('game') or e.get('game')) else {})}
        fun.home().mkdir(parents=True, exist_ok=True)
        save_json(file_(), {'day': old.get('day') or day if e.get('only_game') else day, 'games': games, 'items': merged(old.get('items') or [], good, again, day), 'left': [list(b) for b in bad]})
        seen_again(funlook.doc())
    fetch = funfill.take_clips(clips_of([x for x in got.get('items') or [] if isinstance(x, dict)], good, saw), say)
    (d / 'found.json').replace(d / 'found-taken.json')
    save_json(d / 'evidence.json', {**e, 'taken': day})
    waits = sum(bool(g.get('waits')) for g in good)
    say(f"-> {len(good)} things people laugh about now" + (f' ({waits} of them wait: python run.py fun --now says why)' if waits else '') + (f', {len(again)} seen again' if again else '') + (f'; {fetch} clips or sounds to look for' if fetch else '')
        + (f"; left out: {'; '.join(f'{n} ({w})' for n, w in bad[:12])}" if bad else ''))
    return len(good), fetch


def seen_again(look):
    """The weekly look saw things of the list again: their last day moves on. -> how many"""
    d, n = doc(), 0
    if not d.get('items') or not look:
        return 0
    saw = []                                                 # [(the place, what it says as it sounds)]
    ev, rows = evidence(look, d['items']), {'C': look.get('phrases'), 'V': look.get('used'), 'S': look.get('sounds')}
    for k, x in ev.items():
        if k[0] in rows:
            r = rows[k[0]][int(k[1:]) - 1]
            saw.append((x['places'][0], [t for w in (r.get('text'), r.get('words'), r.get('name')) if (t := ''.join(fs.keys(w or '')))]))
    for x in d['items']:
        mine = [t for w in (x.get('words'), x.get('name')) if len(t := ''.join(fs.keys(w or ''))) >= 6]
        new = [p for p, texts in saw if p['day'] and p['day'] > last_of(x) and any(same(m, t) or len(m) >= 8 and m in t for m in mine for t in texts)]
        if new:
            x['seen'] = [*x['seen'], max(new, key=lambda p: p['day'])][-6:]
            n += 1
    if n:
        save_json(file_(), d)
    return n


# ---------------------------------------------------------------- what the editor and the storyboard read

def fresh_days():
    return days_since(doc().get('day'))


def lines(pdir):
    """The block of polish-input.txt; [] without a list, or when it is switched off."""
    if not allowed():
        return []
    rows = items()
    now = [x for x in rows if x['state'] != 'old' and not x.get('waits') and not (x['kind'] == 'news' and x.get('games') and not is_about(x['games'], pdir))]
    if not now:
        return []
    now.sort(key=lambda x: (not (x.get('games') and is_about(x['games'], pdir)), x['state'] != 'rising', -int(last_of(x).replace('-', '') or 0)))
    L = [f"WHAT PEOPLE LAUGH ABOUT NOW (looked up {day_of(doc().get('day'))}). Only where the moment fits; none is fine; an old one is never told as if it were new. No number to reach: a video without one is as good. "
         'Used in a joke, a label, a title or a meme: write "now": "N3" at that entry, and its "why" says why it fits THIS moment (the storyboard shows it). Use it as people do ("how"), in his voice, never explained.']
    for x in now[:OFFER]:
        L.append(f"  {x['id']} {x['name']}" + (f" \"{x['words']}\"" if x.get('words') and x['words'].lower() != x['name'].lower() else '') + f" ({x['kind']}, {x['state']}, seen since {since_of(x)}"
                 + (f"; {', '.join(x['games'])}" if x.get('games') else '') + f"): {x['how']}" + (f" [{', '.join(x['moments'])}]" if x.get('moments') else '') + (f" -> on the shelf: {x['item']}" if x.get('item') else ''))
    old = [x['name'] for x in sorted((x for x in rows if x['state'] == 'old'), key=last_of, reverse=True)][:12]
    if old:
        L.append(f"  OLD BY NOW (leave them, or use one knowingly as an old one): {'; '.join(old)}")
    return L


def check(jobs):
    """`polish --check`: what a trend in this video needs. -> (problems, notes)"""
    used, problems, notes = [j for j in jobs if j.get('now')], [], []
    rows = {x['id']: x for x in items()} if used or (allowed() and file_().exists()) else {}
    for j in used:
        x = rows.get(str(j['now']))
        if not x:
            problems.append(f"{j['id']}: \"now\": \"{j['now']}\" is not on the list (python run.py fun --now)")
        elif x.get('waits'):
            problems.append(f"{j['id']}: \"{x['name']}\" waits and may not be used yet: {x['waits']}")
        elif len(str(j.get('why') or '').strip()) < 10:
            problems.append(f"{j['id']}: \"why\": why does \"{x['name']}\" fit this moment? (the storyboard shows it; no good reason = no trend there)")
        elif x['state'] == 'old':
            notes.append(f"{j['id']}: \"{x['name']}\" is old by now (last seen {day_of(last_of(x))}): fine as an old friend, never as news")
    for j in jobs:
        text = ''.join(fs.keys(j.get('text') or ''))
        if j.get('now') or len(text) < 6:
            continue
        if x := next((x for x in rows.values() if x['state'] == 'old' and len(s := sound(x)) >= 6 and s in text), None):
            notes.append(f"{j['id']}: \"{x['name']}\" is old by now (last seen {day_of(last_of(x))})")
    return problems, notes


def for_story(jobs):
    """{the entry: {'t', 'what', 'say': what the storyboard says of its trend}}"""
    out = {}
    for j in jobs:
        if j.get('now') and (x := by_id(j['now'])):
            out[j['id']] = {'t': j['t'], 'what': j.get('text') or j.get('item') or j['kind'],
                            'say': f"{'An old joke by now' if x['state'] == 'old' else 'People laugh about this now'}: \"{x['name']}\", seen since {since_of(x)}. Why here: {str(j.get('why') or '').strip()}"}
    return out


def show(say=print):
    """`fun --now`"""
    d, rows = doc(), items()
    if not allowed():
        say('switched off (settings.json "fun_now": false)')
    if not rows:
        say('nothing looked up yet. It comes before your next stream is edited, or now: python run.py fun --now --ask')
        return 0
    ready, waits = [x for x in rows if not x.get('waits') or x['state'] == 'old'], [x for x in rows if x.get('waits') and x['state'] != 'old']
    count = {s: [x for x in ready if x['state'] == s] for s in STATES}
    say(f"WHAT PEOPLE LAUGH ABOUT NOW (looked up {day_of(d.get('day'))}, {fresh_days()} day(s) ago): {len(rows)} things, {len(count['rising'])} rising, {len(count['everywhere'])} everywhere, {len(count['old'])} old by now"
        + (f', {len(waits)} wait' if waits else ''))
    for head, some in (('RISING', count['rising']), ('EVERYWHERE', count['everywhere']), ('OLD BY NOW (never told as if it were new)', count['old']), ('WAITING (the editor does not get these)', waits)):
        if some:
            say(head)
        for x in sorted(some, key=last_of, reverse=True):
            say(f"  {x['id']} {x['name']}" + (f" \"{x['words']}\"" if x.get('words') and x['words'].lower() != x['name'].lower() else '') + f" · {x['kind']}" + (f" about {', '.join(x['games'])}" if x.get('games') else '')
                + f" · seen since {since_of(x)}" + (f" · in your library: {x['item']}" if x.get('item') else ''))
            if x.get('waits') and x['state'] != 'old':
                say(f"     waits: {x['waits']}")
            say(f"     how: {x['how']}")
            say('     seen: ' + '; '.join(f"{p['where']} ({day_of(p['day'])})" for p in x['seen'][-4:]))
    if line := funlook.doc().get('line'):
        say(f"the last look at channels and lists ({day_of(funlook.doc().get('day'))}): {line}")
    return len(rows)


def command(a):
    """`run.py fun --now ...`"""
    def say(x):
        print(x if x.startswith(('->', 'WHAT', ' ')) else '   ' + x, flush=True)
    if a.look:
        print('-> ' + funlook.look(a.again, say))
        from . import funreplay
        if funreplay.due():                                  # (phase 3: a few curves and videos more, once a week)
            print('-> ' + funreplay.collect(say=say))
        return
    if a.ask:
        from .common import project_dir
        print('\n'.join(ask(project_dir(a.project) if a.project else None, always=True)) or 'switched off (settings.json "fun_now": false)')
        return
    if (home() / 'found.json').exists() and waiting():
        take(say)
    show(lambda x: print(x, flush=True))
