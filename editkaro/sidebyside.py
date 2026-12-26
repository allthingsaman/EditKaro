"""EK-029: two recordings in one picture. Where each one sits (small in a corner, half of the picture), the screen closer where
the mouse works, a private place blurred; for the saved video, the storyboard's stills and the files DaVinci Resolve gets.

`twoviews` decides, this draws. Two kinds of pictures:
  - a clip in a box or whole: Resolve places it itself (you can move it there), the saved video lays it with ffmpeg.
  - a stretch of the screen that goes closer or has something blurred: a small file made once (alongside/closer/), which
    Resolve, the saved video and the stills all show. So a blurred key is blurred everywhere, in Resolve too.
"""
import hashlib
import json
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from .common import die, rate

MADE_V = 1
CORNERS = ('bottom right', 'bottom left', 'top right', 'top left')
CORNER_H = 0.30                 # you in the corner: this share of the picture's height ...
CORNER_SHAPE = 4 / 3            # ... this wide for its height, around your face
CORNER_IN = 0.025               # this far from the edges (a share of the height)
FACE_IN_CORNER = 2.6            # the corner shows this many heights of your face
FACE_IN_HALF = 0.30             # side by side: a face this share of the height, both alike
EASE_S = 0.5                    # going closer and back
CLOSER_CRF = 16


# ---------------------------------------------------------------- where a picture sits

def fitted(m, W, H):
    """(width, height) of a recording inside the frame as it plays whole, in shares of the frame."""
    w, h = int(m.get('width') or W), int(m.get('height') or H)
    k = min(W / w, H / h)
    return w * k / W, h * k / H


def around(face, m, tall, shape):
    """The part of a recording (shares: x0, y0, x1, y1) `tall` of its height around a face, `shape` = width / height in pixels."""
    w, h = int(m['width']), int(m['height'])
    cx, cy, fh = face or (0.5, 0.42, 0.25)
    rh = min(1.0, tall)
    rw = rh * h * shape / w
    if rw > 1:                                          # (an upright phone: as wide as it is)
        rw, rh = 1.0, w / shape / h
    x0 = min(max(0.0, cx - rw / 2), 1 - rw)
    y0 = min(max(0.0, cy + 0.25 * fh - rh / 2), 1 - rh)  # the head and the shoulders
    return x0, y0, x0 + rw, y0 + rh


def placed(part, m, W, H, cx, cy, wide):
    """The box of a clip whose `part` is `wide` (a share of the frame) with its middle at cx, cy: as Resolve's Inspector counts:
    the whole clip's size and middle, and what is cut off its sides."""
    fw, fh = fitted(m, W, H)
    x0, y0, x1, y1 = part
    s = wide / ((x1 - x0) * fw)
    return {'scale': round(s, 5), 'cx': round(cx - ((x0 + x1) / 2 - 0.5) * fw * s, 5), 'cy': round(cy - ((y0 + y1) / 2 - 0.5) * fh * s, 5),
            'crop': {'left': round(x0, 5), 'right': round(1 - x1, 5), 'top': round(y0, 5), 'bottom': round(1 - y1, 5)}}


def seen_at(box, m, W, H):
    """Where a boxed clip is seen, in shares of the frame: (x0, y0, x1, y1)."""
    fw, fh = fitted(m, W, H)
    c, s = box.get('crop') or {}, box['scale']
    x = [box['cx'] + (v - 0.5) * fw * s for v in (c.get('left', 0), 1 - c.get('right', 0))]
    y = [box['cy'] + (v - 0.5) * fh * s for v in (c.get('top', 0), 1 - c.get('bottom', 0))]
    return x[0], y[0], x[1], y[1]


def corner_box(face, m, W, H, corner, size=CORNER_H):
    """You, small in a corner of your screen."""
    part = around(face, m, max(0.35, FACE_IN_CORNER * (face or (0, 0, 0.3))[2]), CORNER_SHAPE)
    wide = size * H * ((part[2] - part[0]) * m['width']) / ((part[3] - part[1]) * m['height']) / W
    ix, iy = CORNER_IN * H / W, CORNER_IN
    cx = 1 - ix - wide / 2 if 'right' in corner else ix + wide / 2
    cy = 1 - iy - size / 2 if 'bottom' in corner else iy + size / 2
    return placed(part, m, W, H, cx, cy, wide)


