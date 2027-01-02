"""EK-045 phase 2: three ideas for a written joke, a judge who isn't told whose they are, "none" as an answer, a rebuild that never asks again, one idea = as before
letter by letter, and the jokes he praised or refused on the watch page. Made-up Ramayan jokes; no internet, no model, never his own library.

    python run.py test
"""
import argparse
import contextlib
import copy
import io
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funfill, funjokes as fj, funnow, watchpage as wp  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_fun import Work  # noqa: E402

SAID = 'Hanuman jumps over the big blue sea today. He burns the whole of Lanka with his tail. Then the monkeys build a bridge of stones.'
IDEAS = [{'idea': 'the sea wants a toll', 'text': 'Toll: 40 rupaye', 'design': 'bill', 'data': {'rows': [['Samudra paar', '40']], 'total': '40'}},
         {'idea': 'what the crocodile thinks', 'text': 'Magarmachh: ye kya tha?'},
         {'idea': 'the best picture with a dry line', 'kind': 'freeze', 'text': 'Visa nahi laga.'}]


def entry(i='U1', say='sea', ideas=IDEAS, **more):
    return {'id': i, 'kind': 'joke', 'anchor': {'line': 'L1', 'say': say}, 'after': 0.2, 'item': 'dhol', 'why': 'the leap is the best moment', 'happens': 'Hanuman leaps over the sea in one go',
            'versions': copy.deepcopy(ideas), **more}


class Jokes(Work):
    def setUp(self):
        super().setUp()
        self.cfg, self.out = {}, io.StringIO()
        self.p = self.dir / 'output' / 'stream-lanka6-10min'
        (self.p / 'transcript').mkdir(parents=True)
        for q in (mock.patch.object(fj, 'settings', lambda: self.cfg), mock.patch.object(fj, 'OUTPUT', self.dir / 'output'), mock.patch.object(fj, 'project_dir', lambda n: self.dir / 'output' / n),
                  mock.patch.object(funnow, 'settings', lambda: {}), mock.patch.object(funnow, 'OUTPUT', self.dir / 'output'), mock.patch.object(wp, 'settings', lambda: {}),
                  mock.patch('editkaro.funlib.used', lambda *a: None), mock.patch('editkaro.heardnames.rows', lambda about=None: []), mock.patch('sys.stdout', self.out)):
            q.start()
            self.addCleanup(q.stop)
        self.row('dhol', kind='sound', path=str(self.dir / 'dhol.wav'), s=1.0)
        self.words, lines, t, i = [], [], 10.0, 0
        for n, line in enumerate(SAID.split('. '), 1):
            ws = [{'w': w, 's': round(t + 0.5 * k, 2), 'e': round(t + 0.5 * k + 0.45, 2)} for k, w in enumerate(line.split())]
            lines.append({'n': n, 'i0': i, 'i1': i + len(ws) - 1, 's': ws[0]['s'], 'e': ws[-1]['e'], 'text': line})
            self.words, i, t = self.words + ws, i + len(ws), t + 10
        save_json(self.p / 'transcript' / 'words.json', self.words)
        save_json(self.p / 'transcript' / 'sentences.json', lines)
        save_json(self.p / 'project.json', {'name': self.p.name, 'stream': {'from': 'stream-lanka6', 'title': 'Setu', 'story': 'One monkey against an island.',
                                                                            'scenes': [{'range': [0, 19], 'what': 'The leap'}, {'range': [19, 60], 'what': 'The fire'}]}})
        self.tl = {'duration': 60.0, 'fps': '25/1', 'frames': 1500, 'width': 320, 'height': 180, 'gaming': {'webcam': None}, 'markers': [], 'zooms': [],
                   'media': {'m1': {'path': str(self.dir / 'gone.mp4'), 'duration': 60.0, 'fps': '25/1'}},
                   'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': 60.0, 'rec_in': 0.0, 'rec_out': 60.0, 'rec_f': 0, 'len_f': 1500, 'rec_range': [0.0, 60.0]}], 'V2': []}}
        save_json(self.p / 'timeline.json', self.tl)

    def plan(self, *items):
        save_json(self.p / 'polish.json', {'fun': list(items)})
        return load_json(self.p / 'polish.json')

    def check(self, *items):
        return fun.check(self.p, self.plan(*items), self.tl, fj.anchors(self.p, self.tl, self.words), self.words)

    def jobs(self, *items):
        return fun.resolve(self.p, self.plan(*items), self.tl, fj.anchors(self.p, self.tl, self.words), self.words)

    def ask(self, *items):
        self.plan(*items)
        said = fj.ask(self.p)
        return said, ((fj.folder(self.p) / 'judge-input.txt').read_text(encoding='utf-8') if said else '')

    def answer(self, **picks):
        """The judge's answer: the text of the idea it takes, or 'none'. -> what take() says"""
        asked, out = load_json(fj.folder(self.p) / 'asked.json')['moments'], []
        save_json(fj.folder(self.p) / 'judge.json', {'moments': {m: {'pick': 'none' if (t := picks[q['id']]) == 'none' else fj.LETTERS[q['texts'].index(t)], 'why': 'because the sea is so big there', 'laugh': 'smiled'}
                                                                 for m, q in asked.items()}})
        self.assertTrue(fj.take(self.p, out.append), out)
        return '\n'.join(out)

    def command(self, *args):
        self.out.seek(0)
        self.out.truncate()
        with mock.patch.object(sys, 'argv', ['fun', *args]):
            fun.main()
        return self.out.getvalue()


