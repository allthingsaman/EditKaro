"""The storyboard (0.7.0): choose a direction and an opening, then see the whole edit as stills before the long render.

    python run.py storyboard <project> --choices      the input for Claude's 3 directions and 3 openings
    python run.py storyboard <project> --check        checks storyboard/choices.json
    python run.py storyboard <project> --pick D2 O3   the owner's choice: project.json "direction", cut.json "opening"
                                                      (then `cut` again, and B-roll and polish as usual)
    python run.py storyboard <project>                the beats, a still per beat, storyboard/storyboard.html
    python run.py storyboard <project> --approve      the owner said "approved": render may start
    python run.py storyboard <project> --status
    python run.py storyboard <project> --first        2.1.0: the storyboard before B-roll, before any search
                                                      (storyboard/pre-broll-storyboard.html; firstboard.py)
    python run.py storyboard <project> [--first] --open      the page with a box at every beat and one Submit
                                                      (boardserver.py; it ends when he presses it)
    python run.py storyboard <project> [--first] --replies   his answers, one line each
    python run.py storyboard <project> --first --approve   his "go ahead": the researchers and the search may start
    python run.py storyboard <project> --name "Ramayana review"   the video's name on its storyboards

Directions are how the edit feels (tight and punchy, calm and personal, documentary ...): the B-roll and polish
planners read the chosen one before the style card's amounts. Openings: as recorded, start at a later line (the
warm-up before it is cut), or a cold open (a strong later line played first, and again in its place).

A beat is a moment where something changes on screen or in the sound: the opening, a section, a B-roll, a punch-in,
a pop-up, a sound effect, a missing picture, a dip, the outro (events within 1 s are one beat). Each still is drawn
from the raw video with the planned picture, zoom, text and logo on it (Pillow: no render).

`render` waits for the approval when the edit has B-roll or finishing touches. The way back: `render --anyway`
("just render it"), or settings.json "storyboard": false.
"""
import argparse
import datetime
import hashlib
import html
import json
import subprocess
from fractions import Fraction
from pathlib import Path

from .common import die, film_of, fmt_ts, load_json, project_dir, rate, save_json, settings
from . import autopilot
from .timeline import cold_open_parts

FIELDS = {'pace': ('tight', 'normal', 'loose'), 'zooms': ('none', 'few', 'card', 'more'),
          'text': ('none', 'few', 'card', 'more'), 'sfx': ('none', 'few', 'card', 'more'),
          'music': ('none', 'intro_outro', 'card', 'more'), 'broll': ('less', 'card', 'more')}
KINDS = ('as_recorded', 'start_at', 'cold_open')
START_S, START_LINES = 180.0, 40     # the input shows the first 3 minutes (at most 40 lines) ...
END_S, END_LINES = 60.0, 15          # ... the last minute ...
LIVELY_N = 20                        # ... and the 20 liveliest lines in between (cold-open candidates)
LOUD_DB = 3.0                        # a line this much louder than the video's middle line counts as lively
COLD_OPEN_S = (3.0, 40.0)            # a cold open is 3-40 s long (a longer video: hook_limit) ...
HOOK_SHARE, HOOK_MOST_S = 0.08, 90.0 # ... up to 8 % of the video, at most 90 s (the owner, 2026-12-22: "for longer
#                                      video the opening could be like for 1 minute"), in as many lines as it needs
COLD_OPEN_FROM_S = 15.0              # ... and comes from later than the first 15 s (else it is the start itself)
START_AT_MAX_S = 120.0               # opening on a later line cuts at most the first 2 minutes
BEAT_JOIN_S = 1.0                    # events within 1 s are one beat
STILL_W = 640


def sb_dir(pdir):
    d = Path(pdir) / 'storyboard'
    d.mkdir(exist_ok=True)
    return d


def _rows(pdir, timeline):
    from .polish import _lines
    return _lines(pdir, timeline)


# ---------------------------------------------------------------- the choices

def _energy(pdir, words, rows):
    """Each line's loudness in dB (the 16 kHz sound), or {} without it."""
    try:
        import numpy as np
        import soundfile as sf
        audio, sr = sf.read(str(Path(pdir) / 'audio16k.wav'), dtype='float32')
    except Exception:
        return {}
    out = {}
    for ln, ws, a, b in rows:
        x = audio[int(words[ws[0]]['s'] * sr):int(words[ws[-1]]['e'] * sr)]
        if len(x) > sr // 10:
            out[ln['n']] = 20 * float(np.log10(float(np.sqrt(np.mean(x.astype('float64') ** 2))) + 1e-9))
    return out


