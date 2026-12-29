"""Step 7: the automatic check of the result, before you watch it.

    python run.py qa <project>

Like an editor watching the export before handing it over, but done by code:
  FAIL (fix before showing it to anyone):
    * a cut inside a kept word (0.12 s or more into it: Whisper's word times are +-0.1 s);
    * a click at a join (a sudden jump in the sound right at a cut);
    * picture and sound of clean.mp4 not the same length;            (clean.mp4: only when a video is saved, 0.11.0;
    * loudness 3 dB or more off -14 LUFS, or peaks above -1 dBTP;     without one the joins are checked on the edit's
    * a black stretch (0.3 s or more) in clean.mp4;                   sound, loudness on your export: `final`)
    * timeline.otio doesn't read back, or its length differs from clean.mp4 by more than a frame;
    * timeline.xml doesn't parse;
    * the marker count doesn't match the removals (+ unsure decisions);
    * a file the Resolve timeline points at is missing;
    * clean.mp4 or the Resolve files are older than timeline.json (made from an older cut).
  check (look at it): loudness 1.5 dB off; a removal much longer than usual; a very short piece; the voice jumping
    6 dB or more across a join (0.8.0).
    python run.py qa <project> --listen     also hears every join again and checks picture-sound sync (0.8.0:
                                            editkaro/finalcheck.py); its results stay in qa until clean.mp4 changes.
Writes output/<project>/qa.txt. Exit status 1 when anything FAILs.
(The report style and the loudness, peak and black checks come from ClipKaro's clipper/qa.py.)
"""
import argparse
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from fractions import Fraction

from . import gamecut
from .common import die, fmt_ts, load_json, part_zero, project_dir, rate, save_json
from .timeline import INSIDE, word_range

LUFS_TARGET, LUFS_CHECK, LUFS_FAIL, MAX_TP = -14.0, 1.5, 3.0, -1.0
CLICK_RATIO = 12.0       # a jump in the sound this many times bigger than the sound's usual step around it ...
CLICK_MIN = 0.08         # ... and at least this big (full scale = 1.0) is a click
SR = 48000


def media_stats(path):
    """Loudness, true peak and black stretches of clean.mp4 in one ffmpeg pass (the picture scaled
    down first: black is black at any size, and a small picture is much faster to check)."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path),
                        '-vf', 'scale=320:-2,blackdetect=d=0.3:pix_th=0.10',
                        '-af', 'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    err = r.stderr
    lufs = re.findall(r'I:\s+(-?[\d.]+) LUFS', err)
    peak = re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS', err)
    black = [(float(a), float(b)) for a, b in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', err)]
    return {'lufs': float(lufs[-1]) if lufs else None,
            'peak': float(peak[-1]) if peak and peak[-1] != '-inf' else None, 'black': black}


def stream_lengths(path):
    """(picture seconds, sound seconds) of a file."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,duration', '-of', 'csv=p=0',
                        str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    v = a = None
    for ln in r.stdout.split():
        kind, _, d = ln.partition(',')
        try:
            d = float(d)
        except ValueError:
            continue
        if kind == 'video':
            v = d
        elif kind == 'audio':
            a = d
    return v, a


