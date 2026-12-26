"""EK-028 phase 2: the views of a gaming video. His face comes large only for a real reaction, 1 to 3 seconds, at most about twice
a minute, and what the game's characters say stays readable; the game comes closer without his webcam growing; the counter counts his
tries. No model: made-up reactions in a made-up game; the pictures are drawn from a tiny made-up video.

    python run.py test
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import gameviews as gv  # noqa: E402

CAM = {'x': 960, 'y': 200, 'w': 216, 'h': 216, 'shape': 'circle'}
BIG = mock.patch.object(gv, 'moves', lambda *_: False)   # settings "gaming_face_moves": "large" (the others: test_face_moves.py)


def setUpModule():
    BIG.start()


def tearDownModule():
    BIG.stop()


def timeline(total=120.0, pieces=None, cam=CAM):
    fps, at, v1 = 25, 0, []
    for a, b in pieces or [(0.0, total)]:
        n = int(round((b - a) * fps))
        v1.append({'media': 'm1', 'src_in': a, 'src_out': b, 'rec_f': at, 'len_f': n, 'rec_range': [a, b], 'rec_in': at / fps})
        at += n
    return {'fps': '25/1', 'width': 1280, 'height': 720, 'frames': at, 'duration': at / fps, 'gaming': {'webcam': cam}, 'markers': [],
            'media': {'m1': {'path': 'x.mp4', 'kind': 'raw', 'fps': '25/1'}},
            'tracks': {'V1': v1, 'V2': [], 'V3': [], 'V4': [], 'V5': [], 'V6': [], 'A1': [], 'A2': [], 'A3': []}}


def react(a, b, kind='laugh', score=0.98):
    return {'a': a, 'b': b, 'peak': round((a + b) / 2, 2), 'kind': kind, 'score': score}


def moments(rs, tl=None, shut=()):
    with mock.patch.object(gv.gaming, 'reactions', lambda *_: rs), mock.patch.object(gv, 'near_words', lambda *_: []), \
            mock.patch.object(gv, 'closed', lambda *_: list(shut)), mock.patch('editkaro.gamescan.fresh', lambda *_: None):
        return gv.moments(Path('.'), tl or timeline(), {'sources': []})


class TheSeconds(unittest.TestCase):
    def test_a_short_grin_gets_a_second_and_a_long_laugh_three(self):
        short, long_ = moments([react(10.0, 10.5), react(40.0, 52.0)])
        self.assertAlmostEqual(short['b'] - short['a'], 1.1, delta=0.11)
        self.assertLess(short['a'], 10.0)
        self.assertAlmostEqual(long_['b'] - long_['a'], 3.0, delta=0.01)
        self.assertTrue(long_['a'] <= long_['t'] <= long_['b'])

    def test_never_over_a_line_his_face_would_cover(self):
        got = moments([react(10.0, 10.6)], shut=[(9.0, 12.5, 'story')])[0]
        self.assertIsNone(got['a'])
        self.assertIn('characters', got['why'])
        got = moments([react(10.0, 13.0)], shut=[(9.0, 11.0, 'story')])[0]          # only the free part of a long laugh
        self.assertGreaterEqual(got['a'], 11.0)

    def test_a_line_under_his_face_can_be_read(self):   # "Sita?" at the bottom stays sharp; one in the middle he would cover
        clear = gv.readable(CAM, 1280, 720, {})
        low, middle = [0.45, 0.88, 0.55, 0.92], [0.4, 0.70, 0.6, 0.74]
        self.assertTrue(clear(low))
        self.assertFalse(clear(middle))
        self.assertFalse(clear(None))                   # not known where: as if it were covered
        self.assertFalse(gv.readable(CAM, 1280, 720, {'gaming_face_size': 0.85})(low))
        rows = [(10.0, ['Sita?'], None, [low]), (20.0, ['Where is she now?'], None, [middle]), (30.0, ['And so it ends.'], None)]
        self.assertEqual([w for _, _, w in gv.closed({'shows': []}, rows, clear)], ['story', 'story'])
        self.assertEqual(len(gv.closed({'shows': []}, rows)), 3)

    def test_the_fails_title_is_read_first(self):
        got = moments([react(10.4, 11.4, 'fail')], shut=[(9.7, 11.0, 'title')])[0]
        self.assertGreaterEqual(got['a'], 11.0)

    def test_inside_one_piece_only_and_the_numbers_stay(self):
        tl = timeline(pieces=[(0.0, 10.4), (20.0, 60.0)])
        a, b, c = moments([react(9.9, 10.8), react(15.0, 16.0), react(30.0, 31.0)], tl)
        self.assertLessEqual(a['b'], 10.4)
        self.assertEqual((b['id'], b['why']), ('F02', 'cut out of the video'))
        self.assertEqual(c['id'], 'F03')
        self.assertAlmostEqual(c['t'], 30.5 - 9.6, delta=0.01)

    def test_at_most_two_a_minute_and_never_right_after_another(self):
        got = moments([react(t, t + 0.6, score=s) for t, s in ((5, .96), (9, .99), (30, .97), (50, .98), (100, .96))])
        self.assertEqual([m['id'] for m in got if not m['why']], ['F02', 'F04', 'F05'])


class HisTries(unittest.TestCase):
    X = [{'id': 'X1', 'next': 20.0, 'again': True}, {'id': 'X2', 'next': 50.0, 'again': False}, {'id': 'X3', 'next': 90.0, 'again': True}]

    def test_the_counter(self):
        self.assertEqual(gv.attempts(self.X, None), [(20.0, 2), (90.0, 2)])
        self.assertEqual(gv.attempts(self.X, {'X2': True}), [(20.0, 2), (50.0, 3), (90.0, 4)])
        self.assertEqual(gv.attempts(self.X, {'X2': 'new', 'X3': False}), [(20.0, 2)])
        self.assertEqual(gv.attempts(self.X, False), [])
        gone = [{**x, 'next': None} if x['id'] == 'X2' else x for x in self.X]      # (the start of that try was cut out: it counts)
        self.assertEqual(gv.attempts(gone, {'X2': True}), [(20.0, 2), (90.0, 4)])

    def test_the_same_task_before_and_after_a_fail(self):
        shows = [[t, {}, {'sub': ['Escape with Lakshman']}] for t in (2, 4, 6, 20, 22, 24)] + [[10, {}, {'fail': 'wasted'}]]
        scan = {'shows': sorted(shows), 'fps': 4.0, 'dark': [90.0] * 48 + [2.0] * 16 + [90.0] * 100}
        with mock.patch('editkaro.gamescan.fresh', lambda *_: scan):
            got = gv.tries(Path('.'), timeline(40.0))
        self.assertTrue(got[0]['again'])
        self.assertAlmostEqual(got[0]['next'], 16.0, delta=0.6)                  # after the black loading picture


class TheGameCloser(unittest.TestCase):
    def test_his_webcam_is_never_in_the_closer_picture(self):
        for where in ((0.5, 0.5), (0.1, 0.1), (0.7, 0.4), (0.6, 0.9)):
            got = gv.place(where, 1.3, CAM, 1280, 720)
            if got is None:
                continue
            s, cx, cy = got
            h = 0.5 / s
            self.assertTrue(cx + h <= CAM['x'] / 1280 + 1e-3 or cy - h >= (CAM['y'] + CAM['h']) / 720 - 1e-3 or cy + h <= CAM['y'] / 720 + 1e-3)
            self.assertTrue(h - 1e-3 <= cx <= 1 - h + 1e-3 and h - 1e-3 <= cy <= 1 - h + 1e-3)
            self.assertLessEqual(s, 1.5)
        self.assertEqual(gv.place((0.5, 0.5), 1.3, None, 1280, 720), (1.3, 0.5, 0.5))
        self.assertIsNone(gv.place((0.84, 0.43), 1.3, CAM, 1280, 720))           # he sits on that spot

    def test_none_by_itself_and_never_under_his_large_face(self):
        tl = timeline()
        self.assertEqual(gv.zooms(tl, {}, [], []), [])
        z = {'where': [0.4, 0.5], 'at': {'t': 10.0, 't_end': 13.0}}
        got = gv.zooms(tl, {'zooms': [z]}, [{'a': 12.0, 'b': 14.0}], [])
        self.assertEqual([(g['f0'], g['f1'], g['kind']) for g in got], [(250, 300, 'punch')])

    def test_his_gaming_card_says_how_close_and_how_often(self):      # EK-037
        tl, z = timeline(cam=None), {'where': [0.3, 0.5], 'at': {'t': 10.0, 't_end': 13.0}}
        self.assertEqual(gv.zooms(tl, {'zooms': [z]}, [], [], {'zoom_scale': 1.6})[0]['scale'], 1.6)
        self.assertEqual(gv.zooms(tl, {'zooms': [z]}, [], [])[0]['scale'], gv.ZOOM_DEFAULT)
        self.assertEqual(gv.zoom_span({'zoom_scale': 1.1}), (1.1, 1.5, 1.1))
        with mock.patch.object(gv, 'look_of', lambda _: {'zoom_per_min': 0.5, 'zoom_scale': 1.6}), mock.patch.object(gv, 'closer_sheet', lambda *_: None):
            three = [{'id': f'z{k}', 'where': [0.3, 0.5], 'anchor': {}} for k in range(3)]
            said = HisAnswers().check({'faces': {'F01': 'no'}, 'zooms': three})[0]
            self.assertEqual(len(said), 1, said)
            self.assertIn('at most 1 in this video', said[0])
            three[0]['asked'] = three[1]['asked'] = True                         # (what he asks for himself is not counted)
            self.assertEqual(HisAnswers().check({'faces': {'F01': 'no'}, 'zooms': three})[0], [])


class HisAnswers(unittest.TestCase):
    MS = [{'id': 'F01', 'kind': 'laugh', 'score': 0.98, 'a': 10.0, 'b': 11.2, 't': 10.5, 'why': ''},
          {'id': 'F02', 'kind': 'laugh', 'score': 0.97, 'a': None, 'b': None, 't': 20.0, 'why': 'your face would cover a line of the game\'s characters'},
          {'id': 'F03', 'kind': 'laugh', 'score': 0.96, 'a': 13.0, 'b': 14.0, 't': 13.2, 'why': 'another one is too close'}]
    NONE = {'fails': [], 'story': [], 'tasks': [], 'sounds': [], 'reactions': []}
    SAYS = [(30.0, 'I will bring her back')]

    def check(self, plan):
        with mock.patch.object(gv, 'moments', lambda *_: self.MS), mock.patch.object(gv, 'zoom_lines', lambda *_: self.SAYS), \
                mock.patch.object(gv, 'tries', lambda *_: HisTries.X):
            return gv.check(Path('.'), timeline(), plan, lambda a: {'t': 60.0, 't_end': 62.0, 't_word_end': 60.4})

    def test_every_reaction_is_looked_at(self):
        self.assertIn('F01', self.check({})[0][0])
        self.assertEqual(self.check({'faces': {'F01': 'no'}})[0], [])
        self.assertEqual(self.check({'faces': {'F01': 'large', 'F03': 'asked'}})[0], [])
        for bad in ({'F01': 'large', 'F02': 'large'}, {'F01': 'large', 'F03': 'large'}, {'F01': 'yes'}, {'F01': 'no', 'F9': 'large'}):
            self.assertTrue(self.check({'faces': bad})[0], bad)

    def test_what_is_laid(self):
        tl = timeline()
        got = gv.chosen(Path('.'), tl, {'faces': {'F01': 'large', 'F03': 'no', 'H1': {'at': {'t': 60.0}, 's': 2}}}, self.MS)
        self.assertEqual([(m['id'], m['a'], m['b']) for m in got], [('F01', 10.0, 11.2), ('H1', 59.9, 61.9)])

    def test_you_asked_for_it_only_when_he_did(self):
        kinds = [gv.chosen(Path('.'), timeline(), {'faces': {'H1': {'at': {'t': 60.0}, 's': 2, **more}}}, self.MS)[-1]['kind']
                 for more in ({}, {'asked': True}, {'grey': True})]
        self.assertEqual(kinds, ['own', 'asked', 'dry'])
        self.assertTrue(set(kinds) <= set(gv.KIND_WORDS))

    def test_a_closer_game_needs_a_spot_and_never_cuts_a_line_off(self):
        ok = {'faces': {'F01': 'no'}}
        at = {'t': 50.0, 't_end': 52.0}
        self.assertEqual(self.check({**ok, 'zooms': [{'where': [0.4, 0.5], 'at': at}]})[0], [])
        self.assertIn('where', self.check({**ok, 'zooms': [{'at': at}]})[0][0])
        self.assertIn('scale', self.check({**ok, 'zooms': [{'where': [0.4, 0.5], 'scale': 2, 'at': at}]})[0][0])
        self.assertIn('words', self.check({**ok, 'zooms': [{'where': [0.4, 0.5], 'at': {'t': 29.0, 't_end': 31.0}}]})[0][0])


@unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
class ThePictures(unittest.TestCase):
    """Laid from a tiny made-up video: a game that moves, a webcam whose brightness counts the frames."""
    def setUp(self):
        import numpy as np
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        W, H, n = 640, 360, 75
        self.cam = {'x': 480, 'y': 100, 'w': 108, 'h': 108, 'shape': 'circle'}
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '25', '-i', '-',
                              '-c:v', 'libx264', '-crf', '8', '-pix_fmt', 'yuv420p', str(self.dir / 'raw.mp4')], stdin=subprocess.PIPE)
        for k in range(n):
            img = np.full((H, W, 3), 60, np.uint8)
            img[:, (k * 8) % W:(k * 8) % W + 40] = (20, 160, 40)
            img[100:208, 480:588] = 40 + 2 * k
            p.stdin.write(img.tobytes())
        p.stdin.close()
        p.wait()
        tl = timeline(3.0, cam=self.cam)
        tl.update(width=W, height=H)
        tl['media']['m1']['path'] = str(self.dir / 'raw.mp4')
        self.tl = tl

    def tearDown(self):
        self.tmp.cleanup()

    def lay(self, plan, ms, says=()):
        tl, said = json.loads(json.dumps(self.tl)), []

        def add(mid, path, kind, **more):
            tl['media'][mid] = {'path': str(path), 'kind': kind, 'polish': True, **more}
        with mock.patch.object(gv, 'moments', lambda *_: ms), mock.patch.object(gv, 'tries', lambda *_: []), \
                mock.patch.object(gv, 'face_lines', lambda *_: list(says)):
            gv.lay(self.dir, plan, tl, add, said)
        return tl, said

    def test_his_face_large(self):
        import numpy as np
        from PIL import Image
        ms = [{'id': 'F01', 'kind': 'laugh', 'score': 1, 'a': 1.0, 'b': 2.0, 't': 1.2, 'why': ''}]
        tl, said = self.lay({'faces': {'F01': 'large'}}, ms)
        back, face = tl['tracks']['V2'][0], tl['tracks']['V5'][0]
        self.assertEqual((back['rec_f'], back['len_f'], face['rec_f'], face['len_f']), (25, 25, 25, 25))
        m = tl['media'][face['media']]
        pic = np.asarray(Image.open(m['frames_pattern'] % 11))                   # the 11th picture: frame 35 of the recording
        self.assertAlmostEqual(int(pic[180, 320, 0]), 40 + 2 * 35, delta=3)      # frame on frame with him
        self.assertEqual(int(pic[180, 320, 3]), 255)
        self.assertEqual(int(pic[10, 10, 3]), 0)                                 # see-through around him
        rows = np.nonzero(pic[:, 320, 3] > 250)[0]
        self.assertAlmostEqual((rows[-1] - rows[0]) / 360, 0.52, delta=0.03)     # about half the height, and its edge
        self.assertEqual(gv.view_at(tl, 1.5), 'your face large')
        self.assertEqual(gv.view_at(tl, 0.2), 'the game with your webcam')
        self.assertEqual(gv.broll_tracks(tl)['V2'], [])
        gv.clear(tl)
        self.assertEqual(tl['tracks']['V2'], [])
        again, said = self.lay({'faces': {'F01': 'large'}}, ms)
        self.assertTrue(any('kept from the last build' in s for s in said))
        self.lay({'faces': {'F01': 'no'}}, ms)
        self.assertEqual(list((self.dir / 'polish' / 'views').iterdir()), [])    # nothing left of it

    def test_what_the_game_says_stays_sharp_under_his_face(self):
        import cv2
        import numpy as np
        cap, pics = cv2.VideoCapture(str(self.dir / 'raw.mp4')), []
        while (got := cap.read())[0]:
            pics.append(got[1])
        cap.release()
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '640x360', '-r', '25', '-i', '-',
                              '-c:v', 'libx264', '-crf', '8', '-pix_fmt', 'yuv420p', str(self.dir / 'raw.mp4')], stdin=subprocess.PIPE)
        for img in pics:
            cv2.putText(img, 'Not poison.', (270, 325), 0, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            p.stdin.write(img.tobytes())
        p.stdin.close()
        p.wait()
        ms = [{'id': 'F01', 'kind': 'laugh', 'score': 1, 'a': 1.0, 'b': 2.0, 't': 1.2, 'why': ''}]
        box = [268 / 640, 312 / 360, 366 / 640, 330 / 360]
        bright = {}
        for name, says in (('no line', []), ('a line', [(1.0 + k / 4, [('Not poison.', box)]) for k in range(3)])):
            tl, _ = self.lay({'faces': {'F01': 'large'}}, ms, says)
            cap = cv2.VideoCapture(tl['media'][tl['tracks']['V2'][0]['media']]['path'])
            got = []
            while (x := cap.read())[0]:
                got.append(x[1])
            cap.release()
            self.assertEqual(len(got), 25)
            bright[name] = [int((x[312:330, 268:366].max(axis=2) > 170).sum()) for x in (got[5], got[24])]
            self.assertLess(int(got[5][20:300].max(axis=2).max()), 200)          # the rest is blurred as before
        self.assertEqual(bright['no line'], [0, 0])
        self.assertGreater(bright['a line'][0], 60)      # its letters can be read ...
        self.assertEqual(bright['a line'][1], 0)         # ... as long as the line is there

    def test_the_game_closer_keeps_his_webcam_as_it_was(self):
        import numpy as np
        from PIL import Image
        tl, _ = self.lay({'zooms': [{'where': [0.3, 0.5], 'scale': 1.4, 'at': {'t': 0.4, 't_end': 2.0}, 'why': 'the bridge'}]}, [])
        z, v5 = tl['zooms'][0], tl['tracks']['V5'][0]
        cam = tl['gaming']['webcam']                    # not even the glow of his ring is left in the closer picture
        self.assertLessEqual((z['cx'] + 0.5 / z['scale']) * tl['width'], cam['x'] - cam['w'] * gv.GLOW + 1)
        self.assertEqual((z['f0'], z['f1']), (v5['rec_f'], v5['rec_f'] + v5['len_f']))
        pic = np.asarray(Image.open(tl['media'][v5['media']]['frames_pattern'] % 1))
        ys, xs = np.nonzero(pic[..., 3] > 250)           # (the glow of its ring fades out around it)
        self.assertAlmostEqual(xs.min(), 481, delta=2)
        self.assertAlmostEqual(ys.max(), 206, delta=2)
        self.assertEqual(gv.view_at(tl, 1.0), 'the game closer (140%) with your webcam')

    def test_a_picture_of_what_will_be_seen(self):       # the game's camera turns away: Claude looks at start, middle, end
        plan = {'zooms': [{'where': [0.3, 0.5], 'scale': 1.4, 'at': {'t': 0.4, 't_end': 2.0}, 'why': 'the bridge'}]}
        tl, _ = self.lay(plan, [])
        self.assertTrue(gv.closer_sheet(self.dir, tl, plan).is_file())
        self.assertAlmostEqual(gv.zoom_end({'at': {'t': 5.0, 't_end': 9.0}, 's': 1.2}), 6.2)


@unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
class InTime(unittest.TestCase):
    def test_his_lips_stay_with_his_voice(self):         # (it was one picture late: the first one came twice)
        from fractions import Fraction
        with tempfile.TemporaryDirectory() as d:
            clip = Path(d) / 'c.mp4'                     # every picture 4 steps brighter than the one before
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=black:s=64x64:r=25:d=2', '-vf',
                            "format=gray,geq=lum='16+4*N'", '-c:v', 'libx264', '-qp', '0', '-pix_fmt', 'yuv420p', str(clip)], check=True)
            for t in (0.0, 1.0, 1.48):
                got = [float(p.mean()) for p in gv._read(clip, t, 6, Fraction(25), 'null', 64, 64)]
                want = [float(p.mean()) for p in gv._read(clip, 0.0, 50, Fraction(25), 'null', 64, 64)][round(t * 25):][:6]
                self.assertEqual(len(set(got)), 6)
                for x, y in zip(got, want):
                    self.assertAlmostEqual(x, y, delta=0.6)


class SaidAndShown(unittest.TestCase):
    """The storyboard and the critic name the view; the blurred game behind his face is never called a clip."""
    def setUp(self):
        self.tl = timeline()
        tr = self.tl['tracks']
        self.tl['media'].update(b={'path': 'b.mp4', 'kind': 'asset'}, f={'path': 'f.mov', 'kind': 'video'})
        tr['V2'] = [{'media': 'b', 'rec_f': 250, 'len_f': 30, 'src_in': 0.0, 'src_out': 1.2, 'layout': 'full', 'overlay': True, 'view': 'F01', 'id': 'F01'}]
        tr['V5'] = [{'media': 'f', 'rec_f': 250, 'len_f': 30, 'src_in': 0.0, 'src_out': 1.2, 'kind': 'view', 'view': 'F01', 'id': 'F01', 'why': 'you laugh'},
                    {'media': 'f', 'rec_f': 1500, 'len_f': 50, 'src_in': 0.0, 'src_out': 2.0, 'kind': 'view', 'view': 'Z1', 'id': 'Z1'}]
        self.tl['zooms'] = [{'f0': 1500, 'f1': 1550, 'scale': 1.3, 'cx': 0.4, 'cy': 0.5, 'kind': 'punch', 'why': 'the cart', 'beat': 0, 'game': True}]
        for p in (mock.patch.object(gv, 'moments', lambda *_: HisAnswers.MS), mock.patch.object(gv.gaming, 'happened', lambda *_: HisAnswers.NONE)):
            p.start()
            self.addCleanup(p.stop)
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_the_storyboard(self):
        from editkaro import storyboard
        ev = {t: text for t, text, _ in storyboard.events(self.dir, self.tl)}
        text = ' | '.join(ev.values())
        self.assertNotIn('B-roll', text)
        self.assertNotIn('Effect', text)
        self.assertIn('Your face large (you laugh, 1.2 s; F01)', ev[10.0])
        self.assertIn('stays small, your face would cover a line', ev[20.0])
        self.assertIn('The game closer: 130 % (the cart)', ev[60.0])
        self.assertLessEqual(max(b - a for a, b in zip(sorted(ev), sorted(ev)[1:])), gv.FILL_S)

    def test_the_critic(self):
        from editkaro import critic
        self.assertEqual(critic.full_spans(self.tl), [])
        said, ids, _ = critic.on_screen(self.dir, self.tl, 10.4, {})
        self.assertIn('his face LARGE F01', said[0])
        self.assertEqual(ids, ['F01'])
        said, ids, _ = critic.on_screen(self.dir, self.tl, 61.0, {})
        self.assertEqual((said, ids), (['the game closer 130%, his small webcam as always'], ['Z1']))
        self.assertEqual(critic.on_screen(self.dir, self.tl, 30.0, {})[0], ['the game, his small webcam as always'])
        self.assertEqual([s for _, s in critic.tile_times(self.tl, []) if s], ['F01'] * critic.STRIP_N)
        self.assertIn('F02', ' '.join(gv.critic_lines(self.dir, self.tl)))
        self.assertEqual(critic.hears_cut(self.dir, self.tl), [])

    def test_its_kinds_are_known_everywhere(self):
        from editkaro import critic, findings, lessons, rulefacts
        for k in ('made_up_reaction', 'missed_reaction', 'action_cut', 'quiet_left'):
            self.assertIn(k, critic.KINDS)
            self.assertIn(k, critic.AREA_OF)
            self.assertIn(k, findings.KINDS)
            self.assertIn(k, lessons.CRITIC_SEES)
            self.assertIn(k, rulefacts.KIND_STEP)
            self.assertIn(k, (ROOT / '.claude/agents/editkaro-critic.md').read_text(encoding='utf-8'))

    def test_no_broll_for_the_others(self):
        from editkaro import learn, pictures
        self.assertEqual(pictures.face_line(self.tl), '')
        self.assertEqual(learn.category('V2', self.tl['tracks']['V2'][0], self.tl['media']), 'view')
        self.assertEqual(learn.category('V5', self.tl['tracks']['V5'][0], self.tl['media']), 'view')


class NothingForATalkingVideo(unittest.TestCase):
    def test_everything_stays_out_of_the_way(self):
        tl = timeline()
        tl.pop('gaming')
        tl['tracks']['V2'] = [{'plan': 'P1', 'rec_f': 0, 'len_f': 10}]
        gv.clear(tl)
        self.assertEqual(len(gv.broll_tracks(tl)['V2']), 1)
        self.assertEqual(gv.fill([(1.0, 'x', [])], tl), [(1.0, 'x', [])])
        self.assertEqual(gv.with_views([{'t': 0, 'what': ['x'], 'ids': []}], tl), [{'t': 0, 'what': ['x'], 'ids': []}])
        self.assertEqual(gv.critic_lines(Path('.'), tl), [])
        self.assertIsNone(gv.on_screen(tl, 0))
        self.assertIs(gv.plain(tl), tl)
        self.assertEqual(gv.sounds_per_min(tl, {'sounds_per_min': 3}, 3.0), 3)


if __name__ == '__main__':
    unittest.main()
