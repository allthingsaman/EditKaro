"""Your brands (1.0.0): which logo, outro and fonts a video gets. (The folder rules and the round logo are copied from
ClipKaro's clipper/brandkit.py, versions 2.16 and 2.17; same owner, MIT.)

    python run.py brand                       your brands and what each has (logo, outro, fonts, colours)
    python run.py brand <project>             the brand this video gets, and why
    python run.py brand <project> <name>      this video is for that brand ("Brand: allthings" in a message)
    python run.py brand <project> none        no logo and no outro for this video

The brand folder (settings "brand_folder", else EditKaro's brand/, else ClipKaro's next to EditKaro) holds either
one brand (logo.png, outro.mp4, fonts/ right inside it) or one folder per brand (brand/mychannel/logo.png ...), as
ClipKaro keeps them. Which brand a video gets:
  1. the one named for it (project.json "brand", set by this command; "none" = no brand);
  2. else settings "brand" (your usual one; best in settings.local.json);
  3. else the logo right inside the brand folder (one brand), or the only brand folder there is;
  4. else none, with a note: with several brands EditKaro never picks one by itself (another channel's logo on a
     video is worse than no logo).
The video's brand also goes to PostKaro with the post kit (final/kit.json), so it picks the matching accounts.
"""
import argparse
from pathlib import Path

from .common import load_json, project_dir, save_json, settings

IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.webp')
VIDEO_EXT = ('.mp4', '.mov', '.m4v', '.mkv', '.webm')
FONT_EXT = ('.ttf', '.otf')
NO_BRAND = ('none', 'no', 'off', 'nobrand', 'nologo')
CORNER_PATCH = 0.04        # the corners looked at: 4 % of the logo's shorter side (at least 2 px) at each corner


def root():
    from .polish import folder
    return folder('brand')


def brand_key(name):
    """How brand names are compared: "My Channel", "my-channel" and "mychannel" are one brand."""
    return ''.join(ch for ch in str(name or '').casefold() if ch.isalnum())


def find(stem, exts, d):
    d = Path(d)
    if not d.is_dir():
        return None
    return next((p for p in sorted(d.iterdir()) if p.is_file() and p.stem.lower() == stem and p.suffix.lower() in exts),
                None)


def brands(base=None):
    """{key: folder} of every brand: each folder inside the brand folder is one brand (fonts/ is not one)."""
    d = Path(base) if base else root()
    out = {}
    if d.is_dir():
        for p in sorted(d.iterdir()):
            if p.is_dir() and not p.name.startswith(('.', '_')) and p.name.lower() != 'fonts' and brand_key(p.name):
                out.setdefault(brand_key(p.name), p)
    return out


def info(d, name=None, base=None):
    """{name, folder, logo, outro, fonts}: one brand's files (None where missing). fonts: the brand's own fonts/
    folder first, then the one shared by all brands."""
    d = Path(d)
    fonts = [d / 'fonts'] + ([Path(base) / 'fonts'] if base and Path(base) != d else [])
    return {'name': name or d.name, 'folder': d, 'logo': find('logo', IMAGE_EXT, d), 'outro': find('outro', VIDEO_EXT, d),
            'fonts': [f for f in fonts if f.is_dir()]}


def wanted(pdir=None):
    """(the brand asked for, where the ask came from) or (None, None)."""
    if pdir:
        b = (load_json(Path(pdir) / 'project.json', {}) or {}).get('brand')
        if isinstance(b, str) and b.strip():
            return b.strip(), 'this video'
    b = settings().get('brand')
    if isinstance(b, str) and b.strip():
        return b.strip(), 'settings "brand"'
    return None, None


def choose(pdir=None, base=None):
    """(the brand for this video or None, a note for the report or None)."""
    base = Path(base) if base else root()
    name, why = wanted(pdir)
    have = brands(base)
    if name and brand_key(name) in NO_BRAND:
        return None, f'no brand ({why}: "{name}"): no logo, no outro'
    if name:
        d = have.get(brand_key(name))
        if d:
            return info(d, base=base), None
        names = ', '.join(p.name for p in have.values()) or 'none yet'
        return None, (f'! there is no brand "{name}" ({why}); your brands: {names} (the folders in {base}). '
                      f'No logo or outro this time: python run.py brand <project> <name> picks one')
    if find('logo', IMAGE_EXT, base) or find('outro', VIDEO_EXT, base):
        return info(base, name=base.name), None                      # one brand, its files right in the folder
    if len(have) == 1:
        return info(next(iter(have.values())), base=base), None
    if have:
        return None, (f'! you have {len(have)} brands ({", ".join(p.name for p in have.values())}) and none was named '
                      'for this video, so no logo or outro was added (another channel\'s logo would be worse). Say '
                      '"Brand: <name>" (python run.py brand <project> <name>), or set your usual one as "brand" in '
                      'settings.local.json')
    return None, None


