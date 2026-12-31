"""The small faults of 31 Dec 2026, a class each. Made-up things only (a Ramayan stream), sounds drawn by ffmpeg; no model, no internet, no card.

    python run.py test
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, critic, cut, finalcheck, fixword, fun, funjokes, funlib, funquiet, gameviews, jokes, lookfirst, polish, stream, transcribe  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests import test_critic, test_fun  # noqa: E402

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
        self.assertEqual([x[0] for x in got], ['U2'])
        self.assertAlmostEqual(got[0][1], 20.0 + 3.0 + 0.5, delta=0.11)       # (the second of the finished video: the first stop is before it)
        self.assertAlmostEqual(got[0][2], 2.5, delta=0.11)
        self.assertIn('1 place(s)', funquiet.left_line(self.dir, tl))
        self.assertEqual(funquiet.left_line(self.dir, {**tl, 'stops': tl['stops'][:1]}), '')

    def beside(self, quiet):
        """The edit's sound as `qa` makes it: a tone, silent in these stretches of the clean video."""
        (self.dir / 'check').mkdir(exist_ok=True)
        off = '+'.join(f'between(t,{a},{b})' for a, b in quiet) or '0'
        ff('-f', 'lavfi', '-i', f"aevalsrc='if({off},0,0.2*sin(2*PI*300*t))':s=48000:d=60", '-c:a', 'pcm_s16le', self.dir / 'check' / 'edit-sound.wav')

    def test_a_quiet_end_and_the_pause_behind_it_are_one_silence(self):
        plan = [{'id': i, 'kind': 'freeze', 'item': 'x', 'anchor': F} for i in ('U1', 'U2', 'U3')]
        tl = self.built(('U1', 2.2, 3.0), ('U2', 2.2, 3.0), ('U3', 3.0, 3.0), plan=plan)       # (0.8 s without a sound at the end: nobody minds)
        self.assertEqual(funquiet.left(self.dir, tl), [])
        self.beside([(9.98, 10.7), (20.3, 21.0), (29.0, 32.0)])
        (i, t, s, rest), = funquiet.left(self.dir, tl)       # (U2's pause begins later; around U3 only the recording is quiet: that is his)
        self.assertEqual(i, 'U1')
        self.assertAlmostEqual(t, 12.2, delta=0.11)
        self.assertAlmostEqual(s, 1.5, delta=0.11)
        self.assertAlmostEqual(rest, 0.7, delta=0.11)
        self.assertIn('0.7 s of it a pause in the recording beside it', funquiet.left_line(self.dir, tl))

    def test_what_plays_over_the_pause_ends_it(self):
        tl = self.built(('U1', 2.2, 3.0), plan=[{'id': 'U1', 'kind': 'freeze', 'item': 'x', 'anchor': F}])
        self.beside([(9.98, 10.7)])
        ff('-f', 'lavfi', '-i', 'sine=440:d=1', '-af', 'volume=6dB', self.dir / 'hit.wav')
        tl.update(media={'h': {'path': str(self.dir / 'hit.wav')}}, tracks={'A3': [{'media': 'h', 'rec_f': 252, 'len_f': 25, 'src_in': 0.0, 'src_out': 1.0}]})
        self.assertEqual(funquiet.left(self.dir, tl), [])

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


