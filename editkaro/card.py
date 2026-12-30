"""The graphics card, in one place (EK-016 phase 1): which model and which video job runs on it, and why not when it
doesn't. Every step asks here instead of finding out by itself:

    session(path, key, want_card)   a model, on the card when it is wanted and can, else on the processor
    ffmpeg_args(job, src)           what ffmpeg gets so that a video job reads and writes on the card
    free()                          is the card free now (its memory in use, and how hard it works, below a limit)
    model(path, key, exam)          EK-016 phase 2: a model that tries itself on this card once (as fast? the same answers?)
    together(fn, items)             the same work on many pictures: several at once on the processor's cores, in order
    used(key, on_card)              one fact for the stopwatch (run.py, `python run.py timing <project>`)
    listing()                       every model, video job and drawing with "card" or "processor" and why (`python run.py gpu`)

EK-038: NVIDIA, AMD or Intel. chips.py knows the makes and which chip is used (settings "card"); an NVIDIA card is asked exactly
as before (tests/test_card_photo.py), on the others every step tries itself first (trials.py for the video jobs).

The card's part of onnxruntime: DirectML on Windows (the add-on the blur installs, any make of card), CUDA on Linux
(only when an onnxruntime with it is installed), the processor elsewhere. A step that fails on the card is done by the
processor, always: the card only makes things faster.
"""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import chips
from .common import CACHE, clock, load_json, save_json, settings

PARTS = {'DmlExecutionProvider': 'DirectML', 'CUDAExecutionProvider': 'CUDA'}      # onnxruntime's parts for a card
FREE_SHARE = 0.5            # the card is free while at most this share of its memory is in use (Resolve open: 1-3 GB)
FREE_BUSY = 60              # ... and while it works at most this hard (%): a game can keep it at 99 % with little memory
FASTER = 1.3                # a model moves to the card when it is at least this many times as fast there
CARD_FROM = 1080            # a small video's height from which the card writes it (phase 3, measured)
SAME = 0.002                # ... and its answers differ by at most this share of the largest one
_USED, _READS, _WRITES = set(), {}, {}
_asking = threading.Lock()


# ---------------------------------------------------------------- the card itself

def state():
    """{'name', 'driver', 'total_mb', 'used_mb', 'busy' (%)} of the card now, or None (no card, or it can't be asked)."""
    if chips.make() != 'nvidia':                    # EK-038: another make: Windows' or Linux' own numbers
        return chips.now(chips.chosen())
    try:
        r = subprocess.run(['nvidia-smi', '--query-gpu=name,driver_version,memory.total,memory.used,utilization.gpu',
                            '--format=csv,noheader,nounits'], capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=15)
        name, driver, total, in_use, busy = [v.strip() for v in r.stdout.strip().splitlines()[0].split(',')]
        return {'name': name, 'driver': driver, 'total_mb': int(total), 'used_mb': int(in_use),
                'busy': int(busy) if busy.isdigit() else 0}
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def free(now=None):
    """Is the card free: at most FREE_SHARE of its memory in use, and not kept busy by another program (a game). A card
    that can't be asked counts as free (a step that then fails on it goes to the processor)."""
    now = state() if now is None else now
    return not now or (now['used_mb'] <= FREE_SHARE * now['total_mb'] and now.get('busy', 0) <= FREE_BUSY)


def room(need_mb, now=None):
    """Is there room on the card for jobs that need this much memory together (EK-016 phase 4: the planner)? A tenth stays
    free: what a job needs grows a little while it runs. A card that can't be asked: no."""
    now = state() if now is None else now
    if now and now.get('inside'):                   # (EK-038: a chip in the processor: its memory is the computer's own)
        from .style import free_memory_gb
        left = free_memory_gb()
        if left is not None and need_mb > left * 1024 - 1000:
            return False
    return bool(now) and need_mb <= 0.9 * now['total_mb'] - now['used_mb']


def settled():
    """state() for a step that is about to ask free(): the card's "busy" is measured over the last second, so a step that
    just ended (our own) still shows; asked again once then."""
    now = state()
    if now and now['busy'] > FREE_BUSY:
        time.sleep(1.2)
        now = state()
    return now


def allowed(setting, cfg=None):
    """The owner lets this group of steps use the card: its setting is not false (EDITKARO_CARD=off: the tests), and there is one
    to use (EK-038: settings "card")."""
    cfg = settings() if cfg is None else cfg
    return os.environ.get('EDITKARO_CARD') != 'off' and cfg.get(setting, True) is not False and chips.make(cfg) != 'off'


def used(key, on_card):
    """A model or video job of this command ran on the card, or on the processor: noted once for the stopwatch."""
    fact = (key, bool(on_card))
    if fact not in _USED:
        _USED.add(fact)
        clock(**{'card' if on_card else 'processor': key})


# ---------------------------------------------------------------- the models

