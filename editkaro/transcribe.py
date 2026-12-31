"""Step 2: the words, each with its time, and the sound events (ingest runs this by itself).

    python run.py transcribe <project>
    options: --lang auto|hinglish|en|hi   --model auto|large-v3-turbo|...   --device auto|cuda|cpu
             --again (transcribe again even if words.json exists)   --verbatim / --no-verbatim

Hindi / Hinglish is found by itself. On an NVIDIA card a Hinglish speech model writes Hindi in English
letters ("Ravan ne Sita ko uthaya"); without one, large-v3-turbo writes Hindi in Devanagari and English
words in Roman. EditKaro compares words by their sound, so both spellings work for finding retakes.

Writes output/<project>/transcript/words.json (every word: w, s, e, p = confidence, part, unsure),
transcript/sentences.json and transcript/transcript.txt (numbered lines with times: what Claude
reads when it needs the full text), and sounds.json (claps, coughs, laughter, noises).

The speech part is copied from ClipKaro's clipper/fetch.py (same owner, MIT): model choice, long audio
in pieces (memory stays the same for any length), skipped speech heard again, stretched words
repaired, unclear stretches marked. EditKaro changes: several files are one recording (every word
keeps its part), stutters are kept (see clean_words), only Hindi / Hinglish / English, and an optional
"verbatim" prompt that asks Whisper to keep fillers and repeats (docs/research.md).
"""
import argparse
import os
import re
import subprocess
import time

from . import card as hw, gpu
from .models import is_network_error, model_path, network_help
from .common import (die, fmt_ts, has_devanagari, is_sentence_end, load_json, norm_token, project_dir,
                     save_json, settings, update_project)

HINGLISH = 'hinglish'
HINDI_LIKE = ('hi', 'ur')      # Whisper often labels spoken Hindi as Urdu; both are decoded as Hindi
LANG_ALIASES = {'hinglish': HINGLISH, 'hi-en': HINGLISH, 'hindi-english': HINGLISH, 'hindi': 'hi', 'english': 'en'}
# Whisper copies the style of the text it is primed with: Hindi in Devanagari, English words in Roman,
# with punctuation. Given as "hotwords" it primes every 30 s window, not only the first one.
HINGLISH_PROMPT = 'मैंने ये video पिछले week record किया था, और इसमें काफी important points हैं।'
MAX_WORD_S = 1.2       # no spoken word lasts longer; a longer one means Whisper skipped audio after it
MIN_GAP_S = 1.0        # uncovered speech at least this long gets transcribed again
# Whisper turns all the audio it is given into one big table first: ~7 GB of memory for 3 hours, enough
# to crash a 16 GB laptop. Audio longer than LONG_S is therefore transcribed in pieces of at most
# PIECE_S, cut in a pause, so memory stays the same for any length.
SR = 16000
LONG_S = 30 * 60
PIECE_S = 20 * 60
OVERLAP_S = 45         # more than one 30 s Whisper window, even after VAD drops some silence


# ---------------- a recording with the microphone on its own track ----------------
# OBS can record the microphone and the game on separate audio tracks (track 1 usually the mix). Then
# the streamer's own voice can be written down without the game's sound and characters at all: the
# cleanest separation there is (research, Nov 2026: separating the voice from a mix afterwards makes
# speech recognition worse). The clips keep the full mix; only the transcription uses the mic track.
MIC_SAMPLES = 6            # stretches of MIC_SAMPLE_S seconds, spread over the file, are compared
MIC_SAMPLE_S = 20.0
MIC_MARGIN_DB = 6.0        # the mic track must be this much quieter between words than the first track


def audio_tracks(path):
    """[(index among audio streams, title or '')] of a file."""
    import json as _json
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries',
                        'stream=index:stream_tags=title,handler_name', '-of', 'json', str(path)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    try:
        streams = _json.loads(r.stdout or '{}').get('streams') or []
    except ValueError:
        return []
    return [(k, ((st.get('tags') or {}).get('title') or (st.get('tags') or {}).get('handler_name') or ''))
            for k, st in enumerate(streams)]


def _track_sample(path, k, duration):
    """16 kHz mono samples of audio track k, MIC_SAMPLES stretches spread over the file, joined."""
    import numpy as np
    out = []
    for j in range(MIC_SAMPLES):
        t = duration * (j + 0.5) / MIC_SAMPLES
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t - MIC_SAMPLE_S / 2):.2f}', '-t',
                            f'{MIC_SAMPLE_S:.2f}', '-i', str(path), '-map', f'0:a:{k}', '-ac', '1', '-ar', '16000',
                            '-f', 'f32le', '-'], capture_output=True)
        out.append(np.frombuffer(r.stdout, np.float32))
    return np.concatenate(out) if out else np.zeros(0, np.float32)


def track_quiet_gap(x):
    """(share of speech, dB between speech and the rest) of a sample: a microphone track is silent
    between words (a big gap); a mix carries the game's sound there."""
    import numpy as np
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    if len(x) < SR:
        return 0.0, 0.0
    mask = np.zeros(len(x), bool)
    for r in get_speech_timestamps(x, VadOptions(min_silence_duration_ms=300, speech_pad_ms=50)):
        mask[r['start']:r['end']] = True
    if mask.mean() < 0.05 or mask.mean() > 0.98:
        return float(mask.mean()), 0.0
    db = lambda y: 10 * np.log10(np.mean(y ** 2) + 1e-10)
    return float(mask.mean()), float(db(x[mask]) - db(x[~mask]))


def mic_track(path, duration):
    """The audio track with the microphone alone, when a file has one besides the mix, else None."""
    tracks = audio_tracks(path)
    if len(tracks) < 2:
        return None
    named = [k for k, title in tracks if re.search(r'\bmic|microphone|voice|commentary', title, re.I)]
    stats = {k: track_quiet_gap(_track_sample(path, k, duration)) for k, _ in tracks}
    talk = [k for k, (share, _) in stats.items() if share >= 0.15]
    if not talk:
        return None
    best = named[0] if named and named[0] in talk else max(talk, key=lambda k: stats[k][1])
    first = stats[tracks[0][0]][1]
    if best == tracks[0][0] or (not named and stats[best][1] < first + MIC_MARGIN_DB):
        return None
    return best


# ---------------- language ----------------

