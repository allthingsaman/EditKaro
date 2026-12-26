"""A still picture that moves (EK-032): the slow zoom of a documentary, in and out by turns, towards what the line is about.

    whole     the picture in the frame: cropped to it when its shape is close, else whole over a blurred copy of itself (a tall
              painting in a wide video), with a slow zoom to the point that matters
    detail    another part of the same picture, close (`busiest` finds one when nobody named it): a second look, so one picture
              can stay longer without standing still

polish.kenburns does the same for a talking video with a few pictures; here nearly the whole video is stills, so each frame is one
subpixel warp (cv2) of a picture made to fit once, about ten times as fast and without its small shakes. A clip is kept in
polish/moving/ under a name that says what it shows, so only changed ones are made again.
"""
import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

from .common import rebuild_all

PER_S = 0.035                     # the picture grows by this share a second ...
MOST = 1.30                       # ... and by this much at most over its whole time
FILL = (0.70, 1.70)               # its shape against the frame's: in this range it is cropped to fill the frame, else shown whole
DETAIL = 1.65                     # a detail: this much closer than the picture filling the frame ...
DETAIL_TALL = 1.15                # ... or this much, for one shown whole before (filling the frame is already close)
SOFT = 2.0                        # a detail never blows the picture's own pixels up more than this
WINDOW = 0.45                     # `busiest` looks for a part this large (a share of each side)
VERSION = 1


def _cv2():
    import cv2
    return cv2


def read(path):
    """A picture as BGR (a see-through one over dark grey; any letter in its name, on Windows too), or None."""
    import numpy as np
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    try:
        im = ImageOps.exif_transpose(Image.open(path))
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA')
            back = Image.new('RGBA', im.size, (24, 25, 30, 255))
            im = Image.alpha_composite(back, im)
        return np.asarray(im.convert('RGB'))[:, :, ::-1].copy()
    except (OSError, ValueError):
        return None


