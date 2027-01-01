"""EK-046 More than one video from a stream, only when it is really there.

    python run.py stream <stream> --more               the next step: look for another video, have the ideas judged, then the answer
    python run.py stream <stream> --video 2            the second video's own list (stream.py)
    python run.py stream <stream> --videos one|auto    "only one video from this stream" | look for more

His words (28 Dec 2026): "We only make more than one story if there is obviously it looking like yes we can make that and it can go viral", and
"don't make any strict rule which eventually backfire us".

How:
  1. The first video is chosen from the whole stream as always; the helper that chooses it never hears of this file.
  2. A fresh helper (editkaro-more-videos) reads the same scenes and the first video's, and says whether there is another video in them that
     somebody would click on by itself. The normal answer is no. A scene may be in both.
  3. Only when it found one: another fresh helper (editkaro-video-judge) gets all of them, the first among them, as A, B, C in mixed order,
     all written the same way: the reader's words about each scene and what he says there. No title, no strength, no reason of whoever chose
     them, no hint that one of them is chosen already. Which letter is which stands in judge-key.json, which it is never shown.
  4. Its answers decide, nothing else: it would click, stay to the end, and still want it after the first = "make"; anything unsure = "offer"
     (one line to him, made when he says so); a no = "no". How many scenes are shared, how many are strong and how long it is are shown beside
     it and decide nothing.
  5. On autopilot the further video begins after the first one is completely finished. When both are, the watch page shows what a stranger gave
     each of them.
The way back: settings.json "stream_videos": "one" (for one stream: `--videos one`).
"""
import datetime
import hashlib
import json
import random
import string
from pathlib import Path

from . import opening
from .common import OUTPUT, ROOT, die, load_json, own_clock, save_json, settings

ANSWERS = ('yes', 'no', 'unsure')
NEAR_S = 9.0                   # what he says this near a scene's strongest line goes to the judge with it
SAY_MOST = 260                 # letters of it
CLEARLY = 0.5                  # a stranger's score differs this much between two people who saw the same video (his eight: 7.3, 7.3, 7.8)
VERDICTS = {'make': 'worth making', 'offer': 'possible, but weaker', 'no': 'no video', None: 'not judged yet'}
RANK = {'make': 0, 'offer': 1, 'no': 2, None: 1}


def folder(pdir):
    return Path(pdir) / 'stream'


def told(pdir, name):
    """A file of the stream as a helper is told it: a trial with its own output folder (EDITKARO_OUTPUT) never writes into the real one."""
    where = f'output/{Path(pdir).name}' if OUTPUT == ROOT / 'output' else Path(pdir).resolve().as_posix()
    return f'{where}/stream/{name}'


def _project(pdir):
    return load_json(Path(pdir) / 'project.json', {}) or {}


def wanted(pdir):
    """Is this stream looked at for more than one video? His word for this stream first, then the setting."""
    own = (_project(pdir).get('stream_whole') or {}).get('videos')
    return str(own or settings().get('stream_videos', 'auto')).lower() not in ('one', '1', 'false')


# ---------------------------------------------------------------- the ideas and their numbers

def ideas(pdir):
    """{'other' | 'more:0' ...: the choice}: what was found beside the first video (an old project's own second story until somebody looked again)."""
    more = load_json(folder(pdir) / 'more.json')
    if isinstance(more, dict):
        out = {f'more:{i}': v for i, v in enumerate(more.get('videos') or []) if isinstance(v, dict)}
        if 'other' in made_lists(pdir).values():
            out['other'] = (load_json(folder(pdir) / 'choice.json', {}) or {}).get('other')
    else:
        out = {'other': (load_json(folder(pdir) / 'choice.json', {}) or {}).get('other')}
    return {k: v for k, v in out.items() if v}


def made_lists(pdir):
    """{2: 'more:0'}: the further videos that have a list already; their numbers never change."""
    out = {}
    for f in Path(pdir).glob('stream-*.json'):
        n = f.stem[len('stream-'):]
        doc = load_json(f, {}) or {}
        if n.isdigit() and doc.get('rows'):
            out[int(n)] = doc.get('from') or 'other'
    return out


