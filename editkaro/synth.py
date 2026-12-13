"""Built-in sound effects (0.9.0), made by code: used only when no sounds folder has files (yours, EditKaro's,
ClipKaro's), so a first edit has a few simple sounds. Your own sounds always win.

One short sound per mood, plus two whooshes, written once to ~/.cache/editkaro/sounds-builtin/<mood>/:
  whoosh (2)   filtered noise sweeping up and down          attention   a bright two-tone ding
  shock        a deep boom with a falling pitch             funny       a springy "boing"
  reveal       a quick rising sparkle                       fail        a falling "wah wah"
  hype         a rising sweep                               money       a "ka-ching"
  sad          a soft low chord swelling in and out         fear        a low, uneasy hit
  click (2)    a mouse click: a crisp press, a softer release (1.7.0: the moving graphics' button presses)
They are plain and quiet next to a real sound library; put your own into sounds/<mood>/ for better ones.
"""
import numpy as np

from .common import CACHE

SR = 48000
VERSION = 2                     # 2: the click (1.7.0)


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def _env(n, attack, release, sustain=0.0):
    """An envelope: rise for `attack` s, hold, fall over the last `release` s (exponential)."""
    e = np.ones(n)
    a = max(1, int(attack * SR))
    e[:a] = np.linspace(0, 1, a)
    r = max(1, int(release * SR))
    e[-r:] *= np.exp(-np.linspace(0, 6, r))
    return e


def _lowpass(x, cut):
    """One-pole low-pass with a cutoff (Hz) that may change per sample."""
    cut = np.broadcast_to(np.asarray(cut, dtype=float), x.shape)
    k = 1 - np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += k[i] * (x[i] - acc)
        y[i] = acc
    return y


def _tone(freq, t, phase=0.0):
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(freq, t.shape)) / SR + phase)


def whoosh(seed=0, length=0.75, peak=0.45):
    rng = np.random.default_rng(seed)
    t = _t(length)
    noise = rng.standard_normal(len(t))
    sweep = 400 + 5000 * np.exp(-((t - peak * length) / (0.22 * length)) ** 2)
    x = _lowpass(noise, sweep) - _lowpass(noise, sweep * 0.25)
    env = np.exp(-((t - peak * length) / (0.2 * length)) ** 2)
    return x * env


def ding():
    t = _t(1.2)
    x = sum(a * _tone(f, t) * np.exp(-t * d) for f, a, d in ((1318.5, 1.0, 3.5), (2637, 0.4, 5), (3955, 0.15, 7)))
    x[int(0.12 * SR):] += 0.8 * sum(a * _tone(f, t[:len(t) - int(0.12 * SR)]) * np.exp(-t[:len(t) - int(0.12 * SR)] * d)
                                    for f, a, d in ((1760, 1.0, 3.5), (3520, 0.3, 6)))
    return x * _env(len(t), 0.003, 0.3)


def boom(seed=1):
    rng = np.random.default_rng(seed)
    t = _t(1.4)
    pitch = 45 + 90 * np.exp(-t * 6)
    x = _tone(pitch, t) * np.exp(-t * 2.8)
    x += 0.5 * _lowpass(rng.standard_normal(len(t)), 300) * np.exp(-t * 9)
    return x * _env(len(t), 0.004, 0.4)


def boing():
    t = _t(0.7)
    f = 260 + 120 * np.sin(2 * np.pi * 11 * t) * np.exp(-t * 4) + 80 * t
    return (_tone(f, t) + 0.3 * _tone(2 * f, t)) * np.exp(-t * 4.5) * _env(len(t), 0.005, 0.2)


def sparkle():
    out = np.zeros(int(1.0 * SR))
    for k, f in enumerate((1568, 1976, 2349, 3136, 3951)):
        t = _t(0.5)
        start = int(k * 0.07 * SR)
        x = (_tone(f, t) + 0.3 * _tone(2 * f, t)) * np.exp(-t * 9)
        out[start:start + len(x)] += x[:len(out) - start]
    return out * _env(len(out), 0.002, 0.3)


