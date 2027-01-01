"""Handing the edit to DaVinci Resolve (0.11.0): Resolve is where an edit is checked, finished and exported.

    python run.py resolve <project>          open Resolve with the edit ready to build (the EditKaro button)
    python run.py resolve <project> --no-launch     the same, but leave starting Resolve to you

The owner's rule (2026-11-26): EditKaro doesn't save a finished video by itself. It builds the edit, checks it and
hands it to Resolve; there you look at it, put your own clips over the purple cards, and export. A video file
(clean.mp4, preview.mp4) is made only when you ask: "save the video", "render it", "mp4 de do"
(settings "save_video": "always" = every edit, as before 0.11.0).

`resolve` (after `export`):
  * puts the latest edit into the EditKaro button (Workspace > Scripts > EditKaro);
  * works out how Resolve's Deliver page should save your export: an MP4 where your Resolve can make one (Windows,
    Mac, Studio); otherwise (the free Resolve on Linux makes no MP4) the best big format that fits on your disk, which
    `python run.py final <project>` then turns into the MP4 you upload;
  * starts Resolve (on a laptop with an NVIDIA card the way your Resolve launcher does), and lists what is left
    for you: the purple cards, the yellow markers.
The button then makes a project named after the video, the timelines "v0 EditKaro - don't touch" (the edit as
EditKaro made it) and "v1 my edit" (the copy you work on), and fills in the Deliver page's folder and name.

Also here: the edit's sound for the checks when no video is saved (check/edit-sound.wav), and the Resolve check
install.py runs (`python -m editkaro.handoff --setup`).
"""
import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .common import fmt_size, fmt_ts, load_json, project_dir, save_json, settings

DOWNLOAD_PAGE = 'https://www.blackmagicdesign.com/products/davinciresolve'
BASE_TIMELINE = "v0 EditKaro - don't touch"     # the edit as EditKaro built it: the "first commit"
WORK_TIMELINE = 'v1 my edit'                    # the copy you edit (duplicate it again before a big change)

# What the button asks Resolve's Deliver page for, best first: (file type, codec names to look for (letters and
# digits only, lower case), what to call it, about how many bits each pixel of each frame takes (for the size)).
# MP4 first (ready to upload); the big ones only where Resolve can't make an MP4 (the free Resolve on Linux), and
# only when they fit on the disk. ProRes 422 LT before DNxHR SQ: about the same picture at little more than half
# the size (Apple's and Avid's published data rates).
SMALL = [('mp4', ['h264'], 'H.264 MP4', 0.12),
         ('mp4', ['h265', 'hevc'], 'H.265 MP4', 0.08),
         ('mov', ['h264'], 'H.264 QuickTime', 0.12)]
BIG = [('mov', ['prores422lt'], 'ProRes 422 LT', 1.32),
       ('mov', ['dnxhrsq'], 'DNxHR SQ', 2.33),
       ('mov', ['dnxhrlb'], 'DNxHR LB', 0.74),
       ('mov', ['prores422proxy', 'proresproxy'], 'ProRes 422 Proxy', 0.58)]
UPLOAD_BPP = 0.11          # the MP4 `final` makes from a big export (YouTube's recommended rates, roughly)
SPARE = 2e9                # bytes left free after the export and the MP4


# ---------------------------------------------------------------- is a video saved?

def built_time(pdir, timeline):
    """When `cut` built the timeline (not the file's date: `export --make-copies` writes timeline.json too)."""
    try:
        return datetime.fromisoformat(timeline['built']).timestamp()
    except (KeyError, TypeError, ValueError):
        return (Path(pdir) / 'timeline.json').stat().st_mtime


def save_always():
    return str(settings().get('save_video', 'when_asked')).lower() in ('always', 'true', 'yes')


def saved_video(pdir, timeline):
    """clean.mp4 when it was made from the current cut (you asked to save the video), else None."""
    clean = Path(pdir) / 'clean.mp4'
    if clean.exists() and clean.stat().st_mtime >= built_time(pdir, timeline) - 1:
        return clean
    return None


