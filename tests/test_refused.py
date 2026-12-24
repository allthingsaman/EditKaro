"""EK-017 phase 1: YouTube refuses in the middle of a B-roll search. 30 made-up Ramayan places, a pretend YouTube and a
pretend clock (no internet, no waiting, never the owner's library or login): the videos start at a steady pace, a refused
one goes to the end of the line while everything else goes on, one warning, nothing marked gone because of a refusal; the
login is a copy, used only when a video asks, dropped when it dies, and a new file is found while the search runs."""
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from editkaro import assets, broll, downloads, estimate, library, library_files as lf, moments, queries, youtube

ROBOT = "ERROR: [youtube] {}: Sign in to confirm you're not a bot. Use --cookies-from-browser or --cookies"
BUSY = 'ERROR: [youtube] {}: HTTP Error 429: Too Many Requests'
LIMIT = ("ERROR: [youtube] {}: Video unavailable. This content isn't available, try again later. The current session has been "
         'rate-limited by YouTube for up to an hour.')
AGE = 'ERROR: [youtube] {}: Sign in to confirm your age. This video may be inappropriate for some users.'
GONE = 'ERROR: [youtube] {}: Private video. Sign in if you\'ve been granted access to this video'


class Clock:
    """Time that passes only when somebody sleeps or downloads (in place of youtube.py's `time`)."""

    def __init__(self):
        self.now = 1000.0
        self.at = {}                                     # {time: what happens then}

    def monotonic(self):
        return self.now

    def time(self):
        return 1_800_000_000 + self.now

    def sleep(self, s):
        self.now += max(0.0, s)
        for t in [t for t in self.at if t <= self.now]:
            self.at.pop(t)()


def login_file(path, alive=True):
    """A made-up cookies file: with a login in it, or without (as YouTube leaves it)."""
    names = ['SID', 'HSID', 'SAPISID', '__Secure-3PAPISID', 'LOGIN_INFO'] if alive else ['PREF', '__Secure-3PAPISID']
    Path(path).write_text('# Netscape HTTP Cookie File\n\n' + ''.join(
        f'.youtube.com\tTRUE\t/\tTRUE\t4000000000\t{n}\tmade-up\n' for n in names), encoding='utf-8')
    return Path(path)


class PretendYouTube:
    """yt-dlp's place: a search gives 3 videos that name everyone, a video is written as a small file. `says(vid, n,
    cookies)`: its refusal for the n-th video asked, or None."""

    def __init__(self, clock, says=lambda vid, n, cookies: None):
        self.clock, self.says, self.asked, self.searches = clock, says, [], []

    def __call__(self, cmd, timeout):
        last = str(cmd[-1])
        cookies = Path(cmd[cmd.index('--cookies') + 1]) if '--cookies' in cmd else None
        if last.startswith('ytsearch'):
            q = last.partition(':')[2]
            self.searches.append(q)
            self.clock.sleep(2.0)
            rows = [f'{self.vid(q, k)}\t{q} part {k}\tRamayan scenes\t90\t' for k in range(3)]
            return subprocess.CompletedProcess(cmd, 0, '\n'.join(rows), '')
        vid = last[-11:]
        self.asked.append((vid, self.clock.now, cookies))
        no = self.says(vid, len(self.asked), cookies)
        self.clock.sleep(3.0 if no else 5.0)
        if no:
            return subprocess.CompletedProcess(cmd, 1, '', no.format(vid))
        out = Path(cmd[cmd.index('-o') + 1].replace('%(ext)s', 'mp4'))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b'x')
        return subprocess.CompletedProcess(cmd, 0, '', '')

    @staticmethod
    def vid(q, k):
        return hashlib.sha1(f'{q}{k}'.encode()).hexdigest()[:11]


WHO = ('Hanuman', 'Sita', 'Lakshman', 'Ravan', 'Jatayu', 'Vibhishan')
SERIALS = ('Ramayan', 'Sundarkand', 'Lanka Dahan', 'Ayodhya Kand', 'Ram Rajya')


