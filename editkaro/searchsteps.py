"""2.1.0 (vision 011, phase 4): the search steps. A place knows what it needs before any search, and the search goes
step by step, judged by the titles that come back, instead of the same words tried again.

    python run.py broll <project> --steps          the need of every place and the steps it would take (no search)

The need (written by the planner, sharpened by the researcher, else made by code from what the plan already says):

    {"kind": "exact" | "intro" | "mood",      an event or scene | the person, any fitting footage | a feeling
     "must": ["Ram", "Ravan"],                who must be seen
     "doing": "the war, facing each other",   what happens (empty for an intro)
     "in": "Ramayan (1987)",                  where it most likely is: a film, a show, an ad, an interview
     "mood": "epic", "nice": ["close-up"],    the feeling; what helps but is never needed
     "free": "any moment of their battle"}    how far it may stray

The steps (the first that gives enough stops the search; at most `search_steps_max`, 6, a place):
  1 worked before (the next phase fills it)   2 specific: the people, the film, the year, one word for the scene
  3 too broad: one detail more / too narrow: one detail less   4 the planner's own words   5 other names
  6 fan words   7 another kind of source (GIFs today; other sites plug in there: `broll.other_kind_of_source`)
"Too broad" and "too narrow" are measured from the titles: how many name every person who must be seen. Enough is
2 results naming all of them. A search whose words are the same as one already tried is never run.

Nothing here downloads. `search_steps: false` in settings.json gives the searches as before 2.1.0.
"""
import re
from collections import OrderedDict
from pathlib import Path

from .common import DATA, settings

KINDS = ('exact', 'intro', 'mood')
BROAD = 6               # this many results with at most one naming everyone: too broad
ENOUGH = 2              # results naming every person who must be seen: enough
KEEP = 4                # the best results (by their score) that are downloaded
WORDS_FILE = DATA / 'search_words.txt'
NICE_WORDS = ('close-up', 'closeup', '4k', 'hd', 'slow motion')
STOP = {'and', 'the', 'for', 'his', 'her', 'him', 'she', 'are', 'was', 'has', 'any', 'one', 'two', 'its', 'but', 'not',
        'with', 'their', 'there', 'from', 'that', 'this', 'both', 'each', 'other', 'into', 'over', 'then', 'them',
        'shot', 'shots', 'scene', 'facing', 'while', 'where', 'when', 'what', 'about', 'every', 'some', 'same',
        'between', 'after', 'before', 'around', 'without', 'logo', 'studio', 'film', 'movie', 'video', 'clip',
        'moment', 'moments', 'old', 'link', 'edit', 'face', 'faces', 'looking', 'like', 'being', 'having', 'doing', 'making', 'going'}

_DEFAULT_WORDS = {
    'scene.words': ['scene', 'clip', 'full scene'],
    'fan.words': ['fan edit', 'scene pack 4k', 'edit 4k', 'status', 'best scenes'],
    'broaden.words': ['full scene', 'official clip', 'best scene', 'hd'],
    'filler.words': ['video', 'videos', 'clip', 'clips', 'scene', 'scenes', 'hd', 'full', 'movie', 'film', 'the', 'of',
                     'and', 'in', '4k'],
    'fit.exact.words': ['scene', 'clip', 'fight', 'war', 'battle', 'scene pack'],
    'fit.intro.words': ['interview', 'behind the scenes', 'bts', 'making', 'best scenes', 'moments', 'compilation'],
    'fit.mood.words': ['funny', 'cute', 'comedy', 'romantic', 'emotional', 'aesthetic', 'edit', 'status'],
}
_cache = {}
DEVANAGARI = re.compile('[ऀ-ॿ]')


def load_words(path=None):
    """{'section.key': [words]} from data/search_words.txt over the built-in words (a missing line or file is fine)."""
    path = Path(path or WORDS_FILE)
    try:
        stamp = (str(path), path.stat().st_mtime)
    except OSError:
        stamp = (str(path), None)
    if stamp in _cache:
        return _cache[stamp]
    out = {k: list(v) for k, v in _DEFAULT_WORDS.items()}
    try:
        section = ''
        for raw in path.read_text(encoding='utf-8').splitlines():
            ln = raw.strip()
            if not ln or ln.startswith('#'):
                continue
            if ln.startswith('[') and ln.endswith(']'):
                section = ln[1:-1].strip().lower()
                continue
            if '=' in ln and section:
                key, vals = ln.split('=', 1)
                vals = [v.strip() for v in vals.split('|') if v.strip()]
                if vals:
                    out[f'{section}.{key.strip().lower()}'] = vals
    except OSError:
        pass
    _cache.clear()
    _cache[stamp] = out
    return out


