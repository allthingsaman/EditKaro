"""A real page as a moving clip (EK-025 phase 2): a web page, a page of a PDF, or a picture of yours, with the quoted line
highlighted and its source and date on screen.

    python run.py capture "<link, or the path of a PDF or a picture>" --quote "<the words as the page has them>"
    python run.py capture "<link>"                       which sentences the page has (to choose the quote from)
         --project <name>        into output/<name>/proof/, in that video's size and speed (else 1920x1080, 30 pictures a second)
         --label "The Hindu, 3 Dec 2026"    the source's words on the strip, for a file of your own
         --seconds 6             how long the clip is            --page 3     the PDF's page, when there is no quote
         --plain                 without a quote: the page and its headline, nothing highlighted
         --fresh                 open the page again (else a capture of the last hours is used again)

How: a browser without a window and with an empty profile (assets/capture/page.mjs; the browser the moving graphics use),
or pypdfium2 for a PDF, or the text reader for a picture. **Only what the page really says**: words that are not on it are
not highlighted, and the nearest sentences are named instead. A page that answers "no", asks for money, a login, a robot
check or a yes to its cookies before it can be read is not captured and nothing goes around that: the reason is said in
one line. You can read it yourself? Save it as a PDF and give that file.
"""
import argparse
import datetime
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .common import CACHE, die, load_json, project_dir, save_json

PAGE_JS = Path(__file__).resolve().parents[1] / 'assets' / 'capture' / 'page.mjs'
HOME = CACHE / 'captures'                   # captures outside a project
WIDE, TALL = 1200, 560                      # how wide the browser's page is for a wide video, and for a vertical one when the phone's page is no use
WIDEST = 1400                               # a table whose marked words lie further right gets a page up to this wide
PHONE = 430                                 # EK-031: a vertical video: the page as a phone shows it, and narrower (down to
PHONE_MIN = 300                             # this) until the marked words are as large as the captions
DOC_W = 1000                                # a PDF's page and a picture are this wide in the clip's own units
MARGIN, GAP = 60, 40                        # paper around and between the pages of a PDF
KEEP_H = 12                                 # a capture younger than this many hours is used again
MOST_MB = 80                                # a PDF bigger than this is not fetched
MOST_PAGES, MOST_READ = 600, 12             # pages looked through for the words; pages read by the text reader (a scan)
LONG_QUOTE = 320                            # letters: one or two sentences (fair use: only what the point needs)
SURE = 0.93                                 # how alike the text reader's words must be to the quote (its numbers: exactly)
UA = 'EditKaro (local video editing tool)'
SAVE_AS = 'If you can read it yourself: open it, save it as a PDF (Ctrl+P, "Save as PDF") and give me that file\'s path'

WHY = {'status': 'the site answers "{status}" ({meaning})',
       'paid': 'it is behind a paywall, or for its own members only',
       'login': 'it asks for a login first',
       'robot': 'it asks to prove you are not a robot',
       'cookies': 'it wants a yes to its cookies before it can be read',
       'covered': 'something lies over the text',
       'inside': 'its address is on your own network, not on the internet',
       'slow': 'it did not open in 45 seconds',
       'unreachable': 'it could not be opened ({detail})',
       'broke': 'the browser stopped in it ({detail})',
       'moved': 'the page keeps moving, so its words can\'t be marked at a sure place',
       'no-engine': '{detail}', 'too-big': 'the file is larger than %d MB' % MOST_MB,
       'no-file': 'there is no file at that path', 'bad-file': 'the file could not be read ({detail})',
       'locked': 'the PDF asks for a password'}
MEANING = {401: 'a login is needed', 402: 'it wants to be paid', 403: 'it refuses visitors like me', 404: 'there is no such page',
           410: 'the page is gone', 429: 'too many visits, it asks to wait', 451: 'blocked by law here'}


# ---------------------------------------------------------------- comparing words (page.mjs has the same rules)

LETTERS = ('L', 'M', 'N')
MONEY = '%₹$€£+'


