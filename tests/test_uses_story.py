"""2.1.0 (vision 010, phase 4): each video's story. Made-up Ramayan videos in a temporary folder: where each clip went
(line, layout, the judge's reason), what happened to it (approved at the storyboard, replaced or removed by him, flagged by
the critic, kept in his final edit), `library --history`, and the hints from patterns of 3 or more. No internet, a library
of the test's own."""
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from editkaro import assets, broll, findings, library, usestory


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
                        mock.patch.object(library, 'settings', lambda: {}),
                        mock.patch.object(usestory, 'settings', lambda: {})]
        for p in self.patches:
            p.start()
        self.lib.mkdir()
        for aid in ('yt:bridge', 'yt:duel', 'yt:leap', 'yt:garden'):
            library.remember(aid, {'title': aid, 'kind': 'video'})

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def video(self, name, genre='review', picks=(('P1', 'yt:duel', 2.0, 5.0, 'full', 'Ravan'),
                                                  ('P2', 'yt:leap', 10.0, 12.0, 'corner', 'Hanuman')), mood='playful'):
        """A made-up video: V2 holds the picks; the plan says the line, the picks say why."""
        p = self.root / 'out' / name
        put(p / 'project.json', {'name': name, 'genre': genre, 'duration': 120.0})
        v2, media, items, pk = [], {}, [], []
        for k, (iid, aid, a, b, layout, who) in enumerate(picks, 1):
            media[f'a{k}'] = {'asset': aid, 'kind': 'asset', 'offset': 100.0}
            v2.append({'media': f'a{k}', 'src_in': a, 'src_out': b, 'rec_in': 10.0 * k, 'len_f': 75, 'plan': iid,
                       'layout': layout, 'still': False, 'label': f'{iid} {who}'})
            items.append({'id': iid, 'anchor': {'line': f'L{k * 3}', 'say': f'then {who} came'}, 'layout': layout,
                          'need': {'must': [who]}})
            pk.append({'item': iid, 'pick': 'C1', 'why': f'C1 shows {who} clearly'})
        put(p / 'timeline.json', {'fps': '25/1', 'tracks': {'V2': v2}, 'media': media, 'duration': 120.0})
        put(p / 'plan.json', {'items': items})
        put(p / 'picks.json', {'picks': pk, 'quick_check': {'ok': [], 'reject': []}})
        return p

    def place(self, p):
        tl = json.loads((p / 'timeline.json').read_text(encoding='utf-8'))
        return usestory.record(p, tl, None, json.loads((p / 'picks.json').read_text(encoding='utf-8')), 25)

    def uses(self, project, cols='item, source, status, line, layout, why, edit_from, edit_to, source_in, source_out'):
        with library.connect() as con:
            return con.execute(f'SELECT {cols} FROM uses WHERE project = ? ORDER BY item, id', (project,)).fetchall()


