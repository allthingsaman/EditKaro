"""Makes EditKaro's demo video (26 Dec 2026, the owner's wish: his own voice, the way he talks; real moments of his finished videos; every
feature; the coming desktop app; "go give it a star"). EditKaro puts it together itself: the raw recording has mistakes on purpose, and the
clean cut, the pictures at their words, the music under the voice, the sounds and the saved video come from its own commands. Only the
pictures (docs/media/demo/scenes.html) are drawn here.

    <work>/voice/his/<name>.wav     every line of LINES, spoken (a computer copy of the owner's voice, made with his yes, on his computer:
                                    Maya 2 Native, Apache-2.0; the model and his voice samples are never in this repo)
    <work>/voice/words.json         when each word is said in it ([[from, to], ...] per line)
    <work>/music-long.wav           the music, made long enough where it repeats itself (docs/media/demo/LICENCES.md)
  from the repo, with .venv/Scripts/python:
    docs/media/make_demo_video.py raw --work <work> --out <folder>       raw.mp4: the mascot says every line, mistakes and all
    python run.py ingest <folder>/raw.mp4 --name editkaro-demo ; takes ; (Claude decides: cut.json) ; cut
    docs/media/make_demo_video.py assets --work <work>                   the moments of his videos as pictures, his waveform, the page
    docs/media/make_demo_video.py look --work <work> [hook cut ...]      stills of the scenes first (quick)
    docs/media/make_demo_video.py scenes --work <work> [hook cut ...]    the scenes as clips in output/editkaro-demo/mine/, and plan.json
    docs/media/make_demo_video.py sounds --work <work>                   polish.json: the music, and a sound on what lands
    python run.py broll editkaro-demo ; docs/media/make_demo_video.py build --work <work> ; python run.py render editkaro-demo --anyway
    docs/media/make_demo_video.py finish --work <work>                   docs/media/demo.mp4 (small enough for GitHub) and the README's GIFs

Whose is what: docs/media/demo/LICENCES.md.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAME, FPS, SR = 'editkaro-demo', 30, 48000
PDIR = ROOT / 'output' / NAME
REVIEW = 'doomsday-review'                              # the owner's finished review: its moments, its cuts, its scores
LEAD = 0.45

# (name, what is said, the same words as they are written on screen ("~": belongs to the word before), the silence after it, for a mistake
# on purpose: its kind). Written the way he talks in his review.
LINES = [
    ('h1', 'यार, वीडियो बनाने में मज़ा आता है। पर एडिटिंग? पूरा वीकेंड खा जाती है!', 'Yaar, video banane mein maza aata hai. Par editing? Poora weekend kha jaati hai!', .30),
    ('h2', 'तो मैंने, अपना एडिटर ही बना दिया।', 'To maine, apna editor hi bana diya.', 1.9),
    ('hello-x', 'तो गाइज़, ये है', '', 1.2, 'broken'),
    ('hello', 'तो गाइज़, ये है, एडिट करो! आपका अपना वीडियो एडिटर, आपके ही कंप्यूटर पर।', 'To guys, ye hai, EditKaro! ~ Aapka apna video editor, aapke hi computer par.', .5),
    ('how', 'आप बस कैमरा चालू करो, और बोलते जाओ। फिर क्लौड को लिखो, एडिट द होल वीडियो। बस, इतना ही!', 'Aap bas camera chaalu karo, aur bolte jao. Phir Claude ko likho: edit the whole video. Bas, itna hi!', .6),
    ('cut', 'सबसे पहले, गलतियाँ साफ़। एक लाइन तीन बार बोली? कोई टेंशन नहीं यार। आखिरी वाली रहेगी, बाकी सब कट।', 'Sabse pehle, galtiyan saaf. Ek line teen baar boli? Koi tension nahin yaar. Aakhiri waali rahegi, baaki sab cut.', .4),
    ('cut2', 'मैंने चौबीस मिनट रिकॉर्ड किया। इसने, सोलह मिनट का शानदार वीडियो बना दिया।', 'Maine 24 minute record kiya. Isne, 16 minute ka shaandaar video bana diya.', .6),
    ('plan', 'और ये मनमानी नहीं करता भाई। पहले पूरा प्लान दिखाता है। आप हाँ बोलो, तभी आगे।', 'Aur ye manmaani nahin karta bhai. Pehle poora plan dikhata hai. Aap haan bolo, tabhi aage.', .6),
    ('hook', 'फिर बनता है, आपका ट्रेलर! सबसे तगड़ी लाइनें, सबसे आगे। ब्लैक एंड व्हाइट, कमिंग अप, और टीवी वाली बीप!', 'Phir banta hai, aapka trailer! Sabse tagdi lines, sabse aage. Black & white, coming up, aur TV waali beep!', 1.0),
    ('broll', 'अब आप बस नाम लो, और वो स्क्रीन पर हाज़िर! ये देखो।', 'Ab aap bas naam lo, aur wo screen par haazir! Ye dekho.', .35),
    ('REAL', None, 'Aap Cyclops dekhenge, Thor dekhenge, Scott Lang dekhenge, apna Steve Rogers.', .5),
    ('lib', 'और ये कुछ भूलता नहीं है। हर क्लिप याद है। कौन सी फिल्म, कौन सा कैरेक्टर, क्या सीन चल रहा है।', 'Aur ye kuch bhoolta nahin hai. Har clip yaad hai. Kaun si film, kaun sa character, kya scene chal raha hai.', .35),
    ('lib2', 'अगले वीडियो में, अपना थॉर फिर आया? सीधा लाइब्रेरी से!', 'Agle video mein, apna Thor phir aaya? Seedha library se!', .6),
    ('proof', 'आपने कोई नंबर बोला, और लोग बोले, सबूत दो? ये लो भाई! असली पेज, असली लाइन।', 'Aapne koi number bola, aur log bole, saboot do? Ye lo bhai! Asli page, asli line.', 1.0),
    ('polish', 'फिर आती है पॉलिश। शब्द आपके पीछे, ग्राफिक्स, ज़ूम, साउंड, फुल माहौल! हाथों से दिल बनाओ, तो स्क्रीन पर भी दिल!', 'Phir aati hai polish. Shabd aapke peechhe, graphics, zoom, sound, full mahaul! Haathon se dil banao, to screen par bhi dil!', .6),
    ('blur-x', 'पीछे प्लेन बैकग्राउंड', '', 1.2, 'broken'),
    ('blur', 'पीछे प्लेन बैकग्राउंड नहीं है? कोई बात नहीं! बस हाँ बोलो, और पूरा फोकस आप पर।', 'Peechhe plain background nahin hai? Koi baat nahin! Bas haan bolo, aur poora focus aap par.', .7),
    ('game', 'और गेमर लोग, आप कहाँ चले? घंटों की स्ट्रीम दो, दस मिनट का मसाला लो।', 'Aur gamer log, aap kahan chale? Ghanton ki stream do, 10 minute ka masala lo.', .4),
    ('game2', 'और जहाँ गेम ओवर हुआ, वहाँ आपका रिएक्शन बड़ा!', 'Aur jahan game over hua, wahan aapka reaction bada!', .9),
    ('tut', 'ट्यूटोरियल में, स्क्रीन भी, और आप भी। फोन नंबर, अपने आप धुंधला। वरना लोग कॉल कर देंगे यार!', 'Tutorial mein, screen bhi, aur aap bhi. Phone number, apne aap dhundhla. Varna log call kar denge yaar!', .5),
    ('pod', 'पॉडकास्ट में, जो बोले, वही दिखे। सिंपल!', 'Podcast mein, jo bole, wahi dikhe. Simple!', .6),
    ('wall', 'और भी बहुत कुछ है भाई! लंबा वीडियो छोटा, आवाज़ साफ़, कैप्शन, टीज़र, टाइटल, सब!', 'Aur bhi bahut kuch hai bhai! Lamba video chhota, aawaaz saaf, captions, teaser, title, sab!', .9),
    ('critic', 'फिर आता है, एक सख्त क्रिटिक। साढ़े नौ से कम नंबर? वापस भेज देता है। बिल्कुल, स्कूल वाले सर की तरह!', 'Phir aata hai, ek sakht critic. 9.5 ~ se kam number? Wapas bhej deta hai. Bilkul, school waale sir ki tarah!', .6),
    ('resolve', 'और आखिर में, सब कुछ डाविंची रिज़ॉल्व में। एक एक कट, आपके हाथ में। मालिक तो आप ही हो!', 'Aur aakhir mein, sab kuch DaVinci Resolve mein. Ek ek cut, aapke haath mein. Maalik to aap hi ho!', .6),
    ('free', 'आठ जीबी रैम वाला कंप्यूटर भी चलेगा। और कितने का है? फ्री है भाई! ओपन सोर्स।', '8 GB RAM waala computer bhi chalega. Aur kitne ka hai? Free hai bhai! Open source.', .7),
    ('soon', 'और जल्दी आ रहा है, इसका डेस्कटॉप ऐप। वीडियो डालो, और चाय पियो। लिख के ले लो!', 'Aur jaldi aa raha hai, iska desktop app. Video daalo, aur chai piyo. Likh ke le lo!', .7),
    ('star', 'तो गिटहब पर जाओ, एक स्टार तो बनता है यार। पैसे थोड़ी लगते हैं!', 'To GitHub par jao, ek star to banta hai yaar. Paise thodi lagte hain!', .6),
    ('bye', 'रिकॉर्ड आप करो। बाकी सब, एडिट करो!', 'Record aap karo. Baaki sab, EditKaro! ~', 1.6),
]
# the scenes: (name, the lines it lasts, comes in with the slanted bands)
SCENES = [('hook', ['h1', 'h2'], 0), ('title', ['hello'], 0), ('how', ['how'], 0), ('cut', ['cut', 'cut2'], 1), ('plan', ['plan'], 0), ('trailer', ['hook'], 1),
          ('broll', ['broll', 'REAL'], 0), ('library', ['lib', 'lib2'], 1), ('proof', ['proof'], 0), ('polish', ['polish'], 1), ('blur', ['blur'], 0),
          ('game', ['game', 'game2'], 1), ('tutorial', ['tut'], 0), ('podcast', ['pod'], 0), ('wall', ['wall'], 1), ('critic', ['critic'], 0),
          ('resolve', ['resolve'], 1), ('free', ['free'], 0), ('soon', ['soon'], 1), ('star', ['star', 'bye'], 0)]


def ff(*a):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, a)], check=True)


def sound_of(path, *before):
    import numpy as np
    r = subprocess.run(['ffmpeg', '-v', 'error', *map(str, before), '-i', str(path), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def the_edit():
    sys.path.insert(0, str(HERE))
    import make_demos as md
    return md, md.Edit(REVIEW)


# ---------------------------------------------------------------- the raw recording

def raw(work, out):
    """raw.mp4 and said.json: his copied voice line by line, his one real line, and the mascot's mouth."""
    import numpy as np
    sys.path.insert(0, str(ROOT / 'sample'))
    import make_sample as m
    parts, said, t = [np.zeros(int(LEAD * SR), np.float32)], [], LEAD
    for name, text, shown, after, *bad in LINES:
        x = sound_of(work / 'voice' / 'his' / f'{name}.wav')
        x *= 10 ** (-19 / 20) / np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
        said.append({'name': name, 'from': round(t, 3), 'to': round(t + len(x) / SR, 3), **({'kind': bad[0]} if bad else {})})
        quiet = np.random.default_rng(len(said)).normal(0, 10 ** (-68 / 20), int(after * SR)).astype(np.float32)
        parts += [x, quiet]
        t += (len(x) + len(quiet)) / SR
    x = np.concatenate(parts)
    x = (x * min(1.0, 0.89 / np.abs(x).max())).astype(np.float32)
    out.mkdir(parents=True, exist_ok=True)
    x.tofile(out / 'raw.f32')
    m.the_video(x, said, out / 'raw.mp4', crf=22)
    (out / 'raw.f32').unlink()
    (work / 'said.json').write_text(json.dumps(said, indent=1), encoding='utf-8')
    print(out / 'raw.mp4', round(len(x) / SR, 1), 's')


