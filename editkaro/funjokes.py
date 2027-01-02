"""EK-045 phase 2: better written jokes. Three ideas for a moment, a judge who never met their writer, and what the owner praised or refused.

    python run.py fun <project> --judge         every joke with "versions" that nobody judged yet: writes the judge's input; the same command again takes the answer
    python run.py fun <project> --judge --again [U7 U12]     judged once more by a fresh judge, all of them or these (EK-052)
    python run.py fun --loved                   the written jokes he praised or refused, with his own words
    python run.py fun --loved --add "<the joke>" --why "<his words>" [--moment "<what happened>"] [--refused]
    python run.py fun --loved --set J4 liked    what code could not tell (or: refused);  --loved --out J4 = not kept, and never added again

In polish.json a written joke ("joke", "freeze", "black", "endcard", "title") may hold, instead of its own text, "happens": what a viewer sees there, and
"versions": [{"idea": "what the monkey thinks", "text": "...", "design": "phone", "data": {...}}, ...]: three different ideas, not three wordings of one. Each
version may have its own kind, text, design, data, item, "s", "where", "why", "now". Everything else (id, anchor, after) belongs to the moment.

Before anything is drawn ONE fresh helper (editkaro-joke-judge) reads all of them in one go: two pictures, the last words heard, the ideas in mixed order. It
isn't told which one was written first, what the writer thought, or what he likes, and since EK-052 not what happens there either: a joke that needs the
writer's explanation is no joke for a viewer. It picks one, or "none", or "I don't get it": then the moment stays without a joke, or gets one more try with
new ideas; a second "none" is the end of it. The answers are kept in polish/jokes/judged.json, by what the jokes say, so
a rebuild, another order or a new id never asks again, and neither does a joke that only moved a little on the same picture (EK-055: `moved`).

Models judge humour only modestly well (docs/research.md): this throws out weak jokes, it proves nothing. The owner's pick and real viewers do.

The praise: loved.json beside the memes on this computer, never part of EditKaro. The writer reads it (lines()), the judge never does. What he writes on the watch page about a
joke is added by code when Claude reads it (from_page); what code can't tell for sure waits for one look (told_of).
EK-053: the judge also says whether its own pick really makes it laugh ("laugh"): a best one that leaves it cold is "none" (settings "fun_score": false = the pick alone
counts, as before). A clip he refused is kept too, with its moment (`fun <project> --said U4 refused --why "..."`, funscore.py).
Off: settings "joke_versions": 1 = one idea for a joke, written and built as before, letter by letter; "joke_stranger": false = the judge is told what happens,
as before EK-052.
"""
import datetime
import hashlib
import json
import random
import re
import subprocess
import textwrap
from difflib import SequenceMatcher
from pathlib import Path

from . import funlib, modes
from .common import OUTPUT, ROOT, die, load_json, project_dir, rate, save_json, settings
from .funmend import rec_of

KINDS = ('joke', 'freeze', 'black', 'endcard', 'title')
MOST = 4                        # ideas for one moment
SAME = 0.8                      # two texts this much alike are one joke in other words
NEAR_S = 1.0                    # the same moment, though its "after" moved a little
MOVED_S = 5.0                   # EK-055: the same ideas less than this much earlier or later in the recording, and no cut between: the judge saw this picture already
TRIES = 2                       # rounds of ideas for one moment
BEFORE_S, AFTER_S, BEFORE_W, AFTER_W = 16.0, 8.0, 45, 22        # the words around a joke: seconds, and words at most
LEAD_S = 1.2                    # the first picture is this much before the joke
TILE, HEAD, ROWS = (504, 284), 26, 5      # two pictures a moment, five moments a page: as large as a helper gets a page to see (1568 pixels)
LETTERS = 'ABCD'
JUDGED = ('kind', 'text', 'kicker', 'design', 'look')      # what the judge judges (and "data"): a new place or sound asks nobody again
LOST = "I don't get it"         # the judge's third answer (EK-052): counts as "none", but the writer hears why
LOST_SAID = ('i don t get it', 'i dont get it', 'i do not get it', 'don t get it')
LAUGH = ('laughed', 'smiled', 'nothing')      # EK-053: and does the best one make the judge laugh?
HABIT = 0.8                     # one letter this often: more a habit than a choice
SHOWS = 12                      # praised and refused jokes in the writer's input


def wanted(pdir=None):
    """How many ideas a written joke gets in this video (settings "joke_versions", or its mode, EK-048); 1 = as before. Without a video: his own setting."""
    n = modes.value(pdir, 'joke_versions', settings())
    if n in (None, False) or not str(n).strip().isdigit():
        return 1
    return max(1, min(MOST, int(n)))


def stranger():
    """Does the judge know only what a viewer knows (EK-052, settings "joke_stranger")? false = he is told what happens, as before."""
    return settings().get('joke_stranger', True) is not False


def asks_laugh():
    """EK-053: must the judge's own pick make it smile at least (settings "fun_score")?"""
    return settings().get('fun_score', True) is not False


def norm(text):
    return ' '.join(re.findall(r'\w+', str(text or '').lower()))


def alike(a, b):
    a, b = norm(a), norm(b)
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


# ---------------------------------------------------------------- the ideas in the plan

def has(x):
    return isinstance(x, dict) and x.get('versions') is not None


def as_one(x, k):
    """The entry with its idea no. k in place."""
    return {**{a: b for a, b in x.items() if a not in ('versions', 'happens')}, **{a: b for a, b in x['versions'][k].items() if a != 'idea'}}


def wrong(x):
    """What is not right about an entry's "versions", in words ([] = nothing)."""
    vs = x['versions']
    if not isinstance(vs, list) or not all(isinstance(v, dict) for v in vs) or not 2 <= len(vs) <= MOST:
        return [f'"versions" is a list of 2 to {MOST} ideas: [{{"idea": "...", "text": "..."}}, ...]']
    out = [f'"{k}" belongs into each of its "versions"' for k in ('text', 'design', 'data', 'kicker') if x.get(k)]
    if len(norm(x.get('happens'))) < 8:
        out.append('"happens" is missing: what a viewer sees at that moment, one plain sentence, no joke ' + ('(for you and for later: the judge never reads it)' if stranger() else '(the judge reads it)'))
    for k, v in enumerate(vs, 1):
        kind = v.get('kind', x.get('kind'))
        if kind not in KINDS:
            out.append(f"idea {k}: only a written joke has ideas ({', '.join(KINDS)}), not \"{kind}\"")
        if not str(v.get('text') or '').strip():
            out.append(f'idea {k}: "text" is missing')
        if not norm(v.get('idea')):
            out.append(f'idea {k}: "idea" is missing: a few words that say what the joke is about')
        for w in ('id', 'anchor', 'versions', 'happens'):
            if w in v:
                out.append(f'idea {k}: "{w}" belongs to the moment, not to an idea')
    if not out:
        for i, a in enumerate(vs):
            for j, b in enumerate(vs[i + 1:], i + 2):
                if alike(a['text'], b['text']) > SAME or alike(a['idea'], b['idea']) > SAME:
                    out.append(f'ideas {i + 1} and {j} are the same joke in other words: another IDEA (somebody else in the picture, the thing it talks about, what it cost ...)')
    return out