def places(n):
    """n places, each its own character in its own serial."""
    out = []
    for i in range(n):
        who, serial = WHO[i % len(WHO)], SERIALS[i % len(SERIALS)]
        out.append({'id': f'P{i + 1}', 'type': 'broll', 'kind': 'clip', 'clip_kind': 'scene', 'at': (i + 1) * 10.0,
                    'dur': 4.0, 'what': f'{who} in {serial}', 'search': [f'{who} {serial} scene'],
                    'subject': {'type': 'referenced_film', 'title': serial, 'year': 1987, 'who': who}})
    return out


class SearchBase(unittest.TestCase):
    N = 12
    CFG = {'stop_at_clear_match': False, 'scene_links': False}      # (every place takes all its videos: more to refuse)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pdir, self.logins = self.root / 'lanka', self.root / 'EditKaro'
        (self.pdir / 'broll').mkdir(parents=True)
        self.logins.mkdir()
        (self.pdir / 'project.json').write_text('{"genre": "review"}', encoding='utf-8')
        plan = {'items': places(self.N)}
        (self.pdir / 'plan.json').write_text(json.dumps(plan), encoding='utf-8')
        cfg = self.root / 'settings.json'
        cfg.write_text(json.dumps({'research': 'quick', 'broll_video_sites': ['youtube', 'dailymotion'], **self.CFG}),
                       encoding='utf-8')
        self.clock = Clock()
        self.yt = PretendYouTube(self.clock)
        self.gifs, self.dailymotion = [], []

        def candidates(sources, texts, dur, want_text=False, n=4):
            return [{'asset': s['asset'], 'title': s['title'], 'official': False, 'in': 0.0, 'out': 4.0, 'shot': [0.0, 9.0],
                     'at': 0.0, 'z': 5.0, 'score': 0.4} for s in sources[:n]], 'strong' if sources else 'none'

        def gif(item, *a, **k):
            self.gifs.append((item['id'], self.clock.now))
            self.clock.sleep(6.0)
            return []

        def other_site(q, *a, **k):
            self.dailymotion.append(q)
            return []
        self.patches = [mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(cfg), 'EDITKARO_PACE': '', 'EDITKARO_KEYS': ''}),
                        mock.patch.object(youtube, 'time', self.clock), mock.patch.object(youtube, '_run', self.yt),
                        mock.patch.object(youtube, 'ROOT', self.logins),
                        mock.patch.object(assets, 'library', lambda: self.root / 'lib'),
                        mock.patch.object(assets, 'CACHE', self.root), mock.patch.object(assets, 'keys', lambda: {}),
                        mock.patch.object(assets, '_codec', lambda p: 'h264'),
                        mock.patch.object(assets, 'tmdb_images', lambda *a, **k: []),
                        mock.patch.object(assets, 'dailymotion_search', other_site),
                        mock.patch.object(library, 'settings', lambda: {}),
                        mock.patch.object(lf, 'length_of', lambda p: 90.0),
                        mock.patch.object(moments, 'fingerprint', lambda *a, **k: {'shots': [[0, 9]]}),
                        mock.patch.object(moments, 'candidates', candidates),
                        mock.patch.object(broll, 'by_quality', lambda c, **k: c),
                        mock.patch.object(broll, 'other_kind_of_source', gif),
                        mock.patch.object(broll, 'check_plan', lambda pdir, quiet=True: (plan, [])),
                        mock.patch.object(broll, 'sheets', lambda *a, **k: 0)]
        for p in self.patches:
            p.start()
        downloads.reset()

    def tearDown(self):
        downloads.reset()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def search(self, **kw):
        out = io.StringIO()
        with redirect_stdout(out):
            finds = broll.search_all(self.pdir, **kw)
        return finds, out.getvalue()

    def gone(self):
        with library.connect() as con:
            return [r[0] for r in con.execute("SELECT id FROM sources WHERE status = 'gone'")]

    def starts_apart(self):
        """The shortest time between two videos asked (the login's second try belongs to the same video)."""
        t = [at for _v, at, cookies in self.yt.asked if not cookies]
        return min(b - a for a, b in zip(t, t[1:]))