def provider(quiet=True):
    """The card's part of this run's onnxruntime, or None. Asked before onnxruntime is first loaded: on Windows the
    add-on with DirectML must come first (`bgblur.gpu_ready`), on Linux NVIDIA's libraries."""
    if chips.make() == 'off' or (chips.others() and os.name != 'nt'):       # EK-038: on Linux only NVIDIA's part is here
        return None
    if os.name == 'nt':
        from . import bgblur
        bgblur.gpu_ready(quiet)
    elif sys.platform.startswith('linux'):
        from . import gpu
        gpu.enable_nvidia_libs()
    import onnxruntime
    have = onnxruntime.get_available_providers()
    return next((p for p in PARTS if p in have), None)


def on_part(part, ort=None):
    """What a session is asked for to run on the card. NVIDIA: the part's name and never a number (Windows gives the fast card; number 0
    can be the small one in the processor). EK-038: another make: its own number, found by its maker (the fast card may be another)."""
    if part != 'DmlExecutionProvider' or not chips.others():
        return [part, 'CPUExecutionProvider']
    n = chips.directml_number(ort)
    if n is None:
        raise LookupError('the card has no number')
    return [(part, {'device_id': n}), 'CPUExecutionProvider']


def try_card(ort, path, what, part='DmlExecutionProvider', trial=None):
    """One model on the card -> its session; None (said in one line) when the card can't. trial(session): False = the
    card is too slow for it, or an error = it can't."""
    so = ort.SessionOptions()
    if part == 'DmlExecutionProvider':
        so.enable_mem_pattern = False               # DirectML's own requirements
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    try:
        s = ort.InferenceSession(str(path), so, providers=on_part(part, ort))
        got = getattr(s, 'get_providers', lambda: [part])()
        if part not in got:                         # (onnxruntime went on without the card by itself)
            return None
        return None if trial is not None and trial(s) is False else s
    except Exception as e:                          # an old driver, no card, too little memory
        print(f'   ! the graphics card could not run {what} ({type(e).__name__}): the processor does it', flush=True)
        return None


def session(path, key, want_card=True, options=None, trial=None, if_free=True):
    """A model's onnxruntime session (its `on_gpu` says where it runs), on the card when it is wanted, free and able,
    else on the processor. options: (onnxruntime) -> the processor's session options. if_free False: the card even
    when another program uses it (the steps that did so before EK-016)."""
    part = provider() if want_card and (not if_free or free()) else None
    import onnxruntime as ort
    s = try_card(ort, path, f'the model for "{name_of(key)}"', part, trial) if part else None
    on_gpu = s is not None
    if on_gpu and chips.others():                       # EK-038: when it stops there, the processor goes on
        used(key, True)
        return OnCard(s, key, lambda: session(path, key, False, options))
    if s is None:
        s = ort.InferenceSession(str(path), options(ort) if options else ort.SessionOptions(),
                                 providers=['CPUExecutionProvider'])
    s.on_gpu = on_gpu
    used(key, on_gpu)
    return s


# ---------------------------------------------------------------- a model that tries itself (EK-016 phase 2)
# A small model is not always faster on a card (every question travels there and back), and that depends on the card and
# the processor. So each of these models is tried once on this computer, the first time it runs while the card is free:
# the same made-up questions on both, the time and the answers compared. What came out is kept in card.json (made again
# with another card, driver, onnxruntime or model file); `python run.py gpu` shows it, `gpu --try` does it now.

def card_file():
    return CACHE / 'card.json'


def _sign(path, ort, now):
    """What a try belongs to: this card, its driver, this onnxruntime, this model file."""
    now = now or (chips.chosen() if chips.others() else None) or {}
    return [now.get('name', '?'), now.get('driver', '?'), str(getattr(ort, '__version__', '?')), Path(path).stat().st_size]


def book_key(key):
    """A model's name in card.json: alone for an NVIDIA card (as before), with the maker's before it for the others."""
    return f'{chips.make()}|{key}' if chips.others() else key


def verdict(key, sign=None):
    """What came out when this model was tried here, or None (never tried; or on another card or driver)."""
    v = (load_json(card_file(), {}) or {}).get(book_key(key))
    return v if v and (sign is None or v.get('sign') == sign) else None


def add_on_here():
    """The card's part of onnxruntime is on this computer already (a small model never downloads it by itself)."""
    from . import bgblur
    return os.name != 'nt' or (bgblur.GPU_DIR / 'onnxruntime' / 'capi' / 'DirectML.dll').exists()


class OnCard:
    """A model on the card for a step that asks several questions at once: DirectML takes one at a time, and two models
    asked in the same moment ended Python without a word (24 Dec 2026), so all of them share one turn. When the card stops,
    that question and all after it go to the processor."""
    on_gpu = True
    _turn = threading.Lock()                        # one for every model on the card

    def __init__(self, session, key, processor):
        self._card, self._key, self._make, self._cpu = session, key, processor, None

    def __getattr__(self, name):                    # get_inputs, get_outputs, get_modelmeta
        return getattr(self._card, name)

    def run(self, names, feed):
        with OnCard._turn:
            if self.on_gpu:
                try:
                    return self._card.run(names, feed)
                except Exception as e:
                    print(f'   ! the graphics card stopped in "{name_of(self._key)}" ({type(e).__name__}): the processor '
                          'goes on', flush=True)
                    self.on_gpu = False
            if self._cpu is None:
                self._cpu = self._make()
        return self._cpu.run(names, feed)


