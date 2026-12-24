"""EK-019 phase 2, the words: "aa" (come) is a word, only a drawn-out "aaa" is a filler sound; the same thought said again
in other words is offered, the last one stays. Made-up Ramayan lines; no speech model, no internet, and a pretend meaning
model (the real one is not loaded).

    python run.py test
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import cut as cutlib, takes as takeslib, thoughts, timeline as tl  # noqa: E402
from editkaro.common import is_filler, settings  # noqa: E402
from tests.test_editkaro import CFG, W, line, numbered  # noqa: E402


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


SAID = ['Namaste dosto aaj Ramayan ki baat karenge.',                     # L1
        'Ravan ki sena bahut badi thi.',                                  # L2: said again in L4, in another order
        'Hanuman ne samudra paar kiya.',                                  # L3
        'Itni badi sena sirf Ravan ke paas.',                             # L4
        'Vibhishan akela bhai tha jisne sach bola.',                      # L5: said again in L7, no word the same
        'Angad ka pair koi hila nahin saka.',                             # L6
        'Poore parivaar mein bas usi ne galat ko galat kaha.',            # L7
        'Kumbhakaran ki neend chhah mahine ki thi.',                      # L8
        'Chaliye milte hain agle video mein.']                            # L9
READ = {'thoughts': [{'thought': 'only Vibhishan spoke up', 'stays': 2, 'why': 'the last one says it whole',
                      'places': [{'line': 'L5', 'words': 'Vibhishan akela bhai tha jisne sach bola.'},
                                 {'line': 'L7', 'words': 'Poore parivar mein bas usi ne galat ko galat kaha'}]}], 'not_same': []}


def alike(texts):
    """A pretend meaning model: every clause is as near to every other one as the real model has unrelated lines."""
    v = np.full((len(texts), 2), 0.0, np.float32)
    v[:, 0] = 1.0
    return v * np.float32(np.sqrt(0.85))


class TheSameThoughtAgain(unittest.TestCase):
    """The owner: "sometimes the similar word doesn't repeat, I completely change the whole sentence"; and "you are becoming
    too harsh on cuts": an offer, never a cut."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdir = Path(self.tmp.name) / 'p'
        (self.pdir / 'transcript').mkdir(parents=True)
        self.record(SAID)

    def record(self, said, every=6.0, sources=None):
        self.words = [w for k, t in enumerate(said) for w in line(t, 1.0 + k * every, end='')]
        total = 1.0 + len(said) * every
        self.save(self.words, sources or [{'name': 'lanka.mp4', 'offset': 0.0, 'duration': total, 'file_duration': total}], total)

    def save(self, words, sources, total):
        (self.pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
        (self.pdir / 'transcript' / 'sentences.json').write_text(json.dumps(numbered(words)))
        (self.pdir / 'project.json').write_text(json.dumps({'name': 'p', 'duration': total, 'sources': sources}))

    def takes(self, embed=alike, **cfg):
        out = io.StringIO()
        with mock.patch.object(takeslib, 'settings', return_value={**settings(), **cfg}), redirect_stdout(out), \
                mock.patch.object(takeslib, 'find_actions', return_value=[]):
            data = takeslib.run(self.pdir, embed=embed)
        self.out = out.getvalue()
        return [g for g in data['groups'] if g['kind'] == 'THOUGHT']

    def answer(self, doc=READ, name='read-01.json'):
        (self.pdir / 'takes-meaning' / name).write_text(json.dumps(doc), encoding='utf-8')

    def check(self, *decisions):
        takes = json.loads((self.pdir / 'takes.json').read_text(encoding='utf-8'))
        rest = [{'group': g['id'], 'keep': 'all', 'sure': True} for g in takes['groups'] if g['kind'] != 'THOUGHT']
        project = json.loads((self.pdir / 'project.json').read_text())
        return cutlib.check(self.pdir, project, self.words, takes, {'decisions': rest + list(decisions)}, settings())

    def test_the_pair_is_offered_and_the_last_one_stays(self):
        got = self.takes()
        self.assertEqual([(g['id'], [t['line'] for t in g['takes'].values()], g['by']) for g in got], [('M2', [2, 4], 'code')])
        self.assertIn('keep B', got[0]['hint'])
        text = (self.pdir / 'takes.txt').read_text(encoding='utf-8')
        self.assertIn('THE SAME THOUGHT AGAIN?', text)
        self.assertIn('>>Itni badi sena sirf Ravan ke paas.<< Vibhishan akela', text)         # with the words around it
        self.assertIn('takes-meaning/read-01.txt', self.out)

    def test_other_words_altogether_are_found_by_the_reading(self):
        self.takes()
        page = (self.pdir / 'takes-meaning' / 'read-01.txt').read_text(encoding='utf-8')
        self.assertIn('L7 0:37 Poore parivaar mein bas usi ne galat ko galat kaha.', page)
        self.assertIn('M2: L2 "Ravan ki sena bahut badi thi." ~ L4', page)
        self.answer({**READ, 'not_same': [{'id': 'M2', 'why': 'two armies'}]})
        got = self.takes()
        self.assertEqual([(g['id'], [t['line'] for t in g['takes'].values()], g['by']) for g in got], [('M5', [5, 7], 'reader')])
        self.assertIn('the reader: keep B (the last one says it whole)', got[0]['hint'])
        self.assertNotIn('to read once', self.out)                                            # read: never asked again
        self.assertEqual([g['id'] for g in self.takes()], ['M5'])                             # and it stays known

    def test_the_reading_survives_a_move(self):
        self.takes()
        self.answer()
        self.takes()
        half = 25.0                                                      # lines 5-9 now play before lines 1-4
        total = 1.0 + len(SAID) * 6.0
        late = [{**w, 's': round(w['s'] - half, 3), 'e': round(w['e'] - half, 3)} for w in self.words if w['s'] >= half]
        early = [{**w, 's': round(w['s'] + total - half, 3), 'e': round(w['e'] + total - half, 3)} for w in self.words if w['s'] < half]
        src = {'name': 'lanka.mp4', 'file_duration': total}
        self.save(late + early, [{**src, 'offset': 0.0, 'duration': total - half, 'in': half},
                                 {**src, 'offset': total - half, 'duration': half}], total)
        got = self.takes()
        self.assertEqual([[t['line'] for t in g['takes'].values()] for g in got if g['by'] == 'reader'], [[1, 3]])
        self.assertIn('to read once', self.out)                          # new neighbours: worth one more reading

    def test_an_answer_about_the_old_order_is_never_used(self):
        self.takes()
        self.answer()                                                    # read, but the lines move before `takes` runs again
        project = json.loads((self.pdir / 'project.json').read_text())
        project['sources'] = [{**project['sources'][0], 'duration': 25.0}, {**project['sources'][0], 'offset': 25.0, 'in': 25.0}]
        (self.pdir / 'project.json').write_text(json.dumps(project))
        for _ in range(2):
            self.assertEqual([g['by'] for g in self.takes()], ['code'])
            self.assertIn('to read once', self.out)

    def test_an_offer_never_cuts_by_itself(self):
        self.takes()
        removals, errors, warns = self.check()
        self.assertEqual((removals, errors), ([], []))
        self.assertIn('M2 (they stay whole)', ' '.join(warns))
        removals, errors, _ = self.check({'group': 'M2', 'keep': 'all', 'reason': 'two armies', 'sure': True})
        self.assertEqual((removals, errors), ([], []))

    def test_a_decision_needs_its_reason_and_one_take_always_stays(self):
        self.takes()
        self.answer()
        self.takes()
        removals, errors, _ = self.check({'group': 'M5', 'keep': ['B'], 'reason': 'only Vibhishan spoke up: L7 says it', 'sure': True})
        self.assertEqual(errors, [])                                     # not one word is said again, and that is fine here
        self.assertEqual([(r['kind'], r['label']) for r in removals], [('thought', 'A')])
        self.assertIn('the same thought is said at 0:37', removals[0]['said_once_ok'])
        self.assertIn('give a reason', ' '.join(self.check({'group': 'M5', 'keep': ['B'], 'sure': True})[1]))
        gone = self.check({'group': 'M5', 'remove': ['A', 'B'], 'reason': 'both', 'sure': True})[1]
        self.assertIn('SAID ONCE', ' '.join(gone))
        cut_out = self.check({'group': 'M5', 'remove': [[25.0, 28.4]], 'reason': 'by hand', 'sure': True})[1]
        self.assertIn('SAID ONCE', ' '.join(cut_out))                    # a range of its own keeps the old protection

    def test_far_apart_is_a_callback(self):
        self.record(SAID[:4], every=60.0)
        self.assertEqual(self.takes(), [])

    def test_the_way_back(self):
        self.assertEqual(self.takes(retakes_by_meaning=False), [])
        self.assertFalse((self.pdir / 'takes-meaning').exists())
        self.assertNotIn('THE SAME THOUGHT', (self.pdir / 'takes.txt').read_text(encoding='utf-8'))

    def test_without_the_model_only_the_reading(self):
        self.assertEqual(self.takes(embed=None), [])                     # the tests' EDITKARO_MEANING=off
        self.assertIn('only the reading finds them', self.out)
        self.answer()
        self.assertEqual([g['id'] for g in self.takes(embed=None)], ['M5'])

    def test_a_wrong_answer_is_said_and_kept_out(self):
        self.takes()
        self.answer({'thoughts': [{'thought': 'x', 'stays': 1, 'places': [
            {'line': 'L5', 'words': 'Vibhishan akela bhai tha'}, {'line': 'L7', 'words': 'Sita ne agni pariksha di'}]}]})
        self.assertEqual([g['id'] for g in self.takes()], ['M2'])
        self.assertIn('"Sita ne agni pariksha di" is not said at L7', self.out)
        self.answer([])
        self.takes()
        self.assertIn('not the asked format', self.out)

    def test_a_long_recording_is_read_in_parts_that_overlap(self):
        with mock.patch.object(thoughts, 'PART_TOKENS', 40), mock.patch.object(thoughts, 'REACH_S', 13.0):
            self.takes()
            files = sorted((self.pdir / 'takes-meaning').glob('read-*.txt'))
            self.assertGreater(len(files), 1)
            pages = [{x.split()[0] for x in f.read_text(encoding='utf-8').splitlines() if x[:1] == 'L'} for f in files]
            self.assertEqual(set().union(*pages), {f'L{n}' for n in range(1, 10)})
            self.assertTrue(all(a & b for a, b in zip(pages, pages[1:])))
            self.answer()
            self.takes()
            self.assertIn('not read yet', self.out)                      # one part answered: wait for the others
            for f in files[1:]:
                self.answer(READ, f.stem + '.json')                      # two parts found the same thought: one group
            self.assertEqual([g['id'] for g in self.takes() if g['by'] == 'reader'], ['M5'])

    def test_joining_the_helpers_parts_keeps_the_thoughts(self):
        (self.pdir / 'takes-parts').mkdir()
        (self.pdir / 'takes-parts' / 'part-01.json').write_text(json.dumps({'decisions': [{'group': 'G1', 'keep': ['B']}]}))
        (self.pdir / 'cut.json').write_text(json.dumps({'decisions': [{'group': 'G1', 'keep': 'all'}, {'group': 'M5', 'keep': ['B']}]}))
        with redirect_stdout(io.StringIO()):
            cutlib.merge_parts(self.pdir)
        got = json.loads((self.pdir / 'cut.json').read_text(encoding='utf-8'))['decisions']
        self.assertEqual(got, [{'group': 'G1', 'keep': ['B']}, {'group': 'M5', 'keep': ['B']}])


if __name__ == '__main__':
    unittest.main()