class TheIdeas(Jokes):
    def test_nobody_chose_yet(self):
        jobs, problems, _ = self.jobs(entry())
        self.assertEqual(jobs, [])
        self.assertIn('nobody chose among the ideas yet: python run.py fun stream-lanka6-10min --judge', problems[0])
        self.assertEqual(len(self.check(entry())[0]), 1)                                      # (every idea can be built: only the judge is missing)

    def test_what_is_wrong_with_ideas(self):
        a, b, c = IDEAS
        for change, say in ((dict(versions=[a]), '2 to 4 ideas'), (dict(versions='x'), '2 to 4 ideas'), (dict(happens=''), '"happens" is missing'), (dict(text='Ram Ram'), '"text" belongs into each'),
                            (dict(versions=[a, {**b, 'text': ''}]), 'idea 2: "text" is missing'), (dict(versions=[a, {**b, 'idea': ''}]), 'idea 2: "idea" is missing'),
                            (dict(versions=[a, {**b, 'kind': 'meme'}]), 'only a written joke has ideas'), (dict(versions=[a, {**b, 'anchor': {}}]), 'belongs to the moment'),
                            (dict(versions=[b, {'idea': 'somebody in the water', 'text': 'Magarmachh: ye kya tha'}]), 'same joke in other words')):
            self.assertIn(say, ' '.join(self.check({**entry(), **change})[0]), change)

    def test_an_idea_that_cannot_be_built_is_told_before_the_judge(self):
        bad = [IDEAS[0], IDEAS[2], {**IDEAS[1], 'text': 'x' * 61}]
        self.assertIn('longer than', ' '.join(self.check(entry(ideas=bad))[0]))
        with self.assertRaises(SystemExit):
            self.ask(entry(ideas=bad))

    def test_the_note_about_one_idea(self):
        one = {'id': 'U1', 'kind': 'joke', 'text': 'Jai Shri Ram', 'item': 'dhol', 'anchor': {'line': 'L1', 'say': 'sea'}}
        self.assertIn('one idea only: U1', ' '.join(self.check(one)[1]))
        self.assertNotIn('one idea only', ' '.join(self.check({**one, 'running': True})[1]))
        self.cfg['joke_versions'] = 1
        self.assertNotIn('one idea only', ' '.join(self.check(one)[1]))


class AsBefore(Jokes):
    """Settings "joke_versions": 1, and every plan without ideas: letter by letter what it was."""
    ONE = {'id': 'U1', 'kind': 'joke', 'text': 'Jai Shri Ram', 'item': 'dhol', 'anchor': {'line': 'L1', 'say': 'sea'}}

    def test_a_plan_without_ideas_is_not_touched(self):
        items = [self.ONE, {'id': 'U2', 'kind': 'flash', 'anchor': {'line': 'L2'}}]
        got, problems, notes = fj.settle(self.p, items)
        self.assertIs(got, items)
        self.assertEqual((problems, notes), ([], []))
        now = json.dumps(self.jobs(*items), default=str)
        with mock.patch.object(fj, 'settle', lambda p, items, k=None: (items, [], [])):
            self.assertEqual(json.dumps(self.jobs(*items), default=str), now)

    def test_the_writers_input(self):
        def text():
            return '\n'.join(fun.lines(self.p, self.tl))
        three = text()
        self.assertIn('THREE IDEAS FOR A WRITTEN JOKE', three)
        with mock.patch.object(fj, 'lines', lambda *a: []):
            before = text()
        self.cfg['joke_versions'] = 1
        self.assertEqual(text(), before)
        self.cfg['joke_versions'] = 2
        self.assertIn('TWO IDEAS FOR A WRITTEN JOKE', text())
        self.cfg['joke_versions'] = 3
        save_json(self.p / 'project.json', {'stream': {'from': 'lanka'}, 'gaming_kind': 'walkthrough'})      # (made for the way through the game: as before)
        self.assertNotIn('IDEAS FOR A WRITTEN JOKE', text())

    def test_switched_off_again(self):
        self.cfg['joke_versions'] = 1
        jobs, problems, _ = self.jobs(entry())
        self.assertEqual(([j['text'] for j in jobs], problems), (['Toll: 40 rupaye'], []))    # (the writer's first)
        with self.assertRaises(SystemExit):
            self.command(self.p.name, '--judge')

    def test_what_the_setting_may_be(self):
        for v, n in ((3, 3), ('2', 2), (1, 1), (0, 1), (9, 4), (False, 1), (None, 1), ('off', 1)):
            self.cfg['joke_versions'] = v
            self.assertEqual(fj.wanted(), n, v)


