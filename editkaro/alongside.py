"""Two recordings of the same moment (EK-029): your camera and your screen (a tutorial), or two cameras (a podcast).

    python run.py pair "<camera>" "<screen or second camera>"     start a project from both: lined up by their sound
      options: --name NAME   --kind tutorial|podcast   --names "Ram, Laxman" (who is in the first, who in the second)
               --same "0:42=0:12"      one moment that is in both (second 0:42 of the first is second 0:12 of the second)
               --sound first|second|both   whose sound the video plays (by itself: the better one; both when each person
                                           has a microphone of their own)   --lang ...   --no-transcribe   --force
    python run.py pair <project>                 how the two are lined up
    python run.py pair <project> --same "0:42=0:12"       ... when EditKaro could not find it by itself
    python run.py pair <project> --alone         forget the second recording: edit the first one as a normal video

    A side in several files (the camera started a new one, the screen recorder was stopped; EK-036), each in the order it was recorded:
    python run.py pair "<camera 1>" "<camera 2>" --with "<screen 1>" "<screen 2>" "<screen 3>"
    python run.py pair <project> --same "camera-2.mp4 0:42 = screen-1.mp4 10:12"      one moment for a file that found no place
    python run.py pair <project> --leave-out "screen-2.mp4"      ... or the video without it (--by-itself: nothing ran beside it, it stays)

How they are lined up: both recordings heard the same voice. Pieces of the second one are looked for in the first (how the
loudness of ten pitches goes up and down, 100 times a second), and the pieces that agree give the shift between the two and how
much one clock runs faster than the other. Then the sound itself, sample by sample, checks it at the start, in the middle and at
the end: all three must be within one picture. When they don't agree nothing is guessed: you are asked for one moment that is in
both (a clap at the start makes that easy).

The first recording (the camera) decides the cut. Every piece that stays takes the same stretch from the second one, each piece
lined up anew, so a clock that runs a little fast never adds up. project.json "together" has the numbers; `lay` puts the second
recording on tracks of its own in timeline.json ("O1", its sound "OA"), and in DaVinci Resolve they are tracks of their own too.
"""
import argparse
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import modes
from .common import die, ffmpeg, fmt_ts, load_json, own_clock, probe, project_dir, rate, rate_str, save_json, update_project

SR = 16000
HOP = 160                         # 100 looks a second
N_FFT = 512
BANDS = 10                        # pitches, 150 to 7000 Hz
WIN_S = 20.0                      # a piece looked for (shorter in a short recording, never under WIN_MIN)
WIN_MIN = 4.0
PIECES = 28                       # pieces of the second recording looked for in the first
SURE = 0.30                       # a piece found: at least this alike (0 to 1) ...
CLEAR = 1.25                      # ... and this much more than the next best place
DRIFT = 0.003                     # two clocks differ by at most this share (real ones: 0.0001 or less)
LINE_S = 0.06                     # the pieces agree when they are this close to one line
AGREE = 0.6                       # of the pieces where both recordings run, at least this share must agree
FEWEST = 3
SEARCH_S = 0.12                   # the sound itself is compared this far to both sides
FAR_DB = 6.0                      # each person's own microphone: the two differ this much more or less when the other talks
BETTER_DB = 6.0                   # the second one's sound is used when its voice stands out this much more
DUCK_DB = 12.0                    # two microphones: the one of who is quiet goes this much lower
KINDS = ('tutorial', 'podcast')
OTHER = 'o1'                      # the second recording in timeline.json "media" (EK-036: its files 'o1', 'o2' ...: `is_beside`)
ALONE = 'second'                  # EK-036: a source's "side": a stretch of the second recording where the first one was off


class NoMatch(Exception):
    """The two could not be lined up; the text says why, in plain words."""


# ---------------------------------------------------------------- the sound, small

IN_TIME = 'aresample=async=1:first_pts=0'      # sound that starts after the picture (many screen recorders) stays in its place


