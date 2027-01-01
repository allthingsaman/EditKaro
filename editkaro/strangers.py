"""EK-053: the strangers who watch a gaming video made to entertain, before you do.

    python run.py critic <project>              when a look is due it also writes their inputs (critic/r<N>/viewer-<who>.txt); `--check` takes their answers
    python run.py fun <project> --watch         let them watch the video as it is now, whatever the critic's rounds say; the same command again takes the answers
    python run.py fun <project> --score         the sums of their last look (funscore.py)

Until 31 Dec 2026 one helper watched, said of every joke whether it "lands" (does it fit?) and gave one number at the end. It said yes to nearly everything: it
had read the critic's input, and there the writer's own reason stands behind every joke. Now there are up to three (settings "strangers"), each a fresh helper with an
input of its own, and nothing in it says why a joke is there: what is on the screen, what is said, and the added things one by one. Each answers every added thing with one
of four words (WORDS), says where it waited and where it would leave, and whether it would send the video to a friend. Nobody gives a number: code adds the words up.

Who they are: .claude/agents/editkaro-viewer.md; the first line of the input says which of them (PERSONAS, in the order they are taken when there are fewer than three).
Off: settings "fun_score": false = one viewer with the critic's input and no fun mark, as before.
"""
import datetime
import re
from collections import Counter
from pathlib import Path

from . import modes
from .common import OUTPUT, ROOT, fmt_ts, load_json, rate, save_json, settings

PERSONAS = ('memes', 'cheeky', 'story')
WORDS = ('laughed', 'smiled', 'nothing', 'lost')
# the model one of them runs on, when another one than the writer's agrees with the owner more often (measured once: docs/research.md): {'cheeky': 'sonnet'}
MODEL = {}
JOKES = ('meme', 'flash', 'joke', 'freeze', 'black', 'endcard', 'comment')      # what is there to make somebody laugh; the rest helps (music, a place's name, his words on the screen)
HEARD_S, HEARD_W = 8.0, 16      # the last words before a thing: seconds, and words at most
GAME_S = 6.0                                # a line of the game that ended at most this long before a thing was heard just before it
AGAIN = 3                       # the same drawn look more often than this is told, as a fact
WHAT = {'emoji': 'an emoji', 'words': 'what is being said, word by word on the picture', 'sound': 'a sound', 'look': 'the whole picture looks different for a moment', 'flash': 'a picture for a blink',
        'freeze': 'the picture stops', 'black': 'the picture goes black'}
LEAVES = re.compile(r'(?:(\d+):)?(\d{1,3}):(\d{2})(?:\.\d+)?')
MOST_CHANGES, SHORT, LONG = 6, 8, 300       # changes in an answer; words in "instead"; letters in a sentence
SAME_WORD = 0.85                # one word for so many things: more a habit than an answer


def on(pdir=None):
    """Do the strangers' answers make a fun mark that counts (settings "fun_score")?"""
    own = (load_json(Path(pdir) / 'project.json', {}) or {}) if pdir else {}
    return own.get('fun_score', settings().get('fun_score', True)) is not False


def counts(pdir, timeline=None):
    """Is this a video for them: a game, made to entertain, and the mark is on?"""
    from . import fun
    timeline = timeline if timeline is not None else load_json(Path(pdir) / 'timeline.json', {}) or {}
    return bool(timeline.get('gaming') and fun.entertaining(pdir) and on(pdir))


def who(pdir):
    """The strangers of this video (settings "strangers", or its mode): ['memes', 'cheeky', 'story'], or the first of them."""
    n = modes.value(pdir, 'strangers', settings())
    return list(PERSONAS[:max(1, min(len(PERSONAS), n)) if isinstance(n, int) and not isinstance(n, bool) else len(PERSONAS)])


def alone(pdir):
    """No critic in this video, only they (his wish in a mode without one)."""
    return not modes.value(pdir, 'critic', settings())


# ---------------------------------------------------------------- what they said so far