def clicks(path, joins, block=60.0):
    """Joins (clean seconds) where the sound jumps suddenly: the file's sound read in blocks, mono."""
    found = []
    joins = sorted(joins)
    t0 = 0.0
    k = 0
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         stdout=subprocess.PIPE)
    carry = np.zeros(0, np.float32)
    while k < len(joins):
        buf = p.stdout.read(int(block * SR) * 4)
        if not buf:
            break
        x = np.concatenate([carry, np.frombuffer(buf[:len(buf) // 4 * 4], np.float32)])
        end = t0 + len(x) / SR
        while k < len(joins) and joins[k] < end - 0.06:
            c = int(round((joins[k] - t0) * SR))
            win = x[max(0, c - 2400):c + 2400]            # +-50 ms
            if len(win) > 200:
                d = np.abs(np.diff(win))
                mid = len(win) // 2
                near = d[max(0, mid - 48):mid + 48]        # +-1 ms around the join
                rest = np.concatenate([d[:max(0, mid - 96)], d[mid + 96:]])
                usual = float(np.percentile(rest, 99)) if len(rest) else 0.0
                if near.size and near.max() >= CLICK_MIN and near.max() > CLICK_RATIO * max(usual, 1e-4):
                    found.append(joins[k])
            k += 1
        keep = int(0.1 * SR)                               # keep a little, so a join near a block edge is seen whole
        carry = x[-keep:]
        t0 = end - len(carry) / SR
    p.stdout.close()
    p.kill()
    p.wait()
    return found


def sound_checks(pdir, timeline, path, fail, look, ok):
    """The checks of the edit's sound at its joins: clicks, one take louder than the next (0.8.0), and the joins heard
    again (qa --listen, when done). path: clean.mp4, or (0.11.0, no video saved) check/edit-sound.wav."""
    joins = [it['rec_in'] for it in timeline['tracks']['V1'][1:]]
    bad = clicks(path, joins)
    if bad:
        fail.append(f"a click at {len(bad)} join(s): {', '.join(fmt_ts(t) for t in bad[:5])}")
    else:
        ok.append(f'no clicks at the {len(joins)} joins')
    from .finalcheck import decode, level_jumps, take_joins
    tj = take_joins(timeline, load_json(pdir / 'removals.json', []) or [])
    jumps = level_jumps(decode(path), tj) if tj else []
    for t, d0, d1 in jumps[:8]:
        look.append(f'the voice jumps {abs(d1 - d0):.0f} dB where one take meets the next at {fmt_ts(t)} '
                    f'({d0:.0f} -> {d1:.0f} dB): said louder or softer the second time? (in Resolve: that clip\'s volume)')
    if len(jumps) > 8:
        look.append(f'... and {len(jumps) - 8} more joins where the voice jumps')
    if not jumps and tj:
        ok.append(f'the voice keeps its level where one take meets the next ({len(tj)} joins)')
    from .finalcheck import lines as listen_lines
    lf, ll, lo = listen_lines(pdir)
    fail += lf
    look += ll
    ok += lo


def path_of_url(url):
    from .export import path_of_url as back           # 0.14.0: Windows drive letters and network shares too
    return back(url)


def cuts_inside_words(pdir, timeline, words=None):
    """[(side, word, clean seconds)]: a piece of the recording (V1) that starts or ends inside a kept word (2.0.0: the
    critic's facts use it too)."""
    srcs = (load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or []
    if words is None:
        words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    fps = rate(timeline['fps'])
    starts = [w['s'] for w in words]
    out = []
    for it in timeline['tracks']['V1']:
        part = timeline['media'][it['media']].get('part', 0)
        off = part_zero(srcs[part]) if part < len(srcs) else 0.0     # src_in/src_out are file times
        for edge, side, f in ((it['src_in'] + off, 'starts', it.get('rec_f', 0)),
                              (it['src_out'] + off, 'ends', it.get('rec_f', 0) + it.get('len_f', 0))):
            lo, hi = word_range(words, edge, edge, starts)
            w = next((w for w in words[lo:hi] if w['s'] + INSIDE < edge < w['e'] - INSIDE and not w.get('unsure')), None)
            if w:
                out.append((side, w, float(Fraction(f) / fps)))
    return out


def check(pdir):
    project = load_json(pdir / 'project.json', {}) or {}
    timeline = load_json(pdir / 'timeline.json')
    words = load_json(pdir / 'transcript' / 'words.json') or []
    removals = load_json(pdir / 'removals.json') or []
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run cut first')
    fail, look, ok = [], [], []
    tl_fps = rate(timeline['fps'])
    frame = float(1 / tl_fps)
    # when `cut` built the timeline (not the file's date: `export --make-copies` writes timeline.json too)
    from datetime import datetime
    try:
        built = datetime.fromisoformat(timeline['built']).timestamp()
    except (KeyError, ValueError):
        built = (pdir / 'timeline.json').stat().st_mtime

    # 1. no cut inside a kept word
    inside = [f"a piece {side} inside the word \"{w['w']}\" at {fmt_ts(w['s'])}"
              for side, w, _ in cuts_inside_words(pdir, timeline, words)]
    (fail.extend(inside[:5]) if inside else ok.append('no cut inside a word'))

    # 2. the saved video, clean.mp4 (0.11.0: made only when you ask, or with settings "save_video": "always"); without
    #    one, the joins are checked on the edit's sound (check/edit-sound.wav) and loudness on your final export
    from .handoff import edit_sound, save_always, saved_video
    clean = pdir / 'clean.mp4'
    current = saved_video(pdir, timeline)
    if not clean.exists() and save_always():
        fail.append(f'no clean.mp4: python run.py render {pdir.name}')
    elif clean.exists() and not current:
        (fail if save_always() else look).append(
            f'the saved video (clean.mp4) is older than the edit: python run.py render {pdir.name} saves it again')
    if not current:
        snd = edit_sound(pdir, timeline)
        ok.append('no video saved (it is made only when you ask): the joins are checked on the edit\'s sound; '
                  'loudness and peaks on your final export (python run.py final)')
        sound_checks(pdir, timeline, snd, fail, look, ok)
    else:
        v, a = stream_lengths(clean)
        if v is None or a is None:
            fail.append('clean.mp4 has no picture or no sound')
        else:
            want = timeline['duration']
            if abs(v - a) > frame + 0.05:
                fail.append(f'picture {v:.2f} s and sound {a:.2f} s are not the same length')
            elif abs(v - want) > frame + 1e-3:
                fail.append(f'clean.mp4 is {v:.3f} s, the timeline {want:.3f} s (more than a frame apart)')
            else:
                ok.append(f'picture and sound the same length ({fmt_ts(v)}, timeline +-1 frame)')
        ms = media_stats(clean)
        if ms['lufs'] is None:
            fail.append('could not measure the loudness')
        elif abs(ms['lufs'] - LUFS_TARGET) > LUFS_FAIL:
            fail.append(f"loudness {ms['lufs']:.1f} LUFS (should be about {LUFS_TARGET:.0f})")
        elif abs(ms['lufs'] - LUFS_TARGET) > LUFS_CHECK:
            look.append(f"loudness {ms['lufs']:.1f} LUFS, a little off {LUFS_TARGET:.0f}")
        else:
            ok.append(f"loudness {ms['lufs']:.1f} LUFS")
        if ms['peak'] is not None and ms['peak'] > MAX_TP:
            fail.append(f"peaks at {ms['peak']:.1f} dBFS (the limit is {MAX_TP:.0f})")
        elif ms['peak'] is not None:
            ok.append(f"peaks {ms['peak']:.1f} dBFS")
        if timeline.get('voice_only'):                   # EK-032: the voice alone; the pictures are in preview.mp4
            ok.append('clean.mp4 is only the voice under a plain picture (the video itself: preview.mp4, or your export)')
        elif ms['black']:
            fail.append(f"black picture at {', '.join(f'{fmt_ts(x)}-{fmt_ts(y)}' for x, y in ms['black'][:3])}")
        else:
            ok.append('no black frames')
        sound_checks(pdir, timeline, clean, fail, look, ok)

    # 3. the Resolve files
    rdir = pdir / 'resolve'
    otio_path, xml_path = rdir / 'timeline.otio', rdir / 'timeline.xml'
    if not otio_path.exists() or not xml_path.exists():
        fail.append(f'no Resolve files: python run.py export {pdir.name}')
    else:
        if min(otio_path.stat().st_mtime, xml_path.stat().st_mtime) < built - 1:
            fail.append(f'the Resolve files are older than timeline.json: python run.py export {pdir.name}')
        try:
            import opentimelineio as otio
            t = otio.adapters.read_from_file(str(otio_path))
            dur = t.duration().to_seconds()
            from .timeline import front_frames, stop_frames
            from .export import end_frames
            outro_s = float(Fraction(end_frames(timeline) + front_frames(timeline) + stop_frames(timeline, finished=True)) / rate(timeline['fps']))
            if abs(dur - timeline['duration'] - outro_s) > frame + 1e-3:
                fail.append(f'timeline.otio is {dur:.3f} s long, the timeline {timeline["duration"] + outro_s:.3f} s')
            else:
                ok.append(f'timeline.otio reads back ({len(list(t.tracks[0].find_clips()))} clips with their sound, '
                          f'{fmt_ts(dur)}' + (', with the outro' if timeline.get('outro') else '')
                          + (', with the cold open' if timeline.get('cold_open') else '') + ')')
            if current:
                v, _ = stream_lengths(clean)
                if v is not None and abs(v + outro_s - dur) > frame + 1e-3:
                    fail.append(f'timeline.otio ({dur:.3f} s) and clean.mp4 ({v:.3f} s) differ by more than a frame')
            n_mark = len(t.tracks.markers)
            missing = sorted({path_of_url(c.media_reference.target_url) for c in t.find_clips()
                              if not Path(path_of_url(c.media_reference.target_url)).exists()})
            if missing:
                fail.append(f"the timeline points at file(s) that don't exist: {', '.join(missing[:3])}")
            else:
                ok.append('every file the timeline points at exists')
        except Exception as e:
            fail.append(f'timeline.otio does not read back: {type(e).__name__}: {e}')
            n_mark = None
        try:
            root = ET.parse(xml_path).getroot()
            from .export import lanes, placeholders_needed, v1_pieces
            from .timeline import with_cold_open
            shown = with_cold_open(timeline)                # the cold open (if chosen) is in front in the files
            tracks = root.findall('.//video/track')         # V1 (cut at Phase 4's zooms), then V2-V4 when used
            got = [len(t.findall('clipitem')) for t in tracks]
            cards = len(placeholders_needed(shown))   # 0.9.3: the purple card clips on V2 are in the files only
            want = [len(v1_pieces(shown))] + [len(shown['tracks'].get(k) or []) + (cards if k == 'V2' else 0)
                                              for k, _, _ in lanes(shown, 'video')[1:] if shown['tracks'].get(k) or (k == 'V2' and cards)]
            if got != want:
                fail.append(f"timeline.xml has {' + '.join(map(str, got))} video clips (V1, V2 ...), "
                            f"the timeline {' + '.join(map(str, want))}")
            else:
                ok.append(f"timeline.xml parses ({' + '.join(map(str, got))} clips)")
        except ET.ParseError as e:
            fail.append(f'timeline.xml does not parse: {e}')
        active = [r for r in removals if not r.get('restored')]
        unsure_kept = [m for m in timeline['markers'] if m['kind'] == 'unsure-kept']
        want = len(active) + len(unsure_kept)
        base = [m for m in timeline['markers'] if m.get('by') not in ('broll', 'polish')]   # Phases 3-4: checked below
        if len(base) != want:
            fail.append(f"{len(base)} markers, but {len(active)} removals + {len(unsure_kept)} unsure")
        elif n_mark is not None and n_mark != len(timeline['markers']):
            fail.append(f"timeline.otio has {n_mark} markers, expected {len(timeline['markers'])}")
        else:
            ok.append(f'{want} markers = {len(active)} removals + {len(unsure_kept)} unsure decisions')

    # 4. things to look at
    for r in removals:
        a, b = r['range']
        if not r.get('restored') and b - a > 60 and r['kind'] not in ('dead air', 'shorter') and r['kind'] not in gamecut.WHY:
            look.append(f"removal #{r['num']} is {b - a:.0f} s long ({fmt_ts(a)}): on purpose?")
    short = [it for it in timeline['tracks']['V1'] if it['len_f'] * frame < 0.3]
    if short:
        look.append(f'{len(short)} piece(s) shorter than 0.3 s (first at {fmt_ts(short[0]["rec_in"])} in the clean video)')
    broll_checks(pdir, timeline, frame, fail, look, ok)
    if timeline.get('polish'):
        polish_checks(pdir, timeline, fail, look, ok)
    return fail, look, ok


def broll_checks(pdir, timeline, frame, fail, look, ok):
    """Phase 3: the B-roll files are there and long enough, nothing overlaps on V2, every marker has its to-do
    line, every placed piece is credited."""
    from .gameviews import broll_tracks
    v2 = broll_tracks(timeline).get('V2') or []          # (EK-028: the blurred game behind his face is no B-roll)
    bm = [m for m in timeline['markers'] if m.get('by') == 'broll']
    if not v2 and not bm:
        return
    bad = []
    for it in v2:
        m = timeline['media'][it['media']]
        if not os.path.exists(m['path']):
            bad.append(f"{it.get('plan')}: {m['path']} is missing")
        elif m.get('duration') and it['src_out'] > m['duration'] + 0.05:
            bad.append(f"{it.get('plan')}: needs up to {it['src_out']:.1f} s of a {m['duration']:.1f} s piece")
    fail.extend(bad)
    spans = sorted((it['rec_f'], it['rec_f'] + it['len_f'], it.get('plan')) for it in v2)
    over = [(a[2], b[2]) for a, b in zip(spans, spans[1:]) if b[0] < a[1]]
    for a, b in over:
        fail.append(f'B-roll {a} and {b} overlap on V2')
    todo = (pdir / 'todo.md').read_text(encoding='utf-8') if (pdir / 'todo.md').exists() else ''
    missing = [m['id'] for m in bm if m['color'] in ('purple', 'blue') and f"{m['id']} at" not in todo]
    if missing:
        fail.append(f"marker(s) without a line in todo.md: {', '.join(missing)}")
    credits = (pdir / 'credits.md').read_text(encoding='utf-8') if (pdir / 'credits.md').exists() else ''
    uncredited = [it.get('plan') for it in v2 if f"- {it.get('plan')} at" not in credits and not it.get('fill')]
    if uncredited:
        fail.append(f"placed but not in credits.md: {', '.join(uncredited)}")
    from . import voiceonly
    if voiceonly.on(timeline):                           # EK-032: only his voice: every second has a picture
        fps, clock = rate(timeline['fps']), lambda f: fmt_ts(float(Fraction(f) / rate(timeline['fps'])))
        empty = [(a, b) for a, b in voiceonly.open_frames(timeline)]
        if empty:
            fail.append(f"no picture at {', '.join(f'{clock(a)}-{clock(b)}' for a, b in empty[:5])} (only the dark recording is there): "
                        f'python run.py broll {pdir.name} --place')
        else:
            ok.append(f'only a voice: every one of its {float(Fraction(timeline["frames"]) / fps):.0f} seconds has a picture')
        if timeline.get('holes'):
            look.append(f"no picture of its own at {', '.join(clock(h['f0']) for h in timeline['holes'][:8])} (the pictures around it go on)")
    from .broll import FLASH, MIN_BROLL
    from .common import settings
    flash = float(settings().get('broll_flash', FLASH) or 0) or MIN_BROLL       # 1.1.0: short flashes are allowed
    others = [it for it in v2 if not it.get('ring')]     # 1.1.1: a ring's photos come quickly on purpose, and stay
    shorts = [it.get('plan') for it in others if it['len_f'] * frame < min(flash, MIN_BROLL) - frame]
    flashes = [it.get('plan') for it in others if it.get('plan') not in shorts and it['len_f'] * frame < MIN_BROLL - frame]
    if shorts:
        look.append(f"B-roll shorter than {min(flash, MIN_BROLL):g} s: {', '.join(shorts)}")
    if flashes:
        ok.append(f"{len(flashes)} quick flash(es) under 1 s (their shot is that short, or a planned burst): "
                  f"{', '.join(flashes)}")
    if not (bad or over or missing or uncredited):
        ok.append(f"B-roll: {len(v2)} on V2, {sum(m['color'] == 'purple' for m in bm)} still needed, "
                  f"{sum(m['color'] == 'blue' for m in bm)} GIF slot(s); files, overlaps, todo.md and credits.md checked")


def polish_checks(pdir, timeline, fail, look, ok):
    """Phase 4: the preview's loudness and peak, the music dipping under the voice, no sound effect louder than the
    voice, every file on V3/V4/A2/A3 there, and the one-click plan for Resolve."""
    import soundfile as sf
    from .handoff import save_always
    pv = pdir / 'preview.mp4'
    sig = (timeline.get('polish') or {}).get('sig')
    if not pv.exists():                                    # 1.1.0: like clean.mp4 (0.11.0), made only when you ask
        if save_always():
            fail.append(f'no preview.mp4: python run.py render {pdir.name}')
        else:
            ok.append('no preview saved (it is made only when you ask): loudness and peaks on your final export '
                      f'(python run.py final {pdir.name})')
    elif sig and (load_json(pdir / '.preview.json', {}) or {}).get('sig') != sig:
        (fail if save_always() else look).append(
            f'preview.mp4 does not show the latest polish: python run.py render {pdir.name} saves it again')
    else:
        ms = media_stats(pv)
        if ms['lufs'] is None or abs(ms['lufs'] - LUFS_TARGET) > LUFS_CHECK:
            fail.append(f"preview.mp4 loudness {ms['lufs']} LUFS (should be about {LUFS_TARGET:.0f})")
        elif ms['peak'] is not None and ms['peak'] > MAX_TP:
            fail.append(f"preview.mp4 peaks at {ms['peak']:.1f} dBFS (the limit is {MAX_TP:.0f})")
        else:
            ok.append(f"preview.mp4 (voice + music + sounds): {ms['lufs']:.1f} LUFS, peaks {ms['peak']:.1f} dBFS")
        if timeline.get('voice_only'):                   # EK-032: the pictures are the video
            (fail.append(f"black picture in preview.mp4 at {', '.join(f'{fmt_ts(x)}-{fmt_ts(y)}' for x, y in ms['black'][:3])}")
             if ms['black'] else ok.append('no black frames in preview.mp4'))
    missing = [it.get('label') or it['media'] for k in ('V3', 'V4', 'V5', 'V6', 'A2', 'A3') for it in timeline['tracks'].get(k) or []
               if not Path(timeline['media'][it['media']]['path']).exists()]
    if missing:
        fail.append(f"polish file(s) missing: {', '.join(missing[:5])} (python run.py polish {pdir.name} --build)")
    fps = rate(timeline['fps'])
    bed = [it for it in timeline['tracks'].get('A2') or [] if it.get('kind') != 'fun_music']        # (EK-041: a moment's music is at its level already)
    if bed:                                                # measured by polish --build: dry music vs ducked, under the voice
        duck = bed[0].get('duck_db')
        if duck is None:
            ok.append('the music under your voice: not measured (they never meet)')
        else:
            (ok if duck >= 6 else fail).append(f'the music is {duck:.1f} dB lower while you speak'
                                               + ('' if duck >= 6 else ' (should be at least 6)'))
    sfx = timeline['tracks'].get('A3') or []
    if sfx:
        voice_peak = (media_stats(pdir / 'clean.mp4') or {}).get('peak') if (pdir / 'clean.mp4').exists() else None
        loud = []
        for it in sfx:
            y, _ = sf.read(timeline['media'][it['media']]['path'], always_2d=True)
            pk = 20 * np.log10(np.abs(y).max() + 1e-9)
            if voice_peak is not None and pk > voice_peak + 0.5:
                loud.append(f"{it.get('id')} ({pk:.1f} dB)")
        (look.append(f"sound(s) louder than your voice's peak ({voice_peak:.1f} dB): {', '.join(loud)}") if loud else
         ok.append(f'{len(sfx)} sound effect(s), none louder than your voice'))
    plan = load_json(pdir / 'resolve' / 'edit.json')
    if plan:
        from .export import lanes, placeholders_needed, v1_pieces
        from .timeline import with_cold_open
        shown = with_cold_open(timeline)                # the cold open's clips are in the plan too
        want = len(v1_pieces(shown)) + sum(len(shown['tracks'].get(k) or []) for kind in ('video', 'audio')
                                           for k, _, _ in lanes(shown, kind)[1:])
        want += len(placeholders_needed(shown))        # 0.9.3: the purple card clips
        n = sum(1 for c in plan['clips'] if not c.get('voice'))   # 0.14.0: the cleaned voice's A1 clips come extra
        (ok.append(f"edit.json: {n} clips for the one-click build in Resolve") if n == want else
         fail.append(f"edit.json has {n} clips, the timeline {want}: python run.py export {pdir.name}"))
    for ln in (timeline.get('polish') or {}).get('report') or []:
        if 'skipped' in ln or 'longer than' in ln:
            look.append('polish: ' + ln)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--listen', action='store_true',
                    help='also hear every join again with the speech model and check picture-sound sync (a minute or two)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.listen:
        from .finalcheck import listen
        timeline = load_json(pdir / 'timeline.json')
        if not timeline:
            die(f'no timeline.json in {pdir.name}')
        listen(pdir, timeline)
    fail, look, ok = check(pdir)
    state = 'FAIL' if fail else 'check' if look else 'ok'
    head = f'# Quality check of {pdir.name}: {state} ({len(fail)} to fix, {len(look)} to look at)'
    rows = [head, ''] + [f'FAIL   {x}' for x in fail] + [f'check  {x}' for x in look] + [f'ok     {x}' for x in ok]
    (pdir / 'qa.txt').write_text('\n'.join(rows) + '\n', encoding='utf-8')
    from .storyboard import sig                          # EK-042: which edit was checked (autopilot asks for this one)
    if edit := load_json(pdir / 'timeline.json'):
        save_json(pdir / 'qa.json', {'sig': sig(edit), 'fail': len(fail), 'look': len(look)})
    for r in rows:
        print(r if r.startswith('#') else '   ' + r)
    print(f"-> {pdir / 'qa.txt'}")
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
