"""Step 6: the files for DaVinci Resolve, where you finish the edit.

    python run.py export <project>                 resolve/timeline.otio, timeline.xml and removed.otio
    python run.py export <project> --estimate      how big the edit copies would be, for each quality
    python run.py export <project> --make-copies   make the edit copies first (Linux; asks nothing more)
      options: --codec dnxhr_lb|dnxhr_sq|dnxhr_hq|prores_proxy|prores_lt|prores_422   --used-only
               --originals (point the timeline at your original files, even on Linux)

What you get in output/<project>/resolve/:
  timeline.otio    the clean timeline (OpenTimelineIO). In Resolve: File > Import > Timeline.
  timeline.xml     the same timeline as Final Cut Pro 7 XML (the other way in, if one gives trouble).
  removed.otio     a second timeline with every piece that was cut, in order, so you can drag one back.
  edit.setting/.json everything for the one-click build in Resolve: Workspace > Scripts > EditKaro (a Lua script,
                   put in Resolve's Scripts folder, Utility: every page): zooms and side pictures set in the
                   Inspector, every track and marker. The surest way in once Phase 4 has added zooms.
  media/           edit copies (Linux only, see below).
Every removal and every unsure decision is a marker (red = removed, yellow = unsure, please check).

EDIT COPIES. The free DaVinci Resolve on Linux can't read normal phone and camera files (H.264/H.265
picture, AAC sound). So on Linux EditKaro makes "edit copies": the same video in a format Resolve
reads everywhere (DNxHR or ProRes picture, PCM sound, in .mov, at a constant frame rate). They are BIG
(see --estimate), so they are made only when you ask (--make-copies). A lower quality is fine for
editing, but if you render the final video from Resolve on Linux, the copy's quality is the final
quality. On Windows and macOS no copies are needed. A recording with a VARIABLE frame rate gets
constant-frame-rate copies on every system (Resolve drifts out of sync on variable rates).
--used-only copies only the kept parts (plus 2 s around each): much smaller, but a removed take can
then not be brought back in Resolve without the full copy (removed.otio then points at the originals).
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import escape

from .common import (die, ffmpeg, fmt_size, fmt_ts, load_json, project_dir, rate, replace_file, safe_name, save_json,
                     settings)

# the edit-copy formats: ffmpeg settings, and what they are good for (docs/resolve.md)
CODECS = {
    'dnxhr_lb': (['-c:v', 'dnxhd', '-profile:v', 'dnxhr_lb', '-pix_fmt', 'yuv422p'], 'DNxHR LB: smallest; fine for editing'),
    'dnxhr_sq': (['-c:v', 'dnxhd', '-profile:v', 'dnxhr_sq', '-pix_fmt', 'yuv422p'], 'DNxHR SQ: good; YouTube quality'),
    'dnxhr_hq': (['-c:v', 'dnxhd', '-profile:v', 'dnxhr_hq', '-pix_fmt', 'yuv422p'], 'DNxHR HQ: very high'),
    'prores_proxy': (['-c:v', 'prores_ks', '-profile:v', '0', '-pix_fmt', 'yuv422p10le'], 'ProRes Proxy: smallest ProRes'),
    'prores_lt': (['-c:v', 'prores_ks', '-profile:v', '1', '-pix_fmt', 'yuv422p10le'], 'ProRes LT: good'),
    'prores_422': (['-c:v', 'prores_ks', '-profile:v', '2', '-pix_fmt', 'yuv422p10le'], 'ProRes 422: very high'),
}
HANDLE_S = 2.0            # --used-only: seconds kept around each kept piece (room to move a cut in Resolve)
COPY_THREADS = 4          # 0.10.1: a 4K 60 fps copy with all 12 threads held 4.3 GB of pictures (the owner's laptop ran out
                          # of memory); 4 threads: 1.9 GB, just as fast (the DNxHR encoder sets the pace)
SAMPLE_S = 4.0            # --estimate: seconds of your video encoded to measure each format's size
PATH_STYLE = 'url'        # how media paths are written in timeline.otio: 'url' = file:///... with spaces and Hindi
                          # letters %-encoded (the form tested to come online in Resolve 21.1, research.md),
                          # or 'path' (plain; EDITKARO_OTIO_PATHS=plain tries it if Resolve shows clips offline)


# ---------------------------------------------------------------- edit copies

def copies_wanted(project, cfg, originals=False):
    """(needed?, why) for this system and recording."""
    if originals:
        return False, 'you asked for the original files'
    want = str(cfg.get('resolve_copies', 'auto')).lower()
    if any(s.get('vfr') for s in project['sources']):
        return True, 'the recording has a variable frame rate (Resolve drifts out of sync on it)'
    if len({s['fps'] for s in project['sources'] if not s.get('side')}) > 1:        # (EK-036: not a stretch of the screen alone)
        return True, 'the parts have different frame rates'
    if want in ('yes', 'true', 'on'):
        return True, 'settings.json "resolve_copies": "yes"'
    if want in ('no', 'false', 'off'):
        return False, 'settings.json "resolve_copies": "no"'
    if sys.platform.startswith('linux'):
        return True, "the free DaVinci Resolve on Linux can't read H.264/H.265 picture or AAC sound"
    return False, 'Windows / macOS: Resolve reads your files directly'


def copy_path(pdir, media_id, m, codec, used_only):
    """Where a file's edit copy goes. A B-roll piece's name gets its folder too: two trailers can each have a
    "piece-66.3-71.4", and they must not share one copy. A recording in several parts (1.1.0, `move`): a copy of
    only the kept parts is made per part (each keeps other stretches)."""
    src = Path(m['path'])
    stem = src.stem if m.get('kind') in (None, 'raw') else f'{src.parent.name}-{src.stem}'
    if used_only and m.get('shared_file'):
        stem += f'.{media_id}'
    return pdir / 'resolve' / 'media' / f"{stem}.{codec}{'.used' if used_only else ''}.mov"


def reattach_copies(pdir, timeline, codec, used_only):
    """Full edit copies made before are found again (`broll --place` lays the B-roll anew and forgets them): the
    same name, newer than its source. Kept-parts copies are left to make_copies (they carry a map)."""
    changed = False
    for mid, m in timeline['media'].items():
        if not needs_copy(m) or (m.get('edit_copy') and os.path.exists(m['edit_copy'])):
            continue
        if used_only and m.get('kind') in (None, 'raw'):
            continue
        dst = copy_path(pdir, mid, m, codec, False)
        if dst.exists() and os.path.exists(m['path']) and dst.stat().st_mtime >= os.path.getmtime(m['path']):
            m['edit_copy'], m['edit_copy_codec'], m['edit_copy_map'] = str(dst), codec, None
            changed = True
    if changed:
        save_json(pdir / 'timeline.json', timeline)
    return changed


def used_spans(timeline, media_id, duration):
    """--used-only: the kept stretches of one file with HANDLE_S around them, merged."""
    spans = []
    if timeline['media'].get(media_id, {}).get('kind') not in (None, 'raw'):   # B-roll pieces: whole (they're short)
        return [[0.0, duration]]
    for it in timeline['tracks']['V1']:
        if it['media'] != media_id:
            continue
        a, b = max(0.0, it['src_in'] - HANDLE_S), min(duration, it['src_out'] + HANDLE_S)
        if spans and a <= spans[-1][1] + 2 * HANDLE_S:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    return spans


def encode_copy(src, dst, codec, fps, t0=None, dur=None, frames=None, sound=None):
    """One edit copy (or one stretch of it): intraframe picture, PCM 48 kHz sound, constant frame rate.
    sound: another file to take the sound from, from the same second (0.10.0: the cleaned voice)."""
    args = CODECS[codec][0]
    seek = ['-ss', f'{t0:.6f}'] if t0 is not None else []
    length = ['-t', f'{dur:.6f}'] if dur is not None else []
    nfr = ['-frames:v', str(frames)] if frames else []
    other = sound and str(sound) != str(src)
    ins = ['-i', str(src)] + ([*seek, *length, '-i', str(sound)] if other else [])
    # (a cleaned voice is float and may peak over full scale where clipped peaks were repaired: a limiter, as the
    # render's mix has, so the 16-bit copy doesn't clip them again; 0.14.1: latency=1 takes its 5 ms look-ahead back
    # out, so the voice isn't 5 ms behind the lips)
    amap = (['-map', '1:a:0', '-ac', '2', '-af', 'alimiter=limit=0.97:level=false:latency=1'] if other
            else ['-map', '0:a?'])
    r = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-threads', str(COPY_THREADS), *seek, *length, *ins,
                        '-map', '0:v:0', *amap, '-vf', f'fps={fps.numerator}/{fps.denominator}', *nfr,
                        *args, '-threads', str(COPY_THREADS), '-c:a', 'pcm_s16le', '-ar', '48000', '-fps_mode', 'cfr', '-shortest', str(dst)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        die('edit copy failed:\n' + '\n'.join(r.stderr.strip().splitlines()[-10:]))


def estimate(timeline, codec, used_only=False, work=None):
    """Bytes the edit copies of this timeline would take: SAMPLE_S seconds of the middle of each file
    are encoded and measured, then scaled to the length copied."""
    total = 0
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    fps = rate(timeline['fps'])
    for mid, m in timeline['media'].items():
        if not needs_copy(m):
            continue
        sample = work / f'sample-{mid}-{codec}.mov'
        take = min(SAMPLE_S, m['duration'])
        encode_copy(m['path'], sample, codec, fps, t0=max(0.0, m['duration'] / 2 - take / 2), dur=take)
        per_s = sample.stat().st_size / take
        sample.unlink(missing_ok=True)
        length = sum(b - a for a, b in used_spans(timeline, mid, m['duration'])) if used_only else m['duration']
        total += per_s * length
    return int(total)


def make_copies(pdir, timeline, codec, used_only):
    """Edit copies of every file the timeline uses, one at a time (a heavy job). Fills media.edit_copy."""
    fps = rate(timeline['fps'])
    all_used_only = used_only
    for mid, m in timeline['media'].items():
        if not needs_copy(m):
            continue
        used_only = all_used_only and m.get('kind') in (None, 'raw')
        dst = copy_path(pdir, mid, m, codec, used_only)
        dst.parent.mkdir(parents=True, exist_ok=True)
        from .voice import sound_of
        sound = sound_of(pdir, m)                           # 0.10.0: the cleaned voice, when it has one
        sound_sig = f"{sound}-{int(os.path.getmtime(sound))}" if sound != m['path'] else None
        if dst.exists() and m.get('edit_copy') == str(dst) and m.get('edit_copy_sound') != sound_sig:
            print(f'   {dst.name}: its voice was cleaned since: making it again')
        elif dst.exists() and m.get('edit_copy') == str(dst):
            # a full copy holds everything; a kept-parts copy only what was kept when it was made: after a
            # `keep`, a piece may lie outside it, and then the copy is made again
            pieces = [it for it in timeline['tracks']['V1'] if it['media'] == mid]
            if not used_only or all(copy_time(m, it['src_in']) is not None and copy_time(m, it['src_out']) is not None
                                    for it in pieces):
                print(f'   {dst.name} is already there')
                continue
            print(f'   {dst.name} lacks a piece that was brought back: making it again')
        t = time.time()
        print(f"-> edit copy of {Path(m['path']).name} ({codec}{', kept parts only' if used_only else ''}) ...", flush=True)
        tmp = dst.with_name(dst.stem + '.tmp.mov')
        if used_only:
            spans = used_spans(timeline, mid, m['duration'])
            work = dst.parent / f'.{dst.stem}-parts'
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir()
            listing, cmap, at = [], [], 0
            for k, (a, b) in enumerate(spans):
                fa, fb = int(round(Fraction(a).limit_denominator(100000) * fps)), int(round(Fraction(b).limit_denominator(100000) * fps))
                a, b = float(fa / fps), float(fb / fps)
                piece = work / f'p{k:04d}.mov'
                encode_copy(m['path'], piece, codec, fps, t0=a, dur=b - a, frames=fb - fa, sound=sound)
                listing.append(f"file '{piece.name}'\n")
                cmap.append([round(a, 6), round(b, 6), round(float(Fraction(at) / fps), 6)])
                at += fb - fa
                print(f'   {k + 1}/{len(spans)} stretches', flush=True) if (k + 1) % 20 == 0 else None
            (work / 'list.txt').write_text(''.join(listing), encoding='utf-8')
            ffmpeg('-f', 'concat', '-safe', '0', '-i', work / 'list.txt', '-c', 'copy', tmp)
            shutil.rmtree(work, ignore_errors=True)
            m['edit_copy_map'] = cmap
        else:
            encode_copy(m['path'], tmp, codec, fps, sound=sound)
            m['edit_copy_map'] = None
        replace_file(tmp, dst)                          # (Windows: not while Resolve plays the old copy)
        m['edit_copy'] = str(dst)
        m['edit_copy_codec'] = codec
        m['edit_copy_sound'] = sound_sig
        print(f'   {dst.name}: {fmt_size(dst.stat().st_size)} ({time.time() - t:.0f}s)', flush=True)
    save_json(pdir / 'timeline.json', timeline)


def copy_time(m, t):
    """A time in the original file -> the same moment in a --used-only edit copy."""
    for a, b, c in m.get('edit_copy_map') or []:
        if a - 1e-6 <= t <= b + 1e-6:
            return c + (t - a)
    return None


# ---------------------------------------------------------------- where each clip points

def media_for(timeline, item, use_copies):
    """(path, start seconds, end seconds, fps, duration) of what a timeline item should point at."""
    m = timeline['media'][item['media']]
    if use_copies and m.get('edit_copy') and os.path.exists(m['edit_copy']):
        fps = rate(timeline['fps'])
        if m.get('edit_copy_map'):
            a, b = copy_time(m, item['src_in']), copy_time(m, item['src_out'])
            if a is not None and b is not None:
                last = m['edit_copy_map'][-1]
                return m['edit_copy'], a, b, fps, last[2] + (last[1] - last[0])
        else:
            return m['edit_copy'], item['src_in'], item['src_out'], fps, m['duration']
    if m.get('kind') == 'still' or not m.get('fps'):            # a picture (Phase 3): as long as it is used
        return m['path'], item['src_in'], item['src_out'], rate(timeline['fps']), max(item['src_out'], 1.0)
    return m['path'], item['src_in'], item['src_out'], rate(m['fps']), m['duration']


def picture_for(timeline, item, use_copies):
    """1.1.5: what a talking clip's picture (V1) points at: its recording's blurred copy (`blur`: the background
    blurred, you sharp) when that holds this stretch, else media_for. Its sound (A1) keeps media_for (or the cleaned
    voice): the voice never changes with the picture."""
    m = timeline['media'][item['media']]
    pic = item.get('picture')                          # the teaser look: this clip in black and white (teaser.with_look)
    if pic:
        at = max(0.0, float(item['src_in']) - float(pic['from']))
        return pic['path'], at, at + float(item['src_out']) - float(item['src_in']), rate(pic['fps']), pic['duration']
    if m.get('blur_copy') and os.path.exists(m['blur_copy']):
        from .bgblur import blur_time
        got = blur_time(m, item['src_in'], item['src_out'])
        if got:
            last = m['blur_copy_map'][-1]
            return m['blur_copy'], got[0], got[1], rate(timeline['fps']), last[2] + (last[1] - last[0])
    return media_for(timeline, item, use_copies)


def needs_copy(m):
    """Pictures (JPG/PNG) and sound files need no edit copy; every video file does (Linux). Phase 4's own files
    are made in a format Resolve reads; only the outro (your file) gets a copy."""
    if m.get('polish') and m.get('kind') != 'outro':
        return False
    return m.get('kind') not in ('still', 'audio') and bool(m.get('fps'))


def voice_of(timeline, item, use_copies, voices):
    """0.14.0: the cleaned voice a clip's sound comes from in Resolve, or None. Only where the clip points at your
    original recording (Windows and Mac read it directly, or --originals): an edit copy carries the cleaned voice
    inside it already (Linux)."""
    wav = (voices or {}).get(item.get('media'))
    if not wav:
        return None
    path = media_for(timeline, item, use_copies)[0]
    return wav if path == timeline['media'][item['media']]['path'] else None


def jump_zoom(timeline, k):
    """0.12.1: the jump zoom in Resolve too (it was drawn only into clean.mp4, and with Resolve first a saved video is
    rare): on an edit without Phase 4's zooms, every other piece 8 % closer (settings "jump_zoom_scale"), centred as
    render centres it (a little above the middle), set in the Inspector, where you can change or remove it.
    settings "jump_zoom_resolve": false = plain cuts in Resolve (before 0.12.1)."""
    if timeline.get('zooms') is not None or k % 2 == 0 or timeline.get('gaming') or timeline.get('voice_only'):    # EK-028, EK-032: nothing zooms by itself
        return None
    cfg = settings()                                        # (last: it is asked for every piece, and reads files)
    if not cfg.get('jump_zoom', True) or not cfg.get('jump_zoom_resolve', True):
        return None
    from .render import ZOOM_Y
    s = float(cfg.get('jump_zoom_scale', 1.08))
    return {'scale': s, 'cx': 0.5, 'cy': round(((s - 1) * ZOOM_Y + 0.5) / s, 4)} if s > 1.0 else None


def v1_pieces(timeline):
    """V1 for the Resolve files: each clip cut where a Phase 4 zoom starts or ends, with its zoom (without Phase 4:
    the jump zoom on every other piece, 0.12.1), and (1.1.3) where Phase 4 turns your voice down or up ("voice": the
    piece's volume, gain_db, changed by that much); the outro last."""
    fps = rate(timeline['fps'])
    zooms = timeline.get('zooms') or []
    levels = timeline.get('voice_levels') or []
    out = []
    for k, it in enumerate(timeline['tracks']['V1']):
        a, b = it['rec_f'], it['rec_f'] + it['len_f']
        edges = sorted({a, b} | {z[k] for z in zooms for k in ('f0', 'f1') if a < z[k] < b}
                       | {v[k] for v in levels for k in ('f0', 'f1') if a < v[k] < b})
        for x, y in zip(edges, edges[1:]):
            z = next((z for z in zooms if z['f0'] <= x and y <= z['f1'] and z['scale'] > 1.0), None)
            piece = dict(it, rec_f=x, len_f=y - x, src_in=round(it['src_in'] + float(Fraction(x - a) / fps), 6),
                         src_out=it['src_out'] if y == b else round(it['src_in'] + float(Fraction(y - a) / fps), 6))
            piece['zoom'] = {'scale': z['scale'], 'cx': z['cx'], 'cy': z['cy']} if z else jump_zoom(timeline, k)
            db = sum(v['db'] for v in levels if v['f0'] <= x and y <= v['f1'])
            if db:
                piece['gain_db'] = round(float(it.get('gain_db') or 0) + db, 2)
            out.append(piece)
    end = timeline['frames']
    h = timeline.get('hold')                            # 1.1.4: the last frame held, before the outro
    if h:
        out.append({'media': h['media'], 'src_in': h['src_in'], 'src_out': h['src_out'], 'rec_f': end,
                    'len_f': h['len_f'], 'name': 'freeze', 'zoom': None, 'hold': True})
        end += h['len_f']
    o = timeline.get('outro')
    if o:
        out.append({'media': o['media'], 'src_in': o['src_in'], 'src_out': o['src_out'], 'rec_f': end,
                    'len_f': o['len_f'], 'name': 'outro', 'zoom': None, 'outro': True})
    return out


def end_frames(timeline):
    """1.1.4: frames after the clean video's last one: the last frame held ("hold_end"), then the outro."""
    return ((timeline.get('hold') or {}).get('len_f') or 0) + ((timeline.get('outro') or {}).get('len_f') or 0)


def total_frames(timeline):
    return timeline['frames'] + end_frames(timeline)


def has_sound(m):
    if m.get('kind') in ('still', 'hold'):              # (1.1.4: the held last frame is silent)
        return False
    if m.get('kind') == 'outro':
        r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index',
                            '-of', 'csv=p=0', m['path']],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        return bool(r.stdout.strip())
    return True


