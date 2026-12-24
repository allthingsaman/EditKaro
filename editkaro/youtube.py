"""One way to run yt-dlp for every YouTube download (1.0.0), with YouTube's sign-in check handled. (The sign-in
check, the cookies file and the tips came from ClipKaro's clipper/fetch.py, version 3; same owner, MIT.)

EK-017, steady and honest. YouTube counts the videos one computer opens and refuses for a while when it is too much:
"Too Many Requests", "This content isn't available, try again later", or "Sign in to confirm you're not a bot". So:

  the pace    one YouTube video is opened every `download_pace_s` seconds (6), by all workers together; 0 = no pace.
  the rest    refused: no YouTube video is opened for 60 s (then 2, then 5 minutes). Nothing waits for that: whoever asks
              for a video meanwhile gets "refused" at once and goes on with other places and other sites. The refused
              videos stand in a line (`line()`), and the search tries them again at its end, or when a new login comes.
              A step that has nothing else to do (the pieces of --place) waits the rest out: `with patiently():`.
  the login   your YouTube login, saved as a cookies file, is sent only for a video that asks for it. yt-dlp gets a copy
              (it writes the file back: a good export of 10 login entries was left with 2). The file is looked at by the
              names of its entries, never their values. A login YouTube no longer takes is dropped for the rest of the
              run, with one warning that says how to make a new one; a new file is found by itself, while the work runs.

Where the login file is looked for: settings "cookies_file", else a *cookies*.txt in the EditKaro folder (cookies.txt
first, then the newest), else one in ClipKaro's folder next to EditKaro (one login for both tools). Never committed.
On Windows, Chrome, Edge and Brave lock their logins (since 2024), so an exported file is the way that works everywhere.

    python run.py login                  is there a login file, and is a login still in it? (and how to make a new one)
    python run.py login "<the file>"     check a new export and put it in its place
"""
import argparse
import atexit
import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from .common import ROOT, settings

SIGN_IN = ('not a bot', 'Sign in to confirm')
AGE = ('confirm your age', 'age-restricted', 'inappropriate for some users')   # about the video, not about us
# YouTube's words when it is too much from this computer (or this login): never about the video itself
TOO_MANY = ('http error 429', 'too many requests', 'rate-limited', "content isn't available, try again later",
            'captcha challenge')
LOGIN_ENDED = 'cookies are no longer valid'               # yt-dlp's warning: YouTube took the login back
RESTING = 'EditKaro: YouTube refuses this computer for now; not asked again yet, try again later'
GUIDE = 'docs/user-guide.md, "YouTube asks you to sign in"'
SIBLINGS = ('ClipKaro', 'Claude_Clipper', 'clipkaro')
BASE = ['--no-progress', '--retries', '5']
PACE_S = 6.0                   # yt-dlp's own advice: 5 to 10 seconds between videos (a guest: about 300 videos an hour)
RESTS = (60, 120, 300)         # seconds without any YouTube video after it refused (1st, 2nd, 3rd time and after)
TICK = 2.0                     # how often a wait looks for a new login file
NEW_NAME = 'www.youtube.com_cookies.txt'                  # the name the browser's extension gives the file
COPY_PREFIX = 'editkaro-login-'
VIDEO_LINK = re.compile(r'(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([\w-]{11})')

_lock = threading.RLock()
_login_lock = threading.Lock()                            # one download at a time with the login (one copy of the file)
_seen = threading.local()                                 # per thread: was it refused since watch(), does it wait
_turn = {'next': 0.0}                                     # the pace: when the next video may be opened
_rest = {'until': 0.0, 'n': 0, 'ever': False}
_line, _events = {}, []                                   # {video or search: why} still refused, in order; every refusal
_dead, _copies = {}, {}                                   # login files YouTube no longer takes; the copies of this run
_wants = {'login': False, 'woken': False}                 # a login is needed and there is none; a new one just came
_said = set()                                             # every warning once


def reset():
    """A fresh start (the tests, and a new search in the same process)."""
    with _lock:
        _turn['next'] = 0.0
        _rest.update(until=0.0, n=0, ever=False)
        _wants.update(login=False, woken=False)
        for x in (_line, _events, _dead, _copies, _said):
            x.clear()
    _seen.slow = _seen.patient = False


# ---------------------------------------------------------------- the login file

def _cookies_in(folder):
    found = [p for p in Path(folder).glob('*cookies*.txt') if p.is_file()]
    return sorted(found, key=lambda p: (p.name.lower() != 'cookies.txt', -p.stat().st_mtime))


