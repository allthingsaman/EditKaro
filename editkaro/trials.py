"""EK-038: the video jobs on a card that isn't NVIDIA's have to earn it, once a computer. A small chip inside a processor can be
slower than the processor itself, and every make's encoder has quality numbers of its own. So with an AMD or Intel card:

    writes_as(purpose, lines, src)   its encoder at the quality step that still looks as good as the processor's (x264),
                                     in a file at most 1.5 times as big, clearly faster; else None: the processor
    reading(src)                     which way of reading this kind of file gives the same pictures faster there

Tried on a few seconds of a real recording (the one at hand, else the newest project's, else the sample's). What came out is
kept in card.json (made again with another card, driver or ffmpeg); `python run.py gpu` shows it, `gpu --try` does it now. An
NVIDIA card is never tried here: it does what it always did (card.py).
"""
import json
import re
import subprocess
import threading
import time
from pathlib import Path

from . import chips
from .common import OUTPUT, ROOT, load_json, save_json

LIKE = 0.002                # the picture may be this much less like the original (SSIM) than the processor's
BIGGER = 1.5                # ... and the file this many times as big
FASTER = 1.3                # ... when it is at least this many times as fast
PICTURES = 120              # pictures of a writing trial
READ_S = 3.0                # seconds of a reading trial, each way twice (the better time counts)
# what the processor does for each purpose: what the card is compared with (render.X264, final, bgblur.encoder, card.x264_or_card)
PROCESSOR = {'save': ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18'], 'upload': ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18'],
             'blur': ['-c:v', 'libx264', '-preset', 'fast', '-crf', '16'], 'small': ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18']}
WHAT = {'save': 'writing a video', 'upload': 'writing the upload video', 'blur': 'writing the blurred copy', 'small': 'writing small videos',
        'read': 'reading'}
_BOOK, _KIND = {}, {}
_one = threading.RLock()    # one trial at a time: the second one that asks waits for the first one's answer


# ---------------------------------------------------------------- what came out, kept

def _ffmpeg_version():
    if 'ffmpeg' not in _BOOK:
        try:
            out = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
            _BOOK['ffmpeg'] = (out.split() + ['?'] * 3)[2]
        except OSError:
            _BOOK['ffmpeg'] = '?'
    return _BOOK['ffmpeg']


def _sign():
    chip = chips.chosen() or {}
    return [chip.get('name', '?'), chip.get('driver', '?'), _ffmpeg_version()]


def verdict(key):
    """What came out of this trial on this computer, or None (never tried; or with another card, driver or ffmpeg)."""
    from . import card
    v = (load_json(card.card_file(), {}) or {}).get(f'{chips.make()}|{key}')
    return v if v and v.get('sign') == _sign() else None


def keep(key, v):
    from . import card
    book = load_json(card.card_file(), {}) or {}
    book[f'{chips.make()}|{key}'] = {**v, 'sign': _sign(), 'when': time.strftime('%Y-%m-%d')}
    card.card_file().parent.mkdir(parents=True, exist_ok=True)
    save_json(card.card_file(), book)
    return book[f'{chips.make()}|{key}']


def may_try():
    """Is this a moment to try something on the card (nobody else uses it, no tests)?"""
    from . import card
    return card.allowed('video_gpu') and card.free(card.settled())


# ---------------------------------------------------------------- a real recording

def facts(src):
    """{'kind': "hevc yuv420p 3840x2160", 'lines', 'seconds'} of a video, or None."""
    if str(src) not in _KIND:
        try:
            r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name,pix_fmt,width,height,duration:'
                                'format=duration', '-of', 'json', str(src)], capture_output=True, text=True, encoding='utf-8', errors='replace')
            got = json.loads(r.stdout or '{}')
            s = got['streams'][0]
            _KIND[str(src)] = {'kind': f"{s['codec_name']} {s['pix_fmt']} {s['width']}x{s['height']}", 'lines': int(s['height']),
                               'seconds': float(s.get('duration') or (got.get('format') or {}).get('duration') or 0)}
        except (OSError, ValueError, KeyError, IndexError):
            _KIND[str(src)] = None
    return _KIND[str(src)]


def recording():
    """A real recording for a trial: the newest project's (its file is still there), else the sample's. None: neither."""
    for p in sorted(Path(OUTPUT).glob('*/project.json'), key=lambda p: -p.stat().st_mtime):
        for s in (load_json(p, {}) or {}).get('sources') or []:
            if int(s.get('height') or 0) >= 1080 and s.get('path') and Path(s['path']).exists():
                return s['path']
    sample = ROOT / 'sample' / 'raw.mp4'
    return str(sample) if sample.exists() else None


def _run(cmd):
    """(did it work without a word of complaint, seconds, what it wrote to the pipe). A card's way that quietly goes on on the
    processor says so: that is no success."""
    t = time.perf_counter()
    r = subprocess.run([str(c) for c in cmd], capture_output=True)
    return r.returncode == 0 and not r.stderr.strip(), time.perf_counter() - t, r.stdout


