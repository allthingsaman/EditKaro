"""EK-054: a shelf of film lines for every kind of moment, the sorters' and the choosers' answers, what happens when the two don't agree, what he says about a clip, a line
he names, and everything as before when it is switched off. Made-up Ramayan scenes and lines nobody ever said; no internet, no model, never his own library.

    python run.py test
"""
import copy
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import common, fun, funfill, funlib, funshelves as sh, funstart as fs, funtone, modes, watchpage as wp  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_funjokes import Jokes  # noqa: E402

SCENES = [{'id': 'S1', 'anchor': {'line': 'L1', 'say': 'sea'}, 'after': 0.5, 'what': 'Hanuman stands before the sea and everybody looks at him', 'kinds': ['planstart', 'scared']},
          {'id': 'S2', 'anchor': {'line': 'L2', 'say': 'tail'}, 'after': 0.5, 'what': 'The guards run because their own city burns', 'kinds': ['planfails']}]


class Shelves(Jokes):
    def setUp(self):
        super().setUp()
        for q in (mock.patch.object(sh, 'settings', lambda: self.cfg), mock.patch.object(sh, 'OUTPUT', self.dir / 'output'), mock.patch.object(sh, 'project_dir', lambda n: self.dir / 'output' / n),
                  mock.patch.object(funtone, 'settings', lambda: self.cfg), mock.patch.object(fun, 'settings', lambda: self.cfg), mock.patch.object(sh, 'pictures', lambda p, t, rows: (['scenes-1.jpg'], True))):
            q.start()
            self.addCleanup(q.stop)
        save_json(self.p / 'project.json', {**load_json(self.p / 'project.json'), 'created': '2027-01-02T10:00:00', 'gaming_kind': 'entertainment', 'genre': 'gaming'})
        self.line('leap', 'chalo samudra paar', ['planstart'], 'us', 'off we go, over the sea')
        self.line('depth', 'paani bahut gehra hai', ['scared', 'planstart'], 'it', 'that water is deep')
        self.line('fire', 'apna hi ghar jal gaya', ['planfails'], 'them', 'their own house is burning')

    def line(self, i, words, kinds, about, says, **more):
        return self.row(i, kind='full', words=words, kinds=kinds, about=about, says=says, path=str(self.dir / f'{i}.mp4'), **more)

    def scenes(self, rows=SCENES):
        sh.path(self.p).mkdir(parents=True, exist_ok=True)
        save_json(sh.path(self.p, 'scenes.json'), {'scenes': copy.deepcopy(rows)})

    def asked(self):
        self.scenes()
        return self.command(self.p.name, '--shelves'), {x: sh.path(self.p, f'choose-{x}.txt').read_text(encoding='utf-8') for x in 'ab'}

    def answers(self, a, b):
        """What the two say: {'S1': [(picture, about, first, second, fits)]} each."""
        codes = load_json(sh.path(self.p, 'asked.json'))['codes']
        for letter, got in (('A', a), ('B', b)):
            by = {i: c for c, i in codes[letter].items()}
            save_json(sh.path(self.p, f'choice-{letter.lower()}.json'), {'scenes': {s: [{'picture': p, 'about': w, 'first': by[x], 'second': by.get(y), 'fits': f, 'why': 'the line says just that'} for p, w, x, y, f in got.get(s, [])]
                                                                                   for s in ('S1', 'S2')}})
        return self.command(self.p.name, '--shelves')


