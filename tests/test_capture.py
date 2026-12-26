"""EK-025 phase 2 tests: a real page as a moving clip. A web page (served by the test on this computer, opened in the browser of the
moving graphics: `--full` only), a PDF and a picture made by the test, words that are not there, a page that asks for money, a
yes to its cookies or a robot check, a "no", and the clip itself. No internet.

    python run.py test --full
"""
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from editkaro import capture, proofclip  # noqa: E402
from editkaro.captions import letters  # noqa: E402

LINE = 'The Ramayan has 24,000 verses in seven books'
LONG = 'The Ramayan has 24,000 verses in seven books, and people in many countries have told it again in their own words'
FILLER = ''.join(f'<p>Paragraph {k}: the poets wrote about the forest, the bridge and the long way home again.</p>' for k in range(40))
HEAD = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>The Ramayan - Test Encyclopedia</title>'
        '<meta property="og:site_name" content="Test Encyclopedia"><meta property="article:published_time" content="2026-12-03T10:00:00Z">'
        '<style>body{margin:0;font:18px/1.6 Arial;color:#111;background:#fff} main{width:760px;max-width:92%;margin:0 auto} '
        'header{height:90px;background:#234;color:#fff} .bar{position:fixed;left:0;right:0;bottom:0;height:80px;background:#c00;color:#fff}'
        '.wall{position:fixed;inset:0;background:rgba(0,0,0,.7)} .wall div{margin:20vh auto;width:60%;height:45vh;background:#fff}'
        'header.float{position:fixed;top:0;left:0;right:0;z-index:3}</style></head><body>')
PAGES = {
    '/good': HEAD + f'<header>Test Encyclopedia</header><main><h1>The Ramayan</h1>{FILLER}<p>{LINE}<sup>[12]</sup>, says the book.</p>{FILLER}</main>'
             '<div class="bar" id="promo">Join our newsletter</div></body></html>',
    '/moves': HEAD + f'<header id="h">Test Encyclopedia</header><main><h1>The Ramayan</h1>{FILLER}<p>{LINE}, says the book.</p>{FILLER}</main>'
              '<script>addEventListener("scroll",()=>document.getElementById("h").classList.toggle("float",scrollY>200))</script></body></html>',
    '/paid': HEAD + f'<main><h1>The Ramayan</h1><p>{LINE}.</p><p>Subscribe to continue reading this story.</p></main></body></html>',
    '/paid-quiet': HEAD.replace('</head>', '<script type="application/ld+json">{"@type":"NewsArticle","isAccessibleForFree":false}</script></head>')
                   + f'<main><h1>The Ramayan</h1><p>{LINE}.</p>{FILLER}</main></body></html>',
    '/cookies': HEAD + f'<main><h1>The Ramayan</h1><p>{LINE}.</p>{FILLER}</main><div class="wall"><div>We use cookies. Accept or reject our '
                       'cookies to read on. <button>Accept</button></div></div></body></html>',
    '/phone': HEAD.replace('<style>', '<meta name="viewport" content="width=device-width"><style>') + f'<main><h1>The Ramayan</h1>{FILLER}<p>{LONG}</p>{FILLER}</main></body></html>',
    '/hidden': HEAD.replace('</style>', '@media (max-width:500px){.more{display:none}}</style>') + f'<main><h1>The Ramayan</h1><p class="more">{LINE}.</p>{FILLER}</main></body></html>',
    '/table': HEAD + '<main><h1>The books</h1><table><tr>' + ''.join(f'<td style="min-width:150px">Book {k}</td>' for k in range(5)) + f'<td style="min-width:420px">{LINE}</td></tr></table>{FILLER}</main></body></html>',
    '/robot': '<!doctype html><title>Just a moment...</title><body>Checking your browser</body>',
}