def cookies_files(cfg=None, root=None):
    """Every login file, the first choice first: settings "cookies_file" (a path, relative to the EditKaro folder or
    full), the *cookies*.txt in the EditKaro folder, the ones in ClipKaro's folder next to it."""
    if root is None and os.environ.get('EDITKARO_KEYS') == 'off':        # (the tests: never the owner's login)
        return []
    root = Path(root or ROOT)
    cfg = settings() if cfg is None else cfg
    out, named = [], cfg.get('cookies_file')
    if named:
        p = _named(named, root)
        if p.is_file():
            out.append(p)
        else:
            _say_once(('missing', str(p)), f'   ! settings "cookies_file": {p} not found; looking for cookies.txt instead')
    for folder in (root, *(root.parent / s for s in SIBLINGS)):
        if folder.is_dir():
            out += [p for p in _cookies_in(folder) if p not in out]
    return out


def _named(named, root):
    p = Path(str(named).strip().strip('"\'')).expanduser()
    return p if p.is_absolute() else Path(root) / p


def find_cookies_file(cfg=None, root=None):
    """The first of cookies_files(), or None."""
    return next(iter(cookies_files(cfg, root)), None)


def entries(path):
    """The names of a login file's entries for YouTube that have not run out (never their values); None: not a cookies
    file yt-dlp can read."""
    try:
        lines = Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return None
    names, rows = set(), 0
    for ln in lines:
        ln = ln.removeprefix('#HttpOnly_')
        f = ln.split('\t')
        if ln.startswith('#') or len(f) != 7:
            continue
        rows += 1
        ends = float(f[4]) if re.fullmatch(r'\d+(\.\d+)?', f[4]) else 0
        if f[0].lstrip('.').lower().endswith('youtube.com') and not 0 < ends < time.time():
            names.add(f[5])
    return names if rows else None


def has_login(path):
    """Is a login still in this file? yt-dlp's own test: LOGIN_INFO and one of the three SAPISID entries. (YouTube takes
    LOGIN_INFO out when it ends a login.)"""
    names = entries(path) or set()
    return 'LOGIN_INFO' in names and bool(names & {'SAPISID', '__Secure-1PAPISID', '__Secure-3PAPISID'})


def _sig(path):
    """This very file: the same path saved again is a new login."""
    st = Path(path).stat()
    return str(path), st.st_mtime_ns, st.st_size


def login():
    """The login file to use now: the first with a login in it that YouTube has not refused in this run, or None."""
    for p in cookies_files():
        try:
            if _sig(p) not in _dead and has_login(p):
                return p
        except OSError:
            continue
    return None


def new_login():
    """A login was needed and there was none: is one there now?"""
    return _wants['login'] and login() is not None


def wake():
    """A new login file: YouTube is asked again at once."""
    with _lock:
        _rest.update(until=0.0, n=0)
        _wants.update(login=False, woken=True)
    print('-> a new YouTube login file is there: going on with it', flush=True)


def woken():
    """True once after wake(): the search tries its line again right away."""
    with _lock:
        was, _wants['woken'] = _wants['woken'], False
    return was


def _copy_of(src):
    """The copy of a login file yt-dlp works with (it writes the file back): one for the run, deleted when it ends."""
    sig = _sig(src)
    if sig not in _copies:
        top = Path(tempfile.gettempdir())
        for old in top.glob(COPY_PREFIX + '*'):           # (copies of a run that was killed)
            with contextlib.suppress(OSError):
                if time.time() - old.stat().st_mtime > 86400:
                    shutil.rmtree(old, ignore_errors=True)
        folder = Path(tempfile.mkdtemp(prefix=COPY_PREFIX))        # (only you can open this folder)
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
        shutil.copyfile(src, folder / 'login.txt')
        _copies[sig] = folder / 'login.txt'
    return _copies[sig]


# ---------------------------------------------------------------- YouTube's words

def asks_sign_in(text):
    return any(s in (text or '') for s in SIGN_IN)


def asks_age(text):
    """An age check: this video plays only with a login. YouTube has nothing against this computer."""
    low = (text or '').lower()
    return any(w in low for w in AGE)


def asks_to_slow_down(text):
    """2.1.0: YouTube refuses because of us, not because of the video: too many requests, or its sign-in check."""
    low = (text or '').lower()
    return any(w in low for w in TOO_MANY) or (asks_sign_in(text) and not asks_age(text))


def key_of(args):
    """What this yt-dlp run asks YouTube for: (the video's id, or the search's words; is it a video), or (None, False)
    for another site."""
    last = str(args[-1]) if args else ''
    m = VIDEO_LINK.search(last)
    if m:
        return m.group(1), True
    if '://' in last and 'youtube.com' not in last and 'youtu.be' not in last:
        return None, False
    if last.startswith('ytsearch'):
        return 'search: ' + last.partition(':')[2], False
    return last, '://' not in last                        # (a channel's page is no video)


