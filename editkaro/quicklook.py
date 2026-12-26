"""EK-034 Look before you listen: what of a stream is worth hearing, found in under a minute, before any word is written down.

    python run.py stream "<link>"                          does this by itself, first
    python run.py stream "<your channel's streams>" --list    all of them: how long, what can be used (1 file of sound each, no video)

For a YouTube link only the sound (about 1 MB a minute) and the site's own small preview pictures are fetched (320x180, one every ten
seconds): 150 MB instead of 5 GB. A file on this computer gives its sound and one small picture every ten seconds.

  muted      no sound at all (YouTube silences a stretch with a song in it; a microphone that was off): a quiet game still hums
  a break    "Starting Soon", "Be Right Back", "Stream Ending", "No Video" on the screen; or a still picture without a word
  too little a stream with less than LEAST_S of sound that can be used is left out, and he is told

What is found is never written down: `transcribe` hears silence there. The words of another copy of the same stream (another site's,
or a transcript made elsewhere) are laid over this one by the times somebody speaks (`fit_words`): the same shift all along, or a
shift for each piece when parts are missing; no shift, no words: another recording is refused, never guessed.
"""
import email
import json
import re
import subprocess
from pathlib import Path

import numpy as np

from .common import CACHE, fmt_size, load_json, own_clock, save_json

LOOK_V = 1
SR = 16000
STEP = 0.5                    # the sound is looked at in half seconds
NOTHING = 0.0003              # the loudest sample of a half second under this: no sound at all
HOLE_S = 2.0                  # shorter holes are not even noted (a noise gate between two words)
MUTED_S = 20.0                # a hole this long is left out of the listening
EVERY_S = 10.0                # a picture this often
STILL = 3.0                   # two pictures (64x36, 0-255) differ by less: nothing moved
STILL_S = 45.0                # ... for this long: a still screen
READ_S = 60.0                 # what is written on the screen is read this often, and in every still screen
QUIET = 0.25                  # a still screen with words over at most this share of it, by the speech finder, is a break
LEAST_S = 600.0               # less than this can be used: no video of ten minutes is in there
GIVEAWAY = re.compile(r'giveaway|give away|win .* for free', re.I)

FIT_F = 10                    # ten steps a second when two copies are laid over each other
FIT_WIN = 600.0               # in windows of ten minutes
FIT_SURE = 1.25               # the best shift is this much better than the next best one
FIT_SAME = 1.0                # shifts of two windows within this are one shift


def folder(video):
    return CACHE / 'quicklook' / video


# ---------------------------------------------------------------- the sound

def runs(flags, step, least):
    from .gamecut import runs_of
    return [[round(a, 1), round(b, 1)] for a, b in runs_of(flags, 0.0, step) if b - a >= least]


def read_sound(path):
    """The sound of a file as 16 kHz mono."""
    if Path(path).suffix.lower() == '.wav':
        import soundfile as sf
        x, sr = sf.read(str(path), dtype='int16')
        if sr == SR:
            return x if x.ndim == 1 else x[:, 0]
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True)
    return np.frombuffer(r.stdout, np.int16)


def holes(x):
    """[[a, b]] seconds without any sound."""
    h = int(SR * STEP)
    n = len(x) // h
    if not n:
        return []
    top = np.abs(x[:n * h].reshape(n, h).astype(np.int32)).max(1)
    return runs(top < NOTHING * 32768, STEP, HOLE_S)


def talks(x):
    """[[a, b]] seconds where somebody speaks, he or the game (the small speech finder, on the processor)."""
    from .quickwords import speech
    out, p = [], SR * 600
    for i in range(0, len(x), p):
        out += [[round(i / SR + a, 2), round(i / SR + b, 2)] for a, b in speech(x[i:i + p].astype(np.float32) / 32768, 30.0)]
    return out


# ---------------------------------------------------------------- the pictures

