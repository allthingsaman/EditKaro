"""EK-049 The gaming library comes with the first gaming video, not before: who never edits one never gets it.

    python run.py fun --fill                    the first set now, by hand (also: go on where it stopped)
    python run.py fun --fill --status           how far it is, and what waits for one look
    python run.py fun --fill --right 1,4,7 --wrong 2,3      your answers to that look (numbers of the sheet; "4=0.5-3.2": only these seconds)
    python run.py fun --fill --wrong <its id>   one that is in the library already is something else
    python run.py fun --fill --weak 5           EK-054: the right line, but its picture shows little (also an id): offered last, a better copy is looked for
    python run.py fun --fill --cheeky           EK-053: the cheeky set (by itself when a video's tone is "adult")
    python run.py fun --popular                 takes what the helper found to be popular now (EK-045: funnow.py)
    python run.py library --memes --remove      the files of the gaming part away (it shows the size and asks; --yes: after his yes)

`beside()` is called when a gaming video begins (stream.py, gamecam.py). An empty library gets the first set then: the famous memes, sounds
and pieces of music of data/fun_starter.json, looked for by name (funstart.py knows how), in a process of its own at low priority, slowly; the edit
never waits, and what is not there yet is simply not offered. At the same moment one `editkaro-trend-scout` helper is asked for, who looks up what
people here laugh about now (EK-045, funnow.py); the clips and sounds in its answer are fetched too. A library that has something in it is never touched. settings.json "fun_starter": false = never by itself.

Everything is written down in fun/start.json (what came, what waits, what was not found and why); where the popular ones were seen stays in
fun/popular.json, on this computer only. For somebody without fun/sources.json the weekly look (funfresh.py) is `weekly()` here: what was not found
before is looked for again.
"""
import contextlib
import datetime
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
from pathlib import Path

from . import fun, funfetch, funlib
from . import funstart as fs
from .common import OUTPUT, ROOT, fmt_size, load_json, save_json, settings

LIST = ROOT / 'data' / 'fun_starter.json'
CHEEKY = ROOT / 'data' / 'fun_cheeky.json'       # EK-053: flirting, double meanings, somebody caught: fetched when a video lives from them
MOST_MB = 300                 # the first set is never larger
ABOUT = (125, 60)             # MB and minutes, as measured (docs/research.md; EK-045: nine more pieces of music): said before it starts
WEEK = 7
LONG_RESTS = (900, 1500)      # seconds: a video site that refuses again and again is left alone so long, then the rest is asked for (it all happens beside the edit)
CARD_MB, BIG_CARD_MB = 1500, 2600     # what the quick and the careful speech model need on the card
CARD_WAIT_S = 240             # the edit's own steps go first: so long the card is waited for, then the processor hears
MUSIC_GAP_S = 20              # (EK-045: 25 s apart it said "too many" after 9 to 13 files on a busy night, a minute apart never)
MUSIC_API = 'https://commons.wikimedia.org/w/api.php'
FREE_LICENCE = re.compile(r'^(cc0|cc by [\d.]+\b(?! ?-)|public domain|pd\b)', re.I)       # (never "share alike" or "no commercial use")
SOUND_API = 'https://api.openverse.org/v1/audio/'
SITE_SIGN = re.compile(r'(www\.|\.(com|net|org|co|xyz|site|me|io)\b|\bsubscribe\b|@\w{3,}|\bdownload\b)', re.I)
WATCH = 'https://www.youtube.com/watch?v='
BESIDE = 'EDITKARO_FUN_BESIDE'     # set for the process that was started beside an edit


# ---------------------------------------------------------------- what is written down

def file_():
    return fun.home() / 'start.json'


def state():
    return load_json(file_(), {}) or {}


@contextlib.contextmanager
def _lock():
    """The edit's own window and the process beside it write the same file: one waits for the other."""
    fun.home().mkdir(parents=True, exist_ok=True)
    lock, start = fun.home() / 'start.lock', time.monotonic()
    while True:
        try:
            lock.touch(exist_ok=False)
            break
        except (FileExistsError, PermissionError):
            if time.monotonic() - start > 15:                # (left behind by a window that was closed)
                break
            time.sleep(0.05)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def note(**changes):
    """Changes the top of start.json. -> it"""
    with _lock():
        doc = {**state(), **changes}
        save_json(file_(), doc)
    return doc


def _keeper(doc):
    """keep() for funstart: what this process changed goes into the file, what another one wrote comes back."""
    before = {k: json.dumps(v, sort_keys=True) for k, v in (doc.get('things') or {}).items()}

    def keep(_=None):
        with _lock():
            now, mine = state(), doc.setdefault('things', {})
            theirs = now.setdefault('things', {})
            for k, v in mine.items():
                if json.dumps(v, sort_keys=True) != before.get(k):
                    theirs[k] = v
            now['beat'] = time.time()
            save_json(file_(), now)
        mine.update(theirs)
        before.update({k: json.dumps(v, sort_keys=True) for k, v in theirs.items()})
    return keep


def alive(pid):
    """Is this process still running?"""
    if not pid:
        return False
    if sys.platform != 'win32':
        try:
            os.kill(int(pid), 0)
            return True
        except (OSError, ValueError):
            return False
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))               # (only asked whether it runs)
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return code.value == 259


def running(s=None):
    """The set is being collected right now, by another process."""
    s = state() if s is None else s
    if not s.get('pid'):                                     # (started a moment ago and not awake yet; the one that was started is not stopped by it)
        return time.time() - float(s.get('starting') or 0) < 90 and os.environ.get(BESIDE) != '1'
    return s['pid'] != os.getpid() and alive(s['pid']) and time.time() - float(s.get('beat') or 0) < 1800


def things():
    """The list, and what the helper found to be popular."""
    now = load_json(fun.home() / 'popular.json', {}) or {}
    return fs.load(LIST) + (now.get('things') or [])


def known():
    """Everything that may wait for a look or stand in start.json: the list, what is popular now, the cheeky set, the film lines of the shelves (EK-054)."""
    from . import funcare, funshelves
    return things() + fs.load(CHEEKY) + funshelves.lines() + funcare.things()


def cheeky():
    """EK-053: the cheeky set, without what this library has already (whoever brought it)."""
    rows = funlib.rows()
    ids, have = {r['id'] for r in rows}, {(r['kind'] == 'sound', ''.join(fs.keys(w))) for r in rows if r['kind'] != 'music' for w in (r['name'], r.get('words')) if w}

    def there(t):
        mine = {k for w in (t['name'], t.get('words')) if w and (k := ''.join(fs.keys(w)))}
        return any(s == (t['kind'] == 'sound') and 2 * min(len(h), len(k)) > 0.86 * (len(h) + len(k)) and fs.alike(h, k) > 0.86 for s, h in have for k in mine)      # (the lengths first: 72 x 1,000 lines)
    return [{**t, 'seen_first': True} for t in fs.load(CHEEKY) if t['id'] not in ids and not there(t)]


