"""EK-045 A piece of music is checked before it goes on the shelf, and the shelf offers what his videos did not have yet.

    python run.py fun --music                        how many pieces there are of each mood, and how many no video of his had yet
    python run.py fun --music chase                  the pieces of one mood: tempo, whose it is, how often used, what may not fit
    python run.py library --memes --open             a page to hear them ("Music")
    python run.py fun --out <id>                     one he doesn't like: never offered again (the file stays)

Code can't tell whether a tune is good. It measures what can be measured, for every new piece (kept beside the shelf in fun/music.json, never in the
piece's own row):
- it plays: long enough, not mostly silent, not broken in the middle;
- it is not a copy of one that is there, by its sound (the notes that are heard over time), also when it starts later or was saved differently;
- somebody sings or speaks in it (YAMNet): music lies under his voice, so a piece with words in it stays out;
- its tempo, how lively it is, and which mood YAMNet hears. The mood on the shelf is what its maker or its page says; what is measured only
  warns ("chase", but hardly a beat in it).

The order (settings "music_new_first"; false = as before, the check too): his own first, then the pieces that were in the fewest of his videos, those of his last
three videos after them. Two versions of one video count as one. Among pieces used equally often every video begins at another one, and two of one
maker don't stand side by side when somebody else has one too.
"""
import re
import subprocess
import tempfile
import threading
import zlib
from pathlib import Path

import numpy as np

from .common import load_json, save_json, settings

FACTS_V = 1
SR = 11025                    # enough for notes and beats
HOP = 512                     # 0.046 s
SHORT_S, QUIET_SHARE = 5.0, 0.45
FEW = 8                       # a mood with fewer pieces is worn out after three videos (one video plays 1 to 5 of a mood)
NOTES_HZ = 4                  # pictures of the notes a second
SAME = 0.5                    # two pieces whose notes move together this much, for as long as both play: one piece (copies 0.70 to 0.99, strangers at most 0.31, up to 0.41 when one is under 40 s: docs/research.md)
OVER_S = 15.0                 # ... over at least so many seconds
SINGS = (*range(0, 6), 24, 25, 26, 27, 28, 29, 30, 31, 249, 250)      # YAMNet: speech, singing, choir, chant, rapping, vocal music, a cappella
VOICE, VOICE_SHARE = 0.25, 0.10      # heard in a second from this score; in this much of the piece: it has a voice
MOOD_CLASSES = {'happy': 271, 'sad': 272, 'tender': 273, 'exciting': 274, 'angry': 275, 'scary': 276}
FASTEST, SLOWEST = 200.0, 50.0


# ---------------------------------------------------------------- what is measured

def decode(path, sr=SR):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True)
    return np.frombuffer(r.stdout, np.float32)


