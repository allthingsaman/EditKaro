"""EK-053: the strangers who watch a video made to entertain (what they are given, what they answer, which looks are kept), the fun mark code makes of their words, both marks in
the critic's rounds and wherever he reads them, and his own verdict beside theirs. Made-up Ramayan jokes; no internet, no model, never his own library.

    python run.py test
"""
import copy
import datetime
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, critic, fun, funjokes as fj, funscore as fs, modes, morevideos, storyboard, strangers as st, watchpage as wp  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_funjokes import Jokes  # noqa: E402

SECRET = 'the leap is the best moment of the whole stream'
FUN = [{'id': 'U1', 'kind': 'joke', 'text': 'Toll: 40 rupaye', 'design': 'bill', 'data': {'rows': [['Samudra paar', '40']], 'total': '40'}, 'item': 'dhol', 'why': SECRET, 'anchor': {'line': 'L1', 'say': 'sea'}},
       {'id': 'U2', 'kind': 'meme', 'item': 'duck', 'label': 'Jambavan', 'why': SECRET, 'anchor': {'line': 'L2', 'say': 'Lanka'}},
       {'id': 'U3', 'kind': 'freeze', 'text': 'Visa nahi laga.', 'why': SECRET, 'anchor': {'line': 'L3', 'say': 'bridge'}},
       {'id': 'M1', 'kind': 'music', 'item': 'tabla', 'mood': 'funny', 'why': SECRET, 'anchor': {'line': 'L1', 'say': 'big'}}]
ALL = ('memes', 'cheeky', 'story')


def thing(i, t, text=None, kind='joke', **more):
    return {'id': i, 't': t, 's': 3.0, 'kind': kind, 'stop': True, 'joke': True, 'says': f'"{text}"', 'tag': '', 'sound': '', 'heard': 'he jumps', 'his': False, 'item': None, 'design': None, 'text': text, **more}


def answer(words, **more):
    """One stranger's answer as it is kept. words: {id: word}"""
    return {'things': {i: {'word': w, 'why': f'{w} here', **({'instead': 'the crocodile'} if w in ('nothing', 'lost') else {})} for i, w in words.items()}, 'disturbs': {}, 'minutes': [
        {'minute': '0:00-1:00', 'stay': True, 'why': 'x', 'friend': ''}], 'waits': [], 'leave_at': None, 'would_send': True, 'story': '', 'funniest': {}, 'weakest': {}, 'changes': [], **more}


def look(things, answers, seconds=600.0, **more):
    return {'n': 1, 'round': 1, 'made': '2027-01-01T10:00:00', 'seconds': seconds, 'things': things, 'answers': answers, **more}


def written(words, waits=(), leave='never', send=True, **more):
    """One stranger's answer as the helper writes it."""
    return {'things': [{'id': i, 'word': w, 'why': 'because of the bridge', **({'instead': "the crocodile's face"} if w in ('nothing', 'lost') else {})} for i, w in words.items()],
            'minutes': [{'minute': '0:00-1:00', 'stay': True, 'why': 'will it hold?', 'friend': 'the smallest monkey carries the largest stone'}], 'waits': [{'from': a, 'to': b, 'for': 'for the sea'} for a, b in waits],
            'leave_at': leave, 'would_send': send, 'story': 'They build a bridge.', 'funniest': {'at': '0:16', 'what': 'the toll', 'why': 'at once'}, 'weakest': {'at': '0:33', 'what': 'the visa', 'why': 'flat'}, **more}