def numbered(pdir):
    """{2: 'more:0', 3: ...}: those worth making first, so that video 2 is the one he gets first."""
    found, out = ideas(pdir), {k: s for k, s in made_lists(pdir).items()}
    said = verdicts(pdir)
    todo = sorted((s for s in found if s not in out.values()), key=lambda s: RANK[(said.get(s) or {}).get('verdict')])      # (else in their own order)
    k = 2
    for s in todo:
        while k in out:
            k += 1
        out[k] = s
    return dict(sorted(out.items()))


def source(pdir, k):
    return numbered(pdir).get(k)


def choice_of(pdir, k):
    return ideas(pdir).get(source(pdir, k))


# ---------------------------------------------------------------- 1. is there another one?

def first_of(pdir):
    from .stream import path_of
    doc = load_json(path_of(pdir)) or {}
    return doc if doc.get('rows') else None


def _about(pdir):
    """What the look for more was made from: the scenes, and the first video as it is."""
    d, doc = folder(pdir), first_of(pdir)
    read = [(d / f"{p['name']}.json").read_text(encoding='utf-8') for p in load_json(d / 'parts.json', []) or [] if (d / f"{p['name']}.json").exists()]
    return hashlib.md5(json.dumps([read, [r['n'] for r in doc['rows'] if r['take']]], ensure_ascii=False).encode()).hexdigest()[:12]


def more_input(w, rows):
    """stream/more-input.txt: every scene as the first choice had it, and the first video."""
    from .stream import LENGTH, _head, scene_lines, span_of
    d, doc = folder(w.pdir), first_of(w.pdir)
    lo, hi = span_of((w.project.get('stream_whole') or {}).get('to')) or span_of(LENGTH)
    L = _head(w, 'MORE') + [
        f'LENGTH: as long as its story needs, at most {own_clock(hi)}. It may be shorter than {own_clock(lo)}: a complete story is never filled up. '
        '"plays" is how long a scene is in the video when its empty moments are cut (code measured it).',
        *([opening.choose()] if opening.by_sight(w) else []), *scene_lines(w, rows), '',
        f"THE FIRST VIDEO (it is made and stays as it is): \"{doc['title']}\". {doc['story']}",
        'Its scenes: ' + ', '.join(f"S{r['n']}" for r in doc['rows'] if r['take']), '', f"WRITE: {told(w.pdir, 'more.json')}"]
    f = d / 'more-input.txt'
    f.write_text('\n'.join(L) + '\n', encoding='utf-8')
    save_json(d / 'more-about.json', {'about': _about(w.pdir), 'made': datetime.datetime.now().isoformat(timespec='seconds')})
    return f, len('\n'.join(L)) // 4


def check_more(doc, rows, words, seen=False):
    """What is wrong with more.json."""
    from .stream import check_choice
    if not isinstance(doc, dict) or not isinstance(doc.get('videos'), list):
        return ['more.json needs "videos": a list (empty when there is no other video, which is the normal case)']
    out = []
    if not str(doc.get('no_more') or '').strip():
        out.append('"no_more" is missing: one sentence, why there is nothing else')
    for i, v in enumerate(doc['videos'], 1):
        name = f'video {i}'
        if not isinstance(v, dict):
            out.append(f'{name} is not {{"title": ..., "scenes": [...]}}')
            continue
        out += [f'{name}: {x}' for x in check_choice(v, rows, words, False, seen=seen)]
        out += [f'{name}: "{k}" is missing: {what}' for k, what in (('question', 'what a viewer wants to know after its first seconds'), ('click', 'why somebody clicks'),
                                                                    ('stay', 'why they stay to the end')) if not str(v.get(k) or '').strip()]
    return out


def lists(w, rows, sources=None):
    """{'first': its list, 'more:0': a list ...}: every video as it would be made (what is in it, how long it plays)."""
    from . import stream
    made, out = made_lists(w.pdir), {'first': first_of(w.pdir)}
    span = stream.span_of((w.project.get('stream_whole') or {}).get('to')) or stream.span_of(stream.LENGTH)
    for s, choice in ideas(w.pdir).items():
        k = next((k for k, x in made.items() if x == s), None)
        if k:
            out[s] = load_json(stream.path_of(w.pdir, k))
            continue
        mine, _ = stream.shorter(w, choice, rows)
        out[s] = stream.make(w, mine, choice, span[0], span, True)
    return {s: d for s, d in out.items() if sources is None or s in sources}


