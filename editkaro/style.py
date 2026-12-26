"""Phase 2: the style card. Measures how the channels you like edit their videos, so later phases edit yours that way.

    python run.py style movie-review --add "<channel link>"   remember a reference channel (after you confirm it)
    python run.py style gaming --add "<link>"                  (EK-037) one video you like, or a file of it: as many as you want
    python run.py style movie-review --list [--videos 3]      pick each channel's latest long videos; you say OK
    python run.py style movie-review --list --best             (0.9.0) its most-viewed ones instead (of the latest 60)
    python run.py style movie-review                          download small, measure, make Claude's packets
       (Claude: one editkaro-style-analyst helper per video reads work/<id>/input.txt + sheets -> labels.json)
    python run.py style movie-review --card                   numbers + labels -> style.json + style.md; deletes the videos
    python run.py style movie-review --show                   print the card
    python run.py style movie-review --override memes.per_min=0.5 --why "fewer memes than they use"
    python run.py style movie-review --confirm                you agree the card feels right
    python run.py style movie-review --redo shots             measure again (shots | words | sounds | labels | card)

EK-037: `gaming` is measured another way and has another card (stylekinds.py): a table of lines, what EditKaro does now, what these
videos do, what would change. Nothing changes before your yes, and only the lines you say yes to:

    python run.py style gaming --confirm                      the table once more: say which lines
    python run.py style gaming --confirm 1,3,4                your yes to these lines ("all": to every one)
    python run.py style gaming --override face_times=1.7 --why "..."     another number for a line (then --confirm it)
    python run.py style gaming --override face_times --off    this line as before (--off alone: all of them)
    python run.py style gaming --compare <project> --from 3:00 --to 5:00      a stretch twice, side by side (only when you want to see it)

What is measured, per video (code, no Claude usage): every cut (shots.py); three frames per shot; the faces, and
which face is the host (the person seen across the whole video, from face fingerprints); a first guess of what each
other shot shows (vision.py: movie clip, still, poster, meme ...); text on screen; slow zooms; and from the sound:
the words with times, effects (whoosh, hit) at cuts, music under the voice and how loud. Claude then reads one
short line per shot plus contact sheets, and corrects the guesses (labels.json). The videos are analysed only,
never reused: they are deleted when the card is made; numbers, labels and small sheets stay (git-ignored).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import card as hw
from .common import ROOT, die, fmt_ts, load_json, save_json, settings

STYLES = ROOT / 'styles'
KINDS = ('talking_head', 'movie_clip', 'still', 'poster', 'meme_gif', 'text_card', 'screenshot', 'map_diagram',
         'gameplay', 'pip', 'split', 'other')
# the first sort of shots that are not the host talking: SigLIP 2 descriptions per kind
SORT = {
    'movie_clip': ['a cinematic scene from a movie', 'a frame from a film trailer', 'a scene from a tv series'],
    'still': ['a photo of an actor', 'a still photograph of a person or a place'],
    'poster': ['a movie poster with the title'],
    'meme_gif': ['an internet meme with a caption', 'a funny reaction gif'],
    'text_card': ['text on a plain background', 'a title card with big words'],
    'screenshot': ['a screenshot of a website, a tweet or a phone screen'],
    'map_diagram': ['a map', 'a diagram or a chart'],
    'gameplay': ['video game footage'],
}
STILL_MAX = 2.0           # a shot whose picture changes less than this once its zoom and pan are taken out is a
                          # still picture (photos, posters, memes: 0-1.2 measured, even zooming); footage is above 2.5
STILL_MIN_LEN = 1.3       # seconds: shorter shots are never taken for a still picture
STILL_KINDS = ('still', 'poster', 'meme_gif', 'text_card', 'screenshot', 'map_diagram')
MOVING_KINDS = ('movie_clip', 'gameplay', 'screenshot', 'meme_gif')   # not the host: never 'talking_head'
                                                    # (a person talking in a trailer is a movie clip; Claude marks a
                                                    # host shot the face check missed)
HOST_SURE = 0.10          # a host face at least this tall (share of the picture) is a sure talking-head shot
PIP_MAX = 0.10            # a host face smaller than this beside other picture: picture-in-picture
PUNCH = 0.08              # host shot to host shot, the face 8 % bigger or smaller: a punch-in (zoom cut)
# YAMNet classes (docs/research.md, section 8 and 10)
SOUND_KINDS = {'speech': [0], 'music': [132],
               'whoosh': [453, 466],                          # Whoosh/swoosh/swish, Whip
               'hit': [454, 460, 461, 462, 430, 420],         # Thump, Bang, Slap, Whack, Boom, Explosion
               'ding': [477, 476, 475, 491, 200],             # Ding, Ping, Beep, Zing, Chime
               'other': [498]}                                # "Sound effect"
EFFECTS = ('whoosh', 'hit', 'ding', 'other')
MUSIC_ON = 0.25           # YAMNet's music score at least this: music is playing
SHEET_COLS, SHEET_ROWS, TILE_W = 6, 5, 220
SAID_BEFORE, SAID_AFTER, SAID_MAX = 2.0, 1.0, 14
STEPS = ('download', 'words', 'shots', 'inputs')
# kinds the image model over-guesses win only with at least this share, per niche. On the movie-review card the
# helpers moved 23 "gameplay" / "meme" guesses of one video back to film footage (24 Nov). (Split screens are not
# guessed at all: rare, and the description matched dramatic trailer frames; Claude labels a real one.)
CLEAR = {'movie-review': {'gameplay': 0.6, 'meme_gif': 0.5}}


def pick_kind(auto, niche=None):
    """The first guess from the image model's shares (already only the still or the moving kinds)."""
    if not auto:
        return 'other'
    need = CLEAR.get(niche or '', {})
    ranked = sorted(auto, key=auto.get, reverse=True)
    return next((k for k in ranked if auto[k] >= need.get(k, 0.0)), ranked[0])


def niche_dir(niche):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', niche or ''):
        die(f'"{niche}": a niche is a short name in small letters, like movie-review')
    from . import stylekinds
    return ((stylekinds.folder() if niche in stylekinds.KINDS else None) or STYLES) / niche


