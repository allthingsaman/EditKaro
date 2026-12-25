"""Story order (EK-021): put a video in order by topic, only when the owner asks for it.

    python run.py arrange <project>            the offer: which topic plays when, which later thoughts move to their topic,
                                               the opening's lines -> arrange.json and a short list; nothing changes
    python run.py arrange <project> --approve  his yes: the video plays in that order (the decisions are carried over, the
                                               cut is made again)
    python run.py arrange <project> --undo     back to the order before it (as recorded)

What it is for: a talk where a thought about the first topic comes at the end, or a video recorded in several parts. The
lines of a topic then play together, a later thought right after the lines it adds to, and the opening can be 3-6 short
lines from different topics, like a trailer.

How: a helper that reads every line names the topics (read/reader.json "topics", or read/topics.json); this file does
the rest: every kept line plays once, no sentence is split, and lines that point at their old place ("as I said before",
data/order_words.txt) are listed for Claude. The offer is arrange.json: Claude may change its "order" and "opening" and run
the first command again to check it. After the yes the recording's stretches play in the new order (move.py: the files are
never changed) and every take decision goes along: exactly the same words stay in the video. That is checked, and when it
is not so, everything is put back.

Off unless asked: project.json "arrange": true (this video) or settings "arrange": true (offered for every video) makes the
reader name the topics; without his --approve no edit is ever rearranged."""
import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from .common import (ROOT, die, fmt_ts, is_sentence_end, load_json, norm_token, own_clock, own_files,
                     own_time, own_video, part_zero, project_dir, save_json,
                     settings, sound_key)
from . import move
from .broll import word_kept
from .cut import SHORTER, build as build_cut, check as check_cut_json, load_all, load_cut, removals_of, run as run_cut
from .takes import TAKE_KINDS
from .timeline import overlap, removed_mask

EPS = 1e-3
CLEAN_PAUSE_S = 0.6           # two lines can be parted where a sentence ends or he stops this long ...
JOIN_LINES = 3                # ... else the next line goes with the sentence it belongs to (at most this many lines)
CUT_PAUSE_S = 0.3             # the recording is cut in the first stop this long after a topic's last kept word
SAME_TAKE_S = 0.25            # a take is the same one after the move when its edges are this close
FAR_S = 60.0                  # two takes this far apart before the move were never weighed against each other
OPENING_LINES = (3, 6)
SHOWN_TOPICS = 8              # his list: at most 12 lines
ROLES = ('start', 'end')
CARRIED = 'checked before the story order was changed'
LATER_FILES = ('plan.json', 'polish.json')          # made for the old order (B-roll, the finishing touches)


def asked(pdir):
    """Did he ask for it (this video, or every video)?"""
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    return bool(p.get('arrange', settings().get('arrange', False)))


def arranged(pdir):
    return (load_json(Path(pdir) / 'project.json', {}) or {}).get('arranged')


def path_of(pdir):
    return Path(pdir) / 'arrange.json'


# ---------------------------------------------------------------- the lines that stay, the topics

def rows_of(pdir):
    """(words, [{n, ws, a, b}]): the lines of the clean cut in the order they play now."""
    from .polish import _lines
    timeline = load_json(Path(pdir) / 'timeline.json')
    if not timeline:
        die(f'no timeline.json: make the clean cut first (python run.py cut {Path(pdir).name})')
    words, rows = _lines(Path(pdir), timeline)
    return words, [{'n': ln['n'], 'ws': ws, 'a': a, 'b': b} for ln, ws, a, b in rows]


def span(ref):
    """"L10-L24" (or "L10") -> (10, 24), or None."""
    m = re.fullmatch(r'\s*L?(\d+)\s*(?:[-–]\s*L?(\d+))?\s*', str(ref or ''), re.I)
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2) or m.group(1))
    return (a, b) if a <= b else (b, a)


def ref(a, b):
    return f'L{a}' if a == b else f'L{a}-L{b}'


def _refs(x):
    return x if isinstance(x, list) else [x] if x else []


def topics_of(pdir):
    """The topics as the helper wrote them, each with its place in the "story" (the order it would play them), or []."""
    d = Path(pdir) / 'read'
    for name in ('topics.json', 'reader.json'):
        doc = load_json(d / name, {}) or {}
        if doc.get('topics'):
            return with_story(doc['topics'], doc.get('story'))
    return []


def with_story(topics, story):
    at = {str(x).strip().lower(): k for k, x in enumerate(story or [])}
    return [{**t, 'plays': at.get(str(t.get('name')).strip().lower())} if story and isinstance(t, dict) else t for t in topics]


def check_topics(topics, ns):
    """Problems in what the helper wrote. ns: the line numbers of the clean cut."""
    problems, owner, names = [], {}, set()
    if not isinstance(topics, list) or not all(isinstance(t, dict) for t in topics):
        return ['"topics" must be a list of {"name": "...", "lines": ["L1-L9"]}']
    for t in topics:
        name = str(t.get('name') or '').strip()
        if not name:
            problems.append('a topic without a "name"')
        elif name.lower() in names:
            problems.append(f'topic "{name}" is there twice: put its lines together')
        names.add(name.lower())
        if t.get('role') not in (None, '', *ROLES):
            problems.append(f'topic "{name}": role is {" or ".join(ROLES)}, or left out')
        if 'plays' in t and t['plays'] is None:
            problems.append(f'topic "{name}" is not in "story" (every topic\'s name, as written, in the order they play)')
        spans = [span(r) for r in _refs(t.get('lines'))]
        if not spans or None in spans:
            problems.append(f'topic "{name}": "lines" must be a list like ["L10-L24", "L61-L66"]')
            continue
        mine = [n for a, b in spans for n in range(a, b + 1) if n in ns]
        if not mine:
            problems.append(f'topic "{name}": none of its lines is in the clean cut')
        for n in mine:
            if owner.setdefault(n, name) != name:
                problems.append(f'L{n} is in two topics ("{owner[n]}" and "{name}")')
    return problems