# ---------------------------------------------------------------- 2. the judge, who doesn't know which one is the first

def idea_lines(w, doc, letter, rows, places):
    """A video as a stranger reads it, scene by scene, in the reader's words (EK-046; a version of one video in gameplay.py, EK-051). places: {scene: its names}."""
    from .stream import front, seconds_of
    reader = {r['n']: r for r in rows}

    def said(r):
        near = [ln for ln in w.lines if ln['e'] > max(r['a'], r['at'] - NEAR_S) and ln['s'] < min(r['b'], r['at'] + NEAR_S)]
        text = ' / '.join(str(ln.get('text') or '').strip() for ln in near) or r['say']
        return text if len(text) <= SAY_MOST else text[:SAY_MOST].rsplit(' ', 1)[0] + ' ...'
    L, t = [], front(doc.get('opening'))
    if doc.get('opening'):
        L.append(f'0:00-{own_clock(t)} it opens with moments from later: ' + ', then '.join(x.get('seen') or f"\"{x['say']}\"" for x in sorted(doc['opening'], key=lambda x: seconds_of(x['at']))))
    for i, r in enumerate((r for r in doc['rows'] if r['take']), 1):
        own = reader.get(r['n'], r)
        places.setdefault(r['n'], []).append(f'{letter}{i}')
        L.append(f"{letter}{i} {own_clock(t)}-{own_clock(t + r['secs'])} {own['what']}." + (f" Noted: {own['why']}." if own['why'] else '')
                 + (f" To see: {'; '.join(s[2] for s in own['show'])}." if own.get('show') else '') + (f' Said: "{x}"' if (x := said(r)) else ''))
        t += r['secs']
    return L


def judge_input(w, rows):
    """stream/judge-input.txt: all of them, in mixed order, written the same way; stream/judge-key.json: which letter is which."""
    from .stream import entertains
    d, docs = folder(w.pdir), lists(w, rows)
    docs = {s: x for s, x in docs.items() if s != 'other'}      # (an old second story that is made already is not asked about again)
    order = sorted(docs)
    random.Random(hashlib.md5(json.dumps([[docs[s]['story'], [r['n'] for r in docs[s]['rows'] if r['take']]] for s in order], ensure_ascii=False).encode()).hexdigest()).shuffle(order)
    letters = dict(zip(string.ascii_uppercase, order))
    L = ['JOB: JUDGE', f'{len(order)} ideas for videos from a gaming live stream, in no order. "You" is the player. '
         + ('People would watch them to laugh.' if entertains(w.project) else 'People would watch them to see how it is done.'),
         'Each line: when it plays in the video, what happens, what somebody who watched the stream noted about it, and what is said there (written down by a machine: single words can be '
         'wrong, and some are the game\'s own characters).']
    places = {}
    for a, s in letters.items():
        L += ['', f"IDEA {a}: {docs[s]['story']}", *idea_lines(w, docs[s], a, rows, places)]
    both = [' = '.join(x) for x in places.values() if len(x) > 1]
    if both:
        L += ['', 'THE SAME SCENE: ' + ', '.join(both)]
    L += ['', f"WRITE: {told(w.pdir, 'judge.json')}"]
    f = d / 'judge-input.txt'
    f.write_text('\n'.join(L) + '\n', encoding='utf-8')
    save_json(d / 'judge-key.json', {'letters': letters, 'about': _found(w.pdir)})
    return f, len('\n'.join(L)) // 4


def _found(pdir):
    """Which ideas a judgement is about."""
    more = folder(pdir) / 'more.json'
    return hashlib.md5((more.read_text(encoding='utf-8') if more.exists() else '').encode()).hexdigest()[:12]


