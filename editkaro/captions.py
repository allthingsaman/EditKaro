"""Captions (0.8.0): the words of the edit as subtitles, always as .srt, and burned into the picture when asked.

    python run.py captions <project>          1.0.0: the caption check: every caption line as viewers will read it,
                                              for Claude to read like a viewer and fix with fixword --at
    python run.py captions <project> --names  2.1.0: the names and numbers with their times, right after `takes`,
                                              to fix with fixword before the plans (no timeline needed)
    python run.py captions <project> --write  write the .srt files again (after fixes; export and render do it too)

    clean.srt                 next to clean.mp4 (the plain cut's times)
    preview.srt               next to preview.mp4 (with the cold open first, when there is one)
    resolve/captions.srt      for DaVinci Resolve (File > Import > Subtitle), the Resolve timeline's times

Upload the .srt with the video on YouTube (Subtitles > Upload file): viewers can switch it on or off, and YouTube
reads it for search. Burned-in captions (`render --captions`, or settings "burn_captions") are part of the picture:
for vertical videos (they play muted), not usually for long landscape videos.

The words are written as they were heard (Hinglish in Roman letters by the Hinglish speech model; Devanagari stays
Devanagari) unless settings "captions_script" is "roman" (Devanagari words written in Roman letters, roughly).
1.0.0: the Hinglish model writes Hindi in a textbook spelling ("nahin", "achchha", "kyonki", "vahaan"); in the captions
its most common words are spelled the way creators type them ("nahi", "accha", "kyunki", "wahan"), with ClipKaro's
table (clipper/romanize.py, ROMAN_RESPELL, counted on 11,800 words of its output; same owner, MIT). Only for a video
that model wrote down (in a large-v3-turbo transcript, words in English letters are English words). The transcript
itself is never changed. Way back: settings "captions_respell": false.
"""
import re
import unicodedata
from pathlib import Path

from .common import fmt_ts, has_devanagari, load_json, roman, settings

MAX_LINE = 42             # characters a line (the common subtitle limit)
MAX_LINES = 2
MAX_S = 6.0               # a cue is at most 6 s on screen ...
MIN_S = 1.0               # ... and at least 1 s (it stays longer, up to the next one)
GAP_S = 0.6               # a pause this long starts a new cue
END_PUNCT = '.?!।'
NO_LENGTH = 4             # so many words without a length in a row are real words; more are the speech model's doubles
COMMA_SHARE = 0.45        # a cue this full may end at a comma (a natural place to break)


