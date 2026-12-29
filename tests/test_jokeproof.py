"""EK-045, the proof: moments drawn by a seed, a writer who is never told the old joke, a judge's "none" that brings the next moment, and his picks in plain words.
Made-up Ramayan jokes; no internet, no browser, never his own videos.

    python run.py test
"""
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import funjokes as fj, jokeproof as jp  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_funjokes import IDEAS, Jokes  # noqa: E402


def old(i, line, say, text, why='the best second for it', **more):
    return {'id': i, 'kind': 'joke', 'anchor': {'line': line, 'say': say}, 'after': 0.2, 'item': 'dhol', 'text': text, 'why': why, **more}


OLD = [old('U1', 'L1', 'sea', 'Samudra: 1, Pul: 0'), old('U2', 'L2', 'Lanka', 'Bijli ka bill'), old('U3', 'L3', 'bridge', 'Engineer kaun hai?'), old('U4', 'L3', 'stones', 'Pathar bhi tairte hain')]


class Proof(Jokes):
    def setUp(self):
        super().setUp()
        self.folder, self.trial = self.dir / 'proof', self.dir / 'trial'
        q = mock.patch.object(jp, 'OUTPUT', self.trial)
        q.start()
        self.addCleanup(q.stop)
        jp.video_of.cache_clear()

    def draw(self, *items, many=2, praised=(), seed=45):
        self.plan(*items)
        return jp.draw(self.folder, [self.p], many, seed, praised)

    def judged(self, *picks):
        """What the judge said of P1, as funjokes keeps it."""
        return mock.patch.object(jp, 'judged_rows', lambda folder, m: [{'id': m['name'], 'pick': p} for p in picks] if m['name'] == 'P1' else [])


class TheDraw(Proof):
    def test_the_seed_picks_and_nobody_else(self):
        a, _ = self.draw(*OLD)
        self.assertEqual(a, self.draw(*OLD)[0])
        self.assertEqual(len(a), 2, 'U2 is 9 s after U1, U4 half a second after U3: 15 s apart at least')
        self.assertEqual([m['name'] for m in a], ['P1', 'P2'])
        self.assertGreater(len({tuple(m['old'] for m in self.draw(*OLD, seed=s)[0]) for s in range(12)}), 1)
        self.assertNotIn('Samudra', (self.folder / 'moments.json').read_text(encoding='utf-8'), 'the old words stay where they are')

    def test_who_is_left_out(self):
        got, said = self.draw(old('U1', 'L1', 'sea', 'Visa nahi laga'), old('U2', 'L3', 'bridge', 'Tail 2', why='the tail comes back once more'), praised=['Visa nahi laga'])
        self.assertEqual(got, [])
        self.assertIn('praised', said[0])
        self.assertIn('lives from another moment', said[0])

    def test_none_twice_brings_the_next_one(self):
        self.draw(*OLD, many=1)
        with self.judged(None):
            self.assertEqual([m['name'] for m in jp.wanted_now(self.folder)], ['P1'], 'one more try first')
        with self.judged(None, None):
            self.assertEqual([m['name'] for m in jp.wanted_now(self.folder)], ['P2'])
        with self.judged(None, 'A'):
            self.assertEqual([m['name'] for m in jp.wanted_now(self.folder)], ['P1'])

    def test_a_title_is_no_joke(self):
        got, said = self.draw(old('U1', 'L1', 'sea', 'Agli subah: Lanka', kind='freeze', design='title'), old('U3', 'L3', 'bridge', 'Engineer kaun hai?'))
        self.assertEqual([m['old'] for m in got], ['U3'])
        self.assertIn('1 a title, no joke', said[0])

    def test_the_same_joke_twice_is_no_pair(self):
        self.draw(*OLD, many=1)
        m = load_json(self.folder / 'moments.json')['moments'][0]
        text = next(x['text'] for x in OLD if x['id'] == m['old'])
        for new, name in ((text.replace(' ', '  ') + '!', 'P2'), ('Visa nahi laga', 'P1')):
            save_json(self.folder / 'ideas.json', {'P1': {'happens': 'x', 'versions': []}})
            with mock.patch.object(jp, 'chosen', lambda folder, m, ideas: {'text': new}):
                inside, out = jp.race(self.folder)
            self.assertEqual([m['name'] for m in inside], [name])
            self.assertEqual(bool(out), name == 'P2')