def answer(x):
    x = {True: 'yes', False: 'no'}.get(x, x) if isinstance(x, bool) else str(x or '').strip().lower()
    return x if x in ANSWERS else None


def of_pair(doc, a, b):
    return next((p for p in doc.get('pairs') or [] if isinstance(p, dict) and sorted(map(str, p.get('of') or [])) == sorted((a, b))), None)


def check_judge(doc, letters):
    """What is wrong with judge.json."""
    if not isinstance(doc, dict) or not isinstance(doc.get('ideas'), dict):
        return ['judge.json needs "ideas": {"A": {...}, "B": {...}}']
    out = []
    for a in letters:
        x = doc['ideas'].get(a)
        if not isinstance(x, dict):
            out.append(f'"ideas": {a} is missing')
            continue
        out += [f'{a}: "{k}" is yes, no or unsure' for k in ('click', 'stay') if not answer(x.get(k))]
        out += [f'{a}: "{k}" is missing' for k in ('say', 'strongest', 'weakest') if not str(x.get(k) or '').strip()]
    for a, b in [(a, b) for i, a in enumerate(letters) for b in list(letters)[i + 1:]]:
        p = of_pair(doc, a, b)
        if not p or not answer(p.get('still')):
            out.append(f'"pairs": {a} and {b}: "still" is yes, no or unsure')
    return out


def judged(pdir):
    """(the judge's answers, the letters) when they are about what more.json says now, else (None, None)."""
    doc, key = load_json(folder(pdir) / 'judge.json'), load_json(folder(pdir) / 'judge-key.json', {}) or {}
    ok = isinstance(doc, dict) and key.get('letters') and key.get('about') == _found(pdir) and not check_judge(doc, key['letters'])
    return (doc, key['letters']) if ok else (None, None)


def verdicts(pdir):
    """{'more:0': {'verdict': 'make' | 'offer' | 'no', 'why', 'answers'}}, 'first' with its answers only."""
    doc, letters = judged(pdir)
    if not doc:
        return {}
    at, out, made = {s: a for a, s in letters.items()}, {}, []
    out['first'] = {'answers': doc['ideas'][at['first']]}
    for s in sorted((s for s in at if s != 'first'), key=lambda s: int(s.split(':')[1])):
        x = doc['ideas'][at[s]]
        first = of_pair(doc, at['first'], at[s])
        own, beside = [answer(x['click']), answer(x['stay'])], answer(first['still'])
        rival = next((m for m in made if answer(of_pair(doc, at[m], at[s])['still']) != 'yes'), None)
        if 'no' in own:
            v, why = 'no', x['say']
        elif beside == 'no':
            v, why = 'no', first.get('why') or x['say']
        elif own == ['yes', 'yes'] and beside == 'yes' and not rival:
            v, why = 'make', x['say']
        else:                                               # (not sure is not made)
            v, why = 'offer', x['say'] if own != ['yes', 'yes'] else (first if beside != 'yes' else of_pair(doc, at[rival], at[s])).get('why') or x['say']
        if v == 'make':
            made.append(s)
        out[s] = {'verdict': v, 'why': str(why).strip(), 'answers': x, 'still': beside, 'pair': str(first.get('why') or '').strip()}
    return out


# ---------------------------------------------------------------- the answer

def numbers(doc, first=None):
    """What code can count of a video (shown beside the answer, never a reason for it)."""
    take = [r for r in doc['rows'] if r['take']]
    secs = sum(r['secs'] for r in take) or 1.0
    strong = sum(r['secs'] for r in take if r['strength'] >= 4)
    with_first = {r['n'] for r in first['rows'] if r['take']} if first else set()
    from .stream import length_of
    return {'plays': round(length_of(doc), 1), 'strong': round(strong, 1), 'share': round(100 * strong / secs), 'shared': [r['n'] for r in take if r['n'] in with_first]}


def shared_lines(choice, doc, first):
    """["12. <what> (1:02:03): <why both need it>"]: the scenes that are in both."""
    from .stream import number_of
    why = {number_of(x.get('id')): str(x.get('why') or '').strip().rstrip('.') for x in choice.get('shared') or [] if isinstance(x, dict)}
    by = {r['n']: r for r in doc['rows']}
    return [f"{n}. {by[n]['what']} ({own_clock(by[n]['a'])})" + (f': {why[n]}' if why.get(n) else '') for n in numbers(doc, first)['shared']]


