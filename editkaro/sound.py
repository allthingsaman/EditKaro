"""Sound events in the recording: claps, coughs, laughter, music and sudden noises.

    python run.py transcribe <project>     (runs this by itself after the words)

Why: a clap is a classic "take marker" (you clap before you start a line again); a cough, a door or a
phone ringing in the middle of a line is a reason to use another take; laughter is usually part of
the video and must not be cut as "dead air". These are hints for the retake finder and for Claude,
never decisions on their own.

Adapted from ClipKaro's clipper/sound.py and clipper/speakers.py (same owner, MIT): YAMNet (Apache
2.0, 521 sound classes, Google) as an ONNX file, run with onnxruntime, the audio read in 60 s blocks
so memory stays small for any length (about 1 minute of CPU per hour of audio). Without the model
(no internet the first time), the events are simply left out and everything else works.

Writes output/<project>/sounds.json:
  {"v": 1, "model": true, "clap": [[s, e, score]], "cough": [...], "laughter": [...], "noise": [[s, e, score, kind]],
   "music": [[s, e]]}
"""
import argparse
import os
import time
import urllib.request

from . import card as hw
from .common import CACHE, die, fmt_ts, load_json, project_dir, save_json

SOUNDS_V = 1
SR = 16000
BLOCK = 60.0                 # seconds of audio read at a time
YAMNET_URL = 'https://huggingface.co/audiomagic/yamnet-onnx/resolve/main/yamnet.onnx'
MODEL_PATH = CACHE / 'models' / YAMNET_URL.rsplit('/', 1)[1]
YAMNET_HOP, YAMNET_WIN = 0.48, 0.96   # YAMNet scores 0.96 s windows every 0.48 s

# YAMNet class numbers (checked against yamnet_class_map.csv, 2026-11-17)
CLASSES = {
    'clap': [56, 57, 58],                    # Hands, Finger snapping, Clapping
    'cough': [42, 43, 44],                   # Cough, Throat clearing, Sneeze
    'laughter': [13, 15, 16, 17, 18],        # Laughter, Giggle, Snicker, Belly laugh, Chuckle
    'noise': {'door': [348, 351, 352, 353], 'bell': [349, 383, 384, 385, 382],   # door/slam/knock; phone/bell/alarm
              'bang': [460, 461, 462, 428], 'dog': [69, 70], 'horn': [302]},
    'music': [132],
}
# how sure YAMNet must be (its score for the best class of the kind) for an event to count. A single
# clap is short and scores low in a 0.96 s window, so the clap level is lower than the others.
MIN_SCORE = {'clap': 0.20, 'cough': 0.30, 'laughter': 0.30, 'noise': 0.35, 'music': 0.50}
MIN_LEN = {'clap': 0.0, 'cough': 0.0, 'laughter': 1.0, 'noise': 0.0, 'music': 5.0}


def model_file(url=YAMNET_URL):
    """Local path of the YAMNet model, downloading it (16 MB, with retries) the first time. None if it
    can't be had."""
    path = CACHE / 'models' / url.rsplit('/', 1)[1]
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.part')
    for attempt in range(1, 4):
        try:
            print('   downloading the sound-event model YAMNet (16 MB, first time only) ...', flush=True)
            with urllib.request.urlopen(url, timeout=60) as r, open(tmp, 'wb') as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            tmp.replace(path)
            return path
        except Exception as e:          # network trouble: retry, then give up quietly
            print(f'   ! download failed ({type(e).__name__}); retry {attempt}/3', flush=True)
            time.sleep(3 * attempt)
    return None


def blocks(wav, block=BLOCK):
    """(start_seconds, samples) for consecutive blocks of the 16 kHz wav, never the whole file at once."""
    import soundfile as sf
    with sf.SoundFile(str(wav)) as f:
        if f.samplerate != SR:
            raise ValueError(f'{wav} is {f.samplerate} Hz, expected {SR}')
        n, t = int(block * SR), 0.0
        while True:
            x = f.read(n, dtype='float32', always_2d=True)
            if not len(x):
                break
            yield t, x[:, 0].copy()
            t += len(x) / SR


def spans(times, scores, level, min_len, gap=0.5):
    """Frames scoring at least `level`, merged into [start, end, best score] stretches."""
    out = []
    for t, s in zip(times, scores):
        if s < level:
            continue
        if out and t <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], t + YAMNET_WIN)
            out[-1][2] = max(out[-1][2], s)
        else:
            out.append([t, t + YAMNET_WIN, s])
    # the windows overlap (0.96 s every 0.48 s): trim the last half window off the end
    return [[round(a, 2), round(max(a + YAMNET_HOP, b - YAMNET_HOP), 2), round(s, 2)]
            for a, b, s in out if b - a >= min_len]


