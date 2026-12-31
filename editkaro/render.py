"""Step 5: clean.mp4, a preview of the clean cut that anyone can watch.

    python run.py render <project>
    options: --jump-zoom / --no-jump-zoom   (default: settings.json "jump_zoom")
             --encoder auto|card|nvenc|x264 --size 1080 (a smaller preview of a 4K recording)

Same picture size and frame rate as your recording; H.264 picture (the NVIDIA encoder when it works)
and AAC sound evened to -14 LUFS (YouTube's loudness) with a peak limiter. Always made from your
original files (never from the Resolve edit copies).

"jump zoom": a jump cut is a cut inside one continuous shot of you, so the picture jumps a little. A
subtle zoom-in on every other piece hides the jump. 0.12.1: the Resolve timeline gets it too (an Inspector zoom on
those clips; settings "jump_zoom_resolve": false = plain cuts there). After Phase 4 (`polish --build`), the timeline's
own zooms are used instead (punch-ins centred on your face, and the jump zoom), here and in Resolve.

How (memory stays small for any length): the picture is made in chunks of pieces, each one ffmpeg run
that picks the kept frames by number (frame-exact); the sound is cut sample-exact in Python with a
short fade at every join, then evened and limited once. Audio fades and the loudness chain come from
ClipKaro's cut.piece_fades and edit.mix_audio / encode_audio (same owner, MIT).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import card as hw, chips
from .common import die, ffmpeg, fmt_ts, load_json, project_dir, rate, settings

CHUNK_S = 150.0          # source seconds one ffmpeg run reads at most (decoding is the cost, memory stays small)
CHUNK_PIECES = 60        # ... and at most this many pieces (the frame-picking expression stays short)
SR = 48000
AAC_RATE = '192k'
LIMIT_DB, MAX_PEAK_DB = -2.0, -1.2    # the limiter's ceiling; the highest true peak allowed after AAC
LUFS = -14.0
ZOOM_Y = 0.40            # the zoom centres a little above the middle: faces sit in the upper half

# (from ClipKaro's edit.py: the NVIDIA encoder at -cq 23 matched libx264 -crf 18 in picture quality, 3x faster)
X264 = ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18']
NVENC = chips.MAKES['nvidia']['save']
_ENCODER = {}


def video_encoder(want='auto', height=1080, job='save-video', src=None):
    """(ffmpeg arguments, name): auto = the NVIDIA encoder if a test encode works, else libx264. job: which video job of
    card.py (JOBS; the stopwatch). EK-038: another make's encoder where it earned it here (src: what it is tried with);
    "card": the card's encoder, whoever made it, also where it isn't faster."""
    want = str(os.environ.get('EDITKARO_ENCODER') or want or 'auto').lower()
    if chips.others() and want in ('auto', 'card'):
        args = hw.encodes(job, 'upload' if job == 'upload-video' else 'save', height, src, anyway=want == 'card')
        if args:
            return args, args[1]
    if want not in _ENCODER:
        ok = want in ('auto', 'nvenc', 'card') and chips.make() == 'nvidia' and hw.writes('h264_nvenc')
        _ENCODER[want] = (NVENC, 'h264_nvenc') if ok else (X264, 'libx264')
    args, name = _ENCODER[want]
    hw.used(job, name == 'h264_nvenc')
    if name == 'libx264' and height > 1200:
        args = [a if a != 'medium' else 'fast' for a in args]     # 4K on the processor: a faster preset
    return args, name


def chunks(items, timeline):
    """Consecutive pieces of one file, at most CHUNK_S seconds of it and CHUNK_PIECES pieces each (1.2.0: and inside
    one stretch of its blurred copy, when the background blur is on)."""
    from .bgblur import stretch_of
    out = []

    def copy_part(it):
        m = timeline['media'][it['media']]
        return stretch_of(m, it['src_in'], it['src_out']) if m.get('blur_copy') else None
    for it in items:
        if out and out[-1][-1]['media'] == it['media'] and it['src_out'] - out[-1][0]['src_in'] <= CHUNK_S \
                and len(out[-1]) < CHUNK_PIECES and it['src_in'] >= out[-1][-1]['src_out'] - 1e-6 \
                and copy_part(it) == copy_part(out[-1][0]):
            out[-1].append(it)
        else:
            out.append([it])
    return out


def zoom_flags(items, on):
    """True for every other piece (the zoomed ones), when jump zoom is on. Two pieces from one take
    joined by a removal or a shortened pause are a jump cut: alternate wide and close."""
    return [bool(on) and k % 2 == 1 for k in range(len(items))]


def frames_expr(ranges):
    return '+'.join(f'between(n,{a},{b})' for a, b in ranges)


def piecewise(spans, default):
    """An ffmpeg expression: value v while the frame number n is inside [a, b] of one of the spans [(a, b, v)]."""
    e = str(default)
    for a, b, v in reversed(spans):
        e = f'if(between(n,{a},{b}),{v},{e})'
    return e


def chunk_zooms(chunk, zoom_list):
    """Phase 4's zoom stretches inside one chunk, in the chunk's own frame numbers: [(n0, n1, scale, cx, cy)]."""
    r0 = chunk[0]['rec_f']
    r1 = chunk[-1]['rec_f'] + chunk[-1]['len_f']
    out = []
    for z in zoom_list:
        a, b = max(z['f0'], r0), min(z['f1'], r1)
        if b > a and z['scale'] > 1.0:
            out.append((a - r0, b - r0 - 1, z['scale'], z['cx'], z['cy']))
    return out


def video_chunk(src, chunk, zooms, tl_fps, W, H, scale, enc_args, out_path, zoom_spans=None, shift=0.0):
    """One chunk of pieces -> an H.264 file with exactly sum(len_f) frames. zooms: Phase 1's jump zoom (every
    other piece); zoom_spans: Phase 4's zooms [(n0, n1, scale, cx, cy)], each centred on its own point. shift: src is
    a blurred copy where the recording's second t is at t + shift (1.2.0)."""
    t0 = chunk[0]['src_in']
    t1 = chunk[-1]['src_out']
    sel, zsel, n = [], [], 0
    for it, z in zip(chunk, zooms):
        r = int(round(Fraction(it['src_in'] - t0).limit_denominator(100000) * tl_fps))
        sel.append((r, r + it['len_f'] - 1))
        if z:
            zsel.append((n, n + it['len_f'] - 1))
        n += it['len_f']
    vf = [f'fps={tl_fps.numerator}/{tl_fps.denominator}', f"select='{frames_expr(sel)}'", 'setpts=N/FRAME_RATE/TB',
          f'scale={W}:{H}:force_original_aspect_ratio=decrease', f'pad={W}:{H}:(ow-iw)/2:(oh-ih)/2']
    if zoom_spans:
        z = piecewise([(a, b, s) for a, b, s, _, _ in zoom_spans], 1)
        cx = piecewise([(a, b, x) for a, b, _, x, _ in zoom_spans], 0.5)
        cy = piecewise([(a, b, y) for a, b, _, _, y in zoom_spans], 0.5)
        vf += [f"scale=w='trunc({W}*{z}/2)*2':h='trunc({H}*{z}/2)*2':eval=frame",
               f"crop={W}:{H}:'clip({cx}*iw-{W}/2,0,iw-{W})':'clip({cy}*ih-{H}/2,0,ih-{H})'"]
    elif zsel:
        z = f'if({frames_expr(zsel)},{scale},1)'
        vf += [f"scale=w='trunc({W}*{z}/2)*2':h='trunc({H}*{z}/2)*2':eval=frame",
               f"crop={W}:{H}:'(iw-{W})/2':'(ih-{H})*{ZOOM_Y}'"]
    vf += ['format=yuv420p']
    # a quarter frame early: a phone stamps its frames a hair early (frame 120 of a 60 fps video at 1.9998 s), and
    # seeking to exactly 2.0 skipped it: the picture ran one frame ahead of the sound (0.10.1)
    seek = max(0.0, t0 + shift - 0.25 / float(tl_fps))
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-ss', f'{seek:.6f}', '-t', f'{t1 + shift - seek + 0.5:.6f}',
           '-i', src, '-map', '0:v:0', '-an', '-vf', ','.join(vf), '-frames:v', str(n),
           '-r', f'{tl_fps.numerator}/{tl_fps.denominator}', *enc_args, '-video_track_timescale', '90000', str(out_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        die('video render failed:\n' + '\n'.join(r.stderr.strip().splitlines()[-12:]))
    return n


def read_audio(src, t0, t1, track=0):
    """Stereo 48 kHz float32 samples of a file's sound between t0 and t1 (source seconds)."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t0:.6f}', '-t', f'{t1 - t0:.6f}', '-i', src,
                        '-map', f'0:a:{track}', '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    return x[:len(x) // 2 * 2].reshape(-1, 2)


def fade(x, f_in, f_out):
    """Quarter-sine fades in and out (seconds) on a block of samples."""
    n = len(x)
    if not n:
        return x
    x = x.copy()
    a = min(n, int(round(f_in * SR)))
    if a > 1:
        x[:a] *= np.sin(np.linspace(0, np.pi / 2, a, dtype=np.float32))[:, None]
    b = min(n, int(round(f_out * SR)))
    if b > 1:
        x[-b:] *= np.cos(np.linspace(0, np.pi / 2, b, dtype=np.float32))[:, None]
    return x


LEVEL_RAMP_S = 0.03           # 1.1.3: a voice turned down or up gets there in this long


def with_levels(piece, it, levels, tl_fps):
    """1.1.3: one clip's sound with Phase 4's "voice" changes (timeline 'voice_levels': [{f0, f1, db}] in timeline
    frames) where they overlap it, each with short ramps, as the Resolve clips' volumes play it."""
    if not levels or not len(piece):
        return piece
    n = len(piece)
    env = np.ones(n, np.float32)
    ramp = max(1, int(LEVEL_RAMP_S * SR))
    for v in levels:
        a, b = max(v['f0'], it['rec_f']), min(v['f1'], it['rec_f'] + it['len_f'])
        if b <= a:
            continue
        i0 = int(round(Fraction(a - it['rec_f']) / tl_fps * SR))
        i1 = min(n, int(round(Fraction(b - it['rec_f']) / tl_fps * SR)))
        g = np.float32(10 ** (float(v['db']) / 20))
        k = np.arange(n)
        up = np.clip((k - (i0 - ramp)) / ramp, 0, 1) if i0 > 0 else np.ones(n)   # already there at the clip's start
        down = np.clip(((i1 + ramp) - k) / ramp, 0, 1) if i1 < n else np.ones(n)
        env *= (1 + (g - 1) * np.minimum(up, down)).astype(np.float32)
    return piece * env[:, None]


def write_voice(timeline, out_wav, sound=None):
    """The kept sound, cut to the sample at the timeline's frames, with fades: a raw stereo wav. sound(media): the file
    to take a recording's sound from (0.10.0: its cleaned voice, voice/part-NN.wav, when it has one)."""
    import soundfile as sf
    tl_fps = rate(timeline['fps'])
    media = timeline['media']
    items = timeline['tracks']['A1']
    with sf.SoundFile(str(out_wav), 'w', samplerate=SR, channels=2, subtype='FLOAT') as out:
        for ch in chunks(items, timeline):
            src = sound(media[ch[0]['media']]) if sound else media[ch[0]['media']]['path']
            t0, t1 = ch[0]['src_in'], ch[-1]['src_out']
            x = read_audio(src, t0, t1 + 0.05)
            for it in ch:
                s0 = int(round(Fraction(it['rec_f']) / tl_fps * SR))
                s1 = int(round(Fraction(it['rec_f'] + it['len_f']) / tl_fps * SR))
                a = int(round((it['src_in'] - t0) * SR))
                piece = x[a:a + (s1 - s0)]
                if len(piece) < s1 - s0:                    # sound shorter than the picture: silence
                    piece = np.concatenate([piece, np.zeros((s1 - s0 - len(piece), 2), np.float32)])
                if it.get('gain_db'):                       # 1.1.0: a take much louder or softer than the next, evened
                    piece = piece * np.float32(10 ** (float(it['gain_db']) / 20))
                piece = with_levels(piece, it, timeline.get('voice_levels'), tl_fps)
                out.write(fade(piece, it.get('fade_in', 0.01), it.get('fade_out', 0.03)))
    return out_wav


def true_peak(path):
    """The true peak (dBFS) of a file's sound, or None. (ClipKaro's edit.true_peak)"""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-af',
                        'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    m = re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS', r.stderr)
    return float(m[-1]) if m and m[-1] != '-inf' else None


