"""The asset library (Phase 3): every clip and picture EditKaro finds, kept once and shared by all your projects.

Where things come from (docs/assets-and-copyright.md): YouTube (official trailers, teasers, songs, and scenes of
films you name), Wikimedia Commons (public-domain and openly licensed pictures), TMDB (posters and film stills,
with your free key), Pexels and Pixabay (stock video, with your free keys), and your own meme folder.

The downloads (`~/.cache/editkaro/assets`, or settings.json "asset_library"): one folder per source (yt/<id>/,
wikimedia/, tmdb/<id>/, pexels/, pixabay/, mine/). Search copies are small (360p); the pieces used on the timeline
are fetched at full quality with 2 s handles. Never committed, never uploaded. 010: every asset's record (source,
title, licence, where it was used), its map and its shots live in the library's database next to it
(`~/.cache/editkaro/library.db`, library.py); index() / remember() / save_index() read and write it there.

API keys live in a private file outside git: ~/.cache/editkaro/keys.json ({"tmdb": "...", "pexels": "...",
"pixabay": "..."}); a source without its key is simply skipped. 1.5.0: a service may have several keys (free keys
from several accounts), a list in the order of use: when one's free limit is used up, it rests and the next is used.
"""
import datetime
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from .common import CACHE, DATA, load_json, save_json, settings

UA = 'EditKaro/0.3 (local video editing tool; Python urllib)'
SEARCH_HEIGHT = 360
HANDLE = 2.0                  # seconds kept around a used piece (room to slide or lengthen it in Resolve)
# other creators' commentary (their face, voice and opinion over the picture): never a source, unless official
NOT_OTHERS = re.compile(r'\b(review|reaction|reacts?|explained|breakdown|roast|analysis|ending|theory|theories|'
                        r'rating|vlog|podcast|shorts?|#shorts)\b', re.I)
# fan material (fan art, fan edits, concept and AI-made pictures): the owner's rule (25 Nov 2026) is "official first;
# when nothing official shows it, a fan picture is better than nothing" (a character only teased, a cameo not yet
# released). Marked "fan" for the judge and the credits. settings "broll_fan_material": false leaves it out (as before).
FAN_MADE = re.compile(r'\b(meme|spoof|edit|edits|fan ?made|fan ?art|concept|ai)\b', re.I)
DEVANAGARI = re.compile('[ऀ-ॿ]')
TMDB_DAYS = 183               # TMDB's terms: cached data at most about 6 months
PIXABAY_HOURS = 24            # Pixabay's API rules: search results cached 24 hours


def library():
    root = Path(settings().get('asset_library') or (CACHE / 'assets'))
    root.mkdir(parents=True, exist_ok=True)
    return root


def index():
    """{'version': 1, 'assets': {id: record with its 'used' list}}, as index.json had it. 010: from the library's
    database (library.py); a fresh copy each time: change it, then give it to save_index()."""
    from . import library as libdb
    return libdb.index()


def save_index(ix):
    """Changed and new records kept, new uses added. 010: a record left out is never deleted (library.forget())."""
    from . import library as libdb
    libdb.save_all(ix)


def remember(asset_id, **info):
    """A source's record with these fields added or changed (None leaves one as it is) -> the record."""
    from . import library as libdb
    return libdb.remember(asset_id, info)


def asset(asset_id):
    """One record ({} when the library doesn't know it): a quick look, without the whole index."""
    from . import library as libdb
    return libdb.get(asset_id) or {}


def keys():
    if os.environ.get('EDITKARO_KEYS') == 'off':      # 1.5.0: the tests never use your real keys (selftest sets it)
        return {}
    return load_json(CACHE / 'keys.json', {}) or {}


# 1.5.0: several keys for one service (the owner, 13 December 2026: five Gemini keys from other accounts, used from the
# last, the next when one's free limit is used up; three GIPHY keys). keys.json: "gemini": ["...", "..."] in the order
# of use (one key as text works as before). A key whose free limit is used up rests: keys-resting.json says until when,
# by a short fingerprint of the key, never the key itself.
RESTING = 'keys-resting.json'


def key_fp(k):
    return hashlib.sha256(str(k).encode('utf-8')).hexdigest()[:12]


def key_list(name):
    """A service's keys in keys.json, in the order of use ([] when none)."""
    v = keys().get(name)
    v = [v] if isinstance(v, str) else (v if isinstance(v, list) else [])
    return [k for k in (str(x).strip() for x in v if x) if k]


def keys_now(name):
    """The service's keys that may be used now, in order (resting keys left out)."""
    r = (load_json(CACHE / RESTING, {}) or {}).get(name) or {}
    now = time.time()
    return [k for k in key_list(name) if float(r.get(key_fp(k), 0) or 0) <= now]


def key_of(name):
    """The key to use now, or None."""
    ks = keys_now(name)
    return ks[0] if ks else None


def rest_key(name, k, seconds):
    """A key's free limit is used up: it rests this long (the next key is used meanwhile)."""
    r = load_json(CACHE / RESTING, {}) or {}
    now = time.time()
    mine = {fp: t for fp, t in (r.get(name) or {}).items() if float(t or 0) > now}
    mine[key_fp(k)] = round(now + float(seconds))
    r[name] = mine
    save_json(CACHE / RESTING, r)


CHANNEL_LINE = re.compile(r'^(?P<name>.+?)\s*(?:=\s*(?P<id>UC[\w-]{22}))?$')


def official_list():
    """data/official_channels.txt -> [(name, only exactly this name?, its YouTube channel id or None)]. EK-024: a line may
    end with "= UC..." (the channel's id: its newest videos are asked by it), and a name in quotes counts only as
    exactly that name ("Disney", never "Disney fan edits")."""
    path = DATA / 'official_channels.txt'
    return _official_list(path, path.stat().st_mtime_ns) if path.exists() else []


@functools.lru_cache(maxsize=4)
def _official_list(path, stamp):
    out = []
    for ln in path.read_text(encoding='utf-8').splitlines():
        m = CHANNEL_LINE.match(ln.strip())
        if m and not ln.strip().startswith('#'):
            name = m['name'].strip()
            exact = len(name) > 2 and name[0] == name[-1] == '"'
            out.append((name.strip('"') if exact else name, exact, m['id']))
    return out


def official_names():
    return {n.lower() for n, exact, _ in official_list() if not exact}


def official_ids():
    """{channel id: name} of the official channels whose id the list gives."""
    return {cid: n for n, _, cid in official_list() if cid}


OFFICIAL_LICENCE = 'studio copyright; used as short review clips'


def is_official(channel, title, verified=False, channel_id=None):
    ch = (channel or '').lower().strip()
    names = official_names()
    if ch in names or any(ch == n or ch.startswith(n + ' ') for n in names):
        return True
    if any((exact and ch == n.lower()) or (channel_id and channel_id == cid) for n, exact, cid in official_list()):
        return True
    return bool(verified) and 'official' in (title or '').lower()


YEAR = re.compile(r'\b(19[2-9]\d|20[0-4]\d)\b')
FUZZY_FROM = 12               # names this long may differ a little in spelling ("Akele Ham Akele Tum")


def _norm(s):
    return _norm_text(s or '')