# ---------------------------------------------------------------- what the scenes are made of

def cut_frames(jobs, page):
    """{name: (file, from, seconds, width)} -> page/film/<name>/0001.jpg ..., three at a time."""
    from concurrent.futures import ThreadPoolExecutor

    def one(j):
        name, (src, a, s, w) = j
        out = page / 'film' / name
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        ff('-ss', round(a, 3), '-i', src, '-t', s, '-an', '-vf', f'fps={FPS},scale={w}:-2:flags=lanczos', '-q:v', 3, out / '%04d.jpg')
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(one, jobs.items()))


def moments(work):
    """Every moment of a real video the scenes show."""
    md, e = the_edit()
    old = md.Edit()                                     # his first full edit: the words behind him, the heart
    src = e.project['sources']

    def recorded(t, s, w):                              # a second of the joined recording
        p = [x for x in src if (x.get('offset') or 0) <= t][-1]
        return p['path'], t - (p.get('offset') or 0) + (p.get('in') or 0), s, w
    f = lambda a, s, w=1920: (e.final, a, s, w)
    lib = Path.home() / '.cache' / 'editkaro' / 'assets' / 'yt'
    stream = Path('D:/EditKaro/review-26-dec/1-stream-to-video/1-the-draft-10-minutes.mp4')
    blur = ROOT / 'output' / 'demo-blur' / 'resolve' / 'media' / 'hands.blur.mov'
    out = {'face1': f(140.6, 2.8), 'point': recorded(964.6, 2.6, 1920), 'says': recorded(966.0, 5.2, 1920), 'hulk': (lib / 'dDYb5zJEtuc' / 'piece-142.9-149.9.mp4', 3.0, .9, 1920), 'wolv': f(84.0, .9), 'strange': f(545.7, .9), 'thorfire': f(480.0, .9),
           'doom': (lib / 'Wb8Tq_HD4E8' / 'piece-82.0-87.2.mp4', 1.3, .9, 1920), 'hookreal': f(16.4, 5.4), 'bars': f(27.75, .9), 'names': f(405.7, 6.0), 'badge': f(410.2, 2.4),
           'stat': f(949.4, 2.8), 'love': f(565.2, 2.0), 'game': (stream, 254.0, 7.5, 1920), 'heart': (old.final, 139.4, 3.6, 1920),
           'behind': (old.final, 107.75, 2.4, 1920), 'blur-before': (work / 'blur' / 'hands.mp4', 0, 9.2, 1920), 'blur-after': (blur, 0, 9.2, 1920),
           'punch': (lib / 'uZgEMlnwG-Y' / 'piece-196.3-203.1.mp4', .2, 5.0, 1920), 'thor2': (lib / '-mHaq88BAV4' / 'piece-147.0-152.5.mp4', 1.2, 4.2, 1920),
           'rawcam': recorded(198.3, 6.2, 1400), 'take1': recorded(961.9, 7.2, 960), 'take2': recorded(971.0, 3.8, 960), 'take3': recorded(976.05, 5.3, 960)}
    return out, e