def _timed(exam, s):
    """(the answers, seconds) of an exam: once to warm up, then the better of two."""
    exam(s)
    best, got = None, None
    for _ in range(2):
        t = time.perf_counter()
        got = [a for a in exam(s)]
        dt = time.perf_counter() - t
        best = dt if best is None else min(best, dt)
    return got, best


def apart(a, b):
    """How far two lists of answers are from each other: the largest difference as a share of the largest value."""
    import numpy as np
    worst = 0.0
    for x, y in zip(a, b):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        if x.shape != y.shape or not np.isfinite(y).all():
            return 1.0
        if x.size:
            worst = max(worst, float(np.abs(x - y).max()) / max(1e-6, float(np.abs(x).max())))
    return worst


def try_out(ort, part, path, key, exam, processor, sign):
    """One model tried on both (processor: its session there) -> its line for card.json: {'on', 'why', 'ms': [processor, card], 'apart', 'sign'}."""
    print(f'   trying "{name_of(key)}" on the graphics card (once) ...', flush=True)
    v = {'on': False, 'why': 'the card refused it', 'sign': sign, 'when': time.strftime('%Y-%m-%d')}
    want, slow = _timed(exam, processor)
    s = try_card(ort, path, f'the model for "{name_of(key)}"', part)
    if s is not None:
        s.on_gpu = True
        try:
            got, fast = _timed(exam, s)
            v['ms'], v['apart'] = [round(slow * 1000), round(fast * 1000)], round(apart(want, got), 6)
            if v['apart'] > SAME:
                v['why'] = f"its answers come out different there ({v['apart']:.1%})"
            elif fast * FASTER > slow:
                v['why'] = f"not faster there: {v['ms'][1]} ms, the processor {v['ms'][0]}"
            else:
                v.update(on=True, why=f"{v['ms'][1]} ms, the processor {v['ms'][0]}")
        except Exception as e:
            v['why'] = f'the card stopped in it ({type(e).__name__})'
    book = load_json(card_file(), {}) or {}
    book[book_key(key)] = v
    card_file().parent.mkdir(parents=True, exist_ok=True)
    save_json(card_file(), book)
    print(f"   -> {'the graphics card' if v['on'] else 'the processor'} ({v['why']})", flush=True)
    return v


def model(path, key, exam, options=None, again=False):
    """A model's session on the card or on the processor, whichever was better when it was tried here ("models_gpu":
    false = the processor, as before). exam(session) -> its answers to made-up questions, asked the way the step does it.
    While another program uses the card: the processor, and nothing is tried."""
    def processor(note=True):
        import onnxruntime as ort
        s = ort.InferenceSession(str(path), options(ort) if options else ort.SessionOptions(),
                                 providers=['CPUExecutionProvider'])
        s.on_gpu = False
        if note:
            used(key, False)
        return s
    part = provider() if allowed('models_gpu') and add_on_here() else None
    now = settled() if part else None
    if part is None or not free(now):
        return processor()
    import onnxruntime as ort
    sign = _sign(path, ort, now)
    v = None if again else verdict(key, sign)
    if v is None and chips.others():                    # EK-038: another make's driver may end the program: one of its own
        from . import modeltrials
        if not modeltrials.in_trial():
            v = modeltrials.own_process(key, sign, again)
    if v is None:
        v = try_out(ort, part, path, key, exam, processor(note=False), sign)
    s = try_card(ort, path, f'the model for "{name_of(key)}"', part) if v['on'] else None
    if s is None:
        return processor()
    used(key, True)
    return OnCard(s, key, processor)


def earned(key, path):
    """EK-038: may this model go to the card without card.model()'s trial? NVIDIA: yes, as before. Another make: when it earned it."""
    if not chips.others():
        return True
    from . import modeltrials
    return modeltrials.earned(key, path)


def openers():
    """{key: opens this model, tried again} of every model that tries itself (`gpu --try`). Only the ones whose file is
    here: nothing is downloaded for a list."""
    from . import sound, vision, voice, whotalks
    out = {k: (lambda k=k: vision.open_small(k, again=True)) for k in vision.SMALL_MODELS if vision.here(k)}
    if sound.MODEL_PATH.exists():
        out['sounds'] = lambda: sound.open_model(again=True)
    if (CACHE / 'models' / f'{voice.MODEL}.onnx').exists():
        out['voice'] = lambda: voice.open_model(again=True)
    if vision.here('who'):
        out['who'] = lambda: whotalks.open_model(again=True)
    return out


def try_all():
    """Every model that tries itself, tried now. False when it can't be done now, with why."""
    now = settled()
    why = ('settings "models_gpu" is false' if not allowed('models_gpu') else
           'the card\'s add-on is not here yet: the first blur or B-roll search installs it' if not add_on_here() else
           'another program uses the graphics card now (a game, DaVinci Resolve): close it, then try again'
           if not free(now) else '')
    if why:
        print(f'! nothing tried: {why}')
        return False
    for open_it in openers().values():
        open_it()
    if chips.others():                                  # EK-038: the big models and the video jobs earn it there too
        from . import modeltrials, trials
        for key in modeltrials.EXAMS:
            path = modeltrials.file_of(key)
            if path is not None and (key != 'outline-fine' or _fine_wanted()):
                modeltrials.earned(key, path, again=True)
        trials.try_all()
    return True


