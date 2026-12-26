"""Makes EditKaro's sample recording (EK-026). For whoever changes the sample: a user gets the finished files and never
needs this, nor the voice model.

EditKaro's mascot, the clapperboard, says about 90 seconds in Hinglish, with mistakes made on purpose. Because every line
and every pause is written here, the right answers are known: expected.json says which seconds must go and which must
stay, and `python run.py sample --check` compares an edit with them.

    1. the voice (once; about 0.6 GB in a folder of its own, never in EditKaro's .venv):
         py -3.11 -m venv <work>/venv
         <work>/venv/Scripts/python -m pip install kokoro-onnx==0.6.1 soundfile
         into <work>/model: kokoro-v1.0.onnx and voices-v1.0.bin, from
         https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1
         (Kokoro-82M, Apache-2.0; kokoro-onnx, MIT; Python 3.10 to 3.13)
       <work>/venv/Scripts/python sample/make_sample.py voice --work <work>          every line, in all four Hindi voices
    2. .venv/Scripts/python sample/make_sample.py build --work <work>  [--out <folder>]  [--voice hm_omega]
         raw.mp4, mine/ (the pictures, from <work>/pictures; fetched there the first time), expected.json, LICENCES.md
       .venv/Scripts/python sample/make_sample.py listen --work <work> --out <folder>    the same few lines in three voices
    3. with an NVIDIA card: python run.py sample --again, look through output/sample/transcript/transcript.txt, then
       .venv/Scripts/python sample/make_sample.py words --work output/sample
         words.json: what the speech model heard, for computers without such a card; and LICENCES.md again

Delete <work> afterwards. The voice files are never part of the repo, only the finished video.
"""
import argparse
import json
import math
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FPS, W, H, SR = 30, 1920, 1080, 48000
VOICES = ('hm_omega', 'hm_psi', 'hf_alpha', 'hf_beta')      # Kokoro's four Hindi voices (two men, two women)
VOICE = 'hm_omega'
SPEED = 1.0

# (name, what is said, the silence after it, and for a mistake: its kind and why it goes)
LINES = [                                           # ("clap board", not "clapper board": the voice says that one unclearly)
    ('hello', 'नमस्ते दोस्तों! मैं हूँ एडिट करो का क्लैप बोर्ड।', 0.7),
    ('today', 'आज की तीन मज़ेदार बातें। दो चाँद की, और एक ताज महल की।', 1.0),
    ('first-1', 'सबसे पहली बात। साल उन्नीस सौ उनहत्तर में, इंसान ने पहली बार मंगल पर कदम रखा।', 1.3, 'retake',
     'said three times, this is the first: it says Mars, not the Moon'),
    ('first-2', 'सबसे पहली बात। साल उन्नीस सौ उनसठ में, इंसान ने पहली बार चाँद पर कदम रखा।', 1.2, 'retake',
     'said three times, this is the second: the wrong year'),
    ('first', 'सबसे पहली बात। साल उन्नीस सौ उनहत्तर में, इंसान ने पहली बार चाँद पर कदम रखा।', 0.7),
    ('eagle', 'जिस यान से वो उतरे, उसका नाम था ईगल।', 0.8),
    ('earth-1', 'और चाँद से हमारी धरती, बिल्कुल एक', 1.3, 'broken', 'a sentence that stops halfway'),
    ('earth', 'और चाँद से हमारी धरती, एक छोटी सी नीली गेंद जैसी दिखती है।', 0.9),
    ('prints-1', 'दूसरी बात। चाँद पर हवा नहीं चलती, इसलिए वहाँ पैरों के निशान दो दिन में मिट जाते हैं।', 0.8, 'retake',
     'said wrong, and said again right after'),
    ('again', 'एक मिनट, फिर से।', 1.0, 'cue', '"ek minute, phir se": the speaker talking to himself'),
    ('prints', 'दूसरी बात। चाँद पर हवा नहीं चलती, इसलिए वहाँ पैरों के निशान लाखों साल तक रह सकते हैं।', 0.8),
    ('home', 'अब चलते हैं अपने देश में।', 6.0),
    ('taj', 'तीसरी बात, ताज महल।', 0.6),
    ('they-say', 'कहते हैं कि,', 0.16),
    ('stutter', 'ताज, ताज,', 0.16, 'stutter', '"taj, taj, taj mahal"'),
    ('workers', 'ताज महल बनाने में बीस हज़ार लोग लगे।', 0.6),
    ('years', 'और पूरा होने में, करीब बाईस साल।', 0.9),
    ('bye', 'तो दोस्तों, आज के लिए बस इतना ही।', 0.6),
    ('like', 'वीडियो अच्छा लगा, तो लाइक ज़रूर करना। फिर मिलेंगे, बाय बाय!', 1.6),
]
LEAD = 1.2                                          # the silence before the first word
LONG_PAUSE = 'home'                                 # the pause after this line is the long one
LISTEN = ('hello', 'today', 'first', 'like')        # the lines of the voice samples
PEOPLE = {'hm_omega': 'a man', 'hm_psi': 'a man', 'hf_alpha': 'a woman', 'hf_beta': 'a woman'}

