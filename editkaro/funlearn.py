"""EK-041 How others make a gaming video fun: Google's Gemini watches public YouTube videos by link, with their sound, and lists what
the editor added (memes, sounds, music, looks), each with its time and the moment it answers.

    python -m editkaro.funlearn <link or id> [more ...] [--out <folder>]
    python -m editkaro.funlearn --table [--out <folder>]        everything found so far, by kind of moment

A builder's tool, and what `fun --fresh` uses once a month. Only a public link and a general question leave this computer, never one of
the owner's recordings. The free day of a key holds 7.5 hours of YouTube (gemini.py counts them). Google is often busy with its newest
models: several are asked in turn (MODELS). What it lists is a hint: 35 of 39 pictures were right in three videos (27 Dec 2026), and a name
it gives a clip or a tune can be wrong, so nothing goes onto the shelf by its word alone.
"""
import argparse
import collections
import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import gemini, youtube
from .common import OUTPUT, load_json, save_json

MODELS = ('gemini-3-flash-preview', 'gemini-4-helium', None)     # None = the model in use (gemini.model()). 27 Dec 2026: the newest were busy all day, the first
WATCH_S = 240.0               # ... and this long for one answer
_LOCK = threading.Lock()
AT_ONCE = 5                   # answered in 40 to 90 seconds and saw the same meme clips as a list checked by hand; the "lite" ones guess
KINDS = ('meme_full', 'meme_over', 'sticker', 'meme_sound', 'sound_effect', 'music', 'look', 'joke_text', 'viewer_comment', 'freeze', 'silence', 'card')
MOMENTS = ('fail', 'death', 'betrayal', 'shock', 'fear', 'win', 'money', 'being_poor', 'fake_sad', 'real_sad', 'angry', 'roast', 'chat_attacks', 'awkward_silence',
           'confused', 'wrong_theory', 'suspicious', 'plan_begins', 'plan_goes_wrong', 'chase', 'waiting', 'time_skip', 'flirt', 'cringe', 'boast', 'praise',
           'cute', 'sneaking', 'montage', 'cold_moment', 'opening', 'ending', 'double_meaning', 'caught', 'turned_down', 'other')      # (the last three: EK-053)

PROMPT = """You are an experienced editor of funny Indian (Hindi / Hinglish) gaming videos who knows Indian and worldwide memes, meme sounds and film
dialogues by name. Watch this whole video WITH ITS SOUND and write down what the EDITOR added after recording: never the game's own sounds,
music, texts or cutscenes, and never what the player says.

One item for every
- meme clip that fills the picture (meme_full) or lies over the game (meme_over), sticker, GIF or emoji (sticker),
- meme sound (meme_sound) or other added sound (sound_effect; not every whoosh: sum up plain whooshes and pops in one item),
- piece of added music (music): from when to when, its mood and kind, louder or quieter than the voice,
- look: black and white, rain or snow over the picture, a colour tint, a bent face, old film, slow motion, shaking,
- written joke (joke_text), a viewer's comment shown on screen (viewer_comment), a frozen picture (freeze), a moment where all sound is taken
  away (silence), a title, "later in video" or ending card (card).
For each:
- "t": when (m:ss); "seconds": how long;
- "what": what is seen and heard, in a few words; "words": the exact words spoken or sung in the meme, in Hinglish letters (empty when none);
- "name": the film, show, creator, song or the name editors use for it, ONLY when you really know it, else empty;
- "label": the text the editor wrote on the meme to say who it stands for ("Chat", "Me", a name), empty when none;
- "moment": which kind of moment it answers; "before": what happened or was said just before, in one short sentence;
- "sound_with_it": the sound that plays with a picture, look or freeze, empty when none;
- "sure": 0 to 1. Below 0.5 when it could belong to the game.
Memes, meme sounds, music and looks matter most: leave none out. At most 90 items. Never invent a name.
Then: "how_it_is_funny": 4 to 6 sentences to another editor: how this editor makes the video fun, what he does again and again, what he never does;
"opening" and "ending": how the first 40 and the last 30 seconds are built; "running_jokes"."""