class TheSums(unittest.TestCase):
    """What code makes of their words."""
    FOUR = [thing('A', 100, 'Toll: 40 rupaye'), thing('B', 200, 'Visa nahi laga.'), thing('C', 300, 'Setu ka EMI'), thing('D', 400, 'Pushpak: fuel khatam')]

    def of(self, *rows, **more):
        """One row of words for each stranger: 'laughed smiled nothing lost'."""
        people = [answer(dict(zip('ABCD', r.split())), **more) for r in rows]
        return look(self.FOUR, dict(zip(ALL, people)))

    def test_each_part_by_hand(self):
        n = look(self.FOUR, {'memes': answer(dict(zip('ABCD', 'laughed smiled nothing lost'.split())), waits=[{'a': 500, 'b': 530, 'for': 'the sea'}]),
                             'cheeky': answer(dict(zip('ABCD', 'laughed laughed nothing nothing'.split())), leave_at=300.0, would_send=False)})
        m = fs.mark(n)
        self.assertAlmostEqual(m['average'], (1.0 + 0.8 + 0.0 - 0.15) / 4, places=3)
        self.assertEqual(m['parts'], {'jokes': round(3.5 * (1.65 / 4) / 0.7, 2), 'often': 0.17, 'waiting': round(2 * (1 - 15 / 600 / 0.25), 2), 'staying': round(2 * (1 + 0.5) / 2, 2), 'sending': 0.25})
        self.assertEqual((m['counts'], m['jokes'], m['waited'], m['send'], m['of']), ({'laughed': 3, 'smiled': 1, 'nothing': 3, 'lost': 1}, 4, 15.0, 1, 2))
        self.assertEqual(m['total'], 5.7)                            # (2.063 + 0.165 + 1.8 + 1.5 + 0.25 = 5.78: rounded down)

    def test_friendly_everywhere_is_not_enough(self):
        """Everything smiled at, nobody waits, all stay and would send it: a nice video, and under the bar."""
        mild = self.of(*['smiled smiled smiled smiled'] * 3)
        self.assertLess(fs.mark(mild)['total'], 9.5)
        good = self.of('laughed laughed smiled laughed', 'laughed smiled laughed smiled', 'smiled laughed laughed smiled')
        self.assertGreaterEqual(fs.mark({**good, 'seconds': 90.0})['total'], 9.5)
        self.assertLess(fs.mark(good)['total'], 9.0)                                           # (the same four in ten minutes: good ones, and far too seldom)
        self.assertEqual(fs.mark({**self.of(*['laughed laughed laughed laughed'] * 3), 'seconds': 90.0})['total'], 10.0)
        self.assertEqual(fs.mark(look([], {'memes': answer({})}))['parts']['jokes'], 0.0)

    def test_more_weak_ones_never_help(self):
        few = look(self.FOUR[:2], {'memes': answer({'A': 'laughed', 'B': 'smiled'})})
        for word in ('nothing', 'lost'):
            more = look(self.FOUR, {'memes': answer({'A': 'laughed', 'B': 'smiled', 'C': word, 'D': word})})
            self.assertLess(fs.mark(more)['total'], fs.mark(few)['total'])
        mild = look(self.FOUR, {'memes': answer({'A': 'laughed', 'B': 'smiled', 'C': 'smiled', 'D': 'smiled'})})
        self.assertLess(fs.mark(mild)['parts']['jokes'], fs.mark(few)['parts']['jokes'] + 0.01)          # (they pull the average down ...)
        self.assertGreater(fs.mark(mild)['parts']['often'], fs.mark(few)['parts']['often'])              # (... and somebody smiles more often)

    def test_lost_costs_more_than_nothing(self):
        a, b = self.of('laughed smiled nothing nothing'), self.of('laughed smiled lost lost')
        self.assertGreater(fs.mark(a)['total'], fs.mark(b)['total'])
        self.assertEqual(fs.mark(self.of('lost lost lost lost'))['parts']['jokes'], 0.0)       # (never under nothing)

    def test_what_has_to_go(self):
        n = self.of('laughed nothing nothing smiled', 'smiled nothing lost nothing', 'nothing laughed nothing smiled')
        self.assertEqual([x['id'] for x in fs.to_go(n)], ['C', 'B'])                           # (two of three; the worst first)
        b = fs.to_go(n)[1]
        self.assertEqual((fs.how(b), b['instead'], len(b['why'])), ('memes: nothing, cheeky: nothing, story: laughed', ['the crocodile'], 2))

    def test_one_stranger_alone_decides_by_his_own_word(self):
        n = self.of('laughed nothing smiled lost')
        self.assertEqual([x['id'] for x in fs.to_go(n)], ['D', 'B'])

    def test_what_is_in_the_way_of_most_of_them(self):
        music = {**thing('M1', 50, kind='music', item='tabla'), 'joke': False, 'text': None}
        people = {p: answer({'A': 'laughed'}, disturbs={'M1': 'too loud'} if p != 'story' else {}) for p in ALL}
        n = look([self.FOUR[0], music], people)
        self.assertEqual([(x['id'], fs.how(x)) for x in fs.to_go(n)], [('M1', 'in the way for 2 of them')])
        people['cheeky']['disturbs'] = {}
        self.assertEqual(fs.to_go(n), [])
        self.assertEqual(fs.mark(n)['jokes'], 1)                                               # (music is no joke)

    def test_what_he_asked_for_himself_is_not_scored(self):
        his = [self.FOUR[0], {**self.FOUR[1], 'his': True}]
        n = look(his, {p: answer({'A': 'laughed', 'B': 'lost'}) for p in ALL}, seconds=30.0)
        self.assertEqual(fs.mark(n)['total'], 10.0)
        self.assertEqual((fs.to_go(n), fs.places(n)), ([], []))

    def test_waiting_at_the_same_place_is_one_place(self):
        n = look(self.FOUR, {'memes': answer({'A': 'laughed'}, waits=[{'a': 245, 'b': 265, 'for': ''}]), 'cheeky': answer({'A': 'laughed'}, waits=[{'a': 250, 'b': 275, 'for': 'the sea'}, {'a': 300, 'b': 310, 'for': ''}])})
        self.assertEqual([(w['a'], w['b'], w['each'], w['for']) for w in fs.waits(n)], [(245, 275, 22.5, 'the sea'), (300, 310, 5.0, '')])

    def test_the_three_weakest_places_are_apart(self):
        near = [thing('A', 100, 'eins'), thing('B', 104, 'zwei'), thing('C', 300, 'drei'), thing('D', 400, 'vier')]
        n = look(near, {'memes': answer(dict.fromkeys('ABCD', 'nothing'), waits=[{'a': 480, 'b': 590, 'for': 'the sea'}])})
        got = fs.places(n)
        self.assertEqual(len(got), 3)
        self.assertEqual(got[0]['t'], 480)                                                     # (nearly everything he would wait: the largest loss)
        self.assertEqual({x['id'] for x in got[1:]}, {'A', 'C'})
        self.assertIn('110 seconds of waiting (the sea)', got[0]['what'])

    def test_the_places_of_a_video_that_was_cut_again(self):
        """1 Jan 2027: the report named a weak place at 5:20 of a video of 5:13. They had watched a longer one."""
        people = {'memes': answer({'A': 'nothing', 'B': 'nothing'}, waits=[{'a': 190, 'b': 210, 'for': 'the walk'}, {'a': 245, 'b': 275, 'for': 'the sea'}, {'a': 300, 'b': 310, 'for': 'the map'}], leave_at=590.0)}
        n = {**look([thing('A', 100, 'eins'), thing('B', 320, 'zwei')], people), 'pieces': [[0.0, 1000.0, 300.0], [300.0, 1400.0, 300.0]]}
        cut = {'fps': 25, 'duration': 480.0, 'tracks': {'V1': [{'rec_f': 0, 'len_f': 5000, 'rec_range': [1000.0, 1200.0]}, {'rec_f': 5000, 'len_f': 7000, 'rec_range': [1400.0, 1680.0]}]}}
        a, b = n['things']
        at = fs.still(n, cut, {'A': {**a, 't': 100.0}, 'B': {**b, 'says': 'something better'}})
        got = {x['what'].split(' (')[0] + f" {x['t']:.0f}" for x in fs.places(n, most=9, at=at)}
        self.assertEqual(got, {'"eins": nobody laughed 100', '10 seconds of waiting 190', '10 seconds of waiting 200'})                       # (half of the walk, the map earlier)
        self.assertEqual([x['what'].split(' (')[0] for x in fs.named(n) if at(x) is None], ['"zwei": nobody laughed', 'waiting', 'one of them would leave here'])
        as_it_was = fs.still(n, {'fps': 25, 'tracks': {'V1': [{'rec_f': 0, 'len_f': 7500, 'rec_range': [1000.0, 1300.0]}, {'rec_f': 7500, 'len_f': 7500, 'rec_range': [1400.0, 1700.0]}]}}, {'A': a, 'B': b})
        self.assertEqual(fs.places(n, at=as_it_was), fs.places(n))
        old = {k: v for k, v in n.items() if k != 'pieces'}                                    # (a look of before this was kept: another length = nobody knows where they waited)
        self.assertEqual([x['id'] for x in fs.places(old, at=fs.still(old, cut, {'A': a}))], ['A'])
        self.assertIn('5 of the 9 places', fs.since({'since': [5, 9]}))
        self.assertEqual(fs.since({'since': [0, 9]}), '')

    def test_nothing_was_added(self):
        """A video without jokes is measured by what one would tell a friend."""
        minutes = [{'minute': '0', 'stay': True, 'why': '', 'friend': 'the bridge holds'}, {'minute': '1', 'stay': True, 'why': '', 'friend': ''}]
        m = fs.mark(look([], {'memes': answer({}, minutes=minutes)}))
        self.assertEqual((m['parts']['jokes'], m['parts']['often']), (1.75, 1.0))

    def test_other_weights_can_be_tried(self):
        n = self.of('smiled smiled smiled smiled')
        self.assertGreater(fs.mark(n, full=0.6)['total'], fs.mark(n)['total'])
        self.assertEqual(sum(fs.POINTS.values()), 10.0)


