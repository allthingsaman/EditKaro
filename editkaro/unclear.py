"""EK-033 The words that were hard to hear: found, and the few that matter most asked once.

    python run.py unclear <project>                    find them and make the list (8 at most); --listen: a second model hears them too
    python run.py unclear <project> --open             the page: a play button, two guesses and a box a row (run it in the background)
    python run.py unclear <project> --fix "W1=Jatayu" "W3=not me" "W4=leave"      his answers when he gives them in the chat
    python run.py unclear <project> --fine W3,W5       Claude read them in their sentence: right as they are, off the list
    python run.py unclear <project> --guess "W1=kam hai / kam thi"     two words Claude thinks it may be: buttons on the page, never an answer
    python run.py unclear <project> --undo             what was put right by itself goes back
    python run.py unclear <project> --game "Lanka 2"   what the video is about ("--series"): names you corrected are kept for the next one
    python run.py unclear --names                      the names kept from your corrections (heardnames.py); --forget "Jatayu"

The speech model says how sure it is of each word, but that is a weak sign (docs/research.md, "Unclear words"): about half of its doubtful
words are right. So: only words that carry meaning count, only in a recording that is really hard to hear. A name the video already knows
is put right by itself, and told. What a game writes on the screen (its subtitles) is shown to Claude, not asked. What is left is a list,
the words most people will read first. A second model that hears the places again settled too few of them to be worth its time (measured,
same page): it is there with --listen, and offers its words as guesses.

Nothing waits for his answer: no answer = the words stay as they were heard. A "no" in it ("nahin", "don't") = never changed by itself.
The list is kept in output/<project>/unclear/unclear.json; a word asked once is never asked again.
"""
import argparse
import difflib
import functools
import re
from datetime import datetime
from pathlib import Path

from .common import DATA, die, fmt_ts, has_devanagari, is_filler, load_json, norm_token, own_clock, own_time, project_dir, save_json, settings, sound_key
from .heardnames import norm

LOW_P = 0.45              # the model was unsure of a word (its own number, 0 to 1)
CLEAR = 0.08              # a recording with a smaller share of unsure words is a clear one: nothing is heard again or asked
SENTENCE_GAP_S = 0.3      # the first word after a pause this long gets a low number even when it is right (measured): it doesn't count
MOST_WORDS = 6            # a doubtful place is at most this many words
GUESS_MOST = 4            # what the second model heard is offered as a guess up to this many words, and one word more than the place at most
CLOSE = 0.85              # two words that sound this much alike are the same word ("service", "services")
LEAD_S, TAIL_S = 5.0, 0.6  # the second listen starts this long before the line (with less, a line's start was missed)
WINDOW_S = 28.0           # ... and hears at most this much at once (the model's own window is 30 s)
SAME_MOMENT_S = 0.15      # two videos cut from one recording: the same moment, give or take a picture or two
SR = 16000
# every spelling of a "no": nothing with one in it is changed by itself (copied from ClipKaro's clipper/hearing.py, NEGATIONS; same
# owner, MIT)
NEGATIONS = {'nahin', 'nahi', 'nahee', 'naheen', 'nahim', 'nhin', 'nhi', 'nai', 'na', 'mat', 'not', 'no', 'never', 'dont', 'didnt', 'doesnt',
             'cant', 'cannot', 'wont', 'isnt', 'wasnt', 'arent', 'werent', 'havent', 'hasnt', 'hadnt', 'shouldnt', 'couldnt', 'wouldnt', 'aint',
             'nothing', 'nobody', 'nope', 'nah', 'नहीं', 'नही', 'नहि', 'नहिं', 'न', 'ना', 'मत', 'bina', 'without', 'बिना'}


# ---------------------------------------------------------------- the words themselves

@functools.lru_cache(maxsize=1)
def ordinary():
    """data/ordinary_words.txt -> {'small': words, 'small-hi': words, 'all': words, ... each kind of the file}, each word as norm_token writes it."""
    out = {'small': set(), 'small-hi': set(), 'all': set()}
    for ln in (DATA / 'ordinary_words.txt').read_text(encoding='utf-8').splitlines():
        kind, _, words = ln.split('#')[0].partition(':')
        got = {norm_token(w) for w in words.split()}
        out['all'] |= got
        if kind.strip().startswith('small'):
            out['small'] |= got
        if kind.strip() in ('small-hi', 'small-en', 'hi', 'en'):
            out.setdefault(kind.strip(), set()).update(got)
    for kind in ('small', 'small-hi', 'all'):                 # Hindi letters are compared by sound
        out[kind + ' sounds'] = {sound_key(w) for w in out[kind]}
    return out


def _in(word, kind):
    return sound_key(word) in ordinary()[kind + ' sounds'] if has_devanagari(word) else norm_token(word) in ordinary()[kind]


def small(word):
    """A word that only holds a sentence together, or a sound: getting it wrong changes little."""
    t = norm_token(word)
    return not t or t.isdigit() or is_filler(word) or len(t) < 2 or _in(word, 'small')


def is_ordinary(word):
    return small(word) or _in(word, 'all')


def negations(text):
    """How many "no"s the words hold, in any spelling."""
    def one(t):
        t = norm_token(t.replace('’', "'")).replace("'", '')
        return t in NEGATIONS or re.sub(r'(.)\1+$', r'\1', t) in NEGATIONS                     # "nahiii"
    return sum(one(t) for t in re.split(r'[\s\-]+', str(text or '')) if t)


def alike(a, b):
    """Do these two sound the same? Texts of one or more words; "Raavan" and "Ravan", "bahar ko" and "baharko" do."""
    x, y = (''.join(sound_key(w) for w in str(t).split()) for t in (a, b))
    if not x or not y:
        return x == y
    return x == y or (min(len(x), len(y)) >= 4 and difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() >= CLOSE)


# ---------------------------------------------------------------- the doubtful places

def settled(w):
    """A word nobody asks about: he corrected it, or it is no longer in the captions."""
    return bool(w.get('fixed')) or w.get('caption') is False


def doubtful(words, k):
    w = words[k]
    if settled(w) or small(w['w']):
        return False
    starts = k == 0 or w['s'] - words[k - 1]['e'] >= SENTENCE_GAP_S
    return bool(w.get('unsure')) or (w.get('p', 1.0) < LOW_P and not starts)


def share(words, shown):
    """How much of what the viewer hears the model was unsure of: this tells a clear recording from a hard one."""
    some = [words[k] for k in shown if not words[k].get('fixed')]
    return sum(w.get('p', 1.0) < LOW_P or bool(w.get('unsure')) for w in some) / max(1, len(some))


