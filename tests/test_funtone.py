"""EK-053, the writer's part: what a video lives from stands first in the editor's input and is counted at the check, cheeky jokes are jokes like any other (and none with
"adult_humour": false), a joke that goes out with nothing in its place is told, a design that comes too often too, and the cheeky set of the library. Made-up
Ramayan jokes; no internet, no model, never his own library.

    python run.py test
"""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funfetch, funfill, funlib, funmend, funnow, funstart as fs, funtone, lookfirst  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_funjokes import IDEAS, Jokes, entry  # noqa: E402

WHY = 'Shurpanakha flirts with two brothers from start to end'


def joke(i, say, text, **more):
    return {'id': i, 'kind': 'joke', 'text': text, 'item': 'dhol', 'anchor': {'line': 'L1', 'say': say}, **more}


class Tone(Jokes):
    def setUp(self):
        super().setUp()
        for q in (mock.patch.object(funtone, 'settings', lambda: self.cfg), mock.patch.object(funtone, 'project_dir', lambda n: self.dir / 'output' / n),
                  mock.patch.object(funfill, 'cheeky_due', lambda: self.due), mock.patch.object(funfill, 'start_process', lambda *a: self.started.append(a))):
            q.start()
            self.addCleanup(q.stop)
        self.due, self.started = False, []

    def tone(self, *words):
        return self.command(self.p.name, '--tone', *words, '--why', WHY, '--lines', 'L1', 'L3')

    def notes(self, *items):
        problems, notes = self.check(*items)
        return '\n'.join(problems), '\n'.join(notes)


class WhatItLivesFrom(Tone):
    def test_it_is_asked_for_until_somebody_wrote_it_down(self):
        self.assertIn('FIRST OF ALL, THE TONE', '\n'.join(fun._lines_free(self.p, self.tl, 'on')).splitlines()[0])
        self.assertIn('nobody wrote down what this video lives from', self.notes(joke('U1', 'sea', 'Toll de do'))[1])
        self.assertIn('lives from adult + roast', self.tone('adult', 'roast'))
        first = fun._lines_free(self.p, self.tl, 'on')[0]
        self.assertIn('THE TONE of this video: adult + roast', first)
        self.assertIn(WHY, first)
        self.assertIn('L1, L3', first)
        self.assertNotIn('nobody wrote down', self.notes(joke('U1', 'sea', 'Toll de do'))[1])

    def test_words_nobody_knows_and_a_reason_that_is_none(self):
        for words in (('funny',), ('adult', 'roast', 'chaos', 'rage')):
            with self.assertRaises(SystemExit):
                self.tone(*words)
        with self.assertRaises(SystemExit):
            self.command(self.p.name, '--tone', 'adult', '--why', 'it is so')
        self.tone('adult')
        self.command(self.p.name, '--tone', 'none')
        self.assertEqual(funtone.of(self.p), {})

    def test_the_jokes_are_made_of_it(self):
        self.tone('adult')
        said = [joke('U1', 'sea', 'Toll de do'), joke('U2', 'Lanka', 'Chai garam'), joke('U3', 'stones', 'Cement kahan hai')]
        said[1]['anchor']['line'], said[2]['anchor']['line'] = 'L2', 'L3'
        notes = self.notes(*said)[1]
        self.assertIn('only 0 of 3 written jokes have an idea made of it', notes)
        self.assertIn('not one clip, song or sound is a cheeky one', notes)
        said[0]['tone'] = 'adult'
        self.assertNotIn('have an idea made of it', self.notes(*said)[1])
        self.assertIn('adult: 1 of 3 written jokes', self.command(self.p.name, '--tone'))

    def test_one_of_three_ideas_is_enough(self):
        self.tone('adult')
        ideas = [{**IDEAS[0], 'tone': 'adult'}, *IDEAS[1:]]
        self.assertEqual(funtone.made_of([entry(ideas=ideas), joke('U2', 'Lanka', 'x')], [], 'adult')[:2], (1, 2))
        self.assertNotIn('tone', ' '.join(self.check(entry(ideas=ideas))[0]))      # (the word belongs to an idea, it is no mistake)

    def test_it_is_counted_over_all_ideas_while_the_judge_has_not_chosen(self):
        self.tone('adult')
        last = [*IDEAS[1:], {**IDEAS[0], 'tone': 'adult'}]                            # (the check builds idea 1 first: the word stands in idea 3)
        twin = {**joke('U2', 'Lanka', 'Chai garam'), 'anchor': {'line': 'L2', 'say': 'Lanka'}}
        notes = self.notes(entry(ideas=last), twin, {**twin, 'id': 'U3', 'text': 'Pul tayyar', 'anchor': {'line': 'L3', 'say': 'stones'}})[1]
        self.assertNotIn('have an idea made of it', notes)
        self.assertNotIn('one idea only: U1', notes)

    def test_a_flirt_starts_the_cheeky_set_once(self):
        self.tone('roast')
        self.due = True
        self.assertEqual(self.started, [])
        self.assertIn('is collected beside this', self.tone('adult'))
        self.assertEqual(self.started, [('--cheeky',)])