def decode(path, track=0, sr=SR):
    """A file's sound as mono float32 in the file's own time, or an empty array when it has none."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-map', f'0:a:{track or 0}', '-vn', '-ac', '1', '-af', IN_TIME,
                        '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def on_disk(path, track, tmp, sr=48000):
    """The same for a long recording: written to a small file and read from there as needed (an hour is 350 MB)."""
    ffmpeg('-i', path, '-map', f'0:a:{track or 0}', '-vn', '-ac', '1', '-af', IN_TIME, '-ar', str(sr), '-f', 's16le', tmp)
    return np.memmap(tmp, np.int16, 'r') if tmp.stat().st_size else np.zeros(0, np.int16)


def curves(x):
    """How the loudness of BANDS pitches goes up and down (looks x BANDS): the same for two microphones of one voice."""
    n = max(0, (len(x) - N_FFT) // HOP + 1)
    if n < 50:
        return np.zeros((0, BANDS), np.float32)
    win = np.hanning(N_FFT).astype(np.float32)
    f = np.fft.rfftfreq(N_FFT, 1 / SR)
    edges = np.geomspace(150, 7000, BANDS + 1)
    bins = [np.flatnonzero((f >= a) & (f < b)) for a, b in zip(edges, edges[1:])]
    out = np.empty((n, BANDS), np.float32)
    for k in range(0, n, 20000):
        m = min(20000, n - k)
        i = np.arange(N_FFT)[None, :] + HOP * np.arange(k, k + m)[:, None]
        p = np.abs(np.fft.rfft(x[i] * win, axis=1)) ** 2
        for b, w in enumerate(bins):
            out[k:k + m, b] = p[:, w].mean(axis=1)
    out = np.log10(out + np.percentile(out, 25, axis=0) + 1e-10)     # (the room's own hiss doesn't count)
    c = np.cumsum(np.vstack([np.zeros((1, BANDS)), out]), axis=0)
    half = 50                                                        # what changes within a second, not how loud it is
    a, b = np.maximum(0, np.arange(n) - half), np.minimum(n, np.arange(n) + half)
    out = out - ((c[b] - c[a]) / (b - a)[:, None]).astype(np.float32)
    return (out / (out.std(axis=0) + 1e-6)).astype(np.float32)


def seconds(k):
    return k * HOP / SR


class Finder:
    """Looks for pieces of a second recording in the whole first one."""

    def __init__(self, a, longest):
        self.a, self.n = a, len(a)
        self.size = 1 << int(np.ceil(np.log2(self.n + longest + 1)))
        self.fa = np.fft.rfft(a, self.size, axis=0)
        self.energy = np.concatenate([[0.0], np.cumsum((a.astype(np.float64) ** 2).sum(axis=1))])

    def find(self, w):
        """(where the piece w starts in the first recording, in looks; how alike 0-1; how much clearer than the next place)."""
        n = len(w)
        if self.n < n or n < 10:
            return None
        num = np.fft.irfft((self.fa * np.conj(np.fft.rfft(w, self.size, axis=0))).sum(axis=1), self.size)[:self.n - n + 1]
        room = self.energy[n:] - self.energy[:-n]
        s = num / (np.sqrt(np.maximum(room, 1e-3 * n)) * np.linalg.norm(w) + 1e-9)
        k = int(np.argmax(s))
        far = np.abs(np.arange(len(s)) - k) > 50
        second = float(s[far].max()) if far.any() else 0.0
        at = float(k)
        if 0 < k < len(s) - 1:                                      # between two looks
            d = s[k - 1] - 2 * s[k] + s[k + 1]
            at += 0.5 * (s[k - 1] - s[k + 1]) / d if abs(d) > 1e-9 else 0.0
        return at, float(s[k]), float(s[k]) / max(1e-3, second)


def pieces_of(b, win, count=PIECES):
    """[start]: where the pieces of the second recording start: spread over all of it, where most is heard."""
    n, step = len(b), max(1, (len(b) - win) // (count - 1) if len(b) > win else 1)
    loud = np.concatenate([[0.0], np.cumsum((b ** 2).sum(axis=1))])
    out = []
    for k in range(0, max(1, n - win + 1), step):
        lo, hi = max(0, k - step // 2), min(n - win, k + step // 2)
        best = max(range(lo, hi + 1, max(1, (hi - lo) // 8 or 1)), key=lambda j: loud[j + win] - loud[j]) if hi > lo else k
        out.append(best)
    return sorted(set(out))


def one_line(pts, tol=LINE_S):
    """(shift, speed, [the points on it]) of the line most points agree on. pts: [(second in the first, second in the second,
    weight)]; second of the second = (second of the first - shift) * speed."""
    if not pts:
        return None
    a, b, w = (np.array([p[k] for p in pts], float) for k in range(3))
    spots = sorted({round(p[1], 1) for p in pts})                    # (windows that lie on one another count once)
    spot = np.array([[round(p[1], 1) == s for s in spots] for p in pts], np.float32)
    best = None
    for i in range(len(pts)):
        far = np.flatnonzero(np.abs(a[i + 1:] - a[i]) > 30) + i + 1
        tries = np.concatenate([[1.0], (b[far] - b[i]) / (a[far] - a[i])])
        tries = tries[np.abs(tries - 1) <= DRIFT]
        near = np.abs((a - a[i]) * tries[:, None] + b[i] - b) <= tol
        many = ((near.astype(np.float32) @ spot) > 0).sum(axis=1)
        if best and many.max() < best[0][0]:
            continue
        for k in np.flatnonzero(many == many.max()):
            score = (int(many[k]), round(float(w[near[k]].sum()), 9), -abs(float(tries[k]) - 1))
            if best is None or score > best[0]:
                best = (score, near[k])
    on = [p for p, ok in zip(pts, best[1]) if ok]
    return (*fit(on), on)


def fit(pts):
    """(shift, speed) through the points: the speed only from points that are far enough apart to tell."""
    a, b = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    w = np.array([p[2] if len(p) > 2 else 1.0 for p in pts], float)
    ma, mb = np.average(a, weights=w), np.average(b, weights=w)
    var = np.average((a - ma) ** 2, weights=w)
    speed = 1.0
    if len(pts) >= 3 and np.ptp(a) >= 30:
        speed = float(np.average((a - ma) * (b - mb), weights=w) / var)
        rest = float(np.sqrt(np.average((mb + (a - ma) * speed - b) ** 2, weights=w)))
        if abs(speed - 1) * np.ptp(a) < max(0.004, 1.5 * rest):     # (no more than the measuring itself wavers)
            speed = 1.0
    return float(ma - mb / speed), speed


def exact(xa, xb, ta, tb, length=4.0, search=SEARCH_S):
    """The sound itself, sample by sample: how much later (seconds) the first recording's second ta really is than the second
    one's tb, or None when the sound doesn't tell (two very different microphones)."""
    n = int(length * SR)
    i, j = int(round(ta * SR)), int(round(tb * SR))
    m = int(search * SR)
    if i - m < 0 or j < 0 or i + n + m > len(xa) or j + n > len(xb):
        return None
    a, b = xa[i - m:i + n + m].astype(np.float64), xb[j:j + n].astype(np.float64)
    if a.std() < 1e-5 or b.std() < 1e-5:
        return None
    size = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    A, B = np.fft.rfft(a * np.hanning(len(a)), size), np.fft.rfft(b * np.hanning(len(b)), size)
    f = np.fft.rfftfreq(size, 1 / SR)
    X = A * np.conj(B)
    X = np.where((f > 120) & (f < 6000), X / (np.abs(X) ** 0.7 + 1e-12), 0)     # every pitch counts, not only the loud ones
    c = np.fft.irfft(X, size)[:2 * m + 1]
    c = np.convolve(np.abs(c), np.hanning(9) / 4, 'same')
    k = int(np.argmax(c))
    far = np.abs(np.arange(len(c)) - k) > int(0.004 * SR)
    if c[k] < 1.6 * c[far].max():
        return None
    return (k - m) / SR


# ---------------------------------------------------------------- lining up

def line_up(xa, xb, fps=25.0, same=None):
    """Lines up two sounds (16 kHz mono) -> {'shift', 'speed', 'checked': [{'where', 'at', 'off_ms'}], 'agree', 'pieces', 'how'}.
    The second recording's second = (the first one's second - shift) * speed. same: [(second of the first, second of the
    second)] he gave himself: looked for only around them. Raises NoMatch, never guesses."""
    la, lb = len(xa) / SR, len(xb) / SR
    if same:
        return by_hand(xa, xb, same, fps)
    if lb < 2 * WIN_MIN or la < 2 * WIN_MIN:
        raise NoMatch('one of them is under 8 seconds long: too short to tell')
    if float(np.abs(xb).max()) < 1e-4 or float(np.abs(xa).max()) < 1e-4:
        raise NoMatch(f"the {'second' if np.abs(xb).max() < 1e-4 else 'first'} recording is silent")
    a, b = curves(xa), curves(xb)
    win = int(min(WIN_S, max(WIN_MIN, min(la, lb) / 5)) / seconds(1))
    finder = Finder(a, win)
    found = []
    for k in pieces_of(b, win):
        got = finder.find(b[k:k + win])
        if got:
            mid = seconds(win) / 2                                  # (the middle: a clock that runs apart counts from there)
            found.append((seconds(got[0]) + mid, seconds(k) + mid, got[1], got[2]))
    good = [(x, y, s) for x, y, s, c in found if s >= SURE and c >= CLEAR]
    line = one_line(good) if len(good) >= 2 else None
    if not line or len(line[2]) < min(FEWEST, max(2, len(found))):
        raise NoMatch('no part of the second recording\'s sound was found in the first one'
                      if not good else 'the few parts that sound alike don\'t fit together')
    shift, speed, on = line
    both = [(x, y, s, c) for x, y, s, c in found if win * 0.005 <= y / speed + shift <= la - win * 0.005]     # where both run
    share = len(on) / max(1, len(both))
    jump = jumped([p for p in good if p not in on], on, len(good))
    if jump or share < AGREE:
        raise NoMatch(jump or f'only {len(on)} of {len(both)} parts agree where the second one starts')
    return finish(xa, xb, shift, speed, fps, on, len(both), 'by the sound')


def jumped(rest, on, n):
    """One recording left something out in the middle (it stopped, or dropped pictures): the parts after it agree with each
    other too, but on another place. -> the words for it, or None."""
    other = one_line(rest) if len(rest) >= FEWEST else None
    if not other or len(other[2]) < max(FEWEST, 0.1 * n):
        return None
    a0, a1 = sorted((min(p[0] for p in on), min(p[0] for p in other[2])))
    return (f'they fit together up to about {own_clock(a1)}, and after that they are {abs(other[0] - fit(on)[0]):.1f} s apart: '
            'one of them stopped for a moment. Give the part before and the part after as two videos')


def finish(xa, xb, shift, speed, fps, on, n, how):
    """The sound itself decides the last hundredths, and checks the start, the middle and the end."""
    la, lb = len(xa) / SR, len(xb) / SR
    lo, hi = max(0.0, shift), min(la, shift + lb / speed)
    if hi - lo < 2 * WIN_MIN:
        raise NoMatch('the two run together for less than 8 seconds')

    def off(at):
        """How far the line is off at the first one's second `at`: the median of three looks near it, or None."""
        got = []
        for d in (0.0, 3.0, 6.0, 9.0, 12.0):
            ta = at + d if at < (lo + hi) / 2 else at - d - 4.2
            x = exact(xa, xb, ta, (ta - shift) * speed) if lo + SEARCH_S < ta < hi - 4.3 - SEARCH_S else None
            if x is not None:
                got.append((ta, x))
            if len(got) == 3:
                break
        return (float(np.median([t for t, _ in got])), float(np.median([x for _, x in got]))) if got else None
    count = int(min(24, max(5, (hi - lo) / 30)))
    looks = [o for k in range(count) if (o := off(lo + 0.3 + (hi - lo - 5.0) * k / (count - 1)))]
    if len(looks) >= 3:                                             # the line again, from the sound itself
        mid = float(np.median([x for _, x in looks]))
        pts = [(t + x, (t - shift) * speed, 1.0) for t, x in looks if abs(x - mid) < 0.05]
        if len(pts) >= max(3, 0.6 * len(looks)):
            shift, speed = fit(pts)
            how += ', to the sample'
    checked, limit = [], 1.0 / float(fps)
    for name, at in (('start', lo + 0.3), ('middle', (lo + hi) / 2 - 2), ('end', hi - 0.5)):
        got = off(at)
        if got:
            checked.append({'where': name, 'at': round(got[0], 2), 'off_ms': round(got[1] * 1000, 1)})
            continue
        near = [p for p in on if abs(p[0] - at) < max(60.0, (hi - lo) / 4)]     # the microphones are too different for that:
        if near:                                                                # the loudness curves tell it to 10 ms
            p = min(near, key=lambda p: abs(p[0] - at))
            checked.append({'where': name, 'at': round(p[0], 2), 'off_ms': round((p[0] - shift - p[1] / speed) * 1000, 1)})
    if not checked:
        raise NoMatch('nothing is said in both that would show it')
    bad = [c for c in checked if abs(c['off_ms']) > limit * 1000]
    if bad:
        raise NoMatch(f"at the {bad[0]['where']} ({own_clock(bad[0]['at'])}) they are {abs(bad[0]['off_ms']) / 1000:.2f} s apart, "
                      'more than one picture')
    return {'shift': round(shift, 5), 'speed': round(speed, 8), 'checked': checked, 'agree': len(on), 'pieces': n, 'how': how}