NASA_RULE = ("Not under copyright in the USA (a work of the US government). NASA asks for its name as the source, and that nobody "
             "uses it as if NASA supported them: https://www.nasa.gov/nasa-brand-center/images-and-media/")
# the pictures: file, where from, its own page, what it shows, who, licence, the crop (centre x, centre y, width; shares of the
# original), the lines it belongs to
PICTURES = [
    ('01-eagle.jpg', 'https://images-assets.nasa.gov/image/as11-44-6581/as11-44-6581~orig.jpg',
     'https://images.nasa.gov/details/as11-44-6581', 'the Eagle, Apollo 11\'s landing craft, in orbit around the Moon, just before the landing',
     'NASA (Apollo 11, photo AS11-44-6581, 20 July 1969)', NASA_RULE, (0.53, 0.5, 0.94), 'eagle', 'eagle'),
    ('02-earth.jpg', 'https://images-assets.nasa.gov/image/as08-14-2383/as08-14-2383~orig.jpg',
     'https://images.nasa.gov/details/as08-14-2383', 'the Earth rising over the Moon',
     'NASA (Apollo 8, photo AS08-14-2383, 24 December 1968)', NASA_RULE, (0.5, 0.62, 1.0), 'earth', 'earth'),
    ('03-footprint.jpg', 'https://images-assets.nasa.gov/image/as11-40-5877/as11-40-5877~orig.jpg',
     'https://images.nasa.gov/details/as11-40-5877', 'an astronaut\'s footprint in the dust of the Moon',
     'NASA (Apollo 11, photo AS11-40-5877, 20 July 1969)', NASA_RULE, (0.5, 0.64, 1.0), 'prints', 'prints'),
    ('04-taj-mahal.jpg', 'https://commons.wikimedia.org/wiki/Special:FilePath/Taj_Mahal_in_2025_2.jpg',
     'https://commons.wikimedia.org/wiki/File:Taj_Mahal_in_2025_2.jpg', 'the Taj Mahal, 4 October 2025',
     'Dudva, on Wikimedia Commons', 'CC0 1.0: given to everyone, no conditions '
     '(https://creativecommons.org/publicdomain/zero/1.0/)', (0.5, 0.4, 1.0), 'taj', 'workers'),
]


# ---------------------------------------------------------------- the voice (its own environment)

def say_all(work, voices):
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(str(work / 'model' / 'kokoro-v1.0.onnx'), str(work / 'model' / 'voices-v1.0.bin'))
    for v in voices:
        out = work / 'voice' / v
        out.mkdir(parents=True, exist_ok=True)
        for name, text, *_ in LINES:
            x, sr = k.create(text, voice=v, speed=SPEED, lang='hi')
            sf.write(str(out / f'{name}.wav'), x, sr)
        print(f'{v}: {len(LINES)} lines')


