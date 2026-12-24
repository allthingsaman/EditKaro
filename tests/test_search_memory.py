"""2.1.0 (vision 011, phase 5): searches remembered. Every search is a row in the library's `queries` table, linked to
the sources it found, the stretch picked, the uses and the final edit; the searches that worked are step 1 next time (never
the only step), the ones that failed are skipped for the same people and the same kind of need, and the researcher is told
both in 4 lines a person. Made-up Ramayan examples; no internet, a library of the test's own."""
import contextlib
import datetime
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, broll, library, queries, searchsteps as ss  # noqa: E402
from editkaro.common import save_json  # noqa: E402
from tests.test_search_steps import WAR, InTheSearch, hit  # noqa: E402

NEED = {'kind': 'exact', 'must': ['Ram', 'Ravan'], 'doing': 'the war', 'in': 'Ramayan (1987)', 'by': 'code'}


def tried(query, results=8, named=2, kept=2, site='youtube', step=1, assets_=None, name='specific'):
    return {'source': site, 'query': query, 'results': results, 'naming_it': named, 'naming_all': named,
            'naming_film': named, 'step': step, 'step_name': name, 'why': 'first', 'verdict': 'enough' if named >= 2 else 'narrow',
            'kept': kept, 'downloaded': kept, 'assets': assets_ if assets_ is not None else []}


def cand(c, asset, a=1.0, b=4.0):
    return {'c': c, 'asset': asset, 'title': asset, 'in': a, 'out': b, 'z': 3.0, 'official': False, 'video': f'{asset}.mp4'}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib'
        self.patches = [mock.patch.object(assets, 'library', lambda: self.lib),
                        mock.patch.object(assets, 'CACHE', self.root),
                        mock.patch.object(library, 'settings', lambda: {})]
        for p in self.patches:
            p.start()
        self.lib.mkdir()
        self.pdir = self.root / 'out' / 'ramayan-review'
        (self.pdir / 'broll').mkdir(parents=True)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def project(self, name, finds, items=None):
        pdir = self.root / 'out' / name
        (pdir / 'broll').mkdir(parents=True, exist_ok=True)
        save_json(pdir / 'broll' / 'finds.json', finds)
        save_json(pdir / 'plan.json', {'items': items if items is not None else [{**WAR, 'need': NEED}]})
        return pdir

    def rows(self, where='1'):
        with library.connect() as con:
            return con.execute(f'SELECT project, item, subjects, need, site, text, results, naming_all, kept, downloaded, '
                               f'picked, used, in_final, test FROM queries WHERE {where} ORDER BY id').fetchall()

    def put_row(self, project, text, subjects='ram|ravan', need='exact', site='youtube', results=8, named=2, kept=2,
                picked=0, used=0, date=None, test=0, final=None, item='P1'):
        with library.connect(write=True) as con:
            con.execute('INSERT INTO queries (project, item, subjects, need, site, text, results, naming_all, kept, '
                        'downloaded, picked, used, in_final, test, date) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (project, item, subjects, need, site, text, results, named, kept, kept, picked, used, final, test,
                         date or datetime.date.today().isoformat()))


