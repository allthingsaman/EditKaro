"""EK-049 The first set of memes, sounds and music: from a list of names to files that are really the thing.

The list (data/fun_starter.json) says what a thing is called, the words said in it, what to search for and about how long it is. It has no file,
no address and nobody's site in it: every user's own computer finds the clips by itself. This file knows how: which search result to try first, whether
the words are really said in what came (and where, so that only that piece is played), what is taken, what needs one look, and what is left.

It knows nothing of EditKaro: whoever uses it hands over the doing (`Tools`: search, fetch, listen, put away). EditKaro's own are in funfill.py;
ClipKaro may carry a copy of this file with the list.

    run(things, state, tools)      every thing that isn't there yet, a few at a time; state is a plain dict, kept after every step
    popular(answers, today, have)  what a helper with web search found to be popular now: only what was seen in two places, in the last 60 days
"""
import datetime
import json
import math
import re
import urllib.parse
from difflib import SequenceMatcher
from pathlib import Path

ROUNDS = 3                    # so many search results of one thing are fetched, at most
BATCH = 12                    # things fetched before they are listened to together: the first ones are there after a few minutes
LONGEST_S = 75.0              # a longer result is no clip of a meme
SHORT_LINE_S = 0.8                 # a film line may be this short
SURE, MAYBE = 0.74, 0.56      # how much of the line is heard (measured on 220 known clips: docs/research.md)
TITLE, CLEAR_TITLE = 0.7, 0.85     # so much of its name stands in the result's title (clear: words that were half heard are believed)
SEEN_DAYS = 60                # popular "now": seen in the last ... days
SEEN_PLACES = 2               # ... in so many places that have nothing to do with each other
POPULAR_MOST = 25
TRIES = 3                     # a thing nobody could find is looked for in so many first sets and weekly looks, then left
KINDS = ('meme', 'sound', 'music')
OTHERS = re.compile(r'\b(compilation|reaction|react|tutorial|how to|remix|mashup|cover|spam|\d+ ?hours?|1 ?hour|variations?|variants?|part ?\d|minecraft|roblox|animation|animated|parody|explained|'
                    r'behind the scenes|full (?:movie|episode|video|song)|status|lyrics?|karaoke|every word|in different|recreated?|unboxing|gameplay|(?:funny|comedy) video|free ?fire|bgmi|pubg|gta ?(?:v|5|online|rp)|vlog|top \d+|best of|ringtone|\d+\+? (?:\w+ )?(?:sound effects|memes))\b', re.I)
GOOD = re.compile(r'\b(template|meme|green ?screen|sound ?effect|sfx|clip|hd|no copyright|copyright free)\b', re.I)
ONLY_SOUND = re.compile(r'\b(sound ?effects?|sfx|audio)\b', re.I)
SCREEN = re.compile(r'\bgreen ?screen|\bchroma', re.I)
NOISE = {'meme', 'memes', 'template', 'templates', 'sound', 'effect', 'effects', 'video', 'clip', 'green', 'screen', 'the', 'a', 'of', 'and', 'card', 'time', 'tune', 'music'}


class Refused(Exception):
    """A site refuses for now: it is not asked again in this run."""


class Tools:
    """What whoever uses this hands over. Each is a function:
    search(thing, words) -> [{'url', 'title', 's', 'views', 'way'}]     the results of one search ('way': which search it was)
    fetch(thing, hit) -> a file (raises Refused, or any error)
    look(file) -> {'s', 'w', 'h', 'sound', 'card'}                       its length and size; 'card': nothing to see but a sign on a plain card
    hear([(thing, file)]) -> [[words, words ...]]                        what is said in each, words = [{'w', 's', 'e'}]; heard twice (as Hindi, as
                                                                         English): both
    more(thing) -> results of other places, when the search has nothing good (may be left out)
    put(thing, hit, file, cut, facts) -> the id it has in the library    ('cut': (from, to) or None)
    sign(file) -> True when a site's or channel's name lies over it      (may be left out)
    say(text)                                                            one line for the log"""

    def __init__(self, search, fetch, look, hear, put, more=None, sign=None, say=print, keep=None):
        self.search, self.fetch, self.look, self.hear, self.put, self.say = search, fetch, look, hear, put, say
        self.more, self.sign, self.keep = more or (lambda thing: []), sign or (lambda f: False), keep or (lambda state: None)