class LineNumbers(unittest.TestCase):
    """A corrected word never moves the numbers the plans point at."""
    SAID = 'Hanuman ne chhalaang lagayi. Samundar bahut bada tha. Ram ne kaha me??. Phir Lanka aayi. Raavan. Hasa.'

    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        save_json(self.dir / 'project.json', {'title': 'Lanka', 'sources': [], 'duration': 30.0})
        transcribe.write_transcript(self.dir, [{'w': w, 's': 0.5 * k, 'e': 0.5 * k + 0.45, 'p': 0.5} for k, w in enumerate(self.SAID.split())], {})
        save_json(self.dir / 'polish.json', {'fun': [{'id': 'U1', 'kind': 'freeze', 'anchor': {'line': 'L4', 'say': 'Lanka aayi'}}, {'id': 'U2', 'kind': 'sound', 'anchor': {'line': 'L6'}}]})
        save_json(self.dir / 'cut.json', {'remove': [{'from': 'L5', 'to': 'L6', 'why': 'x'}, {'from': 12.5, 'to': 14.0}]})
        save_json(self.dir / 'read' / 'reader.json', {'marks': [{'line': 6, 'mark': 'joke'}], 'topics': [{'lines': [4, 5, 6]}]})

    def lines(self):
        return [ln['text'] for ln in load_json(self.dir / 'transcript' / 'sentences.json')]

    def fix(self, wrong, right):
        words = load_json(self.dir / 'transcript' / 'words.json')
        hits, n = fixword.find_all(words, wrong)
        return fixword.put(self.dir, [(i, n, right) for i in hits], words)

    def test_the_plural_of_an_ordinary_word_is_ordinary_too(self):
        said = 'Ek sikka chahiye. Private dollars dekho. Kumbhakarans so raha hai.'       # ("dollar" is in data/ordinary_words.txt, "dollars" is not)
        transcribe.write_transcript(self.dir, [{'w': w, 's': 0.5 * k, 'e': 0.5 * k + 0.45, 'p': 0.5} for k, w in enumerate(said.split())], {})
        save_json(self.dir / 'final' / 'post-texts.json', {'youtube': {'description': 'Lanka costs 375 dollars. Kumbhakarans sleeps.'}})
        self.fix('dollars', 'dance')
        self.fix('Kumbhakarans', 'Kumbhakaran')
        fixword.still(self.dir)
        self.assertEqual(load_json(self.dir / 'final' / 'post-texts.json')['youtube']['description'], 'Lanka costs 375 dollars. Kumbhakaran sleeps.')
        words = [{'w': 'Taadaka.'}]
        self.assertTrue(fixword.is_gone(words, 'Taadakon'))
        self.assertFalse(fixword.is_gone(words, 'Taadakas'))        # (he still says the name itself)

    def test_a_question_inside_the_new_words_splits_no_line(self):
        got = self.fix('samundar', 'Samundar? Haan. Samundar')
        self.assertFalse(got['moved'])
        self.assertEqual(self.lines()[1], 'Samundar? Haan. Samundar bahut bada tha.')
        self.assertEqual(len(self.lines()), 6)
        self.assertTrue(self.lines()[3].startswith('Phir Lanka'))
        self.assertEqual(self.fix('kaha', 'kaha: chalo!')['moved'], False)      # (and again, on top of the first one)
        self.assertEqual((len(self.lines()), self.lines()[2]), (6, 'Ram ne kaha: chalo! me??.'))
        self.assertNotIn('ends', load_json(self.dir / 'transcript' / 'words.json')[0])

    def test_a_line_that_loses_its_full_stop_stays_a_line(self):
        self.assertFalse(self.fix('lagayi', 'lagayi,')['moved'])
        self.assertEqual(self.lines()[:2], ['Hanuman ne chhalaang lagayi,', 'Samundar bahut bada tha.'])

    def test_the_new_punctuation_is_taken_as_it_is_written(self):
        self.fix('me', 'me?')
        self.assertEqual(self.lines()[2], 'Ram ne kaha me?')
        self.fix('tha', 'thha')                             # (none written: the old one stays)
        self.assertEqual(self.lines()[1], 'Samundar bahut bada thha.')

    def test_two_whole_lines_that_become_one_take_the_plans_with_them(self):
        got = self.fix('Raavan Hasa', 'Raavanhasa')         # (L5 and L6 are one word now: there is no L6 any more)
        self.assertTrue(got['moved'])
        self.assertEqual(len(self.lines()), 5)
        fun = load_json(self.dir / 'polish.json')['fun']
        self.assertEqual([x['anchor']['line'] for x in fun], ['L4', 'L5'])
        self.assertEqual(load_json(self.dir / 'cut.json')['remove'], [{'from': 'L5', 'to': 'L5', 'why': 'x'}, {'from': 12.5, 'to': 14.0}])
        self.assertEqual(load_json(self.dir / 'read' / 'reader.json'), {'marks': [{'line': 5, 'mark': 'joke'}], 'topics': [{'lines': [4, 5, 5]}]})
        self.assertIn('polish.json (1)', got['renumbered'])
        self.assertIn('moved with them', fixword.next_steps(self.dir, got))

    def test_lines_from_an_older_edit_are_made_anew(self):
        save_json(self.dir / 'transcript' / 'sentences.json', [{'n': 1, 'i0': 0, 'i1': 3, 's': 0.0, 'e': 2.0, 'text': 'x'}])      # (not these words' lines)
        self.fix('samundar', 'Sagar')
        self.assertEqual(len(self.lines()), 6)


