"""EK-053: the fun mark of a gaming video made to entertain: how much strangers laughed, added up by code.

    python run.py fun <project> --score                     the sums of the strangers' last look: both marks, what nobody laughed at, the three weakest places
    python run.py fun --score --videos <project> ...        a line for each of these videos (to set the weights once, by videos he liked and one he did not)
    python run.py fun <project> --said U4 refused --why "<his words>"     his own verdict on a joke or a clip of this video (or: liked)
    python run.py fun <project> --agree                     how often the strangers met a joke the way he did

The critic's mark (critic.score) says how clean the edit is: a bad cut, a black picture. It says nothing about fun, and on 1 Jan 2027 it gave 9.8 to a video its owner
found weak. So a video made to make people laugh has two marks, and both must reach "min_score". The strangers (strangers.py) give words, never a number: models asked for a
mark out of ten are mild and lie far from what people say, small answers that code adds up can be followed (docs/research.md, "Is it funny?").

The mark, 10 points in five parts (POINTS):
  jokes    every added joke is worth what the strangers did there (WORTH); their average: a weak one pulls it down. All points at FULL.
  often    how much of that there is in a minute, all points at OFTEN. Three good jokes in ten minutes are not a funny video.
  waiting  the seconds they waited for something to happen; no points left when that is WAIT_ALL of the video.
  staying  how much of the video they saw before they left.
  sending  how many of them would send it to a friend.
The numbers below are set once (docs/research.md says by which videos) and never turned until a video passes.
"""
import math
from pathlib import Path

from .common import die, fmt_ts, load_json, project_dir

WORTH = {'laughed': 1.0, 'smiled': 0.6, 'nothing': 0.0, 'lost': -0.3}       # (a joke nobody gets costs more than one nobody laughs at: it takes the viewer out of the video)
POINTS = {'jokes': 3.5, 'often': 2.0, 'waiting': 2.0, 'staying': 2.0, 'sending': 0.5}
FULL = 0.7                      # all points of the jokes when they are worth this on average: a bit more than a smile, every time
OFTEN = 2.0                     # all points for "often" at this much worth a minute: a real laugh every half minute
WAIT_ALL = 0.25                 # waited this much of the video: no points for it
WEAKEST, APART_S = 3, 8.0       # the places that are named, and how far from each other
CUT_OUT = 0.5         # less than this much of a place they named is left: it is cut out
PARTS = {'jokes': 'jokes', 'often': 'how often', 'waiting': 'no waiting', 'staying': 'staying', 'sending': 'sending it to a friend'}
NUMBER = {1: 'one stranger', 2: 'two strangers', 3: 'three strangers'}


def _tenth(x):
    """Rounded down to a tenth, as the critic's."""
    return math.floor(round(x * 10, 6)) / 10


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def met(look):
    """Each added joke and how the strangers met it: [{**the thing, 'words': {who: word}, 'worth', 'bad' (most of them: nothing or lost), 'why', 'instead'}]."""
    out = []
    for x in look['things']:
        got = {p: a['things'][x['id']] for p, a in look['answers'].items() if x['id'] in a['things']}
        if not x['joke'] or not got:
            continue
        words = {p: g['word'] for p, g in got.items()}
        out.append({**x, 'words': words, 'worth': _mean(WORTH[w] for w in words.values()), 'bad': 2 * sum(w in ('nothing', 'lost') for w in words.values()) > len(words),
                    'why': [g['why'] for g in got.values() if g['word'] in ('nothing', 'lost')], 'instead': list(dict.fromkeys(g['instead'] for g in got.values() if g.get('instead')))})
    return out


def waits(look):
    """Where they waited, the same place once: [{'a', 'b', 'each' (seconds, averaged over all of them), 'for'}]"""
    rows, out = sorted((w for a in look['answers'].values() for w in a['waits']), key=lambda w: w['a']), []
    for w in rows:
        if out and w['a'] < out[-1]['b']:
            out[-1].update(b=max(out[-1]['b'], w['b']), sum=out[-1]['sum'] + w['b'] - w['a'])
            out[-1]['for'] = out[-1]['for'] or w['for']
        else:
            out.append({'a': w['a'], 'b': w['b'], 'sum': w['b'] - w['a'], 'for': w['for']})
    return [{'a': w['a'], 'b': w['b'], 'for': w['for'], 'each': w['sum'] / max(1, len(look['answers']))} for w in out]


