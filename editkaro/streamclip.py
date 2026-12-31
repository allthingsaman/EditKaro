"""1 January 2027: another moment of the game, shown while he talks: one entry in plan.json.

    {"id": "P1", "anchor": {"line": "L7", "say": "kya ho raha hai"}, "stream": ["0:42:35.6", "0:42:38.3"], "what": "how he got there: the cart hits a rock"}

He asks "what happened?", and the hit lies seconds earlier in the stream, in a stretch that is not in the video. Until now somebody cut those seconds
out by hand with ffmpeg and laid his webcam over them by hand. Now the entry names the words and the stream's own seconds, and `broll --place` makes the clip:

  - the game of those seconds, from his own recording only (never from the internet, never another video);
  - his webcam over it from the seconds the clip lies over, piece by piece where a cut falls into it: his lips fit his voice;
  - without a sound of its own: what is heard is the video.

"stream" are the seconds of the whole stream (as in its list of scenes, also of a stretch that is not in the project; a gaming video that is no stream:
its own seconds). The clip begins with the piece of the video its words begin with, so the later picture never flashes up before it ("lag" moves it).
Nothing happens without the entry; a file of his with the same name (mine/P1.mp4) wins. The clip is made again when the cut or the entry changed.
"""
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import numpy as np

from .common import ffmpeg, load_json, own_time, rate

LEAST_S, MOST_S = 0.8, 20.0    # shorter is a flash; longer is a scene of its own (take it in the stream's list)
BEGIN_S = 1.0                  # the clip begins with its piece of the video, when its words come this soon after the piece begins
FOLDER = 'moments'             # broll/moments/


def span(it):
    """(from, to) in the stream's seconds of an entry, or None when it has none that can be read."""
    from .stream import seconds_of
    s = it.get('stream')
    if not isinstance(s, (list, tuple)) or len(s) != 2:
        return None
    a, b = seconds_of(s[0]), seconds_of(s[1])
    return (a, b) if a is not None and b is not None and 0 <= a < b else None


def sources(pdir):
    """The parts of the whole recording the seconds count in: the stream's, else (the stream's project is gone) this video's file as it lies there."""
    project = load_json(Path(pdir) / 'project.json') or {}
    of = (project.get('stream') or {}).get('from')
    if not of:
        return project.get('sources') or []
    whole = (load_json(Path(pdir).with_name(of) / 'project.json') or {}).get('sources')
    if whole:
        return whole
    own = project.get('sources') or []
    if len({s['path'] for s in own}) != 1:                  # (several files: where each began in the stream is not known any more)
        return []
    return [{**own[0], 'in': 0.0, 'offset': 0.0, 'duration': float(own[0].get('file_duration') or own[0]['duration'])}]


def fill(pdir, it):
    """An entry in short made whole (type, subject, length). -> what is wrong with it: [words]."""
    it.setdefault('type', 'broll')
    it.setdefault('layout', 'full')
    it.setdefault('priority', 1)
    it.setdefault('sure', True)
    it.setdefault('kind', 'owner_file')
    it.setdefault('subject', {'type': 'thing', 'title': 'your own recording'})
    out = []
    if it['type'] not in ('broll', 'insert', 'face_cover'):
        out.append(f'"stream" is for a clip ("type": "broll"), not {it["type"]}')
    if not str(it.get('what') or '').strip():
        out.append('"what" is missing (what the seconds show, in a few words)')
    s = span(it)
    if not s:
        return [*out, f'"stream" is [from, to] in the stream\'s own time, "1:42:35.6" or seconds, not {json.dumps(it.get("stream"))}']
    a, b = s
    if not LEAST_S <= b - a <= MOST_S:
        return [*out, f'"stream" is {b - a:.1f} s: {LEAST_S:g} to {MOST_S:.0f} s (longer is a scene of its own: the stream\'s list)']
    parts = sources(pdir)
    if not parts:
        return [*out, '"stream": the stream\'s own project is gone, and which of its files these seconds are in is not known any more']
    src = own_time(parts, a)[0]
    if a >= float(src.get('offset', 0.0)) + float(src['duration']) or b > float(src.get('offset', 0.0)) + float(src['duration']) + 0.05:
        return [*out, f'"stream" {a:.1f} to {b:.1f} runs past the end of the recording' + (' part it begins in' if len(parts) > 1 else '')]
    if not Path(src['path']).is_file():
        out.append(f'"stream": the recording is not there any more: {src["path"]}')
    if it.get('dur') is None:
        it['dur'] = round(b - a, 2)
    if float(it['dur']) > b - a + 0.05:
        out.append(f'"dur" {it["dur"]} is longer than the {b - a:.1f} s of "stream"')
    it.setdefault('dur_range', [round(min(float(it['dur']), max(LEAST_S, b - a - 0.5)), 2), round(b - a, 2)])
    return out


def begin(timeline, t):
    """Where a clip for a word at clean second t begins: with the piece of the video that begins just before it."""
    fps = rate(timeline['fps'])
    for x in timeline['tracks']['V1']:
        s = float(Fraction(x['rec_f']) / fps)
        if s - 1e-6 <= t < s + float(Fraction(x['len_f']) / fps):
            return s if t - s <= BEGIN_S else t
    return t


def candidate(pdir, it):
    """The clip as `broll --place` weighs it: as long as its seconds. Its file is made when its place is known (`make`)."""
    a, b = span(it)
    return {'c': 'yours', 'asset': f'yours:{Path(pdir).name}/{it["id"]} (your recording)', 'title': 'another moment of your own recording', 'official': True, 'yours': True,
            'licence': 'your own recording', 'z': 99.0, 'score': 1.0, 'moment': [a, b], 'in': 0.0, 'out': round(b - a, 3), 'shot': [0.0, round(b - a, 3)]}