class KeepingThem(Base):
    def test_every_search_is_a_row_linked_to_what_it_found(self):
        finds = {'P1': {'status': 'strong', 'need': NEED, 'subject': 'ramayan', 'tried': [
            {'source': "the researcher's pool", 'query': 'Ram', 'results': 2},
            tried('Ram Ravan Ramayan 1987 scene war', assets_=['yt:aaa', 'yt:bbb']),
            tried('Ram vs Ravan fan edit', named=0, kept=0, step=2),
            {'source': 'giphy', 'query': 'Ram Ravan', 'results': 4}],
            'candidates': [cand('C1', 'yt:aaa'), cand('C2', 'yt:bbb')]}}
        pdir = self.project('ramayan-review', finds)
        self.assertEqual(queries.record(pdir), 3)
        rows = self.rows()
        self.assertEqual([r[5] for r in rows], ['Ram Ravan Ramayan 1987 scene war', 'Ram vs Ravan fan edit', 'Ram Ravan'])
        self.assertEqual(rows[0][2:5], ('ram|ravan', 'exact', 'youtube'))
        self.assertEqual((rows[0][6], rows[0][7], rows[0][8], rows[0][9]), (8, 2, 2, 2))
        with library.connect() as con:
            linked = con.execute('SELECT source, approx FROM query_sources ORDER BY source').fetchall()
        self.assertEqual(linked, [('yt:aaa', 0), ('yt:bbb', 0)])

    def test_again_never_doubles_and_never_forgets_a_pick(self):
        finds = {'P1': {'need': NEED, 'tried': [tried('Ram Ravan war', assets_=['yt:aaa'])],
                        'candidates': [cand('C1', 'yt:aaa')]}}
        pdir = self.project('ramayan-review', finds)
        queries.record(pdir)
        with library.connect(write=True) as con:
            con.execute('UPDATE queries SET picked = 1, used = 1, in_final = 1')
        finds['P1']['tried'][0]['results'] = 9
        save_json(pdir / 'broll' / 'finds.json', finds)
        queries.record(pdir)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0][6], rows[0][10], rows[0][11], rows[0][12]), (9, 1, 1, 1))

    def test_picked_used_and_the_final_edit(self):
        finds = {'P1': {'need': NEED, 'tried': [tried('Ram Ravan war scene', assets_=['yt:aaa', 'yt:bbb']),
                                               tried('Ram Ravan yudh', step=2, kept=0, named=0, results=3)],
                        'candidates': [cand('C1', 'yt:aaa', 2.0, 5.0), cand('C2', 'yt:bbb')]}}
        pdir = self.project('ramayan-review', finds)
        assets.remember('yt:aaa', source='youtube', title='the war')
        assets.remember('yt:bbb', source='youtube', title='the other')
        with library.connect(write=True) as con:
            con.execute("INSERT INTO moments (source, start_s, end_s, who, what, latest) VALUES ('yt:aaa', 0, 9, 'Ram', 'war', 1)")
        picks = {'picks': [{'item': 'P1', 'pick': 'C1', 'in': 2.0, 'out': 5.0}], 'quick_check': {'ok': [], 'reject': []}}
        self.assertEqual(queries.settle(pdir, picks), (1, 0))                  # picked, not placed yet
        assets.remember('yt:aaa', used=[{'project': 'ramayan-review', 'item': 'P1', 'date': '2026-12-17'}])
        self.assertEqual(queries.settle(pdir, picks), (1, 1))
        row = self.rows("text = 'Ram Ravan war scene'")[0]
        self.assertEqual((row[10], row[11], row[12]), (1, 1, None))             # in the final edit: not known yet
        with library.connect() as con:
            s = con.execute("SELECT picked, used, start_s, end_s, moment FROM query_sources WHERE source = 'yt:aaa'").fetchone()
            other = con.execute("SELECT picked FROM query_sources WHERE source = 'yt:bbb'").fetchone()
        self.assertEqual(s[:4], (1, 1, 2.0, 5.0))
        self.assertIsNotNone(s[4])                                              # the map's stretch it sits in
        self.assertEqual(other, (0,))
        self.assertEqual(self.rows("text = 'Ram Ravan yudh'")[0][10:12], (0, 0))
        (pdir / 'learn').mkdir()
        save_json(pdir / 'learn' / 'changes.json', {'clips': []})
        self.assertEqual(queries.mark_final(pdir), 1)
        self.assertEqual(self.rows("text = 'Ram Ravan war scene'")[0][12], 1)
        save_json(pdir / 'learn' / 'changes.json', {'clips': [{'change': 'deleted', 'label': 'P1 the war'}]})
        queries.mark_final(pdir)
        self.assertEqual(self.rows("text = 'Ram Ravan war scene'")[0][12], 0)

    def test_an_older_log_links_a_clip_to_the_first_search_that_kept_something(self):
        old = {'source': 'youtube', 'query': 'Ram Ravan trailer', 'results': 8, 'naming_it': 8, 'kept': 2}
        old2 = {'source': 'youtube', 'query': 'Ram Ravan teaser', 'results': 8, 'naming_it': 8, 'kept': 2}
        finds = {'P1': {'need': NEED, 'tried': [old, old2], 'candidates': [cand('C1', 'yt:aaa')]}}
        pdir = self.project('ramayan-review', finds)
        queries.record(pdir)
        with library.connect() as con:
            got = con.execute('SELECT q.text, s.approx FROM query_sources s JOIN queries q ON q.id = s.query').fetchall()
        self.assertEqual(got, [('Ram Ravan trailer', 1)])

    def test_a_clip_not_from_the_log_is_not_linked_to_a_search(self):
        finds = {'P1': {'need': NEED, 'tried': [tried('Ram Ravan war', assets_=['yt:aaa'])],
                        'candidates': [cand('C1', 'yt:aaa'), cand('C2', 'yt:from-the-pool')]}}
        queries.record(self.project('ramayan-review', finds))
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT source FROM query_sources').fetchall(), [('yt:aaa',)])


