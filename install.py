"""One-time setup: creates a private Python environment (.venv) and checks your tools.
(Copied from ClipKaro's install.py, with its v2.5 lessons for Windows and Mac; same owner, MIT.)

    python install.py            # everything. An NVIDIA graphics card is found automatically: then the
                                 # GPU libraries (~1.5-2.5 GB) and the speech models (~1.7 GB) are set up too
                                 # (AMD, Intel: nothing extra to install; it says what this computer will use)
    python install.py --cpu      # skip the NVIDIA GPU part
    python install.py --gpu      # the same as the default, but explain clearly when no GPU can be used
    python install.py --models   # also download the speech models ahead of time (without a GPU)
    python install.py --no-sounds  # skip the free starter sound effects (1.0.0; Mixkit, no credit needed)
    python install.py --no-graphics  # skip the moving graphics' engine (2.0.0; about 270 MB, needs Node.js 22.19+)

On macOS and Linux type python3 (on a Mac: python3.13 install.py, see docs/installation.md).
On Windows: py -3.13 install.py (0.14.0: the Windows checks below were written by reading, see docs/installation.md).
Safe to run again at any time.
"""
import os
import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / '.venv'
PY = VENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')

# install commands per system (docs/installation.md has the full guide)
INSTALL_HINTS = {
    'ffmpeg': {
        'nt': 'winget install -e --id Gyan.FFmpeg   (then open a NEW terminal)',
        'darwin': 'brew install ffmpeg-full   (the plain "ffmpeg" has no libass; EditKaro finds ffmpeg-full by itself)',
        'debian': 'sudo apt install ffmpeg',
        'fedora': 'sudo dnf swap ffmpeg-free ffmpeg --allowerasing   (needs RPM Fusion enabled: '
                  "Fedora's own ffmpeg-free has no libx264. See docs/installation.md)",
        'arch': 'sudo pacman -S ffmpeg',
        'suse': "install ffmpeg from the Packman repository (openSUSE's own build has no libx264)",
        'linux': 'install the full ffmpeg (with libx264 and libass) from your package manager',
    },
    'node': {
        'nt': 'winget install -e --id OpenJS.NodeJS.LTS   (then open a NEW terminal)',
        'darwin': 'brew install node',
        'debian': 'sudo apt install nodejs   (if that gives a version older than 22.19, use the LTS from nodejs.org)',
        'fedora': 'sudo dnf install nodejs',
        'arch': 'sudo pacman -S nodejs npm',
        'suse': 'sudo zypper install nodejs',
        'linux': 'install Node.js 22.19+ (LTS) from nodejs.org',
    },
}


def system():
    """'nt', 'darwin', or the Linux family ('debian', 'fedora', 'arch', 'suse', 'linux')."""
    if os.name == 'nt':
        return 'nt'
    if sys.platform == 'darwin':
        return 'darwin'
    try:
        info = Path('/etc/os-release').read_text(encoding='utf-8', errors='replace').lower()
    except OSError:
        return 'linux'
    ids = ' '.join(re.findall(r'^(?:id|id_like)=["\']?([^"\'\n]+)', info, re.M))
    for family, keys in (('fedora', ('fedora', 'rhel', 'centos')), ('debian', ('debian', 'ubuntu')),
                         ('arch', ('arch',)), ('suse', ('suse',))):
        if any(k in ids for k in keys):
            return family
    return 'linux'


def hint(tool):
    return INSTALL_HINTS[tool][system()]