def fold(chars):
    """[(letter, where)] -> the same, without what may differ between the page and the quote: capitals, punctuation, the kind
    of quotes, dashes and spaces, and the commas inside a number."""
    out = []

    def put(c, ref):
        if c != ' ' or (out and out[-1][0] != ' '):
            out.append((c, ref))
    for i, (raw, ref) in enumerate(chars):
        if raw in '\u00ad\u200b\u200c\u200d\u200e\u200f\ufeff\u2060\x02\ufffe':
            continue
        one = unicodedata.normalize('NFKC', raw).lower()
        inside = 0 < i < len(chars) - 1 and chars[i - 1][0].isdigit() and chars[i + 1][0].isdigit()
        if one == ',' and inside:
            continue
        if one == '.' and inside:
            put('.', ref)
            continue
        for c in one:
            if c in MONEY:
                put(' ', ref), put(c, ref), put(' ', ref)
            elif unicodedata.category(c)[0] in LETTERS:
                put(c, ref)
            elif c not in "'’‘`":
                put(' ', ref)
    return out


def plain(text):
    """A text as it is compared: ' the ramayan has 24000 verses '."""
    text = re.sub(r'\[\s*(\d{1,3}|[a-z])\s*\]', ' ', str(text or ''), flags=re.I)       # "[12]" of an encyclopedia
    return ' ' + ''.join(c for c, _ in fold([(c, None) for c in text])).strip() + ' '


def find(chars, quote):
    """Every place of the quote in [(letter, where)] -> [[where, ...]]: the same words in the same order."""
    want = plain(quote)
    if not want.strip():
        return []
    page = fold(chars)
    hay = ' ' + ''.join(c for c, _ in page) + ' '
    out, k = [], hay.find(want)
    while k >= 0:
        out.append([ref for _, ref in page[k:k + len(want) - 2] if ref is not None])
        k = hay.find(want, k + 1)
    return out


def find_tight(chars, quote):
    """The same for a PDF, whose spaces are often lost ("United Statesto"): the quote's letters one after the other, spaces left
    out. Only for a real phrase (3 words, 14 letters), and never in the middle of a number."""
    want = plain(quote).split()
    glued = ''.join(want)
    if len(want) < 3 or len(glued) < 14:
        return []
    page = [(c, ref) for c, ref in fold(chars) if c != ' ']
    hay = ''.join(c for c, _ in page)
    k = hay.find(glued)
    while k >= 0:
        a, b = hay[k - 1:k], hay[k + len(glued):k + len(glued) + 1]
        if not (a.isdigit() and glued[0].isdigit()) and not (b.isdigit() and glued[-1].isdigit()):
            return [[ref for _, ref in page[k:k + len(glued)] if ref is not None]]
        k = hay.find(glued, k + 1)
    return []


def sentences(paragraphs):
    out = []
    for p in paragraphs or []:
        out += [s.strip() for s in re.split(r'(?<=[.!?।])\s+(?=[^\s])', str(p)) if len(s.strip()) > 12]
    return out


def nearest(paragraphs, text, most=3):
    """The sentences of a page that are most like a text (its rare words and its numbers count most) -> [sentence]."""
    want = set(plain(text).split())
    if not want:
        return []
    every = sentences(paragraphs)
    seen = {}
    for s in every:
        for w in set(plain(s).split()):
            seen[w] = seen.get(w, 0) + 1
    scored = []
    for k, s in enumerate(every):
        both = want & set(plain(s).split())
        score = sum((2.0 if w[0].isdigit() else 1.0) / (1 + 0.2 * seen.get(w, 0)) for w in both if len(w) > 2 or w[0].isdigit())
        if score > 0:
            scored.append((-score / (1 + len(s) / 400), k, s))
    return [s for _, _, s in sorted(scored)[:most]]


# ---------------------------------------------------------------- the engine

_BROWSER = {}


def engine():
    """({'node', 'puppeteer', 'browser'}, None) or (None, what to do): the browser the moving graphics brought."""
    from . import graphics
    if _BROWSER:
        return dict(_BROWSER), None
    pup = graphics.HOME / 'node_modules' / 'puppeteer-core' / 'lib' / 'puppeteer' / 'puppeteer-core.js'
    how = 'web pages need the browser of the moving graphics: python run.py graphics --setup'
    if not graphics.node() or not pup.exists():
        return None, how
    try:
        r = subprocess.run([graphics.node(), str(graphics.cli()), 'browser', 'path'], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=60, env=graphics.env())
        path = next((ln.strip() for ln in reversed(r.stdout.splitlines()) if ln.strip() and Path(ln.strip()).is_file()), None)
    except (OSError, subprocess.SubprocessError):
        path = None
    if not path:
        return None, how
    _BROWSER.update(node=graphics.node(), puppeteer=str(pup), browser=path)
    return dict(_BROWSER), None


# ---------------------------------------------------------------- a web page