# ---------------------------------------------------------------- the sound

def trimmed(path):
    """One spoken line at 48 kHz, without the silence around it."""
    import numpy as np
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                       capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32).copy()
    n = SR // 100
    e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, 'same'))
    on = np.flatnonzero(e > 0.012 * max(1e-6, e.max()) + 0.0015)
    x = x[max(0, on[0] - n):on[-1] + n]
    f = min(len(x) // 4, SR // 200)
    x[:f] *= np.linspace(0, 1, f)
    x[-f:] *= np.linspace(1, 0, f)
    return x


def the_sound(work, voice):
    """-> (samples, [{'name', 'text', 'from', 'to', 'kind', 'why'}], [the pauses]). A small room around the voice and its
    quiet hum under it: a recording made in a studio would be no test."""
    import numpy as np
    parts, said, t = [np.zeros(int(LEAD * SR), np.float32)], [], LEAD
    pauses = []
    for name, text, after, *bad in LINES:
        x = trimmed(work / 'voice' / voice / f'{name}.wav')
        said.append({'name': name, 'text': text, 'from': round(t, 3), 'to': round(t + len(x) / SR, 3),
                     **({'kind': bad[0], 'why': bad[1]} if bad else {})})
        parts += [x, np.zeros(int(after * SR), np.float32)]
        t += len(x) / SR + int(after * SR) / SR
        if name == LONG_PAUSE:
            pauses.append({'from': said[-1]['to'], 'to': round(t, 3), 'seconds': after})
    x = np.concatenate(parts)
    x *= 10 ** (-19 / 20) / np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
    rng = np.random.default_rng(26)
    n = int(0.22 * SR)                                  # the room: a short, quiet echo
    ir = rng.normal(0, 1, n) * np.exp(-np.arange(n) / (0.045 * SR))
    ir[:int(0.004 * SR)] = 0
    ir *= 0.16 / np.sqrt(np.sum(ir ** 2))
    size = 1 << (len(x) + n).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:len(x)]
    hum = np.cumsum(rng.normal(0, 1, len(x)))           # brown noise without its slow drift: a fan far away
    k = SR // 60
    hum = hum - np.convolve(hum, np.ones(k) / k, 'same')
    hum *= 10 ** (-60 / 20) / np.sqrt(np.mean(hum ** 2))
    y = x + wet + hum + rng.normal(0, 10 ** (-70 / 20), len(x))
    return (y * min(1.0, 0.89 / np.abs(y).max())).astype(np.float32), said, pauses


# ---------------------------------------------------------------- the picture

NAVY, FACE_TOP, FACE_LOW = (0, 8, 42), (236, 235, 247), (230, 228, 245)
SS = 4                                              # the face is drawn four times bigger, then made small: smooth edges


def _curve(a, c, b, n=40):
    return [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0],
             (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1]) for t in (k / n for k in range(n + 1))]


def _stroke(d, pts, width, colour):
    pts = [(x * SS, y * SS) for x, y in pts]
    d.line(pts, fill=colour, width=int(width * SS), joint='curve')
    r = width * SS / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=colour)