def _fine_wanted():
    from . import matanyone
    return matanyone.chosen() and matanyone.has_room()


def picture_exam(count=12):
    """The exam of a model that looks at one picture at a time: made-up pictures, several at once as the step does."""
    def exam(s):
        import numpy as np
        i = s.get_inputs()[0]
        rng = np.random.default_rng(7)
        shape = [d if isinstance(d, int) and d > 0 else 1 for d in i.shape]
        xs = [rng.random(shape, np.float32) for _ in range(count)]
        ask = (lambda x: s.run(None, {i.name: x}))
        return [a for got in (map(ask, xs) if s.on_gpu else together(ask, xs)) for a in got]
    return exam


# ---------------------------------------------------------------- several at once

def at_once(cfg=None):
    """How many pictures a step looks at together: up to 4, always leaving cores for the rest ("steps_together": false:
    one)."""
    cfg = settings() if cfg is None else cfg
    return 1 if cfg.get('steps_together', True) is False else max(1, min(4, (os.cpu_count() or 4) // 2 - 1))


def together(fn, items, workers=None):
    """fn(item) of every item, in order, several at once (onnxruntime, OpenCV and ffmpeg let go of Python while they
    work, so threads are enough). Each item is worked on alone, so the answers are the same as one after the other. At most
    twice as many items as workers are read ahead: pictures are big."""
    n = at_once() if workers is None else workers
    if n <= 1:
        yield from map(fn, items)
        return
    from collections import deque
    from concurrent.futures import ThreadPoolExecutor
    waiting = deque()
    with ThreadPoolExecutor(n) as pool:
        try:
            for x in items:
                waiting.append(pool.submit(fn, x))
                if len(waiting) >= 2 * n:
                    yield waiting.popleft().result()
            while waiting:
                yield waiting.popleft().result()
        finally:
            for f in waiting:
                f.cancel()


def read_ahead(items, keep):
    """The items of one iterator, in order, read by a thread of their own while the last one is worked on (at most `keep`
    wait). Stopped early, the thread ends by itself."""
    import queue
    q, stop, end = queue.Queue(keep), threading.Event(), object()

    def put(x):
        while not stop.is_set():
            try:
                q.put(x, timeout=0.2)
                return True
            except queue.Full:
                pass
        return False

    def read():
        try:
            for x in items:
                if not put((x, None)):
                    return
            put((end, None))
        except Exception as e:
            put((end, e))
    threading.Thread(target=read, daemon=True).start()
    try:
        while True:
            x, e = q.get()
            if x is end:
                if e:
                    raise e
                return
            yield x
    finally:
        stop.set()


def ahead(streams, keep=30, two=None):
    """Every item of every stream (functions that give an iterator), in order; while one is worked on, the next one is
    opened already (its ffmpeg needs half a second before the first picture). At most `keep` items of each wait."""
    streams = list(streams)
    if not (at_once() > 1 if two is None else two):
        for f in streams:
            yield from f()
        return
    import queue
    stop, end = threading.Event(), object()

    def read(f, q):
        def put(x):
            while not stop.is_set():
                try:
                    q.put(x, timeout=0.2)
                    return True
                except queue.Full:
                    pass
            return False
        it = f()
        try:
            for x in it:
                if not put((x, None)):
                    break
            put((end, None))
        except Exception as e:
            put((end, e))
        finally:
            if hasattr(it, 'close'):
                it.close()                              # (ends its ffmpeg)

    def start(f):
        q = queue.Queue(keep)
        t = threading.Thread(target=read, args=(f, q), daemon=True)
        t.start()
        return q, t
    running = [start(f) for f in streams[:2]]
    left = streams[2:]
    try:
        while running:
            q, _ = running[0]
            while True:
                x, e = q.get()
                if x is end:
                    break
                yield x
            if e:
                raise e
            running.pop(0)
            if left:
                running.append(start(left.pop(0)))
    finally:
        stop.set()
        for _, t in running:
            t.join(5)


# ---------------------------------------------------------------- the video jobs (ffmpeg)

def reads(src):
    """['-hwaccel', 'cuda'] when ffmpeg reads this file on the NVIDIA card (tried once a file), else []. EK-038: another make's
    words, when it is really faster for this kind of file (trials.reading)."""
    if str(src) not in _READS:
        card = chips.read_args()
        if chips.others() and not (tried_reading(src) or {}).get('plain'):
            card = []
        r = card and subprocess.run(['ffmpeg', '-v', 'error', *card, '-i', str(src), '-frames:v', '2', '-f', 'null', '-'],
                                    capture_output=True)
        _READS[str(src)] = card if card and r.returncode == 0 and not r.stderr.strip() else []
    return list(_READS[str(src)])


def tried_reading(src):
    """EK-038: what came out when another make's card was tried with this kind of file (once a computer), or None."""
    from . import trials
    return trials.reading(src) if allowed('video_gpu') else None


def sampled(job, src, fps, w, h):
    """(arguments before "-i", the "-vf" filter) of a job that looks at `fps` pictures a second of a recording, w x h big.
    EK-016 phase 3: on the card the pictures nobody looks at stay there; only the wanted ones come over (the same pictures,
    bit for bit; a 4K 60 fps recording is read 30-60 % faster). Tried once a file; else as before."""
    plain = f'fps={fps},scale={w}:{h}'
    if chips.others():                                  # (EK-038: there only this way may be faster, not the plain one)
        with _asking:
            read = chips.read_args() if JOBS[job].get('read') and (tried_reading(src) or {}).get('stay') else []
            pix = stays(src, read) if read else None
        if pix:
            used(job, True)
            return [*read, '-hwaccel_output_format', chips.stay()], f'fps={fps},hwdownload,format={pix},scale={w}:{h}'
    read = ffmpeg_args(job, src)['read']
    pix = stays(src, read) if read and allowed('video_gpu') and not chips.others() else None
    if not pix:
        return read, plain
    return [*read, '-hwaccel_output_format', 'cuda'], f'fps={fps},hwdownload,format={pix},scale={w}:{h}'


ONE_FROM = 1440             # lines: from here up one picture of a recording is quicker on the card (12 of a 4K recording, four
                            # at once: 4.4 s on the processor, 1.8 on the card); a small clip's isn't


def one_picture(src, lines):
    """[(arguments before "-i", the start of the "-vf" filter)] for one picture of a big recording read on the card, or []
    (a small one, no card, "video_gpu": false): the storyboard's and the critic's pictures of him."""
    if lines < ONE_FROM or not allowed('video_gpu') or chips.others():      # (measured on an NVIDIA card only)
        used('stills', False)
        return []
    with _asking:                                       # (several at once: the file is tried by the first one)
        read = ffmpeg_args('stills', src)['read']
        pix = stays(src, read) if read else None
    return [([*read, '-hwaccel_output_format', 'cuda'], f'hwdownload,format={pix},')] if pix else []


def stays(src, read):
    """How this file's pictures come back from the card's memory ('nv12' 8-bit, 'p010le' 10-bit), or None when they can't
    stay there. Tried once a file."""
    key = f'{src}|stay'
    if key not in _READS:
        _READS[key] = None
        for pix in ('nv12', 'p010le'):                  # 8-bit and 10-bit recordings
            r = subprocess.run(['ffmpeg', '-v', 'error', *read, '-hwaccel_output_format', chips.stay(), '-i', str(src), '-vf',
                                f'hwdownload,format={pix}', '-frames:v', '2', '-f', 'null', '-'], capture_output=True)
            if r.returncode == 0 and not r.stderr.strip():
                _READS[key] = pix
                break
    return _READS[key]


def tried_once(job, src, fn):
    """A video job that tries itself on the card with this file, once a run: fn() -> does it work there, with the same
    pictures? An error is a no: the processor does it, as always."""
    key = f'{src}|{job}'
    if key not in _READS:
        try:
            _READS[key] = bool(fn())
        except (OSError, ValueError, subprocess.SubprocessError):
            _READS[key] = False
    used(job, _READS[key])
    return _READS[key]


def writes(encoder):
    """Does this encoder of the card (h264_nvenc, hevc_nvenc, h264_amf ...) work here? A tiny test, once a run."""
    if encoder not in _WRITES:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=320x240:r=30:d=0.2',
                            '-c:v', encoder, '-f', 'null', '-'], capture_output=True)
        _WRITES[encoder] = r.returncode == 0
    return _WRITES[encoder]


