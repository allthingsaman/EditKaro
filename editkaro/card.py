"""The graphics card, in one place (EK-016 phase 1): which model and which video job runs on it, and why not when it
doesn't. Every step asks here instead of finding out by itself:

    session(path, key, want_card)   a model, on the card when it is wanted and can, else on the processor
    ffmpeg_args(job, src)           what ffmpeg gets so that a video job reads and writes on the card
    free()                          is the card free now (its memory in use below a limit)
    used(key, on_card)              one fact for the stopwatch (run.py, `python run.py timing <project>`)
    listing()                       every model and video job with "card" or "processor" and why (`python run.py gpu`)

The card's part of onnxruntime: DirectML on Windows (the add-on the blur installs, any make of card), CUDA on Linux
(only when an onnxruntime with it is installed), the processor elsewhere. A step that fails on the card is done by the
processor, always: the card only makes things faster.
"""
import os
import subprocess
import sys

from .common import clock, settings

PARTS = {'DmlExecutionProvider': 'DirectML', 'CUDAExecutionProvider': 'CUDA'}      # onnxruntime's parts for a card
FREE_SHARE = 0.5            # the card is free while at most this share of its memory is in use (Resolve open: 1-3 GB)
_USED, _READS, _WRITES = set(), {}, {}


# ---------------------------------------------------------------- the card itself

def state():
    """{'name', 'driver', 'total_mb', 'used_mb', 'busy' (%)} of the NVIDIA card now, or None (another make, no card)."""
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
    """Is the card free: at most FREE_SHARE of its memory in use. A card that can't be asked counts as free (a step
    that then fails on it goes to the processor)."""
    now = state() if now is None else now
    return not now or now['used_mb'] <= FREE_SHARE * now['total_mb']


def allowed(setting, cfg=None):
    """The owner lets this group of steps use the card: its setting is not false (EDITKARO_CARD=off: the tests)."""
    return os.environ.get('EDITKARO_CARD') != 'off' and (settings() if cfg is None else cfg).get(setting, True) is not False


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
    if os.name == 'nt':
        from . import bgblur
        bgblur.gpu_ready(quiet)
    elif sys.platform.startswith('linux'):
        from . import gpu
        gpu.enable_nvidia_libs()
    import onnxruntime
    have = onnxruntime.get_available_providers()
    return next((p for p in PARTS if p in have), None)


def try_card(ort, path, what, part='DmlExecutionProvider', trial=None):
    """One model on the card -> its session; None (said in one line) when the card can't. trial(session): False = the
    card is too slow for it, or an error = it can't."""
    so = ort.SessionOptions()
    if part == 'DmlExecutionProvider':
        so.enable_mem_pattern = False               # DirectML's own requirements
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    try:                                            # no device number: Windows gives the fast card (number 0 can be the
        s = ort.InferenceSession(str(path), so, providers=[part, 'CPUExecutionProvider'])    # small one in the processor)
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
    if s is None:
        s = ort.InferenceSession(str(path), options(ort) if options else ort.SessionOptions(),
                                 providers=['CPUExecutionProvider'])
    s.on_gpu = on_gpu
    used(key, on_gpu)
    return s


# ---------------------------------------------------------------- the video jobs (ffmpeg)

def reads(src):
    """['-hwaccel', 'cuda'] when ffmpeg reads this file on the NVIDIA card (tried once a file), else []."""
    if str(src) not in _READS:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-hwaccel', 'cuda', '-i', str(src), '-frames:v', '2', '-f', 'null', '-'],
                           capture_output=True)
        _READS[str(src)] = ['-hwaccel', 'cuda'] if r.returncode == 0 and not r.stderr.strip() else []
    return list(_READS[str(src)])


def writes(encoder):
    """Does this encoder of the NVIDIA card (h264_nvenc, hevc_nvenc) work here? A tiny test, once a run."""
    if encoder not in _WRITES:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=320x240:r=30:d=0.2',
                            '-c:v', encoder, '-f', 'null', '-'], capture_output=True)
        _WRITES[encoder] = r.returncode == 0
    return _WRITES[encoder]


def ffmpeg_args(job, src=None):
    """What a video job of JOBS gets: {'read': arguments before "-i" (for src), 'write': the card's encoder or None}."""
    j = JOBS[job]
    read = reads(src) if j.get('read') and src is not None else []
    write = j['write'] if j.get('write') and writes(j['write']) else None
    used(job, bool(read or write))
    return {'read': read, 'write': write}


# ---------------------------------------------------------------- the list (`python run.py gpu`)

