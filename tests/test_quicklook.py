"""EK-034, look before you listen: no sound, still screens, a menu with him there, what is left out, and the words of another copy of the
same stream laid over this one. Made-up sound and pictures; nothing online, no model.

    python run.py test -k Quicklook
"""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import quicklook as q  # noqa: E402

SR = q.SR
rng = np.random.default_rng(7)


def hum(seconds, loud=300):
    return rng.integers(-loud, loud, int(seconds * SR), dtype=np.int16)


def moving(n):
    return [rng.integers(0, 255, (180, 320, 3), dtype=np.uint8) for _ in range(n)]


def standing(n, grey=90):
    return [np.full((180, 320, 3), grey, np.uint8) for _ in range(n)]


def reads(text_at):
    """A screen reader for the tests: the pictures of one grey have these words on them."""
    def reader(img):
        t = text_at.get(int(img[0, 0, 0])) if img.std() == 0 else None
        return [(t, (0.3, 0.4, 0.7, 0.55))] if t else []
    return reader


class QuicklookSound(unittest.TestCase):
    def test_no_sound_is_found_and_a_quiet_game_is_not_no_sound(self):
        x = np.concatenate([hum(30), np.zeros(40 * SR, np.int16), hum(30, 12), np.zeros(1 * SR, np.int16), hum(10)])
        self.assertEqual(q.holes(x), [[30.0, 70.0]])

    def test_a_short_hole_is_noted_but_heard(self):
        doc = {'seconds': 900.0, 'muted': [[10.0, 14.0], [100.0, 130.0]], 'breaks': []}
        self.assertEqual(q.nothing(doc), [[100.0, 130.0, 'no sound']])
        self.assertEqual(q.usable(doc), 870.0)

    def test_overlapping_stretches_are_one_and_the_break_screen_is_its_name(self):
        doc = {'seconds': 900.0, 'muted': [[100.0, 200.0]], 'breaks': [[90.0, 150.0, 'a break screen'], [400.0, 460.0, 'a still picture without a word']]}
        self.assertEqual(q.nothing(doc), [[90.0, 200.0, 'a break screen'], [400.0, 460.0, 'a still picture without a word']])


class QuicklookPictures(unittest.TestCase):
    def test_a_still_screen_with_his_talk_is_a_menu_and_stays(self):
        pics = moving(10) + standing(12) + moving(10)
        still = q.stills(pics, 10.0)
        self.assertEqual(still, [[100.0, 220.0]])
        self.assertEqual(q.break_screens(pics, 10.0, still, [[100.0, 180.0]], [], reads({})), [])
        self.assertEqual([b[2] for b in q.break_screens(pics, 10.0, still, [], [], reads({}))], ['a still picture without a word'])

    def test_a_break_screen_goes_even_when_something_is_heard(self):
        pics = moving(10) + standing(12) + moving(10)
        got = q.break_screens(pics, 10.0, [[100.0, 220.0]], [[100.0, 200.0]], [], reads({90: 'Be Right Back'}))
        self.assertEqual(got, [[100.0, 220.0, 'a break screen']])

    def test_a_break_screen_that_moves_is_read_too(self):
        pics = moving(6)
        for g in range(6):                              # (each picture another grey: the background moves)
            pics += standing(1, 40 + 20 * g)
        pics += moving(6)
        got = q.break_screens(pics, 10.0, [], [], [], reads({40 + 20 * g: 'Starting Soon' for g in range(6)}))
        self.assertEqual(got, [[60.0, 120.0, 'a break screen']])

    def test_the_last_screens_of_a_stream_are_known(self):
        from editkaro.gamescan import read_screen
        for words in ('Stream Ending', 'Starting Soon', 'Be Right Back', 'No Video'):
            self.assertTrue(read_screen(standing(1)[0], reads({90: words})).get('break'), words)
        self.assertFalse(read_screen(standing(1)[0], reads({90: 'Save the bridge'})).get('break'))


