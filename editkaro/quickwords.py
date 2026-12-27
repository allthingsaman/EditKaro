"""EK-034 The quick listen to a whole stream: good enough to choose the best parts, never used for the video itself.

`transcribe.py` hears every piece of speech on its own, with a large model: right for a recording whose every word is needed, but it
takes 1 h 44 min for a stream of 2 h 34 min, of which 20 minutes reach the video. Here a model of half the size hears the speech in
full windows, several at once on the card. Its words carry `"quick": true` in transcript/heard.json; `takes`, `cut` and the captions
refuse them, and the chosen scenes are heard again the careful way (`careful`) before anything is made from them.
"""
import numpy as np

QUICK_MODEL = 'abhayhadez/anchor-hinglish-apex-ct2'      # 0.8 GB, Apache 2.0: Oriserve's Apex, turbo size, English letters
WINDOW_S = 28.0               # speech is joined to windows of at most this (the model always hears 30 s, full or empty)
PAUSE_S = 3.0                 # ... over a pause of at most this
SR = 16000


def speech(audio, most=12.0):
    """[(a, b)] seconds: where somebody speaks, a long speech split at its pauses."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    return [(r['start'] / SR, r['end'] / SR) for r in get_speech_timestamps(
        audio, VadOptions(min_silence_duration_ms=300, speech_pad_ms=150, max_speech_duration_s=most))]


def windows(regions, most=WINDOW_S, pause=PAUSE_S):
    """Pieces of speech joined to windows of at most `most` seconds, over pauses of at most `pause`."""
    out = []
    for a, b in regions:
        if out and b - out[-1][0] <= most and a - out[-1][1] <= pause:
            out[-1][1] = b
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def decode(model, audio, clips, beam=5, batch=1, progress=None):
    """The words of these windows, `batch` at once. Times are the audio's."""
    from .transcribe import HINGLISH_PROMPT, _word, is_nan
    out = []
    if batch > 1:
        from faster_whisper import BatchedInferencePipeline
        if not clips:
            return []
        segs, _ = BatchedInferencePipeline(model=model).transcribe(
            audio, language='hi', beam_size=beam, batch_size=batch, word_timestamps=True, hotwords=HINGLISH_PROMPT,
            clip_timestamps=[{'start': a, 'end': b} for a, b in clips])
        for seg in segs:
            out += [_word(w) for w in seg.words or [] if w.word.strip() and not is_nan(w.word)]
            if progress:
                progress(seg.end)
        return sorted(out, key=lambda w: w['s'])
    for a, b in clips:
        segs, _ = model.transcribe(audio[int(a * SR):int(b * SR)], language='hi', beam_size=beam, word_timestamps=True,
                                   condition_on_previous_text=False, hotwords=HINGLISH_PROMPT)
        out += [{**_word(w), 's': round(a + w.start, 3), 'e': round(a + w.end, 3)}
                for seg in segs for w in (seg.words or []) if w.word.strip() and not is_nan(w.word)]
        if progress:
            progress(b)
    return out


# ---------------------------------------------------------------- the first listen: the whole stream

WAY = 'windows'               # how the quick model hears: chosen by measuring (docs/research.md, "The words of a long stream")
BEAM, BATCH = 5, 1
HINDI_IN_A_GAME = 0.08        # this much Hindi in what is spoken, and a stream is heard as Hinglish (a game that talks English: 23 % measured)
AGAIN_S = 1.6                 # speech at least this long without a word: that piece is heard once more, on its own
UNHEARD_S = 1.0               # speech at least this long without a word is told to the helpers: "(speech, unclear)"
PAD_S, HEAR_S = 8.0, 10.0     # the careful listen takes a scene and 8 s around it, and hears 10 (its edge is never a cut word)
NEXT_S = 30.0                 # two scenes nearer than this are heard together
SPEED = {'quick': 0.24, 'careful': 0.70}               # seconds a second of stream on a 4 GB card


def heard(pdir):
    from .common import load_json
    return load_json(_note(pdir), {}) or {}


def _note(pdir):
    from pathlib import Path
    return Path(pdir) / 'transcript' / 'heard.json'


def spoken(pdir):
    """The language of a stream, when the guess would be misled: a game that talks English for an hour made a Hindi stream "English", and
    everything he said came out translated. So a little Hindi in the sound is enough here, listened for at eight places. -> 'hinglish', or
    None: the guess decides as always (settings "language" is stronger)."""
    from pathlib import Path
    from .common import load_json, settings
    from . import transcribe as tr
    if str(settings().get('language') or 'auto').lower() != 'auto':
        return None
    try:
        audio = tr.sound_to_hear(Path(pdir), load_json(Path(pdir) / 'project.json', {}) or {})
        if not isinstance(audio, np.ndarray):
            import soundfile as sf
            audio = sf.read(str(audio), dtype='float32')[0]
        probs = dict(tr.detect_language(audio, places=8))
    except Exception as e:
        print(f'   (the language is guessed as always: {type(e).__name__}: {e})', flush=True)
        return None
    hindi = sum(probs.get(k, 0.0) for k in tr.HINDI_LIKE)
    if hindi < HINDI_IN_A_GAME:
        return None
    if hindi < 0.5:
        print(f'   Hindi in {hindi:.0%} of what is spoken, the rest is the game\'s English: heard as Hinglish (you speak only English? --lang en)', flush=True)
    return tr.HINGLISH