def half_box(face, m, W, H, side):
    """One of two people side by side: the left or the right half of the picture (a vertical video: the upper or the lower)."""
    fh = (face or (0, 0, 0.3))[2]
    tall = min(1.0, max(0.55, fh / FACE_IN_HALF))
    if H > W:
        part = around(face, m, tall, W / (H / 2))
        return placed(part, m, W, H, 0.5, 0.25 if side == 'left' else 0.75, 1.0)
    part = around(face, m, tall, (W / 2) / H)
    return placed(part, m, W, H, 0.25 if side == 'left' else 0.75, 0.5, 0.5)


# ---------------------------------------------------------------- closer, and blurred

def window(keys, s):
    """(middle x, middle y, width) of what is seen at second s of the screen recording: keys [[second, x, y, width]]."""
    if not keys:
        return 0.5, 0.5, 1.0
    if s <= keys[0][0]:
        return tuple(keys[0][1:])
    for (s0, *a), (s1, *b) in zip(keys, keys[1:]):
        if s <= s1:
            u = (s - s0) / max(1e-6, s1 - s0)
            u = u * u * (3 - 2 * u)
            return tuple(p + (q - p) * u for p, q in zip(a, b))
    return tuple(keys[-1][1:])


def unreadable(img, box):
    """A place of the picture nobody can read any more: patches as large as a letter, then smoothed. box: pixels."""
    import cv2
    x0, y0, x1, y1 = box
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    a = img[y0:y1, x0:x1]
    rows = max(1, int(round((y1 - y0) / max(24.0, img.shape[0] * 0.03))))
    cols = max(1, int(round((x1 - x0) / max(24.0, img.shape[0] * 0.03))))
    small = cv2.resize(a, (cols, rows), interpolation=cv2.INTER_AREA)
    img[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)


def shown(img, closer, s, m):
    """The screen's picture (the frame's size, numpy) at second s of its recording as the edit shows it."""
    import cv2
    H, W = img.shape[:2]
    fw, fh = fitted(m, W, H)
    ox, oy = (1 - fw) / 2, (1 - fh) / 2
    hidden = [b for a, z, b in closer.get('hide') or [] if a - 1e-6 <= s <= z + 1e-6]
    if hidden:
        img = img.copy()
        for x0, y0, x1, y1 in hidden:
            unreadable(img, (max(0, int((ox + x0 * fw) * W)), max(0, int((oy + y0 * fh) * H)),
                             min(W, int(np.ceil((ox + x1 * fw) * W))), min(H, int(np.ceil((oy + y1 * fh) * H)))))
    x, y, w = window(closer.get('keys'), s)
    if w > 0.999:
        return img
    M = np.array([[1 / w, 0, W / 2 - x * W / w], [0, 1 / w, H / 2 - y * H / w]], np.float64)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _sign(m, it, W, H, fps):
    st = Path(m['path']).stat()
    return hashlib.md5(json.dumps([MADE_V, m['path'], st.st_size, int(st.st_mtime), it['src_in'], it['len_f'], it['closer'], W, H, str(fps)],
                                  sort_keys=True).encode()).hexdigest()[:16]


def _make(out, m, it, W, H, fps):
    """One stretch of the screen, closer or blurred, as a file with two pictures to spare."""
    from . import card
    n = int(it['len_f']) + 2
    at = max(0.0, float(it['src_in']) - 0.25 / float(fps))
    read = card.ffmpeg_args('screen-closer', m['path'])['read']
    a = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', *read, '-ss', f'{at:.6f}', '-i', m['path'], '-map', '0:v:0', '-an',
                          '-vf', f'fps={fps.numerator}/{fps.denominator},scale={W}:{H}:force_original_aspect_ratio=decrease,'
                                 f'pad={W}:{H}:(ow-iw)/2:(oh-ih)/2', '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         stdout=subprocess.PIPE)
    tmp = out.with_suffix('.tmp.mp4')
    b = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                          '-r', f'{fps.numerator}/{fps.denominator}', '-i', '-', '-vf', 'format=yuv420p',
                          *card.x264_or_card('screen-closer', H, CLOSER_CRF), '-video_track_timescale', '90000', str(tmp)], stdin=subprocess.PIPE)
    size, img = W * H * 3, None
    try:
        for k in range(n):
            buf = a.stdout.read(size)
            if len(buf) == size:
                img = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            if img is None:
                break
            b.stdin.write(shown(img, it['closer'], float(it['src_in']) + k / float(fps), m).tobytes())
    except OSError:
        pass
    a.stdout.close()
    a.wait()
    try:
        b.stdin.close()
    except OSError:
        pass
    if b.wait() or img is None or not tmp.is_file():
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(out)
    return True