class QuicklookTold(unittest.TestCase):
    def test_too_little_sound_is_said(self):
        doc = {'seconds': 1800.0, 'muted': [[100.0, 1500.0]], 'breaks': []}
        self.assertTrue(any(ln.startswith('!!') and 'Leave this stream out?' in ln for ln in q.told(doc)))
        self.assertFalse(any(ln.startswith('!!') for ln in q.told({'seconds': 1800.0, 'muted': [], 'breaks': []})))

    def test_a_channel_is_a_list_and_a_video_is_not(self):
        for url, yes in (('https://www.youtube.com/@ram.plays/streams', True), ('https://www.youtube.com/@ram.plays', True),
                         ('https://www.youtube.com/watch?v=abcdefghijk', False), ('https://www.youtube.com/watch?v=abcdefghijk&list=PL1', False),
                         ('C:/videos/stream.mp4', False)):
            self.assertEqual(q.is_list(url), yes, url)

    def test_the_list_leaves_out_giveaways_and_names_what_is_too_short(self):
        rows = [{'id': 'a' * 11, 'duration': 4000.0, 'title': 'Lanka, part 1'}, {'id': 'b' * 11, 'duration': 1700.0, 'title': 'BRIDGE GIVEAWAY! live'},
                {'id': 'c' * 11, 'duration': 1200.0, 'title': 'Lanka, part 2'}]
        docs = {'a' * 11: {'seconds': 4000.0, 'muted': [], 'breaks': []}, 'c' * 11: {'seconds': 1200.0, 'muted': [[0.0, 900.0]], 'breaks': []}}
        out = io.StringIO()
        with mock.patch.object(q, 'streams_of', lambda url: rows), mock.patch.object(q, 'of_video', docs.get), mock.patch.object(q, 'fetch', lambda v: None), \
                mock.patch('editkaro.downloads.prefetch', lambda jobs: None), contextlib.redirect_stdout(out):
            got = q.report('https://www.youtube.com/@ram.plays/streams')
        self.assertEqual([(r['id'][0], r['ok']) for r in got], [('a', True), ('c', False)])
        self.assertIn('left out, a giveaway', out.getvalue())
        self.assertIn('TOO LITTLE', out.getvalue())


def said(total, seed=3):
    """Words of a made-up stream: sentences of uneven length with uneven pauses."""
    r, t, out, k = np.random.default_rng(seed), 0.0, [], 0
    while t < total - 20:
        t += float(r.uniform(0.5, 9.0))
        for _ in range(int(r.integers(2, 14))):
            out.append({'w': f'shabd{k}', 's': round(t, 2), 'e': round(t + 0.32, 2), 'p': 0.9})
            t, k = t + 0.35, k + 1
    return out


def speech_of(words, shift, a=0.0, b=1e9):
    """Where the speech finder hears them in the other copy."""
    out = []
    for w in words:
        s, e = w['s'] - shift, w['e'] - shift
        if s < a or e > b:
            continue
        if out and s - out[-1][1] < 0.3:
            out[-1][1] = e
        else:
            out.append([s, e])
    return out


class QuicklookOtherCopy(unittest.TestCase):
    def test_one_shift(self):
        words = said(3600)
        got, how = q.fit_words(words, 3600.0, speech_of(words, 38.6, 0.0, 3500.0), 3500.0)
        self.assertEqual(len(how), 1)
        self.assertAlmostEqual(how[0][2], 38.6, delta=0.15)
        w = next(x for x in got if x['w'] == words[500]['w'])
        self.assertAlmostEqual(w['s'], words[500]['s'] - 38.6, delta=0.15)
        self.assertTrue(all(0 <= x['s'] and x['e'] <= 3500.5 for x in got))

    def test_my_copy_starts_earlier(self):
        words = said(3000)
        got, how = q.fit_words(words, 3000.0, speech_of(words, -22.7), 3030.0)
        self.assertAlmostEqual(how[0][2], -22.7, delta=0.15)
        self.assertAlmostEqual(got[0]['s'], words[0]['s'] + 22.7, delta=0.15)

    def test_a_piece_is_missing_in_one_copy(self):
        words = said(5400)
        gone = (2600.0, 2660.0)                          # a minute that this copy doesn't have
        speech = speech_of([w for w in words if w['e'] < gone[0]], 10.0) + speech_of([w for w in words if w['s'] > gone[1]], 70.0)
        got, how = q.fit_words(words, 5400.0, speech, 5330.0)
        self.assertEqual([round(d) for _, _, d in how], [10, 70])
        self.assertAlmostEqual(how[0][1], 2590.0, delta=12.0)
        late = next(x for x in got if x['w'] == words[-30]['w'])
        self.assertAlmostEqual(late['s'], words[-30]['s'] - 70.0, delta=0.15)

    def test_another_recording_is_refused(self):
        got, why = q.fit_words(said(3600), 3600.0, speech_of(said(3600, seed=11), 0.0), 3600.0)
        self.assertIsNone(got)
        self.assertIn('another recording', why)


if __name__ == '__main__':
    unittest.main()
