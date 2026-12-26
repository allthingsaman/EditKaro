"""EK-037: the card of a gaming video. A made-up video is drawn with movements whose numbers are known (EditKaro's own movements,
facemoves.py), measured, and must say those numbers again; the card gives a number only when there is enough to tell; nothing changes
before his yes; and what he says, his preferences and his settings always come before the card.

No model, no internet: the "faces" are coloured spots, and a stand-in finds them.

    python run.py test
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import common, facemoves as fm, fun, gamestyle, gameviews as gv, stylecompare, stylekinds as sk  # noqa: E402

W, H, FPS = 426, 240, 30
CAM = {'x': 326, 'y': 140, 'w': 92, 'h': 92, 'shape': 'square'}
PLAYER, OTHER = (200, 40, 220), (40, 200, 40)             # (BGR: the player's spot, somebody else's)


# ---------------------------------------------------------------- the made-up video

def find(img):
    """The spots of the two colours, as vision.faces gives faces."""
    import cv2
    out, (h, w) = [], img.shape[:2]
    b, g, r = (img[..., k].astype(np.int16) for k in range(3))
    for k, mask in enumerate(((r - g > 90) & (b - g > 70), (g - r > 80) & (g - b > 80))):
        n, _, st, mid = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
        # (the height from the spot's area: a face finder is finer than one pixel too)
        out += [(mid[i][0] / w, mid[i][1] / h, 2 * float(np.sqrt(st[i][4] / (0.8 * np.pi))) / h, k) for i in range(1, n)
                if st[i][3] >= 0.05 * h and st[i][4] > 0.5 * st[i][2] * st[i][3]]
    return sorted(out, key=lambda f: -f[2])


def prints(_, face):
    return np.array([1.0, 0.0] if face[3] == 0 else [0.0, 1.0], np.float32)


def draw(path, seconds, moves=(), leans=(), others=(), zooms=(), black=(), stops=()):
    """moves: [(start, how, times, stays)]; leans: [(start, seconds)]; others: somebody else's large face; zooms: [(start, seconds, scale)]; black;
    stops: [(start, seconds)], black and white, creeping closer."""
    import cv2
    rng = np.random.default_rng(3)
    world = cv2.resize(rng.integers(30, 220, (40, 90, 3), np.uint8), (1800, 420), interpolation=cv2.INTER_NEAREST)
    room = cv2.resize(rng.integers(60, 180, (8, 8, 3), np.uint8), (CAM['w'], CAM['h']), interpolation=cv2.INTER_NEAREST)
    scale = {}
    for a, how, s, n in moves:
        k = int(round(n * FPS))
        for j, v in enumerate(fm.scales(how, k, Fraction(FPS), s, arrive=int(fm.CREEP_S * FPS) if how == 'creep' else None)):
            scale[int(round(a * FPS)) + j] = (float(v), s)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264',
                          '-preset', 'ultrafast', '-crf', '16', '-pix_fmt', 'yuv420p', str(path)], stdin=subprocess.PIPE)
    held = None

    def during(spans, t):
        return next((x for x in spans if x[0] <= t < x[0] + x[1]), None)
    for k in range(int(seconds * FPS)):
        t = k / FPS
        x = int(20 + 23 * t)
        img = world[90:90 + H, x:x + W].copy()
        img[:, :, :] = (img // 2 + 40)
        c = np.clip(room.astype(np.int16) + rng.integers(-3, 4, room.shape), 0, 255).astype(np.uint8)      # (a living webcam is never quite still)
        r = 13 * (1.5 if during(leans, t) else 1.0)
        cv2.ellipse(c, (CAM['w'] // 2 + int(round(np.sin(t * 2))), 48), (int(r * 0.8), int(r)), 0, 0, 360, PLAYER, -1, cv2.LINE_AA)
        img[CAM['y']:CAM['y'] + CAM['h'], CAM['x']:CAM['x'] + CAM['w']] = c
        if during(others, t):
            cv2.ellipse(img, (130, 110), (45, 60), 0, 0, 360, OTHER, -1, cv2.LINE_AA)
        yuv = cv2.cvtColor(img, cv2.COLOR_BGR2YUV_I420)

        def closer(yuv, s, fx, fy):
            return np.concatenate([q.reshape(-1) for q in fm.closer(yuv, s, fx, fy, W, H)]).reshape(H * 3 // 2, W)
        if k in scale:
            yuv = closer(yuv, scale[k][0], *fm.target(CAM, W, H, scale[k][1]))
        z = during(zooms, t)
        if z:
            yuv = closer(yuv, z[2], 0.3 * W, 0.4 * H)
        if during(black, t):
            yuv = np.concatenate([np.full((H, W), 16, np.uint8), np.full((H // 2, W), 128, np.uint8)])
        st = during(stops, t)
        held = (held if held is not None else yuv) if st else None
        if st:
            yuv = closer(held, 1 + 0.1 * (t - st[0]) / st[1], 0.5 * W, 0.5 * H).copy()
            yuv[H:] = 128
        p.stdin.write(np.ascontiguousarray(yuv).tobytes())
    p.stdin.close()
    p.wait()
    return path


class TheNumbers(unittest.TestCase):
    """One video with everything in it, drawn once and measured once."""
    MOVES = [(4.0, 'glide', 1.7, 2.0), (9.0, 'jump', 2.0, 1.3), (14.0, 'glide', 1.5, 1.6), (19.0, 'creep', 1.8, 3.6), (26.0, 'jump', 1.9, 1.0), (31.0, 'glide', 2.0, 2.4)]

    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix='ek-style-'))
        path = draw(cls.dir / 'game.mp4', 58, cls.MOVES, leans=[(36.0, 1.5)], others=[(39.0, 2.0)], zooms=[(43.0, 1.5, 1.3)], black=[(47.0, 0.8)], stops=[(51.0, 1.6)])
        cls.doc = gamestyle.measure(path, None, find, prints, None, say=lambda *_: None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_every_large_face_is_there_with_its_movement_its_size_and_its_seconds(self):
        ms = self.doc['moments']
        self.assertEqual([m['in'] for m in ms], [x[1] for x in self.MOVES])
        for m, (a, how, s, n) in zip(ms, self.MOVES):
            with self.subTest(at=a, how=how):
                self.assertAlmostEqual(m['t'], a, delta=0.2 if how == 'creep' else 0.1)
                self.assertAlmostEqual(m['times'] / s, 1.0, delta=0.1)
                self.assertAlmostEqual((m['end'] - m['t']) / n, 1.0, delta=0.1)
        got = gamestyle.numbers(self.doc)
        self.assertAlmostEqual(np.median(got['glide_s']['values']) / fm.IN_S, 1.0, delta=0.1)
        self.assertAlmostEqual(np.median(got['out_s']['values']) / fm.OUT_S, 1.0, delta=0.15)       # (0.3 s are 9 pictures: one more or less is 11 %)
        self.assertAlmostEqual(np.median(got['creep_s']['values']) / fm.CREEP_S, 1.0, delta=0.1)
        self.assertEqual(got['face_per_min']['count'], len(self.MOVES))

    def test_the_whole_picture_came_closer_and_the_card_says_so(self):
        self.assertGreaterEqual(sum(m['grew'] == 'picture' for m in self.doc['moments']), 4)
        self.assertFalse(any(m['grew'] == 'webcam' for m in self.doc['moments']))

    def test_leaning_in_and_somebody_elses_face_are_no_edit(self):
        self.assertEqual(len(self.doc['leans']), 1)
        self.assertAlmostEqual(self.doc['leans'][0][0], 36.0, delta=0.3)
        self.assertFalse([m for m in self.doc['moments'] if 38.0 < m['t'] < 42.0])

    def test_the_game_closer_black_and_stopped(self):
        self.assertEqual([(round(t), round(s, 1)) for t, _, s in self.doc['closer']], [(43, 1.3)])
        self.assertEqual([(round(t), round(s, 1)) for t, s in self.doc['black']], [(47, 0.8)])
        self.assertEqual([(round(t), round(s, 1)) for t, s in self.doc['stopped']], [(51, 1.6)])

    def test_the_games_own_camera_is_no_edit(self):     # (in his webcam's place he is still there: nobody moved the picture)
        sig = {'steps': [(5.0, 1.2, (0.5, 0.5)), (6.0, 1 / 1.2, (0.5, 0.5))], 'camd': np.full(300, 30.0)}
        out = [(0.0, 5.0), (6.0, 99.0)]
        self.assertEqual(gamestyle.closer(sig, FPS, [], lambda t: any(a <= t < b for a, b in out)), [(5.0, 1.0, 1.2)])
        self.assertEqual(gamestyle.closer(sig, FPS, [], lambda t: True), [])

    def test_a_webcam_without_a_border_is_his_face_only(self):
        import cv2
        from editkaro import gamecam
        rng = np.random.default_rng(5)
        pics = [rng.integers(0, 60, (H, W, 3), np.uint8) for _ in range(12)]
        for p in pics:
            cv2.ellipse(p, (50, 40), (13, 16), 0, 0, 360, PLAYER, -1)
        with mock.patch.object(gamecam, 'pictures', lambda *_: pics), mock.patch.object(gamecam, 'find_webcam', lambda *_: (None, '')):
            who = gamestyle.player('x.mp4', 60, W, H, find, prints)
        self.assertFalse(who['border'])
        a, b, c, d = who['sure']
        self.assertTrue(who['cam'][0] <= a < 50 / W < c <= who['cam'][2] and who['cam'][1] <= b < 40 / H < d <= who['cam'][3])
        self.assertLess((c - a) * W, 45)                 # his face and no game beside it

    def test_the_packet_for_the_helper_shows_every_one(self):
        n = gamestyle.packet(self.dir, self.dir / 'game.mp4', self.doc, 'video-1')
        text = (self.dir / 'input.txt').read_text(encoding='utf-8')
        self.assertGreaterEqual(n, len(self.MOVES))
        self.assertTrue((self.dir / 'sheets' / 'faces-01.jpg').is_file())
        self.assertIn('G1  ', text)
        self.assertEqual(gamestyle.wrong_labels(self.doc, {'moments': {'G1': 'no'}, 'pictures': {x[0]: 'game' for x in self.doc['away']}, 'texts': {}}), [])
        self.assertTrue(gamestyle.wrong_labels(self.doc, {'moments': {'G99': 'no'}}))


# ---------------------------------------------------------------- the card

def doc(minutes=12.0, n=24, times=1.8, glide=0.25, stays=2.0, jumps=(), zooms=0, black=0, stops=0, before='laugh'):
    """A measured video as gamestyle.measure writes it: n glides, jumps of these sizes."""
    ms, step = [], minutes * 60 / (n + len(jumps) + 1)
    for k in range(n + len(jumps)):
        jump = k >= n
        s = jumps[k - n] if jump else times + (0.1 if k % 2 else -0.1)
        ms.append({'id': f'G{k + 1}', 't': round((k + 1) * step, 2), 'end': round((k + 1) * step + stays + (0.4 if k % 2 else -0.4), 2), 'from': 0.12, 'to': 0.12 * s, 'times': s,
                   'in': 'jump' if jump else 'glide', 'in_s': 0.03 if jump else glide, 'out': 'glide', 'out_s': 0.3, 'grew': 'picture', 'before': 'shock' if jump else before})
    return {'v': 1, 'kind': 'gaming', 'duration': minutes * 60, 'fps': 30.0, 'lines_high': 480, 'player': True, 'seen': 0.9, 'room': True, 'moments': ms, 'leans': [], 'grey': [],
            'closer': [[10.0 * k, 1.5, 1.4] for k in range(zooms)], 'black': [[20.0 * k, 0.8] for k in range(black)], 'stopped': [[20.0 * k, 1.5] for k in range(stops)],
            'away': [['C1', 30.0, 2.0], ['C2', 60.0, 2.0]], 'texts': [['T1', 90.0, 2.0, 'BHAI?', [0.4, 0.4, 0.6, 0.5]]], 'cuts_per_min': 11.0, 'fails': []}


class Card(unittest.TestCase):
    """A card in a folder of its own, made from made-up measurements, by the commands he types."""

    def setUp(self):
        from editkaro import style
        self.dir = Path(tempfile.mkdtemp(prefix='ek-kinds-'))
        self.nd = self.dir / 'gaming'
        self.cfg = {**common.DEFAULT_SETTINGS}
        for p in (mock.patch.object(style, 'STYLES', self.dir), mock.patch.dict(os.environ, {'EDITKARO_STYLE_KINDS': str(self.dir)}),
                  mock.patch.object(sk, 'settings', lambda: self.cfg), mock.patch.object(gv, 'settings', lambda: self.cfg), mock.patch.object(style, 'settings', lambda: self.cfg),
                  mock.patch.object(sk, 'set_by_you', lambda key: key in self.mine)):
            p.start()
            self.addCleanup(p.stop)
        self.mine = set()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def measured(self, *docs, labels=None, more=None):
        shutil.rmtree(self.nd / 'work', ignore_errors=True)
        videos = [{'slug': f'video-{k}', 'id': f'v{k}', 'title': f'Hanuman crosses the sea, part {k}', 'duration': d['duration'], 'channel': 'Kishkindha Plays',
                   'url': f'https://www.youtube.com/watch?v=sea{k:08d}'} for k, d in enumerate(docs, 1)]
        common.save_json(self.nd / 'sources.json', {'niche': 'gaming', 'channels': [], 'videos': videos})
        for v, d in zip(videos, docs):
            common.save_json(self.nd / 'work' / v['id'] / 'kind.json', d)
            if labels is not None:
                common.save_json(self.nd / 'work' / v['id'] / 'labels.json', labels)
        self.style('--card')
        return self.lines()

    def style(self, *args):
        import contextlib
        import io
        from editkaro import style
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['style', 'gaming', *args]), contextlib.redirect_stdout(out):
            style.main()
        return out.getvalue()

    def lines(self):
        return {x['name']: x for x in common.load_json(self.nd / 'style.json')['lines']}

    def project(self, **more):
        pdir = self.dir / 'lanka-ride'
        common.save_json(pdir / 'project.json', {'created': '2099-01-01T10:00:00', 'genre': 'gaming', **more})
        return pdir


class WhatItSays(Card):
    def test_two_videos_with_enough_in_them_give_the_numbers(self):
        got = self.measured(doc(jumps=[2.2] * 6), doc(minutes=15, n=30, jumps=[2.2] * 6))
        self.assertAlmostEqual(got['face_per_min']['value'], (30 / 12 + 36 / 15) / 2, delta=0.01)
        self.assertAlmostEqual(got['face_times']['value'], 1.8, delta=0.02)
        self.assertAlmostEqual(got['jump_more']['value'], 2.2 / 1.8, delta=0.02)
        self.assertEqual(got['face_s']['value'], [1.6, 2.4])
        self.assertEqual(got['glide_s']['value'], 0.25)
        self.assertEqual(got['move_laugh']['value'], 'glide')
        self.assertEqual((got['move_shock']['value'], got['move_shock']['tell']), (None, 'few'))                    # (12 screams: too few to tell)

    def test_too_few_to_tell_and_it_stays(self):
        for docs in ([doc(minutes=40, n=60)], [doc(minutes=5, n=6), doc(minutes=5, n=6)]):       # one video; two short ones
            got = self.measured(*docs)
            self.assertTrue(all(x['value'] is None and x['tell'] in ('few', 'not measured') for x in got.values()), got)
            text = (self.nd / 'style.md').read_text(encoding='utf-8')
            self.assertIn('too few to tell', text)
            with self.assertRaises(SystemExit):
                self.style('--confirm', '1')
            with self.assertRaises(SystemExit):
                self.style('--confirm', 'all')
        self.assertEqual(sk.in_use('gaming'), {})

    def test_no_clear_habit_is_none(self):
        half = doc(n=24)
        for k, m in enumerate(half['moments']):
            m['in'] = ('glide', 'jump')[k % 2]
        got = self.measured(half, half)
        self.assertEqual((got['move_laugh']['tell'], got['move_laugh']['value']), ('mixed', None))

    def test_editkaro_goes_no_further_than_its_limits(self):
        got = self.measured(doc(minutes=12, n=120, times=3.4, stays=9.0), doc(minutes=12, n=120, times=3.4, stays=9.0))
        self.assertEqual((got['face_per_min']['value'], got['face_per_min']['held']), (6.0, 10.0))
        self.assertEqual(got['face_times']['value'], 2.5)
        self.assertEqual(got['face_s']['value'], [4.5, 5.0])
        self.assertIn('EditKaro goes no further', (self.nd / 'style.md').read_text(encoding='utf-8'))

    def test_memes_and_captions_only_when_somebody_has_looked(self):
        two = [doc(), doc()]
        self.assertEqual(self.measured(*two)['fun_meme']['tell'], 'not measured')
        seen = {'moments': {'G2': 'no'}, 'pictures': {'C1': 'meme', 'C2': 'game'}, 'texts': {'T1': 'joke'}, 'habits': []}
        got = self.measured(*two, labels=seen)
        self.assertAlmostEqual(got['fun_meme']['middle'], 1 / 12, delta=0.01)
        self.assertEqual(got['fun_meme']['value'], 0.1)
        self.assertEqual(got['face_per_min']['examples'], 46)                                    # (the one the helper took out isn't counted)
        with self.assertRaises(SystemExit):
            self.measured(*two, labels={'pictures': {'C1': 'funny'}})

    def test_the_table_has_what_editkaro_does_what_they_do_and_what_would_change(self):
        self.measured(doc(), doc())
        text = (self.nd / 'style.md').read_text(encoding='utf-8')
        self.assertIn('| # | What | EditKaro now | These videos | What would change |', text)
        self.assertRegex(text, r'\| 6 \| how long a glide takes \| 0\.35 s \| 0\.25 s, 48 in 2 videos \| 0\.35 s -> 0\.25 s \|')
        self.assertIn('nothing: the same', text)                                                 # (the way back takes 0.3 s in both)
        self.assertEqual(len([ln for ln in text.splitlines() if ln.startswith('| ') and ln[2].isdigit()]), len(sk.GAMING))

    def test_no_name_and_no_link_in_what_can_go_to_github(self):
        seen = {'moments': {}, 'pictures': {'C1': 'game', 'C2': 'game'}, 'texts': {'T1': 'game'}, 'game': 'Lanka Rush', 'habits': [
            'Kishkindha Plays shakes the picture on a crash', 'see https://example.com', 'the picture shakes on a crash']}
        self.measured(doc(), doc(), labels=seen)
        for name in ('style.json', 'style.md'):
            text = (self.nd / name).read_text(encoding='utf-8')
            self.assertNotIn('http', text)
            self.assertNotIn('Kishkindha', text)
            self.assertNotIn('Hanuman crosses', text)
            self.assertIn('the picture shakes on a crash', text)
        ignored = (ROOT / '.gitignore').read_text(encoding='utf-8')
        self.assertIn('styles/*/sources.json', ignored)
        self.assertIn('styles/*/work/', ignored)

    def test_the_cards_in_the_repo_name_nobody(self):
        for path in (ROOT / 'styles').glob('*/style.*'):
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('http', text, path)
            src = common.load_json(path.parent / 'sources.json', {}) or {}
            for name in sk.names_in(src):
                self.assertNotIn(name, text.lower(), path)


class HisYes(Card):
    def test_nothing_before_it_and_then_only_the_lines_he_named(self):
        self.measured(doc(), doc())
        self.assertEqual(sk.in_use('gaming'), {})
        self.assertIn('which lines', self.style('--confirm'))                                    # (the table alone writes no yes)
        self.assertEqual(sk.in_use('gaming'), {})
        self.style('--confirm', '4,6')
        self.assertEqual(sk.in_use('gaming'), {'face_times': 1.8, 'glide_s': 0.25})
        self.assertTrue(self.lines()['face_times']['yes'])
        self.assertIn('IN USE', (self.nd / 'style.md').read_text(encoding='utf-8'))

    def test_all_takes_every_line_with_a_new_number(self):
        self.measured(doc(), doc())
        self.style('--confirm', 'all')
        got = sk.in_use('gaming')
        self.assertIn('face_per_min', got)
        self.assertNotIn('out_s', got)                                                           # (the same as EditKaro's own)
        self.assertNotIn('move_shock', got)

    def test_measuring_again_changes_no_edit(self):
        self.measured(doc(), doc())
        self.style('--confirm', '4')
        self.measured(doc(times=2.1), doc(times=2.1))
        self.assertEqual(sk.in_use('gaming'), {'face_times': 1.8})
        self.assertIn('(in use: 1.8 times)', (self.nd / 'style.md').read_text(encoding='utf-8'))
        self.style('--confirm', '4')
        self.assertEqual(sk.in_use('gaming'), {'face_times': 2.1})

    def test_his_own_number_and_the_way_back(self):
        self.measured(doc(), doc())
        self.style('--override', 'face_times=1.7', '--why', 'softer')
        self.assertEqual(sk.in_use('gaming'), {})                                                # (a number is no yes)
        self.style('--confirm', 'face_times')
        self.style('--override', 'face_s=1-9', '--confirm', '3')
        self.assertEqual(sk.in_use('gaming'), {'face_times': 1.7, 'face_s': [1.0, 5.0]})         # (held at EditKaro's limit)
        self.style('--override', 'move_shock=glide', '--confirm', '10')                          # (too few to tell, but his word is enough)
        self.assertEqual(sk.in_use('gaming')['move_shock'], 'glide')
        self.style('--override', 'face_times', '--off')
        self.assertNotIn('face_times', sk.in_use('gaming'))
        self.style('--off')
        self.assertEqual(sk.in_use('gaming'), {})
        for wrong in ('face_times', 'nobody=1', 'move_laugh=fly', 'face_s=2'):
            with self.assertRaises(SystemExit):
                self.style('--override', wrong)


class WhoWins(Card):
    def setUp(self):
        super().setUp()
        self.measured(doc(stops=24), doc(stops=24), labels={'moments': {}, 'pictures': {'C1': 'meme', 'C2': 'meme'}, 'texts': {'T1': 'joke'}})
        self.style('--confirm', 'all')
        self.assertIn('fun_freeze', sk.in_use('gaming'))

    def test_numbers_for_one_video_only(self):
        self.assertEqual(sk.in_use('gaming', self.project(style_by_kind={'face_times': 1.6, 'sita': 3, 'glide_s': None})), {'face_times': 1.6})

    def test_what_he_says_for_this_video(self):
        self.assertTrue(sk.in_use('gaming', self.project()))
        self.assertEqual(sk.in_use('gaming', self.project(style_by_kind=False)), {})
        self.cfg['style_by_kind'] = False
        self.assertEqual(sk.in_use('gaming', self.project()), {})
        self.assertTrue(sk.in_use('gaming', self.project(style_by_kind=True)))

    def test_a_video_begun_before_his_yes_keeps_its_look(self):
        self.assertEqual(sk.in_use('gaming', self.project(created='2020-01-01T10:00:00')), {})
        self.assertEqual(sk.in_use('gaming', self.project(created=None)), {})
        self.assertTrue(sk.in_use('gaming', self.project(created='2020-01-01T10:00:00', style_by_kind=True)))

    def test_his_own_settings(self):
        self.mine = {'gaming_face_size'}
        got = sk.in_use('gaming', self.project())
        self.assertNotIn('face_times', got)
        self.assertIn('glide_s', got)
        self.cfg['gaming_face_moves'] = 'large'
        self.assertFalse([k for k in sk.in_use('gaming', self.project()) if k in sk.FACE])
        self.cfg['gaming_fun'] = 'light'
        self.assertNotIn('fun_meme', sk.in_use('gaming', self.project()))
        self.assertIn('fun_freeze', sk.in_use('gaming', self.project()))
        self.assertNotIn('fun_freeze', sk.in_use('gaming', self.project(gaming_fun=False)))

    def test_his_own_rules(self):                       # (EK-035: from what he changed in Resolve)
        pdir = self.project()
        self.style('--override', 'move_laugh=creep')
        self.style('--confirm', '9')
        self.assertTrue({'face_s', 'move_laugh', 'face_times'} <= set(sk.in_use('gaming', pdir)))
        with mock.patch('editkaro.rulefacts.view_rules', return_value={'stay_s': (2.5, 'R12'), 'move': {'laugh': ('jump', 'R13')}}):
            got = sk.in_use('gaming', pdir)
            self.assertFalse({'face_s', 'move_laugh'} & set(got))
            self.assertIn('face_times', got)
            self.assertNotIn('how long it stays', sk.used_line('gaming', pdir))

    def test_which_card_a_kind_of_video_gets(self):
        for genre in common.GENRES:
            with self.subTest(genre=genre):
                self.assertEqual(common.card_for(genre, self.cfg), 'gaming' if genre == 'gaming' else 'movie-review')
        self.assertEqual(common.card_for(None, self.cfg), 'movie-review')
        with mock.patch.dict(os.environ, {'EDITKARO_STYLE_KINDS': 'off'}):
            self.assertEqual({common.card_for(g, self.cfg) for g in common.GENRES}, {'movie-review'})
        self.assertEqual(common.card_for('gaming', {**self.cfg, 'style_by_kind': False}), 'movie-review')

    def test_a_setting_he_wrote_himself(self):
        path = self.dir / 'mine.json'
        path.write_text(json.dumps({'gaming_face_size': 0.6}), encoding='utf-8')
        with mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(path)}):
            self.assertTrue(common.set_by_you('gaming_face_size'))
            self.assertFalse(common.set_by_you('gaming_never_heard_of'))


class InTheEdit(Card):
    """From the card's file to the edit's own questions, and what the storyboard, polish and the critic are told."""

    def setUp(self):
        super().setUp()
        self.measured(doc(), doc())
        self.style('--confirm', '4,6')

    def test_the_edit_asks_the_card(self):
        cam, pdir = {'x': 960, 'y': 200, 'w': 216, 'h': 216}, self.project()
        self.assertEqual(fm.scale_of(cam, 1280, 720, 0.5, 'glide', gv.look_of(pdir)), 1.8)
        self.assertEqual(fun.look_of(pdir), gv.look_of(pdir))
        self.assertEqual(gv.look_of(self.project(style_by_kind=False)), {})

    def test_it_is_said_where_it_counts(self):
        from tests.test_gaming_views import timeline
        pdir, tl = self.project(), timeline()
        self.assertEqual(gv.card_said(pdir, tl), 'made with your gaming card: how large it gets: 1.8 times; how long a glide takes: 0.25 s')
        with mock.patch.object(gv, 'moments', lambda *_: []), mock.patch.object(gv, 'tries', lambda *_: []), \
                mock.patch.object(gv.gaming, 'happened', lambda *_: {'story': [], 'fails': []}):
            self.assertIn('how large it gets: 1.8 times', ' '.join(gv.polish_lines(pdir, tl)))
            self.assertIn('He chose these numbers', ' '.join(gv.critic_lines(pdir, tl)))
            self.project(style_by_kind=False)
            self.assertNotIn('card', ' '.join(gv.critic_lines(pdir, tl)))
            self.assertNotIn('1.8 times', ' '.join(gv.polish_lines(pdir, tl)))
        self.assertEqual(gv.card_said(self.project(), {'gaming': None}), '')

    def test_the_planners_are_told_which_card(self):
        from editkaro import broll, polish
        pdir = self.project()
        with mock.patch.object(polish, 'settings', lambda: self.cfg):
            c, name = polish.card(pdir)
            self.assertEqual((c, name), ({}, 'gaming (its own card)'))
            self.assertIn('gaming lines below', polish.card_lines(c, name))
            self.assertEqual(polish.card(self.project(style_by_kind=False)), ({}, 'gaming (no style card)'))
            self.assertEqual(polish.card(self.project(genre='tutorial')), ({}, 'tutorial (no style card)'))
            self.assertTrue(polish.card(self.project(genre='review'))[0])
        self.assertIn('nothing about B-roll', broll.style_lines('gaming', 'gaming')[0])
        self.assertIn('no style card for gaming', broll.style_lines('movie-review', 'gaming')[0])


class SideBySide(Card):
    """A stretch twice in one picture: left as EditKaro does it, right with the card (before his yes too). The project stays as it is."""

    def setUp(self):
        super().setUp()
        self.measured(doc(times=2.2), doc(times=2.2))
        self.pdir = self.project(sources=[], style_by_kind=False)
        film = draw(self.dir / 'game.mp4', 12)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(film), '-f', 'lavfi', '-i', 'sine=300:d=12', '-shortest', '-c:v', 'copy', '-c:a', 'aac', str(self.dir / 'sound.mp4')], check=True)
        n = 12 * FPS
        common.save_json(self.pdir / 'timeline.json', {
            'fps': f'{FPS}/1', 'width': W, 'height': H, 'frames': n, 'duration': 12.0, 'gaming': {'webcam': CAM}, 'markers': [],
            'media': {'m1': {'path': str(self.dir / 'sound.mp4'), 'kind': 'raw', 'fps': f'{FPS}/1'}},
            'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': 12.0, 'rec_f': 0, 'len_f': n, 'rec_range': [0.0, 12.0], 'rec_in': 0.0}],
                       **{k: [] for k in ('V2', 'V3', 'V4', 'V5', 'V6', 'A1', 'A2', 'A3')}}})
        common.save_json(self.pdir / 'polish.json', {'faces': {'F01': 'glide'}, 'zooms': []})
        laughs = [{'a': 5.0, 'b': 7.0, 'peak': 6.0, 'kind': 'laugh', 'score': 0.98}]
        for p in (mock.patch.object(gv.gaming, 'reactions', lambda *_: laughs), mock.patch.object(gv, 'near_words', lambda *_: []),
                  mock.patch.object(gv, 'closed', lambda *_: []), mock.patch('editkaro.gamescan.fresh', lambda *_: None),
                  mock.patch.object(stylecompare, 'settings', lambda: self.cfg), mock.patch.object(stylecompare, 'project_dir', lambda name: self.pdir)):
            p.start()
            self.addCleanup(p.stop)

    def test_left_as_before_and_right_with_the_card(self):
        import cv2
        before = {f.name: f.read_bytes() for f in self.pdir.iterdir() if f.is_file()}
        said = self.style('--compare', 'lanka-ride', '--from', '0:02', '--to', '0:10')
        out = self.pdir / 'style-compare' / 'compare-0m02-0m10.mp4'
        self.assertIn('how large it gets: 2.2 times', said)
        self.assertNotIn('freeze', said)
        self.assertEqual([f.name for f in (self.pdir / 'style-compare').iterdir()], [out.name])          # the stand-ins are gone
        self.assertEqual({f.name: f.read_bytes() for f in self.pdir.iterdir() if f.is_file()}, before)
        cap = cv2.VideoCapture(str(out))
        w, frames = stylecompare.HIGH * W // H // 2 * 2, int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.assertAlmostEqual(frames / FPS, 8.0, delta=0.1)

        def high(t):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * FPS))
            img = cap.read()[1][stylecompare.BAR:]
            return [find(img[:, x:x + w])[0][2] for x in (0, w + 4)]
        calm, large = high(0.5), high(4.0)
        cap.release()
        self.assertAlmostEqual(calm[0], calm[1], delta=0.01)
        usual = fm.scale_of(CAM, W, H, gv.share_of(self.cfg), 'glide')
        self.assertAlmostEqual(large[0] / calm[0], usual, delta=0.12)
        self.assertAlmostEqual(large[1] / calm[1], 2.2, delta=0.12)
        self.assertGreater(large[1], large[0] * 1.2)
        sound = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', str(out)], capture_output=True, text=True)
        self.assertEqual(sound.stdout.strip(), 'aac')

    def test_it_says_why_it_cannot(self):
        with self.assertRaises(SystemExit):
            self.style('--compare', 'lanka-ride', '--from', '0:11', '--to', '0:12')
        common.save_json(self.pdir / 'polish.json', {'faces': {}})
        with self.assertRaises(SystemExit):
            self.style('--compare', 'lanka-ride')

    def test_what_beats_the_card_is_not_shown(self):
        self.assertEqual(stylecompare.tried('gaming')['face_times'], 2.2)
        self.mine = {'gaming_face_size'}
        self.assertNotIn('face_times', stylecompare.tried('gaming'))


class TheVideos(Card):
    def test_one_video_by_its_link_and_a_file_of_his(self):
        from editkaro import style
        said = argparse.Namespace(returncode=0, stdout='Hanuman crosses the sea\t900\tKishkindha Plays\n', stderr='')
        with mock.patch.object(style, 'ytdlp', lambda *a, **k: said):
            for _ in range(2):                                                                   # (the same one again keeps its number)
                self.style('--add', 'https://youtu.be/abcdefghijk?si=x')
        with mock.patch.object(style, 'ytdlp', lambda *a, **k: argparse.Namespace(returncode=1, stdout='', stderr='refused')):
            self.style('--add', 'https://www.youtube.com/watch?v=zzzzzzzzzzz')                   # (YouTube refuses: its link is remembered)
        clip = self.dir / 'mine.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=gray:s=64x36:r=10:d=1', str(clip)], check=True)
        self.style('--add', str(clip))
        src = common.load_json(self.nd / 'sources.json')
        self.assertEqual([(v['slug'], v.get('duration')) for v in src['videos']], [('video-1', 900.0), ('video-2', 0.0), ('video-3', 1.0)])
        self.assertEqual(src['channels'], [])
        self.assertEqual([c['slug'] for c, _ in style.all_videos(src)], ['video-1', 'video-2', 'video-3'])
        self.assertIn('video-1: Hanuman', self.style('--list'))

    def test_a_channel_is_still_a_channel(self):
        from editkaro import style
        self.assertFalse(style.one_video('https://www.youtube.com/channel/abc'))
        self.assertTrue(style.one_video('https://www.youtube.com/watch?v=abcdefghijk'))
        with mock.patch.object(style, 'add_channel') as chan:
            self.style('--add', 'https://www.youtube.com/channel/abc')
        self.assertTrue(chan.called)

    def test_a_film_of_his_is_measured_where_it_is_and_never_deleted(self):
        clip = self.dir / 'ride.mp4'
        clip.write_bytes(b'x')
        common.save_json(self.nd / 'sources.json', {'niche': 'gaming', 'videos': [{'slug': 'video-1', 'id': 'file-1', 'title': 'ride', 'file': str(clip), 'duration': 5.0}]})
        ran = []

        def run(cmd, **_):
            ran.append(cmd)
            if '-m' in cmd:
                common.save_json(Path(cmd[-3]) / 'kind.json', doc())
                (Path(cmd[-3]) / 'input.txt').write_text('x', encoding='utf-8')
            return argparse.Namespace(returncode=0, stdout='', stderr='')
        with mock.patch.object(sk.subprocess, 'run', run):
            self.assertIn('style-analyst', self.style())
            self.assertIn('already measured', self.style())
        self.assertEqual(len([c for c in ran if '-m' in c]), 1)
        self.assertEqual(ran[-1][-1], str(clip))
        self.style('--card')
        self.assertTrue(clip.is_file())

    def test_a_face_too_small_is_looked_at_once_more_in_720p(self):
        common.save_json(self.nd / 'sources.json', {'niche': 'gaming', 'videos': [{'slug': 'video-1', 'id': 'abcdefghijk', 'title': '', 'duration': 5.0}]})
        got = []

        def run(cmd, **_):
            common.save_json(Path(cmd[-3]) / 'kind.json', {**doc(), 'seen': 0.4})
            return argparse.Namespace(returncode=0)
        with mock.patch('editkaro.style.download', lambda wd, vid, lines=480: got.append(lines) or True), mock.patch.object(sk.subprocess, 'run', run):
            self.style()
        self.assertEqual(got, [480, 720])

    def test_the_old_way_back(self):
        from editkaro import stylecard
        self.cfg['style_by_kind'] = False
        with mock.patch.object(stylecard, 'make') as made, mock.patch.object(sk, 'run') as new:
            self.style('--card')
        self.assertTrue(made.called)
        self.assertFalse(new.called)


class TheReviewCardStays(unittest.TestCase):
    def test_the_same_card_word_for_word(self):
        from editkaro import stylecard
        nd = ROOT / 'styles' / 'movie-review'
        self.assertEqual(stylecard.render_md(stylecard.load(nd)), (nd / 'style.md').read_text(encoding='utf-8'))
        self.assertNotIn('movie-review', sk.KINDS)

    def test_its_confirm_needs_no_lines(self):
        from editkaro import style, stylecard
        with mock.patch.object(stylecard, 'confirm') as yes, mock.patch.object(sys, 'argv', ['style', 'movie-review', '--confirm']):
            style.main()
        self.assertTrue(yes.called)


if __name__ == '__main__':
    unittest.main()
