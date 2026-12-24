"""EK-019 (the owner's review of 23 Dec 2026: "sometimes the similar word doesn't repeat, I completely change the whole
sentence"): the same thought said again in OTHER words. `takes` compares words, so it can't see these.

    python run.py takes <project>                also looks for them: code's guesses are the M groups (M49: it starts on line 49)
                                                 at the end of takes.txt, and the lines to read are in takes-meaning/read-NN.txt
    python run.py takes <project> --by-meaning   after the reading: only the M groups, with what the reader found

Two ways (measured on a 24-minute recording whose 15 repeated thoughts were found by hand: the word groups offered 6, with
code's guesses 7, with the reading 12; docs/research.md):
  1. code: every two clauses within 90 s, how close in meaning (meaning.py, the small model of the library's search,
     already on the computer) plus the rare words they share; only pairs over a high bar are offered;
  2. a reading: takes-meaning/read-NN.txt has the lines that stay so far, with their times (about 300 tokens a minute of
     talking); a helper (editkaro-take-decider) or Claude reads it once and writes read-NN.json: the thoughts said twice, and
     which of code's guesses are not one.
Nothing is ever cut by itself: an M group is an offer, the last one stays when Claude agrees, and one left undecided stays
whole. The same words about two different things are two thoughts: both stay ("you are becoming too harsh on cuts").
What the reading found is kept in takes-meaning/thoughts.json with its place in his own file, so `takes` and `move` can run
again without reading again. Settings "retakes_by_meaning": false = none of this (as before EK-019)."""
import difflib
import math
import os
from collections import Counter
from pathlib import Path

from .common import ROOT, fmt_ts, is_sentence_end, load_json, norm_token, own_clock, own_time, save_json, sound_key

REACH_S = 90.0               # a thought is said again within this many seconds
BAR = 1.4                    # closeness in meaning (0-1) + SHARED x the rarity of the words they share: over this = offered
SHARED = 0.06                # (24-minute recording: 7 offers, the reading agreed with 4; a 6-minute one: 4)
SHARED_MAX = 16.0
RARE_OF = 200                # a word's rarity is counted as if the recording had at least this many lines
CLAUSE_MIN, CLAUSE_MAX = 3, 22      # words of a clause
CLAUSE_PAUSE = 0.35          # a clause ends at a sentence end, a stop this long, or a comma after COMMA_AFTER words
COMMA_AFTER = 5
FIND_LIKE = 0.7              # the reader's quote is found again when this much of it matches
SAME_SPOT = 0.5              # two takes are the same place when they share this much of the shorter one
PART_TOKENS = 12000          # a longer list of lines is read in parts, REACH_S of it in both
AROUND = 9                   # words shown before and after a take


def on(cfg):
    return bool(cfg.get('retakes_by_meaning', True))


def embedder():
    """texts -> unit vectors, or None when the meaning model can't be had (no internet the first time; the tests)."""
    if os.environ.get('EDITKARO_MEANING') == 'off':
        return None
    from . import meaning
    return (lambda texts: meaning.embed(texts, 'query')) if meaning.available() else None


# ---------------------------------------------------------------- what stays so far

def leaving(groups, n_words):
    """[True for a word in a take that most likely goes]: every take of a group but the one its hint keeps."""
    gone = [False] * n_words
    for g in groups:
        stays = (g['hint'].split() + ['', ''])[1] if g.get('hint', '').startswith('keep ') else ''
        for label, t in (g.get('takes') or {}).items():
            if label != (stays if stays in g['takes'] else list(g['takes'])[-1]):
                gone[t['words'][0]:t['words'][1] + 1] = [True] * (t['words'][1] - t['words'][0] + 1)
    return gone


def clauses(words, lines, gone):
    """[(line index, first word, last word)] of what stays, cut where a clause ends."""
    out = []
    for n, ln in enumerate(lines):
        s = None
        for i in range(ln['i0'], ln['i1'] + 1):
            if gone[i]:
                s = None
                continue
            s = i if s is None else s
            size = i - s + 1
            last = i == ln['i1'] or gone[i + 1]
            if last or is_sentence_end(words[i]['w']) or words[i + 1]['s'] - words[i]['e'] >= CLAUSE_PAUSE \
                    or (words[i]['w'].endswith(',') and size > COMMA_AFTER) or size >= CLAUSE_MAX:
                if size >= CLAUSE_MIN:
                    out.append((n, s, i))
                s = None
    return out


# ---------------------------------------------------------------- 1. code's guesses

