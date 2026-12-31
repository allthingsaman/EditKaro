"""Step 3: find the candidate problems in the recording, for Claude to decide on.

    python run.py takes <project>

Finds, from the words and the sound events (nothing is cut here):
  RETAKE   a line or a passage said again within a few minutes (the same or nearly the same words);
           several takes of one line form one group: A, B, C ... in time order
  RESTART  a sentence stopped half-way and started again ("Ravan ne Sita ko... Ravan ne Sita ko uthaya")
  FUMBLE   stuttered or repeated words ("ki ki ki"), a word cut off and said again ("Lan- Lanka")
  CUE      you talking to yourself ("ek baar phir se", "galat bola", "wait", "let me redo"), a clap
  INSTRUCTION   you telling your editor what to do ("yahan zoom karo", "Cursor ki website yahan dikhana",
           "put a text here"; data/edit_cues.txt): cut out, and passed on to the B-roll and polish planners
  UNCLEAR  a run of words the speech model was unsure of (mumbled, noise)
  THOUGHT  the same thought again in other words (EK-019, editkaro/thoughts.py): the M groups, an offer; --by-meaning
  HEAD / TAIL   the first and last lines (setup chatter like "recording on hai?") and the dead air
Long pauses are not listed one by one: `cut` shortens them by itself; only the count and the total
are given.

Words are compared by their SOUND, not their spelling ("kya" = "क्या", "mein" = "में"), because Hinglish
is written both ways and two takes can come back spelt differently.

Writes output/<project>/takes.txt (compact: what Claude reads) and takes.json (everything). A long
takes.txt is also split into takes-parts/part-NN.txt, so helper agents can decide the parts at the
same time; groups never cross a part edge.
"""
import argparse
import difflib
import math
import re
from pathlib import Path

from .common import (DATA, ROOT, die, fmt_ts, has_devanagari, is_filler, is_sentence_end, load_json, norm_token, project_dir,
                     preferences_block, save_json, settings, sound_key)
from . import timeline as tl

TAKES_V = 1

# ---- every threshold of the retake finder, in one place, with the reason ----
MIN_LINE_TOKENS = 3      # a line needs 3+ words (by sound) to be compared: "haan, bilkul" repeats by chance
RETAKE_SIM = 0.60        # share of the shorter take's words found again, in order, for a retake
RETAKE_STRONG = 0.80     # a short line (5 words or fewer) needs this much; so does a match whose lines begin
                         # with different real words ("PEHLA point ye hai" / "DOOSRA point ye hai" is two points
                         # said in the same pattern, not a retake)
SHORT_LINE = 5
LOOKAHEAD_EXTRA = 6      # the later take may be this many words longer than the earlier one
CHAIN_STEP = 2           # passage retakes: matched lines at most 2 lines apart on both sides form one passage
CHATTER_TOKENS = 6       # words between two takes ("nahi nahi, phir se") belong to the earlier take when
CHATTER_S = 20.0         # they are at most this many words and seconds; otherwise they are shown, not taken
RESTART_K = (6, 5, 4, 3, 2)   # a restart repeats the first 2-6 words of the stopped sentence ...
RESTART_REACH = 12       # ... within 12 words after them ...
RESTART_MAX_S = 12.0     # ... and 12 seconds
RESTART_PAUSE_2 = 0.30   # a 2-word restart needs a pause of this much (or a cue) before the new start
# 2.1.0 (task 001): fumbles found without a repeated sentence (settings "takes_other_words")
BROKEN_PAUSE = 0.5       # a stop on a joining word ("se", "ke", "and") needs a pause of this much after it ...
BROKEN_REACH = 10.0      # ... and a new start within this many seconds
BROKEN_LINK = 3          # the new start repeats one of its first 3 content words from the stopped piece
BROKEN_BACK = 25         # the stopped piece is searched at most this many words back
TRAIL_P = 0.5            # a mumble after a joining word ("member se tum yah."): its last word this unsure
SAID_AGAIN_REACH = 60.0  # two lines within a minute ...
SAID_AGAIN_RUN = 3       # ... that share a run of 3+ content words in order: the same idea said again
SAID_AGAIN_TOPIC = 3     # a run found in more lines than this is what the video is about, not a repeat
SAID_AGAIN_WHOLE = 25    # a line this short (in words) is taken whole; a longer one from the shared run's clause
PHRASE_MAX = 4           # a phrase of 2-4 words said twice in a row is a stutter
STRAY_PAUSE = 0.5        # a stray word: alone, a pause of this much, then the same word within 4 words
STRAY_REACH = 4
SENTENCE_MAX_WORDS = 30  # the end of the take that is kept is found within this many words
UNCLEAR_P = 0.45         # mean confidence under this ...
UNCLEAR_MIN_WORDS = 3    # ... over 3+ words ...
UNCLEAR_MIN_S = 1.5      # ... and 1.5+ seconds: mumbled or noise
STUTTER_GAP = 0.6        # repeated words count as a stutter only with less than this between them
STUTTER_PAUSE = 0.25     # a doubled word ("the the") is a stutter when there is a small stop between ...
STUTTER_LOW_P = 0.5      # ... or Whisper was unsure of one of them, or it is a small word (FUNCTION)
CUE_STANDALONE = 0.7     # a one-word cue ("wait", "ruko") counts only with a pause this long around it,
CUE_SHORT_LINE = 3       # or alone on a short line (at most 3 words)
INSTRUCTION_GAP = 5      # an edit instruction's words ("yahan ... website ... dikhana") at most 5 words apart
INSTRUCTION_LINE = 12    # a line this short (in words) that holds an instruction is all instruction;
INSTRUCTION_REACH = 6    # in a longer line it is its clause: up to 6 words each side, to a comma or full stop
HEAD_S, HEAD_LINES = 60.0, 5    # the first lines shown for setup chatter
TAIL_S, TAIL_LINES = 60.0, 4
LOUDER_DB = 1.5          # a take this much louder than the other is noted ("more energy")
TOKEN_CAP = 15000        # a takes.txt bigger than this (estimated tokens) is also split into parts
CONTEXT_CHARS = 90

# Hindi repeats some words on purpose ("dhire dhire", "alag alag", "kabhi kabhi"): not a stutter when doubled
REDUP = {sound_key(w) for w in (
    'dhire alag kabhi jaldi baar saath apne apni kya kaun ghar sab bade chhote kahin kuch thoda bahut haan '
    'garam taza sath pyar dekhte chalte karte bolte ek do teen very really bye no yes').split()}
# small words: a doubled one ("ki ki", "the the") is almost always a stutter
FUNCTION = {sound_key(w) for w in (
    'ki ka ke ko ne se hai hain tha thi the ye wo is us aur ya to toh ki mein par pe bhi hi na jo '
    'a an the i to of and so but in on is it that this he she we you they my'.split())}


def loose(word):
    """A light spelling-free form for a short list of known words: Roman letters, long vowels made short.
    (Unlike sound_key it keeps every vowel, so "kaha" and "ka" stay apart.)"""
    from .common import roman
    t = norm_token(word)
    t = roman(t) if has_devanagari(t) else t
    t = re.sub(r'[^a-z]', '', t)
    for x, y in (('aa', 'a'), ('ee', 'i'), ('ii', 'i'), ('oo', 'u'), ('w', 'v')):
        t = t.replace(x, y)
    return re.sub(r'(?<=[aeiou])n$', '', t) if len(t) > 3 else t


# words that can stand between two takes or before a restarted sentence without being content: small
# words, exclamations, and every word of the owner's cue list (data/retake_cues.txt)
CHATTER_WORDS = ('ki ka ke ko ne se hai hain tha thi the ye wo is us aur ya to toh mein main par pe bhi hi na jo '
                 'a an the i to of and so but in on it that this '
                 'nahi nahin haan han arre are yaar sorry okay ok achha acha hmm chalo wait matlab theek thik ek '
                 'minute second phir fir baar dobara dubara ruko ruk galat bola oh oops no yes yeah right again cut '
                 'redo let me one more time start over hold um uh')
CHATTER = set()


