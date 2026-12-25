"""EK-024: newer and clearer official footage for the places the B-roll library covers already.

    python run.py library --fresh [title] [--dry]     when a title was last checked and what is new (it asks now; --dry writes
                                                       nothing); without a title: every title checked so far
    python run.py broll <project> --fresh [--dry]      "fresh footage": every title of this video is checked now, whatever its
                                                       date, then the search (--dry: only shown, nothing fetched or written)

A covered place skips the internet, so the library never saw what came out since. Now, at a video's first search:
  1. the titles of THIS video that are due are checked: 7 days after the last time for a title that is not out yet or came out
     less than 18 months ago, 30 days for the others (settings "fresh_days_new", "fresh_days_old");
  2. TMDB's list of a title's videos (one question), then the newest videos of the official channels its library clips came
     from (YouTube's own feed: no key, no page). Official = on data/official_channels.txt, never a word in a title;
  3. at most 2 new videos for a title, and FETCH_MOST for the whole video, are fetched, and only when one names a place's
     character or shows what the place asks for. They go to the judge BESIDE the library's clips: the place stays covered;
  4. the rest is one line: "3 newer official videos of Ramayan (1987), not needed here".
The climb (settings "library_climb"): a character whose best clip is not official yet (lowquality.STEPS) gets a short search
for an official one too, in every video that names them, the worst first, CLIMBS_MOST characters a video.

Everything keeps EK-017's pace: the fetches go through assets.search_copy, and while YouTube refuses, nothing is asked of it.
Nothing at all happens with settings or project.json "library_fresh": false, or with quick B-roll ("research": "quick").
What was found: broll/research/fresh.json (this video) and the table `checks` (every video). No title of his edit, and no
word of it, goes anywhere: only a film's name or number, as in any search.
"""
import datetime
import json
import os
import re
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .common import load_json, save_json, settings

FILE = 'fresh.json'                # in broll/research/
DAYS_NEW, DAYS_OLD = 7, 30         # settings "fresh_days_new", "fresh_days_old"
NEW_FOR = 548                      # a title is new for 18 months after it came out
LATE_DAYS = 14                     # TMDB hears of a video some days late: this far before the last check is looked at too
PER_TITLE = 2                      # new videos fetched for one title ...
FETCH_MOST = 8                     # ... and for one video of his
CLIMBS_MOST = 6                    # characters searched for an official clip, in one video of his
PLACES_MOST = 6                    # places one new video goes to, when it names none of their characters
FEEDS_MOST = 3                     # official channels asked for one title
ASK_CHANNEL_MOST = 12              # TMDB's newest videos whose channel is looked up, for one title
KEPT = 40                          # new videos remembered for a title
LONGEST_S = 900                    # a longer one is a whole programme, not a clip
CHECK_S = 45                       # the whole check stops asking after this; the rest is for the next video
FEED = 'https://www.youtube.com/feeds/videos.xml'
OEMBED = 'https://www.youtube.com/oembed'
NAME_NOISE = set('doctor captain black white green golden king queen lord lady mister miss professor agent general colonel major prince '
                 'princess young little great brother sister father mother uncle master'.split())     # no one's own word in a name
KINDS = {'clip': 3, 'trailer': 2, 'teaser': 2, 'featurette': 1, 'behind the scenes': 1}     # the best for B-roll first
NOT_FOOTAGE = re.compile(r'#shorts?\b|\b(?:red carpet|world premiere|interview|podcast|quiz|unboxing|asmr|giveaway|soundtrack|'
                         r'original score|lyric(?:al|s)?|livestream|live stream|full (?:movie|episode)|reacts?|reaction|behind the mic|tickets?|'
                         r'box office|conversation|sits? down|talks? about|on (?:joining|playing|working|becoming)|acting|press (?:tour|conference)|'
                         r'panel|cast (?:plays?|answers?|on|talks?))\b|\bq ?& ?a\b|#1 (?:movie|film)\b', re.I)


class NoAnswer(RuntimeError):
    """The site did not answer: asked again next time, never a stop."""


def _on(name, pdir=None):
    if os.environ.get('EDITKARO_FRESH') == 'off':       # the tests: never online, unless one brings its own stand-ins
        return False
    project = load_json(Path(pdir) / 'project.json', {}) or {} if pdir else {}
    return settings().get(name, True) is not False and project.get(name) is not False


def on(pdir=None):
    """settings (or this video's project.json) "library_fresh", default on; never with quick B-roll or without the library."""
    from . import libraryfirst, research
    return _on('library_fresh', pdir) and libraryfirst.on() and (pdir is None or research.mode(pdir) != 'quick')


def climb_on(pdir=None):
    from . import libraryfirst, lowquality, research
    return lowquality.climb_on() and _on('library_climb', pdir) and libraryfirst.on() and \
        (pdir is None or research.mode(pdir) != 'quick')


def asked_for(pdir):
    """He said "fresh footage" for this video: project.json "fresh": true."""
    return bool((load_json(Path(pdir) / 'project.json', {}) or {}).get('fresh'))


def _today():
    return datetime.date.today()


def _date(text):
    try:
        return datetime.date.fromisoformat(str(text or '')[:10])
    except ValueError:
        return None


def _days(name, default):
    v = settings().get(name, default)
    return v if isinstance(v, (int, float)) and v >= 0 else default


def said_date(text):
    d = _date(text)
    return f'{d.day} {d:%b %Y}' if d else '?'