# ---------------------------------------------------------------- the offered order

def clean_break(words, x, y):
    """May the line after row x play somewhere else? A sentence ends there, he stops, or another recording starts."""
    w, nxt = words[x['ws'][-1]], words[y['ws'][0]]
    return is_sentence_end(w['w']) or nxt.get('part', 0) != w.get('part', 0) or nxt['s'] - w['e'] >= CLEAN_PAUSE_S


def order_of(topics, rows, words):
    """-> (the line numbers in the order they should play, {line: topic}, notes for Claude)."""
    ns = [r['n'] for r in rows]
    owner, notes = {}, []
    for t in topics:
        for a, b in filter(None, (span(r) for r in _refs(t.get('lines')))):
            for n in range(a, b + 1):
                if n in ns:
                    owner.setdefault(n, t['name'])
    if not owner:
        return ns, {}, notes
    left, last = [], next(owner[n] for n in ns if n in owner)
    for n in ns:                                        # a line the reader named nowhere stays with the line before it
        if n not in owner:
            owner[n] = last
            left.append(f'L{n}')
        last = owner[n]
    if left:
        notes.append(f"{', '.join(left[:12])}{' ...' if len(left) > 12 else ''}: in no topic, they stay with the line before")
    run = 0
    for x, y in zip(rows, rows[1:]):                    # never inside a sentence
        if owner[x['n']] != owner[y['n']] and not clean_break(words, x, y) and run < JOIN_LINES:
            notes.append(f"L{y['n']} goes with L{x['n']} (\"{owner[x['n']]}\"): one sentence")
            owner[y['n']] = owner[x['n']]
            run += 1
        else:
            run = 0
    first = {}
    for n in ns:
        first.setdefault(owner[n], n)
    role = {t['name']: t.get('role') for t in topics}
    plays = {t['name']: t.get('plays') for t in topics}
    names = sorted(first, key=lambda k: ({'start': 0, 'end': 2}.get(role.get(k), 1), plays.get(k) or 0, first[k]))
    out = []
    for name in names:
        t = next(t for t in topics if t['name'] == name)
        mine = [n for n in ns if owner[n] == name]
        for late in t.get('late') or []:                # a later thought right after the line it adds to
            s, after = span(late.get('lines')), span(late.get('after'))
            block = [n for n in mine if s and s[0] <= n <= s[1]]
            if not block or not after or after[1] not in mine or after[1] in block:
                continue
            rest = [n for n in mine if n not in block]
            k = rest.index(after[1]) + 1
            by = {r['n']: r for r in rows}
            while k < len(rest) and not clean_break(words, by[rest[k - 1]], by[rest[k]]):
                k += 1
            mine = rest[:k] + block + rest[k:]
        out += mine
    return out, owner, notes


def stretches(order, ns):
    """The new order as runs of lines that also follow each other in the recording: [[first, last], ...]."""
    at = {n: k for k, n in enumerate(ns)}
    out = []
    for n in order:
        if out and at[n] == at[out[-1][1]] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def played(rows, order):
    """{line: (first word, last word, start, end, every kept word)} with the times the lines have in this order."""
    by, t, out = {r['n']: r for r in rows}, 0.0, {}
    follows = {x['n']: y for x, y in zip(rows, rows[1:])}
    for k, n in enumerate(order):
        r = by[n]
        out[n] = (r['ws'][0], r['ws'][-1], t, t + r['b'] - r['a'], r['ws'])
        nxt = follows.get(n)
        t += r['b'] - r['a'] + (max(0.0, nxt['a'] - r['b']) if nxt and order[k + 1:k + 2] == [nxt['n']] else 0.3)
    return out


def opening_of(topics, hooks, info, words, order, owner):
    """The trailer: up to 6 short lines, each from another topic, the strongest first, as long as an opening may be."""
    from .storyboard import COLD_OPEN_FROM_S, hook_limit, hook_span
    role = {t['name']: t.get('role') for t in topics}
    found = []
    for t in topics:
        for b in _refs(t.get('best')):
            b = b if isinstance(b, dict) else {'line': b}
            s = span(b.get('line'))
            if s:
                found.append((-float(t.get('strength') or 1), {'from': f'L{s[0]}', 'to': f'L{s[1]}',
                                                               **({'say': b['say']} if b.get('say') else {})}))
    found.sort(key=lambda x: x[0])
    found += [(0, {'from': h.get('from'), 'to': h.get('to', h.get('from'))}) for h in hooks or []]
    out, used, total, most = [], set(), 0.0, hook_limit(info)
    for _, p in found:
        a, b = span(p['from']), span(p['to'])
        if not a or not b or a[0] not in info or b[0] not in info or role.get(owner.get(a[0])) == 'end':
            continue
        run = order[order.index(a[0]):order.index(b[0]) + 1]
        got = hook_span(p, info, words) if run == [n for n in sorted(info) if a[0] <= n <= b[0]] else None
        if not got or owner.get(a[0]) in used or got[2] < COLD_OPEN_FROM_S or not 1.0 <= got[3] - got[2] <= most - total:
            continue
        out.append(p)
        used.add(owner.get(a[0]))
        total += got[3] - got[2]
        if len(out) == OPENING_LINES[1]:
            break
    if len(out) < OPENING_LINES[0]:
        return None
    return {'kind': 'cold_open', 'what': 'short lines from your topics, like a trailer', 'parts': out}


def order_words(path=None):
    """data/order_words.txt -> {kind: [tuple of sound keys]}."""
    out = {}
    path = Path(path or ROOT / 'data' / 'order_words.txt')
    for ln in path.read_text(encoding='utf-8').splitlines() if path.exists() else []:
        kind, _, phrase = ln.split('#', 1)[0].partition(':')
        keys = tuple(k for k in (sound_key(norm_token(t)) for t in phrase.split()) if k)
        if keys:
            out.setdefault(kind.strip().lower(), []).append(keys)
    return out