def busiest(img, n=2, window=WINDOW):
    """The middles (shares of the picture) of the n parts where most is drawn, apart from each other, the busiest first."""
    import numpy as np
    cv2 = _cv2()
    h, w = img.shape[:2]
    k = 120 / max(w, h)
    small = cv2.cvtColor(cv2.resize(img, (max(8, int(w * k)), max(8, int(h * k))), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    g = small.astype(np.float32)
    e = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))
    sh, sw = small.shape
    b = max(1, int(0.04 * min(sh, sw)))                     # a frame or a torn edge is no part of the picture
    e[:b], e[-b:], e[:, :b], e[:, -b:] = 0, 0, 0, 0
    ww, wh = max(3, int(sw * window)) | 1, max(3, int(sh * window)) | 1
    score = cv2.blur(e, (ww, wh), borderType=cv2.BORDER_CONSTANT)
    ys, xs = np.mgrid[0:sh, 0:sw]
    inside = (xs >= ww // 2) & (xs < sw - ww // 2) & (ys >= wh // 2) & (ys < sh - wh // 2)
    score = np.where(inside, score, -1.0)
    out = []
    for _ in range(n):
        y, x = np.unravel_index(int(np.argmax(score)), score.shape)
        if score[y, x] <= 0:
            break
        out.append((round(float(x + 0.5) / sw, 3), round(float(y + 0.5) / sh, 3)))
        score[(np.abs(xs - x) < ww * 0.6) & (np.abs(ys - y) < wh * 0.6)] = -1.0
    return out


def fills(w, h, W, H):
    """Is a picture of this shape cropped to the frame (True), or shown whole over a blurred copy of itself?"""
    return FILL[0] <= (w / h) / (W / H) <= FILL[1]


def canvas(img, W, H, fill, closest):
    """The picture as large as the closest moment needs it -> (canvas, (x0, y0, w, h) of the picture in it)."""
    cv2 = _cv2()
    h, w = img.shape[:2]
    cw, ch = int(round(W * closest)), int(round(H * closest))

    def sized(s):
        size = (max(2, int(round(w * s))), max(2, int(round(h * s))))
        return cv2.resize(img, size, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    if fill:
        pic = sized(max(cw / w, ch / h))
        return pic, (0, 0, pic.shape[1], pic.shape[0])
    big = cv2.resize(img, (max(2, w * 200 // max(w, h)), max(2, h * 200 // max(w, h))), interpolation=cv2.INTER_AREA)
    k = max(200 * cw / ch / big.shape[1], 200 / big.shape[0])           # the blurred copy, made small and then large
    big = cv2.resize(big, (int(big.shape[1] * k) + 1, int(big.shape[0] * k) + 1))
    bw, bh = int(200 * cw / ch), 200
    x, y = (big.shape[1] - bw) // 2, (big.shape[0] - bh) // 2
    back = cv2.GaussianBlur(big[y:y + bh, x:x + bw], (0, 0), 9)
    back = cv2.resize((back * 0.55).astype('uint8'), (cw, ch), interpolation=cv2.INTER_CUBIC)
    pic = sized(min(cw / w, ch / h))
    px, py = (cw - pic.shape[1]) // 2, (ch - pic.shape[0]) // 2
    back[py:py + pic.shape[0], px:px + pic.shape[1]] = pic
    return back, (px, py, pic.shape[1], pic.shape[0])


def path_of(w, h, W, H, seconds, inward=True, look=None, detail=None, per_s=PER_S):
    """The move -> {'fill', 'z': (first zoom, last zoom), 'look': the point it moves to (a share of the picture), 'centred'}."""
    grow = min(MOST, 1.0 + per_s * max(0.5, seconds))
    fill = fills(w, h, W, H)
    if detail:
        z = DETAIL if fill else DETAIL_TALL
        up = max(W / w, H / h)                              # how much the picture is blown up when it fills the frame
        z = max(1.2 if fill else 1.0, min(z, SOFT / (up * grow)))
        a, b, fill, at = z, z * grow, True, tuple(detail)
    else:
        a, b, at = 1.0, grow, tuple(look or (0.5, 0.45))
    return {'fill': fill, 'z': (a, b) if inward else (b, a), 'look': at, 'centred': bool(detail)}


def window(move, e, size, box, W, H, closest):
    """What the frame shows at moment e (0 to 1): (left, top, width, height) in the canvas's pixels, always inside it."""
    cw, ch = size
    za, zb = move['z']
    z = za * (zb / za) ** e
    ww, wh = W * closest / z, H * closest / z
    fx = (box[0] + move['look'][0] * box[2]) / cw
    fy = (box[1] + move['look'][1] * box[3]) / ch
    if move['centred']:
        x, y = fx * cw - ww / 2, fy * ch - wh / 2
    else:                                                   # the point keeps its place on screen while everything grows
        x, y = (cw - ww) * fx, (ch - wh) * fy
    return min(max(0.0, x), cw - ww), min(max(0.0, y), ch - wh), ww, wh


def codec_args(H):
    """What the moving clip is written with: H.264 where Resolve reads it, DNxHR on Linux (its free Resolve can't)."""
    if sys.platform.startswith('linux'):
        return ['-c:v', 'dnxhd', '-profile:v', 'dnxhr_sq', '-pix_fmt', 'yuv422p'], '.mov'
    from . import card
    return [*card.x264_or_card('polish-video', H, 17, ('-pix_fmt', 'yuv420p')), '-g', '30'], '.mp4'


def name_for(src, stem, facts):
    st = Path(src).stat() if Path(src).is_file() else None
    key = hashlib.md5(json.dumps([str(src), st.st_size if st else 0, int(st.st_mtime) if st else 0, VERSION, facts],
                                 sort_keys=True, default=str).encode()).hexdigest()[:10]
    return f'{stem}-{key}'


def clip(src, folder, stem, W, H, frames, fps, inward=True, look=None, detail=None, per_s=PER_S, still=False):
    """The picture as a moving clip of `frames` frames -> its path (kept from the last build when nothing changed). still: no
    move at all (a page or a map whose last picture is held)."""
    import numpy as np
    cv2 = _cv2()
    fps = Fraction(fps)
    args, ext = codec_args(H)
    facts = [W, H, frames, str(fps), bool(inward), look, detail, per_s, still, ext]
    out = Path(folder) / (name_for(src, stem, facts) + ext)
    if out.exists() and not rebuild_all():
        return out
    img = read(src)
    if img is None:
        img = np.full((H, W, 3), 24, np.uint8)
    h, w = img.shape[:2]
    look = look or (busiest(img, 1) or [(0.5, 0.45)])[0]
    move = path_of(w, h, W, H, frames / float(fps), inward, look, detail, 0.0 if still else per_s)
    closest = max(move['z'])
    pic, box = canvas(img, W, H, move['fill'], closest)
    size = (pic.shape[1], pic.shape[0])
    Path(folder).mkdir(parents=True, exist_ok=True)
    tmp = out.with_name('tmp-' + out.name)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r',
                          f'{fps.numerator}/{fps.denominator}', '-i', '-', *args, '-r', f'{fps.numerator}/{fps.denominator}', str(tmp)],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        one = None
        for k in range(frames):
            x, y, ww, wh = window(move, k / max(1, frames - 1), size, box, W, H, closest)
            if one is None or not still:
                m = np.array([[ww / W, 0, x + 0.5 * ww / W - 0.5], [0, wh / H, y + 0.5 * wh / H - 0.5]], np.float64)
                one = cv2.warpAffine(pic, m, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                     borderMode=cv2.BORDER_REPLICATE).tobytes()
            p.stdin.write(one)
        p.stdin.close()
    except OSError:
        pass
    err = p.stderr.read().decode('utf-8', 'replace')
    if p.wait() != 0 or not tmp.exists():
        raise RuntimeError(f'{Path(src).name} could not be made into a moving clip: {err[-300:]}')
    tmp.replace(out)
    return out
