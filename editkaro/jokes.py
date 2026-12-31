"""Written jokes as real moving graphics (EK-043, his review of 27 Dec 2026: "it simply just pop up with some text with some random font, some black border,
so it look very low level of editing ... we could do really better than that").

A joke is drawn as the thing it talks about: "Blood group: Chai positive" is a lab report with a stamp, "Uber rating: 3 star" a driver's card whose stars
fill, a biker who did nothing gets his framed picture with a garland. Or as good letters: a small line and a big one with light behind them, words on two
slabs of colour, quiet film letters.

    python run.py fun --designs                     every design, what it is for, its words
    python run.py fun --designs <out.jpg>           a sheet of all of them

polish.json, on a "joke", "freeze", "black", "endcard" or "title": "design": "report", "data": {...}. Without "design": letters (LETTERS). Drawn by
assets/jokes (a web page with GSAP) in one hidden browser, the one the moving graphics brought (graphics --setup), all jokes of a video together: about a
second or two each. Without that browser, or with settings.json "text_animations": "simple", textmotion.py and fundraw.py draw the words as before.
"""
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

from .common import ROOT, load_json, rebuild_all, save_json, settings

PAGE = ROOT / 'assets' / 'jokes'
FONTS = ('Archivo.ttf', 'Anton-Regular.ttf', 'InstrumentSerif-Italic.ttf', 'Kalam-Bold.ttf', 'CaveatBrush-Regular.ttf', 'YatraOne-Regular.ttf', 'SpaceMono-Bold.ttf', 'Teko.ttf')
TABS, TIMEOUT = 4, 600
YELLOW = '#FFD60A'