# ---------------------------------------------------------------- when a title is due

def next_day(released, year=None, today=None):
    """The day a title is due again: soon for one that is not out yet or came out less than 18 months ago."""
    today = today or _today()
    day = _date(released) or (datetime.date(int(year), 12, 31) if year else None)
    new = day is not None and (today - day).days < NEW_FOR
    return today + datetime.timedelta(days=_days('fresh_days_new', DAYS_NEW) if new else _days('fresh_days_old', DAYS_OLD))


def is_due(check, today=None):
    return not check or not _date(check.get('next')) or _date(check['next']) <= (today or _today())


def checks(con):
    """{title id: its row of `checks`, `found` as a list}."""
    cols = ('title', 'name', 'tmdb', 'released', 'last', 'newest', 'next', 'found')
    out = {}
    for row in con.execute(f'SELECT {", ".join(cols)} FROM checks'):
        r = dict(zip(cols, row))
        out[r['title']] = {**r, 'found': json.loads(r['found'] or '[]')}
    return out


def _keep(con, rows):
    from .assets import TMDB_DAYS                    # (TMDB's terms: its answers are forgotten after 6 months)
    con.execute('DELETE FROM checks WHERE last < ?', ((_today() - datetime.timedelta(days=TMDB_DAYS)).isoformat(),))
    for r in rows:
        con.execute('INSERT OR REPLACE INTO checks (title, name, tmdb, released, last, newest, next, found) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?)', (*(r.get(k) for k in ('title', 'name', 'tmdb', 'released', 'last',
                                                                             'newest', 'next')),
                                                        json.dumps(r['found'], ensure_ascii=False)))


# ---------------------------------------------------------------- the titles

def title_of(tree, sid):
    """{'id', 'name', 'title', 'year', 'tmdb'} of one of the library's titles."""
    t = tree.titles[sid]
    key = str(t['note'].get('id') or '')
    return {'id': sid, 'name': tree.names.get(sid, t['title']), 'title': t['title'], 'year': t['year'] or t['note'].get('year'),
            'tmdb': key if key.startswith(('movie/', 'tv/')) else None}


def titles_of(items, tree):
    """[title with 'items': the places that ask for it] of a plan, in the plan's order. A place whose film the library does
    not know as a title is left to its own search."""
    from . import broll
    out = {}
    for it in items:
        if it.get('dropped') or it.get('mine') or not broll.wants_footage(it):
            continue
        place = tree.place(it) if tree else None
        for sid in sorted((place or {}).get('titles') or ()):
            out.setdefault(sid, {**title_of(tree, sid), 'items': []})['items'].append(it)
    return list(out.values())


# ---------------------------------------------------------------- the questions (TMDB, the feeds, one name)

def _get(url, params=None):
    from . import assets
    if assets._no_net_in_tests():
        raise NoAnswer('no internet in the tests')
    return assets._get(url, params, timeout=15)


def tmdb_videos(key):
    """(the day it came out or the last episode's, [its official videos on YouTube]) from TMDB, one question."""
    from . import librarytree
    try:
        d = librarytree.tmdb('/' + key, append_to_response='videos', include_video_language='en,hi,null')
    except librarytree.Unreachable as e:
        raise NoAnswer(str(e))
    coming = (d.get('next_episode_to_air') or {}).get('air_date')
    released = d.get('release_date') or coming or d.get('last_air_date') or d.get('first_air_date')
    out = []
    for v in (d.get('videos') or {}).get('results') or []:
        if v.get('site') == 'YouTube' and v.get('official') and re.fullmatch(r'[\w-]{11}', str(v.get('key') or '')):
            out.append({'id': v['key'], 'title': v.get('name') or '', 'date': str(v.get('published_at') or '')[:10],
                        'kind': str(v.get('type') or '').lower(), 'height': v.get('size') if isinstance(v.get('size'), int) else None})
    return released, out


def feed(cid):
    """A channel's newest long videos from YouTube's feed -> [{'id', 'title', 'channel', 'channel_id', 'date'}]. The feed of
    its long videos first (no Shorts), then the one of everything; when neither answers, yt-dlp's list of the channel."""
    err = None
    for params in ({'playlist_id': 'UULF' + cid[2:]}, {'channel_id': cid}):
        try:
            x = _get(FEED, params).decode('utf-8', 'replace')
        except NoAnswer:
            raise
        except Exception as e:                          # (it says 404 for hours now and then: no word about the channel)
            err = e
            continue
        out = []
        for entry in re.findall(r'<entry>(.*?)</entry>', x, re.S):
            get = lambda tag: _plain((re.search(rf'<{tag}>(.*?)</{tag}>', entry, re.S) or [None, ''])[1])  # noqa: E731,B023
            if get('yt:videoId') and '/shorts/' not in entry:
                out.append({'id': get('yt:videoId'), 'title': get('title'), 'channel': get('name'), 'channel_id': cid,
                            'date': get('published')[:10], 'kind': ''})
        return out
    return _listing(cid, err)


def _plain(s):
    import html
    return html.unescape(s or '').strip()