def path_of(pdir):
    return Path(pdir) / 'critic' / 'strangers.json'


def looks(pdir, extra=True):
    """Every look they had, the oldest first: [{'n', 'round' (None: outside the rounds), 'made', 'seconds', 'things', 'answers': {who: its answer}}]"""
    rows = (load_json(path_of(pdir), {}) or {}).get('looks') or []
    return [r for r in rows if extra or not r.get('extra')]


def last(pdir):
    got = looks(pdir)
    return max(got, key=lambda r: (str(r.get('made')), r['n'])) if got else None


def seen(pdir):
    """How many looks it had in the critic's rounds, one of the time before the strangers counted in."""
    from .critic import viewers
    return len(looks(pdir, extra=False)) + len(viewers(pdir))


def put(pdir, rows):
    if rows:
        save_json(path_of(pdir), {'version': 1, 'looks': rows})


def waiting(folder):
    """{who: its answer} of the strangers asked in this folder, or None when nobody was asked there; a missing one is None."""
    asked = load_json(Path(folder) / 'strangers-asked.json')
    return {p: load_json(Path(folder) / f'viewer-{p}.json') for p in asked['who']} if asked else None


def watched(pdir):
    """Has anybody watched it as a stranger? (the answers count as soon as they are written)"""
    d = Path(pdir) / 'critic'
    return bool(looks(pdir)) or any(list(d.glob(g)) for g in ('r*/viewer.json', 'viewer-*.json', 'r*/viewer-*.json'))


def saved(pdir, rnd=1):
    """Before round `rnd` is made (again) and its folder goes: what is known by then, with a look that was answered but never taken. Two looks a video stay two."""
    for p in sorted((Path(pdir) / 'critic').glob('r*/strangers-asked.json')):
        n = p.parent.name[1:]
        if n.isdigit() and int(n) >= rnd and not any(r.get('round') == int(n) for r in looks(pdir)) and not wrong(p.parent):
            take(pdir, p.parent, int(n))
    return [{**r, 'round': None, 'was': r['round']} if (r.get('round') or 0) >= rnd else r for r in looks(pdir)]


def pieces(timeline):
    """[[clean second, second of the recording, length]] of the cut: kept with a look, so that a place they named is found again after another cut."""
    if not timeline.get('fps'):
        return []
    f = float(rate(timeline['fps']))
    return [[round(x['rec_f'] / f, 3), round(float(x['rec_range'][0]), 3), round(x['len_f'] / f, 3)] for x in (timeline.get('tracks') or {}).get('V1') or [] if x.get('rec_range')]


# ---------------------------------------------------------------- the added things, as somebody sees them

def _clip(row, it):
    """A clip for somebody who can't see it move and can't hear it."""
    text = (row.get('what') or str(it.get('item') or '').replace('-', ' ')).strip().rstrip('.')
    return f'a clip: {text}' + (f'. They say in it: "{" ".join(str(row["words"]).split())[:160]}"' if row.get('words') else '')


def _sound(it, row, other):
    """What is heard with it, with its length."""
    if it.get('sound') is False:
        return 'no sound, on purpose'
    if it['kind'] in ('meme', 'flash') and not other:
        return 'its own' if (row or {}).get('sound') else ''
    got = other or row
    name = (got or {}).get('name') or str(it.get('item') or '').replace('-', ' ').replace('snd ', '', 1)
    return name + (f' ({float(got["s"]):.1f} s)' if got and got.get('s') else '') if name else ''