class Stops(test_fun.TheRules):
    """Where the video waits, and what it shows while it does."""
    for name in [n for n in dir(test_fun.TheRules) if n.startswith('test_')]:
        locals()[name] = None
    del name

    def test_a_stop_that_waits_for_the_sentence_names_the_new_second(self):
        jobs, problems, notes = self.check({'id': 'U1', 'kind': 'freeze', 'anchor': {'line': 'L1', 'say': 'today'}, 'after': -0.5})
        self.assertEqual((problems, round(jobs[0]['t'], 2)), ([], 13.97))
        self.assertIn('U1: at 0:13.4 somebody is in the middle of a sentence: the video stops at 0:14.0', ' '.join(notes))
        self.assertNotIn('in the middle of a sentence', ' '.join(self.check({'id': 'U1', 'kind': 'freeze', 'anchor': {'line': 'L1', 'say': 'today'}, 'after': 0.3})[2]))

    def test_a_scene_begins_where_the_recording_jumps(self):
        v1 = [{'media': 'a', 'src_in': 0.0, 'src_out': 4.0, 'rec_f': 0}, {'media': 'a', 'src_in': 4.8, 'src_out': 8.0, 'rec_f': 100}, {'media': 'a', 'src_in': 300.0, 'src_out': 304.0, 'rec_f': 180},
              {'media': 'a', 'src_in': 50.0, 'src_out': 54.0, 'rec_f': 280}, {'media': 'b', 'src_in': 54.1, 'src_out': 58.0, 'rec_f': 380}]
        self.assertEqual(fun.scene_ends({'fps': '25/1', 'tracks': {'V1': v1}}), [7.2, 11.2, 15.2])       # (0.8 s of silence cut out is no new scene)

    def test_a_freeze_at_the_end_of_a_scene_shows_that_scene(self):
        speech = [(2.0, 7.12), (8.0, 9.0)]
        self.assertEqual(fun.stop_at(7.12, 7.12, speech, [7.2]), 7.12)                # (right after the word: still in it)
        self.assertEqual(fun.stop_at(7.27, 7.12, speech, [7.2]), 7.2)                 # (0.15 s after the word, 0.07 s into the next scene)
        self.assertEqual(fun.stop_at(9.4, 7.12, speech, [7.2]), 9.4)                  # (well into the next one: meant so)
        self.assertEqual(fun.stop_at(7.27, 7.12, speech, []), 7.27)
        self.assertEqual(fun.stop_at(7.0, 7.0, [(2.0, 9.0)], [7.2]), 7.2)             # (the next scene begins with a word: the sentence is over at the cut)
        self.assertIsNone(fun.stop_at(7.0, 7.0, [(2.0, 9.0)], []))

    def test_a_sound_that_stops_the_video_holds_its_picture(self):
        """It stood on a black picture."""
        self.dir.joinpath('conch.wav')
        ff('-f', 'lavfi', '-i', 'sine=440:d=1', self.dir / 'conch.wav')
        row = self.row('conch', kind='sound', path=str(self.dir / 'conch.wav'), s=1.0)
        tl = {'fps': '25/1', 'width': W, 'height': H, 'frames': 500, 'tracks': {'V1': [], 'V2': []}}
        there = np.full((H, W, 3), (200, 90, 40), np.uint8)
        with mock.patch.object(fun, 'picture_at', lambda *a: there):
            for kind, look in (('sound', (200, 90, 40)), ('black', (0, 0, 0))):
                out, n = fun.stop_clip({'id': f'U-{kind}', 'kind': kind, 'item': 'conch', 'row': row, 'stop': True, 't': 4.0, 's': 1.0}, tl, self.dir / 'stops')
                self.assertEqual(n, 25)
                for f in (0, 20):
                    self.assertLess(max(abs(a - b) for a, b in zip(test_fun.colour_at(out, f), look)), 8, kind)


