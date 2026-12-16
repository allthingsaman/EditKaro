"""2.1.0 (task 005): an action with no words stays. Made-up Ramayan lines and made-up pictures (no video, no ffmpeg):
a fake grabber gives grey frames, a bright block is "something that happens on screen"."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import actions, timeline as tl  # noqa: E402
from tests.test_editkaro import CFG, line, numbered  # noqa: E402

H, W = 54, 96


def still(n=1):
    return np.full((H, W, 3), 90, np.uint8)


def block(share):
    """A frame with a bright block covering `share` of the picture."""
    img = still()
    img[:, :int(W * share)] = 250
    return img


def grabber(script):
    """script: {second: share of the picture covered by a block at that moment (0.3 s either side)}."""
    def grab(path, a, b):
        t = a
        while t < b - 1e-6:
            yield t, block(max([v for k, v in script.items() if abs(t - k) <= 0.3] or [0.0]))
            t += 1 / actions.FPS
    return grab


def talk(gap_after_first, tail=0.0, bye=False):
    words = line('Ram ji ne Ravan ko haraya', 0.0)
    words += line('Phir Sita ji wapas aayi', words[-1]['e'] + gap_after_first)
    if bye:
        words += line('Bye bye dosto', words[-1]['e'] + 0.3)
    return words


def run(words, script, cfg=None, total=None):
    lines = numbered(words)
    project = {'sources': [{'path': 'x.mp4', 'offset': 0.0, 'duration': 99.0}], 'duration': total or words[-1]['e'] + 1}
    with tempfile.TemporaryDirectory() as d:
        return actions.find(Path(d), project, words, lines, cfg or {'keep_action': True}, grabber(script))


class Finding(unittest.TestCase):
    def test_a_still_pause_is_no_action(self):
        self.assertEqual(run(talk(6.0), {}), [])

    def test_something_on_screen_in_a_long_pause_is_an_action(self):
        words = talk(6.0)
        t = words[5]['e'] + 2.0
        got = run(words, {t: 0.6, t + 0.5: 0.6})
        self.assertEqual(len(got), 1, got)
        a = got[0]
        self.assertTrue(t - 1.5 <= a['range'][0] <= t, a)
        self.assertTrue(t <= a['range'][1] <= t + 2.5, a)
        self.assertIn('takes-actions/A1.jpg', a['picture'])

    def test_a_short_pause_is_not_looked_at(self):
        words = talk(1.2)
        self.assertEqual(run(words, {words[5]['e'] + 0.5: 0.9}), [])

    def test_a_small_move_is_not_an_action(self):
        words = talk(6.0)
        t = words[5]['e'] + 2.0
        self.assertEqual(run(words, {t: 0.15, t + 0.5: 0.15}), [])

    def test_in_the_middle_of_the_talk_it_is_listed_not_kept(self):
        words = talk(6.0) + line('Hanuman ji Lanka gaye', 20.0)
        t = words[5]['e'] + 2.0
        got = run(words, {t: 0.6, t + 0.5: 0.6})
        self.assertEqual([(a['where'], a['keep']) for a in got], [('between', False)])

    def test_after_the_goodbye_it_is_kept(self):
        words = talk(1.0, bye=True)
        t = words[-1]['e'] + 2.0
        got = run(words, {t: 0.7, t + 0.5: 0.7}, total=words[-1]['e'] + 8)
        self.assertEqual([(a['where'], a['keep']) for a in got], [('end', True)])

    def test_a_pause_after_the_goodbye_with_words_after_it_is_kept(self):
        words = talk(1.0, bye=True) + line('Ek aur baat', 40.0)
        t = words[7]['e'] + 2.0
        got = run(words, {t: 0.7, t + 0.5: 0.7})
        self.assertEqual([(a['where'], a['keep']) for a in got], [('after the goodbye', True)])

    def test_only_the_first_move_of_a_pause_is_kept_by_itself(self):
        words = talk(1.0, bye=True)
        e = words[-1]['e']
        got = run(words, {e + 2.0: 0.7, e + 2.5: 0.7, e + 7.0: 0.3, e + 7.5: 0.9}, total=e + 12)
        self.assertEqual([a['keep'] for a in got], [True, False], got)

    def test_the_switch(self):
        words = talk(1.0, bye=True)
        t = words[-1]['e'] + 2.0
        self.assertEqual(run(words, {t: 0.7, t + 0.5: 0.7}, {'keep_action': False}, total=t + 6), [])

    def test_the_takes_line_is_one_line_with_the_picture(self):
        a = {'id': 'A1', 'range': [10.0, 14.0], 'score': 0.62, 'where': 'end', 'keep': True, 'before': 'haraya.',
             'picture': 'takes-actions/A1.jpg'}
        s = actions.text(a)
        self.assertNotIn('\n', s)
        self.assertTrue(s.endswith('takes-actions/A1.jpg'))


class Keeping(unittest.TestCase):
    def test_kept_ranges_and_trim(self):
        takes = {'actions': [{'id': 'A1', 'range': [1, 2], 'keep': True}, {'id': 'A2', 'range': [5, 6], 'keep': False},
                             {'id': 'A3', 'range': [8, 9], 'keep': True}]}
        self.assertEqual(actions.kept(takes, {}, {'keep_action': True}), [(1, 2), (8, 9)])
        self.assertEqual(actions.kept(takes, {'trim_actions': ['A1']}, {}), [(8, 9)])
        self.assertEqual(actions.kept(takes, {'trim_actions': True}, {}), [])
        self.assertEqual(actions.kept(takes, {}, {'keep_action': False}), [])

    def test_the_tail_starts_after_a_kept_action(self):
        words = line('Ram ji aaye', 0.0)
        total = words[-1]['e'] + 10
        self.assertEqual(tl.head_tail(words, [False] * 3, total)[-1][2], 'tail')
        tail = tl.head_tail(words, [False] * 3, total, [(words[-1]['e'] + 1.0, words[-1]['e'] + 4.0)])
        self.assertEqual(tail[-1][2], 'tail')
        self.assertAlmostEqual(tail[-1][0], words[-1]['e'] + 4.0, places=2)
        whole = tl.head_tail(words, [False] * 3, total, [(words[-1]['e'] + 1.0, total)])
        self.assertTrue(all(x[2] != 'tail' for x in whole))

    def test_the_rest_of_a_pause_is_still_shortened_around_the_action(self):
        words = line('Ram ji aaye', 0.0) + line('Sita ji gayi', 20.0)
        gone = [False] * len(words)
        e = words[2]['e']
        plain = tl.pause_cuts(words, gone, [], CFG)
        self.assertEqual(len(plain), 1)
        around = tl.pause_cuts(words, gone, [], CFG, (), (), [(e + 5.0, e + 8.0)])
        self.assertEqual(len(around), 2, around)
        self.assertLessEqual(around[0][1], e + 5.0 + 1e-6)
        self.assertGreaterEqual(around[1][0], e + 8.0 - 1e-6)
        # a keep_pauses entry keeps the pause whole, as before
        self.assertEqual(tl.pause_cuts(words, gone, [], CFG, (), [(e + 5.0, e + 8.0)]), [])


if __name__ == '__main__':
    unittest.main()