def ytdlp(*args, timeout=900):
    from .youtube import run          # 1.0.0: YouTube's sign-in check handled there (a cookies file, only when asked)
    return run(*args, timeout=timeout)


# ---------------------------------------------------------------- channels and videos

def sources(nd):
    return {'channels': [], **(load_json(nd / 'sources.json', {}) or {'niche': nd.name})}


def one_video(link):
    """Is this one video (a link to it, or a file on this computer), not a channel?"""
    from .youtube import VIDEO_LINK
    return bool(VIDEO_LINK.search(link)) or '://' not in link and Path(link).is_file()


def add_video(nd, link):
    """EK-037: one video he chose himself: no rule about its age or its length. The card knows it as "video-1"; its name and its link
    stay in sources.json, on this computer only."""
    from .youtube import VIDEO_LINK
    m, src = VIDEO_LINK.search(link), sources(nd)
    if m:
        vid, row = m.group(1), {'url': f'https://www.youtube.com/watch?v={m.group(1)}'}
        r = ytdlp('--no-playlist', '--skip-download', '--print', '%(title)s\t%(duration)s\t%(channel)s', row['url'], timeout=180)
        got = ((r.stdout or '').strip().splitlines() or [''])[-1].split('\t')
        if r.returncode == 0 and len(got) == 3:
            row.update(title=got[0], channel=got[2], duration=float(got[1]) if re.fullmatch(r'[\d.]+', got[1]) else 0.0)
        else:                                           # (its link is enough: YouTube is asked again when it is measured)
            print('   ! YouTube did not say what it is called: remembered by its link')
    else:
        import hashlib
        from .common import probe
        p = Path(link).resolve()
        vid = 'file-' + hashlib.md5(str(p).encode()).hexdigest()[:10]
        row = {'file': str(p), 'title': p.stem, 'duration': float(probe(str(p))['duration'])}
    videos = src.setdefault('videos', [])
    old = next((v for v in videos if v['id'] == vid), None)
    if old:                                             # added again: it keeps its number
        old.update(row)
    else:
        taken = {v['slug'] for v in videos}
        slug = next(f'video-{i}' for i in range(1, len(taken) + 2) if f'video-{i}' not in taken)
        videos.append(old := {'slug': slug, 'id': vid, 'title': '', 'duration': 0.0, **row, 'added': datetime.date.today().isoformat()})
    save_json(nd / 'sources.json', src)
    print(f"-> remembered {old['title'] or old.get('url')}" + (f" ({fmt_ts(old['duration']).split('.')[0]})" if old['duration'] else '')
          + f" as \"{old['slug']}\"")
    return old


def add_channel(nd, url):
    r = ytdlp('--flat-playlist', '--playlist-items', '1', '--print',
              '%(playlist_channel)s\t%(playlist_channel_id)s\t%(playlist_uploader_id)s', url.rstrip('/') + '/videos',
              timeout=180)
    line = (r.stdout or '').strip().splitlines()
    if r.returncode != 0 or not line:
        die('could not read that channel:\n' + '\n'.join((r.stderr or '').strip().splitlines()[-3:]))
    name, cid, handle = (line[0].split('\t') + ['', '', ''])[:3]
    src = sources(nd)
    link = f'https://www.youtube.com/{handle}' if handle.startswith('@') else url
    slug = channel_slug(src, name, link)
    src['channels'] = [c for c in src['channels'] if c['slug'] != slug] + [
        {'slug': slug, 'name': name, 'url': link, 'confirmed': datetime.date.today().isoformat(), 'videos': []}]
    save_json(nd / 'sources.json', src)
    print(f'-> remembered {name} ({link}) as "{slug}"')


def channel_slug(src, name, link):
    """The channel's short name in the style card: channel-1, channel-2, ... (1.0.0: the card is on GitHub, so it
    never carries other creators' names; which channel is which stays in sources.json, on this computer only).
    A channel added again keeps its number."""
    same = next((c for c in src['channels'] if c.get('url') == link or c.get('name') == name), None)
    if same:
        return same['slug']
    taken = {c['slug'] for c in src['channels']}
    return next(f'channel-{i}' for i in range(1, len(taken) + 2) if f'channel-{i}' not in taken)


def latest_videos(url, n, look=20):
    """The channel's latest n long videos (over 5 minutes; no Shorts, no live streams): [{id, title, duration}]."""
    r = ytdlp('--flat-playlist', '--playlist-items', f'1:{look}', '--print',
              '%(id)s\t%(title)s\t%(duration)s\t%(live_status)s', url.rstrip('/') + '/videos', timeout=300)
    out = []
    for ln in (r.stdout or '').splitlines():
        vid, title, dur, live = (ln.split('\t') + ['', '', '', ''])[:4]
        try:
            dur = float(dur)
        except ValueError:
            continue
        if dur > 300 and live in ('not_live', 'NA', '', 'None', 'was_live'):
            out.append({'id': vid, 'title': title, 'duration': dur})
        if len(out) >= n:
            break
    return out


BEST_LOOK = 60           # --best: the channel's latest 60 long videos are looked at ...