def edit_sound(pdir, timeline=None, quiet=True):
    """check/edit-sound.wav: the edit's voice as the Resolve timeline plays it (the cleaned voice where a recording
    has one), mono 48 kHz, for the checks when no video is saved (about 6 MB a minute). Made again when the cut or a
    cleaned voice changed."""
    from . import voice as vc
    from .common import ffmpeg
    from .render import write_voice
    pdir = Path(pdir)
    timeline = timeline or load_json(pdir / 'timeline.json')
    out = pdir / 'check' / 'edit-sound.wav'
    vc.prepare(pdir, quiet=quiet)                        # cached: a voice already cleaned is not cleaned again
    newest = max([built_time(pdir, timeline)] + [p.stat().st_mtime for p in [*(pdir / 'voice').glob('part-*.wav'), *(pdir / 'voice').glob('game-part-*.flac')]])
    if out.exists() and out.stat().st_mtime >= newest:
        return out
    out.parent.mkdir(exist_ok=True)
    tmp = out.with_name('edit-sound.tmp.wav')
    if not quiet:
        print('-> the edit\'s sound for the checks (no video is saved) ...', flush=True)
    write_voice(timeline, tmp, sound=lambda m: vc.sound_of(pdir, m))
    ffmpeg('-i', tmp, '-ac', '1', '-c:a', 'pcm_s16le', out)
    tmp.unlink(missing_ok=True)
    return out


# ---------------------------------------------------------------- DaVinci Resolve on this computer

def resolve_app():
    """The DaVinci Resolve program on this computer, or None. settings "resolve_app" (0.14.0): where it is when it isn't
    in the usual place (Windows: its installer lets you pick another folder or drive)."""
    own = str(settings().get('resolve_app') or '').strip().strip('"')
    if own and Path(os.path.expanduser(own)).exists():
        return Path(os.path.expanduser(own))
    if sys.platform.startswith('win'):
        for base in (os.environ.get('ProgramFiles'), os.environ.get('ProgramW6432'), r'C:\Program Files'):
            p = Path(base or r'C:\Program Files') / 'Blackmagic Design' / 'DaVinci Resolve' / 'Resolve.exe'
            if p.exists():
                return p
        return None
    if sys.platform == 'darwin':
        for p in (Path('/Applications/DaVinci Resolve/DaVinci Resolve.app'), Path('/Applications/DaVinci Resolve.app'),
                  Path.home() / 'Applications' / 'DaVinci Resolve' / 'DaVinci Resolve.app'):
            if p.exists():
                return p
        return None
    p = Path('/opt/resolve/bin/resolve')
    return p if p.exists() else None


def resolve_running():
    try:
        if sys.platform.startswith('win'):
            # (tasklist answers in the console's own code page, not UTF-8: a German or Hindi Windows says "no tasks" with
            # letters UTF-8 can't read, so it is read leniently; CSV lines start with the program's name in quotes)
            r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq Resolve.exe', '/FO', 'CSV', '/NH'], capture_output=True,
                               text=True, encoding='utf-8', errors='replace', timeout=20)
            return any(ln.strip().lower().startswith('"resolve.exe"') for ln in r.stdout.splitlines())
        pat = ['-f', 'DaVinci Resolve.app/Contents/MacOS'] if sys.platform == 'darwin' else ['-x', 'resolve']
        return subprocess.run(['pgrep', *pat], capture_output=True).returncode == 0
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


def projects_folder():
    """Where this computer's Resolve keeps its projects (its own local library: a folder with a Project.db per project)."""
    if sys.platform.startswith('win'):
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData/Roaming') / 'Blackmagic Design/DaVinci Resolve/Support'
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library/Application Support/Blackmagic Design/DaVinci Resolve'
    else:
        base = Path.home() / '.local/share/DaVinciResolve'
    return base / 'Resolve Project Library' / 'Resolve Projects' / 'Users' / 'guest' / 'Projects'


