"""EK-053: the game's own voices, loud enough to be understood. In a stream the game lies far under the talk of the room (measured in four videos: 13 to 28 dB), so a
viewer hears the joke about a line and never the line. Where nobody in the room talks, the game is lifted towards their level; their own words stay
exactly as they are, to the sample.

    python run.py gamevoice <project>          lifts it (a new gaming video: done by itself before its sound is used)
    python run.py gamevoice <project> --check  only says how far the game lies under the room
    python run.py gamevoice <project> --undo   as it was recorded

How: the room is known from the transcript and from every sound as loud as they are; each stretch between two of their words that is long enough is
the game's. Where somebody speaks in it (the speech finder that `transcribe` uses; not while music plays, unless the game's subtitle stands), the whole
dialogue is lifted by ONE slowly moving amount, so that its voices come out UNDER_DB under the room's: a pause in it is not lifted more than the words
around it (no "breathing"), a shout stays louder than a whisper. Steps, wind, an engine: a little, most of it stays what it is. A bang keeps its own
level, and nothing ever gets louder than the room's loudest. Everything is measured in the recording itself; no number is a fixed level.

settings "game_voice": "lift" (gaming videos begun from 1 January 2027 on) | "always" (older ones too) | "as recorded" (never, the way back); this video
alone: the same word in its project.json (`gamevoice <project>` and `--undo` write it there).

Kept in voice/game-part-NN.flac (from the recording's first second to the last one that is needed, silence where the video takes nothing) and voice/game.json;
`voice.sound_of` gives it to the edit, the checks and DaVinci Resolve. Your recording is never changed. A cleaned voice ("voice_clean": "always", voice.py)
comes first and is what is lifted then; cleaning takes most of the game away, so for a gaming video it is off by itself.

What it can't do: where the room talks OVER the game nothing is lifted. The sound is one mix, and the four streams measured on 1 January 2027 are mono, so the
game can't be taken out of it by left and right; lifting it there would lift the talk with it. gameheard.py finds those lines: their words go on screen.
"""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from .common import NEW_FROM, die, fmt_ts, load_json, part_zero, project_dir, save_json, settings, update_project

V = 1
SR, FPS = 48000, 50
UNDER_DB = 5.0                # the game's voices end up this far under the room's
UP_DB = 26.0                  # never more than this
QUIET_UNDER, QUIET_UP = 20.0, 8.0     # all the rest of the game: towards this far under the room, at most so much
RUN_S = 0.5                   # a stretch without the room's voice, at least this long
KEEP_S = 0.20                 # this close to a word of the room nothing is lifted; the way up and down lies in it
LOUD_UNDER, LOUD_S = 11.0, 0.3        # a sound this near to the room's level, and this long, may be the room (a laugh nobody wrote down): left as it is
BRIDGE_S = 2.5                # a dialogue goes on over a pause this long
AROUND_S = 4.0                # a voice's level is taken from so much before and after it
STEP_OVER, PEAK_OVER = 2.0, 12.0      # a lifted step of 20 ms, its loudest sample: at most so far over the room's level (a shout and a bang are lifted less, for that moment)
LONG_S = 2400.0               # a recording longer than this: only what the edit takes of it
ROOM_S = 3.0                  # ... and so much around each piece
BLOCK_S = 600.0


# ---------------------------------------------------------------- is it wanted

def want(pdir, cfg=None):
    """'lift' | None for this video."""
    from .gamecam import game
    if not game(pdir, cfg):
        return None
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    own, all_ = p.get('game_voice'), (settings() if cfg is None else cfg).get('game_voice', 'lift')
    off = lambda w: w is False or str(w).lower() in ('as recorded', 'recorded', 'off', 'false', 'no')
    if own is not None:
        return None if off(own) else 'lift'
    if off(all_):
        return None
    return 'lift' if str(all_).lower() in ('always', 'true') or str(p.get('created') or '') >= NEW_FROM else None


def book(pdir):
    return load_json(Path(pdir) / 'voice' / 'game.json', {}) or {}


def _stat(f):
    st = Path(f).stat()
    return f'{st.st_size}-{st.st_mtime_ns // 1_000_000}'


def lifted(pdir, path, base):
    """The file with the game lifted for this recording, or None (not wanted, not made, or made from another sound than `base`, the one it would stand for)."""
    row = book(pdir).get(str(path))
    if not row or not Path(row['wav']).exists() or not want(pdir):
        return None
    try:
        return row['wav'] if row['base'] == str(base) and row['base_sig'] == _stat(base) else None
    except OSError:
        return None


