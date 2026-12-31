"""The preview with B-roll (Phase 3): clean.mp4 with V2 laid over it and placeholder cards where something is still
missing. `python run.py render <project>` makes it after clean.mp4 when the timeline has B-roll or B-roll markers.

- A B-roll clip or picture fills the frame (a picture of another shape sits over a blurred, enlarged copy of itself);
- a missing picture shows a purple-bordered card, full frame: "ADD B-ROLL: <what>, 3 s (P18)";
- a GIF slot shows a small blue-bordered card at the side, so your face stays visible: "GIF: facepalm, 1.5 s (G3)";
- Phase 4 (after `polish --build`): text pop-ups and the logo (frame-sized see-through pictures on V3 / V4), side
  pictures in a box beside your face, dips to black, the sound mix (your voice + the music bed + sound effects,
  evened to -14 LUFS) and the outro at the end; without Phase 4 the sound is clean.mp4's.
The overlays are drawn by ffmpeg in stretches of about half a minute (0.10.1), each with only its own overlays, so memory stays small for long 4K videos.
"""
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

from .common import die, fmt_ts, load_json, rate

SEGMENT_S = 30.0         # the preview is made in stretches of about this many seconds (memory)
MOST_PER_STRETCH = 4     # and at most this many overlays start in one (each costs memory at 4K)
PURPLE, BLUE = (150, 60, 200), (40, 120, 230)


