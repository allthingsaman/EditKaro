"""EK-022 phase 2: the better outline model of the background blur (matanyone.py) and everything that happens when it can't be used.
No model, no card: made-up graphs and outlines."""
import hashlib
import io
import os
import subprocess
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import bgblur, card, matanyone, wrist
from editkaro.common import ROOT, load_json, save_json
from tests import test_blur
from tests.test_blur import FFMPEG, HT, W

ON = {'background_blur_model': 'matanyone-e'}


class Files(unittest.TestCase):
    """A models folder of its own, with the three files in it (their content doesn't matter here)."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name) / 'm'
        self.folder.mkdir()
        for g in matanyone.GRAPHS:
            (self.folder / f'{g}.onnx').write_bytes(b'12345')
        for p in (mock.patch.object(matanyone, 'FOLDER', self.folder), mock.patch.dict(os.environ, {'EDITKARO_CARD': 'on'}),
                  mock.patch.object(matanyone, 'os', types.SimpleNamespace(name='nt', environ=os.environ, stat=os.stat))):
            p.start()
            self.addCleanup(p.stop)


class WhichModel(Files):
    def test_off_unless_he_switches_it_on(self):
        hd = {'width': 3840, 'height': 2160}
        self.assertEqual(bgblur.model_for(hd, {}), (bgblur.MODEL, ''))
        self.assertEqual(bgblur.model_for(hd, ON), ('matanyone-e-5', ''))
        self.assertNotEqual(bgblur.sig(0.5), bgblur.sig(0.5, 'matanyone-e-5'))                  # another model: made again
        self.assertEqual(bgblur.model_for(hd, ON, {'background_blur_model': 'rvm'}), (bgblur.MODEL, ''))     # `blur --model today`
        self.assertEqual(bgblur.model_for(hd, {}, {'background_blur_model': 'matanyone-e'})[0], 'matanyone-e-5')

    def test_the_reasons_it_is_not_used(self):
        name, why = bgblur.model_for({'width': 1080, 'height': 1920}, ON)
        self.assertEqual(name, bgblur.MODEL)
        self.assertIn('1080 x 1920', why)                                                       # a vertical recording
        self.assertIn('graphics card', bgblur.model_for({}, {**ON, 'background_blur_gpu': False})[1])
        (self.folder / 'keep.onnx').unlink()
        self.assertIn('keep.onnx', bgblur.model_for({}, ON)[1])

    def _open(self, now=None, model=None, part='DmlExecutionProvider'):
        out = io.StringIO()
        with mock.patch.object(card, 'provider', return_value=part), mock.patch.object(card, 'state', return_value=now), \
                mock.patch.object(matanyone, 'Model', side_effect=model or (lambda part: 'the model')), redirect_stdout(out):
            return matanyone.open_model(ON), out.getvalue()

    def test_one_line_when_it_can_not_be_opened(self):
        full = {'total_mb': 4096, 'used_mb': 3500}
        got, said = self._open(full)
        self.assertIsNone(got)
        self.assertIn('no room', said)
        self.assertEqual(said.count('\n'), 1)
        self.assertFalse(matanyone.has_room(full))
        self.assertIsNone(self._open(part=None)[0])
        got, said = self._open(model=RuntimeError('broken file'))
        self.assertIsNone(got)
        self.assertIn('could not be loaded', said)
        self.assertNotIn('commercial', said)

    def test_the_licence_is_said_once(self):
        got, said = self._open({'total_mb': 4096, 'used_mb': 500})
        self.assertEqual(got, 'the model')
        self.assertIn('NON-COMMERCIAL', said)
        self.assertEqual(self._open()[1], '')

    def test_the_list_of_what_runs_on_the_card(self):
        def row(cfg, tried=lambda key: True):
            with mock.patch.object(card, '_add_on_state', return_value=(True, '')), mock.patch.object(card, 'writes', return_value=True), \
                    mock.patch.object(card, 'reads_at_all', return_value=True):
                return next(r[2:] for r in card.listing({'device': 'cpu', **cfg}, tried) if r[1] == 'outline-fine')
        self.assertEqual(row(ON), (True, ''))
        self.assertIn('not switched on', row({})[1])
        (self.folder / 'look.onnx').unlink()
        self.assertIn('look.onnx', row(ON)[1])


def io_of(**shapes):
    return [types.SimpleNamespace(name=k, shape=list(s), type=t) for k, (s, t) in shapes.items()]


class GettingIt(Files):
    """`blur --get-model`: the licence first, the files only after his yes, each one checked."""

    def setUp(self):
        super().setUp()
        self.page = self.folder.parent / 'page'
        self.page.mkdir()
        self.files = {}
        for f in self.folder.glob('*.onnx'):
            body = f.stem.encode() * 100
            (self.page / f.name).write_bytes(body)
            self.files[f.name] = (len(body), hashlib.sha256(body).hexdigest())
            f.unlink()

    def get(self, agree, where=None, files=None):
        out = io.StringIO()
        with redirect_stdout(out):
            return matanyone.get(agree, where or self.page.as_uri(), files or self.files), out.getvalue()

    def test_the_licence_comes_first_and_nothing_is_fetched(self):
        with mock.patch.object(matanyone.urllib.request, 'urlopen', side_effect=AssertionError('fetched without his yes')):
            got, said = self.get(False)
        self.assertFalse(got)
        for words in ('NON-COMMERCIAL', '109 MB', '--agree', '"rvm"'):
            self.assertIn(words, said)

    def test_his_yes_brings_the_files_with_the_licence_beside_them(self):
        self.assertTrue(matanyone.could_have_it(ON))
        self.assertTrue(self.get(True)[0])
        self.assertEqual(matanyone.files_missing(), [])
        self.assertFalse(matanyone.could_have_it(ON))                                           # here: he is not asked any more
        text = (self.folder / 'LICENCE.txt').read_text(encoding='utf-8')
        self.assertIn('S-Lab License 1.0', text)
        self.assertIn('Redistributions in binary form must reproduce', text)
        with mock.patch.object(matanyone.urllib.request, 'urlopen', side_effect=AssertionError('fetched twice')):
            self.assertIn('here already', self.get(True)[1])

    def test_a_wrong_file_a_missing_page_and_no_internet_leave_todays_model(self):
        got, said = self.get(True, files={**self.files, 'look.onnx': (self.files['look.onnx'][0], '0' * 64)})
        self.assertFalse(got)
        self.assertIn('thrown away', said)
        self.assertEqual([f.name for f in self.folder.iterdir()], ['begin.onnx'])               # (the right one stays, no half files)
        gone = matanyone.urllib.error.HTTPError('u', 404, 'Not Found', None, None)
        for wrong, words in ((gone, 'not on EditKaro'), (OSError('no route'), 'no connection')):
            with mock.patch.object(matanyone.urllib.request, 'urlopen', side_effect=wrong):
                got, said = self.get(True)
            self.assertFalse(got)
            self.assertIn(words, said)
            self.assertIn('works with the other model', said)

    def test_only_asked_where_it_would_run(self):
        self.assertFalse(matanyone.could_have_it({'background_blur_model': 'rvm'}))              # his no
        self.assertFalse(matanyone.could_have_it({**ON, 'background_blur_gpu': False}))
        with mock.patch.dict(os.environ, {'EDITKARO_CARD': 'off'}):
            self.assertFalse(matanyone.could_have_it(ON))

    def test_it_is_the_model_of_the_repo_and_its_files_never_are(self):
        """The owner, 25 Dec 2026: the better model for everybody. Its licence keeps the files themselves out."""
        self.assertEqual(load_json(ROOT / 'settings.json')['background_blur_model'], matanyone.NAME)
        self.assertEqual(sorted(matanyone.FILES), sorted(f'{g}.onnx' for g in matanyone.GRAPHS))
        kept = subprocess.run(['git', 'ls-files', '*.onnx'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(kept.stdout.strip(), '')


class Graph:
    """A graph that writes down what it was asked and answers with the number of the picture."""
    F, U, N = 'tensor(float)', 'tensor(uint8)', 'tensor(int32)'

    def __init__(self, ins, outs):
        self.ins, self.outs = io_of(**ins), io_of(**outs)

    def get_inputs(self):
        return self.ins

    def get_outputs(self):
        return self.outs

    def run(self, names, feed):
        assert set(feed) == {i.name for i in self.ins}
        n = float(feed['image'].flat[0]) if 'image' in feed else float(feed['msk_value'].flat[0])
        self.last = feed
        return [np.full([int(v) for v in o.shape], n, np.uint8 if o.type == self.U else np.float32) for o in self.outs]


def made_up():
    F, U, N = Graph.F, Graph.U, Graph.N
    state = {'msk_value': ((1, 2), F), 'mask16': ((1, 1), F), 'key': ((1, 2), F), 'shrink_root': ((1, 1), F)}
    memory = {'mem_feat_lv2': ((20, 3), F), 'mem_value': ((2, 20), F), 'mem_keep': ((1,), N)}
    look = Graph({'image': ((1, 3, 9, 16), U), 'first': ((1,), F), 'last_msk_value': ((1, 2), F), 'obj_mem': ((1, 2), F), **memory},
                 {'outline': ((1, 1, 9, 16), U), **state})
    keep = Graph(state, {'feat_lv2': ((4, 3), F), 'value': ((2, 4), F), 'obj_mem_out': ((1, 2), F)})
    begin = Graph({'image': ((1, 3, 9, 16), U), 'mask': ((1, 1, 9, 16), F)}, state)
    return {'look': look, 'keep': keep, 'begin': begin}


class Memory(unittest.TestCase):
    """The five pages: the good moment stays in the first one, the other four are written in turn."""

    def finder(self):
        graphs = made_up()
        with mock.patch.object(matanyone.Model, 'open', lambda self, name: graphs[name]):
            model = matanyone.Model(folder='.')
            return matanyone.Finder(model, np.full((9, 16, 3), 200, np.uint8), np.full((9, 16), 255, np.uint8)), graphs

    def pages(self, f):
        rows, cols = f.have['mem_feat_lv2'][::4, 0], f.have['mem_value'][0, ::4]
        self.assertEqual(rows.tolist(), cols.tolist())
        return [int(x) for x in rows]

    def test_the_good_moment_is_never_written_over(self):
        f, graphs = self.finder()
        self.assertIs(f.m.begin, graphs['begin'])       # (closed alone, it took today's model down with it)
        self.assertEqual(self.pages(f), [200, 0, 0, 0, 0])
        self.assertEqual(f.have['mem_feat_lv2'][4:, -1].tolist(), [1.0] * 16)                   # nobody wrote there yet
        self.assertEqual(int(f.have['mem_keep'][0]), 4)
        f.rewind()
        for k in range(1, 26):
            a = f(np.full((9, 16, 3), k, np.uint8))
            self.assertEqual((a.shape, int(a[0, 0])), ((9, 16), k))
        self.assertEqual(self.pages(f), [200, 25, 10, 15, 20])                                  # a new page every 5 looks
        self.assertEqual(int(f.have['mem_keep'][0]), round(20 * matanyone.RECALL))
        self.assertEqual(int(graphs['look'].last['first'][0]), 0)
        f.rewind()                                                                              # the next stretch: from the good moment
        self.assertEqual(self.pages(f), [200, 0, 0, 0, 0])

    def test_its_own_picture_size(self):
        f, _ = self.finder()
        self.assertEqual(f.rewind()(np.zeros((18, 32, 3), np.uint8)).shape, (18, 32))

    def test_the_card_stopping_is_said(self):
        f, graphs = self.finder()
        with mock.patch.object(graphs['look'], 'run', side_effect=ValueError('device removed')):
            with self.assertRaises(matanyone.Stopped) as e:
                f(np.zeros((9, 16, 3), np.uint8))
        self.assertFalse(e.exception.lost)

    def test_a_good_moment_holds_none_of_the_room(self):
        rng = np.random.default_rng(3)
        room = rng.integers(40, 220, (90, 160, 3)).astype(np.uint8)
        plate = {'ref': room, 'ok': np.ones((90, 160), bool)}
        pic = room.copy()
        pic[30:, 60:100] = (200, 30, 40)
        him = np.zeros((90, 160), np.uint8)
        him[30:, 60:100] = 255
        bag = him.copy()
        bag[50:, 100:130] = 255                                                                 # the bag behind him taken for him
        fuzzy = him.copy()
        fuzzy[25:30, 60:100] = 128
        score = [matanyone.moment_score(pic, a, plate) for a in (him, fuzzy, bag)]
        self.assertEqual(score, sorted(score))
        self.assertGreater(score[2], 5 * score[0] + 0.1)


class WhatItMisses(unittest.TestCase):
    """bgblur.Watch: a hand that comes in from the side is shown to the better model; a bag or the wall never is."""
    HAND, BAG = (205, 140, 120), (20, 20, 24)

    def setUp(self):
        room = np.random.default_rng(5).integers(90, 130, (540, 960, 1)).repeat(3, 2).astype(np.uint8)
        room[60:200, 40:160] = (200, 150, 120)                                                  # a picture on the wall, the colour of skin
        self.room = cv2_big(room)
        self.plate = {'ref': bgblur.plate_small(self.room), 'ok': np.ones((540, 960), bool)}
        self.him = np.zeros((1080, 1920), np.uint8)
        self.him[300:, 700:1200] = 255

    def look(self, colour=None, today=True, looks=1):
        """-> what the watch gives back for a thing of this colour at the right side; how often today's model was asked."""
        pic, asked = self.room.copy(), []
        pic[300:, 700:1200] = (30, 30, 120)
        if colour:
            pic[700:900, 1700:] = colour

        def sees(m, rgb):
            asked.append(rgb.shape)
            a = np.zeros(rgb.shape[:2], np.float32)
            a[75:, 175:300] = 1
            if today:
                a[175:225, 425:] = 1
            return a
        watch = bgblur.Watch(None, self.plate)
        with mock.patch.object(bgblur.Matte, '__call__', sees):
            got = [watch(pic, self.him) for _ in range(looks)]
        return got[-1], len(asked) // bgblur.WARM

    def test_a_hand_is_given_back(self):
        got, asked = self.look(self.HAND)
        self.assertEqual((got.shape, asked), ((1080, 1920), 1))
        self.assertGreater(got[720:880, 1720:].min(), 250)
        self.assertEqual(int(got[:600].max()), 0)                                               # only the hand, not all of today's outline

    def test_the_room_and_a_bag_are_not(self):
        for colour in (None, self.BAG):
            got, asked = self.look(colour)
            self.assertIsNone(got)
            self.assertEqual(asked, 0)                                                          # today's model is not even asked

    def test_what_is_not_him_is_left_alone_for_a_while(self):
        got, asked = self.look(self.HAND, today=False, looks=bgblur.WATCH_REST)
        self.assertIsNone(got)
        self.assertEqual(asked, 1)
        self.assertEqual(self.look(self.HAND, today=False, looks=bgblur.WATCH_REST + 1)[1], 2)

    def test_it_is_shown_to_the_model_once(self):
        graphs = made_up()
        hand = np.zeros((9, 16), np.uint8)
        hand[4:, 12:] = 90
        watch = mock.Mock(side_effect=[None, hand, None])
        with mock.patch.object(matanyone.Model, 'open', lambda self, name: graphs[name]):
            f = matanyone.Finder(matanyone.Model(folder='.'), np.full((9, 16, 3), 200, np.uint8), np.full((9, 16), 255, np.uint8), watch)
        f.rewind()
        looks = [f(np.full((9, 16, 3), 40, np.uint8)) for _ in range(3)]
        self.assertEqual([int(a[8, 15]) for a in looks], [40, 90, 40])
        self.assertAlmostEqual(float(graphs['begin'].last['mask'][0, 0, 8, 15]), 90 / 255, places=5)
        self.assertEqual((f.shown, f.learned), (1, 2))                                          # a second page: the first one stays
        self.assertEqual(int(f.have['mem_feat_lv2'][0, 0]), 200)