class Site(http.server.BaseHTTPRequestHandler):
    pdf = b''

    def do_GET(self):
        if self.path == '/no':
            return self.send_error(403)
        body, kind = PAGES.get(self.path, '').encode(), 'text/html; charset=utf-8'
        if self.path == '/order.pdf':
            body, kind = Site.pdf, 'application/pdf'
        if not body:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def make_pdf(path, pages, day='20261203101500'):
    """A small PDF with real letters: pages = [[line, ...], ...]; or (size, x, y, words) for each line."""
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', f"<< /Type /Pages /Kids [{' '.join(f'{5 + 2 * k} 0 R' for k in range(len(pages)))}] /Count {len(pages)} >>",
            '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', f'<< /Title (The order) /CreationDate (D:{day}) >>']
    for k, lines in enumerate(pages):
        text = ' '.join(f'BT /F1 {ln[0]} Tf {ln[1]} {ln[2]} Td ({ln[3]}) Tj ET' for ln in lines) if isinstance(lines[0], tuple) else \
            'BT /F1 14 Tf 60 760 Td 22 TL ' + ' '.join(f"({ln}) Tj T*" for ln in lines) + ' ET'
        objs += [f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {6 + 2 * k} 0 R >>',
                 f'<< /Length {len(text)} >>\nstream\n{text}\nendstream']
    out, at = b'%PDF-1.4\n', []
    for k, o in enumerate(objs):
        at.append(len(out))
        out += f'{k + 1} 0 obj\n{o}\nendobj\n'.encode('latin-1')
    x = len(out)
    out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode() + b''.join(f'{a:010d} 00000 n \n'.encode() for a in at)
    out += f'trailer << /Size {len(objs) + 1} /Root 1 0 R /Info 4 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode()
    Path(path).write_bytes(out)
    return Path(path)


def yellow(img):
    """How much of a picture has the marker's colour."""
    b, g, r = (img[..., k].astype(int) for k in range(3))
    return float(((r > 220) & (g > 200) & (b < 140)).mean())


class Words(unittest.TestCase):
    def test_the_same_words_in_another_dress(self):
        page = [(c, k) for k, c in enumerate('He said: “The Ramayan has 24,000 verses”, and more.')]
        self.assertEqual(len(capture.find(page, 'the ramayan has 24000 verses')), 1)
        self.assertEqual(capture.find(page, 'the ramayan has 24,001 verses'), [])
        self.assertEqual(capture.find(page, 'the ramayan has verses'), [], 'every word, in the same order')
        self.assertEqual(capture.find(page, 'ramayan has 24,000 verse'), [], 'never half a word')

    def test_a_pdf_that_lost_its_spaces(self):
        page = [(c, k) for k, c in enumerate('TheRamayanhas24,000verses,and')]
        self.assertEqual(len(capture.find_tight(page, 'Ramayan has 24,000 verses')), 1)
        self.assertEqual(capture.find_tight(page, 'Ramayan has 4,000 verses'), [], 'a number is never cut in two')
        self.assertEqual(capture.find_tight(page, 'has 24'), [])

    def test_the_nearest_sentences(self):
        got = capture.nearest(['The bridge was long. The epic runs to 24,000 verses in all. Birds sang.'], 'the Ramayan has 24,000 verses')
        self.assertEqual(got[0], 'The epic runs to 24,000 verses in all.')

    def test_the_text_readers_words_need_the_same_number(self):
        lines = [('Exam fee', (0, 0, 80, 20)), ('Total fee Rs 2,500 only', (0, 40, 230, 20))]
        self.assertEqual(len(capture.like(lines, 'Total fee Rs 2,500 only')), 1)
        self.assertEqual(len(capture.like(lines, 'Totel fee Rs 2,500 only')), 1, 'one misread letter is fine')
        self.assertIsNone(capture.like(lines, 'Total fee Rs 3,500 only'), 'another number never is')

    def test_the_strip(self):
        rec = {'kind': 'web', 'host': 'pib.gov.in', 'site': 'Press Office', 'url': 'https://pib.gov.in/x', 'published': '2026-12-03', 'captured': '2026-12-25'}
        self.assertEqual(capture.strip_words(rec), ('Press Office  ·  pib.gov.in', 'Published 3 Dec 2026  ·  Captured 25 Dec 2026'))
        self.assertEqual(capture.strip_words({'kind': 'picture', 'photo': True, 'label': 'Exam form, 2 Dec 2026'})[0], 'Exam form, 2 Dec 2026')

    def test_every_problem_is_said_in_simple_words(self):
        for p in capture.WHY:
            said = capture.why({'problem': p, 'status': 403, 'detail': 'x'})
            self.assertNotIn('{', said)
        self.assertIn('refuses', capture.why({'problem': 'status', 'status': 403}))


