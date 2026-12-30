"""Moving graphics (2.0.0): a subscribe button that rises from below, a title card, a name tag, a ranking badge ...
drawn by a small web page each (assets/graphics/<kind>.html: the words, colours and font filled in here) and turned
into see-through pictures by HyperFrames (HeyGen's open-source engine, Apache 2.0: a headless Chrome plays the page's
GSAP animation frame by frame). Each graphic becomes a numbered run of see-through PNG pictures, which the EditKaro
button brings into Resolve as one clip (the road the hearts effects take since 1.1.3), and the same animation as a
ProRes 4444 .mov for timeline.xml / timeline.otio and a saved video. The polish puts them on V6 ("Graphics").

    python run.py graphics --setup          install the engine (Node 22.19+ needed: about 120 MB, and its browser,
                                            about 150 MB, both in EditKaro's cache folder, once)
    python run.py graphics --check          is it ready?
    python run.py graphics --list           the kinds, their words and how long each plays
    python run.py graphics --sample nametag [--project <p>] [--text "Dara Singh"]
                                            one graphic drawn alone (in the video's colours and size), to look at

The engine is pinned (ENGINE_VERSION) and runs with its telemetry, its self-update and its first-use downloads
switched off; the pages load nothing from the internet (GSAP and the font sit next to each page). Without Node or the
engine, EditKaro says so and the edit goes on without moving graphics. Off: "no motion graphics" (project.json
"graphics": false) for one video, settings "graphics": false for all (as before 2.0.0).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from .common import CACHE, ROOT, fmt_ts, has_devanagari, load_json, project_dir, rate, rebuild_all, save_json, settings

ENGINE_VERSION = '0.10.41'      # hyperframes on npm, tested with EditKaro 2.0.0
GSAP_VERSION = '3.15.1'
NODE_MIN = (22, 19)
HOME = CACHE / 'graphics'       # node_modules/hyperframes, node_modules/gsap
TEMPLATES = ROOT / 'assets' / 'graphics'

# Every kind: how long it plays (dur, and the range polish.json may ask), where it sits (place), how long before its
# word it starts (lead: it lands as he says it), its words with their most letters (words; need: the ones it can't do
# without), other settings polish.json may give (opts), the sounds that go with it ((seconds into the graphic, mood):
# a click starts there; a whoosh is loudest there), and its sample words (data; the made-up Ramayan examples).
# EK-020: full: the seconds after which everything of it has arrived (its page's own times): the storyboard's still.
KINDS = {
    'subscribe': {'dur': 3.4, 'range': (3.2, 5.0), 'full': 2.1, 'place': 'bottom_centre', 'lead': 0.4, 'cta': True,
                  'data': {'label': 'SUBSCRIBE', 'done': 'SUBSCRIBED'}, 'words': {'label': 14, 'done': 16},
                  'need': (), 'opts': (), 'sounds': ((1.03, 'click'), (1.89, 'click')),
                  'what': 'the subscribe button rises, a pointer clicks it (SUBSCRIBED) and the bell'},
    'like': {'dur': 2.8, 'range': (2.6, 4.5), 'full': 1.3, 'place': 'bottom_centre', 'lead': 0.3, 'cta': True,
             'data': {'mode': 'like', 'label': 'LIKE'}, 'words': {'label': 16}, 'need': (), 'opts': ('mode',),
             'sounds': ((0.98, 'click'),),
             'what': 'a like (or "mode": "comment") button, clicked: it fills and pops'},
    'title': {'dur': 3.6, 'range': (2.5, 6.0), 'full': 1.2, 'place': 'bottom_side', 'lead': 0.3,
              'data': {'title': 'TEAM RAMAYAN', 'kicker': '', 'size': 104, 'maxw': 0.34},
              'words': {'title': 32, 'kicker': 24}, 'need': ('title',), 'opts': (), 'sounds': ((0.25, 'whoosh'),),
              'what': 'a big title card, letter by letter, bottom left (a small line above it: kicker)'},
    'nametag': {'dur': 3.4, 'range': (2.5, 6.0), 'full': 0.9, 'place': 'bottom_side', 'lead': 0.3,
                'data': {'name': 'Dara Singh', 'role': 'Hanuman, Ramayan (1987)', 'maxw': 0.34},
                'words': {'name': 28, 'role': 36}, 'need': ('name',), 'opts': (), 'sounds': (),
                'what': 'a person\'s name and what they are, as a lower third'},
    'rank': {'dur': 3.4, 'range': (2.5, 6.0), 'full': 1.0, 'place': 'bottom_side', 'lead': 0.3,
             'data': {'number': '#1', 'name': 'Bajrang Bali', 'sub': '', 'maxw': 0.3},
             'words': {'number': 4, 'name': 28, 'sub': 36}, 'need': ('number', 'name'), 'opts': (),
             'sounds': ((0.35, 'whoosh'),), 'what': 'a list\'s number on a badge with its name (a top-5 pick)'},
    'stat': {'dur': 3.2, 'range': (2.6, 6.0), 'full': 1.7, 'place': 'side_middle', 'lead': 0.3,
             'data': {'value': '78', 'label': 'EPISODES', 'prefix': '', 'suffix': '', 'maxw': 0.4},
             'words': {'value': 14, 'label': 28, 'prefix': 3, 'suffix': 8}, 'need': ('value',),
             'opts': ('bar', 'size'), 'sounds': (),
             'what': 'a number that counts up (box office, a rating), "bar": 0-1 fills a bar to it, "size": 1.5 = bigger'},
    'quote': {'dur': 4.0, 'range': (3.0, 7.0), 'full': 1.4, 'place': 'side_middle', 'lead': 0.2,
              'data': {'text': 'Main Ram ka sevak hoon', 'by': 'Hanuman', 'maxw': 0.36},
              'words': {'text': 90, 'by': 30}, 'need': ('text',), 'opts': (), 'sounds': (),
              'what': 'a short quote, word by word, and who said it'},
    'topic': {'dur': 4.0, 'range': (2.0, 900.0), 'full': 0.7, 'place': 'top_corner', 'lead': 0.0, 'held': 0.7,
              'data': {'kicker': 'PART 2', 'text': "RAVAN'S LANKA", 'maxw': 0.3},
              'words': {'kicker': 16, 'text': 30}, 'need': ('text',), 'opts': (), 'sounds': (),
              'what': 'a small tag in a top corner while a part lasts ("until" its last words)'},
    'mark': {'dur': 2.4, 'range': (1.6, 5.0), 'full': 0.8, 'place': 'where', 'lead': 0.2,
             'data': {'shape': 'circle', 'label': '', 'r': 0.09}, 'words': {'label': 20}, 'need': (),
             'opts': ('shape', 'r'), 'sounds': (),
             'what': 'a hand-drawn circle, arrow or underline ("shape") on something at "where" [x, y]'},
    'emoji': {'dur': 2.2, 'range': (1.6, 4.0), 'full': 0.9, 'place': 'beside_face', 'lead': 0.1,
              'data': {'emoji': '\U0001F602', 'size': 0.15, 'floaters': 4}, 'words': {'emoji': 8},
              'need': ('emoji',), 'opts': ('size',), 'sounds': (),
              'what': 'one emoji pops beside his face, small ones float up'},
    'divider': {'dur': 2.6, 'range': (2.0, 5.0), 'full': 1.2, 'place': 'band', 'lead': 0.3,
                'data': {'kicker': 'PART 2', 'text': 'RAM VERSUS RAVAN'}, 'words': {'kicker': 16, 'text': 28},
                'need': ('text',), 'opts': (), 'sounds': ((0.2, 'whoosh'),),
                'what': 'a band sweeps across the lower part with a new part\'s name'},
    'behind': {'dur': 3.0, 'range': (2.0, 6.0), 'full': 1.1, 'place': 'behind', 'lead': 0.3, 'matte': True,
               'data': {'text': 'RAVAN', 'size': 320, 'maxw': 0.9}, 'words': {'text': 16}, 'need': ('text',),
               'opts': ('stack', 'split'), 'sounds': ((0.25, 'whoosh'),),
               'what': 'big words behind his head (he stays in front): a part\'s or the video\'s big word; 3 words: '
                       '"split": true (left and right of his head)'},
    # EK-032 phase 3, a documentary (whenwhere.py): offered to the planner only there
    'when': {'dur': 3.2, 'range': (2.0, 4.0), 'full': 0.9, 'place': 'bottom_side', 'lead': 0.3, 'documentary': True,
             'data': {'date': '1987', 'place': 'Ayodhya', 'maxw': 0.5}, 'words': {'date': 24, 'place': 30}, 'need': (), 'opts': (),
             'sounds': (), 'what': 'a date and a place ("1453", "Constantinople"), or one of them: only what he says'},
    'years': {'dur': 4.6, 'range': (3.0, 8.0), 'full': 2.0, 'place': 'band', 'lead': 0.8, 'documentary': True,
              'data': {'title': 'RAMAYAN ON SCREEN', 'points': [{'x': 0.0, 'show': '1917', 'label': 'Lanka Dahan'},
                                                                 {'x': 0.2385, 'show': '1943', 'label': 'Ram Rajya'},
                                                                 {'x': 0.6422, 'show': '1987', 'label': 'Ramayan'},
                                                                 {'x': 1.0, 'show': '2026', 'label': 'Ramayana'}],
                       'breaks': [], 'from': 1, 'to': 2, 'again': False},
              'words': {'title': 40}, 'need': (), 'opts': (), 'sounds': (),
              'what': 'a line of 3 to 8 years or days ("points": [{"at": 1453, "label": "..."}], "now": the one he talks about, "unit": '
                      '"day"); seen "again": "<its id>" later, it goes on from there'},
}
AREA = {'bottom_centre': 'bottom', 'bottom_side': 'bottom', 'band': 'bottom', 'side_middle': 'side',
        'top_corner': 'top', 'beside_face': None, 'where': None, 'behind': 'behind'}
SHAPES = ('circle', 'arrow', 'underline')
FACE_HALF = 0.14                # about half his face's width with some air, as a share of the picture's width
STAT_SIZE = (0.5, 2.5)          # EK-020: a number's "size", times its usual one (never over his face)
SPLIT_ROOM = 0.18               # EK-020: words left and right of his head need this much of the width on each side
RATE_NOTE = 3.0                # more graphics a minute than this (on average) and the edit feels busy: a NOTE
CTA_NOTE = 2                    # more subscribe / like asks than this in one video: a NOTE (it feels pushy)
QUIET = {'HYPERFRAMES_NO_TELEMETRY': '1', 'DO_NOT_TRACK': '1', 'HYPERFRAMES_NO_UPDATE_CHECK': '1',
         'HYPERFRAMES_NO_AUTO_INSTALL': '1', 'HYPERFRAMES_NO_OPTIONAL_INSTALL': '1',
         'HYPERFRAMES_NO_CAPTURE_DOTENV': '1'}
RENDER_TIMEOUT = 900            # seconds for one graphic (a 4 s 4K graphic takes about a minute)
AT_ONCE, AT_ONCE_GB = 3, 4.0    # graphics worked on at a time (EK-016), when at least this much memory is free (GB)
SEE_THROUGH_Q = '1'             # the see-through videos' quality, fixed (EK-016): left to choose, the writer tries many for
                                # each block and ends up here anyway (the same picture, 18 s -> 4 s for 3 s of 4K)
_drawing = threading.Lock()     # ... but only one is drawn at a time: the engine uses every core by itself
LEAVE_S = 0.4                   # every page's exit starts at most this long before its end
CUT_VERSION = 1                 # of the way the hole shaped like him is cut in the words behind his head
BEHIND_MIN_CONTRAST = 3.0       # big words read at this contrast (WCAG, large text); the first colour that has it:
BEHIND_COLOURS = ('accent', 'text', 'accent2', 'background')   # (else the one with the most)


# ---------------------------------------------------------------- the engine

def node():
    return shutil.which('node')


def node_version():
    n = node()
    if not n:
        return None
    try:
        out = subprocess.run([n, '--version'], capture_output=True, text=True, encoding='utf-8', errors='replace',
                             timeout=20).stdout.strip().lstrip('v')
        return tuple(int(x) for x in out.split('.')[:2])
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def cli():
    p = HOME / 'node_modules' / 'hyperframes' / 'bin' / 'hyperframes.mjs'
    return p if p.is_file() else None


def env():
    e = dict(os.environ)
    e.update(QUIET)
    return e


def ready():
    """(True, '') or (False, what to do)."""
    v = node_version()
    if not v:
        return False, 'Node.js is not installed (nodejs.org, version 22.19 or newer), then: python run.py graphics --setup'
    if v < NODE_MIN:
        return False, f'Node.js {v[0]}.{v[1]} is too old (22.19 or newer is needed)'
    if not cli() or not (HOME / 'node_modules' / 'gsap' / 'dist' / 'gsap.min.js').is_file():
        return False, 'the graphics engine is not installed yet: python run.py graphics --setup'
    return True, ''


def setup():
    """Install the pinned engine and GSAP into HOME (install scripts off), then its browser (once)."""
    ok, why = ready()
    if not node_version() or node_version() < NODE_MIN:
        raise SystemExit(why)
    HOME.mkdir(parents=True, exist_ok=True)
    npm = shutil.which('npm')
    if not npm:
        raise SystemExit('npm was not found (it comes with Node.js)')
    if not ok:
        print(f'installing the graphics engine (hyperframes {ENGINE_VERSION}, gsap {GSAP_VERSION}) into {HOME} ...')
        subprocess.run([npm, 'install', '--prefix', str(HOME), f'hyperframes@{ENGINE_VERSION}', f'gsap@{GSAP_VERSION}',
                        '--ignore-scripts', '--no-fund', '--no-audit', '--save-exact'], check=True, env=env())
    print('its browser (about 150 MB the first time; after that only checked) ...')
    subprocess.run([node(), str(cli()), 'browser', 'ensure'], check=True, env=env())
    print('graphics engine ready')


def install_step():
    """install.py (2.0.0): the engine set up when Node.js 22.19+ is on this computer; else one line on what is missing
    (the edits go on without moving graphics). -> True when ready."""
    v = node_version()
    if not v or v < NODE_MIN:
        print(f"[!] moving graphics need Node.js 22.19 or newer ({'not found' if not v else f'{v[0]}.{v[1]} found'}): "
              'the edits go on without them. Later: install Node.js (nodejs.org), then  python run.py graphics --setup')
        return False
    try:
        setup()
    except (SystemExit, subprocess.CalledProcessError, OSError) as e:
        print(f'[!] the moving graphics engine could not be set up ({e}): the edits go on without them. Later:  '
              'python run.py graphics --setup')
        return False
    print('[ok] moving graphics engine')
    return True


# ---------------------------------------------------------------- one graphic

def hexes(colours):
    """The video's colours (colours.palette: tuples) as the page's '#RRGGBB'."""
    from .colours import EDITKARO, on, to_hex, to_rgb
    c = {r: to_rgb(v) for r, v in EDITKARO.items()}
    c.update({r: tuple(v) for r, v in (colours or {}).items() if r in c and v})
    out = {r: to_hex(v) for r, v in c.items()}
    out['on_accent'] = on(out['accent'])
    return out


def font_file(text, fonts_dirs=()):
    """The brand's bold font when it has the letters (Hindi needs a font with Devanagari), else EditKaro's own."""
    from .polish import FONT_EXT, font_covers
    for d in fonts_dirs:
        fonts = sorted(f for f in Path(d).iterdir() if f.suffix.lower() in FONT_EXT) if Path(d).is_dir() else []
        strong = [f for f in fonts if any(w in f.stem.lower() for w in ('extrabold', 'black', 'heavy', 'bold'))]
        for f in strong or fonts:
            if font_covers(f, text):
                return f
    return ROOT / 'assets' / 'fonts' / ('Poppins-ExtraBold.ttf' if has_devanagari(text) else 'Montserrat-ExtraBold.ttf')


def fps_text(fps):
    fr = Fraction(str(fps)).limit_denominator(100000)
    return str(fr.numerator) if fr.denominator == 1 else f'{fr.numerator}/{fr.denominator}'


def _words(d):
    return ' '.join([str(v) for k, v in d.items() if isinstance(v, str) and k not in ('mode', 'shape', 'logo')]
                    + [f"{p['show']} {p['label']}" for p in d.get('points') or []])


def compose(kind, data, out_dir, W, H, fps, dur=None, colours=None, fonts_dirs=(), logo=None, font=None):
    """Writes the graphic's page (index.html, ek.js, gsap.min.js, its font, its logo) into out_dir. -> out_dir."""
    if kind not in KINDS:
        raise ValueError(f'unknown graphic {kind!r} ({", ".join(KINDS)})')
    out_dir = Path(out_dir)
    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True)
    d = {**KINDS[kind]['data'], **(data or {})}
    if 'ax' not in d:                                   # no place given: its usual one (no face known)
        d.update({k: v for k, v in place(kind, d, None, W, H).items() if k not in d})
    font = Path(font) if font else font_file(_words(d), fonts_dirs)
    shutil.copy(font, out_dir / ('font' + font.suffix.lower()))
    shutil.copy(HOME / 'node_modules' / 'gsap' / 'dist' / 'gsap.min.js', out_dir / 'gsap.min.js')
    shutil.copy(TEMPLATES / 'ek.js', out_dir / 'ek.js')
    d['logo'] = None
    if logo and Path(logo).is_file():
        shutil.copy(logo, out_dir / ('logo' + Path(logo).suffix.lower()))
        d['logo'] = 'logo' + Path(logo).suffix.lower()
    c = hexes(colours)
    r, g, b = (int(c['background'][i:i + 2], 16) for i in (1, 3, 5))
    values = {'W': str(int(W)), 'H': str(int(H)), 'U': f'{min(W, H) / 1080:.5f}', 'FPS': fps_text(fps),
              'DUR': f'{float(dur or KINDS[kind]["dur"]):.3f}', 'FONT': 'font' + font.suffix.lower(),
              'BG': c['background'], 'BG_RGBA': f'rgba({r}, {g}, {b}, 0.88)', 'TEXT': c['text'], 'ACCENT': c['accent'],
              'ACCENT2': c['accent2'], 'ON_ACCENT': c['on_accent'],
              'DATA': json.dumps(d, ensure_ascii=False).replace('</', '<\\/')}
    page = (TEMPLATES / f'{kind}.html').read_text(encoding='utf-8')
    for k, v in values.items():
        page = page.replace('{{' + k + '}}', v)
    left = re.findall(r'\{\{[A-Z0-9_]+\}\}', page)
    if left:
        raise ValueError(f'{kind}.html: not filled: {", ".join(sorted(set(left)))}')
    (out_dir / 'index.html').write_text(page, encoding='utf-8')
    return out_dir