class Watching(Jokes):
    """A made-up edit of one minute with a joke that stops the video, a clip, a freeze and music."""
    def setUp(self):
        super().setUp()
        self.mode = {}
        for q in (mock.patch.object(st, 'settings', lambda: self.cfg), mock.patch.object(st, 'OUTPUT', self.dir / 'output'), mock.patch.object(critic, 'project_dir', lambda n: self.dir / 'output' / n),
                  mock.patch.object(modes, 'settings', lambda: self.cfg), mock.patch.object(modes, 'set_by_you', lambda *a, **k: False), mock.patch('editkaro.common.settings', lambda: self.cfg),
                  mock.patch.object(fs, 'project_dir', lambda n: self.dir / 'output' / n)):
            q.start()
            self.addCleanup(q.stop)
        self.row('duck', what='a duck that says quack', words='Quack quack.')
        self.row('tabla', kind='music', feeling='funny')
        self.project(mode='advanced')
        save_json(self.p / 'polish.json', {'fun': FUN})
        self.tl['stops'] = [{'id': 'U1', 'f': 400, 'len_f': 75, 'kind': 'joke', 'why': SECRET, 'label': 'U1 joke: Toll: 40 rupaye'}, {'id': 'U3', 'f': 830, 'len_f': 50, 'kind': 'freeze', 'why': SECRET, 'label': 'U3 freeze: Visa nahi laga.'}]
        self.tl['tracks'].update(V6=[{'id': 'U2', 'graphic': 'fun', 'rec_f': 650, 'len_f': 40, 'label': 'U2 meme: duck'}],
                                 A2=[{'id': 'M1', 'kind': 'fun_music', 'rec_f': 300, 'len_f': 500, 'mood': 'funny', 'label': 'M1 music: tabla'}])
        save_json(self.p / 'timeline.json', self.tl)
        save_json(self.p / 'read' / 'reader.json', {'lines': [{'line': 'L2', 'mark': 'punchline'}]})

    def project(self, **more):
        doc = load_json(self.p / 'project.json')
        save_json(self.p / 'project.json', {**doc, **more})

    def tiles(self, *a):
        return [{'n': n, 't': 10.0 * n, 'beat': n, 'said': 'he jumps', 'file': f't{n}.jpg', 'screen': ['the game, his small webcam in it'], 'sig': f'{self.tl.get("built")}-{n}', 'mark': 'punchline' if n == 2 else None,
                 'line': f'L{n}', 'strip': '', 'ids': []} for n in (1, 2, 3)]

    def drawn(self, pdir, timeline, tiles, quiet=False):
        from PIL import Image
        (critic.cdir(pdir) / 'tiles').mkdir(parents=True, exist_ok=True)
        for x in tiles:
            Image.new('RGB', (320, 180), (40, 60, 20 * x['n'])).save(critic.cdir(pdir) / 'tiles' / x['file'])

    def critic(self, *args, built=None):
        """`run.py critic <project> ...` -> what it says. built: the edit was built again since."""
        if built:
            self.tl['built'] = built
            save_json(self.p / 'timeline.json', self.tl)
        self.out.seek(0)
        self.out.truncate()
        with mock.patch.multiple(critic, make_tiles=self.tiles, draw_tiles=self.drawn, measure=lambda *a: [], opening_tiles=lambda *a: []), mock.patch.object(sys, 'argv', ['critic', self.p.name, *args]):
            try:
                critic.main()
            except SystemExit as e:
                self.code = e.code
        return self.out.getvalue()

    def answers(self, r=1, who=ALL, word='laughed', folder=None, **more):
        for p in who:
            save_json((folder or self.p / 'critic' / f'r{r}') / f'viewer-{p}.json', written(dict.fromkeys(('U1', 'U2', 'U3'), word), **more))

    def review(self, r=1, problems=()):
        save_json(self.p / 'critic' / f'r{r}' / 'review.json', {'seen': 'a clean edit', 'facts': [], 'problems': list(problems)})

    def read(self, name, r=1):
        return (self.p / 'critic' / f'r{r}' / name).read_text(encoding='utf-8')


