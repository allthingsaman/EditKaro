"""EK-052: the opening of a stream's video shows the event itself, with his reaction. A made-up game about Lanka: a bridge breaks at one
second, he talks about it at another. No model, no video: made-up measurements.

    python run.py test -k Opening
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import cut as cutlib  # noqa: E402
from editkaro import gamescan, opening, storyboard, stream, timeline as tlm  # noqa: E402
from editkaro.common import load_json, save_json, settings  # noqa: E402
from tests.test_gaming_cut import build, project  # noqa: E402
from tests.test_stream import choice, scene  # noqa: E402

R = opening.R
TOTAL = 400.0


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        got = fn(*a, **k)
    return got, out.getvalue()


def said(text, at, step=0.4):
    return [{'w': w, 's': round(at + i * step, 2), 'e': round(at + i * step + 0.3, 2), 'p': 0.9, 'part': 0} for i, w in enumerate(text.split())]


def seen(falls=(130.0,), total=TOTAL, answers=True):
    """What was measured: a calm game; at each of `falls` something breaks (the picture moves, a crash), and he throws his head back a second later."""
    n = int(total * R)
    g = {'change': np.full(n, 6.0), 'cam': np.full(n, 2.0), 'loud': np.full(n, -35.0), 'face': np.zeros(n), 'sounds': [], 'fails': []}
    g['change'][::7] = 7.0
    for t in falls:
        i = int(t * R)
        g['change'][i:i + 10], g['loud'][i:i + 6] = 40.0, -12.0
        g['sounds'].append([t, t + 1.0, 'crash', 0.9])
        if answers:
            g['cam'][i + 4:i + 14] = 25.0
            g['face'][i + 6:i + 16] = 0.95
    return g


class OpeningMoments(unittest.TestCase):
    def test_what_happens_is_found_and_what_he_says_loudly_is_not(self):
        g = seen()
        g['loud'][int(60 * R):int(64 * R)] = -8.0                     # he shouts, and nothing happens
        sig = opening.signals(g, said('yaar yaar yaar yaar yaar yaar yaar yaar yaar', 60.0))
        self.assertEqual([round(m['t'] / 10) for m in opening.moments(sig, 0, TOTAL)], [13])
        m = opening.moments(sig, 100, 200)[0]
        self.assertLess(abs(m['t'] - 130.0), 1.6)
        self.assertGreater(min(m['game'], m['him']), 0.7)
        self.assertIn('he reacts', opening.reason(m))

    def test_the_readers_best_seconds_come_first(self):
        sig = opening.signals(seen([130.0, 160.0]))
        self.assertLess(abs(opening.moments(sig, 100, 200, [(155, 170, 'the second pillar')])[0]['t'] - 160.0), 1.6)

    def test_what_is_cut_out_is_no_moment(self):
        sig = opening.signals(seen([130.0, 160.0]))
        got = opening.moments(sig, 100, 200, skip=[(125, 140, 'he sorts his bag')])
        self.assertEqual([round(m['t'] / 10) for m in got], [16])

    def test_a_whole_stream_and_a_video_are_measured_alike(self):
        n = int(TOTAL * R)
        look = {'loud': [-30.0] * int(TOTAL), 'face': [[10.0, 0.2, 0.9]], 'sounds': [[5.0, 6.0, 'crash', 1.0]], 'text': [[20.0, {'fail': 'wasted'}], [24.0, {}]]}
        g = opening.of_stream({'change': np.zeros(n), 'cam': np.zeros(n)}, look)
        self.assertEqual((len(g['loud']), g['fails'], g['face'][int(10 * R)]), (n, [20.0], 0.9))
        for m in opening.moments(opening.signals(g), 0, TOTAL):
            self.assertIn(round(m['t']) // 5, (0, 1, 3, 4))


class OpeningPlace(unittest.TestCase):
    """A part chosen by a line is moved to what the line is about; one in which nothing can be seen goes back."""
    words = said('are pul dekho yaar kitna', 118.0) + said('gir gaya pul gir gaya', 132.0) + said('kya bolte ho dosto', 220.0)
    rows = [scene(1, 100, 170, 4, 'fail', what='You cross the bridge and it breaks'), scene(2, 200, 260, 4, what='You talk about the monkeys')]

    def placed(self, *parts, rows=None, g=None):
        return opening.placed(opening.signals(g or seen(), self.words), list(parts), rows or self.rows, self.words)

    def test_a_line_about_it_becomes_the_moment_itself(self):
        out, bad, told = self.placed({'id': 'S1', 'at': '1:58', 'to': '2:00', 'say': 'are pul dekho yaar'})
        self.assertEqual(bad, [])
        a, b = (stream.seconds_of(out[0][k]) for k in ('at', 'to'))
        self.assertTrue(126.5 <= a <= 129.8 and 132.5 <= b <= 139.0, (a, b))                 # before it breaks, until he has answered
        self.assertFalse(any(w['s'] + 0.05 < x < w['e'] - 0.05 for w in self.words for x in (a, b)))        # no word cut in two
        self.assertIn('it said 1:58 to 2:00', told[0])

    def test_one_that_shows_it_stays(self):
        part = {'id': 'S1', 'at': '2:08', 'to': '2:16', 'seen': 'the bridge breaks', 'say': ''}
        out, bad, told = self.placed(part)
        self.assertEqual((out, bad, told), ([part], [], []))

    def test_its_end_waits_for_his_reaction(self):
        out, _, told = self.placed({'id': 'S1', 'at': '2:08', 'to': '2:11', 'seen': 'the bridge breaks'})
        self.assertEqual(out[0]['at'], '2:08')
        self.assertGreater(stream.seconds_of(out[0]['to']), 133.0)
        self.assertIn('his reaction', told[0])

    def test_a_still_picture_is_refused_and_another_one_named(self):
        _, bad, _ = self.placed({'id': 'S2', 'at': '3:40', 'to': '3:43', 'say': 'kya bolte ho dosto'})
        self.assertEqual(len(bad), 1)
        self.assertIn('nothing happens in the picture at 3:40', bad[0])
        self.assertIn('S1 at 2:', bad[0])

    def test_what_the_reader_saw_is_no_still_picture(self):
        rows = [self.rows[0], {**self.rows[1], 'show': [[218, 230, 'the giant falls without a sound']]}]
        out, bad, _ = self.placed({'id': 'S2', 'at': '3:40', 'to': '3:44', 'seen': 'the giant falls'}, rows=rows)
        self.assertEqual((bad, out[0]['at']), ([], '3:40'))

    def test_a_game_code_cannot_read_decides_nothing(self):
        out, bad, told = self.placed({'id': 'S2', 'at': '3:40', 'to': '3:43', 'say': 'kya bolte ho dosto'}, g=seen([]))
        self.assertEqual((bad, told, out[0]['at']), ([], [], '3:40'))

    def test_the_choice_says_what_is_seen(self):
        doc = choice([1, 2], opening=[{'at': '2:08', 'to': '2:16', 'seen': 'the bridge breaks'}])
        self.assertEqual(stream.check_choice(doc, self.rows, self.words, seen=True), [])
        doc['opening'][0].pop('seen')
        self.assertIn('needs "seen"', ' '.join(stream.check_choice(doc, self.rows, self.words, seen=True)))
        doc['opening'][0].update(seen='x', say='sona chandi moti')                   # words that are named are really said, as before
        self.assertIn('is not said at', ' '.join(stream.check_choice(doc, self.rows, self.words, seen=True)))

    def test_the_helper_who_chooses_is_told_where_something_happens(self):
        class W:
            pdir, project, arrays, look, words, breaks, total = Path('.'), {'stream_whole': {}, 'sources': [{'width': 1920}]}, {}, {}, self.words, [], TOTAL
        W.sig = opening.signals(seen(), self.words)
        with mock.patch.object(stream, 'load_json', return_value=[]):
            lines = '\n'.join(stream.scene_lines(W, self.rows))
            self.assertRegex(lines, r'S1 .*BEST TO SEE: 2:\d\d \(something happens in the game and he reacts\)')
            self.assertNotIn('BEST TO SEE', next(ln for ln in lines.splitlines() if ln.startswith('S2 ')))
            with mock.patch.object(opening, 'settings', return_value={'stream_teaser': 'words'}):
                self.assertNotIn('BEST TO SEE', '\n'.join(stream.scene_lines(W, self.rows)))


class OpeningOfAVideo(unittest.TestCase):
    """`stream <video> --opening`: the parts of cut.json against what was measured in the video, then a fresh pair of eyes."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.p = self.tmp / 'lanka-10min'
        self.words = OpeningPlace.words
        self.project = {**project(TOTAL), 'name': 'lanka-10min', 'created': '2027-01-02T10:00:00',
                        'stream': {'from': 'lanka', 'to': 600, 'scenes': [{'n': 1, 'what': 'You cross the bridge and it breaks', 'kind': 'fail', 'strength': 4, 'needs': [], 'range': [100, 170]},
                                                                          {'n': 2, 'what': 'You talk about the monkeys', 'kind': 'talk', 'strength': 3, 'needs': [], 'range': [200, 260]}]}}
        save_json(self.p / 'project.json', self.project)
        save_json(self.p / 'transcript' / 'words.json', self.words)
        save_json(self.p / 'transcript' / 'sentences.json', [{'n': 1, 's': 118.0, 'e': 119.9}, {'n': 2, 's': 132.0, 'e': 133.9}, {'n': 3, 's': 220.0, 'e': 221.5}])
        g, key = seen(), gamescan.key_of(self.project, self.project['webcam'])
        save_json(self.p / 'game' / 'scan.json', {'key': key, 'fps': 4.0, 'change': list(g['change']), 'cam': list(g['cam']), 'loud': list(g['loud']), 'sounds': g['sounds'], 'shows': []})
        save_json(self.p / 'game' / 'face.json', {'key': key, 'fps': 8.0, 'samples': [{'t': i / R, 'ex': {'happiness': float(v), 'surprise': 0.0}} for i, v in enumerate(g['face'])]})
        self.cut([[118.0, 119.6], [220.0, 221.6]])

    def cut(self, ranges, **more):
        save_json(self.p / 'cut.json', {'decisions': [], 'opening': {'kind': 'cold_open', 'parts': [{'from': 'L1', 'to': 'L1', 'range': r, 'say': 'x', **more} for r in ranges]}})

    def look(self, move=None):
        with mock.patch.object(opening, 'frames_of', lambda p, j, times, w=300: [np.zeros((168, 300, 3), np.uint8)] * len(times)):
            return quiet(opening.report, self.p, move)[1]

    def parts(self):
        return load_json(self.p / 'cut.json')['opening']['parts']

    def answer(self, *happens):
        save_json(self.p / 'opening' / 'look.json', {'parts': [{'part': k, 'see': 'a bridge', 'happens': h, 'stay': True, 'why': 'x'} for k, h in enumerate(happens, 1)]})

    def test_every_part_is_judged_and_moved_when_asked(self):
        text = self.look()
        self.assertEqual(text.count('PROBLEM'), 2)
        self.assertIn('--opening --move 1 ', text)
        text = self.look('1,2=out')
        self.assertEqual(len(self.parts()), 1)
        p = self.parts()[0]
        self.assertTrue(126 <= p['range'][0] <= 130 <= 132.5 <= p['range'][1] <= 139, p)
        self.assertEqual((p['seen'], p['was'][:2]), ('You cross the bridge and it breaks', [118.0, 119.6]))
        self.assertIn('gir gaya', p['say'])
        self.assertIn('look-input.txt', text)

    def test_onto_a_second_of_his_own(self):
        self.look('2=130.5')
        self.assertTrue(self.parts()[1]['range'][0] < 130.5 < self.parts()[1]['range'][1])
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.look('7')

    def test_the_eyes_get_pictures_and_nothing_else(self):
        self.cut([[127.0, 136.0]], seen='the bridge breaks', reaction='you hold your head')
        self.look()
        text = (self.p / 'opening' / 'look-input.txt').read_text(encoding='utf-8')
        for word in ('bridge', 'pul', 'gir', 'head', 'monkeys', 'Lanka', 'react', 'happens'):
            self.assertNotIn(word, text.replace('lanka-10min', ''))
        self.assertIn('part 1: ', text)
        self.assertTrue((self.p / 'opening' / 'part-1.jpg').is_file())
        with mock.patch.object(opening, 'thrifty', return_value=False):                      # (as EK-052 made it)
            self.look()
            self.assertIn('one row a part, 6 pictures of it', (self.p / 'opening' / 'look-input.txt').read_text(encoding='utf-8'))
            self.assertTrue((self.p / 'opening' / 'sheet.jpg').is_file())

    def test_a_part_that_only_shows_talk_goes_back_once(self):
        self.cut([[127.0, 136.0]], seen='the bridge breaks')
        self.assertTrue(opening.waits(self.p))
        self.look()
        self.answer(False)
        self.assertIn('Take another moment for it once', self.look())
        self.assertTrue(opening.waits(self.p))
        self.cut([[127.5, 136.0]], seen='the bridge breaks')
        self.look()
        self.answer(False)
        self.assertIn('Another moment for them', self.look())                                # (its only part: an opening of nothing is none)
        self.assertEqual(len(self.parts()), 1)
        self.assertFalse(opening.waits(self.p))

    def test_a_good_one_is_done(self):
        self.cut([[127.0, 136.0]], seen='the bridge breaks')
        self.look()
        self.answer(True)
        self.assertIn('plays 9.0 s in 1 part(s), every second of it was looked at', self.look())
        self.assertFalse(opening.waits(self.p))
        self.assertIn('looked at already', self.look())

    def test_a_video_finished_before_the_look_was_there_is_finished(self):
        """EK-055: seven finished videos were called not ready for a check that came after them."""
        ask = lambda made: save_json(self.p / 'project.json', {**self.project, 'created': made})
        ask('2026-12-27T10:00:00')
        self.assertFalse(opening.waits(self.p))
        ask('2027-01-02T10:00:00')
        self.assertTrue(opening.waits(self.p))
        ask('2026-12-27T10:00:00')
        self.cut([[127.0, 131.0]], seen='the bridge breaks')
        self.look()                                          # (somebody began to look at it: then it is looked at to its end)
        self.assertTrue(opening.waits(self.p))

    def test_the_way_back_and_other_videos(self):
        with mock.patch.object(opening, 'settings', return_value={'stream_teaser': 'words'}):
            self.assertIn('as before', self.look())
            self.assertEqual(opening.after_cut(self.p, self.project), [])
        self.assertFalse(opening.on({'name': 'a film review'}))
        self.assertEqual(opening.after_cut(self.p, {k: v for k, v in self.project.items() if k != 'stream'}), [])
        self.assertIn('nothing happens in the picture (1, 2)', ' '.join(opening.after_cut(self.p, self.project)))


