"""EK-041 The memes, sounds and music stay fresh: a weekly look at what is new and what India plays now.

    python run.py fun --fresh            the look now (nothing when it was done today; --again: all the same)

By itself it runs beside a stream's own steps when the last look is over a week old (settings "fun_fresh_days", "fun_fresh": false = only by hand),
and tells him one line. Three things:
1. The lists of what is played now: what the library has gets today's date as "last seen popular", a new name comes in.
2. The catalogues' new clips since the last look.
3. What the newest videos of the channels he likes use and the library lacks is looked for in the catalogues (EK-045: funlook.py has those videos watched,
   once a week; with "fun_now": false once a month, here).
Every new thing goes the same way as all the others (funfetch.py: fetched slowly, looked at, only the good ones in). What no list has shown for
120 days and no video of his used is "going out of fashion": offered last, never deleted.

Where it looks is fun/sources.json on this computer (no web address is part of EditKaro; without it, EK-049: funfill.weekly()):
{"popular": [{"url": "https://.../?page={n}", "pages": 5, "each": "a pattern with (?P<url>...) and (?P<name>...)"}], "catalogues": [{"url": "a video sitemap"}],
 "watch": ["a channel's link"], "strict": ["an owner's name"]}
"""
import datetime
import html
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

from . import fun, funfetch, funlib
from .common import ROOT, load_json, save_json, settings

FADE_DAYS = 120
QUIET_DAYS = 30                # `final` says it when nothing new came for so long
WATCH_DAYS = 30
NEW_MOST = 40                  # new files in one look: a week's news, not a site
CLIP_S = 14.0                  # a longer clip is no meme
TOP = 120                      # of a popular list


def today():
    return datetime.date.today()


def file_():
    return fun.home() / 'fresh.json'


def state():
    return load_json(file_(), {}) or {}


def days_since(day):
    try:
        return (today() - datetime.date.fromisoformat(str(day)[:10])).days
    except ValueError:
        return 10 ** 6


def due():
    """Is it time for the look? By the list of where to look, or for a library that began with the first set (EK-049)."""
    cfg, src = settings(), funfetch.sources()
    if not (src.get('popular') or src.get('catalogues')):         # EK-049: a library that began with the first set has a look of its own
        from . import funfill
        return cfg.get('fun_fresh', True) is not False and funfill.weekly_due(cfg.get('fun_fresh_days', 7))
    return cfg.get('fun_fresh', True) is not False and days_since(state().get('last')) >= float(cfg.get('fun_fresh_days', 7))


# ---------------------------------------------------------------- what the lists say

