"""Step 1: start a project from your raw recording (one file, or several in recording order).

    python run.py ingest "/home/you/Videos/ramayana raw.mp4"
    python run.py ingest "part1.mp4" "part2.mp4" --name ramayana-review     # several files, in this order
    python run.py ingest "https://youtu.be/..." --name test-video           # a public video, for testing
    python run.py ingest "<link or file>" --from 1:02:00 --to 1:07:00       # only that piece of a long stream (EK-028)
    python run.py ingest "voice.wav"                                        # only your voice: a documentary (EK-032)
    options: --lang auto|hinglish|en|hi   --no-transcribe   --force (start the project again)   --vertical (a voice alone: 9:16)

What it does (nothing is copied or moved: your files are used where they are):
  * looks at each file (length, frame rate, size, codecs, sound tracks);
  * checks for a VARIABLE frame rate (phones often record that way, and DaVinci Resolve then drifts
    out of sync): it is noted in project.json, and `export` makes constant-frame-rate copies;
  * treats several files as one continuous recording ("recording time": part 2 starts where part 1
    ends); every word keeps its part and its time inside that part;
  * writes the sound as 16 kHz mono (audio16k.wav) for transcription; a separate microphone track is
    used when a file has one;
  * then runs `transcribe` (words with times, and sound events), unless --no-transcribe;
  * says when the recording is a game with your webcam in it (EK-028: gamecam.py);
  * takes a sound file too (EK-032: voiceonly.py): your voice, unchanged, under a plain dark video of the same length, and
    the pictures you see are all B-roll.

A piece (--from, --to): of a link only that piece is fetched, of a file on your computer only that piece is edited
(nothing is copied). Times shown to you stay the stream's own: "1:03:20 in your 2:31:00 stream".

Writes output/<project>/project.json and audio16k.wav.
"""
import argparse
import hashlib
import re
import subprocess
import time
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from . import modes
from .common import (OUTPUT, clock, die, fmt_ts, load_json, own_clock, own_video, probe, rate, rate_str, save_json, slugify)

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


def piece_of(length, a, b, what='the video'):
    """EK-028: --from/--to against the whole length (None: not known) -> (start, end) in seconds."""
    a = max(0.0, a or 0.0)
    if length and a >= length:
        die(f'--from {own_clock(a)} is after the end of {what} ({own_clock(length)} long)')
    b = (length or 0.0) if b is None else (min(b, length) if length else b)
    if b <= a:
        die('the end (--to) must come after the start (--from)')
    return a, b


def download(url, pdir, piece=None):
    """A public video from a link: best quality up to 1080p, into the project folder. piece (EK-028): (start, end), only
    that much is fetched, as it is (nothing is made smaller again)."""
    src = pdir / 'source'
    src.mkdir(parents=True, exist_ok=True)
    name = 'video' if not piece else 'video-' + '-to-'.join(own_clock(t).replace(':', '.') for t in piece)

    def got():
        return [p for p in src.iterdir() if p.stem == name and p.suffix in ('.mp4', '.mkv', '.webm')]
    if got():
        return got()[0]
    from .youtube import problem, run
    print('-> downloading ' + (f'{own_clock(piece[0])} to {own_clock(piece[1])} of the video' if piece else 'the video')
          + ' (max 1080p) ...', flush=True)
    only = ['--download-sections', f'*{piece[0]:.2f}-{piece[1]:.2f}'] if piece else []
    if not piece and re.search(r'twitch\.tv/|kick\.com/', url):       # EK-030: a whole stream comes in thousands of small pieces
        only += ['-N', '6']
    r = run('--no-playlist', '-f', 'bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b',
            *only, '--merge-output-format', 'mp4', '-o', str(src / f'{name}.%(ext)s'), url, timeout=None, tell=False)
    if r.returncode != 0 or not got():
        die('download failed:\n' + problem(r.stderr, r.cookies_file))
    return got()[0]


