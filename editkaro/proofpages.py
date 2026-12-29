"""The pages of the proof cards (EK-025 phase 2): from a fact's link to the moving page on V2. `python run.py proof` runs this:

    --search           facts without a link: proof/search-input.txt for ONE editkaro-fact-finder helper (one search for all)
    --check            what it found (proof/found.json), checked and kept: never over a link of his
    --make             opens every source, marks the quoted line, compares the numbers, makes the clips
    --quote PR1 "..."  the words to mark, as the page has them          --label PR1 "..."   where a file of his is from
    --show PR1         make it although the numbers differ (only after his yes)
    --plain PR1        the page without a marked line (only after his yes)
    --card PR1         a plain card with the source's name, for a page that can't be shown (only after his yes)

Never made up, never gone around: a page that is blocked or paid is told; words that are not on it are not marked; a number
that is not his is shown to him before anything is made, and his words stay as they are.
EK-031: the search brings up to 3 more pages a fact (`"more"`); one that can't be used is written down (triedpages.py) and the
next one is opened. None works: every page tried is named, with why.
"""
import datetime
import json
import re
from pathlib import Path

from .common import fmt_ts, load_json
from .proof import ID, PAGE_FIELDS, check_source, clear, entry, is_file, load, on, save, show_s, sync, wanted

AT_ONCE = 2                     # pages opened side by side
DEFAULT_S = 6.0                 # a clip's length when its place is not in plan.json yet
MORE_PAGES = 3                  # further pages the search may give for a fact, best first
CLOSE = 0.01                    # numbers this close are the same (rounding); a year must be the same year
OVER = 0.15                     # "more than 500 crore": the source's number may be this much above


# ---------------------------------------------------------------- numbers

UNITS = ((r'lakh\s*crores?|lakh\s*cr|लाख\s*करोड़', 1e12), (r'trillion|tn', 1e12), (r'billion|bn|अरब', 1e9),
         (r'crores?|cr|karod|करोड़', 1e7), (r'million|mn|mio', 1e6), (r'lakhs?|lacs?|लाख', 1e5),
         (r'thousand|hazaa?r|हज़ार|हजार', 1e3), (r'hundred|sau|सौ', 1e2), (r'k(?=\W|$)', 1e3))
UNIT = '|'.join(f'(?P<u{k}>{p})' for k, (p, _) in enumerate(UNITS))
NUMBER = re.compile(r'(?P<cur>₹|\$|€|£|\brs\.?|\binr\b|\busd\b)?\s*(?<!\w)(?<!\d\.)(?P<num>\d[\d,]*(?:\.\d+)?)\s*-?\s*(?:(?:' + UNIT +
                    r')(?![^\W\d_]))?\s*(?P<pct>%|per\s?cent|percent|pratishat|प्रतिशत)?\s*(?P<cur2>rupees?|rupaye|rupay|रुपये|dollars?|euros?|pounds?)?',
                    re.I)
MONEY = {'₹': '₹', 'rs': '₹', 'inr': '₹', 'ru': '₹', 'रु': '₹', '$': '$', 'us': '$', 'do': '$', '€': '€', 'eu': '€', '£': '£', 'po': '£'}
# what a number measures, right after it: (what, the unit in metres, kilos or minutes, its words)
MEASURES = (('length', 1000.0, r'km|kms|kilomet(?:er|re)s?|किलोमीटर|किमी'), ('length', 1609.344, r'miles?|मील'), ('length', 1.0, r'met(?:er|re)s?|मीटर'),
            ('length', 0.3048, r'feet|foot|ft'), ('length', 0.01, r'cm|centimet(?:er|re)s?'), ('weight', 1.0, r'kgs?|kilos?|kilograms?|किलो'),
            ('weight', 1000.0, r'tonnes?|metric tons?'), ('weight', 0.4536, r'lbs?'), ('time', 1.0, r'minutes?|mins?|मिनट'),
            ('time', 60.0, r'hours?|hrs?|ghante|ghanta|घंटे|घंटा'), ('time', 1440.0, r'days?|din|दिन'), ('time', 525960.0, r'years?|saal|साल'))
MEASURE = [(what, size, re.compile(rf'[\s-]*(?:{p})(?![^\W\d_])', re.I)) for what, size, p in MEASURES]
WORDS = {w: k for k, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen '
                                    'sixteen seventeen eighteen nineteen'.split())}
WORDS.update({w: 20 + 10 * k for k, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())})
MORE = re.compile(r'\b(more than|over|above|crossed?|cross|at least|upwards of|se zyada|se zyaada|se jyada|se upar|se uper|plus)\b|से ज़्यादा|से ऊपर|\d\s*\+', re.I)