def set_brand(pdir, name):
    pj = Path(pdir) / 'project.json'
    project = load_json(pj, {}) or {}
    if name is None:
        project.pop('brand', None)
    else:
        project['brand'] = name
    save_json(pj, project)


# ---------------------------------------------------------------- the round logo (ClipKaro 2.17)

def fills_its_box(rgba):
    """True when the logo is a picture whose own background reaches all four corners (a square channel picture, a
    photo), whatever its file type; False when it has a shape of its own (a see-through corner). Only the first kind
    is made round. rgba: a numpy array (h, w, 4)."""
    if rgba.ndim < 3 or rgba.shape[2] < 4:
        return True
    h, w = rgba.shape[:2]
    k = max(2, int(round(min(h, w) * CORNER_PATCH)))
    a = rgba[:, :, 3]
    return all(a[y:y + k, x:x + k].mean() >= 128 for y in (0, h - k) for x in (0, w - k))


def round_off(rgba):
    """The logo with its corners rounded off as far as they go (radius: half its shorter side): a square picture
    becomes a circle, a wide one a pill. The edge is smooth (worked out per pixel)."""
    import numpy as np
    h, w = rgba.shape[:2]
    r = min(h, w) / 2
    xx = np.arange(w, dtype=np.float32)[None, :] + 0.5
    yy = np.arange(h, dtype=np.float32)[:, None] + 0.5
    dx = xx - np.clip(xx, r, w - r)
    dy = yy - np.clip(yy, r, h - r)
    inside = np.clip(r - np.sqrt(dx * dx + dy * dy) + 0.5, 0, 1)
    out = rgba.copy()
    out[:, :, 3] = (out[:, :, 3].astype(np.float32) * inside + 0.5).astype(np.uint8)
    return out


def round_it(value=None):
    """settings "logo_shape": "circle" (default) rounds a logo that fills its square; "square" leaves it."""
    v = str(value if value is not None else settings().get('logo_shape', 'circle')).strip().lower()
    return v not in ('square', 'as-is', 'as is', 'asis', 'keep', 'none', 'off', 'false', 'no')


# ---------------------------------------------------------------- the command

def describe(b):
    parts = [f"logo {b['logo'].name}" if b['logo'] else 'no logo', f"outro {b['outro'].name}" if b['outro'] else 'no outro']
    fonts = sorted(f.name for d in b['fonts'] for f in d.iterdir() if f.suffix.lower() in FONT_EXT)
    parts.append(f'fonts: {", ".join(fonts)}' if fonts else 'EditKaro\'s fonts')
    from .colours import brand_file                    # 2.0.0
    parts.append('your colours (python run.py colours)' if brand_file(b) else 'EditKaro\'s colours')
    return ', '.join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('name', nargs='?', help='the brand for this video (a folder\'s name), or none')
    a = ap.parse_args()
    base = root()
    have = brands(base)
    if not a.project:
        print(f'brand folder: {base}')
        if find('logo', IMAGE_EXT, base) or find('outro', VIDEO_EXT, base):
            print(f'   (one brand, right in the folder): {describe(info(base, base.name))}')
        for p in have.values():
            print(f'   {p.name}: {describe(info(p, base=base))}')
        if not have and not find('logo', IMAGE_EXT, base):
            print('   no brand yet: put logo.png (and outro.mp4) in it, or one folder per channel (brand/README.md)')
        usual, _ = wanted()
        print(f'usual brand (settings "brand"): {usual or "not set"}')
        return
    pdir = project_dir(a.project)
    if a.name:
        if brand_key(a.name) in NO_BRAND:
            set_brand(pdir, 'none')
        elif brand_key(a.name) in have:
            set_brand(pdir, have[brand_key(a.name)].name)
        else:
            names = ', '.join(p.name for p in have.values()) or 'none yet'
            raise SystemExit(f'there is no brand "{a.name}". Your brands: {names} (the folders in {base})')
    b, note = choose(pdir, base)
    print(f"{pdir.name}: {b['name'] + ' (' + describe(b) + ')' if b else 'no brand'}")
    if note:
        print('   ' + note)
    if a.name:
        print(f'next: python run.py polish {pdir.name} --build  (the logo and outro change there)')


if __name__ == '__main__':
    main()