def camera(timeline, rec_f, len_f):
    """[(file, its second, frames)]: his own pictures under the clip, a part per kept piece."""
    fps, out = rate(timeline['fps']), []
    for x in timeline['tracks']['V1']:
        a, b = max(rec_f, x['rec_f']), min(rec_f + len_f, x['rec_f'] + x['len_f'])
        if b > a:
            out.append((timeline['media'][x['media']]['path'], round(float(x['src_in']) + float(Fraction(a - x['rec_f']) / fps), 6), b - a))
    return out


def shape(cam, W, H):
    """(x, y, mask 0-255) of his webcam as it lies on the game: its box on even pixels (the pictures' colours come two by two), its round or square form."""
    from .gameviews import _disc, still_box
    x, y, w, h = (int(v) for v in still_box(cam, W, H))
    if cam.get('shape') == 'circle':
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
        d = np.hypot(xx + x - cam['x'] - cam['w'] / 2, yy + y - cam['y'] - cam['h'] / 2) - min(cam['w'], cam['h']) / 2
        m = np.clip(0.5 - d / 2.0, 0, 1)                    # (its ring's glow stays the game's own: the other second has the same ring there)
    else:
        m = _disc(cam, w, h)
    x0, y0 = x // 2 * 2, y // 2 * 2
    out = np.zeros(((y + h - y0 + 1) // 2 * 2, (x + w - x0 + 1) // 2 * 2), np.float32)
    out[y - y0:y - y0 + h, x - x0:x - x0 + w] = m
    out = out[:H - y0, :W - x0]
    return x0, y0, (out * 255).round().astype(np.uint8)


def make(pdir, timeline, iid, moment, rec_f, len_f):
    """The clip for these frames of the video: broll/moments/<id>-<what it is made of>.mp4, kept while nothing changed. -> its path."""
    from .common import imwrite
    fps, W, H, cam = rate(timeline['fps']), int(timeline['width']), int(timeline['height']), (timeline.get('gaming') or {}).get('webcam')
    src, _ = own_time(sources(pdir), moment[0])
    t = moment[0] - float(src.get('offset', 0.0)) + float(src.get('in') or 0.0)
    under = camera(timeline, rec_f, len_f) if cam else []
    size = [Path(p).stat().st_size if Path(p).is_file() else None for p in [src['path'], *(u[0] for u in under)]]
    key = hashlib.md5(json.dumps([1, src['path'], round(t, 4), len_f, under, size, cam, W, H, str(fps)]).encode()).hexdigest()[:10]
    d = Path(pdir) / 'broll' / FOLDER
    out = d / f'{iid}-{key}.mp4'
    if out.is_file():
        return out
    d.mkdir(parents=True, exist_ok=True)
    half, f = 0.5 / float(fps), f'{fps.numerator}/{fps.denominator}'      # (half a picture early: the picture at t is the first one, as in gameviews._read)
    same = f'setpts=PTS-STARTPTS,fps={f},scale={W}:{H}:flags=lanczos,setsar=1'
    args, L = ['-ss', f'{max(0.0, t - half):.6f}', '-t', f'{len_f / float(fps) + 1:.3f}', '-i', str(src['path'])], [f'[0:v]{same},trim=end_frame={len_f},format=yuv420p[g]']
    if under:
        x, y, m = shape(cam, W, H)
        mask = d / f'{iid}-{key}.png'
        imwrite(mask, m)
        for k, (p, s, n) in enumerate(under, 1):
            args += ['-ss', f'{max(0.0, s - half):.6f}', '-t', f'{n / float(fps) + 1:.3f}', '-i', str(p)]
            L.append(f'[{k}:v]{same},trim=end_frame={n},setpts=PTS-STARTPTS,format=yuv420p,crop={m.shape[1]}:{m.shape[0]}:{x}:{y}[c{k}]')
        args += ['-loop', '1', '-framerate', f, '-i', str(mask)]
        L.append(''.join(f'[c{k}]' for k in range(1, len(under) + 1)) + f'concat=n={len(under)}:v=1:a=0,fps={f}[c]')
        L.append(f'[{len(under) + 1}:v]format=gray[m]')
        L.append('[c][m]alphamerge=shortest=1[h]')
        L.append(f'[g][h]overlay={x}:{y}:eof_action=repeat,format=yuv420p[v]')
    tmp = out.with_name(f'{out.stem}.part.mp4')
    ffmpeg(*args, '-filter_complex', ';'.join(L), '-map', '[v]' if under else '[g]', '-frames:v', str(len_f), '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '14',
           '-g', str(max(1, round(float(fps) / 2))), '-movflags', '+faststart', str(tmp))
    tmp.replace(out)
    if under:
        mask.unlink(missing_ok=True)
    for old in d.glob(f'{iid}-*'):                          # this step's own files of an earlier cut
        if old.stem != out.stem:
            old.unlink(missing_ok=True)
    return out


def note(pdir, plan):
    """What is said of them when the plan is checked."""
    rows = [it for it in plan.get('items') or [] if it.get('stream') is not None and not it.get('dropped') and span(it)]
    return [f"{it['id']}: {span(it)[1] - span(it)[0]:.1f} s of the game from {span(it)[0]:.1f} of the stream, your webcam over it, no sound of its own (made by --place)" for it in rows]
