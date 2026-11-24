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

from .common import die, ffmpeg, fmt_size, fmt_ts, load_json, project_dir, rate, save_json, settings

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
    if len({s['fps'] for s in project['sources']}) > 1:
        return True, 'the parts have different frame rates'
    if want in ('yes', 'true', 'on'):
        return True, 'settings.json "resolve_copies": "yes"'
    if want in ('no', 'false', 'off'):
        return False, 'settings.json "resolve_copies": "no"'
    if sys.platform.startswith('linux'):
        return True, "the free DaVinci Resolve on Linux can't read H.264/H.265 picture or AAC sound"
    return False, 'Windows / macOS: Resolve reads your files directly'


def copy_path(pdir, media_id, m, codec, used_only):
    stem = Path(m['path']).stem
    return pdir / 'resolve' / 'media' / f"{stem}.{codec}{'.used' if used_only else ''}.mov"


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


def encode_copy(src, dst, codec, fps, t0=None, dur=None, frames=None):
    """One edit copy (or one stretch of it): intraframe picture, PCM 48 kHz sound, constant frame rate."""
    args = CODECS[codec][0]
    seek = ['-ss', f'{t0:.6f}'] if t0 is not None else []
    length = ['-t', f'{dur:.6f}'] if dur is not None else []
    nfr = ['-frames:v', str(frames)] if frames else []
    r = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *seek, *length, '-i', str(src),
                        '-map', '0:v:0', '-map', '0:a?', '-vf', f'fps={fps.numerator}/{fps.denominator}', *nfr,
                        *args, '-c:a', 'pcm_s16le', '-ar', '48000', '-fps_mode', 'cfr', str(dst)],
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
        if dst.exists() and m.get('edit_copy') == str(dst):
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
                encode_copy(m['path'], piece, codec, fps, t0=a, dur=b - a, frames=fb - fa)
                listing.append(f"file '{piece.name}'\n")
                cmap.append([round(a, 6), round(b, 6), round(float(Fraction(at) / fps), 6)])
                at += fb - fa
                print(f'   {k + 1}/{len(spans)} stretches', flush=True) if (k + 1) % 20 == 0 else None
            (work / 'list.txt').write_text(''.join(listing), encoding='utf-8')
            ffmpeg('-f', 'concat', '-safe', '0', '-i', work / 'list.txt', '-c', 'copy', tmp)
            shutil.rmtree(work, ignore_errors=True)
            m['edit_copy_map'] = cmap
        else:
            encode_copy(m['path'], tmp, codec, fps)
            m['edit_copy_map'] = None
        tmp.replace(dst)
        m['edit_copy'] = str(dst)
        m['edit_copy_codec'] = codec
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


def needs_copy(m):
    """Pictures (JPG/PNG) need no edit copy; every video file does (Linux)."""
    return m.get('kind') != 'still' and bool(m.get('fps'))


def frames(t, fps):
    return int(round(Fraction(t).limit_denominator(100000) * fps))


def otio_url(path):
    if (os.environ.get('EDITKARO_OTIO_PATHS') or PATH_STYLE) == 'url':
        return Path(path).resolve().as_uri()
    return str(Path(path).resolve())


def xml_url(path):
    """FCP 7 XML wants a file URL: file://localhost/... with spaces and Hindi letters %-encoded."""
    p = Path(path).resolve().as_posix()
    if os.name == 'nt' or (len(p) > 1 and p[1] == ':'):
        return 'file://localhost/' + urllib.parse.quote(p, safe='/:')
    return 'file://localhost' + urllib.parse.quote(p, safe='/')


# ---------------------------------------------------------------- OpenTimelineIO

OTIO_COLORS = {'red': 'RED', 'yellow': 'YELLOW', 'blue': 'BLUE', 'purple': 'PURPLE', 'green': 'GREEN'}