def caption_share(W, H):
    """How large the captions' letters are (their font size) in widths of the picture: the marked words of a vertical video are at
    least that large."""
    from .captions import letters
    return letters(W, H) / W


def scales(W, H, view_w):
    """(the whole page's pictures, the end's) in pixels for one of the page's own: sharp at the size they are shown."""
    base = W / view_w                                        # (in steps of 0.04: page.mjs joins its screens without a seam)
    most = MOST_SHARP[H > W]
    return round(min(most[0], max(1.0, base * 1.15)) * 25) / 25, round(min(most[1], max(2.0, base * 2.1)) * 25) / 25


MOST_SHARP = {False: (3.0, 6.0), True: (4.0, 8.0)}           # (a narrow page is enlarged more)


def web(url, quote, folder, W, H, local_ok=False, timeout=45000):
    """A web page's capture. For a vertical video: as on a phone; when the phone's page hides the words or lays something over them,
    the computer's page (560 wide or less)."""
    if W >= H:
        return _visit(url, quote, folder, W, H, WIDE, local_ok, timeout)
    got = _visit(url, quote, folder, W, H, PHONE, local_ok, timeout, phone=True)
    if got.get('problem') in ('cookies', 'covered', 'moved') or (quote and not got.get('problem') and not got.get('file') and not got.get('found')):
        for f in Path(folder).glob('*.png'):
            if re.fullmatch(r'(page|last|close|check)-\d\d\.png', f.name):
                f.unlink()
        return _visit(url, quote, folder, W, H, TALL, local_ok, timeout)
    return got


def _visit(url, quote, folder, W, H, view_w, local_ok, timeout, phone=False):
    """A web page -> what page.mjs answers, plus 'file': 'pdf' | 'picture' when the address is one."""
    eng, how = engine()
    if not eng:
        return {'problem': 'no-engine', 'detail': how}
    view_h = int(round(view_w * H / W))
    base, close = scales(W, H, view_w)
    with tempfile.TemporaryDirectory(prefix='editkaro-page-') as tmp:
        job = {'url': url, 'quote': quote or '', 'folder': str(folder), 'out': str(Path(tmp) / 'answer.json'), 'width': view_w,
               'height': view_h, 'scale': base, 'close': close, 'local_ok': local_ok,
               'timeout': timeout, 'phone': phone, 'fit': {'min': PHONE_MIN if H > W else view_w, 'wide': WIDEST, 'share': caption_share(W, H) * 1.05,
                                                           'most': MOST_SHARP[H > W]}, **{k: eng[k] for k in ('puppeteer', 'browser')}}
        save_json(Path(tmp) / 'job.json', job)
        from . import graphics
        try:
            r = subprocess.run([eng['node'], str(PAGE_JS), str(Path(tmp) / 'job.json')], capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=180, env=graphics.env())
        except subprocess.TimeoutExpired:
            return {'problem': 'slow'}
        got = load_json(job['out'], None)
        if got is None:
            return {'problem': 'broke', 'detail': (r.stderr.strip().splitlines() or ['no answer'])[-1][:160]}
    got.update({'doc_h': got.pop('shown_h')} if got.get('shown_h') else {}, w=got.pop('width', None) or view_w)
    if got.get('found') and not got.get('problem') and not marked_right(folder, got['pictures']):
        return {'problem': 'moved'}
    return got


def marked_right(folder, pictures):
    """Are the quoted words really where they were measured? page.mjs takes one more picture of that screen with the browser's
    own mark (magenta) on them: all of it must lie in the measured boxes, and fill them. A marker on the wrong line would be the
    worst thing a proof could do."""
    import cv2
    import numpy as np
    from . import proofclip
    sure = False
    for p in pictures:
        if not p.get('check'):
            continue
        with_mark = proofclip.read(Path(folder) / p['check']).astype(np.int16)
        Path(folder, p.pop('check')).unlink()
        b, g, r = (with_mark[..., k] for k in range(3))
        mark = ((r > 190) & (b > 190) & (g < 110)).astype(np.uint8)
        inside, s = np.zeros_like(mark), p['scale']
        for x, y, w, h in p.pop('words'):
            pad = 0.25 * h
            cv2.rectangle(inside, (int((x - pad) * s), int((y - pad) * s)), (int((x + w + pad) * s), int((y + h + pad) * s)), 1, -1)
            box = mark[max(0, int(y * s)):int((y + h) * s), max(0, int(x * s)):int((x + w) * s)]
            if not box.size or box.mean() < 0.35:
                return False
        if (mark & inside).sum() < 0.97 * mark.sum():
            return False
        sure = True
    return sure