def by_hand(xa, xb, same, fps):
    """He gave a moment that is in both (or two, far apart). With sound in both, the sound makes it exact; without, his word counts."""
    shift, speed = fit([(a, b, 1.0) for a, b in same])
    if len(same) >= 2 and abs(same[-1][0] - same[0][0]) > 30:
        speed = (same[-1][1] - same[0][1]) / (same[-1][0] - same[0][0])
        shift = same[0][0] - same[0][1] / speed
        if abs(speed - 1) > DRIFT:
            raise NoMatch('the two moments you gave are not the same distance apart in both recordings: check them')
    said = {'shift': round(shift, 5), 'speed': round(speed, 8), 'checked': [], 'agree': 0, 'pieces': 0, 'how': 'by the moment you gave'}
    if len(xa) < SR * 8 or len(xb) < SR * 8 or np.abs(xa).max() < 1e-4 or np.abs(xb).max() < 1e-4:
        return said
    a, b = curves(xa), curves(xb)
    win, pts = int(8.0 / seconds(1)), []
    for k in pieces_of(b, win):                                     # around his moment only: 1.5 s to both sides
        ta = seconds(k) / speed + shift
        lo = int((ta - 1.5) / seconds(1))
        if lo < 0 or lo + win + 300 > len(a):
            continue
        got = Finder(a[lo:lo + win + 300], win).find(b[k:k + win])
        if got and got[1] >= SURE:
            pts.append((seconds(got[0] + lo) + 4.0, seconds(k) + 4.0, got[1]))
    line = one_line(pts) if len(pts) >= FEWEST else None
    if not line or len(line[2]) < max(FEWEST, AGREE * len(pts)):
        return said
    try:
        return finish(xa, xb, line[0], line[1], fps, line[2], len(pts), 'by the moment you gave, then by the sound')
    except NoMatch:
        return said


def pair_words(got):
    """How the two are lined up, in one or two plain lines."""
    s = got['shift']
    L = [f"the second recording starts {abs(s):.2f} s {'after' if s >= 0 else 'before'} the first one ({got['how']}"
         + (f"; {got['agree']} of {got['pieces']} parts agree)" if got.get('pieces') else ')')]
    d = got['speed'] - 1
    if abs(d) > 1e-7:
        L.append(f"its clock runs {'fast' if d > 0 else 'slow'} by {abs(d) * 3600:.2f} s in an hour: put right at every cut")
    if got['checked']:
        L.append('checked: ' + ', '.join(f"{c['where']} ({own_clock(c['at'])}) {abs(c['off_ms']):.0f} ms off" for c in got['checked'])
                 + ' (one picture is 17 to 40 ms)')
    return L


# ---------------------------------------------------------------- whose sound