def popular(src, read=None):
    """[{'url', 'title', 'page', 'rank', 'popular'}] of the sounds that are played now, the most played first."""
    read, out, seen = read or funfetch.read, [], set()
    for site in src.get('popular') or []:
        for n in range(1, int(site.get('pages', 1)) + 1):
            page = site['url'].replace('{n}', str(n))
            text = read(page).decode('utf-8', 'replace')
            for m in re.finditer(site['each'], text, re.S):
                url = urllib.parse.urljoin(page, html.unescape(m['url']))
                if url not in seen:
                    seen.add(url)
                    out.append({'url': url, 'title': ' '.join(html.unescape(re.sub(r'<[^>]+>', '', m['name'])).split()), 'page': page.split('?')[0]})
    for k, x in enumerate(out, 1):
        x.update(rank=k, popular=max(20, 100 - k // 2))
    return out[:TOP]


def catalogue(src, read=None):
    """[{'url', 'title', 'page', 's', 'views', 'day'}]: every short clip of the catalogues, the newest first."""
    read, out = read or funfetch.read, []
    for site in src.get('catalogues') or []:
        text = read(site['url']).decode('utf-8', 'replace')
        for u in re.findall(r'<url>(.*?)</url>', text, re.S):
            def tag(t):
                m = re.search(rf'<{t}>(.*?)</{t}>', u, re.S)
                return html.unescape(m[1]).strip() if m else ''
            s = float(tag('video:duration') or 0)
            if tag('video:content_loc') and 0 < s <= CLIP_S:
                title = re.sub(r'(?i)\b(meme|video|download|template|clip|free|hd)s?\b', '', tag('video:title'))
                out.append({'url': tag('video:content_loc'), 'title': ' '.join(title.split()).strip(' -|'), 'page': tag('loc'), 's': s, 'views': int(tag('video:view_count') or 0), 'day': tag('video:publication_date')[:10]})
    return sorted(out, key=lambda x: x['day'], reverse=True)


def by_source():
    """{the address a thing came from: its id}, for everything that was ever fetched here."""
    return {x['url']: x.get('taken') for x in funfetch.state().values() if x.get('url')}


def wanted_now(src, say):
    """What the newest videos of the channels he likes used, twice or more, or with a line of its own: [words]; None when Gemini had
    no time (tried again next week)."""
    from . import assets, funlearn, funlook, funnow, youtube
    if funnow.allowed():                                     # EK-045: the weekly look had them watched already
        return [x['words'] for x in funlook.doc().get('used') or [] if x['kind'] in ('meme_full', 'meme_over', 'meme_sound') and len(x['words']) > 6] or None
    out, keys = [], assets.keys_now('gemini')
    if not keys or not funlearn.ways(keys, 1):
        return None
    for link in src.get('watch') or []:
        r = youtube.run('--flat-playlist', '--playlist-end', '3', '--print', '%(id)s', link, timeout=120, tell=False)
        for vid in [x.strip() for x in (r.stdout or '').splitlines() if re.fullmatch(r'[\w-]{11}', x.strip())]:
            if (funlearn.folder() / f'{vid}.json').exists():
                continue
            doc = funlearn.watch(vid, funlearn.folder(), turns=3, say=say)
            if doc is None:                                  # (busy or used up: no time is lost on the others)
                return out or None
            out += [i.get('words') or i.get('name') for i in doc.get('items') or [] if i['kind'] in ('meme_full', 'meme_over', 'meme_sound') and len(str(i.get('words') or i.get('name') or '')) > 6]
    return out


def _looked_since(watched):
    """EK-045: did the weekly look have new videos watched since then?"""
    from . import funlook, funnow
    return funnow.allowed() and str(funlook.doc().get('day') or '') > str(watched or '')


def like(words, clips):
    """The clip of a catalogue whose title says these words, or None."""
    ws = {w for w in funfetch.words_key(words).split() if len(w) > 2}
    best = max(((len(ws & set(funfetch.words_key(x['title']).split())) / max(1, len(ws)), x['views'], k) for k, x in enumerate(clips)), default=None)
    return clips[best[2]] if best and len(ws) >= 2 and best[0] >= 0.75 else None


# ---------------------------------------------------------------- the look

def fade():
    """What no list has shown for 120 days and no video used in that time goes to the end; what is played again comes back. -> (out, back)"""
    used = {}
    for u in funlib.uses():
        used[u['thing']] = max(used.get(u['thing'], ''), str(u['day'] or ''))
    out, back = [], []
    for r in funlib.rows():
        if r['kind'] == 'music' or r.get('gone') or r.get('popular') is None:      # (music and plain effects have no fashion)
            continue
        last = max(str(r.get('seen') or ''), str(r.get('added') or ''), used.get(r['id'], ''))
        if days_since(last) > FADE_DAYS:
            out.append(r['id'])
        elif r.get('state') == 'fading':
            back.append(r['id'])
    return funlib.mark(out, state='fading'), funlib.mark(back, state='')


def fresh(again=False, say=print, read=None):
    """The look. -> the line for him."""
    s, src, day = state(), funfetch.sources(), today().isoformat()
    if s.get('last') == day and not again:
        return f"the memes and sounds were looked at today already: {s.get('line') or 'nothing new'}"
    if not (src.get('popular') or src.get('catalogues')):
        from . import funfill
        return funfill.weekly(say) if funfill.mine() else 'no place to look for new memes yet: the first set comes with your first gaming video, or now: python run.py fun --fill'
    had, new, troubles = by_source(), [], []
    try:
        now = popular(src, read)
        funlib.mark([had[x['url']] for x in now if had.get(x['url'])], seen=day)
        new += [x for x in now if x['url'] not in had]
    except Exception as e:                                   # (a site that is down never stops an edit)
        troubles.append(f'{type(e).__name__}: {str(e)[:80]}')
    clips = []
    try:
        clips = catalogue(src, read)
        since = s.get('last') or day                         # (the first look: the clips of before were chosen by hand)
        new += [x for x in clips if x['url'] not in had and x['day'] >= (datetime.date.fromisoformat(since) - datetime.timedelta(days=2)).isoformat()]
    except Exception as e:
        troubles.append(f'{type(e).__name__}: {str(e)[:80]}')
    watched = s.get('watched')
    if src.get('watch') and (days_since(watched) >= WATCH_DAYS or _looked_since(watched)):
        try:
            left = [x for x in clips if x['url'] not in had]
            wanted = wanted_now(src, say)
            new = [x for w in wanted or [] if not fun.find(w) and (x := like(w, left))] + new
            watched = watched if wanted is None else day
        except Exception as e:
            troubles.append(f'{type(e).__name__}: {str(e)[:80]}')
    from . import funsame, funshelves
    if funshelves.cared():                                   # EK-054: a clip whose line is there already is not fetched again (a short title says too little)
        have = funshelves.there()
        new = [x for x in new if not x.get('s') or len(''.join(funsame.sound(x['title']))) < funsame.LONG or not funsame.of(x['title'], have)]
    new = list({x['url']: x for x in new}.values())[:NEW_MOST]
    before = {r['id'] for r in funlib.rows()}
    if new:
        funfetch.get([{**x, 'id': 'n-' + funfetch.key_of(x['url'])[:48]} for x in new], say=say)
    if new or funfetch.waiting():                            # (what Gemini had no time for the last time, too)
        funfetch.look(say=say, turns=4)
        funfetch.take(say=say)
    got = [r for r in funlib.rows() if r['id'] not in before]
    out, _ = fade()
    n = sum(r['kind'] == 'sound' for r in got)
    line = (f"{len(got) - n} new meme{'s' * (len(got) - n != 1)}, {n} new sound{'s' * (n != 1)} in the library" if got else 'no new memes or sounds this week') + (f'; {out} went out of fashion (offered last)' if out else '')
    if waits := len(funfetch.waiting()):
        line += f'; {waits} more wait until Gemini has time to look at them'
    if troubles and not got:
        line = f'the lists of new memes could not be read now ({troubles[0]}): tried again next time'
    kept = {**s, 'watched': watched, 'line': line, 'told': False}
    if not (troubles and not got):
        kept['last'] = day
    if got:
        kept['got'] = day
    fun.home().mkdir(parents=True, exist_ok=True)
    save_json(file_(), kept)
    return line


def beside():
    """Started at the beginning of a stream's edit, in a process of its own when the look is due: nothing waits for it. -> started?"""
    if not due() or state().get('begun') == today().isoformat():
        return False
    save_json(file_(), {**state(), 'begun': today().isoformat()})
    from . import funfill, funnow
    if funfill.mine() and not funnow.allowed():              # EK-049: nobody's list here: a helper looks up what is popular (EK-045: stream.step asks for it)
        funfill.scout()
    log = open(fun.home() / 'fresh.log', 'w', encoding='utf-8')
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS} if sys.platform == 'win32' else {'start_new_session': True}
    subprocess.Popen([sys.executable, '-X', 'utf8', '-m', 'editkaro.fun', '--fresh'], cwd=str(ROOT), stdout=log, stderr=log, stdin=subprocess.DEVNULL, **flags)
    print('   (new memes and sounds are looked for beside this, a few minutes)', flush=True)
    return True


def tell():
    """The line of the last look, once."""
    from . import funfill
    if first := funfill.tell():                              # EK-049
        return first
    s = state()
    if not s.get('line') or s.get('told', True):
        return None
    save_json(file_(), {**s, 'told': True})
    return s['line']


def quiet_note():
    """For `final`: nothing new came for a month."""
    s, src = state(), funfetch.sources()
    last = s.get('got') or max((str(r.get('added') or '') for r in funlib.rows()), default='')
    if not (src.get('popular') or src.get('catalogues')) or not last or days_since(last) < QUIET_DAYS or settings().get('gaming_fun', True) is False:
        return None
    return f'the memes and sounds got nothing new for {days_since(last)} days: python run.py fun --fresh'