def in_resolve(name, folder=None):
    """EK-020: (the project of this name as Resolve writes it, whatever its capitals; its timelines), or (None, []) when
    there is none or it can't be read (a cloud or network library). Only looked at, never changed."""
    import sqlite3
    try:
        d = next((p for p in Path(folder or projects_folder()).iterdir() if p.name.lower() == str(name).lower()), None)
        if d is None:
            return None, []
        con = sqlite3.connect((d / 'Project.db').resolve().as_uri() + '?mode=ro', uri=True, timeout=1)
        try:
            return d.name, [r[0] for r in con.execute('SELECT Name FROM Sm2Timeline') if r[0]]
        finally:
            con.close()
    except (OSError, sqlite3.Error):
        return None, []


def next_names(timelines):
    """The two timelines the button makes next to these: "... (2)" when the first are there, as the button counts."""
    n = 1
    while (BASE_TIMELINE if n == 1 else f'{BASE_TIMELINE} ({n})') in timelines:
        n += 1
    return (BASE_TIMELINE, WORK_TIMELINE) if n == 1 else (f'{BASE_TIMELINE} ({n})', f'{WORK_TIMELINE} ({n})')


def launch_command(app):
    """How to start Resolve here: on Linux the desktop launcher (yours may start it on the NVIDIA card, as the
    owner's does), else the program itself, with NVIDIA's PRIME switch when an NVIDIA card is there."""
    if sys.platform.startswith('win'):
        return [str(app)], None
    if sys.platform == 'darwin':
        return ['open', '-a', str(app)], None
    desktop = [d / 'applications' / 'com.blackmagicdesign.resolve.desktop'
               for d in (Path.home() / '.local' / 'share', Path('/usr/share'))]
    if shutil.which('gtk-launch') and any(p.exists() for p in desktop):
        return ['gtk-launch', 'com.blackmagicdesign.resolve'], None
    env = dict(os.environ)
    if shutil.which('nvidia-smi'):
        env.update(__NV_PRIME_RENDER_OFFLOAD='1', __GLX_VENDOR_LIBRARY_NAME='nvidia')
    return [str(app)], env


WIN_DETACHED = 0x00000008 | 0x00000200       # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
WIN_BREAKAWAY = 0x01000000                     # CREATE_BREAKAWAY_FROM_JOB


def launch(app):
    cmd, env = launch_command(app)
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    if not sys.platform.startswith('win'):
        kw['start_new_session'] = True
        subprocess.Popen(cmd, **kw)
        return
    # Windows (0.14.0): started from Resolve's own folder, as its Start-menu entry does, and out of the terminal's job,
    # so Resolve stays open when the command (or Claude Code's terminal) ends. Some terminals don't allow leaving
    # their job: then it starts without that.
    kw['cwd'] = str(Path(app).parent)
    try:
        subprocess.Popen(cmd, creationflags=WIN_DETACHED | WIN_BREAKAWAY, **kw)
    except OSError:
        subprocess.Popen(cmd, creationflags=WIN_DETACHED, **kw)


def install_help():
    """What to do when Resolve isn't installed (install.py and `resolve` print it)."""
    if sys.platform.startswith('win'):
        how = ('download the free DaVinci Resolve for Windows and run its installer (keep the folder it suggests, or '
               'write where you put it into settings.json as "resolve_app"); no edit copies are needed on Windows')
    elif sys.platform == 'darwin':
        how = 'download the free DaVinci Resolve and run its installer'
    else:
        how = ('the Linux installer needs a few commands with sudo, which you run yourself: docs/resolve.md, '
               'section 3 (Claude can give you the exact block for your system)')
    return [f'DaVinci Resolve is not installed. EditKaro hands every edit to it: {how}.',
            f'   Download page: {DOWNLOAD_PAGE}  (Blackmagic asks for a short form before the download)',
            '   Without Resolve, ask Claude to "save the video": EditKaro then makes the finished video itself.']


def setup():
    """install.py: is Resolve there, and is the EditKaro button in its Scripts menu?"""
    from .export import install_script
    app = resolve_app()
    if not app:
        for ln in install_help():
            print(('[!] ' if ln.startswith('DaVinci') else '') + ln)
        return False
    print(f'[ok] DaVinci Resolve ({app})')
    plan = None
    from .common import CACHE
    ptr = load_json(CACHE / 'resolve-latest.json')
    if ptr and Path(ptr.get('edit', '')).exists():
        plan = load_json(ptr['edit'])                     # keep the latest edit in the button
    dst = install_script(plan)
    print(f'[ok] the EditKaro button in Resolve: Workspace > Scripts > EditKaro, and "EditKaro save my edit" ({dst})'
          if dst else
          '[!] could not put the EditKaro button into Resolve\'s Scripts folder (see docs/resolve.md, section 9)')
    return True


