"""Step 1: start a project from your raw recording (one file, or several in recording order).

    python run.py ingest "/home/you/Videos/ramayana raw.mp4"
    python run.py ingest "part1.mp4" "part2.mp4" --name ramayana-review     # several files, in this order
    python run.py ingest "https://youtu.be/..." --name test-video           # a public video, for testing
    options: --lang auto|hinglish|en|hi   --no-transcribe   --force (start the project again)

What it does (nothing is copied or moved: your files are used where they are):
  * looks at each file (length, frame rate, size, codecs, sound tracks);
  * checks for a VARIABLE frame rate (phones often record that way, and DaVinci Resolve then drifts
    out of sync): it is noted in project.json, and `export` makes constant-frame-rate copies;
  * treats several files as one continuous recording ("recording time": part 2 starts where part 1
    ends); every word keeps its part and its time inside that part;
  * writes the sound as 16 kHz mono (audio16k.wav) for transcription; a separate microphone track is
    used when a file has one;
  * then runs `transcribe` (words with times, and sound events), unless --no-transcribe.

Writes output/<project>/project.json and audio16k.wav.
"""
import argparse
import hashlib
import subprocess
import sys
import time
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from .common import (OUTPUT, die, fmt_ts, load_json, probe, rate, rate_str, save_json, slugify)

SR = 16000
# frame rates editors use; a variable-rate phone video gets the nearest one for its timeline
STANDARD_RATES = [Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30),
                  Fraction(48), Fraction(50), Fraction(60000, 1001), Fraction(60)]
VFR_RATE_DIFF = 0.005    # r_frame_rate and avg_frame_rate differ by more than 0.5 %: the rate varies
VFR_ODD_SHARE = 0.02     # more than 2 % of frame steps more than 10 % off the usual step: the rate varies
VFR_SAMPLE_S = 10        # seconds of frame times read at the start, middle and end of a file


def is_url(s):
    return s.startswith('http://') or s.startswith('https://')