def things(pdir, timeline):
    """What EditKaro put into this video, in its order: [{'id', 't' (clean), 's', 'kind', 'stop', 'joke', 'says', 'tag', 'sound', 'heard', 'his', 'item', 'design', 'text'}].
    Never why it is there."""
    from . import fun, funjokes, gameheard
    from .polish import word_span
    plan, f = load_json(Path(pdir) / 'polish.json', {}) or {}, float(rate(timeline['fps']))
    tr, at = timeline.get('tracks') or {}, {}
    for it in tr.get('A3') or []:
        at[str(it.get('id'))] = (it['rec_f'] / f, it['len_f'] / f, False)
    for it in tr.get('A2') or []:
        if it.get('kind') == 'fun_music':
            at[str(it['id'])] = (it['rec_f'] / f, it['len_f'] / f, False)
    for it in tr.get('V6') or []:
        if it.get('graphic') == 'fun':
            at[str(it['id'])] = (it['rec_f'] / f, it['len_f'] / f, False)
    for s in timeline.get('stops') or []:
        at[str(s['id'])] = (s['f'] / f, s['len_f'] / f, True)
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    said = [(a, b, w['w']) for w in words for a, b in [word_span(timeline, w)] if a is not None]
    game = gameheard.spoken(pdir, timeline)
    shelf = {r['id']: r for r in fun.shelf()}
    raw = {str(x.get('id')): x for x in plan.get('fun') or [] if isinstance(x, dict)}
    out = []
    for it in funjokes.settle(pdir, plan.get('fun') or [], 0)[0]:
        if not isinstance(it, dict) or str(it.get('id')) not in at:
            continue
        i, kind = str(it['id']), it.get('kind')
        (t, s, stop), row, other = at[i], shelf.get(it.get('item')), shelf.get(it.get('with'))
        if kind == 'music':
            says = f"{(row or {}).get('feeling') or it.get('mood') or ''} music".strip()
        elif kind == 'meme':
            says = _clip(row or {}, it)
        elif kind == 'comment':
            says = f"a viewer's comment: \"{it.get('text')}\""
        elif kind in funjokes.HOW and it.get('text'):
            says = funjokes.shown(it)
        else:
            says = WHAT.get(kind, str(kind)) + (f': "{it["text"]}"' if it.get('text') else f' ({it["look"]})' if it.get('look') else '')
        tags = it.get('label') if isinstance(it.get('label'), list) else [it['label']] if it.get('label') else []
        joke = kind in JOKES and bool(kind in ('meme', 'flash') or it.get('text') or it.get('item')) or kind == 'title' and funjokes.has(raw.get(i))
        out.append({'id': i, 't': round(t, 2), 's': round(s, 2), 'kind': kind, 'stop': stop, 'joke': joke, 'says': says,
                    'tag': ', '.join(str(x.get('text') if isinstance(x, dict) else x) for x in tags) if kind not in funjokes.HOW else '',
                    'sound': _sound(it, row, other) if kind != 'music' else '', 'heard': ' '.join([w for a, b, w in said if t - HEARD_S < b <= t + 0.3][-HEARD_W:]),
                    'game': ' / '.join([ln for a, b, ln in game if t - GAME_S < b and a < t - 0.3][-2:]),
                    'his': bool(it.get('asked')), 'item': it.get('item'), 'design': it.get('design'), 'text': it.get('text')})
    return sorted(out, key=lambda x: x['t'])


def same_look(designs):
    """["a message on a phone: 10 times"]: the drawn looks that come more than AGAIN times."""
    from .funjokes import LOOKS
    return [f"{LOOKS.get(d) or d}: {n} times" for d, n in Counter(d for d in designs if d and d not in ('plain', 'place')).most_common() if n > AGAIN]


# ---------------------------------------------------------------- their input

def told(path):
    """A file as a helper is told it: a trial with its own output folder never writes into the real one."""
    p = Path(path).resolve()
    return f"output/{p.relative_to(OUTPUT.resolve()).as_posix()}" if OUTPUT == ROOT / 'output' and OUTPUT.resolve() in p.parents else p.as_posix()