def cheeky_due():
    """Is the cheeky set worth a start of its own now? (never while something is fetched, never again on the day it was tried)"""
    return allowed() and settings().get('adult_humour', True) is not False and not running() and _days(state().get('cheeky')) >= WEEK and bool(fs.wanted(cheeky(), state()))


def mb():
    """The size of what this set brought, in MB."""
    n = 0
    for r in funlib.rows():
        if r.get('start'):
            with contextlib.suppress(OSError):
                n += Path(r['path']).stat().st_size
    return n / 1e6


# ---------------------------------------------------------------- when

def allowed():
    cfg = settings()
    if os.environ.get('EDITKARO_LIBRARY') == 'off' and funlib.is_main():       # (the tests never fill his own)
        return False
    return cfg.get('fun_starter', True) is not False and cfg.get('gaming_fun', True) is not False and not funlib.in_json()


def due():
    """Is there a first set to collect? Only for an empty library, one that was removed, or a set that stopped half way."""
    s = state()
    if not allowed() or running(s):
        return False
    if s.get('removed') or (s.get('begun') and not s.get('done')):
        return True
    return not s and not funlib.rows()


def mine():
    """This library was begun by the first set (somebody who has no list of places of his own)."""
    s = state()
    src = funfetch.sources()
    return bool(s.get('done')) and not s.get('removed') and not (src.get('popular') or src.get('catalogues'))


def _days(day):
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(str(day)[:10])).days
    except ValueError:
        return 10 ** 6


def weekly_due(every=WEEK):
    return mine() and allowed() and not running() and _days(state().get('last')) >= float(every)


def start_process(*more):
    """The filling in a process of its own, behind everything else."""
    if os.environ.get('EDITKARO_LIBRARY') == 'off':          # (a test never starts it)
        return None
    log = open(fun.home() / 'start.log', 'a', encoding='utf-8')
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS} if sys.platform == 'win32' else {'start_new_session': True}
    note(pid=None, starting=time.time())                     # (it writes its own number down: a .venv's python on Windows is a door to another process)
    return subprocess.Popen([sys.executable, '-X', 'utf8', '-m', 'editkaro.fun', '--fill', *more], cwd=str(ROOT), stdout=log, stderr=log, stdin=subprocess.DEVNULL, env={**os.environ, BESIDE: '1'}, **flags)


def beside(pdir=None):
    """A gaming video begins: the first set when there is none, said in one line. -> started?"""
    if not due():
        return False
    s, fun_home = state(), fun.home()
    fun_home.mkdir(parents=True, exist_ok=True)
    if s.get('removed'):
        n = sum(1 for r in funlib.rows() if not r.get('gone') and not Path(r['path']).exists())
        print(f'-> a gaming video again: the {n} memes, sounds and pieces of music you removed come back beside this (the edit does not wait)', flush=True)
    elif s.get('begun'):
        print('   (the first set of memes and sounds was not finished: it goes on beside this)', flush=True)
    else:
        n = len(fs.load(LIST))
        print(f'-> your first gaming video: a first set of {n} memes, sounds and pieces of music is collected beside this, once (about {ABOUT[0]} MB and {ABOUT[1]} minutes; the edit '
              'does not wait for it, and what is there is used). Not wanted: settings.json "fun_starter": false', flush=True)
    note(begun=s.get('begun') or datetime.date.today().isoformat())
    scout(pdir)
    start_process()
    return True


# ---------------------------------------------------------------- the doing: searching and fetching

