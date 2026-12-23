"""EK-020: the edges of every placed clip (a flash of another shot, a black frame) and the same shot in two places
(editkaro/clipedges.py, `broll --place`). All videos are made up here by ffmpeg."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import clipedges as ce  # noqa: E402

BANDS = 'smptehdbars=s=320x180:r=25'            # three "shots" that look nothing like each other
CARD = 'testsrc2=s=320x180:r=25'
ROOM = 'gradients=s=320x180:r=25:c0=0x204080:c1=0xe0c040:x0=0:y0=0:x1=320:y1=180:speed=0.00001:seed=3'


def film(path, *shots, vf='null', rate=25):
    """A video of these shots one after the other: (ffmpeg source, seconds) each."""
    args = []
    for src, sec in shots:
        args += ['-f', 'lavfi', '-t', str(sec), '-i', src]
    joined = ''.join(f'[{k}:v]format=yuv420p,setsar=1[v{k}];' for k in range(len(shots)))
    joined += ''.join(f'[v{k}]' for k in range(len(shots))) + f'concat=n={len(shots)}:v=1[c];[c]{vf}[o]'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *args, '-filter_complex', joined, '-map', '[o]', '-r', str(rate),
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(path)], check=True)
    return path


def edit(*clips, fps='25/1'):
    """A timeline with these clips on V2: (plan id, file, src_in, rec_f, len_f)."""
    media = {f'a{k}': {'path': str(p), 'kind': 'asset', 'asset': f'yt:{Path(p).stem}', 'fps': '25/1', 'offset': 10.0}
             for k, (_, p, *_r) in enumerate(clips)}
    v2 = [{'media': f'a{k}', 'src_in': a, 'src_out': round(a + n / 25, 3), 'rec_f': f, 'len_f': n, 'rec_in': f / 25,
           'plan': i, 'layout': 'full', 'still': False} for k, (i, _p, a, f, n) in enumerate(clips)]
    return {'fps': fps, 'width': 640, 'height': 360, 'media': media, 'tracks': {'V2': v2}}


class TheCuts(unittest.TestCase):
    """What counts as a cut in a run of small pictures."""

    def pictures(self, *runs):
        rng = np.random.default_rng(5)
        looks = {c: rng.integers(0, 256, (90 // 5, 160 // 5, 3)).repeat(5, 0).repeat(5, 1) for c in 'abcdefgh'}
        looks['w'] = np.full((90, 160, 3), 250)
        return np.concatenate([np.repeat(looks[c][None], n, 0) for c, n in runs]).astype(np.uint8)

    def test_one_cut_and_two_close_together(self):
        self.assertEqual(ce.cuts(self.pictures(('a', 20), ('b', 20)), 25), [20])
        self.assertEqual(ce.cuts(self.pictures(('a', 20), ('b', 2), ('c', 20)), 25), [20, 22])   # a flash of 2 frames

    def test_a_blast_and_a_drawn_film_are_not_cuts(self):
        self.assertEqual(ce.cuts(self.pictures(('a', 20), ('w', 2), ('a', 20)), 25), [])          # white, then back
        drawn = self.pictures(*[(c, 8) for c in 'abcdefgh'])                                       # a new drawing every
        self.assertEqual(ce.cuts(drawn, 60), [])                                                   # 8 frames (60 fps)


class TheEdges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.src = film(cls.d / 'trailer.mp4', (CARD, 2), (BANDS, 4), (ROOM, 2))       # cuts at 2.0 and 6.0 s
        cls.fade = film(cls.d / 'fade.mp4', ('color=black:s=320x180:r=25', 1), (BANDS, 4), ('color=black:s=320x180:r=25', 1))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tidy(self, *clips, credits=None):
        t = edit(*clips)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'broll').mkdir()
            said = ce.tidy(Path(d), t, credits if credits is not None else [])
            self.sheets = len(list((Path(d) / 'broll').glob('all-clips-*.jpg')))
        return t['tracks']['V2'], '\n'.join(said)

    def test_a_clean_clip_is_not_touched(self):
        v, said = self.tidy(('P1', self.src, 2.4, 100, 75))
        self.assertEqual((v[0]['src_in'], v[0]['src_out'], v[0]['rec_f'], v[0]['len_f']), (2.4, 5.4, 100, 75))
        self.assertNotIn('P1', said)
        self.assertEqual(self.sheets, 1)                                    # one sheet of all picks

    def test_a_flash_at_the_start_or_the_end_moves_the_clip(self):
        credits = [{'item': 'P1', 'source_time': [11.8, 14.8], 'clean': [4.0, 7.0]}, {'item': 'P2'}]
        v, said = self.tidy(('P1', self.src, 1.8, 100, 75), ('P2', self.src, 3.2, 400, 75), credits=credits)
        self.assertAlmostEqual(v[0]['src_in'], 2.0, places=2)               # 0.2 s of the shot before
        self.assertAlmostEqual(v[0]['src_out'], 5.0, places=2)
        self.assertEqual((v[0]['rec_f'], v[0]['len_f']), (100, 75))         # its place in the edit stays
        self.assertLessEqual(v[1]['src_out'], 6.0)                          # 0.2 s of the shot after
        self.assertGreater(v[1]['src_out'], 5.9)
        self.assertIn('P1 (0.2 s at its start)', said)
        self.assertIn('P2 (0.2 s at its end)', said)
        self.assertEqual([round(x, 2) for x in credits[0]['source_time']], [12.0, 15.0])   # the credit follows

    def test_no_more_of_another_shot_to_make_room(self):
        """It begins with 0.6 s of the shot before (too long for a flash, so chosen) and ends on a flash: moving it back
        would show a second of that shot."""
        v, _ = self.tidy(('P1', self.src, 1.4, 100, 120))                   # 1.4-6.2 s
        self.assertEqual((v[0]['src_in'], v[0]['rec_f']), (1.4, 100))
        self.assertLessEqual(v[0]['src_out'], 6.0)
        self.assertEqual(v[0]['len_f'], 115)

    def test_black_frames_count_too(self):
        v, said = self.tidy(('P1', self.fade, 0.8, 100, 75), ('P2', self.fade, 2.2, 400, 75))
        self.assertAlmostEqual(v[0]['src_in'], 1.0, places=2)
        self.assertLessEqual(v[1]['src_out'], 5.0)
        self.assertIn('black', said)

    def test_a_shot_too_short_for_its_place_makes_the_clip_shorter(self):
        v, said = self.tidy(('P1', self.src, 1.8, 100, 110), ('P2', self.src, 2.5, 600, 50))    # 4.4 s of a 4 s shot
        self.assertAlmostEqual(v[0]['src_in'], 2.0, places=2)
        self.assertLessEqual(v[0]['src_out'], 6.0)
        self.assertEqual((v[0]['rec_f'], v[0]['len_f']), (100, 100))
        self.assertIn('shorter', said)

    def test_but_not_when_his_face_would_flash_before_the_next_clip(self):
        v, said = self.tidy(('P0', self.src, 2.5, 50, 50), ('P1', self.src, 1.8, 100, 110), ('P2', self.src, 2.5, 210, 50))
        self.assertEqual((v[1]['src_in'], v[1]['rec_f'], v[1]['len_f']), (1.8, 100, 110))
        self.assertRegex(said, r'NOTE P1 .*too short')                      # named, for another moment

    def test_a_quick_burst_with_a_cut_in_it_is_meant(self):
        v, said = self.tidy(('P1', self.src, 1.7, 100, 18))                 # 0.72 s, the cut 0.3 s into it
        self.assertEqual(v[0]['src_in'], 1.7)
        self.assertNotIn('P1', said)

    def test_what_was_read_is_remembered(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'broll').mkdir()
            a, b = edit(('P1', self.src, 1.8, 100, 75)), edit(('P1', self.src, 1.8, 100, 75))
            ce.tidy(Path(d), a, [])
            with mock.patch.object(ce, 'read', side_effect=AssertionError('read again')):
                ce.tidy(Path(d), b, [])
            self.assertEqual(a['tracks']['V2'], b['tracks']['V2'])

    def test_a_file_that_cannot_be_read_stays_as_it_is(self):
        bad = self.d / 'bad.mp4'
        bad.write_bytes(b'x')
        v, _ = self.tidy(('P1', bad, 1.0, 100, 75))
        self.assertEqual(v[0]['src_in'], 1.0)


class TheSameShotTwice(unittest.TestCase):
    def test_from_two_uploads(self):
        """The trailer's shot from another channel: smaller, darker, with black bars and at another second."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            one = film(d / 'one.mp4', (CARD, 1), (BANDS, 4))
            two = film(d / 'two.mp4', (ROOM, 2), (BANDS, 4), vf='scale=200:-2,eq=brightness=-0.05,scale=320:134,pad=320:180:0:23')
            three = film(d / 'three.mp4', (ROOM, 4))
            t = edit(('P1', one, 1.5, 100, 50), ('P2', three, 1.0, 300, 50), ('P3', two, 3.0, 900, 50))
            (d / 'broll').mkdir()
            said = '\n'.join(ce.tidy(d, t, []))
        self.assertIn('the same shot twice: P1 (0:04.0) and P3 (0:36.0)', said)
        self.assertNotIn('P2', said)

    def test_one_clip_running_on_is_not_twice(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            one = film(d / 'one.mp4', (BANDS, 6))
            t = edit(('P1', one, 1.0, 100, 50), ('P2', one, 3.0, 150, 50))       # the next seconds, right after it
            (d / 'broll').mkdir()
            self.assertNotIn('same shot', '\n'.join(ce.tidy(d, t, [])))


class InPlace(unittest.TestCase):
    def test_broll_place_checks_every_clip(self):
        from tests.test_editkaro import BrollPlaceProject
        from editkaro import assets, broll
        case = BrollPlaceProject('test_place_and_replace')
        for on in (True, False):
            with tempfile.TemporaryDirectory() as d:
                pdir = case.project(d)
                (pdir / 'mine').mkdir()
                film(pdir / 'mine' / 'P1.mp4', (CARD, 0.2), (BANDS, 5))
                with mock.patch.object(assets, 'library', return_value=Path(d) / 'lib'), \
                        mock.patch('editkaro.broll.settings', return_value={'style': 'none-such', 'clip_edges': on}):
                    t = broll.place(pdir, quiet=True)
                p1 = next(x for x in t['tracks']['V2'] if x['plan'] == 'P1')
                self.assertAlmostEqual(p1['src_in'], 0.2 if on else 0.0, places=2)
                saved = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
                self.assertEqual(next(x for x in saved['tracks']['V2'] if x['plan'] == 'P1')['src_in'], p1['src_in'])


if __name__ == '__main__':
    unittest.main()