def load(path):
    """The list: [thing], every kind of thing in turn, so that a set that is half there has some of each."""
    rows = json.loads(Path(path).read_text(encoding='utf-8'))['things']
    piles = [[x for x in rows if x['kind'] == k] for k in KINDS]
    most = max(map(len, piles)) if rows else 0
    return sorted(rows, key=lambda x: next((k + 0.5) / len(p) * most for p in piles for k, y in enumerate(p) if y is x))


# ---------------------------------------------------------------- are these the words?

DEVANAGARI = dict(zip('अआइईउऊऋएऐओऔऑऍकखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळािीुूृेैोौॉॅ',
                      'a a i i u u ri i i u u u i k k g g n c c j j n t t d d n t t d d n p f b b m i r l v s s s h l a i i u u ri i i u u u i'.split()))
SAME = (('chh', 'c'), ('ch', 'c'), ('sh', 's'), ('ph', 'f'), ('kh', 'k'), ('gh', 'g'), ('th', 't'), ('dh', 'd'), ('bh', 'b'), ('jh', 'j'), ('ck', 'k'), ('q', 'k'), ('w', 'v'), ('z', 'j'), ('x', 'ks'),
        ('ee', 'i'), ('ai', 'i'), ('ei', 'i'), ('ey', 'i'), ('ay', 'i'), ('y', 'i'), ('e', 'i'), ('oo', 'u'), ('au', 'u'), ('ou', 'u'), ('o', 'u'))


def key(word):
    """How a word sounds, whoever spelled it: "zyada", "jyaada" and "ज़्यादा" are the same word."""
    t = ''.join(DEVANAGARI.get(c, c) for c in str(word).lower())
    t = re.sub(r'[^a-z0-9]', '', t)
    for a, b in SAME:
        t = t.replace(a, b)
    return re.sub(r'(.)\1+', r'\1', t)


def keys(text):
    return [k for w in re.split(r'[\s\-_/|]+', str(text)) if (k := key(w))]