def _seconds(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def videos(words, n=10):
    """The results of a video search, of any length and from anybody (a meme has no official channel)."""
    from . import youtube
    r = youtube.run('--flat-playlist', '--print', '%(id)s\t%(duration)s\t%(view_count)s\t%(title)s', f'ytsearch{n}:{words}', timeout=120)
    if getattr(r, 'refused', False):
        raise fs.Refused('youtube')
    if r.returncode and not (r.stdout or '').strip():
        raise OSError(((r.stderr or '').strip().splitlines() or ['no answer'])[-1][:120])
    out = []
    for ln in (r.stdout or '').splitlines():
        vid, dur, views, title = (ln.split('\t') + [''] * 4)[:4]
        if re.fullmatch(r'[\w-]{11}', vid):
            out.append({'url': WATCH + vid, 'title': title, 's': _seconds(dur), 'views': _seconds(views), 'way': 'youtube'})
    return out


def songs(thing):
    """A piece of music by its title, with its licence, from the open archive's own list of files (its search is often too busy; the list is not)."""
    from . import assets
    out = []
    for q in thing['search']:
        got = json.loads(assets.wiki_get(MUSIC_API, {'action': 'query', 'format': 'json', 'list': 'allimages', 'aisort': 'name', 'aiprefix': q, 'ailimit': 50, 'aiprop': 'url|mime|extmetadata|dimensions'}))
        for i in (got.get('query') or {}).get('allimages') or []:
            meta, dur = i.get('extmetadata') or {}, _seconds(i.get('duration'))

            def plain(k):
                return ' '.join(re.sub(r'<[^>]+>', ' ', (meta.get(k) or {}).get('value') or '').split())
            licence = plain('LicenseShortName')
            if not (str(i.get('mime')).startswith('audio/') or i.get('mime') == 'application/ogg') or not FREE_LICENCE.match(licence) or abs(dur - float(thing['s'])) > 4:
                continue
            who = plain('Attribution') or f"{thing['name']}, by {plain('Artist') or 'unknown'}"
            out.append({'url': i['url'], 'title': i['name'].replace('_', ' '), 's': dur, 'views': 0, 'way': 'music', 'page': i.get('descriptionurl'), 'licence': (meta.get('LicenseUrl') or {}).get('value') or licence,
                        'credit': f'{who}\nLicensed under {licence}' + (f": {(meta.get('LicenseUrl') or {}).get('value')}" if (meta.get('LicenseUrl') or {}).get('value') else '')})
    return sorted(out, key=lambda h: not h['url'].lower().endswith('.mp3'))


def clips(words, n=8):
    """Short clips with their sound from the GIF service the user has a free key for ("klipy" in keys.json); [] without one."""
    from . import assets
    got = assets._api_json('klipy', lambda k: f"https://api.klipy.com/api/v1/{urllib.parse.quote(k, safe='')}/clips/search", lambda k: {'q': words, 'per_page': n, 'customer_id': assets.KLIPY_CUSTOMER}, assets.KLIPY_REST_S)
    rows = ((got or {}).get('data') or {}).get('data') if isinstance((got or {}).get('data'), dict) else []
    return [{'url': u, 'title': x.get('title') or '', 's': 0.0, 'views': 0, 'way': 'klipy', 'page': f"https://klipy.com/clips/{x['slug']}" if x.get('slug') else u}
            for x in rows or [] if isinstance(x, dict) and (u := (x.get('file') or {}).get('mp4')) and isinstance(u, str)]


def free_sounds(words):
    """Plain sounds nobody asks a credit for (CC0), when nothing else came: this search answers only a few times a day without an account."""
    from . import assets
    got = json.loads(assets._get(SOUND_API, {'q': words, 'license': 'cc0', 'page_size': 8}))
    return [{'url': x['url'], 'title': x.get('title') or '', 's': _seconds(x.get('duration')) / 1000, 'views': 0, 'way': 'free sounds', 'page': x.get('foreign_landing_url') or x['url']} for x in got.get('results') or [] if x.get('url')]


def search(thing, words):
    return songs(thing) if thing['kind'] == 'music' else videos(words)


def more(thing):
    """The other places, when the video search has nothing good."""
    if thing['kind'] == 'music':
        return []
    out = []
    plain = re.sub(r'(?i)\b(meme|template|video|clip|green screen|sound effect)s?\b', '', thing['search'][0]).strip()
    for ask in ([lambda: clips(plain)] if thing['kind'] == 'meme' else [lambda: free_sounds(plain)] if not thing.get('words') else []):
        with contextlib.suppress(Exception):
            out += ask()
    return out


def fetch(thing, hit):
    """One search result as a file in fun/new/."""
    from . import youtube
    d = funfetch.home()
    d.mkdir(parents=True, exist_ok=True)
    stem = f"first-{thing['id']}"
    for old in d.glob(f'{stem}.*'):
        old.unlink(missing_ok=True)
    if hit['way'] == 'youtube':
        sound = thing['kind'] == 'sound'
        with youtube.patiently():
            r = youtube.run('-f', 'ba[ext=m4a]/ba/b' if sound else 'bv*[height<=720][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=720]+ba/b[height<=720]/b', '--merge-output-format', 'mp4', '--no-playlist', '--max-filesize', '60M',
                            '-o', str(d / f'{stem}.%(ext)s'), hit['url'], timeout=300)
        got = next((p for p in d.glob(f'{stem}.*') if p.suffix.lower() in fun.MEDIA + fun.SOUNDS), None)
        if not got:
            if getattr(r, 'refused', False):
                raise fs.Refused('youtube')
            raise OSError(((r.stderr or '').strip().splitlines() or ['nothing came'])[-1][:120])
        return got
    ext = Path(urllib.parse.urlparse(hit['url']).path).suffix.lower() or '.mp4'
    data = _piece_of_music(hit['url']) if hit['way'] == 'music' else funfetch.read(hit['url'])
    if ext not in ('.oga', '.opus') and not funfetch.is_media(data, ext):
        raise OSError('no picture, video or sound file')
    f = d / f'{stem}{ext}'
    f.write_bytes(data)
    return f


def _piece_of_music(url):
    """One piece from the open archive: a few seconds apart, and when it says "too many" it is not asked again until the long rest is over."""
    from . import assets
    time.sleep(MUSIC_GAP_S)
    try:
        return assets.wiki_get(url, waits=())
    except urllib.error.HTTPError as e:
        if e.code in (429, 503):
            raise fs.Refused('music') from e
        raise


def looked(f):
    p = fun._probe(f)
    return {'s': p['dur'], 'w': p['w'], 'h': p['h'], 'sound': p['sound'], 'card': bool(p['w']) and only_a_card(f, p['dur'])}


def only_a_card(f, dur):
    """A sound put on the internet as a video: all the time the same white or grey card with a sign on it, no scene."""
    import numpy as np
    pics = [q[0] for k in (0.3, 0.5, 0.7) if len(q := fun._pictures(f, dur * k, 0.1, 96, 54, fps=10))]
    if len(pics) < 3:
        return False
    for p in pics:
        px = p.reshape(-1, 3).astype(int)
        most = np.median(px, axis=0)
        if most.max() - most.min() > 25 or most.max() < 60 or (np.abs(px - most).max(axis=1) < 12).mean() < 0.65:
            return False
    return True


# ---------------------------------------------------------------- the doing: listening

def _model():
    """The speech model that hears the clips: one that is on this computer already, never a download only for this. -> (its folder, on the card?)
    The quick one (somebody who edited a stream has it), else the one his own words were just written down with."""
    from . import quickwords
    from .common import CACHE
    from .transcribe import HINGLISH_MODEL
    big, turbo = _here(HINGLISH_MODEL), _here('large-v3-turbo')
    if (CACHE / 'models' / quickwords.QUICK_MODEL.split('/')[1] / 'model.bin').exists() or not (big or turbo):
        return quickwords.model_at(), _card()
    if big and _card(BIG_CARD_MB):
        return big, True
    return (turbo, not big and _card()) if turbo else (big, False)


def _here(name):
    """The folder of a speech model that is on this computer already, or None."""
    import huggingface_hub

    from .models import ALLOW, repo_id
    try:
        return huggingface_hub.snapshot_download(repo_id(name), allow_patterns=ALLOW, local_files_only=True)
    except Exception:
        return None


def _card(need=CARD_MB):
    """Is there room on the card for the speech model? The edit's own steps go first: it is waited for a while, then the processor hears."""
    from . import card, chips
    if os.environ.get('EDITKARO_CARD') == 'off' or chips.make() != 'nvidia':
        return False
    end = time.monotonic() + CARD_WAIT_S
    while True:
        now = card.state()
        if now and card.free(now) and card.room(need, now):
            return True
        if not now or time.monotonic() > end:
            return False
        time.sleep(15)


def hear(pairs):
    """The words said in each file, each heard on its own (heard together, 66 of 220 known clips came out empty). A line that isn't heard as
    Hindi is heard as English too. pairs: [(thing, file)] -> [[words, words]]"""
    if not pairs:
        return []
    import numpy as np
    from faster_whisper import WhisperModel

    from . import gpu
    from .transcribe import HINGLISH_PROMPT
    folder, on = _model()
    if on:
        gpu.enable_nvidia_libs()
    m = WhisperModel(folder, device='cuda' if on else 'cpu', compute_type='int8_float16' if on else 'int8', cpu_threads=4)
    out = []
    for thing, f in pairs:
        x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-t', '40', '-i', str(f), '-vn', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout, dtype=np.float32)
        got = []
        for lang, hot in (('hi', HINGLISH_PROMPT), ('en', None)) if len(x) > 1600 else ():
            if got and (not thing.get('words') or fs.heard_in(thing['words'], got[0])[0] >= fs.SURE):
                break
            segs, _ = m.transcribe(x, language=lang, beam_size=5, temperature=0.0, word_timestamps=True, condition_on_previous_text=False, **({'hotwords': hot} if hot else {}))
            got.append([{'w': w.word, 's': round(float(w.start), 2), 'e': round(float(w.end), 2)} for s in segs if s.no_speech_prob < 0.8 for w in s.words or []])
        out.append(got)
    return out


def site_sign(f):
    """A website's or channel's name lies over the clip (read in two of its pictures)."""
    try:
        from . import vision
        dur = fun._probe(f)['dur']
        pics = fun._pictures(f, dur * 0.35, 0.1, 640, 360, fps=10)[:1], fun._pictures(f, dur * 0.7, 0.1, 640, 360, fps=10)[:1]
        return any(SITE_SIGN.search(text) for p in pics if len(p) for text, _ in vision.read_lines(p[0].copy()))
    except Exception:                                        # (no text reader here: nobody looks)
        return False


# ---------------------------------------------------------------- the doing: into the library

def ff(*a):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, a)], capture_output=True)
    if r.returncode:
        raise OSError(r.stderr.decode('utf-8', 'replace').strip()[-160:])