def _digits(text):
    """Number words as digits ("seventy-eight episodes" -> "78 episodes"), and Hindi digits as ours."""
    text = str(text or '').translate(str.maketrans('०१२३४५६७८९', '0123456789'))
    out, value, seen = [], 0, False
    for tok in re.findall(r"[^\W\d_]+|[^\w]+|[\d_]+", text):
        low = tok.lower()
        if low in WORDS and (low != 'one' or seen):
            if seen and not (value >= 20 and value % 10 == 0 and WORDS[low] < 10):       # "nineteen eighty": two numbers
                out.append(f'{value} ')
                value = 0
            value, seen = value + WORDS[low], True
            continue
        if seen and re.fullmatch(r'[\s-]+', tok):
            continue
        if seen:
            out.append(f'{value} ')
            value, seen = 0, False
        out.append(tok)
    if seen:
        out.append(str(value))
    return ''.join(out)


def amounts(text):
    """[{'value', 'kind': 'year' | 'percent' | 'money' | 'count', 'money', 'text'}] of the numbers in a text, Indian and
    western counting ("500 crore" = "5 billion")."""
    out = []
    for m in NUMBER.finditer(_digits(text)):
        raw = m['num'].rstrip(',')
        v = float(raw.replace(',', ''))
        k = next((k for k in range(len(UNITS)) if m[f'u{k}']), None)
        v *= UNITS[k][1] if k is not None else 1
        cur = (m['cur'] or m['cur2'] or '').lower().strip('. ')
        money = MONEY.get(cur) or MONEY.get(cur[:2]) if cur else None
        what, size, unit = next(((w, s, u) for w, s, p in MEASURE if (u := p.match(m.string, m.end()))), (None, 1.0, None)) \
            if not (m['pct'] or money) else (None, 1.0, None)
        plain_year = k is None and not cur and not m['pct'] and not what and re.fullmatch(r'\d{4}', raw) and 1000 <= v <= 2199
        out.append({'value': v, 'kind': 'percent' if m['pct'] else 'money' if money else 'year' if plain_year else 'count',
                    'money': money, 'what': what, 'size': size,
                    'text': re.sub(r'\s+', ' ', m.group(0) + (unit.group(0) if unit else '')).strip()})
    return out


def _same(his, src, more=False):
    a, b = his['value'], src['value']
    if his['what'] and src['what']:                                        # "3.5 lakh km" is not "350,000 miles"
        if his['what'] != src['what']:
            return False
        a, b = a * his['size'], b * src['size']
    if 'percent' in (his['kind'], src['kind']) and his['kind'] != src['kind']:
        return False
    if his['money'] and src['money'] and his['money'] != src['money']:
        return False
    if his['kind'] == 'year':
        return a == b
    if his['kind'] == 'percent':
        return abs(a - b) <= max(0.5 if a == round(a) and b != round(b) else 0.05, CLOSE * b) or (more and b >= a and b - a <= 5)
    return abs(a - b) <= CLOSE * max(abs(a), abs(b)) or (more and a <= b <= a * (1 + OVER))


def compare(claim, number, quote):
    """His number against the quoted line's: (state, his words for it, the line's): 'same'; 'differs'; 'none' (he states no
    number); 'missing' (he does, the line has none like it)."""
    his = amounts(number) or amounts(claim)
    if not his:
        return 'none', '', ''
    src = amounts(quote)
    more = bool(MORE.search(f'{claim} {number}'))
    apart = [h for h in his if not any(_same(h, s, more) for s in src)]
    if not apart:
        return 'same', '', ''
    h = apart[0]
    said = number.strip() if amounts(number) and len(his) == 1 else h['text']
    like = [s for s in src if s['kind'] == h['kind']] or [s for s in src if {s['kind'], h['kind']} <= {'money', 'count'}]
    if not like:
        return 'missing', said, ''
    like = [s for s in like if s['what'] and (s['what'], s['size']) == (h['what'], h['size'])] or like
    nearest = min(like, key=lambda s: abs(s['value'] - h['value']) / max(1e-9, abs(h['value'])))
    return 'differs', said, nearest['text']


# ---------------------------------------------------------------- one search for all the open facts

def open_facts(doc):
    return [e for e in doc['facts'] if not e.get('source') and not e.get('skip') and not e.get('place')]


def _line_text(pdir, line):
    n = int(re.sub(r'\D', '', str(line) or '0') or 0)
    ln = next((x for x in load_json(Path(pdir) / 'transcript' / 'sentences.json') or [] if x.get('n') == n), None)
    return str((ln or {}).get('text') or '')