class TheWriter(Proof):
    def test_the_old_joke_is_never_told(self):
        moments, _ = self.draw(*OLD)
        jp.brief(self.folder, moments)
        text = (self.folder / 'brief.txt').read_text(encoding='utf-8')
        for m in moments:
            x = next(x for x in OLD if x['id'] == m['old'])
            self.assertNotIn(x['text'], text)
            self.assertNotIn(x['why'], text)
            self.assertIn(f"{m['name']}  0:", text)
            self.assertTrue((self.folder / f"{m['name']}.jpg").exists())
        self.assertIn('One monkey against an island.', text)
        self.assertIn('the game runs on behind it', text)

    def test_a_new_joke_stands_where_the_old_one_stood(self):
        m = self.draw(*OLD, many=1)[0][0]
        x = next(x for x in OLD if x['id'] == m['old'])
        e = jp.entry_of(m, {'text': 'Visa nahi laga.', 'kind': 'freeze', 'item': 'dhol'})
        self.assertEqual((e['anchor'], e['after'], e['kind'], e['text']), (x['anchor'], x['after'], 'freeze', 'Visa nahi laga.'))
        self.assertNotIn(x['text'], json.dumps(e))
        self.assertNotIn(x['why'], json.dumps(e))

    def test_the_form_is_the_moments_and_not_the_jokes(self):
        stops = old('U1', 'L1', 'sea', 'Samudra: 1', kind='freeze', grey=False, s=3.8)
        m = self.draw(stops)[0][0]
        e = jp.entry_of(m, {'item': 'dhol', 'versions': [{'text': 'a', 'design': 'thought'}, {'text': 'b', 'design': 'search', 's': 5.0}, {'text': 'c', 'kind': 'joke'}]})
        self.assertEqual(e['kind'], 'freeze')
        self.assertEqual([(v['kind'], v.get('grey'), v.get('s')) for v in e['versions']], [('freeze', False, 3.8), ('freeze', False, 5.0), ('joke', None, None)], 'an idea that says it itself keeps its own')
        self.assertEqual(jp.form(stops, {'s': 1.0}, {'text': 'a', 'design': 'phone'})['s'], 3.0, 'long enough for the thing it is drawn as')
        self.assertEqual(jp.form(OLD[0], {'s': 2.4}, {'text': 'a'}), {'kind': 'joke', 'text': 'a'})


class TheClips(Proof):
    def test_a_piece_of_the_game_that_a_joke_shows_is_in_the_clip(self):
        self.draw(*OLD)
        v = jp.video_of(self.p.as_posix())
        job = {'t': 22.0, 's': 3.0, 'stop': True, 'kind': 'freeze'}
        a, b = jp.window(v, [job])
        self.assertTrue(3.0 < 22.0 - a < 7.0 and b > 22.0)
        self.assertAlmostEqual(jp.window(v, [job, {**job, 'data': {'picture': {'box': [0, 0, 1, 1], 'at': -9.0}}}])[0], 12.7)


class TheJudge(Proof):
    def test_his_finished_videos_are_only_read(self):
        with mock.patch.object(jp, 'OUTPUT', ROOT / 'output'), mock.patch('sys.stderr', io.StringIO()), self.assertRaises(SystemExit):
            jp.to_judge(self.folder, self.draw(*OLD)[0], {})

    def test_the_copy_holds_only_these_moments(self):
        moments, _ = self.draw(*OLD)
        (self.p / 'clean.mp4').write_bytes(b'a video')
        before = (self.p / 'polish.json').read_text(encoding='utf-8')
        ideas = {m['name']: {'happens': 'Hanuman leaps over the sea', 'item': 'dhol', 'versions': copy.deepcopy(IDEAS)} for m in moments}
        said = jp.to_judge(self.folder, moments, ideas)
        self.assertIn('2 moments with 6 ideas', said[0])
        to = self.trial / self.p.name
        text = (fj.folder(to) / 'judge-input.txt').read_text(encoding='utf-8')
        for x in OLD:
            self.assertNotIn(x['text'], text)
            self.assertNotIn(x['text'], (to / 'polish.json').read_text(encoding='utf-8'))
        self.assertIn('Toll: 40 rupaye', text)
        self.assertEqual((self.p / 'polish.json').read_text(encoding='utf-8'), before)


