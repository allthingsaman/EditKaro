"""The text animations creators use (EK-043): the curves, the twelve movements, the styles, the bars, and that a text without them looks as before."""
import json
import math
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import fun, fundraw as fd, funscene as fs
from editkaro import textmotion as tm

W, H, FPS = 960, 540, 30


def job(motion=None, style=None, text='Jai Shri Ram', dur=2.4, **more):
    return {'kind': 'joke', 'dur': dur, 'cx': 0.5, 'cy': 0.6, 'h': 0.12, 'text': text, 'motion': motion, 'style': style, 'tm': tm.V, **more}


def seen(page):
    """The box of what is drawn: (left, top, right, bottom), or None."""
    y, x = np.where(page[..., 3] > 30)
    return (x.min(), y.min(), x.max(), y.max()) if len(x) else None


class Curves(unittest.TestCase):
    def test_a_curve_against_numbers_worked_out_by_hand(self):
        line = tm.bezier(1 / 3, 1 / 3, 2 / 3, 2 / 3)          # (handles on the line: the line itself)
        for x in (0.0, 0.2, 0.5, 0.9, 1.0):
            self.assertAlmostEqual(line(x), x, places=4)
        # handles (0, 1) and (0, 1): x = m^3, y = 3(1-m)^2 m + 3(1-m)m^2 + m^3; at m = 1/2: x = 0.125, y = 0.875
        self.assertAlmostEqual(tm.bezier(0, 1, 0, 1)(0.125), 0.875, places=4)
        self.assertAlmostEqual(tm.bezier(.5, 0, .5, 1)(0.5), 0.5, places=4)
        self.assertEqual((line(-1), line(2)), (0.0, 1.0))

    def test_a_spring_goes_past_its_place_and_comes_back(self):
        s = tm.spring(1.5, 5)
        v = [s(k / 100) for k in range(101)]
        self.assertAlmostEqual(v[0], 0.0)
        self.assertAlmostEqual(v[100], 1.0)
        self.assertGreater(max(v), 1.05)
        self.assertLess(max(v), 1.5)
        self.assertAlmostEqual(s(0.25), 1 - math.cos(0.75 * math.pi) * math.exp(-1.25) * 0.75, places=6)


class Movements(unittest.TestCase):
    def test_each_one_comes_in_rests_in_its_place_and_leaves(self):
        for name in tm.MOVES:
            for text in ('Lanka', 'Sita kahan hai batao mujhe'):
                with self.subTest(name=name, text=text):
                    t = tm.Text(text, W, H, 0.12, name, 'bold', at=(0.5, 0.6), dur=2.4)
                    first, rest, last = (t.places(x) for x in (0.0, 1.3, 2.4))
                    for (_, m, a), p in zip(rest, t.parts):
                        self.assertEqual(round(a, 3), 1.0)
                        self.assertTrue(np.allclose(m[:2, :2], np.eye(2), atol=1e-3), m)                 # neither turned nor stretched
                        h, w = p['face'].shape[:2]
                        mid = m[:2] @ np.array([w / 2, h / 2, 1])
                        self.assertTrue(np.allclose(mid, [t.at[0] + p['x'], t.at[1] + p['y']], atol=0.6))
                    for side in (first, last):
                        for _, m, a in side:                  # at the first and the last moment: unseen, nothing, or far from its place
                            far = np.abs(m[:2, 2] - next(r[1] for r in rest)[:2, 2]).max() > 0.02 * H
                            self.assertTrue(a < 0.35 or abs(np.linalg.det(m[:2, :2])) < 0.2 or far, (name, a, m))

    def test_a_text_stands_still_for_most_of_its_time(self):
        for name in tm.MOVES:
            for dur in (1.2, 2.4, 4.0):
                t = tm.Text('Hanuman aa gaye bhai', W, H, 0.10, name, dur=dur)
                n = int(dur * 60)
                still = sum(t.far(k / 60, (k + 1) / 60) < 0.5 for k in range(n)) / n
                self.assertGreaterEqual(still, 0.57, (name, dur, still))

    def test_a_resting_text_never_leaves_the_picture(self):
        for name in tm.MOVES:
            for at in ((0.02, 0.98), (0.98, 0.02)):
                t = tm.Text('Ravan ki Lanka jal gayi', W, H, 0.13, name, 'comic', at=at, dur=2.4)
                x0, y0, x1, y1 = seen(t.page(1.3, FPS)[0])
                self.assertGreater(min(x0, y0), 1)
                self.assertLess(x1, W - 2)
                self.assertLess(y1, H - 2)

    def test_the_pieces(self):
        def n(name, text):
            return len(tm.Text(text, W, H, 0.10, name, dur=2.0).parts)
        self.assertEqual(n('spring', 'Ram Setu'), 1)
        self.assertEqual(n('letters', 'Ram Setu'), 7)
        self.assertEqual(n('corners', 'Ram aur Lakshman'), 3)
        self.assertEqual(n('cross', 'Ram aur Lakshman'), 2)
        self.assertEqual(n('sides', 'Hanuman'), 1)

    def test_hindi_letters_stay_together(self):
        parts = tm.Text('जय श्री राम', W, H, 0.10, 'letters', 'comic', dur=2.0).parts
        self.assertEqual(len(parts), 3)
        self.assertIn('Poppins', tm.font_of('comic', 'जय श्री राम', 40).path)
        self.assertIn('Bangers', tm.font_of('comic', 'Jai Shri Ram', 40).path)

    def test_a_fast_movement_is_blurred_a_slow_one_is_not(self):
        t = tm.Text('Garuda', W, H, 0.12, 'sides', dur=2.4)
        with mock.patch.object(t, '_one', wraps=t._one) as one:
            t.page(0.03, FPS)
            self.assertGreater(one.call_count, 3)
            one.reset_mock()
            t.page(1.3, FPS)
            self.assertEqual(one.call_count, 1)

    def test_every_word_of_an_exchange_moves_and_is_there_at_its_end(self):
        j = {'kind': 'words', 'dur': 1.5, 'cx': 0.5, 'cy': 0.7, 'h': 0.12, 'list': [[0.0, 0.3, 'KAUN'], [0.3, 0.6, 'HAI'], [0.9, 1.5, 'TU?']], 'motion': 'spring', 'style': 'comic', 'tm': tm.V}
        pics = list(fd.frames(j, W, H, FPS))
        self.assertEqual(len(pics), 45)
        self.assertIsNotNone(seen(pics[8]))                   # the last picture of a word that another one follows: still there
        self.assertIsNone(seen(pics[22]))                     # nothing in the pause
        self.assertIsNotNone(seen(pics[36]))


