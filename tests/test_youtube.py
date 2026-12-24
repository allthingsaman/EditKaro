"""1.0.0: YouTube's sign-in check ("confirm you're not a bot"), as ClipKaro 3: your login (a cookies file) is sent
only when YouTube asks, and found by itself. EK-017: only for the video that asks, as a copy, checked before it is used;
`python run.py login`."""
import io
import os
import subprocess
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from editkaro import youtube

ASKS = "ERROR: [youtube] abc: Sign in to confirm you're not a bot. Use --cookies-from-browser or --cookies"


class FindsTheFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.top = Path(self.tmp.name)
        self.ek = self.top / 'EditKaro'
        self.ck = self.top / 'ClipKaro'
        self.ek.mkdir()
        self.ck.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_none_when_there_is_no_login(self):
        self.assertIsNone(youtube.find_cookies_file({}, self.ek))

    def test_the_browser_extension_name_is_found_and_cookies_txt_comes_first(self):
        ext = self.ek / 'www.youtube.com_cookies.txt'
        ext.write_text('# Netscape HTTP Cookie File\n')
        self.assertEqual(youtube.find_cookies_file({}, self.ek), ext)
        own = self.ek / 'cookies.txt'
        own.write_text('# Netscape HTTP Cookie File\n')
        os.utime(own, (time.time() - 1000, time.time() - 1000))     # older, but its name wins
        self.assertEqual(youtube.find_cookies_file({}, self.ek), own)

    def test_clipkaros_login_next_door_is_shared(self):
        theirs = self.ck / 'www.youtube.com_cookies.txt'
        theirs.write_text('x')
        self.assertEqual(youtube.find_cookies_file({}, self.ek), theirs)
        mine = self.ek / 'cookies.txt'
        mine.write_text('x')
        self.assertEqual(youtube.find_cookies_file({}, self.ek), mine)     # EditKaro's own wins

    def test_the_setting_wins_and_a_missing_one_is_said(self):
        (self.ek / 'cookies.txt').write_text('x')
        named = self.top / 'elsewhere.txt'
        named.write_text('x')
        self.assertEqual(youtube.find_cookies_file({'cookies_file': str(named)}, self.ek), named)
        out = io.StringIO()
        with redirect_stdout(out):
            got = youtube.find_cookies_file({'cookies_file': 'gone.txt'}, self.ek)
        self.assertEqual(got, self.ek / 'cookies.txt')
        self.assertIn('not found', out.getvalue())


def login_file(path, names=('SID', 'LOGIN_INFO', '__Secure-3PAPISID'), ends=4000000000, site='.youtube.com', http=''):
    Path(path).write_text('# Netscape HTTP Cookie File\n\n' + ''.join(
        f'{http}{site}\tTRUE\t/\tTRUE\t{ends}\t{n}\tmade-up\n' for n in names), encoding='utf-8')
    return Path(path)


