"""EK-041 New memes, sounds and music for the library: fetched slowly, looked at and listened to, and only then put on the shelf.

    python -m editkaro.funfetch --get <list.json>        fetch what a list names, one file every few seconds: [{"url", "title", "page"}]
    python -m editkaro.funfetch --look [clip|sound]      Gemini looks at and hears what was fetched, ten at a time (never one of his recordings)
    python -m editkaro.funfetch --sheets                 ... or, when Gemini has no time: packets for Claude helpers (pictures, title, the words EditKaro's
                                                         own speech model heard); --read takes their answers in
    python -m editkaro.funfetch --take                   what is good goes on the shelf, the rest is written down with the reason

Everything waits in fun/new/ until it was looked at. Where to look (web addresses) is no part of EditKaro: it is in fun/sources.json on this
computer. He looks at every video before he uploads it (his words, 27 Dec 2026), so a child in a harmless clip, another site's sign, film blood or a
religious person, a cheeky joke, a double meaning or a hard fall is a mark on the storyboard (lookfirst.py), never a reason to leave a clip out. EditKaro
itself never fetches: anybody fully naked, pornography, anybody under 18 in such a way (funtone.py), a real child who is hurt, bullied or laughed at, a real
person's death or grave injury, hate against people for their religion or caste. Rough words stay.
A file is asked for once; a site that refuses is left alone for the rest of the day. Nothing behind a link shortener, a password or an
installer is ever opened: only plain picture, video and sound files.
"""
import argparse
import datetime
import json
import random
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import fun, funlib
from .common import load_json, save_json
from .funlearn import MOMENTS

PACE_S = 5.0                  # a file every ... from one site
WAIT_S = 130.0                # ... and this long for one answer
AT_ONCE = 10                  # clips in one look
AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
MOST_MB = 60
LARGE_MUSIC = 6_000_000       # a piece of music above this is made small (it lies under his voice)
FILES = fun.MEDIA + fun.SOUNDS
WORTH = ('full', 'clip', 'sticker', 'sound', 'music')
OUT = ('', 'child_harmed', 'explicit', 'under_18', 'attacks_faith', 'real_harm', 'bad_quality', 'not_a_meme', 'same_as_another')
TAGS = ('rough', 'politician', 'song', 'child', 'sign', 'blood', 'religion', 'double', 'adult')       # (the last six: lookfirst.MARKS)


def home():
    return fun.home() / 'new'


def sources():
    """fun/sources.json: {"popular": [pages of a sound list], "catalogues": [lists of clips], "channels": [...], "strict": [...]}; {} without it."""
    return load_json(fun.home() / 'sources.json', {}) or {}


def state():
    return load_json(home() / 'new.json', {}) or {}


def keep(**changes):
    """Entries of new.json: {id: {'url', 'title', 'page', 'file', 'why', 'look', 'taken', 'left'}}. Fetching and looking run at the same time, so
    each waits for the other's writing."""
    home().mkdir(parents=True, exist_ok=True)
    lock, start = home() / 'new.lock', time.monotonic()
    while True:
        try:
            lock.touch(exist_ok=False)
            break
        except (FileExistsError, PermissionError):
            if time.monotonic() - start > 15:                # (left behind by a window that was closed)
                break
            time.sleep(0.05)
    try:
        doc = state()
        for k, v in changes.items():
            doc[k] = {**doc.get(k, {}), **v}
        save_json(home() / 'new.json', doc)
    finally:
        lock.unlink(missing_ok=True)


def key_of(url):
    p = urllib.parse.urlparse(url)
    return fun.slug(Path(urllib.parse.unquote(p.path)).stem)[:60] if p.path else fun.slug(url)