def wall_clips(e, n=20):
    """Clips the review took from the library, small, for the wall behind the Hulk."""
    out, seen = {}, set()
    for c in e.t['tracks']['V2']:
        path = Path(e.t['media'][c['media']]['path'])
        if 'assets' in path.parts and path.suffix == '.mp4' and path.parent.name not in seen and c['len_f'] / 60 > 1.0 and len(out) < n:
            seen.add(path.parent.name)
            out[f'w{len(out):02d}'] = (path, c['src_in'], 2.0, 480)
    return out


def assets(work, only=()):
    import cv2
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / 'sample'))
    import make_sample as m
    from editkaro import graphics
    page = work / 'page'
    (page / 'mascot').mkdir(parents=True, exist_ok=True)
    art = Image.open(HERE / 'mascot.png').convert('RGBA')
    for lv in range(7):
        m.face(art, lv / 6 * 0.95, False).resize((980, 980), Image.LANCZOS).save(page / 'mascot' / f'{lv}.png')
    cv2.imwrite(str(page / 'room.jpg'), m.backdrop(), [cv2.IMWRITE_JPEG_QUALITY, 92])
    for x in (ROOT / 'assets' / 'fonts').glob('*.ttf'):
        shutil.copy(x, page)
    shutil.copy(graphics.HOME / 'node_modules' / 'gsap' / 'dist' / 'gsap.min.js', page)
    shutil.copy(HERE / 'resolve-broll.jpg', page / 'resolve.jpg')
    jobs, e = moments(work)
    jobs.update(wall_clips(e))
    jobs['army'] = (*jobs['w10'][:2], 3.0, 1920)                             # the same clip as in the review, without its title
    if (work / 'proof.mp4').exists():
        jobs['proof'] = (work / 'proof.mp4', 0, 6.0, 1920)
    cut_frames({k: v for k, v in jobs.items() if not only or k in only}, page)
    if only:
        return
    # the storyboard of that review before any clip was searched, as he saw it
    md, _ = the_edit()
    f = ROOT / 'output' / REVIEW / 'storyboard' / 'pre-broll-storyboard.html'
    s = f.read_text(encoding='utf-8').replace('<head>', f'<head><base href="{f.parent.as_uri()}/">', 1).replace('</style>', 'header, .bar, .all { display: none !important; } body { margin: 0; }</style>', 1)
    im = md.page_shot(s, 1150, 7900)
    im.crop((0, 2705, 1150, 7705)).save(page / 'board.png')
    # numbers and shapes of the real edit
    v1 = sorted(((e.joined(p['media'], p['src_in']), e.joined(p['media'], p['src_out'])) for p in e.v1))
    kept = []
    for a, b in v1:
        if kept and a <= kept[-1][1] + 0.02:
            kept[-1][1] = max(kept[-1][1], b)
        else:
            kept.append([a, b])
    env = lambda x, n: [round(float(v), 3) for v in np.clip((lambda q: q / np.percentile(q, 96))(np.array([np.sqrt(np.mean(c ** 2)) for c in np.array_split(x, n)])), 0, 1)]
    end = lambda x: sum(s.get('duration') or 0 for s in x)
    total = e.t['duration'] if isinstance(e.t['duration'], (int, float)) else float(e.t['duration'])
    out = {'pieces': kept, 'raw': end(e.project['sources']), 'out': float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', e.final],
                                                                                 capture_output=True, text=True, check=True).stdout), 'total': total,
           'clips': len(json.loads((ROOT / 'output' / REVIEW / 'resolve' / 'edit.json').read_text(encoding='utf-8'))['clips']),
           'tracks': [[[round(c['rec_f'] / 60, 2), round((c['rec_f'] + c['len_f']) / 60, 2)] for c in e.t['tracks'].get(k) or []] for k in ('V6', 'V3', 'V2', 'V1', 'A1', 'A3', 'V2', 'V1')],
           'takes': [env(sound_of(p, '-ss', a, '-t', s), 70) for p, a, s, _ in (jobs['take1'], jobs['take2'], jobs['take3'])],
           'wave': env(sound_of(e.final), 340), 'hooks': [[.13, .15], [.31, .33], [.47, .49], [.68, .70], [.86, .88]], 'hookShots': ['point', 'love', 'hookreal', 'stat', 'heart'],
           'wall': sorted(k for k in jobs if re.fullmatch(r'w\d\d', k)), 'facts': library_facts(), 'boardH': 5000, 'wasted': 2.8}
    (work / 'facts.json').write_text(json.dumps(out), encoding='utf-8')
    print({k: (v if not isinstance(v, list) else len(v)) for k, v in out.items()})