def used_before(claim, most=2):
    """Pages that proved something like it in an earlier video (the library's memory): [(address, its quoted line)]."""
    from . import library
    from .capture import plain
    want = {w for w in plain(claim).split() if len(w) > 3 or w[0].isdigit()}
    out = []
    try:
        with library.connect() as con:
            for aid, data in con.execute("SELECT id, data FROM sources WHERE id LIKE 'page:%'").fetchall():
                rec = json.loads(data)
                both = want & set(plain(f"{rec.get('claim')} {rec.get('quote')}").split())
                if len(both) >= 3 or (len(both) >= 2 and any(w[0].isdigit() for w in both)):
                    out.append((len(both), rec.get('url') or aid[5:], rec.get('quote') or ''))
    except library.NotInTests:
        return []
    except Exception:
        return []                                       # (its memory only helps; the search goes on without it)
    return [(u, q) for _, u, q in sorted(out, reverse=True)[:most]]


def search_input(pdir):
    """proof/search-input.txt: every fact without a link, for one helper. -> (its path, how many)."""
    pdir = Path(pdir)
    from . import triedpages
    doc = sync(pdir)
    todo = open_facts(doc) if wanted(pdir) else []       # (EK-048: in basic mode only his own links)
    if not todo:
        return None, 0
    L = ['FACTS TO PROVE: the page that says each one. One search for all of them.',
         'Search for the fact itself, never for the video or the person who says it.', '', *triedpages.search_lines(pdir)]
    for e in todo:
        L.append(f"{e['id']}: {e['claim']}")
        L.append(f"   what would prove it: {e.get('proof') or 'the page that says it'}")
        if e.get('number'):
            L.append(f"   the number said: {e['number']} (find what the source says, also when it is another number)")
        text = _line_text(pdir, e['line'])
        if text:
            L.append(f'   said as: "{text[:240]}"')
        L += [f'   proved something like it before: {u} ("{q[:120]}")' for u, q in used_before(e['claim'])]
    out = pdir / 'proof' / 'found.json'
    L += ['', f'WRITE {out}']
    path = pdir / 'proof' / 'search-input.txt'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(L) + '\n', encoding='utf-8')
    return path, len(todo)


def take_found(pdir):
    """proof/found.json into proof.json: (lines to say, problems). A fact with a link of his is never touched."""
    from . import triedpages
    pdir = Path(pdir)
    got = load_json(pdir / 'proof' / 'found.json', None)
    if not isinstance(got, dict) or not isinstance(got.get('found'), list):
        return [], ['proof/found.json is not there yet, or not in the format {"version": 1, "found": [...]}']
    doc, said, bad = load(pdir), [], []
    for x in got['found']:
        e = entry(doc, x.get('id') or '')
        if not e:
            bad.append(f"{x.get('id')}: there is no such fact")
            continue
        if e.get('by') == 'you' and e.get('source'):
            said.append(f"{e['id']}: your link stays")
            continue
        if x.get('none'):
            e['none'] = str(x['none'])[:240]
            said.append(f"{e['id']}: nothing found: {e['none']}")
            continue
        pages, more = [], x.get('more') if isinstance(x.get('more'), list) else []
        for name, p in (('url', x), ('second', x.get('second') or {}), *((f'more {k + 1}', p) for k, p in enumerate(more[:MORE_PAGES]))):
            if name == 'second' and not p:
                continue
            if not isinstance(p, dict):
                bad.append(f"{e['id']}: {name}: must be {{\"url\": ..., \"quote\": ...}}")
                continue
            url, wrong = check_source(p.get('url'))
            if wrong or is_file(url):
                bad.append(f"{e['id']}: {name}: {wrong or 'a web address, please'}")
            elif not str(p.get('quote') or '').strip():
                bad.append(f"{e['id']}: {name}: needs \"quote\": the sentence as the page has it")
            else:
                pages.append({'url': url, 'quote': str(p['quote']).strip(), 'official': bool(p.get('official')), 'as': name})
        if not pages or any(b.startswith(f"{e['id']}:") for b in bad):
            continue
        fresh = []                                          # each page once, and none that was tried already
        for p in pages:
            old = triedpages.known(pdir, p['url'], [e['id']])
            if old and not triedpages.later(old):
                said.append(f"{e['id']}: {p['url']} is left out: tried already, {old['why']}")
            elif triedpages.key(p['url']) not in [triedpages.key(q['url']) for q in fresh]:
                fresh.append(p)
        second = next((p for p in fresh[1:] if p['as'] == 'second'), None)
        pages = [{k: p[k] for k in ('url', 'quote', 'official')} for p in fresh]
        if not pages:
            continue
        if e.get('source') != pages[0]['url'] or e.get('quote') != pages[0]['quote']:
            clear(e)
        e.update(source=pages[0]['url'], quote=pages[0]['quote'], by='search', official=pages[0]['official'])
        e.pop('second', None)                               # (before EK-031: one page more)
        e.pop('more', None)
        if len(pages) > 1:
            e['more'] = pages[1:]
        line = f"{e['id']}: {pages[0]['url']}{' (official)' if pages[0]['official'] else ''}"
        if len(pages) > 1:
            line += f", and {len(pages) - 1} more if it can't be shown"
        if amounts(e.get('number') or e['claim']):
            if len(pages) < 2:
                line += '' if pages[0]['official'] else '. NOTE only one source for this number, and not the official one'
            elif second and compare(pages[0]['quote'], '', second['quote'])[0] == 'differs':
                _, a, b = compare(pages[0]['quote'], '', second['quote'])
                line += f'. NOTE the two sources do not say the same number ({a} and {b})'
        said.append(line)
    save(pdir, doc)
    return said, bad