class Files(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.dir = Path(self.d.name)

    def test_a_pdf_the_page_the_place_and_the_day(self):
        pdf = make_pdf(self.dir / 'order.pdf', [['Government of Ayodhya', 'Office of the bridge'],
                                                ['Page two', 'The fee for the crossing is', 'Rs 2,500 from this day on.']])
        rec = capture.take(str(pdf), 'The fee for the crossing is Rs 2,500', self.dir / 'c', 1920, 1080)
        self.assertNotIn('problem', rec)
        self.assertTrue(rec['found'])
        self.assertEqual((rec['page'], rec['pages'], rec['published']), (2, 2, '2026-12-03'))
        self.assertEqual(len(rec['lines']), 2, 'one box a line of text')
        x, y, w, h = rec['lines'][0]
        close = next(p for p in rec['pictures'] if p.get('close'))
        img, s = proofclip.read(self.dir / 'c' / close['file']), close['scale']
        part = img[int((y - close['y']) * s):int((y + h - close['y']) * s), int((x - close['x']) * s):int((x + w - close['x']) * s)]
        self.assertGreater((part < 90).mean(), 0.04, 'the letters are inside the box')
        self.assertEqual(json.loads((self.dir / 'c' / 'capture.json').read_text(encoding='utf-8'))['sig'], rec['sig'])

    def test_a_pdf_with_columns_in_a_vertical_video(self):
        body = 'the bridge and the long way home'                           # EK-031: only the column with the sentence at the end
        cols = [(10, x, 760 - 14 * k, body) for x in (50, 320) for k in range(20)]
        pdf = make_pdf(self.dir / 'two.pdf', [[(20, 50, 800, 'The book of the bridge, for all of Ayodhya'), *cols, (10, 320, 460, 'The Ramayan has 24,000 verses')]])
        rec = capture.take(str(pdf), 'The Ramayan has 24,000 verses', self.dir / 'c', 1080, 1920)
        end = proofclip.path(rec, 1080, 1920, 5.0)['end']
        self.assertGreater(end['cx'] - end['vw'] / 2, capture.MARGIN + 290 * capture.DOC_W / 595, 'nothing of the first column')
        self.assertGreater(proofclip.letters_seen(rec, 1080, 1920, 5.0), letters(1080, 1920))
        self.assertIsNone(proofclip.too_small(rec, 1080, 1920, 5.0))
        wide = make_pdf(self.dir / 'wide.pdf', [[(10, 40, 700, 'The Ramayan has 24,000 verses in seven books, and people in many countries have told it again in their own')]])
        rec = capture.take(str(wide), 'The Ramayan has 24,000 verses in seven books, and people in many countries have told it again in their own', self.dir / 'w', 1080, 1920)
        self.assertLess(*proofclip.too_small(rec, 1080, 1920, 5.0))         # a line of paper stays a line: he is told
        self.assertIsNone(proofclip.too_small(rec, 1920, 1080, 5.0))

    def test_words_that_are_not_in_the_pdf_are_not_marked(self):
        pdf = make_pdf(self.dir / 'order.pdf', [['The fee for the crossing is Rs 2,500 from today.']])
        rec = capture.take(str(pdf), 'The fee for the crossing is Rs 3,000', self.dir / 'c', 1920, 1080)
        self.assertFalse(rec['found'])
        self.assertFalse(rec.get('lines'))
        self.assertIn('2,500', rec['near'][0])
        self.assertIn('nothing is highlighted', '\n'.join(capture.told(rec)))

    def test_a_file_that_is_not_there_or_broken(self):
        self.assertEqual(capture.take(str(self.dir / 'no.pdf'), 'x', self.dir / 'c')['problem'], 'no-file')
        (self.dir / 'bad.pdf').write_bytes(b'not a pdf')
        self.assertEqual(capture.take(str(self.dir / 'bad.pdf'), 'x', self.dir / 'c')['problem'], 'bad-file')

    def test_the_pdf_reader_not_installed_yet(self):
        with mock.patch.dict(sys.modules, {'pypdfium2': None}):
            rec = capture.take(str(make_pdf(self.dir / 'order.pdf', [[LINE]])), LINE, self.dir / 'c')
        self.assertEqual(rec['problem'], 'no-engine')
        self.assertIn('python install.py', '\n'.join(capture.told(rec)))

    def test_an_address_in_his_own_network_is_never_opened(self):
        with mock.patch('editkaro.capture.web', side_effect=AssertionError('opened')):
            for url in ('http://192.168.1.1/admin', 'http://localhost:8000/', 'file:///C:/Windows/win.ini'):
                self.assertTrue(capture.take(url, 'x', self.dir / 'c').get('problem'))

    def test_a_picture_read_by_the_text_reader(self):
        from PIL import Image
        Image.new('RGB', (900, 1200), (250, 250, 250)).save(self.dir / 'form.jpg')
        with mock.patch('editkaro.capture.read_lines', return_value=([('Fee Rs 2,500 only', (100, 300, 400, 40))], ['Fee Rs 2,500 only'])):
            rec = capture.take(str(self.dir / 'form.jpg'), 'Fee Rs 2,500 only', self.dir / 'c', 1920, 1080, 'Exam form')
            other = capture.take(str(self.dir / 'form.jpg'), 'Fee Rs 9,500 only', self.dir / 'd', 1920, 1080)
        self.assertTrue(rec['found'])
        self.assertAlmostEqual(rec['lines'][0][0], 60 + 100 * 1000 / 900, delta=1)
        self.assertFalse(other['found'])

    def test_the_clip(self):
        from editkaro.common import probe
        pdf = make_pdf(self.dir / 'order.pdf', [['Government of Ayodhya'], ['Page two', 'The fee for the crossing is Rs 2,500 from this day on.']])
        for W, H in ((640, 360), (360, 640)):
            folder = self.dir / f'c{W}'
            rec = capture.take(str(pdf), 'The fee for the crossing is Rs 2,500', folder, W, H)
            clip = proofclip.make(rec, folder, W, H, '25/1', 5.0, (255, 214, 0))
            info = probe(str(clip))
            self.assertEqual((info['width'], info['height']), (W, H))
            self.assertAlmostEqual(float(info['duration']), 5.0 + proofclip.EXTRA_S, delta=0.1)
            film = proofclip.Film(rec, folder, W, H, '25/1', 5.0)
            self.assertLess(yellow(film.frame(5)), 0.002, 'nothing marked before the page is there')
            self.assertGreater(yellow(film.frame(120)), 0.01, 'the marker is on at the end')
            first, last = (film.frame(n)[film.strip[1]:, film.strip[0]:][:20, :60] for n in (0, 139))
            self.assertLess(np.abs(first.astype(int) - last).mean(), 12, 'the source is there from the first picture to the last')
            made = clip.stat().st_mtime_ns
            self.assertEqual(proofclip.make(rec, folder, W, H, '25/1', 5.0, (255, 214, 0)).stat().st_mtime_ns, made, 'made once')
            self.assertNotEqual(proofclip.make(rec, folder, W, H, '25/1', 6.0, (255, 214, 0)).name, clip.name)
            self.assertEqual(len(list(folder.glob('page-????????.mp4'))), 1, 'the old length is gone')


@unittest.skipUnless(os.environ.get('EDITKARO_FULL'), 'a real browser: python run.py test --full')
class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        eng, how = capture.engine()
        if not eng:
            raise unittest.SkipTest(how)
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.at = f'http://127.0.0.1:{cls.server.server_port}'
        cls.d = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.d.name)
        make_pdf(cls.dir / 'o.pdf', [['The fee for the crossing is Rs 2,500 from today.']])
        Site.pdf = (cls.dir / 'o.pdf').read_bytes()
        from concurrent.futures import ThreadPoolExecutor
        jobs = {'good': ('/good', LINE), 'moves': ('/moves', LINE), 'absent': ('/good', 'The Ramayan has 25,000 verses'), 'paid': ('/paid', LINE),
                'paid-quiet': ('/paid-quiet', LINE), 'cookies': ('/cookies', LINE), 'robot': ('/robot', LINE), 'no': ('/no', LINE),
                'gone': ('/gone', LINE), 'pdf': ('/order.pdf', 'crossing is Rs 2,500 from today')}
        with ThreadPoolExecutor(3) as ex:
            got = ex.map(lambda k: capture.take(cls.at + jobs[k][0], jobs[k][1], cls.dir / k, 1280, 720, local_ok=True), jobs)
            cls.rec = dict(zip(jobs, got))
            tall = ('phone', 'hidden', 'table')                             # EK-031: the same pages in a vertical video
            cls.rec.update(zip(tall, ex.map(lambda k: capture.take(f'{cls.at}/{k}', {'phone': LONG, 'table': LINE[:29]}.get(k, LINE), cls.dir / k, 1080, 1920, local_ok=True), tall)))

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.d.cleanup()

    def test_the_line_is_marked_where_it_is(self):
        for k in ('good', 'moves'):
            rec = self.rec[k]
            self.assertNotIn('problem', rec, rec.get('why'))
            self.assertTrue(rec['found'], k)
            self.assertEqual(rec['said'], LINE, "the page's own words, without its note numbers")
            self.assertEqual((rec['site'], rec['published']), ('Test Encyclopedia', '2026-12-03'))
            film = proofclip.Film(rec, self.dir / k, 1280, 720, '25/1', 5.0)
            img = film.frame(film.frames - 1)
            ys, xs = np.where((img[..., 2] > 220) & (img[..., 1] > 200) & (img[..., 0] < 140))
            part = img[ys.min():ys.max(), xs.min():xs.max()]
            self.assertGreater((part.max(axis=2) < 100).mean(), 0.05, f'{k}: the words are under the marker')

    def test_a_vertical_video_gets_the_page_as_on_a_phone(self):
        for k in ('phone', 'hidden', 'table'):
            rec = self.rec[k]
            self.assertNotIn('problem', rec, rec.get('why'))
            self.assertTrue(rec['found'], k)
            self.assertGreaterEqual(proofclip.letters_seen(rec, 1080, 1920, 5.0), letters(1080, 1920) * (0.8 if k == 'hidden' else 1), f'{k}: as large as the captions')
            for x, _, w, _ in rec['lines']:
                self.assertTrue(0 <= x and x + w <= rec['w'] + 1, f'{k}: the words are inside the picture')
            film = proofclip.Film(rec, self.dir / k, 1080, 1920, '25/1', 5.0)
            img = film.frame(film.frames - 1)[:film.strip[1]]
            ys, xs = np.where((img[..., 2] > 220) & (img[..., 1] > 200) & (img[..., 0] < 140))
            self.assertTrue(200 < ys.min() and ys.max() < 1000, f'{k}: above the buttons of the apps: {ys.min()}-{ys.max()}')
            self.assertGreater((img[ys.min():ys.max(), xs.min():xs.max()].max(axis=2) < 100).mean(), 0.04, f'{k}: the words are under the marker')
        self.assertLess(self.rec['phone']['w'], 431)
        self.assertEqual(self.rec['hidden']['w'] > 500, True, "the phone's page hides the words: the computer's page is used")
        self.assertGreater(self.rec['table']['w'], 700, 'a wide table gets the width it needs')

    def test_a_bar_that_floats_is_not_in_the_pictures(self):
        rec = self.rec['good']
        for p in rec['pictures']:
            img = proofclip.read(self.dir / 'good' / p['file'])
            red = (img[..., 2] > 180) & (img[..., 1] < 30) & (img[..., 0] < 30)
            self.assertLess(red.mean(), 0.001, p['file'])

    def test_words_that_are_not_there(self):
        rec = self.rec['absent']
        self.assertFalse(rec.get('problem'))
        self.assertFalse(rec['found'])
        self.assertIn('24,000', rec['near'][0])

    def test_no_way_around(self):
        self.assertEqual({k: self.rec[k].get('problem') for k in ('paid', 'paid-quiet', 'cookies', 'robot', 'no', 'gone')},
                         {'paid': 'paid', 'paid-quiet': 'paid', 'cookies': 'cookies', 'robot': 'robot', 'no': 'status', 'gone': 'status'})
        for k in ('paid', 'cookies', 'robot', 'no'):
            self.assertFalse(self.rec[k].get('pictures'), 'nothing is kept of it')
            self.assertIn('save it as a PDF', '\n'.join(capture.told(self.rec[k])))

    def test_a_link_to_a_pdf(self):
        rec = self.rec['pdf']
        self.assertEqual((rec.get('kind'), rec.get('found'), rec.get('host')), ('pdf', True, '127.0.0.1'))

    def test_his_own_network_is_refused_by_the_browser_too(self):
        got = capture.web(self.at + '/good', LINE, self.dir, 1280, 720)
        self.assertEqual(got.get('problem'), 'inside')


if __name__ == '__main__':
    unittest.main()
