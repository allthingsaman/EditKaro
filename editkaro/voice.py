"""Voice cleanup (0.10.0): a recording made in a noisy place (outside a cinema, on a street) gets its voice cleaned.

    python run.py voice <project>            measure every recording, clean the noisy ones (render does this itself)
    python run.py voice <project> --check    only measure
    python run.py voice <project> --again    clean again (after changing a setting)

How it decides: for each recording file, the voice's level against the background between your words. Below
`voice_clean_below_db` (15 dB) the file counts as noisy (the owner's theatre recording: 5 dB; his room at home: 35 dB)
and is cleaned; a clean recording is left exactly as it was. settings "voice_clean": "auto" (default) | "always" |
"off" (the way back: nothing is cleaned).

How it cleans: the clipped peaks are repaired (ffmpeg adeclip), the level lowered 6 dB, then DPDFNet-8 48 kHz (Ceva,
Apache-2.0, 15 MB, downloaded the first time; the owner chose it by ear over DeepFilterNet3 and MossFormer2 in a blind
test, 25 Nov 2026) takes the noise out; then the cleaned voice is set back to the loudness your voice had, so a cleaned
part is as loud as the rest. "voice_clean_limit_db": a number (e.g. 20) keeps some background (at most that many dB
less), null (default) removes as much as it can. The cleaned sound is output/<project>/voice/part-NN.wav (as long as
the recording, from its first second); render, the preview and the Resolve edit copies use it instead of the
recording's own sound. Your recording itself is never changed.

The model runs here with onnxruntime and numpy (the same steps as Ceva's own `dpdfnet` package, which also needs
librosa: not needed for this).
"""
import argparse
import json
import subprocess
import time
import urllib.request
from pathlib import Path

import numpy as np

from . import card as hw
from .common import CACHE, die, fmt_ts, load_json, part_zero, project_dir, save_json, settings

SR = 48000
MODEL = 'dpdfnet8_48khz_hr'
MODEL_URL = ('https://huggingface.co/Ceva-IP/DPDFNet/resolve/dd6818d00f50c836fed43a6243ebe49116de5964/'
             f'onnx/{MODEL}.onnx')                           # a fixed version (checked 2026-11-25)
MODEL_SIZE = '15 MB'
NOISY_BELOW_DB = 15.0          # voice less than this above the background between words: noisy
PRE_GAIN_DB = -6.0             # room for the repaired peaks
GAP_MIN_S = 0.4                # a pause between words at least this long shows the background
NOISY_FRAME_OFFSET = 4         # (Ceva's code: the output runs 4 hops ahead of the input; for the limit's blend)


# ---------------------------------------------------------------- measuring

def _parts(pdir):
    project = load_json(pdir / 'project.json', {}) or {}
    return project.get('sources') or []


def measure(pdir):
    """[{'part', 'path', 'voice_db', 'background_db', 'margin_db', 'noisy'}] for every recording file, from the 16 kHz
    sound and the words (margin None when there are too few pauses to tell)."""
    import soundfile as sf
    words = load_json(pdir / 'transcript' / 'words.json') or []
    x, sr = sf.read(str(pdir / 'audio16k.wav'), dtype='float32')
    x = x if x.ndim == 1 else x.mean(1)
    below = float(settings().get('voice_clean_below_db', NOISY_BELOW_DB))
    out = []
    for k, s in enumerate(_parts(pdir), 1):
        a, b = float(s.get('offset', 0.0)), float(s.get('offset', 0.0)) + float(s['duration'])
        ws = [w for w in words if a <= w['s'] < b]
        voiced = [(w['s'], w['e']) for w in ws if w['e'] - w['s'] > 0.15]
        gaps = [(p['e'] + 0.05, q['s'] - 0.05) for p, q in zip(ws, ws[1:]) if q['s'] - p['e'] > GAP_MIN_S]
        v, g = _level(x, sr, voiced), _level(x, sr, gaps)
        margin = None if (v is None or g is None or len(gaps) < 4) else round(v - g, 1)
        out.append({'part': k, 'path': s['path'], 'voice_db': v, 'background_db': g, 'margin_db': margin,
                    'noisy': margin is not None and margin < below})
    return out


def _level(x, sr, spans):
    e = [float(np.mean(x[int(p * sr):int(q * sr)] ** 2)) for p, q in spans if q - p > 0.05]
    return round(10 * np.log10(np.median(e) + 1e-12), 1) if e else None


# ---------------------------------------------------------------- the model (Ceva's DPDFNet, run with numpy)

