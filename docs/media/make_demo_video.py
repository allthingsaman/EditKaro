"""Makes EditKaro's demo video (26 Dec 2026, the owner's idea: "make it in a way it shows what EditKaro software is"): the mascot, a living
clapperboard, explains EditKaro in Hinglish in about a minute and a half, with every feature shown while it is named. EditKaro edits it
itself: the raw recording has mistakes on purpose, and the clean cut, the pictures at their words, the pop-ups, the graphics, the sounds and
the saved video come from its own commands. Only the pictures (docs/media/demo/scenes.html), the voice and the music are made here.

    the voice (once; about 0.6 GB in a folder of its own <work>, never in EditKaro's .venv; the same voice as the sample: sample/make_sample.py
    says how to set it up):
       <work>/venv/Scripts/python docs/media/make_demo_video.py voice --work <work>
    then, from the repo, with .venv/Scripts/python:
       docs/media/make_demo_video.py raw --work <work> --out <folder>      raw.mp4: the mascot says every line, mistakes and all
       python run.py ingest <folder>/raw.mp4 --name editkaro-demo ; takes ; (Claude decides: cut.json) ; cut
       docs/media/make_demo_video.py assets --work <work>                  the drawings, the owner's moments, the proof page, the music
       docs/media/make_demo_video.py scenes --work <work> [cut blur ...]   the pictures as clips in output/editkaro-demo/mine/, and plan.json
       docs/media/make_demo_video.py look --work <work> [cut blur ...]     three stills of each scene first (quick)
       python run.py broll editkaro-demo ; --place ; polish (polish.json) ; `scenes resolve` again (its real tracks) ; render
       docs/media/make_demo_video.py finish --work <work>                  docs/media/demo.mp4 (small enough for GitHub) and the README's GIFs

Whose is what: the mascot, the room, the drawn scenes and the music are EditKaro's own (MIT). The voice: Kokoro-82M (Apache-2.0). The
moments with the owner's face: his finished video, the same moments the README already shows. Hanuman: a print of the Ravi Varma Press,
1910s, public domain (Wikimedia Commons). The proof page: Wikipedia, CC BY-SA 4.0. Sounds: Mixkit's free licence (sounds/SOURCES.txt).
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAME, FPS = 'editkaro-demo', 30
PDIR = ROOT / 'output' / NAME
VOICE, SPEED = 'hm_omega', 1.08
PAINTING = ("https://commons.wikimedia.org/wiki/Special:FilePath/Hanuman%20fetches%20the%20herb-bearing%20mountain%2C%20in%20a%20print%20from"
            "%20the%20Ravi%20Varma%20Press%2C%201910%27s.jpg?width=1920")

# (name, what is said, the silence after it, for a mistake: its kind)
LINES = [
    ('hello-1', 'नमस्ते दोस्तों! मैं हूँ, एडिट करो का', 1.1, 'broken'),
    ('again', 'एक मिनट, फिर से।', 1.0, 'cue'),
    ('hello', 'नमस्ते दोस्तों! मैं हूँ एडिट करो का क्लैप बोर्ड।', 0.5),
    ('self', 'और ये वीडियो, एडिट करो ने खुद एडिट किया है।', 0.7),
    ('record', 'आप बस कैमरा चालू करो, और बोलते जाओ। गलती हो जाए, तो फिर से बोल दो।', 0.8),
    ('claude', 'फिर क्लौड को बस इतना लिखो, एडिट द होल वीडियो।', 0.8),
    ('cut-1', 'एक लाइन तीन बार बोली? पहली वाली रहेगी, बाकी सब कट।', 1.2, 'retake'),
    ('cut-2', 'एक लाइन तीन बार बोली? आखिरी वाली', 1.3, 'broken'),
    ('cut', 'एक लाइन तीन बार बोली? आखिरी वाली रहेगी, बाकी सब कट।', 0.7),
    ('plan', 'कुछ भी ढूँढने से पहले, पूरा प्लान आप देखते हो। आपकी हाँ, तभी आगे।', 0.7),
    ('broll', 'आप जिसका नाम लो, उसकी तस्वीर स्क्रीन पर। जैसे, हनुमान जी!', 0.9),
    ('library', 'हर क्लिप, मेरी लाइब्रेरी में याद रहती है। अगली बार, सबसे पहले वहीं देखता हूँ।', 0.7),
    ('proof', 'कोई नंबर बोला? तो असली पेज से सबूत, उसी लाइन पर निशान।', 4.5),
    ('polish', 'फिर बड़े शब्द, ग्राफिक्स, और हाथों से दिल बनाओ, तो स्क्रीन पर भी दिल।', 0.7),
    ('blur', 'पीछे कमरा बिखरा है? आप हाँ बोलो, और पीछे सब धुंधला।', 0.7),
    ('kinds', 'फिल्म रिव्यू हो या व्लॉग, गेमिंग हो या पॉडकास्ट, सब चलेगा।', 0.7),
    ('game', 'गेमिंग की लंबी स्ट्रीम दो, दस मिनट का वीडियो लो। और जब आप हँसे, तो चेहरा बड़ा।', 0.7),
    ('tutorial', 'ट्यूटोरियल में, स्क्रीन और आप, साथ साथ। फोन नंबर और ईमेल, अपने आप धुंधले।', 0.7),
    ('podcast', 'पॉडकास्ट में, जो बोले, वही दिखे।', 0.7),
    ('critic', 'आखिर में एक सख्त क्रिटिक, दस में से नंबर देता है। कम आए, तो फिर सुधार।', 0.7),
    ('resolve', 'फिर पूरा एडिट, डाविंची रिज़ॉल्व में खुलता है। हर कट, आपके हाथ में।', 0.7),
    ('pc', 'कंप्यूटर कैसा चाहिए? आठ जीबी रैम से शुरू। एन विडिया कार्ड हो, तो और तेज़।', 0.8),
    ('bye', 'तो रिकॉर्ड आप करो, और बाकी सब, एडिट करो!', 1.8),
]
# the moments of the owner's finished video: (folder, seconds in it, how long, the label, the word it waits for)
MOMENTS = [('behind', 107.75, 2.4, 'Words behind your head', None), ('like', 51.0, 2.4, 'Moving graphics', 'graphics'),
           ('heart', 139.4, 3.6, 'Effects on your hands', 'haathon')]
BLUR_AT, BLUR_S = 81.6, 6.0


# ---------------------------------------------------------------- the voice and the raw recording

def voice(work):
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(str(work / 'model' / 'kokoro-v1.0.onnx'), str(work / 'model' / 'voices-v1.0.bin'))
    out = work / 'voice' / VOICE
    out.mkdir(parents=True, exist_ok=True)
    for name, text, *_ in LINES:
        x, sr = k.create(text, voice=VOICE, speed=SPEED, lang='hi')
        sf.write(str(out / f'{name}.wav'), x, sr)


def sample():
    """The sample's own drawing code: the same mascot, room and voice, with this video's lines."""
    sys.path.insert(0, str(ROOT / 'sample'))
    import make_sample as m
    m.LINES = [tuple([n, t, a] + [x for k in kind for x in (k, '')]) for n, t, a, *kind in LINES]
    m.LEAD, m.LONG_PAUSE = 1.0, None
    return m


def raw(work, out):
    m = sample()
    x, said, _ = m.the_sound(work, VOICE)
    out.mkdir(parents=True, exist_ok=True)
    f = out / 'raw.mp4'
    x.tofile(f.with_suffix('.f32'))
    m.the_video(x, said, f, crf=16)
    f.with_suffix('.f32').unlink()
    print(f, round(len(x) / m.SR, 1), 's')


# ---------------------------------------------------------------- what the scenes are made of

def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, a)], check=True)


def frames(src, start, seconds, out):
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    ff('-ss', start, '-i', src, '-t', seconds, '-vf', f'fps={FPS},scale=1920:1080:flags=lanczos', '-q:v', '2', out / '%04d.jpg')


def assets(work):
    import cv2
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(HERE))
    import make_demos as md
    from editkaro import graphics
    page = work / 'page'
    (page / 'mascot').mkdir(parents=True, exist_ok=True)
    m = sample()
    art = Image.open(HERE / 'mascot.png').convert('RGBA')
    for lv in range(7):
        m.face(art, lv / 6 * 0.95, False).resize((980, 980), Image.LANCZOS).save(page / 'mascot' / f'{lv}.png')
    cv2.imwrite(str(page / 'room.jpg'), m.backdrop(), [cv2.IMWRITE_JPEG_QUALITY, 92])
    for f in (ROOT / 'assets' / 'fonts').glob('*.ttf'):
        shutil.copy(f, page)
    shutil.copy(graphics.HOME / 'node_modules' / 'gsap' / 'dist' / 'gsap.min.js', page)
    painting = work / 'pictures' / 'hanuman.jpg'
    if not painting.exists():
        painting.parent.mkdir(exist_ok=True)
        subprocess.run(['curl', '-sL', '-A', 'demo-video/1.0', '-o', str(painting), PAINTING], check=True)
    im = Image.open(painting).convert('RGB')
    im.crop((40, 20, im.width - 40, int(im.height * 0.96))).save(page / 'hanuman.jpg', quality=93)       # without the print's worn edge
    # the owner's finished video, and his raw picture at the same moment
    e = md.Edit()
    for name, start, s, *_ in MOMENTS:
        frames(e.final, start, s, page / 'film' / name)
    frames(e.final, BLUR_AT, BLUR_S, page / 'film' / 'blur-after')
    p = next(p for p in e.v1 if p['rec_f'] / 60 <= BLUR_AT - e.shift < (p['rec_f'] + p['len_f']) / 60)
    frames(e.media(p['media']), p['src_in'] + (BLUR_AT - e.shift) - p['rec_f'] / 60, BLUR_S, page / 'film' / 'blur-before')
    # the real page that proves a fact, as EditKaro makes it
    (work / 'proof').mkdir(exist_ok=True)
    shutil.copy(md.ramayana(work / 'proof', 6.0), work / 'proof.mp4')
    board(work, md)
    np.save(work / 'music.npy', music(100.0))


def board(work, md):
    """The storyboard before B-roll of a made-up review, drawn by EditKaro's own code."""
    import numpy as np
    from editkaro import firstboard, storyboard as sb
    pdir = work / 'board'
    shutil.rmtree(pdir, ignore_errors=True)
    page, _, made, stills, _ = sb.page_paths(pdir, True)
    (page.parent / stills).mkdir(parents=True)
    (pdir / 'project.json').write_text('{}', encoding='utf-8')
    clip = lambda i, what, look: {'id': i, 'type': 'movie_clip', 'layout': 'full', 'dur': 5.0, 'what': what, 'look_for': look,
                                  'subject': {'type': 'film', 'title': 'Ramayan', 'year': 1987}}
    rows = [(None, 'Namaste doston! Aaj baat karenge Ramayan ki.', ['Your face, a slow zoom on "Ramayan".']),
            (clip('P1', 'Hanuman lifts the mountain', 'Hanuman flying with the mountain in his hand'), 'Hanuman ji poora parvat utha laaye.',
             ['Clip P1 to find: Hanuman lifts the mountain (full screen, 5.0 s).']),
            (dict(md.PROOF_CARD, layout='full'), 'Ramayan mein chaubees hazaar shlok hain.',
             ['Proof card PR1: you say "the Ramayan has 24,000 verses". I will show the page, with that line highlighted.']),
            (clip('P2', 'Ravan on his throne in Lanka', 'Ravan with his court, wide'), 'Aur phir aata hai Lanka ka raja, Ravan.',
             ['Clip P2 to find: Ravan on his throne in Lanka (full screen, 4.5 s).']),
            (None, 'Video achha laga, to like zaroor karna!', ['Your face. The like button, clicked on "like".'])]
    (pdir / 'plan.json').write_text(json.dumps({'items': [r[0] for r in rows if r[0]]}), encoding='utf-8')
    face = work / 'page' / 'face.jpg'
    ff('-ss', '9', '-i', json.loads((PDIR / 'project.json').read_text(encoding='utf-8'))['sources'][0]['path'], '-frames:v', '1', face)
    beats = []
    for n, (card, say, what) in enumerate(rows, 1):
        still = page.parent / stills / f'B{n:03d}.jpg'
        if card:
            firstboard.card_png(card, pdir / 'card.png')
            ff('-i', pdir / 'card.png', '-q:v', '2', still)
        else:
            shutil.copy(face, still)
        beats.append({'n': n, 't': 8.0 * n, 'what': what, 'ids': [card['id']] if card else [], 'line': f'L{n}', 'script': [[f'L{n}', say]]})
    timeline = json.loads((PDIR / 'timeline.json').read_text(encoding='utf-8'))
    sb.write_page(pdir, timeline, beats, page.parent, True)
    s = page.read_text(encoding='utf-8').replace('</style>', 'header, .bar, .all { display: none; } body { margin: 0; }</style>', 1)
    page.write_text(s, encoding='utf-8')
    im = md.page_shot(page, 1084, 4200)
    ink = np.asarray(im.convert('L')).astype(int)
    im.crop((0, 0, 1084, int(np.where(np.abs(ink - ink[-1, 0]).max(axis=1) > 6)[0][-1]) + 20)).save(work / 'page' / 'board.png')