def schema():
    text = {'type': 'string'}
    item = {'type': 'object', 'required': ['t', 'kind', 'what', 'moment', 'sure'], 'properties': {
        't': text, 'seconds': {'type': 'number'}, 'kind': {'type': 'string', 'enum': list(KINDS)}, 'what': text, 'words': text, 'name': text, 'label': text,
        'moment': {'type': 'string', 'enum': list(MOMENTS)}, 'before': text, 'sound_with_it': text, 'sure': {'type': 'number'}}}
    return {'type': 'object', 'required': ['items', 'how_it_is_funny'], 'properties': {
        'items': {'type': 'array', 'items': item}, 'how_it_is_funny': text, 'opening': text, 'ending': text, 'running_jokes': {'type': 'array', 'items': text}}}


def folder():
    return OUTPUT / 'library-fun' / 'watch'


def seconds(t):
    s = 0.0
    for part in str(t).split(':'):
        s = s * 60 + float(re.sub(r'[^0-9.]', '', part) or 0)
    return s


def tidy(got, dur):
    """The items that can be true: known kinds, a time inside the video, sure enough, in order."""
    out = []
    for i in got.get('items') or []:
        if not isinstance(i, dict) or i.get('kind') not in KINDS or not str(i.get('t') or '').strip():
            continue
        at = seconds(i['t'])
        if dur and at > dur + 2 or float(i.get('sure') or 0) < 0.5:
            continue
        i['at'] = round(at, 1)
        i['moment'] = i.get('moment') if i.get('moment') in MOMENTS else 'other'
        out.append(i)
    return sorted(out, key=lambda i: i['at'])


def length_of(vid):
    r = youtube.run('--print', '%(duration)s|%(channel)s|%(title)s', '--skip-download', f'https://www.youtube.com/watch?v={vid}', timeout=60)
    line = next((x for x in (r.stdout or '').splitlines() if '|' in x), '')
    d, ch, title = (line.split('|', 2) + ['', '', ''])[:3]
    return float(d) if re.fullmatch(r'[\d.]+', d) else 0.0, ch, title


def _spent_file():
    from . import fun
    return fun.home() / 'gemini-spent.json'


