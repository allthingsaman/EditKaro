"""EK-052: the fun that is in the picture. A helper who gets no word that was said, its answer checked, its finds beside the editor's in one entry without a mark, the
quiet stretches measured against the earlier videos, the count, and everything as before with "fun_from_picture": false. Made-up Ramayan scenes; no internet, no model.

    python run.py test
"""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funjokes as fj, funseen as fs, modes  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_funjokes import IDEAS, SAID, Jokes, entry  # noqa: E402

SEEN = [{'picture': 'P3', 'kind': 'bystander', 'who': 'the fisherman in the small boat', 'what': 'the wave of the leap turns his boat over', 'thought': 'he only wanted two fish'},
        {'picture': 'P6', 'kind': 'message', 'who': 'the board on the palace gate', 'what': 'it says that fire is forbidden, the roof burns'}]


class Seen(Jokes):
    def setUp(self):
        super().setUp()
        self.signs = {}                                      # clean second -> what is written in the picture
        for q in (mock.patch.object(fs, 'settings', lambda: self.cfg), mock.patch.object(fs, 'project_dir', lambda n: self.dir / 'output' / n),
                  mock.patch.object(fj, 'still', lambda p, t, at: np.full((180, 320, 3), int(at) % 250, np.uint8)), mock.patch('editkaro.vision.read_lines', self.read)):
            q.start()
            self.addCleanup(q.stop)

    def read(self, img, min_score=0.6):
        return [(x, (0.4, 0.4, 0.6, 0.5)) for x in ['Lanka 2 km', *self.signs.get(int(img[0, 0, 0]), [])]]

    def look(self, *more):
        return self.command(self.p.name, '--look', *more)

    def input(self):
        return (fj.folder(self.p) / 'look-input.txt').read_text(encoding='utf-8')

    def seen(self, rows=SEEN, **more):
        """The whole way: the input, the helper's answer, taken. -> what the editor reads"""
        self.look()
        save_json(fs._file(self.p), {'seen': rows, **more})
        return self.look()

    def story(self, *lines):
        return mock.patch.object(fs.gaming, 'happened', lambda p, t: {'fails': [], 'story': list(lines), 'tasks': [], 'sounds': [], 'reactions': []})


