"""Vision 010 phase 5: the B-roll library's search by meaning (editkaro/meaning.py, libraryfirst.Snapshot). The unit tests
use a stand-in for the model (a few made-up meanings), so they never load it. The evaluation (tests/data/meaning_eval.json:
30 made-up requests and 6 the library can't answer) runs only with the model already on this computer and
EDITKARO_FULL (it never downloads): words alone against words and meaning, through the library's real ranking.
Report:  python -m tests.test_meaning"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, library, libraryfirst as lfirst, meaning, research, vision  # noqa: E402

DATA = Path(__file__).resolve().parent / 'data'
EVAL = DATA / 'meaning_eval.json'          # the first set (its result changed how meaning is joined: shown, not decisive)
EVAL2 = DATA / 'meaning_eval_2.json'       # the second set, written before the change was run: it decides


def _item(iid, at, kind, who, what, film):
    subj = {'type': 'referenced_film', 'title': film, 'year': 1987, 'who': who}
    return {'id': iid, 'type': 'broll', 'kind': 'movie_clip', 'at': at, 'dur': 3.0, 'clip_kind': kind, 'subject': subj,
            'what': what, 'anchor': {'line': 'L1', 'say': who}}


class MadeUpLibrary(unittest.TestCase):
    """A library in a temporary folder (never his), the meaning on unless a test turns it off."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib'
        self.lib.mkdir()
        self.cfg = {}
        self.patches = [mock.patch.object(assets, 'library', lambda: self.lib), mock.patch.object(assets, 'CACHE', self.root),
                        mock.patch.object(assets, 'keys', lambda: {}), mock.patch.object(library, 'settings', lambda: {}),
                        mock.patch.object(lfirst, 'settings', lambda: self.cfg),
                        mock.patch.object(research, 'settings', lambda: self.cfg),
                        mock.patch.object(meaning, 'settings', lambda: self.cfg),
                        mock.patch.dict(os.environ, {'EDITKARO_MEANING': ''})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def source(self, aid, title, stretches):
        folder = aid.replace(':', '/')
        (self.lib / folder).mkdir(parents=True, exist_ok=True)
        (self.lib / folder / 'search.mp4').write_bytes(b'v' * 50)
        library.remember(aid, {'source': 'youtube', 'title': title, 'folder': folder, 'official': False, 'used': []})
        library.save_map(aid, [dict(zip(('a', 'b', 'who', 'what', 'mood', 'shot'), s), bad='') for s in stretches], 'claude')


# ---------------------------------------------------------------- a stand-in for the model: a few made-up meanings

MEANINGS = {'love': ('romantic', 'pyaar', 'sweet', 'smile', 'flower', 'love'),
            'anger': ('anger', 'gussa', 'shouts', 'rage', 'angry'),
            'sea': ('sea', 'ocean', 'samundar', 'flies', 'jump', 'leap'),
            'food': ('food', 'eats', 'khana', 'fruit', 'hungry')}


def fake_embed(texts, kind='passage', quiet=True):
    fake_embed.calls.append((kind, len(texts)))
    out = []
    for t in texts:
        low = t.lower()
        v = np.array([sum(w in low for w in ws) for ws in MEANINGS.values()] + [0.2], dtype=np.float32)
        out.append(v / np.linalg.norm(v))
    return np.vstack(out)


fake_embed.calls = []


class StandIn(MadeUpLibrary):
    def setUp(self):
        super().setUp()
        fake_embed.calls = []
        p = mock.patch.object(meaning, 'embed', side_effect=fake_embed)
        p.start()
        self.patches.append(p)
        self.source('yt:forest', 'Ramayan 1987: the forest', [
            (0.0, 5.0, 'Ram, Sita', 'Ram puts a flower in her hair', 'romantic', 'close'),
            (5.0, 10.0, 'Ram, Sita', 'Ram and Sita walk to the river', 'calm', 'wide'),
            (10.0, 15.0, 'Ram', 'Ram shouts in rage at the sea', 'dark', 'medium')])
        self.source('yt:leap', 'Ramayan 1987: Hanuman', [
            (0.0, 5.0, 'Hanuman', 'Hanuman flies across to Lanka', 'action', 'wide'),
            (5.0, 10.0, 'Hanuman', 'Hanuman eats fruit in the garden', 'funny', 'medium')])

    def rank(self, what, kind='vibe', who='Ram', playful=True, snap=None):
        snap = snap or lfirst.Snapshot('new-video')
        item = _item('P1', 10.0, kind, who, what, 'Ramayan')
        return snap.rank(item, [who], ['Ramayan'], playful)[0], snap


class TheVectors(StandIn):
    def test_each_moment_gets_a_vector_kept_and_made_again_only_when_its_words_change(self):
        snap = lfirst.Snapshot('new-video')
        self.assertEqual(len(snap._mvec), 5)
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM meanings').fetchone()[0], 5)
        made = sum(n for k, n in fake_embed.calls if k == 'passage')
        lfirst.Snapshot('new-video')                                         # again: nothing made
        self.assertEqual(sum(n for k, n in fake_embed.calls if k == 'passage'), made)
        self.source('yt:leap', 'Ramayan 1987: Hanuman', [
            (0.0, 5.0, 'Hanuman', 'Hanuman flies across the ocean to Lanka', 'action', 'wide'),
            (5.0, 10.0, 'Hanuman', 'Hanuman eats fruit in the garden', 'funny', 'medium')])
        lfirst.Snapshot('new-video')                                         # a map saved again: its moments only
        self.assertEqual(sum(n for k, n in fake_embed.calls if k == 'passage'), made + 2)

    def test_the_words_of_a_moment_and_its_signature(self):
        text = meaning.moment_text({'who': 'Sita', 'what': 'Sita picks flowers', 'mood': 'cute', 'shot': 'close'},
                                   'Ramayan 1987: the forest')
        self.assertEqual(text, 'Sita: Sita picks flowers (cute, close) - Ramayan 1987: the forest')
        self.assertNotEqual(meaning.sig(text), meaning.sig(text + '!'))
        self.assertIn(meaning.MODEL_ID, 'indic-e5-small-v2-int8')

    def test_the_database_is_version_10_with_the_meanings(self):
        with library.connect() as con:
            self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0], 10)
            self.assertEqual({r[1] for r in con.execute('PRAGMA table_info(meanings)')}, {'moment', 'sig', 'vec'})