def ffmpeg_version():
    """"8.0.1" or so (1.0.0: shown with the [ok] line, so a wrong ffmpeg found first is easy to spot)."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-version'], capture_output=True, text=True, encoding='utf-8',
                       errors='replace')
    m = re.match(r'ffmpeg version (\S+)', r.stdout or '')
    return f'version {m.group(1)}' if m else 'version unknown'


def ffmpeg_missing_features():
    """Parts of ffmpeg EditKaro needs: the libx264 encoder (clean.mp4), the libass filter (text, from
    Phase 4 on), and the DNxHR / ProRes encoders (edit copies for DaVinci Resolve on Linux)."""
    def listing(*what):
        r = subprocess.run(['ffmpeg', '-hide_banner', *what], capture_output=True, text=True, encoding='utf-8',
                           errors='replace')
        return (r.stdout or '') + (r.stderr or '')
    missing = []
    enc = listing('-encoders')
    if 'libx264' not in enc:
        missing.append('libx264 (video encoder)')
    # 1.0.0: ask ffmpeg about the filter itself ("Filter ass" / "Unknown filter 'ass'"): the filter list's columns
    # differ between ffmpeg versions, and the newer ffmpeg winget installs on Windows failed the old pattern
    if not re.search(r'^Filter ass\b', listing('-h', 'filter=ass'), re.M):
        missing.append('libass (text on video)')
    if not re.search(r'\sdnxhd\s', enc) or 'prores_ks' not in enc:
        missing.append('dnxhd / prores_ks (edit copies for DaVinci Resolve)')
    return missing


def example_path():
    return {'nt': r'C:\Users\you\Videos\my video.mp4', 'darwin': '/Users/you/Movies/my video.mp4'}.get(
        system(), '/home/you/Videos/my video.mp4')


def find_ffmpeg():
    """Windows: winget puts ffmpeg on the PATH of NEW terminals only, so find it for this one too.
    macOS: Homebrew's plain "ffmpeg" has no libass, so EditKaro uses "ffmpeg-full", which
    Homebrew keeps off the PATH: put it first. A background app on a Mac may not see Homebrew's folder
    at all: add it when ffmpeg isn't found otherwise."""
    import glob
    if sys.platform == 'darwin':
        for d in ('/opt/homebrew/opt/ffmpeg-full/bin', '/usr/local/opt/ffmpeg-full/bin'):
            if os.path.isfile(os.path.join(d, 'ffmpeg')):
                os.environ['PATH'] = d + os.pathsep + os.environ.get('PATH', '')
                return
        if not shutil.which('ffmpeg'):
            for d in ('/opt/homebrew/bin', '/usr/local/bin'):
                if os.path.isfile(os.path.join(d, 'ffmpeg')):
                    os.environ['PATH'] = os.environ.get('PATH', '') + os.pathsep + d
                    return
        return
    if os.name != 'nt' or shutil.which('ffmpeg'):
        return
    local = os.environ.get('LOCALAPPDATA', '')
    places = [os.path.join(local, 'Microsoft', 'WinGet', 'Links'),
              os.path.join(os.environ.get('ProgramFiles', ''), 'WinGet', 'Links')]
    places += glob.glob(os.path.join(local, 'Microsoft', 'WinGet', 'Packages', 'Gyan.FFmpeg*', '*', 'bin'))
    for d in places:
        if os.path.isfile(os.path.join(d, 'ffmpeg.exe')):
            os.environ['PATH'] = d + os.pathsep + os.environ.get('PATH', '')
            return


PYTHON_HINT = {
    'nt': 'winget install -e --id Python.Python.3.13   then, in a NEW terminal:  py -3.13 install.py',
    'darwin': 'brew install python@3.13   then run:  python3.13 install.py',
}


def python_problem(version=None, system_name=None, machine=None):
    """A sentence when this Python can't run EditKaro, else None. The speech engine needs onnxruntime,
    which has no version for Python 3.15 yet (checked 2026-11-17), and none for Intel Macs after 3.13.
    `brew install python` gives 3.15 today, so this catches it before a long failed install.
    Windows (0.14.0, checked on PyPI 2026-11-26): the timeline library (OpenTimelineIO 0.18.1) has ready-made Windows
    packages for Python 3.10-3.13 only, and building it there needs Visual Studio's C++ tools: 3.14 stops here. A
    Windows Python for ARM processors finds none of the speech and timeline packages: the usual (x64) one works there."""
    import platform
    v = tuple(version or sys.version_info[:2])
    sysn = system_name or system()
    mach = (machine or platform.machine()).lower()
    shown = '.'.join(str(x) for x in v[:2])
    if v < (3, 10):
        return f'Python 3.10 or newer is needed (you have {shown}).'
    if v >= (3, 15):
        return f'Python {shown} is too new: the speech engine (onnxruntime) has no version for it yet. Use 3.12 or 3.13.'
    if sysn == 'darwin' and mach in ('x86_64', 'i386') and v >= (3, 14):
        return f'On an Intel Mac the speech engine (onnxruntime) stops at Python 3.13 (you have {shown}). Use 3.12 or 3.13.'
    if sysn == 'nt' and mach in ('arm64', 'aarch64'):
        return ('This Python is made for ARM processors; the speech engine and the timeline library have no Windows ARM '
                'version. Install the usual 64-bit Python 3.13 (it runs on ARM laptops too).')
    if sysn == 'nt' and v >= (3, 14):
        return (f'On Windows, Python {shown} can\'t install the DaVinci Resolve timeline library (OpenTimelineIO has no '
                'ready-made Windows package for it yet). Use Python 3.13 (3.12 works too).')
    return None