class Refusing(SearchBase):
    def refusing(self, words, first=10, calm=150.0):
        """From the first-th video on, refused until the clock is calm seconds further."""
        state = {}

        def says(vid, n, cookies):
            if n >= first:
                state.setdefault('until', self.clock.now + calm)
            return words if n >= first and self.clock.now < state['until'] else None
        self.yt.says = says


class ThirtyPlaces(Refusing):
    N = 30

    def test_a_calm_search_keeps_the_pace(self):
        finds, text = self.search()
        self.assertEqual({f['status'] for f in finds.values()}, {'strong'})
        self.assertGreaterEqual(self.starts_apart(), 6.0)
        self.assertNotIn('!!', text)
        self.assertNotIn('refused', text)

    def test_a_refused_video_goes_to_the_end_of_the_line_and_the_rest_goes_on(self):
        self.refusing(BUSY)
        self.check(*self.search())
        order, line = [v for v, _t, _c in self.yt.asked], youtube.since(0)
        others = [v for v in dict.fromkeys(order) if v not in line]
        first = next(i for i, v in enumerate(order) if v in line)
        self.assertGreater(order.index(others[-1]), first + 1)                    # the others went on before the line

    def check(self, finds, text):
        order = [v for v, _t, _c in self.yt.asked]
        refused = [v for v in dict.fromkeys(order) if order.count(v) > 1]
        self.assertTrue(refused)
        self.assertGreaterEqual(self.starts_apart(), 6.0)                         # no burst, before or after
        for v in refused:                                                         # never the same one again at once
            i = order.index(v)
            self.assertNotEqual(order[i + 1], v)
        line = [v for v in youtube.since(0) if not v.startswith('search: ')]      # refused, or not asked while it rested
        self.assertIn(order[-1], line)                                            # the end of the search is the line
        self.assertLessEqual(set(line), set(order))                               # and all of it was asked again
        self.assertEqual({f['status'] for f in finds.values()}, {'strong'})       # every place got its video in the end
        self.assertFalse(any(f.get('refused') for f in finds.values()))
        self.assertEqual(text.count('!!'), 1)                                     # one warning
        self.assertIn('the end of the line', text)
        self.assertEqual(self.gone(), [])                                         # nothing written off
        self.assertNotIn('gave nothing', text)