class WhereItWent(Base):
    def test_a_place_keeps_its_line_layout_reason_and_seconds(self):
        p = self.video('ramayan-review')
        self.assertEqual(self.place(p), 2)
        self.assertEqual(self.uses('ramayan-review'), [
            ('P1', 'yt:duel', 'placed', 'L3', 'full', 'C1 shows Ravan clearly', 10.0, 13.0, 102.0, 105.0),
            ('P2', 'yt:leap', 'placed', 'L6', 'corner', 'C1 shows Hanuman clearly', 20.0, 23.0, 110.0, 112.0)])

    def test_placing_again_is_still_one_use_for_each_place(self):
        p = self.video('ramayan-review')
        self.place(p)
        self.place(p)
        self.assertEqual(len(self.uses('ramayan-review')), 2)

    def test_a_place_that_went_to_another_source_is_replaced_and_one_dropped_is_removed(self):
        p = self.video('ramayan-review')
        self.place(p)
        p = self.video('ramayan-review', picks=(('P1', 'yt:bridge', 1.0, 4.0, 'full', 'Ravan'),))
        self.place(p)
        got = {(r[0], r[1]): r[2] for r in self.uses('ramayan-review')}
        self.assertEqual(got, {('P1', 'yt:bridge'): 'placed', ('P1', 'yt:duel'): 'replaced', ('P2', 'yt:leap'): 'removed'})
        self.assertEqual(self.uses('ramayan-review', 'replaced_by')[0][0], 'yt:bridge')

    def test_a_picture_has_no_seconds_of_a_source(self):
        p = self.video('ramayan-review')
        tl = json.loads((p / 'timeline.json').read_text(encoding='utf-8'))
        tl['tracks']['V2'][0]['still'] = True
        self.assertIsNone(usestory.rows_of(p, tl, None, None, 25)[0]['source_in'])

    def test_the_mood_comes_from_the_moment_it_was_cut_from(self):
        library.save_map('yt:duel', [{'a': 100.0, 'b': 108.0, 'who': 'Ravan', 'what': 'the duel', 'mood': 'grim, tense'}], 'claude')
        self.place(self.video('ramayan-review'))
        self.assertEqual(self.uses('ramayan-review', 'mood')[0][0], 'grim, tense')


class WhatHappened(Base):
    def setUp(self):
        super().setUp()
        self.p = self.video('ramayan-review', picks=(('P1', 'yt:duel', 2.0, 5.0, 'full', 'Ravan'),
                                                     ('P2', 'yt:leap', 10.0, 12.0, 'corner', 'Hanuman'),
                                                     ('P3', 'yt:garden', 3.0, 6.0, 'full', 'Sita')))
        self.place(self.p)

    def status(self):
        return {r[0]: r[2] for r in self.uses('ramayan-review')}

    def answered(self, replies):
        put(self.p / 'storyboard' / 'replies.json', {'submitted': '2026-12-15T11:00:00', 'page': 'last', 'approve': True,
                                                    'general': '', 'replies': replies})

    def test_what_he_did_not_answer_at_the_storyboard_is_approved(self):
        self.answered([{'n': 2, 'ids': ['P2'], 'what': ['B-roll P2'], 'reply': 'make it full screen'}])
        findings.collect(self.p)
        findings.collect(self.p)                                      # (again: the events stay)
        self.assertEqual(self.status(), {'P1': 'approved', 'P2': 'placed', 'P3': 'approved'})
        with library.connect() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM findings WHERE event = 'approved'").fetchone()[0], 2)

    def test_his_words_replace_remove_or_only_ask(self):
        self.answered([{'n': 1, 'ids': ['P1'], 'what': ['B-roll P1'], 'reply': 'swap this for another duel'},
                       {'n': 2, 'ids': ['P2'], 'what': ['B-roll P2'], 'reply': 'remove this picture'},
                       {'n': 3, 'ids': ['Z1', 'P3'], 'what': ['zoom, B-roll P3'], 'reply': 'remove the zoom'}])
        findings.collect(self.p)
        self.assertEqual(self.status(), {'P1': 'replaced', 'P2': 'removed', 'P3': 'placed'})
        with library.connect() as con:
            ev = con.execute('SELECT u.item, f.event, f.fix FROM findings f JOIN uses u ON u.id = f.use WHERE f.event '
                             'IN (\'replaced\', \'removed\', \'asked\') ORDER BY u.item').fetchall()
        self.assertEqual([(i, e) for i, e, _ in ev], [('P1', 'replaced'), ('P2', 'removed'), ('P3', 'asked')])
        self.assertIn('another duel', ev[0][2])

    def test_the_critic_flag_is_linked_to_its_clip(self):
        put(self.p / 'critic' / 'fixes.json', {'fix': [{'kind': 'wrong_subject', 'how_bad': 'must', 't': 12.0, 'ids': ['P1'],
                                                       'sigs': ['aa'], 'what': 'not Ravan', 'by': ['critic'], 'id': 'X1'}],
                                              'done': [], 'skipped': [], 'good': [], 'scores': []})
        findings.collect(self.p)
        with library.connect() as con:
            row = con.execute('SELECT u.item, f.event FROM findings f JOIN uses u ON u.id = f.use WHERE f.kind = '
                              '\'wrong_subject\'').fetchone()
        self.assertEqual(row, ('P1', 'flagged'))
        self.assertEqual(self.status()['P1'], 'placed')               # a flag alone changes nothing

    def test_his_final_edit_keeps_what_stayed_and_names_what_he_changed(self):
        put(self.p / 'learn' / 'changes.json', {'made': '2026-12-16T10:00:00', 'clips': [
            {'cat': 'V2', 'label': 'P2 Hanuman', 'at': 20.0, 'change': 'deleted'},
            {'cat': 'V2', 'label': 'P3 Sita', 'at': 30.0, 'change': 'swapped', 'with': 'a clip of his'}]})
        self.answered([])
        findings.collect(self.p)
        self.assertEqual(self.status(), {'P1': 'in_final', 'P2': 'removed', 'P3': 'replaced'})

    def test_reading_the_files_again_changes_nothing(self):
        self.answered([{'n': 1, 'ids': ['P1'], 'what': [], 'reply': 'swap this'}])
        findings.collect(self.p)
        with library.connect() as con:
            before = con.execute('SELECT COUNT(*) FROM findings').fetchone()[0]
        findings.collect(self.p)
        with library.connect() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM findings').fetchone()[0], before)
        self.assertEqual(self.status()['P1'], 'replaced')

    def test_a_clip_put_aside_by_placing_again_keeps_that_story(self):
        self.answered([])
        findings.collect(self.p)
        p = self.video('ramayan-review', picks=(('P1', 'yt:bridge', 1.0, 4.0, 'full', 'Ravan'),))
        (p / 'storyboard').mkdir(exist_ok=True)
        self.place(p)
        findings.collect(p)
        got = {(r[0], r[1]): r[2] for r in self.uses('ramayan-review')}
        self.assertEqual(got[('P1', 'yt:duel')], 'replaced')
        self.assertEqual(got[('P2', 'yt:leap')], 'removed')


