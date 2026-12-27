"""Fix a misheard word (or phrase) everywhere in the transcript in one go.
(Copied from ClipKaro's clipper/fixword.py; same owner, MIT.)

    python run.py fixword <project> "Ravn" "Ravan"              # every place it was heard
    python run.py fixword <project> "lanka le" "Lanka le"      # a phrase
    python run.py fixword <project> "bow" "boat" --at 2107.5   # only the one nearest that second
    python run.py fixword <project> "Ravn" "Ravan" --dry       # show what would change
    python run.py fixword <project> "Ravn" "Ravan" --his       # he said so: a name is kept for his next video of the same game

It changes transcript/words.json (each word keeps its time; a phrase that becomes more or fewer words
shares the same stretch of time) and rebuilds sentences.json and transcript.txt. The first fix copies
words.json to words-before-fixes.json. A fixed word can make two takes match better: run `takes`
again afterwards (your cut.json decisions are kept; check that the group numbers still fit).

EK-033: a fix reaches everything made from the words: the .srt files, the words the plans point at ("say" in plan.json,
polish.json, the opening), the texts on screen that carry the old word, the posting texts. A fixed word is marked ("fixed": true, and
"was": what was heard), so nothing hears it again, and a plan written with the old word still finds its place.
"""
import argparse
import re
import shutil
from pathlib import Path

from .common import (_CLOSERS, SENT_END, die, fmt_ts, load_json, norm_token, project_dir, save_json)

TRAIL = SENT_END + ',;:' + _CLOSERS


def _tail(word):
    """The punctuation at the end of a word: 'faced?' -> '?'."""
    w = word.rstrip()
    k = len(w)
    while k and w[k - 1] in TRAIL:
        k -= 1
    return w[k:]


def find_all(words, phrase):
    """Start indexes where the phrase's words follow each other (case and punctuation ignored)."""
    want = [norm_token(t) for t in phrase.split()]
    want = [t for t in want if t]
    if not want:
        return [], 0
    hits = [i for i in range(len(words) - len(want) + 1)
            if all(norm_token(words[i + k]['w']) == t for k, t in enumerate(want))]
    return hits, len(want)


def replace_at(words, i, n, new_text, fixed=False):
    """The n words from i replaced by new_text's words: one for one keeps each time; otherwise the
    new words share the old stretch by their length. The old last word's punctuation stays.
    fixed (EK-033): somebody corrected it: "fixed", sure (p 1), and "was" says what was heard before."""
    old = words[i:i + n]
    new = new_text.split()
    tail = _tail(old[-1]['w'])
    if tail and not new[-1].endswith(tail):
        new[-1] += tail
    keep = {k: v for k, v in old[0].items() if k == 'lang'} if all('lang' in w for w in old) else {}
    p = min(w.get('p', 1.0) for w in old)
    if len(new) == len(old):
        out = [{**{k: v for k, v in w.items() if k != 'unsure'}, 'w': t} for w, t in zip(old, new)]
        was = [w.get('was', w['w']) for w in old]
    else:
        a, b = old[0]['s'], old[-1]['e']
        weights = [max(1, len(t)) for t in new]
        total, at, out = sum(weights), a, []
        for t, wt in zip(new, weights):
            e = at + (b - a) * wt / total
            out.append({'w': t, 's': round(at, 3), 'e': round(e, 3), 'p': p, **keep})
            at = e
        was = [' '.join(x for x in (w.get('was', w['w']) for w in old) if x)] + [''] * (len(new) - 1)
        if all(w.get('caption') is False for w in old):
            out = [{**w, 'caption': False} for w in out]
    if fixed:
        out = [{**w, 'p': 1.0, 'fixed': True, 'was': x} for w, x in zip(out, was)]
    return words[:i] + out + words[i + n:], len(out)


# ---------------------------------------------------------------- EK-033: a fix reaches everything

def as_heard(words, ks):
    """[(word number, token, the last word now in its place)] of these words as they were heard before anybody corrected them: a plan
    written with the old words still finds its place. [] when none of them was corrected."""
    ks = list(ks)
    if not any('was' in words[k] for k in ks):
        return []
    out = []
    for k in ks:
        toks = [t for t in (norm_token(x) for x in str(words[k].get('was', words[k]['w'])).split()) if t]
        if not toks and out and words[k].get('was') == '':         # (one word heard, two said: both are its place)
            out[-1] = (*out[-1][:2], k)
        out += [(k, t, k) for t in toks]
    return out