class TwelvePlaces(Refusing):
    def test_youtubes_other_words_for_too_much_are_no_gone_video_either(self):
        """"Video unavailable. This content isn't available, try again later": about us, not about the video."""
        self.refusing(LIMIT)
        ThirtyPlaces.check(self, *self.search())

    def test_while_youtube_rests_the_other_sites_and_the_gifs_go_on(self):
        self.refusing(BUSY, first=1, calm=40.0)
        self.search()
        self.assertTrue(self.dailymotion)
        rest_over = 1000 + youtube.RESTS[0]
        self.assertTrue([i for i, t in self.gifs if t < rest_over])               # GIFs asked before the rest was over
        self.assertEqual(len({v for v, *_ in self.yt.asked[:2]}), 2)              # (the 2nd video asked is another one)

    def test_no_search_is_asked_twice_when_a_place_is_searched_again(self):
        self.refusing(BUSY)
        _finds, text = self.search()
        self.assertIn('-> again: P', text)
        self.assertEqual(len(self.yt.searches), len(set(self.yt.searches)))

    def test_still_refused_at_the_end_the_next_search_tries_just_these(self):
        self.yt.says = lambda vid, n, cookies: BUSY if n >= 20 else None
        finds, text = self.search()
        left = [i for i, f in finds.items() if f.get('refused')]
        self.assertTrue(left)
        self.assertLess(len(left), self.N)
        self.assertIn('YouTube still refuses', text)
        self.assertIn(', '.join(left), text)
        self.assertEqual(text.count('!!'), 1)
        self.assertEqual(self.gone(), [])
        kept = {i: f for i, f in finds.items() if not f.get('refused')}
        with redirect_stdout(io.StringIO()):                                      # its searches get no verdict
            self.assertFalse([r for r in queries.rows_of(finds) if r['item'] in left])
        downloads.reset()                                                         # an hour later, a new run
        self.yt.says, self.yt.asked = lambda *a: None, []
        finds, text = self.search()
        self.assertEqual({f['status'] for f in finds.values()}, {'strong'})
        self.assertFalse(any(f.get('refused') for f in finds.values()))
        self.assertEqual({i: finds[i] for i in kept}, kept)                       # the others were not touched
        self.assertNotIn('nothing new to search', text)

    def test_a_video_that_is_really_gone_is_still_marked_gone(self):
        with redirect_stdout(io.StringIO()):
            self.yt.says = lambda vid, n, cookies: GONE
            assets.remember('yt:hanumanleap', source='youtube', title='Hanuman leaps', folder='yt/hanumanleap')
            assets.search_copy('hanumanleap')
            self.assertEqual(self.gone(), ['yt:hanumanleap'])
            self.yt.says = lambda vid, n, cookies: LIMIT
            assets.remember('yt:sitasmiles1', source='youtube', title='Sita smiles', folder='yt/sitasmiles1')
            self.assertIsNone(assets.search_copy('sitasmiles1'))
        self.assertEqual(self.gone(), ['yt:hanumanleap'])
        self.assertEqual(list(youtube.line()), ['sitasmiles1'])

    def test_no_pace_in_the_settings_is_bursts_as_before(self):
        cfg = json.loads((self.root / 'settings.json').read_text())
        (self.root / 'settings.json').write_text(json.dumps({**cfg, 'download_pace_s': 0}))
        self.search()
        self.assertEqual(self.starts_apart(), 5.0)                                # one after the other, no wait


