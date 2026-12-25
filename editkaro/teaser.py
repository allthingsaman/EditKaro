"""The teaser look (the owner, 2026-12-23: "at the starting, you could add something like coming up or preview text and
use black and white template for that ... so it looks like that it is just a teaser for what is coming after the beep").

cut.json's opening (a cold open) may have a look:
    "look": {"style": "bw", "label": "COMING UP"}
The hook lines then play in black and white (a little more contrast, soft dark corners) with the label at the top left,
until the TV break; the video itself starts in full colour. The words on screen, the effects and the logo keep their
colours. Only the copies in front change: the same lines at their own places later stay as they are.

In the Resolve files the opening's clips on V1 and V2 point at black-and-white copies (resolve/teaser/), one per clip, so
every zoom, trim and box stays editable; the label is one picture on V4 with the logo in it. The saved preview and the
storyboard show it too.

EK-019 (his yes, 2026-12-23: "For me, take it as default. If another user just use it, they can just remove it if they
don't want it ... If the video is like longer than 10 minutes, then we will use that"): a cold open with no "look" of its
own gets this look by itself when the video is longer than settings "teaser_min_s" (600 s); the label in the language of
the words on screen. "look": {"style": "none"} keeps one opening plain, settings "teaser_look": "none" every one. An
opening built before this stays as he saw it (look_for).
"""
import copy
import hashlib
import json
import subprocess
from fractions import Fraction
from pathlib import Path

STYLES = ('bw', 'none')
LABEL_MAX = 24
LABELS = {'english': 'COMING UP', 'hinglish': 'COMING UP', 'hindi': 'आगे देखिए'}      # as he would say it on screen
TEASER_MIN_S = 600.0
PLAIN = {'style': 'none'}
CONTRAST = 1.12
VIGNETTE = 'PI/5.5'
FILTER = f'hue=s=0,eq=contrast={CONTRAST},vignette={VIGNETTE}'
VERSION = 1
PICTURES = ('.png', '.jpg', '.jpeg', '.webp')


def problems(look):
    """What is wrong with cut.json's opening "look" (a list of sentences)."""
    if look is None:
        return []
    if not isinstance(look, dict) or look.get('style', 'bw') not in STYLES:
        return [f'opening: "look" is {{"style": "bw", "label": "COMING UP"}} (style: {" or ".join(STYLES)})']
    if not isinstance(look.get('label', ''), str) or len(look.get('label', '')) > LABEL_MAX:
        return [f'opening: the look\'s "label" is a few words (at most {LABEL_MAX} letters), or "" for none']
    return []


def default_look(pdir, seconds):
    """The look of a cold open that names none, by the settings and the video's length: {"style": "bw", "label"} or PLAIN."""
    from .common import settings
    from .screentext import chosen
    cfg = settings()
    least = cfg.get('teaser_min_s', TEASER_MIN_S)
    least = float(least) if isinstance(least, (int, float)) and not isinstance(least, bool) else TEASER_MIN_S
    if cfg.get('teaser_look', 'bw') != 'bw' or seconds <= least:
        return dict(PLAIN)
    return {'style': 'bw', 'label': LABELS[chosen(pdir)[0]]}


def look_for(pdir, op, seconds, before=None):
    """The look for cut.json's opening op in a video this long: its own "look", else the default. None: an opening of the
    same lines that was built before there was a default (before: that timeline's cold open, with no "look" at all) stays
    as he saw it."""
    from .timeline import cold_open_parts
    if op.get('look') is not None:
        return dict(op['look']) or dict(PLAIN)
    if before and 'look' not in before:
        now = [[p.get('from'), p.get('to')] for p in op.get('parts') or [op]]
        if [list(p.get('lines') or []) for p in cold_open_parts(before)] == now:
            return None
    return default_look(pdir, seconds)