class TheKinds(Shelves):
    def test_the_two_lists_fit_together(self):
        ids, moments = [k['id'] for k in sh.kinds()], {m['moment'] for m in fun.moments()}
        self.assertEqual(len(ids), len(set(ids)))
        for k in sh.kinds():
            self.assertTrue(set(k['moments']) <= moments and k['feeling'] in fun.FEELINGS, k['id'])
        rows = fs.load(sh.LINES_FILE)
        self.assertEqual(len(rows), len({r['id'] for r in rows}))
        for r in rows:
            self.assertTrue(r['kinds'] and set(r['kinds']) <= set(ids) and r['about'] in sh.ABOUT and r['words'] and r['says'] and r['search'], r['id'])
            self.assertNotRegex(json.dumps(r), r'https?:|www\.|\.com')

    def test_a_kind_by_its_name_or_his_words(self):
        self.assertEqual([sh.kind_of(x) for x in ("can't wait", 'cantwait', 'The plan breaks', 'thrown out', 'qqq')], ['cantwait', 'cantwait', 'planfails', 'thrownout', None])

    def test_his_picks_first_and_a_no_stays_on_the_shelf(self):
        self.assertEqual({r['id'] for r in sh.shelf('planstart')}, {'leap', 'depth'})
        sh.say('depth', 'planstart', 'first', 'old-video', 'S4', 'the army stands at the shore')
        self.assertEqual([r['id'] for r in sh.shelf('planstart')], ['depth', 'leap'])
        sh.say('leap', 'planstart', 'no', 'old-video', 'S4')
        self.assertIn('leap', [r['id'] for r in sh.shelf('planstart')])
        sh.say('leap', 'planstart', 'never', 'old-video', 'S5')
        self.assertEqual([r['id'] for r in sh.shelf('planstart')], ['depth'])
        self.assertIn('his first choice', self.command('--shelf', 'the plan begins'))


class TheSorters(Shelves):
    PAGE = [{'url': 'https://lanka.example/a.mp4', 'title': 'Samudra Sookh Gaya', 'page': 'p', 's': 4.0, 'views': 9, 'day': ''}, {'url': 'https://lanka.example/b.mp4', 'title': 'Long One Here', 'page': 'p', 's': 60.0, 'views': 9, 'day': ''}]

    def setUp(self):
        super().setUp()
        self.row('plain', kind='full', words='setu ban gaya', path=str(self.dir / 'plain.mp4'))
        for q in (mock.patch('editkaro.funfetch.sources', lambda: {'catalogues': [{'url': 'x'}]}), mock.patch('editkaro.funfetch.state', lambda: {}), mock.patch('editkaro.funfresh.catalogue', lambda src, read=None: self.PAGE)):
            q.start()
            self.addCleanup(q.stop)

    def test_read_once_and_put_on_its_shelf(self):
        self.assertIn('2 clips nobody sorted yet, in 1 packet', self.command('--shelf', '--sort'))
        text = (sh.folder() / 'packet-01.txt').read_text(encoding='utf-8')
        n = {k: re.search(rf'(N\d+)  .*{k}', text)[1] for k in ('setu ban gaya', 'Samudra Sookh Gaya')}
        self.assertNotIn('Long One Here', text)
        self.assertNotIn('lanka.example', text)
        save_json(sh.folder() / 'packet-01.json', {'clips': {n['setu ban gaya']: {'kinds': ['win', 'nowhere'], 'about': 'us', 'says': 'the bridge is built'}}})
        self.assertIn('goes back to the SAME helper', self.command('--shelf', '--sort'))
        save_json(sh.folder() / 'packet-01.json', {'clips': {n['setu ban gaya']: {'kinds': ['win'], 'about': 'us', 'says': 'the bridge is built'},
                                                            n['Samudra Sookh Gaya']: {'kinds': ['luck'], 'about': 'it', 'says': 'the sea dried up', 'words': 'samudra sookh gaya'}}})
        self.assertIn('1 clips of the library stand on their shelves, 1 new lines are known', self.command('--shelf', '--sort'))
        self.assertEqual([r['id'] for r in sh.shelf('win')], ['plain'])
        new = next(t for t in sh.missing() if t.get('url'))
        self.assertEqual((new['words'], new['kinds'], new['seen_first']), ('samudra sookh gaya', ['luck'], True))
        self.assertIn('nothing to sort', self.command('--shelf', '--sort'))