def _row(x, hard):
    a = [f"{x['id']:<4} {fmt_ts(x['t'])}  {'STOP ' if x['stop'] else ''}{x['s']:.1f} s  {x['says']}"]
    a += [f"name tag: {x['tag']}"] if x['tag'] else []
    a += [f"sound: {x['sound']}"] if x['sound'] else []
    a += [f"heard just before: \"{x['heard']}\"" if x['heard'] else 'heard just before: nothing' + (' from him and his friends' if x.get('game') else '')]
    a += [f"in the game just before: \"{x['game']}\""] if x.get('game') else []
    return ' | '.join(a) + (f"\n      {hard[x['id']]}" if hard.get(x['id']) else '')


def body(pdir, timeline, got, tiles, sheets, opening=()):
    """What every one of them reads, without the first line (who it is) and the last (where it writes)."""
    from . import fun
    from .critic import lines_rows
    from .timeline import later
    from . import gameheard
    game = gameheard.spoken(pdir, timeline)                  # [(from, to, what a character of the game says)]: without it a whole quarrel reads "no words"
    hard = gameheard.hard(pdir)                              # {id: what of the game can't be heard just before it}
    jokes, rest = [x for x in got if x['joke']], [x for x in got if not x['joke']]
    total = float(timeline['duration'])
    out = [f'A GAMING VIDEO, {fmt_ts(later(timeline, total))} long, in Hindi and English, made to make people laugh. He plays and sits small in the webcam; that is how such videos look.',
           'The times here and under the pictures leave out the seconds in which the video stops for something (STOP).',
           'PICTURES TO LOOK AT, in this order: ' + ', '.join(sheets),
           'EVERY ADDED THING, LARGE (a row each: its start, its middle, its end): ' + (', '.join(told(Path(pdir) / 'polish' / 'fun' / n) for n in fun.sheet_names(pdir)) or 'none')]
    if again := same_look(x['design'] for x in jokes):
        out.append('THE SAME LOOK AGAIN IN THIS VIDEO: ' + '; '.join(again))
    if opening:
        out += ['', 'THE FIRST SECONDS, before picture #1 (seconds of the finished video; pictures #O1 ...):'] + \
            [f"#{x['n']:<4} {fmt_ts(x['t'])}" + (f'  "{x["said"]}"' if x['said'] else '  (no words)') for x in opening]
    out += ['', f'ADDED THINGS: {len(jokes)} that want you to laugh (one of the four words for each):'] + ([_row(x, hard) for x in jokes] or ['(none)'])
    out += ['', 'ALSO ADDED, no jokes (only name one that disturbs):'] + ([_row(x, hard) for x in rest] or ['(none)'])
    out += ['', 'PICTURES (#number, time, the words said there; then what is on the screen beside the game and his small webcam):']
    for tl in tiles:
        more = [x for x in tl['screen'] if not x.startswith('the game, his small webcam')]
        says = next((ln for a, b, ln in game if a <= tl['t'] < b), '')
        out.append(f"#{tl['n']:<4} {fmt_ts(tl['t'])}" + (f'  "{tl["said"]}"' if tl.get('said') else '' if says else '  (no words)') + (f'  in the game: "{says}"' if says else '') + (f"  [{' | '.join(more)}]" if more else ''))
    out += ['', 'WHAT IS SAID (written down by a machine: single words may be wrong):'] + [re.sub(r'  \{\w+\}', '', r) for r in lines_rows(pdir, timeline)]
    return out


def write(pdir, timeline, folder, tiles, opening=()):
    """The inputs of this look into `folder`: viewer-<who>.txt, and their sheets (without the reader's marks: "the joke lands here" is an answer given away). -> the files"""
    from .critic import write_sheets
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for old in [*folder.glob('viewer-*.json'), *folder.glob('viewer-*.txt')]:
        old.unlink()
    plain = [{**tl, 'mark': None, 'line': None, 'strip': ''} for tl in tiles]
    names = write_sheets(pdir, timeline, plain, folder, 'watch')          # (first: it clears every watch-*.jpg, the opening's too)
    if opening:
        names = {**write_sheets(pdir, timeline, opening, folder, 'watch-opening'), **names}
    got = things(pdir, timeline)
    text = body(pdir, timeline, got, tiles, [f"{told(folder / k)} (#{v[0]} to #{v[-1]})" for k, v in names.items()], opening)
    out, people = [], who(pdir)
    for p in people:
        f = folder / f'viewer-{p}.txt'
        f.write_text('\n'.join([f'YOU ARE: {p}', *text, '', f"WRITE: {told(folder / f'viewer-{p}.json')}"]) + '\n', encoding='utf-8')
        out.append(f)
    save_json(folder / 'strangers-asked.json', {'who': people, 'seconds': float(timeline['duration']), 'built': timeline.get('built'), 'pieces': pieces(timeline), 'things': got})
    return out