def plan_line(pdir, opening):
    """The plan's line about a cold open's look, for his yes ('' when it stays plain)."""
    from .common import load_json
    seconds = float((load_json(Path(pdir) / 'timeline.json', {}) or {}).get('duration') or 0.0)
    if (opening or {}).get('kind') != 'cold_open' or problems(opening.get('look')):
        return ''
    look = look_of({'cold_open': {'look': look_for(pdir, opening, seconds)}})
    if not look:
        return ''
    how = [*(['black and white'] if look.get('style') == 'bw' else []), *([f"\"{look['label']}\" at the top"] if look.get('label') else [])]
    return f"  It looks like a teaser ({', '.join(how)}) until the video itself starts."


def look_of(timeline):
    """The cold open's look, or None (no cold open, no look, or a look that changes nothing)."""
    look = (timeline.get('cold_open') or {}).get('look')
    return look if look and (look.get('style') == 'bw' or str(look.get('label') or '').strip()) else None


def black_and_white(timeline):
    return (look_of(timeline) or {}).get('style') == 'bw'


def label_png(path, text, W, H, logo=None, colours=None):
    """The label at the top left (a small block in the video's accent colour, a dark one with the words), frame-sized and
    see-through, with the logo's picture under it when there is one."""
    from PIL import Image, ImageDraw
    from . import textdraw
    from .colours import EDITKARO, to_rgb
    from .polish import SAFE, font_for
    c = {r: to_rgb(v) for r, v in EDITKARO.items()}
    c.update({r: tuple(v) for r, v in (colours or {}).items() if r in c and v})
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if logo and Path(logo).exists():
        img.alpha_composite(Image.open(logo).convert('RGBA').resize((W, H)))
    text = str(text or '').strip()
    if text:
        d = ImageDraw.Draw(img)
        size = int((W * 0.05) if H > W else H * 0.042)
        font = font_for(text, size)
        tw = textdraw.length(d, text, font)
        asc, desc = font.getmetrics()
        pad = int(size * 0.5)
        x, y, h = int(W * SAFE), int(H * SAFE * 1.2), int(asc + desc + 0.8 * pad)
        d.rectangle([x, y, x + h, y + h], fill=c['accent'][:3] + (255,))
        m = h * 0.31                                    # a "play" triangle in the block
        d.polygon([(x + m * 1.15, y + m), (x + m * 1.15, y + h - m), (x + h - m * 0.85, y + h / 2)],
                  fill=c['background'][:3] + (255,))
        d.rectangle([x + h, y, x + h + int(tw + 2 * pad), y + h], fill=c['background'][:3] + (235,))
        textdraw.text(img, (x + h + pad, y + (h - asc - desc) / 2), text, font, c['text'][:3] + (255,))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return Path(path)


def lay_label(pdir, timeline, logo=None, colours=None):
    """Draws the label for this timeline's cold open and keeps its path in timeline["cold_open"]["look"]["png"]."""
    look = look_of(timeline)
    if not look:
        return None
    if not str(look.get('label') or '').strip():
        look.pop('png', None)
        return None
    from .common import name_by_content                 # EK-020: another label (or logo, or colours): another file
    out = Path(pdir) / 'polish' / 'overlays' / 'teaser-label.png'
    look['png'] = str(name_by_content(label_png(out, look['label'], int(timeline['width']), int(timeline['height']), logo,
                                                colours)))
    return look['png']


def grey(img):
    """A Pillow picture in the teaser's black and white (the storyboard's still)."""
    from PIL import ImageEnhance, ImageOps
    alpha = img.getchannel('A') if img.mode == 'RGBA' else None
    out = ImageEnhance.Contrast(ImageOps.grayscale(img.convert('RGB')).convert('RGB')).enhance(CONTRAST)
    if alpha is not None:
        out.putalpha(alpha)
    return out


def _copy_still(src, folder):
    from PIL import Image, ImageOps
    key = hashlib.sha1(f'{Path(src).resolve()}|{Path(src).stat().st_mtime_ns}|{VERSION}'.encode('utf-8')).hexdigest()[:12]
    out = Path(folder) / f'bw-{key}.png'
    if not out.exists():
        grey(ImageOps.exif_transpose(Image.open(src))).save(out)
    return out


