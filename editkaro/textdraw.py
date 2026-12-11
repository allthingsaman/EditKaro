"""Hindi letters drawn right on every computer (1.0.0).

Pillow, which draws EditKaro's pop-ups, B-roll cards and storyboard labels, joins Hindi letters and their vowel signs
(कि, फ़िल्म, क्ष) only with its "raqm" part. Its Windows packages don't have it (the Windows check on GitHub showed
raqm: False), and there a pop-up would print the vowel sign of "कि" after the letter and break the half letters
apart. So text with Hindi letters, on a computer whose Pillow can't join them, is drawn by ffmpeg's subtitle
renderer (libass, which every ffmpeg EditKaro accepts has, and which joins letters with HarfBuzz, as ClipKaro's
captions do; ffmpeg's drawtext filter does NOT join Devanagari, tried). Pillow still does the layout (the box, the
bar, where the text goes), so a pop-up looks the same; only the letters come from libass, in the same font and size.
English text, and every text where Pillow can join letters (Linux), is drawn exactly as before.

EDITKARO_TEXT_SHAPER=ffmpeg (or pillow) forces one way (the tests, and a check by hand).
"""
import functools
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

JOINED = re.compile('[ऀ-ॿ꣠-ꣿ᳐-᳿]')   # Devanagari (Hindi), its extensions and marks


@functools.lru_cache(maxsize=1)
def pillow_joins():
    try:
        from PIL import features
        return bool(features.check('raqm'))
    except Exception:
        return False


def by_ffmpeg(text):
    """True when this text should be drawn by ffmpeg: it has Hindi letters and Pillow can't join them here."""
    if not JOINED.search(text or ''):
        return False
    how = os.environ.get('EDITKARO_TEXT_SHAPER', '').strip().lower()
    if how in ('pillow', 'ffmpeg'):
        return how == 'ffmpeg'
    return not pillow_joins() and bool(shutil.which('ffmpeg'))


_INK, _SCALE = {}, {}
ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, \
StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: T,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,{{\\pos({x},{y})}}{text}
"""


def full_name(font):
    """The name libass finds a font file by: "Poppins ExtraBold" (family and style), "MyBrand" for a Regular one."""
    family, style = (list(font.getname()) + ['', ''])[:2]
    return family if (style or '').lower() in ('', 'regular', 'normal', 'book', 'roman') else f'{family} {style}'


def _libass(text, font, ass_size, W, H, x, y):
    """White letters on black, drawn by libass in this font: a greyscale picture, or None."""
    from PIL import Image
    path = Path(font.path)
    safe = text.replace('\\', '\\\u2060').replace('{', '(').replace('}', ')').replace('\n', ' ')
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        shutil.copyfile(path, d / ('f' + path.suffix.lower()))
        (d / 't.ass').write_text(ASS.format(W=W, H=H, font=full_name(font), size=ass_size, x=x, y=y, text=safe),
                                 encoding='utf-8')
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=black:s={W}x{H}', '-vf',
                            'ass=t.ass:fontsdir=.', '-frames:v', '1', 't.png'], cwd=d, capture_output=True)
        if r.returncode or not (d / 't.png').exists():
            return None
        img = Image.open(d / 't.png').convert('L')
        img.load()
        return img


def scale(font):
    """libass's font size for one pixel of Pillow's: libass sizes a font by its whole line height (OS/2 metrics),
    Pillow by its em. Measured once per font file on a capital H."""
    key = font.path
    if key not in _SCALE:
        from PIL import Image, ImageDraw, ImageFont
        ref = ImageFont.truetype(font.path, 200)
        pil = Image.new('L', (400, 400))
        ImageDraw.Draw(pil).text((50, 50), 'H', font=ref, fill=255)
        got = _libass('H', ref, 200, 400, 400, 50, 50)
        ha = got.point(lambda v: 255 if v > 127 else 0).getbbox() if got else None
        hp = pil.point(lambda v: 255 if v > 127 else 0).getbbox()
        _SCALE[key] = (hp[3] - hp[1]) / (ha[3] - ha[1]) if ha and hp and ha[3] > ha[1] else None
    return _SCALE[key]


def ink(text, font, fill=(255, 255, 255, 255)):
    """(the text's letters as a trimmed RGBA picture in `fill`, the ink's left edge measured from the pen) drawn by
    libass through ffmpeg, or (None, 0) when that didn't work. The font is copied next to the subtitle file in a
    scratch folder, so no path needs escaping inside ffmpeg's filter (drive letters, spaces, Hindi user names)."""
    from PIL import Image
    fill = tuple(fill) + (255,) * (4 - len(fill))
    key = (text, getattr(font, 'path', None), font.size, fill)
    if key in _INK:
        return _INK[key]
    out = (None, 0)
    path = getattr(font, 'path', None)
    k = scale(font) if path and Path(path).is_file() else None
    if k:
        size = int(font.size)
        pen = size
        W, H = int(len(text) * size * 1.4) + 3 * size, 4 * size
        grey = _libass(text, font, round(size * k, 2), W, H, pen, size)
        box = grey.getbbox() if grey else None
        if box:
            mask = grey.crop(box)
            if fill[3] < 255:
                mask = mask.point(lambda v: v * fill[3] // 255)
            pic = Image.new('RGBA', mask.size, fill[:3] + (0,))
            pic.putalpha(mask)
            out = (pic, box[0] - pen)
    _INK[key] = out
    return out


def length(draw, text, font):
    """How wide the text is, in pixels (the joined letters' width when ffmpeg draws it)."""
    if by_ffmpeg(text):
        pic, left = ink(text, font)
        if pic is not None:
            return max(0, left) + pic.width
    return draw.textlength(text, font=font)


def text(img, xy, words, font, fill=(255, 255, 255, 255), anchor='la'):
    """Draw `words` on the RGBA or RGB picture `img` as ImageDraw.text would (anchors 'la' and 'mm'), with joined
    Hindi letters where Pillow can't join them."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    if by_ffmpeg(words):
        pic, left = ink(words, font, fill)
        if pic is not None:
            # the ink goes where Pillow puts its own ink of the same words: same height, same top
            top = d.textbbox(xy, words, font=font, anchor=anchor)[1]
            x, y = xy
            if anchor == 'mm':
                x = x - pic.width / 2
            else:
                x = x + max(0, left)
            if img.mode == 'RGBA':
                img.alpha_composite(pic, (int(round(x)), int(round(top))))
            else:
                img.paste(pic, (int(round(x)), int(round(top))), pic)
            return
    d.text(xy, words, font=font, fill=fill, anchor=anchor)
