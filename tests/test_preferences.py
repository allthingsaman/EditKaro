"""2.1.0, "your preferences reach every helper": the bullets of the preferences file go, once, into the planner's
input, every judge file and every takes part; the opening paragraph and wrapped lines are handled; the setting turns
it off. Made-up preferences in a temp folder (never the real file)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import broll, takes as takeslib  # noqa: E402
from editkaro.common import preferences_block  # noqa: E402
from tests.test_editkaro import CFG, line, numbered  # noqa: E402

PREFS = """# My preferences (private)

An opening paragraph that is not a preference.

- My videos are in Hinglish.
- Show a clip as long as its words:
  Hanuman leaping gets all of it.
- When I introduce a hero in a fun list, her first clip is a festival dance.
"""


class Block(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / 'prefs.md'
        self.file.write_text(PREFS, encoding='utf-8')
        self.env = mock.patch.dict(os.environ, {'EDITKARO_PREFERENCES': str(self.file),
                                                'EDITKARO_SETTINGS': str(Path(self.dir.name) / 'none.json')})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.dir.cleanup()

    def test_bullets_kept_paragraph_left_out_wrapped_line_joined(self):
        b = preferences_block()
        self.assertTrue(b[0].startswith('YOUR PREFERENCES'))
        self.assertEqual(len(b), 4)
        self.assertEqual(b[1], '- My videos are in Hinglish.')
        self.assertIn('as long as its words: Hanuman leaping gets all of it.', b[2])
        self.assertNotIn('opening paragraph', '\n'.join(b))

    def test_empty_when_off_or_no_file_or_no_bullet(self):
        self.assertEqual(preferences_block({'preferences_to_helpers': False}), [])
        self.file.write_text('Just a paragraph.\n', encoding='utf-8')
        self.assertEqual(preferences_block(), [])
        self.file.unlink()
        self.assertEqual(preferences_block(), [])

    def test_a_judge_file_has_the_block_once_at_the_top(self):
        body = broll.judge_body(1, [('S1.jpg', ['ITEM P1: the leap'])], [])
        self.assertTrue(body[0].startswith('YOUR PREFERENCES'))
        self.assertEqual(sum(1 for x in body if x.startswith('YOUR PREFERENCES')), 1)
        self.assertIn('SHEET broll/sheets/S1.jpg', body)
        with mock.patch.dict(os.environ, {'EDITKARO_PREFERENCES': str(self.file) + '.none'}):
            self.assertEqual(broll.judge_body(1, [], [])[-1], 'WRITE: broll/judge-01.json')

    def test_every_takes_part_has_the_block_once(self):
        words, t = [], 0.0
        for k in range(12):
            words += line(f'Scene number {k} mein Ravan ne kuch kiya aur', t, end='')
            words += line(f'Scene number {k} mein Ravan ne kuch kiya aur sab badal gaya', t + 4.0)
            t += 30.0
        project = {'title': 'long', 'duration': t, 'name': 'long'}
        pdir = Path(self.dir.name) / 'p'
        pdir.mkdir()
        groups, _ = takeslib.build(pdir, project, words, numbered(words), {}, CFG)
        data = {'groups': groups, 'counts': {'RETAKE': 12}, 'lines': 24, 'max_pause': 0.6,
                'pauses': takeslib.pause_info(words, CFG, {}),
                'head_tail': takeslib.head_tail_info(words, numbered(words), t)}
        with mock.patch.object(takeslib, 'TOKEN_CAP', 600):
            _, parts = takeslib.write(pdir, project, data)
        self.assertGreater(len(parts), 1)
        for p in parts:
            text = (pdir / 'takes-parts' / f"{p['name']}.txt").read_text(encoding='utf-8')
            self.assertEqual(text.count('YOUR PREFERENCES'), 1, p['name'])
            self.assertLess(text.index('YOUR PREFERENCES'), text.index('TASK:'))

    def test_the_plan_input_has_the_block_near_the_top(self):
        from tests.test_storyboard import project
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            (pdir / 'broll').mkdir()
            (pdir / 'broll' / 'face.json').write_text(json.dumps({'built': 'b1', 'stretches': []}))
            with mock.patch('builtins.print'):
                broll.plan_input(pdir, quiet=True)
            text = (pdir / 'broll' / 'plan-input.txt').read_text(encoding='utf-8')
            self.assertEqual(text.count('YOUR PREFERENCES'), 1)
            self.assertLess(text.index('YOUR PREFERENCES'), text.index('\nL1 '))
            self.assertTrue(text.startswith('FILM:'))


if __name__ == '__main__':
    unittest.main()
