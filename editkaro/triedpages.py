"""The pages that were tried and could not be used (EK-031): output/<project>/proof/tried.json.

The owner (25 Dec 2026): a page is blocked? Take the next good one that says the same. None works: he gives a PDF or finds a
page himself, "but you have to tell that I already tried these and these are not working, so I don't end up sending the same one".

So every page that failed is kept here with its address, why, and when: the message, todo.md and the final storyboard list
them, a link of his that is on the list is told at once (on the page and in the chat) and opened again only when he says so,
and the next search is told not to bring them. A file of his (the page saved as a PDF) is always welcome and never listed.
"""
import datetime
import re
import threading
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

from .common import load_json, save_json

LOCK = threading.Lock()                                 # (two pages are opened side by side)
NOISE = re.compile(r'(utm_\w+|fbclid|gclid|igshid|mc_[ce]id|ref_src|cmpid|ocid|smid|s_cid)$', re.I)     # not part of which page it is
LATER = ('slow', 'unreachable', 'broke', 'moved')       # may work another time (`--make` tries them again by itself)
OUR_OWN = ('no-engine', 'bad-source', 'no-file')        # nothing wrong with the page
OPENED = ('words', 'number')                            # it opens, but the words, or his number, are not on it


def path_of(pdir):
    return Path(pdir) / 'proof' / 'tried.json'


def load(pdir):
    return (load_json(path_of(pdir), None) or {}).get('pages') or []


def key(url):
    """Which page an address is: without http(s), www., the phone's own site, the # part and what a shared link adds."""
    try:
        u = urlsplit(str(url or '').strip())
    except ValueError:
        return str(url or '').strip().lower()
    host = re.sub(r'^(www|m|amp|mobile)\.', '', (u.hostname or '').lower())
    query = urlencode(sorted((k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not NOISE.match(k)))
    path = re.sub(r'/(amp|index\.html?)$', '', u.path.rstrip('/'), flags=re.I)
    return host + path + (f'?{query}' if query else '')


def later(row):
    """Did it fail only for now (slow, too many visits, the site was down)?"""
    return row.get('problem') in LATER or (row.get('problem') == 'status' and (row.get('status') == 429 or int(row.get('status') or 0) >= 500))


def offline(rec):
    return 'INTERNET_DISCONNECTED' in str(rec.get('detail') or '')


def note(pdir, e, rec, why, problem, today=None):
    """One page that could not be used for a fact. Nothing for a file of his, or when it was not the page's fault."""
    from .proof import is_file
    url = e.get('source')
    if not url or is_file(url) or problem in OUR_OWN or offline(rec):
        return
    row = {'fact': e['id'], 'url': url, 'why': why, 'problem': problem, 'when': (today or datetime.date.today()).isoformat(),
           'by': e.get('by') or 'search', **({'status': rec['status']} if rec.get('status') else {}),
           **({'quote': e['quote']} if e.get('quote') else {}),
           **({'to': rec['url']} if rec.get('url') and key(rec['url']) != key(url) else {})}
    with LOCK:
        pages = [x for x in load(pdir) if not (x['fact'] == e['id'] and key(x['url']) == key(url))]
        path_of(pdir).parent.mkdir(parents=True, exist_ok=True)
        save_json(path_of(pdir), {'version': 1, 'pages': pages + [row]})


def forget(pdir, e):
    """The page works now: off the list (for every fact, when it was blocked)."""
    with LOCK:
        pages = load(pdir)
        left = [x for x in pages if key(x['url']) != key(e.get('source')) or (x.get('problem') in OPENED and x['fact'] != e['id'])]
        if len(left) != len(pages):
            save_json(path_of(pdir), {'version': 1, 'pages': left})


def of(pdir, fact):
    """The pages tried for one fact, in the order they were tried."""
    return [x for x in load(pdir) if x['fact'] == fact]


def known(pdir, url, facts=()):
    """The row of an address that was tried already, or None. A blocked page is blocked for every fact; one without the words
    only counts for the same fact (facts: the ids of the beat he answers)."""
    k = key(url)
    rows = [x for x in load(pdir) if k in (key(x['url']), key(x['to']) if x.get('to') else None)]
    return next((x for x in reversed(rows) if x.get('problem') not in OPENED or x['fact'] in facts), None)


def day(row):
    from .capture import day_words
    return day_words(row.get('when'))


def warning(row):
    """What he is told when he gives a link that is on the list."""
    return (f"I already tried this page on {day(row)}, and it did not work: {row['why']}. Another page, or this one saved as a PDF "
            '(Ctrl+P, "Save as PDF"), please')


def words(rows):
    """"I tried these 3 pages: ... (it asks for a login first); ..." ('' for none)."""
    if not rows:
        return ''
    return f"I tried {'this page' if len(rows) == 1 else f'these {len(rows)} pages'}: " + '; '.join(f"{x['url']} ({x['why']})" for x in rows)


def quotes(pdir, fact):
    """The sentences those pages were said to have: a PDF he saves of one of them has that sentence too."""
    out = []
    for x in of(pdir, fact):
        if x.get('quote') and x['quote'] not in out:
            out.append(x['quote'])
    return out


def search_lines(pdir):
    """For the fact finder: the sites that refused, and the pages not to bring again."""
    walls = [x for x in load(pdir) if x.get('problem') not in OPENED and not later(x)]
    if not walls:
        return []
    return ['PAGES THAT CAN\'T BE OPENED (tried already: never give these again, and rather no other page of the same site):'] + sorted(
        {f"   {x['url']}: {x['why']}" for x in walls}) + ['']