class TheFilling(Shelves):
    def test_heard_and_looked_at_before_it_is_offered(self):
        t = {'id': 'line-sookh', 'kind': 'meme', 'name': 'Samudra sookh gaya', 'words': 'samudra sookh gaya', 'what': 'the sea dried up', 'feeling': 'sarcasm', 'moments': [], 'kinds': ['luck'], 'about': 'it', 'says': 'the sea dried up', 's': 3,
             'search': ['samudra sookh gaya'], 'tags': [], 'url': 'https://lanka.example/a.mp4', 'length': 3.0}
        sh.keep_lines([t])
        doc, f = {'things': {}}, self.dir / 'new.mp4'
        heard = [[{'w': w, 's': 0.3 * k, 'e': 0.3 * k + 0.2} for k, w in enumerate('samudra sookh gaya'.split())]]
        every = [x for x in sh.missing('luck')]
        with mock.patch('editkaro.funfetch.read', lambda url: b'x'), mock.patch('editkaro.funfetch.is_media', lambda d, e: True), mock.patch('editkaro.funfetch.home', lambda: self.dir), mock.patch.object(sh, 'PACE_S', 0), \
                mock.patch.object(funfill, 'videos', side_effect=AssertionError('nothing is searched for a clip that is known')), mock.patch.object(funfill, 'looked', lambda f: {'s': 3.0, 'w': 640, 'h': 360, 'sound': True}), \
                mock.patch.object(funfill, 'hear', lambda pairs: [heard for _ in pairs]), mock.patch.object(funfill, 'site_sign', lambda f: False):
            fs.run(every, doc, sh.tools(doc, lambda x: None))
        self.assertEqual(doc['things']['line-sookh']['is'], 'look')
        self.assertIn('nobody under 18', doc['things']['line-sookh']['why'])
        self.assertEqual(sh.shelf('luck'), [])
        self.assertIn('line-sookh', {t['id'] for t in funfill.known()})
        del f

    def test_the_library_row_keeps_its_shelf(self):
        thing = {'id': 'line-x', 'kind': 'meme', 'name': 'X', 'words': 'x y', 'what': 'w', 'feeling': 'win', 'kinds': ['luck'], 'about': 'it', 'says': 'says so'}
        src = self.dir / 'got.mp4'
        src.write_bytes(b'x')

        def made(kind, f, piece, out):
            out.write_bytes(b'x')
        with mock.patch.object(funfill, 'made', made), mock.patch.object(funfill, 'picture_ends', lambda f, a, b: (a, b)), mock.patch.object(fun, 'measure', lambda f: {'kind': 'full', 's': 3.0, 'sound': True, 'w': 9, 'h': 5}):
            funfill.put(thing, {'url': 'u'}, src, None, {'s': 3.0, 'sound': True})
        self.assertEqual([(r['kinds'], r['about'], r['says']) for r in funlib.rows() if r.get('start') == 'line-x'], [(['luck'], 'it', 'says so')])