class WhatTheyAreGiven(Watching):
    def test_three_inputs_that_differ_in_who_reads_them(self):
        said = self.critic()
        texts = {p: self.read(f'viewer-{p}.txt') for p in ALL}
        self.assertEqual({t.splitlines()[0] for t in texts.values()}, {f'YOU ARE: {p}' for p in ALL})
        self.assertEqual(len({t.split('\n', 1)[1].rsplit('WRITE:', 1)[0] for t in texts.values()}), 1)
        for p, t in texts.items():
            self.assertIn(f'critic/r1/viewer-{p}.json', t.splitlines()[-1])
            self.assertIn(f'viewer-{p}.txt', said)
        self.assertIn('3 strangers watch it: one fresh editkaro-viewer helper each', said)
        self.assertIn('look 1 of at most 2', said)

    def test_never_why_a_thing_is_there(self):
        """The writer's reason in the input is why the one stranger of before found everything good."""
        self.critic()
        for name in ('viewer-memes.txt', 'critic-input.txt'):
            self.assertNotIn(SECRET, self.read(name), name)
        t = self.read('viewer-memes.txt')
        for x in ('punchline', 'owner', 'refused', 'loved', '"why"'):
            self.assertNotIn(x, t)

    def test_every_added_thing_as_a_viewer_has_it(self):
        self.critic()
        t = self.read('viewer-cheeky.txt')
        jokes, rest = t.split('ALSO ADDED')
        self.assertIn('ADDED THINGS: 3 that want you to laugh', jokes)
        row = next(x for x in jokes.splitlines() if x.startswith('U1 '))
        for x in ('0:16.0', 'STOP 3.0 s', 'Toll: 40 rupaye', 'Samudra paar', 'sound: dhol (1.0 s)', 'heard just before: "Hanuman jumps over the big blue sea today'):
            self.assertIn(x, row)
        row = next(x for x in jokes.splitlines() if x.startswith('U2 '))
        for x in ('a duck that says quack', 'They say in it: "Quack quack."', 'name tag: Jambavan'):
            self.assertIn(x, row)
        self.assertNotIn('STOP', row)
        self.assertRegex(rest, r'M1 .*funny music')
        self.assertNotIn('M1 ', jokes)

    def test_what_the_game_says_is_told_too(self):
        """Without it a whole quarrel between two characters read "no words", and a stranger waited through the best scene."""
        from editkaro import gameheard
        with mock.patch.object(gameheard, 'spoken', lambda *a: [(11.0, 15.5, 'Who set my garden on fire?'), (19.0, 22.0, 'Who set my garden on fire?'), (40.0, 44.0, 'Much later.')]):
            self.critic()
            t = self.read('viewer-story.txt')
        row = next(x for x in t.splitlines() if x.startswith('U1 '))
        self.assertIn('in the game just before: "Who set my garden on fire?"', row)
        self.assertNotIn('Much later', row)
        pictures = t.split('PICTURES (#number')[1]
        self.assertIn('  in the game: "Who set my garden on fire?"', pictures)
        self.assertNotIn('in the game', self.read('critic-input.txt'))

    def test_hard_to_hear_has_its_place(self):
        x = thing('U1', 16.0, 'Toll: 40 rupaye')
        self.assertNotIn('HARD', st._row(x, {}))
        self.assertIn('\n      HARD TO HEAR: the line before it', st._row(x, {'U1': 'HARD TO HEAR: the line before it'}))

    def test_the_same_look_again_is_told_as_a_fact(self):
        self.assertEqual(st.same_look(['phone'] * 4 + ['bill'] * 3 + ['plain'] * 9 + [None] * 9), [f"{fj.LOOKS.get('phone')}: 4 times"])
        items = [{'id': f'X{n}', 'kind': 'joke', 'text': f'line {n}', 'design': 'phone'} for n in range(4)]
        self.assertEqual(fj.designs_offered(self.p, items), [f"{fj.LOOKS.get('phone')}: at 4 moments"])
        self.assertEqual(fj.designs_offered(self.p, items[:3]), [])

    def test_how_many_of_them(self):
        for mode, want in (('advanced', list(ALL)), ('standard', ['memes'])):
            self.project(mode=mode)
            self.assertEqual(st.who(self.p), want)
        self.project(mode='basic')
        self.assertEqual(critic.looks(self.p), 0)
        self.critic()
        self.assertEqual(list((self.p / 'critic' / 'r1').glob('viewer-*')), [])
        self.project(mode='standard', strangers=2)
        self.assertEqual(st.who(self.p), ['memes', 'cheeky'])

    def test_a_model_of_its_own_stands_beside_the_line(self):
        with mock.patch.object(st, 'MODEL', {'cheeky': 'sonnet'}):
            said = st.start_line([Path('viewer-memes.txt'), Path('viewer-cheeky.txt')])
        self.assertNotIn('model', said[1])
        self.assertIn('the model "sonnet"', said[2])


