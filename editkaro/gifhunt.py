"""2.1.0 (vision 012, phase 2): the GIF hunt. For a place that is still empty after every source code can search (YouTube,
the library, GIPHY, Tumblr, KLIPY ...), Claude's own web search does what the owner does by hand: Google, "<the moment>
gif", scroll. A researcher helper searches the web for pages that show a GIF of the moment and writes their addresses;
code opens each page like a browser (the page reader, `assets.page_media`), keeps the GIF as an MP4, and the judge looks
at it like any other candidate.

    python run.py broll <project> --hunt            the hunt's inputs: broll/hunt/hunt-NN.txt for the places still empty
       (Claude: one editkaro-broll-researcher helper per file, all at once -> broll/hunt/hunt-NN.json)
    python run.py broll <project> --hunt --check    check their answers
    python run.py broll <project> --hunt            (answers there) fetch the pages, add the GIFs, new judge sheets

Claude usage is the only cost: at most HUNT_PER_PLACE web searches a place and settings "gif_hunt_max" (10) a video, only
for places still empty. Settings: "gif_hunt": false = no hunt; the order "broll_gif_sources" without "hunt" = no hunt.
"""
import re
import urllib.parse
from pathlib import Path

from .common import fmt_ts, load_json, save_json, settings

HUNT_PER_PLACE = 2        # web searches a place may use
LINKS_PER_PLACE = 3       # page links a place may bring (all are fetched)
PLACES_PER_FILE = 5       # places in one helper's input
SEARCH_PAGE = re.compile(r'/(search|tagged|explore|results)(/|\?|$)|[?&](q|query|search)=', re.I)


def hdir(pdir):
    return Path(pdir) / 'broll' / 'hunt'


def on():
    """The hunt is on: settings "gif_hunt" (default true) and "hunt" in the order "broll_gif_sources"."""
    from .broll import gif_sources
    return bool(settings().get('gif_hunt', True)) and 'hunt' in gif_sources()


def budget():
    try:
        return max(0, int(settings().get('gif_hunt_max', 10)))
    except (TypeError, ValueError):
        return 10


def empty_places(plan, finds):
    """The places still empty: they want footage of a film or a person and have no clip or GIF among their candidates
    (pictures do not count). -> [plan items], the ones an exact scene needs first, then the shortest."""
    from .broll import wants_footage
    out = []
    for it in plan.get('items', []):
        f = finds.get(it['id'])
        if it.get('dropped') or not f or not wants_footage(it):
            continue
        cs = f.get('candidates') or []
        if any(c.get('yours') for c in cs) or any(c.get('video') and not c.get('still') for c in cs):
            continue
        out.append(it)
    return sorted(out, key=lambda it: ((it.get('clip_kind') != 'scene'), float(it.get('dur', 3.0) or 3.0)))


def shares(places, total):
    """{place id: its web searches}: HUNT_PER_PLACE each in the order given until the video's budget is used up."""
    left, out = total, {}
    for it in places:
        n = min(HUNT_PER_PLACE, left)
        if n <= 0:
            break
        out[it['id']] = n
        left -= n
    return out


def _line(it, f, n):
    from .broll import gif_query, who_of
    from .research import _need_text
    ch, actor = who_of(it)
    subj = it.get('subject') or {}
    who = ' / '.join(x for x in (ch, actor, subj.get('title')) if x) or '(the plan names no one)'
    tried = '; '.join(f"{t.get('source')}: {t.get('query')}" for t in (f.get('tried') or [])[:6] if t.get('query'))
    kind = {'scene': 'an exact scene', 'vibe': 'a mood'}.get(it.get('clip_kind'), 'a clip')
    return (f"{it['id']} at {fmt_ts(it.get('at', 0))}, {float(it.get('dur', 0) or 0):.1f} s, {kind}: \"{it.get('what') or ''}\""
            f" | WHO: {who}"
            + (f" | NEED: {_need_text({**it, **({'need': f['need']} if f.get('need') else {})})}" if f.get('need') or it.get('need') else '')
            + (f" | GIF WORDS: {gif_query(it)}" if gif_query(it) else '')
            + (f" | ALREADY TRIED (nothing fit): {tried}" if tried else '')
            + f' | WEB SEARCHES FOR THIS PLACE: {n}')