# ---------------------------------------------------------------- writing

def _likeness(made, ins, shape):
    r = subprocess.run([str(c) for c in ['ffmpeg', '-hide_banner', '-i', made, *ins, '-filter_complex',
                        f'[0:v]setpts=N/30/TB[a];[1:v]{shape},setpts=N/30/TB[b];[a][b]ssim', '-frames:v', str(PICTURES), '-f', 'null', '-']],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    m = re.search(r'SSIM.*All:([0-9.]+)', r.stderr)
    return float(m[1]) if r.returncode == 0 and m else 0.0


def try_writing(purpose, lines, src, folder):
    """The card's encoder against the processor's on a few seconds of src -> {'on', 'why', 'q', 'ms', 'like', 'size'}."""
    from . import card
    maker = chips.make()
    f = facts(src)
    if not f:
        return {'on': False, 'why': 'no recording to try it with'}
    ins = ['-ss', f"{max(0.0, f['seconds'] / 2 - 2):.3f}", '-i', src]
    shape = f'scale=-2:{lines}:flags=bicubic,format=yuv420p'

    def write(args, name):
        out = Path(folder) / f'{name}.mp4'
        ok, s, _ = _run(['ffmpeg', '-v', 'error', '-y', *ins, '-vf', shape, '-frames:v', PICTURES, '-an', *args, out])
        return (s, out.stat().st_size, _likeness(out, ins, shape)) if ok and out.exists() else None
    usual = list(PROCESSOR[purpose])
    if purpose in ('save', 'upload') and lines > 1200:
        usual[3] = 'fast'                                       # (4K on the processor: render's faster preset)
    want = write([*usual, '-pix_fmt', 'yuv420p'], 'processor')
    if not want or not want[2]:
        return {'on': False, 'why': 'the trial recording could not be read'}
    v, best, a, b = {'on': False, 'why': 'the card refused it'}, None, 0, len(chips.STEPS) - 1
    while a <= b:                                               # halving: the last step that still looks as good, in 3 tries
        k = (a + b) // 2
        got = write(chips.asks(maker, purpose, chips.STEPS[k]), 'card')
        if not got:
            return v
        v = {'on': False, 'q': chips.STEPS[k], 'ms': [round(want[0] * 1000), round(got[0] * 1000)], 'like': [want[2], got[2]],
             'size': round(got[1] / max(1, want[1]), 2)}
        if want[2] - got[2] <= LIKE:
            best, a = v, k + 1
        else:
            b = k - 1
    if best is None:
        return {**v, 'why': f"its picture is not as good ({v['like'][1]:.3f}, the processor {v['like'][0]:.3f})"}
    s, usual_s = best['ms'][1] / 1000, best['ms'][0] / 1000
    why = (f"its file is {best['size']:.1f} times as big for the same picture" if best['size'] > BIGGER else
           f'not faster there: {s:.1f} s, the processor {usual_s:.1f}' if s * FASTER > usual_s else '')
    return {**best, 'on': not why, 'why': why or f'{s:.1f} s, the processor {usual_s:.1f}; as good a picture'}


def size_of(lines):
    return 2160 if (lines or 0) > 1200 else 1080


def writes_as(purpose, lines, src=None, again=False, anyway=False, finer=0):
    """The card's encoder with its arguments for this purpose, or None: the processor. Tried the first time on this computer, while
    nobody else uses the card. anyway (settings "encoder": "card"): also where it isn't faster, as long as it works.
    finer: so many quality steps away from the usual one (a job that asks the processor for a better picture than crf 18: -1, -2)."""
    with _one:
        return _writes_as(purpose, lines, src, again, anyway, finer)


def _writes_as(purpose, lines, src, again, anyway, finer):
    import tempfile
    size = size_of(lines)
    key = f'{purpose}|{size}'
    v = None if again else verdict(key)
    if v is None:
        if not may_try():
            return None
        src = src if src and facts(src) else recording()
        if not src:
            return None
        print(f'   trying the {chips.NAMES[chips.make()]} card: {WHAT[purpose]}, {size} lines (once) ...', flush=True)
        with tempfile.TemporaryDirectory() as d:
            try:
                v = keep(key, try_writing(purpose, size, src, d))
            except (OSError, ValueError) as e:
                v = keep(key, {'on': False, 'why': f'the trial stopped ({type(e).__name__})'})
        print(f"   -> {'the graphics card' if v['on'] else 'the processor'} ({v['why']})", flush=True)
    return chips.asks(chips.make(), purpose, v['q'] + finer) if v.get('q') and (v['on'] or anyway) else None


def stopped(purpose, lines):
    """The card's encoder stopped in a real job: from now on the processor does it (until the driver or ffmpeg changes)."""
    keep(f'{purpose}|{size_of(lines)}', {'on': False, 'why': 'it stopped in the middle of a real job'})


# ---------------------------------------------------------------- reading

def _same(a, b, size):
    """Are these the same pictures (a hair apart: the card hands them over in another order of colours)?"""
    import numpy as np
    if not a or len(a) != len(b) or len(a) % size:
        return False
    d = np.abs(np.frombuffer(a, np.uint8).astype(np.int16) - np.frombuffer(b, np.uint8))
    return float(d.mean()) < 1.0 and float((d > 8).mean()) < 0.002


def try_reading(src):
    """The ways of reading a file of this kind on the card, against the processor: the same pictures, really on the card, faster? ->
    {'on', 'why', 'plain': True / False, 'stay': the colours its pictures come back in, or None, 'ms'}"""
    f, card_read = facts(src), chips.read_args()
    no = {'on': False, 'plain': False, 'stay': None}
    if not f or not card_read:
        return {**no, 'why': 'no recording to try it with' if not f else 'this card has no number to ask it by'}
    w, h = 640, 360
    cut = ['-ss', f"{max(0.0, f['seconds'] / 2 - 1):.3f}", '-t', f'{READ_S:.3f}', '-i', src, '-an']
    end = ['-pix_fmt', 'yuv420p', '-f', 'rawvideo', '-']
    plain, waits = f'fps=10,scale={w}:{h}', [*card_read, '-hwaccel_output_format', chips.stay()]
    ways = {'processor': ([], plain), 'nv12': (waits, f'fps=10,hwdownload,format=nv12,scale={w}:{h}'),
            'p010le': (waits, f'fps=10,hwdownload,format=p010le,scale={w}:{h}'), 'plain': (card_read, plain)}
    want, took = b'', {}
    for turn in range(2):                                       # (one after the other, twice: another program may be busy)
        for name, (read, vf) in ways.items():
            if turn and name not in took or name == 'p010le' and 'nv12' in took:
                continue
            ok, s, got = _run(['ffmpeg', '-v', 'error', *read, *cut, '-vf', vf, *end])
            want = got if name == 'processor' and ok and not want else want
            if ok and want and _same(want, got, w * h * 3 // 2):
                took[name] = min(s, took.get(name, s))
            elif name == 'processor':
                return {**no, 'why': 'the trial recording could not be read'}
            else:
                took.pop(name, None)
    slow = took.pop('processor')
    if not took:
        return {**no, 'why': 'the card can\'t read this kind, or its pictures came out different'}
    fast = [n for n, s in took.items() if s * FASTER <= slow]
    best = min(took.values())
    return {'on': bool(fast), 'plain': 'plain' in fast, 'stay': next((n for n in fast if n != 'plain'), None),
            'ms': [round(slow * 1000), round(best * 1000)],
            'why': ('' if fast else 'not faster there: ') + f'{best:.1f} s, the processor {slow:.1f}'}


def reading(src, again=False):
    """{'plain', 'stay'} for this kind of file (its codec, colours and size), tried once a computer; None: the processor."""
    with _one:
        return _reading(src, again)


def _reading(src, again):
    f = facts(src)
    if not f or not chips.read_args():
        return None
    v = None if again else verdict(f"read|{f['kind']}")
    if v is None:
        if not may_try():
            return None
        print(f"   trying the {chips.NAMES[chips.make()]} card: reading {f['kind']} (once) ...", flush=True)
        try:
            v = keep(f"read|{f['kind']}", try_reading(src))
        except (OSError, ValueError) as e:
            v = keep(f"read|{f['kind']}", {'on': False, 'plain': False, 'stay': None, 'why': f'the trial stopped ({type(e).__name__})'})
        print(f"   -> {'the graphics card' if v['on'] else 'the processor'} ({v['why']})", flush=True)
    return v if v['on'] else None


def try_all():
    """Every video trial now (`gpu --try`), on the newest real recording."""
    src = recording()
    if not src:
        print('   (no recording here to try the video jobs with)')
        return
    reading(src, again=True)
    lines = size_of((facts(src) or {}).get('lines'))
    for purpose in PROCESSOR:
        writes_as(purpose, lines, src, again=True)


# ---------------------------------------------------------------- the list

def known(purpose=None):
    """(on, why) of what was tried so far, for the list: a purpose of writing, or reading (None)."""
    book, key = load_json(_card_file(), {}) or {}, f"{chips.make()}|{purpose or 'read'}|"
    got = [(k[len(key):], v) for k, v in book.items() if k.startswith(key) and v.get('sign') == _sign()]
    if not got:
        from . import card
        return False, card.NOT_TRIED
    unit = '' if purpose is None else ' lines'
    return any(v['on'] for _, v in got), '; '.join(f"{k}{unit}: {v['why']}" for k, v in got)


def _card_file():
    from . import card
    return card.card_file()