def _copy_video(src, a, b, fps, folder, enc_args):
    """[a, b] of a video in black and white, with its sound, at fps. Made once; None when it could not be made."""
    st = Path(src).stat()
    key = hashlib.sha1(f'{Path(src).resolve()}|{st.st_size}|{st.st_mtime_ns}|{a:.4f}|{b:.4f}|{fps}|{FILTER}|{VERSION}'
                       .encode('utf-8')).hexdigest()[:12]
    out = Path(folder) / f'bw-{key}.mp4'
    if out.exists() and out.stat().st_size > 0:
        return out
    part = out.with_suffix('.part.mp4')
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.4f}', '-i', str(src), '-t', f'{b - a:.4f}',
                        '-map', '0:v:0', '-map', '0:a:0?', '-vf',
                        f'fps={fps.numerator}/{fps.denominator},{FILTER},format=yuv420p', *enc_args,
                        '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', str(part)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0 or not part.exists():
        part.unlink(missing_ok=True)
        print('   ! the teaser: one clip could not be made black and white: '
              + ((r.stderr or '').strip().splitlines() or ['?'])[-1][:200])
        return None
    part.replace(out)
    return out


def with_look(timeline, folder, enc_args=None):
    """A copy of the timeline (with its cold open in front: timeline.with_cold_open) whose opening clips on V1 and V2
    point at black-and-white copies. -> (timeline, how many)."""
    from .common import rate
    from .export import media_for, picture_for
    if not black_and_white(timeline) or not (timeline.get('cold_open') or {}).get('applied'):
        return timeline, 0
    if enc_args is None:
        from .render import video_encoder
        enc_args = video_encoder('auto', int(timeline['height']), 'teaser')[0]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tl = copy.deepcopy(timeline)
    tl_fps = rate(tl['fps'])
    n = 0

    def clips():
        """(track, number, clip, its media, where it is a video: what _copy_video needs, else None)"""
        for name in ('V1', 'O1', 'O2', 'V2'):           # (O1, O2: EK-029, the second recording)
            for k, it in enumerate(tl['tracks'].get(name) or []):
                if not it.get('cold_open') or it.get('placeholder') or it.get('enabled') is False:
                    continue
                m = tl['media'][it['media']]
                src, a, _, fps, _ = (picture_for if name != 'V2' else media_for)(tl, it, False)
                ln = float(Fraction(int(it['len_f'])) / tl_fps)
                if m.get('kind') == 'still' or Path(src).suffix.lower() in PICTURES:
                    yield name, k, it, m, src, ln, None
                else:
                    f = tl_fps if name != 'V2' else fps
                    yield name, k, it, m, src, ln, (str(src), float(a), float(a) + ln + 2 / float(f), f)
    # EK-016: the videos first, three at a time (each one once); then every clip takes its own
    from . import card
    all_clips = list(clips())
    todo = list(dict.fromkeys(c[-1] for c in all_clips if c[-1]))
    made = dict(zip(todo, card.together(lambda j: _copy_video(*j, folder, enc_args), todo, min(3, card.at_once()))))
    for name, k, it, m, src, ln, job in all_clips:
        if not job:
            got = {'path': str(_copy_still(src, folder)), 'kind': 'still'}
        else:
            f, out = job[-1], made[job]
            if not out:
                continue
            got = {'path': str(out), 'fps': f'{f.numerator}/{f.denominator}', 'offset': None,
                   'duration': round(ln + 2 / float(f), 4)}
        if name != 'V2':                                # the picture only: its sound (A1) stays the recording's
            it['picture'] = {**got, 'from': it['src_in']}
        else:
            mid = f"bw-{it['media']}-{k}"
            tl['media'][mid] = {**m, **got, 'edit_copy': None}
            if m.get('kind') != 'still':
                it['src_in'], it['src_out'] = 0.0, round(ln, 6)
            it['media'] = mid
        n += 1
    return tl, n