class Speed(unittest.TestCase):
    """`polish --check` reads a picture once, and again when what it read changed."""

    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        (self.dir / 'game').mkdir()
        self.read, self.scan = [], {'key': 'k1', 'shows': []}

        def frames(path, start, length, fps, w, h):
            self.read.append(round(start, 2))
            yield 0.0, f'{start:.1f}'
        for p in (mock.patch.object(gameviews, '_frames', frames), mock.patch('editkaro.gamescan.fresh', lambda *a: self.scan),
                  mock.patch('editkaro.gamescan.read_screen', lambda img: {'sub': [f'line {img}'], 'fail': None, 'at': []}), mock.patch('editkaro.gamescan.short_lines', lambda *a: None)):
            p.start()
            self.addCleanup(p.stop)

    def words(self, *spans, name='near.json', size=100):
        project = {'duration': 100.0, 'sources': [{'path': 'lanka.mp4', 'size': size, 'offset': 0.0, 'duration': 100.0}]}
        return [r[1] for r in gameviews.near_words(self.dir, project, spans, name, 0.0)]

    def test_each_stretch_is_read_once(self):
        first = self.words((10, 12), (20, 22))
        zooms = self.words((30, 32), name='near-zooms.json')
        self.assertEqual((first, zooms, self.read), ([['line 10.0'], ['line 20.0']], [['line 30.0']], [10.0, 20.0, 30.0]))
        self.assertEqual((self.words((10, 12), (20, 22)), self.words((30, 32), name='near-zooms.json')), (first, zooms))
        self.assertEqual(len(self.read), 3)                 # (one list no longer throws the other one out)
        self.words((10, 12), (40, 42))
        self.assertEqual(self.read[3:], [40.0])             # (one moved zoom: its own seconds only)

    def test_another_recording_or_another_look_at_the_game_reads_again(self):
        self.words((10, 12))
        self.words((10, 12), size=200)
        self.scan = {'key': 'k2', 'shows': []}
        self.words((10, 12), size=200)
        self.assertEqual(self.read, [10.0, 10.0, 10.0])

    def test_the_library_is_read_once_while_a_plan_is_checked(self):
        with mock.patch.object(fun, 'home', lambda: self.dir / 'fun'), mock.patch.object(fun, 'own_sounds', lambda: []), mock.patch.object(fun, 'settings', lambda: {}):
            (self.dir / 'x.wav').touch()
            row = {'id': 'conch', 'name': 'conch', 'what': 'a conch', 'feeling': 'win', 'kind': 'sound', 's': 1.0, 'path': str(self.dir / 'x.wav'), 'sound': True, 'norm_db': 0.0, 'max_m': -14.0, 'source': 'a test'}
            fun.save(row)
            with mock.patch.object(funlib, '_db', wraps=funlib._db) as opened:
                with funlib.once():
                    got = [funlib.rows() for _ in range(5)]
                    got[0][0]['feeling'] = 'changed by a caller'
                    with funlib.once():
                        self.assertEqual(funlib.rows()[0]['feeling'], 'win')
                    self.assertEqual(opened.call_count, 1)
                fun.save({**row, 'id': 'drum'})                 # (after the check: read afresh)
                self.assertEqual(len(funlib.rows()), 2)

    def test_the_judge_hears_the_cheap_problems_first(self):
        """A sound that isn't on the shelf was told after half a minute of reading pictures."""
        save_json(self.dir / 'timeline.json', {'fps': '25/1'})
        save_json(self.dir / 'polish.json', {'fun': [{'id': 'U1', 'kind': 'joke', 'happens': 'he falls', 'anchor': F, 'versions': [{'idea': 'a', 'text': 'a'}, {'idea': 'b', 'text': 'b'}]}]})
        with mock.patch.object(funjokes, 'wanted', lambda *a: 3), mock.patch.object(fun, 'resolve', lambda *a: ([], ['U1: "x" is not on the shelf'], [])), \
                mock.patch.object(fun, 'check', side_effect=AssertionError('the dear check came first')), mock.patch('sys.stderr'), mock.patch('builtins.print') as said:
            with self.assertRaises(SystemExit) as end:
                funjokes.ask(self.dir)
        self.assertIn('is not on the shelf', ' '.join(map(str, [end.exception.code, *(c.args[0] for c in said.call_args_list if c.args)])))