def otio_timeline(timeline, name, use_copies, items=None, markers=None, gaps=0.0):
    """The timeline as an opentimelineio Timeline. items: the V1 list (default: the timeline's); markers:
    the timeline markers. gaps: seconds of empty space between clips (removed.otio)."""
    import opentimelineio as otio
    RT, TR = otio.opentime.RationalTime, otio.opentime.TimeRange
    tl_fps = rate(timeline['fps'])
    fr = float(tl_fps)
    items = timeline['tracks']['V1'] if items is None else items
    out = otio.schema.Timeline(name=name)
    out.global_start_time = RT(0, fr)
    v = otio.schema.Track(name='V1', kind=otio.schema.TrackKind.Video)
    a = otio.schema.Track(name='A1', kind=otio.schema.TrackKind.Audio)
    for k, it in enumerate(items):
        path, s_in, s_out, fps, dur = media_for(timeline, it, use_copies)
        f = float(fps)
        n_in, n_out = frames(s_in, fps), frames(s_out, fps)
        for track in (v, a):
            if gaps and k:
                track.append(otio.schema.Gap(source_range=TR(RT(0, fr), RT(int(round(gaps * fr)), fr))))
            ref = otio.schema.ExternalReference(target_url=otio_url(path),
                                                available_range=TR(RT(0, f), RT(frames(dur, fps), f)))
            clip = otio.schema.Clip(name=it.get('name') or Path(path).name, media_reference=ref,
                                    source_range=TR(RT(n_in, f), RT(n_out - n_in, f)))
            if it.get('note'):
                clip.metadata['editkaro'] = {'note': it['note']}
            track.append(clip)
    out.tracks.append(v)
    v2_items = (timeline['tracks'].get('V2') or []) if items is timeline['tracks']['V1'] else []
    if v2_items:                                   # Phase 3: B-roll on V2, gaps where your face shows
        v2 = otio.schema.Track(name='V2', kind=otio.schema.TrackKind.Video)
        at = 0
        for it in sorted(v2_items, key=lambda x: x['rec_f']):
            if it['rec_f'] > at:
                v2.append(otio.schema.Gap(source_range=TR(RT(0, fr), RT(it['rec_f'] - at, fr))))
            path, s_in, s_out, fps, dur = media_for(timeline, it, use_copies)
            f = float(fps)
            n_in = frames(s_in, fps)
            n_len = max(1, int(round(it['len_f'] * f / fr)))
            ref = otio.schema.ExternalReference(target_url=otio_url(path),
                                                available_range=TR(RT(0, f), RT(max(frames(dur, fps), n_in + n_len), f)))
            clip = otio.schema.Clip(name=it.get('label') or Path(path).name, media_reference=ref,
                                    source_range=TR(RT(n_in, f), RT(n_len, f)))
            clip.metadata['editkaro'] = {'plan': it.get('plan'), 'layout': it.get('layout')}
            v2.append(clip)
            at = it['rec_f'] + it['len_f']
        out.tracks.append(v2)
    out.tracks.append(a)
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


def fcp7_xml(timeline, name, use_copies):
    """The timeline as Final Cut Pro 7 XML (xmeml), written directly: the library's writer leaves out
    marker notes, the picture size, the sound format and the link between picture and sound."""
    tl_fps = rate(timeline['fps'])
    W, H = timeline['width'], timeline['height']
    rt = _rate(tl_fps)
    files, out_v, out_a = {}, [], []
    for k, it in enumerate(timeline['tracks']['V1'], 1):
        path, s_in, s_out, fps, dur = media_for(timeline, it, use_copies)
        if path not in files:
            fid = f'file-{len(files) + 1}'
            m = timeline['media'][it['media']]
            files[path] = (fid, (
                f'<file id="{fid}"><name>{escape(Path(path).name)}</name><pathurl>{escape(xml_url(path))}</pathurl>'
                f'{_rate(fps)}<duration>{frames(dur, fps)}</duration>'
                f'<timecode>{_rate(fps)}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
                f'<media><video><samplecharacteristics>{_rate(fps)}<width>{m["width"]}</width><height>{m["height"]}</height>'
                f'<pixelaspectratio>square</pixelaspectratio></samplecharacteristics></video>'
                f'<audio><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics>'
                f'<channelcount>2</channelcount></audio></media></file>'), False)
        fid, full, used = files[path]
        file_xml = f'<file id="{fid}"/>' if used else full
        files[path] = (fid, full, True)
        n_in, n_out = frames(s_in, fps), frames(s_out, fps)
        start, end = it['rec_f'], it['rec_f'] + it['len_f']
        clip_name = escape(Path(path).name)
        links = (f'<link><linkclipref>v-{k}</linkclipref><mediatype>video</mediatype><trackindex>1</trackindex>'
                 f'<clipindex>{k}</clipindex></link>'
                 f'<link><linkclipref>a-{k}</linkclipref><mediatype>audio</mediatype><trackindex>1</trackindex>'
                 f'<clipindex>{k}</clipindex><groupindex>1</groupindex></link>')
        common = (f'<name>{clip_name}</name><enabled>TRUE</enabled><duration>{frames(dur, fps)}</duration>{_rate(fps)}'
                  f'<start>{start}</start><end>{end}</end><in>{n_in}</in><out>{n_out}</out>')
        out_v.append(f'<clipitem id="v-{k}">{common}{file_xml}{links}</clipitem>')
        out_a.append(f'<clipitem id="a-{k}">{common}<file id="{fid}"/>'
                     f'<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>{links}</clipitem>')
    out_v2 = []
    for k, it in enumerate(sorted(timeline['tracks'].get('V2') or [], key=lambda x: x['rec_f']), 1):
        path, s_in, s_out, fps, dur = media_for(timeline, it, use_copies)
        m = timeline['media'][it['media']]
        if path not in files:
            fid = f'file-{len(files) + 1}'
            still = m.get('kind') == 'still'
            files[path] = (fid, (
                f'<file id="{fid}"><name>{escape(Path(path).name)}</name><pathurl>{escape(xml_url(path))}</pathurl>'
                f'{_rate(fps)}<duration>{frames(dur, fps)}</duration>'
                f'<media><video><samplecharacteristics>{_rate(fps)}<width>{m.get("width") or W}</width>'
                f'<height>{m.get("height") or H}</height><pixelaspectratio>square</pixelaspectratio>'
                f'</samplecharacteristics>{"<stillframe>TRUE</stillframe>" if still else ""}</video></media></file>'), False)
        fid, full, used = files[path]
        file_xml = f'<file id="{fid}"/>' if used else full
        files[path] = (fid, full, True)
        n_in = frames(s_in, fps)
        n_len = max(1, int(round(it['len_f'] * float(fps) / float(tl_fps))))
        start, end = it['rec_f'], it['rec_f'] + it['len_f']
        out_v2.append(f'<clipitem id="v2-{k}"><name>{escape(it.get("label") or Path(path).name)}</name><enabled>TRUE</enabled>'
                      f'<duration>{frames(dur, fps)}</duration>{_rate(fps)}<start>{start}</start><end>{end}</end>'
                      f'<in>{n_in}</in><out>{n_in + n_len}</out>{file_xml}</clipitem>')
    v2_track = f'<track>{"".join(out_v2)}</track>' if out_v2 else ''
    markers = ''.join(f'<marker><name>{escape(m["name"])}</name><comment>{escape(m["note"])}</comment>'
                      f'<color>{m["color"].capitalize()}</color><in>{m["frame"]}</in>'
                      f'<out>{m["frame"] + int(round(float(m["dur"]) * float(tl_fps))) if m.get("dur") else -1}</out></marker>'
                      for m in timeline['markers'])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5">'
            f'<sequence id="sequence-1"><name>{escape(name)}</name><duration>{timeline["frames"]}</duration>{rt}'
            f'<timecode>{rt}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
            '<media><video><format><samplecharacteristics>'
            f'{rt}<width>{W}</width><height>{H}</height><pixelaspectratio>square</pixelaspectratio>'
            '<fielddominance>none</fielddominance></samplecharacteristics></format>'
            f'<track>{"".join(out_v)}</track>{v2_track}</video>'
            '<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth>'
            '<samplerate>48000</samplerate></samplecharacteristics></format>'
            f'<track>{"".join(out_a)}</track></audio></media>{markers}</sequence></xmeml>\n')