NOT_MOVED = 'not moved to the card yet'
# key (as the stopwatch keeps it): the name in plain words, the commands that use it, and either the setting of a step that
# is on the card ("card") or why the processor does it ("why")
MODELS = {
    'speech': {'name': 'speech to text', 'in': 'transcribe, qa --listen', 'card': 'device'},
    'pictures': {'name': 'what a picture shows', 'in': 'the B-roll search', 'card': 'vision_gpu'},
    'words': {'name': 'words on a picture', 'in': 'the B-roll search', 'card': 'vision_gpu'},
    'outline': {'name': 'you, apart from the room', 'in': 'blur, words behind you', 'card': 'background_blur_gpu'},
    'siglip-text': {'name': 'a description, to match pictures', 'in': 'the B-roll search', 'why': NOT_MOVED},
    'meaning': {'name': 'the library by meaning', 'in': 'the B-roll search', 'why': NOT_MOVED},
    'voice': {'name': 'the voice cleaned', 'in': 'voice, export, qa', 'why': NOT_MOVED},
    'sounds': {'name': 'laughs, claps, music heard', 'in': 'transcribe, style', 'why': NOT_MOVED},
    'palm': {'name': 'where your hands are', 'in': 'gestures, read', 'why': NOT_MOVED},
    'hand': {'name': 'the shape of your hands', 'in': 'gestures, read', 'why': NOT_MOVED},
    'expressions': {'name': 'your expression', 'in': 'gestures, read', 'why': NOT_MOVED},
    'faces': {'name': 'faces, and whose', 'in': 'read, the B-roll search, critic',
              'why': 'it runs through OpenCV, whose normal package has no part for the card'},
    'language': {'name': 'which language you speak', 'in': 'transcribe', 'why': 'a small model, a few seconds'},
    'voice-split': {'name': 'the voice split from music', 'in': 'style', 'why': NOT_MOVED},
}
JOBS = {
    'blur-video': {'name': 'the copy with the room blurred', 'in': 'blur', 'read': True, 'write': 'hevc_nvenc'},
    'recording': {'name': 'your recording read for face and hands', 'in': 'gestures, read, takes', 'read': True},
    'save-video': {'name': 'a saved video', 'in': 'render', 'write': 'h264_nvenc'},
    'upload-video': {'name': 'the video you upload', 'in': 'final', 'write': 'h264_nvenc'},
    'teaser': {'name': 'the black-and-white opening', 'in': 'storyboard, critic, render', 'write': 'h264_nvenc'},
    'search-copies': {'name': 'found videos read for their pictures', 'in': 'the B-roll search', 'why': NOT_MOVED},
    'pieces': {'name': 'B-roll pieces cut out', 'in': 'the B-roll downloads', 'why': NOT_MOVED},
    'fit': {'name': 'B-roll of another shape over its blur', 'in': 'export', 'why': NOT_MOVED},
    'stills': {'name': 'the pictures of every beat', 'in': 'storyboard, critic', 'why': NOT_MOVED},
    'polish-video': {'name': 'effects, held pictures, preview', 'in': 'polish', 'why': NOT_MOVED},
    'edit-copies': {'name': 'edit copies for Resolve', 'in': 'export', 'why': 'no card writes their formats (DNxHR, ProRes)'},
}


def name_of(key):
    """A model or video job in plain words (an unknown key: itself)."""
    return (MODELS.get(key) or JOBS.get(key) or {'name': key})['name']


def _add_on_state(setting, cfg):
    """(True, '') when the models of this setting go to the card through the add-on, else (False, why)."""
    if not allowed(setting, cfg):
        return False, f'settings "{setting}" is false' if cfg.get(setting, True) is False else 'switched off for the tests'
    if os.name != 'nt':
        return False, 'on the card on Windows only, so far'
    from . import bgblur
    if not (bgblur.GPU_DIR / 'onnxruntime' / 'capi' / 'DirectML.dll').exists():
        return False, 'the add-on is not here yet (25 MB): the first blur or B-roll search installs it'
    return True, ''


def _tried(key):
    """A model that should run on the card, really started there: True / False, or None when its file isn't here yet
    (the list downloads nothing)."""
    from . import bgblur, vision
    if key == 'outline':
        if not (bgblur.CACHE / 'models' / f'{bgblur.MODEL}.onnx').exists():
            return None
        return bool(bgblur.session().on_gpu)
    if not (vision.MODELS_DIR / vision.MODELS['siglip-vision-card'][1]).exists():
        return None
    return vision.print_model() == vision.FULL      # (the words on a picture go through the same add-on)


def listing(cfg=None, tried=_tried):
    """[(kind 'model' | 'video', key, on the card True / False, why)] of everything in MODELS and JOBS, on this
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
                        else 'no NVIDIA card (or no driver) found'))
        else:
            on, why = _add_on_state(m['card'], cfg)
            if on:
                got = tried(key)
                on = got is not False
                why = ('its model comes with the first use: not tried yet' if got is None
                       else '' if got else 'the card refused it, or was slower')
            out.append(('model', key, on, why))
    for key, j in JOBS.items():
        if 'why' in j:
            out.append(('video', key, False, j['why']))
            continue
        on = writes(j['write']) if j.get('write') else reads_at_all()
        why = '' if on else 'this ffmpeg or this card has no part for it (NVIDIA only)'
        if key == 'save-video' and str(cfg.get('encoder', 'auto')) == 'x264':
            on, why = False, 'settings "encoder" is "x264"'
        out.append(('video', key, on, why))
    return out


def reads_at_all():
    """Can this ffmpeg use the NVIDIA card for reading (without a file to try)?"""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-init_hw_device', 'cuda=c', '-f', 'lavfi', '-i', 'color=s=320x240:d=0.1',
                        '-frames:v', '1', '-f', 'null', '-'], capture_output=True)
    return r.returncode == 0


def print_listing(rows=None, now=None):
    rows = listing() if rows is None else rows
    now = state() if now is None else now
    if now:
        gb = f"{now['used_mb'] / 1024:.1f} of {now['total_mb'] / 1024:.0f} GB in use"
        print(f"-> the graphics card: {now['name']} (driver {now['driver']}), {gb}: "
              + ('free' if free(now) else 'busy (close DaVinci Resolve or a game to free it)'))
    else:
        print('-> the graphics card: no NVIDIA card found')
    for kind, title in (('model', 'Models'), ('video', 'Video jobs')):
        print(f'\n{title}')
        for k, key, on, why in rows:
            if k == kind:
                info = MODELS.get(key) or JOBS[key]
                print(f"  {'card' if on else 'processor':<10}{info['name']:<40}{info['in']:<32}{why}".rstrip())
    on = sum(1 for r in rows if r[2])
    print(f'\n{on} of {len(rows)} on the card. A step the card refuses is done by the processor, by itself.')