def music(seconds, sr=48000, bpm=96):
    """A quiet bed of EditKaro's own: four warm chords, a soft pluck and a light beat. Nobody else's music."""
    import numpy as np
    rng = np.random.default_rng(5)
    n, beat = int(seconds * sr), 60 / bpm
    out = np.zeros(n + sr * 4)
    hz = lambda k: 440 * 2 ** ((k - 69) / 12)

    def add(x, at, gain):
        i = int(at * sr)
        if i < n:
            out[i:i + len(x)] += gain * x[:len(out) - i]

    def note(f, s, attack, decay, partials):
        t = np.arange(int(s * sr)) / sr
        x = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in partials)
        return x * np.minimum(1, t / attack) * np.exp(-t / decay) * np.minimum(1, (s - t) / 0.05)
    chords = [(57, 60, 64, 67), (53, 57, 60, 64), (48, 55, 60, 64), (55, 59, 62, 67)]           # Am7, F, C, G
    kick_t = np.arange(int(0.22 * sr)) / sr
    kick = np.sin(2 * np.pi * (48 * kick_t + 34 * 0.035 * (1 - np.exp(-kick_t / 0.035)))) * np.exp(-kick_t / 0.07)
    hat = np.diff(rng.normal(0, 1, int(0.045 * sr) + 1)) * np.exp(-np.arange(int(0.045 * sr)) / (0.010 * sr))
    k = 0
    while k * beat < seconds:
        c = chords[(k // 4) % 4]
        if k % 4 == 0:
            for p in c:
                add(note(hz(p), beat * 4.2, 0.35, 3.0, ((1, 1), (2, .22), (3, .07))), k * beat, 0.055)
            add(note(hz(c[0] - 12), beat * 3.8, 0.02, 1.6, ((1, 1), (2, .3))), k * beat, 0.16)
        for h, step in ((0, 0), (0.5, 2)):
            add(note(hz(c[(k * 2 + step + int(h * 2)) % 4] + 12), 0.7, 0.004, 0.22, ((1, 1), (2, .35), (4, .06))), (k + h) * beat, 0.075)
        if k % 2 == 0:
            add(kick, k * beat, 0.30)
        add(hat, (k + 0.5) * beat, 0.018)
        k += 1
    x = out[:n]
    fade = np.minimum(1, np.minimum(np.arange(n) / (0.6 * sr), (n - np.arange(n)) / (2.5 * sr)))
    return (x / np.abs(x).max() * 0.7 * fade).astype(np.float32)


# ---------------------------------------------------------------- the scenes, from the real edit

class Cut:
    """Where every word of the raw recording plays in the clean cut."""

    def __init__(self):
        self.t = json.loads((PDIR / 'timeline.json').read_text(encoding='utf-8'))
        self.words = json.loads((PDIR / 'transcript' / 'words.json').read_text(encoding='utf-8'))
        self.lines = json.loads((PDIR / 'transcript' / 'sentences.json').read_text(encoding='utf-8'))
        self.total = self.t['duration']

    def at(self, s):
        for p in self.t['tracks']['V1']:
            if p['src_in'] - 0.02 <= s < p['src_out'] + 0.02:
                return p['rec_in'] + s - p['src_in']
        return None

    def kept(self, text):
        """The kept line that starts with these words -> (its number, [(word, when it plays)])."""
        want = text.lower().split()
        for ln in self.lines:
            ws = self.words[ln['i0']:ln['i1'] + 1]
            if [w['w'].lower().strip('.,?!') for w in ws][:len(want)] == want and self.at(ws[0]['s'] + 0.05) is not None:
                last = ln
        ws = self.words[last['i0']:last['i1'] + 1]
        return last['n'], [(w['w'].lower().strip('.,?!'), self.at(w['s'])) for w in ws]


# scene: the line it starts on, the words its cues wait for (in this line or the next ones)
PLAN = [('claude', 'Phir cloud', {'say': 'edit'}), ('cut', 'Ek line', {'stay': 'aakhiri', 'gone': 'baaki'}),
        ('plan', 'Kuchh bhi', {'yes': 'haan'}), ('broll', 'Aap jiska', {}), ('HANUMAN', 'Aap jiska', {}), ('library', 'Har clip', {'next': 'agli'}),
        ('fact', 'Koi number', {}), ('PROOF', 'Koi number', {}), ('polish', 'Phir bade', {'graphics': 'graphics', 'haathon': 'haathon'}),
        ('blur', 'Pichhe kamra', {'yes': 'haan'}), ('KINDS', 'Film review', {}), ('game', 'Gaming ki', {'ten': 'das', 'laugh': 'hanse'}),
        ('tutorial', 'Tutorial mein', {'private': 'phone'}), ('podcast', 'Podcast mein', {}), ('critic', 'Aakhir mein', {'score': 'number', 'fix': 'phir'}),
        ('resolve', 'Phir poora', {}), ('pc', 'Computer kaisa', {'fast': 'nvidia'}), ('BYE', 'To record', {})]
ON_WORD = {'HANUMAN': 'hanumaan', 'library': 'meri', 'PROOF': 'asli'}      # these start inside their line


def places(cut):
    """[{name, line, say, from, to, cues}]: each scene from just before its first word until the next one begins."""
    out = []
    for name, start, cues in PLAN:
        n, ws = cut.kept(start)
        i = next((k for k, (w, _) in enumerate(ws) if w == ON_WORD.get(name)), 0)
        out.append({'name': name, 'line': n, 'say': ' '.join(w for w, _ in ws[i:i + 3]), 'from': ws[i][1] - (0.10 if i == 0 else 0.0), 'words': cues})
    ws = [(w['w'].lower().strip('.,?!'), cut.at(w['s'])) for w in cut.words]
    for p, q in zip(out, out[1:] + [{'from': cut.total}]):
        p['to'] = q['from']
        p['cues'] = {k: round(next((t for w, t in ws if w == v and t is not None and p['from'] <= t < p['to'] + 0.2), p['from'] + 1.5) - p['from'], 3)
                     for k, v in p.pop('words').items()}
    return out


def data(cut, p):
    import numpy as np
    d = {'scene': p['name'], 'len': round(p['to'] - p['from'], 3), 'cues': p['cues'], 'fps': FPS}
    raw_s = cut.t['media']['m1'].get('duration') or json.loads((PDIR / 'project.json').read_text(encoding='utf-8'))['sources'][0]['duration']
    clock = lambda s: f'{int(s + 0.5) // 60}:{int(s + 0.5) % 60:02d}'
    if p['name'] == 'cut':
        takes = [(ln, cut.words[ln['i0']]['s'], cut.words[ln['i1']]['e']) for ln in cut.lines if 24.0 < cut.words[ln['i0']]['s'] < 38.2]
        a = [takes[0][1], takes[2][1], takes[3][1]]
        b = [takes[1][2], takes[2][2], takes[-1][2]]
        d['takes'] = [{'n': i, 'name': f'take {i + 1}', 'from': a[i], 'to': b[i], 'keep': i == 2} for i in range(3)]
        d['region'] = [a[0] - 0.35, b[2] + 0.35]
        wav = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(PDIR / 'audio16k.wav'), '-f', 'f32le', '-ac', '1', '-ar', '4000', '-'], capture_output=True, check=True)
        x = np.abs(np.frombuffer(wav.stdout, np.float32))[int(d['region'][0] * 4000):int(d['region'][1] * 4000)]
        bars = np.array([v.max() for v in np.array_split(x, 260)])
        d['wave'] = [round(float(v), 3) for v in np.clip(bars / np.percentile(bars, 97), 0, 1)]
        gone, prev = [], 0.0
        for q in cut.t['tracks']['V1']:
            gone.append([prev, q['src_in']])
            prev = q['src_out']
        d.update(cuts=[g for g in gone + [[prev, raw_s]] if g[1] - g[0] > 0.05], total=raw_s, raw=clock(raw_s), out=clock(cut.total))
    if p['name'] == 'library':
        d['facts'] = library_facts()
    if p['name'] == 'polish':
        d['moments'] = [{'name': n, 'label': lab, 'cue': c, 'a': 1.5, 'n': int(s * FPS) - 1} for n, _, s, lab, c in MOMENTS]
    if p['name'] == 'blur':
        d['n'] = int(BLUR_S * FPS) - 1
    if p['name'] == 'plan':
        from PIL import Image
        with Image.open(HERE_WORK / 'page' / 'board.png') as im:
            d['to'] = -max(0, im.height - 960)
    if p['name'] == 'resolve':
        d.update(tracks=tracks(cut), total=cut.total, now=p['from'])
    return d