def start_line(files):
    """What Claude is told: one helper each."""
    return [f'-> {len(files)} stranger{"s" if len(files) != 1 else ""} watch{"es" if len(files) == 1 else ""} it: one fresh editkaro-viewer helper each, all at once, with exactly this line and not one word more:'] + \
        [f"   Input: {told(f)}" + (f"   (this one on the model \"{m}\")" if (m := MODEL.get(f.stem[7:])) else '') for f in files]


# ---------------------------------------------------------------- their answers

def seconds(x):
    """'6:41' -> 401.0; None when it is no time."""
    m = LEAVES.search(str(x or ''))
    return None if not m else int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])


def check(doc, asked):
    """What is wrong with one answer, in words ([] = nothing)."""
    if not isinstance(doc, dict):
        return ['no answer yet (the helper writes it)' if doc is None else 'not a JSON object']
    bad, known = [], {x['id']: x for x in asked['things']}
    want = [i for i, x in known.items() if x['joke']]
    rows = [r for r in doc.get('things') or [] if isinstance(r, dict)]
    got = {str(r.get('id')): r for r in rows}
    if left := [i for i in want if i not in got]:
        bad.append(f'"things": no word for {", ".join(left)}')
    for i, r in got.items():
        if i not in known:
            bad.append(f'"things": {i} is not in the input')
        elif r.get('word') not in WORDS:
            bad.append(f'{i}: "word" is one of {", ".join(WORDS)}, not "{r.get("word")}"')
        elif len(str(r.get('why') or '').strip()) < 8:
            bad.append(f'{i}: "why" is missing: a few words')
        elif r['word'] in ('nothing', 'lost') and not str(r.get('instead') or '').strip():
            bad.append(f'{i}: "instead" is missing: what you would have wanted there, in at most five words ("nothing at all" is an answer)')
    if not [m for m in doc.get('minutes') or [] if isinstance(m, dict) and isinstance(m.get('stay'), bool)]:
        bad.append('"minutes": a row for each minute, with "stay": true or false')
    for w in doc.get('waits') or []:
        a, b = (seconds(w.get('from')), seconds(w.get('to'))) if isinstance(w, dict) else (None, None)
        if a is None or b is None or not 0 <= a < b <= asked['seconds'] + 2:
            bad.append(f'"waits": {w}: "from" and "to" are times of the video ("6:41", "6:53")')
    if not isinstance(doc.get('would_send'), bool):
        bad.append('"would_send": true or false')
    if not (str(doc.get('leave_at') or '').strip().lower().startswith('never') or seconds(doc.get('leave_at')) is not None):
        bad.append('"leave_at": a time, or "never"')
    return bad


def wrong(folder):
    """What is still missing or wrong in the answers of this folder ([] also when nobody was asked there)."""
    asked = load_json(Path(folder) / 'strangers-asked.json')
    return [f'viewer-{p}.json: {x}' for p, doc in (waiting(folder) or {}).items() for x in check(doc, asked)] if asked else []


