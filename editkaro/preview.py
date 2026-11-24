"""The preview with B-roll (Phase 3): clean.mp4 with V2 laid over it and placeholder cards where something is still
missing. `python run.py render <project>` makes it after clean.mp4 when the timeline has B-roll or B-roll markers.

- A B-roll clip or picture fills the frame (a picture of another shape sits over a blurred, enlarged copy of itself);
- a missing picture shows a purple-bordered card, full frame: "ADD B-ROLL: <what>, 3 s (P18)";
- a GIF slot shows a small blue-bordered card at the side, so your face stays visible: "GIF: facepalm, 1.5 s (G3)";
- the sound is clean.mp4's.
The overlays are drawn by ffmpeg in batches (BATCH a pass), so the filter stays small for long videos.
"""
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

from .common import die, fmt_ts, rate

BATCH = 12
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
    d = ImageDraw.Draw(img)
    b = max(6, w // 80)
    d.rectangle([b // 2, b // 2, w - b // 2, h - b // 2], outline=color + (255,), width=b)
    most = 5 if small else 6
    size = max(18, h // (9 if small else 14))
    while True:                                         # smaller letters until it fits; past the smallest, cut short
        font = _font(size)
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
        d.text(((w - d.textlength(ln, font=font)) / 2, y), ln, font=font, fill=(255, 255, 255, 255))
        y += lh
    img.save(path)
    return w, h


def overlays(timeline, work):
    """[(kind, input args, t0, t1, filter for the input, x, y)] for every V2 item and placeholder card."""
    W, H = timeline['width'], timeline['height']
    tl_fps = rate(timeline['fps'])
    out = []
    for it in timeline['tracks'].get('V2') or []:
        m = timeline['media'][it['media']]
        t0 = float(Fraction(it['rec_f']) / tl_fps)
        t1 = float(Fraction(it['rec_f'] + it['len_f']) / tl_fps)
        if m.get('kind') == 'still' or Path(m['path']).suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'):
            args = ['-loop', '1', '-t', f'{t1 - t0 + 0.2:.3f}', '-i', m['path']]
        else:
            args = ['-ss', f"{it['src_in']:.3f}", '-t', f'{t1 - t0 + 0.2:.3f}', '-i', m['path']]
        # fill the frame; another shape sits over a blurred, enlarged copy of itself
        f = (f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=20:2[bg];"
             f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
             f"fps={tl_fps.numerator}/{tl_fps.denominator},format=yuva420p")
        out.append(('broll', args, t0, t1, f, 0, 0))
    for k, mk in enumerate(m for m in timeline['markers'] if m.get('by') == 'broll' and m['color'] in ('purple', 'blue')):
        t0 = float(Fraction(mk['frame']) / tl_fps)
        t1 = t0 + float(mk.get('dur') or 2.0)
        png = work / f'card-{k:03d}.png'
        small = mk['color'] == 'blue'
        w, h = card(png, card_text(mk), W, H, BLUE if small else PURPLE, small)
        x, y = (W - w - W // 30, H // 20) if small else (0, 0)
        out.append(('card', ['-loop', '1', '-t', f'{t1 - t0 + 0.2:.3f}', '-i', str(png)], t0, t1,
                    f'fps={tl_fps.numerator}/{tl_fps.denominator},format=yuva420p', x, y))
    return sorted(out, key=lambda o: o[2])


def make(pdir, timeline, clean_mp4, enc_args, quiet=False):
    """preview.mp4 = clean.mp4 + B-roll + placeholder cards. None when there is nothing to add."""
    work = pdir / '.preview'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    ovs = overlays(timeline, work)
    if not ovs:
        shutil.rmtree(work, ignore_errors=True)
        return None
    if not quiet:
        print(f'-> preview.mp4: {sum(o[0] == "broll" for o in ovs)} B-roll, {sum(o[0] == "card" for o in ovs)} card(s) ...',
              flush=True)
    src = Path(clean_mp4)
    for n in range(0, len(ovs), BATCH):
        batch = ovs[n:n + BATCH]
        ins, graph, last = ['-i', str(src)], [], '0:v'
        for k, (kind, args, t0, t1, f, x, y) in enumerate(batch, 1):
            ins += args
            graph.append(f'[{k}:v]{f},setpts=PTS-STARTPTS+{t0:.4f}/TB[o{k}]')
            graph.append(f"[{last}][o{k}]overlay={x}:{y}:eof_action=pass:enable='between(t,{t0:.4f},{t1:.4f})'[v{k}]")
            last = f'v{k}'
        out = work / f'pass{n // BATCH}.mp4'
        r = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', *ins, '-filter_complex', ';'.join(graph),
                            '-map', f'[{last}]', '-map', '0:a?', '-c:a', 'copy', *enc_args, '-pix_fmt', 'yuv420p',
                            '-movflags', '+faststart', str(out)], capture_output=True, text=True, encoding='utf-8',
                           errors='replace')
        if r.returncode != 0:
            die('preview render failed:\n' + '\n'.join(r.stderr.strip().splitlines()[-10:]))
        src = out
        if not quiet and len(ovs) > BATCH:
            print(f'   {min(len(ovs), n + BATCH)}/{len(ovs)} overlays', flush=True)
    dst = pdir / 'preview.mp4'
    Path(src).replace(dst)
    shutil.rmtree(work, ignore_errors=True)
    if not quiet:
        print(f'-> {dst}')
    return dst
