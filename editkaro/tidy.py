"""No made-up words: words Whisper invented during laughter or noise, and loops, are marked "unsure".
(Copied from ClipKaro's clipper/tidy.py; same owner, MIT.)

Whisper makes up words where nobody speaks clearly: during laughter and noise. This marks those words
"unsure" (it never removes or moves a word): the retake finder then treats them as unclear speech,
and Claude sees "(unclear)" in front of such a line. It marks:
  * words during a laugh (found by the sound pass) that Whisper was unsure of (under 0.6), and laugh
    sounds written out as words ("ha ha", "हा हा"); clear words said while laughing stay;
  * "झाल", a word nobody says: Whisper writes it for noise and music in Hindi videos;
  * loops: a phrase of 1-4 words said 3 or more times in a row when it is a known made-up loop
    ("कर दो कर दो कर दो") or Whisper was unsure of it (mean under 0.6); and of a phrase said 8 or more
    times in a row, everything after the first 3. A real stutter heard clearly ("ki ki ki", sure) stays
    as it is: it is what the retake finder looks for.
`transcribe` runs this by itself.
"""
import re

from .common import norm_token

LAUGH_P = 0.6            # during a laugh, words under this confidence are marked unsure
LOOP_P = 0.6             # a loop Whisper was this unsure of is made up
LONG_LOOP = 8            # a phrase said this often in a row is a loop past its first KEEP_OF_LONG
KEEP_OF_LONG = 3
JUNK = {'झाल'}                                   # never a real word in these videos
JUNK_LOOPS = {('कर', 'दो'), ('झाला', 'है'), ('झाल',)}
LAUGH_WORD = re.compile(r'^(ha|haha+|ah?ha+|he+he+|hi+hi+|हा+|हाहा+|हे+हे+|ही+ही+|lol)$')


def _loops(words):
    """[(start, n, repeats)]: a phrase of n words said `repeats` times in a row (3 or more)."""
    toks = [norm_token(w['w']) for w in words]
    out, i = [], 0
    while i < len(toks):
        best = None
        for n in (1, 2, 3, 4):
            g = toks[i:i + n]
            if len(g) < n or not all(g):
                continue
            k = 1
            while toks[i + k * n:i + (k + 1) * n] == g:
                k += 1
            if k >= (4 if n == 1 else 3) and (best is None or k * n > best[1] * best[2]):
                best = (i, n, k)
        if best:
            out.append(best)
            i += best[1] * best[2]
        else:
            i += 1
    return out


def tidy_words(words, cues=None):
    """(words with "unsure" marks added, {reason: count}). Never removes or moves a word."""
    out = [dict(w) for w in words]
    why = {}

    def mark(i, reason):
        if not out[i].get('unsure'):
            out[i]['unsure'] = True
            why[reason] = why.get(reason, 0) + 1

    toks = [norm_token(w['w']) for w in out]
    for i, t in enumerate(toks):
        if t in JUNK:
            mark(i, 'noise word')
    laughs = [(s, e) for s, e, *_ in (cues or {}).get('laughter', [])]
    for i, w in enumerate(out):
        mid = (w['s'] + w['e']) / 2
        in_laugh = any(s <= mid <= e for s, e in laughs)
        laughy = bool(LAUGH_WORD.match(toks[i])) and (
            in_laugh or (i > 0 and LAUGH_WORD.match(toks[i - 1])) or
            (i + 1 < len(toks) and LAUGH_WORD.match(toks[i + 1])))
        if laughy or (in_laugh and w.get('p', 1.0) < LAUGH_P):
            mark(i, 'laughter')
    for i, n, k in _loops(out):
        seg = out[i:i + n * k]
        phrase = tuple(toks[i:i + n])
        mean = sum(w.get('p', 1.0) for w in seg) / len(seg)
        if phrase in JUNK_LOOPS or mean < LOOP_P:
            for j in range(i, i + n * k):
                mark(j, 'loop')
        elif k >= LONG_LOOP:
            for j in range(i + n * KEEP_OF_LONG, i + n * k):
                mark(j, 'loop')
    return out, why


def report(why):
    if not why:
        return 'nothing to tidy'
    return ', '.join(f'{v} word(s) {k}' for k, v in why.items()) + ': marked unclear'


