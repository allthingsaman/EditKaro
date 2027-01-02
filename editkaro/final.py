"""Your export from DaVinci Resolve -> the video you upload (0.12.0).

    python run.py final <project>                  find your export, check it, make the MP4 to upload when needed
    python run.py final --look                     (Claude, on your next message) is any project's export ready?
    python run.py final <project> --look           the same for one project: what was found, nothing is made
    python run.py final <project> --file "<path>"  your export is somewhere else

After `resolve`, you finish the edit in Resolve and export it (the EditKaro button set the Deliver page to save in
output/<project>/final/ as <project>-final). EditKaro can't see inside Resolve, so it looks for the file: in that
folder first, then in Videos, Desktop, Downloads and your home folder (a video newer than the handoff whose name has
the project's or a timeline's name, or whose length is close to the edit's). A file still being written (its size
still growing, or not readable yet) is not touched.

Then the video you upload, <project>-upload.mp4, next to your export:
  * your export is already an MP4 (H.264 / H.265 picture, AAC sound) at YouTube's loudness: it is the upload
    video itself, nothing is made;
  * an MP4 at another loudness: the sound is evened to -14 LUFS (peaks at most -1 dBTP), the picture copied as it is;
  * a big file from the free Resolve on Linux (DNxHR, ProRes; PCM sound): the picture made H.264 at YouTube's
    recommended rates (the NVIDIA encoder when it works), the sound evened to -14 LUFS as AAC.
The upload video is checked as qa checked clean.mp4 (0.12.1): its length against your export, its loudness and
peaks, and any black stretch (a clip missing in Resolve shows black; a planned dip to black is left out). Your export stays until you
clean up (`python run.py cleanup <project>`; Claude asks first).
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from .common import OUTPUT, die, fmt_size, fmt_ts, load_json, project_dir, replace_file, save_json, settings, update_project

VIDEO_EXT = {'.mp4', '.mov', '.mxf', '.mkv', '.m4v'}
MP4_VIDEO = {'h264', 'hevc'}
LUFS, MAX_TP, LUFS_OK = -14.0, -1.0, 1.0
STABLE_S = 2.0                 # a file's size must stay the same this long: Resolve is no longer writing it
NEAR = 0.10                    # outside the final folder: a length within 10 % of the edit's counts
# H.264 caps for the upload video, by height and frame rate: YouTube's recommended upload rates for SDR video
# (the higher number of each range), so the picture stays as good as your export at a sensible size
CAPS = [(2160, 50, 68), (2160, 0, 45), (1440, 50, 24), (1440, 0, 16), (1080, 50, 12), (1080, 0, 8), (720, 50, 7.5),
        (0, 0, 5)]


def cap_mbps(height, fps):
    for h, f, m in CAPS:
        if height >= h and fps >= f:
            return m
    return 5


# ---------------------------------------------------------------- finding your export

def waiting(out=None):
    """Projects handed to Resolve whose upload video isn't made yet: [(pdir, project.json)]."""
    out = Path(out or OUTPUT)
    found = []
    for pj in sorted(out.glob('*/project.json')):
        p = load_json(pj, {}) or {}
        r = p.get('resolve') or {}
        if r.get('opened') and not r.get('finished'):
            found.append((pj.parent, p))
    return found


def _opened(info):
    try:
        return datetime.fromisoformat(info['opened']).timestamp()
    except (KeyError, TypeError, ValueError):
        return 0.0


