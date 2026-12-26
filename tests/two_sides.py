"""EK-036, for the tests: small made-up recordings of one talk, in parts. Every picture carries its own number and the number of its
file (32 black and white fields), so a test can read from the finished edit which picture of which file is seen."""
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import alongside as al
from editkaro.transcribe import write_transcript

SR = al.SR
W, H = 320, 180
COLS, ROWS = 8, 4                                       # 32 fields of 40 x 45 points


def coded(n, tag):
    """The picture with number n of file `tag`: 20 fields for the number, 4 for the file, 8 to check them."""
    bits = [(n >> k) & 1 for k in range(20)] + [(tag >> k) & 1 for k in range(4)]
    check = sum(b << (k % 8) for k, b in enumerate(bits)) % 251
    bits += [(check >> k) & 1 for k in range(8)]
    return np.kron(np.array(bits, np.uint8).reshape(ROWS, COLS) * 200 + 28, np.ones((H // ROWS, W // COLS), np.uint8))


def read(img):
    """(picture number, file) of a grey picture made by `coded`, or None when it shows something else."""
    f = img.reshape(ROWS, H // ROWS, COLS, W // COLS)[:, 10:-10, :, 10:-10].mean(axis=(1, 3)).reshape(-1)
    if ((f > 70) & (f < 185)).any():
        return None
    bits = (f > 128).astype(int).tolist()
    n, tag = (sum(b << k for k, b in enumerate(part)) for part in (bits[:20], bits[20:24]))
    check = sum(b << (k % 8) for k, b in enumerate(bits[:24])) % 251
    return (n, tag) if check == sum(b << k for k, b in enumerate(bits[24:])) else None


def video(path, x, tag, fps=30):
    """A recording: the sound x (16 kHz) and as many numbered pictures. Its sound is kept as it is (PCM), so the tests know it to the sample."""
    import soundfile as sf
    path = Path(path)
    wav = path.with_suffix('.wav')
    sf.write(str(wav), x, SR, subtype='PCM_16')
    n = int(round(len(x) / SR * fps))
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-i', str(wav),
                          '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20', '-g', '15', '-pix_fmt', 'yuv420p', '-c:a', 'pcm_s16le', str(path)],
                         stdin=subprocess.PIPE)
    for k in range(n):
        p.stdin.write(coded(k, tag).tobytes())
    p.stdin.close()
    p.wait()
    wav.unlink()
    return str(path)


def seen(path, fps=30):
    """What every picture of a video shows: [(number, file) or None]."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', f'fps={fps},scale={W}:{H},format=gray', '-f', 'rawvideo', '-'],
                       capture_output=True)
    return [read(a) for a in np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W)]


def pair(out, *args, private=(), talks=True):
    """`run.py pair` as he types it, in this process (out: the output folder). private: what is "found" on the screen. talks: does somebody
    talk where only the second recording ran (the made-up talk is no speech for the real check). -> (exit code, what it printed)"""
    import contextlib
    import io
    said = io.StringIO()
    find = mock.patch('editkaro.screenlook.find', side_effect=lambda scr, grab, **k: json.loads(json.dumps(list(private))))
    talk = mock.patch('editkaro.inparts.talk_s', side_effect=lambda src, a, b: b - a if talks else 0.0)
    with mock.patch('editkaro.common.OUTPUT', Path(out)), mock.patch('editkaro.ingest.OUTPUT', Path(out)), find, talk, \
            mock.patch.object(sys, 'argv', ['pair', *map(str, args)]), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            al.main()
            code = 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1 if e.code else 0
    return code, said.getvalue()


class Once:
    """`lineup.pair_of` that looks at two files once for all tests of a class (the same recordings again and again). looked: how often `pair`
    asked for a pair."""

    def __init__(self):
        from editkaro import lineup
        self.real, self.kept, self.looked = lineup.pair_of, {}, 0

    def __call__(self, a, b, fps, same=()):
        self.looked += 1
        key = (a.src['path'], b.src['path'], fps, tuple(map(tuple, same)))
        if key not in self.kept:
            self.kept[key] = self.real(a, b, fps, same)
        return json.loads(json.dumps(self.kept[key], default=float))


def words(rows, sources=None):
    """[("what is said", from)] in recording time -> the words, 0.3 s each."""
    out = []
    for text, t in rows:
        toks = text.split()
        for k, w in enumerate(toks):
            part = max([i for i, s in enumerate(sources or [{'offset': 0}]) if t >= s['offset'] - 1e-6], default=0)
            out.append({'w': w + ('.' if k == len(toks) - 1 else ''), 's': round(t, 3), 'e': round(t + 0.3, 3), 'p': 0.95, 'part': part})
            t += 0.4
    return out


def cut(pdir, rows, remove=()):
    """The transcript written by hand, then `takes` and `cut` with these stretches taken out (recording time). -> timeline.json"""
    pj = json.loads((pdir / 'project.json').read_text(encoding='utf-8'))
    write_transcript(pdir, words(rows, pj['sources']), pj)
    (pdir / 'sounds.json').write_text(json.dumps({'v': 1, 'model': True, 'clap': [], 'cough': [], 'laughter': [], 'noise': [], 'music': []}))
    return decide(pdir, remove)


def decide(pdir, remove=()):
    """`takes` and `cut` on the transcript as it is."""
    import contextlib
    import io
    from editkaro import cut as cutter
    from editkaro import takes
    with contextlib.redirect_stdout(io.StringIO()):
        takes.run(pdir, quiet=True, actions=[])
        got = json.loads((pdir / 'takes.json').read_text(encoding='utf-8'))
        (pdir / 'cut.json').write_text(json.dumps({
            'decisions': [{'group': g['id'], 'keep': 'all', 'reason': 'test', 'sure': True} for g in got['groups']],
            'extra_removals': [{'range': list(r), 'reason': 'test', 'said_once_ok': 'test', 'edge_ok': 'test'} for r in remove]}))
        cutter.run(pdir)
    return json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
