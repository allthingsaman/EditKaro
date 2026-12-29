"""EK-051 Good gameplay counts too, even when he says nothing.

The scenes of a stream were rated by what he says. A fight won without a hit, a guard who falls without a sound or a narrow escape
in which he only plays looked empty to the helper that reads them, and nobody told him it was left out. Now (streamscan.py, stream.py):

  1. `stretches`   where the game is played and he says little or nothing (menus, break screens, the game's own film scenes, dark and
                   still pictures left out as well as code can tell). There the helper gets a picture every 4 seconds instead of 12.
  2. the reader    gives every scene a second number: is it good to watch for somebody who loves games, without a word? The better of
                   the two counts. It names the best seconds ("show"): they count as playing time and stay in the tight cut.
  3. the story     decides. A 4 or 5 is a reason to look, never a ticket: the chooser says what such a scene does in this story ("does"),
                   or why it stays out ("left_out").
  4. `flow`        on autopilot, when a scene came in for its gameplay: one fresh look by somebody who doesn't know why (the helper
                   editkaro-video-judge, JOB: FLOW). It reads the video with these scenes and without them; one that breaks the story goes.

It points and never forces: no number of such scenes, and a video without one is fine. Only for a stream's video that is made to
entertain. The way back: settings "gaming_gameplay": false (the helpers' inputs and every sum are those of before, letter by letter).
"""
import collections
import hashlib
import json

import numpy as np

from .common import die, imread, load_json, own_clock, save_json, settings

QUIET_S = 12.0        # he plays and says little for at least this many seconds together ...
GAP_S = 2.0           # ... a shout in between doesn't end it
MOSTLY = 0.6          # ... and this much of the stretch at least is without words
CLOSE_S = 4.0         # there a picture this often (streamscan.LOOK_S: every picture that is kept)
MORE = 0.6            # at most this many more pictures than before (with the lines: a stream costs about a third more to read)
LOUD_PCT = 75         # louder than this share of the stream: the game is loud
DARK = 16.0           # a picture darker than this shows nothing
MENU_WORDS = 25       # so many words on a calm picture: a menu, a map, a list
FILM_LINES = 0.6      # the game's characters speak on this share of the pictures around: its own film scene
TASK_LOOKS = 4        # a line seen this often is a task on the screen, nobody speaks it
BAR, BAR_DARK = 0.07, 12.0    # black bars above and below, this high and this dark: a film scene too
GOOD = 4              # from here on gameplay is worth a look by itself
MESSAGE_MOST = 4      # so many left out are named in the message, the others are counted


def on(project):
    from .stream import entertains
    from .streamscan import seen
    return settings().get('gaming_gameplay', True) is not False and entertains(project) and seen(project)


# ---------------------------------------------------------------- 1. where he plays and says little

def bars(pdir, project):
    """The seconds whose picture has black bars above and below (stream/bars.json, once a stream; a few seconds)."""
    from .gamecam import webcam
    from .streamscan import LOOK_S, _key, folder
    f, key = folder(pdir) / 'bars.json', _key(project)
    old = load_json(f, {}) or {}
    if old.get('key') == key:
        return old['at']
    cam, out = webcam(project), []
    for p in sorted((folder(pdir) / 'pics').glob('B*.jpg')):
        img = imread(p)
        if img is None:
            continue
        g = img[::4, ::4].mean(axis=2)
        h, w = g.shape
        free = np.ones((h, w), bool)
        if cam:
            kx, ky = w / project['width'], h / project['height']
            free[max(0, int(cam['y'] * ky) - 1):int((cam['y'] + cam['h']) * ky) + 2, max(0, int(cam['x'] * kx) - 1):int((cam['x'] + cam['w']) * kx) + 2] = False
        n = max(1, int(h * BAR))
        edges = [np.percentile(g[s][free[s]], 95) if free[s].sum() > 20 else 0.0 for s in (slice(0, n), slice(h - n, h))]
        if max(edges) < BAR_DARK and g[int(h * .2):int(h * .8)].mean() > DARK:
            out.append(round((int(p.stem[1:]) - 1) * LOOK_S, 1))
    if folder(pdir).is_dir():
        save_json(f, {'key': key, 'at': out})
    return out