def wanted(lang=None):
    """Are the two listens used here? settings "stream_words": "auto" (on an NVIDIA card), "two-pass" or "careful" (as before)."""
    from .common import settings
    from .gpu import pick_device
    want = str(settings().get('stream_words', 'auto') or 'auto')
    return want != 'careful' and pick_device() == 'cuda'


def again(regions, words, least=AGAIN_S, most=12.0):
    """The pieces to hear once more: in a long window the model sometimes jumps over a sentence, mostly one in the other language
    (a game's English line between two Hindi ones). Alone it hears it. Neighbours are one piece."""
    out = []
    for a, b in unheard(regions, words):
        if b - a < least:
            continue
        if out and a - out[-1][1] <= 0.6 and b - out[-1][0] <= most:
            out[-1][1] = b
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def unheard(regions, words):
    """[(a, b)]: somebody speaks for UNHEARD_S or longer and no word is written down."""
    out, ws, k = [], sorted((w['s'], w['e']) for w in words), 0
    for a, b in regions:
        while k and ws[k - 1][1] > a:
            k -= 1
        at, j = a, k
        while j < len(ws) and ws[j][0] < b:
            if ws[j][0] - at >= UNHEARD_S:
                out.append((round(at, 1), round(ws[j][0], 1)))
            at = max(at, ws[j][1])
            j += 1
        k = j
        if b - at >= UNHEARD_S:
            out.append((round(at, 1), round(b, 1)))
    return out


def model_at():
    """The quick model's folder, with EditKaro's other models; fetched the first time (0.8 GB)."""
    from .common import CACHE
    from .models import model_path
    folder = CACHE / 'models' / QUICK_MODEL.split('/')[1]
    if not (folder / 'model.bin').exists():
        print('-> the first time: the model for the quick listen is fetched (0.8 GB, once) ...', flush=True)
    return model_path(QUICK_MODEL, folder=folder)


def listen(audio, progress=None):
    """The quick words of the whole sound, piece by piece of twenty minutes (memory). -> (words, the places with speech)"""
    from faster_whisper import WhisperModel
    from . import gpu
    from .transcribe import clean_words, join_pieces, split_points
    gpu.enable_nvidia_libs()
    model = WhisperModel(model_at(), device='cuda', compute_type='int8_float16')
    words, regions = [], []
    for a, b in split_points(audio):
        piece, off = audio[a:b], a / SR
        some = speech(piece)
        clips = windows(some)
        got = decode(model, piece, clips, BEAM, BATCH, (lambda t: progress(off + t)) if progress else None)
        for x, y in again(some, got):
            more = decode(model, piece, [(max(0.0, x - 0.2), y + 0.2)], BEAM, 1)
            got += [w for w in more if x <= (w['s'] + w['e']) / 2 < y]
        got.sort(key=lambda w: w['s'])
        words = join_pieces(words, [{**w, 's': round(w['s'] + off, 3), 'e': round(w['e'] + off, 3)} for w in got])
        regions += [(x + off, y + off) for x, y in some]
    return clean_words(words), regions


def run(pdir, lang=None, quiet=False):
    """The first listen to a whole stream. -> True when its words are there, False: the careful way is needed (another language,
    no card, a failure)."""
    import time
    from pathlib import Path
    from .common import load_json, save_json, settings, update_project
    from . import transcribe as tr
    pdir = Path(pdir)
    if (pdir / 'transcript' / 'words.json').exists():
        return True
    project = load_json(pdir / 'project.json', {}) or {}
    import soundfile as sf
    audio = tr.sound_to_hear(pdir, project)
    if not isinstance(audio, np.ndarray):
        audio = sf.read(str(audio), dtype='float32')[0]
    try:
        lang = tr.language_for(lang or settings()['language'], audio)[0]
        if not tr.is_hindi(lang):
            return False
        t0, last = time.time(), [time.time()]
        if not quiet:
            print('-> a quick listen to the whole stream, for choosing its best parts (the chosen parts are heard again, carefully, later) ...', flush=True)

        def progress(t):
            if not quiet and time.time() - last[0] > 20:
                last[0] = time.time()
                print(f'   {t / (len(audio) / SR):5.0%}', flush=True)
        words, regions = listen(audio, progress=progress)
    except Exception as e:
        print(f'   (the quick listen did not work: {type(e).__name__}: {e}; the careful way instead)', flush=True)
        return False
    if not words:
        return False
    words = tr.with_parts(words, project.get('sources') or [{'offset': 0.0, 'duration': 1e9}])
    project = update_project(pdir, {'language': lang, 'asr_model': QUICK_MODEL, 'asr_device': 'cuda', 'verbatim': False})
    _, n = tr.write_transcript(pdir, words, project)
    save_json(_note(pdir), {'quick': True, 'model': QUICK_MODEL, 'unheard': unheard(regions, words), 'careful': []})
    if not quiet:
        print(f'-> {len(words)} words, {n} lines in {time.time() - t0:.0f}s (quick words: good for choosing, not for captions)', flush=True)
    return True