# The Hinglish model's spellings -> how creators type them (ClipKaro's ROMAN_RESPELL). Words that are also English
# ("the" for थे, "lie" for लिए, "main", "is", "do", "us") are not in it.
RESPELL = {
    'nahin': 'nahi', 'nahi': 'nahi', 'vah': 'wo', 'vo': 'wo', 'yah': 'ye', 'ham': 'hum', 'kuchh': 'kuch',
    'achchha': 'accha', 'achchhi': 'acchi', 'achchhe': 'acche', 'mainne': 'maine', 'kyonki': 'kyunki',
    'kyon': 'kyun', 'pahle': 'pehle', 'pahla': 'pehla', 'pahli': 'pehli', 'zyaada': 'zyada',
    'vahaan': 'wahan', 'yahaan': 'yahan', 'jahaan': 'jahan', 'kahaan': 'kahan', 'hamen': 'humein',
    'hamaare': 'hamare', 'hamaara': 'hamara', 'hamaari': 'hamari', 'hamne': 'humne', 'hamko': 'humko',
    'tumhaara': 'tumhara', 'tumhaare': 'tumhare', 'tumhaari': 'tumhari', 'shaayad': 'shayad', 'thik': 'theek',
    'chiz': 'cheez', 'chizen': 'cheezein', 'chizon': 'cheezon', 'kaaphi': 'kaafi', 'chaahie': 'chahiye',
    'jaega': 'jayega', 'jaegi': 'jayegi', 'jaenge': 'jayenge', 'vagairah': 'wagairah', 'ismen': 'ismein',
    'usmen': 'usmein', 'jismen': 'jismein', 'inmen': 'inmein', 'unmen': 'unmein', 'vaala': 'wala',
    'vaali': 'wali', 'vaale': 'wale', 'vaise': 'waise', 'vaisa': 'waisa', 'vahi': 'wahi', 'vajah': 'wajah',
    'vaapas': 'wapas', 'baahar': 'bahar', 'daadi': 'dadi', 'unhonne': 'unhone', 'inhonne': 'inhone',
    'oopar': 'upar', 'dikhaaya': 'dikhaya', 'bataaya': 'bataya', 'gaanv': 'gaon', 'islie': 'isliye',
    'isilie': 'isliye', 'khaana': 'khana', 'khaane': 'khane', 'bachche': 'bacche', 'bachchon': 'bacchon',
    'dekhana': 'dekhna', 'aavaaz': 'awaaz', 'sirph': 'sirf', 'taraph': 'taraf', 'jivan': 'jeevan',
    'shuroo': 'shuru', 'chaahoonga': 'chahunga', 'chaahta': 'chahta', 'chaahti': 'chahti',
    'chaahte': 'chahte', 'pichhe': 'peeche', 'mahsoos': 'mehsoos', 'bachapan': 'bachpan',
    'dauraan': 'dauran', 'dhyaan': 'dhyan', 'baaten': 'baatein', 'pitaaji': 'pitaji', 'ajib': 'ajeeb',
    'kahaani': 'kahani', 'mitha': 'meetha', 'nae': 'naye', 'niklata': 'nikalta', 'khatm': 'khatam',
    'unhen': 'unhe', 'inhen': 'inhe', 'sochate': 'sochte', 'rakhata': 'rakhta', 'karib': 'kareeb',
    'donon': 'dono', 'dhire': 'dheere', 'karoonga': 'karunga', 'dekhie': 'dekhiye', 'karie': 'kariye',
    'lijie': 'lijiye', 'dijie': 'dijiye', 'boliye': 'boliye', 'gae': 'gaye', 'gai': 'gayi', 'aae': 'aaye',
    'aai': 'aayi', 'rupe': 'rupaye', 'jaata': 'jata', 'jaati': 'jati', 'jaate': 'jate', 'jaana': 'jana',
    'aata': 'aata', 'raavan': 'Ravan', 'raam': 'Ram', 'bhaarat': 'Bharat', 'hanumaan': 'Hanuman',
    'zindagi': 'zindagi', 'ekdam': 'ekdum', 'vagaira': 'wagaira', 'hamesha': 'hamesha', 'baare': 'baare',
    'saare': 'saare', 'saari': 'saari', 'poora': 'poora', 'poori': 'poori', 'kahte': 'kehte', 'kah': 'keh',
    'kahna': 'kehna', 'kaha': 'kaha', 'samajh': 'samajh', 'aaainge': 'aayenge', 'aaenge': 'aayenge',
    'sakoonga': 'sakunga', 'hoonga': 'hunga', 'loonga': 'lunga', 'doonga': 'dunga', 'boloon': 'bolun',
}


# Seen in the captions of ten videos (31 Dec 2026), for videos begun from 1 January 2027 on (settings "captions_neighbours"): the opening of a finished one shows
# its words on screen, and stays as it was.
RESPELL_MORE = {
    'toone': 'tune', 'tin': 'teen', 'vaah': 'waah', 'savaal': 'sawaal', 'savaalon': 'sawaalon', 'pahie': 'pahiye', 'samajhie': 'samajhiye', 'bolie': 'boliye',
    'bataie': 'bataiye', 'bataiega': 'bataiyega', 'dikhaie': 'dikhaiye', 'dikhiega': 'dikhiyega', 'rahie': 'rahiye', 'laie': 'laiye', 'aaie': 'aaiye', 'bhejie': 'bhejiye',
    'nikaalie': 'nikaliye', 'sunie': 'suniye', 'khelie': 'kheliye', 'gaari': 'gaadi', 'gaariyaan': 'gaadiyan', 'dekhane': 'dekhne', 'rakhana': 'rakhna', 'pahunchana': 'pahunchna',
    'paagal': 'pagal', 'bhaagy': 'bhagya', 'niklane': 'nikalne', 'chalaane': 'chalane', 'chalaana': 'chalana', 'alaava': 'alawa', 'vahin': 'wahin', 'varna': 'warna', 'vakt': 'waqt', 'bivi': 'biwi',
}
# "lie" is लिए after these, and never the English word
FOR_HIM = set('ke mere tere apne hamare hamaare humare tumhare tumhaare aapke iske uske kiske jiske inke unke jinke kinke isi usi kis kar le dekh khaane'.split())
# "too" is तू between Hindi words, and English beside English ones ("me too", "too much")
TOO_AFTER = {'me', 'us', 'is', 'to', 'do', 'be', 'so', 'he', 'the', 'one', 'main'}      # (Hindi words that are English, too: "me too")
TIN_CAN = {'can', 'cans', 'foil', 'man', 'roof', 'box'}