class TheRanking(StandIn):
    def setUp(self):
        super().setUp()
        self.source('yt:garden', 'Ramayan 1987: Sita', [                        # two moments with the same points
            (0.0, 5.0, 'Sita', 'Sita sits in the garden', 'calm', 'close'),
            (5.0, 10.0, 'Sita', 'Sita laughs holding a flower', 'cute', 'close')])

    def test_the_closer_meaning_comes_first_when_the_words_cant_tell(self):
        order = lambda top: [c['a'] for c in top if c['asset'] == 'yt:garden']
        top, _ = self.rank('Sita ka pyaar', who='Sita')                    # no word in common with either
        self.assertEqual(order(top), [5.0, 0.0])                           # the flower: closer to "pyaar"
        self.assertRegex(top[0]['note'], r'meaning \d\.\d\d')
        self.cfg['library_meaning'] = False
        top, _ = self.rank('Sita ka pyaar', who='Sita')
        self.assertEqual(order(top), [0.0, 5.0])                           # words alone: a tie, as they came
        self.assertNotIn('meaning', ' '.join(c['note'] for c in top))

    def test_the_points_and_what_counts_as_covered_stay_as_with_words_alone(self):
        item = _item('P1', 10.0, 'vibe', 'Sita', 'Sita ka pyaar', 'Ramayan')
        on = {(c['asset'], c['a']): (c['total'], lfirst.good(item, c)) for c in self.rank('Sita ka pyaar', who='Sita')[0]}
        self.cfg['library_meaning'] = False
        off = {(c['asset'], c['a']): (c['total'], lfirst.good(item, c)) for c in self.rank('Sita ka pyaar', who='Sita')[0]}
        self.assertEqual(on, off)                                          # only the order changed

    def test_words_alone_when_the_meaning_is_off_exactly_as_before(self):
        self.cfg['library_meaning'] = False
        top_off, snap = self.rank('Ram and Sita walk to the river')
        self.assertEqual(snap._mvec, {})
        self.assertEqual(fake_embed.calls, [])                              # the model never asked
        with mock.patch.dict(os.environ, {'EDITKARO_MEANING': 'off'}):
            self.cfg['library_meaning'] = True
            top_env, _ = self.rank('Ram and Sita walk to the river')
        self.assertEqual([(c['asset'], c['a'], c['total']) for c in top_off],
                         [(c['asset'], c['a'], c['total']) for c in top_env])
        self.assertEqual(fake_embed.calls, [])

    def test_a_scene_in_other_words_reaches_the_judge_but_never_covers_the_place(self):
        item = _item('P1', 10.0, 'scene', 'Hanuman', 'Hanuman samundar ke upar', 'Ramayan')
        top, _ = self.rank('Hanuman samundar ke upar', kind='scene', who='Hanuman')    # no word in common
        self.assertEqual([(c['asset'], c['a']) for c in top], [('yt:leap', 0.0)])     # the closest one only
        self.assertTrue(top[0]['meaning_only'])
        self.assertIn('(by meaning alone)', top[0]['note'])
        self.assertFalse(lfirst.good(item, {**top[0], 'total': 9.0}))      # the internet search still runs
        with mock.patch.object(lfirst, 'MEANING_RESCUE', 1.01):
            self.assertEqual(self.rank('Hanuman samundar ke upar', kind='scene', who='Hanuman')[0], [])
        self.cfg['library_meaning'] = False
        self.assertEqual(self.rank('Hanuman samundar ke upar', kind='scene', who='Hanuman')[0], [])

    def test_a_grim_moment_stays_out_of_a_playful_video_whatever_its_meaning(self):
        top, _ = self.rank('Ram gussa', who='Ram')
        self.assertNotIn(10.0, [c['a'] for c in top])
        top, _ = self.rank('Ram gussa', who='Ram', playful=False)
        self.assertEqual(top[0]['a'], 10.0)

    def test_the_judges_candidates_get_the_same_order(self):
        snap = lfirst.Snapshot('new-video')
        item = _item('P1', 10.0, 'vibe', 'Sita', 'Sita ka pyaar', 'Ramayan')
        pool = [{'asset': 'yt:garden', 'title': 'Ramayan 1987: Sita', 'video': 'x.mp4', 'library': True}]
        got = research.map_candidates(item, pool, ['Sita'], True, set(), n=3, adjust=lfirst.adjuster(snap, ['Sita'], ['Ramayan']))
        self.assertEqual([c['in'] for c in got], [5.0, 0.0])
        self.assertRegex(got[0]['mapped'], r'from your library: .*meaning \d\.\d\d')
        plain = research.map_candidates(item, pool, ['Sita'], True, set(), n=3, adjust=lambda a, s_, i: (0.0, ''))
        self.assertEqual([c['in'] for c in plain], [0.0, 5.0])                  # (no meaning: as before)

    def test_a_scene_found_by_meaning_alone_reaches_the_judges_list(self):
        snap = lfirst.Snapshot('new-video')
        item = _item('P1', 10.0, 'scene', 'Hanuman', 'Hanuman samundar ke upar', 'Ramayan')
        pool = [{'asset': 'yt:leap', 'title': 'Ramayan 1987: Hanuman', 'video': 'x.mp4', 'library': True}]
        got = research.map_candidates(item, pool, ['Hanuman'], True, set(), n=3,
                                      adjust=lfirst.adjuster(snap, ['Hanuman'], ['Ramayan']))
        self.assertEqual([c['in'] for c in got], [0.0])
        self.assertIn('(by meaning alone)', got[0]['mapped'])

    def test_an_entry_with_no_meaning_keeps_its_place(self):
        entries = [('a', 0.1, 3), ('new', None, 3), ('b', 0.9, 2), ('c', 0.5, 1)]     # in their points order
        got = lfirst.join_meaning(entries, lambda e: e[1], lambda e: e[2])
        self.assertEqual([e[0] for e in got], ['b', 'new', 'a', 'c'])                 # your link stays second
        one = [('a', 0.1, 3), ('new', None, 3)]
        self.assertEqual(lfirst.join_meaning(one, lambda e: e[1], lambda e: e[2]), one)

    def test_a_tie_goes_to_more_points_then_to_the_closer_meaning(self):
        two = [('a', 0.1, 3), ('b', 0.9, 2)]
        self.assertEqual([e[0] for e in lfirst.join_meaning(two, lambda e: e[1], lambda e: e[2])], ['a', 'b'])
        two = [('a', 0.1, 2), ('b', 0.9, 2)]                                   # the words can't tell
        self.assertEqual([e[0] for e in lfirst.join_meaning(two, lambda e: e[1], lambda e: e[2])], ['b', 'a'])

    def test_no_model_means_words_alone(self):
        with mock.patch.object(meaning, 'embed', return_value=None):
            snap = lfirst.Snapshot('new-video')
            self.assertEqual(snap._mvec, {})
            top, _ = self.rank('Sita ka pyaar', who='Sita', snap=snap)
        self.assertEqual([c['a'] for c in top if c['asset'] == 'yt:garden'], [0.0, 5.0])
        self.assertNotIn('meaning', ' '.join(c['note'] for c in top))


