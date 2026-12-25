"""EK-027 "Make it 10 minutes": a shorter video, only when the owner asks for a length.

    python run.py shorten <project> --to 10          he asked for 10 minutes (also 10:30): the lines for one reading by a helper
    python run.py shorten <project>                  after the reading: the list of what could go, the least important first;
                                                     nothing is cut
    python run.py shorten <project> --open           the same list as a page with a tick box a row and the length as he ticks
    python run.py shorten <project> --keep 2,5       his change: 2 and 5 stay (--take 7: that one goes as well)
    python run.py shorten <project> --approve        his yes: the ticked rows go, the cut is made again; the full version stays
    python run.py shorten <project> --no             he wants the full length after all
    python run.py shorten <project> --undo           back to the full version, as if he had never asked
    python run.py shorten <project> --full           the full one gets the whole edit too: a second project next to this one

How: project.json "target_minutes" (from his message, never by itself) asks for it. A helper that reads every line writes
read/shorten.json: the stretches that could go, each with a reason from a short list, a weight from 1 (nobody would miss it)
to 5 (it hurts), and where the viewer still gets it. This file does the sums with the real cut (every length is a cut really
built, in memory): the lightest first until the length is reached, then back in what isn't needed. A setup and its punchline,
a question and its answer go or stay together; a stretch starts and ends where a sentence does; the opening, the goodbye, the
lines the teaser plays and the lines he said must stay are never on the list. A real point is never ticked by itself: when the
rest isn't enough, the list says so ("11:30 is the honest limit") and what the last bit would cost.

After his yes the rows are removals in cut.json ("by": "shorten"; `keep #12` brings one back) and the full version stays next to
it: cut.full.json and timeline.full.json, made again with every later change, and a timeline of its own in DaVinci Resolve."""
import argparse
import contextlib
import hashlib
import html
import io
import json
import re
import shutil
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from .arrange import _refs, clean_break, order_words, ref, said, span
from .common import (die, film_of, fmt_size, fmt_ts, kind_line, load_json, own_clock, own_files, own_time, own_video, own_where,
                     project_dir, rate, save_json, settings)
from .cut import build as build_cut, load_all, load_cut, removals_of, run as run_cut

BY = 'shorten'
REASONS = {'said_before': 'said before', 'one_of_several': 'one of several examples: the stronger ones stay',
           'side_story': 'leaves the subject', 'detail': 'a detail few viewers need', 'slow_start': 'a slow way in',
           'real_point': 'a real point'}
NEEDS_STAYS = ('said_before', 'one_of_several')     # the viewer gets it somewhere else: where, and that place stays
HURTS = 5                     # a weight that is never ticked by itself
CLOSE = 1.02                  # "10 minutes" is reached at 10:12
OPENING_S = 10.0              # the first seconds are never offered ...
GOODBYE_S = 8.0               # ... nor the last ones, nor the goodbye when it is said in the last ...
GOODBYE_FROM_S = 90.0         # ... minute and a half
JOKE_LINES = 3                # a setup this many lines before a punchline belongs to it
LEAST_S = 2.5                 # a stretch shorter than this is not worth a cut
TIGHT_S = 0.10                # no pause at an edge of a stretch: listen to that join
SWAP_S = 4.0                  # a smaller stretch instead of a bigger one only when it spares him this much
OFFER_MORE = 1.3              # the helper offers this much more than must go, so there is a choice
WHAT_LETTERS = 90
KEPT = 'he kept it'
COSTS_SHOWN = 4
FULL_TIMELINE = 'full version - only the mistakes out'       # its timeline in Resolve, next to the short edit
OWN_FOLDERS = ('final', 'resolve', 'check', 'critic', 'storyboard', 'polish', 'studio', 'shorten')      # one edit's own


# ---------------------------------------------------------------- what he asked for

def parse_minutes(x):
    """10, "10", "9.5", "10 min", "10:30", "1:05:00" -> seconds, or None."""
    if isinstance(x, bool) or x is None:
        return None
    text = re.sub(r'\s*(minutes?|mins?|m)\s*$', '', str(x).strip().lower())
    m = re.fullmatch(r'(?:(\d+):)?(\d+):(\d\d)', text)
    try:
        s = (int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))) if m else float(text) * 60
    except ValueError:
        return None
    return float(s) if 20 <= s <= 12 * 3600 else None


def target_of(project):
    return parse_minutes((project or {}).get('target_minutes'))


def _project(pdir):
    return load_json(Path(pdir) / 'project.json', {}) or {}


def shortened(pdir):
    return _project(pdir).get('shortened')


def path_of(pdir):
    return Path(pdir) / 'shorten.json'


def waiting(pdir):
    """Why the B-roll waits: he asked for a length and has not answered the list yet. None otherwise (always, without a
    "target_minutes")."""
    p = _project(pdir)
    t = target_of(p)
    if not t or p.get('shortened') or whole(pdir)['now'] <= t * CLOSE:
        return None
    name = Path(pdir).name
    return (f'he asked for {own_clock(t)}: first the list of what could go, so no clip is searched for lines that leave:\n'
            f'  python run.py shorten {name}\n(his yes: --approve; the full length after all: python run.py shorten {name} --no)')


# ---------------------------------------------------------------- the full version, and how long a cut plays

def full_cut(cut):
    """cut.json without what went for the length (and without a `keep` of one of those rows)."""
    mine = [[round(v, 3) for v in x['range']] for x in cut.get('extra_removals') or [] if x.get('by') == BY]
    if not mine:
        return cut
    out = {**cut, 'extra_removals': [x for x in cut['extra_removals'] if x.get('by') != BY]}
    left = [x for x in cut.get('restored') or [] if x.get('by') != BY and [round(v, 3) for v in x['range']] not in mine]
    if len(left) < len(cut.get('restored') or []):
        out['restored'] = left
        if not left:
            out.pop('restored')
    return out


def _built(v, cut):
    """The clean cut this cut.json gives, really built, nothing saved or printed."""
    removals, errors, _ = removals_of(cut, v['takes'], v['project']['duration'])
    if errors:
        die(f"cut.json has problems: fix them first (python run.py cut {v['pdir'].name} --check)")
    with contextlib.redirect_stdout(io.StringIO()):
        return build_cut(v['pdir'], v['project'], v['words'], v['takes'], cut, v['cfg'], removals)[0]


def whole(pdir):
    """The full version: {'cut', 'words', 'rows' ([{n, ws, a, b}]), 'by' ({line: its row's place}), 'front', 'end' ...}."""
    from .polish import _lines
    pdir = Path(pdir)
    project, words, takes = load_all(pdir)
    cut, errors = load_cut(pdir)
    if errors:
        die(errors[0])
    v = {'pdir': pdir, 'project': project, 'words': words, 'takes': takes, 'cfg': settings(), 'cut': full_cut(cut)}
    op = v['cut'].get('opening') or {}
    v['plain'] = {k: x for k, x in v['cut'].items() if k != 'opening' or op.get('kind') == 'start_at'}

    def read():
        timeline = v['timeline'] = _built(v, v['plain'])        # (the teaser plays before it: counted on its own, below)
        v['rows'] = [{'n': ln['n'], 'ws': ws, 'a': a, 'b': b} for ln, ws, a, b in _lines(pdir, timeline)[1]]
        v['ns'] = [r['n'] for r in v['rows']]
        v['by'] = {n: k for k, n in enumerate(v['ns'])}
        v['info'] = {r['n']: (r['ws'][0], r['ws'][-1], r['a'], r['b'], r['ws']) for r in v['rows']}
        return timeline
    timeline = read()
    late = {} if op else (load_json(pdir / 'brief.json', {}) or {}).get('opening') or {}
    n = (span(late.get('line')) or [None])[0]
    if late.get('kind') == 'start_at' and n in v['info']:       # the plan starts later (its yes comes): what is before is gone then
        v['plain']['opening'] = {'kind': 'start_at', 'line': f'L{n}', 'at': round(words[v['info'][n][0]]['s'], 3), 'what': late.get('what')}
        timeline = read()
    v['clean'] = float(timeline['duration'])
    v['front'], v['end'] = front_s(v), end_s(v)
    v['now'] = v['clean'] + v['front'] + v['end']
    return v