def sign(x):
    """One idea as the judge saw it."""
    data = {k: v for k, v in (x.get('data') or {}).items() if k != 'picture'} if isinstance(x.get('data'), dict) else {}
    return json.dumps([norm(x.get(k)) for k in JUDGED] + [data], ensure_ascii=False, sort_keys=True)


def place(x):
    """Where it stands: his word, the event, or the line."""
    an = x.get('anchor') or {}
    return norm(an.get('say')) or str(an.get('event') or an.get('line') or 'end')


def folder(pdir):
    return Path(pdir) / 'polish' / 'jokes'


def memory(pdir):
    return (load_json(folder(pdir) / 'judged.json', {}) or {}).get('rows') or []


def same_place(row, x):
    a, b = row.get('after') or 0.0, x.get('after') or 0.0
    return row['place'] == place(x) and str(row.get('line') or '') == str((x.get('anchor') or {}).get('line') or '') and isinstance(b, (int, float)) and abs(a - b) < NEAR_S


def moved(pdir):
    """EK-055: near(row, entry): does the entry stand on the picture the judge saw for this answer, only a little earlier or later (MOVED_S), with no cut between? Both are
    counted in the recording, so a shorter cut somewhere before them changes nothing. Answers from before 2 Jan 2027 have no such second: False, as before."""
    got = {}

    def at(x):
        """(the piece that runs on without a cut, the recording's second) where the entry stands now."""
        if not got:
            timeline, words = load_json(Path(pdir) / 'timeline.json') or {}, load_json(Path(pdir) / 'transcript' / 'words.json') or []
            got.update(timeline=timeline, runs=runs(timeline), anchor=anchors(pdir, timeline, words) if timeline else None)
        an = x.get('anchor') or {}
        if not got['timeline'] or not isinstance(x.get('after') or 0.0, (int, float)):
            return None
        if an.get('event'):
            from .fun import events
            t = events(pdir, got['timeline']).get(an['event'])
        else:
            a = got['anchor'](an)
            t = a['t' if x['versions'][0].get('kind', x.get('kind')) == 'title' else 't_word_end'] if isinstance(a, dict) else None
        rec = None if t is None else rec_of(got['timeline'], max(0.0, t + float(x.get('after') or 0.0)))
        return None if rec is None else (next((k for k, (a, b) in enumerate(got['runs']) if a - 1e-6 <= rec < b), None), rec)

    def near(row, x):
        if row.get('rec') is None or (now := at(x)) is None or now[0] is None or abs(now[1] - row['rec']) >= MOVED_S:
            return False
        a, b = got['runs'][now[0]]
        return a - 1e-6 <= row['rec'] < b
    return near


def runs(timeline):
    """[(from, to)]: the stretches of the recording that the cut plays without a cut in them, in the order they play."""
    out, last = [], None
    for it in sorted((x for x in (timeline.get('tracks') or {}).get('V1') or [] if x.get('rec_range')), key=lambda x: x['rec_f']):
        a, b = it['rec_range']
        if last and last.get('media') == it.get('media') and abs(float(it.get('src_in') or 0.0) - float(last.get('src_out') or 0.0)) <= 0.02:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
        last = it
    return out


def judged(rows, x, near=None):
    """What was decided for this entry: the number of its idea, None for "none", or False when nobody judged it. near: `moved` of its video."""
    signs = [sign(as_one(x, k)) for k in range(len(x['versions']))]
    same = [r for r in reversed(rows) if sorted(r['signs']) == sorted(signs)]
    for r in [r for r in same if r['place'] == place(x)] + [r for r in same if near and near(r, x)]:
        return None if r['pick'] is None else signs.index(r['pick'])
    for r in reversed(rows):                                 # (a letter or a wrong name put right: still the same jokes)
        if not same_place(r, x) or len(r['signs']) != len(signs):
            continue
        texts = [[json.loads(s)[1] for s in some] for some in (r['signs'], signs)]
        pair = [max(range(len(signs)), key=lambda j, t=t: alike(t, texts[1][j])) for t in texts[0]]
        if len(set(pair)) == len(pair) and all(alike(t, texts[1][j]) > 0.85 for t, j in zip(texts[0], pair)):
            return None if r['pick'] is None else pair[r['signs'].index(r['pick'])]
    if sum(r['pick'] is None and same_place(r, x) for r in rows) >= TRIES:
        return None
    return False


def settle(pdir, items, k=None):
    """The entries as they are built: of each with "versions" the idea the judge chose; one that got "none" isn't there. k: where nobody judged yet, idea no. k (to
    look at every idea before the judge does). -> (entries, problems, notes); the very same list when nothing in it has versions."""
    if not isinstance(items, list) or not any(has(x) for x in items):
        return items, [], []
    rows, name, first = memory(pdir), Path(pdir).name, wanted(pdir) == 1      # (switched off again: the first idea)
    near = moved(pdir)
    out, problems, notes, left, waits = [], [], [], [], []
    for n, x in enumerate(items, 1):
        if not has(x):
            out.append(x)
            continue
        i = str(x.get('id') or f'U{n}')
        if bad := wrong(x):
            problems += [f'{i}: {b}' for b in bad]
            continue
        got = judged(rows, x, near)
        if got is None:
            left.append(i)
        elif got is not False:
            out.append(as_one(x, got))
        elif k is not None or first:
            out.append(as_one(x, min(k or 0, len(x['versions']) - 1)))
        else:
            waits.append(i)
    if waits:
        problems.append(f"{', '.join(waits)}: nobody chose among the ideas yet: python run.py fun {name} --judge")
    if left:
        notes.append(f"without a joke, the judge found none of the ideas funny: {', '.join(left)}")
    return out, problems, notes


def open_ones(pdir, items):
    """The entries nobody judged yet."""
    if not isinstance(items, list) or wanted(pdir) == 1:
        return []
    rows, near = memory(pdir), moved(pdir)
    return [x for x in items if has(x) and not wrong(x) and judged(rows, x, near) is False]