def answer_lines(w, rows):
    """What this stream holds, for him."""
    pdir, first = w.pdir, first_of(w.pdir)
    found, docs, said = ideas(pdir), lists(w, rows), verdicts(pdir)
    more = load_json(folder(pdir) / 'more.json', {}) or {}
    sure = [s for s in found if (said.get(s) or {}).get('verdict') == 'make']
    n = 1 + len(sure)
    out = [f"**This stream holds {n} video{'s' if n > 1 else ''}.**" + ('' if found else f" {str(more.get('no_more') or '').strip()}")]
    if not found:
        return out
    yes = {'yes': 'yes', 'no': 'no', 'unsure': 'not sure', None: '-'}
    out += ['', '| | Video | Would a stranger click? | Watch to the end? | Plays | Strong scenes | |', '|---|---|---|---|---|---|---|']
    for k, s in [(1, 'first'), *numbered(pdir).items()]:
        doc = docs[s]
        q, x = numbers(doc, first), (said.get(s) or {}).get('answers') or {}
        out.append(f"| {k} | {doc['title']} | {yes[answer(x.get('click'))]} | {yes[answer(x.get('stay'))]} | {own_clock(q['plays'])} | {own_clock(q['strong'])} ({q['share']} %) | "
                   f"{'your first video' if k == 1 else VERDICTS[(said.get(s) or {}).get('verdict')]} |")
    for k, s in numbered(pdir).items():
        v = said.get(s) or {}
        out += ['', f"**Video {k}, \"{docs[s]['title']}\":** {docs[s]['story']}" + (f" {v['why']}" if v.get('why') else '')]
        if both := shared_lines(found[s], docs[s], first):
            out.append('In both videos: ' + '; '.join(both) + '.')
    if more.get('no_more'):
        out += ['', f"Nothing else: {str(more['no_more']).strip()}"]
    return out


def look(pdir):
    """`stream <stream> --more`: the next step, or the answer. -> {2: 'make'} once it is there."""
    from . import autopilot, stream
    pdir, name = Path(pdir), Path(pdir).name
    d = folder(pdir)
    if not wanted(pdir):
        print(f'-> one video from this stream (his word, or settings "stream_videos": "one"). To look for more all the same: python run.py stream {name} --videos auto --more')
        return None
    stream.side_by_side(pdir)
    first = first_of(pdir)
    if not first:
        die(f'the first video comes first: python run.py stream {name}')
    w = stream.Whole(pdir, quiet=True)
    rows, missing, problems = stream.scenes(w)
    if missing or problems:
        die(f'the scenes are not complete: python run.py stream {name}')
    more = load_json(d / 'more.json')
    if more is not None and (load_json(d / 'more-about.json', {}) or {}).get('about', _about(pdir)) != _about(pdir):
        if made_lists(pdir):
            print('NOTE the first video has other scenes than when this was looked at; the further ones have their lists, so the answer stays')
        else:                                               # (other scenes in the first video: the question is another one)
            stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
            for f in ('more.json', 'judge.json'):
                if (d / f).exists():
                    (d / f).rename(d / f'{Path(f).stem}-before-{stamp}.json')
            print('-> the first video has other scenes now: looked at again')
            more = None
    if more is None:
        f, tokens = more_input(w, rows)
        print(f'-> is there another video in it? {f} (about {tokens} tokens)')
        print(f'next: one fresh editkaro-more-videos helper ("Input: {told(pdir, "more-input.txt")}"), then  python run.py stream {name} --more')
        return None
    problems = check_more(more, rows, () if made_lists(pdir) else w.words, opening.asked(w, 'more-input.txt'))
    if problems:
        for x in problems:
            print(f'PROBLEM {x}')
        die('mend stream/more.json (you, or the helper that wrote it), then run this again')
    if more['videos'] and not judged(pdir)[0]:
        key = load_json(d / 'judge-key.json', {}) or {}
        wrong = check_judge(load_json(d / 'judge.json'), key['letters']) if (d / 'judge.json').exists() and key.get('about') == _found(pdir) else []
        if wrong:
            for x in wrong:
                print(f'PROBLEM {x}')
            die('mend stream/judge.json (the helper that wrote it), then run this again')
        f, tokens = judge_input(w, rows)
        print(f"-> {len(more['videos'])} more idea(s). Now somebody who doesn't know which one is the first: {f} (about {tokens} tokens)")
        print(f'next: one fresh editkaro-video-judge helper ("Input: {told(pdir, "judge-input.txt")}", and not a word more), then  python run.py stream {name} --more')
        return None
    print('\n'.join(answer_lines(w, rows)))
    got = {k: (verdicts(pdir).get(s) or {}).get('verdict') for k, s in numbered(pdir).items()}
    print()
    if not got:
        print('next: nothing: one video, and no question to him')
    elif autopilot.on(pdir):
        makes = [k for k, v in got.items() if v == 'make']
        if makes:
            print(f"AUTOPILOT: video {', '.join(map(str, makes))}: only when the video before it is completely finished and its message is sent:  python run.py stream {name} --video {makes[0]} --approve")
        elif 'offer' in got.values():
            print('AUTOPILOT: nothing more is made by itself; the first video\'s message offers it in a line (autopilot --report writes it)')
        else:
            print('AUTOPILOT: nothing more is made, and no question to him')
    else:
        print(f'next: tell him in a line or two. Its list: python run.py stream {name} --video {min(got)}; his yes: --video {min(got)} --approve --note "<his words>"')
    return got


