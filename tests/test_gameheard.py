"""EK-053: can a viewer hear the line of the game a joke is about? Made-up things only: a Ramayan game whose voices are tones, words with times, subtitles written by
hand; no model, no internet, no card.

    python run.py test
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funjokes as fj, gameheard as gh, gamevoice as gv  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402

SR = 48000
LOUD, QUIET, CLEAR = 0.3, 0.3 * 10 ** (-25 / 20), 0.3 * 10 ** (-5 / 20)      # the room; the game 25 dB and 5 dB under it
FIRST_S = 5.0                                                                # the video's piece begins this late in the recording's file
SUB = [0.3, 0.85, 0.7, 0.9]                                                  # where this game writes what its characters say
# what the room says: (from, to, word) in recording seconds
ROOM = [(1.0, 1.4, 'Hanuman'), (1.45, 1.8, 'kahaan'), (1.85, 2.3, 'hai'), (2.35, 2.9, 'bhai?'), (12.0, 12.4, 'Achchha'), (12.45, 12.8, 'theek'), (12.85, 13.3, 'hai.'),
        (20.0, 20.4, 'Setu'), (20.45, 20.9, 'toot'), (20.95, 21.4, 'gaya'), (21.45, 21.9, 'bhai'), (21.95, 22.4, 'dekho'), (22.45, 22.9, 'na'), (30.0, 30.5, 'Chalo.')]
# what the game says: (from, to, line, how loud)
GAME = [(5.0, 7.0, 'Tell me where Sita is!', QUIET), (14.0, 16.0, 'Lanka is very far away.', CLEAR), (20.2, 22.6, 'The bridge will not hold, prince.', QUIET)]


class Video(unittest.TestCase):
    """A project with one recording: the room talks loudly, the game quietly."""
    room, game = ROOM, GAME

    def setUp(self):
        import soundfile as sf
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name) / 'output' / 'lanka'
        (self.p / 'transcript').mkdir(parents=True)
        self.src, self.cfg = Path(self.tmp.name) / 'game.wav', {'game_voice': 'lift'}
        t = np.arange(40 * SR) / SR
        x = np.random.default_rng(3).normal(0, 2e-5, len(t))
        for a, b, _ in self.room:
            i, j = int((a + FIRST_S) * SR), int((b + FIRST_S) * SR)
            x[i:j] += LOUD * np.sin(2 * np.pi * 300 * t[i:j])
        for a, b, _, loud in self.game:
            i, j = int((a + FIRST_S) * SR), int((b + FIRST_S) * SR)
            x[i:j] += loud * np.sin(2 * np.pi * 700 * t[i:j]) * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t[i:j]))
        self.sound(x)
        sf.write(str(self.p / 'audio16k.wav'), self.x[int(FIRST_S * SR)::3][:32 * 16000], 16000)
        self.words = [{'w': w, 's': a, 'e': b, 'p': 0.9, 'part': 0} for a, b, w in self.room]
        save_json(self.p / 'transcript' / 'words.json', self.words)
        rows, n = [], 0
        for k, w in enumerate(self.words):
            if k + 1 == len(self.words) or self.words[k + 1]['s'] - w['e'] > 1:
                rows.append({'n': len(rows) + 1, 'i0': n, 'i1': k, 'text': ' '.join(x['w'] for x in self.words[n:k + 1])})
                n = k + 1
        save_json(self.p / 'transcript' / 'sentences.json', rows)
        self.project = {'name': 'lanka', 'created': '2027-01-02T10:00:00', 'genre': 'gaming', 'gaming': True, 'webcam': None, 'duration': 32.0,
                        'sources': [{'path': str(self.src), 'offset': 0.0, 'in': FIRST_S, 'duration': 32.0, 'file_duration': 40.0, 'mic_track': None}]}
        save_json(self.p / 'project.json', self.project)
        fps = 25
        self.tl = {'fps': '25/1', 'width': 320, 'height': 180, 'frames': 800, 'duration': 32.0, 'built': 1, 'gaming': {'webcam': None}, 'markers': [], 'zooms': [],
                   'media': {'m1': {'path': str(self.src), 'kind': 'raw', 'part': 0}},
                   'tracks': {'V1': [{'media': 'm1', 'src_in': FIRST_S, 'src_out': FIRST_S + 32, 'rec_f': 0, 'len_f': 32 * fps, 'rec_in': 0.0, 'rec_range': [0.0, 32.0]}], 'V2': []}}
        save_json(self.p / 'timeline.json', self.tl)
        self.scan = {'shows': [(float(k), {}, self.subs(k)) for k in range(1, 32, 2)], 'sounds': []}
        for q in (mock.patch('editkaro.gamescan.fresh', lambda p, name: self.scan if name == 'scan.json' else None),
                  mock.patch.object(gv, 'settings', lambda: self.cfg), mock.patch('editkaro.voice.settings', lambda: self.cfg),
                  mock.patch.object(gv, 'speech', lambda x, sr=16000, where=None: self.hears(x, sr, where))):
            q.start()
            self.addCleanup(q.stop)

    def sound(self, x):
        import soundfile as sf
        self.x = np.clip(x, -1, 1).astype(np.float32)
        sf.write(str(self.src), np.stack([self.x, self.x], 1), SR, subtype='PCM_16')

    def subs(self, t):
        got = [ln for a, b, ln, *_ in self.game if ln and a - 0.5 <= t <= b + 0.5]
        return {'sub': got, 'at': [SUB for _ in got]} if got else {}

    @staticmethod
    def hears(x, sr, where):
        """The speech finder: here everything over the silence "speaks"."""
        got = gh.power(x, sr) > 1e-7
        return got & where[:len(got)] if where is not None else got

    def plan(self, *entries):
        save_json(self.p / 'polish.json', {'version': 1, 'fun': list(entries)})
        return load_json(self.p / 'polish.json')

    def jobs(self, *ts, **more):
        return [{'id': f'U{k}', 'kind': 'meme', 't': t, 's': 2.0, 'stop': True, **more} for k, t in enumerate(ts, 1)]


class Heard(Video):
    def test_a_quiet_line_is_hard_to_hear_a_clear_one_is_not(self):
        quiet, clear = gh.rows(self.p, self.tl, self.jobs(7.5, 16.5))
        self.assertTrue(quiet['hard'])
        self.assertAlmostEqual(quiet['under'], 25, delta=4)
        self.assertEqual((quiet['line'], quiet['over_s']), ('Tell me where Sita is!', 0.0))
        self.assertFalse(clear['hard'])
        self.assertLess(clear['under'], gh.HARD_DB)
        said = gh.words_of(quiet)
        self.assertTrue(said.startswith('HARD TO HEAR: the game\'s line just before this ("Tell me where Sita is!")'), said)
        self.assertNotIn('talk over', said)

    def test_somebody_talks_over_it(self):
        r, = gh.rows(self.p, self.tl, self.jobs(23.2))
        self.assertTrue(r['hard'] and r['about'])               # (covered: its loudness is that of the game's other lines)
        self.assertGreater(r['share'], gh.OVER)
        self.assertIn('they talk over', gh.words_of(r))

    def test_half_a_second_of_a_line_is_told_too(self):
        r = {'line': 'Come back!', 'a': 3.0, 'b': 3.4, 'under': 5.0, 'about': True, 'over_s': 0.2, 'share': 0.5, 'hard': True}
        self.assertTrue(gh.words_of(r).endswith('they talk over 0.2 s of its 0.4 s'), gh.words_of(r))

    def test_nothing_said_before_it_and_kinds_that_need_no_line(self):
        self.assertEqual(gh.rows(self.p, self.tl, self.jobs(28.0)), [])
        self.assertEqual(gh.rows(self.p, self.tl, self.jobs(7.5, kind='music')), [])
        self.assertEqual(gh.rows(self.p, self.tl, []), [])

    def test_of_two_lines_the_one_the_joke_speaks_of(self):
        self.game = [(5.0, 7.0, 'Tell me where Sita is!', QUIET), (7.2, 9.0, 'I know nothing at all, vanara.', QUIET)]
        self.scan['shows'] = [(t, {}, {'sub': [ln], 'at': [SUB]} if ln else {}) for t, ln in ((3.0, ''), (5.5, self.game[0][2]), (7.9, self.game[1][2]), (10.0, ''))]
        last, = gh.rows(self.p, self.tl, self.jobs(8.8))
        named, = gh.rows(self.p, self.tl, self.jobs(8.8, why='he shouts "tell me where Sita is"'))
        self.assertEqual((last['line'], named['line']), ('I know nothing at all, vanara.', 'Tell me where Sita is!'))

    def test_what_the_game_says_in_what_stays(self):
        """A cut through a line leaves one line; what was cut out is not there."""
        import unittest.mock as um
        tl = {'fps': 60, 'tracks': {'V1': [{'rec_f': 0, 'len_f': 600, 'rec_range': [100.0, 110.0]}, {'rec_f': 600, 'len_f': 600, 'rec_range': [112.0, 122.0]}]}}
        with um.patch.object(gh, 'lines', lambda p: [(90.0, 95.0, 'Before.'), (102.0, 104.0, 'Who is there?'), (108.0, 114.0, 'It is me, the son of the wind.'), (121.9, 130.0, 'Gone.')]):
            self.assertEqual(gh.spoken(self.p, tl), [(2.0, 4.0, 'Who is there?'), (8.0, 12.0, 'It is me, the son of the wind.')])

    def test_a_shops_sign_is_no_line(self):
        self.scan['shows'].append((26.0, {}, {'sub': ['Lanka Sweets and Snacks'], 'at': [[0.1, 0.73, 0.3, 0.8]]}))
        self.assertNotIn('Lanka Sweets and Snacks', [ln for _, _, ln in gh.lines(self.p)])
        self.scan['shows'].append((28.0, {}, {'sub': ['Come back here'], 'at': [SUB]}))      # (no full stop, but where this game writes its lines)
        self.assertIn('Come back here', [ln for _, _, ln in gh.lines(self.p)])

    def test_a_game_without_subtitles(self):
        self.scan = {'shows': [], 'sounds': []}
        r, = gh.rows(self.p, self.tl, self.jobs(7.5))
        self.assertEqual((r['line'], r['hard']), ('', True))
        self.assertIn("it can't be told", gh.words_of(r))

    def test_what_the_recogniser_took_from_the_game_is_not_the_room(self):
        said = [(5.0, 7.0, 'Tell me where Sita is!')]
        words = [{'w': w, 's': 5.1 + 0.3 * k, 'e': 5.35 + 0.3 * k} for k, w in enumerate('tell me where Sita is'.split())]
        self.assertEqual(gh.room_words(words, said, lambda a, b: -50.0, -25.0), [])
        self.assertEqual(len(gh.room_words(words, said, lambda a, b: -26.0, -25.0)), 5)      # (as loud as the room: he reads it out)
        self.assertEqual(len(gh.room_words(words[:2], said, lambda a, b: -50.0, -25.0)), 2)  # (two words are no proof)
        self.assertEqual(gh.room_words([{**words[0], 'caption': False}], [], None, None), [])

    def test_the_microphone_on_a_track_of_its_own(self):
        """audio16k.wav is the microphone alone then; what a viewer hears is the first track, with the game in it."""
        import subprocess

        import soundfile as sf
        mic, both = self.src.with_name('mic.wav'), self.src.with_name('two.mkv')
        y = self.x.copy()
        for a, b, *_ in self.game:
            y[int((a + FIRST_S) * SR):int((b + FIRST_S) * SR)] = 0
        for a, b, _ in self.room:
            y[int((a + FIRST_S) * SR):int((b + FIRST_S) * SR)] = self.x[int((a + FIRST_S) * SR):int((b + FIRST_S) * SR)]
        sf.write(str(mic), y, SR)
        sf.write(str(self.p / 'audio16k.wav'), y[int(FIRST_S * SR)::3][:32 * 16000], 16000)
        before = gh.rows(self.p, self.tl, self.jobs(16.5))[0]
        self.assertTrue(before['hard'])                         # (the clear line, asked of the microphone alone)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(self.src), '-i', str(mic), '-map', '0:a', '-map', '1:a', '-c:a', 'pcm_s16le', str(both)], check=True)
        self.project['sources'][0].update(path=str(both), mic_track=1)
        save_json(self.p / 'project.json', self.project)
        quiet, clear = gh.rows(self.p, self.tl, self.jobs(7.5, 16.5))
        self.assertEqual((quiet['hard'], clear['hard']), (True, False))
        self.assertAlmostEqual(quiet['under'], 25, delta=4)
        self.scan = {'shows': [], 'sounds': []}                 # (and a quiet voice is looked for there too)
        self.assertEqual(len(gh.rows(self.p, self.tl, self.jobs(7.5))), 1)

    def test_somebody_laughs_and_nobody_wrote_it_down(self):
        t = np.arange(len(self.x)) / SR
        i, j = int((6.0 + FIRST_S) * SR), int((6.8 + FIRST_S) * SR)
        self.x[i:j] += LOUD * np.sin(2 * np.pi * 400 * t[i:j]).astype(np.float32)
        import soundfile as sf
        sf.write(str(self.p / 'audio16k.wav'), self.x[int(FIRST_S * SR)::3][:32 * 16000], 16000)
        r, = gh.rows(self.p, self.tl, self.jobs(7.5))
        self.assertAlmostEqual(r['over_s'], 0.8, delta=0.15)
        self.assertGreater(r['under'], 20)                      # (and the laugh is not the line's loudness)


class ToldAndMended(Video):
    def entry(self, **more):
        return {'id': 'U1', 'kind': 'meme', 'item': 'x', 'anchor': {'line': 'L1', 'say': 'bhai?'}, 'why': 'he says "tell me where Sita is"', **more}

    def test_the_note_has_the_ways_out_and_its_entry_works(self):
        note, = gh.notes(self.p, self.tl, self.jobs(7.5, why='he shouts "tell me where Sita is"'))
        self.assertTrue(note.startswith('U1 (0:07.5) speaks of a line nobody can make out. HARD TO HEAR'), note)
        self.assertIn('run.py gamevoice lanka', note)
        entry = json.JSONDecoder().raw_decode(note[note.index('{'):])[0]
        self.assertEqual((entry['who'], entry['kind'], entry['text']), ('game', 'words', 'Tell me where Sita is!'))
        plan = {'fun': [entry]}
        jobs, problems, _ = fun.resolve(self.p, plan, self.tl, fj.anchors(self.p, self.tl, self.words), self.words)
        self.assertEqual(problems, [])
        self.assertAlmostEqual(jobs[0]['t'], 5.0, delta=0.15)   # (where the game says it, not where the picture was looked at)
        self.assertEqual(' '.join(x[2] for x in jobs[0]['list']), 'TELL ME WHERE SITA IS!')
        r, = gh.rows(self.p, self.tl, self.jobs(7.5) + jobs)     # (its words are on screen: nothing to mend any more)
        self.assertEqual((r['hard'], r['shown']), (False, True))

    def test_the_others_are_one_line_and_lifting_is_offered_only_while_it_helps(self):
        note, = gh.notes(self.p, self.tl, self.jobs(7.5, 23.2))
        self.assertIn('U1 0:07.5, U2 0:23.2', note)
        self.assertIn('run.py gamevoice lanka', note)
        gv.prepare(self.p, quiet=True)
        note, = gh.notes(self.p, self.tl, self.jobs(7.5, 23.2))
        self.assertIn('U2 0:23.2', note)
        self.assertNotIn('U1', note)                            # (heard now)
        self.assertNotIn('run.py gamevoice', note)

    def test_what_the_judges_read_follows_the_edit(self):
        self.plan({'id': 'J1', 'kind': 'black', 'sound': False, 'text': 'Pata nahi', 'anchor': {'line': 'L1', 'say': 'bhai?'}, 'after': 4.6})
        self.assertEqual(list(gh.hard(self.p)), ['J1'])
        with mock.patch.object(gh, 'rows', side_effect=AssertionError('measured twice')):
            self.assertEqual(list(gh.hard(self.p)), ['J1'])
        gv.prepare(self.p, quiet=True)
        self.assertEqual(gh.hard(self.p), {})
        save_json(self.p / 'timeline.json', {**self.tl, 'gaming': None})
        self.assertEqual(gh.hard(self.p), {})                   # (no game in it)

    def test_an_idea_of_a_joke_that_waits_for_its_judge(self):
        x = {'id': 'J1', 'kind': 'joke'}
        self.assertEqual(list(gh.for_entries(self.p, self.tl, [(x, 7.5), ({'id': 'J2'}, 16.5)])), ['J1'])
        self.assertEqual(gh.for_entries(self.p, {**self.tl, 'gaming': None}, [(x, 7.5)]), {})
        (self.p / 'audio16k.wav').unlink()
        self.assertEqual(gh.for_entries(self.p, self.tl, [(x, 7.5)]), {})
        self.assertEqual(gh.notes(self.p, self.tl, self.jobs(7.5)), [])

    def test_the_command(self):
        self.plan({'id': 'J1', 'kind': 'black', 'sound': False, 'text': 'Pata nahi', 'anchor': {'line': 'L1', 'say': 'bhai?'}, 'after': 4.6})
        out = io.StringIO()
        with mock.patch.object(fun, 'project_dir', lambda n: self.p), mock.patch.object(sys, 'argv', ['fun', 'lanka', '--heard']), contextlib.redirect_stdout(out):
            fun.main()
        self.assertIn('1 of 1 things with a line of the game just before them are hard to hear', out.getvalue())


class WrittenOut(unittest.TestCase):
    def test_a_few_words_at_a_time(self):
        got = fun.spread('Just tell me the truth! Now.', 2.0)
        self.assertEqual([x[2] for x in got], ['JUST TELL ME', 'THE TRUTH!', 'NOW'])
        self.assertEqual((got[0][0], got[-1][1]), (0.0, 2.0))
        self.assertTrue(all(a[1] == b[0] for a, b in zip(got, got[1:])))
        self.assertEqual(fun.spread('Ravanasbrothersson', None)[0][2], 'RAVANASBROTHERSSON')
        self.assertLessEqual(fun.spread('a long line ' * 30)[-1][1], fun.LONGEST_LINE_S + 0.01)

    def test_its_size_is_that_of_the_longest_piece(self):
        job = {'kind': 'words', 'text': 'Just tell me the truth! Now.', 'list': fun.spread('Just tell me the truth! Now.', 2.0)}
        self.assertEqual(fun.shape(job, 1920, 1080), fun.shape({'kind': 'words', 'list': job['list']}, 1920, 1080))


if __name__ == '__main__':
    unittest.main()