def clean(doc, known):
    """An answer as it is kept: only what is asked for, no number of its own."""
    s = lambda x, n=LONG: ' '.join(str(x or '').split())[:n]      # noqa: E731
    place = lambda x: {k: s(x.get(k)) for k in ('at', 'what', 'why') if x.get(k)} if isinstance(x, dict) else {}      # noqa: E731
    return {'things': {str(r['id']): {'word': r['word'], 'why': s(r.get('why')), **({'instead': ' '.join(s(r['instead']).split()[:SHORT])} if r.get('instead') else {})}
                       for r in doc['things'] if str(r.get('id')) in known},
            'disturbs': {str(r['id']): s(r.get('why')) for r in doc.get('disturbs') or [] if isinstance(r, dict) and str(r.get('id')) in known},
            'minutes': [{'minute': s(m.get('minute'), 20), 'stay': m.get('stay') is not False, 'why': s(m.get('why')), 'friend': s(m.get('friend'))} for m in doc['minutes'] if isinstance(m, dict)],
            'waits': [{'a': seconds(w['from']), 'b': seconds(w['to']), 'for': s(w.get('for'))} for w in doc.get('waits') or []],
            'leave_at': seconds(doc.get('leave_at')) if not str(doc.get('leave_at')).strip().lower().startswith('never') else None, 'would_send': doc['would_send'], 'story': s(doc.get('story')),
            'funniest': place(doc.get('funniest')), 'weakest': place(doc.get('weakest')),
            'changes': [{k: s(c.get(k)) for k in ('at', 'id', 'do', 'why') if c.get(k)} for c in (doc.get('changes') or [])[:MOST_CHANGES] if isinstance(c, dict)]}


def take(pdir, folder, rnd=None):
    """The answers of this folder as one look, kept in critic/strangers.json (the same round again: in its place). -> the look, or None when nobody was asked"""
    folder = Path(folder)
    asked = load_json(folder / 'strangers-asked.json')
    if not asked:
        return None
    known, rows = {x['id'] for x in asked['things']}, looks(pdir)
    old = next((r for r in rows if rnd is not None and r.get('round') == rnd), None)
    look = {'n': old['n'] if old else max([r['n'] for r in rows], default=0) + 1, 'round': rnd, **({'extra': True} if rnd is None else {}),
            'made': (old or {}).get('made') or datetime.datetime.now().isoformat(timespec='seconds'), 'built': asked.get('built'), 'seconds': asked['seconds'], **({'pieces': asked['pieces']} if asked.get('pieces') else {}), 'things': asked['things'],
            'answers': {p: clean(doc, known) for p, doc in waiting(folder).items()}}
    put(pdir, [r for r in rows if r is not old] + [look])
    return look


def habits(look):
    """["memes said \"smiled\" to 27 of 30 things: more a habit than an answer"]"""
    out = []
    for p, a in look['answers'].items():
        words = [x['word'] for x in a['things'].values()]
        if len(words) >= 10 and (most := Counter(words).most_common(1)[0])[1] >= SAME_WORD * len(words):
            out.append(f'{p} said "{most[0]}" to {most[1]} of {len(words)} things: more a habit than an answer')
    return out


# ---------------------------------------------------------------- outside the rounds

def watch_folder(pdir):
    return Path(pdir) / 'polish' / 'strangers'           # (not in polish/fun: a build clears what it did not make there)


def watch(pdir, again=False, say=print):
    """`fun <project> --watch`: they watch the video as it is now; the same command again takes what they said."""
    from . import critic, funscore
    pdir = Path(pdir)
    timeline, d = load_json(pdir / 'timeline.json') or {}, watch_folder(pdir)
    if not again and waiting(d):
        if bad := wrong(d):
            say('-> not taken yet: ' + '; '.join(bad[:12]) + '   (what is wrong goes back to the SAME helper)')
            return None
        look = take(pdir, d)
        (d / 'strangers-asked.json').unlink()
        say('\n'.join(funscore.report(pdir, look)))
        return look
    tiles = critic.make_tiles(pdir, timeline)
    critic.draw_tiles(pdir, timeline, tiles)
    files = write(pdir, timeline, d, tiles, critic.opening_tiles(pdir, timeline, tiles))
    say('\n'.join(start_line(files)))
    say(f'then this command again: python run.py fun {pdir.name} --watch')
    return files
