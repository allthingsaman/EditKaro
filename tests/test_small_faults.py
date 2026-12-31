"""The small faults of 31 Dec 2026, a class each. Made-up things only (a Ramayan stream), sounds drawn by ffmpeg; no model, no internet, no card.

    python run.py test
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, funjokes, funquiet, jokes  # noqa: E402
from editkaro.common import save_json  # noqa: E402
from tests import test_fun  # noqa: E402

H, W, ff = test_fun.H, test_fun.W, test_fun.ff
F, X = {'event': 'F01'}, {'event': 'X1'}


class Silence(test_fun.TheRules):
    """No silent place under a standing picture is overlooked."""
    for name in [n for n in dir(test_fun.TheRules) if n.startswith('test_')]:
        locals()[name] = None                               # (the rules' own tests ran already)
    del name

    def setUp(self):
        super().setUp()
        save_json(self.dir / 'project.json', {'stream': {'from': 'lanka'}})

    def tone(self, name, heard, silent=0.0, feeling='funny', **more):
        f = self.dir / f'{name}.wav'
        ff('-f', 'lavfi', '-i', f'sine=440:d={heard}', '-af', f'volume=10dB,apad=pad_dur={silent}', f)
        return self.row(name, kind='sound', path=str(f), s=round(heard + silent, 2), feeling=feeling, checked=True, **more)

    def notes(self, *items):
        return [n for n in self.check(*items)[2] if funquiet.is_note(n)]

    def test_each_silent_joke_is_named_with_sounds_that_last(self):
        self.tone('pop', 0.3)
        for name, s in (('laugh', 3.2), ('chuckle', 2.9), ('giggle', 3.0), ('long-laugh', 9.0)):
            self.tone(name, s)
        self.tone('sad-horn', 3.0, feeling='sad')
        self.tone('mostly-nothing', 0.4, 2.8)               # (its length fits, what is heard of it doesn't)
        two = [{'id': 'U1', 'kind': 'freeze', 'item': 'pop', 'text': 'bas ek phal', 's': 3.0, 'anchor': F}, {'id': 'U2', 'kind': 'freeze', 'item': 'mostly-nothing', 'text': 'phal gaya', 's': 3.0, 'anchor': X}]
        got = self.notes(*two)
        self.assertEqual([n[:2] for n in got], ['U1', 'U2'])
        self.assertIn('silent at its end', got[0])
        self.assertIn('(pop is heard to 0.3 s)', got[0])
        self.assertEqual(got[0].count(' s), "') + 1, 3)     # (three of them)
        for name in ('laugh', 'chuckle', 'giggle'):
            self.assertIn(f'"{name}"', got[0])
        for name in ('sad-horn', 'mostly-nothing', 'long-laugh'):
            self.assertNotIn(name, got[0])

    def test_silence_on_purpose_stays(self):
        self.tone('pop', 0.3)
        one = {'id': 'U1', 'kind': 'freeze', 'item': 'pop', 'text': 'bas ek phal', 's': 3.0, 'anchor': F}
        self.assertEqual(len(self.notes(one)), 1)
        self.assertEqual(self.notes({**one, 'silence': True}), [])
        self.assertEqual(self.notes({**one, 'sound': False}), [])
        self.assertEqual(self.notes({**one, 's': 1.4}), [])

    def test_a_file_is_measured_once_and_again_when_it_changed(self):
        r = self.tone('pop', 0.3)
        with mock.patch.object(funquiet, '_peaks', wraps=funquiet._peaks) as listen:
            funquiet.levels([r])
            funquiet.levels([r])
            self.assertEqual(listen.call_count, 1)
            funquiet.levels([self.tone('pop', 0.6)])
            self.assertEqual(listen.call_count, 2)

    def test_a_drawn_joke_is_silent_until_its_stamp_falls(self):
        r = self.tone('horn', 4.0)
        job = {'id': 'U1', 'kind': 'freeze', 'text': 'TOTAL', 'design': 'bill', 'data': {'rows': [['Phal', '3'], ['Vatika', '1'], ['Lanka', '1']]}, 's': 4.0, 'stop': True, 't': 5.0, 'row': r}
        self.assertEqual(funquiet.silent(job), [])           # (no browser here: its words come up with the sound)
        with mock.patch.dict(jokes._ANSWER, {'ready': True}):
            self.assertEqual(jokes.usual_hit(job), 1.28)
            self.assertEqual(funquiet.silent(job), [(0.0, 1.25)])
            self.assertIn('silent at its beginning', funquiet.notes(self.dir, [job])[0])
            self.assertEqual(funquiet.silent({**job, 'drawn': {'hit': 0.3}}), [])       # (drawn: the measured one counts)

    def test_every_idea_that_waits_for_the_judge_is_told(self):
        save_json(self.dir / 'transcript' / 'words.json', [])
        plan = {'fun': [{'id': 'U1', 'kind': 'freeze', 'anchor': F, 'versions': [{'text': 'a'}, {'text': 'b'}, {'text': 'c'}]}]}
        said = iter([['U1 (1:40.0): silent at its end: a', 'more'], ['U1 (1:40.0): silent at its end: b', 'more'], ['U1 (1:40.0): silent at its end: a', 'more']])
        with mock.patch.object(funjokes, 'settle', lambda pdir, items, k=0: (items, [], [])), mock.patch.object(funjokes, 'open_ones', lambda pdir, items: items):
            self.assertEqual(funjokes.check_all(self.dir, plan, lambda p: ([], next(said))),
                             ([], ['U1 (1:40.0): silent at its end: a', 'more', 'U1 (1:40.0): silent at its end: b [its idea 2]']))

    def built(self, *stops, plan=(), kind=None):
        """A timeline whose stops are real little clips: (id, seconds with a tone, seconds in all)."""
        rows = []
        for k, (i, heard, whole) in enumerate(stops):
            f = self.dir / f'{i}.mp4'
            ff('-f', 'lavfi', '-i', f'color=black:s={W}x{H}:r=25:d={whole}', '-f', 'lavfi', '-i', f'sine=440:d={heard}', '-af', f'volume=10dB,apad=whole_dur={whole}', '-c:a', 'aac', '-t', whole, f)
            rows.append({'id': i, 'f': 250 * (k + 1), 'len_f': int(whole * 25), 'path': str(f)})
        save_json(self.dir / 'polish.json', {'fun': list(plan)})
        save_json(self.dir / 'project.json', kind or {'stream': {'from': 'lanka'}})
        return {'fps': '25/1', 'duration': 60.0, 'frames': 1500, 'tracks': {}, 'stops': rows}

    def test_the_built_edit_is_listened_to(self):
        plan = [{'id': i, 'kind': 'freeze', 'item': 'x', 'anchor': F, **more} for i, more in (('U1', {}), ('U2', {}), ('U3', {'silence': True}))]
        tl = self.built(('U1', 3.0, 3.0), ('U2', 0.5, 3.0), ('U3', 0.5, 3.0), plan=plan)
        got = funquiet.left(self.dir, tl)
        self.assertEqual([i for i, _, _ in got], ['U2'])
        self.assertAlmostEqual(got[0][1], 20.0 + 3.0 + 0.5, delta=0.11)       # (the second of the finished video: the first stop is before it)
        self.assertAlmostEqual(got[0][2], 2.5, delta=0.11)
        self.assertIn('1 place(s)', funquiet.left_line(self.dir, tl))
        self.assertEqual(funquiet.left_line(self.dir, {**tl, 'stops': tl['stops'][:1]}), '')

    def test_a_walkthrough_may_stand_in_silence(self):
        plan = [{'id': 'U1', 'kind': 'freeze', 'anchor': F}]
        self.assertEqual(funquiet.left(self.dir, self.built(('U1', 0.1, 3.0), plan=plan, kind={'stream': {}, 'gaming_kind': 'walkthrough'})), [])

    def test_autopilot_says_it_and_stops_for_nothing(self):
        save_json(self.dir / 'timeline.json', {})
        for left, code in (([], 0), (['no critic'], 1)):
            with mock.patch.object(autopilot, 'project_dir', lambda p: self.dir), mock.patch.object(autopilot, 'missing', lambda p: left), \
                    mock.patch.object(funquiet, 'left_line', lambda *a: '2 place(s) ...'), mock.patch.object(sys, 'argv', ['autopilot', 'x', '--check']), mock.patch('builtins.print') as said:
                with self.assertRaises(SystemExit) as end:
                    autopilot.main()
            self.assertEqual(end.exception.code, code)
            self.assertIn('2 place(s)', said.call_args_list[-1].args[0])

    def test_the_saved_file_is_listened_to(self):
        f = self.dir / 'preview.mp4'
        ff('-f', 'lavfi', '-i', f'color=black:s={W}x{H}:r=25:d=6', '-f', 'lavfi', '-i', "aevalsrc='if(between(t,2,4),0,0.3*sin(2*PI*440*t))':s=48000:d=6", '-c:a', 'aac', f)
        (a, d), = funquiet.places(f)
        self.assertAlmostEqual(a, 2.0, delta=0.1)
        self.assertAlmostEqual(d, 2.0, delta=0.1)
        self.assertIn('1 place(s)', funquiet.file_line(f))
        self.assertIn('0:02.0 (2.0 s)', funquiet.file_line(f))


if __name__ == '__main__':
    unittest.main()