def mark(look, worth=None, points=None, full=None, wait_all=None, often=None):
    """The fun mark of one look: {'total', 'parts': {part: points}, 'average' (of the jokes), 'counts': {word: how often}, 'jokes', 'waited' (seconds), 'send', 'of'}.
    What he asked for himself is not scored. The weights can be given, to try others on answers that are there."""
    worth, points, full, wait_all, often = worth or WORTH, points or POINTS, full or FULL, wait_all or WAIT_ALL, often or OFTEN
    people, total = list(look['answers'].values()), max(1.0, float(look['seconds']))
    rows = [x for x in met(look) if not x['his']]
    average = _mean(_mean(worth[w] for w in x['words'].values()) for x in rows)
    minute = average * len(rows) / (total / 60)
    if not rows:                                             # nothing was added: the minutes with something worth telling a friend take its place
        told = _mean(_mean(bool(m['friend']) for m in a['minutes']) for a in people)
        average, minute = told * full, told * often
    waited = sum(w['each'] for w in waits(look))
    part = {'jokes': min(1.0, max(0.0, average) / full), 'often': min(1.0, max(0.0, minute) / often), 'waiting': max(0.0, 1 - waited / total / wait_all),
            'staying': _mean(1.0 if a['leave_at'] is None else min(1.0, a['leave_at'] / total) for a in people), 'sending': _mean(float(a['would_send']) for a in people)}
    got = {k: points[k] * v for k, v in part.items()}
    words = [w for x in rows for w in x['words'].values()]
    return {'total': _tenth(10 * sum(got.values()) / sum(points.values())), 'parts': {k: round(v, 2) for k, v in got.items()}, 'average': round(average, 3), 'a_minute': round(minute, 2),
            'counts': {w: words.count(w) for w in WORTH}, 'jokes': len(rows), 'waited': round(waited, 1), 'send': sum(a['would_send'] for a in people), 'of': len(people)}


def to_go(look):
    """What most of them got nothing from, and what most of them found in the way: out, or something better in its place. The worst first."""
    bad = [x for x in met(look) if x['bad'] and not x['his']]
    n = len(look['answers'])
    for x in look['things']:
        said = [a['disturbs'][x['id']] for a in look['answers'].values() if x['id'] in a['disturbs']]
        if not x['joke'] and not x['his'] and 2 * len(said) > n:
            bad.append({**x, 'words': {}, 'worth': 0.0, 'bad': True, 'why': said, 'instead': [], 'disturbs': len(said)})
    return sorted(bad, key=lambda x: (x['worth'], x['t']))


def name_of(x):
    """A joke in a few words."""
    if x.get('text'):
        return f"\"{' '.join(str(x['text']).replace('|', ' ').split())[:60]}\""
    return ('the clip ' if x['kind'] in ('meme', 'flash') else f"the {x['kind']} ") + f"\"{str(x.get('item') or x['says']).replace('-', ' ')[:50]}\""


def how(x):
    """"memes: nothing, cheeky: lost, story: smiled" """
    if x.get('disturbs'):
        return f"in the way for {x['disturbs']} of them"
    return ', '.join(f'{p}: {w}' for p, w in x['words'].items())


def still(look, timeline, now):
    """They watched a version, and it may have been cut again since: a function that gives a place they named as it stands in the video now, None when it is cut out or
    something else stands there. now: the added things as they are, by id."""
    from .strangers import pieces
    was, have, said = look.get('pieces') or [], pieces(timeline), {x['id']: x['says'] for x in look['things']}
    same = was == have if was else abs(float(timeline.get('duration') or look['seconds']) - float(look['seconds'])) < 0.5

    def left(a, b):
        if same:
            return [(a, b)]
        rec = [(max(a, t) - t + r, min(b, t + n) - t + r) for t, r, n in was if min(b, t + n) > max(a, t)]
        return sorted((max(x, r) - r + t, min(y, r + n) - r + t) for x, y in rec for t, r, n in have if min(y, r + n) > max(x, r))

    def at(x):
        if x['id']:
            return {**x, 't': now[x['id']]['t']} if x['id'] in now and now[x['id']]['says'] == said.get(x['id']) else None
        a, b = (x['t'], x['b']) if x.get('b') else (max(0.0, x['t'] - 0.5), x['t'])
        got = left(a, b)
        part = sum(q - p for p, q in got) / max(0.01, b - a)
        if part < CUT_OUT:
            return None
        return x if same else {**x, 't': got[0][0] if x.get('b') else got[-1][1], 'lost': x['lost'] * part, **({'b': got[0][0] + part * (b - a)} if x.get('b') else {})}
    return at