def library_facts():
    """How much the owner's library holds today (counts only)."""
    import sqlite3
    db = sqlite3.connect(f"file:{(Path.home() / '.cache' / 'editkaro' / 'library.db').as_posix()}?mode=ro", uri=True)
    one = lambda q: db.execute(q).fetchone()[0]
    return [[one('SELECT COUNT(*) FROM sources'), 'videos, GIFs and pictures'], [one('SELECT COUNT(*) FROM moments'), 'moments, each with who and what'],
            [one("SELECT COUNT(*) FROM subjects WHERE kind = 'film'"), 'films and shows']]


def tracks(cut):
    """This video's own tracks, as they lie in DaVinci Resolve."""
    named = [('V6', 'Graphics', 'graphic'), ('V3', 'Words', 'text'), ('V2', 'Pictures', 'clip'), ('V1', 'Speaker', 'cut'), ('A1', 'Voice', 'voice'),
             ('A3', 'Sounds', 'sound'), ('A2', 'Music', 'music')]
    out = []
    for key, name, kind in named:
        got = cut.t['tracks'].get(key) or []
        clips = [[round(c['rec_f'] / FPS, 2), round((c['rec_f'] + c['len_f']) / FPS, 2)] for c in got if c.get('len_f')]
        if clips:
            out.append({'name': name, 'kind': kind, 'clips': clips})
    return out