def check_all(pdir, plan, look):
    """`polish --check` while ideas wait for the judge: every one of them must be one that can be built. look(plan) -> (problems, notes)."""
    from . import funquiet
    items, problems, notes = plan['fun'], [], []
    for k in range(max(len(x['versions']) for x in open_ones(pdir, items))):
        got, said = look({**plan, 'fun': settle(pdir, items, k)[0], '_asked': items})
        problems += [p for p in got if p not in problems]
        notes = notes or said                                # (of the later ideas only what is another one's own: a picture that stands without a sound)
        notes += [f'{n} [its idea {k + 1}]' for n in said if k and funquiet.is_note(n) and n not in notes]
    return problems + settle(pdir, items)[1], notes


def single(items, jobs, pdir=None):
    """The written jokes of an entertainment video that have one idea only."""
    if wanted(pdir) == 1:
        return []
    alone = {str(x.get('id')) for x in items if isinstance(x, dict) and not has(x)}
    return [j['id'] for j in jobs if j['id'] in alone and j['kind'] in KINDS and j['kind'] != 'title' and j.get('text') and not j.get('running')]


# ---------------------------------------------------------------- the judge's input

HOW = {'joke': 'words over the running game', 'freeze': 'the picture stops', 'black': 'the picture goes black', 'endcard': 'the last picture of the video', 'title': 'large words over the picture'}
# how a design looks, for somebody who never saw one (no examples: they would be hints)
LOOKS = {'line': 'a small line and a big one', 'block': 'on two slabs of colour', 'dry': 'in quiet film letters', 'slam': 'giant letters', 'title': 'on a sheet of colour that crosses the picture',
         'place': '', 'report': 'a lab report that gets a stamp', 'bill': 'a printed bill', 'note': 'a yellow sticky note', 'wanted': 'a wanted poster with a face from the game',
         'sign': 'a painted shop sign', 'board': 'chalk on a school board', 'stamp': 'a rubber stamp', 'tribute': 'a framed picture with a garland and two lamps, somebody from the game in it',
         'award': 'a golden frame with a picture from the game', 'rating': "a driver's card with stars", 'news': 'a breaking news line', 'phone': 'a message on a phone', 'call': 'a phone call',
         'search': 'a search box he types into', 'trophy': 'a trophy that pops up', 'mission': 'the big letters at the end of a mission', 'choice': 'a choice as in a game, one is taken',
         'meter': 'a bar that fills', 'clock': 'red digits that run down', 'score': 'a scoreboard', 'error': "a computer's error window", 'navi': "the map's green sign", 'thought': 'a speech bubble for somebody in the picture'}
QUIET = ('picture', 'colour', 'colour2', 'tail', 'dim', 'way', 'fast', 'from', 'of', 'stuck', 'many', 'in', 'missed', 'curve', 'emoji')      # (data that says nothing to read)


def flat(v):
    """The words of a design's data in one line."""
    if isinstance(v, dict):
        return ', '.join(t for a, b in v.items() if a not in QUIET and (t := flat(b)))
    if v is None or isinstance(v, bool):
        return ''
    if isinstance(v, (list, tuple)):
        return '; '.join(' '.join(map(str, x)) if isinstance(x, (list, tuple)) else flat(x) for x in v)
    return str(v)


def heard(j):
    """The sound that comes with an idea, by its name ("vine boom sound effect"); 'none' when it is silent on purpose."""
    return str(j['item']).replace('-', ' ').replace('snd ', '', 1) if j.get('item') else 'none' if j.get('sound') is False else ''


def moves(d, data):
    """What a bar or a clock does, when that is the joke: it empties, it loses two hours in a moment. "" = as usual"""
    try:
        if d == 'meter' and float(data.get('from') or 0) > float(data['value']):
            unit = '%' if data.get('unit') is None else data['unit']
            return f"a bar that drains from {data['from']}{unit} to {data['value']}{unit}"
        if d == 'clock' and data.get('fast'):
            at = [max(0, int(float(data.get('seconds') or 300) - x)) for x in (0, float(data['fast']))]
            return 'red digits that race down from ' + ' to '.join(f'{x // 60}:{x % 60:02d}' for x in at)
    except (KeyError, TypeError, ValueError):
        pass
    return ''


def shown(j, now=None, sound=''):
    """One idea as a viewer would see it, in one line."""
    how = HOW[j['kind']] + (', grey' if j['kind'] == 'freeze' and j.get('grey', True) and not j.get('look') else '') + (', it rains on it' if j.get('look') == 'sad' else '')
    d = j.get('design')
    data = j.get('data') if isinstance(j.get('data'), dict) else {}
    how += f', {moves(d, data) or LOOKS[d]}' if LOOKS.get(d) else ''
    if d == 'choice' and isinstance(data.get('options'), list):
        opts, pick = data['options'], int(data.get('pick') or 0)
        more = ' / '.join(map(str, opts)) + (f' -> he takes: {opts[pick]}' if 0 <= pick < len(opts) else '')
    elif isinstance(data.get('messages'), list):
        rows = [(str(m.get('name') or ''), str(m.get('text') or '')) for m in data['messages'] if isinstance(m, dict)]
        if len(rows) == 1 and norm(rows[0][1]) == norm(j['text']):      # (one message, and it is the joke: who wrote it)
            more = f'from {rows[0][0]}' if rows[0][0] else ''
        else:                                               # (all of them whole: one that only stood in the joke's own words came out as a name without a message)
            more = ' / '.join(': '.join(x for x in r if x) for r in rows)
    else:
        said = f" {norm(j['text'])} "                       # (whole words: "0" is not said by "10")
        more = ' · '.join(f'{k}: {t}' for k, v in data.items() if k not in QUIET and k not in ('pick', 'hot') and (t := flat(v)) and (k == 'name' or f' {norm(t)} ' not in said))
    labels = [str(x.get('text') if isinstance(x, dict) else x) for x in (j['label'] if isinstance(j.get('label'), list) else [j['label']])] if j.get('label') else []
    return (f'[{how}] ' + (f'{j["kicker"]}: ' if j.get('kicker') else '') + f'"{" ".join(str(j["text"]).replace("|", " ").split())}"' + (f' ({more})' if more else '')
            + (f' (name tag: {", ".join(labels)})' if labels else '') + (f' (sound: {sound})' if sound else '')
            + (f' (people say this a lot right now, like this: {textwrap.shorten(str(now), 320, placeholder=" ...")})' if now else ''))


def around(words, timeline, t):
    """(what was said just before, and just after, the clean second t)"""
    from .polish import word_span
    said = [(a, b, w['w']) for w in words for a, b in [word_span(timeline, w)] if a is not None and t - BEFORE_S < b and a < t + AFTER_S]
    return ' '.join(w for a, b, w in said if a < t - 0.05)[-600:].split()[-BEFORE_W:], [w for a, b, w in said if a >= t - 0.05][:AFTER_W]


