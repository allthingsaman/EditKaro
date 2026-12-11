"""1.0.0: YouTube's sign-in check ("confirm you're not a bot"), as ClipKaro 3: your login (a cookies file) is sent
only when YouTube asks, found by itself, and kept for the next downloads of the run."""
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


class SignInCheck(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.accepts = True

        def fake(cmd, timeout):
            self.calls.append(cmd)
            if '--cookies' in cmd and self.accepts:
                return subprocess.CompletedProcess(cmd, 0, 'ok\n', '')
            return subprocess.CompletedProcess(cmd, 1, '', ASKS)
        self.patches = [mock.patch.object(youtube, '_run', fake),
                        mock.patch.object(youtube, 'find_cookies_file', return_value=Path('/x/cookies.txt')),
                        mock.patch.dict(youtube.signed_in, {'file': None}),
                        mock.patch.dict(youtube._told, {'tip': False})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_no_login_sent_until_youtube_asks_then_it_is_kept(self):
        with redirect_stdout(io.StringIO()):
            r = youtube.run('--print', 'id', 'url1')
        self.assertEqual(r.returncode, 0)
        self.assertNotIn('--cookies', self.calls[0])
        self.assertIn('--cookies', self.calls[1])
        self.assertEqual(youtube.signed_in['file'], str(Path('/x/cookies.txt')))
        with redirect_stdout(io.StringIO()):
            youtube.run('--print', 'id', 'url2')
        self.assertEqual(len(self.calls), 3)                               # straight in with the login
        self.assertIn('--cookies', self.calls[2])

    def test_an_old_login_gets_its_tip_once(self):
        self.accepts = False
        out = io.StringIO()
        with redirect_stdout(out):
            r = youtube.run('url1')
            youtube.run('url2')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(out.getvalue().count('did not accept the login in cookies.txt'), 1)
        self.assertIsNone(youtube.signed_in['file'])

    def test_no_file_says_how_to_make_one_and_other_errors_say_nothing_more(self):
        self.assertIn('Get cookies.txt LOCALLY', youtube.problem(ASKS))
        self.assertIn('EditKaro folder', youtube.problem(ASKS))
        self.assertEqual(youtube.problem('ERROR: Video unavailable'), 'ERROR: Video unavailable')
        self.assertIsNone(youtube.tip('HTTP Error 403'))


if __name__ == '__main__':
    unittest.main()
