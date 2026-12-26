"""EK-038: the models on a card that isn't NVIDIA's: each one tries itself once on this computer before it is used there. The small
ones do that already (card.model); this file has the exams of the big ones, which on an NVIDIA card go there without asking:

    pictures      what a picture shows: the full model on the card against the small one the processor uses
    words         words on a picture: the same words, faster
    outline       you apart from the room, on pictures of a real recording
    outline-fine  the better outline model: only the card can run it, so it must be quick enough there

The first trial of a model runs in a program of its own (own_process): a card's driver can end the whole program, not only fail.
What came out is kept in card.json, the maker's name before the model's (`python run.py gpu`, `gpu --try`).
"""
import os
import subprocess
import sys
import time

import numpy as np

from . import card, chips
from .common import ROOT, load_json, save_json

NEAR = 0.01                 # the big models' answers differ by at most this share of the largest one
FINE_SLOWEST = 0.3          # seconds a look the better outline model may take: 6 minutes of 4K 60 fps in an hour
TRIAL_S = 600               # a trial that takes longer than this is stopped


def earned(key, path, again=False):
    """May this model run on the chosen card? NVIDIA: yes, as always. Another make: when its trial here said so; while another
    program uses the card: no, and nothing is tried."""
    if not chips.others():
        return True
    now = card.settled()
    if not card.free(now) or path is None:
        return False
    sign = signed(path, now)
    v = None if again else card.verdict(key, sign)
    return bool((v or own_process(key, sign, again))['on'])


def signed(path, now=None):
    import onnxruntime
    return card._sign(path, onnxruntime, now or card.state())


def keep(key, v):
    book = load_json(card.card_file(), {}) or {}
    book[card.book_key(key)] = v
    card.card_file().parent.mkdir(parents=True, exist_ok=True)
    save_json(card.card_file(), book)
    return v


def in_trial():
    return bool(os.environ.get('EDITKARO_TRIAL'))


def own_process(key, sign, again=False):
    """The trial of a model in a program of its own -> what came out. A trial that ends without an answer is a no. One trial at a time:
    two at once would slow each other down and write over each other's answer."""
    from . import trials
    with trials._one:
        return (None if again else card.verdict(key, sign)) or _own_process(key, sign)       # (another thread may just have done it)