class TheInput(Jokes):
    def test_what_the_judge_read_before(self):
        """Settings "joke_stranger": false: the judge is told what happens, letter by letter as before EK-052."""
        self.cfg['joke_stranger'] = False
        fj.keep('Lanka ka bijli bill', True, 'this one is very good', moment='Lanka burns')
        said, text = self.ask(entry())
        self.assertIn('1 moments with 3 ideas', said)
        for x in ('what happens: Hanuman leaps over the sea', 'THE SCENE: The leap', 'said before: "Hanuman jumps over the big blue sea today"', 'said after: "He burns the whole', 'One monkey against an island', 'the picture stops, grey',
                  'a printed bill', 'the sound with it: dhol', '"Visa nahi laga."', 'judge-1.jpg'):
            self.assertIn(x, text)
        for x in ('the sea wants a toll', 'dry line', 'best moment', 'bijli', 'very good', 'liked', 'EK-045'):      # (what the writer thought, and what he likes)
            self.assertNotIn(x, text)
        self.assertTrue((fj.folder(self.p) / 'judge-1.jpg').exists())                          # (black without the recording: it still goes on)
        self.assertEqual(text.splitlines()[5:9], ['', 'THE SCENE: The leap', '', 'M1  0:13  what happens: Hanuman leaps over the sea in one go'])

    def test_the_judge_is_a_stranger(self):
        said, text = self.ask(entry())
        for x in ('the last words heard: "Hanuman jumps over the big blue sea', 'PICTURES: ', 'judge-1.jpg', '"Visa nahi laga."', 'a printed bill', 'the sound with it: dhol', 'M1  0:13\n'):
            self.assertIn(x, text)
        for x in ('what happens', 'leaps', 'in one go', 'THE SCENE', 'The leap', 'THE VIDEO', 'One monkey against', 'said after', 'burns', 'the sea wants a toll', 'best moment', 'liked'):
            self.assertNotIn(x, text)
        self.assertEqual(load_json(fj.folder(self.p) / 'asked.json')['moments']['M1']['happens'], 'Hanuman leaps over the sea in one go')      # (it stays for the editor)

    def test_a_line_of_the_game_nobody_can_make_out(self):
        """EK-053: the judge reads at that moment that a viewer doesn't hear the line; measured where the joke will stand; without a sound to measure nothing changes."""
        before = self.ask(entry())[1]
        seen = []
        with mock.patch('editkaro.gameheard.for_entries', lambda p, tl, some, plan=(): seen.extend(some) or {'U1': 'HARD TO HEAR: the game\'s line just before this ("Come back!") is 24 dB under the room\'s talk'}):
            text = self.ask(entry())[1]
        self.assertEqual([x['id'] for x, _ in seen], ['U1'])
        self.assertAlmostEqual(seen[0][1], 13.6, delta=0.6)
        self.assertIn('    HARD TO HEAR: the game\'s line just before this ("Come back!")', text)
        self.assertEqual('\n'.join(ln for ln in text.splitlines() if 'HARD TO HEAR' not in ln).split(), before.split())

    def test_what_a_character_of_the_game_said_just_before(self):
        before = self.ask(entry())[1]
        with mock.patch('editkaro.gameheard.spoken', lambda p, tl: [(1.0, 3.0, 'Long ago.'), (10.5, 13.0, 'Who let the monkey in?')]):
            text = self.ask(entry())[1]
        self.assertIn('    in the game just before: "Who let the monkey in?"', text)
        self.assertNotIn('Long ago', text)
        self.assertEqual('\n'.join(ln for ln in text.splitlines() if 'in the game just before' not in ln).split(), before.split())

    def test_the_writer_hears_whom_the_judge_is(self):
        with mock.patch.object(fj, 'stranger', lambda: False):
            before = fj.lines(self.p)
        now = fj.lines(self.p)
        self.assertEqual(now[:len(before)], before)
        self.assertEqual(len(now), len(before) + 1)
        self.assertIn('A JOKE IS FOR THE VIEWER', now[-1])
        self.cfg['joke_versions'] = 1                                                          # (one idea, no judge: nothing about him)
        self.assertEqual(fj.lines(self.p), [])

    def test_the_order_is_mixed_and_even(self):
        got = fj.orders([3] * 12, 'x')
        self.assertEqual(got, fj.orders([3] * 12, 'x'))
        for a in range(0, 12, 3):
            for spot in range(3):
                self.assertEqual({o[spot] for o in got[a:a + 3]}, {0, 1, 2})
        self.assertEqual([sorted(o) for o in fj.orders([2, 3, 4], 'y')], [[0, 1], [0, 1, 2], [0, 1, 2, 3]])
        self.assertEqual(len({str(fj.orders([3] * 3, s)) for s in 'abcdefgh'}) > 1, True)

    def test_a_trend_is_told_by_its_use_only(self):
        with mock.patch.object(funnow, 'by_id', lambda i: {'id': 'N3', 'name': 'x', 'how': 'He says it calmly while the house burns'}), mock.patch.object(funnow, 'check', lambda jobs: ([], [])):
            text = self.ask(entry(ideas=[*IDEAS[:2], {'idea': 'what all say now', 'text': 'Lanka lag gayi', 'now': 'N3', 'why': 'it fits'}]))[1]
        self.assertIn('people say this a lot right now, like this: He says it calmly', text)
        self.assertNotIn('N3', text)

    def test_the_judge_is_told_every_word_a_viewer_reads(self):
        told = lambda text, design, **data: fj.shown({'kind': 'joke', 'text': text, 'design': design, 'data': data})
        self.assertIn('big: 500 metre', told('Bhagwan ne pair diye hain', 'navi', big='500 metre', way='on'))
        self.assertIn('small: Lanka khaali thi', told('Khandaani chor', 'trophy', small='Lanka khaali thi'))
        self.assertIn('sum: 0', told('10 baan ka bill', 'bill', rows=[['Baan', '10']], sum='0'), '"0" is not said by "10"')
        self.assertIn('name: Hanuman', told('Hanuman hoon, taxi nahi', 'rating', stars=1, name='Hanuman'))
        self.assertNotIn('small:', told('Lanka: Khatam', 'line', small='Lanka', big='Khatam'), 'what the text says already is not said twice')

    def test_a_bar_that_empties_and_a_clock_that_races(self):
        told = lambda text, design, **data: fj.shown({'kind': 'joke', 'text': text, 'design': design, 'data': data})
        self.assertIn('a bar that drains from 100% to 3%', told('Himmat: 3%', 'meter', **{'value': 3, 'from': 100}))
        self.assertIn('a bar that fills', told('Himmat: 3%', 'meter', value=3))
        self.assertIn('red digits that race down from 120:00 to 5:00', told('Samay', 'clock', seconds=7200, fast=6900))
        self.assertIn('red digits that run down', told('Samay', 'clock', seconds=60))
        self.assertIn('a bar that fills', told('Himmat', 'meter', **{'value': 'bahut', 'from': 100}), 'nonsense in the data stops nothing')

    def test_nothing_to_judge(self):
        self.assertIsNone(self.ask(AsBefore.ONE)[0])


