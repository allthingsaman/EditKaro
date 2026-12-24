"""011 phase 3: lessons at every step. Made-up Ramayan videos, rules and findings in a temporary folder; the rules file and
the database are the test's own (the owner's are never opened)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import assets, broll, critic, findings, lessons, library, polish, research, rulefacts, studio, takes


def put(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False) if not isinstance(doc, str) else doc, encoding='utf-8')


class Lessons(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.rules_md = self.root / 'rules.md'
        self.patches = [mock.patch.object(assets, 'library', lambda: self.root / 'lib'),
                        mock.patch.object(assets, 'CACHE', self.root),
                        mock.patch.object(library, 'settings', lambda: {}),
                        mock.patch.object(studio, 'RULES', self.rules_md),
                        mock.patch.object(lessons, 'settings', lambda: {})]
        for p in self.patches:
            p.start()
        self.n = 0
        self.review = self.video('ramayan-review', 'review', 'Hanuman leaps over the sea and Ravan laughs.')
        self.gaming = self.video('ramayan-game', 'gaming', 'We play the Ramayan game today.')

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def video(self, name, genre, said=''):
        put(self.root / name / 'project.json', {'name': name, 'genre': genre, 'created': '2026-12-10T10:00:00'})
        put(self.root / name / 'transcript' / 'words.json', [{'w': w} for w in said.split()])
        return self.root / name

    def rule(self, text, section, reach='every video', kind=None, made='2026-12-01T00:00:00'):
        num = studio.add_rule(text, section, 'test')
        rulefacts.note_new(num, reach, kind, 'test')
        with library.connect(write=True) as con:
            con.execute('UPDATE rules SET made = ? WHERE num = ?', (made, num))
        return num

    def find(self, project, kind, genre='review', status='open', test=0):
        self.n += 1
        row = {'key': f'k{self.n}', 'project': project, 'test': test, 'found_by': 'critic', 'stage': 'critic', 'kind': kind,
               'genre': genre, 'status': status, 'beat': self.n, 'what': 'x', 'made': f'2026-12-0{self.n % 9 + 1}T10:00:00'}
        with library.connect(write=True) as con:
            con.execute(f'INSERT INTO findings ({", ".join(row)}) VALUES ({", ".join("?" * len(row))})', tuple(row.values()))

    # ---------------------------------------------------------------- the rules chosen

    def test_a_rule_reaches_only_the_steps_and_videos_it_is_for(self):
        self.rule('Keep what he said twice.', 'Clean cut', kind='cut_too_much')
        self.rule('No memes in serious parts.', 'B-roll and GIFs')
        self.rule('Louder music at the end.', 'Polish', kind='music_too_loud')
        text = lambda pdir, step: '\n'.join(lessons.block(pdir, step))
        self.assertIn('R1 Keep what he said twice.', text(self.review, 'cut'))
        self.assertNotIn('Louder music', text(self.review, 'cut'))
        self.assertIn('R2 No memes', text(self.review, 'plan'))
        self.assertIn('R2 No memes', text(self.review, 'judge'))
        self.assertIn('R2 No memes', text(self.review, 'research'))
        self.assertNotIn('R2', text(self.review, 'polish'))
        self.assertIn('R3 Louder music', text(self.review, 'polish'))
        self.assertNotIn('R3', text(self.review, 'plan'))
        self.assertIn('R1', text(self.review, 'critic'))              # the critic looks at the whole edit
        self.assertIn('R3', text(self.review, 'critic'))

    def test_nothing_from_another_kind_of_video_or_person_slips_in(self):
        self.rule('In reviews: keep B-roll short.', 'B-roll and GIFs', reach='kind:review', kind='clip_too_long')
        self.rule('In games: no B-roll at all.', 'B-roll and GIFs', reach='kind:gaming', kind='too_much_broll')
        self.rule('Hanuman: his own leap, not the fan edit.', 'B-roll and GIFs', reach='subject:hanuman', kind='wrong_subject')
        self.rule('Sita: the garden scene.', 'B-roll and GIFs', reach='subject:sita', kind='wrong_subject')
        got = '\n'.join(lessons.block(self.review, 'plan'))
        self.assertIn('R1', got)
        self.assertIn('R3', got)                                         # Hanuman is in this video
        self.assertNotIn('R2', got)                                      # a game
        self.assertNotIn('R4', got)                                      # Sita is not said in it
        game = '\n'.join(lessons.block(self.gaming, 'plan'))
        self.assertIn('R2', game)
        self.assertNotIn('R1', game)
        self.assertNotIn('R3', game)

    def test_the_best_fit_comes_first_then_the_commonest_mistake_then_the_newest(self):
        self.rule('Every video, rare.', 'B-roll and GIFs', kind='too_much_broll', made='2026-12-09T00:00:00')
        self.rule('Every video, common.', 'B-roll and GIFs', kind='mood_mismatch', made='2026-12-01T00:00:00')
        self.rule('Every video, common, newer.', 'B-roll and GIFs', kind='mood_mismatch', made='2026-12-05T00:00:00')
        self.rule('Reviews.', 'B-roll and GIFs', reach='kind:review', kind='face_gone', made='2026-12-02T00:00:00')
        for v in ('a', 'b', 'c'):
            self.find(v, 'mood_mismatch')
        order = [r['num'] for r in lessons.chosen_rules(self.review, 'plan')]
        self.assertEqual(order, [4, 3, 2, 1])

    def test_under_the_cap_with_many_long_rules(self):
        for k in range(30):
            self.rule(f'Rule number {k} says: ' + 'keep the face on screen when a joke lands, ' * 8, 'B-roll and GIFs')
        out = lessons.block(self.review, 'plan')
        self.assertLessEqual(len(out) - 1, lessons.MAX_LINES)
        self.assertLessEqual(lessons.tokens('\n'.join(out)), lessons.MAX_TOKENS)
        self.assertGreaterEqual(len(out), 2)
        self.assertIn('R30', '\n'.join(out))                              # the newest of equal reach comes first

    def test_a_judge_with_no_rule_gets_no_empty_part_but_a_planner_says_none(self):
        self.assertEqual(lessons.lines(self.review, 'judge'), [])
        self.assertEqual(lessons.lines(self.review, 'cut'), [])
        self.assertIn('none fit', '\n'.join(lessons.lines(self.review, 'plan')))

    def test_off_gives_exactly_the_old_inputs(self):
        self.rule('A rule for the cut.', 'Clean cut')
        self.rule('A rule for B-roll.', 'B-roll and GIFs')
        with mock.patch.object(lessons, 'settings', lambda: {'lessons_to_helpers': False}):
            self.assertEqual(lessons.lines(self.review, 'plan'), ['RULES: ' + studio.rules_line(self.review)])
            self.assertIn('R1 A rule for the cut. R2 A rule for B-roll.', lessons.lines(self.review, 'polish')[0])
            self.assertEqual(lessons.lines(self.review, 'judge'), [])
            self.assertEqual(lessons.lines(self.review, 'cut'), [])

    def test_a_projects_own_rules_file_is_used_as_before(self):
        self.rule('Main rule.', 'B-roll and GIFs')
        (self.review / 'rules.md').write_text('# Rules\n## B-roll and GIFs\n- **R7** Only for this video. (2026-12-20, x)\n')
        got = '\n'.join(lessons.block(self.review, 'plan'))
        self.assertIn('R7 Only for this video.', got)
        self.assertNotIn('Main rule', got)

    # ---------------------------------------------------------------- the helpers' files

    def test_the_inputs_of_the_helpers(self):
        self.rule('Keep what he said twice.', 'Clean cut')
        self.rule('Full screen is the default for B-roll.', 'B-roll and GIFs')
        self.rule('A whoosh only on a reveal.', 'Polish')
        self.assertIn('- R3 A whoosh only on a reveal.', '\n'.join(lessons.lines(self.review, 'polish')))
        tl = {'duration': 60.0, 'width': 1920, 'height': 1080, 'fps': '25/1', 'frames': 1500, 'tracks': {}}
        head = critic.head_lines(self.review, tl, [], 1)
        self.assertTrue(any(h.startswith('LESSONS') for h in head))
        self.assertFalse(any(h.startswith('RULES:') for h in head))
        self.assertIn('- R2 Full screen is the default for B-roll.', head)
        research_head = research._video_lines(self.review)
        self.assertFalse(any(h.startswith(('RULES:', 'LESSONS')) for h in research_head))   # per file, with the notes
        with mock.patch.object(lessons, 'settings', lambda: {'lessons_to_helpers': False}):
            head = critic.head_lines(self.review, tl, [], 1)
            self.assertTrue(any(h.startswith('RULES: R1 Keep') for h in head))
            self.assertTrue(any(h.startswith('RULES:') for h in research._video_lines(self.review)))

    # ---------------------------------------------------------------- people

    def research_row(self, subject, project, names, notes):
        data = {'works': [{'title': 'Ramayan', 'year': 1987}], 'notes': notes}
        with library.connect(write=True) as con:
            con.execute('INSERT INTO research (subject, project, date, need, names, data) VALUES (?, ?, ?, ?, ?, ?)',
                        (subject, project, '2026-12-01', 'exact', '|'.join(names), json.dumps(data)))

    def test_the_researcher_gets_a_note_for_each_person_in_the_file_only(self):
        self.research_row('hanuman', 'old-one', ['hanuman'], 'The serial\'s own channel has every episode.')
        self.research_row('sita', 'old-one', ['sita'], 'Mostly in the garden scenes.')
        self.research_row('ravan', 'fresh-test-x', ['ravan'], 'A note from the test video.')
        got = '\n'.join(lessons.block(self.review, 'research', [{'names': ['Hanuman']}, {'names': ['Ravan']}]))
        self.assertIn("about Hanuman (from old-one): The serial's own channel", got)
        self.assertNotIn('garden', got)                                    # Sita is not in this file
        self.assertNotIn('test video', got)                                # the test video's research does not count
        self.assertNotIn('best works', got)                                # earlier research is the library part's job

    def test_notes_and_rules_share_the_cap(self):
        for k in range(12):
            self.rule(f'Search rule {k}: ' + 'use the actor\'s name too. ' * 6, 'B-roll and GIFs')
        self.research_row('hanuman', 'old-one', ['hanuman'], 'Note. ' * 60)
        out = lessons.block(self.review, 'research', [{'names': ['Hanuman']}])
        self.assertLessEqual(len(out) - 1, lessons.MAX_LINES)
        self.assertLessEqual(lessons.tokens('\n'.join(out)), lessons.MAX_TOKENS)
        self.assertTrue(any('about Hanuman' in ln for ln in out))

    # ---------------------------------------------------------------- CHECK AGAIN

    def test_check_again_names_the_commonest_mistakes_and_nothing_else(self):
        for v, kinds in (('r1', ('too_much_broll', 'mood_mismatch', 'good')), ('r2', ('too_much_broll', 'mood_mismatch')),
                         ('r3', ('too_much_broll', 'repeat')), ('r4', ('too_much_broll',))):
            for k in kinds:
                self.find(v, k, status='fixed' if k == 'too_much_broll' else 'open')
        self.find('g1', 'cut_in_word', genre='gaming')
        self.find('g2', 'cut_in_word', genre='gaming')
        out = lessons.check_again(self.review)
        self.assertEqual(len(out), 1)
        line = out[0]
        self.assertIn('too much B-roll over his face (4 of 4)', line)
        self.assertIn("a clip's mood against the line (2 of 4)", line)
        self.assertNotIn('the same shot twice', line)                       # seen in one video only: no pattern
        self.assertNotIn('something that worked well', line)
        self.assertNotIn('a cut inside a word', line)                       # another kind of video
        for word in ('fixed', 'skipped', 'open', 'r1', 'r2'):               # blind: never what was done, never which video
            self.assertNotIn(word, line)
        self.assertIn(line, lessons.block(self.review, 'critic'))
        self.assertNotIn('CHECK AGAIN', '\n'.join(lessons.block(self.review, 'plan')))

    def test_check_again_needs_two_earlier_videos_and_leaves_out_the_test_video(self):
        self.find('r1', 'too_much_broll')
        self.assertEqual(lessons.check_again(self.review), [])
        self.find('fresh-test-a', 'too_much_broll', test=1)
        self.find('fresh-test-b', 'too_much_broll', test=1)
        self.assertEqual(lessons.check_again(self.review), [])              # the test video does not count
        self.find('r2', 'too_much_broll')
        self.assertEqual(len(lessons.check_again(self.review)), 1)
        self.assertEqual(lessons.check_again(self.root / 'no-kind'), [])    # no kind of video: nothing to compare

    def test_at_most_five_kinds(self):
        kinds = ['too_much_broll', 'mood_mismatch', 'repeat', 'face_gone', 'watermark', 'slow_start', 'random_zoom']
        for v in ('r1', 'r2'):
            for k in kinds:
                self.find(v, k)
        line = lessons.check_again(self.review)[0]
        self.assertEqual(line.count(' of 2)'), lessons.CHECK_KINDS)

    def test_the_take_decider_part_and_the_judge_sheets_carry_lessons(self):
        self.rule('Keep what he said twice.', 'Clean cut')
        self.rule('A clip starts on its subject.', 'B-roll and GIFs')
        cut = '\n'.join(lessons.lines(self.review, 'cut'))
        judge = '\n'.join(lessons.lines(self.review, 'judge'))
        self.assertIn('R1', cut)
        self.assertNotIn('R2', cut)
        self.assertIn('R2', judge)
        self.assertNotIn('R1', judge)
        body = broll.judge_body(1, [('S.jpg', ['A'])], ['HEAD'], lessons.lines(self.review, 'judge'))
        self.assertIn('R2 A clip starts on its subject.', '\n'.join(body))


if __name__ == '__main__':
    unittest.main()