def best_videos(url, n, look=BEST_LOOK, listing=None):
    """... and the n with the most views for their channel (each with its views and how many times the channel's
    middle video that is): the outliers, the edits that worked best. [{id, title, duration, views, ratio}]"""
    if listing is None:
        r = ytdlp('--flat-playlist', '--playlist-items', f'1:{look}', '--print',
                  '%(id)s\t%(title)s\t%(duration)s\t%(live_status)s\t%(view_count)s', url.rstrip('/') + '/videos',
                  timeout=600)
        listing = r.stdout or ''
    rows = []
    for ln in listing.splitlines():
        vid, title, dur, live, views = (ln.split('\t') + [''] * 5)[:5]
        try:
            dur, views = float(dur), int(float(views))
        except ValueError:
            continue
        if dur > 300 and live in ('not_live', 'NA', '', 'None', 'was_live'):
            rows.append({'id': vid, 'title': title, 'duration': dur, 'views': views})
    if not rows:
        return []
    mid = sorted(r['views'] for r in rows)[len(rows) // 2] or 1
    for r in rows:
        r['ratio'] = round(r['views'] / mid, 1)
    return sorted(rows, key=lambda r: r['views'], reverse=True)[:n]


def pick_videos(nd, n, best=False):
    src = sources(nd)
    for v in src.get('videos') or []:                   # EK-037: the ones he chose himself
        print(f"{v['slug']}: {v['title'][:70] or v.get('url')}  {fmt_ts(v['duration']).split('.')[0]}")
    if src.get('videos') and not src['channels']:
        print(f"-> {len(src['videos'])} video(s); run without --list to measure.")
        return
    if not src['channels']:
        die('no reference channel yet: --add "<channel link>" first (after the owner confirms it)')
    for c in src['channels']:
        if best and c.get('pick') != 'best':            # the most-viewed instead of the latest (the old list is kept)
            got = best_videos(c['url'], n)
            if got:
                c['videos_latest'] = c.get('videos') or []
                c['videos'], c['pick'] = got, 'best'
        elif not best and c.get('pick') == 'best':      # the way back: the latest again
            c['videos'], c['pick'] = c.pop('videos_latest', []) or [], 'latest'
        if len(c.get('videos') or []) < n and c.get('pick') != 'best':
            got = latest_videos(c['url'], n)
            have = {v['id'] for v in c.get('videos') or []}
            c['videos'] = (c.get('videos') or []) + [v for v in got if v['id'] not in have][:n - len(c.get('videos') or [])]
        print(f"{c['name']} ({c['url']})" + (' — the most-viewed of its latest long videos' if c.get('pick') == 'best' else ''))
        for v in c['videos']:
            extra = f"  {v['views']:,} views ({v['ratio']}x its middle video)" if 'views' in v else ''
            print(f"   {v['id']}  {fmt_ts(v['duration']).split('.')[0]:>8}  {v['title'][:70]}{extra}")
    save_json(nd / 'sources.json', src)
    total = sum(v['duration'] for c in src['channels'] for v in c['videos'])
    print(f'-> {sum(len(c["videos"]) for c in src["channels"])} videos, {total / 60:.0f} minutes. '
          'Not a review? remove it from sources.json; then run without --list to measure.')


def all_videos(src):
    """[(the channel it is from, video)]; a video he chose alone counts as a channel of its own ("video-1")."""
    return [(c, v) for c in src['channels'] for v in c.get('videos') or []] + \
           [({'slug': v['slug'], 'name': v['slug']}, v) for v in src.get('videos') or []]


# ---------------------------------------------------------------- one video: download and words

def download(wd, vid, lines=480):
    video, wav = wd / f'video_{lines}p.mp4', wd / 'audio16k.wav'
    if not video.exists():
        print(f'   downloading {vid} ({lines}p) ...', flush=True)
        tmp = wd / 'dl'
        tmp.mkdir(parents=True, exist_ok=True)
        from .youtube import patiently
        with patiently():                                  # EK-017: refused by YouTube: its rest, then asked again
            r = ytdlp('-f', f'bv*[height<={lines}][vcodec^=avc1]+ba[ext=m4a]/b[height<={lines}][vcodec^=avc1]/bv*[height<={lines}]+ba/b',
                      '--merge-output-format', 'mp4', '-o', str(tmp / 'v.%(ext)s'),
                      f'https://www.youtube.com/watch?v={vid}', timeout=1800)
        got = sorted(tmp.glob('v.*'))
        if r.returncode != 0 or not got:
            print('   ! download failed: ' + ' '.join((r.stderr or '').strip().splitlines()[-2:]))
            return False
        from .common import probe
        if (probe(str(got[0])).get('codec') or '') != 'h264':      # OpenCV can't read every codec (AV1)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(got[0]), '-c:v', 'libx264', '-preset', 'veryfast',
                            '-crf', '23', '-c:a', 'aac', str(video)], check=True)
        else:
            got[0].replace(video)
        shutil.rmtree(tmp, ignore_errors=True)
    if not wav.exists():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vn', '-ac', '1', '-ar', '16000', str(wav)],
                       check=True)
    return True


def words_step(wd):
    """words.json, in a separate process so the speech model's GPU memory is freed after each video."""
    if (wd / 'words.json').exists():
        return True
    r = subprocess.run([sys.executable, '-m', 'editkaro.style', '--transcribe-one', str(wd)], cwd=ROOT)
    return r.returncode == 0 and (wd / 'words.json').exists()


def transcribe_one(wd):
    from .transcribe import transcribe
    cfg = settings()
    words, lang, model, device = transcribe(wd / 'audio16k.wav', cfg.get('model', 'auto'), cfg.get('language', 'auto'),
                                            cfg.get('device', 'auto'))
    save_json(wd / 'words.json', {'language': lang, 'model': model, 'words': words})
    print(f'   {len(words)} words ({lang}, {model} on {device})')


# ---------------------------------------------------------------- one video: shots and sounds

SFX_JUMP = 12.0           # an effect: the non-voice sound jumps at least this many dB above the second before ...
SFX_FLOOR = -50.0         # ... is loud enough to hear (dBFS) ...
SFX_DECAY = 6.0           # ... and dies away again (this many dB down 1.2-2.4 s later: film sound that keeps
                          # playing after a cut to the trailer is not an effect). Measured on a reference channel's voice
                          # with 5 real effects mixed in 3 dB under it: the effects stood 10-40 dB above (24 Nov)
FRAME = 0.05
SPLIT_NEEDS_GB = 9.0      # the separation model's working memory: 6.4 GB on 30 s of sound, about 8.4 GB on
                          # one-minute pieces (measured 24 Nov; fewer threads or 16-bit weights didn't lower it)
SPLIT_PIECE = 30.0        # seconds of sound separated at a time (memory doesn't grow with the length)
OVERLAP = 1.0             # ... overlapping this much, crossfaded


