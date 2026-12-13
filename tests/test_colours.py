"""1.7.0: brand colours: where they come from, the readability check, suggestions from a logo or a room, the pop-ups."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import colours, polish


def brand_dict(folder, name='mychannel', logo=None):
    return {'name': name, 'folder': Path(folder), 'logo': logo, 'outro': None, 'fonts': []}


class Arithmetic(unittest.TestCase):
    def test_contrast_is_wcag(self):
        self.assertAlmostEqual(colours.contrast((0, 0, 0), (255, 255, 255)), 21.0, places=2)
        self.assertAlmostEqual(colours.contrast((90, 30, 200), (90, 30, 200)), 1.0)

    def test_hex_both_ways(self):
        self.assertEqual(colours.to_rgb('#FFD60A'), (255, 214, 10))
        self.assertEqual(colours.to_rgb('fd0'), (255, 221, 0))
        self.assertIsNone(colours.to_rgb('yellow'))
        self.assertEqual(colours.to_hex((255, 214, 10)), '#FFD60A')

    def test_words_on_a_button_pick_the_readable_one(self):
        self.assertEqual(colours.on('#FFD60A'), '#101014')        # dark words on yellow
        self.assertEqual(colours.on('#1B2A8F'), '#FFFFFF')        # white words on deep blue


class WhereTheyComeFrom(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pdir = Path(self.tmp.name) / 'proj'
        self.pdir.mkdir()
        (self.pdir / 'project.json').write_text('{}', encoding='utf-8')
        self.bdir = Path(self.tmp.name) / 'brand' / 'mychannel'
        self.bdir.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def palette(self, cfg=None, b='brand'):
        with mock.patch.object(colours, 'settings', return_value=cfg or {}):
            return colours.palette(self.pdir, brand_dict(self.bdir) if b == 'brand' else b)

    def test_nothing_set_is_editkaros_own_as_before(self):
        p = self.palette()
        self.assertEqual({r: colours.to_hex(p[r]) for r in colours.ROLES}, colours.EDITKARO)
        self.assertEqual(set(p['from'].values()), {'EditKaro'})
        self.assertEqual(p['warnings'], [])

    def test_this_video_then_brand_then_settings_role_by_role(self):
        (self.bdir / 'colours.json').write_text(json.dumps({'accent': '#E63946', 'background': '#1D1B3A'}), 'utf-8')
        (self.pdir / 'project.json').write_text(json.dumps({'colours': {'accent': '#2EC4B6'}}), 'utf-8')
        p = self.palette({'colours': {'accent2': '#FF9F1C', 'background': '#000000'}})
        self.assertEqual(colours.to_hex(p['accent']), '#2EC4B6')
        self.assertEqual(p['from']['accent'], 'this video')
        self.assertEqual(colours.to_hex(p['background']), '#1D1B3A')
        self.assertEqual(p['from']['background'], 'brand mychannel')
        self.assertEqual(colours.to_hex(p['accent2']), '#FF9F1C')
        self.assertEqual(p['from']['text'], 'EditKaro')

    def test_the_american_spelling_and_bad_values(self):
        (self.bdir / 'colors.json').write_text(json.dumps({'accent': 'red', 'text': '#EEE'}), 'utf-8')
        p = self.palette()
        self.assertEqual(colours.to_hex(p['text']), '#EEEEEE')
        self.assertEqual(p['from']['accent'], 'EditKaro')         # "red" is not a code: left to the next place

    def test_hard_to_read_is_warned_never_changed(self):
        (self.bdir / 'colours.json').write_text(json.dumps({'background': '#F4F1DE', 'text': '#FFFFFF',
                                                            'accent': '#F2E8CF'}), 'utf-8')
        p = self.palette()
        self.assertEqual(colours.to_hex(p['text']), '#FFFFFF')
        self.assertEqual(len(p['warnings']), 3)                 # EditKaro's light-blue second accent too
        self.assertIn('words', p['warnings'][0])
        self.assertIn('the accent', p['warnings'][1])
        self.assertIn('second accent', p['warnings'][2])

    def test_save_for_the_brand_or_this_video(self):
        b = brand_dict(self.bdir)
        where, note = colours.save(self.pdir, {'accent': '#e63946', 'oops': 1}, b=b)
        self.assertEqual((where, note), (self.bdir / 'colours.json', None))
        self.assertEqual(json.loads(where.read_text('utf-8')), {'accent': '#E63946'})
        colours.save(self.pdir, {'text': '#FAFAFA'}, b=b)                       # adds, keeps the accent
        self.assertEqual(len(json.loads(where.read_text('utf-8'))), 2)
        where, _ = colours.save(self.pdir, {'accent': '#2EC4B6'}, this_video=True, b=b)
        self.assertEqual(json.loads(where.read_text('utf-8'))['colours'], {'accent': '#2EC4B6'})

    def test_no_brand_keeps_them_for_this_video_and_says_so(self):
        where, note = colours.save(self.pdir, {'accent': '#2EC4B6'}, b=None)
        self.assertEqual(where.name, 'project.json')
        self.assertIn('this video only', note)


class Suggestions(unittest.TestCase):
    def test_a_colourful_room_gives_a_readable_palette(self):
        cs = [(0.55, (40, 70, 140)), (0.25, (200, 190, 175)), (0.08, (240, 140, 40)), (0.05, (30, 30, 30))]
        p = colours.make(cs)
        self.assertEqual(colours.check(p), [])
        h = lambda c: colours.hsv(colours.to_rgb(p[c]))[0] * 360
        self.assertTrue(20 <= h('accent') <= 45 or 200 <= h('accent') <= 235)   # the lamp's orange or the wall's blue
        self.assertGreaterEqual(colours.hue_gap(colours.to_rgb(p['accent']), colours.to_rgb(p['accent2'])), 40)
        self.assertLess(colours.hsv(colours.to_rgb(p['background']))[2], 0.2)    # a deep box
        bh = colours.hsv(colours.to_rgb(p['background']))[0] * 360
        self.assertTrue(200 <= bh <= 235)                                          # in the blue wall's mood

    def test_a_grey_room_gives_nothing(self):
        self.assertIsNone(colours.make([(0.7, (120, 120, 120)), (0.3, (220, 220, 220))]))
        self.assertIsNone(colours.make([]))

    def test_a_dark_accent_is_lightened_until_it_shows(self):
        p = colours.make([(0.6, (20, 20, 120)), (0.4, (10, 10, 60))])
        self.assertEqual(colours.check(p), [])

    def test_the_logo_s_plain_background_is_left_out(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as d:
            img = Image.new('RGB', (200, 200), (255, 255, 255))
            ImageDraw.Draw(img).ellipse((40, 40, 160, 160), fill=(220, 30, 60))
            img.save(Path(d) / 'logo.jpg')
            px = colours.logo_pixels(Path(d) / 'logo.jpg')
            cs = colours.clusters(px, 4)
            self.assertGreater(cs[0][0], 0.9)
            self.assertLess(colours.hue_gap(cs[0][1], (220, 30, 60)), 10)
            p = colours.make(cs)
            self.assertLess(colours.hue_gap(colours.to_rgb(p['accent']), (220, 30, 60)), 10)

    def test_the_room_leaves_out_the_person(self):
        frame = np.zeros((360, 640, 3), np.uint8)
        frame[:] = (150, 60, 20)                              # a blue wall (BGR)
        frame[100:360, 250:390] = (30, 180, 240)              # an orange person-shaped block
        face = (0.5, 0.42, 0.25, None)                        # a face in the middle, a quarter of the height
        with mock.patch('editkaro.vision.faces', return_value=[face]):
            px = colours.room_pixels([frame])
        self.assertTrue((px == (20, 60, 150)).all(axis=1).all())   # only the wall is left (RGB)


class PopUps(unittest.TestCase):
    def draw(self, **kw):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            x, y, w, h = polish.text_png(Path(d) / 't.png', 'Ramayan (1987)', 1280, 720, 'left', 'film_title', **kw)
            a = np.asarray(Image.open(Path(d) / 't.png').convert('RGBA'))
        return a, (x, y, w, h)

    def test_editkaro_s_own_look_unchanged(self):
        a, (x, y, w, h) = self.draw()
        self.assertEqual(tuple(a[y + h // 2, x + 2]), (255, 214, 10, 255))       # the yellow bar
        self.assertEqual(tuple(a[y + 3, x + w - 12]), (12, 12, 16, 205))         # the dark box, 80 %

    def test_the_brand_s_colours(self):
        a, (x, y, w, h) = self.draw(colours={'accent': (230, 57, 70), 'background': (29, 27, 58)})
        self.assertEqual(tuple(a[y + h // 2, x + 2]), (230, 57, 70, 255))
        self.assertEqual(tuple(a[y + 3, x + w - 12]), (29, 27, 58, 205))

    def test_build_sets_the_video_s_colours(self):
        old = polish._COLOURS
        try:
            polish._COLOURS = {'accent': (46, 196, 182)}
            a, (x, y, w, h) = self.draw()
            self.assertEqual(tuple(a[y + h // 2, x + 2]), (46, 196, 182, 255))
        finally:
            polish._COLOURS = old


if __name__ == '__main__':
    unittest.main()
