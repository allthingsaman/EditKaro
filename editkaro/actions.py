"""2.1.0 (task 005): an action without words stays.

When you stop talking and something happens on screen (you walk out of the frame, hold something up, react), `takes`
lists it as an ACTION with a small picture, and `cut` keeps it: a long silence is trimmed, an action is not.

How it is found (cheap, no model): only the long pauses (and the stretch after the last word) are looked at, 2
pictures a second, tiny and grey, straight from the video with ffmpeg. The first picture of a pause is the reference;
the share of the picture that changed a lot since then is the score. A still pause scores near 0, a hand coming up a
few percent, someone leaving the frame a lot.

Kept by default: an action that ends the video, or one after the goodbye. The others (a nod, a wave in the middle of
the talk) are listed for the take decider to answer; `cut.json` `"keep_pauses"` keeps one. `"trim_actions": ["A1"]` in
cut.json trims one the code keeps. settings.json `"keep_action": false` turns all of this off.
"""
import subprocess

import numpy as np

from . import card as hw
from .common import fmt_ts, part_zero

MIN_GAP = 2.0          # a pause this long (seconds) is looked at (a shorter one is a breath or a nod)
EDGE = 0.25            # the first and last moments of a pause are the mouth closing and opening: not looked at
FPS = 2.0              # pictures a second
GRAB_W = 224           # the picture's width (the strip of 3 for Claude is 3 of these side by side)
PIXEL = 30             # a grey level (0-255) a pixel must move by to count as changed
CHANGED = 0.35         # the share of the picture that must have changed (a third) for an action: he moves his head and body while he thinks, which stays under it
BURST_GAP = 1.5        # seconds of stillness that end one action
MOVING = 0.08          # the share of the picture that changes between two pictures while something moves
LONGEST = 60.0         # a pause is looked at up to this many seconds
BEFORE, AFTER = 0.3, 0.5   # kept around the action (seconds)
GOODBYES = ('bye', 'see you', 'next video', 'milte hain', 'agle video', 'alvida', 'subscribe')


def source_at(sources, t):
    """The part (a file or a stretch of one) that recording second t is in."""
    k = 0
    for i, s in enumerate(sources):
        if t >= float(s.get('offset', 0.0)) - 1e-6:
            k = i
    return k


def grab(path, a, b):
    """(file second, BGR frame) from a to b seconds of a file, FPS a second, GRAB_W wide (decoded on the NVIDIA card
    where it can be). One ffmpeg call for the stretch."""
    from .common import probe
    try:
        info = probe(str(path))
        W, H = int(info['width']), int(info['height'])
    except (SystemExit, Exception):
        return
    w = GRAB_W // 2 * 2
    h = max(2, int(round(H * w / W / 2)) * 2)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', *hw.ffmpeg_args('recording', path)['read'], '-ss', f'{a:.3f}',
                          '-t', f'{b - a:.3f}', '-i', str(path),
                          '-an', '-vf', f'fps={FPS},scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield a + n / FPS, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            n += 1
    finally:
        p.stdout.close()
        p.wait()


def grey(img):
    return (img[:, :, 0].astype(np.float32) * 0.114 + img[:, :, 1] * 0.587 + img[:, :, 2] * 0.299)


def share(g, base):
    """The share of the picture that changed a lot between two grey pictures."""
    return float((np.abs(g - base) > PIXEL).mean())


def stretches(words, lines, total):
    """The pauses to look at: [{'a', 'b', 'where': 'between'|'end', 'part'}] in recording seconds."""
    out = []
    for i in range(len(words) - 1):
        a, b = words[i]['e'], words[i + 1]['s']
        if b - a >= MIN_GAP and words[i].get('part', 0) == words[i + 1].get('part', 0):
            out.append({'a': a, 'b': b, 'where': 'between', 'part': words[i].get('part', 0)})
    if words and total - words[-1]['e'] >= MIN_GAP:
        out.append({'a': words[-1]['e'], 'b': total, 'where': 'end', 'part': words[-1].get('part', 0)})
    return out


def goodbye_end(lines):
    """When the first goodbye line ends (None: no goodbye said)."""
    bye = next((ln for ln in lines if any(g in ln['text'].lower() for g in GOODBYES)), None)
    return bye['e'] if bye else None