class TheWords(unittest.TestCase):
    """A scene's last word, a line that is only shorter, a mark that is answered."""
    WORDS = [{'w': w, 's': s, 'e': e} for w, s, e in (('phir', 10.0, 10.4), ('usne', 10.5, 10.9), ('setu', 11.0, 11.4), ('banaya.', 11.5, 12.0), ('Aur', 12.3, 12.5), ('phir', 12.6, 15.0), ('chala.', 15.1, 18.0))]
    LINES = [{'n': 1, 'i0': 0, 'i1': 3, 's': 10.0, 'e': 12.0}, {'n': 2, 'i0': 4, 'i1': 6, 's': 12.3, 'e': 18.0}]

    def end(self, b, lines=None, **k):
        return round(stream.said_whole(b, self.WORDS, self.LINES if lines is None else lines, **k), 2)

    def test_a_scene_ends_when_his_sentence_is_over(self):
        self.assertEqual(self.end(11.9), 12.2)               # (0.1 s inside the last word: to its end, and up to the next word)
        self.assertEqual(self.end(11.0, self.LINES[:1]), 12.2)
        self.assertEqual(stream.said_whole(17.9, self.WORDS, self.LINES), 18.5)       # (nobody speaks after it: half a second)
        self.assertEqual(self.end(9.0), 9.0)                 # (nothing is said there)
        self.assertEqual(self.end(12.7), 12.6)               # (5 s to the end of the sentence: it stays cut there, off the word)
        self.assertEqual(self.end(17.9, most=18.1), 18.1)    # (never into the next scene)

    def test_only_an_end_the_choice_wrote_itself(self):
        src = [{'offset': 0.0, 'duration': 100.0}]
        row = {'a': 5.0, 'b': 11.9, 'hard': [False, True]}
        self.assertEqual(round(stream.stretches([row], self.WORDS, src, self.LINES)[0][2], 2), 12.2)
        self.assertEqual(stream.stretches([row], self.WORDS, src)[0][2], 12.0)        # (without the lines: at least the word)

    def test_a_line_that_is_only_shorter_is_in_the_cut(self):
        with tempfile.TemporaryDirectory() as d:
            save_json(Path(d) / 'transcript' / 'words.json', [{'w': 'Suno.', 's': 5.0, 'e': 5.6}, {'w': 'Gaya.', 's': 20.0, 'e': 20.5}])
            save_json(Path(d) / 'transcript' / 'sentences.json', [{'n': 1, 'i0': 0, 'i1': 0, 's': 5.0, 'e': 5.6}, {'n': 2, 'i0': 1, 'i1': 1, 's': 20.0, 'e': 20.5}])
            tl = {'fps': '25/1', 'duration': 5.0, 'tracks': {'V1': [{'rec_in': 0.0, 'rec_out': 5.0, 'rec_range': [5.1, 10.1]}]}}
            with mock.patch('editkaro.broll.clean_at', lambda t, x: x - 5.1 if 5.1 <= x <= 10.1 else None):
                self.assertEqual(polish.shortened_lines(Path(d), tl), {1})

    def test_a_mark_about_a_misheard_word_goes_with_its_correction(self):
        why = "the word written as 'chatayo' is most likely Jatayu, misheard"
        fixed = [{'w': 'Jatayu', 'was': 'Chatayo', 's': 101.0, 'e': 101.5, 'fixed': True}]
        self.assertTrue(lookfirst.answered(100.0, why, fixed))
        self.assertFalse(lookfirst.answered(100.0, why, [{'w': 'Chatayo', 's': 101.0, 'e': 101.5}]))      # (nobody corrected it yet)
        self.assertFalse(lookfirst.answered(300.0, why, fixed))                                            # (another place)
        self.assertFalse(lookfirst.answered(100.0, 'a joke about a religion: chatayo', fixed))             # (not about the hearing: it stays)


