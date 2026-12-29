"""Written jokes as moving graphics (EK-043, his review of 27 Dec 2026): the designs, what the check says, the sound on the hit, the way back.

    python run.py test                (without a browser: a drawn joke is made up here)
    python run.py test --full         (the real browser draws three)
"""
import os
import re
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import fun, fundraw as fd, jokes
from editkaro import textmotion as tm
from tests.test_fun import H, W, Work, colour_at, ff, frames_of

BACK = 90


def ready(yes=True, simple='full'):
    """The browser is here (or not), and what settings.json says."""
    return mock.patch.multiple(jokes, _ANSWER={'ready': yes}), mock.patch('editkaro.common.settings', return_value={'text_animations': simple})


class With(unittest.TestCase):
    def use(self, *a):
        for p in ready(*a):
            p.start()
            self.addCleanup(p.stop)


class TheDesigns(With):
    def test_the_page_knows_every_design(self):
        page = (jokes.PAGE / 'jokes.js').read_text(encoding='utf-8')
        there = set(re.findall(r'^    (\w+)\(\) \{', page[page.index('const X = {'):], re.M))
        self.assertEqual(there, set(jokes.DESIGNS))
        larger = re.search(r'const LARGER = \{(.*?)\}', page).group(1)
        self.assertLessEqual(set(re.findall(r'(\w+):', larger)), set(jokes.DESIGNS))
        self.assertLessEqual(set(jokes.LETTERS.values()) | set(jokes.NEEDS), set(jokes.DESIGNS))

    def test_which_design_a_text_gets(self):
        self.use()
        got = {k: jokes.design_of({'kind': k, 'text': 'Ram Ram'}) for k in ('joke', 'freeze', 'black', 'endcard', 'title', 'meme', 'words', 'look')}
        self.assertEqual(got, {'joke': 'line', 'freeze': 'dry', 'black': 'line', 'endcard': 'line', 'title': 'place', 'meme': None, 'words': None, 'look': None})
        self.assertEqual(jokes.design_of({'kind': 'joke', 'text': 'Ram Ram', 'design': 'bill'}), 'bill')
        self.assertIsNone(jokes.design_of({'kind': 'joke', 'text': 'Ram Ram', 'design': 'plain'}))
        self.assertIsNone(jokes.design_of({'kind': 'title', 'text': 'Lanka', 'bars': True}))          # (the film bars stay as they were)
        self.assertIsNone(jokes.design_of({'kind': 'freeze'}))                                          # (nothing to write)

    def test_the_two_ways_back(self):
        self.use(True, 'simple')
        self.assertIsNone(jokes.design_of({'kind': 'joke', 'text': 'Ram Ram', 'design': 'bill'}))
        self.use(False)
        self.assertIsNone(jokes.design_of({'kind': 'joke', 'text': 'Ram Ram', 'design': 'bill'}))       # no browser: simple words

    def test_a_choice_is_read_with_its_drum_roll(self):
        """28 Dec 2026: on a frozen picture the sound waited for the option that is taken; the two seconds of reading were silent."""
        from editkaro import fun
        drawn = {'hit': 2.1}
        late, skip = fun.falls({'design': 'choice', 'drawn': drawn}, {'s': 3.0, 'from_s': 0.1})        # longer than the reading: its end falls on the pick
        self.assertEqual((late, round(skip, 3)), (0.0, 0.9))
        self.assertEqual([round(x, 3) for x in fun.falls({'design': 'choice', 'drawn': drawn}, {'s': 1.6, 'from_s': 0.1})], [0.6, 0.1])
        self.assertEqual([round(x, 3) for x in fun.falls({'design': 'choice', 'drawn': drawn}, {'s': 0.4, 'from_s': 0.1})], [1.96, 0.0])   # a click: with the pick
        self.assertEqual([round(x, 3) for x in fun.falls({'design': 'report', 'drawn': {'hit': 1.12}}, {'s': 3.0, 'from_s': 0.1})], [0.98, 0.0])
        self.assertEqual(fun.falls({'kind': 'joke'}, {'s': 3.0}), (0.0, 0.0))

    def test_what_is_wrong_is_said_in_words(self):
        def say(**j):
            return ' '.join(jokes.problems_of({'kind': 'joke', 'text': 'x', **j}))
        self.assertEqual(say(), '')
        self.assertIn('is not one of', say(design='bil'))
        self.assertIn('"rows"', say(design='bill'))
        self.assertIn('"picture"', say(design='tribute', data={'sub': 'Galti: apni lane mein tha'}))
        self.assertIn('shares of the picture', say(design='wanted', data={'picture': {'box': [0.2, 0.2, 0.9, 0.3]}}))
        self.assertEqual(say(design='wanted', data={'picture': {'box': [0.2, 0.2, 0.3, 0.3], 'at': -0.4}}), '')
        self.assertIn('"data"', say(design='line', data='big'))

    def test_every_design_has_a_sample_and_is_told_to_the_editor(self):
        text = ' '.join(jokes.lines())
        for d, x in jokes.DESIGNS.items():
            self.assertIn(f'  {d}', text)
            self.assertIn(x['what'], text)
            self.assertTrue(0.1 <= x['size'][0] <= 1 and 0.1 <= x['size'][1] <= 1 and 1.5 <= x['s'] <= 4, d)
            self.assertLessEqual(set(x.get('at') or ()), set(fun.PLACES), d)
        shown = {s[0] for s in jokes.SAMPLES} | set(jokes.WITH_PICTURE)
        self.assertEqual(shown, set(jokes.DESIGNS))

    def test_a_vertical_picture_has_room(self):
        self.use()
        j = {'kind': 'joke', 'text': 'x', 'design': 'report'}
        wide, high = jokes.size(j, 1920, 1080), jokes.size(j, 1080, 1920)
        self.assertGreater(high[0], wide[0])
        self.assertLess(high[1], wide[1])
        self.assertTrue(all(jokes.size({**j, 'design': d}, 1080, 1920)[0] <= 0.96 for d in jokes.DESIGNS))

    def test_alone_on_a_black_card_the_letters_are_larger(self):
        self.use()
        a, b = (jokes.job_of({'id': 'U1', 'kind': k, 'text': 'Baat hi nahi ki.', 's': 2.0}, (0.5, 0.5)) for k in ('joke', 'black'))
        self.assertGreater(b['large'], a['large'])
        self.assertGreater(b['max_w'], a['max_w'])

    def test_a_small_card_alone_on_the_last_picture_is_larger(self):
        """28 Dec 2026: "1 missed call" as the end of a video had the smallest letters in it."""
        self.use()
        made = lambda kind, design: jokes.job_of({'id': 'U1', 'kind': kind, 'text': 'Ram Ram', 'design': design, 's': 2.0}, (0.5, 0.5))
        for d in ('call', 'trophy', 'score', 'dry'):
            self.assertGreater(made('endcard', d)['large'], made('joke', d)['large'], d)
        self.assertEqual(made('endcard', 'bill')['large'], made('joke', 'bill')['large'])                # (a bill fills the picture already)
        self.assertTrue(made('endcard', 'call')['alone'])                                                # (the page keeps it normal in a vertical video)
        self.assertNotIn('alone', made('joke', 'call'))

    def test_the_second_line_can_be_read_on_a_phone(self):
        """28 Dec 2026: the small line under a name is often the joke itself ("Galti: Vanar ke neeche tha")."""
        page = (jokes.PAGE / 'jokes.html').read_text(encoding='utf-8')
        for rule in ('.bill h2.own', '.phone .x', '.tribute .s', '.sign .s', '.poster .s', '.award .s', '.rating .s', '.call .s'):
            css = re.search(re.escape(rule) + r' \{([^}]*)\}', page[page.index(rule + ' { font'):]).group(1)
            self.assertGreaterEqual(float(re.search(r'([\d.]+)rem', css).group(1)), 3.2, rule)

    def test_a_stamp_that_says_no_is_red(self):
        """28 Dec 2026: a school report with a green "FAIL"."""
        self.use()
        made = lambda **data: jokes.job_of({'id': 'U1', 'kind': 'joke', 'text': 'Pul banana: 2 mein se 0', 'design': 'report', 'data': data, 's': 3.0}, (0.5, 0.5))['data'].get('failed')
        for no in ('FAIL', 'Phir fail', 'Rejected', 'Nahi mila', 'ABSENT'):
            self.assertTrue(made(stamp=no), no)
        self.assertIs(made(stamp='PASS'), False)                                      # (a "Pass" in the red of a "Fail")
        for yes in ('Confirmed', 'Pakka', 'Ameer hai', 'Nahusha'):
            self.assertIsNone(made(stamp=yes), yes)
        self.assertIsNone(made())
        self.assertFalse(made(stamp='Fail nahi hua', failed=False))
        self.assertIn('--c:${D.failed ? "#c81e1e" : "#1c7a3f"}', (jokes.PAGE / 'jokes.js').read_text(encoding='utf-8'))

    def test_the_last_seconds_of_a_clock(self):
        """28 Dec 2026: 4.79 seconds stood there as "04:79", like a broken clock."""
        page = (jokes.PAGE / 'jokes.js').read_text(encoding='utf-8')
        self.assertIn('return sec < 60 ? `${Math.floor(r)}.${', page)

    def test_who_rings_whom(self):
        """A call he makes has only the red button; "in": somebody rings him, so he can also answer."""
        page = (jokes.PAGE / 'jokes.js').read_text(encoding='utf-8')
        call = page[page.index('    call() {'):]
        call = call[:call.index('\n    },')]
        self.assertIn('${D.in ? `<div class="bt" style="background:#25b35b">', call)
        self.assertIn('in true', jokes.DESIGNS['call']['data'])

    def test_drawn_again_only_when_something_changed(self):
        self.use()
        def sig(**more):
            return jokes.signature(jokes.job_of({'id': 'U1', 'kind': 'joke', 'text': 'Ram Ram', 's': 2.4, **more}, (0.5, 0.2)), W, H, Fraction(30))
        self.assertEqual(sig(), sig(id='U9'))
        self.assertEqual(len({sig(), sig(text='Jai'), sig(s=3.0), sig(design='block'), sig(data={'small': 'a'}), sig(colour='#FF0000'), sig(size='large')}), 7)

    def test_the_fonts_come_with_their_licence(self):
        home = jokes.ROOT / 'assets' / 'fonts'
        read = (home / 'README.md').read_text(encoding='utf-8')
        page = (jokes.PAGE / 'jokes.html').read_text(encoding='utf-8')
        for name in jokes.FONTS:
            self.assertTrue((home / name).exists(), name)
            self.assertIn(name, read)
            self.assertIn(name, page)
            licence = 'OFL-' + re.split(r'[-.]', name)[0].lower() + '.txt'
            self.assertTrue((home / licence).exists(), licence)