# where the words of the transcript are quoted, and the keys that hold a quote; and the texts a viewer reads
QUOTES = ('cut.json', 'plan.json', 'polish.json', 'timeline.json', 'brief.json', 'read/reader.json', 'proof/proof.json', 'project.json',
          'storyboard/choices.json')
SHOWN = {'polish.json': ('text', 'graphics', 'fun'), 'project.json': ('title', 'video_name'), 'final/post-texts.json': None}

OUR_OWN = ('joke', 'freeze', 'black', 'title', 'endcard')       # polish.json "fun": what we wrote ("words" are his own)


def _swap(text, old, new):
    """The words `old` in a text written as `new`, whatever their case; the punctuation around them stays, and capital letters stay
    capital letters ("CHATAYO!" -> "JATAYU!"). Done twice it changes nothing ("Raj" -> "Raj Kumar", not "Raj Kumar Kumar")."""
    toks = re.split(r'(\s+)', text)
    at = [k for k, t in enumerate(toks) if norm_token(t)]
    want, k, hit = [t for t in (norm_token(x) for x in old.split()) if t], 0, False
    have, right = [norm_token(toks[x]) for x in at], [t for t in (norm_token(x) for x in new.split()) if t]
    inside = [j for j in range(len(right) - len(want) + 1) if right[j:j + len(want)] == want]
    while want and k + len(want) <= len(at):
        some = at[k:k + len(want)]
        if have[k:k + len(want)] != want or any(k >= j and have[k - j:k - j + len(right)] == right for j in inside):
            k += 1
            continue
        first, last = toks[some[0]], toks[some[-1]]
        loud = all(toks[x].isupper() and len(norm_token(toks[x])) > 1 for x in some)
        lead = first[:next(n for n, c in enumerate(first) if norm_token(c))]
        word = new.strip().strip(TRAIL)
        toks[some[0]] = lead + (word.upper() if loud else word) + _tail(last)
        for x in range(some[0] + 1, some[-1] + 1):
            toks[x] = ''
        k, hit = k + len(want), True
    return ''.join(toks) if hit else text


def _numbers(d):
    """The line numbers a plan's entry names itself: "line", its anchor's, "from" to "to", "lines"."""
    def n(x):
        m = re.fullmatch(r'\s*L?(\d+)\s*', str(x), re.I) if isinstance(x, (str, int)) and not isinstance(x, bool) else None
        return int(m[1]) if m else None
    out = {n(d.get('line'))} | {n(x) for x in d.get('lines') or [] if isinstance(d.get('lines'), list)}
    if isinstance(d.get('anchor'), dict):
        out.add(n(d['anchor'].get('line')))
    a, b = (n(d['from']) if str(d.get('from')).upper().startswith('L') else None), n(d.get('to'))
    if a is not None:
        out |= set(range(a, (b if b is not None and b >= a else a) + 1))
    return out - {None}


def _walk(x, changes, keys, lines=frozenset()):
    """The quotes (and, keys None, every text) in a plan put right. -> (the same thing, how many texts changed)"""
    if isinstance(x, dict):
        here, n, out = _numbers(x) or lines, 0, {}
        if keys and 'text' in keys and x.get('kind') in OUR_OWN:   # (a joke's text is ours, not a quote: "Light him up?" is not his misheard "light")
            changes = [c for c in changes if not c.get('everyday')]
        for k, v in x.items():
            if isinstance(v, str) and (keys is None or k in keys):
                new = _all(v, changes, here)
                n += new != v
                v = new
            elif isinstance(v, (dict, list)):
                v, m = _walk(v, changes, keys if keys is None or k != 'words' else None, here)
                n += m
            out[k] = v
        return out, n
    if isinstance(x, list):
        got = [_walk(v, changes, keys, lines) if isinstance(v, (dict, list)) else
               ((new := _all(v, changes, lines)), int(new != v)) if isinstance(v, str) and keys is None else (v, 0) for v in x]
        return [g[0] for g in got], sum(g[1] for g in got)
    return x, 0