def to_mov(frames_dir, first, fps):
    """A run of see-through PNGs -> frames_dir + '.mov' (ProRes 4444, its see-through kept)."""
    fr = Fraction(fps_text(fps)).limit_denominator(100000)
    out = Path(frames_dir).with_suffix('.mov')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', f'{fr.numerator}/{fr.denominator}',
                    '-start_number', str(first), '-i', str(Path(frames_dir) / 'frame_%06d.png'), '-c:v', 'prores_ks',
                    '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-alpha_bits', '16', '-qscale:v',
                    SEE_THROUGH_Q, '-vendor', 'apl0', str(out)], check=True)
    return str(out)


def render(page_dir, frames_dir=None, mov=True):
    """The page -> frames_dir/frame_000001.png ... (see-through) and (mov) frames_dir + '.mov' (ProRes 4444).
    -> {'pattern', 'first', 'last', 'frames', 'mov', 'seconds'}."""
    import time
    ok, why = ready()
    if not ok:
        raise RuntimeError(why)
    from .card import used
    used('moving-graphics', False)                      # (EK-050: no faster on the card: card.DRAWN, docs/research.md)
    page_dir = Path(page_dir)
    frames_dir = Path(frames_dir or page_dir.with_name(page_dir.name + '-frames'))
    shutil.rmtree(frames_dir, ignore_errors=True)
    t = time.time()
    with _drawing:
        r = subprocess.run([node(), str(cli()), 'render', '--format', 'png-sequence', '--output', str(frames_dir)],
                           cwd=str(page_dir), env=env(), capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=RENDER_TIMEOUT)
    pics = sorted(frames_dir.glob('frame_*.png')) if frames_dir.is_dir() else []
    if r.returncode or not pics:
        tail = '\n'.join((r.stdout + r.stderr).strip().splitlines()[-8:])
        raise RuntimeError(f'the graphics engine failed on {page_dir.name}:\n{tail}')
    first, last = int(pics[0].stem.split('_')[1]), int(pics[-1].stem.split('_')[1])
    got = {'pattern': str(frames_dir / 'frame_%06d.png'), 'first': first, 'last': last, 'frames': len(pics),
           'mov': None, 'seconds': round(time.time() - t, 1)}
    if mov:
        got['mov'] = to_mov(frames_dir, first, _page_fps(page_dir))
    return got