def sound_ends(f):
    """The seconds between the first and the last loud moment of a sound: (from, to)."""
    import numpy as np

    from .polish import SR, _decode
    x = np.abs(_decode(f))
    if not len(x) or x.max() < 0.005:
        return None
    loud = np.nonzero(x > 0.03 * x.max())[0]
    return max(0.0, loud[0] / SR - 0.03), min(len(x) / SR, loud[-1] / SR + 0.12)


def picture_ends(f, start, end):
    """These seconds of a clip without the black at their ends, and without a black card with words ("link in description"): (from, to)."""
    import numpy as np
    pics = fun._pictures(f, start, end - start, 96, 54, fps=10)
    if len(pics) < 5:
        return start, end
    dark = (np.asarray(pics).max(axis=-1) < 40).mean(axis=(1, 2))
    if np.median(dark) > 0.85:                               # (a night scene: it is dark all the time)
        return start, end
    seen = np.nonzero(dark < 0.93)[0]
    a, b = start + float(seen[0]) / 10, start + float(seen[-1] + 1) / 10
    return (a if a > start + 0.15 else start), (b if b < end - 0.15 else end)


def made(kind, f, piece, out):
    """The file as it stays: music small, a sound only its sound, a long clip only its piece. The same steps again bring a removed one back."""
    if kind == 'music':
        ff('-i', f, '-vn', '-ac', 2, '-ar', 44100, '-c:a', 'libmp3lame', '-q:a', 5, out)
    elif kind == 'sound':
        ff(*(['-ss', piece[0], '-to', piece[1]] if piece else []), '-i', f, '-vn', *(['-af', f'afade=t=out:st={max(0, piece[1] - piece[0] - 0.12):.2f}:d=0.12'] if piece else []), '-c:a', 'aac', '-b:a', '160k', out)
    elif piece:
        ff('-ss', piece[0], '-to', piece[1], '-i', f, '-c:v', 'libx264', '-preset', 'fast', '-crf', 20, '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', out)
    else:
        Path(f).replace(out)
    return out


def put(thing, hit, f, cut, facts):
    """One thing onto the shelf, as the ones chosen by hand are written. -> its id"""
    f, kind, today = Path(f), thing['kind'], datetime.date.today().isoformat()
    rows = {r['id']: r for r in funlib.rows()}
    tid = thing['id']
    while tid in rows and rows[tid].get('start') != thing['id']:             # (never over something that is there)
        tid += '-2'
    piece = None
    if kind == 'sound':
        ends = sound_ends(f)
        if not ends:
            raise OSError('it is silent')
        a, b = cut or (0.0, facts['s'])
        a, b = (max(a, ends[0]), min(b, ends[1])) if thing.get('words') or not cut else (ends[0], min(ends[1], ends[0] + b - a))      # (a plain sound begins where it is heard)
        if b - a < 0.35 * float(thing.get('s') or 0.3):       # (only the beginning of it: all that is heard, then)
            a, b = ends
        piece = (round(a, 2), round(b, 2)) if b - a > 0.15 else None
    elif kind == 'meme' and cut:
        a = funfetch.quiet_near(f, cut[0]) if cut[0] > 0.3 and facts.get('sound') else cut[0]
        b = funfetch.quiet_near(f, cut[1]) if cut[1] < facts['s'] - 0.3 and facts.get('sound') else cut[1]
        piece = (round(a, 2), round(b, 2))
    if kind == 'meme':
        a, b = picture_ends(f, *(piece or (0.0, float(facts['s']))))
        if b - a > 0.6 and (a, b) != (piece or (0.0, facts['s'])):
            piece = (round(a, 2), round(b, 2))
    new = f.with_name(f'{f.stem}-made' + {'music': '.mp3', 'sound': '.m4a'}.get(kind, '.mp4' if piece else f.suffix.lower()))
    made(kind, f, piece, new)
    f.unlink(missing_ok=True)
    try:
        m = fun.measure(new)
        base = {'id': tid, 'name': thing['name'], 'feeling': thing['feeling'], 'what': thing['what'], 'source': hit.get('page') or hit['url'], 'fetch': {'url': hit['url'], 'way': hit.get('way') or 'youtube', 'piece': piece},
                'start': thing['id'], 'added': today, 'checked': True}
        if kind == 'music':
            from .funscene import music_start
            start = music_start(new, thing['feeling'])
            row = {**{k: m[k] for k in ('max_m', 'norm_db', 'sound') if k in m}, **base, 'kind': 'music', 'in': start, 's': round(float(m['s']) - start, 2), 'credit': hit.get('credit') or '', 'licence': hit.get('licence') or '', 'tags': []}
        else:
            if not m.get('sound') and (kind == 'sound' or thing.get('words')):
                raise OSError('no sound in it')
            words = thing.get('words') or ''
            tags = [*(thing.get('tags') or []), *(['sign'] if thing.get('marked') else [])]
            known = funfetch.known({'views': hit.get('views')}) or funlib.KNOWN
            row = {**m, **base, 'words': words, 'moments': thing.get('moments') or [], 'talks': bool(words) and kind == 'meme' and bool(m.get('sound')), 'tags': tags, 'popular': max(known, 60) if thing.get('now') else known,
                   **({'seen': today} if thing.get('now') else {}), **{k: thing[k] for k in ('kinds', 'about', 'says', 'his', 'shows', 'weak') if thing.get(k)}}      # (EK-054: its shelves, and what its picture shows)
            if strict := funfetch.is_strict(' '.join([hit.get('title') or '', thing['name'], thing['what']])):
                row['strict'] = strict
        to = funlib.folder_for('sound' if kind == 'sound' else row['kind'], thing['feeling']) / f'{tid}{new.suffix}'
        new.replace(to)
        fun.save({**row, 'path': str(to)})
    finally:
        new.unlink(missing_ok=True)
    return tid


def tools(doc, say=print):
    return fs.Tools(search, fetch, looked, hear, put, more=more, sign=site_sign, say=say, keep=_keeper(doc))


# ---------------------------------------------------------------- the filling

