"""EK-050: the moving graphics and the graphics card. Measured on 31 Dec 2026: no faster there, so they are drawn as before; the list
(`python run.py gpu`) and the stopwatch (`timing`) say so. The engine is never started here. Run with:

    python run.py test
"""
import contextlib
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import card, graphics, timing  # noqa: E402

FOR_THE_CARD = ('SHIM_MCCOMPAT', 'HYPERFRAMES_CHROME_ENV_PASSTHROUGH')      # what the trial on the card needed


class DrawnAsBefore(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.page = Path(d.name) / 'page'
        self.page.mkdir()
        self.asked, self.pictures = [], 3

    def engine(self, cmd, **kw):
        """A made-up engine: it writes down how it was called and leaves a few pictures."""
        self.asked.append((cmd, kw))
        out = Path(cmd[-1])
        for i in range(1, self.pictures + 1):
            out.mkdir(exist_ok=True)
            (out / f'frame_{i:06d}.png').write_bytes(b'png')
        return types.SimpleNamespace(returncode=0 if self.pictures else 1, stdout='', stderr='the browser stopped')

    def draw(self):
        with mock.patch.object(graphics, 'ready', return_value=(True, '')), mock.patch.object(graphics, 'node', return_value='node'), \
                mock.patch.object(graphics, 'cli', return_value=Path('hyperframes.mjs')), mock.patch.object(card, '_USED', set()), \
                mock.patch.object(graphics.subprocess, 'run', self.engine), mock.patch.object(card, 'clock') as noted:
            try:
                return graphics.render(self.page, mov=False)
            finally:
                self.noted = [c.kwargs for c in noted.call_args_list]

    def test_the_engine_is_called_letter_by_letter_as_before(self):
        clean = {k: v for k, v in os.environ.items() if k not in FOR_THE_CARD}
        with mock.patch.dict(os.environ, clean, clear=True):
            got = self.draw()
        (cmd, kw), = self.asked
        self.assertEqual(cmd, ['node', 'hyperframes.mjs', 'render', '--format', 'png-sequence', '--output', str(self.page.with_name('page-frames'))])
        self.assertEqual(kw['env'], {**clean, **graphics.QUIET})                 # not a word about the card
        self.assertEqual(got['frames'], 3)

    def test_the_stopwatch_says_processor(self):
        self.draw()
        self.assertEqual(self.noted, [{'processor': 'moving-graphics'}])
        self.assertEqual(timing.where({'processor': ['moving-graphics']}), f"processor: {card.DRAWN['moving-graphics']['name']}")
        self.pictures = 0
        with self.assertRaisesRegex(RuntimeError, 'the browser stopped'):        # (an engine that fails is told, as before)
            self.draw()


class OnTheList(unittest.TestCase):
    def test_processor_with_the_measured_reason(self):
        with mock.patch.dict(os.environ, {'EDITKARO_CARD': 'off'}):
            kind, key, on, why = card.listing({}, lambda key: False)[-1]
        self.assertEqual((kind, key, on), ('drawn', 'moving-graphics', False))
        self.assertIn('measured', why)
        text = io.StringIO()
        with contextlib.redirect_stdout(text), mock.patch.object(card, 'state', return_value=None):
            card.print_listing([(kind, key, on, why)])
        line = next(ln for ln in text.getvalue().splitlines() if 'moving graphics' in ln)
        self.assertRegex(line, r'^  processor +moving graphics.* polish, graphics +measured')

    def test_no_question_to_ffmpeg(self):
        """The lines of JOBS are what the photograph of an NVIDIA card asks (tests/test_card_photo.py): this one is not among them."""
        self.assertFalse(set(card.DRAWN) & (set(card.JOBS) | set(card.MODELS)))


if __name__ == '__main__':
    unittest.main()
