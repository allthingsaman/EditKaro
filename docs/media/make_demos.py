"""Makes the README's demo GIFs: the owner's raw recording on the left, the finished edit on the right, playing in
step, one feature at a time (B-roll, the words behind him, the blur, effects on his gestures ...), and the clean cut.

    .venv/Scripts/python.exe docs/media/make_demos.py              (every GIF; needs the project on this laptop)
    .venv/Scripts/python.exe docs/media/make_demos.py blur broll   (only these)
    .venv/Scripts/python.exe docs/media/make_demos.py --project <name> teaser film-review    (24 Dec 2026, for 2.2.0: from the
                                                                    owner's film review, the video the README links to)

The layout and the GIF settings (ffmpeg only: drawtext, palettegen) are copied from ClipKaro's docs/media/make_demos.py,
the owner's other repo. The footage is the owner's own video (project PROJECT in output/), shown with his yes: only
these small silent GIFs go to GitHub, never the recording or the edit. GIFs are silent, so short labels say what
happens. The finished video is the one he exported from DaVinci Resolve (final/*-upload.mp4); where each moment sits
in the raw recording comes from timeline.json, and the shift between the two (anything he added in Resolve before the
edit's start) is measured by matching their sound.

    storyboard, critic, how-it-works, library-map: pictures of pages, taken by Chrome or Edge with no window. storyboard goes
    online (the real page of its proof card).
    documentary: (27 Dec 2026, for 2.4.0) only a voice on the left, the finished documentary on the right (project atharah-din; pictures in the public domain).
    fun: (27 Dec 2026, for 2.4.0) three drawn jokes of a stream video beside the stream itself; never a meme clip with other people in it.
    drawn-jokes: (27 Dec 2026, for 2.4.0) twelve written jokes drawn as things (jokes.py) over stills of one of the owner's stream videos.
    watch-page: (28 Dec 2026, for 2.5.0) the page an autopilot video ends on (EK-044), among its storyboard cards, with one made-up note.
    proof: a fact's green card and the real page as it plays (a made-up review; needs the internet, no project).

Made by hand (17 Dec 2026), not by this script: library.png and library-tables.png, the library in DB Browser for
SQLite (a copy of ~/.cache/editkaro/library.db opened read-only with -R, so the real one is never touched; the
moments table on Browse Data, and Database Structure), the window captured and cropped below its title bar. Since
25 Dec 2026 the README shows library-map.png first, and these two under "For the curious".
resolve-face.jpg and resolve-broll.jpg: the owner's own screenshots of his edit of this video in DaVinci Resolve 21
(the Deliver page), the Windows taskbar cropped off.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
PROJECT = 'fresh-test'
FONTS = ROOT / 'assets' / 'fonts'
W, H = 800, 362                     # the GIF (GitHub shows a README about 830 px wide)
PW, PH, LX, RX, PY = 384, 216, 10, 406, 84
BG, ACCENT, GREY, MUTED, RED, GREEN = '0x0d1117', '0xFFD60A', '0x30363d', '0x8b949e', '0xF85149', '0x3FB950'
FPS = 8
SR = 4000


class Edit:
    """The project: its timeline, its parts, the finished video and the shift between the two."""

    def __init__(self, name=PROJECT):
        self.dir = ROOT / 'output' / name
        self.t = json.loads((self.dir / 'timeline.json').read_text(encoding='utf-8'))
        self.project = json.loads((self.dir / 'project.json').read_text(encoding='utf-8'))
        self.final = glob.glob(str(self.dir / 'final' / '*-upload.mp4'))[0]
        self.v1 = self.t['tracks']['V1']
        self.shift = self.measure_shift()

    def media(self, mid):
        return self.t['media'][mid]['path']

    def measure_shift(self):
        """Seconds the finished video runs ahead of the timeline: the sound of a long kept piece, found in it."""
        p = max(self.v1[:6], key=lambda x: x['len_f'])
        rec, length = p['rec_f'] / 60, p['len_f'] / 60
        a = audio(self.media(p['media']), p['src_in'] + length / 2 - 1, 2.0)
        w = audio(self.final, 0, rec + length + 40)
        a = (a - a.mean()) / (a.std() + 1e-6)
        n = len(a)
        ncc = np.correlate(w, a, 'valid') / (np.sqrt(np.convolve(w * w, np.ones(n), 'valid')) + 1e-6)
        return round(int(np.argmax(ncc)) / SR - (rec + length / 2 - 1), 3)

    def raw_pieces(self, f0, f1):
        """The raw recording shown during finished-video time [f0, f1]: [(file, start, length)]."""
        out = []
        for p in self.v1:
            a = p['rec_f'] / 60 + self.shift
            b = a + p['len_f'] / 60
            lo, hi = max(f0, a), min(f1, b)
            if hi > lo + 0.01:
                out.append((self.media(p['media']), p['src_in'] + lo - a, hi - lo))
        return out

    def joined(self, mid, src):
        """A raw time in the transcript's joined recording (the parts one after another)."""
        part = self.t['media'][mid]['part']
        s = self.project['sources'][part]
        return s.get('offset', 0) + src - s.get('in', 0)


def audio(path, start, dur):
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{start:.3f}', '-i', str(path), '-t', f'{dur:.3f}', '-map', '0:a:0',
           '-ac', '1', '-ar', str(SR), '-f', 's16le', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32)