class AskingIt(Base):
    def test_what_worked_comes_first_best_first(self):
        self.put_row('video-a', 'Ram Ravan war', picked=1)
        self.put_row('video-b', 'Ram Ravan Ramayan scene', picked=1, used=1)
        self.put_row('video-c', 'Ram Ravan battle fan edit', picked=1, used=1, final=1)
        self.put_row('video-c', 'Ram Ravan nothing', kept=0, named=0)
        self.assertEqual(queries.worked_for(NEED, 'youtube', 'new-video'),
                         ['Ram Ravan battle fan edit', 'Ram Ravan Ramayan scene'])         # in the final, then used; at most 2
        self.assertEqual(queries.worked_for(NEED, 'youtube', 'video-c'), ['Ram Ravan Ramayan scene', 'Ram Ravan war'])   # not its own

    def test_only_the_same_people_the_same_need_and_the_same_site(self):
        self.put_row('video-a', 'Ram Ravan war', picked=1)
        self.put_row('video-a', 'Ram intro', subjects='ram', need='intro', picked=1)
        self.put_row('video-a', 'Ram Ravan war giphy', site='giphy', picked=1)
        self.assertEqual(queries.worked_for({**NEED, 'kind': 'intro'}, 'youtube', 'new'), [])
        self.assertEqual(queries.worked_for({**NEED, 'must': ['Ram']}, 'youtube', 'new'), [])
        self.assertEqual(queries.worked_for({**NEED, 'must': ['RAVAN', 'ram']}, 'giphy', 'new'), ['Ram Ravan war giphy'])
        self.assertEqual(queries.worked_for({**NEED, 'must': []}, 'youtube', 'new'), [])

    def test_a_failed_search_is_skipped_for_the_same_person_and_need_only(self):
        self.put_row('video-a', 'Ram Ravan HD', results=9, named=0, kept=0)
        self.put_row('video-a', 'Ram Ravan war', results=9, named=0, kept=0)
        self.put_row('video-b', 'Ram Ravan war', picked=1)                          # worked once somewhere: never "failed"
        self.put_row('video-a', 'Ram Ravan intro words', subjects='ram|ravan', need='intro', results=0, named=0, kept=0)
        self.assertEqual(queries.failed_for(NEED, 'youtube', 'new'), ['Ram Ravan HD'])
        self.assertEqual(queries.failed_for({**NEED, 'kind': 'intro'}, 'youtube', 'new'), ['Ram Ravan intro words'])
        self.assertEqual(queries.failed_for({**NEED, 'must': ['Sita']}, 'youtube', 'new'), [])
        self.assertEqual(queries.failed_for(NEED, 'giphy', 'new'), [])

    def test_an_old_failure_is_tried_again_and_the_test_video_is_never_used(self):
        old = (datetime.date.today() - datetime.timedelta(days=queries.FAILED_DAYS + 5)).isoformat()
        self.put_row('video-a', 'Ram Ravan old words', results=0, named=0, kept=0, date=old)
        self.put_row('video-b', 'Ram Ravan test words', results=0, named=0, kept=0, test=1)
        self.put_row('video-b', 'Ram Ravan test worked', picked=1, test=1)
        self.assertEqual(queries.failed_for(NEED, 'youtube', 'new'), [])
        self.assertEqual(queries.worked_for(NEED, 'youtube', 'new'), [])
        self.assertIn('test video: not used', queries.report())                  # shown, marked

    def test_off_asks_and_remembers_nothing(self):
        self.put_row('video-a', 'Ram Ravan war', picked=1)
        with mock.patch.object(queries, 'settings', lambda: {'search_memory': False}):
            self.assertEqual(queries.worked_for(NEED, 'youtube', 'new'), [])
            self.assertEqual(queries.failed_for(NEED, 'youtube', 'new'), [])
            self.assertEqual(queries.researcher_lines(['Ram'], 'new'), [])
            self.assertEqual(queries.record_place(self.pdir, 'P1', {'tried': [tried('x y')]}), 0)
        self.assertEqual(len(self.rows()), 1)