def attach(pdir, timeline, quiet=True):
    """The files of the stretches that go closer or hide something, made once and kept while nothing changes; the clips on O1 then
    point at them (export.picture_for). A place that must be blurred and can't be: stop, it is never shown."""
    items = [it for it in [*(timeline['tracks'].get('O1') or []), *timeline['tracks'].get('V1', [])] if it.get('closer')]     # (V1: EK-036,
    #                                                                          where only the screen was running it is there too)
    folder = Path(pdir) / 'alongside' / 'closer'
    if not items:
        for f in folder.glob('*.mp4'):
            f.unlink()
        return 0
    from . import card
    folder.mkdir(parents=True, exist_ok=True)
    W, H, fps = int(timeline['width']), int(timeline['height']), rate(timeline['fps'])
    want = {}
    for it in items:
        m = timeline['media'][it['media']]
        want.setdefault(folder / f'{_sign(m, it, W, H, fps)}.mp4', (m, it))
    for f in folder.glob('*.mp4'):
        if f not in want:
            f.unlink()
    todo = [(f, m, it) for f, (m, it) in want.items() if not f.is_file()]
    if todo and not quiet:
        s = sum(it['len_f'] for _, _, it in todo) / float(fps)
        print(f'   the screen closer or with something blurred: {len(todo)} stretch(es), {s:.0f} s ...', flush=True)
    list(card.together(lambda j: _make(j[0], j[1], j[2], W, H, fps), todo, min(2, card.at_once())))
    for it in items:
        m = timeline['media'][it['media']]
        f = folder / f'{_sign(m, it, W, H, fps)}.mp4'
        if f.is_file():
            it['picture'] = {'path': str(f.resolve()), 'from': it['src_in'], 'fps': timeline['fps'],
                             'duration': round((int(it['len_f']) + 2) / float(fps), 6)}
        elif it['closer'].get('hide'):
            die(f"a private place on your screen at {float(it['rec_in']):.1f} s could not be blurred, so nothing is made with it. "
                f"Run it again; or leave it out of the video: python run.py views {Path(pdir).name}")
        else:
            it.pop('picture', None)                     # (only not closer)
    return len(items)


# ---------------------------------------------------------------- one still

def visible(timeline, f):
    """The clips of the second recording's tracks that are seen at timeline frame f, from below."""
    return [(tr, it) for tr in ('O1', 'O2') for it in timeline['tracks'].get(tr) or []
            if it.get('enabled') is not False and it['rec_f'] <= f < it['rec_f'] + it['len_f']]


