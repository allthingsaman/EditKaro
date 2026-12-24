"""1.6.0, the editor that understands, phase 4: your face and hands. The rules on the 21 points of a hand (a heart
with both hands, fists at the chest, thumbs up, a hand resting on the chest, a hand on the face) and the expression
marks, held long enough, tied to the lines, in the reader's input, the plan's suggestions and polish's "where".
No model, no video: made-up hands, as the hand model gives them.

    python run.py test
"""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import brief as br  # noqa: E402
from editkaro import gestures as g  # noqa: E402
from editkaro import polish  # noqa: E402
from editkaro import reader as rd  # noqa: E402

AR = 16 / 9
FACE = [0.42, 0.15, 0.16, 0.38]            # x, y, w, h as shares of the picture
FH = FACE[3]
CX, CHIN = (FACE[0] + FACE[2] / 2) * AR / FH, (FACE[1] + FACE[3]) / FH   # in face heights


def _dir(deg):
    a = math.radians(deg)
    return np.array([math.cos(a), -math.sin(a)])          # 90 = up in the picture


def _turn(v, deg):
    a = math.radians(deg)
    return np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)])


def hand(wrist, toward=90, thumb=(160, 'straight'), curl=(0, 0, 0, 0), spread=12, thumb_len=0.35):
    """21 points (face heights) of a made-up hand: fingers leaving the wrist toward `toward` (degrees, 90 = up),
    each bent by its `curl` (degrees: the bend code measures), the thumb toward thumb[0]."""
    w = np.array(wrist, float)
    p = [w]
    t = _dir(thumb[0])
    p += [w + t * 0.1, w + t * 0.2]
    if thumb[1] == 'straight':
        p += [p[2] + t * thumb_len / 2, p[2] + t * thumb_len]
    else:
        p += [p[2] + t * 0.08, p[2] + t * 0.08 + _turn(t, 130) * 0.08]
    for k, c in enumerate(curl):
        u = _dir(toward + (1.5 - k) * spread)
        mcp = w + u * 0.35
        pip = mcp + u * 0.15
        v = _turn(u, c if toward <= 90 else -c)
        p += [mcp, pip, pip + v * 0.1, pip + v * 0.18]
    return np.array(p)


def shares(pts):
    """Face heights -> shares of the picture, as the hand model's points are kept."""
    return [[float(x * FH / AR), float(y * FH)] for x, y in pts]


def mirror(pts):
    q = np.array(pts, float).copy()
    q[:, 0] = 2 * CX - q[:, 0]
    return q


def sample(t, hands=(), face=FACE, ex=None):
    return {'t': round(t, 2), 'f': round(t + 100, 2), 'face': face, 'ex': ex, 'hands': [shares(h) for h in hands],
            'ar': AR}


def heart_hands(gap=0.2):
    """Two curled hands on both sides of the chest, the index tips `gap` face heights apart."""
    left = hand((CX - 0.7, CHIN + 0.9), toward=60, thumb=(10, 'straight'), curl=(110, 120, 125, 125))
    left = left + np.array([(CX - gap / 2) - left[8][0], 0.0])
    return [left, mirror(left)]


def thumbs_up(dx=0.0, short=False):
    return hand((CX + dx, CHIN + 0.9), toward=0, thumb=(90, 'straight'), curl=(150, 150, 150, 150),
                thumb_len=0.18 if short else 0.35)


def flat_on_chest(toward=30, at=1.4):
    return hand((CX - 0.3, CHIN + at), toward=toward, thumb=(toward + 60, 'straight'), curl=(5, 5, 5, 5))


def seq(t0, n, make, fps=10):
    return [sample(t0 + k / fps, **make(k)) for k in range(n)]


class Shape(unittest.TestCase):
    def test_the_bends_and_where_a_hand_is(self):
        f = g.shape(shares(hand((CX + 1.0, CHIN + 0.5), curl=(0, 120, 120, 120))), FACE, AR)
        self.assertLess(f['bend'][1], 5)                     # the index straight
        self.assertTrue(all(b > 100 for b in f['bend'][2:]))  # the others curled
        self.assertGreater(f['dx'], 0.5)
        self.assertGreater(f['dy'], 0)
        self.assertTrue(f['inside'])
        out = shares(hand((CX + 1.0, CHIN + 0.5)))
        out[8][1] = 1.02                                     # a fingertip below the picture
        self.assertFalse(g.shape(out, FACE, AR)['inside'])

    def test_the_palm_finders_anchors_are_mediapipes_grid(self):
        a = g.anchors()
        self.assertEqual(a.shape, (2016, 2))
        self.assertAlmostEqual(float(a[0][0]), 1 / 48)
        self.assertAlmostEqual(float(a[-1][0]), 1 - 1 / 24)


