"""EK-030: a whole stream becomes a video. A made-up stream of 100 minutes (Ram plays a game about Lanka): its words, a break screen, a
loud fight, scenes as helpers would write them. No model, no real video.

    python run.py test -k Stream
"""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import gamecut, stream, streamscan as ss  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from editkaro.transcribe import write_transcript  # noqa: E402

SR = 16000
TOTAL = 6000.0
BREAK = (3000.0, 3600.0)


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        got = fn(*a, **k)
    return got, out.getvalue()


def talk(a, b, every=10.0):
    """A sentence of six words (3 s) every ten seconds."""
    out, t, n = [], a, 0
    while t + 3 < b:
        text = f'ab hum dekhte hain kya{n} hoga.'.split()
        out += [{'w': w, 's': round(t + 0.5 * k, 2), 'e': round(t + 0.5 * k + 0.45, 2), 'p': 0.9, 'part': 0} for k, w in enumerate(text)]
        t, n = t + every, n + 1
    return out


def scene(n, a, b, strength=3, kind='funny', needs=(), secs=60.0, skip=(), what=None):
    return {'n': n, 'a': a, 'b': b, 'what': what or f'Scene {n}', 'kind': kind, 'strength': strength, 'needs': list(needs), 'know': [],
            'skip': [list(x) for x in skip], 'say': '', 'at': (a + b) / 2, 'why': 'good', 'secs': secs}


def choice(ids, **more):
    return {'title': 'The bridge', 'story': 'He builds a bridge and it falls twice.', 'scenes': [{'id': f'S{n}', 'why': f'why {n}'} for n in ids], **more}


