"""Gaming videos (EK-028): what happens in the game, second by second, for the cut (`gamecut.py`) and the views
(`gaming.py`).

    python run.py takes <project>        runs it by itself for a gaming video (game/scan.json and game/face.json, kept until
                                         the recording or the webcam's place changes)

Four times a second a small picture of the game (your webcam left out) says how much it moves and how dark it is; every
2 s a bigger one is asked what it shows (menu, map, loading screen, cutscene, driving, fighting ...) and its text is
read (WASTED, "Be Right Back", the lines a game character says); the sound says how loud the game is and where shots,
explosions and crashes are. Your face and hands are looked at 8 times a second inside the webcam (the models of
gestures.py: a face about 110 pixels wide, enlarged twice, is read well: docs/research.md). Everything is a measurement:
what is cut or kept is decided in gamecut.py, what counts as a reaction in gaming.py.

It runs in a process of its own: the models leave the card's memory afterwards, and (25 Dec 2026) the picture model
stopped with a crash when it was used again after the sound model in one process, so the order here is pictures, sound, face.

The words that end a try (FAIL_WORDS) and the way a fail screen is told from a line of small text are copied from
ClipKaro's clipper/gameover.py (same owner).
"""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import card as hw
from .common import ROOT, die, load_json, project_dir, save_json

SCAN_V = 2
FPS = 4.0                         # small pictures a second
LOOK_S = 2.0                      # a bigger look (what it shows, its text) this often
W, H = 960, 540                   # the pictures are read this big (the game's subtitles are still readable)
SW, SH = 192, 108                 # the movement is measured on pictures this big
FACE_FPS, FACE_PX = 8.0, 640      # his face: this often, the webcam's picture made this big
SECONDS_PER_MIN = 20              # about this long per minute of recording (said before it starts)

# what the game shows; a kind scores its best description
SHOWS = {
    'menu': ['a video game pause menu with a list of options', 'a video game inventory screen', 'a settings menu of a video game',
             'a character customization or shop menu of a video game'],
    'map': ['a full screen map in a video game', 'a video game world map with icons and roads'],
    'loading': ['a loading screen of a video game', 'a black screen'],
    'break': ['a stream starting soon screen', 'a be right back screen of a live stream'],
    'cutscene': ['a cinematic cutscene of a video game with subtitles', 'a close-up of a video game character talking'],
    'travel': ['driving a car in a video game', 'riding a vehicle on a road in a video game', 'a boat on the water in a video game',
               'walking through a landscape in a video game'],
    'fight': ['a gunfight in a video game', 'a video game character aiming a weapon', 'an explosion in a video game',
              'a fight between video game characters'],
}
# YAMNet's classes (yamnet_class_map.csv, checked 25 Dec 2026)
SOUNDS = {'shots': [421, 422, 423], 'explosion': [420, 424, 430], 'crash': [306, 307, 435, 437, 463, 464],
          'scream': [6, 9, 11], 'music': [132]}
SOUND_ON = {'shots': 0.30, 'explosion': 0.35, 'crash': 0.35, 'scream': 0.40}

FAIL_WORDS = re.compile(r'\b(mission failed|failed|wasted|busted|game over|you died|you are dead|defeated|defeat|'
                        r'eliminated|knocked out|you lose|you lost|dead)\b')
BREAK_WORDS = re.compile(r'\b(be right back|brb|starting soon|stream will start|stream starting|short break|intermission|'
                         r'back soon|stream (?:has )?ended|stream ending|stream is over|no video|no signal|thanks for watching)\b')
FAIL_BOX = (0.15, 0.15, 0.85, 0.80)   # a fail screen's title is in this part of the picture ...
BIG = 0.05                        # ... and at least this share of the picture's height (a line of small text isn't one)
SUB_BOX = (0.15, 0.72, 0.85, 0.99)    # where a game writes what its characters say
SUB_WORDS = 3                     # ... at least this many words; a shorter one ("Sita?") only exactly where the longer ones are


def plain(text):
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z ]', ' ', str(text or '').lower())).strip()


