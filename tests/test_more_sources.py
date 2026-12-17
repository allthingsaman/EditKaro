"""2.1.0 (vision 012, phase 1): the page reader and GIFs as real sources. Saved made-up pages (Ramayan GIFs), a tiny
GIF made by ffmpeg, no internet, never the owner's library."""
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, broll, library, moments  # noqa: E402

TENOR_LIKE = ('<html><head><title>Hanuman bows - Tenor</title>'
              '<meta property="og:title" content="Hanuman bows to Ram GIF">'
              '<meta property="og:site_name" content="Tenor">'
              '<meta property="og:video" content="https://media.example.test/hanuman-bows.mp4">'
              '<meta property="og:video:type" content="video/mp4">'
              '<meta property="og:image" content="https://media.example.test/hanuman-bows.gif"></head><body></body></html>')
TUMBLR_LIKE = ('<html><head><meta property="og:title" content="sita smiling">'
               '<meta property="og:image" content="https://64.media.example.test/sita-smile.gif"></head>'
               '<body><img src="/avatar.png" width="64" height="64"></body></html>')
PIN_LIKE = ('<html><head><meta property="og:image" content="https://i.example.test/ravan-still.jpg">'
            '<meta property="og:video" content="https://v.example.test/embed/ravan"><meta property="og:video:type" '
            'content="text/html"></head><body>'
            '<img src="/small.gif" width="40" height="40"><img src="https://i.example.test/big.gif" width="400" '
            'height="300"></body></html>')
BLOG_LIKE = '<html><body><p>Ram and Sita.</p><video src="clips/ram.mp4"></video></body></html>'
NOTHING = '<html><head><title>A page about Lanka</title></head><body><img src="lanka.jpg"></body></html>'


def tiny_gif(path):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=64x48:rate=10:duration=1',
                    str(path)], check=True)


