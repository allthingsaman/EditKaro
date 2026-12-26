"""EK-029, which of two recordings is seen: the screen while something happens there, the face for the rest, one steady corner,
nothing private readable, and what he asks for stays. Made-up pictures and lines: the right answer is known."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import alongside as al
from editkaro import screenlook as sl
from editkaro import seen, sidebyside, storyboard
from editkaro import twoviews as tv
from editkaro import whotalks as wt
from editkaro.arrange import order_words
from editkaro.common import ROOT, load_json, save_json

FFMPEG = shutil.which('ffmpeg')
TABLE = order_words(ROOT / 'data' / 'look_words.txt')
W, H = 1920, 1080
CAM = {'width': W, 'height': H}


def screen(seconds, happens=(), ink=None):
    """A Screen where in each (from, to, box) something small changes in every picture; a box of the whole width: a new page."""
    n = int(seconds * sl.FPS)
    ch = np.zeros((n, sl.ROWS, sl.COLS), bool)
    for a, b, (x0, y0, x1, y1) in happens:
        for k in range(int(a * sl.FPS), int(b * sl.FPS)):
            ch[k, int(y0 * sl.ROWS):int(np.ceil(y1 * sl.ROWS)), int(x0 * sl.COLS):int(np.ceil(x1 * sl.COLS))] = True
            if x1 - x0 < 0.9:                           # (somewhere else in the box each time, as a mouse and letters are)
                ch[k] &= (np.indices((sl.ROWS, sl.COLS)).sum(axis=0) + k) % 4 == 0
    rows = np.zeros((n // (2 * sl.FPS) + 1, sl.ROWS, sl.COLS), np.uint8)
    for x0, y0, x1, y1 in ink or []:
        rows[:, int(y0 * sl.ROWS):int(np.ceil(y1 * sl.ROWS)), int(x0 * sl.COLS):int(np.ceil(x1 * sl.COLS))] = 40
    return sl.Screen({'ch': ch, 'ink': rows, 'keys': [0]})


def project(pieces, kind='tutorial', shift=0.0, second=400.0, folder='C:/v', names=None, size=(W, H), beside=None):
    """(timeline, project) with these pieces of the first recording [(second, frames)] at 30 pictures a second, both lined up."""
    v1, f = [], 0
    for s, n in pieces:
        v1.append({'media': 'a', 'src_in': s, 'src_out': s + n / 30, 'rec_f': f, 'len_f': n, 'rec_in': f / 30, 'rec_range': [s, s + n / 30]})
        f += n
    tog = {'kind': kind, 'shift': shift, 'speed': 1.0, 'names': names,
           'second': {'path': beside or f'{folder}/screen.mp4', 'name': 'screen.mp4', 'fps': '30/1', 'duration': second, 'width': size[0],
                      'height': size[1], 'audio_tracks': 1}}
    pj = {'sources': [{'path': f'{folder}/camera.mp4', 'name': 'camera.mp4'}], 'together': tog, 'fps': '30/1'}
    tl = {'version': 1, 'fps': '30/1', 'width': size[0], 'height': size[1], 'frames': f, 'duration': f / 30, 'markers': [],
          'media': {'a': {'path': f'{folder}/camera.mp4', 'fps': '30/1', 'duration': 400.0, 'kind': 'raw', 'width': size[0], 'height': size[1]}},
          'tracks': {'V1': v1, 'A1': [dict(i) for i in v1], 'V2': [], 'V3': [], 'A2': [], 'A3': []}}
    return tl, pj


def lines(*rows):
    """(words, units) from ("what is said", from, to): the lines of the clean cut without a transcript."""
    words, us = [], []
    for n, (text, a, b) in enumerate(rows, 1):
        ws = []
        for w in text.split():
            ws.append(len(words))
            words.append({'w': w, 's': a, 'e': b})
        us.append({'n': n, 'ws': ws, 'a': a, 'b': b})
    return words, us


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.pdir = Path(d.name) / 'p'
        self.pdir.mkdir()

    def lay(self, tl, pj, said, scr, marks=None, **answers):
        """The views of a tutorial whose lines and screen are made up."""
        save_json(self.pdir / 'project.json', pj)
        if answers:
            save_json(self.pdir / 'views.json', answers)
        with mock.patch.object(tv, 'units', side_effect=lambda *a: said()), mock.patch.object(sl, 'load', return_value=scr), \
                mock.patch.object(sl, 'run', return_value=scr), \
                mock.patch.object(tv, 'face_of', return_value=(0.5, 0.4, 0.3)), \
                mock.patch('editkaro.reader.line_marks', return_value=marks or {}):
            al.lay(self.pdir, pj, tl)
        return tl['together']['views']


LESSON = lambda: lines(  # noqa: E731
    ('Namaste dosto aaj hum Hanuman wali website banayenge', 0, 6),
    ('Sabse pehle yahan login par click karo', 6, 11),
    ('phir naam likho', 11, 16),
    ('aur password bhi', 16, 22),
    ('Mujhe lagta hai yeh sabse achhi website hai', 22, 30),
    ('ab settings mein jao', 30, 36),
    ('ho gaya', 36, 42),
    ('Dhanyavaad milte hain agle video mein', 42, 48))
WORK = [(6, 16, (0.1, 0.1, 0.35, 0.35)), (17, 21, (0.1, 0.5, 0.3, 0.6)), (30, 40, (0.5, 0.2, 0.8, 0.4))]


class Tutorial(Base):
    def test_what_is_seen_when(self):
        tl, pj = project([(0.0, 48 * 30)])
        rows = self.lay(tl, pj, LESSON, screen(60, WORK))
        fps = 30
        self.assertEqual([(c['f0'] // fps, c['view']) for c in rows], [(0, 'first'), (6, 'corner'), (22, 'first'), (30, 'corner'), (42, 'first')])
        self.assertEqual([c['why'] for c in rows][::2], ['the opening', 'you say what you think ("Mujhe lagta")', 'the goodbye'])
        self.assertIn('click', rows[1]['why'])
        self.assertEqual(rows[0]['f0'], 0)
        self.assertEqual(rows[-1]['f1'], tl['frames'])

    def test_hindi_and_english_words_too(self):
        for text in ('यहाँ क्लिक करना है', 'now you can see here the menu', 'yaha pe dekh sakte ho'):
            words, us = lines((text, 0, 4))
            from editkaro.arrange import said
            self.assertTrue(any(said(words, us[0]['ws'], TABLE, k) for k in ('show', 'point')), text)
        words, us = lines(('har baar Ravan jeetna chahta tha lekin nahi jeeta', 0, 4))
        self.assertFalse(any(said(words, us[0]['ws'], TABLE, k) for k in ('show', 'point', 'me')))

    def test_a_joke_the_reader_marked(self):
        """The reader's mark comes after the cut: the views laid again show the face there."""
        tl, pj = project([(0.0, 48 * 30)])
        calm = screen(60, [(6, 12, (0.1, 0.1, 0.3, 0.3)), (30, 40, (0.5, 0.2, 0.8, 0.4))])
        self.lay(tl, pj, LESSON, calm)
        before = tv.view_at(tl, 17 * 30)
        rows = self.lay(tl, pj, LESSON, calm, marks={4: ('punchline', '')})
        now = tv.view_at(tl, 17 * 30)
        self.assertEqual(now['view'], 'first')
        self.assertEqual(now['why'], 'a joke')
        self.assertNotEqual(before.get('why'), 'a joke')
        self.assertTrue(rows)

    def test_no_view_is_shorter_than_three_seconds(self):
        rng = np.random.default_rng(4)
        for seed in range(6):
            t, rows, happens = 0.0, [], []
            while t < 170:
                n = float(rng.uniform(0.6, 7))
                rows.append((str(rng.choice(['click karo', 'mujhe lagta hai', 'aur phir', 'yahan dekho', 'Sita ne kaha'])), t, t + n))
                if rng.random() < 0.4:
                    x, y = rng.uniform(0, 0.7, 2)
                    happens.append((t, t + n, (x, y, x + 0.2, y + 0.2)))
                t += n
            cuts, left = [], int(t * 30)
            while left:
                n = min(left, int(rng.integers(20, 300)))
                cuts.append((sum(c[1] for c in cuts) / 30, n))
                left -= n
            tl, pj = project(cuts)
            got = self.lay(tl, pj, lambda: lines(*rows), screen(t + 5, happens))
            self.assertTrue(all(c['f1'] - c['f0'] >= tv.LEAST_S * 30 for c in got), [(c['f0'], c['f1'], c['view']) for c in got])
            self.assertEqual([c['f1'] for c in got[:-1]], [c['f0'] for c in got[1:]])         # no gap, nothing twice

    def test_the_corner_stays(self):
        """He never jumps from corner to corner for a moment of work there; a corner that is worked in is not his."""
        tl, pj = project([(0.0, 100 * 30)])
        said = lambda: lines(('Namaste dosto', 0, 5), *[('click karo', 5 + 10 * k, 15 + 10 * k) for k in range(9)], ('Dhanyavaad', 95, 100))  # noqa: E731
        low = (0.75, 0.7, 0.98, 0.95)
        short = self.lay(tl, pj, said, screen(110, [(5, 95, (0.3, 0.1, 0.6, 0.4)), (40, 41, low)]))
        self.assertEqual(len({c.get('corner') for c in short if c['view'] == 'corner'}), 1)
        long = self.lay(tl, pj, said, screen(110, [(5, 95, low)]))
        self.assertEqual({c.get('corner') for c in long if c['view'] == 'corner'}, {'bottom left'})

    def test_no_corner_is_free(self):
        tl, pj = project([(0.0, 48 * 30)])
        rows = self.lay(tl, pj, LESSON, screen(60, [(6, 40, (0.0, 0.0, 0.89, 1.0))], ink=[(0, 0, 1, 1)]))
        self.assertIn('second', [c['view'] for c in rows])
        self.assertIn('no corner is free', next(c['why'] for c in rows if c['view'] == 'second'))

    def test_the_screen_was_not_recorded_there(self):
        tl, pj = project([(0.0, 48 * 30)], shift=20.0)
        rows = self.lay(tl, pj, LESSON, screen(60, [(0, 40, (0.1, 0.1, 0.35, 0.35))]))
        self.assertTrue(all(c['view'] == 'first' for c in rows if c['f1'] <= 20 * 30))
        for it in tl['tracks']['O1']:
            self.assertGreaterEqual(it['src_in'], 0)

    def test_auto_views_off(self):
        """The way back: lined up, everything on its track, nothing chosen."""
        tl, pj = project([(0.0, 48 * 30)])
        from editkaro.common import settings
        with mock.patch.object(tv, 'settings', return_value={**settings(), 'auto_views': False}):
            rows = self.lay(tl, pj, LESSON, screen(60, WORK))
        self.assertEqual([c['view'] for c in rows], ['first'])
        self.assertTrue(all(it['enabled'] is False for tr in ('O1', 'OA') for it in tl['tracks'][tr]))
        self.assertNotIn('O2', tl['tracks'])


