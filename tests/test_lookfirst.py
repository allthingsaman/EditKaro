"""EK-041: "Look at this before you upload": nothing is left out because it is delicate, he is told where it plays. Made-up Ramayan examples."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funlib, lookfirst, storyboard  # noqa: E402
from editkaro.common import save_json  # noqa: E402
from tests.test_fun import OnTheTimeline, ff  # noqa: E402


def line_of(tl):
    return [(round(r['at'], 2), r['why']) for r in tl]


class TheList(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name)
        self.stop = self.p / 'stop.mp4'
        self.stop.write_bytes(b'x')
        # the recording's 0-10 s and 20-30 s are in the video
        self.tl = {'duration': 20.0, 'fps': '25/1', 'frames': 500, 'width': 1920, 'height': 1080, 'media': {}, 'markers': [], 'tracks': {'V1': [
            {'rec_f': 0, 'len_f': 250, 'rec_range': [0.0, 10.0]}, {'rec_f': 250, 'len_f': 250, 'rec_range': [20.0, 30.0]}], 'V2': []}}

    def tearDown(self):
        self.tmp.cleanup()

    def scenes(self, *check, span=(0.0, 30.0)):
        save_json(self.p / 'project.json', {'stream': {'scenes': [{'n': 1, 'what': 'Hanuman teases Ravan', 'range': list(span), 'check': list(check)}]}})

    def test_a_scene_says_where_to_look(self):
        self.scenes([25.0, 'a joke about a religion'])
        got = lookfirst.rows(self.p, self.tl)
        self.assertEqual(line_of(got), [(15.0, 'a joke about a religion')])
        self.assertEqual(lookfirst.lines(self.p, self.tl), ['LOOK AT THIS BEFORE YOU UPLOAD: ' + lookfirst.line(got[0])])
        self.assertIn('Hanuman teases Ravan', lookfirst.line(got[0]))

    def test_the_time_is_the_finished_videos(self):
        self.scenes([25.0, 'a double meaning'])
        self.tl['stops'] = [{'f': 100, 'len_f': 50, 'path': str(self.stop)}]          # (two seconds of a meme before it)
        self.assertEqual(line_of(lookfirst.rows(self.p, self.tl)), [(17.0, 'a double meaning')])

    def test_a_meme_that_stops_the_video_is_named_at_its_first_picture(self):
        self.tl['look_first'] = [{'t': 4.0, 'what': 'the meme Jatayu falls (U2)', 'why': 'a child is in this clip'}, {'t': 8.0, 'what': 'the meme Kumbhakaran (U3)', 'why': 'blood'}]
        self.tl['stops'] = [{'id': 'U2', 'f': 100, 'len_f': 50, 'path': str(self.stop)}, {'id': 'U9', 'f': 100, 'len_f': 25, 'path': str(self.stop)}]
        self.assertEqual(line_of(lookfirst.rows(self.p, self.tl)), [(4.0, 'a child is in this clip'), (11.0, 'blood')])
        self.stop.unlink()                                                             # (after a clean-up: the finished video is the same)
        self.assertEqual(line_of(lookfirst.rows(self.p, self.tl)), [(4.0, 'a child is in this clip'), (11.0, 'blood')])

    def test_what_was_cut_out_is_not_told(self):
        self.scenes([15.0, 'gone'], [11.5, 'the start of it is still there'], [None, 'nowhere'])
        self.assertEqual(line_of(lookfirst.rows(self.p, self.tl)), [(9.75, 'the start of it is still there')])
        self.tl['tracks']['V1'].pop(0)
        self.scenes([11.5, 'gone'])
        self.assertEqual(lookfirst.rows(self.p, self.tl), [])

    def test_the_editors_own_and_the_same_thing_once(self):
        def anchor(a):
            return {'L1': {'t': 4.0}, 'L2': None}.get(a.get('line'), 'line L9 doesn\'t exist')
        rows, problems = lookfirst.of_plan([{'anchor': {'line': 'L1', 'say': 'Vibhishan'}, 'why': 'a hard word about a real person'}, {'anchor': {'line': 'L2'}, 'why': 'cut out'},
                                            {'anchor': {'line': 'L9'}, 'why': 'x'}, {'anchor': {'line': 'L1'}}], anchor)
        self.assertEqual([(r['t'], r['what']) for r in rows], [(4.0, 'you say "Vibhishan"')])
        self.assertEqual([p.split(':')[0] for p in problems], ['look_first 3', 'look_first 4'])
        self.scenes([5.0, 'A hard word about a real person'])
        self.tl['look_first'] = rows
        self.assertEqual(line_of(lookfirst.rows(self.p, self.tl)), [(4.0, 'a hard word about a real person')])

    def test_a_video_with_nothing_to_tell(self):
        self.assertEqual(lookfirst.lines(self.p, self.tl), [])
        self.assertEqual(lookfirst.lines(self.p), [])                                  # (no edit yet)

    def test_on_top_of_the_storyboard(self):
        (self.p / 'storyboard').mkdir()
        save_json(self.p / 'project.json', {'name': 'lanka', 'title': 'lanka'})
        storyboard.write_page(self.p, self.tl, [], self.p / 'storyboard', False)
        page = storyboard.page_paths(self.p, False)[0]
        self.assertNotIn('Look at this before you upload', page.read_text(encoding='utf-8'))
        self.scenes([25.0, 'a joke about <a religion>'])
        storyboard.write_page(self.p, self.tl, [], self.p / 'storyboard', False)
        self.assertIn('a joke about &lt;a religion&gt;', page.read_text(encoding='utf-8'))


class AMarkedMeme(OnTheTimeline):
    """`polish --build` keeps the marks of what it used; everything else about it is as before (test_fun)."""

    def test_its_marks_are_told(self):
        beep = self.dir / 'beep.wav'
        ff('-f', 'lavfi', '-i', 'sine=440:d=0.5', beep)
        fun.add(beep, 'chota luv', 'fail', tags=['child', 'rough'], quiet=True)
        items = [{'id': 'U4', 'kind': 'sound', 'item': 'chota-luv', 'anchor': {'event': 'F01'}}]
        tl, _, _ = self.build(items)
        self.assertEqual([(r['t'], r['why']) for r in tl['look_first']], [(5.0, lookfirst.MARKS['child'])])
        self.assertIn(lookfirst.MARKS['child'], (self.dir / 'polish' / 'fun-credits.md').read_text(encoding='utf-8'))
        fun.save({**fun.by_id('chota-luv'), 'tags': []})
        self.assertNotIn('look_first', self.build(items)[0])

    def test_a_sign_is_offered_last(self):
        for name, tags in (('garuda', ['sign']), ('jatayu', ['child']), ('sampati', [])):
            self.row(name, tags=tags)
        self.assertEqual(funlib.in_order([fun.by_id(x) for x in ('garuda', 'jatayu', 'sampati')])[-1]['id'], 'garuda')


for name in [n for n in dir(OnTheTimeline) if n.startswith('test')]:                 # (they ran in test_fun already)
    setattr(AMarkedMeme, name, None)

if __name__ == '__main__':
    unittest.main()