# ---------------------------------------------------------------- the clips

def folder_of(pdir, e):
    return Path(pdir) / 'proof' / e['id']


def _seconds(pdir, e):
    plan = load_json(Path(pdir) / 'plan.json', {}) or {}
    it = next((x for x in plan.get('items') or [] if x.get('id') == (e.get('place') or e['id'])), None)
    return show_s(float((it or {}).get('dur') or DEFAULT_S), e.get('said'))


def _accent(pdir):
    from .colours import palette
    try:
        return palette(pdir)['accent']
    except Exception:                                   # (no brand yet)
        return None


def capture_one(pdir, e, fresh=False, local_ok=False):
    """One fact's page: opened, its line found, the numbers compared -> the state it is in now (written into e)."""
    from . import capture, proofclip
    pdir = Path(pdir)
    W, H, _ = proofclip.size_of(pdir)
    rec = capture.take(e['source'], e.get('quote') or '', folder_of(pdir, e), W, H, e.get('label') or '', fresh=fresh,
                       local_ok=local_ok, about=f"{e.get('claim') or ''} {e.get('number') or ''}", any_age=True)
    for k in PAGE_FIELDS:
        e.pop(k, None)
    if rec.get('problem'):
        e.update(state='refused', why=rec['why'])
        return rec
    e['who'], e['when'] = capture.strip_words(rec)
    e.update({k: rec[k] for k in ('title', 'said', 'url', 'page') if rec.get(k)})
    if not rec.get('found'):
        if e.get('plain') or (e.get('place') and not e.get('quote')):          # (a document he wants seen: nothing to prove)
            e['state'] = 'ready'
        else:
            e.update(state='choose', near=rec.get('near') or [])
        return rec
    if not e.get('place'):
        state, his, theirs = compare(e.get('claim') or '', e.get('number') or '', rec.get('said') or e['quote'])
        if state in ('differs', 'missing') and not e.get('anyway'):
            e.update(state='differs' if state == 'differs' else 'no-number', his=his, theirs=theirs)
            return rec
        if state == 'differs':
            e.update(his=his, theirs=theirs)
    e['state'] = 'ready'
    return rec


FAILED = {'refused': 2, 'choose': 1, 'no-number': 1}     # a fact's page that can't be used as it is (the smaller: the nearer to it)


def _failed(pdir, e, rec):
    """Is this page no use? Then it is written down (triedpages.py), with why."""
    from . import triedpages
    what = rec.get('problem') or {'choose': 'words', 'no-number': 'number'}.get(e['state'])
    if e['state'] not in FAILED or (what == 'words' and not e.get('quote')):      # (a link of his without words yet: it opens)
        triedpages.forget(pdir, e)
        return e['state'] in FAILED
    triedpages.note(pdir, e, rec, e.get('why') or {'words': 'it opens, but the sentence is not on it',
                                                  'number': 'it opens, but its sentence does not have the number'}[what], what)
    return True


def _open(pdir, e, fresh, local_ok):
    """One fact's page; when it can't be used, the search's next ones, best first, until one opens and has the sentence (a link of
    his is never swapped). None does: the nearest to it stays, and every page tried is on the list."""
    from . import triedpages
    if e.get('by') == 'you' and not e.get('quote') and not e.get('place') and not e.get('plain'):
        row = None if is_file(e['source']) else triedpages.known(pdir, e['source'], [e['id']])      # (opened once more: he said so)
        for quote in triedpages.quotes(pdir, e['id']) if is_file(e['source']) else [row['quote']] if row and row.get('quote') else []:
            # the page saved as a PDF by him, or the search's own page again: its sentence is known
            e['quote'] = quote
            rec = capture_one(pdir, e, fresh, local_ok)
            if e['state'] not in FAILED:
                triedpages.forget(pdir, e)
                return rec
        e.pop('quote', None)
    rec = capture_one(pdir, e, fresh, local_ok)
    more = [p for p in (e.pop('second', None), *(e.pop('more', None) or [])) if p]
    if not _failed(pdir, e, rec) or e.get('by') != 'search':
        return rec
    best, best_rec = dict(e), rec
    while more and rec.get('problem') not in triedpages.OUR_OWN and not triedpages.offline(rec):
        page = more.pop(0)
        old = triedpages.known(pdir, page['url'], [e['id']])
        if old and not fresh and not triedpages.later(old):
            continue
        e.update(source=page['url'], quote=page['quote'], official=page.get('official', False))
        rec = capture_one(pdir, e, fresh, local_ok)
        if not _failed(pdir, e, rec):
            return rec
        if triedpages.offline(rec):
            more.insert(0, page)
        if FAILED[e['state']] < FAILED[best['state']]:
            best, best_rec = dict(e), rec
    e.clear()
    e.update(best, **({'more': more} if more else {}))       # (no browser yet, or no internet: the others wait)
    return best_rec