class HisRules(Base):
    """EK-035: a rule of his says which one is seen, inside the limits; what he asks for in one place is stronger."""

    def ruled(self, rules, *args, **kw):
        with mock.patch('editkaro.rulefacts.view_rules', return_value=rules):
            return self.lay(*args, **kw)

    def test_the_corner_he_likes(self):
        tl, pj = project([(0.0, 48 * 30)])
        self.assertEqual({c['corner'] for c in self.lay(tl, pj, LESSON, screen(60, WORK)) if c['view'] == 'corner'}, {'bottom right'})
        rows = self.ruled({'corner': ('bottom left', 'R15')}, tl, pj, LESSON, screen(60, WORK))
        small = [c for c in rows if c['view'] == 'corner']
        self.assertEqual({(c['corner'], c.get('rule')) for c in small}, {('bottom left', 'R15')})
        self.assertIn('(your rule R15)', ' '.join(e[1] for e in tv.events(tl)))
        rows = self.ruled({'corner': ('top left', 'R15')}, tl, pj, LESSON, screen(60, [(6, 40, (0.0, 0.0, 0.3, 0.35))]))
        self.assertNotIn('top left', {c.get('corner') for c in rows})                # he works there: still not over it
        self.assertFalse(any(c.get('rule') for c in rows))
        rows = self.ruled({'corner': ('bottom left', 'R15')}, tl, pj, LESSON, screen(60, WORK), corner='top right')
        self.assertEqual({c['corner'] for c in rows if c['view'] == 'corner'}, {'top right'})      # (asked for in this video)

    def test_never_small_over_his_screen(self):
        tl, pj = project([(0.0, 48 * 30)])
        rows = self.ruled({'corner': ('none', 'R15')}, tl, pj, LESSON, screen(60, WORK))
        self.assertEqual([(c['view'], c.get('rule')) for c in rows], [('first', None), ('second', 'R15'), ('first', None), ('second', 'R15'), ('first', None)])
        self.assertNotIn('no corner is free', ' '.join(c['why'] for c in rows))

    def test_his_size_in_the_corner(self):
        tl, pj = project([(0.0, 48 * 30)])
        self.ruled({'corner_size': (0.42, 'R15')}, tl, pj, LESSON, screen(60, WORK))
        it = next(x for x in tl['tracks']['O2'] if x['enabled'])
        _, y0, _, y1 = sidebyside.seen_at(it['box'], CAM, W, H)
        self.assertAlmostEqual(y1 - y0, 0.42, places=2)

    def test_the_screen_where_he_wants_no_face(self):
        tl, pj = project([(0.0, 48 * 30)])
        rows = self.ruled({'face_off': {'opinion': 'R16', 'goodbye': 'R17'}}, tl, pj, LESSON, screen(60, WORK))
        self.assertEqual([c['view'] for c in rows], ['first', 'corner'])
        rows = self.ruled({'face_off': {'opening': 'R16'}}, tl, pj, LESSON, screen(60, WORK))
        self.assertEqual((rows[0]['view'], rows[0]['rule'], rows[1]['view']), ('corner', 'R16', 'first'))
        tv.tell(self.pdir, tl, 'first', 1.0, 5.0)
        self.assertIn('first', [c['view'] for c in self.ruled({'face_off': {'opening': 'R16'}}, tl, pj, LESSON, screen(60, WORK)) if c['f0'] < 150])

    def test_every_view_stays_longer(self):
        tl, pj = project([(0.0, 48 * 30)])
        plain = self.lay(tl, pj, LESSON, screen(60, WORK))
        rows = self.ruled({'hold_s': (8.0, 'R18')}, tl, pj, LESSON, screen(60, WORK))
        self.assertGreaterEqual(min(c['f1'] - c['f0'] for c in rows), 8 * 30 - round(tv.SNAP_S * 30))
        self.assertLess(min(c['f1'] - c['f0'] for c in plain), 8 * 30)
        self.assertTrue(any(c.get('rule') == 'R18' for c in rows))
        self.assertEqual([c['f1'] for c in rows[:-1]], [c['f0'] for c in rows[1:]])