def library_facts():
    """How much the owner's library holds today (counts only)."""
    import sqlite3
    db = sqlite3.connect(f"file:{(Path.home() / '.cache' / 'editkaro' / 'library.db').as_posix()}?mode=ro", uri=True)
    return [db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('sources', 'moments')]


# ---------------------------------------------------------------- where everything lies in the cut

class Cut:
    """Where every word of LINES plays in the clean cut."""

    def __init__(self, work):
        read = lambda p: json.loads(p.read_text(encoding='utf-8'))
        self.t, self.said, when = read(PDIR / 'timeline.json'), {s['name']: s for s in read(work / 'said.json')}, read(work / 'voice' / 'words.json')
        self.words, self.lines = read(PDIR / 'transcript' / 'words.json'), read(PDIR / 'transcript' / 'sentences.json')
        self.total = self.t['duration']
        self.shown = {}
        for name, text, shown, *_ in LINES:
            got = []
            for w, (a, b) in zip(shown.split(), when.get(name, [])):
                a, b = (self.at(self.said[name]['from'] + x) for x in (a, b))
                if w == '~':
                    got[-1]['b'] = b
                elif w == '&':
                    got[-1]['w'] += ' &'
                    got[-1]['b'] = b
                else:
                    got.append({'w': w, 'a': a, 'b': b})
            self.shown[name] = got

    def at(self, s):
        """The cut's second for a second of the recording (inside a pause that went: where it closed)."""
        best = None
        for p in self.t['tracks']['V1']:
            if p['src_in'] - 0.001 <= s < p['src_out'] + 0.001:
                return p['rec_in'] + s - p['src_in']
            if p['src_in'] > s and (best is None or p['src_in'] < best[0]):
                best = (p['src_in'], p['rec_in'])
        return best[1] if best else self.total

    def anchor(self, t):
        """EditKaro's own words nearest to a second of the cut: (line, three words, that word's second)."""
        best = None
        for ln in self.lines:
            for i in range(ln['i0'], ln['i1'] + 1):
                w = self.words[i]
                if any(p['src_in'] - 0.02 <= w['s'] < p['src_out'] for p in self.t['tracks']['V1']):
                    x = self.at(w['s'])
                    if best is None or abs(x - t) < abs(best[2] - t):
                        best = (f"L{ln['n']}", ' '.join(q['w'].strip('.,?!') for q in self.words[i:min(i + 3, ln['i1'] + 1)]), x)
        return best