def _page_fps(page_dir):
    m = re.search(r'data-fps="([^"]+)"', (Path(page_dir) / 'index.html').read_text(encoding='utf-8'))
    return m.group(1) if m else '30'


def _sig(kind, d, W, H, fps, dur, colours, font, logo, extra=''):
    """A fingerprint of everything a graphic's pictures depend on: the same one = the pictures made before."""
    h = hashlib.md5(json.dumps([ENGINE_VERSION, kind, d, int(W), int(H), fps_text(fps), round(float(dur), 3),
                                hexes(colours), extra], sort_keys=True, ensure_ascii=False, default=str).encode())
    for f in (TEMPLATES / f'{kind}.html', TEMPLATES / 'ek.js'):
        h.update(f.read_bytes())
    for f in (font, logo):
        if f and Path(f).is_file():
            h.update(f'{Path(f).name}:{Path(f).stat().st_size}'.encode())
    return h.hexdigest()[:16]


def _still_there(got):
    if not got:
        return False
    runs = [got] if 'pattern' in got else [v for v in got.values() if isinstance(v, dict)]
    files = [r['mov'] for r in runs if r.get('mov')] + ([got['still']] if isinstance(got.get('still'), str) else [])
    pics = [Path(r['pattern'].replace('%06d', f"{r['last']:06d}")) for r in runs]
    return bool(runs) and all(p.is_file() for p in pics) and all(Path(f).is_file() for f in files)