# ---------------------------------------------------------------- the look he names (EK-019)

# "the clean-shaven look" got bearded pictures in his review: a look the line names is part of the place's need
# ("look"), searched for, and the judge must see it. Hinglish as he says it; "without a beard" is clean-shaven.
_HAIR = r'(?:beard|daa?dh[iy])'
LOOKS = (
    ('clean-shaven', r'clean[- ]?shav(?:e|ed|en)\b|\bbeardless\b|\b(?:without|no|bina)(?: (?:a|the|his))? ' + _HAIR + r'\b|\b'
                     + _HAIR + r' ke bina\b|क्लीन ?शेव|बिना दाढ़ी'),
    ('without the mask', r'\bunmasked\b|\b(?:without|bina)(?: (?:a|the|his|her))? mask\b|\bmask ke bina\b'),
    ('bearded', r'\bbearded\b|\b' + _HAIR + r'\b|दाढ़ी'),
    ('with a moustache', r'\bmou?stache[sd]?\b|\bmoo(?:n)?chh?e?n?\b|मूं?छ'),
    ('bald', r'\bbald\b|\btakla\b|गंजा'),
    ('long hair', r'\blong[- ]hair(?:ed)?\b|\blamb[ei] baal\b|लंबे बाल'),
    ('short hair', r'\bshort[- ]hair(?:ed)?\b|\bchh?ote baal\b|छोटे बाल'),
)
LOOKS = tuple((name, re.compile(rx, re.I)) for name, rx in LOOKS)
_DRESS = r'(?:look|avatar|avtaa?r|getup|costume|outfit|uniform|armou?r)'
_IN_A_LOOK = re.compile(r"\b((?:[\w'-]+ ){1,2})(?:[vw]aa?l[aei] )(" + _DRESS + r")\b|"          # "sadhu vaala look"
                        r"\b((?:[\w'-]+ ){1,2})(" + _DRESS + r") (?:mein|main|me|में)\b|"
                        r"\bin (?:his|her|the|a|an|their) ((?:[\w'-]+ ){1,3})(" + _DRESS + r")\b", re.I)
_NO_LOOK = set("""is us ye yeh wo woh vo voh uss iss jo ek apna apne apni uska uske uski iska iske iski unka unke unki
inka inke inki mera mere meri the a an his her their this that new old
naya naye nayi purana purane purani same full pura poora poore wala wale waale wali vaala vaale vaali kya kis kaise bhi hi toh to
in aur ya phir different har first next last second final own film films movie movies trailer part
aapne humne hamne maine unhone usne hamen mujhe chaahe chahe bhale ho hai mein main se ka ke ki
ko""".split())


def named_look(text, one=False):
    """The look some words name ("clean shaven look mein" -> "clean-shaven"; "uska sadhu vaala look" -> "sadhu look"; "in his
    monk costume" -> "monk costume"), or ''. Two opposite ones ("beard mein nahi, clean shave mein"), or with one=True (a
    spoken line) any two: '' (the planner decides, code does not guess)."""
    left, out = _clean(text), []
    for name, rx in LOOKS:
        if rx.search(left):
            out.append(name)
            left = rx.sub(' . ', left)                 # the dot: "Ram clean shave look mein" is no "Ram look"
    if 'clean-shaven' in out and 'bearded' in out:
        return ''
    for m in _IN_A_LOOK.finditer(_clean(left)):
        said, dress = [g for g in m.groups() if g]
        if dress[:1].isupper() and dress.lower().startswith('av'):        # "in the film Avatar": a title, not a look
            continue
        words = [w for w in said.split() if w.lower() not in _NO_LOOK]
        if words:
            out.append(' '.join(words + [dress]))
    out = list(dict.fromkeys(out))
    return '' if one and len(out) > 1 else ', '.join(out[:2])