def still(pdir, timeline, t):
    """The picture at the clean second t; from clean.mp4 when the recording isn't there any more."""
    import numpy as np

    from . import fun
    try:
        img = fun.picture_at(timeline, t)
    except Exception:
        img = None
    f = Path(pdir) / 'clean.mp4'
    if img is None and f.exists():
        W, H = timeline['width'], timeline['height']
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t):.3f}', '-i', str(f), '-frames:v', '1', '-vf', f'scale={W}:{H}', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True)
        if len(r.stdout) == W * H * 3:
            img = np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3)
    return img


def sheets(pdir, timeline, moments):
    """judge-1.jpg ...: a row for each moment: a second before the joke, and as it comes. -> the pages' names"""
    from concurrent.futures import ThreadPoolExecutor

    import cv2
    import numpy as np
    d, (w, h) = folder(pdir), TILE
    for old in d.glob('judge-*.jpg'):
        old.unlink()
    end = float(timeline['duration']) - 0.05

    def tile(t):
        out, img = np.zeros((h, w, 3), np.uint8), still(pdir, timeline, min(max(0.0, t), end))
        if img is not None:
            k = min(w / img.shape[1], h / img.shape[0])
            small = cv2.resize(img, (max(1, int(img.shape[1] * k)), max(1, int(img.shape[0] * k))), interpolation=cv2.INTER_AREA)
            y, x = (h - small.shape[0]) // 2, (w - small.shape[1]) // 2
            out[y:y + small.shape[0], x:x + small.shape[1]] = small
        return out
    with ThreadPoolExecutor(4) as ex:
        pics = list(ex.map(tile, [t for m in moments for t in (m['t'] - LEAD_S, m['t'] - 0.03)]))
    rows = []
    for k, m in enumerate(moments):
        head = np.full((HEAD, 2 * w, 3), 30, np.uint8)
        cv2.putText(head, f"{m['name']}   {stamp(m['t'])}   a second before  |  as the joke comes", (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
        rows.append(np.concatenate([head, np.concatenate(pics[2 * k:2 * k + 2], 1)], 0))
    names = []
    for n in range(0, len(rows), ROWS):
        names.append(f'judge-{n // ROWS + 1}.jpg')
        cv2.imencode('.jpg', cv2.cvtColor(np.concatenate(rows[n:n + ROWS], 0), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tofile(d / names[-1])
    return names


def stamp(t):
    return f'{int(t) // 60}:{int(t) % 60:02d}'


def told(pdir, name):
    """A file as a helper is told it: a trial with its own output folder never writes into the real one."""
    return (f'output/{Path(pdir).name}/polish/jokes/{name}' if OUTPUT == ROOT / 'output' else (folder(pdir) / name).resolve().as_posix())


def orders(counts, seed):
    """An order of the ideas for each moment (counts: how many ideas each has): mixed, and among every three moments each of the writer's ideas stands once in
    each place (a model likes the first one it reads: docs/research.md)."""
    pick, pools, out = random.Random(seed), {}, []
    for n in counts:
        if not pools.get(n):
            one = pick.sample(range(n), n)
            pools[n] = pick.sample([one[k:] + one[:k] for k in range(n)], n)
        out.append(pools[n].pop())
    return out


def scene_of(project, words, i):
    """What the stream's reader wrote about the scene this word is in ('' = not known)."""
    s = words[i]['s'] if 0 <= i < len(words) else None
    rows = ((project.get('stream') or {}).get('scenes') or []) if s is not None else []
    return next((str(r.get('what') or '') for r in rows if r.get('range') and r['range'][0] - 0.05 <= s < r['range'][1]), '')


def forget(pdir, ids=()):
    """--again: the answers for these entries (none named: for all) are laid aside, so the next judge is asked anew. -> how many; the old file stays beside it."""
    d, items = folder(pdir), [x for x in (load_json(Path(pdir) / 'polish.json') or {}).get('fun') or [] if has(x) and not wrong(x)]
    if lost := [i for i in ids if i not in {str(x.get('id')) for x in items}]:
        die(f"no {', '.join(lost)} with several ideas in this video's fun")
    mine = [x for x in items if not ids or str(x.get('id')) in ids]
    rows = memory(pdir)
    keep_ = [r for r in rows if not any(same_place(r, x) or sorted(r['signs']) == sorted(sign(as_one(x, k)) for k in range(len(x['versions']))) for x in mine)] if ids else []
    if len(keep_) < len(rows):
        n = 1 + len(list(d.glob('judged-before-*.json')))
        (d / 'judged.json').replace(d / f'judged-before-{n}.json')
        save_json(d / 'judged.json', {'rows': keep_})
    for f in ('judge.json', 'asked.json'):
        (d / f).unlink(missing_ok=True)
    return len(rows) - len(keep_)


def ask(pdir):
    """Writes judge-input.txt and its pictures. -> what to say, or None when there is nothing to judge"""
    from . import fun, funnow
    from .polish import word_span
    pdir = Path(pdir)
    plan, timeline = load_json(pdir / 'polish.json') or {}, load_json(pdir / 'timeline.json') or die(f'no edit yet: python run.py cut {pdir.name}')
    items, words = plan.get('fun') or [], load_json(pdir / 'transcript' / 'words.json') or []
    if bad := [f"{x.get('id')}: {b}" for x in items if has(x) for b in wrong(x)]:
        die('polish.json: first mend\n   ' + '\n   '.join(bad))
    waits = open_ones(pdir, items)
    if not waits:
        return None
    anchor = anchors(pdir, timeline, words)
    at, problems = {}, []

    def mend():
        if problems:
            die('polish.json: every idea must be one that can be built, first mend\n   ' + '\n   '.join(problems))
    with funlib.once():
        for k in range(max(len(x['versions']) for x in waits)):      # (what costs nothing first: a word that isn't there, a sound that isn't on the shelf)
            jobs, bad, _ = fun.resolve(pdir, {**plan, 'fun': settle(pdir, items, k)[0]}, timeline, anchor, words)
            problems += [p for p in bad if p not in problems and '--judge' not in p]
            for j in jobs:
                at.setdefault(j['id'], j['t'])
        mend()
        problems = [p for p in fun.check(pdir, plan, timeline, anchor, words)[0] if '--judge' not in p]
        mend()
    moments = sorted(({'x': x, 't': at[str(x.get('id'))]} for x in waits if str(x.get('id')) in at), key=lambda m: m['t'])
    if not moments:
        return None
    for n, m in enumerate(moments, 1):
        m['name'] = f'M{n}'
    d, asked, L, scene = folder(pdir), {}, [], None
    d.mkdir(parents=True, exist_ok=True)
    (d / 'judge.json').unlink(missing_ok=True)
    pages = sheets(pdir, timeline, moments)
    project, spans, blind = load_json(pdir / 'project.json', {}) or {}, [word_span(timeline, w)[0] for w in words], stranger()
    from . import gameheard
    quiet = gameheard.for_entries(pdir, timeline, [(m['x'], m['t']) for m in moments], items)      # EK-053: a line of the game he can't hear is none he heard
    game = gameheard.spoken(pdir, timeline)                  # (what a character of the game says there: a viewer hears it and reads it)
    for m, order in zip(moments, orders([len(m['x']['versions']) for m in moments], hashlib.md5(''.join(sign(as_one(m['x'], 0)) for m in moments).encode()).hexdigest())):
        x, (before, after) = m['x'], around(words, timeline, m['t'])
        i = max((k for k, a in enumerate(spans) if a is not None and a <= m['t']), default=-1)
        if blind:                                            # (EK-052: what a viewer has, and no more: neither "happens" nor the reader's words about the scene)
            L += ['', f"{m['name']}  {stamp(m['t'])}", f"    the last words heard: \"{' '.join(before)}\"" if before else '    the last words heard: none for a while']
        else:
            if (what := scene_of(project, words, i)) and what != scene:
                L += ['', f'THE SCENE: {what}']
                scene = what
            L += ['', f"{m['name']}  {stamp(m['t'])}  what happens: {' '.join(str(x['happens']).split())}", f"    said before: \"{' '.join(before)}\"" if before else '    said before: nothing for a while',
                  f"    said after: \"{' '.join(after)}\"" if after else '    said after: nothing for some seconds']
        if blind and (line := ' / '.join([ln for a, b, ln in game if m['t'] - 6 < b and a < m['t'] - 0.3][-2:])):
            L.append(f'    in the game just before: "{line}"')
        if str(x.get('id')) in quiet:
            L.append(f"    {quiet[str(x.get('id'))]}")
        ideas = [as_one(x, k) for k in order]
        if len(sounds := {heard(one) for one in ideas}) == 1 and (one_sound := sounds.pop()):
            L.append(f'    the sound with it: {one_sound}')
        for a, one in zip(LETTERS, ideas):
            trend = funnow.by_id(one['now']) if one.get('now') else None
            L.append(f"    {a}  {shown(one, trend and trend.get('how'), heard(one) if sounds else '')}")
        asked[m['name']] = {'id': str(x.get('id')), 't': m['t'], 'place': place(x), 'line': (x.get('anchor') or {}).get('line'), 'after': x.get('after') or 0.0, 'rec': rec_of(timeline, m['t']),
                            'happens': x['happens'], 'signs': [sign(as_one(x, k)) for k in order], 'texts': [str(as_one(x, k)['text']) for k in order]}
    story = '' if blind else (project.get('stream') or {}).get('story') or ''
    head = ['THE WRITTEN JOKES OF ONE VIDEO, before they are drawn.', f'WRITE: {told(pdir, "judge.json")}', f'PICTURES: {", ".join(told(pdir, p) for p in pages)}',
            f'{len(moments)} moments (M1 to M{len(moments)}), in the order of the video. A row of the pictures for each: a second before the joke, and as it comes.']
    if story:
        head.append(f'THE VIDEO: {story}')
    if asks_laugh() and (often := designs_offered(pdir, items)):
        head.append(f'THE SAME LOOK AGAIN IN THIS VIDEO: {"; ".join(often)}')
    (d / 'judge-input.txt').write_text('\n'.join(head + L) + '\n', encoding='utf-8')
    save_json(d / 'asked.json', {'day': datetime.date.today().isoformat(), **({'laugh': True} if asks_laugh() else {}), 'moments': asked})
    n = sum(len(m['x']['versions']) for m in moments)
    return (f'-> {len(moments)} moments with {n} ideas wait for the judge. Start ONE fresh editkaro-joke-judge helper: "Input: {told(pdir, "judge-input.txt")}", and not a word more. '
            f'Then this command again: python run.py fun {pdir.name} --judge')


def designs_offered(pdir, items):
    """EK-053: ["a message on a phone: at 10 moments"]: the drawn looks that stand or are offered at more than a few moments: the tenth message is no surprise any more. A fact, no limit."""
    from collections import Counter

    from .strangers import AGAIN
    rows, n, near = memory(pdir), Counter(), moved(pdir)
    for x in items if isinstance(items, list) else ():
        if not isinstance(x, dict):
            continue
        got = judged(rows, x, near) if has(x) and not wrong(x) else False
        ideas = [] if got is None else [as_one(x, got)] if got is not False else x['versions'] if has(x) and isinstance(x['versions'], list) else [x]
        n.update({v.get('design') for v in ideas if isinstance(v, dict) and v.get('design') not in (None, 'plain', 'place')})
    return [f'{LOOKS.get(d) or d}: at {k} moments' for d, k in n.most_common() if k > AGAIN]


def anchors(pdir, timeline, words):
    from .polish import _anchor
    lines_ = {f"L{ln['n']}": ln for ln in load_json(Path(pdir) / 'transcript' / 'sentences.json') or []}
    return lambda a: _anchor(a, words, lines_, timeline)


# ---------------------------------------------------------------- the judge's answer

def read(answer, asked, laugh=False):
    """The answer, checked. laugh: it was asked whether its pick makes it laugh (EK-053). -> ({'M1': (the place of the idea or None, why, "I don't get it"?)}, [what is wrong])"""
    got = answer.get('moments') if isinstance(answer, dict) else None
    if not isinstance(got, dict):
        return {}, ['the file needs {"moments": {"M1": {"pick": "A", "why": "..."}, ...}}']
    out, bad = {}, []
    for m, q in asked.items():
        a = got.get(m)
        if not isinstance(a, dict) or a.get('pick') in (None, ''):
            bad.append(f'{m} has no answer ("pick": a letter, or "none")')
            continue
        pick, may = str(a['pick']).strip().upper(), LETTERS[:len(q['signs'])]
        if lost := norm(a['pick']) in LOST_SAID:
            pick = 'NONE'
        if pick != 'NONE' and (len(pick) != 1 or pick not in may):
            bad.append(f"{m}: \"pick\" is one of {', '.join(may)} or \"none\", not \"{a['pick']}\"")
        elif len(norm(a.get('why'))) < 12:
            bad.append(f'{m}: "why" is missing: one sentence')
        elif laugh and pick != 'NONE' and a.get('laugh') not in LAUGH:
            bad.append(f'{m}: "laugh" is missing: what did your pick do to you, one of {", ".join(LAUGH)}')
        else:
            if laugh and a.get('laugh') == 'nothing':        # (the best of the ideas, and it left it cold)
                pick = 'NONE'
            out[m] = (None if pick == 'NONE' else may.index(pick), ' '.join(str(a['why']).split())[:300], lost)
    bad += [f'{m} is not in the input' for m in got if m not in asked]
    return out, bad


def take(pdir, say=print):
    """The judge's answer into judged.json. -> True, or False when it goes back"""
    pdir = Path(pdir)
    d, name = folder(pdir), Path(pdir).name
    told_ = load_json(d / 'asked.json', {}) or {}
    asked, answer = told_.get('moments') or {}, {}
    try:
        answer = load_json(d / 'judge.json')
        laughs = bool(told_.get('laugh')) and asks_laugh()
        got, bad = read(answer, asked, laughs)
    except ValueError as err:
        got, bad = {}, [f'it is no good JSON ({err})']
    if bad:
        say(f'-> the answer goes back to the SAME helper ({told(pdir, "judge.json")}): ' + '; '.join(bad[:12]))
        return False
    rows, day = memory(pdir), datetime.datetime.now().isoformat(timespec='seconds')
    new = [{**{k: q[k] for k in ('id', 't', 'place', 'line', 'after', 'happens', 'signs', 'texts')}, **({'rec': round(q['rec'], 2)} if q.get('rec') is not None else {}), 'pick': None if (p := got[m][0]) is None else q['signs'][p],
            'chosen': None if p is None else q['texts'][p], 'letter': None if p is None else LETTERS[p], 'why': got[m][1], **({'lost': True} if got[m][2] else {}), **({'laugh': w} if laughs and (w := answer['moments'][m].get('laugh')) in LAUGH else {}), 'day': day} for m, q in asked.items()]
    save_json(d / 'judged.json', {'rows': rows + new})
    (d / 'judge.json').replace(d / 'judge-taken.json')
    (d / 'asked.json').unlink(missing_ok=True)
    chosen, none = [r for r in new if r['pick'] is not None], [r for r in new if r['pick'] is None]
    say(f'-> {len(chosen)} of {len(new)} moments have their joke' + (f', {len(none)} stay without one' if none else '') + ':')
    if cold := [r['id'] for r in none if r.get('laugh') == 'nothing' and not r.get('lost')]:
        say(f"   the best idea left the judge cold: {', '.join(cold)}")
    for r in new:
        say(f"   {r['id']} {stamp(r['t'])}  " + (f"\"{r['chosen']}\"" if r['pick'] is not None else LOST if r.get('lost') else 'none') + f": {r['why']}")
    if lost := [r['id'] for r in none if r.get('lost')]:
        say(f"   not understood: {', '.join(lost)}. A viewer won't either: never explain it with more words; another idea that the picture and the last words carry by themselves, or none")
    again = [r['id'] for r in none if sum(x['pick'] is None and x['place'] == r['place'] and x['line'] == r['line'] and abs(x['after'] - r['after']) < NEAR_S for x in rows + new) < TRIES]
    if again:
        say(f"   without one: {', '.join(again)}. Leave them so (nothing to do), or one more try where the moment is worth it: new IDEAS in its \"versions\", then this command again. A second \"none\" is the end of it")
    if len(chosen) >= 8 and (most := max(LETTERS, key=lambda a: sum(r['letter'] == a for r in chosen))) and sum(r['letter'] == most for r in chosen) >= HABIT * len(chosen):
        say(f'   ! it took {most} nearly every time: more a habit than a choice. Look at the choices yourself')
    say(f'next: python run.py polish {name} --check, then --build')
    return True


# ---------------------------------------------------------------- what he praised and refused

def loved_file():
    from . import fun
    return fun.home() / 'loved.json'


def loved():
    return (load_json(loved_file(), {}) or {}).get('jokes') or []


def keep(text, liked, why, moment='', **more):
    """One written joke with his own words about it. liked: True, False, or None (code can't tell). -> its row, None when it was taken out before"""
    doc = load_json(loved_file(), {}) or {}
    rows = doc.get('jokes') or []
    if any(norm(o['text']) == norm(text) and norm(o['why']) == norm(why) for o in doc.get('out') or []):
        return None
    place_ = (more.get('project'), more.get('joke')) if more.get('clip') else None      # (EK-053: a clip is right at one moment and wrong at another: one row for each place)
    old = next((r for r in rows if (r.get('project'), r.get('joke')) == place_ and r.get('clip')) if place_ else (r for r in rows if norm(r['text']) == norm(text) and not r.get('clip')), None)
    if old and norm(old['why']) == norm(why) and old['liked'] == liked:
        return old
    if old and liked is None and old['liked'] is not None:   # (more about a joke he judged already: his first word stands)
        old['why'] = f"{old['why']} / {' '.join(str(why).split())}"[:600] if norm(why) not in norm(old['why']) else old['why']
        save_json(loved_file(), doc)
        return old
    n = max([int(r['id'][1:]) for r in [*rows, *(doc.get('out') or [])]], default=0) + 1
    new = {'id': old['id'] if old else f'J{n}', 'liked': liked, 'text': ' '.join(str(text).split()), 'moment': ' '.join(str(moment).split())[:300], 'why': ' '.join(str(why).split())[:600],
           'day': datetime.date.today().isoformat(), **{k: v for k, v in more.items() if v}}
    loved_file().parent.mkdir(parents=True, exist_ok=True)
    save_json(loved_file(), {**doc, 'jokes': [new if r is old else r for r in rows] + ([] if old else [new])})      # (he said something new about the same joke: the newest counts)
    return new


def change(i, liked=None, out=False):
    """--set and --out. -> the row, None when there is no such one"""
    doc = load_json(loved_file(), {}) or {}
    row = next((r for r in doc.get('jokes') or [] if r['id'] == str(i).upper()), None)
    if not row:
        return None
    if out:
        doc['jokes'] = [r for r in doc['jokes'] if r is not row]
        doc['out'] = (doc.get('out') or []) + [row]
    else:
        row['liked'] = liked
    save_json(loved_file(), doc)
    return row


LIKES = re.compile(r"\b(love[ds]?|loving|great|awesome|amazing|perfect|best|brilliant|hilarious|funny|good|nice|superb|epic|lol|lmao|(?:ha){2,}h?|mast|zabardast|badh?iya|kamaal|kamal|gaj?zab|gajab|maz[ae]+|"
                   r"hasi|sahi|keep (?:it|this|that)|like(?:d)? (?:it|this|that))\b|[😂🤣😍🔥👍❤]|मस्त|बढ़िया|मज़ा|मजा|कमाल|अच्छा|हँसी|हंसी", re.I)
HATES = re.compile(r"\b(not? (?:that |so |very |really )?(?:funny|good|nice|great)|unfunny|(?:isn'?t|wasn'?t|is not|was not) (?:that |so |very |really )?(?:funny|good|nice)|boring|bad|worst|cringe|lame|weak|bekaa?r|bakwaa?s|"
                   r"faltu|(?:do|did)(?:n'?t| not) like|hate[ds]?|no sense|(?:nahi|nahin|nhi) (?:jama|jam|acch?a|achh?a|samajh|hasi)|(?:acch?a|achh?a|samajh|maz[ae]|funny|hasi) (?:nahi|nahin|nhi)|"
                   r"(?:remove|delete|hata ?(?:do|de|dena)?|nikaa?l ?(?:do|de|dena)?) ?(?:it|this|that|the joke|this joke|isko|ise|yeh?)?(?: ?(?:please|pls|plz|yaar|bhai|na))?\s*(?=$|[.!,])|take (?:it|this|that|this joke|the joke) out|(?:isko|ise|yeh?) (?:hata|nikaa?l)\w*)\b|👎|(?:मज़ा|मजा|अच्छा|समझ)[^.,]{0,8} नहीं|नहीं (?:जमा|अच्छा)", re.I)


WISHES = re.compile(r"\b(add|should|could|can you|needs?|wants?|please|make|change|put|instead|better|daal\w*|laga\w*|kar ?(?:o|do|na)|chahiye|badal\w*)\b", re.I)      # ("add something funny here" is no praise)


def tone(text):
    """True (he praises), False (he refuses), None (both, or not clear), or '' when it is neither."""
    text = re.sub(r'\bnot (?:so |too )?bad\b|\bbura nah?in?\b', 'good', text, flags=re.I)
    bad, rest = HATES.search(text), HATES.sub(' ', text)
    good = LIKES.search(rest)
    return None if good and (bad or WISHES.search(rest)) else True if good else False if bad else ''


def clips(pdir):
    """EK-053: the clips (memes) that are in the finished video, as `written` has the jokes: what he writes about one of them is kept too."""
    from . import funscore, strangers
    from .timeline import later, stops_of
    pdir, t = Path(pdir), load_json(Path(pdir) / 'timeline.json', {}) or {}
    if not t.get('fps'):
        return []
    stands = {str(s['id']): int(s['len_f']) / float(rate(t['fps'])) for s in stops_of(t, finished=True)}
    out = []
    for x in strangers.things(pdir, t):
        if x['kind'] == 'meme' and x['item']:
            b = later(t, x['t'])                             # (the moment after a stop: the clip played just before it)
            a = b - stands[x['id']] if x['id'] in stands else b
            out.append({'id': x['id'], 'text': funscore.name_of(x)[len('the clip "'):-1], 'kind': 'meme', 'design': None, 'why': None, 'happens': None, 'from': None, 'a': a, 'b': b if x['id'] in stands else b + x['s'],
                        't': x['t'], 'clip': x['item'], 'tag': x['tag']})
    return out


def written(pdir):
    """The written jokes that are in the finished video: [{'id', 'text', 'kind', 'design', 'why', 'happens', 'a', 'b' (seconds of the finished video), 't' (clean)}]"""
    from .timeline import later, stops_of
    pdir = Path(pdir)
    plan, t = load_json(pdir / 'polish.json', {}) or {}, load_json(pdir / 'timeline.json', {}) or {}
    if not t.get('fps') or not isinstance(plan.get('fun'), list):
        return []
    fps, at = float(rate(t['fps'])), {}
    for s in stops_of(t, finished=True):
        end = later(t, s['f'] / fps)
        at[s['id']] = (end - int(s['len_f']) / fps, end, s['f'] / fps)
    for it in (t.get('tracks') or {}).get('V6') or []:
        if it.get('graphic') == 'fun':
            a = later(t, it['rec_f'] / fps)
            at[it['id']] = (a, a + it['len_f'] / fps, it['rec_f'] / fps)
    says = {str(x.get('id')): x.get('happens') for x in plan['fun'] if isinstance(x, dict)}
    return [{'id': str(x['id']), 'text': x['text'], 'kind': x['kind'], 'design': x.get('design'), 'why': x.get('why'), 'happens': says.get(str(x['id'])), 'from': x.get('from'), 'a': at[str(x['id'])][0], 'b': at[str(x['id'])][1],
             't': at[str(x['id'])][2]} for x in settle(pdir, plan['fun'], 0)[0] if isinstance(x, dict) and x.get('kind') in KINDS and x.get('text') and str(x.get('id')) in at]


TIME = re.compile(r'\s*((?:\d+:)?\d{1,3}:\d{2})(?:\.\d+)?\b[\s:.,)-]*')


def notes_of(pdir, row, jokes):
    """His notes about a written joke, out of what he sent from the watch page: [(the joke, or several when he may mean any of them, his words)]"""
    from .watchpage import seconds_of
    out, beats = [], (load_json(Path(pdir) / 'storyboard' / 'beats.json', {}) or {}).get('beats') or []

    def about(some, text):
        named = [j for j in jokes if len(norm(j['text'])) > 5 and norm(j['text']) in norm(text)]
        if hit := named or some:
            out.append((hit, ' '.join(text.split())))
    for ln in str(row.get('text') or '').splitlines():
        m = TIME.match(ln)
        s = seconds_of(m[1]) if m else None
        near = [j for j in jokes if s is not None and j['a'] - 3.5 <= s <= j['b'] + 2.5]
        inside = [j for j in near if j['a'] - 0.5 <= s <= j['b'] + 0.5]
        about(inside or near, ln[m.end():] if m else ln)
    for c in row.get('cards') or []:
        ids = {str(i)[4:] for b in beats if b.get('n') == c.get('n') for i in b.get('ids') or [] if str(i).startswith('fun-')}
        about([j for j in jokes if j['id'] in ids], c.get('text') or '')
    return out


def from_page(pdir, row):
    """Praise or refusal of a written joke in what he sent from the watch page, kept with his own words, once (row["jokes"] says that it was read). -> the rows"""
    if wanted() == 1:
        return []
    if 'jokes' in row:                                       # (read before: as it stands in the list now)
        now = {r['id']: r for r in loved()}
        return [{k: now[i][k] for k in ('id', 'liked', 'text')} for i in row['jokes'] if i in now]
    jokes, out = written(pdir) + (clips(pdir) if asks_laugh() else []), []
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    timeline = load_json(Path(pdir) / 'timeline.json', {}) or {}
    for some, text in notes_of(pdir, row, jokes) if jokes else ():
        t = tone(text)
        if t == '':
            continue
        for j in some[:1] if len(some) == 1 else some[:3]:
            said = ' '.join(around(words, timeline, j['t'])[0][-25:])
            got = keep(j['text'], t if len(some) == 1 else None, text, moment='; '.join(x for x in (j['happens'], said and f'he said: "{said}"') if x), kind=j['kind'], design=j['design'],
                       project=Path(pdir).name, joke=j['id'], at=stamp(j['a']), by='the watch page', **({'from': j['from']} if j.get('from') else {}), **({'clip': j['clip'], 'tag': j['tag']} if j.get('clip') else {}))
            if got:
                out.append({k: got[k] for k in ('id', 'liked', 'text')})
    row['jokes'] = [r['id'] for r in out]
    return out


def told_of(rows):
    """What Claude is told of the jokes in his feedback."""
    out = []
    for r in rows or []:
        out.append(f"  kept as a joke he {'liked' if r['liked'] else 'refused'}: {r['id']} \"{r['text']}\" (wrong: python run.py fun --loved --out {r['id']})" if r['liked'] is not None else
                   f"  about the joke \"{r['text']}\": praise or refusal? One of: python run.py fun --loved --set {r['id']} liked | --set {r['id']} refused | --out {r['id']}")
    return out


def lines(pdir=None):
    """The writer's part of polish-input.txt: three ideas for a joke, and what he said about earlier ones ([] when it is switched off). A mode with
    one idea for a joke (EK-048) still hears what he said."""
    n = wanted(pdir)
    if n == 1 and wanted() == 1:
        return []
    L = [] if n == 1 else [f'{["", "", "TWO", "THREE", "FOUR"][n]} IDEAS FOR A WRITTEN JOKE (EK-045): a "joke", "freeze", "black", "endcard" or "title" that wants to be funny gets {n} different IDEAS, never {n} wordings of one, each of them good enough '
         'to stay alone. A fresh judge who doesn\'t know you picks one or says "none is funny", before anything is drawn (python run.py fun <project> --judge). Where another idea comes from: somebody else in the picture (a bystander, a guard, an '
         'animal) and what he thinks; the thing the words talk about, drawn as itself; the best picture, frozen, with the dry line everybody thinks; what it cost; his own words from before against what happens now; a line people say now '
         '("now", when it fits). Not: what he just said once more, a line that fits under any other moment too, a joke that explains itself. One idea is enough for a running joke that comes back, a plain title and what he asked for himself.',
         '  {"id": "U7", "kind": "joke", "anchor": {...}, "after": 0.3, "item": "...", "why": "...", "happens": "<what a viewer sees there, one plain sentence, no joke>", "versions": [{"idea": "<what it is about>", "text": "...", "design": "...", '
         '"data": {...}}, {"idea": "...", "kind": "freeze", "text": "...", "item": "<its own sound>"}, ...]}: an idea takes what it needs of its own (kind, text, design, data, item, s, where, grey, to, push, why, now), the rest is the moment\'s.']
    if L and stranger():
        L.append('  A JOKE IS FOR THE VIEWER (EK-052): the judge gets what a viewer gets, two pictures and the last words heard, never your "happens", and says "I don\'t get it" to what needs an explanation. So ask of every idea: does somebody who '
                 'came one minute ago understand it in two seconds, from what he sees and just heard? Out: a play on a name that only the player himself would notice, a word on the screen nobody read, something from an hour ago. '
                 'WEAK too (his review of 1 January 2027): it needs a close look (small words, a date, a name one must remember); it only tells in other words what just happened; two people write each other nice messages on a phone; it hangs on a '
                 'line of the game nobody could hear; its label says who is meant and nothing says why it is funny. A clip is not funnier because everybody knows it: it goes in when it says what nobody has said yet, and never in front of the game\'s own punchline (fun --find).')
    rows = [r for r in loved() if r['liked'] is not None]
    if rows:
        L.append(f"  WHAT HE SAID ABOUT EARLIER WRITTEN JOKES{' AND CLIPS' if any(r.get('clip') for r in rows) else ''} (learn the way they were found; the same joke again is no new one):")
        for r in sorted(rows, key=lambda r: r['day'], reverse=True)[:SHOWS]:
            L.append(f"    {'liked' if r['liked'] else 'REFUSED'}: {'the clip ' if r.get('clip') else ''}\"{r['text']}\"" + (f" ({r.get('design') or r['kind']})" if r.get('design') or r.get('kind') else '') + (f" when {r['moment'][:200]}" if r['moment'] else '')
                     + f" -> he: \"{r['why'][:220]}\"")
    return L


def show(say=print):
    rows = loved()
    if not rows:
        say('no written joke he praised or refused is kept yet. It comes by itself when he writes about one on the watch page')
        return
    count = {k: sum(r['liked'] is v for r in rows) for k, v in (('liked', True), ('refused', False), ('not clear', None))}
    say(f"WRITTEN JOKES HE SPOKE ABOUT: {', '.join(f'{n} {k}' for k, n in count.items() if n)}")
    for r in rows:
        say(f"  {r['id']} {'liked' if r['liked'] else 'refused' if r['liked'] is False else 'not clear (--set ' + r['id'] + ' liked | refused)'}: {'the clip ' if r.get('clip') else ''}\"{r['text']}\"" + (f" · {r['project']}, {r['at']}" if r.get('project') and r.get('at') else ''))
        if r['moment']:
            say(f"     the moment: {r['moment']}")
        say(f"     he ({r['day']}, {r.get('by') or 'in the chat'}): \"{r['why']}\"")


def command(a):
    """`run.py fun --loved ...` and `run.py fun <project> --judge`"""
    if a.loved:
        if a.add:
            r = keep(a.add, not a.refused, a.why or die('--why "<his own words about it>"'), moment=a.moment or '', by=a.by)
            print(f"-> kept: {r['id']} \"{r['text']}\", {'refused' if a.refused else 'liked'}" if r else '-> it was taken out before: not kept again')
        elif a.set or a.out:
            for i in a.out or [a.set[0]]:
                liked = None if a.out else {'liked': True, 'refused': False}.get(a.set[1].lower(), die) if a.set else None
                if liked is die:
                    die('--set J4 liked, or --set J4 refused')
                r = change(i, liked, bool(a.out)) or die(f'no {i} (python run.py fun --loved)')
                print(f"-> {r['id']} \"{r['text']}\": {'out, never added again from the same words' if a.out else a.set[1].lower()}")
        else:
            show(lambda x: print(x, flush=True))
        return
    pdir = project_dir(a.project or die('which video? python run.py fun <project> --judge'))
    if wanted(pdir) == 1:
        die(f'one idea for a joke in this video, no judge ({modes.why(pdir, "joke_versions")})')
    if a.again:
        print(f'-> {forget(pdir, a.which)} earlier answers laid aside')
    if (folder(pdir) / 'judge.json').exists() and (folder(pdir) / 'asked.json').exists():
        take(pdir, lambda x: print(x, flush=True))
        return
    print(ask(pdir) or '-> nothing to judge: no joke has "versions" that nobody chose from yet')