class TheSetting(unittest.TestCase):
    def test_on_by_default_off_by_setting_or_in_the_tests(self):
        with mock.patch.dict(os.environ, {'EDITKARO_MEANING': ''}):
            self.assertTrue(meaning.on({}))
            self.assertFalse(meaning.on({'library_meaning': False}))
        with mock.patch.dict(os.environ, {'EDITKARO_MEANING': 'off'}):
            self.assertFalse(meaning.on({}))
        from editkaro.common import DEFAULT_SETTINGS
        self.assertIs(DEFAULT_SETTINGS['library_meaning'], True)
        self.assertIn('meaning', vision.MODELS)
        self.assertIn('ffd733c5a6bf7176ac423d683da51a1fae3462a8', vision.MODELS['meaning'][0])   # a fixed version


# ---------------------------------------------------------------- the evaluation (the real model, never downloaded)

def model_on_disk():
    return all((vision.MODELS_DIR / vision.MODELS[n][1]).is_file() for n in ('meaning', 'meaning-tokenizer'))


class Evaluation(MadeUpLibrary):
    FILE = EVAL2

    def setUp(self):
        super().setUp()
        self.data = json.loads(self.FILE.read_text(encoding='utf-8'))
        for src in self.data['sources']:
            self.source(src['id'], src['title'], [tuple([float(m[0]), float(m[1])] + m[2:]) for m in src['moments']])

    def evaluate(self, with_meaning):
        self.cfg['library_meaning'] = with_meaning
        snap = lfirst.Snapshot('eval-video')
        rows = []
        for r in self.data['requests']:
            item = _item(f"P{r['n']}", 10.0 * r['n'], r['kind'], r['who'], r['what'], r['film'])
            top, _ = snap.rank(item, [r['who']], [r['film']], r.get('playful', True), set(), n=lfirst.SHOWN * 2)
            right = {(a, float(b)) for a, b in r['right']}
            got = [(c['asset'], float(c['a'])) for c in top]
            best = next((c for c in top if lfirst.good(item, c)), None)
            best_key = (best['asset'], float(best['a'])) if best else None
            rows.append({'n': r['n'], 'group': r['group'], 'what': r['what'], 'right': bool(right),
                         'first': bool(got) and got[0] in right, 'shown': any(g in right for g in got[:lfirst.SHOWN]),
                         'covered_right': bool(right) and best_key in right,
                         'covered_wrong': best is not None and best_key not in right,
                         'top': got[:lfirst.SHOWN]})
        return rows

    @staticmethod
    def totals(rows):
        pos = [r for r in rows if r['right']]
        return {'first': sum(r['first'] for r in pos), 'shown': sum(r['shown'] for r in pos),
                'covered_right': sum(r['covered_right'] for r in pos),
                'covered_wrong': sum(r['covered_wrong'] for r in rows), 'of': len(pos),
                'not_in_library_covered': sum(r['covered_wrong'] for r in rows if not r['right'])}

    @unittest.skipUnless(os.environ.get('EDITKARO_FULL') and model_on_disk(), 'the meaning model is not on this computer')
    def test_words_and_meaning_find_more_right_moments_than_words_alone(self):
        words, both = self.totals(self.evaluate(False)), self.totals(self.evaluate(True))
        self.assertGreater(both['shown'], words['shown'])
        self.assertGreaterEqual(both['first'], words['first'])
        self.assertLessEqual(both['not_in_library_covered'], words['not_in_library_covered'])