class OnTheTracks(Base):
    def test_a_cut_hits_both(self):
        """After the cut, in every view, both recordings show the same moment."""
        tl, pj = project([(0.0, 300), (14.0, 400), (31.0, 500)], shift=-3.0)
        self.lay(tl, pj, LESSON, screen(60, [(a + 3, b + 3, x) for a, b, x in WORK]))
        for tr in ('O1', 'O2'):
            self.assertEqual(sum(it['len_f'] for it in tl['tracks'][tr]), tl['frames'])
        for f in range(5, tl['frames'], 37):
            t = tv.raw_at(tl, f)
            o1 = next(it for it in tl['tracks']['O1'] if it['rec_f'] <= f < it['rec_f'] + it['len_f'])
            self.assertAlmostEqual(o1['src_in'] + (f - o1['rec_f']) / 30, t + 3.0, places=3)
            o2 = next(it for it in tl['tracks']['O2'] if it['rec_f'] <= f < it['rec_f'] + it['len_f'])
            self.assertAlmostEqual(o2['src_in'] + (f - o2['rec_f']) / 30, t, places=3)
            view = tv.view_at(tl, f)['view']
            self.assertEqual((o1['enabled'], o2['enabled']), {'first': (False, False), 'corner': (True, True), 'second': (True, False)}[view])

    def test_the_corner_box(self):
        for face in ((0.5, 0.4, 0.3), (0.2, 0.5, 0.12), (0.85, 0.3, 0.6), None):
            for m in (CAM, {'width': 1080, 'height': 1920}, {'width': 1440, 'height': 1080}):
                for corner in sidebyside.CORNERS:
                    x0, y0, x1, y1 = sidebyside.seen_at(sidebyside.corner_box(face, m, W, H, corner), m, W, H)
                    self.assertAlmostEqual(y1 - y0, sidebyside.CORNER_H, places=2)
                    self.assertAlmostEqual((x1 - x0) * W / ((y1 - y0) * H), sidebyside.CORNER_SHAPE, delta=0.03)
                    self.assertAlmostEqual(1 - x1 if 'right' in corner else x0, sidebyside.CORNER_IN * H / W, places=3)
                    self.assertAlmostEqual(1 - y1 if 'bottom' in corner else y0, sidebyside.CORNER_IN, places=3)
                for side, (a, b) in (('left', (0, 0.5)), ('right', (0.5, 1))):
                    x0, y0, x1, y1 = sidebyside.seen_at(sidebyside.half_box(face, m, W, H, side), m, W, H)
                    self.assertAlmostEqual(x0, a, places=3)
                    self.assertAlmostEqual(x1, b, places=3)
                    self.assertAlmostEqual(y1 - y0, 1.0, delta=0.01)

    def test_the_blur_behind_him_only_where_he_is_seen(self):
        """EK-022: the room is blurred only where the camera is seen: large or in the corner, not under the screen alone."""
        tl, pj = project([(0.0, 48 * 30)])
        self.lay(tl, pj, LESSON, screen(60, WORK), show=[{'a': 8.0, 'b': 14.0, 'view': 'second'}])
        see = [s for _, _, spans in seen.shown_pieces(tl) for s in spans]
        self.assertEqual(see, [[0, 240], [420, 1440]])