def frames(t, fps):
    return int(round(Fraction(t).limit_denominator(100000) * fps))


def _url_path(p, windows=None):
    """(server, path with "/") of a resolved path. Windows (0.14.0): C:\\Users\\... -> ('', 'C:/Users/...'); a network
    share \\\\server\\share\\... (Windows also turns a mapped drive like Z: into one) -> ('server', '/share/...');
    Windows' long-path prefix \\\\?\\ dropped."""
    win = os.name == 'nt' if windows is None else windows
    p = str(p)
    if not win:
        return '', p
    p = p.replace('\\', '/')
    if p.startswith('//?/'):
        p = p[4:]
        if p[:4].upper() == 'UNC/':
            p = '//' + p[4:]
    if p.startswith('//'):
        server, _, rest = p[2:].partition('/')
        return server, '/' + rest
    return '', p


def file_url(path, windows=None):
    """file:///... with spaces and Hindi letters %-encoded: file:///home/..., file:///C:/Users/... on Windows,
    file://server/share/... for a network share (the same as Python's Path.as_uri, which is going away)."""
    return 'file://' + _url_rest(*_url_path(path, windows))


def _url_rest(server, p):
    """What follows "file://": the server (a network share) or nothing, then the path %-encoded; a Windows drive
    letter keeps its ":" (C:/...)."""
    if server:
        return urllib.parse.quote(server) + urllib.parse.quote(p, safe='/')
    if len(p) > 1 and p[1] == ':':
        return '/' + p[:2] + urllib.parse.quote(p[2:], safe='/')
    return urllib.parse.quote(p, safe='/')


