"""1.0.0: the free starter sounds (as ClipKaro 3.1) and built-in sounds only for moods your folder lacks."""
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from editkaro import polish, sounds


class Starter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mine = Path(self.tmp.name) / 'sounds'
        self.mine.mkdir()
        self.calls = []
        self.fail = set()

        def fake_urlopen(req, timeout=30):
            url = req.full_url
            self.calls.append(url)
            if any(f'/{sid}/' in url for sid in self.fail):
                raise OSError('no internet')
            return io.BytesIO(b'\xff\xfb' + b'0' * 5000)
        self.patches = [mock.patch.object(sounds, 'MINE', self.mine),
                        mock.patch.object(sounds, 'chosen', return_value=(self.mine, "EditKaro's own")),
                        mock.patch('urllib.request.urlopen', fake_urlopen)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_all_of_it_then_only_what_failed_and_never_a_deleted_one(self):
        self.fail = {2299, 586}
        added = sounds.starter(quiet=True)
        total = sum(len(v) for v in sounds.STARTER.values())
        self.assertEqual(added, total - 2)
        self.assertTrue((self.mine / 'SOURCES.txt').exists())
        (self.mine / 'funny' / 'mixkit-clown-horn-2886.mp3').unlink()      # you didn't like this one
        self.fail, self.calls = set(), []
        self.assertEqual(sounds.starter(quiet=True), 2)                    # only the two that failed
        self.assertEqual(len(self.calls), 2)
        self.assertFalse((self.mine / 'funny' / 'mixkit-clown-horn-2886.mp3').exists())
        log = json.loads((self.mine / '.starter.json').read_text(encoding='utf-8'))
        self.assertIn(2886, log['funny'])

    def test_a_folder_with_only_your_own_sounds_is_left_alone(self):
        (self.mine / 'shock').mkdir()
        (self.mine / 'shock' / 'my-boom.wav').write_bytes(b'x')
        sounds.starter(quiet=True)
        self.assertEqual(sorted(p.name for p in (self.mine / 'shock').iterdir()), ['my-boom.wav'])

    def test_nothing_is_downloaded_when_clipkaro_s_sounds_are_used(self):
        with mock.patch.object(sounds, 'chosen', return_value=(Path('/x/ClipKaro/sounds'), "ClipKaro's, shared with it")):
            self.assertEqual(sounds.starter(quiet=True), 0)
        self.assertEqual(self.calls, [])


class BuiltInFillsIn(unittest.TestCase):
    def test_a_mood_your_folder_lacks_gets_the_built_in_sound_yours_win(self):
        from editkaro import synth
        with tempfile.TemporaryDirectory() as d:
            mine = Path(d) / 'sounds'
            (mine / 'shock').mkdir(parents=True)
            src = next((synth.folder() / 'shock').glob('*.wav'))
            shutil.copy(src, mine / 'shock' / 'my-boom.wav')
            with mock.patch.object(polish, 'folder', return_value=mine), \
                    mock.patch.object(polish, 'settings', return_value={}), \
                    mock.patch.object(polish, 'CACHE', Path(d) / 'cache'):
                cat = polish.sound_catalog()
            by_mood = {}
            for it in cat:
                by_mood.setdefault(it['mood'], []).append(Path(it['path']).name)
            self.assertEqual(by_mood['shock'], ['my-boom.wav'])            # yours, not the built-in boom
            self.assertIn('whoosh', by_mood)                               # the whoosh your folder lacks
            self.assertIn('funny', by_mood)
            with mock.patch.object(polish, 'folder', return_value=mine), \
                    mock.patch.object(polish, 'settings', return_value={'builtin_sounds': False}), \
                    mock.patch.object(polish, 'CACHE', Path(d) / 'cache2'):
                self.assertEqual({it['mood'] for it in polish.sound_catalog()}, {'shock'})   # the way back


if __name__ == '__main__':
    unittest.main()