def named(look):
    """Every place where the video loses some of its fun mark: [{'t', 'what', 'lost' (points), 'id'}], 'b' for a stretch they waited in."""
    n, total, rows = len(look['answers']), max(1.0, float(look['seconds'])), [x for x in met(look) if not x['his']]
    out = [{'t': x['t'], 'id': x['id'], 'lost': POINTS['jokes'] * max(0.0, 1 - x['worth']) / (FULL * len(rows)),
            'what': f"{name_of(x)}: {'nobody laughed' if x['worth'] <= 0 else 'hardly anybody laughed'}" + (f" ({x['why'][0].rstrip('.')})" if x['why'] else '')} for x in rows if x['bad']]
    out += [{'t': w['a'], 'b': w['b'], 'id': None, 'lost': POINTS['waiting'] * w['each'] / total / WAIT_ALL,
             'what': 'waiting' + (f" ({w['for'].rstrip('.')})" if w['for'] else '')} for w in waits(look)]
    return out + [{'t': a['leave_at'], 'id': None, 'lost': POINTS['staying'] * (1 - min(1.0, a['leave_at'] / total)) / n, 'what': 'one of them would leave here'}
                  for a in look['answers'].values() if a['leave_at'] is not None]


def places(look, most=WEAKEST, at=None):
    """Where the video loses most of its fun mark, the worst first and some seconds apart from each other. at: `still`, for a video that was changed since."""
    got = []
    for x in sorted((y for x in named(look) if (y := at(x) if at else x)), key=lambda x: -x['lost']):
        if len(got) < most and all(abs(x['t'] - y['t']) >= APART_S for y in got):
            b = x.pop('b', None)
            got.append({**x, 'lost': round(x['lost'], 2), 'what': (f"{b - x['t']:.0f} seconds of " if b else '') + x['what']})
    return got


# ---------------------------------------------------------------- for the critic's rounds, the report and the pages

def line(m):
    """"7.1 / 10 (jokes 3.1 of 5, no waiting 1.2 of 2, ...)" """
    parts = m['parts']
    return f"{m['total']:.1f} / 10 (" + ', '.join(f'{PARTS[k]} {parts[k]:.1f} of {POINTS[k]:g}' for k in POINTS) + ')'


def of(pdir):
    """The fun mark of a video as everything else tells it, or None (nobody watched, another kind of video, or switched off):
    {'total', 'min', 'under', 'parts', 'line', 'people', 'places', 'to_go', 'look' (which one), 'again' (may they look once more), 'changed' (ids that are different since),
    'since' (how many of the places they named are cut out or changed since, and how many they named)}"""
    from . import critic, strangers
    timeline, look = load_json(Path(pdir) / 'timeline.json', {}) or {}, strangers.last(pdir)
    if not look or not strangers.counts(pdir, timeline):
        return None
    least, m = critic.rounds_cfg(pdir)[0], mark(look)
    now = {x['id']: x for x in strangers.things(pdir, timeline)} if timeline.get('fps') else {}
    at = still(look, timeline, now)
    return {**m, 'min': least, 'under': m['total'] < least - 1e-9, 'line': line(m), 'people': NUMBER.get(m['of'], f"{m['of']} strangers"), 'places': places(look, at=at), 'to_go': to_go(look), 'look': look['n'],
            'round': look.get('round'), 'again': strangers.seen(pdir) < critic.looks(pdir), 'changed': [x['id'] for x in look['things'] if (now.get(x['id']) or {}).get('says') != x['says']],
            'since': [sum(at(x) is None for x in named(look)), len(named(look))]}


