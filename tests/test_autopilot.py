"""EK-042 "autopilot": no questions, every check, every decision written down. Made-up Ramayan examples."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, bgblur, brief, critic, firstboard, questions, render, storyboard, stream  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_stream import TheVideo  # noqa: E402


def said(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        got = f(*a, **k)
    return got, out.getvalue()


def main_of(module, *args):
    with mock.patch.object(sys, 'argv', ['x', *args]):
        return said(module.main)[1]


def with_setting(value):
    return mock.patch.object(autopilot, 'settings', lambda: {'autopilot': value})


class Which(unittest.TestCase):
    """Which videos go through without questions."""

    def test_a_stream_by_itself_anything_else_with_the_word(self):
        with with_setting('streams'):
            self.assertTrue(autopilot.on(project={'stream': {'from': 'lanka'}}))
            self.assertTrue(autopilot.on(project={'stream_whole': {'to': '10-15'}}))
            self.assertFalse(autopilot.on(project={'title': 'Ram Setu'}))
            self.assertFalse(autopilot.on())
            self.assertTrue(autopilot.on(project={'autopilot': True}))
            self.assertFalse(autopilot.on(project={'stream': {'from': 'lanka'}, 'autopilot': False}))          # "show me the list first"

    def test_the_setting_for_every_video(self):
        with with_setting(True):
            self.assertTrue(autopilot.on(project={}))
            self.assertFalse(autopilot.on(project={'autopilot': False}))
        with with_setting(False):
            self.assertFalse(autopilot.on(project={'stream': {'from': 'lanka'}}))
            self.assertTrue(autopilot.on(project={'autopilot': True}))


class Work(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name) / 'setu'
        self.p.mkdir()
        self.tl = {'duration': 20.0, 'fps': '25/1', 'frames': 500, 'width': 1920, 'height': 1080, 'media': {}, 'markers': [], 'zooms': [{'f0': 0, 'f1': 50, 'kind': 'punch', 'scale': 1.2}],
                   'tracks': {'V1': [{'rec_f': 0, 'len_f': 500, 'rec_range': [0.0, 20.0], 'rec_in': 0.0, 'media': 'm'}], 'V2': []}}
        save_json(self.p / 'timeline.json', self.tl)
        self.project(autopilot=True)
        for m in (autopilot, brief, questions):
            self.enterContext(mock.patch.object(m, 'project_dir', lambda name: self.p))

    def tearDown(self):
        self.tmp.cleanup()

    def project(self, **more):
        save_json(self.p / 'project.json', {'name': 'setu', 'title': 'Ram Setu', 'sources': [], **more})

    def checked(self, fail=0, final=True):
        (self.p / 'critic' / 'r1').mkdir(parents=True, exist_ok=True)
        (self.p / 'storyboard').mkdir(exist_ok=True)
        save_json(self.p / 'critic' / 'fixes.json', {'final': final})
        save_json(self.p / 'qa.json', {'sig': storyboard.sig(self.tl), 'fail': fail, 'look': 0})
        save_json(self.p / 'storyboard' / 'beats.json', {'sig': storyboard.sig(self.tl)})


class NothingIsAsked(Work):
    def test_a_question_becomes_a_decision(self):
        out = main_of(questions, 'setu', '--ask', 'sarcasm or praise?', '--at', '3', '--stage', 'plan')
        self.assertIn("AUTOPILOT: don't ask", out)
        self.assertEqual(questions.load(self.p), [])
        self.assertIn('written down', main_of(autopilot, 'setu', '--decided', 'It is praise.', '--why', 'you smile there', '--step', 'plan'))
        self.assertEqual([(r['step'], r['what'], r['why']) for r in autopilot.rows(self.p)], [('plan', 'It is praise', 'you smile there')])
        self.project(autopilot=False)
        self.assertIn('ask him', main_of(questions, 'setu', '--ask', 'sarcasm or praise?', '--at', '3'))

    def test_a_decision_needs_its_reason(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            main_of(autopilot, 'setu', '--decided', 'It is praise')

    def test_the_same_decision_again_is_one(self):
        for why in ('first', 'second'):
            autopilot.decided(self.p, 'Opens with the bridge', why, step='plan')
        autopilot.decided(self.p, 'Scenes 1, 2', step='scenes', alone=True)
        autopilot.decided(self.p, 'Scenes 1, 4', step='scenes', alone=True)
        self.assertEqual([(r['what'], r['why']) for r in autopilot.rows(self.p)], [('Opens with the bridge', 'second'), ('Scenes 1, 4', '')])

    def test_the_blur_is_neither_asked_nor_made(self):
        with mock.patch.object(bgblur, 'talking_spans', lambda t: [(0, 5)]), mock.patch.object(bgblur, 'mode', lambda: 'ask'):
            self.assertFalse(bgblur.question_due(self.p, self.tl))
            self.assertTrue(bgblur.open_question(self.p, self.tl))
            self.project(autopilot=False)
            self.assertTrue(bgblur.question_due(self.p, self.tl))


class WhoseYes(Work):
    """A yes EditKaro gave itself never counts as his."""

    def test_both_storyboards(self):
        self.checked()
        save_json(self.p / 'storyboard' / 'first.json', {'sig': 'x', 'beats': []})
        with mock.patch.object(firstboard, 'status', lambda p: 'waiting'):
            said(firstboard.approve, self.p)
        said(storyboard.approve, self.p)
        for f in ('first-approved.json', 'approved.json'):
            self.assertEqual(load_json(self.p / 'storyboard' / f)['by'], 'autopilot')
        said(storyboard.approve, self.p, 'sahi hai')
        self.assertNotIn('by', load_json(self.p / 'storyboard' / 'approved.json'))
        self.project()
        said(storyboard.approve, self.p)
        self.assertNotIn('by', load_json(self.p / 'storyboard' / 'approved.json'))

    def test_the_plan(self):
        b = {'opening': {'kind': 'as_recorded'}, 'direction': {}, 'understood': 'The bridge', 'mood': 'calm', 'how': ['slow']}
        with mock.patch('editkaro.storyboard.set_opening', lambda *a: None):
            brief.apply(self.p, dict(b), [], {})
            self.assertEqual(brief.approved(self.p)['by'], 'autopilot')
            self.assertIn('decided on autopilot', brief.plan_lines(self.p)[0])
            brief.apply(self.p, brief.approved(self.p), [], {}, 'haan')
        self.assertNotIn('by', brief.approved(self.p))
        self.assertIn('the owner approved it', brief.plan_lines(self.p)[0])


class NoCheckIsLeftOut(Work):
    def test_what_is_missing_is_named(self):
        left = ' '.join(autopilot.missing(self.p))
        for x in ('critic', 'automatic checks', 'storyboard'):
            self.assertIn(x, left)
        self.checked(fail=2)
        self.assertIn('2 thing(s) to repair', ' '.join(autopilot.missing(self.p)))
        self.checked()
        said(storyboard.approve, self.p)
        self.assertEqual(autopilot.missing(self.p), [])

    def test_a_check_of_an_older_edit_does_not_count(self):
        self.checked()
        said(storyboard.approve, self.p)
        self.tl['zooms'][0]['scale'] = 1.4
        save_json(self.p / 'timeline.json', self.tl)
        self.assertIn('older than this edit', ' '.join(autopilot.missing(self.p)))

    def test_a_gaming_video_needs_its_viewer(self):
        self.checked()
        said(storyboard.approve, self.p)
        self.tl['gaming'] = {}
        self.project(autopilot=True, stream={'from': 'lanka'})
        with mock.patch.object(storyboard, 'status', lambda *a: 'approved'):
            tl = {**self.tl, 'gaming': {'webcam': None}}
            save_json(self.p / 'qa.json', {'sig': storyboard.sig(tl), 'fail': 0})
            self.assertIn('stranger', ' '.join(autopilot.missing(self.p, tl)))
            save_json(self.p / 'critic' / 'r1' / 'viewer.json', {})
            self.assertEqual(autopilot.missing(self.p, tl), [])

    def test_the_viewers_answer_stays_when_the_critic_starts_again(self):
        """Found on 27 Dec 2026: the fresh pictures cleared the folder with the answer in it, and autopilot asked for a second viewer."""
        save_json(self.p / 'timeline.json', self.tl)
        save_json(self.p / 'critic' / 'r1' / 'viewer.json', {'score': 6})
        save_json(self.p / 'critic' / 'r2' / 'viewer.json', {'score': 7})
        nothing = {'make_tiles': lambda *a: [], 'draw_tiles': lambda *a: None, 'measure': lambda *a: [], 'write_packet': lambda *a, **k: None}
        with mock.patch.multiple(critic, **nothing):
            for _ in range(2):                                                          # (again: still two, not four)
                critic.make(self.p, quiet=True)
                self.assertEqual([load_json(p)['score'] for p in sorted((self.p / 'critic').glob('viewer-*.json'))], [6, 7])
                self.assertFalse((self.p / 'critic' / 'r1' / 'viewer.json').exists())
        with mock.patch.object(storyboard, 'status', lambda *a: 'approved'):
            self.project(autopilot=True, stream={'from': 'lanka'})
            self.assertNotIn('stranger', ' '.join(autopilot.missing(self.p, {**self.tl, 'gaming': {'webcam': None}})))

    def test_the_video_is_not_saved_before(self):
        with mock.patch.object(storyboard, 'gate', lambda *a: None), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
            said(render.render, self.p, quiet=True)
        self.assertIn('AUTOPILOT', err.getvalue())
        self.project(autopilot=False)
        self.assertIsNone(autopilot.gate(self.p, self.tl))


class TheLastMessage(Work):
    def test_what_he_gets(self):
        self.checked()
        said(storyboard.approve, self.p)
        (self.p / 'preview.mp4').write_bytes(b'x')
        autopilot.decided(self.p, 'Opens with the bridge falling', 'the strongest moment', 'start as recorded', 'plan')
        self.tl['look_first'] = [{'t': 4.0, 'what': '', 'why': 'a joke about a religion'}]
        (self.p / 'unclear').mkdir()
        save_json(self.p / 'unclear' / 'unclear.json', {'rows': [{'n': 1}, {'n': 2, 'answer': 'setu'}]})
        with mock.patch.object(bgblur, 'open_question', lambda *a: True), mock.patch.object(storyboard, 'sig', lambda t: 'same'):
            save_json(self.p / 'qa.json', {'sig': 'same', 'fail': 0})
            save_json(self.p / 'storyboard' / 'approved.json', {'sig': 'same'})
            text = '\n'.join(autopilot.report(self.p, self.tl))
        for x in ('**Ram Setu** is ready: 0:20', 'preview.mp4', 'a joke about a religion', '1. Opens with the bridge falling (the strongest moment). To change it: "start as recorded"',
                  '1 word(s) were hard to hear', 'blur the room'):
            self.assertIn(x, text)
        self.assertNotIn('Not checked', text)
        self.assertTrue((self.p / 'autopilot.md').exists())

    def test_a_missing_check_is_said(self):
        with mock.patch.object(bgblur, 'open_question', lambda *a: False):
            self.assertIn('Not checked: the critic', '\n'.join(autopilot.report(self.p, self.tl)))


class AStream(TheVideo):
    """From the stream's list to the video, with nobody asked."""

    def test_the_list_goes_through_and_is_told(self):
        dst, _ = said(stream.approve, self.p)
        self.assertEqual(load_json(stream.path_of(self.p))['by'], 'autopilot')
        with mock.patch.object(autopilot, 'OUTPUT', self.tmp):
            got = autopilot.rows(dst)
            self.assertEqual([(r['step'], r['video']) for r in got], [('scenes', dst.name)])
            self.assertIn('4 of 4', got[0]['what'])
            self.assertTrue(autopilot.on(dst))

    def test_his_own_yes_and_show_me_the_list_first(self):
        save_json(self.p / 'project.json', {**load_json(self.p / 'project.json'), 'autopilot': False})
        _, out = said(stream.report, self.p, mock.Mock(total=6000.0), self.doc)
        self.assertIn('show him the list', out)
        dst, _ = said(stream.approve, self.p, 'haan')
        self.assertNotIn('by', load_json(stream.path_of(self.p)))
        self.assertFalse((self.p / 'autopilot.json').exists())
        self.assertFalse(autopilot.on(dst))                                           # (it goes along to the video)
        save_json(self.p / 'project.json', {**load_json(self.p / 'project.json'), 'autopilot': True})
        self.assertIn('AUTOPILOT', said(stream.report, self.p, mock.Mock(total=6000.0), self.doc)[1])

    def test_which_command_a_link_is_for(self):
        for answer, link, says in (('was_live 9247', 'https://x.example/a', 'run.py stream'), ('not_live 720', 'https://x.example/a', 'run.py ingest'),
                                   ('NA 9247.0', 'https://www.twitch.tv/videos/1', 'run.py stream'), ('is_live NA', 'https://x.example/a', 'still running'), ('', 'https://x.example/a', 'did not say')):
            with mock.patch('editkaro.youtube.run', return_value=mock.Mock(stdout=answer)):
                self.assertIn(says, stream.what_is(link))


for name in [n for n in dir(TheVideo) if n.startswith('test')]:                      # (they ran in test_stream already)
    setattr(AStream, name, None)

if __name__ == '__main__':
    unittest.main()
