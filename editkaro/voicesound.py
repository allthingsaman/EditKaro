"""EK-047: small measurements and repairs of a voice's sound, for `myvoice` (a recording) and `say` (what the model spoke).

    prints      whose voice it is: a voice print of a stretch (the small model of whotalks.py, 26 MB: it knows voices, not words)
    above       how far the voice is above the room, in dB (as `voice` measures it)
    edges       where a stretch really starts and ends, when a word's time is a little off
    pace, pitch how fast somebody talks, and how much their voice goes up and down
    finish      a chosen try made ready for a video: trimmed, a little quicker where it drags, the tone moved gently toward the user's
                own microphone, all lines equally loud
"""
import subprocess
from pathlib import Path

import numpy as np

SR = 16000
OUT_SR = 48000
FRAME = 320                     # 20 ms at 16 kHz
SAME_VOICE = 0.55               # two stretches of 3 s or more this much alike are one voice (chosen between one voice against itself, in
#                                 many moods, and 110 other voices against it, which stay well below: 31 Dec 2026)
QUICKER = 1.15                  # a copy that drags is played at most this much faster
TONE_DB = 5.0                   # ... and its tone moved at most this much
LOUD_DB = -20.0                 # every line, while it is spoken (dBFS)
PEAK = 0.89


def decode(path, sr=SR, a=None, long=None, track=None, more=()):
    """One channel of a file (or of `long` seconds of it from a on) as numbers."""
    cmd = ['ffmpeg', '-v', 'error', *(['-ss', f'{a:.3f}'] if a is not None else []), *(['-t', f'{long:.3f}'] if long else []), '-i', str(path),
           *(['-map', f'0:a:{track}'] if track is not None else []), *more, '-vn', '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-']
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError(f'no sound could be read from {Path(path).name}')
    return np.frombuffer(r.stdout, np.float32).copy()


def loud(x, frame=FRAME):
    """The loudness of every 20 ms (dBFS)."""
    n = len(x) // frame
    return 10 * np.log10(np.mean(x[:n * frame].reshape(n, frame).astype(np.float64) ** 2, axis=1) + 1e-10) if n else np.zeros(0)


# ---------------------------------------------------------------- how clean

def above(db, words, a, b, around=12.0):
    """How far the voice is above the room between a and b (dB): the words there against the gaps up to `around` seconds beside them (of
    the whole recording when there are too few). None: nothing to compare with."""
    talk, near = np.zeros(len(db), bool), np.zeros(len(db), bool)
    for w in words:
        talk[int((w['s'] - 0.1) * 50) if w['s'] > 0.1 else 0:int((w['e'] + 0.15) * 50) + 1] = True
    said = np.zeros(len(db), bool)
    for w in words:
        if w['e'] > a and w['s'] < b:
            said[int(w['s'] * 50):int(w['e'] * 50) + 1] = True
    near[max(0, int((a - around) * 50)):int((b + around) * 50)] = True
    room = db[~talk & near] if (~talk & near).sum() >= 50 else db[~talk]
    if said.sum() < 10 or len(room) < 25:
        return None
    return round(float(np.median(db[said]) - np.median(room)), 1)


def crushed(x):
    """The share of the sound that was too loud for the microphone (three samples or more in a row at the very top)."""
    top = np.abs(x) >= 0.985
    return float((top[2:] & top[1:-1] & top[:-2]).mean()) if len(x) > 2 else 0.0


def edges(db, a, b, before, after):
    """Where the voice between a and b really starts and ends (seconds): the word's times, moved to where the sound falls away, never
    into the word before or after."""
    part = db[int(a * 50):int(b * 50) + 1]
    if not len(part):
        return a, b
    quiet = max(np.percentile(part, 95) - 35, np.percentile(db, 5) + 6)
    i, k = int(a * 50), int(b * 50)
    first, last = max(0, int(max(before, a - 0.3) * 50) + 1), min(len(db) - 1, int(min(after, b + 0.6) * 50) - 1)
    while i > first and db[i - 1] > quiet:
        i -= 1
    while k < last and (db[k] > quiet or db[min(k + 1, len(db) - 1)] > quiet):
        k += 1
    return max(0.0, before, i / 50 - 0.06), min(after, k / 50 + 0.1)


def trim(x, sr, pad=0.04):
    """The quiet before and after cut off."""
    n = sr // 50
    e = np.convolve(np.abs(x), np.ones(n) / n, 'same')
    k = np.where(e > max(e.max() * 0.02, 1e-4))[0]
    return x[max(0, k[0] - int(pad * sr)):k[-1] + int(2.2 * pad * sr)] if len(k) else x