class TheLoginFile(unittest.TestCase):
    """EK-017: a login file is looked at by the names of its entries, never their values, and put in its place."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.top = Path(self.tmp.name)
        self.f = self.top / 'www.youtube.com_cookies.txt'

    def tearDown(self):
        self.tmp.cleanup()

    def test_is_a_login_in_it(self):
        self.assertTrue(youtube.has_login(login_file(self.f)))
        self.assertTrue(youtube.has_login(login_file(self.f, http='#HttpOnly_')))        # (how some exports write it)
        self.assertTrue(youtube.has_login(login_file(self.f, ends=0)))                   # (until the browser closes)
        self.assertFalse(youtube.has_login(login_file(self.f, ('SID', '__Secure-3PAPISID'))))   # YouTube took it out
        self.assertFalse(youtube.has_login(login_file(self.f, ('LOGIN_INFO',))))
        self.assertFalse(youtube.has_login(login_file(self.f, ends=1000000000)))         # run out
        self.assertFalse(youtube.has_login(login_file(self.f, site='.example.com')))
        self.f.write_text('no cookies at all', encoding='utf-8')
        self.assertIsNone(youtube.entries(self.f))
        self.assertIsNone(youtube.entries(self.top / 'nothing.txt'))

    def test_a_dead_file_never_hides_a_good_one(self):
        ek, ck = self.top / 'EditKaro', self.top / 'ClipKaro'
        ek.mkdir()
        ck.mkdir()
        login_file(ek / 'cookies.txt', ('SID',))
        good = login_file(ck / 'www.youtube.com_cookies.txt')
        with mock.patch.object(youtube, 'ROOT', ek), mock.patch.object(youtube, 'settings', lambda: {}), \
                mock.patch.dict(os.environ, {'EDITKARO_KEYS': ''}):
            self.assertEqual(youtube.login(), good)
            self.assertIsNone(youtube.look_at_login())

    def test_the_tests_never_see_the_owners_login(self):
        with mock.patch.dict(os.environ, {'EDITKARO_KEYS': 'off'}):
            self.assertEqual(youtube.cookies_files(), [])

    def test_a_new_export_is_checked_and_put_in_its_place(self):
        root = self.top / 'EditKaro'
        root.mkdir()
        new = login_file(self.f)
        to, wrong = youtube.put_in_place(f'"{new}"', {}, root)
        self.assertEqual((to, wrong), (root / youtube.NEW_NAME, None))
        self.assertTrue(youtube.has_login(to))
        self.assertEqual(youtube.put_in_place(new, {'cookies_file': 'mine/yt.txt'}, root)[0], root / 'mine' / 'yt.txt')
        before = to.read_bytes()
        for bad, words in ((login_file(self.f, ('SID',)), 'no YouTube login in'), (self.top / 'gone.txt', 'no file at')):
            to_bad, why = youtube.put_in_place(bad, {}, root)
            self.assertIsNone(to_bad)
            self.assertIn(words, why)
        self.assertEqual(to.read_bytes(), before)                        # a bad one never replaces the one there

    @unittest.skipUnless(os.name == 'nt', "Git Bash's paths")
    def test_a_path_as_git_bash_writes_it(self):
        new = login_file(self.f).resolve()
        bash = '/' + str(new)[0].lower() + str(new)[2:].replace('\\', '/')
        self.assertIsNone(youtube.put_in_place(bash, {}, self.top / 'EditKaro')[1])

    def test_the_command_shows_no_value(self):
        login_file(self.f, ('SID',))
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(youtube, 'cookies_files', lambda: [self.f]), \
                mock.patch('sys.argv', ['login']):
            youtube.main()
        self.assertIn('no login in it', out.getvalue())
        self.assertIn('robots.txt', out.getvalue())
        self.assertNotIn('made-up', out.getvalue())


class SignInCheck(unittest.TestCase):
    """The login is sent only for a video that asks (tests/test_refused.py: a whole search)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = login_file(Path(self.tmp.name) / 'cookies.txt')
        self.calls = []
        self.accepts = True

        def fake(cmd, timeout):
            self.calls.append(cmd)
            if '--cookies' in cmd and self.accepts:
                return subprocess.CompletedProcess(cmd, 0, 'ok\n', '')
            return subprocess.CompletedProcess(cmd, 1, '', ASKS)
        self.patches = [mock.patch.object(youtube, '_run', fake), mock.patch.object(youtube, 'cookies_files', lambda: [self.file])]
        for p in self.patches:
            p.start()
        youtube.reset()

    def tearDown(self):
        youtube.reset()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_no_login_sent_until_youtube_asks_for_this_video(self):
        for vid in ('hanumanleap', 'sitasmiles1'):
            self.calls.clear()
            with redirect_stdout(io.StringIO()):
                r = youtube.run('--print', 'id', f'https://www.youtube.com/watch?v={vid}')
            self.assertEqual((r.returncode, r.refused, r.cookies_file), (0, False, str(self.file)))
            self.assertEqual([('--cookies' in c) for c in self.calls], [False, True])
            self.assertNotIn(str(self.file), self.calls[1])                # a copy

    def test_an_old_login_gets_its_warning_once_and_is_not_tried_again(self):
        self.accepts = False
        out = io.StringIO()
        with redirect_stdout(out):
            r = youtube.run('hanumanleap')
            youtube.run('sitasmiles1')
        self.assertEqual((r.returncode, r.refused), (1, True))
        self.assertEqual(out.getvalue().count('did not accept the login in cookies.txt'), 1)
        self.assertEqual(sum('--cookies' in c for c in self.calls), 1)
        self.assertIsNone(youtube.login())
        login_file(self.file, ('SID', 'LOGIN_INFO', 'SAPISID'))            # a new export in the same place
        self.assertEqual(youtube.login(), self.file)
        self.assertTrue(youtube.new_login())

    def test_another_site_gets_no_login_and_no_rest(self):
        with redirect_stdout(io.StringIO()):
            r = youtube.run('https://www.dailymotion.com/video/x7hanuman')
        self.assertEqual((r.refused, len(self.calls)), (False, 1))
        self.assertFalse(youtube.resting())
        self.assertEqual(youtube.line(), {})

    def test_no_file_says_how_to_make_one_and_other_errors_say_nothing_more(self):
        self.assertIn('Get cookies.txt LOCALLY', youtube.problem(ASKS))
        self.assertIn('EditKaro folder', youtube.problem(ASKS))
        self.assertEqual(youtube.problem('ERROR: Video unavailable'), 'ERROR: Video unavailable')
        self.assertIsNone(youtube.tip('HTTP Error 403'))


if __name__ == '__main__':
    unittest.main()