class Reader(unittest.TestCase):
    def test_a_tenor_like_page_gives_its_clip_first(self):
        got = assets.parse_page(TENOR_LIKE, 'https://tenor.test/view/hanuman-bows-1')
        self.assertEqual(got['video'], 'https://media.example.test/hanuman-bows.mp4')
        self.assertEqual(got['gif'], 'https://media.example.test/hanuman-bows.gif')
        self.assertEqual((got['title'], got['site']), ('Hanuman bows to Ram GIF', 'Tenor'))

    def test_a_tumblr_like_page_gives_its_gif(self):
        got = assets.parse_page(TUMBLR_LIKE, 'https://fans.tumblr.test/post/1')
        self.assertIsNone(got['video'])
        self.assertEqual(got['gif'], 'https://64.media.example.test/sita-smile.gif')

    def test_an_embed_player_is_not_a_clip_and_the_biggest_gif_wins(self):
        got = assets.parse_page(PIN_LIKE, 'https://pins.test/pin/9')
        self.assertIsNone(got['video'])
        self.assertEqual(got['gif'], 'https://i.example.test/big.gif')

    def test_a_video_tag_with_a_relative_address(self):
        got = assets.parse_page(BLOG_LIKE, 'https://blog.test/ram/')
        self.assertEqual(got['video'], 'https://blog.test/ram/clips/ram.mp4')

    def test_a_page_with_no_media(self):
        got = assets.parse_page(NOTHING, 'https://news.test/lanka')
        self.assertEqual((got['video'], got['gif']), (None, None))

    def test_page_media_prefers_the_clip_and_says_why_when_nothing(self):
        with mock.patch.object(assets, '_page_html', lambda u: (TENOR_LIKE, u)):
            got = assets.page_media('https://tenor.test/view/x')
        self.assertEqual((got['kind'], got['url']), ('video', 'https://media.example.test/hanuman-bows.mp4'))
        with mock.patch.object(assets, '_page_html', lambda u: (NOTHING, u)):
            self.assertIsNone(assets.page_media('https://news.test/lanka'))
        self.assertIn('no GIF or clip', assets.page_media.why)

    def test_a_sign_in_page_is_skipped(self):
        import urllib.error
        err = urllib.error.HTTPError('https://x.test', 403, 'no', {}, None)
        with mock.patch.object(assets, '_page_html', mock.Mock(side_effect=err)):
            self.assertIsNone(assets.page_media('https://x.test/p'))
        self.assertIn('sign-in', assets.page_media.why)
        with mock.patch.object(assets, '_page_html', lambda u: (TENOR_LIKE, 'https://x.test/login?next=/p')):
            self.assertIsNone(assets.page_media('https://x.test/p'))

    def test_link_kinds(self):
        self.assertEqual(assets.link_kind('https://media.example.test/a/hanuman.gif?x=1')[0], 'gif')
        self.assertEqual(assets.link_kind('https://tenor.com/view/hanuman-bows-123')[0], 'page')
        self.assertEqual(assets.link_kind('https://someone.tumblr.com/post/5')[0], 'page')
        self.assertEqual(assets.link_kind('https://giphy.com/gifs/ramayan-hanuman-CCCCCCCC')[0], 'giphy')
        self.assertEqual(assets.link_kind('https://dailymotion.test/video/x1')[0], 'video')
        self.assertEqual(assets.link_kind('https://i.example.test/sita.jpg')[0], 'picture')


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib'
        self.patches = [mock.patch.object(assets, 'library', lambda: self.lib),
                        mock.patch.object(assets, 'CACHE', self.root),
                        mock.patch.object(library, 'settings', lambda: {})]
        for p in self.patches:
            p.start()
        self.gif = self.root / 'hanuman.gif'
        tiny_gif(self.gif)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_a_gif_becomes_an_mp4_played_again_and_the_original_stays(self):
        out = assets.gif_to_mp4(self.gif, self.root / 'hanuman.mp4', loop_s=12.0, plays=3)
        self.assertTrue(out.exists())
        self.assertEqual(assets._codec(out), 'h264')
        n = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                  str(out)], capture_output=True, text=True).stdout)
        self.assertGreater(n, 2.5)                  # a 1 s GIF: 3 plays at most, not 12
        self.assertLess(n, 3.6)
        self.assertTrue(self.gif.exists())
        once = assets.gif_to_mp4(self.gif, self.root / 'once.mp4', loop_s=0.5, plays=3)
        m = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                  str(once)], capture_output=True, text=True).stdout)
        self.assertLess(m, 1.5)                     # already long enough: not repeated

    def given(self, links):
        data = self.gif.read_bytes()
        notes = []
        with mock.patch.object(assets, '_media_bytes', lambda u: data), \
                mock.patch.object(assets, '_page_html', lambda u: (TUMBLR_LIKE if 'tumblr' in u else TENOR_LIKE, u)), \
                mock.patch.object(moments, 'fingerprint', lambda v, f, **k: {'z': 1}):
            return assets.given_sources(links, notes), notes

    def test_a_direct_gif_link_and_a_gif_page_both_work_and_are_one_source(self):
        (videos, pictures), notes = self.given(['https://media.example.test/a/hanuman.gif'])
        self.assertEqual(len(videos), 1)
        v = videos[0]
        h = hashlib.sha1(self.gif.read_bytes()).hexdigest()[:12]
        self.assertEqual(v['asset'], f'web:{h}')
        self.assertTrue(v['gif'] and v['given'])
        self.assertTrue(Path(v['video']).exists())
        self.assertTrue((self.lib / 'web' / h / 'original.gif').exists())
        (videos2, _), _ = self.given(['https://fans.tumblr.test/post/1'])    # the same file from another site
        self.assertEqual(videos2[0]['asset'], v['asset'])
        self.assertEqual(videos2[0]['video'], v['video'])
        self.assertEqual(notes[0]['results'], 1)
        rec = assets.index()['assets'][v['asset']]
        self.assertIn('GIF', rec['title'])
        self.assertIn('copyright', rec['licence'])

    def test_a_page_link_yt_dlp_does_not_know_goes_to_the_page_reader(self):
        data = self.gif.read_bytes()
        with mock.patch.object(assets, 'link_video', lambda u, f: None), \
                mock.patch.object(assets, '_media_bytes', lambda u: data), \
                mock.patch.object(assets, '_page_html', lambda u: (TUMBLR_LIKE, u)), \
                mock.patch.object(moments, 'fingerprint', lambda v, f, **k: {'z': 1}):
            videos, _ = assets.given_sources(['https://blog.test/sita-smiles'], [], found=True)
        self.assertEqual(len(videos), 1)
        self.assertTrue(videos[0].get('found') and videos[0]['gif'])
        self.assertNotIn('given', videos[0])

    def test_a_page_with_nothing_gives_nothing_and_is_noted(self):
        with mock.patch.object(assets, '_page_html', lambda u: (NOTHING, u)):
            notes = []
            videos, pictures = assets.given_sources(['https://tenor.com/view/nothing'], notes)
        self.assertEqual((videos, pictures, notes[0]['results']), ([], [], 0))

    def test_the_library_knows_it_as_a_gif(self):
        from editkaro import library_files as lf
        self.assertEqual(lf.kind_of('web/abc123/gif.mp4'), 'gif')
        self.assertEqual(lf.kind_of('web/abc123/original.gif'), 'gif')