def split_voice(wd, quiet=False):
    """(voice wav, rest wav) for a measured video, separated in its own process (its model keeps about 6.4 GB while
    loaded; a separate process gives it all back before the next video), or None."""
    voice, rest = wd / 'voice16k.wav', wd / 'rest16k.wav'
    if voice.exists() and rest.exists():
        return voice, rest
    if not settings().get('separate_voice', False):
        return None
    try:
        import demucs_onnx  # noqa: F401
    except ImportError:
        return None
    free = free_memory_gb()
    if free is not None and free < SPLIT_NEEDS_GB:
        print(f'   ! only {free:.1f} GB of memory free; the voice separation needs about {SPLIT_NEEDS_GB:.0f} GB: '
              'effects are not measured this time (close other programs and run  --redo sounds)')
        return None
    r = subprocess.run([sys.executable, '-m', 'editkaro.style', '--split-one', str(wd)], cwd=ROOT)
    return (voice, rest) if r.returncode == 0 and voice.exists() and rest.exists() else None


def _split_here(wd, quiet=False):
    """voice16k.wav and rest16k.wav (everything but the voice: music, effects, film sound) next to audio16k.wav,
    split by Demucs (htdemucs, MIT, ONNX on the processor; demucs-onnx, about 300 MB downloaded once). None when
    it can't be had: the sound measures then fall back to the plain mix, where effects can't be heard."""
    voice, rest = wd / 'voice16k.wav', wd / 'rest16k.wav'
    if voice.exists() and rest.exists():
        return voice, rest
    try:
        import demucs_onnx
        import soundfile as sf
    except ImportError:
        return None
    from .vision import MODELS_DIR
    if not quiet:
        print('   separating the voice from music and effects (Demucs) ...', flush=True)
    t = time.time()
    x, sr = sf.read(str(wd / 'audio16k.wav'), dtype='float32')
    # one minute at a time (the whole sound at once needed about 5 GB for 9 minutes: too much for 14 GB), the
    # pieces overlapping by OVERLAP seconds and crossfaded
    step, ov = int(SPLIT_PIECE * sr), int(OVERLAP * sr)
    v = np.zeros(len(x), np.float32)
    tmp = wd / '.split-piece.wav'
    try:
        for a in range(0, len(x), step):
            lo, hi = max(0, a - ov), min(len(x), a + step + ov)
            sf.write(str(tmp), x[lo:hi], sr)
            hw.used('voice-split', False)
            out = demucs_onnx.separate(str(tmp), model='htdemucs', stems=['vocals'], providers='cpu',
                                       progress=False, cache_dir=str(MODELS_DIR / 'demucs'))
            piece = out['vocals']
            piece = piece.mean(axis=0) if piece.ndim == 2 and piece.shape[0] <= 2 else (piece.mean(axis=1) if piece.ndim == 2 else piece)
            piece = piece[:hi - lo].astype(np.float32)
            w = np.ones(len(piece), np.float32)
            if lo > 0:                                  # fade in over the overlap; the piece before fades out
                n = min(2 * ov, len(w))
                w[:n] = np.linspace(0, 1, n)
                v[lo:lo + n] *= np.linspace(1, 0, n)
            v[lo:lo + len(piece)] += piece * w
            if not quiet and (a // step) % 5 == 4:
                print(f'   ... {min(len(x), a + step) / sr / 60:.0f} of {len(x) / sr / 60:.0f} min', flush=True)
    except Exception as e:
        print(f'   ! the voice could not be separated ({type(e).__name__}): effects are not measured')
        return None
    finally:
        tmp.unlink(missing_ok=True)
    sf.write(str(voice), v, sr)
    sf.write(str(rest), (x - v).astype('float32'), sr)
    if not quiet:
        print(f'   separated in {time.time() - t:.0f}s')
    return voice, rest


def free_memory_gb(kernel32=None):
    """Memory free for a new job (Linux: MemAvailable; Windows: the available physical memory, 0.14.0), or None where it
    can't be read. kernel32: a stand-in for the tests."""
    if os.name == 'nt' or kernel32 is not None:
        return _windows_free_gb(kernel32)
    try:
        for ln in Path('/proc/meminfo').read_text(encoding='utf-8').splitlines():
            if ln.startswith('MemAvailable:'):
                return int(ln.split()[1]) / 1e6
    except OSError:
        return None
    return None


def _windows_free_gb(kernel32=None):
    """GlobalMemoryStatusEx's available physical memory, in GB (what Task Manager calls "Available")."""
    import ctypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                    ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong),
                    ('ullAvailPageFile', ctypes.c_ulonglong), ('ullTotalVirtual', ctypes.c_ulonglong),
                    ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
    try:
        k32 = kernel32 or ctypes.windll.kernel32
        st = MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not k32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return None
        return st.ullAvailPhys / 1e9
    except Exception:
        return None


def level_db(wav, frame=FRAME):
    import soundfile as sf
    x, sr = sf.read(str(wav), dtype='float32')
    n = int(frame * sr)
    k = len(x) // n
    if not k:
        return np.zeros(0)
    return 20 * np.log10(np.sqrt(np.mean(x[:k * n].reshape(k, n) ** 2, axis=1)) + 1e-9)


def _med(db, a, b):
    a, b = max(0, a), min(len(db), b)
    return float(np.median(db[a:b])) if b > a else None


def burst_at(db, c, frame=FRAME):
    """(an effect starts around second c, its peak time) in the non-voice level db."""
    i0, i1 = int((c - 0.2) / frame), int((c + 0.6) / frame) + 1
    if i0 < 0 or i1 > len(db):
        return False, None
    j = i0 + int(np.argmax(db[i0:i1]))
    before = _med(db, int((c - 2.5) / frame), int((c - 0.4) / frame))
    after = _med(db, int((c + 1.2) / frame), int((c + 2.4) / frame))
    ok = (before is not None and after is not None and db[j] >= SFX_FLOOR and db[j] - before >= SFX_JUMP
          and db[j] - after >= SFX_DECAY)
    return ok, round((j + 0.5) * frame, 2)