def safe_console():
    """Windows (0.14.0): the Python that runs install.py isn't in UTF-8 mode, and when its output goes through a pipe
    (Claude Code reads it that way) a letter the old code page lacks (a Hindi user name in a path) would stop the
    install with an error. Such a letter is printed as "?" instead."""
    for stream in (sys.stdout, sys.stderr):
        try:
            # 1.0.0: line by line, so the lines of the helpers it starts come in order when an AI helper reads it
            stream.reconfigure(errors='replace', line_buffering=True)
        except (AttributeError, ValueError):
            pass


def onedrive_warning(root, system_name=None, env=None):
    """A line when EditKaro sits in a folder OneDrive backs up (Windows), else None."""
    if (system_name or system()) != 'nt':
        return None
    env = os.environ if env is None else env
    low = str(root).lower()
    synced = [env[k].lower().rstrip('\\/') for k in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial') if env.get(k)]
    if 'onedrive' in low or any(low.startswith(o + '\\') for o in synced):
        return ('[!] EditKaro is inside a OneDrive folder. Videos and edit copies are big (many GB) and would fill your '
                'OneDrive. Move the EditKaro folder to C:\\Users\\<you>\\EditKaro and run install.py there.')
    return None


def long_paths_note(root, system_name=None, enabled=None):
    """Windows: a file path longer than 260 letters fails unless "long paths" are switched on (an administrator's
    setting). EditKaro's own names are short; a deep folder for EditKaro itself is what makes them long. A line when
    that could bite, else None. enabled: a stand-in for the tests (else the registry is read)."""
    if (system_name or system()) != 'nt':
        return None
    if enabled is None:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\FileSystem') as k:
                enabled = bool(winreg.QueryValueEx(k, 'LongPathsEnabled')[0])
        except (OSError, ImportError):
            enabled = False
    if enabled or len(str(root)) <= 80:
        return None
    return (f'[!] EditKaro\'s folder path is long ({len(str(root))} letters) and Windows\' "long paths" are off: some '
            'files inside it may get paths over 260 letters, which Windows refuses. Move EditKaro to C:\\Users\\<you>\\'
            'EditKaro, or switch long paths on (docs/installation.md, Windows).')


def venv_python_version():
    """(major, minor) of the Python inside .venv, or None."""
    if not PY.exists():
        return None
    r = subprocess.run([str(PY), '-c', 'import sys; print(*sys.version_info[:2])'], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    try:
        return tuple(int(x) for x in r.stdout.split())
    except ValueError:
        return None


def main():
    ok = True
    safe_console()
    print('== EditKaro setup ==')

    problem = python_problem()
    if problem:
        print(f'[X] {problem}')
        print(f'    Install it:  {PYTHON_HINT.get(system(), "Python 3.12 or 3.13 from your package manager (or python.org), then run install.py with it")}')
        sys.exit(1)
    print(f'[ok] Python {sys.version.split()[0]}')

    find_ffmpeg()
    for tool in ('ffmpeg', 'ffprobe'):
        if shutil.which(tool):
            print(f'[ok] {tool}' + (f' ({ffmpeg_version()}, {shutil.which(tool)})' if tool == 'ffmpeg' else ''))
        else:
            ok = False
            print(f'[X] {tool} not found. Install it:  {hint("ffmpeg")}')
    if shutil.which('ffmpeg'):
        missing = ffmpeg_missing_features()
        if missing:
            ok = False
            print(f'[X] your ffmpeg has no {" and no ".join(missing)}, which cutting and captions need. '
                  f'Install the full ffmpeg:  {hint("ffmpeg")}')
        else:
            print('[ok] ffmpeg has libx264, libass, DNxHR and ProRes')

    node = shutil.which('node')
    if node:
        v = subprocess.run([node, '--version'], capture_output=True, text=True, encoding='utf-8',
                           errors='replace').stdout.strip()
        m = re.match(r'v?(\d+)', v)
        if m and int(m.group(1)) < 20:
            print(f'[!] node {v} is old. YouTube downloads work best with Node.js 20 or newer:  {hint("node")}')
        else:
            print(f'[ok] node {v} (helps YouTube downloads)')
    else:
        print(f'[!] node not found (recommended for reliable YouTube downloads):  {hint("node")}')

    old = venv_python_version()
    if old and python_problem(old):
        # made earlier with a Python the speech engine can't use (say 3.15 from "brew install python")
        print(f'-> .venv was made with Python {old[0]}.{old[1]}, which EditKaro can\'t use: making it again')
        venv.create(VENV, with_pip=True, clear=True)
    if not PY.exists():
        print('-> creating .venv ...')
        venv.create(VENV, with_pip=True)
    print('-> installing Python packages (first time takes a few minutes) ...')
    subprocess.run([str(PY), '-m', 'pip', 'install', '--upgrade', 'pip', '-q'], check=False)
    if venv_python_version() == (3, 14):
        # OpenTimelineIO (the Resolve timeline) has no ready-made package for Python 3.14 yet (checked
        # 2026-11-17): pip builds it, which needs a C++ compiler and cmake (Linux usually has them)
        print('   (Python 3.14: the DaVinci Resolve timeline package is built on your computer; that needs a C++ '
              'compiler. If it fails, use Python 3.13: see docs/installation.md)')
    r = subprocess.run([str(PY), '-m', 'pip', 'install', '-q', '-r', str(ROOT / 'requirements.txt')])
    if r.returncode != 0:
        ok = False
        print('[X] pip install failed (see the error above).')
        if venv_python_version() == (3, 14):
            print(f'    On Python 3.14 that is usually OpenTimelineIO. Install Python 3.13 and run install.py with it:  '
                  f'{PYTHON_HINT.get(system(), "python3.13 install.py").replace("3.12", "3.13")}')
    else:
        # YouTube changes often; keeping yt-dlp current fixes most download errors
        subprocess.run([str(PY), '-m', 'pip', 'install', '-q', '-U', 'yt-dlp[default]'], check=False)
        print('[ok] Python packages (yt-dlp up to date)')
        # the text reader (Phase 2+: text on screen), without its own dependencies: it asks for
        # opencv-python-headless, a second copy of OpenCV that clashes with opencv-python (requirements.txt);
        # its other needs are in requirements.txt (the same fix as ClipKaro's, 2026-11-21)
        r3 = subprocess.run([str(PY), '-m', 'pip', 'install', '-q', '--no-deps', 'rapidocr==3.10.0'], check=False)
        print('[ok] rapidocr (text on screen)' if r3.returncode == 0 else
              '[!] rapidocr could not be installed: text on screen is not read (everything else works)')

    # NVIDIA GPU: set up automatically when a card with a working driver is found (--cpu skips it)
    gpu_found = False
    if PY.exists() and '--cpu' not in sys.argv:
        gpu_found = setup_gpu(asked='--gpu' in sys.argv)
    if (gpu_found or '--models' in sys.argv) and PY.exists():
        print('-> downloading the speech models ahead of time: large-v3-turbo (~1.6 GB) and base (~150 MB).')
        print('   First time only; if the connection drops it retries and resumes.')
        r = subprocess.run([str(PY), '-m', 'editkaro.models', 'base', 'large-v3-turbo'], cwd=ROOT, env=hf_env())
        if r.returncode != 0:
            print('[!] model download incomplete. Run  python install.py --models  again later '
                  '(or just start editing: it downloads what is missing).')

    # 0.11.0: DaVinci Resolve is where every edit is finished: is it installed, and is the EditKaro button in it?
    # (Resolve itself can't be installed from here: Blackmagic asks for a form, and Linux needs sudo, which you run)
    if PY.exists():
        subprocess.run([str(PY), '-m', 'editkaro.handoff', '--setup'], cwd=ROOT, env=hf_env(), check=False)

    # EK-020: Claude's helpers save their answers in output/ and styles/ (also when those are links to another drive): allowed
    # in .claude/settings.local.json, so a long edit never waits at a permission question while you are away
    if PY.exists():
        subprocess.run([str(PY), '-m', 'editkaro.access', '--setup'], cwd=ROOT, env=hf_env(), check=False)

    # 1.0.0: sound effects by mood. ClipKaro's next to EditKaro are shared; else the free starter set (Mixkit, the
    # same 33 sounds ClipKaro uses) comes into sounds/, straight from Mixkit (its terms don't allow them on GitHub)
    if PY.exists() and '--no-sounds' not in sys.argv:
        subprocess.run([str(PY), '-m', 'editkaro.sounds', 'starter'], cwd=ROOT, env=hf_env(), check=False)

    # 2.0.0: the moving graphics' engine (subscribe button, title cards ...), about 270 MB once in EditKaro's cache,
    # when Node.js 22.19+ is here; without it the edits go on without moving graphics (--no-graphics skips it)
    if PY.exists() and '--no-graphics' not in sys.argv:
        subprocess.run([str(PY), '-c', 'from editkaro.graphics import install_step; install_step()'], cwd=ROOT,
                       env=hf_env(), check=False)

    # 1.0.0: PostKaro, the posting app (optional): the last step of an edit hands the video to it
    if PY.exists():
        subprocess.run([str(PY), '-c', 'from editkaro.post import install_line; print(install_line())'], cwd=ROOT,
                       env=hf_env(), check=False)

    for note in (onedrive_warning(ROOT), long_paths_note(ROOT)):
        if note:
            print(note)

    print()
    if ok:
        print('Setup complete. Open this folder in Claude Code (or another AI coding agent, see AGENTS.md) and say:')
        print(f'    edit this video: "{example_path()}"')
    else:
        print('Setup finished with problems, fix the [X] items above and run again.')
    sys.exit(0 if ok else 1)


def hf_env():
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8', HF_HUB_DISABLE_XET='1',
               HF_HUB_DISABLE_SYMLINKS_WARNING='1', HF_HUB_VERBOSITY='error')
    if sys.platform.startswith('linux'):     # CUDA libraries installed into .venv by setup_gpu()
        import glob
        dirs = sorted(glob.glob(str(VENV / 'lib' / 'python3*' / 'site-packages' / 'nvidia' / '*' / 'lib')))
        if dirs:
            env['LD_LIBRARY_PATH'] = os.pathsep.join(dirs + ([env['LD_LIBRARY_PATH']] if env.get('LD_LIBRARY_PATH') else []))
    return env


def what_it_uses(chips, asked=False, slow=''):
    """EK-038: what a computer whose NVIDIA card (if any) doesn't answer will use, as lines. chips: [(maker, name)]. No NVIDIA card
    is nothing to worry about: AMD's and Intel's chips need nothing extra, and nothing is downloaded for one that isn't here."""
    nvidia = [name for make, name in chips if make == 'nvidia']
    other = next(((make, name) for want in ('amd', 'intel') for make, name in chips if make == want), None)
    out = []
    if nvidia:
        out.append(f'[!] {nvidia[0]} is in this computer, but its driver does not answer. {slow}\n'
                   '    Install or update its driver (see docs/installation.md), check that  nvidia-smi  shows it, then run  python install.py  again.')
    elif asked:
        out.append('[!] --gpu is for NVIDIA graphics cards: none was found here. If there is one, install its driver (docs/installation.md).')
    if other:
        out.append(f'[ok] graphics: {other[1]}. Nothing extra to install: each step tries itself on it once and stays there only when it is '
                   'faster with the same result; the processor does the rest, your words too  (python run.py gpu  shows which)')
    elif not nvidia:
        out.append('[ok] no graphics card EditKaro can use: the processor does everything. That works, it takes longer (your words the most).')
    return out


def setup_gpu(asked=False):
    """NVIDIA libraries for GPU transcription, installed into .venv, then a quick GPU self-test.
    Runs on every install: it does nothing without an NVIDIA card (asked=True: --gpu was given).
    Optional: if anything here fails, transcription simply runs on the CPU.
    Returns True when an NVIDIA GPU was found and its libraries are installed."""
    slow = 'Videos will be transcribed on the CPU: that works, it takes longer.'
    if sys.platform == 'darwin':
        if asked:
            print('[!] --gpu is for NVIDIA graphics cards (Windows / Linux). Macs transcribe on the CPU.')
        return False
    env = hf_env()
    q = subprocess.run([str(PY), '-c', 'from editkaro import gpu; print(gpu.cuda_device_count()); '
                        'print(" ".join(gpu.pip_packages())); from editkaro import chips; '
                        'print(*[c["make"] + "|" + c["name"] for c in chips.cards()], sep="\\n")'], cwd=ROOT, capture_output=True, text=True, env=env,
                       encoding='utf-8', errors='replace')
    lines = q.stdout.split('\n')
    if q.returncode != 0 or not lines[0].strip().isdigit():
        print('[!] could not check for an NVIDIA GPU (is the Python install above ok?)')
        return False
    if int(lines[0]) == 0:
        for line in what_it_uses([x.strip().split('|', 1) for x in lines[2:] if '|' in x], asked, slow):
            print(line)
        return False
    print(f'[ok] NVIDIA GPU found ({lines[0].strip()}): setting up GPU transcription')
    print('-> installing NVIDIA GPU libraries for transcription (about 1.5-2.5 GB, first time only) ...')
    r = subprocess.run([str(PY), '-m', 'pip', 'install', '-q', '-U', *lines[1].split()])
    if r.returncode != 0:
        print(f'[!] could not install the NVIDIA libraries (see above). {slow} Run  python install.py  again.')
        return False
    print('-> testing the GPU (downloads a tiny 75 MB test model once) ...')
    env = hf_env()       # again: the libraries just installed must be on the Linux library path
    t = subprocess.run([str(PY), '-m', 'editkaro.gpu', 'tiny'], cwd=ROOT, env=env)
    if t.returncode != 0:
        print('   Transcription will use the CPU until this is fixed (everything else works the same).')
    return True


if __name__ == '__main__':
    main()