def _exam(s):
    """EK-016: the made-up sound YAMNet is tried with on the processor and on the card (card.model): 4 blocks."""
    import numpy as np
    rng = np.random.default_rng(7)
    t = np.arange(int(BLOCK * SR)) / SR
    xs = [(0.2 * np.sin(2 * np.pi * (200 + 90 * k) * t) * (np.sin(2 * np.pi * t) > 0) + rng.normal(0, 0.03, len(t)))
          .astype(np.float32) for k in range(4)]

    def ask(x):
        return s.run(None, {'waveform': x})[0]
    return list(map(ask, xs) if s.on_gpu else hw.together(ask, xs))


def open_model(again=False):
    """YAMNet where it is faster on this computer (card.model), or None when it can't be had."""
    def options(ort):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 4) - 1))
        return opts
    path = model_file()
    return hw.model(path, 'sounds', _exam, options, again) if path else None


def _rows(yam, wav):
    """(second, YAMNet's 521 scores) every YAMNET_HOP seconds; EK-016: several blocks of the sound at once (each block is
    scored alone, so the scores are the same)."""
    def ask(b):
        return b[0], yam.run(None, {'waveform': b[1]})[0]
    for t0, rows in hw.together(ask, (b for b in blocks(wav) if len(b[1]) >= int(YAMNET_WIN * SR))):
        for i, row in enumerate(rows):
            yield t0 + i * YAMNET_HOP, row


def scan(wav, quiet=False):
    """The sound events of a 16 kHz mono wav (see the module docstring)."""
    out = {'v': SOUNDS_V, 'model': False, 'clap': [], 'cough': [], 'laughter': [], 'noise': [], 'music': []}
    yam = open_model()
    if yam is None:
        if not quiet:
            print('   (sound events skipped: the YAMNet model could not be downloaded)')
        return out
    times, score = [], {k: [] for k in ('clap', 'cough', 'laughter', 'music')}
    noise = {k: [] for k in CLASSES['noise']}
    for t, row in _rows(yam, wav):
        times.append(t)
        for k in score:
            score[k].append(float(row[CLASSES[k]].max()))
        for k, cls in CLASSES['noise'].items():
            noise[k].append(float(row[cls].max()))
    out['model'] = True
    musical = [m >= 0.30 for m in score['music']]
    for k in ('clap', 'cough', 'laughter'):
        # laughter and claps inside music are usually a film clip or a song, not the room
        vals = [0.0 if (mu and k != 'cough') else s for s, mu in zip(score[k], musical)]
        out[k] = spans(times, vals, MIN_SCORE[k], MIN_LEN[k])
    out['music'] = [[a, b] for a, b, _ in spans(times, score['music'], MIN_SCORE['music'], MIN_LEN['music'], gap=1.0)]
    for kind, vals in noise.items():
        out['noise'] += [[a, b, s, kind] for a, b, s in spans(times, vals, MIN_SCORE['noise'], 0.0)]
    out['noise'].sort()
    return out


def class_scores(wav, kinds):
    """YAMNet's score for each kind every YAMNET_HOP seconds (Phase 2: whooshes and hits at cuts, music under the
    voice). kinds: {name: [class numbers]}. -> (times, {name: numpy array}), or (None, None) without the model.
    A time is the start of YAMNet's 0.96 s window."""
    import numpy as np
    yam = open_model()
    if yam is None:
        return None, None
    times, score = [], {k: [] for k in kinds}
    for t, row in _rows(yam, wav):
        times.append(t)
        for k, cls in kinds.items():
            score[k].append(float(row[cls].max()))
    return np.array(times, np.float32), {k: np.array(v, np.float32) for k, v in score.items()}


def ensure(pdir, force=False):
    """sounds.json for a project (made once; force=True makes it again)."""
    path = pdir / 'sounds.json'
    old = load_json(path)
    if old and old.get('v') == SOUNDS_V and old.get('model') and not force:
        return old
    wav = pdir / 'audio16k.wav'
    if not wav.exists():
        return old or {}
    t = time.time()
    print('-> listening for claps, coughs, laughter and noises (YAMNet) ...', flush=True)
    res = scan(wav)
    save_json(path, res)
    if res.get('model'):
        print(f"   {len(res['clap'])} clap(s), {len(res['cough'])} cough(s), {len(res['laughter'])} laugh(s), "
              f"{len(res['noise'])} noise(s), {len(res['music'])} music stretch(es)  ({time.time() - t:.0f}s)")
    return res


def load(pdir):
    return load_json(pdir / 'sounds.json', {}) or {}


def near(events, a, b, slack=0.0):
    """The events (from one list of sounds.json) that touch [a - slack, b + slack]."""
    return [e for e in events or [] if e[0] < b + slack and e[1] > a - slack]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--force', action='store_true', help='listen again even if sounds.json exists')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if not (pdir / 'audio16k.wav').exists():
        die(f'no audio16k.wav in {pdir.name}: run ingest first')
    res = ensure(pdir, force=a.force)
    for k in ('clap', 'cough', 'noise'):
        for ev in res.get(k, [])[:10]:
            print(f'   {k:<6} {fmt_ts(ev[0])}  {ev[2]:.2f}  {ev[3] if len(ev) > 3 else ""}')


if __name__ == '__main__':
    main()