def bursts(db, frame=FRAME):
    """Every effect in the non-voice level db: [peak seconds], at least 0.5 s apart."""
    out, i, w = [], int(2.5 / frame), int(0.3 / frame)        # (the first 2.5 s have no "before" to compare)
    while i < len(db):
        lo = max(0, i - w)
        if db[i] >= SFX_FLOOR and db[i] == db[lo:i + w + 1].max():
            ok, at = burst_at(db, i * frame + 0.1, frame)
            if ok and (not out or at - out[-1] >= 0.5):
                out.append(at)
                i += int(0.5 / frame)
                continue
        i += 1
    return out


def sound_measures(wav, words, shots_list, duration, split=None):
    """Effects at the cuts, effects per minute, music under the voice and how loud it is. With the voice split
    off (split = (voice wav, rest wav)) effects and music are found in the rest; without it, from the mix, where
    effects under a voice can't be heard (they are then left unmeasured)."""
    from .sound import YAMNET_WIN, class_scores
    ws = sorted((w['s'], w['e']) for w in words)
    if not split:
        times, sc = class_scores(wav, SOUND_KINDS)
        if times is None:
            return None, [None] * len(shots_list)
        music = sc['music'] >= MUSIC_ON
        under = _music_under(times, music, ws)
        return ({'music_under_speech': under, 'music_below_voice_db': music_level(wav, ws, times, music),
                 'music_changes_per_10_min': _changes(times, music, duration), 'effects_per_min': None,
                 'measured_by': 'yamnet on the mix (effects under a voice cannot be heard: not measured)'},
                [None] * len(shots_list))
    voice, rest = split
    rdb, vdb = level_db(rest), level_db(voice)
    times, sc = class_scores(rest, SOUND_KINDS)
    if times is None:
        return None, [None] * len(shots_list)

    def kind_at(t):                             # the effect classes over the windows that hold the peak
        idx = np.where((times <= t) & (times + YAMNET_WIN >= t))[0]
        if not len(idx):
            return 'other'
        best = max(EFFECTS, key=lambda k: float(sc[k][idx].max()))
        return best if sc[best][idx].max() >= 0.05 else 'other'
    events = bursts(rdb)
    at_start = []
    for a, _ in shots_list:                     # an effect at a cut peaks from 0.6 s before it to 0.8 s after
        near = [e for e in events if a - 0.6 <= e <= a + 0.8]
        at_start.append({'kind': kind_at(near[0]), 'at': near[0]} if near and a > 0.5 else None)
    music = (sc['music'] >= MUSIC_ON) & (np.interp(times + YAMNET_WIN / 2, (np.arange(len(rdb)) + 0.5) * FRAME, rdb) >= SFX_FLOOR)
    under = _music_under(times, music, ws)
    # how loud the music is against the voice: during words, while music plays
    t = (np.arange(min(len(rdb), len(vdb))) + 0.5) * FRAME
    inside = np.zeros(len(t), bool)
    for s, e in ws:
        inside[int(s / FRAME):int(e / FRAME) + 1] = True
    mon = np.interp(t, times + YAMNET_WIN / 2, music.astype(float)) >= 0.5
    sel = inside & mon
    level = round(float(np.median(rdb[:len(t)][sel] - vdb[:len(t)][sel])), 1) if sel.sum() >= 40 else None
    return ({'music_under_speech': under, 'music_below_voice_db': level,
             'music_changes_per_10_min': _changes(times, music, duration),
             'effects_per_min': round(len(events) / max(duration, 1) * 60, 2), 'effects_at': events[:400],
             'measured_by': 'voice split off (Demucs), then level jumps and YAMNet on the rest'}, at_start)


def _music_under(times, music, ws):
    """Of the moments inside words, the share with music playing."""
    from .sound import YAMNET_WIN
    centres = times + YAMNET_WIN / 2
    starts = np.array([s for s, _ in ws]) if ws else np.zeros(0)
    in_word = np.zeros(len(times), bool)
    for i, c in enumerate(centres):
        k = np.searchsorted(starts, c) - 1
        in_word[i] = k >= 0 and ws[k][0] <= c <= ws[k][1]
    return round(float(music[in_word].mean()), 3) if in_word.any() else 0.0


def _changes(times, music, duration):
    """Music stretches (4 s or longer, gaps under 2 s joined) per 10 minutes."""
    spans, run_start = [], None
    for t, m in zip(times, music):
        if m and run_start is None:
            run_start = t
        elif not m and run_start is not None:
            spans.append((run_start, t))
            run_start = None
    if run_start is not None:
        spans.append((run_start, float(times[-1])))
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] <= 2.0:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return round(len([x for x in merged if x[1] - x[0] >= 4.0]) / max(duration, 1) * 600, 2)