def _spectrum(x, n=2048):
    """|FFT| of every HOP samples: (pictures, frequencies)."""
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    k = 1 + (len(x) - n) // HOP
    win, out = np.hanning(n).astype(np.float32), np.zeros((k, n // 2 + 1), np.float32)
    for a in range(0, k, 512):
        rows = np.stack([x[i * HOP:i * HOP + n] for i in range(a, min(k, a + 512))]) * win
        out[a:a + len(rows)] = np.abs(np.fft.rfft(rows, axis=1))
    return out


def notes(spec):
    """How strong each of the 12 notes is, NOTES_HZ times a second: (pictures, 12), each picture of length 1 (0 where it is silent)."""
    hz = np.arange(spec.shape[1]) * SR / (2 * (spec.shape[1] - 1))
    use = (hz > 80) & (hz < 2500)
    which = np.round(12 * np.log2(hz[use] / 440.0)).astype(int) % 12
    c = np.zeros((len(spec), 12), np.float32)
    part = np.sqrt(spec[:, use])
    for n in range(12):
        c[:, n] = part[:, which == n].mean(1)
    step = SR / HOP / NOTES_HZ
    k = max(1, int(len(c) / step))
    c = np.stack([c[int(i * step):max(int(i * step) + 1, int((i + 1) * step))].mean(0) for i in range(k)])
    c -= c.mean(1, keepdims=True)
    size = np.linalg.norm(c, axis=1, keepdims=True)
    return np.where(size > 1e-4, c / np.maximum(size, 1e-9), 0).astype(np.float32)


def tempo(spec):
    """(beats a minute, how clear 0 to 1) from where the sound gets louder; half and double are told apart by what is usual (about 110)."""
    bands = np.log1p(100 * np.stack([b.mean(1) for b in np.array_split(spec[:, 2:700], 24, axis=1)], 1))
    rise = np.maximum(0, np.diff(bands, axis=0)).sum(1)
    if len(rise) < 200 or rise.std() < 1e-6:
        return None, 0.0
    rate = SR / HOP
    n = int(rate)
    rise = np.maximum(0, rise - np.convolve(rise, np.ones(n) / n, 'same'))
    m = 2 ** int(np.ceil(np.log2(2 * len(rise))))
    f = np.fft.rfft(rise - rise.mean(), m)
    auto = np.fft.irfft(f * np.conj(f), m)[:len(rise)]
    auto = auto / max(auto[0], 1e-9)
    lags = np.arange(len(auto), dtype=np.float32)

    def at(lag):
        return np.interp(lag, lags, auto)
    bpm = np.arange(SLOWEST, FASTEST + 0.25, 0.25)
    lag = 60 * rate / bpm
    combs = sum(at(lag * k) for k in (1, 2, 3, 4)) / 4                   # (a real beat comes back after two, three and four of it too)
    liked = combs * np.exp(-0.5 * (np.log2(bpm / 110) / 0.9) ** 2)
    best = int(np.argmax(liked))
    return round(float(bpm[best]), 1), round(float(np.clip(combs[best], 0, 1)), 2)


_yam, _opening = [], threading.Lock()


def _model():
    """YAMNet, opened once for all pieces (several are measured at the same time)."""
    from . import sound
    with _opening:
        if not _yam:
            _yam.append(sound.open_model())
    return _yam[0]


def heard(path):
    """{'voice': share of the piece in which somebody sings or speaks, 'moods': {...}} by YAMNet; {} without the model."""
    from . import sound
    yam = _model()
    if yam is None:
        return {}
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / 'a.wav'
        if subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(sound.SR), str(wav)], capture_output=True).returncode:
            return {}
        got = [row for _, row in sound._rows(yam, wav)]
    if not got:
        return {}
    got = np.stack(got)
    return {'voice': round(float((got[:, list(SINGS)].max(1) >= VOICE).mean()), 3), 'moods': {k: round(float(got[:, v].mean()), 3) for k, v in MOOD_CLASSES.items()}}