class TheChoice(Shelves):
    def test_what_the_two_read(self):
        said, text = self.asked()
        self.assertIn('Start TWO fresh editkaro-line-chooser helpers', said)
        self.assertIn('S1  0:', text['a'])
        self.assertIn('the faces in the webcam', text['a'])
        self.assertIn('"chalo samudra paar" = off we go, over the sea [about us', text['a'])
        self.assertIn('said before: "Hanuman jumps over the big blue sea', text['a'])
        self.assertNotIn('18+', text['a'])
        self.assertTrue(re.search(r'A\d\d  ', text['a']) and re.search(r'B\d\d  ', text['b']))
        for t in text.values():
            self.assertNotIn('leap', t)                      # (no name of the library: only what the line says)

    def test_both_the_same_is_taken_and_ready_for_the_plan(self):
        self.asked()
        said = self.answers({'S1': [(2, 'us', 'leap', None, 'here')], 'S2': [(3, 'them', 'fire', None, 'here')]}, {'S1': [(2, 'us', 'leap', 'depth', 'here')], 'S2': [(3, 'them', 'fire', None, 'here')]})
        self.assertIn('2 for the scenes of this video, 0 of them open', said)
        got = {x['id']: x for x in sh.chosen(self.p)}
        self.assertEqual((got['S1']['item'], got['S1']['sure'], got['S1']['after'], got['S2']['after']), ('leap', True, 0.5, 2.1))
        entry = json.loads(re.search(r'\{"kind": "meme", "item": "leap".*\}', said)[0])
        jobs, problems, _ = self.jobs({'id': 'U1', **entry})
        self.assertEqual((problems, [j['item'] for j in jobs]), ([], ['leap']))

    def test_near_is_none_and_two_different_ones_are_open(self):
        self.asked()
        said = self.answers({'S1': [(2, 'us', 'leap', 'depth', 'here')], 'S2': [(3, 'them', 'fire', None, 'near')]}, {'S1': [(4, 'it', 'depth', None, 'here')], 'S2': []})
        got = sh.chosen(self.p)
        self.assertEqual([(x['id'], x['item'], x['others'], x['sure']) for x in got], [('S1', 'depth', ['leap'], False)])      # (three points against two)
        self.assertIn('no line fits: S2', said)

    def test_a_line_that_only_says_it_once_more_is_none(self):
        self.asked()
        self.answers({'S1': [(2, 'us', 'leap', None, 'again')]}, {'S1': [(2, 'us', 'leap', None, 'again')]})
        self.assertEqual((sh.chosen(self.p), load_json(sh.path(self.p, 'chosen.json'))['none']), ([], ['S1', 'S2']))

    def test_two_jokes_in_one_scene_about_different_people(self):
        two = [(1, 'it', 'depth', None, 'here'), (3, 'us', 'leap', None, 'here')]
        self.asked()
        self.answers({'S1': two}, {'S1': two})
        self.assertEqual([(x['id'], x['about'], x['item'], x['after']) for x in sh.chosen(self.p)], [('S1', 'it', 'depth', 0.5), ('S1b', 'us', 'leap', 2.1)])

    def test_a_second_joke_only_one_of_them_saw_is_no_question_for_him(self):
        self.asked()
        self.answers({'S1': [(1, 'us', 'leap', None, 'here'), (3, 'it', 'depth', None, 'here')]}, {'S1': [(1, 'us', 'leap', None, 'here')]})
        self.assertEqual([x['item'] for x in sh.chosen(self.p)], ['leap'])

    def test_one_clip_once_in_a_video(self):
        a = {'about': 'us', 'shot': 1, 'first': 'leap', 'second': None, 'why': 'so it is'}
        self.assertEqual(sh.together([a], [a])[0]['sure'], True)
        self.scenes([SCENES[0], {**SCENES[1], 'kinds': ['planstart']}])
        self.command(self.p.name, '--shelves')
        same = {'S1': [(2, 'us', 'leap', None, 'here')], 'S2': [(2, 'us', 'leap', 'depth', 'here')]}
        self.answers(same, same)
        self.assertEqual([(x['item'], x['sure']) for x in sh.chosen(self.p)], [('leap', True), ('depth', False)])

    def test_what_is_wrong_goes_back(self):
        self.asked()
        two = {'S1': [(1, 'us', 'leap', None, 'here'), (2, 'us', 'depth', None, 'here')]}
        self.assertIn('two jokes in one scene are about different people', self.answers(two, {}))
        self.assertTrue(sh.path(self.p, 'asked.json').exists())

    def test_scenes_that_are_not_ready(self):
        for bad, why in (({**SCENES[0], 'kinds': ['nowhere']}, 'a list of one to three of'), ({**SCENES[0], 'what': 'sea'}, '"what" is missing'), ({**SCENES[0], 'anchor': {'line': 'L1', 'say': 'Ravan'}}, 'S1')):
            self.scenes([bad])
            with self.assertRaises(SystemExit), mock.patch('sys.stderr', self.out):
                self.command(self.p.name, '--shelves')
            self.assertIn(why, self.out.getvalue())


