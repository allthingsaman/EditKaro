"""EK-047: a known line and what the speech model heard. Two questions, one way to answer them:

    find(words, line)     where somebody says one of the lines of docs/your-voice.md in a recording: every try of it, with the words that
                          are missing, wrong or too much (`myvoice`)
    heard(text, words)    how much of a line is really heard in a made voice (`say`)

Words are compared by their sound ("video" and "वीडियो", "kya" and "क्या": common.sound_key), and two words heard as one, or one as two,
count as the same ("EditKaro", "edit karo").
"""
import functools
import re

import numpy as np

from .common import DATA, has_devanagari, load_json, norm_token, sound_key

LIKE = 0.6                  # two words this much alike are the same word, heard a little differently
SURE = 0.7                  # ... asked of two words that are taken for one
TRY_FROM = 0.6              # this much of a line is heard: somebody tried to say it
PART_FROM = 0.3             # ... and from here on it was begun
EXTRA = 0.5                 # what a word too many costs (a missing one: 1)


def load():
    """data/voice_lines.json: {'lines', 'questions', 'sample'}."""
    return load_json(DATA / 'voice_lines.json')


def as_said(text, who):
    """A line as a man (0) or a woman (1) says it: "{deta|deti}"."""
    return re.sub(r'\{([^|{}]*)\|([^{}]*)\}', lambda m: m[who + 1], text)


def versions(line):
    """The ways a line may be said: [{'lang': 'hi'|'en', 'who': 0|1|None, 'words': as the voice model wants them, 'keys': [(sound, sound)]}]."""
    out = []
    for who in (0, 1) if '{' in line['hinglish'] else (0,):
        roman, hindi = as_said(line['hinglish'], who).split(), as_said(line['hindi'], who).split()
        out.append({'lang': 'hi', 'who': who if '{' in line['hinglish'] else None, 'words': [w.replace('_', ' ') for w in hindi],
                    'keys': [(key(a), key(b)) for a, b in zip(roman, hindi)]})
    en = line['english'].split()
    return [*out, {'lang': 'en', 'who': None, 'words': en, 'keys': [(key(w),) * 2 for w in en]}]


@functools.lru_cache(20000)
def key(word):
    return sound_key(norm_token(word.replace('_', '')))


HINDI = ('ज़ीरो एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस '
         'उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास '
         'पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर '
         'चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे '
         'पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे').split()
ENGLISH = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen '
           'twenty thirty forty fifty sixty seventy eighty ninety').split()


