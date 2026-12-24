"""EK-019 phase 2, the words: "aa" (come) is a word, only a drawn-out "aaa" is a filler sound. Made-up Ramayan lines; no
speech model, no meaning model, no internet.

    python run.py test
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import cut as cutlib, takes as takeslib, timeline as tl  # noqa: E402
from editkaro.common import is_filler  # noqa: E402
from tests.test_editkaro import CFG, W, line  # noqa: E402


class AaIsAWord(unittest.TestCase):
    """The owner's "maja aa raha tha" lost its "aa" as if it were an "uhh"."""

    def test_a_short_aa_is_a_word_and_a_held_one_is_a_sound(self):
        self.assertFalse(is_filler(W('aa', 1.0, 1.12)))
        self.assertFalse(is_filler(W('आ', 1.0, 1.2)))
        self.assertTrue(is_filler(W('Aa,', 1.0, 1.7)))
        self.assertFalse(is_filler('aa'))                                   # no length known: a word stays
        for sound in ('aaa', 'aaaah', 'um', 'Uhh,', 'hmm'):
            self.assertTrue(is_filler(W(sound, 1.0, 1.1)), sound)
        for word in ('aaj', 'aao', 'aaya', 'matlab', 'a'):
            self.assertFalse(is_filler(W(word, 1.0, 1.9)), word)

    def test_hanuman_aa_raha_hai_stays_whole(self):
        words = [W('Hanuman', 0.0, 0.4), W('aa', 0.75, 0.9), W('raha', 1.2, 1.5), W('hai.', 1.5, 1.8)]
        self.assertEqual(tl.pause_cuts(words, [False] * 4, [], CFG), [])
        words[1] = W('aa', 0.6, 1.15)                                       # held for half a second: "Hanuman aaa raha"
        self.assertEqual([c[2] for c in tl.pause_cuts(words, [False] * 4, [], CFG)], ['filler'])

    def test_the_other_readers_of_the_words_count_it_too(self):
        words = line('Hanuman aa gaya', 0.0, dur=0.2)
        self.assertTrue(all(takeslib.keyed(words)))
        self.assertEqual(len(cutlib.must_cover(words, range(3), set())), 3)
        held = [W('Hanuman', 0.0, 0.4), W('aa', 0.5, 1.2), W('gaya.', 1.3, 1.6)]
        self.assertEqual(takeslib.keyed(held)[1], '')


if __name__ == '__main__':
    unittest.main()