class ThePage(Proof):
    def test_it_gives_nothing_away(self):
        side = lambda what, text: {'what': what, 'text': text, 'kind': 'freeze', 'design': 'bill', 'long': 9.4}
        key = {'day': '2026-12-29', 'moments': {'1': {'moment': 'P7', 'video': 'Setu </script>', 'project': 'stream-lanka6-10min', 'happens': 'Hanuman leaps', 'left': side('new', 'Toll: 40'), 'right': side('old', 'Samudra: 1')}}}
        (self.dir / 'jokes').mkdir()
        with mock.patch('editkaro.watchpage.surface', lambda: 'vscode'):
            text = jp.page(self.dir / 'jokes', key, self.dir / 'page.html').read_text(encoding='utf-8')
        data = json.loads(text.split('const D = ', 1)[1].split(';\n', 1)[0])
        self.assertEqual(data['rows'], [{'n': 1, 'video': 'Setu </script>', 'happens': 'Hanuman leaps'}])
        self.assertEqual(data['clips'], 'jokes')
        self.assertEqual(text.count('</script>'), 1)
        for x in ('Toll', 'Samudra', 'P7', 'key.json', '"new"', '"old"', 'freeze'):
            self.assertNotIn(x, text)


class HisPicks(Proof):
    def test_the_text_of_the_page(self):
        got = jp.picks_of('1 left\n2 right: "bhai, ye wala mast hai, 2 baar dekha"\n3 both fine\n4: both weak: dono bekaar')
        self.assertEqual(got, {1: ('left', ''), 2: ('right', 'bhai, ye wala mast hai, 2 baar dekha'), 3: ('both fine', ''), 4: ('both weak', 'dono bekaar')})
        self.assertEqual(jp.picks_of('1 left, 2 right'), {1: ('left', ''), 2: ('right', '')})
        self.assertEqual(jp.picks_of('theek hai'), {})

    def test_the_result_in_plain_words(self):
        side = lambda what, text: {'what': what, 'text': text, 'kind': 'joke', 'design': None}
        rows = {str(n): {'moment': f'P{n}', 'video': 'Setu', 'project': 'stream-lanka6-10min', 'happens': f'Leap {n}', 'left': side('new' if n % 2 else 'old', f'left {n}'), 'right': side('old' if n % 2 else 'new', f'right {n}')} for n in range(1, 6)}
        save_json(self.folder / 'key.json', {'day': '2026-12-29', 'moments': rows})
        kept, out = [], []
        with mock.patch.object(fj, 'keep', lambda text, liked, words, **more: kept.append((text, liked, words))):
            count = jp.result(self.folder, {1: ('left', 'ye sahi hai'), 2: ('right', ''), 3: ('right', ''), 4: ('both weak', ''), 5: ('both fine', '')}, out.append)
        self.assertEqual(count, {'new': 2, 'old': 1, 'both fine': 1, 'both weak': 1})
        self.assertIn('5 of 5 moments: the new joke was better 2 times, the old one 1 times', out[0])
        self.assertIn('The new way of writing jokes won: it stays.', out[1])
        self.assertIn('it can still be luck', out[1])
        self.assertEqual([(t, l) for t, l, _ in kept], [('left 1', True), ('right 2', True), ('right 3', True), ('right 4', False), ('left 4', False)], 'the one he did not take is not refused; both fine keeps nothing')
        self.assertEqual(kept[0][2], 'ye sahi hai')

    def test_no_verdict_from_a_few_and_a_changed_mind(self):
        side = lambda what, text: {'what': what, 'text': text, 'kind': 'joke', 'design': None}
        save_json(self.folder / 'key.json', {'day': '2026-12-29', 'moments': {str(n): {'video': 'Setu', 'project': 'p', 'happens': 'x', 'left': side('new', f'naya {n}'), 'right': side('old', f'purana {n}')} for n in range(1, 7)}})
        fj.keep('Lanka lag gayi', True, 'mast', by='his notes')
        out = []
        jp.result(self.folder, {1: ('left', '')}, out.append)
        self.assertIn('Too early to say who won: 5 moments', out[1])
        self.assertEqual([r['text'] for r in fj.loved()], ['Lanka lag gayi', 'naya 1'])
        jp.result(self.folder, {n: ('right', '') for n in range(1, 7)}, out.append)
        self.assertEqual([r['text'] for r in fj.loved()], ['Lanka lag gayi'] + [f'purana {n}' for n in range(1, 7)], 'the first pick is gone, his own praise stays')
        self.assertTrue(any('The old jokes won' in x and 'more than luck' in x for x in out))

    def test_how_much_is_luck(self):
        self.assertEqual(jp.by_chance(0, 5), 1.0)
        self.assertAlmostEqual(jp.by_chance(5, 5), 1 / 32)
        self.assertEqual(jp.by_chance(0, 0), 1.0)


if __name__ == '__main__':
    unittest.main()