class Table(dict):
    """The house spellings, and the words whose spelling hangs on the words beside them: near[(second, word)]."""
    near = {}


def _hindi(word):
    from .unclear import ordinary
    t = _core(word).lower()
    return t in ordinary()['hi'] | ordinary()['small-hi'] or t in RESPELL or t in RESPELL_MORE


def by_neighbours(words):
    """{(second, word): how it is written} for "lie" (ke liye), "too" (tu) and "Tin" (Teen): words that are English, too."""
    out, core = {}, [_core(w['w']).lower() for w in words]
    for k, t in enumerate(core):
        if t not in ('lie', 'too', 'tin'):
            continue
        before, after = core[k - 1] if k else '', core[k + 1] if k + 1 < len(core) else ''
        if t == 'lie':
            new = 'liye' if before in FOR_HIM else ''
        elif t == 'tin':
            new = '' if after in TIN_CAN or before in ('a', 'the') else 'teen'
        else:
            new = 'tu' if _hindi(after) and before not in TOO_AFTER and (_hindi(before) or not before or str(words[k - 1]['w']).rstrip('"\'').endswith(tuple(END_PUNCT))) else ''
        if new:
            out[round(float(words[k]['s']), 3), str(words[k]['w'])] = new
    return out


def spelling(pdir):
    """{textbook spelling: house spelling} for this video's captions, or {} (not the Hinglish model's transcript, or
    settings "captions_respell": false)."""
    from .common import for_new
    from .transcribe import writes_roman
    if not settings().get('captions_respell', True):
        return {}
    model = (load_json(Path(pdir) / 'project.json', {}) or {}).get('asr_model')
    if not writes_roman(model):
        return {}
    if not for_new(pdir, 'captions_neighbours', settings()):
        return {k: v for k, v in RESPELL.items() if v != k}
    table = Table((k, v) for k, v in {**RESPELL, **RESPELL_MORE}.items() if v != k and k != 'tin')
    table.near = by_neighbours(load_json(Path(pdir) / 'transcript' / 'words.json') or [])
    return table


def respelled(t, table, at=None):
    """One caption word in the house spelling: punctuation around it kept, a capital first letter kept. at: the second it is said (for the words that hang on their neighbours)."""
    if not table:
        return t
    s = unicodedata.normalize('NFC', t)
    i, j = 0, len(s)
    while i < j and unicodedata.category(s[i])[0] not in 'LMN':
        i += 1
    while j > i and unicodedata.category(s[j - 1])[0] not in 'LMN':
        j -= 1
    core = s[i:j]
    v = table.get(core.lower()) or (getattr(table, 'near', {}).get((round(float(at), 3), t)) if at is not None else None)
    if not v or v == core or has_devanagari(core):
        return t
    v = v[:1].upper() + v[1:] if core[:1].isupper() and v[:1].islower() else v
    return s[:i] + v + s[j:]


def _word(w, script, table=None):
    t = str(w['w']).strip()
    if w.get('fixed') and not has_devanagari(t):        # EK-033: a corrected word is shown the way it was written
        if not w.get('by') or table is None:
            return t
        new = respelled(t, table)                       # EK-055: Claude's own corrections are spelled as all the others; a name stays as it was written
        return t if new != t and table.get(_core(t).lower(), '')[:1].isupper() else new
    return roman(t) if script == 'roman' and has_devanagari(t) else respelled(t, table, w.get('s'))


def kept_words(timeline, words, no_length=False):
    """[(clean start, clean end, word dict)] of every word the cut keeps, in order. no_length (2.5.0, the captions): also the words the
    speech model gave no length ("Looks [like] a hard drive"; 139 were missing in the captions of eight videos); a row of more than
    NO_LENGTH of them at one instant is the model saying a sentence twice, and stays out."""
    from .broll import word_kept, word_span
    out, row = [], []

    def close():
        if len(row) <= NO_LENGTH:
            out.extend(row)
        row.clear()
    for w in words:
        a, b = word_span(timeline, w)
        if a is None or b < a or b == a and not (no_length and word_kept(timeline, w)):
            continue
        if b > a or row and a - row[-1][0] > 0.05:
            close()
        (out if b > a else row).append((a, b, w))
    close()
    return out