class LikeAnyOther(Tone):
    def setUp(self):
        super().setUp()
        self.row('i-like-it', kind='full', feeling='cheeky', words='i like it', what='a man who likes it', tags=['adult'], moments=['double_meaning'], path=str(self.dir / 'dhol.wav'), s=1.5)

    def test_the_rule_and_the_shelf(self):
        text = '\n'.join(fun._lines_free(self.p, self.tl, 'on'))
        for x in ('jokes like any other', 'nobody fully naked, nothing pornographic, nobody under 18', 'CLIPS, cheeky: i-like-it', 'double_meaning', 'turned_down', 'WEAK'):
            self.assertIn(x, text)
        self.assertNotIn('no sexual picture', text)

    def test_he_wants_none(self):
        self.cfg['adult_humour'] = False
        text = '\n'.join(fun._lines_free(self.p, self.tl, 'on'))
        self.assertNotIn('i-like-it', text)
        self.assertIn('He wants no cheeky jokes', text)
        clip = {'id': 'U1', 'kind': 'meme', 'item': 'i-like-it', 'anchor': {'line': 'L1', 'say': 'sea'}}
        self.assertIn('U1: i-like-it is a cheeky one', self.notes(clip)[0])
        save_json(self.p / 'project.json', {**load_json(self.p / 'project.json'), 'adult_humour': True})      # (this video only)
        self.assertNotIn('cheeky one', self.notes(clip)[0])

    def test_the_place_is_named_and_many_are_one_line(self):
        jobs = [{'id': f'U{k}', 'kind': 'joke', 't': 5.0 * k, 'text': f'Aur kya {k}', 'tone': 'adult'} for k in range(1, 6)] + [{'id': 'U9', 'kind': 'joke', 't': 40.0, 'text': 'Chai'}]
        got = lookfirst.of_fun(jobs)
        self.assertEqual([r['t'] for r in got], [5.0, 10.0, 15.0, 20.0, 25.0])
        few, many = (lookfirst.rows(self.p, {**self.tl, 'look_first': some}) for some in (got[:2], got))
        self.assertEqual(len(few), 2)
        self.assertEqual(len(many), 1)
        self.assertIn('5 of them: 0:05', many[0]['why'])

    def test_what_the_library_keeps_and_what_never(self):
        self.assertNotIn('sexual', funfetch.OUT)
        self.assertLessEqual({'explicit', 'under_18', 'child_harmed', 'attacks_faith', 'real_harm'}, set(funfetch.OUT))
        self.assertIn('adult', funfetch.TAGS)
        self.assertIn('adult', funfetch.schema()['properties']['items']['items']['properties'])
        self.assertEqual(funnow.NEVER, {'child', 'death', 'hate', 'explicit', 'under_18'})