# ---------------------------------------------------------------- when it is made, and what he hears of it

def after_the_first(pdir):
    """`stream --approve`'s line about looking for more."""
    if not wanted(pdir) or (folder(pdir) / 'more.json').exists():
        return []
    return [f'beside the edit: is there another video in this stream? python run.py stream {Path(pdir).name} --more   (one helper; nothing waits for it)']


def projects(pdir):
    """{1: the project of the stream's first video, 2: ...}: those that are there."""
    from .stream import path_of
    pdir, out = Path(pdir), {}
    named = {k: (load_json(path_of(pdir, k), {}) or {}).get('video') for k in (1, *made_lists(pdir))}
    for f in sorted(pdir.parent.glob('*/project.json'), key=lambda f: f.stat().st_mtime):
        s = (load_json(f, {}) or {}).get('stream') or {}
        k = s.get('number') or (2 if f.parent.name.endswith('-other') else 1)
        if s.get('from') != pdir.name or '-before-' in f.parent.name or out.get(k) and out[k].name == named.get(k):
            continue
        out[k] = f.parent                                   # (the one its list names, else the newest)
    return dict(sorted(out.items()))


def finished(pdir):
    """What is still missing on a video ([] = saved, and every check made)."""
    from . import autopilot
    if not (Path(pdir) / 'timeline.json').exists():
        return ['it is not edited yet']
    left = autopilot.missing(pdir)
    return left or ([] if autopilot.video_file(pdir) else ['the video is not saved yet'])


def may_be_made(pdir, k, note=''):
    """`stream --video K --approve`: with his words always. By itself (autopilot) only what the judge would click, and one video after the other."""
    from . import autopilot
    if str(note or '').strip() or not autopilot.on(pdir):
        return
    name, s = Path(pdir).name, source(pdir, k)
    v = (verdicts(pdir).get(s) or {}).get('verdict')
    if v != 'make':
        die(f'video {k} is not made by itself ({VERDICTS[v]}). He said "make it too"? python run.py stream {name} --video {k} --approve --note "<his words>"')
    there = projects(pdir)
    for j in range(1, k):
        if j > 1 and (verdicts(pdir).get(source(pdir, j)) or {}).get('verdict') != 'make':
            continue
        left = finished(there[j]) if j in there else ['it is not there yet']
        if left:
            die(f"first video {j}, to its end ({there[j].name if j in there else 'not made'}): " + '; '.join(left))