def cues(timeline, words, max_chars=MAX_LINE * MAX_LINES, script=None, table=None, src=False):
    """[(start, end, text)] in clean seconds: words grouped by pauses, sentence ends, length and time. table: the
    house spellings (spelling(pdir)). src: each cue also gets the recording second of its first word (for fixword)."""
    script = script if script is not None else settings().get('captions_script', 'as_heard')
    out, cur = [], []

    def _text(w, sc):
        return _word(w, sc, table)

    def flush():
        if cur:
            out.append([cur[0][0], cur[-1][1], ' '.join(_text(w, script) for _, _, w in cur), cur[0][2].get('s')])
    for a, b, w in kept_words(timeline, words, no_length=True):
        if w.get('caption') is False:                   # EK-033: "not me": the game is talking there, no caption
            continue
        if cur:
            text = ' '.join(_text(x, script) for _, _, x in cur) + ' ' + _text(w, script)
            last = str(cur[-1][2]['w']).rstrip('"\'”’)')
            ended = last.endswith(tuple(END_PUNCT))
            comma = last.endswith((',', ';', ':')) and len(text) - len(_text(w, script)) >= COMMA_SHARE * max_chars
            if (a - cur[-1][1] > GAP_S or len(text) > max_chars or b - cur[0][0] > MAX_S
                    or (ended and cur[-1][1] - cur[0][0] >= MIN_S) or comma):
                flush()
                cur = []
        cur.append((a, b, w))
    flush()
    for k, c in enumerate(out):                         # short cues stay up a little longer
        nxt = out[k + 1][0] if k + 1 < len(out) else c[1] + MIN_S
        if c[1] - c[0] < MIN_S:
            c[1] = min(c[0] + MIN_S, nxt - 0.04)
    return [(round(a, 3), round(b, 3), t, r) if src else (round(a, 3), round(b, 3), t) for a, b, t, r in out]


def two_lines(text, width=MAX_LINE):
    """Split a cue into two balanced lines when it is longer than one."""
    if len(text) <= width:
        return text
    words = text.split()
    best, best_d = text, None
    for k in range(1, len(words)):
        a, b = ' '.join(words[:k]), ' '.join(words[k:])
        d = max(len(a), len(b))
        if best_d is None or d < best_d:
            best, best_d = a + '\n' + b, d
    return best


def tail_cues(timeline, tail, words, table=None):
    """[(start, end, text)] of a hook line's own tail (words the video itself no longer has), from the tail's start."""
    from .common import rate
    items, f = [], 0
    for p in tail:
        items.append({**p, 'rec_f': f, 'rec_in': f / float(rate(timeline['fps'])), 'rec_range': p.get('range')})
        f += int(p['len_f'])
    if not all(it['rec_range'] for it in items):
        return []
    return cues({**timeline, 'tracks': {**timeline['tracks'], 'V1': items}, 'frames': f,
                 'duration': f / float(rate(timeline['fps']))}, words, table=table)


EDGE_S = 0.12             # a word is heard in the opening when no more than this of it lies outside


def heard_there(timeline, words, a, b, t0, t1, table=None):
    """Of a caption (a to b, clean seconds) that reaches out of an opening's part (t0 to t1), what is heard in it: [(from, to, text)]. The whole line stood there before (31 Dec
    2026: the words before it were read, and nobody said them)."""
    mine = [w for x, y, w in kept_words(timeline, words, no_length=True) if x >= max(a - 0.01, t0 - EDGE_S) and y <= min(b + 0.01, t1 + EDGE_S)]
    return cues(timeline, mine, table=table) if mine else []