def places(words, lines, shown):
    """[{'line', 'ks' (its words in the video), 'i0', 'i1', 'hits'}]: every doubtful place, neighbours together."""
    out = []
    for ln in lines:
        ks = [k for k in range(ln['i0'], ln['i1'] + 1) if k in shown]
        cur = None
        for k in ks:
            if not doubtful(words, k):
                continue
            if cur and k - cur['i1'] <= 2 and k - cur['i0'] < MOST_WORDS and all(j in shown for j in range(cur['i1'], k)):
                cur['i1'] = k
                cur['hits'].append(k)
            else:
                cur = {'line': ln['n'], 'ks': ks, 'i0': k, 'i1': k, 'hits': [k]}
                out.append(cur)
    return out


def said(words, i0, i1):
    return ' '.join(words[k]['w'] for k in range(i0, i1 + 1))


def bare(text):
    """The words without the punctuation at their end: what a button shows."""
    return str(text).strip().strip('.,?!;:।"\'“”‘’').strip()


# ---------------------------------------------------------------- the second listen

def stretches(words, found):
    """[[a, b, {line numbers}]] seconds to hear: each line with a doubtful place, neighbours in one window."""
    out = []
    for line, ks in sorted({(p['line'], (p['ks'][0], p['ks'][-1])) for p in found}, key=lambda x: words[x[1][0]]['s']):
        a, b = max(0.0, words[ks[0]]['s'] - LEAD_S), words[ks[1]]['e'] + TAIL_S
        if b - a > WINDOW_S:
            a = max(a, b - WINDOW_S) if words[ks[1]]['e'] - words[ks[0]]['s'] <= WINDOW_S - 1 else a
        if out and a <= out[-1][1] and max(b, out[-1][1]) - out[-1][0] <= WINDOW_S:
            out[-1][1] = max(out[-1][1], b)
            out[-1][2].add(line)
        else:
            out.append([a, b, {line}])
    return out


def listen(audio, clips, device=None, progress=None, model=None):
    """What the second model hears in these stretches [(a, b)] of the recording: a list of words a stretch, in recording seconds.
    One fixed reading (temperature 0): with the model's random retries the same place gave another answer each time, and noise took
    six times as long."""
    from faster_whisper import WhisperModel
    from . import card as hw, gpu
    from .quickwords import model_at
    from .transcribe import HINGLISH_PROMPT, _word, clean_words, is_nan
    device = device or gpu.pick_device()
    if device == 'cuda':
        gpu.enable_nvidia_libs()
    model = WhisperModel(model or model_at(), device=device, compute_type='int8_float16' if device == 'cuda' else 'int8',
                         **({} if device == 'cuda' else {'cpu_threads': 4}))
    hw.used('speech', device == 'cuda')
    out = []
    for n, (a, b) in enumerate(clips, 1):
        segs, _ = model.transcribe(audio[int(a * SR):int(b * SR)], language='hi', beam_size=5, word_timestamps=True, temperature=0.0,
                                   condition_on_previous_text=False, hotwords=HINGLISH_PROMPT)
        out.append(clean_words([{**_word(w), 's': round(a + w.start, 3), 'e': round(a + w.end, 3)}
                                for seg in segs for w in (seg.words or []) if w.word.strip() and not is_nan(w.word)]))
        if progress:
            progress(n, len(clips), out[-1])
    return out


def compare(words, place, got):
    """The second listener's words `got` laid over the line. -> (True, '', i0, i1) when both hear the same there, else (False, what it
    heard ('' = nothing), i0, i1); the place grows by a word that also differs."""
    ks, got = place['ks'], [w for w in got if not has_devanagari(w['w'])]      # (it writes English letters; in noise it loops: "जाज जाज जाज")
    a, b = [sound_key(words[k]['w']) for k in ks], [sound_key(w['w']) for w in got]
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    where = {k: n for n, k in enumerate(ks)}
    odd = [o for o in ops if o[0] in ('replace', 'delete') and any(o[1] <= where[k] < o[2] for k in place['hits'])]
    if not odd:
        return True, '', place['i0'], place['i1']
    a0, a1, b0, b1 = odd[0][1], odd[-1][2], odd[0][3], odd[-1][4]
    i0, i1 = ks[a0], ks[a1 - 1]
    if a1 - a0 > MOST_WORDS or i1 - i0 != a1 - a0 - 1:        # too much differs, or a cut is in between: by the clock
        i0, i1 = place['i0'], place['i1']
        t0, t1 = words[i0]['s'] - 0.2, words[i1]['e'] + 0.2
        some = [w for w in got if t0 <= (w['s'] + w['e']) / 2 <= t1]
    else:
        some = got[b0:b1]
    first, second = said(words, i0, i1), ' '.join(w['w'] for w in some)
    if alike(first, second) and negations(first) == negations(second):
        return True, '', i0, i1
    return False, second, i0, i1


# ---------------------------------------------------------------- what else knows the words

def folder(pdir):
    return Path(pdir) / 'unclear'


def path_of(pdir):
    return folder(pdir) / 'unclear.json'


def limit(pdir=None):
    """How many he is asked at most: this video's ("no questions about words": project.json "ask_unclear_words": 0), else the settings'."""
    p = (load_json(Path(pdir) / 'project.json', {}) or {}) if pdir else {}
    n = p.get('ask_unclear_words', settings().get('ask_unclear_words', 8))
    return 0 if n in (None, False) else 8 if n is True else max(0, int(n))


def names_known(pdir, words):
    """{sound: the name as it is written} this video knows for sure: its subjects and references, what he corrected in it, what he
    corrected in an earlier video of the same game."""
    from . import heardnames
    from .captions import known_names
    out = {}
    about, _ = heardnames.about_of(pdir)
    some = [*known_names(pdir).values(), *(r['right'] for r in (heardnames.rows(about) if about and heardnames.wanted() else [])),
            *(bare(w['w']) for w in words if w.get('fixed') and w.get('p') == 1.0)]
    for name in some:
        s = ''.join(sound_key(t) for t in name.split())
        if len(s) >= heardnames.SHORTEST and not all(is_ordinary(t) for t in name.split()):
            out[s] = name
    return out


def as_name(text, names):
    """The known name these words sound like, or None."""
    return names.get(''.join(sound_key(t) for t in str(text).split()))


def may_name(words, i0, i1, second, names):
    """May these words become the known name `second` sounds like, without asking? Never an ordinary word ("call" for a Cal: that is a
    question), nothing with a "no" in it, nothing he answered already, three words at most."""
    first = said(words, i0, i1)
    return bool(as_name(second, names) and i1 - i0 < 3 and not negations(first) and not negations(second)
                and not all(is_ordinary(t) for t in first.split()) and not all(is_ordinary(t) for t in second.split())
                and not any(settled(words[k]) for k in range(i0, i1 + 1)))


def game_lines(pdir, timeline):
    """[(clean second, text)]: what the game writes on the screen (its subtitles), read by code; [] when it is no gaming video."""
    if not timeline or not timeline.get('gaming'):
        return []
    from . import gaming
    return gaming.happened(pdir, timeline)['story']


