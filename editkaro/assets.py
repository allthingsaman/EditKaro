"""The asset library (Phase 3): every clip and picture EditKaro finds, kept once and shared by all your projects.

Where things come from (docs/assets-and-copyright.md): YouTube (official trailers, teasers, songs, and scenes of
films you name), Wikimedia Commons (public-domain and openly licensed pictures), TMDB (posters and film stills,
with your free key), Pexels and Pixabay (stock video, with your free keys), and your own meme folder.

The library (`~/.cache/editkaro/assets`, or settings.json "asset_library"): index.json with every asset's
source, title, licence and where it was used; one folder per source (yt/<id>/, wikimedia/, tmdb/<id>/, pexels/,
pixabay/, mine/). Search copies are small (360p) and deleted once their frames are fingerprinted; the pieces used
on the timeline are fetched at full quality with 2 s handles. Never committed, never uploaded.

API keys live in a private file outside git: ~/.cache/editkaro/keys.json ({"tmdb": "...", "pexels": "...",
"pixabay": "..."}); a source without its key is simply skipped.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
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
    return load_json(library() / 'index.json', {}) or {'version': 1, 'assets': {}}


def save_index(ix):
    save_json(library() / 'index.json', ix)


def remember(asset_id, **info):
    ix = index()
    a = ix['assets'].setdefault(asset_id, {})
    a.update({k: v for k, v in info.items() if v is not None})
    a.setdefault('fetched', datetime.date.today().isoformat())
    a.setdefault('used', [])
    save_index(ix)
    return a


def keys():
    return load_json(CACHE / 'keys.json', {}) or {}


def official_names():
    path = DATA / 'official_channels.txt'
    names = set()
    if path.exists():
        for ln in path.read_text(encoding='utf-8').splitlines():
            ln = ln.strip()
            if ln and not ln.startswith('#'):
                names.add(ln.lower())
    return names


def is_official(channel, title, verified=False):
    ch = (channel or '').lower().strip()
    names = official_names()
    if ch in names or any(ch == n or ch.startswith(n + ' ') for n in names):
        return True
    return bool(verified) and 'official' in (title or '').lower()


YEAR = re.compile(r'\b(19[2-9]\d|20[0-4]\d)\b')
FUZZY_FROM = 12               # names this long may differ a little in spelling ("Akele Ham Akele Tum")


def _norm(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower().replace('&', ' and ')
    s = re.sub(r'\bversus\b', 'vs', s)
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', s).split())


def names_it(title, name, year=None):
    """True when a video's or picture's title names this film or person: the name's words in order (a leading "the"
    may be missing; a long name may differ a little in spelling), not as the end of a longer title ("The War of the
    Roses" does not name "The Roses"), and no other year in it (a 1989 upload is not the 2025 film)."""
    import difflib
    t, n = _norm(title).split(), _norm(name).split()
    found = bool(n) and DEVANAGARI.search(title or '') and _names_by_sound(title, name)
    if not found and (not t or not n):
        return False
    names = [n] + ([n[1:]] if n[0] == 'the' and len(n) > 2 else [])
    for nm in ([] if found else names):
        k, want = len(nm), ' '.join(nm)
        for i in range(len(t) - k + 1):
            win = ' '.join(t[i:i + k])
            same = win == want or (len(want) >= FUZZY_FROM and difflib.SequenceMatcher(None, win, want).ratio() >= 0.85)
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


# ---------------------------------------------------------------- YouTube

def ytdlp(*args, timeout=900):
    cmd = [sys.executable, '-m', 'yt_dlp', '--no-progress', '--retries', '5']
    if shutil.which('node'):
        cmd += ['--js-runtimes', 'node']
    return subprocess.run(cmd + list(args), capture_output=True, text=True, encoding='utf-8', errors='replace',
                          timeout=timeout)


def youtube_search(query, n=8, max_len=900):
    """[{id, title, channel, duration, official}] for a search, other creators' videos (reviews, reactions,
    explainers, Shorts) left out unless they come from an official channel; official results first."""
    r = ytdlp('--flat-playlist', '--print', '%(id)s\t%(title)s\t%(channel)s\t%(duration)s\t%(channel_is_verified)s',
              f'ytsearch{n}:{query}', timeout=180)
    out = []
    for ln in (r.stdout or '').splitlines():
        vid, title, channel, dur, ver = (ln.split('\t') + [''] * 5)[:5]
        try:
            dur = float(dur)
        except ValueError:
            continue
        if not 15 <= dur <= max_len:
            continue
        if channel in ('', 'NA'):               # the quick search sometimes leaves the channel out
            channel, ver = channel_of(vid)
        official = is_official(channel, title, ver == 'True')
        if not official and NOT_OTHERS.search(title or ''):
            continue
        fan = not official and bool(FAN_MADE.search(title or ''))
        if fan and not settings().get('broll_fan_material', True):
            continue
        out.append({'id': vid, 'title': title, 'channel': channel, 'duration': dur, 'official': official, 'fan': fan})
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


def search_copy(vid):
    """A small (360p) copy of a YouTube video for searching inside it: its path, or None."""
    folder = library() / 'yt' / vid
    path = folder / 'search.mp4'
    if path.exists():
        return path
    folder.mkdir(parents=True, exist_ok=True)
    r = ytdlp('-f', f'bv*[height<={SEARCH_HEIGHT}][vcodec^=avc1]/b[height<={SEARCH_HEIGHT}][vcodec^=avc1]/'
                    f'bv*[height<={SEARCH_HEIGHT}]/b[height<={SEARCH_HEIGHT}]',
              '-o', str(folder / 'search.%(ext)s'), f'https://www.youtube.com/watch?v={vid}', timeout=900)
    got = sorted(folder.glob('search.*'))
    got = [g for g in got if g.suffix in ('.mp4', '.webm', '.mkv')]
    if r.returncode != 0 or not got:
        return None
    if got[0].suffix != '.mp4' or _codec(got[0]) != 'h264':          # OpenCV can't read every codec (AV1)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(got[0]), '-an', '-c:v', 'libx264', '-preset', 'veryfast',
                        '-crf', '26', str(path)], check=False)
        if got[0] != path:
            got[0].unlink(missing_ok=True)
    elif got[0] != path:
        got[0].replace(path)
    return path if path.exists() else None