def frame_times(path, at, seconds=VFR_SAMPLE_S):
    """Presentation times of the video frames in [at, at + seconds] (sorted)."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-read_intervals',
                        f'{at:.2f}%+{seconds}', '-show_entries', 'packet=pts_time', '-of', 'csv=p=0', str(path)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = []
    for ln in r.stdout.split():
        try:
            out.append(float(ln.strip(',')))
        except ValueError:
            pass
    return sorted(out)


def vfr_check(path, info):
    """(variable?, details) for a file. Two signs, either is enough: the container's nominal and
    average frame rates differ, or the frame times (sampled at the start, middle and end) don't step
    evenly."""
    r_rate, a_rate = rate(info.get('r_frame_rate')), rate(info.get('avg_frame_rate'))
    diff = abs(float(r_rate - a_rate)) / float(r_rate) if r_rate else 0.0
    steps = []
    dur = info.get('duration') or 0
    for at in sorted({0.0, max(0.0, dur / 2 - VFR_SAMPLE_S / 2), max(0.0, dur - VFR_SAMPLE_S - 1)}):
        t = frame_times(path, at)
        steps += [b - a for a, b in zip(t, t[1:]) if b > a]
    odd = 0.0
    if len(steps) >= 10:
        import statistics
        med = statistics.median(steps)
        odd = sum(1 for s in steps if abs(s - med) > 0.10 * med) / len(steps)
    vfr = diff > VFR_RATE_DIFF or odd > VFR_ODD_SHARE
    return vfr, {'rate_diff': round(diff, 4), 'odd_steps': round(odd, 4), 'sampled_steps': len(steps)}


def timeline_rate(info, vfr):
    """The frame rate of the project's timeline: the file's own; for a variable-rate file, the standard
    rate nearest its average (that is what the constant-rate copy gets)."""
    r_rate, a_rate = rate(info.get('r_frame_rate')), rate(info.get('avg_frame_rate'))
    want = a_rate if (vfr or r_rate > 120) else r_rate
    best = min(STANDARD_RATES, key=lambda f: abs(float(f - want)))
    if abs(float(best - want)) / float(want) < 0.01:
        return best
    return Fraction(round(float(want) * 1000), 1000).limit_denominator(1001)


def download(url, pdir):
    """A public video from a link (for testing): best quality up to 1080p, into the project folder."""
    import shutil
    src = pdir / 'source'
    src.mkdir(parents=True, exist_ok=True)
    found = [p for p in src.glob('video.*') if p.suffix in ('.mp4', '.mkv', '.webm')]
    if found:
        return found[0]
    cmd = [sys.executable, '-m', 'yt_dlp', '--no-progress', '--no-playlist', '--retries', '5']
    if shutil.which('node'):
        cmd += ['--js-runtimes', 'node']
    cmd += ['-f', 'bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b',
            '--merge-output-format', 'mp4', '-o', str(src / 'video.%(ext)s'), url]
    print('-> downloading the video (max 1080p) ...', flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    found = [p for p in src.glob('video.*') if p.suffix in ('.mp4', '.mkv', '.webm')]
    if r.returncode != 0 or not found:
        die('download failed:\n' + '\n'.join((r.stderr or '').strip().splitlines()[-6:]))
    return found[0]


HDR_TRANSFER = {'smpte2084': 'HDR10 / HDR10+', 'arib-std-b67': 'HLG'}


def hdr_of(info):
    """'HLG' or 'HDR10 / HDR10+' for an HDR video (its colour transfer), else None. (0.9.0: noticed and said; a
    phone's Log footage carries no such tag, so it can't be told from the file.)"""
    return HDR_TRANSFER.get(str(info.get('color_transfer') or '').lower())


def describe(path):
    """Everything EditKaro keeps about one source file."""
    info = probe(path)
    if not info.get('width'):
        die(f'{Path(path).name} has no video track. EditKaro needs a video file (mp4, mov, mkv, ...).')
    if not info['audio']:
        die(f'{Path(path).name} has no sound. EditKaro finds retakes from what you say, so it needs the sound.')
    vfr, why = vfr_check(path, info)
    from .transcribe import mic_track
    try:
        mic = mic_track(path, info['duration'])
    except Exception:
        mic = None
    return {'path': str(Path(path).resolve()), 'name': Path(path).name, 'duration': round(info['duration'], 3),
            'width': info['width'], 'height': info['height'], 'rotation': info.get('rotation', 0),
            'codec': info.get('codec'), 'pix_fmt': info.get('pix_fmt'),
            'r_frame_rate': info.get('r_frame_rate'), 'avg_frame_rate': info.get('avg_frame_rate'),
            'fps': rate_str(timeline_rate(info, vfr)), 'vfr': vfr, 'vfr_check': why,
            'audio_codec': info['audio'][0]['codec'], 'audio_tracks': len(info['audio']),
            'sample_rate': info['audio'][0]['sample_rate'], 'mic_track': mic,
            'size': Path(path).stat().st_size, 'hdr': hdr_of(info),
            'bit_depth': 10 if '10' in str(info.get('pix_fmt') or '') else 8}


def write_audio16k(sources, dst):
    """One 16 kHz mono wav of all parts, each exactly as long as its part (padded or trimmed to the
    sample), so a time in the wav is the recording time."""
    import numpy as np
    import soundfile as sf
    tmp = dst.with_name('audio16k.tmp.wav')
    with sf.SoundFile(str(tmp), 'w', samplerate=SR, channels=1, subtype='PCM_16') as out:
        for k, src in enumerate(sources):
            want = int(round(src['duration'] * SR))
            pick = ['-map', f"0:a:{src['mic_track']}"] if src.get('mic_track') is not None else ['-map', '0:a:0']
            p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src['path'], *pick, '-vn', '-ac', '1', '-ar', str(SR),
                                  '-f', 's16le', '-'], stdout=subprocess.PIPE)
            got = 0
            while got < want:
                buf = p.stdout.read(min(want - got, SR * 30) * 2)
                if len(buf) < 2:
                    break
                x = np.frombuffer(buf[:len(buf) // 2 * 2], np.int16)
                out.write(x)
                got += len(x)
            p.stdout.close()
            p.kill()
            p.wait()
            if got < want:                                 # sound shorter than the picture: silence
                out.write(np.zeros(want - got, np.int16))
    tmp.replace(dst)
    return dst


def project_name(files, wanted):
    if wanted:
        return slugify(wanted, 50)
    first = files[0]
    return slugify(Path(first).stem if not is_url(first) else 'video', 50)


def ingest(files, name=None, force=False):
    """-> project folder. Safe to run again with the same files (nothing is redone)."""
    pdir = OUTPUT / project_name(files, name)
    old = load_json(pdir / 'project.json')
    if is_url(files[0]):
        if len(files) > 1:
            die('give one link at a time')
        files = [str(download(files[0], pdir))]
    paths = []
    for f in files:
        p = Path(f.strip().strip('"\'')).expanduser().resolve()
        if not p.exists():
            die(f'file not found: {p}\n(tip: put the path in quotes if it has spaces)')
        if p.is_dir():
            die(f'{p} is a folder. Give the path of the video file itself.')
        paths.append(str(p))
    if len(set(paths)) != len(paths):
        die('the same file is given twice')
    if old and [s['path'] for s in old.get('sources', [])] != paths and not force:
        if name:
            die(f'a project named {pdir.name} already exists with other files. Use another --name, or --force '
                'to start it again (its transcript and decisions are then made again).')
        pdir = pdir.with_name(f'{pdir.name}-{hashlib.sha1("|".join(paths).encode()).hexdigest()[:6]}')
        old = load_json(pdir / 'project.json')
    if old and [s['path'] for s in old.get('sources', [])] == paths and not force:
        print(f'-> project {pdir.name} already exists with these files')
        return pdir
    if old and force:
        # the old results belong to other files: keep them aside (never deleted), start clean
        keep = pdir / f"replaced-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        keep.mkdir()
        for f in list(pdir.iterdir()):
            if not f.name.startswith('replaced-') and f != keep:
                f.rename(keep / f.name)
        print(f'-> the earlier results of {pdir.name} are kept in {keep.name}/')
    pdir.mkdir(parents=True, exist_ok=True)
    sources, offset = [], 0.0
    for k, p in enumerate(paths):
        src = describe(p)
        src['offset'] = round(offset, 3)
        offset += src['duration']
        sources.append(src)
        tags = [f"{src['width']}x{src['height']}", f"{float(Fraction(src['fps'])):.3f} fps".replace('.000', ''),
                src['codec'] or '?', src['audio_codec'] or '?']
        if src['vfr']:
            tags.append('VARIABLE frame rate')
        if src.get('hdr'):
            tags.append(f"HDR ({src['hdr']})")
        if src['mic_track'] is not None:
            tags.append(f"microphone on track {src['mic_track'] + 1}")
        print(f"-> part {k + 1}: {src['name']}  {fmt_ts(src['duration'])}  ({', '.join(tags)})", flush=True)
    first = sources[0]
    sizes = {(s['width'], s['height']) for s in sources}
    rates = {s['fps'] for s in sources}
    if len(sizes) > 1:
        print(f'   ! the parts have different picture sizes {sorted(sizes)}: the clean video uses the first one')
    if len(rates) > 1:
        print(f'   ! the parts have different frame rates {sorted(rates)}: the timeline uses the first one, '
              'and the other parts get constant-rate copies for Resolve')
    if any(s['vfr'] for s in sources):
        print('   ! a VARIABLE frame rate (usual for phones): DaVinci Resolve can drift out of sync on it, so '
              '`export` makes constant-frame-rate copies for Resolve (on every system)')
    if any(s.get('hdr') for s in sources):
        print('   ! HDR video (' + ', '.join(sorted({s['hdr'] for s in sources if s.get('hdr')})) + '): on normal screens '
              'and on YouTube as a normal video it looks washed out or too bright. Best: record with HDR off (on the '
              'S25: Pro Video, HDR10+ off). Already recorded: in Resolve, set the timeline to Rec.709 and convert '
              'the clips (Color page: a Color Space Transform, Rec.2100 HLG or ST2084 to Rec.709); docs/resolve.md.')
    project = {
        'name': pdir.name, 'title': Path(paths[0]).stem if len(paths) == 1 else pdir.name,
        'created': datetime.now().isoformat(timespec='seconds'), 'sources': sources,
        'duration': round(offset, 3), 'fps': first['fps'], 'width': first['width'], 'height': first['height'],
        'vfr': any(s['vfr'] for s in sources), 'language': None,
    }
    save_json(pdir / 'project.json', project)
    t = time.time()
    print('-> writing the sound as 16 kHz mono for transcription ...', flush=True)
    write_audio16k(sources, pdir / 'audio16k.wav')
    print(f'   done ({time.time() - t:.0f}s)')
    return pdir


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+', help='video file(s) in recording order, or one link')
    ap.add_argument('--name', default=None, help='project name (default: the first file name)')
    ap.add_argument('--lang', default=None, help='auto (default), hinglish, en or hi')
    ap.add_argument('--no-transcribe', action='store_true', help="don't transcribe now")
    ap.add_argument('--force', action='store_true', help='start the project again with these files')
    a = ap.parse_args()
    pdir = ingest(a.files, a.name, a.force)
    if not a.no_transcribe:
        from . import transcribe
        transcribe.run(pdir, lang=a.lang)
    print(f'\nproject: {pdir.name}')
    print(f'next:    python run.py takes {pdir.name}')


if __name__ == '__main__':
    main()