def shows_look(look, text):
    """Do these words (a library moment's description) name that look?"""
    known = {name for name, _ in LOOKS}
    there = named_look(text)
    low = _clean(text).lower()
    return all(p in there if p in known else all(w in low for w in p.lower().split() if len(w) > 3)
               for p in [x.strip() for x in str(look or '').split(',')] if p)


# ---------------------------------------------------------------- the need

def _clean(x):
    return ' '.join(str(x or '').split())


def _str_list(x):
    if isinstance(x, str):
        x = [x]
    return [_clean(i) for i in (x or []) if _clean(i)] if isinstance(x, (list, tuple)) else []


def check_need(need):
    """Problems in a need the planner wrote ([] when fine, or when there is none)."""
    if need is None:
        return []
    if not isinstance(need, dict):
        return ['"need" must be an object: {"kind", "must", "doing", "in", ...}']
    out = []
    if need.get('kind') not in KINDS:
        out.append(f'need.kind is {need.get("kind")!r}; one of {", ".join(KINDS)}')
    must = need.get('must')
    if not isinstance(must, list) or not all(isinstance(m, str) and m.strip() for m in must) or len(must) > 4:
        out.append('need.must is a list of 0-4 names (who must be seen)')
    if need.get('nice') is not None and not isinstance(need.get('nice'), list):
        out.append('need.nice is a list')
    if need.get('look') is not None and (not isinstance(need['look'], str) or len(need['look']) > 80):
        out.append('need.look is a few words: the look he names ("clean-shaven")')
    return out


_PAIR = re.compile(r"\b([A-Z][\w'-]+(?: [A-Z][\w'-]+){0,2}) (?:and|vs\.?|versus|against|with) (?:the )?"
                   r"([A-Z][\w'-]+(?: [A-Z][\w'-]+){0,2})\b")
_WITH = re.compile(r"\b(?:fighting|facing|battling|confronting|against|versus|vs\.?|and|with|kissing|hugging|meeting|"
                   r"defeating|killing|overpowering|beating) (?:the )?([A-Z][\w-]+(?: [A-Z][\w-]+)?)(?:'s)?\b")
_NOT_NAMES = {'Both', 'The', 'Marvel', 'Studios', 'Lucasfilm', 'Disney', 'Warner', 'Official', 'One', 'Two'}


def _subject_film(item, film):
    subj = item.get('subject') or {}
    if subj.get('type') in ('reviewed_film', 'referenced_film'):
        title = subj.get('title') or (film or {}).get('title')
        year = subj.get('year') or ((film or {}).get('year') if subj.get('type') == 'reviewed_film' else None)
        return title, year
    return None, None


def _doing_of(item, title):
    what = _clean(item.get('what'))
    m = re.match(r'^.*?\(\d{4}\)\s*:\s*', what)          # "Title (1987): what happens"
    if m:
        what = what[m.end():]
    elif ':' in what and title and what.split(':', 1)[0].strip().lower() == title.lower():
        what = what.split(':', 1)[1]
    what = re.sub(r'\s*\([^)]*\)', '', what).split(';')[0]        # the brackets (actors, "no logo") and a second idea
    what = re.sub(r',?\s*(?:both|each|all) (?:\w+ ){0,2}(?:in|on) the (?:shot|frame|picture)\b.*$', '', what).strip(' .,')
    return ' '.join(what.split()[:14])


def _overlay(need, src, by):
    """The fields a planner or a researcher wrote, over the need made by code."""
    if not isinstance(src, dict):
        return need
    for k in ('kind', 'must', 'doing', 'in', 'look', 'mood', 'nice', 'free', 'aka', 'also'):
        if src.get(k) in (None, '', [], {}):
            continue
        if k == 'kind' and src[k] not in KINDS:
            continue
        need[k] = _str_list(src[k]) if k in ('must', 'nice') else (
            src[k] if k in ('aka', 'also') and isinstance(src[k], dict) else _clean(src[k]))
        need['by'] = by
    need['must'] = (need.get('must') or [])[:4]
    return need