def finished(pdir, t):
    """A clean second as the finished video shows it ("6:32")."""
    from .timeline import later
    return fmt_ts(later(load_json(Path(pdir) / 'timeline.json', {}) or {}, t)).split('.')[0]


def both(fun, clean=None):
    """"clean edit 9.8, fun 7.1" ('' without a fun mark). clean: the critic's mark."""
    return '' if not fun else (f'clean edit {clean:.1f}, ' if clean is not None else '') + f"fun {fun['total']:.1f}"


def since(fun):
    """"That mark is older than the last changes: 12 of the 19 places they named are cut out or changed since" ('' when nothing is)"""
    gone, of_all = fun['since']
    return f'That mark is older than the last changes: {gone} of the {of_all} places they named are cut out or changed since. "Let strangers watch it again" gives a new one' if gone else ''


def weakest_lines(pdir, fun=None):
    """The three weakest places that are still there, in the finished video's time; [] when the mark is reached."""
    fun = fun if fun is not None else of(pdir)
    return [f"{finished(pdir, x['t'])}: {x['what']}" for x in fun['places']] if fun and fun['under'] else []


def report(pdir, look, fun=None):
    """The look for Claude: the sums, what has to go, and where it loses most."""
    from . import strangers
    fun = fun or of(pdir) or {}
    m, gone = mark(look), set(fun.get('changed') or [])
    out = [f'-> FUN {line(m)}', f"   {NUMBER.get(m['of'], m['of'])}, {m['jokes']} jokes: " + ', '.join(f'{n} x {w}' for w, n in m['counts'].items() if n)
           + f"; waited {m['waited']:.0f} s each; {m['send']} of {m['of']} would send it to a friend"]
    if bad := to_go(look):
        out.append('   OUT, OR SOMETHING BETTER IN ITS PLACE (most of them got nothing from it):')
        out += [f"   {x['id']:<4} {fmt_ts(x['t'])}  {name_of(x)}  {how(x)}" + (f"  -> wanted instead: {' / '.join(x['instead'])}" if x['instead'] else '')
                + ('  (changed since they watched)' if x['id'] in gone else '') for x in bad]
    out.append('   WHERE IT LOSES MOST: ' + ('; '.join(f"{fmt_ts(x['t'])} {x['what']} (-{x['lost']:.1f})" for x in places(look)) or 'nowhere much'))
    for p, a in look['answers'].items():
        out.append(f'   {p}: ' + (f"leaves at {fmt_ts(a['leave_at'])}" if a['leave_at'] is not None else 'stays to the end')
                   + ''.join(f"; the {k}: {a[k].get('at', '')} {a[k].get('what', '')}".rstrip() for k in ('funniest', 'weakest') if a[k]))
        out += ['      ' + ' '.join(x for x in (c.get('at'), c.get('id')) if x) + f": {c.get('do', '')}" + (f" ({c['why']})" if c.get('why') else '') for c in a['changes']]
    return out + [f'   ! {h}' for h in strangers.habits(look)]


# ---------------------------------------------------------------- his own verdict, and do they agree with him?

def said_by_him(pdir, i, liked, why):
    """He praised or refused one joke or clip of this video: kept with his words beside the others (fun --loved). -> its row"""
    from . import funjokes, strangers
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json', {}) or {}
    x = next((x for x in strangers.things(pdir, timeline) if x['id'].lower() == str(i).lower()), None) or die(f'no {i} in this video (python run.py fun {pdir.name})')
    clip = {} if x['text'] else {'clip': x['item'] or x['kind'], 'tag': x['tag']}
    return funjokes.keep(x['text'] or str(x['item'] or x['says']).replace('-', ' '), liked, why, moment=f"he said: \"{x['heard']}\"" if x['heard'] else '', kind=x['kind'], design=x['design'],
                         project=pdir.name, joke=x['id'], at=finished(pdir, x['t']), by='his look at the video', **clip)