def model_file(quiet=False):
    path = CACHE / 'models' / f'{MODEL}.onnx'
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.onnx.part')
    for attempt in range(1, 4):
        try:
            if not quiet:
                print(f'   downloading the voice cleaner DPDFNet ({MODEL_SIZE}, first time only) ...', flush=True)
            with urllib.request.urlopen(MODEL_URL, timeout=60) as r, open(tmp, 'wb') as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.replace(path)
            return path
        except Exception as e:
            if not quiet:
                print(f'   ! download failed ({type(e).__name__}); retry {attempt}/3', flush=True)
            time.sleep(3 * attempt)
    die('could not download the voice cleaner; check the internet connection and run it again')


def vorbis_window(n):
    i = np.arange(n)
    s = np.sin(0.5 * np.pi * (i + 0.5) / (n / 2))
    return np.sin(0.5 * np.pi * s * s).astype(np.float32)


def stft(x, n, hop, win):
    """[frames, n/2+1] complex: centred frames, the edges mirrored (as librosa's stft with center=True)."""
    xp = np.pad(x, n // 2, mode='reflect')
    frames = 1 + (len(xp) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(frames)[:, None]
    return np.fft.rfft(xp[idx] * win[None, :], axis=1).astype(np.complex64)


def istft(spec, n, hop, win):
    """The inverse of stft (overlap-add, divided by the window's summed square), centre padding removed."""
    frames = spec.shape[0]
    y = np.zeros(n + hop * (frames - 1), np.float64)
    wss = np.zeros_like(y)
    blocks = np.fft.irfft(spec, n=n, axis=1) * win[None, :]
    for t in range(frames):
        y[t * hop:t * hop + n] += blocks[t]
        wss[t * hop:t * hop + n] += win.astype(np.float64) ** 2
    ok = wss > 1e-8
    y[ok] /= wss[ok]
    return y[n // 2:len(y) - n // 2].astype(np.float32)


def _exam(s):
    """EK-016: the made-up sound the cleaner is tried with on the processor and on the card (card.model): 2 s, step after
    step with its memory carried on, as it really runs."""
    rng = np.random.default_rng(7)
    t = np.arange(2 * SR) / SR
    x = 0.2 * np.sin(2 * np.pi * 180 * t) * (np.sin(2 * np.pi * 1.5 * t) > 0) + rng.normal(0, 0.03, len(t))
    return [_clean(s, x.astype(np.float32))]


def open_model(again=False, quiet=True):
    """The voice cleaner where it is faster on this computer (card.model). Never cut in pieces for several cores at once: it
    remembers the sound of the last minute, and a piece started 20 s early still came out different (docs/research.md)."""
    def options(ort):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        return opts
    return hw.model(model_file(quiet), 'voice', _exam, options, again)


def denoise(x, limit_db=None, quiet=True):
    """48 kHz mono float32 in, cleaned out (the same length)."""
    return _clean(open_model(quiet=quiet), x, limit_db, quiet)


def _clean(sess, x, limit_db=None, quiet=True):
    meta = sess.get_modelmeta().custom_metadata_map
    state = np.zeros(int(meta['state_size']), np.float32)
    ne, ns = int(meta['erb_norm_state_size']), int(meta['spec_norm_state_size'])
    state[:ne] = [float(v) for v in meta['erb_norm_init'].split(',')]
    state[ne:ne + ns] = [float(v) for v in meta['spec_norm_init'].split(',')]
    ins, outs = sess.get_inputs(), sess.get_outputs()
    n = int((ins[0].shape[-2] - 1) * 2)                     # the window: 20 ms (960 at 48 kHz)
    hop, win = n // 2, vorbis_window(n)
    spec = stft(np.pad(np.asarray(x, np.float32), (0, n)), n, hop, win)
    noisy = np.stack([spec.real, spec.imag], -1)[None].astype(np.float32)        # [1, T, F, 2]
    out = np.empty_like(noisy)
    t0 = time.time()
    for t in range(noisy.shape[1]):
        out[:, t:t + 1], state = sess.run([outs[0].name, outs[1].name],
                                          {ins[0].name: noisy[:, t:t + 1], ins[1].name: state})
        if not quiet and time.time() - t0 > 20:
            print(f'   {t / noisy.shape[1]:5.0%}', flush=True)
            t0 = time.time()
    if limit_db is not None:                                # keep some background: at most limit_db less
        alpha = float(10 ** (-float(limit_db) / 20))
        aligned = np.zeros_like(noisy)
        aligned[:, NOISY_FRAME_OFFSET:] = noisy[:, :-NOISY_FRAME_OFFSET]
        out = alpha * aligned + (1 - alpha) * out
    y = istft(out[0, ..., 0] + 1j * out[0, ..., 1], n, hop, win)
    y = np.concatenate([y[2 * n:], np.zeros(2 * n, np.float32)])                  # the model's delay
    return y[:len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y)))


# ---------------------------------------------------------------- cleaning a project

def _sig(src, limit):
    st = Path(src.get('sound') or src['path']).stat()   # (EK-029: "sound": two recordings at once, the better sound of both)
    return f"{st.st_size}-{int(st.st_mtime)}-{MODEL}-{limit}"


def _read_48k(path, track=None):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-map', f'0:a:{track or 0}', '-vn', '-ac', '1',
                        '-ar', str(SR), '-af', f'adeclip,volume={PRE_GAIN_DB}dB', '-f', 'f32le', '-'], capture_output=True)
    if r.returncode != 0:
        die(f'could not read the sound of {Path(path).name}')
    return np.frombuffer(r.stdout, np.float32).copy()