def make(kind, data, out_dir, W, H, fps, dur=None, colours=None, fonts_dirs=(), logo=None, mov=True, cache=True):
    """compose + render: out_dir/page/ and out_dir/frames-<code>/ (+ frames-<code>.mov), kept for the next build when
    nothing it depends on changed (made.json). The code is its fingerprint's (EK-020): a changed graphic is another
    file for Resolve and the picture caches, and an older timeline there still finds its own. (mov false: only the
    pictures the next step works from: frames/.) -> render's dict (+ 'cached': True when kept)."""
    out_dir = Path(out_dir)
    d = {**KINDS[kind]['data'], **(data or {})}
    dur = float(dur or KINDS[kind]['dur'])
    font = font_file(_words(d), fonts_dirs)
    sig = _sig(kind, d, W, H, fps, dur, colours, font, logo, 'mov' if mov else '')
    old = load_json(out_dir / 'made.json', {}) or {}
    if cache and not rebuild_all() and old.get('sig') == sig and _still_there(old.get('got')):
        return {**old['got'], 'cached': True}
    page = compose(kind, d, out_dir / 'page', W, H, fps, dur, colours, fonts_dirs, logo, font=font)
    got = render(page, out_dir / (f'frames-{sig[:8]}' if mov else 'frames'), mov)
    save_json(out_dir / 'made.json', {'sig': sig, 'got': got})
    return got


def make_held(kind, data, out_dir, W, H, fps, dur, colours=None, fonts_dirs=(), logo=None, cache=True):
    """A long graphic (a topic tag for a whole part): drawn short, then cut into its arrival (out_dir/in-<code>), one
    held picture (still-<code>.png) and its leaving (out-<code>), so a minute-long tag costs no more than a short one.
    -> {'in': run, 'still': png, 'hold_s': seconds of the held picture, 'out': run} (runs as render gives them)."""
    out_dir = Path(out_dir)
    settle = float(KINDS[kind]['held'])
    short = settle + 0.3 + LEAVE_S
    got = make(kind, data, out_dir, W, H, fps, short, colours, fonts_dirs, logo, mov=False, cache=cache)
    sig = (load_json(out_dir / 'made.json', {}) or {}).get('sig')
    old = load_json(out_dir / 'held.json', {}) or {}
    f = float(rate(fps_text(fps)))
    if got.get('cached') and old.get('sig') == sig and _still_there(old.get('got')):
        parts = {**old['got'], 'cached': True}
    else:
        pics = sorted(Path(got['pattern']).parent.glob('frame_*.png'))
        n_in = max(1, int(round(settle * f)))
        still_i = min(len(pics) - 1, int(round((settle + 0.15) * f)))
        out_i = min(len(pics) - 1, int(round((short - LEAVE_S) * f)))
        parts = {}
        for name, run in (('in', pics[:n_in]), ('out', pics[out_i:])):
            d = out_dir / f'{name}-{sig[:8]}'               # (EK-020: named after what it shows, as in make)
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
            for k, p in enumerate(run, 1):
                shutil.copy(p, d / f'frame_{k:06d}.png')
            parts[name] = {'pattern': str(d / 'frame_%06d.png'), 'first': 1, 'last': len(run), 'frames': len(run),
                           'mov': to_mov(d, 1, fps)}
        still = out_dir / f'still-{sig[:8]}.png'
        shutil.copy(pics[still_i], still)
        parts['still'] = str(still)
        save_json(out_dir / 'held.json', {'sig': sig, 'got': parts})
    return {**parts, 'hold_s': round(dur - (parts['in']['frames'] + parts['out']['frames']) / f, 3)}


# ---------------------------------------------------------------- where it sits

def place(kind, item, face, W, H, logo_corner=None, text_low=False):
    """Where a graphic sits, away from his face (face: its centre as shares, or None): {'ax', 'x', 'ay', 'y'} for
    ek.js's EK.place (a mark: 'px', 'py' too). A pop-up (V3) at the bottom at the same time (text_low) lifts it."""
    from .polish import V_SAFE_X, V_SAFE_Y, V_TEXT_Y
    k = KINDS[kind]['place']
    tall = H > W
    fx, fy = face if face else (0.5, 0.4)
    bottom = 0.08 + (0.13 if text_low else 0.0)
    side = item.get('side') if item.get('side') in ('left', 'right') else ('right' if fx < 0.42 else 'left')
    if tall and k in ('bottom_centre', 'bottom_side', 'side_middle', 'band'):
        # a vertical video: high up, centred, clear of the apps' buttons (right, bottom) and the captions (lower middle)
        return {'ax': 'centre', 'x': 0.5, 'ay': 'top', 'y': V_TEXT_Y + (0.1 if text_low else 0.0)}
    if k == 'bottom_centre':
        return {'ax': 'centre', 'x': 0.5, 'ay': 'bottom', 'y': bottom + 0.02}
    if k == 'bottom_side':
        y = bottom + (0.11 if logo_corner == f'bottom-{side}' else 0.0)       # above the logo, on its side
        return {'ax': side, 'x': 0.05 if side == 'left' else 0.95, 'ay': 'bottom', 'y': y}
    if k == 'side_middle':
        side = item.get('side') if item.get('side') in ('left', 'right') else ('right' if fx < 0.5 else 'left')
        room = (fx - FACE_HALF - 0.05) if side == 'left' else (0.95 - fx - FACE_HALF)     # up to his face, not over it
        return {'ax': side, 'x': 0.05 if side == 'left' else 0.95, 'ay': 'middle', 'y': 0.44,
                'maxw': round(min(KINDS[kind]['data']['maxw'], max(0.2, room - 0.06)), 3),
                **({'room': round(max(0.2, room), 3)} if item.get('size') else {})}      # a bigger one stops there too
    if k == 'top_corner':
        side = item.get('side') if item.get('side') in ('left', 'right') else \
            ('right' if logo_corner == 'top-left' else 'left')
        if tall:
            return {'ax': 'centre', 'x': 0.5, 'ay': 'top', 'y': V_SAFE_Y[0] - 0.04}
        return {'ax': side, 'x': 0.04 if side == 'left' else 0.96, 'ay': 'top', 'y': 0.06}
    if k == 'beside_face':
        off = 0.26 if tall else 0.17
        x = min(fx + off, (V_SAFE_X[1] if tall else 0.9)) if fx < 0.5 else max(fx - off, (V_SAFE_X[0] if tall else 0.1))
        return {'ax': 'centre', 'x': round(x, 4), 'ay': 'middle', 'y': round(max(0.15, fy - 0.12), 4)}
    if k == 'band':
        return {'ax': 'left', 'x': 0.0, 'ay': 'bottom', 'y': bottom + 0.04}
    if k == 'behind':                                   # across the top of his head: it covers their lower part
        at = {'ax': 'centre', 'x': 0.5, 'ay': 'middle', 'y': round(max(0.2 if tall else 0.17, fy - 0.13), 4)}
        if item.get('split') and not tall and min(fx, 1 - fx) - FACE_HALF - 0.04 >= SPLIT_ROOM:
            at['gap'] = [round(fx - FACE_HALF, 4), round(fx + FACE_HALF, 4)]     # EK-020: no word where his head is
        return at
    w = item.get('where_screen') or item.get('where') or (0.5, 0.5)          # 'where': a mark
    return {'ax': 'left', 'x': 0.0, 'ay': 'top', 'y': 0.0, 'px': round(float(w[0]), 4), 'py': round(float(w[1]), 4)}