class TheirAnswers(Watching):
    ASKED = {'seconds': 60.0, 'things': [thing('U1', 16, 'x'), {**thing('M1', 12, kind='music'), 'joke': False}]}

    def test_what_is_wrong_with_an_answer(self):
        good = written({'U1': 'nothing'})
        self.assertEqual(st.check(good, self.ASKED), [])
        for change, say in (({'things': []}, 'no word for U1'), ({'things': [{'id': 'U1', 'word': 'funny', 'why': 'because of it'}]}, 'one of laughed, smiled, nothing, lost'),
                            ({'things': [{'id': 'U1', 'word': 'lost', 'why': 'because of it'}]}, '"instead" is missing'), ({'things': [{'id': 'U1', 'word': 'laughed'}]}, '"why" is missing'),
                            ({'things': [*good['things'], {'id': 'U9', 'word': 'laughed', 'why': 'because of it'}]}, 'U9 is not in the input'), ({'minutes': []}, '"minutes"'),
                            ({'waits': [{'from': '0:30', 'to': '0:20'}]}, '"waits"'), ({'waits': [{'from': '0:30', 'to': '9:20'}]}, '"waits"'), ({'would_send': 'maybe'}, '"would_send"'), ({'leave_at': ''}, '"leave_at"')):
            self.assertIn(say, ' '.join(st.check({**good, **change}, self.ASKED)), change)
        self.assertIn('no answer yet', st.check(None, self.ASKED)[0])
        self.assertEqual(st.check([], self.ASKED), ['not a JSON object'])

    def test_what_is_kept_has_no_mark_of_their_own(self):
        got = st.clean({**written({'U1': 'nothing', 'U7': 'laughed'}), 'score': 9.9, 'changes': [{'at': '0:16', 'do': 'x'}] * 9}, {'U1', 'M1'})
        self.assertNotIn('score', got)
        self.assertEqual((list(got['things']), len(got['changes']), got['leave_at']), (['U1'], 6, None))
        self.assertEqual(st.clean(written({'U1': 'laughed'}, leave='0:41'), {'U1'})['leave_at'], 41.0)
        self.assertEqual([st.seconds(x) for x in ('6:41', '1:02:03', '0:07.5', 'never', None)], [401, 3723, 7, None, None])

    def test_the_check_waits_for_all_of_them(self):
        self.critic()
        self.review()
        self.answers(who=('memes', 'story'))
        said = self.critic('--check')
        self.assertEqual(self.code, 1)
        self.assertIn('viewer-cheeky.json: no answer yet', said)
        self.assertEqual(st.looks(self.p), [])
        self.answers(who=('cheeky',))
        self.critic('--check')
        self.assertEqual((self.code, len(st.looks(self.p))), (0, 1))
        self.critic('--check')                                                                 # (again: the same look, not a second one)
        self.assertEqual(len(st.looks(self.p)), 1)

    def test_one_word_for_everything_is_told(self):
        many = [thing(f'U{n}', n, 'x') for n in range(12)]
        n = look(many, {'memes': answer({x['id']: 'smiled' for x in many}), 'cheeky': answer({x['id']: ('laughed', 'nothing')[k % 2] for k, x in enumerate(many)})})
        self.assertEqual(st.habits(n), ['memes said "smiled" to 12 of 12 things: more a habit than an answer'])