@functools.lru_cache(maxsize=100_000)
def _norm_text(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace('&', ' and ')
    s = re.sub(r'\bversus\b', 'vs', s)
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', s).split())


@functools.lru_cache(maxsize=20_000)
def _letters(s):
    return Counter(s)


def _close(a, b, least=0.85):
    """The two are spelled nearly the same (difflib's ratio). Its two quick upper limits first, counted here (EK-023:
    difflib prepares every pair before it can say no, and a plan's places ask a million times): the same answer, sooner."""
    n = len(a) + len(b)
    if not n:
        return True
    if 2.0 * min(len(a), len(b)) / n < least:
        return False
    have, want = _letters(a), _letters(b)
    if 2.0 * sum(min(k, have[ch]) for ch, k in want.items() if ch in have) / n < least:
        return False
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio() >= least


def names_it(title, name, year=None):
    """True when a video's or picture's title names this film or person: the name's words in order (a leading "the"
    may be missing; a long name may differ a little in spelling), not as the end of a longer title ("The War of the
    Roses" does not name "The Roses"), and no other year in it (a 1989 upload is not the 2025 film)."""
    t, n = _norm(title).split(), _norm(name).split()
    found = bool(n) and DEVANAGARI.search(title or '') and _names_by_sound(title, name)
    if not found and (not t or not n):
        return False
    names = [n] + ([n[1:]] if n[0] == 'the' and len(n) > 2 else [])
    for nm in ([] if found else names):
        k, want = len(nm), ' '.join(nm)
        if len(want) < FUZZY_FROM and want not in ' '.join(t):       # (a short name must be there letter by letter)
            continue
        for i in range(len(t) - k + 1):
            win = ' '.join(t[i:i + k])
            same = win == want or (len(want) >= FUZZY_FROM and _close(win, want))
            if same and not (i and t[i - 1] in ('of', 'the') and nm[0] != 'the'):
                found = True
                break
        if found:
            break
    if not found:
        return False
    years = [int(y) for y in YEAR.findall(_norm(title))]
    return not (year and years and all(abs(y - int(year)) > 1 for y in years))


def _names_by_sound(title, name):
    """A title in Hindi letters names the film or person when the name's words, by sound, come in it in order
    ("रामायण कथा - जटायु ..." names "Ramayan" and "Jatayu"): Tilak's 1987 Ramayan scenes are titled this way.
    Names shorter than 4 sounds don't count this way (too many words sound alike)."""
    from .common import norm_token, sound_key
    toks = [k for k in (sound_key(norm_token(x)) for x in re.split(r"[\s\-|:,.!?()\[\]{}\"'/#&+]+", title)) if k]
    want = [k for k in (sound_key(norm_token(x)) for x in re.split(r'[\s\-:,.]+', name)) if k]
    if not want or len(''.join(want)) < 4:
        return False
    return any(toks[i:i + len(want)] == want for i in range(len(toks) - len(want) + 1))


def _get(url, params=None, headers=None, timeout=30):
    if params:
        url += ('&' if '?' in url else '?') + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'User-Agent': UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


WIKI_GAP_S = 1.0                # Wikimedia is asked one thing a second ...
WIKI_429_S = (10, 30, 60)       # ... and when it still says "too many requests", again after this long (or what it asks for)
_WIKI, _WIKI_NEXT = threading.Lock(), [0.0]


def wiki_get(url, params=None, timeout=60, waits=None):
    """_get() for Wikimedia's servers, at their pace (EK-032's trial: 24 of 50 big pictures of a documentary were refused, because
    all were asked for at once, and a refused search looked like "no pictures found")."""
    for wait in (WIKI_429_S if waits is None else waits) + (None,):
        with _WIKI:
            early = _WIKI_NEXT[0] - time.monotonic()
            if early > 0:
                time.sleep(early)
            _WIKI_NEXT[0] = time.monotonic() + WIKI_GAP_S
        try:
            return _get(url, params, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or wait is None:
                raise
            asked = str((e.headers or {}).get('Retry-After') or '')
            wait = min(120, int(asked)) if asked.isdigit() and int(asked) else wait
            with _WIKI:
                _WIKI_NEXT[0] = max(_WIKI_NEXT[0], time.monotonic() + wait)


# ---------------------------------------------------------------- YouTube

def ytdlp(*args, timeout=900):
    from .youtube import run          # 1.0.0: YouTube's sign-in check handled there (a cookies file, only when asked)
    return run(*args, timeout=timeout)


_searches = {'kept': None}      # EK-017: the searches of the B-roll search that runs now (a place searched again at its
                                # end, for the videos YouTube refused, asks none of them twice); None: not kept


def keep_searches(on):
    _searches['kept'] = {} if on else None


def youtube_search(query, n=8, max_len=900):
    """[{id, title, channel, duration, official}] for a search, other creators' videos (reviews, reactions,
    explainers, Shorts) left out unless they come from an official channel; official results first."""
    kept = _searches['kept']
    if kept is not None and (query, n, max_len) in kept:
        return [dict(h) for h in kept[(query, n, max_len)]]
    r = ytdlp('--flat-playlist', '--print', '%(id)s\t%(title)s\t%(channel)s\t%(duration)s\t%(channel_is_verified)s\t%(channel_id)s',
              f'ytsearch{n}:{query}', timeout=180)
    out = []
    for ln in (r.stdout or '').splitlines():
        vid, title, channel, dur, ver, cid = (ln.split('\t') + [''] * 6)[:6]
        cid = cid if cid.startswith('UC') else None
        try:
            dur = float(dur)
        except ValueError:
            continue
        if not 15 <= dur <= max_len:
            continue
        if channel in ('', 'NA'):               # the quick search sometimes leaves the channel out
            channel, ver = channel_of(vid)
        official = is_official(channel, title, ver == 'True', cid)
        if not official and NOT_OTHERS.search(title or ''):
            continue
        fan = not official and bool(FAN_MADE.search(title or ''))
        if fan and not settings().get('broll_fan_material', True):
            continue
        out.append({'id': vid, 'title': title, 'channel': channel, 'duration': dur, 'official': official, 'fan': fan,
                    **({'channel_id': cid} if cid else {})})         # (EK-024: an official channel's id, learned)
    out.sort(key=lambda x: not x['official'])
    if kept is not None and r.returncode == 0:
        kept[(query, n, max_len)] = [dict(h) for h in out]
    return out


# ---------------------------------------------------------------- other video sites (2.1.0, vision 012 phase 3)
# Dailymotion and the Internet Archive are searched like YouTube (no key) and downloaded with the same tool: a 360p copy
# to look through, full-quality pieces for what is used. Library ids dm:<id> and ia:<identifier>.

SITES = {'yt': ('youtube', 'https://www.youtube.com/watch?v={}'),
         'dm': ('dailymotion', 'https://www.dailymotion.com/video/{}'),
         'ia': ('archive', 'https://archive.org/details/{}')}
SITE_NAMES = {'youtube': 'yt', 'dailymotion': 'dm', 'archive': 'ia'}
ARCHIVE_MAX_S = 2400           # an Archive item longer than this (or of unknown length and big) is not fetched whole
ARCHIVE_UNKNOWN_BYTES = 300_000_000
ARCHIVE_NOISE = {'scene', 'scenes', 'clip', 'clips', 'hd', 'full', 'official', 'trailer', 'video', 'videos', 'movie',
                 'film', 'best', 'moments', 'song', 'songs'}


def site_of(aid):
    """('yt' | 'dm' | 'ia', the id without its prefix) for a library id of a video site, else (None, aid)."""
    pre, _, rest = str(aid or '').partition(':')
    return (pre, rest) if pre in SITES and rest else (None, str(aid or ''))


def source_url(site, vid):
    return SITES[site][1].format(vid)


def _seconds(v):
    """An Archive runtime ("01:21:31", "83:12", "4891.2" or 4891) in seconds, or None."""
    if v in (None, ''):
        return None
    if isinstance(v, (list, tuple)):
        v = v[0] if v else None
    s = str(v).strip()
    try:
        if ':' in s:
            n = 0.0
            for part in s.split(':'):
                n = n * 60 + float(part)
            return n
        return float(s)
    except ValueError:
        return None


def _no_net_in_tests():
    """The tests never use the internet: with the tests' marker set, a site search answers nothing unless the test put its
    own stand-in answer in place of _get."""
    return os.environ.get('EDITKARO_KEYS') == 'off' and not hasattr(_get, 'assert_called')


def dailymotion_search(query, n=8, max_len=900):
    """[{id, title, channel, duration, official, fan, site}] for a Dailymotion search (its public API, no key), the
    same filters as YouTube's: other creators' commentary left out unless official; official first."""
    if _no_net_in_tests():
        return []
    params = {'search': query, 'fields': 'id,title,duration,owner.screenname,url', 'limit': n, 'sort': 'relevance',
              'family_filter': 'true'}
    for attempt in (1, 2, 3, 4):                         # (a browser's name: its API drops 1 in 4 calls from ours)
        try:
            data = json.loads(_get('https://api.dailymotion.com/videos', params, {'User-Agent': PAGE_UA}, timeout=30).decode('utf-8', 'replace'))
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt == 4:
                raise
            time.sleep(1.5 * attempt)
    out = []
    for v in data.get('list') or []:
        try:
            dur = float(v.get('duration'))
        except (TypeError, ValueError):
            continue
        title, channel = v.get('title') or '', v.get('owner.screenname') or ''
        if not v.get('id') or not 15 <= dur <= max_len:
            continue
        official = is_official(channel, title)
        if not official and NOT_OTHERS.search(title):
            continue
        fan = not official and bool(FAN_MADE.search(title))
        if fan and not settings().get('broll_fan_material', True):
            continue
        out.append({'id': v['id'], 'title': title, 'channel': channel, 'duration': dur, 'official': official,
                    'fan': fan, 'site': 'dm',
                    'licence': OFFICIAL_LICENCE if official else 'an upload on Dailymotion: copyright unclear'})
    out.sort(key=lambda x: not x['official'])
    return out


def archive_search(query, n=8, max_len=ARCHIVE_MAX_S):
    """The same for the Internet Archive (advancedsearch.php, movies, no key): old films and serials, public-domain and
    community uploads. The item's licence is kept when it states one (its licenseurl)."""
    if _no_net_in_tests():
        return []
    words = [w for w in re.split(r'\s+', re.sub(r'["():\\]', ' ', query or '')) if w and w.upper() not in ('AND', 'OR', 'NOT')]
    # every word must be in the item, so a long search finds nothing: the year and the words that only describe a scene
    # go first, and with no answer the two longest words are tried
    if not words:
        return []
    plain = [w for w in words if not w.isdigit() and w.lower() not in ARCHIVE_NOISE] or words
    tries = [plain] + ([sorted(plain, key=len, reverse=True)[:2]] if len(plain) > 2 else [])
    for ws in tries:
        docs = _archive_docs(' AND '.join(ws) + ' AND mediatype:movies', n)
        if docs:
            break
    return _archive_hits(docs, max_len)


def _archive_docs(q, n):
    fl = ['identifier', 'title', 'creator', 'licenseurl', 'runtime', 'item_size']
    params = [('q', q)] + [('fl[]', f) for f in fl] + [('rows', n), ('output', 'json'), ('sort[]', 'downloads desc')]
    data = json.loads(_get('https://archive.org/advancedsearch.php', params, timeout=30).decode('utf-8', 'replace'))
    return (data.get('response') or {}).get('docs') or []


def _archive_hits(docs, max_len):
    out = []
    for d in docs:
        ident = d.get('identifier')
        title = d.get('title') or ''
        if isinstance(title, list):
            title = ' '.join(map(str, title))
        creator = d.get('creator') or ''
        if isinstance(creator, list):
            creator = ', '.join(map(str, creator))
        dur = _seconds(d.get('runtime'))
        try:
            size = float(d.get('item_size') or 0)
        except (TypeError, ValueError):
            size = 0.0
        if not ident:
            continue
        if dur is None and size > ARCHIVE_UNKNOWN_BYTES:
            continue                                    # length unknown and big: not fetched whole
        if dur is not None and not 15 <= dur <= max_len:
            continue
        official = is_official(creator, title)
        if not official and NOT_OTHERS.search(title):
            continue
        fan = not official and bool(FAN_MADE.search(title))
        if fan and not settings().get('broll_fan_material', True):
            continue
        lic = d.get('licenseurl')
        lic = lic[0] if isinstance(lic, list) and lic else lic
        out.append({'id': ident, 'title': title, 'channel': creator, 'duration': dur, 'official': official, 'fan': fan,
                    'site': 'ia',
                    'licence': (f'Internet Archive item, licence: {lic}' if lic else
                                'an item on the Internet Archive: copyright with its owner, unclear')})
    out.sort(key=lambda x: not x['official'])
    return out


def channel_of(vid):
    """(channel, 'True' if verified) of a YouTube video the quick search gave without its channel: what the library
    already knows, or one look at the video's page."""
    a = index()['assets'].get(f'yt:{vid}') or {}
    if a.get('channel') not in (None, '', 'NA'):
        return a['channel'], 'True' if a.get('verified') else ''
    r = ytdlp('--skip-download', '--print', '%(channel)s\t%(channel_is_verified)s',
              f'https://www.youtube.com/watch?v={vid}', timeout=120)
    ch, ver = (((r.stdout or '').strip().splitlines() or [''])[-1].split('\t') + ['', ''])[:2]
    return ('' if ch == 'NA' else ch), ver


def search_copy(vid, site='yt'):
    """A small (360p) copy of a YouTube video for searching inside it: its path, or None. 010 phase 2: a copy that was
    deleted is fetched again (case C/D); a video the site says is gone is not asked again for 30 days (case E); a copy
    fetched again whose length is not the saved one marks the moments "times may be off".
    site (2.1.0): 'yt', or 'dm' (Dailymotion) or 'ia' (the Internet Archive), fetched the same way."""
    from . import downloads, estimate, library_files as lf
    ahead, got = downloads.ready('search_copy', vid, site)      # 2.1.0 (vision 009): fetched with others just now
    if ahead:
        return got
    folder = library() / site / vid
    path = folder / 'search.mp4'
    if path.exists() and lf.quick_ok(path):
        return path
    aid = f'{site}:{vid}'
    if lf.skip_gone(aid):
        return None
    folder.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)                        # (empty or changed: made again)
    fmt = (f'bv*[height<={SEARCH_HEIGHT}][vcodec^=avc1]/b[height<={SEARCH_HEIGHT}][vcodec^=avc1]/'
           f'bv*[height<={SEARCH_HEIGHT}]/b[height<={SEARCH_HEIGHT}]')
    if site == 'ia':          # the Archive's copies are few and not sorted by height: its MP4 one, else the smallest
        fmt = 'b[ext=mp4]/w'
    with estimate.measured('video'):                    # EK-017: how long a video takes, for the next search's estimate
        r = ytdlp('-f', fmt,
                  *(['--playlist-items', '1'] if site == 'ia' else []),
                  '-o', str(folder / 'search.%(ext)s'), source_url(site, vid), timeout=900)
    got = sorted(folder.glob('search.*'))
    got = [g for g in got if g.suffix in ('.mp4', '.webm', '.mkv')]
    if r.returncode != 0 or not got:                    # (EK-017: refused by YouTube is never "gone")
        lf.failed(aid, getattr(r, 'stderr', '') or '')
        return None
    estimate.count('videos')
    if got[0].suffix != '.mp4' or _codec(got[0]) != 'h264':          # OpenCV can't read every codec (AV1)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(got[0]), '-an', '-c:v', 'libx264', '-preset', 'veryfast',
                        '-crf', '26', str(path)], check=False)
        if got[0] != path:
            got[0].unlink(missing_ok=True)
    elif got[0] != path:
        got[0].replace(path)
    if not path.exists():
        return None
    _after_fetch(aid, path, 'search', None, None)
    return path