class EverySecondEarnsIt(OpeningOfAVideo):
    """The owner, 31 Dec 2026: no length in numbers; every second earns its place, by a movement or by a line."""
    for name in [n for n in dir(OpeningOfAVideo) if n.startswith('test_')]:
        locals()[name] = None                               # (they ran already)
    del name

    def named(self, *parts):
        """The helper's answer: (happens, [seconds that don't earn it]) a part; then the command again."""
        save_json(self.p / 'opening' / 'look.json', {'parts': [{'part': k, 'see': 'a bridge', 'happens': h, 'stay': True, 'why': 'x', 'out': out} for k, (h, out) in enumerate(parts, 1)]})
        return self.look()

    def ranges(self):
        return [tuple(p['range']) for p in self.parts()]

    def test_the_seconds_that_show_nothing_go(self):
        self.cut([[126.0, 136.0], [128.0, 131.0]], seen='the bridge breaks')
        self.look()
        text = self.named((True, [[0.0, 2.0, 'he only walks'], [8.5, 9.5, 'only dust']]), (True, []))
        self.assertEqual(self.ranges(), [(128.0, 134.5), (128.0, 131.0)])                    # (the last picture named is the last one there is: to the end)
        self.assertIn('part 1: 10.0 s -> 6.5 s, without 0.0-2.0 he only walks; 8.5-9.5 only dust', text)
        self.assertIn('the opening plays 9.5 s in 2 part(s); written into cut.json', text)
        self.assertNotIn('PROBLEM', text)
        self.assertFalse(opening.waits(self.p))                                              # (looked at once: what is left was seen)
        self.assertEqual(self.parts()[0]['was'][:2], [126.0, 136.0])
        text = self.look()
        self.assertIn('looked at already', text)
        self.assertIn('without 0.0-2.0', text)
        self.assertNotIn('PROBLEM', text)

    def test_a_hole_in_the_middle_makes_two(self):
        self.cut([[126.0, 131.9]], seen='the bridge breaks')
        self.look()
        self.assertIn('in 2 pieces', self.named((True, [[2.0, 4.0, 'the same stones again']])))
        self.assertEqual(self.ranges(), [(126.0, 128.0), (130.0, 131.9)])

    def test_never_into_a_word_or_a_line_that_is_being_said(self):
        words = said('are pul gir gaya yaar', 10.0)                                          # 10.0 to 11.9
        self.assertEqual(opening.trimmed(8.0, 16.0, [[2.5, 8.0]], words), [(8.0, 12.0)])     # (it began: it is said to its end)
        self.assertEqual(opening.trimmed(8.0, 16.0, [[0.0, 3.0]], words), [(9.9, 16.0)])
        long = said('are pul gir gaya yaar aur bandar bhi gir gaye saare', 10.0)             # (too long to wait for: at least the word)
        self.assertEqual(opening.trimmed(8.0, 16.0, [[2.5, 8.0]], long), [(8.0, 10.75)])
        self.assertEqual(opening.trimmed(8.0, 16.0, [[2.5, 8.0]], words, his=lambda text, t: 'pul' not in text), [(8.0, 10.75)])     # (somebody in the game says it)
        close = [{**w, 'e': round(w['s'] + 0.4, 2)} for w in long]                           # (no gap between the words: the next one is not eaten too)
        self.assertEqual(opening.trimmed(8.0, 16.0, [[2.5, 8.0]], close), [(8.0, 10.8)])
        self.assertEqual(opening.trimmed(8.0, 16.0, [[0.0, 4.9]], close), [(12.8, 16.0)])
        self.assertEqual(opening.trimmed(8.0, 16.0, [[0.1, 0.3], [3.0, 3.6]], ()), [(8.0, 16.0)])      # (not worth a cut)
        self.assertEqual(opening.trimmed(8.0, 16.0, [[0.0, 8.0]], ()), [])

    def test_a_line_is_good_over_a_plain_picture(self):
        self.cut([[117.0, 124.0]], line=True)
        text = self.look()
        self.assertIn('it is there for its line', text)
        self.assertNotIn('PROBLEM', text)
        text = self.named((False, [[0.0, 7.0, 'only a road']]))
        self.assertIn('it is there for its line: it stays', text)
        self.assertEqual(self.ranges(), [(117.85, 120.15)])                                  # (his words, and nothing around them)
        self.assertEqual(self.parts()[0]['say'], 'are pul dekho yaar kitna')

    def test_an_aside_keeps_no_empty_second(self):
        """EK-055: "bhai kya hai?" after the line kept two seconds of an empty road in an opening."""
        words, part = said('are pul gir gaya', 10.0) + said('bhai kya hai', 13.0), (10.0, 15.0, [[2.6, 5.0]])
        cut = lambda *a, **k: opening.trimmed(*part, *a, **k)
        self.assertEqual(cut(words, True), [(10.0, 14.35)])                                  # (as before)
        self.assertEqual(cut(words, True, written=''), [(10.0, 12.6)])
        self.assertEqual(cut(words, True, written='Arre, pul gir gaya!'), [(10.0, 12.6)])
        self.assertEqual(cut(words, True, written='Arre! Bhai, kya hai?'), [(10.0, 14.35)])  # (it is what he reads there)
        self.assertEqual(cut(words[4:], True, written=''), [(10.0, 14.35)])                  # (nothing else is said: it is the line)
        self.assertEqual(cut(words[:4] + said('bhai kya toot gaya', 13.0), True, written=''), [(10.0, 15.0)])       # (one word of it means something)
        half = words[:4] + said('bhai kya hai', 12.4)                                        # 12.4 to 13.5: the hole begins just inside it
        self.assertEqual(cut(half, written=''), [(10.0, 12.35)])
        self.assertEqual(cut(half), [(10.0, 13.6)])

    def test_the_cut_says_which_aside_went(self):
        self.words = self.words + said('bhai kya hai', 122.5)
        save_json(self.p / 'transcript' / 'words.json', self.words)
        for made, to, told in (('2027-01-02T10:00:00', 120.15, True), ('2027-01-01T10:00:00', 123.85, False)):
            save_json(self.p / 'project.json', {**self.project, 'created': made})
            self.cut([[118.0, 124.5]], line=True)
            self.look()
            text = self.named((True, [[1.5, 6.5, 'only a road']]))
            self.assertEqual((self.ranges(), 'with it goes "bhai kya hai"' in text), ([(118.0, to)], told))

    def test_a_line_of_the_game_stays_whole(self):
        """1 Jan 2027: a woman's shouted line was cut off after a second: no word of the game is in the transcript."""
        self.cut([[126.0, 129.0]], line=True)
        self.look()
        self.assertIn('for a line somebody in the game says', self.named((False, [[1.0, 3.0, 'she only talks']])))
        self.assertEqual(self.ranges(), [(126.0, 129.0)])

    def test_his_own_wish_is_never_touched(self):
        self.cut([[117.0, 124.0]], asked=True)
        self.look()
        self.assertIn('his own wish', self.named((False, [[0.0, 7.0, 'only a road']])))
        self.assertEqual(self.ranges(), [(117.0, 124.0)])

    def test_a_part_with_neither_leaves(self):
        self.cut([[127.0, 131.0], [128.0, 132.0]], seen='the bridge breaks')
        self.look()
        self.assertIn('"line": true', self.named((True, []), (False, [])))                   # (once another moment is looked for)
        self.assertEqual(len(self.ranges()), 2)
        self.cut([[127.0, 131.0], [128.5, 131.9]], seen='the bridge breaks')
        self.look()
        self.assertIn('part 2: it leaves', self.named((True, []), (False, [])))
        self.assertEqual(self.ranges(), [(127.0, 131.0)])

    def test_an_answer_that_is_no_list_goes_back(self):
        self.cut([[127.0, 131.0]], seen='x')
        self.look()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.named((True, ['0.0-2.0']))
        self.assertEqual(opening.check_look({'parts': [{'part': 1, 'see': 'x', 'happens': True, 'stay': True}]}, 1), [])

    def test_a_part_grows_only_for_something_new(self):
        sig = opening.signals(seen(answers=False), self.words)
        scene_ = {'a': 100, 'b': 170, 'show': [], 'skip': []}
        self.assertEqual(opening.place(sig, 128.0, 131.0, scene_)[1], 131.0)                 # (nobody answers: three seconds of falling stones are no reason)
        self.assertGreater(opening.place(opening.signals(seen(), self.words), 128.0, 131.0, scene_)[1], 131.5)
        with mock.patch.object(opening, 'thrifty', return_value=False):
            self.assertGreater(opening.place(sig, 128.0, 130.5, scene_)[1], 131.5)           # (as before)

    def test_no_length_is_right_or_wrong(self):
        rows = [scene(1, 100, 170, 4, 'fail'), scene(2, 200, 260, 4)]
        for to in ('2:10', '2:49'):
            doc = choice([1, 2], opening=[{'at': '2:08', 'to': to, 'seen': 'the bridge breaks'}])
            self.assertEqual(stream.check_choice(doc, rows, self.words, seen=True), [])
            self.assertIn('s together', ' '.join(stream.check_choice({**doc, 'opening': [{**doc['opening'][0], 'say': 'gir gaya'}]}, rows, (), seen=False)))
            with mock.patch.object(opening, 'thrifty', return_value=False):
                self.assertIn('s together', ' '.join(stream.check_choice(doc, rows, self.words, seen=True)))
        doc['opening'][0]['line'] = True
        self.assertIn('there for its line: copy it', ' '.join(stream.check_choice(doc, rows, self.words, seen=True)))
        self.assertIn('Every second of it earns its place', opening.choose())
        self.assertNotRegex(opening.EARNS, r'\d')
        with mock.patch.object(opening, 'thrifty', return_value=False):
            self.assertEqual(opening.choose(), opening.CHOOSE)