# s: how long by itself · size: its width and height in shares of a 16:9 picture (to find a free place) · at: its usual places · hit: the second its sound belongs
# to (the page measures the real one) · data: its own words ("*" = needed) · what: when · full: it takes the whole picture
DESIGNS = {
    # letters
    'line': {'s': 2.4, 'size': (0.56, 0.2), 'data': 'small, big, hot (the word in colour)', 'what': 'a small line and a big one ("Signal: green. Dimaag: biryani."): when no thing fits'},
    'block': {'s': 2.4, 'size': (0.46, 0.20), 'data': 'small, big', 'what': 'words on two slabs of colour: loud, cheeky, on a busy picture'},
    'dry': {'s': 2.6, 'size': (0.5, 0.12), 'at': ('bottom-low', 'bottom', 'top'), 'data': '', 'what': 'quiet film letters: a dry line on a frozen best frame ("Kanoon se upar")'},
    'slam': {'s': 2.0, 'size': (0.7, 0.36), 'at': ('center',), 'data': 'dim', 'what': 'one or two giant words hit the picture ("KHATAM"), "|" = a new line: a fail, a win, a shout', 'full': True},
    'title': {'s': 2.8, 'size': (1.0, 1.0), 'at': ('center',), 'data': '("kicker" on the entry: the small line)', 'what': 'a new chapter: colour crosses the picture, the name stands on it for a moment: a jump in place or time', 'full': True},
    'place': {'s': 2.6, 'size': (0.7, 0.36), 'at': ('center',), 'data': 'dim 0-1 ("kicker" on the entry: the small line)', 'what': 'the name of a place, a mission or a chapter on the game, which goes on behind it (a title without "design")', 'full': True},
    # paper
    'report': {'s': 3.4, 'size': (0.52, 0.48), 'data': 'rows [["NAAM", "Aap"], ...], stamp (red by itself for FAIL, REJECTED, NAHI ...; or failed true/false), lab, emoji (instead of the cup of tea)', 'what': 'a lab report with a stamp: something about him as if a doctor had measured it'},
    'bill': {'s': 3.6, 'size': (0.38, 0.58), 'data': 'rows* [["Bike", "80,000"], ...], sum ["TOTAL", "3 maut"], head, sub', 'what': 'a bill is printed: what it all cost, the damage, a list that ends in the joke'},
    'note': {'s': 2.6, 'size': (0.42, 0.24), 'data': '', 'what': 'a yellow note stuck on the picture: "Maali ji chhutti par"'},
    'wanted': {'s': 3.0, 'size': (0.33, 0.76), 'data': 'picture*, sub, head', 'what': 'a wanted poster with a face from the game'},
    'sign': {'s': 2.8, 'size': (0.6, 0.3), 'at': ('top', 'center'), 'data': 'sub, colour2', 'what': 'a painted shop sign drops in on chains: a place, a made-up firm ("Jason Constructions Pvt Ltd")'},
    'board': {'s': 3.2, 'size': (0.4, 0.42), 'data': 'curve true (an arc is drawn), sub', 'what': 'chalk on a school board: a formula, a plan, "homework"'},
    'stamp': {'s': 1.9, 'size': (0.38, 0.26), 'data': 'failed false = green', 'what': 'a rubber stamp hits the picture: "REJECTED", "ABSENT"'},
    # framed
    'tribute': {'s': 3.8, 'size': (0.42, 0.72), 'at': ('center',), 'data': 'picture*, sub, head', 'what': 'a framed picture with a garland and two lamps: somebody in the GAME who did nothing and died (never a real person)', 'full': True},
    'award': {'s': 3.2, 'size': (0.41, 0.7), 'data': 'picture*, sub, head', 'what': 'a golden frame, "Employee of the month": praise that is an insult'},
    # from a screen
    'rating': {'s': 3.2, 'size': (0.46, 0.54), 'data': 'stars* 0-5, name, sub, say (a customer\'s line), emoji or picture', 'what': "a driver's card, the stars fill: how he drives, fights, cooks"},
    'news': {'s': 3.4, 'size': (1.0, 0.22), 'at': ('bottom-low',), 'data': 'tag, ticker', 'what': 'breaking news across the bottom: a chaos everybody would report'},
    'phone': {'s': 3.0, 'size': (0.53, 0.33), 'at': ('top', 'top-left'), 'data': 'messages [{"name", "text", "emoji", "time"}] (up to 3) or name', 'what': 'messages drop in: "Mummy: kahan hai tu?"'},
    'call': {'s': 3.2, 'size': (0.54, 0.21), 'at': ('top',), 'data': 'name, sub, in true (somebody rings HIM: a green button too), missed true, emoji or picture', 'what': 'he calls somebody, somebody rings, or 1 missed call'},
    'search': {'s': 3.4, 'size': (0.56, 0.36), 'at': ('top', 'center'), 'data': 'list ["...", "..."], pick', 'what': 'he types it into a search box: what he would never admit'},
    'trophy': {'s': 3.0, 'size': (0.46, 0.17), 'at': ('top', 'bottom'), 'data': 'emoji, small', 'what': "a trophy pops up: an achievement nobody wants"},
    'mission': {'s': 3.0, 'size': (0.80, 0.24), 'at': ('center',), 'data': 'sub, failed true', 'what': 'big golden letters as at the end of a mission: it worked, or it did not', 'full': True},
    'choice': {'s': 3.8, 'size': (0.51, 0.42), 'at': ('left', 'bottom-west', 'center'), 'data': 'options* ["Maafi maango", "Bhaag jao"], pick (0 = the first); on the entry "then": "<the id of a short sound>" = heard as the option is taken', 'what': 'a game asks, he takes the wrong one'},
    'meter': {'s': 2.8, 'size': (0.54, 0.24), 'data': 'value, from, of, unit, stuck true', 'what': 'a bar fills or drains: "Akal: 3%", "Shirt: loading 99%"'},
    'clock': {'s': 2.8, 'size': (0.4, 0.3), 'data': 'seconds, label, fast (seconds it loses)', 'what': 'red digits run down: no time left'},
    'score': {'s': 2.6, 'size': (0.5, 0.18), 'data': 'left, right', 'what': 'a scoreboard: "Bachcha 1 : 0 Main"'},
    'error': {'s': 2.8, 'size': (0.5, 0.38), 'data': 'window, sub, buttons, many true', 'what': 'a computer\'s error window: it does not work, "License: nahi hai"'},
    'navi': {'s': 2.8, 'size': (0.46, 0.22), 'at': ('top',), 'data': 'big ("50 m"), way left/right/back/on', 'what': 'the map\'s green sign: a wrong way, a shortcut through a house'},
    'thought': {'s': 2.4, 'size': (0.4, 0.17), 'data': 'tail ("22%": where its tip is)', 'what': 'a speech bubble for somebody in the picture who says nothing'},
}
LETTERS = {'joke': 'line', 'freeze': 'dry', 'black': 'line', 'endcard': 'line', 'title': 'place'}         # an entry without "design"
KINDS = tuple(LETTERS)
THINGS = tuple(k for k in DESIGNS if k not in ('block', 'title', *LETTERS.values(), 'slam'))      # drawn as something real; the others are letters
NEEDS = {'bill': ('rows',), 'wanted': ('picture',), 'tribute': ('picture',), 'award': ('picture',), 'choice': ('options',)}
_ANSWER = {}