HERE_WORK = None


def scenes(work, only, stills=False):
    """Draw the scenes: clips into mine/ (or three stills each into <work>/look), and plan.json: which clip on which words."""
    from editkaro import capture
    global HERE_WORK
    HERE_WORK = work
    cut, page = Cut(), work / 'page'
    html = (HERE / 'demo' / 'scenes.html').read_text(encoding='utf-8')
    mine, look = PDIR / 'mine', work / 'look'
    mine.mkdir(exist_ok=True)
    look.mkdir(exist_ok=True)
    jobs, items, all_places = [], [], places(cut)
    for i, p in enumerate(all_places, 1):
        length = p['to'] - p['from']
        if p['name'] in ('KINDS', 'BYE'):                           # the mascot itself
            continue
        f = f'{i:02d}-{p["name"].lower()}' + ('.jpg' if p['name'] == 'HANUMAN' else '.mp4')
        items.append({'id': f'P{len(items) + 1}', 'type': 'broll', 'kind': 'still' if p['name'] == 'HANUMAN' else 'clip', 'mine': f,
                      'anchor': {'line': f"L{p['line']}", 'say': p['say']}, 'lag': 0.0 if p['name'] in ON_WORD else -0.1, 'what': f'EditKaro shows: {p["name"].lower()}',
                      'dur': round(length, 3), 'dur_range': [round(length - 0.05, 3), round(length + 0.05, 3)], 'priority': 1, 'sure': True})
        if p['name'] == 'HANUMAN':
            shutil.copy(page / 'hanuman.jpg', mine / f)
        elif p['name'] == 'PROOF':
            ff('-i', work / 'proof.mp4', '-t', f'{length + 0.3:.3f}', '-an', '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', mine / f)
        elif not only or p['name'] in only:
            h = page / f'{p["name"]}.html'
            h.write_text(html.replace('/*DATA*/{}', json.dumps(data(cut, p))), encoding='utf-8')
            jobs.append({'name': p['name'], 'page': str(h), 'out': str(look / p['name']) if stills else str(mine / f), 'frames': math.ceil((length + 0.2) * FPS),
                         **({'stills': [round(length * x, 2) for x in (0.22, 0.6, 0.93)]} if stills else {})})
    (PDIR / 'plan.json').write_text(json.dumps({'version': 1, 'items': items}, indent=1), encoding='utf-8')
    eng, why = capture.engine()
    if not eng:
        sys.exit(why)
    job = work / 'job.json'
    job.write_text(json.dumps({'puppeteer': eng['puppeteer'], 'browser': eng['browser'], 'fps': FPS, 'hands': 3, 'scenes': jobs}), encoding='utf-8')
    for p in all_places:
        print(f"{p['name']:9} L{p['line']:<3} {p['from']:6.2f} -> {p['to']:6.2f}  {p['to'] - p['from']:5.2f} s  {p['cues']}")
    subprocess.run([eng['node'], str(HERE / 'demo' / 'frames.mjs'), str(job)], check=True)