def preview_pictures(mhtml, fmt, total):
    """(pictures, seconds between two) of YouTube's own preview sheets."""
    import cv2
    w, h, step, out = int(fmt['width']), int(fmt['height']), 1.0 / float(fmt['fps']), []
    for part in email.message_from_bytes(Path(mhtml).read_bytes()).walk():
        if not part.get_content_type().startswith('image/'):
            continue
        im = cv2.imdecode(np.frombuffer(part.get_payload(decode=True), np.uint8), cv2.IMREAD_COLOR)
        if im is not None:
            out += [im[r * h:(r + 1) * h, c * w:(c + 1) * w] for r in range(im.shape[0] // h) for c in range(im.shape[1] // w)]
    return out[:int(total / step) + 1], step


def file_pictures(src, every=EVERY_S, w=320, h=180):
    """One small picture every ten seconds of a file, from its key pictures (nothing else is decoded)."""
    a, dur = float(src.get('in') or 0.0), float(src['duration'])
    r = subprocess.run(['ffmpeg', '-v', 'error', '-skip_frame', 'nokey', *(['-ss', f'{a:.3f}'] if a else []), '-t', f'{dur:.3f}', '-i', str(src['path']),
                        '-an', '-vf', f'fps=1/{every:g}:round=near,scale={w}:{h}', '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], capture_output=True)
    n = len(r.stdout) // (w * h * 3)
    return list(np.frombuffer(r.stdout, np.uint8, count=n * w * h * 3).reshape(n, h, w, 3)), every


def stills(pics, step):
    """[[a, b]] seconds where the picture stands still."""
    import cv2
    if len(pics) < 2:
        return []
    g = np.array([cv2.resize(cv2.cvtColor(p, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA) for p in pics], np.float32)
    same = np.abs(g[1:] - g[:-1]).mean((1, 2)) < STILL
    flags = np.zeros(len(g), bool)
    flags[1:] |= same
    flags[:-1] |= same
    return runs(flags, step, STILL_S)


def share(rows, a, b):
    """The share of a..b these stretches cover."""
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in rows) / max(1e-6, b - a)


def break_screens(pics, step, still, speech, muted, reader=None):
    """[[a, b, why]] of the screens that say he isn't there."""
    from .gamescan import read_screen
    said = {}

    def says(i):
        if i not in said:
            said[i] = bool(read_screen(pics[i], reader).get('break'))
        return said[i]
    out = []
    for a, b in still:
        i, j = int(a / step), min(len(pics) - 1, int(b / step))
        told = any(says(k) for k in sorted({min(j, i + 1), (i + j) // 2, max(i, j - 1)}))
        if told or share(muted, a, b) > 0.8 or share(speech, a, b) <= 0.02:
            out.append([a, b, 'a break screen' if told else 'a still picture without a word'])
    for t in np.arange(READ_S / 2, len(pics) * step, READ_S):   # (a break screen that moves: its words are on it for a while)
        i = int(t / step)
        if any(a <= t <= b for a, b, _ in out) or i >= len(pics) or not says(i):
            continue
        a = b = i
        while a and says(a - 1):
            a -= 1
        while b + 1 < len(pics) and says(b + 1):
            b += 1
        if (b - a + 1) * step >= STILL_S / 2:
            out.append([round(a * step, 1), round((b + 1) * step, 1), 'a break screen'])
    return sorted(out)


# ---------------------------------------------------------------- together

def nothing(doc):
    """[[a, b, why]]: what is never written down, overlaps joined, in time order."""
    rows = sorted([[a, b, 'no sound'] for a, b in doc['muted'] if b - a >= MUTED_S] + [list(r) for r in doc['breaks']])
    out = []
    for a, b, why in rows:
        if out and a <= out[-1][1] + 1.0:
            out[-1][1] = max(out[-1][1], b)
            if why == 'a break screen':
                out[-1][2] = why
        else:
            out.append([a, b, why])
    return out


def usable(doc):
    return round(doc['seconds'] - sum(b - a for a, b, _ in nothing(doc)), 1)


def look(x, pics, step, reader=None):
    muted, still, speech = holes(x), stills(pics, step) if pics else [], talks(x)
    total = round(len(x) / SR, 1)
    return {'version': LOOK_V, 'seconds': total, 'muted': muted, 'still': still, 'speech': speech,
            'breaks': [[a, min(b, total), why] for a, b, why in break_screens(pics, step, still, speech, muted, reader)] if pics else []}


def of_project(pdir, project, quiet=False):
    """stream/quick.json of a stream that is here as a file."""
    f = Path(pdir) / 'stream' / 'quick.json'
    key = json.dumps([[s['path'], s.get('size'), s['duration']] for s in project['sources']])
    old = load_json(f, {}) or {}
    if old.get('key') == key and old.get('version') == LOOK_V:
        return old
    pics = []
    if all(s.get('width') for s in project['sources']):
        for s in project['sources']:
            got, step = file_pictures(s)
            pics += got
    doc = {**look(read_sound(Path(pdir) / 'audio16k.wav'), pics, EVERY_S), 'key': key}
    f.parent.mkdir(parents=True, exist_ok=True)
    save_json(f, doc)
    if not quiet:
        print('\n'.join(told(doc)), flush=True)
    return doc


def video_id(url):
    from .youtube import VIDEO_LINK
    m = VIDEO_LINK.search(url or '')
    return m.group(1) if m else None


def fetch(video):
    """The sound and the preview pictures of a YouTube video -> its folder, or a line why not."""
    from .youtube import run
    d = folder(video)
    d.mkdir(parents=True, exist_ok=True)
    url = f'https://www.youtube.com/watch?v={video}'
    if not (d / 'info.json').exists() or not (d / 'sound.m4a').exists():
        r = run('--no-playlist', '-q', '-f', '140/139/ba[ext=m4a]/ba', '-o', str(d / 'sound.m4a'), '--write-info-json', '-o', f"infojson:{d / 'full'}", url)
        if r.returncode or not (d / 'sound.m4a').exists():
            return (r.stderr or '').strip().splitlines()[-1][:160] if (r.stderr or '').strip() else 'it could not be fetched'
        full = next(iter(d.glob('full*.json')), None)
        i = load_json(full, {}) or {}
        save_json(d / 'info.json', {'id': video, 'title': i.get('title'), 'duration': i.get('duration'), 'upload_date': i.get('upload_date'),
                                    'preview': next(({k: f.get(k) for k in ('width', 'height', 'fps')} for f in i.get('formats') or []
                                                     if f.get('format_id') == 'sb0' and f.get('fps')), None)})
        if full:
            full.unlink()
    if load_json(d / 'info.json', {}).get('preview') and not (d / 'preview.mhtml').exists():
        run('--no-playlist', '-q', '-f', 'sb0', '-o', str(d / 'preview.mhtml'), url)
    return d


def of_video(video):
    """look.json of a YouTube video: fetched and looked at once. -> the doc, or a line why not."""
    d = folder(video)
    old = load_json(d / 'look.json', {}) or {}
    if old.get('version') == LOOK_V:
        return old
    got = fetch(video)
    if isinstance(got, str):
        return got
    info, x = load_json(d / 'info.json', {}), read_sound(d / 'sound.m4a')
    if not len(x):
        return 'it has no sound that can be read'
    pics, step = preview_pictures(d / 'preview.mhtml', info['preview'], len(x) / SR) if (d / 'preview.mhtml').exists() else ([], EVERY_S)
    doc = {**look(x, pics, step), 'id': video, 'title': info.get('title'), 'upload_date': info.get('upload_date')}
    save_json(d / 'look.json', doc)
    return doc


def told(doc):
    """What he is told about one stream."""
    gone = nothing(doc)
    out = [f"-> looked before listening: {own_clock(usable(doc))} of {own_clock(doc['seconds'])} can be used"
           + ('' if gone else '; no muted part and no break screen')]
    if gone:
        out.append('   left out, never written down: ' + ', '.join(f'{own_clock(a)}-{own_clock(b)} ({why})' for a, b, why in gone))
    if usable(doc) < LEAST_S:
        out.append(f'!! only {own_clock(usable(doc))} of it has sound that can be used: too little for a video of ten minutes. Leave this stream out?')
    return out


# ---------------------------------------------------------------- a whole channel

def is_list(url):
    """A link to many videos (a channel, its streams, a playlist), not to one."""
    return bool(re.search(r'youtube\.com/(@[\w.-]+|channel/|c/|user/|playlist\?)', url or '')) and not video_id(url)


def streams_of(url):
    """[{'id', 'title', 'duration'}] of the streams behind a channel's link, the newest first."""
    from .youtube import run
    if '/@' in url and not re.search(r'/(streams|videos|playlists)\b', url):
        url = url.rstrip('/') + '/streams'
    r = run('--flat-playlist', '--print', '%(id)s\t%(duration)s\t%(title)s', url, timeout=300)
    out = []
    for ln in (r.stdout or '').splitlines():
        v = ln.split('\t', 2)
        if len(v) == 3 and re.fullmatch(r'[\w-]{11}', v[0]):
            out.append({'id': v[0], 'duration': float(v[1]) if re.fullmatch(r'[\d.]+', v[1]) else None, 'title': v[2]})
    return out


def report(url):
    """All streams of a channel: what can be used of each. Fetches the sound and the preview pictures only."""
    from . import downloads
    rows = streams_of(url)
    if not rows:
        print('-> no streams found behind that link')
        return []
    keep = [r for r in rows if not GIVEAWAY.search(r['title'])]
    size = sum((r['duration'] or 0) for r in keep) * 16500
    print(f"-> {len(rows)} streams, {own_clock(sum(r['duration'] or 0 for r in rows))} together; looking at {len(keep)} of them (about {fmt_size(size)} of sound, "
          'no video)', flush=True)
    downloads.prefetch([downloads.job(fetch, r['id']) for r in keep if not (folder(r['id']) / 'look.json').exists()])
    out = []
    for r in rows:
        if r not in keep:
            print(f"   {own_clock(r['duration'] or 0):>8}  {r['title'][:60]}: left out, a giveaway")
            continue
        doc = of_video(r['id'])
        if isinstance(doc, str):
            print(f"   {own_clock(r['duration'] or 0):>8}  {r['title'][:60]}: {doc}")
            continue
        gone = nothing(doc)
        ok = usable(doc) >= LEAST_S
        print(f"   {own_clock(doc['seconds']):>8}  {r['title'][:60]}: {own_clock(usable(doc))} can be used"
              + (f" (without {', '.join(f'{own_clock(a)}-{own_clock(b)}' for a, b, _ in gone)})" if gone else '') + ('' if ok else ', TOO LITTLE')
              + f"\n             https://www.youtube.com/watch?v={r['id']}", flush=True)
        out.append({**r, 'usable': usable(doc), 'ok': ok})
    print(f"next: python run.py stream \"<one of these links>\" --to 10-15   ({sum(1 for r in out if r['ok'])} of them have enough)")
    return out


# ---------------------------------------------------------------- the words of another copy of the same stream

def _on(rows, total):
    a = np.zeros(int(total * FIT_F) + 1, np.float32)
    for s, e in rows:
        a[int(s * FIT_F):max(int(s * FIT_F) + 1, int(e * FIT_F))] = 1
    return a


def shifts(words, their_s, speech, my_s):
    """[(second here, their second minus mine, how sure)] of every window with speech in it."""
    A, B, out = _on([(w['s'], w['e']) for w in words], their_s), _on(speech, my_s), []
    n = int(FIT_WIN * FIT_F)
    for k in range(0, max(1, len(B) - n // 2), n // 2):
        b = B[k:k + n]
        if b.mean() < 0.05 or b.std() < 0.05:
            continue
        size = 1 << int(np.ceil(np.log2(len(A) + len(b))))
        c = np.fft.irfft(np.fft.rfft(A - A.mean(), size) * np.conj(np.fft.rfft(b - b.mean(), size)), size)
        c = np.concatenate([c[-len(b):], c[:len(A)]])                 # (their copy can start later than mine)
        j = int(c.argmax())
        rest = c.copy()
        rest[max(0, j - 5 * FIT_F):j + 5 * FIT_F] = -np.inf
        out.append((k / FIT_F, (j - len(b)) / FIT_F - k / FIT_F, float(c[j] / max(1e-6, rest.max()))))
    return out


def fit_words(words, their_s, speech, my_s):
    """The words of another copy of this stream with their times in this one. -> (words, [(from, to, shift)]) or (None, why not)."""
    got = shifts(words, their_s, speech, my_s)
    sure = [g for g in got if g[2] >= FIT_SURE]
    if not got or len(sure) < max(2, 0.5 * len(got)):
        return None, 'the times when somebody speaks don\'t fit: this is another recording'
    pieces = []                                         # neighbours with one shift
    for t, d, _ in sure:
        if pieces and abs(pieces[-1][2][-1] - d) <= FIT_SAME:
            pieces[-1][1] = t
            pieces[-1][2].append(d)
        else:
            pieces.append([t, t, [d]])
    pieces = [p for p in pieces if len(p[2]) > 1 or len(pieces) == 1] or pieces
    if any(abs(a[2][0]) > my_s for a in pieces) or len(pieces) > 1 + my_s / 1200:
        return None, 'the times fit only here and there: this is another recording, or one with many pieces missing'
    A, B = _on([(w['s'], w['e']) for w in words], their_s), _on(speech, my_s)

    def agree(d, a, b):                                 # how well their words lie on my speech with this shift, step by step
        i = np.arange(int(a * FIT_F), int(b * FIT_F))
        j = i + int(round(d * FIT_F))
        ok = (j >= 0) & (j < len(A)) & (i < len(B))
        out = np.zeros(len(i))
        out[ok] = np.where(A[j[ok]] == B[i[ok]], 1.0, -1.0)
        return out
    spans, at = [], 0.0
    for k, p in enumerate(pieces):
        d = float(np.median(p[2]))
        if k + 1 == len(pieces):
            spans.append((at, my_s, d))
            break
        nxt = float(np.median(pieces[k + 1][2]))
        a, b = p[1], min(my_s, pieces[k + 1][0] + FIT_WIN)
        one, two = np.cumsum(agree(d, a, b)), np.cumsum(agree(nxt, a, b)[::-1])[::-1]
        cut = a + int(np.argmax(one + np.append(two[1:], 0.0))) / FIT_F
        spans.append((at, cut, d))
        at = cut
    out = []
    for a, b, d in spans:
        out += [{**w, 's': round(w['s'] - d, 3), 'e': round(w['e'] - d, 3)} for w in words if a <= (w['s'] + w['e']) / 2 - d < b]
    out = [w for w in out if w['s'] >= 0 and w['e'] <= my_s + 0.5]
    return sorted(out, key=lambda w: w['s']), [(round(a, 1), round(b, 1), round(d, 2)) for a, b, d in spans]