class TheRounds(Watching):
    def fixes(self):
        return load_json(self.p / 'critic' / 'fixes.json')

    def test_clean_alone_does_not_end_them(self):
        self.critic(built='1')
        self.review()
        self.answers(word='nothing')
        said = self.critic('--check')
        self.assertTrue(said.index('clean edit 10.0, fun 4.5') < said.index('the critic, round 1'), said)
        self.assertIn('OUT, OR SOMETHING BETTER IN ITS PLACE', said)
        self.assertIn("wanted instead: the crocodile's face", said)
        self.assertIn('the edit is clean, and not funny enough yet', said)
        self.assertEqual((self.fixes()['final'], self.fixes()['score']['total']), (False, 10.0))
        said = self.critic('--again', built='2')                                               # fresh strangers in round 2
        self.assertIn('look 2 of at most 2', said)
        self.assertTrue((self.p / 'critic' / 'r2' / 'viewer-memes.txt').exists())
        self.review(2)
        self.answers(2, word='laughed')
        said = self.critic('--check')
        self.assertIn('clean edit 10.0, fun 10.0', said)
        self.assertTrue(self.fixes()['final'])
        self.assertEqual([r['round'] for r in st.looks(self.p)], [1, 2])

    def test_they_end_honestly_when_nobody_looks_again(self):
        for n in (1, 2):
            self.critic(*(['--again'] if n > 1 else []), built=str(n))
            self.review(n)
            self.answers(n, word='nothing', waits=[('0:40', '0:50')])
            said = self.critic('--check')
        self.assertTrue(self.fixes()['final'])
        self.assertIn('no stranger looks again in this edit', said)
        self.assertIn('Tell him both marks and the three weakest places', said)
        self.assertEqual(fs.of(self.p)['again'], False)

    def test_funny_enough_and_not_clean(self):
        self.critic(built='1')
        self.review(problems=[{'tile': n, 'kind': 'unrelated_clip', 'what': 'the clip shows another sea', 'fix': 'take it out'} for n in (1, 2, 3)]
                    + [{'tile': n, 'kind': 'retake_left', 'what': 'he says it twice', 'fix': 'cut one'} for n in (1, 2, 3)])
        self.answers()
        said = self.critic('--check')
        self.assertFalse(self.fixes()['final'])
        self.assertIn('clean edit', said)
        said = self.critic('--again', built='2')                                               # the mark is there: nobody watches it again
        self.assertIn('no stranger watches it in this round: fun 10.0, at least 9.5', said)
        self.assertFalse((self.p / 'critic' / 'r2' / 'viewer-memes.txt').exists())
        self.review(2)
        self.critic('--check')
        self.assertTrue(self.fixes()['final'])

    def test_a_look_is_kept_when_the_first_round_is_made_again(self):
        self.critic(built='1')
        self.answers(word='nothing')
        said = self.critic(built='2')                                                          # (answered, never checked: kept all the same)
        self.assertIn('look 2 of at most 2', said)
        self.assertEqual([(r['round'], r['was']) for r in st.looks(self.p)], [(None, 1)])
        self.critic(built='3')                                                                 # (asked and not answered: no look)
        self.assertEqual(st.seen(self.p), 1)
        self.answers(word='nothing')
        said = self.critic(built='4')
        self.assertIn('they watched it 2 time(s), at most 2', said)

    def test_stop_ends_them_with_both_marks(self):
        self.critic()
        self.review()
        self.answers(word='smiled')
        self.critic('--check')
        self.assertIn('clean edit 10.0, fun 9.3', self.critic('--stop', '--why', 'he said: show me'))
        self.assertTrue(self.fixes()['final'])


class AsBefore(Watching):
    """Settings "fun_score": false, and every other video: one viewer with the critic's input, no fun mark, the critic's alone decides."""
    def check(self, said, helper):
        self.assertEqual(list((self.p / 'critic' / 'r1').glob('viewer-*')), [])
        self.assertIn(SECRET, self.read('critic-input.txt'))
        (self.assertIn if helper else self.assertNotIn)('and one editkaro-viewer helper (a stranger; look 1 of at most 2', said)
        self.review()
        said = self.critic('--check')
        self.assertNotIn('fun ', said)
        doc = load_json(self.p / 'critic' / 'fixes.json')
        self.assertNotIn('fun', doc)
        self.assertTrue(doc['final'])
        self.assertIsNone(fs.of(self.p))
        self.assertIsNone(autopilot.marks(self.p))
        self.assertTrue(storyboard.critic_score(self.p).startswith(critic.owner_score(self.p)['line']))

    def test_switched_off(self):
        self.cfg['fun_score'] = False
        self.check(self.critic(), True)
        self.assertFalse(fj.asks_laugh())

    def test_switched_off_for_one_video(self):
        self.project(fun_score=False)
        self.check(self.critic(), True)

    def test_a_walkthrough(self):
        self.project(gaming_kind='walkthrough')
        self.check(self.critic(), False)

    def test_a_video_that_is_no_game(self):
        self.tl.pop('gaming')
        save_json(self.p / 'timeline.json', self.tl)
        self.assertEqual(st.counts(self.p, self.tl), False)
        self.critic()
        self.assertEqual(list((self.p / 'critic' / 'r1').glob('viewer-*')), [])

    def test_an_answer_of_before_still_reads(self):
        old = {'score': 7.5, 'jokes': [{'id': 'U1', 'lands': True}], 'weakest': {'at': '0:33', 'what': 'the visa'}}
        save_json(self.p / 'critic' / 'r1' / 'viewer.json', old)
        self.assertTrue(st.watched(self.p))
        self.assertEqual(st.seen(self.p), 1)
        self.assertIsNone(fs.of(self.p))                                                       # (a word of before is no mark of now)
        self.assertIn('look 2 of at most 2', self.critic())
        self.assertEqual(load_json(self.p / 'critic' / 'viewer-1.json'), old)