# ---------------------------------------------------------------- for the README

MOMENTS_GIF = [(2.2, 1.3), (19.4, 1.5), (25.0, 1.3), (31.1, 1.1), (35.6, 1.5), (45.7, 1.2), (48.4, 1.1), (52.3, 1.4), (63.7, 1.6), (73.6, 1.4), (79.5, 1.3),
               (82.6, 1.2)]                                         # the demo in 16 silent seconds: (from, seconds) in the finished video
KINDS_GIF = {'gaming': ('12-game.mp4', 1.2, 5.0), 'tutorial': ('13-tutorial.mp4', 0.0, 5.6), 'podcast': ('14-podcast.mp4', 0.0, 2.9)}


def gif(inputs, chain, name, colors=96, fps=10, width=800):
    ff(*inputs, '-filter_complex', f'{chain}fps={fps},scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors={colors}:stats_mode=diff[p];'
       '[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle', HERE / f'{name}.gif')
    print(f'{name}.gif', round((HERE / f'{name}.gif').stat().st_size / 1e6, 1), 'MB')


def finish(work):
    """docs/media/demo.mp4 (under GitHub's 10 MB for a video), demo.gif (its best moments, silent) and a GIF per kind of video."""
    src = PDIR / 'preview.mp4'
    common = ['-c:v', 'libx264', '-preset', 'slow', '-tune', 'animation', '-b:v', '690k', '-maxrate', '2600k', '-bufsize', '5200k', '-pix_fmt', 'yuv420p',
              '-passlogfile', str(work / 'pass')]
    ff('-i', src, *common, '-pass', '1', '-an', '-f', 'null', '-')
    ff('-i', src, *common, '-pass', '2', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', '-map_metadata', '-1', HERE / 'demo.mp4')
    gifs()


def gifs():
    src = PDIR / 'preview.mp4'
    cuts = ''.join(f'[0:v]trim={a}:{a + s},setpts=PTS-STARTPTS[c{i}];' for i, (a, s) in enumerate(MOMENTS_GIF))
    gif(['-i', src], cuts + ''.join(f'[c{i}]' for i in range(len(MOMENTS_GIF))) + f'concat=n={len(MOMENTS_GIF)}:v=1:a=0,', 'demo')
    for name, (f, a, s) in KINDS_GIF.items():
        gif(['-ss', a, '-t', s, '-i', PDIR / 'mine' / f], '[0:v]', name)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('step', choices=('voice', 'raw', 'assets', 'board', 'scenes', 'look', 'finish', 'gifs'))
    ap.add_argument('only', nargs='*')
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    if a.step == 'voice':
        voice(a.work)
        sys.exit()
    sys.path.insert(0, str(ROOT))
    if a.step == 'raw':
        raw(a.work, a.out or a.work)
    elif a.step == 'assets':
        assets(a.work)
    elif a.step == 'board':
        sys.path.insert(0, str(HERE))
        import make_demos
        board(a.work, make_demos)
    elif a.step == 'finish':
        finish(a.work)
    elif a.step == 'gifs':
        gifs()
    else:
        scenes(a.work, set(a.only), a.step == 'look')
