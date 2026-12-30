"""EK-047: written lines become a spoken voice: your own (`myvoice`) or the ready voice "Jahnavi". One checked sound file for each line.

    python run.py say <lines.json>              every line of the file; the sounds go into said/ next to it
    python run.py say --text "..." --feeling excited      one line
    options: --voice mine|jahnavi   (without it: your own once you said yes to it, else Jahnavi)
             --out <folder>   --takes 4   --script (no voice: only the page to read it yourself)

    lines.json: [{"name": "opening", "feeling": "curious", "text": "कभी सोचा है ...", "show": "Kabhi socha hai ..."}, ...]
        text     as it is spoken: Hindi in Devanagari (English words in it too: "वीडियो"), an English line in English letters
        feeling  one of docs/your-voice.md (normal, excited, explaining, joking, surprised, serious, annoyed, proud, curious, inviting)
        show     the same line for reading (optional)

Every line is spoken four times; the speech model (it doesn't know the text) hears each try, and the voice model of whotalks.py says how
near it is to the real voice. The try that says what is written, in the nearest voice, stays. When none is right, four more; a line that is
still not right is named, never passed off as good. Then: trimmed, a little quicker where the copy drags, the tone moved gently toward your
own microphone, all lines equally loud. 48 kHz, one channel. said.json next to them says what was heard.

No NVIDIA card, or no voice model: nothing is made up. A page with the lines is written instead (read-it-yourself.md): your own reading is
the best voice anyway.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from . import card as hw, common, gpu, saidlines, voicemodel, voicesound as snd
from .common import die, has_devanagari, load_json, safe_name, save_json

READY = 'Jahnavi'                   # the one ready voice (the owner's choice, 28 Dec 2026)
TAKES = 4
ROUNDS = 2                          # four more tries for a line none of the first four got right
RIGHT = 0.9                         # this share of the words has to be heard for a line to count as said
SAME_WORDS = 0.05                   # two tries this close in what is heard: the nearer voice decides
GAP_S = 1.2                         # a hole longer than this inside a line: something went wrong there
HEARS = 'large-v3-turbo'


def lines_from(path):
    got = load_json(path)
    if isinstance(got, dict):
        got = got.get('lines')
    if not isinstance(got, list) or not got:
        die(f'{Path(path).name} holds no lines: [{{"name": "opening", "feeling": "normal", "text": "..."}}, ...]')
    return got


def checked(lines):
    """The lines with a name, a feeling and a language each, or an error that says what to change."""
    known = [ln['id'] for ln in saidlines.load()['lines'] if ln['id'] != 'permission']
    out, names = [], set()
    for k, ln in enumerate(lines, 1):
        text = ' '.join(str(ln.get('text') or '').split())
        if not text:
            die(f'line {k} has no "text"')
        feeling = ln.get('feeling') or 'normal'
        if feeling not in known:
            die(f'line {k}: the feeling "{feeling}" is not one of: {", ".join(known)}')
        lang = ln.get('lang') or ('hi' if has_devanagari(text) else 'en')
        if lang not in ('hi', 'en'):
            die(f'line {k}: "lang" is hi or en')
        if lang == 'hi' and not has_devanagari(text):
            die(f'line {k}: write a Hindi line in Devanagari, the voice model reads that ("Dekho" -> "देखो"); "show" is for the other spelling')
        name = safe_name(str(ln.get('name') or f'{k:02d}'))
        if name.lower() in names:
            die(f'two lines are called "{name}"')
        names.add(name.lower())
        out.append({**ln, 'name': name, 'feeling': feeling, 'text': text, 'lang': lang})
    return out


# ---------------------------------------------------------------- which voice

def pick_voice(want=None):
    """The voice that speaks: want 'mine', 'jahnavi' or None (your own when it is there and you said yes, else Jahnavi). -> (voice, one line
    about it); stops with the reason when you asked for your own and it can't be used."""
    from . import myvoice
    ready = {'who': 'jahnavi', 'clips': {}, 'own_near': None}
    want = (want or '').strip().lower()
    if want == READY.lower():
        return ready, f'the voice: {READY}'
    if want not in ('', 'mine', 'my', 'own'):
        die(f'there are two voices: "mine" (your own) and "{READY.lower()}"')
    mine, why = myvoice.voice()
    if mine:
        return mine, 'the voice: your own'
    if want:
        die(f'your own voice: {why}')
    return ready, f'the voice: {READY} (your own: {why})'