class Gif:
    """One GIF: inputs, filter chains and labels, run in a temporary folder (fonts and texts copied there, so
    ffmpeg's filter strings need no Windows path escaping)."""

    def __init__(self, length, h=H):
        self.h = h
        self.tmp = Path(tempfile.mkdtemp(prefix='editkaro-demo-'))
        shutil.copy(FONTS / 'Montserrat-ExtraBold.ttf', self.tmp / 'm.ttf')
        shutil.copy(FONTS / 'Poppins-ExtraBold.ttf', self.tmp / 'p.ttf')
        self.length = length
        self.args, self.chains, self.draw, self.n, self.k = [], [], [], 0, 0

    def input(self, path, start=None, length=None, image=False):
        if image:
            self.args += ['-loop', '1', '-t', f'{length:.3f}', '-i', str(path)]
        else:
            self.args += ['-ss', f'{start:.3f}', '-t', f'{length:.3f}', '-i', str(path)]
        self.n += 1
        return self.n - 1

    def panel(self, parts, label, hold=0.0):
        """Joins (file, start, length) parts into one panel-sized stream; hold: the last picture stays that long."""
        names = []
        for path, start, length in parts:
            i = self.input(path, start, length)
            names.append(f'[v{i}]')
            self.chains.append(f'[{i}:v]fps={FPS},scale={PW}:{PH}:flags=lanczos,setsar=1,format=yuv420p[v{i}]')
        pad = f',tpad=stop_mode=clone:stop_duration={hold:.3f}' if hold else ''
        self.chains.append(f'{"".join(names)}concat=n={len(names)}:v=1:a=0{pad}[{label}]')

    def text(self, s, x, y, size=18, color='white', font='m', enable=None):
        self.k += 1
        (self.tmp / f't{self.k}.txt').write_text(s, encoding='utf-8')
        en = f":enable='between(t,{enable[0]:.3f},{enable[1]:.3f})'" if enable else ''
        self.draw.append(f"drawtext=fontfile={font}.ttf:textfile=t{self.k}.txt:x={x}:y={y}:fontsize={size}:"
                         f"fontcolor={color}{en}")

    def box(self, x, y, w, h, color, enable=None):
        en = f":enable='between(t,{enable[0]:.3f},{enable[1]:.3f})'" if enable else ''
        self.draw.append(f'drawbox=x={x}:y={y}:w={w}:h={h}:color={color}:t=fill{en}')

    def chip(self, s, x, y, bg, fg, w, enable=None):
        self.box(x, y, w, 22, bg, enable)
        self.text(s, x + 8, y + 4, 13, fg, 'p', enable)

    def make(self, name, left='L', right='R', colors=128):
        g = [f'color=c={BG}:s={W}x{self.h}:r={FPS}:d={self.length:.3f}[bg]',
             f'[bg][{left}]overlay={LX}:{PY}:shortest=0:eof_action=pass[b1]',
             f'[b1][{right}]overlay={RX}:{PY}:shortest=0:eof_action=pass[b2]',
             f'[b2]{",".join(self.draw) or "null"},trim=duration={self.length:.3f},split[g1][g2]',
             f'[g1]palettegen=max_colors={colors}:stats_mode=full[pal]',
             '[g2][pal]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle']
        out = OUT / f'{name}.gif'
        cmd = ['ffmpeg', '-v', 'error', '-y', *self.args, '-filter_complex', ';'.join(self.chains + g), '-loop', '0',
               str(out)]
        subprocess.run(cmd, cwd=self.tmp, check=True)
        shutil.rmtree(self.tmp, ignore_errors=True)
        print(f'{out.name}: {out.stat().st_size / 1e6:.1f} MB, {self.length:.1f} s')


def before_after(edit, name, shots, before='your recording', after="EditKaro's edit", colors=128):
    """shots: [(start, end in the finished video, title, caption)], played one after another: the raw recording at
    those moments on the left, the finished edit on the right."""
    length = sum(b - a for a, b, _, _ in shots)
    g = Gif(length)
    g.panel([p for a, b, _, _ in shots for p in edit.raw_pieces(a, b)], 'L')
    g.panel([(edit.final, a, b - a) for a, b, _, _ in shots], 'R')
    g.chip('BEFORE', LX, 52, GREY, 'white', 68)
    g.text(before, LX + 78, 54, 16, MUTED, 'p')
    g.chip('AFTER', RX, 52, ACCENT, 'black', 60)
    g.text(after, RX + 70, 54, 16, MUTED, 'p')
    t = 0.0
    for a, b, title, caption in shots:
        span = (t, t + b - a) if len(shots) > 1 else None
        g.text(title, LX, 14, 26, 'white', 'm', span)
        g.text(caption, LX, PY + PH + 14, 16, 'white', 'p', span)
        t += b - a
    g.text('Real output: the owner\'s raw recording and his finished video', LX, PY + PH + 40, 13, MUTED, 'p')
    g.make(name, colors=colors)


def clean_cut(edit, name='clean-cut'):
    """A line said three times: the raw recording plays through the fumble and the takes; the edit waits (dimmed,
    CUT) and goes on with the last take. The right side is the clean cut itself (EditKaro's first step: his face,
    before the B-roll and the finishing touches), so nothing else changes between the two. Under it, the words said
    and the whole recording with every cut in red."""
    kept1 = next(p for p in edit.v1 if p['media'] == 'm7' and abs(p['src_out'] - 462.5) < 0.05)
    kept2 = next(p for p in edit.v1 if p['media'] == 'm7' and abs(p['src_in'] - 474.483) < 0.05)
    path = edit.media('m7')
    r0, c0, c1, r1 = 459.7, kept1['src_out'], kept2['src_in'], 478.2
    length = r1 - r0
    h = H + 36
    g = Gif(length, h)
    g.panel([(path, r0, length)], 'L')
    g.panel([(path, r0, c0 - r0)], 'R1', hold=c1 - c0)
    g.panel([(path, c1, r1 - c1)], 'R2')
    g.chains.append('[R1][R2]concat=n=2:v=1:a=0[R]')
    g.text('The clean cut: the fumbles and retakes go, the last take stays', LX, 14, 22, 'white', 'm')
    g.chip('BEFORE', LX, 52, GREY, 'white', 68)
    g.text('your recording', LX + 78, 54, 16, MUTED, 'p')
    g.chip('AFTER', RX, 52, ACCENT, 'black', 60)
    g.text("EditKaro's cut", RX + 70, 54, 16, MUTED, 'p')
    cut = (c0 - r0, c1 - r0)
    g.box(RX, PY, PW, PH, 'black@0.6', cut)
    g.text('CUT', RX + PW // 2 - 30, PY + PH // 2 - 30, 40, RED, 'm', cut)
    g.text('waits for the take that stays', RX + 92, PY + PH // 2 + 20, 15, 'white', 'p', cut)
    # the words, from the transcript (joined time), each phrase with what happened to it
    off = edit.joined('m7', 0)
    words = json.loads((edit.dir / 'transcript' / 'words.json').read_text(encoding='utf-8'))
    phrases = [(459.7, 462.5, 'KEPT', GREEN, None), (462.5, 465.3, 'CUT', RED, 'take 1'),
               (465.3, 467.6, 'CUT', RED, 'a fumble'), (467.6, 470.3, 'CUT', RED, 'take 2, stopped'),
               (470.3, 474.5, 'CUT', RED, 'silence'), (474.5, 478.2, 'KEPT', GREEN, 'take 3')]
    y = PY + PH + 12
    for a, b, tag, color, what in phrases:
        said = ' '.join(w['w'] for w in words if a + off <= w['s'] < b + off) or '(silence)'
        said = said if len(said) <= 58 else said[:56] + '…'
        span = (a - r0, b - r0)
        g.chip(tag, LX, y, color, 'black', 52 if tag == 'KEPT' else 44, span)
        g.text((f'{what}: ' if what else '') + said, LX + 62, y + 2, 16, 'white', 'p', span)
    # the whole recording, every cut in red, and where this moment is
    total = sum(s['duration'] for s in edit.project['sources'])
    bx, by, bw = LX, h - 22, W - 2 * LX
    g.box(bx, by, bw, 8, GREY)
    for r in edit.t['removed']:
        a = edit.joined(r['media'], r['src_in'])
        x = bx + int(a / total * bw)
        g.box(x, by, max(2, int((r['src_out'] - r['src_in']) / total * bw)), 8, RED)
    here = bx + int(edit.joined('m7', r0) / total * bw)
    g.box(here - 1, by - 5, 3, 18, ACCENT)
    final_len = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                      edit.final], capture_output=True, text=True).stdout)
    mm = lambda s: f'{int(s) // 60} min {int(s) % 60} s'
    g.text(f'The whole recording: {mm(total)}, {len(edit.t["removed"])} cuts in red. '
           f'The finished video: {mm(final_len)}.', bx, by - 22, 13, MUTED, 'p')
    g.make(name)