# ---------------------------------------------------------------- the Deliver page

def final_dir(pdir):
    custom = str(settings().get('final_folder') or '').strip()
    return (Path(os.path.expanduser(custom)) / Path(pdir).name if custom else Path(pdir) / 'final').resolve()


def export_size(bpp, width, height, fps, seconds):
    return int(bpp * width * height * fps * seconds / 8)


# 2.1.0: YouTube's recommended upload bit rates for H.264 (SDR), in Kb/s: (tallest side up to, 24-30 fps, 48-60 fps)
# (support.google.com/youtube/answer/1722171). The top of each range, the best picture YouTube asks for.
YOUTUBE_KBPS = [(720, 5000, 7500), (1080, 8000, 12000), (1440, 16000, 24000), (2160, 45000, 68000), (4320, 160000, 240000)]


def export_kbps(width, height, fps, cfg=None):
    """2.1.0: the MP4's bit rate in Kb/s the button asks the Deliver page for: settings "export_kbps" (a number, his
    choice; 0 = leave it to Resolve; "auto" = YouTube's recommended rate for the size and frame rate). -> int (0 = off)."""
    v = (settings() if cfg is None else cfg).get('export_kbps', 'auto')
    if isinstance(v, str) and v.strip().lower() in ('auto', ''):
        short = min(int(width), int(height))
        for top, slow, fast in YOUTUBE_KBPS:
            if short <= top:
                return slow if float(fps) < 40 else fast
        return YOUTUBE_KBPS[-1][2]
    try:
        return max(0, int(float(v)))
    except (TypeError, ValueError):
        return 0


def mp4_size_line(kbps, seconds):
    """2.1.0: "about 6.0 GB at 80 Mb/s for 10 min" (what the MP4 you export will weigh); '' when Resolve chooses."""
    if kbps <= 0:
        return ''
    size = int(kbps * 1000 * seconds / 8)
    mins = seconds / 60
    return (f'about {fmt_size(size)} at {kbps / 1000:g} Mb/s for '
            + (f'{mins:.0f} min' if mins >= 1 else f'{seconds:.0f} s'))


def deliver(pdir, width, height, fps, seconds, free=None):
    """The Deliver page the button sets up: where, what name, and the formats to try in order. A big format is
    offered only when it, the MP4 `final` makes from it and SPARE fit on the disk; when none does, the smallest is
    kept with a warning (better than no setting at all)."""
    folder = final_dir(pdir)
    folder.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder).free if free is None else free
    upload = export_size(UPLOAD_BPP, width, height, fps, seconds)
    prefer, warning = [], None
    for ext, names, label, bpp in SMALL:
        prefer.append({'ext': ext, 'codec': names, 'label': label,
                       'size': f'about {fmt_size(export_size(bpp, width, height, fps, seconds))}'})
    fits = []
    for ext, names, label, bpp in BIG:
        size = export_size(bpp, width, height, fps, seconds)
        row = {'ext': ext, 'codec': names, 'label': label, 'size': f'about {fmt_size(size)}', 'then_mp4': True}
        if size + upload + SPARE <= free:
            fits.append(row)
    if not fits:
        ext, names, label, bpp = BIG[-1]
        size = export_size(bpp, width, height, fps, seconds)
        fits = [{'ext': ext, 'codec': names, 'label': label, 'size': f'about {fmt_size(size)}', 'then_mp4': True}]
        warning = (f'your disk is nearly full ({fmt_size(free)} free): an export from the free Resolve on Linux needs '
                   f'about {fmt_size(size + upload + SPARE)} ({label}, then the MP4). Free up space before you export.')
    kbps = export_kbps(width, height, fps)
    if not sys.platform.startswith('linux'):            # 2.1.0: the "free Resolve on Linux" warning is for Linux only
        warning = None
    return {'dir': str(folder), 'name': f'{Path(pdir).name}-final', 'prefer': prefer + fits,
            'free': f'{fmt_size(free)} free', 'warning': warning, 'kbps': kbps, 'mp4_size': mp4_size_line(kbps, seconds)}