def places(cut):
    """[{name, from, to, cues, words}]: each scene from just before its first word until the next one begins."""
    out = []
    for name, lines, wipe in SCENES:
        out.append({'name': name, 'lines': lines, 'wipeIn': bool(wipe), 'from': cut.at(cut.said[lines[0]]['from']) - 0.14})
    out[0]['from'] = 0.0
    for p, q in zip(out, out[1:] + [{'from': cut.total}]):
        p['to'] = q['from']
        p['wipeOut'] = bool(q.get('wipeIn'))
        ws = [w for n in p['lines'] for w in cut.shown[n]]
        p['words'] = [{'w': w['w'], 'a': round(w['a'] - p['from'], 3), 'b': round(w['b'] - p['from'], 3)} for w in ws]
        cues = {}
        for w in p['words']:
            k = 'nine' if w['w'].startswith('9.5') else re.sub(r'[^a-z0-9]', '', w['w'].lower())
            k = k if k not in cues else k + '2'
            cues.setdefault(k, w['a'])
        cues['end'] = p['words'][-1]['b']
        p['cues'] = cues
    return out


def data(cut, p, facts, page):
    n = {d.name: len(list(d.glob('*.jpg'))) for d in (page / 'film').iterdir()}
    d = {'scene': p['name'], 'len': round(p['to'] - p['from'], 3), 'cues': p['cues'], 'words': p['words'], 'n': n, 'wipeIn': p['wipeIn'], 'wipeOut': p['wipeOut'], 'zoomIn': True}
    want = {'hook': ('tracks', 'total', 'clips'), 'cut': ('pieces', 'raw', 'out', 'takes'), 'plan': ('boardH',), 'trailer': ('wave', 'hooks', 'hookShots'), 'library': ('wall', 'facts'),
            'resolve': ('clips',)}
    d.update({k: facts[k] for k in want.get(p['name'], ())})
    if p['name'] == 'broll':                            # his real line starts 0.2 s into the moment "names"
        d['real'] = round(cut.at(cut.said['REAL']['from']) - p['from'] - facts.get('real_lead', 0.2), 3)
    if p['name'] == 'game':
        d['wasted'] = facts['wasted']
    return d


