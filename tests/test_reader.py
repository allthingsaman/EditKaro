"""1.3.0, the editor that understands, phase 1: the reader (a picture of you per line, the marks code measures, the
reader's input and its check) and the plan you approve before a full edit (brief.json: its check, the message, the
yes that sets the direction and the opening, and the plan and the marks in the planners' inputs)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import brief as br  # noqa: E402
from editkaro import reader as rd  # noqa: E402
from tests.test_storyboard import project  # noqa: E402


def facts_of(spec):
    """[(n, clean a, clean b, db, wps)] -> line facts with one word each (raw = clean)."""
    words, facts = [], []
    for n, a, b, db, wps in spec:
        words.append({'w': f'w{n}', 's': a, 'e': b})
        facts.append({'n': n, 'ws': [len(words) - 1], 'a': a, 'b': b, 'db': db, 'wdb': {}, 'loudest': len(words) - 1,
                      'wps': wps})
    return words, facts


class FilmAsPlainText(unittest.TestCase):
    """EK-020: project.json "film": "Ramayana (2026)", as plain text, stopped `read` with an error; it means the same as
    {"title": "Ramayana", "year": 2026}, everywhere."""

    def test_both_ways_of_writing_it(self):
        from editkaro.common import film_of
        self.assertEqual(film_of({'film': {'title': 'Ramayana', 'year': 2026}}), {'title': 'Ramayana', 'year': 2026})
        self.assertEqual(film_of({'film': 'Ramayana (2026)'}), {'title': 'Ramayana', 'year': 2026})
        self.assertEqual(film_of({'film': ' Lanka 2000 '}), {'title': 'Lanka 2000'})   # a number of its own: no year
        self.assertEqual(film_of({'film': None}, {'film': 'Adipurush (2023)'}), {'title': 'Adipurush', 'year': 2023})
        for nothing in (None, {}, {'film': ''}, {'film': '  '}, {'film': ['Ramayana']}):
            self.assertEqual(film_of(nothing), {})

    def test_every_step_reads_it_through_the_one_place(self):
        import re
        for f in (ROOT / 'editkaro').glob('*.py'):
            text = f.read_text(encoding='utf-8')
            if f.name != 'common.py':
                self.assertEqual(re.findall(r"(?:project|plan|json', \{\}\) or \{\})\)?\.get\('film'\)", text), [], f.name)

    def test_the_names_on_the_storyboard_and_the_searches(self):
        from editkaro import research, storyboard
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'ramayana-review'
            pdir.mkdir()
            (pdir / 'project.json').write_text(json.dumps({'film': 'Ramayana (2026)'}), encoding='utf-8')
            (pdir / 'plan.json').write_text(json.dumps({'film': 'Ramayana (2026)', 'items': [
                {'id': 'P1', 'type': 'broll', 'at': 1.0, 'dur': 3.0, 'what': 'Hanuman flying over the sea',
                 'subject': {'type': 'reviewed_film', 'who': 'Hanuman'}}]}), encoding='utf-8')
            self.assertEqual(storyboard.video_name(pdir), 'Ramayana')
            self.assertIn('Ramayana', json.dumps(research.subjects(pdir)))


class Marks(unittest.TestCase):
    def test_what_code_measures_next_to_the_words(self):
        spec = [(k, k * 5.0, k * 5.0 + 4.0, -20.0 + (0.1 * (k % 3)), 3.0) for k in range(1, 21)]
        spec[9] = (10, 50.0, 54.0, -17.5, 3.0)              # 2.5 dB over its neighbours: the loudest tenth
        spec[14] = (15, 75.0, 79.0, -20.0, 4.5)             # fast
        spec[16] = (17, 85.2, 89.0, -20.1, 1.5)             # a pause of 1.2 s before, slow
        words, facts = facts_of(spec)
        got = rd.marks(facts, words, {'laughter': [[54.3, 55.5, 0.8]], 'music': []})
        self.assertTrue(any(m.startswith('louder +2.') for m in got[10]), got.get(10))
        self.assertIn('laughter 0.7 s', got[10])            # the laugh after the line belongs to it (to the next word)
        self.assertIn('fast', got[15])
        self.assertIn('pause 1.2 s before', got[17])
        self.assertIn('slow', got[17])
        self.assertNotIn(1, got)                             # a plain line has no marks
        self.assertFalse(any(m.startswith('louder') for k, ms in got.items() if k != 10 for m in ms))

    def test_a_quiet_recording_still_shows_its_loudest_lines(self):
        """A clip-on mic keeps lines within 2 dB: a fixed +4 dB never fired on the first test video (1.3.0)."""
        spec = [(k, k * 5.0, k * 5.0 + 4.0, -20.0 + (0.05 * k if k < 19 else 2.2), 3.0) for k in range(1, 21)]
        words, facts = facts_of(spec)
        got = rd.marks(facts, words, {})
        self.assertEqual(sorted(k for k, ms in got.items() if any(m.startswith('louder') for m in ms)), [19, 20])


class Pictures(unittest.TestCase):
    def test_one_at_the_loudest_word_more_in_a_long_line_a_laugh_and_the_clock(self):
        words = [{'w': f'x{k}', 's': k * 0.5, 'e': k * 0.5 + 0.4} for k in range(20)]    # 0-10 s
        words += [{'w': 'late', 's': 45.0, 'e': 45.4}]
        f1 = {'n': 1, 'ws': list(range(4)), 'a': 0.0, 'b': 1.9, 'wdb': {0: -30, 1: -20, 2: -25, 3: -28}, 'wps': None}
        f1['loudest'] = rd.strongest(f1['ws'], f1['wdb'], words)
        f2 = {'n': 2, 'ws': list(range(4, 20)), 'a': 2.0, 'b': 9.9, 'wdb': {k: -30 + (k == 6) * 9 + (k == 17) * 8
                                                                              for k in range(4, 20)}, 'wps': None}
        f2['loudest'] = rd.strongest(f2['ws'], f2['wdb'], words)
        f3 = {'n': 3, 'ws': [20], 'a': 45.0, 'b': 45.4, 'wdb': {}, 'wps': None, 'loudest': 20}
        pics = rd.picture_times([f1, f2, f3], words, 50.0, laughs=[[10.2, 11.0, 0.9]])
        labels = [p[0] for p in pics]
        self.assertEqual(pics[0][:3], ('L1', 'line', 0.7))                 # word 1 is the loudest: its middle
        self.assertIn('L2b', labels)                                         # a long line: one more after 5 s
        self.assertAlmostEqual(next(p for p in pics if p[0] == 'L2')[2], 3.2)   # word 6, the loudest of its stretch
        self.assertAlmostEqual(next(p for p in pics if p[0] == 'L2b')[2], 8.7)  # word 17
        self.assertIn('L2 laugh', labels)
        nets = [p for p in pics if p[1] == 'net']
        self.assertTrue(nets and all(p[2] is None for p in nets))          # the clock fills the 35 s with no line
        self.assertTrue(all(b[3] - a[3] <= rd.NET_S + 0.01 for a, b in zip(pics, pics[1:])))

    def test_the_crop_holds_the_face_and_the_hands_in_a_portrait(self):
        x0, y0, x1, y1 = rd.crop_box([600, 100, 80, 100], 1280, 720)
        self.assertLessEqual(x0, 600)
        self.assertGreaterEqual(x1, 680)
        self.assertLess(y0, 100)                                             # above the head
        self.assertGreater(y1, 100 + 2.5 * 100)                              # down to the chest
        self.assertAlmostEqual((x1 - x0) / (y1 - y0), rd.TW / rd.TH, places=1)
        x0, y0, x1, y1 = rd.crop_box([1200, 600, 70, 90], 1280, 720)          # near the corner: kept inside
        self.assertTrue(0 <= x0 < x1 <= 1280 and 0 <= y0 < y1 <= 720)
        x0, y0, x1, y1 = rd.crop_box(None, 1280, 720)                        # no face: the middle
        self.assertEqual((y0, y1), (0, 720))
        self.assertAlmostEqual((x0 + x1) / 2, 640, delta=1)


def tiny_video(path, seconds):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc=size=640x360:rate=25:duration={seconds}',
                    '-pix_fmt', 'yuv420p', str(path)], check=True)


class ReaderInput(unittest.TestCase):
    def test_sheets_input_and_the_check(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d, n_lines=12, every=5.0)
            tiny_video(Path(d) / 'raw.mp4', 60)
            (pdir / 'project.json').write_text(json.dumps({'name': 'p', 'genre': 'talking-head',
                                                           'wishes': ['it is a funny parody']}))
            heart = {'kind': 'heart', 'a': 20.5, 'b': 21.1, 'peak': 20.8, 'where': [0.5, 0.8], 'f': 20.8}
            with mock.patch('builtins.print'), mock.patch('editkaro.gestures.ensure', return_value=[{'t': 0}]), \
                    mock.patch('editkaro.gestures.moments', return_value=[heart]):   # 1.6.0 (the models: test_gestures)
                n = rd.make(pdir)
            self.assertEqual(n, 1)
            text = (pdir / 'read' / 'read-input.txt').read_text(encoding='utf-8')
            self.assertIn('your hands seen 10 times a second', text)
            self.assertRegex(text, r'L5 .*\[[^]]*hands: heart 0\.6 s')
            self.assertIn('pink = a gesture', text)
            mk = json.loads((pdir / 'read' / 'marks.json').read_text(encoding='utf-8'))
            self.assertIn('L5 heart', [x for v in mk['sheets'].values() for x in v])
            self.assertEqual(mk['moments'][0]['line'], 5)
            self.assertIn('THE OWNER SAID', text)
            self.assertIn('"it is a funny parody"', text)
            self.assertIn('SHEETS', text)
            self.assertEqual(len([ln for ln in text.splitlines() if ln[:1] == 'L' and ln[1:2].isdigit()]), 12)
            self.assertTrue((pdir / 'read' / 'sheet-01.jpg').exists())
            mk = json.loads((pdir / 'read' / 'marks.json').read_text(encoding='utf-8'))
            self.assertIn('no face', [m for ms in mk['marks'].values() for m in ms])   # a test pattern has no face

            (pdir / 'read' / 'reader.json').write_text(json.dumps({
                'video': {'about': 'x', 'mood': 'playful'},
                'lines': [{'line': 'L5', 'mark': 'punchline'}, {'line': 'L6', 'mark': 'joke'}, {'line': 'L99', 'mark': 'scene'}],
                'hooks': [{'from': 'L2', 'to': 'L2', 'why': 'too early'}, {'from': 'L8', 'to': 'L9', 'why': 'fine'}],
                'subjects': [{'name': 'Ram', 'moments': [{'line': 'L3', 'need': 'vibes'}]}],
                'unsure': [{'line': 'L4', 'question': ''}]}))
            with mock.patch('builtins.print'):
                _, problems = rd.check(pdir)
            text = ' | '.join(problems)
            self.assertIn('L6: mark must be one of', text)
            self.assertIn('line L99 is not in the clean cut', text)
            self.assertIn('hook 1: a cold open comes from later', text)
            self.assertNotIn('hook 2', text)
            self.assertIn('need must be one of', text)
            self.assertIn('the question is missing', text)

    def test_parts_are_joined(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'read' / 'parts').mkdir(parents=True)
            (pdir / 'read' / 'parts' / 'read-part-01.json').write_text(json.dumps({
                'video': {'mood': 'playful'}, 'lines': [{'line': 'L5', 'mark': 'intro'}],
                'subjects': [{'name': 'Ram', 'moments': [{'line': 'L5', 'need': 'mood'}], 'lines': ['L5']}]}))
            (pdir / 'read' / 'parts' / 'read-part-02.json').write_text(json.dumps({
                'video': {'mood': 'funny'}, 'lines': [{'line': 'L5', 'mark': 'scene'}, {'line': 'L80', 'mark': 'cta'}],
                'subjects': [{'name': 'ram', 'moments': [{'line': 'L80', 'need': 'scene'}], 'lines': ['L80']}],
                'notes': 'the end drags'}))
            doc = rd.merge_parts(pdir)
            self.assertEqual([x['mark'] for x in doc['lines']], ['intro', 'cta'])      # the overlap: the first part's
            self.assertEqual(len(doc['subjects']), 1)
            self.assertEqual([m['line'] for m in doc['subjects'][0]['moments']], ['L5', 'L80'])
            self.assertEqual(len(doc['video']), 2)
            self.assertEqual(doc['notes'], 'the end drags')


def good_brief(**change):
    b = {'version': 1, 'understood': 'A playful review. You love the film but not its songs.', 'mood': 'playful',
         'direction': {'name': 'Lively', 'what': 'short pauses, scenes when you describe them', 'pace': 'tight',
                       'music': 'intro_outro'},
         'opening': {'kind': 'cold_open', 'from': 'L8', 'to': 'L9', 'what': 'open with your boldest line'},
         'face_share': 0.6, 'how': ['Your jokes keep your face.'],
         'effects': [{'line': 'L10', 'what': 'hearts', 'why': 'a heart with your hands'}],
         'sources': [{'who': 'Ram (Ranbir Kapoor)', 'where': 'the official trailers first'}],
         'unsure': [{'line': 'L4', 'question': 'a joke, or the scene? (I keep your face unless you say so)'}],
         'questions': [], 'marks': [{'line': 'L5', 'mark': 'none'}, {'line': 'L6', 'mark': 'sarcasm', 'note': 'he said so'}]}
    b.update(change)
    return b


class ThePlan(unittest.TestCase):
    def check(self, pdir, b):
        with mock.patch('builtins.print'):
            return br.check(pdir, b)[1]

    def test_the_rules_of_the_plan(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            self.assertEqual(self.check(pdir, good_brief()), [])
            bad = good_brief(mood='quirky', face_share=1.2, how=[],
                             opening={'kind': 'cold_open', 'from': 'L1', 'to': 'L1', 'what': 'x'},
                             questions=[{'q': 'a', 'options': ['x', 'y']}] * 3,
                             understood='The B-roll density follows the narrative hierarchy.')
            text = ' | '.join(self.check(pdir, bad))
            for want in ('mood must be one of', 'face_share', '"how"', 'opening: a cold open comes from later',
                         'at most 2 questions', '"density"', '"narrative"', '"hierarchy"'):
                self.assertIn(want, text)

    def test_the_plan_is_read_in_a_minute(self):
        """The first test plan was 4,600 letters on 29 lines: long points are refused, extra sources named."""
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            long = good_brief(understood='x ' * 200, how=['a long point ' * 20] + ['p'] * 5,
                              effects=[{'line': 'L10', 'what': 'hearts'}] * 5,
                              unsure=[{'line': 'L4', 'question': 'q?'}] * 4)
            text = ' | '.join(self.check(pdir, long))
            for want in ('"understood" is 400 letters', '"how": 1-5', '"how" point 1', 'at most 4 effects',
                         'at most 3 "unsure"'):
                self.assertIn(want, text)
            many = good_brief(sources=[{'who': f'Person {k}', 'where': 'the trailers'} for k in range(9)])
            self.assertEqual(self.check(pdir, many), [])
            b, _, w, info = br.check(pdir, many, quiet=True)
            msg = br.message(b, w, info)
            self.assertIn('- and Person 6, Person 7, Person 8 (the same way)', msg)
            self.assertNotIn('- Person 7:', msg)

    def test_the_message_the_yes_and_the_planners(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            b = good_brief()
            (pdir / 'brief.json').write_text(json.dumps(b))
            (pdir / 'read').mkdir()
            (pdir / 'read' / 'reader.json').write_text(json.dumps({'lines': [{'line': 'L5', 'mark': 'punchline'},
                                                                             {'line': 'L7', 'mark': 'scene', 'note': 'the leap'}]}))
            b, problems, words2, info = br.check(pdir, quiet=True)
            msg = br.message(b, words2, info)
            for want in ('**What I understood:**', "**How I'll edit it:**", '- Opening: open with your boldest line',
                         'from 0:35', 'about 60 %', 'hearts at 0:45', "**Where I'll look for clips:**",
                         "**I'm not sure about:**", '0:15 "Line number 4'):
                self.assertIn(want, msg)
            self.assertEqual(br.plan_lines(pdir), [])                       # not approved yet: nothing for the planners
            br.apply(pdir, b, words2, info, note='theek hai, start karo')
            pj = json.loads((pdir / 'project.json').read_text(encoding='utf-8'))
            self.assertEqual((pj['direction']['name'], pj['direction']['from']), ('Lively', 'brief.json'))
            cut = json.loads((pdir / 'cut.json').read_text(encoding='utf-8'))
            self.assertEqual((cut['opening']['kind'], cut['opening']['from'], cut['opening']['to']), ('cold_open', 'L8', 'L9'))
            lines = br.plan_lines(pdir)
            self.assertTrue(lines[0].startswith('THE PLAN (the owner approved it'))
            self.assertIn('  - the owner said: "theek hai, start karo"', lines)
            marks = rd.line_marks(pdir)
            self.assertEqual(marks, {7: ('scene', 'the leap'), 6: ('sarcasm', 'he said so')})   # L5 taken off by the plan
            saved = json.loads((pdir / 'brief.json').read_text(encoding='utf-8'))
            saved['mood'] = 'serious'                                          # changed after his yes
            (pdir / 'brief.json').write_text(json.dumps(saved))
            self.assertEqual(br.plan_lines(pdir), [])

    def test_the_planners_read_the_plan_and_the_marks(self):
        from editkaro import broll, polish
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            (pdir / 'broll').mkdir()
            (pdir / 'broll' / 'face.json').write_text(json.dumps({'built': 'b1', 'stretches': []}))
            (pdir / 'read').mkdir()
            (pdir / 'read' / 'reader.json').write_text(json.dumps({'lines': [{'line': 'L3', 'mark': 'punchline',
                                                                             'note': 'the wink'}]}))
            b = good_brief(marks=[])
            (pdir / 'brief.json').write_text(json.dumps(b))
            b, _, w, info = br.check(pdir, quiet=True)
            br.apply(pdir, b, w, info)
            with mock.patch('builtins.print'), mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(Path(d) / 'none.json')}):
                broll.plan_input(pdir, quiet=True)
                polish.make_input(pdir, quiet=True)
            for f in (pdir / 'broll' / 'plan-input.txt', pdir / 'polish' / 'polish-input.txt'):
                text = f.read_text(encoding='utf-8')
                self.assertIn('THE PLAN (the owner approved it', text, f.name)
                self.assertIn('MARKS at the end of a line', text, f.name)
                l3 = next(ln for ln in text.splitlines() if ln.startswith('L3 '))
                self.assertTrue(l3.endswith('{punchline: the wink}'), (f.name, l3))


if __name__ == '__main__':
    unittest.main()