def played(arrays, look, bars_at, n):
    """For every second: does it look like the game being played (no film scene, no menu, not dark, not standing still)?"""
    from .streamscan import LOOK_S, STILL, _seconds

    def fitted(x):
        x = np.nan_to_num(_seconds(x))[:n]
        return np.pad(x, (0, n - len(x)))
    change, bright = fitted(arrays['change']), fitted(arrays['bright'])
    calm = np.array([np.median(change[max(0, i - 5):i + 6]) for i in range(n)]) if n else np.zeros(0)
    out = (calm >= STILL) & (bright >= DARK)
    text = look.get('text') or []
    often = collections.Counter(ln.lower()[:40] for _, x in text for ln in {*(x.get('sub') or [])})
    spoken = np.zeros(int(n // LOOK_S) + 2)
    for t, x in text:
        i = min(n - 1, int(t))
        if any(often[ln.lower()[:40]] < TASK_LOOKS for ln in x.get('sub') or []):
            spoken[min(len(spoken) - 1, int(t // LOOK_S))] = 1
        if x.get('n', 0) >= MENU_WORDS and calm[i] < 8.0:
            out[max(0, i - 2):i + 3] = False
    for k in np.flatnonzero(spoken):
        for j in range(max(0, k - 4), k + 5):
            if spoken[max(0, j - 4):j + 5].mean() >= FILM_LINES:
                out[int(j * LOOK_S):int((j + 1) * LOOK_S)] = False
    for t in bars_at:
        out[max(0, int(t) - 3):int(t) + 4] = False
    return out


def stretches(arrays, look, words, gone, total, laughs=(), unheard=(), bars_at=()):
    """[{'a', 'b', 'loud': the game is loud in it, 'lively': 0 to 1}] in time order: he plays, and says little or nothing."""
    n = int(total)
    if n < QUIET_S or not np.isfinite(arrays['change']).any():
        return []
    live, talk = np.ones(n, bool), np.zeros(n, bool)
    for a, b in gone:
        live[int(a):int(b) + 1] = False
    for w in words:
        talk[max(0, int(w['s'])):int(w['e']) + 1] = True
    for a, b, *_ in (*laughs, *unheard):                    # (a laugh is his too, and so is speech nobody could write down)
        talk[max(0, int(a)):int(b) + 1] = True
    fine = live & ~talk & played(arrays, look, bars_at, n)
    loud = np.asarray((look.get('loud') or [])[:n], np.float32)
    loud = np.pad(loud, (0, n - len(loud)), constant_values=-90.0)
    from .streamscan import _seconds
    change = np.nan_to_num(_seconds(arrays['change']))[:n]
    change = np.pad(change, (0, n - len(change)))
    high = np.percentile(loud[live], LOUD_PCT) if live.any() else 0.0
    rows = []
    for t in np.flatnonzero(fine):
        if rows and t - rows[-1][1] <= GAP_S:
            rows[-1][1:] = int(t) + 1, rows[-1][2] + 1
        else:
            rows.append([int(t), int(t) + 1, 1])

    def rank(x, v):
        return float((x[live] < v).mean())
    return [{'a': float(a), 'b': float(b), 'loud': bool((loud[a:b] > high).mean() >= MOSTLY),
             'lively': round((rank(change, np.median(change[a:b])) + rank(loud, np.median(loud[a:b]))) / 2, 3)}
            for a, b, k in rows if k >= QUIET_S and k / (b - a) >= MOSTLY]


def closer(play, seconds, every):
    """[(from, to)] of the stretches that get a picture every CLOSE_S: the liveliest first, at most MORE more pictures than a stream of so
    many seconds has with one `every` seconds. The others stay as they are: their mark is in the lines all the same."""
    left, out = seconds / every * MORE, []
    for s in sorted(play, key=lambda s: -s['lively']):
        more = (s['b'] - s['a']) * (1 / CLOSE_S - 1 / every)
        if more <= left:
            out.append((s['a'], s['b']))
            left -= more
    return sorted(out)


def _note(s, seconds):
    return f'he plays and says little for {seconds:.0f} s' + (', the game is loud' if s['loud'] else '')


def marks(play):
    return [(s['a'], _note(s, s['b'] - s['a'])) for s in play]


def begun(play, a):
    """The mark of a stretch that began before a part does and goes on in it."""
    return [(a, _note(s, s['b'] - a)) for s in play if s['a'] < a and s['b'] - a >= QUIET_S]


# ---------------------------------------------------------------- 2. what the reader says of it

def rated(x, s, e, seconds_of):
    """({'gameplay', 'show'} of one scene of a helper, problems)."""
    n, bad, show = x.get('gameplay'), [], []
    if x.get('kind') == 'nothing' and n is None:
        return {}, []
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 5:
        return {}, ['"gameplay" is a whole number, 1 to 5: how good it is to watch without a word']
    if x.get('kind') == 'nothing' and n >= GOOD:
        bad.append(f'kind "nothing" with gameplay {n}: give it the kind it has')
    for r in x.get('show') or []:
        q = [seconds_of(v) for v in r[:2]] if isinstance(r, list) and len(r) >= 3 and str(r[2]).strip() else [None, None]
        if None in q or not s - 1 <= q[0] < q[1] <= e + 1:
            bad.append(f'"show" {r} is not [from, to, "what one sees there"] inside the scene')
        else:
            show.append([max(s, q[0]), min(e, q[1]), str(r[2]).strip().rstrip('.')])
    return {'gameplay': n, 'show': sorted(show) if n >= 3 else []}, bad


def without(spans, holes):
    """The spans [[a, b, ...]] with the holes [(x, y)] taken out of them."""
    out = []
    for a, b, *more in spans:
        for x, y in sorted((h[0], h[1]) for h in holes):
            if y <= a or x >= b:
                continue
            if x - a > 1.0:
                out.append([a, x, *more])
            a = y
        if b - a > 1.0:
            out.append([a, b, *more])
    return out


def by_words(r):
    """What a scene is worth for what is said and what happens to him (its only number when gameplay wasn't rated)."""
    return r.get('by_words', r['strength'])


def for_it(r):
    """Is the gameplay the reason to look at this scene?"""
    return r.get('gameplay', 0) >= GOOD and by_words(r) < GOOD


def seen_line(r):
    """How a scene's gameplay stands in the inputs of those who choose; '' when there is nothing to say."""
    if r.get('gameplay', 0) < GOOD and not r.get('show'):
        return ''
    return f" GAMEPLAY {r['gameplay']}" + (f" (without it: {by_words(r)})" if by_words(r) < r['gameplay'] else '') + (
        ': ' + '; '.join(f'{what} ({own_clock(a)} to {own_clock(b)})' for a, b, what in r['show']) if r.get('show') else '') + '.'


# ---------------------------------------------------------------- 3. the choice

CHOOSE = ('GAMEPLAY: 4 or 5 in a line = somebody who loves games would enjoy it without a word. That is a reason to look at it, never a ticket: the story decides. Take it only for what it '
          'does in this story and say that in "does"; one that stays out gets its line in "left_out" (being in "spare" is not enough). A video without any is fine.')


def check(doc, by, ns, out, room=None):
    """What a choice doesn't say about its good gameplay. room: seconds the video could still be longer."""
    bad, told = [], {}
    from .stream import number_of
    for x in doc['scenes']:
        if isinstance(x, dict):
            told[number_of(x.get('id'))] = x
    for n, r in by.items():
        if r.get('gameplay', 0) < GOOD or r['kind'] == 'nothing':
            continue
        if n in ns and for_it(r) and not str(told[n].get('does') or '').strip():
            bad.append(f'S{n} is in for its gameplay ({r["what"][:60]}): say what it does in this story, "does": "the escape: after it ...", or leave it out')
        if n not in ns and n not in out:
            bad.append(f'S{n} is good gameplay ({r["what"][:60]}) and is not in the video: say in "left_out" why the story does better without it, or take it for what it does in it'
                       + (f' (there is room: {own_clock(room)}; it plays {own_clock(r["secs"])})' if room and room >= r['secs'] else ''))
    return bad


def reason(doc, r):
    """Why a scene with good gameplay is not in the video, as he reads it."""
    from .stream import number_of
    said = next((str(x.get('why') or '').strip() for x in reversed(doc.get('left_out') or []) if isinstance(x, dict) and number_of(x.get('id')) == r['n']), '')
    return said.rstrip('.') or ('the video would be longer than you asked' if r.get('does') else '')


def lines(doc):
    """What he reads under the list of scenes: the good gameplay that stays out, and why."""
    left = [r for r in doc['rows'] if r.get('gameplay', 0) >= GOOD and not r['take']]
    return ['Good gameplay that stays out: ' + '; '.join(f"{r['n']}. {r['what']} ({own_clock(r['a'])}): {reason(doc, r) or 'no reason written down'}" for r in left) + '.'] if left else []


def message(doc):
    """One line for the message of a video made on autopilot: what came in for its gameplay, what stayed out, and why. '' = there was none."""
    came = [r for r in doc['rows'] if r['take'] and for_it(r)]
    left = [r for r in doc['rows'] if not r['take'] and r.get('gameplay', 0) >= GOOD]

    def named(rows, why):
        return '; '.join(f"\"{r['what']}\" ({own_clock(r['a'])}{': ' + w if (w := why(r)) else ''})" for r in rows)
    out = []
    if came:
        out.append('In for its gameplay: ' + named(came, lambda r: str(r.get('does') or '').rstrip('.')))
    if left:
        left.sort(key=lambda r: (-r['gameplay'], r['n']))
        out.append(('Good gameplay left out: ' if not came else 'Left out: ') + named(left[:MESSAGE_MOST], lambda r: reason(doc, r))
                   + (f' and {len(left) - MESSAGE_MOST} more' if len(left) > MESSAGE_MOST else ''))
    return '. '.join(out)


# ---------------------------------------------------------------- 4. on autopilot: does the story still flow?

def came_in(doc):
    return [r['n'] for r in doc.get('rows') or [] if r['take'] and for_it(r)]


def waits(pdir, project, doc):
    """Is a look at the flow still missing? Only on autopilot (else he reads the list himself), once a list, and only when a scene came in for its gameplay."""
    from . import autopilot
    return bool(doc.get('number', 1) == 1 and not doc.get('approved') and not doc.get('flow') and came_in(doc) and on(project) and autopilot.on(pdir))


def _about(doc):
    return hashlib.md5(json.dumps([[r['n'], r['secs']] for r in doc['rows'] if r['take']] + [doc.get('opening') or []], ensure_ascii=False).encode()).hexdigest()[:12]


def flow_input(w, doc, rows):
    """stream/flow-input.txt: the video as chosen and the same one without what came in for its gameplay, in mixed order, every scene in the
    reader's words. Nothing says which is which, or that gameplay is the question."""
    from .morevideos import idea_lines, told
    from .stream import entertains, folder
    mine = set(came_in(doc))
    versions = {'with': doc, 'without': {**doc, 'rows': [{**r, 'take': r['take'] and r['n'] not in mine} for r in doc['rows']],
                                         'opening': _opening(doc, mine)}}
    if sum(r['take'] for r in versions['without']['rows']) < 2:
        versions.pop('without')
    about = _about(doc)
    order = sorted(versions, reverse=int(about, 16) % 2 == 1)
    letters = dict(zip('AB', order))
    L = ['JOB: FLOW', (f'{len(order)} versions of one video' if len(order) > 1 else 'One video') + ' from a gaming live stream' + (', in no order' if len(order) > 1 else '') + '. "You" is the player. '
         + ('People would watch it to laugh.' if entertains(w.project) else 'People would watch it to see how it is done.'),
         'Each line: when it plays in the video, what happens, what somebody who watched the stream noted about it, and what is said there (written down by a machine: single words can be '
         'wrong, and some are the game\'s own characters).']
    places = {}
    for a, s in letters.items():
        L += ['', f"VERSION {a}: {doc['story']}", *idea_lines(w, versions[s], a, rows, places)]
    L += ['', f"WRITE: {told(w.pdir, 'flow.json')}"]
    (folder(w.pdir) / 'flow-input.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')
    save_json(folder(w.pdir) / 'flow-key.json', {'letters': letters, 'about': about, 'places': {p: n for n, x in places.items() for p in x}})
    return len('\n'.join(L)) // 4


def _opening(doc, gone):
    """The opening without the moments of scenes that go."""
    from .stream import seconds_of
    spans = [(r['a'], r['b']) for r in doc['rows'] if r['n'] in gone]
    return [x for x in doc.get('opening') or [] if not any(a - 3 <= (seconds_of(x['at']) or 0.0) <= b for a, b in spans)]


def check_flow(answer, key, mine):
    """What is wrong with flow.json."""
    if not isinstance(answer, dict) or not isinstance(answer.get('versions'), dict):
        return ['flow.json needs "versions": {"A": {"breaks": [...]}, ...}']
    bad, letters, named = [], key['letters'], {}
    for a in letters:
        v = answer['versions'].get(a)
        if not isinstance(v, dict) or not isinstance(v.get('breaks'), list):
            bad.append(f'"versions": {a} needs "breaks": a list (empty when nothing breaks)')
            continue
        for x in v['breaks']:
            at = str((x or {}).get('at') if isinstance(x, dict) else x).strip().upper()
            if at not in key['places'] or not at.startswith(a) or not str(x.get('why') or '').strip():
                bad.append(f'{a}: {x} is not {{"at": "{a}3", "why": "..."}} with a scene of that version')
            else:
                named.setdefault(letters[a], set()).add(key['places'][at])
    if len(letters) > 1:
        rather = str(answer.get('rather') or '').strip().upper()
        if rather not in ('A', 'B', 'SAME'):
            bad.append('"rather" is A, B or same: which one would you watch')
        elif not bad and letters.get(rather) == 'without' and not named.get('with', set()) & set(mine):
            bad.append(f'you would rather watch {rather}: name the scene in the other version that breaks it')
    return bad


def flow(w, doc, rows, again):
    """The next step of the look at the flow, or its answer taken. again(gone) -> the list made without those scenes.
    -> (the list, lines for Claude, still waiting?)"""
    from .morevideos import told
    from .stream import folder, needs_of
    d, name, mine = folder(w.pdir), w.pdir.name, came_in(doc)
    key, answer = load_json(d / 'flow-key.json', {}) or {}, load_json(d / 'flow.json')
    if key.get('about') != _about(doc) or answer is None:
        if key.get('about') != _about(doc):
            (d / 'flow.json').unlink(missing_ok=True)
        tokens = flow_input(w, doc, rows)
        return doc, [f'-> {len(mine)} scene(s) came in for their gameplay. Before anything is cut: does the story still flow? One fresh editkaro-video-judge helper, '
                     f'with this and not one word more: "Input: {told(w.pdir, "flow-input.txt")}" (about {tokens} tokens), then  python run.py stream {name}'], True
    if bad := check_flow(answer, key, mine):
        for x in bad:
            print(f'PROBLEM {x}')
        die('mend stream/flow.json (the helper that wrote it), then run this again')
    by, at = {r['n']: r for r in doc['rows']}, {v: k for k, v in key['letters'].items()}
    taken = [r['n'] for r in doc['rows'] if r['take']]

    def stumbles(version):
        found = (answer['versions'].get(at.get(version)) or {}).get('breaks') or []
        return {key['places'][str(x['at']).strip().upper()]: x for x in found}
    here, there = stumbles('with'), stumbles('without')
    rather = key['letters'].get(str(answer.get('rather') or '').strip().upper(), 'same')
    gone, kept, L = {}, {}, []

    def link(n, missing, with_it=''):                       # what stayed out just before scene n, when the look says that something is missing there
        out = [m for m in by if max([x for x in taken if x < n], default=0) < m < n and by[m]['strength'] >= 2][-3:]
        if missing and out:
            L.append('   not in the video before it: ' + '; '.join(f"{m}. {by[m]['what']} ({own_clock(by[m]['secs'])})" for m in out)
                     + f'. When one of them is that link, bring {"both" if with_it else "it"} in: python run.py stream {name} --take {out[0] if len(out) == 1 else "<its number>"}{with_it}')

    def words(x, k):
        return str(x.get(k) or '').strip().rstrip('.')
    for n in mine:
        after = next((m for m in taken if m > n and m not in mine), None)
        bridge = after in there and after not in here             # (without it the next scene comes from nowhere)
        why = str((here.get(n) or {}).get('why') or '').strip().rstrip('.')
        needed = [m for m in taken if m != n and n in needs_of(m, by) and n not in by[m].get('alone', ())]
        if n in here and not needed and (rather == 'without' or not bridge):
            gone[n] = why
            missing = words(here[n], 'missing')
            L.append(f"-> {n} goes out, it breaks the story: {why}" + (f'. What was missing: {missing}' if missing else ''))
            link(n, missing, f',{n}')
        else:
            kept[n] = 'without it the next scene would come from nowhere' if bridge else 'another scene needs it' if n in here else ''
            if n in here:
                L.append(f'NOTE {n} stays although the look stumbled over it ({why}): {kept[n]}')
    for n, x in here.items():
        if n not in mine:
            missing = words(x, 'missing')
            L.append(f"NOTE the look also stumbled over {n}, {by[n]['what']}: {words(x, 'why')}" + (f'. What was missing: {missing}' if missing else '') + ' (nothing is changed by itself)')
            link(n, missing)
    if gone:
        new = again(set(gone))
        opening = _opening(new, set(gone))
        if len(opening) < len(new.get('opening') or []):
            L.append('NOTE a moment of the opening was from a scene that went out and is gone too: is the opening still strong enough? (choice.json "opening")')
        doc = {**new, 'opening': opening, 'left_out': [*(new.get('left_out') or []), *({'id': f'S{n}', 'why': f'it broke the story: {why}'} for n, why in gone.items())]}
    doc = {**doc, 'flow': {'out': {str(n): why for n, why in gone.items()}, 'kept': {str(n): why for n, why in kept.items()}, 'also': {str(n): words(x, 'why') for n, x in here.items() if n not in mine}, 'rather': rather, 'why': str(answer.get('why') or '').strip()}}
    if not gone:
        L.append('-> the story flows with its gameplay: ' + (doc['flow']['why'] or 'nothing breaks'))
    return doc, L, False


def held(project):
    """[(from, to, what)] that stay in the tight cut of a video made from a stream (gamecut.py)."""
    if settings().get('gaming_gameplay', True) is False:
        return []
    return [(float(a), float(b), str(what)) for a, b, what in (project.get('stream') or {}).get('show') or []]