class TheLook(Seen):
    def test_the_input_holds_pictures_and_the_games_own_words_and_not_one_he_said(self):
        self.signs = {27: ['No fire in the palace'], 33: ['No fire in the palace']}
        with self.story((30.0, 'Catch that monkey')):
            said = self.look()
        self.assertIn('Start ONE fresh editkaro-fun-finder helper: "Input: ', said)
        text = self.input()
        for x in ('look-01.jpg', 'P1 to P10', '"No fire in the palace"', 'nearly always there: "Lanka 2 km"', '0:30  "Catch that monkey"', 'WRITE: ', 'seen.json'):
            self.assertIn(x, text)
        self.assertEqual(text.count('No fire in the palace'), 1)                              # (it stands there for a while: told once)
        mine = {w.lower() for w in re.findall(r'[A-Za-z]{4,}', SAID)}
        there = {w.lower() for w in re.findall(r'[A-Za-z]{4,}', re.sub(r'\S*(polish|jokes)/\S*', '', text))} - {'lanka', 'over'}      # (the sign in the picture, and a word of code's own)
        self.assertEqual(mine & there, set(), 'a word he said')
        for x in ('The leap', 'The fire', 'One monkey against', 'Setu', 'stream'):
            self.assertNotIn(x, re.sub(r'\S*(polish|jokes)/\S*', '', text))                   # (nor what the reader wrote about it)
        self.assertEqual(len(list(fj.folder(self.p).glob('look-*.jpg'))), 1)

    def test_closer_where_something_happens(self):
        even = fs.times(self.tl, [])
        self.assertEqual((len(even), even[0]), (10, 3.0))
        got = fs.times(self.tl, [30.0])
        for t in (29.6, 30.8, 32.0):
            self.assertIn(t, got)
        self.assertEqual(got, sorted(got))
        self.assertTrue(all(b - a >= 0.5 for a, b in zip(got, got[1:])))
        long = {**self.tl, 'duration': 7200.0}
        self.assertLessEqual(len(fs.times(long, [30.0 * k for k in range(1, 40)])), fs.MOST + 1)

    def test_what_is_wrong_goes_back_to_the_same_helper(self):
        self.look()
        for doc, say in (({}, 'the file needs'), ({'seen': []}, 'nothing seen at all'), ({'seen': [{**SEEN[0], 'picture': 'P99'}]}, 'one of P1 to P10'), ({'seen': [{**SEEN[0], 'kind': 'nice'}]}, '"kind" is one of'),
                         ({'seen': [{**SEEN[0], 'what': ''}]}, '"what" is missing'), ({'seen': [{**SEEN[0], 'who': ''}]}, '"who" is missing'), ({'seen': ['P3']}, 'no. 1 is no')):
            save_json(fs._file(self.p), doc)
            said = self.look()
            self.assertIn(say, said)
            self.assertIn('SAME helper', said)
            self.assertIsNone(fs.finds(self.p, self.tl))
        fs._file(self.p).write_text('{"seen": [', encoding='utf-8')
        self.assertIn('no good JSON', self.look())
        save_json(fs._file(self.p), {'seen': [], 'why': 'ten pictures of an empty beach'})
        self.assertIn('found nothing: ten pictures of an empty beach', self.look())

    def test_what_was_seen_with_a_ready_place(self):
        said = self.seen()
        self.assertIn('P3 0:15  [bystander] the fisherman in the small boat: the wave of the leap turns his boat over -> "he only wanted two fish"', said)
        self.assertIn('"anchor": {"line": "L1", "say": "today"}, "after": ', said)
        an, after = re.search(r'"anchor": (\{.*?\}), "after": ([\d.]+)', said).groups()
        got = fj.anchors(self.p, self.tl, self.words)(__import__('json').loads(an))
        self.assertAlmostEqual(got['t_word_end'] + float(after), 15.0, delta=0.06)
        self.assertIn('the fisherman', self.look())                                           # (again: the same list, nobody is asked twice)
        self.assertIn('a new', fs.__doc__)
        self.assertIn('Start ONE fresh', self.look('--again'))
        self.assertTrue((fj.folder(self.p) / 'seen-before-1.json').exists())

    def test_a_running_joke_needs_three_places(self):
        rows = [{**SEEN[0], 'picture': p, 'back': 'R1'} for p in ('P1', 'P4')]
        self.assertNotIn('COMES BACK', self.seen(rows))
        fs._file(self.p).unlink()
        said = self.seen([*rows, {**SEEN[0], 'picture': 'P8', 'back': 'R1'}])
        self.assertIn('COMES BACK R1: P1 0:03, P4 0:21, P8 0:45: the fisherman', said)

    def test_a_find_moves_with_the_cut_and_goes_with_its_moment(self):
        self.seen()
        it = self.tl['tracks']['V1'][0]
        self.tl['tracks']['V1'] = [{**it, 'rec_range': [10.0, 20.0], 'len_f': 250}]            # (only ten seconds of the recording stay)
        got = fs.finds(self.p, self.tl)
        self.assertEqual([(x['picture'], x['t']) for x in got], [('P3', 5.0)])