class TheAnswer(Jokes):
    def test_the_idea_it_takes_is_built(self):
        self.ask(entry())
        self.assertIn('1 of 1 moments have their joke', self.answer(U1='Visa nahi laga.'))
        jobs, problems, _ = self.jobs(entry())
        self.assertEqual((problems, [(j['kind'], j['text'], j['id']) for j in jobs]), ([], [('freeze', 'Visa nahi laga.', 'U1')]))
        self.assertEqual(self.check(entry())[0], [])
        self.assertFalse((fj.folder(self.p) / 'asked.json').exists())

    def test_a_rebuild_never_asks_again(self):
        self.ask(entry())
        self.answer(U1='Magarmachh: ye kya tha?')
        for other in (entry(), entry('U9'), entry(ideas=IDEAS[::-1]), entry(after=0.7), entry(item=None, sound=False), entry(ideas=[IDEAS[0], {**IDEAS[1], 'text': 'Magarmachh: yeh kya tha?'}, IDEAS[2]])):
            self.assertEqual(fj.open_ones(self.p, [other]), [], other)
            self.assertTrue(fj.settle(self.p, [other])[0][0]['text'].startswith('Magarmachh'), other)
        new = entry(ideas=[*IDEAS[:2], {'idea': 'the bill of the tail', 'text': 'Poonchh ka petrol'}])
        self.assertEqual(len(fj.open_ones(self.p, [new])), 1)                                 # (a new idea: that is another question)

    def test_a_joke_that_only_moved_a_little_keeps_its_answer(self):
        """EK-055: on another word of the same picture, less than 5 seconds away: three of them cost a whole helper."""
        mine = [*IDEAS[:2], {'idea': 'the best picture with a dry line', 'text': 'Visa nahi laga.'}]
        at = lambda say, line='L1', **more: entry(anchor={'line': line, 'say': say}, **{'ideas': mine, **more})
        self.ask(at('Hanuman'))                            # (the word ends at 10.45)
        self.answer(U1='Visa nahi laga.')
        self.assertEqual(fj.memory(self.p)[0]['rec'], 10.65)
        for other in (at('sea'), at('today', after=1.0), at('Hanuman', after=3.0)):
            self.assertEqual(fj.open_ones(self.p, [other]), [], other['anchor'])
            self.assertEqual(self.jobs(other)[0][0]['text'], 'Visa nahi laga.')
        self.assertEqual(len(fj.open_ones(self.p, [at('tail', 'L2')])), 1)                    # (another moment, ten seconds on)
        self.assertEqual(len(fj.open_ones(self.p, [at('sea', ideas=[*IDEAS[:2], {'idea': 'the bill of the tail', 'text': 'Poonchh ka petrol'}])])), 1)      # (another idea)
        cut = lambda *pieces: {**self.tl, 'tracks': {'V1': [{'media': 'm1', 'src_in': a, 'src_out': b, 'rec_f': f, 'len_f': round((b - a) * 25), 'rec_range': [a, b], 'rec_in': f / 25, 'rec_out': f / 25 + b - a}
                                                            for f, a, b in pieces], 'V2': []}}
        for tl, asks in ((cut((0, 5.0, 60.0)), 0), (cut((0, 0.0, 10.8), (270, 10.8, 60.0)), 0), (cut((0, 0.0, 10.8), (270, 11.2, 60.0)), 1)):      # (shorter before it; a piece that runs on; a cut between the two)
            save_json(self.p / 'timeline.json', tl)
            self.assertEqual(len(fj.open_ones(self.p, [at('sea')])), asks)
        rows = [{k: v for k, v in r.items() if k != 'rec'} for r in fj.memory(self.p)]
        save_json(self.p / 'timeline.json', self.tl)
        save_json(fj.folder(self.p) / 'judged.json', {'rows': rows})                          # (an answer from before: asked again, as it was)
        self.assertEqual(len(fj.open_ones(self.p, [at('sea')])), 1)

    def test_none_leaves_the_moment_alone_and_the_second_none_is_the_end(self):
        self.ask(entry())
        said = self.answer(U1='none')
        self.assertIn('one more try', said)
        jobs, problems, notes = self.jobs(entry())
        self.assertEqual((jobs, problems), ([], []))
        self.assertIn('without a joke', ' '.join(notes))
        again = entry(ideas=[{'idea': 'a', 'text': 'Samudra: agli baar batana'}, {'idea': 'the wind', 'text': 'Papa ka jet'}])
        self.assertEqual(len(fj.open_ones(self.p, [again])), 1)
        self.ask(again)
        self.assertNotIn('one more try', self.answer(U1='none'))
        third = entry(ideas=[{'idea': 'fish', 'text': 'Machhli ne dekha'}, {'idea': 'boat', 'text': 'Naav wala berozgaar'}])
        self.assertEqual((fj.open_ones(self.p, [third]), self.jobs(third)[0]), ([], []))
        self.assertEqual(len(fj.open_ones(self.p, [entry(anchor={'line': 'L2', 'say': 'tail'})])), 1)      # (another moment has its own two)

    def test_what_nobody_gets_is_out(self):
        for n, word in enumerate(("I don't get it", 'I don\u2019t get it.', 'i dont get it')):
            say, line = ('today', 'tail', 'stones')[n], {'line': f'L{n + 1}'}
            self.ask(entry(anchor={**line, 'say': say}))
            save_json(fj.folder(self.p) / 'judge.json', {'moments': {'M1': {'pick': word, 'why': 'who is meant by the toll here?'}}})
            out = []
            self.assertTrue(fj.take(self.p, out.append), out)
            self.assertIn("I don't get it: who is meant", out[1])
            self.assertIn('not understood: U1', '\n'.join(out))
            self.assertIn('one more try', '\n'.join(out))                                      # (counts as "none")
            self.assertEqual(self.jobs(entry(anchor={**line, 'say': say}))[:2], ([], []))
        self.assertEqual([r.get('lost') for r in fj.memory(self.p)], [True] * 3)
        self.ask(entry(ideas=IDEAS[:2]))
        self.answer(U1='none')
        self.assertNotIn('lost', fj.memory(self.p)[-1])

    def test_judged_once_more(self):
        two = [entry(), entry('U2', anchor={'line': 'L2', 'say': 'tail'}, item=None, sound=False, ideas=[{'idea': 'a', 'text': 'Poonchh ka petrol'}, {'idea': 'b', 'text': 'Fire brigade kahan hai'}])]
        self.ask(*two)
        self.answer(U1='Visa nahi laga.', U2='none')
        self.assertIn('nothing to judge', self.command(self.p.name, '--judge'))
        said = self.command(self.p.name, '--judge', '--again', 'U1')
        self.assertIn('1 earlier answers laid aside', said)
        self.assertIn('1 moments with 3 ideas', said)
        self.assertEqual([r['id'] for r in fj.memory(self.p)], ['U2'])
        self.answer(U1='none')
        self.assertIn('2 earlier answers laid aside', self.command(self.p.name, '--judge', '--again'))
        self.assertEqual(len(load_json(fj.folder(self.p) / 'asked.json')['moments']), 2)
        self.assertEqual(len(list(fj.folder(self.p).glob('judged-before-*.json'))), 2)        # (nothing is lost)
        with self.assertRaises(SystemExit):
            self.command(self.p.name, '--judge', '--again', 'U9')

    def test_a_wrong_answer_goes_back(self):
        self.ask(entry())
        f = fj.folder(self.p) / 'judge.json'
        for doc, say in (({}, 'the file needs'), ({'moments': {}}, 'M1 has no answer'), ({'moments': {'M1': {'pick': 'D', 'why': 'it is the funniest'}}}, 'one of A, B, C'),
                         ({'moments': {'M1': {'pick': 'A'}}}, '"why" is missing'), ({'moments': {'M1': {'pick': 'A', 'why': 'it is the funniest'}, 'M7': {}}}, 'M7 is not in the input')):
            save_json(f, doc)
            said = []
            self.assertFalse(fj.take(self.p, said.append))
            self.assertIn(say, said[0])
            self.assertIn('SAME helper', said[0])
        f.write_text('{"moments": ', encoding='utf-8')
        self.assertFalse(fj.take(self.p, said.append))
        self.assertEqual(fj.memory(self.p), [])

    def test_a_habit_is_told(self):
        asked = {f'M{n}': {'id': f'U{n}', 't': n, 'place': f'w{n}', 'line': 'L1', 'after': 0.0, 'happens': 'x', 'signs': ['a', 'b'], 'texts': ['a', 'b']} for n in range(1, 11)}
        save_json(fj.folder(self.p) / 'asked.json', {'moments': asked})
        save_json(fj.folder(self.p) / 'judge.json', {'moments': {m: {'pick': 'A', 'why': 'this one is the funniest', 'laugh': 'laughed'} for m in asked}})
        said = []
        fj.take(self.p, said.append)
        self.assertIn('more a habit than a choice', '\n'.join(said))

    def test_the_command_asks_and_then_takes(self):
        self.plan(entry())
        self.assertIn('Start ONE fresh editkaro-joke-judge', self.command(self.p.name, '--judge'))
        q = load_json(fj.folder(self.p) / 'asked.json')['moments']['M1']
        save_json(fj.folder(self.p) / 'judge.json', {'moments': {'M1': {'pick': fj.LETTERS[q['texts'].index('Toll: 40 rupaye')], 'why': 'the sea as a toll road', 'laugh': 'laughed'}}})
        self.assertIn('Toll: 40 rupaye', self.command(self.p.name, '--judge'))
        self.assertIn('nothing to judge', self.command(self.p.name, '--judge'))

    def test_what_is_kept_as_used_and_on_the_video_is_the_chosen_one(self):
        self.ask(entry())
        self.answer(U1='Toll: 40 rupaye')
        t = {**self.tl, 'tracks': {**self.tl['tracks'], 'V6': [{'graphic': 'fun', 'id': 'U1', 'rec_f': 300, 'len_f': 50}]}}
        save_json(self.p / 'timeline.json', t)
        self.assertEqual([(j['text'], j['design'], j['a'], j['b']) for j in fj.written(self.p)], [('Toll: 40 rupaye', 'bill', 12.0, 14.0)])