class AtTheWrist(unittest.TestCase):
    """EK-031, wrist.Wrist: a black watch the model left out of him is given back; the room, a shadow and a lamp never are."""
    SKIN, WATCH = (205, 140, 120), (18, 18, 22)

    def setUp(self):
        room = np.random.default_rng(7).integers(170, 190, (540, 960, 1)).repeat(3, 2).astype(np.uint8)
        self.room = cv2_big(room)
        self.plate = {'ref': bgblur.plate_small(self.room), 'ok': np.ones((540, 960), bool)}
        self.asked = []

    def picture(self, watch=WATCH, at=(1300, 700)):
        """His hand above a watch and the arm below it; the model's outline has the hand and the arm, not the watch."""
        pic, him = self.room.copy(), np.zeros((1080, 1920), np.uint8)
        x, y = at
        for y0, y1, colour in ((y - 220, y, self.SKIN), (y, y + 70, watch), (y + 70, 1080, self.SKIN)):
            pic[y0:y1, x:x + 130] = colour
            if colour is not watch:
                him[y0:y1, x:x + 130] = 255
        return pic, him

    def finds(self, x=1365, y=690, r=170, times=99):
        def find(rgb, near_x, near_y):
            self.asked.append((round(near_x), round(near_y)))
            return [(x, y, r)] if len(self.asked) <= times else []
        return find

    def kept(self, got, at=(1300, 700)):
        x, y = at
        return float((got[y + 8:y + 62, x + 8:x + 122] > 200).mean())

    def test_the_strap_is_his_and_the_room_is_not(self):
        pic, him = self.picture()
        got = wrist.Wrist(self.plate, self.finds())(pic, him)
        self.assertGreater(self.kept(got), 0.98)
        there = him.copy()
        there[690:780, 1290:1440] = 255
        self.assertEqual(int(got[there == 0].max()), 0)                                         # no ring of sharp room around it
        self.assertLess(abs(self.asked[0][0] - 1365) + abs(self.asked[0][1] - 735), 12)

    def test_a_hand_at_the_edge_of_the_picture(self):
        pic, him = self.picture(at=(1790, 900))
        got = wrist.Wrist(self.plate, self.finds(1855, 890))(pic, him)
        self.assertGreater(self.kept(got, (1790, 900)), 0.95)

    def test_without_a_hand_nothing_is_added(self):
        pic, him = self.picture()
        self.assertIs(wrist.Wrist(self.plate, lambda *a: [])(pic, him), him)                    # a black thing beside him: not at a wrist
        self.assertIs(wrist.Wrist(self.plate, self.finds(1365, 100, 120))(pic, him), him)       # a hand far from it
        self.assertIs(wrist.Wrist(None, self.finds())(pic, him), him)                           # no learned room: nothing to compare with

    def test_the_hand_finder_is_not_even_asked_when_nothing_is_left_out(self):
        pic, him = self.picture()
        him[700:770, 1300:1430] = 255
        self.assertIs(wrist.Wrist(self.plate, self.finds())(pic, him), him)
        shade = self.room.copy()
        shade[700:900, 1430:1560] = (self.room[700:900, 1430:1560] * 0.7).astype(np.uint8)      # his arm's shadow on the wall
        shade[him > 0] = pic[him > 0]
        self.assertIs(wrist.Wrist(self.plate, self.finds())(shade, him), him)
        self.assertEqual(self.asked, [])

    def left_out(self, pic, him):
        return wrist.Wrist(self.plate, self.finds())(pic, him) is not him

    def test_a_thin_line_and_a_dark_room_do_not_join(self):
        pic, him = self.picture(watch=(204, 139, 119))
        him[700:770, 1300:1430] = 255
        pic[620:760, 1430:1450] = 30                                                            # a line along his arm: the edge of something
        self.assertFalse(self.left_out(pic, him))
        pic[620:760, 1430:1500] = 30                                                            # (as wide as a watch: it would)
        self.assertTrue(self.left_out(pic, him))
        self.room[600:900, 1200:1550] = 60                                                      # a black bag behind the black watch
        self.plate['ref'] = bgblur.plate_small(self.room)
        pic, him = self.picture()
        self.assertFalse(self.left_out(pic, him))
        self.assertTrue(self.left_out(self.picture(watch=(120, 125, 130))[0], him))             # its face shines: that is told from the bag

    def test_something_of_the_room_that_moved_a_little_stays_blurred(self):
        for x in range(1430, 1590, 80):                                                         # a garland behind his arm: gold and red
            self.room[600:760, x:x + 40], self.room[600:760, x + 40:x + 80] = (220, 180, 40), (120, 20, 30)
        self.plate['ref'] = bgblur.plate_small(self.room)
        mine = np.zeros((270, 480), np.uint8)
        mine[160:180, 350:390] = 255                                                            # (found beside his watch by mistake)
        got = wrist.Wrist(self.plate).fine(np.roll(self.room, 6, 1), mine)
        self.assertLess(float((got[640:720, 1400:1560] > 60).mean()), 0.01)

    def test_a_spot_that_is_not_at_a_wrist_is_left_alone_for_a_while(self):
        w = wrist.Wrist(self.plate, self.finds(1365, 100, 120))
        for _ in range(wrist.ASK_EVERY):
            w(*self.picture())
        self.assertEqual(len(self.asked), 1)
        for _ in range(wrist.ASK_EVERY):
            w(*self.picture())
        self.assertEqual(len(self.asked), 2)

    def test_a_copy_made_before_stays_and_the_way_back_makes_it_again(self):
        now, off = bgblur.sig(0.5), bgblur.sig(0.5, cfg={'blur_keep_wrist': False})
        self.assertEqual((now['wrist'], 'wrist' in off), (wrist.VERSION, False))
        self.assertTrue(bgblur.made_so(off, now))                                               # from before the step: no long job for it
        self.assertFalse(bgblur.made_so(now, off))                                              # switched off after it was made with it
        self.assertFalse(bgblur.made_so({**now, 'wrist': 0}, now))
        self.assertFalse(bgblur.made_so(bgblur.sig(0.8, cfg={'blur_keep_wrist': False}), now))
        self.assertFalse(bgblur.made_so(None, now))
        self.assertIsNone(wrist.for_stretch(self.plate, {'blur_keep_wrist': False}))
        self.assertIsNone(wrist.for_stretch(None, {}))
        self.assertIsNotNone(wrist.for_stretch(self.plate, {}))

    def test_the_room_never_joins_where_it_was_not_learned(self):
        pic, him = self.picture()
        self.plate['ok'][:] = False
        self.assertIs(wrist.Wrist(self.plate, self.finds())(pic, him), him)

    def test_it_is_followed_when_the_hand_is_not_found_for_a_moment(self):
        w = wrist.Wrist(self.plate, self.finds(times=1))
        got = [w(*self.picture(at=(1300 + 6 * k, 700))) for k in range(wrist.KEEP_LOOKS + 4)]
        held = [self.kept(g, (1300 + 6 * k, 700)) > 0.9 for k, g in enumerate(got)]
        self.assertEqual(held, [True] * (wrist.KEEP_LOOKS + 1) + [False] * 3)
        self.assertLess(len(self.asked), wrist.KEEP_LOOKS)                                      # not at every picture
        w.rewind()
        self.assertFalse(self.kept(w(*self.picture())) > 0.9)                                   # another stretch: from the beginning

    def test_where_the_watch_sits(self):
        hand = np.zeros((21, 2))
        hand[0], hand[9], hand[5], hand[17] = (500, 500), (500, 400), (460, 410), (540, 410)    # a hand pointing up
        x, y, r = wrist.reach_of(hand)
        self.assertEqual(round(x), 500)
        self.assertTrue(500 < y < 560 and 60 < r < 100)


