"""2.1.0, task 008: the critic hears the cut. A fumble the cut kept (takes.json's BROKEN, SAID_AGAIN, FUMBLE groups)
reaches the critic as a fact with its edit time; an intentional or unsure one does not; the switch; the score."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import critic as cr  # noqa: E402
from tests.test_storyboard import project  # noqa: E402


def takes_json(pdir, words):
    def tk(i0, i1):
        return {'range': [words[i0]['s'], words[i1]['e']], 'words': [i0, i1], 'text': ' '.join(w['w'] for w in words[i0:i1 + 1]),
                'notes': []}
    groups = [
        {'id': 'G1', 'kind': 'BROKEN', 'takes': {'A': tk(0, 3), 'B': tk(8, 15)}, 'options': {}, 'notes': []},
        {'id': 'G2', 'kind': 'SAID_AGAIN', 'takes': {'A': tk(16, 19), 'B': tk(24, 31)}, 'options': {}, 'notes': []},
        {'id': 'G3', 'kind': 'FUMBLE', 'takes': {}, 'options': {'X': tk(34, 34)}, 'what': '"Ram" said 2 times', 'notes': []},
        {'id': 'G4', 'kind': 'BROKEN', 'takes': {'A': tk(40, 43), 'B': tk(48, 55)}, 'options': {}, 'notes': []},
        {'id': 'G5', 'kind': 'RETAKE', 'takes': {'A': tk(56, 59), 'B': tk(60, 63)}, 'options': {}, 'notes': []}]
    (pdir / 'takes.json').write_text(json.dumps({'groups': groups}))


class TheCriticHearsTheCut(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.pdir, self.words, self.tl = project(self.d.name, n_lines=12, every=5.0)
        takes_json(self.pdir, self.words)

    def tearDown(self):
        self.d.cleanup()

    def facts(self, decisions=(), **cfg):
        (self.pdir / 'cut.json').write_text(json.dumps({'decisions': list(decisions)}))
        with mock.patch('editkaro.common.settings', return_value=cfg):
            return cr.hears_cut(self.pdir, self.tl, quiet=True)

    def test_kept_groups_become_facts_with_their_edit_time(self):
        out = self.facts()
        self.assertEqual([f[5] for f in out], [['G1'], ['G2'], ['G3'], ['G4']])     # a RETAKE is not this task's
        self.assertTrue(all(f[0] == 'fumble_left' for f in out))
        self.assertAlmostEqual(out[0][1], self.words[0]['s'], delta=0.05)           # all kept: the clean time is the same
        self.assertIn('stopped half-way', out[0][3])
        self.assertIn('twice', out[1][3])
        self.assertIn('remove 0:0', out[0][4])

    def test_intentional_unsure_and_removed_are_left_out(self):
        dec = [{'group': 'G1', 'keep': 'all', 'reason': 'said twice on purpose, a joke', 'sure': True},
               {'group': 'G2', 'keep': 'all', 'reason': 'maybe', 'sure': False}]
        self.assertEqual([f[5] for f in self.facts(dec)], [['G3'], ['G4']])
        # the first take of G4 and the stumble G3 cut out of the edit: nothing kept twice, so no fact
        a = self.words[34]
        self.tl['tracks']['V1'] = [{**self.tl['tracks']['V1'][0], 'rec_range': [0.0, a['s'] - 0.05]}]
        out = self.facts(dec)
        self.assertEqual(out, [])

    def test_a_stumble_already_cut_is_not_called_still_in(self):
        """EK-020: the captions' spelling joined two words into one after `takes` ran, so every word after them had
        another number: the critic looked at the words next to the stumble, and called a cut one "still in". Its time in
        the recording is what stays true."""
        x = self.words[34]                                       # the stumble of G3, cut out of the edit
        self.tl['tracks']['V1'] = [{**self.tl['tracks']['V1'][0], 'rec_range': [0.0, x['s'] - 0.02]},
                                   {**self.tl['tracks']['V1'][0], 'rec_range': [x['e'] + 0.02, self.words[-1]['e']],
                                    'rec_in': x['s'] - 0.02}]
        self.assertNotIn(['G3'], [f[5] for f in self.facts()])
        w = self.words
        joined = w[:2] + [{**w[2], 'e': w[3]['e'], 'w': w[2]['w'] + w[3]['w']}] + w[4:]
        (self.pdir / 'transcript' / 'words.json').write_text(json.dumps(joined))
        out = self.facts()
        self.assertEqual([f[5] for f in out], [['G1'], ['G2'], ['G4']])
        self.assertAlmostEqual(out[1][1], w[16]['s'], delta=0.05)               # and the others at their own times

    def test_the_switch(self):
        self.assertEqual(self.facts(critic_hears_cut=False), [])
        (self.pdir / 'project.json').write_text(json.dumps({'name': 'p', 'critic_hears_cut': False}))
        self.assertEqual(self.facts(critic_hears_cut=True), [])

    def test_a_flagged_join_counts_only_for_the_file_heard(self):
        f = self.pdir / 'clean.mp4'
        f.write_bytes(b'x')
        res = {'heard_file': 'clean.mp4', 'clean_mtime': f.stat().st_mtime,
               'flagged': [{'t': 19.8, 'missing': [], 'stray': ['kyonki']}]}
        (self.pdir / 'qa-listen.json').write_text(json.dumps(res))
        out = self.facts()
        self.assertEqual(out[-1][0], 'join_heard')
        self.assertIn('kyonki', out[-1][3])
        res['clean_mtime'] -= 100
        (self.pdir / 'qa-listen.json').write_text(json.dumps(res))
        self.assertNotIn('join_heard', [x[0] for x in self.facts()])

    def test_a_confirmed_one_costs_the_cut_points(self):
        self.assertEqual(cr.AREA_OF['fumble_left'], 'cut')
        self.assertEqual(cr.KINDS['fumble_left'][0], 'should')


if __name__ == '__main__':
    unittest.main()