def fill(say=print):
    """The first set: everything that isn't there yet, what was removed first. -> the line for him"""
    t0, s = time.time(), state()
    if s.get('removed'):
        note(pid=os.getpid(), beat=time.time(), starting=None)      # (first of all: a second gaming video never starts it twice)
        n, later = back(say)
        for wait in LONG_RESTS:
            if not later:
                break
            _pause(wait, say)
            more, later = back(say)
            n += more
        if later:                                            # (their addresses are good: never looked for by name again, only later)
            line = f'{n} of the memes, sounds and pieces of music you removed are back, {later} not yet: they come with the next gaming video, or now: python run.py fun --fill'
            note(line=line, told=False, pid=None, mb=round(mb(), 1))
            return line
    note(begun=s.get('begun') or datetime.date.today().isoformat(), pid=os.getpid(), beat=time.time(), starting=None, removed=None)
    pauses = list(LONG_RESTS)
    while True:
        doc, every = state(), things()
        doc.setdefault('things', {})
        if not fs.wanted(every, doc):
            break
        before = len(every)
        fs.run(every, doc, tools(doc, say), stop=lambda: mb() > MOST_MB)
        look(every, doc, say)
        if pauses and set(doc.get('closed') or ()) & {'youtube', 'search', 'music'} and fs.wanted(things(), doc):
            _pause(pauses.pop(0), say)
            continue
        if len(things()) == before:                          # (what the helper found meanwhile is taken along)
            break
    s, today = state(), datetime.date.today().isoformat()
    n = fs.count(s)
    offline = not n['there'] and not n['look']
    line = said(s) if not offline else 'nothing could be fetched (no internet?): it is tried again with the next gaming video'
    note(done=None if offline else today, last=today, line=line, told=False, pid=None, minutes=round((time.time() - t0) / 60, 1), mb=round(mb(), 1))
    return line


def already():
    """The things of the list that a library filled by hand has already are not looked for: marked, once. -> how many"""
    have = {(r['kind'] == 'sound', ''.join(fs.keys(w))) for r in funlib.rows() if r['kind'] != 'music' for w in (r['name'], r.get('words')) if w}
    music = {fs.key(r['name']) for r in funlib.rows() if r['kind'] == 'music'}
    got = {t['id']: {'is': 'no', 'why': 'you have it already'} for t in fs.load(LIST) if t['id'] in {r['id'] for r in funlib.rows()} or (fs.key(t['name']) in music if t['kind'] == 'music'
           else any(s == (t['kind'] == 'sound') and fs.alike(h, ''.join(fs.keys(w))) > 0.86 for s, h in have for w in (t['name'], t.get('words')) if w))}
    note(begun=datetime.date.today().isoformat(), things={**(state().get('things') or {}), **got})
    return len(got)


def said(s=None):
    """'132 of the first 150 memes, sounds and pieces of music are there, 14 popular ones of now'"""
    s = state() if s is None else s
    from . import funcare, funshelves
    first, book = {t['id'] for t in fs.load(LIST)}, s.get('things') or {}
    lines = {t['id'] for t in funshelves.lines() + funcare.things()} - first          # (the film lines of the shelves are told by themselves)
    here, naughty = [k for k, v in book.items() if v.get('is') == 'there' and k not in lines], {t['id'] for t in fs.load(CHEEKY)}
    now, waits = sum(k not in first and k not in naughty for k in here), sum(v.get('is') == 'look' for v in book.values())
    return (f'{sum(k in first for k in here)} of the first {len(first)} memes, sounds and pieces of music are in the library' + (f', and {now} that are popular now' if now else '') + (f', and {n} cheeky ones' if (n := sum(k in naughty for k in here)) else '')
            + f' ({mb():.0f} MB)' + (f'; {waits} wait for one look: python run.py fun --fill --status' if waits else ''))


def _pause(seconds, say=print):
    """A long rest, and everybody can see that this process still lives."""
    say(f'one of the sites refuses for now: {seconds / 60:.0f} minutes of rest, then the others')
    end = time.time() + seconds
    while (left := end - time.time()) > 0:
        note(beat=time.time())
        time.sleep(min(60, left))


def back(say=print):
    """What was removed comes back from the same addresses, made the same way. -> (how many, how many must wait: their site refuses, or there is no internet)"""
    urls = {x.get('taken'): x['url'] for x in funfetch.state().values() if x.get('taken') and x.get('url')}
    todo = [r for r in funlib.rows() if not r.get('gone') and Path(r['path']).is_relative_to(fun.home()) and not Path(r['path']).exists()]
    todo.sort(key=lambda r: r['kind'] == 'music')            # (big files from one patient archive: last, nothing waits behind them)
    n, closed, lost, later = 0, set(), [], []
    for k, r in enumerate(todo, 1):
        got = r.get('fetch') or {}
        url = got.get('url') or urls.get(r['id']) or r.get('source') or ''
        way = got.get('way') or ('youtube' if 'youtu' in urllib.parse.urlparse(url).netloc else 'file')
        kind = 'music' if r['kind'] == 'music' else 'sound' if r['kind'] == 'sound' else 'meme'
        to = Path(r['path'])
        if way in closed or not url.startswith('http'):
            (later if way in closed else lost).append(r['id'])
            continue
        try:
            f = fetch({'id': f"back-{r['id']}"[:60], 'kind': kind if got else 'meme'}, {'url': url, 'way': way})
            to.parent.mkdir(parents=True, exist_ok=True)
            if got:
                made(kind, f, got.get('piece'), to)
            else:
                f.replace(to)                                # (one of the ones chosen by hand: the file as it was)
            Path(f).unlink(missing_ok=True)
            n += 1
        except fs.Refused:
            closed.add(way)
            later.append(r['id'])
        except Exception:
            lost.append(r['id'])
        if way not in ('youtube', 'music'):
            time.sleep(1.0)
        if k % 20 == 0:
            say(f'{n} of {len(todo)} are back')
            note(beat=time.time())
    if not n and len(lost) > 2:                              # (nothing of many came: no internet)
        later, lost = later + lost, []
    with _lock():                                            # (what is gone for good is looked for by its name again)
        doc = state()
        for r in funlib.rows():
            if r['id'] in lost and r.get('start') in (doc.get('things') or {}):
                doc['things'][r['start']] = {'is': 'missing', 'tries': 0}
        save_json(file_(), doc)
    if todo:
        say(f'-> {n} of {len(todo)} are back')
    return n, len(later)


# ---------------------------------------------------------------- the one look

ASK = """{n} short clips, one after the other. Before each one a dark card shows its NUMBER. For each number an editor wrote down what he looks for. Watch and LISTEN:
is the clip that thing? For every number one item: "n"; "right": true when it is exactly that meme or sound (the same scene, the same words), false when it is another scene, a remake,
a compilation, somebody who talks about it, or you can hardly see or hear it; "start", "end": the seconds inside the clip (0 = its first picture after the card) of the piece to play: the whole
joke and nothing else, no intro, no channel's sign, at most 6 seconds; "sign": true when a website's or channel's name lies over it;
"child": true when a real child or somebody who looks younger than 18 is seen in it{more}
What he looks for:
"""
SEEN = """;
"shows": what the PICTURE shows while the words are said, in at most ten plain words (who and what, no names);
"poor": true when that picture doesn't carry the joke: whoever speaks is not to be seen (only an ear, a back, a wall, a hand, a logo), it is black, frozen, or too dark or blurred to see a face. A text
card that IS the joke, or an animal or a thing that is the joke, is not poor;
"card": the second from which only an end card, a black picture, an advertisement or a website's sign fills the picture and nothing of the line is said any more; -1 when there is no such end."""


