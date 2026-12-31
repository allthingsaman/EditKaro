"""Checking the finished file (0.8.0), like an editor who watches the export before handing it over.

    python run.py qa <project> --listen

Two checks, on clean.mp4 itself (not on the plan); 0.11.0: when no video is saved (it is made only when you ask), the
joins are heard in the edit's sound (check/edit-sound.wav) and the sync check is left out (nothing of ours to drift):
  * **every join heard again:** the sound around each cut (2 s each side) is written down once more by the speech
    model, all joins in one go, and compared with the transcript by timing (not spelling): a word next to the cut that
    nothing heard covers (cut off?), or a word heard right at the cut that the transcript doesn't have there (a word
    it missed, which the pause-shortening may have cut short), is listed as a place to listen. A second hearing of
    Hinglish is often better than the first, so some places are just words the first transcript missed;
  * **picture and sound in sync:** for pieces spread over the video, the sound is matched against the recording's
    own sound and the picture against the recording's own frames; either more than a frame off is a FAIL.
Results go to qa-listen.json; the normal `qa` shows them for as long as the file heard is the same. It uses the
graphics card for the speech model like `transcribe` (a 30-minute video: about a minute or two). EK-016: a join that
sounds exactly as it did the last time (the same stretches of the recording, the same volume) isn't heard again: after a
change only the joins around it are (settings "rebuild_all": true: all of them).

The quick check in every `qa` (C2): the voice's level just before and just after each join; a jump of 6 dB or
more (one take louder than the next) is listed to look at.
"""
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from .common import fmt_ts, has_devanagari, load_json, norm_token, rebuild_all, save_json, settings, sound_key

SR = 16000
AROUND_S = 2.0           # the sound heard again around each join (whisper often misses the first second of a clip)
GAP_S = 1.0              # silence between two joins' pieces in the one file the speech model hears
ADJACENT_S = 0.35        # the words judged: the last one before the cut and the first after it (this close) ...
COVER_SHARE = 0.3        # ... "heard" when words heard cover at least 30 % of it (in time) ...
STRAY_S = 0.2            # ... and a sound heard this close to the cut that covers no kept word is a leftover
NOISE_LETTERS = 4        # a syllable of a game's noise ("जाज") has at most this many letters
EDGE_S = 0.6             # words at the edges of a piece are not judged (cut by the window, or missed by whisper)
LEVEL_WIN = (0.05, 1.5)  # the level check: the voice 0.05-1.5 s before and after each join ...
LEVEL_JUMP_DB = 6.0      # ... a jump this big (median of the voiced 50 ms frames) is listed ...
SPEECH_DB = -40.0        # ... a frame louder than this holds a voice ...
LEVEL_MIN_FRAMES = 8     # ... and each side needs 0.4 s of voice (a pause on one side is no jump)
MAX_LISTED = 12          # joins listed in qa.txt (all of them in qa-listen.json)
SYNC_PIECES = 8          # pieces checked for sync, spread over the video
SYNC_SEARCH_S = 0.3      # the sound is searched this far either way
FRAME_SEARCH = 2         # the picture: this many frames either way


def decode(path, sr=SR):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
                       capture_output=True)
    return np.frombuffer(r.stdout, np.float32)


def _db(x):
    return 20 * float(np.log10(float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) + 1e-9)) if len(x) else -120.0