class Holes(Tone):
    def built(self, *items):
        plan = self.plan(*items)
        jobs = fun.resolve(self.p, plan, self.tl, fun_anchor(self), self.words)[0]
        funmend.keep(self.p, self.tl, jobs, plan)

    def told(self, *items, **more):
        plan = {**self.plan(*items), **more}
        jobs = fun.resolve(self.p, plan, self.tl, fun_anchor(self), self.words)[0]
        return funmend.notes(self.p, self.tl, jobs, plan)

    def setUp(self):
        super().setUp()
        self.a, self.b = joke('U1', 'sea', 'Toll de do'), {**joke('U2', 'stones', 'Cement kahan hai'), 'anchor': {'line': 'L3', 'say': 'stones'}}

    def test_a_joke_that_went_out_with_nothing_in_its_place(self):
        self.assertEqual(self.told(self.a), [])                                       # (never built: nothing to compare)
        self.built(self.a, self.b)
        self.assertEqual(self.told(self.a, self.b), [])
        said = self.told(self.a)
        self.assertEqual(len(said), 1)
        self.assertIn('U2 "Cement kahan hai" went out', said[0])
        self.built(self.a)                                                            # (built again without it: it is still missing)
        self.assertEqual(len(self.told(self.a)), 1)

    def test_replaced_moved_told_or_cut(self):
        self.built(self.a, self.b)
        other = {**self.b, 'id': 'U7', 'text': 'Setu ka theka'}
        self.assertEqual(self.told(self.a, other), [])
        self.assertEqual(self.told(self.a, {**self.b, 'id': 'U8', 'anchor': {'line': 'L2', 'say': 'tail'}}), [])      # (the same joke a little earlier, with another number)
        self.assertEqual(self.told(self.a, taken_out={'U2': 'their faces are the joke'}), [])
        v = self.tl['tracks']['V1'][0]
        v.update(rec_range=[0.0, 20.0], len_f=500, rec_out=20.0)
        self.assertEqual(self.told(self.a), [])

    def test_his_wish_is_a_reason(self):
        self.built(self.a, self.b)
        self.plan(self.a, self.b)
        with mock.patch.object(fun, 'project_dir', lambda n: self.dir / 'output' / n), mock.patch.object(funlib, 'taken_out', lambda *a: None):
            self.command(self.p.name, '--out', 'U2')
        plan = load_json(self.p / 'polish.json')
        self.assertIn('U2', plan['taken_out'])
        self.assertEqual(self.told(*plan['fun'], taken_out=plan['taken_out']), [])

    def test_one_drawing_over_and_over(self):
        phone = [{'id': f'U{k}', 'kind': 'joke', 'design': 'phone', 'text': 'x'} for k in range(5)]
        self.assertIn('"phone" is used 5 times', fun._often(phone)[0])
        self.assertEqual(fun._often(phone[:3]), [])
        self.assertEqual(fun._often([{**x, 'running': True} for x in phone]), [])
        self.assertEqual(fun._often([{**x, 'design': 'dry'} for x in phone]), [])      # (quiet letters on the best picture are no drawing)


def fun_anchor(test):
    from editkaro import funjokes as fj
    return fj.anchors(test.p, test.tl, test.words)


class TheCheekySet(unittest.TestCase):
    def test_what_is_in_it(self):
        from editkaro.funlearn import MOMENTS
        things, first = fs.load(funfill.CHEEKY), {t['id'] for t in fs.load(funfill.LIST)}
        self.assertEqual(len(things), len({t['id'] for t in things}))
        self.assertGreaterEqual(len(things), 60)
        for t in things:
            self.assertIn(t['kind'], ('meme', 'sound'))
            self.assertIn(t['feeling'], fun.FEELINGS, t['id'])
            self.assertTrue(t['name'] and t['what'] and t['search'] and t['s'] > 0, t['id'])
            self.assertLessEqual(set(t.get('moments') or []), set(MOMENTS), t['id'])
            self.assertNotIn(t['id'], first)
        for m in ('flirt', 'double_meaning', 'caught', 'turned_down'):
            self.assertGreaterEqual(sum(m in t['moments'] for t in things), 8, m)
        self.assertIsNone(re.search(r'https?:|www\.|\.(com|org|net|in)\b|\.mp[34]|youtu|[A-Z]:[\\/]', funfill.CHEEKY.read_text(encoding='utf-8')))

    def test_what_the_library_has_already_is_not_fetched(self):
        rows = [{'id': 'x', 'kind': 'full', 'name': 'Mogambo is happy', 'words': 'Mogambo khush huaa'}, {'id': 'zip-open', 'kind': 'sound', 'name': 'zip'}]
        with mock.patch.object(funlib, 'rows', lambda: rows):
            ids = {t['id'] for t in funfill.cheeky()}
        self.assertNotIn('mogambo-khush-hua', ids)
        self.assertNotIn('zip-open', ids)
        self.assertEqual(len(ids), len(fs.load(funfill.CHEEKY)) - 2)


if __name__ == '__main__':
    unittest.main()