def wah_wah():
    out = []
    for f0, sec in ((392, 0.35), (370, 0.35), (349, 0.35), (330, 0.9)):
        t = _t(sec)
        vib = 1 + (0.03 * np.sin(2 * np.pi * 6 * t) if sec > 0.5 else 0)
        f = f0 * vib * (1 - 0.06 * t / sec)
        x = sum(_tone(n * f, t) / n for n in range(1, 6))
        out.append(x * _env(len(t), 0.03, 0.12 if sec < 0.5 else 0.5))
    return np.concatenate(out)


def riser(seed=2):
    rng = np.random.default_rng(seed)
    t = _t(1.6)
    f = 180 * (6.5 ** (t / t[-1]))
    x = _tone(f, t) + 0.6 * _lowpass(rng.standard_normal(len(t)), 600 + 6000 * t / t[-1])
    return x * (t / t[-1]) ** 2 * _env(len(t), 0.01, 0.05)


def ka_ching(seed=3):
    rng = np.random.default_rng(seed)
    t = _t(1.0)
    noise = rng.standard_normal(len(t)) * np.exp(-t * 30)
    x = 0.6 * (noise - _lowpass(noise, 3000))
    for start, f in ((0.08, 2093), (0.16, 2637)):
        s = int(start * SR)
        tt = t[:len(t) - s]
        x[s:] += (_tone(f, tt) + 0.4 * _tone(2.76 * f, tt)) * np.exp(-tt * 5)
    return x * _env(len(t), 0.002, 0.3)


def sad_chord():
    t = _t(2.2)
    x = sum(_tone(f, t) * a for f, a in ((220, 1.0), (261.63, 0.7), (329.63, 0.6), (110, 0.5)))
    swell = np.sin(np.pi * t / t[-1]) ** 2
    return _lowpass(x, 1800) * swell


def fear_hit(seed=4):
    rng = np.random.default_rng(seed)
    t = _t(1.8)
    x = _tone(55, t) + 0.8 * _tone(58.3, t) + 0.4 * _tone(82.4 * (1 - 0.05 * t), t)
    x += 0.3 * _lowpass(rng.standard_normal(len(t)), 900)
    return x * np.exp(-t * 1.6) * _env(len(t), 0.01, 0.6)


def click(seed=6, gap=0.075, body=1150.0):
    """A mouse click (1.7.0): a short bright tick (noise through a band around 2-6 kHz, gone in a few ms) with a small
    plastic 'body' ring, and the release `gap` s later, quieter and a little higher."""
    rng = np.random.default_rng(seed)
    t = _t(gap + 0.06)
    x = np.zeros(len(t))
    for at, amp, pitch in ((0.0, 1.0, body), (gap, 0.45, body * 1.18)):
        k = int(at * SR)
        n = len(t) - k
        tt = t[:n]
        noise = rng.standard_normal(n)
        tick = (_lowpass(noise, 6500) - _lowpass(noise, 1900)) * np.exp(-tt / 0.0012)
        ring = _tone(pitch, tt) * np.exp(-tt / 0.006) * 0.35
        x[k:] += amp * (tick + ring)
    return x * _env(len(t), 0.0002, 0.01)


SOUNDS = {'whoosh': [('whoosh-1', lambda: whoosh(0)), ('whoosh-2', lambda: whoosh(5, 0.6, 0.55))],
          'attention': [('ding', ding)], 'shock': [('boom', boom)], 'funny': [('boing', boing)],
          'reveal': [('sparkle', sparkle)], 'fail': [('wah-wah', wah_wah)], 'hype': [('riser', riser)],
          'money': [('ka-ching', ka_ching)], 'sad': [('soft-chord', sad_chord)], 'fear': [('low-hit', fear_hit)],
          'click': [('click-1', click), ('click-2', lambda: click(9, 0.068, 1260.0))]}


def folder():
    """~/.cache/editkaro/sounds-builtin/, made the first time it is needed."""
    import soundfile as sf
    root = CACHE / 'sounds-builtin'
    mark = root / f'.v{VERSION}'
    if mark.exists():
        return root
    for mood, items in SOUNDS.items():
        d = root / mood
        d.mkdir(parents=True, exist_ok=True)
        for name, make in items:
            x = np.asarray(make(), dtype=np.float64)
            x = x / (np.abs(x).max() or 1.0) * 10 ** (-3 / 20)            # peak at -3 dBFS
            sf.write(str(d / f'{name}.wav'), x.astype(np.float32), SR, subtype='PCM_16')
    mark.write_text('made by editkaro/synth.py\n', encoding='utf-8')
    return root
