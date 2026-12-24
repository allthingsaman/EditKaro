"""EK-019 phase 2: the times he reads are the ones in his own recording ("1:41 in your 3:13 video"), and a question is
asked once per video. Made-up Ramayan lines; no internet, no models.

    python run.py test
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import brief as br, questions as qn  # noqa: E402
from editkaro.common import own_clock, own_files, own_where  # noqa: E402
from tests.test_reader import good_brief  # noqa: E402
from tests.test_storyboard import project  # noqa: E402

LANKA = {'name': 'lanka.mp4', 'duration': 60.0, 'offset': 0.0, 'file_duration': 193.4}
# after `move`: a stretch of the same file, then the second recording, then the first file again
MOVED = [{**LANKA, 'duration': 20.0}, {**LANKA, 'duration': 10.0, 'offset': 20.0, 'in': 100.0},
         {'name': 'setu.mp4', 'duration': 15.0, 'offset': 30.0, 'file_duration': 84.5},
         {**LANKA, 'duration': 15.0, 'offset': 45.0, 'in': 20.0}]


def with_sources(pdir, sources):
    (pdir / 'project.json').write_text(json.dumps({'name': 'p', 'sources': sources}))


class HisOwnRecording(unittest.TestCase):
    def test_a_time_he_can_play(self):
        self.assertEqual([own_clock(t) for t in (0, 59.99, 60, 101.9, 3725)], ['0:00', '0:59', '1:00', '1:41', '1:02:05'])
        self.assertEqual(own_where([LANKA], 35.0), '0:35 in your 3:13 video')
        self.assertEqual(own_where(MOVED, 21.5), '1:41 in your 3:13 video')           # a moved stretch: the file's time
        self.assertEqual(own_where(MOVED, 31.0), '0:01 in your 1:24 video')
        self.assertEqual(own_where(MOVED, 46.0), '0:21 in your 3:13 video')
        self.assertEqual(own_files(MOVED), ['lanka.mp4', 'setu.mp4'])

    def test_two_recordings_of_one_length_say_their_names(self):
        twins = [LANKA, {**LANKA, 'name': 'setu.mp4', 'offset': 60.0}]
        self.assertEqual(own_where(twins, 61.0), '0:01 in your 3:13 video (setu.mp4)')

    def test_the_plan_uses_them_never_the_cuts_time(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            _, _, w, info = br.check(pdir, good_brief(), quiet=True)
            info = {n: (*x[:2], x[2] - 9.0, x[3] - 9.0, *x[4:]) for n, x in info.items()}      # 9 s cut before each line
            one = br.message(good_brief(), w, info, sources=[LANKA])
            self.assertIn('from 0:35)', one)
            self.assertIn('hearts at 0:45', one)
            self.assertIn('- 0:15 in your 3:13 video "Line number 4', one)              # a question: always in full
            self.assertIn('(The times are in your 3:13 video.)', one)
            two = br.message(good_brief(), w, info, sources=MOVED)
            self.assertIn('hearts at 0:20 in your 3:13 video', two)
            self.assertIn('from 0:05 in your 1:24 video)', two)
            self.assertNotIn('(The times are in', two)
            plain = good_brief(opening={'kind': 'as_recorded', 'what': 'as you recorded it'}, effects=[])
            self.assertNotIn('(The times are in', br.message(plain, w, info, sources=[LANKA]))


class AskedOnce(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pdir, _, _ = project(self.tmp.name)
        with_sources(self.pdir, [LANKA])

    def run_it(self, module, *args):
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['x', 'p', *args]), mock.patch.object(module, 'project_dir', return_value=self.pdir), \
                redirect_stdout(out):
            module.main()
        return out.getvalue()

    def test_asked_answered_and_never_again(self):
        first = self.run_it(qn, '--ask', 'Is "wah, kya setu hai" sarcasm or praise?', '--line', 'L4')
        self.assertIn('At 0:15 in your 3:13 video ("Line number 4', first)
        again = self.run_it(qn, '--ask', 'sarcasm or praise, this setu line?', '--line', 'L4')          # other words, one place
        self.assertIn('ALREADY ASKED: Q1', again)
        self.assertIn('no answer yet', again)
        self.assertIn('Q1', self.run_it(qn, '--reply', 'praise, dil se'))
        self.assertIn('his words: "praise, dil se"', self.run_it(qn, '--ask', 'sarcasm or praise?', '--line', 'L4'))
        self.assertIn('ask him:', self.run_it(qn, '--ask', 'sarcasm or praise?', '--line', 'L9'))       # another moment
        self.assertEqual([q['id'] for q in qn.load(self.pdir)], ['Q1', 'Q2'])
        self.assertIn('praise, dil se', self.run_it(qn))

    def test_a_question_about_no_moment(self):
        qn.note(self.pdir, 'Which channel is this video for?')
        self.assertIsNotNone(qn.find(self.pdir, 'Which channel is it for?'))
        self.assertIsNone(qn.find(self.pdir, 'Your colours for the text and graphics?'))
        self.assertIsNone(qn.find(self.pdir, 'Fast and punchy, or relaxed?'))

    def test_the_place_stays_the_same_after_a_move(self):
        qn.note(self.pdir, 'sarcasm or praise?', 25.0)
        with_sources(self.pdir, [{**LANKA, 'duration': 40.0, 'in': 20.0}, {**LANKA, 'duration': 20.0, 'offset': 40.0}])
        self.assertIsNotNone(qn.find(self.pdir, 'sarcasm or praise?', 5.0))              # the same second of his file
        self.assertIsNone(qn.find(self.pdir, 'sarcasm or praise?', 25.0))

    def test_passed_over_is_done_too(self):
        qn.note(self.pdir, 'Fast and punchy, or relaxed?')
        self.assertEqual(qn.reply(self.pdir, ''), ['Q1'])
        self.assertIn('passed over', qn.asked_line(qn.load(self.pdir)[0]))
        self.assertEqual(qn.reply(self.pdir, 'late words'), [])                          # nothing open: nothing changed

    def write(self, b):
        (self.pdir / 'brief.json').write_text(json.dumps(b))

    def test_the_plan_writes_them_down_and_refuses_a_second_time(self):
        ask = good_brief(questions=[{'q': 'Fast and punchy, or relaxed?', 'options': ['Fast', 'Relaxed']}])
        self.write(ask)
        with mock.patch('editkaro.screentext.ask_line', return_value=None):
            out = self.run_it(br, '--check')
            self.assertIn('0:15 in your 3:13 video', out)
            self.run_it(br, '--check')                                                   # looked at twice: still 2 questions
            self.assertEqual(len(qn.load(self.pdir)), 2)
            qn.reply(self.pdir, 'change: open with the setu')                            # he saw both, answered neither
            with mock.patch('builtins.print'):
                problems = br.check(self.pdir, ask)[1]
            self.assertEqual(sum('take it out of the plan' in p for p in problems), 2)
            self.write(good_brief(unsure=[]))
            self.run_it(br, '--check')

    def test_his_yes_keeps_his_answer_and_the_plan_stays_approved(self):
        self.write(good_brief())
        with mock.patch('editkaro.screentext.ask_line', return_value=None):
            out = self.run_it(br, '--approve', '--note', 'haan, wo scene hai')
            self.assertIn('Q1', out)
            self.assertEqual(qn.load(self.pdir)[0]['reply'], 'haan, wo scene hai')
            self.run_it(br, '--approve', '--note', 'haan')                               # again, unchanged: no problem
        self.assertTrue(br.approved(self.pdir))

    def test_the_language_is_asked_once_per_video(self):
        self.write(good_brief(unsure=[]))
        with mock.patch('editkaro.screentext.ask_line', return_value='ASK ONCE: which language?'):
            self.assertIn('ASK ONCE', self.run_it(br, '--check'))
            self.assertIn('ASK ONCE', self.run_it(br, '--check'))                        # not shown to him yet
            qn.reply(self.pdir, 'theek hai')
            self.assertNotIn('ASK ONCE', self.run_it(br, '--check'))


if __name__ == '__main__':
    unittest.main()