class TheLogin(SearchBase):
    """YouTube asks for its sign-in check from the 10th video on."""

    def asking(self, accepts=lambda cookies: True, first=10):
        def says(vid, n, cookies):
            if cookies and accepts(cookies):
                return None
            return ROBOT if cookies or n >= first else None
        self.yt.says = says

    def test_a_copy_of_the_login_only_for_the_videos_that_ask(self):
        own = login_file(self.logins / 'www.youtube.com_cookies.txt')
        before = own.read_bytes()

        def accepts(cookies):                            # (yt-dlp writes the file back)
            cookies.write_text(cookies.read_text(encoding='utf-8') + '# written back\n', encoding='utf-8')
            return True
        self.asking(accepts)
        finds, text = self.search()
        with_login = [c for _v, _t, c in self.yt.asked if c]
        self.assertTrue(with_login)
        self.assertFalse(any(c for _v, _t, c in self.yt.asked[:9]))                # not before YouTube asks
        self.assertNotIn(own, with_login)
        self.assertEqual(own.read_bytes(), before)                                # his export stays as it was
        for (v, _t, c), (w, _u, _d) in zip(self.yt.asked[1:], self.yt.asked):
            if c:
                self.assertEqual(v, w)                                            # each asked without a login first
        self.assertEqual({f['status'] for f in finds.values()}, {'strong'})
        self.assertNotIn('!!', text)

    def test_a_login_that_dies_is_dropped_with_one_warning_that_says_how(self):
        login_file(self.logins / 'www.youtube.com_cookies.txt')
        tries = []

        def accepts(cookies):
            tries.append(1)
            if len(tries) >= 4:
                login_file(cookies, alive=False)          # YouTube takes the login out of the file
                return False
            return True
        self.asking(accepts)
        _finds, text = self.search()
        self.assertEqual(len(tries), 4)                                           # never tried again
        self.assertEqual(text.count('!!'), 1)
        for words in ('did not accept the login in www.youtube.com_cookies.txt', 'incognito', 'robots.txt',
                      'Paste the path of that file here', "Don't log out"):
            self.assertIn(words, text)
        self.assertEqual(self.gone(), [])

    def test_a_dead_file_is_seen_before_the_search_and_never_sent(self):
        login_file(self.logins / 'www.youtube.com_cookies.txt', alive=False)
        self.asking()
        _finds, text = self.search()
        self.assertIn('no login is left in your YouTube login file www.youtube.com_cookies.txt', text.split('-> 1/12')[0])
        self.assertFalse([c for _v, _t, c in self.yt.asked if c])
        self.assertEqual(text.count('!!'), 1)
        self.assertNotIn('made-up', text)                                         # never a value of the file

    def test_a_new_login_file_while_it_runs_and_the_line_is_tried_at_once(self):
        path = self.logins / 'www.youtube.com_cookies.txt'
        self.asking(first=4)
        self.clock.at[1000 + 45] = lambda: login_file(path)                       # he pastes it 45 s into the search
        finds, text = self.search()
        self.assertIn('a new YouTube login file is there', text)
        self.assertLess(text.index('a new YouTube login file is there'), text.index('-> 12/12'))
        self.assertLess(text.index('-> again: P'), text.index('-> 12/12'))        # not only at the end
        self.assertEqual({f['status'] for f in finds.values()}, {'strong'})
        self.assertFalse(any(f.get('refused') for f in finds.values()))

    def test_an_age_check_is_about_the_video_not_about_us(self):
        """Without a login it waits in the line, but YouTube is not rested and no warning is shown for it."""
        self.yt.says = lambda vid, n, cookies: AGE if n == 1 else None
        with redirect_stdout(io.StringIO()):
            self.assertIsNone(assets.search_copy('ravanlaughs'))
            self.assertEqual(youtube.line(), {'ravanlaughs': 'age'})
            self.assertFalse(youtube.resting())
            self.assertIsNotNone(assets.search_copy('hanumanleap'))
            self.assertEqual(downloads.try_again(assets.search_copy, youtube.line()), [])   # no login: not asked
            login_file(self.logins / 'cookies.txt')
            self.assertEqual(downloads.try_again(assets.search_copy, youtube.line()), ['ravanlaughs'])


class ThePieces(SearchBase):
    """--place has nothing else to do: a refused piece is waited for, 3 times at most."""

    def setUp(self):
        super().setUp()

        def says(vid, n, cookies):
            return BUSY if self.clock.now < self.until else None
        self.yt.says = says

    def test_it_waits_and_gets_the_piece(self):
        self.until = 1000 + 100.0
        with redirect_stdout(io.StringIO()), mock.patch.object(lf, 'web_length', lambda *a, **k: (90.0, '')):
            pth, _off, refused = broll._piece('yt:hanumanleap', 3.0, 6.0, 1080)
        self.assertTrue(pth and Path(pth).exists())
        self.assertFalse(refused)

    def test_it_gives_up_after_the_third_rest_and_says_why(self):
        self.until = 1e9
        with redirect_stdout(io.StringIO()), mock.patch.object(lf, 'web_length', lambda *a, **k: (90.0, '')):
            pth, _off, refused = broll._piece('yt:hanumanleap', 3.0, 6.0, 1080)
            self.assertEqual(len(self.yt.asked), 1 + len(youtube.RESTS))
            broll._piece('yt:sitasmiles1', 3.0, 6.0, 1080)
        self.assertIsNone(pth)
        self.assertTrue(refused)
        self.assertEqual(len(self.yt.asked), 1 + len(youtube.RESTS))              # (the next one isn't asked at all)
        self.assertEqual(self.gone(), [])