def cv2_big(pic):
    import cv2
    return cv2.resize(pic, (1920, 1080), interpolation=cv2.INTER_LINEAR)


class Differ(unittest.TestCase):
    def test_only_what_matters_is_shown(self):
        rng = np.random.default_rng(4)
        room = rng.integers(40, 220, (270, 480, 3)).astype(np.uint8)
        plate = {'ref': bgblur.plate_small(room), 'ok': np.ones((135, 240), bool)}
        pic = room.copy()
        pic[100:, 180:300] = (200, 30, 40)
        him = np.zeros((270, 480), np.uint8)
        him[100:, 180:300] = 255
        self.assertEqual(bgblur.differ(him, him, pic, plate), [])
        no_hand = him.copy()
        no_hand[120:180, 270:300] = 0                                                           # the better one loses a hand
        self.assertEqual([x[1] for x in bgblur.differ(him, no_hand, pic, plate)], ['left out'])
        self.assertEqual(bgblur.differ(no_hand, him, pic, plate), [])                           # ... finds one: fine
        bag = him.copy()
        bag[150:, 300:340] = 255
        self.assertEqual(bgblur.differ(bag, him, pic, plate), [])                               # today's keeps the room: fine
        self.assertEqual([x[1] for x in bgblur.differ(him, bag, pic, plate)], ['room kept'])