# ---------------------------------------------------------------- the second listen: only what goes into the video

def covers(done, a, b):
    return any(x <= a + 0.05 and b - 0.05 <= y for x, y in done)


def missing(pdir, stretches):
    """[(a, b)] that still need the careful listen, neighbours together."""
    note = heard(pdir)
    if not note.get('quick'):
        return []
    done, out = [tuple(x) for x in note.get('careful') or []], []
    for a, b in sorted(stretches):
        if covers(done, a, b):
            continue
        if out and a - out[-1][1] <= NEXT_S:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def replaced(old, new, a, b):
    """The words with a..b taken from the careful listen; a word at the edge is there once."""
    from .common import sound_key
    keep = [w for w in old if not a <= (w['s'] + w['e']) / 2 < b]
    got = [w for w in new if a <= (w['s'] + w['e']) / 2 < b]
    for side, at in ((0, a), (-1, b)):
        near = [w for w in keep if abs((w['e'] if side == 0 else w['s']) - at) < 0.6]
        if got and near and any(sound_key(w['w']) == sound_key(got[side]['w']) and abs(w['s'] - got[side]['s']) < 0.8 for w in near):
            got = got[1:] if side == 0 else got[:-1]
    out = sorted(keep + got, key=lambda w: w['s'])
    for x, y in zip(out, out[1:]):
        if x['e'] > y['s']:
            x['e'] = round(max(x['s'] + 0.05, y['s']), 3)
    return out


def careful(pdir, stretches, quiet=False, hear=None):
    """The careful listen, as every normal recording gets it, for these stretches of a stream whose words are quick ones. Kept
    after each stretch: a stopped one goes on where it was. -> how many seconds were heard."""
    import time
    from pathlib import Path
    from .common import load_json, own_clock, save_json, settings, update_project
    from . import transcribe as tr
    pdir = Path(pdir)
    todo = missing(pdir, stretches)
    if not todo:
        return 0.0
    import soundfile as sf
    audio = sf.read(str(pdir / 'audio16k.wav'), dtype='float32')[0]
    total, cfg, t0 = sum(b - a + 2 * HEAR_S for a, b in todo), settings(), time.time()
    if not quiet:
        print(f"-> the careful listen: {own_clock(total)} of the stream (what goes into the video), about "
              f"{max(1, round(total * SPEED['careful'] / 60))} minutes ...", flush=True)
    for a, b in todo:
        x, y = max(0.0, a - HEAR_S), min(len(audio) / SR, b + HEAR_S)
        project = load_json(pdir / 'project.json', {}) or {}
        got, lang, name, dev = (hear or tr.transcribe)(audio[int(x * SR):int(y * SR)], cfg['model'], project.get('language') or 'hinglish', cfg['device'])
        new = [{**w, 's': round(w['s'] + x, 3), 'e': round(w['e'] + x, 3)} for w in got]
        new = tr.with_parts(new, project.get('sources') or [{'offset': 0.0, 'duration': 1e9}])
        lo, hi = a - PAD_S if a > PAD_S else 0.0, b + PAD_S
        words = replaced(load_json(pdir / 'transcript' / 'words.json') or [], new, lo, hi)
        project = update_project(pdir, {'asr_careful': name})
        tr.write_transcript(pdir, words, project)
        note = heard(pdir)
        note['careful'] = sorted([*note.get('careful', []), [round(max(0.0, a - PAD_S / 2), 2), round(b + PAD_S / 2, 2)]])
        note['unheard'] = [u for u in note.get('unheard', []) if not lo <= u[0] < hi]
        save_json(_note(pdir), note)
        if not quiet:
            print(f'   {own_clock(a)}-{own_clock(b)}: {len(new)} words ({time.time() - t0:.0f} s)', flush=True)
    return total


def refuse(pdir):
    """`takes`, `cut` and the captions never work with quick words: this is the lock behind "no sentence is lost"."""
    from pathlib import Path
    from .common import die
    if heard(pdir).get('quick'):
        name = Path(pdir).name
        die(f'the words of {name} are quick ones, only for choosing the best parts of a whole stream. The video is a project of its own: '
            f'python run.py stream {name}\n(all of it as one normal recording instead: python run.py transcribe {name} --again, about as long as '
            'half the stream)')