def _after_fetch(aid, path, kind, lo, hi):
    """A file fetched again: written in the files table, and the video checked against the one saved (a library that
    can't be written to never stops the search)."""
    from . import library as library_db, library_files as lf
    try:
        lf.mark_ok(aid)
        lf.register(path, aid, kind)
        if kind == 'search':
            known = library_db.get(aid) or {}
            now = lf.length_of(path)
            saved = known.get('duration')
            if known.get('title') and isinstance(saved, (int, float)) and now and abs(saved - now) > lf.SAME_LENGTH \
                    and not known.get('times_may_be_off'):
                lf.times_may_be_off(aid, f'its length is now {now:.1f} s, it was {saved:.1f} s')
    except Exception as e:
        if e.__class__.__name__ == 'NotInTests':
            raise


def _codec(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name',
                        '-of', 'csv=p=0', str(path)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return (r.stdout or '').strip()


def piece_here(vid, a, b, site='yt'):
    """piece()'s cases A and B: the piece when it is on disk, or cut from a whole file that is. No download."""
    from . import library_files as lf
    aid, folder = f'{site}:{vid}', library() / site / vid
    for p in sorted(folder.glob('piece-*.mp4')):
        m = re.match(r'piece-([0-9.]+)-([0-9.]+)\.mp4$', p.name)
        if m and float(m.group(1)) <= a - 0.2 and float(m.group(2)) >= b + 0.2 and lf.quick_ok(p):
            return p, float(m.group(1))
    whole = lf.whole_file(folder)
    if whole:                                            # case B
        lo, hi = max(0.0, a - HANDLE), b + HANDLE
        got = lf.cut_piece(whole, folder / f'piece-{lo:.1f}-{hi:.1f}.mp4', lo, hi)
        if got:
            _after_fetch(aid, got, 'piece', lo, hi)
            return got, lo
    return None, None


def piece(vid, a, b, height=1080, site='yt'):
    """The used piece of a YouTube video at full quality (up to `height`), with HANDLE seconds on each side:
    (path, offset = its start in the source), or (None, None). 010 phase 2, the cases (library_files.py):
    A the piece is there: used. B cut from a whole file of the video that is there. B' only the 360p copy is there:
    only those seconds are fetched again. D nothing is there: fetched again, and checked that it is the same video.
    E the site said it is gone: not asked again for 30 days (a piece on disk still works, case A)."""
    from . import downloads, library_files as lf
    ahead, got = downloads.ready('piece', vid, a, b, height, site)    # 2.1.0 (vision 009): fetched with others just now
    if ahead:
        return got
    aid = f'{site}:{vid}'
    folder = library() / site / vid
    folder.mkdir(parents=True, exist_ok=True)
    got, off = piece_here(vid, a, b, site)               # cases A and B: no download
    if got:
        return got, off
    lo, hi = max(0.0, a - HANDLE), b + HANDLE
    out = folder / f'piece-{lo:.1f}-{hi:.1f}.mp4'
    if lf.skip_gone(aid):                                # case E
        return None, None
    fresh = lf.nothing_on_disk(folder)                   # case D (else B')
    web_len = None
    if fresh:
        web_len, err = lf.web_length(vid, ytdlp, url=source_url(site, vid))
        if web_len is None and lf.failed(aid, err) == 'gone':
            return None, None
    out.unlink(missing_ok=True)
    r = ytdlp('-f', f'bv*[height<={height}][vcodec^=avc1]+ba[ext=m4a]/b[height<={height}]/bv*[height<={height}]+ba/b',
              '--download-sections', f'*{lo:.2f}-{hi:.2f}', '--force-keyframes-at-cuts',
              *(['--playlist-items', '1'] if site == 'ia' else []),
              '--merge-output-format', 'mp4', '-o', str(out), source_url(site, vid), timeout=900)
    if r.returncode != 0 or not out.exists():
        lf.failed(aid, getattr(r, 'stderr', '') or '')
        return None, None
    _after_fetch(aid, out, 'piece', lo, hi)
    if fresh:
        try:
            same, why = lf.same_video(aid, out, lo, hi, web_len)
            if not same:
                lf.times_may_be_off(aid, why)
        except Exception as e:
            if e.__class__.__name__ == 'NotInTests':
                raise
    return out, lo


# ---------------------------------------------------------------- the owner's own links (1.1.0)
# A plan item's "sources": links the owner (or the planner) found, searched INSIDE like a trailer: YouTube videos and
# Shorts, posts on X (a video, or its photos), other video pages yt-dlp knows, and direct picture links. Kept in the
# library like everything else (yt/<id>/, x/<post>/, web/<hash>/); never uploaded.

YT_LINK = re.compile(r'(?:youtu\.be/|youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/))([\w-]{11})')
DM_LINK = re.compile(r'(?:dailymotion\.com/(?:embed/)?video/|dai\.ly/)([A-Za-z0-9]+)')      # 2.1.0
IA_LINK = re.compile(r'archive\.org/(?:details|embed)/([^/?#]+)')
X_LINK = re.compile(r'(?:^|//)(?:www\.|mobile\.)?(?:x|twitter)\.com/[^/?#]+/status/(\d+)')
X_PICTURE = re.compile(r'//pbs\.twimg\.com/media/')
PICTURE_EXTS = ('.jpg', '.jpeg', '.png', '.webp')
# 2.1.0 (vision 012): sites whose pages show a GIF or a short clip and that no video downloader knows: the page reader
# opens them first (any other page link goes to the downloader first, then to the page reader)
GIF_PAGE_SITES = ('tenor.com', 'tumblr.com', 'imgur.com', 'pinterest.com', 'pin.it', 'gfycat.com', 'klipy.com',
                  'imgflip.com', 'reactiongifs.com', 'gifer.com', 'makeagif.com')


def giphy_id(url):
    """1.5.0: the GIF's id in a GIPHY link (a GIF's page, giphy.com/gifs/<name>-<id>, or its file,
    media.giphy.com/media/<id>/giphy.gif), else None."""
    u = urllib.parse.urlparse(str(url or '').strip())
    if not (u.netloc or '').lower().endswith('giphy.com'):
        return None
    parts = [x for x in u.path.split('/') if x]
    gid = None
    if len(parts) >= 2 and parts[0] in ('gifs', 'stickers', 'clips', 'embed'):
        gid = parts[1].split('-')[-1]
    elif 'media' in parts and len(parts) >= 2:
        gid = parts[-2] if '.' in parts[-1] else parts[-1]
    elif len(parts) == 2 and parts[0] == 'embed':
        gid = parts[1]
    return gid if gid and re.fullmatch(r'[A-Za-z0-9]{5,}', gid) else None


def link_kind(url):
    """('youtube', id) | ('x', post id) | ('giphy', id) | ('picture', url) | ('gif', url) | ('page', url) (a page that
    shows a GIF or a clip: read by the page reader) | ('video', url) for a link (the
    owner's, or 1.5.0 one a researcher found)."""
    url = str(url or '').strip()
    m = YT_LINK.search(url)
    if m:
        return 'youtube', m.group(1)
    m = DM_LINK.search(url)
    if m:
        return 'dailymotion', m.group(1)
    m = IA_LINK.search(url)
    if m:
        return 'archive', urllib.parse.unquote(m.group(1))
    m = X_LINK.search(url)
    if m:
        return 'x', m.group(1)
    if giphy_id(url):
        return 'giphy', giphy_id(url)
    if X_PICTURE.search(url):                   # EK-020: a picture's own address on X, in its large size
        base, _, q = url.partition('?')
        fmt = dict(urllib.parse.parse_qsl(q)).get('format')
        return 'picture', f'{base}?format={fmt}&name=large' if fmt else url
    path = urllib.parse.urlparse(url).path.lower()
    if path.endswith(PICTURE_EXTS):
        return 'picture', url
    if path.endswith('.gif'):
        return 'gif', url                       # 2.1.0: a GIF's own file, from any site
    host = (urllib.parse.urlparse(url).netloc or '').lower()
    if any(host == h or host.endswith('.' + h) for h in GIF_PAGE_SITES):
        return 'page', url
    return 'video', url


def _download(url, out):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (EditKaro)'})
    data = urllib.request.urlopen(req, timeout=60).read()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return out


def x_post(post):
    """An X post's public embed data (no login): {'text', 'photos': [url], 'video': bool}, or None. EK-020: when X
    keeps that data closed ("Forbidden", every post on 23 Dec 2026), the post's words from X's own embed service (oEmbed,
    documented, no login; it has no pictures) and 'closed': True: a video is still tried, the pictures can't be had."""
    try:
        req = urllib.request.Request(f'https://cdn.syndication.twimg.com/tweet-result?id={post}&token=x&lang=en',
                                     headers={'User-Agent': 'Mozilla/5.0 (EditKaro)'})
        j = json.loads(urllib.request.urlopen(req, timeout=30).read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return {'text': x_words(post), 'photos': [], 'video': True, 'closed': True} if e.code in (401, 403) else None
    except Exception:
        return None
    return {'text': j.get('text') or '', 'photos': [p['url'] for p in j.get('photos') or [] if p.get('url')],
            'video': any(m.get('type') in ('video', 'animated_gif') for m in j.get('mediaDetails') or [])}


def x_words(post):
    """A post's words from X's embed service (https://docs.x.com/x-for-websites/oembed-api), '' when it gives none."""
    import html
    try:
        q = urllib.parse.urlencode({'url': f'https://x.com/i/status/{post}', 'omit_script': 1})
        req = urllib.request.Request(f'https://publish.x.com/oembed?{q}', headers={'User-Agent': 'Mozilla/5.0 (EditKaro)'})
        page = json.loads(urllib.request.urlopen(req, timeout=30).read().decode('utf-8')).get('html') or ''
    except Exception:
        return ''
    m = re.search(r'<p[^>]*>(.*?)</p>', page, re.S)
    words = html.unescape(re.sub(r'<[^>]+>', '', m.group(1))) if m else ''
    return ' '.join(re.sub(r'pic\.(?:twitter|x)\.com/\S+', '', words).split())


def _h264(src, out):
    """A copy OpenCV and Resolve both read (H.264 MP4), or the file itself when it already is one."""
    if src.suffix == '.mp4' and _codec(src) == 'h264':
        if src != out:
            src.replace(out)
        return out
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                    '-c:a', 'aac', '-pix_fmt', 'yuv420p', str(out)], check=False)
    if out.exists() and src != out:
        src.unlink(missing_ok=True)
    return out if out.exists() else None