def _all(text, changes, lines):
    """A text whose entry names these lines, with the corrections that are about it."""
    for c in changes:
        if lines & c['lines'] or c['gone']:
            text = _swap(text, c['old'], c['new'])
    return text


def reach(pdir, changes):
    """The plans and the texts made from the words, with the corrections in them. changes: [{'old', 'new', 'lines' (the lines
    it was corrected in), 'gone' (the old word is nowhere else in the video)}]. A place is changed when its entry names one of these
    lines; any other one only when the old word is gone and is no ordinary word (a name). -> ['polish.json (2)', ...]"""
    from .unclear import is_ordinary
    changes = [{**c, 'lines': set(c['lines']), 'everyday': (e := all(is_ordinary(w) for w in c['old'].split())), 'gone': c['gone'] and not e} for c in changes]
    done = []
    for name in dict.fromkeys((*QUOTES, *SHOWN)):
        f = Path(pdir) / name
        doc = load_json(f, None) if f.exists() else None
        if not isinstance(doc, dict):
            continue
        n = 0
        if name in QUOTES:
            doc, n = _walk(doc, changes, ('say',))
        if name in SHOWN:
            for k in SHOWN[name] or list(doc):
                if isinstance(doc.get(k), str):
                    new = _all(doc[k], changes, set())
                    n, doc[k] = n + (new != doc[k]), new
                elif k in doc:
                    doc[k], m = _walk(doc[k], changes, ('text',) if name == 'polish.json' else None)
                    n += m
        if n:
            save_json(f, doc)
            done.append(f'{name} ({n})')
    return done


def still(pdir):
    """The corrections once more in the plans and the texts: one written after an answer came, from a list made before it, may hold the
    old word again. `polish` and `post` call it before they read theirs. -> as `reach`"""
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    lines, changes, k = load_json(Path(pdir) / 'transcript' / 'sentences.json') or [], {}, 0
    while k < len(words):
        a, k = k, k + 1
        if not (words[a].get('fixed') and words[a].get('was')):
            continue
        while k < len(words) and words[k].get('fixed') and words[k].get('was') == '':
            k += 1
        old, new = words[a]['was'].strip().strip(TRAIL), ' '.join(w['w'] for w in words[a:k]).strip().strip(TRAIL)
        if [norm_token(t) for t in old.split()] != [norm_token(t) for t in new.split()] or old.lower() != new.lower():
            c = changes.setdefault((norm_token(old), new), {'old': old, 'new': new, 'lines': set()})
            c['lines'] |= {ln['n'] for ln in lines if ln['i0'] <= k - 1 and ln['i1'] >= a}
    for c in changes.values():
        c['gone'] = not find_all(words, c['old'])[0]
    return reach(pdir, changes.values()) if changes else []


def put(pdir, spots, words=None, fixed=True):
    """The corrections written: spots [(first word, how many, the right words)]. The transcript, its lines, the .srt files, the plans and
    the texts. -> {'places', 'reached': [...], 'moved': the lines have other numbers now}"""
    pdir = Path(pdir)
    tdir = pdir / 'transcript'
    words = words if words is not None else load_json(tdir / 'words.json')
    before = load_json(tdir / 'sentences.json') or []
    if not (tdir / 'words-before-fixes.json').exists():
        shutil.copy2(tdir / 'words.json', tdir / 'words-before-fixes.json')
    changes = {}
    for i, n, right in sorted(spots, key=lambda x: -x[0]):      # from the end, so earlier indexes stay right
        old, part = ' '.join(w['w'] for w in words[i:i + n]).strip().strip(TRAIL), words[i].get('part')
        c = changes.setdefault((norm_token(old), right), {'old': old, 'new': right, 'lines': set()})
        c['lines'] |= {ln['n'] for ln in before if ln['i0'] <= i + n - 1 and ln['i1'] >= i}
        words, k = replace_at(words, i, n, right, fixed)
        for w in words[i:i + k]:
            if part is not None:
                w['part'] = part
    for c in changes.values():
        c['gone'] = not find_all(words, c['old'])[0]
    write(pdir, words)
    after = load_json(tdir / 'sentences.json') or []
    return {'places': len(spots), 'reached': reach(pdir, changes.values()), 'moved': [ln['s'] for ln in before] != [ln['s'] for ln in after]}