class InTheSteps(Base):
    def test_worked_before_is_step_1_and_the_specific_search_still_runs(self):
        asked = []

        def search(q):
            asked.append(q)
            return [hit(len(asked) * 10 + i, f'Ram Ravan war Ramayan 1987 part {len(asked)}{i}') for i in (1, 2, 3)]
        run = ss.run(ss.derive_need(WAR, {}), search, worked=['Ram Ravan yudh Ramayan'], limit=6)
        self.assertEqual(asked[0], 'Ram Ravan yudh Ramayan')
        self.assertEqual(run['steps'][0]['name'], 'worked before')
        self.assertEqual(run['steps'][0]['verdict'], 'enough')
        self.assertEqual(len(asked), 2, asked)                            # never the only step
        self.assertEqual(run['steps'][1]['name'], 'specific')
        self.assertTrue(run['enough'])

    def test_a_second_worked_search_runs_after_the_specific_one(self):
        asked = []
        run = ss.run(ss.derive_need(WAR, {}), lambda q: asked.append(q) or [], worked=['Ram Ravan war A', 'Ram Ravan Lanka B'],
                     limit=4)
        self.assertEqual(asked[0], 'Ram Ravan war A')
        self.assertEqual(run['steps'][1]['name'], 'specific')
        self.assertEqual(asked[2], 'Ram Ravan Lanka B')

    def search(self, answers, project='new-video'):
        fetched = []
        patches = InTheSearch.fake(self, answers, fetched)
        patches.append(mock.patch.object(broll, 'steps_on', lambda: True))
        patches.append(mock.patch.object(broll, 'video_sites', lambda hint=None: ['youtube']))
        calls = []
        started = []
        for p in patches:
            p.start()
            started.append(p)
        inner = assets.youtube_search

        def spy(q):
            calls.append(q)
            return inner(q)
        spy_patch = mock.patch.object(assets, 'youtube_search', spy)
        spy_patch.start()
        patches.append(spy_patch)
        try:
            return broll.search_item(dict(WAR), {}, project=project), calls
        finally:
            for p in reversed(patches):
                p.stop()
    def test_the_search_runs_what_worked_first_and_never_what_failed(self):
        self.put_row('video-a', 'Ram Ravan yudh Ramayan fan edit', picked=1, used=1)
        self.put_row('video-a', 'Ram Ravan Ramayan 1987 scene war', results=9, named=0, kept=0)   # the specific words failed
        answers = [('Ram Ravan', [hit(1, 'Ram vs Ravan war Ramayan 1987 scene'), hit(2, 'Ram Ravan final war Ramayan 1987')])]
        f, calls = self.search(answers)
        self.assertEqual(calls[0], 'Ram Ravan yudh Ramayan fan edit')
        self.assertNotIn('Ram Ravan Ramayan 1987 scene war', calls)                 # failed for the same people and need
        self.assertEqual(f['remembered'], {'worked': ['Ram Ravan yudh Ramayan fan edit'],
                                           'skipped': ['Ram Ravan Ramayan 1987 scene war']})
        self.assertEqual(f['steps'][0]['name'], 'worked before')
        self.assertTrue(len(f['steps']) >= 2)                                        # and its own search after it

    def test_a_failure_of_another_need_does_not_stop_the_search(self):
        self.put_row('video-a', 'Ram Ravan Ramayan 1987 scene war', need='intro', results=9, named=0, kept=0)
        answers = [('Ram Ravan', [hit(1, 'Ram vs Ravan war Ramayan 1987 scene'), hit(2, 'Ram Ravan final war Ramayan 1987')])]
        f, calls = self.search(answers)
        self.assertEqual(calls[0], 'Ram Ravan Ramayan 1987 scene war')
        self.assertNotIn('remembered', f)

    def test_the_dry_run_shows_step_1_and_the_skipped_ones(self):
        lines = ss.preview_lines(WAR, ss.derive_need(WAR, {}), worked=['Ram Ravan yudh'], failed=['Ram Ravan HD'])
        text = '\n'.join(lines)
        self.assertIn('step 1 (worked before): Ram Ravan yudh', text)
        self.assertIn('not run (failed before for these people): Ram Ravan HD', text)