# ---------------------------------------------------------------- what is left for you

def todo(timeline):
    """Lines for the owner: what the edit still needs from him in Resolve."""
    from .common import rate
    fps = float(rate(timeline['fps']))
    # 1.1.0: times as Resolve shows them: a cold open plays first, so everything after it starts that much later
    from .timeline import later                     # (1.1.1: and its TV break; EK-040: and the stops before it)
    marks = timeline.get('markers') or []
    out = []
    cards = [m for m in marks if m.get('by') == 'broll' and m.get('color') in ('purple', 'blue')]
    for m in cards[:20]:
        what = m.get('what') or m.get('note') or m.get('name')
        out.append(f"purple card at {fmt_ts(later(timeline, m['frame'] / fps))} ({float(m.get('dur') or 2.0):.1f} s): {what}")
    if len(cards) > 20:
        out.append(f'... and {len(cards) - 20} more purple cards (the purple markers)')
    check = [m for m in marks if m.get('by') == 'broll' and m.get('color') == 'yellow']
    if check:
        out.append(f'{len(check)} yellow B-roll marker(s): a picture EditKaro placed but wasn\'t sure of; look at each ('
                   + ', '.join(f"{m.get('id') or m.get('name')} at {fmt_ts(later(timeline, m['frame'] / fps))}" for m in check[:10])
                   + ')')
    unsure = [m for m in marks if m.get('kind') == 'unsure-kept']
    if unsure:
        out.append(f'{len(unsure)} yellow marker(s): a cut EditKaro wasn\'t sure about; watch each one')
    for d in timeline.get('transitions') or []:
        out.append(f"a dip to black at {fmt_ts(later(timeline, d['t']))} (green marker): add it by hand (Effects > Video Transitions)")
    return out


# ---------------------------------------------------------------- the command