def _listing(cid, err=None):
    """The second way: the channel's page through yt-dlp (its dates are about right only)."""
    from . import assets, youtube
    if youtube.resting():
        raise NoAnswer('YouTube refuses for now')
    r = assets.ytdlp('--flat-playlist', '--playlist-items', '1-20', '--extractor-args', 'youtubetab:approximate_date',
                     '--print', '%(id)s\t%(title)s\t%(upload_date)s\t%(playlist_channel)s',
                     f'https://www.youtube.com/channel/{cid}/videos', timeout=60)
    out = []
    for ln in (r.stdout or '').splitlines():
        vid, title, day, name = (ln.split('\t') + [''] * 4)[:4]
        if re.fullmatch(r'[\w-]{11}', vid):
            date = f'{day[:4]}-{day[4:6]}-{day[6:8]}' if re.fullmatch(r'\d{8}', day) else ''
            out.append({'id': vid, 'title': title, 'channel': name if name != 'NA' else '', 'channel_id': cid, 'date': date, 'kind': ''})
    if r.returncode != 0 or not out:
        raise NoAnswer(f'the channel did not answer ({err})')
    return out


def who_posted(vid):
    """(the video's title, its channel's name) by YouTube's own preview answer (no page, no key); None when it can't be shown
    elsewhere, is private or gone."""
    try:
        d = json.loads(_get(OEMBED, {'format': 'json', 'url': f'https://www.youtube.com/watch?v={vid}'}))
        return str(d.get('title') or ''), str(d.get('author_name') or '')
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403, 404):
            return None
        raise NoAnswer(f'YouTube: {e.code}')
    except NoAnswer:
        raise
    except Exception as e:
        raise NoAnswer(f'YouTube: {type(e).__name__}')


def channels_of(titles, tree):
    """{title id: [channel ids]}: the official channels a title's library clips came from (its franchise's too), most clips
    first. The ids: from the record itself, else from data/official_channels.txt."""
    from collections import Counter
    from . import assets, library
    ids = {n.lower(): cid for cid, n in assets.official_ids().items()}
    count = {t['id']: Counter() for t in titles}
    fr = {t['id']: tree.part_of.get(t['id'], set()) for t in titles}
    with library.connect() as con:
        for aid, channel, data in con.execute('SELECT id, creator, data FROM sources WHERE official = 1'):
            cid = json.loads(data or '{}').get('channel_id') or ids.get(str(channel or '').lower())
            b = tree.branch(aid)
            if not cid or not b or not assets.is_official(channel, None, channel_id=cid):
                continue
            for t in titles:
                count[t['id']][cid] += 3 if t['id'] in b[0] else 1 if b[1] & fr[t['id']] else 0
    return {k: [c for c, n in v.most_common(FEEDS_MOST) if n] for k, v in count.items()}


def ask(titles, tree, since, have, limit_s=CHECK_S):
    """The newest official videos of these titles -> {title id: {'released', 'videos', 'official', 'heard'}}. since: {title id:
    the day from which a video is new}; have: the library's ids. 'official' (for the climb): TMDB's whole list. Never raises."""
    from . import assets
    from .librarytree import Namer
    end = time.time() + limit_s
    out = {t['id']: {'released': None, 'videos': [], 'official': [], 'heard': False, 'asked': bool(t['tmdb'])} for t in titles}

    def each(fn, xs):
        """{x: the answer, or the NoAnswer}, a few at once, none after the time is up."""
        def one(x):
            if time.time() > end:
                return x, NoAnswer('no time left')
            try:
                return x, fn(x)
            except NoAnswer as e:
                return x, e
        with ThreadPoolExecutor(max_workers=4) as ex:
            return dict(ex.map(one, xs))
    keyed = each(tmdb_videos, list(dict.fromkeys(t['tmdb'] for t in titles if t['tmdb'])))
    look = {}
    for t in titles:
        got = keyed.get(t['tmdb'])
        if isinstance(got, tuple):
            o = out[t['id']]
            o['released'], o['official'], o['heard'] = got[0], got[1], True
            new = [v for v in got[1] if v['date'] >= since[t['id']] and f"yt:{v['id']}" not in have and usable(v)]
            look[t['id']] = sorted(new, key=lambda v: (KINDS.get(v['kind'], 0), v['date']), reverse=True)[:ASK_CHANNEL_MOST]
    posted = each(who_posted, list(dict.fromkeys(v['id'] for vs in look.values() for v in vs)))
    names, named = {n.lower(): cid for cid, n in assets.official_ids().items()}, {}
    for t in titles:
        for v in look.get(t['id']) or []:
            got = posted.get(v['id'])
            if isinstance(got, NoAnswer):
                out[t['id']]['heard'] = False                 # (asked again next time)
            elif got and assets.is_official(got[1], got[0]) and usable({**v, 'title': got[0]}):
                out[t['id']]['videos'].append({**v, 'title': got[0], 'channel': got[1], 'channel_id': names.get(got[1].lower())})
                if names.get(got[1].lower()):
                    named.setdefault(t['id'], []).append(names[got[1].lower()])
    chans = channels_of(titles, tree)
    chans = {k: list(dict.fromkeys(v + named.get(k, [])))[:FEEDS_MOST] for k, v in chans.items()}
    fed, namer = each(feed, list(dict.fromkeys(c for cs in chans.values() for c in cs))), Namer(tree)
    ok = {c: [v for v in got if assets.is_official(v['channel'], None, channel_id=v['channel_id'])]
          for c, got in fed.items() if not isinstance(got, NoAnswer)}
    of = {v['id']: set(namer.titles_in(v['title'])) or set(namer.franchises_in(v['title'])) for vs in ok.values() for v in vs}
    for t in titles:
        o = out[t['id']]
        o['heard'] = o['heard'] or any(c in ok for c in chans[t['id']])
        o['asked'] = o['asked'] or bool(chans[t['id']])
        whole = tree.part_of.get(t['id'], set()) if tree.is_whole(t['id']) else set()
        for v in (v for c in chans[t['id']] for v in ok.get(c, [])):
            if v['date'] >= since[t['id']] and f"yt:{v['id']}" not in have and usable(v) and of[v['id']] & ({t['id']} | whole) \
                    and v['id'] not in {x['id'] for x in o['videos']}:
                o['videos'].append({**v, 'kind': kind_of(v['title'])})
        o['videos'].sort(key=lambda v: v['date'], reverse=True)
    return out