class TheHistory(Base):
    def test_the_story_of_a_video_use_by_use(self):
        p = self.video('ramayan-review')
        self.place(p)
        put(p / 'storyboard' / 'replies.json', {'submitted': '2026-12-15T11:00:00', 'replies': [
            {'n': 2, 'ids': ['P2'], 'what': [], 'reply': 'remove this picture'}]})
        findings.collect(p)
        text = usestory.history('ramayan-review')
        self.assertIn('ramayan-review: 2 use(s)', text)
        self.assertIn('P1    approved   L3 "then Ravan came" | at 0:10.0-0:13.0 | yt:duel 102.0-105.0 s | full', text)
        self.assertIn('why: C1 shows Ravan clearly', text)
        self.assertIn('- approved at the storyboard', text)
        self.assertIn('- he removed it: "remove this picture"', text)

    def test_the_story_of_a_person_is_by_video(self):
        self.place(self.video('ramayan-review'))
        self.place(self.video('ramayan-lanka', picks=(('P7', 'yt:bridge', 0.0, 3.0, 'full', 'Ravan'),)))
        text = usestory.history('ravan')
        self.assertIn('ravan: 2 use(s) in 2 video(s)', text)
        self.assertIn('ramayan-review', text)
        self.assertIn('ramayan-lanka', text)
        self.assertNotIn('Hanuman', text.replace('Hanuman came', ''))

    def test_the_test_video_is_marked(self):
        self.place(self.video('fresh-test-copy'))
        self.assertIn('the test video', usestory.history('fresh-test-copy'))

    def test_a_name_with_nothing_says_what_is_kept(self):
        self.place(self.video('ramayan-review'))
        self.assertIn('nothing kept about "Sugriv" yet', usestory.history('Sugriv'))

    def test_the_library_command_shows_it(self):
        self.place(self.video('ramayan-review'))
        out = io.StringIO()
        with mock.patch('sys.argv', ['library', '--history', 'ramayan-review']), redirect_stdout(out):
            library.main()
        self.assertIn('ramayan-review: 2 use(s)', out.getvalue())