def path_of_url(url, windows=None):
    """A file URL back to the path (qa checks every file the timeline points at exists). Windows: file:///C:/x%20y.mp4
    -> C:\\x y.mp4 (not "/C:/x y.mp4", which Windows can't find), file://server/share/x -> \\\\server\\share\\x."""
    if not url.startswith('file:'):
        return url
    win = os.name == 'nt' if windows is None else windows
    u = urllib.parse.urlparse(url)
    p = urllib.parse.unquote(u.path)
    if u.netloc and u.netloc.lower() != 'localhost':
        p = '//' + urllib.parse.unquote(u.netloc) + p
    elif win and len(p) > 2 and p[0] == '/' and p[2] == ':':
        p = p[1:]
    return p.replace('/', '\\') if win else p


def otio_url(path):
    if (os.environ.get('EDITKARO_OTIO_PATHS') or PATH_STYLE) == 'url':
        return file_url(Path(path).resolve())
    return str(Path(path).resolve())


def xml_url(path, windows=None):
    """FCP 7 XML wants a file URL: file://localhost/... with spaces and Hindi letters %-encoded
    (file://localhost/C:/... on Windows, file://server/share/... for a network share)."""
    server, p = _url_path(path if windows is not None else Path(path).resolve(), windows)
    return 'file://' + ('' if server else 'localhost') + _url_rest(server, p)


# ---------------------------------------------------------------- OpenTimelineIO

OTIO_COLORS = {'red': 'RED', 'yellow': 'YELLOW', 'blue': 'BLUE', 'purple': 'PURPLE', 'green': 'GREEN'}


def _otio_lane(otio, timeline, name, kind, items, use_copies, fr):
    """A track of clips at their timeline frames, with gaps between (V2-V4, A2, A3; EK-029: the second recording's)."""
    RT, TR = otio.opentime.RationalTime, otio.opentime.TimeRange
    tl_fps = rate(timeline['fps'])
    track = otio.schema.Track(name=name, kind=kind)
    at, prev = 0, None
    for it in sorted(items, key=lambda x: x['rec_f']):
        if it['rec_f'] > at:
            track.append(otio.schema.Gap(source_range=TR(RT(0, fr), RT(it['rec_f'] - at, fr))))
        elif it['rec_f'] < at and prev is not None:     # 2.1.0: it starts while the one before still plays (a track
            last = track[-1]                            # holds one at a time): that one ends here, as Resolve's
            pf = last.source_range.duration.rate        # button overwrites it, so nothing after it moves later
            n = int(round((it['rec_f'] - prev['rec_f']) * pf / fr))
            if n > 0:
                last.source_range = TR(last.source_range.start_time, RT(n, pf))
            else:
                track.remove(last)
        path, s_in, s_out, fps, dur = (picture_for if name in ('O1', 'O2') else media_for)(timeline, it, use_copies)
        f = float(fps)
        n_in = frames(s_in, fps)
        n_len = max(1, int(round(it['len_f'] * f / fr)))
        ref = otio.schema.ExternalReference(target_url=otio_url(path),
                                            available_range=TR(RT(0, f), RT(max(frames(dur, fps), n_in + n_len), f)))
        clip = otio.schema.Clip(name=it.get('label') or Path(path).name, media_reference=ref,
                                source_range=TR(RT(n_in, f), RT(n_len, f)))
        clip.enabled = it.get('enabled') is not False   # EK-029: the view not chosen is there, switched off
        clip.metadata['editkaro'] = {k: it.get(k) for k in ('plan', 'layout', 'box', 'id', 'kind', 'text', 'mood') if it.get(k)}
        track.append(clip)
        at, prev = it['rec_f'] + it['len_f'], it
    return track