def detect_language(audio, places=4):
    """Whisper's language guess averaged over up to 4 windows (places) spread through the speech
    (a single window can't tell Hinglish from English). Returns [(lang, prob), ...] best first."""
    import numpy as np
    from faster_whisper import WhisperModel
    from faster_whisper.audio import pad_or_trim
    from faster_whisper.vad import collect_chunks, get_speech_timestamps
    hw.used('language', False)
    model = WhisperModel(model_path('base'), device='cpu', compute_type='int8')
    if len(audio) > max(LONG_S, 150 * places) * SR:     # long audio: listen to 4 stretches of 2.5 min, not to all of it
        step, n = len(audio) // places, 150 * SR
        audio = np.concatenate([audio[i * step + (step - n) // 2:][:n] for i in range(places)])
    try:
        chunks, _ = collect_chunks(audio, get_speech_timestamps(audio))
        speech = np.concatenate(chunks) if chunks else audio
    except Exception:
        speech = audio
    n = 16000 * 30
    starts = [0] if len(speech) <= n * 1.5 else [int(i * (len(speech) - n) / (places - 1)) for i in range(places)]
    probs = {}
    for s in starts:
        enc = model.encode(pad_or_trim(model.feature_extractor(speech[s:s + n])))
        for token, p in model.model.detect_language(enc)[0]:
            lang = token[2:-2]
            probs[lang] = probs.get(lang, 0.0) + p / len(starts)
    return sorted(probs.items(), key=lambda x: -x[1])


def resolve_language(requested, audio):
    """-> (language, detection ranking or None). 'hinglish' means: decode as Hindi, keep English in Roman."""
    lang = LANG_ALIASES.get(requested.lower(), requested.lower())
    if lang != 'auto':
        return lang, None
    ranked = detect_language(audio)
    probs = dict(ranked)
    top = ranked[0][0]
    hindi = sum(probs.get(k, 0.0) for k in HINDI_LIKE)
    if top in HINDI_LIKE or (top == 'en' and hindi >= 0.25):
        return HINGLISH, ranked
    return top, ranked


def is_hindi(lang):
    return lang == HINGLISH or lang in HINDI_LIKE


# ---------------- the Hinglish speech model ----------------
# On public test sets with checked texts (Nov 2026, `run.py asr-bench public`), a Hinglish fine-tune of
# Whisper large-v3 (Oriserve's Whisper-Hindi2Hinglish-Prime, Apache 2.0, here as a CTranslate2 int8 build
# that fits a 4 GB card) got 21 % of Hinglish conversation wrong where large-v3-turbo got 50 %, and 19 %
# of everyday Hindi against 34 %. On the owner's noisy review it read "Isilie filmon mein ... emotion ki
# thodi kami hai" where turbo wrote "पो संदे निकला ... इमोसन की तोरी कमी". Its word times matched turbo's
# within 0.04 s (median). It writes Hindi in English letters (a textbook spelling that romanize turns into
# the house one), so Claude writes far fewer spellings and reads about half the tokens. Two habits are
# handled: in one 30 s window it can loop (385 words in 30 s of the review), so it hears speech in pieces
# of at most 12 s; and it writes "nan" for silence, which is dropped. English videos keep large-v3-turbo:
# on an English podcast this model repeated lines and its word times were off by seconds.
HINGLISH_MODEL = 'Hub84/faster-whisper-hinglish-prime'
PIECE_MAX_S = 12.0


def writes_roman(model_name):
    """True for a speech model that writes Hindi in English letters (the Hinglish model)."""
    return bool(model_name) and (model_name == HINGLISH_MODEL or 'hinglish' in str(model_name).lower())


def hinglish_model(device):
    """The model for a Hindi / Hinglish video: settings.json "hinglish_model" ("auto": the Hinglish model
    on an NVIDIA card; large-v3-turbo on the processor, where the big model is slow)."""
    want = settings().get('hinglish_model', 'auto') or 'auto'
    if want != 'auto':
        return want
    return HINGLISH_MODEL if device == 'cuda' else 'large-v3-turbo'


def pick_model(requested, lang, device):
    if requested and requested != 'auto':
        return requested[:-3] if lang != 'en' and requested.endswith('.en') else requested
    if is_hindi(lang):
        return hinglish_model(device)
    if device == 'cuda':
        return 'large-v3-turbo'      # far better than small; fast on an NVIDIA GPU
    return 'small.en' if lang == 'en' else 'small'


def is_nan(word):
    """The Hinglish model's word for silence."""
    return word.strip().strip('.,!?').lower() == 'nan'


def decode_in_pieces(model, audio, language, beam_size, prompt=None, progress=None):
    """Words of the speech in `audio`, each piece of speech (at most PIECE_MAX_S) heard on its own."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    regions = [(r['start'] / SR, r['end'] / SR) for r in get_speech_timestamps(
        audio, VadOptions(min_silence_duration_ms=300, speech_pad_ms=150, max_speech_duration_s=PIECE_MAX_S))]
    got = []
    for a, b in regions:
        segs, _ = model.transcribe(audio[int(a * SR):int(b * SR)], language=language, beam_size=beam_size,
                                   word_timestamps=True, condition_on_previous_text=False, hotwords=prompt)
        got += [{**_word(w), 's': round(a + w.start, 3), 'e': round(a + w.end, 3)}
                for seg in segs for w in (seg.words or []) if w.word.strip() and not is_nan(w.word)]
        if progress:
            progress(b)
    return got


# ---------------- transcription ----------------

_LOOP = re.compile(r'(.{1,6}?)\1{3,}')


def clean_words(words):
    """Remove decoding glitches: half characters (�), a vowel sign/letter looping inside a Hindi
    word ("हूँँँँँ"), and the same word repeated 6+ times in a row.
    EditKaro change: ClipKaro drops a word said a 4th time in a row. EditKaro keeps up to 5, because a
    stutter ("ki ki ki ki") is exactly what the retake finder must see; 6 or more in a row is almost
    always Whisper looping in noise, not a person."""
    out = []
    for w in words:
        t = w['w'].replace('\ufffd', '').strip()
        if has_devanagari(t):
            t = _LOOP.sub(r'\1', t)
        if not t:
            continue
        k = norm_token(t)
        if k and len(out) >= 5 and all(norm_token(o['w']) == k for o in out[-5:]):
            continue
        out.append({**w, 'w': t})
    return out


def _word(w):
    return {'w': w.word.strip(), 's': round(float(w.start), 3), 'e': round(float(w.end), 3),
            'p': round(float(w.probability), 3)}


def _uncovered(regions, words):
    """Stretches of speech (VAD regions) that no word covers."""
    covered = []
    for s, e in sorted((w['s'], min(w['e'], w['s'] + MAX_WORD_S)) for w in words):
        if covered and s <= covered[-1][1] + 0.3:
            covered[-1][1] = max(covered[-1][1], e)
        else:
            covered.append([s, e])
    gaps = []
    for a, b in regions:
        t = a
        for s, e in covered:
            if e <= t or s >= b:
                continue
            if s - t >= MIN_GAP_S:
                gaps.append((t, s))
            t = max(t, e)
        if b - t >= MIN_GAP_S:
            gaps.append((t, b))
    return gaps


def fill_gaps(model, audio, words, language, beam_size, rounds=2):
    """Whisper now and then skips a stretch of speech (in tests: 2-30% of Hinglish speech) and
    stretches the word before it over the hole. Find speech that no word covers and transcribe just
    those stretches again, as short separate clips, then merge the words in."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    try:
        # speech regions of at most 12 s, split at natural pauses: short clips decode completely
        regions = [(c['start'] / 16000, c['end'] / 16000) for c in get_speech_timestamps(
            audio, VadOptions(min_silence_duration_ms=500, speech_pad_ms=100, max_speech_duration_s=12))]
    except Exception:
        return words
    for _ in range(rounds):
        gaps = _uncovered(regions, words)
        if not gaps:
            break
        print(f'   re-transcribing {len(gaps)} stretch(es) of speech that were skipped '
              f'({sum(b - a for a, b in gaps):.0f}s)', flush=True)
        clips = [x for a, b in gaps for x in (max(0.0, a - 0.2), b + 0.2)]
        segments, _ = model.transcribe(audio, language=language, beam_size=beam_size, word_timestamps=True,
                                       condition_on_previous_text=False, clip_timestamps=clips)
        new = []
        for seg in segments:
            if seg.no_speech_prob > 0.5 and seg.avg_logprob < -0.7:     # music / noise, not speech
                continue
            for w in seg.words or []:
                mid = (w.start + w.end) / 2
                if w.word.strip() and any(a - 0.2 <= mid <= b + 0.2 for a, b in gaps):
                    new.append(_word(w))
        if not new:
            break
        words = sorted(words + new, key=lambda w: w['s'])
        for cur, nxt in zip(words, words[1:]):          # a word never runs into the next one
            if cur['e'] > nxt['s']:
                cur['e'] = round(max(cur['s'] + 0.05, nxt['s']), 3)
        print(f'   recovered {len(new)} word(s)', flush=True)
    return words


UNSURE_P = 0.45       # mean word confidence below this over a stretch: the recogniser was guessing


BRIDGE_WORDS, BRIDGE_S, BRIDGE_P = 6, 2.5, 0.75   # a short, shaky gap between two unsure cores joins them


def _cores(vals, lo, hi, out):
    """Stretches of vals[lo:hi] with the largest positive sum (= mean confidence under the threshold),
    best first, then the same left and right of it."""
    if hi - lo <= 0:
        return
    best, cur, cur_lo, b_lo, b_hi = 0.0, 0.0, lo, None, None
    for k in range(lo, hi):
        if cur <= 0:
            cur, cur_lo = 0.0, k
        cur += vals[k]
        if cur > best:
            best, b_lo, b_hi = cur, cur_lo, k + 1
    if b_lo is None:
        return
    out.append((b_lo, b_hi - 1))
    _cores(vals, lo, b_lo, out)
    _cores(vals, b_hi, hi, out)


def _greedy_stretches(words, thr, min_words, min_s):
    """The first version's runs: grown word by word while the mean stays under thr + 0.08, kept when
    the whole run's mean is under thr. Finds short runs well; misses a run whose clear words after
    it push the mean over thr (see unsure_stretches)."""
    out, i = [], 0
    while i < len(words):
        if words[i].get('p', 1.0) >= 0.5:
            i += 1
            continue
        j = i
        while j + 1 < len(words) and words[j + 1]['s'] - words[j]['e'] < 1.0 and \
                sum(w.get('p', 1.0) for w in words[i:j + 2]) / (j + 2 - i) < thr + 0.08:
            j += 1
        run = words[i:j + 1]
        if len(run) >= min_words and run[-1]['e'] - run[0]['s'] >= min_s and \
                sum(w.get('p', 1.0) for w in run) / len(run) < thr:
            out.append((i, j))
        i = j + 1
    return out


def unsure_stretches(words, thr=UNSURE_P, min_words=4, min_s=1.5):
    """[(first word index, last word index)] of stretches the recogniser was unsure of: at least 4
    words and 1.5 s, mean confidence under 0.45. Mostly a second voice in another language (a game
    character, a film clip, a song), music or noise. Measured (Nov 2026): podcasts and talking-head
    videos have 0-2 such stretches; a 44-minute gameplay video had 91 (its game cutscenes).

    Each stretch is the run of words (no pause of 1 s or more inside) whose confidence sums furthest
    below the threshold, so clear words next to it can't hide it. (The first version grew a stretch
    word by word and dropped all of it when the clear words after it pushed the mean over 0.45: a game
    character's English line, heard as Devanagari nonsense, kept its wrong captions. Its runs are
    still taken too, so nothing it found is missed.) Two stretches with only a short, shaky bit
    between them (6 words, 2.5 s, mean confidence under 0.75: a hallucinated "कर दो कर दो") become one."""
    groups, g0 = [], 0
    for k in range(1, len(words) + 1):
        if k == len(words) or words[k]['s'] - words[k - 1]['e'] >= 1.0:
            groups.append((g0, k))
            g0 = k
    found = []
    for lo, hi in groups:
        vals = [thr - w.get('p', 1.0) for w in words[lo:hi]]
        cores = []
        _cores(vals, 0, len(vals), cores)
        found += [(lo + a, lo + b) for a, b in cores]
    found = sorted((i, j) for i, j in found if j > i)          # one odd word alone is no stretch
    merged = []
    for i, j in found:
        if merged:
            pi, pj = merged[-1]
            between = words[pj + 1:i]
            if (len(between) <= BRIDGE_WORDS and words[i]['s'] - words[pj]['e'] <= BRIDGE_S
                    and all(b['s'] - a['e'] < 1.0 for a, b in zip(words[pj:i], words[pj + 1:i + 1]))
                    and (not between or sum(w.get('p', 1.0) for w in between) / len(between) < BRIDGE_P)):
                merged[-1] = (pi, j)
                continue
        merged.append((i, j))
    joined = []                                 # + the first version's runs, overlaps joined
    for i, j in sorted(merged + _greedy_stretches(words, thr, min_words, min_s)):
        if joined and i <= joined[-1][1] + 1:
            joined[-1] = (joined[-1][0], max(joined[-1][1], j))
        else:
            joined.append((i, j))
    out = []
    for i, j in joined:
        # take in unsure words right next to it (the tail of a game line: "वह राइज हैं")
        while i > 0 and words[i - 1].get('p', 1.0) < 0.5 and words[i]['s'] - words[i - 1]['e'] < 1.2 \
                and not (out and i - 1 <= out[-1][1]):
            i -= 1
        while j + 1 < len(words) and words[j + 1].get('p', 1.0) < 0.5 and words[j + 1]['s'] - words[j]['e'] < 1.2:
            j += 1
        if out and i <= out[-1][1]:
            i = out[-1][1] + 1
        run = words[i:j + 1]
        if len(run) >= min_words and run[-1]['e'] - run[0]['s'] >= min_s and \
                sum(w.get('p', 1.0) for w in run) / len(run) < thr + 0.05:     # mostly unsure, even when joined
            out.append((i, j))
    return out


# a second language the captions can show and the audience reads: English in a Hindi/Hinglish video.
# Other languages (a Japanese anime line, game audio heard as Korean) stay without captions; in tests
# their "recognised" words were loops and made-up text.
SECOND_LANGS = {'hi': {'en'}, 'en': set()}


RELISTEN_P = 0.6        # a second listen must be at least this sure (and 0.15 surer than the first)


def _looping(words):
    """Whisper's own test for a decode stuck in a loop ("कर दो कर दो कर दो ..."): the text
    compresses more than 2.4 times."""
    import zlib
    text = ' '.join(w['w'] for w in words).encode('utf-8')
    return len(text) >= 40 and len(text) / len(zlib.compress(text)) > 2.4


def _decode(model, audio, windows, lang, beam_size, keep, prompt=None, context=None):
    """Words heard in `lang` in each (lo, hi) window, kept only inside keep=(lo, hi). One fixed
    decode (temperature 0): the random retries Whisper makes otherwise gave a different answer each
    run. -> (words, mean confidence)."""
    got = []
    for lo, hi in windows:
        try:
            # only this window's audio: given the whole video (clip_timestamps), Whisper prepares all
            # of it again for every window (18 minutes for 105 stretches of an 83-minute video)
            segs, _ = model.transcribe(audio[int(lo * SR):int(hi * SR)], language=lang, beam_size=beam_size,
                                       word_timestamps=True, condition_on_previous_text=False,
                                       temperature=0.0, hotwords=prompt, initial_prompt=context)
            got += [{**_word(w), 's': round(lo + w.start, 3), 'e': round(lo + w.end, 3)}
                    for s in segs for w in (s.words or [])
                    if w.word.strip() and keep[0] <= lo + (w.start + w.end) / 2 <= keep[1]]
        except Exception:
            pass
    got = clean_words(got)                 # loops and broken characters out first
    if _looping(got):                      # stuck in a loop: heard nothing usable
        return [], 0.0
    return got, (sum(w['p'] for w in got) / len(got) if got else 0.0)


def _listen_again(model, audio, words, i0, i1, lang, beam_size):
    """The stretch heard again in `lang`: with a little room around it, then without, then as two
    halves split at its longest pause. Whisper sometimes drops a whole line for a window a few tenths
    of a second wider (a 13 s game line came back as just "Oh"), so a thin answer gets another try.
    -> (words, mean confidence), or ([], 0.0)."""
    a, b = words[i0]['s'], words[i1]['e']
    # new words only between the kept neighbours, so a word just outside is never heard twice
    keep = (max(a - 0.3, words[i0 - 1]['e']) if i0 > 0 else max(0.0, a - 0.3),
            min(b + 0.3, words[i1 + 1]['s']) if i1 + 1 < len(words) else b + 0.3)
    tries = [[(max(0.0, a - 0.3), b + 0.3)], [(a, b)]]
    if i1 > i0 + 3:
        k = max(range(i0 + 1, i1 + 1), key=lambda m: words[m]['s'] - words[m - 1]['e'])
        tries.append([(max(0.0, a - 0.2), words[k - 1]['e'] + 0.1), (words[k]['s'] - 0.1, b + 0.2)])
    best = ([], 0.0)
    for windows in tries:
        got, p = _decode(model, audio, windows, lang, beam_size, keep)
        same = lambda x, y: norm_token(x['w']) == norm_token(y['w'])
        if got and i1 + 1 < len(words) and same(got[-1], words[i1 + 1]):
            got = got[:-1]                                  # "How am" + the kept "am I meant ..."
        if got and i0 > 0 and same(got[0], words[i0 - 1]):
            got = got[1:]
        full = len(got) >= max(2, 0.25 * (b - a))          # speech is 2-3 words a second
        if full and p >= RELISTEN_P:
            return got, p
        if full and p > best[1]:
            best = (got, p)
    return best


def relisten(model, audio, words, base_lang, beam_size, sr=16000):
    """Listen again to each unsure stretch. A video transcribed as Hindi whose game character speaks
    English got that English forced into Devanagari nonsense, which became wrong captions.
    - Whisper hears English there: the stretch is decoded in English, and it replaces the nonsense
      when it is sure (0.6, and 0.15 surer than the first listen). One check first: forced into
      English, a streamer's own Hinglish comes back *translated* ("usko ghar jaana hai" -> "I have to
      go to his house"). So the stretch is also decoded in the video's own language: English speech
      comes back in English letters there ("don't push me ..."), Hinglish in Hindi letters ("इसको घर
      जाना है"). Mostly Hindi letters, heard surer than the English: no English. That decode is only
      a check, never used for captions (alone, it loops: "कर दो कर दो ...").
    - Otherwise the words are marked "unsure" and get no captions (no captions beat wrong ones; a
      game shows its own subtitles). -> (words, summary dict)."""
    found = [(i, j) for i, j in unsure_stretches(words) if not any(w.get('fixed') for w in words[i:j + 1])]      # EK-033
    if not found:
        return words, {}
    info = {'stretches': len(found), 'fixed': 0, 'unsure': 0, 'langs': {}}
    res, last = [], 0
    for i0, i1 in found:
        a, b = words[i0]['s'], words[i1]['e']
        lo, hi = max(0.0, a - 0.3), b + 0.3
        old_p = sum(w.get('p', 1.0) for w in words[i0:i1 + 1]) / (i1 + 1 - i0)
        new = None
        try:
            lang, prob, _ = model.detect_language(audio=audio[int(lo * sr):int(hi * sr)])
        except Exception:
            lang, prob = None, 0.0
        # English must be Whisper's top guess for the stretch (Hindi speech is guessed as Hindi, so it
        # is never turned into English); a game line mixed with music can guess as low as 0.49
        if lang and lang != base_lang and prob >= 0.3 and lang in SECOND_LANGS.get(base_lang, set()):
            got, p = _listen_again(model, audio, words, i0, i1, lang, beam_size)
            if got and p >= RELISTEN_P and p >= old_p + 0.15:
                own, own_p = _listen_again(model, audio, words, i0, i1, base_lang, beam_size)
                hindi = sum(has_devanagari(w['w']) for w in own) / len(own) if own else 0.0
                if hindi >= 0.5 and own_p > p:     # Hindi words, heard surer: the English is a translation
                    info['own'] = info.get('own', 0) + 1
                else:
                    new = [{**w, 'lang': lang} for w in got]
                    info['langs'][lang] = info['langs'].get(lang, 0) + 1
        res += words[last:i0]
        if new:
            res += new
            info['fixed'] += 1
        else:
            res += [{**w, 'unsure': True} for w in words[i0:i1 + 1]]
            info['unsure'] += 1
        last = i1 + 1
    res += words[last:]
    for cur, nxt in zip(res, res[1:]):                 # a word never runs into the next one
        if cur['e'] > nxt['s']:
            cur['e'] = round(max(cur['s'] + 0.05, nxt['s']), 3)
    return res, info


def relisten_report(info):
    if not info:
        return
    langs = ', '.join(f'{k}: {v}' for k, v in info['langs'].items())
    own = info.get('own', 0)
    print(f"   re-listened to {info['stretches']} unclear stretch(es): {info['fixed']} recognised in another "
          f"language{f' ({langs})' if langs else ''}, {info['unsure']} marked unclear (another voice, "
          f"music or noise{f'; {own} of them sounded like translated speech' if own else ''})", flush=True)


def split_points(audio, piece_s=PIECE_S, search_s=90):
    """-> [(first sample, end sample), ...]: long audio in pieces of about piece_s seconds, each cut
    in the longest pause within search_s of the even split point. Short audio stays one piece."""
    import math
    import numpy as np
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    n = len(audio)
    if n <= LONG_S * SR:
        return [(0, n)]
    k = math.ceil(n / (piece_s * SR))
    cuts = []
    for i in range(1, k):
        t = i * n // k
        a, b = max(0, t - search_s * SR), min(n, t + search_s * SR)
        try:
            speech = get_speech_timestamps(audio[a:b], VadOptions(min_silence_duration_ms=100, speech_pad_ms=0))
        except Exception:
            speech = []
        gaps = [(s['end'], e['start']) for s, e in zip(speech, speech[1:])]
        if gaps:            # the longest pause; of equal pauses, the one nearest the split point
            g0, g1 = max(gaps, key=lambda g: (g[1] - g[0], -abs(a + (g[0] + g[1]) // 2 - t)))
            cut = a + (g0 + g1) // 2
        else:               # no pause found: the quietest tenth of a second
            f = SR // 10
            frames = audio[a:a + (b - a) // f * f].reshape(-1, f)
            cut = a + int(np.argmin((frames ** 2).mean(axis=1))) * f + f // 2
        cuts.append(cut)
    bounds = [0] + cuts + [n]
    return list(zip(bounds, bounds[1:]))


# ---------- stretched words: one word over several that were skipped ----------
# Whisper sometimes skips a few words and stretches the word next to them over their time: one "word"
# of 1.5-3 s where a sentence was said (a Khan Sir clip lost "ki ye America ki chaal hai"). Forced
# alignment can't bring them back (it only re-times words that exist), so that stretch is heard again
# with a little context, and the new words replace the old ones only when they add words, have no
# stretched word left, and keep most of the old words (so a guess never replaces real words). fill_gaps
# already catches holes of 1 s or more; this catches the shorter ones it leaves.
STRETCH_PER_CHAR = 0.15    # a word is suspect when it lasts longer than max(MAX_WORD_S, 0.15 s a letter + 0.5 s)
STRETCH_BASE = 0.5
STRETCH_SPEECH = 0.5       # ... and speech fills at least half of the time after its first STRETCH_HEAD seconds
STRETCH_HEAD = 0.5
STRETCH_CONTEXT = 25       # words before the stretch given as context (keeps the case and punctuation)


def stretch_limit(w):
    return max(MAX_WORD_S, STRETCH_PER_CHAR * len(w['w']) + STRETCH_BASE)


def speech_share(audio, a, b, sr=SR):
    """Share of [a, b] that Silero VAD (inside faster-whisper) hears as speech."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    lo = max(0, int((a - 0.3) * sr))
    piece = audio[lo:int((b + 0.3) * sr)]
    if b - a <= 0 or len(piece) < sr // 4:
        return 0.0
    try:
        regs = get_speech_timestamps(piece, VadOptions(min_silence_duration_ms=150, speech_pad_ms=30))
    except Exception:
        return 0.0
    heard = sum(max(0.0, min(b, (lo + r['end']) / sr) - max(a, (lo + r['start']) / sr)) for r in regs)
    return heard / (b - a)


def stretched_words(audio, words):
    """Indexes of words that hide skipped speech: too long for their letters, with speech inside."""
    out = []
    for i, w in enumerate(words):
        if w.get('unsure') or w['e'] - w['s'] <= stretch_limit(w):
            continue
        if speech_share(audio, w['s'] + STRETCH_HEAD, w['e']) >= STRETCH_SPEECH:
            out.append(i)
    return out


def _content(ws):
    """The words that carry something: no fillers ("um", "uh") and no word said twice in a row ("I I")."""
    from .common import is_filler
    out = []
    for w in ws:
        t = norm_token(w['w'])
        if t and not is_filler(w) and (not out or out[-1] != t):
            out.append(t)
    return out


def _lost(old, new):
    """How many of the old words (by sound) are not found again, in order, in the new ones."""
    import difflib
    a, b = [norm_token(w['w']) for w in old], [norm_token(w['w']) for w in new]
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return len(a) - sum(blk.size for blk in m.get_matching_blocks())


def repair_stretched(model, audio, words, lang, beam_size, prompt=None, around=2, protect=()):
    """Hear each stretched word again with `around` words on each side. -> (words, [(old, new) texts]).
    A stretch that holds a word of `protect` (indexes: a hidden word, a caption fixed by hand) is left
    as it is, so nothing hidden comes back and no fix is undone."""
    sus = stretched_words(audio, words)
    if not sus:
        return words, []
    # windows of words: the suspect and `around` words either side; suspects close together share one
    spans = []
    for i in sus:
        i0, i1 = max(0, i - around), min(len(words) - 1, i + around)
        if spans and i0 <= spans[-1][1] + 1:
            spans[-1][1] = i1
        else:
            spans.append([i0, i1])
    protect = set(protect or ())
    protect |= {k for k, w in enumerate(words) if w.get('fixed') or w.get('caption') is False}      # EK-033: his corrections
    spans = [sp for sp in spans if not protect.intersection(range(sp[0], sp[1] + 1))]
    if not spans:
        return words, []
    print(f'   listening again to {len(spans)} stretched word(s) (one word over several that were skipped)',
          flush=True)
    out, changes, last = [], [], 0
    for i0, i1 in spans:
        old = words[i0:i1 + 1]
        a, b = old[0]['s'], old[-1]['e']
        keep = (max(a - 0.05, words[i0 - 1]['e']) if i0 > 0 else max(0.0, a - 0.05),
                min(b + 0.05, words[i1 + 1]['s']) if i1 + 1 < len(words) else b + 0.05)
        context = ' '.join(w['w'] for w in words[max(0, i0 - STRETCH_CONTEXT):i0]) or None
        got, p = _decode(model, audio, [(max(0.0, a - 0.5), b + 0.5)], lang, beam_size, keep, prompt, context)
        worst_old = max(w['e'] - w['s'] for w in old)
        sure_old = [w for w in old if w['e'] - w['s'] <= stretch_limit(w)]     # the words that weren't stretched
        ok = (got and p >= 0.5
              # real words were added (fillers and stammered repeats don't count: captions leave them out)
              and len(_content(got)) > len(_content(old))
              and all(w['e'] - w['s'] <= max(stretch_limit(w), 0.6 * worst_old) for w in got)
              # and at most one of the old, well-heard words is gone (a guess never replaces real words)
              and _lost(sure_old, got) <= (1 if len(sure_old) >= 3 else 0))
        out += words[last:i0]
        if ok:
            out += got
            changes.append((' '.join(w['w'] for w in old), ' '.join(w['w'] for w in got)))
        else:
            out += old
        last = i1 + 1
    out += words[last:]
    for cur, nxt in zip(out, out[1:]):               # a word never runs into the next one
        if cur['e'] > nxt['s']:
            cur['e'] = round(max(cur['s'] + 0.05, nxt['s']), 3)
    if changes:
        print(f'   recovered words in {len(changes)} of them', flush=True)
    return out, changes


def _transcribe_once(audio, model_name, lang, device, compute, beam):
    from faster_whisper import BatchedInferencePipeline, WhisperModel
    if device == 'cuda':
        gpu.enable_nvidia_libs()
    hindi = is_hindi(lang)
    if device == 'cuda':
        speed = 'a few minutes even for a long video'
    elif hindi:
        speed = 'on a laptop CPU 1-4x as long as the video'
    else:
        speed = 'on a laptop CPU roughly 1/5 of the video length'
    print(f'-> transcribing with whisper "{model_name}" on {device.upper()} ({speed}; '
          f'the first run also downloads the model) ...', flush=True)
    model = WhisperModel(model_path(model_name), device=device, compute_type=compute,
                         cpu_threads=max(1, (os.cpu_count() or 4) - 1))
    hw.used('speech', device == 'cuda')
    language = 'hi' if hindi else lang
    beam_size = beam or (5 if hindi or device == 'cuda' else 1)
    pipe = None if hindi else BatchedInferencePipeline(model=model)
    pieces = split_points(audio)
    if len(pieces) > 1:
        print(f'   long video: transcribing it in {len(pieces)} pieces of about '
              f'{len(audio) / SR / len(pieces) / 60:.0f} minutes (keeps memory use low)', flush=True)
    words, total, last_print = [], len(audio) / SR or 1, time.time()
    for a, b in pieces:
        # Whisper reads 30 s windows; in the last, shorter window of the audio it is given, it invents
        # words and misplaces times (tests: junk words, a lost sentence 5 s before the end). So each
        # piece hears OVERLAP_S past its cut and keeps only the words before the cut, which then lie
        # in a full window. The next piece starts right at the cut, in a pause (starts were clean).
        piece, off = audio[a:min(len(audio), b + OVERLAP_S * SR)], a / SR
        if hindi and writes_roman(model_name):
            # the Hinglish model: each piece of speech on its own (in one 30 s window it can loop)
            def progress(t, off=off):
                nonlocal last_print
                if time.time() - last_print > 20:
                    print(f'   {(off + t) / total:5.0%}  ({fmt_ts(off + t)} / {fmt_ts(total)})', flush=True)
                    last_print = time.time()
            segments = []
            got = decode_in_pieces(model, piece, language, beam_size,
                                   HINGLISH_PROMPT if lang == HINGLISH else None, progress)
        elif hindi:
            # One window at a time. Hindi in Devanagari needs 3-4x the tokens of English, so a 30 s
            # window can hit Whisper's 448-token limit: here decoding resumes where it stopped instead
            # of dropping the rest (batched mode lost whole sentences in tests), and a looping window
            # is retried at a higher temperature. VAD skips silences, where Whisper tends to invent text.
            segments, _ = model.transcribe(
                piece, language=language, beam_size=beam_size, word_timestamps=True, vad_filter=True,
                condition_on_previous_text=False, hotwords=HINGLISH_PROMPT if lang == HINGLISH else None)
        else:
            # batched inference: ~2x faster than sequential on CPU with the same words (benchmarked)
            segments, _ = pipe.transcribe(piece, language=language, batch_size=8, word_timestamps=True,
                                          beam_size=beam_size, initial_prompt=EN_PROMPT)
        if not (hindi and writes_roman(model_name)):
            got = []
        for seg in segments:
            got += [_word(w) for w in seg.words or [] if w.word.strip()]
            if time.time() - last_print > 20:
                done = off + seg.end
                print(f'   {done / total:5.0%}  ({fmt_ts(done)} / {fmt_ts(total)})', flush=True)
                last_print = time.time()
        got = fill_gaps(model, piece, got, language, beam_size)
        if len(pieces) > 1:
            got = [{**w, 's': round(w['s'] + off, 3), 'e': round(min(w['e'] + off, b / SR), 3)} for w in got
                   if w['s'] + off < b / SR]
        words = join_pieces(words, got)
    words, _ = repair_stretched(model, audio, clean_words(words), language, beam_size,
                                HINGLISH_PROMPT if lang == HINGLISH else None)
    words, info = relisten(model, audio, words, language, beam_size)
    relisten_report(info)
    if writes_roman(model_name):
        words = [w for w in words if not is_nan(w['w'])]
    return words


def join_pieces(words, got, max_dup=3, within=3.0):
    """Words of the next piece added to the words so far. If the last 1-3 words before the cut are the
    same as the first words after it (a word's time slipped across the cut, so both pieces have it),
    one copy is kept: the next piece's, which heard it from the pause on."""
    if not words or not got:
        return words + got
    for k in range(min(max_dup, len(words), len(got)), 0, -1):
        if [norm_token(w['w']) for w in words[-k:]] == [norm_token(w['w']) for w in got[:k]] \
                and got[0]['s'] - words[-k]['s'] < within:
            words = words[:-k]
            break
    if words and words[-1]['e'] > got[0]['s']:          # a word never runs into the next one
        words[-1] = {**words[-1], 'e': round(max(words[-1]['s'] + 0.05, got[0]['s']), 3)}
    return words + got


def transcribe(wav, model_req, lang_req, device_req, beam=None):
    """-> (words, language, model, device). Uses the NVIDIA GPU when it can and falls back to the CPU.
    wav: a file, or the sound itself (16 kHz mono; EK-034: with what isn't worth hearing made silent)."""
    import numpy as np
    import soundfile as sf
    audio = wav if isinstance(wav, np.ndarray) else sf.read(str(wav), dtype='float32')[0]
    try:
        lang, ranked = language_for(lang_req, audio)
    except Exception as e:
        if is_network_error(e):
            die(network_help('base', e))
        raise
    if ranked:
        top = ', '.join(f'{k} {p:.0%}' for k, p in ranked[:3])
        print(f'-> detected language: {lang}  ({top})')
        if lang == HINGLISH:
            if writes_roman(pick_model(model_req, lang, gpu.pick_device(device_req))):
                print('   Hindi/Hinglish: written down in English letters by the Hinglish speech model. '
                      'Not right? rerun with --lang en')
            else:
                print('   Hindi/Hinglish: Hindi is written in Devanagari, English words in Roman. '
                      'Not right? rerun with --lang en')
    device = gpu.pick_device(device_req)
    attempts = [('cuda', 'float16'), ('cuda', 'int8_float16'), ('cpu', 'int8')] if device == 'cuda' \
        else [('cpu', 'int8')]
    if device == 'cuda' and writes_roman(pick_model(model_req, lang, 'cuda')):
        # the Hinglish model's weights are 8-bit; as 16-bit it needs ~3 GB and fails on a 4 GB card,
        # and a failed load can leave the card too full for a second try
        attempts = [('cuda', 'int8_float16'), ('cpu', 'int8')]
    i = 0
    while True:
        dev, compute = attempts[i]
        model_name = pick_model(model_req, lang, dev)
        try:
            return _transcribe_once(audio, model_name, lang, dev, compute, beam), lang, model_name, dev
        except Exception as e:
            if is_network_error(e):          # the model download failed: no other device will help
                die(network_help(model_name, e))
            if dev == 'cpu':
                raise
            msg, hint = gpu.describe_error(e)
            print(f'   ! GPU transcription failed: {msg}\n     ({hint})')
            # only an out-of-memory error is worth a lighter retry on the GPU; anything else -> CPU
            i = i + 1 if compute == 'float16' and 'out of memory' in msg.lower() else len(attempts) - 1
            print(f'   -> retrying on {attempts[i][0].upper()} ({attempts[i][1]})', flush=True)


def sentences(words, soft_max=30, hard_max=60, gap=0.8):
    """Group words into sentence lines for Claude to read. Long sentences are only broken at a comma
    (or at hard_max), so a line end is never mistaken for a sentence end.
    A word's "ends" (keep_lines, after a correction): true = a line ends with it, false = none does, whatever the rule says."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        end_punct = is_sentence_end(w['w'])
        long_gap = nxt is not None and nxt['s'] - w['e'] > gap
        comma_break = len(cur) >= soft_max and w['w'][-1:] in ',;:'
        if nxt is None or w.get('ends', end_punct or long_gap or comma_break or len(cur) >= hard_max):
            text = ' '.join(x['w'] for x in cur)
            if 2 * sum(1 for x in cur if x.get('unsure')) >= len(cur):
                text = '(unclear) ' + text     # the recogniser was guessing
            out.append({'s': cur[0]['s'], 'e': cur[-1]['e'], 'i0': i - len(cur) + 1, 'i1': i, 'text': text})
            cur = []
    return out


def keep_lines(words, ends):
    """The words with their lines ending where `ends` says (word numbers): the plans point at lines by their numbers, and a corrected word with a "?"
    inside must not move all numbers after it (31 Dec 2026). Only the words where the rule would do something else carry a mark ("ends")."""
    words, ends = [{k: v for k, v in w.items() if k != 'ends'} for w in words], set(ends)
    while True:
        last, bad = {ln['i1'] for ln in sentences(words)}, None
        for k in sorted(last ^ ends):                       # (the first one that differs; a mark there may change what the rule does after it)
            bad = k if k < len(words) - 1 else None
            break
        if bad is None:
            return words
        words[bad]['ends'] = bad in ends


# ======================= EditKaro: one recording from several parts, the transcript =======================

ALLOWED = ('en', 'hi', HINGLISH)


def language_for(requested, audio):
    """resolve_language, kept to Hindi, Hinglish and English (the owner's rule: no other languages).
    Whisper's guess of another language is turned into the nearest of the three."""
    lang, ranked = resolve_language(requested, audio)
    if lang in ALLOWED or is_hindi(lang):
        return (HINGLISH if lang in HINDI_LIKE and requested == 'auto' else lang), ranked
    probs = dict(ranked or [])
    hindi = sum(probs.get(k, 0.0) for k in HINDI_LIKE)
    new = HINGLISH if hindi >= probs.get('en', 0.0) * 0.5 else 'en'
    print(f'   ! Whisper guessed "{lang}"; EditKaro handles only Hindi, Hinglish and English: using {new}. '
          f'Wrong? run again with --lang en or --lang hinglish')
    return new, ranked


# --- "verbatim": asking Whisper to keep fillers, stutters and restarts ---
# Whisper copies the style of the text it is primed with. A prompt full of "um", "uh" and repeated
# words makes it more likely to write them down instead of tidying them away. It is OFF until it is
# measured on the owner's own footage (docs/research.md: the owner's rule "no switch without a measured
# gain"). Turn it on with settings.json "verbatim": true or --verbatim.
VERBATIM_PROMPT = {
    'en': 'Umm, so, so I was, uh, I was thinking, like, hmm... Okay. Let me, let me say that again.',
    HINGLISH: 'Toh, um, toh main ye, ye bol raha tha ki, uh, matlab... haan. Ek baar phir se, phir se bolta hoon.',
}


def part_of(sources, t):
    """Index of the part (source file) that recording time t falls in."""
    k = 0
    for i, s in enumerate(sources):
        if t >= s['offset'] - 1e-6:
            k = i
    return k


def with_parts(words, sources):
    """Every word gets its part; a word is never stretched over the join of two parts."""
    out = []
    for w in words:
        k = part_of(sources, (w['s'] + w['e']) / 2)
        a, b = sources[k]['offset'], sources[k]['offset'] + sources[k]['duration']
        s, e = max(a, w['s']), min(b, w['e'])
        if e <= s:
            s, e = max(a, min(w['s'], b - 0.05)), min(b, max(w['e'], a + 0.05))
        out.append({**w, 's': round(s, 3), 'e': round(e, 3), 'part': k})
    return out


def write_transcript(pdir, words, project):
    """words.json, sentences.json and transcript.txt (numbered lines L1, L2 ... with times)."""
    tdir = pdir / 'transcript'
    save_json(tdir / 'words.json', words)
    lines = sentences(words)
    for n, ln in enumerate(lines, 1):
        ln['n'] = n
        ln['part'] = words[ln['i0']].get('part', 0)
    save_json(tdir / 'sentences.json', lines)
    srcs = project.get('sources') or []
    head = [f"# {project.get('title') or pdir.name}",
            f"# length: {fmt_ts(project.get('duration') or 0)}   language: {project.get('language') or '-'}"
            f"   speech model: {project.get('asr_model') or '-'}"]
    if len(srcs) > 1:
        head.append('# parts (one continuous recording, in this order): ' + '   '.join(
            f"{k + 1}. {s['name']} from {fmt_ts(s['offset'])}" for k, s in enumerate(srcs)))
    head += ['# format: L<line> <m:ss> [start-end] text   (start/end in recording seconds, what cut.json uses)', '']
    body, part = [], 0
    for ln in lines:
        if ln['part'] != part:
            part = ln['part']
            body.append(f"--- part {part + 1}: {srcs[part]['name']} starts at {fmt_ts(srcs[part]['offset'])} ---")
        body.append(f"L{ln['n']} {fmt_ts(ln['s'])} [{ln['s']:.2f}-{ln['e']:.2f}] {ln['text']}")
    (tdir / 'transcript.txt').write_text('\n'.join(head + body) + '\n', encoding='utf-8')
    return tdir / 'transcript.txt', len(lines)


EN_PROMPT = None        # the English path's prompt: None as in ClipKaro, the verbatim prompt when asked


def _transcribe_with_prompt(wav, model, lang, device, beam, verbatim):
    """transcribe(), with the verbatim prompts in place of the usual ones when asked (the Hinglish
    prompt primes every window; the English one the first window of each batch)."""
    global HINGLISH_PROMPT, EN_PROMPT
    keep = HINGLISH_PROMPT, EN_PROMPT
    if verbatim:
        HINGLISH_PROMPT, EN_PROMPT = VERBATIM_PROMPT[HINGLISH], VERBATIM_PROMPT['en']
    try:
        return transcribe(wav, model, lang, device, beam)
    finally:
        HINGLISH_PROMPT, EN_PROMPT = keep


def sound_to_hear(pdir, project):
    """The recording's sound file; as an array with silence where a stream has nothing to hear (EK-034: a break screen, a muted
    part), so no time is spent there."""
    wav = pdir / 'audio16k.wav'
    gone = [x for x in project.get('nothing') or []]
    if not gone:
        return wav
    import soundfile as sf
    audio, sr = sf.read(str(wav), dtype='float32')
    for a, b, *_ in gone:
        audio[int(a * sr):int(b * sr)] = 0.0
    return audio


def run(pdir, lang=None, model=None, device=None, again=False, verbatim=None, beam=None):
    """Transcribe a project (if not done yet), then sound events and tidy. -> words."""
    cfg = settings()
    project = load_json(pdir / 'project.json', {}) or {}
    wav = pdir / 'audio16k.wav'
    if not wav.exists():
        die(f'no audio16k.wav in {pdir.name}: run ingest first')
    words_path = pdir / 'transcript' / 'words.json'
    if words_path.exists() and not again:
        print('-> transcript already exists (use --again to redo)')
        words = load_json(words_path)
    else:
        verbatim = bool(cfg.get('verbatim', False)) if verbatim is None else verbatim
        t0 = time.time()
        words, lang_used, model_name, dev = _transcribe_with_prompt(
            sound_to_hear(pdir, project), model or cfg['model'], lang or cfg['language'], device or cfg['device'], beam, verbatim)
        if not words:
            die('no speech found in this recording')
        words = with_parts(words, project.get('sources') or [{'offset': 0.0, 'duration': 1e9}])
        old = load_json(words_path) if words_path.exists() else []
        if any(w.get('fixed') or w.get('caption') is False for w in old or []):            # EK-033: --again keeps his corrections
            from .fixword import keep_fixed
            words = keep_fixed(old, words)
        project = update_project(pdir, {'language': lang_used, 'asr_model': model_name, 'asr_device': dev,
                                        'verbatim': verbatim})      # 2.1.0: fresh: the run above took long
        tx, n = write_transcript(pdir, words, project)
        (pdir / 'transcript' / 'heard.json').unlink(missing_ok=True)       # EK-034: careful words again
        print(f'-> {len(words)} words, {n} lines in {time.time() - t0:.0f}s: {tx}')
        import gc
        gc.collect()                     # the speech model's memory is free before the sound pass
    try:
        from . import sound, tidy
        cues = sound.ensure(pdir)
        tidied, why = tidy.tidy_words(words, cues)
        if why:
            words = tidied
            write_transcript(pdir, words, load_json(pdir / 'project.json', {}) or project)
            print(f'-> tidy: {tidy.report(why)}')
    except Exception as e:
        print(f'   (sound events / tidy skipped: {type(e).__name__}: {e})')
    return words


def main():
    cfg = settings()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--lang', default=None, help=f"auto, hinglish, en or hi (default: settings.json, now {cfg['language']})")
    ap.add_argument('--model', default=None, help='speech model (default: settings.json "model")')
    ap.add_argument('--device', default=None, help='auto, cuda or cpu')
    ap.add_argument('--beam', type=int, default=None, help='beam size (default 5 for Hindi or on GPU, else 1)')
    ap.add_argument('--again', action='store_true', help='transcribe again even if words.json exists')
    v = ap.add_mutually_exclusive_group()
    v.add_argument('--verbatim', dest='verbatim', action='store_true', default=None,
                   help='ask Whisper to keep fillers and repeats (see docs/research.md)')
    v.add_argument('--no-verbatim', dest='verbatim', action='store_false')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    run(pdir, a.lang, a.model, a.device, a.again, a.verbatim, a.beam)
    print(f'next: python run.py takes {pdir.name}')


if __name__ == '__main__':
    main()