class Gestures(unittest.TestCase):
    def test_a_heart_with_both_hands(self):
        ss = seq(10, 3, lambda k: {'hands': heart_hands(0.8)}) + seq(10.3, 3, lambda k: {'hands': heart_hands(0.2)})
        ms = g.moments(ss + seq(11, 5, lambda k: {}))
        self.assertEqual([m['kind'] for m in ms], ['heart'])
        m = ms[0]
        self.assertAlmostEqual(m['a'], 10.0)
        self.assertGreaterEqual(m['peak'], 10.3)            # the picture where the fingertips touch
        x, y = m['where']
        self.assertAlmostEqual(x, (FACE[0] + FACE[2] / 2), delta=0.03)   # between his hands, below his face
        self.assertGreater(y, FACE[1] + FACE[3])

    def test_curled_hands_that_never_touch_are_no_heart(self):
        ss = seq(10, 8, lambda k: {'hands': heart_hands(0.8)})          # claws, a "power" gesture
        self.assertEqual(g.moments(ss), [])

    def test_a_heart_too_quick_is_left_out(self):
        ss = seq(10, 2, lambda k: {'hands': heart_hands(0.2)}) + seq(10.2, 5, lambda k: {})
        self.assertEqual(g.moments(ss), [])

    def test_thumbs_up_one_and_both_hands(self):
        one = g.moments(seq(5, 6, lambda k: {'hands': [thumbs_up(0.8)]}))
        self.assertEqual([(m['kind'], m.get('hands')) for m in one], [('thumbs up', None)])
        both = g.moments(seq(5, 6, lambda k: {'hands': [thumbs_up(-0.9), thumbs_up(0.8)]}))
        self.assertEqual([(m['kind'], m.get('hands')) for m in both], [('thumbs up', 2)])
        self.assertIn('(both hands)', g.label(both[0]))

    def test_a_loose_fist_is_no_thumbs_up(self):
        self.assertEqual(g.moments(seq(5, 6, lambda k: {'hands': [thumbs_up(0.8, short=True)]})), [])

    def test_a_hand_cut_off_by_the_picture_is_no_thumbs_up(self):
        def cut(k):
            h = shares(thumbs_up(0.8))
            for pt in h[5:]:
                pt[1] += 0.25                                # the fingers below the picture
            return {'hands': []} if False else {'hands': [np.array(h) * [AR / FH, 1 / FH]]}
        self.assertEqual(g.moments(seq(5, 6, cut)), [])

    def test_fists_at_the_chest_held(self):
        fists = lambda k: {'hands': [hand((CX - 0.6, CHIN + 0.6), toward=60, thumb=(60, 'bent'), curl=(160,) * 4),
                                     mirror(hand((CX - 0.6, CHIN + 0.6), toward=60, thumb=(60, 'bent'), curl=(160,) * 4))]}
        self.assertEqual([m['kind'] for m in g.moments(seq(20, 12, fists))], ['fists at chest'])
        self.assertEqual(g.moments(seq(20, 5, fists)), [])   # half a second: a fist that talks

    def test_a_hand_resting_on_the_chest(self):
        ms = g.moments(seq(30, 15, lambda k: {'hands': [flat_on_chest()]}))
        self.assertEqual([m['kind'] for m in ms], ['hand on chest'])
        self.assertGreater(ms[0]['where'][1], FACE[1] + FACE[3])

    def test_a_flat_hand_that_talks_or_points_up_is_not_on_the_chest(self):
        moving = lambda k: {'hands': [flat_on_chest() + np.array([0.3 * (k % 2), 0.0])]}
        self.assertEqual(g.moments(seq(30, 15, moving)), [])
        hands_together = lambda k: {'hands': [flat_on_chest(toward=90)]}
        self.assertEqual(g.moments(seq(30, 15, hands_together)), [])
        held_high = lambda k: {'hands': [flat_on_chest(at=0.8)]}
        self.assertEqual(g.moments(seq(30, 15, held_high)), [])

    def test_a_hand_on_the_face(self):
        on_face = lambda k: {'hands': [hand((CX + 0.2, CHIN - 0.3), toward=100, curl=(20, 20, 20, 20))]}
        self.assertEqual([m['kind'] for m in g.moments(seq(40, 6, on_face))], ['hand on face'])