def _with_cue_words():
    """CHATTER: the small words plus every word of the owner's cue list (loaded once)."""
    global CHATTER
    words = CHATTER_WORDS.split()
    path = DATA / 'retake_cues.txt'
    if path.exists():
        for ln in path.read_text(encoding='utf-8').splitlines():
            words += ln.split('#', 1)[0].split()
    CHATTER = {loose(w) for w in words if loose(w)}


def chatty(word):
    """True for a small word, an exclamation or a cue word: not content."""
    if not CHATTER:
        _with_cue_words()
    return loose(word['w'] if isinstance(word, dict) else word) in CHATTER


# ---------------------------------------------------------------- loading

def load_cues(path=None):
    """The retake cue phrases (data/retake_cues.txt), each as a tuple of sound keys."""
    path = Path(path or DATA / 'retake_cues.txt')
    out = set()
    if path.exists():
        for ln in path.read_text(encoding='utf-8').splitlines():
            ln = ln.split('#', 1)[0].strip()
            keys = tuple(k for k in (sound_key(norm_token(t)) for t in ln.split()) if k)
            if keys:
                out.add(keys)
    return sorted(out, key=len, reverse=True)


def load_edit_cues(path=None):
    """The edit-instruction patterns (data/edit_cues.txt): [(type, [set of sound keys, one per word])]."""
    path = Path(path or DATA / 'edit_cues.txt')
    out = []
    if path.exists():
        for ln in path.read_text(encoding='utf-8').splitlines():
            ln = ln.split('#', 1)[0].strip()
            if ':' not in ln:
                continue
            kind, pattern = ln.split(':', 1)
            toks = [{k for k in (sound_key(norm_token(a)) for a in t.split('/')) if k} for t in pattern.split()]
            if toks and all(toks):
                out.append((kind.strip().lower(), toks))
    return out


def _in_order(idx, keys, toks):
    """The first place the pattern's words come in order (each at most INSTRUCTION_GAP words after the one
    before) among the word positions idx -> (first word, last word) or None."""
    for p in range(len(idx)):
        if keys[idx[p]] not in toks[0]:
            continue
        at, ok = p, True
        for t in toks[1:]:
            nxt = next((q for q in range(at + 1, min(len(idx), at + 2 + INSTRUCTION_GAP)) if keys[idx[q]] in t), None)
            if nxt is None:
                ok = False
                break
            at = nxt
        if ok:
            return idx[p], idx[at]
    return None


def _clause_end(word):
    return bool(re.search(r'[,;:.!?।]["\')]*$', word['w']))


def find_instructions(words, keys, ecues, lines):
    """Edit instructions said to the editor: [{'span', 'X', 'type', 'hit'}], at most one per line (its types joined)."""
    out = []
    for ln in lines:
        idx = [x for x in range(ln['i0'], ln['i1'] + 1) if keys[x]]
        hits = [(kind, h) for kind, toks in ecues for h in [_in_order(idx, keys, toks)] if h]
        if not hits:
            continue
        a, b = min(h[0] for _, h in hits), max(h[1] for _, h in hits)
        types = sorted({k for k, _ in hits}, key=lambda k: [x for x, _ in ecues].index(k))
        if len(idx) <= INSTRUCTION_LINE:
            x0, x1 = ln['i0'], ln['i1']
        else:
            x0 = a
            while x0 > ln['i0'] and a - x0 < INSTRUCTION_REACH and not _clause_end(words[x0 - 1]):
                x0 -= 1
            x1 = b
            while x1 < ln['i1'] and x1 - b < INSTRUCTION_REACH and not _clause_end(words[x1]):
                x1 += 1
        out.append({'span': [x0, x1], 'X': [x0, x1], 'type': '+'.join(types), 'hit': text_of(words, a, b)})
    return out


def keyed(words):
    """[sound key per word] ('' for fillers and empty words)."""
    out = []
    for w in words:
        t = norm_token(w['w'])
        out.append('' if (not t or is_filler(w)) else sound_key(t))
    return out


def text_of(words, i0, i1, limit=None):
    t = ' '.join(w['w'] for w in words[i0:i1 + 1])
    if limit and len(t) > limit:
        t = t[:limit - 3].rstrip() + '...'
    return t


def line_at(lines, i):
    """Index of the line holding word i."""
    lo, hi = 0, len(lines) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if lines[mid]['i0'] <= i:
            lo = mid
        else:
            hi = mid - 1
    return lo


def content_positions(keys, i0, i1):
    return [i for i in range(i0, i1 + 1) if keys[i]]