class ReadAhead(unittest.TestCase):
    def test_in_order_with_its_errors_and_stopped_early(self):
        self.assertEqual(list(card.read_ahead(iter(range(50)), 3)), list(range(50)))

        def breaks():
            yield 1
            raise OSError('gone')
        got = card.read_ahead(breaks(), 3)
        self.assertEqual(next(got), 1)
        self.assertRaises(OSError, next, got)
        seen = []

        def many():
            for k in range(1000):
                seen.append(k)
                yield k
        it = card.read_ahead(many(), 3)
        next(it)
        it.close()
        self.assertLess(len(seen), 20)

    def test_a_job_tries_itself_once(self):
        calls = []
        with mock.patch.dict(card._READS, clear=True):
            for _ in range(2):
                self.assertTrue(card.tried_once('room-over', 'a.mp4', lambda: calls.append(1) or True))
            self.assertFalse(card.tried_once('room-over', 'b.mp4', mock.Mock(side_effect=OSError())))
        self.assertEqual(len(calls), 1)


class OnTheCard(unittest.TestCase):
    def test_the_pictures_stay_there_only_where_the_card_does_all_of_it(self):
        enc = ['-c:v', 'hevc_nvenc', '-cq', '18', '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1']
        with mock.patch.object(card, 'allowed', return_value=True), mock.patch.object(card, 'reads', return_value=['-hwaccel', 'cuda']), \
                mock.patch.object(card, 'stays', return_value='nv12') as stays, mock.patch.object(bgblur, 'lays_on_card', return_value=True):
            self.assertTrue(bgblur.on_card('a.mp4', 3840, 2160, enc))
            self.assertFalse(bgblur.on_card('a.mp4', 3840, 2160, ['-c:v', 'dnxhd']))              # the edit copies' format
            stays.return_value = 'p010le'                                                       # 10 bits: the processor, as before
            self.assertFalse(bgblur.on_card('a.mp4', 3840, 2160, enc))
        with mock.patch.object(card, 'ffmpeg_args', return_value={'read': ['-hwaccel', 'cuda'], 'write': 'hevc_nvenc'}):
            read, _, _, _, _, end = bgblur.part_args('a.mp4', None, 1.0, 30, Fraction(30), enc, True)
            self.assertIn('-hwaccel_output_format', read)
            self.assertNotIn('-pix_fmt', end)                                                   # (the pictures are the card's own)
            self.assertIn('hvc1', end)
            self.assertIn('-pix_fmt', bgblur.part_args('a.mp4', None, 1.0, 30, Fraction(30), enc)[-1])


