"""011 phase 1: findings and measures. A made-up video (a Ramayan review) in a temporary folder with the files the
steps write: the critic's merged findings, the searches, a judge's answers, the storyboard replies, his asks, the
changes from Resolve. Nothing real, no internet; the database is the test's own."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import assets, findings, library, learn


def put(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False) if not isinstance(doc, str) else doc, encoding='utf-8')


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
        self.p = self.root / 'ramayan-review'
        self.make()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def make(self):
        p = self.p
        put(p / 'project.json', {'name': 'ramayan-review', 'genre': 'review', 'duration': 600.0})
        put(p / 'timeline.json', {'duration': 300.0})
        item = {'kind': 'wrong_subject', 'how_bad': 'must', 't': 41.0, 'beat': 12, 'ids': ['P5'], 'sigs': ['aa11'],
                'what': 'Lakshman is on screen while he talks about Hanuman', 'fix': 'start the clip later',
                'by': ['critic'], 'id': 'X1'}
        card = {'kind': 'card_left', 'how_bad': 'must', 't': 10.0, 'beat': 3, 'ids': ['P2'], 'sigs': ['bb22'],
                'what': 'a purple card P2', 'fix': 'find a picture', 'by': ['code'], 'id': 'X2'}
        put(p / 'critic' / 'fixes.json', {
            'fix': [item], 'pending': [], 'for_you': [],
            'done': [{**card, 'status': 'fixed', 'round': 2}], 'skipped': [], 'good': ['Sita scene works well'],
            'scores': [{'round': 1, 'total': 7.8}, {'round': 2, 'total': 9.6}]})
        put(p / 'broll' / 'finds.json', {
            'P5': {'status': 'strong', 'subject': 'hanuman', 'what': 'Hanuman leaps', 'tried': [
                {'source': "the researcher's pool", 'query': 'Hanuman', 'results': 4},
                {'source': 'youtube', 'query': 'Ram', 'results': 9, 'naming_it': 1, 'kept': 0},
                {'source': 'youtube', 'query': 'Hanuman leap Ramayan 1987', 'results': 8, 'naming_it': 6, 'kept': 2}]},
            'P9': {'status': 'weak', 'subject': 'sita', 'what': 'Sita in the garden', 'tried': [
                {'source': 'youtube', 'query': 'Sita Ashok Vatika', 'results': 0}]}})
        put(p / 'broll' / 'judge-01.json', {'picks': [{'item': 'P9', 'pick': None, 'why': 'no clip shows Sita'},
                                                       {'item': 'P5', 'pick': 'C1', 'why': 'right one'}]})
        put(p / 'broll' / 'judge-00-kept.json', {'picks': [{'item': 'P1', 'pick': None, 'why': 'old'}]})
        put(p / 'storyboard' / 'first-replies.json', {
            'submitted': '2026-12-01T10:00:00', 'page': 'first', 'approve': True, 'general': '',
            'replies': [{'n': 4, 't': 9.5, 'line': 'L6', 'ids': ['P5'], 'what': ['B-roll P5 (small)'],
                         'reply': 'use full screen for b-roll'}]})
        put(p / 'storyboard' / 'answers-history.jsonl', json.dumps(
            {'submitted': '2026-12-01T10:00:00', 'page': 'first', 'replies': [
                {'n': 4, 't': 9.5, 'line': 'L6', 'ids': ['P5'], 'what': ['B-roll P5 (small)'],
                 'reply': 'use full screen for b-roll'}]}) + '\n')
        rec = {'when': '2026-12-02T09:00:00', 'project': 'ramayan-review', 'kind': 'asked', 'action': 'storyboard',
               'target': 'Beat 7', 'to': 'make the zoom smaller on the Ravan laugh', 'had': {},
               'context': {'line': 'L20', 'say': 'Ravan laughs', 't': 77.0}}
        (p / 'studio').mkdir(parents=True, exist_ok=True)
        (p / 'studio' / 'corrections.jsonl').write_text(
            json.dumps(rec) + '\n' + json.dumps({**rec, 'when': '2026-12-02T09:05:00', 'to': 'the wording is not great',
                                                 'finding_kind': 'caption_wrong'}) + '\n', encoding='utf-8')
        put(p / 'learn' / 'changes.json', {
            'made': '2026-12-03T08:00:00', 'cut': {'back': [{'kind': 'words', 'at': 5.0, 'line': 'L3', 'text': 'Jai Shri Ram',
                                                             'seconds': 1.2}], 'more': [{'kind': 'pause', 'at': 8.0,
                                                                                         'line': '', 'text': '', 'seconds': 0.9}]},
            'zooms': [{'kind': 'punch', 'change': 'off', 'at': 20.0}], 'markers': [{'at': 30.0, 'name': 'check', 'note': 'x'}],
            'clips': [{'cat': 'broll', 'change': 'swapped', 'at': 41.0, 'label': 'Lakshman', 'with': 'Hanuman'},
                      {'cat': 'broll', 'change': 'longer', 'at': 50.0, 'label': 'Sita'}],
            'yours': [{'cat': 'title', 'what': 'Jai Hanuman', 'at': 60.0}]})


class Findings(Base):
    def test_every_source_becomes_findings(self):
        got = findings.read_project(self.p)
        kinds = {(f['found_by'], f['kind']) for f in got}
        self.assertIn(('critic', 'wrong_subject'), kinds)
        self.assertIn(('check', 'card_left'), kinds)               # a check the critic carries (by code)
        self.assertIn(('critic', 'good'), kinds)
        self.assertIn(('check', 'search_too_broad'), kinds)        # 9 results, 1 naming it
        self.assertIn(('check', 'search_too_narrow'), kinds)       # nothing for the Sita search
        self.assertIn(('check', 'good'), kinds)                    # the search that gave 2 clips to use
        self.assertIn(('check', 'place_weak'), kinds)
        self.assertIn(('judge', 'place_empty'), kinds)
        self.assertIn(('you', 'layout_wanted'), kinds)             # "use full screen"
        self.assertIn(('you', 'zoom_changed'), kinds)              # his words: zoom
        self.assertIn(('you', 'caption_wrong'), kinds)             # the kind Claude picked wins
        for k in ('cut_too_much', 'pacing_slow', 'zoom_removed', 'clip_swapped', 'clip_too_short', 'added_by_you',
                  'note_in_resolve'):
            self.assertIn(('final edit', k), kinds)
        self.assertTrue(all(f['kind'] in findings.KINDS for f in got))
        # the judge's old kept answers are not read again; the pool and links are not searches
        self.assertFalse(any(f['item'] == 'P1' for f in got if f.get('item')))
        self.assertFalse(any(f.get('query') == 'Hanuman' for f in got))

    def test_statuses_and_rounds(self):
        got = {f['kind']: f for f in findings.read_project(self.p) if f['stage'] == 'critic'}
        self.assertEqual(got['card_left']['status'], 'fixed')
        self.assertEqual(got['wrong_subject']['status'], 'open')
        self.assertEqual(got['wrong_subject']['how_bad'], 'must')

    def test_kept_once_and_marked(self):
        a = findings.collect(self.p)
        b = findings.collect(self.p)
        self.assertEqual(a[0], b[0])
        self.assertEqual(b[1], 0)                                   # nothing new the second time
        with library.connect() as con:
            n = con.execute('SELECT COUNT(*) FROM findings').fetchone()[0]
            self.assertEqual(n, a[0])
            self.assertEqual(con.execute('SELECT DISTINCT genre FROM findings').fetchone()[0], 'review')
            self.assertEqual(con.execute('SELECT SUM(test) FROM findings').fetchone()[0], 0)

    def test_a_status_he_set_stays(self):
        findings.collect(self.p)
        with library.connect(write=True) as con:
            con.execute("UPDATE findings SET status = 'on purpose' WHERE kind = 'wrong_subject'")
        findings.collect(self.p)
        with library.connect() as con:
            self.assertEqual(con.execute("SELECT status FROM findings WHERE kind = 'wrong_subject'").fetchone()[0],
                             'on purpose')

    def test_a_new_asked_is_kept_at_once(self):
        findings.collect(self.p)
        learn.asked(self.p, 'the Sita clip must be longer', 'L8', 'plan', kind='clip_too_short')   # keeps it by itself
        with library.connect() as con:
            r = con.execute("SELECT kind, found_by FROM findings WHERE fix LIKE 'the Sita clip%'").fetchone()
            self.assertEqual(tuple(r), ('clip_too_short', 'you'))
        self.assertEqual(findings.collect(self.p)[1], 0)             # reading the files again adds nothing

    def test_test_video_is_marked(self):
        t = self.root / 'fresh-test-ramayan'
        put(t / 'project.json', {'name': 'x', 'genre': 'list'})
        put(t / 'critic' / 'fixes.json', {'fix': [{'kind': 'repeat', 't': 3.0, 'what': 'same shot twice', 'by': ['critic'],
                                                   'sigs': ['cc']}], 'scores': []})
        findings.collect(t)
        with library.connect() as con:
            self.assertEqual(con.execute("SELECT test FROM findings WHERE project = 'fresh-test-ramayan'").fetchone()[0], 1)
        self.assertIn('the test video', findings.report())

    def test_a_damaged_file_loses_only_its_own_findings(self):
        (self.p / 'broll' / 'finds.json').write_text('{ not json', encoding='utf-8')
        (self.p / 'learn' / 'changes.json').write_text('[1, 2', encoding='utf-8')
        got = findings.read_project(self.p)
        self.assertTrue(any(f['stage'] == 'critic' for f in got))
        self.assertFalse(any(f['stage'] == 'search' for f in got))

    def test_kind_from_his_words(self):
        for words, kind in (('use full screen', 'layout_wanted'), ('smaller zoom please', 'zoom_changed'),
                            ('the music is loud', 'sound_changed'), ('use my link for Sita', 'source_wanted'),
                            ('something unusual', 'other')):
            self.assertEqual(findings.guess_kind(words), kind, words)


class Reports(Base):
    def test_findings_report_filters(self):
        findings.collect(self.p)
        text = findings.report()
        self.assertIn('wrong_subject', text)
        self.assertIn('by kind', text)
        only = findings.report(kind='card_left')
        self.assertIn('card_left', only)
        self.assertNotIn('wrong_subject  ', only)
        self.assertIn('Hanuman', findings.report(person='hanuman'))
        self.assertIn('no findings', findings.report(kind='audio_cut'))

    def test_measures(self):
        m = findings.measures(self.p)
        self.assertEqual((m['critic_first'], m['critic_last'], m['critic_rounds']), (7.8, 9.6, 2))
        self.assertEqual(m['must_fixes'], 2)
        self.assertEqual(m['minutes'], 5.0)
        self.assertEqual(m['places'], 2)
        self.assertEqual(m['places_filled'], 1)
        self.assertEqual(m['searches'], 3)                          # the pool is not a search
        self.assertEqual(m['searches_per_filled'], 3.0)
        self.assertEqual(m['corrections'], 3)                       # 1 storyboard reply, 2 asks
        self.assertEqual(m['per_10_min'], 6.0)
        self.assertIsNone(m['rules_given'])                         # phase 2

    def test_progress_one_row_per_video(self):
        findings.collect(self.p)
        other = self.root / 'second-video'
        put(other / 'critic' / 'fixes.json', {'fix': [], 'scores': [{'round': 1, 'total': 8.7}]})
        findings.collect(other)
        findings.collect(self.p)
        text = findings.progress_text()
        self.assertIn('ramayan-review', text)
        self.assertIn('second-video', text)
        self.assertIn('7.8', text)
        self.assertIn('8.7', text)
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM progress').fetchone()[0], 2)

    def test_empty(self):
        self.assertIn('no findings kept yet', findings.report())
        self.assertIn('no video measured', findings.progress_text())

    def test_safe_collect_never_stops_a_step(self):
        with mock.patch.object(findings, 'collect', side_effect=RuntimeError('locked')):
            with mock.patch.dict('os.environ', {'EDITKARO_LIBRARY': 'on'}):
                self.assertIsNone(findings.collect_safe(self.p))

    def test_the_old_database_gets_the_new_tables(self):
        with library.connect() as con:
            con.execute('PRAGMA user_version = 1')
            con.execute('DROP TABLE findings')
            con.execute('DROP TABLE progress')
        findings.collect(self.p)                                    # opens it again: the tables come back
        with library.connect() as con:
            self.assertGreater(con.execute('SELECT COUNT(*) FROM findings').fetchone()[0], 0)


if __name__ == '__main__':
    unittest.main()