class TheRoom(unittest.TestCase):
    def test_too_little_room_is_said_before_anything_is_fetched(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
            stream.enough_room(6e9, 9e9, 'D:')
        self.assertIn('12.0 GB', err.getvalue())
        stream.enough_room(6e9, 13e9, 'D:')
        stream.enough_room(None, 1e9, 'D:')             # (the site doesn't say how big it is)

    def test_the_size_of_a_twitch_stream_is_counted_from_its_speed(self):
        class R:
            stdout = 'NA 9247.0 5000\n'
        with mock.patch('editkaro.youtube.run', return_value=R()):
            size, length = stream.link_size('https://www.twitch.tv/videos/1')
        self.assertEqual((round(size / 1e9, 2), length), (5.78, 9247.0))


class TheBreaks(unittest.TestCase):
    def arrays(self):
        n = int(TOTAL * ss.FPS)
        change = np.full(n, 12.0, np.float32)
        change[int(BREAK[0] * ss.FPS):int(BREAK[1] * ss.FPS)] = 0.4
        change[int(1000 * ss.FPS):int(1100 * ss.FPS)] = 0.2      # a pause menu: he sits there and talks
        change[int(BREAK[1] * ss.FPS):int((BREAK[1] + 120) * ss.FPS)] = 1.0       # and a calm scene of the game right after the break
        return {'change': change, 'cam': np.full(n, 2.0, np.float32), 'bright': np.full(n, 90.0, np.float32)}

    def look(self):
        return {'text': [], 'face': [[t, 0.1, 0.1] for t in np.arange(0, TOTAL, 0.5) if not BREAK[0] <= t < BREAK[1]], 'loud': [-20.0] * int(TOTAL),
                'sounds': []}

    def test_a_break_screen_is_found_and_a_pause_menu_is_none(self):
        words = talk(0, BREAK[0]) + talk(BREAK[1], TOTAL)
        got = ss.breaks(self.arrays(), self.look(), words, TOTAL)
        self.assertEqual(len(got), 1)
        self.assertLess(abs(got[0][0] - BREAK[0]) + abs(got[0][1] - BREAK[1]), 15)

    def test_its_words_are_enough_when_the_screen_moves(self):
        arrays, look = self.arrays(), self.look()
        arrays['change'][:] = 9.0
        look['text'] = [[t, {'break': True}] for t in np.arange(BREAK[0], BREAK[1], 4.0)]
        self.assertEqual(len(ss.breaks(arrays, look, talk(0, BREAK[0]), TOTAL)), 1)

    def test_only_a_sound_file(self):
        arrays = {k: np.full(int(TOTAL * ss.FPS), np.nan, np.float32) for k in ('change', 'cam', 'bright')}
        look = {'text': [], 'face': [], 'loud': [-20.0] * 3000 + [-90.0] * 600 + [-20.0] * 2400, 'sounds': []}
        self.assertEqual(ss.breaks(arrays, look, [], TOTAL), [(3000.0, 3600.0)])


class TheMarks(unittest.TestCase):
    def test_they_point_at_what_stands_out_and_not_into_a_break(self):
        n = int(TOTAL)
        arrays = {k: np.full(n * ss.FPS, 2.0, np.float32) for k in ('change', 'cam', 'bright')}
        arrays['cam'][int(500 * ss.FPS)] = 40.0
        loud = [-30.0] * n
        loud[700] = loud[3100] = -10.0
        look = {'loud': loud, 'face': [[800.0, 0.95, 0.0], [800.5, 0.95, 0.0], [801.0, 0.9, 0.0], [900.0, 0.99, 0.0]],
                'sounds': [[600.0, 601.0, 'explosion', 0.9], [605.0, 606.0, 'explosion', 0.9], [1.0, 2.0, 'music', 0.9]],
                'text': [[1000.0, {'fail': 'wasted'}], [1004.0, {'fail': 'wasted'}], [1200.0, {'sub': ['Bring me the bow, brother.']}],
                         [1204.0, {'sub': ['Bring me the bow, brother.']}]]}
        got = ss.marks('.', arrays, look, {'laughter': [[1300.0, 1302.0, 0.8]]}, [BREAK], TOTAL)
        self.assertEqual([(t, what) for t, what in got], [
            (500.0, 'the webcam jumps'), (600.0, 'explosion for 6 s'), (700.0, 'loud +20 dB'), (800.0, 'a big smile 2 s'),
            (1000.0, 'WASTED on the screen'), (1200.0, 'the game says: "Bring me the bow, brother."'), (1300.0, 'laughter 2 s (heard)')])

    def test_how_long_a_stretch_plays(self):
        words = [{'w': 'a', 's': 10.0, 'e': 12.0}, {'w': 'b', 's': 12.5, 'e': 14.0}, {'w': 'c', 's': 40.0, 'e': 42.0}]
        look = {'sounds': [[50.0, 52.0, 'shots', 0.9]], 'text': [], 'face': []}
        self.assertAlmostEqual(ss.plays(0, 60, words, look, 1.5), (14.35 - 9.8) + (42.35 - 39.8) + (53.5 - 49.0), 1)
        self.assertAlmostEqual(ss.plays(0, 60, words, look, 1.5, [(30, 60)]), 14.35 - 9.8, 1)
        w = stream.Whole.__new__(stream.Whole)
        w.words, w.look = words, look
        self.assertAlmostEqual(w.plays(0, 60), stream.CLOSER * ss.plays(0, 60, words, look, 1.5), 0)     # (the cut finds a bit more that happens)
        self.assertLessEqual(w.plays(9.8, 14.35), 14.35 - 9.8)                                          # never longer than the scene


class TheReading(unittest.TestCase):
    def test_a_scene_must_be_in_its_part_and_in_order(self):
        ok = {'from': '10:00', 'to': '12:00', 'what': 'He falls', 'kind': 'fail', 'strength': 4, 'needs': [], 'skip': [['10:30', '10:50', 'walks']]}
        got, wrong = stream.check_scenes({'scenes': [ok, {**ok, 'from': '12:00', 'to': '14:00', 'needs': [1, 'who Ram is'], 'skip': []}]}, 600, 1200)
        self.assertEqual((wrong, got[0]['skip'], got[1]['needs']), ([], [[630.0, 650.0, 'walks']], [1, 'who Ram is']))
        for bad, says in (({'from': '30:00'}, 'not inside'), ({'kind': 'loud'}, 'kind is one of'), ({'strength': 9}, 'strength'), ({'what': ''}, 'what'),
                          ({'needs': [1]}, 'needs'), ({'skip': [['9:00', '9:30', 'x']]}, 'skip')):
            self.assertIn(says, ' '.join(stream.check_scenes({'scenes': [{**ok, **bad}]}, 600, 1200)[1]))
        got, wrong = stream.check_scenes({'scenes': [{**ok, 'check': [['11:00', 'a joke about a religion.']]}]}, 600, 1200)      # EK-041: told, never left out
        self.assertEqual((wrong, got[0]['check']), ([], [[660.0, 'a joke about a religion']]))
        self.assertIn('check', ' '.join(stream.check_scenes({'scenes': [{**ok, 'check': [['15:00', 'x']]}]}, 600, 1200)[1]))
        self.assertIn('before the scene before it', stream.check_scenes({'scenes': [ok, {**ok, 'from': '11:00', 'to': '13:00'}]}, 600, 1200)[1][0])

    def test_an_edge_inside_a_sentence_moves_out_of_it(self):
        lines = [{'s': 100.0, 'e': 104.0}, {'s': 200.0, 'e': 204.0}, {'s': 300.0, 'e': 330.0}]
        self.assertEqual(stream.snapped(102.0, 202.0, lines, 0, 1000), (100.0, 204.0))
        self.assertEqual(stream.snapped(102.0, 305.0, lines, 101.0, 1000), (101.0, 305.0))     # (never before the scene before; a long talk stays)


class TheChoice(unittest.TestCase):
    rows = [scene(1, 100, 200, 3), scene(2, 300, 400, 4, 'story'), scene(3, 500, 600, 5, 'fail', [2]), scene(4, 700, 800, 1, 'nothing'),
            scene(5, 900, 1000, 5, 'win', [3]), scene(6, 1100, 1200, 3)]

    def wrong(self, **more):
        ids = more.pop('ids', [2, 3, 5])
        return ' | '.join(stream.check_choice(choice(ids, **more), self.rows))

    def test_a_good_one(self):
        self.assertEqual(self.wrong(), '')

    def test_the_order_it_happened_in(self):
        self.assertIn('keeps the order', self.wrong(ids=[3, 2, 5]))

    def test_never_a_payoff_without_its_setup(self):
        self.assertIn('S3 needs S2', self.wrong(ids=[3, 5]))
        doc = choice([3, 5])
        doc['scenes'][0]['without'] = {'S2': 'he says it himself'}
        self.assertEqual(stream.check_choice(doc, self.rows), [])

    def test_the_strongest_is_never_dropped_in_silence(self):
        self.assertIn('S5 is one of the strongest', self.wrong(ids=[2, 3]))
        self.assertEqual(self.wrong(ids=[2, 3], left_out=[{'id': 'S5', 'why': 'another game'}]), '')

    def test_nothing_is_nothing(self):
        self.assertIn('nothing happens', self.wrong(ids=[2, 3, 4, 5]))

    def test_the_opening_is_from_the_video_and_really_said(self):
        words = [{'w': w, 's': 510 + k, 'e': 510.9 + k} for k, w in enumerate('pul gir gaya yaar phir se gaya kya'.split())]
        good = {'at': '8:30', 'to': '8:38', 'say': 'pul gir gaya yaar'}
        doc = choice([2, 3, 5], opening=[good])
        self.assertEqual(stream.check_choice(doc, self.rows, words), [])
        for bad, says in (({'at': '1:50', 'to': '1:58'}, 'not inside a scene'), ({'say': 'sona chandi moti'}, 'is not said at'), ({'to': '8:32'}, 's together')):
            self.assertIn(says, ' '.join(stream.check_choice({**doc, 'opening': [{**good, **bad}]}, self.rows, words)))


class AShorterScene(unittest.TestCase):
    """The chooser may end a scene before a private phone call: such an edge never moves outward again."""
    rows = [scene(1, 100, 200, 3), scene(2, 300, 400, 4, 'story'), scene(3, 402, 600, 5, 'fail', [2])]

    class W:
        def plays(self, a, b, skip):
            return round(b - a - sum(y - x for x, y, *_ in skip), 1)

    def shorter(self, **more):
        return stream.shorter(self.W(), {'scenes': [{'id': 'S2', 'why': 'x', **more}]}, self.rows)

    def test_its_end_and_a_middle(self):
        rows, wrong = self.shorter(to='6:20', skip=[['5:30', '5:40', 'the number is read out'], ['6:10', '6:50', 'over the end']])
        self.assertEqual(wrong, [])
        r = rows[1]
        self.assertEqual((r['a'], r['b'], r['hard'], r['secs']), (300, 380, [False, True], 60))
        self.assertEqual([x[:2] for x in r['skip']], [[330, 340], [370, 380]])
        self.assertEqual((rows[0], rows[2]), (self.rows[0], self.rows[2]))

    def test_it_never_gets_longer(self):
        for bad in ({'to': '8:20'}, {'from': '4:00'}, {'from': '6:00', 'to': '5:30'}, {'to': 'later'}):
            self.assertIn('only make it shorter', ' '.join(self.shorter(**bad)[1]), bad)
        self.assertIn('is not [from, to', ' '.join(self.shorter(skip=[['5:40', '5:30', 'x']])[1]))

    def test_no_air_after_a_hard_end(self):
        src = [{'offset': 0.0, 'duration': 1000.0}]
        rows = self.shorter(to='6:39')[0]
        self.assertEqual([(round(a), round(b)) for _, a, b, _ in stream.stretches(rows[1:], [], src)], [(297, 399), (402, 603)])
        self.assertEqual([(round(a), round(b)) for _, a, b, _ in stream.stretches(self.rows[1:], [], src)], [(297, 603)])


class TheLength(unittest.TestCase):
    def rows(self):
        return [scene(1, 0, 100, 2, secs=60), scene(2, 100, 200, 4, 'story', secs=60), scene(3, 200, 300, 5, 'fail', [2], secs=120),
                scene(4, 300, 400, 3, secs=90), scene(5, 400, 500, 5, 'win', secs=120), scene(6, 500, 600, 3, 'funny', [4], secs=60)]

    def test_too_long_the_weakest_leave_never_a_setup_or_the_end(self):
        take, length = stream.fit(self.rows(), [1, 2, 3, 4, 5], [], 300)
        self.assertEqual((take, length), ({2, 3, 5}, 300))

    def test_too_short_the_next_best_comes_with_what_it_needs(self):
        take, length = stream.fit(self.rows(), [2, 3, 5], [6, 1], 450)
        self.assertEqual((take, length), ({2, 3, 4, 5, 6}, 450))

    def test_what_must_stay_stays(self):
        self.assertIn(1, stream.fit(self.rows(), [1, 2, 3, 4, 5], [], 300, must=[1])[0])

    def test_how_long_he_waits_is_said_first(self):
        for on, length, want in (('cuda', 9247.0, '90 minutes to 2 hours'), ('cuda', 3600.0, '40 to 50 minutes'), ('cpu', 9247.0, '4 to 10.5 hours')):
            with mock.patch('editkaro.gpu.pick_device', return_value=on):
                with mock.patch('editkaro.quickwords.wanted', lambda *a: False):
                    line = stream.wait_line(length)
                self.assertIn(want, line, line)

    def test_the_opening_counts(self):
        op = [{'at': '0:10', 'to': '0:14', 'say': 'a'}, {'at': '1:00', 'to': '1:05.5', 'say': 'b'}]
        self.assertEqual((stream.front(op), stream.front([])), (4 + 5.5 + stream.BEEP_S, 0.0))
        rows = self.rows()
        plain, with_it = (stream.fit(rows, [2, 3, 5], [6, 1], 450, before=x)[1] for x in (0.0, 30.0))
        self.assertLessEqual(with_it, 450 * stream.OVER)
        self.assertEqual(stream.fit(rows, [2, 3, 5], [], 300, before=20.0), ({2, 3, 5}, 320.0))
        self.assertEqual(plain, 450)

    def test_more_and_less_than_he_asked_for_is_said(self):
        rows = self.rows()

        def says(ids, spare, target):
            class W:
                project = {}
            doc = stream.make(W, rows, choice(ids, spare=[f'S{n}' for n in spare]), target)
            return ' '.join(stream.owner_lines(doc, 6000))
        self.assertIn('There are 7:30 good minutes in this stream; you asked for 5:00', says([1, 2, 3, 4, 5], [6], 300))
        self.assertIn('Only 5:00 is good enough', says([2, 3, 5], [], 900))
        self.assertNotIn('good minutes', says([2, 3, 5], [], 300))

    def test_between_two_lengths_the_scenes_decide(self):
        """EK-040: "maybe some stream is short, so you make 10 minutes ... if it demands more, cover it in 15"."""
        self.assertEqual([stream.span_of(x) for x in ('10-15', '10 to 15 min', '12', '15-10', 'long')], [(600.0, 900.0), (600.0, 900.0), (720.0, 720.0), None, None])
        rows = self.rows()

        class W:
            project = {}
        for ids, most in (([1, 2, 3, 4, 5, 6], 420), ([2, 3, 5], 420)):
            doc = stream.make(W, rows, choice(ids), 240, (240.0, 420.0))
            self.assertLessEqual(stream.length_of(doc), most)              # (never over the longer one)
            self.assertGreaterEqual(stream.length_of(doc), 240 * stream.UNDER)
        self.assertIn('you asked for 4:00 to 7:00', ' '.join(stream.owner_lines(doc, 6000)))
        doc['target'] = 330.0
        self.assertEqual(stream.video_name(Path('ramayan-live'), doc), 'ramayan-live-4-7min')


class TheVideo(unittest.TestCase):
    """From the stream's project to the video's own."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = self.tmp / 'lanka-stream'
        self.words = talk(0, BREAK[0]) + talk(BREAK[1], TOTAL)
        self.project = {'name': 'lanka-stream', 'title': 'stream', 'duration': TOTAL, 'fps': '60/1', 'width': 1920, 'height': 1080, 'language': 'hinglish',
                        'genre': 'gaming', 'gaming': True, 'webcam': {'x': 1580, 'y': 380, 'w': 326, 'h': 326, 'shape': 'circle'}, 'stream_whole': {'to': '10'},
                        'sources': [{'path': str(self.tmp / 'whole.mp4'), 'name': 'whole.mp4', 'duration': TOTAL, 'offset': 0.0, 'fps': '60/1', 'width': 1920,
                                     'height': 1080, 'stream_s': TOTAL}]}
        self.p.mkdir()
        save_json(self.p / 'project.json', self.project)
        write_transcript(self.p, self.words, self.project)
        with sf.SoundFile(str(self.p / 'audio16k.wav'), 'w', samplerate=SR, channels=1, subtype='PCM_16') as f:
            for s in range(int(TOTAL)):                 # (every second its own loudness: a cut from the wrong place shows)
                f.write(np.full(SR, s, np.int16))
        save_json(self.p / 'sounds.json', {'v': 1, 'model': 'x', 'laughter': [[1010.0, 1012.0, 0.9], [2000.0, 2001.0, 0.9]]})
        rows = [scene(1, 100, 200, secs=40), scene(2, 1000, 1200, 4, secs=90, skip=[(1050, 1100, 'swims')]), scene(3, 1201, 1300, secs=40), scene(4, 4000, 4100, 5, 'win', secs=45)]
        self.doc = {**stream.make(None, rows, choice([1, 2, 3, 4], opening=[{'id': 'S4', 'at': '1:06:40', 'to': '1:06:43', 'say': 'ab hum dekhte hain'}]), 215), 'sig': 'x'}
        save_json(stream.path_of(self.p), self.doc)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_his_yes_makes_a_project_of_the_same_file(self):
        dst, said = quiet(stream.approve, self.p, 'haan')
        pj = load_json(dst / 'project.json')
        self.assertEqual(dst.name, 'lanka-stream-3min35')
        self.assertEqual([(s['path'], s['name']) for s in pj['sources']], [(str(self.tmp / 'whole.mp4'), 'whole.mp4')] * 3)    # (2 and 3 are one stretch)
        self.assertEqual((pj['genre'], pj['webcam']), ('gaming', self.project['webcam']))
        self.assertEqual((pj['title'], pj['video_name']), ('The bridge', 'The bridge'))         # its own name in DaVinci Resolve, not the stream's
        self.assertAlmostEqual(sum(s['duration'] for s in pj['sources']), pj['duration'], 2)
        a, b = pj['sources'][0]['in'], pj['sources'][0]['in'] + pj['sources'][0]['duration']
        self.assertTrue(97 <= a <= 100 and 200 <= b <= 203, (a, b))
        # every word is said at the right second of the file, and the sound is the stream's own there
        from editkaro.common import own_time, own_where
        words = load_json(dst / 'transcript' / 'words.json')
        wav, _ = sf.read(str(dst / 'audio16k.wav'), dtype='int16')
        there = {(w['w'], w['s']) for w in self.words}
        self.assertTrue(words)
        for w in words[::7]:
            own = own_time(pj['sources'], w['s'])[1]
            self.assertIn((w['w'], round(own, 2)), there)
            self.assertLessEqual(abs(int(wav[int(w['s'] * SR) + 5]) - int(own)), 1)
        self.assertIn('in your 1:40:00 stream', own_where(pj['sources'], words[0]['s']))
        self.assertEqual(len(load_json(dst / 'sounds.json')['laughter']), 1)
        self.assertEqual([m[2] for m in pj['stream']['middles']], ['swims'])
        x, y, _ = pj['stream']['middles'][0]
        self.assertEqual((round(own_time(pj['sources'], x)[1]), round(own_time(pj['sources'], y)[1])), (1050, 1100))
        # the opening with its line's number, ready for cut.json
        op = json.loads(re.search(r'"opening": (\{.*\})', said).group(1))
        self.assertEqual((op['kind'], op['parts'][0]['say'].split()[:3]), ('cold_open', ['ab', 'hum', 'dekhte']))

    def test_what_he_should_look_at_goes_along(self):
        next(r for r in self.doc['rows'] if r['n'] == 4)['check'] = [[4050.0, 'a joke about a religion']]
        save_json(stream.path_of(self.p), self.doc)
        self.assertIn('4: a joke about a religion (1:07:30)', '\n'.join(stream.owner_lines(self.doc, TOTAL)))
        self.assertIn('a joke about a religion', stream.write_page(self.p, self.doc, TOTAL).read_text(encoding='utf-8'))
        pj = load_json(quiet(stream.approve, self.p)[0] / 'project.json')
        from editkaro.common import own_time
        checks = [r.get('check') for r in pj['stream']['scenes']]
        self.assertEqual([c for c in checks if c], [checks[-1]])
        self.assertAlmostEqual(own_time(pj['sources'], checks[-1][0][0])[1], 4050.0, 1)

    def test_no_word_of_the_next_scene_comes_in(self):
        a, b = stream.around(100.0, 200.0, [{'s': 98.0, 'e': 99.5}, {'s': 100.0, 'e': 101.0}, {'s': 201.0, 'e': 202.0}])
        self.assertEqual((round(a, 2), round(b, 2)), (99.6, 200.9))

    def test_where_the_story_jumps(self):
        src = [{'path': 'x.mp4', 'in': a, 'offset': o, 'duration': 100.0, 'file_duration': TOTAL} for a, o in ((100.0, 0.0), (230.0, 100.0), (1000.0, 200.0))]
        project = {'sources': src, 'stream': {'scenes': [{'range': [o + 0.2, o + 99.8], 'what': w} for o, w in ((0.0, 'the plan'), (100.0, 'the walk'), (200.0, 'the bridge falls'))]}}
        clip = lambda a, b, at: {'rec_range': [a, b], 'rec_in': at}
        tl = {'tracks': {'V1': [clip(0.0, 60.0, 0.0), clip(100.0, 140.0, 60.0), clip(210.0, 250.0, 100.0)]}}
        self.assertEqual(stream.jumps(project, tl), [(100.0, 670, 'the bridge falls')])                 # (30 s gone between the first two: no card)
        self.assertIn('1:40.0, 11:10 later: "the bridge falls"', stream.jump_line(project, tl)[0])
        self.assertEqual(stream.jump_line({'sources': src}, tl), [])                                    # a normal gaming video

    def test_a_middle_never_cuts_a_line_in_two(self):       # "Now get your ..." and gone (the critic heard it in his first video)
        lines = [{'s': 10.0, 'e': 12.0}, {'s': 20.0, 'e': 23.0}]
        self.assertEqual(stream.whole_lines(11.5, 20.5, lines), (12.05, 19.95))         # most of both is outside: they stay whole
        self.assertEqual(stream.whole_lines(10.2, 22.8, lines), (9.95, 23.05))          # most of both is inside: they go whole
        self.assertEqual(stream.whole_lines(12.5, 19.0, lines), (12.5, 19.0))

    def test_undo_keeps_the_project_aside(self):
        dst, _ = quiet(stream.approve, self.p)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            quiet(stream.approve, self.p)
        quiet(stream.undo, self.p)
        self.assertFalse(dst.exists())
        self.assertEqual(len(list(self.tmp.glob('lanka-stream-3min35-before-*'))), 1)
        self.assertNotIn('approved', load_json(stream.path_of(self.p)))
        self.assertTrue(quiet(stream.approve, self.p)[0].exists())

    def test_the_page_and_his_ticks(self):
        f = stream.write_page(self.p, self.doc, TOTAL)
        page = f.read_text(encoding='utf-8')
        self.assertEqual(page.count('type="checkbox"'), 4)
        self.assertIn('Make this video', page)
        self.assertNotIn('Make it this short', page)
        board = stream.board_of(self.p, port=1)
        board.save({'approve': True, 'general': 'without the walk', 'replies': [{'n': 2, 'reply': 'take'}, {'n': 1, 'reply': 'keep'}]})
        self.assertEqual([r['n'] for r in load_json(stream.path_of(self.p))['rows'] if r['take']], [2])
        self.assertIn('without the walk', stream.answers_text(self.p))

    def test_what_the_helpers_read(self):
        look = {'text': [], 'face': [], 'loud': [-30.0] * int(TOTAL), 'sounds': [[700.0, 702.0, 'explosion', 0.9]]}
        flat = {k: np.full(int(TOTAL * ss.FPS), np.nan, np.float32) for k in ('change', 'cam', 'bright')}
        look['loud'][int(BREAK[0]):int(BREAK[1])] = [-90.0] * 600
        with mock.patch.object(ss, 'scan', return_value=flat), mock.patch.object(ss, 'looks', return_value=look), mock.patch.object(ss, 'seen', return_value=False):
            _, said = quiet(stream.step, self.p)
            parts = load_json(self.p / 'stream' / 'parts.json')
            self.assertEqual([(p['a'], p['b']) for p in parts][0][0], 0.0)
            self.assertTrue(all(1000 <= p['b'] - p['a'] <= 1800 for p in parts), parts)
            self.assertFalse(any(p['a'] < BREAK[1] - 5 and p['b'] > BREAK[0] + 5 for p in parts), parts)       # (no part goes over the break)
            text = (self.p / 'stream' / 'read-01.txt').read_text(encoding='utf-8')
            self.assertIn('[11:40 explosion]', text)
            self.assertIn('1 break screen(s) left out: 50:00-1:00:00', text)
            # their scenes, then the choice, then the list
            for p in parts:
                a, m = p['a'], (p['a'] + p['b']) / 2
                save_json(self.p / 'stream' / f"{p['name']}.json", {'scenes': [
                    {'from': a, 'to': a + 300, 'what': 'Ram draws a plan', 'kind': 'story', 'strength': 3},
                    {'from': a + 300, 'to': m, 'what': 'nothing', 'kind': 'nothing', 'strength': 1},
                    {'from': m, 'to': m + 200, 'what': 'The bridge falls', 'kind': 'fail', 'strength': 4, 'needs': [1]}]})
            _, said = quiet(stream.step, self.p)
            self.assertIn('choose-input.txt', said)
            self.assertIn('Needs: S1.', (self.p / 'stream' / 'choose-input.txt').read_text(encoding='utf-8'))
            save_json(self.p / 'stream' / 'choice.json', choice([1, 3, 4, 6], spare=['S7', 'S9']))
            (_, doc), said = quiet(stream.step, self.p)
            self.assertIn('Nothing is cut until you say yes', said)
            self.assertEqual({r['n'] for r in doc['rows'] if r['take']} >= {1, 3, 4, 6}, True)
            save_json(self.p / 'stream' / 'choice.json', choice([3, 4]))
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                quiet(stream.step, self.p)


class TheTightCut(unittest.TestCase):
    """The gaps of a video made from a stream go; a normal gaming video is cut as before."""

    def scan(self, seconds=60.0, fight=()):
        n = int(seconds * 4)
        return {'fps': 4.0, 'change': [9.0] * n, 'dark': [90.0] * n, 'cam': None, 'loud': [-30.0] * n, 'sounds': [],
                'shows': [[t, {'fight': 0.6} if any(a <= t <= b for a, b in fight) else {}, {}] for t in np.arange(1.0, seconds, 2.0)]}

    words = [{'w': 'a', 's': 5.0, 'e': 7.0}, {'w': 'b', 's': 11.0, 'e': 13.0}, {'w': 'c', 's': 13.8, 'e': 15.0}, {'w': 'd', 's': 50.0, 'e': 52.0}]

    def test_short_gaps_go_and_long_ones_are_listed(self):
        scan = self.scan()
        qs = gamecut.stretches(scan, self.words, 60.0, quiet_s=8.0, tight=True)
        self.assertEqual([q['kind'] for q in qs], ['quiet'])
        self.assertTrue(q_in(qs[0]['range'], 15, 50) and qs[0]['range'][1] - qs[0]['range'][0] > 30)
        gaps = gamecut.tight_gaps(scan, self.words, 60.0, (), [q['whole'] for q in qs])
        self.assertTrue(any(7 < a < b < 11 and b - a > 2.5 for a, b in gaps), gaps)
        self.assertFalse(any(a < 13.8 and b > 13.0 for a, b in gaps))        # a breath between two words stays
        for a, b in gaps:
            self.assertFalse(any(w['s'] < b and w['e'] > a for w in self.words))

    def test_a_fight_stays(self):
        scan = self.scan(fight=[(20, 40)])
        gaps = gamecut.tight_gaps(scan, self.words, 60.0)
        self.assertFalse(any(a < 40 and b > 20 for a, b in gaps), gaps)

    def test_a_middle_the_helper_named_is_on_the_list(self):
        qs = gamecut.stretches(self.scan(), self.words, 60.0, tight=True, middles=[[10.5, 15.5, 'talks about the weather']])
        self.assertEqual([(q['kind'], q.get('what')) for q in qs if q['kind'] == 'middle'], [('middle', 'talks about the weather')])
        self.assertEqual(len(gamecut.removals({'game': {'list': qs}}, {})), len(qs))
        for r in gamecut.removals({'game': {'list': qs}}, {}):      # the words in it go with his yes to the list; a silent stretch may hold none
            self.assertEqual(bool(r['said_once_ok'] and r.get('edge_ok')), r['kind'] == 'middle')

    def test_which_pace(self):
        s = {'stream': {'from': 'x'}}
        self.assertEqual([gamecut.pace(p, c) for p, c in ((s, {}), ({}, {}), (s, {'gaming_pace': 'calm'}), ({}, {'gaming_pace': 'tight'}))],
                         ['tight', 'calm', 'calm', 'tight'])

    def test_a_normal_gaming_video_is_as_before(self):
        qs = gamecut.stretches(self.scan(), self.words, 60.0)
        self.assertEqual(len(qs), 1)
        self.assertAlmostEqual(qs[0]['whole'][0], 15.6, 1)
        self.assertAlmostEqual(qs[0]['whole'][1], 49.65, 1)
        self.assertAlmostEqual(qs[0]['range'][0] - qs[0]['whole'][0], gamecut.STAY[0], 1)
        self.assertEqual(gamecut.pauses({'game': {'list': []}}), [])


def q_in(r, a, b):
    return a <= r[0] < r[1] <= b


if __name__ == '__main__':
    unittest.main()
