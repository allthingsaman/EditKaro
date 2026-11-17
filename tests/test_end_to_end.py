"""One tiny made-up video, start to end: ingest -> takes -> cut -> render -> export -> qa.

The other tests check the pieces one by one; this one runs the real commands on a 16-second video that
ffmpeg draws (a moving test picture and a tone), with a transcript written by hand that holds a
retake ("Ravan ne Sita ko uthaya aur... nahi", then the full line) and a long pause. No speech model,
no internet: about a minute. Skipped when ffmpeg isn't installed.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def W(text, s, e, p=0.95):
    return {'w': text, 's': round(s, 3), 'e': round(e, 3), 'p': p, 'part': 0}


def line(text, start, gap=0.08, dur=0.30, end='.'):
    out, t = [], start
    toks = text.split()
    for i, w in enumerate(toks):
        out.append(W(w + (end if i == len(toks) - 1 else ''), t, t + dur))
        t += dur + gap
    return out


def words_with_retake():
    """L1 intro; L2 take A (stops: "... aur nahi", no sentence end); 1.5 s pause; L3 take B (complete);
    a 2.0 s pause; L4 the next line. Recording 16 s."""
    return (line('Namaste dosto aaj hum Ramayana ki baat karenge', 1.0)
            + line('Ravan ne Sita ko uthaya aur nahi', 4.6, end='')
            + line('Ravan ne Sita ko uthaya aur Lanka le gaya', 8.0)
            + line('Ye kahani sabko pata hai', 13.0))


def run(*args, out_dir):
    env = dict(os.environ, EDITKARO_OUTPUT=str(out_dir), EDITKARO_ENCODER='x264')
    r = subprocess.run([sys.executable, str(ROOT / 'run.py'), *args], cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=900, env=env)
    return r.returncode, r.stdout + r.stderr


def make_video(path, seconds=16, rate=25):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=s=640x360:r={rate}:d={seconds}',
                    '-f', 'lavfi', '-i', f'sine=f=220:d={seconds}:sample_rate=48000', '-shortest',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(path)], check=True)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'no ffmpeg')
class EndToEnd(unittest.TestCase):
    def test_tiny_video_start_to_end(self):
        sys.path.insert(0, str(ROOT))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            video = d / 'raw take.mp4'
            make_video(video)
            out = d / 'output'
            code, log = run('ingest', str(video), '--name', 'tiny', '--no-transcribe', out_dir=out)
            self.assertEqual(code, 0, log)
            pdir = out / 'tiny'
            project = json.loads((pdir / 'project.json').read_text(encoding='utf-8'))
            self.assertFalse(project['vfr'], log)
            self.assertEqual(project['fps'], '25/1')
            self.assertTrue((pdir / 'audio16k.wav').exists())

            # the transcript, written by hand (the speech model is not part of this test)
            os.environ['EDITKARO_OUTPUT'] = str(out)
            from editkaro.transcribe import write_transcript
            write_transcript(pdir, words_with_retake(), project)
            (pdir / 'sounds.json').write_text(json.dumps({'v': 1, 'model': True, 'clap': [], 'cough': [],
                                                          'laughter': [], 'noise': [], 'music': []}), encoding='utf-8')

            code, log = run('takes', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            takes = json.loads((pdir / 'takes.json').read_text(encoding='utf-8'))
            retakes = [g for g in takes['groups'] if g['kind'] in ('RETAKE', 'RESTART')]
            self.assertEqual(len(retakes), 1, (pdir / 'takes.txt').read_text(encoding='utf-8'))
            g = retakes[0]
            self.assertEqual(list(g['takes']), ['A', 'B'])
            self.assertIn('nahi', g['takes']['A']['text'])
            self.assertIn('Lanka', g['takes']['B']['text'])
            self.assertIn('keep B', g['hint'])
            self.assertIn(g['id'], (pdir / 'takes.txt').read_text(encoding='utf-8'))

            # Claude's decision, scripted: keep B (and leave any other group as it is)
            decisions = [{'group': g['id'], 'keep': ['B'], 'reason': 'A stops halfway; B is complete', 'sure': True}]
            decisions += [{'group': x['id'], 'keep': 'all', 'reason': 'test', 'sure': True}
                          for x in takes['groups'] if x['id'] != g['id']]
            (pdir / 'cut.json').write_text(json.dumps({'decisions': decisions}), encoding='utf-8')
            code, log = run('cut', 'tiny', '--check', out_dir=out)
            self.assertEqual(code, 0, log)
            code, log = run('cut', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            # take A (4.6-7.2 s) is gone; nothing of it is in the timeline
            for it in tl['tracks']['V1']:
                self.assertFalse(it['src_in'] < 7.0 and it['src_out'] > 4.9, it)
            # the expected length, by the documented rules (pad 0.25 after a word, 0.15 before; lead 0.30,
            # tail 0.60; the 1.66 s pause before L4 shortened): [0.70, 4.21] + [7.85, 11.59] + [12.85, 15.42]
            # = 3.51 + 3.74 + 2.57 = 9.82 s; each edge rounded to the 25 fps frame grid (+-0.02 s)
            self.assertAlmostEqual(tl['duration'], 9.82, delta=0.121)
            review = (pdir / 'review.md').read_text(encoding='utf-8')
            self.assertIn('#1', review)
            self.assertIn('keep tiny', review)
            self.assertEqual(len([m for m in tl['markers'] if m['color'] == 'red']), 3)   # take A + head + tail

            code, log = run('render', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            dur = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                        'stream=duration', '-of', 'csv=p=0', str(pdir / 'clean.mp4')],
                                       capture_output=True, text=True).stdout)
            self.assertAlmostEqual(dur, tl['duration'], delta=1 / 25 + 1e-3)

            code, log = run('export', 'tiny', '--originals', out_dir=out)
            self.assertEqual(code, 0, log)
            for f in ('timeline.otio', 'timeline.xml', 'removed.otio'):
                self.assertTrue((pdir / 'resolve' / f).exists(), log)

            code, log = run('qa', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            self.assertIn('0 to fix', log)

            # keep #N brings take A back; the numbers stay the same
            rem = json.loads((pdir / 'removals.json').read_text(encoding='utf-8'))
            num = next(r['num'] for r in rem if r['group'] == g['id'])
            code, log = run('keep', 'tiny', str(num), out_dir=out)
            self.assertEqual(code, 0, log)
            code, log = run('cut', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            tl2 = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            self.assertGreater(tl2['duration'], tl['duration'] + 2.0)
            rem2 = json.loads((pdir / 'removals.json').read_text(encoding='utf-8'))
            self.assertEqual([r['num'] for r in rem2], [r['num'] for r in rem])
            self.assertTrue(next(r for r in rem2 if r['num'] == num)['restored'])


if __name__ == '__main__':
    unittest.main()