def read_screen(img, reader=None):
    """What is written on one picture of the game: {'fail': title, 'break': True, 'sub': [the lines], 'at': [their boxes],
    'few': [[line, box]] of one or two words (`short_lines` says which are lines too), 'n': words in all}."""
    if reader is None:
        from .vision import read_lines as reader
    out, sub, n = {}, [], 0
    for text, (x0, y0, x1, y1) in reader(img):
        p = plain(text)
        if not p:
            continue
        n += len(p.split())
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        m = FAIL_WORDS.search(p)
        if m and y1 - y0 >= BIG and FAIL_BOX[0] < cx < FAIL_BOX[2] and FAIL_BOX[1] < cy < FAIL_BOX[3] and len(p.split()) <= 4:
            out['fail'] = m.group(1)
        if BREAK_WORDS.search(p) and y1 - y0 >= BIG:
            out['break'] = True
        if SUB_BOX[0] < cx < SUB_BOX[2] and SUB_BOX[1] < cy < SUB_BOX[3] and 0.25 < cx < 0.75:
            sub.append((round(cy, 2), cx, text.strip(), (x0, y0, x1, y1)))
    lines = []                                          # (pieces of text on one row are one line)
    for cy, _, t, box in sorted(sub):
        if lines and cy - lines[-1][0] <= 0.02:
            lines[-1][1].append(t)
            lines[-1][2].append(box)
        else:
            lines.append([cy, [t], [box]])
    lines = [(' '.join(ts)[:160], [round(f(b[k] for b in bs), 3) for k, f in enumerate((min, min, max, max))]) for _, ts, bs in lines]
    if any(len(plain(ln).split()) >= SUB_WORDS for ln, _ in lines):
        lines = [x for x in lines if len(plain(x[0])) >= 3]
        out['sub'], out['at'] = [ln for ln, _ in lines], [b for _, b in lines]
    elif lines:
        out['few'] = [[ln, b] for ln, b in lines if len(plain(ln)) >= 2]
    if n:
        out['n'] = n
    return out


def short_lines(texts, others=()):
    """A line of one or two words ("Sita?", "Not poison.") is something the game's characters say when it stands exactly where, and
    as big as, this game writes its longer lines (seen in `texts` or `others`); any other short text is one of the game's own
    signs. Moves such lines from 'few' to 'sub' and returns texts."""
    ref = [b for x in (*texts, *others) for ln, b in zip(x.get('sub') or [], x.get('at') or []) if len(plain(ln).split()) >= SUB_WORDS]

    def like(b, r):
        return abs((b[1] + b[3]) - (r[1] + r[3])) <= 0.03 and 0.65 <= (b[3] - b[1]) / max(1e-3, r[3] - r[1]) <= 1.5 \
            and (abs((b[0] + b[2]) - (r[0] + r[2])) <= 0.05 or abs(b[0] - r[0]) <= 0.01)
    for x in texts:
        got = [(ln, b) for ln, b in x.pop('few', None) or [] if sum(1 for r in ref if like(b, r)) >= 3]
        if got and not x.get('sub'):
            x['sub'], x['at'] = [ln for ln, _ in got], [b for _, b in got]
    return texts


def key_of(pj, cam):
    srcs = [[s['path'], s.get('size'), round(float(s.get('in') or 0.0), 2), round(float(s['duration']), 2)]
            for s in pj['sources']]
    return [SCAN_V, FPS, LOOK_S, srcs, cam or None]


def pictures(src, a, dur, fps=FPS, w=W, h=H):
    """(seconds from a, BGR picture w x h) of a file, fps a second, decoded on the card where it can be."""
    read, vf = hw.sampled('recording', src, fps, w, h)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', *read, '-ss', f'{a:.3f}', '-t', f'{dur:.3f}', '-i', str(src), '-an',
                          '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size, n = w * h * 3, 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield n / fps, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            n += 1
    finally:
        p.stdout.close()
        p.wait()


def mask_of(cam, W0, H0, w=SW, h=SH):
    """True where the game is (the webcam, and a little around it, left out)."""
    m = np.ones((h, w), bool)
    if cam:
        kx, ky = w / W0, h / H0
        m[max(0, int(cam['y'] * ky) - 2):int((cam['y'] + cam['h']) * ky) + 3,
          max(0, int(cam['x'] * kx) - 2):int((cam['x'] + cam['w']) * kx) + 3] = False
    return m


def inner_of(cam, W0, H0, w=SW, h=SH):
    """The middle of the webcam as a slice of the small picture (its ring moves by itself on some streams)."""
    kx, ky = w / W0, h / H0
    return (slice(int((cam['y'] + 0.2 * cam['h']) * ky), int((cam['y'] + 0.8 * cam['h']) * ky) + 1),
            slice(int((cam['x'] + 0.2 * cam['w']) * kx), int((cam['x'] + 0.8 * cam['w']) * kx) + 1))