class Closer(Base):
    def test_where_he_works(self):
        tl, pj = project([(0.0, 48 * 30)])
        self.lay(tl, pj, LESSON, screen(60, WORK))
        zs = tl['together']['closer']
        self.assertTrue(zs)
        for z in zs:
            self.assertTrue(1.25 <= 1 / z['w'] <= 1.61)
            self.assertGreaterEqual(z['f1'] - z['f0'], 2 * 30)
            self.assertEqual(tv.view_at(tl, z['f0'])['view'], 'corner')
            self.assertTrue(z['w'] / 2 - 1e-6 <= z['x'] <= 1 - z['w'] / 2 + 1e-6 and z['w'] / 2 - 1e-6 <= z['y'] <= 1 - z['w'] / 2 + 1e-6)
        inside = zs[0]                                  # the work of the first stretch is in the closer picture
        self.assertLessEqual(inside['x'] - inside['w'] / 2, 0.1 + 0.03)
        for it in tl['tracks']['O1']:                   # one smooth way: where one clip ends the next goes on
            for z in zs:
                if it['rec_f'] == z['f0'] and it['enabled']:
                    self.assertIn('keys', it['closer'])

    def test_not_under_him(self):
        """What he works on in his own corner is moved away from him, or the picture stays whole."""
        face = (0.75, 0.68, 0.98, 0.98)
        for box in ((0.7, 0.7, 0.95, 0.9), (0.5, 0.5, 0.75, 0.75), (0.1, 0.1, 0.2, 0.2), (0.72, 0.1, 0.99, 0.5)):
            got = tv._frame_for(box, face)
            if not got:
                continue
            x, y, w = got
            t = [(box[0] - x) / w + 0.5, (box[1] - y) / w + 0.5, (box[2] - x) / w + 0.5, (box[3] - y) / w + 0.5]
            ix, iy = min(t[2], face[2]) - max(t[0], face[0]), min(t[3], face[3]) - max(t[1], face[1])
            self.assertLessEqual(max(0, ix) * max(0, iy) / ((t[2] - t[0]) * (t[3] - t[1])), 0.051)
        self.assertIsNone(tv._frame_for((0.85, 0.85, 0.99, 0.99), face))

    def test_no_word_is_cut_at_its_sides(self):
        ink = np.zeros((sl.ROWS, sl.COLS), np.uint8)
        ink[8:12, 2:8] = 30                             # words on the left, reaching into the picture around the work
        box = (0.3, 0.3, 0.6, 0.5)
        plain, moved = tv._frame_for(box, None), tv._frame_for(box, None, ink)
        self.assertGreater(tv._cuts(ink, *plain), 0)
        self.assertEqual(tv._cuts(ink, *moved), 0)
        self.assertLessEqual(moved[0] - moved[2] / 2, box[0] + 0.011)       # the work is still in it
        self.assertGreaterEqual(moved[0] + moved[2] / 2, box[2] - 0.011)

    def test_a_message_is_not_his_work(self):
        spot = (0.72, 0.05, 0.98, 0.2)
        scr = screen(20, [(5, 9, spot)])
        base, cell = [{'src_in': 0.0, 'rec_f': 0, 'len_f': 600}], {'f0': 0, 'f1': 600, 'view': 'second'}
        self.assertTrue(tv.closer(cell, scr, base, 30.0, None))
        quiet = scr.without([(4.8, 9.2, spot)])
        self.assertEqual(tv.closer(cell, quiet, base, 30.0, None), [])
        self.assertEqual(quiet.share(4, 10), 0.0)
        self.assertGreater(scr.share(4, 10), 0.5)       # (the first one is as it was)

    def test_a_new_page_is_seen_whole(self):
        got = tv.closer({'f0': 0, 'f1': 600, 'view': 'second'}, screen(20, [(1, 19, (0.2, 0.2, 0.4, 0.4)), (8, 8.4, (0, 0, 1, 1))]),
                        [{'src_in': 0.0, 'rec_f': 0, 'len_f': 600}], 30.0, None)
        self.assertEqual(len(got), 2)
        self.assertLessEqual(got[0]['f1'], 8 * 30)      # (what is closer on the old page is not shown on the new one)
        self.assertGreaterEqual(got[1]['f0'], 7.9 * 30)

    def test_a_page_that_opened_in_a_cut(self):
        """A sentence was cut out, and in it another page opened: the picture doesn't glide there, and nothing of the old place is shown."""
        scr = screen(40, [(0, 10, (0.6, 0.6, 0.8, 0.8)), (15, 15.4, (0, 0, 1, 1)), (20, 30, (0.1, 0.1, 0.3, 0.3))])
        base = [{'src_in': 0.0, 'rec_f': 0, 'len_f': 300}, {'src_in': 20.0, 'rec_f': 300, 'len_f': 300}]
        cell = {'f0': 0, 'f1': 600, 'view': 'second'}
        self.assertEqual([(p['f0'], p['f1']) for p in tv.pages(cell, scr, base, 30.0)], [(0, 300), (300, 600)])
        same = screen(40, [(0, 10, (0.6, 0.6, 0.8, 0.8)), (20, 30, (0.1, 0.1, 0.3, 0.3))])
        self.assertEqual(len(tv.pages(cell, same, base, 30.0)), 1)
        tl, pj = project([(0.0, 300), (20.0, 300)])
        self.lay(tl, pj, lambda: lines(('yahan click karo', 0, 5), ('yahan click karo', 5, 10), ('ab yahan click karo', 10, 15), ('aur yahan', 15, 20)), scr)
        for it in tl['tracks']['O1']:
            keys = (it.get('closer') or {}).get('keys')
            if keys:
                ends = [sidebyside.window(keys, float(it['src_in']) + s) for s in (0.0, it['len_f'] / 30)]
                for x, y, w in ends:
                    self.assertTrue(x > 0.5 if it['rec_f'] < 300 else x < 0.5, (it['rec_f'], x))

    def test_the_way_there_is_smooth(self):
        keys = tv.path_keys([{'f0': 60, 'f1': 200, 'x': 0.4, 'y': 0.4, 'w': 0.7}, {'f0': 200, 'f1': 300, 'x': 0.6, 'y': 0.5, 'w': 0.7}],
                            {'f0': 0, 'f1': 400}, 30.0)
        ws = np.array([sidebyside.window(keys, f) for f in range(0, 400)])
        self.assertLess(np.abs(np.diff(ws, axis=0)).max(), 0.035)
        self.assertEqual(tuple(ws[30]), (0.5, 0.5, 1.0))
        self.assertAlmostEqual(ws[120][2], 0.7)
        self.assertTrue(((ws[:, 0] - ws[:, 2] / 2 > -1e-6) & (ws[:, 0] + ws[:, 2] / 2 < 1 + 1e-6)).all())