def otio_timeline(timeline, name, use_copies, items=None, markers=None, gaps=0.0, voices=None):
    """The timeline as an opentimelineio Timeline. items: the V1 list (default: the timeline's, cut at Phase 4's
    zooms, with the outro); markers: the timeline markers. gaps: seconds of empty space between clips
    (removed.otio and candidates.otio). voices: {media id: cleaned voice wav} (0.14.0: A1 plays it)."""
    import opentimelineio as otio
    RT, TR = otio.opentime.RationalTime, otio.opentime.TimeRange
    tl_fps = rate(timeline['fps'])
    fr = float(tl_fps)
    main = items is None
    items = v1_pieces(timeline) if main else items
    out = otio.schema.Timeline(name=name)
    out.global_start_time = RT(0, fr)
    v = otio.schema.Track(name='V1', kind=otio.schema.TrackKind.Video)
    a = otio.schema.Track(name='A1', kind=otio.schema.TrackKind.Audio)
    for k, it in enumerate(items):
        wav = voice_of(timeline, it, use_copies, voices)
        for track in (v, a):
            # the picture: the blurred copy when there is one (1.1.5); the sound: as before
            path, s_in, s_out, fps, dur = (picture_for if track is v else media_for)(timeline, it, use_copies)
            f = float(fps)
            n_in, n_out = frames(s_in, fps), frames(s_out, fps)
            if gaps and k:
                track.append(otio.schema.Gap(source_range=TR(RT(0, fr), RT(int(round(gaps * fr)), fr))))
            # (the cleaned voice is as long as the recording, from its first second: the same times fit it)
            ref = otio.schema.ExternalReference(target_url=otio_url(wav if wav and track is a else path),
                                                available_range=TR(RT(0, f), RT(frames(dur, fps), f)))
            clip = otio.schema.Clip(name=it.get('name') or Path(path).name, media_reference=ref,
                                    source_range=TR(RT(n_in, f), RT(n_out - n_in, f)))
            meta = {}
            if it.get('note'):
                meta['note'] = it['note']
            if it.get('zoom') and track is v:            # Phase 4: OTIO has no standard zoom; kept as a note
                meta['zoom'] = it['zoom']
            if meta:
                clip.metadata['editkaro'] = meta
            track.append(clip)
    out.tracks.append(v)
    if main:
        for tr, _, _ in lanes(timeline, 'video')[1:]:   # Phase 3 B-roll, Phase 4 text pop-ups, the logo, effects, graphics
            if timeline['tracks'].get(tr):
                out.tracks.append(_otio_lane(otio, timeline, tr, otio.schema.TrackKind.Video, timeline['tracks'][tr], use_copies, fr))
    out.tracks.append(a)
    if main:
        for tr, _, _ in lanes(timeline, 'audio')[1:]:   # Phase 4: the music bed and the sound effects
            if timeline['tracks'].get(tr):
                out.tracks.append(_otio_lane(otio, timeline, tr, otio.schema.TrackKind.Audio, timeline['tracks'][tr], use_copies, fr))
    for m in markers if markers is not None else timeline['markers']:
        dur_f = max(1, int(round(float(m['dur']) * fr))) if m.get('dur') else 1
        mk = otio.schema.Marker(name=m['name'], color=OTIO_COLORS.get(m['color'], 'RED'),
                                marked_range=TR(RT(m['frame'], fr), RT(dur_f, fr)))
        mk.comment = m['note']
        mk.metadata['Resolve_OTIO'] = {'Keywords': [], 'Note': m['note']}
        mk.metadata['editkaro'] = {'kind': m.get('kind'), 'num': m.get('num'), 'id': m.get('id')}
        out.tracks.markers.append(mk)
    return out


def removed_items(timeline):
    """The removed pieces as V1-like items for removed.otio."""
    return [{'media': r['media'], 'src_in': r['src_in'], 'src_out': r['src_out'], 'name': r['name'],
             'note': r['note']} for r in timeline.get('removed') or []]


# ---------------------------------------------------------------- Final Cut Pro 7 XML

def _rate(fps):
    """<rate> for a frame rate: 29.97 is timebase 30 with ntsc TRUE."""
    fps = Fraction(fps)
    if fps.denominator == 1001:
        return f'<rate><timebase>{round(fps.numerator / 1000)}</timebase><ntsc>TRUE</ntsc></rate>'
    return f'<rate><timebase>{round(float(fps))}</timebase><ntsc>FALSE</ntsc></rate>'


def basic_motion(scale, h, v):
    """Final Cut 7's Basic Motion: scale in percent, centre as an offset from the frame's middle in shares of the
    frame (0.25 = a quarter of the width to the right). Resolve reads it with "Use Sizing Information" ticked."""
    return ('<filter><effect><name>Basic Motion</name><effectid>basic</effectid><effectcategory>motion</effectcategory>'
            '<effecttype>motion</effecttype><mediatype>video</mediatype>'
            f'<parameter><parameterid>scale</parameterid><name>Scale</name><valuemin>0</valuemin><valuemax>1000</valuemax>'
            f'<value>{scale * 100:.2f}</value></parameter>'
            f'<parameter><parameterid>center</parameterid><name>Center</name>'
            f'<value><horiz>{h:.5f}</horiz><vert>{v:.5f}</vert></value></parameter></effect></filter>')


def crop_filter(crop):
    """EK-029: a picture cut at its sides (two people side by side): Final Cut 7's Crop, in percent."""
    if not crop:
        return ''
    return ('<filter><effect><name>Crop</name><effectid>crop</effectid><effectcategory>motion</effectcategory>'
            '<effecttype>motion</effecttype><mediatype>video</mediatype>'
            + ''.join(f'<parameter><parameterid>{k}</parameterid><name>{k}</name><valuemin>0</valuemin><valuemax>100</valuemax>'
                      f'<value>{100 * float(crop.get(k) or 0):.3f}</value></parameter>' for k in ('left', 'right', 'top', 'bottom'))
            + '</effect></filter>')


def zoom_motion(z):
    """A zoom centred on (cx, cy): the picture is scaled around its middle, then moved so that point is centred."""
    return z['scale'], -(z['cx'] - 0.5) * z['scale'], -(z['cy'] - 0.5) * z['scale']


def box_motion(box):
    """A side picture: scaled to its box, its middle moved to the box's middle."""
    return box['scale'], box['cx'] - 0.5, box['cy'] - 0.5


def fcp7_xml(timeline, name, use_copies, voices=None):
    """The timeline as Final Cut Pro 7 XML (xmeml), written directly: the library's writer leaves out
    marker notes, the picture size, the sound format and the link between picture and sound. voices: {media id:
    cleaned voice wav} (0.14.0: A1 plays it)."""
    tl_fps = rate(timeline['fps'])
    W, H = timeline['width'], timeline['height']
    rt = _rate(tl_fps)
    files = {}

    def file_ref(path, m, fps, dur):
        """The full <file> the first time a file is used, then a reference to it."""
        if path not in files:
            fid = f'file-{len(files) + 1}'
            kind = m.get('kind')
            video = '' if kind == 'audio' else (
                f'<video><samplecharacteristics>{_rate(fps)}<width>{m.get("width") or W}</width>'
                f'<height>{m.get("height") or H}</height><pixelaspectratio>square</pixelaspectratio></samplecharacteristics>'
                f'{"<stillframe>TRUE</stillframe>" if kind == "still" else ""}</video>')
            audio = '' if kind == 'still' or kind in ('asset',) and not m.get('audio') else (
                '<audio><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics>'
                '<channelcount>2</channelcount></audio>')
            tc = '' if kind in ('still', 'audio') else (f'<timecode>{_rate(fps)}<string>00:00:00:00</string><frame>0</frame>'
                                                       f'<displayformat>NDF</displayformat></timecode>')
            files[path] = [fid, (f'<file id="{fid}"><name>{escape(Path(path).name)}</name><pathurl>{escape(xml_url(path))}</pathurl>'
                                 f'{_rate(fps)}<duration>{frames(dur, fps)}</duration>{tc}<media>{video}{audio}</media></file>'), False]
        fid, full, used = files[path]
        files[path][2] = True
        return f'<file id="{fid}"/>' if used else full

    out_v, out_a = [], []
    for k, it in enumerate(v1_pieces(timeline), 1):
        path, s_in, s_out, fps, dur = media_for(timeline, it, use_copies)
        m = timeline['media'][it['media']]
        snd = None
        pic = picture_for(timeline, it, use_copies)           # 1.1.5: the blurred copy, for the picture only
        if pic[0] != path:
            snd = (path, s_in, s_out, fps, dur)             # the sound stays with the recording (A1)
            path, s_in, s_out, fps, dur = pic
        file_xml = file_ref(path, m, fps, dur)
        fid = files[path][0]
        n_in, n_out = frames(s_in, fps), frames(s_out, fps)
        start, end = it['rec_f'], it['rec_f'] + it['len_f']
        wav = voice_of(timeline, it, use_copies, voices)
        sound = has_sound(m) or bool(wav)
        links = (f'<link><linkclipref>v-{k}</linkclipref><mediatype>video</mediatype><trackindex>1</trackindex>'
                 f'<clipindex>{k}</clipindex></link>'
                 + (f'<link><linkclipref>a-{k}</linkclipref><mediatype>audio</mediatype><trackindex>1</trackindex>'
                    f'<clipindex>{k}</clipindex><groupindex>1</groupindex></link>' if sound else ''))
        common = (f'<name>{escape(Path(path).name)}</name><enabled>TRUE</enabled><duration>{frames(dur, fps)}</duration>{_rate(fps)}'
                  f'<start>{start}</start><end>{end}</end><in>{n_in}</in><out>{n_out}</out>')
        motion = basic_motion(*zoom_motion(it['zoom'])) if it.get('zoom') else ''
        out_v.append(f'<clipitem id="v-{k}">{common}{file_xml}{motion}{links}</clipitem>')
        if wav:                                         # 0.14.0: the cleaned voice, at the same times
            named = common.replace(escape(Path(path).name), escape(Path(wav).name), 1)
            out_a.append(f'<clipitem id="a-{k}">{named}{file_ref(wav, {"kind": "audio"}, fps, dur)}'
                         f'<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>{links}</clipitem>')
        elif sound and snd:                             # the picture blurred: the sound from the recording, as before
            sp, si, so, sf, sd = snd
            own = (f'<name>{escape(Path(sp).name)}</name><enabled>TRUE</enabled><duration>{frames(sd, sf)}</duration>'
                   f'{_rate(sf)}<start>{start}</start><end>{end}</end><in>{frames(si, sf)}</in><out>{frames(so, sf)}</out>')
            out_a.append(f'<clipitem id="a-{k}">{own}{file_ref(sp, m, sf, sd)}'
                         f'<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>{links}</clipitem>')
        elif sound:
            out_a.append(f'<clipitem id="a-{k}">{common}<file id="{fid}"/>'
                         f'<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>{links}</clipitem>')

    def lane(track, prefix, audio=False):
        clips = []
        for k, it in enumerate(sorted(timeline['tracks'].get(track) or [], key=lambda x: x['rec_f']), 1):
            path, s_in, s_out, fps, dur = (picture_for if track in ('O1', 'O2') else media_for)(timeline, it, use_copies)
            m = timeline['media'][it['media']]
            file_xml = file_ref(path, m, fps, dur)
            n_in = frames(s_in, fps)
            n_len = max(1, int(round(it['len_f'] * float(fps) / float(tl_fps))))
            motion = crop_filter(it['box'].get('crop')) + basic_motion(*box_motion(it['box'])) if boxed(it) else ''
            on = 'FALSE' if it.get('enabled') is False else 'TRUE'
            src = '<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>' if audio else ''
            clips.append(f'<clipitem id="{prefix}-{k}"><name>{escape(it.get("label") or Path(path).name)}</name><enabled>{on}</enabled>'
                         f'<duration>{max(frames(dur, fps), n_in + n_len)}</duration>{_rate(fps)}<start>{it["rec_f"]}</start>'
                         f'<end>{it["rec_f"] + it["len_f"]}</end><in>{n_in}</in><out>{n_in + n_len}</out>{file_xml}{src}{motion}</clipitem>')
        return f'<track>{"".join(clips)}</track>' if clips else ''

    video_tracks = f'<track>{"".join(out_v)}</track>' + ''.join(lane(tr, tr.lower()) for tr, _, _ in lanes(timeline, 'video')[1:])
    audio_tracks = f'<track>{"".join(out_a)}</track>' + ''.join(lane(tr, tr.lower(), True) for tr, _, _ in lanes(timeline, 'audio')[1:])
    markers = ''.join(f'<marker><name>{escape(m["name"])}</name><comment>{escape(m["note"])}</comment>'
                      f'<color>{m["color"].capitalize()}</color><in>{m["frame"]}</in>'
                      f'<out>{m["frame"] + int(round(float(m["dur"]) * float(tl_fps))) if m.get("dur") else -1}</out></marker>'
                      for m in timeline['markers'])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5">'
            f'<sequence id="sequence-1"><name>{escape(name)}</name><duration>{total_frames(timeline)}</duration>{rt}'
            f'<timecode>{rt}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
            '<media><video><format><samplecharacteristics>'
            f'{rt}<width>{W}</width><height>{H}</height><pixelaspectratio>square</pixelaspectratio>'
            '<fielddominance>none</fielddominance></samplecharacteristics></format>'
            f'{video_tracks}</video>'
            '<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth>'
            '<samplerate>48000</samplerate></samplecharacteristics></format>'
            f'{audio_tracks}</audio></media>{markers}</sequence></xmeml>\n')