def demos(edit):
    s = edit.shift
    return {
        'broll': lambda: before_after(edit, 'broll', [
            (232.4, 240.6, 'B-roll at the right line',
             'Her most glamorous moment first, with her number in your list; then the film, with its title')]),
        'words-behind': lambda: before_after(edit, 'words-behind', [
            (18.2, 21.5, 'Words behind your head',
             'Big words in your colours, behind you: you stay in front')]),
        'gestures': lambda: before_after(edit, 'gestures', [
            (106.7, 109.6, 'Effects on your hands', 'Fists on your chest: love, and the words behind you'),
            (139.3, 142.5, 'Effects on your hands', 'A heart with your hands: hearts on screen')]),
        'photo-pile': lambda: before_after(edit, 'photo-pile', [
            (197.8, 204.2, 'A pile of photos', 'Everyone in your list, dropped around you while you name them')]),
        'blur': lambda: before_after(edit, 'blur', [
            (81.5, 86.0, 'The background blurred',
             'A busy room goes soft; your face, hair and hands stay sharp')]),
        'graphics': lambda: before_after(edit, 'graphics', [
            (49.8, 57.2, 'Moving graphics', 'The like button when you ask for it, a #1 badge on your list')]),
        'cold-open': lambda: cold_open(edit),
        'clean-cut': lambda: clean_cut(edit),
        'hero': lambda: before_after(edit, 'hero', [
            (255.3, 257.6, 'B-roll at the right line', 'Kate Bishop, the moment you name her'),
            (18.6, 21.0, 'Words behind your head', 'Big words behind you, you in front'),
            (139.6, 142.2, 'Effects on your hands', 'A heart with your hands: hearts on screen'),
            (199.6, 202.4, 'A pile of photos', 'Everyone you name, around you'),
            (82.0, 84.4, 'The background blurred', 'A busy room goes soft, you stay sharp'),
            (50.2, 52.8, 'Moving graphics', 'The like button, when you ask for it')], colors=96),
    }


def cold_open(edit):
    """The start: the raw recording begins with a pause and a retake; the edit opens on a moment from later, then a
    TV beep, then the real start."""
    length = 9.0
    g = Gif(length)
    first = edit.v1[0]
    g.panel([(edit.media(first['media']), 0.0, length)], 'L')
    g.panel([(edit.final, 2.5, length)], 'R')
    g.text('A cold open, then a TV beep', LX, 14, 26, 'white', 'm')
    g.chip('BEFORE', LX, 52, GREY, 'white', 68)
    g.text('your recording starts here', LX + 78, 54, 16, MUTED, 'p')
    g.chip('AFTER', RX, 52, ACCENT, 'black', 60)
    g.text("EditKaro's opening", RX + 70, 54, 16, MUTED, 'p')
    g.text('A pause and a false start', LX, PY + PH + 14, 16, 'white', 'p', (0, length))
    g.text('Your best moment from later first,', RX, PY + PH + 14, 16, 'white', 'p', (0, 6.4))
    g.text('then the TV beep, then your real start', RX, PY + PH + 14, 16, 'white', 'p', (6.4, length))
    g.text("Real output: the owner's raw recording and his finished video", LX, PY + PH + 40, 13, MUTED, 'p')
    g.make('cold-open')


def teaser(edit):
    """2.2.0: the opening as a teaser: his strongest lines in black and white, the TV beep, the real start in colour."""
    before, length = 3.6, 9.4                           # seconds of the opening shown before the beep, and of the GIF
    beep = edit.shift - edit.t['cold_open']['break']['duration']             # the timeline's start is where the beep ends
    first = edit.v1[0]
    g = Gif(length)
    g.panel([(edit.media(first['media']), 0.0, length)], 'L')
    g.panel([(edit.final, beep - before, length)], 'R')
    g.text('The opening, like a teaser', LX, 14, 26, 'white', 'm')
    g.chip('BEFORE', LX, 52, GREY, 'white', 68)
    g.text('your recording starts here', LX + 78, 54, 16, MUTED, 'p')
    g.chip('AFTER', RX, 52, ACCENT, 'black', 60)
    g.text("EditKaro's opening", RX + 70, 54, 16, MUTED, 'p')
    y, white = PY + PH + 14, 'white'
    g.text('An empty chair, then you sit down', LX, y, 16, white, 'p', (0, length))
    g.text('Your strongest lines, black and white', RX, y, 16, white, 'p', (0, before))
    g.text('the TV beep', RX, y, 16, white, 'p', (before, before + 1))
    g.text('then your real start, in colour', RX, y, 16, white, 'p', (before + 1, length))
    g.text("Real output: the owner's raw recording and his finished video", LX, PY + PH + 40, 13, MUTED, 'p')
    g.make('teaser')