def _voiced_level(x, sr=SR):
    """The median level (dB) of the 50 ms frames that hold a voice, or None with too few of them."""
    n = int(0.05 * sr)
    if len(x) < n:
        return None
    frames = x[:len(x) // n * n].reshape(-1, n).astype(np.float64)
    db = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    voiced = db[db > SPEECH_DB]
    return float(np.median(voiced)) if len(voiced) >= LEVEL_MIN_FRAMES else None


TAKE_KINDS = ('retake', 'restart', 'thought', 'fumble', 'cue', 'unclear', 'instruction', 'extra', 'shorter', 'manual',
              'opening', 'lone word')


def take_joins(timeline, removals):
    """The joins (clean seconds) where a removal of something said (a retake, a restart, a stumble ...) meets the
    next take: where one take can be louder than the next. Shortened pauses are left out (the same take goes on;
    a level change there is just another sentence, or another person)."""
    v1 = timeline['tracks']['V1']
    out = []
    for a, b in zip(v1, v1[1:]):
        g0, g1 = a['rec_range'][1], b['rec_range'][0]
        if any(not r.get('restored') and r.get('kind') in TAKE_KINDS and r['range'][0] < g1 + 0.05 and r['range'][1] > g0 - 0.05
               for r in removals):
            out.append(b['rec_in'])
    return out


def level_jumps(audio, joins, sr=SR):
    """[(join, before dB, after dB)] where the voice's level jumps across a join: the median level of the voiced
    frames in the 1.5 s before against the 1.5 s after (single loud words don't count)."""
    out = []
    a, b = LEVEL_WIN
    for t in joins:
        d0 = _voiced_level(audio[max(0, int((t - b) * sr)):max(0, int((t - a) * sr))], sr)
        d1 = _voiced_level(audio[int((t + a) * sr):int((t + b) * sr)], sr)
        if d0 is not None and d1 is not None and abs(d1 - d0) >= LEVEL_JUMP_DB:
            out.append((round(t, 2), round(d0, 1), round(d1, 1)))
    return out


LEVEL_FIX_MAX = 10.0     # 1.1.0 (the owner: "audio transitions should sound smooth"): the most a clip's volume moves
LEVEL_FIX_MIN = 3.0      # ... and less than this is left as it is (a sentence said a little softer is natural)


def voice_gains(edges, whole, joins):
    """1.1.0: the volume change (dB) of the voice clips where one take is much louder than the next. edges: per clip
    (level of its first 1.5 s, of its last 1.5 s), whole: per clip its level (dB, None = too little voice), joins:
    the clip numbers k where a take meets the one before (k-1 | k). At a jump of LEVEL_JUMP_DB or more (qa's own
    measure), the clip further from the video's usual voice level moves to it, at most LEVEL_FIX_MAX; when both
    clips are at the usual level (a sentence ending softly), nothing changes. -> {clip number: dB}."""
    known = [w for w in whole if w is not None]
    if not known:
        return {}
    usual = float(np.median(known))
    gains = {}
    for k in sorted(joins):
        if k < 1 or k >= len(whole):
            continue
        a, b = edges[k - 1][1], edges[k][0]
        if a is None or b is None or abs((b + gains.get(k, 0)) - (a + gains.get(k - 1, 0))) < LEVEL_JUMP_DB:
            continue
        cands = [i for i in (k - 1, k) if whole[i] is not None and i not in gains]
        if not cands:
            continue
        i = max(cands, key=lambda j: abs(whole[j] - usual))
        g = max(-LEVEL_FIX_MAX, min(LEVEL_FIX_MAX, usual - whole[i]))
        if abs(g) >= LEVEL_FIX_MIN:
            gains[i] = round(g, 1)
    return gains


def level_voice(pdir, timeline, removals, quiet=False):
    """1.1.0: sets 'gain_db' on the voice clips (A1, and the same piece on V1) that voice_gains moves; the edit's sound,
    the saved video and the Resolve button (each clip's volume) all play it so. settings "level_voice": false: off."""
    from fractions import Fraction
    from . import voice as vc
    from .common import rate
    from .render import SR as RSR, read_audio
    a1 = timeline['tracks'].get('A1') or []
    for it in a1 + timeline['tracks'].get('V1', []):
        it.pop('gain_db', None)
    if not a1:
        return {}
    tl_fps = rate(timeline['fps'])
    edges, whole = [], []
    a, b = LEVEL_WIN
    for it in a1:
        m = timeline['media'][it['media']]
        x = read_audio(str(vc.sound_of(pdir, m)), it['src_in'], it['src_out'])
        x = x.mean(axis=1) if len(x) else np.zeros(0, np.float32)
        whole.append(_voiced_level(x, RSR))
        edges.append((_voiced_level(x[:int(b * RSR)], RSR), _voiced_level(x[-int(b * RSR):], RSR)))
    starts = {round(it['rec_in'], 3): k for k, it in enumerate(a1)}
    joins = [starts[round(t, 3)] for t in take_joins(timeline, removals) if round(t, 3) in starts]
    gains = voice_gains(edges, whole, joins)
    v1_at = {it['rec_f']: it for it in timeline['tracks'].get('V1', [])}
    for k, g in gains.items():
        a1[k]['gain_db'] = g
        if a1[k]['rec_f'] in v1_at:
            v1_at[a1[k]['rec_f']]['gain_db'] = g
    if gains and not quiet:
        print(f"-> the voice evened out where one take is much louder than the next: "
              + ', '.join(f"{fmt_ts(float(Fraction(a1[k]['rec_f']) / tl_fps))} {g:+.0f} dB" for k, g in sorted(gains.items()))
              + ' (settings "level_voice": false: as recorded)', flush=True)
    return gains


# ---------------------------------------------------------------- every join heard again

def _key(w):
    return sound_key(norm_token(str(w)))


def joins_to_hear(timeline):
    return [it['rec_in'] for it in timeline['tracks']['V1'][1:]]


def _overlap(a0, a1, b0, b1):
    return max(0.0, min(a1, b1) - max(a0, b0))


def judge_join(t, exp, got):
    """By timing, not spelling (a second hearing spells Hinglish differently): a word next to the cut that nothing
    heard covers (swallowed or cut off), and a sound heard right at the cut that covers no word the edit keeps (a
    piece of a removed word left in). exp, got: [(clean start, clean end, word)]. -> (missing, stray)."""
    before = [x for x in exp if x[1] <= t + 0.05 and t - x[1] <= ADJACENT_S]
    after = [x for x in exp if x[0] >= t - 0.05 and x[0] - t <= ADJACENT_S]
    adjacent = before[-1:] + after[:1]
    missing = [w['w'] for x0, x1, w in adjacent
               if sum(_overlap(x0, x1, h0, h1) for h0, h1, _ in got) < COVER_SHARE * max(0.05, x1 - x0)]
    stray = [h['w'] for h0, h1, h in got if abs((h0 + h1) / 2 - t) <= STRAY_S
             and sum(_overlap(h0, h1, x0, x1) for x0, x1, _ in exp) < COVER_SHARE * max(0.05, h1 - h0)]
    return missing, stray


def noise(got, words):
    """{number} of the words the speech model wrote for the game's noise, in a gaming video (31 Dec 2026): the same short syllable again and again
    ("जाज, जाज, जाज"), written as nothing in the whole transcript is. words: the transcript's. A real "haan, haan" stays: he says it elsewhere too. In
    Hindi letters where the transcript has our own twice is enough (what is no word is not turned into them), else three times."""
    keys, said = [norm_token(h['w']) for _, _, h in got], {norm_token(w['w']) for w in words}
    hindi = 20 * sum(has_devanagari(w['w']) for w in words) > len(words)
    return {k for k, x in enumerate(keys) if x and len(x) <= NOISE_LETTERS and x not in said and keys.count(x) >= (2 if has_devanagari(x) and not hindi else 3)}


def join_key(pdir, timeline, t):
    """EK-016: what a join sounds like, as a code: the stretches of the recordings around it, their place and their volume,
    and the speech model. The same code = the same sound, wherever the join is in the edit now."""
    from .voice import sound_of
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    cfg = settings()
    parts = [str(project.get(k) or cfg.get(k)) for k in ('asr_model', 'language')] + [str(cfg.get('hinglish_model'))]
    for it in timeline['tracks'].get('A1') or timeline['tracks']['V1']:
        a, b = max(it['rec_in'], t - AROUND_S), min(it['rec_in'] + it['src_out'] - it['src_in'], t + AROUND_S)
        if b > a:
            f = Path(sound_of(pdir, timeline['media'][it['media']]))
            st = f.stat() if f.is_file() else None
            parts.append(f"{f.name}|{st.st_size if st else 0}|{int(st.st_mtime) if st else 0}|"
                         f"{it['src_in'] + a - it['rec_in']:.2f}|{a - t:.2f}|{b - t:.2f}|{it.get('gain_db') or 0}")
    return hashlib.sha1('\n'.join(parts).encode('utf-8')).hexdigest()[:16]


def heard_before(pdir):
    """{join_key: [[start, end, word], ...] from the join's own zero} of the last time (none with "rebuild_all")."""
    old = {} if rebuild_all() else load_json(Path(pdir) / 'qa-listen.json', {}) or {}
    return {r['key']: r['rel'] for r in old.get('heard') or [] if r.get('key') and 'rel' in r}


def hear_joins(pdir, timeline, audio, words, transcribe_fn=None):
    """[{'t', 'expected', 'heard', 'missing', 'stray'}] for the joins where the timing of the words heard doesn't
    match the cut, and the number of joins. EK-016: a join that sounds as it did last time isn't heard again."""
    joins = joins_to_hear(timeline)
    if not joins:
        return [], 0, []
    keys, known = [join_key(pdir, timeline, t) for t in joins], heard_before(pdir)
    new = [(t, k) for t, k in zip(joins, keys) if k not in known]
    if len(new) < len(joins):
        print(f'   {len(joins) - len(new)} of them sound as they did last time' +
              (f': only the other {len(new)}' if new else ': nothing to hear again'), flush=True)
    known.update(_hear(pdir, new, audio, transcribe_fn) if new else {})
    found, raw = judged(timeline, words, joins, keys, known)
    return found, len(joins), raw


def judged(timeline, words, joins, keys, known):
    """(the joins where the words heard don't match the edit's, what was heard at each): the joins of this edit whose sound is known."""
    from .captions import kept_words
    kept, game = kept_words(timeline, words), bool(timeline.get('gaming'))
    found, raw = [], []
    for t, key in zip(joins, keys):
        if key not in known:
            continue
        a, b = max(0.0, t - AROUND_S), t + AROUND_S
        exp = [(x0, x1, w) for x0, x1, w in kept if x0 >= a + EDGE_S and x1 <= b - EDGE_S]
        got = [(t + x0, t + x1, {'w': w}) for x0, x1, w in known[key]]
        raw.append({'t': round(t, 2), 'key': key, 'rel': known[key],
                    'heard': [[round(x0, 2), round(x1, 2), h['w']] for x0, x1, h in got]})
        missing, stray = judge_join(t, exp, got)
        if stray and game and (bad := noise(got, words)):
            stray = judge_join(t, exp, [h for k, h in enumerate(got) if k not in bad])[1]
        if missing or stray:
            found.append({'t': round(t, 2), 'expected': ' '.join(w['w'] for _, _, w in exp),
                          'heard': ' '.join(h['w'] for _, _, h in got), 'missing': missing, 'stray': stray})
    return found, raw


def flagged_now(pdir, timeline, res, words=None):
    """(the joins to listen to in the edit as it is now, how many of its joins were never heard). What was heard belongs to a join's sound, not to a second:
    after another cut a join is somewhere else, or gone, and the list of the older edit named places where nothing is (31 Dec 2026)."""
    known = {r['key']: r['rel'] for r in (res or {}).get('heard') or [] if r.get('key') and 'rel' in r}
    if not known:                                           # (heard before EK-016)
        return (res or {}).get('flagged') or [], 0
    words = words if words is not None else load_json(Path(pdir) / 'transcript' / 'words.json') or []
    joins = joins_to_hear(timeline)
    keys = [join_key(pdir, timeline, t) for t in joins]
    return judged(timeline, words, joins, keys, known)[0], sum(k not in known for k in keys)


def _hear(pdir, joins, audio, transcribe_fn=None):
    """{key: [[start, end, word], ...]} of these joins [(clean second, key)], heard in one go; the times from the join."""
    pieces, layout, at = [], [], 0.0
    silence = np.zeros(int(GAP_S * SR), np.float32)
    for t, key in joins:
        a, b = max(0.0, t - AROUND_S), t + AROUND_S
        x = audio[int(a * SR):int(b * SR)]
        pieces += [x, silence]
        layout.append((t, key, a, at, at + len(x) / SR))
        at += (len(x) + len(silence)) / SR
    work = Path(pdir) / '.listen'
    work.mkdir(exist_ok=True)
    wav = work / 'joins.wav'
    import soundfile as sf
    sf.write(str(wav), np.concatenate(pieces), SR)
    heard = (transcribe_fn or _transcribe)(pdir, wav)
    out = {key: [[round(h['s'] - s0 + a - t, 4), round(h['e'] - s0 + a - t, 4), h['w']] for h in heard
                 if s0 + EDGE_S <= h['s'] and h['e'] <= s1 - EDGE_S] for t, key, a, s0, s1 in layout}
    try:
        wav.unlink()
        work.rmdir()
    except OSError:
        pass
    return out


def _transcribe(pdir, wav):
    from .transcribe import transcribe
    project = load_json(Path(pdir) / 'project.json', {}) or {}
    words, _, _, _ = transcribe(wav, project.get('asr_model') or 'auto', project.get('language') or 'auto', 'auto')
    return words


# ---------------------------------------------------------------- picture and sound in sync

def _lag(x, ref, sr=SR):
    """How far x is shifted against ref (seconds; positive: x is late), by cross-correlation."""
    n = len(ref)
    if len(x) < n or n < sr // 5:
        return None
    x = x - x.mean()
    ref = ref - ref.mean()
    best, best_k = None, 0
    for k in range(0, len(x) - n + 1, max(1, sr // 1000)):   # 1 ms steps
        c = float(np.dot(x[k:k + n], ref))
        if best is None or c > best:
            best, best_k = c, k
    return best_k / sr - SYNC_SEARCH_S


def _frames(path, t, n, w=64, h=36, zoom=None):
    """n small grey frames from t; zoom (scale, cx, cy): cropped as the render zooms, to compare like with like."""
    vf = f'scale={w}:{h}'
    if zoom and zoom[0] > 1.0:
        s, cx, cy = zoom
        vf = (f"crop=w=iw/{s}:h=ih/{s}:x='min(max(0,{cx}*iw-ow/2),iw-ow)':y='min(max(0,{cy}*ih-oh/2),ih-oh)',"
              + vf)
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t):.3f}', '-i', str(path), '-frames:v', str(n),
                        '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True)
    x = np.frombuffer(r.stdout, np.uint8)
    k = len(x) // (w * h)
    return x[:k * w * h].reshape(k, h, w).astype(np.float32)


def sync(pdir, timeline, clean, audio, raw16=None):
    """[{'t', 'sound_ms', 'frames'}] for the pieces checked (sound: ms off; frames: picture frames off)."""
    from .common import rate
    from .polish import routine_zooms                  # 2.1.2: your face in the middle, as render drew it
    zooms = routine_zooms(pdir, timeline)
    if zooms is not None:
        timeline = {**timeline, 'zooms': zooms}
    fps = float(rate(timeline['fps']))
    pieces = [it for it in timeline['tracks']['V1'] if it['len_f'] / fps >= 1.6]
    if not pieces:
        return []
    pick = [pieces[int(i * (len(pieces) - 1) / max(1, SYNC_PIECES - 1))] for i in range(min(SYNC_PIECES, len(pieces)))]
    if raw16 is None:
        try:
            import soundfile as sf
            raw16, _ = sf.read(str(Path(pdir) / 'audio16k.wav'), dtype='float32')
        except Exception:
            raw16 = None
    out, starts = [], {}
    for it in pick:
        t = it['rec_in']
        r0 = it['rec_range'][0]
        row = {'t': round(t, 2), 'sound_ms': None, 'frames': None}
        if raw16 is not None:
            ref = raw16[int((r0 + 0.3) * SR):int((r0 + 1.3) * SR)]
            x = audio[max(0, int((t + 0.3 - SYNC_SEARCH_S) * SR)):int((t + 1.3 + SYNC_SEARCH_S) * SR)]
            lag = _lag(x, ref)
            row['sound_ms'] = None if lag is None else round(lag * 1000)
        m = timeline['media'][it['media']]
        if m['path'] not in starts:                     # a file's first frame may not be at 0 s
            from .common import probe
            starts[m['path']] = float(probe(m['path']).get('start_time') or 0.0)
        half = 0.5 / fps                                # aim at the middle of a frame, never at its edge
        a = _frames(clean, starts.setdefault(str(clean), 0.0) + t + 0.5 + half, 1)
        f_at = it['rec_f'] + int(round(0.5 * fps))
        z = next((z for z in timeline.get('zooms') or [] if z['f0'] <= f_at < z['f1']), None)
        if timeline.get('zooms') is not None:           # the render zooms as polish laid it ...
            zoom = (z['scale'], z['cx'], z['cy']) if z else None
        else:                                           # ... or every other piece (the jump zoom setting)
            from .common import settings
            k = timeline['tracks']['V1'].index(it)
            cfg = settings()
            zoom = (float(cfg.get('jump_zoom_scale', 1.08)), 0.5, 0.5) if cfg.get('jump_zoom') and k % 2 == 1 else None
        b = _frames(m['path'], starts[m['path']] + it['src_in'] + 0.5 + half - FRAME_SEARCH / fps, 2 * FRAME_SEARCH + 1,
                    zoom=zoom)
        if len(a) and len(b):
            diffs = [float(np.abs(a[0] - f).mean()) for f in b]
            k = int(np.argmin(diffs)) - FRAME_SEARCH
            if max(diffs) - min(diffs) > 1.0:              # a still picture can't tell: only moving ones count
                row['frames'] = k
        out.append(row)
    return out


# ---------------------------------------------------------------- the report

def heard_file(pdir, timeline):
    """(the file the joins are heard in, is it the saved video?): clean.mp4 when it is the current cut's, else
    (0.11.0: no video is saved unless you ask) the edit's sound, check/edit-sound.wav."""
    from .handoff import edit_sound, saved_video
    clean = saved_video(pdir, timeline)
    return (clean, True) if clean else (edit_sound(pdir, timeline), False)


def listen(pdir, timeline, quiet=False, transcribe_fn=None):
    f, is_video = heard_file(Path(pdir), timeline)
    words = load_json(Path(pdir) / 'transcript' / 'words.json') or []
    audio = decode(f)
    if not quiet:
        print(f'-> listening to the {len(joins_to_hear(timeline))} joins again (the speech model) ...', flush=True)
    found, n, raw = hear_joins(pdir, timeline, audio, words, transcribe_fn)
    if is_video and not quiet:
        print('-> picture and sound in sync? ...', flush=True)
    sy = sync(pdir, timeline, f, audio) if is_video else []     # (no saved video: nothing of ours to be out of sync)
    res = {'clean_mtime': f.stat().st_mtime, 'heard_file': f.name, 'joins': n, 'flagged': found, 'sync': sy, 'heard': raw}
    save_json(Path(pdir) / 'qa-listen.json', res)
    return res


def lines(pdir):
    """(fail, look, ok) lines from qa-listen.json, when it belongs to the file heard (clean.mp4 or the edit's
    sound) as it is now."""
    res = load_json(Path(pdir) / 'qa-listen.json')
    name = (res or {}).get('heard_file', 'clean.mp4')
    f = Path(pdir) / ('clean.mp4' if name == 'clean.mp4' else Path('check') / name)
    if not res or not f.exists():
        return [], [], []
    if abs(res.get('clean_mtime', 0) - f.stat().st_mtime) > 1e-3:
        return [], [f'the edit changed since the joins were heard: python run.py qa {Path(pdir).name} --listen'], []
    fail, look, ok = [], [], []
    timeline = load_json(Path(pdir) / 'timeline.json')
    flagged, new = flagged_now(pdir, timeline, res) if timeline else (res['flagged'], 0)
    if new:
        look.append(f'{new} join(s) are new since the joins were heard: python run.py qa {Path(pdir).name} --listen (only those are heard)')
    for f in flagged[:MAX_LISTED]:
        what = ([f"\"{' '.join(f['missing'])}\" not heard (cut off?)"] if f['missing'] else []) + \
               ([f"\"{' '.join(f['stray'])}\" heard, not in the transcript (a word it missed, cut short?)"]
                if f['stray'] else [])
        look.append(f"listen to the join at {fmt_ts(f['t'])}: {'; '.join(what)}; heard again: \"{f['heard'][:70]}\"")
    if len(flagged) > MAX_LISTED:
        look.append(f"... and {len(flagged) - MAX_LISTED} more joins (qa-listen.json)")
    if not flagged and not new:
        ok.append(f"all {res['joins']} joins heard again: every word there, nothing stray")
    off = [s for s in res['sync'] if (s['sound_ms'] is not None and abs(s['sound_ms']) > 45) or (s['frames'] not in (None, 0))]
    for s in off:
        fail.append(f"out of sync at {fmt_ts(s['t'])}: sound {s['sound_ms']} ms, picture {s['frames']} frame(s) off")
    checked = [s for s in res['sync'] if s['sound_ms'] is not None or s['frames'] is not None]
    if checked and not off:
        ok.append(f'picture and sound in sync ({len(checked)} pieces checked against the recording)')
    return fail, look, ok