def kind_of(title):
    t = str(title or '').lower()
    return next((k for k, w in (('teaser', 'teaser'), ('trailer', 'trailer'), ('clip', 'clip'), ('clip', 'scene'),
                                ('behind the scenes', 'behind the scenes'), ('featurette', 'featurette')) if w in t), '')


def usable(v):
    """Footage, by its title: not a Short, an interview, a red carpet, a song's words ..."""
    from .assets import NOT_OTHERS
    return not NOT_FOOTAGE.search(v.get('title') or '') and not (NOT_OTHERS.search(v.get('title') or '') and not v.get('kind') in KINDS)


# ---------------------------------------------------------------- does a new video belong to a place?

def names_him(title, name):
    """The title names this person or character: "Unleashing the Jatayu", "the wrath of Ravan" too (names_it's rule about
    "the" and "of" is for the names of films: "The War of the Roses" is not "The Roses")."""
    from .assets import names_it
    return names_it(title, name) or names_it(re.sub(r'\b(?:the|of)\b', ' ', str(title or ''), flags=re.I), name)


def fits(item, v, title, new=False):
    """How well a new official video of a place's own title fits the place: 0 not at all; it names the character or the actor
    ("The Rage of Ravan": one telling word of the name will do, the film is known), or shares a telling word with what the
    place asks for; a new trailer or teaser of a title that is not old fits a little. A title that is only a slogan
    ("Leaps of joy") is an advert full of writing: one word shared is not enough."""
    from . import searchsteps as ss
    from .broll import who_of
    from .libraryfirst import TITLE_KINDS, TITLE_NOISE, _tokens
    names = [n for x in who_of(item) if x for n in ss.variants(x, item.get('need') if isinstance(item.get('need'), dict) else {})]
    own = {w for x in names + [title] for w in _tokens(x)}
    asked = set(_tokens(' '.join([str(item.get('what') or ''), str(item.get('also_ok') or '')] + [str(x) for x in item.get('look_for') or []]
                                 + [str(q) for q in item.get('search') or []]), own))
    words = len((asked - TITLE_NOISE - TITLE_KINDS) & set(_tokens(v['title'], own)))
    them = any(names_him(v['title'], n) for n in names)
    trailer = kind_of(v['title']) in ('trailer', 'teaser')
    part = not them and any(len(w) > 3 and w not in NAME_NOISE for w in
                            {w for x in names for w in _tokens(x)} & set(_tokens(v['title'], set(_tokens(title)))))
    if not (them or part) and (v.get('kind') not in ('clip', 'trailer', 'teaser') or words < 2 and not kind_of(v['title'])):
        return 0
    return 3 * them + 2 * part + words + (1 if trailer and (new or asked & TITLE_KINDS) else 0)


def choose(titles, found, new=()):
    """The new videos worth fetching: [{**video, 'of', 'title_name', 'for': [places], 'points'}], at most PER_TITLE a title and
    FETCH_MOST in all, and {title id: how many are not needed here}."""
    out, left = [], {}
    for t in titles:
        rows = []
        for v in found.get(t['id']) or []:
            pts = {it['id']: fits(it, v, t['title'], t['id'] in new) for it in t['items']}
            best = max(pts.values(), default=0)
            if best:
                here = sorted((i for i, p in pts.items() if p and p >= min(3, best)), key=lambda i: -pts[i])
                rows.append({**v, 'of': t['id'], 'title_name': t['name'], 'points': best,
                             'for': here if best >= 3 else here[:PLACES_MOST]})
        rows.sort(key=lambda v: (v['points'], KINDS.get(v['kind'], 0), v['date']), reverse=True)
        out += rows[:PER_TITLE]
        left[t['id']] = len(found.get(t['id']) or []) - len(rows[:PER_TITLE])
    out.sort(key=lambda v: (v['points'], v['date']), reverse=True)
    for v in out[FETCH_MOST:]:
        left[v['of']] += 1
    return out[:FETCH_MOST], left


# ---------------------------------------------------------------- the check

def _since(t, check, tree):
    """The day from which a video of this title is new: a little before the last check; the first time, the day the library last
    got something of it."""
    from . import library
    day = _date((check or {}).get('last'))
    if day is None:
        with library.connect() as con:
            dates = [d for aid, d in con.execute('SELECT id, discovered FROM sources WHERE discovered IS NOT NULL')
                     if (b := tree.branch(aid)) and t['id'] in b[0]]
        day = _date(max(dates)) if dates else _today() - datetime.timedelta(days=_days('fresh_days_old', DAYS_OLD))
    return (day - datetime.timedelta(days=LATE_DAYS)).isoformat()