CHROME = next((p for p in (r'C:\Program Files\Google\Chrome\Application\chrome.exe',
                            r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
                            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome',
                            '/usr/bin/chromium') if Path(p).exists()), None)


def page_shot(html, width, height):
    """A picture of a page, taken by Chrome (or Edge) with no window. html: a file, or the page's text. A copy of the
    page is photographed (its pictures found through <base>); pages made before 17 Dec 2026 had no link colour (dark
    blue on the dark page), so the copy gets today's."""
    from PIL import Image
    tmp = Path(tempfile.mkdtemp(prefix='editkaro-page-'))
    if isinstance(html, Path):
        s = html.read_text(encoding='utf-8').replace('<head>', f'<head><base href="{html.parent.as_uri()}/">', 1)
        if 'a { color: var(--accent); }' not in s:
            s = s.replace('</style>', 'a { color: var(--accent); }</style>', 1)
    else:
        s = html
    (tmp / 'page.html').write_text(s, encoding='utf-8')
    out = tmp / 'shot.png'
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--window-size={width},{height}',
                    f'--screenshot={out}', (tmp / 'page.html').as_uri()], capture_output=True, timeout=120)
    im = Image.open(out).convert('RGB')
    shutil.rmtree(tmp, ignore_errors=True)
    return im


def labelled(parts, name, width=860):
    """Stacks (title, line, picture) parts on the GIFs' dark background, a label above each picture."""
    from PIL import Image, ImageDraw, ImageFont
    big = ImageFont.truetype(str(FONTS / 'Montserrat-ExtraBold.ttf'), 24)
    small = ImageFont.truetype(str(FONTS / 'Poppins-ExtraBold.ttf'), 15)
    height = sum(76 + im.height + 14 for _, _, im in parts)
    canvas = Image.new('RGB', (width, height), '#0d1117')
    d, y = ImageDraw.Draw(canvas), 0
    for title, line, im in parts:
        d.text((12, y + 12), title, font=big, fill='white')
        d.text((12, y + 46), line, font=small, fill='#8b949e')
        canvas.paste(im, (0, y + 76))
        y += 76 + im.height + 14
    canvas.save(OUT / f'{name}.png', optimize=True)
    print(f'{name}.png: {canvas.width}x{canvas.height}')


def ramayana(tmp, seconds=6.0):
    """The real page of the made-up review's fact (Wikipedia's page of the Ramayana, CC BY-SA), as a moving clip. Goes online."""
    from fractions import Fraction
    from editkaro import capture, proofclip
    rec = capture.take('https://en.wikipedia.org/wiki/Ramayana', 'consists of nearly 24,000 shlokas', tmp / 'page', 1920, 1080)
    if rec.get('problem') or not rec.get('found'):
        sys.exit('proof: ' + '\n'.join(capture.told(rec)))
    return proofclip.make(rec, tmp / 'page', 1920, 1080, Fraction(30), seconds)


PROOF_CARD = {'id': 'PR1', 'type': 'proof', 'dur': 6.0, 'claim': 'the Ramayan has 24,000 verses',
              'proof': 'a page that gives the number of verses'}


def storyboards():
    """Two beats on both storyboard pages, drawn by today's code: a purple card of the owner's video and the clip that was
    found for it; a made-up review's green proof card (his video states no such fact) and the real page. With an example answer
    in each kind of box."""
    from PIL import Image
    from editkaro import firstboard, storyboard as sb
    src, tmp = ROOT / 'output' / PROJECT / 'storyboard', Path(tempfile.mkdtemp(prefix='editkaro-board-'))
    timeline = json.loads((ROOT / 'output' / PROJECT / 'timeline.json').read_text(encoding='utf-8'))
    clip, parts = ramayana(tmp), []
    say = 'The Ramayan has 24,000 verses, and I read every one of them.'
    for first in (True, False):
        pdir = tmp / ('first' if first else 'last')
        page, _, made, stills, _ = sb.page_paths(pdir, first)
        (page.parent / stills).mkdir(parents=True)
        (pdir / 'project.json').write_text('{}', encoding='utf-8')
        card = dict(PROOF_CARD, layout='full')
        (pdir / 'plan.json').write_text(json.dumps({'items': [{'id': 'P2', 'type': 'movie_clip'}, card]}), encoding='utf-8')
        beat = next(b for b in json.loads((src / made.name).read_text(encoding='utf-8'))['beats'] if 'P2' in b['ids'])
        shutil.copy(src / stills / f"B{beat['n']:03d}.jpg", page.parent / stills / 'B001.jpg')
        if first:
            firstboard.card_png(card, tmp / 'card.png')
            Image.open(tmp / 'card.png').convert('RGB').save(page.parent / stills / 'B002.jpg', quality=90)
            what = [f"Proof card PR1: you say \"{card['claim']}\". I will show {card['proof']}, with that line highlighted (full screen, 6.0 s)."]
        else:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '4.5', '-i', str(clip), '-frames:v', '1', '-q:v', '3',
                            str(page.parent / stills / 'B002.jpg')], check=True)
            what = ['The real page: Wikipedia (full screen).']
        beats = [dict(beat, n=1), {'n': 2, 't': 41.2, 'what': what, 'ids': ['PR1'], 'line': 'L14', 'script': [['L14', say]]}]
        sb.write_page(pdir, timeline, beats, page.parent, first)
        s = page.read_text(encoding='utf-8').replace('</style>', 'header, .bar, .all { display: none; } body { margin: 0; }</style>', 1)
        answers = {'say1': 'the last duel, blue and red sabers', 'src2': 'https://en.wikipedia.org/wiki/Ramayana'} if first else {}
        s = s.replace('</body>', f'<script>for (const [k, v] of Object.entries({json.dumps(answers)})) document.getElementById(k).value = v;'
                                 '</script></body>')
        page.write_text(s, encoding='utf-8')
        im = page_shot(page, 860, 900)
        ink = np.asarray(im.convert('L')).astype(int)                    # cut below the last card
        parts.append(im.crop((0, 0, 860, int(np.where(np.abs(ink - ink[-1, 0]).max(axis=1) > 6)[0][-1]) + 14)))
    labelled([('1. Before any search: the storyboard before B-roll',
               'Purple: a clip to find. Green: a fact to prove. Your feedback, or your own link, under any beat.', parts[0]),
              ('2. After the search: the final storyboard',
               'The clip found and the real page, in the same places, for your yes before DaVinci Resolve.', parts[1])], 'storyboard')
    shutil.rmtree(tmp, ignore_errors=True)