class Faces(unittest.TestCase):
    def test_a_laugh_held_and_a_flash_of_one(self):
        laugh = lambda k: {'ex': {'happiness': 0.98, 'surprise': 0.0} if k % 2 == 0 else None}
        ms = g.moments(seq(50, 6, laugh))
        self.assertEqual([m['kind'] for m in ms], ['laughing face'])
        self.assertEqual(g.moments(seq(50, 2, laugh) + seq(50.2, 6, lambda k: {'ex': {'happiness': 0.1}})), [])

    def test_a_big_smile_and_a_photo_on_a_screen(self):
        smile = lambda k: {'ex': {'happiness': 0.9, 'surprise': 0.0} if k % 2 == 0 else None}
        self.assertEqual([m['kind'] for m in g.moments(seq(50, 8, smile))], ['big smile'])
        photo = [0.6, 0.3, 0.04, 0.08]                     # a small face: an actress's photo behind him
        ss = seq(10, 20, lambda k: {}) + seq(60, 8, lambda k: {'face': photo, 'ex': {'happiness': 0.99}})
        self.assertEqual(g.moments(ss), [])


class Lines(unittest.TestCase):
    def test_a_gesture_marks_every_line_it_is_held_through(self):
        spans = [(39, 83.1, 86.8), (40, 87.3, 88.1), (41, 88.5, 100.3)]
        m = {'kind': 'fists at chest', 'a': 85.65, 'b': 88.25, 'peak': 86.95, 'where': [0.5, 0.8]}
        mk = g.marks_for([m], spans)
        self.assertEqual(sorted(mk), [39, 40])
        self.assertEqual(mk[40], ['fists at chest 2.6 s'])
        heart = {'kind': 'heart', 'a': 119.57, 'b': 120.17, 'peak': 119.97, 'where': [0.54, 0.84]}
        self.assertEqual(g.marks_for([heart], [(48, 110.0, 119.5), (49, 119.7, 122.8)]), {49: ['hands: heart 0.6 s']})
        self.assertEqual(heart['line'], 49)

    def test_the_switch(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'project.json').write_text(json.dumps({'name': 'p'}))
            self.assertTrue(g.on(pdir))
            (pdir / 'project.json').write_text(json.dumps({'name': 'p', 'gestures': False}))
            self.assertFalse(g.on(pdir))
            self.assertIsNone(g.ensure(pdir))
            (pdir / 'project.json').write_text(json.dumps({'name': 'p'}))
            with mock.patch('editkaro.common.settings', return_value={'gestures': False}):
                self.assertFalse(g.on(pdir))


def timeline(pieces):
    """pieces: [(src_in, seconds)] of one recording, back to back in the edit (25 fps)."""
    v1, rec = [], 0
    for a, n in pieces:
        v1.append({'media': 'm1', 'src_in': a, 'rec_f': rec, 'len_f': int(n * 25)})
        rec += int(n * 25)
    return {'fps': '25/1', 'media': {'m1': {'path': 'C:/rec/raw.mp4', 'kind': 'raw'}}, 'tracks': {'V1': v1},
            'built': 'b1', 'duration': rec / 25}


class Measuring(unittest.TestCase):
    def test_only_new_stretches_are_looked_at_and_times_follow_the_cut(self):
        calls = []

        def frames(path, a, b, fps=g.SAMPLE_FPS):
            for k in range(int(round((b - a) * fps))):
                yield a + k / fps, np.zeros((8, 14, 3), np.uint8)

        def look(img, expression=True):
            calls.append(expression)
            return {'face': FACE, 'ex': {'happiness': 0.2} if expression else None, 'hands': []}

        with tempfile.TemporaryDirectory() as d, mock.patch.object(g, 'frames', frames), \
                mock.patch.object(g, 'look', look), mock.patch.object(g, '_session', return_value=object()):
            pdir = Path(d)
            (pdir / 'project.json').write_text(json.dumps({'name': 'p'}))
            (pdir / 'timeline.json').write_text(json.dumps(timeline([(10.0, 1.0), (20.0, 1.0)])))
            got = g.measure(pdir, quiet=True)
            self.assertEqual(len(calls), 20)
            self.assertEqual(calls[:4], [True, False, True, False])          # the expression every 2nd picture
            self.assertEqual([s['t'] for s in got][9:11], [0.9, 1.0])       # clean seconds, back to back
            (pdir / 'timeline.json').write_text(json.dumps(timeline([(20.0, 1.0), (30.0, 0.4)])))   # cut changed
            got = g.measure(pdir, quiet=True)
            self.assertEqual(len(calls), 24)                                 # only the new stretch
            self.assertEqual(got[0]['t'], 0.0)                               # the kept one moved to the start
            self.assertEqual(got[0]['f'], 20.0)
            saved = json.loads((pdir / 'read' / 'face-hands.json').read_text(encoding='utf-8'))
            self.assertEqual(len(saved['pieces']), 2)                        # the cut-out stretch forgotten