class HowLongItTakes(SearchBase):
    def test_the_estimate_at_the_start_and_every_ten_places(self):
        """`--steps` and the search say the same; a place already searched, a GIF and a file of his cost no video."""
        first = broll.search_time(self.pdir, json.loads((self.pdir / 'plan.json').read_text(encoding='utf-8')))
        self.assertIn('about 15 min for 12 places', first)
        _finds, text = self.search()
        self.assertTrue(text.startswith(first))
        self.assertEqual(len(re.findall(r'-> 10 of 12 places in .*: about .* left', text)), 1)
        self.assertIn('the first estimate was 15 min', text)
        self.assertEqual(broll.search_time(self.pdir, json.loads((self.pdir / 'plan.json').read_text(encoding='utf-8'))),
                         '-> the search: every place is searched already')

    def test_his_own_files_and_the_gifs_are_no_internet_places(self):
        plan = json.loads((self.pdir / 'plan.json').read_text(encoding='utf-8'))
        plan['items'][0]['type'] = 'gif_slot'
        (self.pdir / 'mine').mkdir()
        (self.pdir / 'mine' / 'P2.mp4').write_bytes(b'x')
        self.assertIn('for 10 places on the internet, and 1 without the internet', broll.search_time(self.pdir, plan))

    def test_what_was_measured_goes_to_the_stopwatch(self):
        facts = []
        with mock.patch.object(estimate, 'clock', lambda **f: facts.append(f['counts'])):
            self.search()
        self.assertEqual((facts[0]['places'], facts[0]['quick']), (12, 0))
        self.assertEqual(facts[0]['videos'], len({v for v, *_ in self.yt.asked}))


class WhatTheOwnerReads(unittest.TestCase):
    def test_the_docs_and_skills_say_what_to_do(self):
        from editkaro.common import ROOT
        guide = (ROOT / 'docs' / 'user-guide.md').read_text(encoding='utf-8')
        part = guide.split('### YouTube asks you to sign in')[1].split('\n### ')[0]
        for words in ('robots.txt', 'incognito', 'python run.py login'):
            self.assertIn(words, part)
        for name in ('broll', 'full-edit'):
            text = (ROOT / '.claude' / 'skills' / name / 'SKILL.md').read_text(encoding='utf-8')
            self.assertTrue(re.search(r'YOUTUBE NEEDS A NEW LOGIN FILE', text), name)
            self.assertIn('python run.py login', text)

    def test_claude_asks_for_the_login_so_nobody_misses_it(self):
        from editkaro.common import ROOT
        rule = (ROOT / 'CLAUDE.md').read_text(encoding='utf-8').split('**When YouTube asks for a login')[1].split('\n- **')[0]
        self.assertIn('AskUserQuestion', rule)
        self.assertIn('Never print', rule)
        skills = [(ROOT / '.claude' / 'skills' / n / 'SKILL.md').read_text(encoding='utf-8')
                  for n in ('broll', 'full-edit', 'style-card')]
        for text in [rule, *skills]:                       # the same words everywhere: a heading he sees, then a question
            self.assertIn('🔑 YouTube needs your login', text)
            self.assertIn('Paste the path of the new file here?', text)
            self.assertIn('YOUTUBE NEEDS A NEW LOGIN FILE', text)
        self.assertIn('YOUTUBE NEEDS A NEW LOGIN FILE', youtube.login_warning(None))

    def test_the_readme_says_when_and_how(self):
        from editkaro.common import ROOT
        text = (ROOT / 'README.md').read_text(encoding='utf-8')
        part = text.split('When YouTube asks you to sign in')[1].split('\n## ')[0]
        for words in ("You don't do this for every edit", 'incognito', 'robots.txt', youtube.NEW_NAME,
                      'python run.py login', 'as safe as a password', 'user-guide.md#youtube-asks-you-to-sign-in'):
            self.assertIn(words, part)


if __name__ == '__main__':
    unittest.main()
