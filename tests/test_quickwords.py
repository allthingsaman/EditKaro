"""EK-034, two listens: the quick words of a whole stream, and the careful ones of what goes into the video. No model is loaded; the
stream is made up (Ram plays a game about Lanka).

    python run.py test -k Quickwords
"""
import contextlib
import io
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

from editkaro import cut, quickwords as qw, stream, streamscan as ss, takes, transcribe as tr, wordsbench as wb  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402

SR = 16000
TOTAL = 1200.0


def quiet(fn, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        got = fn(*a, **k)
    return got, out.getvalue()


def line(at, text, p=0.9, step=0.5):
    return [{'w': w, 's': round(at + step * k, 2), 'e': round(at + step * k + 0.4, 2), 'p': p, 'part': 0} for k, w in enumerate(text.split())]


class QuickwordsWindows(unittest.TestCase):
    def test_never_longer_than_the_model_hears_and_nothing_is_dropped(self):
        rng = np.random.default_rng(3)
        regions, t = [], 0.0
        for _ in range(200):
            t += float(rng.uniform(0.3, 6.0))
            n = float(rng.uniform(0.4, 12.0))
            regions.append((t, t + n))
            t += n
        got = qw.windows(regions)
        self.assertTrue(all(b - a <= qw.WINDOW_S for a, b in got))
        self.assertTrue(all(any(x <= a and b <= y for x, y in got) for a, b in regions))
        self.assertLess(len(got), len(regions))

    def test_a_long_pause_ends_a_window(self):
        self.assertEqual(qw.windows([(0.0, 4.0), (6.0, 9.0), (13.0, 15.0)]), [(0.0, 9.0), (13.0, 15.0)])

    def test_the_times_come_back_right(self):
        class W:
            def __init__(self, at, word):
                self.start, self.end, self.word, self.probability = at, at + 0.3, word, 0.9

        class Model:
            def transcribe(self, piece, **k):
                self.heard = len(piece) / SR
                return iter([mock.Mock(words=[W(0.5, ' pul'), W(1.0, ' gir'), W(1.5, ' gaya.')])]), None
        got = qw.decode(Model(), np.zeros(60 * SR, np.float32), [(10.0, 20.0), (40.0, 45.0)])
        self.assertEqual([w['s'] for w in got], [10.5, 11.0, 11.5, 40.5, 41.0, 41.5])
        self.assertEqual(got[2]['w'], 'gaya.')

    def test_what_was_jumped_over_is_heard_once_more(self):
        words = line(0.0, 'ab hum pul banate hain') + line(10.0, 'accha')
        self.assertEqual(qw.again([(0.0, 2.4), (3.0, 5.0), (5.3, 7.0), (10.0, 11.2)], words), [(3.0, 7.0)])
        self.assertEqual(qw.again([(0.0, 2.4), (20.0, 32.0), (32.1, 40.0)], words), [(20.0, 32.0), (32.1, 40.0)])   # never one huge piece

    def test_speech_without_a_word_is_told(self):
        words = line(1.0, 'ab hum chalte hain')           # 1.0 to 2.9
        self.assertEqual(qw.unheard([(1.0, 5.0), (8.0, 8.6), (10.0, 13.0)], words), [(2.9, 5.0), (10.0, 13.0)])
        self.assertEqual(qw.unheard([(1.0, 3.0)], words), [])


class QuickwordsBench(unittest.TestCase):
    def test_a_lost_sentence(self):
        base = line(1.0, 'ab hum pul banate hain.') + line(10.0, 'Hanuman ji aa gaye dosto.') + line(20.0, 'shor shor shor shor.', p=0.2)
        same = line(1.2, 'ab hum pul banaate hai.')
        self.assertEqual([x['text'] for x in wb.lost(base, same)], ['Hanuman ji aa gaye dosto.'])       # (the unsure one was no sentence)
        self.assertEqual(wb.lost(base, base), [])
        late = [{**w, 's': w['s'] + 30, 'e': w['e'] + 30} for w in base]
        self.assertEqual(len(wb.lost(base, late)), 2)      # the right words at a wrong time are lost too


class QuickwordsWhich(unittest.TestCase):
    def test_the_setting_and_the_card(self):
        for want, card, yes in (('auto', 'cuda', True), ('two-pass', 'cuda', True), ('careful', 'cuda', False), ('auto', 'cpu', False)):
            with mock.patch('editkaro.common.settings', return_value={'stream_words': want}), mock.patch('editkaro.gpu.pick_device', return_value=card):
                self.assertEqual(qw.wanted(), yes, (want, card))

    def test_the_waiting_time_is_the_quick_one(self):
        with mock.patch.object(qw, 'wanted', return_value=True), mock.patch('editkaro.gpu.pick_device', return_value='cuda'):
            self.assertIn('40 to 60 minutes', stream.wait_line(9247.0))


class QuickwordsProject(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = self.tmp / 'lanka-stream'
        self.p.mkdir()
        self.project = {'name': 'lanka-stream', 'title': 'stream', 'duration': TOTAL, 'fps': '60/1', 'width': 1920, 'height': 1080, 'language': 'hinglish',
                        'genre': 'gaming', 'gaming': True, 'stream_whole': {'to': '10'},
                        'sources': [{'path': str(self.tmp / 'whole.mp4'), 'name': 'whole.mp4', 'duration': TOTAL, 'offset': 0.0, 'fps': '60/1', 'width': 1920,
                                     'height': 1080, 'stream_s': TOTAL}]}
        save_json(self.p / 'project.json', self.project)
        self.words = [w for k in range(0, int(TOTAL) - 10, 10) for w in line(k, f'ab hum dekhte hain kya{k} hoga.')]
        with sf.SoundFile(str(self.p / 'audio16k.wav'), 'w', samplerate=SR, channels=1, subtype='PCM_16') as f:
            for s in range(int(TOTAL)):
                f.write(np.full(SR, s, np.int16))          # (every second its own loudness: which second was heard can be read)
        self.asked = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def quick(self, unheard=()):
        tr.write_transcript(self.p, self.words, self.project)
        save_json(self.p / 'transcript' / 'heard.json', {'quick': True, 'model': 'quick', 'unheard': [list(u) for u in unheard], 'careful': []})

    def hear(self, audio, model, lang, device):
        """The careful listen of the tests: the same sentences, said better."""
        a = int(round(float(audio[0]) * 32768))
        self.asked.append((a, a + round(len(audio) / SR)))
        out = []
        for k in range(a - a % 10, a + round(len(audio) / SR), 10):
            out += [{**w, 's': round(w['s'] - a, 2), 'e': round(w['e'] - a, 2)} for w in line(k, f'theek ab hum dekhte hain kya{k} hoga.', step=0.45)
                    if w['s'] >= a and w['e'] <= a + len(audio) / SR]
        return out, 'hinglish', 'careful-model', 'cuda'

    def words_now(self):
        return load_json(self.p / 'transcript' / 'words.json')

    def test_only_the_chosen_parts_and_every_word_once(self):
        self.quick(unheard=[(105.0, 108.0), (505.0, 508.0)])
        got, _ = quiet(qw.careful, self.p, [(100.0, 160.0)], hear=self.hear)
        self.assertEqual(self.asked, [(90, 170)])
        now = self.words_now()
        self.assertEqual(sum(1 for w in now if w['w'] == 'kya120'), 1)
        self.assertEqual([w['w'] for w in now if 120 <= w['s'] < 130][0], 'theek')                # said better in there
        self.assertEqual([w['w'] for w in now if 300 <= w['s'] < 310][0], 'ab')                   # and nowhere else
        self.assertEqual(sorted(now, key=lambda w: w['s']), now)
        self.assertTrue(all(x['e'] <= y['s'] + 0.001 for x, y in zip(now, now[1:])))
        for k in range(0, int(TOTAL) - 10, 10):            # no sentence is lost and none is there twice, at the edges too
            self.assertEqual(sum(1 for w in now if w['w'] == f'kya{k}'), 1, k)
        self.assertEqual(qw.heard(self.p)['unheard'], [[505.0, 508.0]])

    def test_a_stopped_one_goes_on(self):
        self.quick()

        def breaks(audio, *a):
            if self.asked:
                raise KeyboardInterrupt
            return self.hear(audio, *a)
        with self.assertRaises(KeyboardInterrupt):
            quiet(qw.careful, self.p, [(100.0, 160.0), (600.0, 660.0)], hear=breaks)
        quiet(qw.careful, self.p, [(100.0, 160.0), (600.0, 660.0)], hear=self.hear)
        self.assertEqual(self.asked, [(90, 170), (590, 670)])
        self.assertEqual(quiet(qw.careful, self.p, [(100.0, 160.0)], hear=self.hear)[0], 0.0)     # nothing is heard twice
        self.assertEqual(len(self.asked), 2)

    def test_near_scenes_are_heard_together(self):
        self.quick()
        self.assertEqual(qw.missing(self.p, [(100.0, 160.0), (180.0, 220.0), (400.0, 420.0)]), [(100.0, 220.0), (400.0, 420.0)])

    def test_quick_words_never_reach_an_edit(self):
        self.quick()
        for fn in (takes.run, cut.load_all):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as err:
                quiet(fn, self.p)
            self.assertIn('python run.py stream lanka-stream', err.getvalue())
        (self.p / 'transcript' / 'heard.json').unlink()
        qw.refuse(self.p)

    def test_what_has_no_sound_is_not_heard(self):
        self.assertEqual(tr.sound_to_hear(self.p, self.project), self.p / 'audio16k.wav')         # nothing left out: the file itself
        x = tr.sound_to_hear(self.p, {**self.project, 'nothing': [[300.0, 400.0, 'a break screen']]})
        self.assertEqual((float(np.abs(x[300 * SR:400 * SR]).max()), len(x)), (0.0, int(TOTAL * SR)))
        self.assertGreater(float(x[299 * SR]), 0)

    def test_the_first_listen_writes_what_choosing_needs(self):
        with mock.patch.object(tr, 'language_for', return_value=('hinglish', [])), mock.patch.object(qw, 'listen', return_value=(self.words, [(700.0, 703.5), (706.0, 709.5)])):
            self.assertTrue(quiet(qw.run, self.p, 'hinglish')[0])
        note = qw.heard(self.p)
        self.assertTrue(note['quick'])
        self.assertEqual(note['unheard'], [[706.0, 709.5]])
        self.assertEqual(len(self.words_now()), len(self.words))

    def test_a_game_that_talks_english_does_not_make_him_english(self):
        with mock.patch('editkaro.common.settings', return_value={'language': 'auto'}):
            for probs, want in (([('en', 0.60), ('hi', 0.23)], 'hinglish'), ([('en', 0.8), ('ur', 0.05), ('hi', 0.05)], 'hinglish'),
                                ([('hi', 0.9), ('en', 0.1)], 'hinglish'), ([('en', 0.97), ('hi', 0.02)], None)):
                with mock.patch.object(tr, 'detect_language', return_value=probs) as heard:
                    self.assertEqual(quiet(qw.spoken, self.p)[0], want, probs)
                self.assertEqual(heard.call_args.kwargs, {'places': 8})
            with mock.patch.object(tr, 'detect_language', side_effect=RuntimeError('no model')):
                self.assertIsNone(quiet(qw.spoken, self.p)[0])
        with mock.patch('editkaro.common.settings', return_value={'language': 'en'}), mock.patch.object(tr, 'detect_language') as heard:
            self.assertIsNone(quiet(qw.spoken, self.p)[0])                    # his own setting is stronger
            heard.assert_not_called()

    def test_a_failure_or_another_language_means_the_careful_way(self):
        with mock.patch.object(tr, 'language_for', return_value=('en', [])):
            self.assertFalse(quiet(qw.run, self.p)[0])
        with mock.patch.object(tr, 'language_for', return_value=('hinglish', [])), mock.patch.object(qw, 'listen', side_effect=RuntimeError('no room on the card')):
            got, said = quiet(qw.run, self.p)
        self.assertFalse(got)
        self.assertIn('the careful way instead', said)
        self.assertFalse((self.p / 'transcript' / 'words.json').exists())

    def test_the_helpers_are_told(self):
        self.quick(unheard=[(705.0, 709.0)])
        flat = {k: np.full(int(TOTAL * ss.FPS), np.nan, np.float32) for k in ('change', 'cam', 'bright')}
        look = {'text': [], 'face': [], 'loud': [-30.0] * int(TOTAL), 'sounds': []}
        save_json(self.p / 'sounds.json', {'v': 1, 'model': 'x', 'laughter': []})
        with mock.patch.object(ss, 'scan', return_value=flat), mock.patch.object(ss, 'looks', return_value=look), mock.patch.object(ss, 'seen', return_value=False):
            quiet(stream.step, self.p)
        text = (self.p / 'stream' / 'read-01.txt').read_text(encoding='utf-8')
        self.assertIn('QUICK words', text)
        self.assertEqual(text.count('(speech, unclear)'), 2)                                      # the notice, and the place itself

    def test_his_yes_hears_the_chosen_scenes_first(self):
        self.quick()
        save_json(self.p / 'sounds.json', {'v': 1, 'model': 'x', 'laughter': []})
        rows = [{'n': n, 'a': a, 'b': b, 'what': f'Scene {n}', 'kind': 'funny', 'strength': 3, 'needs': [], 'know': [], 'skip': [], 'say': '', 'at': a + 5,
                 'why': 'good', 'secs': 60.0, 'take': n != 2} for n, a, b in ((1, 100.0, 160.0), (2, 300.0, 360.0), (3, 600.0, 660.0))]
        save_json(stream.path_of(self.p), {'v': 1, 'title': 'The bridge', 'story': 'It falls.', 'target': 120, 'rows': rows, 'opening': [], 'sig': 'x', 'notes': []})
        flat = {k: np.full(int(TOTAL * ss.FPS), np.nan, np.float32) for k in ('change', 'cam', 'bright')}
        look = {'text': [], 'face': [], 'loud': [-30.0] * int(TOTAL), 'sounds': []}
        with mock.patch.object(tr, 'transcribe', side_effect=self.hear), mock.patch.object(ss, 'scan', return_value=flat), mock.patch.object(ss, 'looks', return_value=look):
            dst, _ = quiet(stream.approve, self.p)
        self.assertEqual(self.asked, [(90, 170), (590, 670)])                                     # not the one he left out
        words = load_json(dst / 'transcript' / 'words.json')
        self.assertEqual(sum(1 for w in words if w['w'] == 'theek'), sum(1 for w in words if w['w'] == 'hoga.'))
        self.assertFalse(qw.heard(dst).get('quick'))                                              # the video's own words are careful ones
        qw.refuse(dst)


if __name__ == '__main__':
    unittest.main()