def derive_need(item, film=None, mark=None, extra=None, fresh=True, said=''):
    """The need of a place, from what the plan already says: the reader's mark of its line, `clip_kind`, `subject.who`,
    `what`, `also_ok`. The planner's own `need` wins where it wrote one; the researcher's `need` (extra['need'])
    sharpens it. -> need dict with "by": "code" | "planner" | "researcher". fresh=False: a need already saved on the
    place (by `broll --check`) is kept instead of made again (the search uses this). said: the line's words, for a look
    it names (EK-019)."""
    from .broll import who_of
    extra = extra or {}
    stored = item.get('need') if isinstance(item.get('need'), dict) and not check_need(item.get('need')) else None
    if stored and not fresh:
        return _overlay(dict(stored), extra.get('need'), 'researcher')
    planner = stored if stored and stored.get('by') != 'code' else None
    title, year = _subject_film(item, film)
    ch, actor = who_of(item)
    subj = item.get('subject') or {}
    if item.get('type') == 'gif_slot':
        kind = 'mood'
    elif item.get('clip_kind') == 'scene':
        kind = 'exact'
    elif item.get('clip_kind') == 'vibe':
        kind = 'mood' if mark in ('punchline', 'setup', 'sarcasm') else 'intro'
    elif mark == 'scene':
        kind = 'exact'
    elif mark in ('punchline', 'setup', 'sarcasm'):
        kind = 'mood'
    elif mark == 'intro':
        kind = 'intro'
    else:
        kind = 'exact' if item.get('until') else 'intro'
    must, aka = [], {}
    lead = ch or actor
    if lead:
        must.append(lead)
        if ch and actor:
            aka[ch] = actor
    elif subj.get('type') == 'person' and subj.get('title'):
        must.append(subj['title'])
    doing = _doing_of(item, title) if kind != 'intro' else ''
    if kind == 'exact':
        text = doing or _clean(item.get('what'))
        found = [g for m in _PAIR.finditer(text) for g in m.groups()] + _WITH.findall(text)
        for g in found:
            g = g.strip()
            low = g.lower()
            if g in _NOT_NAMES or g.split()[0] in _NOT_NAMES or (title and low == title.lower()) \
                    or any(low == x.lower() for x in must):
                continue
            if len(must) < 3:
                must.append(g)
    also = {}
    for a, b in re.findall(r"([A-Z][\w-]+(?: [A-Z][\w-]+)?) / ([A-Z][\w-]+(?: [A-Z][\w-]+)?)", _clean(item.get('what'))):
        for m in must:
            if m.lower() == a.lower():
                also[m] = [b]
    nice = [w for w in NICE_WORDS if w in _clean(item.get('what')).lower()][:2]
    need = OrderedDict(kind=kind, must=must[:4], doing=doing,
                       **{'in': f'{title} ({year})' if title and year else (title or '')},
                       mood=_clean(extra.get('mood') or ''), nice=nice, free=_clean(item.get('also_ok') or ''))
    look = named_look(item.get('what')) or named_look(said, one=True)
    if look:
        need['look'] = look
    if aka:
        need['aka'] = aka
    if also:
        need['also'] = also
    need['by'] = 'code'
    need = _overlay(dict(need), planner, 'planner')
    return _overlay(need, extra.get('need'), 'researcher')


def need_line(need):
    """One plain line for the check, the dry run and the researchers: 'exact: Ram + Ravan, the war, in Ramayan (1987)'."""
    bits = [' + '.join(need.get('must') or []) or 'the film itself']
    if need.get('doing'):
        bits.append(need['doing'])
    if need.get('in'):
        bits.append('in ' + need['in'])
    if need.get('look'):
        bits.append('the look: ' + need['look'])
    if need.get('mood'):
        bits.append('mood: ' + need['mood'])
    return f"{need.get('kind')}: " + ', '.join(bits)


def film_of(need):
    """(title, year) from need["in"]: 'Ramayan (1987)'."""
    m = re.match(r'^(.*?)\s*\((\d{4})\)\s*$', _clean(need.get('in')))
    if m:
        return m.group(1).strip(), m.group(2)
    return (_clean(need.get('in')) or None), None


# ---------------------------------------------------------------- measuring the titles

def _tokens(q):
    out = []
    for w in re.findall(r"[\w'-]+", (q or '').lower()):
        w = w.strip("'-")
        if len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
            w = w[:-1]
        if w:
            out.append(w)
    return out