def alike(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def heard_in(words, heard):
    """How much of the line is said in what was heard, and where: (0 to 1, from, to). heard: [{'w', 's', 'e'}]"""
    want, got = keys(words), [(k, x) for x in heard for k in keys(x['w'])]
    line, best = ''.join(want), (0.0, None, None)
    if not line or not got:
        return best
    n = len(want)
    for size in range(max(1, n - max(1, n // 3)), n + max(2, n // 3) + 1):
        for i in range(max(1, len(got) - size + 1)):
            part = got[i:i + size]
            r = alike(line, ''.join(k for k, _ in part))
            if r > best[0] + 0.001:
                best = (r, part[0][1]['s'], part[-1][1]['e'])
    if len(line) < 5 and best[0] < 0.85:                   # (a word of three letters is easily "nearly" said)
        best = (best[0] * 0.6, *best[1:])
    return best


def title_fit(thing, title):
    """How much of its name (or of what was searched for: the name others gave it) stands in the title: 0 to 1."""
    have = keys(title)
    joined = ''.join(have)

    def share(text):
        ws = [key(w) for w in re.split(r'[\s\-_/|]+', text.lower()) if w and w not in NOISE]
        ws = [w for w in ws if w]
        return sum(1.0 if w in have or (len(w) > 3 and w in joined) else 0.8 if any(alike(w, h) >= 0.8 for h in have if len(h) > 2) else 0.0 for w in ws) / len(ws) if ws else 0.0
    return max([share(t) for t in (thing.get('title'), thing.get('words'), thing['name'], *(thing.get('search') or [])) if t] or [0.0])


# ---------------------------------------------------------------- which result first

def rank(thing, hits):
    """The search results worth fetching, the best first."""
    s, out = float(thing.get('s') or 3), []
    for k, h in enumerate(hits):
        dur = float(h.get('s') or 0)
        if dur and (abs(dur - s) > 4 if thing['kind'] == 'music' else dur > LONGEST_S or dur < 0.45 * s):
            continue
        fit = title_fit(thing, h.get('title') or '')
        if fit < 0.34:
            continue
        p = 2.0 * fit - 0.02 * k
        p += 0.2 if not dur else 1.0 if dur <= s + 5 else 0.7 if dur <= 20 else 0.1
        p += 0.25 * bool(GOOD.search(h.get('title') or '')) - 1.2 * bool(OTHERS.search(h.get('title') or ''))
        p += 0.05 * math.log10(1 + float(h.get('views') or 0))
        if thing['kind'] == 'meme':                             # (a thing that lies over the game needs its green back)
            green = bool(SCREEN.search(h.get('title') or ''))
            p += (0.8 * green if thing.get('over') else -0.4 * green) - 0.8 * bool(ONLY_SOUND.search(h.get('title') or ''))
        out.append((p, {**h, 'fit': round(fit, 2)}))
    return [h for _, h in sorted(out, key=lambda x: -x[0])]


# ---------------------------------------------------------------- is it the thing?

def piece(thing, facts, a, b):
    """The seconds of a clip to play: the line with a little air, or all of it when it is short anyway."""
    dur, s = float(facts['s']), float(thing.get('s') or 3)
    if dur <= s + 1.2:
        return None
    if a is None:
        return (0.0, round(min(dur, s + 1.0), 2))
    before = max(0.35, min(1.2, (s - (b - a)) / 2))
    start = max(0.0, a - before)
    end = min(dur, max(b + 0.45, start + min(s, b - a + 2.0)), start + 7.0)
    return None if start < 0.25 and end > dur - 0.25 else (round(start, 2), round(end, 2))


def rival(thing, heard, things):
    """The other thing of the list that these words belong to: "khatam ho gaya" is said in two of them. -> its name, or None"""
    if not thing.get('words') or not heard:
        return None
    mine, line = max(heard_in(thing['words'], h)[0] for h in heard), len(''.join(keys(thing['words'])))
    for t in things:
        if t['id'] != thing['id'] and t.get('words') and len(''.join(keys(t['words']))) > line + 3 and max(heard_in(t['words'], h)[0] for h in heard) >= max(SURE, mine - 0.06):
            return t['name']
    return None


def check(thing, hit, facts, heard):
    """heard: what each listening gave, [[{'w', 's', 'e'}]]. -> ('right' | 'look' | 'wrong', why, the seconds to play or None)"""
    dur, fit = float(facts.get('s') or 0), float(hit.get('fit') or 0)
    if not dur:
        return 'wrong', 'it can not be read', None
    if thing['kind'] == 'music':
        return ('right', 'the title and the length', None) if fit >= TITLE and abs(dur - float(thing['s'])) <= 4 else ('wrong', f'{dur:.0f} s long, not {thing["s"]:.0f}', None)
    least = 0.45 * float(thing.get('s') or 1)
    if dur > LONGEST_S or dur < (min(least, SHORT_LINE_S) if thing['kind'] == 'meme' and thing.get('words') else least):      # (a line can be said in a second: its words are heard below)
        return 'wrong', f'{dur:.1f} s long', None
    if thing['kind'] == 'sound' and not facts.get('sound'):
        return 'wrong', 'no sound in it', None
    if thing['kind'] == 'meme' and facts.get('card'):
        return 'wrong', 'only its sound, with a sign on a white card', None
    if thing.get('words'):
        r, a, b = max((heard_in(thing['words'], h) for h in heard), key=lambda x: x[0], default=(0.0, None, None))
        cut, more = piece(thing, facts, a, b), 0.14 if len(''.join(keys(thing['words']))) < 8 else 0.0      # (a very short line is easily "nearly" said)
        if r >= SURE + more or (r >= MAYBE + more and fit >= CLEAR_TITLE):
            return 'right', f'its words are said in it ({r:.0%})', cut
        if r >= MAYBE + more or fit >= CLEAR_TITLE:
            return 'look', f'the words are not clear ({r:.0%})', cut
        return 'wrong', f'other words ({r:.0%})', None
    if fit < TITLE:
        return 'wrong', 'the title says something else', None
    if thing['kind'] == 'sound':                                # (nobody can see a sound: its name, its length, and nobody who talks over it)
        talk = min((len({key(x['w']) for x in h if len(key(x['w'])) > 2}) for h in heard), default=0)
        return ('wrong', 'somebody talks in it', None) if talk > 4 else ('right', 'the title, the length, nobody talks', piece(thing, facts, None, None))
    return 'look', 'nothing is said in it: one look', piece(thing, facts, None, None)


# ---------------------------------------------------------------- the whole list

def wanted(things, state):
    """The things that are still looked for (also one that waited for a look, and its file is gone)."""
    done = state.get('things') or {}

    def open_(x):
        return x.get('is') not in ('there', 'no') and not (x.get('is') == 'look' and Path(x.get('file') or '-').exists()) and x.get('tries', 0) < TRIES
    return [t for t in things if open_(done.get(t['id'], {}))]


def results(thing, tools, closed, not_=()):
    """Every search of a thing until there is something worth fetching: the results, the best first. not_: the ones that were looked at and are
    something else."""
    out, seen = [], set(not_)
    for words in thing['search']:
        try:
            got = tools.search(thing, words) if 'search' not in closed else []
        except Refused:
            closed.add('search')
            got = []
        out += [h for h in rank(thing, got) if h['url'] not in seen]
        seen |= {h['url'] for h in out}
        if sum(h['fit'] >= TITLE for h in out) >= 2:
            break
    if not any(h['fit'] >= TITLE for h in out):
        out += [h for h in rank(thing, tools.more(thing)) if h['url'] not in seen]
    return sorted(out, key=lambda h: h['fit'] < TITLE)


def run(things, state, tools, rounds=ROUNDS, batch=BATCH, stop=lambda: False):
    """Finds what isn't there yet. After every handful the state is kept (`tools.keep`), so a run that is stopped goes on later.
    -> {'there', 'look', 'missing'}"""
    book, todo, closed = state.setdefault('things', {}), wanted(things, state), set()
    for i in range(0, len(todo), batch):
        some, plan, maybe = todo[i:i + batch], {}, {}
        for t in some:
            try:
                used = {x['url'] for k, x in book.items() if k != t['id'] and x.get('is') in ('there', 'look')}
                plan[t['id']] = results(t, tools, closed, used | set(book.get(t['id'], {}).get('not') or ()))
            except Exception as e:                              # (one search that fails is one thing less)
                plan[t['id']], book[t['id']] = [], {**book.get(t['id'], {}), 'why': f'{type(e).__name__}: {str(e)[:80]}'}
        open_ = list(some)
        for _ in range(rounds):
            came = []
            for t in open_:
                while plan[t['id']]:
                    h, f = plan[t['id']].pop(0), None
                    if h.get('way') in closed:
                        continue
                    try:
                        f = tools.fetch(t, h)
                        came.append((t, h, f, tools.look(f)))
                        break
                    except Refused:
                        closed.add(h.get('way'))
                        tools.say(f'! {h.get("way") or "one site"} refuses for now: the rest is looked for without it')
                    except Exception as e:
                        if f:                                   # (fetched, and no use at the first look)
                            Path(f).unlink(missing_ok=True)
                        book[t['id']] = {**book.get(t['id'], {}), 'why': f'{type(e).__name__}: {str(e)[:80]}'}
            if not came:
                break
            talk = [c for c in came if c[0]['kind'] != 'music' and c[3].get('sound')]
            said = dict(zip((id(c) for c in talk), tools.hear([(c[0], c[2]) for c in talk]))) if talk else {}
            for c in came:
                t, h, f, facts = c
                what, why, cut = check(t, h, facts, said.get(id(c), []))
                if what == 'right' and t.get('now') and t['kind'] == 'meme':        # (what is popular now is played again by everybody: is it the real one?)
                    what, why = 'look', f'popular now, one look: the real one? {why}'
                sure = what == 'right'
                if sure and t.get('seen_first') and t['kind'] == 'meme':               # (EK-053: a clip with a double meaning is offered only after somebody saw its pictures: nobody under 18 in it)
                    what, why = 'look', f'the words are right; one look at its pictures: nobody under 18 in it? {why}'
                if what != 'wrong' and (other := rival(t, said.get(id(c), []), things)):
                    what, why, cut = 'wrong', f'it is "{other}"', None
                tall = t['kind'] == 'meme' and facts.get('h', 0) > facts.get('w', 1)
                marked = what == 'right' and t['kind'] == 'meme' and bool(tools.sign(f))
                if what == 'right' and not ((tall or marked) and plan[t['id']]):       # (standing up, or with a sign over it: only when nothing else is there)
                    take(t, h, f, cut, facts, book, tools, why, marked=marked)
                    if old := maybe.pop(t['id'], None):
                        Path(old[1]).unlink(missing_ok=True)
                elif what == 'wrong':
                    Path(f).unlink(missing_ok=True)
                    book[t['id']] = {**book.get(t['id'], {}), 'why': why}
                elif (score := sure * 2 + h['fit'] - 0.5 * tall - 0.3 * marked) > maybe.get(t['id'], (0.0,))[0]:
                    if old := maybe.get(t['id']):
                        Path(old[1]).unlink(missing_ok=True)
                    kept = Path(f).with_name(f'{Path(f).stem}-kept{Path(f).suffix}')            # (the next result comes under the same name)
                    Path(f).replace(kept)
                    maybe[t['id']] = (score, kept, h, cut, facts, why, what, marked)
                else:
                    Path(f).unlink(missing_ok=True)
            open_ = [t for t in open_ if book.get(t['id'], {}).get('is') != 'there' and plan[t['id']] and not (t['id'] in maybe and t['kind'] == 'meme' and (not t.get('words') or t.get('seen_first') and maybe[t['id']][0] > 1.5))]
            tools.keep(state)
            if stop() or not open_:
                break
        for t in some:
            if t['id'] in maybe and book.get(t['id'], {}).get('is') != 'there':
                _, f, h, cut, facts, why, what, marked = maybe[t['id']]
                if what == 'right':
                    take(t, h, f, cut, facts, book, tools, why, marked=marked)
                else:
                    book[t['id']] = {'is': 'look', 'file': str(f), 'url': h['url'], 'title': h.get('title'), 'views': h.get('views'), 'fit': h['fit'], 'cut': cut, 'why': why, 'facts': facts}
            if book.get(t['id'], {}).get('is') not in ('there', 'look'):      # (also one that was right, and could not be put away)
                old = book.get(t['id'], {})
                asked = not closed or bool(plan[t['id']])       # (a site that refused is no reason to give a thing up)
                book[t['id']] = {**old, 'is': 'missing', 'tries': old.get('tries', 0) + bool(asked)}
        tools.keep(state)
        n = count(state)
        tools.say(f"{n['there']} there, {n['look']} wait for one look, {n['missing']} not found; {max(0, len(todo) - i - batch)} to go")
        if stop():
            break
    state['closed'] = sorted(x for x in closed if x)
    return count(state)


def take(t, h, f, cut, facts, book, tools, why, marked=False):
    """One thing into the library."""
    try:
        row = tools.put({**t, 'marked': marked}, h, f, cut, facts)
        said_no = {'not': book[t['id']]['not']} if (book.get(t['id']) or {}).get('not') else {}
        book[t['id']] = {'is': 'there', 'row': row, 'url': h['url'], 'title': h.get('title'), 'why': why, **said_no}
    except Exception as e:
        Path(f).unlink(missing_ok=True)
        book[t['id']] = {**book.get(t['id'], {}), 'why': f'{type(e).__name__}: {str(e)[:80]}'}


def answer(things, state, right, wrong, tools):
    """The one look: what is right goes into the library, what is wrong is looked for again. right: {id: (from, to) or None}. -> how many came in"""
    by, book, n = {t['id']: t for t in things}, state.setdefault('things', {}), 0
    for tid, cut in right.items():
        x = book.get(tid) or {}
        if x.get('is') == 'look' and tid in by and Path(x['file']).exists():
            take(by[tid], {'url': x['url'], 'title': x.get('title'), 'views': x.get('views')}, Path(x['file']), cut or x.get('cut'), x['facts'], book, tools, 'looked at')
            n += book[tid].get('is') == 'there'
    for tid in wrong:
        x = book.get(tid) or {}
        if x.get('is') == 'look':
            Path(x['file']).unlink(missing_ok=True)
        if x.get('is') in ('look', 'there') and x.get('url'):      # (one that is in the library already can be wrong too)
            book[tid] = {'is': 'missing', 'tries': x.get('tries', 0) + (x['is'] == 'look'), 'why': 'looked at: something else', 'not': [*x.get('not', []), x['url']]}
    tools.keep(state)
    return n


def count(state):
    got = [x.get('is') for x in (state.get('things') or {}).values()]
    return {k: got.count(k) for k in ('there', 'look', 'missing', 'no')}


# ---------------------------------------------------------------- what is popular now

def place_of(seen):
    """Which place it was seen in: the site, and on a site of many the page's own first part (two channels are two places)."""
    u = urllib.parse.urlparse(str(seen.get('url') or ''))
    host = re.sub(r'^(www|m|in|en)\.', '', u.netloc.lower())
    return host, key(seen.get('where') or '')


def popular(rows, today, have=(), feelings=(), moments=(), need=SEEN_PLACES):
    """What the helper wrote, checked. -> (the things to look for, [(name, why not)])
    Each needs a name, what to search for, and two places with their dates: different ones, none older than 60 days (need=0: somebody checked that already)."""
    good, bad, names = [], [], [''.join(keys(x)) for x in have if x]
    for x in rows if isinstance(rows, list) else []:
        name = str((x or {}).get('name') or '').strip() if isinstance(x, dict) else ''
        if not name:
            continue
        seen, places = [], set()
        for s in x.get('seen') or []:
            try:
                age = (today - datetime.date.fromisoformat(str(s.get('day'))[:10])).days
            except (ValueError, AttributeError):
                continue
            host, where = place_of(s)
            if host and 0 <= age <= SEEN_DAYS and host not in {p[0] for p in places} and where not in {p[1] for p in places}:
                places.add((host, where))
                seen.append({'where': str(s.get('where') or host), 'url': s['url'], 'day': str(s['day'])[:10]})
        search = [str(q).strip() for q in (x.get('search') or []) if str(q).strip()][:3]
        line = ''.join(keys(x.get('words') or name))
        why = ('no search words' if not search else f'seen in {len(seen)} place(s) of the last {SEEN_DAYS} days, not in {need}' if len(seen) < need
               else 'kind must be meme or sound' if x.get('kind') not in ('meme', 'sound') else 'you have it already' if any(alike(line, n) > 0.86 for n in names) else '')
        if why:
            bad.append((name, why))
            continue
        names.append(line)
        good.append({'id': 'now-' + re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:34], 'kind': x['kind'], 'name': name, 'words': str(x.get('words') or '').strip(), 'what': str(x.get('what') or name).strip(),
                     'feeling': x.get('feeling') if x.get('feeling') in feelings or not feelings else 'funny', 'moments': [m for m in x.get('moments') or [] if m in moments or not moments][:4],
                     's': min(8.0, max(0.3, float(x.get('s') or 4))), 'search': search, 'tags': [str(t) for t in x.get('tags') or []][:3], 'now': True, 'seen': seen[:4]})
        if len(good) == POPULAR_MOST:
            break
    return good, bad