def read(url, timeout=40, most=MOST_MB):
    """The bytes of a web address, asked as a browser does."""
    req = urllib.request.Request(urllib.parse.quote(url, safe=":/?&=%+,;@#~!$'()*"), headers={'User-Agent': AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(most * 1_000_000 + 1)
    if len(data) > most * 1_000_000:
        raise OSError(f'larger than {most} MB')
    return data


def is_media(data, ext):
    """The first bytes are those of a picture, a video or a sound (a page that says "not found" is neither)."""
    return (data[4:8] == b'ftyp' or data[:4] in (b'\x1aE\xdf\xa3', b'RIFF', b'OggS', b'fLaC', b'GIF8', b'\x89PNG') or data[:3] == b'ID3' or data[:2] in (b'\xff\xd8', b'\xff\xfb', b'\xff\xf3', b'\xff\xf2', b'\xff\xfa', b'\xff\xe3')
            ) and ext in FILES


def get(items, pace=PACE_S, say=print):
    """Fetches what isn't here yet, slowly: one file at a time from a site, several sites side by side. A refusal (403, 429) ends it for that
    site. -> how many came"""
    from concurrent.futures import ThreadPoolExecutor
    have, sites = state(), {}
    for x in items:
        kid = x.get('id') or key_of(x['url'])
        if not have.get(kid, {}).get('file') and not have.get(kid, {}).get('why'):
            sites.setdefault(urllib.parse.urlparse(x['url']).netloc, []).append((kid, x))

    def one(site):
        came = 0
        for k, (kid, x) in enumerate(sites[site], 1):
            ext = Path(urllib.parse.urlparse(x['url']).path).suffix.lower()
            try:
                data = read(x['url'])
                if not is_media(data, ext):
                    raise ValueError('no picture, video or sound file')
                f = home() / f'{kid}{ext}'
                f.write_bytes(data)
                keep(**{kid: {**x, 'file': f.name, 'got': datetime.date.today().isoformat()}})
                came += 1
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429, 503):
                    say(f'! {site} refuses ({e.code}): left alone for today, {k - 1} of {len(sites[site])} asked')
                    return came
                keep(**{kid: {**x, 'why': f'error {e.code}'}})
            except Exception as e:
                keep(**{kid: {**x, 'why': f'{type(e).__name__}: {str(e)[:80]}'}})
            if k % 20 == 0:
                say(f'{site}: {came} fetched, {k} of {len(sites[site])} asked')
            time.sleep(pace + random.random() * pace * 0.4)
        return came
    home().mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max(1, min(4, len(sites)))) as ex:
        came = sum(ex.map(one, sites))
    say(f'-> {came} new files in {home()}')
    return came


# ---------------------------------------------------------------- looking and listening

PROMPT = """These are {n} short {what} from meme collections, one after the other. Before each one a dark card shows its NUMBER.
You know Indian (Hindi, Hinglish) and worldwide memes well. An editor of funny gaming videos will put them where they fit, so he must know what each one
is. Watch and LISTEN to each and write one item for every number:
- "n": the number on the card before it;
- "words": every word spoken or sung in it, in Hinglish (Latin letters), exactly; empty when nobody speaks;
- "what": what is seen and heard, in one short sentence: who does what, his face, the feeling;
- "name": three to five words to call it by, the famous words of it first;
- "from": the film, show, person or video it is from, ONLY when you know it, else empty;
- "feeling": the one it fits best;  "moments": up to four kinds of moment it fits, the best first;
- "use": in one short sentence: when an editor plays it;
- "start", "end": the seconds inside the clip (0 = its first picture after the card) of the best piece: the whole joke and nothing else, at most 6 seconds,
  never cutting a word;
- "talks": true when somebody speaks words in it;
- "rough": true when it has a swear word;  "politician": true when a politician is in it;  "song": true when a film song or a known song plays;
- "child": true when a child or a teenager is in it;  "sign": true when a website's or channel's name lies over it;  "blood": true when a film, show or
  game shows blood or a death;  "religion": true when a religious person, sign or word is in it;  "double": true when its
  words have a double meaning;  "adult": true when it is cheeky: a flirt, a seduction, a sexy song or sound, somebody who thinks of sex (these six are only marks,
  never a reason to leave it out: these videos are for grown-ups);
- "out": the reason not to use it, empty when it is fine: child_harmed (a REAL child is hurt, bullied, frightened or laughed at; a child who acts, plays, is cheeky, or
  cries in a film is fine), explicit (somebody fully naked, sex that is shown, the sound of pornography; a flirt, a kiss, a sexy dance or song, a dirty joke are fine), under_18 (anything
  romantic or sexual with somebody who is or looks under 18), attacks_faith (hate against
  people for their religion or caste; a joke with a religious person or word in it is fine), real_harm (a real person dies or is gravely injured; a fall, a slap, a fight are fine),
  bad_quality (you can hardly see or hear it), not_a_meme (nobody would laugh). Swearing is no reason;
- "sure": 0 to 1.
The titles the collection gives them (for a sound without words nearly always right: name it after its title, never after a film or show you only
guess; a line of speech is what you HEAR, not what the title says):
"""