def said(words, ws, table, kind, start=False):
    """The words of a line (ws: its kept words) that are a phrase of this kind (order_words), or None. start: its first words."""
    ks = [i for i in ws if sound_key(norm_token(words[i]['w']))]
    keys = [sound_key(norm_token(words[i]['w'])) for i in ks]
    for ph in table.get(kind) or []:
        for i in range(1 if start else max(0, len(keys) - len(ph) + 1)):
            if tuple(keys[i:i + len(ph)]) == ph:
                return ' '.join(words[j]['w'] for j in ks[i:i + len(ph)]).strip(' ,.')
    return None


def to_listen(rows, words, order, table=None):
    """Lines that may no longer fit where they play: [(line, why)]."""
    table = table or order_words()
    ns = [r['n'] for r in rows]
    by, new_at = {r['n']: r for r in rows}, {n: k for k, n in enumerate(order)}
    before = dict(zip(order[1:], order))
    was = dict(zip(ns[1:], ns))
    moved = {n for a, b in stretches(order, ns) for n in ns if a <= n <= b and before.get(a) != was.get(a)}
    out = []

    def says(n, kind, start=False):
        return said(words, by[n]['ws'], table, kind, start)
    for k, n in enumerate(ns):
        late = [m for m in ns[:k] if new_at[m] > new_at[n]]                # said before it, now after it
        hit = says(n, 'back')
        if hit and late:
            out.append((n, f'"{hit}": lines said before it now play after it ({ref(late[0], late[0])} ...)'))
        for kind, why in (('late', 'says it comes late'), ('place', 'names its own place in the video')):
            hit = says(n, kind)
            if hit and (late or kind == 'place' and n in moved):
                out.append((n, f'"{hit}": {why}'))
        hit = says(n, 'answer', start=True) if before.get(n) != was.get(n) and before.get(n) else None
        if hit:
            out.append((n, f'starts with "{hit}": now after L{before[n]}, not after L{was[n]}' if was.get(n) else
                        f'starts with "{hit}"'))
    return out


