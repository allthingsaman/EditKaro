"""0.9.0: built-in sounds made by code, a style card from the most-viewed videos, HDR noticed at ingest, contact sheets
of the footage, and vertical videos."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class BuiltInSounds(unittest.TestCase):
    def test_one_per_mood_made_once_and_only_when_no_folder_has_sounds(self):
        import soundfile as sf
        from editkaro import polish, synth
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(synth, 'CACHE', Path(d)):
                root = synth.folder()
                moods = sorted(p.name for p in root.iterdir() if p.is_dir())
                self.assertEqual(moods, sorted(synth.SOUNDS))
                for f in root.rglob('*.wav'):
                    x, sr = sf.read(f)
                    self.assertEqual(sr, 48000)
                    self.assertAlmostEqual(20 * np.log10(np.abs(x).max()), -3.0, delta=0.2)   # peak at -3 dBFS
                    self.assertLess(len(x) / sr, 2.5)                                          # short, as effects are
                stamp = (root / 'shock' / 'boom.wav').stat().st_mtime
                synth.folder()
                self.assertEqual((root / 'shock' / 'boom.wav').stat().st_mtime, stamp)        # made once
                empty = Path(d) / 'nothing'
                with mock.patch.object(polish, 'ROOT', empty / 'EditKaro'), \
                        mock.patch.object(polish, 'settings', return_value={}):
                    self.assertEqual(polish.folder('sounds'), root)                            # the last resort
                with mock.patch.object(polish, 'ROOT', empty / 'EditKaro'), \
                        mock.patch.object(polish, 'settings', return_value={'builtin_sounds': False}):
                    self.assertNotEqual(polish.folder('sounds'), root)
                mine = Path(d) / 'mine'
                (mine / 'funny').mkdir(parents=True)
                shutil.copy(root / 'funny' / 'boing.wav', mine / 'funny' / 'x.wav')
                with mock.patch.object(polish, 'settings', return_value={'sounds_folder': str(mine)}):
                    self.assertEqual(polish.folder('sounds'), mine)                            # yours win


class MostViewed(unittest.TestCase):
    def test_the_outliers_of_the_long_videos(self):
        from editkaro import style
        listing = '\n'.join(['a\tOld hit\t900\tnot_live\t1700000', 'b\tA short\t40\tnot_live\t9000000',
                             'c\tNormal\t800\tnot_live\t500000', 'd\tNormal 2\t700\tnot_live\t600000',
                             'e\tLive\t5000\twas_live\t800000', 'f\tNo views\t800\tnot_live\tNA',
                             'g\tBig\t1000\tnot_live\t1200000'])
        got = style.best_videos('x', 2, listing=listing)
        self.assertEqual([v['id'] for v in got], ['a', 'g'])                  # Shorts and unknown views left out
        self.assertEqual(got[0]['ratio'], round(1700000 / 800000, 1))         # x the channel's middle long video


class Hdr(unittest.TestCase):
    def test_hdr_told_by_its_colour_transfer(self):
        from editkaro.ingest import hdr_of
        self.assertEqual(hdr_of({'color_transfer': 'arib-std-b67'}), 'HLG')
        self.assertEqual(hdr_of({'color_transfer': 'smpte2084'}), 'HDR10 / HDR10+')
        self.assertIsNone(hdr_of({'color_transfer': 'bt709'}))
        self.assertIsNone(hdr_of({}))


@unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
class FootageSheets(unittest.TestCase):
    def test_a_picture_every_ten_seconds_with_its_words(self):
        from editkaro import look
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            (pdir / 'transcript').mkdir(parents=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=10:d=35',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(pdir / 'clean.mp4')], check=True)
            words = [{'w': w, 's': 10.0 + k * 0.4, 'e': 10.3 + k * 0.4} for k, w in enumerate('yahan button dabao.'.split())]
            (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
            (pdir / 'transcript' / 'sentences.json').write_text(json.dumps([{'n': 1, 'i0': 0, 'i1': 2, 'text': 'x'}]))
            (pdir / 'timeline.json').write_text(json.dumps({'fps': '10/1', 'tracks': {'V1': [
                {'rec_in': 0.0, 'rec_range': [0.0, 35.0]}]}, 'duration': 35.0}))
            (pdir / 'project.json').write_text(json.dumps({'genre': 'tutorial'}))
            sheets = look.make(pdir, quiet=True)
            self.assertEqual(len(sheets), 1)
            index = (pdir / 'look' / 'index.txt').read_text()
            self.assertIn('4 pictures', index)
            self.assertIn('0:10.0  L1 "yahan button dabao."', index)
            self.assertIn('look/sheet-*.jpg', look.line_for_planners(pdir))
            shutil.rmtree(pdir / 'look')
            self.assertIn('python run.py look p', look.line_for_planners(pdir))     # a tutorial: look first
            (pdir / 'project.json').write_text(json.dumps({'genre': 'review'}))
            self.assertIsNone(look.line_for_planners(pdir))                          # a review: the words are enough


if __name__ == '__main__':
    unittest.main()
