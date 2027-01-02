"""EK-055 The words that stand large in a stream's opening, heard a second time where they sound wrong.

A misheard word in the captions is one small word; in the opening it is the first thing a stranger reads. Three signs that the speech model
lost the line: the same word three times or more in a row (it loops), a word that is said for over a second (something else was in it), and its
own number for the word. Only those seconds are heard again, by the quick model (`quickwords`): a stream's video has its words from the careful
one, so these are two different ears. Both hear the same: the words are right, nobody is asked to read them again. They differ: both readings are
named in `stream <video> --opening` and after `cut` and `polish`. Never changed by itself: the second ear is often the worse one.

The answers are kept in output/<project>/opening/heard.json, so a place is heard once. Settings "teaser_hear_twice": false = as before.
"""
import difflib
from pathlib import Path

from .common import has_devanagari, load_json, own_clock, save_json, settings, sound_key

IN_A_ROW = 3              # the same word so often in a row is the model's loop, or a joke: worth hearing again
LONG_S = 1.0              # nobody says one word for so long, or something else is said in it
LEAD_S, TAIL_S = 1.0, 1.0  # the second ear starts this long before the line and hears this much after it (measured on eight lines: with 2 or 5 s it lost the one line that counted)


def odd(words, ks):
    """The words of one line that sound wrong: {index: why}. ks: the line's words, in order."""
    from .unclear import doubtful, settled
    out, run = {}, []
    for k in [*ks, None]:
        same = k is not None and run and k == run[-1] + 1 and sound_key(words[k]['w']) == sound_key(words[run[-1]]['w'])
        if not same:
            if len(run) >= IN_A_ROW:
                out.update(dict.fromkeys(run, f'{len(run)} times in a row'))
            run = []
        if k is None:
            break
        run.append(k)
        w = words[k]
        if doubtful(words, k):
            out.setdefault(k, 'the machine was not sure')
        if w['e'] - w['s'] > LONG_S:
            out.setdefault(k, f"said for {w['e'] - w['s']:.1f} s")
    return {k: out[k] for k in sorted(out) if not settled(words[k])}


def places(pdir, timeline, words):
    """[{'part', 'ks', 'hits': {index: why}, 'key'}]: the lines that stand in the opening with something odd in them."""
    from .teaser import standing
    at, out = {(w['s'], w['e'], w['w']): k for k, w in enumerate(words)}, []
    for r in standing(pdir, timeline):
        ks = sorted(k for w in r['his'] if (k := at.get((w['s'], w['e'], w['w']))) is not None)
        hits = odd(words, ks)
        if isinstance(r['wish'], str):                     # (written down already: only what he would still read)
            there = {sound_key(w) for w in r['wish'].split()}
            hits = {k: why for k, why in hits.items() if sound_key(words[k]['w']) in there}
        if hits:
            out.append({'part': r['k'], 'ks': ks, 'hits': hits, 'key': f"{words[ks[0]]['s']:.2f}-{words[ks[-1]]['e']:.2f}"})
    return out


def _kept(pdir):
    return (load_json(Path(pdir) / 'opening' / 'heard.json', {}) or {}).get('lines') or {}


def asked_for(pdir):
    from .common import for_new
    from .transcribe import is_hindi
    return for_new(pdir, 'teaser_hear_twice') and is_hindi((load_json(Path(pdir) / 'project.json', {}) or {}).get('language') or '')