def _again(pdir, e):
    """Is it worth opening this page again without being asked? Not one that said no."""
    from . import triedpages
    row = triedpages.known(pdir, e['source'], [e['id']]) if e.get('state') == 'refused' and not is_file(e['source']) else None
    return not row or triedpages.later(row)


def make_all(pdir, only=None, fresh=False, local_ok=False, quiet=False):
    """Every fact that has a source (or only this id): its page opened, the numbers compared, its clip made. -> the document."""
    from concurrent.futures import ThreadPoolExecutor
    from . import proofclip
    pdir = Path(pdir)
    doc = sync(pdir)
    todo = [e for e in doc['facts'] if e.get('source') and not e.get('skip') and (fresh or e.get('state') != 'card')
            and (not only or e['id'] == str(only).upper()) and (fresh or only or _again(pdir, e))]
    if not quiet and todo:
        print(f"-> opening {len(todo)} page{'s' if len(todo) != 1 else ''} ...", flush=True)
    W, H, fps = proofclip.size_of(pdir)
    with ThreadPoolExecutor(AT_ONCE) as ex:
        for e, rec in zip(todo, ex.map(lambda e: _open(pdir, e, fresh, local_ok), todo)):
            if e['state'] == 'ready':
                proofclip.make(rec, folder_of(pdir, e), W, H, fps, _seconds(pdir, e), _accent(pdir))
                small = proofclip.too_small(rec, W, H, _seconds(pdir, e))
                if small:
                    e['small'] = small
            save(pdir, doc)
            if not quiet:
                print(f"   {e['id']}: " + '\n'.join(told(pdir, e)), flush=True)
    if not quiet:
        for e in doc['facts']:
            if e.get('source') and not e.get('skip') and e.get('state') == 'refused' and e not in todo and not only:
                print(f"   {e['id']}: not opened again (it said no before; --fresh tries it once more)", flush=True)
    return doc


def told(pdir, e):
    """What to say about one fact now, and what he (or Claude) can do."""
    from . import triedpages
    from .capture import SAVE_AS
    name, pid, st = Path(pdir).name, e['id'], e.get('state')
    tried = triedpages.of(pdir, pid)
    others = [x for x in tried if triedpages.key(x['url']) != triedpages.key(e.get('source'))]
    if e.get('skip'):
        return ['no proof card (your face stays)']
    if not e.get('source'):
        return [f"no source{': ' + e['none'] if e.get('none') else ' yet'}"]
    if st == 'ready':
        out = [f"ready: {e.get('who')} | {e.get('when') or 'no date on it'}" + (f" | \"{e['said']}\"" if e.get('said') else ' | nothing marked')]
        out += [f"tried first: {x['url']}: {x['why']}" for x in others]
        if e.get('small'):
            out.append(f"NOTE the marked words are small in this vertical video (letters of {e['small'][0]} pixels, the captions have {e['small'][1]}): mark fewer "
                       f'words of the same sentence (--quote {pid} "..."), or take a web page instead of the PDF')
        if e.get('his'):
            out.append(f"you decided to show it: you say {e['his']}, the source says {e['theirs'] or 'no such number'}")
        if is_file(e['source']) and not e.get('label') and not e.get('url') and (e.get('who') or '').startswith('My own'):
            out.append(f'NOTE where is it from? python run.py proof {name} --label {pid} "<the site or paper, and its date>"')
        return out
    if st == 'refused':
        out = [f"!! {e['source']}: {e['why']}. Nothing is shown there, your face stays"]
        if others:
            out = [f'!! none of these {len(tried)} pages can be shown, so your face stays there (tell him all of them, so he does not send one again):',
                   *(f"     - {x['url']}: {x['why']}" for x in tried)]
        return out + ([] if is_file(e['source']) or all('no such page' in x['why'] for x in tried or [e]) else [f'   {SAVE_AS}']) + [
            f'   or a plain card with the source\'s name (only if he wants it): python run.py proof {name} --card {pid}']
    if st == 'choose':
        out = [f"the words are not on the page, so nothing is marked: \"{e['quote']}\"" if e.get('quote') else 'which words prove it?']
        out += [f'     - "{s[:300]}"' for s in e.get('near') or []] or ['     (no sentence on it is close to the fact)']
        out += [f"   tried too: {x['url']}: {x['why']}" for x in others]
        return out + [f'   python run.py proof {name} --quote {pid} "<the words, as the page has them>"  (none says it: tell him)']
    if st == 'differs':
        return [f"!! THE NUMBERS DIFFER: you say {e['his']}, the source says {e['theirs']} (\"{e.get('said')}\"). Nothing is made yet, he decides:",
                f'   show it as it is: python run.py proof {name} --show {pid} · leave it out: --skip {pid} · another page: --link {pid} "<link>"']
    if st == 'no-number':
        return [f"!! the marked line does not have his number ({e['his']}): \"{e.get('said')}\". Another sentence of the page "
                f'(--quote {pid} "..."), or show this one (--show {pid})', *(f"   tried too: {x['url']}: {x['why']}" for x in others)]
    if st == 'card':
        return ['a plain card with the source\'s name']
    return [f"its page is not opened yet: python run.py proof {name} --make"]