def stream_of(pdir):
    """(the stream's folder, which of its videos this one is), or (None, None)."""
    s = _project(pdir).get('stream') or {}
    whole = OUTPUT / str(s.get('from') or '-')
    if not s.get('from') or not whole.is_dir() or whole == Path(pdir):
        return None, None
    return whole, s.get('number') or (2 if Path(pdir).name.endswith('-other') else 1)


def scores(pdir):
    """What a stranger gave each finished video of this stream (the last one who watched it): [{'k', 'title', 'score', 'this', 'weakest'}];
    [] while there is only one."""
    from . import critic, funscore
    whole, me = stream_of(pdir)
    if not whole or not made_lists(whole):
        return []
    out = []
    for k, p in projects(whole).items():
        seen, fun, pj = [v for v in critic.viewers(p) if isinstance(v.get('score'), (int, float))], funscore.of(p), _project(p)
        row = {'k': k, 'title': pj.get('video_name') or pj.get('title') or p.name, 'this': k == me}
        if fun:                                              # (EK-053: a mark added up by code, never beside one a stranger gave himself: two different scales)
            low = (fun['places'] or [{}])[0]
            out.append({**row, 'score': fun['total'], 'weakest': {'at': funscore.finished(p, low['t']), 'what': low['what']} if low else {}, 'fun': True})
        elif seen:
            out.append({**row, 'score': float(seen[-1]['score']), 'weakest': seen[-1].get('weakest') or {}, 'fun': False})
    mine = next((r['fun'] for r in out if r['this']), False)
    out = [{k: v for k, v in r.items() if k != 'fun'} for r in out if r['fun'] == mine]
    return out if len(out) > 1 else []


def weaker(pdir):
    """The line about a further video that came out weaker than the first, or None."""
    got = scores(pdir)
    me, first = next((r for r in got if r['this']), None), next((r for r in got if r['k'] == 1), None)
    if not me or not first or me is first or me['score'] > first['score'] - CLEARLY:
        return None
    low = me['weakest'] if isinstance(me['weakest'], dict) else {}
    return (f"Weaker than your first one from this stream ({me['score']:g} against {first['score']:g} of 10): I would not upload it."
            + (f" Its weakest place, {low['at']}: {str(low.get('what') or low.get('why')).strip().rstrip('.')}." if low.get('at') and (low.get('what') or low.get('why')) else ''))


def message(pdir):
    """The lines for the message of a finished video: of the first, what else is in the stream; of a further one, how it compares."""
    whole, me = stream_of(pdir)
    if not whole:
        return []
    if me > 1:
        first = first_of(whole) or {}
        out = [x for x in [weaker(pdir)] if x]
        return out + [f"It is from the same stream as \"{first.get('title')}\": leave a few days between the two when you upload; which days is your choice."]
    if not wanted(whole):
        return []
    found, said, out = ideas(whole), verdicts(whole), []
    for k, s in numbered(whole).items():
        v = said.get(s) or {}
        if k in projects(whole) or not v:
            continue
        what = f"\"{str(found[s]['title']).strip()}\": {str(found[s]['story']).strip()}"
        if v['verdict'] == 'make':
            out.append(f'**There is another video in this stream,** {what} I make it next; it comes with its own message.')
        elif v['verdict'] == 'offer':
            out.append(f"Another video from this stream is possible, but weaker: {what} {v['why']} \"Make it too\" makes it.")
    return out


def to_do(pdir):
    """What Claude still has to do with this stream when a video of it is finished ([] = nothing)."""
    whole, me = stream_of(pdir)
    if not whole or not wanted(whole) or not first_of(whole):
        return []
    if not (folder(whole) / 'more.json').exists() or ideas(whole) and 'other' not in ideas(whole) and not verdicts(whole):
        return [f'before you send it: python run.py stream {whole.name} --more   (is there another video in this stream? Then --report again)'] if me == 1 else []
    there, said = projects(whole), verdicts(whole)
    k = next((k for k, s in numbered(whole).items() if (said.get(s) or {}).get('verdict') == 'make' and k not in there), None)
    return [f'then the next video of this stream: python run.py stream {whole.name} --video {k} --approve'] if k else []