# ---------------------------------------------------------------- the pace, the rest, the line

def pace():
    """Seconds between two YouTube videos (settings "download_pace_s"; 0 = none)."""
    if os.environ.get('EDITKARO_PACE') == 'off':          # (the tests)
        return 0.0
    v = settings().get('download_pace_s', PACE_S)
    try:
        return max(0.0, float(PACE_S if v is None else v))
    except (TypeError, ValueError):
        return PACE_S


def _wait_turn():
    """The next video may be opened `pace()` seconds after the last one was, whichever worker asks."""
    p = pace()
    if p <= 0:
        return
    with _lock:
        now = time.monotonic()
        start = max(now, _turn['next'])
        _turn['next'] = start + p
    if start > now:
        time.sleep(start - now)


def rest_left():
    """Seconds until YouTube is asked again (0: now)."""
    return max(0.0, _rest['until'] - time.monotonic())


def resting():
    return rest_left() > 0


def ever_refused():
    """YouTube refused at least once in this run (then downloads go one at a time)."""
    return _rest['ever']


def put_off(key, why='refused'):
    """This video (or "search: ..." words) stands in the line: tried again later, never counted as gone."""
    mine = getattr(_seen, 'beside', None)
    with _lock:
        _line[key] = why
        (_events if mine is None else mine).append(key)


@contextlib.contextmanager
def beside():
    """For a download that runs beside the work, in its own thread (downloads.py): what is refused there is listed here, not
    in since(): it counts for the place that asks for it later (refused_beside), not for the one looked at now."""
    _seen.beside = keys = []
    try:
        yield keys
    finally:
        _seen.beside = None


def refused_beside(keys):
    """The place looked at now asked for these: YouTube refused them while they were fetched beside the work."""
    with _lock:
        _events.extend(k for k in keys if k in _line)


def _refused(key):
    """YouTube refused just now: its videos rest. Workers refused in the same moment count once."""
    with _lock:
        put_off(key)
        _rest['ever'] = True
        if resting():
            return
        n = _rest['n']
        _rest.update(until=time.monotonic() + RESTS[min(n, len(RESTS) - 1)], n=n + 1)


def _answered(key, video):
    """YouTube answered about this video (it came, or it really is gone) or this search: out of the line."""
    with _lock:
        _line.pop(key, None)
        if video and not resting():
            _rest['n'] = 0


def off_line(key):
    with _lock:
        _line.pop(key, None)


def line():
    """{video id or "search: ...": why} YouTube still refuses, in the order they were asked."""
    with _lock:
        return dict(_line)


def mark():
    """A place in the list of refusals, for since()."""
    return len(_events)


def since(m):
    """What YouTube refused since mark(), each once, in order."""
    with _lock:
        return list(dict.fromkeys(_events[m:]))


def watch():
    """From now on, remember whether a yt-dlp run in this thread was refused (downloads.py, per download)."""
    _seen.slow = False


def slowed():
    """A yt-dlp run in this thread since watch() was refused by YouTube (or not tried, while it rests)."""
    return bool(getattr(_seen, 'slow', False))


@contextlib.contextmanager
def patiently(on=True):
    """Inside, a refused video is waited for: the rest, then it is asked again (3 times at most, then it fails)."""
    was = getattr(_seen, 'patient', False)
    _seen.patient = bool(on)
    try:
        yield
    finally:
        _seen.patient = was


def wait_rest(always=False, quiet=False):
    """Wait until YouTube's rest is over, or a new login file is there. -> False when the waits are used up (YouTube
    refused after each of them; always: wait anyway)."""
    if _rest['n'] > len(RESTS) and not always:
        return False
    left = rest_left()
    if left > 1 and not quiet:
        print(f'   YouTube rests for {left:.0f} s more, then it is asked again', flush=True)
    while resting():
        if new_login():
            wake()
            break
        time.sleep(min(TICK, rest_left()) or 0)
    return True


# ---------------------------------------------------------------- the words for you

def _say_once(key, text):
    with _lock:
        if key in _said:
            return
        _said.add(key)
    print(text, flush=True)