def guesses(words, lines, keys, gone, embed):
    """[[(first word, last word), ...]]: clauses that say nearly the same, in time order, joined when they share a line."""
    from .takes import is_content
    cl = clauses(words, lines, gone)
    if embed is None or len(cl) < 2:
        return []
    vec = embed([' '.join(w['w'] for w in words[a:b + 1]) for _, a, b in cl])
    if vec is None:
        return []
    seen = Counter(k for ln in lines for k in {keys[i] for i in range(ln['i0'], ln['i1'] + 1) if keys[i]})
    rare = {k: math.log(max(RARE_OF, len(lines)) / c) for k, c in seen.items()}
    own = [{keys[i] for i in range(a, b + 1) if is_content(words, keys, i)} for _, a, b in cl]
    pairs = []
    for i, (la, a0, a1) in enumerate(cl):
        for j in range(i + 1, len(cl)):
            lb, b0, _ = cl[j]
            if words[b0]['s'] - words[a1]['e'] > REACH_S:
                break
            score = float(vec[i] @ vec[j]) + SHARED * min(SHARED_MAX, sum(rare[k] for k in own[i] & own[j]))
            if score >= BAR:
                pairs.append((i, j))
    # joined into one group when they share a clause: A and B, B and C -> A, B, C
    group = {}
    for i, j in pairs:
        gi, gj = group.setdefault(i, {i}), group.setdefault(j, {j})
        if gi is not gj:
            gi |= gj
            for k in gj:
                group[k] = gi
    done, out = set(), []
    for i in sorted(group):
        if id(group[i]) not in done:
            done.add(id(group[i]))
            out.append(joined([cl[k][1:] for k in sorted(group[i])]))
    return [g for g in out if len(g) > 1]


def joined(spans):
    """Spans in order; ones that touch become one (two clauses of one long sentence are one take)."""
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


# ---------------------------------------------------------------- 2. the reading

def _dir(pdir):
    return Path(pdir) / 'takes-meaning'


def layout(sources, lines):
    """What a reading was made of: the order of his files and how many lines. `move` changes it, fixword doesn't."""
    return [[s.get('name'), round(float(s.get('in', 0.0)), 1), round(float(s.get('duration', 0.0)), 1)] for s in sources] + [len(lines)]


def write_reading(pdir, project, words, lines, gone, groups, tokens_of):
    """takes-meaning/read-NN.txt: the lines that stay so far, code's guesses, the task. -> [(name, tokens)]."""
    d = _dir(pdir)
    d.mkdir(exist_ok=True)
    for old in d.glob('read-*.txt'):
        old.unlink()
    rows = []
    for ln in lines:
        said = ' '.join(words[i]['w'] for i in range(ln['i0'], ln['i1'] + 1) if not gone[i])
        if said:
            rows.append((ln, f"L{ln['n']} {own_clock(ln['s'])} {said}"))
    parts, cur, size = [], [], 0
    for row in rows:
        cur.append(row)
        size += tokens_of(row[1])
        if size >= PART_TOKENS:
            parts.append(cur)
            cur = [r for r in cur if r[0]['s'] >= row[0]['s'] - REACH_S]
            size = sum(tokens_of(r[1]) for r in cur)
    if cur and (not parts or cur[-1] is not parts[-1][-1]):
        parts.append(cur)
    try:
        where = Path(pdir).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        where = Path(pdir).resolve().as_posix()
    code = [g for g in groups if g.get('by') == 'code']
    save_json(d / 'guesses.json', {'layout': layout(project.get('sources') or [], lines),
                                   'guesses': {g['id']: [t['words'] for t in g['takes'].values()] for g in code}})
    out = []
    for k, part in enumerate(parts, 1):
        t0, t1 = part[0][0]['s'], part[-1][0]['e']
        mine = [g for g in code if t0 <= g['range'][0] <= t1]
        text = '\n'.join(
            [f"# THE SAME THOUGHT AGAIN? \"{project.get('title') or project.get('name')}\", the lines that stay so far (L number, "
             f"time, words). PART {k} of {len(parts)}.", '']
            + [r[1] for r in part] + ['', "CODE'S GUESSES (from the words; some are wrong):"]
            + ([f"{g['id']}: " + ' ~ '.join(f"L{t['line']} \"{t['text']}\"" for t in g['takes'].values()) for g in mine] or ['none'])
            + ['', f'TASK: the part "The same thought again" of your instructions; write {where}/takes-meaning/read-{k:02d}.json', ''])
        (d / f'read-{k:02d}.txt').write_text(text, encoding='utf-8')
        out.append((f'read-{k:02d}.txt', tokens_of(text)))
    return out


