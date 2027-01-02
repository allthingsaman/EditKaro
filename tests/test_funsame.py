"""EK-054, second part: the same line never comes twice into the gaming library, the same scene out of another upload is known by its pictures, and a shelf offers each
line once. Made-up Ramayan lines and drawn pictures; no internet, no model, never his own library.

    python run.py test
"""
import datetime
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import funfill, funfresh, funlib, funmusic, funsame as s, funshelves as sh  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_funshelves import Shelves  # noqa: E402


class TheWords(unittest.TestCase):
    SAME = [('setu ban gaya re', 'Setuu bann gayaa re!'),                                           # written another way
            ('apne bhai se pooch', 'haan maloom hai mujhe, chal, apne bhai se pooch'),                # a piece of the longer one
            ('dhanush tod, dhanush tod, dhanush tod', 'dhanush tod'),                                 # said again and again
            ('lanka jal rahi hai maharaj', 'maharaj lanka jal rahi hai maharaj')]
    OTHER = [('maza aaya', 'maza aayega'), ('nahi', 'nahi nahi woh mera bhai hai'), ('samudra paar chalo', 'samudra ka paani khaara hai'), ('ja re ja', 'aa re aa'), ('', 'kuch bhi'),
             ('ban gaya', 'setu ban gaya re bhaiya dekho')]

    def test_the_same_line_and_another_one(self):
        for a, b in self.SAME:
            self.assertTrue(s.alike(a, b) and s.alike(b, a), (a, b))
        for a, b in self.OTHER:
            self.assertFalse(s.alike(a, b) or s.alike(b, a), (a, b))

    def test_the_one_that_says_it(self):
        rows = [{'id': 'a', 'kind': 'full', 'words': 'apne bhai se pooch zara', 'name': 'x'}, {'id': 'b', 'kind': 'full', 'words': 'apne bhai se pooch', 'name': 'y'},
                {'id': 'c', 'kind': 'full', 'words': '', 'name': 'Lanka Jal Rahi Hai'}, {'id': 'd', 'kind': 'sound', 'words': 'samudra paar chalo bhai', 'name': 'z'}]
        self.assertEqual(s.of('apne bhai se pooch', rows)['id'], 'b')                                 # the one most like it
        self.assertEqual(s.of('apne bhai se pooch', rows, but=('b',))['id'], 'a')
        self.assertEqual(s.of('lanka jal rahi hai', rows)['id'], 'c')                                 # by its name alone
        self.assertIsNone(s.of('samudra paar chalo bhai', rows))                                      # a sound is no clip
        self.assertEqual([[r['id'] for r in g] for g in s.groups(rows)], [['a', 'b']])


class TheScene(unittest.TestCase):
    """Pictures that are drawn: a scene with many corners, the same one smaller with a sign over it, and another one."""

    def scene(self, seed, n=8):
        import cv2
        import numpy as np
        rng, out = np.random.default_rng(seed), []
        base = np.full((270, 480, 3), 90, np.uint8)
        for _ in range(140):
            x, y = int(rng.integers(0, 460)), int(rng.integers(0, 250))
            cv2.rectangle(base, (x, y), (x + int(rng.integers(6, 40)), y + int(rng.integers(6, 40))), tuple(int(v) for v in rng.integers(0, 255, 3)), -1)
        for k in range(n):
            out.append(np.roll(base, 3 * k, 1))
        return np.array(out)

    def same(self, a, b):
        got = {'a': a, 'b': b}
        with mock.patch.object(s, 'pictures', lambda r, fps: got[r['id']]):
            self.size = s.compare({'id': 'a'}, {'id': 'b'})[1]
            return s.same_scene({'id': 'a'}, {'id': 'b'})

    def test_another_upload_of_the_same_scene(self):
        import cv2
        import numpy as np
        a = self.scene(1)
        small = np.array([cv2.copyMakeBorder(cv2.resize(x, (384, 216)), 27, 27, 48, 48, cv2.BORDER_CONSTANT) for x in a])      # bars around it
        small[:, 30:60, 300:420] = 255                                                                # ... and a sign over it
        self.assertGreaterEqual(self.same(a, small), 0.8)
        self.assertAlmostEqual(self.size, 0.8, delta=0.05)                                            # (so large the scene stands in the other one)
        self.assertEqual(self.same(a, self.scene(2)), 0.0)
        self.assertEqual(self.same(a, a[:0]), 0.0)