def _openings(v):
    """The teaser's lines, where they are known: cut.json's, else the plan's or the story order's."""
    if (v['cut'].get('opening') or {}).get('kind') == 'cold_open':
        return v['cut']['opening']
    for f in ('brief.json', 'arrange.json'):
        op = (load_json(v['pdir'] / f, {}) or {}).get('opening') or {}
        if op.get('kind') == 'cold_open':
            return op
    return None


def front_s(v):
    """How long the teaser and its TV beep play before the video: as built, else as planned."""
    from .storyboard import hook_parts, hook_span
    from .timeline import cold_open_break, front_frames
    fps = rate(v['timeline']['fps'])
    made = load_json(v['pdir'] / 'timeline.json', {}) or {}
    if (v['cut'].get('opening') or {}).get('kind') == 'cold_open' and made.get('cold_open'):
        return float(Fraction(front_frames(made)) / fps)
    op = _openings(v)
    if not op:
        return 0.0
    spans = [hook_span(p, v['info'], v['words']) for p in hook_parts(op)
             if (span(p.get('from')) or [None])[0] in v['by'] and (span(p.get('to', p.get('from'))) or [None])[0] in v['by']]
    total = sum(s[3] - s[2] for s in spans if s)
    brk = cold_open_break(fps, quiet=True) if total else None
    return total + (float(Fraction(brk['len_f']) / fps) if brk else 0.0)


def end_s(v):
    """The held last frame and the outro: as built, else (a full edit, before polish) the brand's outro."""
    made = load_json(v['pdir'] / 'timeline.json', {}) or {}
    fps = rate(v['timeline']['fps'])
    n = sum(int((made.get(k) or {}).get('len_f') or 0) for k in ('hold', 'outro'))
    if n or made.get('polish') or not (v['pdir'] / 'brief.json').exists() or not v['cfg'].get('outro', True):
        return float(Fraction(n) / fps)
    try:
        from .brand import choose
        from .common import probe
        outro = (choose(v['pdir'])[0] or {}).get('outro')
        return float(probe(str(outro)).get('duration') or 0) if outro else 0.0
    except Exception:                                   # (no brand, a file that can't be read: polish says so later)
        return 0.0


def runs(lines, ns):
    """Line numbers as the stretches that follow each other in the video: [[first, last], ...]."""
    out = []
    for n in ns:
        if n not in lines:
            continue
        if out and ns.index(n) == ns.index(out[-1][1]) + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def removals_for(v, rows):
    """cut.json's removals for these rows: one a stretch, from its first kept word to its last."""
    out = []
    for r in rows:
        for a, b in runs(set(r['set']), v['ns']):
            w0, w1 = v['words'][v['info'][a][0]], v['words'][v['info'][b][1]]
            out.append({'range': [w0['s'], w1['e']], 'reason': f"made shorter: {r['what']} ({r['why']})", 'sure': True, 'by': BY,
                        'row': r['n'], 'lines': ref(a, b)})
    return sorted(out, key=lambda x: x['range'][0])


def seconds(v, rows):
    """How long the video plays without these rows, with its teaser and its end."""
    cut = {**v['plain'], 'extra_removals': (v['plain'].get('extra_removals') or []) + removals_for(v, rows)}
    return float(_built(v, cut)['duration']) + v['front'] + v['end']


def still_held(words, short, spans):
    """The kept pauses (and actions) that still belong to something: one right before or after a stretch that left for the
    length goes with it (`cut`)."""
    out = []
    for a, b in spans:
        near = [next((w for w in reversed(words) if w['e'] <= a + 0.05), None), next((w for w in words if w['s'] >= b - 0.05), None)]
        if not any(w and any(x - 0.01 <= (w['s'] + w['e']) / 2 <= y + 0.01 for x, y in short) for w in near):
            out.append((a, b))
    return out


# ---------------------------------------------------------------- the reading

def input_file(pdir, v, target):
    """read/shorten-input.txt: every line of the full version with how long it plays, for one helper."""
    from .reader import line_marks, read_dir
    from .arrange import topics_of
    project, words = v['project'], v['words']
    sources, marks, film = project.get('sources') or [], line_marks(pdir), film_of(project)
    must = max(0.0, v['now'] - target)
    L = ['LENGTH ONLY: no pictures: read every line and say what could go (your instructions, "What could go: only when asked").',
         kind_line(pdir), f"FILM: {film.get('title') or '(none set)'}"]
    if project.get('wishes'):
        L.append('THE OWNER SAID (with his request; it comes first): ' + ' | '.join(f'"{w}"' for w in project['wishes']))
    L.append(f"HOW LONG: it plays {own_clock(v['now'])} now" + (f" (with {v['front']:.0f} s of teaser before it)" if v['front'] else '')
             + f'; he asked for {own_clock(target)}: about {own_clock(must)} must go. Offer about {own_clock(must * OFFER_MORE)}, so '
             'he has a choice; less when there is no more that can go without a real point.')
    held = never(pdir, v, {})
    if held:
        why = {}
        for n, w in held.items():
            why.setdefault(w, set()).add(n)
        L.append('NEVER OFFER: ' + '; '.join(f"{', '.join(ref(*x) for x in runs(ns, v['ns']))} ({w})" for w, ns in why.items()))
    twice = guesses(v)
    if twice:
        L.append("MAYBE SAID TWICE (code's guesses, both are in the video; look for yourself): " + '; '.join(twice))
    topics = topics_of(pdir)
    if topics:
        L.append('TOPICS: ' + '; '.join(f"{t.get('name')} ({', '.join(_refs(t.get('lines')))})" for t in topics if isinstance(t, dict)))
    L += ['', 'LINES (when it plays, how long it takes; a mark in {} when the reader gave one)']
    last = None
    for k, r in enumerate(v['rows']):
        part = words[r['ws'][0]].get('part', 0)
        name = sources[part].get('name') if part < len(sources) else None
        if len(own_files(sources)) > 1 and name != last:
            L.append(f'--- {own_video(sources, sources[part])} ---')
            last = name
        end = v['rows'][k + 1]['a'] if k + 1 < len(v['rows']) else r['b']
        m = marks.get(r['n'])
        L.append(f"L{r['n']} {own_clock(r['a'])} {end - r['a']:.0f} s" + (f' {{{m[0]}}}' if m else '')
                 + f" \"{' '.join(words[i]['w'] for i in r['ws'])}\"")
    out = read_dir(pdir) / 'shorten-input.txt'
    text = '\n'.join(L) + f'\n\nWRITE: output/{Path(pdir).name}/read/shorten.json\n'
    out.write_text(text, encoding='utf-8')
    return out, len(text) // 4


def guesses(v):
    """The thoughts `takes` found twice and the cut kept both of: "L30 and L41"."""
    gone = {d.get('group') for d in v['cut'].get('decisions') or [] if d.get('keep') not in (None, 'all') or d.get('remove')}
    at = {i: r['n'] for r in v['rows'] for i in r['ws']}
    out = []
    for g in v['takes'].get('groups') or []:
        if g.get('kind') != 'THOUGHT' or g['id'] in gone:
            continue
        ns = [next((at[i] for i in range(t['words'][0], t['words'][1] + 1) if i in at), None) for t in (g.get('takes') or {}).values()]
        ns = list(dict.fromkeys(n for n in ns if n))
        if len(ns) > 1:
            out.append(' and '.join(f'L{n}' for n in ns))
    return out


def lines_in(refs, ns):
    out = set()
    for r in _refs(refs):
        s = span(r)
        if s:
            out |= {n for n in ns if s[0] <= n <= s[1]}
    return out