def check(titles, tree, everything=False, dry=False):
    """These titles checked: the ones that are due (everything: all) are asked, the others answer from the last time ->
    {'found': {title id: [new official videos]}, 'checked': [ids], 'silent': [no answer], 'nobody': [no one to ask], 'new': {ids of titles
    that are new}, 'official': {id: TMDB's list}, 'before': {id: its last row}}. dry: `checks` is not written."""
    from . import library
    with library.connect() as con:
        rows, have = checks(con), {r[0] for r in con.execute('SELECT id FROM sources')}
    due = [t for t in titles if everything or is_due(rows.get(t['id']))]
    got = ask(due, tree, {t['id']: _since(t, rows.get(t['id']), tree) for t in due}, have) if due else {}
    today, keep, out = _today(), [], {'found': {}, 'checked': [], 'silent': [], 'nobody': [], 'new': set(), 'official': {}, 'before': rows}
    for t in titles:
        old, g = rows.get(t['id']) or {}, got.get(t['id'])
        known = [v for v in old.get('found') or [] if f"yt:{v['id']}" not in have]
        released = (g or {}).get('released') or old.get('released')
        if g:
            ids, gone = {v['id'] for v in g['videos']}, {v['id']: v['out'] for v in known if v.get('out')}
            known = sorted([{**v, **({'out': gone[v['id']]} if v['id'] in gone else {})} for v in g['videos']]
                           + [v for v in known if v['id'] not in ids], key=lambda v: v['date'], reverse=True)[:KEPT]
            out['official'][t['id']] = g['official']
            if g['heard']:
                out['checked'].append(t['id'])
                keep.append({'title': t['id'], 'name': t['name'], 'tmdb': t['tmdb'], 'released': released, 'last': today.isoformat(),
                             'newest': max([v['date'] for v in known] + [old.get('newest') or '']) or None,
                             'next': next_day(released, t['year'], today).isoformat(), 'found': known})
            else:
                out['silent' if g['asked'] else 'nobody'].append(t['id'])
        if (next_day(released, t['year'], today) - today).days <= _days('fresh_days_new', DAYS_NEW):
            out['new'].add(t['id'])
        out['found'][t['id']] = [v for v in known if not v.get('out')]
    if keep and not dry:
        with library.connect(write=True) as con:
            _keep(con, keep)
    return out


def _words_of(v):
    more = ', '.join(x for x in (said_date(v['date']) if v.get('date') else '', v.get('channel')) if x)
    return f"\"{v['title'][:70]}\"" + (f' ({more})' if more else '')


def for_plan(pdir, items, snap, covered=(), everything=False, dry=False, say=None):
    """The whole check for one video of his -> what fresh.json keeps: {'made', 'videos': [the ones to fetch, each with 'for' and
    'why'], 'climbs', 'lines'}. covered: the places that go to the judge with library clips alone (the climb is for them: the
    others are searched anyway)."""
    say, started, tree = say or (lambda x: None), time.time(), snap.tree
    lines, videos, titles, got = [], [], [], {'official': {}, 'found': {}}
    if tree and on(pdir):
        titles = titles_of(items, tree)
        got = check(titles, tree, everything, dry)
        videos, left = choose(titles, got['found'], got['new'])
        videos = [{**v, 'why': 'new'} for v in videos]
        names = {t['id']: t['name'] for t in titles}
        n, quiet_ones = len(got['checked']), len(got['silent']) + len(got['nobody'])
        lines.append(f'-> newer official footage: {len(titles)} title(s) in this video, {n} checked now'
                     + (f' ({time.time() - started:.0f} s)' if n else '')
                     + (f', {len(titles) - n - quiet_ones} not due yet' if len(titles) > n + quiet_ones else '')
                     + (f', {len(got["nobody"])} without an official channel to ask' if got['nobody'] else ''))
        for v in videos:
            lines.append(f"   {v['title_name']}: {_words_of(v)}: to the judge, beside your library's clips, at {', '.join(v['for'][:8])}"
                         + (' ...' if len(v['for']) > 8 else ''))
        for tid, k in left.items():
            if k:
                lines.append(f"   {names[tid]}: {k} newer official video{'s' if k != 1 else ''}, not needed here")
        if got['silent']:
            lines.append(f"   no answer about {', '.join(names[i] for i in got['silent'][:4])}"
                         + (' ...' if len(got['silent']) > 4 else '') + ': asked again next time')
    climbs = climb(pdir, items, snap, covered, got['official'], {v['id'] for v in videos}, dry) if climb_on(pdir) else []
    for c in climbs:
        videos += c.pop('videos')
        lines.append(f"   {c['name']}: the best clip in your library is \"{c['step_words']}\"; "
                     + (f"{len(c['found'])} official video{'s' if len(c['found']) != 1 else ''} found for it, to the judge at {', '.join(c['for'][:6])}" if c['found'] else
                        'no official one found yet, searched again in your next video' if not dry else 'an official one would be searched'))
    for ln in lines:
        say(ln)
    return {'made': _today().isoformat(), 'all': bool(everything), 'videos': videos, 'climbs': climbs, 'lines': lines}


# ---------------------------------------------------------------- the climb: an official clip of a character

