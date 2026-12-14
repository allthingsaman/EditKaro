"""Your brand colours (2.0.0): the colours EditKaro's text pop-ups (and, next, its moving graphics) are drawn in.

    python run.py colours                          every brand's colours, and EditKaro's own
    python run.py colours <project>                the colours this video gets, and where each comes from
    python run.py colours <project> --suggest      three choices drawn over a picture of the video: from your logo,
                                                   from your room (the recording's background), EditKaro's own
                                                   -> output/<project>/colours/choices.png (look at it)
    python run.py colours <project> --pick logo    keep one of them (logo / room / editkaro) for the video's brand
    python run.py colours <project> --pick reference   2.0.0: the colours of your reference clip (refclip)
    python run.py colours <project> --accent "#FFD60A" [--background ...] [--text ...] [--accent2 ...]
                                                   your own colours (#RRGGBB) for the video's brand
    add --this-video to --pick or to your own colours: for this video only (project.json), not the brand

Four colours, each with one job (the 60-30-10 idea: a calm base, the words, one colour that pops):
  background  the box behind the words (drawn 80 % solid, so a little of the video shows through)
  text        the words
  accent      the colour that pops: the bar beside a title, a button, a highlight (used sparingly)
  accent2     a second highlight (a number, a second line), different from the first
Where they come from, the first that has a colour: this video (project.json "colours"), the video's brand
(colours.json in its brand folder, next to logo.png), settings "colours" (settings.local.json, when you have no
brand folder), else EditKaro's own (the dark box, white words and yellow bar of every version before 2.0.0).
A colour that is hard to read (words against the box under 4.5 : 1, the accent against the box under 3 : 1, the WCAG
contrast measure) is warned about, never changed: you decide. The suggestions are always readable.

The palette is found with k-means in the Lab colour space (closer to how eyes see colour than RGB), on the logo's
own pixels (its plain background left out), or on the room around you (your face, body and skin left out).
(The skin test and the "vivid" push are ClipKaro's clipper/brand.py; same owner, MIT.)
"""
import argparse
import colorsys
import json
from pathlib import Path

from .common import load_json, project_dir, save_json, settings

ROLES = ('background', 'text', 'accent', 'accent2')
EDITKARO = {'background': '#0C0C10', 'text': '#FFFFFF', 'accent': '#FFD60A', 'accent2': '#4CC9F0'}
FILE = 'colours.json'
FILES = ('colours.json', 'colors.json')       # either spelling is read
TEXT_MIN = 4.5          # WCAG 2.x, words against their background (AA)
ACCENT_MIN = 3.0        # WCAG 2.x, a graphic against what is next to it (1.4.11)
BOX_ALPHA = 205         # how solid the box behind the words is (of 255), as before 2.0.0
ROOM_FRAMES = 12        # pictures of the recording looked at for "from your room"
HUE_APART = 40          # degrees: the second accent differs at least this much from the first


# ---------------------------------------------------------------- colour arithmetic

def to_rgb(h):
    """'#FFD60A' / 'FFD60A' / '#FD0' -> (255, 214, 10); None when it isn't a colour."""
    s = str(h or '').strip().lstrip('#')
    if len(s) == 3:
        s = ''.join(c * 2 for c in s)
    if len(s) != 6:
        return None
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def to_hex(rgb):
    return '#' + ''.join(f'{int(round(max(0, min(255, c)))):02X}' for c in rgb[:3])


def luminance(rgb):
    """WCAG relative luminance (0 black - 1 white)."""
    def lin(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG contrast ratio of two colours, 1 (the same) to 21 (black on white)."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def over(fg, bg, alpha=BOX_ALPHA):
    """fg drawn `alpha` solid over bg (the box over the video)."""
    k = alpha / 255
    return tuple(f * k + g * (1 - k) for f, g in zip(fg[:3], bg[:3]))


def on(colour):
    """The colour words drawn ON `colour` get (a button's label): white or near-black, whichever reads better."""
    rgb = to_rgb(colour) if isinstance(colour, str) else colour
    return '#FFFFFF' if contrast(rgb, (255, 255, 255)) >= contrast(rgb, (16, 16, 20)) else '#101014'


def hsv(rgb):
    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb[:3]))


def from_hsv(h, s, v):
    return tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, s, v))


def vivid(rgb, min_s=0.55, min_v=0.92):
    """Bright and saturated enough to pop (ClipKaro's brand.py)."""
    h, s, v = hsv(rgb)
    return from_hsv(h, max(s, min_s), max(v, min_v))


