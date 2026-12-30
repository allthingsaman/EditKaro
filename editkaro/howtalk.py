"""EK-047: how somebody talks, from the part of the recording that was not read out (the three questions of docs/your-voice.md): how fast,
how long the pauses, how much the voice moves, the English words in between, favourite words, how a sentence starts.
output/my-voice/how-you-talk.md holds it in plain words, for whoever writes a script in that voice. Honest about too little: under
FIRST_LOOK_S seconds it says nothing, under ENOUGH_S it calls itself a first impression.
"""
import functools
import re
import unicodedata
from collections import Counter

import numpy as np

from .common import DATA, has_devanagari, norm_token, roman, sound_key
from .voicesound import SR, melody, talk_seconds

FIRST_LOOK_S, ENOUGH_S = 20, 60
PAUSE_S = 0.35
# small words that give a person away (they are no "favourite word" of a language, but often one of a person)
FLAVOUR = {sound_key(w) for w in ('yaar bhai matlab bas bilkul arre arrey haan accha achha theek dekho suno sach waise vaise ekdum actually basically '
                                  'literally seriously honestly like so right okay ok well anyway guys').split()}


@functools.lru_cache(1)
def loans():
    """data/loan_words.txt: {the sound of an English word written in Devanagari: that word}."""
    rows = [ln.split(':', 1) for ln in (DATA / 'loan_words.txt').read_text(encoding='utf-8').splitlines() if ':' in ln and not ln.startswith('#')]
    return {norm_token(w).replace(NUKTA, ''): en.strip() for en, ws in rows for w in ws.split()}


NUKTA = '\u093c'


def english(word):
    """The English word this is ("video", "वीडियो"), or None. The speech model writes English words both ways."""
    w = norm_token(word)
    if not has_devanagari(w):
        return w.lower() if any(c.isascii() and c.isalpha() for c in w) else None
    return loans().get(unicodedata.normalize('NFD', w).replace(NUKTA, ''))


def readable(word):
    """A heard word in the letters creators type: "मैंने" -> "maine"."""
    from .captions import RESPELL
    w = norm_token(word)
    if not has_devanagari(w):
        return word.strip('.,!?।"\'()')
    r = english(word) or {'men': 'mein', 'main': 'main', 'chaay': 'chai', 'hoon': 'hoon'}.get(roman(w)) or roman(w)
    if r not in RESPELL and not english(word):
        r = re.sub(r'(?<=[aeiou])([^aeiouh]h?)a(?=[^aeiou]h?[aeiou])', r'\1', r)                # the "a" nobody says: matalab -> matlab
        r = re.sub(r'aaee$', 'ayi', re.sub(r'(?<=[^aeiou])ee$', 'i', re.sub(r'(?<=[^a])aa$', 'a', r)))     # banaaee -> banayi, kitanee -> kitni
        r = re.sub(r'(?<=[a-z])aa(?=ya)', 'a', r)                                               # banaayaa -> banaya
    return RESPELL.get(r, r)


def _small():
    out = set()
    for ln in (DATA / 'ordinary_words.txt').read_text(encoding='utf-8').splitlines():
        if ln.startswith('small-'):
            out |= {sound_key(w) for w in ln.split(':', 1)[1].split()}
    return out - FLAVOUR