# ---------------------------------------------------------------- the command

def export(pdir, make=False, codec=None, used_only=None, originals=False, quiet=False):
    import opentimelineio as otio
    cfg = settings()
    project = load_json(pdir / 'project.json', {}) or {}
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run `python run.py cut {pdir.name}` first')
    codec = codec or cfg.get('edit_copy_codec', 'dnxhr_lb')
    if codec not in CODECS:
        die(f'unknown --codec {codec}: one of {", ".join(CODECS)}')
    used_only = bool(cfg.get('edit_copy_used_only', False)) if used_only is None else used_only
    need, why = copies_wanted(project, cfg, originals)
    rdir = pdir / 'resolve'
    rdir.mkdir(exist_ok=True)
    if need and make:
        make_copies(pdir, timeline, codec, used_only)
    have = all(m.get('edit_copy') and os.path.exists(m['edit_copy']) for m in timeline['media'].values() if needs_copy(m))
    use_copies = need and have
    name = f"{project.get('title') or pdir.name} (EditKaro)"
    tl_otio = otio_timeline(timeline, name, use_copies)
    otio.adapters.write_to_file(tl_otio, str(rdir / 'timeline.otio'))
    (rdir / 'timeline.xml').write_text(fcp7_xml(timeline, name, use_copies), encoding='utf-8')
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
                              items=rem, markers=rm_markers, gaps=1.0)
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
                             items=cands, markers=cm, gaps=1.0)
        otio.adapters.write_to_file(tl_c, str(rdir / 'candidates.otio'))
    else:
        (rdir / 'candidates.otio').unlink(missing_ok=True)
    if not quiet:
        print(f"-> {rdir / 'timeline.otio'}\n-> {rdir / 'timeline.xml'}" + (f"\n-> {rdir / 'removed.otio'}" if rem else '')
              + (f"\n-> {rdir / 'candidates.otio'}" if cands else ''))
        print(f"   {len(timeline['tracks']['V1'])} clips"
              + (f" + {len(timeline['tracks'].get('V2') or [])} B-roll on V2" if timeline['tracks'].get('V2') else '')
              + f", {len(timeline['markers'])} markers, "
              f"{fmt_ts(timeline['duration'])}; pointing at "
              + ('the edit copies' if use_copies else 'your original files'))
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
    print(f"-> edit copy sizes for {pdir.name} (recording {fmt_ts(sum(m['duration'] for m in timeline['media'].values()))}, "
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
    print(f'next: python run.py qa {pdir.name}   (then import resolve/timeline.otio in DaVinci Resolve: docs/resolve.md)')


if __name__ == '__main__':
    main()