class Heard(unittest.TestCase):
    """The joins heard again: only those of this edit, and no game noise."""
    def got(self, text):
        return [(k * 0.3, k * 0.3 + 0.2, {'w': w}) for k, w in enumerate(text.split())]

    def test_a_games_noise_is_no_word(self):
        said = [{'w': w} for w in 'haan bhai Lanka chalo ja'.split()]
        self.assertEqual(finalcheck.noise(self.got('chalo जाज, जाज, जाज, bhai'), said), {1, 2, 3})
        self.assertEqual(finalcheck.noise(self.got('haan haan haan haan'), said), set())         # (a real leftover: he says it elsewhere)
        self.assertEqual(finalcheck.noise(self.got('arre arre bhai'), said), set())              # (our letters, twice: it may be a word)
        self.assertEqual(finalcheck.noise(self.got('जाज, जाज,'), [{'w': 'हाँ'}, {'w': 'भाई'}]), set())      # (a transcript in Hindi letters)
        self.assertEqual(finalcheck.noise(self.got('raavanraj raavanraj raavanraj'), said), set())

    def test_the_joins_of_an_older_cut_are_left_out(self):
        words = [{'w': 'Lanka', 's': 1.0, 'e': 1.8}, {'w': 'chalo', 's': 2.2, 'e': 2.9}]
        res = {'joins': 2, 'flagged': [{'t': 2.0, 'missing': [], 'stray': ['kya']}, {'t': 9.0, 'missing': ['x'], 'stray': []}],
               'heard': [{'t': 2.0, 'key': 'k2', 'rel': [[-0.1, 0.1, 'kya']]}, {'t': 9.0, 'key': 'gone', 'rel': []}]}
        tl = {'tracks': {'V1': [{'rec_in': 0.0}, {'rec_in': 5.0}, {'rec_in': 30.0}]}}
        with mock.patch.object(finalcheck, 'join_key', lambda p, t, at: {5.0: 'k2', 30.0: 'new'}[at]), mock.patch('editkaro.captions.kept_words', lambda t, w: [(4.0, 4.8, w[0]), (5.2, 5.9, w[1])]):
            flagged, new = finalcheck.flagged_now(Path('x'), tl, res, words)
            self.assertEqual(([(f['t'], f['stray']) for f in flagged], new), ([(5.0, ['kya'])], 1))       # (it is at 5 s now; the other one is gone, one was never heard)
            res['heard'][0]['rel'] = [[-1.0, -0.2, 'Lanka'], [-0.18, -0.08, 'जाज,'], [-0.05, 0.1, 'जाज,'], [0.2, 0.9, 'chalo']]
            self.assertEqual(len(finalcheck.flagged_now(Path('x'), tl, res, words)[0]), 1)
            self.assertEqual(finalcheck.flagged_now(Path('x'), {**tl, 'gaming': {'webcam': None}}, res, words)[0], [])
        self.assertEqual(finalcheck.flagged_now(Path('x'), tl, {'flagged': res['flagged']}), (res['flagged'], 0))      # (heard before joins had a code)

    def test_every_message_of_a_phone_has_its_words(self):
        joke = {'kind': 'freeze', 'design': 'phone', 'text': 'Main sun raha hoon'}
        both = {**joke, 'data': {'messages': [{'name': 'Vibhishan', 'text': 'Bolte raho'}, {'name': 'Vibhishan', 'text': 'Main sun raha hoon'}]}}
        self.assertIn('(Vibhishan: Bolte raho / Vibhishan: Main sun raha hoon)', funjokes.shown(both))
        self.assertIn('(from Vibhishan)', funjokes.shown({**joke, 'data': {'messages': [{'name': 'Vibhishan', 'text': 'Main sun raha hoon.'}]}}))
        self.assertIn('(Vibhishan: sun)', funjokes.shown({**joke, 'data': {'messages': [{'name': 'Vibhishan', 'text': 'sun'}]}}))