def facts(parts):
    """parts: [(words, their sound at 16 kHz from the first word on)] of the free talk. -> what there is to say, or {'seconds': ...} alone
    when it is too little."""
    from .transcribe import sentences
    seconds = sum(ws[-1]['e'] - ws[0]['s'] for ws, _ in parts if ws)
    words = [w for ws, _ in parts for w in ws]
    out = {'seconds': round(seconds), 'words': len(words)}
    if seconds < FIRST_LOOK_S or len(words) < 30:
        return out
    talk = sum(talk_seconds(x) for _, x in parts)
    gaps = [b['s'] - a['e'] for ws, _ in parts for a, b in zip(ws, ws[1:])]
    pauses = [g for g in gaps if PAUSE_S <= g < 4]
    out.update(pace=round(len(words) / max(1.0, talk), 1), pauses_a_minute=round(len(pauses) * 60 / seconds),
               pause_s=round(float(np.median(pauses)), 1) if pauses else None)
    got = [melody(x) for _, x in parts if len(x) > 3 * SR]
    got = [(m, s, len(x)) for (m, s), (_, x) in zip(got, [p for p in parts if len(p[1]) > 3 * SR]) if m]
    if got:
        out['height_hz'] = round(np.average([g[0] for g in got], weights=[g[2] for g in got]))
        out['moves'] = round(float(np.average([g[1] for g in got], weights=[g[2] for g in got])), 1)
    text = [w['w'] for w in words]
    hindi = sum(has_devanagari(w) for w in text) >= 0.3 * len(text)
    out['language'] = 'hinglish' if hindi else 'english'
    if hindi:
        en = [w for w in map(english, text) if w]
        out['english_share'] = round(len(en) / len(text), 2)
        out['english_words'] = [w for w, _ in Counter(en).most_common(12)]
    small, names, count = _small(), {}, Counter()
    for w in text:
        k = sound_key(norm_token(w))
        if k and k not in small:
            names.setdefault(k, readable(w).lower())
            count[k] += 1
    # (the little words first: they are the person, "movie" is only what the talk was about)
    often = sorted(((k, n) for k, n in count.items() if n >= (2 if k in FLAVOUR else 3)), key=lambda kn: (kn[0] not in FLAVOUR, -kn[1]))
    out['favourites'] = [[names[k], n] for k, n in often][:10]
    said = [s for ws, _ in parts for s in ([ws[ln['i0']:ln['i1'] + 1] for ln in sentences(ws)])]
    said = [s for s in said if len(s) >= 3]
    if said:
        out['sentence_words'] = int(np.median([len(s) for s in said]))
        out['questions'] = round(sum(s[-1]['w'].strip().endswith('?') for s in said) / len(said), 2)
        first = Counter(readable(s[0]['w']).lower() for s in said)
        out['starts'] = [[w, n] for w, n in first.most_common(6) if n >= 2]
        like = sorted((s for s in said if 5 <= len(s) <= 18), key=lambda s: (-sum(sound_key(norm_token(w['w'])) in FLAVOUR for w in s),
                                                                              -np.mean([w.get('p', 0.5) for w in s])))[:4]
        out['like_this'] = [' '.join(readable(w['w']) + w['w'].strip()[-1:].replace('।', '.') * (w['w'].strip()[-1:] in ',.!?।') for w in s) for s in like]
    return out


def text(f, who=None, now=''):
    """The page: how-you-talk.md."""
    head = ['# How you talk', '', f'Made by EditKaro from your free answers{now and f" on {now}"}. For whoever writes a script in your voice; it stays on this computer.', '']
    s = f.get('seconds', 0)
    if 'pace' not in f:
        return '\n'.join([*head, f'**Too little to say anything:** {s} seconds of free talk ({f.get("words", 0)} words). Answer the three questions of docs/your-voice.md, '
                          'about two minutes together, and give EditKaro the recording: only there one hears how you really talk.', ''])
    if s < ENOUGH_S:
        head += [f'**A first impression only:** {s} seconds of free talk. With two minutes it gets a lot better.', '']
    else:
        head += [f'From {s // 60}:{s % 60:02d} minutes of free talk, {f["words"]} words.', '']
    m = f.get('moves')
    tempo = 'quick' if f['pace'] >= 4.2 else 'slow' if f['pace'] < 2.8 else 'medium'
    out = [f'- **Speed:** {f["pace"]} words a second while you talk ({tempo}).']
    if f.get('pause_s'):
        out.append(f'- **Pauses:** {f["pauses_a_minute"]} a minute, mostly about {f["pause_s"]} seconds.')
    else:
        out.append('- **Pauses:** hardly any.')
    if m is not None:
        out.append(f'- **Your voice** sits around {f["height_hz"]} Hz and moves {m} half tones up and down: '
                   f'{"a lot, you colour your words" if m >= 3.5 else "a little, you stay calm" if m < 2 else "as most people do in a chat"}.')
    if f.get('language') == 'hinglish':
        out.append(f'- **English in between:** at least {f["english_share"] * 100:.0f} of 100 words' + (f': {", ".join(f["english_words"])}.' if f['english_words'] else '.'))
    if f.get('favourites'):
        out.append('- **Words you say often:** ' + ', '.join(f'{w} ({n})' for w, n in f['favourites']) + '.')
    if f.get('starts'):
        out.append('- **Your sentences start with:** ' + ', '.join(f'{w} ({n})' for w, n in f['starts']) + '.')
    if f.get('sentence_words'):
        q = f['questions'] * 100
        out.append(f'- **A sentence** has about {f["sentence_words"]} words' + (f'; {q:.0f} of 100 are questions.' if q >= 5 else '.'))
    if who and f.get('language') == 'hinglish':
        out.append(f'- **You say** "{"main karti hoon" if who == "her" else "main karta hoon"}".')
    if f.get('like_this'):
        out += ['', 'It sounds like this (your own words):', *[f'> {ln}\n' for ln in f['like_this']]]
    return '\n'.join([*head, *out, ''])
