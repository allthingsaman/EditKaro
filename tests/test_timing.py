"""EK-016 phase 1: the stopwatch. run.py notes each command's time in its project (timing.jsonl), with what ran on the card;
`python run.py timing <project>` shows where the time went. Run with:

    python run.py test
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import run as launcher  # noqa: E402
from editkaro import card, common, timing  # noqa: E402


def line(command, start, seconds, options=(), **more):
    return {'command': command, 'options': list(options), 'start': f'2026-01-05T{start}', 'seconds': seconds, 'ok': True, **more}


class TheClock(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.pdir = self.dir / 'lanka'
        self.pdir.mkdir()
        (self.pdir / 'project.json').write_text('{"name": "lanka"}', encoding='utf-8')
        self.facts = self.dir / 'facts'
        self.facts.touch()

    def lines(self):
        f = self.pdir / 'timing.jsonl'
        return [json.loads(ln) for ln in f.read_text(encoding='utf-8').splitlines()] if f.exists() else []

    def test_a_command_notes_its_project_and_the_card(self):
        with mock.patch.dict(os.environ, {'EDITKARO_CLOCK': str(self.facts)}), mock.patch.object(card, '_USED', set()):
            common.project_dir(self.pdir)
            card.used('pictures', True)
            card.used('pictures', True)                                          # once is enough
            card.used('voice', False)
            common.clock(waits=True)
        launcher.write_time(self.facts, 'broll', ['lanka', '--search', '--note=Sita ki baat', 'Ravan ka scene'], 1767600000, 12.34, True)
        got = self.lines()[0]
        self.assertEqual({k: got[k] for k in ('command', 'options', 'seconds', 'ok', 'card', 'processor', 'waits')},
                         {'command': 'broll', 'options': ['--search', '--note'], 'seconds': 12.3, 'ok': True, 'card': ['pictures'],
                          'processor': ['voice'], 'waits': True})
        self.assertNotIn('Ravan', json.dumps(got))                               # never what he typed

    def test_no_clock_no_project_no_folder_no_line_and_never_an_error(self):
        with mock.patch.dict(os.environ):
            os.environ.pop('EDITKARO_CLOCK', None)
            common.clock(project='x')                                            # a step started by hand
            os.environ['EDITKARO_CLOCK'] = str(self.dir / 'no' / 'such' / 'folder')
            common.clock(project='x')
        launcher.write_time(self.facts, 'library', [], 0, 1, True)               # it has no project
        self.facts.write_text('{"project": "%s"}\n' % (self.dir / 'gone').as_posix(), encoding='utf-8')
        launcher.write_time(self.facts, 'cleanup', [], 0, 1, True)               # the project was deleted
        self.facts.write_text('not json\n', encoding='utf-8')
        launcher.write_time(self.facts, 'cut', [], 0, 1, True)
        launcher.write_time(self.dir / 'missing', 'cut', [], 0, 1, True)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ['facts', 'lanka'])
        self.assertEqual(self.lines(), [])

    def test_a_stopped_command_is_noted_and_the_facts_file_goes(self):
        made = []

        def child(cmd, cwd=None, env=None):
            made.append(env['EDITKARO_CLOCK'])
            Path(made[0]).write_text(json.dumps({'project': str(self.pdir)}) + '\n', encoding='utf-8')
            raise KeyboardInterrupt
        with mock.patch.object(launcher.subprocess, 'run', side_effect=child), self.assertRaises(KeyboardInterrupt):
            launcher.timed(['x'], {}, 'qa', ['lanka', '--listen'])
        self.assertEqual([(r['command'], r['options'], r['ok']) for r in self.lines()], [('qa', ['--listen'], False)])
        self.assertFalse(Path(made[0]).exists())

    def test_through_run_py(self):
        """The real launcher: a command that ends well, one that fails (its exit code kept), and `timing` itself, which
        leaves no line."""
        (self.pdir / 'transcript').mkdir()
        (self.pdir / 'transcript' / 'words.json').write_text('[]', encoding='utf-8')
        env = dict(os.environ, EDITKARO_OUTPUT=str(self.dir), EDITKARO_LOCAL_SETTINGS='off')

        def go(*args):
            return subprocess.run([sys.executable, str(ROOT / 'run.py'), *args], cwd=ROOT, env=env, capture_output=True, text=True,
                                  encoding='utf-8', errors='replace')
        go('find', 'lanka', 'Ravan ne Sita')
        bad = go('move', 'lanka')
        self.assertNotEqual(bad.returncode, 0)
        table = go('timing', 'lanka')
        self.assertEqual(table.returncode, 0, table.stdout + table.stderr)
        self.assertEqual([r['command'] for r in self.lines()][:1], ['find'])
        self.assertNotIn('timing', [r['command'] for r in self.lines()])
        self.assertIn('find', table.stdout)


class TheTable(unittest.TestCase):
    RUNS = [line('transcribe', '10:00:00', 300, card=['speech'], processor=['sounds']),
            line('qa', '10:10:00', 240, ['--listen'], card=['speech']),
            line('storyboard', '10:12:00', 240, processor=['faces']),             # 2 minutes beside qa
            line('storyboard', '10:20:00', 600, ['--open'], waits=True),
            line('polish', '12:30:00', 90, ['--build']),                          # after a break of 2 hours
            line('polish', '12:33:00', 30, ['--build'], ok=False)]

    def runs(self, rows=None):
        with tempfile.TemporaryDirectory() as d:
            text = '\n'.join(json.dumps(r) for r in (self.RUNS if rows is None else rows))
            (Path(d) / 'timing.jsonl').write_text(text + '\n{"command": "half', encoding='utf-8')    # a half-written line
            return timing.read(d)

    def test_steps_put_together_and_the_time_on_the_clock(self):
        runs = self.runs()
        self.assertEqual(len(runs), 6)
        got = {s['step']: (s['runs'], s['seconds'], s['failed']) for s in timing.steps(runs)}
        self.assertEqual(got['polish --build'], (2, 120, 1))
        t = timing.totals(runs)
        self.assertEqual((t['work'], t['clock'], t['waiting']), (900, 780, 600))    # qa and the storyboard overlap by 2 min
        self.assertEqual((t['between'], t['breaks']), (5 * 60 + 4 * 60 + 90, 2 * 3600))

    def test_what_he_reads(self):
        text = '\n'.join(timing.report('lanka', self.runs()))
        for part in ('card: speech to text; processor: laughs, claps and music', 'waiting for you', '2x  polish --build',
                     '(1 stopped or failed)', 'side by side saved 2 min 00 s', 'breaks (nothing for half an hour or more): 2 h 00 min',
                     '* the longest steps'):
            self.assertIn(part, text)
        every = '\n'.join(timing.report('lanka', self.runs(), every=True))
        self.assertEqual(every.count('polish --build'), 2)
        self.assertEqual([timing.say(s) for s in (3.6, 59.6, 200, 3599.7, 3900)],
                         ['4 s', '1 min 00 s', '3 min 20 s', '1 h 00 min', '1 h 05 min'])

    def test_an_edit_from_before_the_stopwatch(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'project.json').write_text('{}', encoding='utf-8')
            out = io.StringIO()
            with redirect_stdout(out), mock.patch.object(sys, 'argv', ['timing', d]):
                timing.main()
        self.assertIn('no times yet', out.getvalue())


if __name__ == '__main__':
    unittest.main()