class TheOpeningAsItPlays(unittest.TestCase):
    """The critic and the stranger see the opening with its look, not only the same moments later."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pdir, tl = test_critic.made_up_edit(tmp.name)
        self.tl = {**tl, 'gaming': {'webcam': None}, 'cold_open': {'t0': 20.0, 't1': 23.0, 'lines': [5, 7], 'parts': [{'t0': 20.0, 't1': 23.0, 'lines': [5, 5], 'say': 'namaste'}, {'t0': 30.0, 't1': 32.0, 'lines': [7, 7], 'say': 'phir milenge'}], 'look': {'bw': True}}}
        self.save()
        self.still = mock.patch('editkaro.storyboard.still', side_effect=self.drawn)
        self.asked = []

    def save(self):
        save_json(self.pdir / 'timeline.json', self.tl)

    def drawn(self, pdir, timeline, t, cache, front=False, **k):
        from PIL import Image
        self.asked += [round(t, 2)] if front else []
        return Image.new('RGB', (64, 36))

    def make(self, rnd=1):
        with self.still, mock.patch('editkaro.assets.index', return_value={'assets': {}}), mock.patch.object(critic, '_face_box', test_critic.face_in_the_middle), \
                mock.patch.object(critic, 'measure', return_value=[]), mock.patch('builtins.print'):
            critic.make(self.pdir, rnd)
        return self.pdir / 'critic' / f'r{rnd}'

    def test_a_picture_every_second_and_it_comes_first(self):
        d = self.make()
        self.assertEqual(self.asked, [20.5, 21.5, 22.5, 30.5, 31.5])
        text = (d / 'critic-input.txt').read_text(encoding='utf-8')
        self.assertLess(text.index('opening-01.jpg: #O1-#O5'), text.index('sheet-01.jpg'))
        self.assertLess(text.index('#O4   0:03.5 = #'), text.index('PICTURES'))
        self.assertTrue((d / 'opening-01.jpg').is_file())
        del self.tl['gaming']                               # (any other kind of video: as before)
        self.assertEqual(critic.opening_tiles(self.pdir, self.tl, [{'t': 1.0}]), [])

    def test_a_problem_of_the_opening_is_told_as_one_and_goes_when_it_changes(self):
        d = self.make()
        same = load_json(d / 'packets.json')['review.json']['opening']['O2']
        save_json(d / 'review.json', {'problems': [{'tile': '#o2', 'kind': 'text_over_face', 'what': 'the label lies on his eyes', 'fix': 'no words in this part'},
                                                   {'tile': same, 'kind': 'text_over_face', 'what': 'a pop-up on his mouth', 'fix': 'smaller'}], 'facts': []})
        with mock.patch('builtins.print'), self.still:
            self.assertEqual(critic.merge(self.pdir), 0)
            pend = load_json(self.pdir / 'critic' / 'fixes.json')['pending']
            self.assertEqual(sorted(x['what'] for x in pend), ['In the opening: the label lies on his eyes', 'a pop-up on his mouth'])
            with mock.patch('editkaro.assets.index', return_value={'assets': {}}):
                critic.second_look(self.pdir)
        self.assertIn('opening-01.jpg', (d / 'second-input.txt').read_text(encoding='utf-8'))
        save_json(d / 'second.json', {'problems': [{'tile': 'O2', 'kind': 'text_over_face', 'what': 'letters over his face', 'fix': 'leave them out'}]})
        with mock.patch('builtins.print'):
            self.assertEqual(critic.merge(self.pdir), 0)
        self.assertEqual([x['what'][:14] for x in load_json(self.pdir / 'critic' / 'fixes.json')['fix']], ['In the opening'])      # (two saw that one, not the other)
        asked = len(self.asked)
        self.tl['cold_open']['parts'][0]['words'] = False
        self.save()
        d = self.make(2)
        self.assertGreater(len(self.asked), asked)
        save_json(d / 'review.json', {'problems': [], 'facts': []})
        with mock.patch('builtins.print'):
            self.assertEqual(critic.merge(self.pdir), 0)
        fixes = load_json(self.pdir / 'critic' / 'fixes.json')
        self.assertEqual([x['what'][:14] for x in fixes['fix']], [])
        self.assertIn('and the opening (#O1 ...)', (d / 'critic-input.txt').read_text(encoding='utf-8'))


class WhatWentQuietly(test_fun.TheRules):
    """Words that went without a line about it, and a piece of music that lost its end with them."""
    for name in [n for n in dir(test_fun.TheRules) if n.startswith('test_')]:
        locals()[name] = None
    del name

    def test_a_lone_word_is_named_with_the_way_back(self):
        rows = [{'num': 4, 'kind': 'lone word', 'range': [61.0, 61.4], 'label': 'Achha.'}, {'num': 5, 'kind': 'dead air', 'range': [70.0, 75.0], 'label': ''},
                {'num': 6, 'kind': 'lone word', 'range': [80.0, 80.3], 'label': 'Haan.', 'restored': True}]
        got = cut.left_alone(Path('lanka-10min'), rows)
        self.assertEqual(len(got), 1)
        self.assertIn('#4 1:01.0 "Achha."', got[0])
        self.assertTrue(got[0].endswith('run.py keep lanka-10min 4'))
        self.assertNotIn('Haan', got[0])
        self.assertEqual(cut.left_alone(Path('x'), rows[1:]), [])

    def test_music_that_should_end_on_a_word_that_is_gone(self):
        self.row('veena', kind='music', feeling='sad', path=str(self.dir / 'veena.mp3'), s=90.0, **{'in': 0.0})
        m = {'id': 'M1', 'kind': 'music', 'mood': 'sad', 'anchor': F, 'until': {'line': 'L1', 'say': 'gone'}}
        jobs, problems, notes = self.check(m)
        self.assertEqual((problems, jobs[0]['s']), ([], fun.LENGTH['music']))
        self.assertIn('M1: the word it should end on ("gone") was cut out', ' '.join(notes))
        self.assertNotIn('should end on', ' '.join(self.check({**m, 'until': 4})[2]))


if __name__ == '__main__':
    unittest.main()