class Styles(unittest.TestCase):
    def test_each_style_draws_and_they_differ(self):
        got = {}
        for s in tm.STYLES:
            page, box = tm.Text('Pushpak', W, H, 0.16, None, s, dur=2.0).page(1.0, FPS)
            self.assertIsNotNone(box)
            got[s] = page.astype(int)
            self.assertTrue((page[..., :3].max(-1) <= page[..., 3].astype(int) + 1).all(), s)           # premultiplied: no colour brighter than it is seen
        names = list(got)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                self.assertGreater(np.abs(got[a] - got[b]).mean(), 0.05, (a, b))

    def test_a_colour_goes_with_a_style(self):
        page, _ = tm.Text('Agni', W, H, 0.16, 'spring', 'comic', '#FF0000', dur=2.0).page(1.0, FPS)
        full = page[page[..., 3] == 255]
        self.assertGreater(int((full[:, 0] > 200).sum()), 200)
        self.assertEqual(int((full[:, 1] > 60).sum()), 0)

    def test_the_file_keeps_the_colour_whole(self):
        page = np.zeros((4, 4, 4), np.uint8)
        page[1, 1] = (100, 50, 0, 128)                        # premultiplied: half seen
        out = tm.straight(page.copy(), (0, 0, 4, 4))
        self.assertTrue(np.allclose(out[1, 1], (199, 100, 0, 128), atol=1), out[1, 1])
        self.assertEqual(int(out[0, 0].sum()), 0)


class TheOldLook(unittest.TestCase):
    timeline = {'width': W, 'height': H, 'fps': '30/1', 'frames': 900, 'duration': 30.0, 'tracks': {}}

    def draw(self, entry, simple='full'):
        with mock.patch('editkaro.common.settings', return_value={'text_animations': simple}):
            return fun.drawing({'id': 'U1', 't': 1.0, 's': 2.0, 'row': None, **entry}, self.timeline, [])

    def test_without_motion_and_style_nothing_changes(self):
        got = self.draw({'kind': 'joke', 'text': 'Kal exam hai'})
        self.assertNotIn('tm', got)
        self.assertNotIn('style', got)
        self.assertEqual(got['motion'], 'pop')
        got = self.draw({'kind': 'joke', 'text': 'Kal exam hai', 'motion': 'rise'})                      # (one of the movements of before)
        self.assertNotIn('tm', got)

    def test_simple_is_the_way_back(self):
        got = self.draw({'kind': 'joke', 'text': 'Kal exam hai', 'motion': 'swing', 'style': 'comic'}, 'simple')
        self.assertNotIn('tm', got)
        plain = self.draw({'kind': 'joke', 'text': 'Kal exam hai'}, 'simple')
        a = list(fd.frames({**got, 'dur': 0.5}, W, H, FPS))
        b = list(fd.frames({**plain, 'dur': 0.5}, W, H, FPS))
        self.assertTrue(all(np.array_equal(x, y) for x, y in zip(a, b)))          # an unknown name pops, exactly as before

    def test_a_new_style_with_a_movement_of_before(self):
        got = self.draw({'kind': 'joke', 'text': 'Kal exam hai', 'style': 'comic', 'motion': 'wobble'})
        self.assertEqual((got['style'], got['motion'], got['tm']), ('comic', 'wobble', tm.V))
        pics = list(fd.frames(got, W, H, FPS))
        self.assertIsNotNone(seen(pics[30]))

    def test_the_words_of_a_friend_keep_his_colour(self):
        got = self.draw({'kind': 'words', 'list': [[0, 1, 'HAAN']], 'who': 'friend', 'motion': 'spring'})
        self.assertEqual(got['colour'], fun.WHO['friend'])