def _length(path):
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        return float(r.stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


def candidates(pdir, project, home=None):
    """Video files that may be your export, newest first: [{'path', 'where': 'final' | 'elsewhere', 'size'}]."""
    info = project.get('resolve') or {}
    since = _opened(info) - 60
    out = []
    final = Path(info.get('final_dir') or (Path(pdir) / 'final'))
    upload = final / f'{Path(pdir).name}-upload.mp4'
    if final.exists():
        for f in final.iterdir():
            if f.is_file() and f.suffix.lower() in VIDEO_EXT and f.stat().st_mtime >= since and f != upload \
                    and '.tmp' not in f.name:
                out.append({'path': f, 'where': 'final', 'size': f.stat().st_size, 'mtime': f.stat().st_mtime})
    if out:
        return sorted(out, key=lambda c: -c['mtime'])
    home = Path(home or Path.home())
    names = [n.lower() for n in [Path(pdir).name, project.get('title'), info.get('name')] + list(info.get('timelines') or [])
             if n]
    for folder in export_folders(home):
        if not folder.is_dir():
            continue
        try:
            listing = list(folder.iterdir())
        except OSError:                                  # (a folder you may not read)
            continue
        for f in listing:
            try:
                if not f.is_file() or f.suffix.lower() not in VIDEO_EXT or f.stat().st_mtime < since:
                    continue
            except OSError:
                continue
            named = any(n in f.stem.lower() for n in names)
            length = None if named else _length(f)
            want = float(info.get('seconds') or 0)
            if named or (length and want and abs(length - want) <= NEAR * want):
                out.append({'path': f, 'where': 'elsewhere', 'size': f.stat().st_size, 'mtime': f.stat().st_mtime})
    return sorted(out, key=lambda c: -c['mtime'])


WIN_SHELL_FOLDERS = ('My Video', 'Desktop', '{374DE290-123F-4565-9164-39C4925E467B}')   # Videos, Desktop, Downloads


def windows_folders(read=None):
    """0.14.0: where Windows really keeps your Videos, Desktop and Downloads: OneDrive often moves Desktop (and Videos)
    to C:\\Users\\<you>\\OneDrive\\..., and you can move any of them to another drive. Read from the registry (the
    "User Shell Folders" Windows itself uses); read: a stand-in for the tests."""
    if read is None:
        def read(name):
            import winreg
            key = r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                return winreg.QueryValueEx(k, name)[0]
    out = []
    for name in WIN_SHELL_FOLDERS:
        try:
            v = read(name)
        except (OSError, ImportError):
            continue
        if v:
            out.append(Path(os.path.expandvars(v)))
    return out


def export_folders(home, windows=None):
    """Where to look for an export outside the final folder, in order: Videos, Desktop, Downloads and your home folder;
    on Windows first where Windows really keeps them (OneDrive, another drive), and OneDrive's own Videos and Desktop."""
    win = os.name == 'nt' if windows is None else windows
    places = [home / 'Videos', home / 'Desktop', home / 'Downloads', home]
    if win:
        one = [Path(os.environ[k]) for k in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial') if os.environ.get(k)]
        places = windows_folders() + places[:3] + [o / sub for o in one for sub in ('Videos', 'Desktop')] + places[3:]
    seen, out = set(), []
    for p in places:
        key = os.path.normcase(str(p))
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def ready(path, wait=None):
    """(finished?, what): its size stays the same for `wait` seconds and ffprobe reads a picture and a length."""
    try:
        a = Path(path).stat().st_size
        time.sleep(STABLE_S if wait is None else wait)
        if Path(path).stat().st_size != a:
            return False, 'still being written'
    except OSError:
        return False, 'gone'
    if not _length(path):                                # (quietly: a file Resolve is still writing can't be read)
        return False, 'not readable yet (still being written?)'
    from .common import probe
    try:
        info = probe(str(path))
    except (Exception, SystemExit):
        return False, 'not readable yet (still being written?)'
    if not info.get('duration') or not info.get('codec'):
        return False, 'not readable yet (still being written?)'
    return True, info


def look(pdirs, quiet_when_none=True):
    """One line per project for Claude: an export ready, one being written, or (one project asked) none found."""
    lines = []
    for pdir, project in pdirs:
        cands = candidates(pdir, project)
        if not cands:
            if not quiet_when_none:
                info = project.get('resolve') or {}
                lines.append(f"{pdir.name}: no export found yet (looked in {info.get('final_dir') or pdir / 'final'}, then "
                             'Videos, Desktop, Downloads, home)')
            continue
        c = cands[0]
        ok, what = ready(c['path'])
        where = '' if c['where'] == 'final' else ' (NOT in the final folder: ask the owner if this is his export)'
        if ok:
            lines.append(f"{pdir.name}: an export is ready: {c['path']} ({fmt_ts(what['duration'])}, {fmt_size(c['size'])}, "
                         f"{what.get('codec')}){where}. Ask the owner: make the video to upload "
                         f"(python run.py final {pdir.name}) and then clean up?")
        else:
            lines.append(f"{pdir.name}: an export is {what}: {c['path']} ({fmt_size(c['size'])} so far){where}")
    return lines


# ---------------------------------------------------------------- the video you upload

def loudness(path):
    """(integrated LUFS, true peak dBTP) of a file's sound, or (None, None)."""
    import re
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-vn', '-af',
                        'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    i = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    p = re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS', r.stderr)
    return (float(i[-1]) if i else None), (float(p[-1]) if p and p[-1] != '-inf' else None)


def _ffmpeg(args, quiet):
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y'] + ([] if quiet else ['-stats']) + [str(a) for a in args]
    r = subprocess.run(cmd, stderr=subprocess.PIPE if quiet else None, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        die('ffmpeg failed' + (':\n' + '\n'.join((r.stderr or '').strip().splitlines()[-8:]) if quiet else ''))


def _by_another_card(write, vargs, tmp, most, lines):
    """EK-038: the upload video written by a card that isn't NVIDIA's -> True, or False: it stopped, or its file came out much too
    big (the processor does it)."""
    from . import trials
    try:
        write(vargs)
        if tmp.stat().st_size <= 1.5 * most:
            return True
        why = 'its file came out too big'
    except SystemExit:
        trials.stopped('upload', lines)
        why = 'it stopped'
    print(f'   ! the graphics card\'s encoder: {why}; the processor does it', flush=True)
    return False


def make_upload(pdir, export, info=None, quiet=False):
    """-> the upload video's path (the export itself when it needs nothing)."""
    from . import chips
    from .render import X264, finish_audio, video_encoder
    export = Path(export)
    info = info or ready(export, 0)[1]
    if not isinstance(info, dict):
        die(f'{export} is {info}')
    upload = export.with_name(f'{Path(pdir).name}-upload.mp4')
    lufs, tp = loudness(export)
    vcodec = (info.get('codec') or '').lower()
    acodec = ((info.get('audio') or [{}])[0].get('codec') or '').lower()
    mp4 = export.suffix.lower() in ('.mp4', '.m4v') and vcodec in MP4_VIDEO
    sound_ok = lufs is not None and abs(lufs - LUFS) <= LUFS_OK and (tp is None or tp <= MAX_TP)
    if mp4 and acodec == 'aac' and sound_ok:
        if not quiet:
            print(f'-> {export.name} is ready to upload as it is ({vcodec}, AAC, {lufs:.1f} LUFS)')
        return export
    dur = float(info['duration'])
    h, fps = int(info.get('height') or 1080), float(info.get('fps') or 30)
    copy_picture = vcodec in MP4_VIDEO
    cap = cap_mbps(h, fps)
    need = (os.path.getsize(export) if copy_picture else cap * 1e6 / 8 * dur) + 5e8
    free = shutil.disk_usage(export.parent).free
    if free < need:
        die(f'not enough space for the upload video: about {fmt_size(need)} needed, {fmt_size(free)} free. Free up space '
            '(python run.py cleanup <project> shows what can go) and run it again.')
    work = export.parent / f'.{Path(pdir).name}-final-work'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    try:
        if not quiet:
            print(f'-> the sound: {lufs if lufs is not None else "?"} LUFS -> {LUFS:.0f} LUFS (peaks at most {MAX_TP:.0f} dBTP) ...',
                  flush=True)
        wav = work / 'sound.wav'
        _ffmpeg(['-i', export, '-vn', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_f32le', wav], True)
        m4a = finish_audio(wav, work / 'sound.m4a', dur)
        wav.unlink(missing_ok=True)
        tmp = work / 'upload.mp4'
        if copy_picture:
            vargs = ['-c:v', 'copy']
        else:
            enc, name = video_encoder('auto', h, 'upload-video', src=export)
            gop = str(max(1, int(round(fps / 2))))             # YouTube: a closed GOP of half the frame rate
            rate = ['-maxrate', f'{cap}M', '-bufsize', f'{2 * cap}M']
            if name == 'h264_nvenc':
                vargs = [*chips.asks('nvidia', 'upload'),
                         *rate, '-spatial-aq', '1', '-temporal-aq', '1', '-bf', '2', '-g', gop, '-profile:v', 'high']
            else:
                x264 = enc if name == 'libx264' else ['fast' if a == 'medium' and h > 1200 else a for a in X264]     # (4K: as render does)
                vargs = [*x264[:4], '-crf', '18', *rate, '-g', gop, '-profile:v', 'high']
            vargs += ['-pix_fmt', 'yuv420p']
            if not quiet:
                print(f"-> the picture: {info.get('width')}x{h} {fps:.3g} fps, {vcodec} -> H.264 ({name}, at most {cap:g} "
                      f"Mbit/s); about {fmt_ts(dur / (4 if name == 'h264_nvenc' else 1))} or less ...", flush=True)
        def write(vargs):
            _ffmpeg(['-threads', '4', '-i', export, '-i', m4a, '-map', '0:v:0', '-map', '1:a:0', *vargs, '-c:a', 'copy',
                     '-movflags', '+faststart', tmp], quiet)
        # EK-038: another make's encoder, by its own quality number (it knows no "at most"); else the processor, as always
        if copy_picture or name in ('h264_nvenc', 'libx264') or not _by_another_card(
                write, [*enc, '-g', gop, '-profile:v', 'high', '-pix_fmt', 'yuv420p'], tmp, cap * 1e6 / 8 * dur, h):
            write(vargs)
        got = _length(tmp)
        if got is None or abs(got - dur) > 0.15:
            die(f'the upload video is {got} s long, your export {dur:.2f} s: something went wrong (kept in {work})')
        replace_file(tmp, upload)                       # (Windows: not while a player has the old one open)
    finally:
        if upload.exists():
            shutil.rmtree(work, ignore_errors=True)
    return upload


TOO_BIG = 1.5              # an export this many times over the rate asked for: Resolve did not take it (EK-020)


def rate_line(info, size, asked):
    """EK-020: one line when Resolve saved the MP4 much bigger than asked (settings "export_kbps"): its Deliver page did not take
    the quality. '' when it did, when nothing was asked, or for the big in-between formats (`final` makes the MP4)."""
    seconds = float(info.get('duration') or 0)
    if asked <= 0 or seconds <= 0 or (info.get('codec') or '').lower() not in MP4_VIDEO:
        return ''
    kbps = size * 8 / 1000 / seconds
    if kbps <= TOO_BIG * asked:
        return ''
    return (f'   ! your export has {kbps / 1000:.0f} Mb/s, {asked / 1000:g} were asked: Resolve did not take the quality, so the '
            f'file is {kbps / asked:.1f} times as big (the picture is fine). Next time on the Deliver page: Video > Rate '
            f'Control: a bitrate one, Bitrate: {asked} Kb/s')


def finish(pdir, file=None, quiet=False):
    pdir = Path(pdir)
    project = load_json(pdir / 'project.json', {}) or {}
    if file:
        export = Path(os.path.expanduser(file)).resolve()
        if not export.exists():
            die(f'no such file: {export}')
    else:
        cands = candidates(pdir, project)
        if not cands:
            info = project.get('resolve') or {}
            die(f"no export found (looked in {info.get('final_dir') or pdir / 'final'}, then Videos, Desktop, Downloads and "
                f'your home folder). Export it in Resolve (Deliver page), or: python run.py final {pdir.name} --file "<path>"')
        if cands[0]['where'] != 'final':
            print(f"   (found outside the final folder: {cands[0]['path']})")
        export = cands[0]['path']
    ok, info = ready(export)
    if not ok:
        die(f'{export} is {info}: wait until Resolve has finished, then run it again')
    if not quiet:
        from .handoff import export_kbps
        ln = rate_line(info, export.stat().st_size,
                       export_kbps(info.get('width') or 1920, info.get('height') or 1080, info.get('fps') or 30))
        if ln:
            print(ln)
    upload = make_upload(pdir, export, info, quiet=quiet)
    if not quiet:
        print('-> checking the finished video (loudness, peaks, black picture) ...', flush=True)
    from .qa import media_stats                         # 0.12.1: the checks qa ran on clean.mp4, on the real video now
    ms = media_stats(upload)
    lufs, tp, black = ms['lufs'], ms['peak'], ms['black']
    length = _length(upload)
    dips = [d['t'] for d in (load_json(pdir / 'timeline.json', {}) or {}).get('transitions') or []]
    odd = [(a, b) for a, b in black if not any(abs(a - t) < 1.0 for t in dips)]   # (a planned dip to black is fine)
    r = dict((load_json(pdir / 'project.json', {}) or {}).get('resolve') or {})     # 2.1.0: fresh: the checks above are slow
    r['finished'] = {'export': str(export), 'upload': str(upload), 'at': datetime.now().isoformat(timespec='seconds'),
                     'seconds': round(length or 0, 3), 'lufs': lufs, 'peak': tp,
                     'black': [[round(a, 2), round(b, 2)] for a, b in odd]}
    project = update_project(pdir, {'resolve': r})
    if not quiet:
        print(f'-> the video to upload: {upload}')
        print(f'   {fmt_ts(length or 0)}, {fmt_size(upload.stat().st_size)}, {lufs if lufs is None else round(lufs, 1)} LUFS, '
              f'peaks {tp if tp is None else round(tp, 1)} dBTP')
        from .lookfirst import lines as look_first
        for x in look_first(pdir, head='look at this before you upload: '):       # EK-041
            print(f'   {x}')
        for a, b in odd[:5]:
            print(f'   ! black picture {fmt_ts(a)}-{fmt_ts(b)}: on purpose? (a clip missing in Resolve shows black)')
        if lufs is not None and abs(lufs - LUFS) > LUFS_OK:
            print(f'   ! loudness {lufs:.1f} LUFS, not {LUFS:.0f}')
        if tp is not None and tp > MAX_TP:
            print(f'   ! peaks at {tp:.1f} dBTP (the limit is {MAX_TP:.0f})')
        if upload != export:
            print(f'   your export ({export.name}, {fmt_size(export.stat().st_size)}) can go at the clean-up')
        if settings().get('learn', True):               # 2.0.0: learn from your changes before the clean-up
            from .learn import fresh
            if fresh(pdir):
                print(f'next: what you changed in Resolve, as rules to offer (python run.py learn {pdir.name})')
            else:
                print('   EditKaro has not seen your finished timeline: in Resolve, Workspace > Scripts > EditKaro save '
                      f'my edit, then python run.py learn {pdir.name} (rules from your changes, each with your yes)')
        from .sorttitles import reminder
        if line := reminder():                                # EK-031: the clips this video brought get their shelf
            print(line)
        from .funfresh import quiet_note
        if line := quiet_note():                              # EK-041: no new memes for a month
            print(line)
        print(f'next: clean up (python run.py cleanup {pdir.name}: Claude shows what goes and asks first)')
    return upload


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--look', action='store_true', help='only say whether an export is ready (nothing is made)')
    ap.add_argument('--file', default=None, help='your export, when it is not in the final folder')
    a = ap.parse_args()
    if a.look:
        pdirs = [(project_dir(a.project), load_json(project_dir(a.project) / 'project.json', {}) or {})] if a.project \
            else waiting()
        for ln in look(pdirs, quiet_when_none=not a.project):
            print(ln)
        if not a.project:                                    # EK-044: feedback he wrote while no Claude window was open; the page's link works again
            from . import watchpage
            for ln in watchpage.reminder():
                print(ln)
            watchpage.awake()
            from . import funlook                            # EK-045: once a week, beside everything: what viewers of gaming videos write and hear now
            funlook.beside()
            from . import funcare                            # EK-054: once a week, and only while nobody edits: the shelves of film lines
            if line := funcare.tell():
                print(line)
            funcare.beside()
            from . import viewers                            # SH-004: once a day: has one of your uploaded videos enough viewers now?
            for ln in viewers.news():
                print(ln)
        return 0
    if not a.project:
        ap.error('which project?')
    finish(project_dir(a.project), a.file)
    return 0


if __name__ == '__main__':
    sys.exit(main())