def encoder_of(kind):
    """The chosen card's encoder for 'h264' or 'hevc', or None ("card": "off")."""
    return (chips.MAKES.get(chips.make()) or {}).get(kind)


def ffmpeg_args(job, src=None):
    """What a video job of JOBS gets: {'read': arguments before "-i" (for src), 'write': the card's encoder or None}."""
    j = JOBS[job]
    read = reads(src) if j.get('read') and src is not None else []
    enc = encoder_of(j['write']) if j.get('write') else None
    write = enc if enc and writes(enc) else None
    used(job, bool(read or write))
    return {'read': read, 'write': write}


def encodes(job, purpose, lines, src=None, q=None, anyway=False):
    """The card's encoder with its arguments for a job that writes (purpose: chips.MAKES), or None: the processor does it. NVIDIA: its
    row, q put in. Another make: only what it earned here (trials.writes_as), with the quality step that was good enough."""
    if not chips.others():
        return chips.asks('nvidia', purpose, q) if ffmpeg_args(job)['write'] else None
    from . import trials
    enc = encoder_of(JOBS[job]['write'])
    args = trials.writes_as(purpose, lines, src, anyway=anyway, finer=q - 21 if q else 0) if allowed('video_gpu') and writes(enc) else None
    used(job, bool(args))
    return args


# ---------------------------------------------------------------- the list (`python run.py gpu`)