def scenes(work, only, stills=False):
    """Draw the scenes: clips into mine/ (or stills into <work>/look), and plan.json: which clip on which words."""
    sys.path.insert(0, str(ROOT))
    from editkaro import capture
    cut, page = Cut(work), work / 'page'
    facts = json.loads((work / 'facts.json').read_text(encoding='utf-8'))
    html = (HERE / 'demo' / 'scenes.html').read_text(encoding='utf-8')
    mine, look = PDIR / 'mine', work / 'look'
    mine.mkdir(exist_ok=True)
    look.mkdir(exist_ok=True)
    jobs, items = [], []
    for i, p in enumerate(places(cut), 1):
        length, f = p['to'] - p['from'], f'{i:02d}-{p["name"]}.mp4'
        line, say, t = cut.anchor(p['from'] + 0.14)
        items.append({'id': f'P{i}', 'type': 'broll', 'kind': 'clip', 'mine': f, 'anchor': {'line': line, 'say': say}, 'lag': round(p['from'] - t, 3), 'what': f'EditKaro shows: {p["name"]}',
                      'dur': round(length, 3), 'dur_range': [round(length - 0.05, 3), round(length + 0.05, 3)], 'priority': 1, 'sure': True})
        print(f"{p['name']:9} {line:4} {p['from']:7.2f} -> {p['to']:7.2f}  {length:5.2f} s  lag {items[-1]['lag']:+.2f}")
        if only and p['name'] not in only:
            continue
        h = page / f'{p["name"]}.html'
        h.write_text(html.replace('/*DATA*/{}', json.dumps(data(cut, p, facts, page))), encoding='utf-8')
        jobs.append({'name': p['name'], 'page': str(h), 'out': str(look / p['name']) if stills else str(mine / f), 'frames': math.ceil((length + 0.1) * FPS),
                     **({'stills': [round(length * x, 2) for x in (.08, .22, .36, .5, .64, .78, .93)]} if stills else {})})
    (PDIR / 'plan.json').write_text(json.dumps({'version': 1, 'items': items}, indent=1), encoding='utf-8')
    eng, why = capture.engine()
    if not eng:
        sys.exit(why)
    jobs.sort(key=lambda j: -j['frames'])
    (work / 'job.json').write_text(json.dumps({'puppeteer': eng['puppeteer'], 'browser': eng['browser'], 'fps': FPS, 'hands': 4, 'scenes': jobs}), encoding='utf-8')
    subprocess.run([eng['node'], str(HERE / 'demo' / 'frames.mjs'), str(work / 'job.json')], check=True)


# ---------------------------------------------------------------- the music and a sound on what lands