def on():
    """Is the browser here, and does he want moving texts?"""
    from . import textmotion
    if textmotion.simple():
        return False
    if 'ready' not in _ANSWER:
        from . import capture
        _ANSWER['ready'] = capture.engine()[0]
    return bool(_ANSWER['ready'])


def design_of(j):
    """The design an entry is drawn in, or None (drawn as before: an old plan's own "motion"/"style" without "design" counts as letters too)."""
    if j.get('kind') not in KINDS or not j.get('text') or not on():
        return None
    d = j.get('design')
    if d == 'plain':                                        # (the way back for one text)
        return None
    if d in DESIGNS:
        return d
    if j.get('kind') == 'title' and j.get('bars'):          # (the film bars that close behind a title are textmotion's)
        return None
    return LETTERS[j['kind']]


# ... and where its sound falls before anything is drawn (assets/jokes/jokes.js, "hit"; the ones that depend on the words are in usual_hit)
HITS = {'dry': 0.2, 'title': 0.45, 'place': 0.42, 'report': 1.12, 'news': 0.42, 'tribute': 0.3, 'phone': 0.16, 'trophy': 0.14, 'mission': 0.2, 'note': 0.23, 'wanted': 0.25, 'award': 0.3, 'sign': 0.42,
        'board': 0.42, 'stamp': 0.21, 'meter': 1.155, 'clock': 0.3, 'call': 0.2, 'score': 0.55, 'error': 0.1, 'navi': 0.25, 'thought': 0.14}