def same_joke(row, x, project):
    """Is this row of his list about this thing of this video? The same place of the same video, or the same words again (a later version of the video, a copy); a clip
    counts only at the same moment: it is never the clip alone that was wrong."""
    from .funjokes import alike, norm
    if x['text']:
        return not row.get('clip') and norm(row['text']) == norm(x['text'])
    if not row.get('clip') or row['clip'] != (x['item'] or x['kind']):
        return False
    return row.get('project') == project and str(row.get('joke')) == x['id'] or alike(row.get('moment'), f"he said: \"{x['heard']}\"") > 0.7


def agree(pdir, look=None):
    """[{'row': his verdict, 'x': the joke and how they met it, 'same': do they agree}] for this video."""
    from . import funjokes, strangers
    look = look or strangers.last(pdir)
    rows, out = [r for r in funjokes.loved() if r['liked'] is not None], []
    for x in met(look) if look else ():
        if row := next((r for r in reversed(rows) if same_joke(r, x, Path(pdir).name)), None):
            good = 2 * sum(w in ('laughed', 'smiled') for w in x['words'].values()) > len(x['words'])
            out.append({'row': row, 'x': x, 'same': good if row['liked'] else x['bad'] or x['worth'] <= 0.3})
    return out


def agree_lines(pdir, rows=None):
    rows = agree(pdir) if rows is None else rows
    if not rows:
        return ['-> nothing to compare: no joke of this video that he praised or refused and the strangers saw (his words: python run.py fun <project> --said U4 refused --why "...")']
    return [f"-> the strangers agreed with him on {sum(r['same'] for r in rows)} of {len(rows)}"] + \
        [f"   {'=' if r['same'] else '!'} {r['x']['id']} {fmt_ts(r['x']['t'])} {name_of(r['x'])}: he {'liked' if r['row']['liked'] else 'refused'} it, they: {how(r['x'])}" for r in rows]


def told_agreement(pdir):
    """One line for the report, '' when there is nothing to compare."""
    rows = agree(pdir)
    return f"On the jokes of this video you spoke about, the strangers agreed with you on {sum(r['same'] for r in rows)} of {len(rows)}" if rows else ''


def command(a):
    """`run.py fun <project> --watch | --score | --agree | --said U4 refused --why ...`, and --score --videos ..."""
    from . import critic, strangers

    def say(x):
        print(x, flush=True)
    if a.score and a.videos:
        for name in a.videos:
            look = strangers.last(project_dir(name))
            m = mark(look) if look else None
            say(f'{name:<40} ' + (f"{line(m)}  average {m['average']:.2f} of {m['jokes']} jokes, waited {m['waited']:.0f} s of {look['seconds']:.0f}, {m['send']} of {m['of']} send it" if m
                                  else 'nobody watched it yet (--watch)'))
        return
    pdir = project_dir(a.project or die('which video? python run.py fun <project> --score'))
    if a.watch:
        strangers.watch(pdir, a.again, say)
    elif a.said:
        liked = {'liked': True, 'refused': False}.get(a.said[1].lower())
        if liked is None or not a.why:
            die('--said U4 refused --why "<his own words>" (or: liked)')
        r = said_by_him(pdir, a.said[0], liked, a.why)
        say(f"-> kept: {r['id']} \"{r['text']}\", {'liked' if liked else 'refused'}" if r else '-> it was taken out before: not kept again')
    elif a.agree:
        say('\n'.join(agree_lines(pdir)))
    else:
        look, rnd = strangers.last(pdir), critic.current_round(pdir)
        if rnd and strangers.alone(pdir) and strangers.waiting(critic.cdir(pdir, rnd)):       # (no critic in this video, only the strangers: nobody else takes their answers)
            if bad := strangers.wrong(critic.cdir(pdir, rnd)):
                die('not taken yet: ' + '; '.join(bad[:12]))
            look = strangers.take(pdir, critic.cdir(pdir, rnd), rnd)
        if not look:
            die(f'nobody watched it yet: python run.py fun {pdir.name} --watch')
        fun, clean = of(pdir), critic.owner_score(pdir)
        say('-> ' + (both(fun, clean and clean['total']) or 'fun ' + line(mark(look)) + ' (it does not count here: another kind of video, or settings "fun_score": false)'))
        say('\n'.join(report(pdir, look, fun)))