def fetch(url, folder, local_ok=False):
    """A PDF or a picture from the internet -> (its path, None) or (None, problem). Only from the internet, up to MOST_MB."""
    from .proof import check_source

    class Same(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if check_source(newurl, local_ok)[1]:
                raise ValueError('inside')
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    name = re.sub(r'[^\w.-]+', '_', Path(urllib.parse.urlsplit(url).path).name)[-60:] or 'file'
    try:
        req = urllib.request.Request(urllib.parse.quote(url, safe="%/:=&?~#+!$,;'@()*[]"), headers={'User-Agent': UA})
        with urllib.request.build_opener(Same).open(req, timeout=60) as r:
            data = r.read(MOST_MB * 1024 * 1024 + 1)
    except urllib.error.HTTPError as e:
        return None, {'problem': 'status', 'status': e.code}
    except Exception as e:
        return None, {'problem': 'inside'} if str(e) == 'inside' else {'problem': 'unreachable', 'detail': type(e).__name__}
    if len(data) > MOST_MB * 1024 * 1024:
        return None, {'problem': 'too-big'}
    if data[:5] == b'%PDF-' and not name.lower().endswith('.pdf'):
        name += '.pdf'
    path = Path(folder) / name
    path.write_bytes(data)
    return path, None


# ---------------------------------------------------------------- a PDF

def _pdf_letters(text, join):
    """[(letter, its number)] of a PDF's page; join: a word broken at a line's end is one word again."""
    out, k = [], 0
    while k < len(text):
        c = text[k]
        if c in '-\x02\ufffe\u00ad' and k + 1 < len(text) and text[k + 1] in '\r\n':
            k += 1
            while k < len(text) and text[k] in '\r\n':
                k += 1
            if not join:
                out.append((' ', None))
            continue
        out.append((c, k))
        k += 1
    return out


def _pdf_find(tp, quote):
    """The numbers of the letters that say the quote on a PDF's page, or None."""
    from pypdfium2 import raw
    quick = tp.get_text_range()
    for how in (find, find_tight):
        for join in (True, False):
            if how(_pdf_letters(quick, join), quote):       # (letter by letter only where the words are)
                letters = [chr(raw.FPDFText_GetUnicode(tp, k) or 0x200b) for k in range(tp.count_chars())]
                hits = how(_pdf_letters(letters, join), quote)
                if hits:
                    return sorted(set(hits[0]))
    return None


def _lines(boxes):
    """Boxes of letters or words (x, y, w, h), in reading order -> one box per line of text."""
    out = []
    for x, y, w, h in boxes:
        last = out[-1] if out else None
        if last and min(last[1] + last[3], y + h) - max(last[1], y) > 0.3 * min(last[3], h) and x - (last[0] + last[2]) < 4 * max(h, 6):
            x1, y1 = max(last[0] + last[2], x + w), max(last[1] + last[3], y + h)
            last[0], last[1] = min(last[0], x), min(last[1], y)
            last[2], last[3] = x1 - last[0], y1 - last[1]
        else:
            out.append([x, y, w, h])
    return out


def pdf_day(text):
    """"D:20261203101500+05'30'" -> 2026-12-03."""
    m = re.match(r'D?:?(\d{4})(\d\d)(\d\d)', str(text or ''))
    return f'{m[1]}-{m[2]}-{m[3]}' if m and 1980 < int(m[1]) < 2200 and 1 <= int(m[2]) <= 12 and 1 <= int(m[3]) <= 31 else ''


PDF_LOCK = threading.Lock()                 # (the PDF reader's own library works on one page at a time)


def pdf(path, quote, folder, W, H, page_no=None):
    """A PDF -> the same answer as a web page's: its first page, then the page with the words (its number in 'page')."""
    try:
        import pypdfium2 as pdfium
    except ImportError:                                 # updated, but install.py not run again yet
        return {'problem': 'no-engine', 'detail': 'EditKaro\'s PDF reader is not installed yet: python install.py (once), then again'}
    try:
        doc = pdfium.PdfDocument(str(path))
        n = len(doc)
        _ = doc[0]
    except Exception as e:
        return {'problem': 'locked' if 'password' in str(e).lower() else 'bad-file', 'detail': type(e).__name__}
    try:
        got = _pdf(doc, n, quote, folder, W, H, page_no)
        meta = doc.get_metadata_dict(skip_empty=True)
        return {**got, 'title': meta.get('Title') or '', 'published': pdf_day(meta.get('CreationDate')),
                'pages': n, 'site': _printed_from(doc)}
    finally:
        doc.close()


def _printed_from(doc):
    """The address a browser printed on the page's edge when a web page was saved as a PDF -> its site, or ''."""
    page = doc[0]
    tp = page.get_textpage()
    h = page.get_height()
    edges = tp.get_text_bounded(top=h, bottom=h - 40) + ' ' + tp.get_text_bounded(top=40, bottom=0)
    m = re.search(r'https?://([\w.-]+\.\w{2,})', edges)
    return m.group(1).lower().removeprefix('www.') if m else ''


def _pdf(doc, n, quote, folder, W, H, page_no):
    found, paragraphs, empty = None, [], 0
    pages = [page_no - 1] if page_no and page_no <= n else range(min(n, MOST_PAGES))
    for k in pages:
        tp = doc[k].get_textpage()
        text = tp.get_text_range()
        empty += len(text.strip()) < 20
        text = re.sub(r'[\x02\ufffe\u00ad]\r?\n?', '', text)     # (a word broken at a line's end)
        paragraphs += [re.sub(r'\s+', ' ', p) for p in re.split(r'(?:\r?\n\s*){2,}|(?<=[.!?।])\s*\r?\n', text)]
        hit = _pdf_find(tp, quote) if quote else None
        if hit:
            found = (k, hit, tp)
            break
    scan = None
    if quote and not found and empty:                       # pages without letters: a scan, read by the text reader
        for k in list(pages)[:MOST_READ]:
            if len(doc[k].get_textpage().get_text_range().strip()) >= 20:
                continue
            img = doc[k].render(scale=1800 / max(doc[k].get_size())).to_numpy()[:, :, :3]
            lines, words = read_lines(img)
            paragraphs += words
            hit = like(lines, quote)
            if hit:
                scan = (k, hit, img.shape)
                break
    at = found[0] if found else scan[0] if scan else (page_no - 1 if page_no and page_no <= n else 0)
    show = [0] if at == 0 else [0, at]
    y, pictures, lines, heads = MARGIN, [], [], None
    base, close = scales(W, H, (DOC_W + 2 * MARGIN) / 0.9)
    for j, k in enumerate(show):
        pw, ph = doc[k].get_size()
        f = DOC_W / pw
        for name, s in ((f'page-{j:02d}.png', base), *((('close-00.png', close),) if k == at and (found or scan) else ())):
            s = min(s, 9000 / (ph * f))
            doc[k].render(scale=f * s).to_pil().convert('RGB').save(Path(folder) / name)
            pictures.append({'file': name, 'x': MARGIN, 'y': y, 'w': DOC_W, 'h': ph * f, 'scale': s,
                             **({'close': True} if name == 'close-00.png' else {})})
        if k == at and found:
            boxes = []
            for i in found[1]:
                l, b, r, t = found[2].get_charbox(i, loose=True)
                if r > l and t > b:
                    boxes.append((MARGIN + l * f, y + (ph - t) * f, (r - l) * f, (t - b) * f))
            lines = _lines(boxes)
        elif k == at and scan:
            sh, sw = scan[2][:2]
            lines = [[MARGIN + x * DOC_W / sw, y + yy * DOC_W / sw, w * DOC_W / sw, h * DOC_W / sw] for x, yy, w, h in scan[1]]
        y += ph * f + GAP
    out = {'found': bool(lines), 'lines': lines, 'paragraphs': [p for p in paragraphs if len(p) > 12][:4000],
           'w': DOC_W + 2 * MARGIN, 'doc_h': y - GAP + MARGIN, 'pictures': pictures, 'headline': heads, 'page': at + 1,
           'paper': True, 'scan': bool(scan) or (bool(empty) and not found)}
    if lines:
        out.update(font=sorted(b[3] for b in lines)[len(lines) // 2] * 0.8, said=quote)
    return out


# ---------------------------------------------------------------- a picture (and a scanned page)

def read_lines(img):
    """The text reader on a big picture -> ([(words, (x, y, w, h))] in pixels, [words])."""
    from . import vision
    eng = vision.ocr_engine(1920)
    if eng is None:
        return [], []
    res = eng(img)
    boxes, txts = getattr(res, 'boxes', None), getattr(res, 'txts', None)
    out = []
    for b, t in zip(boxes if boxes is not None else [], txts or []):
        xs, ys = [float(p[0]) for p in b], [float(p[1]) for p in b]
        out.append((str(t), (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))))
    out.sort(key=lambda r: (round(r[1][1] / max(8.0, r[1][3])), r[1][0]))
    return out, [t for t, _ in out]


def like(lines, quote):
    """The place of the quote in what the text reader read ([(words, box)]) -> [box] or None. The reader can misread a letter,
    so nearly the same words count, but every number must be exactly the same."""
    want = plain(quote).split()
    toks = [(w, k) for k, (t, _) in enumerate(lines) for w in plain(t).split()]
    if not want or not toks:
        return None
    numbers = [w for w in want if any(c.isdigit() for c in w)]
    best = (0.0, None)
    for size in range(max(1, len(want) - 2), len(want) + 3):
        for a in range(0, len(toks) - size + 1):
            part = [w for w, _ in toks[a:a + size]]
            if [w for w in part if any(c.isdigit() for c in w)] != numbers:
                continue
            r = difflib.SequenceMatcher(None, ''.join(want), ''.join(part), autojunk=False).ratio()
            if r > best[0]:
                best = (r, (a, a + size))
    if best[0] < SURE:
        return None
    a, b = best[1]
    out = []
    for k in sorted({ln for _, ln in toks[a:b]}):            # the part of each line that says it, by its letters
        words = [(i, w) for i, (w, ln) in enumerate(toks) if ln == k]
        every = sum(len(w) + 1 for _, w in words)
        before = sum(len(w) + 1 for i, w in words if i < a)
        mine = sum(len(w) + 1 for i, w in words if a <= i < b)
        x, y, w, h = lines[k][1]
        out.append([x + w * before / every, y, w * mine / every, h])
    return out


def picture(path, quote, folder, W, H):
    """A picture of the owner's (a photo of a form, a screenshot) -> the same answer as a page's."""
    import numpy as np
    from PIL import Image, ImageOps
    try:
        raw = Image.open(path)
        day = str(raw.getexif().get_ifd(0x8769).get(36867) or raw.getexif().get(306) or '')
        img = ImageOps.exif_transpose(raw).convert('RGB')
    except Exception as e:
        return {'problem': 'bad-file', 'detail': type(e).__name__}
    if max(img.size) > 5000:
        img.thumbnail((5000, 5000), Image.LANCZOS)
    img.save(Path(folder) / 'page-00.png')
    f = DOC_W / img.width
    lines, paragraphs, hit = [], [], None
    if quote:
        read, paragraphs = read_lines(np.asarray(img)[:, :, ::-1].copy())
        hit = like(read, quote)
        lines = [[MARGIN + x * f, MARGIN + y * f, w * f, h * f] for x, y, w, h in hit or []]
    m = re.match(r'(\d{4}):(\d\d):(\d\d)', day)
    out = {'found': bool(lines), 'lines': lines, 'paragraphs': paragraphs, 'w': DOC_W + 2 * MARGIN, 'doc_h': img.height * f + 2 * MARGIN,
           'pictures': [{'file': 'page-00.png', 'x': MARGIN, 'y': MARGIN, 'w': DOC_W, 'h': img.height * f, 'scale': 1 / f}],
           'headline': None, 'title': '', 'site': '', 'published': f'{m[1]}-{m[2]}-{m[3]}' if m else '', 'paper': True, 'photo': True}
    if lines:
        out.update(font=sorted(b[3] for b in lines)[len(lines) // 2] * 0.75, said=quote)
    return out


# ---------------------------------------------------------------- any of them

def host_of(url):
    return (urllib.parse.urlsplit(url).hostname or '').lower().removeprefix('www.')


def why(got):
    """A problem in one line of simple words."""
    t = WHY[got['problem']].format(status=got.get('status'), meaning=MEANING.get(got.get('status'), 'it does not show the page'),
                                   detail=got.get('detail') or 'no reason given')
    return t


def take(source, quote='', folder=None, W=1920, H=1080, label='', page_no=None, fresh=False, local_ok=False, about='', any_age=False):
    """The capture of a link, a PDF or a picture -> its record (also in <folder>/capture.json). 'problem' and 'why' when there is
    none; 'found' False and 'near' (the nearest sentences, to the quote and to `about`, the fact) when the words are not there.
    any_age: a good capture of before is used however old it is (its day is on the strip)."""
    from .proof import PDFS, PICTURES, check_source, is_file
    quote = re.sub(r'\s+', ' ', str(quote or '')).strip().strip('"“”').strip()
    src, wrong = check_source(source, local_ok)
    if wrong:
        return {'problem': 'no-file' if 'no file' in wrong else 'bad-source', 'why': wrong, 'source': str(source)}
    sig = hashlib.md5(json.dumps([src, quote, W, H, page_no, _stamp(src), *(['narrow'] if H > W else [])], ensure_ascii=False).encode()).hexdigest()[:8]
    folder = Path(folder or HOME / sig)
    rec_path = folder / 'capture.json'
    old = load_json(rec_path, None)
    if old and old.get('sig') == sig and not old.get('problem') and not fresh and (any_age or _young(old)) and \
            all((folder / p['file']).exists() for p in old.get('pictures') or []):
        if label != old.get('label', ''):
            old['label'] = label
            save_json(rec_path, old)
        return old
    folder.mkdir(parents=True, exist_ok=True)
    for f in folder.glob('*.png'):
        if re.fullmatch(r'(page|last|close|check)-\d\d\.png', f.name):
            f.unlink()
    kind, url, path = 'web', src, None
    if is_file(src):
        url, path = '', Path(src)
        kind = 'pdf' if path.suffix.lower() in PDFS else 'picture' if path.suffix.lower() in PICTURES else 'video'
        got = {}
    else:
        got = web(src, quote, folder, W, H, local_ok)
        if got.get('file'):                                 # the address is a PDF or a picture itself
            kind, url = got['file'], got.get('url') or src
            path, bad = fetch(url, folder, local_ok)
            got = bad or {}
    if not got.get('problem') and kind in ('pdf', 'picture'):
        with PDF_LOCK:
            got = pdf(path, quote, folder, W, H, page_no) if kind == 'pdf' else picture(path, quote, folder, W, H)
    elif kind == 'video':
        got = {'problem': 'bad-file', 'detail': 'a video is shown as it is, not as a page'}
    now = datetime.datetime.now()
    paragraphs = got.pop('paragraphs', None) or []
    rec = {'version': 1, 'sig': sig, 'kind': kind, 'source': src, 'url': (got.get('url') or url) if kind == 'web' else url, 'label': label,
           'quote': quote, 'captured': now.date().isoformat(), 'at': now.isoformat(timespec='seconds'), **{k: v for k, v in got.items() if k not in ('url', 'el')}}
    rec['host'] = host_of(rec['url']) if rec['url'] else ''
    if kind != 'web' and rec['url']:                         # a PDF on a site: the site is what is known for sure
        rec['site'] = ''
    if rec.get('problem'):
        rec['why'] = why(rec)
    elif not rec.get('found'):
        rec['near'] = nearest(paragraphs, f'{quote} {about}'.strip() or rec.get('title') or '', 3)
        rec['read'] = len(paragraphs)
        (folder / 'text.txt').write_text('\n'.join(paragraphs), encoding='utf-8')
    save_json(rec_path, rec)
    return rec


def _stamp(src):
    from .proof import is_file
    if not is_file(src):
        return ''
    st = Path(src).stat()
    return [st.st_size, int(st.st_mtime)]


def _young(rec):
    try:
        return datetime.datetime.now() - datetime.datetime.fromisoformat(rec['at']) < datetime.timedelta(hours=KEEP_H)
    except (KeyError, ValueError):
        return False


def day_words(iso):
    """2026-12-03 -> 3 Dec 2026."""
    try:
        d = datetime.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ''
    return f'{d.day} {d:%b} {d.year}'


def strip_words(rec):
    """(who, when) for the strip that stays on screen: the source's name and address, and its dates."""
    host, site = rec.get('host') or '', re.sub(r'\s+', ' ', str(rec.get('site') or '')).strip()
    if rec.get('label'):
        who = rec['label'] + (f'  ·  {host}' if host and host not in rec['label'].lower() else '')
    elif host:
        who = f'{site}  ·  {host}' if site and site.lower() not in (host, 'www.' + host) else host
    else:
        name = site or rec.get('title') or ''
        who = name if name and not rec.get('photo') else 'My own photo' if rec.get('photo') else 'My own copy'
    dates = []
    if rec.get('kind') == 'pdf' and (rec.get('pages') or 1) > 1:
        dates.append(f"Page {rec.get('page')} of {rec.get('pages')}")
    a, b = str(rec.get('published') or '')[:10], str(rec.get('updated') or '')[:10]
    if b and (not a or b[:4] > a[:4]):                       # (an encyclopedia: begun in 2001, last changed this week)
        dates.append(f'Updated {day_words(b)}')
    elif a:
        dates.append(('Photo of ' if rec.get('photo') else 'PDF made ' if rec.get('kind') == 'pdf' else 'Published ') + day_words(a))
    if rec.get('url'):
        dates.append(f"Captured {day_words(rec.get('captured'))}")
    return who[:90], '  ·  '.join(d for d in dates if d)


def told(rec, name=''):
    """What came out, in the lines the command prints."""
    who, when = strip_words(rec) if not rec.get('problem') else ('', '')
    if rec.get('problem'):
        said = re.sub(r'\s+', ' ', str(rec.get('over') or '')).strip()
        words = f' (it says: "{said[:80]}")' if said else ''
        out = [f"!! not captured: {rec['why']}{words}. {name or rec['source']}"]
        if rec['problem'] in ('paid', 'login', 'robot', 'cookies', 'covered', 'status', 'slow', 'broke', 'moved') and rec.get('status') not in (404, 410):
            out.append(f'   {SAVE_AS}')
        return out
    out = [f"-> {who}  |  {when or 'no date on it'}" + (f"  |  \"{rec['title']}\"" if rec.get('title') else '')]
    if rec.get('photo'):
        out.append('   NOTE look at it once before it goes in: no phone number, ID number or address of anybody should be readable')
    if rec.get('found'):
        out.append(f"   the words are there{' (page ' + str(rec['page']) + ')' if rec.get('page') else ''}: \"{rec.get('said') or rec['quote']}\"")
        if len(rec['quote']) > LONG_QUOTE:
            out.append(f"   NOTE the quote is {len(rec['quote'])} letters long: one or two sentences are enough, and fairer to the source")
    else:
        if rec['quote']:
            out.append(f"!! these words are not on the page, so nothing is highlighted: \"{rec['quote']}\"")
        if rec.get('scan') or rec.get('photo'):
            out.append('   (its words were read from the picture: a blurred or handwritten word can be missed)' if rec['quote'] else '')
        if rec.get('near'):
            out.append('   the nearest sentences on it:' if rec['quote'] else '   some of its sentences (choose the one that says it):')
            out += [f'     - "{s[:300]}"' for s in rec['near']]
    return [ln for ln in out if ln]


def main():
    from fractions import Fraction
    from . import proofclip
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', help='a web address, or the path of a PDF or a picture')
    ap.add_argument('--quote', default='', help='the words to highlight, as the page has them')
    ap.add_argument('--project', default=None)
    ap.add_argument('--label', default='', help='the source in words, for a file of your own')
    ap.add_argument('--seconds', type=float, default=6.0)
    ap.add_argument('--page', type=int, default=None)
    ap.add_argument('--plain', action='store_true', help='the page and its headline, nothing highlighted')
    ap.add_argument('--fresh', action='store_true')
    ap.add_argument('--size', default=None, help='e.g. 1080x1920 (without --project)')
    a = ap.parse_args()
    W, H, fps, folder = 1920, 1080, Fraction(30), None
    if a.project:
        pdir = project_dir(a.project)
        W, H, fps = proofclip.size_of(pdir)
        folder = pdir / 'proof' / ('capture-' + hashlib.md5((a.source + a.quote).encode()).hexdigest()[:8])
    elif a.size:
        m = re.fullmatch(r'(\d{3,4})x(\d{3,4})', a.size)
        if not m:
            die('--size: for example 1080x1920')
        W, H = int(m[1]), int(m[2])
    rec = take(a.source, a.quote, folder, W, H, a.label, a.page, a.fresh)
    print('\n'.join(told(rec)))
    if rec.get('problem'):
        raise SystemExit(1)
    if not rec.get('found') and not a.plain and not (rec['kind'] == 'picture' and not a.quote):
        print('next: the same command with --quote "<one of its sentences>", or with --plain for the page without a highlight')
        raise SystemExit(1 if a.quote else 0)
    folder = folder or HOME / rec['sig']
    small = proofclip.too_small(rec, W, H, a.seconds)
    if small:
        print(f'   NOTE the marked words are small in a vertical video (letters of {small[0]} pixels, its captions have {small[1]}): fewer words in --quote, or a web page')
    out = proofclip.make(rec, folder, W, H, fps, a.seconds)
    print(f'-> {out}')


if __name__ == '__main__':
    main()