NOT_MOVED = 'not moved to the card yet'
NOT_TRIED = 'not tried here yet: the first time it runs while the card is free, or  gpu --try'
SMALL_NUMBERS = 'an 8-bit model: the card\'s part (DirectML) can\'t run it; milliseconds here'
# key (as the stopwatch keeps it): the name in plain words, the commands that use it, and either the setting of a step that
# is on the card ("card"; "tries": it tries itself here once, model()) or why the processor does it ("why")
MODELS = {
    'speech': {'name': 'speech to text', 'in': 'transcribe, qa --listen', 'card': 'device'},
    'pictures': {'name': 'what a picture shows', 'in': 'the B-roll search, takes (a game)', 'card': 'vision_gpu'},
    'words': {'name': 'words on a picture', 'in': 'the B-roll search, takes (a game)', 'card': 'vision_gpu'},
    'outline': {'name': 'you apart from the room', 'in': 'blur, words behind you', 'card': 'background_blur_gpu'},
    'outline-fine': {'name': 'the same, by the better model', 'in': 'blur', 'card': 'background_blur_gpu'},
    'siglip-text': {'name': 'a description to match pictures', 'in': 'the B-roll search', 'why': SMALL_NUMBERS},
    'meaning': {'name': 'the library by meaning', 'in': 'the B-roll search', 'why': SMALL_NUMBERS},
    'voice': {'name': 'the voice cleaned', 'in': 'voice, export, qa', 'card': 'models_gpu', 'tries': True},
    'sounds': {'name': 'laughs, claps and music', 'in': 'transcribe, style, refclip', 'card': 'models_gpu', 'tries': True},
    'palm': {'name': 'where your hands are', 'in': 'gestures, read', 'card': 'models_gpu', 'tries': True},
    'hand': {'name': 'the shape of your hands', 'in': 'gestures, read', 'card': 'models_gpu', 'tries': True},
    'expressions': {'name': 'your expression', 'in': 'gestures, read', 'card': 'models_gpu', 'tries': True},
    'who': {'name': 'whose voice it is', 'in': 'pair (a podcast)', 'card': 'models_gpu', 'tries': True},
    'faces': {'name': 'faces and whose they are', 'in': 'read, critic, export, style',
              'why': 'it runs through OpenCV, whose normal package has no part for the card'},
    'language': {'name': 'which language you speak', 'in': 'transcribe', 'why': 'a small model, a few seconds'},
    'made-voice': {'name': 'a script spoken (your copied voice, Jahnavi)', 'in': 'say, myvoice', 'card': 'voice_model'},
    'voice-split': {'name': 'the voice split from music', 'in': 'style', 'why': 'only the style card uses it, once a video'},
}
JOBS = {
    'blur-video': {'name': 'the copy with the room blurred', 'in': 'blur', 'read': True, 'write': 'hevc'},
    'room-over': {'name': 'the blurred room laid behind you', 'in': 'blur', 'write': 'hevc', 'setting': 'video_gpu'},
    'room-blur': {'name': 'your outline softened, the room blurred', 'in': 'blur',
                  'why': 'tried (25 Dec 2026): 0.071 s a picture there, 0.055 here: the card is full with the model'},
    'recording': {'name': 'your recording read for face and hands', 'in': 'gestures, read, takes', 'read': True},
    'save-video': {'name': 'a saved video', 'in': 'render', 'write': 'h264'},
    'upload-video': {'name': 'the video you upload', 'in': 'final', 'write': 'h264'},
    'teaser': {'name': 'the black-and-white opening', 'in': 'export', 'write': 'h264'},
    'search-copies': {'name': 'found videos read for their pictures', 'in': 'the B-roll search',
                      'why': 'small files: the processor reads one in seconds'},
    'pieces': {'name': 'B-roll pieces cut out (1080 lines and up)', 'in': 'the B-roll downloads', 'write': 'h264',
               'setting': 'video_gpu'},
    'fit': {'name': 'B-roll of another shape over its blur', 'in': 'export',
            'why': 'the blur is the work, not the writing: no faster there; 3 clips at once instead'},
    'stills': {'name': 'the pictures of every beat (of a 4K recording)', 'in': 'storyboard, critic', 'read': True,
               'setting': 'video_gpu'},
    'polish-video': {'name': 'the last picture held', 'in': 'polish', 'write': 'h264', 'setting': 'video_gpu'},
    'proof-page': {'name': 'the moving page of a proof card', 'in': 'proof, capture', 'write': 'h264', 'setting': 'video_gpu'},
    'screen': {'name': 'your screen recording looked at', 'in': 'pair', 'read': True, 'setting': 'video_gpu'},
    'screen-closer': {'name': 'your screen closer or blurred', 'in': 'views, export, render', 'read': True, 'write': 'h264',
                      'setting': 'video_gpu'},
    'second-even': {'name': 'an even copy of the second recording', 'in': 'pair', 'write': 'h264', 'setting': 'video_gpu'},
    'edit-copies': {'name': 'edit copies for Resolve', 'in': 'export', 'why': 'no card writes their formats (DNxHR, ProRes)'},
}
# EK-050: what is drawn by a hidden browser. A table of its own: every line of JOBS is a question to ffmpeg (tests/test_card_photo.py).
DRAWN = {
    'moving-graphics': {'name': 'moving graphics (numbers, names, lists)', 'in': 'polish, graphics',
                        'why': 'measured on an RTX 3050 (31 Dec 2026): no faster there, ten of them 215 s, the processor 212'},
}