def with_cold_open(cs, timeline, words=None, table=None):
    """The cues as the preview and the Resolve timeline play them: the cold open's cues first, then all of them later
    by its length. words: the recording's words, for a hook line's own tail."""
    co = timeline.get('cold_open')
    from .timeline import cold_open_parts, front_frames, later, stops_of
    if not co and not stops_of(timeline, finished=True):
        return cs
    from .common import rate
    parts, front, at = cold_open_parts(co), [], 0.0
    for p in parts:                                     # one after another; in a row of hook lines, no flash of a
        t0, t1 = float(p['t0']), float(p['t1'])         # neighbour's words (under a quarter second)
        least = 0.25 if len(parts) > 1 else 0.0
        for a, b, t in cs:
            if min(b, t1) - max(a, t0) <= least:
                continue
            heard = heard_there(timeline, words, a, b, t0, t1, table) if words and (a < t0 - EDGE_S or b > t1 + EDGE_S) else [(a, b, t)]
            front += [(at + max(x, t0) - t0, at + min(y, t1) - t0, z) for x, y, z in heard]
        at += t1 - t0
        for a, b, t in tail_cues(timeline, p['tail'], words, table) if p.get('tail') and words else ():
            front.append((at + a, at + b, t))
        if timeline.get('fps'):
            at += sum(int(x['len_f']) for x in p.get('tail') or []) / float(rate(timeline['fps']))
    n = float(front_frames(timeline)) / float(rate(timeline['fps'])) if timeline.get('fps') else at
    if stops_of(timeline, finished=True):                              # EK-040: later by the stops before it, never over one
        return [(round(a, 3), round(b, 3), t) for a, b, t in front] + [(round(later(timeline, a), 3), round(later(timeline, a) + b - a, 3), t) for a, b, t in cs]
    return [(round(a, 3), round(b, 3), t) for a, b, t in front] + [(round(a + n, 3), round(b + n, 3), t) for a, b, t in cs]


def _ts(t):
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def srt(cs):
    return '\n'.join(f'{k}\n{_ts(a)} --> {_ts(b)}\n{two_lines(t)}\n' for k, (a, b, t) in enumerate(cs, 1))


def write_all(pdir, timeline, quiet=True):
    """clean.srt, preview.srt (when there is a preview) and resolve/captions.srt. -> the number of cues."""
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    cs = cues(timeline, words, table=spelling(pdir))
    (Path(pdir) / 'clean.srt').write_text(srt(cs), encoding='utf-8')
    shown = with_cold_open(cs, timeline, words, spelling(pdir))
    if (Path(pdir) / 'preview.mp4').exists():
        (Path(pdir) / 'preview.srt').write_text(srt(shown), encoding='utf-8')
    rdir = Path(pdir) / 'resolve'
    if rdir.exists():
        (rdir / 'captions.srt').write_text(srt(shown), encoding='utf-8')
    if not quiet:
        print(f'   captions: {len(cs)} cues (clean.srt' + (', preview.srt' if (Path(pdir) / 'preview.mp4').exists() else '')
              + (', resolve/captions.srt' if rdir.exists() else '') + ')')
    return len(cs)


# ---------------------------------------------------------------- burned in (ASS, drawn by ffmpeg's libass)

def burn_wanted(timeline, asked=None):
    """render --captions / --no-captions, else settings "burn_captions": true | false | "vertical" (the default:
    only for vertical videos, which play muted in feeds)."""
    if asked is not None:
        return asked
    v = settings().get('burn_captions', 'vertical')
    if v == 'vertical':
        return int(timeline['height']) > int(timeline['width'])
    return bool(v)


def letters(W, H):
    """How large the burned-in captions' letters are, in pixels of the picture, as fonts count it (the capital letters are 0.7 of it).
    libass's size is the whole line of the font: 1.22 of its letters' for Montserrat."""
    return H * (0.034 if H > W else 0.045) / 1.22


