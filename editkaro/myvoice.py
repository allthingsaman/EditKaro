"""EK-047: your own voice, once. You read 11 short lines (docs/your-voice.md), and EditKaro can speak a script in a copy of your voice.

    python run.py myvoice "<recording>"         finds the lines in it (tries and mistakes in between are fine), keeps the best try of each,
                                                writes down how you talk, and lets you hear a short sample
    python run.py myvoice                       what is there and what comes next (a recording lying in output/my-voice/ is read)
    python run.py myvoice --sample              the sample again
    python run.py myvoice --thats-me            your yes to the sample: from now on `say` uses your voice
    python run.py myvoice --forget              what would be deleted; with --yes: your voice and everything made from it is gone
    python run.py myvoice --get-model           the voice model: size and licence (--agree: your yes, it is fetched)
    python run.py myvoice --lines               the lines to read, here (--english)

Permission first, and there is no switch for it: line 0 is your permission, and only what the same voice says after it is ever copied
(a voice print of every line is compared with the one of the permission). Another speaker's lines are left out and named.

Everything stays in output/my-voice/ on this computer (git-ignored):
    clips/<feeling>.wav     3 to 10 clean seconds of you for each feeling; the voice model speaks an excited line with your excited clip
    how-you-talk.md         how you talk (howtalk.py), for whoever writes a script
    sample/                 three sentences you never said
    voice.json              what was found where, your permission, your yes; made.json: every file made with your voice (for --forget)
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import common, howtalk, saidlines as lines_of, voicemodel, voicesound as snd
from .common import die, fmt_ts, load_json, save_json, within

MEDIA = {'.wav', '.mp3', '.m4a', '.aac', '.ogg', '.opus', '.flac', '.mp4', '.mov', '.mkv', '.webm', '.m4v', '.3gp', '.amr', '.wma'}
SHORT_S, LONG_S = 3.0, 10.0         # what the voice model wants of a clip
GOOD_S = 5.0                        # ... and from here on a longer one is not better
NOISY_DB = 15.0                     # the voice less than this above the room: too noisy (as `voice` says it)
QUIET_DB = 22.0                     # under this it works, but a quieter room is better
CRUSHED = 0.0005                    # this share of the sound too loud for the microphone
PERMITS = 0.75                      # so much of the permission has to be heard
NO = {'nahi', 'nahin', 'na', 'mat', 'no', 'not', "don't", 'dont', 'never', 'cannot', "can't", 'नहीं', 'मत', 'ना'}
NEAR_ENOUGH = 0.06                  # of two tries this close, the later one: you went on when you were happy with it
FREE_S = 8.0                        # words outside the lines, this long together: a free answer


def home():
    return common.OUTPUT / 'my-voice'


def load():
    return load_json(home() / 'voice.json', {}) or {}


# ---------------------------------------------------------------- hearing a recording

def file_key(path):
    st = Path(path).stat()
    return hashlib.sha1(f'{Path(path).name}|{st.st_size}|{int(st.st_mtime)}'.encode()).hexdigest()[:12]


def hear(path, device=None):
    """{'path', 'key', 'track', 'x': 16 kHz, 'words'}: a recording with its words (kept in heard/, so it is heard once)."""
    from .transcribe import mic_track, transcribe
    path = Path(path).resolve()
    kept = home() / 'heard' / f'{file_key(path)}.json'
    old = load_json(kept)
    if old:
        return {'path': str(path), 'key': file_key(path), 'track': old['track'], 'x': snd.decode(path, track=old['track']), 'words': old['words']}
    x = snd.decode(path)
    track = mic_track(path, len(x) / snd.SR)
    if track is not None:
        x = snd.decode(path, track=track)
    # large-v3-turbo on purpose: it writes Hindi in Devanagari, which is what the voice model reads
    words, *_ = transcribe(x, 'large-v3-turbo', 'auto', device or 'auto')
    save_json(kept, {'track': track, 'words': words})
    return {'path': str(path), 'key': file_key(path), 'track': track, 'x': x, 'words': words}


def tries_of(rec, print_of):
    """(every try of every line in one recording, its free answers). print_of(sound) -> a voice print."""
    words, db, taken, out = rec['words'], snd.loud(rec['x']), set(), {}
    table = lines_of.load()['lines']
    for ln in table:
        out[ln['id']] = got = [t for t in lines_of.find(words, ln, taken) if t['said'] >= lines_of.TRY_FROM]
        for t in got:
            taken |= set(range(t['i0'], t['i1'] + 1))
            t.update(rec=rec['key'], at=round(t['s'], 2), whole=True, print=print_of(rec['x'][int(t['s'] * snd.SR):int(t['e'] * snd.SR)]))
            if ln['id'] == 'permission':
                t['permits'] = permits(ln, t, words)
            else:
                t['parts'] = parts_of(t, words, rec['x'], db)
    for ln in table:                                    # what was only begun: looked for in the words that are left
        if not out[ln['id']]:
            out[ln['id']] = [{**t, 'rec': rec['key'], 'at': round(t['s'], 2), 'whole': False} for t in lines_of.find(words, ln, taken)]
    return out, free_talk(words, taken)


def permits(line, t, words):
    """Is this try of line 0 really a permission: enough of it is heard, its important words are, and no "no" is near it."""
    if t['said'] < PERMITS:
        return False
    lang = 'english' if t['lang'] == 'en' else 'hinglish'
    must = {lines_of.key(w) for ways in line['must'][lang] for w in ways.split('|')}
    said = lines_of.as_said(line[lang], t['who'] or 0).split()
    # each important word at its own place in the line ("chai banane ki cheez" sounds a little like "copy banane ki permission")
    if any(lines_of.key(w) in must and sure < lines_of.SURE for w, (_, _, sure) in zip(said, t['words'])):
        return False
    no = {lines_of.key(w) for w in NO} | {w for w in NO}
    around = [w for w in words[t['i0']:t['i1'] + 3] if w['s'] < t['e'] + 0.8]
    return not any(w['w'].strip('.,!?।').lower() in no or lines_of.key(w['w']) in no for w in around)


def parts_of(t, words, x, db):
    """The stretches of one try that could be a clip: whole sentences of the line, said without a mistake, 3 to 10 seconds."""
    got, out = t['words'], []
    ends = [i for i, (w, _, _) in enumerate(got) if w[-1:] in '.?!।'] or [len(got) - 1]
    starts = [0, *[i + 1 for i in ends[:-1]]]
    many = set(t['many'])
    for i in starts:
        for j in ends:
            if j < i:
                continue
            part = got[i:j + 1]
            ks = [k for _, ks, _ in part for k in ks]
            if not ks:
                continue
            k0, k1 = min(ks), max(ks)
            wrong = sum(s < lines_of.LIKE for _, _, s in part)
            if wrong > len(part) // 8 or many & set(range(k0, k1 + 1)):
                continue
            before = words[k0 - 1]['e'] if k0 else 0.0
            after = words[k1 + 1]['s'] if k1 + 1 < len(words) else len(x) / snd.SR
            a, b = snd.edges(db, words[k0]['s'], words[k1]['e'], before, after)
            said = x[int(a * snd.SR):int(b * snd.SR)]
            # its exact words: the line's own where they were heard, what was heard where it is another word
            text = ' '.join(want if s >= lines_of.LIKE else ' '.join(words[k]['w'].strip() for k in ks) for want, ks, s in part if ks)
            pauses = sum(max(0.0, q['s'] - p['e'] - 0.8) for p, q in zip(words[k0:k1], words[k0 + 1:k1 + 1]))
            out.append({'a': round(a, 2), 'b': round(b, 2), 'seconds': round(b - a, 1), 'text': text, 'line': ' '.join(want for want, _, _ in part),
                        'n': len(text.split()), 'whole': len(part) == len(got),
                        'said': round(float(np.mean([s for *_, s in part])), 3), 'db': snd.above(db, words, a, b),
                        'sure': round(float(np.mean([words[k].get('p', 0.5) for k in ks])), 2), 'crushed': snd.crushed(said), 'pauses': round(pauses, 1),
                        'pace': snd.pace(len(text.split()), said)})
    return out


def free_talk(words, taken):
    """[(first word, last word)]: what was said and is none of the lines, at least FREE_S seconds together (pauses under 5 s don't end it)."""
    out, cur = [], []
    for k, w in enumerate(words):
        if k in taken:
            out, cur = [*out, cur], []
            continue
        if cur and w['s'] - words[cur[-1]]['e'] > 5:
            out, cur = [*out, cur], []
        cur.append(k)
    return [(c[0], c[-1]) for c in [*out, cur] if c and words[c[-1]]['e'] - words[c[0]]['s'] >= FREE_S]


# ---------------------------------------------------------------- whose voice, and which try

def same_voice(base, prints):
    """Which of these voice prints are the voice of `base` (the permission). An angry line sounds different from a calm one: a line a little
    under the limit counts when it is close to the ones that are sure."""
    near = [None if p is None else float(p @ base) for p in prints]
    ok = [n is not None and n >= snd.SAME_VOICE for n in near]
    middle = snd.middle([base, *[p for p, o in zip(prints, ok) if o]])
    return [o or (n is not None and n >= snd.SAME_VOICE - 0.1 and float(p @ middle) >= snd.SAME_VOICE + 0.05) for o, n, p in zip(ok, near, prints)]


def choose(tries, known=None):
    """From every try of every line (all recordings, oldest first): {'permission': its try or None, 'mine': {line: its tries in that voice},
    'others': [tries by another voice]}. known: the voice print of a permission given earlier."""
    said = [(i, t) for i, ts in tries.items() for t in ts if t['whole'] and i != 'permission']
    best = None
    for p in [t for t in tries.get('permission', []) if t.get('permits') and t.get('print') is not None]:
        ok = same_voice(p['print'], [t['print'] for _, t in said])
        if best is None or sum(ok) >= sum(best[1]):
            best = (p, ok)
    if best is None and known is not None:
        best = (None, same_voice(known, [t['print'] for _, t in said]))
    if best is None:
        return {'permission': None, 'allowed': False, 'mine': {}, 'others': []}
    mine = {}
    for (i, t), o in zip(said, best[1]):
        if o:
            mine.setdefault(i, []).append(t)
    return {'permission': best[0], 'allowed': True, 'mine': mine, 'others': [(i, t) for (i, t), o in zip(said, best[1]) if not o]}


def fine(p):
    return SHORT_S <= p['seconds'] <= LONG_S and (p['db'] is None or p['db'] >= NOISY_DB) and p['crushed'] <= CRUSHED


def worth(p):
    return p['said'] + 0.3 * p['sure'] + 0.4 * min(p['seconds'], GOOD_S) / GOOD_S + 0.2 * min(30.0, p['db'] or 25.0) / 30 - 0.1 * p['pauses']


def best_part(tries):
    """The clip of a line: (its try, the stretch, ''), the best one; of two that are nearly as good the later one. (None, None, why) without one."""
    got = [(t, p) for t in tries for p in t['parts'] if fine(p)]
    if got:
        top = max(worth(p) for _, p in got)
        by_try = {}
        for n, (t, p) in enumerate(got):
            if worth(p) >= top - NEAR_ENOUGH:
                k = (t['rec'], t['s'])
                if k not in by_try or worth(p) > worth(by_try[k][1]):
                    by_try[k] = (t, p)
        return (*list(by_try.values())[-1], '')
    parts = [p for t in tries for p in t['parts']]
    if not parts:
        return None, None, 'a word was missing, wrong or said twice in every try'
    if all(p['crushed'] > CRUSHED for p in parts):
        return None, None, 'too loud: the microphone was overloaded (hold the phone a little farther away)'
    if all(p['db'] is not None and p['db'] < NOISY_DB for p in parts):
        return None, None, 'too noisy: the room is nearly as loud as your voice'
    if max(p['seconds'] for p in parts) < SHORT_S:
        return None, None, f'too short: {max(p["seconds"] for p in parts):.1f} seconds, the voice model needs 3 (say it a little slower)'
    return None, None, 'no clean stretch of 3 to 10 seconds in it'


# ---------------------------------------------------------------- the command: a recording comes in

def new_recordings(d):
    """Recordings the user put into output/my-voice/ that nobody read yet, oldest first."""
    if not home().is_dir():
        return []
    read = {r['key'] for r in d.get('recordings', [])}
    got = sorted((p for p in home().iterdir() if p.is_file() and p.suffix.lower() in MEDIA), key=lambda p: p.stat().st_mtime)
    return [p for p in got if file_key(p) not in read]


def add(paths, print_of=None, listen=None):
    """Read recordings, together with the ones before. -> voice.json as it is now (saved)."""
    d = load()
    if print_of is None:
        session = snd.know_voices()
        if session is None:
            die('the small model that knows voices (26 MB) could not be fetched: run it again with internet. Without it nobody can tell '
                'whether the permission and the lines are one voice, so nothing is copied')

        def print_of(x):
            return snd.voice_print(x, session)
    recs = []
    for p in [*[Path(r['path']) for r in d.get('recordings', [])], *map(Path, paths)]:
        if p.is_file() and file_key(p) not in {r['key'] for r in recs}:
            print(f'-> listening to {p.name} ...', flush=True)
            recs.append(hear(p))
    known = None
    stored = home() / 'clips' / 'permission.wav'
    if d.get('permission') and stored.is_file():
        known = print_of(snd.decode(stored))
    tries, free = {}, []
    for r in recs:
        got, talk = tries_of(r, print_of)
        if known is not None and any(t.get('permits') and t.get('print') is not None and float(t['print'] @ known) < snd.SAME_VOICE - 0.1
                                     for t in got['permission']):
            die(f"{Path(r['path']).name}: another person gives their permission in it. There is one voice here already; one at a time: "
                'python run.py myvoice --forget  first')
        for i, ts in got.items():
            tries.setdefault(i, []).extend(ts)
        free += [(r, a, b) for a, b in talk]
    d = settle(d, recs, tries, free, choose(tries, known), print_of, listen)
    save_json(home() / 'voice.json', d)
    return d


def settle(d, recs, tries, free, got, print_of, listen=None):
    """The clips cut, how you talk written, what is missing named. -> voice.json's content."""
    import soundfile as sf
    by, now = {r['key']: r for r in recs}, time.strftime('%Y-%m-%d')
    table = {ln['id']: ln for ln in lines_of.load()['lines']}
    out = {'v': 1, 'recordings': [{'path': r['path'], 'key': r['key'], 'seconds': round(len(r['x']) / snd.SR)} for r in recs],
           'permission': None, 'clips': {}, 'missing': [], 'others': [], 'sample': d.get('sample'), 'yes': d.get('yes')}
    gone = {r['key'] for r in d.get('recordings', [])} - set(by)       # (its file isn't there any more: what was cut from it stays)
    out['recordings'] = [r for r in d.get('recordings', []) if r['key'] in gone] + out['recordings']
    if not got['allowed']:
        begun = tries.get('permission') or []
        out['missing'] = [{'line': 'permission', 'why': 'your permission is not in the recording' if not begun else
                           f"at {fmt_ts(begun[-1]['s'])} it was not heard clearly and completely"}]
        shutil.rmtree(home() / 'clips', ignore_errors=True)
        return out
    clips = home() / 'clips'
    clips.mkdir(parents=True, exist_ok=True)

    def cut(name, rec, a, b):
        x = snd.decode(rec['path'], snd.OUT_SR, a, b - a, rec['track'])
        f = clips / f'{name}.wav'
        sf.write(str(f), snd.fades(snd.level(x, snd.OUT_SR), snd.OUT_SR), snd.OUT_SR, subtype='PCM_16')
        return {'file': f'clips/{name}.wav', 'sha': sha(f)}
    p = got['permission']
    if p is None:
        out['permission'] = d['permission']
    else:
        rec = by[p['rec']]
        out['permission'] = {'said': ' '.join(w['w'].strip() for w in rec['words'][p['i0']:p['i1'] + 1]), 'at': p['at'], 'recording': p['rec'],
                             'date': now, **cut('permission', rec, max(0.0, p['s'] - 0.1), p['e'] + 0.2)}
    others = {}
    for i, t in got['others']:
        others.setdefault(i, []).append({'at': t['at'], 'recording': t['rec']})
    out['others'] = [{'line': i, 'tries': ts} for i, ts in others.items()]
    for i, ln in table.items():
        if i == 'permission':
            continue
        best, part, why = best_part(got['mine'][i]) if got['mine'].get(i) else (None, None, '')
        old = (d.get('clips') or {}).get(i)
        if best is not None:
            out['clips'][i] = {'text': part['text'], 'line': part['line'], 'lang': best['lang'], 'seconds': part['seconds'], 'at': part['a'], 'recording': best['rec'],
                               'tries': len(got['mine'][i]), 'db': part['db'], 'pace': part['pace'], 'who': best['who'],
                               **cut(i, by[best['rec']], part['a'], part['b'])}
        elif old and old['recording'] in gone and (home() / old['file']).is_file():
            out['clips'][i] = old
        else:
            begun = [t for t in tries.get(i, []) if not t['whole']]
            why = why or ('another voice says it' if i in others else f"at {fmt_ts(begun[-1]['s'])} only a part of it was heard" if begun else
                          'it is not in the recording')
            out['missing'].append({'line': i, 'why': why})
    exact_words(out['clips'], listen)
    for f in clips.glob('*.wav'):
        if f.stem != 'permission' and f.stem not in out['clips']:
            f.unlink()
    who = [c['who'] for c in out['clips'].values() if c.get('who') is not None] + ([p['who']] if p and p['who'] is not None else [])
    out['who'] = ('her' if 2 * sum(who) > len(who) else 'him') if who else d.get('who')
    out['talk'] = talk_of(free, got, print_of, d) or {'seconds': 0, 'words': 0}
    (home() / 'how-you-talk.md').write_text(howtalk.text(out['talk'], out['who'], now), encoding='utf-8')
    prints = [print_of(snd.decode(home() / c['file'])) for c in out['clips'].values()]
    prints = [q for q in prints if q is not None]
    if len(prints) > 1:                                 # (how alike your own clips are: what a copy is measured against)
        M = np.stack(prints) @ np.stack(prints).T
        out['own_near'] = round(float(M[np.triu_indices(len(prints), 1)].mean()), 2)
    out['key'] = key_of(out)
    if (out['yes'] or {}).get('key') != out['key']:
        out['yes'] = None                               # (new clips: another sample, another yes)
    return out


def exact_words(clips, listen=None):
    """The voice model wants exactly the words of a clip. In a whole recording the speech model leaves out a small word now and then ("na"), and a
    reader does too: where the two differ, the clip alone is heard once more, and the text that is nearer to it stays."""
    doubt = {i: c for i, c in clips.items() if c.get('line') and c['line'] != c['text']}
    if doubt:
        if listen is None:
            from .say import listen
        heard = listen([(str(home() / c['file']), c['lang']) for c in doubt.values()])
        for c in doubt.values():
            words = heard[str(home() / c['file'])]['words']
            c['text'] = max((c['line'], c['text']), key=lambda t: sum(lines_of.heard(t, words)))
    for c in clips.values():
        c.pop('line', None)


def talk_of(free, got, print_of, d):
    """How you talk, from the free answers that are your voice; what was known before when there are none now."""
    mine = [t['print'] for ts in got['mine'].values() for t in ts] + ([got['permission']['print']] if got['permission'] else [])
    if not mine:
        return d.get('talk')
    middle, parts = snd.middle(mine), []
    for r, a, b in free:
        ws = r['words'][a:b + 1]
        x = r['x'][int(ws[0]['s'] * snd.SR):int((ws[-1]['e'] + 0.2) * snd.SR)]
        q = print_of(x)
        if q is not None and float(q @ middle) >= snd.SAME_VOICE - 0.05:
            parts.append((ws, x))
    return howtalk.facts(parts) if parts else d.get('talk')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:20]