def near_repeat(q, tried, words=None, deliberate=False):
    """True when a search's words are the same as one already tried: the same words in another order, a plural, or
    only a word that changes nothing ("clip", "HD") added or taken away; a long search that is 80 % the same
    (deliberate: the ladder's own one-detail-more / one-detail-less steps skip that last rule: they are meant to be
    one word away)."""
    words = words or load_words()
    filler = set(_tokens(' '.join(words.get('filler.words') or [])))
    a = set(_tokens(q))
    if not a:
        return True
    for t in tried:
        b = set(_tokens(t))
        if a == b or ((a ^ b) and (a ^ b) <= filler):
            return True
        if not deliberate and len(a | b) >= 10 and len(a & b) / len(a | b) >= 0.8:
            return True
    return False


def variants(name, need, words=None):
    """The names a title may use for one person who must be seen: the name, his actor (need.aka), other spellings
    (data/search_words.txt [aliases], need.also)."""
    words = words or load_words()
    aka, also = need.get('aka'), need.get('also')
    out = [name, aka.get(name) if isinstance(aka, dict) else None]
    out += _str_list(also.get(name)) if isinstance(also, dict) else []
    out += words.get(f'aliases.{name.lower()}', [])
    return [v for v in dict.fromkeys(_clean(x) for x in out if x)]


def measure(hit, need, words=None):
    """What a result's title names: {'people': how many of the must-see people, 'all': every one of them, 'film':
    the film}. A need with nobody named counts the film as "all"."""
    from . import assets
    title = hit.get('title') or ''
    must = need.get('must') or []
    people = sum(1 for m in must if any(assets.names_it(title, v) for v in variants(m, need, words)
                                        if not DEVANAGARI.search(v)))
    t, y = film_of(need)
    film = bool(t) and assets.names_it(title, t, y)
    allp = people == len(must) if must else film
    return {'people': people, 'all': bool(allp), 'film': bool(film)}


def score(hit, need, words=None):
    """-> (score, [why]): a result's worth from its title, channel and length, before anything is downloaded."""
    words = words or load_words()
    m = hit.get('m') or measure(hit, need, words)
    title = (hit.get('title') or '').lower()
    must = need.get('must') or []
    s, why = 0.0, []
    if must:
        s += 3.0 * m['people'] / len(must)
        if m['all']:
            s += 1.0
            why.append('names ' + (' and '.join(must) if len(must) < 3 else f'all {len(must)} people'))
        elif m['people']:
            why.append(f'names {m["people"]} of {len(must)} people')
    if m['film']:
        s += 2.0
        why.append('names the film')
    kind = need.get('kind')
    fit = [w for w in words.get(f'fit.{kind}.words', []) if w.lower() in title]
    if fit:
        s += 1.0
        why.append(f'"{fit[0]}" in the title')
    if hit.get('official'):
        s += 1.0
        why.append('official')
    elif hit.get('fan'):
        s += 0.5
        why.append('fan edit')
    if kind == 'exact' and 'trailer' in title:
        s -= 0.5
        why.append('a trailer cuts away')
    if kind == 'exact' and re.search(r'compilation|all scenes|every scene', title):
        s -= 0.5
    dur = float(hit.get('duration') or 0)
    if dur:
        if kind == 'exact':
            s += 1.0 if dur <= 300 else (-1.0 if dur > 600 else 0.0)
            if dur <= 300:
                why.append('short')
        elif dur <= 600:
            s += 0.5
    mood = (need.get('mood') or '').lower()
    mwords = [w for w in re.split(r'[ ,/]+', mood) if w] + words.get(f'mood.{mood}', [])
    if any(w.lower() in title for w in mwords if w):
        s += 1.0
        why.append('the mood in the title')
    return round(s, 2), why


# ---------------------------------------------------------------- the ladder

def _content_words(text, skip):
    out = []
    for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text or ''):
        lw = w.lower()
        if lw in STOP or lw in skip or lw in out or lw.endswith("'s"):
            continue
        out.append(lw)
    return out