class OnTheShelf(Shelves):
    def used(self, project, item):                                                                    # (the real one is switched off in these tests)
        with funlib._db(write=True) as con:
            funlib._uses(con, project, [{'id': 'U1', 'item': item}], f'{datetime.date.today().isoformat()}T10:00:{self.n:02d}')
        self.n += 1
    n = 0

    def test_a_line_that_is_there_is_not_fetched(self):
        sh.keep_lines([{'id': 'line-one', 'kind': 'meme', 'name': 'A', 'words': 'chaloo samudra paar', 'what': 'w', 'kinds': ['planstart'], 'about': 'us', 'says': 'off we go', 'search': ['q'], 'feeling': 'funny', 'moments': []},
                       {'id': 'line-two', 'kind': 'meme', 'name': 'B', 'words': 'dhanush kahan rakha hai', 'what': 'w', 'kinds': ['planstart'], 'about': 'us', 'says': 'where is the bow', 'search': ['q'], 'feeling': 'funny', 'moments': []},
                       {'id': 'line-three', 'kind': 'meme', 'name': 'C', 'words': 'dhanush kahaan rakkha hai', 'what': 'w', 'kinds': ['planstart'], 'about': 'us', 'says': 'where is the bow', 'search': ['q'], 'feeling': 'funny', 'moments': []}])
        with mock.patch.object(sh, 'LINES_FILE', self.dir / 'none.json'):
            save_json(self.dir / 'none.json', {'things': []})
            with mock.patch.object(funfill, '_some', lambda every, *a: self.asked_for.append([t['id'] for t in every]) or 'x'):
                self.asked_for = []
                sh.fill(say_=lambda x: None)
                self.assertEqual(self.asked_for, [['line-two']])
                book = funfill.state()['things']
                self.assertEqual((book['line-one']['is'], book['line-three']['is']), ('no', 'no'))
                self.assertIn('leap', book['line-one']['why'])
                self.assertEqual([t['id'] for t in sh.missing()], ['line-two'])                        # the others are asked for no more
                self.assertIn('(1 more are known', '\n'.join(sh.report()))
                self.cfg['shelf_care'] = False                                                        # as before
                sh.fill(say_=lambda x: None)
                self.assertEqual(len(self.asked_for[1]), 3)

    def test_one_he_never_wants_does_not_come_back_and_a_wrong_clip_does(self):
        line = [{'id': 'n', 'name': 'N', 'words': 'apna hi ghar jal gaya'}]
        funlib.mark(['fire'], state='gone')                                                            # the clip was something else
        self.assertEqual(sh.apart(line)[0], line)
        sh.say('fire', 'planfails', 'never')
        self.assertEqual(sh.apart(line), ([], {'n': 'fire'}))

    def test_two_copies_stand_there_once(self):
        self.line('fire-2', 'apna hi ghar jal gaya re', ['planfails', 'scared'], 'them', 'their own house is burning')
        rows = {k: sh.shelf(k) for k in ('planfails', 'scared')}
        got = sh.once_each(rows)
        self.assertEqual(([r['id'] for r in got['planfails']], sorted(r['id'] for r in got['scared'])), (['fire'], ['depth', 'fire']))
        self.assertEqual(len(sh.once_each(rows, most=1)['scared']), 1)
        _, said = self.asked()
        self.assertEqual(len(set(re.findall(r'(A\d\d)  "apna hi ghar', said['a']))), 1)

    def test_a_better_copy_takes_its_place_and_his_word_goes_with_it(self):
        self.line('fire-hd', 'apna hi ghar jal gaya', ['planfails'], 'them', 'their own house is burning')
        self.line('broken', 'setu toot gaya', ['planfails'], 'it', 'the bridge broke')
        sh.say('fire', 'planfails', 'first', 'old-video', 'S1', 'the city burns')
        funlib.put({**next(r for r in funlib.rows() if r['id'] == 'fire'), 'instead': 'fire-hd'})
        self.assertEqual([r['id'] for r in sh.shelf('planfails')], ['fire-hd', 'broken'])
        self.assertEqual(funlib.in_order(funlib.rows())[-1]['id'], 'fire')                            # still there, offered last
        self.scenes()
        self.command(self.p.name, '--shelves')
        self.assertIn('the creator took it where: the city burns', sh.path(self.p, 'choose-a.txt').read_text(encoding='utf-8'))
        self.cfg['shelf_care'] = False
        self.assertEqual({r['id'] for r in sh.shelf('planfails')}, {'fire', 'fire-hd', 'broken'})
        self.cfg['shelf_care'] = True
        Path(next(r for r in funlib.rows() if r['id'] == 'fire-hd')['path']).unlink()                  # the better one's file is lost: the old one is offered again
        self.assertIn('fire', {r['id'] for r in sh.shelf('planfails')})

    def test_a_line_of_many_videos_steps_back(self):
        for v in ('lanka-10min', 'lanka-10min-2', 'setu-10min'):                                      # (two versions of one video count once)
            self.used(v, 'leap')
        self.assertNotIn('leap', sh.often())
        self.used('vali-10min-video2', 'leap')
        self.assertIn('leap', sh.often())
        self.assertNotIn('leap', sh.often('vali-10min-video2-3'))                                     # its own video does not count
        sh.say('leap', 'planstart', 'first', 'lanka-10min', 'S1')
        with mock.patch.object(funlib, 'lately', lambda *a, **k: {}):
            self.assertEqual([r['id'] for r in sh.shelf('planstart')], ['depth', 'leap'])
            self.cfg['shelf_care'] = False
            self.assertEqual([r['id'] for r in sh.shelf('planstart')], ['leap', 'depth'])
        funlib.forget_version('setu-10min')                                                           # EK-055: a version that was thrown away is no video
        self.assertNotIn('leap', sh.often())

    def test_versions_of_one_video_are_one_of_the_last_three(self):
        for v in ('vali-10min', 'setu-10min', 'lanka-10min-video3', 'lanka-10min-video3-2', 'lanka-10min-video3-3'):
            self.used(v, {'vali-10min': 'leap', 'setu-10min': 'depth'}.get(v, 'fire'))
        self.assertEqual(funmusic.video_of('lanka-10min-video3-2'), 'lanka-10min-video3')
        self.assertEqual(funmusic.video_of('lanka-10min-video3'), 'lanka-10min-video3')
        self.assertEqual(set(funlib.lately()), {'fire'})
        self.assertEqual(set(funlib.lately(versions=False)), {'fire', 'depth', 'leap'})
        self.assertEqual(set(funlib.lately('lanka-10min-video3-4', versions=False)), {'depth', 'leap'})

    def test_a_line_he_names_that_is_there_already(self):
        out = []
        with mock.patch.object(funfill, '_some', side_effect=AssertionError('nothing is searched')):
            self.assertEqual(sh.pick(self.p, 'scared', 'Lanka Kaand, chalo samudra paaar', out.append), 'leap')
        r = next(r for r in funlib.rows() if r['id'] == 'leap')
        self.assertEqual((r['kinds'], r['his']), (['planstart', 'scared'], True))
        self.assertIn('Nothing says that it is from "Lanka Kaand"', out[0])
        self.assertEqual(sh.shelf('scared')[0]['id'], 'leap')
        with mock.patch.object(funfill, '_some', lambda *a: 'searched'):
            self.assertTrue(sh.pick(self.p, 'scared', 'chalo samudra paar', out.append, again=True).startswith('his-'))

    def test_what_a_sorter_found_and_is_there_is_not_added(self):
        asked = {'01': {'N1': {'id': 'u1', 'hit': {'url': 'u1', 'title': 'Chalo Samudra Paar', 'page': 'p', 's': 3, 'views': 5}}, 'N2': {'id': 'u2', 'hit': {'url': 'u2', 'title': 'Setu Kahan Hai', 'page': 'p', 's': 3, 'views': 5}}}}
        sh.folder().mkdir(parents=True, exist_ok=True)
        save_json(sh.folder() / 'asked.json', asked)
        save_json(sh.folder() / 'packet-01.json', {'clips': {'N1': {'kinds': ['planstart'], 'about': 'us', 'says': 'off we go', 'words': 'chalo samudra paar'}, 'N2': {'kinds': ['confused'], 'about': 'us', 'says': 'where is it', 'words': 'setu kahan hai'}}})
        out = []
        sh.take_sorted(asked, out.append)
        self.assertEqual([t['words'] for t in load_json(sh._home() / 'lines.json')['things']], ['setu kahan hai'])
        self.assertIn('1 are in the library already', out[0])

    def test_the_weekly_look_leaves_out_a_clip_that_is_there(self):
        page = [{'url': f'u{k}', 'title': t, 'page': 'p', 's': 4.0, 'views': 1, 'day': '2999-01-01'} for k, t in enumerate(['Chalo Samudra Paar', 'Angad Ka Pair Hila Ke Dikha'])]
        got = []
        with mock.patch('editkaro.funfetch.sources', lambda: {'catalogues': [{'url': 'x'}]}), mock.patch.object(funfresh, 'catalogue', lambda *a: page), mock.patch('editkaro.funfetch.waiting', lambda: []), \
                mock.patch('editkaro.funfetch.get', lambda items, say=None: got.extend(x['url'] for x in items)), mock.patch('editkaro.funfetch.look', lambda **k: 0), mock.patch('editkaro.funfetch.take', lambda **k: 0):
            funfresh.fresh(say=lambda x: None)
        self.assertEqual(got, ['u1'])


if __name__ == '__main__':
    unittest.main()