def match_blocks(a, b):
    """difflib's matching blocks of two key lists (in order). -> (matched count, blocks)."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    blocks = [m for m in sm.get_matching_blocks() if m.size]
    return sum(m.size for m in blocks), blocks


def sentence_end_after(words, i, limit=SENTENCE_MAX_WORDS, stop=None):
    """The last word of the sentence that word i is in: a sentence end, a pause of 0.6 s+, or `limit` words."""
    n = len(words) if stop is None else min(len(words), stop + 1)
    j = i
    while j + 1 < n and j - i < limit:
        if is_sentence_end(words[j]['w']) or words[j + 1]['s'] - words[j]['e'] >= 0.6:
            break
        j += 1
    return j


# ---------------------------------------------------------------- the detectors

def find_retakes(words, lines, keys, window):
    """Line pairs said again: [(line i, word span of the earlier take, word span of the later take, score)]."""
    import bisect
    pairs = []
    lk = [content_positions(keys, ln['i0'], ln['i1']) for ln in lines]
    cpos = [i for i, k in enumerate(keys) if k]           # every content word, for a fast "next n words"
    for i, li in enumerate(lines):
        pos = lk[i]
        if len(pos) < MIN_LINE_TOKENS:
            continue
        a = [keys[p] for p in pos]
        aset = set(a)
        for j in range(i + 1, len(lines)):
            lj = lines[j]
            if lj['s'] - li['e'] > window:
                break
            # the later take: from line j on, as many words as the earlier one plus a few
            c0 = bisect.bisect_left(cpos, lj['i0'])
            later = cpos[c0:c0 + len(a) + LOOKAHEAD_EXTRA]
            if not later or keys[later[0]] not in aset and len(aset & {keys[p] for p in later[:4]}) == 0:
                continue
            b = [keys[p] for p in later]
            if len(aset & set(b)) < RETAKE_SIM * len(a):
                continue
            got, blocks = match_blocks(a, b)
            score = got / len(a)
            if got < MIN_LINE_TOKENS or score < RETAKE_SIM:
                continue
            # a retake starts the sentence over: only small words ("toh", "so") may come before the match,
            # on either side, unless the lines are nearly the same
            lead = pos[:blocks[0].a] + later[:blocks[0].b]
            if score < RETAKE_STRONG and (any(not chatty(words[x]) for x in lead) or len(a) <= SHORT_LINE):
                continue
            # the later take begins at its first matched word and runs to the end of that sentence
            b0 = later[blocks[0].b]
            b_last = later[blocks[-1].b + blocks[-1].size - 1]
            b1 = sentence_end_after(words, b_last)
            # the earlier take starts where the repeated words start, when real words come before them
            # (they were said once and must not ride along with the take)
            a0 = li['i0'] if all(chatty(words[x]) for x in pos[:blocks[0].a]) else pos[blocks[0].a]
            pairs.append({'i': i, 'j': j, 'A': [a0, li['i1']], 'B': [b0, b1], 'score': round(score, 2)})
            break                       # the nearest later take of this line; the next one chains from it
    return pairs


def chain_passages(pairs):
    """Line pairs that move on together ((5, 9), (6, 10), (7, 11)) become one passage retake."""
    chains = []
    for p in sorted(pairs, key=lambda x: (x['i'], x['j'])):
        for c in chains:
            last = c[-1]
            if last['i'] < p['i'] <= last['i'] + CHAIN_STEP and last['j'] < p['j'] <= last['j'] + CHAIN_STEP \
                    and p['i'] < c[0]['j']:
                c.append(p)
                break
        else:
            chains.append([p])
    out = []
    for c in chains:
        out.append({'A': [c[0]['A'][0], max(x['A'][1] for x in c)], 'B': [c[0]['B'][0], max(x['B'][1] for x in c)],
                    'score': round(sum(x['score'] for x in c) / len(c), 2), 'lines': len(c)})
    return out


FAR_MIN_LINES = 2        # 1.1.0: a later file that says 2+ lines again from far back is a passage recorded again


def far_retakes(words, lines, keys, sources, window):
    """1.1.0: a later file (or stretch) that says again lines from farther back than the retake window: a passage
    recorded again later (often after the outro). The retake finder can't pair them (too far apart); `move` puts the
    new take next to the old one, and then it can. -> [{'part', 'new': [first, last line n], 'old': [first, last]}]"""
    out = []
    lk = [[keys[p] for p in content_positions(keys, ln['i0'], ln['i1'])] for ln in lines]
    for k in range(1, len(sources)):
        path = sources[k].get('path')
        if path is not None and any(s.get('path') == path for s in sources[:k]):
            continue                                    # a stretch of a file already seen (moved lines): not new
        mine = [j for j, ln in enumerate(lines) if ln.get('part', 0) == k]
        hits = []
        for j in mine:
            b = lk[j] + (lk[j + 1] if j + 1 < len(lines) and lines[j + 1].get('part', 0) == k else [])
            best = None
            for i, li in enumerate(lines):
                if li.get('part', 0) >= k or lines[j]['s'] - li['e'] <= window or len(lk[i]) < MIN_LINE_TOKENS \
                        or (path is not None and sources[li.get('part', 0)].get('path') == path):
                    continue
                got, _ = match_blocks(lk[i], b)
                score = got / len(lk[i])
                need = RETAKE_STRONG if len(lk[i]) <= SHORT_LINE else RETAKE_SIM
                if got >= MIN_LINE_TOKENS and score >= need and (best is None or score > best[1]):
                    best = (i, score)
            if best:
                hits.append(best[0])
        if len(set(hits)) >= FAR_MIN_LINES:
            out.append({'part': k, 'new': [lines[mine[0]]['n'], lines[mine[-1]]['n']],
                        'old': [lines[min(hits)]['n'], lines[max(hits)]['n']], 'lines': len(hits)})
    return out


GOODBYES = ('bye', 'see you', 'next video', 'milte hain', 'agle video', 'alvida', 'subscribe')


def after_goodbye(lines, sources, far=()):
    """1.1.0: later files recorded after the video already said goodbye: an outro, or a passage recorded again (often
    in other words, so the retake finder can't see it; Claude reads it and finds the passage by its meaning).
    -> [{'part', 'lines': [first, last line n], 'seconds', 'first': its first line, 'goodbye': line n}]"""
    out, seen = [], {f['part'] for f in far}
    bye = next((ln for ln in lines if any(g in ln['text'].lower() for g in GOODBYES)), None)
    if bye is None:
        return out
    for k in range(1, len(sources)):
        mine = [ln for ln in lines if ln.get('part', 0) == k]
        path = sources[k].get('path')
        if k in seen or not mine or mine[0]['s'] <= bye['e'] or bye.get('part', 0) == k \
                or (path is not None and any(s.get('path') == path for s in sources[:k])):
            continue
        out.append({'part': k, 'lines': [mine[0]['n'], mine[-1]['n']], 'seconds': round(float(sources[k]['duration']), 1),
                    'first': mine[0]['text'][:90], 'goodbye': bye['n']})
    return out


def retake_groups(words, lines, keys, window):
    """Matches joined into groups of takes. -> [{'takes': [[i0, i1], ...], 'score', 'lines'}]."""
    matches = chain_passages(find_retakes(words, lines, keys, window))
    # matches that share a take are one group (a line said three times: A~B and B~C)
    groups = []
    for m in matches:
        spans = [m['A'], m['B']]
        hit = [g for g in groups if any(s[0] <= t[1] and t[0] <= s[1] for s in spans for t in g['takes'])]
        merged = {'takes': [list(s) for s in spans], 'score': m['score'], 'lines': m['lines']}
        for g in hit:
            merged['takes'] += g['takes']
            merged['score'] = max(merged['score'], g['score'])
            merged['lines'] = max(merged['lines'], g['lines'])
            groups.remove(g)
        # overlapping spans of one group are one take
        takes = []
        for s in sorted(merged['takes']):
            if takes and s[0] <= takes[-1][1]:
                takes[-1][1] = max(takes[-1][1], s[1])
            else:
                takes.append(list(s))
        merged['takes'] = takes
        groups.append(merged)
    return groups


def with_chatter(words, keys, takes):
    """Chatter between two takes ("nahi nahi, ek baar phir se") belongs to the earlier take: when that
    take goes, it goes with it. Only cue words, small words and exclamations count as chatter (a few,
    within a few seconds); a real word between two takes is shown, never taken."""
    out = []
    for k, (i0, i1) in enumerate(takes):
        if k + 1 < len(takes):
            n0 = takes[k + 1][0]
            between = [i for i in range(i1 + 1, n0) if keys[i]]
            if n0 > i1 + 1 and len(between) <= CHATTER_TOKENS and words[n0]['s'] - words[i1]['e'] <= CHATTER_S \
                    and all(chatty(words[i]) or words[i].get('unsure') for i in between):
                i1 = n0 - 1
        out.append([i0, i1])
    return out


def find_restarts(words, keys, cues):
    """A sentence stopped and started again: [{'A': [i0, i1], 'B': [j0, j1], 'k': words repeated}]."""
    pos = [i for i, k in enumerate(keys) if k]
    out, p = [], 0
    while p < len(pos):
        found = None
        for k in RESTART_K:
            head = [keys[x] for x in pos[p:p + k]]
            if len(head) < k or (k == 2 and min(len(h) for h in head) < 2):
                continue
            for q in range(p + k, min(len(pos) - k + 1, p + k + RESTART_REACH + 1)):
                if [keys[x] for x in pos[q:q + k]] != head:
                    continue
                i0, j0 = pos[p], pos[q]
                if words[j0]['s'] - words[i0]['s'] > RESTART_MAX_S:
                    break
                # the stopped attempt has no finished sentence inside (its last word may end one)
                if any(is_sentence_end(words[x]['w']) for x in range(i0, j0 - 1)):
                    break
                if k == 2:
                    gap = words[j0]['s'] - words[j0 - 1]['e']
                    has_cue = cue_hits(keys, cues, i0, j0 - 1)
                    if gap < RESTART_PAUSE_2 and not has_cue:
                        continue
                # the stopped attempt is the beginning of the new one: its words after the repeated ones are
                # chatter or come again next ("Ravan ne Sita ko... nahi | Ravan ne Sita ko uthaya"). "Ravan ne
                # kaha. Ravan ne phir socha." are two sentences that start alike: not a restart.
                extra = [keys[x] for x in pos[p + k:q] if not chatty(words[x])]
                after = [keys[x] for x in pos[q + k:q + k + len(extra) + 2]]
                got, _ = match_blocks(extra, after)
                odd = len(extra) - got
                if odd > (0 if k == 2 else 1):
                    continue
                # ... and the new attempt goes further than the stopped one. "ki mujhe changes karne hain, to main
                # kahoonga ki mujhe changes karne hain." repeats a phrase on purpose (a quote): the "new
                # attempt" says less, not more.
                j1 = sentence_end_after(words, pos[q + k - 1])
                said = lambda x0, x1: sum(1 for x in range(x0, x1 + 1) if keys[x] and not chatty(words[x]))
                if said(j0, j1) <= said(i0, j0 - 1):
                    continue
                found = {'A': [i0, j0 - 1], 'B': [j0, j1], 'k': k}
                break
            if found:
                break
        if found:
            out.append(found)
            import bisect
            p = max(p + 1, bisect.bisect_left(pos, found['B'][0]))
        else:
            p += 1
    return out


# ---------------------------------------------------------------- 2.1.0: broken off, said again

def load_joining(path=None):
    """The joining words (data/joining_words.txt): {light spelling-free form (`loose`, which keeps the vowels: "tha"
    is not "the"): True when it can also end a real sentence (written with a ? after it)}."""
    path = Path(path or DATA / 'joining_words.txt')
    out = {}
    if path.exists():
        for ln in path.read_text(encoding='utf-8').splitlines():
            for t in ln.split('#', 1)[0].split():
                k = loose(t.rstrip('?'))
                if k:
                    out[k] = t.endswith('?')
    return out


def is_content(words, keys, i):
    """A word that carries meaning: not a filler, not a small word, not a one-letter sound."""
    return bool(keys[i]) and len(keys[i]) >= 2 and not chatty(words[i])


def sentence_start_before(words, j, limit=BROKEN_BACK):
    """The first word of the stretch word j is in: after a sentence end or a pause of 0.6 s, at most `limit` words back."""
    x = j
    while x > 0 and j - x < limit and not is_sentence_end(words[x - 1]['w']) \
            and words[x]['s'] - words[x - 1]['e'] < 0.6:
        x -= 1
    return x


def find_broken(words, keys, joining):
    """A sentence broken off and started again in new words ("... Ravan ne Sita ko uthane ke | Ravan ne
    kaha ..."): the stopped piece ends on a joining word with a pause after it (or a mumble after it) and a
    new start comes within BROKEN_REACH seconds. -> [{'A': [i0, i1], 'B': [j0, j1], 'stop': word, 'link': ...}]"""
    n = len(words)
    out, j = [], 0
    while j < n:
        if not keys[j] or loose(words[j]['w']) not in joining:
            j += 1
            continue
        e = None
        if j + 1 >= n or words[j + 1]['s'] - words[j]['e'] >= BROKEN_PAUSE:
            e = j
        else:
            # a mumble after the joining word: "pahle member se tum yah."
            for m in (j + 1, j + 2):
                if m < n and all(words[x + 1]['s'] - words[x]['e'] < 0.3 for x in range(j, m)) \
                        and words[m].get('p', 1.0) < TRAIL_P \
                        and (m + 1 >= n or words[m + 1]['s'] - words[m]['e'] >= BROKEN_PAUSE):
                    e = m
                    break
        if e is None:
            j += 1
            continue
        b0 = e + 1
        while b0 < n and not keys[b0]:
            b0 += 1
        if b0 >= n or words[b0]['s'] - words[e]['e'] > BROKEN_REACH:
            j = e + 1
            continue
        b1 = sentence_end_after(words, b0)
        ss = sentence_start_before(words, j)
        # does the new start repeat a word of the stopped piece? then the stopped piece starts there
        bc = [x for x in range(b0, min(b1, b0 + 8) + 1) if is_content(words, keys, x)][:BROKEN_LINK]
        link, a0 = None, ss
        for t, x in enumerate(bc):
            occ = [y for y in range(ss, j + 1) if keys[y] == keys[x] and is_content(words, keys, y)]
            if occ:
                link = words[x]['w']
                a0 = occ[-1] if t == 0 else ss
                break
        if link is None and not any(is_content(words, keys, x) for x in range(a0, e + 1)):
            j = e + 1                      # "To," alone: a hesitation, not a sentence
            continue
        if link is None and e == j and joining[loose(words[j]['w'])]:
            j = e + 1                      # "... lene ka." can end a sentence: a new start alone proves nothing
            continue
        out.append({'A': [a0, e], 'B': [b0, b1], 'stop': words[j]['w'], 'link': link,
                    'mumble': e > j})
        j = e + 1
    return out


def find_said_again(words, lines, keys):
    """The same idea said again: two lines within a minute that share a run of 3+ content words in order
    (a run most of the video repeats is its subject, not a repeat). Lines linked in a chain are one group.
    -> [{'takes': [[i0, i1], ...] (time order), 'run': text}]"""
    cont = [[i for i in range(ln['i0'], ln['i1'] + 1) if is_content(words, keys, i)] for ln in lines]
    seqs = [[keys[i] for i in c] for c in cont]

    def has_run(seq, run):
        k = len(run)
        return any(tuple(seq[x:x + k]) == run for x in range(len(seq) - k + 1))

    pairs = []
    for a in range(len(lines)):
        if len(seqs[a]) < SAID_AGAIN_RUN:
            continue
        for b in range(a + 1, len(lines)):
            if lines[b]['s'] - lines[a]['e'] > SAID_AGAIN_REACH:
                break
            if len(seqs[b]) < SAID_AGAIN_RUN:
                continue
            m = difflib.SequenceMatcher(None, seqs[a], seqs[b], autojunk=False).find_longest_match(
                0, len(seqs[a]), 0, len(seqs[b]))
            if m.size < SAID_AGAIN_RUN:
                continue
            run = tuple(seqs[a][m.a:m.a + m.size])
            if sum(1 for q in seqs if has_run(q, run)) > SAID_AGAIN_TOPIC:
                continue
            pairs.append((a, b, cont[a][m.a], cont[b][m.b], cont[b][m.b + m.size - 1]))
    groups = []
    for a, b, sa, sb, eb in pairs:
        hit = [g for g in groups if a in g['at'] or b in g['at']]
        g = {'at': {}, 'run': text_of(words, sb, eb, 60)}
        for h in hit:
            g['at'].update({k: min(v, g['at'].get(k, v)) for k, v in h['at'].items()})
            g['run'] = h['run']
            groups.remove(h)
        for ln, st in ((a, sa), (b, sb)):
            g['at'][ln] = min(st, g['at'].get(ln, st))
        groups.append(g)
    out = []
    for g in groups:
        takes = []
        for ln in sorted(g['at']):
            l = lines[ln]
            i0 = l['i0']
            if l['i1'] - l['i0'] + 1 > SAID_AGAIN_WHOLE:
                i0 = clause_start(words, g['at'][ln], l['i0'])
            takes.append([i0, l['i1']])
        out.append({'takes': takes, 'run': g['run']})
    return out


def clause_start(words, x, lo, back=6):
    """Where the clause of word x starts: up to `back` words earlier, no further than a sentence end or a pause of
    0.3 s, never before `lo`."""
    k = 0
    while x > lo and k < back and not is_sentence_end(words[x - 1]['w']) and words[x]['s'] - words[x - 1]['e'] < 0.3:
        x -= 1
        k += 1
    return x


def cue_hits(keys, cues, i0, i1):
    """[(first word, last word, cue)] of cue phrases inside words i0..i1."""
    pos = [i for i in range(i0, i1 + 1) if keys[i]]
    seq = [keys[i] for i in pos]
    out, k = [], 0
    while k < len(seq):
        for cue in cues:
            n = len(cue)
            if tuple(seq[k:k + n]) == cue:
                out.append((pos[k], pos[k + n - 1], cue))
                k += n - 1
                break
        k += 1
    return out


def find_cues(words, keys, cues, lines):
    """Cue phrases you say to yourself. A one-word cue only counts standing alone (a pause around it,
    or on a very short line): "chalo" and "wait" are ordinary words too."""
    out = []
    for i0, i1, cue in cue_hits(keys, cues, 0, len(words) - 1):
        if len(cue) == 1:
            before = words[i0]['s'] - words[i0 - 1]['e'] if i0 > 0 else 9.0
            after = words[i1 + 1]['s'] - words[i1]['e'] if i1 + 1 < len(words) else 9.0
            ln = lines[line_at(lines, i0)]
            short = len([x for x in range(ln['i0'], ln['i1'] + 1) if keys[x]]) <= CUE_SHORT_LINE
            if not (short or (before >= CUE_STANDALONE and after >= CUE_STANDALONE)):
                continue
        out.append({'span': [i0, i1], 'cue': ' '.join(w['w'] for w in words[i0:i1 + 1])})
    return out


def find_fumbles(words, keys, other=False):
    """Stutters ("ki ki ki", "is movie is movie") and a word cut off and said again ("Lan- Lanka").
    2.1.0 (`other`): a phrase of 3-4 words said twice in a row, and a stray word (alone, a pause, then said again).
    -> [{'span': [i0, i1], 'X': [x0, x1] (the words to drop), 'what': ..., 'own': True when it stays a group of
    its own inside a take that is kept}]"""
    out, i = [], 0
    while i < len(words):
        k = keys[i]
        if not k:
            i += 1
            continue
        if other:
            # a phrase said twice in a row: "Ravan ne Sita ko Ravan ne Sita ko"
            hit = next((m for m in range(PHRASE_MAX, 2, -1)
                        if i + 2 * m <= len(words) and all(keys[i:i + 2 * m])
                        and keys[i:i + m] == keys[i + m:i + 2 * m]
                        and words[i + m]['s'] - words[i + m - 1]['e'] < STUTTER_GAP
                        and any(is_content(words, keys, x) for x in range(i, i + m))), None)
            if hit:
                out.append({'span': [i, i + 2 * hit - 1], 'X': [i, i + hit - 1], 'own': True,
                            'what': f'phrase said twice "{text_of(words, i, i + hit - 1)}"'})
                i += 2 * hit
                continue
            # a stray word: "hai. ab, | Aur kyonki ab ..." (alone, a pause, then the same word within 4 words)
            if is_content(words, keys, i) and i + 1 < len(words) \
                    and words[i + 1]['s'] - words[i]['e'] >= STRAY_PAUSE \
                    and k in keys[i + 1:i + 1 + STRAY_REACH]:
                out.append({'span': [i, i + 1], 'X': [i, i], 'own': True,
                            'what': f'stray word "{words[i]["w"].strip(" ,.")}" said alone, then again'})
                i += 1
                continue
        # a run of the same word
        j = i
        while j + 1 < len(words) and keys[j + 1] == k and words[j + 1]['s'] - words[j]['e'] < STUTTER_GAP:
            j += 1
        reps = j - i + 1
        if reps >= 2:
            gap = max(words[x + 1]['s'] - words[x]['e'] for x in range(i, j))
            low = min(words[x].get('p', 1.0) for x in range(i, j + 1)) < STUTTER_LOW_P
            if reps >= 3 or (k not in REDUP and (k in FUNCTION or gap >= STUTTER_PAUSE or low)):
                out.append({'span': [i, j], 'X': [i, j - 1], 'what': f'"{words[i]["w"]}" said {reps} times'})
                i = j + 1
                continue
        # a two-word stutter: "is movie is movie"
        if i + 3 < len(words) and keys[i + 1] and keys[i:i + 2] == keys[i + 2:i + 4] \
                and words[i + 2]['s'] - words[i + 1]['e'] < STUTTER_GAP and k not in REDUP:
            out.append({'span': [i, i + 3], 'X': [i, i + 1], 'what': f'"{text_of(words, i, i + 1)}" said twice'})
            i += 4
            continue
        # a word cut off and said again: "Lan- Lanka", "ki- kitna"
        if i + 1 < len(words) and keys[i + 1] and len(k) >= 2 and keys[i + 1].startswith(k) and keys[i + 1] != k \
                and words[i + 1]['s'] - words[i]['e'] < 0.5 \
                and (words[i]['w'].rstrip().endswith(('-', '—', '–')) or words[i].get('p', 1.0) < 0.7
                     or words[i]['e'] - words[i]['s'] < 0.15):
            out.append({'span': [i, i + 1], 'X': [i, i], 'what': f'"{words[i]["w"]}" cut off, then "{words[i + 1]["w"]}"'})
            i += 2
            continue
        i += 1
    return out


def find_unclear(words):
    """Runs of words the speech model was unsure of: [[i0, i1], ...]."""
    out, i = [], 0
    while i < len(words):
        if words[i].get('p', 1.0) >= UNCLEAR_P and not words[i].get('unsure'):
            i += 1
            continue
        j = i
        while j + 1 < len(words) and words[j + 1]['s'] - words[j]['e'] < 1.0 and \
                (words[j + 1].get('p', 1.0) < 0.6 or words[j + 1].get('unsure')):
            j += 1
        run = words[i:j + 1]
        mean = sum(w.get('p', 1.0) for w in run) / len(run)
        if len(run) >= UNCLEAR_MIN_WORDS and run[-1]['e'] - run[0]['s'] >= UNCLEAR_MIN_S and \
                (mean < UNCLEAR_P or all(w.get('unsure') for w in run)):
            out.append([i, j])
        i = j + 1
    return out


# ---------------------------------------------------------------- facts about a take

def loudness(audio, a, b, sr=16000):
    """Mean loudness (dB) of the sound between a and b, or None."""
    import numpy as np
    if audio is None:
        return None
    x = audio[int(a * sr):int(b * sr)]
    if len(x) < sr // 10:
        return None
    return float(10 * np.log10(np.mean(x.astype('float64') ** 2) + 1e-12))


def take_notes(words, keys, span, nxt_word, cues, sounds):
    """Plain facts about one take: complete or not, the pause after, cues, coughs or noises inside."""
    i0, i1 = span
    notes = []
    last = words[i1]
    if is_sentence_end(last['w']):
        notes.append('complete')
    else:
        notes.append('no sentence end')
    if nxt_word is not None:
        gap = nxt_word['s'] - last['e']
        if gap >= 0.8:
            notes.append(f'then {gap:.1f} s pause')
    hits = cue_hits(keys, cues, i0, i1)
    if hits:
        notes.append('cue ' + ', '.join(f'"{text_of(words, a, b)}"' for a, b, _ in hits[:2]))
    a, b = words[i0]['s'], words[i1]['e']
    for kind in ('cough', 'clap', 'noise', 'laughter'):
        evs = [e for e in sounds.get(kind, []) if e[0] < b and e[1] > a]
        if evs:
            what = evs[0][3] if kind == 'noise' and len(evs[0]) > 3 else kind
            notes.append(f'{what} at {fmt_ts(evs[0][0])}')
    p = sum(w.get('p', 1.0) for w in words[i0:i1 + 1]) / max(1, i1 - i0 + 1)
    if p < 0.6:
        notes.append(f'unclear words (confidence {p:.2f})')
    return notes


# ---------------------------------------------------------------- building the groups

PRIORITY = {'RETAKE': 0, 'RESTART': 1, 'BROKEN': 2, 'SAID_AGAIN': 3, 'CUE': 4, 'FUMBLE': 5, 'UNCLEAR': 6, 'INSTRUCTION': 7}
TAKE_KINDS = ('RETAKE', 'RESTART', 'BROKEN', 'SAID_AGAIN', 'THOUGHT')      # groups of takes A, B, C ...: the last one stays


def going(g):
    """The take spans of a group that will most likely go: every take but the last."""
    takes = g['payload'].get('takes') if g['kind'] in TAKE_KINDS else None
    return [list(t) for t in takes[:-1]] if takes else []


def inside_share(span, spans):
    """The share of the words span[0]..span[1] that lie inside one of the spans."""
    n = span[1] - span[0] + 1
    return sum(1 for x in range(span[0], span[1] + 1) if any(a <= x <= b for a, b in spans)) / max(1, n)


def build(pdir, project, words, lines, sounds, cfg, audio=None):
    keys = keyed(words)
    cues = load_cues()
    _with_cue_words()
    window = float(cfg.get('retake_window', 180))
    raw = []                     # (kind, span [i0, i1], payload)

    for g in retake_groups(words, lines, keys, window):
        raw.append(('RETAKE', [g['takes'][0][0], g['takes'][-1][1]], g))
    for r in find_restarts(words, keys, cues):
        raw.append(('RESTART', [r['A'][0], r['B'][1]], {'takes': [r['A'], r['B']], 'k': r['k']}))
    for c in find_cues(words, keys, cues, lines):
        raw.append(('CUE', c['span'], c))
    other = bool(cfg.get('takes_other_words', True))       # 2.1.0: broken off, said again, phrase twice, stray word
    if other:
        for r in find_broken(words, keys, load_joining()):
            raw.append(('BROKEN', [r['A'][0], r['B'][1]], {'takes': [r['A'], r['B']], 'stop': r['stop'], 'link': r['link'],
                                                           'mumble': r['mumble']}))
        for r in find_said_again(words, lines, keys):
            raw.append(('SAID_AGAIN', [r['takes'][0][0], r['takes'][-1][1]], r))
    for f in find_fumbles(words, keys, other):
        raw.append(('FUMBLE', f['span'], f))
    for u in find_unclear(words):
        raw.append(('UNCLEAR', u, {}))

    # claps: a classic take marker; only those in a pause (a clap over words is likely something else)
    for ev in sounds.get('clap', []):
        inside = [i for i, w in enumerate(words) if w['s'] < ev[1] and w['e'] > ev[0]]
        if not inside:
            k = next((i for i, w in enumerate(words) if w['s'] >= ev[1]), len(words) - 1)
            raw.append(('CUE', [max(0, k - 1), k], {'clap': ev, 'cue': f'clap ({ev[2]:.2f})'}))

    # one problem, one group: a smaller find inside a bigger one becomes a note of the bigger one
    raw.sort(key=lambda r: (PRIORITY[r[0]], r[1][0]))
    kept = []
    for kind, span, payload in raw:
        if kind in ('BROKEN', 'SAID_AGAIN'):
            # a take that an earlier group already removes is no new finding
            gone = [x for h in kept for x in going(h)]
            broken_a = [h['payload']['takes'][0] for h in kept if h['kind'] == 'BROKEN']
            if all(inside_share(t, gone) >= 0.5 or any(inside_share(a, [t]) >= 0.5 for a in broken_a)
                   for t in payload['takes'][:-1]):
                continue
            note = (f'stops on "{payload["stop"].strip(" ,.")}"' + (' and a mumble' if payload['mumble'] else '')
                    + (f', the new start says "{payload["link"].strip(" ,.")}" again' if payload['link'] else '')
                    if kind == 'BROKEN' else f'the same words in each: "{payload["run"]}"')
            kept.append({'kind': kind, 'span': span, 'payload': payload, 'notes': [note],
                         'cover': [list(t) for t in payload['takes']]})
            continue
        host = next((h for h in kept if any(span[0] <= c[1] and c[0] <= span[1] for c in h.get('cover') or [h['span']])
                     and PRIORITY[h['kind']] <= PRIORITY[kind]), None)
        # 2.1.0: a stumble found by the new finders stays a group of its own inside a take that is kept
        if host and kind == 'FUMBLE' and payload.get('own') and host['kind'] in TAKE_KINDS \
                and inside_share(span, going(host)) < 0.5:
            host = None
        if host:
            if kind == 'RESTART' and host['kind'] == 'RETAKE':
                if not any(payload['takes'][0][0] >= t[0] and payload['takes'][0][1] <= t[1]
                           for t in host['payload']['takes']):
                    host['notes'].append(f'a restart inside: "{text_of(words, *payload["takes"][0], limit=50)}"')
            elif kind == 'CUE':
                host['notes'].append(f'cue {payload["cue"]!r} at {fmt_ts(words[span[0]]["s"])}')
            elif kind == 'FUMBLE':
                host['notes'].append(f'{payload["what"]} at {fmt_ts(words[span[0]]["s"])}')
            elif kind == 'UNCLEAR':
                host['notes'].append(f'unclear words at {fmt_ts(words[span[0]]["s"])}')
            continue
        kept.append({'kind': kind, 'span': span, 'payload': payload, 'notes': []})
    # edit instructions are their own groups, never folded into another (each one has a job to pass on)
    for ins in find_instructions(words, keys, load_edit_cues(), lines):
        kept.append({'kind': 'INSTRUCTION', 'span': ins['span'], 'payload': ins, 'notes': []})
    kept.sort(key=lambda g: words[g['span'][0]]['s'])

    groups = []
    for n, g in enumerate(kept, 1):
        groups.append(describe(words, keys, lines, g, f'G{n}', cues, sounds, audio))
    return groups, keys


def describe(words, keys, lines, g, gid, cues, sounds, audio):
    """One group as stored in takes.json (times in recording seconds)."""
    kind, span, payload = g['kind'], g['span'], g['payload']
    out = {'id': gid, 'kind': kind, 'takes': {}, 'options': {}, 'notes': list(g['notes'])}
    if kind in TAKE_KINDS:
        takes = with_chatter(words, keys, payload['takes'])
        loud = []
        for k, (i0, i1) in enumerate(takes):
            label = chr(ord('A') + k)
            nxt = words[i1 + 1] if i1 + 1 < len(words) else None
            out['takes'][label] = {'range': [round(words[i0]['s'], 2), round(words[i1]['e'], 2)], 'words': [i0, i1],
                                   'text': text_of(words, i0, i1), 'notes': take_notes(words, keys, [i0, i1], nxt, cues, sounds)}
            loud.append(loudness(audio, words[i0]['s'], words[i1]['e']))
        if all(x is not None for x in loud) and len(loud) >= 2:
            ref = min(loud)
            for (label, t), db in zip(out['takes'].items(), loud):
                if db - ref >= LOUDER_DB:
                    t['notes'].append(f'+{db - ref:.0f} dB louder')
        span = [takes[0][0], takes[-1][1]]
        if kind == 'RETAKE' and payload.get('lines', 1) > 1:
            out['notes'].insert(0, f"a passage of {payload['lines']} lines said again")
        complete = [lb for lb, t in out['takes'].items() if 'complete' in t['notes']]
        last = list(out['takes'])[-1]
        out['hint'] = (f'keep {complete[-1]} (the last complete take)' if complete
                       else f"keep {last} (the last take)")
        if kind == 'BROKEN':
            out['hint'] = f'keep {last} (the new start); the first stopped half-way. Unsure: keep both, "sure": false'
        elif kind == 'SAID_AGAIN':
            out['hint'] = (f'keep {last} (the last one), unless an earlier one says more; if so, or if it is a list or '
                           'a joke said twice on purpose, keep all. Unsure: keep all, "sure": false')
        if kind == 'RETAKE' and len(complete) == len(out['takes']) and not any(
                'cue' in n or 'pause' in n for t in out['takes'].values() for n in t['notes']):
            out['hint'] += '; every take is complete and nothing says "retake": maybe said twice on purpose?'
    elif kind == 'FUMBLE':
        x0, x1 = payload['X']
        out['options']['X'] = {'range': [round(words[x0]['s'], 2), round(words[x1 + 1]['s'] - 0.02, 2)],
                               'words': [x0, x1], 'text': text_of(words, x0, x1)}
        out['what'] = payload['what']
        out['hint'] = 'remove X if the stumble is clearly heard; small ones can stay'
    elif kind == 'CUE':
        i0, i1 = span
        if 'clap' in payload:
            ev = payload['clap']
            out['options']['X'] = {'range': [round(ev[0], 2), round(ev[1], 2)], 'words': None, 'text': '(a clap)'}
            out['what'] = 'a clap in a pause (a take marker?)'
        else:
            ln = lines[line_at(lines, i0)]
            line_tokens = [x for x in range(ln['i0'], ln['i1'] + 1) if keys[x]]
            x0, x1 = (ln['i0'], ln['i1']) if len(line_tokens) <= CHATTER_TOKENS else (i0, i1)
            out['options']['X'] = {'range': [round(words[x0]['s'], 2), round(words[x1]['e'], 2)], 'words': [x0, x1],
                                   'text': text_of(words, x0, x1)}
            out['what'] = f'cue {payload["cue"]!r}'
            span = [min(span[0], x0), max(span[1], x1)]
        out['hint'] = 'remove X only if it is you talking to yourself, not to the viewer'
    elif kind == 'INSTRUCTION':
        x0, x1 = payload['X']
        out['options']['X'] = {'range': [round(words[x0]['s'], 2), round(words[x1]['e'], 2)], 'words': [x0, x1],
                               'text': text_of(words, x0, x1)}
        out['type'] = payload['type']
        out['what'] = f"{payload['type']} instruction? \"{payload['hit']}\""
        out['hint'] = ('said to your editor, not the viewer? remove X and write "instruction": what to do, in plain '
                       'words (it goes to the B-roll and polish planners); for the viewer ("yahan dekhiye"): keep all')
    elif kind == 'UNCLEAR':
        i0, i1 = span
        out['options']['X'] = {'range': [round(words[i0]['s'], 2), round(words[i1]['e'], 2)], 'words': [i0, i1],
                               'text': text_of(words, i0, i1)}
        out['what'] = 'words the speech model was unsure of (mumbled, noise, another voice)'
        out['hint'] = 'usually keep; remove X only if it is clearly a mumbled attempt that was said again'
    out['span'] = span
    out['range'] = [round(words[span[0]]['s'], 2), round(words[span[1]]['e'], 2)]
    li0, li1 = line_at(lines, span[0]), line_at(lines, span[1])
    out['lines'] = [lines[li0]['n'], lines[li1]['n']]
    out['before'] = lines[li0 - 1]['text'] if li0 > 0 else ''
    out['after'] = lines[li1 + 1]['text'] if li1 + 1 < len(lines) else ''
    return out


def head_tail_info(words, lines, total):
    """The first and last lines (for setup chatter) and the dead air at both ends."""
    first, last = words[0], words[-1]
    head = [ln for ln in lines if ln['s'] <= HEAD_S][:HEAD_LINES]
    tail = [ln for ln in lines if ln['e'] >= total - TAIL_S][-TAIL_LINES:]
    return {'silence_before': round(first['s'], 2), 'silence_after': round(total - last['e'], 2),
            'head': [{'n': ln['n'], 'range': [round(ln['s'], 2), round(ln['e'], 2)], 'text': ln['text']} for ln in head],
            'tail': [{'n': ln['n'], 'range': [round(ln['s'], 2), round(ln['e'], 2)], 'text': ln['text']} for ln in tail]}


def pause_info(words, cfg, sounds):
    """How many pauses `cut` will shorten, and the time that saves (with no removals at all)."""
    gone = [False] * len(words)
    protect = [(e[0], e[1]) for e in sounds.get('laughter', [])]
    cuts = tl.pause_cuts(words, gone, [], cfg, protect)
    long = sorted(((words[i + 1]['s'] - words[i]['e'], words[i]['e']) for i in range(len(words) - 1)), reverse=True)
    return {'count': len([c for c in cuts if c[2] == 'pause']), 'fillers': len([c for c in cuts if c[2] == 'filler']),
            'saved': round(sum(c[1] - c[0] for c in cuts), 1),
            'longest': [[round(t, 2), round(g, 1)] for g, t in long[:5] if g >= 3.0]}


# ---------------------------------------------------------------- writing

def ctx(text):
    text = text or ''
    return text if len(text) <= CONTEXT_CHARS else text[:CONTEXT_CHARS - 3].rstrip() + '...'


def group_text(g):
    """One group in the compact form Claude reads."""
    a, b = g['range']
    if g['kind'] in TAKE_KINDS:
        title = f"[{g['id']}] {g['kind']}, {len(g['takes'])} takes"
    else:
        title = f"[{g['id']}] {g['kind']}: {g.get('what', '')}"
    rows = [f"{title:<72} {fmt_ts(a)}-{fmt_ts(b)}  (L{g['lines'][0]}"
            + (f"-L{g['lines'][1]})" if g['lines'][1] != g['lines'][0] else ')')]
    for label, t in g['takes'].items():
        r = t['range']
        rows.append(f"  {label} [{r[0]:.2f}-{r[1]:.2f}] \"{t['text']}\"   {'; '.join(t['notes'])}")
    for label, t in g['options'].items():
        r = t['range']
        rows.append(f"  {label} [{r[0]:.2f}-{r[1]:.2f}] \"{t['text']}\"")
    for n in g['notes']:
        rows.append(f'  note: {n}')
    rows.append(f"  before: \"{ctx(g['before'])}\"   after: \"{ctx(g['after'])}\"")
    rows.append(f"  hint: {g['hint']}")
    return '\n'.join(rows)


def header(project, data, extra=''):
    if data.get('game'):                                 # EK-028
        from .gamecut import text
        return [f"# Fumbles in the gaming video \"{project.get('title') or project.get('name')}\" "
                f"({fmt_ts(project.get('duration') or 0)}, lines L1-L{data['lines']}){extra}",
                f"# {len(data['groups'])} group(s) to decide"
                + (': ' + ', '.join(f'{v} {k}' for k, v in data['counts'].items() if v) if data['groups'] else ''),
                '# format: takes A, B, C in time order (X = a suggested removal) with [start-end] in recording seconds.',
                '# Rules: .claude/skills/edit-video/references/deciding-takes.md, "A gaming video".',
                *text(data, project.get('name') or 'PROJECT'), *([*data['said_again'], ''] if data.get('said_again') else [])]
    p, ht = data['pauses'], data['head_tail']
    rows = [f"# Retakes and problems in \"{project.get('title') or project.get('name')}\" "
            f"({fmt_ts(project.get('duration') or 0)}, lines L1-L{data['lines']}){extra}",
            f"# {len(data['groups'])} group(s) to decide: "
            + ', '.join(f'{v} {k}' for k, v in data['counts'].items() if v),
            f"# pauses: {p['count']} pause(s) over {data['max_pause']} s and {p['fillers']} um/uh are shortened by `cut` "
            f"by itself ({fmt_ts(p['saved'])} saved). Keep a dramatic pause with keep_pauses in cut.json.",
            '# format: takes A, B, C in time order (X = a suggested removal) with [start-end] in recording seconds,',
            '#         then notes, the line before and after, and a hint. Decide EVERY group in cut.json',
            '#         (rules: .claude/skills/edit-video/references/deciding-takes.md).', '']
    rows.append(f"[HEAD] silence before the first word: {ht['silence_before']:.1f} s (cut by itself). First lines:")
    rows += [f"  L{x['n']} [{x['range'][0]:.2f}-{x['range'][1]:.2f}] {x['text']}" for x in ht['head']]
    rows.append('  -> setup chatter ("recording on hai?") goes in extra_removals; nothing to do otherwise')
    rows.append(f"[TAIL] silence after the last word: {ht['silence_after']:.1f} s (cut by itself). Last lines:")
    rows += [f"  L{x['n']} [{x['range'][0]:.2f}-{x['range'][1]:.2f}] {x['text']}" for x in ht['tail']]
    rows.append('  -> chatter after the outro ("bas, band karo") goes in extra_removals')
    if p['longest']:
        rows.append('[LONG PAUSES] ' + ', '.join(f"{g:.0f} s at {fmt_ts(t)}" for t, g in p['longest'])
                    + '  (shortened by itself; say in notes if something happens there)')
    if data.get('actions'):
        from . import actions
        rows += [actions.text(a) for a in data['actions']]
    for f in data.get('far') or []:
        rows.append(f"[RECORDED AGAIN?] {far_text(project.get('name') or 'PROJECT', f)}")
    for f in data.get('after_goodbye') or []:
        rows.append(f"[AFTER THE GOODBYE] {late_text(project.get('name') or 'PROJECT', f)}")
    rows.append('')
    return rows


def est_tokens(text):
    """Rough token count: Roman text ~4 characters a token, Devanagari ~1.5."""
    dev = len(re.findall('[ऀ-ॿ]', text))
    return int((len(text) - dev) / 4 + dev / 1.5)


def thought_text(data):
    """The M groups at the end of takes.txt ([] when there are none)."""
    from . import thoughts
    return [*thoughts.INTRO, '', '\n\n'.join(thoughts.text(g) for g in data['thoughts'])] if data.get('thoughts') else []


def write(pdir, project, data):
    body = [group_text(g) for g in data['groups']]
    text = '\n'.join(header(project, data) + ['\n\n'.join(body), ''] + thought_text(data) + [''])
    (pdir / 'takes.txt').write_text(text, encoding='utf-8')
    parts_dir = pdir / 'takes-parts'
    for old in parts_dir.glob('part-*.txt') if parts_dir.exists() else []:
        old.unlink()
    tokens = est_tokens(text)
    parts = []
    try:
        where = pdir.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        where = pdir.resolve().as_posix()
    to_share = tokens - est_tokens('\n'.join(thought_text(data)))     # the M groups are no helper's: Claude decides them
    if to_share > TOKEN_CAP and len(body) > 1:
        n = math.ceil(to_share / TOKEN_CAP)
        per = math.ceil(len(body) / n)
        parts_dir.mkdir(exist_ok=True)
        for k in range(n):
            chunk = data['groups'][k * per:(k + 1) * per]
            if not chunk:
                continue
            name = f'part-{k + 1:02d}'
            extra = f"   PART {k + 1} of {n}: groups {chunk[0]['id']}-{chunk[-1]['id']} only"
            head = header(project, data, extra)
            if k > 0:                            # HEAD / TAIL belong to the first / last part only
                head = [h for h in head if not (h.startswith(('[HEAD]', '  L', '  ->', '[TAIL]')) or re.match(r'\[A\d', h))]
            from . import lessons
            head[1:1] = preferences_block() + lessons.lines(pdir, 'cut')   # 2.1.0: his preferences and his cut rules, once per part
            txt = '\n'.join(head + ['\n\n'.join(group_text(g) for g in chunk), '',
                                    f'TASK: decide groups {chunk[0]["id"]}-{chunk[-1]["id"]}; write {where}/takes-parts/{name}.json '
                                    f'in the cut.json format (decisions for these groups only'
                                    + ('; extra_removals for the HEAD/TAIL chatter' if k in (0, n - 1) else '') + ').'])
            (parts_dir / f'{name}.txt').write_text(txt, encoding='utf-8')
            parts.append({'name': name, 'groups': [g['id'] for g in chunk], 'tokens': est_tokens(txt)})
    return tokens, parts


def run(pdir, quiet=False, embed=None, actions=None):
    """actions: the actions with no words when they are known already (EK-021: the same pauses in another order)."""
    from .quickwords import refuse
    refuse(pdir)
    project = load_json(pdir / 'project.json', {}) or {}
    words = load_json(pdir / 'transcript' / 'words.json')
    lines = load_json(pdir / 'transcript' / 'sentences.json')
    if not words or not lines:
        die(f'no transcript in {pdir.name}: run `python run.py transcribe {pdir.name}` first')
    cfg = settings()
    sounds = load_json(pdir / 'sounds.json', {}) or {}
    audio = None
    try:
        import soundfile as sf
        audio, _ = sf.read(str(pdir / 'audio16k.wav'), dtype='float32')
    except Exception:
        pass
    from . import gamecut
    game = gamecut.for_takes(pdir, project, words, cfg, quiet)    # EK-028: None for every video that isn't a game
    if game:
        cfg = gamecut.settings_for(cfg)
    from .voiceonly import settings_for                 # EK-032: only his voice: a story teller's pauses stay
    cfg = settings_for(project, cfg)
    groups, keys = build(pdir, project, words, lines, sounds, cfg, audio)
    counts = {k: sum(1 for g in groups if g['kind'] == k) for k in PRIORITY}
    from . import thoughts
    again, problems, reading, to_read = [], [], None, []
    if thoughts.on(cfg) and not game:                    # EK-019: the same thought in other words
        embed = embed or thoughts.embedder()
        again, gone, reading, problems = thoughts.build(pdir, project, words, lines, keys, groups, sounds, audio, embed)
        if not thoughts.fresh(reading, project, lines):
            to_read = thoughts.write_reading(pdir, project, words, lines, gone, again, est_tokens)
    total = project.get('duration') or words[-1]['e']
    far = far_retakes(words, lines, keys, project.get('sources') or [], float(cfg.get('retake_window', 180)))
    late = after_goodbye(lines, project.get('sources') or [], far)
    data = {'v': TAKES_V, 'groups': groups, 'counts': counts, 'lines': len(lines),
            'max_pause': cfg.get('max_pause', 0.6), 'pauses': pause_info(words, cfg, sounds),
            'head_tail': head_tail_info(words, lines, total), 'far': far, 'after_goodbye': late,
            'actions': ([] if game else find_actions(pdir, project, words, lines, cfg)) if actions is None else actions,
            'thoughts': again}
    if game:
        data.update(game=game, max_pause=None)
        from . import saidagain                          # 1 January 2027: live talk that turns one thing over and over: an offer
        if offers := saidagain.for_takes(project, words, lines):
            data['said_again'] = offers
    tokens, parts = write(pdir, project, data)
    data['tokens'], data['parts'] = tokens, parts
    data['groups'] = groups + data.pop('thoughts')       # one list for `cut`; the M groups last
    data['to_read'] = [name for name, _ in to_read]
    save_json(pdir / 'takes.json', data)
    if not quiet:
        print(f"-> {len(groups)} group(s)" + (': ' + ', '.join(f'{v} {k.lower()}' for k, v in counts.items() if v) if groups else ': nothing to decide'))
        if game:
            q = game['list']
            print(f"   a gaming video: {len(q)} quiet stretch(es) of the game go by themselves "
                  f"({fmt_ts(sum(x['range'][1] - x['range'][0] for x in q))}); look at game/quiet-NN.jpg first" if q else
                  '   a gaming video: something is said or happens all the way, nothing is cut for being quiet')
        else:
            print(f"   pauses: {data['pauses']['count']} to shorten ({fmt_ts(data['pauses']['saved'])} saved)")
        print(f"   takes.txt: about {tokens} tokens")
        if parts:
            print(f"   long: also split into {len(parts)} parts for helper agents: "
                  + ', '.join(f"takes-parts/{p['name']}.txt ({p['groups'][0]}-{p['groups'][-1]})" for p in parts))
        if again:
            print(f"   {len(again)} thought(s) said again in other words, maybe: the M groups at the end of takes.txt"
                  + ('' if to_read else ' (the reading is in them)'))
        for p in problems:
            print(f'   ! {p}')
        if to_read:
            print(f"   to read once for thoughts said twice: takes-meaning/{', '.join(n for n, _ in to_read)} (about "
                  f"{sum(t for _, t in to_read)} tokens), then  python run.py takes {pdir.name} --by-meaning"
                  + ('' if embed else '   (the meaning model could not be loaded: only the reading finds them)'))
        for f in far:
            print(f"   ! {far_text(pdir.name, f)}")
        for f in late:
            print(f"   ! {late_text(pdir.name, f)}")
        if data['actions']:
            print(f"   {len(data['actions'])} action(s) with no words, pictures in takes-actions/: "
                  + ', '.join(f"{a['id']} {fmt_ts(a['range'][0])} ({a['where']})" for a in data['actions']))
        if data.get('said_again'):
            print(f"   one thing said again and again: {len(data['said_again']) - 2} place(s), an offer at the top of takes.txt")
        if project.get('stream'):                           # 1 January 2027: a scene that begins after what it is about
            from .scenestart import lines as begins_after
            for ln in begins_after(pdir, project):
                print(ln)
    return data


def find_actions(pdir, project, words, lines, cfg):
    """2.1.0 (task 005): things that happen on screen while nothing is said (editkaro/actions.py). Never stops `takes`."""
    try:
        from . import actions
        return actions.find(pdir, project, words, lines, cfg)
    except Exception as e:                      # a video that can't be read: no actions, the list still comes
        print(f'   (actions in the pauses not looked at: {e})')
        return []


def far_text(name, f):
    return (f"part {f['part'] + 1} (L{f['new'][0]}-L{f['new'][1]}) says again {f['lines']} lines of L{f['old'][0]}-"
            f"L{f['old'][1]}: recorded again later? To choose between them line by line, put it next to the old take: "
            f"python run.py move {name} L{f['new'][0]}-L{f['new'][1]} --after L{f['old'][1]}  (check where the old "
            f"passage really ends in transcript.txt first)")


def late_text(name, f):
    return (f"part {f['part'] + 1} (L{f['lines'][0]}-L{f['lines'][1]}, {fmt_ts(f['seconds'])}) was recorded after the "
            f"goodbye (L{f['goodbye']}); it starts \"{f['first']}\". An outro, or a passage recorded again (maybe in "
            f"other words)? If it redoes something said earlier, find that passage by its meaning in transcript.txt and "
            f"put the new take right after it: python run.py move {name} L{f['lines'][0]}-L{f['lines'][1]} --after "
            f"<the old passage's last line>")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--by-meaning', action='store_true', help='EK-019: only the thoughts said again in other words (the M '
                    'groups), with what the reading of takes-meaning/read-NN.txt found')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.by_meaning:
        from . import thoughts
        if not thoughts.on(settings()):
            die('settings "retakes_by_meaning" is false: thoughts said again in other words are not looked for')
        data = run(pdir)
        again = [g for g in data['groups'] if g['kind'] == 'THOUGHT']
        print('\n' + ('\n'.join([*thoughts.INTRO, '', '\n\n'.join(thoughts.text(g) for g in again)]) if again else
                      '-> no thought said twice in other words'))
        return
    run(pdir)
    print(f"-> {pdir / 'takes.txt'}")
    print(f'next: Claude reads takes.txt and writes cut.json; then  python run.py cut {pdir.name} --check')


if __name__ == '__main__':
    main()