def critic(edit):
    """The critic's score and list, from the head of the final storyboard."""
    final = page_shot(edit.dir / 'storyboard' / 'storyboard.html', 860, 3200)
    labelled([('The critic looked before you',
               'Its score out of 10, and what it is not sure about, beat by beat, with a fix for each.',
               final.crop((0, 396, 860, 790)))], 'critic')


def proof():
    """EK-025: a fact of a made-up review: its green card on the storyboard before B-roll, then the real page as it plays
    in the video. No footage and no project needed; it goes online."""
    from editkaro import firstboard
    seconds, tmp = PROOF_CARD['dur'], Path(tempfile.mkdtemp(prefix='editkaro-proof-'))
    clip = ramayana(tmp, seconds)
    card = firstboard.card_png(PROOF_CARD, tmp / 'card.png')
    g = Gif(seconds)
    i = g.input(card, length=seconds, image=True)
    g.chains.append(f'[{i}:v]fps={FPS},scale={PW}:{PH}:flags=lanczos,setsar=1,format=yuv420p[L]')
    g.panel([(clip, 0.0, seconds)], 'R')
    g.text('Proof, from the real page', LX, 14, 26, 'white', 'm')
    g.chip('FIRST', LX, 52, GREY, 'white', 60)
    g.text('a green card on the storyboard', LX + 70, 54, 16, MUTED, 'p')
    g.chip('THEN', RX, 52, ACCENT, 'black', 54)
    g.text('the page itself, in your video', RX + 64, 54, 16, MUTED, 'p')
    g.text('You say: "The Ramayan has 24,000 verses"', LX, PY + PH + 14, 16, 'white', 'p')
    g.text('The line marked, the site and the date', RX, PY + PH + 14, 16, 'white', 'p')
    g.text("Real output, for a made-up review. The page: Wikipedia, CC BY-SA 4.0", LX, PY + PH + 40, 13, MUTED, 'p')
    g.make('proof')
    shutil.rmtree(tmp, ignore_errors=True)