def _font(size):
    from PIL import ImageFont
    for name in ('/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf', '/usr/share/fonts/google-noto/NotoSans-Regular.ttf',
                 '/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                 'C:/Windows/Fonts/arial.ttf', '/Library/Fonts/Arial Unicode.ttf', '/System/Library/Fonts/Supplemental/Arial.ttf'):
        if Path(name).exists():
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def _wrap(d, text, font, width):
    lines, cur = [], ''
    for wd in text.split():
        trial = (cur + ' ' + wd).strip()
        if d.textlength(trial, font=font) > width and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    return lines + [cur]


def card_text(mk):
    """What a placeholder card says: what to add, how long, its id; never the long reason (that is in todo.md)."""
    what = mk.get('what') or mk['note'].split('. ')[0].replace("I couldn't place: ", '').replace('GIF: ', '')
    if mk['color'] == 'blue':
        return f"GIF: {what} ({mk.get('id')})"
    dur = float(mk.get('dur') or 0)
    tail = '. A likely match is in candidates.otio' if mk.get('waiting') else ''
    return f"ADD B-ROLL ({mk.get('id')}, {dur:.1f} s): {what}{tail}"


def card(path, text, W, H, color, small=False):
    """A placeholder card as a PNG: full frame (missing B-roll) or a small box (a GIF slot)."""
    from PIL import Image, ImageDraw
    if small:
        w, h = W * 3 // 10, H * 3 // 10
        img = Image.new('RGBA', (w, h), (20, 20, 30, 235))
    else:
        w, h = W, H
        img = Image.new('RGBA', (w, h), (18, 14, 26, 255))
    from . import textdraw                              # 1.0.0: Hindi letters joined on Windows too
    from .common import has_devanagari
    from .polish import font_for
    d = ImageDraw.Draw(img)
    b = max(6, w // 80)
    d.rectangle([b // 2, b // 2, w - b // 2, h - b // 2], outline=color + (255,), width=b)
    most = 5 if small else 6
    size = max(18, h // (9 if small else 14))
    while True:                                         # smaller letters until it fits; past the smallest, cut short
        font = font_for(text, size) if has_devanagari(text) else _font(size)   # a font with Hindi letters for Hindi
        lines = _wrap(d, text, font, w * 0.86)
        if len(lines) <= most or size <= 16:
            break
        size = int(size * 0.85)
    if len(lines) > most:
        lines = lines[:most]
        lines[-1] = lines[-1].rstrip(' .,') + ' ...'
    lh = font.size * 1.3
    y = (h - lh * len(lines)) / 2
    for ln in lines:
        textdraw.text(img, ((w - textdraw.length(d, ln, font)) / 2, y), ln, font, (255, 255, 255, 255))
        y += lh
    img.save(path)
    return w, h


TEXT_IN_S, TEXT_OUT_S = 0.25, 0.15      # the pop-ups' fade in (with the slide) and out


def _cropped(path, work):
    """(picture, x, y): a frame-sized pop-up picture cut down to the box its letters fill, and where that box sits
    (a 4K frame of mostly nothing, 60 times a second, cost about 1.5 GB of memory per pop-up in the preview)."""
    try:
        from PIL import Image
        img = Image.open(path)
        box = img.getchannel('A').getbbox() if img.mode in ('RGBA', 'LA') else None
    except (OSError, ValueError):
        return path, 0, 0
    if not box or box == (0, 0) + img.size:
        return path, 0, 0
    left, top = box[0] // 2 * 2, box[1] // 2 * 2
    right, bottom = min(img.size[0], (box[2] + 1) // 2 * 2), min(img.size[1], (box[3] + 1) // 2 * 2)
    out = Path(work) / f'crop-{Path(path).stem}.png'
    img.crop((left, top, right, bottom)).save(out)
    return out, left, top


def overlays(timeline, work):
    """[(kind, input args, t0, t1, filter for the input, x, y)] for every V2 item and placeholder card, the lowest track first: what
    comes later in the list lies on top, as in Resolve (28 Dec 2026: in the order of their starts, a large face or a clip on V2 that
    began while a joke on V6 stood hid the joke in the saved video)."""
    W, H = timeline['width'], timeline['height']
    tl_fps = rate(timeline['fps'])
    out = []

    def items(track):
        return sorted(timeline['tracks'].get(track) or [], key=lambda it: it['rec_f'])
    for it in items('V2'):
        m = timeline['media'][it['media']]
        t0 = float(Fraction(it['rec_f']) / tl_fps)
        t1 = float(Fraction(it['rec_f'] + it['len_f']) / tl_fps)
        if m.get('kind') == 'still' or Path(m['path']).suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'):
            args = ['-loop', '1', '-t', f'{t1 - t0 + 0.2:.3f}', '-i', m['path']]
        else:
            args = ['-ss', f"{it['src_in']:.3f}", '-t', f'{t1 - t0 + 0.2:.3f}', '-i', m['path']]
        box = it.get('box') if it.get('layout') in ('side', 'corner', 'ring') else None   # (1.1.0: corner pictures too)
        tw, th = W, H
        if box and box.get('band'):                     # 0.9.0: a vertical video's band, the full width
            th = max(2, int(H * box['h']) // 2 * 2)
        # fill the frame (or the band); another shape sits over a blurred, enlarged copy of itself
        f = (f"split[a][b];[a]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=20:2[bg];"
             f"[b]scale={tw}:{th}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
             f"fps={tl_fps.numerator}/{tl_fps.denominator},format=yuva420p")
        x = y = 0
        if box and box.get('band'):
            y = int(H * box['cy'] - th / 2)
        elif box:                                       # Phase 4: a box beside your face, with a thin white border
            bw, bh = int(W * box.get('w', box['scale'])) // 2 * 2, int(H * box.get('h', box['scale'])) // 2 * 2
            f += f",scale={bw - 8}:{bh - 8},pad={bw}:{bh}:4:4:color=white"
            x, y = int(W * box['cx'] - bw / 2), int(H * box['cy'] - bh / 2)
            if box.get('angle'):                        # 2.1.0: a pile's photo, tilted (see-through corners)
                import math
                a = math.radians(-float(box['angle']))
                ow = int(abs(bw * math.cos(a)) + abs(bh * math.sin(a))) // 2 * 2 + 2
                oh = int(abs(bw * math.sin(a)) + abs(bh * math.cos(a))) // 2 * 2 + 2
                f += f",format=yuva420p,rotate={a:.5f}:ow={ow}:oh={oh}:c=none"
                x, y = int(W * box['cx'] - ow / 2), int(H * box['cy'] - oh / 2)
        out.append(('broll', args, t0, t1, f, x, y))
    from .common import settings
    motion = settings().get('text_motion', True)
    for tr in ('V3', 'V4'):                             # Phase 4: text pop-ups and the logo (frame-sized pictures)
        for it in items(tr):
            m = timeline['media'][it['media']]
            t0 = float(Fraction(it['rec_f']) / tl_fps)
            t1 = float(Fraction(it['rec_f'] + it['len_f']) / tl_fps)
            f = f'fps={tl_fps.numerator}/{tl_fps.denominator},format=yuva420p'
            path, x, y = _cropped(m['path'], work)       # 0.10.1: only the box the letters fill (memory)
            if tr == 'V3' and motion and t1 - t0 > 0.8:  # 0.8.0: in with a fade and a small slide up, out with a fade
                f += f',fade=t=in:st=0:d={TEXT_IN_S}:alpha=1,fade=t=out:st={t1 - t0 - TEXT_OUT_S:.3f}:d={TEXT_OUT_S}:alpha=1'
                y = f"'{y}+max(0,(T0+{TEXT_IN_S}-t)/{TEXT_IN_S})*{max(4, H // 50)}'"   # (T0: see _overlaid)
            out.append(('png', ['-loop', '1', '-t', f'{t1 - t0 + 0.2:.3f}', '-i', str(path)], t0, t1, f, x, y))
    for it in items('V5'):                              # 1.1.3: effects (a see-through animation the size of the frame)
        m = timeline['media'][it['media']]
        t0 = float(Fraction(it['rec_f']) / tl_fps)
        t1 = float(Fraction(it['rec_f'] + it['len_f']) / tl_fps)
        out.append(('effect', ['-i', m['path']], t0, t1, f'fps={tl_fps.numerator}/{tl_fps.denominator},format=yuva420p', 0, 0))
    for it in items('V6'):                              # 2.0.0: moving graphics (and a long one's held picture)
        m = timeline['media'][it['media']]
        t0 = float(Fraction(it['rec_f']) / tl_fps)
        t1 = float(Fraction(it['rec_f'] + it['len_f']) / tl_fps)
        if m.get('kind') == 'still':
            path, x, y = _cropped(m['path'], work)
            out.append(('png', ['-loop', '1', '-t', f'{t1 - t0 + 0.2:.3f}', '-i', str(path)], t0, t1,
                        f'fps={tl_fps.numerator}/{tl_fps.denominator},format=yuva420p', x, y))
        else:
            out.append(('effect', ['-i', m['path']], t0, t1, f'fps={tl_fps.numerator}/{tl_fps.denominator},format=yuva420p',
                        0, 0))
    for d in timeline.get('transitions') or []:         # Phase 4: a dip to black, half out and half in
        half = float(d.get('dur', 0.4)) / 2
        t0 = max(0.0, d['t'] - half)
        out.append(('dip', ['-f', 'lavfi', '-i', f'color=c=black:s={W}x{H}:r={tl_fps.numerator}/{tl_fps.denominator}:d={2 * half + 0.1:.3f}'],
                    t0, d['t'] + half, f'format=yuva420p,fade=t=in:st=0:d={half:.3f}:alpha=1,'
                    f'fade=t=out:st={half:.3f}:d={half:.3f}:alpha=1', 0, 0))
    needed = () if timeline.get('voice_only') else ('purple', 'blue')      # (EK-032: another picture stands in: no card over it)
    for k, mk in enumerate(m for m in timeline['markers'] if m.get('by') == 'broll' and m['color'] in needed):
        t0 = float(Fraction(mk['frame']) / tl_fps)
        t1 = t0 + float(mk.get('dur') or 2.0)
        png = work / f'card-{k:03d}.png'
        small = mk['color'] == 'blue'
        w, h = card(png, card_text(mk), W, H, BLUE if small else PURPLE, small)
        x, y = (W - w - W // 30, H // 20) if small else (0, 0)
        out.append(('card', ['-i', str(png)], t0, t1, 'format=yuva420p', x, y))   # one picture, held (0.10.1)
    return out


def mix(timeline, clean_mp4, out_m4a, quiet=False):
    """Phase 4's sound: clean.mp4's voice + the music bed (A2) + the sound effects (A3), mixed, then evened to -14 LUFS
    with one measured gain and a limiter (render.finish_audio)."""
    from .render import SR, finish_audio
    from .common import ffmpeg
    tl_fps = rate(timeline['fps'])
    total = float(Fraction(timeline['frames']) / tl_fps)
    ins, chains, labels = ['-i', str(clean_mp4)], [f'[0:a]aresample={SR},aformat=channel_layouts=stereo[v]'], ['[v]']
    k = 1
    for tr in ('A2', 'A3'):
        for it in timeline['tracks'].get(tr) or []:
            m = timeline['media'][it['media']]
            d = int(round(float(Fraction(it['rec_f']) / tl_fps) * 1000))
            ins += ['-i', m['path']]
            chains.append(f'[{k}:a]atrim={it["src_in"]:.3f}:{it["src_out"]:.3f},asetpts=PTS-STARTPTS,aresample={SR},'
                          f'aformat=channel_layouts=stereo,adelay={d}|{d}[s{k}]')
            labels.append(f'[s{k}]')
            k += 1
    raw = Path(out_m4a).with_name('mix-raw.wav')
    graph = ';'.join(chains + [''.join(labels) + f'amix=inputs={len(labels)}:normalize=0:duration=first,atrim=0:{total:.6f}[out]'])
    ffmpeg(*ins, '-filter_complex', graph, '-map', '[out]', '-c:a', 'pcm_f32le', raw)
    finish_audio(raw, out_m4a, total)
    raw.unlink(missing_ok=True)
    return out_m4a


def add_outro(video, timeline, enc_args, work, key='outro'):
    """The outro (Phase 4) after the last frame: made to the video's size and frame rate, then joined. key 'hold'
    (1.1.4): the last frame held, joined the same way (before anything else, so the sound mix runs over it)."""
    from .common import ffmpeg
    o = timeline[key]
    m = timeline['media'][o['media']]
    W, H = timeline['width'], timeline['height']
    tl_fps = rate(timeline['fps'])
    part = work / f'{key}.mp4'
    ffmpeg('-i', m['path'], '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-filter_complex',
           f'[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,'
           f'fps={tl_fps.numerator}/{tl_fps.denominator},format=yuv420p[v]', '-map', '[v]',
           '-map', '0:a?' if _has_audio(m['path']) else '1:a', '-t', f"{o['src_out']:.3f}", *enc_args,
           '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-video_track_timescale', '90000', part)
    out = work / f'with-{key}.mp4'
    ffmpeg('-i', video, '-i', part, '-filter_complex', '[0:v]setsar=1[p];[1:v]setsar=1[q];[p][0:a][q][1:a]concat=n=2:v=1:a=1[v][a]',
           '-map', '[v]', '-map', '[a]', *enc_args, '-c:a', 'aac', '-b:a', '192k', '-pix_fmt', 'yuv420p', out)
    return out


def add_stops(video, timeline, enc_args, work):
    """EK-040: the finished video with its stops in it (a meme that fills the picture, a frozen picture, a black card): the video waits
    while each one plays. Joined in one go, so nothing is out of step."""
    from .common import ffmpeg, probe
    from .timeline import stops_of
    stops, fps = stops_of(timeline), rate(timeline['fps'])
    if not stops:
        return Path(video)
    info = probe(str(video))
    W, H = int(info['width']), int(info['height'])
    fr, total, graph, ins, names, at = f'{fps.numerator}/{fps.denominator}', timeline['frames'], [], ['-i', video], [], 0
    cuts = sorted({s['f'] for s in stops if 0 < s['f'] < total})
    n_v = len(cuts) + 1
    graph.append(f'[0:v]split={n_v}' + ''.join(f'[a{k}]' for k in range(n_v)) + f';[0:a]aresample=48000,asplit={n_v}' + ''.join(f'[b{k}]' for k in range(n_v)))
    edges = [0, *cuts, None]
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        sa, sb = float(Fraction(a) / fps), None if b is None else float(Fraction(b) / fps)
        graph.append(f'[a{k}]trim=start_frame={a}' + (f':end_frame={b}' if b else '') + f',setpts=PTS-STARTPTS,fps={fr},setsar=1,format=yuv420p[v{k}]')
        graph.append(f'[b{k}]atrim=start={sa:.6f}' + (f':end={sb:.6f}' if b else '') + f',asetpts=PTS-STARTPTS,aformat=channel_layouts=stereo[s{k}]')
    for k, s in enumerate(stops, 1):
        ins += ['-i', s['path']]
        d = float(Fraction(int(s['len_f'])) / fps)
        graph.append(f'[{k}:v]scale={W}:{H},fps={fr},setsar=1,trim=end_frame={int(s["len_f"])},setpts=PTS-STARTPTS,format=yuv420p[p{k}]')
        graph.append(f'[{k}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=end={d:.6f},asetpts=PTS-STARTPTS[q{k}]')
    for k, a in enumerate(edges[:-1]):
        names += [f'[p{j}][q{j}]' for j, s in enumerate(stops, 1) if s['f'] == a or (a == 0 and s['f'] <= 0)] + [f'[v{k}][s{k}]']
    names += [f'[p{j}][q{j}]' for j, s in enumerate(stops, 1) if s['f'] >= total]
    graph.append(''.join(names) + f'concat=n={len(names)}:v=1:a=1[v][a]')
    out = work / 'with-stops.mp4'
    ffmpeg(*ins, '-filter_complex', ';'.join(graph), '-map', '[v]', '-map', '[a]', *enc_args, '-c:a', 'aac', '-b:a', '192k', '-pix_fmt', 'yuv420p', out)
    return out


def add_cold_open(video, timeline, enc_args, work, rest=None, own=None):
    """The cold open (0.7.0) in front: that stretch of the finished preview (with its B-roll, text and sound; several
    hook lines: one after another, straight cuts between them), its tail
    (1.1.4: a bit of the recording played there only), a short dip to black at its end, the TV break (1.1.1), then the
    whole video (rest: the video with its stops, EK-040; the opening itself is taken from the one without). own: hook lines
    made on their own (opening_pieces: without the labels and memes of the video itself)."""
    from .common import ffmpeg, probe
    from .teaser import FILTER, black_and_white, look_of
    from .timeline import cold_open_parts, cold_open_tails
    co = timeline['cold_open']
    tails = cold_open_tails(co)
    info = probe(str(video))
    W, H, fr = int(info['width']), int(info['height']), info.get('avg_frame_rate') or '30/1'
    parts, hooks, whose = [], cold_open_parts(co), {}

    def tail_parts(k, tail, end):                       # 1.1.4: from the recording itself; at the opening's end it fades out
        for j, p in enumerate(tail):
            m = timeline['media'][p['media']]
            dd = float(p['src_out']) - float(p['src_in'])
            f = min(0.25, dd / 3)
            last = end and j == len(tail) - 1
            tp = work / f'cold-open-tail-{k}-{j}.mp4'
            from .bgblur import source_of               # 1.2.0: the blurred copy, when the blur is on
            src, at = source_of(m, float(p['src_in']), float(p['src_out']))
            ffmpeg('-ss', f'{at:.3f}', '-i', src, '-t', f'{dd:.3f}', '-vf',
                   f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fr},'
                   'format=yuv420p' + (f',fade=t=out:st={dd - f:.3f}:d={f:.3f}' if last else ''),
                   '-af', 'aresample=48000' + (f',afade=t=out:st={dd - f:.3f}:d={f:.3f}' if last else ''), '-ac', '2',
                   *enc_args, '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', tp)
            parts.append(tp)
    for k, h in enumerate(hooks):
        t0, d = float(h['t0']), float(h['t1']) - float(h['t0'])
        fade = min(0.25, d / 4)
        part = work / (f'cold-open-{k}.mp4' if k else 'cold-open.mp4')
        vf, af = ['-vf', f'fade=t=out:st={d - fade:.3f}:d={fade:.3f}'], f'afade=t=out:st={d - fade:.3f}:d={fade:.3f}'
        if k + 1 < len(hooks):                          # the next hook line follows: a straight cut, the sound's soft
            vf, af = [], f'afade=t=out:st={d - 0.03:.3f}:d=0.03'
        elif tails[k]:
            vf, af = [], ''
        whence = ['-i', own[k]] if (own or {}).get(k) else ['-ss', f'{t0:.3f}', '-i', video]
        ffmpeg(*whence, '-t', f'{d:.3f}', *vf,
               '-af', 'afade=t=in:st=0:d=0.03' + (',' + af if af else ''), *enc_args,
               '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-pix_fmt', 'yuv420p', part)
        whose[len(parts)] = k
        parts.append(part)
        tail_parts(k, tails[k], k + 1 == len(hooks))
    look = look_of(timeline)                            # the teaser look over all of it (here the words turn grey too)
    if look:
        png = look.get('png') if Path(look.get('png') or '-').exists() else None
        graph = f"[0:v]{FILTER if black_and_white(timeline) else 'null'}[p]" + \
            (f';[1:v]scale={W}:{H}[l];[p][l]overlay=0:0,format=yuv420p[v]' if png else ';[p]format=yuv420p[v]')
        for k, q in enumerate(parts):
            out = work / f'teaser-{k}.mp4'
            ffmpeg('-i', q, *(['-i', png] if png else []), '-filter_complex', graph, '-map', '[v]', '-map', '0:a',
                   *enc_args, '-c:a', 'copy', out)
            parts[k] = out
    for k, q in enumerate(parts):                       # EK-052: his words over a stream's opening, in their own colour
        mine = [d for d in co.get('drawn') or [] if d['part'] == whose.get(k) and Path(d['png']).exists()]
        if mine:
            fps, graph = float(rate(timeline['fps'])), '[0:v]null[p0]'
            for j, d in enumerate(mine, 1):
                graph += (f";[{j}:v]scale={W}:{H}[w{j}];[p{j - 1}][w{j}]overlay=0:0:"
                          f"enable='between(t,{(d['f0'] - 0.5) / fps:.4f},{(d['f0'] + d['len_f'] - 0.5) / fps:.4f})'[p{j}]")
            out = work / f'teaser-words-{k}.mp4'
            ffmpeg('-i', q, *(a for d in mine for a in ('-i', d['png'])), '-filter_complex', f'{graph};[p{len(mine)}]format=yuv420p[v]', '-map', '[v]', '-map', '0:a',
                   *enc_args, '-c:a', 'copy', out)
            parts[k] = out
    brk = co.get('break')                               # 1.1.1: the TV break before the video's real start
    if brk and Path(brk['path']).exists():
        tv = work / 'tv-break.mp4'
        ffmpeg('-i', brk['path'], '-vf', f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,'
               f'setsar=1,fps={fr},format=yuv420p', '-af', 'aresample=48000', '-ac', '2', *enc_args, '-c:a', 'aac',
               '-b:a', '192k', '-ar', '48000', tv)
        parts.append(tv)
    parts.append(Path(rest or video))
    out = work / 'with-cold-open.mp4'
    ins = [x for q in parts for x in ('-i', q)]
    # (EK-041: setsar: 854x480 is not exactly 16:9, and pieces whose pixels differ by a hair are refused by the join)
    graph = ''.join(f'[{k}:v]setsar=1[s{k}];' for k in range(len(parts))) + ''.join(f'[s{k}][{k}:a]' for k in range(len(parts))) + f'concat=n={len(parts)}:v=1:a=1[v][a]'
    ffmpeg(*ins, '-filter_complex', graph, '-map', '[v]', '-map', '[a]', *enc_args, '-c:a', 'aac', '-b:a', '192k',
           '-pix_fmt', 'yuv420p', out)
    return out


def _has_audio(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0',
                        str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return bool(r.stdout.strip())


def burn_captions(video, timeline, pdir, enc_args, work, at=None):
    """The captions burned into the picture (0.8.0): one more pass with ffmpeg's ASS renderer. at: where in the clean video this
    piece starts (a hook line made on its own)."""
    from .captions import ass, cues, spelling
    from .common import ROOT, ffmpeg
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    W, H = int(timeline['width']), int(timeline['height'])
    f = work / 'captions.ass'
    f.write_text(ass(cues(timeline, words, max_chars=84 if W >= H else 24, table=spelling(pdir)), W, H, vertical=H > W),
                 encoding='utf-8')
    fonts = str(ROOT / 'assets' / 'fonts').replace('\\', '/').replace(':', '\\:')
    out = work / ('captioned.mp4' if at is None else f'captioned-{at:.3f}.mp4')
    there, back = ('', '') if at is None else (f'setpts=PTS+{at:.6f}/TB,', ',setpts=PTS-STARTPTS')
    ffmpeg('-i', video, '-vf', f"{there}ass=filename=captions.ass:fontsdir='{fonts}'{back}", '-c:a', 'copy', *enc_args,
           '-pix_fmt', 'yuv420p', out, cwd=work)
    return out


def stretches(ovs, total, fps, target=SEGMENT_S, most=MOST_PER_STRETCH):
    """[(first frame, frame after)] of about `target` seconds each (shorter where more than `most` overlays would
    start in one), cut only where no overlay is on screen."""
    busy = sorted((o[2], o[3]) for o in ovs)

    def free(c):                                        # the first moment from c that no overlay covers
        moved = True
        while moved:
            moved = False
            for a, b in busy:
                if a - 0.1 <= c <= b + 0.1:
                    c, moved = b + 0.15, True
        return c
    last = int(round(total * float(fps)))
    cuts, p = [0], 0.0
    while p + target < total - target / 3:
        c = free(p + target)
        starting = [(a, b) for a, b in busy if p <= a < c]
        if len(starting) > most:
            c = free(max(b for _, b in starting[:most]))
        f = int(round(c * float(fps)))
        if f >= last - int(float(fps)):
            break
        cuts.append(f)
        p = c
    cuts.append(last)
    return list(zip(cuts, cuts[1:]))


def _smaller(src, timeline):
    """((the edit's width, height), (this file's)) for a smaller preview (render --size), else None: the overlays are made for the
    edit's own size, so they are laid at that size and the result is made small (EK-041: only their top left corner showed)."""
    from .common import probe
    info = probe(str(src))
    full, now = (int(timeline['width']), int(timeline['height'])), (int(info['width']), int(info['height']))
    return None if full == now else (full, now)


def _stretch(src, ovs, fa, fb, fps, enc_args, out, small=None):
    """The picture of src from frame fa to fb with the overlays that show there, as a file of its own (no sound). small: _smaller."""
    a, b = float(Fraction(fa) / fps), float(Fraction(fb) / fps)
    mine = [o for o in ovs if o[2] < b and o[3] > a]
    ins, graph, last = ['-ss', f'{a:.6f}', '-i', str(src)], [], '0:v'
    if small and mine:
        (W, H), (w, h) = small
        graph, last = [f'[0:v]scale={W}:{H}:flags=fast_bilinear,setsar=1[v0]'], 'v0'
    for k, (kind, args, t0, t1, f, x, y) in enumerate(mine, 1):
        ins += args
        graph.append(f'[{k}:v]{f},setpts=PTS-STARTPTS+{t0 - a:.4f}/TB[o{k}]')
        eof = 'repeat' if kind == 'card' else 'pass'      # a card is one picture, held
        y = str(y).replace('T0', f'{t0 - a:.4f}')         # EK-028: counted from this stretch's start (counted from the video's
        #                                                   start, a pop-up after the first half minute slid in from far below)
        graph.append(f"[{last}][o{k}]overlay={x}:{y}:eof_action={eof}:enable='between(t,{t0 - a:.4f},{t1 - a:.4f})'[v{k}]")
        last = f'v{k}'
    if small and mine:
        graph.append(f'[{last}]scale={w}:{h},setsar=1[small]')
        last = 'small'
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *ins]
    cmd += ['-filter_complex', ';'.join(graph), '-map', f'[{last}]'] if graph else ['-map', '0:v:0']
    r = subprocess.run(cmd + ['-an', '-frames:v', str(fb - fa), *enc_args, '-pix_fmt', 'yuv420p', str(out)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        die('preview render failed:\n' + '\n'.join(r.stderr.strip().splitlines()[-10:]))
    return out


def for_the_opening(timeline):
    """(the timeline without what stays out of the opening ("hook": false: a label, a meme, its sound), the hook lines where one of
    them would show or be heard: [k]). The Resolve files leave these out already (timeline.with_cold_open)."""
    from .timeline import cold_open_parts
    out_of_it = [it for its in timeline['tracks'].values() for it in its if it.get('hook') is False]
    ks = [k for k, p in enumerate(cold_open_parts(timeline.get('cold_open')) if timeline.get('cold_open') else [])
          if any(it['rec_f'] < p['f1'] and it['rec_f'] + it['len_f'] > p['f0'] for it in out_of_it)]
    if not ks:
        return timeline, []
    return {**timeline, 'tracks': {t: [it for it in its if it.get('hook') is not False] for t, its in timeline['tracks'].items()}}, ks


def opening_pieces(clean_mp4, timeline, enc_args, work, captions=None):
    """{k: file}: the hook lines made again without what stays out of the opening; the others come from the finished video.
    captions: the project's folder when they are burned in."""
    from .common import ffmpeg
    from .timeline import cold_open_parts
    plain, ks = for_the_opening(timeline)
    if not ks:
        return {}
    fps, out = rate(timeline['fps']), {}
    ovs, small = overlays(plain, work), _smaller(clean_mp4, timeline)
    sound = mix(plain, clean_mp4, work / 'mix-opening.m4a') if plain['tracks'].get('A2') or plain['tracks'].get('A3') else clean_mp4
    for k, p in enumerate(cold_open_parts(timeline['cold_open'])):
        if k not in ks:
            continue
        fa, fb = int(p['f0']), int(p['f1'])
        picture = _stretch(clean_mp4, ovs, fa, fb, fps, enc_args, work / f'opening-picture-{k}.mp4', small)
        if captions:
            picture = burn_captions(picture, timeline, captions, enc_args, work, float(Fraction(fa) / fps))
        out[k] = work / f'opening-{k}.mp4'
        ffmpeg('-i', picture, '-ss', f'{float(Fraction(fa) / fps):.6f}', '-t', f'{float(Fraction(fb - fa) / fps):.6f}', '-i', sound,
               '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', out[k])
    return out


def _overlaid(src, timeline, ovs, enc_args, work, quiet):
    """clean.mp4's picture with every overlay, made in stretches of about half a minute, each with only its own
    overlays (0.10.1: in one go, a 4K edit with dozens of overlays ran the laptop out of memory), then joined."""
    from .common import ffmpeg
    fps = rate(timeline['fps'])
    total = float(Fraction(timeline['frames']) / fps)
    parts, small = [], _smaller(src, timeline)
    spans = stretches(ovs, total, fps)
    for n, (fa, fb) in enumerate(spans):
        parts.append(_stretch(src, ovs, fa, fb, fps, enc_args, work / f'part{n:03d}.mp4', small))
        if not quiet and (n + 1) % 3 == 0:
            print(f'   {fmt_ts(float(Fraction(fb) / fps))} / {fmt_ts(total)}', flush=True)
    lst = work / 'parts.txt'
    lst.write_text(''.join(f"file '{p.name}'\n" for p in parts), encoding='utf-8')
    joined = work / 'overlaid.mp4'
    ffmpeg('-f', 'concat', '-safe', '0', '-i', lst, '-i', src, '-map', '0:v:0', '-map', '1:a?', '-c', 'copy', joined)
    for p in parts:
        p.unlink(missing_ok=True)
    return joined


def make(pdir, timeline, clean_mp4, enc_args, quiet=False, captions=False):
    """preview.mp4 = clean.mp4 + B-roll + placeholder cards (+ Phase 4: text, logo, side pictures, dips, the sound
    mix, the outro). None when there is nothing to add."""
    work = pdir / '.preview'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    from .bgblur import attach
    attach(pdir, timeline)                              # 1.2.0: the cold open's tail from the blurred copy
    if timeline.get('hold'):                            # 1.1.4: the last frame held: joined first, so the overlays and
        clean_mp4 = add_outro(Path(clean_mp4), timeline, enc_args, work, 'hold')   # the sound mix run over it too
        n = timeline['frames'] + timeline['hold']['len_f']
        timeline = {**timeline, 'frames': n, 'duration': round(float(Fraction(n) / rate(timeline['fps'])), 4)}
    ovs = overlays(timeline, work)
    sound = bool(timeline['tracks'].get('A2') or timeline['tracks'].get('A3'))
    if not ovs and not sound and not timeline.get('outro') and not timeline.get('cold_open') and not captions and not timeline.get('stops'):
        shutil.rmtree(work, ignore_errors=True)
        return None
    if not quiet:
        print(f'-> preview.mp4: {sum(o[0] == "broll" for o in ovs)} B-roll, {sum(o[0] == "card" for o in ovs)} card(s)'
              + (f', {sum(o[0] == "png" for o in ovs)} text/logo picture(s), {sum(o[0] == "dip" for o in ovs)} dip(s)'
                 if any(o[0] in ('png', 'dip') for o in ovs) else '') + ' ...', flush=True)
    src = Path(clean_mp4)
    if ovs:
        src = _overlaid(src, timeline, ovs, enc_args, work, quiet)
    if sound:
        if not quiet:
            print('   sound: your voice + music + sound effects, evened to -14 LUFS ...', flush=True)
        audio = mix(timeline, clean_mp4, work / 'mix.m4a')
        from .common import ffmpeg
        both = work / 'mixed.mp4'
        ffmpeg('-i', src, '-i', audio, '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy', both)
        src = both
    if captions:
        if not quiet:
            print('   captions burned in ...', flush=True)
        src = burn_captions(src, timeline, pdir, enc_args, work)
    whole = add_stops(src, timeline, enc_args, work)
    if timeline.get('cold_open'):
        if not quiet:
            from .timeline import cold_open_parts
            print('   the cold open in front (' + ', '.join(f"{fmt_ts(p['t0'])}-{fmt_ts(p['t1'])}"
                                                            for p in cold_open_parts(timeline['cold_open'])) + ') ...', flush=True)
        own = opening_pieces(clean_mp4, timeline, enc_args, work, pdir if captions else None)
        src = add_cold_open(src, timeline, enc_args, work, whole, own)
    else:
        src = whole
    if timeline.get('outro'):
        src = add_outro(src, timeline, enc_args, work)
    dst = pdir / 'preview.mp4'
    from .common import ffmpeg
    ffmpeg('-i', src, '-c', 'copy', '-movflags', '+faststart', work / 'final.mp4')
    Path(work / 'final.mp4').replace(dst)
    if timeline.get('polish'):                         # which polish this preview shows (qa compares)
        from .common import save_json
        from .polish import polish_sig
        save_json(pdir / '.preview.json', {'sig': polish_sig(timeline)})
    shutil.rmtree(work, ignore_errors=True)
    if not quiet:
        print(f'-> {dst}')
    return dst