class TitlesAndBars(unittest.TestCase):
    timeline = TheOldLook.timeline

    def draw(self, **entry):
        return fun.drawing({'id': 'U1', 't': 1.0, 's': 3.0, 'row': None, **entry}, self.timeline, [])

    def test_a_title_with_a_small_line_above(self):
        j = self.draw(kind='title', text='Kishkindha', kicker='Episode 4', motion='corners', style='poster')
        pics = list(fd.frames(j, W, H, FPS))
        with_, without = seen(pics[45]), seen(list(fd.frames({**j, 'kicker': None}, W, H, FPS))[45])
        self.assertLess(with_[1], without[1] - 8)
        self.assertEqual(len(pics), 90)

    def test_the_small_line_never_touches_the_title(self):
        """Found on 27 Dec 2026: one of the fonts is higher than it says, and the small line stood on its letters."""
        for style in tm.STYLES:
            job = {'dur': 2.0, 'cx': 0.5, 'cy': 0.45, 'h': 0.09, 'style': style, 'text': 'Setu ban gaya', 'kicker': 'Ab Hanuman'}
            page = list(tm.pages(job, 1280, 720, 10))[10][0]
            rows = np.where((page[..., 3] > 160).any(1))[0]
            air = [int(b - a - 1) for a, b in zip(rows, rows[1:]) if b - a > 1]
            self.assertEqual(len(air), 1, style)
            self.assertGreaterEqual(air[0], 8, style)
            self.assertLessEqual(2 * max(0.45 * 720 - rows[0], rows[-1] - 0.45 * 720), 720 * tm.size_of(job['text'], 1280, 720, 0.09, style, job['kicker'])[1] + 2, style)

    def test_only_a_title_with_a_small_line_is_drawn_again_when_its_place_changes(self):
        with_, without = ({'text': 'Setu', **more} for more in ({'kicker': 'Ab Hanuman'}, {}))
        old = [fd.signature(j, W, H, FPS) for j in (with_, without)]
        with mock.patch.object(tm, 'KICKER_GAP', 0.3):
            new = [fd.signature(j, W, H, FPS) for j in (with_, without)]
        self.assertEqual([a == b for a, b in zip(old, new)], [False, True])

    def test_the_picture_closes_behind_a_title_and_opens_again(self):
        pics = list(fd.frames(self.draw(kind='title', text='Lanka', bars=True, motion='cinema', style='cinema'), W, H, FPS))
        corner = [int(p[5, 5, 3]) for p in pics]
        middle = [int(p[H // 2 - 4, 5, 3]) for p in pics]
        self.assertEqual((middle[0], middle[45], middle[-1]), (0, 168, 0))
        self.assertEqual(corner[45], 168)

    def test_a_title_never_lies_on_his_webcam(self):
        cam = {'x': int(0.80 * W), 'y': int(0.34 * H), 'w': int(0.19 * W), 'h': int(0.34 * H)}
        t = {**self.timeline, 'gaming': {'webcam': cam}, 'tracks': {'V1': [], 'V2': []}}
        for style in ('poster', 'comic', 'bold'):
            j = fun.drawing({'id': 'U1', 't': 1.0, 's': 3.0, 'row': None, 'kind': 'title', 'text': 'Kishkindha ka yuddh', 'style': style, 'motion': 'corners'}, t, [])
            page = list(fd.frames(j, W, H, FPS))[45]
            on_him = page[cam['y']:cam['y'] + cam['h'], cam['x']:cam['x'] + cam['w'], 3] > 60
            self.assertLess(on_him.mean(), 0.01, style)      # (the end of a long shadow may touch the corner of its box)

    def test_single_words_have_a_soft_shadow_and_never_a_black_edge(self):
        j = {'id': 'W1', 't': 1.0, 's': 1.2, 'row': None, 'kind': 'words', 'list': [(0.0, 1.2, 'LANKA')], 'who': 'you'}
        for more in ({'motion': 'spring'}, {'motion': 'spring', 'style': 'comic'}, {'style': 'poster'}):
            job = fun.drawing({**j, **more}, self.timeline, [])
            self.assertEqual(job.get('style'), 'bold', more)
        self.assertEqual(fun.drawing({**j, 'style': 'glow'}, self.timeline, [])['style'], 'glow')
        under, face, _ = tm.pieces('LANKA', W, H, 0.12, 'bold')[0][0]['under'], tm.pieces('LANKA', W, H, 0.12, 'bold')[0][0]['face'], 0
        self.assertLessEqual(int(under[..., 3].max()), 216)         # a shadow lets the picture through; a line round the letters does not
        self.assertEqual(int(face[..., 3].max()), 255)

    def test_film_bars_as_a_look(self):
        self.assertIn('bars', fs.LOOKS)
        for text in (None, 'Main aa raha hoon'):
            pics = list(fd.frames(self.draw(kind='look', look='bars', text=text), W, H, FPS))
            p = pics[45]
            self.assertEqual((int(p[3, 200, 3]), int(p[H - 3, 200, 3]), int(p[H // 3, 200, 3])), (255, 255, 0))
            self.assertEqual(int(p[3, 200, :3].sum()), 0)

    def test_a_text_on_a_picture_that_stands_still(self):
        still = np.full((H, W, 3), 90, np.uint8)
        out = list(tm.on((still for _ in range(60)), job('spring', 'comic', dur=2.0), W, H, FPS))
        self.assertEqual(len(out), 60)
        self.assertTrue(np.array_equal(out[0], still) or np.abs(out[0].astype(int) - 90).max() > 0)
        self.assertGreater(np.abs(out[30].astype(int) - 90).max(), 100)
        self.assertEqual(int(still.min()), 90)                # (the picture itself is never painted on)
        self.assertEqual(int(still.max()), 90)


class TheCheck(unittest.TestCase):
    def test_what_is_told(self):
        def j(i, t, **x):
            return {'id': f'U{i}', 't': t, 's': 2.6, 'kind': 'joke', 'text': 'Ram Ram', **x}
        problems, notes = tm.check([j(1, 5, motion='sprong'), j(2, 9, style='pretty')])
        self.assertEqual(len(problems), 2)
        problems, notes = tm.check([j(1, 5, motion='open'), j(2, 30, motion='open')])
        self.assertFalse(problems)
        self.assertIn('again', notes[0])
        self.assertFalse(tm.check([j(1, 5, motion='open', running=True), j(2, 30, motion='open', running=True)])[1])
        notes = tm.check([j(k, 20 * k, motion=m) for k, m in enumerate(('swing', 'wave', 'sides'))])[1]
        self.assertTrue(any('big movement' in x for x in notes))
        notes = tm.check([j(1, 5, motion='letters', s=1.2, text='raat ke baarah baje kal pariksha hai yaad aaya')])[1]
        self.assertTrue(any('stands still' in x for x in notes))

    def test_the_editor_reads_every_name(self):
        text = ' '.join(tm.lines())
        for k in (*tm.MOVES, *tm.STYLES):
            self.assertIn(k, text)
        self.assertEqual(set(tm.WHAT), set(tm.MOVES))
        self.assertEqual(set(tm.STYLE_WHAT), set(tm.STYLES))
        for r in fun.moments():                               # the table of moments names only what there is
            for word in str(r.get('text') or '').split():
                self.assertIn(word, {**tm.MOVES, **tm.STYLES}, r['moment'])

    def test_a_name_of_its_own_for_the_setting(self):
        from editkaro import common
        self.assertEqual(common.DEFAULT_SETTINGS['text_animations'], 'full')
        self.assertIs(common.DEFAULT_SETTINGS['text_motion'], True)   # (the pop-ups' own switch since 0.8.0)

    def test_the_fonts_come_with_their_licence(self):
        home = Path(tm.__file__).resolve().parents[1] / 'assets' / 'fonts'
        for name in (*tm.FONTS.values(), 'OFL-Bangers.txt', 'LICENSE-LuckiestGuy.txt'):
            self.assertTrue((home / name).exists(), name)
        read = (home / 'README.md').read_text(encoding='utf-8')
        for name in tm.FONTS.values():
            self.assertIn(name, read)


if __name__ == '__main__':
    unittest.main()