def levels(x, step=0.05):
    """The loudness (dB) of every 0.05 s."""
    n = int(step * SR)
    x = x[:len(x) // n * n].reshape(-1, n)
    return 10 * np.log10(np.mean(x ** 2, axis=1) + 1e-10)


def stands_out(db):
    """How far the voice is above the room, in dB."""
    return float(np.percentile(db, 90) - np.percentile(db, 10)) if len(db) else 0.0


def in_time(x, got, start, n, sr=SR):
    """The second recording's sound at the first one's times: n samples from the first one's sample `start` (silence where the
    second one doesn't run). x: its samples (float, or 16-bit whole numbers from a file)."""
    speed = float(got['speed'])
    whole = 1 / 32768 if x.dtype == np.int16 else 1.0
    out = np.zeros(n, np.float32)
    for k in range(0, n, 1 << 18):
        m = min(1 << 18, n - k)
        p = (np.arange(start + k, start + k + m) / sr - got['shift']) * speed * sr
        same = abs(speed - 1) < 1e-9                                # (the same clock: its samples as they are)
        i = np.round(p).astype(np.int64) if same else np.floor(p).astype(np.int64)
        ok = (i >= 8) & (i < len(x) - 9)
        if not ok.any():
            continue
        lo = int(i[ok].min()) - 8
        near = np.asarray(x[lo:int(i[ok].max()) + 10], np.float32) * whole
        i = i[ok] - lo
        if same:
            out[k:k + m][ok] = near[i]
            continue
        f = (p[ok] - np.floor(p[ok])).astype(np.float32)            # between two samples: the curve through the six around it
        d = [f - j for j in range(-2, 4)]
        y = np.zeros(len(f), np.float32)
        for j, over in enumerate((-120, 24, -12, 12, -24, 120)):
            h = np.float32(1 / over)
            for q in range(6):
                if q != j:
                    h = h * d[q]
            y += near[i + j - 2] * h
        out[k:k + m][ok] = y
    return out


def microphones(xa, xb, got):
    """How the two sounds differ: {'apart_db': how much it swings between who is louder, 'first_db', 'second_db': how far each
    voice stands out}. Each person with a microphone of their own swings by 10 dB and more."""
    a, b = levels(xa), levels(xb)
    at = np.round(((np.arange(len(a)) + 0.5) * 0.05 - got['shift']) * got['speed'] / 0.05 - 0.5).astype(int)
    ok = (at >= 0) & (at < len(b))                                  # (where the second one runs)
    return two_levels(a[ok], b[at[ok]])


def two_levels(a, b):
    """The same from the loudness of both at the same moments."""
    if len(a) < 100:
        return {'apart_db': 0.0, 'first_db': 0.0, 'second_db': 0.0}
    talk = (a > np.percentile(a, 90) - 25) & (a > np.percentile(a, 10) + 6) | \
           (b > np.percentile(b, 90) - 25) & (b > np.percentile(b, 10) + 6)
    d = np.convolve(a - b, np.ones(8) / 8, 'same')[talk]
    swing = float(np.percentile(d, 85) - np.percentile(d, 15)) if len(d) > 50 else 0.0
    return {'apart_db': round(swing, 1), 'first_db': round(stands_out(a), 1), 'second_db': round(stands_out(b), 1)}


def make_voice(pdir, main, other, got, whose):
    """alongside/together.wav: the sound of the video (48 kHz, as long as the first file, in its time), when it isn't simply the
    first recording's own. Two microphones become one voice track: whoever talks is heard from their own, the other one is
    DUCK_DB lower meanwhile. -> its path or None."""
    import soundfile as sf
    path = Path(pdir) / 'alongside' / 'together.wav'
    if whose == 'first':
        path.unlink(missing_ok=True)
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    sr, step, piece = 48000, 960, 48000 * 60                        # (a minute at a time: hours fit in the memory)
    n = int(round(float(main.get('file_duration') or main['duration']) * sr))
    tb = path.with_name('second.pcm')
    ta = path.with_name('first.pcm')
    xb = on_disk(other['path'], other.get('mic_track'), tb)
    xa = on_disk(main['path'], main.get('mic_track'), ta) if whose == 'both' else None

    def first(k, m):
        x = np.zeros(m, np.float32)
        y = np.asarray(xa[k:k + m], np.float32) / 32768
        x[:len(y)] = y
        return x
    try:
        even, w = 0.0, None
        if whose == 'both':
            e = [[], []]
            for k in range(0, n, piece):
                m = min(piece, n - k) // step * step
                for v, x in zip(e, (first(k, m), in_time(xb, got, k, m, sr))):
                    v.append(10 * np.log10(np.mean(x.reshape(-1, step) ** 2, axis=1) + 1e-9))
            e = [np.concatenate(v) for v in e]
            even = float(np.clip(np.percentile(e[0], 95) - np.percentile(e[1], 95), -12, 12))     # as loud as each other
            curve = np.hanning(17) / np.hanning(17).sum()
            w = 1 / (1 + np.exp(-np.convolve(e[0] - e[1] - even, curve, 'same') / 1.5))           # 1: the first one talks
        tmp = path.with_name('together.tmp.wav')
        with sf.SoundFile(str(tmp), 'w', samplerate=sr, channels=1, subtype='PCM_16') as out:
            for k in range(0, n, piece):
                m = min(piece, n - k)
                x = in_time(xb, got, k, m, sr)
                if w is not None:
                    g = np.interp(np.arange(k, k + m) / step - 0.5, np.arange(len(w)), w)
                    x = first(k, m) * 10 ** (-DUCK_DB * (1 - g) / 20) + x * 10 ** ((even - DUCK_DB * g) / 20)
                out.write(np.clip(x, -1.0, 1.0))
        tmp.replace(path)
    finally:
        del xa, xb
        for t in (ta, tb):
            t.unlink(missing_ok=True)
    return str(path.resolve())


# ---------------------------------------------------------------- the project

def about(path):
    """What EditKaro keeps about the second file (as ingest.describe; a screen recording may have no sound at all)."""
    from .ingest import describe, timeline_rate, vfr_check
    info = probe(path)
    if not info.get('width'):
        die(f'{Path(path).name} has no picture. The second recording must be a video.')
    if info['audio']:
        return describe(path)
    vfr, why = vfr_check(path, info)
    return {'path': str(Path(path).resolve()), 'name': Path(path).name, 'duration': round(info['duration'], 3), 'width': info['width'],
            'height': info['height'], 'fps': rate_str(timeline_rate(info, vfr)), 'vfr': vfr, 'vfr_check': why, 'audio_tracks': 0,
            'codec': info.get('codec'), 'size': Path(path).stat().st_size}


def steady(pdir, other, no=''):
    """A recording whose pictures come at uneven times (many screen recorders, every phone): DaVinci Resolve drifts on it, so a
    copy with an even beat is made once, on the graphics card where there is one. -> the source with "path" on the copy. no: "-2" for the
    second file of several (EK-036)."""
    if not other.get('vfr'):
        return other
    from . import card
    out = Path(pdir) / 'alongside' / f'second-even{no}.mp4'
    if not (out.is_file() and other.get('copy_of')):
        print(f"-> {other['name']}: its pictures come at uneven times (usual for screen recorders and phones): making an even copy, "
              'so nothing drifts in DaVinci Resolve ...', flush=True)
        out.parent.mkdir(parents=True, exist_ok=True)
        fps = rate(other['fps'])
        tmp = out.with_name(f'second-even{no}.tmp.mp4')
        ffmpeg('-i', other['path'], '-map', '0:v:0', '-map', '0:a?', '-vf', f'fps={fps.numerator}/{fps.denominator},format=yuv420p',
               *card.x264_or_card('second-even', other['height'], 17), '-c:a', 'aac', '-b:a', '192k', '-video_track_timescale', '90000', tmp)
        tmp.replace(out)
    return {**other, 'copy_of': other.get('copy_of') or other['path'], 'path': str(out.resolve()), 'vfr': False}


def looks_like(path, duration, n=8):
    """'face' | 'screen' | '' of a recording: a big enough face in most of n pictures; or hardly a picture point that moves
    between two pictures, and no face."""
    from .gamecam import pictures
    try:
        from .vision import faces
        got = pictures(path, duration, n)
        seen = sum(1 for img in got if any(f[2] >= 0.1 for f in faces(img)))
    except Exception:
        return ''
    if len(got) and seen >= 0.5 * len(got):
        return 'face'
    return 'screen' if len(got) and not seen else ''


def kind_of(first, second):
    """(kind, swap?) from what the two look like. Not clear: a tutorial, in the order they were given."""
    if first == 'face' and second == 'face':
        return 'podcast', False
    return 'tutorial', first == 'screen' and second == 'face'


def moments(text):
    """"0:42=0:12" or "0:42=0:12, 10:00=9:30" -> [(42.0, 12.0), ...]"""
    from .edits import parse_time
    out = []
    for bit in str(text or '').replace(';', ',').split(','):
        if not bit.strip():
            continue
        a, sep, b = bit.partition('=')
        if not sep:
            die(f'--same "{bit.strip()}": write it as "0:42=0:12" (the moment in the first recording = in the second)')
        out.append((parse_time(a.strip()), parse_time(b.strip())))
    return sorted(out)


ASK = ('Tell me one moment that is in both, for example the clap, or the first word:\n'
       '     python run.py pair {name} --same "0:42=0:12"     (0:42 in {a} is 0:12 in {b})\n'
       '   Next time: clap once at the start, and let the screen recorder record the microphone too.')


def together(pdir):
    """project.json's "together" (lined up), or None for every other project."""
    pj = pdir if isinstance(pdir, dict) else load_json(Path(pdir) / 'project.json', {}) or {}
    t = pj.get('together')
    return t if isinstance(t, dict) and (t.get('shift') is not None or t.get('map')) else None


def join(pdir, second=None, same=None, sound=None, kind=None, names=None, quiet=False):
    """Lines the project's recording up with `second` (or the one it has) and keeps it in project.json. Exits with a question
    when it can't be done for sure."""
    pj = load_json(Path(pdir) / 'project.json') or die('no such project')
    if len({s['path'] for s in pj['sources']}) > 1:
        die('this project has several files. Start with all of them: python run.py pair "<camera 1>" "<camera 2>" --with "<screen 1>" "<screen 2>"')
    main = pj['sources'][0]
    before = pj.get('together') or {}
    other = about(second) if second else before.get('second')
    if not other:
        die('this project has one recording. Start with both: python run.py pair "<camera>" "<screen or second camera>"')
    kind = kind or before.get('kind') or 'tutorial'
    fps = rate(pj['fps'])
    if not quiet:
        print(f"-> lining up {other['name']} with {main['name']} by their sound ...", flush=True)
    xa = decode(main['path'], main.get('mic_track'))
    xb = decode(other['path'], other.get('mic_track')) if other.get('audio_tracks') else np.zeros(0, np.float32)
    base = {'kind': kind, 'second': other, 'names': names or before.get('names')}
    got = why = None
    try:
        if not len(xb) and not same:
            raise NoMatch(f"{other['name']} has no sound, so there is nothing to compare")
        got = line_up(xa, xb, float(fps), same)
    except NoMatch as e:
        why = str(e)
    if len(xb):                                                     # EK-036: a pause inside one of the two
        from . import inparts
        pair, odd = inparts.paused(xa, xb, fps, same, got)
        if pair:
            del xa, xb
            return {'listen': inparts.from_two(pdir, main, other, pair, {'kind': kind, 'names': base['names'], 'sound': sound, 'same': same})}
        if odd and got:
            print(f'   ! {odd}: python run.py pair {Path(pdir).name} --same "1:50=1:38"')
        why = odd or why
    if not got:
        update_project(pdir, {'together': base, 'genre': kind, 'gaming': False})
        print(f"\n!! I could not line up {main['name']} and {other['name']}: {why}.\n   Nothing is guessed. "
              + ASK.format(name=Path(pdir).name, a=main['name'], b=other['name']))
        raise SystemExit(2)
    for ln in pair_words(got):
        print('   ' + ln)
    mics, whose = {}, 'first'
    if len(xb):
        mics = microphones(xa, xb, got)
        whose = 'both' if kind == 'podcast' and mics['apart_db'] >= FAR_DB else \
            'second' if mics['second_db'] >= mics['first_db'] + BETTER_DB else 'first'
    whose = sound or whose
    if whose != 'first' and not len(xb):
        die(f"{other['name']} has no sound: --sound first")
    voice = make_voice(pdir, main, other, got, whose)
    say = {'first': f"the first recording's ({main['name']})", 'second': f"the second recording's ({other['name']}): the voice is clearer there",
           'both': 'both microphones, each person from their own'}[whose]
    print(f'   the sound of the video: {say}' + ('' if sound else ' (--sound first|second|both to change it)'))
    if whose == 'second' and len(xa):
        mute = unheard(xa, len(xb) / SR, got)
        if mute:
            print('   ! ' + ' and '.join(f'{own_clock(a)}-{own_clock(b)}' for a, b in mute) + f": {other['name']} was not running there, but somebody talks in "
                  f"{main['name']}. The video has no sound there; with --sound first it has")
    other = steady(pdir, other)
    changes = {'together': {**base, **got, 'second': other, 'sound': whose, 'mics': mics}, 'genre': kind, 'gaming': False,
               'sources': [{**{k: v for k, v in s.items() if k != 'sound'}, **({'sound': voice} if voice else {})} for s in pj['sources']]}
    if kind == 'tutorial' and pj['width'] < pj['height'] and other['width'] > other['height']:
        changes.update(width=other['width'], height=other['height'])      # (a phone held upright beside a wide screen)
    update_project(pdir, changes)
    from .ingest import write_audio16k
    write_audio16k(changes['sources'], Path(pdir) / 'audio16k.wav')
    return got


def unheard(xa, lb, got):
    """[(from, to)] of the first recording before the second one started and after it stopped, where somebody talks for a second or more."""
    from .lineup import Ear
    ear, out = Ear(xa), []
    for a, b in ((0.0, got['shift']), (first_at(got, lb), ear.s)):
        if b - a >= 1.0 and not ear.silent and ear.talk(a, b) * (b - a) >= 1.0:
            out.append((max(0.0, a), b))
    return out


def alone(pdir):
    """The first recording as a normal video again."""
    from .ingest import write_audio16k
    pj = load_json(Path(pdir) / 'project.json') or {}
    if not pj.get('together'):
        print('-> this project has one recording already')
        return
    if pj['together'].get('firsts'):                                # EK-036: in parts
        from . import inparts
        new = inparts.forget(pdir)
        print('-> the second recording is forgotten (its files stay where they are). Next: python run.py '
              + (f'transcribe {Path(pdir).name}' if new else f'cut {Path(pdir).name}'))
        return
    src = [{k: v for k, v in s.items() if k != 'sound'} for s in pj['sources']]
    pj.pop('together')
    pj.pop('genre', None)
    save_json(Path(pdir) / 'project.json', {**pj, 'sources': src})
    write_audio16k(src, Path(pdir) / 'audio16k.wav')
    print(f'-> the second recording is forgotten (its file stays where it is). Next: python run.py cut {Path(pdir).name}')


# ---------------------------------------------------------------- on the timeline

def on(timeline):
    """The timeline's own note of the two recordings, or None for every other video."""
    return (timeline or {}).get('together')


def more_lanes(timeline, kind, rows):
    """export.lanes: the second recording's tracks, right above yours. rows: [(track in timeline.json, name in Resolve)]."""
    tog = on(timeline)
    if not tog:
        return rows
    a, b = (tog.get('names') or ['camera 1', 'camera 2'])[:2]
    if kind == 'audio':
        return [rows[0], ('OA', f'Sound of {b} (off)'), *rows[1:]]
    first = 'Your camera' if tog['kind'] == 'tutorial' else a
    return [('V1', first), ('O1', 'Your screen' if tog['kind'] == 'tutorial' else b),
            ('O2', 'You, in the corner' if tog['kind'] == 'tutorial' else f'{a}, side by side'), *rows[1:]]


def resolve_tracks(timeline):
    """The numbers ("V2", "A2" ...) the second recording's tracks have in DaVinci Resolve."""
    if not on(timeline):
        return set()
    from .export import lanes
    return {('V' if kind == 'video' else 'A') + str(k) for kind in ('video', 'audio') for tr, k, _ in lanes(timeline, kind)
            if tr in ('O1', 'O2', 'OA')}


def second_at(tog, t):
    """The second recording's second at the first file's second t (tog: project.json "together", or one stretch of its "map")."""
    return (float(t) - float(tog['shift'])) * float(tog['speed'])


def first_at(tog, t):
    return float(t) / float(tog['speed']) + float(tog['shift'])


# EK-036: a recording may be several files. "map": the stretches where both run, each with its own shift and speed: {'first': a file of the
# first side, 'second': a file of the second side (both counted from 0), 'from', 'to' (seconds in the first's own file), 'shift', 'speed'}.
# It speaks of files, not of parts, so a passage moved elsewhere (`move`) keeps its place. One file each: no "map", one shift for all of it.

def seconds_of(tog):
    """Every file of the second recording."""
    return tog.get('seconds') or [tog['second']]


def firsts_of(tog):
    """Every file of the first recording, in the order they were made; [] when it is one."""
    return tog.get('firsts') or []


def beside(k):
    """The name of the second recording's file k in timeline.json "media"."""
    return f'o{k + 1}'


def is_beside(media):
    return (media or {}).get('kind') == 'beside'


def stretches(tog, path=None):
    """The stretches where both run, of one file (path) of the first side or of all. A stretch of the second recording alone (its file is
    on V1 there) runs beside itself, so what is blurred or closer on it is so there too."""
    if tog.get('map') is None:
        return [{'first': 0, 'second': 0, 'from': None, 'to': None, 'shift': float(tog['shift']), 'speed': float(tog['speed'])}]
    rows = sorted(tog['map'], key=lambda s: (s['first'], s['from']))
    if path is None:
        return rows
    k = file_no(firsts_of(tog), path)
    if k is not None:
        return [s for s in rows if s['first'] == k]
    k = file_no(seconds_of(tog), path)
    return [] if k is None else [{'first': None, 'second': k, 'from': 0.0, 'to': float(seconds_of(tog)[k]['duration']), 'shift': 0.0, 'speed': 1.0}]


def no_camera(media):
    """A stretch on V1 where the first recording was off: the picture is the second one's (EK-036), so there is no face to centre, no room to
    blur and no hands to read there."""
    return (media or {}).get('side') == ALONE


def file_no(files, path):
    return next((k for k, s in enumerate(files) if path in (s['path'], s.get('copy_of'))), None)


def where(tog, path, t):
    """(file of the second recording, its second) at second t of a file of the first one; None where it wasn't running."""
    for s in stretches(tog, path):
        b = second_at(s, t)
        if (s['from'] is None or s['from'] - 1e-6 <= t <= s['to'] + 1e-6) and 0 <= b <= float(seconds_of(tog)[s['second']]['duration']) + 1e-6:
            return s['second'], b
    return None


def back(tog, k, b):
    """(file of the first recording, its second) at second b of the second one's file k; None where the first one wasn't running."""
    for s in stretches(tog):
        t = first_at(s, b)
        if s['second'] == k and (t >= 0 if s['from'] is None else s['from'] - 1e-6 <= t <= s['to'] + 1e-6):
            return s['first'], t
    return None


def zeros(files, start=0.0):
    """[second]: where each file starts when all of one side are counted through, one after another (on whole pairs of seconds: the
    pictures of `screenlook` and `whotalks` stay in step). One file: 0, its own seconds."""
    out, at = [], start
    for s in files:
        out.append(at)
        at += 2.0 * int(np.ceil(float(s.get('file_duration') or s['duration']) / 2.0 - 1e-6))
    return out


def zero_of(tog, path):
    """Where a file's second 0 is on the count that `views.json`, `whotalks` and `twoviews` use: all files of the first side through, then
    those of the second one (for the stretches where only it runs). A pair of two files: its own seconds."""
    firsts, seconds = firsts_of(tog), seconds_of(tog)
    k = file_no(firsts, path)
    if tog.get('map') is None:
        return 0.0
    if k is not None:
        return zeros(firsts)[k]
    k = file_no(seconds, path)
    return 0.0 if k is None else zeros([*firsts, *seconds])[len(firsts) + k]


def _on_count(pj):
    """[(from, to in recording time, what to add)]: the parts of the project on that count; a stretch of the second one alone is not on it.
    None: the count is the recording's own time (one file for each side, nothing moved)."""
    tog, out = pj['together'], []
    for s in pj['sources']:
        if s.get('side') != ALONE:
            out.append((float(s['offset']), float(s['offset']) + float(s['duration']), zero_of(tog, s['path']) + float(s.get('in') or 0.0) - float(s['offset'])))
    return None if len(pj['sources']) == 1 and out and out[0][2] == 0 else out


def counted(pj, rows):
    """Words, laughs ... ({'s', 'e'} in recording time) on the count of the first recording's files (`zero_of`), in order."""
    parts = _on_count(pj)
    if parts is None:
        return rows
    out = [{**r, 's': r['s'] + d, 'e': r['e'] + d} for r in rows for a, b, d in parts if a <= (r['s'] + r['e']) / 2 < b]
    return sorted(out, key=lambda r: r['s'])


def sound_counted(pj, x, sr, n):
    """The recording's sound (audio16k.wav) on that count: n samples."""
    parts = _on_count(pj)
    if parts is None:
        return x
    out = np.zeros(n, np.float32)
    for a, b, d in parts:
        i, j = int(round(a * sr)), int(round((a + d) * sr))
        bit = x[i:int(round(b * sr))][:max(0, n - j)]
        out[j:j + len(bit)] = bit
    return out


def twins(timeline, tog, cuts=()):
    """The second recording's clips: for every clip of V1 the same stretch of it, lined up anew; cut also at `cuts` (timeline
    frames), and where a clock that runs apart would be half a picture off within one long clip."""
    fps = rate(timeline['fps'])
    files, out = seconds_of(tog), []
    own_zero = zeros(files)
    for k, it in enumerate(timeline['tracks']['V1']):
        a, b = it['rec_f'], it['rec_f'] + it['len_f']
        for row, lo, hi, tight in _runs_there(stretches(tog, (timeline['media'].get(it['media']) or {}).get('path')), it, fps):
            total = float(files[row['second']]['duration'])
            own = float((hi - lo) / fps) * abs(float(row['speed']) - 1) * float(fps) * 2      # half pictures it runs apart
            n = int(own) + 1
            edges = sorted({lo, hi} | {c for c in cuts if lo < c < hi} | {lo + (hi - lo) * j // n for j in range(1, n)})
            for x, y in zip(edges, edges[1:]):
                s0 = second_at(row, float(it['src_in']) + float(Fraction(x - a) / fps))
                s1 = s0 + float(Fraction(y - x) / fps)
                if tight:                                       # (it goes straight on in the next file: at most half a picture off there)
                    s0 = min(max(0.0, s0), max(0.0, total - float(Fraction(y - x) / fps)))
                    s1 = s0 + float(Fraction(y - x) / fps)
                x0 = x
                if s0 < 0:                                              # it had not started yet
                    x += int(np.ceil(-s0 * float(fps) - 1e-6))
                if s1 > total:
                    y -= int(np.ceil((s1 - total) * float(fps) - 1e-6))
                if y - x < 1:
                    continue
                s0 = s0 if x == x0 else max(0.0, second_at(row, float(it['src_in']) + float(Fraction(x - a) / fps)))
                s0 = max(0.0, s0)
                out.append({'media': beside(row['second']), 'src_in': round(s0, 6), 'src_out': round(s0 + float(Fraction(y - x) / fps), 6),
                            'rec_f': x, 'len_f': y - x, 'rec_in': round(float(Fraction(x) / fps), 6), 'of': k})
                if own_zero[row['second']]:
                    out[-1]['zero'] = own_zero[row['second']]
    return out


def _runs_there(rows, it, fps):
    """[(stretch, first frame, last + 1, goes straight on)]: where the second recording runs under one clip of V1. Two of its files with less
    than a picture between them meet on one frame, so nothing flashes there."""
    a, b, out = it['rec_f'], it['rec_f'] + it['len_f'], []
    if rows and rows[0]['from'] is None:
        return [(rows[0], a, b, False)]
    at = [((float(s['from']) - float(it['src_in'])) * float(fps), (float(s['to']) - float(it['src_in'])) * float(fps)) for s in rows]
    for k, (s, (x, y)) in enumerate(zip(rows, at)):
        lo, hi = a + int(np.ceil(x - 1e-3)), a + int(np.floor(y + 1e-3))
        before, after = k and x - at[k - 1][1] <= 1.0, k + 1 < len(at) and at[k + 1][0] - y <= 1.0
        if before:
            lo = a + int(round((x + at[k - 1][1]) / 2))
        if after:
            hi = a + int(round((y + at[k + 1][0]) / 2))
        lo, hi = max(a, lo), min(b, hi)
        if hi > lo:
            out.append((s, lo, hi, bool(before or after)))
    return out


def media_of(tog, k=0):
    s = seconds_of(tog)[k]
    zero = zeros(seconds_of(tog))[k]
    return {'path': s['path'], 'kind': 'beside', 'fps': s['fps'], 'duration': s['duration'], 'width': s['width'], 'height': s['height'],
            'edit_copy': None, 'audio_tracks': s.get('audio_tracks', 0), **({'zero': zero} if zero else {})}


def lay(pdir, project, timeline, quiet=True):
    """`cut`'s call: the second recording on its own tracks, in time with every piece."""
    tog = together(project)
    for k in ('O1', 'O2', 'OA'):
        timeline['tracks'].pop(k, None)
    timeline.pop('together', None)
    if not tog:
        return timeline
    for mid in [k for k, m in timeline['media'].items() if is_beside(m)]:
        timeline['media'].pop(mid)
    sources = project['sources']
    for m in timeline['media'].values():
        if m.get('kind') != 'raw':
            continue
        k = int(m.get('part') or 0)
        src = sources[k if k < len(sources) else 0]
        if src.get('sound'):
            m['sound'] = src['sound']                               # (whose sound the video plays: voice.sound_of)
        if src.get('side'):
            m['side'] = src['side']                                 # (EK-036: the second recording itself, the first one was off)
        zero = zero_of(tog, m['path'])
        if zero:
            m['zero'] = zero
    for k in range(len(seconds_of(tog))):
        timeline['media'][beside(k)] = media_of(tog, k)
    timeline['together'] = {'kind': tog['kind'], 'names': names_of(tog), 'views': []}
    for o in tog.get('open') or [] if not quiet else ():
        gone = 'is not in this edit' if o['side'] == 'second' else 'has nothing beside it in this edit'
        print(f"   ! {o['name']} {gone}: it has no place yet (python run.py pair {Path(pdir).name})")
    timeline['tracks']['O1'] = [{**it, 'enabled': False} for it in twins(timeline, tog)]
    heard = [dict(it) for it in timeline['tracks']['O1'] if timeline['media'][it['media']]['audio_tracks']]
    if heard:
        timeline['tracks']['OA'] = heard
    from .twoviews import lay as views
    return views(pdir, project, timeline, quiet)


def names_of(tog):
    """[the first recording's name, the second's] as he reads them."""
    if tog['kind'] == 'tutorial':
        return ['your camera', 'your screen']
    n = [str(x).strip() for x in tog.get('names') or [] if str(x).strip()]
    return n if len(n) == 2 else ['camera 1', 'camera 2']


# ---------------------------------------------------------------- the command

def show(pdir):
    pj = load_json(Path(pdir) / 'project.json') or die('no such project')
    tog = together(pj)
    if (pj.get('together') or {}).get('firsts'):                    # EK-036: in parts
        from . import inparts
        return inparts.show(pdir, pj['together'])
    if not tog:
        t = pj.get('together')
        if not t:
            die(f'{Path(pdir).name} has one recording. Two at once: python run.py pair "<camera>" "<screen or second camera>"')
        print(f"-> {t['second']['name']} is not lined up yet. " + ASK.format(name=Path(pdir).name, a=pj['sources'][0]['name'], b=t['second']['name']))
        return
    print(f"-> {Path(pdir).name}: a {tog['kind']}, {pj['sources'][0]['name']} and {tog['second']['name']}")
    for ln in pair_words(tog):
        print('   ' + ln)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', nargs='+', help='the two recordings (the camera first), or a project')
    ap.add_argument('--with', dest='beside', nargs='+', metavar='FILE', help='the files of the second recording, when a side comes in parts')
    ap.add_argument('--leave-out', action='append', metavar='FILE', help='a project in parts: the video without this file')
    ap.add_argument('--by-itself', action='append', metavar='FILE', help='a project in parts: nothing ran beside this file, and it stays')
    ap.add_argument('--keep', action='append', metavar='"FILE 3:12"', help='a stretch of the second recording without the camera, left out: keep it')
    ap.add_argument('--name')
    ap.add_argument('--kind', choices=KINDS)
    ap.add_argument('--names', help='who is in the first recording and who in the second: "Ram, Laxman"')
    ap.add_argument('--same', help='one moment that is in both: "0:42=0:12" (first = second)')
    ap.add_argument('--sound', choices=('first', 'second', 'both'))
    ap.add_argument('--alone', action='store_true', help='forget the second recording')
    ap.add_argument('--lang')
    ap.add_argument('--no-transcribe', action='store_true')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    names = [n.strip() for n in a.names.split(',')] if a.names else None
    if names and len(names) != 2:
        die('--names: two names with a comma between them, the first recording\'s person first')
    from .common import clock
    if len(a.what) == 1 and not a.beside:
        pdir = project_dir(a.what[0])
        clock(project=str(pdir.resolve()))
        if a.alone:
            return alone(pdir)
        if not (a.same or a.sound or a.names or a.kind or a.leave_out or a.by_itself or a.keep):
            return show(pdir)
        before = load_json(pdir / 'project.json', {}) or {}
        if (before.get('together') or {}).get('firsts'):            # EK-036: in parts
            from . import inparts
            return go_on(pdir, a, inparts.again(pdir, a, names) or not (pdir / 'transcript' / 'words.json').exists())
        if a.leave_out or a.by_itself or a.keep:
            die('this project has one file for each side: --alone forgets the second one')
        whose = ((before.get('together') or {}).get('sound'), (before['sources'][0].get('sound')))
        got = join(pdir, None, moments(a.same) or hand_from(before), a.sound, a.kind, names)
        after = load_json(pdir / 'project.json', {})
        heard = (pdir / 'transcript' / 'words.json').exists() and whose == (after['together'].get('sound'), after['sources'][0].get('sound')) \
            and not got.get('listen')
        return go_on(pdir, a, not heard)
    if len(a.what) == 1 and len(a.beside) == 1:                     # (one file each, however it is written)
        a.what, a.beside = [*a.what, *a.beside], None
    if len(a.what) != 2 or a.beside:
        return in_parts(a, names)
    files = [on_the_disk(f) for f in a.what]
    if files[0] == files[1]:
        die('that is the same file twice')
    kind = a.kind
    if not kind:
        print('-> looking at the two recordings ...', flush=True)
        kind, swap = kind_of(*(looks_like(f, probe(f)['duration']) for f in files))
        if swap:
            files.reverse()
            print(f'   {Path(files[0]).name} is the camera, {Path(files[1]).name} the screen (you gave them the other way round)')
        print(f'   edited as a {kind} (--kind {"podcast" if kind == "tutorial" else "tutorial"} for the other)')
    from .ingest import ingest
    pdir = ingest([files[0]], a.name, a.force)
    clock(project=str(pdir.resolve()))
    before = (load_json(pdir / 'project.json', {}) or {}).get('together') or {}
    if before.get('firsts'):                                        # EK-036: the project is there, and one of the two was paused
        from . import inparts
        if before.get('asked') == [[f] for f in files]:
            return go_on(pdir, a, inparts.again(pdir, a, names) or not (pdir / 'transcript' / 'words.json').exists())
        inparts.forget(pdir)
    join(pdir, files[1], moments(a.same), a.sound, kind, names)
    go_on(pdir, a, not a.no_transcribe)


def on_the_disk(f):
    p = Path(f.strip().strip('"\'')).expanduser().resolve()
    if not p.is_file():
        die(f'file not found: {p}\n(tip: put the path in quotes if it has spaces)')
    return str(p)


def in_parts(a, names):
    """EK-036: more than one file on a side."""
    from . import inparts
    firsts, seconds = [on_the_disk(f) for f in a.what], [on_the_disk(f) for f in a.beside or []]
    if len({*firsts, *seconds}) < len(firsts) + len(seconds):
        die('one file is given twice')
    command = 'python run.py pair {} --with {}'
    if not seconds:
        print('-> looking at which files are your camera and which are the screen ...', flush=True)
        sides = inparts.sort_out(firsts)
        if not sides:
            die('which files belong to which recording is not clear from their pictures. Write it like this, each side in the order it was '
                'recorded:\n     ' + command.format('"<camera 1>" "<camera 2>"', '"<screen or second camera 1>" "<... 2>"'))
        firsts, seconds = sides
        print('   as I understand it: ' + command.format(*(' '.join(f'"{f}"' for f in side) for side in sides)))
        if len(firsts) == len(seconds) == 1:
            die('that is one file for each side')
    kind = a.kind
    if not kind:
        print('-> looking at the two recordings ...', flush=True)
        kind, swap = kind_of(*(looks_like(side[0], probe(side[0])['duration']) for side in (firsts, seconds)))
        if swap:
            firsts, seconds = seconds, firsts
            print('   ' + ', '.join(Path(f).name for f in firsts) + ' is the camera, ' + ', '.join(Path(f).name for f in seconds)
                  + ' the screen (you gave them the other way round)')
        print(f'   edited as a {kind} (--kind {"podcast" if kind == "tutorial" else "tutorial"} for the other)')
    pdir, listen = inparts.start(firsts, seconds, a, kind, names)
    go_on(pdir, a, listen)


def hand_from(pj):
    """The moment he gave before, kept when only the sound or the names change."""
    t = pj.get('together') or {}
    return [(t['shift'], 0.0)] if str(t.get('how') or '').startswith('by the moment') else None


def go_on(pdir, a, listen):
    tog = together(pdir)
    if tog and tog['kind'] == 'tutorial':
        from . import screenlook
        screenlook.run(pdir, seconds_of(tog))
    elif tog:
        from . import whotalks
        whotalks.run(pdir, load_json(pdir / 'project.json'))
    if listen and not a.no_transcribe:
        from . import transcribe
        transcribe.run(pdir, lang=a.lang)
    print(f'\nproject: {pdir.name}')
    if said := modes.line(pdir):                                    # EK-048
        print(f'tell him: {said}')
    print(f'next:    python run.py takes {pdir.name}   (then the cut, as with any video: both recordings are cut together)')


if __name__ == '__main__':
    main()