class HeIsAsked(Shelves):
    def setUp(self):
        super().setUp()
        self.asked()
        self.answers({'S1': [(2, 'us', 'leap', None, 'here')]}, {'S1': [(2, 'it', 'depth', None, 'here')]})
        self.plan({'id': 'U1', 'kind': 'meme', 'item': 'leap', 'anchor': SCENES[0]['anchor'], 'after': 0.5, 'shelf': 'S1'})
        q = mock.patch('editkaro.funjokes.clips', lambda p: [{'id': 'U1', 'a': 12.0}])
        q.start()
        self.addCleanup(q.stop)

    def test_the_question_on_the_page_and_his_answer(self):
        x = sh.open_ones(self.p)
        self.assertEqual([(q['id'], q['t'], [(c['id'], c['now']) for c in q['lines']]) for q in x], [('S1', 12.0, [('leap', True), ('depth', False)])])
        html = wp.film_lines({'project': self.p.name, 'lines': x})
        self.assertEqual(html.count('<video'), 2)
        note = re.findall(r'data-note="([^"]+)"', html)[3].replace('&quot;', '"')
        self.assertEqual(note, '0:12 film line S1, this one: "paani bahut gehra hai" [depth]')
        out = sh.from_page(self.p, 'the sea is great\n' + note + '\n0:12 film line S1, not here: "chalo samudra paar" [leap]')
        self.assertIn('S1 (U1): he wants depth there: "item": "depth" in polish.json', out[0])
        self.assertIn('not leap in this scene; it stays on its shelf', out[1])
        self.assertEqual({(s['thing'], s['answer']) for s in sh.said()}, {('depth', 'first'), ('leap', 'no')})
        self.assertEqual(sh.open_ones(self.p), [])

    def test_a_line_he_named_himself_is_no_question(self):
        self.plan({'id': 'U1', 'kind': 'meme', 'item': 'leap', 'anchor': SCENES[0]['anchor'], 'after': 0.5, 'shelf': 'S1', 'asked': True})
        self.assertEqual(sh.open_ones(self.p), [])

    def test_never_asked_when_he_does_not_want_it(self):
        self.cfg['ask_film_lines'] = False
        self.assertEqual((sh.open_ones(self.p), wp.film_lines({'project': 'x', 'lines': []})), ([], ''))

    def test_a_chosen_line_that_is_not_in_the_video(self):
        self.assertEqual(sh.check(self.p, load_json(self.p / 'polish.json')), [])
        self.assertIn('not in the video: S1', sh.check(self.p, {'fun': []})[0])
        self.assertEqual(sh.check(self.p, {'fun': [], 'taken_out': {'S1': 'his face is the joke'}}), [])

    def test_a_line_he_names_is_his(self):
        def some(every, what, nothing, say, make=None):
            self.assertEqual((len(every), every[0]['search'][0]), (1, 'pul toot gaya re Setu meme template'))
            self.line('his-clip', every[0]['words'], every[0]['kinds'], 'us', 'the bridge is broken', start=every[0]['id'], his=True)
            return 'there'
        with mock.patch.object(funfill, '_some', some):
            said = self.command(self.p.name, '--pick', 'S1', 'Setu, pul toot gaya re')
        self.assertIn('"item": "his-clip"', said)
        self.assertIn('"asked": true', said)
        self.assertEqual(sh.shelf(sh.chosen(self.p)[0]['kind'])[0]['id'], 'his-clip')


class TheWayBack(Shelves):
    def test_off_is_the_input_as_before(self):
        self.assertIn('FILM LINES (EK-054)', '\n'.join(fun._lines_free(self.p, self.tl, True)))
        on = fun._lines_free(self.p, self.tl, True)
        self.cfg['film_shelves'] = False
        off = fun._lines_free(self.p, self.tl, True)
        self.assertEqual([x for x in on if x not in sh_lines(self)], off)
        self.assertEqual(sh.check(self.p, {'fun': []}), [])

    def test_only_videos_begun_since_then(self):
        self.assertTrue(sh.on(self.p))
        p = load_json(self.p / 'project.json')
        save_json(self.p / 'project.json', {**p, 'created': '2026-12-30T10:00:00'})
        self.assertFalse(sh.on(self.p))
        save_json(self.p / 'project.json', {**p, 'mode': 'basic'})
        self.assertFalse(sh.on(self.p))
        self.assertIn('choose a film line', modes._without('film_shelves', False))

    def test_18_plus(self):
        self.assertEqual((funtone.for_adults(self.p), funtone.adult(self.p)), (False, False))
        p = load_json(self.p / 'project.json')
        save_json(self.p / 'project.json', {**p, 'adult_humour': '18+'})
        self.assertTrue(funtone.welcome(self.p) and funtone.for_adults(self.p) and funtone.adult(self.p))
        self.assertIn('FOR ADULTS (18+)', self.asked()[1]['a'])
        save_json(sh.path(self.p, 'chosen.json'), {'chosen': [{'id': 'S1', 'kind': 'flirt', 'sure': True}], 'none': []})
        item = {'id': 'U1', 'kind': 'meme', 'item': 'leap', 'shelf': 'S1'}
        self.assertIn('18+, and these flirty scenes have no adult line', sh.check(self.p, {'fun': [item]})[0])
        self.assertEqual(sh.check(self.p, {'fun': [{**item, 'tone': 'adult'}]}), [])


def sh_lines(self):
    with mock.patch.dict(self.cfg, {'film_shelves': 'new'}):
        return sh.lines_for(self.p)


if __name__ == '__main__':
    unittest.main()