def face(art, openness, blink):
    """The mascot with its mouth this open (0 to 1) and its eyes open or shut. Coordinates: docs/media/mascot.png, 600 x 600."""
    import numpy as np
    from PIL import Image, ImageDraw
    big = art.resize((600 * SS, 600 * SS), Image.LANCZOS)
    d = ImageDraw.Draw(big)

    def wipe(box, keep_cheeks=False, power=2):
        x0, y0, x1, y1 = (int(v * SS) for v in box)
        a = np.asarray(big.crop((x0, y0, x1, y1))).copy()
        h, w = a.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        inside = np.abs((xx - w / 2) / (w / 2)) ** power + np.abs((yy - h / 2) / (h / 2)) ** power <= 1
        if keep_cheeks:
            r, g = a[..., 0].astype(int), a[..., 1].astype(int)
            inside &= ~((r > 215) & (g < 150))
        f = np.clip((yy / SS + box[1] - 270) / 105, 0, 1)[..., None]
        paint = np.array(FACE_TOP) * (1 - f) + np.array(FACE_LOW) * f
        a[inside, :3] = np.broadcast_to(paint, (h, w, 3))[inside]
        big.paste(Image.fromarray(a), (x0, y0))

    if blink:
        wipe((203, 267, 281, 340), True)
        wipe((309, 252, 381, 325), True)
        _stroke(d, _curve((214, 309), (242, 284), (270, 303)), 6, NAVY)
        _stroke(d, _curve((320, 294), (344, 270), (371, 287)), 6, NAVY)
    wipe((270, 312, 330, 374), power=4)
    o = max(0.0, min(1.0, openness))
    left, right = (278 + 3 * (1 - o), 328 - o), (322 - 3 * (1 - o), 321 - o)
    if o < 0.08:
        _stroke(d, _curve(left, (301, 341), right), 4.5, NAVY)
    else:
        top = _curve(left, (300, 331 + 3 * (1 - o)), right)
        low = _curve(right, (301 + 3, 334 + 72 * o), left)
        shape = [(x * SS, y * SS) for x, y in top + low]
        mask = Image.new('L', big.size, 0)
        ImageDraw.Draw(mask).polygon(shape, fill=255)
        mouth = Image.new('RGBA', big.size, (92, 0, 8, 255))
        m = ImageDraw.Draw(mouth)
        deep = 334 + 36 * o
        m.ellipse([v * SS for v in (284, deep - 15 * o, 319, deep + 16 * o + 4)], fill=(250, 84, 98, 255))
        if o > 0.45:
            m.polygon([(x * SS, y * SS) for x, y in top + _curve(right, (300, 344), left)], fill=(255, 255, 255, 255))
        big.paste(mouth, (0, 0), mask)
        _stroke(d, top + low + top[:2], 4.5, NAVY)
    return big