def facts(path):
    """Everything code can say about a piece. 'notes': its fingerprint (a string)."""
    x = decode(path)
    out = {'v': FACTS_V, 's': round(len(x) / SR, 2)}
    if len(x) < SR:
        return out
    step = SR // 10
    loud = np.sqrt(np.mean(np.square(x[:len(x) // step * step].reshape(-1, step)), axis=1))
    top = float(np.percentile(loud, 95))
    if top < 1e-4:
        return {**out, 'quiet': 1.0}
    db = 20 * np.log10(np.maximum(loud, 1e-6) / top)
    spec = _spectrum(x)
    bpm, clear = tempo(spec)
    n = notes(spec)
    hole = max((len(s) for s in ''.join('1' if v < -50 else '0' for v in db).strip('1').split('0')), default=0) / 10
    centre = float((spec.mean(0) * np.arange(spec.shape[1])).sum() / max(1e-9, spec.mean(0).sum()) * SR / 2 / (spec.shape[1] - 1))
    return {**out, 'quiet': round(float((db < -35).mean()), 3), 'hole': round(hole, 1), 'range': round(float(np.percentile(db, 95) - np.percentile(db, 20)), 1), 'bright': round(centre),
            'bpm': bpm, 'beat': clear, 'notes': pack(n), **heard(path)}


def pack(n):
    """The notes as text: two letters of base 64 would do; 12 numbers of 0 to 15 for each picture, squeezed."""
    import base64
    q = np.clip(np.round((n + 1) * 7.5), 0, 15).astype(np.uint8)
    return base64.b85encode(zlib.compress(q.tobytes(), 9)).decode('ascii')


def unpack(text):
    import base64
    q = np.frombuffer(zlib.decompress(base64.b85decode(text)), np.uint8).reshape(-1, 12).astype(np.float32) / 7.5 - 1
    size = np.linalg.norm(q, axis=1, keepdims=True)
    return np.where(size > 0.35, q / np.maximum(size, 1e-9), 0).astype(np.float32)


def alike(a, b):
    """How much the notes of two pieces move together at their best shift (1 = the same recording). What a piece plays all the time is taken away
    first: two tunes over one long low note look the same otherwise."""
    a, b = (unpack(v) if isinstance(v, str) else v for v in (a, b))
    n, m = len(a), len(b)
    least = min(int(OVER_S * NOTES_HZ), n, m)
    if least < 8:
        return 0.0
    a, b = a - a.mean(0), b - b.mean(0)
    size = 2 ** int(np.ceil(np.log2(n + m)))
    shift = np.concatenate([np.arange(0, n), np.arange(-m + 1, 0)])
    first, end = np.maximum(0, shift), np.minimum(n, shift + m)
    ok = end - first >= max(least, 0.6 * min(n, m))          # (a few notes that agree are no copy)
    if not ok.any():
        return 0.0
    shift, first, end = shift[ok], first[ok], end[ok]
    between = np.vstack([(a[:-1] + a[1:]) / 2, a[-1:]])      # (a copy that begins between two pictures of the notes)
    sums = [np.concatenate([[0], np.cumsum(np.square(x).sum(1), dtype=np.float64)]) for x in (a, between, b)]
    other, best = np.conj(np.fft.rfft(b, size, axis=0)), 0.0
    for one, own in ((a, sums[0]), (between, sums[1])):
        cross = np.fft.irfft((np.fft.rfft(one, size, axis=0) * other).sum(1), size)[shift % size]
        power = np.sqrt((own[end] - own[first]) * (sums[2][end - shift] - sums[2][first - shift]))
        best = max(best, float((cross / np.maximum(power, 1e-3)).max()))
    return round(best, 3)


# ---------------------------------------------------------------- what is known of every piece

def file_():
    from . import fun
    return fun.home() / 'music.json'


def known():
    return {k: v for k, v in ((load_json(file_(), {}) or {}).get('pieces') or {}).items() if v.get('v') == FACTS_V}


def keep(new):
    doc = {**known(), **new}
    file_().parent.mkdir(parents=True, exist_ok=True)
    save_json(file_(), {'about': 'EK-045: what code measured in each piece of music (funmusic.py). Made again when it is gone.', 'pieces': dict(sorted(doc.items()))})
    return doc


def of_the_shelf(rows, say=print):
    """The facts of every piece that is there, the missing ones measured now."""
    from concurrent.futures import ThreadPoolExecutor
    have = known()
    miss = [r for r in rows if r['kind'] == 'music' and r['id'] not in have and Path(r['path']).exists()]
    if miss:
        say(f'-> {len(miss)} pieces of music measured once (tempo, voice, the notes) ...')
        with ThreadPoolExecutor(3) as ex:
            have = keep(dict(zip([r['id'] for r in miss], ex.map(lambda r: facts(r['path']), miss))))
    return have


# ---------------------------------------------------------------- the check of a new one

def why_not(f, others=(), voice=False):
    """Why a new piece stays out, '' when it is good. f: its facts; others: {id: facts} of what is there; voice: singing is wanted."""
    if f['s'] < SHORT_S:
        return f"only {f['s']:.0f} s long"
    if f.get('quiet', 0) > QUIET_SHARE:
        return f"{f['quiet']:.0%} of it is silent"
    if f.get('hole', 0) > 4:
        return f"{f['hole']:.0f} s of silence in the middle"
    if not voice and f.get('voice', 0) > VOICE_SHARE:
        return f"somebody sings or speaks in {f['voice']:.0%} of it"
    for i, o in dict(others).items():
        if o.get('notes') and f.get('notes') and (k := alike(f['notes'], o['notes'])) >= SAME:
            return f'the same piece as {i} (its notes agree by {k:.0%})'
    return ''


def check(files, say=print):
    """New files before they go on the shelf. files: {key: (path, {what the source says: 'bpm', 'mood_from'})}. -> ({key: why it stays out}, {key: its facts});
    each one is compared with everything that is there (also with what he threw out: it must not come back under another name) and with the new ones before it."""
    from concurrent.futures import ThreadPoolExecutor
    from . import funlib
    there = {k: v for k, v in of_the_shelf(funlib.rows(), say).items() if v.get('notes')}
    with ThreadPoolExecutor(3) as ex:
        got = dict(zip(files, ex.map(lambda k: facts(files[k][0]), files)))
    left, good = {}, {}
    for k, f in got.items():
        said = {a: b for a, b in files[k][1].items() if b}
        if said.get('bpm'):
            said = {**said, 'bpm_heard': f.get('bpm'), 'bpm_from': 'the source'}
        if why := why_not(f, {**there, **good}, voice=bool(said.pop('voice', False))):
            left[k] = why
        else:
            good[k] = {**f, **said}
    return left, good


def doubts(f, mood):
    """What was measured doesn't look like this mood: words for whoever listens, never a reason to leave it out. (YAMNet's numbers for the moods
    are small in every tune; which one is the largest says something: docs/research.md.)"""
    m, out = f.get('moods') or {}, []
    soft, wild, dark = m.get('sad', 0) + m.get('tender', 0), m.get('exciting', 0) + m.get('angry', 0), m.get('scary', 0)
    glad = m.get('happy', 0) + m.get('exciting', 0)
    if mood in ('chase', 'cold') and f.get('beat', 1) < 0.12:
        out.append('hardly a beat in it')
    if mood in ('chase', 'funny', 'win') and soft > 0.015 and soft > 3 * glad:
        out.append('sounds sad or tender to the sound model')
    if mood in ('sad', 'love', 'waiting') and wild > 0.005 and wild > 2 * soft:
        out.append('sounds wild to the sound model')
    if mood in ('funny', 'love', 'waiting', 'win') and dark > 0.015 and dark > 2 * (glad + soft):
        out.append('sounds scary to the sound model')
    return out


# ---------------------------------------------------------------- the order

def on():
    return settings().get('music_new_first', True) is not False


def short(r, most=44):
    """A piece in a few words for the editor: the first sentence of what it is ("sitar and tabla, an Indian groove")."""
    first = re.split(r'(?<=[\w")])[.:!?](?:\s|$)', ' '.join(str(r.get('what') or r['name']).split()), maxsplit=1)[0]
    if all(' ' not in w for w in first.split(', ')):                   # ("Bouncy, Bright, Humorous": only a list of how it feels)
        first = first.lower()
    return first if len(first) <= most else first[:most].rsplit(' ', 1)[0].rstrip(' ,;')


def report(mood=None):
    """The lines of `fun --music`."""
    from . import funlib
    every = [r for r in funlib.rows() if r['kind'] == 'music' and not r.get('gone')]
    have, videos = known(), {}
    for u in funlib.counted():
        if u['state'] == 'in':
            videos.setdefault(u['thing'], set()).add(video_of(u['project']))
    if not every:
        return ['no music in the gaming library yet (it comes with the first gaming video)']
    if not mood:
        L = [f'MUSIC: {len(every)} pieces by {len({maker_of(r) for r in every})} makers']
        for m in dict.fromkeys([*funlib.MOODS, *(r['feeling'] for r in every)]):
            these = [r for r in every if r['feeling'] == m]
            new = sum(r['id'] not in videos for r in these)
            L.append(f"   {m:<10}{len(these):>3} pieces, {new} in no video yet" + ('  <- few' if len(these) < FEW else ''))
        return L + ['one mood: python run.py fun --music chase; to hear them: python run.py library --memes --open; one away for good: python run.py fun --out <its name in small letters>']
    these = order([r for r in every if r['feeling'] == mood.lower()], funlib.counted(), funlib.lately(), ())
    L = [f'MUSIC, {mood.lower()}: {len(these)} pieces, as they are offered to the next video']
    for r in these:
        f = have.get(r['id']) or {}
        n = len(videos.get(r['id'], ()))
        bits = [f"{r['s']:.0f} s", f"about {f['bpm']:.0f} beats a minute" if f.get('bpm') and f.get('beat', 1) >= 0.12 else '', maker_of(r), f"in {n} video{'s' * (n > 1)}" if n else 'new',
                f"mood from {f['mood_from']}" if f.get('mood_from') else '', *(f'? {d}' for d in doubts(f, r['feeling']))]
        L.append(f"   {r['id']}: {short(r)}  ({'; '.join(b for b in bits if b)})")
    return L


def video_of(project):
    """Two versions of one video (stream-x-10min and stream-x-10min-2; stream-x-10min-video3 and -video3-2) are one video."""
    return re.sub(r'(?:(?<=\dmin)|(?<=\dsec)|(?<=-video\d)|(?<=-video\d\d))-\d{1,2}$', '', str(project))


def maker_of(r):
    """Whose piece it is, from the line its maker asks for."""
    first = (r.get('credit') or '').split('\n')[0]
    m = re.match(r'"[^"]*"\s*(?:by\s+)?(.+)$', first) or re.search(r',\s*by\s+(.+)$', first)
    who = re.sub(r'\s*\(.*$', '', m.group(1)).strip().lower() if m else ''
    return who or str(r.get('source') or '')


def order(rows, uses, late, out, project=None):
    """The pieces of music as they are offered (funlib.in_order asks this when "music_new_first" is on)."""
    videos = {}
    for u in uses:
        if u['state'] == 'in' and video_of(u['project']) != video_of(project):
            videos.setdefault(u['thing'], set()).add(video_of(u['project']))

    def key(r):
        return (r.get('state') == 'fading', 'sign' in (r.get('tags') or []), r['id'] in late or r['id'] in out, not r.get('mine'), len(videos.get(r['id'], ())))
    left = sorted(rows, key=lambda r: (*key(r), zlib.crc32(f"{video_of(project)}|{r['id']}".encode())))
    done, last = [], None
    while left:
        same = [r for r in left if key(r) == key(left[0])]
        pick = next((r for r in same if maker_of(r) != last), same[0])
        left.remove(pick)
        done.append(pick)
        last = maker_of(pick)
    return done