def scan(pdir, quiet=False):
    """game/scan.json of a gaming video: {'t0', 'fps', 'change': [...], 'dark': [...], 'loud': [...] (dB, 4 a second),
    'shows': [[t, {kind: share}, {what is written}]], 'sounds': [[a, b, kind, score]]}, all in recording seconds."""
    import cv2
    from . import gamecam, vision
    pdir = Path(pdir)
    pj = load_json(pdir / 'project.json', {}) or {}
    cam = gamecam.webcam(pj)
    path = pdir / 'game' / 'scan.json'
    key = key_of(pj, cam)
    total = float(pj['duration'])
    if not quiet:
        print(f'-> looking at the game: {total / 60:.0f} min of recording (about {max(1, round(total / 60 * SECONDS_PER_MIN / 60))} '
              'min) ...', flush=True)
    t0 = time.time()
    n_all = int(np.ceil(total * FPS)) + 1
    change, dark, shows = np.zeros(n_all, np.float32), np.full(n_all, 255.0, np.float32), []
    his = np.zeros(n_all, np.float32) if cam else None
    wait, every = [], int(round(LOOK_S * FPS))

    def ask():
        if not wait:
            return
        got = vision.scores(vision.image_prints([img for _, img in wait]), SHOWS)
        texts = [read_screen(img) for _, img in wait]
        for k, (t, _) in enumerate(wait):
            shows.append([round(t, 2), {n: v for n, v in (got[k] if got else {}).items() if v >= 0.05}, texts[k]])
        wait.clear()
    for s in pj['sources']:
        m = mask_of(cam, int(s['width']), int(s['height']))
        inside = inner_of(cam, int(s['width']), int(s['height'])) if cam else None
        last, off = None, float(s['offset'])
        for t, img in pictures(s['path'], float(s.get('in') or 0.0), float(s['duration'])):
            g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (SW, SH), interpolation=cv2.INTER_AREA).astype(np.float32)
            i = int(round((off + t) * FPS))
            if i < n_all:
                dark[i] = float(g[m].mean())
                if last is not None:
                    d = np.abs(g - last)
                    change[i] = float(d[m].mean())
                    if cam:
                        his[i] = float(d[inside].mean())
            last = g
            if int(round(t * FPS)) % every == every // 2:
                k = W / float(s['width'])
                box = {n: int(cam[n] * k) for n in ('x', 'y', 'w', 'h')} if cam else None
                wait.append((off + t, gamecam.without(img, box)))
                if len(wait) >= 16:
                    ask()
    ask()
    short_lines([x for _, _, x in shows])
    out = {'v': SCAN_V, 'key': key, 'fps': FPS, 'duration': total,
           'change': [round(float(v), 2) for v in change], 'dark': [round(float(v), 1) for v in dark],
           'cam': [round(float(v), 2) for v in his] if cam else None,
           'loud': loudness(pdir / 'audio16k.wav', n_all), 'shows': shows, 'sounds': bursts(pdir / 'audio16k.wav')}
    out['seconds'] = round(time.time() - t0, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    save_json(path, out)
    if not quiet:
        print(f"   done ({out['seconds']:.0f} s)")
    return out


def loudness(wav, n):
    """The sound's level (dB) every 1/FPS s."""
    try:
        import soundfile as sf
        x, sr = sf.read(str(wav), dtype='float32')
    except Exception:
        return [-90.0] * n
    step = int(sr / FPS)
    k = min(n, len(x) // step)
    r = np.sqrt((x[:k * step].reshape(k, step) ** 2).mean(1) + 1e-12)
    db = np.full(n, -90.0)
    db[:k] = np.maximum(-90.0, 20 * np.log10(r + 1e-9))
    return [round(float(v), 1) for v in db]


def bursts(wav):
    """Shots, explosions, crashes and screams: [[a, b, kind, score]]."""
    from . import sound
    try:
        times, sc = sound.class_scores(wav, SOUNDS)
    except Exception:
        return []
    if times is None:
        return []
    out = []
    for kind, on in SOUND_ON.items():
        out += [[a, b, kind, s] for a, b, s in sound.spans(times, sc[kind], on, 0.0)]
    return [[float(v) if isinstance(v, (int, float, np.floating)) else v for v in r] for r in sorted(out, key=lambda r: r[0])]


# ---------------------------------------------------------------- his face

def face_pictures(s, cam, fps=FACE_FPS):
    """(second of the part, the webcam's picture FACE_PX wide) of one part of the recording."""
    h = int(round(FACE_PX * cam['h'] / cam['w'] / 2)) * 2
    read, vf = hw.sampled('recording', s['path'], fps, FACE_PX, h)
    vf = vf.replace('scale=', f"crop={cam['w']}:{cam['h']}:{cam['x']}:{cam['y']},scale=", 1)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', *read, '-ss', f"{float(s.get('in') or 0.0):.3f}", '-t', f"{float(s['duration']):.3f}",
                          '-i', str(s['path']), '-an', '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size, n = FACE_PX * h * 3, 0
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield n / fps, np.frombuffer(buf, np.uint8).reshape(h, FACE_PX, 3)
            n += 1
    finally:
        p.stdout.close()
        p.wait()


def to_picture(sample, cam, W0, H0):
    """A look at the webcam (shares of the webcam) as shares of the whole picture."""
    def at(x, y):
        return [round((cam['x'] + x * cam['w']) / W0, 5), round((cam['y'] + y * cam['h']) / H0, 5)]
    out = dict(sample)
    if sample.get('face'):
        x, y, w, h = sample['face']
        out['face'] = at(x, y) + [round(w * cam['w'] / W0, 5), round(h * cam['h'] / H0, 5)]
    out['hands'] = [[at(x, y) for x, y in hand] for hand in sample.get('hands') or []]
    return out


def faces(pdir, quiet=False):
    """game/face.json: {'fps', 'samples': [{'t' recording second, 'f' file second, 'face', 'ex', 'hands'}]} of the whole
    recording, or None without a webcam or the models."""
    from . import gamecam, gestures
    pdir = Path(pdir)
    pj = load_json(pdir / 'project.json', {}) or {}
    cam = gamecam.webcam(pj)
    if not cam or [gestures._session(k) for k in ('palm', 'hand', 'expressions')] == [None] * 3:
        return None
    t0, out, done = time.time(), [], []
    for s in pj['sources']:
        W0, H0 = int(s['width']), int(s['height'])

        def one(x, s=s, W0=W0, H0=H0, part=len(done)):
            t, img = x
            got = to_picture(gestures.look(img), cam, W0, H0)
            return {**got, 'part': part, 't': round(float(s['offset']) + t, 3), 'f': round(float(s.get('in') or 0.0) + t, 3)}
        out += list(hw.together(one, face_pictures(s, cam)))
        done.append(s)
    doc = {'v': SCAN_V, 'key': key_of(pj, cam), 'fps': FACE_FPS, 'samples': out, 'seconds': round(time.time() - t0, 1)}
    save_json(pdir / 'game' / 'face.json', doc)
    if not quiet:
        print(f"   your face looked at {FACE_FPS:.0f} times a second ({doc['seconds']:.0f} s)")
    return doc


def fresh(pdir, name):
    """game/<name> when it is about this recording and this webcam, else None."""
    from . import gamecam
    pj = load_json(Path(pdir) / 'project.json', {}) or {}
    doc = load_json(Path(pdir) / 'game' / name, None)
    return doc if doc and pj.get('sources') and doc.get('key') == key_of(pj, gamecam.webcam(pj)) else None


def ensure(pdir, quiet=False):
    """game/scan.json, made first when it isn't there (in a process of its own); None when the game can't be looked at."""
    from . import gamecam
    pdir = Path(pdir)

    def missing():
        return not fresh(pdir, 'scan.json') or (gamecam.webcam(pdir) and not fresh(pdir, 'face.json'))
    if missing():
        r = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'editkaro.gamescan', str(pdir), *(['--quiet'] if quiet else [])],
                           cwd=str(ROOT), stderr=subprocess.DEVNULL)
        if r.returncode != 0 and not fresh(pdir, 'scan.json'):
            print('   ! the game could not be looked at (python run.py takes again tries once more)', flush=True)
    return fresh(pdir, 'scan.json')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--again', action='store_true', help='look at everything again')
    ap.add_argument('--quiet', action='store_true', help=argparse.SUPPRESS)
    a = ap.parse_args()
    pdir = project_dir(a.project)
    from . import gamecam
    if not gamecam.game(pdir):
        die('this is not a gaming video (python run.py gamecam <project>)')
    if a.again or not fresh(pdir, 'scan.json'):
        scan(pdir, a.quiet)
    if gamecam.webcam(pdir) and (a.again or not fresh(pdir, 'face.json')):
        faces(pdir, a.quiet)


if __name__ == '__main__':
    main()