class InGit(unittest.TestCase):
    def test_what_the_program_draws_with_is_known_to_git(self):
        """27 Dec 2026: .gitignore's "assets/*" kept assets/jokes out of a commit; every test was green on the computer that had the files."""
        import shutil
        import subprocess
        if not shutil.which('git') or not (jokes.ROOT / '.git').exists():
            self.skipTest('not a git folder')
        need = [p for d in ('jokes', 'fonts', 'graphics', 'capture') for p in (jokes.ROOT / 'assets' / d).rglob('*') if p.is_file() and p.suffix in ('.js', '.mjs', '.html', '.css', '.ttf', '.txt', '.json', '.md')]
        left = subprocess.run(['git', 'check-ignore', '--no-index', *(str(p.relative_to(jokes.ROOT)) for p in need if 'node_modules' not in p.parts)], cwd=jokes.ROOT, capture_output=True, text=True).stdout.split()
        self.assertEqual(left, [], 'ignored by .gitignore')


class Names(With):
    def test_a_name_is_a_yellow_tag_and_spoken_words_have_no_black_edge(self):
        self.use()
        tag = fd.name_tag('Chat', 1280, 720, 0.085, 0.6)
        solid = tag[tag[..., 3] > 250][:, :3]
        self.assertGreater(float((np.abs(solid.astype(int) - (255, 214, 10)).max(1) < 12).mean()), 0.5)
        def black(p):                                       # how much of what is quite solid is black
            return float(((p[..., :3].max(-1) < 40) & (p[..., 3] > 235)).mean())
        self.assertLess(black(fd.spoken_picture('KYA', 1280, 720)), 0.02)
        self.assertGreater(black(fd.words_picture('KYA', 1280, 720)), 0.08)

    def test_simple_is_as_before(self):
        self.use(True, 'simple')
        self.assertTrue(np.array_equal(fd.name_tag('Chat', 1280, 720, 0.085, 0.6), fd.words_picture('Chat', 1280, 720, 0.085, '#FFFFFF', 0.6)))
        self.assertTrue(np.array_equal(fd.spoken_picture('KYA', 1280, 720), fd.words_picture('KYA', 1280, 720)))

    def test_a_long_name_stays_in_its_width(self):
        self.use()
        self.assertLessEqual(fd.name_tag('Kishkindha ke saare vanar aur Jambavan', 1280, 720, 0.085, 0.4).shape[1], 0.5 * 1280)