def link_length(url):
    """How long the whole video behind a link is (seconds), or None."""
    from .youtube import run
    r = run('--no-playlist', '--skip-download', '--print', '%(duration)s', url, timeout=120, tell=False)
    try:
        return float((r.stdout or '').strip().splitlines()[-1])
    except (IndexError, ValueError):
        return None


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
            own = src.get('sound') or src['path']           # EK-029: "sound": the better sound of two recordings, as long as this one
            pick = ['-map', f"0:a:{src['mic_track']}"] if src.get('mic_track') is not None and own == src['path'] else ['-map', '0:a:0']
            seek = ['-ss', f"{src['in']:.6f}"] if src.get('in') else []     # 1.1.0: a part that is a stretch of its file
            seek += ['-t', f'{want / SR + 0.05:.3f}'] if src.get('file_duration') else []       # (EK-036: ... and not read on after it)
            p = subprocess.Popen(['ffmpeg', '-v', 'error', *seek, '-i', own, *pick, '-vn', '-ac', '1', '-ar', str(SR),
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


def same_recording(old, paths, piece):
    """Is this project about these files (and, EK-028, about this piece of them)?"""
    asked = ((old or {}).get('together') or {}).get('asked')
    if asked:                                           # EK-036: two recordings in parts: the first side's files as given
        return asked[0] == paths and not piece
    srcs = (old or {}).get('sources') or []
    if [s.get('voice_file') or s['path'] for s in srcs] != paths:
        return False
    return not piece or (abs(float(srcs[0].get('in') or 0.0) - piece[0]) < 0.5
                         and abs(float(srcs[0]['duration']) - (piece[1] - piece[0])) < 0.5)


def ingest(files, name=None, force=False, start=None, end=None, vertical=False):
    """-> project folder. Safe to run again with the same files (nothing is redone). start, end (EK-028): only this piece
    of the one link or file, in its own seconds."""
    pdir = OUTPUT / project_name(files, name)
    old = load_json(pdir / 'project.json')
    piece, stream = None, None
    if (start is not None or end is not None) and len(files) > 1:
        die('--from and --to work with one link or file at a time')
    if is_url(files[0]):
        if len(files) > 1:
            die('give one link at a time')
        if start is not None or end is not None:
            length = link_length(files[0])
            if length is None and end is None:
                die('the length of that video is not known: give the end too (--to 1:07:00)')
            stream = {'stream_at': 0.0, 'stream_s': length}
            a, b = piece_of(length, start, end)
            stream['stream_at'] = a
            files = [str(download(files[0], pdir, (a, b)))]
        else:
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
    if not stream and (start is not None or end is not None):
        piece = piece_of(probe(paths[0]).get('duration'), start, end, Path(paths[0]).name)
    if old and not same_recording(old, paths, piece) and not force:
        if name:
            die(f'a project named {pdir.name} already exists with other files. Use another --name, or --force '
                'to start it again (its transcript and decisions are then made again).')
        key = '|'.join(paths) + (f'|{piece[0]:.1f}-{piece[1]:.1f}' if piece else '')
        pdir = pdir.with_name(f'{pdir.name}-{hashlib.sha1(key.encode()).hexdigest()[:6]}')
        old = load_json(pdir / 'project.json')
    if old and same_recording(old, paths, piece) and not force:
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
    from . import voiceonly                             # EK-032: a sound file is his voice under a plain dark picture
    looks = [probe(p) for p in paths]
    shape = next(((i['width'], i['height'], timeline_rate(i, False)) for i in looks if i.get('width')), None)
    size, fps = ((shape[0], shape[1]), shape[2]) if shape else ((1080, 1920) if vertical else None, None)
    for k, p in enumerate(paths):
        p, voice = voiceonly.recording(p, looks[k], pdir, size, fps)
        src = {**describe(p), **voice}
        if piece:                                       # a stretch of the file, as `move` makes them (1.1.0)
            src.update(file_duration=src['duration'], duration=round(piece[1] - piece[0], 3))
            src['in'] = round(piece[0], 3)
        if stream:
            src.update({k: v for k, v in stream.items() if v})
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
        if piece or stream:
            at = piece[0] if piece else src.get('stream_at', 0.0)
            print(f"   the piece {own_clock(at)} to {own_clock(at + src['duration'])} of "
                  f"{own_video([src], src)}; times are shown as in the whole", flush=True)
    only_voice, said = voiceonly.ingest_note(sources)
    for ln in said:
        print(ln, flush=True)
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
        'vfr': any(s['vfr'] for s in sources), 'language': None, 'mode': modes.first(),
        **({'voice_only': True, 'genre': 'documentary'} if only_voice else {}),
    }
    save_json(pdir / 'project.json', project)
    t = time.time()
    print('-> writing the sound as 16 kHz mono for transcription ...', flush=True)
    write_audio16k(sources, pdir / 'audio16k.wav')
    print(f'   done ({time.time() - t:.0f}s)')
    return pdir


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+', help='video (or sound) file(s) in recording order, or one link')
    ap.add_argument('--name', default=None, help='project name (default: the first file name)')
    ap.add_argument('--lang', default=None, help='auto (default), hinglish, en or hi')
    ap.add_argument('--from', dest='start', default=None, help='only a piece of a long stream: where it starts (1:02:00)')
    ap.add_argument('--to', dest='end', default=None, help='... and where it ends (1:07:00)')
    ap.add_argument('--vertical', action='store_true', help='only a voice (a sound file): a vertical video, 1080 x 1920')
    ap.add_argument('--no-transcribe', action='store_true', help="don't transcribe now")
    ap.add_argument('--force', action='store_true', help='start the project again with these files')
    ap.add_argument('--autopilot', action='store_true', help='he said "autopilot": no questions on the way (EK-042)')
    ap.add_argument('--mode', default=None, help='his word for this video: basic, standard or advanced (EK-048; default: settings "mode")')
    a = ap.parse_args()
    if a.mode and not modes.clean(a.mode):
        die(f'"{a.mode}" is no mode: {", ".join(modes.NAMES)} (or off)')
    from .edits import parse_time
    pdir = ingest(a.files, a.name, a.force, *(parse_time(t) if t else None for t in (a.start, a.end)), vertical=a.vertical)
    clock(project=str(pdir.resolve()))
    if a.autopilot:
        from .common import update_project
        update_project(pdir, {'autopilot': True})
    if a.mode:
        modes.choose(pdir, a.mode)
    if not a.no_transcribe:
        from . import transcribe
        transcribe.run(pdir, lang=a.lang)
    if not (load_json(pdir / 'project.json', {}) or {}).get('voice_only'):      # (EK-032: a voice alone is no game)
        from .gamecam import after_ingest
        after_ingest(pdir)
    print(f'\nproject: {pdir.name}')
    if said := modes.line(pdir):
        print(f'tell him: {said}')
    print(f'next:    python run.py takes {pdir.name}')


if __name__ == '__main__':
    main()