class Hints(Base):
    def changed(self, name, n, verb='replaced', mood='grim', who='Ravan', genre='review', words='swap it'):
        picks = tuple((f'P{k}', 'yt:duel', 1.0, 3.0, 'full', who) for k in range(1, n + 1))
        p = self.video(name, genre, picks)
        library.save_map('yt:duel', [{'a': 100.0, 'b': 110.0, 'who': who, 'what': 'x', 'mood': mood}], 'claude')
        self.place(p)
        put(p / 'storyboard' / 'replies.json', {'submitted': '2026-12-15T11:00:00', 'replies': [
            {'n': k, 'ids': [f'P{k}'], 'what': [], 'reply': words} for k in range(1, n + 1)]})
        findings.collect(p)
        return p

    def test_three_of_the_same_change_become_a_hint(self):
        self.changed('ramayan-one', 2)
        self.changed('ramayan-two', 1)
        got = usestory.patterns('review', 'ramayan-new')
        self.assertEqual(got[0]['what'], 'you replaced 3 grim clips of Ravan')
        self.assertEqual(got[0]['videos'], ['ramayan-one', 'ramayan-two'])

    def test_one_or_two_are_never_a_hint(self):
        self.changed('ramayan-one', 2)
        self.assertEqual(usestory.patterns('review', 'ramayan-new'), [])

    def test_only_videos_of_the_same_kind_count(self):
        self.changed('ramayan-one', 2, genre='gaming')
        self.changed('ramayan-two', 1)
        self.assertEqual(usestory.patterns('review', 'ramayan-new'), [])

    def test_the_test_video_and_this_video_never_count(self):
        self.changed('fresh-test-one', 3)
        self.assertEqual(usestory.patterns('review', 'ramayan-new'), [])
        self.changed('ramayan-new', 3)
        self.assertEqual(usestory.patterns('review', 'ramayan-new'), [])

    def test_a_change_of_layout_is_not_a_replacement(self):
        self.changed('ramayan-one', 3, words='make it full screen')
        self.assertEqual([h for h in usestory.patterns('review', 'new') if 'replaced' in h['what']], [])

    def test_the_hint_says_it_is_a_hint_and_goes_to_the_planner_and_the_judge(self):
        self.changed('ramayan-one', 3)
        new = self.video('ramayan-new')
        for who, word in (('planner', 'plan this video'), ('judge', 'weigh it')):
            line = usestory.hint_lines(new, who)[0]
            self.assertIn('you replaced 3 grim clips of Ravan (in 1 earlier video(s))', line)
            self.assertIn('not a rule', line)
            self.assertIn(word, line)
        with mock.patch.object(usestory, 'settings', lambda: {'history_hints': False}):
            self.assertEqual(usestory.hint_lines(new, 'planner'), [])

    def test_the_judge_input_carries_the_hint(self):
        body = broll.judge_body(1, [('S1.jpg', ['ITEM P1: the duel'])], [], ['FROM YOUR EARLIER VIDEOS (a hint): x'])
        self.assertLess(body.index('FROM YOUR EARLIER VIDEOS (a hint): x'), body.index('SHEET broll/sheets/S1.jpg'))


class TheDatabase(unittest.TestCase):
    def test_an_older_database_gets_the_new_columns(self):
        con = sqlite3.connect(':memory:')
        con.executescript(library.TABLES.split('-- 010 phase 3')[0])
        library._schema(con)
        self.assertIn('why', {r[1] for r in con.execute('PRAGMA table_info(uses)')})
        self.assertIn('use', {r[1] for r in con.execute('PRAGMA table_info(findings)')})
        library._schema(con)                                          # again: nothing changes, nothing fails
        con.close()


if __name__ == '__main__':
    unittest.main()