class Ladder:
    """The steps of one place, one at a time. `next(last, tried)` -> (query, step, why) or None, `last` being how the
    step before did ("broad", "narrow" or None). Builds queries from the need's words, never runs a near-repeat."""

    def __init__(self, need, own=(), worked=(), fan=(), names=(), words=None):
        self.need, self.W = need, words or load_words()
        film, year = film_of(need)
        skip = {t for n in need.get('must') or [] for t in _tokens(n)} | set(_tokens(film or ''))
        names_ = [n for n in need.get('must') or []]
        kind_word = '' if need.get('kind') == 'mood' else (self.W.get('scene.words') or ['scene'])[0]
        if need.get('kind') == 'intro' and not film:
            kind_word = 'best moments'               # a person alone: not "scene" (no film to be a scene of)
        doing = _content_words((need.get('doing') or '').split(',')[0], skip)[::-1][:3]   # the end of the first idea
        mood = _clean(need.get('mood')).lower()
        mood_word = ((self.W.get(f'mood.{mood}') or [mood])[0]) if mood and need.get('kind') != 'exact' else ''
        self.parts = {'names': names_, 'film': film or '', 'year': year or '', 'kind': kind_word,
                      'extra': doing[:1] if need.get('kind') == 'exact' else ([mood_word] if mood_word else [])}
        look = re.sub(r'\b(?:with|the|a)\b ?', '', _clean(need.get('look')).split(',')[0]).strip()
        if look:                                 # EK-019: the look he names, the first detail to go when it finds nothing
            self.parts['extra'] = self.parts['extra'] + [look]
        self.add = (doing[1:] + [w for w in need.get('nice') or []] + list(self.W.get('broaden.words') or []))
        self.worked, self.drops, self.adds = list(worked), 0, 0
        self.stages = self._stages(own, fan, names)
        self.started, self.owed = False, False

    def words_of(self, p=None):
        p = p or self.parts
        return ' '.join(x for x in (p['names'] + [p['film'], p['year'], p['kind']] + p['extra']) if x).strip()

    def specific(self):
        return self.words_of()

    def _stages(self, own, fan, names):
        need, W = self.need, self.W
        film, year = film_of(need)
        must = need.get('must') or []
        for q in own:
            yield 'the planner\'s own words', 'the planner\'s own words', q
        alts = []
        if must:
            kw = self.parts['kind']
            actor = [(need.get('aka') or {}).get(m) or m for m in must]
            if actor != must:
                alts.append(('another name: the actor', ' '.join(actor + [film or '', year or '', kw]).split()))
            def other_spelling(m):
                actor_ = (need.get('aka') or {}).get(m)
                return next((v for v in variants(m, need, W)[1:] if v != actor_ and not DEVANAGARI.search(v)), m)
            spell = [other_spelling(m) for m in must]
            if spell != must:
                alts.append(('another spelling', ' '.join(spell + [film or '', year or '', kw]).split()))
            hindi = [next((v for v in variants(m, need, W) if DEVANAGARI.search(v)), None) for m in must]
            if all(hindi):
                alts.append(('the same in Hindi letters', ' '.join(hindi + [kw]).split()))
            for n in names:                      # the researcher's names for the person (not already a must)
                if n and n not in must and len(must) == 1:
                    alts.append(('a name the researcher gave', ' '.join([n, film or '', year or '', kw]).split()))
        for why, q in alts:
            yield 'other names', why, ' '.join(q)
        lead = ' '.join(must) or film or ''
        for q in fan:
            yield 'fan words', 'the fan words the researcher gave', q
        for w in W.get('fan.words') or []:
            if lead:
                yield 'fan words', f'fan editors\' words: "{w}"', f'{lead} {w}'

    def _droppable(self):
        p = self.parts
        for label, getter in (('year', lambda: p['year']), ('detail', lambda: p['extra'][-1] if p['extra'] else ''),
                              ('scene word', lambda: p['kind']), ('film', lambda: p['film'])):
            val = getter()
            if not val:
                continue
            q = {**p, 'extra': list(p['extra'])}
            if label == 'year':
                q['year'] = ''
            elif label == 'detail':
                q['extra'] = q['extra'][:-1]
            elif label == 'scene word':
                q['kind'] = ''
            else:
                q['film'] = ''
            if not (q['film'] or q['kind'] or q['extra']) and self.need.get('kind') != 'mood':
                continue                         # never the names alone for an event or an introduction
            if not (q['film'] or q['kind'] or q['extra'] or q['year']) and not p['names']:
                continue
            return label, val, q
        return None

    def next(self, last, tried):
        if not self.started:
            self.started, self.owed = True, True
            while self.worked:
                q = self.worked.pop(0)
                if not near_repeat(q, tried, self.W):
                    return q, 'worked before', 'a search that found a clip for this kind of place before'
        if self.owed:                            # the specific search always runs (after a search that worked before)
            self.owed = False
            q = self.specific()
            if q and not near_repeat(q, tried, self.W):
                return q, 'specific', 'first: the people, the film and the year, with the word for the scene'
        for _ in range(40):
            while self.worked:                   # a second search that worked before: after the specific one
                q = self.worked.pop(0)
                if not near_repeat(q, tried, self.W):
                    return q, 'worked before', 'another search that found a clip for this kind of place before'
            if last == 'broad' and self.add and self.adds < 1:      # one detail, once: more words only narrow it
                d = self.add.pop(0)
                q = self.words_of({**self.parts, 'extra': self.parts['extra'] + [d]})
                if not near_repeat(q, tried, self.W, deliberate=True):
                    self.parts['extra'] = self.parts['extra'] + [d]
                    self.adds += 1
                    return q, 'one detail more', f'too broad: added "{d}"'
                continue
            if last == 'narrow' and self.drops < 2:
                drop = self._droppable()
                if drop:
                    label, val, q = drop
                    self.parts, self.drops = q, self.drops + 1
                    text = self.words_of()
                    if not near_repeat(text, tried, self.W, deliberate=True):
                        return text, 'one detail less', f'too narrow: dropped the {label} "{val}"'
                    continue
            last = None
            try:
                step, why, q = next(self.stages)
            except StopIteration:
                return None
            if q and not near_repeat(q, tried, self.W):
                return q, step, why
        return None

    def preview(self):
        """The steps as a list, for the dry run: what each step would search, and when."""
        out = [('specific', self.specific(), 'first')]
        broad = Ladder(self.need, words=self.W)
        broad.started = True
        tried = [self.specific()]
        b = broad.next('broad', tried)
        if b:
            out.append((b[1], b[0], 'when the first one is too broad'))
            tried.append(b[0])
        nar = Ladder(self.need, words=self.W)
        nar.started = True
        n = nar.next('narrow', tried)
        if n:
            out.append((n[1], n[0], 'when the first one is too narrow'))
        return out