class TellingTheResearcher(Base):
    def test_four_lines_a_person_the_worked_first(self):
        for i in range(3):
            self.put_row(f'video-{i}', f'Ram Ravan war words {i}', picked=1, used=i % 2)
        for i in range(3):
            self.put_row(f'video-f{i}', f'Ram Ravan nothing {i}', results=7, named=0, kept=0)
        lines = queries.researcher_lines(['Ram', 'Arun Govil'], 'new-video')
        self.assertEqual(len(lines), 4)
        self.assertEqual([l.split(' (')[0].strip() for l in lines],
                         ['SEARCH THAT WORKED'] * 2 + ["DON'T SEARCH AGAIN"] * 2)
        self.assertIn('"Ram Ravan war words 1"', lines[0])                           # used first
        self.assertIn('7 results, none naming them', lines[2])

    def test_one_kind_fills_what_the_other_leaves(self):
        for i in range(5):
            self.put_row(f'video-{i}', f'Ram Ravan nothing {i}', results=0, named=0, kept=0)
        self.assertEqual(len(queries.researcher_lines(['Ram'], 'new-video')), 4)
        self.assertEqual(queries.researcher_lines(['Sita'], 'new-video'), [])         # nothing about her

    def test_the_researchers_input_has_them(self):
        self.put_row('video-a', 'Ram Ravan yudh Ramayan fan edit', picked=1, used=1, final=1)
        from editkaro import libraryfirst
        snap = mock.MagicMock(moments=[], used={}, sources={})
        cov = {'names': ['Ram'], 'places': {}}
        lines = libraryfirst.library_lines(self.pdir, {'names': ['Ram'], 'key': 'k'}, cov, snap)
        self.assertTrue(any('SEARCH THAT WORKED' in l and 'still in his final edit' in l for l in lines), lines)


class LookingAtIt(Base):
    def test_the_report_lists_worked_and_failed_by_person(self):
        self.put_row('video-a', 'Ram Ravan war', picked=1, used=1, final=1)
        self.put_row('video-a', 'Ram Ravan HD', results=9, named=0, kept=0)
        self.put_row('video-a', 'Sita garden', subjects='sita', need='intro', picked=1)
        text = queries.report()
        self.assertIn('3 searches remembered, from 1 video(s); 2 found a clip that was picked or used', text)
        self.assertIn('ram + ravan: 1 worked, 1 failed', text)
        self.assertIn('worked (YouTube, an exact scene): "Ram Ravan war"', text)
        self.assertIn('failed (YouTube): "Ram Ravan HD" (9 results, 0 naming them)', text)
        only = queries.report('Sita')
        self.assertIn('sita: 1 worked, 0 failed', only)
        self.assertNotIn('Ram Ravan war', only)

    def test_library_searches_prints_it(self):
        self.put_row('video-a', 'Ram Ravan war', picked=1)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(sys, 'argv', ['library', '--searches', '--person', 'ram']):
            library.main()
        self.assertIn('Ram Ravan war', out.getvalue())

    def test_an_empty_memory_says_so(self):
        self.assertIn('no searches remembered yet', queries.report())


if __name__ == '__main__':
    unittest.main()