def key_of(d):
    """One name for exactly these clips and words: the yes is for them."""
    return hashlib.sha256('|'.join(f"{i}:{c['sha']}:{c['text']}" for i, c in sorted(d['clips'].items())).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- the voice for `say`

def voice(for_sample=False):
    """(the user's own voice for `say`, '') or (None, why it can't be used). for_sample: before the yes (only the sample asks this)."""
    d = load()
    if not d.get('clips'):
        return None, 'there is no voice of your own yet (docs/your-voice.md: 11 lines to read, once)'
    if not d.get('permission'):
        return None, 'your permission (line 0) is missing'
    for i, c in {**d['clips'], 'permission': d['permission']}.items():
        f = home() / c['file']
        if not f.is_file() or sha(f) != c['sha']:       # (another sound put in its place would be another person's voice)
            return None, f'{f.name} is not the clip EditKaro cut from your recording: read the recording again (python run.py myvoice "<recording>")'
    if not for_sample and (d.get('yes') or {}).get('key') != d.get('key'):
        return None, 'it waits for your yes: listen to the sample (python run.py myvoice --sample), then python run.py myvoice --thats-me'
    return {'who': 'mine', 'clips': {i: {**c, 'file': str(home() / c['file'])} for i, c in d['clips'].items()}, 'own_near': d.get('own_near'), 'key': d['key']}, ''


def made(paths):
    """Every file with your voice in it that EditKaro wrote is noted, so that --forget finds it (`say` calls this)."""
    f = home() / 'made.json'
    have = load_json(f, []) or []
    new = {str(Path(p).resolve()): sha(p) for p in paths if Path(p).is_file()}
    save_json(f, [m for m in have if m['file'] not in new] + [{'file': k, 'sha': v} for k, v in new.items()])


def sample(speak=None):
    """Three sentences in three feelings, in a voice that waits for its yes. -> the sound file, or None."""
    from . import say
    v, why = voice(for_sample=True)
    if v is None:
        print(f'-> no sample: {why}')
        return None
    why = voicemodel.why_not()
    if why and speak is None:
        print(f'-> no sample: {why}')
        return None
    langs = [c['lang'] for c in v['clips'].values()]
    lang = 'en' if langs.count('en') * 2 > len(langs) else 'hi'
    want, left = [], [i for i in v['clips']]
    for k, s in enumerate(lines_of.load()['sample']):   # (its own feeling, else another one that is there: each clip is heard once)
        feeling = s['feeling'] if s['feeling'] in left else (left[0] if left else next(iter(v['clips'])))
        left = [i for i in left if i != feeling]
        want.append({'name': f'{k + 1}-{feeling}', 'feeling': feeling, 'lang': lang, 'text': s['english' if lang == 'en' else 'hindi']})
    out = home() / 'sample'
    shutil.rmtree(out, ignore_errors=True)
    got = (speak or say.speak)(want, out, v)
    if not got:
        return None
    f = say.join([g['file'] for g in got], out / 'sample.wav')
    d = load()
    d['sample'] = {'file': 'sample/sample.wav', 'key': d['key'], 'date': time.strftime('%Y-%m-%d')}
    save_json(home() / 'voice.json', d)
    print(f'\n-> your sample (three sentences you never said): {f}\n'
          '   Is that you? yes: python run.py myvoice --thats-me      no: record the lines again in a quieter room, or read your scripts yourself')
    return f


def thats_me():
    """The user's own yes to the sample."""
    d = load()
    if not d.get('clips'):
        die('there is no voice here yet: docs/your-voice.md')
    s = d.get('sample') or {}
    if s.get('key') != d['key'] or not (home() / s.get('file', '')).is_file():
        die('listen to a sample of this voice first: python run.py myvoice --sample')
    d['yes'] = {'key': d['key'], 'date': time.strftime('%Y-%m-%d')}
    save_json(home() / 'voice.json', d)
    print('-> your voice is ready. EditKaro uses it when you ask for a spoken script; "python run.py myvoice --forget" takes it back at any time')


# ---------------------------------------------------------------- taking it back

def to_forget():
    """(files made with the voice that lie elsewhere, files that changed since and stay)."""
    base, away, stay = home().resolve(), [], []
    for m in load_json(home() / 'made.json', []) or []:
        f = Path(m['file'])
        if f.is_file() and not within(f.resolve(), base):
            (away if f.suffix.lower() in MEDIA and sha(f) == m['sha'] else stay).append(f)
    return away, stay


def forget(yes=False):
    """The voice and everything made from it is deleted; without yes only told. -> True when it is gone."""
    base = home()
    here = [p for p in base.rglob('*') if p.is_file()] if base.is_dir() else []
    if not here:
        print('-> there is no voice of yours here: nothing to forget')
        return True
    away, stay = to_forget()
    elsewhere = [r['path'] for r in load().get('recordings', []) if Path(r['path']).is_file() and not within(Path(r['path']).resolve(), base.resolve())]
    mine = [p for p in here if p.parent == base and p.suffix.lower() in MEDIA]
    print(f'-> this {"is deleted" if yes else "would be deleted"}:')
    print(f'   {base} ({len(here)} files, {sum(p.stat().st_size for p in here) / 1e6:.1f} MB): the clips of your voice, the sample, how you talk'
          + (f', and your recording ({", ".join(p.name for p in mine)})' if mine else ''))
    for f in away:
        print(f'   {f}')
    for f in stay:
        print(f'   stays, it was changed after EditKaro made it: {f}')
    for f in elsewhere:
        print(f'   stays, it is your own recording: {f}')
    if not yes:
        print('-> nothing is deleted yet. Delete it: python run.py myvoice --forget --yes')
        return False
    for f in away:
        f.unlink(missing_ok=True)
        folder = f.parent
        if folder.is_dir() and not any(p for p in folder.iterdir() if p.name != 'said.json'):
            (folder / 'said.json').unlink(missing_ok=True)
            folder.rmdir()
    shutil.rmtree(base)
    print('-> your voice is forgotten. A video you saved or uploaded with it is not touched: delete that yourself')
    return True


# ---------------------------------------------------------------- what is said about it

def show(d):
    """What was found, in plain words, and what to record again."""
    table = {ln['id']: ln for ln in lines_of.load()['lines']}
    names = {r['key']: Path(r['path']).name for r in d.get('recordings', [])}
    several = len(names) > 1

    def when(c):
        return f"at {fmt_ts(c['at'])}" + (f" in {names.get(c['recording'], 'an earlier recording')}" if several else '')
    if d.get('permission'):
        print(f"   your permission: {when(d['permission'])}")
    for i, c in d.get('clips', {}).items():
        note = '' if c['db'] is None or c['db'] >= QUIET_DB else ', a little noisy: it works, a quieter room is better'
        print(f"   {table[i]['n']:>2} {table[i]['feeling']}: {when(c)}, {c['seconds']:.1f} s" + (f", the best of {c['tries']} tries" if c['tries'] > 1 else '') + note)
    for o in d.get('others', []):
        print(f"   ! line {table[o['line']]['n']} {', '.join(when(t) for t in o['tries'])}: another voice than the one that gave the permission. Left out")
    lang = 'english' if [c['lang'] for c in d.get('clips', {}).values()].count('en') * 2 > len(d.get('clips', {})) else 'hinglish'
    who = 1 if d.get('who') == 'her' else 0
    gone = d.get('missing', [])
    if len(gone) > 5:                                   # (nearly the whole page: the page says it better)
        print(f"   ! not usable: {', '.join(str(table[m['line']]['n']) + ' ' + table[m['line']]['feeling'] + ' (' + m['why'] + ')' for m in gone)}")
        return print('   The lines to read: docs/your-voice.md, or  python run.py myvoice --lines')
    for m in gone:
        ln = table[m['line']]
        print(f"   ! line {ln['n']} ({ln['feeling']}): {m['why']}. Record it again ({ln['how']}):\n        \"{lines_of.as_said(ln[lang], who)}\"")
    if gone:
        print('   Only these lines: one new recording with them is enough, EditKaro keeps the rest.')


def next_step(d):
    if not d.get('permission'):
        return ('no copy without it: say line 0 yourself, then  python run.py myvoice "<recording>"' if d.get('recordings') else
                'your voice: read the 11 lines of docs/your-voice.md into your phone, put the file into output/my-voice/, then  python run.py myvoice')
    if not d.get('clips'):
        return 'no line could be used: see above'
    why = voicemodel.why_not()
    if (d.get('yes') or {}).get('key') == d['key']:
        return why or 'your voice is ready: python run.py say <lines.json>'
    if why:
        return why
    if (d.get('sample') or {}).get('key') == d['key']:
        return f"listen to {home() / d['sample']['file']} and say yes: python run.py myvoice --thats-me"
    return 'hear a sample: python run.py myvoice --sample'


def print_lines(english=False):
    d = lines_of.load()
    for ln in d['lines']:
        print(f"{ln['n']:>2}  {ln['feeling']} ({ln['how']})\n    " + (ln['english'] if english else
              lines_of.as_said(ln['hinglish'], 0) + (f"\n    a woman: {lines_of.as_said(ln['hinglish'], 1)}" if '{' in ln['hinglish'] else '')))
    print('\nThen freely, about two minutes together, not read:')
    for q in d['questions']:
        print(f"    {q['english' if english else 'hinglish']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('recording', nargs='*', help='your recording (sound or video, one take, mistakes and all)')
    ap.add_argument('--sample', action='store_true', help='speak the sample again')
    ap.add_argument('--no-sample', action='store_true', help='only find the lines, no sample')
    ap.add_argument('--thats-me', action='store_true', help='your yes to the sample')
    ap.add_argument('--forget', action='store_true', help='delete your voice and everything made from it (says what first)')
    ap.add_argument('--yes', action='store_true', help='with --forget: really delete it')
    ap.add_argument('--get-model', action='store_true', help='the voice model: size and licence')
    ap.add_argument('--agree', action='store_true', help='with --get-model: your yes, it is fetched')
    ap.add_argument('--lines', action='store_true', help='print the lines to read')
    ap.add_argument('--english', action='store_true', help='with --lines: the English ones')
    a = ap.parse_args()
    if a.lines:
        return print_lines(a.english)
    if a.get_model:
        sys.exit(0 if voicemodel.get(a.agree) or not a.agree else 1)
    if a.forget:
        return forget(a.yes)
    if a.thats_me:
        return thats_me()
    if a.sample:
        sys.exit(0 if sample() else 1)
    for p in a.recording:
        if not Path(p).is_file():
            die(f'not found: {p}')
        if Path(p).suffix.lower() not in MEDIA:
            die(f'{Path(p).name} is no sound or video file')
    paths = a.recording or new_recordings(load())
    d = add(paths) if paths else load()
    if not d.get('recordings'):
        return print(f'-> {next_step(d)}')
    n = len(lines_of.load()['lines']) - 1
    print(f"-> {len(d['clips'])} of {n} feelings found")
    show(d)
    if d.get('talk'):
        t = d['talk']
        print(f"-> how you talk: {home() / 'how-you-talk.md'}" + ('' if 'pace' in t else f" (too little free talk: {t.get('seconds', 0)} s; the three questions after the lines)"))
    if paths and d['clips'] and not a.no_sample and not voicemodel.why_not():
        # (a program of its own: what heard your recording still holds a part of the card, and the voice model needs all of it)
        if subprocess.run([sys.executable, '-X', 'utf8', '-m', 'editkaro.myvoice', '--sample'], cwd=common.ROOT).returncode == 0:
            return
    print(f'next: {next_step(load())}')


if __name__ == '__main__':
    main()