def check_reading(doc, v):
    """What is wrong with what the helper wrote."""
    problems, owner = [], {}
    if not isinstance(doc, dict) or not isinstance(doc.get('can_go'), list):
        return ['read/shorten.json needs "can_go": a list of stretches']
    for k, x in enumerate(doc['can_go'], 1):
        if not isinstance(x, dict):
            problems.append(f'stretch {k} is not {{"lines": [...], "what": ...}}')
            continue
        what = str(x.get('what') or '').strip()
        name = f'stretch {k} ({what[:40] or x.get("lines")})'
        bad = [r for r in _refs(x.get('lines')) if not span(r)]
        mine = lines_in(x.get('lines'), v['ns'])
        if bad or not _refs(x.get('lines')):
            problems.append(f'{name}: "lines" must be lines of the input, like ["L10-L24", "L30"]')
        if not what or len(what) > WHAT_LETTERS:
            problems.append(f'{name}: "what" is what he would call it, in at most {WHAT_LETTERS} letters')
        if x.get('reason') not in REASONS:
            problems.append(f"{name}: reason must be one of {', '.join(REASONS)}")
        if not isinstance(x.get('weight'), int) or not 1 <= x['weight'] <= HURTS:
            problems.append(f'{name}: weight is 1 (nobody would miss it) to {HURTS} (it hurts)')
        stays = lines_in(x.get('stays'), v['ns'])
        if x.get('reason') in NEEDS_STAYS and not stays - mine:
            problems.append(f'{name}: "stays" must name the lines, not in this stretch, where the viewer still gets it')
        if x.get('reason') == 'real_point' and not str(x.get('loses') or '').strip():
            problems.append(f'{name}: "loses" must say what the video no longer says without it')
        for n in mine:
            if owner.setdefault(n, k) != k:
                problems.append(f'L{n} is in two stretches ({owner[n]} and {k})')
    for key in ('together', 'must_stay'):
        for x in doc.get(key) or []:
            refs = x.get('lines') if isinstance(x, dict) else x
            if not refs or not all(span(r) for r in _refs(refs)):
                problems.append(f'"{key}": {json.dumps(x, ensure_ascii=False)[:80]} is not lines like ["L76", "L80"]')
    return problems


def other_lines(pdir, v, reading):
    """Do the line numbers of the reading mean other lines now (`move`, a new transcript)? Its input knows their words."""
    f = Path(pdir) / 'read' / 'shorten-input.txt'
    was = {int(m[1]): m[2].split() for m in re.finditer(r'^L(\d+) .*?"(.*)"$', f.read_text(encoding='utf-8'), re.M)} if f.exists() else {}
    refs = [x.get('lines') for x in reading.get('can_go') or [] if isinstance(x, dict)] if isinstance(reading, dict) else []
    for n in set().union(set(), *(lines_in(r, v['ns']) for r in refs)):
        now = [v['words'][i]['w'] for i in v['info'][n][4]]
        if n in was and 2 * len(set(now) & set(was[n])) < min(len(set(now)), len(set(was[n]))):
            return True
    return False


def before_move(pdir):
    """arrange.py is about to give the lines other numbers: is his list good for the lines as they are? None: there is none."""
    doc, reading = load_json(path_of(pdir)), load_json(Path(pdir) / 'read' / 'shorten.json')
    if not doc or not reading or not target_of(_project(pdir)):
        return None
    return doc.get('sig') == sig(whole(pdir), reading, doc['target'])


def after_move(pdir, good, line_map):
    """The same reading and the same list with the new line numbers."""
    if good is None:
        return
    def lines(refs):
        ns = {line_map.get(n, n) for r in _refs(refs) if span(r) for n in range(span(r)[0], span(r)[1] + 1) if n in line_map}
        return [ref(a, b) for a, b in runs(ns, sorted(ns | set(range(min(ns), max(ns) + 1))))] if ns else []
    f = Path(pdir) / 'read' / 'shorten.json'
    reading, doc, project = load_json(f), load_json(path_of(pdir)), _project(pdir)
    for x in reading.get('can_go') or []:
        x.update({k: lines(x[k]) for k in ('lines', 'stays') if x.get(k)})
    reading['together'] = [lines(x.get('lines') if isinstance(x, dict) else x) for x in reading.get('together') or []]
    reading['must_stay'] = [{**(x if isinstance(x, dict) else {}), 'lines': lines(x.get('lines') if isinstance(x, dict) else x)}
                            for x in reading.get('must_stay') or []]
    save_json(f, reading)
    for r in doc['rows']:
        r.update(set=sorted({line_map.get(n, n) for n in r['set']}), stays=sorted({line_map.get(n, n) for n in r['stays']}), lines=lines(r['lines']))
    doc.update({k: lines(doc[k]) for k in ('kept_by_him', 'taken_by_him') if doc.get(k)})
    for r in (project.get('shortened') or {}).get('out') or []:
        r['lines'] = lines(r['lines'])
    if project.get('shortened'):
        save_json(Path(pdir) / 'project.json', project)
    v = whole(pdir)
    input_file(pdir, v, doc['target'])
    save_json(path_of(pdir), {**doc, **({'sig': sig(v, reading, doc['target']), 'before_yes': before_yes(pdir, v, reading)} if good else {})})


# ---------------------------------------------------------------- the rules: what is never offered, what goes together

def never(pdir, v, reading, kept=()):
    """{line: why it is never on the list}."""
    from .actions import GOODBYES
    from .storyboard import hook_parts
    out, rows = {}, v['rows']
    total = rows[-1]['b'] if rows else 0.0
    words = v['words']
    for r in rows:
        if r['a'] < OPENING_S:
            out[r['n']] = 'the opening'
        text = ' '.join(words[i]['w'] for i in r['ws']).lower()
        if r['b'] > total - GOODBYE_S or r['a'] > total - GOODBYE_FROM_S and any(g in text for g in GOODBYES):
            out.update({x['n']: 'the goodbye' for x in rows if x['a'] >= r['a']})
    op = _openings(v)
    hooks = hook_parts(op) if op else (load_json(Path(pdir) / 'read' / 'reader.json', {}) or {}).get('hooks') or []
    for p in hooks:
        a, b = span(p.get('from')), span(p.get('to', p.get('from')))
        for n in lines_in(ref(a[0], b[0]), v['ns']) if a and b else ():
            out.setdefault(n, 'the teaser plays it' if op else 'it could open the video')
    for x in reading.get('must_stay') or []:
        refs, why = (x.get('lines'), x.get('why')) if isinstance(x, dict) else (x, '')
        out.update({n: why or 'he said it must stay' for n in lines_in(refs, v['ns'])})
    out.update({n: KEPT for n in lines_in(list(kept), v['ns'])})
    return out


def pairs(v, reading, marks):
    """The lines that go or stay together: what the helper named, and every setup with its punchline."""
    out = [lines_in(x.get('lines') if isinstance(x, dict) else x, v['ns']) for x in reading.get('together') or []]
    for k, n in enumerate(v['ns']):
        if (marks.get(n) or ('',))[0] == 'punchline':
            before = v['ns'][max(0, k - JOKE_LINES):k]
            setup = next((i for i, m in enumerate(before) if (marks.get(m) or ('',))[0] == 'setup'), None)
            if setup is not None:
                out.append({n, *before[setup:]})
    return [g for g in out if len(g) > 1]


def half_sentences(lines, v):
    """Where a stretch starts or ends in the middle of a sentence: [what to say]."""
    out = []
    for a, b in runs(set(lines), v['ns']):
        i, j = v['by'][a], v['by'][b]
        if i > 0 and not clean_break(v['words'], v['rows'][i - 1], v['rows'][i]):
            out.append(f"it starts in the middle of a sentence (L{v['ns'][i - 1]} goes straight on into L{a})")
        if j + 1 < len(v['rows']) and not clean_break(v['words'], v['rows'][j], v['rows'][j + 1]):
            out.append(f"it ends in the middle of a sentence (L{b} goes straight on into L{v['ns'][j + 1]})")
    return out


def _l(lines, v):
    return ', '.join(ref(*x) for x in runs(set(lines), v['ns']))