# ---------------------------------------------------------------- polish.json: the check and the build

NO_HOOK_KINDS = ('rank', 'divider', 'topic', 'like', 'subscribe', 'years')   # 2.1.0: list graphics belong to the real place


def in_hook(item):
    """2.1.0: may this graphic show in the cold open (the hook)? Its own "hook" says; else a rank, divider, topic tag,
    like or subscribe button stays out (settings "graphics_in_hook": true turns that off), the rest shows."""
    if isinstance(item.get('hook'), bool):
        return item['hook']
    return item.get('kind') not in NO_HOOK_KINDS or bool(settings().get('graphics_in_hook', False))


def stacked(item):
    """2.1.0: the words behind his head, one word a line, the lines touching: its own "stack" says; else when the text
    is 2 words or more (the owner's own fix stacked two; settings "stack_words": false turns that off)."""
    if isinstance(item.get('stack'), bool):
        return item['stack']
    words = str((item.get('words') or {}).get('text') or '').split()
    return item.get('kind') == 'behind' and len(words) >= 2 and settings().get('stack_words', True) is not False


def span(item):
    """(start, end) in the clean video of a checked graphic (its anchor resolved by polish.check)."""
    K = KINDS[item['kind']]
    t0 = max(0.0, item['at']['t'] - K['lead'])
    dur = float(item.get('dur') or K['dur'])
    if item.get('until_t'):
        dur = max(K['range'][0], float(item['until_t']) - t0)
    return t0, t0 + dur


def check(plan, total=None, covered=None, said=None):
    """polish.json's "graphics": -> (problems, notes). Anchors are resolved before (polish.check: item['at']). said (EK-032): what
    the video says (whenwhere.Said): a date, a place or a year nobody said is a problem.
    covered(t0, t1): the share of that time a full-screen B-roll clip hides him (polish.covered_fn)."""
    problems, notes = [], []
    items = plan.get('graphics') or []
    for k, it in enumerate(items):
        name = it.get('id') or f'graphics[{k}]'
        kind = it.get('kind')
        if kind not in KINDS:
            problems.append(f"{name}: kind must be one of {', '.join(KINDS)}")
            continue
        K = KINDS[kind]
        words = it.get('words') or {}
        if not isinstance(words, dict):
            problems.append(f'{name}: "words" must be like {json.dumps({w: "..." for w in K["words"]})}')
            continue
        for w in words:
            if w not in K['words']:
                problems.append(f"{name}: a {kind} has no \"{w}\" (its words: {', '.join(K['words'])})")
        for w in K['need']:
            if not str(words.get(w, '')).strip():
                problems.append(f'{name}: a {kind} needs "words": {{"{w}": ...}}')
        for w, most in K['words'].items():
            if len(str(words.get(w, ''))) > most:
                problems.append(f"{name}: \"{words[w]}\" is longer than {most} letters (shorten it)")
        if it.get('dur') is not None and not (isinstance(it['dur'], (int, float))
                                              and K['range'][0] <= it['dur'] <= K['range'][1]):
            problems.append(f"{name}: dur must be {K['range'][0]:g}-{K['range'][1]:g} s for a {kind}")
        if it.get('until') and kind != 'topic':
            problems.append(f'{name}: only a topic tag stays "until" a place (others: "dur")')
        if it.get('side') is not None and it['side'] not in ('left', 'right'):
            problems.append(f'{name}: "side" must be "left" or "right"')
        if it.get('stack') is not None and not isinstance(it['stack'], bool):     # 2.1.0: one word a line
            problems.append(f'{name}: "stack" must be true or false (true: each word on its own line, touching)')
        elif it.get('stack') and 'stack' not in K['opts']:
            problems.append(f'{name}: only words behind his head can "stack"')
        if kind == 'behind':                            # EK-020: his head hides the middle one of three words
            n_words = len(str(words.get('text') or '').split())
            if it.get('split') is not None and not isinstance(it['split'], bool):
                problems.append(f'{name}: "split" must be true or false (true: the words left and right of his head)')
            elif it.get('split') and it.get('stack'):
                problems.append(f'{name}: "split" (left and right of his head) or "stack" (one word a line), not both')
            elif it.get('split') and n_words < 2:
                problems.append(f'{name}: "split" needs 2 words or more')
            elif n_words >= 3 and not it.get('split'):
                notes.append(f'{name}: {n_words} words behind his head can\'t be read when he covers the middle one: '
                             '"split": true puts them left and right of his head; or 1-2 words, or a title')
        elif it.get('split'):
            problems.append(f'{name}: only words behind his head can "split"')
        if it.get('hook') is not None and not isinstance(it['hook'], bool):      # 2.1.0: kept out of the cold open
            problems.append(f'{name}: "hook" must be true or false (false: not shown in the cold open at the start)')
        if K.get('documentary'):
            from .whenwhere import check as check_when
            problems += check_when(it, items, said)
        if kind == 'mark':
            w = it.get('where')
            if not (isinstance(w, (list, tuple)) and len(w) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1
                                                                          for v in w)):
                problems.append(f'{name}: a mark needs "where": [x, y], shares of the picture (0-1): the thing to mark')
            if it.get('shape', 'circle') not in SHAPES:
                problems.append(f"{name}: \"shape\" must be one of {', '.join(SHAPES)}")
        if kind == 'like' and it.get('mode', 'like') not in ('like', 'comment'):
            problems.append(f'{name}: "mode" must be "like" or "comment"')
        if it.get('colour') is not None and not (isinstance(it['colour'], str)
                                                  and re.fullmatch(r'#[0-9A-Fa-f]{6}', it['colour'])):
            problems.append(f'{name}: "colour" must be like "#2E7D32" (its own colour, in place of the video\'s)')
        if K.get('matte') and covered and it.get('at') and covered(*span(it)) > 0.2:
            problems.append(f'{name}: words behind his head need him on screen, but B-roll covers him there: anchor '
                            'it where his face shows')
        if kind == 'stat' and it.get('bar') is not None and not (isinstance(it['bar'], (int, float)) and 0 < it['bar'] <= 1):
            problems.append(f'{name}: "bar" must be a share from 0 to 1 (how full the bar fills)')
        if kind == 'stat' and it.get('size') is not None and not (
                isinstance(it['size'], (int, float)) and not isinstance(it['size'], bool)
                and STAT_SIZE[0] <= it['size'] <= STAT_SIZE[1]):
            problems.append(f'{name}: "size" must be {STAT_SIZE[0]:g}-{STAT_SIZE[1]:g} (times the usual size: 1.5 = '
                            'half as big again)')
    # the same place twice at once: the second covers the first
    laid = sorted((span(it) + (AREA[KINDS[it['kind']]['place']], it.get('id') or it['kind']))
                  for it in items if it.get('kind') in KINDS and it.get('at'))
    for i, (a0, a1, area, aid) in enumerate(laid):
        for b0, b1, area2, bid in laid[i + 1:]:
            if area and area == area2 and b0 < a1 - 0.05:
                problems.append(f'{aid} and {bid} are on screen together in the same place ({area}): move one, or '
                                f'make {aid} shorter ("dur")')
    cta = sum(1 for it in items if KINDS.get(it.get('kind'), {}).get('cta'))
    if cta > CTA_NOTE:
        notes.append(f'graphics: {cta} subscribe / like buttons: more than {CTA_NOTE} in one video feels pushy')
    if total and len(laid) > max(3, RATE_NOTE * total / 60):
        notes.append(f'graphics: {len(laid)} in {total / 60:.1f} minutes (more than {RATE_NOTE:g} a minute): the edit '
                     'may feel busy')
    if items:
        ok, why = ready()
        if not ok:
            notes.append(f'graphics: {why}: the build leaves them out')
    return problems, notes