# ---------------------------------------------------------------- the one-click script for Resolve

TRACK_NAMES = {'video': ['You', 'B-roll', 'Text', 'Logo', 'Effects', 'Graphics'], 'audio': ['Voice', 'Music', 'Sound effects']}


def lanes(timeline, kind):
    """[(track in timeline.json, its number in Resolve, its name there)], from the bottom up. EK-029: two recordings at once
    have tracks of their own right above yours, so everything else sits higher there."""
    from .alongside import more_lanes
    own, letter = list(TRACK_NAMES[kind]), 'V' if kind == 'video' else 'A'
    if kind == 'video' and any(it.get('view') for it in timeline['tracks'].get('V5') or []):   # EK-028: his large face in a gaming video
        own[4] = 'Your face'
    rows = [(f'{letter}{k}', name) for k, name in enumerate(own, 1)]
    rows = more_lanes(timeline, kind, rows)
    return [(tr, k, name) for k, (tr, name) in enumerate(rows, 1)]


def resolve_fps(fps):
    fps = Fraction(fps)
    return {Fraction(24000, 1001): '23.976', Fraction(30000, 1001): '29.97', Fraction(60000, 1001): '59.94'}.get(
        fps, str(int(fps)) if fps.denominator == 1 else f'{float(fps):.3f}')


def zoom_transform(z, W, H):
    """Resolve's Inspector for a zoom centred on (cx, cy): Zoom 1.0 = 100 %, Pan / Tilt in pixels (Tilt up)."""
    return {'ZoomX': round(z['scale'], 4), 'ZoomY': round(z['scale'], 4),
            'Pan': round(-(z['cx'] - 0.5) * z['scale'] * W, 1), 'Tilt': round((z['cy'] - 0.5) * z['scale'] * H, 1)}


def boxed(it):
    """A V2 picture in a box (beside your face: 'side'; 1.1.0: small, in a corner: 'corner'), not full screen."""
    return it.get('layout') in ('side', 'corner', 'ring', 'half') and bool(it.get('box'))


def box_transform(box, W, H):
    return {'ZoomX': box['scale'], 'ZoomY': box['scale'], 'Pan': round((box['cx'] - 0.5) * W, 1),
            'Tilt': round(-(box['cy'] - 0.5) * H, 1)}


def box_crop(box, W, H):
    """EK-029: how much of a picture's sides is cut off, in Resolve's Inspector (pixels of the frame), or None."""
    c = box.get('crop')
    return {'CropLeft': round(c['left'] * W, 1), 'CropRight': round(c['right'] * W, 1), 'CropTop': round(c['top'] * H, 1),
            'CropBottom': round(c['bottom'] * H, 1)} if c else None


def placeholders_needed(timeline):
    """[(marker, first frame, frames)] of the purple / blue markers that get a card clip on V2 in the Resolve files
    (none where a placed clip already is, none when settings "resolve_placeholders" is false). qa counts them too."""
    if not settings().get('resolve_placeholders', True):
        return []
    fr = rate(timeline['fps'])
    taken = [(it['rec_f'], it['rec_f'] + it['len_f']) for it in timeline['tracks'].get('V2') or []]
    out = []
    for mk in timeline['markers']:
        if mk.get('by') != 'broll' or mk['color'] not in ('purple', 'blue'):
            continue
        f0 = int(mk['frame'])
        nf = max(1, int(round(float(mk.get('dur') or 2.0) * float(fr))))
        if not any(a < f0 + nf and f0 < b for a, b in taken):
            out.append((mk, f0, nf))
    return out