def steps(indent='   '):
    """How to make a new login file. (yt-dlp's own advice: a private window that is closed afterwards, because YouTube
    changes the login of an open browser tab every now and then, and the exported one stops working.)"""
    return '\n'.join(indent + s for s in (
        '1. In your browser, the extension "Get cookies.txt LOCALLY" (once), with "Allow in Incognito" switched on in its',
        '   details page.',
        '2. Open a new private (incognito) window, log in to YouTube there, then open https://www.youtube.com/robots.txt',
        '   in that same tab. No other private tab.',
        f'3. Click the extension, press "Export": it saves {NEW_NAME}.',
        '4. Close the private window. Don\'t log out: that ends the login.',
        '5. Paste the path of that file here (Claude puts it in its place: python run.py login "<the path>").'))


def login_warning(path=None):
    """The one warning when YouTube wants a login and there is none that works."""
    if path is None:
        what = 'YouTube asks "confirm you\'re not a bot", and there is no login file yet.'
    elif has_login(path):
        what = (f'YouTube did not accept the login in {Path(path).name} any more ({path}): it ended it, or changed it. '
                'It is not tried again.')
    else:
        what = f'YouTube asks "confirm you\'re not a bot", and there is no login left in {Path(path).name} ({path}).'
    return ('\n!! YOUTUBE NEEDS A NEW LOGIN FILE FROM YOU (about 2 minutes)\n'
            f'   {what}\n{steps()}\n'
            '   Meanwhile the work goes on: other places, other sites, GIFs and the library. The refused videos are tried\n'
            f'   again as soon as the new file is there, and at the end.\n   More: {GUIDE}\n')


BUSY_WARNING = ('\n!! YOUTUBE REFUSES FOR NOW: "too many requests" from this computer. Nothing for you to do.\n'
                '   Its videos rest for a while (1, 2, then 5 minutes) and everything else goes on: other places, other\n'
                '   sites, GIFs, the library. The refused videos are tried again at the end; none is written off.\n')


def tip(stderr, cookies_file=None):
    """What to do, in plain words, when YouTube asked for the sign-in check (None for any other problem)."""
    low = (stderr or '').lower()
    if cookies_file and ('netscape' in low or ('cookies' in low and ('no such file' in low or 'does not exist' in low))):
        return (f'{cookies_file} is not a cookies file yt-dlp can read. Export it again with "Get cookies.txt '
                f'LOCALLY" (it writes the right format).\n  More: {GUIDE}')
    if not asks_sign_in(stderr):
        return None
    if cookies_file:
        return (f'YouTube did not accept the login in {Path(str(cookies_file)).name}: it is probably old (YouTube '
                f'changes it now and then, and logging out ends it). Make a new one (about 2 minutes):\n{steps("  ")}\n'
                f'  More: {GUIDE}')
    why = 'shows this video only with a login (its age check)' if asks_age(stderr) else \
        'asked for a sign-in check ("confirm you\'re not a bot")'
    return (f'YouTube {why}. EditKaro needs your YouTube login, saved as a file (about 2 minutes):\n{steps("  ")}\n'
            f'  Its place is the EditKaro folder ({ROOT}).\n  More: {GUIDE}')


def problem(stderr, cookies_file=None, lines=6):
    """yt-dlp's last lines, and the tip when there is one."""
    msg = '\n'.join((stderr or '').strip().splitlines()[-lines:])
    t = tip(stderr, cookies_file)
    return f'{msg}\n\n{t}' if t else msg


def look_at_login():
    """Before a long search: one line when a login file is there but no login is left in it, else None. (Most videos need
    no login, so the search starts anyway.)"""
    files = cookies_files()
    if not files or login():
        return None
    return (f'   ! no login is left in your YouTube login file {files[0].name} (YouTube ended it). The search starts without '
            'one, as most videos need none. A new one now saves time later: python run.py login says how.')


# ---------------------------------------------------------------- running yt-dlp

def command(cookies_file=None):
    cmd = [sys.executable, '-m', 'yt_dlp', *BASE]
    if shutil.which('node'):
        cmd += ['--js-runtimes', 'node']
    if cookies_file:
        cmd += ['--cookies', str(cookies_file)]
    return cmd


def _run(cmd, timeout):
    return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)


def _with_login(args, timeout, first):
    """The same run with your login, one at a time, with a copy of the file. A login YouTube no longer takes is dropped
    and the next file is tried. -> (the result, the login file used or None, a login that just ended or None)."""
    r, ended = first, None
    while True:
        src = login()
        if src is None:
            return r, None, ended
        with _login_lock:
            sig = _sig(src)
            if sig in _dead:                              # another worker found out while this one waited
                continue
            _say_once(('use', sig), f'-> YouTube asks for a login: {src.name} is used for the videos that ask for one')
            copy = _copy_of(src)
            r = _run(command(copy) + list(args), timeout)
            asks = r.returncode != 0 and asks_sign_in(r.stderr) and not asks_age(r.stderr)
            if asks or LOGIN_ENDED in (r.stderr or '') or not has_login(copy):
                _dead[sig] = str(src)
                ended = src
        if ended is None or r.returncode == 0 or not asks_sign_in(r.stderr):
            return r, src, ended