def _voiced_rms(x, spans):
    e = [float(np.mean(x[int(a * SR):int(b * SR)] ** 2)) for a, b in spans if b - a > 0.15]
    return float(np.sqrt(np.median(e))) if e else None


def prepare(pdir, quiet=False, again=False, only_measure=False):
    """Everything a recording's sound needs before it is used: a noisy voice cleaned (`clean`), EK-053: the game's voices lifted in a gaming video
    (gamevoice.py). Both are kept. -> {recording path: cleaned wav}"""
    done = clean(pdir, quiet, again, only_measure)
    if not only_measure:
        from . import gamevoice
        gamevoice.prepare(pdir, quiet)
    return done


def clean(pdir, quiet=False, again=False, only_measure=False):
    """Measure every recording; clean the noisy ones (cached: a file cleaned with the same settings is not cleaned
    again). -> {recording path: cleaned wav} (empty when nothing needs it or "voice_clean" is "off")."""
    import soundfile as sf
    cfg = settings()
    mode = str(cfg.get('voice_clean', 'auto')).lower()
    from .gamecam import game
    if game(pdir, cfg) and mode != 'always':            # EK-028: his voice and the game are one sound: cleaning takes the game out
        if not quiet:
            print('-> a gaming video: the voice is not cleaned (the game is on the same sound track and would go too)')
        return {}
    limit = cfg.get('voice_clean_limit_db')
    found = measure(pdir)
    vdir = pdir / 'voice'
    book = load_json(vdir / 'voice.json', {}) or {}
    if not quiet:
        for m in found:
            how = ('can\'t tell (too few pauses)' if m['margin_db'] is None else
                   f"your voice {m['margin_db']:.0f} dB above the background" + (': NOISY' if m['noisy'] else ''))
            print(f"-> part {m['part']} {Path(m['path']).name}: {how}")
    if only_measure:
        return {}
    if mode == 'off':
        if not quiet and any(m['noisy'] for m in found):
            print('   (voice_clean is "off": nothing is cleaned)')
        return {}
    words = load_json(pdir / 'transcript' / 'words.json') or []
    sources = _parts(pdir)
    done = {}
    for m, src in zip(found, sources):
        if not (m['noisy'] or mode == 'always'):
            continue
        if src['path'] in done:                         # 1.1.0: a file in two parts (moved lines) is cleaned once
            continue
        wav = vdir / f"part-{m['part']:02d}.wav"
        sig = _sig(src, limit)
        old = book.get(src['path']) or {}
        if not again and old.get('sig') == sig and wav.exists():
            done[src['path']] = str(wav)
            continue
        t = time.time()
        if not quiet:
            long = float(src.get('file_duration', src['duration']))
            print(f"-> cleaning the voice of part {m['part']} ({fmt_ts(long)}; about "
                  f"{max(1, int(long * 0.45))} s) ...", flush=True)
        x = _read_48k(src['sound']) if src.get('sound') else _read_48k(src['path'], src.get('mic_track'))
        y = denoise(x, limit, quiet)
        spans = []                                      # the words of this file, in file seconds (all its parts)
        for s2 in sources:
            if s2['path'] == src['path']:
                a, z = float(s2.get('offset', 0.0)), part_zero(s2)
                spans += [(w['s'] - z, w['e'] - z) for w in words if a <= w['s'] < a + float(s2['duration'])]
        before, after = _voiced_rms(x, spans), _voiced_rms(y, spans)
        gain = (before / after) * 10 ** (-PRE_GAIN_DB / 20) if before and after else 10 ** (-PRE_GAIN_DB / 20)
        y = (y * gain).astype(np.float32)                   # your voice as loud as it was (float: no clipping)
        vdir.mkdir(parents=True, exist_ok=True)
        sf.write(str(wav), y, SR, subtype='FLOAT')
        book[src['path']] = {'wav': str(wav), 'sig': sig, 'part': m['part'], 'margin_db_before': m['margin_db'],
                             'limit_db': limit, 'seconds': round(time.time() - t, 1)}
        save_json(vdir / 'voice.json', book)
        done[src['path']] = str(wav)
        if not quiet:
            print(f"   {wav.name} ({time.time() - t:.0f} s)", flush=True)
    return done