HOW = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body { margin: 0; background: #0d1117; color: #e6edf3; font: 17px/1.35 'Segoe UI', system-ui, sans-serif; }
h1 { margin: 0; padding: 26px 32px 6px; font-size: 30px; } p.sub { margin: 0 32px 18px; color: #8b949e; font-size: 18px; }
.row { display: flex; align-items: center; padding: 10px 32px; gap: 10px; }
.n { width: 34px; color: #8b949e; font-weight: 700; font-size: 22px; }
.b { flex: 1; background: #161b22; border: 2px solid #30363d; border-radius: 14px; padding: 14px 16px; min-height: 92px; }
.b.yes { border-color: #FFD60A; background: #1f1d0f; } .b b { display: block; font-size: 20px; margin-bottom: 4px; }
.b.yes b { color: #FFD60A; } .b span { color: #9da7b1; } .a { color: #FFD60A; font-size: 26px; font-weight: 700; }
</style></head><body>
<h1>How it works: you say yes three times</h1>
<p class="sub">Nothing is searched before your yes to the storyboard, and nothing goes to DaVinci Resolve before your yes to the last one.</p>
<div class="row"><div class="n">1</div>
<div class="b"><b>🎥 Your recording</b><span>one long take, mistakes and all (or several parts)</span></div><div class="a">→</div>
<div class="b"><b>✂️ The clean cut</b><span>retakes, fumbles and dead air out; the last take stays</span></div><div class="a">→</div>
<div class="b"><b>👀 The reader</b><span>looks at you line by line: your jokes, your hands, your face</span></div><div class="a">→</div>
<div class="b yes"><b>✅ Your yes: the plan</b><span>a short plan you read in a minute</span></div></div>
<div class="row"><div class="n">2</div>
<div class="b yes"><b>✅ Your yes: the storyboard</b><span>every beat, purple cards where pictures will go; answer under any beat</span></div><div class="a">→</div>
<div class="b"><b>📚 The library first</b><span>the clips and moments it already knows</span></div><div class="a">→</div>
<div class="b"><b>🔎 The search</b><span>your links, official videos, fan edits, scene packs, GIFs</span></div><div class="a">→</div>
<div class="b"><b>🎬 B-roll</b><span>the right clip at the right line, as long as the words about it</span></div></div>
<div class="row"><div class="n">3</div>
<div class="b"><b>✨ The finishing touches</b><span>zooms, words, moving graphics, effects, sounds, music, the blur</span></div><div class="a">→</div>
<div class="b"><b>🧐 The critic</b><span>looks at every picture before you, fixes until 9.5 out of 10</span></div><div class="a">→</div>
<div class="b yes"><b>✅ Your yes: the final storyboard</b><span>the real clips in their places</span></div><div class="a">→</div>
<div class="b"><b>🎞️ DaVinci Resolve</b><span>one click builds the edit; you check it and export</span></div></div>
</body></html>"""


def how_it_works():
    im = page_shot(HOW, 1600, 560)
    im.save(OUT / 'how-it-works.png', optimize=True)
    print(f'how-it-works.png: {im.width}x{im.height}')


LIB_CSS = """
:root { --bg: #0d1117; --box: #161b22; --line: #30363d; --fg: #e6edf3; --muted: #9da7b1; --yellow: #FFD60A; --green: #3fb950; --bar: #338ced; }
* { box-sizing: border-box; } body { margin: 0; background: var(--bg); color: var(--fg); font: 17px/1.4 'Segoe UI', system-ui, sans-serif; }
.page { max-width: 1180px; margin: auto; text-wrap: pretty; padding: 26px 30px 34px; } h1 { font-size: 30px; margin: 0 0 6px; } h2 { font-size: 22px; margin: 38px 0 4px; }
.page > p { color: var(--muted); margin: 0 0 14px; max-width: 900px; } b { color: var(--fg); }
.fig { background: var(--box); border: 1px solid var(--line); border-radius: 14px; padding: 18px; }
.row { display: flex; gap: 10px; align-items: stretch; } .b { flex: 1; border: 2px solid var(--line); border-radius: 12px; padding: 11px 14px; background: var(--bg); }
.b b { display: block; font-size: 18px; } .b span { color: var(--muted); font-size: 15.5px; } .b.you { border-color: var(--yellow); } .b.you b { color: var(--yellow); }
.b.ok { border-color: var(--green); } .b.ok b { color: var(--green); } .b.none { border-style: dashed; }
.a { display: flex; align-items: center; justify-content: center; color: var(--yellow); font-weight: 700; font-size: 24px; } .down { padding: 5px 0; font-size: 17px; gap: 8px; }
.down small, .tag { color: var(--muted); font-size: 15px; font-weight: 600; } .two { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.two h3 { margin: 0 0 8px; font-size: 17px; } .steps { margin: 0; padding: 0; list-style: none; counter-reset: s; }
.steps li { counter-increment: s; padding: 7px 0 7px 38px; position: relative; border-top: 1px solid var(--line); } .steps li:first-child { border: 0; }
.steps li::before { content: counter(s); position: absolute; left: 0; top: 7px; width: 25px; height: 25px; border-radius: 50%; background: var(--line); text-align: center; line-height: 25px; font-size: 14px; font-weight: 700; }
.steps span { color: var(--muted); font-size: 15.5px; } .shelf { display: grid; grid-template-columns: repeat(4, 1fr); gap: 34px; }
.shelf h3 { margin: 0 0 8px; font-size: 14px; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); }
.shelf div div { border: 1px solid var(--line); border-radius: 9px; padding: 7px 11px; margin-bottom: 7px; background: var(--bg); position: relative; }
.shelf small { color: var(--muted); display: block; font-size: 14px; } .shelf .on { border: 2px solid var(--yellow); }
.shelf .on.next::after { content: "\\2192"; color: var(--yellow); font-size: 24px; font-weight: 700; position: absolute; right: -31px; top: 50%; transform: translateY(-50%); }
table { border-collapse: collapse; width: 100%; } td, th { text-align: left; padding: 8px 12px 8px 0; border-top: 1px solid var(--line); vertical-align: top; }
tr:first-child th, tr:first-child td { border-top: 0; } th { color: var(--muted); font-weight: 600; font-size: 15px; }
.tiles { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; } .tiles div { background: var(--box); border: 1px solid var(--line); border-radius: 12px; padding: 12px 16px; }
.tiles b { display: block; font-size: 30px; } .tiles span { color: var(--muted); font-size: 15.5px; }
.bars { display: grid; grid-template-columns: 215px 1fr; row-gap: 9px; column-gap: 12px; align-items: center; } .bars i { display: block; height: 18px; background: var(--bar); border-radius: 0 4px 4px 0; min-width: 3px; }
.bars .v { display: flex; align-items: center; gap: 9px; } .bars small { color: var(--muted); font-size: 15px; white-space: nowrap; }
"""


def lib_shelves(cols):
    """Four shelves (type, franchise, title, character); a "*" in front of a name: the way to this place."""
    names = ('Type', 'Franchise', 'Title', 'Who')
    out = []
    for k, (name, rows) in enumerate(zip(names, cols)):
        out.append(f'<div><h3>{name}</h3>' + ''.join(
            f'<div class="{"on" + (" next" if k < 3 else "") if n.startswith("*") else ""}">{n.lstrip("*")}<small>{w}</small></div>' for n, w in rows) + '</div>')
    return '<div class="fig shelf">' + ''.join(out) + '</div>'


def lib_flow(line, shelf):
    """What happens for one line of his: the library first, the internet only when it must, and everything found goes back in."""
    return f"""<div class="fig">
<div class="row"><div class="b you"><b>You say a line</b><span>{line}</span></div></div>
<div class="a down">↓</div>
<div class="row"><div class="b"><b>📚 1. The library is asked first</b><span>on the right shelf: {shelf}</span></div></div>
<div class="two"><div>
<div class="a down">↓ <small>it has a good clip of that</small></div>
<div class="b"><b>No internet search</b><span>Its best 2 or 3 moments go to the judge. Only one quick question: did the studio put out something newer?
Asked every 7 days for a new film, every 30 for an older one.</span></div></div>
<div><div class="a down">↓ <small>it has nothing, or only a poor copy</small></div>
<div class="b"><b>🔎 The internet search</b><span>your own links → official videos → fan edits and scene packs → GIFs. It stops at the first clear match.</span></div></div></div>
<div class="a down">↓ <small>both ways end here</small></div>
<div class="row"><div class="b"><b>👀 2. The judge looks</b><span>a helper looks at the pictures: is it really that person, that scene, that film?</span></div><div class="a">→</div>
<div class="b ok"><b>🎬 3. In your video</b><span>at your line, as long as your words about it</span></div><div class="a">→</div>
<div class="b"><b>💾 4. Back into the library</b><span>who is in it, what happens, at which second. The next video finds it at once.</span></div></div>
<div class="row" style="margin-top:12px"><div class="b none"><span><b style="display:inline;font-size:16px">Nothing fits?</b> It never guesses: you get a purple card and are asked for it.</span></div></div>
</div>"""


LIB_WINS = """<div class="fig two"><div><h3>First: does it show what you say?</h3><ul class="steps">
<li>The right person <span>(another version of them does not count: a game's Hanuman is not the film's)</span></li>
<li>The right film</li><li>The right scene, long enough for your words</li></ul></div>
<div><h3>Two clips show the same? Then this order:</h3><ul class="steps">
<li>The official video <span>(the studio's own upload, clear)</span></li><li>A clear fan edit or scene pack</li>
<li>A poor copy, last <span>(filmed in a cinema, soft, somebody's sticker on it)</span></li></ul></div></div>"""


def library_map():
    """docs/media/library-map.png: how the B-roll library works (docs/library.md)."""
    body = ('<div class="page"><h1>How the B-roll library works</h1><p>Every clip that was ever found stays, with a note of what is in it. '
            'So a new video asks the library first, and the internet only for what is missing.</p>'
            + lib_flow('"Hanuman leaps across the sea"', 'Ramayana &gt; Ramayan (1987) &gt; Hanuman')
            + '<h2>The shelves</h2>' + lib_shelves([
                [('*Movies and shows', ''), ('Anime', ''), ('Games', ''), ('Not sorted yet', 'still looked at, every time')],
                [('*World of Ramayana', ''), ('Another franchise', 'a film can stand in two')],
                [('*Ramayan (1987)', ''), ('Ramayana (2026)', '')],
                [('*Hanuman', 'his moments, official ones first'), ('Ram', ''), ('Sita', '')]])
            + '<h2>Which clip wins</h2>' + LIB_WINS + '</div>')
    im = page_shot(f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{LIB_CSS}</style></head><body>{body}</body></html>', 1240, 1372)
    im.save(OUT / 'library-map.png', optimize=True)
    print(f'library-map.png: {im.width}x{im.height}')


def documentary(project='atharah-din', shots=((79.6, 82.6), (87.9, 92.7), (96.2, 99.6))):
    """A voice alone becomes a documentary: its sound as a line on the left, the edit on the right."""
    d = Path(os.environ.get('EDITKARO_OUTPUT') or ROOT / 'output') / project
    video, length = d / 'preview.mp4', sum(b - a for a, b in shots)
    g = Gif(length)
    g.panel([(video, a, b - a) for a, b in shots], 'R')
    x = np.concatenate([audio(video, a, b - a) for a, b in shots])
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (PW, PH), (22, 27, 34))            # the voice as bars, and a line that runs through it
    loud = np.array([np.sqrt(np.mean(c ** 2)) for c in np.array_split(x, PW // 6)])
    for k, v in enumerate(loud / (loud.max() + 1e-6)):
        h = max(3, int(v * PH * 0.40))
        ImageDraw.Draw(im).rounded_rectangle((6 * k + 1, PH // 2 - h, 6 * k + 4, PH // 2 + h), 2, fill=(255, 214, 10))
    im.save(g.tmp / 'voice.png')
    i = g.input(g.tmp / 'voice.png', length=length, image=True)
    g.chains += [f'[{i}:v]fps={FPS},setsar=1,format=yuv420p[wave]', f'color=c=white:s=3x{PH}:r={FPS}:d={length:.3f}[line]',
                 f"[wave][line]overlay=x='t/{length:.3f}*{PW}':y=0:shortest=1[L]"]
    g.text('A documentary from a voice alone', LX, 14, 26)
    g.chip('BEFORE', LX, 52, GREY, 'white', 68)
    g.text('only a voice', LX + 78, 54, 16, MUTED, 'p')
    g.chip('AFTER', RX, 52, ACCENT, 'black', 60)
    g.text("EditKaro's edit", RX + 70, 54, 16, MUTED, 'p')
    g.text('Old paintings from museums, and a map that shows the place as it is named', LX, PY + PH + 14, 16, 'white', 'p')
    g.text('Pictures: Razmnama, 1598; Bhagavad Gita, 19th century (public domain). Map: Natural Earth', LX, PY + PH + 40, 13, MUTED, 'p')
    g.make('documentary')


MUMMY = [{'name': 'Mummy', 'text': 'Kahan hai tu?', 'emoji': '👩'}, {'name': 'Mummy', 'text': 'Peeche police kyun hai?', 'emoji': '👩'}]
DRAWN = (('report', 'Blood group: Chai positive', {}), ('news', 'Bike wale ne kuch nahi kiya tha', {'ticker': 'Police: humne kuch nahi dekha'}),
         ('rating', 'Driver rating: 3 star', {'stars': 3, 'name': 'Aapka driver', 'sub': 'Trip poori hui, gaadi nahi', 'say': '"Bhai, seat belt kahan thi?"'}),
         ('choice', 'Police aa gayi. Ab?', {'options': ['Maafi maango', 'Paise do', 'Bhaag jao'], 'pick': 2}), ('phone', 'Kahan hai tu?', {'messages': MUMMY}), ('line', 'Signal: green. Dimaag: biryani.', {}),
         ('bill', '3 maut', {'head': 'BAG KA BILL', 'rows': [['Bag', '1'], ['Giraftaari', '1'], ['Ghar', 'gaya']], 'sum': ['TOTAL', '3 maut']}), ('mission', 'Mission passed', {'sub': 'Izzat -100'}),
         ('search', 'bina license car kaise chalaye', {'list': ['bina license car kaise chalaye jaldi', 'police se kaise bache', 'vakeel near me'], 'pick': 2}),
         ('error', 'License: nahi hai', {'sub': 'Phir bhi chalana hai?', 'buttons': ['Nahi', 'Haan']}), ('trophy', 'Sabse lamba raasta', {'emoji': '🗺️'}), ('dry', 'Kanoon se upar', {}))


def drawn_jokes(project='stream-gta5-ep4-10-15min', fps=15, dur=3.4, cols=2, rows=3):
    """Twelve written jokes as the things they talk about (jokes.py), two pages of six, each over a still of a game."""
    import cv2

    from editkaro import jokes
    video = Path(os.environ.get('EDITKARO_OUTPUT') or ROOT / 'output') / project / 'clean.mp4'
    tw, th, gap, W, H, n = 397, 223, 6, 1280, 720, int(dur * fps)
    w, h, per = cols * tw + (cols - 1) * gap, rows * th + (rows - 1) * gap, cols * rows
    todo = [jokes.job_of({'id': f'{k:02d}', 'kind': 'joke', 'design': d, 'text': text, 'data': data, 's': dur, 'size': None if d in ('news', 'mission', 'choice') else 'large'},
                         (0.5, 0.84) if d in ('dry', 'news') else (0.39, 0.47)) for k, (d, text, data) in enumerate(DRAWN)]
    cap, pages = cv2.VideoCapture(str(video)), np.full((n * len(DRAWN) // per, h, w, 3), (13, 17, 23), np.uint8)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        got = jokes.draw(todo, tmp, W, H, fps)
        for k, j in enumerate(todo):
            cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * (70 + 31 * k))
            still = cv2.cvtColor(cv2.resize(cap.read()[1], (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
            x, y, f0 = k % per % cols * (tw + gap), k % per // cols * (th + gap), k // per * n
            for f, page in enumerate(jokes.over((still for _ in range(n)), got[j['id']], W, H)):
                pages[f0 + f, y:y + th, x:x + tw] = cv2.resize(page, (tw, th), interpolation=cv2.INTER_AREA)
    out = OUT / 'drawn-jokes.gif'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(fps), '-i', '-', '-filter_complex',
                          'split[a][b];[a]palettegen=max_colors=192:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle', '-loop', '0', str(out)], stdin=subprocess.PIPE)
    p.communicate(pages.tobytes())
    print(f'{out.name}: {out.stat().st_size / 1e6:.1f} MB, {w}x{h}')


FUN = [('U2', 'He says "badhiya hai" and flies over the car', 'The picture freezes in grey, with a sound'), ('U22', 'A cat nobody would have noticed', 'The picture stops and moves in on it: it comes back later'),
       ('U33', 'On a bike, over a police car', 'He hangs in the air as long as the joke needs')]


def fun(project='stream-gta5-ep4-10-15min-2'):
    """The stream on the left, the finished video of it on the right, at three drawn jokes (EK-041, EK-043; no meme clips of other people here)."""
    folder = Path(os.environ.get('EDITKARO_OUTPUT') or ROOT / 'output') / project
    t = json.loads((folder / 'timeline.json').read_text(encoding='utf-8'))
    fps = 60
    long = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(folder / 'preview.mp4')], capture_output=True, text=True).stdout)
    before = long - (t['frames'] + sum(s['len_f'] for s in t['stops'])) / fps                                  # (the teaser and the beep)
    things = {x['id']: x for x in t['stops'] + [{**c, 'f': c['rec_f']} for c in t['tracks']['V6']]}
    shots = []
    for name, title, caption in FUN:
        x = things[name]
        piece = next(p for p in t['tracks']['V1'] if p['rec_f'] <= x['f'] <= p['rec_f'] + p['len_f'])
        lead, length = 1.2, x['len_f'] / fps + 1.5
        shots.append((t['media'][piece['media']]['path'], piece['src_in'] + (x['f'] - piece['rec_f']) / fps - lead,
                      before + (x['f'] + sum(s['len_f'] for s in t['stops'] if s['f'] < x['f'])) / fps - lead, length, title, caption))
    g = Gif(sum(s[3] for s in shots))
    g.panel([(path, a, n) for path, a, _, n, _, _ in shots], 'L')
    g.panel([(folder / 'preview.mp4', b, n) for _, _, b, n, _, _ in shots], 'R')
    g.chip('BEFORE', LX, 52, GREY, 'white', 68)
    g.text('the live stream', LX + 78, 54, 16, MUTED, 'p')
    g.chip('AFTER', RX, 52, ACCENT, 'black', 60)
    g.text('the finished video, on autopilot', RX + 70, 54, 16, MUTED, 'p')
    at = 0.0
    for *_, n, title, caption in shots:
        g.text(title, LX, 14, 24, 'white', 'm', (at, at + n))
        g.text(caption, LX, PY + PH + 14, 16, 'white', 'p', (at, at + n))
        at += n
    g.text("Real output: the owner's stream and the video EditKaro made of it", LX, PY + PH + 40, 13, MUTED, 'p')
    g.make('fun', colors=112)


SHOT = '''import {pathToFileURL} from 'url'; const [,,pup,exe,url,out,project,card,note]=process.argv; const P=(await import(pathToFileURL(pup))).default;
const b=await P.launch({executablePath:exe,headless:true,args:['--mute-audio','--autoplay-policy=no-user-gesture-required'],defaultViewport:{width:1400,height:772}});
const p=await b.newPage(); const W=ms=>new Promise(r=>setTimeout(r,ms)); await p.goto(url+'#'+project,{waitUntil:'load'});
await p.evaluate(()=>{document.querySelector('nav')?.remove(); dispatchEvent(new Event('resize'))});
await p.evaluate(n=>act.querySelector('.card[data-n="'+n+'"]').scrollIntoView({block:'start',behavior:'instant'}),card); await W(600);
await p.click('.card[data-n="'+card+'"] .pic'); await p.waitForFunction(()=>{const v=act.querySelector('video'); return v.currentTime>+act.querySelector('.card.on')?.dataset.t+1.2},{polling:50}); await p.evaluate(()=>act.querySelector('video').pause());
await p.click('.card[data-n="'+card+'"] textarea'); await p.keyboard.type(note); await p.evaluate(()=>document.activeElement.blur()); await W(400);
await p.screenshot({path:out,type:'jpeg',quality:84}); await b.close();'''


def watch_page(project='stream-gta5-ep4-10-15min-2', card='26', note='Hold the report one second longer'):
    """The page an autopilot video ends on (EK-044): the storyboard's cards, the video beside them, a note, one button. The file is opened, nothing is saved."""
    sys.path.insert(0, str(ROOT))
    from editkaro import capture, watchpage
    eng, why = capture.engine()
    if not eng:
        raise SystemExit(why)
    out = OUT / 'watch-page.jpg'
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'shot.mjs').write_text(SHOT, encoding='utf-8')
        subprocess.run([eng['node'], str(Path(tmp) / 'shot.mjs'), eng['puppeteer'], eng['browser'], watchpage.write_file().resolve().as_uri(), str(out), project, card, note], check=True)
    print(f'{out.name}: {out.stat().st_size / 1e3:.0f} KB')


def main():
    names, project = sys.argv[1:], PROJECT
    if names[:1] == ['--project']:
        project, names = names[1], names[2:]
    if names == ['proof']:                               # (needs no project)
        return proof()
    if names == ['drawn-jokes']:
        return drawn_jokes()
    if names == ['fun']:
        return fun()
    if names == ['watch-page']:
        return watch_page()
    if names == ['documentary']:
        return documentary()
    if names == ['library-map']:                         # (nor does this one)
        return library_map()
    if names == ['storyboard']:                          # (only its pages, not the finished video)
        return storyboards()
    edit = Edit(project)
    print(f'the finished video runs {edit.shift} s ahead of the timeline')
    todo = demos(edit)
    todo.update({'teaser': lambda: teaser(edit), 'film-review': lambda: before_after(edit, 'film-review', [
        (406.3, 416.6, 'Every name gets its film', 'Full screen while you talk about it; back to you for your opinion')])})
    todo.update({'storyboard': storyboards, 'critic': lambda: critic(edit), 'how-it-works': how_it_works, 'proof': proof})
    for name in names or [n for n in todo if n not in ('teaser', 'film-review', 'proof', 'storyboard')]:
        todo[name]()


if __name__ == '__main__':
    main()