def fitted(v, reading, held, groups, marks):
    """The helper's stretches made safe -> (rows, notes for Claude, problems). A pair is made whole here; where a stretch would get
    smaller its words ("what", "why") might no longer be true, so that is a problem to mend in the reading."""
    rows, notes, problems = [], [], []
    taken = set().union(set(), *(lines_in(x.get('lines'), v['ns']) for x in reading['can_go']))
    for x in reading['can_go']:
        lines, what = lines_in(x['lines'], v['ns']), str(x['what']).strip().rstrip('.')
        if not lines:                                   # (cut since the reading)
            continue
        kept = {n for n in lines if held.get(n) == KEPT}
        if kept:                                        # he said keep: not offered a second time
            lines -= kept
            if not lines:
                continue
            notes.append(f'{_l(kept, v)} stay, he kept them (in "{what}"): are its words still true?')
        inside = lines & set(held)
        if inside:
            problems.append(f'"{what}": {_l(inside, v)} can\'t go ({held[min(inside)]}): leave them out of its lines')
            continue
        whole_pair = set(lines)
        for _ in range(4):                              # (a pair can pull in a line that has a pair of its own)
            for g in groups:
                if whole_pair & g:
                    whole_pair |= g
        more = whole_pair - lines
        if more:
            if more & (set(held) | taken):
                problems.append(f'"{what}": {_l(more, v)} belong(s) with it (a joke or a question with its answer) and '
                                f"{'stays' if more & set(held) else 'is in another stretch'}: both or none")
                continue
            notes.append(f'{_l(more, v)} go(es) with "{what}": they belong together')
            lines = whole_pair
        half = half_sentences(lines, v)
        if half:
            problems += [f'"{what}" ({_l(lines, v)}): {h}: move its edge to the end of a sentence, or drop it' for h in half]
            continue
        joke = any((marks.get(n) or ('',))[0] == 'punchline' for n in lines)
        rows.append({'set': sorted(lines), 'lines': [ref(*r) for r in runs(lines, v['ns'])], 'what': what,
                     'reason': x['reason'], 'weight': x['weight'], 'say': str(x.get('why') or '').strip().rstrip('.'),
                     'stays': sorted(lines_in(x.get('stays'), v['ns']) - lines), 'loses': str(x.get('loses') or '').strip().rstrip('.'),
                     'joke': joke, 'warn': joke or x['reason'] == 'real_point' or x['weight'] >= HURTS})
    return rows, notes, problems


def clash(r, others):
    """The rows that would leave together with the place where the viewer still gets this one (or the other way round)."""
    return [o for o in others if o is not r and (set(r['set']) & set(o['stays']) or set(o['set']) & set(r['stays']))]


def pick(v, rows, goal, his=()):
    """The lightest first until the video is short enough, then back in what isn't needed, and a smaller one where it does (his:
    the rows he took himself, they stay ticked). -> (chosen rows, the length)."""
    chosen, length = list(his), seconds(v, his) if his else v['now']
    for r in sorted((r for r in rows if not r['warn'] and r not in chosen), key=lambda r: (r['weight'], -r['secs'])):
        if length <= goal:
            break
        if not clash(r, chosen):
            chosen.append(r)
            length = seconds(v, chosen)
    if length <= goal:
        for r in sorted((r for r in chosen if r not in his), key=lambda r: (-r['weight'], r['secs'])):
            less = [x for x in chosen if x is not r]
            t = seconds(v, less)
            if t <= goal:
                chosen, length = less, t
        for r in sorted((r for r in chosen if r not in his), key=lambda r: (-r['weight'], -r['secs'])):
            less = [x for x in chosen if x is not r]
            for x in sorted((x for x in rows if not x['warn'] and x not in chosen and x['weight'] <= r['weight'] and x['secs'] <= r['secs'] - SWAP_S
                             and length + r['secs'] - x['secs'] <= goal and not clash(x, less)), key=lambda x: (x['weight'], x['secs'])):
                t = seconds(v, less + [x])
                if t <= goal:
                    chosen, length = less + [x], t
                    break
    return sorted(chosen, key=lambda r: (r['warn'], r['weight'], -r['secs'])), length


