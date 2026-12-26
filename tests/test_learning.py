"""011 phase 1: findings and measures. A made-up video (a Ramayan review) in a temporary folder with the files the
steps write: the critic's merged findings, the searches, a judge's answers, the storyboard replies, his asks, the
changes from Resolve. Nothing real, no internet; the database is the test's own."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import assets, findings, library, learn, rulefacts, studio, viewrules


ROOT = Path(__file__).resolve().parent.parent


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
        for p in reversed(self.patches):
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

    def test_a_made_up_project_never_reaches_the_real_findings(self):
        """EK-020: "lt" and "lt2", two tests' projects, were in the owner's findings (test_learn run by hand, without
        `run.py test`'s switches), and four rules were offered from them. A project in the computer's temporary folder
        is a test's or a demo's: the owner's own library never takes it."""
        with mock.patch.object(library, 'is_main', lambda: True):
            self.assertEqual(findings.collect(self.p), (0, 0))
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM findings').fetchone()[0], 0)
        self.assertGreater(findings.collect(self.p)[0], 0)          # a test's own library: as before

    def test_the_switches_are_off_however_a_test_is_started(self):
        import subprocess
        env = {k: v for k, v in os.environ.items() if not k.startswith('EDITKARO_')}
        got = subprocess.run([sys.executable, '-c', 'import tests, os; print(*(os.environ.get(k) for k in '
                              '("EDITKARO_LIBRARY", "EDITKARO_KEYS", "EDITKARO_PREFERENCES", "EDITKARO_CARD")))'],
                             cwd=str(ROOT), env=env, capture_output=True, text=True)
        self.assertEqual(got.stdout.split(), ['off'] * 4, got.stderr)

    def test_a_made_up_video_is_forgotten_a_real_one_never(self):
        findings.collect(self.p)
        other = self.root / 'sita-review'
        put(other / 'critic' / 'fixes.json', {'fix': [], 'scores': [{'round': 1, 'total': 8.7}]})
        findings.collect(other)
        out = self.root / 'output'
        (out / 'sita-review').mkdir(parents=True)
        with mock.patch.object(findings, 'OUTPUT', out), mock.patch('sys.stdout'):
            n = findings.collect(self.p)[0]
            self.assertEqual(findings.forget(self.p.name), n)
            with self.assertRaises(SystemExit):
                findings.forget('sita-review')                      # its folder is there: a real video
            with self.assertRaises(SystemExit):
                findings.forget('no-such-video')
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM findings').fetchone()[0], 0)
            self.assertEqual([r[0] for r in con.execute('SELECT project FROM progress')], ['sita-review'])
        self.assertEqual(len(list((library.db_path().parent / 'library-backups').glob('*.db'))), 1)   # a copy first

    def test_the_old_database_gets_the_new_tables(self):
        with library.connect() as con:
            con.execute('PRAGMA user_version = 1')
            con.execute('DROP TABLE findings')
            con.execute('DROP TABLE progress')
        findings.collect(self.p)                                    # opens it again: the tables come back
        with library.connect() as con:
            self.assertGreater(con.execute('SELECT COUNT(*) FROM findings').fetchone()[0], 0)


class Rules(unittest.TestCase):
    """011 phase 2: patterns, offers, votes, held and broke. Made-up Ramayan videos; the rules file and the database are
    the test's own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.rules_md = self.root / 'rules.md'
        self.patches = [mock.patch.object(assets, 'library', lambda: self.root / 'lib'),
                        mock.patch.object(assets, 'CACHE', self.root),
                        mock.patch.object(library, 'settings', lambda: {}),
                        mock.patch.object(studio, 'RULES', self.rules_md)]
        for p in self.patches:
            p.start()
        self.n = 0

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def video(self, name, genre='review', created='2026-12-01T10:00:00', test=False):
        put(self.root / name / 'project.json', {'name': name, 'genre': genre, 'created': created, **({'test': True} if test else {})})
        return self.root / name

    def find(self, project, kind, genre='review', by='critic', status='open', beat=None, item='', subjects=None,
             what='something', fix='', test=0, **more):
        self.n += 1
        row = {'key': f'k{self.n}', 'project': project, 'test': test, 'found_by': by, 'stage': 'critic', 'kind': kind,
               'genre': genre, 'status': status, 'beat': beat or self.n, 'item': item, 'what': what, 'fix': fix,
               'subjects': subjects, 'made': '2026-12-05T10:00:00', **more}
        with library.connect(write=True) as con:
            con.execute(f'INSERT INTO findings ({", ".join(row)}) VALUES ({", ".join("?" * len(row))})', tuple(row.values()))

    def offered(self, **kw):
        return rulefacts.offers(**kw)[0]

    def reviews(self):
        return [o for o in self.offered() if o['type'] == 'review']

    def test_one_correction_gives_no_offer(self):
        self.find('ramayan-review', 'too_much_broll')
        self.assertEqual(self.offered(), [])
        self.assertIn('no rule to offer', rulefacts.offers_text())

    # ---- who is on screen (EK-035): the same wish, not the same kind

    def seen(self, project, kind, detail, genre='gaming', **more):
        self.find(project, kind, genre=genre, by='final edit', detail=detail, **more)

    def test_the_third_place_or_the_second_video(self):
        for n in range(2):
            self.seen('lanka-stream', 'made_up_reaction', 'smile')
            self.assertEqual(self.offered(), [])
        self.seen('lanka-stream', 'made_up_reaction', 'smile')
        o, = self.offered()
        self.assertEqual((o['text'], o['reach'], o['count'], o['detail']),
                         ("Don't make my face large for a small smile, in gaming videos", 'kind:gaming', 3, 'smile'))
        self.assertEqual(o['follows'], {'faces_off': ['smile']})
        self.assertIn('1. Don\'t make my face large for a small smile, in gaming videos. Yes or no?', rulefacts.offers_text())
        self.assertIn('follows it by itself', rulefacts.offers_text())
        self.assertIn('yes: python run.py learn --rules --yes 1   no: --no 1', rulefacts.offers_text())

    def test_one_place_in_two_videos(self):
        self.seen('sita-talks', 'covers_work', 'corner:top left', genre='tutorial')
        self.assertEqual(self.offered(), [])
        self.seen('ram-talks', 'covers_work', 'corner:top left', genre='tutorial')
        o, = self.offered()
        self.assertEqual((o['text'], o['follows']), ('Put me in the top left corner, in tutorial videos', {'corner': 'top left'}))

    def test_a_smile_a_laugh_and_a_shock_are_no_pattern(self):
        for what in ('smile', 'laugh', 'shock'):
            self.seen('lanka-stream', 'made_up_reaction', what)
        self.assertEqual(self.offered(), [])

    def test_opposites_give_no_offer(self):
        for n in range(3):
            self.seen('lanka-stream', 'made_up_reaction', 'smile')
        self.seen('lanka-stream', 'missed_reaction', 'smile')
        self.assertEqual(len(self.offered()), 1)                    # (one of four: he mostly takes them out)
        self.seen('lanka-stream', 'missed_reaction', 'smile')
        self.assertEqual(self.offered(), [])                        # two against three
        for n in range(3):
            self.seen('sita-talks', 'covers_work', f'corner:{("top left", "top right", "top left")[n]}', genre='tutorial')
        self.assertEqual(self.offered(), [])
        for n in range(4):
            self.seen('ram-podcast', 'wrong_view', 'listener:less' if n < 3 else 'listener:more', genre='podcast')
        self.assertEqual([o['detail'] for o in self.offered()], ['listener:less'])

    def test_the_seconds_are_the_middle_of_his(self):
        for s in (2.2, 2.5, 6.0):
            self.seen('lanka-stream', 'reaction_length', 'longer', value=s)
        o, = self.offered()
        self.assertEqual((o['text'], o['follows']), ('Let my large face stay about 2.5 seconds, in gaming videos', {'stay_s': 2.5}))
        self.assertEqual(viewrules.about('reaction_length', 'longer', 9.0)['set'], {'stay_s': 4.0})       # never longer than this

    def test_what_code_cannot_do_is_said(self):
        for n in range(3):
            self.seen('lanka-stream', 'missed_reaction', 'nothing')
        o, = self.offered()
        self.assertIsNone(o['follows'])
        self.assertIn('Claude will watch for it', rulefacts.offers_text())

    def test_only_a_yes_and_only_for_the_next_video(self):
        now, old = self.video('lanka-stream', 'gaming'), self.video('kishkindha', 'gaming', created='2026-12-02T10:00:00')
        for n in range(3):
            self.seen('lanka-stream', 'made_up_reaction', 'smile')
        after = self.video('ayodhya', 'gaming', created='2999-01-01T10:00:00')
        self.assertEqual(rulefacts.view_rules(after), {})           # nothing without a yes
        n = rulefacts.accept('1')
        self.assertIn("Don't make my face large for a small smile, in gaming videos", self.rules_md.read_text(encoding='utf-8'))
        self.assertEqual(rulefacts.view_rules(after), {'faces_off': {'smile': f'R{n}'}})
        self.assertEqual(rulefacts.followed(n), {'faces_off': ['smile']})
        for p in (now, old, self.video('a-review', 'review', created='2999-01-01T10:00:00')):
            self.assertEqual(rulefacts.view_rules(p), {}, p.name)   # not a video that was there before, not another kind
        self.assertEqual(self.offered(), [])                        # and it is not offered again
        with mock.patch('editkaro.common.settings', return_value={'learn_views': False}):
            self.assertEqual(rulefacts.view_rules(after), {})
        self.assertIn('followed by itself', rulefacts.report())
        rulefacts.retire(n, 'no more')
        self.assertEqual(rulefacts.view_rules(after), {})
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT follows, status FROM rules WHERE num = ?', (n,)).fetchall()[0][:2], (None, 'retired'))

    def test_a_no_is_not_asked_again(self):
        for n in range(3):
            self.seen('lanka-stream', 'made_up_reaction', 'smile')
            self.seen('lanka-stream', 'made_up_reaction', 'laugh')
        self.assertEqual(len(self.offered()), 2)
        rulefacts.decline(next(k for k, o in enumerate(self.offered(), 1) if o['detail'] == 'smile'))
        self.assertEqual([o['detail'] for o in self.offered()], ['laugh'])      # (the laugh is another wish)

    def test_his_own_words_for_it(self):
        after = self.video('ayodhya', 'gaming', created='2999-01-01T10:00:00')
        for n in range(3):
            self.seen('lanka-stream', 'reaction_length', 'longer', value=2.5)
        n = rulefacts.accept('1', words='Let my large face stay 3 seconds in gaming videos')
        self.assertEqual(rulefacts.view_rules(after), {'stay_s': (3.0, f'R{n}')})
        n = rulefacts.change(n, 'Let my large face stay about 2 seconds in gaming videos')
        self.assertEqual(rulefacts.view_rules(after), {'stay_s': (2.0, f'R{n}')})
        n = rulefacts.change(n, 'My face stays large as long as I laugh')
        self.assertEqual((rulefacts.view_rules(after), rulefacts.followed(n)), ({}, None))      # nobody but Claude reads that

    def test_a_rule_that_held_or_broke_by_its_reason(self):
        for n in range(3):
            self.seen('lanka-stream', 'made_up_reaction', 'smile')
        n = rulefacts.accept('1')
        after = self.video('ayodhya', 'gaming', created='2999-01-01T10:00:00')
        self.seen('ayodhya', 'made_up_reaction', 'laugh')           # the same kind, another wish
        with library.connect(write=True) as con:
            rulefacts.settle(con, after)
            self.assertEqual(con.execute('SELECT result FROM rule_uses WHERE rule = ?', (n,)).fetchall()[0][0], 'held')
        self.seen('ayodhya', 'missed_reaction', 'smile')            # he puts one back: a vote against it
        with library.connect(write=True) as con:
            rulefacts.settle(con, after)
            self.assertEqual(con.execute('SELECT COUNT(*) FROM rule_votes WHERE rule = ?', (n,)).fetchall()[0][0], 1)
        self.seen('ayodhya', 'made_up_reaction', 'smile')
        with library.connect(write=True) as con:
            rulefacts.settle(con, after)
            self.assertEqual(con.execute('SELECT result FROM rule_uses WHERE rule = ?', (n,)).fetchall()[0][0], 'broke')

    def test_two_videos_give_one_offer_with_the_narrowest_reach(self):
        self.find('list-one', 'too_much_broll', genre='list'.replace('list', 'review'))
        self.find('list-two', 'too_much_broll', genre='review')
        got = self.offered()
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]['kind'], got[0]['reach']), ('too_much_broll', 'kind:review'))
        self.assertEqual(got[0]['videos'], ['list-one', 'list-two'])
        self.assertIn('planner', got[0]['would_change'])

    def test_other_kinds_of_video_give_every_video(self):
        self.find('a', 'mood_mismatch', genre='review')
        self.find('b', 'mood_mismatch', genre='gaming')
        self.assertEqual(self.offered()[0]['reach'], 'every video')

    def test_three_places_in_one_video_give_this_video(self):
        for beat in (3, 8, 12):
            self.find('ramayan-review', 'face_hidden_long', beat=beat)
        got = self.offered()
        self.assertEqual((got[0]['reach'], got[0]['count']), ('project:ramayan-review', 3))

    def test_two_places_in_one_video_and_the_same_place_twice_give_nothing(self):
        self.find('v', 'repeat', beat=4)
        self.find('v', 'repeat', beat=4)                           # the same place, counted once
        self.find('v', 'repeat', beat=9)
        self.assertEqual(self.offered(), [])

    def test_on_purpose_and_the_good_never_count(self):
        self.find('a', 'repeat', status='on purpose')
        self.find('b', 'repeat')
        self.find('a', 'good')
        self.find('b', 'good')
        self.assertEqual(self.offered(), [])

    def test_a_mistake_the_critic_fixed_and_the_searches_never_count(self):
        self.find('a', 'repeat', status='fixed')
        self.find('b', 'repeat', status='fixed')
        self.find('a', 'search_too_narrow')
        self.find('b', 'search_too_narrow')
        self.find('a', 'place_weak', subjects='["Sita"]')
        self.find('b', 'place_weak', subjects='["Sita"]')
        self.assertEqual(self.offered(), [])
        self.find('a', 'repeat', status='skipped')                 # one he was left with counts
        self.find('b', 'repeat', status='open')
        self.assertEqual(len(self.offered()), 1)

    def test_a_person_twice_gives_a_person_offer(self):
        self.find('v', 'wrong_subject', subjects='["Hanuman"]', beat=2)
        self.find('v', 'wrong_subject', subjects='["Hanuman"]', beat=7)
        self.find('v', 'wrong_subject', subjects='["Sita"]', beat=9)
        got = [o for o in self.offered() if o['type'] == 'person']
        self.assertEqual([(o['type'], o['reach']) for o in got], [('person', 'subject:hanuman')])

    def test_his_always_is_an_offer_at_once(self):
        self.find('v', 'layout_wanted', by='you', fix='use full screen for b-roll, every time')
        got = self.offered()
        self.assertEqual((got[0]['type'], got[0]['reach']), ('always', 'every video'))
        self.assertIn('every time', got[0]['text'])

    def test_the_test_video_counts_only_when_released(self):
        self.find('fresh-test-x', 'repeat', test=1)
        self.find('fresh-test-x', 'repeat', test=1)
        self.find('fresh-test-x', 'repeat', test=1)
        self.find('other', 'repeat')
        self.assertEqual(self.offered(), [])
        self.find('fresh-test-x', 'wrong_subject', by='you', fix='always check who is in front', test=1)
        self.assertEqual(self.offered(), [])                       # not even his always
        rulefacts.set_released(True)
        self.assertEqual({o['kind'] for o in self.offered()}, {'repeat', 'wrong_subject'})
        rulefacts.set_released(False)
        self.assertEqual(self.offered(), [])

    def test_at_most_five_offers_a_round(self):
        for k in ('repeat', 'random_zoom', 'watermark', 'slow_start', 'hook_spoils', 'face_gone', 'text_cut_off'):
            self.find('a', k)
            self.find('b', k)
        got, waiting = rulefacts.offers()
        self.assertEqual((len(got), waiting), (5, 2))

    def test_a_yes_writes_the_rule_with_its_record_and_is_not_offered_again(self):
        self.find('a', 'too_much_broll')
        self.find('b', 'too_much_broll')
        before = self.rules_md.exists()
        num = rulefacts.accept(1, 'In review videos, keep his face on screen most of the time.')
        self.assertFalse(before)
        self.assertEqual(num, 1)
        rule = studio.read_rules(self.rules_md)[0]
        self.assertIn('keep his face', rule['text'])
        self.assertIn('from patterns', rule['origin'])
        with library.connect() as con:
            r = con.execute('SELECT kind, reach, stage, status FROM rules WHERE num = 1').fetchone()
            self.assertEqual(tuple(r), ('too_much_broll', 'kind:review', 'plan', 'active'))
            self.assertEqual(con.execute("SELECT COUNT(*) FROM findings WHERE rule = 'R1'").fetchone()[0], 2)
        self.assertEqual(self.offered(), [])
        self.find('c', 'too_much_broll')                           # a third video: the rule exists; no second offer
        self.assertEqual(self.offered(), [])

    def test_a_no_is_remembered(self):
        self.find('a', 'repeat')
        self.find('b', 'repeat')
        rulefacts.decline(1)
        self.assertEqual(self.offered(), [])
        self.assertFalse(self.rules_md.exists())

    def test_nothing_writes_a_rule_by_itself(self):
        self.find('a', 'repeat')
        self.find('b', 'repeat')
        self.offered()
        rulefacts.report()
        self.assertFalse(self.rules_md.exists())

    def make_rule(self, kind='cut_too_much', reach='every video'):
        studio.add_rule('Keep what he said twice.', 'Clean cut', 'test')
        rulefacts.note_new(1, reach, kind, 'by hand')
        with library.connect(write=True) as con:
            con.execute("UPDATE rules SET made = '2026-11-01T00:00:00' WHERE num = 1")

    def test_held_and_broke_are_counted_per_video(self):
        self.make_rule()
        v1, v2 = self.video('one'), self.video('two', created='2026-12-02T10:00:00')
        findings.collect(v1)                                       # nothing came back: held
        self.find('two', 'cut_too_much')
        findings.collect(v2)                                       # the same kind of mistake again: broke
        with library.connect() as con:
            got = {r[0]: r[1] for r in con.execute("SELECT project, result FROM rule_uses WHERE rule = 1")}
            self.assertEqual(got, {'one': 'held', 'two': 'broke'})
            self.assertEqual(tuple(con.execute("SELECT rules_given, rules_held, rules_broke, repeated FROM progress "
                                               "WHERE project = 'two'").fetchone()), (1, 0, 1, 1))
        text = rulefacts.report()
        self.assertIn('held 1, broke 1', text)
        self.assertIn('Keep what he said twice.', text)
        self.assertIn('rules', findings.progress_text())

    def test_a_video_older_than_the_rule_is_not_counted(self):
        self.make_rule()
        findings.collect(self.video('old', created='2026-10-01T10:00:00'))
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM rule_uses').fetchone()[0], 0)

    def test_a_rule_for_a_kind_of_video_is_given_to_that_kind_only(self):
        self.make_rule(reach='kind:gaming')
        findings.collect(self.video('rev', genre='review'))
        findings.collect(self.video('game', genre='gaming'))
        with library.connect() as con:
            self.assertEqual([r[0] for r in con.execute('SELECT project FROM rule_uses')], ['game'])

    def test_the_test_video_is_not_given_rules_until_released(self):
        self.make_rule()
        findings.collect(self.video('fresh-test-y', test=True))
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM rule_uses').fetchone()[0], 0)

    def test_two_votes_against_offer_to_change_it_and_keep_stops_that(self):
        self.make_rule('cut_too_much')                             # a rule: do not cut what he says twice
        for name, day in (('one', '02'), ('two', '03')):
            self.find(name, 'cut_too_little', by='final edit', fix='you cut more')
            findings.collect(self.video(name, created=f'2026-12-{day}T10:00:00'))
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM rule_votes WHERE rule = 1').fetchone()[0], 2)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM findings WHERE rule = 'against R1'").fetchone()[0], 2)
        got = self.reviews()
        self.assertEqual([(o['type'], o['why'], o['rule']) for o in got], [('review', 'votes', 1)])
        with self.assertRaises(rulefacts.RuleError):
            rulefacts.accept(1)                                    # a review is answered with keep, change or retire
        rulefacts.keep(1)
        self.assertEqual(self.reviews(), [])

    def test_one_vote_is_not_enough_and_a_vote_by_hand_counts(self):
        self.make_rule('cut_too_much')
        self.find('one', 'cut_too_little', by='final edit')
        findings.collect(self.video('one', created='2026-12-02T10:00:00'))
        self.assertEqual(self.reviews(), [])
        rulefacts.vote('three', 1, 'he asked for it the other way')
        self.assertEqual(self.reviews()[0]['type'], 'review')

    def test_a_rule_that_broke_two_times_out_of_three_is_offered_for_a_rewrite(self):
        self.make_rule('cut_too_much')
        for name, day, bad in (('one', '02', True), ('two', '03', False), ('three', '04', True)):
            if bad:
                self.find(name, 'cut_too_much')
            findings.collect(self.video(name, created=f'2026-12-{day}T10:00:00'))
        got = self.reviews()
        self.assertEqual([(o['type'], o['why']) for o in got], [('review', 'broke')])
        self.assertIn('2 of the 3', got[0]['would_change'])

    def test_change_and_retire_keep_the_old_rule_listed(self):
        self.make_rule('cut_too_much')
        n = rulefacts.change(1, 'Keep what he said twice, unless he laughs.', reach='kind:review', why='two votes against')
        self.assertEqual(n, 2)
        rules = {r['num']: r for r in studio.read_rules(self.rules_md)}
        self.assertTrue(rules[1]['retired'])
        self.assertIn('changed to R2', rules[1]['origin'])
        self.assertFalse(rules[2]['retired'])
        rulefacts.retire(2, 'it no longer fits')
        text = rulefacts.report()
        self.assertIn('retired (kept, with why)', text)
        self.assertIn('it no longer fits', text)
        self.assertIn('replaced by R2', text)
        with library.connect() as con:
            self.assertEqual(tuple(con.execute('SELECT status, replaced_by FROM rules WHERE num = 1').fetchone()), ('changed', 2))
            self.assertEqual(con.execute('SELECT reach FROM rules WHERE num = 2').fetchone()[0], 'kind:review')

    def test_a_rule_retired_by_hand_in_rules_md_is_followed(self):
        self.make_rule()
        studio.retire_rule(1, 'old', path=self.rules_md)
        self.assertEqual(self.offered(), [])
        self.assertIn('retired', rulefacts.report())
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT status FROM rules WHERE num = 1').fetchone()[0], 'retired')

    def test_the_order_when_rules_disagree(self):
        studio.add_rule('For every video.', 'Polish', 'x')
        studio.add_rule('For reviews.', 'Polish', 'x')
        studio.add_rule('For Hanuman.', 'Polish', 'x')
        studio.add_rule('For gaming.', 'Polish', 'x')
        rulefacts.note_new(2, 'kind:review')
        rulefacts.note_new(3, 'subject:hanuman')
        rulefacts.note_new(4, 'kind:gaming')
        v = self.video('ramayan-review')
        put(v / 'transcript' / 'words.json', [{'w': 'Hanuman'}, {'w': 'leaps'}])
        got = rulefacts.active_rules(v)
        self.assertEqual([r['num'] for r in got], [3, 2, 1])      # gaming is not this video's; person, kind, every
        self.assertEqual(rulefacts.ORDER[0], 'what you said for this video')
        self.assertIn('the first wins', rulefacts.report())

    def test_the_command_line(self):
        import io
        import sys
        from contextlib import redirect_stdout

        def run(*args):
            out = io.StringIO()
            with mock.patch.object(sys, 'argv', ['learn', *args]), redirect_stdout(out):
                learn.main()
            return out.getvalue()
        self.find('a', 'repeat')
        self.find('b', 'repeat')
        self.assertIn('1 rule(s) to offer', run('--rules'))
        self.assertIn('R1 added', run('--rules', '--yes', '1', '--as', 'Never show the same shot twice.'))
        self.assertIn('Never show the same shot twice.', run('--rules'))
        self.assertIn('now count', run('--release-test'))
        self.assertIn('retired', run('--rules', '--retire', '1', '--why', 'it no longer fits'))
        self.assertIn('it no longer fits', run('--rules'))

    def test_a_reach_is_checked(self):
        with self.assertRaises(rulefacts.RuleError):
            rulefacts.norm_reach('somewhere')
        self.assertEqual(rulefacts.norm_reach('kind:Review'), 'kind:review')
        self.assertEqual(rulefacts.norm_reach('every'), 'every video')

    def test_the_old_rules_without_a_record_are_listed_as_such(self):
        studio.add_rule('Written by hand.', 'Polish', 'x')
        rulefacts.note_new(2, 'every video')                       # some other rule has a record
        self.assertIn('no record yet', rulefacts.report())
        rulefacts.link(1, 'random_zoom', 'kind:review')
        self.assertNotIn('no record yet', rulefacts.report())


if __name__ == '__main__':
    unittest.main()