class OpeningInTheCut(unittest.TestCase):
    """A part without a word plays; an opening chosen by its lines is cut to the frame as before."""
    words = said('chalo shuru karte hain', 1.0) + said('bas ho gaya', 46.0)
    lines = {'kind': 'cold_open', 'parts': [{'from': 'L2', 'to': 'L2', 'range': [46.0, 47.1], 'say': 'bas ho gaya'}]}

    def cut(self, op, streamed=True):
        pj = {**project(60.0), **({'stream': {'from': 'lanka', 'to': 60, 'scenes': []}} if streamed else {})}
        return build(pj, self.words, {'groups': [], 'game': {'v': 1, 'list': []}}, {'opening': op})[0]['cold_open']

    def test_an_event_without_a_word(self):
        op = {'kind': 'cold_open', 'parts': [{'from': 'L1', 'to': 'L1', 'range': [20.0, 25.0], 'say': '', 'seen': 'the bridge breaks'}, *self.lines['parts']]}
        got = tlm.cold_open_parts(self.cut(op))
        self.assertEqual([(p['t0'], p['t1']) for p in got][0], (20.0, 25.0))
        self.assertEqual((got[0]['seen'], got[0]['say']), ('the bridge breaks', ''))
        self.assertEqual(storyboard.seen_or_said(got[0]), 'the bridge breaks')
        self.assertEqual(storyboard.seen_or_said(got[1]), '"bas ho gaya"')

    def test_a_film_review_opens_as_before(self):
        with mock.patch.object(opening, 'after_cut', side_effect=AssertionError('never for a film review')):
            review = self.cut(self.lines, streamed=False)
            self.assertEqual(json.dumps(review), json.dumps(self.cut(self.lines)))              # chosen by its words: the same frames in a stream too
            # "seen" means something in a stream's video only
            part = {**self.lines['parts'][0], 'seen': 'x'}
            self.assertEqual(json.dumps(review), json.dumps(self.cut({'kind': 'cold_open', 'parts': [part]}, streamed=False)))


if __name__ == '__main__':
    unittest.main()
