"""EK-040 The fun layer of a gaming video: memes, stickers, emojis, joke captions, single words, sounds, flashes and black cuts, placed as
edited gaming videos place them (measured: docs/knowledge/gaming.md, "The fun").

    python run.py fun                          the shelf: every meme and sound EditKaro has, by feeling
    python run.py fun --find "thief"           ... with these words, or this feeling
    python run.py fun --add <link or file> --name "duck, quack" --feeling fail [--from 0:02 --to 0:05]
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

from . import funlib
from . import fundraw as fd
from .common import CACHE, die, fmt_ts, load_json, project_dir, rate, save_json, settings

FEELINGS = ('fail', 'shock', 'fear', 'win', 'funny', 'confused', 'angry', 'sad', 'awkward', 'sarcasm', 'hype', 'wait')
MOOD_IS = {'money': 'win', 'reveal': 'win', 'love': 'funny', 'meme-ending': 'fail', 'meme-shock': 'shock', 'attention': 'hype', 'whoosh': 'hype'}   # the sound folders
MEDIA = ('.mp4', '.mov', '.webm', '.mkv', '.gif', '.png', '.jpg', '.jpeg', '.webp')
SOUNDS = ('.mp3', '.wav', '.ogg', '.m4a', '.flac', '.aac', '.opus')
KINDS = ('meme', 'emoji', 'joke', 'words', 'flash', 'freeze', 'black', 'sound')
STOPS = ('freeze', 'black')    # (and a meme that fills the picture)
LENGTH = {'meme': 3.0, 'emoji': 1.3, 'joke': 2.4, 'flash': 0.2, 'freeze': 1.6, 'black': 1.2}      # when an entry names no "s"
LONGEST = {'meme': 5.0, 'emoji': 3.0, 'joke': 5.0, 'flash': 0.4, 'freeze': 4.0, 'black': 3.0}
AFTER = (-1.0, 8.0)
APART_S = 4.0                  # two things of the fun layer (words and quiet sounds aside) are this far apart
MAY_MOVE_S = 1.6               # a stop waits at most this long for the end of what is being said
PER_MIN = {'meme': 0.8, 'emoji': 0.6, 'joke': 0.6, 'words': 2.0, 'flash': 0.3, 'freeze': 0.5, 'black': 0.4, 'sound': 1.5}        # at most (gaming.md)
ALL_PER_MIN = 3.0              # all of them together, the words aside
RUNNING = 4                    # a running joke: the same thing at most this often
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
        out.update(kind='clip' if key else 'full', w=p['w'], h=p['h'], **({'key': key} if key else {}))
        if key:                                                 # where its subject is, and from when to when
            c = np.array([int(key[k:k + 2], 16) for k in (5, 3, 1)], np.int16)
            solid = (np.abs(pics.astype(np.int16) - c).sum(3) > 110)
            some = solid.reshape(len(pics), -1).mean(1) > 0.01
            box = solid[some].mean(0) > 0.02 if some.any() else np.ones((h, w), bool)
            ys, xs = np.nonzero(box)
            if len(ys):
                f = p['w'] / w
                x0, y0 = max(0, int((xs.min() - 2) * f)), max(0, int((ys.min() - 2) * f))
                x1, y1 = min(p['w'], int((xs.max() + 3) * f)), min(p['h'], int((ys.max() + 3) * f))
                out['crop'] = [x0, y0, (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2]
            if some.any():
                first, last = int(np.argmax(some)), len(some) - int(np.argmax(some[::-1]))
                out['in'], out['out'] = round(a + max(0, first - 1) / 6, 2), round(a + min(dur, (last + 1) / 6), 2)
                out['s'] = round(out['out'] - out['in'], 2)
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


def resolve(pdir, plan, timeline, anchor, words=None):
    """What each "fun" entry of polish.json is: (jobs, problems, notes). A job: the entry with t (clean seconds), s, stop, row."""
    from .polish import speech_spans
    from .polish import word_span
    items = plan.get('fun') or []
    problems, notes, jobs = [], [], []
    if not isinstance(items, list):
        return [], ['"fun" must be a list'], []
    rows = {r['id']: r for r in shelf()} if any(x.get('item') for x in items if isinstance(x, dict)) else {}
    ev = events(pdir, timeline) if any((x.get('anchor') or {}).get('event') for x in items) else {}
    words = words if words is not None else load_json(Path(pdir) / 'transcript' / 'words.json') or []
    speech = speech_spans(words, timeline, join=0.12)
    total, seen, look = float(timeline['duration']), set(), look_of(pdir)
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
        if kind in ('meme', 'sound') and not row:
            problems.append(f'{name}: "item": which one from the shelf (python run.py fun)')
            continue
        if kind in ('emoji', 'joke') and not str(it.get('text') or '').strip():
            problems.append(f'{name}: "text" is missing')
            continue
        if kind == 'joke' and len(it['text']) > 60:
            problems.append(f'{name}: "{it["text"]}" is longer than 60 letters: nobody reads it in time')
        got = None
        if an.get('event'):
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
            t, w = (got['t'] if kind in ('words', 'emoji', 'sound') else got['t_word_end']), got['words']
        after = it.get('after', 0.0)
        if not isinstance(after, (int, float)) or not AFTER[0] <= after <= AFTER[1]:
            problems.append(f'{name}: "after" must be {AFTER[0]:g} to {AFTER[1]:g} seconds')
            continue
        t = max(0.0, t + float(after))
        s = float(it.get('s') or look.get(f'{kind}_s', LENGTH.get(kind, 1.0)))
        if row and row.get('s') and kind in ('meme', 'sound') and row['kind'] != 'sticker':     # (a freeze goes on after its boom)
            s = min(s if it.get('s') else LONGEST['meme'], float(row['s']))
        s = min(s, LONGEST.get(kind, 8.0))
        stop = is_stop(it, row)
        job = {**it, 'id': name, 'stop': stop, 'row': row, 's': round(s, 3)}
        if kind == 'words':
            ln = [i for i in range(w[0], w[1] + 1)] if an.get('say') else [i for i in range(w[0], len(words)) if words[i]['e'] <= words[w[0]]['s'] + 6]
            at = [(word_span(timeline, words[i]), words[i]['w']) for i in ln]
            at = [(a, b, x) for (a, b), x in at if a is not None and a >= t - 0.02]
            if not at:
                problems.append(f'{name}: no words there')
                continue
            job['list'] = [[round(a - at[0][0], 3), round((at[j + 1][0] if j + 1 < len(at) and at[j + 1][0] - b < 0.4 else b + 0.15) - at[0][0], 3),
                            clean_word(x)] for j, (a, b, x) in enumerate(at)]
            t, job['s'] = at[0][0], job['list'][-1][1]
        if stop:
            q = quiet_from(speech, t)
            if q is None:
                problems.append(f'{name}: the video would stop in the middle of what is said at {fmt_ts(t)}: anchor it on the last word of the sentence')
                continue
            t = q
        elif row and row.get('talks') and it.get('sound', True) and sum(min(b, t + s) - max(a, t) for a, b in speech if b > t and a < t + s) > 0.35:
            problems.append(f"{name}: {row['id']} talks and so do you at {fmt_ts(t)}: \"stop\": true (the video waits for it), or \"sound\": false")
        if stop and total - 0.3 <= t <= total + 1.0:       # the video's last picture: it stops there and ends with it
            t = total
        elif t >= total - 0.3:
            notes.append(f'{name}: after the end of the video: skipped')
            continue
        job['t'] = round(t, 3)
        jobs.append(job)
    jobs.sort(key=lambda j: j['t'])
    return jobs, problems, notes


def clean_word(x):
    return re.sub(r'^[^\w]+|[^\w?!]+$', '', str(x)).upper()


def look_of(pdir):
    """EK-037: the lines of his gaming card in use for this video ({} = LENGTH and PER_MIN as they are written here)."""
    from . import stylekinds
    return stylekinds.in_use('gaming', pdir)


def per_minute(look):
    """At most so many of each kind a minute. (All of them together stay under ALL_PER_MIN: a card changes the mix, it never makes it loud.)"""
    return {k: look.get(f'fun_{k}', v) for k, v in PER_MIN.items()}


def check(pdir, plan, timeline, anchor, words=None):
    """`polish --check`'s part: (problems, notes); how the rules of gaming.md, "The fun", are kept."""
    if not plan.get('fun'):
        return [], []
    want = on(pdir, timeline)
    if not want:
        return [], [f"the fun layer is off for this video: the {len(plan['fun'])} in polish.json are left out"]
    jobs, problems, notes = resolve(pdir, plan, timeline, anchor, words)
    minutes = max(1.0, float(timeline['duration']) / 60)
    big = [j for j in jobs if j['kind'] not in ('words', 'sound')]
    for a, b in zip(big, big[1:]):
        end = a['t'] + (0 if a['stop'] else a['s'])
        if b['t'] - end < (APART_S if not b.get('with') else 0) and not (a['kind'] == 'flash' or b['kind'] == 'flash'):
            problems.append(f"{b['id']} comes {max(0.0, b['t'] - end):.1f} s after {a['id']} ({fmt_ts(b['t'])}): keep {APART_S:g} s, take the weaker one out")
    uses = {}
    for j in jobs:
        key = (j.get('item') or (j['kind'], str(j.get('text') or '').lower())) if j['kind'] not in ('words', 'flash', 'freeze', 'black') else None
        if key:
            uses.setdefault(key, []).append(j)
    for key, js in uses.items():
        if len(js) > 1 and not all(j.get('running') for j in js):
            problems.append(f"{js[1]['id']}: the same thing as {js[0]['id']}: once a video, or it is a running joke (\"running\": true on each, at most {RUNNING})")
        elif len(js) > RUNNING:
            problems.append(f"{js[-1]['id']}: a running joke at most {RUNNING} times")
    for kind, most in per_minute(look_of(pdir)).items():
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
        if j['stop'] and any(-0.2 < j['t'] - t < 1.2 for t, _ in lines):
            notes.append(f"{j['id']}: a character of the game is speaking around {fmt_ts(j['t'])}: is the sentence over when the video stops?")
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


