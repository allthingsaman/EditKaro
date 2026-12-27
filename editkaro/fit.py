"""1.1.0 (the owner's review, 2026-12-12): a full-screen B-roll picture that doesn't fill the frame (another shape, a
portrait photo, or black bars baked into a trailer) is shown WHOLE, over a blurred, slightly darker copy of itself,
in the Resolve files too (the saved preview has always drawn it so). Before, Resolve showed such a clip with your
talking head, or black bars, around it.

export makes one small file per such clip (resolve/fit/), only the seconds used, and points the Resolve files at it.
settings "broll_fit": "blur" (the default), "fill" (cropped to fill the frame, nothing around it) or "as_is" (before
1.1.0: the clip as it is).
"""
import copy
import hashlib
import math
import re
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np

from .common import load_json, rate, save_json, settings

SAME_SHAPE = 1.03          # a picture within 3 % of the frame's shape fills it as it is
BAR_SHARE = 0.97           # black bars: the real picture is less than 97 % of the width or the height
MIN_PICTURE = 0.40         # a "picture" smaller than 40 % of the frame is a dark scene, not bars
EVEN = 0.02                # a meme clip's bars: as wide on one side as on the other, within 2 % of the picture
PHONE = 0.06               # ... an upright phone video: its width is 9/16 of its height, within this
BLACK = 24                 # a pixel up to this bright is black
BOX_VERSION = 1            # of the way the bars are measured (boxes.json: another one = measured again)
BLUR = 'boxblur=20:2'      # the same blur as the saved preview's
DARKER = 'eq=brightness=-0.06'
OUT_LONG_SIDE = 1920       # the files are 1080p (the B-roll itself is at most 1080p); Resolve scales them up


def mode():
    m = str(settings().get('broll_fit', 'blur')).lower()
    return m if m in ('blur', 'fill', 'as_is') else 'blur'


def _between_bars(lit):
    """EK-020: (first, after the last) row of the picture between two bars, or None when these are not bars. lit: each
    row's share of pixels that are ever lit. A logo or a phone number lights a small part of a bar's rows (0-15 % in
    the owner's clips), the picture nearly all of its own. Bars come in pairs of about the same size and end from one
    row to the next: a lit figure in a dark room or a caption under a picture does neither."""
    n = len(lit)
    full = np.nonzero(lit >= 0.5)[0]
    if n < 20 or not len(full):
        return None
    lo, hi = int(full[0]), int(full[-1]) + 1
    if min(lo, n - hi) < (1 - BAR_SHARE) / 2 * n or abs(lo - (n - hi)) > max(4, 0.02 * n):
        return None
    if min(lit[lo + 3] - lit[max(0, lo - 4)], lit[hi - 4] - lit[min(n - 1, hi + 3)]) < 0.4:
        return None
    return lo, hi


