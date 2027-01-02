"""EK-040 The fun layer of a gaming video: memes, stickers, emojis, joke captions, single words, sounds, flashes and black cuts, placed as
edited gaming videos place them (measured: docs/knowledge/gaming.md, "The fun").

    python run.py fun                          the shelf: every meme and sound EditKaro has, by feeling
    python run.py fun --find "thief"           ... with these words, or this feeling
    python run.py fun --add <link or file> --name "duck, quack" --feeling fail [--from 0:02 --to 0:05]
    python run.py fun --designs [sheet.jpg]    how a written joke can look: a lab report, a bill, breaking news ... (EK-043, jokes.py)
    python run.py fun --fresh                  what is new and what India plays now (EK-041; by itself every week, funfresh.py)
    python run.py fun --now                    what people in India laugh about now, how it is used, and what is old by now (EK-045, funnow.py)
    python run.py fun --fill [--status]        the first set, for an empty shelf (EK-049; by itself with the first gaming video, funfill.py)
    python run.py fun <project> --watch        strangers watch it as it is now: the fun mark (EK-053, strangers.py and funscore.py; --score, --agree, --said)
    python run.py fun --replays                which moments viewers of other gaming videos watch again (EK-045, funreplay.py)
    python run.py fun <project> --judge        three ideas for a written joke, a fresh judge picks one (EK-045, funjokes.py)
    python run.py fun <project> --look         what is funny in the picture, seen by a helper who hears nothing (EK-052, funseen.py)
    python run.py fun <project> --quiet        the long stretches without anything;  --count: how much there is, beside earlier videos (EK-052)
    python run.py fun --shelf ["can't wait"]   the film lines for a kind of moment (EK-054, funshelves.py; --sort, --fill)
    python run.py fun <project> --shelves      which film line suits which scene: two fresh helpers choose;  --pick S3 "<film>, <the line>": one he names
    python run.py fun --loved                  the written jokes the owner praised or refused, in his words (EK-045)
    python run.py fun --proof <folder>         old jokes beside new ones, and he doesn't know which is which (EK-045, jokeproof.py)
    python run.py fun --out <id>               off the shelf (the file stays, it is never offered again)
    python run.py fun <project>                what lies in this video, and why
    python run.py fun <project> --out U7       that one out of the video (or "no meme at 3:12" on the storyboard)

The shelf is private: it lives beside the B-roll library (on this computer only), each thing with its source. Many memes are short pieces
of films and shows; everybody uses them, a claim on YouTube is possible, and credits.md says where each one is from. His own files
(settings "fun_folder": one folder per feeling) come first.

In polish.json they are "fun": [{"id": "U1", "kind": "meme", "item": "duck-quack", "anchor": {"line": "L12", "say": "gir gaya"}, "after": 0.4,
"why": "..."}]. Two ways: over the game (V6, its sound on A3), or as a stop: the video waits while a clip fills the picture (a meme, a
frozen picture, a black card), as the TV beep after the opening does (timeline.with_stops). `polish --check` holds them to the rules (never
over what he says or what the game writes, never two at once, the same one once a video), `polish --build` draws them (fundraw.py): in
Resolve each is one clip to delete or move. Off: "no memes in this one" (project.json "gaming_fun": false), settings "gaming_fun": false for all; "light": sounds,
words and emojis, no clips.
"""
import argparse
import datetime
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import funlib, funmusic
from . import fundraw as fd
from . import funscene as fs
from . import fit, funbright, jokes, lookfirst, modes
from . import textmotion as tm
from .common import CACHE, ROOT, die, fmt_ts, for_new, load_json, project_dir, rate, save_json, settings

FEELINGS = ('fail', 'shock', 'fear', 'win', 'funny', 'confused', 'angry', 'sad', 'awkward', 'sarcasm', 'hype', 'wait', 'cheeky')      # (cheeky, EK-053: a flirt, a double meaning)
MOOD_IS = {'money': 'win', 'reveal': 'win', 'love': 'funny', 'meme-ending': 'fail', 'meme-shock': 'shock', 'attention': 'hype', 'whoosh': 'hype'}   # the sound folders
MEDIA = ('.mp4', '.mov', '.webm', '.mkv', '.gif', '.png', '.jpg', '.jpeg', '.webp')
SOUNDS = ('.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac', '.opus')
KINDS = ('meme', 'emoji', 'joke', 'words', 'flash', 'freeze', 'black', 'sound', 'music', 'look', 'comment', 'endcard', 'title')        # EK-041: funscene.py; the title: EK-043, textmotion.py
STOPS = ('freeze', 'black', 'endcard')    # (and a meme that fills the picture)
HUSH_S = 1.2            # a still picture that goes on this long after its sound feels like a fault
SHEET_W, SHEET_ROWS, SHEET_LONG = 384, 6, 1568     # the sheet of the fun: a picture's width, rows a page, a page's longest side (a longer one is shown smaller)
WRITTEN = ('joke', 'title', 'freeze', 'black', 'endcard', 'comment', 'look')
SILENT = ('freeze', 'black', 'joke')       # an entertainment video never leaves one of these without a sound by accident
LENGTH = {'meme': 3.0, 'emoji': 1.3, 'joke': 2.4, 'flash': 0.2, 'freeze': 1.6, 'black': 1.2, 'music': 8.0, 'look': 3.5, 'comment': 3.4, 'endcard': 3.0, 'title': 2.8}      # when an entry names no "s"
LONGEST = {'meme': 5.0, 'emoji': 3.0, 'joke': 5.0, 'flash': 0.4, 'freeze': 4.0, 'black': 3.0, 'music': 60.0, 'look': 10.0, 'comment': 6.0, 'endcard': 6.0, 'title': 6.0}
AFTER = (-1.0, 20.0)
LONGEST_LINE_S = 5.0           # a line of the game that is written out
APART_S = 4.0                  # two things of the fun layer (words and quiet sounds aside) are this far apart
MAY_MOVE_S = 1.6               # a stop waits at most this long for the end of what is being said
PER_MIN = {'meme': 0.8, 'emoji': 0.6, 'joke': 0.6, 'words': 2.0, 'flash': 0.3, 'freeze': 0.5, 'black': 0.4, 'sound': 1.5, 'title': 0.3}        # at most (gaming.md)
ALL_PER_MIN = 3.0              # all of them together, the words aside
RUNNING = 4                    # a running joke: the same thing at most this often
SCENE_GAP_S = 20.0             # the recording jumps this far at a join: another scene starts
PLAIN_S, PLAIN_APART_S = 1.6, 20.0      # an entertainment video: a sound this short (a boom, a pop) may come back, this far apart
TITLE_H = 0.15                 # a title's letters, in heights of the picture
HIGH = {'small': 0.26, 'medium': 0.40, 'large': 0.62}
OVER_DB, STOP_DB = -6.0, -1.0  # a sound's loudest part next to his voice: over the game, in a stop
WHO = {'you': '#FFD21F', 'friend': '#4FD6FF', 'game': '#FFFFFF'}       # single words: one colour per speaker
STORY_BAND = (0.12, 0.76, 0.88, 0.97)      # where games write what their characters say


# ---------------------------------------------------------------- the shelf

def home():
    return CACHE / 'fun'


def shelf(everything=False):
    """[row] of the shelf: his own folder first, then what was collected (funlib.py: the library's tables). A row taken off ('gone') stays
    there, so it never comes back. ('in' and 'out' are the seconds a clip starts and ends.)"""
    rows = [r for r in funlib.rows() if everything or not (r.get('gone') or r.get('out') is True)]
    return mine() + [r for r in rows if everything or Path(r['path']).exists()] + own_sounds()


def by_id(name):
    return next((r for r in shelf() if r['id'] == name), None)


def save(row):
    """Writes one row; two windows adding at the same time wait for each other (the database does that)."""
    return funlib.put(row)


def slug(text):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', str(text).lower())).strip('-')[:40] or 'thing'


def mine():
    """His own folder: settings "fun_folder", one folder per feeling, any picture, clip or sound in it."""
    f = settings().get('fun_folder')
    root = Path(f).expanduser() if f else None
    if not root or not root.is_dir():
        return []
    return _measured(root, MEDIA + SOUNDS, 'mine.json', lambda p: {'id': 'my-' + slug(p.stem), 'name': p.stem, 'what': p.stem, 'mine': True, 'source': 'your own folder'})


def own_sounds():
    """EditKaro's sounds folder (its free starter sounds, and whatever he put there), offered here too."""
    from .polish import folder
    root = Path(folder('sounds'))
    if not root.is_dir():
        return []

    def named(p):
        name = re.sub(r'^mixkit-|-\d+$', '', p.stem)
        return {'id': 'snd-' + slug(name), 'name': name, 'what': name.replace('-', ' '), 'source': "EditKaro's sounds folder"}
    return _measured(root, SOUNDS, 'sounds.json', named)


def _measured(root, kinds, memory, named):
    """The rows of a folder with one folder per feeling; each file is measured once."""
    old = {r['path']: r for r in (load_json(home() / memory, {}) or {}).get('rows') or []}
    rows = []
    for p in sorted(q for q in root.rglob('*') if q.suffix.lower() in kinds):
        feel = p.parent.name.lower() if p.parent != root else 'funny'
        r = old.get(str(p))
        if not r or r.get('size') != p.stat().st_size:
            r = {**measure(p), **named(p), 'feeling': feel if feel in FEELINGS else MOOD_IS.get(feel, 'funny'), 'size': p.stat().st_size}
        rows.append(r)
    if rows != list(old.values()):
        home().mkdir(parents=True, exist_ok=True)
        save_json(home() / memory, {'rows': rows})
    return rows


def _probe(path):
    import json
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,pix_fmt,duration:format=duration', '-of', 'json', str(path)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    d = json.loads(r.stdout or '{}')
    v = next((s for s in d.get('streams') or [] if s.get('codec_type') == 'video'), {})
    return {'w': int(v.get('width') or 0), 'h': int(v.get('height') or 0), 'alpha': 'a' in str(v.get('pix_fmt') or '').replace('gray', '').replace('nv', ''),
            'dur': float((d.get('format') or {}).get('duration') or v.get('duration') or 0.0),
            'sound': any(s.get('codec_type') == 'audio' for s in d.get('streams') or [])}


def _pictures(path, a, dur, w, h, fps=6):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{a:.3f}', *(['-t', f'{dur:.3f}'] if dur else []), '-i', str(path), '-an', '-vf', f'fps={fps},scale={w}:{h}',
                        '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], capture_output=True)
    n = len(r.stdout) // (w * h * 3)
    return np.frombuffer(r.stdout, np.uint8, count=n * w * h * 3).reshape(n, h, w, 3)


def _bars(path, a, b):
    """The box between the bars baked into a clip, or None (also when it can't be measured: the clip is shown as it is)."""
    try:
        return fit.bars_around(path, a, b, home())
    except Exception:
        return None