class WhereHeReadsIt(Watching):
    def setUp(self):
        super().setUp()
        self.critic()
        self.review()
        self.answers(word='nothing', waits=[('0:40', '0:50')])
        self.critic('--check')

    def test_the_storyboard_and_posting(self):
        said = storyboard.critic_score(self.p)
        self.assertTrue(said.startswith('clean edit 10.0 / 10'), said)
        self.assertIn('; fun ', said)
        self.assertIn('It loses most here (times of the finished video)', said)
        self.assertIn('clean edit 10.0, fun', critic.score_warning(self.p))
        self.assertIn('never stops posting', critic.score_warning(self.p))

    def test_the_times_are_those_of_the_finished_video(self):
        self.assertEqual(fs.finished(self.p, 40.0), '0:45')                                    # (two stops of 3 s and 2 s before it)
        m = autopilot.marks(self.p)
        self.assertRegex(m['line'], r'^Clean edit 10\.0 of 10, fun \d\.\d of 10 \(three strangers watched it\), and I aim for 9\.5 in both$')
        self.assertIn(45.0, [round(x['t'], 2) for x in m['places']])
        self.assertEqual(len(m['places']), 3)

    def test_what_changed_since_is_said(self):
        plan = load_json(self.p / 'polish.json')
        plan['fun'][0]['text'] = 'Toll: free for monkeys'
        save_json(self.p / 'polish.json', plan)
        self.assertEqual(fs.of(self.p)['changed'], ['U1'])
        self.assertEqual(fs.of(self.p)['since'], [1, 4])
        self.assertIn('1 of the 4 places they named are cut out or changed since', autopilot.marks(self.p)['since'])
        self.assertIn('(changed since they watched)', '\n'.join(fs.report(self.p, st.last(self.p))))

    def test_autopilot_knows_that_somebody_watched(self):
        self.assertTrue(st.watched(self.p))
        self.assertNotIn('stranger', ' '.join(autopilot.missing(self.p, self.tl)))

    def test_the_watch_page_has_both(self):
        (self.p / 'preview.mp4').write_bytes(b'0123456789' * 100)
        with mock.patch.object(wp, 'card_pictures', lambda p: None), mock.patch.object(wp, 'kin', lambda p: []), mock.patch('editkaro.viewers.page', lambda p: None):
            html = wp.section(wp.facts(self.p))
        self.assertIn('The two marks', html)
        self.assertRegex(html, r'Clean edit 10\.0 of 10, fun \d\.\d of 10')
        self.assertIn('10 seconds of waiting', html)
        self.project(fun_score=False)
        with mock.patch.object(wp, 'card_pictures', lambda p: None), mock.patch.object(wp, 'kin', lambda p: []), mock.patch('editkaro.viewers.page', lambda p: None):
            self.assertNotIn('The two marks', wp.section(wp.facts(self.p)))

    def test_two_kinds_of_marks_are_never_compared(self):
        """Another video of the same stream with a number a stranger gave himself: another scale."""
        other = self.dir / 'output' / 'stream-lanka6-10min-video2'
        save_json(other / 'project.json', {'name': other.name, 'title': 'Lanka'})
        save_json(other / 'critic' / 'viewer-1.json', {'score': 9.0})
        with mock.patch.multiple(morevideos, stream_of=lambda p: (self.p, 1), made_lists=lambda w: True, projects=lambda w: {1: self.p, 2: other}):
            self.assertEqual(morevideos.scores(self.p), [])                                    # (one of each: nothing to compare)
            save_json(other / 'timeline.json', self.tl)
            save_json(other / 'project.json', {**load_json(self.p / 'project.json'), 'name': other.name, 'title': 'Lanka'})
            st.put(other, st.looks(self.p))
            self.assertEqual([r['score'] for r in morevideos.scores(self.p)], [fs.of(self.p)['total']] * 2)


class OutsideTheRounds(Watching):
    def watch(self, *more):
        with mock.patch.multiple(critic, make_tiles=self.tiles, draw_tiles=self.drawn, opening_tiles=lambda *a: []):
            return self.command(self.p.name, '--watch', *more)

    def test_asked_and_taken_by_the_same_command(self):
        said = self.watch()
        d = self.p / 'polish' / 'strangers'
        self.assertEqual(sorted(x.name for x in d.glob('viewer-*.txt')), ['viewer-cheeky.txt', 'viewer-memes.txt', 'viewer-story.txt'])
        self.assertIn('Input: ', said)
        self.assertIn('not taken yet', self.watch())
        self.answers(folder=d, word='smiled')
        self.assertIn('FUN 9.3 / 10', self.watch())
        self.assertEqual((st.seen(self.p), len(st.looks(self.p))), (0, 1))                     # (it costs none of the two looks of the rounds)
        self.assertIn('fun 9.3', self.command(self.p.name, '--score'))
        self.assertIn('9.3 / 10', self.command('--score', '--videos', self.p.name))
        self.assertIn('3 strangers watch it', self.watch())                                    # (and now new ones)
        self.assertEqual(list(d.glob('viewer-*.json')), [])

    def test_the_newest_look_counts(self):
        self.critic()
        self.review()
        self.answers(word='laughed')
        self.critic('--check')
        rows = st.looks(self.p)
        later = {**copy.deepcopy(rows[0]), 'n': 2, 'round': None, 'extra': True, 'made': (datetime.datetime.now() + datetime.timedelta(hours=1)).isoformat(timespec='seconds'), 'answers': {'memes': answer({'U1': 'lost'})}}
        st.put(self.p, [*rows, later])
        self.assertEqual(st.last(self.p)['n'], 2)
        self.assertLess(fs.of(self.p)['total'], 9.5)

    def test_nobody_watched_it(self):
        with self.assertRaises(SystemExit):
            self.command(self.p.name, '--score')
        self.assertIn('nobody watched it yet', self.command('--score', '--videos', self.p.name))

    def test_no_critic_only_the_strangers(self):
        """A mode without the critic, and strangers by his wish: --score takes their answers."""
        self.project(mode='standard', critic=False, viewer_looks=1)
        self.critic()
        self.answers(who=('memes',), word='smiled')
        self.assertIn('fun 9.3', self.command(self.p.name, '--score'))
        self.assertEqual(st.seen(self.p), 1)