class Private(Base):
    def test_what_is_private(self):
        box = (0.1, 0.1, 0.5, 0.14)
        for text, kind in (('Signed in as laxman@ayodhya.example', 'email'), ('+91 98765 43210', 'phone'), ('4111 1111 1111 1111', 'card'),
                           ('sk-live-Ab12Cd34Ef56Gh78', 'key'), ('Your OTP is 481 902', 'code'), ('API key: 9f8e7d6c5b4a', 'field'),
                           ('a1b2c3d4e5f6a7b8c9d0e1f2', 'key')):
            got = sl.private([(text, box)])
            self.assertEqual([g[0] for g in got], [kind], text)
            self.assertNotIn(text.split()[-1], got[0][1])                   # never written down whole
        for text in ('Ramayan 1987, episode 42', 'Change password', 'Version 12.5.1', 'www.ayodhya.example/ram', 'Total 1,250.00',
                     'Password ••••••••', '25 Dec 2026 10:45'):
            self.assertEqual(sl.private([(text, box)]), [], text)
        got = sl.private([('Phone', (0.1, 0.3, 0.2, 0.33)), ('Access token', (0.1, 0.5, 0.2, 0.53)), ('88h2k19s', (0.3, 0.5, 0.4, 0.53))])
        self.assertEqual([(g[0], round(g[2][0], 1)) for g in got], [('field', 0.3)])
        got = sl.private([('API key', (0.1, 0.5, 0.2, 0.53)), ('sk-ayodhya-8f3k2m9q7x4b', (0.3, 0.5, 0.6, 0.53))])
        self.assertEqual([g[0] for g in got], ['key'])  # one thing, said once
        self.assertEqual(sl.masked('OTP 481 902', 'code'), '')

    def test_what_stands_in_a_message_is_one_thing_with_it(self):
        scr = screen(30)
        for t in (10, 14):
            scr.ch[t * sl.FPS, 1:5, 36:47] = True
        scr = sl.Screen({'ch': scr.ch, 'ink': scr.ink, 'keys': [0, 11 * sl.FPS]})
        seen = iter([[], [('OTP 481 902', (0.78, 0.08, 0.95, 0.12))]])
        got = sl.find(scr, lambda t: np.zeros((400, 800, 3), np.uint8), lambda img: next(seen))
        self.assertEqual([(g['id'], g['kind'], g['text']) for g in got], [('E1', 'message', 'with a one-time code')])

    def test_how_long_it_stands_there(self):
        """From the page that brought it to the page that took it away; a scroll in between: both places."""
        scr = screen(30, [(5, 5.2, (0, 0, 1, 1)), (12, 12.2, (0, 0, 1, 1))])
        scr.keys = [30]
        got = sl.find(scr, lambda t: np.zeros((1080, 1920, 3), np.uint8), lambda img: [('ram@ayodhya.example', (0.1, 0.1, 0.4, 0.2))])
        self.assertEqual(len(got), 1)
        a, b, _ = got[0]['spots'][0]
        self.assertAlmostEqual(a, 5.0 - sl.BEFORE_S, delta=0.25)
        self.assertAlmostEqual(b, 12.0 + sl.BEFORE_S, delta=0.25)

    def test_a_message_that_pops_up(self):
        scr = screen(30)
        spot = (0.72, 0.8, 0.98, 0.96)
        for t in (10, 14):
            scr.ch[t * sl.FPS, int(0.8 * sl.ROWS):int(np.ceil(0.96 * sl.ROWS)), int(0.72 * sl.COLS):int(np.ceil(0.98 * sl.COLS))] = True
        scr = sl.Screen({'ch': scr.ch, 'ink': scr.ink, 'keys': [0]})
        got = sl.messages(scr)
        self.assertEqual(len(got), 1)
        x0, y0, x1, y1 = got[0][2]
        self.assertTrue(x0 <= spot[0] + 0.011 and y0 <= spot[1] and x1 >= spot[2] - 0.011 and y1 >= spot[3] - 0.02)
        self.assertAlmostEqual(got[0][0], 10, delta=0.3)
        self.assertGreaterEqual(got[0][1], 14)

    def test_blurred_until_he_says_it_is_fine(self):
        tl, pj = project([(0.0, 48 * 30)])
        (self.pdir / 'alongside').mkdir()
        save_json(self.pdir / 'alongside' / 'private.json', {'items': [{'id': 'E1', 'kind': 'email', 'text': 'la...@ayodhya.example',
                                                                         'spots': [[8.0, 12.0, [0.1, 0.1, 0.4, 0.2]], [24.0, 26.0, [0.1, 0.1, 0.4, 0.2]]]}]})
        self.lay(tl, pj, LESSON, screen(60, WORK))
        hidden = [it for it in tl['tracks']['O1'] if (it.get('closer') or {}).get('hide')]
        self.assertEqual(sum(it['len_f'] for it in hidden), 6 * 30)          # (also where the screen is switched off: D shows it blurred)
        self.assertEqual([(p['id'], p['f0'], p['f1'], p['blurred']) for p in tl['together']['private']], [('E1', 240, 360, True)])
        self.assertTrue(any('blurred' in text and 'E1' in text for _, text, _ in tv.events(tl)))
        self.lay(tl, pj, LESSON, screen(60, WORK), leave=['E1'])
        self.assertFalse(any((it.get('closer') or {}).get('hide') for it in tl['tracks']['O1']))
        self.assertEqual([p['blurred'] for p in tl['together']['private']], [False])

    def test_nobody_can_read_it(self):
        import cv2
        img = np.full((1080, 1920, 3), 255, np.uint8)
        cv2.putText(img, 'laxman@ayodhya', (200, 200), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
        got = sidebyside.shown(img, {'hide': [[1.0, 2.0, [0.09, 0.13, 0.45, 0.21]]]}, 1.5, CAM)
        edges = lambda a: float(np.abs(np.diff(a.astype(int), axis=1)).max())  # noqa: E731
        self.assertGreater(edges(img[140:226, 175:860]), 200)
        self.assertLess(edges(got[140:226, 175:860]), 12)
        self.assertTrue((sidebyside.shown(img, {'hide': [[1.0, 2.0, [0.09, 0.13, 0.45, 0.21]]]}, 3.0, CAM) == img).all())


class HisWords(Base):
    def test_what_he_asks_for_stays_through_a_new_cut(self):
        tl, pj = project([(0.0, 48 * 30)])
        self.lay(tl, pj, LESSON, screen(60, WORK))
        tv.tell(self.pdir, tl, tv.view_named('me', tl), 12.0, 15.0)
        self.lay(tl, pj, LESSON, screen(60, WORK))
        c = tv.view_at(tl, 13 * 30)
        self.assertEqual((c['view'], c['f0'], c['f1'], c['yours']), ('first', 360, 450, True))
        tl, pj = project([(4.0, 44 * 30)])                                   # four seconds of the start go
        self.lay(tl, pj, LESSON, screen(60, WORK))
        self.assertEqual((tv.view_at(tl, 9 * 30)['f0'], tv.view_at(tl, 9 * 30)['f1']), (240, 330))
        tv.tell(self.pdir, tl, 'auto', 0.0, 44.0)
        self.assertEqual(tv.answers(self.pdir)['show'], [])

    def test_the_words(self):
        tl = {'together': {'kind': 'podcast', 'names': ['Ram', 'Laxman']}}
        for word, view in (('me', 'first'), ('the guest', 'second'), ('show the guest', 'second'), ('Laxman', 'second'), ('ram', 'first'),
                           ('both', 'both'), ('auto', 'auto'), ('only-screen', 'second'), ('screen', 'screen')):
            self.assertEqual(tv.view_named(word, tl), view, word)
        with self.assertRaises(SystemExit):
            tv.view_named('the sky', tl)

    def test_by_beat(self):
        """"Beat 3: keep my face": the storyboard's beat, by its own times."""
        tl, pj = project([(0.0, 48 * 30)])
        self.lay(tl, pj, LESSON, screen(60, WORK))
        d = self.pdir / 'storyboard'
        d.mkdir()
        save_json(d / 'beats.json', {'beats': [{'n': 1, 't': 0.0, 'end': 6.0}, {'n': 2, 't': 6.0, 'end': 7.0}]})
        self.assertEqual(tv.beat_span(self.pdir, tl, 2), (6.0, 8.0))         # (never shorter than two seconds)
        with self.assertRaises(SystemExit):
            tv.beat_span(self.pdir, tl, 9)

    def test_every_beat_says_its_view(self):
        tl, pj = project([(0.0, 48 * 30)])
        self.lay(tl, pj, LESSON, screen(60, WORK))
        got = tv.with_views([{'t': 2.0, 'end': 9.0, 'what': ['Text T1'], 'ids': ['T1']}, {'t': 9.0, 'end': 20.0, 'what': ['x'], 'ids': []}], tl)
        self.assertEqual(got[0]['view'], 'your face, full screen')
        self.assertTrue(got[1]['what'][0].startswith('The view: your screen, you small in the corner (bottom'))
        self.assertNotEqual(storyboard.sig(tl), storyboard.sig({**tl, 'together': {**tl['together'], 'views': []}}))
        self.assertEqual(tv.on_screen(tl, 30)[0], ['his face, full screen'])
        self.assertIsNone(tv.on_screen({'tracks': {}}, 30))


class WhoTalks(unittest.TestCase):
    """A made-up talk: the voices, the faces, the hands and the microphones follow a known order of turns."""

    def talk(self, seconds=240, seed=3, alike=0.2, moves=1.0, mics=None, one=False):
        rng, n = np.random.default_rng(seed), seconds * wt.FPS
        truth, k, w = np.zeros(n, int), 0, 1
        while k < n:
            m = int(rng.uniform(2.5, 15) * wt.FPS)
            truth[k:k + m], w, k = w, 3 - w if not one else w, k + m
        talk = rng.random(n // 15 + 1).repeat(15)[:n] > 0.1
        loud = np.where(talk, -20 + 6 * np.sin(np.arange(n) * 2.1) + rng.normal(0, 3, n), -60).astype(np.float32)

        def body(who):                                  # (a listener nods and scratches too)
            v = rng.gamma(2, 1.0, (n, wt.GRID ** 2 + 1))
            own = (truth == who) & talk
            v[:, 24:28] += moves * np.where(own, np.clip(loud + 28, 0, 20), 0)[:, None] * 0.25
            v[:, -1] = 0.02 * rng.gamma(2, 1.0, n) + 0.03 * moves * own
            return v.astype(np.float32)
        at = np.arange(0.75, seconds - 0.8, wt.PRINT_HOP_S)
        at = at[talk[(at * wt.FPS).astype(int)]]
        base = rng.normal(0, 1, (3, 256))
        who = [base[2] * np.sqrt(alike) + v * np.sqrt(1 - alike) for v in base[:2]]
        p = np.array([who[truth[int(t * wt.FPS)] - 1] for t in at]) + rng.normal(0, 0.8, (len(at), 256))
        e = np.full((n, 2), -20.0) + rng.normal(0, 2, (n, 2))
        if mics:
            e[:, 0] += np.where(truth == 1, mics, 0)
            e[:, 1] += np.where(truth == 2, mics, 0)
        e[~talk] = -60
        got = {'m1': body(1), 'm2': body(2), 'loud': loud, 'mics': e.astype(np.float32), 'apart': np.array(bool(mics and mics >= 12)),
               'prints': (p / np.linalg.norm(p, axis=1, keepdims=True)).astype(np.float32), 'at': at.astype(np.float32), 'faces': np.array([1.0, 0.9])}
        return got, truth, talk

    def right(self, got, truth, talk, told=None):
        who, _, both, how = wt.who_talks(got, [], told)
        self.assertGreater(np.mean(who[talk] == truth[talk]), 0.95, how)
        return both, how

    def test_the_voices_say_when_the_faces_say_whose(self):
        for seed in (3, 8, 11):
            _, how = self.right(*self.talk(seed=seed))
            self.assertEqual(how, 'the two voices, and who moves with each voice')

    def test_the_nearer_camera_hears_its_own_person_louder(self):
        got, truth, talk = self.talk(moves=0.0, mics=4.0)
        _, how = self.right(got, truth, talk)
        self.assertIn('louder', how)

    def test_a_microphone_each(self):
        got, truth, talk = self.talk(mics=14.0)
        got.update(faces=np.array([0.0, 0.0]), prints=np.zeros((0, 1)), at=np.zeros(0))          # (no face and no voice model needed)
        both, how = self.right(got, truth, talk)
        self.assertEqual(how, 'each has a microphone')
        self.assertLess(both.mean(), 0.1)

    def test_not_clear_whose_is_asked_never_guessed(self):
        got, truth, talk = self.talk(moves=0.0)
        with self.assertRaises(wt.CantTell) as e:
            wt.who_talks(got, [])
        t = e.exception.at                              # the moment asked about is a clear one, and his answer settles the whole talk
        self.assertTrue(talk[int(t * wt.FPS)])
        self.assertGreater(len(e.exception.more), 2)
        self.right(got, truth, talk, (t, int(truth[int(t * wt.FPS)])))
        who = wt.who_talks(got, [], (t, 3 - int(truth[int(t * wt.FPS)])))[0]
        self.assertLess(np.mean(who[talk] == truth[talk]), 0.05)

    def test_faces_that_are_not_seen(self):
        got, _, _ = self.talk()
        got['faces'] = np.array([1.0, 0.1])
        self.assertRaises(wt.CantTell, wt.who_talks, got, [])
        got.update(prints=np.zeros((0, 1)), at=np.zeros(0))                  # and without the voice model: no moment to ask about
        with self.assertRaises(wt.CantTell) as e:
            wt.who_talks(got, [])
        self.assertIsNone(e.exception.at)

    def test_only_one_of_them_talks(self):
        got, truth, talk = self.talk(one=True)
        self.assertIsNone(wt.two_voices(got['prints'])[0])
        _, how = self.right(got, truth, talk)
        self.assertIn('only one voice', how)

    def test_the_sound_as_the_model_was_taught_it(self):
        t = np.arange(wt.SR) / wt.SR
        s = wt.sound_shape(0.1 * np.sin(2 * np.pi * 1000 * t))
        self.assertEqual(s.shape, (98, 80))             # 25 ms windows, every 10 ms, only whole ones
        mel = lambda f: 1127 * np.log(1 + f / 700)      # noqa: E731
        want = (mel(1000) - mel(20)) / ((mel(8000) - mel(20)) / 81) - 1
        self.assertAlmostEqual(float(s.mean(axis=0).argmax()), want, delta=0.6)
        self.assertAlmostEqual(float(wt.loudness(np.full(wt.SR, 0.1, np.float32))[3]), -20.0, places=2)

    def test_a_print_only_where_somebody_talks(self):
        x = np.random.default_rng(0).normal(0, 0.1, 70 * wt.SR).astype(np.float32)
        x[20 * wt.SR:40 * wt.SR] *= 0.001
        seen = []

        class Model:
            def run(self, _, feed):
                seen.append(feed['feats'].shape)
                return [np.tile(np.arange(1, 9, dtype=np.float32), (len(feed['feats']), 1))]
        prints, at = wt.voice_prints(x, Model())
        self.assertEqual(set(seen), {(wt.BATCH, 148, 80)} if seen[0][1] == 148 else {(wt.BATCH, 150, 80)})
        self.assertFalse(((at > 20.5) & (at < 39.5)).any())
        self.assertTrue(at[0] == 0.75 and at[-1] > 68 and np.allclose(np.diff(at)[:20], 0.5))
        self.assertTrue(np.allclose(np.linalg.norm(prints, axis=1), 1))

    def test_a_change_of_voice_goes_to_a_breath(self):
        who, talk = np.ones(20 * wt.FPS, int), np.ones(20 * wt.FPS, bool)
        who[10 * wt.FPS:] = 2
        words = [{'w': 'a', 's': 0.0, 'e': 9.3}, {'w': 'b', 's': 9.7, 'e': 9.95}, {'w': 'c', 's': 10.1, 'e': 20.0}]
        got = wt.turns(who, talk, words, lambda said: False)
        self.assertEqual([(round(a, 2), round(b, 2), w) for a, b, w in got], [(0.0, 9.3, 1), (9.7, 20.0, 2)])

    def test_a_haan_changes_nothing(self):
        yes = wt.listens_only(TABLE)
        for text in ('haan', 'haan haan bilkul', 'yeah right', 'हाँ सही है', 'Okay.'):
            self.assertTrue(yes(text.split()), text)
        for text in ('haan lekin Ravan', 'right side par'):
            self.assertFalse(yes(text.split()), text)
        s = wt.FPS
        who = np.ones(40 * s, int)
        talk = np.ones(40 * s, bool)
        who[10 * s:12 * s] = 2                          # two seconds: "haan bilkul"
        who[20 * s:21 * s - 2] = 2                      # under a second: anything
        who[30 * s:40 * s] = 2
        words = [{'w': 'haan', 's': 10.2, 'e': 10.75}, {'w': 'bilkul', 's': 10.8, 'e': 11.6}, {'w': 'Ravan', 's': 20.1, 'e': 20.6}]
        self.assertEqual(wt.turns(who, talk, words, yes), [(0.0, 30.0, 1), (30.0, 40.0, 2)])
        words[1]['w'] = 'Ravan'                         # a real answer
        self.assertEqual(len(wt.turns(who, talk, words, yes)), 4)

    def test_where_the_face_moves(self):
        rng = np.random.default_rng(1)
        a = rng.uniform(0, 255, (360, 640)).astype(np.float32)
        lips = a.copy()
        lips[200:240, 230:290] = np.roll(a, 3, 1)[200:240, 230:290]
        m = wt.moved(a, lips, (200, 100, 120, 150)).reshape(wt.GRID, wt.GRID)
        self.assertGreater(m[3:6, 2:5].max(), 5)
        self.assertEqual(m[0].max(), 0.0)
        self.assertTrue(np.isnan(wt.moved(a, a, (639, 359, 1, 1))).all())


class Podcast(Base):
    def lay(self, tl, pj, rows, laughs=(), at_once=(), faces=((), ()), **answers):
        def cells(pdir, timeline, tog, base, fps):
            return wt.views(rows, laughs, at_once, faces, timeline, ['Ram', 'Laxman'], fps, base)
        if answers:
            save_json(self.pdir / 'views.json', answers)
        with mock.patch.object(wt, 'cells', side_effect=cells), mock.patch.object(tv, 'face_of', return_value=(0.5, 0.4, 0.3)):
            al.lay(self.pdir, pj, tl)
        return tl['together']['views']

    def talk(self, seconds=90):
        return project([(0.0, seconds * 30)], 'podcast', names=['Ram', 'Laxman'])

    def test_who_talks_is_seen(self):
        tl, pj = self.talk()
        got = self.lay(tl, pj, [(0, 20, 1), (20, 50, 2), (50, 90, 1)])
        self.assertEqual([c['view'] for c in got], ['both', 'first', 'second', 'first', 'both'])
        self.assertEqual(got[2]['f0'], round(20.25 * 30))                    # a little after the voice
        self.assertEqual(got[2]['why'], 'Laxman talks')
        self.assertEqual(tv.words_for(tl, got[2]), 'Laxman, full screen')
        half = next(it for it in tl['tracks']['O1'] if it.get('box'))
        self.assertAlmostEqual(sidebyside.seen_at(half['box'], CAM, W, H)[0], 0.5, places=3)
        self.assertTrue(all(it['enabled'] for it in tl['tracks']['O2']))     # the first camera's half: only where both are seen
        self.assertEqual(sum(it['len_f'] for it in tl['tracks']['O2']), 8 * 30)

    def test_only_where_the_other_camera_was_running(self):
        """The second camera started 6.3 seconds later: until then the first one, also when he asked for the other."""
        tl, pj = project([(0.0, 90 * 30)], 'podcast', names=['Ram', 'Laxman'], shift=6.3, second=70.0)
        rows = [(0, 20, 2), (20, 60, 1), (60, 90, 2)]
        got = self.lay(tl, pj, rows)
        self.assertEqual((got[0]['view'], got[0]['f1'], got[0]['why']), ('first', 189, "Laxman's camera was not running here"))
        self.assertEqual(got[1]['view'], 'second')
        self.assertEqual((got[-1]['view'], got[-1]['f0']), ('first', round(76.3 * 30)))
        self.assertNotIn('both', [c['view'] for c in got])                  # (not both for a moment and then only one of them)
        there = {f for it in tl['tracks']['O1'] for f in range(it['rec_f'], it['rec_f'] + it['len_f'])}
        for c in got:
            self.assertTrue(c['view'] == 'first' or set(range(c['f0'], c['f1'])) <= there, c)
        tv.tell(self.pdir, tl, 'second', 2.0, 9.0)
        got = self.lay(tl, pj, rows)
        self.assertEqual([(c['view'], c['f1']) for c in got[:1]], [('first', 189)])
        self.assertEqual(tv.view_at(tl, 8 * 30)['why'], 'you asked for it')

    def test_both_when_both_laugh_or_talk(self):
        tl, pj = self.talk()
        got = self.lay(tl, pj, [(0, 90, 1)], laughs=[(30, 34)], at_once=[(60, 63)])
        both = [(c['f0'] // 30, c['why']) for c in got if c['view'] == 'both']
        self.assertEqual(both, [(0, 'the start: both of them'), (29, 'both laugh'), (60, 'both talk at once'), (86, 'the end: both of them')])

    def test_quick_answers(self):
        tl, pj = self.talk()
        rows = [(0, 40, 1)] + [(40 + 2 * k, 42 + 2 * k, 2 - k % 2) for k in range(6)] + [(52, 90, 2)]
        got = self.lay(tl, pj, rows)
        self.assertEqual(tv.view_at(tl, 45 * 30)['why'], 'they answer each other quickly')
        self.assertTrue(all(c['f1'] - c['f0'] >= 3 * 30 for c in got))

    def test_never_shorter_than_two_seconds(self):
        rng = np.random.default_rng(2)
        for _ in range(8):
            rows, t = [], 0.0
            while t < 120:
                n = float(rng.uniform(1.2, 9))
                rows.append((t, t + n, 1 + len(rows) % 2))
                t += n
            tl, pj = self.talk(120)
            faces = [[(float(rng.uniform(5, 115)), 0.8, 'laughs') for _ in range(4)] for _ in range(2)]
            got = self.lay(tl, pj, rows, laughs=[(a, a + 1.5) for a in rng.uniform(5, 110, 3)], faces=faces)
            self.assertGreaterEqual(min(c['f1'] - c['f0'] for c in got), 2 * 30)
            self.assertEqual([c['f1'] for c in got[:-1]], [c['f0'] for c in got[1:]])

    def test_the_listener_only_when_their_face_says_a_lot(self):
        tl, pj = self.talk()
        got = self.lay(tl, pj, [(0, 60, 1), (60, 90, 2)], faces=((), [(30.0, 0.6, 'laughs'), (36.0, 0.4, 'laughs'), (70.0, 0.9, 'laughs')]))
        c = [c for c in got if 'while' in c['why']]
        self.assertEqual([(x['view'], x['why']) for x in c], [('second', 'Laxman laughs while Ram talks')])
        self.assertAlmostEqual((c[0]['f1'] - c[0]['f0']) / 30, 2.4, places=1)
        look = np.zeros((90 * wt.FPS, 2))
        look[:, 0] = 0.7                                                     # someone who smiles all the time
        self.assertEqual(wt.looks(look), [])
        look[:, 0] = 0.1
        look[40 * wt.FPS:int(41.2 * wt.FPS), 0] = 0.95
        (t, _, word), = wt.looks(look)
        self.assertTrue(40 <= t <= 41.2 and word == 'laughs')

    def ruled(self, rules, rows, **kw):
        tl, pj = self.talk()
        def cells(pdir, timeline, tog, base, fps):
            return wt.views(rows, kw.get('laughs', ()), kw.get('at_once', ()), kw.get('faces', ((), ())), timeline, ['Ram', 'Laxman'], fps, base, rules)
        with mock.patch.object(wt, 'cells', side_effect=cells), mock.patch.object(tv, 'face_of', return_value=(0.5, 0.4, 0.3)), \
                mock.patch('editkaro.rulefacts.view_rules', return_value=rules):
            al.lay(self.pdir, pj, tl)
        return tl['together']['views'], tl

    def test_his_rule_not_both_when_they_laugh(self):
        rows, kw = [(0, 90, 1)], {'laughs': [(30, 34)], 'at_once': [(60, 63)]}
        self.assertEqual(sum(c['view'] == 'both' for c in self.ruled({}, rows, **kw)[0]), 4)
        got, tl = self.ruled({'both_off': {'laugh': 'R20', 'start': 'R21'}}, rows, **kw)
        self.assertEqual([(c['f0'] // 30, c['why']) for c in got if c['view'] == 'both'], [(60, 'both talk at once'), (86, 'the end: both of them')])
        self.assertEqual((got[0]['view'], got[0]['why']), ('first', 'Ram talks'))
        self.assertIn('(your rule R2', ' '.join(e[1] for e in tv.events(tl)))

    def test_his_rule_the_listener_less_or_more_often(self):
        smiles = ((), [(t, 0.9, 'laughs') for t in (12.0, 26.0, 40.0, 54.0, 68.0)])
        count = lambda rules: sum('while' in c['why'] for c in self.ruled(rules, [(0, 90, 1)], faces=smiles)[0])  # noqa: E731
        less, plain, more = count({'listener': ('less', 'R20')}), count({}), count({'listener': ('more', 'R20')})
        self.assertEqual((less, plain, more), (1, 3, 5))
        got, _ = self.ruled({'listener': ('more', 'R20')}, [(0, 90, 1)], faces=smiles)
        self.assertEqual(sum(c.get('rule') == 'R20' for c in got if 'while' in c['why']), 2)       # the ones that are there because of it
        self.assertGreaterEqual(min(c['f1'] - c['f0'] for c in got), 2 * 30)

    def test_show_the_guest(self):
        tl, pj = self.talk()
        rows = [(0, 90, 1)]
        self.lay(tl, pj, rows)
        tv.tell(self.pdir, tl, tv.view_named('the guest', tl), 30.0, 36.0)
        self.lay(tl, pj, rows)
        c = tv.view_at(tl, 32 * 30)
        self.assertEqual((c['view'], c['why'], c['f0'], c['f1']), ('second', 'you asked for it', 900, 1080))
        shown = [it for it in tl['tracks']['O1'] if it['enabled'] and it['rec_f'] == 900]
        self.assertEqual(shown[0]['len_f'], 180)

    def test_the_words_for_the_helpers(self):
        tl, pj = self.talk()
        self.lay(tl, pj, [(0, 90, 1)])
        for rows in (tv.reader_lines(tl), tv.broll_lines(tl), tv.polish_lines(tl), tv.critic_lines(tl)):
            self.assertTrue(rows and 'TWO RECORDINGS' in rows[0])
            self.assertEqual(tv.reader_lines({'tracks': {}}), [])
        self.assertIn('Ram', tv.on_screen(tl, 300)[0][0])


@unittest.skipUnless(FFMPEG, 'ffmpeg is not installed')
class ThePicture(Base):
    """A small camera (red, its middle green) and a small screen (blue, a white place at the top left), drawn for real."""

    def make(self, name, vf):
        f = self.pdir / name
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'{vf}', '-t', '60', '-r', '30', '-c:v', 'libx264', '-preset', 'ultrafast',
                        '-crf', '12', '-pix_fmt', 'yuv420p', str(f)], check=True)
        return f

    def test_saved_as_it_was_planned(self):
        cam = self.make('camera.mp4', 'color=red:s=320x180:r=30,drawbox=130:40:60:80:lime:fill')
        scr = self.make('screen.mp4', 'color=blue:s=320x180:r=30,drawbox=32:18:64:18:white:fill')
        tl, pj = project([(0.0, 200), (8.0, 900)], folder=str(self.pdir).replace('\\', '/'), size=(320, 180), second=60.0)
        (self.pdir / 'alongside').mkdir()
        save_json(self.pdir / 'alongside' / 'private.json', {'items': [{'id': 'E1', 'kind': 'email', 'text': 'x', 'spots': [[14.0, 18.0, [0.05, 0.05, 0.5, 0.35]]]}]})
        rows = self.lay(tl, pj, LESSON, screen(60, WORK))
        self.assertIn('corner', {c['view'] for c in rows})
        self.assertTrue(tl['together']['closer'])
        with mock.patch.dict('os.environ', EDITKARO_CARD='off'):
            self.assertGreater(sidebyside.attach(self.pdir, tl), 0)
            work = self.pdir / 'w'
            work.mkdir()
            files = sidebyside.parts(self.pdir, tl, 320, 180, ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '12'], work, [False, False], 1.0)
        (work / 'l.txt').write_text(''.join(f"file '{f.name}'\n" for f in files), encoding='utf-8')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(work / 'l.txt'), '-c', 'copy', str(work / 'all.mp4')], check=True)
        r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(work / 'all.mp4'), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
        got = np.frombuffer(r.stdout, np.uint8).reshape(-1, 180, 320, 3)
        self.assertEqual(len(got), tl['frames'])
        for f in range(4, tl['frames'], 29):
            c, img = tv.view_at(tl, f), got[f].astype(int)
            still = np.array(sidebyside.still(tl, f, f / 30, 320, 180, lambda: _pic(cam, 1.0), lambda m, s, w: _pic(m['path'], s))).astype(int)
            self.assertLess(np.abs(img - still).mean(), 9, (f, c['view']))    # the storyboard shows what is saved
            corner = img[150, 290]
            if c['view'] == 'first':
                self.assertGreater(img[90, 160][1], 200)
                self.assertGreater(corner[0], 200)
            elif c['view'] == 'corner' and c['corner'] == 'bottom right':
                self.assertGreater(max(corner[0], corner[1]), 150)
                self.assertGreater(img[90, 160][2], 150)
        e = tl['together']['private'][0]
        f = (e['f0'] + e['f1']) // 2                                         # the white place is no longer a clear box there
        self.assertLess(got[f][:90, :170].astype(int).min(axis=2).max(), 190)

    def test_blurred_or_not_made(self):
        """A private place that cannot be blurred stops the export: it is never shown."""
        tl, pj = project([(0.0, 300)], folder=str(self.pdir).replace('\\', '/'), size=(320, 180), second=60.0)
        (self.pdir / 'screen.mp4').write_bytes(b'no video')
        tl['media']['o1'] = {'path': str(self.pdir / 'screen.mp4'), 'width': 320, 'height': 180, 'fps': '30/1'}
        tl['tracks']['O1'] = [{'media': 'o1', 'src_in': 0.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 60, 'closer': {'hide': [[0, 2, [0, 0, 1, 1]]]}}]
        with mock.patch.dict('os.environ', EDITKARO_CARD='off'), self.assertRaises(SystemExit):
            sidebyside.attach(self.pdir, tl)


def _pic(path, s):
    return storyboard._grab(path, s, 320)


if __name__ == '__main__':
    unittest.main()