def ways(keys, turns, first=0):
    """[(key, model)] to ask in turn, at most `turns`: every key with every model, without those whose free questions of the day are used up
    (20 a day for a key and a model on 27 Dec 2026). [] = Gemini has no time left today."""
    n, spent, now = len(keys), load_json(_spent_file(), {}) or {}, time.time()
    out = []
    for i in range(n * len(MODELS)):
        j, m = (first + i + i // (n * len(MODELS) // math.gcd(n, len(MODELS)))) % n, MODELS[i % len(MODELS)] or gemini.model()
        if spent.get(f'{j + 1} {m}', 0) < now and (keys[j], m) not in out:
            out.append((keys[j], m))
    return out[:turns]


def refused(keys, k, m, error):
    """A key's free questions of the day are used up for this model: not asked again before Google gives new ones."""
    if getattr(error, 'kind', None) != 'day':
        return False
    left = re.search(r'retry in (?:(\d+)h)?(?:(\d+)m)?', str(error))
    s = (int(left[1] or 0) * 3600 + int(left[2] or 0) * 60 if left else 0) or 12 * 3600
    with _LOCK:
        doc = {a: b for a, b in (load_json(_spent_file(), {}) or {}).items() if b > time.time()}
        doc[f'{keys.index(k) + 1} {m}'] = round(time.time() + s)
        _spent_file().parent.mkdir(parents=True, exist_ok=True)
        save_json(_spent_file(), doc)
    return True


def watch(vid, out, turns=6, say=print):
    """One video -> its list, written to <out>/<id>.json; watched once, ever."""
    from . import assets
    f = Path(out) / f'{vid}.json'
    if f.exists():
        return load_json(f, {})
    dur, channel, title = length_of(vid)
    if not dur:
        say(f'{vid}: YouTube gave no length, left out')
        return None
    keys, last, start = assets.keys_now('gemini'), 'no Gemini key', time.monotonic()
    first = sum(map(ord, vid))                               # each video starts with another key
    if keys and not ways(keys, 1):
        last = 'Gemini has no free questions left today'
    for k, m in ways(keys, turns, first) if keys else ():
        if dur > gemini.youtube_left(k):
            last = "today's free hours of this key are used up"
            continue
        gemini._LIMIT.end = time.monotonic() + WATCH_S       # (a busy model can hang for ten minutes)
        try:
            got = gemini.ask({'uri': f'https://www.youtube.com/watch?v={vid}'}, PROMPT, schema(), k=k, m=m)
            gemini._count_youtube(dur, k)
        except Exception as e:                               # busy, a limit, a broken answer: the next key and model
            last = str(e)[:120]
            if not refused(keys, k, m, e):
                time.sleep(8)
            continue
        finally:
            gemini._LIMIT.end = None
        doc = {'video': vid, 'channel': channel, 'title': title, 'seconds': dur, 'model': m, **got, 'items': tidy(got, dur)}
        Path(out).mkdir(parents=True, exist_ok=True)
        save_json(f, doc)
        say(f"{vid}: {len(doc['items'])} things in {dur / 60:.0f} minutes of video ({time.monotonic() - start:.0f} s)")
        return doc
    say(f'{vid}: no answer ({last})')
    return None


def table(out):
    """{moment: Counter of what was put there} and the wanted list: every meme, sound and tune with how often it was seen."""
    by, wanted = collections.defaultdict(list), {}
    for f in sorted(Path(out).glob('*.json')):
        doc = load_json(f, {}) or {}
        for i in doc.get('items') or []:
            by[i['moment']].append({**i, 'video': doc.get('video')})
            key = re.sub(r'[^a-z0-9]+', ' ', (i.get('words') or i.get('name') or '').lower()).strip()
            if key and i['kind'] in ('meme_full', 'meme_over', 'meme_sound', 'music', 'sticker'):
                w = wanted.setdefault(key, {'words': i.get('words') or '', 'name': i.get('name') or '', 'kind': i['kind'], 'what': i['what'], 'moments': [], 'videos': []})
                w['moments'].append(i['moment'])
                w['videos'].append(doc.get('video'))
    return by, sorted(wanted.values(), key=lambda w: (-len(set(w['videos'])), -len(w['videos'])))


def main():
    ap = argparse.ArgumentParser(prog='funlearn', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('videos', nargs='*')
    ap.add_argument('--out')
    ap.add_argument('--table', action='store_true')
    a = ap.parse_args()
    out = Path(a.out) if a.out else folder()
    if a.videos:
        ids = [youtube.key_of([v])[0] or v for v in a.videos]
        with ThreadPoolExecutor(AT_ONCE) as ex:
            list(ex.map(lambda v: watch(v, out, say=lambda s: print(s, flush=True)), ids))
    if a.table:
        by, wanted = table(out)
        for m, items in sorted(by.items(), key=lambda x: -len(x[1])):
            print(f'\n== {m} ({len(items)} things, {len({i["video"] for i in items})} videos)')
            for i in items:
                bits = [i['kind'], i['what'], f'"{i["words"]}"' if i.get('words') else '', i.get('name') or '', f'label: {i["label"]}' if i.get('label') else '',
                        f'sound: {i["sound_with_it"]}' if i.get('sound_with_it') else '', f'<- {i.get("before") or ""}']
                print('  ' + ' | '.join(b for b in bits if b))
        save_json(out.parent / 'seen.json', wanted)
        print(f'\n{len(wanted)} named things -> {out.parent / "seen.json"}')


if __name__ == '__main__':
    main()