def report(path=EVAL2):
    """python -m tests.test_meaning [1|2]: the evaluation's table, words alone against words and meaning."""
    if not model_on_disk():
        print('the meaning model is not on this computer: it is downloaded the first time the library is searched')
        return
    t = Evaluation('test_words_and_meaning_find_more_right_moments_than_words_alone')
    t.FILE = path
    t.setUp()
    try:
        words, both = t.evaluate(False), t.evaluate(True)
    finally:
        t.tearDown()
    print(f"{'#':>3} {'group':18} {'request':46} words  meaning")
    mark = lambda r: ('1st' if r['first'] else 'top3' if r['shown'] else '-') + (' +cov' if r['covered_right'] else '') + \
        (' WRONG-cov' if r['covered_wrong'] else '')
    for a, b in zip(words, both):
        print(f"{a['n']:>3} {a['group']:18} {a['what'][:46]:46} {mark(a):11} {mark(b)}")
    for name, rows in (('words alone', words), ('words and meaning', both)):
        tt = Evaluation.totals(rows)
        print(f"{name}: right moment first {tt['first']}/{tt['of']}, among the 3 shown {tt['shown']}/{tt['of']}, "
              f"covered with the right one {tt['covered_right']}/{tt['of']}, covered with a wrong one "
              f"{tt['covered_wrong']} (of them, requests the library can't answer: {tt['not_in_library_covered']}/6)")


if __name__ == '__main__':
    report(EVAL if sys.argv[1:] == ['1'] else EVAL2)