def climbing(items, snap, project=None):
    """The characters of these places whose best clip is not official: [{'who', 'title', 'name', 'film', 'step', 'best', 'items'}],
    the worst first, then the ones not searched for the longest; one already searched in this video is left out."""
    from . import library
    from .broll import _film_of, who_of
    from .libraryfirst import _slug
    from .lowquality import OFFICIAL
    with library.connect() as con:
        last = {}
        for who, title, proj, date in con.execute('SELECT who, title, project, date FROM climbs'):
            last.setdefault((who, title), {})[proj] = date or ''
    groups = {}
    for it in items:
        ch, actor = who_of(it)
        if not (ch or actor) or it.get('mine'):
            continue
        film, year = _film_of(it, None)
        sid = (snap.tree.find_title(film, year) if snap.tree and film else None) or (f"film:{_slug(f'{film} {year or str()}')}" if film else '')
        who = f'character:{_slug(ch)}' if ch else f'person:{_slug(actor)}'
        groups.setdefault((who, sid), {'who': who, 'title': sid, 'name': ch or actor, 'actor': actor, 'film': film, 'items': []})['items'].append(it)
    out = []
    for key, g in groups.items():
        if project in last.get(key, {}):
            continue
        names, films = snap.names_for({'names': [x for x in who_of(g['items'][0]) if x], 'films': [(g['film'], None)] if g['film'] else []})
        step, best = snap.best_step(g['items'][0], names, films)
        if step is not None and step < OFFICIAL:
            out.append({**g, 'step': step, 'best': best, 'last': max(last.get(key, {}).values(), default='')})
    return sorted(out, key=lambda g: (g['step'], g['last'], -len(g['items'])))


def official_query(g):
    return ' '.join(x for x in (g['name'], g['film'] or g['actor'], 'official clip') if x)


def climb(pdir, items, snap, covered, official, taken=(), dry=False):
    """An official clip searched for the covered characters whose best one is not: TMDB's clips and trailers that name the
    character first (no page asked), else one YouTube search, results of official channels that name it only, else what is left
    of TMDB's (a featurette: often more talk than film; one that names only the actor is an interview). What it finds is fetched
    and judged like a newer video. What was searched is written in `climbs`."""
    from . import assets, library, youtube
    from .lowquality import STEPS
    out = []
    for g in climbing([it for it in items if it['id'] in covered], snap, Path(pdir).name)[:CLIMBS_MOST]:
        names, vids, q = [n for n in (g['name'],) if n] or [g['actor']], [], ''
        if g['title'] not in official and snap.tree and g['title'] in snap.tree.titles:
            key = title_of(snap.tree, g['title'])['tmdb']             # (a title that was not due: one question, no page)
            try:
                official[g['title']] = tmdb_videos(key)[1] if key else []
            except NoAnswer:
                official[g['title']] = []
        listed = sorted((v for v in official.get(g['title']) or [] if v['id'] not in taken and v['kind'] in KINDS and usable(v)
                         and any(names_him(v['title'], n) for n in names)), key=lambda v: -KINDS[v['kind']])

        def really(vs):                                               # TMDB's, when an official channel put it out
            for v in vs:
                try:
                    by = None if dry else who_posted(v['id'])
                except NoAnswer:
                    by = None
                if len(vids) < PER_TITLE and (dry or by and assets.is_official(by[1], by[0])):
                    vids.append({**v, **({'title': by[0], 'channel': by[1]} if by else {})})
        really([v for v in listed if KINDS[v['kind']] > 1])
        if not vids and not dry:
            q = official_query(g)
            if youtube.resting():                                    # (nothing asked, nothing written: the next video asks)
                continue
            for h in assets.youtube_search(q):
                if len(vids) < PER_TITLE and assets.is_official(h.get('channel'), None, channel_id=h.get('channel_id')) \
                        and h['id'] not in taken and usable(h) and any(names_him(h['title'], n) for n in names) \
                        and (h.get('duration') or 0) <= LONGEST_S and (not g['film'] or not _another(snap, h['title'], g['title'])):
                    vids.append({**{k: h.get(k) for k in ('id', 'title', 'channel', 'channel_id', 'duration')}, 'date': '', 'kind': kind_of(h['title'])})
        if not vids and not dry:
            really([v for v in listed if KINDS[v['kind']] == 1])
        ids = [it['id'] for it in g['items']]
        if not dry:
            with library.connect(write=True) as con:
                con.execute('INSERT OR REPLACE INTO climbs (who, title, project, date, step, best, query, found) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                            (g['who'], g['title'], Path(pdir).name, _today().isoformat(), g['step'], g['best'], q or 'TMDB',
                             json.dumps([f"yt:{v['id']}" for v in vids])))
        out.append({'who': g['who'], 'title': g['title'], 'name': g['name'] + (f" ({g['film']})" if g['film'] else ''), 'step': g['step'],
                    'step_words': STEPS[g['step']], 'best': g['best'], 'for': ids, 'found': [v['id'] for v in vids],
                    'videos': [{**v, 'of': g['title'], 'title_name': g['film'] or g['name'], 'for': ids, 'why': 'climb',
                                'climb': g['name']} for v in vids]})
    return out


def _another(snap, title, sid):
    """This title surely names another film than sid."""
    if not snap.tree:
        return False
    if not hasattr(snap, '_namer'):
        from .librarytree import Namer
        snap._namer = Namer(snap.tree)
    named = snap._namer.titles_in(title)
    return bool(named) and sid not in named


# ---------------------------------------------------------------- the search: once a video, then its places

def path_of(pdir):
    from . import research
    return research.rdir(pdir) / FILE