def choices_input(pdir, quiet=False):
    """storyboard/choices-input.txt: what Claude reads to offer 3 directions and 3 openings."""
    from .common import kind_line
    from .polish import card, card_lines
    from .studio import rules_line
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    words, rows = _rows(pdir, timeline)
    if not rows:
        die('no kept lines in the clean cut')
    total = float(timeline['duration'])
    db = _energy(pdir, words, rows)
    mid = sorted(db.values())[len(db) // 2] if db else 0.0
    laughs = (load_json(pdir / 'sounds.json', {}) or {}).get('laughter') or []

    def tags(ln, ws):
        out = []
        a, b = words[ws[0]]['s'], words[ws[-1]]['e']
        if any(e[0] < b and e[1] > a - 1.0 for e in laughs):
            out.append('laughter')
        if ln['n'] in db and db[ln['n']] - mid >= LOUD_DB:
            out.append(f"loud +{db[ln['n']] - mid:.0f} dB")
        if '?' in ' '.join(words[k]['w'] for k in ws):
            out.append('question')
        return out

    def row(r):
        ln, ws, a, b = r
        t = tags(ln, ws)
        return (f"L{ln['n']:<4} {fmt_ts(a)}-{fmt_ts(b)}" + (f" [{', '.join(t)}]" if t else '')
                + f"  \"{' '.join(words[k]['w'] for k in ws)}\"")

    start = [r for r in rows if r[2] < START_S][:START_LINES]
    end = [r for r in rows if r[3] > total - END_S and r not in start][-END_LINES:]
    middle = [r for r in rows if r not in start and r not in end]

    def score(r):
        ln, ws = r[0], r[1]
        t = tags(ln, ws)
        return (db.get(ln['n'], mid) - mid) + 6 * ('laughter' in t) + 2 * ('question' in t)
    lively = sorted(sorted(middle, key=score, reverse=True)[:LIVELY_N], key=lambda r: r[2])
    lively = [r for r in lively if score(r) > 1.5]
    c, niche = card(pdir)
    film = film_of(load_json(pdir / 'project.json', {}))
    L = [kind_line(pdir), card_lines(c, niche), f'RULES: {rules_line(pdir)}',
         f"FILM: {film.get('title') or '(none set)'}",
         f'LENGTH: {fmt_ts(total)} (the clean cut), {len(rows)} lines', '',
         f'THE START (the first {fmt_ts(START_S)}, at most {START_LINES} lines; clean time)']
    L += [row(r) for r in start]
    L += ['', f'LIVELY LINES IN BETWEEN (louder than usual, laughter, questions: cold-open candidates)']
    L += [row(r) for r in lively] or ['(none stood out)']
    L += ['', 'THE END (the last minute)']
    L += [row(r) for r in end]
    L += ['', 'WRITE: storyboard/choices.json (3 directions, 3 openings, one of them "as_recorded"; the storyboard '
          'skill has the format)']
    path = sb_dir(pdir) / 'choices-input.txt'
    path.write_text('\n'.join(L) + '\n', encoding='utf-8')
    if not quiet:
        print(f'-> {path}  ({len(start)} + {len(lively)} + {len(end)} lines)')
        print(f'next: Claude writes storyboard/choices.json, then  python run.py storyboard {pdir.name} --check')
    return path


def _line_info(pdir, timeline):
    """{line number: (first kept word, last kept word, clean start, clean end, every kept word)} and the words."""
    words, rows = _rows(pdir, timeline)
    return words, {ln['n']: (ws[0], ws[-1], a, b, ws) for ln, ws, a, b in rows}


def _num(line_id):
    try:
        return int(str(line_id).strip().lstrip('Ll'))
    except ValueError:
        return None


def hook_parts(o):
    """A cold open's lines in the order they play: its "parts", or the one stretch it is."""
    return o.get('parts') or [o]


def hook_limit(info):
    """The longest a cold open may be, in seconds: 40, and 8 % of a longer video, at most 90."""
    total = max([x[3] for x in info.values()] or [0.0])
    return min(HOOK_MOST_S, max(COLD_OPEN_S[1], HOOK_SHARE * total))


def hook_span(p, info, words=None):
    """(first word, last word, clean start, clean end) of one hook line; its "say" (the exact words to play, a piece of
    the line) narrows it down, among the words the cut keeps. -> None when they are not there in one piece."""
    from .common import norm_token
    a, b = _num(p.get('from')), _num(p.get('to', p.get('from')))
    k0, k1, t0, t1 = info[a][0], info[b][1], info[a][2], info[b][3]
    want = [t for t in (norm_token(x) for x in str(p.get('say') or '').split()) if t]
    if not want or words is None:
        return k0, k1, t0, t1
    kept = [k for n in sorted(info) if a <= n <= b
            for k in (info[n][4] if len(info[n]) > 4 else range(info[n][0], info[n][1] + 1))]
    ks = [k for k in kept if norm_token(words[k]['w'])]
    have = [norm_token(words[k]['w']) for k in ks]
    i = next((i for i in range(len(ks) - len(want) + 1) if have[i:i + len(want)] == want), None)
    n = len(want)
    if i is None:                                       # EK-033: written before a word of it was corrected
        from .fixword import as_heard
        old = as_heard(words, ks)
        j = next((j for j in range(len(old) - n + 1) if [t for _, t, _ in old[j:j + n]] == want), None)
        if j is None:
            return None
        i, last = ks.index(old[j][0]), ks.index(old[j + n - 1][2])
        n = last - i + 1

    def length(some):                                   # about how long these words play: long gaps between them are cut
        return sum(words[k]['e'] - words[k]['s'] for k in some) + \
            sum(min(0.4, max(0.0, words[y]['s'] - words[x]['e'])) for x, y in zip(some, some[1:]))
    t2 = min(t1, t0 + length(ks[:i + 1]) - (words[ks[i]]['e'] - words[ks[i]]['s']))
    return ks[i], ks[i + n - 1], t2, t2 + length(ks[i:i + n])


def check_opening(o, info, oid='opening', words=None):
    """One opening's problems (the storyboard's choices and the plan before the edit, 1.3.0)."""
    problems = []
    kind = o.get('kind')
    if kind not in KINDS:
        problems.append(f"{oid}: kind must be one of {', '.join(KINDS)}")
        return problems
    if not str(o.get('what') or '').strip():
        problems.append(f'{oid}: "what" is missing (plain words for the owner)')
    if kind == 'start_at':
        n = _num(o.get('line'))
        if n not in info:
            problems.append(f"{oid}: line {o.get('line')} is not in the clean cut")
        elif info[n][2] > START_AT_MAX_S:
            problems.append(f"{oid}: opening at {o.get('line')} would cut the first {fmt_ts(info[n][2])} "
                            f"(at most {fmt_ts(START_AT_MAX_S)})")
    elif kind == 'cold_open':
        total, parts, most, heard = 0.0, hook_parts(o), hook_limit(info), True
        if not isinstance(parts, list) or not all(isinstance(p, dict) for p in parts):
            return problems + [f'{oid}: "parts" is a list of {{"from": "L12", "to": "L12"}}, in the order they play']
        for p in parts:
            a, b = _num(p.get('from')), _num(p.get('to', p.get('from')))
            if a not in info or b not in info:
                problems.append(f"{oid}: lines {p.get('from')}-{p.get('to')} are not both in the clean cut")
                return problems
            if b < a:
                problems.append(f'{oid}: "to" comes before "from"')
                return problems
            span = hook_span(p, info, words)
            if span is None:
                problems.append(f"{oid}: L{a} doesn't say \"{p.get('say')}\" in one piece (copy its words as they are)")
                heard = False
                continue
            t0, t1 = span[2], span[3]
            if t0 < COLD_OPEN_FROM_S:
                problems.append(f'{oid}: a cold open comes from later in the video (this starts at {fmt_ts(t0)})')
            if len(parts) > 1 and t1 - t0 < 1.0:
                problems.append(f'{oid}: L{a} is {t1 - t0:.1f} s: a hook line needs a second at least')
            total += t1 - t0
        from .teaser import problems as look_problems
        problems += [f'{oid}: {p}' for p in look_problems(o.get('look'))]
        if heard and not COLD_OPEN_S[0] <= total <= most:
            problems.append(f'{oid}: the cold open is {total:.1f} s; it should be {COLD_OPEN_S[0]:.0f}-{most:.0f} s')
    return problems


def check_choices(pdir, quiet=False):
    """-> (choices, problems)."""
    ch = load_json(sb_dir(pdir) / 'choices.json')
    if not ch:
        die(f'no storyboard/choices.json yet: python run.py storyboard {pdir.name} --choices (then Claude writes it)')
    timeline = load_json(pdir / 'timeline.json')
    words, info = _line_info(pdir, timeline)
    problems = []
    dirs, ops = ch.get('directions') or [], ch.get('openings') or []
    if len(dirs) != 3:
        problems.append(f'3 directions, please (there are {len(dirs)})')
    if len(ops) != 3:
        problems.append(f'3 openings, please (there are {len(ops)})')
    for x, pre in [(d, 'D') for d in dirs] + [(o, 'O') for o in ops]:
        if not str(x.get('id', '')).startswith(pre):
            problems.append(f"{x.get('id')!r}: ids are {pre}1, {pre}2, {pre}3")
    if len({d.get('id') for d in dirs} | {o.get('id') for o in ops}) != len(dirs) + len(ops):
        problems.append('an id is used twice')
    for d in dirs:
        for f in ('name', 'what'):
            if not str(d.get(f) or '').strip():
                problems.append(f"{d.get('id')}: \"{f}\" is missing")
        for f, allowed in FIELDS.items():
            if d.get(f) is not None and d[f] not in allowed:
                problems.append(f"{d.get('id')}: {f} must be one of {', '.join(allowed)}")
    if ops and not any(o.get('kind') == 'as_recorded' for o in ops):
        problems.append('one opening must be "as_recorded" (the way back)')
    for o in ops:
        problems += check_opening(o, info, o.get('id'), words)
    rec = ch.get('recommend') or {}
    if rec and (rec.get('direction') not in {d.get('id') for d in dirs} or rec.get('opening') not in {o.get('id') for o in ops}):
        problems.append('"recommend" names a direction or opening that is not listed')
    if not quiet:
        for p in problems:
            print(f'PROBLEM {p}')
        if not problems:
            print('-> the choices are fine. Ask the owner (one question each, your recommendation first), then:')
            print(f'   python run.py storyboard {pdir.name} --pick D? O?')
    return ch, problems


def set_opening(pdir, o, words, info):
    """cut.json "opening" from a checked opening (the pick, and the approved plan, 1.3.0)."""
    cut = load_json(pdir / 'cut.json', {}) or {}
    was = cut.get('opening') or {}
    if o['kind'] == 'as_recorded':
        cut.pop('opening', None)
    elif o['kind'] == 'start_at':
        n = _num(o['line'])
        cut['opening'] = {'kind': 'start_at', 'line': f'L{n}', 'at': round(words[info[n][0]]['s'], 3), 'what': o['what']}
    else:
        hooks = []
        for p in hook_parts(o):
            a, b = _num(p['from']), _num(p.get('to', p['from']))
            k0, k1 = hook_span(p, info, words)[:2]
            hooks.append({'from': f'L{a}', 'to': f'L{b}', 'range': [round(words[k0]['s'], 3), round(words[k1]['e'], 3)]})
        cut['opening'] = {'kind': 'cold_open', 'from': hooks[0]['from'], 'to': hooks[0]['to'], 'what': o['what'],
                          'range': hooks[0]['range']}
        look = o.get('look') if o.get('look') is not None else was.get('look')
        if look is not None:                            # the opening's own look, else the one he already chose here
            cut['opening']['look'] = look
        if len(hooks) > 1:                              # as many hook lines as the opening needs, in this order
            cut['opening']['parts'] = hooks
    save_json(pdir / 'cut.json', cut)


def pick(pdir, d_id, o_id):
    ch, problems = check_choices(pdir, quiet=True)
    if problems:
        die('the choices have problems: python run.py storyboard ' + pdir.name + ' --check')
    d = next((x for x in ch['directions'] if x['id'] == d_id), None)
    o = next((x for x in ch['openings'] if x['id'] == o_id), None)
    if not d or not o:
        die(f'no direction {d_id} or opening {o_id} in storyboard/choices.json')
    timeline = load_json(pdir / 'timeline.json')
    words, info = _line_info(pdir, timeline)
    project = load_json(pdir / 'project.json', {}) or {}
    project['direction'] = {**d, 'picked': datetime.date.today().isoformat()}
    save_json(pdir / 'project.json', project)
    set_opening(pdir, o, words, info)
    print(f"-> direction {d_id}: {d['name']}; opening {o_id}: {o['what']}")
    print(f'next: python run.py cut {pdir.name}   (the opening is part of the cut), then B-roll and polish as usual')


# ---------------------------------------------------------------- the beats

def sig(timeline):
    """What the storyboard shows: the polish fingerprint (cut, B-roll, zooms, text, sound) and the cold open."""
    from .polish import polish_sig
    extra = json.dumps({**({'two': timeline['together']} if timeline.get('together') else {}), 'co': timeline.get('cold_open'), 'mk': [(m.get('id'), m.get('frame')) for m in timeline['markers']
                                                               if m.get('by') == 'broll']}, sort_keys=True)
    return hashlib.md5((polish_sig(timeline) + extra).encode()).hexdigest()[:16]


def seen_or_said(p):
    """A part of the opening in words: what is seen in it (EK-052), else what is said."""
    return p['seen'][:120] + (f", \"{p['say'][:90]}\"" if p.get('say') else '') if p.get('seen') else f"\"{p['say'][:90]}\""


def events(pdir, timeline):
    """[(clean seconds, text, ids)] of everything that changes on screen or in the sound."""
    fps = rate(timeline['fps'])

    def sec(f):
        return float(Fraction(f) / fps)
    out = []
    co = timeline.get('cold_open')
    op = (load_json(pdir / 'cut.json', {}) or {}).get('opening') or {}
    if co:
        hooks = cold_open_parts(co)
        for k, p in enumerate(hooks):                   # several hook lines: a beat each, in the order they play
            what = f"{p['lines'][0]}-{p['lines'][1]} ({fmt_ts(p['t0'])})" + (
                ', black and white' if (co.get('look') or {}).get('style') == 'bw' else '') + (
                f", \"{co['look']['label']}\" at the top" if (co.get('look') or {}).get('label') else '') + (
                ', the words on screen' if any(d['part'] == k for d in co.get('drawn') or []) else '')
            if len(hooks) == 1:
                out.append((0.0, f"Cold open: {what} plays first, {seen_or_said(p)}; then the video from the start",
                            ['cold_open']))
            else:
                out.append((0.0, f"Cold open, line {k + 1} of {len(hooks)}: {what}, {seen_or_said(p)}",
                            ['cold_open', f'hook_{k + 1}']))
        if co.get('break'):                             # 2.1.0: the TV break between them, a beat of its own
            out.append((0.0, 'The TV break: ' + ('your own clip' if co['break'].get('yours') else 'colour bars with a beep')
                        + f" ({float(co['break'].get('duration') or 1.0):.1f} s), then the video from the start",
                        ['tv_break']))
        out.append((0.0, 'The video from the start', ['opening']))
    elif op.get('kind') == 'start_at':
        out.append((0.0, f"Opens at {op.get('line')} (the warm-up before it is cut)", ['opening']))
    else:
        out.append((0.0, 'Opens as recorded', ['opening']))
    pol = load_json(pdir / 'polish.json', {}) or {}
    if pol.get('sections'):
        words, info = _line_info(pdir, timeline)
        for s in pol['sections']:
            n = _num(s.get('from'))
            if n in info:
                out.append((info[n][2], f"Part: {s.get('name') or ''}" + (f", music: {s['music']}" if s.get('music') else ''),
                            []))
    sfx_why = {x.get('id'): x.get('why') for x in pol.get('sfx') or []}
    plan_items = {it.get('id'): it for it in (load_json(pdir / 'plan.json', {}) or {}).get('items', [])}
    rings_seen = set()
    from . import gameviews, maps, proof                # EK-028: the views of a gaming video, in rows of their own
    gaming = gameviews.on(timeline)
    out += gameviews.events(pdir, timeline) if gaming else []
    from . import twoviews                              # EK-029: which of two recordings is seen
    out += twoviews.events(timeline)
    from . import voiceonly                             # EK-032: only his voice: a red card, with a box, where no picture is
    out += voiceonly.hole_events(timeline)
    for it in gameviews.broll_tracks(timeline).get('V2') or []:
        if it.get('fill'):                              # (what closes a gap: a detail or a card is said, the rest is not)
            out += voiceonly.fill_event(it, sec(it['rec_f']), sec(it['len_f']))
            continue
        said = proof.beat_words(pdir, it, plan_items.get(it.get('plan'))) or maps.beat_words(pdir, it, plan_items.get(it.get('plan')))
        if said:                                        # EK-025: a proof card, or the page that proves a fact; EK-032: a map
            out.append((sec(it['rec_f']), said, [it.get('plan')]))
            continue
        if it.get('ring') and it.get('sketch'):         # 2.1.0: a ring or a pile of photos to find: one line
            if it['ring'] in rings_seen:
                continue
            rings_seen.add(it['ring'])
            from .firstboard import say_ring
            group = [plan_items.get(v.get('plan')) or {'id': v.get('plan')} for v in timeline['tracks']['V2']
                     if v.get('ring') == it['ring']]
            out.append((sec(it['rec_f']), 'To find: ' + say_ring(group)[0],
                        [v.get('id') for v in group if v.get('id')]))
            continue
        if it.get('sketch'):                            # 2.1.0: a planned picture, not searched yet
            p = plan_items.get(it.get('plan')) or {}
            where = ('in a box beside you' if it.get('layout') == 'side' else
                     f"small, in the {str(p.get('corner') or 'top-right').replace('-', ' ')} corner"
                     if it.get('layout') == 'corner' else 'over your face' if p.get('type') == 'face_cover'
                     else 'full screen')
            out.append((sec(it['rec_f']), f"To find: {p.get('what') or it.get('label')} ({where}, "
                                          f"{sec(it['len_f']):.1f} s; {it.get('plan')})", [it.get('plan')]))
            continue
        where = ('as a band, your face visible' if (it.get('box') or {}).get('band') else
                 'in a box beside you' if it.get('layout') == 'side' else
                 f"small, {(it.get('box') or {}).get('corner', 'in a corner')}, your face visible"
                 if it.get('layout') == 'corner' else
                 'one more photo in the pile, until it covers the screen' if (it.get('box') or {}).get('pile') else
                 'one more photo in the wall, until it covers the screen' if (it.get('box') or {}).get('cover') else
                 'small, one more photo in the ring around your face' if it.get('layout') == 'ring' else 'full screen')
        if it.get('old'):                               # EK-032: when the picture was made, and where it is kept
            from .oldsources import seen_words
            where += '; ' + seen_words(it['old'], it['old'].get('note'))
        out.append((sec(it['rec_f']), f"B-roll {it.get('label') or it.get('plan')} ({where}, {sec(it['len_f']):.1f} s)",
                    [it.get('plan')]))
    for z in timeline.get('zooms') or []:
        if z.get('kind') == 'jump':
            continue
        out.append((sec(z['f0']), f"{'The game closer:' if z.get('game') else 'Punch-in to'} {z['scale'] * 100:.0f} %" + (f" ({z['why']})" if z.get('why') else ''),
                    [f"Z{z['beat']}" if z.get('beat') is not None else 'zoom']))
    for it in timeline['tracks'].get('V3') or []:
        out.append((sec(it['rec_f']), f"Text {it.get('id')}: \"{it.get('text')}\"", [it.get('id')]))
    eff = {x.get('id'): x for x in pol.get('effects') or []}
    for it in timeline['tracks'].get('V5') or []:      # 2.1.0: effects (hearts, love ...) as beats too
        if it.get('view'):
            continue
        e = eff.get(it.get('id')) or {}
        out.append((sec(it['rec_f']), f"Effect {it.get('id')}: {e.get('kind') or it.get('label')}"
                    + (f" ({e['why']})" if e.get('why') else ''), [it.get('id')]))
    gfx, seen_g = {x.get('id'): x for x in pol.get('graphics') or []}, set()
    for it in timeline['tracks'].get('V6') or []:      # 2.1.0: the moving graphics, once each
        if it.get('id') in seen_g:
            continue
        seen_g.add(it.get('id'))
        g = gfx.get(it.get('id')) or {}
        w = ' / '.join(str(v) for v in (g.get('words') or {}).values() if v)
        out.append((sec(it['rec_f']), f"Moving graphic {it.get('id')}: {it.get('graphic') or g.get('kind')}"
                    + (f' "{w}"' if w else ''), [it.get('id')]))
    for it in timeline['tracks'].get('A3') or []:
        why = sfx_why.get(it.get('id'))
        out.append((sec(it['rec_f']), f"Sound {it.get('id')}: {it.get('mood')}" + (f" ({why})" if why else ''), [it.get('id')]))
    for m in timeline['markers']:
        if m.get('by') == 'broll' and m['color'] == 'purple':
            out.append((m['at'], f"Still needed {m.get('id')}: {m.get('what')} " + ('(another picture stands in; todo.md)' if
                        voiceonly.on(timeline) else '(a purple card in the preview; todo.md)'),
                        [m.get('id')]))
        elif m.get('by') == 'broll' and m['color'] == 'blue':
            out.append((m['at'], f"GIF slot {m.get('id')}: {m.get('what')}", [m.get('id')]))
    for d in timeline.get('transitions') or []:
        out.append((d['t'], 'Dip to black (a new part)', []))
    if timeline.get('hold'):                            # 1.1.4: the last frame held while the end's sound plays
        out.append((float(timeline['duration']), f"The last frame held {timeline['hold']['len_f'] / float(rate(timeline['fps'])):.1f} s "
                    '(a freeze while the sound at the end plays)', ['hold']))
    if timeline.get('outro'):
        out.append((float(timeline['duration']), 'Your outro', ['outro']))
    if gaming:
        out = gameviews.fill(out, timeline)
    return sorted(out, key=lambda e: e[0])


def hook_of(co, ids):
    """The hook line a cold-open beat is about ("hook_2": the second); the only one without a number."""
    k = next((int(i[5:]) for i in ids if str(i).startswith('hook_')), 1)
    return cold_open_parts(co)[k - 1]


def beats(pdir, timeline):
    """Events within BEAT_JOIN_S joined: [{'n', 't', 'end', 'what': [...], 'ids': [...], 'words'}]."""
    words, rows = _rows(pdir, timeline)
    total = float(timeline['duration'])
    out = []
    co = timeline.get('cold_open')
    whole = graphic_moments(timeline)                   # (the graphics that may show in the opening)
    moving = [(v, whole[v.get('id')]) for v in timeline['tracks'].get('V6') or [] if v.get('hook') is not False]
    for t, text, ids in events(pdir, timeline):
        if out and t - out[-1]['t'] <= BEAT_JOIN_S and not {'cold_open', 'tv_break'} & set(out[-1]['ids']) \
                and 'tv_break' not in ids:
            out[-1]['what'].append(text)
            out[-1]['ids'] += [i for i in ids if i]
            continue
        out.append({'t': round(t, 3), 'what': [text], 'ids': [i for i in ids if i]})
        if 'cold_open' in ids:                          # its still and words: the cold open's own moment
            hook = hook_of(co, ids)
            out[-1]['still_t'] = round(float(hook['t0']) + min(0.6, (hook['t1'] - hook['t0']) / 2), 3)
            fps = rate(timeline['fps'])                 # 2.1.0: a ring in the hook: when its last photo is on
            lands = [float(Fraction(v['rec_f']) / fps) + 0.15 for v in timeline['tracks'].get('V2') or []
                     if v.get('ring') and hook['t0'] <= float(Fraction(v['rec_f']) / fps) < hook['t1']]
            at = out[-1]['still_t']                     # EK-020: a graphic that arrives in it: complete
            lands += [m for v, m in moving if v['rec_f'] / fps <= at < m]
            if lands:
                out[-1]['still_t'] = round(min(max(lands), float(hook['t1']) - 0.05), 3)
    for k, b in enumerate(out):
        b['n'] = k + 1
        b['end'] = round(out[k + 1]['t'] if k + 1 < len(out) else total, 3)
        at = b.get('still_t', b['t'])
        r = next((r for r in rows if r[2] <= at + 0.3 <= r[3] + 0.3), None) or \
            next((r for r in rows if r[2] >= at), None)
        b['words'] = ' '.join(words[i]['w'] for i in r[1]) if r else ''
        b['line'] = f"L{r[0]['n']}" if r else None
        if 'tv_break' in b['ids']:                      # 2.1.0: every line said until the next beat, in full
            b['script'], b['words'], b['line'] = [], '', None
        elif 'cold_open' in b['ids'] and co:            # 2.1.0: a line in the hook only when it is heard there (the
            hook = hook_of(co, b['ids'])                # line before can end a moment after the hook starts)
            a0, a1 = float(hook['t0']), float(hook['t1'])
            b['script'] = [(f"L{x[0]['n']}", ' '.join(words[i]['w'] for i in x[1])) for x in rows
                           if min(x[3], a1) - max(x[2], a0) > min(0.25, (x[3] - x[2]) / 2)]
            if co.get('parts'):                         # a piece of a line: only the words the hook plays
                b['script'] = [(str(hook["lines"][0]), hook['say'])] if hook['say'] or not hook.get('seen') else []
        else:
            nxt = b['end'] if k + 1 < len(out) else total + 1
            b['script'] = [(f"L{x[0]['n']}", ' '.join(words[i]['w'] for i in x[1])) for x in rows
                           if (x is r) or (b['t'] - 0.05 <= x[2] < nxt - 0.05)]
    from . import gameviews, twoviews
    return twoviews.with_views(gameviews.with_views(out, timeline), timeline)


# ---------------------------------------------------------------- the stills (Pillow: no render)

def _grab(path, t, w, lines=0):
    """One frame of a video at t seconds, w pixels wide, as a Pillow image (or None). lines: the video's height, when known
    (EK-016: a frame of a big recording is unpacked on the graphics card; the same frame)."""
    from io import BytesIO
    from PIL import Image
    from .card import one_picture
    for read, vf in [*one_picture(path, lines), ([], '')]:                  # (the last one: the processor, as before)
        r = subprocess.run(['ffmpeg', '-v', 'error', *read, '-ss', f'{max(0.0, t):.3f}', '-i', str(path), '-frames:v', '1',
                            '-vf', f'{vf}scale={w}:-2', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True)
        if r.returncode == 0 and r.stdout:
            return Image.open(BytesIO(r.stdout)).convert('RGB')
    return None


def _fit(img, W, H, blur_bg=True):
    """A picture filling W x H: fitted whole over a blurred, enlarged copy of itself (as the preview does)."""
    from PIL import Image, ImageFilter
    s_in = min(W / img.width, H / img.height)
    fg = img.resize((max(1, int(img.width * s_in)), max(1, int(img.height * s_in))))
    s_out = max(W / img.width, H / img.height)
    bg = img.resize((max(1, int(img.width * s_out) + 1), max(1, int(img.height * s_out) + 1)))
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    bg = bg.filter(ImageFilter.GaussianBlur(8)) if blur_bg else Image.new('RGB', (W, H))
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return bg


def still(pdir, timeline, t, cache=None, base_only=False, front=False):
    """The planned picture at clean second t: the raw frame (zoomed if a punch-in covers it), the B-roll over it (full
    or in its box), a purple card where a picture is still missing, the text pop-ups and the logo. base_only: the
    (zoomed) frame of you alone (1.4.0: the critic finds your face under a pop-up). front: the cold open's copy in front
    (2.1.0: a ring there in its own look, "ring_style_cold_open")."""
    from PIL import Image, ImageDraw
    from . import fit
    fps = rate(timeline['fps'])
    W0, H0 = int(timeline['width']), int(timeline['height'])
    W = STILL_W if W0 >= H0 else STILL_W * 9 // 16      # a vertical video: a narrower still of the same height
    H = int(round(W * H0 / W0 / 2)) * 2
    f = int(round(Fraction(t).limit_denominator(100000) * fps))
    cache = {} if cache is None else cache

    def covers(it):
        return it['rec_f'] <= f < it['rec_f'] + it['len_f']
    if '_blur' not in cache:                            # 1.2.0: the background blurred in the stills too
        from .bgblur import attach
        cache['_blur'] = attach(pdir, timeline)

    def of_you():
        """Your own frame at this moment, zoomed if a punch-in covers it."""
        v1 = next((it for it in timeline['tracks']['V1'] if covers(it)), None)
        base = None
        if v1:
            from .bgblur import source_of
            m = timeline['media'][v1['media']]
            at = v1['src_in'] + (t - float(Fraction(v1['rec_f']) / fps))
            src, at = source_of(m, at)
            base = _grab(src, at, W, int(m.get('height') or 0))
        img = base.resize((W, H)) if base else Image.new('RGB', (W, H), (40, 40, 48))
        z = next((z for z in timeline.get('zooms') or [] if z['f0'] <= f < z['f1'] and z['scale'] > 1.0), None)
        if z:
            cw, ch = W / z['scale'], H / z['scale']
            x0 = min(max(0.0, z['cx'] * W - cw / 2), W - cw)
            y0 = min(max(0.0, z['cy'] * H - ch / 2), H - ch)
            img = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H))
        return img
    if timeline.get('together'):                        # EK-029: the picture two recordings make together
        from . import sidebyside
        from .bgblur import source_of
        alone = of_you

        def of_you():
            return sidebyside.still(timeline, f, t, W, H, alone, lambda m, s, w: _grab(*source_of(m, s), w, int(m.get('height') or 0)))
    look = None
    if front:                                           # the teaser look: the opening in black and white, its label
        from .teaser import black_and_white, grey, look_of
        look = look_of(timeline)
    if base_only:
        return of_you()
    ring_end = {}                                       # 2.1.0: a ring's (a pile's) photos stay to its end, as in
    for it in timeline['tracks'].get('V2') or []:      # the edit (fit.with_rings): all those landed so far are drawn
        if it.get('ring'):
            key = (it['ring'], bool(it.get('cold_open')))
            ring_end[key] = max(ring_end.get(key, 0), it['rec_f'] + it['len_f'])

    def shows(it):
        if it.get('ring'):
            return it['rec_f'] <= f < ring_end[(it['ring'], bool(it.get('cold_open')))]
        return covers(it)
    over = []                                           # what lies over you now: [(clip, its picture, its box or None)]
    for it in sorted(timeline['tracks'].get('V2') or [], key=lambda x: x['rec_f']):
        if not shows(it):
            continue
        m = timeline['media'][it['media']]
        p = Path(m['path'])
        if m.get('kind') == 'still' or p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'):
            try:
                pic = Image.open(p).convert('RGB')
            except OSError:
                pic = None
        elif it.get('ring'):                            # 2.1.0: a clip in a ring or a pile is one frame in the edit,
            a, b = float(it.get('src_in') or 0), float(it.get('src_out') or 0)   # the one fit.with_rings takes
            pic = _grab(p, a + 0.4 * (b - a), W)        # (it doesn't play on to the clip's title card)
        else:
            pic = _grab(p, it['src_in'] + (t - float(Fraction(it['rec_f']) / fps)), W)
            if pic is not None:                         # EK-020: as export makes it: no black bars
                pic = fit.as_shown(pic, m, it, W, H, Path(pdir) / 'resolve' / 'fit')
        if pic is None:
            continue
        box = it.get('box') if it.get('layout') in ('side', 'corner', 'ring') else None
        if front and it.get('box_cold_open'):
            box = it['box_cold_open']
        over.append((it, pic, box))
    # EK-016: a full-screen clip (or a purple card) hides you, so your own (4K) frame is only unpacked when none does
    whole = max((k for k, (_, _, box) in enumerate(over) if not box), default=None)
    card = any(mk.get('by') == 'broll' and mk['color'] == 'purple' and
               mk['frame'] <= f < mk['frame'] + int(float(mk.get('dur') or 2.0) * float(fps)) for mk in timeline['markers'])
    img = _fit(over[whole][1], W, H) if whole is not None else Image.new('RGB', (W, H)) if card else of_you()
    for it, pic, box in over[0 if whole is None else whole + 1:]:
        if box.get('band'):                     # a vertical video's band (0.9.0)
            bh = max(2, int(H * box['h']))
            img.paste(_fit(pic, W, bh), (0, int(H * box['cy'] - bh / 2)))
        else:
            bw, bh = int(W * box.get('w', box['scale'])), int(H * box.get('h', box['scale']))
            small = _fit(pic, bw - 4, bh - 4)
            framed = Image.new('RGB', (bw, bh), (255, 255, 255))
            framed.paste(small, (2, 2))
            if box.get('angle'):                        # 2.1.0: a pile's photo, tilted
                framed = framed.convert('RGBA').rotate(float(box['angle']), resample=Image.BICUBIC, expand=True)
                img.paste(framed, (int(W * box['cx'] - framed.width / 2), int(H * box['cy'] - framed.height / 2)),
                          framed)
            else:
                img.paste(framed, (int(W * box['cx'] - bw / 2), int(H * box['cy'] - bh / 2)))
    from . import voiceonly
    hole = voiceonly.hole_at(timeline, f)               # EK-032: only his voice, and no picture of its own there: a red card
    if hole:
        img = voiceonly.draw_hole(img, hole)
    marks = [] if hole else timeline['markers'] if not voiceonly.on(timeline) else \
        [m for m in timeline['markers'] if m['color'] != 'purple']      # (another picture stands in: the beat says what is missing)
    for mk in marks:
        if mk.get('by') == 'broll' and mk['color'] in ('purple', 'blue') and \
                mk['frame'] <= f < mk['frame'] + int(float(mk.get('dur') or 2.0) * float(fps)):
            from . import textdraw                      # 1.0.0: Hindi letters joined on Windows too
            from .polish import font_for
            d = ImageDraw.Draw(img)
            if mk['color'] == 'purple':
                d.rectangle([0, 0, W, H], fill=(76, 29, 149))
                head = f"{mk.get('id')}: a picture is still needed"
                textdraw.text(img, (W // 2, H // 2 - 22), head, font_for(head, 22), (255, 255, 255), anchor='mm')
                words, rows, cur = str(mk.get('what') or '').split(), [], ''
                small = font_for(' '.join(words), 15)
                for w in words:
                    if cur and d.textlength(cur + ' ' + w, font=small) > W * 0.86:
                        rows.append(cur)
                        cur = w
                    else:
                        cur = (cur + ' ' + w).strip()
                rows.append(cur)
                for k, r in enumerate(rows[:3]):
                    textdraw.text(img, (W // 2, H // 2 + 8 + 20 * k), r, small, (225, 215, 255), anchor='mm')
            else:
                d.rectangle([W - W // 4, H // 20, W - W // 30, H // 20 + H // 6], fill=(30, 64, 175))
                d.text((W - W // 4 + 8, H // 20 + 8), f"{mk.get('id')} GIF", fill=(255, 255, 255),
                       font=font_for('GIF', 16))
    if look and black_and_white(timeline):
        img = grey(img)
    img = img.convert('RGBA')
    label = look.get('png') if look and look.get('png') and Path(look['png']).exists() else None
    if label:                                           # (the logo is in it)
        img.alpha_composite(Image.open(label).convert('RGBA').resize((W, H)))
    for tr in ('V3',) if label else ('V3', 'V4'):
        for it in timeline['tracks'].get(tr) or []:
            if not covers(it) or (front and it.get('hook') is False):
                continue
            path = timeline['media'][it['media']]['path']
            if path not in cache:
                try:
                    cache[path] = Image.open(path).convert('RGBA').resize((W, H))
                except OSError:
                    cache[path] = None
            if cache[path] is not None:
                img.alpha_composite(cache[path])
    if front and (timeline.get('cold_open') or {}).get('drawn'):        # EK-052: his words over a stream's opening
        from .teaser import words_at
        for path in words_at(timeline, t):
            img.alpha_composite(Image.open(path).convert('RGBA').resize((W, H)))
    for it in (timeline['tracks'].get('V5') or []) + (timeline['tracks'].get('V6') or []):
        m = timeline['media'][it['media']]             # 1.1.3: an effect, 2.0.0: a graphic: its picture at this moment
        if front and it.get('hook') is False:           # EK-020: a list's badge stays out of the opening
            continue
        if covers(it) and m.get('kind') == 'still':    # (a long graphic's held picture)
            if m['path'] not in cache:
                try:
                    cache[m['path']] = Image.open(m['path']).convert('RGBA').resize((W, H))
                except OSError:
                    cache[m['path']] = None
            if cache[m['path']] is not None:
                img.alpha_composite(cache[m['path']])
        elif covers(it) and it.get('fun') == 'look':        # (EK-041: the whole picture with the look on it)
            from .graphics import _frames
            pic = next(_frames(m['path'], (f - it['rec_f']) / fps, 1, W, H), None)
            if pic is not None:
                img = Image.fromarray(pic).convert('RGBA')
        elif covers(it) and m.get('frames_pattern'):
            k = min(int(m['frames_last']), int(m['frames_first']) + f - it['rec_f'])
            try:
                img.alpha_composite(Image.open(m['frames_pattern'] % k).convert('RGBA').resize((W, H)))
            except OSError:
                pass
    return img.convert('RGB')


# ---------------------------------------------------------------- the page

def critic_list(pdir, bs):
    """[(beat, seconds, text)]: the critic's list for you (1.4.0), on this storyboard's beats."""
    from .critic import owner_list
    out = []
    for t, text in owner_list(pdir):
        b = [x for x in bs if x['t'] <= t + 1e-6 and 'still_t' not in x] or bs[:1]
        if b:
            out.append((b[-1]['n'], t, text))
    return out


def critic_score(pdir):
    """2.0.0: the critic's score for you in one line ("9.6 / 10 (the cut 10, ...)"), or None."""
    from .critic import owner_score
    s = owner_score(pdir)
    if not s:
        return None
    rounds = max(0, int(s.get('round') or 1) - 1)
    if fun := s['fun']:                                   # EK-053: two marks, each by its name
        from . import funscore
        low = funscore.weakest_lines(pdir, fun)
        return (f"clean edit {s['line']}" + (f" (under {s['min']:g} after {rounds} round{'s' if rounds != 1 else ''} of fixes: what needs you is in the list below)" if s['under'] else '')
                + f"; fun {fun['line']}, from {fun['people']}" + (f", under {fun['min']:g}. It loses most here (times of the finished video): {'; '.join(low)}" if low else '') + (f". {funscore.since(fun)}" if fun['under'] and funscore.since(fun) else ''))
    return s['line'] + (f" (under {s['min']:g} after {rounds} round{'s' if rounds != 1 else ''} of fixes: what needs "
                        'you is in the list below)' if s['under'] else '')


def video_name(pdir):
    """2.1.0: the video's name on its storyboards ("Ramayana review: storyboard before B-roll"): project.json
    "video_name" (`storyboard <project> --name "..."`), else the film's title, else the project's folder name."""
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    return (str(project.get('video_name') or '').strip() or str(film_of(project).get('title') or '').strip()
            or Path(pdir).name.replace('-', ' ').replace('_', ' ').strip().title())


PAGE_FILE = {True: 'pre-broll-storyboard', False: 'storyboard'}     # first (before the search) / last
TITLE = {True: 'storyboard before B-roll', False: 'final storyboard (with B-roll)'}


def page_paths(pdir, first):
    """(page.html, text for Claude, beats.json, stills folder name, answers.json) of one storyboard."""
    d = Path(pdir) / 'storyboard'
    return (d / f'{PAGE_FILE[first]}.html', d / f'{PAGE_FILE[first]}.txt', d / ('first.json' if first else 'beats.json'),
            'first' if first else 'stills', d / ('first-replies.json' if first else 'replies.json'))


def tv_still(timeline, W, H):
    """2.1.0: the TV break's picture: a frame of his own clip, or colour bars."""
    from PIL import Image, ImageDraw
    br = (timeline.get('cold_open') or {}).get('break') or {}
    if br.get('yours') and br.get('path'):
        pic = _grab(br['path'], float(br.get('duration') or 1.0) / 2, W)
        if pic:
            return _fit(pic, W, H, blur_bg=False)
    img = Image.new('RGB', (W, H), (16, 16, 16))
    d = ImageDraw.Draw(img)
    for k, c in enumerate([(192, 192, 192), (192, 192, 0), (0, 192, 192), (0, 192, 0), (192, 0, 192), (192, 0, 0),
                           (0, 0, 192)]):
        d.rectangle([k * W // 7, 0, (k + 1) * W // 7, int(H * 0.72)], fill=c)
    from .polish import font_for
    d.text((W // 2, int(H * 0.86)), 'BEEP', fill=(255, 255, 255), font=font_for('BEEP', H // 9), anchor='mm')
    return img


PAGE_CSS = """
:root { --bg: #f6f5f2; --fg: #1d1d1f; --muted: #6b6b70; --card: #fff; --line: #e2e0da; --accent: #6d28d9; --ok: #15803d; }
@media (prefers-color-scheme: dark) { :root { --bg: #141416; --fg: #ececee; --muted: #a0a0a8; --card: #1e1e22; --line: #2e2e34; --accent: #a78bfa; --ok: #4ade80; } }
body { margin: 0 0 90px; background: var(--bg); color: var(--fg); font: 15px/1.45 system-ui, sans-serif; }
a { color: var(--accent); }
header { padding: 20px 16px 8px; max-width: 1200px; margin: auto; } h1 { margin: 0 0 6px; font-size: 22px; }
header p { margin: 4px 0; color: var(--muted); } .how { color: var(--fg); background: var(--card); border: 1px solid var(--line);
  border-radius: 10px; padding: 10px 12px; margin-top: 10px; } .how p { color: var(--fg); margin: 4px 0; }
.chip { display: inline-block; padding: 0 7px; border-radius: 6px; color: #fff; font-size: 13px; }
main { display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 14px; padding: 12px 16px 20px; max-width: 1200px; margin: auto; }
article { background: var(--card); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; }
article img { width: 100%; display: block; object-fit: cover; background: #000; }
article li { overflow-wrap: anywhere; }
.meta { padding: 8px 12px 0; display: flex; justify-content: space-between; } .meta b { color: var(--accent); }
.meta span { color: var(--muted); font-variant-numeric: tabular-nums; }
ul { margin: 6px 0 6px; padding: 0 12px 0 30px; }
.script { margin: 4px 12px 8px; padding: 6px 8px; border-left: 3px solid var(--line); max-height: 11em; overflow: auto; font-size: 14px; }
.script p { margin: 2px 0; } .script .ln { color: var(--muted); font-variant-numeric: tabular-nums; margin-right: 6px; }
.script .co { color: var(--muted); font-style: italic; }
.ask { margin: 0 12px 4px; font-size: 13px; display: flex; gap: 8px; align-items: center; } .ask.first { margin-top: auto; }
.ask label { font-weight: 600; } .ask small { color: var(--muted); font-weight: 400; } .ask .quick { margin-left: auto; padding: 2px 9px; font-size: 13px; }
.ask .quick.on { background: #0f766e; border-color: #0f766e; color: #fff; }
textarea { box-sizing: border-box; width: calc(100% - 24px); margin: 0 12px 10px; min-height: 56px; font: inherit; color: var(--fg);
  background: var(--bg); border: 1px solid var(--muted); border-radius: 8px; padding: 6px 8px; resize: vertical; }
textarea:not(:placeholder-shown), .src:not(:placeholder-shown) { border-color: var(--accent); }
.src { box-sizing: border-box; width: calc(100% - 24px); margin: 0 12px 12px; font: inherit; font-size: 14px; color: var(--fg);
  background: var(--bg); border: 1px solid var(--muted); border-radius: 8px; padding: 6px 8px; }
.src.proof { border-color: #0f766e; } .bad { color: #dc2626; margin: -6px 12px 12px; font-size: 14px; } .bad:empty { display: none; }
.all { max-width: 1200px; margin: 0 auto; padding: 0 16px; } .all textarea { width: 100%; margin: 6px 0 0; min-height: 80px; }
.bar { position: fixed; left: 0; right: 0; bottom: 0; background: var(--card); border-top: 1px solid var(--line); padding: 10px 16px;
  display: flex; gap: 10px; align-items: center; justify-content: flex-end; flex-wrap: wrap; }
.bar span { color: var(--muted); margin-right: auto; }
button { font: inherit; padding: 8px 14px; border-radius: 8px; border: 1px solid var(--line); background: var(--bg); color: var(--fg); cursor: pointer; }
button.main { background: var(--accent); border-color: var(--accent); color: #fff; } button:disabled { opacity: .5; cursor: default; }
#sent { color: var(--ok); }
"""

PAGE_JS = r"""
const KEY = document.querySelector('meta[name="ek"]').content;
const INFO = JSON.parse(document.getElementById('info').textContent);
const STORE = 'editkaro:' + INFO.project + ':' + INFO.page;
const boxes = [...document.querySelectorAll('textarea[data-n]')], general = document.getElementById('general');
const links = [...document.querySelectorAll('input[data-src]')];
const say = document.getElementById('count'), sent = document.getElementById('sent');
function collect() {
  const by = {};
  boxes.forEach(t => { if (t.value.trim()) by[t.dataset.n] = {n: +t.dataset.n, reply: t.value}; });
  links.forEach(t => { if (!t.value.trim()) return;
    const r = by[t.dataset.src] = by[t.dataset.src] || {n: +t.dataset.src, reply: ''};
    r.source = t.value; if (t.dataset.again) r.again = true; });
  return {general: general.value, replies: Object.values(by)};
}
function count() {
  const c = collect(), n = c.replies.length + (c.general.trim() ? 1 : 0);
  say.textContent = n ? n + (n === 1 ? ' answer written' : ' answers written') : 'No answers yet: write under any beat you want changed';
}
// what is wrong with a link, at its beat; a page that failed before (tried) can be sent all the same, with one click
function bad(n, words, tried) {
  const spot = document.getElementById('bad' + n), link = links.find(t => +t.dataset.src === n);
  spot.textContent = words;
  if (!tried) return;
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'quick'; b.textContent = 'Open it once more all the same';
  b.addEventListener('click', () => { link.dataset.again = '1'; spot.textContent = 'It will be opened once more when you send your answers.'; keep(); });
  spot.append(' ', b);
}
function known(list) {
  for (const x of list || []) { const s = document.getElementById('bad' + x.n); if (!s.textContent) bad(x.n, x.wrong + '.', true); }
}
let timer = null;
function keep() {
  const c = collect();
  try { localStorage.setItem(STORE, JSON.stringify(c)); } catch (e) {}
  count();
  if (!KEY) return;
  clearTimeout(timer);
  timer = setTimeout(() => fetch('/draft', {method: 'POST', headers: {'content-type': 'application/json', 'x-editkaro': KEY},
                                           body: JSON.stringify(c)}).then(r => r.json()).then(r => known(r.tried)).catch(() => {}), 1200);
}
(function load() {
  let d = JSON.parse(document.getElementById('draft').textContent || 'null');
  if (!d) { try { d = JSON.parse(localStorage.getItem(STORE) || 'null'); } catch (e) {} }
  if (d) {
    general.value = d.general || '';
    for (const r of d.replies || []) {
      const t = boxes.find(b => +b.dataset.n === r.n), s = links.find(b => +b.dataset.src === r.n);
      if (t) t.value = r.reply;
      if (s) { s.value = r.source || ''; if (r.again) s.dataset.again = '1'; }
    }
  }
  count();
})();
const quick = [...document.querySelectorAll('.quick')];          // one click writes (or takes back) that answer in the feedback box
const lit = () => quick.forEach(b => b.classList.toggle('on', boxes.find(t => t.dataset.n === b.dataset.for).value.includes(b.dataset.say)));
quick.forEach(b => b.addEventListener('click', () => {
  const t = boxes.find(x => x.dataset.n === b.dataset.for), say = b.dataset.say;
  t.value = (t.value.includes(say) ? t.value.replace(say, '') : say + ' ' + t.value).trim();
  keep(); lit();
}));
links.forEach(t => t.addEventListener('input', () => { delete t.dataset.again; document.getElementById('bad' + t.dataset.src).textContent = ''; }));
boxes.concat(links, [general]).forEach(t => t.addEventListener('input', () => { keep(); lit(); }));
lit();
async function send(approve) {
  const c = collect();
  if (approve && !c.replies.length && !c.general.trim() && !confirm('Go ahead with this plan as it is?')) return;
  if (!approve && !c.replies.length && !c.general.trim()) { alert('Nothing written yet: write under a beat, or press "Looks good".'); return; }
  const body = JSON.stringify({approve: approve, general: c.general, replies: c.replies});
  document.querySelectorAll('.bar button').forEach(b => b.disabled = true);
  if (KEY) {
    try {
      const r = await fetch('/submit', {method: 'POST', headers: {'content-type': 'application/json', 'x-editkaro': KEY}, body});
      if (r.status === 422) {                              // a link or a path that can't be used: said at its beat, he mends it
        const p = await r.json(), spot = document.getElementById('bad' + p.n);
        document.querySelectorAll('.bad').forEach(b => b.textContent = '');
        bad(p.n, 'Not sent yet: ' + p.wrong + '.', p.tried);
        sent.textContent = 'Not sent yet: look at beat ' + p.n + '.';
        spot.scrollIntoView({block: 'center'});
        document.querySelectorAll('.bar button').forEach(b => b.disabled = false);
        return;
      }
      if (!r.ok) throw new Error(await r.text());
      sent.textContent = 'Sent. Claude has your answers now; you can close this page.';
      try { localStorage.removeItem(STORE); } catch (e) {}
      return;
    } catch (e) { sent.textContent = 'Could not send (' + e.message + '): copied instead, paste it into the chat.'; }
  }
  try {
    await navigator.clipboard.writeText('My storyboard answers (' + INFO.page + '): ' + body);
    if (!KEY) sent.textContent = 'Copied. Paste it into the chat with Claude.';
  } catch (e) { prompt('Copy this and paste it into the chat with Claude:', body); }
  document.querySelectorAll('.bar button').forEach(b => b.disabled = false);
}
document.getElementById('ok').addEventListener('click', () => send(true));
document.getElementById('send').addEventListener('click', () => send(false));
"""


def _json_in_html(obj):
    return json.dumps(obj, ensure_ascii=False).replace('</', '<\\/')


def _answer_boxes(b, plan, hint):
    """The two boxes of a beat, each with its name over it (the owner, 25 Dec 2026: on a proof card he saw only the link's):
    his feedback, always; and (EK-025) a link, or the path of a file on this computer (proof.check_source checks it). On a
    proof card "No proof here" is one click (proof.take_answers does it by itself)."""
    from .gameviews import MAYBE_SAY
    from .proof import BOX_HELP, NO_PROOF, PROOF_FEEDBACK, box_hint
    n = b['n']
    kind, name, link = box_hint(b['ids'], any((plan.get(i) or {}).get('type') not in (None, 'keep_face') for i in b['ids']))
    proof = kind == 'proof'
    return (f'<div class="ask first"><label for="say{n}">Your feedback</label>'
            + (f'<button type="button" class="quick" data-for="{n}" data-say="{html.escape(NO_PROOF)}">No proof here</button>' if proof else '')
            + ''.join(f'<button type="button" class="quick" data-for="{n}" data-say="{MAYBE_SAY} ({i[6:]}).">Make it large</button>'      # EK-030
                      for i in b['ids'] if str(i).startswith('maybe-'))
            + ''.join(f'<button type="button" class="quick" data-for="{n}" data-say="Take this one out ({i[4:]}).">Take {i[4:]} out</button>'       # EK-040
                      for i in b['ids'] if str(i).startswith('fun-'))
            + f'</div>\n<textarea data-n="{n}" id="say{n}" placeholder="{html.escape(PROOF_FEEDBACK if proof else hint)}"></textarea>'
            f'\n<div class="ask"><label for="src{n}">{html.escape(name)}</label> <small>{"empty: I look for it myself" if proof else "optional"}</small></div>'
            f'<input class="src {kind}" id="src{n}" type="text" data-src="{n}" placeholder="{html.escape(link)}" title="{html.escape(BOX_HELP)}" '
            f'spellcheck="false" autocomplete="off"><p class="bad" id="bad{n}"></p>')


def write_page(pdir, timeline, bs, d, first=False):
    """The page: one card per beat (its still, what happens, every line said until the next beat, a box for his
    answer), the video's name, what the page is in plain words, and one Submit (2.1.0; boardserver.py saves it)."""
    project = load_json(pdir / 'project.json', {}) or {}
    direction = project.get('direction') or {}
    co = timeline.get('cold_open')
    title = html.escape(f'{video_name(pdir)}: {TITLE[first]}')
    stills = page_paths(pdir, first)[3]
    plan = {it.get('id'): it for it in (load_json(pdir / 'plan.json', {}) or {}).get('items', [])}
    from . import oldsources, proof, voiceonly
    ring_ids = {v.get('plan') for v in timeline['tracks'].get('V2') or [] if v.get('ring')} | \
        {i for i, it in plan.items() if it.get('layout') == 'ring'}
    aspect = f"{int(timeline['width'])} / {int(timeline['height'])}"
    cards = []
    for b in bs:
        items = ''.join(f'<li>{html.escape(w)}</li>' for w in b['what'])
        script = ''.join(f'<p><span class="ln">{html.escape(ln)}</span>{html.escape(tx)}</p>'
                         for ln, tx in b.get('script') or [])
        if 'cold_open' in b['ids']:
            script = '<p class="co">Played first (and again in its own place):</p>' + script
        if 'tv_break' in b['ids']:
            script = '<p class="co">No words: the beep between the cold open and the start.</p>'
        hint = (f'Beat {b["n"]}: want particular people in these photos? Name them here (or leave it to me)'
                if ring_ids & set(b['ids']) else
                f'Beat {b["n"]}: leave empty if it is fine. A change? "no zoom", "show ... instead", "L12 says ... not ..."')
        where = f"{fmt_ts(b['t'])}{' · ' + html.escape(b['line']) if b.get('line') else ''}"
        cards.append(
            f'<article id="b{b["n"]}"><img src="{stills}/B{b["n"]:03d}.jpg" alt="Beat {b["n"]}" loading="lazy" '
            f'style="aspect-ratio: {aspect}">\n<div class="meta"><b>Beat {b["n"]}</b> <span>{where}</span></div>\n'
            f'<ul>{items}</ul>' + (f'<div class="script">{script}</div>' if script else '')
            + '\n' + _answer_boxes(b, plan, hint) + '</article>')
    head = []
    if first:
        head.append('<div class="how"><p><b>What this is:</b> my whole plan for this video, before I search for a single '
                    'clip. Each beat is a moment where something changes; its picture shows how that moment will look '
                    '(your face, the zooms, the words on screen, effects and moving graphics as they will be). '
                    '<span class="chip" style="background:#4c1d95">Purple cards</span> are pictures I will look for: '
                    'the card says what. <span class="chip" style="background:#1e40af">Blue</span> = a GIF on a joke.</p>'
                    + proof.page_note(bs) + voiceonly.page_note(timeline) + oldsources.page_note(pdir) +
                    '<p><b>Your words:</b> under each picture, every line you say until the next beat (L12 = line 12 of '
                    'your transcript). A word written wrong? Tell me in that beat\'s box: the captions get it right too.</p>'
                    '<p><b>How to answer:</b> write only where you want a change, and anything about the whole video at '
                    'the bottom. Then press <b>Send my changes</b>, or <b>Looks good, go ahead</b>. Nothing is searched, '
                    'rendered or put in Resolve before you say go ahead. Your answers are kept as you type.</p></div>')
    else:
        head.append('<div class="how"><p><b>What this is:</b> the edit as it will open in Resolve: the clips found are in '
                    'their places. <span class="chip" style="background:#4c1d95">Purple</span> = a picture still needed '
                    '(todo.md says what to drop in). Under each picture, every line you say until the next beat.</p>'
                    + voiceonly.page_note(timeline) +
                    '<p><b>How to answer:</b> write only where you want a change, then press <b>Send my changes</b>, or '
                    '<b>Looks good, go ahead</b> (then it goes to Resolve).</p></div>')
    if direction:
        head.append(f"<b>Direction:</b> {html.escape(direction.get('name', ''))}: {html.escape(direction.get('what', ''))}")
    from . import gameviews
    if gameviews.card_said(pdir, timeline):             # EK-037: numbers he said yes to, from gaming videos he likes
        head.append('<b>Your card:</b> ' + html.escape(gameviews.card_said(pdir, timeline)) + '. ("Without the card" in the box: as EditKaro does it.)')
    if co:
        head.append(f"<b>Opening:</b> a cold open, {html.escape(co['lines'][0])}-{html.escape(co['lines'][1])}, "
                    + ('then the TV break, ' if co.get('break') else '') + 'then the video from the start')
    from .arrange import story_line
    if story_line(pdir):                                # EK-021: he asked for his video by topic
        head.append(f'<b>Story order:</b> {html.escape(story_line(pdir))}')
    from .shorten import story_line as length_line
    if length_line(pdir):                               # EK-027: he asked for a length
        head.append(f'<b>The length:</b> {html.escape(length_line(pdir))}')
    from .twoviews import running
    if running(timeline):                               # EK-036: one of the two recordings was off for a while
        head.append(f'<b>What was recorded when:</b> {html.escape(running(timeline))}')
    from .pictures import face_line
    share = face_line(timeline)
    if share:                                           # EK-019: a number, no rule: he says so when it is too much
        head.append(f'<b>Your face and the clips:</b> {html.escape(share)}')
    from . import standins
    if standins.line(timeline):                         # EK-017: the sharp clips are still on their way
        head.append(f'<b>Not sharp yet:</b> {html.escape(standins.line(timeline))}')
    if not first:
        from .firstboard import differences
        from .proofpages import final_note               # EK-025: the facts whose page could not be shown
        head += [final_note(pdir, timeline)] if final_note(pdir, timeline) else []
        diff = differences(pdir, timeline)
        if diff:                                        # 2.1.0: what came out different from the first storyboard
            head.append('<div class="how"><b>Different from the storyboard before B-roll</b> (the one you said yes '
                        'to):<ul>' + ''.join(f"<li>{'Beat ' + str(n) + ' there: ' if n else ''}{html.escape(x)}</li>"
                                             for n, x in diff) + '</ul></div>')
        sc = critic_score(pdir)
        if sc:                                          # 2.0.0: the critic's score
            head.append(f'<b>The critic\'s score:</b> {html.escape(sc)}')
        from .lookfirst import line, rows
        if marked := rows(pdir, timeline):              # EK-041: nothing left out, he is told where to look
            head.append('<div class="how"><b>Look at this before you upload</b> (it stays in unless you say so; the time is the '
                        'finished video\'s):<ul>' + ''.join(f'<li>{html.escape(line(r))}</li>' for r in marked) + '</ul></div>')
        unsure = critic_list(pdir, bs)
        if unsure:                                      # 1.4.0: what the critic left for you
            head.append('<div class="how"><b>I\'m not sure about these</b> (the critic looked before you; tell me what '
                        'to change, or nothing):<ul>' + ''.join(
                            f'<li><a href="#b{n}">Beat {n}</a> ({fmt_ts(t)}): {html.escape(x)}</li>' for n, t, x in unsure)
                        + '</ul></div>')
    info = _json_in_html({'project': pdir.name, 'page': 'first' if first else 'last', 'sig': sig(timeline)})
    made = (f"{len(bs)} beats · {fmt_ts(float(timeline['duration']))}{' + the cold open' if co else ''} · made "
            f"{datetime.datetime.now():%d %b %Y, %H:%M}")
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<meta name="ek" content=""><title>{title}</title><style>{PAGE_CSS}</style></head><body>'
            f'<header><h1>{title}</h1>\n<p>{made}</p>\n'
            + ''.join(h if h.startswith('<div') else f'<p>{h}</p>' for h in head)
            + f'\n</header><main>{"".join(cards)}</main>\n'
            '<section class="all"><b>Anything about the whole video?</b> (optional)<textarea id="general" '
            'placeholder="For example: fewer sounds, more of my face in the middle part, other people in the photos ...">'
            '</textarea></section>\n<div class="bar"><span id="count"></span><span id="sent"></span>'
            '<button id="send">Send my changes</button><button id="ok" class="main">Looks good, go ahead</button></div>\n'
            f'<script id="info" type="application/json">{info}</script>\n'
            '<script id="draft" type="application/json">null</script>\n'
            f'<script>{PAGE_JS}</script></body></html>')
    page_paths(pdir, first)[0].write_text(page, encoding='utf-8')


def graphic_moments(timeline):
    """EK-020: {id: the clean second at which a moving graphic is complete}: everything of it has arrived, nothing has
    started to leave."""
    from .graphics import KINDS
    fps = rate(timeline['fps'])
    spans = {}
    for it in timeline['tracks'].get('V6') or []:
        a, b, _ = spans.get(it.get('id'), (it['rec_f'], 0, None))
        spans[it.get('id')] = (min(a, it['rec_f']), max(b, it['rec_f'] + it['len_f']), it.get('graphic'))
    out = {}
    for gid, (a, b, kind) in spans.items():
        ln = float(Fraction(b - a) / fps)
        out[gid] = float(Fraction(a) / fps) + min((KINDS.get(kind) or {}).get('full', 1.0), max(0.0, ln - 0.5))
    return out


def still_times(timeline, bs):
    """When each beat's still is taken: a little into the beat; a ring or a pile when its last photo is on; 2.1.0: a
    clip that starts a moment after the beat's first event (a sound just before it): a little into the clip, so the
    beat shows it (the owner saw his face on the beat of a clip he asked about). EK-020: a moving graphic when it is
    complete (while a clip of the same beat is still on)."""
    from . import maps
    fps = rate(timeline['fps'])
    v2 = timeline['tracks'].get('V2') or []
    ring_last = {}                                      # a ring or a pile: its still when the last photo is on
    for v in v2:
        if v.get('ring'):
            ring_last[v['ring']] = max(ring_last.get(v['ring'], 0.0), float(Fraction(v['rec_f']) / fps) + 0.15)
    ring_of = {v.get('plan'): ring_last[v['ring']] for v in v2 if v.get('ring')}
    clip_on, clip_off = {}, {}
    for v in v2:
        vid = v.get('plan') or v.get('view')             # (EK-028: or his face large)
        if vid and not v.get('ring'):
            ln = float(Fraction(v.get('len_f') or 0) / fps)
            on = (v.get('page') or {}).get('marked_at')     # EK-025: a page, when its line is marked
            on = ln - 0.2 if maps.is_map(timeline, v) else on   # EK-032: a map, when all of it has come in
            clip_on.setdefault(vid, float(Fraction(v['rec_f']) / fps) + (min(on, ln - 0.1) if on and ln > 0.2 else min(0.4, ln / 2)))
            clip_off.setdefault(vid, float(Fraction(v['rec_f'] + (v.get('len_f') or 0)) / fps))
    done = graphic_moments(timeline)
    out = []
    for b in bs:
        span = b['end'] - b['t']
        t = b['still_t'] if 'still_t' in b else b['t'] + min(0.4, max(0.0, span / 2))
        if 'still_t' not in b and any(i in ring_of for i in b['ids']):
            t = max(t, max(ring_of[i] for i in b['ids'] if i in ring_of))
        elif 'still_t' not in b and any(i in clip_on for i in b['ids']):
            t = max(t, min(clip_on[i] for i in b['ids'] if i in clip_on))
        if 'still_t' not in b and any(i in done for i in b['ids']):
            whole = max(done[i] for i in b['ids'] if i in done)
            off = min((clip_off[i] for i in b['ids'] if i in clip_on and clip_off[i] > t), default=None)
            t = max(t, whole if off is None else min(whole, off - 0.05))
        if t >= float(timeline['duration']):
            t = max(0.0, float(timeline['duration']) - 0.1)
        out.append(t)
    return out


def build(pdir, quiet=False, first=False):
    """The storyboard (first=True: the one before any search, 2.1.0): a still per beat, the page, the text for Claude
    and the beats (with their sig: the yes belongs to this version)."""
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
    from .firstboard import has_sketch
    if not first and has_sketch(timeline):
        die(f'the B-roll is still the purple sketch (nothing searched yet): that is the storyboard before B-roll, '
            f'python run.py storyboard {pdir.name} --first. This one comes after the search and broll --place.')
    if first and not has_sketch(timeline) and not quiet:
        if timeline['tracks'].get('V2'):
            print('NOTE: the clips are already searched and placed: this is the final storyboard\'s job '
                  f'(python run.py storyboard {pdir.name}, without --first)')
        elif (pdir / 'plan.json').exists():
            print(f'NOTE: the B-roll plan is not laid out, so no purple cards: python run.py broll {pdir.name} --sketch '
                  'first (then polish --build)')
    d = sb_dir(pdir)
    page, txt, made_f, stills, _ = page_paths(pdir, first)
    sd = d / stills
    sd.mkdir(exist_ok=True)
    for old in sd.glob('B*.jpg'):
        old.unlink()
    bs = beats(pdir, timeline)
    if not quiet:
        print(f'-> {len(bs)} beats: drawing a still for each (no render) ...', flush=True)
    from .fit import measure                            # EK-020: the clips without their black bars, as export makes them
    measure(timeline, Path(pdir) / 'resolve' / 'fit')
    cache = {}
    todo = list(zip(bs, still_times(timeline, bs)))
    if todo:                                            # the blur map and the overlays: once, before the threads
        still(pdir, timeline, todo[0][1], cache)

    def one(x):                                         # EK-016: several stills at once, as the critic draws them
        b, t = x
        img = still(pdir, timeline, t, cache, front='cold_open' in b['ids'])
        if 'tv_break' in b['ids']:
            img = tv_still(timeline, img.width, img.height)
        img.save(sd / f"B{b['n']:03d}.jpg", quality=82)
    from . import card
    for k, _ in enumerate(card.together(one, todo), 1):
        if not quiet and k % 20 == 0:
            print(f'   {k}/{len(bs)}', flush=True)
    write_page(pdir, timeline, bs, d, first)
    s = sig(timeline)
    name = video_name(pdir)
    save_json(made_f, {'sig': s, 'made': datetime.datetime.now().isoformat(timespec='seconds'), 'name': name,
                       'beats': bs})
    lines = [f'{name}: {TITLE[first]}, {len(bs)} beats']
    lines += [f"B{b['n']:03d} {fmt_ts(b['t'])} {'; '.join(b['what'])} | \"{b['words'][:100]}\"" for b in bs]
    if not first:
        from .firstboard import differences
        lines += [f"DIFFERENT from the storyboard before B-roll: {'Beat ' + str(n) + ' there ' if n else ''}{x}"
                  for n, x in differences(pdir, timeline)]
        from .proofpages import not_shown                # EK-025
        lines += not_shown(pdir, timeline)
        from .lookfirst import lines as look_first       # EK-041
        lines += look_first(pdir, timeline)
        sc = critic_score(pdir)
        lines += [f'SCORE (the critic): {sc}'] if sc else []
        lines += [f"NOT SURE (the critic): Beat {n} {fmt_ts(t)} {x}" for n, t, x in critic_list(pdir, bs)]
    txt.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    yes = d / ('first-approved.json' if first else 'approved.json')
    if (load_json(yes, {}) or {}).get('sig') != s:      # a yes belongs to the version he saw
        yes.unlink(missing_ok=True)
    if not quiet:
        flag = ' --first' if first else ''
        print(f'-> {page}  ("{name}: {TITLE[first]}")  and  {txt.name}')
        print(f'next: show it with the reply boxes:  python run.py storyboard {pdir.name}{flag} --open  (in the '
              f'background: it ends when he presses a button), then  storyboard {pdir.name}{flag} --replies; '
              f'"go ahead" ->  python run.py storyboard {pdir.name}{flag} --approve')
    return bs


# ---------------------------------------------------------------- approval and the render gate

def full_edit(timeline):
    """B-roll, finishing touches or a cold open: an edit worth a storyboard (a clean cut alone isn't)."""
    return bool(any(timeline['tracks'].get(k) for k in ('V2', 'V3', 'V4', 'V5', 'V6', 'A2', 'A3'))
                or any(z.get('kind') != 'jump' for z in timeline.get('zooms') or [])
                or timeline.get('cold_open') or any(m.get('by') == 'broll' for m in timeline['markers']))


def status(pdir, timeline):
    """'off' | 'not needed' | 'approved' | 'waiting' (made, not approved) | 'changed' (made for an older edit) | 'none'."""
    if not settings().get('storyboard', True):
        return 'off'
    if not full_edit(timeline):
        return 'not needed'
    d = Path(pdir) / 'storyboard'
    s = sig(timeline)
    if (load_json(d / 'approved.json', {}) or {}).get('sig') == s:
        return 'approved'
    made = load_json(d / 'beats.json', {}) or {}
    if not made:
        return 'none'
    return 'waiting' if made.get('sig') == s else 'changed'


def gate(pdir, timeline):
    """None when render (and, 0.11.0, the handoff to Resolve) may go on; otherwise what to do first."""
    st = status(pdir, timeline)
    name = Path(pdir).name
    back = ('(Or go on anyway: the same command with --anyway; settings.json "storyboard": false turns this step off.)')
    if st == 'none':
        return (f'This edit has B-roll or finishing touches: look at its storyboard before it goes to Resolve.\n'
                f'  python run.py storyboard {name}   then, after "approved":   python run.py storyboard {name} --approve\n' + back)
    if st == 'changed':
        return (f'The edit changed since its storyboard: python run.py storyboard {name} again, then --approve.\n' + back)
    if st == 'waiting':
        return (f'The storyboard waits for approval: output/{name}/storyboard/storyboard.html; then\n'
                f'  python run.py storyboard {name} --approve\n' + back)
    return None


def approve(pdir, note=''):
    timeline = load_json(pdir / 'timeline.json')
    st = status(pdir, timeline)
    if st in ('none', 'changed'):
        die(f'make the storyboard for this edit first: python run.py storyboard {pdir.name}')
    save_json(sb_dir(pdir) / 'approved.json', {'sig': sig(timeline), 'at': datetime.datetime.now().isoformat(timespec='seconds'),
                                               'note': note, **autopilot.sign(pdir, note)})      # EK-042: whose yes it was
    from .bgblur import question_due                    # EK-022: the blur is asked about once, when the edit is approved
    if question_due(pdir, timeline):
        print(f'   first: python run.py blur {pdir.name} --offer  (the room behind him: one moment before and after, and the '
              'minutes; ask him once, before Resolve opens)')
    print(f'-> approved. next: python run.py export {pdir.name}  then  python run.py resolve {pdir.name}  (render: only '
          'when the owner asks to save the video)')


def set_name(pdir, name):
    """2.1.0: the video's name on its storyboards (project.json "video_name")."""
    f = Path(pdir) / 'project.json'
    project = load_json(f, {}) or {}
    project['video_name'] = name.strip()
    save_json(f, project)
    print(f'-> the storyboards are now called "{name.strip()}: {TITLE[True]}" and "{name.strip()}: {TITLE[False]}"')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--choices', action='store_true', help='the input for 3 directions and 3 openings')
    g.add_argument('--check', action='store_true', help='check storyboard/choices.json')
    g.add_argument('--pick', nargs=2, metavar=('D', 'O'), help='the owner\'s choice, e.g. --pick D2 O3')
    g.add_argument('--approve', action='store_true', help='the owner approved the storyboard')
    g.add_argument('--status', action='store_true')
    g.add_argument('--open', action='store_true',
                   help='2.1.0: the page in the browser with a box at every beat and one Submit; ends when he presses '
                        'it (run it in the background)')
    g.add_argument('--replies', action='store_true', help='2.1.0: his answers from the page, one line each')
    ap.add_argument('--note', default='', help='--approve: what the owner said')
    ap.add_argument('--first', action='store_true',
                    help='2.1.0: the storyboard before B-roll (before any search); with --approve, --status, --open, '
                         '--replies: that one')
    ap.add_argument('--name', help='2.1.0: the video\'s name on its storyboards, e.g. "Ramayana review"')
    ap.add_argument('--no-browser', action='store_true', help='--open: print the link only')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.name:
        set_name(pdir, a.name)
        if not (a.first or a.open or a.approve or a.status or a.replies or a.choices or a.check or a.pick):
            return
    if a.open:
        from .boardserver import serve
        timeline = load_json(pdir / 'timeline.json')
        if not timeline:
            die(f'no timeline.json: run the clean cut first (python run.py cut {pdir.name})')
        made = load_json(page_paths(pdir, a.first)[2], {}) or {}
        if made.get('sig') != sig(timeline) or not page_paths(pdir, a.first)[0].exists():
            build(pdir, first=a.first)                  # missing or made for an older version: made again first
        serve(pdir, first=a.first, open_browser=not a.no_browser)
        return
    if a.replies:
        from .firstboard import replies_text
        print(replies_text(pdir, a.first))
        return
    if a.first:
        from . import firstboard
        if a.approve:
            firstboard.approve(pdir, a.note)
        elif a.status:
            print(firstboard.status(pdir))
        else:
            build(pdir, first=True)
        return
    if a.choices:
        choices_input(pdir)
    elif a.check:
        _, problems = check_choices(pdir)
        raise SystemExit(1 if problems else 0)
    elif a.pick:
        pick(pdir, a.pick[0].upper(), a.pick[1].upper())
    elif a.approve:
        approve(pdir, a.note)
    elif a.status:
        timeline = load_json(pdir / 'timeline.json')
        print(status(pdir, timeline) if timeline else 'no timeline yet')
    else:
        build(pdir)


if __name__ == '__main__':
    main()