def deep(rgb, value=0.13, keep_s=0.55):
    """A very dark shade of a colour (its hue kept, a little of its colour): a box words read well on."""
    h, s, _ = hsv(rgb)
    return from_hsv(h, min(s, 1.0) * keep_s, value)


def hue_gap(a, b):
    d = abs(hsv(a)[0] - hsv(b)[0]) * 360
    return min(d, 360 - d)


# ---------------------------------------------------------------- where the colours come from

def brand_file(b):
    """The colours.json of a brand ({folder ...} from brand.choose), or None."""
    if not b:
        return None
    d = Path(b['folder'])
    return next((d / n for n in FILES if (d / n).is_file()), None)


def _read(src):
    """{role: '#RRGGBB'} from a dict or a file, only the roles that are real colours."""
    if isinstance(src, (str, Path)):
        try:
            src = json.loads(Path(src).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
    if not isinstance(src, dict):
        return {}
    return {r: to_hex(to_rgb(src[r])) for r in ROLES if to_rgb(src.get(r))}


def layers(pdir=None, b=None):
    """[(where, {role: hex})] in the order looked at: this video, the brand, settings, EditKaro's own."""
    out = []
    if pdir:
        out.append(('this video', _read((load_json(Path(pdir) / 'project.json', {}) or {}).get('colours'))))
    f = brand_file(b)
    if f:
        out.append((f"brand {b['name']}", _read(f)))
    out.append(('settings "colours"', _read(settings().get('colours'))))
    out.append(('EditKaro', dict(EDITKARO)))
    return [(w, c) for w, c in out if c]


def palette(pdir=None, b='auto'):
    """{role: (r, g, b)} for a video, each from the first place that has it, plus 'on_accent' (a button's label),
    'from' ({role: where}) and 'warnings' (hard-to-read pairs, in plain words). b: the brand (brand.choose's
    dict), None for no brand, 'auto' to look it up for the project."""
    if b == 'auto':
        from .brand import choose
        b = choose(pdir)[0] if pdir else None
    got, where = {}, {}
    for w, cs in layers(pdir, b):
        for r in ROLES:
            if r not in got and r in cs:
                got[r], where[r] = to_rgb(cs[r]), w
    out = dict(got)
    out['on_accent'] = to_rgb(on(got['accent']))
    out['from'] = where
    out['warnings'] = check(got)
    return out


def check(p):
    """Plain-words warnings for colours that are hard to read (WCAG contrast), worst first; [] when fine."""
    p = {r: (to_rgb(v) if isinstance(v, str) else v) for r, v in p.items() if r in ROLES}
    out = []
    box = over(p['background'], (128, 128, 128))          # the 80 % box over a middle-grey picture
    t = contrast(p['text'], box)
    if t < TEXT_MIN:
        out.append(f"the words ({to_hex(p['text'])}) on the box ({to_hex(p['background'])}) are hard to read: "
                   f"contrast {t:.1f} : 1, needs {TEXT_MIN} (a darker box or lighter words)")
    for r in ('accent', 'accent2'):
        a = contrast(p[r], box)
        if a < ACCENT_MIN:
            out.append(f"the {'second ' if r == 'accent2' else ''}accent ({to_hex(p[r])}) hardly shows on the box: "
                       f"contrast {a:.1f} : 1, needs {ACCENT_MIN} (a brighter accent)")
    return out


# ---------------------------------------------------------------- suggestions: from the logo, from the room

def clusters(px, k=6):
    """[(share, (r, g, b))] of pixels (N x 3 RGB, uint8), biggest first: k-means in Lab (OpenCV)."""
    import cv2
    import numpy as np
    px = np.asarray(px, np.uint8).reshape(-1, 3)
    if len(px) < 50:
        return []
    if len(px) > 60000:                                    # plenty to know a room's colours; keeps it under a second
        px = px[np.random.default_rng(7).choice(len(px), 60000, replace=False)]
    lab = cv2.cvtColor(px.reshape(-1, 1, 3), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    k = max(1, min(k, len(px) // 200))
    cv2.setRNGSeed(7)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    _, labels, centres = cv2.kmeans(lab, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k)
    rgb = cv2.cvtColor(np.clip(centres, 0, 255).astype(np.uint8).reshape(-1, 1, 3), cv2.COLOR_LAB2RGB).reshape(-1, 3)
    out = [(float(n) / len(px), tuple(int(c) for c in col)) for n, col in zip(counts, rgb) if n]
    return sorted(out, key=lambda x: -x[0])


def all_clusters(px, k=6, k_pop=4, min_pop=0.003):
    """The clusters of all the pixels (the mood: walls, the logo's big shapes) and, separately, of the colourful ones
    only (a poster, a lamp, a logo's small bright mark: a wall's big grey groups would swallow them), with their shares
    of all the pixels; a speck under min_pop is left out."""
    import cv2
    import numpy as np
    px = np.asarray(px, np.uint8).reshape(-1, 3)
    cs = clusters(px, k)
    if not cs:
        return []
    h = cv2.cvtColor(px.reshape(-1, 1, 3), cv2.COLOR_RGB2HSV).reshape(-1, 3)
    pop = px[(h[:, 1] > 90) & (h[:, 2] > 70)]
    if len(pop) >= max(50, min_pop * len(px)):
        frac = len(pop) / len(px)
        cs += [(share * frac, rgb) for share, rgb in clusters(pop, k_pop) if share * frac >= min_pop]
    return cs


def colourful(cs, min_share=0.003):
    """The clusters with real colour (not grey, not near-black or white), most striking first: share x colour."""
    out = []
    for share, rgb in cs:
        h, s, v = hsv(rgb)
        if share >= min_share and s >= 0.25 and v >= 0.25:
            out.append((share ** 0.5 * s ** 1.5 * v, rgb))
    return [rgb for _, rgb in sorted(out, key=lambda x: -x[0])]


def make(cs):
    """A readable palette {role: hex} from clusters, or None when there is no colour to go on (a grey room)."""
    if not cs:
        return None
    pops = colourful(cs)                                   # (cs: all_clusters, the biggest group first)
    if not pops:
        return None
    accent = vivid(pops[0])
    second = next((vivid(p) for p in pops[1:] if hue_gap(p, pops[0]) >= HUE_APART), None)
    if second is None:                                     # one colour only: its opposite on the colour wheel
        h, s, v = hsv(accent)
        second = vivid(from_hsv((h + 0.5) % 1.0, s, v))
    main = cs[0][1]                                        # the biggest area sets the mood of the box
    box = deep(main if hsv(main)[1] >= 0.12 else accent)
    p = {'background': box, 'text': (255, 255, 255), 'accent': accent, 'accent2': second}
    for r in ('accent', 'accent2'):                        # a dark accent on a dark box: lighter until it shows
        h, s, v = hsv(p[r])
        while contrast(p[r], over(box, (128, 128, 128))) < ACCENT_MIN + 0.5 and s > 0.2:
            s -= 0.08
            p[r] = from_hsv(h, s, 1.0)
    return {r: to_hex(c) for r, c in p.items()}


def logo_pixels(path):
    """The logo's own pixels (RGB, N x 3): the see-through part and a plain background around it left out."""
    import numpy as np
    from PIL import Image
    img = Image.open(path).convert('RGBA')
    img.thumbnail((256, 256))
    a = np.asarray(img)
    keep = a[:, :, 3] >= 128
    rgb = a[:, :, :3].astype(int)
    h, w = rgb.shape[:2]
    k = max(2, min(h, w) // 20)
    corners = np.concatenate([rgb[:k, :k].reshape(-1, 3), rgb[:k, -k:].reshape(-1, 3),
                              rgb[-k:, :k].reshape(-1, 3), rgb[-k:, -k:].reshape(-1, 3)])
    med = np.median(corners, axis=0)
    if np.abs(corners - med).max() < 24:                   # a plain square behind the logo: not the logo's colour
        keep &= np.abs(rgb - med).max(axis=2) >= 24
    return rgb[keep].astype(np.uint8)


def room_pixels(frames):
    """The room around you (RGB, N x 3) from BGR pictures: your face and body (below the face, shoulders wide) and any
    skin left out."""
    import cv2
    import numpy as np
    from . import vision
    out = []
    for img in frames:
        h, w = img.shape[:2]
        keep = np.ones((h, w), bool)
        for cx, cy, fh, _ in vision.faces(img, min_h=0.05)[:2]:
            fw = fh * h * 0.8 / w                          # the face's width as a share of the picture
            x0, x1 = int((cx - fw * 1.6) * w), int((cx + fw * 1.6) * w)
            keep[max(0, int((cy - fh * 0.9) * h)):, max(0, x0):max(0, x1)] = False   # head, then the body below it
            keep[max(0, int((cy + fh * 0.9) * h)):, max(0, int((cx - fw * 2.6) * w)):max(0, int((cx + fw * 2.6) * w))] = False
        ycc = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
        skin = (ycc[..., 1] > 133) & (ycc[..., 1] < 178) & (ycc[..., 2] > 77) & (ycc[..., 2] < 130)
        keep &= ~skin
        out.append(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)[keep])
    return np.concatenate(out) if out else np.zeros((0, 3), np.uint8)


def room_frames(pdir, n=ROOM_FRAMES):
    """n pictures (BGR, 360 high) spread over the recording's first file."""
    import subprocess
    import numpy as np
    srcs = (load_json(Path(pdir) / 'project.json', {}) or {}).get('sources') or []
    if not srcs:
        return []
    s = srcs[0]
    dur, W, H = float(s.get('file_duration') or s.get('duration') or 0), int(s.get('width') or 0), int(s.get('height') or 0)
    if not dur or not W or not H:
        return []
    if s.get('rotation') in (90, 270, -90):
        W, H = H, W
    h = 360
    w = int(W * h / H) // 2 * 2
    out = []
    for k in range(n):
        at = dur * (k + 0.5) / n
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{at:.2f}', '-i', s['path'], '-frames:v', '1', '-an',
                            '-vf', f'scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True)
        if len(r.stdout) == w * h * 3:
            out.append(np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3))
    return out


def suggestions(pdir, b='auto', frames=None):
    """{'logo': {...} or None, 'room': {...} or None, 'editkaro': {...}}: the three choices, each {role: hex}."""
    if b == 'auto':
        from .brand import choose
        b = choose(pdir)[0]
    logo = b.get('logo') if b else None
    frames = room_frames(pdir) if frames is None else frames
    return {'logo': make(all_clusters(logo_pixels(logo))) if logo else None,
            'room': make(all_clusters(room_pixels(frames))) if frames else None,
            'editkaro': dict(EDITKARO)}


# ---------------------------------------------------------------- the picture of the choices

def sample(p, frame_rgb, W=1280, H=720, label='', tmp=None):
    """A PIL picture: a frame of the video with a pop-up in these colours, the swatches and their codes."""
    import tempfile
    from PIL import Image, ImageDraw
    from .polish import font_for, text_png
    base = Image.fromarray(frame_rgb).convert('RGBA').resize((W, H)) if frame_rgb is not None \
        else Image.new('RGBA', (W, H), (90, 90, 96, 255))
    with tempfile.TemporaryDirectory(dir=tmp) as d:
        png = Path(d) / 'pop.png'
        text_png(png, 'Ramayan (1987)', W, H, 'left', 'film_title', colours={r: to_rgb(v) for r, v in p.items()})
        base.alpha_composite(Image.open(png).convert('RGBA'))
    dr = ImageDraw.Draw(base)
    f = font_for('A', 22)
    sw, pad = 176, 14
    for i, r in enumerate(ROLES):                          # the four swatches along the top, with their codes
        x = pad + i * (sw + pad)
        dr.rounded_rectangle([x, pad, x + sw, pad + 70], 10, fill=to_rgb(p[r]) + (255,), outline=(255, 255, 255, 255),
                             width=2)
        dr.text((x + 8, pad + 6), r, font=f, fill=to_rgb(on(p[r])) + (255,))
        dr.text((x + 8, pad + 38), p[r], font=f, fill=to_rgb(on(p[r])) + (255,))
    bx = pad + 4 * (sw + pad)                              # a button in the accent, its label in on_accent
    dr.rounded_rectangle([bx, pad, bx + 210, pad + 70], 35, fill=to_rgb(p['accent']) + (255,))
    dr.text((bx + 30, pad + 22), 'SUBSCRIBE', font=f, fill=to_rgb(on(p['accent'])) + (255,))
    if label:
        big = font_for(label, 40)
        dr.text((W - pad - dr.textlength(label, font=big), H - 70), label, font=big, fill=(255, 255, 255, 255),
                stroke_width=3, stroke_fill=(0, 0, 0, 255))
    return base.convert('RGB')


def choices_picture(pdir, sug, frames=None):
    """output/<project>/colours/choices.png: each choice over a picture of the video, one under the other."""
    from PIL import Image
    frames = room_frames(pdir, 3) if frames is None else frames
    import cv2
    frame = cv2.cvtColor(frames[len(frames) // 2], cv2.COLOR_BGR2RGB) if frames else None
    shown = [(k, p) for k, p in sug.items() if p]
    W, H = 1280, 720
    sheet = Image.new('RGB', (W, H * len(shown)), (0, 0, 0))
    for i, (k, p) in enumerate(shown):
        label = {'logo': 'from your logo', 'room': 'from your room', 'editkaro': "EditKaro's own"}.get(k, k)
        sheet.paste(sample(p, frame, W, H, label), (0, i * H))
    out = Path(pdir) / 'colours' / 'choices.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    save_json(Path(pdir) / 'colours' / 'choices.json', sug)
    return out


# ---------------------------------------------------------------- saving

def save(pdir, colours, this_video=False, b='auto'):
    """Keep colours ({role: hex}, some or all) for the video's brand (its colours.json), or this video only. ->
    (where it was written, a note or None)."""
    colours = _read(colours)
    if b == 'auto':
        from .brand import choose
        b = choose(pdir)[0]
    if this_video or not b:
        pj = Path(pdir) / 'project.json'
        project = load_json(pj, {}) or {}
        project['colours'] = {**_read(project.get('colours')), **colours}
        save_json(pj, project)
        return pj, (None if this_video else 'this video has no brand, so the colours are kept for this video only '
                    '(python run.py brand <project> <name> first, to keep them for a channel)')
    f = brand_file(b) or Path(b['folder']) / FILE
    have = _read(f) if f.is_file() else {}
    save_json(f, {**have, **colours})
    return f, None


# ---------------------------------------------------------------- the command

def show(p):
    w = p['from']
    return '\n'.join(f"   {r:<10} {to_hex(p[r])}   ({w[r]})" for r in ROLES) + \
        f"\n   {'on accent':<10} {to_hex(p['on_accent'])}   (the words on a button: worked out)"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--suggest', action='store_true', help='three choices: from your logo, your room, EditKaro\'s own')
    ap.add_argument('--pick', choices=('logo', 'room', 'editkaro', 'reference'),
                    help='keep one of the suggested choices (2.0.0: reference, from your reference clip)')
    for r in ROLES:
        ap.add_argument(f'--{r}', help=f'your {r} colour, #RRGGBB')
    ap.add_argument('--this-video', action='store_true', help='keep them for this video only, not the brand')
    a = ap.parse_args()
    if not a.project:
        from .brand import brands, info, root
        base = root()
        for p in brands(base).values():
            f = brand_file(info(p, base=base))
            print(f'{p.name}: ' + (', '.join(f'{r} {c}' for r, c in _read(f).items()) if f else 'EditKaro\'s colours'))
        print("EditKaro's own: " + ', '.join(f'{r} {c}' for r, c in EDITKARO.items()))
        return
    pdir = project_dir(a.project)
    from .brand import choose
    b, note = choose(pdir)
    own = {r: getattr(a, r) for r in ROLES if getattr(a, r)}
    bad = [f'{r} "{v}"' for r, v in own.items() if not to_rgb(v)]
    if bad:
        raise SystemExit(f'not a colour: {", ".join(bad)} (write it as #RRGGBB, e.g. #FFD60A)')
    if a.suggest:
        frames = room_frames(pdir)
        sug = suggestions(pdir, b, frames)
        pic = choices_picture(pdir, sug, frames)
        for k, p in sug.items():
            print(f"{k}: " + (', '.join(f'{r} {c}' for r, c in p.items()) if p else
                              ('no logo for this video' if k == 'logo' else 'no clear colour in the room (grey or plain)')))
        print(f'picture: {pic}')
        print(f'next: python run.py colours {pdir.name} --pick logo|room|editkaro  (for the brand '
              f'{b["name"] if b else "(none: this video only)"}; --this-video for this video only)')
        return
    if a.pick or own:
        if a.pick == 'reference':                         # 2.0.0: the colours of the moment you pointed at
            from .refclip import palette as ref_palette
            got, why = ref_palette(pdir)
            if not got:
                raise SystemExit(f'{why}: python run.py refclip {pdir.name} <link> --from ... --to ... first')
            print(f'from {why}')
            own = {**got, **own}
        elif a.pick:
            sug = load_json(pdir / 'colours' / 'choices.json') or suggestions(pdir, b)
            if not sug.get(a.pick):
                raise SystemExit(f'there is no "{a.pick}" choice for this video: python run.py colours '
                                 f'{pdir.name} --suggest')
            own = {**sug[a.pick], **own}
        where, why = save(pdir, own, a.this_video, b)
        print(f'kept in {where}')
        if why:
            print('   ' + why)
    p = palette(pdir, b)
    print(f"{pdir.name}: {('brand ' + b['name']) if b else 'no brand'}")
    if note:
        print('   ' + note)
    print(show(p))
    for w in p['warnings']:
        print('   ! ' + w)
    if a.pick or own:
        print(f'next: python run.py polish {pdir.name} --build  (the pop-ups are drawn in them there)')


if __name__ == '__main__':
    main()
