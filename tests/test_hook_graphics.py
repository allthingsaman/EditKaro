"""2.1.0 (task 004): a hook that ends on a filler or a broken-off sentence is warned about; a rank, divider, topic tag,
like or subscribe graphic stays out of the hook unless it says "hook": true; words behind his head of 3 words or more
are stacked unless they say "stack": false. Made-up Ramayan lines (no real recording)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import brief, graphics  # noqa: E402
from editkaro.common import DEFAULT_SETTINGS  # noqa: E402
from tests.test_editkaro import line  # noqa: E402


def lines_of(*texts):
    """words and {n: (first, last, clean start, clean end)} for lines said 3 s apart."""
    words, info = [], {}
    for n, t in enumerate(texts, 1):
        end = '' if t.endswith('~') else '.'
        ws = line(t.rstrip('~'), n * 3.0, end=end)
        info[n] = (len(words), len(words) + len(ws) - 1, ws[0]['s'], ws[-1]['e'])
        words += ws
    return words, info


def warns(texts, a, b):
    words, info = lines_of(*texts)
    return brief.hook_end_warnings({'opening': {'kind': 'cold_open', 'from': f'L{a}', 'to': f'L{b}'}}, words, info)


class HookEnd(unittest.TestCase):
    def test_ending_on_a_joining_word_warns_and_suggests_a_line(self):
        w = warns(['Ram ji ne Ravan ko haraya', 'Hanuman ji ne Lanka jalayi', 'Phir Sita ji ko dekha toh~'], 1, 3)
        self.assertEqual(len(w), 1)
        self.assertIn('L3', w[0])
        self.assertIn('"toh"', w[0])
        self.assertIn('end on L2', w[0])                              # the nearest earlier line that ends cleanly

    def test_ending_on_a_filler_warns(self):
        w = warns(['Ram ji ne Ravan ko haraya', 'Hanuman ji ne Lanka jalayi umm'], 1, 2)
        self.assertEqual(len(w), 1)
        self.assertIn('filler', w[0])
        self.assertIn('end on L1', w[0])

    def test_a_clean_end_is_quiet(self):
        self.assertEqual(warns(['Ram ji ne Ravan ko haraya', 'Hanuman ji ne Lanka jalayi'], 1, 2), [])

    def test_a_finished_sentence_ending_on_a_small_word_is_fine(self):
        self.assertEqual(warns(['Ram ji ne Ravan ko haraya', 'Yeh sab Ram ji ke bina nahi hota mere se'], 1, 2), [])

    def test_a_line_running_straight_into_the_next_warns(self):
        words, info = lines_of('Ram ji ne Ravan ko haraya', 'Hanuman ji ne Lanka jalayi~', 'Phir sab khush hue')
        info[3] = (info[3][0], info[3][1], info[2][3] + 0.2, info[3][3])        # the next line starts at once
        o = {'opening': {'kind': 'cold_open', 'from': 'L1', 'to': 'L2'}}
        self.assertIn('not finished', brief.hook_end_warnings(o, words, info)[0])

    def test_no_clean_line_to_suggest_says_so(self):
        w = warns(['Ram ji ne Ravan ko haraya toh~'], 1, 1)
        self.assertIn('pick a line that ends a sentence', w[0])

    def test_only_a_cold_open_is_looked_at(self):
        words, info = lines_of('Ram ji toh~')
        self.assertEqual(brief.hook_end_warnings({'opening': {'kind': 'as_recorded'}}, words, info), [])


class GraphicsInTheHook(unittest.TestCase):
    def test_list_graphics_stay_out_unless_they_say_so(self):
        with mock.patch.object(graphics, 'settings', return_value={}):
            for kind in ('rank', 'divider', 'topic', 'like', 'subscribe'):
                self.assertFalse(graphics.in_hook({'kind': kind}), kind)
                self.assertTrue(graphics.in_hook({'kind': kind, 'hook': True}), kind)
            for kind in ('title', 'nametag', 'stat', 'quote', 'mark', 'emoji', 'behind'):
                self.assertTrue(graphics.in_hook({'kind': kind}), kind)
            self.assertFalse(graphics.in_hook({'kind': 'title', 'hook': False}))

    def test_the_setting_turns_the_default_off(self):
        with mock.patch.object(graphics, 'settings', return_value={'graphics_in_hook': True}):
            self.assertTrue(graphics.in_hook({'kind': 'rank'}))
            self.assertFalse(graphics.in_hook({'kind': 'rank', 'hook': False}))

    def test_its_sounds_follow_the_same_rule(self):
        src = (ROOT / 'editkaro' / 'polish.py').read_text(encoding='utf-8')
        self.assertIn('not in_hook(g)', src)

    def test_the_settings_are_known(self):
        self.assertIs(DEFAULT_SETTINGS['graphics_in_hook'], False)
        self.assertIs(DEFAULT_SETTINGS['stack_words'], True)


class StackedWords(unittest.TestCase):
    def test_three_words_or_more_are_stacked_by_default(self):
        with mock.patch.object(graphics, 'settings', return_value={}):
            g = lambda t, **k: {'kind': 'behind', 'words': {'text': t}, **k}      # noqa: E731
            self.assertTrue(graphics.stacked(g('RAM SITA LAKSHMAN')))
            self.assertTrue(graphics.stacked(g('RAM VERSUS RAVAN KI KAHANI')))
            self.assertFalse(graphics.stacked(g('RAM SITA')))                     # 1-2 words stay on one line
            self.assertFalse(graphics.stacked(g('RAVAN')))
            self.assertFalse(graphics.stacked(g('RAM SITA LAKSHMAN', stack=False)))
            self.assertTrue(graphics.stacked(g('RAM SITA', stack=True)))
            self.assertFalse(graphics.stacked({'kind': 'title', 'words': {'text': 'RAM SITA LAKSHMAN'}}))

    def test_the_setting_turns_it_off(self):
        with mock.patch.object(graphics, 'settings', return_value={'stack_words': False}):
            self.assertFalse(graphics.stacked({'kind': 'behind', 'words': {'text': 'RAM SITA LAKSHMAN'}}))


if __name__ == '__main__':
    unittest.main()