# ---------------------------------------------------------------- running the steps

def run(need, search, own=(), worked=(), fan=(), names=(), limit=None, words=None, tried_before=()):
    """Runs the steps with `search(query) -> [youtube hits]`. -> {'hits': every distinct result, best score first, each
    with 'm' (what its title names), 'score', 'why', 'step', 'query'; 'steps': what each step did; 'enough': bool}.
    tried_before: searches already run for this place (never repeated)."""
    words = words or load_words()
    limit = limit if limit is not None else int(settings().get('search_steps_max', 6) or 6)
    ladder = Ladder(need, own=own, worked=worked, fan=fan, names=names, words=words)
    tried, steps, hits, enough, last = list(tried_before), [], OrderedDict(), False, None
    early = False                       # step 1 ("worked before") had enough: the specific search still runs (one more)
    while len(steps) < limit:
        nxt = ladder.next(last, tried)
        if not nxt:
            break
        q, step, why = nxt
        got = search(q) or []
        tried.append(q)
        named_all = 0
        for h in got:
            m = measure(h, need, words)
            named_all += 1 if m['all'] else 0
            if h['id'] not in hits:
                sc, sw = score({**h, 'm': m}, need, words)
                hits[h['id']] = {**h, 'm': m, 'score': sc, 'why': sw, 'step': len(steps) + 1, 'query': q}
        cum = sum(1 for h in hits.values() if h['m']['all'])
        if cum >= ENOUGH:
            verdict = 'enough'
        elif len(got) >= BROAD and named_all <= 1:
            verdict = 'broad'
        else:
            verdict = 'narrow'
        steps.append({'step': len(steps) + 1, 'name': step, 'why': why, 'query': q, 'results': len(got),
                      'naming_all': named_all, 'naming_film': sum(1 for h in got if measure(h, need, words)['film']),
                      'verdict': verdict})
        if verdict == 'enough' and step == 'worked before' and len(steps) == 1 and len(steps) < limit:
            early, last = True, None    # a search that worked once is step 1, never the only step
            continue
        if verdict == 'enough':
            enough = True
            break
        last = verdict
    enough = enough or (early and sum(1 for h in hits.values() if h['m']['all']) >= ENOUGH)
    ranked = sorted(hits.values(), key=lambda h: (-h['score'], not h.get('official')))
    return {'hits': ranked, 'steps': steps, 'enough': enough}