def locate(words, keys, quote, near):
    """The words of a quote in the recording: (first, last), or None. near(word index) -> how far that place is from where
    it should be (smaller = nearer; None = not there); the same words can be said many times."""
    want = [k for k in (sound_key(norm_token(w)) for w in str(quote or '').split()) if k]
    if not want:
        return None
    at = [i for i in range(len(words)) if keys[i]]
    seq = [keys[i] for i in at]
    n, best = len(want), None
    for p in range(len(seq)):
        far = near(at[p])
        if far is None or seq[p] not in want[:3]:                      # begins with one of its first words
            continue
        for size in (n, n - 1, n + 1):
            got = seq[p:p + size]
            if len(got) < max(1, size) or got[-1] not in want[-3:]:
                continue
            like = 1.0 if got == want else difflib.SequenceMatcher(None, want, got, autojunk=False).ratio()
            if like >= FIND_LIKE and (best is None or (round(like, 2) - far / 1000.0) > best[0]):
                best = (round(like, 2) - far / 1000.0, at[p], at[p + size - 1])
    return best and (best[1], best[2])


def _line_no(x):
    return int(''.join(c for c in str(x or '') if c.isdigit()) or 0)


def collect(pdir, project, words, lines, keys):
    """The helpers' read-NN.json (one per part) -> takes-meaning/thoughts.json, each place with its words and its second in
    his own file. -> (the kept reading or None, [problems])."""
    d = _dir(pdir)
    kept = load_json(d / 'thoughts.json')
    files = sorted(f for f in d.glob('read-*.json') if f.stem.count('.') == 0) if d.exists() else []      # not .done, .old
    if not files:
        return kept, []
    sources = project.get('sources') or []
    made = load_json(d / 'guesses.json', {}) or {}
    problems, out = [], {'layout': made.get('layout'), 'thoughts': [], 'not_same': []}
    waiting = [t.stem for t in sorted(d.glob('read-*.txt')) if not (d / f'{t.stem}.json').exists()]
    if waiting:
        return kept, [f"takes-meaning/{', '.join(waiting)}: not read yet (its .json is missing)"]
    if made.get('layout') != layout(sources, lines):
        for f in files:                                  # its line numbers are the old ones: never used for the new lines
            f.replace(f.with_name(f.stem + '.old.json'))
        return kept, ['the lines moved after takes-meaning/read-NN.txt was read: that answer is set aside, read the new page']
    first = {ln['n']: ln for ln in lines}

    def place(i0, i1):
        src, at = own_time(sources, words[i0]['s']) if sources else ({}, words[i0]['s'])
        return {'words': ' '.join(w['w'] for w in words[i0:i1 + 1]), 'file': src.get('name'), 'at': round(at, 2)}
    for f in files:
        doc = load_json(f, None)
        if not isinstance(doc, dict) or not isinstance(doc.get('thoughts', []), list):
            problems.append(f'{f.name}: not the asked format')
            continue
        for th in doc.get('thoughts') or []:
            got = []
            for p in th.get('places') or []:
                ln = first.get(_line_no(p.get('line')))
                spot = ln and locate(words, keys, p.get('words'), lambda i, t=ln['s']: abs(words[i]['s'] - t)
                                     if abs(words[i]['s'] - t) <= REACH_S else None)
                if spot:
                    got.append(place(*spot))
                else:
                    problems.append(f"{f.name}: \"{str(p.get('words'))[:60]}\" is not said at {p.get('line')}")
            if len(got) > 1:
                out['thoughts'].append({'thought': str(th.get('thought') or ''), 'places': got, 'stays': th.get('stays'),
                                        'why': str(th.get('why') or '')})
        for x in doc.get('not_same') or []:
            spans = (made.get('guesses') or {}).get(str(x.get('id') if isinstance(x, dict) else x))
            if spans:
                out['not_same'].append({'places': [place(*s) for s in spans], 'why': str(x.get('why') or '') if isinstance(x, dict) else ''})
    if any('format' in p for p in problems):
        return kept, problems
    save_json(d / 'thoughts.json', out)
    for f in files:
        f.replace(f.with_name(f.stem + '.done.json'))
    return out, problems


def spots(words, keys, sources, places):
    """A kept reading's places in the transcript as it is now: [(first word, last word)] in time order."""
    out = []
    for p in places:
        def near(i, p=p):
            if not sources:
                return abs(words[i]['s'] - p['at'])
            src, at = own_time(sources, words[i]['s'])
            return abs(at - p['at']) if src.get('name') == p['file'] and abs(at - p['at']) <= REACH_S else None
        got = locate(words, keys, p['words'], near)
        if got:
            out.append(got)
    return out