def _boxes(path, a=None, b=None, white=False):
    """(the box from the first bright spot to the last, the box between the bars, the picture's (width, height)): the
    two boxes are the same unless something lit sits in a bar. (None, None, None) if unknown. white: the bars are white."""
    cmd = ['ffmpeg', '-v', 'info', '-hide_banner', '-nostats']
    if a is not None:
        cmd += ['-ss', f'{max(0.0, a):.3f}']
    if a is not None and b is not None:
        cmd += ['-t', f'{max(0.2, b - a):.3f}']
    cmd += ['-i', str(path), '-an', '-vf', f'fps=4,{"negate," if white else ""}cropdetect=limit={BLACK}:round=2:reset=0,format=yuv420p,extractplanes=y',
            '-c:v', 'pgm', '-f', 'image2pipe', '-']
    peak = None                                         # each pixel at its brightest in these seconds
    with tempfile.TemporaryFile() as said:              # (a file: what ffmpeg says must not fill a pipe nobody reads)
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=said) as p:
            while p.stdout.readline():                  # a picture: "P5", its size, "255", its pixels
                w, h = (int(v) for v in p.stdout.readline().split())
                p.stdout.readline()
                pic = np.frombuffer(p.stdout.read(w * h), np.uint8)
                if len(pic) < w * h:
                    break
                pic = pic.reshape(h, w)
                peak = pic.copy() if peak is None else np.maximum(peak, pic, out=peak)
        said.seek(0)
        found = re.findall(r'crop=(\d+):(\d+):(\d+):(\d+)', said.read().decode('utf-8', 'replace'))
    if not found:
        return None, None, None
    w, h, x, y = (int(v) for v in found[-1])
    x0, y0, x1, y1 = x, y, x + w, y + h
    size = None
    if peak is not None:
        size = (peak.shape[1], peak.shape[0])
        lit = peak > BLACK
        rows, cols = _between_bars(lit.mean(axis=1)), _between_bars(lit.mean(axis=0))
        if rows and (rows[0] - y0 > 3 or y1 - rows[1] > 3):     # (a few pixels are the edge's own softness)
            y0, y1 = max(y0, (rows[0] + 1) // 2 * 2), min(y1, rows[1] // 2 * 2)
        if cols and (cols[0] - x0 > 3 or x1 - cols[1] > 3):
            x0, x1 = max(x0, (cols[0] + 1) // 2 * 2), min(x1, cols[1] // 2 * 2)
    return (x, y, w, h), (x0, y0, x1 - x0, y1 - y0), size


def picture_box(path, a=None, b=None):
    """(x, y, w, h) of the real picture inside a video (black bars left out, also with a logo in them), measured over
    [a, b]; None if unknown."""
    return _boxes(path, a, b)[1]


_LOCK = threading.Lock()


def boxes(path, a, b, folder, white=False):
    """EK-020: _boxes, measured once for a clip's seconds and remembered (folder/boxes.json): the critic, the storyboard
    and export ask for the same clips (about a second each)."""
    if Path(path).parent.name == 'moving':              # EK-032: a still made to move fills the frame: a dark edge is the picture's
        return None, None, size_of(path)
    st = Path(path).stat()
    key = f'{BOX_VERSION}|{Path(path).resolve()}|{st.st_size}|{st.st_mtime_ns}|{a:.3f}|{b:.3f}' + ('|white' if white else '')
    f = Path(folder) / 'boxes.json'
    with _LOCK:
        got = (load_json(f, {}) or {}).get(key)
    if got is None:
        got = _boxes(path, a, b, **({'white': True} if white else {}))
        with _LOCK:
            known = load_json(f, {}) or {}
            known[key] = got
            save_json(f, known)
    return tuple(tuple(v) if v else None for v in got)


def bars_cut(box, iw, ih):
    """The box to cut a clip down to, or None: it has no bars, or it is a dark scene."""
    if box and iw and ih and (box[2] < BAR_SHARE * iw or box[3] < BAR_SHARE * ih) and box[2] * box[3] >= MIN_PICTURE * iw * ih:
        return box
    return None


def measure(timeline, folder, workers=4):
    """EK-020: the bars of every clip on V2, several at a time, before the storyboard's stills ask one by one."""
    from concurrent.futures import ThreadPoolExecutor
    todo = []
    for it in timeline['tracks'].get('V2') or []:
        p = Path((timeline['media'].get(it['media']) or {}).get('path') or '')
        if not it.get('ring') and not it.get('overlay') and it.get('src_out') and p.is_file() and p.suffix.lower() not in PICTURE_EXT:
            todo.append((p, float(it['src_in']), float(it['src_out'])))
    if todo and mode() != 'as_is':
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(lambda x: boxes(*x, folder), todo))


def as_shown(pic, m, it, W, H, folder):
    """EK-020: one frame (a Pillow picture) of a clip on V2 as export makes the clip: its black bars cut away, and with
    settings "broll_fit": "fill" cropped to fill the W x H frame. The storyboard's and the critic's stills."""
    from PIL import ImageOps
    how = mode()
    if how == 'as_is' or not it.get('src_out') or it.get('overlay'):
        return pic
    _, box, size = boxes(m['path'], float(it['src_in']), float(it['src_out']), folder)
    cut = bars_cut(box, *size) if size else None
    if cut:
        kx, ky = pic.width / size[0], pic.height / size[1]
        x, y, w, h = cut                                # (a pixel inside: the still is smaller, its edge is soft)
        pic = pic.crop((math.ceil(x * kx) + (x > 0), math.ceil(y * ky) + (y > 0),
                        math.floor((x + w) * kx) - (x + w < size[0]), math.floor((y + h) * ky) - (y + h < size[1])))
    if how == 'fill' and it.get('layout', 'full') == 'full':
        pic = ImageOps.fit(pic, (W, H))
    return pic


def size_of(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                        '-of', 'csv=p=0:s=x', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    m = re.match(r'(\d+)x(\d+)', (r.stdout or '').strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def needs_fit(iw, ih, box, W, H):
    """Does this picture (iw x ih, its real picture `box` inside) leave part of a W x H frame empty or black?"""
    if not (iw and ih):
        return False
    x, y, w, h = box or (0, 0, iw, ih)
    if w * h < MIN_PICTURE * iw * ih:                 # a dark scene, not bars: measure the whole picture
        x, y, w, h = 0, 0, iw, ih
    bars = w < BAR_SHARE * iw or h < BAR_SHARE * ih
    shape = abs(math.log((w / h) / (W / H))) > math.log(SAME_SHAPE)
    return bars or shape


def out_size(W, H):
    k = OUT_LONG_SIDE / max(W, H)
    return int(round(W * k / 2)) * 2, int(round(H * k / 2)) * 2


def chain(how, ow, oh, box=None, iw=None, ih=None):
    """The ffmpeg filter: the bars cut away, then the whole picture over a blurred copy ('blur') or cropped to fill."""
    pre = ''
    if bars_cut(box, iw, ih):
        x, y, w, h = box
        pre = f'crop={w}:{h}:{x}:{y},'
    if how == 'fill':
        return f'{pre}scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},setsar=1'
    return (f'{pre}split[a][b];[a]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},{BLUR},{DARKER}[bg];'
            f'[b]scale={ow}:{oh}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1')


def fit_video(src, a, b, W, H, folder, how='blur', fps=None):
    """A file of [a, b] of a video, filling a W x H frame (see chain). Made once: the same clip again is reused."""
    iw_ih = size_of(src)
    if not iw_ih:
        return None
    was, box, _ = boxes(src, a, b, folder)
    if not needs_fit(iw_ih[0], iw_ih[1], box, W, H):
        return None
    ow, oh = out_size(W, H)
    key = hashlib.sha1((f'{Path(src).resolve()}|{a:.3f}|{b:.3f}|{ow}x{oh}|{how}' + ('' if box == was else f'|{box}'))
                       .encode('utf-8')).hexdigest()[:12]      # (EK-020: bars found now: not the file that has them)
    out = Path(folder) / f'fit-{key}.mp4'
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = chain(how, ow, oh, box, *iw_ih) + (f',fps={fps.numerator}/{fps.denominator}' if fps else '') + ',format=yuv420p'
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', str(src), '-an',
                        '-filter_complex', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', str(out)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    return out if r.returncode == 0 and out.exists() else None


def fit_still(src, W, H, folder, how='blur'):
    """A picture filling a W x H frame (the whole picture over a blurred copy of itself, or cropped). None if it fills."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    try:
        img = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    except OSError:
        return None
    if not needs_fit(img.width, img.height, None, W, H):
        return None
    ow, oh = out_size(W, H)
    key = hashlib.sha1(f'{Path(src).resolve()}|{ow}x{oh}|{how}'.encode('utf-8')).hexdigest()[:12]
    out = Path(folder) / f'fit-{key}.jpg'
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    cover = ImageOps.fit(img, (ow, oh), Image.LANCZOS)
    if how == 'fill':
        cover.save(out, quality=92)
        return out
    bg = ImageEnhance.Brightness(cover.filter(ImageFilter.GaussianBlur(radius=max(ow, oh) / 60))).enhance(0.88)
    fg = ImageOps.contain(img, (ow, oh), Image.LANCZOS)
    bg.paste(fg, ((ow - fg.width) // 2, (oh - fg.height) // 2))
    bg.save(out, quality=92)
    return out


def upright(box, iw, ih):
    """EK-043: a phone's upright video (9:16, a little wider or narrower) that stands in a wide picture from top to bottom: about a third of it,
    which bars_cut takes for a dark scene."""
    return bool(box) and box[3] >= BAR_SHARE * ih and abs(box[2] / box[3] - 9 / 16) <= PHONE and box[2] < BAR_SHARE * iw


def bars_around(path, a, b, folder):
    """EK-043: the box to cut a meme clip down to: black or white bars that somebody's phone or editing app baked in, or None. Stricter than for
    B-roll: the same on both sides (a face in a dark room and a drawing on white paper have no bars)."""
    for white in (False, True):
        _, box, size = boxes(path, a, b, folder, white)
        if not size or not (bars_cut(box, *size) or upright(box, *size)):
            continue
        (x, y, w, h), (iw, ih) = box, size
        r, low = iw - x - w, ih - y - h
        # each direction for itself: as wide on both sides, or wide on both and only not as wide; else that direction stays whole
        if not (abs(x - r) <= max(4, EVEN * iw) or min(x, r) >= 0.10 * iw and h >= BAR_SHARE * ih):
            x, w = 0, iw
        if not (abs(y - low) <= max(4, EVEN * ih) or min(y, low) >= 0.03 * ih):
            y, h = 0, ih
        if w < BAR_SHARE * iw or h < BAR_SHARE * ih:
            if not white or w >= BAR_SHARE * iw or h >= BAR_SHARE * ih:
                return x, y, w, h
    return None


def crop_bars(src, a, b, folder, fps=None):
    """A clip in a box (beside your face, in a corner): only the black bars baked into its picture cut away (a box needs
    no blurred background). -> (file, width, height) or None when it has no bars."""
    iw_ih = size_of(src)
    box = bars_cut(boxes(src, a, b, folder)[1], *iw_ih) if iw_ih else None
    if not box:
        return None
    x, y, w, h = box
    key = hashlib.sha1(f'{Path(src).resolve()}|{a:.3f}|{b:.3f}|crop|{box}'.encode('utf-8')).hexdigest()[:12]
    out = Path(folder) / f'fit-{key}.mp4'
    if not (out.exists() and out.stat().st_size > 0):
        out.parent.mkdir(parents=True, exist_ok=True)
        vf = f'crop={w}:{h}:{x}:{y},setsar=1' + (f',fps={fps.numerator}/{fps.denominator}' if fps else '') + ',format=yuv420p'
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', str(src), '-an',
                            '-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', str(out)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0 or not out.exists():
            return None
    return out, w, h


def _made_together(tl, folder, how):
    """EK-016 phase 3: the full-screen clips of another shape made 3 at a time (the blur keeps one core busy, not all);
    with_fitted() then finds each one made. "steps_together": false: one by one there, as before."""
    from . import card
    todo = {}
    for it in tl['tracks'].get('V2') or []:
        m = tl['media'].get(it['media']) or {}
        p = Path(m.get('path') or '')
        if (it.get('overlay') or it.get('ring') or it.get('placeholder') or it.get('box') or m.get('edit_copy')
                or it.get('layout', 'full') != 'full' or m.get('kind') == 'still' or p.suffix.lower() in PICTURE_EXT
                or not it.get('src_out') or not p.is_file()):
            continue
        a, b = float(it['src_in']), float(it['src_out'])
        todo.setdefault((str(p), f'{a:.3f}', f'{b:.3f}'), (m['path'], a, b, rate(m['fps']) if m.get('fps') else None))
    if len(todo) > 1 and card.at_once() > 1:
        list(card.together(lambda x: fit_video(x[0], x[1], x[2], tl['width'], tl['height'], folder, how, x[3]),
                           todo.values(), workers=min(3, card.at_once())))


def with_fitted(timeline, folder):
    """A copy of the timeline whose full-screen V2 pictures that don't fill the frame point at their fitted files:
    (timeline, how many). Clips in a box (beside your face, in a corner) only lose their black bars; the purple cards
    stay as they are."""
    how = mode()
    if how == 'as_is':
        return timeline, 0
    tl = copy.deepcopy(timeline)
    W, H = tl['width'], tl['height']
    tl_fps = rate(tl['fps'])
    n = 0
    _made_together(tl, folder, how)
    for k, it in enumerate(tl['tracks'].get('V2') or []):
        boxed = bool(it.get('box')) and it.get('layout') in ('side', 'corner')
        if it.get('overlay') or it.get('ring'):         # (1.1.1: a ring's steps are frame-sized see-through pictures)
            continue
        if it.get('placeholder') or (it.get('box') and not boxed) or (not boxed and it.get('layout', 'full') != 'full'):
            continue
        m = tl['media'].get(it['media']) or {}
        src = m.get('path')
        if not src or not Path(src).exists() or m.get('edit_copy'):     # (an edit copy: Linux, as before)
            continue
        still = m.get('kind') == 'still' or Path(src).suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp')
        if boxed:                                       # a photo in a box is shown whole as it is; a clip, without bars
            got = None if still else crop_bars(src, float(it['src_in']), float(it['src_out']), folder,
                                               rate(m['fps']) if m.get('fps') else None)
            if not got:
                continue
            mid = f"fit-{it['media']}-{k}"
            ln = round(float(it['src_out']) - float(it['src_in']), 3)
            tl['media'][mid] = {**m, 'path': str(got[0]), 'kind': 'asset', 'offset': None, 'duration': ln,
                                'width': got[1], 'height': got[2], 'fitted_from': src, 'edit_copy': None}
            it['src_in'], it['src_out'], it['media'] = 0.0, ln, mid
            n += 1
            continue
        if still:
            got = fit_still(src, W, H, folder, how)
            if not got:
                continue
            mid = f"fit-{it['media']}"
            tl['media'][mid] = {**m, 'path': str(got), 'kind': 'still', 'width': out_size(W, H)[0],
                                'height': out_size(W, H)[1], 'fitted_from': src, 'edit_copy': None}
        else:
            fps = rate(m['fps']) if m.get('fps') else None
            got = fit_video(src, float(it['src_in']), float(it['src_out']), W, H, folder, how, fps)
            if not got:
                continue
            mid = f"fit-{it['media']}-{k}"
            ln = round(float(it['src_out']) - float(it['src_in']), 3)
            tl['media'][mid] = {**m, 'path': str(got), 'kind': 'asset', 'offset': None, 'duration': ln,
                                'width': out_size(W, H)[0], 'height': out_size(W, H)[1], 'fitted_from': src,
                                'edit_copy': None}
            it['src_in'], it['src_out'] = 0.0, ln
        it['media'] = mid
        n += 1
    return tl, n


# ---------------------------------------------------------------- 1.1.1: a ring of photos around your face

RING_BORDER = 0.035        # a ring photo's white border, a share of its height
COVER_BORDER = 0.004       # 1.1.3: a wall photo's thin white edge, a share of the frame's height
PILE_BORDER = 0.012        # 2.1.0: a pile photo's white border (a printed photo), a share of the frame's height
RING_FACE_H = 0.30         # a face fills about this share of its photo (head and shoulders)
PICTURE_EXT = ('.png', '.jpg', '.jpeg', '.webp')


def ring_photo(src, t, w, h, border=None):
    """One photo of a ring (1.1.1): the picture (or a clip's frame at second t) cropped to w x h around its biggest
    face (head and shoulders; no face found: the upper middle, where a portrait's face usually is), in a thin white
    border (border: its width in pixels; None: RING_BORDER of the height). A PIL RGBA image, or None."""
    import io
    import numpy as np
    from PIL import Image, ImageOps
    try:
        if Path(src).suffix.lower() in PICTURE_EXT:
            img = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
        else:
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t):.3f}', '-i', str(src), '-frames:v', '1',
                                '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
            img = Image.open(io.BytesIO(r.stdout)).convert('RGB')
    except Exception:
        return None
    iw, ih = img.size
    b = max(2, int(round(h * RING_BORDER))) if border is None else max(1, int(border))
    aw, ah = w - 2 * b, h - 2 * b
    aspect = aw / ah
    cx, cy, fh = 0.5, 0.33, None
    try:
        from . import vision
        k = min(1.0, 640 / max(iw, ih))
        small = np.asarray(img.resize((max(1, int(iw * k)), max(1, int(ih * k)))))[:, :, ::-1].copy()
        found = vision.faces(small, min_h=0.04)
        if found:
            cx, cy, fh = found[0][0], found[0][1], found[0][2]
    except Exception:
        pass
    ch = float(ih) if iw / ih > aspect else iw / aspect   # the largest crop of the photo's shape
    if fh:                                              # closer, when the face is small (a red-carpet full figure)
        ch = min(ch, max(fh * ih / RING_FACE_H, ih * 0.2))
    cw = ch * aspect
    if cw > iw:
        cw, ch = float(iw), iw / aspect
    x0 = min(max(0.0, cx * iw - cw / 2), iw - cw)
    y0 = min(max(0.0, cy * ih - 0.42 * ch), ih - ch)   # the face a little above the middle
    pic = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((aw, ah), Image.LANCZOS)
    tile = Image.new('RGBA', (w, h), (255, 255, 255, 255))
    tile.paste(pic, (b, b))
    return tile


def _over(frame, pic, x, y, clip=False):
    """pic over frame with its top-left corner at (x, y), which may lie outside the frame (2.1.0: a pile's photos
    reach past the edges). clip: the old way, the corner moved inside the frame (a ring's shadow)."""
    if clip:
        x, y = max(0, x), max(0, y)
    sx, sy = max(0, -x), max(0, -y)
    if sx >= pic.width or sy >= pic.height or x >= frame.width or y >= frame.height:
        return
    part = pic.crop((sx, sy, min(pic.width, sx + frame.width - max(0, x)), min(pic.height, sy + frame.height - max(0, y))))
    frame.alpha_composite(part, (max(0, x), max(0, y)))


def with_rings(timeline, folder):
    """1.1.1 (the owner, 2026-12-12: many actresses "from top left, then next, then next, to the top right, a
    rectangular edge loop"): a ring's photos (V2 items with "ring", each in its box from the B-roll placing) appear
    one after another and stay, so your face ends up framed by them. One track can't hold several pictures at once,
    so each step becomes one frame-sized see-through picture with every photo so far (as the purple cards are made),
    lasting until the next photo comes. -> (timeline copy, how many rings)."""
    groups = {}                     # a ring inside the cold open plays twice: the copy in front is a ring of its own
    for it in sorted(timeline['tracks'].get('V2') or [], key=lambda x: x['rec_f']):
        if it.get('ring') and it.get('box') and not it.get('placeholder'):
            groups.setdefault((it['ring'], it.get('cold_open') or False), []).append(it)
    if not groups:
        return timeline, 0
    import json
    from PIL import Image, ImageFilter
    tl = copy.deepcopy(timeline)
    W, H = int(tl['width']), int(tl['height'])
    fps = rate(tl['fps'])
    v2 = sorted(tl['tracks']['V2'], key=lambda x: x['rec_f'])
    tl['tracks']['V2'] = v2
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    made = set()
    for name, front in groups:
        items = [it for it in v2 if it.get('ring') == name and (it.get('cold_open') or False) == front
                 and it.get('box') and not it.get('placeholder')]
        photos = []
        for it in items:
            m = tl['media'].get(it['media']) or {}
            src = m.get('path')
            bx = it['box']
            t = float(it.get('src_in') or 0) + 0.4 * (float(it.get('src_out') or 0) - float(it.get('src_in') or 0))
            if bx.get('cover'):                         # 1.1.3: a wall: edge to edge, every pixel of the frame
                x0, x1 = math.floor(W * (bx['cx'] - bx['w'] / 2) + 1e-6), math.ceil(W * (bx['cx'] + bx['w'] / 2) - 1e-6)
                y0, y1 = math.floor(H * (bx['cy'] - bx['h'] / 2) + 1e-6), math.ceil(H * (bx['cy'] + bx['h'] / 2) - 1e-6)
                pic = (ring_photo(src, t, x1 - x0, y1 - y0, border=round(H * COVER_BORDER))
                       if src and Path(src).exists() else None)
                photos.append((pic, x0, y0, src, t))
                continue
            if bx.get('pile'):                          # 2.1.0: a pile: a printed photo (white border), tilted
                w, h = int(W * bx['w']) // 2 * 2, int(H * bx['h']) // 2 * 2
                pic = ring_photo(src, t, w, h, border=round(H * PILE_BORDER)) if src and Path(src).exists() else None
                if pic is not None and bx.get('angle'):
                    from PIL import Image
                    pic = pic.rotate(float(bx['angle']), resample=Image.BICUBIC, expand=True)
                photos.append((pic, int(round(W * bx['cx'] - pic.width / 2)) if pic else 0,
                               int(round(H * bx['cy'] - pic.height / 2)) if pic else 0, src, t))
                continue
            w, h = int(W * bx.get('w', bx['scale'])) // 2 * 2, int(H * bx.get('h', bx['scale'])) // 2 * 2
            pic = ring_photo(src, t, w, h) if src and Path(src).exists() else None
            photos.append((pic, int(W * bx['cx'] - w / 2), int(H * bx['cy'] - h / 2), src, t))
        if not any(p[0] for p in photos):
            continue
        key = hashlib.sha1(json.dumps([[str(p[3]), round(p[4], 2), p[1], p[2]] for p in photos] + [W, H])
                           .encode('utf-8')).hexdigest()[:10]
        frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        for k, (it, (pic, x, y, _, _)) in enumerate(zip(items, photos)):
            if pic is not None:                         # a soft shadow under it, then the photo
                bx0 = it.get('box') or {}
                pad = max(4, pic.height // (30 if bx0.get('cover') else 40 if bx0.get('pile') else 12))
                if bx0.get('pile'):                     # (a tilted photo: the shadow has its shape)
                    sh = Image.new('RGBA', (pic.width + 2 * pad, pic.height + 2 * pad), (0, 0, 0, 0))
                    sh.paste((0, 0, 0, 150), (pad, pad), pic.getchannel('A'))
                else:
                    sh = Image.new('RGBA', (pic.width + 2 * pad, pic.height + 2 * pad), (0, 0, 0, 0))
                    sh.paste((0, 0, 0, 130), (pad, pad, pad + pic.width, pad + pic.height))
                sh = sh.filter(ImageFilter.GaussianBlur(pad / 2))
                _over(frame, sh, x - pad, y - pad + pad // 3, clip=not bx0.get('pile'))
                _over(frame, pic, x, y)
            png = folder / f'ring-{name}-{key}-{k:02d}.png'
            if not (png.exists() and png.stat().st_size > 0):
                frame.save(png)
            nxt = items[k + 1]['rec_f'] if k + 1 < len(items) else None
            end = it['rec_f'] + it['len_f']             # lasts until the next photo comes, when V2 is free till then
            if nxt and nxt > end and not any(o is not it and end <= o['rec_f'] < nxt for o in v2):
                it['len_f'] = nxt - it['rec_f']
            mid = f'ring-{name}{"-front" if front else ""}{front if front and front is not True else ""}-{k}'
            tl['media'][mid] = {'path': str(png), 'kind': 'still', 'width': W, 'height': H, 'edit_copy': None,
                                'ring_of': str(photos[k][3])}
            it.update(media=mid, src_in=0.0, src_out=round(float(it['len_f']) / float(fps), 6), layout='full',
                      overlay=True, ring_step=k + 1)
            it.pop('box', None)
        made.add(name)
    return tl, len(made)