def _codec(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name',
                        '-of', 'csv=p=0', str(path)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return (r.stdout or '').strip()


def piece(vid, a, b, height=1080):
    """The used piece of a YouTube video at full quality (up to `height`), with HANDLE seconds on each side:
    (path, offset = its start in the source). Fetched once; reused when it already covers [a, b]."""
    folder = library() / 'yt' / vid
    folder.mkdir(parents=True, exist_ok=True)
    for p in folder.glob('piece-*.mp4'):
        m = re.match(r'piece-([0-9.]+)-([0-9.]+)\.mp4$', p.name)
        if m and float(m.group(1)) <= a - 0.2 and float(m.group(2)) >= b + 0.2:
            return p, float(m.group(1))
    lo, hi = max(0.0, a - HANDLE), b + HANDLE
    out = folder / f'piece-{lo:.1f}-{hi:.1f}.mp4'
    r = ytdlp('-f', f'bv*[height<={height}][vcodec^=avc1]+ba[ext=m4a]/b[height<={height}]/bv*[height<={height}]+ba/b',
              '--download-sections', f'*{lo:.2f}-{hi:.2f}', '--force-keyframes-at-cuts',
              '--merge-output-format', 'mp4', '-o', str(out), f'https://www.youtube.com/watch?v={vid}', timeout=900)
    if r.returncode != 0 or not out.exists():
        return None, None
    return out, lo


# ---------------------------------------------------------------- pictures

def wikimedia(query, n=8):
    """Pictures from Wikimedia Commons: [{id, file, title, author, licence, url}] (downloaded, 1280 px wide).
    (The search is ClipKaro's broll.commons, same owner, MIT.)"""
    folder = library() / 'wikimedia'
    folder.mkdir(parents=True, exist_ok=True)
    try:
        j = json.loads(_get('https://commons.wikimedia.org/w/api.php', {
            'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': f'{query} filetype:bitmap',
            'gsrnamespace': 6, 'gsrlimit': n, 'prop': 'imageinfo', 'iiprop': 'url|extmetadata|mime',
            'iiurlwidth': 1280}))
    except Exception:
        return []
    import html
    out = []
    for p in sorted((j.get('query') or {}).get('pages', {}).values(), key=lambda p: p.get('index', 0)):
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
                f.write_bytes(_get(url, timeout=60))
        except Exception:
            continue
        aid = f'wikimedia:{name}'
        remember(aid, source='wikimedia', url=ii.get('descriptionurl') or url, title=p['title'][5:], author=author[:80],
                 licence=lic, credit_line=f'{author[:60]}, {lic}, Wikimedia Commons', file=str(f.relative_to(library())))
        out.append({'id': aid, 'file': str(f), 'title': p['title'][5:], 'author': author[:80], 'licence': lic,
                    'url': ii.get('descriptionurl') or url})
    return out


def tmdb_images(title, year=None, n=12):
    """A film's backdrops and posters from TMDB (needs your free key in keys.json): [{id, file, kind, title}]."""
    key = keys().get('tmdb')
    if not key:
        return []
    try:
        res = json.loads(_get('https://api.themoviedb.org/3/search/movie',
                              {'api_key': key, 'query': title, **({'year': year} if year else {})}))
        hits = res.get('results') or []
        if not hits:
            return []
        mid = hits[0]['id']
        imgs = json.loads(_get(f'https://api.themoviedb.org/3/movie/{mid}/images', {'api_key': key}))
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
    k = keys()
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
    """Remove expired items, then the oldest unused ones while the library is over its size limit (never one
    used by a project). -> [removed asset ids]."""
    limit = float(limit_gb if limit_gb is not None else settings().get('asset_cache_gb', 30))
    ix = index()
    gone = []
    today = (now or datetime.datetime.now()).isoformat(timespec='minutes')
    for aid, a in list(ix['assets'].items()):
        if a.get('expires') and a['expires'] < today and not a.get('in_use'):
            _remove(a)
            gone.append(aid)
            del ix['assets'][aid]
    if size_gb() > limit:
        for aid, a in sorted(ix['assets'].items(), key=lambda kv: kv[1].get('fetched', '')):
            if a.get('in_use') or a.get('used'):
                continue
            _remove(a)
            gone.append(aid)
            del ix['assets'][aid]
            if size_gb() <= limit:
                break
    save_index(ix)
    return gone


def _remove(a):
    for key in ('file',):
        if a.get(key):
            (library() / a[key]).unlink(missing_ok=True)
    if a.get('source') == 'youtube' and a.get('folder'):
        shutil.rmtree(library() / a['folder'], ignore_errors=True)


def wait(seconds):
    time.sleep(seconds)
