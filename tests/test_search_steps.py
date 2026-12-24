"""2.1.0 (vision 011, phase 4): the search steps. A place's need (who, doing what, where), the steps taken one at a
time, too broad / too narrow measured from the titles, no near-repeats, the score before a download, the diagnosis
for a place left empty, and `"search_steps": false` giving the searches as before. Made-up Ramayan examples; the
search results are a stand-in (no internet)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, broll, findings, moments, searchsteps as ss  # noqa: E402

WAR = {'id': 'P1', 'type': 'broll', 'kind': 'movie_clip', 'dur': 4.0, 'at': 10.0, 'clip_kind': 'scene',
       'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'year': 1987, 'who': 'Ram (Arun Govil)'},
       'what': 'Ramayan (1987): Ram and Ravan facing each other in the final war, both in the shot (no studio logo)',
       'also_ok': 'any moment of their battle', 'look_for': ['two kings with bows facing each other'],
       'search': ['Ramayan 1987 official trailer']}
CUTE = {'id': 'P2', 'type': 'broll', 'kind': 'movie_clip', 'dur': 3.0, 'at': 30.0, 'clip_kind': 'vibe',
        'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'year': 1987, 'who': 'Hanuman (Dara Singh)'},
        'what': 'Hanuman smiling warmly at Ram', 'look_for': ['a smiling man in a monkey costume'], 'search': []}


def hit(i, title, official=False, dur=120, channel='Some Channel'):
    return {'id': f'v{i:010d}', 'title': title, 'channel': channel, 'duration': dur, 'official': official, 'fan': False}


class Need(unittest.TestCase):
    def test_a_scene_names_everyone_who_must_be_seen(self):
        n = ss.derive_need(WAR, {})
        self.assertEqual(n['kind'], 'exact')
        self.assertEqual(n['must'], ['Ram', 'Ravan'])              # the character, and the one the words name beside him
        self.assertEqual(n['in'], 'Ramayan (1987)')
        self.assertEqual(n['aka'], {'Ram': 'Arun Govil'})
        self.assertIn('final war', n['doing'])
        self.assertNotIn('shot', n['doing'])                       # "both in the shot" is not what happens
        self.assertEqual(n['by'], 'code')
        self.assertEqual(ss.need_line(n).split(':')[0], 'exact')

    def test_an_introduction_is_one_person_in_the_videos_mood(self):
        n = ss.derive_need(CUTE, {})
        self.assertEqual((n['kind'], n['must'], n['doing']), ('intro', ['Hanuman'], ''))
        self.assertEqual(ss.derive_need(CUTE, {}, mark='punchline')['kind'], 'mood')     # the reader's mark: a joke
        plain = {k: v for k, v in CUTE.items() if k != 'clip_kind'}
        self.assertEqual(ss.derive_need(plain, {}, mark='scene')['kind'], 'exact')
        self.assertEqual(ss.derive_need(plain, {}, mark='intro')['kind'], 'intro')

    def test_the_planner_wins_and_the_researcher_sharpens(self):
        own = {'kind': 'mood', 'must': ['Sita'], 'doing': '', 'in': 'Ramayan (1987)', 'mood': 'cute'}
        n = ss.derive_need({**WAR, 'need': own}, {})
        self.assertEqual((n['kind'], n['must'], n['by']), ('mood', ['Sita'], 'planner'))
        sharper = {'must': ['Ram', 'Ravan', 'Hanuman'], 'in': 'Ramayan (1987) Lanka war'}
        n2 = ss.derive_need(WAR, {}, extra={'need': sharper})
        self.assertEqual((n2['must'], n2['by'], n2['kind']), (['Ram', 'Ravan', 'Hanuman'], 'researcher', 'exact'))
        saved = ss.derive_need(WAR, {})
        self.assertEqual(ss.derive_need({**WAR, 'need': saved, 'what': 'something else'}, {}, fresh=False)['must'],
                         ['Ram', 'Ravan'])                          # the search keeps the need `broll --check` saved

    def test_a_badly_made_need_is_named(self):
        self.assertEqual(ss.check_need(None), [])
        self.assertTrue(ss.check_need({'kind': 'big', 'must': []}))
        self.assertTrue(ss.check_need({'kind': 'exact', 'must': 'Ram'}))
        self.assertEqual(ss.check_need({'kind': 'exact', 'must': ['Ram']}), [])

    def test_need_notes_write_the_need_and_flag_a_bad_one(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            plan = {'film': {}, 'items': [dict(WAR), dict(CUTE, need={'kind': 'exact', 'must': ['Hanuman']}),
                                          dict(WAR, id='P3', need={'kind': 'huge', 'must': []}),
                                          {'id': 'P4', 'type': 'keep_face'}]}
            problems = []
            notes = broll.need_notes(pdir, plan, problems)
            items = {i['id']: i for i in plan['items']}
            self.assertEqual(items['P1']['need']['by'], 'code')
            self.assertEqual(items['P2']['need']['by'], 'planner')
            self.assertEqual(len(problems), 1)
            self.assertIn('P3', problems[0])
            self.assertNotIn('need', items['P4'])
            self.assertEqual(len(notes), 1)


class Measuring(unittest.TestCase):
    def test_near_repeats_are_never_run(self):
        tried = ['Ram Ravan Ramayan 1987 scene war']
        self.assertTrue(ss.near_repeat('Ravan Ram Ramayan 1987 scene war', tried))          # another order
        self.assertTrue(ss.near_repeat('Ram Ravan Ramayan 1987 scenes war', tried))         # a plural
        self.assertTrue(ss.near_repeat('Ram Ravan Ramayan 1987 scene war HD', tried))       # a word that changes nothing
        self.assertFalse(ss.near_repeat('Ram Ravan Ramayan 1987 scene war final', tried))   # a real detail more
        self.assertFalse(ss.near_repeat('Ram Ravan Ramayan scene war', tried))              # the year taken away
        self.assertFalse(ss.near_repeat('Rama Ravana Ramayan 1987 scene', tried))
        long_a = 'one two three four five six seven eight nine ten'
        self.assertTrue(ss.near_repeat(long_a + ' eleven', [long_a]))                       # a long search 10 of 11 the same
        self.assertTrue(ss.near_repeat('a b c d e f g h i j k l m n o', ['a b c d e f g h i j k l m n p']))   # 14 of 16

    def test_a_title_naming_everyone(self):
        n = ss.derive_need(WAR, {})
        self.assertEqual(ss.measure(hit(1, 'Ram vs Ravan final war - Ramayan 1987'), n),
                         {'people': 2, 'all': True, 'film': True})
        both_spelled = ss.measure(hit(2, 'Rama Ravana yudh scene | Ramayan'), n)
        self.assertTrue(both_spelled['all'])                                               # other spellings count
        one = ss.measure(hit(3, 'Ram returns to Ayodhya - Ramayan 1987'), n)
        self.assertEqual((one['people'], one['all'], one['film']), (1, False, True))
        other_year = ss.measure(hit(4, 'Ram Ravan war Ramayan 2008'), n)
        self.assertFalse(other_year['film'])                                               # another year is another film

    def test_score_before_a_download(self):
        n = ss.derive_need(WAR, {})
        good, why = ss.score(hit(1, 'Ram vs Ravan war scene Ramayan 1987', dur=150), n)
        half, _ = ss.score(hit(2, 'Ram best moments Ramayan 1987', dur=150), n)
        trailer, _ = ss.score(hit(3, 'Ram Ravan Ramayan 1987 official trailer', official=True, dur=150), n)
        long, _ = ss.score(hit(4, 'Ram vs Ravan war scene Ramayan 1987', dur=3000), n)
        self.assertGreater(good, half)
        self.assertGreater(good, long)                                                     # an exact scene is not an hour
        self.assertGreater(good, trailer - 0.01)                                           # "a trailer cuts away"
        self.assertTrue(any('names' in w for w in why))
        words = ss.load_words()
        mood = ss.derive_need(CUTE, {}, extra={'mood': 'funny'})
        a, _ = ss.score(hit(5, 'Hanuman funny scene Ramayan'), mood, words)
        b, _ = ss.score(hit(6, 'Hanuman scene Ramayan'), mood, words)
        self.assertGreater(a, b)

    def test_the_words_file_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            w = ss.load_words(Path(d) / 'none.txt')
            self.assertIn('scene', w['scene.words'])
            p = Path(d) / 'words.txt'
            p.write_text('# mine\n[scene]\nwords = shot | take\n[aliases]\nsita = seeta | सीता\n', encoding='utf-8')
            w = ss.load_words(p)
            self.assertEqual(w['scene.words'], ['shot', 'take'])
            self.assertEqual(w['aliases.sita'], ['seeta', 'सीता'])
            self.assertIn('fan edit', w['fan.words'])                                      # a missing line: the built-in
        real = ss.load_words()
        self.assertIn('ram', ' '.join(k for k in real if k.startswith('aliases.')))


class Steps(unittest.TestCase):
    def run_steps(self, answers, need=None, **k):
        asked = []

        def search(q):
            asked.append(q)
            for key, hits in answers:
                if key in q:
                    return hits
            return []
        run = ss.run(need or ss.derive_need(WAR, {}), search, **k)
        return run, asked

    def test_an_easy_place_stops_at_the_first_good_step(self):
        good = [hit(1, 'Ram Ravan war scene Ramayan 1987'), hit(2, 'Ram vs Ravan yudh Ramayan 1987 scene'),
                hit(3, 'Ramayan 1987 episode 70')]
        run, asked = self.run_steps([('Ram Ravan', good)])
        self.assertEqual(len(asked), 1)
        self.assertTrue(run['enough'])
        self.assertEqual(run['steps'][0]['verdict'], 'enough')
        self.assertEqual([h['id'] for h in ss.choose(run['hits'], ss.derive_need(WAR, {}))][:2],
                         [good[0]['id'], good[1]['id']])

    def test_too_narrow_drops_one_detail_at_a_time(self):
        general = [hit(i, f'Ram Ravan war Ramayan part {i}') for i in range(1, 4)]
        run, asked = self.run_steps([('1987', []), ('Ramayan scene', general)])
        self.assertEqual(run['steps'][0]['verdict'], 'narrow')
        self.assertIn('1987', asked[0])
        self.assertNotIn('1987', asked[1])                                                 # the year taken away first
        self.assertTrue(run['steps'][1]['why'].startswith('too narrow'))
        self.assertTrue(run['enough'])

    def test_too_broad_adds_one_detail(self):
        many = [hit(i, f'Ramayan 1987 best of episode {i}') for i in range(1, 9)]
        run, asked = self.run_steps([('Ram Ravan Ramayan 1987 scene war final', [hit(20, 'Ram Ravan war Ramayan 1987'),
                                                                                  hit(21, 'Ram vs Ravan Ramayan 1987')]),
                                     ('Ram Ravan', many)])
        self.assertEqual(run['steps'][0]['verdict'], 'broad')
        self.assertEqual(len(asked[1].split()), len(asked[0].split()) + 1)                 # one word more
        self.assertTrue(run['steps'][1]['why'].startswith('too broad'))

    def test_no_two_searches_are_alike_and_there_is_a_cap(self):
        run, asked = self.run_steps([])
        self.assertLessEqual(len(asked), 6)
        for i, q in enumerate(asked):
            self.assertFalse(ss.near_repeat(q, asked[:i]), q)
        self.assertEqual(asked[0], run['steps'][0]['query'])
        self.assertEqual([s['step'] for s in run['steps']], list(range(1, len(asked) + 1)))
        run3, asked3 = self.run_steps([], limit=3)
        self.assertEqual(len(asked3), 3)
        self.assertNotIn('Ram Ravan', [q for q in asked if q.strip() in ('Ram', 'Ravan', 'Ram Ravan')])   # never names alone

    def test_the_planners_words_other_names_and_fan_words_come_in_order(self):
        _, asked = self.run_steps([], own=['Ramayan 1987 official trailer'], limit=8)
        self.assertEqual(asked[0].split()[:2], ['Ram', 'Ravan'])
        i_own = asked.index('Ramayan 1987 official trailer')
        names = [k for k, q in enumerate(asked) if 'Arun Govil' in q or 'Rama ' in q or 'rama ' in q]
        fan = [k for k, q in enumerate(asked) if 'fan edit' in q or 'scene pack' in q]
        self.assertTrue(names and all(k > i_own for k in names), asked)
        self.assertTrue(not fan or min(fan) > max(names), asked)

    def test_a_search_worked_before_goes_first(self):
        _, asked = self.run_steps([], worked=['Ram Ravan yudh Ramayan'], limit=2)
        self.assertEqual(asked[0], 'Ram Ravan yudh Ramayan')

    def test_the_diagnosis_says_why(self):
        n = ss.derive_need(WAR, {})
        run, _ = self.run_steps([])
        self.assertIn('nothing at all came back', ss.diagnosis(run['steps'], n))
        self.assertIn('probably not on YouTube', ss.diagnosis(run['steps'], n))
        broad, _ = self.run_steps([('Ram', [hit(i, f'Ramayan 1987 episode {i}') for i in range(1, 10)])])
        text = ss.diagnosis(broad['steps'], n)
        self.assertIn('too broad: 9 results, none naming Ram and Ravan', text)
        nofilm, _ = self.run_steps([('Ram', [hit(i, f'Ram fight number {i}') for i in range(1, 3)])], limit=1)
        self.assertNotIn('no film named', ss.diagnosis(nofilm['steps'], ss.derive_need({**WAR, 'subject': {
            'type': 'referenced_film', 'who': 'Ram (Arun Govil)'}}, {})))
        self.assertIn('no film named', ss.diagnosis(nofilm['steps'], n))
        self.assertEqual(ss.diagnosis([], n), '')

    def test_the_dry_run_lists_the_steps(self):
        lines = ss.preview_lines(WAR, ss.derive_need(WAR, {}), own=['Ramayan 1987 official trailer'])
        text = '\n'.join(lines)
        self.assertIn('need (code): exact: Ram + Ravan', text)
        self.assertIn('too broad', text)
        self.assertIn('too narrow', text)
        self.assertIn("the planner's own words", text)


class InTheSearch(unittest.TestCase):
    """search_item, with YouTube and the downloads faked."""

    def fake(self, answers, fetched):
        def youtube(q):
            return next((h for k, h in answers if k in q), [])

        def fetch(h, film, seen):
            if h['id'] in seen:
                return None
            seen.add(h['id'])
            fetched.append(h['id'])
            return {'asset': f"yt:{h['id']}", 'title': h['title'], 'official': h['official'], 'fp': {'z': 3.0},
                    'video': f"{h['id']}.mp4"}

        def cands(srcs, texts, dur, want_text=False, n=6):
            out = [{'asset': s['asset'], 'title': s['title'], 'official': s['official'], 'in': 0.0, 'out': 3.0,
                    'shot': [0.0, 3.0], 'at': 1.0, 'score': 0.3, 'z': 3.0} for s in srcs]
            return out, moments.strength(out) if out else 'none'
        return [mock.patch.object(assets, 'youtube_search', youtube), mock.patch.object(broll, '_fetch_source', fetch),
                mock.patch.object(moments, 'candidates', cands), mock.patch.object(assets, 'tmdb_images', lambda *a, **k: []),
                mock.patch.object(broll, 'by_quality', lambda c, reorder=True: c),
                mock.patch.object(broll, 'gif_candidates', lambda *a, **k: [])]

    def search(self, item, answers, on=True):
        fetched, patches = [], self.fake(answers, [])
        fetched = []
        patches = self.fake(answers, fetched)
        patches.append(mock.patch.object(broll, 'steps_on', lambda: on))
        for p in patches:
            p.start()
        try:
            return broll.search_item(dict(item), {}, thorough=True), fetched
        finally:
            for p in reversed(patches):
                p.stop()

    def test_the_steps_are_kept_with_the_find(self):
        answers = [('Ram Ravan', [hit(1, 'Ram vs Ravan war scene Ramayan 1987', dur=100),
                                  hit(2, 'Ram Ravan final war Ramayan 1987 HD', dur=120),
                                  hit(3, 'Ramayan 1987 episode 70 full', dur=800)])]
        f, fetched = self.search(WAR, answers)
        self.assertEqual(len(f['steps']), 1)
        self.assertEqual(f['steps'][0]['verdict'], 'enough')
        self.assertEqual(f['need']['must'], ['Ram', 'Ravan'])
        self.assertEqual(f['tried'][0]['verdict'], 'enough')
        self.assertEqual(f['tried'][0]['naming_all'], 2)
        self.assertEqual(f['tried'][0]['kept'], len(fetched))
        self.assertTrue(set(fetched) >= {hit(1, '')['id'], hit(2, '')['id']})              # the best by score are fetched
        self.assertTrue(f['candidates'])

    def test_a_place_left_empty_says_why(self):
        f, fetched = self.search(WAR, [])
        self.assertEqual(fetched, [])
        self.assertIn('nothing at all came back', f['diagnosis'])
        # 6 on YouTube, and (2.1.0) up to 3 each on Dailymotion and the Archive when YouTube gave too few
        self.assertLessEqual(len(f['steps']), 6 + 2 * broll.OTHER_SITE_STEPS)
        self.assertEqual(f['status'], 'none')

    def test_steps_off_is_the_search_as_before(self):
        calls = []
        with mock.patch.object(broll, '_video_sources', lambda q, *a, **k: calls.append(list(q)) or []), \
                mock.patch.object(broll, 'steps_on', lambda: False), mock.patch.object(moments, 'candidates',
                                                                                       lambda *a, **k: ([], 'none')), \
                mock.patch.object(assets, 'tmdb_images', lambda *a, **k: []), \
                mock.patch.object(broll, 'gif_candidates', lambda *a, **k: []):
            f = broll.search_item(dict(WAR), {})
        self.assertEqual(calls[0], ['Ramayan 1987 official trailer', 'Ramayan 1987 official trailer',
                                    'Ramayan 1987 official teaser'])     # his own search, then the trailer ones, as ever
        self.assertNotIn('steps', f)
        self.assertNotIn('need', f)

    def test_the_fan_step_never_repeats_a_search(self):
        asked = []

        def youtube(q):
            asked.append(q)
            return []
        item = {**CUTE, 'fan_search': ['Hanuman Ramayan 1987 scene']}
        fetched = []
        patches = self.fake([], fetched) + [mock.patch.object(broll, 'steps_on', lambda: True),
                                            mock.patch.object(assets, 'youtube_search', youtube),
                                            mock.patch.object(broll, '_video_sources',
                                                              lambda q, *a, **k: asked.extend(q) or [])]
        for p in patches:
            p.start()
        try:
            broll.search_item(item, {})
        finally:
            for p in reversed(patches):
                p.stop()
        for i, q in enumerate(asked):
            self.assertFalse(ss.near_repeat(q, asked[:i]), q)
        self.assertLessEqual(len(asked), 6)

    def test_the_other_kind_of_source_is_one_place_to_plug_into(self):
        gif = {'asset': 'giphy:G1', 'z': 1.0}
        with mock.patch.object(broll, 'gif_candidates', lambda *a, **k: [gif]), \
                mock.patch.object(broll, 'settings', lambda: {'broll_gif_sources': ['giphy']}):
            self.assertEqual(broll.other_kind_of_source(WAR, [], 3.0, []), [gif])


class Findings(unittest.TestCase):
    def test_a_measured_verdict_makes_the_finding(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'proj'
            (pdir / 'broll').mkdir(parents=True)
            import json
            (pdir / 'broll' / 'finds.json').write_text(json.dumps({'P1': {'subject': 'ram', 'tried': [
                {'source': 'youtube', 'query': 'Ram Ravan Ramayan 1987 scene', 'results': 3, 'naming_it': 0,
                 'naming_all': 0, 'verdict': 'narrow', 'kept': 0},
                {'source': 'youtube', 'query': 'Ramayan scene', 'results': 8, 'naming_it': 1, 'naming_all': 1,
                 'verdict': 'broad', 'kept': 0},
                {'source': 'youtube', 'query': 'Ram Ravan yudh', 'results': 6, 'naming_it': 3, 'naming_all': 3,
                 'verdict': 'enough', 'kept': 3}]}}), encoding='utf-8')
            kinds = sorted(f['kind'] for f in findings.from_search(pdir))
            self.assertEqual(kinds, ['good', 'search_too_broad', 'search_too_narrow'])


if __name__ == '__main__':
    unittest.main()