def open_in_resolve(pdir, launch_it=True, quiet=False, anyway=False):
    """-> 0 when the edit is ready in the button (and Resolve started or already open), 1 when something is missing."""
    from .export import copies_wanted, export, install_script, needs_copy, to_lua
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        print(f'ERROR: no timeline.json in {pdir.name}: run cut first', file=sys.stderr)
        return 1
    from .firstboard import refuse_sketch
    refuse_sketch(timeline, pdir, 'resolve')            # 2.1.0: purple sketch cards never reach Resolve
    from . import standins
    standins.refuse(timeline, pdir, 'resolve')          # EK-017: nor do the small copies that stand in for a clip
    if not anyway:                                  # a full edit goes to Resolve after you approve its storyboard (0.7.0)
        from .storyboard import gate
        why = gate(pdir, timeline)
        if why:
            print(why)
            return 1
    project = load_json(pdir / 'project.json', {}) or {}
    edit = pdir / 'resolve' / 'edit.json'
    cleaned = max([p.stat().st_mtime for p in (pdir / 'voice').glob('part-*.wav')] or [0])   # a voice cleaned since
    from .bgblur import changed_since                   # EK-022: his yes (or no) to the blur came after the storyboard
    if not edit.exists() or edit.stat().st_mtime < max(built_time(pdir, timeline) - 1, cleaned) or changed_since(pdir, edit):
        export(pdir, quiet=True)                          # the Resolve files of this cut (cheap: no copies)
        timeline = load_json(pdir / 'timeline.json')
    plan = load_json(edit)
    need, why = copies_wanted(project, settings(), originals=bool(plan.get('originals')))
    have = all(m.get('edit_copy') and os.path.exists(m['edit_copy']) for m in timeline['media'].values()
               if needs_copy(m))
    if need and not have:
        print(f'! Resolve needs the edit copies first ({why}).\n'
              f'  make them:  python run.py export {pdir.name} --make-copies   (a long job; then run resolve again)')
        return 1
    from fractions import Fraction
    from .common import rate
    fps = rate(plan['fps'])
    seconds = float(Fraction(plan.get('frames_total') or 0) / fps)
    plan['deliver'] = deliver(pdir, plan['width'], plan['height'], float(fps), seconds)
    plan['project'] = plan.get('project') or project.get('title') or pdir.name
    save_json(edit, plan)
    edit.with_suffix('.setting').write_text(to_lua(plan) + '\n', encoding='utf-8')
    script = None if os.environ.get('EDITKARO_NO_RESOLVE_INSTALL') else install_script(plan)
    project['resolve'] = {'opened': datetime.now().isoformat(timespec='seconds'), 'seconds': round(seconds, 3),
                          'final_dir': plan['deliver']['dir'], 'name': plan['deliver']['name'],
                          'timelines': [plan.get('timelines', {}).get('base'), plan.get('timelines', {}).get('work')],
                          'finished': None}
    save_json(pdir / 'project.json', project)
    app = resolve_app()
    if not quiet:
        voiced = sum(1 for c in plan['clips'] if c.get('voice'))         # 0.14.0: the cleaned voice's A1 clips
        print(f'-> the edit is in the EditKaro button: {fmt_ts(seconds)}, {len(plan["clips"]) - voiced} clips'
              + (f' (+ the cleaned voice under {voiced} of them)' if voiced else '') + ', '
              f'{len(plan.get("markers") or [])} markers' + (f' ({script})' if script else ''))
    if not app:
        for ln in install_help():
            print(ln)
        return 1
    running = resolve_running()
    if launch_it and not running:
        launch(app)
    if quiet:
        return 0
    d = plan['deliver']
    first_big = next((p for p in d['prefer'] if p.get('then_mp4')), None)
    print(('-> DaVinci Resolve is starting.' if launch_it and not running else
           '-> DaVinci Resolve is already open.' if running else '-> Start DaVinci Resolve.')
          + ' Then: Workspace > Scripts > EditKaro (any page).')
    there, lines = in_resolve(plan['project'])           # EK-020: the names as they will be, not as the first time
    base, work = next_names(lines)
    print(f'   It ' + (f'opens your project "{there}"' if there else f'makes the project "{plan["project"]}"') +
          f' {"and adds" if there else "with"} the timelines "{base}" and "{work}" '
          f'(edit "{work}"; duplicate it before a big change), and sets the Deliver page to save in')
    for m in plan.get('more') or []:                     # EK-027
        print(f'   And "{m["timelines"]["base"]}": the whole video before it was made shorter ({len(m["clips"])} clips, no B-roll).')
    print(f'   {d["dir"]} as {d["name"]}: an MP4 where your Resolve makes one, else {first_big["label"]} '
          f'({first_big["size"]}; {d["free"]}), which  python run.py final {pdir.name}  turns into the MP4.')
    if d.get('mp4_size'):
        print(f'   The MP4 you export: {d["mp4_size"]} (settings "export_kbps"). Look at "Estimated File Size" on the Deliver '
              'page before you export:')
        print(f'   much more = this Resolve did not take the quality; set it there: Video > Rate Control: a bitrate one, '
              f'Bitrate: {d["kbps"]} Kb/s.')
    if d.get('warning'):
        print(f'   ! {d["warning"]}')
    if running and script:
        print('   (if EditKaro is not in the Scripts menu yet: restart Resolve once)')
    left = todo(timeline)
    if left:
        print('   Left for you in Resolve:')
        for ln in left:
            print(f'   - {ln}')
    print('   When you have exported: '
          + ('Workspace > Scripts > EditKaro save my edit (EditKaro learns from your changes), then '
             if settings().get('learn', True) else '')
          + f'tell Claude ("done", "exported"), or  python run.py final {pdir.name}')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--no-launch', action='store_true', help='don\'t start Resolve (you start it yourself)')
    ap.add_argument('--anyway', action='store_true', help='without an approved storyboard ("just open it")')
    ap.add_argument('--setup', action='store_true', help='(install.py) is Resolve installed? put the button in')
    a = ap.parse_args()
    if a.setup:
        setup()
        return 0
    if not a.project:
        ap.error('which project?')
    return open_in_resolve(project_dir(a.project), launch_it=not a.no_launch, anyway=a.anyway)


if __name__ == '__main__':
    sys.exit(main())