def place(dur, kind=None, **kw):
    return {'id': 'P1', 'type': 'broll', 'kind': 'movie_clip', 'dur': dur,
            'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'who': 'Hanuman'}, **kw}


class Alongside(unittest.TestCase):
    def test_short_and_mood_places_try_gifs_beside_the_videos(self):
        with mock.patch.object(broll, 'settings', lambda: {}):
            self.assertTrue(broll.gifs_alongside(place(3.0), 3.0, {'kind': 'intro'}))
            self.assertTrue(broll.gifs_alongside(place(8.0), 8.0, {'kind': 'mood'}))
            self.assertFalse(broll.gifs_alongside(place(8.0), 8.0, {'kind': 'intro'}))
            self.assertFalse(broll.gifs_alongside(place(3.0), 3.0, {'kind': 'exact'}))     # an exact scene: videos first
            self.assertFalse(broll.gifs_alongside(place(8.0, clip_kind='scene'), 8.0, None))
            self.assertTrue(broll.gifs_alongside(place(8.0, clip_kind='vibe'), 8.0, None))

    def test_the_way_back(self):
        with mock.patch.object(broll, 'settings', lambda: {'gif_alongside': False}):
            self.assertFalse(broll.gifs_alongside(place(3.0), 3.0, {'kind': 'mood'}))

    def search(self, item, status, have_gifs=True):
        src = {'asset': 'yt:aaaaaaaaaaa', 'title': 'Hanuman scene', 'official': True, 'fp': {}, 'video': 'a.mp4'}
        gif = {'asset': 'giphy:G1', 'title': 'GIF', 'official': False, 'video': 'g.mp4', 'in': 0.0, 'out': 2.0,
               'shot': [0.0, 2.0], 'at': 0.0, 'score': 0.1, 'z': 0.1, 'gif': True}
        yt = {'asset': 'yt:aaaaaaaaaaa', 'title': 'Hanuman scene', 'official': True, 'in': 0.0, 'out': 3.0,
              'shot': [0.0, 3.0], 'at': 1.0, 'score': 0.9, 'z': 4.0}
        calls = []
        patches = [mock.patch.object(broll, '_video_sources', lambda *a, **k: [src]),
                   mock.patch.object(broll, 'steps_on', lambda: False),
                   mock.patch.object(broll, 'settings', lambda: {'broll_fan_material': False}),
                   mock.patch.object(assets, 'settings', lambda: {}),
                   mock.patch.object(moments, 'candidates', lambda *a, **k: ([dict(yt)], status)),
                   mock.patch.object(broll, 'by_quality', lambda c, reorder=True: c),
                   mock.patch.object(broll, 'other_kind_of_source',
                                     lambda *a, **k: (calls.append(1), [dict(gif)] if have_gifs else [])[1])]
        for p in patches:
            p.start()
        try:
            return broll.search_item(item, {}), calls
        finally:
            for p in patches:
                p.stop()

    def test_a_clear_clip_for_a_short_place_still_goes_to_the_judge_with_a_gif(self):
        f, calls = self.search(place(3.0, clip_kind='vibe'), 'strong')
        self.assertEqual(len(calls), 1)
        self.assertEqual(f['status'], 'weak')                     # the judge decides, not the quick check
        self.assertEqual([c['asset'] for c in f['candidates']], ['yt:aaaaaaaaaaa', 'giphy:G1'])

    def test_a_clear_clip_for_a_long_scene_has_no_gifs(self):
        f, calls = self.search(place(9.0, clip_kind='scene'), 'strong')
        self.assertEqual((calls, f['status']), ([], 'strong'))

    def test_without_a_clear_clip_the_gifs_come_as_before(self):
        f, calls = self.search(place(9.0, clip_kind='scene'), 'weak')
        self.assertEqual(len(calls), 1)
        self.assertIn('giphy:G1', [c['asset'] for c in f['candidates']])

    def test_the_judge_is_told_the_site_of_a_gif(self):
        self.assertIn('a GIF on Tenor', broll._source_kind({'gif': True, 'site': 'Tenor'}))
        self.assertIn('a GIF on GIPHY', broll._source_kind({'gif': True}))


if __name__ == '__main__':
    unittest.main()