class Fine:
    """A made-up better model: `him` is its outline; what `act` gives instead for a stretch: None (fine), 'lost' or 'card'."""
    warm = 1

    def __init__(self, act):
        self.act, self.k = act, -1

    def rewind(self):
        self.k += 1
        return self

    def __call__(self, rgb):
        now = self.act[self.k] if self.k < len(self.act) else None
        if now == 'card':
            raise matanyone.Stopped('the graphics card stopped in it')
        a = np.zeros(rgb.shape[:2], np.uint8)
        if now != 'lost':
            a[40:, 100:220] = 255
        return a


@unittest.skipUnless(FFMPEG, 'needs ffmpeg')
class TakesOver(test_blur.FrameOnFrame):
    """The whole run with the better model: today's does what it can't, every picture in its place."""

    def make(self, pdir, act=(), opens=True):
        self.said = io.StringIO()
        with mock.patch.object(bgblur, 'model_for', return_value=('better-1', '')), redirect_stdout(self.said), \
                mock.patch.object(matanyone, 'open_model', return_value=mock.Mock() if opens else None), \
                mock.patch.object(matanyone, 'has_room', return_value=opens), \
                mock.patch.object(matanyone, 'start', return_value=Fine(act)), mock.patch.object(bgblur, 'compare'):
            return super().make(pdir)

    def test_it_loses_him_in_one_stretch(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, t = self.project(d, [(2, 5), (8, 12)])
            state, made = self.make(pdir, [None, 'lost'])
            self.assertEqual(made, [(0, 75), (135, 60), (135, 60), (255, 90), (435, 90)])        # that one a second time, by today's
            self.check(state, pdir, t, lambda f: 75 <= f < 135 or 345 <= f < 435)
            row = state['files'][str(self.src)]
            self.assertEqual(row['by_today'], [[135, 195, 'it lost him', False]])
            self.assertEqual(row['sig']['model'], 'better-1')
            self.assertEqual(self.make(pdir)[1], [])                                            # it would lose him again: kept

    def test_the_card_stops_or_is_full(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, t = self.project(d, [(2, 5), (8, 12)])
            state, made = self.make(pdir, [None, 'card'])
            self.assertEqual(made, [(0, 75), (135, 60), (135, 60), (255, 90), (435, 90)])        # the rest by today's too
            self.check(state, pdir, t, lambda f: 75 <= f < 135 or 345 <= f < 435)
            self.assertEqual([x[:2] for x in state['files'][str(self.src)]['by_today']], [[135, 195], [255, 345], [435, 525]])
            self.assertEqual(self.make(pdir, opens=False)[1], [])                               # still full: nothing made again
            state, made = self.make(pdir)                                                       # room now: only those
            self.assertEqual(made, [(135, 60), (255, 90), (435, 90)])
            self.assertEqual(state['files'][str(self.src)]['by_today'], [])
            self.check(state, pdir, t, lambda f: 75 <= f < 135 or 345 <= f < 435)
            left = [p.name for p in bgblur.work_dir(pdir, self.src).glob('*.tmp.*')]
            self.assertEqual(left, [])

    def test_the_time_counts_parts_made_another_way(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, t = self.project(d, [(2, 5)])
            with mock.patch.object(bgblur, 'WORK_W', W):
                fresh = bgblur.work_left(pdir, t, {}, 0.5)
                self.make(pdir)
                with mock.patch.object(bgblur, 'model_for', return_value=('better-1', '')):
                    self.assertEqual(bgblur.work_left(pdir, t, {}, 0.5)['blur'], 0)
                self.assertEqual(bgblur.work_left(pdir, t, {}, 0.5)['blur'], fresh['blur'])      # switched off again: all of it
                self.assertGreater(fresh['blur'], 0)

    def test_which_model_is_kept_for_one_video(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, _ = self.project(d, [(2, 5)])
            for said, kept in (('today', 'rvm'), ('better', matanyone.NAME)):
                with mock.patch('sys.argv', ['blur', 'p', '--model', said]), mock.patch.object(bgblur, 'project_dir', return_value=pdir), \
                        redirect_stdout(io.StringIO()):
                    bgblur.main()
                self.assertEqual(load_json(pdir / 'project.json')['background_blur_model'], kept)

    def test_nothing_to_make_still_says_why_it_is_todays(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, _ = self.project(d, [(2, 5)])
            super().make(pdir)
            p = load_json(pdir / 'project.json', {}) or {}
            self.enterContext(mock.patch('editkaro.export.copies_wanted', return_value=(False, '')))
            save_json(pdir / 'project.json', {**p, 'background_blur_model': matanyone.NAME})
            out = io.StringIO()
            with mock.patch.object(matanyone, 'files_missing', return_value=['look.onnx']), redirect_stdout(out), \
                    mock.patch.object(bgblur, 'WORK_W', W):
                bgblur.make(pdir)
            self.assertIn("today's model did it, not the better one: its files are not here (look.onnx", out.getvalue())
            self.assertIn('nothing changed', out.getvalue())

    def test_the_two_models_compared_before_the_run(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, t = self.project(d, [])
            save_json(bgblur.state_file(pdir), {'room': {'busy': True}})
            him = np.zeros((HT, W), np.uint8)
            him[40:, 100:220] = 255
            wide = him.copy()
            wide[60:120, 220:260] = 255                                                          # today's: more of "him" than the better one
            who = types.SimpleNamespace(sess=None, card_stopped=mock.Mock())
            self.enterContext(mock.patch.object(bgblur, 'CHECK_MOMENTS', 1))                    # (not looked for again)
            args = (pdir, who, Fine(()), t, str(self.src), None, False)
            out = io.StringIO()
            with mock.patch.object(bgblur, 'WORK_W', W), mock.patch.object(bgblur, 'settings', return_value={}), redirect_stdout(out):
                bgblur.compare(*args, moments=[(0.1, str(self.src), 60, him)])
                self.assertIn('agree', out.getvalue())
                bgblur.compare(*args, moments=[(0.1, str(self.src), 60, wide)])
                self.assertNotIn('differ', out.getvalue())                                      # once a recording
                save_json(bgblur.state_file(pdir), {})
                bgblur.compare(*args, moments=[(0.1, str(self.src), 60, wide)])
            self.assertIn('differ at 1 of the', out.getvalue())
            self.assertIn('--model today', out.getvalue())
            self.assertTrue((pdir / 'blur' / 'CHECK-raw.jpg').exists())


for name in [n for n in dir(test_blur.FrameOnFrame) if n.startswith('test_') and n not in vars(TakesOver)]:
    setattr(TakesOver, name, None)                      # (run once, there)


if __name__ == '__main__':
    unittest.main()