# ---------------------------------------------------------------- words behind his head

def _segments(timeline, f0, n):
    """The pieces of V1 (as the Resolve files cut them, with their zoom) under clean frames f0 .. f0+n-1:
    [(piece, first frame, how many)]."""
    from .export import v1_pieces
    out = []
    for p in v1_pieces(timeline):
        if p.get('outro') or p.get('hold'):
            continue
        a, b = max(f0, p['rec_f']), min(f0 + n, p['rec_f'] + p['len_f'])
        if b > a:
            out.append((p, a, b - a))
    return out


def _src_t(timeline, piece, f):
    """The recording's second shown at clean frame f of this piece."""
    return float(piece['src_in']) + float(Fraction(f - piece['rec_f']) / rate(timeline['fps']))


def to_screen(img, zoom, W, H):
    """A picture (or an outline) of the recording as the screen shows it: its piece's zoom ((cx, cy) in the middle,
    s times bigger, as the Resolve files set it), at W x H."""
    import cv2
    h, w = img.shape[:2]
    if zoom and float(zoom.get('scale') or 1.0) > 1.0:
        s = float(zoom['scale'])
        cw, ch = w / s, h / s
        x0 = min(max(0.0, float(zoom['cx']) * w - cw / 2), w - cw)
        y0 = min(max(0.0, float(zoom['cy']) * h - ch / 2), h - ch)
        img = img[int(round(y0)):int(round(y0 + ch)), int(round(x0)):int(round(x0 + cw))]
    return cv2.resize(img, (int(W), int(H)), interpolation=cv2.INTER_LINEAR)


def _frames(path, t, n, w, h, fps=None):
    """n RGB pictures of a recording from second t, at w x h (the background blur's reader)."""
    from . import bgblur
    proc = bgblur.reader(path, t, n, w, h, fps)
    try:
        yield from bgblur.frames_of(proc, w, h)
    finally:
        proc.stdout.close()
        proc.wait()


def _outline():
    """A new outline finder (the background blur's model: one per stretch, it follows him from frame to frame)."""
    from . import bgblur
    if not hasattr(_outline, 'sess'):
        _outline.sess = bgblur.session()
    return bgblur.Matte(_outline.sess)


def _work_size(m):
    from .bgblur import work_size
    return work_size(int(m.get('width') or 1920), int(m.get('height') or 1080))


def screen_frame(timeline, f, W, H):
    """The picture of him on screen at clean frame f (zoomed as the edit zooms it), RGB at W x H, or None."""
    for p, a, n in _segments(timeline, f, 1):
        m = timeline['media'][p['media']]
        sw, sh = _work_size(m)
        rgb = next(_frames(m['path'], _src_t(timeline, p, a), 1, sw, sh), None)
        return None if rgb is None else to_screen(rgb, p.get('zoom'), W, H)
    return None


def fill_for(rgb, box, colours=None):
    """The words' colour: the first of the video's colours (BEHIND_COLOURS) that reads on the picture inside box
    ((x0, y0, x1, y1), shares) at BEHIND_MIN_CONTRAST, else the one that reads best."""
    from .colours import contrast, to_rgb
    H, W = rgb.shape[:2]
    x0, y0, x1, y1 = box
    part = rgb[int(y0 * H):max(int(y0 * H) + 1, int(y1 * H)), int(x0 * W):max(int(x0 * W) + 1, int(x1 * W))]
    wall = tuple(int(v) for v in np.median(part.reshape(-1, 3), axis=0))
    c = hexes(colours)
    for r in BEHIND_COLOURS:
        if contrast(to_rgb(c[r]), wall) >= BEHIND_MIN_CONTRAST:
            return c[r]
    return c[max(BEHIND_COLOURS, key=lambda r: contrast(to_rgb(c[r]), wall))]