def write(pdir, words):
    """words.json, the lines made from it, and the .srt files that are there already."""
    from .transcribe import write_transcript
    pdir = Path(pdir)
    write_transcript(pdir, words, load_json(pdir / 'project.json', {}) or {})
    timeline = load_json(pdir / 'timeline.json')
    if timeline and any((pdir / f).exists() for f in ('clean.srt', 'preview.srt', 'resolve/captions.srt')):
        from .captions import write_all
        write_all(pdir, timeline)


def keep_fixed(old, new):
    """The words of a new transcription with his corrections of the old one still in it: a corrected stretch replaces what was heard
    there this time."""
    runs, cur = [], None
    for k, w in enumerate(old):
        if not (w.get('fixed') or w.get('caption') is False):
            cur = None
        elif cur:
            cur.append(w)
        else:
            cur = [w]
            runs.append(cur)
    for run in runs:
        a, b = run[0]['s'], run[-1]['e']
        mid = [(w['s'] + w['e']) / 2 for w in new]
        if any(w.get('fixed') for w in run):
            new = sorted([w for w, m in zip(new, mid) if not a - 0.05 <= m <= b + 0.05] + run, key=lambda w: w['s'])
        else:
            new = [{**w, 'caption': False} if a - 0.05 <= m <= b + 0.05 else w for w, m in zip(new, mid)]
    return new


def next_steps(pdir, got):
    """What is still made from the old words, in one line ('' = nothing)."""
    pdir, steps = Path(pdir), []
    if got.get('moved'):
        steps.append('the lines have other numbers now: check the plans (broll --check, polish --check)')
    drawn = any(x.get('kind') == 'words' for x in (load_json(pdir / 'polish.json', {}) or {}).get('fun') or [] if isinstance(x, dict))    # (words he said)
    if (drawn or any(x.startswith(('polish.json', 'timeline.json')) for x in got.get('reached') or [])) and (load_json(pdir / 'timeline.json', {}) or {}).get('polish'):
        steps.append(f'python run.py polish {pdir.name} --build')
    if (pdir / 'resolve').exists():
        steps.append(f'python run.py export {pdir.name}')
    return ', then '.join(steps)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('wrong', help='the word or phrase as it is in the transcript now')
    ap.add_argument('right', help='what it should say')
    ap.add_argument('--at', type=float, default=None, help='only the place nearest this second of the recording')
    ap.add_argument('--dry', action='store_true', help='only show what would change')
    ap.add_argument('--his', action='store_true', help='he said so himself: a name is remembered for the next video of the same game or series')
    a = ap.parse_args()
    if not a.right.split():
        die('the new text is empty')
    pdir = project_dir(a.project)
    tdir = pdir / 'transcript'
    words = load_json(tdir / 'words.json')
    if not words:
        die(f'no transcript in {pdir}: run `python run.py transcribe` first')
    hits, n = find_all(words, a.wrong)
    if not hits:
        die(f'"{a.wrong}" is not in the transcript (`python run.py find {pdir.name} "{a.wrong}"` searches more loosely)')
    if a.at is not None:
        hits = [min(hits, key=lambda i: abs(words[i]['s'] - a.at))]
    for i in hits:
        print(f"   {fmt_ts(words[i]['s'])}  {' '.join(w['w'] for w in words[max(0, i - 4):i + n + 4])}")
    print(f'-> "{a.wrong}" -> "{a.right}": {len(hits)} place(s) {"would change" if a.dry else "changed"}')
    if a.dry:
        return
    got = put(pdir, [(i, n, a.right) for i in hits], words)
    print('   words.json, sentences.json and transcript.txt updated (as first heard: words-before-fixes.json)')
    if got['reached']:
        print('   also in: ' + ', '.join(got['reached']))
    if a.his:
        from . import heardnames
        for ln in heardnames.learn(pdir, [(a.wrong, a.right)]):
            print('   ' + ln)
    steps = next_steps(pdir, got)
    if steps:
        print(f'next: {steps}')
    print(f'next: python run.py takes {pdir.name}   (if the fix touches a retake)')


if __name__ == '__main__':
    main()