def spelled(word, lang='hi'):
    """The speech model writes a number as digits, nobody says it that way: "5" -> ["पाँच"], "24" -> ["twenty", "four"]. Another word stays."""
    n = norm_token(word).replace(',', '')
    if not re.fullmatch(r'\d{1,4}', n):
        return [word]
    n, hi = int(n), lang == 'hi'
    out = []
    for size, name in ((1000, 'हज़ार' if hi else 'thousand'), (100, 'सौ' if hi else 'hundred')):
        if n >= size:
            out += [(HINDI if hi else ENGLISH)[n // size], name]
            n %= size
    if n or not out:
        out += [HINDI[n]] if hi else [ENGLISH[n]] if n < 20 else [ENGLISH[18 + n // 10], *([ENGLISH[n % 10]] if n % 10 else [])]
    return out


def alike(a, b):
    """How alike two sounds are, 0 to 1."""
    from rapidfuzz import fuzz
    return fuzz.ratio(a, b) / 100 if a and b else 0.0


def _table(keys, said):
    """How alike every word of the line and every heard word are (line x heard)."""
    from rapidfuzz import fuzz, process
    if not said:
        return np.zeros((len(keys), 0))
    got = [process.cdist([k[j] for k in keys], said, scorer=fuzz.ratio) / 100 for j in (0, 1)]
    return np.maximum(*got) * np.array([[bool(w) for w in said]])


def tables(keys, said):
    """(one to one, one word of the line heard as two, two words of the line heard as one)."""
    two_heard = [a + b for a, b in zip(said, said[1:])]
    two_said = [tuple(x + y for x, y in zip(a, b)) for a, b in zip(keys, keys[1:])]
    one = _table(keys, said)
    split, joined = np.zeros(one.shape), np.zeros(one.shape)
    # (two together only when that is nearer than one of them alone: "apni" is not "apni awaaz")
    if two_heard:
        split[:, 1:] = _table(keys, two_heard)
        split[:, 1:] *= split[:, 1:] > np.maximum(one[:, 1:], one[:, :-1])
    if two_said:
        joined[1:] = _table(two_said, said)
        joined[1:] *= joined[1:] > np.maximum(one[1:], one[:-1])
    return one, split, joined


def _path(one, split, joined, shut, whole=False):
    """The cheapest way through a line (rows) in the heard words (columns); shut: words another try has taken. whole: all heard words
    count, not only the best stretch. -> (cost, end column, [(line word, [heard words], how alike)], heard words too many)."""
    n, m = one.shape
    far = 1e6
    extra = np.where(shut, far, EXTRA)
    run = np.concatenate([[0.0], np.cumsum(extra)])
    D = np.zeros((n + 1, m + 1))
    if whole:
        D[0] = run

    c1 = np.where(one >= LIKE, 1 - one, 1.0) + np.where(shut, far, 0)               # (another word in its place: as if it were missing)
    c2, c3 = (np.where(s >= SURE, 1.01 - s, far) + np.where(shut, far, 0) for s in (split, joined))
    for i in range(1, n + 1):
        row = D[i - 1] + 1.0                                                    # this word of the line isn't there
        row[1:] = np.minimum(row[1:], D[i - 1, :-1] + c1[i - 1])
        if m > 1:
            row[2:] = np.minimum(row[2:], D[i - 1, :-2] + c2[i - 1, 1:] + np.where(shut[:-1], far, 0))
        if i > 1:
            row[1:] = np.minimum(row[1:], D[i - 2, :-1] + c3[i - 1])
        D[i] = np.minimum.accumulate(row - run) + run if i < n or whole else row    # words too many in between
    j = m if whole else int(np.argmin(D[n]))
    end, best, got, many = j, float(D[n, j]), [], []
    i = n
    while i:
        d = D[i, j]
        if j and abs(d - D[i - 1, j - 1] - c1[i - 1, j - 1]) < 1e-6:
            got.append((i - 1, [j - 1], float(one[i - 1, j - 1])))
            i, j = i - 1, j - 1
        elif j > 1 and abs(d - D[i - 1, j - 2] - c2[i - 1, j - 1] - (far if shut[j - 2] else 0)) < 1e-6:
            got.append((i - 1, [j - 2, j - 1], float(split[i - 1, j - 1])))
            i, j = i - 1, j - 2
        elif j and i > 1 and abs(d - D[i - 2, j - 1] - c3[i - 1, j - 1]) < 1e-6:
            got += [(i - 1, [j - 1], float(joined[i - 1, j - 1])), (i - 2, [j - 1], float(joined[i - 1, j - 1]))]
            i, j = i - 2, j - 1
        elif abs(d - D[i - 1, j] - 1.0) < 1e-6:
            got.append((i - 1, [], 0.0))
            i -= 1
        else:
            many.append(j - 1)
            j -= 1
    if whole:
        many += range(j)
    return best, end, got[::-1], sorted(many)


def find(words, line, taken=(), most=8):
    """Every try of a line in a recording's words ([{'w', 's', 'e'}]), in the order they were said. A try:
    {'said': how much of it is heard (0 to 1), 's', 'e', 'i0', 'i1': its first and last heard word, 'lang', 'who',
     'words': [[the word as the voice model wants it, [heard words], how alike]], 'many': heard words that don't belong}.
    taken: heard words other lines have. What was only begun (under TRY_FROM) counts as a try only when nothing better is there."""
    said = {lang: [key(''.join(spelled(w['w'], lang))) for w in words] for lang in ('hi', 'en')}
    shut = np.zeros(len(words), bool)
    shut[list(taken)] = True
    if not len(words):
        return []
    ways, out, begun = [(v, tables(v['keys'], said[v['lang']])) for v in versions(line)], [], []
    while len(out) < most and not shut.all():
        best = None
        for v, t in ways:
            c, end, got, many = _path(*t, shut)
            share = 1 - c / len(v['words'])
            if best is None or share > best[0] + 1e-9:
                best = (share, v, got, many)
        share, v, got, many = best
        there = [k for _, ks, _ in got for k in ks]
        if share < PART_FROM or not there:
            break
        a, b = min(there), max(there)
        t = {'said': round(share, 3), 's': words[a]['s'], 'e': words[b]['e'], 'i0': a, 'i1': b, 'lang': v['lang'], 'who': v['who'],
             'words': [[v['words'][i], ks, round(s, 2)] for i, ks, s in got], 'many': [k for k in many if a < k < b]}
        if share < TRY_FROM:
            begun.append(t)
            break
        out.append(t)
        shut[a:b + 1] = True
    return sorted(out or begun, key=lambda t: t['s'])


def heard(text, words):
    """How much of `text` is heard in words (a list of words): (the share of its words, how alike all of it is by its letters)."""
    from rapidfuzz import fuzz
    line = [w for w in (key(w) for w in re.sub(r'\[[a-z ]+\]', ' ', text).split()) if w]     # ("[laughs]" is a mark, not a word)
    lang = 'hi' if has_devanagari(text) else 'en'
    said = [w for w in (key(w) for word in words for w in spelled(word, lang)) if w]
    if not line:
        return 1.0, 1.0
    if not said:
        return 0.0, 0.0
    keys = [(w, w) for w in line]
    _, _, got, many = _path(*tables(keys, said), np.zeros(len(said), bool), whole=True)
    ok = sum(s >= LIKE for _, _, s in got)
    return round(max(0.0, ok - 0.5 * len(many)) / len(line), 3), round(fuzz.ratio(''.join(line), ''.join(said)) / 100, 3)
