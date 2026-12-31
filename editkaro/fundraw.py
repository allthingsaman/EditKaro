"""The pictures of the fun layer (EK-040): a meme cut out of its green background, a sticker or an emoji that pops in, a joke caption, one
word he says, a white flash, a picture that stands still. Each becomes a run of see-through pictures the size of the video and the same as a
ProRes 4444 file, as the moving graphics do (graphics.py), so the EditKaro button brings each one into Resolve as one clip.

Drawn with OpenCV and Pillow, no browser: about a second of work for a second on screen. Nothing here decides what comes where
(`fun.py` does).
"""
import hashlib
import json
import math
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

import numpy as np

V = 1                          # a change of the drawing: everything is drawn again
IN_S, OUT_S = 0.16, 0.14       # it comes and goes this fast
FLASH_S = 0.28
WORD_COLOURS = ('#FFFFFF', '#FFE14D', '#FF5FA2', '#FF4B3E', '#5CE1FF')       # one after the other, on black edges
SAFE = 0.035                   # this much air to the edge of the picture


# ---------------------------------------------------------------- the pieces: a picture with its see-through part

def corner_colour(img):
    """(b, g, r) of the picture's border and how much of the border has it: a clip on a green (or blue) background."""
    h, w = img.shape[:2]
    m = max(2, int(0.04 * min(h, w)))
    edge = np.concatenate([img[:m].reshape(-1, 3), img[:, :m].reshape(-1, 3), img[:, -m:].reshape(-1, 3)]).astype(np.int16)
    mid = np.median(edge, axis=0)
    return tuple(int(v) for v in mid), float((np.abs(edge - mid).max(1) < 40).mean())


def screen_of(pics):
    """The colour behind a clip ('#00ff00'), or None: a green or blue that fills the border of nearly every picture."""
    found = []
    for p in pics:
        (b, g, r), share = corner_colour(p)
        top = sorted((b, g, r))
        if share > 0.7 and top[2] - top[1] > 45 and top[2] > 90 and max(b, g) == top[2]:
            found.append((r, g, b))
    if len(found) < 0.7 * len(pics) or not found:
        return None
    r, g, b = (int(np.median([f[k] for f in found])) for k in range(3))
    return f'#{r:02x}{g:02x}{b:02x}'


def key_filter(colour, near=0.16, soft=0.07):
    """ffmpeg's filters that take this colour out, and its shine on the edges."""
    r, g, b = (int(colour[k:k + 2], 16) for k in (1, 3, 5))
    return f'format=yuv444p,chromakey=0x{colour[1:]}:{near}:{soft},despill=type={"green" if g >= b else "blue"}'


