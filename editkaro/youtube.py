"""One way to run yt-dlp for every YouTube download (1.0.0), with YouTube's sign-in check handled. (The sign-in
check, the cookies file and the tips are copied from ClipKaro's clipper/fetch.py, version 3; same owner, MIT.)

YouTube sometimes asks a computer to prove it is a person ("Sign in to confirm you're not a bot"). yt-dlp then needs
your YouTube login, saved as a cookies file: exported once from the browser with the extension "Get cookies.txt
LOCALLY" and put in the EditKaro folder. On Windows, Chrome, Edge and Brave lock their logins (since 2024), so a file
is the way that works everywhere. The file is used only when YouTube asks, so most downloads never send your login.
Where it is looked for: settings "cookies_file", else a *cookies*.txt in the EditKaro folder (cookies.txt first, then
the newest), else one in ClipKaro's folder next to EditKaro (one login for both tools). It is never committed.
"""
import shutil
import subprocess
import sys
from pathlib import Path

from .common import ROOT, settings

SIGN_IN = ('not a bot', 'Sign in to confirm')
GUIDE = 'docs/user-guide.md, "YouTube asks you to sign in"'
SIBLINGS = ('ClipKaro', 'Claude_Clipper', 'clipkaro')
BASE = ['--no-progress', '--retries', '5']
# The cookies file that got past the sign-in check in this run: the next downloads use it at once.
signed_in = {'file': None}
_told = {'tip': False}


def _cookies_in(folder):
    found = [p for p in Path(folder).glob('*cookies*.txt') if p.is_file()]
    found.sort(key=lambda p: (p.name.lower() != 'cookies.txt', -p.stat().st_mtime))
    return found[0] if found else None


def find_cookies_file(cfg=None, root=None):
    """The cookies file for YouTube's sign-in check, or None: settings "cookies_file" (a path, relative to the
    EditKaro folder or full), else *cookies*.txt in the EditKaro folder, else in ClipKaro's folder next to it."""
    root = Path(root or ROOT)
    cfg = settings() if cfg is None else cfg
    named = cfg.get('cookies_file')
    if named:
        p = Path(str(named).strip().strip('"\'')).expanduser()
        p = p if p.is_absolute() else root / p
        if p.is_file():
            return p
        print(f'   ! settings "cookies_file": {p} not found; looking for cookies.txt instead', flush=True)
    for folder in (root, *(root.parent / s for s in SIBLINGS)):
        if folder.is_dir():
            found = _cookies_in(folder)
            if found:
                return found
    return None


def asks_sign_in(text):
    return any(s in (text or '') for s in SIGN_IN)


def command(cookies_file=None):
    cmd = [sys.executable, '-m', 'yt_dlp', *BASE]
    if shutil.which('node'):
        cmd += ['--js-runtimes', 'node']
    if cookies_file:
        cmd += ['--cookies', str(cookies_file)]
    return cmd


def _run(cmd, timeout):
    return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)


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
                'changes it now and then, and logging out ends it). Export the cookies again, replace the file, '
                f'and try again.\n  More: {GUIDE}')
    return ('YouTube asked for a sign-in check ("confirm you\'re not a bot"). EditKaro needs your YouTube login, '
            'saved as a cookies file (once, about 2 minutes):\n'
            '  1. In the browser where you are logged in to YouTube, add the extension "Get cookies.txt LOCALLY".\n'
            '  2. Open youtube.com, click the extension and press "Export": it saves www.youtube.com_cookies.txt.\n'
            f'  3. Move that file into the EditKaro folder ({ROOT}) and try again: EditKaro finds it by itself.\n'
            f'  More: {GUIDE}')


def problem(stderr, cookies_file=None, lines=6):
    """yt-dlp's last lines, and the tip when there is one."""
    msg = '\n'.join((stderr or '').strip().splitlines()[-lines:])
    t = tip(stderr, cookies_file)
    return f'{msg}\n\n{t}' if t else msg


def run(*args, timeout=900, tell=True):
    """Run yt-dlp with these arguments: the finished process (returncode, stdout, stderr). No login is sent unless
    YouTube asks for the sign-in check: then the cookies file is tried once and kept for the next downloads. When
    the check still stops it, the tip is printed once per run (tell=False: the caller says it)."""
    used = signed_in['file']
    r = _run(command(used) + list(args), timeout)
    if r.returncode != 0 and not used and asks_sign_in(r.stderr):
        spare = find_cookies_file()
        if spare:
            print(f'-> YouTube asked for a sign-in check: trying again with your login from {spare.name}', flush=True)
            used = spare
            r = _run(command(spare) + list(args), timeout)
            if r.returncode == 0:
                signed_in['file'] = str(spare)
    if tell and r.returncode != 0 and not _told['tip']:
        t = tip(r.stderr, used)
        if t:
            _told['tip'] = True
            print('   ! ' + t, flush=True)
    r.cookies_file = used
    return r