def music_level(wav, ws, times, music, frame=0.05):
    """How much quieter the music is than the voice (dB): loudness in the gaps between words where music plays,
    against loudness during words. An estimate; None when there are too few such gaps."""
    import soundfile as sf
    x, sr = sf.read(str(wav), dtype='float32')
    n = int(frame * sr)
    if len(x) < n * 10:
        return None
    rms = np.sqrt(np.mean(x[:len(x) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    t = (np.arange(len(db)) + 0.5) * frame
    inside = np.zeros(len(db), bool)
    for s, e in ws:
        inside[int(s / frame):int(e / frame) + 1] = True
    # gaps: away from words by 0.08 s, at least 0.35 s long, with music playing then
    near = np.convolve(inside.astype(int), np.ones(5, int), mode='same') > 0
    gap = ~near
    mi = np.interp(t, times + 0.48, music.astype(float)) >= 0.5 if len(times) else np.zeros(len(t), bool)
    runs, k = np.zeros(len(t), bool), 0
    while k < len(t):
        if gap[k]:
            j = k
            while j < len(t) and gap[j]:
                j += 1
            if (j - k) * frame >= 0.35:
                runs[k:j] = True
            k = j
        else:
            k += 1
    g = db[runs & mi]
    v = db[inside]
    if len(g) < 40 or len(v) < 40:
        return None
    return round(float(np.median(g) - np.median(v)), 1)


def measure(wd, vid, slug):
    """shots.json for one downloaded video (and thumbnails for the sheets)."""
    import cv2
    from . import shots as shotlib, vision
    from .common import imwrite, probe
    video = wd / 'video_480p.mp4'
    info = probe(str(video))
    duration = info['duration']
    t0 = time.time()
    print('   finding the cuts ...', flush=True)
    found, fps = shotlib.detect(video)
    found = [s for s in found if s[1] - s[0] > 0.01]
    print(f'   {len(found)} shots; reading their frames ...', flush=True)
    thumbs = wd / 'thumbs'
    thumbs.mkdir(exist_ok=True)
    rows, mids = [], []
    for i, first, mid, last in shotlib.shot_frames(video, found, width=854):
        a, b = found[i]
        fs = vision.faces(mid)
        prints = [(j, vision.fingerprint(mid, f)) for j, f in enumerate(fs[:3]) if f[2] >= 0.06]
        area, txt, boxes = vision.read_text(mid)
        mo = shotlib.motion(first, last, max(0.05, b - a - 2 * shotlib.EDGE))
        rows.append({'i': i, 'start': a, 'end': b,
                     'faces': [[round(f[0], 3), round(f[1], 3), round(f[2], 3)] for f in fs[:4]],
                     'prints': prints, 'text': {'area': area, 'words': txt[:120], 'boxes': boxes[:6]},
                     'motion': {k: mo[k] for k in ('scale', 'zoom_per_s', 'pan', 'ok', 'change', 'residual')}})
        mids.append(cv2.resize(mid, (224, 224), interpolation=cv2.INTER_AREA))
        imwrite(thumbs / f'S{i:04d}.jpg', shotlib.thumb(mid, TILE_W), [cv2.IMWRITE_JPEG_QUALITY, 82])
        if i and i % 200 == 0:
            print(f'   ... {i}/{len(found)} shots', flush=True)
    print('   sorting the pictures (SigLIP 2) ...', flush=True)
    sorts = vision.scores(vision.image_prints(mids), SORT) if mids else []
    # the host: the face group seen across the whole video, with the most screen time
    flat, owner = [], []
    for k, r in enumerate(rows):
        for j, p in r['prints']:
            if p is not None:
                flat.append(p)
                owner.append((k, j))
    gids = vision.groups(flat)
    group_of = {}                                   # shot -> {group: face number}
    for (k, j), g in zip(owner, gids):
        group_of.setdefault(k, {}).setdefault(g, j)
    host = vision.host_group([(rows[k]['start'], rows[k]['end'] - rows[k]['start'], g) for k, gs in group_of.items()
                              for g in gs], duration)
    words = (load_json(wd / 'words.json', {}) or {}).get('words', [])
    sounds, at_start = sound_measures(wd / 'audio16k.wav', words, found, duration, split_voice(wd))
    # watermarks: text seen in many shots (the channel's logo or handle) is not a pop-up
    seen = {}
    for r in rows:
        for w in set(re.findall(r'[A-Za-z0-9@]{3,}', r['text']['words'].upper())):
            seen[w] = seen.get(w, 0) + 1
    marks = {w for w, n in seen.items() if n >= max(8, 0.3 * len(rows))}
    out_shots, prev_host = [], None
    for k, r in enumerate(rows):
        gs = group_of.get(k, {})
        is_host = host is not None and host in gs
        size = r['faces'][gs[host]][2] if is_host else 0.0
        res = r['motion'].get('residual')
        # very short footage barely changes either: under STILL_MIN_LEN a shot counts as footage (the helpers
        # moved such "stills" back to movie_clip in 3 of 5 videos, 24 Nov); freeze frames are held 2-15 s
        still = res is not None and res <= STILL_MAX and r['end'] - r['start'] >= STILL_MIN_LEN
        allowed = STILL_KINDS if still else MOVING_KINDS
        auto = sorts[k] if sorts else {}
        if auto:                                    # the image model only chooses among still or moving kinds
            tot = sum(auto[x] for x in allowed) or 1.0
            auto = {x: round(auto[x] / tot, 3) for x in allowed}
        if is_host and size >= HOST_SURE:
            kind, sure = 'talking_head', True
        elif is_host:
            kind, sure = 'pip', False
        else:
            kind = pick_kind(auto, wd.parent.parent.name)
            sure = False
        words_txt = ' '.join(w for w in r['text']['words'].split() if not set(re.findall(r'[A-Za-z0-9@]{3,}', w.upper())) & marks)
        punch = None
        if kind == 'talking_head' and prev_host is not None and prev_host[0] == k - 1 and prev_host[1] > 0:
            ratio = size / prev_host[1]
            if abs(ratio - 1) >= PUNCH:
                punch = round(ratio, 3)
        if kind == 'talking_head':
            prev_host = (k, size)
        out_shots.append({
            'i': k, 'start': r['start'], 'end': r['end'], 'transition': 'cut',
            'face': {'host': is_host, 'size': round(size, 3),
                     'center': r['faces'][0][:2] if r['faces'] else None, 'faces': len(r['faces'])},
            'auto': {kk: v for kk, v in sorted(auto.items(), key=lambda kv: -kv[1])[:3]},
            'kind_auto': kind, 'sure': sure, 'picture': 'still' if still else 'moving',
            'text': {'area': r['text']['area'], 'words': words_txt},
            'motion': r['motion'], 'punch_in': punch,
            'sfx_at_start': at_start[k] if at_start else None})
    doc = {'video': vid, 'channel': slug, 'duration': round(duration, 3), 'fps': round(fps, 3),
           'host_found': host is not None, 'watermarks': sorted(marks)[:12], 'shots': out_shots, 'audio': sounds,
           'seconds': round(time.time() - t0, 1)}
    # numbers from the models can be numpy types: plain numbers in the file
    doc = json.loads(json.dumps(doc, default=lambda o: o.item() if hasattr(o, 'item') else str(o)))
    save_json(wd / 'shots.json', doc)
    host_share = sum(s['end'] - s['start'] for s in out_shots if s['kind_auto'] == 'talking_head') / max(duration, 1)
    print(f"   measured in {doc['seconds']:.0f}s: host {'found' if host is not None else 'NOT found'}, "
          f'talking head {host_share:.0%} of the time')
    return doc


# ---------------------------------------------------------------- one video: Claude's packet

def likely_names(words):
    """Word positions that are likely names: capitalised words that don't start a sentence (or English words
    inside Hindi letters)."""
    from .common import has_devanagari
    out, start = set(), True
    hindi = sum(has_devanagari(w['w']) for w in words) > len(words) / 3
    for k, w in enumerate(words):
        t = w['w'].strip('.,!?"\'()')
        if t and ((t[0].isupper() and not start and t.lower() not in ('i', 'a', 'the')) or
                  (hindi and t.isascii() and t[:1].isalpha() and len(t) > 2)):
            out.add(k)
        start = w['w'].rstrip('"\')').endswith(('.', '?', '!', '।'))
    return out


def said_near(words, starts, names, a):
    k0 = int(np.searchsorted(starts, a - SAID_BEFORE))
    k1 = int(np.searchsorted(starts, a + SAID_AFTER))
    ks = list(range(k0, k1))[-SAID_MAX:]
    if not ks:
        return '-'
    return '...' + ' '.join(f"[{words[k]['w']}]" if k in names else words[k]['w'] for k in ks) + '...'


def inputs(wd, title):
    """input.txt and the contact sheets Claude reads (non-host shots, and one sheet of 12 host shots)."""
    import cv2
    from .common import imread, imwrite
    doc = load_json(wd / 'shots.json')
    changed = False
    for s in doc['shots']:                     # (files measured before 24 Nov: a non-host shot is never 'talking_head')
        if not s['face']['host'] and ({'talking_head', 'split'} & set(s['auto']) or s['kind_auto'] in ('talking_head', 'split')):
            auto = {k: v for k, v in s['auto'].items() if k not in ('talking_head', 'split')}
            tot = sum(auto.values()) or 1.0
            s['auto'] = {k: round(v / tot, 3) for k, v in auto.items()}
            changed = True
        if not s['face']['host'] and s['kind_auto'] != pick_kind(s['auto'], wd.parent.parent.name):
            s['kind_auto'] = pick_kind(s['auto'], wd.parent.parent.name)
            changed = True
    if changed:
        save_json(wd / 'shots.json', doc)
    words = (load_json(wd / 'words.json', {}) or {}).get('words', [])
    starts = np.array([w['s'] for w in words]) if words else np.zeros(0)
    names = likely_names(words)
    shots_ = doc['shots']
    host = [s for s in shots_ if s['sure']]
    show = [s for s in shots_ if not s['sure']]
    sheets = wd / 'sheets'
    shutil.rmtree(sheets, ignore_errors=True)
    sheets.mkdir()
    per = SHEET_COLS * SHEET_ROWS
    lens = [s['end'] - s['start'] for s in shots_]
    lines = [f'VIDEO {doc["video"]} "{title}" {fmt_ts(doc["duration"]).split(".")[0]}, {len(shots_)} shots '
             f'(median {float(np.median(lens)) if lens else 0:.1f} s), channel {doc["channel"]}',
             f'HOST (sure, not on the sheets): {len(host)} shots, '
             f'{sum(s["end"] - s["start"] for s in host) / max(doc["duration"], 1):.0%} of the time; sheet H shows '
             f'{min(12, len(host))} of them' if doc['host_found'] else 'HOST: not found (no face seen across the video)']
    if doc.get('watermarks'):
        lines.append('WATERMARK text (left out below): ' + ', '.join(doc['watermarks']))

    def tile(s):
        img = imread(wd / 'thumbs' / f"S{s['i']:04d}.jpg")
        if img is None:
            img = np.zeros((124, TILE_W, 3), np.uint8)
        img = cv2.resize(img, (TILE_W, 124))
        bar = np.zeros((18, TILE_W, 3), np.uint8)
        cv2.putText(bar, f"S{s['i']} {fmt_ts(s['start']).split('.')[0]}", (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                    (0, 255, 255), 1)
        return np.vstack([bar, img])

    def sheet(items, name):
        cells = [tile(s) for s in items]
        while len(cells) % SHEET_COLS:
            cells.append(np.zeros_like(cells[0]))
        rows_ = [np.hstack(cells[k:k + SHEET_COLS]) for k in range(0, len(cells), SHEET_COLS)]
        imwrite(sheets / name, np.vstack(rows_), [cv2.IMWRITE_JPEG_QUALITY, 80])

    if host:
        step = max(1, len(host) // 12)
        sheet(host[::step][:12], 'sheet-H.jpg')
    for n, k in enumerate(range(0, len(show), per), 1):
        chunk = show[k:k + per]
        sheet(chunk, f'sheet-{n:02d}.jpg')
        lines.append(f'SHEET {n} (shots {chunk[0]["i"]}-{chunk[-1]["i"]}): sheets/sheet-{n:02d}.jpg')
        for s in chunk:
            auto = ' / '.join(f'{kk} {v:.2f}'.replace('0.', '.') for kk, v in list(s['auto'].items())[:2]) or '-'
            txt = f'"{s["text"]["words"][:40]}"' if s['text']['words'] else '-'
            extra = ' still picture' if s.get('picture') == 'still' else ' moving'
            extra += ' HOST-small' if s['face']['host'] else ''
            extra += f" zoom {s['motion']['zoom_per_s']:+.2f}/s" if s['motion'].get('ok') and abs(s['motion']['zoom_per_s']) >= 0.01 else ''
            extra += f" sfx {s['sfx_at_start']['kind']}" if s.get('sfx_at_start') else ''
            lines.append(f"S{s['i']} {fmt_ts(s['start'])}-{fmt_ts(s['end'])} {s['end'] - s['start']:.1f}s "
                         f"auto {s['kind_auto']} ({auto}){extra}  text {txt}  said {said_near(words, starts, names, s['start'])}")
    (wd / 'input.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return len(show), len(list(sheets.glob('sheet-[0-9]*.jpg')))


# ---------------------------------------------------------------- the steps for all videos

def redo_sounds(wd):
    """Measure the sound again (effects, music) for a video already measured, keeping its pictures and words."""
    doc = load_json(wd / 'shots.json')
    if not doc or not (wd / 'audio16k.wav').exists():
        return False
    words = (load_json(wd / 'words.json', {}) or {}).get('words', [])
    found = [(s['start'], s['end']) for s in doc['shots']]
    audio, at_start = sound_measures(wd / 'audio16k.wav', words, found, doc['duration'], split_voice(wd))
    doc['audio'] = audio
    for s, a in zip(doc['shots'], at_start):
        s['sfx_at_start'] = a
    save_json(wd / 'shots.json', json.loads(json.dumps(doc, default=lambda o: o.item() if hasattr(o, 'item') else str(o))))
    eff = (audio or {}).get('effects_per_min')
    print(f"   sounds: {eff if eff is not None else '?'} effects a minute, music under the voice "
          f"{(audio or {}).get('music_under_speech', 0):.0%}, music {(audio or {}).get('music_below_voice_db')} dB")
    return True


def done(wd, step):
    return {'download': (wd / 'video_480p.mp4').exists() or (wd / 'shots.json').exists(),
            'words': (wd / 'words.json').exists(), 'shots': (wd / 'shots.json').exists(),
            'inputs': (wd / 'input.txt').exists()}[step]


def measure_all(nd, redo=None):
    src = sources(nd)
    vids = all_videos(src)
    if not vids:
        die('no videos picked yet: run with --list first')
    for n, (c, v) in enumerate(vids, 1):
        wd = nd / 'work' / v['id']
        wd.mkdir(parents=True, exist_ok=True)
        if redo == 'sounds':
            print(f'-> {n}/{len(vids)} {c["name"]}: {v["title"][:70]}', flush=True)
            if redo_sounds(wd):
                inputs(wd, v['title'])
            else:
                print('   (not measured yet, or its sound was already deleted with --card)')
            continue
        if redo == 'words':
            (wd / 'words.json').unlink(missing_ok=True)
        if redo in ('words', 'shots'):
            (wd / 'shots.json').unlink(missing_ok=True)
            (wd / 'input.txt').unlink(missing_ok=True)
        print(f'-> {n}/{len(vids)} {c["name"]}: {v["title"][:70]}', flush=True)
        if done(wd, 'inputs'):
            print('   already measured')
            continue
        if not done(wd, 'shots') and not download(wd, v['id']):
            continue
        if not words_step(wd):
            print('   ! words failed; skipped')
            continue
        if not done(wd, 'shots'):
            measure(wd, v['id'], c['slug'])
        shown, sheets = inputs(wd, v['title'])
        print(f'   Claude\'s packet: {shown} shots on {sheets} sheet(s): {wd / "input.txt"}')
    todo = [nd / 'work' / v['id'] for _, v in vids if (nd / 'work' / v['id'] / 'input.txt').exists()
            and not (nd / 'work' / v['id'] / 'labels.json').exists()]
    if todo:
        print('next: one editkaro-style-analyst helper per video (at most 3 at a time), prompt e.g.\n'
              f'   "Packet: {todo[0] / "input.txt"}"   ({len(todo)} to do), then  python run.py style {nd.name} --card')


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == '--transcribe-one':
        transcribe_one(Path(sys.argv[2]))
        return
    if len(sys.argv) >= 3 and sys.argv[1] == '--split-one':
        sys.exit(0 if _split_here(Path(sys.argv[2])) else 1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('niche')
    ap.add_argument('--add', metavar='LINK', help='remember a reference channel (only after the owner confirmed it), or one video, or a file of one')
    ap.add_argument('--list', action='store_true', help="pick each channel's latest long videos")
    ap.add_argument('--videos', type=int, default=3, help='videos per channel (default 3)')
    ap.add_argument('--best', action='store_true', help="--list: each channel's most-viewed long videos (of its latest "
                    f"{BEST_LOOK}) instead of its latest; --list without it goes back to the latest")
    ap.add_argument('--card', action='store_true', help='make style.json and style.md; delete the downloads')
    ap.add_argument('--show', action='store_true')
    ap.add_argument('--override', metavar='FIELD=VALUE')
    ap.add_argument('--off', action='store_true', help='(gaming) with --override LINE: this line as before; alone: all of them')
    ap.add_argument('--why', default='')
    ap.add_argument('--confirm', nargs='?', const='', metavar='LINES', help='you agree; (gaming) with the lines you say yes to: 1,3,4 or all')
    ap.add_argument('--redo', choices=['shots', 'words', 'sounds', 'labels', 'card'])
    ap.add_argument('--compare', metavar='PROJECT', help='(gaming) a stretch of this project twice, side by side: as it is, and with the card')
    ap.add_argument('--from', dest='start', metavar='TIME', help='--compare: from here in the clean video (3:00)')
    ap.add_argument('--to', dest='end', metavar='TIME')
    ap.add_argument('--keep-videos', action='store_true', help='--card: keep the downloaded videos')
    a = ap.parse_args()
    nd = niche_dir(a.niche)
    from . import stylecard, stylekinds
    if a.add:
        (add_video if one_video(a.add) else add_channel)(nd, a.add)
    elif a.list:
        pick_videos(nd, a.videos, best=a.best)
    elif a.niche in stylekinds.KINDS and settings().get('style_by_kind', True):
        stylekinds.run(nd, a)                      # EK-037: another kind of video, another card
    elif a.show:                                   # (also writes style.md again: after the habits are summed up)
        text = stylecard.render_md(stylecard.load(nd))
        (nd / 'style.md').write_text(text, encoding='utf-8')
        print(text)
    elif a.override:
        stylecard.override(nd, a.override, a.why)
    elif a.confirm is not None:
        stylecard.confirm(nd)
    elif a.card or a.redo in ('card', 'labels'):
        if a.redo == 'labels':
            for wd in (nd / 'work').glob('*'):
                (wd / 'labels.json').unlink(missing_ok=True)
            print('labels removed: run the style-analyst helpers again, then --card')
            return
        stylecard.make(nd, keep_videos=a.keep_videos)
    else:
        measure_all(nd, redo=a.redo)


if __name__ == '__main__':
    main()