def listen(pdir, timeline, hear=None):
    """Hears what was not heard yet. hear: a made-up ear for the tests. Without the model, the card or the sound the opening goes on as it is."""
    from . import gpu, unclear
    pdir = Path(pdir)
    if not asked_for(pdir):
        return
    words, kept = load_json(pdir / 'transcript' / 'words.json') or [], _kept(pdir)
    todo = [p for p in places(pdir, timeline, words) if p['key'] not in kept]
    if not todo:
        return
    clips = [(max(0.0, words[p['ks'][0]]['s'] - LEAD_S), words[p['ks'][-1]]['e'] + TAIL_S) for p in todo]
    device = gpu.pick_device(settings().get('device') or 'auto')
    print(f"-> {len(todo)} line(s) of the opening sound odd: {own_clock(sum(b - a for a, b in clips))} of sound is heard again by a second model "
          f"({'the graphics card' if device == 'cuda' else 'the processor'}) ...", flush=True)
    try:
        import soundfile as sf
        from .quickwords import SR
        with sf.SoundFile(str(pdir / 'audio16k.wav')) as f:
            audio = f.read(int((max(b for _, b in clips) + 1) * SR), dtype='float32')
        got = (hear or unclear.listen)(audio, clips, device)
    except Exception as e:
        print(f'   ! the second listen did not work ({type(e).__name__}: {str(e)[:120]}): read these words yourself')
        return
    for p, (_, b), ws in zip(todo, clips, got):
        a = words[p['ks'][0]]['s'] - 0.35
        kept[p['key']] = [{'w': w['w'], 's': w['s'], 'e': w['e']} for w in ws if a <= (w['s'] + w['e']) / 2 <= b]
    save_json(pdir / 'opening' / 'heard.json', {'lines': kept})


def agree(words, ks, hits, got):
    """Do both ears hear the same where the odd words are? How often a word is repeated counts for nothing, and a word more only when it means something."""
    from .unclear import alike, negations, small
    one, two = [], []
    for k in ks:
        if one and sound_key(words[k]['w']) == sound_key(one[-1][0]):
            one[-1][1].append(k)
        else:
            one.append((words[k]['w'], [k]))
    for w in (w['w'] for w in got):
        if not two or sound_key(w) != sound_key(two[-1]):
            two.append(w)
    hit = [any(k in hits for k in some) for _, some in one]
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, [sound_key(w) for w, _ in one], [sound_key(w) for w in two], autojunk=False).get_opcodes():
        first, second = ' '.join(w for w, _ in one[a0:a1]), ' '.join(two[b0:b1])
        if op == 'insert' and any(hit[max(0, a0 - 1):a0 + 1]) and (b1 - b0 > 2 or negations(second) or any(not small(w) for w in two[b0:b1])):
            return False
        if op in ('replace', 'delete') and any(hit[a0:a1]) and not (alike(first, second) and negations(first) == negations(second)):
            return False
    return True


def verdicts(pdir, timeline):
    """[{'part', 'first', 'second', 'why', 'same', 'at'}] of every odd line that was heard twice; `same`: both ears agree."""
    from .unclear import said
    pdir = Path(pdir)
    if not asked_for(pdir) or not (kept := _kept(pdir)):
        return []
    words, out = load_json(pdir / 'transcript' / 'words.json') or [], []
    for p in places(pdir, timeline, words):
        if p['key'] not in kept:
            continue
        ks, hits = p['ks'], sorted(p['hits'])
        end = words[ks[-1]]['e'] + 0.35
        inside = [w for w in kept[p['key']] if (w['s'] + w['e']) / 2 <= end and not has_devanagari(w['w'])]     # (it writes English letters; in noise it loops in Hindi ones)
        if not inside:                                     # (it heard nothing at all: that says nothing about the words)
            continue
        out.append({'part': p['part'], 'same': agree(words, ks, hits, inside), 'at': words[hits[0]]['s'], 'first': said(words, ks[0], ks[-1]), 'hits': [words[k]['w'] for k in hits],
                    'second': ' '.join(w['w'] for w in inside), 'why': '; '.join(dict.fromkeys(p['hits'].values()))})
    return out


def lines(pdir, timeline):
    """What `stream <video> --opening`, `cut` and `polish` say of them."""
    from .unclear import where_of
    out = []
    for v in verdicts(pdir, timeline):
        if not v['same']:
            out.append(f"! the opening, part {v['part'] + 1} ({where_of(pdir, v['at'])}): two ears hear two lines ({v['why']}).\n"
                       f"     heard first:  {v['first']}\n     heard second: {v['second']}\n"
                       '     Which one makes sense there? Write the line down: cut.json, that part of the opening: "words": "..." (or false: no words)')
    return out


def sure(pdir, timeline):
    """{part: words nobody has to read again}: both ears heard them."""
    return {v['part']: set(v['hits']) for v in verdicts(pdir, timeline) if v['same']}