# ---------------------------------------------------------------- on V2 (broll --place)

def _entry_of(pdir, it):
    doc = load(pdir)
    if ID.match(str(it.get('id'))):
        return entry(doc, it['id'])
    return next((e for e in doc['facts'] if e.get('place') == it.get('id')), None)


def candidate(pdir, it):
    """The clip of a proof place, as `broll --place` takes a file of his: placed as it is, never judged. None when there is
    nothing to show there (his face stays; `waiting` says why)."""
    from . import proofclip
    from .common import probe
    pdir = Path(pdir)
    e = _entry_of(pdir, it)
    if not e or e.get('skip') or e.get('state') not in ('ready', 'card'):
        return None
    base = {'c': 'proof', 'asset': f"page:{pdir.name}/{e['id']}", 'title': f"{e.get('who') or 'source'}", 'official': True, 'yours': True,
            'licence': 'a page shown as the source of what is said, in one or two sentences', 'z': 99.0, 'score': 1.0}
    if e['state'] == 'card':
        f = folder_of(pdir, e) / 'card.png'
        return {**base, 'still': True, 'file': str(f)} if f.is_file() else None
    rec = load_json(folder_of(pdir, e) / 'capture.json', None)
    if not rec or rec.get('problem') or not all((folder_of(pdir, e) / p['file']).is_file() for p in rec.get('pictures') or []):
        return None
    W, H, fps = proofclip.size_of(pdir)
    clip = proofclip.make(rec, folder_of(pdir, e), W, H, fps, float(it.get('dur') or DEFAULT_S), _accent(pdir))
    dur = float(probe(str(clip)).get('duration') or 0)
    marked = proofclip.path(rec, W, H, min(proofclip.LONG, max(proofclip.SHORT, float(it.get('dur') or DEFAULT_S))))['t'][3]
    return {**base, 'marked_at': round(marked + 0.25, 2) if marked else None, 'video': str(clip), 'in': 0.0, 'out': round(min(dur, float(it.get('dur') or dur)), 3), 'shot': [0.0, round(dur, 3)]}


def waiting(pdir, items, placed=()):
    """[(place, its fact, why nothing is shown there)] for the proof places among these items of plan.json that are not on V2."""
    from . import triedpages
    out = []
    for it in items:
        if it.get('type') != 'proof' or it.get('id') in placed or it.get('dropped') or it.get('removed_by_you'):
            continue
        e = _entry_of(pdir, it) or {}
        if e.get('skip'):
            continue
        st = e.get('state')
        why = (e.get('none') or 'no page that says it is found yet' if not e.get('source') else
               triedpages.words(triedpages.of(pdir, e['id'])) or e.get('why') if st == 'refused' else
               f"you say {e.get('his')}, the source says {e.get('theirs')}: you decide" if st == 'differs' else
               f"the line on the page does not have your number ({e.get('his')})" if st == 'no-number' else
               'the words that prove it are not found on the page' if st == 'choose' else
               'no room next to the clips around it' if st in ('ready', 'card') else 'its page was not opened yet')
        out.append((it, e, why))
    return out


def placed_ids(timeline):
    return {v.get('plan') for v in timeline['tracks'].get('V2') or [] if not v.get('sketch')}


def place_lines(pdir, items, timeline):
    """What `broll --place` says about the proof cards."""
    return [f"NOTE {e.get('id') or it['id']}: his face stays, no page shown: {why}" for it, e, why in waiting(pdir, items, placed_ids(timeline))]


