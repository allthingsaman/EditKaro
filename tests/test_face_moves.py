"""EK-030 phase 2: how his face gets large in a gaming video: the whole picture glides, jumps or creeps to his webcam and comes back
to exactly the normal picture. Made-up reactions, a tiny made-up video; no model.

    python run.py test -k face_moves
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import facemoves as fm, gameviews as gv  # noqa: E402
from tests.test_gaming_views import CAM, react, timeline  # noqa: E402

FPS = Fraction(60)
AUTO = mock.patch.object(gv, 'moves', lambda *_: True)


def setUpModule():
    AUTO.start()


def tearDownModule():
    AUTO.stop()


def look(t, happy=0.0, shock=0.0):
    return {'t': t, 'face': [0.8, 0.4, 0.1, 0.2], 'ex': {'happiness': happy, 'surprise': shock}, 'hands': []}


def moments(rs, tl=None, shut=(), samples=(), fails=()):
    face, scan = {'samples': list(samples), 'fps': 8}, {'shows': [], 'fps': 4.0, 'dark': [], 'sounds': []}
    with mock.patch.object(gv.gaming, 'reactions', lambda *_: rs), mock.patch.object(gv, 'near_words', lambda *_: []), \
            mock.patch.object(gv, 'closed', lambda *_: list(shut)), mock.patch('editkaro.gamecut.fails', lambda *_: list(fails)), \
            mock.patch.object(gv, 'story_rows', lambda *_: []), mock.patch('editkaro.gamescan.fresh', lambda _, name: face if name == 'face.json' else scan):
        return gv.moments(Path('.'), tl or timeline(), {'sources': []})


class HowItMoves(unittest.TestCase):
    def test_a_glide_starts_and_ends_slowly(self):
        s = fm.scales('glide', 120, FPS, 1.7)
        self.assertLess(s[0], 1.001)
        self.assertLess(s[-1], 1.001)
        step = np.diff(s)
        there = round(fm.IN_S * 60)
        self.assertTrue(np.all(step[:there] > 0))
        self.assertGreater(step[:there].max(), 4 * step[0])                      # (never at one speed)
        self.assertAlmostEqual(s[there], 1.7, delta=0.01)
        self.assertAlmostEqual(s.max(), 1.7 * (1 + fm.MORE), delta=0.02)         # it goes on creeping closer while it stays
        self.assertTrue(np.all(step[-round(fm.OUT_S * 60) + 1:] < 0))

    def test_a_jump_is_there_in_one_picture_and_gone_in_one(self):
        s = fm.scales('jump', 60, FPS, 2.0)
        self.assertAlmostEqual(s[0], 2.0)
        self.assertGreater(s[-1], 2.0)

    def test_a_creep_is_there_when_it_happens(self):
        s = fm.scales('creep', 200, FPS, 1.8, arrive=150)
        self.assertLess(s[10], 1.02)
        self.assertLess(s[75], 1.5)
        self.assertAlmostEqual(s[150], 1.8, delta=0.01)
        self.assertTrue(np.all(np.diff(s[:150]) > 0))
        self.assertLess(np.diff(s[:150]).max(), 0.012)                           # slow all the way

    def test_a_cut_right_after_it_brings_the_picture_back(self):
        self.assertGreater(fm.scales('glide', 90, FPS, 1.7, cut_after=True)[-1], 1.7)
        tl = timeline(pieces=[(0.0, 10.0), (20.0, 40.0)])                        # cut at 10 s (25 a second)
        self.assertEqual(gv.until(tl, 220, 25), (30, True))                      # it would end 0.2 s before the cut: it stays
        self.assertEqual(gv.until(tl, 230, 25), (20, True))                      # ... 0.2 s after it: it ends at the cut
        self.assertEqual(gv.until(tl, 100, 50), (50, False))
        on = timeline(pieces=[(0.0, 10.0), (10.0, 40.0)])                        # two pieces, but the recording just goes on
        self.assertEqual(gv.until(on, 220, 25), (25, False))

    def test_never_outside_the_picture_and_his_webcam_stays_in_it(self):
        for cam in (CAM, {'x': 0, 'y': 0, 'w': 300, 'h': 220}, {'x': 1000, 'y': 520, 'w': 280, 'h': 200}, {'x': 500, 'y': 300, 'w': 200, 'h': 150}):
            s = fm.scale_of(cam, 1280, 720, 0.5)
            self.assertTrue(fm.TIMES[0] <= s <= fm.TIMES[1])
            fx, fy = fm.target(cam, 1280, 720, s)
            self.assertTrue(0 <= fx <= 1280 and 0 <= fy <= 720, (fx, fy))        # (a point inside it stays: no edge is ever seen)
            x0, y0, x1, y1 = fm.cam_at(cam, 1280, 720, s)
            self.assertTrue(-1e-6 <= x0 < x1 <= 1 + 1e-6 and -1e-6 <= y0 < y1 <= 1 + 1e-6)
            self.assertAlmostEqual((y1 - y0) * 720, cam['h'] * s, delta=0.5)

    def test_a_line_of_the_game_stays_when_it_is_not_over_his_face(self):
        clear = fm.readable(CAM, 1280, 720, 1.67)
        self.assertTrue(clear([0.4, 0.88, 0.6, 0.92]))
        x0, y0, x1, y1 = fm.cam_at(CAM, 1280, 720, 1.67)
        self.assertFalse(clear([0.4, (y0 + y1) / 2, 0.9, (y0 + y1) / 2 + 0.04]))
        self.assertFalse(clear(None))


class WhichOne(unittest.TestCase):
    def test_what_code_offers(self):
        slow = [look(9.0 + k / 8, happy=min(1.0, 0.1 * k)) for k in range(16)]
        fast = [look(9.0 + k / 8, shock=0.0 if k < 8 else 0.9) for k in range(16)]
        self.assertEqual(fm.offer(react(10.0, 11.0), slow, 1 / 8), 'glide')
        self.assertEqual(fm.offer(react(10.0, 11.0, 'shock'), fast, 1 / 8), 'jump')
        self.assertEqual(fm.offer(react(10.0, 11.0, 'fail'), fast, 1 / 8, [(8.0, 9.5, 'wasted')]), 'jump')
        self.assertEqual(fm.offer(react(10.0, 11.0, 'fail'), slow, 1 / 8, [(8.0, 9.5, 'wasted')]), 'glide')
        self.assertEqual(fm.offer(react(10.0, 11.0, 'shock'), fast, 1 / 8, [(12.0, 14.0, 'wasted')]), 'creep')   # he saw it coming

    def test_a_creep_needs_room_before_it(self):
        free, = moments([react(30.0, 31.0, 'shock')], fails=[(32.0, 34.0, 'wasted')])
        self.assertEqual(free['offer'], 'creep')
        self.assertAlmostEqual(free['t'] - free['creep'][0], fm.CREEP_S, delta=0.01)
        near, = moments([react(30.0, 31.0, 'shock')], shut=[(20.0, 29.8, 'story')], fails=[(32.0, 34.0, 'wasted')])
        self.assertEqual((near['offer'], near.get('creep')), ('jump', None))

    def test_two_laughs_with_a_lively_face_between_them_are_one(self):
        between = [look(11.0 + k / 8, happy=0.7) for k in range(24)]
        a, b = moments([react(10.0, 11.0), react(13.0, 14.0)], samples=between)[:2]
        self.assertAlmostEqual(a['b'] - a['a'], 4.6, delta=0.05)
        self.assertEqual(b['why'], 'one with F01')
        a, b = moments([react(10.0, 11.0), react(13.0, 14.0)], samples=[look(11.0 + k / 8, happy=0.05) for k in range(24)])[:2]
        self.assertLess(a['b'], 11.5)
        self.assertEqual(b['why'], 'another one is too close')
        self.assertEqual(gv.with_move(dict(a, own=[9.8, 11.4], b=14.4), 'large', True)['b'], 11.4)      # (the big one: only the first)

    def test_three_a_minute_and_six_seconds_apart(self):
        got = moments([react(t, t + 0.6) for t in (5, 12, 19, 26, 90)])
        self.assertEqual(sum(1 for m in got if not m['why']), 4)
        self.assertEqual(sum(1 for m in got if m['why'] == 'already 3 within a minute'), 1)

    def test_a_clear_smile_is_a_maybe(self):
        smile = [look(10.5, happy=0.99)] + [look(13.5 + k / 8, happy=0.9) for k in range(8)] + [look(50.0 + k / 8, happy=0.85) for k in range(8)]
        got = moments([react(10.0, 11.0)], samples=smile)
        self.assertEqual([(m['id'], m.get('maybe', False)) for m in got], [('F01', False), ('M02', True)])     # (13.5 s is too near to F01)
        self.assertEqual(gv.chosen(Path('.'), timeline(), {'faces': {'F01': 'no'}}, got), [])
        yes, = gv.chosen(Path('.'), timeline(), {'faces': {'F01': 'no', 'M02': 'asked'}}, got)
        self.assertEqual((yes['id'], yes['move']), ('M02', 'glide'))


class HisGamingCard(unittest.TestCase):
    """EK-037: numbers from gaming videos he likes, each only after his yes (stylekinds.in_use says which)."""
    CARD = {'face_per_min': 1.0, 'face_apart_s': 10.0, 'face_s': [1.6, 4.0], 'face_times': 1.6, 'jump_more': 1.3, 'glide_s': 0.2, 'out_s': 0.5, 'creep_s': 3.5, 'move_laugh': 'jump'}

    def moments(self, card, *a, **k):
        with mock.patch.object(gv, 'look_of', lambda _: card):
            return moments(*a, **k)

    def test_without_a_card_every_number_is_editkaros_own(self):
        for none in (None, {}):
            for how in fm.MOVES:
                self.assertEqual(fm.scale_of(CAM, 1280, 720, 0.5, how, none), fm.scale_of(CAM, 1280, 720, 0.5, how))
                np.testing.assert_array_equal(fm.scales(how, 90, FPS, 1.7, arrive=60, look=none), fm.scales(how, 90, FPS, 1.7, arrive=60))
        self.assertEqual(fm.scale_of(CAM, 1280, 720, 0.5, 'glide'), round(0.5 * 720 / CAM['h'], 3))
        rs = [react(10.0 + 9 * k, 11.0 + 9 * k, score=0.9 + k / 100) for k in range(9)] + [react(100.0, 108.0)]
        got = self.moments({}, rs)
        self.assertEqual([m['why'] for m in got].count('already 3 within a minute'), 4)
        self.assertAlmostEqual(got[-1]['b'] - got[-1]['a'], gv.LONGEST, delta=0.01)
        self.assertEqual(gv.zoom_span({}), (*gv.ZOOM, gv.ZOOM_DEFAULT))
        self.assertIsNone(gv.zooms_most(timeline(), {}))

    def test_how_large_and_how_fast(self):
        self.assertEqual(fm.scale_of(CAM, 1280, 720, 0.5, 'glide', self.CARD), 1.6)
        self.assertEqual(fm.scale_of(CAM, 1280, 720, 0.5, 'jump', self.CARD), round(1.6 * 1.3, 3))
        tall = {**CAM, 'h': 500}
        self.assertEqual(fm.scale_of(tall, 1280, 720, 0.5, 'glide', self.CARD), round(fm.CAM_MOST * 720 / 500, 3))     # (never more of him than fits)
        s = fm.scales('glide', 180, FPS, 1.6, look=self.CARD)
        self.assertAlmostEqual(s[round(0.2 * 60)], 1.6, delta=0.01)
        self.assertGreater(s[180 - round(0.25 * 60)], 1.2)
        self.assertLess(s[180 - round(0.25 * 60)], fm.scales('glide', 180, FPS, 1.6)[180 - round(0.25 * 60)])          # (it starts back earlier)
        tl = timeline(pieces=[(0.0, 10.0), (20.0, 40.0)])
        self.assertEqual(gv.until(tl, 215, 25), (25, False))
        self.assertEqual(gv.until(tl, 215, 25, self.CARD), (35, True))                    # (a slower way back would run over the cut)

    def test_how_long_and_which_movement(self):
        short, long_, scream = self.moments(self.CARD, [react(10.0, 10.5), react(40.0, 52.0), react(80.0, 81.0, 'shock')], samples=[look(t / 8) for t in range(800)])
        self.assertAlmostEqual(short['b'] - short['a'], 1.6, delta=0.02)
        self.assertAlmostEqual(long_['b'] - long_['a'], 4.0, delta=0.02)
        self.assertEqual((short['offer'], scream['offer']), ('jump', 'jump'))
        self.assertAlmostEqual(scream['t'] - scream['creep'][0], 3.5, delta=0.02)
        self.assertEqual(self.moments({**self.CARD, 'move_shock': 'glide'}, [react(80.0, 81.0, 'shock')])[0]['offer'], 'glide')

    def test_how_often_in_the_whole_video(self):
        rs = [react(10.0 + 25 * k, 11.0 + 25 * k, score=0.9 + k / 100) for k in range(9)]
        got = self.moments(self.CARD, rs, timeline(240.0))                                # (four minutes, one a minute: the four strongest)
        self.assertEqual([m['id'] for m in got if not m['why']], ['F06', 'F07', 'F08', 'F09'])
        self.assertIn('your gaming card: 1 a minute', got[0]['why'])
        near = self.moments({**self.CARD, 'face_per_min': 6.0}, [react(10.0 + 9 * k, 11.0 + 9 * k) for k in range(4)], timeline(240.0))
        self.assertEqual([m['why'] for m in near].count('another one is too close'), 2)   # (10 s apart on this card)


class HisAnswers(unittest.TestCase):
    MS = [{'id': f'F{n:02d}', 'kind': 'laugh', 'score': 1, 'a': 60.0 * n, 'b': 60.0 * n + 1.5, 't': 60.0 * n + 0.5, 'why': '', 'offer': 'glide'} for n in (1, 2, 3)] \
        + [{'id': 'M01', 'kind': 'smile', 'maybe': True, 'score': 0.9, 'a': 30.0, 'b': 31.5, 't': 30.5, 'why': '', 'offer': 'glide'}]

    def check(self, faces, dry=('L6', 'L9')):
        at = {'L6': 100.0, 'L9': 150.0}
        with mock.patch.object(gv, 'moments', lambda *_: self.MS), mock.patch.object(gv, 'zoom_lines', lambda *_: []), \
                mock.patch.object(gv, 'tries', lambda *_: []), mock.patch.object(gv, 'dry_lines', lambda *_: set(dry)):
            return ' | '.join(gv.check(Path('.'), timeline(300.0), {'faces': faces}, lambda a: {'t': at[a['line']], 't_end': at[a['line']] + 2})[0])

    def test_the_movements_and_no_more_than_two_big_ones(self):
        self.assertEqual(self.check({'F01': 'glide', 'F02': 'jump', 'F03': 'no'}), '')                       # (a maybe needs no answer)
        self.assertIn('answer F03', self.check({'F01': 'glide', 'F02': 'jump'}))
        self.assertIn('at most 2 times', self.check({'F01': 'large', 'F02': 'large', 'F03': 'large'}))
        self.assertIn('no room to creep', self.check({'F01': 'creep', 'F02': 'no', 'F03': 'no'}))
        self.assertIn('"glide"', self.check({'F01': 'slide', 'F02': 'no', 'F03': 'no'}))

    def test_a_dry_line_in_black_and_white(self):
        rest = {'F01': 'no', 'F02': 'no', 'F03': 'no'}
        d1, d2 = ({'anchor': {'line': ln}, 'move': 'jump', 'grey': True} for ln in ('L6', 'L9'))
        self.assertEqual(self.check({**rest, 'D1': dict(d1)}), '')
        self.assertIn('at most once in 3 minutes', self.check({**rest, 'D1': dict(d1), 'D2': dict(d2)}))
        self.assertIn('sarcasm', self.check({**rest, 'D1': dict(d1)}, dry=()))
        got, = gv.chosen(Path('.'), timeline(300.0), {'faces': {'D1': {**d1, 'at': {'t': 100.0, 't_end': 102.0}}}}, [])
        self.assertEqual((got['move'], got['grey'], got['kind']), ('jump', True, 'dry'))

    def test_as_before_with_one_setting(self):
        self.assertFalse(fm.on({'gaming_face_moves': 'large'}))
        self.assertTrue(fm.on({}))
        with mock.patch.object(gv, 'moves', lambda *_: False):
            self.assertIn('"large"', self.check({'F01': 'glide', 'F02': 'no', 'F03': 'no'}))
            got, = gv.chosen(Path('.'), timeline(300.0), {'faces': {'F01': 'large'}}, self.MS)
            self.assertEqual(got['move'], 'large')


@unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
class ThePictures(unittest.TestCase):
    W, H, N = 640, 360, 75
    CAM = {'x': 500, 'y': 120, 'w': 100, 'h': 100}
    LINE = [150 / 640, 318 / 360, 300 / 640, 340 / 360]

    @classmethod
    def setUpClass(cls):
        import cv2
        cls.dir = Path(tempfile.mkdtemp())
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{cls.W}x{cls.H}', '-r', '25', '-i', '-',
                              '-c:v', 'libx264', '-crf', '4', '-pix_fmt', 'yuv420p', str(cls.dir / 'raw.mp4')], stdin=subprocess.PIPE)
        yy, xx = np.mgrid[0:cls.H, 0:cls.W]
        for k in range(cls.N):
            img = np.dstack([40 + xx // 8, 60 + yy // 6, np.full_like(xx, 50)]).astype(np.uint8)
            img[120:220, 500:600] = (200, 90 + k, 60)                           # him: a square that gets greener
            cv2.putText(img, 'Not poison.', (155, 335), 0, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
            p.stdin.write(img.tobytes())
        p.stdin.close()
        p.wait()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def lay(self, faces, ms, says=(), pieces=None):
        tl, said = timeline(3.0, pieces, cam=self.CAM), []
        tl.update(width=self.W, height=self.H)
        tl['media']['m1']['path'] = str(self.dir / 'raw.mp4')

        def add(mid, path, kind, **more):
            tl['media'][mid] = {'path': str(path), 'kind': kind, 'polish': True, **more}
        with mock.patch.object(gv, 'moments', lambda *_: ms), mock.patch.object(gv, 'tries', lambda *_: []), \
                mock.patch.object(gv, 'face_lines', lambda *_: list(says)):
            gv.lay(self.dir, {'faces': faces}, tl, add, said)
        return tl, said

    def read(self, path, t=0.0, n=75):
        return [x.astype(int) for x in gv._read(path, t, n, Fraction(25), 'null', self.W, self.H)]

    def him(self, img):
        """(left, right, top, bottom) of the red square."""
        ys, xs = np.nonzero((img[..., 0] > 160) & (img[..., 2] < 110) & (img[..., 0] - img[..., 1] > 25))
        return xs.min(), xs.max() + 1, ys.min(), ys.max() + 1

    def test_a_glide_and_exactly_the_normal_picture_again(self):
        ms = [{'id': 'F01', 'kind': 'laugh', 'score': 1, 'a': 1.0, 'b': 2.2, 't': 1.2, 'why': '', 'offer': 'glide'}]
        tl, said = self.lay({'F01': 'glide'}, ms)
        it, = tl['tracks']['V2']
        self.assertEqual((it['rec_f'], it['len_f'], it['layout'], it['view'], it['move']), (25, 30, 'full', 'F01', 'glide'))
        self.assertEqual(tl['tracks']['V5'], [])
        got, was = self.read(tl['media'][it['media']]['path'], n=30), self.read(self.dir / 'raw.mp4', 1.0, 30)
        self.assertLess(np.abs(got[0] - was[0]).mean(), 1.5)                     # the recording's own picture, its own colours
        self.assertLess(np.abs(got[29] - was[29]).mean(), 1.5)
        s = fm.scale_of(self.CAM, self.W, self.H, 0.5, 'glide')
        self.assertGreater(fm.scale_of(self.CAM, self.W, self.H, 0.5, 'jump'), s)     # a scream comes nearer than a laugh
        x0, x1, y0, y1 = self.him(got[14])
        want = fm.cam_at(self.CAM, self.W, self.H, s)
        self.assertAlmostEqual((y1 - y0) / 100, s, delta=0.08)
        self.assertAlmostEqual(x0 / self.W, want[0], delta=0.02)
        self.assertAlmostEqual(y0 / self.H, want[1], delta=0.02)
        mid = got[14][(y0 + y1) // 2, (x0 + x1) // 2]
        self.assertAlmostEqual(int(mid[1]), 90 + 39, delta=4)                    # the same frame of him as below it (his lips)
        self.assertAlmostEqual(int(mid[0]), 200, delta=5)
        self.assertEqual(gv.view_at(tl, 1.5), 'your face large (glide)')
        self.assertIn('glides to your webcam', ' '.join(said))
        self.assertEqual(gv.broll_tracks(tl)['V2'], [])
        self.assertIn('LARGE F01', gv.on_screen(tl, 30)[0][0])
        again = Path(tl['media'][it['media']]['path']).stat().st_mtime_ns
        tl, _ = self.lay({'F01': 'glide'}, ms)
        self.assertEqual(Path(tl['media']['view-F01']['path']).stat().st_mtime_ns, again)      # kept while nothing changed
        self.lay({'F01': 'no'}, ms)
        self.assertEqual(list((self.dir / 'polish' / 'views').iterdir()), [])

    def test_a_jump_in_black_and_white_over_a_cut(self):
        ms = [{'id': 'F01', 'kind': 'dry', 'score': 1, 'a': 0.6, 'b': 1.6, 't': 0.7, 'why': '', 'grey': True}]
        tl, _ = self.lay({'F01': 'jump'}, ms, pieces=[(0.0, 1.0), (1.8, 3.0)])   # the cut is at 1.0 s: it goes on over it
        it, = tl['tracks']['V2']
        self.assertEqual((it['rec_f'], it['len_f']), (15, 25))
        got = self.read(tl['media'][it['media']]['path'], n=25)
        self.assertLess(np.abs(got[0] - got[0].mean(axis=2, keepdims=True)).max(), 6)
        own = self.read(self.dir / 'raw.mp4')
        grey = lambda x: x @ np.array([0.299, 0.587, 0.114])
        for k, f in ((0, 15), (9, 24), (10, 45), (24, 59)):                       # the recording's frame under each picture
            self.assertAlmostEqual(grey(got[k])[180, 470], grey(own[f])[170, 550], delta=4)

    def test_what_the_game_says_stays_where_it_was(self):
        ms = [{'id': 'F01', 'kind': 'laugh', 'score': 1, 'a': 1.0, 'b': 2.2, 't': 1.2, 'why': ''}]
        says = [(1.0 + k / 4, [('Not poison.', self.LINE)]) for k in range(6)]
        x0, y0, x1, y1 = 150, 318, 300, 342
        bright = {}
        for name, rows in (('kept', says), ('not known', [])):
            tl, _ = self.lay({'F01': 'glide'}, ms, rows)
            got = self.read(tl['media']['view-F01']['path'], n=30)
            bright[name] = [int((p[y0:y1, x0:x1].min(axis=2) > 170).sum()) for p in (got[4], got[14])]
            other = [int((p[230:316].min(axis=2) > 170).sum()) + int((p[y0:y1, x1 + 5:].min(axis=2) > 170).sum()) for p in got[3:9]]
            if name == 'kept':
                self.assertEqual(max(other), 0)                                   # not a second copy that moves away
        own = int((self.read(self.dir / 'raw.mp4', 1.0, 1)[0][y0:y1, x0:x1].min(axis=2) > 170).sum())
        self.assertGreater(min(bright['kept']), own * 0.5)
        self.assertEqual(bright['not known'][1], 0)


class SaidAndShown(unittest.TestCase):
    def test_the_storyboard_offers_a_smile_with_a_button(self):
        from editkaro import storyboard
        with mock.patch.object(gv, 'moments', lambda *_: HisAnswers.MS), mock.patch.object(gv.gaming, 'happened', lambda *_: {'fails': []}):
            ev = gv.events(Path('.'), timeline(300.0))
        row = next(e for e in ev if 'M01' in e[1])
        self.assertEqual((row[0], row[2]), (30.5, ['maybe-M01']))
        box = storyboard._answer_boxes({'n': 4, 'ids': row[2]}, {}, 'hint')
        self.assertIn('data-say="Make my face large here (M01)."', box)
        self.assertNotIn('Make it large', storyboard._answer_boxes({'n': 5, 'ids': ['F01']}, {}, 'hint'))

    def test_the_critic_looks_at_the_movement(self):
        from editkaro import critic
        tl = timeline()
        tl['tracks']['V2'] = [{'media': 'm1', 'rec_f': 250, 'len_f': 40, 'src_in': 0.0, 'src_out': 1.6, 'layout': 'full', 'overlay': True, 'view': 'F01',
                               'id': 'F01', 'move': 'glide'}]
        self.assertEqual({s for _, s in critic.tile_times(tl, []) if s}, {'F01'})
        self.assertEqual(critic.full_spans(tl), [])
        json.dumps(tl)


if __name__ == '__main__':
    unittest.main()