def load(pdir):
    return load_json(path_of(pdir), {}) or {}


def marks(pdir):
    """{library id: {'for', 'date', 'why', 'climb'}} of this video's newer and clearer official videos."""
    return {f"yt:{v['id']}": v for v in load(pdir).get('videos') or [] if not v.get('out')}


def at_search(pdir, todo, finds, snap, covered, quiet=False):
    """Before the places are searched: this video's check, once (its first search), and each place's new videos in it['fresh'].
    A video of his that was searched before EK-024 is left as it is: "fresh footage" checks it."""
    path = path_of(pdir)
    if not (on(pdir) or climb_on(pdir)):
        return
    if not path.exists():
        if any(i in finds for i in (it['id'] for it in todo)):
            return
        run(pdir, todo, snap, covered, everything=asked_for(pdir), quiet=quiet)
    attach(pdir, todo)


def attach(pdir, todo):
    for it in todo:
        ids = sorted(a for a, m in marks(pdir).items() if it['id'] in m['for'])
        if ids:
            it['fresh'] = ids


def run(pdir, items, snap, covered, everything=False, dry=False, quiet=False):
    """The check made and kept in fresh.json (what an earlier one of this video found stays)."""
    from . import library
    say = None if quiet else lambda ln: print(ln, flush=True)
    try:
        doc = for_plan(pdir, items, snap, covered, everything, dry, say)
    except library.NotInTests:
        raise
    except Exception as e:                                # (never a stop: the library's clips are there)
        print(f'   ! newer footage could not be checked ({type(e).__name__}: {str(e)[:100]}); the search goes on', flush=True)
        return {}
    if not dry:
        ids = {v['id'] for v in doc['videos']}
        doc['videos'] += [v for v in load(pdir).get('videos') or [] if v['id'] not in ids]
        path_of(pdir).parent.mkdir(parents=True, exist_ok=True)
        save_json(path_of(pdir), doc)
    return doc


def pool(pdir, ids, film, seen, quiet=False):
    """The new videos for these places as sources of their subject's pool, fetched at the steady pace: [source with 'fresh' (its
    mark) and 'for']. A video that is a Short, longer than LONGEST_S or not shown in this country is left out for good."""
    from . import assets, broll, downloads, library_files
    want = [(a, m) for a, m in marks(pdir).items() if set(m['for']) & set(ids)]
    downloads.prefetch([downloads.job(assets.video_info, 'yt', a[3:], group=a) for a, _ in want if not assets.asset(a).get('height')])
    ok, gone = [], {}
    for aid, m in want:
        known = assets.asset(aid)
        if not known.get('height'):
            look = assets.video_info('yt', aid[3:])
            tall = look.get('width') and look.get('height') and look['height'] > look['width']
            why = 'a Short, or too long' if tall or (look.get('duration') or 0) > LONGEST_S else ''
            if look.get('title') is None:                    # (refused or gone: the library's clips are there)
                why = 'not shown in your country, or taken down' if library_files.classify(look.get('error'))[0] == 'gone' else None
            if why != '' and not quiet:
                print(f"   newer official footage: {_words_of(m)}: left out, {why or 'could not be read now (asked again next time)'}", flush=True)
            if why:
                gone[aid[3:]] = why
            if why != '':
                continue
            m = {**m, 'height': look.get('height') or m.get('height'), 'duration': look.get('duration'),
                 'channel': m.get('channel') or look.get('channel')}
        ok.append((aid, m))
    hits = [{'id': aid[3:], 'title': m['title'], 'channel': m.get('channel') or assets.asset(aid).get('channel'), 'official': True,
             'duration': m.get('duration'), 'channel_id': m.get('channel_id'), 'published': m.get('date') or None} for aid, m in ok]
    broll._prefetch_copies(hits, set())
    out = []
    for (aid, m), h in zip(ok, hits):
        if aid in seen:
            continue
        src = broll._fetch_source(h, film, set())
        if src:
            if m.get('height') and not assets.asset(aid).get('height'):
                assets.remember(aid, height=m['height'])
            out.append({**src, 'found': True, 'fresh': words(m), 'for': [i for i in m['for'] if i in ids]})
            if not quiet:
                print(f"   newer official footage: {_words_of({**m, 'title': m['title']})}", flush=True)
    if gone:
        doc = load(pdir)
        for v in doc.get('videos') or []:
            v.update({'out': gone[v['id']]} if v['id'] in gone else {})
        save_json(path_of(pdir), doc)
        _leave_out(gone)
    return out


def _leave_out(gone):
    """These videos ({id: why}) are never offered again, in no video of his: noted in their titles' checks."""
    from . import library
    with library.connect(write=True) as con:
        for r in checks(con).values():
            if any(v['id'] in gone for v in r['found']):
                r['found'] = [{**v, **({'out': gone[v['id']]} if v['id'] in gone else {})} for v in r['found']]
                _keep(con, [r])


def words(m):
    """The judge's words for why this one is on the sheet."""
    if m.get('why') == 'climb':
        return f"searched because your library has no official clip of {m.get('climb')} yet"
    return f"NEW, out {said_date(m.get('date'))}"


# ---------------------------------------------------------------- what he sees: library --fresh