PLACES = {'left': (0.22, 0.55), 'right': (0.78, 0.55), 'top': (0.5, 0.2), 'bottom': (0.5, 0.82), 'bottom-low': (0.5, 0.9), 'bottom-west': (0.32, 0.86),
          'bottom-east': (0.68, 0.86), 'center': (0.5, 0.5), 'top-left': (0.2, 0.25),
          'top-right': (0.8, 0.25), 'bottom-left': (0.2, 0.75), 'bottom-right': (0.8, 0.75)}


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
    if kind in ('joke', 'words'):
        h = {'small': 0.07, 'large': 0.13}.get(job.get('size'), 0.095 if kind == 'joke' else 0.12)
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


def stop_clip(job, timeline, out_dir, story=()):
    """The mp4 a stop plays: a meme that fills the picture (its sides blurred when it is narrower), a frozen picture that creeps closer (in
    black and white unless "grey": false), or a black card; words on it when it has any; its sound at its level. A sticker or a clip without its
    background doesn't fill the picture: the game's picture stands still behind it. -> (path, frames)"""
    import hashlib
    import json
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    n = max(2, int(round(job['s'] * float(fps))))
    row, kind = job.get('row'), job['kind']
    look = {k: job.get(k) for k in ('kind', 's', 'text', 'grey', 'to', 'push', 'colour', 'where', 'sound')}
    src = Path(row['path']) if row else None
    over = kind == 'meme' and row['kind'] in ('sticker', 'clip')
    still = None if kind != 'freeze' and not over else picture_at(timeline, max(0.0, job['t'] - 1.5 / float(fps)))
    sig = hashlib.md5(json.dumps([3, look, row and [row['id'], row.get('in'), row.get('out'), src.stat().st_size, loudness(row, True) if row.get('sound') else 0],
                                  W, H, str(fps), hashlib.md5(still.tobytes()).hexdigest() if still is not None else ''], sort_keys=True, default=str).encode()).hexdigest()[:8]
    out = Path(out_dir) / f"{job['id']}-{sig}.mp4"
    if out.exists():
        return out, n
    out_dir.mkdir(parents=True, exist_ok=True)
    fr, d = f'{fps.numerator}/{fps.denominator}', float(Fraction(n) / fps)
    sound = bool(row and row.get('sound') and job.get('sound', True))
    a = float((row or {}).get('in') or 0.0)
    ins, vf, words = [], '', None
    if job.get('text') and not over:
        words = fd.words_picture(job['text'], W, H, 0.10, job.get('colour') or '#FFFFFF')
    if kind == 'meme' and row['kind'] != 'sound' and not over:
        ins = ['-ss', f'{a:.3f}', '-t', f'{d + 0.2:.3f}', '-i', str(src)]
        wide = (row.get('w') or 16) / max(1, row.get('h') or 9)
        if abs(wide - W / H) < 0.12 * W / H:
            vf = f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
        else:
            vf = (f'[0:v]split[x][y];[x]scale={W // 8}:{H // 8}:force_original_aspect_ratio=increase,crop={W // 8}:{H // 8},boxblur=6,scale={W}:{H},eq=brightness=-0.12[b];'
                  f'[y]scale={W}:{H}:force_original_aspect_ratio=decrease[f];[b][f]overlay=(W-w)/2:(H-h)/2')
        vf += f',fps={fr},setsar=1,tpad=stop_mode=clone:stop_duration=2'
        pipe = None
    else:
        ins = ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', fr, '-i', '-']
        vf = '[0:v]null'
        import cv2

        def drawn():
            if kind == 'black' or still is None:
                page = np.zeros((H, W, 3), np.uint8)
                for _ in range(n):
                    yield page
                return
            if over:
                for page in fd.frames(drawing(job, timeline, story), W, H, fps):
                    a = page[..., 3:].astype(np.uint16)
                    yield ((page[..., :3] * a + still * (255 - a)) // 255).astype(np.uint8)
                return
            g = cv2.cvtColor(cv2.cvtColor(still, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB) if job.get('grey', True) else still
            fx, fy = job.get('to') or face_point(timeline)
            for k in range(n):
                z = 1 + float(job.get('push', 0.10)) * k / n
                yield cv2.warpAffine(g, np.array([[z, 0, fx * W * (1 - z)], [0, z, fy * H * (1 - z)]], np.float32), (W, H), flags=cv2.INTER_LINEAR,
                                     borderMode=cv2.BORDER_REPLICATE)
        pipe = drawn()
    if words is not None:
        png = Path(out_dir) / f"{job['id']}-{sig}.png"
        from PIL import Image
        Image.fromarray(words).save(png)
        ins += ['-i', str(png)]
        cx, cy = PLACES.get(job.get('where') if isinstance(job.get('where'), str) else 'bottom', PLACES['bottom'])
        if kind == 'black' and not job.get('where'):
            cx, cy = 0.5, 0.5
        vf += f'[p];[p][1:v]overlay={int(cx * W - words.shape[1] / 2)}:{int(cy * H - words.shape[0] / 2)}'
    k_in = 2 if words is not None else 1
    if sound:
        ins += ['-ss', f'{a:.3f}', '-t', f'{d:.3f}', '-i', str(src)]
        af = (f'[{k_in}:a]volume={loudness(row, True):.2f}dB,alimiter=limit=0.9:level=disabled,aresample=48000,apad,atrim=end={d:.4f},'
              f'afade=t=out:st={max(0.0, d - 0.08):.3f}:d=0.08[s]')
    else:
        ins += ['-f', 'lavfi', '-t', f'{d:.4f}', '-i', 'anullsrc=r=48000:cl=stereo']
        af = f'[{k_in}:a]anull[s]'
    cmd = ['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', f'{vf},format=yuv420p[v];{af}', '-map', '[v]', '-map', '[s]', '-frames:v', str(n), '-r', fr,
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-c:a', 'aac', '-b:a', '192k', '-ac', '2', str(out)]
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
    root = Path(pdir) / 'polish' / 'fun'
    want = on(pdir, timeline)
    if not plan.get('fun') or not want:
        shutil.rmtree(root, ignore_errors=True)
        return []
    jobs, problems, _ = resolve(pdir, plan, timeline, anchor, words)
    jobs = [j for j in jobs if not (want == 'light' and j['kind'] == 'meme')]
    from . import gaming
    W, H, fps = timeline['width'], timeline['height'], rate(timeline['fps'])
    story = gaming.happened(pdir, timeline)['story']
    v6 = timeline['tracks'].setdefault('V6', [])
    stops, sounds, kept, made = [], [], set(), []
    for j in jobs:
        uid, row = re.sub(r'[^A-Za-z0-9_-]', '', j['id']), j['row']
        what = j.get('item') or j.get('text') or j['kind']
        try:
            if j['stop']:
                path, n = stop_clip(j, timeline, root, story)
                kept.add(path.stem)
                stops.append({'id': j['id'], 'f': frame(j['t']), 'len_f': n, 'path': str(path.resolve()), 'kind': j['kind'], 'why': j.get('why', ''),
                              'label': f"{j['id']} {j['kind']}: {what}"[:60]})
                made.append(f"{j['id']} {what} at {fmt_ts(j['t'])} (the video waits {n / float(fps):.1f} s)")
                continue
            if row and row.get('sound') and j.get('sound', True):
                lead = min(float(row.get('peak_s') or 0.0), 0.12) if j['kind'] == 'sound' else 0.0
                at = max(0.0, j['t'] - float(row.get('from_s') or 0.0) - lead)
                sounds.append({'t': j['t'], 'start': round(at, 3), 'mood': 'fun', 'path': row['path'], 'offset': float(row.get('in') or 0.0),
                               'length': round(min(j['s'] + 0.4, float(row.get('s') or j['s'])) if j['kind'] != 'sound' else min(float(row.get('s') or 3.0), float(j.get('s') or 8.0)), 3),
                               'gain_db': loudness(row, False), 'id': uid, 'why': j.get('why', '')})
            if j['kind'] == 'sound':
                made.append(f"{j['id']} the sound {what} at {fmt_ts(j['t'])}")
                continue
            job = drawing(j, timeline, story)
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
                   'fun': j['kind'], 'hook': False, 'label': f"{j['id']} {j['kind']}: {what}"[:60]})
        made.append(f"{j['id']} {what} at {fmt_ts(j['t'])}")
    v6.sort(key=lambda x: x['rec_f'])
    for p in root.iterdir() if root.is_dir() else ():
        if p.name != 'sheet.jpg' and (p.name if p.is_dir() else p.stem) not in kept:
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    if stops:
        timeline['stops'] = stops
    report.append(f"the fun: {len(made)} thing(s)" + (': ' + '; '.join(made) if made else ''))
    credits(pdir, jobs)
    funlib.used(Path(pdir).name, plan['fun'], {j['id']: j['t'] for j in jobs})
    try:
        if made:
            sheet(pdir, timeline)
    except Exception as e:                                  # (only a picture to look at)
        report.append(f'! polish/fun/sheet.jpg: {type(e).__name__}: {str(e)[:120]}')
    return sounds


def drawing(j, timeline, story):
    """The job fundraw.make draws for one entry."""
    W, H = timeline['width'], timeline['height']
    kind = j['kind']
    if kind == 'flash':
        return {'kind': 'flash', 'dur': j['s']}
    w, h = shape(j, W, H)
    avoid, where = avoid_at(timeline, j['t'], j['s'], story), j.get('where')
    if isinstance(where, (list, tuple)) and len(where) == 2:
        cx, cy = spot(w, h, [], [tuple(float(x) for x in where)])
    elif where in PLACES:
        cx, cy = spot(w, h, [], [PLACES[where]])
    else:
        cx, cy = spot(w, h, avoid, [PLACES[x] for x in (('bottom', 'bottom-low', 'bottom-west', 'bottom-east', 'top', 'center') if kind in ('joke', 'words') else
                                                        ('left', 'right', 'top-left', 'top-right', 'bottom-left', 'bottom-right', 'top'))])
    if fills(j):
        cx, cy, h = 0.5, 0.5, max(1.0, h / w)
    base = {'dur': j['s'], 'cx': round(cx, 4), 'cy': round(cy, 4), 'h': round(h, 4)}
    if kind == 'emoji':
        return {**base, 'kind': 'emoji', 'text': j['text'], 'motion': j.get('motion') or 'pop'}
    if kind == 'joke':
        size = {'small': 0.07, 'large': 0.13}.get(j.get('size'), 0.095)
        return {**base, 'kind': 'joke', 'h': size, 'text': j['text'], 'colour': j.get('colour') or '#FFFFFF', 'motion': j.get('motion') or 'pop'}
    if kind == 'words':
        return {**base, 'kind': 'words', 'h': 0.12, 'list': j['list'], 'colour': j.get('colour') or WHO.get(j.get('who') or 'you', WHO['you'])}
    r = j['row']
    if fills(j):
        return {**base, 'kind': r['kind'], 'item': r, 'motion': j.get('motion') or 'cut'}
    if r['kind'] == 'full':                                 # (a full picture over the game: a small screen)
        return {**base, 'kind': 'clip', 'item': {**r, 'key': None}, 'motion': j.get('motion') or 'pop'}
    return {**base, 'kind': 'sticker' if r['kind'] == 'sticker' else 'clip', 'item': r, 'motion': j.get('motion') or ('rise' if r['kind'] == 'clip' else 'pop')}


def credits(pdir, jobs):
    """polish/fun-credits.md: where each clip and sound is from (his file, his to read before he uploads)."""
    rows = {j['row']['id']: j for j in jobs if j.get('row')}
    f = Path(pdir) / 'polish' / 'fun-credits.md'
    if not rows:
        f.unlink(missing_ok=True)
        return
    L = ['# Where the memes and sounds of this video are from', '',
         'Many are short pieces of films and shows. Everybody uses them, but a claim on YouTube is possible: then take that one out in Resolve.', '']
    L += [f"- {fmt_ts(j['t'])} {r}: {j['row']['what']} ({j['row'].get('source')})" for r, j in sorted(rows.items(), key=lambda x: x[1]['t'])]
    f.write_text('\n'.join(L) + '\n', encoding='utf-8')


# ---------------------------------------------------------------- what Claude reads

def lines(pdir, timeline):
    """The fun part of polish-input.txt: how, how many at most, and the shelf."""
    want = on(pdir, timeline)
    if not want:
        return ['THE FUN: off for this video (no memes, no stickers).']
    m = max(1.0, float(timeline['duration']) / 60)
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
    if rows:
        L.append('THE SHELF:')
        for feel in FEELINGS:
            got = [r for r in rows if r['feeling'] == feel]
            if got:
                L.append(f'  {feel}: ' + '; '.join(f"{r['id']} ({'sound' if r['kind'] == 'sound' else r['kind']}{', %.1f s' % r['s'] if r.get('s') else ''}): {r['what']}" for r in got))
    else:
        L.append('THE SHELF is empty (python run.py fun --fill): captions, words, freezes, black cuts and emojis work without it.')
    return L


def story_rows(timeline):
    """The storyboard's rows: [(clean seconds, what, [id])]."""
    f = float(rate(timeline['fps']))
    out = [(s['f'] / f, f"The video stops {s['len_f'] / f:.1f} s: {s['label'].split(' ', 1)[1]}" + (f" ({s['why']})" if s.get('why') else ''), [f"fun-{s['id']}"])
           for s in timeline.get('stops') or []]
    out += [(it['rec_f'] / f, f"Over the game: {it['label'].split(' ', 1)[1]}", [f"fun-{it['id']}"])
            for it in timeline['tracks'].get('V6') or [] if it.get('graphic') == 'fun']
    return sorted(out)


def sheet(pdir, timeline):
    """polish/fun/sheet.jpg: a row for each thing of the fun layer, its start, its middle and its end as they look in the video, with the words
    said just before. For Claude's own look, the critic and the viewer. -> its path, or None without any."""
    import cv2
    from .graphics import _frames
    f, W, H = float(rate(timeline['fps'])), timeline['width'], timeline['height']
    w, h = 480, int(round(480 * H / W))
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    from .polish import word_span
    things = [('stop', s['f'], s['len_f'], s) for s in timeline.get('stops') or []] + \
             [('over', it['rec_f'], it['len_f'], it) for it in timeline['tracks'].get('V6') or [] if it.get('graphic') == 'fun']
    if not things:
        return None
    said, rows = [(a, b, x['w']) for x in words for a, b in [word_span(timeline, x)] if a is not None], []
    for how, f0, n, it in sorted(things, key=lambda x: x[1]):
        tiles = []
        for k in (min(2, n - 1), n // 2, max(0, n - 3)):
            if how == 'stop':
                img = next(_frames(it['path'], k / f, 1, w, h), None)
            else:
                img = picture_at(timeline, (f0 + k) / f)
                m = timeline['media'][it['media']]
                top = cv2.imdecode(np.fromfile(m['frames_pattern'] % (m['frames_first'] + k), np.uint8), cv2.IMREAD_UNCHANGED)
                if img is not None and top is not None:
                    a = top[..., 3:].astype(np.float32) / 255
                    img = (img * (1 - a) + top[..., 2::-1] * a).astype(np.uint8)
                img = None if img is None else cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
            tiles.append(np.zeros((h, w, 3), np.uint8) if img is None else img)
        row = np.concatenate([np.full((34, 3 * w, 3), 30, np.uint8), np.concatenate(tiles, 1)], 0)
        before = ' '.join(x for a, b, x in said if f0 / f - 4 < b <= f0 / f + 0.3)[-90:]
        text = f"{it['label']}  {fmt_ts(f0 / f)}  {n / f:.1f} s" + ('  STOP' if how == 'stop' else '') + f'   he said: "{before}"'
        cv2.putText(row, text.encode('ascii', 'replace').decode()[:150], (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1, cv2.LINE_AA)
        rows.append(row)
    out = Path(pdir) / 'polish' / 'fun' / 'sheet.jpg'
    page = np.concatenate(rows, 0)
    ok, data = cv2.imencode('.jpg', cv2.cvtColor(page, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 82])
    data.tofile(out)
    return out


def critic_lines(pdir, timeline):
    """What the critic and the viewer are told about it."""
    rows = story_rows(timeline)
    if not rows:
        return []
    return ['THE FUN (added on purpose; a row each in polish/fun/sheet.jpg of the project: look at it): ' + '; '.join(f'{ids[0][4:]} {fmt_ts(t)} {what}' for t, what, ids in rows),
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
    ap.add_argument('--talks', action='store_true', help='somebody speaks in it: the video stops for it')
    ap.add_argument('--sound-only', action='store_true')
    ap.add_argument('--out', nargs='+')
    ap.add_argument('--undo-move', dest='undo_move', action='store_true', help='EK-041: the shelf as a file again, as before')
    ap.add_argument('--move', action='store_true', help='EK-041: ... and back into the library')
    x = ap.parse_args()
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
            funlib.taken_out(pdir.name, [f for f in plan['fun'] if str(f.get('id')) in gone])
            plan['fun'] = [f for f in plan['fun'] if str(f.get('id')) not in gone]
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