SOUNDS = [('hook', 'editing', 'shock', 'short-bass-hit'), ('hook', 'poora', 'whoosh', ''), ('title', 'ye', 'shock', 'trailer-epic'), ('how', 'phir', 'whoosh', ''), ('cut', 'aakhiri', 'attention', 'service-bell'),
          ('cut', 'baaki', 'fail', 'bass-buzzer'), ('cut', 'isne', 'whoosh', ''), ('plan', 'haan', 'click', ''), ('trailer', 'sabse', 'shock', 'futuristic'), ('broll', 'haazir', 'whoosh', ''),
          ('library', 'scene', 'shock', 'knocking'), ('library', 'seedha', 'whoosh', ''), ('proof', 'ye', 'whoosh', ''), ('polish', 'graphics', 'whoosh', ''), ('polish', 'haathon', 'reveal', 'sparkle'),
          ('blur', 'haan', 'whoosh', ''), ('blur', 'focus', 'click', ''), ('game', 'over', 'fail', 'disappoint'), ('wall', 'aur', 'whoosh', ''), ('critic', 'wapas', 'fail', 'show-wrong'),
          ('critic', 'bilkul', 'reveal', 'tada'), ('resolve', 'ek', 'whoosh', ''), ('free', 'free', 'money', 'coin-win'), ('soon', 'daalo', 'click', ''), ('star', 'star', 'reveal', 'tile-game')]


def bed(work, by, total, first=2.30, bar=16 / 7):
    """The music for this cut: muffled under the opening, silent under the TV beeps, and its beat comes in with the name (first, bar: where
    its bars begin, in seconds)."""
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(work / 'music-long.wav', dtype='float32')
    ff('-i', work / 'music-long.wav', '-af', 'lowpass=f=260,lowpass=f=260,volume=5dB', work / 'music-low.wav')
    low, _ = sf.read(work / 'music-low.wav', dtype='float32')
    out = np.zeros((int((total + .1) * sr), 2), np.float32)

    def put(src, t0, t1, at, fade_in=.01, fade_out=.06):
        n = min(int((t1 - t0) * sr), len(out) - int(t0 * sr), len(src) - int(at * sr))
        a = src[int(at * sr):int(at * sr) + n].copy()
        for k, f in ((int(fade_in * sr), 1), (int(fade_out * sr), -1)):
            r = np.linspace(0, 1, k)[:, None]
            if f > 0:
                a[:k] *= r
            else:
                a[-k:] *= r[::-1]
        out[int(t0 * sr):int(t0 * sr) + n] += a
    name, beep, back = by['title']['from'] + by['title']['cues']['ye'] - .05, by['trailer']['from'] + by['trailer']['cues']['beep'] - .1, by['broll']['from']
    put(low, 0, by['hook']['from'] + by['hook']['cues']['end'] + .3, first, .3)
    start = first + 3 * bar
    put(x, name, beep, start)
    on = start + (back - name)                          # where the music would be by now: go on from the bar nearest to it
    put(x, back, total, first + round((on - first) / bar) * bar, .01, 1.6)
    sf.write(work / 'music.wav', out, sr)
    ff('-i', work / 'music.wav', '-b:a', '256k', work / 'music.mp3')


def sounds(work):
    """polish.json: one music bed, the TV beeps, and a sound where something lands."""
    import numpy as np
    import soundfile as sf
    cut = Cut(work)
    by = {p['name']: p for p in places(cut)}
    bed(work, by, cut.total)
    first, last = cut.anchor(0)[0], cut.anchor(cut.total)[0]
    out = []
    for i, (scene, cue, mood, sound) in enumerate(SOUNDS, 1):
        p = by[scene]
        line, say, _ = cut.anchor(p['from'] + p['cues'][cue])
        file = next((f.name for f in (ROOT / 'sounds' / mood).glob(f'*{sound}*')), None) if sound else None
        out.append({'id': f'S{i:02d}', 'anchor': {'line': line, 'say': say}, 'mood': mood, 'why': f'{scene}: {cue}', 'asked': True, **({'file': file} if file else {})})
    beep = ROOT / 'sounds' / 'demo-beep'
    beep.mkdir(exist_ok=True)
    for k, (scene, start, long) in enumerate((('hook', by['hook']['cues']['end'] + .32, None), ('trailer', by['trailer']['cues']['beep'] - .1, None))):
        p = by[scene]
        t0, t1 = p['from'] + start, p['to']
        line, say, t = cut.anchor(t0 - .5)
        while t > t0:
            line, say, t = cut.anchor(t - .4)
        n, lead = int((t1 - t0) * SR), int((t0 - t) * SR)
        x = np.sin(2 * np.pi * 1000 * np.arange(n) / SR) * 0.5
        x[:240] *= np.linspace(0, 1, 240)
        x[-240:] *= np.linspace(1, 0, 240)
        sf.write(str(beep / f'beep{k}.wav'), np.concatenate([np.zeros(lead), x]).astype(np.float32), SR)
        out.append({'id': f'B{k}', 'anchor': {'line': line, 'say': say}, 'mood': 'demo-beep', 'file': f'beep{k}.wav', 'align': 'start', 'why': 'the TV beep', 'asked': True})
    (ROOT / 'music' / 'demo').mkdir(parents=True, exist_ok=True)
    shutil.copy(work / 'music.mp3', ROOT / 'music' / 'demo' / 'music.mp3')
    (PDIR / 'polish.json').write_text(json.dumps({'version': 1, 'sections': [{'from': first, 'to': last, 'name': 'the whole video', 'music': 'demo'}], 'zooms': [], 'text': [], 'sfx': out,
                                                  'graphics': [], 'transitions': [], 'pip': [], 'effects': [], 'brand': {'logo': False, 'outro': False}, 'notes': ''}, indent=1), encoding='utf-8')
    print(len(out), 'sounds')