def usual_hit(j):
    """The second at which a joke's sound falls, known before it is drawn (the drawing measures the real one). 0 = with its beginning."""
    d = design_of(j)
    if d is None:
        return 0.0
    data, text = j.get('data') or {}, str(j.get('text') or '')
    if d == 'bill':
        n = 1 + len((data.get('rows') or [])[:6])
        return round(0.24 + n * min(0.26, 1.2 / n), 3)
    if d == 'search':
        return round(0.28 + min(1.1, 0.05 * len(text)), 3)
    if d == 'slam':
        return round(0.27 + 0.26 * text.count('|'), 3)
    if d == 'rating':
        n = re.search(r'\d+(?:[.,]\d+)?', str(data.get('stars') or text))
        return round(0.4 + 0.1 * max(0, -int(-float(n[0].replace(',', '.')) // 1) - 1), 3) if n else 0.4
    if d == 'choice':
        n = len((data.get('options') or [])[:4])
        return round(max(0.8 + 0.09 * n, min(float(j.get('s') or DESIGNS[d]['s']) - 1.2, 0.6 + 0.5 * n)), 3)
    return HITS.get(d, 0.3)                                 # (letters: a small line first, then the big one)


def problems_of(j):
    """What is wrong with an entry's design, in words ([] = nothing)."""
    d, data, out = j.get('design'), j.get('data'), []
    if d is None and data is None:
        return out
    if d is not None and d != 'plain' and d not in DESIGNS:
        return [f'"design": "{d}" is not one of {", ".join(DESIGNS)}']
    if data is not None and not isinstance(data, dict):
        return ['"data" is a list of names and words: {"stamp": "Confirmed"}']
    for k in NEEDS.get(d, ()):
        if not (data or {}).get(k):
            out.append(f'the design "{d}" needs "data": {{"{k}": ...}}' + (' ({"box": [x, y, width, height]} in shares of the picture, "at": seconds from the joke)' if k == 'picture' else ''))
    p = (data or {}).get('picture')
    if p and not (isinstance(p, dict) and isinstance(p.get('box'), (list, tuple)) and len(p['box']) == 4 and all(isinstance(v, (int, float)) for v in p['box'])
                  and 0 <= p['box'][0] < p['box'][0] + p['box'][2] <= 1.001 and 0 <= p['box'][1] < p['box'][1] + p['box'][3] <= 1.001):
        out.append('"picture": {"box": [x, y, width, height]} in shares of the picture (0 to 1), "at": seconds from the joke (-0.5)')
    return out


def size(j, W, H):
    """(width, height) in shares of what a design covers, to find a free place for it."""
    w, h = DESIGNS[design_of(j)]['size']
    k = min(W, H) / 1080 * 1920 / W                         # (a narrower picture: the same thing takes more of its width)
    return min(0.96, w * k), min(0.96, h * (min(W, H) / H))


REFUSED = re.compile(r'\b(fail\w*|reject\w*|refused?|denied|absent|cancel\w*|expired|banned?|galat|gayab|khatam|nahi|nahin|no|zero|illegal|nakli|fake)\b|नहीं|फेल|ग़?लत', re.I)      # a stamp that says no is red
PASSED = re.compile(r'\b(pass|passed|paas)\b|पास', re.I)


def job_of(j, place, picture=None):
    """What the page is told of one entry. place: (cx, cy); picture: a file with the piece of the game it shows."""
    d = design_of(j)
    data = {k: v for k, v in (j.get('data') or {}).items() if k != 'picture'}
    if picture:
        data['picture'] = Path(picture).resolve().as_uri()
    if d == 'report':
        said = str(data.get('stamp') or '')
        if REFUSED.search(said):
            data.setdefault('failed', True)
        elif PASSED.search(said) or PASSED.search(str(j['text'])):
            data.setdefault('failed', False)                                  # (the result is green too)
    w, h = DESIGNS[d]['size']
    alone = j.get('kind') in ('black', 'endcard') and (d in ('line', 'block') or (w <= 0.62 and h <= 0.3))      # (nothing else is on that picture: a small card is drawn larger)
    large = {'small': 0.8, 'large': 1.25}.get(j.get('size'), 1.0) * (1.4 if alone else 1.0)
    return {'id': j['id'], 'design': d, 'text': str(j['text']), 'kicker': j.get('kicker') or '', 'motion': j.get('motion') or '', 'data': data, 'dur': round(float(j['s']), 3),
            'cx': round(float(place[0]), 4), 'cy': round(float(place[1]), 4), 'large': large, 'max_w': 0.86 if alone and d in ('line', 'block') else round(min(0.9, (0.62 if d in ('line', 'block') else 0.78) * large), 3),
            'colour': j['colour'] if str(j.get('colour') or '').startswith('#') else YELLOW, **({'alone': True} if alone and d not in ('line', 'block') else {})}      # (alone: not larger in a vertical video, it is as wide as the picture already)


def signature(job, W, H, fps):
    h = hashlib.md5(json.dumps([{k: v for k, v in job.items() if k != 'id'}, W, H, str(fps)], sort_keys=True, ensure_ascii=False, default=str).encode())
    for f in [PAGE / 'jokes.html', PAGE / 'jokes.js', PAGE / 'draw.mjs'] + [ROOT / 'assets' / 'fonts' / x for x in FONTS]:
        h.update(f.read_bytes() if f.suffix != '.ttf' else str(f.stat().st_size).encode())
    if (p := job['data'].get('picture')):
        from urllib.parse import unquote, urlparse
        from urllib.request import url2pathname
        h.update(Path(url2pathname(unquote(urlparse(p).path))).read_bytes())
    return h.hexdigest()[:16]


def draw(jobs, folder, W, H, fps):
    """Draws the jobs of a video that aren't drawn yet, all in one browser. -> {id: {'shots': folder, 'region', 'at': [shot of each frame], 'hit'} or {'problem'}}"""
    from . import capture, graphics
    folder, out, todo = Path(folder), {}, []
    for j in jobs:
        d = folder / f"{j['id']}-{signature(j, W, H, fps)[:10]}"
        old = load_json(d / 'made.json', None)
        if old and not rebuild_all():
            out[j['id']] = {**old, 'folder': str(d)}
            continue
        shutil.rmtree(d, ignore_errors=True)
        todo.append({**j, 'out': str(d)})
    if not todo:
        return out
    eng, how = capture.engine()
    if not eng:
        return {**out, **{j['id']: {'problem': how} for j in todo}}
    with tempfile.TemporaryDirectory(prefix='editkaro-jokes-') as tmp:
        save_json(Path(tmp) / 'job.json', {'jokes': todo, 'W': W, 'H': H, 'fps': float(fps), 'tabs': TABS, 'page': str(PAGE / 'jokes.html'), 'out': str(Path(tmp) / 'answer.json'),
                                           'gsap': str(graphics.HOME / 'node_modules' / 'gsap' / 'dist' / 'gsap.min.js'), 'puppeteer': eng['puppeteer'], 'browser': eng['browser']})
        try:
            r = subprocess.run([eng['node'], str(PAGE / 'draw.mjs'), str(Path(tmp) / 'job.json')], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=TIMEOUT, env=graphics.env())
            got, why = load_json(Path(tmp) / 'answer.json', None), (r.stderr.strip().splitlines() or ['no answer'])[-1][:200]
        except subprocess.TimeoutExpired:
            got, why = None, 'it took too long'
    for j in todo:
        g = (got or {}).get(j['id']) or {'problem': why}
        if not g.get('problem'):
            save_json(Path(j['out']) / 'made.json', {'region': g['region'], 'at': g['shots'], 'hit': g['hit'], 'small': g.get('small')})
            g = {**load_json(Path(j['out']) / 'made.json'), 'folder': j['out']}
        out[j['id']] = g
    return out


def shots(drawn):
    """The pictures of a drawn joke, frame by frame: (RGBA piece, x, y); the same array again while nothing moves."""
    import cv2
    x, y, _, _ = (int(v) for v in drawn['region'])
    last, pic = None, None
    for k in drawn['at']:
        if k != last:
            data = np.frombuffer((Path(drawn['folder']) / f's_{k:05d}.png').read_bytes(), np.uint8)
            pic, last = cv2.cvtColor(cv2.imdecode(data, cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA), k
        yield pic, x, y


def pages(drawn, W, H):
    """The see-through pages of the whole picture (fundraw.make writes them for V6)."""
    last, page = None, None
    for pic, x, y in shots(drawn):
        if pic is not last:
            page, last = np.zeros((H, W, 4), np.uint8), pic
            h, w = min(pic.shape[0], H - y), min(pic.shape[1], W - x)
            page[y:y + h, x:x + w] = pic[:h, :w]
        yield page


def over(pictures, drawn, W, H):
    """The joke on moving or standing pictures (a stop): RGB pages in, RGB pages out."""
    for page, (pic, x, y) in zip(pictures, shots(drawn)):
        h, w = min(pic.shape[0], H - y), min(pic.shape[1], W - x)
        out = page.copy()
        a = pic[:h, :w, 3:].astype(np.uint16)
        out[y:y + h, x:x + w] = ((pic[:h, :w, :3] * a + out[y:y + h, x:x + w] * (255 - a)) // 255).astype(np.uint8)
        yield out


def lines():
    """For the editor's input: every design with its words, one line each."""
    return ['TEXTS THAT ARE A THING ("design" and "data" on a joke, freeze, black or endcard; he, on 27 Dec 2026: a text that only pops up "look very low level of editing"). First ask what the joke talks '
            'about, and draw THAT; letters alone only when nothing fits. The text stays short: the thing tells the rest. Not the same design twice in a row, a running joke keeps its own:'] + [
        f"  {k}{' (the whole picture)' if d.get('full') else ''}, {d['s']:.1f} s: {d['what']}{'; data: ' + d['data'] if d['data'] else ''}" for k, d in DESIGNS.items()] + [
        '  "picture": {"box": [x, y, width, height], "at": -0.4} = that piece of the game\'s picture so many seconds from the joke (somebody\'s face or figure, close). "colour": "#..." changes the yellow. "design": "plain" = simple words.']


def letters():
    """EK-048: the same for a video whose written jokes are plain letters (settings "joke_designs", or basic mode)."""
    return ['WRITTEN JOKES ARE PLAIN LETTERS in this video, never drawn as a thing. "design" may be: ' + '; '.join(f"{k}: {DESIGNS[k]['what']}" for k in DESIGNS if k not in THINGS)
            + '. Without "design" the usual one for its kind.']


SAMPLES = [
    ('line', 'Signal: green. Dimaag: biryani.', {}, {}), ('block', 'Plan ki umar: 34 second', {}, {}), ('dry', 'Kanoon se upar', {}, {}), ('slam', 'PLAN|FAIL', {}, {}),
    ('title', 'Jewellery shop', {}, {'kicker': 'Thodi der baad'}), ('place', 'Mission: Pul banao', {}, {'kicker': 'Samundar ke kinare'}), ('report', 'Blood group: Chai positive', {}, {}),
    ('bill', '3 maut', {'head': 'BAG KA BILL', 'rows': [['Bag', '1'], ['Giraftaari', '1'], ['Ghar', 'gaya']], 'sum': ['TOTAL', '3 maut']}, {}), ('note', 'Maali ji chhutti par', {}, {}),
    ('sign', 'Vanar Constructions', {'sub': 'Pul banwaiye · 5 din mein taiyaar'}, {}), ('board', 's = ut + ½at²', {'curve': True}, {}), ('stamp', 'Absent', {}, {}),
    ('rating', 'Driver rating: 3 star', {'stars': 3, 'name': 'Aapka driver', 'sub': 'Trip poori hui, gaadi nahi', 'say': '"Bhai, seat belt kahan thi?"'}, {}),
    ('news', 'Bike wale ne kuch nahi kiya tha', {'ticker': 'Police: humne kuch nahi dekha'}, {}),
    ('phone', 'Kahan hai tu?', {'messages': [{'name': 'Mummy', 'text': 'Kahan hai tu?', 'emoji': '👩'}, {'name': 'Mummy', 'text': 'Kya bola tune?', 'emoji': '👩'}]}, {}),
    ('call', 'Calling: Jambavan', {'emoji': '🐻'}, {}), ('search', 'bina license pul kaise banaye', {'list': ['bina license pul kaise banaye jaldi', 'pul girne par kahan bhaage', 'vakeel near me'], 'pick': 2}, {}),
    ('trophy', 'Sabse lamba raasta', {'small': 'Trophy mil gayi', 'emoji': '🗺️'}, {}), ('mission', 'Mission passed', {'sub': 'Izzat -100'}, {}),
    ('choice', 'Police aa gayi. Ab?', {'options': ['Maafi maango', 'Paise do', 'Bhaag jao'], 'pick': 2}, {}), ('meter', 'Shirt: loading 99%', {'stuck': True}, {}),
    ('clock', 'Exam ke aakhri 5 minute', {'seconds': 300, 'fast': 60}, {}), ('score', 'Bachcha 1 : 0 Main', {}, {}), ('error', 'License: nahi hai', {'sub': 'Phir bhi chalana hai?', 'buttons': ['Nahi', 'Haan']}, {}),
    ('navi', '50 m: Seedha ghar ke andar', {'way': 'on'}, {}), ('thought', 'Maine kya kiya tha?', {}, {})]


WITH_PICTURE = {'tribute': ('Bike Wala', 'Galti: apni lane mein tha'), 'wanted': ('Sone ka hiran', 'Aakhri baar: jungle mein'), 'award': ('Kumbhakaran', '6 mahine chhutti ke baad')}


def sheet(out, picture=None, W=1920, H=1080, fps=30, only=(), folder=None):
    """A contact sheet of the designs (three moments each) over a picture. -> the file"""
    import cv2
    from PIL import Image, ImageDraw, ImageFont
    back = cv2.cvtColor(cv2.resize(cv2.imdecode(np.fromfile(str(picture), np.uint8), cv2.IMREAD_COLOR), (W, H)), cv2.COLOR_BGR2RGB) if picture else np.full((H, W, 3), (72, 96, 120), np.uint8)
    tmp = Path(folder or tempfile.mkdtemp(prefix='editkaro-jokes-sheet-'))
    face = tmp / 'piece.png'
    tmp.mkdir(parents=True, exist_ok=True)
    cv2.imencode('.png', cv2.cvtColor(back[int(.25 * H):int(.75 * H), int(.35 * W):int(.65 * W)], cv2.COLOR_RGB2BGR))[1].tofile(str(face))
    want = [x for x in SAMPLES + [(d, text, {'sub': sub}, {}) for d, (text, sub) in WITH_PICTURE.items()] if not only or x[0] in only]
    todo = [job_of({'id': f'{k:02d}-{d}', 'kind': 'joke', 'design': d, 'text': text, 'data': data, 's': DESIGNS[d]['s'], **more}, (0.42, 0.45) if DESIGNS[d].get('at') != ('bottom-low', 'bottom', 'top') else (0.5, 0.86),
                   face if d in WITH_PICTURE else None) for k, (d, text, data, more) in enumerate(want)]
    got = draw(todo, tmp, W, H, Fraction(fps))
    tw, th = 480, 270
    font = ImageFont.truetype(str(ROOT / 'assets' / 'fonts' / 'Poppins-ExtraBold.ttf'), 17)
    rows, wrong = [], []
    for j in todo:
        g = got[j['id']]
        if g.get('problem'):
            wrong.append(f"{j['design']}: {g['problem']}")
            continue
        n, row = len(g['at']), []
        for s in (min(0.16, g['hit'] * 0.6), g['hit'] + 0.1, j['dur'] * 0.72):
            one = {**g, 'at': [g['at'][min(n - 1, int(s * fps))]]}
            row.append(cv2.resize(next(over([back], one, W, H)), (tw, th), interpolation=cv2.INTER_AREA))
        img = Image.fromarray(np.hstack(row))
        ImageDraw.Draw(img).text((6, 3), f"{j['design']}  (hit {g['hit']} s{', made smaller' if g.get('small') else ''})", font=font, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
        rows.append(np.array(img))
    if rows:
        if len(rows) % 2:
            rows.append(np.zeros_like(rows[0]))
        Image.fromarray(np.vstack([np.hstack(rows[k:k + 2]) for k in range(0, len(rows), 2)])).save(str(out), quality=88)
    return out, wrong