class HisOwnWord(Watching):
    def setUp(self):
        super().setUp()
        st.put(self.p, [look(st.things(self.p, self.tl), {p: answer({'U1': 'laughed', 'U2': 'nothing', 'U3': 'smiled' if p != 'story' else 'nothing'}) for p in ALL}, seconds=60.0)])

    def said(self, *args):
        return self.command(self.p.name, *args)

    def test_do_they_agree_with_him(self):
        self.assertIn('nothing to compare', self.said('--agree'))
        self.assertIn('kept: J1 "Toll: 40 rupaye", liked', self.said('--said', 'U1', 'liked', '--why', 'I laughed at the toll'))
        self.assertIn('refused', self.said('--said', 'U2', 'refused', '--why', 'the duck does not match what he says'))
        self.said('--said', 'u3', 'refused', '--why', 'not funny')
        said = self.said('--agree')
        self.assertIn('the strangers agreed with him on 2 of 3', said)
        self.assertRegex(said, r'! U3 .*he refused it, they: memes: smiled, cheeky: smiled, story: nothing')
        self.assertEqual(fs.told_agreement(self.p), 'On the jokes of this video you spoke about, the strangers agreed with you on 2 of 3')

    def test_a_clip_is_kept_with_its_moment(self):
        self.said('--said', 'U2', 'refused', '--why', 'the duck does not match')
        r = fj.loved()[0]
        self.assertEqual((r['clip'], r['tag'], r['text'], r['joke'], r['project'], r['liked']), ('duck', 'Jambavan', 'duck', 'U2', self.p.name, False))
        self.assertIn('he said: "', r['moment'])
        self.assertIn('REFUSED: the clip "duck"', '\n'.join(fj.lines()))
        # the same clip at another moment says nothing about this one, and has a row of its own
        x = next(x for x in st.things(self.p, self.tl) if x['id'] == 'U2')
        self.assertTrue(fs.same_joke(r, x, self.p.name))
        self.assertFalse(fs.same_joke({**r, 'project': 'another', 'moment': 'the chariot falls into the river'}, x, self.p.name))
        fj.keep('duck', True, 'here it is great', project='another', joke='U9', clip='duck')
        self.assertEqual([x['liked'] for x in fj.loved()], [False, True])

    def test_never_without_his_words(self):
        for args in (('--said', 'U1', 'refused'), ('--said', 'U1', 'maybe', '--why', 'x'), ('--said', 'U77', 'liked', '--why', 'x')):
            with self.assertRaises(SystemExit):
                self.said(*args)
        self.assertFalse(fj.loved_file().exists())


class TheJokeJudge(Jokes):
    """Its second question: does its own pick make it laugh?"""
    def take(self, **row):
        out = []
        save_json(fj.folder(self.p) / 'judge.json', {'moments': {m: {'pick': 'A', 'why': 'because the sea is so big there', **row} for m in load_json(fj.folder(self.p) / 'asked.json')['moments']}})
        return fj.take(self.p, out.append), '\n'.join(out)

    def test_the_best_one_that_leaves_it_cold_is_none(self):
        self.ask(entry_())
        self.assertIn('"laugh" is missing', self.take()[1])
        ok, said = self.take(laugh='nothing')
        self.assertTrue(ok)
        self.assertIn('the best idea left the judge cold: U1', said)
        self.assertIsNone(fj.memory(self.p)[-1]['chosen'])

    def test_the_best_one_that_makes_it_smile_stays(self):
        self.ask(entry_())
        self.assertTrue(self.take(laugh='smiled')[0])
        r = fj.memory(self.p)[-1]
        self.assertEqual((r['laugh'], r['chosen'] is not None), ('smiled', True))

    def test_an_input_of_before_is_still_answered_as_before(self):
        self.ask(entry_())
        f = fj.folder(self.p) / 'asked.json'
        save_json(f, {k: v for k, v in load_json(f).items() if k != 'laugh'})
        self.assertTrue(self.take()[0])
        self.assertIsNotNone(fj.memory(self.p)[-1]['chosen'])

    def test_switched_off(self):
        self.cfg['fun_score'] = False
        self.ask(entry_())
        self.assertNotIn('laugh', load_json(fj.folder(self.p) / 'asked.json'))
        self.assertTrue(self.take()[0])


def entry_():
    from tests.test_funjokes import entry
    return entry()


class TheHelperText(unittest.TestCase):
    """The helpers hear nothing about him, and nothing in their text is a scene of his."""
    def test_the_strangers_file(self):
        t = (ROOT / '.claude' / 'agents' / 'editkaro-viewer.md').read_text(encoding='utf-8')
        for p in ALL:
            self.assertIn(f'- **{p}**', t)
        for w in st.WORDS:
            self.assertIn(f'- **`{w}`**', t)
        for x in ('HARD TO HEAR', 'THE SAME LOOK AGAIN', 'ALSO ADDED', 'ADDED THINGS', '"instead"', '"would_send"', '"leave_at"', '"waits"'):
            self.assertIn(x, t)
        self.assertNotRegex(t, r'(?i)\bscore\b|out of ten|loved\.json|the owner')
        example = json.loads(t.split('```json')[1].split('```')[0])
        asked = {'seconds': 600, 'things': [{'id': i, 'joke': i != 'M3'} for i in ('U4', 'J2', 'M3')]}
        self.assertEqual(st.check(example, asked), [])                                         # (the example in the text is an answer code takes)


if __name__ == '__main__':
    unittest.main()