class BothLists(Seen):
    def test_two_candidates_of_one_place_reach_the_judge_unmarked(self):
        mixed = [{**IDEAS[0], 'from': 'words'}, {**IDEAS[1], 'from': 'picture', 'seen': 'P3'}, {**IDEAS[2], 'from': 'picture'}]
        plain = self.ask(entry())[1]
        self.assertEqual(self.ask(entry(ideas=mixed))[1], plain)
        self.answer(U1='Magarmachh: ye kya tha?')
        job = self.jobs(entry(ideas=mixed))[0][0]
        self.assertEqual((job['text'], job['from'], job['seen']), ('Magarmachh: ye kya tha?', 'picture', 'P3'))
        self.assertEqual(fj.open_ones(self.p, [entry(ideas=mixed)]), [])

    def test_the_count_tells_which_won(self):
        mixed = [{**IDEAS[0], 'from': 'words'}, {**IDEAS[1], 'from': 'picture'}, IDEAS[2]]
        self.seen()
        self.ask(entry(ideas=mixed), {'id': 'U2', 'kind': 'flash', 'anchor': {'line': 'L2'}, 'from': 'words'})
        self.answer(U1='Magarmachh: ye kya tha?')
        said = self.command(self.p.name, '--count')
        self.assertIn('from the picture: 1, from his words: 1 (the look at the pictures found 2); both had an idea for 1 places, the picture\'s won 1', said)

    def test_what_he_says_about_a_joke_is_kept_with_where_it_came_from(self):
        self.plan({'id': 'U1', 'kind': 'joke', 'text': 'Do machhli ka sawaal', 'from': 'picture', 'anchor': {'line': 'L1', 'say': 'sea'}}, {'id': 'U2', 'kind': 'joke', 'text': 'Setu ka toll', 'anchor': {'line': 'L2'}})
        self.tl['tracks']['V6'] = [{'graphic': 'fun', 'id': i, 'rec_f': f, 'len_f': 50} for i, f in (('U1', 350), ('U2', 625))]
        save_json(self.p / 'timeline.json', self.tl)
        row = {'text': 'The joke "Do machhli ka sawaal" is brilliant. The joke "Setu ka toll" is brilliant'}
        fj.from_page(self.p, row)
        self.assertEqual({r['text']: r.get('from') for r in fj.loved()}.get('Do machhli ka sawaal'), 'picture')

    def test_the_editors_input_and_the_check(self):
        line = lambda: [x for x in fun.lines(self.p, self.tl) if 'JOKES FROM THE PICTURE' in x]
        self.assertIn('nobody looked at the pictures yet', line()[0])
        self.assertIn('nobody looked for the fun in the picture yet', ' '.join(self.check(entry())[1]))
        self.assertEqual(len(self.check(entry())[0]), 1)                                      # (a line, never a stop: only the judge is missing)
        self.seen()
        self.assertIn('found 2 moments', line()[0])
        self.assertNotIn('nobody looked for the fun', ' '.join(self.check(entry())[1]))
        self.assertIn('no entry says "from"', ' '.join(self.check(entry())[1]))
        self.assertNotIn('"from"', ' '.join(self.check(entry(**{'from': 'words'}))[1]))

    def test_switched_off_it_is_all_as_before(self):
        def text():
            return '\n'.join(fun.lines(self.p, self.tl)) + '\n'.join(self.check(entry())[1])
        with mock.patch.object(fs, 'lines', lambda *a: []), mock.patch.object(fs, 'check', lambda *a: []):
            before = text()
        self.assertNotEqual(text(), before)
        self.cfg['fun_from_picture'] = False
        self.assertEqual(text(), before)
        with self.assertRaises(SystemExit):
            self.look()
        self.cfg.clear()
        p = load_json(self.p / 'project.json')
        save_json(self.p / 'project.json', {**p, 'mode': 'basic'})
        self.assertFalse(fs.on(self.p))
        self.assertIn('jokes in the picture', modes._without('fun_from_picture', False))
        save_json(self.p / 'project.json', {**p, 'mode': 'standard'})
        self.assertTrue(fs.on(self.p))
        save_json(self.p / 'project.json', {**p, 'gaming_kind': 'walkthrough'})
        self.assertFalse(fs.on(self.p))