class TheLibrary(Jokes):
    def test_a_sound_that_only_an_idea_has_stays_and_is_noted(self):
        self.plan(entry(ideas=[*IDEAS[:2], {**IDEAS[2], 'item': 'shankh'}]))
        with mock.patch.object(funfill, 'OUTPUT', self.dir / 'output'):
            self.assertEqual(set(funfill.in_work()), {'dhol', 'shankh'})
        self.row('shankh', kind='sound', path=str(self.dir / 'shankh.wav'), s=1.0)
        self.ask(entry(ideas=[*IDEAS[:2], {**IDEAS[2], 'item': 'shankh'}]))
        self.answer(U1='Visa nahi laga.')
        out = []
        with mock.patch('editkaro.funlib.taken_out', lambda p, items: out.extend(x['item'] for x in items)), mock.patch.object(fun, 'project_dir', lambda n: self.dir / 'output' / n):
            self.assertIn('out of the video: U1', self.command(self.p.name, '--out', 'U1'))
        self.assertEqual((out, load_json(self.p / 'polish.json')['fun']), (['shankh'], []))


class HisWords(Jokes):
    """Praise and refusal from the watch page, in his own words."""

    def setUp(self):
        super().setUp()
        self.plan({'id': 'U1', 'kind': 'joke', 'text': 'Toll: 40 rupaye', 'happens': 'Hanuman leaps over the sea', 'anchor': {'line': 'L1', 'say': 'sea'}},
                  {'id': 'U2', 'kind': 'joke', 'text': 'Lanka ka bijli bill', 'design': 'bill', 'anchor': {'line': 'L2', 'say': 'Lanka'}},
                  {'id': 'U3', 'kind': 'meme', 'item': 'duck', 'anchor': {'line': 'L3'}})
        self.tl['tracks']['V6'] = [{'graphic': 'fun', 'id': i, 'rec_f': f, 'len_f': 50} for i, f in (('U1', 350), ('U2', 625), ('U3', 800))]      # 14, 25 and 32 s
        save_json(self.p / 'timeline.json', self.tl)
        (self.p / 'storyboard' / 'stills').mkdir(parents=True)
        for n in (1, 2):
            (self.p / 'storyboard' / 'stills' / f'B{n:03d}.jpg').write_bytes(b'picture')
        save_json(self.p / 'storyboard' / 'beats.json', {'beats': [{'n': 1, 't': 14.0, 'what': [], 'ids': ['fun-U1'], 'line': 'L1'}, {'n': 2, 't': 25.0, 'what': [], 'ids': ['fun-U1', 'fun-U2'], 'line': 'L2'}]})

    def send(self, text='', cards=None):
        with mock.patch.object(wp, 'stamp', lambda p: 'x'), mock.patch.object(wp, 'duration', lambda p: 60.0):
            wp.keep(self.p, text, cards=cards)
        return self.told()

    def told(self):
        return '\n'.join(wp.told(self.p))

    def liked(self):
        return {r['text']: r['liked'] for r in fj.loved()}

    def test_a_line_with_its_time(self):
        said = self.send('0:15 haha this is very good\n0:26 not funny, remove it\n0:32 I love this duck')
        self.assertEqual(self.liked(), {'Toll: 40 rupaye': True, 'Lanka ka bijli bill': False, 'duck': True})      # (EK-053: a clip too)
        self.assertEqual([r.get('clip') for r in fj.loved()], [None, None, 'duck'])
        got = fj.loved()[0]
        self.assertEqual((got['why'], got['project'], got['at'], got['joke'], got['by']), ('haha this is very good', self.p.name, '0:14', 'U1', 'the watch page'))
        self.assertIn('Hanuman leaps over the sea; he said: "Hanuman jumps', got['moment'])
        self.assertIn('kept as a joke he liked: J1 "Toll: 40 rupaye"', said)
        self.assertIn('kept as a joke he refused: J2', said)

    def test_what_code_cannot_tell_waits(self):
        said = self.send('0:15 it is good but the font is bad\n0:26 add something funny about the monkey')
        self.assertEqual(self.liked(), {'Toll: 40 rupaye': None, 'Lanka ka bijli bill': None})
        self.assertIn('praise or refusal? One of: python run.py fun --loved --set J1 liked', said)
        self.assertNotIn('Toll', '\n'.join(fj.lines()))                                       # (the writer never reads a guess)
        self.command('--loved', '--set', 'J1', 'liked')
        self.assertIs(self.liked()['Toll: 40 rupaye'], True)
        self.assertIn('liked: "Toll: 40 rupaye"', '\n'.join(fj.lines()))
        self.command('--loved', '--set', 'J1', 'refused')
        self.assertIn('kept as a joke he refused: J1', self.told())                           # (told again: as it stands now, never read a second time)
        self.assertIs(self.liked()['Toll: 40 rupaye'], False)

    def test_after_a_clean_up_a_note_still_finds_its_joke(self):
        self.tl['stops'] = [{'id': 'U4', 'f': 500, 'len_f': 250, 'path': str(self.dir / 'deleted.mp4')}]      # (its file is gone, the finished video has its 10 seconds)
        save_json(self.p / 'timeline.json', self.tl)
        self.send('0:36 not funny')
        self.assertEqual(self.liked(), {'Lanka ka bijli bill': False})

    def test_a_card_and_a_joke_by_its_words(self):
        self.send(cards={'1': 'mast hai'})
        self.assertEqual(self.liked(), {'Toll: 40 rupaye': True})
        self.send(cards={'2': 'hasi nahi aayi'})                                              # (two jokes on this card: which one?)
        self.assertEqual(self.liked()['Lanka ka bijli bill'], None)
        self.send('The joke "Lanka ka bijli bill" is brilliant')
        self.assertEqual(self.liked(), {'Toll: 40 rupaye': True, 'Lanka ka bijli bill': True})

    def test_nothing_about_a_joke_keeps_nothing(self):
        said = self.send('0:14 the music is too loud here\n0:45 this fight is great\nplease make it shorter')
        self.assertEqual(fj.loved(), [])
        self.assertNotIn('joke', said)

    def test_out_never_comes_back(self):
        self.send('0:15 very good')
        self.command('--loved', '--out', 'J1')
        self.assertEqual(self.liked(), {})
        self.send('0:15 very good')
        self.assertEqual(self.liked(), {})
        self.assertIn('no written joke', self.command('--loved'))

    def test_his_feedback_is_never_lost(self):
        with mock.patch.object(fj, 'from_page', side_effect=RuntimeError('no room')):
            said = self.send('0:15 very good')
        self.assertIn('  0:15 very good', said)
        self.assertIn('could not be kept by itself (RuntimeError: no room)', said)
        self.assertIn('kept as a joke he liked: J1', self.told())                             # (the next look tries again)

    def test_switched_off_nothing_is_kept(self):
        self.cfg['joke_versions'] = 1
        self.assertNotIn('joke', self.send('0:15 very good'))
        self.assertFalse(fj.loved_file().exists())
        self.assertNotIn('jokes', load_json(wp.path_of(self.p))['feedback'][0])

    def test_by_hand(self):
        self.assertIn('kept: J1', self.command('--loved', '--add', 'Pushpak: fuel khatam', '--why', 'I laughed so much', '--moment', 'the chariot falls'))
        self.command('--loved', '--add', 'Setu ka EMI', '--why', 'nobody gets this', '--refused')
        text = self.command('--loved')
        for x in ('1 liked, 1 refused', 'the moment: the chariot falls', '"I laughed so much"', 'J2 refused: "Setu ka EMI"'):
            self.assertIn(x, text)
        with self.assertRaises(SystemExit):
            self.command('--loved', '--add', 'Setu ka EMI')                                   # (never without his words)
        with self.assertRaises(SystemExit):
            self.command('--loved', '--set', 'J1', 'maybe')
        L = '\n'.join(fj.lines())
        self.assertIn('liked: "Pushpak: fuel khatam" when the chariot falls -> he: "I laughed so much"', L)
        self.assertIn('REFUSED: "Setu ka EMI"', L)

    def test_the_tone_of_his_notes(self):
        for text, want in (('haha', True), ('best one 😂', True), ('bahut badhiya', True), ('not bad', True), ('keep it', True), ('मज़ा आ गया', True), ('not funny', False), ('isko hata do', False), ('bekar hai', False),
                           ('remove this', False), ("I don't like this one", False), ('मज़ा नहीं आया', False), ('good, but it is boring', None), ('make it funny', None), ('the game is slow here', ''), ('too long', ''),
                           ('remove the noise in the background', '')):
            self.assertIs(fj.tone(text), want, text) if want != '' else self.assertEqual(fj.tone(text), '', text)


class TheHelper(unittest.TestCase):
    def test_it_is_told_nothing(self):
        text = (ROOT / '.claude' / 'agents' / 'editkaro-joke-judge.md').read_text(encoding='utf-8')
        self.assertIn('tools: Read, Write\n', text)
        for x in ('the owner', 'loved.json', 'bystander', 'praised', 'Aman'):
            self.assertNotIn(x, text)
        for x in ("I don't get it", 'Nobody explains the moment to you'):
            self.assertIn(x, text)

    def test_the_project_file_that_helpers_see_says_nothing_about_what_he_likes(self):
        ours = '\n'.join(ln for ln in (ROOT / 'CLAUDE.md').read_text(encoding='utf-8').splitlines() if 'joke' in ln.lower())
        self.assertNotRegex(ours, re.compile('blood group|chai positive|kanoon|bike wala', re.I))


if __name__ == '__main__':
    unittest.main()
