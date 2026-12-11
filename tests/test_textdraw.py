"""1.0.0: Hindi letters joined on every computer (editkaro/textdraw.py). Found by the Windows check on GitHub: Pillow's
Windows packages can't join Hindi letters (raqm: False), so there libass (through ffmpeg) draws them."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import polish, textdraw

FONT = polish.ROOT / 'assets' / 'fonts' / 'Poppins-ExtraBold.ttf'
HINDI = 'किताब और फ़िल्म: क्षत्रिय'


def ink_of(img):
    a = np.asarray(img.convert('RGBA'))[..., 3] if img.mode == 'RGBA' else np.asarray(img.convert('L'))
    ys, xs = np.nonzero(a > 127)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1] > 127


def overlap(a, b):
    """How alike two ink shapes are (0-1), after fitting both into one box."""
    from PIL import Image
    h, w = max(a.shape[0], b.shape[0]), max(a.shape[1], b.shape[1])
    fit = [np.asarray(Image.fromarray(x.astype(np.uint8) * 255).resize((w, h))) > 127 for x in (a, b)]
    return (fit[0] & fit[1]).sum() / max(1, (fit[0] | fit[1]).sum())


@unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
class HindiLetters(unittest.TestCase):
    def setUp(self):
        textdraw._INK.clear()

    def test_only_hindi_text_ever_leaves_pillow(self):
        with mock.patch.dict(os.environ, {'EDITKARO_TEXT_SHAPER': 'ffmpeg'}):
            self.assertTrue(textdraw.by_ffmpeg(HINDI))
            self.assertFalse(textdraw.by_ffmpeg('Dune (2021): 8/10'))      # English: always Pillow, as before
        with mock.patch.dict(os.environ, {'EDITKARO_TEXT_SHAPER': ''}), \
                mock.patch.object(textdraw, 'pillow_joins', return_value=True):
            self.assertFalse(textdraw.by_ffmpeg(HINDI))                    # Linux: Pillow joins them itself

    def test_the_font_s_name_for_libass(self):
        from PIL import ImageFont
        self.assertEqual(textdraw.full_name(ImageFont.truetype(str(FONT), 30)), 'Poppins ExtraBold')
        self.assertEqual(textdraw.full_name(ImageFont.truetype(str(polish.ROOT / 'assets' / 'fonts' /
                                                                    'Montserrat-ExtraBold.ttf'), 30)),
                         'Montserrat ExtraBold')

    def test_libass_joins_the_letters_in_the_same_font_and_size(self):
        from PIL import Image, ImageDraw, ImageFont, features
        font = ImageFont.truetype(str(FONT), 48)
        with mock.patch.dict(os.environ, {'EDITKARO_TEXT_SHAPER': 'ffmpeg'}):
            pic, _ = textdraw.ink(HINDI, font)
            self.assertIsNotNone(pic, 'libass drew nothing')
            width = textdraw.length(ImageDraw.Draw(Image.new('RGBA', (10, 10))), HINDI, font)
        mine = ink_of(pic)
        basic = Image.new('L', (1400, 200))
        ImageDraw.Draw(basic).text((20, 50), HINDI, font=ImageFont.truetype(str(FONT), 48,
                                   layout_engine=ImageFont.Layout.BASIC), fill=255)
        unjoined = ink_of(basic)
        self.assertLess(abs(mine.shape[0] - unjoined.shape[0]), 0.15 * unjoined.shape[0])   # the same letter height
        if features.check('raqm'):                                         # here: compare with Pillow's own joining
            joined = Image.new('L', (1400, 200))
            d = ImageDraw.Draw(joined)
            d.text((20, 50), HINDI, font=font, fill=255)
            right = ink_of(joined)
            self.assertLess(abs(width - d.textlength(HINDI, font=font)), 0.05 * width)       # the same width
            self.assertGreater(overlap(mine, right), 0.8)
            self.assertGreater(overlap(mine, right), overlap(mine, unjoined) + 0.3)         # joined, not loose

    def test_a_pop_up_with_hindi_letters_is_drawn(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {'EDITKARO_TEXT_SHAPER': 'ffmpeg'}), \
                mock.patch.object(polish, 'settings', return_value={}), mock.patch.object(polish, '_FONT_DIRS', []):
            from PIL import Image
            x, y, w, h = polish.text_png(Path(d) / 't.png', 'फ़िल्म: रामायण', 1280, 720, 'left', 'film_title')
            a = np.asarray(Image.open(Path(d) / 't.png'))
            white = (a[y:y + h, x:x + w, :3].min(axis=2) > 230) & (a[y:y + h, x:x + w, 3] > 230)
            self.assertGreater(white.sum(), 500)                           # the letters are on the box
            self.assertLess(white[:, -int(h * 0.2):].sum(), 20)            # and they fit inside it


if __name__ == '__main__':
    unittest.main()
