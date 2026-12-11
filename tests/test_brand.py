"""1.0.0: brands (ClipKaro's folder per brand), the round logo, the brand handed to PostKaro, settings.local.json."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import brand, common, polish


def picture(path, rgba):
    from PIL import Image
    img = Image.fromarray(np.asarray(rgba, dtype=np.uint8), 'RGBA')
    (img.convert('RGB') if Path(path).suffix.lower() in ('.jpg', '.jpeg') else img).save(path)


class Brands(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name) / 'brand'
        self.pdir = Path(self.tmp.name) / 'proj'
        self.pdir.mkdir()
        (self.pdir / 'project.json').write_text('{}', encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, name, logo='logo.png', outro=None):
        d = self.base / name if name else self.base
        d.mkdir(parents=True, exist_ok=True)
        if logo:
            picture(d / logo, np.full((40, 40, 4), 200))
        if outro:
            (d / outro).write_bytes(b'not really a video')
        return d

    def choose(self, cfg=None):
        with mock.patch.object(brand, 'settings', return_value=cfg or {}):
            return brand.choose(self.pdir, self.base)

    def test_one_brand_right_in_the_folder_as_before(self):
        self.make(None, outro='outro.mp4')
        b, note = self.choose()
        self.assertEqual((b['logo'].name, b['outro'].name, note), ('logo.png', 'outro.mp4', None))

    def test_the_only_brand_folder_is_used(self):
        self.make('allthings')
        b, note = self.choose()
        self.assertEqual((b['name'], note), ('allthings', None))

    def test_several_brands_and_none_named_gives_no_logo_and_says_why(self):
        for n in ('allthings', 'animethings', 'gamingthings'):
            self.make(n, logo='logo.jpg' if n == 'animethings' else 'logo.png')
        b, note = self.choose()
        self.assertIsNone(b)
        self.assertIn('3 brands', note)
        self.assertIn('Brand: <name>', note)

    def test_the_video_s_brand_wins_over_the_usual_one(self):
        for n in ('allthings', 'gamingthings'):
            self.make(n)
        b, _ = self.choose({'brand': 'gamingthings'})
        self.assertEqual(b['name'], 'gamingthings')
        brand.set_brand(self.pdir, 'All Things')                 # names compare without case or spaces
        b, _ = self.choose({'brand': 'gamingthings'})
        self.assertEqual(b['name'], 'allthings')
        brand.set_brand(self.pdir, 'none')
        b, note = self.choose({'brand': 'gamingthings'})
        self.assertIsNone(b)
        self.assertIn('no logo', note)

    def test_a_brand_that_does_not_exist_is_never_swapped_for_another(self):
        self.make('allthings')
        brand.set_brand(self.pdir, 'mychannel')
        b, note = self.choose()
        self.assertIsNone(b)
        self.assertIn('no brand "mychannel"', note)
        self.assertIn('allthings', note)

    def test_fonts_the_brand_s_own_first_then_the_shared_ones(self):
        d = self.make('allthings')
        (d / 'fonts').mkdir()
        (self.base / 'fonts').mkdir()
        b, _ = self.choose()
        self.assertEqual(b['fonts'], [d / 'fonts', self.base / 'fonts'])
        self.assertNotIn('fonts', brand.brands(self.base))       # a fonts/ folder is not a brand


class RoundLogo(unittest.TestCase):
    def test_a_square_picture_becomes_round_a_see_through_logo_keeps_its_shape(self):
        square = np.full((100, 100, 4), 255, dtype=np.uint8)
        self.assertTrue(brand.fills_its_box(square))
        r = brand.round_off(square)
        self.assertEqual(r[0, 0, 3], 0)                          # the corner is gone
        self.assertEqual(r[50, 50, 3], 255)                      # the middle stays
        self.assertGreater(r[50, 0, 3], 250)                     # the circle touches the edge
        badge = square.copy()
        badge[:10, :10, 3] = 0
        self.assertFalse(brand.fills_its_box(badge))

    def test_logo_png_rounds_a_busy_square_and_leaves_a_plain_background_alone(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            busy = np.random.default_rng(1).integers(0, 255, (200, 200, 4))
            busy[..., 3] = 255
            picture(d / 'busy.png', busy)
            with mock.patch.object(brand, 'settings', return_value={}):
                x, y, w, h = polish.logo_png(d / 'busy.png', d / 'out.png', 1280, 720)
            from PIL import Image
            a = np.asarray(Image.open(d / 'out.png'))
            self.assertEqual(a[y + 1, x + 1, 3], 0)              # the logo's corner is see-through
            self.assertGreater(a[y + h // 2, x + w // 2, 3], 150)  # its middle is there (70 % visible)
            with mock.patch.object(brand, 'settings', return_value={'logo_shape': 'square'}):
                polish.logo_png(d / 'busy.png', d / 'sq.png', 1280, 720)
            a = np.asarray(Image.open(d / 'sq.png'))
            self.assertGreater(a[y + 1, x + 1, 3], 150)          # "square": the corner stays


class BrandToPostKaro(unittest.TestCase):
    def test_the_post_kit_carries_the_brand_where_postkaro_reads_it(self):
        from editkaro import post
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'proj'
            (pdir / 'final').mkdir(parents=True)
            up = pdir / 'final' / 'proj-upload.mp4'
            up.write_bytes(b'x')
            (pdir / 'project.json').write_text(json.dumps({'resolve': {'finished': {'upload': str(up), 'seconds': 60}}}),
                                               encoding='utf-8')
            (pdir / 'timeline.json').write_text('{}', encoding='utf-8')
            texts = {'youtube': {'title': 't', 'description': 'd', 'tags': []}, 'facebook': {'text': 'f'},
                     'chapters': [], 'teaser': {'instagram': None}}
            info = {'name': 'allthings', 'folder': Path(d), 'logo': None, 'outro': None, 'fonts': []}
            with mock.patch.object(post, 'texts', return_value=(texts, [])), \
                    mock.patch.object(post, '_probe_len', return_value=60.0), \
                    mock.patch.object(post, 'edit_length', return_value=None), \
                    mock.patch.object(brand, 'choose', return_value=(info, None)):
                out, problems, notes = post.kit(pdir)
            self.assertEqual(problems, [])
            self.assertEqual(json.loads((pdir / 'final' / 'kit.json').read_text(encoding='utf-8'))['brand'], 'allthings')
            with mock.patch.object(post, 'texts', return_value=(texts, [])), \
                    mock.patch.object(post, '_probe_len', return_value=60.0), \
                    mock.patch.object(post, 'edit_length', return_value=None), \
                    mock.patch.object(brand, 'choose', return_value=(None, None)):
                post.kit(pdir)
            self.assertFalse((pdir / 'final' / 'kit.json').exists())   # no brand now: no old one left behind


class PrivateSettings(unittest.TestCase):
    def test_settings_local_json_wins_and_can_be_switched_off(self):
        with tempfile.TemporaryDirectory() as d:
            local = Path(d) / 'settings.local.json'
            local.write_text(json.dumps({'brand': 'allthings', 'pad': 0.3}), encoding='utf-8')
            with mock.patch.dict(os.environ, {'EDITKARO_LOCAL_SETTINGS': str(local)}):
                s = common.settings()
                self.assertEqual((s['brand'], s['pad']), ('allthings', 0.3))
            with mock.patch.dict(os.environ, {'EDITKARO_LOCAL_SETTINGS': 'off'}):
                self.assertEqual(common.settings()['brand'], '')
            with mock.patch.dict(os.environ, {'EDITKARO_LOCAL_SETTINGS': str(Path(d) / 'missing.json')}):
                self.assertEqual(common.settings()['brand'], '')   # no file: nothing printed, nothing changed

    def test_git_never_sees_it(self):
        ignored = (common.ROOT / '.gitignore').read_text(encoding='utf-8').splitlines()
        self.assertIn('settings.local.json', ignored)


if __name__ == '__main__':
    unittest.main()