def credit(pdir, it, clip_credit):
    """A placed page's row for credits.md: its site, its address, the day it was captured. Also remembered in the library."""
    e = _entry_of(pdir, it) or {}
    row = {**clip_credit, 'title': ' '.join(x for x in (e.get('who'), f"({e.get('when')})" if e.get('when') else '',
                                                        f"\"{e['title']}\"" if e.get('title') else '') if x),
           'url': e.get('url') or None, 'page': e.get('who'), 'film': None, 'source_time': None}
    if row['url']:
        from . import library
        try:
            library.remember(f"page:{row['url']}", {'title': e.get('title') or e.get('who'), 'url': row['url'], 'channel': e.get('who'), 'kind': 'page',
                                                    'licence': clip_credit.get('licence'), 'claim': e.get('claim'), 'quote': e.get('said') or e.get('quote'),
                                                    'used': [{'project': Path(pdir).name, 'item': it['id'], 'date': datetime.date.today().isoformat()}]})
        except library.NotInTests:
            pass
        except Exception as err:
            print(f"   ! the library did not keep {row['url']} ({type(err).__name__}); the edit goes on")
    return row


def description_lines(credits):
    """The sources for the video's description (credits.md)."""
    seen, out = set(), []
    for c in sorted(credits, key=lambda x: x['clean'][0]):
        if str(c['asset']).startswith('page:') and (c.get('page'), c.get('url')) not in seen:
            seen.add((c.get('page'), c.get('url')))
            out.append(f"- {c.get('page')}" + (f": {c['url']}" if c.get('url') else ''))
    return ['Sources:'] + out if out else []


def _address(e, why):
    """The page's address after the reason, when the reason does not name it yet."""
    return f" ({e['source']})" if e.get('source') and e['source'] not in why else ''


def todo_lines(pdir, items, timeline, shift=0.0):
    rows = waiting(pdir, items, placed_ids(timeline))
    if not rows:
        return []
    name = Path(pdir).name
    return ['## Proof I could not show (your face stays there)'] + [
        f"- [ ] {e.get('id') or it['id']} at {fmt_ts(float(it.get('at') or 0) + shift)}: \"{e.get('claim') or it.get('what')}\": {why}"
        + _address(e, why) + f'. Have the page? Tell Claude: "{e.get("id") or it["id"]}: <the link, or the path of a PDF>"'
        for it, e, why in rows] + ['']


# ---------------------------------------------------------------- the final storyboard and the critic

def final_words(pdir, plan_item):
    """The final storyboard's words for a page on V2."""
    e = _entry_of(pdir, plan_item) or {}
    if e.get('state') == 'card':
        return f"{plan_item['id']}: a plain card with the source's name ({e.get('source')})."
    out = f"The real page: {e.get('who')}{', ' + e['when'] if e.get('when') else ''} (full screen)."
    if e.get('claim') and not e.get('place'):
        out += f" You say: {e['claim']}."
    if e.get('said'):
        out += f" It says, marked: \"{e['said']}\"."
    if e.get('his'):
        out += f" The numbers differ: you say {e['his']}, the source {e.get('theirs') or 'has none'}; you decided to show it."
    if e.get('source'):
        out += f" {'File' if is_file(e['source']) else 'Link'}: {e['source']}" + ('' if e.get('by') == 'you' else ' (I found it: is it the right one?)')
    return out


def not_shown(pdir, timeline):
    """The same for Claude (the storyboard's text)."""
    items = (load_json(Path(pdir) / 'plan.json', {}) or {}).get('items') or []
    return [f"PROOF NOT SHOWN: {e.get('id') or it['id']} {fmt_ts(float(it.get('at') or 0))} \"{e.get('claim') or it.get('what')}\": {why}"
            for it, e, why in waiting(pdir, items, placed_ids(timeline))] if on(pdir) else []


def final_note(pdir, timeline):
    """The top of the final storyboard: the facts whose page is not shown, with why ('' when there are none)."""
    import html
    if not on(pdir):
        return ''
    plan = load_json(Path(pdir) / 'plan.json', {}) or {}
    rows = waiting(pdir, plan.get('items') or [], placed_ids(timeline))
    if not rows:
        return ''
    return ('<div class="how"><b>Proof I could not show</b> (your face stays there; give me another link, or the page saved as a PDF):<ul>' + ''.join(
        f"<li>{html.escape(str(e.get('id') or it['id']))}, {fmt_ts(float(it.get('at') or 0))}: \"{html.escape(str(e.get('claim') or it.get('what')))}\": "
        f"{html.escape(str(why) + _address(e, str(why)))}</li>" for it, e, why in rows) + '</ul></div>')