def name_of(key):
    """A model, a video job or something drawn, in plain words (an unknown key: itself)."""
    return (MODELS.get(key) or JOBS.get(key) or DRAWN.get(key) or {'name': key})['name']


def _switched_off(setting, cfg):
    """Why a step may not use the card now, in plain words."""
    if cfg.get(setting, True) is False:
        return f'settings "{setting}" is false'
    want = chips.setting(cfg)
    return ('switched off for the tests' if os.environ.get('EDITKARO_CARD') == 'off' else 'settings "card" is "off"' if want == 'off'
            else f'settings "card" is "{want}", and this computer has no {chips.NAMES[want]} chip')


def _add_on_state(setting, cfg, linux=False):
    """(True, '') when the models of this setting go to the card through the add-on, else (False, why). linux: they can
    there too (an onnxruntime with NVIDIA's part)."""
    if not allowed(setting, cfg):
        return False, _switched_off(setting, cfg)
    if os.name != 'nt':
        if chips.others(cfg):
            return False, 'on Linux only NVIDIA cards run the models'
        return (True, '') if linux else (False, 'on the card on Windows only, so far')
    from . import bgblur
    if not (bgblur.GPU_DIR / 'onnxruntime' / 'capi' / 'DirectML.dll').exists():
        return False, 'the add-on is not here yet (25 MB): the first blur or B-roll search installs it'
    return True, ''


def _tried(key):
    """A model that should run on the card, really started there: True / False, or None when its file isn't here yet
    (the list downloads nothing). Another make (EK-038): (True / False, why) of its trial."""
    from . import bgblur, vision
    if chips.others():
        from . import modeltrials
        v = verdict(key)
        return (v['on'], v['why']) if v else (False, NOT_TRIED) if modeltrials.file_of(key) else None
    if key == 'outline-fine':
        from . import matanyone
        return matanyone.open_model(quiet=True) is not None
    if key == 'outline':
        if not (bgblur.CACHE / 'models' / f'{bgblur.MODEL}.onnx').exists():
            return None
        return bool(bgblur.session().on_gpu)
    if not (vision.MODELS_DIR / vision.MODELS['siglip-vision-card'][1]).exists():
        return None
    return vision.print_model() == vision.FULL      # (the words on a picture go through the same add-on)


def listing(cfg=None, tried=_tried):
    """[(kind 'model' | 'video' | 'drawn', key, on the card True / False, why)] of everything in MODELS, JOBS and DRAWN, on this
    computer with these settings. A model that should be on the card is started there (`tried`)."""
    cfg = settings() if cfg is None else cfg
    out = []
    for key, m in MODELS.items():
        if 'why' in m:
            out.append(('model', key, False, m['why']))
        elif key == 'speech':
            from . import gpu
            asked = cfg.get('device', 'auto')
            on = gpu.pick_device(asked) == 'cuda'
            out.append(('model', key, on, '' if on else 'settings "device" is "cpu"' if asked == 'cpu'
                        else 'its engine knows NVIDIA cards only' if chips.make(cfg) != 'nvidia'
                        else 'no NVIDIA card (or no driver) found'))
        elif key == 'made-voice':                       # (EK-047: only on NVIDIA's cards, and only after a yes to its size)
            from . import voicemodel
            why = 'it needs an NVIDIA card with 4 GB' if voicemodel.no_card() else 'not fetched: myvoice --get-model' if voicemodel.missing(voicemodel.places(cfg)) else ''
            out.append(('model', key, not why, why))
        elif m.get('tries'):
            on, why = _add_on_state(m['card'], cfg, linux=True)
            if on:
                v = verdict(key)
                on, why = (v['on'], v['why']) if v else \
                    (False, NOT_TRIED)
            out.append(('model', key, on, why))
        else:
            on, why = _add_on_state(m['card'], cfg)
            if key == 'outline-fine':                   # (fetched only after his yes to its licence: `blur --get-model`)
                from . import matanyone
                off = ('' if matanyone.chosen(cfg) else 'not switched on: docs/usage.md, "The better outline model"') \
                    or matanyone.why_not(cfg=cfg)
                on, why = (False, off) if off else (on, why)
            if on:
                got = tried(key)
                if isinstance(got, tuple):
                    out.append(('model', key, *got))
                    continue
                on = got is not False
                why = ('its model comes with the first use: not tried yet' if got is None
                       else '' if got else 'the card refused it, or was slower')
            out.append(('model', key, on, why))
    for key, j in JOBS.items():
        if 'why' in j:
            out.append(('video', key, False, j['why']))
            continue
        if chips.make(cfg) != 'nvidia':
            on, why = _other_job(key, j, cfg)
        else:
            on = writes(encoder_of(j['write'])) if j.get('write') else reads_at_all()
            why = '' if on else 'this ffmpeg or this card has no part for it (NVIDIA only)'
        if on and j.get('setting') and not allowed(j['setting'], cfg):
            on, why = False, _switched_off(j['setting'], cfg)
        if key == 'save-video' and str(cfg.get('encoder', 'auto')) == 'x264':
            on, why = False, 'settings "encoder" is "x264"'
        out.append(('video', key, on, why))
    return out + [('drawn', key, False, d['why']) for key, d in DRAWN.items()]