def clip_for(feeling, clips):
    """The clip that shows the voice model this feeling: its own, else a neighbour's, else the normal one."""
    near = {'excited': ('surprised', 'proud', 'inviting'), 'surprised': ('excited', 'curious'), 'joking': ('normal', 'annoyed'), 'annoyed': ('joking', 'serious'),
            'serious': ('explaining', 'normal'), 'proud': ('serious', 'excited'), 'curious': ('normal', 'surprised'), 'inviting': ('normal', 'excited'),
            'explaining': ('normal', 'serious'), 'normal': ('explaining', 'inviting', 'curious')}
    for f in (feeling, *near.get(feeling, ()), 'normal'):
        if f in clips:
            return f
    return next(iter(clips))


# ---------------------------------------------------------------- the model speaks, the speech model hears

def tries(lines, voice, out, seed, takes=TAKES, quiet=False):
    """The voice model says every line `takes` times (in its own Python, so its memory is free again afterwards).
    -> ({name: {'spoken', 'takes', 'seconds'}}, {'loaded', 'card_mb', 'peak_mb' ...}). RuntimeError with the reason when it can't."""
    at = voicemodel.places()
    if voice['who'] == 'jahnavi':
        voices, of = {READY: {'named': READY}}, {ln['name']: READY for ln in lines}
    else:
        of = {ln['name']: clip_for(ln['feeling'], voice['clips']) for ln in lines}
        voices = {f: {'clip': str(c['file']), 'text': c['text'], 'lang': c['lang']} for f, c in voice['clips'].items() if f in of.values()}
    out.mkdir(parents=True, exist_ok=True)
    job = out / f'job-{seed}.json'
    todo = sorted(lines, key=lambda ln: of[ln['name']])         # (one voice after the other)
    save_json(job, {**voicemodel.as_json(), 'out': str(out), 'takes': takes, 'seed': seed, 'voices': voices,
                    'lines': [{'name': ln['name'], 'voice': of[ln['name']], 'text': ln['text'], 'lang': ln['lang']} for ln in todo]})
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
    # -I -B: nothing of EditKaro's own packages gets in, and not a file is written into the model's folders
    p = subprocess.Popen([str(at['python']), '-I', '-B', '-X', 'utf8', str(Path(__file__).with_name('voiceworker.py')), str(job)], env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE if quiet else subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    got, about, last = {}, {}, []
    for ln in p.stdout:
        if not ln.startswith('@'):
            last = [*last, ln.rstrip()][-8:]
            continue
        fact = json.loads(ln[1:])
        if 'line' in fact:
            got[fact['line']] = fact
            if not quiet:
                print(f"   {len(got)}/{len(lines)} {fact['line']}: {len(fact['takes'])} tries in {fact['seconds']:.0f} s", flush=True)
        else:
            about.update(fact)
    if p.wait() or about.get('error') or len(got) < len(lines):
        raise RuntimeError(about.get('error') or ' '.join(last[-3:]) or 'the voice model stopped')
    hw.used('made-voice', True)
    return got, about


def listen(files):
    """What the speech model hears in each file, without knowing the text: {file: {'words', 'gap', 'text'}}. On the card, else the processor."""
    from faster_whisper import WhisperModel

    from .models import model_path
    out = {}
    for device, kind in (('cuda', 'int8_float16'), ('cpu', 'int8')) if gpu.pick_device() == 'cuda' else (('cpu', 'int8'),):
        try:
            if device == 'cuda':
                gpu.enable_nvidia_libs()
            m = WhisperModel(model_path(HEARS), device=device, compute_type=kind)
            for f, lang in files:
                seg, _ = m.transcribe(snd.decode(f), language=lang, beam_size=5, condition_on_previous_text=False, word_timestamps=True)
                words = [w for s in seg for w in s.words or []]
                out[f] = {'words': [w.word.strip() for w in words], 'text': ' '.join(w.word.strip() for w in words),
                          'gap': max((b.start - a.end for a, b in zip(words, words[1:])), default=0.0)}
            hw.used('speech', device == 'cuda')
            return out
        except RuntimeError as e:
            if device == 'cpu':
                raise
            print(f'   ! the speech model could not use the card ({" ".join(str(e).split())[:120]}): the processor does it', flush=True)
    return out


def measure(takes, spoken, hears, print_of, middle):
    """One line's tries with what counts: how much of the text is heard, how near the voice is, does it end, is there a hole."""
    out = []
    for t in takes:
        h = hears.get(t['file']) or {'words': [], 'gap': 0.0, 'text': ''}
        right, letters = saidlines.heard(spoken, h['words'])
        q = print_of(t['file'])
        out.append({**t, 'heard': h['text'], 'right': right, 'letters': letters, 'gap': round(h['gap'], 2),
                    'near': round(float(q @ middle), 2) if q is not None and middle is not None else None})
    return out


def choose(tries):
    """The try that stays: the one that says what is written; of those that are equally right, the nearest voice."""
    def sound(t):                                       # (what went wrong costs more than a word)
        return t['right'] + 0.3 * t['letters'] - (0.3 if not t['ended'] else 0) - (0.2 if t['gap'] > GAP_S else 0)
    top = max(sound(t) for t in tries)
    return max((t for t in tries if sound(t) >= top - SAME_WORDS), key=lambda t: (t['near'] if t['near'] is not None else 0.0, sound(t)))


def good(t):
    return t['right'] >= RIGHT and t['ended'] and t['gap'] <= GAP_S and (t['near'] is None or t['near'] >= snd.SAME_VOICE - 0.1)


def why_not_good(t):
    return ', '.join(w for w, bad in (
        (f"only {t['right'] * 100:.0f} of 100 words are heard as written", t['right'] < RIGHT), ('it did not end by itself', not t['ended']),
        (f"a hole of {t['gap']:.1f} s in it", t['gap'] > GAP_S),
        ('it does not sound like the voice', t['near'] is not None and t['near'] < snd.SAME_VOICE - 0.1)) if bad)


# ---------------------------------------------------------------- all of it

def speak(lines, out, voice, takes=TAKES, rounds=ROUNDS, quiet=False):
    """Every line as a checked sound file in `out`. -> [{'name', 'file', 'seconds', 'heard', 'right', 'near', 'ok', 'why' ...}], or [] when
    it can't be done here (said why)."""
    import soundfile as sf
    lines, out = checked(lines), Path(out)
    why = voicemodel.why_not() or voicemodel.busy()
    if why:
        print(f'-> not spoken: {why}')
        return []
    session = snd.know_voices(card=False)

    def print_of(f):
        return snd.voice_print(snd.decode(f), session) if session is not None else None
    real = [print_of(c['file']) for c in voice['clips'].values()]
    middle = snd.middle([p for p in real if p is not None]) if any(p is not None for p in real) else None
    t0, todo, found, spoken, about = time.time(), lines, {ln['name']: [] for ln in lines}, {}, {}
    from . import myvoice
    # your own voice never leaves output/my-voice/, not even for a minute: --forget finds the tries of a run that was stopped, too
    work = Path(tempfile.mkdtemp(prefix='say-', dir=myvoice.home() if voice['who'] == 'mine' and myvoice.home().is_dir() else None))
    try:
        for r in range(rounds):
            print(f"-> {len(todo)} line{'s' if len(todo) > 1 else ''}, {takes} tries each{' (again: no try was right)' if r else ''} ...", flush=True)
            try:
                got, about = tries(todo, voice, work, 1 + 100 * r, takes, quiet)
            except RuntimeError as e:
                if r == 0:
                    print(f'-> not spoken: the voice model stopped ({e})')
                    return []
                break                                   # (the first round's best stays)
            files = [(t['file'], ln['lang']) for ln in todo for t in got[ln['name']]['takes']]
            hears = listen(files)
            if middle is None:                          # (a ready voice: measured against its own middle)
                own = [p for p in (print_of(f) for f, _ in files) if p is not None]
                middle = snd.middle(own) if own else None
            for ln in todo:
                spoken[ln['name']] = got[ln['name']]['spoken']
                found[ln['name']] += measure(got[ln['name']]['takes'], got[ln['name']]['spoken'], hears, print_of, middle)
            todo = [ln for ln in todo if not good(choose(found[ln['name']]))]
            if not todo:
                break
        chosen = {n: choose(ts) for n, ts in found.items()}
        ready = finish({ln['name']: (chosen[ln['name']], spoken[ln['name']], ln) for ln in lines}, voice)
        out.mkdir(parents=True, exist_ok=True)
        rows = []
        for ln in lines:
            t, f = chosen[ln['name']], out / f'{ln["name"]}.wav'
            sf.write(str(f), ready[ln['name']], snd.OUT_SR, subtype='PCM_16')
            rows.append({'name': ln['name'], 'file': str(f), 'seconds': round(len(ready[ln['name']]) / snd.OUT_SR, 2), 'feeling': ln['feeling'],
                         'clip': clip_for(ln['feeling'], voice['clips']) if voice['clips'] else None, 'text': ln['text'], 'heard': t['heard'],
                         'right': t['right'], 'near': t['near'], 'tries': len(found[ln['name']]), 'ok': good(t), 'why': why_not_good(t)})
    finally:
        shutil.rmtree(work, ignore_errors=True)
    save_json(out / 'said.json', {'voice': voice['who'], 'made': voicemodel.fingerprint(), 'date': time.strftime('%Y-%m-%d'), 'seconds': round(time.time() - t0),
                                  'peak_mb': about.get('held_mb'), 'lines': rows})
    if voice['who'] == 'mine':
        myvoice.made([r['file'] for r in rows])
    if not quiet:
        tell(rows, voice, time.time() - t0)
    return rows


def finish(chosen, voice):
    """{name: the sound, ready}: quicker where it drags, the tone toward the user's own clips, equally loud."""
    got = {}
    for name, (t, spoken, ln) in chosen.items():
        q = 1.0
        if voice['clips']:
            x = snd.decode(t['file'])
            q = snd.faster_by(len(spoken.split()), snd.talk_seconds(x), voice['clips'][clip_for(ln['feeling'], voice['clips'])].get('pace'))
        got[name] = snd.trim(snd.quicker(t['file'], q), snd.OUT_SR)
    if voice['clips'] and sum(len(x) for x in got.values()) > 6 * snd.OUT_SR:
        real = np.concatenate([snd.decode(c['file'], snd.OUT_SR) for c in voice['clips'].values()])
        ir = snd.tone(np.concatenate(list(got.values())), real)
        got = {k: snd.filtered(x, ir) for k, x in got.items()}
    return {k: snd.fades(snd.level(x, snd.OUT_SR), snd.OUT_SR) for k, x in got.items()}


def join(files, to, gap=0.6):
    """Several sounds one after the other in one file."""
    import soundfile as sf
    quiet = np.zeros(int(gap * snd.OUT_SR), np.float32)
    xs = [y for f in files for y in (snd.decode(f, snd.OUT_SR), quiet)][:-1]
    sf.write(str(to), np.concatenate(xs), snd.OUT_SR, subtype='PCM_16')
    return Path(to)


def tell(rows, voice, seconds):
    for r in rows:
        near = '' if r['near'] is None else f", voice {r['near']:.2f}" + (f" (your own clips among each other: {voice['own_near']:.2f})" if voice.get('own_near') else '')
        print(f"   {r['name']} ({r['seconds']:.1f} s): {r['right'] * 100:.0f} of 100 words heard as written{near}" + ('' if r['ok'] else f"\n     ! {r['why']}: listen to it"))
        if r['right'] < 1:
            print(f"     heard: {r['heard']}")
    bad = sum(not r['ok'] for r in rows)
    print(f"-> {len(rows)} line{'s' if len(rows) > 1 else ''} in {seconds:.0f} s: {Path(rows[0]['file']).parent}" + (f' ({bad} to listen to first)' if bad else ''))
    print('   A voice made by a computer: its makers ask that listeners are told. One line in the description is enough.')


# ---------------------------------------------------------------- the page to read it yourself

def script(lines, to):
    """The lines as a page to read aloud: always possible, and the best voice."""
    how = {ln['id']: ln for ln in saidlines.load()['lines']}
    out = ['# Read it yourself', '', 'Your own reading is the best voice for your video. A quiet room, the phone a hand\'s width away, one take; when a line goes wrong,',
           'say it again: EditKaro takes the last good one.', '']
    for k, ln in enumerate(checked(lines), 1):
        out += [f"**{k}. {how[ln['feeling']]['feeling']}** ({how[ln['feeling']]['how']})", '', f"> {ln.get('show') or ln['text']}", '']
    out += ['Then give EditKaro the recording.', '']
    to = Path(to)
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_text('\n'.join(out), encoding='utf-8')
    return to


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lines', nargs='?', help='lines.json')
    ap.add_argument('--text', help='one line, instead of a file')
    ap.add_argument('--feeling', default='normal')
    ap.add_argument('--voice', help='mine or jahnavi')
    ap.add_argument('--out', help='the folder for the sounds')
    ap.add_argument('--takes', type=int, default=TAKES)
    ap.add_argument('--script', action='store_true', help='only write the page to read the lines yourself')
    a = ap.parse_args()
    if not a.lines and not a.text:
        ap.error('a lines.json, or --text "..."')
    if a.lines and not Path(a.lines).is_file():
        die(f'not found: {a.lines}')
    lines = checked([{'name': 'line', 'text': a.text, 'feeling': a.feeling}] if a.text else lines_from(a.lines))
    out = Path(a.out) if a.out else Path(a.lines).resolve().parent / 'said' if a.lines else common.OUTPUT / 'said'
    page = out / 'read-it-yourself.md'
    if a.script:
        return print(f'-> {script(lines, page)}')
    why = voicemodel.why_not()
    if why:
        print(f'-> {why}.\n   The lines to read: {script(lines, page)}')
        sys.exit(1)
    voice, about = pick_voice(a.voice)
    print(f'-> {about}')
    rows = speak(lines, out, voice, max(1, min(8, a.takes)))
    sys.exit(0 if rows else 1)


if __name__ == '__main__':
    main()