def is_page(timeline, v):
    """Is this item of V2 a page of a proof card (not a clip, nor a file of his)?"""
    return str(((timeline.get('media') or {}).get(v.get('media')) or {}).get('asset') or '').startswith('page:')


def over_a_page(timeline, plan):
    """polish --check: words, small pictures or graphics that would cover a page of a proof card, or a map (EK-032)."""
    from .maps import is_map
    out = []
    for v in timeline['tracks'].get('V2') or []:
        if not is_page(timeline, v) and not is_map(timeline, v):
            continue
        a = float(v.get('rec_in') or 0)
        b = a + float(v.get('src_out') or 0) - float(v.get('src_in') or 0)
        for it in [*(plan.get('text') or []), *(plan.get('graphics') or [])]:
            t = it.get('at')
            if isinstance(t, (int, float)) and not it.get('dropped') and a - 0.2 < t < b:
                own = 'page' if is_page(timeline, v) else 'map'
                out.append(f"{it.get('id')}: it lies over the {own} {v.get('plan')} ({fmt_ts(a)}-{fmt_ts(b)}), whose own "
                           + ('line, source and date' if own == 'page' else 'names, year and source') + ' must be read: leave it out, or start it after')
    return out


def on_screen(pdir, timeline):
    """[(the V2 item, the plan's item, the fact)] of every page in the edit."""
    plan = {it.get('id'): it for it in (load_json(Path(pdir) / 'plan.json', {}) or {}).get('items') or []}
    return [(v, plan[v['plan']], _entry_of(pdir, plan[v['plan']]) or {}) for v in timeline['tracks'].get('V2') or []
            if is_page(timeline, v) and v.get('plan') in plan]


def critic_lines(pdir, timeline):
    """The critic's head: which pages are on screen, what is marked, what he says there (all three measured by code)."""
    rows = on_screen(pdir, timeline)
    if not rows:
        return []
    out = ['PROOF ON SCREEN (code; a real page with its line marked: check that the marked words prove what he says there; never judge the page\'s '
           'own looks, its small letters or its site\'s logo):']
    for v, it, e in rows:
        words = f"marked \"{e['said']}\"" if e.get('said') else 'nothing marked (he wanted the page like this)'
        out.append(f"   {it['id']} at {fmt_ts(float(v.get('rec_in') or 0))}: {e.get('who')}: {words}; he says: \"{_line_text(pdir, e.get('line'))[:200]}\"")
    return out


def critic_facts(pdir, timeline):
    """[(t0, t1, plan id, what, fix)]: the numbers of the marked line and of his words still differ, and he did not decide it."""
    out = []
    for v, it, e in on_screen(pdir, timeline):
        if e.get('place') or e.get('anyway') or not e.get('said'):
            continue
        state, his, theirs = compare(e.get('claim') or '', e.get('number') or '', e['said'])
        if state in ('differs', 'missing'):
            a = float(v.get('rec_in') or 0)
            out.append((a, a + float(it.get('dur') or 5), it['id'], f"he says {his}, the marked line says {theirs or 'no such number'}",
                        f"show him both numbers; until he decides: proof --skip {e['id']}"))
    return out


# ---------------------------------------------------------------- the plain card

def card(pdir, e):
    """The source's name on a plain card (his wish, when its page can't be shown): only the name and the address are on it."""
    from PIL import Image, ImageDraw
    from . import proofclip, textdraw
    from .capture import host_of
    from .polish import font_for
    pdir = Path(pdir)
    W, H, _ = proofclip.size_of(pdir)
    host = '' if is_file(e['source']) else host_of(e['source'])
    name = e.get('label') or host or 'my own document'
    img = Image.new('RGB', (W, H), (30, 34, 41))
    d = ImageDraw.Draw(img)
    unit = min(W, H)
    size = round(unit * 0.085)
    while size > 20 and textdraw.length(d, name, font_for(name, size)) > W * 0.84:
        size -= 2
    d.rectangle((round(W / 2 - unit * 0.06), round(H * 0.38), round(W / 2 + unit * 0.06), round(H * 0.38) + max(4, unit // 160)),
                fill=tuple(_accent(pdir) or (255, 214, 0)))
    textdraw.text(img, (W / 2, H * 0.32), 'SOURCE', font_for('SOURCE', round(unit * 0.034)), (190, 197, 206), anchor='mm')
    textdraw.text(img, (W / 2, H * 0.48), name, font_for(name, size), (255, 255, 255), anchor='mm')
    if host and host != name:
        textdraw.text(img, (W / 2, H * 0.58), host, font_for(host, round(unit * 0.038)), (190, 197, 206), anchor='mm')
    out = folder_of(pdir, e) / 'card.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out