def ass(cs, W, H, vertical=False):
    """An ASS subtitle file: bold white letters with a black outline, low in the frame (higher on vertical videos,
    above the apps' buttons). Fonts: EditKaro's Montserrat (Poppins for Hindi letters)."""
    size = int(H * (0.045 if not vertical else 0.034))
    margin = int(H * (0.08 if not vertical else 0.30))
    devanagari = any(has_devanagari(t) for _, _, t in cs)
    font = 'Poppins ExtraBold' if devanagari else 'Montserrat ExtraBold'
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,{max(2, size // 14)},0,2,{int(W * 0.08)},{int(W * 0.08)},{margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def t(x):
        cs_ = int(round(max(0.0, x) * 100))
        h, cs_ = divmod(cs_, 360000)
        m, cs_ = divmod(cs_, 6000)
        s, cs_ = divmod(cs_, 100)
        return f'{h}:{m:02d}:{s:02d}.{cs_:02d}'
    rows = [f"Dialogue: 0,{t(a)},{t(b)},Default,,0,0,0,,{two_lines(x).replace(chr(10), chr(92) + 'N')}" for a, b, x in cs]
    return head + '\n'.join(rows) + '\n'


def describe(cs):
    if not cs:
        return 'no words'
    return f'{len(cs)} cues, {fmt_ts(cs[0][0])}-{fmt_ts(cs[-1][1])}'


# ---------------------------------------------------------------- the caption check (1.0.0, from ClipKaro's)

RULES = ('Read every line as a viewer would, and fix only what is wrong: names of films, series, actors, directors, '
         'characters, places and brands spelled right (the title and the B-roll plan help; a film\'s official '
         'spelling); an English word heard as a Hindi look-alike ("sorry" written सारी); numbers that are amounts, '
         'years, ratings, prices or counts as digits ("do hazaar teen" -> 2003, "saat out of ten" -> 7/10), but not '
         '"ek din" or "ek baar"; a word bent by the accent when the meaning is certain. Leave a word alone when you '
         'are not sure (never guess a name). Each fix: python run.py fixword <project> "wrong" "right" --at <second> '
         '(the second in brackets; it fixes the transcript, so captions, the review and the posting texts all get it).')


def check_lines(pdir, timeline=None):
    """[(recording second, clean second, text as shown)] of every caption line."""
    timeline = timeline or load_json(Path(pdir) / 'timeline.json')
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    return [(r, a, t) for a, b, t, r in cues(timeline, words, table=spelling(pdir), src=True)]


# ---------------------------------------------------------------- the names check (2.1.0, before anything is built)

BIG_NUMBERS = {'hazaar', 'hajaar', 'lakh', 'crore', 'thousand', 'million', 'billion', 'hundred', 'percent'}
JOINERS = {'of', 'the', 'to', 'in', 'and', 'a', 'an', 'vs', 'versus', 'for', 'on', 'at', 'with', 'from', 'ke', 'ki', 'ka'}
NOT_NAMES = {'iske', 'isko', 'uske', 'usko', 'yah', 'yeh', 'ye', 'wo', 'vo', 'ek', 'agar', 'lekin', 'aur', 'phir', 'ab', 'kya', 'toh', 'to', 'mein', 'main', 'hai', 'tha', 'se', 'i', "i'm", "i'll", "i've", "i'd", 'ok', 'okay'}
SHOWN_TIMES = 6           # a name lists this many times, then "+N more"


def _core(t):
    """A word without the punctuation around it."""
    s = str(t).strip()
    i, j = 0, len(s)
    while i < j and unicodedata.category(s[i])[0] not in 'LMN':
        i += 1
    while j > i and unicodedata.category(s[j - 1])[0] not in 'LMN':
        j -= 1
    return s[i:j]


def known_names(pdir):
    """The names the video is about, as single words: the reader's subjects, project.json "references" "for", the
    title is left out (it is a sentence)."""
    pdir = Path(pdir)
    names = []
    for s in (load_json(pdir / 'read' / 'reader.json', {}) or {}).get('subjects') or []:
        names += [s.get('name'), s.get('actor')]
    for r in (load_json(pdir / 'project.json', {}) or {}).get('references') or []:
        if isinstance(r, dict) and str(r.get('for') or '').strip().lower() not in ('', 'general'):
            names += [x.strip() for x in re.split(r'[()]', str(r['for']))]
    out = {}
    for n in names:
        for tok in str(n or '').split():
            c = _core(tok)
            if len(c) > 1 and c.lower() not in NOT_NAMES and c.lower() not in JOINERS and c[:1].isupper():
                out[c.lower()] = c
    return out


def names_list(pdir, words=None):
    """The names and numbers a viewer will read, from the transcript alone (no timeline): ([(name, [recording
    seconds])], [(number, [seconds])]). A name is a known name (reader subject, reference) or a capitalised word that
    does not start a sentence; same names are grouped. A number is a word with a digit, or a big number word with the
    word before it ("do hazaar")."""
    words = words if words is not None else (load_json(Path(pdir) / 'transcript' / 'words.json') or [])
    known = known_names(pdir)
    plain = {_core(w.get('w', '')) for w in words if _core(w.get('w', '')).islower()}   # words also said lowercase
    names, nums, mid, starting = {}, {}, set(), []
    for i, w in enumerate(words):
        t = str(w.get('w', '')).strip()
        c = _core(t)
        if not c:
            continue
        at = round(float(w.get('s', 0.0)), 1)
        if any(ch.isdigit() for ch in c):
            nums.setdefault(c, []).append(at)
        elif c.lower() in BIG_NUMBERS and i:
            prev = _core(words[i - 1].get('w', ''))
            if prev:
                nums.setdefault(f'{prev} {c}', []).append(round(float(words[i - 1].get('s', at)), 1))
        if has_devanagari(c) or c.lower() in NOT_NAMES or len(c) < 2:
            continue
        starts = i == 0 or str(words[i - 1].get('w', '')).strip()[-1:] in END_PUNCT
        if c.lower() in known or (c[:1].isupper() and not starts and c.lower() not in plain):
            names.setdefault(c, []).append(at)   # as heard: a name without its capital shows
            if c[:1].isupper():
                mid.add(c.lower())
        elif c[:1].isupper() and c.lower() not in plain:
            starting.append((c, at))             # a capital at a sentence start: a name only if said capital elsewhere
    for c, at in starting:
        if c.lower() in mid:
            names[c].append(at)
    for ts in names.values():
        ts.sort()
    order = lambda d: sorted(d.items(), key=lambda kv: (-len(kv[1]), kv[1][0]))
    return order(names), order(nums)


def _times(ts):
    shown = ', '.join(fmt_ts(t) for t in ts[:SHOWN_TIMES])
    return shown + (f' (+{len(ts) - SHOWN_TIMES} more)' if len(ts) > SHOWN_TIMES else '')


def names_report(pdir):
    """The names-and-numbers list, as lines to print (compact: one line a name)."""
    pdir = Path(pdir)
    names, nums = names_list(pdir)
    table = spelling(pdir)
    words = load_json(pdir / 'transcript' / 'words.json') or []
    respelt = sum(1 for w in words if table and table.get(_core(w.get('w', '')).lower()))
    out = [f'NAMES AND NUMBERS as viewers will read them (recording times): {len(names)} names, {len(nums)} numbers']
    out += [f'  {n} x{len(ts)}: {_times(ts)}' for n, ts in names if len(ts) > 1]
    once = [f'{n} {fmt_ts(ts[0])}' for n, ts in names if len(ts) == 1]
    if once:
        out.append('  said once: ' + ', '.join(once))
    if nums:
        out.append('Numbers (amounts, years, ratings as digits?):')
        out += [f'  {n} x{len(ts)}: {_times(ts)}' if len(ts) > 1 else f'  {n}: {_times(ts)}' for n, ts in nums]
    if respelt:
        out.append(f'{respelt} Hindi words are spelled the house way in the captions by themselves (nothing to fix).')
    out.append(f'Written wrong? python run.py fixword {pdir.name} "wrong" "right" --at <second>  (before the plans; '
               'a name you are not sure of stays, say so).')
    return out


def main():
    import argparse
    from .common import project_dir
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--write', action='store_true', help='write the .srt files again')
    ap.add_argument('--names', action='store_true', help='2.1.0: only the names and numbers, with their times (no timeline needed)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if a.names:
        from . import heardnames                         # EK-033: a name you corrected in an earlier video of this game
        print('\n'.join([*heardnames.apply(pdir), *names_report(pdir)]))
        return
    timeline = load_json(pdir / 'timeline.json')
    if not timeline:
        raise SystemExit(f'no timeline yet: python run.py cut {pdir.name} first')
    if a.write:
        write_all(pdir, timeline, quiet=False)
        return
    project = load_json(pdir / 'project.json', {}) or {}
    print(f"CAPTION CHECK: {project.get('title') or pdir.name}" + (f" ({project['genre']})" if project.get('genre') else ''))
    print(RULES.replace('<project>', pdir.name))
    print('[recording second] clean time | caption')
    for r, c, t in check_lines(pdir, timeline):
        print(f"[{r:.2f}] {fmt_ts(c)} | {t}" if r is not None else f"[?] {fmt_ts(c)} | {t}")


if __name__ == '__main__':
    main()