def sig(rows, words, topics):
    body = [[r['n'], ' '.join(words[k]['w'] for k in r['ws'])] for r in rows]
    return hashlib.md5(json.dumps([body, topics], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def make(pdir):
    """The offer, from the topics -> arrange.json's content."""
    words, rows = rows_of(pdir)
    topics = topics_of(pdir)
    ns = [r['n'] for r in rows]
    problems = check_topics(topics, set(ns))
    if problems:
        for p in problems:
            print(f'PROBLEM {p}')
        die('fix the topics (read/topics.json, or "topics" in read/reader.json), then run this again')
    order, owner, notes = order_of(topics, rows, words)
    hooks = (load_json(Path(pdir) / 'read' / 'reader.json', {}) or {}).get('hooks')
    opening = opening_of(topics, hooks, played(rows, order), words, order, owner)
    doc = {'version': 1, 'made': datetime.now().isoformat(timespec='seconds'), 'sig': sig(rows, words, topics),
           'order': [], 'opening': opening, 'notes': notes}
    for a, b in stretches(order, ns):
        run = order[order.index(a):order.index(b) + 1]
        for n in run:                                   # a run can hold the end of one topic and the start of the next
            if doc['order'] and doc['order'][-1]['topic'] == owner[n] and n != a:
                doc['order'][-1]['_'][1] = n
            else:
                doc['order'].append({'topic': owner[n], '_': [n, n]})
    for x in doc['order']:
        x['lines'] = ref(*x.pop('_'))
    return doc


def order_in(doc, ns):
    """The line numbers in the order arrange.json gives."""
    out = []
    for x in doc.get('order') or []:
        s = span(x.get('lines'))
        out += [n for n in ns if s and s[0] <= n <= s[1]]
    return out


def check(doc, rows, words):
    """What is wrong with an arrange.json (Claude may have changed it)."""
    from .storyboard import check_opening
    ns = [r['n'] for r in rows]
    by = {r['n']: r for r in rows}
    order = order_in(doc, ns)
    problems = [f'order: {x.get("lines")!r} is not lines like "L10-L24"' for x in doc.get('order') or [] if not span(x.get('lines'))]
    problems += [f'order: {x.get("lines")} has no "topic"' for x in doc.get('order') or [] if not str(x.get('topic') or '').strip()]
    twice = sorted({n for n in order if order.count(n) > 1})
    missing = [n for n in ns if n not in order]
    if twice:
        problems.append('played twice: ' + ', '.join(f'L{n}' for n in twice[:12]))
    if missing:
        problems.append('left out: ' + ', '.join(f'L{n}' for n in missing[:12]) + ' (every line of the clean cut plays; to '
                        'take one out, decide it in cut.json)')
    if problems:
        return problems
    follows = dict(zip(order, order[1:]))
    for x, y in zip(ns, ns[1:]):
        if follows.get(x) != y and not clean_break(words, by[x], by[y]):
            problems.append(f'L{x} and L{y} are one sentence: keep them together')
    op = doc.get('opening')
    if op:
        problems += check_opening(op, played(rows, order), 'opening', words)
    return problems


# ---------------------------------------------------------------- how he reads it

def owner_lines(pdir, doc, words, rows):
    """The short list he says yes to: at most 12 lines."""
    from .brief import _at, _quote
    from .storyboard import hook_parts, hook_span
    ns = [r['n'] for r in rows]
    order = order_in(doc, ns)
    info = played(rows, order)
    sources = (load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or []

    files = [words[r['ws'][0]].get('part', 0) for r in rows]
    files = [sources[k].get('name') if k < len(sources) else '' for k in files]
    most = max(set(files), key=files.count) if files else ''          # times in his longest recording stand alone
    home = next((s for s in sources if s.get('name') == most), None)

    def at(n):
        k = words[info[n][0]].get('part', 0)
        if home and sources[k].get('name') == most:
            return own_clock(own_time(sources, words[info[n][0]]['s'])[1])
        return _at(words, info, n, sources)
    topics, topic_of = {}, {}
    for x in doc['order']:
        s = span(x['lines'])
        mine = [n for n in ns if s[0] <= n <= s[1]]
        topics.setdefault(x['topic'], []).append(mine[0])
        topic_of.update({n: x['topic'] for n in mine})
    out = ['**Story order** (nothing changes until you say yes):' if order != ns else
           '**Story order:** your video already plays topic by topic; nothing has to move.']
    items = []                                          # (from topic, to topic, text, has a thought from elsewhere)
    for k, (name, heads) in enumerate(topics.items(), 1):
        came = [a for a in heads if a != min(heads) and topic_of[ns[ns.index(a) - 1]] != name]
        more = (', with what you said about it elsewhere: ' + ', '.join(f'{_quote(words, info, a, 6)} ({at(a)})' for a in came[:2])
                + (f' and {len(came) - 2} more' if len(came) > 2 else '')) if came else ''
        items.append([k, k, f'{name} ({at(heads[0])}){more}', bool(came)])
    while len(items) > SHOWN_TOPICS:                    # neighbours with nothing moved into them share a line
        k = next((k for k in range(len(items) - 1) if not items[k][3] and not items[k + 1][3] and items[k][1] - items[k][0] < 3),
                 len(items) - 2)
        a, b = items[k], items.pop(k + 1)
        items[k] = [a[0], b[1], f'{a[2]}; {b[2]}', a[3] or b[3]]
    out += [f"{a if a == b else f'{a}-{b}'}. {text}" for a, b, text, _ in items]
    op = doc.get('opening')
    if op:
        parts = hook_parts(op)
        secs = sum(s[3] - s[2] for s in (hook_span(p, info, words) for p in parts) if s)
        out.append(f'Opening, before the beep: {len(parts)} short line{"s" if len(parts) > 1 else ""}, about {secs:.0f} s: '
                   + ' / '.join(_quote(words, info, p['from'], 6, p.get('say')) for p in parts))
    if len(own_files(sources)) > 1 and home:
        out.append(f'(A time alone is in {own_video(sources, home)}.)')
    return out


def plan_lines(pdir):
    """The plan message's part (brief.py): the offer waiting for his yes, or []."""
    doc = load_json(path_of(pdir))
    if not doc or arranged(pdir):
        return []
    words, rows = rows_of(pdir)
    if doc.get('sig') != sig(rows, words, topics_of(pdir)) or check(doc, rows, words):
        return []
    return owner_lines(pdir, doc, words, rows)


def story_line(pdir):
    """The storyboard's line when the video was arranged, or None."""
    a = arranged(pdir)
    if not a:
        return None
    return (f"{' → '.join(a.get('topics') or [])}: arranged by topic, {a.get('moved', 0)} part(s) play in another place than you "
            'recorded them. Rather as recorded? Say "recorded order".')


# ---------------------------------------------------------------- the topics' reading (a long video, or asked later)

ASK_LINE = ('STORY ORDER: he asked for his video by topic: write "topics" into the .json too (your instructions, "Topics: '
            'only when asked"), over all the lines')


def topics_input(pdir):
    """read/topics-input.txt: every kept line, no pictures: topics need the whole video at once."""
    from .common import film_of, kind_line
    from .reader import line_marks, read_dir
    words, rows = rows_of(pdir)
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    sources, film, marks = project.get('sources') or [], film_of(project), line_marks(pdir)
    L = ['TOPICS ONLY: no pictures, no marks: read every line and write the topics (your instructions, "Topics: only when '
         'asked").', kind_line(pdir), f"FILM: {film.get('title') or '(none set)'}"]
    wishes = project.get('wishes') or []
    if wishes:
        L.append('THE OWNER SAID (with his request; it comes first): ' + ' | '.join(f'"{w}"' for w in wishes))
    L += ['', 'LINES (clean time; a mark in {} when the reader gave one)']
    last = None
    for r in rows:
        part = words[r['ws'][0]].get('part', 0)
        name = sources[part].get('name') if part < len(sources) else None
        if len(sources) > 1 and name != last:
            L.append(f'--- {own_video(sources, sources[part])} ---')
            last = name
        m = marks.get(r['n'])
        L.append(f"L{r['n']} {fmt_ts(r['a'])} \"{' '.join(words[k]['w'] for k in r['ws'])}\"" + (f' {{{m[0]}}}' if m else ''))
    out = read_dir(pdir) / 'topics-input.txt'
    out.write_text('\n'.join(L) + f'\n\nWRITE: output/{Path(pdir).name}/read/topics.json  ({{"topics": [...]}})\n', encoding='utf-8')
    return out, len('\n'.join(L)) // 4


# ---------------------------------------------------------------- his yes: the new order, with every decision

def cut_after(words, x, y, sources):
    """The recording time to cut at between row x and row y: the first stop after x's last kept word (what was taken out
    between them goes with y: a bad take usually comes before the good one), else the longest one."""
    i, j = x['ws'][-1], y['ws'][0]

    def gap(k):
        return 99.0 if words[k].get('part', 0) != words[k + 1].get('part', 0) else words[k + 1]['s'] - words[k]['e']
    ks = range(i, max(i + 1, j))
    k = next((k for k in ks if gap(k) >= CUT_PAUSE_S), None)
    return move.gap_point(words, max(ks, key=gap) if k is None else k, sources, after=True)


def new_sources(project, words, rows, order):
    """The recording's parts, as stretches of files, in the new order."""
    ns = [r['n'] for r in rows]
    by = {r['n']: k for k, r in enumerate(rows)}
    sources = [{**s, 'file_duration': s.get('file_duration', s['duration'])} for s in project['sources']]
    total = sources[-1]['offset'] + sources[-1]['duration']
    runs = stretches(order, ns)
    edge = {}
    for a, _ in runs:
        k = by[a]
        edge[a] = 0.0 if k == 0 else cut_after(words, rows[k - 1], rows[k], sources)
    segs = sources
    for t in edge.values():
        segs = move.split(segs, t)
    starts = sorted(edge.values()) + [total + 1]
    out = []
    for a, _ in runs:
        end = next(t for t in starts if t > edge[a] + EPS)
        out += [s for s in segs if edge[a] - EPS <= s['offset'] < end - EPS]
    return move.with_offsets(move.merge(out))


def shifts(old, new):
    """[(from, to, shift)]: what each stretch of the old recording time adds to get its new time."""
    out = []
    for o in old:
        oa, ob = move.file_range(o)
        for s in new:
            if s['path'] != o['path']:
                continue
            a, b = move.file_range(s)
            lo, hi = max(a, oa), min(b, ob)
            if hi - lo > EPS:
                out.append((part_zero(o) + lo, part_zero(o) + hi, part_zero(s) - part_zero(o)))
    return sorted(out)


def carried(r, table):
    """A range at its new time: one piece, or more when a cut went through it."""
    out = []
    for a, b, d in table:
        lo, hi = max(a, float(r[0])), min(b, float(r[1]))
        if hi - lo > 0.005:
            lo, hi = round(lo + d, 3), round(hi + d, 3)
            if out and abs(out[-1][1] - lo) < 0.002:
                out[-1][1] = hi
            else:
                out.append([lo, hi])
    return out


def biggest(r, table):
    got = carried(r, table)
    return max(got, key=lambda x: x[1] - x[0]) if got else None


def same_words(words, sources, words2, sources2):
    """{index before: index after}: a word is the same one at the same second of the same file, wherever it plays. A word that
    is not there (or twice) stops the move."""
    def place(w, srcs):
        s = srcs[w.get('part', 0)]
        return s['path'], w['s'] - (w.get('off') or [0.0])[0] - part_zero(s)
    there = {}
    for i, w in enumerate(words2):
        path, t = place(w, sources2)
        for k in (int(t / 0.05) - 1, int(t / 0.05), int(t / 0.05) + 1):
            there.setdefault((path, w['w'], k), []).append((t, i))
    out, used = {}, set()
    for i, w in enumerate(words):
        path, t = place(w, sources)
        near = [(abs(x - t), j) for x, j in there.get((path, w['w'], int(t / 0.05)), []) if j not in used and abs(x - t) < 0.03]
        if near:
            out[i] = min(near)[1]
            used.add(out[i])
    if len(out) != len(words) or len(words) != len(words2):
        raise RuntimeError(f'{max(len(words), len(words2)) - len(out)} word(s) are not the same after the move')
    return out


def same_group(g, new_groups, table):
    """(the same group after the move, {old take label: new label}), or (None, {})."""
    want = {lb: biggest(t['range'], table) for part in ('takes', 'options') for lb, t in (g.get(part) or {}).items()}
    if not want or None in want.values():
        return None, {}
    for h in new_groups:
        have = {lb: t['range'] for part in ('takes', 'options') for lb, t in (h.get(part) or {}).items()}
        if h['kind'] != g['kind'] or len(have) != len(want):
            continue
        labels = {lb: next((x for x, q in have.items() if abs(q[0] - r[0]) <= SAME_TAKE_S and abs(q[1] - r[1]) <= SAME_TAKE_S),
                           None) for lb, r in want.items()}
        if None not in labels.values() and len(set(labels.values())) == len(labels):
            return h, labels
    return None, {}


def moved_actions(found, table):
    """The actions with no words at their new times: the pauses are the same ones, so nothing is looked at again."""
    out = []
    for f in found or []:
        r = biggest(f['range'], table)
        if r:
            out.append({**f, 'range': r, 'stretch': biggest(f.get('stretch') or f['range'], table)})
    return sorted(out, key=lambda f: f['range'][0])


def carry(cut, takes, removals, new_takes, table, line_map, held):
    """cut.json for the new order: every decision at its new time -> (cut, the new takes nobody decided yet)."""
    out = {k: v for k, v in cut.items() if k not in ('decisions', 'extra_removals', 'manual_removals', 'keep_pauses', 'restored',
                                                     'opening')}
    groups = {g['id']: g for g in takes.get('groups') or []}
    out['decisions'], out['extra_removals'], done = [], [], set()

    def loose(r):
        for x in carried(r['range'], table):
            out['extra_removals'].append({'range': x, 'reason': r.get('reason') or f"{r['kind']} (decided before the story order)",
                                          'sure': bool(r.get('sure', True)), 'said_once_ok': r.get('said_once_ok') or CARRIED,
                                          'edge_ok': r.get('edge_ok') or CARRIED,
                                          **({'by': 'shorten'} if r['kind'] == SHORTER else {})})     # (EK-027: still his to undo)
    for d in cut.get('decisions') or []:
        g = groups.get(d.get('group'))
        h, labels = same_group(g, [x for x in new_takes.get('groups') or [] if x['id'] not in done], table) if g else (None, {})
        if not h:
            for r in removals:
                if r.get('group') == d.get('group') and not r.get('keep_only'):
                    loose(r)
            continue
        done.add(h['id'])
        nd = {**d, 'group': h['id']}
        if isinstance(d.get('keep'), list):
            nd['keep'] = [labels.get(x, x) for x in d['keep']]
        if d.get('remove') is not None:
            nd['remove'] = [y for x in (d['remove'] if isinstance(d['remove'], list) else [d['remove']])
                            for y in ([labels.get(x, x)] if isinstance(x, str) else carried(x, table))]
        nd['said_once_ok'], nd['edge_ok'] = d.get('said_once_ok') or CARRIED, d.get('edge_ok') or CARRIED
        out['decisions'].append(nd)
    for r in removals:
        if r['kind'] in ('extra', 'opening', SHORTER):
            loose(r)
    for key in ('manual_removals', 'keep_pauses', 'restored'):
        got = [{**x, 'range': y} for x in cut.get(key) or [] for y in
               (carried(x['range'], table) if key != 'restored' else filter(None, [biggest(x['range'], table)]))]
        if got:
            out[key] = got
    for r in held:                                       # a cut went through an action he keeps: the other piece stays too
        for x in sorted(carried(r, table), key=lambda x: x[0] - x[1])[1:]:
            out.setdefault('keep_pauses', []).append({'range': x, 'reason': 'an action with no words, kept before the story order'})
    op = cut.get('opening')
    if op and op.get('kind') == 'cold_open':                      # (start_at: what it cut is an extra removal now)
        out['opening'] = moved_opening(op, table, line_map)
    fresh = [h for h in new_takes.get('groups') or [] if h['id'] not in done]
    for h in fresh:
        out['decisions'].append({'group': h['id'], 'keep': 'all', 'sure': True, 'reason': 'not there in the recorded order: '
                                 'everything stayed (story order)'})
    return out, fresh


def moved_opening(op, table, line_map):
    def one(p):
        p = dict(p)
        for k in ('range', 'tail'):
            if p.get(k):
                p[k] = biggest(p[k], table)
        for k in ('from', 'to'):
            if p.get(k):
                p[k] = moved_ref(p[k], line_map)
        return p
    out = one(op)
    if op.get('parts'):
        out['parts'] = [one(p) for p in op['parts']]
    return out


def moved_ref(x, line_map):
    s = span(x)
    if not s or s[0] not in line_map or s[1] not in line_map:
        return x
    return ref(line_map[s[0]], line_map[s[1]])


def renumber(doc, line_map):
    """A helper's or the plan's .json with the new line numbers (its topics stay as they were read)."""
    if isinstance(doc, list):
        return [renumber(x, line_map) for x in doc]
    if not isinstance(doc, dict):
        return doc
    out = {}
    for k, v in doc.items():
        if k == 'topics':
            out[k] = v
        elif k in ('line', 'from', 'to') and isinstance(v, str) and span(v):
            out[k] = moved_ref(v, line_map)
        elif k == 'lines' and isinstance(v, list) and all(isinstance(x, str) for x in v):
            out[k] = [moved_ref(x, line_map) for x in v]
        else:
            out[k] = renumber(v, line_map)
    return out


def _kept(pdir, project, words, takes, cut, cfg):
    """What this cut.json keeps, really built (in memory): ([bool per word], problems)."""
    removals, errors, _ = check_cut_json(pdir, project, words, takes, cut, cfg)
    if errors:
        return None, removals, errors
    timeline, _ = build_cut(pdir, project, words, takes, cut, cfg, removals)
    return [word_kept(timeline, w) for w in words], removals, []


def play_in(pdir, new, note, cfg=None):
    """The recording in the order of `new` with every decision carried over, the cut made again. Exactly the same words must
    stay; if not, everything is put back and it stops. -> {'words', 'lines': {old: new}, 'together': [new groups]}"""
    pdir = Path(pdir)
    cfg = cfg or settings()
    from .actions import kept as kept_actions
    project, words, takes = load_all(pdir)
    cut, errors = load_cut(pdir)
    kept, removals = None, []
    if not errors:
        kept, removals, errors = _kept(pdir, project, words, takes, cut, cfg)
    if errors:
        for e in errors[:10]:
            print(f'   PROBLEM  {e}')
        die(f'cut.json has problems: fix them first (python run.py cut {pdir.name} --check)')
    old = [dict(s) for s in project['sources']]
    lines = load_json(pdir / 'transcript' / 'sentences.json') or []
    table = shifts(old, new)
    held = kept_actions(takes, cut, cfg)
    from . import shorten                                # EK-027: the list of what goes for the length keeps to its lines
    length = shorten.before_move(pdir)
    safe = pdir / 'arrange-before'                       # everything as it was, until the new order is checked
    shutil.rmtree(safe, ignore_errors=True)
    safe.mkdir()
    touched = ['project.json', 'transcript', 'audio16k.wav', 'sounds.json', 'takes.json', 'takes.txt', 'takes-parts',
               'takes-meaning', 'takes-actions', 'cut.json', 'timeline.json', 'removals.json', 'review.md', 'brief.json',
               'read/reader.json', 'read/marks.json', 'read/shorten.json', 'read/shorten-input.txt', 'shorten.json']
    for f in touched:
        src, dst = pdir / f, safe / f
        if src.is_dir():
            shutil.copytree(src, dst)
        elif src.exists():
            dst.parent.mkdir(exist_ok=True)
            shutil.copy2(src, dst)
    try:
        move.reorder(pdir, project, new, note, moved_actions(takes.get('actions'), table))
        project, words2, takes2 = load_all(pdir)
        at = same_words(words, old, words2, project['sources'])
        want = [False] * len(words2)
        for i, j in at.items():
            want[j] = kept[i]
        line_of = {}
        for ln in load_json(pdir / 'transcript' / 'sentences.json') or []:
            for i in range(ln['i0'], ln['i1'] + 1):
                line_of[i] = ln['n']
        line_map = {}
        for ln in lines:
            ws = [i for i in range(ln['i0'], ln['i1'] + 1) if kept[i]] or list(range(ln['i0'], ln['i1'] + 1))
            line_map[ln['n']] = line_of[at[ws[0]]]
        cut2, fresh = carry(cut, takes, removals, takes2, table, line_map, held)
        for _ in range(3):                               # a small word at a new join may come or go: put it as it was
            got, _, errors = _kept(pdir, project, words2, takes2, cut2, cfg)
            if errors:
                raise RuntimeError('; '.join(errors[:3]))
            back = [i for i, (g, w) in enumerate(zip(got, want)) if w and not g]
            gone = [i for i, (g, w) in enumerate(zip(got, want)) if g and not w]
            if not back and not gone:
                break
            for i in gone:
                cut2['extra_removals'].append({'range': [words2[i]['s'], words2[i]['e']], 'sure': True, 'said_once_ok': CARRIED,
                                               'edge_ok': CARRIED, 'reason': f"\"{words2[i]['w']}\" was out before the story order too"})
            if back:
                cut2['restored'] = (cut2.get('restored') or []) + [{'range': [round(words2[i]['s'] - 0.02, 3), round(words2[i]['e'] + 0.02, 3)]}
                                                                   for i in back]
        else:
            raise RuntimeError('not the same words stay: ' + ' '.join(words2[i]['w'] for i in (back + gone)[:12]))
        save_json(pdir / 'cut.json', cut2)
        for f in ('read/reader.json', 'brief.json', 'read/marks.json'):
            doc = load_json(pdir / f)
            if not doc:
                continue
            new_doc = renumber(doc, line_map)
            if f == 'brief.json' and doc.get('approved'):         # his yes was for these lines, only their numbers changed
                from .brief import sig as plan_sig
                new_doc['approved_sig'] = plan_sig(new_doc) if doc.get('approved_sig') == plan_sig(doc) else doc.get('approved_sig')
            if f == 'read/marks.json':
                new_doc['marks'] = {str(line_map.get(int(k), int(k))): v for k, v in (doc.get('marks') or {}).items()}
                for m in new_doc.get('moments') or []:
                    m['lines'] = [line_map.get(n, n) for n in m.get('lines') or []]
                    m['line'] = line_map.get(m.get('line'), m.get('line'))
            save_json(pdir / f, new_doc)
        shorten.after_move(pdir, length, line_map)
    except BaseException as e:
        for f in touched:
            src, dst = safe / f, pdir / f
            if src.exists() and src.is_file():
                shutil.copy2(src, dst)
                continue
            if dst.is_dir():                             # (one that was not there before was made by this very run)
                shutil.rmtree(dst, ignore_errors=True)
            if src.is_dir():
                shutil.copytree(src, dst)
        shutil.rmtree(safe, ignore_errors=True)
        if isinstance(e, RuntimeError):
            die(f'the new order did not come out right ({e}): everything is as it was before (please tell Claude)')
        raise
    shutil.rmtree(safe, ignore_errors=True)
    gone = removed_mask(words2, [r['range'] for r in removals_of(cut2, takes2, project['duration'])[0] if not r.get('keep_only')])
    together = []
    for h in fresh:                                      # said twice, far apart before and now close together: Claude has a look
        both = [t for t in (h.get('takes') or {}).values() if sum(gone[t['words'][0]:t['words'][1] + 1]) * 2 < t['words'][1] - t['words'][0] + 1]
        was = sorted((t['range'][0] - d, t['range'][1] - d) for t in both for a, b, d in table
                     if a - EPS <= (t['range'][0] + t['range'][1]) / 2 - d <= b + EPS)
        if h['kind'] in TAKE_KINDS and len(both) > 1 and any(y[0] - x[1] > FAR_S for x, y in zip(was, was[1:])):
            together.append(h)
    return {'words': sum(kept), 'lines': line_map, 'together': together}


def later_files(pdir, force):
    """B-roll and the finishing touches were placed in the old order: refused, or put aside with --force."""
    have = [f for f in LATER_FILES if (pdir / f).exists()]
    if have and not force:
        die(f"{' and '.join(have)} were made for the order the video has now: arrange comes before the B-roll. --force puts them "
            'aside (then plan the B-roll and the finishing touches again)')
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    for f in have:
        (pdir / f).rename(pdir / f"{f[:-5]}.before-arrange-{stamp}.json")
        print(f'-> {f} put aside: plan it again for the new order')


def approve(pdir, note='', force=False):
    pdir = Path(pdir)
    if arranged(pdir):
        die(f"this video is arranged already ({arranged(pdir)['at'][:16]}): python run.py arrange {pdir.name} --undo first")
    doc = load_json(path_of(pdir)) or die(f'no offer yet: python run.py arrange {pdir.name}')
    words, rows = rows_of(pdir)
    if doc.get('sig') != sig(rows, words, topics_of(pdir)):
        die(f'the cut or the topics changed since the offer: python run.py arrange {pdir.name}, and show him the new list')
    problems = check(doc, rows, words)
    if problems:
        for p in problems:
            print(f'PROBLEM {p}')
        die('fix arrange.json first')
    later_files(pdir, force)
    ns = [r['n'] for r in rows]
    order = order_in(doc, ns)
    names = list(dict.fromkeys(x['topic'] for x in doc['order']))
    now = datetime.now().isoformat(timespec='seconds')
    project = load_json(pdir / 'project.json')
    cut = load_json(pdir / 'cut.json', {}) or {}
    before = {'sources': [dict(s) for s in project['sources']], 'moves': project.get('moves'),
              'recorded_order': project.get('recorded_order'), 'opening': cut.get('opening')}
    set_open = bool(doc.get('opening')) and (cut.get('opening') or {}).get('kind') != 'cold_open'
    got, moved = {'lines': {n: n for n in ns}, 'together': []}, 0
    if order != ns:
        runs = stretches(order, ns)
        last = -1
        for a, b in runs:                                # a run that starts before one already played plays out of its place
            moved += ns.index(a) < last
            last = max(last, ns.index(b))
        got = play_in(pdir, new_sources(project, words, rows, order),
                      {'what': f'Story order: {" > ".join(names)}', 'at': now, 'by': 'arrange'})
    if set_open:                                         # (the plan's opening, when he said yes to one, is there already)
        from .storyboard import set_opening
        w2, info = _info_now(pdir)
        set_opening(pdir, renumber(doc['opening'], got['lines']), w2, info)
    project = load_json(pdir / 'project.json')
    project['arranged'] = {'at': now, 'topics': names, 'moved': moved, 'opening_set': set_open, 'before': before,
                           **({'note': note} if note else {})}
    save_json(pdir / 'project.json', project)
    save_json(path_of(pdir), {**doc, 'approved': now, **({'said': note} if note else {})})
    print(f"-> story order: {' > '.join(names)}")
    if order != ns:
        print(f"   {moved} part(s) play in another place; all {got['words']} words you kept are in the video, none added or lost")
        print('   line numbers changed: transcript.txt is in the new order (the reader\'s marks and the plan were renumbered)')
    run_cut(pdir)
    for g in got['together']:
        print(f"LOOK {g['id']}: said twice, and now close together (takes.txt): "
              + ' | '.join(f"{lb}: \"{t['text'][:70]}\"" for lb, t in g['takes'].items())
              + ' -> both stay unless you decide it in cut.json')
    print(f'-> the way back: python run.py arrange {pdir.name} --undo')


def _info_now(pdir):
    """The words and {line: (first, last kept word ...)} from cut.json as it is, before `cut` writes the timeline."""
    from .storyboard import _line_info
    project, words, takes = load_all(pdir)
    cut, _ = load_cut(pdir)
    cfg = settings()
    timeline, _ = build_cut(pdir, project, words, takes, cut, cfg, check_cut_json(pdir, project, words, takes, cut, cfg)[0])
    return _line_info(pdir, timeline)


def undo(pdir, force=False):
    pdir = Path(pdir)
    a = arranged(pdir)
    if not a:
        die('this video was not arranged: it plays in the order it was recorded (moves by hand: python run.py move '
            f'{pdir.name} --list)')
    later_files(pdir, force)
    before, project = a['before'], load_json(pdir / 'project.json')
    if [move.file_range(s) + (s['path'],) for s in before['sources']] != [move.file_range(s) + (s['path'],) for s in project['sources']]:
        play_in(pdir, move.with_offsets(before['sources']), None)
    project = load_json(pdir / 'project.json')
    project.pop('arranged', None)
    for k in ('moves', 'recorded_order'):
        project.pop(k, None)
        if before.get(k):
            project[k] = before[k]
    save_json(pdir / 'project.json', project)
    if a.get('opening_set'):
        cut = load_json(pdir / 'cut.json', {}) or {}
        cut.pop('opening', None)
        if before.get('opening'):
            cut['opening'] = before['opening']
        save_json(pdir / 'cut.json', cut)
    doc = load_json(path_of(pdir))
    if doc:
        doc.pop('approved', None)
        save_json(path_of(pdir), doc)
    print('-> back to the order before "Story order"' + (' (your moves by hand are still there)' if before.get('moves') else
                                                        ': as you recorded it'))
    run_cut(pdir)


# ---------------------------------------------------------------- the command

def offer(pdir):
    """Print the offer (made now, or arrange.json checked again after Claude changed it)."""
    pdir = Path(pdir)
    a = arranged(pdir)
    if a:
        print(f"-> arranged on {a['at'][:16]}: {' > '.join(a['topics'])}")
        print(f'   back to the order before it: python run.py arrange {pdir.name} --undo')
        return None
    if not topics_of(pdir):
        out, tokens = topics_input(pdir)
        print(f'-> the topics are not named yet: {out} (about {tokens} tokens, no pictures)')
        print('next: one editkaro-video-reader helper ("Topics only. Input: '
              f'output/{pdir.name}/read/topics-input.txt"), then  python run.py arrange {pdir.name}')
        return None
    words, rows = rows_of(pdir)
    doc = load_json(path_of(pdir))
    if not doc or doc.get('sig') != sig(rows, words, topics_of(pdir)):
        if doc:
            print('-> the cut or the topics changed: a new offer')
        doc = make(pdir)
        save_json(path_of(pdir), doc)
    problems = check(doc, rows, words)
    if problems:
        for p in problems:
            print(f'PROBLEM {p}')
        raise SystemExit(1)
    print('\n'.join(owner_lines(pdir, doc, words, rows)))
    print('\nFOR CLAUDE (arrange.json; "order" and "opening" can be changed there, then run this again):')
    for x in doc['order']:
        print(f"   {x['lines']:<12} {x['topic']}")
    for n in doc.get('notes') or []:
        print(f'NOTE {n}')
    for n, why in to_listen(rows, words, order_in(doc, [r['n'] for r in rows])):
        print(f'CHECK L{n} {why}')
    if not doc.get('opening'):
        print('NOTE no opening offered (fewer than 3 short lines from different topics): the plan\'s own opening stays')
    print(f'next: his yes, then  python run.py arrange {pdir.name} --approve --note "<his words>"')
    return doc


def main():
    ap = argparse.ArgumentParser(prog='run.py arrange', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--approve', action='store_true', help='his yes: play the video in the offered order')
    ap.add_argument('--note', default='', help='his words with the yes (kept)')
    ap.add_argument('--undo', action='store_true', help='back to the order before it')
    ap.add_argument('--force', action='store_true', help='put a B-roll plan or finishing plan made for the other order aside')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.undo:
        undo(pdir, a.force)
    elif a.approve:
        approve(pdir, a.note, a.force)
    else:
        offer(pdir)


if __name__ == '__main__':
    main()