def build(work):
    """EditKaro's own steps, with two choices for a short advert: every scene exactly as cut, and the music a little louder than in a review."""
    import os
    (work / 'settings.json').write_text(json.dumps({'clip_edges': False, 'broll_fit': 'as_is'}), encoding='utf-8')
    os.environ['EDITKARO_SETTINGS'] = str(work / 'settings.json')
    from editkaro import broll, polish
    polish.bed_lufs = lambda card: -26.0
    for mod, args in ((broll, ['--place']), (polish, ['--build'])):
        sys.argv = [mod.__name__, NAME, *args]
        mod.main()


# ---------------------------------------------------------------- for the README

# the demo in 19 silent seconds: (from, seconds) in the finished video
GIF = [(10.1, 1.5), (25.0, 1.9), (28.7, 2.0), (35.0, 1.5), (48.9, 2.7), (57.2, 1.4), (68.8, 1.8), (72.9, 1.4), (81.9, 1.6), (91.6, 1.6), (141.6, 2.0)]
KINDS_GIF = {'gaming': (86.8, 6.7), 'tutorial': (93.9, 5.6), 'podcast': (99.7, 3.1)}


def gif(inputs, chain, name, colors=96, fps=10, width=800):
    ff(*inputs, '-filter_complex', f'{chain}fps={fps},scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors={colors}:stats_mode=diff[p];'
       '[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle', HERE / f'{name}.gif')
    print(f'{name}.gif', round((HERE / f'{name}.gif').stat().st_size / 1e6, 1), 'MB')


def finish(work):
    """docs/media/demo.mp4 (under GitHub's 10 MB for a video), demo.gif (its best moments, silent) and a GIF per kind of video."""
    src = PDIR / 'preview.mp4'
    long = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(src)], capture_output=True, text=True, check=True).stdout)
    rate = int(9.55e6 * 8 / long / 1000) - 98           # all of 9.55 MB
    common = ['-vf', 'scale=1280:-2:flags=lanczos', '-c:v', 'libx264', '-preset', 'slower', '-b:v', f'{rate}k', '-maxrate', f'{rate * 4}k', '-bufsize', f'{rate * 8}k', '-pix_fmt', 'yuv420p',
              '-passlogfile', str(work / 'pass')]
    ff('-i', src, *common, '-pass', '1', '-an', '-f', 'null', '-')
    ff('-i', src, *common, '-pass', '2', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', '-map_metadata', '-1', HERE / 'demo.mp4')
    gifs()


def gifs():
    src = PDIR / 'preview.mp4'
    cuts = ''.join(f'[0:v]trim={a}:{a + s},setpts=PTS-STARTPTS[c{i}];' for i, (a, s) in enumerate(GIF))
    gif(['-i', src], cuts + ''.join(f'[c{i}]' for i in range(len(GIF))) + f'concat=n={len(GIF)}:v=1:a=0,hqdn3d=3:2:8:8,', 'demo', colors=128, fps=8, width=720)
    for name, (a, s) in KINDS_GIF.items():
        gif(['-ss', a, '-t', s, '-i', src], '[0:v]hqdn3d=3:2:8:8,', name, colors=80, fps=9, width=720)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('step', choices=('raw', 'assets', 'look', 'scenes', 'sounds', 'build', 'finish', 'gifs'))
    ap.add_argument('only', nargs='*')
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT))
    if a.step == 'raw':
        raw(a.work, a.out or a.work)
    elif a.step == 'assets':
        assets(a.work, set(a.only))
    elif a.step == 'sounds':
        sounds(a.work)
    elif a.step == 'build':
        build(a.work)
    elif a.step == 'finish':
        finish(a.work)
    elif a.step == 'gifs':
        gifs()
    else:
        scenes(a.work, set(a.only), a.step == 'look')