def measure(path, a=0.0, b=None):
    """What a file is: a clip with a colour behind it (cut out when it is drawn), a full picture, a sticker or a sound; where in the
    picture its subject is; its sound, how loud, and when it hits."""
    from .polish import SR, _decode, max_momentary
    path, out = Path(path), {'path': str(path)}
    if path.suffix.lower() in SOUNDS:
        out['kind'] = 'sound'
    elif path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.gif'):
        from PIL import Image
        im = Image.open(path)
        out.update(kind='sticker', w=im.width, h=im.height, moves=getattr(im, 'n_frames', 1) > 1,
                   see_through=im.convert('RGBA').getchannel('A').getextrema()[0] < 250)
        return out
    p = _probe(path)
    dur = (min(b, p['dur']) if b else p['dur']) - a
    out.update(**({'in': round(a, 2), 'out': round(a + dur, 2)} if a or b else {}), s=round(dur, 2))
    if out.get('kind') != 'sound':
        w, h = 160, max(2, round(160 * p['h'] / max(1, p['w'])) // 2 * 2)
        pics = _pictures(path, a, dur, w, h)
        key = fd.screen_of(pics[::3]) if len(pics) else None
        left, top, right, low = 0, 0, w, h                      # (the picture between its bars, in the small copy)
        if not key and len(pics) and (bars := _bars(path, a, a + dur)):         # a green clip with black bars at its sides: the green is between them
            k = w / p['w']
            left, top = (int(np.ceil(v * k)) + (1 if v else 0) for v in bars[:2])
            right, low = (int((v + n) * k) - (1 if v + n < full else 0) for v, n, full in zip(bars[:2], bars[2:], (p['w'], p['h'])))
            key = fd.screen_of(pics[::3, top:low, left:right])
        out.update(kind='clip' if key else 'full', w=p['w'], h=p['h'], **({'key': key} if key else {}))
        if key:                                                 # where its subject is, and from when to when
            c = np.array([int(key[k:k + 2], 16) for k in (5, 3, 1)], np.int16)
            solid = np.zeros(pics.shape[:3], bool)
            solid[:, top:low, left:right] = np.abs(pics[:, top:low, left:right].astype(np.int16) - c).sum(3) > 110
            some = solid.reshape(len(pics), -1).mean(1) > 0.01
            box = solid[some].mean(0) > 0.02 if some.any() else np.ones((h, w), bool)
            ys, xs = np.nonzero(box)
            if len(ys):
                f = p['w'] / w
                x0, y0 = max(int(left * f), int((xs.min() - 2) * f)), max(int(top * f), int((ys.min() - 2) * f))
                x1, y1 = min(p['w'], int(right * f), int((xs.max() + 3) * f)), min(p['h'], int(low * f) if low < h else p['h'], int((ys.max() + 3) * f))
                out['crop'] = [x0, y0, (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2]
            if some.any():
                first, last = int(np.argmax(some)), len(some) - int(np.argmax(some[::-1]))
                out['in'], out['out'] = round(a + max(0, first - 1) / 6, 2), round(a + min(dur, (last + 1) / 6), 2)
                out['s'] = round(out['out'] - out['in'], 2)
        else:                                                   # 1 January 2027: does it come up out of black?
            out['bright_s'] = funbright.look(path, a, dur)
    if p['sound']:
        lo, n = float(out.get('in') or a), float(out['s'])
        x = _decode(path)[int(lo * SR):int((lo + n) * SR)]
        amp = float(np.abs(x).max()) if len(x) else 0.0
        if amp > 0.01:
            first_sound = np.nonzero(np.abs(x) > 0.1 * amp)[0][0]
            out.update(sound=True, from_s=round(float(first_sound) / SR, 3), peak_s=round(int(np.argmax(np.abs(x))) / SR, 3), norm_db=round(float(-20 * np.log10(amp)), 2),
                       max_m=loud if (loud := max_momentary(path, lo, n)) is None else round(float(loud), 2))
    return out


def fetch(link):
    """A link's clip, small enough (720p) -> the file. Kept in fun/files."""
    from . import youtube
    d = home() / 'files'
    d.mkdir(parents=True, exist_ok=True)
    vid = youtube.key_of([link])[0] or slug(link)
    name = re.sub(r'[^A-Za-z0-9_-]', '-', str(vid))
    old = next((p for p in d.glob(f'{name}.*') if p.suffix.lower() in MEDIA + SOUNDS), None)
    if old:
        return old
    r = youtube.run('-f', 'bv*[height<=720][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=720]+ba/b', '--merge-output-format', 'mp4', '--no-playlist',
                    '-o', str(d / f'{name}.%(ext)s'), link, timeout=300)
    got = next((p for p in d.glob(f'{name}.*') if p.suffix.lower() in MEDIA + SOUNDS), None)
    if not got:
        raise RuntimeError(((r.stderr or '').strip().splitlines() or ['nothing came'])[-1][:200])
    return got


def add(src, name, feeling, what='', a=None, b=None, tags=(), kind=None, checked=True, quiet=False):
    """One thing onto the shelf. -> its row."""
    if feeling not in FEELINGS:
        die(f"feeling must be one of {', '.join(FEELINGS)}")
    link = str(src) if re.match(r'https?://', str(src)) else None
    f = fetch(link) if link else Path(src)
    if not f.exists():
        die(f'no file {f}')
    m = measure(f, float(a or 0.0), b)
    if kind == 'sound' and m.get('sound'):
        m = {k: v for k, v in m.items() if k not in ('w', 'h', 'crop', 'key')} | {'kind': 'sound'}
    row = {**m, 'id': slug(name), 'name': name, 'feeling': feeling, 'what': what or name, 'tags': list(tags), 'source': link or 'a file of yours',
           'added': datetime.date.today().isoformat(), 'checked': bool(checked)}
    save(row)
    if not quiet:
        print('-> on the shelf: ' + line_of(row))
    return row


def line_of(r):
    size = r['kind'] if r['kind'] in ('sound', 'music') else {'clip': 'over the game', 'full': 'fills the picture', 'sticker': 'sticker'}[r['kind']] + (', all over the picture' if r.get('fill') else '')
    return (f"{r['id']:<28} {r['feeling']:<9} {size}{', with its sound' if r.get('sound') and r['kind'] not in ('sound', 'music') else ''}"
            f"{', %.1f s' % r['s'] if r.get('s') else ''}: {r['what']}" + (' (yours)' if r.get('mine') else ''))


def find(words, rows=None):
    """The rows that fit these words or this feeling, the best first."""
    rows = shelf() if rows is None else rows
    ws = [w for w in re.split(r'\W+', str(words).lower()) if w]

    def score(r):
        text = ' '.join([r['id'], r['name'], r['what'], r.get('words') or '', *r.get('tags', [])]).lower()
        return sum(3 if w == r['feeling'] or w in (r.get('moments') or []) else 1 if w in text else 0 for w in ws) + (0.5 if r.get('mine') else 0)
    got = [(score(r), r) for r in rows]
    order = {r['id']: k for k, r in enumerate(funlib.in_order([r for s, r in got if s >= 1]))}
    return [r for s, r in sorted(got, key=lambda x: (-x[0], order.get(x[1]['id'], 0))) if s >= 1]


# ---------------------------------------------------------------- the plan

def on(pdir=None, timeline=None):
    """True, 'light' (no clips) or False. By itself only in a gaming video."""
    from . import gameviews
    want = settings().get('gaming_fun', True)
    p = load_json(Path(pdir) / 'project.json', {}) if pdir else {}
    want = (p or {}).get('gaming_fun', want)
    if want == 'light':
        return 'light'
    if want in (False, None) or str(want).lower() in ('false', 'off', 'no', 'none'):
        return False
    return bool(timeline is None or gameviews.on(timeline))


def entertaining(pdir):
    """EK-041: a video made to be fun (the default for one made from a stream): the moment decides how much there is, no number. project.json
    "gaming_kind": "walkthrough" = the numbers of before; settings "gaming_entertainment": false = every video as before."""
    p = (load_json(Path(pdir) / 'project.json', {}) or {}) if pdir else {}
    if p.get('gaming_kind'):
        return p['gaming_kind'] == 'entertainment'
    return settings().get('gaming_entertainment', True) is not False and bool(p.get('stream'))


def is_stop(it, row=None):
    if it.get('stop') is not None:
        return bool(it['stop'])
    return it.get('kind') in STOPS or bool(it.get('kind') == 'meme' and row and row['kind'] == 'full')


def events(pdir, timeline):
    """{'F03': seconds, 'X1': seconds}: what code measured, for an anchor {"event": "F03"}."""
    from . import gameviews
    if not gameviews.on(timeline):
        return {}
    out = {m['id']: m['t'] for m in gameviews.moments(pdir, timeline) if m.get('t') is not None}
    out.update({x['id']: x['t'] for x in gameviews.tries(pdir, timeline) if x.get('t') is not None})
    return out


def quiet_from(speech, t, most=MAY_MOVE_S):
    """The first moment from t at which nobody is in the middle of a word or sentence, None when that is more than `most` away."""
    for a, b in speech:
        if a < t - 0.02 < b - 0.04:
            t = b + 0.02 if b + 0.02 - t <= most else None
            break
    return t


PAUSE_S = 0.8            # a pause this long in the recording ends a sentence (transcribe.sentences)
COVERED_S = 0.3            # so long the colour of a chapter card needs until it covers the picture (measured on a drawn one: 0.27; its name comes at jokes.HITS)
NEXT_SCENE_S, INTO_IT_S = 2.0, 0.5      # a join is a new scene when the recording jumps so far; a stop that falls so little into it belongs to the scene before


def scene_ends(timeline):
    """The clean seconds where another scene begins: the recording jumps by more than NEXT_SCENE_S there, or back."""
    fps, out = float(rate(timeline['fps'])), []
    v1 = sorted((x for x in (timeline.get('tracks') or {}).get('V1') or [] if 'rec_f' in x), key=lambda x: x['rec_f'])
    for a, b in zip(v1, v1[1:]):
        if a.get('media') != b.get('media') or not -0.1 <= float(b.get('src_in') or 0.0) - float(a.get('src_out') or 0.0) <= NEXT_SCENE_S:
            out.append(b['rec_f'] / fps)
    return out


def cut_ends(timeline, words):
    """The clean seconds where the cut joined two pieces, however little lies between them, and the sentence before it is over: its last word ends one, or
    he paused there in the recording. (Right after it somebody may talk on at once: the ear hears one stream of words, the join is still a place to stop.)"""
    from .common import is_sentence_end
    from .polish import word_span
    fps = float(rate(timeline['fps']))
    v1 = sorted((x for x in (timeline.get('tracks') or {}).get('V1') or [] if 'rec_f' in x), key=lambda x: x['rec_f'])
    joins = [b['rec_f'] / fps for a, b in zip(v1, v1[1:]) if a.get('media') != b.get('media') or abs(float(b.get('src_in') or 0.0) - float(a.get('src_out') or 0.0)) > 0.02]
    said = sorted((b, k) for k, w in enumerate(words) for a, b in [word_span(timeline, w)] if a is not None)
    out, i = [], -1
    for x in joins:
        while i + 1 < len(said) and said[i + 1][0] <= x + 0.03:
            i += 1
        if i < 0:
            continue
        k = said[i][1]
        if words[k].get('ends') or is_sentence_end(words[k]['w']) or k + 1 >= len(words) or words[k + 1]['s'] - words[k]['e'] >= PAUSE_S:
            out.append(x)
    return out


def stop_at(t, word, speech, ends, joins=()):
    """Where the video may stop for something at t (word: where the moment itself is): the next place at which nobody is in the middle of a sentence. When
    the scene of that moment ends before that, its end: else the first picture of the next scene stood there (31 Dec 2026). Else a join of the cut (joins:
    `cut_ends`), when somebody talks on right after it: the stop lies exactly on it, so no picture of the next piece is seen before it. None = no such place near."""
    q = quiet_from(speech, t)
    end = next((x for x in ends if word - 0.05 <= x and t - INTO_IT_S < x < (t + MAY_MOVE_S if q is None else q)), None)
    if end is None and (q is None or q > t + 0.02):
        end = min((x for x in joins if word - 0.05 <= x and t - INTO_IT_S < x < (t + MAY_MOVE_S if q is None else q)), key=lambda x: abs(x - t), default=None)
    return q if end is None else end


def after_the_line(pdir, timeline, t, q, speech, ends, joins, said=None):
    """EK-055: where the video stops when the game still has its line on the picture at q (`stop_at`'s place for something at t): as soon as that line is gone and
    nobody is in the middle of a sentence, at most MAY_MOVE_S after t in all. None = q is fine, or no such place is near."""
    from .gameheard import line_ends
    at = q
    for _ in range(3):
        end = line_ends(pdir, timeline, at, t + MAY_MOVE_S - at, said)
        if end is None:
            return at if at > q else None
        if end == float('inf'):
            return None
        end = min((x for x in ends if at < x <= end + 0.15), default=max(end, at))       # (never into the next scene)
        then = stop_at(end, end, speech, ends, joins)
        if then is None or then > t + MAY_MOVE_S + 0.02:
            return None
        if then <= end + 0.1:
            return then if then > q else None
        at = then                                           # (somebody talked on: does the game write again by then?)
    return None


def place_of(pdir, timeline, words=None):
    """place(t): where the video may stop at t or soon after it (`stop_at`, as `resolve` does it), or None."""
    from .polish import speech_spans
    words = words if words is not None else load_json(Path(pdir) / 'transcript' / 'words.json') or []
    speech, ends = speech_spans(words, timeline, join=0.12), scene_ends(timeline)
    joins = cut_ends(timeline, words) if for_new(pdir, 'stop_at_joins', settings()) else ()
    return lambda t: stop_at(t, t, speech, ends, joins)


def resolve(pdir, plan, timeline, anchor, words=None):
    """What each "fun" entry of polish.json is: (jobs, problems, notes). A job: the entry with t (clean seconds), s, stop, row."""
    from .polish import speech_spans
    from .polish import word_span
    items = plan.get('fun') or []
    problems, notes, jobs = [], [], []
    if not isinstance(items, list):
        return [], ['"fun" must be a list'], []
    from . import funjokes, gameheard
    of_game = None                                          # (what the game writes: read once, and only when something stops)
    items, more_problems, more_notes = funjokes.settle(pdir, items)       # EK-045: of a joke with several ideas the one the judge chose
    problems, notes = problems + more_problems, notes + more_notes
    rows = {r['id']: r for r in shelf()} if any(x.get('item') or x.get('kind') == 'music' or x.get('then') for x in items if isinstance(x, dict)) else {}
    ev = events(pdir, timeline) if any((x.get('anchor') or {}).get('event') or isinstance(x.get('until'), dict) and x['until'].get('event') for x in items if isinstance(x, dict)) else {}
    words = words if words is not None else load_json(Path(pdir) / 'transcript' / 'words.json') or []
    speech = speech_spans(words, timeline, join=0.12)
    total, seen, look, ends = float(timeline['duration']), set(), look_of(pdir), scene_ends(timeline)
    joins = cut_ends(timeline, words) if for_new(pdir, 'stop_at_joins', settings()) else ()
    chosen, bright = {x.get('item') for x in items if isinstance(x, dict)}, funbright.on(pdir)
    for k, it in enumerate(items, 1):
        name = str(it.get('id') or f'U{k}')
        if name in seen:
            problems.append(f'{name}: this id is there twice')
        seen.add(name)
        kind, an = it.get('kind'), it.get('anchor') or {}
        if kind not in KINDS:
            problems.append(f"{name}: kind must be one of {', '.join(KINDS)}")
            continue
        row = rows.get(it.get('item')) if it.get('item') else None
        if it.get('item') and not row:
            near = ', '.join(r['id'] for r in find(it['item'], list(rows.values()))[:4])
            problems.append(f"{name}: \"{it['item']}\" is not on the shelf" + (f' (near: {near})' if near else '') + ': python run.py fun')
            continue
        if kind == 'music' and not row:                      # "mood": the piece of that mood his last videos didn't have
            if it.get('mood') not in funlib.MOODS:
                problems.append(f"{name}: \"mood\" ({', '.join(funlib.MOODS)}) or \"item\": which music")
                continue
            row = next((r for r in funlib.in_order([r for r in rows.values() if r['kind'] == 'music' and r['feeling'] == it['mood']], Path(pdir).name) if r['id'] not in chosen), None)
            if not row:
                notes.append(f"{name}: no {it['mood']} music on the shelf that isn't in this video already: skipped")
                continue
            chosen.add(row['id'])
        if kind in ('meme', 'sound') and not row:
            problems.append(f'{name}: "item": which one from the shelf (python run.py fun)')
            continue
        other = rows.get(it['with']) if kind == 'meme' and it.get('with') else None
        if kind == 'meme' and it.get('with') and (other or {}).get('kind') not in ('sound', 'music'):
            problems.append(f"{name}: \"with\": \"{it['with']}\" is not a sound on the shelf (python run.py fun --find ...)")
            continue
        pick = rows.get(it['then']) if it.get('then') else None
        if it.get('then') and (it.get('design') != 'choice' or (pick or {}).get('kind') != 'sound'):       # (1 Jan 2027: the sound of the pick)
            problems.append(f"{name}: \"then\" is the short sound of a \"choice\" when the option is taken: " + (f"\"{it['then']}\" is not a sound on the shelf (python run.py fun --find ...)" if it.get('design') == 'choice' else 'this entry has none'))
            continue
        if it.get('begin') is not None:                      # (only the clip's last words: from this second of it on)
            row = funbright.later(row, it['begin']) if kind in ('meme', 'sound') and isinstance(it['begin'], (int, float)) and 0 <= it['begin'] else None
            if not row:
                problems.append(f'{name}: "begin" is the second of the clip it starts at, with half a second left at least (memes and sounds only)')
                continue
        if kind == 'meme' and bright:                        # (from its first bright picture on)
            row = funbright.begun(row, other)
        if it.get('with_faces') is not None and (it['with_faces'] not in ('left', 'right') or kind != 'meme' or row['kind'] != 'full' or not (timeline.get('gaming') or {}).get('webcam')):
            problems.append(f'{name}: "with_faces" is "right" or "left" (the side the one in the clip looks or points to), on a meme that fills the picture, in a video with a webcam')
            continue
        if it.get('faces_at') is not None and (not isinstance(it['faces_at'], (int, float)) or not -30 <= it['faces_at'] <= 5):
            problems.append(f'{name}: "faces_at" is where their faces are taken from, in seconds from the stop (-30 to 5; left out: the seconds just before it)')
            continue
        if kind == 'look' and it.get('look') not in fs.LOOKS:
            problems.append(f"{name}: \"look\" must be one of {', '.join(fs.LOOKS)}")
            continue
        if kind in ('emoji', 'joke', 'comment', 'title') and not str(it.get('text') or '').strip():
            problems.append(f'{name}: "text" is missing')
            continue
        if wrong := jokes.problems_of(it):
            problems += [f'{name}: {x}' for x in wrong]
            continue
        if kind == 'comment' and len(it['text']) > 160:
            problems.append(f'{name}: the comment is longer than 160 letters: its best sentence only')
        if kind == 'joke' and len(it['text']) > 60:
            problems.append(f'{name}: "{it["text"]}" is longer than 60 letters: nobody reads it in time')
        if kind == 'title' and (len(it['text']) > 40 or len(str(it.get('kicker') or '')) > 40):
            problems.append(f'{name}: a title and its "kicker" have at most 40 letters each')
        got = None
        if kind == 'endcard':                                # (the video's end: nothing to look for)
            t, w = total, None
        elif an.get('event'):
            if an['event'] not in ev:
                problems.append(f"{name}: no event {an['event']} (his reactions F.., the fails X.. of polish-input.txt)")
                continue
            t, w = float(ev[an['event']]), None
        else:
            got = anchor(an)
            if isinstance(got, str):
                problems.append(f'{name}: {got}')
                continue
            if got is None:
                notes.append(f'{name}: "{an.get("say")}" was cut out of the clean video: skipped')
                continue
            t, w = (got['t'] if kind in ('words', 'emoji', 'sound', 'look', 'title') else got['t_word_end']), got['words']
        after = it.get('after', 0.0)
        if not isinstance(after, (int, float)) or not AFTER[0] <= after <= AFTER[1]:
            problems.append(f'{name}: "after" must be {AFTER[0]:g} to {AFTER[1]:g} seconds')
            continue
        moment, t = t, max(0.0, t + float(after))
        s = float(it.get('s') or look.get(f'{kind}_s', LENGTH.get(kind, 1.0)))
        if it.get('design') in jokes.DESIGNS and kind != 'endcard':          # EK-043: a report or a bill takes longer to read than three words
            s = max(s, jokes.DESIGNS[it['design']]['s']) if not it.get('s') else s
        if row and row.get('s') and kind in ('meme', 'sound') and row['kind'] != 'sticker':     # (a freeze goes on after its boom)
            s = min(s if it.get('s') else LONGEST['meme'], float(row['s']))
        s = min(s, LONGEST.get(kind, 8.0))
        stop = is_stop(it, row)
        job = {**it, 'id': name, 'stop': stop, 'row': row, 's': round(s, 3), **({'item': row['id']} if row else {}), **({'heard': other} if other else {}), **({'pick': pick} if pick else {})}
        if kind == 'comment':
            i0 = w[0] if w else next((i for i, x in enumerate(words) if (word_span(timeline, x)[0] or 0.0) >= t), 0)
            from . import chat
            if not fs.real_comment(it['text'], ' '.join(x['w'] for x in words[max(0, i0 - 60):i0 + 40]), chat.texts(pdir)):
                problems.append(f'{name}: "{it["text"][:50]}" is not in the stream\'s chat and he doesn\'t read it out there: a comment is never made up')
                continue
        if kind == 'words' and str(it.get('text') or '').strip():      # EK-053: words nobody in the room said: a line of the game that is hard to hear
            job['list'] = spread(it['text'], float(it['s']) if it.get('s') else None)
            job['s'] = job['list'][-1][1]
        elif kind == 'words':
            ln = [i for i in range(w[0], w[1] + 1)] if an.get('say') else [i for i in range(w[0], len(words)) if words[i]['e'] <= words[w[0]]['s'] + 6]
            at = [(word_span(timeline, words[i]), words[i]['w']) for i in ln]
            at = [(a, b, x) for (a, b), x in at if a is not None and a >= t - 0.02]
            if not at:
                problems.append(f'{name}: no words there')
                continue
            job['list'] = [[round(a - at[0][0], 3), round((at[j + 1][0] if j + 1 < len(at) and at[j + 1][0] - b < 0.4 else b + 0.15) - at[0][0], 3),
                            clean_word(x)] for j, (a, b, x) in enumerate(at)]
            t, job['s'] = at[0][0], job['list'][-1][1]
        if stop and kind != 'endcard':
            q = stop_at(t, min(moment, t), speech, ends, joins)
            if q is None:
                problems.append(f'{name}: the video would stop in the middle of what is said at {fmt_ts(t)}: anchor it on the last word of the sentence')
                continue
            if q > t + 0.1:
                notes.append(f'{name}: at {fmt_ts(t)} somebody is in the middle of a sentence: the video stops at {fmt_ts(q)}, when it is over ({q - t:.1f} s later)')
            if of_game is None:
                of_game = gameheard.lines(pdir) if timeline.get('gaming') and for_new(pdir, 'stop_after_game_line', settings()) else []
            later = after_the_line(pdir, timeline, t, q, speech, ends, joins, of_game) if of_game and it.get('at_once') is not True else None
            if later is not None:
                notes.append(f'{name}: at {fmt_ts(q)} a line of the game still stands on the picture: the video stops at {fmt_ts(later)}, when it is over ({later - q:.1f} s later; "at_once": true = not)')
                q, job['line_over'] = later, True
            t = q
        elif not stop and row and row.get('talks') and it.get('sound', True) and sum(min(b, t + s) - max(a, t) for a, b in speech if b > t and a < t + s) > 0.35:
            problems.append(f"{name}: {row['id']} talks and so do you at {fmt_ts(t)}: \"stop\": true (the video waits for it), or \"sound\": false")
        if stop and total - 0.3 <= t <= total + 1.0:       # the video's last picture: it stops there and ends with it
            t = total
        elif t >= total - 0.3:
            notes.append(f'{name}: after the end of the video: skipped')
            continue
        job['t'] = round(t, 3)
        jobs.append(job)
    if any(j['kind'] == 'title' for j in jobs) and for_new(pdir, 'title_at_join', settings()):
        notes += under_the_join(jobs, ends)
    jobs.sort(key=lambda j: j['t'])
    for j in [j for j in jobs if j['kind'] == 'music']:
        end = _until(j, jobs, timeline, speech, anchor, ev, notes)
        if isinstance(end, str):
            problems.append(f"{j['id']}: {end}")
            jobs.remove(j)
        else:
            j['s'] = round(min(LONGEST['music'], total - j['t'], end - j['t']), 3)
    return jobs, problems, notes


def spread(text, s=None):
    """A "words" entry with its own text: two or three short words at a time, each as long as it takes to say: [[from, to, 'JUST TELL'], ...]. s: how long the whole line takes."""
    some = []
    for w in str(text).split():
        if some and len(some[-1]) + 1 + len(w) <= 12 and not re.search(r'[.!?…]$', some[-1]):
            some[-1] += ' ' + w
        else:
            some.append(w)
    size = [len(x) + 3 for x in some]
    s = min(LONGEST_LINE_S, s or max(0.8, 0.06 * sum(size)))
    at, out = 0.0, []
    for x, n in zip(some, size):
        out.append([round(at, 3), round(at + s * n / sum(size), 3), re.sub(r'[.,;:]+$', '', x).upper()])
        at += s * n / sum(size)
    return out


def under_the_join(jobs, ends):
    """A chapter card (a title with "design": "title") on the first word of a new scene: that scene stood there for a moment before the colour had crossed the
    picture (31 Dec 2026: "the game blinks"). It starts so much earlier that the jump itself lies under the colour, where a hand would put it. Not when "after"
    is given, and never over another text or a place where the video stops. Settings "title_at_join". -> notes"""
    out = []
    for j in jobs:
        if j['kind'] != 'title' or j.get('after') or jokes.design_of(j) != 'title':
            continue
        x = max((e for e in ends if e <= j['t'] + 0.02), default=None)
        if x is None or j['t'] - x >= INTO_IT_S or x < COVERED_S or any(x - COVERED_S < e < x - 0.02 for e in ends):
            continue
        t = round(x - COVERED_S, 3)
        if any(t - 0.02 < o['t'] <= x + 0.02 if o['stop'] else o['t'] < j['t'] + 0.02 and o['t'] + o['s'] > t for o in jobs if o is not j and o['kind'] not in ('sound', 'music')):
            continue
        out.append(f"{j['id']}: its scene begins {max(0.0, j['t'] - x):.1f} s before its word: the card starts at {fmt_ts(t)} already, so the jump lies under its colour (\"after\": another place)")
        j['t'] = t
    return out


def _until(j, jobs, timeline, speech, anchor, ev, notes=None):
    """The clean second a piece of music ends. "until": seconds; {"line", "say"}: with that word; {"event": "F03"}; "U7": 0.3 s before that joke;
    "next": when he speaks again after a pause; "scene": the end of this scene."""
    want, t = j.get('until'), j['t']
    if want is None or isinstance(want, (int, float)):
        end = t + float(want or j.get('s') or LENGTH['music'])
    elif isinstance(want, dict):
        if want.get('event'):
            if want['event'] not in ev:
                return f"no event {want['event']}"
            end = float(ev[want['event']])
        else:
            got = anchor(want)
            if isinstance(got, str):
                return got
            if got is None:
                end = t + LENGTH['music']
                if notes is not None:
                    notes.append(f"{j['id']}: the word it should end on (\"{want.get('say') or want.get('line')}\") was cut out of the video: it plays {LENGTH['music']:g} s now, to {fmt_ts(end)}. \"until\": another place")
            else:
                end = got['t_word_end']
    elif want == 'next':
        end = next((a for (_, b0), (a, _) in zip(speech, speech[1:]) if a > t + 1.0 and a - b0 >= 1.0), t + LENGTH['music'])
    elif want == 'scene':
        fps, v1 = float(rate(timeline['fps'])), timeline['tracks']['V1']
        end = next((b['rec_f'] / fps for a, b in zip(v1, v1[1:]) if b['rec_f'] / fps > t + 1.0 and (a.get('media') != b.get('media') or abs(b['src_in'] - a['src_out']) > SCENE_GAP_S)),
                   float(timeline['duration']))
    else:
        hit = next((x for x in jobs if x['id'] == want), None)
        if not hit:
            return f'"until": "{want}" is not another one of this list, "next" or "scene"'
        end = hit['t'] - fs.BEFORE_HIT
    return end if end > t + 0.8 else f'it would play {max(0.0, end - t):.1f} s only: "until" comes too soon after its start'


def _often(jobs):
    """EK-053: one design that carries a whole video (ten phone messages in seven minutes, and the owner was tired of them)."""
    of = [j['design'] for j in jobs if j['kind'] in ('joke', 'freeze', 'black') and j.get('design') not in (None, '', 'dry', 'plain') and j.get('text') and not j.get('running')]      # (quiet letters on the best picture are no drawing: what he likes best)
    return [f'the design "{d}" is used {n} times, {n} of {len(of)} drawn jokes: after the third time a viewer sees the drawing, not the joke; a clip, another thing of the scene, or no drawing at all'
            for d in dict.fromkeys(of) if (n := of.count(d)) > 3 and n * 4 > len(of)]


def _free_check(pdir, jobs):
    """What still holds when no number does (EK-041): one thing on the picture at a time, a sound with every freeze, black cut and written joke,
    a plain effect not over and over, and nothing his last videos had when there is something else."""
    problems, notes, late, every = [], [], funlib.lately(Path(pdir).name), None
    shown = [j for j in jobs if j['kind'] not in ('sound', 'music') and not j['stop']]
    for a, b in zip(shown, shown[1:]):
        if b['t'] < a['t'] + a['s'] - 0.02:
            problems.append(f"{b['id']} starts while {a['id']} is still on the picture ({fmt_ts(b['t'])}): one after the other, or put both into one "
                            '("text" on a look, "label" on a meme)')
    for a, b in zip(tunes := [j for j in jobs if j['kind'] == 'music'], tunes[1:]):
        if b['t'] < a['t'] + a['s'] - 0.02:
            problems.append(f"{b['id']}: {a['id']} still plays at {fmt_ts(b['t'])}: one piece of music at a time (\"until\")")
    for j in jobs:
        if j['kind'] in SILENT and not j.get('row') and j.get('sound') is not False:
            problems.append(f"{j['id']}: a {'written joke' if j['kind'] == 'joke' else 'frozen picture' if j['kind'] == 'freeze' else 'black cut'} without a sound: \"item\" (python run.py fun "
                            '--find "<feeling>"), or "sound": false when the silence is the joke')
        if j['kind'] == 'meme' and j['stop'] and j['s'] > HUSH_S and not (j.get('row') or {}).get('sound') and not j.get('heard') and j.get('sound') is not False:
            problems.append(f"{j['id']}: {j['item']} is a clip without sound, and the video stops for it: \"with\": a sound from the shelf (python run.py fun --find \"<feeling>\"), or \"sound\": false "
                            'when the silence is the joke')
        if j.get('item') in late and not j.get('running') and j.get('row') and not (j['kind'] != 'meme' and float(j['row'].get('s') or 9) <= PLAIN_S) and not j['row'].get('mine'):
            every = shelf() if every is None else every      # (every file of it is looked for: once, not once for each thing)
            like = [r['id'] for r in funlib.in_order([r for r in every if r['kind'] == j['row']['kind'] and r['feeling'] == j['row']['feeling'] and r.get('state') != 'fading'], Path(pdir).name)
                    if r['id'] not in late and all(r['id'] != x.get('item') for x in jobs)][:3]
            notes.append(f"{j['id']}: {j['item']} was in {late[j['item']]} too" + (f": another one? {', '.join(like)}" if like else ''))
    plain = {}
    for j in jobs:
        if j.get('row') and j['row']['kind'] == 'sound' and float(j['row'].get('s') or 9) <= PLAIN_S:
            if j['t'] - plain.get(j['item'], -99.0) < PLAIN_APART_S:
                problems.append(f"{j['id']}: the sound {j['item']} played {j['t'] - plain[j['item']]:.0f} s before: another one, or none")
            plain[j['item']] = j['t']
    from . import funquiet
    notes += funquiet.notes(pdir, jobs)                     # a line of its own for every picture that stands without a sound
    strict = [f"{j['id']} ({j['item']})" for j in jobs if (j.get('row') or {}).get('strict')]
    if strict:
        notes.append(f"from an owner known to be strict: {', '.join(strict)}: a claim on the video is likelier (he said: use it when the moment needs it)")
    return problems, notes


def clean_word(x):
    return re.sub(r'^[^\w]+|[^\w?!]+$', '', str(x)).upper()


def look_of(pdir):
    """EK-037: the lines of his gaming card in use for this video ({} = LENGTH and PER_MIN as they are written here)."""
    from . import stylekinds
    return stylekinds.in_use('gaming', pdir)


def per_minute(look):
    """At most so many of each kind a minute. (All of them together stay under ALL_PER_MIN: a card changes the mix, it never makes it loud.)"""
    return {k: look.get(f'fun_{k}', v) for k, v in PER_MIN.items()}


def _not_in_this_mode(pdir, items, jobs, timeline):
    """EK-048: drawn jokes, music and looks this video goes without (settings "joke_designs", "gaming_music_looks", or its mode). What he asked for
    ("asked": true on it) and what was built before the mode changed stays. -> problems"""
    out, cfg = [], settings()
    letters = modes.value(pdir, 'joke_designs', cfg) is False
    quiet = modes.value(pdir, 'gaming_music_looks', cfg) is False
    if not (letters or quiet):
        return out
    asked = {str(x.get('id')) for x in items if isinstance(x, dict) and x.get('asked')}
    there = {str(x.get('id')) for x in [*(timeline.get('stops') or []), *(y for k in ('V6', 'A2') for y in (timeline.get('tracks') or {}).get(k) or [])]}
    for j in jobs:
        if str(j['id']) in asked | there:
            continue
        if quiet and j['kind'] in ('music', 'look'):
            out.append(f"{j['id']}: no {'music' if j['kind'] == 'music' else 'effects over the picture'} in this video ({modes.why(pdir, 'gaming_music_looks')}): take it out (he asked for it himself: \"asked\": true)")
        if letters and j.get('design') in jokes.THINGS:
            out.append(f"{j['id']}: written jokes are plain letters in this video ({modes.why(pdir, 'joke_designs')}): no \"design\": \"{j['design']}\" (he asked for it himself: \"asked\": true)")
    return out


def check(pdir, plan, timeline, anchor, words=None):
    """`polish --check`'s part: (problems, notes); how the rules of gaming.md, "The fun", are kept."""
    if not plan.get('fun'):
        return [], []
    with funlib.once():
        return _check(pdir, plan, timeline, anchor, words)


def _check(pdir, plan, timeline, anchor, words):
    want = on(pdir, timeline)
    if not want:
        return [], [f"the fun layer is off for this video: the {len(plan['fun'])} in polish.json are left out"]
    from . import funjokes
    if funjokes.open_ones(pdir, plan['fun']):               # EK-045: before the judge every idea must be one that can be built
        return funjokes.check_all(pdir, plan, lambda p: check(pdir, p, timeline, anchor, words))
    jobs, problems, notes = resolve(pdir, plan, timeline, anchor, words)
    minutes, free = max(1.0, float(timeline['duration']) / 60), entertaining(pdir)
    big = [j for j in jobs if j['kind'] not in ('words', 'sound', 'music', 'endcard')]
    more_problems, more_notes = tm.check(jobs)
    problems, notes = problems + more_problems, notes + more_notes
    from . import funnow
    more_problems, more_notes = funnow.check(jobs)          # EK-045: a trend needs its reason, an old one is named
    problems, notes = problems + more_problems, notes + more_notes
    asked = plan.get('_asked') or plan['fun']               # (while ideas wait for the judge the plan has one of each: what is counted is counted over all of them)
    if free and (alone := funjokes.single(asked, jobs, pdir)):
        notes.append(f"one idea only: {', '.join(alone)}: fine for a running joke and for what he asked for himself; every other written joke gets \"versions\", {funjokes.wanted(pdir)} ideas for the judge")
    problems += _not_in_this_mode(pdir, plan['fun'], jobs, timeline)
    from . import funmend, funtone
    if free:
        more_problems, more_notes = funtone.check(pdir, {**plan, 'fun': asked}, shelf(everything=True))      # EK-053: are the jokes made of what the video lives from?
        problems, notes = problems + more_problems, notes + more_notes + funmend.notes(pdir, timeline, jobs, plan) + ([] if '_asked' in plan else _often(jobs))
        more_problems, more_notes = _free_check(pdir, jobs)
        problems, notes, big = problems + more_problems, notes + more_notes, []
        from . import funseen
        from . import funshelves
        notes += funshelves.check(pdir, plan)              # EK-054: the film lines that were chosen, and are they in it?
        notes += funseen.check(pdir, plan, timeline)        # EK-052: did somebody look for the fun in the picture, and at the quiet stretches?
    for a, b in zip(big, big[1:]):
        end = a['t'] + (0 if a['stop'] else a['s'])
        if b['t'] - end < (APART_S if not b.get('with') else 0) and not (a['kind'] == 'flash' or b['kind'] == 'flash'):
            problems.append(f"{b['id']} comes {max(0.0, b['t'] - end):.1f} s after {a['id']} ({fmt_ts(b['t'])}): keep {APART_S:g} s, take the weaker one out")
    shown = []                                              # (one thing at a time lies over the game: the build leaves the second one out)
    for j in (x for x in jobs if not x['stop'] and x['kind'] not in ('sound', 'music')):
        if (other := next((x for x in shown if x['t'] < j['t'] + j['s'] - 0.04 and j['t'] < x['t'] + x['s'] - 0.04), None)):
            problems.append(f"{j['id']} and {other['id']} are on screen at the same time ({fmt_ts(j['t'])}): {j['id']} would be left out; move it, or make {other['id']} shorter")
        else:
            shown.append(j)
    uses = {}
    for j in jobs:
        key = (j.get('item') or (j['kind'], str(j.get('text') or '').lower())) if j['kind'] not in ('words', 'flash', 'freeze', 'black', 'look', 'endcard', 'title') else None
        if free and j['kind'] in ('sound', 'joke', 'emoji') and j.get('row') and float(j['row'].get('s') or 9) <= PLAIN_S:
            key = None                                       # (a boom, a pop: looked at in _free_check)
        elif free and j['kind'] in ('joke', 'emoji', 'comment') and j.get('item'):
            key = (j['kind'], str(j.get('text') or '').lower())       # (its words are the joke, not its sound)
        if key:
            uses.setdefault(key, []).append(j)
    for key, js in uses.items():
        if len(js) > 1 and not all(j.get('running') for j in js):
            problems.append(f"{js[1]['id']}: the same thing as {js[0]['id']}: once a video, or it is a running joke (\"running\": true on each, at most {RUNNING})")
        elif len(js) > RUNNING and not free:
            problems.append(f"{js[-1]['id']}: a running joke at most {RUNNING} times")
    for kind, most in () if free else per_minute(look_of(pdir)).items():
        n = sum(j['kind'] == kind for j in jobs)
        if n > max(1, round(most * minutes)):
            problems.append(f'{n} of "{kind}" in {minutes:.0f} minutes: at most {max(1, round(most * minutes))} (more than edited gaming videos have: it gets loud, not funny)')
    if len(big) > ALL_PER_MIN * minutes:
        problems.append(f'{len(big)} things in {minutes:.0f} minutes: at most {round(ALL_PER_MIN * minutes)}')
    if want == 'light':
        gone = [j['id'] for j in jobs if j['kind'] == 'meme']
        if gone:
            notes.append(f"\"gaming_fun\": \"light\": no clips: {', '.join(gone)} left out")
    from . import gaming
    lines = gaming.happened(pdir, timeline)['story']
    for j in jobs:
        if j['stop'] and not j.get('line_over') and any(-0.2 < j['t'] - t < 1.2 for t, _ in lines):
            notes.append(f"{j['id']}: a character of the game is speaking around {fmt_ts(j['t'])}: is the sentence over when the video stops?")          # (EK-055 waits for it by itself when that is near)
    from . import funplace, funwho, gameheard
    notes += funwho.notes(pdir, jobs)
    notes += gameheard.notes(pdir, timeline, jobs)          # EK-053: a joke about a line of the game nobody can hear
    notes += funplace.notes(pdir, plan, timeline, jobs, place_of(pdir, timeline, words))      # (a stop while his face is still coming closer)
    stops = [j for j in jobs if j['stop']]
    if stops:
        notes.append(f"the fun: {len(jobs)} thing(s); {len(stops)} stop the video, together {sum(j['s'] for j in stops):.0f} s longer")
    return problems, notes


# ---------------------------------------------------------------- where on the screen

def spot(w, h, avoid, prefer):
    """(cx, cy): where a thing w x h (shares) covers least of `avoid` ([(box, how bad)]); of equal places the first of `prefer`."""
    best = None
    for k, (cx, cy) in enumerate(prefer):
        cx, cy = min(max(cx, w / 2 + 0.02), 1 - w / 2 - 0.02), min(max(cy, h / 2 + 0.03), 1 - h / 2 - 0.03)
        box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        bad = 0.0
        for (x0, y0, x1, y1), much in avoid:
            bad += much * max(0.0, min(box[2], x1) - max(box[0], x0)) * max(0.0, min(box[3], y1) - max(box[1], y0)) / (w * h)
        if best is None or bad < best[0] - 0.02:
            best = (bad, cx, cy)
    return best[1], best[2]


PLACES = {'left': (0.22, 0.55), 'right': (0.78, 0.55), 'top': (0.5, 0.2), 'top-high': (0.5, 0.11), 'bottom': (0.5, 0.82), 'bottom-low': (0.5, 0.9), 'bottom-west': (0.32, 0.86),
          'bottom-east': (0.68, 0.86), 'center': (0.5, 0.5), 'top-left': (0.2, 0.25),
          'top-right': (0.8, 0.25), 'bottom-left': (0.2, 0.75), 'bottom-right': (0.8, 0.75)}
EDGES = {'edge-left': 0.2, 'edge': 0.5, 'edge-right': 0.8}      # somebody cut out at the waist stands ON the lower edge, never in the air (1 January 2027)


def avoid_at(timeline, t, s, story):
    """What must stay seen at that moment: his webcam (large when the picture is on it) and what the game writes."""
    from . import facemoves as fm
    from . import gameviews
    W, H, f = timeline['width'], timeline['height'], float(rate(timeline['fps']))
    out, cam = [], (timeline.get('gaming') or {}).get('webcam')
    if cam:
        box = (cam['x'] / W, cam['y'] / H, (cam['x'] + cam['w']) / W, (cam['y'] + cam['h']) / H)
        for v in gameviews.face_views(timeline):
            if v['rec_f'] < (t + s) * f and (v['rec_f'] + v['len_f']) > t * f and v.get('move'):
                box = fm.cam_at(cam, W, H, v.get('large') or fm.scale_of(cam, W, H, gameviews.share_of(), v['move']))
        out.append((box, 3.0))
    if any(t - 3 <= x <= t + s for x, _ in story):
        out.append((STORY_BAND, 2.0))
    return out


def fills(job):
    """Something that falls or flies over the whole picture (money, confetti): the shelf says so ("fill"), or the plan ("where": "fill")."""
    r = job.get('row') or {}
    return r.get('kind') in ('sticker', 'clip') and (job.get('where') == 'fill' or (bool(r.get('fill')) and not job.get('where')))


def shape(job, W, H):
    """(width, height) in shares of what a job draws."""
    kind, h = job['kind'], HIGH.get(job.get('size'), None)
    if kind == 'emoji':
        h = h or 0.22
        return h * H / W, h
    if kind == 'comment':
        pic = fs.comment_picture(job['text'], W, H)
        return pic.shape[1] / W, pic.shape[0] / H
    if kind in ('joke', 'words', 'title'):
        job = {**job, 'text': None} if kind == 'words' else job      # (two or three words at a time: the longest of them counts)
        h = {'small': 0.07, 'large': 0.13}.get(job.get('size'), TITLE_H if kind == 'title' else 0.095 if kind == 'joke' else 0.12)
        if tm.moves(job) or kind == 'title':                 # (measured, letter by letter: a comic font is wider, and a title never lies on his webcam)
            return tm.size_of(job.get('text') or max((x[2] for x in job.get('list') or []), key=len, default=''), W, H, h, None if tm.simple() else job.get('style'), job.get('kicker'))
        n = len(job.get('text') or max((x[2] for x in job.get('list') or []), key=len, default=''))
        return min(0.86, 0.55 * h * H / W * n), h * (2.2 if 0.55 * h * H / W * n > 0.86 else 1.15)
    r = job['row']
    w0, h0 = (r['crop'][2], r['crop'][3]) if r.get('crop') else (r.get('w') or 1, r.get('h') or 1)
    h = h or 0.46
    w = h * H * w0 / max(1, h0) / W
    return (0.6, h * 0.6 / w) if w > 0.6 else (w, h)


# ---------------------------------------------------------------- onto the timeline

def loudness(row, stop):
    """The gain (dB) for a shelf item's sound."""
    from .polish import SFX_PEAK_MAX_DB, VOICE_LUFS
    if row.get('max_m') is None:
        return round(row.get('norm_db', 0.0) - (6 if stop else 12), 2)
    return round(min(VOICE_LUFS + (STOP_DB if stop else OVER_DB) + 3.0 - row['max_m'], row.get('norm_db', 0.0) + SFX_PEAK_MAX_DB), 2)


def picture_at(timeline, t):
    """The picture on screen at the clean second t (his large face too), RGB."""
    from .graphics import _frames, screen_frame
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    f = max(0, min(timeline['frames'] - 1, int(round(t * float(fps)))))
    for it in timeline['tracks'].get('V2') or []:
        if it['rec_f'] <= f < it['rec_f'] + it['len_f'] and it.get('layout', 'full') == 'full':
            m = timeline['media'][it['media']]
            return next(_frames(m['path'], it['src_in'] + (f - it['rec_f']) / float(fps), 1, W, H), None)
    return screen_frame(timeline, f, W, H)


def held_webcam(timeline, job):
    """His webcam's box when a frozen picture goes closer to something in the game: the game moves, he stays where he sits (before, half of his
    face left the picture). None when it goes to him, or when the picture is not simply the recording (his large face, a clip)."""
    cam = (timeline.get('gaming') or {}).get('webcam')
    if not cam or job.get('kind') != 'freeze' or not job.get('to') or float(job.get('push', 0.10)) <= 0:
        return None
    W, H, f = timeline['width'], timeline['height'], int(round(max(0.0, job['t'] - 1.5 / float(rate(timeline['fps']))) * float(rate(timeline['fps']))))
    x, y = (float(v) for v in job['to'])
    if cam['x'] <= x * W <= cam['x'] + cam['w'] and cam['y'] <= y * H <= cam['y'] + cam['h']:
        return None
    return None if any(it['rec_f'] <= f < it['rec_f'] + it['len_f'] and it.get('layout', 'full') == 'full' for it in timeline['tracks'].get('V2') or []) else cam


def without_webcam(still, cam):
    """(the game's picture with the place of the webcam filled from around it, how much of the webcam is seen at each pixel 0-1)."""
    import cv2
    H, W = still.shape[:2]
    x, y, w, h = (int(cam[k]) for k in ('x', 'y', 'w', 'h'))
    him = np.zeros((H, W), np.uint8)
    if cam.get('shape') == 'circle':
        cv2.circle(him, (x + w // 2, y + h // 2), int(max(w, h) / 2 * 1.05), 255, -1)       # (with its glowing ring)
    else:
        cv2.rectangle(him, (x, y), (x + w, y + h), 255, -1)
    r = max(1, H // 170)
    hole = cv2.dilate(him, np.ones((2 * r + 1, 2 * r + 1), np.uint8))
    size = (max(8, W // 8), max(8, H // 8))
    fill = cv2.inpaint(cv2.resize(still, size, interpolation=cv2.INTER_AREA), (cv2.resize(hole, size) > 0).astype(np.uint8) * 255, 9, cv2.INPAINT_TELEA)
    fill = cv2.GaussianBlur(cv2.resize(fill, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), H / 180)
    a = cv2.GaussianBlur(hole, (0, 0), H / 216).astype(np.float32)[..., None] / 255
    return (still * (1 - a) + fill * a).astype(np.uint8), cv2.GaussianBlur(him, (0, 0), H / 900).astype(np.float32)[..., None] / 255


def falls(job, row):
    """(when a drawn joke's sound file starts, how far into it): it falls with the hit (EK-043: the stamp, the last star, the sign that
    stops), not before it. While a choice is read, a longer one (a drum roll) is heard and ends as the option is taken (28 Dec 2026)."""
    hit, first = float((job.get('drawn') or {}).get('hit') or 0.0), float(row.get('from_s') or 0.0)
    long = float(row.get('s') or 0.0) - first
    if job.get('design') == 'choice' and hit and long > 1.0:
        return max(0.0, hit - long), first + max(0.0, long - hit)
    return max(0.0, hit - 0.04) - first, 0.0


def picked(job):
    """The second sound of a choice ("then"): (its row, when its file starts, how far into it), or None: it is heard as the option is taken."""
    row = job.get('pick') if job.get('design') == 'choice' and job.get('sound', True) else None
    if not row or not row.get('sound'):
        return None
    at = max(0.0, float((job.get('drawn') or {}).get('hit') or jokes.usual_hit(job)) - 0.04) - float(row.get('from_s') or 0.0)
    return row, max(0.0, at), float(row.get('in') or 0.0) + max(0.0, -at)


def faces_beside(job, timeline):
    """A clip with their faces beside it ("with_faces": "right" or "left" = the side the one in the clip looks or points to; EK-054, his idea of 1 January 2027:
    "number ek ka kamina hai, dekho shakal se, with 3 of our faces"). -> {'side', 'path', 'from' (a second of the recording), 'cam'}, or None (no webcam, a sticker,
    the picture is no piece of the recording there)."""
    cam, side, row = (timeline.get('gaming') or {}).get('webcam'), job.get('with_faces'), job.get('row') or {}
    if side not in ('left', 'right') or not cam or job.get('kind') != 'meme' or row.get('kind') != 'full':
        return None
    fps = float(rate(timeline['fps']))
    f = int(round(max(0.0, job['t'] + float(job.get('faces_at') or 0.0) - 1.0 / fps) * fps))
    it = next((i for i in timeline['tracks']['V1'] if i['rec_f'] <= f < i['rec_f'] + i['len_f']), None)
    if not it:
        return None
    # The seconds just before the stop: what they looked like while they saw it. ("faces_at": other ones, in seconds from the stop.)
    at = float(it['src_in']) + (f - it['rec_f']) / fps - (0.0 if job.get('faces_at') is not None else job['s'])
    return {'side': side, 'path': timeline['media'][it['media']]['path'], 'from': round(max(0.0, at), 3), 'cam': {k: int(cam[k]) for k in ('x', 'y', 'w', 'h')}}


def beside_filter(vf, wide, cut, him, W, H):
    """The filter for that: the clip blurred behind both, the clip on one side, their faces a little larger on the other."""
    fw, cw, gap = int(W * 0.50) // 2 * 2, int(W * 0.445) // 2 * 2, int(W * 0.018)
    fh, ch = int(fw * him['cam']['h'] / him['cam']['w']) // 2 * 2, int(cw / wide) // 2 * 2
    ch, x0 = (fh if fh / 1.25 <= ch < fh else min(ch, int(H * 0.9) // 2 * 2)), (W - fw - cw - gap) // 2      # (the same height when that costs the clip only its edges)
    fx, cx = (x0 + cw + gap, x0) if him['side'] == 'right' else (x0, x0 + fw + gap)
    c, line = him['cam'], max(2, H // 270)
    return (f'[0:v]{cut}split[x][y];[x]scale={W // 8}:{H // 8}:force_original_aspect_ratio=increase,crop={W // 8}:{H // 8},boxblur={min(6, min(W, H) // 36)},scale={W}:{H},eq=brightness=-0.16[b];'
            f'[y]scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},setsar=1[c];[1:v]crop={c["w"]}:{c["h"]}:{c["x"]}:{c["y"]},scale={fw}:{fh}:flags=lanczos,unsharp=7:7:0.6:7:7:0.0,setsar=1,'
            f'pad={fw + 2 * line}:{fh + 2 * line}:{line}:{line}:white,tpad=stop_mode=clone:stop_duration=6[h];'
            f'[b][c]overlay={cx}:{(H - ch) // 2}[bc];[bc][h]overlay={fx - line}:{(H - fh) // 2 - line}')


def stop_clip(job, timeline, out_dir, story=()):
    """The mp4 a stop plays: a meme that fills the picture (its sides blurred when it is narrower), a frozen picture that creeps closer (in
    black and white unless "grey": false), or a black card; words on it when it has any; its sound at its level. A sticker or a clip without its
    background doesn't fill the picture: the game's picture stands still behind it. -> (path, frames)"""
    import hashlib
    import json
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    n = max(2, int(round(job['s'] * float(fps))))
    row, kind = job.get('row'), job['kind']
    look = {k: job.get(k) for k in ('kind', 's', 'text', 'grey', 'to', 'push', 'colour', 'where', 'sound')} | {k: job[k] for k in ('label', 'look', 'weather') if job.get(k)}
    graphic = job.get('drawn')                              # EK-043: its words as a moving graphic (jokes.py), drawn before by lay
    if graphic:
        look |= {'drawn': Path(graphic['folder']).name} | ({'falls': falls(job, row)} if row and job.get('design') == 'choice' else {})
    moving = bool(job.get('text')) and kind in STOPS and not graphic and tm.moves(job)      # EK-043: its words come and go
    if moving:
        look |= {'tm': tm.V, 'motion': job.get('motion'), 'style': job.get('style')}
    if (job.get('label') or (job.get('text') and not graphic and not moving)) and not tm.simple():
        look |= {'letters': 'soft'}                         # (the name tag, the words with a shadow)
    src = Path(row['path']) if row else None
    over = kind == 'meme' and row['kind'] in ('sticker', 'clip')
    box = None
    if kind == 'meme' and row['kind'] == 'full':            # (bars baked into the clip go: its sides are the blurred picture, not black)
        box = _bars(src, float(row.get('in') or 0.0), float(row.get('out') or (row.get('in') or 0.0) + job['s']))
    if box:
        look |= {'box': box}
    if job.get('heard'):                                    # a silent clip with a sound of the shelf ("with")
        look |= {'with': job['heard']['id']}
    second = picked(job)
    if second:
        look |= {'then': [second[0]['id'], second[1], loudness(second[0], True)]}
    cam = held_webcam(timeline, job)
    if cam:
        look |= {'held': cam}
    hold = float((row or {}).get('hold') or 0.0)            # (its first bright picture stands while somebody speaks in the dark: funbright.py)
    if hold:
        look |= {'hold': hold}
    clip = kind == 'meme' and not over and row['kind'] != 'sound'                      # (it fills the picture itself)
    him = faces_beside(job, timeline) if clip else None
    if him:
        look |= {'him': him}
    still = None if clip or kind in ('black', 'endcard') else picture_at(timeline, max(0.0, job['t'] - 1.5 / float(fps)))
    sig = hashlib.md5(json.dumps([4, look, row and [row['id'], row.get('in'), row.get('out'), src.stat().st_size, loudness(row, True) if row.get('sound') else 0],
                                  W, H, str(fps), hashlib.md5(still.tobytes()).hexdigest() if still is not None else ''], sort_keys=True, default=str).encode()).hexdigest()[:8]
    out = Path(out_dir) / f"{job['id']}-{sig}.mp4"
    if out.exists():
        return out, n
    out_dir.mkdir(parents=True, exist_ok=True)
    fr, d = f'{fps.numerator}/{fps.denominator}', float(Fraction(n) / fps)
    heard = job.get('heard') or row
    sound = bool(heard and heard.get('sound') and job.get('sound', True))
    a = float((row or {}).get('in') or 0.0)
    ins, vf, words = [], '', None
    if job.get('text') and not over and not moving and not graphic:
        words = fd.spoken_picture(job['text'], W, H, 0.10, job.get('colour') if str(job.get('colour')).startswith('#') else '#FFFFFF')
    if kind == 'meme' and row['kind'] != 'sound' and not over:
        ins = ['-ss', f'{a + hold:.3f}', '-t', f'{d + 0.2:.3f}', '-i', str(src)]
        wide = box[2] / box[3] if box else (row.get('w') or 16) / max(1, row.get('h') or 9)
        cut = f'crop={box[2]}:{box[3]}:{box[0]}:{box[1]},' if box else ''
        if him:
            ins += ['-ss', f"{him['from']:.3f}", '-t', f'{d + 0.2:.3f}', '-i', him['path']]
            vf = beside_filter(vf, wide, cut, him, W, H)
        elif abs(wide - W / H) < 0.12 * W / H:
            vf = f'[0:v]{cut}scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
        else:
            vf = (f'[0:v]{cut}split[x][y];[x]scale={W // 8}:{H // 8}:force_original_aspect_ratio=increase,crop={W // 8}:{H // 8},boxblur={min(6, min(W, H) // 36)},scale={W}:{H},eq=brightness=-0.12[b];'
                  f'[y]scale={W}:{H}:force_original_aspect_ratio=decrease[f];[b][f]overlay=(W-w)/2:(H-h)/2')
        vf += f',fps={fr},setsar=1,tpad=stop_mode=clone:stop_duration=2' + (f':start_mode=clone:start_duration={hold:.3f}' if hold else '')
        pipe = None
    else:
        ins = ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', fr, '-i', '-']
        vf = f'[0:v]{fs.TO_709}'
        import cv2

        def drawn():
            if kind in ('black', 'endcard') or still is None:
                page = np.zeros((H, W, 3), np.uint8)
                for _ in range(n):
                    yield page
                return
            if over:
                for page in fd.frames(drawing(job, timeline, story), W, H, fps):
                    a = page[..., 3:].astype(np.uint16)
                    yield ((page[..., :3] * a + still * (255 - a)) // 255).astype(np.uint8)
                return
            if job.get('look') in fs.LOOKS:                  # (the picture stands still in the rain)
                yield from fs.look_frames((still for _ in range(n)), {**job, 'words': None}, W, H, fps)
                return
            if kind != 'freeze':                            # (a sound alone, "stop": true: the picture that is there waits as it is, 31 Dec 2026)
                for _ in range(n):
                    yield still
                return
            g = cv2.cvtColor(cv2.cvtColor(still, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB) if job.get('grey', True) else still
            fx, fy = job.get('to') or face_point(timeline)
            game, him = without_webcam(g, cam) if cam else (g, None)
            if cam:                                         # (only the piece of the picture with him in it is mixed)
                ys, xs = (np.flatnonzero(him[..., 0].any(axis=a)) for a in (1, 0))
                part = slice(ys[0], ys[-1] + 1), slice(xs[0], xs[-1] + 1)
                him, his = him[part], g[part] * him[part]
            for k in range(n):
                z = 1 + float(job.get('push', 0.10)) * k / n
                page = cv2.warpAffine(game, np.array([[z, 0, fx * W * (1 - z)], [0, z, fy * H * (1 - z)]], np.float32), (W, H), flags=cv2.INTER_LINEAR,
                                      borderMode=cv2.BORDER_REPLICATE)
                if cam:
                    page[part] = (page[part] * (1 - him) + his).astype(np.uint8)
                yield page
        pipe = drawn()
        if moving:
            at = (0.5, 0.5) if kind in ('black', 'endcard') and not job.get('where') else PLACES.get(job.get('where') if isinstance(job.get('where'), str) else 'bottom', PLACES['bottom'])
            pipe = tm.on(pipe, {**text_job(job), 'dur': d, 'cx': at[0], 'cy': at[1], 'h': 0.10, 'text': job['text']}, W, H, fps)
        if graphic:
            pipe = jokes.over(pipe, graphic, W, H)
    pages = []                                              # words on it: [(RGBA, (cx, cy))]
    if words is not None:
        at = PLACES.get(job.get('where') if isinstance(job.get('where'), str) else 'bottom', PLACES['bottom'])
        pages.append((words, (0.5, 0.5) if kind in ('black', 'endcard') and not job.get('where') else at))
    still_pages = len(pages)
    if not over:                                            # EK-041: who the meme stands for
        pages += [(fd.name_tag(text, W, H, 0.085, 0.6), at) for text, at in fs.labels_of(job)]
    from PIL import Image
    first = 1 if him else 0                                 # (their faces are input 1)
    for k, (pic, (cx, cy)) in enumerate(pages, 1):
        png = Path(out_dir) / f"{job['id']}-{sig}{'' if k == 1 else f'-{k}'}.png"
        Image.fromarray(pic).save(png)
        ins += ['-i', str(png)]
        x, y = min(max(0, int(cx * W - pic.shape[1] / 2)), max(0, W - pic.shape[1])), min(max(0, int(cy * H - pic.shape[0] / 2)), max(0, H - pic.shape[0]))
        if k > still_pages and not tm.simple():             # (a name slides in, one after the other)
            x = f"'{x}-{int(0.12 * W)}*pow(1-min(max(t-{0.08 * (k - still_pages):.2f},0)/0.22,1),4)':{y}:enable='gte(t,{0.08 * (k - still_pages):.2f})'"
            vf += f'[p{k}];[p{k}][{k + first}:v]overlay={x}'
        else:
            vf += f'[p{k}];[p{k}][{k + first}:v]overlay={x}:{y}'
    k_in = 1 + first + len(pages)
    if sound:
        late, skip = falls(job, heard)
        late = max(0.0, late)
        if heard is not row:
            late, skip = 0.0, float(heard.get('in') or 0.0) - a + float(heard.get('from_s') or 0.0)
        ins += ['-ss', f'{a + skip:.3f}', '-t', f'{d:.3f}', '-i', str(heard['path'])]
        af = (f'[{k_in}:a]' + (f'adelay={int(1000 * late)}:all=1,' if late > 0.02 else '') + f'volume={loudness(heard, True):.2f}dB,alimiter=limit=0.9:level=disabled,aresample=48000,apad,atrim=end={d:.4f},'
              f'afade=t=out:st={max(0.0, d - 0.08):.3f}:d=0.08[s]')
    else:
        ins += ['-f', 'lavfi', '-t', f'{d:.4f}', '-i', 'anullsrc=r=48000:cl=stereo']
        af = f'[{k_in}:a]anull[s]'
    if second:
        ins += ['-ss', f'{second[2]:.3f}', '-t', f'{d:.3f}', '-i', str(second[0]['path'])]
        af = (af[:-3] + f'[s1];[{k_in + 1}:a]adelay={int(1000 * second[1])}:all=1,volume={loudness(second[0], True):.2f}dB,aresample=48000,apad,atrim=end={d:.4f},afade=t=out:st={max(0.0, d - 0.08):.3f}:d=0.08[s2];'
              '[s1][s2]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9:level=disabled[s]')
    cmd = ['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', f'{vf},format=yuv420p[v];{af}', '-map', '[v]', '-map', '[s]', '-frames:v', str(n), '-r', fr,
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', *(fs.TAGS_709 if pipe is not None else ()), '-c:a', 'aac', '-b:a', '192k', '-ac', '2', str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE if pipe is not None else subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for page in pipe or ():
            p.stdin.write(page.tobytes())
    except (BrokenPipeError, OSError):
        pass
    err = p.communicate()[1]
    if p.returncode or not out.exists():
        out.unlink(missing_ok=True)
        raise RuntimeError((err or b'').decode('utf-8', 'replace').strip()[-300:] or 'ffmpeg failed')
    return out, n


def face_point(timeline):
    """The point a frozen picture creeps to: his webcam, else the middle."""
    cam = (timeline.get('gaming') or {}).get('webcam')
    W, H = timeline['width'], timeline['height']
    return ((cam['x'] + cam['w'] / 2) / W, (cam['y'] + cam['h'] / 2) / H) if cam else (0.5, 0.5)


def lay(pdir, plan, timeline, anchor, add_media, frame, report, words=None):
    """`polish --build`'s call: the things over the game on V6, the stops in timeline['stops'], the sounds returned as polish.write_sfx takes them."""
    timeline.pop('stops', None)
    timeline.pop('look_first', None)
    timeline.pop('fun_now', None)
    root = Path(pdir) / 'polish' / 'fun'
    want = on(pdir, timeline)
    if not plan.get('fun') or not want:
        shutil.rmtree(root, ignore_errors=True)
        return []
    jobs, problems, _ = resolve(pdir, plan, timeline, anchor, words)
    jobs = [j for j in jobs if not (want == 'light' and j['kind'] == 'meme')]
    from . import funcalm, funplace, gaming
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    story = gaming.happened(pdir, timeline)['story']
    v6 = timeline['tracks'].setdefault('V6', [])
    timeline['tracks']['A2'] = [it for it in timeline['tracks'].get('A2') or [] if it.get('kind') != 'fun_music']
    stops, sounds, kept, made = [], [], set(), []

    def look_clip(j):
        pic = fd.spoken_picture(j['text'], W, H, 0.085) if j.get('text') else None
        return fs.make_look({**{k: j[k] for k in ('look', 's', 'colour', 'weather', 'text') if j.get(k)}, 'words': pic}, timeline, frame(j['t']), root, re.sub(r'[^A-Za-z0-9_-]', '', j['id']))
    looks = [j for j in jobs if j['kind'] == 'look' and j['look'] != 'bars']
    if len(looks) > 1:                                      # (three at once; the loop below takes them from the folder, and tells what went wrong)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as ex:
            [f.exception() for f in [ex.submit(look_clip, j) for j in looks]]
    made_texts = draw_texts(jobs, timeline, root / 'texts', story, report, funcalm.on(pdir), funplace.on(pdir), look_of(pdir))
    for j in jobs:
        uid, row = re.sub(r'[^A-Za-z0-9_-]', '', j['id']), j['row']
        if j['id'] in made_texts:
            j['drawn'] = made_texts[j['id']]
        what = (j.get('text') or j.get('look') or j.get('item') if j['kind'] in WRITTEN else j.get('item') or j.get('text')) or j['kind']      # (a written joke is named by its words, not by its sound)
        try:
            if j['stop']:
                path, n = stop_clip(j, timeline, root, story)
                kept.add(path.stem)
                stops.append({'id': j['id'], 'f': frame(j['t']), 'len_f': n, 'path': str(path.resolve()), 'kind': j['kind'], 'why': j.get('why', ''),
                              'label': f"{j['id']} {j['kind']}: {what}"[:60]})
                made.append(f"{j['id']} {what} at {fmt_ts(j['t'])} (the video waits {n / float(fps):.1f} s)")
                continue
            if j['kind'] == 'music':                        # EK-041: its own file on A2, at its level against his words
                from .polish import speech_spans
                speech = speech_spans(words if words is not None else load_json(Path(pdir) / 'transcript' / 'words.json') or [], timeline, join=0.12)
                wav = fs.write_music(row, j['t'], j['s'], speech, root / f'{uid}-music.wav', j.get('level') == 'full', isinstance(j.get('until'), str) and j['until'] not in ('next', 'scene'))
                kept.add(wav.stem)
                mid = f'fun-{uid}'
                add_media(mid, wav, 'audio', duration=j['s'])
                timeline['tracks']['A2'].append({'media': mid, 'src_in': 0.0, 'src_out': j['s'], 'rec_f': frame(j['t']), 'len_f': max(1, frame(j['t'] + j['s']) - frame(j['t'])), 'kind': 'fun_music',
                                                 'id': j['id'], 'hook': False, 'label': f"{j['id']} music: {row['name']}"[:60], 'mood': row['feeling'], 'source': Path(row['path']).name})
                made.append(f"{j['id']} {row['feeling']} music ({row['name']}) {fmt_ts(j['t'])}-{fmt_ts(j['t'] + j['s'])}")
                continue
            if row and row.get('sound') and j.get('sound', True):
                lead = min(float(row.get('peak_s') or 0.0), 0.12) if j['kind'] == 'sound' else 0.0
                late, skip = falls(j, row)
                at = max(0.0, j['t'] + late - lead)
                sounds.append({'t': j['t'], 'start': round(at, 3), 'mood': 'fun', 'path': row['path'], 'offset': float(row.get('in') or 0.0) + skip,
                               'length': round(min(j['s'] + 0.4, float(row.get('s') or j['s']) - skip) if j['kind'] != 'sound' else min(float(row.get('s') or 3.0), float(j.get('s') or 8.0)), 3),
                               'gain_db': loudness(row, False), 'id': uid, 'why': j.get('why', '')})
            if second := picked(j):
                sounds.append({'t': j['t'], 'start': round(j['t'] + second[1], 3), 'mood': 'fun', 'path': second[0]['path'], 'offset': second[2], 'length': round(min(j['s'] + 0.4 - second[1], float(second[0].get('s') or 1.0)), 3),
                               'gain_db': loudness(second[0], False), 'id': f'{uid}-then', 'why': 'the option is taken'})
            if j['kind'] == 'sound':
                made.append(f"{j['id']} the sound {what} at {fmt_ts(j['t'])}")
                continue
            if j['kind'] == 'look' and j['look'] != 'bars':
                f0 = frame(j['t'])
                if any(x['rec_f'] < f0 + frame(j['s']) and f0 < x['rec_f'] + x['len_f'] for x in v6):
                    report.append(f"! {j['id']} ({j['look']}): another graphic is on screen at {fmt_ts(j['t'])}: left out")
                    continue
                path, n = look_clip(j)
                kept.add(path.stem)
                mid = f'fun-{uid}'
                add_media(mid, path, 'video', fps=f'{fps.numerator}/{fps.denominator}', duration=round(n / float(fps), 6), width=W, height=H)
                v6.append({'media': mid, 'src_in': 0.0, 'src_out': round(n / float(fps), 6), 'rec_f': f0, 'len_f': n, 'kind': 'graphic', 'id': j['id'], 'graphic': 'fun', 'fun': 'look',
                           'hook': False, 'label': f"{j['id']} look: {j['look']}"[:60]})
                made.append(f"{j['id']} the {j['look']} look at {fmt_ts(j['t'])}")
                continue
            job = {'kind': 'design', 'dur': j['s'], 'drawn': j['drawn'], 'text': j['text']} if j.get('drawn') else drawing(j, timeline, story)
            got = fd.make(job, root / uid, W, H, fps)
        except Exception as e:                              # (a file that can't be read: the edit goes on without it)
            report.append(f"! {j['id']} ({what}): {type(e).__name__}: {str(e)[:160]}: left out")
            continue
        kept.add(uid)
        f0 = frame(j['t'])
        n = min(got['frames'], timeline['frames'] - f0)
        if any(x['rec_f'] < f0 + n and f0 < x['rec_f'] + x['len_f'] for x in v6):
            report.append(f"! {j['id']} ({what}): another graphic is on screen at {fmt_ts(j['t'])}: left out")
            continue
        mid = f'fun-{uid}'
        add_media(mid, got['mov'], 'video', fps=f'{fps.numerator}/{fps.denominator}', duration=round(got['frames'] / float(fps), 6), width=W, height=H,
                  frames_pattern=got['pattern'], frames_first=got['first'], frames_last=got['last'])
        v6.append({'media': mid, 'src_in': 0.0, 'src_out': round(n / float(fps), 6), 'rec_f': f0, 'len_f': n, 'kind': 'graphic', 'id': j['id'], 'graphic': 'fun',
                   'fun': job['kind'] if j['kind'] == 'look' else j['kind'], 'hook': False, 'label': f"{j['id']} {j['kind']}: {what}"[:60]})
        made.append(f"{j['id']} {what} at {fmt_ts(j['t'])}")
    v6.sort(key=lambda x: x['rec_f'])
    timeline['tracks']['A2'].sort(key=lambda x: x['rec_f'])
    for p in root.iterdir() if root.is_dir() else ():
        if p.name == 'texts':                               # (what a joke of this build doesn't use any more goes)
            for old in p.iterdir():
                if old.name not in {Path(x[k]).name for x in made_texts.values() for k in ('folder', 'first') if x.get(k)}:
                    shutil.rmtree(old, ignore_errors=True) if old.is_dir() else old.unlink(missing_ok=True)
        elif not p.name.startswith('sheet') and (p.name if p.is_dir() else p.stem) not in kept:
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    if stops:
        timeline['stops'] = stops
    report.append(f"the fun: {len(made)} thing(s)" + (': ' + '; '.join(made) if made else ''))
    credits(pdir, jobs)
    from . import funmend
    funmend.keep(pdir, timeline, jobs, plan)
    if marked := lookfirst.of_fun(jobs):
        timeline['look_first'] = marked
    if any(j.get('now') for j in jobs):                     # EK-045: why this trend here: for the storyboard
        from . import funnow
        timeline['fun_now'] = funnow.for_story(jobs)
    from . import funjokes
    funlib.used(Path(pdir).name, funjokes.settle(pdir, plan['fun'])[0], {j['id']: j['t'] for j in jobs})
    try:
        if made:
            sheet(pdir, timeline)
    except Exception as e:                                  # (only a picture to look at)
        report.append(f'! the sheet of the fun (polish/fun/sheet.jpg): {type(e).__name__}: {str(e)[:120]}')
    return sounds


def around(bed, timeline):
    """The music bed's item with room for the fun layer's own music: [items] (one track plays one thing at a time)."""
    fps, out, at = rate(timeline['fps']), [], bed['rec_f']
    end = bed['rec_f'] + bed['len_f']
    for it in sorted((x for x in timeline['tracks'].get('A2') or [] if x.get('kind') == 'fun_music'), key=lambda x: x['rec_f']) + [None]:
        to = min(end, it['rec_f']) if it else end
        if to > at:
            a = bed['src_in'] + float(Fraction(at - bed['rec_f']) / fps)
            out.append({**bed, 'rec_f': at, 'len_f': to - at, 'src_in': round(a, 6), 'src_out': round(a + float(Fraction(to - at) / fps), 6)})
        at = max(at, it['rec_f'] + it['len_f']) if it else at
    return out


def _calmer(j, design, usual, w, h, avoid, free, timeline):
    from . import funcalm
    when = [max(0.0, j['t'] - 1.5 / float(rate(timeline['fps'])))] if j['stop'] else [j['t'] + k * j['s'] / 3 for k in range(4)]      # (the picture that stands: `stop_clip`)
    try:
        return funcalm.place(design, usual, w, h, avoid, free, lambda: [picture_at(timeline, t) for t in when])
    except Exception:                                       # (a picture that can't be read: where it stood until now)
        return None


def _off_face(rows, got, folder, timeline, report):
    """EK-055: how large a written joke really is is known when it is drawn: one that lies on his large face is drawn once more at the next place (funplace.off_face).
    rows: [(entry, its job, its design's places, all places, what must stay seen, his face)]; got: what was drawn, changed in place."""
    from . import funplace
    W, H, again = timeline['width'], timeline['height'], {}
    on_it = lambda g, face: funplace.share_on(funplace.letters(g, W, H), face)
    for j, job, usual, free, avoid, face in rows:
        g = got.get(job['id']) or {}
        if g.get('problem') or not g.get('region'):
            continue
        to = funplace.off_face(funplace.letters(g, W, H), face, avoid, usual, free)
        if to is not None:
            again[job['id']] = (j, to, face, {**job, 'cx': round(float(PLACES[to][0]), 4), 'cy': round(float(PLACES[to][1]), 4)} if to else None)
    new = jokes.draw([x[3] for x in again.values() if x[3]], folder, W, H, rate(timeline['fps'])) if any(x[3] for x in again.values()) else {}
    for i, (j, to, face, _) in again.items():
        g = new.get(i) or {}
        if to and g.get('region') and not g.get('problem') and on_it(g, face) < on_it(got[i], face):
            got[i] = {**g, 'first': got[i]['folder']}       # (the first drawing stays on the disk too: the next build measures it again)
            report.append(f"{j['id']}: its words stand at \"{to}\": they lay on your large face (\"where\" puts them elsewhere)")
        if on_it(got[i], face) > funplace.ON_IT:
            report.append(f"! {j['id']}: its words lie on your large face and no other place is free: shorter words, or a second later")


def draw_texts(jobs, timeline, folder, story, report, calm=False, off_face=False, look=None):
    """EK-043: every written joke of the video as a moving graphic (jokes.py), all in one go. -> {id: drawn}; one that can't be drawn is told, and its
    words come the old way. calm: of its usual places the one with the calmer picture behind it (funcalm.py). off_face: never on his large face (funplace.py; look: how large it gets, gameviews.look_of)."""
    from . import funplace
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    todo, alone = [], {}                                    # (alone: the ones nobody gave a place)
    for j in jobs:
        d = jokes.design_of(j)
        if not d:
            continue
        where, usual = j.get('where'), jokes.DESIGNS[d].get('at')
        w, h = jokes.size(j, W, H)
        if isinstance(where, (list, tuple)) and len(where) == 2:
            at = tuple(float(x) for x in where)
        elif where in PLACES:
            at = PLACES[where]
        elif j['kind'] in ('black', 'endcard'):
            at = (0.5, 0.5)
        else:
            free = {x: PLACES[x] for x in dict.fromkeys((*(usual or ()), 'top', 'left', 'top-left', 'bottom-west', 'bottom', 'center', 'right'))}
            if off_face:
                face = funplace.large_face(timeline, *funplace.shown(j, fps), look)
                avoid = funplace.to_keep(timeline, j, face, story)
                if face and not jokes.DESIGNS[d].get('full'):
                    alone[j['id']] = usual, {**free, 'top-high': PLACES['top-high']}, avoid, face
            else:
                avoid = avoid_at(timeline, j['t'], 0.1 if j['stop'] else j['s'], story)
            at = spot(w, h, avoid, list(free.values()))
            if calm and (better := _calmer(j, d, usual, w, h, avoid, free, timeline)):
                at = PLACES[better]
                report.append(f"{j['id']}: its words stand at \"{better}\": the picture is calmer there (\"where\" puts them elsewhere)")
        pic = None
        if p := (j.get('data') or {}).get('picture'):
            try:
                pic = piece_of(timeline, j['t'] + float(p.get('at') or 0.0), p['box'], Path(folder) / f"{re.sub(r'[^A-Za-z0-9_-]', '', j['id'])}-picture.png")
            except Exception as e:                          # (a frame that can't be read: the design without its picture)
                report.append(f"! {j['id']}: its picture from the game: {type(e).__name__}: {str(e)[:100]}")
        todo.append(jokes.job_of({**j, 'id': re.sub(r'[^A-Za-z0-9_-]', '', j['id'])}, at, pic))
    if not todo:
        return {}
    got, out = jokes.draw(todo, folder, W, H, fps), {}
    if alone:
        _off_face([(j, next(x for x in todo if x['id'] == re.sub(r'[^A-Za-z0-9_-]', '', j['id'])), *alone[j['id']]) for j in jobs if j['id'] in alone], got, folder, timeline, report)
    for j in jobs:
        g = got.get(re.sub(r'[^A-Za-z0-9_-]', '', j['id'])) if jokes.design_of(j) else None
        if g and g.get('problem'):
            report.append(f"! {j['id']} ({j.get('design') or 'letters'}): {g['problem']}: its words come the simple way")
        elif g:
            out[j['id']] = g
    return out


def piece_of(timeline, t, box, out):
    """A piece of the game's picture at the clean second t (box: x, y, width, height in shares), for a frame or a poster. -> its file"""
    from PIL import Image
    img = picture_at(timeline, max(0.0, t))
    h, w = img.shape[:2]
    x, y, bw, bh = (float(v) for v in box)
    piece = Image.fromarray(img[int(y * h):max(int(y * h) + 2, int((y + bh) * h)), int(x * w):max(int(x * w) + 2, int((x + bw) * w))])
    k = max(1.0, 640 / max(piece.size))                     # (a small figure far away: drawn larger with soft edges, not in blocks)
    out.parent.mkdir(parents=True, exist_ok=True)
    piece.resize((int(piece.width * k), int(piece.height * k)), Image.LANCZOS).save(out)
    return out


def text_job(j):
    """What textmotion needs of an entry: its movement, its style, its colour ({} for a text that is drawn as before EK-043)."""
    if not tm.moves(j):
        return {}
    style = j.get('style') if j.get('style') in (('glow', 'cinema') if j.get('kind') == 'words' else tm.STYLES) else 'bold'      # (single words never get a black edge)
    return {'tm': tm.V, 'motion': j.get('motion') or 'pop', 'style': style,
            'colour': j['colour'] if str(j.get('colour')).startswith('#') else None}


def drawing(j, timeline, story):
    """The job fundraw.make draws for one entry."""
    W, H = timeline['width'], timeline['height']
    kind = j['kind']
    if kind == 'look':                                      # EK-043: the bars of a cinema film, with a line between them or without
        return {'kind': 'bars', 'dur': j['s'], 'cx': 0.5, 'cy': 0.76, 'h': 0.075, 'bars': 'film', 'motion': 'cut', 'style': 'cinema', **text_job(j), 'text': j.get('text') or '', 'tm': tm.V}
    if kind == 'flash':
        return {'kind': 'flash', 'dur': j['s']}
    w, h = shape(j, W, H)
    avoid, where = avoid_at(timeline, j['t'], j['s'], story), j.get('where')
    if isinstance(where, (list, tuple)) and len(where) == 2:
        cx, cy = spot(w, h, [], [tuple(float(x) for x in where)])
    elif where in PLACES:
        cx, cy = spot(w, h, [], [PLACES[where]])
    elif where in EDGES and kind in ('meme', 'emoji'):
        cx, cy = spot(w, h, [], [(EDGES[where], 1.0)])[0], 1 - h / 2 + 0.01
    else:
        cx, cy = spot(w, h, avoid, [PLACES[x] for x in (('center', 'top', 'bottom') if kind == 'title' else
                                                        ('bottom', 'bottom-low', 'bottom-west', 'bottom-east', 'top', 'center') if kind in ('joke', 'words') else
                                                        ('top-left', 'bottom-left', 'top-right', 'left', 'bottom') if kind == 'comment' else
                                                        ('left', 'right', 'top-left', 'top-right', 'bottom-left', 'bottom-right', 'top'))])
    if fills(j):
        cx, cy, h = 0.5, 0.5, max(1.0, h / w)
    base = {'dur': j['s'], 'cx': round(cx, 4), 'cy': round(cy, 4), 'h': round(h, 4)}
    if kind == 'emoji':
        return {**base, 'kind': 'emoji', 'text': j['text'], 'motion': j.get('motion') or 'pop'}
    if kind == 'joke':
        size = {'small': 0.07, 'large': 0.13}.get(j.get('size'), 0.095)
        return {**base, 'kind': 'joke', 'h': size, 'text': j['text'], 'colour': j.get('colour') or '#FFFFFF', 'motion': j.get('motion') or 'pop', **text_job(j)}
    if kind == 'title':                                     # EK-043: big, in the middle; "kicker" a small line above, "bars": the picture closes behind it
        return {**base, 'kind': 'title', 'h': {'small': 0.11, 'large': 0.19}.get(j.get('size'), TITLE_H), 'text': j['text'], 'motion': 'pop', 'style': 'bold', **text_job(j), 'tm': tm.V,
                **({'kicker': j['kicker']} if j.get('kicker') else {}), **({'bars': True, 'cx': 0.5, 'cy': 0.5} if j.get('bars') else {})}
    if kind == 'words':
        return {**base, 'kind': 'words', 'h': 0.12, 'list': j['list'], 'colour': j.get('colour') or WHO.get(j.get('who') or 'you', WHO['you']), **{k: v for k, v in text_job(j).items() if v}}
    if kind == 'comment':
        return {**base, 'kind': 'comment', 'text': j['text'], 'motion': j.get('motion') or 'slide_left'}
    r = j['row']
    if j.get('label') and not fills(j):
        base['label'] = fs.labels_of(j)[0][0]
    if fills(j):
        return {**base, 'kind': r['kind'], 'item': r, 'motion': j.get('motion') or 'cut'}
    if r['kind'] == 'full':                                 # (a full picture over the game: a small screen)
        return {**base, 'kind': 'clip', 'item': {**r, 'key': None}, 'motion': j.get('motion') or 'pop'}
    return {**base, 'kind': 'sticker' if r['kind'] == 'sticker' else 'clip', 'item': r, 'motion': j.get('motion') or ('rise' if r['kind'] == 'clip' else 'pop')}


def credits(pdir, jobs):
    """polish/fun-credits.md: where each clip and sound is from (his file, his to read before he uploads)."""
    rows = {r['id']: {**j, 'row': r} for j in jobs for r in (j.get('row'), j.get('heard'), j.get('pick')) if r}
    f = Path(pdir) / 'polish' / 'fun-credits.md'
    if not rows:
        f.unlink(missing_ok=True)
        return
    L = ['# Where the memes and sounds of this video are from', '',
         'Many are short pieces of films and shows. Everybody uses them, but a claim on YouTube is possible: then take that one out in Resolve.', '']
    L += [f"- {fmt_ts(j['t'])} {r}: {j['row']['what']} ({j['row'].get('source')})" + ''.join(f' (! {x})' for x in lookfirst.marks_of(j['row']))
          for r, j in sorted(rows.items(), key=lambda x: x[1]['t'])]
    lines_ = list(dict.fromkeys(' '.join(j['row']['credit'].split()) for j in rows.values() if j['row'].get('credit')))
    if lines_:
        L += ['', CREDIT_HEAD, *lines_]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('\n'.join(L) + '\n', encoding='utf-8')


CREDIT_HEAD = '## For the video description'


def description_credits(pdir):
    """The lines the makers of the music ask for, for the video's description ('' without any)."""
    f = Path(pdir) / 'polish' / 'fun-credits.md'
    text = f.read_text(encoding='utf-8') if f.exists() else ''
    got = text.split(CREDIT_HEAD, 1)[1].strip() if CREDIT_HEAD in text else ''
    return f'Music:\n{by_maker(got)}' if got else ''


def by_maker(text):
    """2.5.0: the pieces of one maker under one licence stand together, its line said once: 28 pieces of one maker were 4,266 of the
    5,000 characters YouTube gives a description. Every piece keeps its name; a line of another form stays as it is."""
    out = {}
    for ln in filter(None, (x.strip() for x in text.splitlines())):
        m = re.match(r'("[^"]+")\s+(\S.*)$', ln)
        names = out.setdefault(m.group(2) if m else ln, [])
        if m and m.group(1) not in names:
            names.append(m.group(1))
    return '\n'.join(f"{', '.join(names)} {rest}" if names else rest for rest, names in out.items())


# ---------------------------------------------------------------- what Claude reads

def lines(pdir, timeline):
    """The fun part of polish-input.txt: how, how many at most, and the shelf."""
    want = on(pdir, timeline)
    if not want:
        return ['THE FUN: off for this video (no memes, no stickers).']
    m = max(1.0, float(timeline['duration']) / 60)
    if entertaining(pdir):
        return _lines_free(pdir, timeline, want)
    n = {k: max(1, round(v * m)) for k, v in per_minute(look_of(pdir)).items()}
    rows = [r for r in shelf() if r.get('checked', True) and not (want == 'light' and r['kind'] in ('clip', 'full'))]
    L = [f'THE FUN (polish.json, "fun"; docs/knowledge/gaming.md, "The fun"). First ask: is the moment funny by itself? Then leave it alone. A thing is '
         f'there because of what was just SAID or HAPPENED, after his own reaction, never before it: the result, about a second, his face large, then at '
         f'most ONE thing that says again what he said. Kinds: "meme" (from the shelf; one that fills the picture stops the video while it plays; "stop": true '
         f'does that with any), "freeze" (the picture stops in black and white and creeps to his face, "text": what he thinks), "black" (the picture gone: a '
         f'scene ends on its best second, or a dead silence), "joke" (a caption of what somebody THINKS, never what is said), "words" (one exchange word by '
         f'word, "who": you / friend / game), "emoji", "flash", "sound". '
         f'{{"id": "U1", "kind": "meme", "item": "<shelf id>", "anchor": {{"line": "L12", "say": "his word"}} or {{"event": "F03"}}, "after": 0.4, '
         f'"why": "..."}}; more: "s", "size" small/medium/large, "where" left/right/top/... or "fill" (all over the picture: money, confetti), "sound": false, "running": true (a joke that comes back, at most {RUNNING} times).',
         f'At most in these {m:.0f} minutes: ' + ', '.join(f'{v} {k}' for k, v in n.items()) + f'; at least {APART_S:g} s apart; none in a serious scene, none while the '
         'game\'s story speaks. The first minute has the most, then a new kind of thing every two or three minutes. Fewer, on the right second, beat many.']
    L += _coming()
    if rows:
        L.append('THE SHELF:')
        for feel in FEELINGS:
            got = [r for r in rows if r['feeling'] == feel]
            if got:
                L.append(f'  {feel}: ' + '; '.join(f"{r['id']} ({'sound' if r['kind'] == 'sound' else r['kind']}{', %.1f s' % r['s'] if r.get('s') else ''}): {r['what']}" for r in got))
    else:
        L.append('THE SHELF is empty (python run.py fun --fill): captions, words, freezes, black cuts and emojis work without it.')
    return L


def _coming():
    from . import funfill
    return funfill.input_lines()


def moments():
    """EK-041: what edited videos put at each kind of moment (data/fun_moments.json; gaming.md has it as a table)."""
    return (load_json(ROOT / 'data' / 'fun_moments.json', {}) or {}).get('rows') or []


def table():
    """The moments as the table of docs/knowledge/gaming.md (a test keeps the two the same)."""
    return ['| the moment | what happens | the first choice | the second | the third |', '|---|---|---|---|---|'] + [f"| {r['moment'].replace('_', ' ')} | {r['means']} | {' | '.join(r['choices'])} |" for r in moments()]


OFFERED = {'clip': 11, 'sound': 7, 'music': 5}      # of each feeling (mood), in the editor's input; the rest: fun --find


def _short(r):
    """A thing on the shelf in one short line: what is said in it, or else what it is (the shelf is long, and this is read for every video)."""
    words = ' '.join(str(r.get('words') or '').split())
    most = 45 if r['kind'] == 'music' else 40 if words else 62
    said = f'"{words[:62]}"' if words else ''
    what = '' if words and r['kind'] == 'sound' else str(r['what'])[:most].rsplit(' ', 1)[0] if len(str(r['what'])) > most else str(r['what'])
    if r['kind'] == 'music' and funmusic.on():               # EK-045: three times as many pieces are there, so each one is said shorter (none plays longer than a minute)
        return f"{r['id']}{' (%.0f s)' % r['s'] if r.get('s') and r['s'] < 45 else ''}: {funmusic.short(r)}"
    return f"{r['id']} ({'%.1f s' % r['s'] if r.get('s') else 'sticker'}{', talks' if r.get('talks') else ''}{', over the game' if r['kind'] in ('clip', 'sticker') else ''}): {' '.join(x for x in (said, what) if x)}"


def _lines_free(pdir, timeline, want):
    """The same for an entertainment video: no numbers, the moments table, and of the shelf the ones his last videos didn't have."""
    m, name = max(1.0, float(timeline['duration']) / 60), Path(pdir).name
    rows = [r for r in shelf() if r.get('checked', True) and not (want == 'light' and r['kind'] in ('clip', 'full'))]
    count = {k: sum(r['kind'] == k for r in rows) for k in ('sound', 'music')}
    from . import funreplay, viewers
    cfg = settings()
    drawn, tunes = modes.value(pdir, 'joke_designs', cfg) is not False, modes.value(pdir, 'gaming_music_looks', cfg) is not False      # EK-048
    if not tunes:
        rows, count['music'] = [r for r in rows if r['kind'] != 'music'], 0
    again, things = funreplay.marks()                       # EK-045: what viewers of other videos watch again (nothing: not clear yet, or switched off)
    from . import funtone
    rows = funtone.shelf_for(pdir, rows)
    L = [*funtone.lines(pdir),
         'THE FUN (polish.json, "fun"; docs/knowledge/gaming.md, "Entertainment videos"). This video is made to entertain, it is no walkthrough. There is NO number to reach and none to '
         'stay under: the moment decides. Go through the video moment by moment: what kind of moment is it (the table below)? Is it funny by itself? Then his large face and '
         'nothing more, or one short sound. Does it need help? One of the three choices, never all three. Is nothing happening for 20 seconds? Then something belongs there, or the '
         'stretch goes (cut.json). Good highlight videos have 3 to 7 added things a minute, the busiest minute 12, a tense or honest one none.',
         'Never over a word he says (a clip that talks stops the video), never before his own reaction, one thing on the picture at a time. Every freeze, black card and written joke has a '
         'sound ("item") that is heard as long as the picture stands, unless the silence is the joke ("sound": false; "silence": true = a short sound, then nothing). Rough words, gaali and politics stay as he said them and may get a meme that swears too. Nothing he or a '
         'friend said goes out because it is rough, about a religion or a caste, or has a double meaning: he watches the video before he uploads it. Name such a place for him in polish.json '
         '"look_first": [{"anchor": {"line": "L12", "say": "his word"}, "why": "a joke about a religion"}] (it stands on top of the storyboard). ' + funtone.rule(pdir)
         + ' Out of the video: only private data (a phone number, an address, a password, a bank or account '
         'page). A call with a friend stays when it is funny or about the game.',
         'KINDS: "meme" ("item"; a full one stops the video; "label": "Chat" or up to three [{"text": "Me", "at": [0.3, 0.2]}] = who it stands for) · "sound" · '
         + (f'"music" ("mood": {"/".join(funlib.MOODS)} or "item"; "until": "U7" = dead 0.3 s before that joke, "next" = he speaks again, "scene", {{"line", "say"}}, {{"event"}} or seconds; "level": "full" '
            'in a montage; under his words by itself) · "look" ("look": sad = grey with rain, tint + "colour" red/green/blue/yellow/purple/pink, bend = the whole picture swings as in a funny mirror, old = old film, shake, bars = the black bars of a cinema film, "text" between them; "s", "text", "weather": '
            '"snow"/"none") · ' if tunes else '') +
         '"comment" ("text": what a viewer wrote, copied from the chat or as he read it out; the name is never shown) · "freeze" ("text", "look": "sad" = it rains) · "black" ("text") · "joke" (what somebody THINKS, at '
         'most 6 words) · "words" · "title" (big, in the middle: the name after the beep, a place, "Thodi der baad"; "kicker" = a small line above, "bars": true = the picture closes behind it; "item") · "emoji" · "flash" · "endcard" (the last picture: "text", "item"; its place is the end).',
         *(jokes.lines() if jokes.on() and drawn else jokes.letters() if jokes.on() else tm.lines()),
         '{"id": "U1", "kind": "meme", "item": "<shelf id>", "label": "Chat", "anchor": {"line": "L12", "say": "his word"} or {"event": "F03"}, "after": 0.4, "why": "..."}; more: "s", "size", "where" '
         'left/right/top/... or "fill", "sound": false, "running": true (the same joke again on purpose).'
         + (' A film line about THEM who play (not about what is on the screen): "with_faces": "right" or "left" puts their faces from the webcam, large, beside the clip, on the side the one in the clip looks or '
            'points to ("faces_at": -2.0 = their faces from that second; left out: the seconds just before). The line says it, the faces prove it; once or twice in a video.' if (timeline.get('gaming') or {}).get('webcam') else ''),
         *([f'MUSIC belongs to a moment, never under the whole video: these {m:.0f} minutes usually have 5 to 12 pieces of 3 to 40 s (a chase, a wait, a sad fail, sneaking, a win), and it stops with the moment. Silence after music is a joke too. '
            'A film song: under 5 s, once or twice, where nothing else says it.'] if tunes else [
             'NO MUSIC AND NO EFFECTS OVER THE PICTURE in this video: no "music", no "look". Where a choice below names one, take one of the other two, or nothing.']),
         *funreplay.lines(again, things),
         *viewers.lines(pdir),                              # SH-004: what his own viewers did, after his yes ([] otherwise)
         'WHAT KIND OF MOMENT -> three choices:']
    for r in moments():
        more = ', '.join(x for x in (f"find: {r['feeling']}" if r.get('feeling') else '', f"music: {r['music']}" if r.get('music') and tunes else '', f"look: {r['look']}" if r.get('look') and tunes else '',
                                     f"label: {r['label']}" if r.get('label') else '',
                                     f"text: {r['text']}" if r.get('text') and not tm.simple() else '', funreplay.SAY if r['moment'] in again else '') if x)
        L.append(f"  {r['moment']} ({r['means']}): " + ' | '.join(r['choices']) + (f' [{more}]' if more else ''))
    from . import funnow
    L += funnow.lines(pdir)                                 # EK-045: what people laugh about now ([] when it is switched off)
    from . import funjokes, funseen
    from . import funshelves
    L += funshelves.lines_for(pdir)                         # EK-054: the film lines two choosers picked for its scenes, or how to ask them ([] when it is switched off)
    L += funseen.lines(pdir, timeline)                      # EK-052: what somebody who heard nothing saw in the pictures ([] when it is switched off)
    L += funjokes.lines(pdir)                               # EK-045: three ideas for a written joke, and what he said about earlier ones (the same)
    if not rows:
        return [*L, *_coming(), 'THE SHELF is empty (python run.py fun --fill): captions, words, freezes, black cuts and emojis work without it.']
    late = funlib.lately(name)
    L += _coming()
    tuned = f", {count['music']} pieces of music" if tunes else ''
    L.append(f"THE SHELF: {len(rows) - count['sound'] - count['music']} clips and stickers, {count['sound']} sounds{tuned}. The first of each feeling, those of his last videos left out; more, or for one "
             'word of his: python run.py fun --find "<word, feeling or kind of moment>"')
    for group, kinds, feels in (('CLIPS', ('clip', 'full', 'sticker'), FEELINGS), ('SOUNDS', ('sound',), FEELINGS), ('MUSIC', ('music',), funlib.MOODS)):
        for feel in feels:
            most = OFFERED[{'CLIPS': 'clip', 'SOUNDS': 'sound'}.get(group, 'music')] * (4 if feel == 'cheeky' and funtone.adult(pdir) else 1)      # (what the video lives from: nearly all there is)
            mine = [r for r in rows if r['kind'] in kinds and (r['feeling'] == feel if group == 'MUSIC' or not funtone.cheeky(r) else feel == 'cheeky')]      # (one with a double meaning stands there, whatever its feeling)
            got = [r for r in funlib.in_order(mine, name) if r['id'] not in late][:most]
            if got:
                L.append(f'  {group}, {feel}: ' + '; '.join(_short(r) for r in got))
    return L


def story_rows(timeline, now=True, why=True):
    """The storyboard's rows: [(clean seconds, what, [id])]. now: with why a trend of now stands there (EK-045; the critic judges without it). why: with the
    writer's reason for it."""
    f = float(rate(timeline['fps']))
    out = [(s['f'] / f, f"The video stops {s['len_f'] / f:.1f} s: {s['label'].split(' ', 1)[1]}" + (f" ({s['why']})" if why and s.get('why') else ''), [f"fun-{s['id']}"])
           for s in timeline.get('stops') or []]
    out += [(it['rec_f'] / f, f"Over the game: {it['label'].split(' ', 1)[1]}", [f"fun-{it['id']}"])
            for it in timeline['tracks'].get('V6') or [] if it.get('graphic') == 'fun']
    out += [(it['rec_f'] / f, f"{str(it.get('mood')).capitalize()} music, {it['len_f'] / f:.0f} s: {it['label'].split(': ', 1)[-1]}", [f"fun-{it['id']}"])
            for it in timeline['tracks'].get('A2') or [] if it.get('kind') == 'fun_music']
    if now and (trends := timeline.get('fun_now')):
        out = [(t, f"{what}. {trends[ids[0][4:]]['say']}" if ids[0][4:] in trends else what, ids) for t, what, ids in out]
        out += [(x['t'], f"The sound {x['what']}. {x['say']}", [f'fun-{k}']) for k, x in trends.items() if f'fun-{k}' not in {i for _, _, ids in out for i in ids}]
    return sorted(out)


def sheet_names(pdir):
    """The pages of the sheet as they are there now: ["sheet.jpg"], or "sheet-01.jpg", "sheet-02.jpg" ..."""
    return sorted(p.name for p in (Path(pdir) / 'polish' / 'fun').glob('sheet*.jpg'))


def sheet(pdir, timeline):
    """polish/fun/sheet.jpg: a row for each thing of the fun layer, its start, its middle and its end as they look in the video, with the words
    said just before. For Claude's own look, the critic and the viewer. More than SHEET_ROWS things: sheet-01.jpg, sheet-02.jpg ... (one long
    picture reached the helpers so small that nobody could see a joke on it, 27 Dec 2026). -> the pages' paths, [] without any."""
    import cv2
    from .graphics import _frames
    f, W, H = float(rate(timeline['fps'])), timeline['width'], timeline['height']
    w, h = SHEET_W, int(round(SHEET_W * H / W))
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    from .polish import word_span
    things = [('stop', s['f'], s['len_f'], s) for s in timeline.get('stops') or []] + \
             [('over', it['rec_f'], it['len_f'], it) for it in timeline['tracks'].get('V6') or [] if it.get('graphic') == 'fun']
    for old in sheet_names(pdir):
        (Path(pdir) / 'polish' / 'fun' / old).unlink(missing_ok=True)
    if not things:
        return []
    said, rows = [(a, b, x['w']) for x in words for a, b in [word_span(timeline, x)] if a is not None], []
    def tile(how, f0, it, k):
        if how == 'stop':
            return next(_frames(it['path'], k / f, 1, w, h), None)
        m = timeline['media'][it['media']]
        if not m.get('frames_pattern'):                     # (a look: the whole picture)
            return next(_frames(m['path'], k / f, 1, w, h), None)
        img = picture_at(timeline, (f0 + k) / f)
        top = cv2.imdecode(np.fromfile(m['frames_pattern'] % (m['frames_first'] + k), np.uint8), cv2.IMREAD_UNCHANGED)
        if img is not None and top is not None:
            a = top[..., 3:].astype(np.float32) / 255
            img = (img * (1 - a) + top[..., 2::-1] * a).astype(np.uint8)
        return None if img is None else cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    from concurrent.futures import ThreadPoolExecutor
    things.sort(key=lambda x: x[1])
    with ThreadPoolExecutor(4) as ex:                       # (most of it is waiting for ffmpeg)
        got = [[ex.submit(tile, how, f0, it, k) for k in (min(2, n - 1), n // 2, max(0, n - 3))] for how, f0, n, it in things]
        pics = [[x.result() for x in three] for three in got]
    for (how, f0, n, it), tiles in zip(things, pics):
        tiles = [np.zeros((h, w, 3), np.uint8) if x is None else x for x in tiles]
        row = np.concatenate([np.full((30, 3 * w, 3), 30, np.uint8), np.concatenate(tiles, 1)], 0)
        before = ' '.join(x for a, b, x in said if f0 / f - 4 < b <= f0 / f + 0.3)[-90:]
        text = f"{it['label']}  {fmt_ts(f0 / f)}  {n / f:.1f} s" + ('  STOP' if how == 'stop' else '') + f'   he said: "{before}"'
        cv2.putText(row, text.encode('ascii', 'replace').decode()[:150], (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        rows.append(row)
    each = max(1, min(SHEET_ROWS, SHEET_LONG // rows[0].shape[0]))                      # (a vertical video's rows are higher)
    pages, out = [rows[k:k + each] for k in range(0, len(rows), each)], []
    for n, page in enumerate(pages, 1):
        out.append(Path(pdir) / 'polish' / 'fun' / ('sheet.jpg' if len(pages) == 1 else f'sheet-{n:02d}.jpg'))
        ok, data = cv2.imencode('.jpg', cv2.cvtColor(np.concatenate(page, 0), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 82])
        data.tofile(out[-1])
    return out


def critic_lines(pdir, timeline):
    """What the critic (and, without a fun mark, the viewer) is told about it. EK-053: where the fun is judged, never why a thing is there: who reads
    the writer's reason finds the joke good."""
    from . import strangers
    rows = story_rows(timeline, now=False, why=not strangers.counts(pdir, timeline))
    if not rows:
        return []
    kind = ['This video is made for entertainment: its number of memes, sounds and looks is no fault; judge each one by whether it fits what was just said or happened. Rough words '
            'and gaali stay on purpose.'] if entertaining(pdir) else []
    pages = sheet_names(pdir) or ['sheet.jpg']
    where = 'polish/fun/' + pages[0] + (f' to {pages[-1]}' if len(pages) > 1 else '') + ' of the project: look at ' + ('each of them' if len(pages) > 1 else 'it')
    return kind + [f'THE FUN (added on purpose; a row each in {where}): ' + '; '.join(f'{ids[0][4:]} {fmt_ts(t)} {what}' for t, what, ids in rows),
            'A thing that hides a real laugh, comes before his own reaction, or has nothing to do with what was just said or happened: "other", with its id.']


# ---------------------------------------------------------------- the command

def secs(x):
    """'1:02.5' or '62.5' -> seconds."""
    t = 0.0
    for part in str(x).split(':'):
        t = t * 60 + float(part)
    return t


def main():
    ap = argparse.ArgumentParser(prog='run.py fun', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--find')
    ap.add_argument('--add')
    ap.add_argument('--name')
    ap.add_argument('--feeling')
    ap.add_argument('--what', default='')
    ap.add_argument('--from', dest='a')
    ap.add_argument('--to', dest='b')
    ap.add_argument('--tags', default='')
    ap.add_argument('--mark', nargs='+', metavar='ID', help='EK-053: with --tags double (or adult, rough, child ...): these things of the library get that mark ("-double": it goes again)')
    ap.add_argument('--talks', action='store_true', help='somebody speaks in it: the video stops for it')
    ap.add_argument('--sound-only', action='store_true')
    ap.add_argument('--out', nargs='+')
    ap.add_argument('--forget-version', dest='forget_version', metavar='PROJECT', help='EK-055: a version nobody will see: what it used is not held back from the next videos')
    ap.add_argument('--undo-move', dest='undo_move', action='store_true', help='EK-041: the shelf as a file again, as before')
    ap.add_argument('--fresh', action='store_true', help='EK-041: what is new and what India plays now (by itself every week)')
    ap.add_argument('--again', nargs='*', metavar='U7', help='--fresh: also when it was done today; --fill: also when the library has something already; --judge: judged once more, all of them or these; --look: a new look')
    ap.add_argument('--fill', action='store_true', help='EK-049: the first set of memes, sounds and music, for an empty shelf (by itself with the first gaming video)')
    ap.add_argument('--cheeky', action='store_true', help='--fill: the cheeky set (EK-053): flirting, double meanings, somebody caught; by itself when a video lives from such jokes')
    ap.add_argument('--shelf', nargs='?', const='', metavar='KIND', help='EK-054: the shelves of film lines, one for each kind of moment; with a kind: its lines; --sort: clips nobody sorted yet; --fill: fetch what is missing')
    ap.add_argument('--care', action='store_true', help='--shelf: the shelves are looked after now: doubles, clearer copies, new lines for the thinnest ones (--dry: only say it; --undo: back)')
    ap.add_argument('--undo', action='store_true', help='--shelf --care: what it changed on clips that were there goes back')
    ap.add_argument('--waiting', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--sort', action='store_true', help='--shelf: packets for the helpers that put clips on their shelves, or their answers')
    ap.add_argument('--shelves', action='store_true', help='EK-054, with a project: the input for the two who choose a film line for each scene, or (when they answered) what they chose; --again: anew')
    ap.add_argument('--pick', nargs=2, metavar=('S3', 'FILM, LINE'), help='EK-054, with a project: a film line he names for a scene (or a kind of moment): looked for by its words, kept as his')
    ap.add_argument('--scene', nargs=3, metavar=('S3', 'first|no|never', 'ID'), help='EK-054, with a project: what he said about a clip for that scene')
    ap.add_argument('--status', action='store_true', help='--fill: how far it is, and what waits for one look')
    ap.add_argument('--right', metavar='1,4,7', help='--fill: these of the sheet are what they should be ("4=0.5-3.2": only these seconds)')
    ap.add_argument('--wrong', metavar='2,3', help='--fill: these are something else (numbers of the sheet, or the id of one in the library)')
    ap.add_argument('--weak', metavar='5,6', help='--fill (EK-054): the right line, but its picture shows only an ear, a back or a wall: offered last, and a better copy is looked for')
    ap.add_argument('--popular', action='store_true', help='EK-049, EK-045: takes the answer of the helper that looked up what is popular now')
    ap.add_argument('--now', action='store_true', help='EK-045: what people laugh about now, how it is used, where it was seen, and what is old by now')
    ap.add_argument('--look', action='store_true', help='with a project (EK-052): what is funny in its picture, for a helper who hears nothing; --now: the weekly look at channels, comments and lists, now; --replays: more curves and videos now (--many 12)')
    ap.add_argument('--heard', action='store_true', help='EK-053, with a project: is the line of the game before each joke loud enough, and does somebody talk over it?')
    ap.add_argument('--quiet', action='store_true', help='EK-052, with a project: the long stretches without anything, and what is seen in them')
    ap.add_argument('--count', action='store_true', help='EK-052, with a project: its memes, jokes and music beside the earlier videos, and how many came from the picture')
    ap.add_argument('--ask', action='store_true', help='--now: the packet for the helper, now (with a project: for its game)')
    ap.add_argument('--replays', action='store_true', help='EK-045: which moments and things viewers of other gaming videos watch again; with --look: fetch more now')
    ap.add_argument('--music', nargs='?', const='', metavar='MOOD', help='EK-045: how many pieces of music there are of each mood; with a mood: each one, its tempo, how often used, what may not fit')
    ap.add_argument('--bright', action='store_true', help='1 January 2027: which clips of the library come up out of black, measured once and written down (new ones: by themselves)')
    ap.add_argument('--dry', action='store_true', help='--bright, --shelf --care: only say it, write nothing')
    ap.add_argument('--designs', nargs='?', const='', metavar='SHEET.jpg', help='EK-043: every design of a written joke (with a file: a sheet of all of them)')
    ap.add_argument('--move', action='store_true', help='EK-041: ... and back into the library')
    ap.add_argument('--judge', action='store_true', help='EK-045: the written jokes with several ideas: the input for the judge, or (when it has answered) its choices')
    ap.add_argument('--loved', action='store_true', help='EK-045: the written jokes he praised or refused; with --add "<the joke>" --why "<his words>" [--refused] [--moment ...], --set J4 liked, --out J4')
    ap.add_argument('--tone', nargs='*', metavar='WORD', help='EK-053, with a project: what this video lives from (adult, roast, chaos ...), with --why and --lines; alone: what is written down')
    ap.add_argument('--lines', nargs='+', metavar='L12', help='--tone: the lines that show it')
    ap.add_argument('--why', help='--loved --add, --said: his own words about the joke; --tone: what the video lives from, in one sentence')
    ap.add_argument('--watch', action='store_true', help='EK-053, with a project: strangers watch the video as it is now; the same command again takes what they said (--again: new ones)')
    ap.add_argument('--score', action='store_true', help='EK-053, with a project: the fun mark of their last look, what nobody laughed at, the weakest places; with --videos: a line for each of these')
    ap.add_argument('--said', nargs=2, metavar=('U4', 'liked|refused'), help='EK-053, with a project: his own verdict on a joke or a clip of this video, with --why "<his words>"')
    ap.add_argument('--agree', action='store_true', help='EK-053, with a project: did the strangers meet the jokes he praised or refused as he did?')
    ap.add_argument('--moment', help='--loved --add: what happened there')
    ap.add_argument('--refused', action='store_true', help='--loved --add: he did not like it')
    ap.add_argument('--set', nargs=2, metavar=('J4', 'liked|refused'), help='--loved: what code could not tell')
    ap.add_argument('--by', help=argparse.SUPPRESS)
    ap.add_argument('--proof', metavar='FOLDER', help='EK-045: old jokes beside new ones on a page, unmarked: the next step (jokeproof.py says how it begins)')
    ap.add_argument('--videos', nargs='+', metavar='PROJECT', help='--proof: draw the moments from these finished videos')
    ap.add_argument('--many', type=int, help='--proof: how many moments (15), at a later step only so many for now; --replays --look: how many more videos')
    ap.add_argument('--seed', type=int, help=argparse.SUPPRESS)
    ap.add_argument('--picks', metavar='TEXT', help='--proof: what he chose, as the page gives it (or a file with it)')
    x = ap.parse_args()
    x.which, x.again = x.again or [], x.again is not None
    if x.proof:
        from . import jokeproof
        jokeproof.command(x)
        return
    if x.shelf is not None or x.shelves or x.pick or x.scene:
        from . import funshelves
        funshelves.command(x)
        return
    if x.tone is not None:
        from . import funtone
        funtone.command(x)
        return
    if x.loved or x.judge:
        from . import funjokes
        funjokes.command(x)
        return
    if x.watch or x.score or x.said or x.agree:
        from . import funscore
        funscore.command(x)
        return
    if x.bright:
        funbright.command(x.dry)
        return
    if x.designs is not None:
        print('\n'.join(jokes.lines()))
        if x.designs:
            out, wrong = jokes.sheet(x.designs)
            print(f'-> {out}' + ''.join(f'\n! {w}' for w in wrong))
        return
    if x.music is not None:
        print('\n'.join(funmusic.report(x.music or None)))
        return
    if x.replays:
        from . import funreplay
        funreplay.command(x)
        return
    if x.now:
        from . import funnow
        funnow.command(x)
        return
    if x.fresh:
        from . import funfresh
        print('-> ' + funfresh.fresh(x.again, say=lambda s: print('   ' + s, flush=True)))
        return
    if x.mark:
        marks = [t.strip() for t in x.tags.split(',') if t.strip()] or die('--tags double')
        for i in x.mark:
            r = by_id(i) or die(f'no {i} in the library')
            save({**r, 'tags': sorted({*(r.get('tags') or []), *(t for t in marks if t[0] != '-')} - {t[1:] for t in marks if t[0] == '-'})})
        print(f"-> {len(x.mark)} marked: {', '.join(marks)}")
        return
    if x.fill or x.popular or x.cheeky:
        from . import funfill
        funfill.command(x)
        return
    if x.heard:
        from . import gameheard
        print('\n'.join(gameheard.report(project_dir(x.project or die('which video? python run.py fun <project> --heard')))))
        return
    if x.quiet or x.count or x.look and x.project:
        from . import funseen
        funseen.command(x)
        return
    if x.forget_version:
        name = Path(x.forget_version).name
        n, known = funlib.forget_version(name), funlib.uses(name)
        print(f'-> {name}: {n} memes, sounds and pieces of music are free again for the next videos (what you took out of it stays written down; build it again and it counts again)' if n else
              f'nothing to forget: {name} ' + ('counts for nothing already' if known else 'is not written down (the names: python run.py library --memes <project>)'))
        return
    if x.undo_move or x.move:
        n = funlib.undo_move() if x.undo_move else funlib.redo_move()
        print('nothing to do: it is there already' if n is None else f"-> {n} memes and sounds are {'in fun/shelf.json again (back: python run.py fun --move)' if x.undo_move else 'in the library again'}")
        return
    if x.add:
        row = add(x.add, x.name or die('--name "what it is"'), (x.feeling or 'funny').lower(), x.what, x.a and secs(x.a), x.b and secs(x.b),
                  [t.strip() for t in x.tags.split(',') if t.strip()], 'sound' if x.sound_only else None, quiet=True)
        if x.talks:
            row = save({**row, 'talks': True})
        print('-> on the shelf: ' + line_of(row))
        return
    if x.project and not (x.out and by_id(x.project)):
        pdir = project_dir(x.project)
        plan = load_json(pdir / 'polish.json') or die(f'no polish.json yet: python run.py polish {pdir.name}')
        if x.out:
            gone = [i for i in x.out if any(str(f.get('id')) == i for f in plan.get('fun') or [])]
            if not gone:
                die(f"no {', '.join(x.out)} in this video's fun")
            from . import funjokes
            funlib.taken_out(pdir.name, funjokes.settle(pdir, [f for f in plan['fun'] if str(f.get('id')) in gone], 0)[0])
            plan['fun'] = [f for f in plan['fun'] if str(f.get('id')) not in gone]
            plan['taken_out'] = {**(plan.get('taken_out') or {}), **{i: 'taken out on purpose' for i in gone}}      # (funmend.py asks for nothing there)
            save_json(pdir / 'polish.json', plan)
            print(f"-> out of the video: {', '.join(gone)}. next: python run.py polish {pdir.name} --build")
            return
        for t, what, ids in story_rows(load_json(pdir / 'timeline.json')):
            print(f'   {fmt_ts(t)}  {ids[0][4:]}  {what}')
        return
    if x.out:
        for i in x.out:
            r = by_id(i) or die(f'no {i} on the shelf')
            if r.get('mine'):
                die(f"{i} is a file in your own folder: take it out there ({r['path']})")
            save({**r, 'gone': True})
            print(f'-> off the shelf: {i} (never offered again; the file stays)')
        return
    rows = find(x.find) if x.find else shelf()
    print(f'{len(rows)} thing(s) on the shelf' + (f' for "{x.find}"' if x.find else '') + ':')
    for r in rows:
        print('   ' + line_of(r))


if __name__ == '__main__':
    main()