def sound_of(pdir, media):
    """The sound file to use for a timeline media: its cleaned voice (voice/part-NN.wav) when it has one, else
    its own file (EK-029: or the sound chosen from two recordings, alongside/together.wav, as long and in the same time).
    EK-053: a gaming video's with the game's voices lifted (gamevoice.py), when that was made from this very sound."""
    own = base_of(pdir, media)
    if media.get('kind') in (None, 'raw'):
        from .gamevoice import lifted
        return lifted(pdir, media['path'], own) or own
    return own


def base_of(pdir, media):
    """... before the game is lifted."""
    if media.get('kind') not in (None, 'raw'):
        return media['path']
    own = media['sound'] if media.get('sound') and Path(media['sound']).exists() else media['path']
    if str(settings().get('voice_clean', 'auto')).lower() == 'off':
        return own
    book = load_json(Path(pdir) / 'voice' / 'voice.json', {}) or {}
    wav = (book.get(media['path']) or {}).get('wav')
    return wav if wav and Path(wav).exists() else own


def resolve_sound(pdir, media, quiet=True):
    """0.14.0: a recording's cleaned voice, ready for DaVinci Resolve's voice track (A1) when Resolve reads the original
    files (Windows and Mac; Linux with --originals): resolve/media/voice-part-NN.wav, 48 kHz 16-bit stereo through the
    same limiter as the edit copies, so A1 sounds as it does from a Linux edit copy (a stereo file on Resolve's stereo
    track; the cleaned voice itself is mono float and may peak over full scale). The limiter's look-ahead is taken back
    (latency=1): the voice stays on the very sample it was said. None when the recording has no cleaned
    voice. Made again when the cleaned voice changes; when Resolve holds the old one open (Windows), it stays."""
    import os
    src = sound_of(pdir, media)
    if src == media['path']:
        return None
    src = Path(src)
    out = Path(pdir) / 'resolve' / 'media' / f'voice-{src.stem}.wav'
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return str(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + '.tmp.wav')
    from . import gamevoice
    if src.suffix == '.flac' and (row := gamevoice.book(pdir).get(media['path'])):      # EK-053: (16 bit and never over full scale: nothing to limit)
        gamevoice.for_resolve(src, tmp, row['spans'])
    else:
        r = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(src), '-ac', '2', '-af',
                            'alimiter=limit=0.97:level=false:latency=1', '-c:a', 'pcm_s16le', '-ar', str(SR), str(tmp)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0:
            tmp.unlink(missing_ok=True)
            print(f'   ! the cleaned voice could not be made ready for Resolve ({r.stderr.strip()[-200:]}): Resolve plays '
                  'the recording\'s own sound')
            return str(out) if out.exists() else None
    try:
        os.replace(tmp, out)
    except PermissionError:                             # Windows: Resolve has the earlier one open
        tmp.unlink(missing_ok=True)
        print(f'   ! {out.name} is open in DaVinci Resolve: it keeps the voice as it was cleaned before. Close Resolve '
              'and run export again for the new one.')
        return str(out)
    if not quiet:
        print(f'   {out.name}: the cleaned voice for Resolve\'s voice track')
    return str(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--check', action='store_true', help='only measure')
    ap.add_argument('--again', action='store_true', help='clean again')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    done = prepare(pdir, again=a.again, only_measure=a.check)
    if not a.check:
        print(f'-> {len(done)} recording(s) with a cleaned voice' + (f' in {pdir / "voice"}/' if done else '')
              + '; render, the preview and the edit copies use it')


if __name__ == '__main__':
    main()