MOMENTS = [{'kind': 'heart', 'a': 10.0, 'b': 10.6, 'peak': 10.3, 'where': [0.54, 0.83], 'f': 110.3, 'lines': [3],
            'line': 3},
           {'kind': 'laughing face', 'a': 20.0, 'b': 20.6, 'peak': 20.2, 'where': [0.5, 0.3], 'f': 120.2, 'lines': [5],
            'line': 5}]


class Downstream(unittest.TestCase):
    def test_polish_gets_the_where_from_his_hands(self):
        said = 'one two three four five six seven eight'.split()
        words = [{'w': w, 's': 1.0 + k * 0.5, 'e': 1.4 + k * 0.5, 'p': 1.0} for k, w in enumerate(said)]
        lines = [{'n': 3, 'i0': 0, 'i1': 7}]
        plan = {'effects': [{'id': 'E01', 'kind': 'hearts', 'anchor': {'line': 'L3', 'say': 'three four'}, 'dur': 1.8},
                            {'id': 'E02', 'kind': 'love', 'anchor': {'line': 'L9', 'say': 'x'}, 'dur': 1.6}]}
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'transcript').mkdir()
            (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
            (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(lines))
            (pdir / 'timeline.json').write_text(json.dumps({'tracks': {'V1': [{'rec_in': 0.0, 'rec_range': [0.0, 20.0]}]}}))
            (pdir / 'polish.json').write_text(json.dumps(plan))
            with mock.patch.object(polish, 'sound_catalog', return_value=[]), \
                    mock.patch.object(polish, 'music_tracks', return_value={}), \
                    mock.patch('editkaro.gestures.found', return_value=MOMENTS):
                got, problems, notes = polish.check(pdir, quiet=True)
            self.assertFalse((pdir / 'read').exists())                       # the check looks, it measures nothing
        self.assertEqual(got['effects'][0]['where'], [0.54, 0.83])
        self.assertTrue(any('from your hands (heart at 0:10' in n for n in notes))
        self.assertTrue(any(p.startswith('E02: "where" must be') for p in problems))   # no hands there: still asked

    def test_the_polish_input_line_and_the_plans_suggestion(self):
        line = g.hands_line(None, MOMENTS)
        self.assertIn('L3 0:10.3 hands: heart 0.6 s at [0.54, 0.83] (hearts?)', line)
        self.assertNotIn('laughing', line)                                   # faces have no "where" for effects
        info = {3: {'a': 10.0}}
        with mock.patch('editkaro.gestures.found', return_value=MOMENTS), mock.patch.object(br, '_at', return_value='0:10'):
            notes = br.effect_notes(Path('nowhere'), {'effects': []}, [], info)
            self.assertEqual(len(notes), 1)
            self.assertIn('hands: heart 0.6 s at L3 (0:10): an effect (hearts) there?', notes[0])
            self.assertEqual(br.effect_notes(Path('nowhere'), {'effects': [{'line': 'L3', 'what': 'hearts'}]}, [], info), [])

    def test_the_reader_gets_a_picture_at_each_gesture(self):
        words = [{'w': 'a', 's': 0.0, 'e': 4.0}, {'w': 'b', 's': 9.0, 'e': 12.0}]
        facts = [{'n': 1, 'ws': [0], 'a': 0.0, 'b': 4.0, 'loudest': 0, 'wdb': {}},
                 {'n': 3, 'ws': [1], 'a': 9.0, 'b': 12.0, 'loudest': 1, 'wdb': {}}]
        pics = rd.picture_times(facts, words, 12.0, (), [MOMENTS[0]])
        self.assertIn(('L3 heart', 'hands', None, 10.3, 3), pics)


if __name__ == '__main__':
    unittest.main()