# what each writing job asks of an encoder (chips.MAKES), for the list of another make's card
PURPOSE = {'blur-video': 'blur', 'save-video': 'save', 'teaser': 'save', 'upload-video': 'upload'}


def _other_job(key, j, cfg):
    """(on the card?, why) of a video job on a card that isn't NVIDIA's: what its trials here said."""
    from . import trials
    if not allowed('video_gpu', cfg):
        return False, _switched_off('video_gpu', cfg)
    if key == 'room-over':
        return False, 'only NVIDIA cards can do this part, so far'
    if key == 'stills':
        return False, 'one picture at a time: too little for this card'
    if j.get('write') and not writes(encoder_of(j['write'])):
        return False, 'this ffmpeg or this card has no part for it'
    got = ([('writing', *trials.known(PURPOSE.get(key, 'small')))] if j.get('write') else []) + (
        [('reading', *trials.known())] if j.get('read') else [])
    return any(on for _, on, _ in got), ' | '.join(f'{what}: {why}' if len(got) > 1 else why for what, _, why in got)


def x264_or_card(job, height, crf=18, extra=()):
    """The ffmpeg arguments of a small video EditKaro writes for itself (a piece of a clip, a held picture): the card's
    encoder where it was measured at least FASTER as fast (EK-016 phase 3: from 1080 lines up; below, starting the card
    costs what it saves), looking the same (SSIM); else the processor's, as before ("video_gpu": false)."""
    args = encodes(job, 'small', height, q=crf + 3) if height and height >= CARD_FROM and allowed('video_gpu') else None
    if args:
        return args
    used(job, False)
    return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), *extra]


def reads_at_all():
    """Can this ffmpeg use the NVIDIA card for reading (without a file to try)?"""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-init_hw_device', 'cuda=c', '-f', 'lavfi', '-i', 'color=s=320x240:d=0.1',
                        '-frames:v', '1', '-f', 'null', '-'], capture_output=True)
    return r.returncode == 0


def print_listing(rows=None, now=None):
    rows = listing() if rows is None else rows
    now = state() if now is None else now
    mine, want = chips.chosen(), chips.setting()
    for c in chips.cards():
        print(f"-> {'in use' if c is mine or c == mine else 'not used'}: {chips.told(c)}")
    if want != 'auto':
        print(f'   (settings "card" is "{want}")')
    if now:
        gb = f"{now['used_mb'] / 1024:.1f} of {now['total_mb'] / 1024:.0f} GB in use"
        print(f"-> the graphics card: {now['name']} (driver {now['driver']}), {gb}: "
              + ('free' if free(now) else f"busy, {now.get('busy', 0)} % (close DaVinci Resolve or a game to free it)"))
    elif chips.make() == 'off':
        print('-> the graphics card: ' + ('switched off: the processor does everything' if want == 'off' else
                                          f'no {chips.NAMES[want]} chip here: the processor does everything'))
    elif mine:
        print(f"-> the graphics card: {mine['name']} (how much of it is in use can't be asked)")
    else:
        print('-> the graphics card: no NVIDIA card found')
    for kind, title in (('model', 'Models'), ('video', 'Video jobs'), ('drawn', 'Drawing')):
        print(f'\n{title}')
        for k, key, on, why in rows:
            if k == kind:
                info = MODELS.get(key) or JOBS.get(key) or DRAWN[key]
                print(f"  {'card' if on else 'processor':<10}{info['name']:<40}{info['in']:<34}{why}".rstrip())
    on = sum(1 for r in rows if r[2])
    print(f'\n{on} of {len(rows)} on the card. A step the card refuses is done by the processor, by itself.')


def report(rows=None):
    """`gpu --report` (EK-038): what a computer with another card tells us: its chips, the list, what the trials measured. As one
    text without names, folders or anything of yours."""
    import contextlib
    import io
    import platform
    import re
    from . import trials
    from .style import free_memory_gb
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        print(f'EditKaro, the graphics card on this computer ({time.strftime("%Y-%m-%d")})')
        print(f'{platform.system()} {platform.release()} ({platform.version()}), {platform.processor() or platform.machine()}, {os.cpu_count()} cores, '
              f'{free_memory_gb() or 0:.1f} GB of memory free, ffmpeg {trials._ffmpeg_version()}, Python {platform.python_version()}')
        print_listing(rows)
        print('\nTrials')
        for key, v in sorted((load_json(card_file(), {}) or {}).items()):
            print(f"  {key}: {'card' if v.get('on') else 'processor'}; " + '; '.join(
                f'{k} {v[k]}' for k in ('why', 'ms', 'apart', 'q', 'like', 'size', 'sign', 'when') if v.get(k) is not None))
    out = text.getvalue()
    for mine in {str(Path.home()), str(CACHE), Path.home().name, os.environ.get('USERNAME') or '', platform.node()}:
        if len(mine) > 2:
            out = re.sub(re.escape(mine), '...', out, flags=re.I)
    return re.sub(r'(?:[A-Za-z]:[\\/]|/(?:home|Users|mnt|media)/)[^\s,;)]*', '...', out).rstrip()