def look(st, sources, grabber):
    """Look at one pause. -> [] (nothing happens) or a list of {'range': [start, end] (recording seconds), 'score',
    'pictures'}, one for each stretch where the picture moves (two moves more than BURST_GAP apart are two)."""
    src = sources[min(st['part'], len(sources) - 1)] if sources else None
    if not src:
        return []
    zero = part_zero(src)
    a, b = st['a'] + EDGE, min(st['b'] - EDGE, st['a'] + EDGE + LONGEST)
    if b - a < 1.0:
        return []
    frames = list(grabber(src['path'], a - zero, b - zero))
    if len(frames) < 3:
        return []
    g = [grey(img) for _, img in frames]
    moving = [k for k in range(1, len(g)) if share(g[k], g[k - 1]) >= MOVING]
    bursts = []
    for k in moving:
        if bursts and k - bursts[-1][1] <= BURST_GAP * FPS:
            bursts[-1][1] = k
        else:
            bursts.append([k, k])
    out = []
    for k0, k1 in bursts:
        base = g[k0 - 1]
        shares = [share(g[k], base) for k in range(k0, min(len(g), k1 + 2))]
        if max(shares) < CHANGED:
            continue
        peak = k0 + shares.index(max(shares))
        lo = max(st['a'] + 0.05, frames[k0 - 1][0] + zero - BEFORE)
        hi = min(st['b'], frames[k1][0] + zero + AFTER)
        out.append({'range': [round(lo, 2), round(hi, 2)], 'score': round(max(shares), 3),
                    'pictures': [frames[k0 - 1][1], frames[peak][1], frames[min(len(g) - 1, k1)][1]]})
    return out


def picture(path, imgs):
    """A strip of the pictures side by side (the reference, the peak, the last changed one) -> a small jpg."""
    import cv2
    path.parent.mkdir(parents=True, exist_ok=True)
    h = min(i.shape[0] for i in imgs)
    cv2.imwrite(str(path), cv2.hconcat([i[:h] for i in imgs]), [cv2.IMWRITE_JPEG_QUALITY, 80])


def find(pdir, project, words, lines, cfg, grabber=None):
    """Every action found: [{'id', 'range', 'score', 'where': 'end'|'after the goodbye'|'between', 'keep': bool,
    'picture': 'takes-actions/A1.jpg', 'before', 'after'}]. [] when settings "keep_action" is false."""
    if not cfg.get('keep_action', True) or not words:
        return []
    grabber = grabber or grab
    sources = project.get('sources') or []
    total = project.get('duration') or words[-1]['e']
    bye = goodbye_end(lines)
    found = []
    for st in stretches(words, lines, total):
        for n, got in enumerate(look(st, sources, grabber)):
            late = bye is not None and st['a'] >= bye - 1e-6
            where = 'end' if st['where'] == 'end' else ('after the goodbye' if late else 'between')
            nxt = next((w['w'] for w in words if w['s'] >= st['b'] - 1e-6), '') if st['where'] != 'end' else ''
            prev = next((w['w'] for w in reversed(words) if w['e'] <= st['a'] + 1e-6), '')
            # only the first move of a pause stays by itself: what comes later in a long silence is often the camera
            found.append({'id': f'A{len(found) + 1}', 'range': got['range'], 'score': got['score'], 'where': where,
                          'keep': where != 'between' and n == 0, 'before': prev, 'after': nxt,
                          'stretch': [round(st['a'], 2), round(st['b'], 2)], '_pictures': got['pictures']})
    for f in found:
        f['picture'] = f"takes-actions/{f['id']}.jpg"
        picture(pdir / f['picture'], f.pop('_pictures'))
    return found


def text(f):
    """One ACTION in takes.txt: one line (the picture's path at its end)."""
    a, b = f['range']
    why = {'end': 'ends the video, kept by default', 'after the goodbye': 'after the goodbye, kept by default',
           'between': 'in the middle of the talk, kept only if you say so (keep_pauses)'}[f['where']]
    if f['where'] != 'between' and not f['keep']:
        why = 'later in the same silence (often the camera), kept only if you say so (keep_pauses)'
    return (f"[{f['id']}] ACTION {fmt_ts(a)}-{fmt_ts(b)}: nothing said, the picture changes ({f['score']:.0%} of it) after "
            f"\"{f['before']}\"; {why}  -> {f['picture']}")


def kept(takes, cut, cfg):
    """The ranges `cut` keeps by default: [(start, end)] from takes.json, less the ones cut.json trims
    ("trim_actions": ["A1"], or true for all) and when settings "keep_action" is false."""
    if not cfg.get('keep_action', True):
        return []
    trim = (cut or {}).get('trim_actions')
    if trim is True:
        return []
    trim = set(trim or [])
    return [tuple(f['range']) for f in (takes or {}).get('actions') or [] if f.get('keep') and f['id'] not in trim]