def write_inputs(pdir):
    """broll/hunt/hunt-NN.txt, PLACES_PER_FILE places each -> [paths] ([] when no place is empty, or the hunt is off).
    An input that did not change keeps its answer."""
    from .brief import plan_lines
    from .common import kind_line
    pdir = Path(pdir)
    plan = load_json(pdir / 'plan.json', {}) or {}
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    places = empty_places(plan, finds)
    share = shares(places, budget())
    places = [it for it in places if it['id'] in share]
    d = hdir(pdir)
    d.mkdir(parents=True, exist_ok=True)
    groups = [places[k:k + PLACES_PER_FILE] for k in range(0, len(places), PLACES_PER_FILE)]
    paths = []
    for n, grp in enumerate(groups, 1):
        body = [f'EDITKARO GIF HUNT {n} of {len(groups)}: {pdir.name}', kind_line(pdir), 'TASK: for each place below, search the '
                'web for pages that show a GIF (or a very short clip) of that exact moment or person; give the page '
                'addresses. At most %d web searches a place (the number on its line), never more. No clip search on YouTube: '
                'code did that already.' % HUNT_PER_PLACE]
        body += plan_lines(pdir)[:6] + ['']
        for it in grp:
            body.append(_line(it, finds[it['id']], share[it['id']]))
        body += ['', f'WRITE: broll/hunt/hunt-{n:02d}.json']
        text = '\n'.join(body) + '\n'
        p, ans = d / f'hunt-{n:02d}.txt', d / f'hunt-{n:02d}.json'
        if not p.exists() or p.read_text(encoding='utf-8') != text:
            p.write_text(text, encoding='utf-8')
            ans.unlink(missing_ok=True)
        paths.append(p)
    for old in d.glob('hunt-*.*'):
        if old.suffix in ('.txt', '.json') and int(re.sub(r'\D', '', old.stem) or 0) > len(groups):
            old.unlink()
    return paths


def _answers(pdir):
    """{place id: {'searches': n, 'links': [{'url', 'what'}]}} from every hunt-NN.json."""
    out = {}
    for f in sorted(hdir(pdir).glob('hunt-*.json')):
        for iid, x in ((load_json(f, {}) or {}).get('places') or {}).items():
            if isinstance(x, dict):
                out[str(iid)] = x
    return out


def _allowed(pdir):
    """{place id: its web searches} from the inputs' lines."""
    out = {}
    for f in sorted(hdir(pdir).glob('hunt-*.txt')):
        for ln in f.read_text(encoding='utf-8').splitlines():
            m = re.match(r'(P\w+) at .*WEB SEARCHES FOR THIS PLACE: (\d+)', ln)
            if m:
                out[m.group(1)] = int(m.group(2))
    return out


def check(pdir, quiet=False):
    """The answers against the inputs -> problems. Every place answered; no more searches than allowed (a place's own
    number, the video's total); at most LINKS_PER_PLACE addresses, each a page (not a search page); no address twice."""
    allowed, ans = _allowed(pdir), _answers(pdir)
    problems, seen = [], set()
    for iid, n in allowed.items():
        x = ans.get(iid)
        if x is None:
            problems.append(f'{iid}: no answer (the helper must answer every place, with "links": [] when it found nothing)')
            continue
        used = x.get('searches')
        if not isinstance(used, int) or used < 0:
            problems.append(f'{iid}: "searches" must be the number of web searches it made')
        elif used > n:
            problems.append(f'{iid}: {used} web searches, only {n} allowed')
        links = x.get('links') if isinstance(x.get('links'), list) else []
        if len(links) > LINKS_PER_PLACE:
            problems.append(f'{iid}: {len(links)} links, at most {LINKS_PER_PLACE}')
        for ln in links[:LINKS_PER_PLACE]:
            u = str((ln or {}).get('url') or '')
            if not re.match(r'https?://[^\s/]+\.[^\s/]+', u):
                problems.append(f'{iid}: "{u[:60]}" is not a web address')
            elif SEARCH_PAGE.search(urllib.parse.urlparse(u).path + '?' + urllib.parse.urlparse(u).query):
                problems.append(f'{iid}: {u[:80]} is a search page, give the page of one GIF')
            elif u in seen:
                problems.append(f'{iid}: {u[:80]} was given twice')
            seen.add(u)
    total = sum(int(x.get('searches') or 0) for x in ans.values() if isinstance(x.get('searches'), int))
    if total > budget():
        problems.append(f'{total} web searches in all, at most {budget()} a video (settings "gif_hunt_max")')
    if not quiet:
        print('PROBLEM: ' + '\nPROBLEM: '.join(problems) if problems else
              f'-> the hunt answers are fine: {sum(len(x.get("links") or []) for x in ans.values())} page link(s), '
              f'{total} web search(es)')
    return problems