class InTheVideo(Work):
    """Through the whole way: `polish --build` lays a drawn joke on V6, or into a stop; its sound falls with the hit."""
    HIT = 0.6

    def setUp(self):
        super().setUp()
        for p in (*ready(), mock.patch.object(jokes, 'draw', self.fake)):
            p.start()
            self.addCleanup(p.stop)
        beep = self.dir / 'beep.wav'
        ff('-f', 'lavfi', '-i', 'sine=440:d=0.5', beep)
        fun.add(beep, 'beep', 'fail', quiet=True)

    def fake(self, jobs, folder, W_, H_, fps):
        """A joke "drawn": nothing for its first five pictures, then a green box."""
        import cv2
        self.jobs, out = jobs, {}
        self.pictures = [cv2.imdecode(np.fromfile(p, np.uint8), 1).shape for p in Path(folder).glob('*-picture.png')]
        for j in jobs:
            d = Path(folder) / f"{j['id']}-made"
            d.mkdir(parents=True, exist_ok=True)
            for k, a in ((0, 0), (5, 255)):
                p = np.zeros((40, 60, 4), np.uint8)
                p[..., 1], p[..., 3] = 200, a
                cv2.imencode('.png', p)[1].tofile(str(d / f's_{k:05d}.png'))
            n = max(1, int(round(j['dur'] * float(fps))))
            out[j['id']] = {'region': [100, 50, 60, 40], 'at': [0 if k < 5 else 5 for k in range(n)], 'hit': self.HIT, 'small': None, 'folder': str(d)}
        return out if not self.broken else {i: {'problem': 'the browser fell over'} for i in out}
    broken = False

    def build(self, *items):
        from tests.test_fun import OnTheTimeline
        return OnTheTimeline.build(self, list(items))

    def test_over_the_game(self):
        tl, sounds, report = self.build({'id': 'U1', 'kind': 'joke', 'text': 'Kal exam hai', 'design': 'report', 'item': 'beep', 'anchor': {'event': 'F01'}})
        it = tl['tracks']['V6'][0]
        self.assertEqual((it['rec_f'], it['len_f']), (125, round(25 * jokes.DESIGNS['report']['s'])), report)          # its own length: a report takes longer to read
        self.assertAlmostEqual(sounds[0]['start'], 5.0 + self.HIT - 0.04, delta=0.03)
        self.assertEqual(self.jobs[0]['design'], 'report')
        page = next(p for k, p in enumerate(fd.frames({'kind': 'design', 'dur': 1.0, 'drawn': {'folder': str(self.dir / 'polish' / 'fun' / 'texts' / 'U1-made'), 'region': [100, 50, 60, 40],
                                                                                              'at': [0] * 5 + [5] * 20}}, W, H, 25)) if k == 10)
        self.assertEqual((page.shape, int(page[70, 130, 3]), int(page[10, 10, 3])), ((H, W, 4), 255, 0))

    def test_in_a_stop(self):
        tl, _, report = self.build({'id': 'U1', 'kind': 'freeze', 'text': 'Kanoon se upar', 'item': 'beep', 'anchor': {'event': 'X1'}, 's': 2.0})
        s = tl['stops'][0]
        self.assertEqual(frames_of(s['path']), 50, report)
        self.assertEqual(self.jobs[0]['design'], 'dry')
        r, g, _ = colour_at(s['path'], 30)
        r0, g0, _ = colour_at(s['path'], 1)
        self.assertGreater(g - r, g0 - r0 + 2)                # the box is there, and was not at the start
        import subprocess
        pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(s['path']), '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True).stdout
        loud = np.flatnonzero(np.abs(np.frombuffer(pcm, np.int16).astype(int)) > 500)
        self.assertAlmostEqual(loud[0] / 8000, self.HIT - 0.04, delta=0.06)

    def test_one_that_cannot_be_drawn_comes_as_simple_words(self):
        self.broken = True
        tl, _, report = self.build({'id': 'U1', 'kind': 'joke', 'text': 'Kal exam hai', 'design': 'note', 'anchor': {'event': 'F01'}})
        self.assertEqual(len(tl['tracks']['V6']), 1)
        self.assertIn('the browser fell over', ' '.join(report))

    def test_what_left_the_plan_is_cleared_away(self):
        self.build({'id': 'U1', 'kind': 'joke', 'text': 'Ek', 'anchor': {'event': 'F01'}}, {'id': 'U2', 'kind': 'joke', 'text': 'Do', 'anchor': {'event': 'X1'}})
        texts = self.dir / 'polish' / 'fun' / 'texts'
        self.assertEqual({p.name for p in texts.iterdir()}, {'U1-made', 'U2-made'})
        self.build({'id': 'U2', 'kind': 'joke', 'text': 'Do', 'anchor': {'event': 'X1'}})
        self.assertEqual({p.name for p in texts.iterdir()}, {'U2-made'})

    def test_a_piece_of_the_game_for_the_frame(self):
        self.build({'id': 'U1', 'kind': 'joke', 'text': 'Bike Wala', 'design': 'tribute', 'data': {'picture': {'box': [0.25, 0.25, 0.5, 0.5], 'at': -0.4}}, 'anchor': {'event': 'F01'}})
        self.assertTrue(self.jobs[0]['data']['picture'].startswith('file:'))
        self.assertEqual(self.pictures, [(360, 640, 3)])      # (a small figure is drawn larger, its shape stays)