def sig(v, reading, target):
    body = [[r['n'], ' '.join(v['words'][k]['w'] for k in r['ws'])] for r in v['rows']]
    return hashlib.md5(json.dumps([body, reading, target], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def before_yes(pdir, v, reading):
    """What else the list hangs on until his yes: the reader's jokes, the lines that stay, the teaser's length. (After it only the lines, the
    reading and the length count: "bring 5 back" is about the list he said yes to.)"""
    from .reader import line_marks
    marks = sorted((n, m[0]) for n, m in line_marks(pdir).items() if m[0] in ('setup', 'punchline'))
    return hashlib.md5(json.dumps([marks, sorted(never(pdir, v, reading)), round(v['now'])]).encode()).hexdigest()[:12]


def _mend(problems):
    for p in problems:
        print(f'PROBLEM {p}')
    die('mend read/shorten.json (you, or the helper that wrote it), then run this again; nothing was cut')


def make(pdir, v, reading, target, kept=(), taken=()):
    """The offer -> shorten.json's content."""
    from .reader import line_marks
    marks = line_marks(pdir)
    held = never(pdir, v, reading, kept)
    rows, notes, problems = fitted(v, reading, held, pairs(v, reading, marks), marks)
    if problems:
        _mend(problems)
    for r in rows:
        r['secs'] = round(v['now'] - seconds(v, [{**r, 'n': 0, 'why': ''}]), 2) if r.get('set') else 0.0
    small = [r for r in rows if r['secs'] < LEAST_S]
    notes += [f"\"{r['what']}\" is off the list: only {r['secs']:.1f} s" for r in small]
    rows = [r for r in rows if r not in small]
    for r in rows:
        r['why'] = why(v, r)
        r['n'] = 0
    goal = target * CLOSE
    mine = lines_in(list(taken), v['ns'])
    chosen, length = pick(v, rows, goal, [r for r in rows if set(r['set']) <= mine])
    costs = sorted((r for r in rows if r['warn'] and not clash(r, chosen)), key=lambda r: (r['weight'], -r['secs'])) if length > goal else []
    rest = sorted((r for r in rows if r not in chosen and r not in costs), key=lambda r: (r['warn'], r['weight'], -r['secs']))
    for n, r in enumerate(chosen + costs + rest, 1):
        r.update(n=n, take=r in chosen, picked=r in chosen)     # picked: what code ticked, before he changed it
    return {'version': 1, 'made': datetime.now().isoformat(timespec='seconds'), 'sig': sig(v, reading, target), 'target': target,
            'says': str(reading.get('short_version') or '').strip(), 'limit': length > goal, 'kept_by_him': list(kept),
            'taken_by_him': list(taken), 'before_yes': before_yes(pdir, v, reading),
            'rows': chosen + costs + rest, 'notes': notes}


# ---------------------------------------------------------------- how he reads it

def _home(v):
    """The name of the recording most lines are from: its times stand alone."""
    sources = v['project'].get('sources') or []
    files = [sources[v['words'][r['ws'][0]].get('part', 0)].get('name') for r in v['rows'] if sources]
    return max(set(files), key=files.count) if files else None


def at(v, n, full=False):
    """Where line n is in his own recording: "7:40", and "1:05 in your 3:13 video" for another file (or `full`)."""
    sources = v['project'].get('sources') or []
    t = v['words'][v['info'][n][0]]['s']
    if not sources:
        return own_clock(t)
    src, own = own_time(sources, t)
    return own_where(sources, t) if full or src.get('name') != _home(v) else own_clock(own)


def why(v, r):
    if r['reason'] == 'said_before' and r['stays']:
        first = v['info'][r['stays'][0]][2] < v['info'][r['set'][0]][2]
        return f"said {'before' if first else 'again later'}, at {at(v, r['stays'][0])}"
    return r['say'] or REASONS[r['reason']]


def _loses(r):
    return r['loses'] or ('a joke goes with it' if r['joke'] else r['say'] or 'it hurts the video')


def length_with(v, doc):
    return seconds(v, [r for r in doc['rows'] if r['take']])


def _long(s):
    return own_clock(s) if s >= 60 else f'{s:.0f} s'


def _nums(rows):
    ns = [str(r['n']) for r in rows]
    return ' and '.join([', '.join(ns[:-1]), ns[-1]] if len(ns) > 1 else ns)


def owner_lines(v, doc):
    """The list he says yes to: what would go, the least important first, where it is in his recording, why, and the length."""
    rows, goal = doc['rows'], doc['target'] * CLOSE
    take = [r for r in rows if r['take']]
    extra = [k for k, s in (('the teaser', v['front']), ('the end', v['end'])) if s >= 0.5]
    now = f"now {own_clock(v['now'])}" + (f", with {' and '.join(extra)}" if extra else '')
    if v['now'] <= goal:
        return [f"**{own_clock(doc['target'])}:** the video is {own_clock(v['now'])} already: nothing has to go."]
    if not take:
        return [f"**To make it {own_clock(doc['target'])}** ({now}): nothing goes; the full length stays."
                if doc.get('changed') else
                f"**To make it {own_clock(doc['target'])}** ({now}): I found nothing that can go without losing a real point."] + _costs(v, doc, v['now'])
    out = [f"**To make it {own_clock(doc['target'])}** ({now}), this could go, the least important first. Nothing is cut until you say yes.",
           '', '| | What | Where in your recording | Why it can go | Then it is |', '|---|---|---|---|---|']
    first, so_far, last = True, [], v['now']
    for r in take:
        so_far.append(r)
        last = seconds(v, so_far)
        src = own_time(v['project']['sources'], v['words'][v['info'][r['set'][0]][0]]['s'])[0] if v['project'].get('sources') else {}
        where = at(v, r['set'][0], full=first and src.get('name') == _home(v))
        first = first and src.get('name') != _home(v)
        note = f"! {_loses(r)}" if r['warn'] else r['why']
        out.append(f"| {r['n']} | {r['what']} | {where} ({_long(r['secs'])}) | {note} | {own_clock(last)} |")
    out.append('')
    for r in take:                                      # both places of one point ticked: said, never refused
        for o in clash(r, take):
            if r['n'] < o['n']:
                out.append(f"! {r['n']} and {o['n']} say the same thing: with both out, the video no longer says it.")
    out += _costs(v, doc, last)
    if doc.get('says'):
        out.append(f"It still says: {doc['says']}")
    out.append(f"\"Yes\", or \"keep {_nums(take[-2:])}\". The full version ({own_clock(v['now'])}) stays too, as a second timeline in Resolve.")
    return out


def _costs(v, doc, last):
    """The honest limit: what is left to take would cost a real point."""
    goal = doc['target'] * CLOSE
    if last <= goal:
        return []
    take = [r for r in doc['rows'] if r['take']]
    left = [r for r in doc['rows'] if not r['take'] and r['warn'] and not clash(r, take)]
    easy = [r for r in doc['rows'] if not r['take'] and not r['warn'] and not clash(r, take)]
    if easy:                                            # he kept some: they are what is missing, no real point is needed yet
        return [f"That is {own_clock(last - doc['target'])} over {own_clock(doc['target'])}, because {_nums(easy)} stay{'s' if len(easy) == 1 else ''}."]
    out, so_far, names, end = [], list(take), [], last
    for r in left:
        if end <= goal or len(names) >= COSTS_SHOWN:
            break
        so_far.append(r)
        end = seconds(v, so_far)
        names.append(f"{r['n']}. {r['what']} ({at(v, r['set'][0])}, {r['secs']:.0f} s): {_loses(r)}")
    out.append(f"**{own_clock(last)} is the honest limit.** " + (
        f"Shorter costs you real points (say \"take {left[0]['n']} too\" if you want that):" if names else
        'Nothing else can go without breaking the video.'))
    out += names
    if names:
        out.append(f"With {'all of these' if len(names) > 1 else 'it'} out it would be {own_clock(end)}.")
    return out


def plan_lines(pdir):
    """The plan message's part (brief.py): the list waiting for his yes, or [] (always, when he asked for no length)."""
    if not target_of(_project(pdir)) or shortened(pdir):
        return []
    got = offer(pdir, quiet=True)
    return owner_lines(*got) if got else []


def story_line(pdir):
    """The storyboard's line when the video was made shorter, or None."""
    full, short = (load_json(Path(pdir) / f, {}) or {} for f in ('timeline.full.json', 'timeline.json'))
    if not shortened(pdir) or not full or not short:
        return None
    from .timeline import front_frames
    end = {k: short[k] for k in ('hold', 'outro') if short.get(k)}

    def plays(t):
        n = front_frames(t) + sum(int(x.get('len_f') or 0) for x in end.values())
        return own_clock(float(t['duration']) + float(Fraction(n) / rate(t['fps'])))
    n = len(parts_out(pdir))
    return (f"{plays(full)} → {plays(short)}, as you asked: {n} part{'s' if n != 1 else ''} taken out on your yes. The full version stays, "
            'as a second timeline in Resolve. Something back? Say which.')


def parts_out(pdir):
    """The rows that are out of the video now (one he brought back with `keep #n` is not)."""
    from .cut import is_restored
    cut = load_json(Path(pdir) / 'cut.json', {}) or {}
    return {x.get('row') for x in cut.get('extra_removals') or [] if x.get('by') == BY and not is_restored(x, cut.get('restored') or [])}


def lines_out(pdir):
    """The line numbers of what he let go (the plan may still name one: brief.py)."""
    s = shortened(pdir)
    return {n for r in (s or {}).get('out') or [] for x in r['lines'] for n in range(span(x)[0], span(x)[1] + 1)}


def said_near(v, lines, gone=()):
    """What he says before and after a stretch leaves (gone: what else does): [(the lines, words before, words after)]."""
    out = []
    for a, b in runs(set(lines), v['ns']):
        i, j = v['by'][a] - 1, v['by'][b] + 1
        while i >= 0 and v['ns'][i] in gone:
            i -= 1
        while j < len(v['ns']) and v['ns'][j] in gone:
            j += 1
        text = [' '.join(v['words'][k]['w'] for k in v['rows'][x]['ws'][cut]) if 0 <= x < len(v['rows']) else '(the end)'
                for x, cut in ((i, slice(-9, None)), (j, slice(0, 9)))]
        out.append((ref(a, b), *text))
    return out


def to_listen(v, taken, table=None):
    """Lines that may no longer make sense: [(line, why)]."""
    table = table or order_words()
    out, words = [], v['words']
    for a, b in runs(taken, v['ns']):
        i, j = v['by'][a], v['by'][b]
        for x, y in ((i - 1, i), (j, j + 1)):
            if 0 <= x and y < len(v['rows']):
                gap = words[v['rows'][y]['ws'][0]]['s'] - words[v['rows'][x]['ws'][-1]]['e']
                if gap < TIGHT_S and words[v['rows'][y]['ws'][0]].get('part') == words[v['rows'][x]['ws'][-1]].get('part'):
                    out.append((v['ns'][y], 'he goes straight on here, no pause: listen to the join (qa --listen hears it too)'))
        nxt = v['rows'][j + 1] if j + 1 < len(v['rows']) else None
        hit = said(words, nxt['ws'], table, 'answer', start=True) if nxt else None
        if hit:
            out.append((nxt['n'], f'starts with "{hit}", and what it answers is gone' if i else f'starts with "{hit}"'))
        for r in v['rows'][j + 1:]:
            hit = said(words, r['ws'], table, 'back')
            if hit and r['n'] not in taken:
                out.append((r['n'], f'"{hit}": is what he points at still there? ({ref(a, b)} is out)'))
        if any(said(words, v['info'][n][4], table, 'place') for n in taken if a <= n <= b):
            out.append((a, 'names its place ("the second point"): does his counting still work without it?'))
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- the page (the storyboard's own small server)

PAGE_MORE = """
main.rows { display: block; max-width: 860px; } main.rows article { flex-direction: row; gap: 12px; padding: 10px 12px; margin: 0 0 10px; }
main.rows article.off { opacity: .62; } main.rows input { width: 22px; height: 22px; margin: 4px 0 0; accent-color: var(--accent); flex: none; }
main.rows .body { flex: 1; min-width: 0; } main.rows b { font-size: 16px; } main.rows .why { color: var(--muted); margin: 2px 0 4px; }
main.rows .warn { color: #b45309; } main.rows h2 { font-size: 16px; margin: 18px 0 8px; } main.rows .len { color: var(--muted); white-space: nowrap; }
details { font-size: 14px; } details p { margin: 4px 0; } .bar b { font-size: 18px; font-variant-numeric: tabular-nums; }
"""
PAGE_SCRIPT = r"""
const KEY = document.querySelector('meta[name="ek"]').content;
const INFO = JSON.parse(document.getElementById('info').textContent);
const ticks = [...document.querySelectorAll('input[data-n]')], general = document.getElementById('general');
const sent = document.getElementById('sent'), len = document.getElementById('len');
const clock = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
function collect() { return {general: general.value, replies: ticks.map(t => ({n: +t.dataset.n, reply: t.checked ? 'take' : 'keep'}))}; }
function count() {
  let s = INFO.now;
  for (const t of ticks) { if (t.checked) s -= +t.dataset.s; t.closest('article').classList.toggle('off', !t.checked); }
  len.textContent = 'About ' + clock(s) + (s <= INFO.goal ? '' : ' (you asked for ' + clock(INFO.target) + ')');
}
let timer = null;
function keep() {
  count();
  if (!KEY) return;
  clearTimeout(timer);
  timer = setTimeout(() => fetch('/draft', {method: 'POST', headers: {'content-type': 'application/json', 'x-editkaro': KEY},
                                           body: JSON.stringify(collect())}).catch(() => {}), 800);
}
const d = JSON.parse(document.getElementById('draft').textContent || 'null');
if (d) {
  general.value = d.general || '';
  for (const r of d.replies || []) { const t = ticks.find(x => +x.dataset.n === r.n); if (t) t.checked = r.reply === 'take'; }
}
count();
ticks.forEach(t => t.addEventListener('change', keep));
general.addEventListener('input', keep);
async function send(approve) {
  const c = collect();
  if (!approve && !c.general.trim()) { alert('Write what you want changed first, or press "Make it this short".'); return; }
  const body = JSON.stringify({approve: approve, general: c.general, replies: c.replies});
  document.querySelectorAll('.bar button').forEach(b => b.disabled = true);
  if (KEY) {
    try {
      const r = await fetch('/submit', {method: 'POST', headers: {'content-type': 'application/json', 'x-editkaro': KEY}, body});
      if (!r.ok) throw new Error(await r.text());
      sent.textContent = 'Sent. Claude has your answer now; you can close this page.';
      return;
    } catch (e) { sent.textContent = 'Could not send (' + e.message + '): write it in the chat, please.'; }
  } else { sent.textContent = 'Open the page with the link EditKaro printed, or write your answer in the chat.'; }
  document.querySelectorAll('.bar button').forEach(b => b.disabled = false);
}
document.getElementById('ok').addEventListener('click', () => send(true));
document.getElementById('send').addEventListener('click', () => send(false));
"""


def page_dir(pdir):
    return Path(pdir) / 'shorten'


def write_page(pdir, v, doc):
    """shorten/page.html: a tick box a row, the words he would lose, and the length as he ticks."""
    from .storyboard import PAGE_CSS, _json_in_html, video_name
    words, e = v['words'], html.escape
    goal = doc['target'] * CLOSE

    def card(r):
        text = ''.join(f'<p>{e(" ".join(words[i]["w"] for i in v["info"][n][4]))}</p>' for n in r['set'])
        note = f'<span class="warn">{e(_loses(r))}</span>' if r['warn'] else e(r['why'])
        joins = ''.join(f'<p>Then: "... {e(x)}" and right after it "{e(y)} ..."</p>' for _, x, y in said_near(v, r['set']))
        return (f'<article><input type="checkbox" id="r{r["n"]}" data-n="{r["n"]}" data-s="{r["secs"]}"{" checked" if r["take"] else ""}>'
                f'<div class="body"><label for="r{r["n"]}"><b>{r["n"]}. {e(r["what"])}</b></label>'
                f'<div class="why">{e(at(v, r["set"][0], full=True))} · {note}</div>'
                f'<details><summary>What you say there</summary>{text}{joins}</details></div><span class="len">{r["secs"]:.0f} s</span></article>')
    parts = [('Could go, the least important first', [r for r in doc['rows'] if r['take'] and not r['warn']]),
             ('Not needed for this length: stays, unless you tick it', [r for r in doc['rows'] if not r['take'] and not r['warn']]),
             ('Would cost you a real point: stays, unless you tick it', [r for r in doc['rows'] if r['warn']])]
    title = e(f'{video_name(pdir)}: make it {own_clock(doc["target"])}')
    head = ('<div class="how"><p><b>Ticked parts go, the others stay.</b> Nothing is cut before you press the button. The full version '
            f'({own_clock(v["now"])}) stays too, as a second timeline in Resolve.</p></div>')
    info = _json_in_html({'now': round(v['now'], 2), 'target': doc['target'], 'goal': goal})
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<meta name="ek" content=""><title>{title}</title><style>{PAGE_CSS}{PAGE_MORE}</style></head><body><header><h1>{title}</h1>\n'
            f'<p>It plays {own_clock(v["now"])} now.</p>{head}</header><main class="rows">'
            + ''.join(f'<h2>{e(h)}</h2>' + ''.join(card(r) for r in rows) for h, rows in parts if rows)
            + '</main>\n<section class="all"><b>Anything else?</b> (optional)<textarea id="general" placeholder="For example: take out '
            'the part about the songs too"></textarea></section>\n<div class="bar"><b id="len"></b><span id="sent"></span>'
            '<button id="send">Send my note only</button><button id="ok" class="main">Make it this short</button></div>\n'
            f'<script id="info" type="application/json">{info}</script>\n<script id="draft" type="application/json">null</script>\n'
            f'<script>{PAGE_SCRIPT}</script></body></html>')
    page_dir(pdir).mkdir(exist_ok=True)
    f = page_dir(pdir) / 'page.html'
    f.write_text(page, encoding='utf-8')
    return f


def board_of(pdir, port=0, key=None):
    """The page as the storyboard's server knows one (boardserver.Board): his ticks are saved into shorten.json."""
    import secrets
    import threading
    from .boardserver import Board, pick_port

    class List(Board):
        def __init__(self):
            self.pdir, self.first, self.stills = Path(pdir), False, 'none'
            self.page, self.out = page_dir(pdir) / 'page.html', page_dir(pdir) / 'answers.json'
            self.made = {'beats': [{'n': r['n']} for r in (load_json(path_of(pdir), {}) or {}).get('rows') or []], 'name': Path(pdir).name}
            self.port, self.key = port or pick_port(self.pdir, 'shorten'), key or secrets.token_urlsafe(24)
            self.draft, self.sent = page_dir(pdir) / 'draft.json', threading.Event()

        def save(self, answers):
            rec = {'submitted': datetime.now().isoformat(timespec='seconds'), 'approve': answers['approve'], 'general': answers['general'],
                   'take': [r['n'] for r in answers['replies'] if r['reply'] == 'take']}
            save_json(self.out, rec)
            doc = load_json(path_of(pdir))
            for r in doc['rows']:
                r['take'] = r['n'] in rec['take']
            _his(doc)
            save_json(path_of(pdir), {**doc, 'changed': True})
            self.draft.unlink(missing_ok=True)
            return rec
    return List()


def answers_text(pdir):
    r = load_json(page_dir(pdir) / 'answers.json', {}) or {}
    name = Path(pdir).name
    out = [f"HIS ANSWER: {'YES' if r.get('approve') else 'a note, no yes yet'}; out: {', '.join(map(str, r.get('take') or [])) or 'nothing'}"]
    if r.get('general'):
        out.append(f"HIS WORDS: {r['general']}")
    out.append(f'next: python run.py shorten {name} --approve --note "yes (page)"' if r.get('approve') and r.get('take') else
               f'next: nothing ticked: the full length stays: python run.py shorten {name} --no' if r.get('approve') else
               'next: do what his words say (--keep / --take), show him the list again')
    return '\n'.join(out)


def open_page(pdir, browser=True):
    from .boardserver import serve
    got = offer(pdir, quiet=True)
    if not got:
        offer(pdir)                                     # (says what is missing)
        return
    write_page(pdir, *got)
    serve(pdir, open_browser=browser, board=board_of(pdir), what='what could go, with a tick box a row',
          answer=lambda: answers_text(pdir))


# ---------------------------------------------------------------- his yes, and back

def _entries(v, rows):
    """The removals of his yes, checked word by word: exactly the words of these rows leave, none other."""
    from .broll import word_kept
    out = {**v['cut'], 'extra_removals': (v['cut'].get('extra_removals') or []) + removals_for(v, rows)}
    plain = {k: x for k, x in out.items() if k != 'opening' or k in v['plain']}
    leave = {i for r in rows for n in r['set'] for i in v['info'][n][4]}
    before = [word_kept(v['timeline'], w) for w in v['words']]
    for _ in range(2):
        short = _built(v, plain)
        now = [word_kept(short, w) for w in v['words']]
        lost = [i for i, (x, y) in enumerate(zip(before, now)) if x and not y and i not in leave]
        stay = [i for i in leave if now[i]]
        if not lost and not stay:
            return out
        if lost:                                        # a small word next to a stretch ("to", "aur"): it stays
            back = [{'range': [round(v['words'][i]['s'] - 0.02, 3), round(v['words'][i]['e'] + 0.02, 3)], 'by': BY} for i in lost]
            for c in (out, plain):
                c['restored'] = (c.get('restored') or []) + back
    die('not exactly what is on the list would leave (' + ' '.join(v['words'][i]['w'] for i in (lost + stay)[:10])
        + '): nothing was changed (please tell Claude)')


def seen(pdir):
    """The list he has seen -> (v, doc). Anything that changed since (the cut, the reading, the length) stops here with the new
    list: a yes counts only for the list it was said to."""
    def rows(doc):
        return sorted((tuple(r['lines']), r['take'], r['n']) for r in doc['rows'])
    old = load_json(path_of(pdir))
    got = offer(pdir, quiet=True)
    if not got or not old:
        die(f'no list he has seen yet: python run.py shorten {Path(pdir).name}, and show it to him')
    if rows(old) != rows(got[1]):
        report(pdir, *got)
        die('the list changed since he saw it: show him this one (nothing was cut)')
    return got


def approve(pdir, note=''):
    pdir = Path(pdir)
    v, doc = seen(pdir)
    rows = [r for r in doc['rows'] if r['take']]
    if not rows:
        die(f'nothing is ticked: python run.py shorten {pdir.name} --no keeps the full length')
    old = _order_sig(pdir)
    cut = _entries(v, rows)
    now = datetime.now().isoformat(timespec='seconds')
    length = seconds(v, rows)
    if not shortened(pdir):                             # the full one, byte for byte as it is
        shutil.copy2(pdir / 'cut.json', pdir / 'cut.full.json')
    save_json(pdir / 'cut.json', cut)
    project = _project(pdir)
    project['shortened'] = {'at': now, 'target': doc['target'], 'was': round(v['now'], 2), 'now': round(length, 2),
                            'out': [{'n': r['n'], 'lines': r['lines'], 'what': r['what']} for r in rows], **({'note': note} if note else {})}
    save_json(pdir / 'project.json', project)
    save_json(path_of(pdir), {**doc, 'approved': now, **({'said': note} if note else {})})
    print(f"-> {own_clock(v['now'])} -> {own_clock(length)}: {len(rows)} part(s) out, every other word is still there")
    run_cut(pdir)
    _keep_order(pdir, old)
    if (pdir / 'plan.json').exists():
        print(f'-> the B-roll plan was made for the full version: places on lines that left are skipped by themselves. Next: python '
              f'run.py broll {pdir.name} --check, --place, then polish {pdir.name} --build')
    print(f'-> the way back: python run.py shorten {pdir.name} --undo')


def _order_sig(pdir):
    """EK-021: is a story order he hasn't said yes to yet waiting, made for the cut as it is?"""
    from . import arrange
    doc = load_json(arrange.path_of(pdir))
    if not doc or arrange.arranged(pdir) or not (Path(pdir) / 'timeline.json').exists():
        return False
    words, rows = arrange.rows_of(pdir)
    return doc.get('sig') == arrange.sig(rows, words, arrange.topics_of(pdir))


def _keep_order(pdir, valid):
    """The same order he was shown, only without (or again with) the lines of the list."""
    if valid:
        from . import arrange
        words, rows = arrange.rows_of(pdir)
        save_json(arrange.path_of(pdir), {**load_json(arrange.path_of(pdir)), 'sig': arrange.sig(rows, words, arrange.topics_of(pdir))})


def undo(pdir):
    pdir = Path(pdir)
    project = _project(pdir)
    if not project.get('shortened'):
        die(f'nothing was taken out for the length (his answer is "no": python run.py shorten {pdir.name} --no)')
    old = _order_sig(pdir)
    cut, errors = load_cut(pdir)
    if errors:
        die(errors[0])
    full = full_cut(cut)
    if load_json(pdir / 'cut.full.json') == full:
        shutil.copy2(pdir / 'cut.full.json', pdir / 'cut.json')
    else:                                               # changed since (a `keep`, another opening): that stays
        save_json(pdir / 'cut.json', full)
    for f in ('cut.full.json', 'timeline.full.json'):
        (pdir / f).unlink(missing_ok=True)
    for k in ('shortened', 'target_minutes'):
        project.pop(k, None)
    save_json(pdir / 'project.json', project)
    doc = load_json(path_of(pdir))
    if doc:
        doc.pop('approved', None)
        save_json(path_of(pdir), doc)
    print('-> back to the full version')
    run_cut(pdir)
    _keep_order(pdir, old)
    if (pdir / 'plan.json').exists():
        print(f'-> places on the lines that are back count again: python run.py broll {pdir.name} --check')


def no(pdir):
    """He keeps the full length."""
    pdir = Path(pdir)
    if shortened(pdir):
        return undo(pdir)
    project = _project(pdir)
    project.pop('target_minutes', None)
    save_json(pdir / 'project.json', project)
    print('-> the full length stays; nothing was cut')


def keep_full(pdir, project, words, takes, cut, cfg):
    """`cut` made the short version again: the full one next to it, with every later change (cut.full.json, timeline.full.json)."""
    pdir = Path(pdir)
    full = full_cut(cut)
    if load_json(pdir / 'cut.full.json') != full:
        save_json(pdir / 'cut.full.json', full)
    removals = removals_of(full, takes, project['duration'])[0]
    with contextlib.redirect_stdout(io.StringIO()):
        timeline, numbered = build_cut(pdir, project, words, takes, full, cfg, removals)
        if cfg.get('level_voice', True):
            from .finalcheck import level_voice
            try:
                level_voice(pdir, timeline, numbered)
            except (OSError, ValueError, KeyError):
                pass                                    # (the short one said why already)
    save_json(pdir / 'timeline.full.json', timeline)


def after_cut(pdir, project, timeline):
    """`cut`'s last lines when he asked for a length."""
    s = project.get('shortened')
    if s:
        full = load_json(Path(pdir) / 'timeline.full.json', {}) or {}
        return [f"-> this is the short version (he asked for {own_clock(s['target'])}); the full one stays next to it: "
                f"{fmt_ts(float(full.get('duration') or 0))} (cut.full.json; its own timeline in Resolve)"]
    t = target_of(project)
    return [f'-> he asked for {own_clock(t)}: before any B-roll, python run.py shorten {Path(pdir).name}'] if t else []


def for_resolve(pdir, rdir, project, name, use_copies, voices):
    """The full version as a second timeline of the EditKaro button: the clean cut with its opening, no B-roll or finishing
    touches. -> its plan (export.resolve_plan) or None. Also resolve/timeline-full.otio, to import by hand."""
    otio_file = Path(rdir) / 'timeline-full.otio'
    timeline = load_json(Path(pdir) / 'timeline.full.json') if project.get('shortened') else None
    if not timeline:
        otio_file.unlink(missing_ok=True)
        return None, 0
    import opentimelineio as otio
    from . import bgblur
    from .export import otio_timeline, resolve_plan
    from .polish import routine_zooms
    from .teaser import with_look
    from .timeline import with_cold_open
    made = load_json(Path(pdir) / 'timeline.json', {}) or {}
    for mid, m in timeline['media'].items():            # the edit copies `export` just made or found
        for k in ('edit_copy', 'edit_copy_map'):
            if (made.get('media') or {}).get(mid, {}).get(k):
                m[k] = made['media'][mid][k]
    sharp = bgblur.missing(timeline) if bgblur.attach(Path(pdir), timeline) else 0
    zooms = routine_zooms(Path(pdir), timeline)
    if zooms is not None:
        timeline['zooms'] = zooms
    shown = with_look(with_cold_open(timeline), Path(rdir) / 'teaser')[0]
    plan = resolve_plan(shown, name, use_copies, voices)
    plan['timelines'] = {'base': FULL_TIMELINE}
    otio.adapters.write_to_file(otio_timeline(shown, f'{name} full version', use_copies, voices=voices), str(otio_file))
    return plan, sharp


def full_project(pdir):
    """He wants the whole edit on the full version too: a project of its own with everything decided so far, the same project in
    Resolve."""
    pdir = Path(pdir)
    s = shortened(pdir) or die(f'{pdir.name} is not a shortened video: it is the full one already')
    dst = pdir.with_name(f'{pdir.name}-full')
    if dst.exists():
        die(f'{dst.name} is there already: go on with it (python run.py broll {dst.name} --plan)')

    def skip(folder, names):
        top = Path(folder) == pdir
        return [n for n in names if top and (n in OWN_FOLDERS or n in ('shorten.json', 'timeline.json', 'timeline.full.json', 'cut.json',
                                                                      'removals.json', 'review.md', 'timing.jsonl') or n.endswith('.log'))]
    size = sum(f.stat().st_size for f in pdir.rglob('*') if f.is_file() and f.relative_to(pdir).parts[0] not in OWN_FOLDERS)
    free = shutil.disk_usage(pdir).free
    if free < size + 5e9:
        die(f'the second project needs {fmt_size(size)} and only {fmt_size(free)} are free: make room first')
    shutil.copytree(pdir, dst, ignore=skip)
    (dst / 'cut.full.json').replace(dst / 'cut.json')
    project = _project(dst)
    for k in ('shortened', 'target_minutes', 'resolve'):
        project.pop(k, None)
    project.update(name=dst.name, title=project.get('title') or pdir.name)      # (the same title: the same project in Resolve)
    save_json(dst / 'project.json', project)
    run_cut(dst)
    print(f"-> {dst.name}: the full version ({own_clock(s['was'])}) as a project of its own, with your plan and the clips found so far")
    print(f"   What it costs: {own_clock(max(0.0, s['was'] - s['now']))} more to find clips for, then the finishing touches, the critic, the "
          'checks and the storyboard once more for the whole length (about as long as those steps took for the short one, and more)')
    print(f'next: python run.py broll {dst.name} --plan, then as in every full edit; in Resolve it opens in the same project')


# ---------------------------------------------------------------- the command

def offer(pdir, quiet=False):
    """The list: made now, or shorten.json again. -> (the full version, the list) or None (nothing asked, or no reading yet)."""
    pdir = Path(pdir)
    project = _project(pdir)
    target = target_of(project)
    if not target:
        if not quiet:
            print(f'-> he asked for no length: nothing to do (his words "make it 10 minutes": python run.py shorten {pdir.name} --to 10)')
        return None
    if not (pdir / 'timeline.json').exists():
        die(f'the clean cut comes first: python run.py cut {pdir.name}')
    v = whole(pdir)
    old = load_json(path_of(pdir))
    if v['now'] <= target * CLOSE:
        doc = {'target': target, 'rows': [], 'notes': []}
        if not quiet:
            print(owner_lines(v, doc)[0])
            print(f'next: tell him; nothing is cut (python run.py shorten {pdir.name} --no)')
            return None
        return v, doc
    reading = load_json(pdir / 'read' / 'shorten.json')
    if reading and other_lines(pdir, v, reading):
        (pdir / 'read' / 'shorten.json').replace(pdir / 'read' / 'shorten-before.json')
        print('-> the lines have other numbers since the reading (parts moved, or a new transcript): it is read again')
        reading = None
    if not reading:
        if not quiet:
            out, tokens = input_file(pdir, v, target)
            print(f"-> {own_clock(v['now'])} now, he asked for {own_clock(target)}. The lines for one reading: {out} (about {tokens} "
                  'tokens, no pictures)')
            print('next: one editkaro-video-reader helper ("Length only. Input: '
                  f'output/{pdir.name}/read/shorten-input.txt"), then  python run.py shorten {pdir.name}')
        return None
    problems = check_reading(reading, v)
    if problems:
        _mend(problems)
    if old and old.get('sig') == sig(v, reading, target) and (shortened(pdir) or old.get('before_yes') == before_yes(pdir, v, reading)):
        doc = old
    else:
        if old and old.get('rows') and not quiet:
            print('-> the cut, the reading or the length changed: a new list')
        doc = make(pdir, v, reading, target, (old or {}).get('kept_by_him') or (),
                   (old or {}).get('taken_by_him') or ())
        save_json(path_of(pdir), doc)
    if not quiet:
        report(pdir, v, doc)
    return v, doc


def report(pdir, v, doc):
    """The list as he reads it, then what Claude checks before showing it."""
    s = shortened(pdir)
    if s:
        print(f"-> made shorter on {s['at'][:16]}: {own_clock(s['was'])} -> {own_clock(s['now'])} (undo: python run.py shorten {Path(pdir).name} --undo)")
    print('\n'.join(owner_lines(v, doc)))
    take = [r for r in doc['rows'] if r['take']]
    out = set().union(set(), *(set(t['set']) for t in take))
    print('\nFOR CLAUDE (read each join: does it still make sense? A row that leaves a hole: --keep it):')
    for r in doc['rows']:
        if r is next((x for x in doc['rows'] if not x['take']), None):
            print('   not ticked:')
        say = '' if r['take'] else f" {r['what']} ({r['secs']:.0f} s{', a real point' if r['warn'] else ''}):"
        for where, x, y in said_near(v, r['set'], out):
            print(f"   {r['n']:>2} [{r['weight']}] {where:<10}{say} ... {x}  ||  {y} ...")
    for n in doc.get('notes') or []:
        print(f'NOTE {n}')
    for n, text in to_listen(v, set().union(set(), *(set(r['set']) for r in take))):
        print(f'CHECK L{n} {text}')
    name = Path(pdir).name
    print(f'next: show him the list as it is (or the page: python run.py shorten {name} --open, in the background). His yes: python run.py '
          f'shorten {name} --approve --note "<his words>"; "keep 2 and 5": --approve --keep 2,5')


def _his(doc):
    """His own ticks, by their lines: a list made again (another length, one more part) keeps them."""
    for key, take in (('kept_by_him', False), ('taken_by_him', True)):
        now = {x for r in doc['rows'] if r['take'] != take for x in r['lines']}
        mine = [x for r in doc['rows'] if r['take'] == take and r.get('picked') != take for x in r['lines']]
        doc[key] = [x for x in dict.fromkeys([*(doc.get(key) or []), *mine]) if x not in now]


def change(pdir, keep=(), take=()):
    """His "keep 2 and 5" / "take 7 too"."""
    v, doc = seen(pdir)
    known = {r['n'] for r in doc['rows']}
    bad = [n for n in (*keep, *take) if n not in known]
    if bad:
        die(f"there is no number {', '.join(map(str, bad))} on the list (1-{max(known or {0})})")
    for r in doc['rows']:
        r['take'] = r['n'] in take or r['take'] and r['n'] not in keep
    _his(doc)
    said = [x for r in doc['rows'] if r['n'] in keep for x in r['lines']]
    doc['kept_by_him'] = list(dict.fromkeys([*doc['kept_by_him'], *said]))
    doc['changed'] = True
    save_json(path_of(pdir), doc)
    return v, doc


def numbers(text):
    try:
        return [int(x) for x in re.split(r'[,\s#]+', text or '') if x and x != 'and']
    except ValueError:
        die(f'{text!r}: give the numbers of the rows, like 2,5')


def main():
    ap = argparse.ArgumentParser(prog='run.py shorten', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--to', metavar='MINUTES', help='the length he asked for: 10, or 10:30')
    ap.add_argument('--keep', metavar='2,5', help='these rows stay')
    ap.add_argument('--take', metavar='7', help='these rows go as well')
    ap.add_argument('--open', action='store_true', help='the list as a page with tick boxes (in the background: it ends when he presses)')
    ap.add_argument('--no-browser', action='store_true', help='--open: print the link only')
    ap.add_argument('--approve', action='store_true', help='his yes: the ticked rows go')
    ap.add_argument('--note', default='', help='his words with the yes (kept)')
    ap.add_argument('--no', action='store_true', help='he wants the full length')
    ap.add_argument('--undo', action='store_true', help='back to the full version')
    ap.add_argument('--full', action='store_true', help='the whole edit for the full version too: a second project')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.undo:
        return undo(pdir)
    if a.no:
        return no(pdir)
    if a.full:
        return full_project(pdir)
    if a.to:
        s = parse_minutes(a.to) or die(f'{a.to!r} is not a length: 10 (minutes) or 10:30')
        project = _project(pdir)
        if parse_minutes(project.get('target_minutes')) != s:
            project['target_minutes'] = a.to.strip() if ':' in a.to else (int(s // 60) if s % 60 == 0 else round(s / 60, 3))
            save_json(pdir / 'project.json', project)
    if a.keep or a.take:
        got = change(pdir, numbers(a.keep), numbers(a.take))
        if not a.approve:
            return report(pdir, *got)
    if a.approve:
        return approve(pdir, a.note)
    if a.open:
        return open_page(pdir, not a.no_browser)
    offer(pdir)


if __name__ == '__main__':
    main()