def backdrop():
    """A made-up room, drawn here: a wall with a warm lamp, a shelf with books and a plant, a table."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = np.exp(-(((xx - 500) / 900) ** 2 + ((yy - 300) / 620) ** 2))[..., None]
    wall = np.array([38, 62, 84], np.float32) * (1 - light) + np.array([112, 134, 140], np.float32) * light
    im = Image.fromarray(np.clip(wall, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for y in (300, 560):                                # two shelves on the right, books on them
        d.rounded_rectangle([1370, y, 1850, y + 20], 6, fill=(122, 82, 54))
        x, k = 1395, y // 7
        for n in range(9):
            w, h = 26 + (n * 13 + k) % 22, 110 + (n * 37 + k) % 70
            c = [(196, 92, 72), (226, 170, 74), (92, 140, 150), (232, 222, 200), (108, 92, 142), (90, 150, 110)][(n + k) % 6]
            d.rectangle([x, y - h, x + w, y], fill=c)
            d.rectangle([x + 5, y - h + 18, x + w - 5, y - h + 24], fill=tuple(int(v * 0.72) for v in c))
            x += w + 5
    d.rounded_rectangle([1740, 215, 1815, 300], 10, fill=(206, 120, 82))   # a plant
    for a in range(-60, 61, 20):
        dx = 88 * math.sin(math.radians(a))
        d.line([(1777, 215), (1777 + dx, 215 - 105 * math.cos(math.radians(a)))], fill=(84, 150, 98), width=15)
    d.ellipse([130, 150, 330, 350], fill=(255, 226, 170))                   # the lamp
    d.line([(230, 350), (230, 900)], fill=(66, 60, 58), width=10)
    glow = Image.new('RGB', (W, H))
    ImageDraw.Draw(glow).ellipse([-120, -100, 580, 600], fill=(120, 92, 48))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    im = Image.fromarray(np.clip(np.asarray(im.filter(ImageFilter.GaussianBlur(5)), np.int16) + np.asarray(glow), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 905, W, H], fill=(150, 104, 70))                        # the table, in front
    d.rectangle([0, 905, W, 917], fill=(182, 132, 92))
    for y, c in ((960, 142), (1010, 145), (1050, 140)):
        d.line([(0, y), (W, y + 6)], fill=(c, 98, 66), width=3)
    return np.asarray(im)[:, :, ::-1].copy()


def the_video(sound, said, dst, crf=27):
    """The mascot says it: its mouth follows the loudness, it blinks, sways a little, and waits in the pauses."""
    import cv2
    import numpy as np
    from PIL import Image
    n = int(math.ceil(len(sound) / SR * FPS))
    hop = SR // FPS
    talk = np.zeros(n)                                  # how loud the voice is in each frame, 0 to 1
    for k in range(n):
        x = sound[k * hop:(k + 1) * hop]
        talk[k] = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    speaking = np.zeros(n, bool)
    for s in said:
        speaking[int(s['from'] * FPS):int(s['to'] * FPS) + 1] = True
    talk = np.where(speaking, np.clip(talk / np.percentile(talk[speaking], 90), 0, 1), 0)
    talk = np.convolve(np.where(talk > 0.12, talk ** 0.8, 0), [0.2, 0.6, 0.2], 'same')
    slow = np.convolve(talk, np.ones(15) / 15, 'same')
    rng = np.random.default_rng(7)
    blink, t = np.zeros(n, bool), 1.7
    while t * FPS < n:
        blink[int(t * FPS):int(t * FPS) + 4] = True
        t += rng.uniform(2.0, 4.6)
    size = 980
    art = Image.open(ROOT / 'docs' / 'media' / 'mascot.png').convert('RGBA')
    levels = 7
    sprite = {}
    for lv in range(levels):
        for b in (False, True):
            im = np.asarray(face(art, lv / (levels - 1) * 0.95, b).resize((size, size), Image.LANCZOS)).astype(np.float32)
            a = im[..., 3:] / 255
            sprite[lv, b] = np.dstack([im[..., 2::-1] * a, a])       # BGR, already multiplied by its transparency
    room = backdrop().astype(np.float32)
    shadow = np.zeros((H, W), np.float32)
    cv2.ellipse(shadow, (905, 985), (300, 34), 0, 0, 360, 0.42, -1)
    room *= 1 - cv2.GaussianBlur(shadow, (0, 0), 16)[..., None]
    x0, y0 = 440, 82
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', str(dst.with_suffix('.f32')),
                          '-c:v', 'libx264', '-preset', 'slow', '-crf', str(crf), '-tune', 'animation', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709',
                          '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart',
                          '-map_metadata', '-1', str(dst)], stdin=subprocess.PIPE)
    try:
        for k in range(n):
            if k % 2:                                   # drawn 15 times a second, as cartoons are: half the size too
                p.stdin.write(frame)
                continue
            t = k / FPS
            im = sprite[int(round(talk[k] * (levels - 1))), bool(blink[k])]
            turn = 1.5 * math.sin(2 * math.pi * t / 4.3) + 1.6 * slow[k] * math.sin(2 * math.pi * t / 1.15)
            m = cv2.getRotationMatrix2D((size / 2, size * 0.86), turn, 1 + 0.008 * math.sin(2 * math.pi * t / 3.1))
            m[:, 2] += (4 * math.sin(2 * math.pi * t / 5.7), -13 * slow[k])
            s = cv2.warpAffine(im, m, (size, size), flags=cv2.INTER_LINEAR)
            f = room.copy()
            part = f[y0:y0 + size, x0:x0 + size]
            part *= 1 - s[..., 3:]
            part += s[..., :3]
            frame = np.clip(f, 0, 255).astype(np.uint8).tobytes()
            p.stdin.write(frame)
    finally:
        p.stdin.close()
        if p.wait():
            sys.exit('ffmpeg could not write the video')


# ---------------------------------------------------------------- the pictures, the answers, the licences

def pictures(work, out):
    from PIL import Image
    src = work / 'pictures'
    src.mkdir(parents=True, exist_ok=True)
    (out / 'mine').mkdir(parents=True, exist_ok=True)
    for name, link, page, what, who, licence, (cx, cy, w), *_ in PICTURES:
        f = src / name
        if not f.exists():
            with urllib.request.urlopen(urllib.request.Request(link, headers={'User-Agent': 'sample-pictures/1.0'}), timeout=120) as r:
                f.write_bytes(r.read())
        im = Image.open(f).convert('RGB')
        cw = im.width * w
        ch = min(im.height, cw * 9 / 16)
        x = min(max(0, im.width * cx - cw / 2), im.width - cw)
        y = min(max(0, im.height * cy - ch / 2), im.height - ch)
        im.crop((round(x), round(y), round(x + cw), round(y + ch))).resize((W, H), Image.LANCZOS).save(
            out / 'mine' / name, quality=86, optimize=True, progressive=True)
        short = 'not under copyright in the USA; NASA asks to be named as the source' if licence is NASA_RULE else licence.split(' (')[0]
        (out / 'mine' / name).with_suffix('.source.txt').write_text(f'{who}: {what} {page} licence: {short}\n', encoding='utf-8', newline='\n')


def answers(said, pauses, seconds):
    """expected.json: every line with its seconds in raw.mp4, and what a right edit does with it."""
    at = {s['name']: s for s in said}
    return {'about': 'The right answers for raw.mp4, made with it by make_sample.py. python run.py sample --check compares an edit with '
                     'them (seconds in the recording).',
            'video': 'raw.mp4', 'seconds': round(seconds, 3), 'language': 'hinglish',
            'stays': [{k: s[k] for k in ('name', 'text', 'from', 'to')} for s in said if 'kind' not in s],
            'goes': [{k: s[k] for k in ('name', 'text', 'from', 'to', 'kind', 'why')} for s in said if 'kind' in s],
            'pauses': pauses,
            'pictures': [{'file': f, 'what': what, 'from': at[a]['from'], 'to': at[b]['to']}
                         for f, _, _, what, _, _, _, a, b in PICTURES]}


def licences(out, voice):
    kb = lambda f: f'{max(1, round((out / f).stat().st_size / 1024)):,} KB'     # noqa: E731
    rows = [f"| `raw.mp4` | made for EditKaro by `make_sample.py`: the mascot (`docs/media/mascot.png`, EditKaro's own) in front of a "
            f"drawn room. The voice is a computer's: Kokoro-82M, voice `{voice}` (https://huggingface.co/hexgrad/Kokoro-82M) | "
            f"EditKaro's own: MIT, like the rest of EditKaro. The voice model: Apache-2.0 (the model isn't in here, only what it said); "
            f"its makers say it learned only from sound that is free to use | "
            f"{kb('raw.mp4')} |"]
    for name, _, page, what, who, licence, *_ in PICTURES:
        rows.append(f'| `mine/{name}` | {what}. By {who}: {page} (cut to 16:9 and made smaller) | {licence} | {kb("mine/" + name)} |')
        note = f'mine/{Path(name).stem}.source.txt'
        rows.append(f"| `{note}` | one line: where the picture above it is from (EditKaro puts it in the credits) | EditKaro's own: MIT | "
                    f'{kb(note)} |')
    rows += [f"| `expected.json` | the right answers, written by `make_sample.py` | EditKaro's own: MIT | {kb('expected.json')} |",
             f"| `words.json` | the words of `raw.mp4`, written down by EditKaro's own speech model (for computers without an NVIDIA card) | "
             f"EditKaro's own: MIT | {kb('words.json') if (out / 'words.json').exists() else '-'} |",
             f"| `make_sample.py` | the program that makes all of this | EditKaro's own: MIT | {Path(__file__).stat().st_size / 1024:,.0f} KB |",
             "| `LICENCES.md` | this page | EditKaro's own: MIT | 4 KB |"]
    return ('# Where every file of the sample comes from\n\nNobody real speaks in it, and nobody can be recognised (the visitors in '
            'front of the Taj Mahal are far away). Nothing here belongs to a film, a channel or a brand.\n\n| File | Where it is from | Licence | Size |\n|---|---|---|---|\n' + '\n'.join(rows)
            + '\n\nThe facts in it: the first landing with people was on 20 July 1969 (NASA). Footprints stay for millions of years because nothing on '
              'the Moon blows them away (NASA). The Taj Mahal: about 20,000 workers and about 22 years (the usual numbers; the workers\' '
              'number goes back to a traveller who wrote it down in the 1600s, which is why the sample says "they say").\n')


def build(work, out, voice):
    out.mkdir(parents=True, exist_ok=True)
    sound, said, pauses = the_sound(work, voice)
    raw = out / 'raw.mp4'
    sound.tofile(str(raw.with_suffix('.f32')))
    try:
        the_video(sound, said, raw)
    finally:
        raw.with_suffix('.f32').unlink(missing_ok=True)
    pictures(work, out)
    seconds = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(raw)],
                                   capture_output=True, text=True).stdout)
    (out / 'expected.json').write_text(json.dumps(answers(said, pauses, seconds), ensure_ascii=False, indent=1) + '\n',
                                       encoding='utf-8', newline='\n')
    (out / 'LICENCES.md').write_text(licences(out, voice), encoding='utf-8', newline='\n')
    total = sum(f.stat().st_size for f in out.rglob('*') if f.is_file())
    print(f'{raw}: {seconds:.1f} s, {raw.stat().st_size / 1e6:.1f} MB; the whole folder {total / 1e6:.1f} MB')


def words(project, out, voice):
    """What EditKaro's speech model heard in raw.mp4 (a finished `python run.py sample` on an NVIDIA card)."""
    p = json.loads((project / 'project.json').read_text(encoding='utf-8'))
    if p.get('asr_device') != 'cuda':
        sys.exit('that one was not heard on an NVIDIA card: python run.py sample --again, on a computer with one')
    got = json.loads((project / 'transcript' / 'words.json').read_text(encoding='utf-8'))
    rows = ',\n'.join('  ' + json.dumps(w, ensure_ascii=False) for w in got)
    (out / 'words.json').write_text(f'{{"model": {json.dumps(p["asr_model"])}, "words": [\n{rows}\n]}}\n', encoding='utf-8', newline='\n')
    (out / 'LICENCES.md').write_text(licences(out, voice), encoding='utf-8', newline='\n')