def _own_process(key, sign):
    book = load_json(card.card_file(), {}) or {}
    if book.pop(card.book_key(key), None):                # (what is there afterwards is this trial's)
        save_json(card.card_file(), book)
    why = 'the trial ended without an answer: the card\'s driver stopped it'
    try:
        subprocess.run([sys.executable, '-X', 'utf8', '-m', 'editkaro.modeltrials', key], cwd=ROOT, env={**os.environ, 'EDITKARO_TRIAL': '1'},
                       timeout=TRIAL_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        why = f'the trial did not finish ({type(e).__name__})'
    v = card.verdict(key, sign)
    if v is None:
        v = keep(key, {'on': False, 'why': why, 'sign': sign, 'when': time.strftime('%Y-%m-%d')})
        print(f'   -> the processor ({why})', flush=True)
    return v


# ---------------------------------------------------------------- the exams

def best_of(fn, times=2):
    """(the answer, seconds): once to warm up, then the better of two."""
    fn()
    best, got = None, None
    for _ in range(times):
        t = time.perf_counter()
        got = fn()
        dt = time.perf_counter() - t
        best = dt if best is None else min(best, dt)
    return got, best


def judged(slow, fast, off, near=NEAR):
    """{'on', 'why', 'ms', 'apart'} of a model that needed so many seconds here and there and whose answers are `off` apart."""
    v = {'on': False, 'ms': [round(slow * 1000), round(fast * 1000)], 'apart': round(off, 6)}
    v['why'] = (f'its answers come out different there ({off:.1%})' if off > near else
                f"not faster there: {v['ms'][1]} ms, the processor {v['ms'][0]}" if fast * card.FASTER > slow else '')
    return {**v, 'on': not v['why'], 'why': v['why'] or f"{v['ms'][1]} ms, the processor {v['ms'][0]}"}


def _processor(path, options=None):
    import onnxruntime as ort
    return ort.InferenceSession(str(path), options or ort.SessionOptions(), providers=['CPUExecutionProvider'])


def _pictures(ort, part):
    from . import vision
    path = vision.model_file('siglip-vision-card')
    x = np.random.default_rng(7).random((4, 3, 224, 224), np.float32)

    def ask(s):
        return s.run(['pooler_output'], {'pixel_values': x})[0]
    s = card.try_card(ort, path, 'the picture model', part)
    if s is None:
        return None
    got, fast = best_of(lambda: ask(s))
    small = _processor(vision.model_file('siglip-vision'), vision._options(ort))      # (what the processor would do instead)
    _, slow = best_of(lambda: ask(small))
    plain = vision._options(ort)                                                      # (the full model there: only its answers count)
    plain.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    return judged(slow, fast, card.apart([ask(_processor(path, plain))], [got]))


def _words(ort, part):
    import cv2
    from . import vision
    pics = []
    for lines in (('RAMAYAN', 'Episode 12'), ('The bridge to Lanka',), ('HANUMAN', 'finds the mountain', '1987')):
        pic = np.full((720, 1280, 3), 40, np.uint8)
        for i, text in enumerate(lines):
            cv2.putText(pic, text, (90, 200 + 170 * i), cv2.FONT_HERSHEY_SIMPLEX, 3.0, (240, 240, 240), 8, cv2.LINE_AA)
        pics.append(pic)
    took = {}
    for where in ('card', 'processor'):
        for k in [k for k in vision._LOADED if k.startswith('ocr-')]:
            del vision._LOADED[k]
        if where == 'processor':
            vision._LOADED['ocr-processor'] = True
        took[where] = best_of(lambda: [vision.read_text(p)[1] for p in pics])
        if where == 'card' and vision._LOADED.get('ocr-processor'):
            return None                                                               # (the card stopped in it)
    if not any(took['processor'][0]):
        return {'on': False, 'why': 'the text reader read nothing: it could not be tried'}
    return judged(took['processor'][1], took['card'][1], 0.0 if took['card'][0] == took['processor'][0] else 1.0)


def frames(count=4):
    """A few pictures one after the other of a real recording (rgb, the size the blur works at), or []."""
    from . import bgblur, trials
    src = trials.recording()
    f = trials.facts(src) if src else None
    if not f:
        return []
    w, h = (int(v) for v in f['kind'].split()[-1].split('x'))
    W, H = bgblur.work_size(w, h)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f"{f['seconds'] / 2:.3f}", '-i', str(src), '-vf', f'scale={W}:{H}', '-frames:v', str(count),
                        '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True)
    n = len(r.stdout) // (W * H * 3)
    return list(np.frombuffer(r.stdout, np.uint8, count=n * W * H * 3).reshape(n, H, W, 3))


def _outline(ort, part):
    from . import bgblur
    pics, path = frames(), bgblur.model_file()
    if not pics:
        return {'on': False, 'why': 'no recording here to try it with'}
    s = card.try_card(ort, path, 'the outline model', part)
    if s is None:
        return None

    def ask(sess):
        m = bgblur.Matte(sess)
        return [m(p) for p in pics]
    got, fast = best_of(lambda: ask(s), 1)
    want, slow = best_of(lambda: ask(_processor(path)), 1)
    apart = np.abs(np.stack(want) - np.stack(got))
    # (an outline has soft edges: how much of the picture is seen differently, not the one worst point)
    return judged(slow / len(pics), fast / len(pics), float((apart > 0.03).mean()), 0.002)


def _outline_fine(ort, part):
    from . import matanyone
    m = matanyone.Model(part)
    have = {name: np.zeros(shape, kind) for name, (shape, kind) in m.takes.items()}
    have['image'] = (np.random.default_rng(7).random(have['image'].shape) * 255).astype(have['image'].dtype)
    got, look = best_of(lambda: m.ask(m.look, have))
    if look > FINE_SLOWEST:
        return {'on': False, 'ms': [None, round(look * 1000)], 'why': f'too slow there: {look:.2f} s a picture, at most {FINE_SLOWEST} is wanted'}
    want = m.look.__class__(str(m.folder / 'look.onnx'), providers=['CPUExecutionProvider'])
    names = list(got)
    off = card.apart([want.run([n], {i.name: have[i.name] for i in want.get_inputs()})[0] for n in names], [got[n] for n in names])
    if off > 5 * NEAR:                                                                # (half numbers there, whole ones here)
        return {'on': False, 'apart': round(off, 6), 'why': f'its answers come out different there ({off:.1%})'}
    return {'on': True, 'ms': [None, round(look * 1000)], 'apart': round(off, 6), 'why': f'{look * 1000:.0f} ms a picture'}


EXAMS = {'pictures': _pictures, 'words': _words, 'outline': _outline, 'outline-fine': _outline_fine}


def file_of(key):
    """The file a big model's trial belongs to, or None when it isn't on this computer yet (nothing is downloaded for a trial)."""
    from . import bgblur, matanyone, vision
    path = {'pictures': vision.MODELS_DIR / vision.MODELS['siglip-vision-card'][1], 'words': vision.MODELS_DIR / 'ocr',
            'outline': bgblur.CACHE / 'models' / f'{bgblur.MODEL}.onnx', 'outline-fine': matanyone.FOLDER / 'look.onnx'}[key]
    return path if path.exists() else None


def examine(key):
    """One model's exam here and now -> what came out, kept."""
    part = card.provider()
    import onnxruntime as ort
    print(f'   trying "{card.name_of(key)}" on the {chips.NAMES[chips.make()]} card (once) ...', flush=True)
    try:
        v = EXAMS[key](ort, part) if part else None
    except Exception as e:
        v = {'on': False, 'why': f'the card stopped in it ({type(e).__name__})'}
    v = v or {'on': False, 'why': 'the card refused it'}
    keep(key, {**v, 'sign': signed(file_of(key)), 'when': time.strftime('%Y-%m-%d')})
    print(f"   -> {'the graphics card' if v['on'] else 'the processor'} ({v['why']})", flush=True)


if __name__ == '__main__':
    if sys.argv[1] in EXAMS:
        examine(sys.argv[1])
    else:
        card.openers()[sys.argv[1]]()
