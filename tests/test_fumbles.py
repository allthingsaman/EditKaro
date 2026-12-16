"""2.1.0 (task 001): the cut catches fumbles the retake finders missed: a sentence broken off on a joining word and
started again in new words, the same idea said again, a phrase said twice, a stray word; and the cut check stops at a
removal whose first words are said nowhere close by. Made-up Ramayan lines (no real recording)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import cut as cutlib, takes as takeslib  # noqa: E402
from tests.test_editkaro import CFG, find_groups, line, numbered  # noqa: E402

OFF = {**CFG, 'takes_other_words': False}


def groups_of(words, kind, cfg=None):
    lines = numbered(words)
    groups, _ = takeslib.build(None, {}, words, lines, {}, cfg or CFG)
    return [g for g in groups if g['kind'] == kind]


def after(words, gap):
    """Where the next line starts: `gap` seconds after the last word."""
    return words[-1]['e'] + gap


class BrokenOff(unittest.TestCase):
    def setUp(self):
        self.words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        self.words += line('Ram ji ne Sita ko dhoondhne ke', 6.0, end='')                  # stops on "ke"
        self.words += line('Hanuman ji ne Lanka mein Sita ko dhoondha', after(self.words, 1.2))

    def test_a_stop_on_a_joining_word_and_a_new_start_is_a_group(self):
        g = groups_of(self.words, 'BROKEN')
        self.assertEqual(len(g), 1, g)
        self.assertIn('ke', g[0]['takes']['A']['text'])
        self.assertTrue(g[0]['takes']['B']['text'].startswith('Hanuman'))
        self.assertTrue(any('stops on "ke"' in n for n in g[0]['notes']), g[0]['notes'])
        self.assertTrue(g[0]['hint'].startswith('keep B'), g[0]['hint'])

    def test_no_pause_after_the_joining_word_is_no_stop(self):
        words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        words += line('Ram ji ne Sita ko dhoondhne ke liye Lanka gaye', 6.0)
        self.assertEqual(groups_of(words, 'BROKEN'), [])

    def test_a_hesitation_word_alone_is_not_a_broken_sentence(self):
        words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        words += line('To', 6.0, end=',')
        words += line('Ek Hanuman ji the jo bahut balvan the', after(words, 1.5))
        self.assertEqual(groups_of(words, 'BROKEN'), [])

    def test_a_word_that_cannot_end_a_sentence_counts_without_a_repeated_word(self):
        words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        words += line('Ram ji ne Sita ko dhoondhne ke', 6.0, end='')
        words += line('Phir Lanka ki taraf badhe', after(words, 1.2))
        self.assertEqual(len(groups_of(words, 'BROKEN')), 1)

    def test_a_word_that_can_end_a_sentence_needs_the_new_start_to_repeat_a_word(self):
        # "... Lanka mein jaane ka." is a whole sentence; only a repeated word ("Hanuman") shows it was broken off
        words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        words += line('Hanuman ji ka Lanka mein jaane ka', 6.0)
        words += line('Phir Ravan ki sabha lagi', after(words, 1.2))
        self.assertEqual(groups_of(words, 'BROKEN'), [])
        words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        words += line('Hanuman ji ka Lanka mein jaane ka', 6.0)
        words += line('Hanuman ji phir Ravan ki sabha mein gaye', after(words, 1.2))
        self.assertEqual(len(groups_of(words, 'BROKEN')), 1)

    def test_hindi_tha_is_not_the_english_the(self):
        words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        words += line('Ram ji vanvaas mein the', 6.0)
        words += line('Ram ji ne Lanka par chadhai ki', after(words, 1.2))
        self.assertEqual(groups_of(words, 'BROKEN'), [])

    def test_the_switch_turns_it_off(self):
        self.assertEqual(groups_of(self.words, 'BROKEN', OFF), [])

    def test_the_owner_can_add_a_joining_word(self):
        keys = takeslib.load_joining(ROOT / 'data' / 'joining_words.txt')
        for w in ('se', 'ke', 'and', 'yaar', 'bhi'):
            self.assertIn(takeslib.loose(w), keys)


class SaidAgain(unittest.TestCase):
    A = 'Ravan ne Sita ko Lanka mein bandi banaya tha aur Ram ji ko kuch pata nahin tha'
    B = 'Hanuman ji ne dekha Sita Lanka mein bandi hain aur Ram ke liye rote hain'

    def lines(self, *texts):
        words, t = [], 0.0
        for x in texts:
            words += line(x, t)
            t = after(words, 4.0)
        return words

    def test_the_same_run_of_words_said_again_is_a_group(self):
        g = groups_of(self.lines('Namaste dosto aaj Ramayan ki baat hai', self.A, self.B), 'SAID_AGAIN')
        self.assertEqual(len(g), 1, g)
        self.assertEqual(len(g[0]['takes']), 2)
        self.assertTrue(g[0]['takes']['B']['text'].startswith('Hanuman'))
        self.assertIn('keep B', g[0]['hint'])

    def test_a_run_most_of_the_video_says_is_its_subject_not_a_repeat(self):
        texts = ['Namaste dosto aaj Ramayan ki baat hai', self.A, self.B,
                 'Ashok vatika mein Sita Lanka bandi rahin ye sabko pata hai',
                 'Dekhiye Vibhishan ne bhi Sita Lanka bandi hone ka dukh jataya']
        self.assertEqual(groups_of(self.lines(*texts), 'SAID_AGAIN'), [])

    def test_lines_more_than_a_minute_apart_are_not_compared(self):
        words = line(self.A, 0.0) + line(self.B, 90.0)
        self.assertEqual(groups_of(words, 'SAID_AGAIN'), [])

    def test_the_switch_turns_it_off(self):
        self.assertEqual(groups_of(self.lines(self.A, self.B), 'SAID_AGAIN', OFF), [])


class PhraseAndStray(unittest.TestCase):
    def test_a_phrase_said_twice_in_a_row_is_a_stutter(self):
        words = line('Ravan ne Sita ko uthaya aur Lanka mein bandi Lanka mein bandi', 0.0)
        g = groups_of(words, 'FUMBLE')
        self.assertEqual(len(g), 1, g)
        self.assertIn('phrase said twice', g[0]['what'])
        self.assertEqual(g[0]['options']['X']['text'], 'Lanka mein bandi')

    def test_a_phrase_said_twice_with_a_long_pause_between_is_not(self):
        words = line('Ravan ne Sita ko', 0.0) + line('Ravan ne Sita ko uthaya aur Lanka le gaya', 4.0)
        self.assertEqual([g for g in groups_of(words, 'FUMBLE') if 'phrase' in g['what']], [])

    def test_a_stray_word_before_a_line_with_it_again(self):
        words = line('Namaste dosto aaj Ramayan ki baat hai Sita', 0.0, end=',')
        words += line('Aur kyonki Sita Lanka mein bandi thi', after(words, 0.8))
        g = groups_of(words, 'FUMBLE')
        self.assertEqual(len(g), 1, g)
        self.assertIn('stray word', g[0]['what'])
        self.assertEqual(g[0]['options']['X']['text'], 'Sita,')

    def test_a_word_with_no_pause_after_it_is_not_stray(self):
        words = line('Namaste dosto aaj Ramayan ki baat hai Sita Lanka mein bandi thi Sita', 0.0)
        self.assertEqual(groups_of(words, 'FUMBLE'), [])

    def test_the_switch_turns_them_off(self):
        words = line('Ravan ne Sita ko uthaya aur Lanka mein bandi Lanka mein bandi', 0.0)
        self.assertEqual(groups_of(words, 'FUMBLE', OFF), [])

    def test_a_stumble_inside_a_kept_take_is_its_own_group(self):
        # the first try is said again whole after a pause; the phrase twice sits in the LAST take (the one that stays)
        words = line('Hanuman ji ne Lanka mein aag laga di aur', 0.0, end='')
        words += line('Hanuman ji ne Lanka mein aag Lanka mein aag laga di', after(words, 1.5))
        kinds = [g['kind'] for g in find_groups(words)]
        self.assertIn('FUMBLE', kinds, kinds)


class NothingNewWhenOff(unittest.TestCase):
    def test_off_finds_exactly_what_it_found_before(self):
        words = line('Namaste dosto aaj Ramayan ki baat hai', 0.0)
        words += line('Ram ji ne Sita ko dhoondhne ke', 6.0, end='')
        words += line('Hanuman ji ne Lanka mein Sita ko dhoondha', after(words, 1.2))
        words += line('Ravan ne Sita ko Ravan ne Sita ko uthaya aur Lanka le gaya', after(words, 5.0))
        off = [g['kind'] for g in groups_of_all(words, OFF)]
        self.assertFalse({'BROKEN', 'SAID_AGAIN'} & set(off), off)
        on = [g['kind'] for g in groups_of_all(words, CFG)]
        self.assertIn('BROKEN', on)


def groups_of_all(words, cfg):
    groups, _ = takeslib.build(None, {}, words, numbered(words), {}, cfg)
    return groups


class StartOfARemoval(unittest.TestCase):
    """A take mostly said again, whose first two words nothing nearby says."""

    def setUp(self):
        self.words = line('Namaste dosto aaj hum Ramayan ki baat karenge', 0.0)
        self.words += line('Mujhe Sita chaahiye kyonki Ram ji ke bina Ayodhya soona hai', 30.0)     # the take that goes
        self.words += line('Kyonki Ram ji ke bina Ayodhya soona hai', 36.0)                         # the one that stays
        self.words += line('Aur ye kahani yahin khatam hoti hai dosto', 100.0)
        self.total = self.words[-1]['e'] + 1
        self.a, self.b = self.words[8]['s'], self.words[18]['e']                                    # "Mujhe" .. "hai."

    def removal(self, **kw):
        return {'range': [self.a - 0.02, self.b + 0.02], 'kind': 'retake', 'group': 'G1', 'label': 'A', **kw}

    def test_the_first_two_words_said_nowhere_close_stop_the_removal(self):
        hit = cutlib.edge_lost(self.words, [self.removal()], set(), self.total)
        self.assertIn(0, hit)
        p, q, side = hit[0]
        self.assertEqual((self.words[p]['w'], self.words[q]['w'], side), ('Mujhe', 'Sita', 'start'))

    def test_one_of_them_said_again_close_by_is_fine(self):
        words = [dict(w) for w in self.words]
        words[22]['w'] = 'Sita'                     # "Sita" is said in the take that stays
        self.assertEqual(cutlib.edge_lost(words, [self.removal()], set(), self.total), {})

    def test_edge_ok_silences_it_and_said_once_ok_does_not(self):
        self.assertEqual(cutlib.edge_lost(self.words, [self.removal(edge_ok='a lead-in I do not want')], set(), self.total), {})
        self.assertIn(0, cutlib.edge_lost(self.words, [self.removal(said_once_ok='said again')], set(), self.total))

    def test_check_names_the_words(self):
        takes = {'groups': [{'id': 'G1', 'kind': 'RETAKE', 'range': [self.a, self.words[-8]['e']],
                             'takes': {'A': {'range': [self.a, self.b]},
                                       'B': {'range': [self.words[19]['s'], self.words[26]['e']]}},
                             'options': {}}]}
        cut = {'decisions': [{'group': 'G1', 'keep': ['B'], 'reason': 'said again', 'sure': True,
                              'said_once_ok': 'said again'}]}
        _, errors, _ = cutlib.check(None, {'duration': self.total}, self.words, takes, cut, CFG)
        self.assertTrue(any('SAID ONCE (start)' in e and 'Mujhe Sita' in e for e in errors), errors)
        cut['decisions'][0]['edge_ok'] = 'not for the viewer'
        _, errors, _ = cutlib.check(None, {'duration': self.total}, self.words, takes, cut, CFG)
        self.assertEqual(errors, [])

    def test_setup_chatter_at_the_start_of_the_recording_is_not_checked(self):
        words = line('Recording on hai bhai chalo shuru karte hain', 0.0) + line('Ram ji ne Sita ko dhoondha', 12.0)
        r = {'range': [0.0, 4.0], 'kind': 'extra', 'group': None, 'label': None}
        self.assertEqual(cutlib.edge_lost(words, [r], set(), 200.0), {})


if __name__ == '__main__':
    unittest.main()