def _once(args, timeout, tell):
    key, video = key_of(args)
    if key is None:                                       # another site: nothing of this is about it
        r = _run(command() + list(args), timeout)
        r.cookies_file, r.refused = None, False
        return r
    if video:
        if new_login():
            wake()
        if not resting():
            _wait_turn()
        if resting():                                     # refused a moment ago: not asked, in the line at once
            put_off(key)
            _seen.slow = True
            r = subprocess.CompletedProcess(list(args), 1, '', RESTING)
            r.cookies_file, r.refused = None, True
            return r
    r = _run(command() + list(args), timeout)
    used = ended = None
    asked = r.returncode != 0 and asks_sign_in(r.stderr)
    if asked:
        r, used, ended = _with_login(args, timeout, r)
    r.cookies_file = str(used or ended) if used or ended else None
    r.refused = r.returncode != 0 and asks_to_slow_down(r.stderr)
    if r.refused:
        _refused(key)
        _seen.slow = True
    elif asked and used is None and asks_age(r.stderr):           # an age check and no login: it waits for one
        put_off(key, 'age')
        _wants['login'] = True
    else:
        _answered(key, video)
    if ended or (r.refused and asks_sign_in(r.stderr)):
        _wants['login'] = login() is None
        if tell and _wants['login']:
            _say_once('login', login_warning(ended or find_cookies_file()))
    elif r.refused and tell:
        _say_once('busy', BUSY_WARNING)
    return r


def run(*args, timeout=900, tell=True):
    """Run yt-dlp with these arguments: the finished process (returncode, stdout, stderr; cookies_file: the login file it
    needed; refused: YouTube refused because of us, nothing is known about the video). At the pace of the settings; no
    login is sent unless YouTube asks for one for this video. tell=False: the caller says what is wrong."""
    while True:
        r = _once(args, timeout, tell)
        if not (r.refused and getattr(_seen, 'patient', False) and wait_rest(quiet=not tell)):
            return r


# ---------------------------------------------------------------- python run.py login

def put_in_place(path, cfg=None, root=None):
    """A new export, checked by the names of its entries, copied to where EditKaro looks first. -> (its new place, None)
    or (None, what is wrong)."""
    root = Path(root or ROOT)
    src = Path(str(path).strip().strip('"\'')).expanduser()
    drive = re.match(r'^/([a-zA-Z])/(.*)$', str(path).strip().strip('"\'').replace('\\', '/'))
    if os.name == 'nt' and drive:                         # Git Bash's /c/Users/... is C:/Users/...
        src = Path(f'{drive.group(1)}:/{drive.group(2)}')
    if not src.is_file():
        return None, f'there is no file at {src}'
    if entries(src) is None:
        return None, f'{src.name} is not a cookies file: export it with "Get cookies.txt LOCALLY" (it writes the right format)'
    if not has_login(src):
        return None, (f'there is no YouTube login in {src.name}: log in to YouTube in the private window first, then export '
                      'from that same window')
    named = (settings() if cfg is None else cfg).get('cookies_file')
    to = _named(named, root) if named else root / NEW_NAME
    if to.exists() and to.samefile(src):
        return to, None
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, to)
    return to, None


def main():
    ap = argparse.ArgumentParser(description='Your YouTube login file: is a login in it, and how to make a new one '
                                             '(EK-017). Only the names of its entries are read, nothing is shown.')
    ap.add_argument('file', nargs='?', help='a new export (www.youtube.com_cookies.txt): checked, then put in its place')
    a = ap.parse_args()
    if a.file:
        to, wrong = put_in_place(a.file)
        if wrong:
            print(f'   ! {wrong}\n{steps()}')
            sys.exit(1)
        print(f'-> a YouTube login is in it. It is at {to} now; a search that runs finds it by itself.')
        return
    files = cookies_files()
    for p in files:
        print(f'-> {p}: ' + ('a login is in it' if has_login(p) else 'no login in it (YouTube ended it, or you were not logged in)'
                             if entries(p) is not None else 'not a cookies file'))
    good = login()
    if good:
        print(f'-> {good.name} is used, and only for a video that asks for a login.')
        return
    print(('-> no YouTube login file yet.' if not files else '-> none of them works any more.') +
          f' Most videos need none; to make one (about 2 minutes):\n{steps()}')


if __name__ == '__main__':
    main()