def run(pdir):
    """`broll <project> --hunt`: the inputs when nothing was answered yet; with answers: fetch the pages, add each GIF as a
    candidate of its place, new judge sheets for those places."""
    from . import broll
    pdir = Path(pdir)
    if not on():
        print('-> the GIF hunt is off ("gif_hunt": false, or "hunt" is not in "broll_gif_sources")')
        return
    plan = load_json(pdir / 'plan.json', {}) or {}
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    if not finds:
        print(f'-> no search yet: python run.py broll {pdir.name}')
        return
    paths = write_inputs(pdir)             # (an input that changed loses its old answer)
    if not paths:
        print('-> no place is empty: nothing to hunt for')
        return
    answered = _answers(pdir)
    if not answered:
        print(f'-> {len(_allowed(pdir))} empty place(s), {len(paths)} hunt input(s): broll/hunt/hunt-NN.txt\n'
              'next: one editkaro-broll-researcher helper per file (all at once; the file says "GIF HUNT"), then  '
              f'python run.py broll {pdir.name} --hunt --check  and  python run.py broll {pdir.name} --hunt')
        return
    if check(pdir, quiet=True):
        check(pdir)
        return
    items = {it['id']: it for it in plan.get('items', [])}
    changed = set()
    for iid, x in answered.items():
        it, f = items.get(iid), finds.get(iid)
        if not it or not f or f.get('hunted'):
            continue
        links = [str((ln or {}).get('url')) for ln in (x.get('links') or [])[:LINKS_PER_PLACE] if (ln or {}).get('url')]
        found = fetch(it, links, f)
        f['hunted'] = True
        f['tried'] = (f.get('tried') or []) + [{'source': 'the GIF hunt', 'query': f"{int(x.get('searches') or 0)} web search(es)",
                                                'results': len(found)}]
        if found:
            keep = [c for c in f.get('candidates') or [] if c.get('still')]      # pictures stay beside the GIFs
            f['candidates'] = [{**c, 'c': f'C{k}'} for k, c in enumerate((found[:broll.SHEET_SHOWN] + keep)[:6], 1)]
            f['suggest'], f['status'] = 'C1', 'weak'
            changed.add(iid)
        print(f"   {iid}: {len(links)} page(s), {len(found)} GIF(s)", flush=True)
    save_json(pdir / 'broll' / 'finds.json', finds)
    if changed:
        broll.sheets(pdir, plan, finds, changed)
        print(f'-> {len(changed)} place(s) now have a GIF to judge: one editkaro-asset-judge helper per new broll/judge-NN.txt, '
              f'then  python run.py broll {pdir.name} --place')
    else:
        print('-> the hunt found no GIF for any place: the purple cards stay')


def fetch(item, links, find):
    """The GIFs of these page links (the page reader, kept as MP4s) as the judge's candidates for the place, best first.
    A link that is not a GIF or short clip (a YouTube video ...) is left out: code searched YouTube already."""
    from . import assets, broll, downloads
    got = []
    downloads.prefetch(assets.link_jobs(links))      # 2.1.0 (vision 009): the pages and their GIFs a few at a time
    for u in links:
        videos, _ = assets.given_sources([u], [], found=True)
        for v in videos:
            if v.get('gif') and v['asset'] not in {g['id'] for g in got}:
                got.append({'id': v['asset'], 'file': v['video'], 'title': v['title'], 'official': False,
                            'site': v.get('site'), 'height': assets.height_of(Path(v['video'])), 'found': True, 'hunted': True})
    return broll._gif_score(item, [item.get('what', '')], float(item.get('dur', 3.0) or 3.0), got, 'hunt')