def schema():
    t, b, n = {'type': 'string'}, {'type': 'boolean'}, {'type': 'number'}
    return {'type': 'object', 'required': ['items'], 'properties': {'items': {'type': 'array', 'items': {
        'type': 'object', 'required': ['n', 'words', 'what', 'name', 'feeling', 'moments', 'talks', 'out', 'sure'], 'properties': {
            'n': {'type': 'integer'}, 'words': t, 'what': t, 'name': t, 'from': t, 'feeling': {'type': 'string', 'enum': list(fun.FEELINGS)},
            'moments': {'type': 'array', 'items': {'type': 'string', 'enum': list(MOMENTS)}}, 'use': t, 'start': n, 'end': n, 'talks': b, 'rough': b, 'politician': b,
            'song': b, 'child': b, 'sign': b, 'blood': b, 'religion': b, 'double': b, 'adult': b, 'out': t, 'sure': n}}}}}


def card(n, w, h):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (w, h), (22, 24, 30))
    try:
        font = ImageFont.truetype('arialbd.ttf', h // 2)
    except OSError:
        font = ImageFont.load_default(h // 2)
    ImageDraw.Draw(im).text((w / 2, h / 2), str(n), fill=(255, 214, 60), font=font, anchor='mm')
    return im


def reel(files, out, w=480, h=270, card_s=1.0, most=20.0, spans=None):
    """One video of several clips, a card with its number before each; spans: (from, to) of each, or None = all of it. -> [seconds each starts at]"""
    out.parent.mkdir(parents=True, exist_ok=True)
    ins, parts, starts, t = [], [], [], 0.0
    for k, f in enumerate(files):
        png = out.with_name(f'{out.stem}-{k + 1}.png')
        card(k + 1, w, h).save(png)
        p = fun._probe(f)
        a, b = (spans[k] if spans else None) or (None, None)
        s = min(most, max(0.2, (b or p['dur'] or 1.0) - (a or 0.0)))
        i = len(ins)
        ins.append(['-loop', '1', '-t', f'{card_s}', '-i', str(png)])
        ins.append([*(['-ss', f'{a:.3f}'] if a else []), '-t', f'{s:.3f}', '-i', str(f)])
        look = (f'[{i + 1}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps=15,setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration={s:.3f},trim=end={s:.3f},setpts=PTS-STARTPTS[v{i + 1}]'
                if p['w'] else f'color=0x101216:s={w}x{h}:r=15:d={s:.3f},setsar=1,format=yuv420p[v{i + 1}]')
        hear = f'[{i + 1}:a]aresample=24000,aformat=channel_layouts=mono,apad,atrim=end={s:.3f},asetpts=PTS-STARTPTS[a{i + 1}]' if p['sound'] else f'anullsrc=r=24000:cl=mono:d={s:.3f}[a{i + 1}]'
        parts += [f'[{i}:v]fps=15,setsar=1,format=yuv420p,trim=end={card_s},setpts=PTS-STARTPTS[v{i}]', f'anullsrc=r=24000:cl=mono:d={card_s}[a{i}]', look, hear]
        starts.append(round(t + card_s, 3))
        t += card_s + s
    n = 2 * len(files)
    graph = ';'.join(parts) + ';' + ''.join(f'[v{i}][a{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=1[v][a]'
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *[x for i in ins for x in i], '-filter_complex', graph, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset',
                        'veryfast', '-crf', '28', '-c:a', 'aac', '-b:a', '64k', str(out)], capture_output=True)
    for k in range(len(files)):
        out.with_name(f'{out.stem}-{k + 1}.png').unlink(missing_ok=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode('utf-8', 'replace').strip()[-300:])
    return starts


def kind_of(f):
    return 'sound' if Path(f).suffix.lower() in fun.SOUNDS else 'clip'


def waiting():
    """What was fetched and nobody looked at yet: [id]."""
    return [k for k, x in state().items() if x.get('file') and not x.get('mood') and not x.get('look') and not x.get('taken') and not x.get('left') and (home() / x['file']).exists()]


def look(which=None, say=print, turns=10, together=5):
    """What was fetched and not looked at yet, ten at a time, to Gemini: its answers go into new.json. -> how many were answered"""
    from concurrent.futures import ThreadPoolExecutor

    from . import assets, gemini
    from .funlearn import refused, ways
    todo = {}
    for kid, x in state().items():
        if x.get('file') and not x.get('mood') and not x.get('look') and not x.get('taken') and (home() / x['file']).exists() and which in (None, kind_of(x['file'])):
            todo.setdefault(kind_of(x['file']), []).append(kid)
    packs = [(kind, ids[i:i + AT_ONCE]) for kind, ids in todo.items() for i in range(0, len(ids), AT_ONCE)]
    keys = assets.keys_now('gemini')
    if not keys:
        say('no Gemini key: a helper looks at the sheets instead (--sheets)')
        return 0
    if not ways(keys, 1):
        say(f'Gemini has no free questions left today: {sum(map(len, todo.values()))} files wait (tomorrow, or --sheets)' if todo else 'nothing waits')
        return 0
    import threading
    lock, done = threading.Lock(), []

    def one(job):
        k, (kind, ids) = job
        names, video = state(), home() / 'reels' / f'{kind}-{ids[0]}.mp4'
        last = ''
        try:
            reel([home() / names[i]['file'] for i in ids], video)
        except Exception as e:
            say(f'! reel {k + 1}: {str(e)[:160]}')
            return
        for key, m in ways(keys, turns, k):
            gemini._LIMIT.end = time.monotonic() + WAIT_S     # (a busy model can hang for ten minutes: the next key instead)
            try:
                up = gemini.upload(video, k=key)
                got = gemini.ask(up, PROMPT.format(n=len(ids), what='clips' if kind == 'clip' else 'sounds (the picture stays dark)') + '\n'.join(f"{j}: {names[i].get('title') or '?'}" for j, i in enumerate(ids, 1)), schema(), k=key, m=m, fps=2)
            except Exception as e:
                last = str(e)[:140]
                if not refused(keys, key, m, e):
                    time.sleep(5)
                continue
            finally:
                gemini._LIMIT.end = None
            answers = {int(i['n']): i for i in got.get('items') or [] if isinstance(i, dict) and str(i.get('n')).isdigit()}
            with lock:
                keep(**{i: {'look': {**answers[j], 'by': m}} for j, i in enumerate(ids, 1) if j in answers})
                done.extend(i for j, i in enumerate(ids, 1) if j in answers)
                say(f'{kind}s {k + 1} of {len(packs)}: {len(answers)} of {len(ids)} looked at')
            video.unlink(missing_ok=True)
            return
        say(f'! {kind}s {k + 1} of {len(packs)}: no answer ({last})')
    with ThreadPoolExecutor(together) as ex:
        list(ex.map(one, enumerate(packs)))
    return len(done)


# ---------------------------------------------------------------- the second way: helpers look at sheets

IN_A_PACKET = 24
ASK = """You look at {n} short {what} from meme collections for an editor of funny gaming videos, who must know what each one is. For each NUMBER you get the
title the collection gave it, how long it is, the words a speech model heard in it (often wrong, in Hinglish; the title helps; in a long clip [3.2] = the
second the next word starts){pictures}. You can't hear it:
say what you see, and never name a film, a show or a person you only guess; no name from a face alone, only from the title or the words.
Write {to} : {{"items": [one item for every number]}}, plain JSON, nothing else. Each item:
"""


def said(files, gap=1.5, most=20.0):
    """The words spoken in each file, by EditKaro's own quick speech model: all of them in one go. A clip of more than 6 seconds has its
    seconds between the words, [3.2], so that the best piece can be cut out of it. -> [text]"""
    import numpy as np

    from .quickwords import listen
    parts, at, t = [], [], 0.0
    for f in files:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-t', f'{most}', '-i', str(f), '-vn', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout
        x = np.frombuffer(raw, dtype=np.float32)
        parts += [x, np.zeros(int(gap * 16000), dtype=np.float32)]
        at.append((t, t + len(x) / 16000 + gap / 2))
        t += len(x) / 16000 + gap
    words = listen(np.concatenate(parts))[0] if parts else []
    out = []
    for a, b in at:
        text, last = '', -9.0
        for w in (w for w in words if a <= w['s'] < b):
            t = w['s'] - a
            if b - a > 6 + gap / 2 and (t - last >= 2.0 or text.endswith(('.', '?', '!', ','))):
                text, last = f'{text} [{t:.1f}]', t
            text = f"{text} {w['w'].strip()}"
        out.append(text.strip())
    return out


def sheet(rows, out, w=236, h=133):
    """rows: [(number, title, file)]: four pictures of each clip in a row, its number before them, two clips side by side."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        big, small = ImageFont.truetype('arialbd.ttf', 22), ImageFont.truetype('arial.ttf', 15)
    except OSError:
        big, small = ImageFont.load_default(22), ImageFont.load_default(15)
    W, H = 4 * w + 14, h + 30
    im = Image.new('RGB', (2 * W, H * ((len(rows) + 1) // 2)), (22, 24, 30))
    d = ImageDraw.Draw(im)
    for k, (n, title, f) in enumerate(rows):
        x0, y0 = (k % 2) * W, (k // 2) * H
        d.text((x0 + 4, y0 + 2), str(n), fill=(255, 214, 60), font=big)
        d.text((x0 + 44, y0 + 6), str(title)[:100], fill=(235, 235, 235), font=small)
        dur = min(20.0, fun._probe(f)['dur'] or 1.0)
        for j in range(4):
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{dur * (j + 0.4) / 4:.2f}', '-i', str(f), '-frames:v', '1', '-vf',
                                f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
            if len(r.stdout) == w * h * 3:
                im.paste(Image.frombytes('RGB', (w, h), r.stdout), (x0 + j * (w + 2), y0 + 28))
    im.save(out, quality=86)
    return out


def sheets(say=print, per=IN_A_PACKET):
    """What nobody looked at yet, in packets for helpers. -> [packet files]"""
    from concurrent.futures import ThreadPoolExecutor
    folder = home() / 'sheets'
    folder.mkdir(parents=True, exist_ok=True)
    todo = [(kind_of(x['file']), kid, x) for kid, x in state().items() if x.get('file') and not x.get('mood') and not x.get('look') and not x.get('taken') and (home() / x['file']).exists()]
    todo.sort(key=lambda t: t[0])
    if not todo:
        say('nothing waits')
        return []
    heard = said([home() / x['file'] for _, _, x in todo])
    packs = []
    for kind in ('clip', 'sound'):
        mine = [(kid, x, w) for (k, kid, x), w in zip(todo, heard) if k == kind]
        packs += [(kind, mine[i:i + per]) for i in range(0, len(mine), per)]
    start = 1 + max([int(m.group(1)) for f in folder.glob('packet-*.txt') if (m := re.search(r'(\d+)', f.stem))] or [0])
    fields = PROMPT[PROMPT.index('- "n"'):PROMPT.index('The titles the collection')]

    def one(job):
        k, (kind, rows) = job
        f = folder / f'packet-{start + k:02d}.txt'
        if kind == 'clip':
            sheet([(n, x.get('title') or kid, home() / x['file']) for n, (kid, x, _) in enumerate(rows, 1)], f.with_suffix('.jpg'))
        text = ASK.format(n=len(rows), what=f'{kind}s', to=f.with_suffix('.json'), pictures=f', and four pictures of it in {f.with_suffix(".jpg")}' if kind == 'clip' else '') + fields
        text += f'"feeling" is one of: {", ".join(fun.FEELINGS)}\n"moments" are from: {", ".join(m for m in MOMENTS if m != "other")}\n\n'
        text += '\n'.join(f"{n}. {x.get('title') or kid} | {fun._probe(home() / x['file'])['dur']:.1f} s | words: {w or '(none heard)'}" for n, (kid, x, w) in enumerate(rows, 1)) + '\n'
        f.write_text(text, encoding='utf-8')
        save_json(f.with_suffix('.ids'), [kid for kid, _, _ in rows])
        return f
    with ThreadPoolExecutor(3) as ex:
        out = list(ex.map(one, enumerate(packs)))
    say(f'-> {len(out)} packet(s) in {folder}: one helper each (Read, Write), then --read')
    return out


def read_answers(say=print):
    """The helpers' answers into new.json. -> how many"""
    n = 0
    for f in sorted((home() / 'sheets').glob('packet-*.json')):
        ids, got = load_json(f.with_suffix('.ids'), []) or [], load_json(f, {}) or {}
        answers = {int(i['n']): i for i in (got.get('items') if isinstance(got, dict) else got) or [] if isinstance(i, dict) and str(i.get('n')).isdigit()}
        good = {i: {'look': {**a, 'by': 'a helper'}} for j, i in enumerate(ids, 1) if (a := answers.get(j)) and a.get('feeling') in fun.FEELINGS and not state().get(i, {}).get('look')}
        if good:
            keep(**good)
            n += len(good)
    say(f'-> {n} answers read')
    return n


# ---------------------------------------------------------------- onto the shelf

def words_key(text):
    return ' '.join(re.sub(r'[^a-z0-9 ]+', ' ', str(text).lower()).split())


def same_words(a, b):
    """Two clips with nearly the same line: the same meme."""
    from difflib import SequenceMatcher
    a, b = words_key(a), words_key(b)
    return min(len(a), len(b)) >= 6 and SequenceMatcher(None, a, b).ratio() > 0.86


def quiet_near(path, t, reach=0.35):
    """The quietest moment near t: a clip is cut between two words, not in one."""
    import numpy as np

    from .polish import SR, _decode
    x = _decode(path)
    a, b = int(max(0, t - reach) * SR), int((t + reach) * SR)
    x, step = np.abs(x[a:b]), int(0.02 * SR)
    if len(x) < 3 * step:
        return t
    loud = np.array([x[i:i + 2 * step].mean() for i in range(0, len(x) - 2 * step, step)])
    return round(a / SR + (int(np.argmin(loud)) + 1) * 0.02, 2)


def is_strict(text):
    """An owner known to be strict (data/strict_owners.txt): a mark on the storyboard, never a block."""
    from .common import ROOT
    f = ROOT / 'data' / 'strict_owners.txt'
    names = [x.split('#')[0].strip().lower() for x in (f.read_text(encoding='utf-8').splitlines() if f.exists() else [])] + [str(x).lower() for x in sources().get('strict') or []]
    t = str(text).lower()
    return next((n for n in names if n and n in t), None)


def known(x):
    """0 to 100: how well known a clip is, from how often its page was opened (150,000 times = 54)."""
    import math
    v = float(x.get('views') or 0)
    return round(min(100, 25 * math.log10(1 + v / 1000))) if v else x.get('popular')


def take_music(say=print):
    """The pieces of music that were fetched (their list says mood, licence and the line their maker asks for). -> how many
    EK-045: each one is checked first (funmusic.py: it plays, is not there already by its sound, nobody sings in it), and a large file is made small."""
    from . import funfill, funmusic
    from .funscene import music_start
    ids, n, left, facts = {r['id'] for r in fun.shelf(everything=True)}, 0, {}, {}
    todo = {kid: x for kid, x in state().items() if x.get('mood') and x.get('file') and not x.get('taken') and not x.get('left') and (home() / x['file']).exists()}
    if todo and funmusic.on():
        left, facts = funmusic.check({kid: (home() / x['file'], {k: x.get(k) for k in ('bpm', 'mood_from', 'voice')}) for kid, x in todo.items()}, say)
    for kid, x in todo.items():
        f, tid = home() / x['file'], fun.slug(x.get('title') or kid)
        if kid in left:
            keep(**{kid: {'left': left[kid]}})
            say(f"   left out: {x.get('title') or kid} ({left[kid]})")
            continue
        if tid in ids:
            tid = f'music-{tid}'[:40]
        try:
            if funmusic.on() and (f.suffix.lower() != '.mp3' or f.stat().st_size > LARGE_MUSIC):
                small = f.with_name(f'{f.stem}-made.mp3')
                funfill.made('music', f, None, small)
                f.unlink()
                f = small
            m = fun.measure(f)
            start = music_start(f, x['mood'])
            again = {'fetch': {'url': x['url'], 'way': 'music' if 'wikimedia.org' in urllib.parse.urlparse(x['url']).netloc else 'file', 'piece': None}}      # (how a removed one comes back)
            to = funlib.folder_for('music', x['mood']) / f'{tid}{f.suffix.lower()}'
            f.replace(to)
            fun.save({**{k: m[k] for k in ('max_m', 'norm_db', 'sound') if k in m}, 'path': str(to), 'id': tid, 'kind': 'music', 'name': x['title'], 'feeling': x['mood'], 'what': x.get('what') or x['title'], 'in': start,
                      's': round(float(m['s']) - start, 2), 'credit': x.get('credit') or '', 'licence': x.get('licence') or '', 'source': x.get('page') or x['url'], 'tags': [],
                      'added': datetime.date.today().isoformat(), 'checked': True, **(again if funmusic.on() else {})})
            keep(**{kid: {'taken': tid}})
            ids.add(tid)
            n += 1
            if kid in facts:
                facts[tid] = facts.pop(kid)
                for d in funmusic.doubts(facts[tid], x['mood']):
                    say(f"   ? {tid} ({x['mood']}): {d}")
        except Exception as ex:
            facts.pop(kid, None)
            keep(**{kid: {'left': f'{type(ex).__name__}: {str(ex)[:80]}'}})
    if facts:
        funmusic.keep(facts)
    if n:
        say(f'-> {n} pieces of music on the shelf')
    return n


def take(say=print, least=0.5):
    """The good ones onto the shelf. -> (how many, {why not: how many})"""
    import collections
    why, n, have = collections.Counter(), 0, [r for r in fun.shelf(everything=True)]
    ids = {r['id'] for r in have}
    take_music(say)
    from . import funsame, funshelves
    careful = funshelves.cared()                             # EK-054: the same line under another name, too
    for kid, x in state().items():
        a = x.get('look')
        if not a or x.get('taken') or x.get('left'):
            continue
        f, kind = home() / x['file'], kind_of(x['file'])
        out = a.get('out') or ''
        if out and (out in OUT or out not in ('none', 'no', 'fine')):
            pass
        elif float(a.get('sure') or 0) < least:
            out = 'not sure what it is'
        elif a.get('words') and (old := next((r for r in have if (r['kind'] == 'sound') == (kind == 'sound') and same_words(r.get('words') or '', a['words'])), None)):
            out = f"same as {old['id']}"
        elif careful and kind == 'clip' and a.get('words') and (old := funsame.of(a['words'], [r for r in have if not r.get('gone')])):
            out = f"same as {old['id']}"
        else:
            out = ''
        if out:
            why[out.split(' as ')[0]] += 1
            keep(**{kid: {'left': out}})
            continue
        try:
            dur = fun._probe(f)['dur']
            s, e = float(a.get('start') or 0.0), float(a.get('end') or 0.0)
            if not 0 <= s < e <= dur + 0.6 or dur <= 4.5:
                s, e = 0.0, dur
            e = min(e, dur, s + 7.0)
            cut = (0.0 if s < 0.25 else quiet_near(f, s), None if e > dur - 0.25 else quiet_near(f, e))
            name = a.get('name') or x.get('title') or kid
            tid = fun.slug(name)
            while tid in ids:
                tid = tid[:36] + f'-{len(ids) % 97}' if f'{tid}-2' in ids else f'{tid}-2'
            to = funlib.folder_for('sound' if kind == 'sound' else 'full', a['feeling']) / f'{tid}{f.suffix.lower()}'
            m = fun.measure(f, *cut)
            if kind == 'clip' and not m.get('sound') and not m.get('key'):
                a['talks'] = False
            f.replace(to)
            row = {**m, 'path': str(to), 'id': tid, 'name': name, 'feeling': a['feeling'], 'what': a.get('what') or name, 'words': a.get('words') or '', 'moments': [q for q in dict.fromkeys(a.get('moments') or []) if q != 'other'][:4],
                   'use': a.get('use') or '', 'from': a.get('from') or '', 'talks': bool(a.get('talks')) and bool(m.get('sound')), 'tags': [t for t in TAGS if a.get(t)],
                   'source': x.get('page') or x['url'], 'added': datetime.date.today().isoformat(), 'checked': True, 'by': a.get('by'), **({'popular': known(x)} if known(x) is not None else {})}
            if s_ := is_strict(' '.join([row['from'], row['name'], row['what'], x.get('title') or ''])):
                row['strict'] = s_
            fun.save(row)
            have.append(row)
            ids.add(tid)
            keep(**{kid: {'taken': tid}})
            n += 1
        except Exception as ex:
            why['could not be read'] += 1
            keep(**{kid: {'left': f'{type(ex).__name__}: {str(ex)[:80]}'}})
    say(f'-> {n} new on the shelf' + (f"; left out: {', '.join(f'{v} {k}' for k, v in why.most_common())}" if why else ''))
    return n, dict(why)


def main():
    ap = argparse.ArgumentParser(prog='funfetch', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--get', metavar='LIST')
    ap.add_argument('--look', nargs='?', const='all', choices=('all', 'clip', 'sound'))
    ap.add_argument('--sheets', action='store_true')
    ap.add_argument('--read', action='store_true')
    ap.add_argument('--take', action='store_true')
    a = ap.parse_args()

    def say(s):
        print(s, flush=True)
    if a.get:
        get(json.loads(Path(a.get).read_text(encoding='utf-8')), say=say)
    if a.look:
        look(None if a.look == 'all' else a.look, say=say)
    if a.sheets:
        sheets(say)
    if a.read:
        read_answers(say)
    if a.take:
        take(say)


if __name__ == '__main__':
    main()