def same_spot(x, y):
    n = min(x[1], y[1]) - max(x[0], y[0]) + 1
    return n >= SAME_SPOT * min(x[1] - x[0] + 1, y[1] - y[0] + 1)


def hits(a, b):
    """How many takes of a are also takes of b."""
    return sum(any(same_spot(x, y) for y in b) for x in a)


# ---------------------------------------------------------------- the M groups

def build(pdir, project, words, lines, keys, groups, sounds, audio, embed):
    """-> (the M groups, the words that most likely go, the reading or None, [problems])."""
    from .takes import describe, line_at, load_cues
    sources = project.get('sources') or []
    gone = leaving(groups, len(words))
    found = [{'takes': g, 'by': 'code'} for g in guesses(words, lines, keys, gone, embed)]
    reading, problems = collect(pdir, project, words, lines, keys)
    if reading:
        no = [spots(words, keys, sources, x['places']) for x in reading.get('not_same') or []]
        found = [f for f in found if not any(len(n) > 1 and hits(f['takes'], n) == len(f['takes']) for n in no)]
        for th in reading.get('thoughts') or []:
            takes = spots(words, keys, sources, th['places'])
            order = sorted(set(takes))
            if len(order) < 2:
                continue
            found = [f for f in found if f['by'] != 'code' or hits(f['takes'], order) < 2]
            if any(f['by'] == 'reader' and hits(f['takes'], order) == len(order) for f in found):
                continue                                          # the overlap of two parts: found twice
            stays = th.get('stays')
            keep = order.index(takes[stays - 1]) if isinstance(stays, int) and 1 <= stays <= len(takes) == len(th['places']) else None
            found.append({'takes': order, 'by': 'reader', 'thought': th['thought'], 'why': th['why'], 'keep': keep, 'all': stays == 'all'})
    cues, out = load_cues(), []
    for f in sorted(found, key=lambda f: f['takes'][0]):
        gid = f"M{lines[line_at(lines, f['takes'][0][0])]['n']}"          # by its first line, so another run finds the same names
        gid += next(x for x in ('', *'bcdefgh') if gid + x not in {g['id'] for g in out})
        g = describe(words, keys, lines, {'kind': 'THOUGHT', 'span': [f['takes'][0][0], f['takes'][-1][1]], 'notes': [],
                                          'payload': {'takes': [list(t) for t in f['takes']]}}, gid, cues, sounds, audio)
        g['by'] = f['by']
        for t, (i0, i1) in zip(g['takes'].values(), f['takes']):
            t['line'] = lines[line_at(lines, i0)]['n']
            t['around'] = [' '.join(w['w'] for w in words[max(0, i0 - AROUND):i0]), ' '.join(w['w'] for w in words[i1 + 1:i1 + 1 + AROUND])]
        last = list(g['takes'])[-1]
        if f.get('thought'):
            g['notes'].append(f"the thought: {f['thought']}")
        stays = last if f.get('keep') is None else list(g['takes'])[f['keep']]
        g['hint'] = ('the reader is not sure it is one thought: keep all, "sure": false' if f.get('all') else
                     f'the reader: keep {stays}' if f['by'] == 'reader' else f'a guess from the words: if it is one thought, keep {last}')
        g['hint'] += f" ({f['why']})" if f.get('why') else ''
        out.append(g)
    return out, gone, reading, problems


INTRO = ['# THE SAME THOUGHT AGAIN? (M groups) The takes say one thing, often in other words and a few lines apart. One thought,',
         '# one line: the last one stays, an earlier one only when it says more or lands better. Keep ALL when the takes are about',
         '# two different things, or it is a callback, a list or a joke. Unsure: keep all, "sure": false. One you leave out of',
         '# cut.json stays whole.']


def fresh(reading, project, lines):
    """The kept reading was made of the recording as it is now (`move` changes it)."""
    return bool(reading) and reading.get('layout') == layout(project.get('sources') or [], lines)


def text(g):
    """One M group as Claude reads it: each take with the words around it (are they about the same thing?)."""
    who = '' if g['by'] == 'code' else ', found by reading'
    rows = [f"[{g['id']}] THOUGHT, {len(g['takes'])} takes{who}   {fmt_ts(g['range'][0])}-{fmt_ts(g['range'][1])}"]
    for label, t in g['takes'].items():
        rows.append(f"  {label} L{t['line']} [{t['range'][0]:.2f}-{t['range'][1]:.2f}] ... {t['around'][0]} >>{t['text']}<< {t['around'][1]} ..."
                    f"   {'; '.join(t['notes'])}")
    return '\n'.join(rows + [f'  note: {n}' for n in g['notes']] + [f"  hint: {g['hint']}"])