def state(pdir):
    """What the sound of this video is made of, for whoever keeps a measurement of it (None: as it was recorded)."""
    have = book(pdir)
    if not have or not want(pdir):
        return None
    mine = {s['path']: s for s in (load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or []}
    return sorted(r['sig'] for path, r in have.items() if path in mine and lifted(pdir, path, _base(pdir, mine[path]))) or None


def can(pdir):
    from .gamecam import game
    return bool(game(pdir))


# ---------------------------------------------------------------- the measuring

def smooth(v, n):
    n = max(1, int(n))
    return np.convolve(np.pad(v, (n // 2, n - 1 - n // 2), mode='edge'), np.ones(n) / n, 'valid')


def speech(x, sr=16000, where=None):
    """True for every step of 20 ms in which somebody speaks, however quietly (16 kHz mono). where: the steps to look at, each stretch of them by itself (the
    finder remembers what it heard: after the room's loud talk it was deaf to the game for a whole minute)."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    n = sr // FPS
    k = len(x) // n
    out = np.zeros(k, bool)
    if k < 10:
        return out
    db = 10 * np.log10((x[:k * n].reshape(k, n) ** 2).mean(1) + 1e-10)
    up = np.interp(np.arange(len(x)), np.arange(k) * n + n / 2, -24.0 - np.clip(smooth(db, FPS), -75.0, -24.0))      # (everybody as loud as he who talks: the finder is deaf to a whisper)
    y = np.clip(x * (10 ** (up / 20)).astype(np.float32), -1, 1).astype(np.float32)
    for a, b in [(0, k)] if where is None else runs(where[:k]):
        for a in range(a * n, b * n, int(BLOCK_S * sr)):
            if len(z := y[a:min(b * n, a + int(BLOCK_S * sr))]) >= sr // 4:
                for r in get_speech_timestamps(z, VadOptions(min_silence_duration_ms=300, speech_pad_ms=60)):
                    out[(a + r['start']) // n:min(b, (a + r['end']) // n + 1)] = True
    return out


def runs(on):
    """[(from, to)] of the steps that are True."""
    e = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(np.int8), [0]])))
    return list(zip(e[::2], e[1::2]))


def _around(pw, on, n):
    """The mean strength of the steps that are `on`, in a window of n around each one (0 where there is none)."""
    w = np.ones(n)
    have = np.convolve(on.astype(np.float64), w, 'same')
    return np.where(have > 0.5, np.convolve(np.where(on, pw, 0.0).astype(np.float64), w, 'same') / np.maximum(have, 1.0), 0.0)


def unspoken(pw, room, room_db):
    """The steps in which nobody of the room is heard, in stretches that are long enough to lift."""
    loud = 10 * np.log10(smooth(pw, 5) + 1e-12) > room_db - LOUD_UNDER
    for a, b in runs(loud):                                 # (a bang, a door: the game's, and short; somebody of the room laughs longer)
        loud[a:b] = b - a >= LOUD_S * FPS
    near = _wide(room | loud, int(round(KEEP_S * FPS)))
    free = ~near
    for a, b in runs(free):
        if b - a < RUN_S * FPS:
            free[a:b] = False
    return free


def voices_at(db, said):
    """The level of the game's voices around every step: what three quarters of the spoken steps in AROUND_S before and after it stay under (a bang among them
    changes nothing), moving slowly. nan: nobody speaks near it."""
    from .gameheard import level
    n, step = len(db), FPS // 2
    at, got = np.arange(0, n + step, step), []
    for c in at:
        a, b = max(0, c - int(AROUND_S * FPS)), c + int(AROUND_S * FPS)
        got.append(level(10 ** (db[a:b][said[a:b]] / 10)))
    have = np.array([v is not None for v in got])
    if not have.any():
        return np.full(n, np.nan)
    out = np.interp(np.arange(n), at[have], np.array([v for v in got if v is not None], float))
    return out


def curve(pw, peak, room, talk, room_db):
    """How many dB each step of 20 ms is lifted. pw: its strength; peak: its loudest sample; room: the room talks there; talk: somebody speaks there
    (only what lies in `unspoken` counts: the game); room_db: the room's level."""
    n, k = len(pw), int(round(KEEP_S * FPS))
    db = 10 * np.log10(pw + 1e-12)
    free = unspoken(pw, room, room_db)
    said = talk & free
    level_ = voices_at(db, said)
    on = said.copy()                                        # a dialogue with its pauses
    last = None
    for a, b in runs(said):
        if last is not None and a - last <= BRIDGE_S * FPS:
            on[last:a] = True
        last = b
    on &= free
    up = np.nan_to_num(np.clip(room_db - UNDER_DB - level_, 0.0, UP_DB), nan=0.0)
    rest = free & ~on
    low = np.zeros(n)
    if rest.any():
        r = 10 * np.log10(_around(pw, rest, int(AROUND_S * FPS) + 1) + 1e-12)
        low = np.where(r < -110, 0.0, np.clip(room_db - QUIET_UNDER - r, 0.0, QUIET_UP))
        low = np.where(r < room_db - 50, low * np.clip((r - (room_db - 60)) / 10, 0, 1), low)      # (nothing but the silence of the recording: nothing to lift)
    g = np.where(on, up, low) * free
    w = np.hanning(2 * k + 1)                               # (reaches k - 1 steps: at the word itself nothing is left of it)
    g = np.convolve(g, w / w.sum(), 'same') * ~_wide(room, 2)
    most = np.minimum(room_db + STEP_OVER - 10 * np.log10(smooth(pw, 3) + 1e-12), min(-3.0, room_db + PEAK_OVER) - 20 * np.log10(peak + 1e-9))
    most = np.min(np.stack([np.pad(np.clip(most, 0.0, UP_DB), 2, mode='edge')[s:s + n] for s in range(5)]), 0)      # (quick: down before the bang, up again 60 ms after it)
    return np.minimum(g, smooth(most, 3))


def _wide(on, k):
    return np.convolve(on.astype(np.float64), np.ones(2 * k + 1), 'same') > 0.5


# ---------------------------------------------------------------- the file

def _needed(pdir, project, path):
    """[(from, to)] in the file's own seconds: what the video may take of it."""
    parts = [(float(s.get('in', 0.0)), float(s.get('in', 0.0)) + float(s['duration'])) for s in project['sources'] if s['path'] == path]
    if sum(b - a for a, b in parts) > LONG_S:
        tl = load_json(Path(pdir) / 'timeline.json') or {}
        mine = [(max(0.0, it['src_in'] - ROOM_S), it['src_out'] + ROOM_S) for it in (tl.get('tracks') or {}).get('V1') or [] if (tl['media'].get(it['media']) or {}).get('path') == path]
        parts = mine or parts
    out = []
    for a, b in sorted(parts):
        if out and a <= out[-1][1] + 0.5:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [tuple(x) for x in out]


def _pcm(path, a, d, rate_):
    """The sound of a file, left and right, in pieces of 20 s (an hour of it never lies in the memory). Both channels, always: ffmpeg makes ONE channel of decimal
    samples 3 dB too loud."""
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-ss', f'{a:.6f}', '-t', f'{d:.6f}', '-i', str(path), '-map', '0:a:0', '-vn', '-ac', '2', '-ar', str(rate_), '-f', 'f32le', '-'],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = rate_ * 2 * 4 * 20
    try:
        while buf := p.stdout.read(size):
            yield np.frombuffer(buf[:len(buf) // 8 * 8], np.float32).reshape(-1, 2)
    finally:
        p.stdout.close()
        p.wait()


def sounds_like_music(pdir, project, path):
    """[(from, to)] in the file's seconds where the game plays music (a car's radio sings: nobody lifts that), its dialogues left out."""
    from . import gamescan
    from .gameheard import lines
    scan = gamescan.fresh(pdir, 'scan.json') or {}
    said, out = lines(pdir), []
    for a, b, kind, _ in scan.get('sounds') or []:
        if kind != 'music' or any(y > a - 1 and x < b + 1 for x, y, _ in said):
            continue
        for s in project['sources']:
            if s['path'] == path and s['offset'] <= a < s['offset'] + s['duration']:
                out.append((a - part_zero(s), b - part_zero(s)))
    return out


def measured(pdir):
    """What the lift needs to know of the room: (its words as (from, to), its level in dB)."""
    from .gameheard import Ear
    ear = Ear(pdir, recorded=True)
    return ear.words, ear.room_db, ear


def _base(pdir, src):
    from .voice import base_of
    return base_of(pdir, {'path': src['path'], 'sound': src.get('sound')})


def prepare(pdir, quiet=False, again=False):
    """Lifts the game where this video wants it (kept: made again only when the pieces, the room's words or the sound under it changed). -> {recording: file}"""
    import soundfile as sf

    from .gameheard import marks
    pdir = Path(pdir)
    if not want(pdir) or not (pdir / 'audio16k.wav').exists() or not (pdir / 'transcript' / 'words.json').exists():
        return {}
    project, have, done = load_json(pdir / 'project.json'), book(pdir), {}
    first = {}
    for s in project['sources']:
        first.setdefault(s['path'], s)
    words = room_db = ear = None
    for n, (path, src) in enumerate(first.items(), 1):
        base = _base(pdir, src)
        if not Path(base).exists():
            continue
        spans = _needed(pdir, project, path)
        if words is None:
            words, room_db, ear = measured(pdir)
        if room_db is None or not spans:
            continue
        zero = [(float(s['offset']), float(s['offset']) + float(s['duration']), part_zero(s)) for s in project['sources'] if s['path'] == path]
        mine = [(a - z, b - z) for a, b in words for o, e, z in zero if o <= a < e]
        said = [(a - z, b - z) for a, b, _ in ear.said for o, e, z in zero if o <= a < e]
        sig = hashlib.md5(json.dumps([V, UNDER_DB, UP_DB, _stat(base), [[round(v, 2) for v in s] for s in spans], [[round(v, 2) for v in w] for w in mine]]).encode()).hexdigest()
        old = have.get(path) or {}
        if not again and old.get('sig') == sig and Path(old.get('wav') or '').exists():
            done[path] = old['wav']
            continue
        t0 = time.time()
        if not quiet:
            print(f"-> lifting the game's voices in {Path(path).name} ({fmt_ts(sum(b - a for a, b in spans))} of it) ...", flush=True)
        out = pdir / 'voice' / f'game-part-{n:02d}.flac'
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp, tunes = out.with_name(out.stem + '.tmp.flac'), sounds_like_music(pdir, project, path)
        at, up_s, before, after = 0, 0.0, [], []
        with sf.SoundFile(str(tmp), 'w', samplerate=SR, channels=2, subtype='PCM_16') as f:
            nothing = np.zeros((SR * 60, 2), np.int16)
            for a, b in spans:
                x16 = np.concatenate([x.mean(1) for x in _pcm(base, a, b - a, 16000)] or [np.zeros(0, np.float32)])
                k = len(x16) // 320
                if k < 10:
                    continue
                y = x16[:k * 320].reshape(k, 320)
                pw, peak = (y ** 2).mean(1), np.abs(y).max(1)
                room = marks(mine, k, 0.05, a)
                talk = (speech(x16, where=unspoken(pw, room, room_db)) | marks(said, k, -0.3, a)) & ~marks(tunes, k, 0.0, a)
                g = curve(pw, peak, room, talk, room_db)
                del x16, y
                up_s += float((g > 1).sum()) / FPS
                lines_ = talk & (g > 3)
                before.append(pw[lines_]), after.append(pw[lines_] * 10 ** (g[lines_] / 10))
                gap = int(round(a * SR)) - at
                while gap > 0:
                    f.write(nothing[:min(gap, len(nothing))])
                    gap -= min(gap, len(nothing))
                i, centre = 0, (np.arange(k) + 0.5) * (SR // FPS)
                for x in _pcm(base, a, b - a, SR):
                    up = np.interp(np.arange(i, i + len(x)), centre, g)
                    i += len(x)
                    f.write(np.clip(x * (10 ** (up / 20)).astype(np.float32)[:, None], -1.0, 1.0))
                at = int(round(a * SR)) + i
        tmp.replace(out)
        from .gameheard import level
        b0, a0 = level(np.concatenate(before) if before else None), level(np.concatenate(after) if after else None)
        have[path] = {'wav': str(out), 'sig': sig, 'base': str(base), 'base_sig': _stat(base), 'room_db': room_db, 'game_db': b0, 'lifted_db': a0, 'lifted_s': round(up_s, 1),
                      'spans': [[round(v, 3) for v in s] for s in spans], 'seconds': round(time.time() - t0, 1)}
        save_json(pdir / 'voice' / 'game.json', have)
        done[path] = str(out)
        if not quiet:
            print('   ' + told(have[path]), flush=True)
    return done


def told(row):
    """One recording's lift in plain words."""
    if row.get('game_db') is None:
        return f"nobody speaks in the game where the room is quiet; {row['lifted_s']:.0f} s of it a little louder"
    return (f"the game's voices: {row['room_db'] - row['game_db']:.0f} dB under the room's before, {row['room_db'] - row['lifted_db']:.0f} dB under them now "
            f"({row['lifted_s']:.0f} s lifted; the room's words are untouched; {row['seconds']:.0f} s of work)")


def undo(pdir):
    """As it was recorded, for this video: -> was there anything?"""
    pdir, was = Path(pdir), False
    for f in [*(pdir / 'voice').glob('game-part-*.flac'), pdir / 'voice' / 'game.json', *(pdir / 'resolve' / 'media').glob('voice-game-part-*.wav'), pdir / 'check' / 'edit-sound.wav']:
        if f.exists():
            was = was or f.name == 'game.json'
            try:
                f.unlink()
            except PermissionError:
                print(f'   ! {f.name} is open in another program: close it and say it again')
    return was


# ---------------------------------------------------------------- DaVinci Resolve

def for_resolve(src, out, spans):
    """The lifted sound as the WAV file Resolve plays (stereo, as long as the FLAC): only the needed stretches are written, the silence between them takes no
    room on the disk (a 3-hour stream: 100 to 200 MB instead of 2 GB)."""
    import struct

    import soundfile as sf
    with sf.SoundFile(str(src)) as f, open(out, 'wb') as o:
        _sparse(o)
        size = f.frames * 4
        if size + 36 >= 2 ** 32:
            die('the lifted game sound is too long for a WAV file (over 6 hours): python run.py gamevoice <project> --undo plays the recording itself')
        o.write(b'RIFF' + struct.pack('<I', size + 36) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 2, SR, SR * 4, 4, 16) + b'data' + struct.pack('<I', size))
        for a, b in spans:
            i, j = int(a * SR), min(f.frames, int(b * SR) + 1)
            if i >= j:
                continue
            f.seek(i), o.seek(44 + i * 4)
            while i < j:
                x = f.read(min(SR * 60, j - i), dtype='int16', always_2d=True)
                if not len(x):
                    break
                o.write(x.tobytes())
                i += len(x)
        o.truncate(44 + size)
    return out


def _sparse(f):
    """Windows: tells the disk that what is skipped is empty (elsewhere that is so by itself)."""
    import os
    if os.name != 'nt':
        return
    try:
        import ctypes
        import msvcrt
        from ctypes import wintypes
        ctypes.windll.kernel32.DeviceIoControl(wintypes.HANDLE(msvcrt.get_osfhandle(f.fileno())), 0x900C4, None, 0, None, 0, ctypes.byref(wintypes.DWORD()), None)
    except Exception:                                       # (then the file is as large as it is long)
        pass


def main():
    ap = argparse.ArgumentParser(prog='run.py gamevoice', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--check', action='store_true', help='only say how far the game lies under the room')
    ap.add_argument('--undo', action='store_true', help='as it was recorded (this video)')
    ap.add_argument('--again', action='store_true', help='make it once more')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    if not can(pdir):
        die('not a gaming video: there is no game to lift')
    if a.check:
        _, room, ear = measured(pdir)
        game = ear.usual()
        print(f'the room talks at {room} dB; ' + (f"the game's lines, where nobody talks over them, at {game:.0f} dB: {room - game:.0f} dB under it" if room is not None and game is not None else
                                                 'the game has no line with a subtitle that could be measured'))
        for r in book(pdir).values():
            print('lifted: ' + told(r))
        return
    if a.undo:
        was = undo(pdir)
        update_project(pdir, {'game_voice': 'as recorded'})
        print(f'-> {pdir.name}: the sound as it was recorded' + ('' if was else ' (nothing was lifted)') + '. Save or export it again to hear it')
        return
    if not want(pdir):
        update_project(pdir, {'game_voice': 'lift'})
    from . import voice
    voice.prepare(pdir, quiet=True)
    done = prepare(pdir, again=a.again)
    for r in book(pdir).values():
        print('-> ' + told(r))
    print(f"-> {len(done)} recording(s); the preview, the checks and Resolve use it. Back: python run.py gamevoice {pdir.name} --undo" if done else '-> nothing to lift')


if __name__ == '__main__':
    main()
