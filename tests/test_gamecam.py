"""EK-028: is this recording a game, and where is the webcam in it? Made-up pictures (drawn here): a round and a square
webcam, a game character's face that is none, a person who fills the picture, slides with a webcam. No model, no video:
the "faces" are coloured dots and a stand-in finds them; the picture model's answer is given.

    python run.py test
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import gamecam as gc  # noqa: E402
from editkaro import gamescan  # noqa: E402
from editkaro import gestures  # noqa: E402

W, H = 1280, 720
HIM, HERO = (255, 0, 255), (255, 255, 0)      # the colour of "his face" and of the game character's


def game(k, seed=3):
    """Picture k of a made-up game: big blocks of colour, others every time (the picture changes)."""
    rng = np.random.default_rng(seed * 1000 + k)
    small = rng.integers(20, 200, (9, 16, 3), np.uint8)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)


def face(img, x, y, h, colour):
    cv2.ellipse(img, (int(x), int(y)), (int(h * 0.38), int(h / 2)), 0, 0, 360, colour, -1)


def dots(img, min_h=0.02):
    """Stands in for vision.faces: every dot of the two colours is a face."""
    out, (h, w) = [], img.shape[:2]
    for c in (HIM, HERO):
        m = cv2.inRange(img, tuple(max(0, v - 60) for v in c), tuple(min(255, v + 60) for v in c))
        n, _, st, cen = cv2.connectedComponentsWithStats(m)
        for i in range(1, n):
            fh = st[i][3] / h
            if fh >= max(min_h, 0.02) and st[i][4] > 30:
                out.append((cen[i][0] / w, cen[i][1] / h, fh, None))
    return sorted(out, key=lambda f: -f[2])


def ring(k, cx=1100, cy=360, r=108, jitter=2):
    img = game(k)
    cv2.circle(img, (cx, cy), r, (200, 210, 205), -1)
    face(img, cx + (k % 3 - 1) * jitter, cy - 8, 74, HIM)
    cv2.circle(img, (cx, cy), r, (250, 60, 160), 5)
    return img


def square(k, x=40, y=440, w=320, h=240):
    img = game(k)
    img[y:y + h, x:x + w] = (190, 180, 170)
    face(img, x + w / 2 + (k % 3 - 1) * 3, y + h * 0.45, 84, HIM)
    return img


def hero(k):
    """A character of the game: a face too, but never in one place for long."""
    img = game(k)
    face(img, 200 + (k * 137) % 900, 200 + (k * 71) % 300, 70, HERO)
    return img


def you(k):
    """A normal talking video: the same room, a big face in the middle."""
    img = np.full((H, W, 3), (120, 130, 140), np.uint8)
    cv2.rectangle(img, (100, 80), (400, 500), (90, 60, 30), -1)
    face(img, 640 + k % 4, 330, 300, HIM)
    return img


def slides(k):
    """A lesson: a page that stands still with a webcam in the corner."""
    img = np.full((H, W, 3), 245, np.uint8)
    for i in range(8):
        cv2.line(img, (120, 120 + 60 * i), (820, 120 + 60 * i), (60, 60, 60), 6)
    cv2.circle(img, (1100, 560), 108, (200, 210, 205), -1)
    face(img, 1100 + k % 3, 552, 74, HIM)
    cv2.circle(img, (1100, 560), 108, (250, 60, 160), 5)
    return img


def says(kind):
    return lambda imgs: [{k: (0.9 if k == kind else 0.05) for k in ('game', 'screen', 'real')} for _ in imgs]


def many(draw, n=16):
    return [draw(k) for k in range(n)]


class Webcam(unittest.TestCase):
    def near(self, box, x, y, w, h, off=8):
        for got, want in zip((box['x'], box['y'], box['w'], box['h']), (x, y, w, h)):
            self.assertLessEqual(abs(got - want), off, f'{box} is not about {(x, y, w, h)}')

    def test_round_webcam(self):
        box, how = gc.find_webcam(many(ring), dots)
        self.assertEqual((how, box['shape']), ('round', 'circle'))
        self.near(box, 1100 - 108, 360 - 108, 216, 216)

    def test_square_webcam(self):
        box, how = gc.find_webcam(many(square), dots)
        self.assertEqual((how, box['shape']), ('square', 'rect'))
        self.near(box, 40, 440, 320, 240)

    def test_a_game_characters_face_is_no_webcam(self):
        self.assertEqual(gc.find_webcam(many(hero), dots), (None, 'no face'))

    def test_him_and_the_hero_in_one_picture(self):
        def both(k):
            img = ring(k)
            face(img, 200 + (k * 137) % 600, 200 + (k * 71) % 300, 90, HERO)
            return img
        box, _ = gc.find_webcam(many(both), dots)
        self.near(box, 1100 - 108, 360 - 108, 216, 216)

    def test_a_talking_video_has_none(self):
        self.assertEqual(gc.find_webcam(many(you), dots), (None, 'you'))


class IsItAGame(unittest.TestCase):
    def test_game_with_a_webcam(self):
        got = gc.decide(many(ring), dots, says('game'))
        self.assertTrue(got['gaming'])
        self.assertEqual(got['webcam']['shape'], 'circle')

    def test_no_webcam_is_only_a_maybe(self):
        """An animated film looks like a game too (tried with one): never edited as a game without his word."""
        self.assertIsNone(gc.decide(many(hero), dots, says('game'))['gaming'])

    def test_normal_videos_stay_normal(self):
        def never(_):
            raise AssertionError('the picture model is not asked about a talking video or still slides')
        self.assertFalse(gc.decide(many(you), dots, never)['gaming'])
        self.assertFalse(gc.decide(many(slides), dots, never)['gaming'])
        self.assertFalse(gc.decide(many(ring), dots, says('screen'))['gaming'])      # a lesson with a moving desktop
        self.assertFalse(gc.decide(many(hero), dots, says('real'))['gaming'])        # a vlog

    def test_without_the_model_it_only_says_maybe(self):
        self.assertIsNone(gc.decide(many(ring), dots, lambda _: None)['gaming'])


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pdir = Path(self.tmp.name)
        self.pj = {'name': 'lanka-game', 'width': W, 'height': H,
                   'sources': [{'path': 'x.mp4', 'name': 'x.mp4', 'duration': 60.0, 'offset': 0.0, 'width': W, 'height': H}]}
        self.save()

    def tearDown(self):
        self.tmp.cleanup()

    def save(self):
        (self.pdir / 'project.json').write_text(json.dumps(self.pj), encoding='utf-8')

    def read(self):
        return json.loads((self.pdir / 'project.json').read_text(encoding='utf-8'))

    def look(self, draw, ask):
        with mock.patch.object(gc, 'pictures', return_value=many(draw)), mock.patch('builtins.print') as said:
            gc.look(self.pdir, quiet=True, find=dots, ask=ask)
        return '\n'.join(str(c.args[0]) for c in said.call_args_list if c.args)

    def test_look_writes_what_it_is_and_says_it(self):
        said = self.look(ring, says('game'))
        pj = self.read()
        self.assertEqual((pj['genre'], pj['gaming'], pj['webcam']['shape']), ('gaming', True, 'circle'))
        self.assertIn('round, at the right edge', said)
        self.assertIn('--normal', said)
        self.assertTrue((self.pdir / 'gamecam.jpg').exists())
        self.assertEqual(gc.webcam(self.pdir), pj['webcam'])

    def test_a_normal_video_gets_no_genre_and_no_words(self):
        self.assertEqual(self.look(you, says('game')), '')
        pj = self.read()
        self.assertNotIn('genre', pj)
        self.assertNotIn('webcam', pj)
        self.assertIsNone(gc.game(self.pdir))

    def test_a_kind_set_by_hand_stays(self):
        self.pj['genre'] = 'review'
        self.save()
        self.look(ring, says('game'))
        self.assertEqual(self.read()['genre'], 'review')
        self.assertIsNone(gc.game(self.pdir))

    def test_the_ways_back(self):
        self.look(ring, says('game'))
        self.assertIsNone(gc.game(self.pdir, {'gaming': False}))                 # settings "gaming": false
        with mock.patch('builtins.print'):
            gc.set_by_hand(self.pdir, normal=True)                               # "treat it as a normal video"
        self.assertIsNone(gc.game(self.pdir))
        self.assertIsNone(self.read()['genre'])

    def test_gaming_projects_from_before_stay_as_they_were(self):
        self.pj['genre'] = 'gaming'
        self.save()
        self.assertIsNone(gc.game(self.pdir))

    def test_the_box_by_hand(self):
        with mock.patch('builtins.print'), mock.patch.object(gc, 'pictures', return_value=[]):
            gc.set_by_hand(self.pdir, box=(0.75, 0.5, 0.25, 0.5))                # shares of the picture
            self.assertEqual(self.read()['webcam'], {'x': 960, 'y': 360, 'w': 320, 'h': 360, 'shape': 'rect'})
            gc.set_by_hand(self.pdir, box=(990, 250, 216, 216), round_=True)
            self.assertEqual(self.read()['webcam']['shape'], 'circle')
            gc.set_by_hand(self.pdir, none=True)
        self.assertEqual(gc.game(self.pdir), {'cam': None})


class HisFaceInIt(unittest.TestCase):
    """His face and hands are measured inside the webcam, and told as places in the whole picture."""
    CAM = {'x': 960, 'y': 360, 'w': 320, 'h': 320, 'shape': 'circle'}

    def test_places_in_the_whole_picture(self):
        s = gamescan.to_picture({'face': [0.25, 0.25, 0.5, 0.5], 'ex': {'happiness': 0.9}, 'hands': [[[0.0, 1.0]] * 21]},
                                self.CAM, W, H)
        self.assertEqual([round(v, 4) for v in s['face']], [0.8125, 0.6111, 0.125, 0.2222])
        self.assertEqual([round(v, 4) for v in s['hands'][0][0]], [0.75, 0.9444])
        self.assertEqual(s['ex'], {'happiness': 0.9})

    def test_gestures_come_from_the_webcam_only(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            pj = {'name': 'x', 'genre': 'gaming', 'gaming': True, 'webcam': self.CAM, 'width': W, 'height': H,
                  'sources': [{'path': 'x.mp4', 'size': 1, 'duration': 10.0, 'offset': 0.0, 'width': W, 'height': H}]}
            tl = {'fps': '25/1', 'width': W, 'height': H, 'gaming': {'webcam': self.CAM},
                  'media': {'m1': {'path': 'x.mp4', 'kind': 'raw', 'part': 0}},
                  'tracks': {'V1': [{'media': 'm1', 'src_in': 4.0, 'src_out': 6.0, 'rec_f': 25, 'len_f': 50}]}}
            (d / 'game').mkdir()
            face_ = {'key': gamescan.key_of(pj, self.CAM), 'fps': 8.0, 'samples': [
                {'part': 0, 't': t, 'f': t, 'face': [0.8, 0.6, 0.1, 0.2], 'ex': None, 'hands': []} for t in (3.0, 4.5, 5.0, 7.0)]}
            for name, doc in (('project.json', pj), ('timeline.json', tl), ('game/face.json', face_)):
                (d / name).write_text(json.dumps(doc), encoding='utf-8')
            self.assertEqual([s['t'] for s in gestures.samples(d)], [1.5, 2.0])       # the kept ones, in clean time
            with mock.patch.object(gestures, 'frames', side_effect=AssertionError('the whole picture is not looked at')):
                self.assertEqual(len(gestures.measure(d, quiet=True)), 2)


if __name__ == '__main__':
    unittest.main()