def report(name=None, dry=False):
    """`library --fresh [title]`."""
    from . import library, librarytree
    with library.connect() as con:
        tree, rows = librarytree.Tree(con), checks(con)
    if not name:
        if not rows:
            print('-> no title was checked for newer footage yet: it happens by itself at a video\'s B-roll search')
            return []
        print(f'-> {len(rows)} title(s) checked for newer official footage:')
        for r in sorted(rows.values(), key=lambda r: r['next'] or ''):
            print(f"   {r['name']}: last checked {said_date(r['last'])}, next {said_date(r['next'])}"
                  + (f", {n} official video(s) your library does not have" if (n := sum(not v.get('out') for v in r['found'])) else ''))
        return list(rows.values())
    m = re.fullmatch(r'(.+?)\s*\((\d{4})\)', name.strip())
    sid = tree.find_title(m[1], int(m[2])) if m else tree.find_title(name)
    if not sid:
        print(f'-> your library has no title "{name}" (its titles: python run.py library --tree)')
        return []
    t = {**title_of(tree, sid), 'items': []}
    old = rows.get(sid)
    if old:
        n = (_today() - _date(old['last'])).days
        print(f"-> {t['name']}: last checked {said_date(old['last'])} ({'today' if n == 0 else f'{n} days ago'}), "
              f"due again {said_date(old['next'])}")
    else:
        print(f"-> {t['name']}: never checked before")
    got = check([t], tree, everything=True, dry=dry)
    found = got['found'][sid]
    if sid in got['silent']:
        print('   nobody answered just now: try again later')
    if sid in got['nobody']:
        print('   nobody to ask: TMDB does not know it, and no official channel is known for it (add one with its id to '
              'data/official_channels.txt)')
    before = {v['id'] for v in (old or {}).get('found') or []}
    print(f"   {len(found)} official video(s) your library does not have" + (':' if found else ''))
    for v in found[:15]:
        print(f"   {'  ' if v['id'] in before else '* '}{said_date(v['date'])}  {v['title'][:80]} ({v['channel']})  "
              f"https://www.youtube.com/watch?v={v['id']}")
    if any(v['id'] not in before for v in found):
        print('   (* = new since the last check)')
    print('   nothing was fetched: a video of yours takes what it needs')
    return found


# ---------------------------------------------------------------- after a search, and "fresh footage"

def after_search(pdir, todo, finds, pools, snap, searched, quiet=False):
    """What a search leaves behind: the official videos it brought are laid beside the library's moments by their pictures
    (sameshot.py: the clearer copy of the very same shot), and the characters searched because their best clip was low are
    written in `climbs`. Never a stop."""
    from . import library, sameshot
    if not climb_on(pdir):
        return
    try:
        new = [v['asset'] for p in pools.values() for v in p['videos'] if v.get('official') and not v.get('library')]
        new += [c['asset'] for i in searched for c in (finds.get(i) or {}).get('candidates') or []
                if c.get('official') and not c.get('still') and not c.get('library')]
        pairs = sameshot.look(list(dict.fromkeys(new))) if new else []
        n = sameshot.link(pairs, Path(pdir).name) if pairs else 0
        if n and not quiet:
            print(f'-> {n} moment(s) of your library were found in an official video too, the very same pictures: the official '
                  'one comes first from now on (the old clips stay)', flush=True)
        low = [it for it in todo if it['id'] in searched and (finds.get(it['id']) or {}).get('library_low')]
        for g in climbing(low, snap, Path(pdir).name):
            fs = [finds[it['id']] for it in g['items']]
            asked = [t['query'] for f in fs for t in f.get('tried') or [] if str(t.get('source')).startswith('youtube')]
            found = [c['asset'] for f in fs for c in f.get('candidates') or [] if not (c.get('library') or c.get('low') or
                     c.get('still') or c.get('whole') or c.get('gif'))]
            with library.connect(write=True) as con:
                con.execute('INSERT OR REPLACE INTO climbs (who, title, project, date, step, best, query, found) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                            (g['who'], g['title'], Path(pdir).name, _today().isoformat(), g['step'], g['best'],
                             asked[-1] if asked else '', json.dumps(list(dict.fromkeys(found))[:6])))
    except library.NotInTests:
        raise
    except Exception as e:
        print(f'   ! the clearer copies could not be written down ({type(e).__name__}: {str(e)[:100]})', flush=True)


def now(pdir, dry=False):
    """`broll <project> --fresh [--dry]`: every title of this video checked now -> True when the search should run."""
    from . import libraryfirst
    pdir = Path(pdir)
    if not (on(pdir) or climb_on(pdir)):
        print('-> off for this video: settings or project.json "library_fresh" / "library_climb", or quick B-roll')
        return False
    plan = load_json(pdir / 'plan.json', {}) or {}
    todo = [it for it in plan.get('items') or [] if it.get('type') != 'keep_face' and not it.get('dropped')]
    snap = libraryfirst.Snapshot(pdir.name, pdir)
    cov = libraryfirst.cover(pdir, snap)
    covered = {i for v in cov.values() for i, p in v['places'].items() if p['good']}
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    doc = run(pdir, todo, snap, covered, everything=True, dry=dry)
    if dry:
        n = len(doc.get('videos') or [])
        print(f'-> {n} video(s) would be fetched' + (f'; the search adds them to {len({i for v in doc["videos"] for i in v["for"]})} '
                                                     'place(s)' if n else '') + ' (nothing written, nothing fetched)')
        return False
    if finds and not any(not v.get('out') for v in doc.get('videos') or []):
        print('-> nothing new for the places of this video: its clips stay as they are')
        return False
    return True