def link_video(url, folder):
    """A video from a link (X, or another page yt-dlp knows), whole and at up to 1080p: such clips are short, and it is
    used in place (no pieces fetched later). -> path or None."""
    from . import downloads
    path = folder / 'video.mp4'
    if path.exists():
        return path
    ahead, got = downloads.ready('link_video', url, folder)       # 2.1.0 (vision 009): tried with others just now
    if ahead:
        return got
    folder.mkdir(parents=True, exist_ok=True)
    r = ytdlp('-f', 'b[height<=1080]/bv*[height<=1080]+ba/b', '--merge-output-format', 'mp4',
              '-o', str(folder / 'dl.%(ext)s'), url, timeout=900)
    got = [g for g in sorted(folder.glob('dl.*')) if g.suffix in ('.mp4', '.webm', '.mkv', '.mov')]
    if r.returncode != 0 or not got:
        return None
    return _h264(got[0], path)


def height_of(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height', '-of',
                        'csv=p=0', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        return int((r.stdout or '').strip().splitlines()[0])
    except (ValueError, IndexError):
        return None


INFO_TIMEOUT = 60            # seconds for one look at a video's page (no download)


def video_info(site, key):
    """One look at a video's page, nothing downloaded: {'title', 'channel', 'height', 'duration'} (None where the site
    gives nothing), its width when known (EK-024: a Short is taller than wide), or {'error': yt-dlp's words} when it could
    not be read. 2.1.0 (vision 009): may be fetched ahead."""
    from . import downloads
    ahead, got = downloads.ready('video_info', site, key)
    if ahead:
        return got
    r = ytdlp('--skip-download', '--playlist-items', '1', '--print',
              '%(title)s\t%(channel)s\t%(height)s\t%(duration)s\t%(width)s', source_url(site, key), timeout=INFO_TIMEOUT)
    parts = ((r.stdout or '').strip().splitlines() or [''])[-1].split('\t')
    if len(parts) not in (3, 4, 5):
        return {'error': getattr(r, 'stderr', '') or ''}
    try:
        dur = float(parts[3]) if len(parts) > 3 else None
    except ValueError:
        dur = None
    return {'title': parts[0], 'channel': parts[1], 'height': int(parts[2]) if parts[2].isdigit() else None,
            'duration': dur, **({'width': int(parts[4])} if len(parts) > 4 and parts[4].isdigit() else {})}


def page_status(url, timeout=20):
    """2.1.0 (vision 009): one plain request for a page link (a GIF page, a post on X, a picture) -> (the status code,
    or None when the network failed). Only 404 and 410 say the page is gone; 401 / 403 often mean "no programs"."""
    req = urllib.request.Request(url, headers={'User-Agent': PAGE_UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read(1)
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


def link_jobs(links, ix=None):
    """2.1.0 (vision 009): what given_sources() downloads for these links, as jobs for downloads.prefetch(): a video
    site's page look (when the library doesn't know its title and height) and 360p copy, another page's video, a GIPHY
    GIF, a GIF page's GIF. Posts on X and pictures are left to the loop."""
    from . import downloads
    out = []
    for url in links or []:
        kind, key = link_kind(url)
        if kind in ('youtube', 'dailymotion', 'archive'):
            site = SITE_NAMES[kind]
            aid = f'{site}:{key}'
            info = ((ix or {}).get('assets', {}).get(aid) if ix else asset(aid)) or {}
            if not info.get('title') or not info.get('height'):
                out.append(downloads.job(video_info, site, key, group=aid))
            out.append(downloads.job(search_copy, key, site, group=aid))
        elif kind == 'giphy':
            out.append(downloads.job(giphy_file, key, group=f'giphy:{key}'))
        elif kind in ('gif', 'page'):
            out.append(downloads.job(web_media, url, group=url))
        elif kind == 'video':
            h = hashlib.sha1(url.encode('utf-8')).hexdigest()[:12]
            out.append(downloads.job(link_video, url, library() / 'web' / h, group=f'web:{h}'))
    return out


def given_sources(links, notes, found=False):
    """The owner's links for one item -> (videos [{'asset', 'title', 'official', 'fp', 'video', 'given'}],
    pictures [{'id', 'file', 'title', 'licence', 'given'}]). Each is fetched and fingerprinted once.
    found (1.5.0): links a researcher found, marked 'found' (not 'given': only the owner's own links get his
    priority), with their own words in the credits."""
    import hashlib
    from . import moments
    from . import youtube
    videos, pictures = [], []
    ix = index()
    if isinstance(links, str):
        links = [links]
    mark = {'found': True} if found else {'given': True}
    whose = 'a link the researcher found' if found else "the owner's link"
    if len(links or []) > 1:                    # 2.1.0 (vision 009): their downloads a few at a time, then the loop
        from . import downloads
        downloads.prefetch(link_jobs(links, ix))
    for url in links or []:
        kind, key = link_kind(url)
        got_v = got_p = 0
        why = 'gone, private, or not a video or a picture'
        if kind == 'giphy':
            f = giphy_file(key)
            fp = moments.fingerprint(f, f.with_suffix('')) if f else None
            if fp is not None:
                aid = f'giphy:{key}'
                title = (ix['assets'].get(aid) or {}).get('title') or f'GIF on GIPHY: {url}'
                remember(aid, source='giphy', url=url, title=title, official=False, file=str(f.relative_to(library())),
                         licence=f'{whose} (a GIF on GIPHY): copyright with its owner, unclear',
                         **({} if (ix['assets'].get(aid) or {}).get('given') else mark))
                videos.append({'asset': aid, 'title': title, 'official': False, 'fp': fp, 'video': str(f), 'gif': True,
                               **mark})
                got_v = 1
        elif kind in ('youtube', 'dailymotion', 'archive'):
            site = SITE_NAMES[kind]
            aid, folder = f'{site}:{key}', library() / site / key
            info = ix['assets'].get(aid) or {}
            if not info.get('title') or not info.get('height'):
                look = video_info(site, key)
                if look.get('title') is not None:
                    info = {**info, 'title': look['title'], 'channel': look['channel'], 'height': look['height']}
            copy = search_copy(key, site)
            fp = moments.fingerprint(copy, folder) if copy else None
            if fp is not None:
                official = is_official(info.get('channel'), info.get('title'))   # 1.1.2: Marvel's own video stays official
                remember(aid, source=kind, url=source_url(site, key), title=info.get('title'),
                         channel=info.get('channel'), height=info.get('height'), official=official, folder=f'{site}/{key}',
                         duration=info.get('duration') or ((fp.get('shots') or [[0, None]])[-1][1]
                                                           if isinstance(fp, dict) else None),
                         licence=OFFICIAL_LICENCE if official else
                         f"{whose} (an upload on {SITES[site][0].capitalize() if site != 'ia' else 'the Internet Archive'}): "
                         'copyright unclear',
                         **({} if info.get('given') else mark))
                videos.append({'asset': aid, 'title': info.get('title') or url, 'official': official, 'fp': fp,
                               'video': str(copy), **mark})
                got_v = 1
        elif kind == 'x':
            folder = library() / 'x' / key
            post = x_post(key) or {'text': '', 'photos': [], 'video': True}
            title = f"post on X: {' '.join(post['text'].split())[:70]}"
            if post.get('closed'):
                why = ('no video in it, and X gives a post\'s pictures to no program now: open it, right-click the picture, '
                       '"Copy image address", and give that link instead, or save the picture into mine/ with the place\'s '
                       'name, like P8.jpg')
            if post['video']:
                path = link_video(f'https://x.com/i/status/{key}', folder)
                fp = moments.fingerprint(path, folder) if path else None
                if fp is not None:
                    remember(f'x:{key}', source='x', url=f'https://x.com/i/status/{key}', title=title,
                             height=height_of(path), official=False, folder=f'x/{key}',
                             licence=f"{whose} (a post on X): copyright unclear", **mark)
                    videos.append({'asset': f'x:{key}', 'title': title, 'official': False, 'fp': fp, 'video': str(path),
                                   **mark})
                    got_v = 1
            for n, purl in enumerate(post['photos'], 1):
                out = folder / f'photo-{n}{Path(urllib.parse.urlparse(purl).path).suffix or ".jpg"}'
                try:
                    if not out.exists():
                        _download(purl + ('?name=large' if 'pbs.twimg.com' in purl and '?' not in purl else ''), out)
                except Exception:
                    continue
                pid = f'x:{key}:{n}'
                remember(pid, source='x', url=f'https://x.com/i/status/{key}', title=title, official=False,
                         folder=f'x/{key}', licence=f"{whose} (a post on X): copyright unclear", **mark)
                pictures.append({'id': pid, 'file': str(out), 'title': title, 'licence': 'post on X', **mark})
                got_p += 1
        elif kind in ('gif', 'page'):
            v = web_gif(url, whose, mark)
            if v:
                videos.append(v)
                got_v = 1
        else:
            h = hashlib.sha1(url.encode('utf-8')).hexdigest()[:12]
            folder = library() / 'web' / h
            if kind == 'picture':
                fmt = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(key).query)).get('format')     # (X's own)
                out = folder / f"picture{Path(urllib.parse.urlparse(key).path).suffix.lower() or '.' + (fmt or 'jpg')}"
                try:
                    if not out.exists():
                        _download(key, out)
                    remember(f'web:{h}', source='web', url=url, title=url, official=False, folder=f'web/{h}',
                             licence=f"{whose}: copyright unclear", **mark)
                    pictures.append({'id': f'web:{h}', 'file': str(out), 'title': url, 'licence': 'web', **mark})
                    got_p = 1
                except Exception:
                    pass
            else:
                path = link_video(url, folder)
                fp = moments.fingerprint(path, folder) if path else None
                if fp is not None:
                    remember(f'web:{h}', source='web', url=url, title=url, height=height_of(path), official=False,
                             folder=f'web/{h}', licence=f"{whose}: copyright unclear", **mark)
                    videos.append({'asset': f'web:{h}', 'title': url, 'official': False, 'fp': fp, 'video': str(path),
                                   **mark})
                    got_v = 1
                else:                       # 2.1.0: a page the downloader doesn't know: the page reader, like a browser
                    v = web_gif(url, whose, mark)
                    if v:
                        videos.append(v)
                        got_v = 1
        waits = kind == 'youtube' and not got_v and key in youtube.line()        # EK-017: refused, not gone
        notes.append({'source': 'a researcher\'s link' if found else 'your link', 'query': url, 'results': got_v + got_p,
                      **({'waits': True} if waits else {})})
        if not got_v + got_p and not waits:
            print(f"  {'a researcher' + chr(39) + 's' if found else 'your'} link gave nothing ({why}), skipped: "
                  f'{url}', flush=True)
    return videos, pictures



# ---------------------------------------------------------------- 2.1.0 the page reader, GIFs as MP4s (vision 012)
# One page, opened once, like the share preview of a chat app: it takes the GIF or clip the page itself declares for
# sharing (og:video, twitter:player:stream, a <video>, a GIF in og:image / twitter:image / <img>). No crawling, no
# sign-in walls. Built in (urllib and html.parser): nothing to install.

PAGE_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36')
PAGE_SECONDS = 20            # a page is read in this long, at most
PAGE_BYTES = 2_000_000       # ... and only this much of it
MEDIA_BYTES = 60_000_000     # a GIF or clip bigger than this is left
GIF_PLAYS = 3                # a short GIF is played up to this many times in its MP4 (the place gets shorter, else)
SIGN_IN_WORDS = ('login', 'signin', 'sign-in', 'sign_in', 'accounts', 'auth')


class _Page(HTMLParser):
    """What a page says about its pictures: meta tags, <video>/<source>, <img> (with the size it declares)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.videos, self.imgs, self.title = {}, [], [], ''
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): v for k, v in attrs if v is not None}
        if tag == 'meta':
            key = (a.get('property') or a.get('name') or '').lower()
            if key and a.get('content'):
                self.meta.setdefault(key, []).append(a['content'].strip())
        elif tag in ('video', 'source') and a.get('src'):
            if tag == 'video' or 'video' in (a.get('type') or 'video'):
                self.videos.append(a['src'].strip())
        elif tag == 'img':
            src = a.get('data-src') or a.get('src') or ''
            if not src and a.get('srcset'):
                src = a['srcset'].split(',')[-1].strip().split(' ')[0]
            if src:
                try:
                    size = int(float(a.get('width') or 0)) * int(float(a.get('height') or 0))
                except ValueError:
                    size = 0
                self.imgs.append((src.strip(), size))
        elif tag == 'title':
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and len(self.title) < 200:
            self.title += data


def _is_clip(u):
    p = urllib.parse.urlparse(u).path.lower()
    return p.endswith(('.mp4', '.webm', '.m4v', '.mov'))


def parse_page(html, base_url=''):
    """What a page (its HTML, as text) offers: {'video': url | None, 'gif': url | None, 'title': str, 'site': str}.
    A clip is the page's own sharing video (og:video, twitter:player:stream) or a <video>; a GIF is a .gif the page
    shares or shows (the biggest by its declared size). An embed player page (HTML, Flash) is not a clip."""
    p = _Page()
    try:
        p.feed(html or '')
    except Exception:
        pass
    m = p.meta

    def absu(u):
        u = (u or '').replace('&amp;', '&')
        return urllib.parse.urljoin(base_url, u) if u else None
    video = None
    kinds = ' '.join(m.get('og:video:type', []) + m.get('twitter:player:stream:content_type', [])).lower()
    htmlish = 'html' in kinds or 'flash' in kinds
    for key in ('og:video:secure_url', 'og:video:url', 'og:video', 'twitter:player:stream'):
        for u in m.get(key, []):
            u = absu(u)
            if u and _is_clip(u):
                video = u
                break
            if u and not htmlish and key == 'twitter:player:stream' and '/embed' not in u:
                video = u
                break
        if video:
            break
    if not video:
        for u in p.videos:
            u = absu(u)
            if u and _is_clip(u):
                video = u
                break
    gif = None
    for key in ('og:image:secure_url', 'og:image:url', 'og:image', 'twitter:image', 'twitter:image:src'):
        for u in m.get(key, []):
            u = absu(u)
            if u and urllib.parse.urlparse(u).path.lower().endswith('.gif'):
                gif = u
                break
        if gif:
            break
    if not gif:
        gifs = [(absu(u), z) for u, z in p.imgs if urllib.parse.urlparse(u.split('?')[0]).path.lower().endswith('.gif')]
        gifs = [g for g in gifs if g[0]]
        if gifs:
            gif = max(gifs, key=lambda g: g[1])[0]
    title = ((m.get('og:title') or m.get('twitter:title') or [''])[0] or p.title).strip()
    site = ((m.get('og:site_name') or [''])[0] or urllib.parse.urlparse(base_url).netloc.replace('www.', '')).strip()
    return {'video': video, 'gif': gif, 'title': ' '.join(title.split())[:120], 'site': site[:60]}


def _page_html(url):
    """(html text, final address) of one page, read like a browser does (one address, PAGE_SECONDS at most)."""
    req = urllib.request.Request(url, headers={'User-Agent': PAGE_UA, 'Accept': 'text/html,application/xhtml+xml',
                                               'Accept-Language': 'en'})
    with urllib.request.urlopen(req, timeout=PAGE_SECONDS) as r:
        raw = r.read(PAGE_BYTES)
        final = r.geturl()
        charset = r.headers.get_content_charset() or 'utf-8'
    return raw.decode(charset, errors='replace'), final


def page_media(url):
    """The GIF or clip one page shows: {'url', 'kind': 'video' | 'gif', 'title', 'site', 'page'}, else None (a page
    that needs a sign-in, shows only a still picture, or can't be read: skipped, with a line saying why in `why`
    of the last call: `page_media.why`). A clip comes first, then the GIF."""
    page_media.why = ''
    try:
        html, final = _page_html(url)
    except urllib.error.HTTPError as e:
        page_media.why = 'the site shows it only with a sign-in, or refuses programs (the answer was %d)' % e.code if e.code in (401, 403) else f'the page answered {e.code}'
        return None
    except Exception:
        page_media.why = 'the page could not be read'
        return None
    parts = [x for x in urllib.parse.urlparse(final).path.lower().split('/') if x]
    if any(w in parts[:1] for w in SIGN_IN_WORDS) and final.split('?')[0] != url.split('?')[0]:
        page_media.why = 'it asks for a sign-in'
        return None
    got = parse_page(html, final)
    pick = ('video', got['video']) if got['video'] else ('gif', got['gif']) if got['gif'] else None
    if not pick:
        page_media.why = 'the page shows no GIF or clip (only pictures, or it is built by scripts)'
        return None
    return {'url': pick[1], 'kind': pick[0], 'title': got['title'], 'site': got['site'], 'page': url}


page_media.why = ''


def _media_bytes(url):
    req = urllib.request.Request(url, headers={'User-Agent': PAGE_UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(MEDIA_BYTES + 1)
    if len(data) > MEDIA_BYTES:
        raise ValueError('too big')
    return data


def gif_to_mp4(src, out, loop_s=12.0, plays=GIF_PLAYS, max_s=None):
    """Any GIF (or short clip) as an H.264 MP4 Resolve and the judge's sheets can read: the size kept (even sides),
    no sound, played again up to `plays` times in all until it lasts `loop_s` seconds (a long clip is not repeated;
    max_s: a longer one is cut to its first max_s seconds).
    The original stays next to it. -> out, or None."""
    import math
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(src)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        once = float((r.stdout or '').strip().splitlines()[0])
    except (ValueError, IndexError):
        once = 0.0
    loops = max(0, min(plays, math.ceil(loop_s / once)) - 1) if once > 0 else 0
    out = Path(out)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-stream_loop', str(loops), '-i', str(src), '-an',
                    *(['-t', str(max_s)] if max_s else []),
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
                    '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-movflags', '+faststart', str(out)], check=False)
    return out if out.exists() and out.stat().st_size > 0 else None


def web_media(url):
    """The network part of web_gif(): (the page's media, its bytes), or (None, why: '' when nothing to say). A direct
    .gif link as it is, any other link through the page reader. 2.1.0 (vision 009): may be fetched ahead."""
    from . import downloads
    ahead, got = downloads.ready('web_media', url)
    if ahead:
        return got
    kind, _ = link_kind(url)
    if kind == 'gif':
        media = {'url': url, 'kind': 'gif', 'title': '', 'site': urllib.parse.urlparse(url).netloc.replace('www.', ''),
                 'page': url}
    else:
        media = page_media(url)
        if not media:
            return None, page_media.why or ''
    try:
        return media, _media_bytes(media['url'])
    except Exception:
        return None, ''


def web_gif(url, whose="the owner's link", mark=None):
    """A GIF (or short clip) from a link, as a video source for given_sources: a direct .gif link as it is, any
    other link through the page reader. Kept in the library as web/<checksum>/ (gif.mp4, original.*): the same GIF
    from two sites is one source. -> {'asset', 'title', 'official', 'fp', 'video', 'gif', 'site', ...} or None."""
    import hashlib
    from . import moments
    mark = mark or {}
    media, data = web_media(url)
    if not media:
        if data:
            print(f'  {url}: {data}', flush=True)
        return None
    h = hashlib.sha1(data).hexdigest()[:12]
    aid, folder = f'web:{h}', library() / 'web' / h
    mp4 = folder / 'gif.mp4'
    if not mp4.exists():
        folder.mkdir(parents=True, exist_ok=True)
        ext = '.gif' if media['kind'] == 'gif' else Path(urllib.parse.urlparse(media['url']).path).suffix or '.mp4'
        orig = folder / f'original{ext}'
        orig.write_bytes(data)
        if not gif_to_mp4(orig, mp4):
            return None
    fp = moments.fingerprint(mp4, folder)
    if fp is None:
        return None
    site = media['site'] or 'the web'
    ix = index()['assets'].get(aid) or {}
    title = ix.get('title') or f"GIF on {site}: {media['title'] or url}"
    remember(aid, source='web', url=media['page'] or url, title=title, official=False, folder=f'web/{h}',
             file=str(mp4.relative_to(library())), height=height_of(mp4),
             licence=f'{whose} (a GIF or clip on {site}): copyright with its owner, unclear',
             **({} if ix.get('given') else mark))
    try:
        from . import library_files as lf
        lf.register(mp4, aid, 'gif')
    except Exception as e:
        if e.__class__.__name__ == 'NotInTests':
            raise
    return {'asset': aid, 'title': title, 'official': False, 'fp': fp, 'video': str(mp4), 'gif': True, 'site': site,
            **mark}


# ---------------------------------------------------------------- pictures

WIKI_BUSY_WAITS = (3, 8, 15)    # 2.1.0: Commons' search answers "too busy, try again later" now and then; it was
                                # taken as "no pictures" (the fresh test: well-known actresses with no photo found)


def wiki_pages(query, n=8, props='url|extmetadata|mime'):
    """Wikimedia Commons' search: its pages (pictures), best first; [] when it doesn't answer."""
    for wait in WIKI_BUSY_WAITS + (None,):
        try:
            j = json.loads(wiki_get('https://commons.wikimedia.org/w/api.php', {
                'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': f'{query} filetype:bitmap',
                'gsrnamespace': 6, 'gsrlimit': n, 'prop': 'imageinfo', 'iiprop': props,
                'iiurlwidth': 1280}))
        except Exception:
            return []
        if (j.get('error') or {}).get('code') != 'cirrussearch-too-busy-error':
            break
        if wait is None:                            # still busy: nothing this time (a later search asks again)
            return []
        time.sleep(wait)
    return sorted((j.get('query') or {}).get('pages', {}).values(), key=lambda p: p.get('index', 0))


def wikimedia(query, n=8):
    """Pictures from Wikimedia Commons: [{id, file, title, author, licence, url}] (downloaded, 1280 px wide).
    (The search is ClipKaro's broll.commons, same owner, MIT.) EK-032: a documentary's old pictures, with their year and their
    big copies: oldsources.commons()."""
    folder = library() / 'wikimedia'
    folder.mkdir(parents=True, exist_ok=True)
    import html
    out = []
    for p in wiki_pages(query, n):
        ii = (p.get('imageinfo') or [{}])[0]
        if ii.get('mime') not in ('image/jpeg', 'image/png'):
            continue
        meta = ii.get('extmetadata') or {}
        author = html.unescape(re.sub(r'<[^>]+>', '', (meta.get('Artist') or {}).get('value', ''))).strip() or 'unknown'
        lic = (meta.get('LicenseShortName') or {}).get('value', '')
        url = ii.get('thumburl') or ii.get('url')
        name = re.sub(r'[^A-Za-z0-9._-]', '_', p['title'][5:])[:90]
        f = folder / name
        try:
            if not f.exists():
                f.write_bytes(wiki_get(url))
        except Exception:
            continue
        aid = f'wikimedia:{name}'
        remember(aid, source='wikimedia', url=ii.get('descriptionurl') or url, title=p['title'][5:], author=author[:80],
                 licence=lic, credit_line=f'{author[:60]}, {lic}, Wikimedia Commons', file=str(f.relative_to(library())))
        out.append({'id': aid, 'file': str(f), 'title': p['title'][5:], 'author': author[:80], 'licence': lic,
                    'url': ii.get('descriptionurl') or url})
    return out


TMDB_API = ('https://api.themoviedb.org/3', 'https://api.tmdb.org/3')   # 1.5.0: the second address when the first drops


def _tmdb(path, params):
    """A TMDB API answer; some networks drop the main address now and then, TMDB's second one answers the same."""
    for i, base in enumerate(TMDB_API):
        try:
            return _get(base + path, params)
        except urllib.error.HTTPError:
            raise
        except Exception:
            if i == len(TMDB_API) - 1:
                raise


def tmdb_images(title, year=None, n=12):
    """A film's backdrops and posters from TMDB (needs your free key in keys.json): [{id, file, kind, title}]."""
    key = key_of('tmdb')
    if not key:
        return []
    try:
        res = json.loads(_tmdb('/search/movie', {'api_key': key, 'query': title, **({'year': year} if year else {})}))
        hits = res.get('results') or []
        if not hits:
            return []
        mid = hits[0]['id']
        imgs = json.loads(_tmdb(f'/movie/{mid}/images', {'api_key': key}))
    except Exception:
        return []
    folder = library() / 'tmdb' / str(mid)
    folder.mkdir(parents=True, exist_ok=True)
    expires = (datetime.date.today() + datetime.timedelta(days=TMDB_DAYS)).isoformat()
    out = []
    for kind in ('backdrops', 'posters'):
        for im in (imgs.get(kind) or [])[:n // 2]:
            fp = im.get('file_path')
            if not fp:
                continue
            f = folder / f"{kind[:-1]}-{fp.strip('/')}"
            try:
                if not f.exists():
                    f.write_bytes(_get(f'https://image.tmdb.org/t/p/w1280{fp}', timeout=60))
            except Exception:
                continue
            aid = f'tmdb:{mid}:{kind[:-1]}:{fp.strip("/")}'
            remember(aid, source='tmdb', url=f'https://www.themoviedb.org/movie/{mid}', title=f'{title} ({kind[:-1]})',
                     licence='studio image via the TMDB API: credit TMDB; non-commercial terms', file=str(f.relative_to(library())),
                     expires=expires)
            out.append({'id': aid, 'file': str(f), 'kind': kind[:-1], 'title': f'{title} ({kind[:-1]})'})
    return out


def stock_videos(query, n=6):
    """Free stock video clips (Pexels, else Pixabay; your free keys in keys.json): [{id, file, author, licence}]."""
    k = {'pexels': key_of('pexels'), 'pixabay': key_of('pixabay')}
    out = []
    try:
        if k.get('pexels'):
            j = json.loads(_get('https://api.pexels.com/videos/search', {'query': query, 'per_page': n},
                                headers={'Authorization': k['pexels']}))
            for v in j.get('videos', []):
                fs = sorted((x for x in v.get('video_files', []) if x.get('file_type') == 'video/mp4'),
                            key=lambda x: abs((x.get('height') or 0) - 1080))
                if fs:
                    out.append({'id': f"pexels:{v['id']}", 'url': fs[0]['link'], 'page': v.get('url'),
                                'author': (v.get('user') or {}).get('name', 'Pexels'), 'licence': 'Pexels licence'})
        elif k.get('pixabay'):
            j = json.loads(_get('https://pixabay.com/api/videos/', {'key': k['pixabay'], 'q': query, 'per_page': max(3, n)}))
            for v in j.get('hits', []):
                vs = v.get('videos') or {}
                pick = vs.get('large') or vs.get('medium') or {}
                if pick.get('url'):
                    out.append({'id': f"pixabay:{v['id']}", 'url': pick['url'], 'page': v.get('pageURL'),
                                'author': v.get('user', 'Pixabay'), 'licence': 'Pixabay content licence'})
    except Exception:
        return []
    folder = library() / 'stock'
    folder.mkdir(parents=True, exist_ok=True)
    got = []
    for c in out:
        f = folder / (c['id'].replace(':', '-') + '.mp4')
        try:
            if not f.exists():
                f.write_bytes(_get(c['url'], timeout=180))
        except Exception:
            continue
        remember(c['id'], source=c['id'].split(':')[0], url=c.get('page'), title=f"{query} ({c['author']})",
                 author=c['author'], licence=c['licence'], file=str(f.relative_to(library())),
                 expires=(datetime.datetime.now() + datetime.timedelta(hours=PIXABAY_HOURS)).isoformat(timespec='minutes')
                 if c['id'].startswith('pixabay') else None)
        got.append({**c, 'file': str(f)})
    return got


# ---------------------------------------------------------------- GIFs on the web (1.2.0)
# The owner: "if you couldn't find a video on YouTube, you just search a high quality GIF ... a GIF is like an easy
# way". GIPHY: a free key (keys.json "giphy"; 100 searches an hour; 1.5.0: several keys, the next when one's hour is
# used up), its official search API, MP4 copies of every GIF.
# Tenor's API, the other big one, closed on 30 June 2026 (docs/research.md, section 19).

GIPHY_LOOP_S = 12.0          # a GIF lasts 2-5 s; its copy is looped to at least this (the words about it often last longer)
GIPHY_RATING = 'pg-13'
GIPHY_REST_S = 3600          # a key whose 100 searches an hour are used up rests this long


def giphy_file(gid, src=None):
    """A GIF kept as an MP4 looped to at least GIPHY_LOOP_S seconds (src: its MP4 on GIPHY; by default GIPHY's usual
    address for the id) -> path, or None."""
    import math
    from . import downloads
    folder = library() / 'giphy'
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f'{gid}.mp4'
    if f.exists():
        return f
    ahead, got = downloads.ready('giphy_file', gid, src)         # 2.1.0 (vision 009): tried with others just now
    if ahead:
        return got
    raw = folder / f'{gid}.raw.mp4'
    try:
        raw.write_bytes(_get(src or f'https://media.giphy.com/media/{gid}/giphy.mp4', timeout=120))
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(raw)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        once = float((r.stdout or '0').strip() or 0)
        loops = max(0, math.ceil(GIPHY_LOOP_S / once) - 1) if once > 0 else 0
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-stream_loop', str(loops), '-i', str(raw), '-an',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
                        '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-movflags', '+faststart', str(f)], check=False)
    except Exception:
        pass
    raw.unlink(missing_ok=True)
    return f if f.exists() else None


def giphy(query, n=4):
    """GIFs for a search: [{id, file, title, author, official, height, url}], each kept as an MP4 looped to at least
    GIPHY_LOOP_S seconds. [] without a key, or when GIPHY can't be reached."""
    j = None
    for k in keys_now('giphy'):
        try:
            j = json.loads(_get('https://api.giphy.com/v1/gifs/search',
                                {'api_key': k, 'q': query, 'limit': n, 'rating': GIPHY_RATING, 'lang': 'en'}))
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:                    # this key's searches for the hour are used up: the next key
                rest_key('giphy', k, GIPHY_REST_S)
            elif e.code in (401, 403):           # a key GIPHY refuses: rests a day
                rest_key('giphy', k, 24 * 3600)
            else:
                return []
        except Exception:
            return []
    if j is None:
        return []
    from . import downloads
    ahead = []                                  # 2.1.0 (vision 009): the files a few at a time, then the loop
    for g in j.get('data') or []:
        imgs = g.get('images') or {}
        src = (imgs.get('original') or {}).get('mp4') or (imgs.get('original_mp4') or {}).get('mp4')
        gid = str(g.get('id') or '')
        if src and re.fullmatch(r'[A-Za-z0-9]+', gid):
            ahead.append(downloads.job(giphy_file, gid, src))
    downloads.prefetch(ahead)
    out = []
    for g in j.get('data') or []:
        imgs = g.get('images') or {}
        best = imgs.get('original') or {}
        src = best.get('mp4') or (imgs.get('original_mp4') or {}).get('mp4')
        gid = str(g.get('id') or '')
        if not src or not re.fullmatch(r'[A-Za-z0-9]+', gid):
            continue
        f = giphy_file(gid, src)
        if not f:
            continue
        user = g.get('user') or {}
        author = user.get('display_name') or g.get('username') or 'GIPHY'
        official = is_official(author, g.get('title'), bool(user.get('is_verified'))) or \
            is_official(g.get('username'), g.get('title'), bool(user.get('is_verified')))
        try:
            height = int(best.get('height') or 0) or None
        except ValueError:
            height = None
        title = f"GIF on GIPHY: {g.get('title') or query} (by {author})"
        remember(f'giphy:{gid}', source='giphy', url=g.get('url'), title=title, author=author, official=official,
                 height=height, file=str(f.relative_to(library())),
                 licence=OFFICIAL_LICENCE if official else 'a GIF on GIPHY: copyright with its owner, unclear')
        out.append({'id': f'giphy:{gid}', 'file': str(f), 'title': title, 'author': author, 'official': official,
                    'height': height, 'url': g.get('url')})
    return out


# ---------------------------------------------------------------- Tumblr and KLIPY (2.1.0, vision 012 phase 2)
# Tumblr: its API reads public posts by tag with the owner's free key (keys.json "tumblr", the OAuth consumer key used as
# api_key); fans post film and TV scenes there as sharp GIFs. Its post pages refuse programs, so the API is the way.
# A post's credit is its blog; the GIFs are fan-made. KLIPY: Tenor's replacement (a free key, keys.json "klipy"); its
# files come as MP4. Both: a key that is refused rests like the others. Their terms: credited, and not kept for ever
# (the library forgets them after GIF_DAYS, as TMDB's are).

GIF_MAX_S = 30               # Tumblr's "GIFs" are often whole fan clips: only the first 30 s are kept
GIF_DAYS = 30                # Tumblr's and KLIPY's terms: a result is not kept beyond use; the library forgets it after this
TUMBLR_REST_S = 3600         # a key that is over its hourly limit rests this long (a refused key: a day)
KLIPY_REST_S = 3600
TUMBLR_API = 'https://api.tumblr.com/v2/tagged'
KLIPY_API = 'https://api.klipy.com/api/v1/{key}/gifs/search'
KLIPY_CUSTOMER = 'editkaro'


def _gif_expires():
    return (datetime.date.today() + datetime.timedelta(days=GIF_DAYS)).isoformat()


def tumblr_media(post):
    """The GIFs and clips one Tumblr post (as /v2/tagged gives it) shows: [(url, kind)] with kind 'gif' or 'video'.
    New-style posts carry them in their HTML (an <img> ending .gif, a <video> / <source>, or a figure whose
    data-npf is a Tumblr-hosted video); old-style ones in `photos` and `video_url`."""
    import html as htmlmod
    out = []

    def add(u, kind):
        if u and u.startswith('http') and (u, kind) not in out:
            out.append((u, kind))
    for ph in post.get('photos') or []:
        u = ((ph or {}).get('original_size') or {}).get('url') or ''
        if u.lower().split('?')[0].endswith('.gif'):
            add(u, 'gif')
    if post.get('video_url') and str(post['video_url']).lower().split('?')[0].endswith('.mp4'):
        add(post['video_url'], 'video')
    chunks = [post.get('body') or '', post.get('answer') or '', post.get('caption') or '']
    chunks += [(t or {}).get('content_raw') or (t or {}).get('content') or '' for t in post.get('trail') or []]
    for h in chunks:
        if not isinstance(h, str):
            continue
        for m in re.finditer(r'<img\b[^>]*>', h, re.I):
            tag = m.group(0)
            for attr in ('data-orig-src', 'src'):
                a = re.search(attr + r'="([^"]+)"', tag)
                if a and a.group(1).lower().split('?')[0].endswith('.gif'):
                    add(htmlmod.unescape(a.group(1)), 'gif')
                    break
        for m in re.finditer(r'<(?:video|source)\b[^>]*?src="([^"]+)"', h, re.I):
            u = htmlmod.unescape(m.group(1))
            if u.lower().split('?')[0].endswith(('.mp4', '.mov')):
                add(u, 'video')
        for m in re.finditer(r'data-npf=(["\'])(.*?)\1', h):          # (either quote: "content" and "content_raw" differ)
            try:
                d = json.loads(htmlmod.unescape(m.group(2)))
            except ValueError:
                continue
            if d.get('type') == 'video' and d.get('provider') == 'tumblr':
                u = (d.get('media') or {}).get('url') or d.get('url')       # its MP4 copy, else the original file
                add(u, 'video')
    return out


def _keep_gif(folder, name, src, kind='gif'):
    """One GIF or clip fetched and kept as an MP4 looped like GIPHY's (the original is not kept) -> path, or None."""
    from . import downloads
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f'{name}.mp4'
    if f.exists():
        return f
    ahead, got = downloads.ready('_keep_gif', folder, name, src, kind)   # 2.1.0 (vision 009): tried with others just now
    if ahead:
        return got
    raw = folder / f'{name}.raw.{"gif" if kind == "gif" else "mp4"}'
    try:
        raw.write_bytes(_media_bytes(src))
        gif_to_mp4(raw, f, loop_s=GIPHY_LOOP_S, max_s=GIF_MAX_S)
    except Exception:
        pass
    raw.unlink(missing_ok=True)
    return f if f.exists() and f.stat().st_size > 0 else None


def _api_json(name, url_of, params_of, rest_s):
    """One API search with the service's keys in order (a key over its limit rests, the next is tried) -> dict, or None."""
    for k in keys_now(name):
        try:
            return json.loads(_get(url_of(k), params_of(k)))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                rest_key(name, k, rest_s)
            elif e.code in (401, 403):
                rest_key(name, k, 24 * 3600)
            else:
                return None
        except Exception:
            return None
    return None


def tumblr(tag, n=4):
    """Fan GIFs and clips for a tag on Tumblr: [{id, file, title, author, official, fan, height, url, site}], each kept as
    an MP4 looped to at least GIPHY_LOOP_S seconds, at most n. [] without a key, or when Tumblr can't be reached."""
    j = _api_json('tumblr', lambda k: TUMBLR_API, lambda k: {'tag': tag, 'api_key': k, 'limit': 20}, TUMBLR_REST_S)
    from . import downloads
    ahead, hs = [], set()                       # 2.1.0 (vision 009): the first n files a few at a time, then the loop
    for post in ((j or {}).get('response') or []):
        for src, kind in (tumblr_media(post) if isinstance(post, dict) else []):
            h = hashlib.sha1(src.encode('utf-8')).hexdigest()[:12]
            if h not in hs and len(hs) < n:
                hs.add(h)
                ahead.append(downloads.job(_keep_gif, library() / 'tumblr', h, src, kind))
    downloads.prefetch(ahead)
    out, seen = [], set()
    for post in ((j or {}).get('response') or []):
        if not isinstance(post, dict):
            continue
        for src, kind in tumblr_media(post):
            if len(out) >= n:
                return out
            h = hashlib.sha1(src.encode('utf-8')).hexdigest()[:12]
            if h in seen:
                continue
            seen.add(h)
            f = _keep_gif(library() / 'tumblr', h, src, kind)
            if not f:
                continue
            blog = post.get('blog_name') or (post.get('blog') or {}).get('name') or 'a Tumblr blog'
            url = post.get('post_url') or ''
            title = f"GIF on Tumblr: {(post.get('summary') or tag)[:80]} (by {blog})"
            remember(f'tumblr:{h}', source='tumblr', url=url, title=title, author=blog, official=False, fan=True,
                     height=height_of(f), file=str(f.relative_to(library())), expires=_gif_expires(),
                     licence='a fan-made GIF on Tumblr (by the blog %s): copyright with its owner, unclear' % blog)
            out.append({'id': f'tumblr:{h}', 'file': str(f), 'title': title, 'author': blog, 'official': False,
                        'fan': True, 'height': height_of(f), 'url': url, 'site': 'Tumblr'})
    return out


def klipy(query, n=4):
    """GIFs for a search on KLIPY (Tenor's replacement), kept as MP4s looped like GIPHY's: [{id, file, title, author,
    official, height, url, site}]. [] without a key ("klipy" in keys.json), or when KLIPY can't be reached or refuses."""
    j = _api_json('klipy', lambda k: KLIPY_API.format(key=urllib.parse.quote(k, safe='')),
                  lambda k: {'q': query, 'per_page': max(n, 1), 'customer_id': KLIPY_CUSTOMER}, KLIPY_REST_S)
    out = []
    rows = (((j or {}).get('data') or {}).get('data')) if isinstance(((j or {}).get('data')), dict) else None
    from . import downloads
    ahead = []                                  # 2.1.0 (vision 009): the first n files a few at a time, then the loop
    for g in rows or []:
        if len(ahead) >= n:
            break
        if not isinstance(g, dict) or g.get('type') not in (None, 'gif', 'clip', 'meme'):
            continue
        files = g.get('file') or {}
        pick = next(((files.get(sz) or {}).get('mp4') for sz in ('hd', 'md', 'sm')
                     if ((files.get(sz) or {}).get('mp4') or {}).get('url')), None)
        gid = str(g.get('id') or '')
        if pick and re.fullmatch(r'[A-Za-z0-9_-]+', gid):
            ahead.append(downloads.job(_keep_gif, library() / 'klipy', gid, pick['url'], 'video'))
    downloads.prefetch(ahead)
    for g in rows or []:
        if len(out) >= n:
            break
        if not isinstance(g, dict) or g.get('type') not in (None, 'gif', 'clip', 'meme'):
            continue                                        # an ad or anything else
        files = g.get('file') or {}
        pick = None
        for size in ('hd', 'md', 'sm'):
            m = ((files.get(size) or {}).get('mp4') or {})
            if m.get('url'):
                pick = m
                break
        gid = str(g.get('id') or '')
        if not pick or not re.fullmatch(r'[A-Za-z0-9_-]+', gid):
            continue
        f = _keep_gif(library() / 'klipy', gid, pick['url'], 'video')
        if not f:
            continue
        url = f"https://klipy.com/gifs/{g['slug']}" if g.get('slug') else ''
        title = f"GIF on KLIPY: {g.get('title') or query}"
        try:
            height = int(pick.get('height') or 0) or height_of(f)
        except ValueError:
            height = height_of(f)
        remember(f'klipy:{gid}', source='klipy', url=url, title=title, author='KLIPY', official=False, height=height,
                 file=str(f.relative_to(library())), expires=_gif_expires(),
                 licence='a GIF on KLIPY: copyright with its owner, unclear')
        out.append({'id': f'klipy:{gid}', 'file': str(f), 'title': title, 'author': 'KLIPY', 'official': False,
                    'height': height, 'url': url, 'site': 'KLIPY'})
    return out


def best_height(vid):
    """The best picture height a YouTube video has (one look at its list of formats; kept in the index)."""
    a = index()['assets'].get(f'yt:{vid}') or {}
    if a.get('height'):
        return a['height']
    r = ytdlp('--skip-download', '--print', '%(height)s', f'https://www.youtube.com/watch?v={vid}', timeout=120)
    h = ((r.stdout or '').strip().splitlines() or [''])[-1]
    return int(h) if h.isdigit() else None


# ---------------------------------------------------------------- your meme folder

MEDIA_EXT = ('.gif', '.mp4', '.webm', '.mov', '.png', '.jpg', '.jpeg', '.webp')


def meme_files():
    """{emotion: [paths]} from settings.json "meme_folder" (one folder per emotion)."""
    root = settings().get('meme_folder')
    if not root or not Path(root).is_dir():
        return {}
    out = {}
    for d in sorted(Path(root).iterdir()):
        if d.is_dir():
            files = sorted(p for p in d.iterdir() if p.suffix.lower() in MEDIA_EXT)
            if files:
                out[d.name.lower()] = files
    return out


# ---------------------------------------------------------------- the library's size

def size_gb():
    total = 0
    for root, _, files in os.walk(library()):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total / 1e9


def clean(limit_gb=None, now=None):
    """Remove expired items (a site's terms: TMDB's 6 months, Pixabay's day: the file and its record), then the
    files of the oldest unused ones while the library is over its size limit (never one used by a project). 010:
    what was learned about those stays in the library (a later video fetches them again). -> [asset ids whose files
    were removed]."""
    from . import library as libdb
    limit = float(limit_gb if limit_gb is not None else settings().get('asset_cache_gb', 30))
    ix = index()
    gone = []
    today = (now or datetime.datetime.now()).isoformat(timespec='minutes')
    for aid, a in list(ix['assets'].items()):
        if a.get('expires') and a['expires'] < today and not a.get('in_use'):
            _remove(a)
            gone.append(aid)
            libdb.forget(aid)                       # the one way a record goes: the site's terms
            del ix['assets'][aid]
    if size_gb() > limit:
        for aid, a in sorted(ix['assets'].items(), key=lambda kv: kv[1].get('fetched', '')):
            if a.get('in_use') or a.get('used') or not (a.get('folder') or a.get('file')) \
                    or not libdb.on_disk(library(), a):
                continue
            _remove(a)
            gone.append(aid)
            if size_gb() <= limit:
                break
    return gone


def _remove(a):
    for key in ('file',):
        if a.get(key):
            (library() / a[key]).unlink(missing_ok=True)
    if a.get('source') == 'youtube' and a.get('folder'):
        shutil.rmtree(library() / a['folder'], ignore_errors=True)


def wait(seconds):
    time.sleep(seconds)