def integrated(path):
    """A file's integrated loudness (LUFS), or None."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-af', 'ebur128=framelog=quiet', '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    return float(m[-1]) if m else None


VOICE_CHAIN = 'highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2'


def finish_audio(wav, out_m4a, duration, pre=None):
    """Evened to -14 LUFS the way a mixing engineer does it: measure first, then ONE fixed gain for the whole file,
    then a true-peak limiter, as AAC (a one-pass loudnorm rides the gain up and down instead: knowledge/sound.md L2).
    The AAC encoder can add 2-3 dB of peak to harsh sound, so the encoded file is measured: a peak too high lowers the
    limiter, a loudness more than 0.7 LU off corrects the gain, and it is encoded again (at most 4 tries).
    pre: a filter chain applied first (the voice's high-pass and compressor)."""
    src = Path(wav)
    if pre:
        src = Path(out_m4a).with_name(Path(out_m4a).stem + '-pre.wav')
        ffmpeg('-i', wav, '-af', pre, '-c:a', 'pcm_f32le', src)
    level = integrated(src)
    gain = 0.0 if level is None or level < -70 else min(30.0, LUFS - level)
    limit = LIMIT_DB
    for _ in range(4):
        chain = (f'volume={gain:.2f}dB,aresample={SR},'
                 f'alimiter=limit={10 ** (limit / 20):.4f}:attack=5:release=50:level=false:latency=true,'
                 f'atrim=0:{duration:.6f}')
        ffmpeg('-i', src, '-af', chain, '-c:a', 'aac', '-b:a', AAC_RATE, out_m4a)
        peak, got = true_peak(out_m4a), integrated(out_m4a)
        if peak is not None and peak > MAX_PEAK_DB:
            limit -= peak - MAX_PEAK_DB + 0.3
            continue
        if got is not None and level is not None and level > -70 and abs(got - LUFS) > 0.7:
            gain += LUFS - got
            continue
        break
    if pre:
        src.unlink(missing_ok=True)
    return out_m4a


def encode_audio(voice_wav, out_m4a, duration):
    """The voice (high-pass, gentle compression), evened to -14 LUFS and limited, as AAC."""
    return finish_audio(voice_wav, out_m4a, duration, pre=VOICE_CHAIN)


def render(pdir, jump_zoom=None, encoder=None, size=None, quiet=False, anyway=False, captions=None):
    cfg = settings()
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json in {pdir.name}: run `python run.py cut {pdir.name}` first')
    from .firstboard import refuse_sketch
    refuse_sketch(timeline, pdir, 'render')             # 2.1.0: a sketch is never saved as a video
    from . import standins
    standins.refuse(timeline, pdir, 'render')           # EK-017: nor are the small copies that stand in for a clip
    if not anyway:                                     # 0.7.0: a full edit renders after you approve its storyboard
        from .storyboard import gate
        from . import autopilot
        why = gate(pdir, timeline) or autopilot.gate(pdir, timeline)      # EK-042: on autopilot no check may be missing
        if why:
            die(why)
    items = timeline['tracks']['V1']
    if not items:
        die('the timeline is empty')
    for m in timeline['media'].values():
        if not os.path.exists(m['path']):
            die(f"the original file is gone: {m['path']}\nPut it back at that path (EditKaro never copies or moves it).")
    tl_fps = rate(timeline['fps'])
    if jump_zoom is None:                               # 2.1.2: your face in the middle, as in the Resolve files
        from .polish import routine_zooms
        zooms = routine_zooms(pdir, timeline)
        if zooms is not None:
            timeline['zooms'] = zooms
    from .bgblur import attach, source_of
    from . import alongside, sidebyside
    two = bool(alongside.on(timeline))                  # EK-029: two recordings at once
    if two:
        sidebyside.attach(pdir, timeline, quiet)
    blurred = attach(pdir, timeline)                    # 1.2.0: the background blur shows in a saved video too
    W, H = timeline['width'], timeline['height']
    if size and H > size:
        W, H = int(round(W * size / H / 2)) * 2, size
    zoom_on = (cfg.get('jump_zoom', False) and not timeline.get('gaming') and not timeline.get('voice_only')) if jump_zoom is None else jump_zoom
    scale = float(cfg.get('jump_zoom_scale', 1.08))
    enc_args, enc_name = video_encoder(encoder or cfg.get('encoder', 'auto'), H)
    work = pdir / '.render'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    t_start = time.time()
    duration = float(Fraction(timeline['frames']) / tl_fps)
    if not quiet:
        z_note = (f", {sum(1 for z in timeline['zooms'] if z['kind'] == 'punch')} punch-in piece(s) (polish)"
                  if any(z['kind'] == 'punch' for z in timeline.get('zooms') or []) else ', jump zoom' if zoom_on else '')
        print(f"-> rendering clean.mp4: {fmt_ts(duration)}, {W}x{H}, {len(items)} pieces, {enc_name}{z_note}"
              + (', the background blurred' if blurred else ''), flush=True)
    polished = timeline.get('zooms') is not None              # Phase 4 laid its zooms: they replace the jump zoom
    zooms = zoom_flags(items, zoom_on and not polished)
    parts, done, last_print = [], 0, time.time()
    k = 0

    def tell(done):
        nonlocal last_print
        if not quiet and time.time() - last_print > 15:
            print(f'   picture {done / max(1, timeline["frames"]):5.0%}  ({fmt_ts(done / float(tl_fps))} / {fmt_ts(duration)})',
                  flush=True)
            last_print = time.time()
    if two:
        parts = sidebyside.parts(pdir, timeline, W, H, enc_args, work, zooms, scale, tell)
    for n, ch in enumerate(chunks(items, timeline)) if not two else ():
        src, at = source_of(timeline['media'][ch[0]['media']], ch[0]['src_in'], ch[-1]['src_out'])
        out = work / f'v{n:04d}.mp4'
        video_chunk(src, ch, zooms[k:k + len(ch)], tl_fps, W, H, scale, enc_args, out,
                    zoom_spans=chunk_zooms(ch, timeline['zooms']) if polished else None, shift=at - ch[0]['src_in'])
        k += len(ch)
        parts.append(out)
        done += sum(it['len_f'] for it in ch)
        tell(done)
    lst = work / 'list.txt'
    lst.write_text(''.join(f"file '{p.name}'\n" for p in parts), encoding='utf-8')
    video = work / 'video.mp4'
    ffmpeg('-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', video)
    if not quiet:
        print('   sound: cutting, fading, evening to -14 LUFS ...', flush=True)
    from . import voice as vc
    vc.prepare(pdir, quiet=quiet)                         # 0.10.0: a noisy recording's voice is cleaned (cached)
    voice = write_voice(timeline, work / 'voice.wav', sound=lambda m: vc.sound_of(pdir, m))
    audio = encode_audio(voice, work / 'audio.m4a', duration)
    out = pdir / 'clean.mp4'
    tmp = pdir / 'clean.tmp.mp4'
    ffmpeg('-i', video, '-i', audio, '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy', '-movflags', '+faststart', tmp)
    tmp.replace(out)
    shutil.rmtree(work, ignore_errors=True)
    if not quiet:
        print(f'-> {out}  ({time.time() - t_start:.0f}s)')
    from .captions import burn_wanted, write_all
    burn = burn_wanted(timeline, captions)
    if any(timeline['tracks'].get(t) for t in ('V2', 'V3', 'V4', 'V5', 'V6', 'A2', 'A3')) or timeline.get('outro') \
            or timeline.get('hold') \
            or timeline.get('cold_open') or burn or any(m.get('by') == 'broll' for m in timeline['markers']):
        from .preview import make as make_preview       # Phase 3: the B-roll and the placeholder cards
        make_preview(pdir, timeline, out, enc_args, quiet=quiet, captions=burn)
    elif (pdir / 'preview.mp4').exists():               # an old preview that no longer matches the edit
        (pdir / 'preview.mp4').unlink()
    write_all(pdir, timeline, quiet=quiet)              # 0.8.0: clean.srt, preview.srt, resolve/captions.srt
    if not quiet:                                       # 31 Dec 2026: is there a place without any sound in the file that was saved?
        from .funquiet import file_line
        print(f'   {file_line(burned if (burned := pdir / "preview.mp4").exists() else out)}')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    z = ap.add_mutually_exclusive_group()
    z.add_argument('--jump-zoom', dest='jump_zoom', action='store_true', default=None)
    z.add_argument('--no-jump-zoom', dest='jump_zoom', action='store_false')
    ap.add_argument('--encoder', default=None, help='auto, card, nvenc or x264 (default: settings.json)')
    ap.add_argument('--size', type=int, default=None, help='picture height for a smaller preview, e.g. 1080')
    ap.add_argument('--anyway', action='store_true', help="render without an approved storyboard (\"just render it\")")
    c = ap.add_mutually_exclusive_group()
    c.add_argument('--captions', dest='captions', action='store_true', default=None,
                   help='burn the captions into preview.mp4 (default: settings "burn_captions", vertical videos only)')
    c.add_argument('--no-captions', dest='captions', action='store_false')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    try:
        render(pdir, a.jump_zoom, a.encoder, a.size, anyway=a.anyway, captions=a.captions)
    except SystemExit:                                  # EK-038: another make's encoder stopped in the middle
        if not (chips.others() and ('save-video', True) in hw._USED):
            raise
        from . import trials
        trials.stopped('save', 2160 if (a.size or 2160) > 1200 else 1080)
        print('   ! the graphics card\'s encoder may have stopped: once more, on the processor', flush=True)
        render(pdir, a.jump_zoom, 'x264', a.size, anyway=a.anyway, captions=a.captions)
    print(f'next: python run.py export {pdir.name}   then   python run.py qa {pdir.name}')


if __name__ == '__main__':
    sys.exit(main())