def level(x, sr, db=LOUD_DB, peak=PEAK):
    """As loud as every other line while it is spoken; the highest peak stays below `peak`."""
    e = loud(x, sr // 50)
    if not len(e) or e.max() < -80:
        return x
    now = 10 * np.log10(np.mean(10 ** (e[e > np.percentile(e, 95) - 25] / 10)))
    return x * min(10 ** ((db - now) / 20), peak / max(1e-6, float(np.abs(x).max())))


def fades(x, sr, into=0.005, out=0.025):
    x, i, o = x.copy(), min(len(x), int(into * sr)), min(len(x), int(out * sr))
    x[:i] *= np.linspace(0, 1, i)
    x[len(x) - o:] *= np.linspace(1, 0, o)
    return x


# ---------------------------------------------------------------- whose voice

def know_voices(card=True):
    """The small model that knows voices, or None when it could not be fetched (26 MB, once). card False: on the processor (the voice model
    needs the whole card, and this one would hold a quarter of a GB of it)."""
    from . import whotalks
    if card:
        return whotalks.open_model()
    from . import card as hw, vision
    path = vision.model_file('who')
    return hw.session(path, 'who', False, vision._options) if path else None


def voice_print(x, session):
    """The voice print of a stretch (16 kHz): one direction, length 1; None when nobody talks in it."""
    from . import whotalks
    if len(x) < 1.6 * SR:                               # (one look is 1.5 s: a short word is made longer by itself)
        x = np.tile(x, int(np.ceil(1.6 * SR / max(1, len(x))))) if len(x) > SR // 2 else x
    try:
        got, _ = whotalks.voice_prints(x, session)
    except ValueError:                                  # (not one look with a voice in it)
        return None
    return middle(got) if len(got) else None


def middle(prints):
    m = np.asarray(prints, np.float32).mean(axis=0)
    return m / max(1e-9, float(np.linalg.norm(m)))


# ---------------------------------------------------------------- how somebody talks

def talk_seconds(x, sr=SR, gap=0.3):
    """How long somebody really talks in it: pauses longer than `gap` left out."""
    e = loud(x, sr // 50)
    if not len(e):
        return 0.0
    k = np.where(e > np.percentile(e, 95) - 25)[0]
    if not len(k):
        return 0.0
    d = np.diff(k)
    return (len(k) + int((d[d <= gap * 50] - 1).sum())) / 50


def pace(words, x, sr=SR):
    """Words a second while talking."""
    s = talk_seconds(x, sr)
    return round(words / s, 2) if s > 0.5 else None


def pitch(x, sr=SR, low=65, high=400):
    """The voice's height every 16 ms in Hz (nan where nothing is sung out): the sound compared with itself a moment later."""
    size, hop = 1024, 256
    if len(x) < size * 2:
        return np.zeros(0)
    f = np.lib.stride_tricks.sliding_window_view(x.astype(np.float32), size)[::hop]
    f = f - f.mean(axis=1, keepdims=True)
    e = np.sqrt((f ** 2).mean(axis=1))
    w = np.hanning(size).astype(np.float32)
    n = 2 * size
    r = np.fft.irfft(np.abs(np.fft.rfft(f * w, n)) ** 2)[:, :size]
    own = np.fft.irfft(np.abs(np.fft.rfft(w, n)) ** 2)[:size]
    r = r / np.maximum(1e-12, r[:, :1]) / np.maximum(1e-3, own / own[0])
    a, b = int(sr / high), int(sr / low)
    part = r[:, a:b]
    best = part.max(axis=1)
    peaks = (part[:, 1:-1] >= part[:, :-2]) & (part[:, 1:-1] > part[:, 2:]) & (part[:, 1:-1] > 0.9 * best[:, None])
    first = np.where(peaks.any(axis=1), peaks.argmax(axis=1) + 1, part.argmax(axis=1))      # (the first high peak: not an octave too low)
    out = sr / (a + first).astype(float)
    out[(best < 0.5) | (e < 0.1 * np.percentile(e, 95))] = np.nan
    return out


def melody(x, sr=SR):
    """(the middle height in Hz, how much it moves in half tones: the spread around it), or (None, None)."""
    f = pitch(x, sr)
    f = f[~np.isnan(f)] if len(f) else f
    if len(f) < 60:
        return None, None
    m = float(np.median(f))
    semis = 12 * np.log2(f / m)
    semis = semis[np.abs(semis) < 14]                   # (a jump of more than an octave is a mistake of the measurement)
    return round(m), round(float(np.std(semis)), 1)


# ---------------------------------------------------------------- a try made ready

def spectrum(x):
    n = len(x) // 4096
    f = np.abs(np.fft.rfft(x[:n * 4096].reshape(-1, 4096) * np.hanning(4096), axis=1)) ** 2
    return f[f.sum(1) > np.percentile(f.sum(1), 40)].mean(0)


def tone(made, real, sr=OUT_SR):
    """The filter that moves the made voice gently toward the real one's microphone: smooth, at most TONE_DB, nothing above what the model
    speaks (12 kHz)."""
    fr = np.fft.rfftfreq(4096, 1 / sr)

    def smooth(s):
        return np.array([10 * np.log10(s[(fr >= f / 1.35) & (fr <= f * 1.35)].mean() + 1e-12) for f in np.maximum(fr, 30)])
    d = smooth(spectrum(real)) - smooth(spectrum(made))
    d -= np.interp(1000, fr, d)
    d = np.clip(d, -TONE_DB, TONE_DB)
    d[fr > 9000] = np.interp(9000, fr, d)
    d[fr < 80] = -6
    ir = np.roll(np.fft.irfft(10 ** (d / 20)), 1024)[:2048] * np.hanning(2048)
    return ir


def filtered(x, ir):
    n = len(x) + len(ir) - 1
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)[1024:1024 + len(x)].astype(np.float32)


_FILTERS = {}


def quicker(path, q, sr=OUT_SR):
    """A file played q times as fast, at the same height."""
    if q <= 1.01:
        return decode(path, sr)
    if 'rubberband' not in _FILTERS:
        r = subprocess.run(['ffmpeg', '-hide_banner', '-filters'], capture_output=True, text=True, encoding='utf-8', errors='replace')
        _FILTERS['rubberband'] = ' rubberband ' in r.stdout
    how = f'rubberband=tempo={q:.3f}:transients=smooth:formant=preserved:pitchq=quality' if _FILTERS['rubberband'] else f'atempo={q:.3f}'
    return decode(path, sr, more=('-af', how))


def faster_by(words, seconds, wanted):
    """How much quicker a line has to be played to be as fast as the real voice (a little slower is fine): 1 to QUICKER."""
    if not wanted or not seconds or words < 3:
        return 1.0
    return float(np.clip(0.92 * wanted / (words / seconds), 1.0, QUICKER))