def listen(work, out, voices):
    import numpy as np
    import soundfile as sf
    out.mkdir(parents=True, exist_ok=True)
    gap = np.zeros(int(0.5 * SR), np.float32)
    for n, v in enumerate(voices, 1):
        x = np.concatenate([a for name in LISTEN for a in (trimmed(work / 'voice' / v / f'{name}.wav'), gap)])
        x *= 10 ** (-19 / 20) / np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
        sf.write(str(out / f'voice-{n}-{v}-{PEOPLE[v].split()[-1]}.wav'), x * min(1.0, 0.89 / np.abs(x).max()), SR)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', choices=('voice', 'build', 'words', 'listen'))
    ap.add_argument('--work', type=Path, required=True, help='a folder outside the repo: venv, model, voice, pictures (words: output/sample)')
    ap.add_argument('--out', type=Path, default=HERE)
    ap.add_argument('--voice', default=VOICE, choices=VOICES)
    a = ap.parse_args()
    if a.what == 'voice':
        say_all(a.work, VOICES)
    elif a.what == 'build':
        build(a.work, a.out, a.voice)
    elif a.what == 'words':
        words(a.work, a.out, a.voice)
    else:
        listen(a.work, a.out, [a.voice] + [v for v in ('hm_psi', 'hf_alpha', 'hf_beta', 'hm_omega') if v != a.voice][:2])


if __name__ == '__main__':
    main()