def with_placeholders(pdir, timeline, rdir):
    """0.9.3 (the owner's wish): every picture still needed (a purple marker) is also a purple card clip on V2 of the
    Resolve files, as long as its slot and covering what the real clip will cover: the whole frame, a GIF slot's small
    box, a vertical video's band away from the face. Drop the real clip on V2 over it. Full-frame PNGs with the card
    drawn in place (as the pop-ups are), so Resolve needs no moving or scaling. Only the Resolve files: preview.mp4
    draws its own cards, and they never reach your finished video unless you leave one in. A copy of the timeline
    comes back; settings "resolve_placeholders": false leaves them out."""
    import copy
    d = rdir / 'placeholders'
    shutil.rmtree(d, ignore_errors=True)
    cards = placeholders_needed(timeline)
    if not cards:
        return timeline, 0
    from PIL import Image
    from .preview import BLUE, PURPLE, card, card_text
    tl = copy.deepcopy(timeline)
    W, H = tl['width'], tl['height']
    fr = rate(tl['fps'])
    d.mkdir(parents=True)
    band = H > W and settings().get('vertical_broll', 'band') == 'band'
    centres = None
    n = 0
    items = (load_json(pdir / 'plan.json', {}) or {}).get('items', [])
    corner_of = {i['id']: i.get('corner') or 'top-right' for i in items if i.get('layout') == 'corner'}
    ring = {i['id'] for i in items if i.get('layout') == 'ring'}
    for k, (mk, f0, nf) in enumerate(cards):
        if mk.get('id') in ring:                        # 1.1.1: a ring photo not found: the ring has one fewer, no card
            continue
        corner = corner_of.get(mk.get('id'))            # 1.1.0: a missing corner picture: a small card in its corner
        small = mk['color'] == 'blue' or bool(corner)
        name = safe_name(mk.get('id') or f'card-{k:03d}', f'card-{k:03d}')   # (an id like "?" can't be a Windows file name)
        one = d / f'{name}-card.png'
        if band and not small:                          # a landscape clip's band, in the half away from the face
            from .polish import V_SAFE_Y, face_centres
            centres = face_centres(pdir, timeline) if centres is None else centres
            piece = next((q for q in timeline['tracks']['V1'] if q['rec_f'] <= f0 < q['rec_f'] + q['len_f']), None)
            face = centres.get(timeline['tracks']['V1'].index(piece)) if piece else None
            bh = W * 9 / 16 / H
            top = V_SAFE_Y[1] - bh if (face is None or face[1] < 0.5) else V_SAFE_Y[0]
            w, h = card(one, card_text(mk), W, int(H * bh) // 2 * 2, PURPLE)
            x, y = 0, int(H * top)
        else:
            w, h = card(one, card_text(mk), W, H, BLUE if mk['color'] == 'blue' else PURPLE, small)
            x, y = (W - w - W // 30, H // 20) if small else (0, 0)
            if corner:
                x = W // 30 if corner.endswith('left') else W - w - W // 30
                y = H // 20 if corner.startswith('top') else H - h - H // 20
        frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        frame.alpha_composite(Image.open(one).convert('RGBA'), (x, y))
        png = d / f'{name}.png'
        frame.save(png)
        one.unlink()
        mid = f'placeholder-{name}'
        tl['media'][mid] = {'path': str(png), 'kind': 'still', 'width': W, 'height': H, 'edit_copy': None}
        tl['tracks'].setdefault('V2', []).append({
            'media': mid, 'src_in': 0.0, 'src_out': nf / float(fr), 'rec_in': f0 / float(fr), 'rec_f': f0, 'len_f': nf,
            'placeholder': True, 'label': f"{name} STILL NEEDED ({nf / float(fr):.1f} s): cover with your clip"})
        n += 1
    tl['tracks']['V2'].sort(key=lambda it: it['rec_f'])
    return tl, n


def resolve_plan(timeline, name, use_copies, voices=None):
    """resolve/edit.json: everything the one-click script needs, in Resolve's own terms. voices: {media id: cleaned
    voice wav}: a clip with one is placed as its picture (V1) and the cleaned voice (A1, a sound file counted in timeline
    frames from the same second), the two linked (0.14.0)."""
    tl_fps = rate(timeline['fps'])
    W, H = timeline['width'], timeline['height']
    clips = []

    def clip(it, kind, track, media_type=None, transform=None, link=None, picture=False):
        path, s_in, s_out, fps, dur = (picture_for if picture else media_for)(timeline, it, use_copies)
        m = timeline['media'][it['media']]
        if m.get('kind') == 'still' or not m.get('fps') or m.get('kind') == 'audio':
            start, n = 0, it['len_f']                       # pictures and sound files: counted in timeline frames
        else:
            start = frames(s_in, fps)
            n = max(1, int(round(it['len_f'] * float(fps) / float(tl_fps))))
        clips.append({'path': str(Path(path).resolve()), 'track_kind': kind, 'track': track, 'record': it['rec_f'],
                      'start': start, 'end': start + n - 1, 'frames': it['len_f'], 'media_type': media_type,
                      'transform': transform, 'name': it.get('label') or it.get('name') or Path(path).name})
        if m.get('kind') == 'still' or Path(path).suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif',
                                                                       '.tiff'):
            clips[-1]['still'] = True                       # 1.1.1: Resolve gives a picture its own length (5 s)
        if m.get('frames_pattern'):                         # 1.1.3: an effect: its see-through pictures, one clip
            clips[-1]['sequence'] = {'path': str(Path(m['frames_pattern']).resolve()), 'first': int(m['frames_first']),
                                     'last': int(m['frames_last'])}
        if link:
            clips[-1]['link'] = link
    for k, it in enumerate(v1_pieces(timeline), 1):
        sound = has_sound(timeline['media'][it['media']])
        zoom = zoom_transform(it['zoom'], W, H) if it.get('zoom') else None
        wav = voice_of(timeline, it, use_copies, voices)
        if not wav:
            clip(it, 'video', 1, None if sound else 1, zoom, picture=True)
            if sound and it.get('gain_db'):                     # 1.1.0: this take's voice evened out (clip volume)
                clips[-1]['volume'] = it['gain_db']
            continue
        clip(it, 'video', 1, 1, zoom, link=k, picture=True)     # the picture alone, then its cleaned voice on A1
        start = frames(media_for(timeline, it, use_copies)[1], tl_fps)
        clips.append({'path': str(Path(wav).resolve()), 'track_kind': 'audio', 'track': 1, 'record': it['rec_f'],
                      'start': start, 'end': start + it['len_f'] - 1, 'frames': it['len_f'], 'media_type': 2,
                      'transform': None, 'name': it.get('name') or Path(wav).name, 'voice': True, 'link': k})
        if it.get('gain_db'):
            clips[-1]['volume'] = it['gain_db']
    video, audio = lanes(timeline, 'video'), lanes(timeline, 'audio')
    for tr, n, _ in video[1:]:
        for it in timeline['tracks'].get(tr) or []:
            clip(it, 'video', n, 1, box_transform(it['box'], W, H) if boxed(it) else None, picture=tr in ('O1', 'O2'))
            if boxed(it) and it['box'].get('crop'):         # EK-029: set apart from the size and place (an older Resolve
                clips[-1]['crop'] = box_crop(it['box'], W, H)               # that doesn't know it still sets those)
            if it.get('enabled') is False:                  # EK-029: the view not chosen: on its track, switched off
                clips[-1]['off'] = True
    off = []
    for tr, n, _ in audio[1:]:
        for it in timeline['tracks'].get(tr) or []:
            clip(it, 'audio', n, 2)
            if it.get('enabled') is False:
                clips[-1]['off'] = True
        if timeline['tracks'].get(tr) and all(it.get('enabled') is False for it in timeline['tracks'][tr]):
            off.append(n)
    markers = [{'frame': m['frame'], 'color': m['color'], 'name': m['name'], 'note': m['note'],
                'duration': max(1, int(round(float(m['dur']) * float(tl_fps)))) if m.get('dur') else 1}
               for m in timeline['markers']]
    by_hand = [f"a dip to black ({d.get('dur', 0.4):.1f} s) at {fmt_ts(d['t'])} (green marker)" for d in timeline.get('transitions') or []]
    used_v = max([c['track'] for c in clips if c['track_kind'] == 'video'] or [1])
    used_a = max([c['track'] for c in clips if c['track_kind'] == 'audio'] or [1])
    from .handoff import BASE_TIMELINE, WORK_TIMELINE
    return {'version': 1, 'name': name, 'fps': f'{tl_fps.numerator}/{tl_fps.denominator}', 'fps_resolve': resolve_fps(tl_fps),
            'width': W, 'height': H, 'video_tracks': used_v, 'audio_tracks': used_a,
            'video_names': [n for _, _, n in video][:used_v], 'audio_names': [n for _, _, n in audio][:used_a],
            **({'audio_off': off} if off else {}), 'clips': clips, 'markers': markers, 'by_hand': by_hand,
            # 0.11.0: the button's own project and two timelines (EditKaro's edit, untouched, and your working copy)
            'frames_total': max([c['record'] + c['frames'] for c in clips] or [0]),
            'timelines': {'base': BASE_TIMELINE, 'work': WORK_TIMELINE}}


def scripts_folder(page='Utility'):
    """Resolve's per-user Scripts folder for a page (Resolve's scripting README): Utility is listed on every page."""
    home = Path.home()
    if sys.platform.startswith('win'):
        base = Path(os.environ.get('APPDATA', home / 'AppData' / 'Roaming')) / 'Blackmagic Design' / 'DaVinci Resolve' / 'Support'
    elif sys.platform == 'darwin':
        base = home / 'Library' / 'Application Support' / 'Blackmagic Design' / 'DaVinci Resolve'
    else:
        base = home / '.local' / 'share' / 'DaVinciResolve'
    return base / 'Fusion' / 'Scripts' / page


def to_lua(x):
    """A Lua value for a JSON-like Python value (the one-click script reads edit.setting with bmd.readfile)."""
    import math
    if x is None:
        return 'nil'
    if x is True or x is False:
        return 'true' if x else 'false'
    if isinstance(x, (int, float)):
        return repr(x) if math.isfinite(x) else '0'
    if isinstance(x, str):
        return '"' + x.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\r', '\\r') + '"'
    if isinstance(x, dict):
        return '{' + ', '.join(f'[{to_lua(str(k))}] = {to_lua(v)}' for k, v in x.items() if v is not None) + '}'
    if isinstance(x, (list, tuple)):
        return '{\n' + ',\n'.join(to_lua(v) for v in x) + '}'
    raise TypeError(f'no Lua value for {type(x).__name__}')


def lua_script(plan=None):
    """The one-click script's text: the latest plan inside it (no file to read), and where resolve-latest.setting is."""
    from .common import CACHE
    text = Path(__file__).with_name('resolve_build.lua').read_text(encoding='utf-8')
    text = text.replace('{{POINTER}}', str((CACHE / 'resolve-latest.setting').resolve()))
    return text.replace('{{PLAN}}', to_lua(plan) if plan else 'nil')


SAVE_SCRIPT = 'EditKaro save my edit.lua'


def snapshots_dir():
    """2.0.0: where "EditKaro save my edit" leaves your finished timeline (one file per Resolve project)."""
    from .common import CACHE
    return CACHE / 'resolve-snapshots'


def save_script():
    """2.0.0: the text of "EditKaro save my edit": where to write, and the two timelines' names."""
    from .handoff import BASE_TIMELINE, WORK_TIMELINE
    from .shorten import FULL_TIMELINE
    text = Path(__file__).with_name('resolve_save.lua').read_text(encoding='utf-8')
    return (text.replace('{{SNAPSHOTS}}', str(snapshots_dir().resolve())).replace('{{BASE}}', BASE_TIMELINE)
            .replace('{{WORK}}', WORK_TIMELINE).replace('{{FULL}}', FULL_TIMELINE))


def install_script(plan=None):
    """Put the one-click script in Resolve's Scripts menu (Workspace > Scripts > EditKaro). -> its path or None.
    0.10.2: the Lua version, in Utility (listed on every page): the owner's free Resolve 21.2 on Linux lists no Python
    scripts at all, and Edit-page scripts only on the Edit page. The Python copy older exports put in Edit goes.
    2.0.0: "EditKaro save my edit" goes next to it (your finished timeline, for `learn`)."""
    dst = scripts_folder('Utility') / 'EditKaro.lua'
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = lua_script(plan)
        if not dst.exists() or dst.read_text(encoding='utf-8') != text:
            dst.write_text(text, encoding='utf-8')
        snapshots_dir().mkdir(parents=True, exist_ok=True)   # (a script in Resolve can't make folders)
        save = dst.with_name(SAVE_SCRIPT)
        text = save_script()
        if not save.exists() or save.read_text(encoding='utf-8') != text:
            save.write_text(text, encoding='utf-8')
        old = scripts_folder('Edit') / 'EditKaro.py'
        if old.exists() and 'EditKaro: build the edit in DaVinci Resolve' in old.read_text(encoding='utf-8', errors='replace'):
            old.unlink()
        return dst
    except OSError:
        return None


def write_resolve_plan(pdir, timeline, name, use_copies, project_name=None, originals=False, voices=None, more=None):
    from .common import CACHE
    from .handoff import deliver
    plan = resolve_plan(timeline, name, use_copies, voices)
    plan['project'] = project_name or pdir.name         # 0.11.0: the button makes (or opens) this Resolve project ...
    plan['originals'] = bool(originals)                 # (export --originals: `resolve` asks for no edit copies)
    if more:                                            # EK-027: timelines built after this one (the full version)
        plan['more'] = more
    try:                                                # ... and sets its Deliver page (folder, name, format)
        plan['deliver'] = deliver(pdir, plan['width'], plan['height'], float(rate(plan['fps'])),
                                  float(Fraction(plan['frames_total']) / rate(plan['fps'])))
    except OSError:
        plan['deliver'] = None
    path = pdir / 'resolve' / 'edit.json'
    save_json(path, plan)
    lua = path.with_suffix('.setting')                      # 0.10.2: the same plan for the Lua one-click script: one
    lua.write_text(to_lua(plan) + '\n', encoding='utf-8')   # Lua table (Resolve's bmd.readfile; scripts there have no io)
    if os.environ.get('EDITKARO_NO_RESOLVE_INSTALL'):       # tests: leave the real Resolve folder and pointer alone
        return path, None
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        save_json(CACHE / 'resolve-latest.json', {'edit': str(path.resolve()), 'project': pdir.name})
        (CACHE / 'resolve-latest.setting').write_text(to_lua({'edit': str(lua.resolve()), 'project': pdir.name}) + '\n',
                                                      encoding='utf-8')
    except OSError:
        pass
    return path, install_script(plan)


def resolve_voices(pdir, timeline, quiet=True):
    """0.14.0: {media id: cleaned voice for Resolve} when Resolve reads your original files (Windows and Mac need no edit
    copies, or --originals): the edit copies used to be the only way a cleaned voice reached Resolve, so on Windows and
    Mac Resolve played the noisy sound. Cleans the noisy recordings first (cached; qa did it right after export anyway).
    settings "resolve_clean_voice": false = the recording's own sound in Resolve (before 0.14.0); "voice_clean": "off"
    cleans nothing at all."""
    raws = {mid: m for mid, m in timeline['media'].items() if m.get('kind') in (None, 'raw')}
    if not settings().get('resolve_clean_voice', True):
        raws = {mid: m for mid, m in raws.items() if m.get('sound')}     # (EK-029: another recording's sound: always)
    if not raws or not (Path(pdir) / 'audio16k.wav').exists():
        return {}
    from . import voice as vc
    try:
        if settings().get('resolve_clean_voice', True):
            vc.prepare(Path(pdir), quiet=quiet)
    except (Exception, SystemExit) as e:                # (no voice cleaned: Resolve gets the recording's own sound)
        print(f'   ! the voice could not be cleaned ({type(e).__name__}): Resolve plays the recording\'s own sound')
        return {}
    out = {}
    for mid, m in raws.items():
        wav = vc.resolve_sound(Path(pdir), m, quiet=quiet)
        if wav:
            out[mid] = wav
    return out


# ---------------------------------------------------------------- the command

def export(pdir, make=False, codec=None, used_only=None, originals=False, quiet=False):
    import opentimelineio as otio
    cfg = settings()
    project = load_json(pdir / 'project.json', {}) or {}
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run `python run.py cut {pdir.name}` first')
    from .firstboard import refuse_sketch
    refuse_sketch(timeline, pdir, 'export')             # 2.1.0: purple sketch cards never reach Resolve
    from . import standins
    standins.refuse(timeline, pdir, 'export')           # EK-017: nor do the small copies that stand in for a clip
    codec = codec or cfg.get('edit_copy_codec', 'dnxhr_lb')
    if codec not in CODECS:
        die(f'unknown --codec {codec}: one of {", ".join(CODECS)}')
    used_only = bool(cfg.get('edit_copy_used_only', False)) if used_only is None else used_only
    need, why = copies_wanted(project, cfg, originals)
    rdir = pdir / 'resolve'
    rdir.mkdir(exist_ok=True)
    if need:
        reattach_copies(pdir, timeline, codec, used_only)
    if need and make:
        from . import voice as vc                       # 0.11.0: render no longer runs first (it runs only when you ask
        vc.prepare(pdir, quiet=quiet)                   # to save the video): the copies carry the cleaned voice
        make_copies(pdir, timeline, codec, used_only)
    have = all(m.get('edit_copy') and os.path.exists(m['edit_copy']) for m in timeline['media'].values() if needs_copy(m))
    use_copies = need and have
    voices = {} if need else resolve_voices(pdir, timeline, quiet)   # 0.14.0: Resolve reads the originals: the cleaned voice
    from . import bgblur                                # 1.1.5: the talking clips' picture with the background blurred
    n_blur = bgblur.attach(pdir, timeline)
    from . import sidebyside                            # EK-029: the screen closer, and what nobody should read
    sidebyside.attach(pdir, timeline, quiet)
    blur_out = bgblur.missing(timeline) if n_blur else 0
    from .polish import routine_zooms                  # 2.1.2: without polish too, your face in the middle
    zooms = routine_zooms(pdir, timeline)
    if zooms is not None:
        timeline['zooms'] = zooms
    name = f"{project.get('title') or pdir.name} (EditKaro)"
    from .timeline import tail_frames, with_cold_open
    shown = with_cold_open(timeline)                   # the cold open (if chosen) in front, everything else after it
    shown, n_cards = with_placeholders(pdir, shown, rdir)   # 0.9.3: purple cards on V2 where a picture is still needed
    from .fit import with_fitted, with_rings            # 1.1.0: a picture of another shape: whole, over a blurred copy
    shown, n_rings = with_rings(shown, rdir / 'rings')  # 1.1.1: photos around your face, one after another
    shown, n_fit = with_fitted(shown, rdir / 'fit')
    from .teaser import with_look                       # the opening in black and white with its label ("look")
    shown, n_bw = with_look(shown, rdir / 'teaser')
    tl_otio = otio_timeline(shown, name, use_copies, voices=voices)
    otio.adapters.write_to_file(tl_otio, str(rdir / 'timeline.otio'))
    (rdir / 'timeline.xml').write_text(fcp7_xml(shown, name, use_copies, voices), encoding='utf-8')
    from .shorten import for_resolve                    # EK-027: he asked for a length: the full version is a timeline too
    full, full_sharp = for_resolve(pdir, rdir, project, name, use_copies, voices)
    edit_json, script = write_resolve_plan(pdir, shown, name, use_copies, project.get('title') or pdir.name, originals,
                                         voices, [full] if full else None)
    from .captions import write_all
    n_cues = write_all(pdir, timeline)                  # 0.8.0: resolve/captions.srt (File > Import > Subtitle)
    # removed.otio: full copies hold the removed takes; --used-only copies don't, so it points at the originals
    full_copies = use_copies and not any(m.get('edit_copy_map') for m in timeline['media'].values())
    rem = removed_items(timeline)
    if rem:
        rm_markers = []
        t = 0.0
        fr = rate(timeline['fps'])
        for k, it in enumerate(rem):
            rm_markers.append({'frame': frames(t, fr), 'color': 'red', 'name': it['name'], 'note': it['note'],
                               'kind': 'removed', 'num': None})
            t += (it['src_out'] - it['src_in']) + 1.0
        tl_rm = otio_timeline(timeline, f"{project.get('title') or pdir.name} (removed pieces)", full_copies,
                              items=rem, markers=rm_markers, gaps=1.0, voices=voices)
        otio.adapters.write_to_file(tl_rm, str(rdir / 'removed.otio'))
    else:
        (rdir / 'removed.otio').unlink(missing_ok=True)
    cands = timeline.get('candidates') or []           # Phase 3: weak matches to drag in if you like them
    if cands:
        fr = rate(timeline['fps'])
        cm, t = [], 0.0
        for it in cands:
            cm.append({'frame': frames(t, fr), 'color': 'purple', 'name': it['name'], 'note': it['note'], 'kind': 'candidate'})
            t += (it['src_out'] - it['src_in']) + 1.0
        tl_c = otio_timeline(timeline, f"{project.get('title') or pdir.name} (B-roll candidates)", use_copies,
                             items=cands, markers=cm, gaps=1.0, voices=voices)
        otio.adapters.write_to_file(tl_c, str(rdir / 'candidates.otio'))
    else:
        (rdir / 'candidates.otio').unlink(missing_ok=True)
    if not quiet:
        print(f"-> {rdir / 'timeline.otio'}\n-> {rdir / 'timeline.xml'}" + (f"\n-> {rdir / 'removed.otio'}" if rem else '')
              + (f"\n-> {rdir / 'candidates.otio'}" if cands else ''))
        extra = ''.join(f" + {len(timeline['tracks'][t])} {what}" for t, what in
                        (('O1', 'piece(s) of the second recording'), ('O2', 'corner or side-by-side picture(s)'),
                         ('V2', 'clip(s) on V2' if timeline.get('gaming') else 'B-roll on V2'), ('V3', 'text on V3'), ('V4', 'logo on V4'), ('V5', 'effect(s) on V5'),
                         ('V6', 'graphic piece(s) on V6'), ('A2', 'music on A2'),
                         ('A3', 'sound(s) on A3')) if timeline['tracks'].get(t))
        zooms = sum(1 for p in v1_pieces(timeline) if p.get('zoom'))
        print(f"   {len(timeline['tracks']['V1'])} clips{extra}" + (f', {zooms} zoomed piece(s)' if zooms else '')
              + (f", the last frame held {timeline['hold']['len_f'] / float(rate(timeline['fps'])):.1f} s"
                 if timeline.get('hold') else '')
              + (', the outro' if timeline.get('outro') else '')
              + (f", a cold open of {fmt_ts((shown['cold_open']['len_f'] + tail_frames(shown['cold_open'])) / float(rate(timeline['fps'])))} in front"
                 + (' and its TV break' if shown['cold_open'].get('break') else '')
                 if timeline.get('cold_open') else '') + f", {len(timeline['markers'])} markers, "
              f"{fmt_ts(shown['duration'])}; pointing at "
              + ('the edit copies' if use_copies else 'your original files'))
        if full:
            print(f"   and the full version ({fmt_ts(float(Fraction(full['frames_total']) / rate(full['fps'])))}) as a timeline of its "
                  f"own, \"{full['timelines']['base']}\": the clean cut only, no B-roll or finishing touches"
                  + (f' (the background is sharp in {full_sharp} clip(s) that are only there)' if full_sharp else ''))
        if voices:
            print(f"   the voice track (A1) plays the cleaned voice ({', '.join(Path(w).name for w in voices.values())}): "
                  'Resolve reads your original files, and their own sound is the noisy one (settings '
                  '"resolve_clean_voice": false: the recording\'s own sound)')
        if n_blur:
            print("   your talking clips (V1) show the background blurred (resolve/media/*.blur.mov; your voice stays as it "
                  f"is; `python run.py blur {pdir.name} --off` for your original picture)"
                  + (f'; ! {blur_out} clip(s) lie outside the blurred copies (brought back since) and show the original: '
                     f'python run.py blur {pdir.name}' if blur_out else ''))
        elif project.get('background_blur'):
            print(f'   ! the background blur is on, but its copies are missing: python run.py blur {pdir.name} '
                  '(or --off)')
        elif bgblur.export_note(pdir, timeline, n_blur):    # 1.2.0: a busy room is blurred by default
            print(bgblur.export_note(pdir, timeline, n_blur))
        if n_cards:
            print(f'   {n_cards} purple card(s) on V2 where a picture is still needed (resolve/placeholders/): drop your '
                  'clip on V2 over each one (settings "resolve_placeholders": false: markers only)')
        if n_rings:
            print(f'   {n_rings} ring(s) of photos around your face (resolve/rings/: one see-through picture per photo '
                  'added, on V2)')
        if n_fit:
            print(f'   {n_fit} B-roll clip(s) of another shape (or with black bars) shown whole over a blurred copy of '
                  'themselves (resolve/fit/; settings "broll_fit": "fill" crops them instead, "as_is" leaves them)')
        if n_bw:
            print(f'   {n_bw} clip(s) of the opening in black and white (resolve/teaser/; cut.json, the opening\'s "look")')
        print(f'   captions: resolve/captions.srt ({n_cues} cues; in Resolve: File > Import > Subtitle, then drag it onto '
              'the timeline)')
        print(f'   one-click build in Resolve: {edit_json.name}'
              + (f'; the script is in Resolve (restart Resolve once, then Workspace > Scripts > EditKaro, on any page): '
                 f'{script}' if script else
                 f'; copy editkaro/resolve_build.lua into {scripts_folder()} as EditKaro.lua'))
        if script and settings().get('learn', True):
            print(f'   after your own changes and the export: Workspace > Scripts > {Path(SAVE_SCRIPT).stem} saves your '
                  '"v1" timeline for EditKaro to learn from (python run.py learn ' + pdir.name + ')')
        if need and not have:
            print(f'   ! edit copies are needed: {why}.')
            try:
                size = estimate(timeline, codec, used_only, pdir / '.estimate')
                free = shutil.disk_usage(pdir).free
                print(f'     {codec} ({CODECS[codec][1]}){" kept parts only" if used_only else ""}: about '
                      f'{fmt_size(size)}; free on this disk: {fmt_size(free)}')
            except SystemExit:
                pass
            print(f'     compare sizes: python run.py export {pdir.name} --estimate\n'
                  f'     make them:     python run.py export {pdir.name} --make-copies [--codec ...] [--used-only]')
    return rdir


def show_estimates(pdir):
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run cut first')
    work = pdir / '.estimate'
    free = shutil.disk_usage(pdir).free
    print(f"-> edit copy sizes for {pdir.name} (recording {fmt_ts(sum(m.get('duration') or 0 for m in timeline['media'].values() if m.get('kind') == 'raw'))}, "
          f"{timeline['width']}x{timeline['height']}); free on this disk: {fmt_size(free)}")
    for codec, (_, what) in CODECS.items():
        full = estimate(timeline, codec, False, work)
        used = estimate(timeline, codec, True, work)
        print(f'   {codec:<13} full {fmt_size(full):>9}   kept parts only {fmt_size(used):>9}   {what}')
    shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--estimate', action='store_true', help='only show how big the edit copies would be')
    ap.add_argument('--make-copies', action='store_true', help='make the edit copies (a long, heavy job)')
    ap.add_argument('--codec', default=None, help='edit copy format (default: settings.json "edit_copy_codec")')
    u = ap.add_mutually_exclusive_group()
    u.add_argument('--used-only', dest='used_only', action='store_true', default=None)
    u.add_argument('--full', dest='used_only', action='store_false', help='copy the whole recording')
    ap.add_argument('--originals', action='store_true', help='point the timeline at your original files')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.estimate:
        show_estimates(pdir)
        return
    export(pdir, a.make_copies, a.codec, a.used_only, a.originals)
    print(f'next: python run.py qa {pdir.name}   then   python run.py resolve {pdir.name}   (opens DaVinci Resolve; '
          'the EditKaro button builds the edit there)')


if __name__ == '__main__':
    main()