def still(timeline, f, t, W, H, first, grab):
    """The picture at frame f (clean second t) as the two recordings make it. first(): the first recording's own picture;
    grab(media, second, wide): one frame of a file. Pillow images."""
    from PIL import Image
    see = visible(timeline, f)
    if not see:
        return first()
    fps = rate(timeline['fps'])
    img = Image.new('RGB', (W, H)) if any(not it.get('box') for _, it in see) or len(see) > 1 else first()
    for _, it in see:
        m, box = timeline['media'][it['media']], it.get('box')
        s = float(it['src_in']) + (t - float(Fraction(it['rec_f']) / fps))
        wide = W if not box or it.get('closer') else int(W * box['scale'] * fitted(m, W, H)[0]) + 2
        pic = grab(m, s, min(wide, 2 * W))
        if pic is None:
            continue
        if it.get('closer') or not box:
            fw, fh = fitted(m, W, H)
            whole = Image.new('RGB', (W, H))
            pw, ph = int(round(W * fw)), int(round(H * fh))
            whole.paste(pic.resize((pw, ph)), ((W - pw) // 2, (H - ph) // 2))
            pic = Image.fromarray(shown(np.array(whole), it['closer'], s, m)) if it.get('closer') else whole
        if not box:
            img = pic
            continue
        c = box.get('crop') or {}
        x0, y0, x1, y1 = seen_at(box, m, W, H)
        cut = pic.crop((int(pic.width * c.get('left', 0)), int(pic.height * c.get('top', 0)),
                        int(pic.width * (1 - c.get('right', 0))), int(pic.height * (1 - c.get('bottom', 0)))))
        at = [int(round(v)) for v in (x0 * W, y0 * H, x1 * W, y1 * H)]
        img.paste(cut.resize((max(1, at[2] - at[0]), max(1, at[3] - at[1]))), (at[0], at[1]))
    return img


# ---------------------------------------------------------------- the saved video

def cells(timeline):
    """[(clips seen above the first recording: [(track, number)], first frame, last frame + 1, clip of V1)]: the whole timeline cut
    wherever what is seen changes."""
    tr = timeline['tracks']
    edges = {0, int(timeline['frames'])}
    for name in ('V1', 'O1', 'O2'):
        for it in tr.get(name) or []:
            if name == 'V1' or it.get('enabled') is not False:
                edges |= {it['rec_f'], it['rec_f'] + it['len_f']}
    edges, out = sorted(edges), []
    rows = {name: [(it['rec_f'], it['rec_f'] + it['len_f'], k) for k, it in enumerate(tr.get(name) or []) if it.get('enabled') is not False]
            for name in ('V1', 'O1', 'O2')}
    at = {name: 0 for name in rows}
    for a, b in zip(edges, edges[1:]):
        got = {}
        for name, rr in rows.items():
            while at[name] < len(rr) and rr[at[name]][1] <= a:
                at[name] += 1
            if at[name] < len(rr) and rr[at[name]][0] <= a:
                got[name] = rr[at[name]][2]
        if 'V1' in got:
            out.append(([(n, got[n]) for n in ('O1', 'O2') if n in got], a, b, got['V1']))
    return out


def _piece(it, a, b, fps):
    """A clip between two timeline frames."""
    s = float(it['src_in']) + float(Fraction(a - it['rec_f']) / fps)
    return dict(it, rec_f=a, len_f=b - a, src_in=s, src_out=s + float(Fraction(b - a) / fps))


def runs(timeline, most_s, most_pieces):
    """The cells that one ffmpeg run draws together: [(layers: [[piece, ...], ...] from below, box of each layer or None)]. One layer
    without a box and only the first recording: [(None, pieces)]."""
    fps, tr, out = rate(timeline['fps']), timeline['tracks'], []

    def source(p):
        m = timeline['media'][p['media']]
        return (p.get('picture') or {}).get('path') or m['path']
    for see, a, b, k in cells(timeline):
        first = dict(_piece(tr['V1'][k], a, b, fps), of=k)
        if not see:
            layers, boxes = [first], None
        else:
            layers = [_piece(tr[n][j], a, b, fps) for n, j in see]
            boxes = [tr[n][j].get('box') for n, j in see]
            if len(layers) == 1 and boxes[0]:           # (a corner over the camera: not made today)
                layers, boxes = [first, *layers], [None, *boxes]
        last = out[-1] if out else None
        if last and last[1] == boxes and len(last[0][0]) < most_pieces and all(
                source(x[-1]) == source(y) and y['src_in'] >= x[-1]['src_out'] - 1e-6 and y['src_out'] - x[0]['src_in'] <= most_s
                for x, y in zip(last[0], layers)):
            for x, y in zip(last[0], layers):
                x.append(y)
        else:
            out.append(([[y] for y in layers], boxes))
    return out


def draw(timeline, layers, boxes, W, H, enc_args, out_path):
    """One run of two recordings in one picture -> an H.264 file with exactly the frames of its pieces."""
    from .bgblur import source_of
    from .render import frames_expr
    fps = rate(timeline['fps'])
    n = sum(p['len_f'] for p in layers[0])
    cmd, graph, over = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y'], [], '[base]'
    r = f'{fps.numerator}/{fps.denominator}'
    graph.append(f'color=black:s={W}x{H}:r={r}:d={float(Fraction(n + 2) / fps):.4f},format=yuv420p[base]')
    for k, (pieces, box) in enumerate(zip(layers, boxes)):
        m, t0, t1 = timeline['media'][pieces[0]['media']], pieces[0]['src_in'], pieces[-1]['src_out']
        pic = pieces[0].get('picture')
        if pic:
            src, shift = pic['path'], -float(pic['from'])
        else:
            src, at = source_of(m, t0, t1)
            shift = at - t0
        sel = []
        for p in pieces:
            x = int(round(Fraction(p['src_in'] - t0).limit_denominator(100000) * fps))
            sel.append((x, x + p['len_f'] - 1))
        seek = max(0.0, t0 + shift - 0.25 / float(fps))
        cmd += ['-ss', f'{seek:.6f}', '-t', f'{t1 + shift - seek + 0.5:.6f}', '-i', str(src)]
        vf = [f'fps={r}', f"select='{frames_expr(sel)}'", 'setpts=N/FRAME_RATE/TB']
        if box:
            c = box.get('crop') or {}
            x0, y0, x1, y1 = seen_at(box, m, W, H)
            at = [int(round(v / 2)) * 2 for v in (x0 * W, y0 * H, x1 * W, y1 * H)]
            vf += [f"crop=iw*{1 - c.get('left', 0) - c.get('right', 0):.5f}:ih*{1 - c.get('top', 0) - c.get('bottom', 0):.5f}:"
                   f"iw*{c.get('left', 0):.5f}:ih*{c.get('top', 0):.5f}", f'scale={at[2] - at[0]}:{at[3] - at[1]}', 'setsar=1']
            x, y = at[0], at[1]
        else:
            vf += [f'scale={W}:{H}:force_original_aspect_ratio=decrease', f'pad={W}:{H}:(ow-iw)/2:(oh-ih)/2', 'setsar=1']
            x = y = 0
        graph += [f"[{k}:v:0]{','.join(vf)},format=yuv420p[p{k}]", f'{over}[p{k}]overlay={x}:{y}:eof_action=repeat[o{k}]']
        over = f'[o{k}]'
    cmd += ['-filter_complex', ';'.join(graph), '-map', over, '-an', '-frames:v', str(n), '-r', r, *enc_args, '-video_track_timescale', '90000',
            str(out_path)]
    got = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if got.returncode != 0:
        die('video render failed (two recordings in one picture):\n' + '\n'.join(got.stderr.strip().splitlines()[-12:]))
    return n


def parts(pdir, timeline, W, H, enc_args, work, zoomed, scale, tell=None):
    """The saved video's picture, for render: the files to join, in order. zoomed: the jump zoom of each clip of V1."""
    from .bgblur import source_of
    from .render import CHUNK_PIECES, CHUNK_S, chunk_zooms, chunks, video_chunk
    fps, out, done = rate(timeline['fps']), [], 0
    polished = timeline.get('zooms') is not None

    def name():
        return work / f'v{len(out):04d}.mp4'
    for layers, boxes in runs(timeline, CHUNK_S, CHUNK_PIECES):
        if boxes is None:                               # only the first recording: as in every other video
            for ch in chunks(layers[0], timeline):
                m = timeline['media'][ch[0]['media']]
                src, at = source_of(m, ch[0]['src_in'], ch[-1]['src_out'])
                f = name()
                video_chunk(src, ch, [zoomed[p['of']] for p in ch], fps, W, H, scale, enc_args, f,
                            zoom_spans=chunk_zooms(ch, timeline['zooms']) if polished else None, shift=at - ch[0]['src_in'])
                out.append(f)
        else:
            f = name()
            draw(timeline, layers, boxes, W, H, enc_args, f)
            out.append(f)
        done += sum(p['len_f'] for p in layers[0])
        if tell:
            tell(done)
    return out