def clip_frames(item, fps, h, most_s=None):
    """RGBA pictures of a shelf clip, `h` high, at the video's own speed. item: {'path', 'key'?, 'crop'?, 'in'?, 'out'?, 'w', 'h'}."""
    a, b = float(item.get('in') or 0.0), item.get('out')
    dur = (float(b) - a) if b else None
    if most_s:
        dur = min(dur or most_s, most_s)
    x, y, w0, h0 = item.get('crop') or (0, 0, int(item['w']), int(item['h']))
    w = max(2, int(round(w0 * h / h0)) // 2 * 2)
    h = max(2, int(h) // 2 * 2)
    vf = ','.join(([key_filter(item['key'])] if item.get('key') else []) + [f'crop={w0}:{h0}:{x}:{y}', f'scale={w}:{h}:flags=lanczos',
                  f'fps={Fraction(fps).limit_denominator(100000)}', 'format=rgba'])
    r = subprocess.run(['ffmpeg', '-v', 'error', *(['-ss', f'{a:.3f}'] if a else []), *(['-t', f'{dur:.3f}'] if dur else []), '-i', str(item['path']),
                        '-an', '-vf', vf, '-pix_fmt', 'rgba', '-f', 'rawvideo', '-'], capture_output=True)
    n = len(r.stdout) // (w * h * 4)
    if not n:
        raise RuntimeError(f"{Path(item['path']).name} can't be read: {r.stderr.decode('utf-8', 'replace')[-160:]}")
    pics = list(np.frombuffer(r.stdout, np.uint8, count=n * w * h * 4).reshape(n, h, w, 4))
    k = min(n - 1, int(round(float(item.get('hold') or 0.0) * float(fps))))
    return [pics[k]] * k + pics[k:] if k > 0 else pics       # (its first bright picture stands while it is still dark: funbright.py)


def moving_picture(path, fps, h, dur):
    """RGBA pictures of a sticker: a still, or an animated GIF or WebP played round and round."""
    from PIL import Image
    im = Image.open(path)
    n_in = getattr(im, 'n_frames', 1)
    w = max(2, int(round(im.width * h / im.height)))
    pics, ends, t = [], [], 0.0
    for k in range(min(n_in, 400)):
        im.seek(k)
        pics.append(np.array(im.convert('RGBA').resize((w, int(h)), Image.LANCZOS)))
        t += max(0.02, float(im.info.get('duration') or 100) / 1000)
        ends.append(t)
    if len(pics) == 1:
        return pics
    return [pics[int(np.searchsorted(ends, (k / float(fps)) % t, side='right')) % len(pics)] for k in range(int(dur * float(fps)) + 1)]


def emoji_picture(text, h):
    """One emoji, `h` high, in the computer's own colour emoji font (None when there is none)."""
    from PIL import Image, ImageDraw, ImageFont
    for name, px in (('seguiemj.ttf', max(96, int(h * 1.05))), ('/System/Library/Fonts/Apple Color Emoji.ttc', 160),
                     ('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', 109)):
        try:
            f = ImageFont.truetype(name, px)
            break
        except OSError:
            continue
    else:
        return None
    w = int(px * 1.7 * max(1, len(text)))
    im = Image.new('RGBA', (w, px * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((w // 2, px), text, font=f, embedded_color=True, anchor='mm')
    box = im.getbbox()
    if not box:
        return None
    im = im.crop((box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4))          # (air around it: turned, its edge stays round)
    return np.array(im.resize((max(1, round(im.width * h / im.height)), int(h)), Image.LANCZOS))


def letters_font(text, px, width=112, weight=850):
    """The letters of the drawn jokes (jokes.py) for words Pillow draws; his brand font or Hindi letters: as everywhere (polish.font_for)."""
    from PIL import ImageFont
    from .common import ROOT
    from .polish import brand_font, font_for, has_devanagari
    if has_devanagari(text) or brand_font():
        return font_for(text, px)
    try:
        f = ImageFont.truetype(str(ROOT / 'assets' / 'fonts' / 'Archivo.ttf'), px)
        f.set_variation_by_axes([{b'Weight': weight, b'Width': width}.get(a.get('name'), a['default']) for a in f.get_variation_axes()])
        return f
    except (OSError, NotImplementedError):
        return font_for(text, px)


def spoken_picture(text, W, H, size=0.10, colour='#FFFFFF', most_w=0.86):
    """Words with a soft shadow, no black edge (his review of 27 Dec 2026); settings.json "text_animations": "simple" = with the edge, as before."""
    from .textmotion import simple
    return words_picture(text, W, H, size, colour, most_w, soft=not simple())


def name_tag(text, W, H, size=0.06, most_w=0.4):
    """Who a meme stands for: dark letters on a slanted yellow tag. -> RGBA. ("simple": white words with a black edge, as before.)"""
    from PIL import Image, ImageDraw, ImageFilter
    from . import textdraw
    from .textmotion import simple
    if simple():
        return words_picture(text, W, H, size, '#FFFFFF', most_w)
    px, probe = max(16, int(size * 0.86 * H)), ImageDraw.Draw(Image.new('RGBA', (8, 8)))
    font = letters_font(text, px)
    while textdraw.length(probe, text, font) > most_w * W and px > 14:
        px = int(px * 0.93)
        font = letters_font(text, px)
    asc, desc = font.getmetrics()
    tw, th, air = int(textdraw.length(probe, text, font)), asc + desc, max(6, px // 3)
    w, h, lean = tw + int(px * 1.1), int(th * 1.12), int(th * 0.14)
    big = Image.new('L', ((w + 2 * lean + 2 * air) * 2, (h + 2 * air) * 2), 0)           # (drawn twice as large: a slanted edge without steps)
    ImageDraw.Draw(big).polygon([(2 * (air + 2 * lean), 2 * air), (2 * (air + w + 2 * lean), 2 * air), (2 * (air + w), 2 * (air + h)), (2 * air, 2 * (air + h))], fill=255)
    slab = big.resize((big.width // 2, big.height // 2), Image.LANCZOS)
    out = Image.new('RGBA', slab.size, (0, 0, 0, 0))
    out.putalpha(slab.transform(slab.size, Image.AFFINE, (1, 0, 0, 0, 1, -max(2, px // 12))).filter(ImageFilter.GaussianBlur(air / 3)).point(lambda v: int(v * 0.55)))
    out.alpha_composite(Image.merge('RGBA', (*(slab.point(lambda v, c=c: c) for c in (255, 214, 10)), slab)))
    textdraw.text(out, (air + lean + (w - tw) / 2, air + (h - th) / 2), text, font, (16, 17, 22, 255))
    return np.array(out)


def words_picture(text, W, H, size=0.10, colour='#FFFFFF', most_w=0.86, edge=0.13, soft=False):
    """Bold words with a thick black edge, on one line or two. -> RGBA, as small as the words are. soft: a shadow instead of the edge."""
    from PIL import Image, ImageDraw, ImageFilter
    from . import textdraw
    from .polish import font_for
    font_for = letters_font if soft else font_for
    px = max(20, int(size * H))
    probe = ImageDraw.Draw(Image.new('RGBA', (8, 8)))

    def lines_at(px):
        f = font_for(text, px)
        if textdraw.length(probe, text, f) <= most_w * W:
            return f, [text]
        words, best = text.split(), None
        for k in range(1, len(words)):
            two = [' '.join(words[:k]), ' '.join(words[k:])]
            w = max(textdraw.length(probe, x, f) for x in two)
            if best is None or w < best[0]:
                best = (w, two)
        return f, best[1] if best else [text]
    font, rows = lines_at(px)
    while max(textdraw.length(probe, r, font) for r in rows) > most_w * W and px > 20:
        px = int(px * 0.92)
        font, rows = lines_at(px)
    asc, desc = font.getmetrics()
    e, step = max(2, int(px * edge)), int((asc + desc) * 0.98)
    w = int(max(textdraw.length(probe, r, font) for r in rows)) + 4 * e
    h = step * len(rows) + 4 * e
    mask = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    for k, r in enumerate(rows):
        textdraw.text(mask, ((w - textdraw.length(probe, r, font)) / 2, 2 * e + k * step), r, font, (255, 255, 255, 255))
    a = mask.getchannel('A')
    import cv2
    ring = cv2.dilate(np.array(a), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * e + 1, 2 * e + 1)))
    ring = np.array(Image.fromarray(ring).filter(ImageFilter.GaussianBlur(0.8)))
    if soft:
        near, far = (np.array(x.filter(ImageFilter.GaussianBlur(r)), np.float32) for x, r in ((a, px * 0.03), (Image.fromarray(ring), px * 0.075)))
        ring = np.maximum(np.array(a, np.float32), np.clip(0.55 * near + 0.5 * far, 0, 215)).astype(np.uint8)
    rgb = tuple(int(colour[k:k + 2], 16) for k in (1, 3, 5))
    out = np.zeros((h, w, 4), np.uint8)
    out[..., 3] = ring
    al = np.array(a, np.float32)[..., None] / 255
    out[..., :3] = (al * np.array(rgb, np.float32)).astype(np.uint8)
    return out


# ---------------------------------------------------------------- how it moves

def _over(x, k=1.9):
    """0 to 1 with a small jump over it: things that pop."""
    x = min(1.0, max(0.0, x)) - 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2


def motion(how, t, dur):
    """(scale, dx, dy, turned in degrees, alpha) at second t; dx and dy are shares of its own size."""
    left = dur - t
    out = min(1.0, max(0.0, left / OUT_S))
    if how == 'slide_left':
        return 1.0, -(1 - _over(t / 0.28, 1.1)) * 1.3 - (1 - out) * 1.3, 0.0, 0.0, 1.0
    if how == 'slide_right':
        return 1.0, (1 - _over(t / 0.28, 1.1)) * 1.3 + (1 - out) * 1.3, 0.0, 0.0, 1.0
    if how == 'rise':
        return 1.0, 0.0, (1 - _over(t / 0.28, 1.1)) * 1.2 + (1 - out) * 1.2, 0.0, 1.0
    if how == 'cut':
        return 1.0, 0.0, 0.0, 0.0, 1.0
    if how == 'pulse':
        return max(0.02, _over(t / IN_S)) * (1 + 0.035 * math.sin(2 * math.pi * 2.2 * t)) * (0.4 + 0.6 * out), 0.0, 0.0, 0.0, out
    if how == 'wobble':
        return max(0.02, _over(t / IN_S)) * (0.4 + 0.6 * out), 0.0, 0.0, 7.0 * math.sin(2 * math.pi * 1.7 * t) * max(0.0, 1 - t / 1.6), out
    return max(0.02, _over(t / IN_S)) * (0.4 + 0.6 * out), 0.0, 0.0, 0.0, out          # pop


def premultiplied(pic):
    p = pic.astype(np.uint16)
    return np.dstack([(p[..., :3] * p[..., 3:] // 255).astype(np.uint8), pic[..., 3]])


def on_frame(pre, cx, cy, move, W, H):
    """The picture (premultiplied) laid on a see-through frame, its middle at cx, cy (pixels), scaled, moved and turned. Only the part of
    the frame it covers is worked on."""
    import cv2
    s, dx, dy, deg, alpha = move
    h, w = pre.shape[:2]
    page = np.zeros((H, W, 4), np.uint8)
    if s <= 0.021 or alpha <= 0.004:
        return page
    m = cv2.getRotationMatrix2D((w / 2, h / 2), deg, s)
    m[0, 2] += cx + dx * w - w / 2
    m[1, 2] += cy + dy * h - h / 2
    corners = (m @ np.array([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1]], np.float64))
    x0, y0 = (max(0, int(v) - 2) for v in corners.min(1))
    x1, y1 = (min(q, int(v) + 3) for v, q in zip(corners.max(1), (W, H)))
    if x1 <= x0 or y1 <= y0:
        return page
    m[0, 2] -= x0
    m[1, 2] -= y0
    got = cv2.warpAffine(pre, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = got[..., 3:].astype(np.uint16)
    rgb = np.minimum(255, got[..., :3].astype(np.uint16) * 255 // np.maximum(a, 1)).astype(np.uint8)
    page[y0:y1, x0:x1, :3] = rgb
    page[y0:y1, x0:x1, 3] = (a[..., 0] * alpha).astype(np.uint8) if alpha < 1 else got[..., 3]
    return page


# ---------------------------------------------------------------- one thing, drawn

def frames(job, W, H, fps):
    """The see-through frames of one thing of the fun layer. job: {'kind', 'dur', 'cx', 'cy' (shares), 'h' (share), 'motion', ...}"""
    n = max(1, int(round(job['dur'] * float(fps))))
    kind = job['kind']
    if kind == 'design':                                    # EK-043: a written joke as a moving graphic, drawn before
        from .jokes import pages
        yield from pages(job['drawn'], W, H)
        return
    if job.get('tm'):                                       # EK-043: a text with one of the new movements or styles, a title, the bars
        from .textmotion import frames as moving
        yield from moving(job, W, H, fps)
        return
    if kind == 'flash':
        for k in range(n):
            page = np.zeros((H, W, 4), np.uint8)
            page[..., :3] = 255
            page[..., 3] = int(round(235 * max(0.0, 1 - k / max(1, n - 1)) ** 1.6))
            yield page
        return
    if kind == 'still':
        import cv2
        src = cv2.imdecode(np.fromfile(job['picture'], np.uint8), cv2.IMREAD_COLOR)
        src = cv2.cvtColor(cv2.resize(src, (W, H), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB)
        if job.get('grey'):
            src = cv2.cvtColor(cv2.cvtColor(src, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        fx, fy = job.get('to') or (0.5, 0.5)
        for k in range(n):
            s = 1 + float(job.get('push', 0.12)) * k / n
            m = np.array([[s, 0, fx * W * (1 - s)], [0, s, fy * H * (1 - s)]], np.float32)
            page = np.full((H, W, 4), 255, np.uint8)
            page[..., :3] = cv2.warpAffine(src, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            yield page
        return
    h = job['h'] * H
    if kind == 'full':
        pics = clip_frames({**job['item'], 'key': None}, fps, H, job['dur'])
        for k in range(n):
            p = pics[min(k, len(pics) - 1)]
            page = np.zeros((H, W, 4), np.uint8)
            page[..., 3] = 255
            w = min(W, p.shape[1])
            x, x0 = (W - w) // 2, (p.shape[1] - w) // 2
            page[:p.shape[0], x:x + w] = p[:H, x0:x0 + w]
            page[..., 3] = 255
            yield page
        return
    if kind == 'words':                                     # one exchange, word by word, each at its own second
        made, last = {}, None
        blank = np.zeros((H, W, 4), np.uint8)
        for k in range(n):
            t = k / float(fps)
            now = next((x for x in job['list'] if x[0] <= t < x[1]), None)
            if now is None:
                last = None
                yield blank
                continue
            if now[2] not in made:
                made[now[2]] = premultiplied(spoken_picture(now[2], W, H, job['h'], job.get('colour') or '#FFFFFF', 0.86))
            key = (now[0], motion('pop', t - now[0] + 1 / float(fps), 9.0))
            if key != last:
                page = on_frame(made[now[2]], job['cx'] * W, job['cy'] * H, key[1], W, H)
            last = key
            yield page
        return
    if kind == 'clip':
        pics = clip_frames(job['item'], fps, h, job['dur'])
    elif kind == 'sticker':
        pics = moving_picture(job['item']['path'], fps, h, job['dur'])
    elif kind == 'comment':                                 # EK-041: a viewer's comment, his name a grey bar
        from .funscene import comment_picture
        pics = [comment_picture(job['text'], W, H)]
    elif kind == 'emoji':
        pics = [emoji_picture(job['text'], int(h))]
        if pics[0] is None:
            raise RuntimeError('no colour emoji font on this computer')
    else:                                                   # words
        pics = [spoken_picture(job['text'], W, H, job['h'], job.get('colour') or '#FFFFFF', job.get('most_w', 0.86))]
    last, page, pre, up = None, None, {}, 0
    if job.get('label') and kind in ('clip', 'sticker'):    # EK-041: who it stands for, above it
        from .funscene import on_top
        pics, up = on_top(pics, job['label'], W, H)
    for k in range(n):
        i = min(k, len(pics) - 1) if len(pics) > 1 else 0
        if i not in pre:
            pre = {i: premultiplied(pics[i])}
        now = (i, motion(job.get('motion') or 'pop', k / float(fps), job['dur']))
        if now != last:                                     # (it stands still: the same picture again)
            page = on_frame(pre[i], job['cx'] * W, job['cy'] * H - up / 2, now[1], W, H)
        last = now
        yield page


def signature(job, W, H, fps):
    item = job.get('item') or {}
    files = [str(p) for p in (item.get('path'), job.get('picture')) if p]
    stamp = [[f, Path(f).stat().st_size if Path(f).exists() else 0] for f in files]
    own = []
    if job.get('kicker'):                                   # (the line above a title moved, 27 Dec 2026: those titles are drawn again, nothing else)
        from .textmotion import KICKER_GAP
        own = [KICKER_GAP]
    if job.get('label') or (job.get('text') and not job.get('tm') and job.get('kind') not in ('emoji', 'comment', 'design')) or job.get('kind') == 'words':
        from .textmotion import simple
        own += [] if simple() else ['soft']                 # (the name tag, the words with a shadow: 27 Dec 2026)
    return hashlib.md5(json.dumps([V, job, stamp, W, H, str(fps), *own], sort_keys=True, default=str).encode()).hexdigest()[:16]


def make(job, out_dir, W, H, fps, cache=True):
    """Draws it: out_dir/f-<code>/frame_000001.png ... and f-<code>.mov. -> graphics.make's dict ('cached' when it was drawn before)."""
    import cv2
    from .common import load_json, rebuild_all, save_json
    from .graphics import to_mov
    out_dir = Path(out_dir)
    sig = signature(job, W, H, fps)
    old = load_json(out_dir / 'made.json', {}) or {}
    if cache and not rebuild_all() and old.get('sig') == sig and Path(old['got']['mov']).exists() and Path(old['got']['pattern'] % 1).exists():
        return {**old['got'], 'cached': True}
    shutil.rmtree(out_dir, ignore_errors=True)
    pics = out_dir / f'f-{sig[:8]}'
    pics.mkdir(parents=True)

    def write(page, numbers):                               # (one picture, once for every frame it stands still)
        data = cv2.imencode('.png', cv2.cvtColor(page, cv2.COLOR_RGBA2BGRA), [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes()
        for k in numbers:
            (pics / f'frame_{k:06d}.png').write_bytes(data)
    n, last, numbers, waiting = 0, None, [], []
    with ThreadPoolExecutor(4) as pool:                     # (writing them is most of the work)
        for page in frames(job, W, H, fps):
            n += 1
            if page is not last and last is not None:
                waiting.append(pool.submit(write, last, numbers))
                numbers = []
                if len(waiting) > 12:                       # (never a whole clip in memory)
                    waiting.pop(0).result()
            last = page
            numbers.append(n)
        waiting.append(pool.submit(write, last, numbers))
        for x in waiting:
            x.result()
    got = {'pattern': str(pics / 'frame_%06d.png'), 'first': 1, 'last': n, 'frames': n, 'mov': to_mov(pics, 1, fps)}
    save_json(out_dir / 'made.json', {'sig': sig, 'got': got})
    return got