class TheQuiet(Seen):
    def video(self, name, *at):
        """An earlier video of 60 seconds with something at these seconds."""
        d = self.dir / 'output' / name
        save_json(d / 'project.json', {'stream': {'from': 'lanka'}})
        save_json(d / 'polish.json', {'fun': [{'id': f'U{n}', 'kind': 'meme', 'item': 'dhol', 'anchor': {'line': 'L1'}} for n, _ in enumerate(at)]})
        save_json(d / 'timeline.json', {**self.tl, 'polish': {'built': 'x'}, 'stops': [{'id': f'U{n}', 'f': int(t * 25), 'len_f': 50} for n, t in enumerate(at)]})

    def test_longer_than_usual_in_the_earlier_videos(self):
        self.assertEqual(fs.quiet(self.p, {'fun': []}, self.tl)['limit'], fs.QUIET_S)          # (nothing to measure yet)
        self.video('a', 12, 24, 36, 48)                                                       # 12 s at most
        self.video('b', 14, 28, 42, 50)                                                       # 14 s
        self.video('c', 10, 50)                                                               # 40 s: one odd video changes nothing
        got = fs.quiet(self.p, {'fun': [entry()]}, self.tl)
        self.assertEqual((got['limit'], got['videos']), (14.0, 3))
        self.assertEqual([(round(r['a']), round(r['b'])) for r in got['rows']], [(17, 60)])   # (0:00 to 0:13 is usual)
        self.assertIn('1 long stretch(es) without anything', ' '.join(self.check(entry())[1]))

    def test_what_is_told_and_how_it_is_answered(self):
        self.seen()
        plan = self.plan(entry())
        said = self.command(self.p.name, '--quiet')
        self.assertIn('1. 0:17 to 1:00', said)
        self.assertIn('seen: P6 0:33 the board on the palace gate', said)
        self.assertIn('L2 "He burns the whole', said)
        self.assertIn('Never something weak only to fill it', said)
        for one in ({'line': 'L3', 'why': 'the bridge: honest work'}, {'at': '0:40', 'why': 'the bridge: honest work'}):
            save_json(self.p / 'polish.json', {**plan, 'quiet': [one]})
            said = self.command(self.p.name, '--quiet')
            self.assertIn('answered: the bridge: honest work', said)
            self.assertNotIn('Go through each once more', said)
            self.assertNotIn('long stretch', ' '.join(fun.check(self.p, load_json(self.p / 'polish.json'), self.tl, fj.anchors(self.p, self.tl, self.words), self.words)[1]))
        for one in ({'at': 'soon', 'why': 'the bridge: honest work'}, {'at': '0:40', 'why': ''}, 'x', {'at': '0:05', 'why': 'another place'}):
            save_json(self.p / 'polish.json', {**plan, 'quiet': [one]})
            self.assertIn('Go through each once more', self.command(self.p.name, '--quiet'))

    def test_the_count_beside_the_earlier_ones(self):
        for name in 'abc':
            self.video(name, 12, 24, 36)
        (self.dir / 'output' / 'broken').mkdir()
        (self.dir / 'output' / 'broken' / 'polish.json').write_text('{', encoding='utf-8')
        (self.dir / 'output' / 'broken' / 'timeline.json').write_text('{', encoding='utf-8')
        self.plan(entry())
        said = self.command(self.p.name, '--count')
        self.assertIn('never a number to reach', said)
        self.assertRegex(said, r'stream-lanka6-10min +1\.0 +1 +1\.0 +1 ')
        self.assertRegex(said, r'\n  a +1\.0 +3 +3\.0 +0 +0 +0 +0 +3 ')
        self.assertRegex(said, r'the middle of the earlier ones +1\.0 +3 ')
        self.assertNotIn('broken', said)


class TheHelper(unittest.TestCase):
    def test_it_hears_nothing_and_is_told_nothing(self):
        text = (ROOT / '.claude' / 'agents' / 'editkaro-fun-finder.md').read_text(encoding='utf-8')
        self.assertIn('tools: Read, Write\n', text)
        for x in ('the owner', 'loved.json', 'polish.json', 'transcript', 'Aman'):
            self.assertNotIn(x, text)
        for k in fs.KINDS:
            self.assertIn(f'`{k}`', text.replace('"kind": "', '`').replace('", "who"', '`'))
        skill = (ROOT / '.claude' / 'skills' / 'polish' / 'SKILL.md').read_text(encoding='utf-8')
        for x in ('--look', '--quiet', '--count', 'editkaro-fun-finder', '"from": "picture"'):
            self.assertIn(x, skill)


if __name__ == '__main__':
    unittest.main()