def waits(doc=None):
    """What waits for one look: [(id, what is written down)]."""
    return sorted((k, v) for k, v in ((state() if doc is None else doc).get('things') or {}).items() if v.get('is') == 'look' and Path(v.get('file') or '').exists())


def asked(files, lines, say=print, turn=0, spans=None):
    """One look of Gemini at up to funfetch.AT_ONCE clips: lines[k] = what an editor looks for in files[k] (spans: only these seconds of them). -> {number from 1: its answer}, or None (no key, no time left, no answer)"""
    from . import assets, funshelves, gemini
    from .funlearn import refused, ways
    keys, video = assets.keys_now('gemini'), funfetch.home() / 'reels' / f'first-{os.getpid()}-{turn}.mp4'
    if not keys or not ways(keys, 1):
        return None
    care = funshelves.cared()                                # EK-054: what the picture shows, and where an end card begins
    t, b, num = {'type': 'integer'}, {'type': 'boolean'}, {'type': 'number'}
    fields = {'n': t, 'right': b, 'start': num, 'end': num, 'sign': b, 'child': b, **({'shows': {'type': 'string'}, 'poor': b, 'card': num} if care else {})}
    schema = {'type': 'object', 'required': ['items'], 'properties': {'items': {'type': 'array', 'items': {'type': 'object', 'required': list(fields), 'properties': fields}}}}
    text = ASK.format(n=len(files), more=SEEN if care else '.') + '\n'.join(f'{n}: {x}' for n, x in enumerate(lines, 1))
    try:
        funfetch.reel([Path(f) for f in files], video, spans=spans)
    except Exception as e:
        say(f'! {str(e)[:120]}')
        return None
    try:
        for key, m in ways(keys, 6, turn):
            gemini._LIMIT.end = time.monotonic() + funfetch.WAIT_S
            try:
                got = gemini.ask(gemini.upload(video, k=key), text, schema, k=key, m=m, fps=2)
            except Exception as e:
                refused(keys, key, m, e)
                continue
            finally:
                gemini._LIMIT.end = None
            return {int(x['n']): x for x in got.get('items') or [] if isinstance(x, dict) and str(x.get('n')).isdigit()}
    finally:
        video.unlink(missing_ok=True)
    return None


def seen_of(x):
    """What a look says about the picture, for the clip's row: {'shows': ..., 'weak': the same when the picture is poor}."""
    shows = ' '.join(str(x.get('shows') or '').split())[:120]
    return {**({'shows': shows} if shows else {}), **({'weak': shows or 'the picture shows little'} if x.get('poor') else {})}


def card_from(f, guess, end, start=0.0):
    """The second from which a clip really shows nothing but a dead picture (black, or a card that stands still and is another picture than the scene), up to its end; None when
    it doesn't: Gemini named an end card in 3 of 80 clips where somebody was still talking. guess: its second, mostly a whole one."""
    import numpy as np
    a = max(start, guess - 1.0)
    pics = np.asarray(fun._pictures(f, a, end - a, 96, 54, fps=10)).astype(int)
    if len(pics) < 6:
        return None
    dark = (pics.max(axis=-1) < 40).mean(axis=(1, 2)) > 0.85
    still = np.r_[False, np.abs(np.diff(pics, axis=0)).mean(axis=(1, 2, 3)) < 1.0]
    other = np.abs(pics - pics[0]).mean(axis=(1, 2, 3)) > 25
    dead, k = (dark & ~dark[0]) | (still & other), len(pics)
    while k and dead[max(0, k - 3):k].any():                 # (a card that fades in moves a little)
        k -= 1
    return round(a + k / 10, 2) if len(pics) - k >= 4 and dead[k:].mean() > 0.6 else None


def span_of(x, dur, f=None):
    """The seconds to play, by one answer: (from, to), or None = all of it. An end card is never part of it (EK-054; f: the file, where code looks whether there is one)."""
    a, e, card = float(x.get('start') or 0), float(x.get('end') or 0), float(x.get('card') if x.get('card') is not None else -1)
    if not (0 <= a < e <= dur + 0.6 and e - a > 0.5):
        a, e = 0.0, dur
    if f is not None and card > 0:
        card = card_from(f, card, dur, a) or -1
    if a + 0.6 < card < e - 0.1:
        e = card
    return (round(a, 2), round(min(e, dur, a + 7), 2)) if a > 0.25 or e < dur - 0.25 else None