def choose(hits, need, keep=KEEP):
    """The results worth downloading: those whose title names a person who must be seen or the film (another
    creator's reviews were already left out by the search), best score first, at most `keep`."""
    good = [h for h in hits if h['m']['people'] or h['m']['film']]
    return good[:keep]


SCENE_SCORE = 7.0       # EK-017 phase 2: a title this good (everyone, the film, and two of: scene, official, short) is the scene
SCENE_MAX_S = 330.0     # ... and short enough for the judge to see every shot of it (broll.WHOLE_MAX_S)


def known_scene(hits, need):
    """EK-017 phase 2: the one result that by its title is the exact scene the place needs (the people, the film, "scene",
    short), or None. It is fetched alone: the next ones are mostly the same scene uploaded again (the last edit: 37 of 52
    exact places had one, and 3 judges picked another upload of it)."""
    if need.get('kind') != 'exact' or not need.get('must') or not film_of(need)[0]:
        return None
    top = hits[0] if hits else None
    if top and top['m']['all'] and top['m']['film'] and top['score'] >= SCENE_SCORE \
            and 0 < float(top.get('duration') or 0) <= SCENE_MAX_S and 'trailer' not in (top.get('title') or '').lower():
        return top
    return None


def diagnosis(steps, need, kept=0):
    """A line in plain words for a place left with nothing: what the steps found out. '' when there is nothing to say."""
    if not steps or steps[-1]['verdict'] == 'enough':
        return ''
    results = sum(s['results'] for s in steps)
    names = ' and '.join(need.get('must') or []) or (film_of(need)[0] or 'the film')
    parts = []
    if results == 0:
        parts.append(f'too narrow: nothing at all came back for {len(steps)} search{"es" if len(steps) != 1 else ""}')
    else:
        best = max(s['naming_all'] for s in steps)
        top = max(s['results'] for s in steps)
        if best == 0 and top >= BROAD:
            parts.append(f'too broad: {top} results, none naming {names}')
        elif best == 0:
            parts.append(f'too narrow: {results} results in all, none naming {names}')
        elif best < ENOUGH:
            general = max((s['results'] for s in steps if s['verdict'] != 'enough'), default=0)
            parts.append(f'too narrow: only {best} naming {names}' + (f'; the search in general found {general}'
                                                                       if general > best else ''))
        if film_of(need)[0] and not any(s['naming_film'] for s in steps):
            parts.append('no film named in any title')
    if len(steps) >= 3 and all(s['verdict'] == 'narrow' for s in steps):
        parts.append('probably not on YouTube: a GIF or your link')
    return '; '.join(parts[:3])


def preview_lines(item, need, own=(), names=(), words=None, worked=(), failed=()):
    """Plain lines for the dry run (`broll <project> --steps`): the need, then each step with what it would search.
    worked / failed: what the searches remembered say (phase 5)."""
    ladder = Ladder(need, own=own, names=names, words=words)
    out = [f"  need ({need.get('by')}): {need_line(need)}"]
    for q in worked:
        out.append(f'    step 1 (worked before): {q}')
    for q in failed:
        out.append(f'    not run (failed before for these people): {q}')
    for k, (step, q, when) in enumerate(ladder.preview(), 2):
        out.append(f'    step {k} ({step}, {when}): {q}')
    rest, tried = [], [q for _, q, _ in ladder.preview()]
    fb = Ladder(need, own=own, names=names, words=words)
    fb.started = True
    while len(rest) < 5:
        n = fb.next(None, tried)
        if not n:
            break
        rest.append(n)
        tried.append(n[0])
    for q, step, why in rest:
        out.append(f'    then ({step}): {q}')
    return out