def written(line, t0, t1, story):
    """What the game writes while this line is said, when it is the same line: half of its words or more, two at least. '' = nothing."""
    a, best = [s for s in (sound_key(w) for w in line.split()) if s], (0, '')
    for t, text in story:
        if t0 - 2.5 <= t <= t1 + 2.0:
            b = [s for s in (sound_key(w) for w in text.split()) if s]
            n = sum(m.size for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
            if n >= max(2, 0.5 * len(a)) and n > best[0]:
                best = (n, text)
    return best[1]


# ---------------------------------------------------------------- the list

def _shown(words, timeline):
    if not timeline:
        return set(range(len(words)))
    from .broll import word_kept
    return {k for k, w in enumerate(words) if word_kept(timeline, w)}


def _opening(pdir, timeline):
    """[(first line, last line, its words)] of the lines the video opens with (they are what everybody hears)."""
    co = (timeline or {}).get('cold_open') or {}
    out = [(p['lines'][0], p['lines'][-1], p.get('say') or '') for p in co.get('parts') or ([co] if co.get('lines') else []) if p.get('lines')]
    op = (load_json(Path(pdir) / 'cut.json', {}) or {}).get('opening') or {}
    if not out and op.get('kind') == 'cold_open':
        out = [(p.get('from'), p.get('to') or p.get('from'), p.get('say') or '') for p in op.get('parts') or [op]]
    return [(int(re.sub(r'\D', '', str(a)) or 0), int(re.sub(r'\D', '', str(b)) or 0), say) for a, b, say in out]


def _has(text, some):
    """Are these words in the text, one after the other?"""
    a, b = [norm_token(t) for t in str(text).split()], [norm_token(t) for t in some.split()]
    return bool(b) and any(a[k:k + len(b)] == b for k in range(len(a) - len(b) + 1))


def _texts(x):
    if isinstance(x, dict):
        return [t for v in x.values() for t in _texts(v)]
    if isinstance(x, list):
        return [t for v in x for t in _texts(v)]
    return [x] if isinstance(x, str) else []


class Seen:
    """Where a viewer meets a word: 1 the title, the opening and the posting texts, 2 names and the texts on screen, 3 captions in the
    picture, 4 the captions one can switch on."""
    WHY = {1: 'in the title or the opening', 2: 'a name, or on the screen', 3: 'in the captions in the picture', 4: 'in the captions'}

    def __init__(self, pdir, timeline):
        from .captions import burn_wanted
        pdir = Path(pdir)
        p = load_json(pdir / 'project.json', {}) or {}
        polish = load_json(pdir / 'polish.json', {}) or {}
        self.titles = _texts([p.get('title'), p.get('video_name'), load_json(pdir / 'final' / 'post-texts.json', {}) or {}])
        self.opening = _opening(pdir, timeline)
        self.screen = _texts([[x.get('text'), x.get('words')] for k in ('text', 'graphics', 'fun') for x in polish.get(k) or [] if isinstance(x, dict)])
        self.burned = bool(timeline and burn_wanted(timeline))

    def of(self, words, line, i0, text):
        if any(_has(t, text) for t in self.titles) or any(a <= line <= b and (not say or _has(say, text)) for a, b, say in self.opening):
            return 1
        if any(_has(t, text) for t in self.screen) or named(words, i0, text):
            return 2
        return 3 if self.burned else 4


def named(words, i0, text):
    """Heard as a name: a capital letter inside a sentence, on a word not everybody uses."""
    from .common import is_sentence_end
    starts = i0 == 0 or is_sentence_end(words[i0 - 1]['w']) or words[i0]['s'] - words[i0 - 1]['e'] >= SENTENCE_GAP_S
    return not starts and any(t[:1].isupper() and not is_ordinary(t) for t in text.split())


def two_ways(words, shown):
    """[(first word, what is written most, [the word numbers written the other way])]: one name in two spellings."""
    by = {}
    for k in sorted(shown):
        t = bare(words[k]['w'])
        if len(sound_key(t)) >= 3 and not is_ordinary(t) and not settled(words[k]):
            by.setdefault(sound_key(t), []).append((k, t))
    out = []
    for some in by.values():
        count = {}
        for _, t in some:
            count[norm_token(t)] = count.get(norm_token(t), 0) + 1
        if len(count) > 1 and any(named(words, k, t) for k, t in some):
            most = max(count, key=count.get)
            out.append((next(t for _, t in some if norm_token(t) == most), [k for k, t in some if norm_token(t) != most]))
    return out


def _row(words, line, i0, i1, guesses, doubt, seen, his):
    text = bare(said(words, i0, i1))
    return {'line': line, 'heard': text, 'sound': ''.join(sound_key(t) for t in text.split()), 'guesses': guesses, 'doubt': round(doubt, 3),
            'level': seen.of(words, line, i0, text), 'his': his,
            'places': [{'a': words[i0]['s'], 'b': words[i1]['e'], 'text': said(words, i0, i1)}]}


def judge(words, lines, shown, pdir, timeline, hearings=None):
    """Everything known about the doubtful places, put together. hearings: {line number: the second listener's words}, or None (nobody
    listened again). -> {'rows' (ranked), 'same', 'fix': [(i, n, name, was)], 'game': [...], 'places'}"""
    from .broll import clean_at
    found, seen, story = places(words, lines, shown), Seen(pdir, timeline), game_lines(pdir, timeline)
    names, table = names_known(pdir, words), _spelling(pdir)
    gaming = bool((timeline or {}).get('gaming') or (load_json(Path(pdir) / 'project.json', {}) or {}).get('gaming'))
    same, fix, game, rows, told = [], [], [], [], set()
    for p in found:
        i0, i1, second, agree = p['i0'], p['i1'], None, False
        if hearings is not None:
            agree, second, i0, i1 = compare(words, p, hearings.get(p['line']) or [])
        sound = second if second else said(words, i0, i1)
        if may_name(words, i0, i1, sound, names):             # it sounds like a name the video knows, or the second one heard that name
            name = as_name(sound, names)
            if norm_token(name) != norm_token(bare(said(words, i0, i1))):
                fix.append((i0, i1 - i0 + 1, name, said(words, i0, i1)))
                continue
        if agree:
            same.append(p)
            continue
        first = said(words, i0, i1)
        line = ' '.join(words[k]['w'] for k in p['ks'])
        if story:
            t0, t1 = clean_at(timeline, words[p['ks'][0]]['s'] + 0.01), clean_at(timeline, words[p['ks'][-1]]['e'] - 0.01)
            text = written(line, t0 or 0.0, t1 if t1 is not None else (t0 or 0.0) + 5, story)
            if text:
                if p['line'] not in told and norm_token(text) != norm_token(line):
                    game.append({'line': p['line'], 'at': words[i0]['s'], 'heard': line, 'writes': text})
                told.add(p['line'])
                continue
        low = [1.0 - words[k].get('p', 1.0) for k in p['hits']]
        doubt = sum(low) / len(low) + (0.0 if second is None else 0.25 if second else 0.1)
        near = second if second and len(second.split()) <= min(GUESS_MOST, i1 - i0 + 2) else ''     # (half a sentence is no guess for a word)
        guesses = [g for g in dict.fromkeys(_respell(bare(x), table) for x in (as_name(first, names), near) if x) if norm_token(g) != norm_token(first)]
        rows.append(_row(words, p['line'], i0, i1, guesses[:2], doubt, seen,
                         not gaming or any(_in(words[k]['w'], 'small-hi') for k in p['ks'])))
    line_at = {k: ln['n'] for ln in lines for k in range(ln['i0'], ln['i1'] + 1)}
    for most, other in two_ways(words, shown):
        rows += [_row(words, line_at[k], k, k, [most], 0.5, seen, True) for k in other]
    return {'rows': ranked(together(rows, words, shown, line_at)), 'same': len(same), 'fix': fix, 'game': game, 'places': len(found)}


def _spelling(pdir):
    from .captions import spelling
    return spelling(pdir)


def _respell(text, table):
    from .captions import respelled
    return ' '.join(respelled(t, table) for t in text.split())


def together(rows, words, shown, line_at):
    """The same sound is one question for all its doubtful places; of a name also the places where it was heard clearly ("pack" said
    clearly somewhere else is another word: it stays)."""
    out = {}
    for r in rows:
        old = out.setdefault(r['sound'] or r['heard'], r)
        if old is not r:
            old['places'] += [x for x in r['places'] if x['a'] not in {y['a'] for y in old['places']}]
            old['guesses'] = list(dict.fromkeys(old['guesses'] + r['guesses']))[:2]
            old['level'], old['doubt'] = min(old['level'], r['level']), max(old['doubt'], r['doubt'])
    for r in out.values():
        toks, have = [norm_token(t) for t in r['heard'].split()], {x['a'] for x in r['places']}
        if all(is_ordinary(t) for t in toks) or not any(named(words, locate(words, x)[0], r['heard']) for x in r['places']):
            continue
        for k in sorted(shown):
            some = words[k:k + len(toks)]
            if ([norm_token(w['w']) for w in some] == toks and words[k]['s'] not in have and not any(settled(w) for w in some)
                    and some[0]['w'][:1].isupper()):
                r['places'].append({'a': words[k]['s'], 'b': some[-1]['e'], 'text': ' '.join(w['w'] for w in some)})
    return list(out.values())


def ranked(rows):
    """The words most people meet first; in a gaming video his own lines before the game's; then how often, then how unsure."""
    return sorted(rows, key=lambda r: (r['level'], not r['his'], -len(r['places']), -r['doubt'], r['places'][0]['a']))


# ---------------------------------------------------------------- finding them

def second_listen(pdir, words, found, device=None, hear=None):
    """{line number: what the second model heard in that line}, each line heard once (unclear/heard.json); None when it can't help (an
    English video: the second model is for Hindi and Hinglish) or did not work."""
    from . import gpu
    from .quickwords import QUICK_MODEL
    from .transcribe import is_hindi
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    if not is_hindi(p.get('language') or '') or p.get('asr_model') == QUICK_MODEL:
        return None
    device = device or gpu.pick_device(settings().get('device') or 'auto')
    f = folder(pdir) / 'heard.json'
    kept = (load_json(f, {}) or {}).get('lines') or {}
    key = {x['line']: f"{words[x['ks'][0]]['s']:.2f}-{words[x['ks'][-1]]['e']:.2f}" for x in found}
    todo = [x for x in found if key[x['line']] not in kept]
    if todo:
        import soundfile as sf
        some = stretches(words, todo)
        print(f"-> listening again to {len(todo)} doubtful place(s), {own_clock(sum(b - a for a, b, _ in some))} of sound, with a second model "
              f"({'the graphics card' if device == 'cuda' else 'the processor: one to five minutes a place'}) ...", flush=True)
        try:
            audio = sf.read(str(Path(pdir) / 'audio16k.wav'), dtype='float32')[0]
            got = (hear or listen)(audio, [(a, b) for a, b, _ in some], device)
        except Exception as e:                           # (a full card, no internet for the model): the list is made without it
            print(f'   ! the second listen did not work ({type(e).__name__}: {str(e)[:120]}): the list is made without it')
            return None
        ks = {x['line']: x['ks'] for x in todo}
        for (_, _, lines), ws in zip(some, got):
            for n in lines:
                a, b = words[ks[n][0]]['s'] - 0.35, words[ks[n][-1]]['e'] + 0.35
                kept[key[n]] = [w for w in ws if a <= (w['s'] + w['e']) / 2 <= b]
        save_json(f, {'model': QUICK_MODEL, 'lines': kept})
    return {n: kept[k] for n, k in key.items()}


def load(pdir):
    return load_json(path_of(pdir), {}) or {}


def find(pdir, device=None, again=False, hear=None):
    """The whole search -> (unclear.json's content, lines to print). Asked once: a list he has seen is never made again.
    again: a second model listens too (hear: a made-up one, for the tests)."""
    from . import heardnames
    from .quickwords import refuse
    pdir = Path(pdir)
    refuse(pdir)
    words, lines = load_json(pdir / 'transcript' / 'words.json') or [], load_json(pdir / 'transcript' / 'sentences.json') or []
    if not words:
        die(f'no transcript in {pdir.name}: run ingest first')
    if not limit(pdir):
        return {}, ['no questions about words ("ask_unclear_words": 0): the words stay as they were heard']
    doc = load(pdir)
    if doc.get('asked'):
        open_ = [r for r in doc['rows'] if not r.get('answer')]
        return doc, [f"the list was shown to him on {doc['asked'][:10]}; he is never asked twice. "
                     + (f'{len(open_)} without an answer: they stay as heard (--open shows the page again, only when he asks for it)'
                        if open_ else 'All of it is answered')]
    say = heardnames.apply(pdir)
    if say:
        words, lines = load_json(pdir / 'transcript' / 'words.json'), load_json(pdir / 'transcript' / 'sentences.json')
    timeline = load_json(pdir / 'timeline.json')
    shown = _shown(words, timeline)
    part = share(words, shown)
    doc = {'share': round(part, 4), 'rows': [], 'all': [], 'made': datetime.now().isoformat(timespec='seconds')}
    if part < CLEAR:
        save_json(path_of(pdir), doc)
        return doc, say + [f'a clear recording ({part:.0%} of the words were hard to hear, a list is made from {CLEAR:.0%} on): nothing to ask']
    hearings = second_listen(pdir, words, places(words, lines, shown), device, hear) if again or hear else None
    got = judge(words, lines, shown, pdir, timeline, hearings)
    if got['fix']:
        heardnames.by_itself(pdir, words, got['fix'], 'a name the video knows')
        say.append(f"Put right by itself (names this video knows): {heardnames.told(got['fix'])}. Wrong? "
                   f'Say it (python run.py unclear {pdir.name} --undo).')
    got['rows'], more = carry(pdir, got['rows'])
    say += more
    doc.update(all=got['rows'], places=got['places'], same=got['same'], fixed=len(got['fix']), game=got['game'], second=hearings is not None)
    choose(pdir, doc)
    return doc, say


def _sources(pdir):
    return (load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or []


def _moment(sources, t):
    """(the file, its own second) of a place: the same moment in every video cut from that file."""
    src, at = own_time(sources, t)
    return re.sub(r'[\\/]+', '/', str(src.get('path') or src.get('name'))).lower(), at


def answered_before(pdir):
    """[(file, second, what was heard, his answer or '', the video)] of the lists he saw for other videos cut from the same recordings (two videos
    of one stream share scenes): a moment is asked once, not once a video."""
    pdir, out = Path(pdir), []
    mine = {_moment([s], float(s.get('offset') or 0))[0] for s in _sources(pdir)}
    for f in sorted(pdir.parent.glob('*/unclear/unclear.json')):
        other, doc = f.parent.parent, load_json(f, {}) or {}
        if other == pdir or not doc.get('asked') or not _sources(other):
            continue
        for r in doc.get('rows') or []:
            for p in r['places']:
                name, at = _moment(_sources(other), p['a'])
                if name in mine:
                    out.append((name, at, norm(p['text']), r.get('answer') or '', other.name))
    return out


def carry(pdir, rows):
    """His answers about the same moments in another video, used here; what he left there stays. -> (the rows still to ask, lines to print)"""
    known = answered_before(pdir) if rows and _sources(pdir) else []
    if not known:
        return rows, []
    words, left, spots, quiet, names = load_json(Path(pdir) / 'transcript' / 'words.json'), [], [], set(), set()
    for r in rows:
        open_ = []
        for p in r['places']:
            name, at = _moment(_sources(pdir), p['a'])
            hit = next((k for k in known if k[0] == name and abs(k[1] - at) <= SAME_MOMENT_S and k[2] == norm(p['text'])), None)
            if not hit:
                open_.append(p)
                continue
            names.add(hit[4])
            if hit[3].startswith('"') and locate(words, p):
                spots.append((*locate(words, p), hit[3].strip('"')))
            elif hit[3] == 'not me':
                got = heard_there(pdir, {'places': [p]}, words)
                quiet |= set(got[1]) if got else set()
        if open_:
            left.append({**r, 'places': open_})
    _write(pdir, words, spots, quiet)
    if not names:
        return left, []
    return left, [f"asked before, in {', '.join(sorted(names))} (the same moments of your recording): {len(rows) - len(left)} not asked again"
                  + (f', {len(spots)} place(s) put right as you said there' if spots else '') + (f', {len(quiet)} words without captions ("not me")' if quiet else '')]


def _write(pdir, words, spots, quiet):
    """His answers written: words put right at `spots`, the `quiet` ones left out of the captions. -> as fixword.put, or {}"""
    from . import fixword
    for k in quiet:
        words[k] = {**words[k], 'caption': False}
    if spots:
        return fixword.put(pdir, spots, words)
    if quiet:
        fixword.write(pdir, words)
    return {}


def choose(pdir, doc):
    """The first rows of the list that Claude did not find right as they are, numbered W1, W2 ..."""
    doc['rows'] = [{**r, 'n': n} for n, r in enumerate([r for r in doc['all'] if not r.get('fine')][:limit(pdir)], 1)]
    save_json(path_of(pdir), doc)
    return doc


def fine(pdir, ids):
    """Claude read these in their sentence and they are right: off the list, the next ones move up."""
    doc = load(pdir)
    if doc.get('asked'):
        die('he has the list already: nothing is taken off it now')
    gone = {r['places'][0]['a'] for r in doc.get('rows') or [] if r['n'] in ids}
    for r in doc.get('all') or []:
        if r['places'][0]['a'] in gone:
            r['fine'] = True
    return choose(pdir, doc)


def guess(pdir, some):
    """{row number: ['kam hai', 'kam thi']}: what Claude thinks it may be, from the sentence: two buttons on the page. He decides by ear."""
    doc = load(pdir)
    if doc.get('asked'):
        die('he has the list already')
    at = {r['n']: r['places'][0]['a'] for r in doc.get('rows') or []}
    wrong = [n for n in some if n not in at]
    if wrong:
        die(f'no row W{wrong[0]} on the list')
    for n, words in some.items():
        for r in doc['all']:
            if r['places'][0]['a'] == at[n]:
                r['guesses'] = [g for g in dict.fromkeys(' '.join(w.split())[:40] for w in words) if g and norm_token(g) != norm_token(r['heard'])][:2]
    return choose(pdir, doc)


def locate(words, place):
    """(first word, how many) of a place now, or None when its words are others by now."""
    want = [norm_token(t) for t in place['text'].split()]
    n = len(want)
    return next(((k, n) for k, w in enumerate(words) if abs(w['s'] - place['a']) <= 0.02 and k + n <= len(words)
                 and abs(words[k + n - 1]['e'] - place['b']) <= 0.02 and [norm_token(x['w']) for x in words[k:k + n]] == want), None)


def heard_there(pdir, r, words=None, lines=None, timeline=None):
    """What he hears and reads on a row: (the seconds of the recording to play, the word numbers shown, the first and last doubtful one).
    The line with a second before and after, 3 to 6 seconds; of a long line the part around the place."""
    pdir = Path(pdir)
    words = words or load_json(pdir / 'transcript' / 'words.json')
    lines = lines or load_json(pdir / 'transcript' / 'sentences.json')
    hit = locate(words, r['places'][0])
    if not hit:
        return None
    i0, i1 = hit[0], hit[0] + hit[1] - 1
    line = next((ln for ln in lines if ln['i0'] <= i0 <= ln['i1']), None)
    ks = list(range(line['i0'], line['i1'] + 1)) if line else list(range(i0, i1 + 1))
    a, b = words[ks[0]]['s'] - 1.0, words[ks[-1]]['e'] + 1.0
    if b - a > 6.0:
        room = max(0.6, (6.0 - (words[i1]['e'] - words[i0]['s'])) / 2)
        a, b = max(a, words[i0]['s'] - room), min(b, words[i1]['e'] + room)
    if b - a < 3.0:
        a, b = a - (3.0 - (b - a)) / 2, b + (3.0 - (b - a)) / 2
    src = next((s for s in (load_json(pdir / 'project.json', {}) or {}).get('sources') or [] if s.get('offset', 0) <= words[i0]['s'] < s.get('offset', 0) + s['duration']), None)
    a = max(a, src['offset'] if src else 0.0)                 # (two scenes of a stream lie next to each other in the recording)
    b = min(b, src['offset'] + src['duration']) if src else b
    shown = [k for k in ks if words[k]['e'] > a + 0.05 and words[k]['s'] < b - 0.05]
    return (round(a, 2), round(b, 2)), shown, (i0, i1)


def sentence(words, span, ks, spot, mark=('[', ']'), grey=('(', ')'), write=str):
    """The line with the doubtful words marked, and around it, in brackets, the words of the lines next to it that are heard too."""
    def some(k0, k1):
        text = ' '.join(write(words[k]['w']) for k in range(k0, k1))
        return [grey[0] + text + grey[1]] if text else []
    a, b = ks[0], ks[-1]
    while a and words[a - 1]['s'] >= span[0]:
        a -= 1
    while b + 1 < len(words) and words[b + 1]['e'] <= span[1]:
        b += 1
    line = [(mark[0] if k == spot[0] else '') + write(words[k]['w']) + (mark[1] if k == spot[1] else '') for k in ks]
    return ' '.join(some(a, ks[0]) + line + some(ks[-1] + 1, b + 1))


def where_of(pdir, t):
    from .common import own_where
    return own_where((load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or [], t)


def listing(pdir, doc):
    """The list as Claude reads it, and as he can answer it in the chat."""
    pdir = Path(pdir)
    words, lines = load_json(pdir / 'transcript' / 'words.json') or [], load_json(pdir / 'transcript' / 'sentences.json') or []
    out = [f"{doc['share']:.0%} of the words were hard to hear. {doc.get('places', 0)} doubtful place(s)"
           + (f": {doc['same']} heard the same by the second model" if doc.get('second') else '')
           + (f", {doc['fixed']} put right by itself" if doc.get('fixed') else '')
           + (f", {len(doc['game'])} are lines the game writes on the screen" if doc.get('game') else '') + '.']
    if doc.get('game'):
        out.append('THE GAME WRITES IT (its own subtitles; when the words are plainly that line, fix them with fixword --at, else leave them):')
        out += [f"  [{g['at']:.2f}] L{g['line']} heard \"{g['heard']}\" | on the screen \"{g['writes']}\"" for g in doc['game'][:25]]
    if not doc['rows']:
        out.append('Nothing to ask him.')
        return out
    from . import autopilot
    who = 'AUTOPILOT, ask nobody: they stay as heard, a caption that could be wrong is left out ("not me"), the last message names how many' if autopilot.on(pdir) else 'ASK HIM'
    out.append(f"{who} ({len(doc['rows'])} of {len(doc['all'])}; what is plainly right in its sentence first goes off: --fine W3,W5):")
    for r in doc['rows']:
        got = heard_there(pdir, r, words, lines)
        text = sentence(words, *got) if got else r['heard']
        out.append(f"  W{r['n']} \"{text}\" at {where_of(pdir, r['places'][0]['a'])} (L{r['line']}, {Seen.WHY[r['level']]}"
                   + (f", {len(r['places'])} places" if len(r['places']) > 1 else '') + ')'
                   + (f"  maybe: {' / '.join(r['guesses'])}" if r['guesses'] else '') + (f"  = {r['answer']}" if r.get('answer') else ''))
    return out


# ---------------------------------------------------------------- his answers

def answers_of(text):
    """'W1=Jatayu' -> (1, 'word:Jatayu'); 'W3=not me', 'W4=leave'."""
    m = re.fullmatch(r'\s*W?0*(\d+)\s*[=:]\s*(.+?)\s*', str(text), re.I | re.S)
    if not m:
        die(f'"{text}": write W1=the right words, W1=not me or W1=leave')
    v = m[2].strip().strip('"')
    low = v.lower()
    return int(m[1]), 'not me' if low in ('not me', 'notme', 'game') else 'leave' if low in ('leave', 'leave it') else f'word:{v}'


def take(pdir, replies, everything=False):
    """His answers {row number: 'word:<the right words>' | 'leave' | 'not me'} written everywhere. everything: the page was sent, so a
    row without an answer is done too (it stays as heard). -> lines to print."""
    from . import fixword, heardnames
    pdir, doc = Path(pdir), load(pdir)
    words, lines = load_json(pdir / 'transcript' / 'words.json') or [], load_json(pdir / 'transcript' / 'sentences.json') or []
    spots, quiet, his, out, gone, now = [], set(), [], [], 0, datetime.now().isoformat(timespec='seconds')
    known = {r['n'] for r in doc.get('rows') or []}
    wrong = [n for n in replies if n not in known]
    if wrong:
        die(f"no row W{wrong[0]} on the list ({', '.join(f'W{n}' for n in sorted(known)) or 'it is empty'})")
    for r in doc.get('rows') or []:
        ans = str(replies.get(r['n']) or '').strip()
        if r.get('answer') or not (ans or everything):
            continue
        right = ' '.join(ans[5:].split())[:80] if ans.startswith('word:') else ''
        if ans == 'not me':
            got = heard_there(pdir, r, words, lines)          # (the stretch he heard, no other place: elsewhere it may be him)
            quiet |= set(got[1]) if got else set()
            r['answer'] = 'not me'
        elif right and norm_token(right.replace(' ', '')) and right != r['heard']:
            for p in r['places']:
                hit = locate(words, p)
                if hit and not any(a < hit[0] + hit[1] and hit[0] < a + n for a, n, _ in spots):
                    spots.append((*hit, right))
                else:
                    gone += not hit
            his.append((r['heard'], right))
            r['answer'] = f'"{right}"'
        else:
            r['answer'] = 'stays as it was heard'
        r['answered'] = now
    got = _write(pdir, words, spots, quiet)
    doc['asked'] = doc.get('asked') or now
    doc['his'] = (doc.get('his') or []) + [list(x) for x in his]
    save_json(path_of(pdir), doc)
    _question(pdir, doc, done=True)
    out += [f'"{a}" -> "{b}"' for a, b in his]
    if his:
        out[-1] += f"   ({len(spots)} place(s); the transcript, the captions" + (f", {', '.join(got['reached'])}" if got.get('reached') else '') + ')'
    if quiet:
        out.append(f'"not me": {len(quiet)} words stay out of the captions (they stay in the transcript)')
    if gone:
        out.append(f'{gone} place(s) have other words by now: left alone')
    out += heardnames.learn(pdir, his)
    left = sum(r['answer'] == 'stays as it was heard' for r in doc['rows'] if r.get('answered') == now)
    if left:
        out.append(f'{left} stay as they were heard')
    steps = fixword.next_steps(pdir, got)
    if steps:
        out.append(f'next: {steps}')
    return out or ['nothing changed: the words stay as they were heard']


def _question(pdir, doc, done=False):
    """The list counts as one question asked about this video (questions.py: he is asked once)."""
    from . import questions
    q = questions.note(pdir, f"{len(doc['rows'])} words that were hard to hear (the page with the play buttons)", stage='words')
    if done and not q.get('replied'):
        said_ = '; '.join(f"W{r['n']} {r['answer']}" for r in doc['rows'] if r.get('answer'))
        questions.reply(pdir, said_, q['id'])


# ---------------------------------------------------------------- the page

PAGE_MORE = """
main.rows { display: flex; flex-direction: column; gap: 10px; max-width: 820px; }
main.rows article { padding: 12px; gap: 10px; outline: none; } main.rows article.now { border-color: var(--accent); }
.top { display: flex; gap: 12px; align-items: center; } .top .play { flex: none; min-width: 84px; font-weight: 600; }
.say { font-size: 18px; overflow-wrap: anywhere; } .say mark { background: #fde68a; color: #1d1d1f; border-radius: 4px; padding: 0 3px; }
.say i { color: var(--muted); font-style: normal; font-size: 15px; } .why { color: var(--muted); font-size: 13px; } .pick { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.pick input { flex: 1 1 180px; min-width: 0; font: inherit; color: var(--fg); background: var(--bg); border: 1px solid var(--muted);
  border-radius: 8px; padding: 7px 9px; } .pick button.on { background: var(--accent); border-color: var(--accent); color: #fff; }
"""
PAGE_SCRIPT = r"""
const KEY = document.querySelector('meta[name="ek"]').content;
const rows = [...document.querySelectorAll('article[data-n]')], sent = document.getElementById('sent'), count = document.getElementById('count');
const answers = {};
let now = null, playing = null;
function show(row) {
  const a = answers[row.dataset.n] || '', box = row.querySelector('input');
  let hit = false;
  row.querySelectorAll('.pick button').forEach(b => { const on = b.dataset.a === a; hit = hit || on; b.classList.toggle('on', on); });
  if (document.activeElement !== box) box.value = hit || !a ? '' : a.slice(5);        // (never while he types: "ka kam" lost its space)
  const n = Object.values(answers).filter(Boolean).length;
  count.textContent = n + ' of ' + rows.length + ' answered. What you leave out stays as it is.';
}
function here(row, focus) { if (now) now.classList.remove('now'); now = row; row.classList.add('now'); if (focus) row.focus(); }
function play(row) {
  here(row);
  if (playing) playing.pause();
  playing = new Audio(row.dataset.sound);
  playing.play().catch(() => { sent.textContent = 'The sound did not play: open the page with the link EditKaro printed.'; });
}
function collect() { return {general: '', replies: Object.entries(answers).filter(x => x[1]).map(x => ({n: +x[0], reply: x[1]}))}; }
let timer = null;
function keep() {
  if (!KEY) return;
  clearTimeout(timer);
  timer = setTimeout(() => fetch('/draft', {method: 'POST', headers: {'content-type': 'application/json', 'x-editkaro': KEY},
                                           body: JSON.stringify(collect())}).catch(() => {}), 800);
}
const d = JSON.parse(document.getElementById('draft').textContent || 'null');
if (d) for (const r of d.replies || []) answers[r.n] = r.reply;
rows.forEach((row, k) => {
  const box = row.querySelector('input'), n = row.dataset.n;
  row.querySelector('.play').addEventListener('click', () => play(row));
  row.querySelectorAll('.pick button').forEach(b => b.addEventListener('click', () => {
    answers[n] = answers[n] === b.dataset.a ? '' : b.dataset.a; box.value = ''; here(row); show(row); keep(); }));
  box.addEventListener('focus', () => here(row));
  box.addEventListener('input', () => { answers[n] = box.value.trim() ? 'word:' + box.value.trim() : ''; show(row); keep(); });
  row.addEventListener('focus', () => here(row));
  show(row);
});
document.addEventListener('keydown', e => {
  const typing = e.target.tagName === 'INPUT', button = e.target.tagName === 'BUTTON';
  if (e.code === 'Space' && !typing && !button && now) { e.preventDefault(); play(now); }
  if (e.key === 'Enter' && !button) { e.preventDefault(); const next = rows[(rows.indexOf(now) + 1) % rows.length]; here(next, true); play(next); }
});
if (rows.length) here(rows[0], true);
document.getElementById('ok').addEventListener('click', async () => {
  const body = JSON.stringify({...collect(), approve: true}), ok = document.getElementById('ok');
  ok.disabled = true;
  if (KEY) {
    try {
      const r = await fetch('/submit', {method: 'POST', headers: {'content-type': 'application/json', 'x-editkaro': KEY}, body});
      if (!r.ok) throw new Error(await r.text());
      sent.textContent = 'Sent. Your words are used everywhere now; you can close this page.';
      return;
    } catch (e) { sent.textContent = 'Could not send (' + e.message + '): write it in the chat, please.'; }
  } else { sent.textContent = 'Open the page with the link EditKaro printed, or write your answer in the chat.'; }
  ok.disabled = false;
});
"""


def sound_clip(pdir, a, b, out):
    """A few seconds of the recording's voice as a small file the browser plays."""
    import subprocess
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', str(Path(pdir) / 'audio16k.wav'), '-ac', '1',
                        '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode or not out.exists():
        die(f'the sound of {out.stem} could not be made: {(r.stderr or "").strip()[-200:]}')
    return out


def write_page(pdir, doc):
    """unclear/page.html and W01.m4a ...: a play button, two guesses, a box, "Leave it" and "Not me" a row."""
    import html
    from .storyboard import PAGE_CSS, video_name
    pdir, e = Path(pdir), html.escape
    words, lines = load_json(pdir / 'transcript' / 'words.json') or [], load_json(pdir / 'transcript' / 'sentences.json') or []

    def card(r):
        got = heard_there(pdir, r, words, lines)
        if not got or r.get('answer'):
            return ''
        sound_clip(pdir, *got[0], folder(pdir) / f"W{r['n']:02d}.m4a")
        text = sentence(words, *got, mark=('<mark>', '</mark>'), grey=('<i>', '</i>'), write=e)
        many = f" · {len(r['places'])} places" if len(r['places']) > 1 else ''
        guesses = ''.join(f'<button data-a="{e("word:" + g, quote=True)}">{e(g)}</button>' for g in r['guesses'])
        write = 'Or write' if guesses else 'Write'
        return (f'<article tabindex="0" data-n="{r["n"]}" data-sound="W{r["n"]:02d}.m4a"><div class="top"><button class="play" type="button">Play</button>'
                f'<div><div class="say">{text}</div><div class="why">{e(where_of(pdir, r["places"][0]["a"]))} · {Seen.WHY[r["level"]]}{many}</div></div></div>'
                f'<div class="pick">{guesses}<input type="text" maxlength="80" placeholder="{write} what you said" aria-label="What you said">'
                '<button data-a="leave">Leave it</button><button data-a="not me">Not me</button></div></article>')
    title = e(f'{video_name(pdir)}: a few words I could not hear well')
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<meta name="ek" content=""><title>{title}</title><style>{PAGE_CSS}{PAGE_MORE}</style></head><body><header><h1>{title}</h1>\n'
            '<div class="how"><p><b>Press Play and correct the marked word once:</b> it is then right in the captions, the texts on screen and the '
            'YouTube texts. "Not me": somebody else is talking there (the game), so it gets no caption. A row you skip stays as it is.</p>'
            '<p>Space plays the row, Enter goes to the next one.</p></div></header><main class="rows">'
            + ''.join(card(r) for r in doc['rows'])
            + '</main>\n<div class="bar"><span id="count"></span><b id="sent"></b><button id="ok" class="main">Send</button></div>\n'
            '<script id="draft" type="application/json">null</script>\n'
            f'<script>{PAGE_SCRIPT}</script></body></html>')
    f = folder(pdir) / 'page.html'
    f.write_text(page, encoding='utf-8')
    return f


def board_of(pdir, port=0, key=None):
    """The page as the storyboard's server knows one (boardserver.Board): it may play this page's sounds."""
    import secrets
    import threading
    from .boardserver import Board, pick_port

    class List(Board):
        sounds = True

        def __init__(self):
            self.pdir, self.first, self.stills = Path(pdir), False, 'none'
            self.page, self.out, self.draft = folder(pdir) / 'page.html', folder(pdir) / 'answers.json', folder(pdir) / 'draft.json'
            self.made = {'beats': [{'n': r['n']} for r in load(pdir).get('rows') or []], 'name': Path(pdir).name}
            self.port, self.key, self.sent = port or pick_port(self.pdir, 'unclear'), key or secrets.token_urlsafe(24), threading.Event()

        def save(self, answers):
            rec = {'submitted': datetime.now().isoformat(timespec='seconds'), 'replies': {str(r['n']): r['reply'] for r in answers['replies']}}
            save_json(self.out, rec)
            self.draft.unlink(missing_ok=True)
            return rec
    return List()


def sent_answers(pdir):
    """What he sent from the page, written everywhere (also when the page's own process was stopped before it could). -> lines, or None."""
    f = folder(pdir) / 'answers.json'
    got = load_json(f, None) if f.exists() else None
    if not got or got.get('used'):
        return None
    out = take(pdir, {int(n): v for n, v in (got.get('replies') or {}).items()}, everything=True)
    save_json(f, {**got, 'used': True})
    return out


def open_page(pdir, browser=True):
    from .boardserver import serve
    doc = load(pdir)
    if not [r for r in doc.get('rows') or [] if not r.get('answer')]:
        print('nothing to ask: no page')
        return
    write_page(pdir, doc)
    doc['asked'] = doc.get('asked') or datetime.now().isoformat(timespec='seconds')
    save_json(path_of(pdir), doc)
    _question(pdir, doc)
    serve(pdir, open_browser=browser, board=board_of(pdir), what=f"{len(doc['rows'])} words that were hard to hear",
          answer=lambda: '\n'.join(sent_answers(pdir) or []))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--open', action='store_true', help='the page with the play buttons, until he presses Send')
    ap.add_argument('--no-browser', action='store_true', help='with --open: print the link only')
    ap.add_argument('--fix', nargs='+', metavar='W1=WORDS', help='his answers from the chat: "W1=Jatayu" "W3=not me" "W4=leave"')
    ap.add_argument('--fine', metavar='W3,W5', help='right as they are, read in their sentence: off the list')
    ap.add_argument('--guess', nargs='+', metavar='W1=WORDS', help='what Claude thinks it may be, two at most: "W1=kam hai / kam thi" (buttons on the page)')
    ap.add_argument('--undo', action='store_true', help='what was put right by itself goes back')
    ap.add_argument('--game', help='the game this video is about: its names are kept for the next one')
    ap.add_argument('--series', help='... or the series')
    ap.add_argument('--names', action='store_true', help='the names kept from his corrections')
    ap.add_argument('--forget', metavar='NAME', help='forget a name')
    ap.add_argument('--listen', action='store_true', help='a second model hears the places too (best on an NVIDIA card: a processor takes one to '
                    'five minutes a place; the model, 0.8 GB, is fetched when it is missing)')
    ap.add_argument('--device', default=None, help='with --listen: auto, cuda or cpu')
    a = ap.parse_args()
    from . import heardnames
    if a.names:
        some = heardnames.rows()
        print('\n'.join(f"{r['name']}: \"{r['wrong']}\" -> {r['right']} ({r['times']} video(s), last {r['last']})" for r in some) or 'no names kept yet')
        return
    if a.forget:
        n = heardnames.forget(a.forget)
        print(f'-> forgotten: {a.forget} ({n})' if n else f'no name "{a.forget}" is kept (python run.py unclear --names)')
        return
    if not a.project:
        die('which project? python run.py unclear <project>')
    pdir = project_dir(a.project)
    if a.game or a.series:
        kept = heardnames.is_about(pdir, a.game or a.series, 'game' if a.game else 'series')
        print('\n'.join([f'-> {pdir.name} is about {a.game or a.series}'] + ['   ' + x for x in kept]))
        return
    if a.undo:
        print('-> ' + '\n   '.join(heardnames.undo(pdir)))
        return
    late = sent_answers(pdir)
    if late:
        print('-> what he sent from the page:\n   ' + '\n   '.join(late))
    if a.fix:
        print('-> ' + '\n   '.join(take(pdir, dict(answers_of(x) for x in a.fix))))
        return
    if a.fine:
        doc = fine(pdir, {int(x) for x in re.findall(r'\d+', a.fine)})
    if a.guess:
        doc = guess(pdir, {n: v[5:].split('/') for n, v in map(answers_of, a.guess) if v.startswith('word:')})
    if a.fine or a.guess:
        print('\n'.join(listing(pdir, doc)))
        return
    if a.open:
        if not load(pdir).get('rows'):
            doc, say = find(pdir, a.device, a.listen)
            print('\n'.join('-> ' + x for x in say))
        open_page(pdir, not a.no_browser)
        return
    doc, say = find(pdir, a.device, a.listen)
    for x in say:
        print('-> ' + x)
    if not doc.get('asked') and (doc.get('rows') or doc.get('game')):
        print('\n'.join(listing(pdir, doc)))
    if doc.get('rows') and not doc.get('asked'):
        print(f'next: read them; --fine what is right, --guess what it may be, then  python run.py unclear {pdir.name} --open   (in the background; the edit goes on, no answer = everything stays as heard)')


if __name__ == '__main__':
    main()