def look(every, doc, say=print):
    """The unclear ones: Gemini looks when the user has a free key and time left, else they wait on a sheet for Claude. -> how many wait"""
    by = {t['id']: t for t in every}
    todo = [(k, v) for k, v in waits(doc) if k in by]
    for i in range(0, len(todo), funfetch.AT_ONCE):
        some = todo[i:i + funfetch.AT_ONCE]
        said_ = asked([v['file'] for _, v in some], [f"{by[k]['name']}: {by[k]['what']}" + (f". Words: {by[k]['words']}" if by[k].get('words') else '') for k, _ in some], say, i // funfetch.AT_ONCE)
        if said_ is None:
            break
        right, wrong = {}, []
        for n, (k, v) in enumerate(some, 1):
            x = said_.get(n)
            if not x:
                continue
            if not x['right'] or x.get('child') and by[k].get('seen_first'):
                wrong.append(k)
                continue
            by[k].update(marked=bool(x.get('sign')), **seen_of(x))
            right[k] = span_of(x, float(v['facts']['s']), v['file'])
        fs.answer(every, doc, right, wrong, tools(doc, say))
        say(f'looked at {len(said_)}: {len(right)} right, {len(wrong)} something else' + (f", {poor} of them with a poor picture (a better copy is looked for)" if (poor := sum(bool(by[k].get('weak')) for k in right)) else ''))
    if wrong_ := fs.wanted(every, doc):                      # (a second result for what was something else)
        if any(v.get('why', '').startswith('looked at') for t in wrong_ if (v := doc['things'].get(t['id'], {}))):
            fs.run([t for t in wrong_ if doc['things'][t['id']].get('why', '').startswith('looked at')], doc, tools(doc, say), stop=lambda: mb() > MOST_MB)
    return len(sheet(doc))


def sheet(doc=None):
    """The sheet for Claude's one look: four pictures of each clip, what it should be, what was heard. -> [id]"""
    todo, d, by = waits(doc), funfetch.home(), {t['id']: t for t in known()}
    todo = [(k, v) for k, v in todo if k in by]
    for old in [*d.glob('first-look*.jpg'), d / 'first-look.json']:
        old.unlink(missing_ok=True)
    if not todo:
        return []
    clips_ = [(n, f"{by[k]['name']} | {v.get('title') or ''}", Path(v['file'])) for n, (k, v) in enumerate(todo, 1) if by[k]['kind'] == 'meme']
    for i in range(0, len(clips_), 24):
        funfetch.sheet(clips_[i:i + 24], d / f'first-look-{i // 24 + 1}.jpg')
    save_json(d / 'first-look.json', [k for k, _ in todo])
    return [k for k, _ in todo]


def status():
    """The lines of `fun --fill --status`."""
    from . import funshelves
    care = funshelves.cared()
    s, by = state(), {t['id']: t for t in known()}
    if not s:
        return ['nothing collected yet' + (': your library was filled another way, and stays as it is' if funlib.rows() else '; it comes with your first gaming video, or now: python run.py fun --fill')]
    if s.get('removed') and running(s):
        here = [r for r in funlib.rows() if not r.get('gone') and Path(r['path']).is_relative_to(fun.home())]
        return [f"what was removed is coming back right now: {sum(Path(r['path']).exists() for r in here)} of {len(here)} are there"]
    if s.get('removed'):
        return ['the gaming library was removed: it comes back with the next gaming video, or now: python run.py fun --fill']
    L = ['-> ' + said(s) + (' (still collecting)' if running(s) else '')]
    todo = [k for k in load_json(funfetch.home() / 'first-look.json', []) or [] if (s.get('things') or {}).get(k, {}).get('is') == 'look'] or ([] if running(s) else sheet(s))
    if todo:
        order = load_json(funfetch.home() / 'first-look.json', []) or todo
        pics = ', '.join(p.name for p in sorted(funfetch.home().glob('first-look-*.jpg')))
        L.append(f'ONE LOOK: is each of these what its name says? Pictures: {funfetch.home() / pics if "," not in pics else pics + " in " + str(funfetch.home())}' if pics else 'ONE LOOK: is each of these what its name says?')
        for n, k in enumerate(order, 1):
            v = s['things'].get(k, {})
            if v.get('is') == 'look':
                L.append(f"   {n}. {by[k]['kind']}: {by[k]['name']} ({by[k]['what']})" + (f"; words: {by[k]['words']}" if by[k].get('words') else '') + f". Found: \"{v.get('title')}\", {v['facts']['s']:.1f} s; {v.get('why')}")
        L.append('answer: python run.py fun --fill --right 1,4,7 --wrong 2,3   ("4=0.5-3.2" plays only these seconds: without an end card or a site\'s sign at its end)'
                 + ('; --weak 5 = the right line, but its picture shows only an ear, a back or a wall: it is used last, and a better copy is looked for' if care else ''))
    lost = [by[k]['name'] for k, v in (s.get('things') or {}).items() if v.get('is') == 'missing' and k in by]
    if lost:
        L.append(f'not found: {", ".join(lost[:30])}' + (f' and {len(lost) - 30} more' if len(lost) > 30 else '') + ' (looked for again in the weekly look)')
    return L


def answers(right, wrong, say=print, weak=None):
    """`--right 1,4=0.5-3.2 --wrong 2 --weak 5` (weak: right, but its picture is poor; also one that is in the library already, by its id); `--wrong <its name in library --memes>`: one that is in the library already is something else (it is never
    offered again, and another one is looked for). -> how many came in"""
    order, doc = load_json(funfetch.home() / 'first-look.json', []) or [], state()
    book = doc.get('things') or {}

    def ids(text):
        out = {}
        for part in [p.strip() for p in str(text or '').split(',') if p.strip()]:
            n, _, span = part.partition('=')
            if n.isdigit() and 1 <= int(n) <= len(order):
                a, _, b = span.partition('-')
                out[order[int(n) - 1]] = (fun.secs(a), fun.secs(b)) if a and b else None
            elif part in book:
                out[part] = None
        return out
    no, poor, every, good = list(ids(wrong)), ids(weak), known(), ids(right)
    for t in every:
        if t['id'] in poor:
            t['weak'] = 'the picture shows little'
    good.update({i: cut for i, cut in poor.items() if book.get(i, {}).get('is') == 'look'})
    rows = {r['id']: r for r in funlib.rows()}
    for i in [p.strip() for p in str(weak or '').split(',') if p.strip() in rows]:
        funlib.put({**rows[i], 'weak': rows[i].get('shows') or 'the picture shows little'})
        say(f'-> {i}: offered last, and a better copy is looked for')
    off = [book[t].get('row') or t for t in no if book.get(t, {}).get('is') == 'there']
    n = fs.answer(every, doc, good, no, tools(doc, say))
    if off:
        funlib.mark(off, state='gone')
        say(f'-> {", ".join(off)}: never offered again; another one is looked for in the weekly look (now: python run.py fun --fill)')
    note(line=said(), told=False, mb=round(mb(), 1))
    from . import funcare
    funcare.link(say)                                        # (EK-054: a clearer copy that waited for this look)
    return n


# ---------------------------------------------------------------- what is popular now

def scout(pdir=None, say=print):
    """The helper that looks up what is popular now is asked for (EK-045: the same one brings the list of what people laugh about now, funnow.py)."""
    from . import funnow
    for line in funnow.ask(pdir, shelf_only=True):
        say(line)


def take_clips(rows, say=print):
    """The clips and sounds of the helper's answer (their two places are checked already: funnow.checked) into the list of things to look for. -> how many"""
    from .funlearn import MOMENTS
    if not rows:
        return 0
    old = load_json(fun.home() / 'popular.json', {}) or {}
    have = [w for r in funlib.rows() for w in (r['name'], r.get('words')) if w] + [w for t in things() for w in (t['name'], t.get('words')) if w]
    good, bad = fs.popular(rows, datetime.date.today(), have, fun.FEELINGS, [m for m in MOMENTS if m != 'other'], need=0)
    ids = {t['id'] for t in old.get('things') or []}
    good = [t for t in good if t['id'] not in ids]
    fun.home().mkdir(parents=True, exist_ok=True)
    save_json(fun.home() / 'popular.json', {'day': datetime.date.today().isoformat(), 'things': (old.get('things') or []) + good, 'left': bad})
    if other := [f'{n} ({w})' for n, w in bad if w != 'you have it already']:
        say(f'not to be fetched: {"; ".join(other[:8])}')
    return len(good)


def fill_popular(say=print):
    """Only what is popular now, for a library that was not begun by the first set (fun_starter.json is never fetched for it by itself). -> the line"""
    return _some((load_json(fun.home() / 'popular.json', {}) or {}).get('things') or [], 'clips and sounds people use now', 'none of the clips people use now was found this time', say)


def fill_cheeky(say=print):
    """EK-053: the cheeky set. -> the line"""
    note(cheeky=datetime.date.today().isoformat())
    return _some(cheeky(), 'cheeky clips, songs and sounds', 'no new cheeky clip was found this time', say)


def _some(every, what, nothing, say, make=None, most_mb=MOST_MB, stop=lambda: False, told=False):
    """The things of one list, looked for now; stop(): somebody edits, the rest another time; told: the weekly care says it in a line of its own. -> the line for him"""
    note(pid=os.getpid(), beat=time.time(), starting=None)
    doc = state()
    doc.setdefault('things', {})
    before = {r['id'] for r in funlib.rows()}
    if fs.wanted(every, doc):
        fs.run(every, doc, (make or tools)(doc, say), stop=lambda: mb() > most_mb or stop())
        look(every, doc, say)
    new, waiting = [r for r in funlib.rows() if r['id'] not in before], len(waits())
    line = (f'{len(new)} {what} are in the library' if new else nothing) + (f'; {waiting} wait for one look: python run.py fun --fill --status' if waiting else '')
    note(pid=None, mb=round(mb(), 1), **({} if told else {'line': line, 'told': False}))
    return line


def weekly(say=print):
    """The weekly look of somebody without a list of places of his own: what was not found before once more. -> the line"""
    from . import funfresh
    before, s = {r['id'] for r in funlib.rows()}, state()
    from . import funnow
    if (funnow.home() / 'found.json').exists():
        funnow.take(say)
    note(pid=os.getpid(), beat=time.time(), starting=None)
    doc, every = state(), things()
    if fs.wanted(every, doc) and mb() < 2 * MOST_MB:
        fs.run(every, doc, tools(doc, say), stop=lambda: mb() > 2 * MOST_MB)
        look(every, doc, say)
    out, _ = funfresh.fade()
    new = [r for r in funlib.rows() if r['id'] not in before]
    line = (f'{len(new)} new memes and sounds in the library' if new else 'no new memes or sounds this week') + (f'; {out} went out of fashion (offered last)' if out else '')
    note(last=datetime.date.today().isoformat(), line=line, told=False, pid=None, mb=round(mb(), 1), **({'got': datetime.date.today().isoformat()} if new else {}))
    return line


def tell():
    """The line of what came, once."""
    s = state()
    if not s.get('line') or s.get('told', True) or running(s):
        return None
    note(told=True)
    return s['line']


# ---------------------------------------------------------------- away again

def in_work():
    """{file: the edit} of the edits that still use a thing: begun, and not cleaned up."""
    out = {}
    for f in OUTPUT.glob('*/polish.json'):
        p = load_json(f.parent / 'project.json', {}) or {}
        if p.get('cleaned') or (p.get('resolve') or {}).get('finished'):
            continue
        if time.time() - f.stat().st_mtime > 45 * 86400:     # (nobody worked on it for weeks: it comes back when it is opened again)
            continue
        for x in (load_json(f, {}) or {}).get('fun') or []:
            for one in [x, *(x.get('versions') or [])] if isinstance(x, dict) else ():      # (EK-045: an idea can have its own sound)
                if isinstance(one, dict) and one.get('item'):
                    out.setdefault(one['item'], f.parent.name)
    return out


def removable():
    """[(id or None, file)] of the gaming part: what EditKaro fetched itself into its own folder. Never the user's own folder, never a file of his that
    he put on the shelf, wherever it lies. And {edit: how many of its things stay}."""
    home, own = fun.home().resolve(), settings().get('fun_folder')
    own = Path(own).expanduser().resolve() if own else None
    work, out, stay, seen = in_work(), [], {}, set()

    def fetched(p):
        p = Path(p).resolve()
        return p.is_relative_to(home) and p != home and not (own and p.is_relative_to(own)) and p.suffix.lower() in fun.MEDIA + fun.SOUNDS and p.is_file()
    keep = {str(Path(r['path']).resolve()) for r in funlib.rows() if r.get('source') in (None, 'a file of yours')}
    for r in funlib.rows():
        p = str(Path(r['path']).resolve())
        if p in keep or not fetched(p):
            continue
        if r['id'] in work:
            stay[work[r['id']]] = stay.get(work[r['id']], 0) + 1
            keep.add(p)
        elif p not in seen:
            seen.add(p)
            out.append((r['id'], Path(p)))
    for d in (home / 'files', home / 'new'):                 # (fetched and never used: tried ones, reels, sheets)
        for p in d.rglob('*') if d.is_dir() else []:
            if str(p.resolve()) not in keep | seen and fetched(p):
                out.append((None, p.resolve()))
    return out, stay


def remove(yes=False, say=print):
    """`library --memes --remove`: the size, and after his yes the files. The list of what they were stays. -> bytes freed"""
    if running():
        say('the first set is being collected right now: try it again in a few minutes')
        return 0
    got, stay = removable()
    size = sum(p.stat().st_size for _, p in got)
    if not got:
        say('nothing to remove: no fetched memes, sounds or music here')
        return 0
    say(f'THE GAMING LIBRARY: {sum(1 for i, _ in got if i)} memes, sounds and pieces of music, {fmt_size(size)} on this computer.')
    for name, n in stay.items():
        say(f'   {n} of them stay: the edit "{name}" still uses them')
    if not yes:
        say('Removed are only the files EditKaro fetched itself. Your own folder of memes stays, and so does what was learned (what each thing is, and in which video it was). '
            'The next gaming video brings them back.')
        say('remove them: python run.py library --memes --remove --yes   (only after his yes)')
        return 0
    freed = 0
    for _, p in got:
        try:
            n = p.stat().st_size
            p.unlink()
            freed += n
        except OSError:
            pass
    note(removed=datetime.date.today().isoformat(), begun=state().get('begun') or datetime.date.today().isoformat(), line=None)
    say(f'-> {fmt_size(freed)} free. The next gaming video brings them back (or: python run.py fun --fill)')
    return freed


def input_lines():
    """For the editor's input (fun.py): what is still coming, and what waits for one look."""
    s = state()
    if s.get('removed') and running(s):
        return [f'(THE SHELF: {status()[0]}. Use what is there.)']
    if not s or s.get('removed'):
        return []
    n = len(waits(s))
    return ([f'(THE SHELF is being filled right now: {fs.count(s)["there"]} things are there, more come. Use what is there.)'] if running(s) else []) + (
        [f'({n} things of the first set wait for one look before they are offered: python run.py fun --fill --status)'] if n else [])


def command(a):
    """`run.py fun --fill ...` and `--popular`."""
    def say(x):
        print('   ' + x if not x.startswith(('->', 'WHAT', '   ')) else x, flush=True)
    if a.popular and a.fill:                                 # (the process beside the edit)
        print('-> ' + (fill_popular(say) if not running() else 'it is being collected right now'))
        return
    if getattr(a, 'cheeky', False):
        print('-> ' + (fill_cheeky(say) if not running() else 'something is being collected right now: python run.py fun --fill --status'))
        return
    if a.popular:
        from . import funnow
        if funnow.take(say)[1] and allowed() and settings().get('fun_fresh', True) is not False and not running():
            start_process(*(() if state().get('begun') else ('--popular',)))
            print('   (the clips and sounds among them are looked for beside this, a few minutes)')
        return
    weak = getattr(a, 'weak', None)
    if a.right or a.wrong or weak:
        print(f'-> {answers(a.right, a.wrong, say, weak)} of them are in the library now')
        return
    if a.status:
        print('\n'.join(status()))
        return
    if running():
        print('it is being collected right now: python run.py fun --fill --status')
        return
    if not state().get('begun') and funlib.rows():
        if not a.again:
            print(f'your library has {len(funlib.rows())} things already and stays as it is. The first set beside them, without the ones you have: python run.py fun --fill --again')
            return
        already()
    print('-> ' + fill(say))