def cut_out(timeline, f0, words, out_dir, W, H, cache=True):
    """The words' pictures (words: render's dict) with a hole shaped like him in each: the outline the background
    blur finds (grown a little and softened, as there), zoomed as the edit zooms him, frame by frame from clean frame
    f0. -> out_dir/cut-<code>/frame_000001.png ... and cut-<code>.mov (render's dict; 'cached' when kept from the last
    build)."""
    import cv2
    import time
    from . import bgblur
    out_dir = Path(out_dir)
    fps = rate(timeline['fps'])
    n = int(words['frames'])
    segs = _segments(timeline, f0, n)
    key = [CUT_VERSION, bgblur.MODEL, bgblur.EDGE_LO, bgblur.EDGE_HI, bgblur.GROW_PX, bgblur.FEATHER_PX, int(W), int(H),
           (load_json(out_dir / 'made.json', {}) or {}).get('sig'), n]
    for p, a, cnt in segs:
        m = timeline['media'][p['media']]
        st = Path(m['path']).stat() if Path(m['path']).is_file() else None
        key.append([m['path'], st.st_size if st else 0, int(st.st_mtime) if st else 0,
                    round(_src_t(timeline, p, a), 4), cnt, p.get('zoom')])
    sig = hashlib.md5(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest()[:16]
    old = load_json(out_dir / 'cut.json', {}) or {}
    if cache and not rebuild_all() and old.get('sig') == sig and _still_there(old.get('got')):
        return {**old['got'], 'cached': True}
    t = time.time()
    dst = out_dir / f'cut-{sig[:8]}'
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    k = 0

    def put(hole):
        nonlocal k
        k += 1
        pic = cv2.imread(words['pattern'] % (int(words['first']) + k - 1), cv2.IMREAD_UNCHANGED)
        if hole is not None:
            pic[..., 3] = (pic[..., 3].astype(np.float32) * (1.0 - hole)).astype(np.uint8)
        cv2.imwrite(str(dst / f'frame_{k:06d}.png'), pic)

    for p, a, cnt in segs:
        while k < a - f0:                               # (a gap between pieces: the words as they are)
            put(None)
        m = timeline['media'][p['media']]
        sw, sh = _work_size(m)
        find = _outline()
        first = True
        for rgb in _frames(m['path'], _src_t(timeline, p, a), cnt, sw, sh, fps):
            if first:                                   # (the model follows him over time: shown the first one a
                for _ in range(bgblur.WARM - 1):        # few times first, as the blur does)
                    find(rgb)
                first = False
            put(to_screen(bgblur.shape(find(rgb)), p.get('zoom'), W, H))
            if k >= n:
                break
    while k < n:                                        # (the recording ended early: the words as they are)
        put(None)
    got = {'pattern': str(dst / 'frame_%06d.png'), 'first': 1, 'last': n, 'frames': n, 'mov': to_mov(dst, 1, fps),
           'seconds': round(time.time() - t, 1)}
    save_json(out_dir / 'cut.json', {'sig': sig, 'got': got})
    return got


def on(pdir=None):
    """Moving graphics are used: neither settings nor the project says "graphics": false ("no motion graphics")."""
    if settings().get('graphics', True) is False:
        return False
    return pdir is None or (load_json(Path(pdir) / 'project.json', {}) or {}).get('graphics') is not False


def input_line(pdir=None):
    """The polish input's line: the kinds of moving graphics, and whether this computer can draw them."""
    if not on(pdir):
        return 'GRAPHICS: OFF for this video ("no motion graphics", "graphics": false): plan none'
    ok, why = ready()
    from .whenwhere import on as dates_on
    dates = pdir is not None and dates_on(pdir)
    kinds = ', '.join(f"{k} ({'/'.join(K['words'])})" if K['words'] else k for k, K in KINDS.items() if dates or not K.get('documentary'))
    return (f'GRAPHICS (moving, on V6; "graphics" in polish.json; python run.py graphics --list): {kinds}'
            + ('' if ok else f'. NOT AVAILABLE here ({why}): plan none, or few (they are left out)'))


def drawn_together(jobs, quiet=False):
    """EK-016 phase 4: a graphic is a small web page drawn frame by frame (that uses every core, so one at a time: three at
    once took as long as one by one), then written as a video, which goes on while the next one is drawn. jobs: [(id, kind, make or make_held, its arguments)] -> what each gave, in order.
    "steps_together": false, little memory free, or two with the same id (the same folder): one by one."""
    from .style import free_memory_gb
    from . import card
    free = free_memory_gb()
    n = min(AT_ONCE, card.at_once()) if free is None or free >= AT_ONCE_GB else 1
    n = n if len({j[0] for j in jobs}) == len(jobs) else 1

    def one(job):
        gid, kind, fn, args = job
        if not quiet:
            print(f'   drawing {gid} ({kind}) ...', flush=True)
        return fn(*args)
    return list(card.together(one, jobs, workers=n))


def lay(pdir, plan, timeline, centres, colours, brand, add_media, frame, total, report, quiet=False):
    """polish step 3c: every graphic of polish.json drawn (or kept from the last build) and put on V6, its sounds
    returned as cues for A3 (place_sfx's (t, mood, why, id, file, align, whole))."""
    from .export import v1_pieces
    from .polish import SFX_LEAD
    items = sorted((g for g in plan.get('graphics') or [] if g.get('at') and g.get('kind') in KINDS),
                   key=lambda g: span(g)[0])
    timeline['tracks']['V6'] = []
    root = Path(pdir) / 'polish' / 'graphics'
    if not items:
        shutil.rmtree(root, ignore_errors=True)
        return []
    if not on(pdir):
        report.append(f'! moving graphics: off for this video ("graphics": false): {len(items)} left out')
        return []
    ok, why = ready()
    if not ok:
        report.append(f'! moving graphics: {why}: {len(items)} left out')
        return []
    fps = rate(timeline['fps'])
    f = float(fps)
    W, H = int(timeline['width']), int(timeline['height'])
    pieces = v1_pieces(timeline)
    v1 = timeline['tracks']['V1']
    low = [(it['rec_f'], it['rec_f'] + it['len_f']) for it in timeline['tracks'].get('V3') or []]
    logo_corner = settings().get('logo_corner', 'bottom-right') if timeline['tracks'].get('V4') else None
    fonts, logo = (list(brand['fonts']), brand['logo']) if brand else ([], None)
    cues, used, drawn, planned = [], set(), 0, []
    for n, g in enumerate(items, 1):                    # first what each one is, then the drawing, then their places
        kind = g['kind']
        K = KINDS[kind]
        t0, t1 = span(g)
        t1 = min(t1, total)
        gid = re.sub(r'[^A-Za-z0-9_-]', '', str(g.get('id') or f'G{n:02d}')) or f'G{n:02d}'
        if t1 - t0 < K['range'][0] - 0.5 / f:           # (half a frame: 2.5 s may be 2.4999 after the sums)
            report.append(f'graphic {gid}: too close to the end: left out')
            continue
        f0, f1 = frame(t0), frame(t1)
        idx = next((k for k, q in enumerate(v1) if q['rec_f'] <= f0 < q['rec_f'] + q['len_f']), None)
        face = centres.get(idx) if idx is not None else None
        item = dict(g)
        if kind == 'mark':
            from .effects import on_screen
            piece = next((q for q in pieces if q['rec_f'] <= f0 < q['rec_f'] + q['len_f']), None)
            item['where_screen'] = on_screen(g['where'], (piece or {}).get('zoom'))
        data = {**{k: v for k, v in (g.get('words') or {}).items() if k in K['words']},
                **{k: g[k] for k in K['opts'] if g.get(k) is not None},
                **place(kind, item, face, W, H, logo_corner, any(a < f1 and f0 < b for a, b in low))}
        if kind == 'when':                              # (EK-032: its sample words never stand in for a missing one)
            data = {'date': '', 'place': '', **data, **({'maxw': 0.86} if H > W else {})}
        if kind == 'years':
            from .whenwhere import data as line_data
            data.update({'title': '', **data, **line_data(g, items)})
        out = root / gid
        used.add(gid)
        # 2.1.0 (the owner: "remove the #4 ... because this is hook"): "hook": false keeps it out of the cold open
        no_hook = {} if in_hook(g) else {'hook': False}   # 2.1.0: by default list graphics stay out of it
        note = None
        if K.get('matte') and 'gap' not in data:        # (split words sit left and right of his head, on one line)
            if stacked(g):
                data['stack'] = True
            if g.get('split'):
                note = f'! graphic {gid}: no room left and right of his head for "split": the words as usual'
        own = g.get('colour')                           # 2.1.0 (the owner: big words in a costume's colour): one graphic
        g_colours = colours                             # in its own colour: the words behind his head, else its accent
        if own:
            from .colours import to_rgb
            g_colours = {**(colours or {}), 'accent': to_rgb(own)}
        draw = None                                     # (the words behind his head need the card: one by one, below)
        if K.get('matte'):
            pass
        elif K.get('held') and t1 - t0 > K['held'] + 0.3 + LEAVE_S + 1.0:
            draw = (make_held, (kind, data, out, W, H, fps, t1 - t0, g_colours, fonts, logo))
        else:
            draw = (make, (kind, data, out, W, H, fps, t1 - t0, g_colours, fonts, logo))
        planned.append((g, kind, K, gid, t0, t1, f0, f1, data, out, no_hook, own, g_colours, note, draw))
    made = iter(drawn_together([(p[3], p[1], *p[14]) for p in planned if p[14]], quiet))
    for g, kind, K, gid, t0, t1, f0, f1, data, out, no_hook, own, g_colours, note, draw in planned:
        if note:
            report.append(note)
        if not quiet and not draw:
            print(f'   drawing {gid} ({kind}) ...', flush=True)
        if K.get('matte'):                              # words behind his head: a hole shaped like him in each
            try:
                if own:
                    data['fill'] = own.upper()
                else:
                    f_look = f0 + max(0, int((f1 - f0) * 0.3))
                    rgb = screen_frame(timeline, f_look, W, H)
                    if rgb is not None:
                        y = data['y']
                        data['fill'] = fill_for(rgb, (0.05, max(0.0, y - 0.12), 0.95, min(1.0, y + 0.12)), colours)
                words_run = make(kind, data, out, W, H, fps, t1 - t0, g_colours, fonts, logo, mov=False)
                got = cut_out(timeline, f0, words_run, out, W, H)
            except Exception as e:                      # (no outline model, a recording that can't be read ...)
                report.append(f'! graphic {gid} ({kind}): {type(e).__name__}: {str(e)[:160]}: left out')
                continue
            runs = [('', got, f0)]
            cached = got.get('cached')
        elif draw[0] is make_held:
            got = next(made)
            runs = [('in', got['in'], f0)]
            hold_f = max(1, f1 - f0 - got['in']['frames'] - got['out']['frames'])
            still_f = f0 + got['in']['frames']
            mid = f'gfx-{gid}-hold'
            add_media(mid, got['still'], 'still')
            timeline['tracks']['V6'].append({'media': mid, 'src_in': 0.0, 'src_out': round(hold_f / f, 6),
                                             'rec_f': still_f, 'len_f': hold_f, 'kind': 'graphic', 'id': gid,
                                             'graphic': kind, 'label': f'{gid} {kind} (held)', **no_hook})
            runs.append(('out', got['out'], still_f + hold_f))
            cached = got.get('cached')
        else:
            got = next(made)
            runs = [('', got, f0)]
            cached = got.get('cached')
        drawn += 0 if cached else 1
        for part, run, at_f in runs:
            mid = f'gfx-{gid}' + (f'-{part}' if part else '')
            add_media(mid, run['mov'], 'video', fps=f'{fps.numerator}/{fps.denominator}',
                      duration=round(run['frames'] / f, 6), width=W, height=H, frames_pattern=run['pattern'],
                      frames_first=run['first'], frames_last=run['last'])
            timeline['tracks']['V6'].append({'media': mid, 'src_in': 0.0, 'src_out': round(run['frames'] / f, 6),
                                             'rec_f': at_f, 'len_f': run['frames'], 'kind': 'graphic', 'id': gid,
                                             'graphic': kind, **no_hook,
                                             'label': f'{gid} {kind}' + (f' ({part})' if part else '')})
        for j, (off, mood) in enumerate(K['sounds'], 1):
            if off < t1 - t0 - 0.3:
                whoosh = mood == 'whoosh'
                cues.append((round(t0 + off + (SFX_LEAD if whoosh else 0.0), 3), mood, f'{gid} {kind}', f'{gid}-s{j}',
                             None, None if whoosh else 'start', None))
        words = ' / '.join(str(v) for v in (g.get('words') or {}).values())
        report.append(f'graphic {gid}: {kind} at {fmt_ts(t0)}, {t1 - t0:.1f} s' + (f' "{words}"' if words else '')
                      + (' (kept from the last build)' if cached else ''))
    timeline['tracks']['V6'].sort(key=lambda x: x['rec_f'])
    if root.is_dir():
        for d in root.iterdir():
            if d.is_dir() and d.name not in used:
                shutil.rmtree(d, ignore_errors=True)
    if drawn and not quiet:
        print(f'   {drawn} graphic(s) drawn')
    return cues


# ---------------------------------------------------------------- the command

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--setup', action='store_true', help='install the engine and its browser (once)')
    ap.add_argument('--check', action='store_true', help='is the engine ready?')
    ap.add_argument('--list', action='store_true', help='the kinds, their words and how long each plays')
    ap.add_argument('--sample', choices=sorted(KINDS), help='draw one graphic alone, to look at')
    ap.add_argument('--project', help='in this video\'s size, frame rate, colours and brand')
    ap.add_argument('--text', help='its main words (a title, a name, a number ...)')
    a = ap.parse_args()
    if a.setup:
        setup()
        return
    if a.list:
        for k, K in KINDS.items():
            words = ', '.join(f'{w} (at most {n})' for w, n in K['words'].items())
            print(f"{k:10s} {K['what']}\n{'':10s} words: {words}; {K['dur']:g} s ({K['range'][0]:g}-{K['range'][1]:g})"
                  + (f"; also: {', '.join(K['opts'])}" if K['opts'] else ''))
        return
    if a.check or not a.sample:
        ok, why = ready()
        print(f'graphics engine: ready (hyperframes {ENGINE_VERSION}, {HOME})' if ok else f'graphics engine: {why}')
        sys.exit(0 if ok else 1)
    W, H, fps, colours, fonts, logo, out = 1920, 1080, 30, None, (), None, HOME / 'samples' / a.sample
    if a.project:
        from .brand import choose
        from .colours import palette
        pdir = project_dir(a.project)
        p = load_json(pdir / 'project.json', {}) or {}
        W, H, fps = int(p.get('width') or W), int(p.get('height') or H), p.get('fps') or fps
        bk = choose(pdir)[0]
        colours = palette(pdir, bk)
        fonts, logo = (bk['fonts'], bk['logo']) if bk else ((), None)
        out = pdir / 'graphics' / 'samples' / a.sample
    K = KINDS[a.sample]
    data = place(a.sample, {}, None, W, H)
    if a.text:
        data[(K['need'] or tuple(K['words']))[0]] = a.text
    got = make(a.sample, data, out, W, H, fps, colours=colours, fonts_dirs=fonts, logo=logo, cache=False)
    print(f"{a.sample}: {got['frames']} pictures in {got['seconds']} s -> {Path(got['pattern']).parent}")
    print(f"   see-through video: {got['mov']}")


if __name__ == '__main__':
    main()