@unittest.skipUnless(os.environ.get('EDITKARO_FULL'), 'a real browser: python run.py test --full')
class TheRealBrowser(With):
    def test_three_designs(self):
        from editkaro import capture
        if not capture.engine()[0]:
            self.skipTest(capture.engine()[1])
        self.use()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            todo = [jokes.job_of({'id': f'U{k}', 'kind': 'joke', 'text': t, 'design': x, 's': 2.0, 'data': data}, (0.5, 0.4)) for k, (x, t, data) in enumerate(
                [('line', 'Signal: green. Dimaag: biryani.', {}), ('bill', 'x', {'rows': [['Phal', '1'], ['Ghar', 'gaya']], 'sum': ['TOTAL', '1 pul']}), ('slam', 'JAI|SHRI RAM', {})])]
            got = jokes.draw(todo, d, 1280, 720, Fraction(30))
            for j in todo:
                g = got[j['id']]
                self.assertFalse(g.get('problem'), g)
                self.assertEqual(len(g['at']), 60)
                self.assertTrue(0 < g['hit'] < 1.9, g['hit'])
                pages = [int(p[..., 3].sum()) // 255 for p in jokes.pages(g, 1280, 720)]
                self.assertLess(pages[0], 0.5 * max(pages))   # it comes, it is there, it goes
                self.assertGreater(pages[35], 1000)
                self.assertLess(pages[-1], 0.8 * pages[35])
            again = jokes.draw(todo, d, 1280, 720, Fraction(30))
            self.assertEqual({k: v['folder'] for k, v in got.items()}, {k: v['folder'] for k, v in again.items()})

    def test_a_long_answer_on_the_report_does_not_touch_its_label(self):
        import cv2

        from editkaro import capture
        if not capture.engine()[0]:
            self.skipTest(capture.engine()[1])
        self.use()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            j = jokes.job_of({'id': 'U1', 'kind': 'joke', 'text': 'Pul: tayyar', 'design': 'report', 's': 3.0, 'data': {'rows': [['GAWAH', 'Jambavan,Angad,Sugreev,Nal']]}}, (0.5, 0.4))
            g = jokes.draw([j], d, 1280, 720, Fraction(30))['U1']
            self.assertFalse(g.get('problem'), g)
            x, y, w, h = g['region']
            page = list(jokes.pages(g, 1280, 720))[75].astype(float)
            page = (page[..., :3].min(axis=2) * page[..., 3] / 255 + 255 - page[..., 3]).astype(np.uint8)
            page = cv2.warpAffine(page, cv2.getRotationMatrix2D((x + w / 2, y + h / 2), -2, 1), (1280, 720), borderValue=255)      # (the paper lies a little askew)
            paper = page[y + 25:y + h - 40, x + 40:x + int(0.62 * w)]          # (without its edges and the picture on the right)
            lines = [r for r in np.split(np.arange(len(paper)), np.flatnonzero(np.diff((paper < 150).any(axis=1))) + 1) if (paper[r[0]] < 150).any() and len(r) > 8]
            gap = max(np.diff(np.flatnonzero((paper[lines[1]] < 150).any(axis=0))))      # (between the label and the answer)
            self.assertGreater(gap, 12)


if __name__ == '__main__':
    unittest.main()
