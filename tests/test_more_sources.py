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


# ---------------------------------------------------------------- phase 2: Tumblr, KLIPY, the order, the hunt

TUMBLR_ANSWER = {'meta': {'status': 200}, 'response': [
    {'type': 'text', 'blog_name': 'sita-fan', 'post_url': 'https://sita-fan.tumblr.test/post/1', 'summary': 'sita smiling',
     'body': '<p>hi</p><img src="https://64.media.tumblr.test/a/s500x282/sita.gif" data-orig-width="500">'
             '<img src="https://64.media.tumblr.test/a/s64x64/avatar.png">'},
    {'type': 'text', 'blog_name': 'ram-fan', 'post_url': 'https://ram-fan.tumblr.test/post/2', 'summary': 'ram bow',
     'body': '<figure data-npf="{&quot;type&quot;:&quot;video&quot;,&quot;provider&quot;:&quot;tumblr&quot;,'
             '&quot;url&quot;:&quot;https://64.media.tumblr.test/v/ram.mp4&quot;}"></figure>'},
    {'type': 'text', 'blog_name': 'reblog-fan', 'post_url': 'https://r.tumblr.test/post/5', 'body': '<p>x</p>',
     'trail': [{'content_raw': '<figure data-npf=\'{"type":"video","provider":"tumblr","url":"https://v.tumblr.test/o.mov",'
                               '"media":{"type":"video/mp4","url":"https://v.tumblr.test/s720/o.mp4"}}\'></figure>'}]},
    {'type': 'text', 'blog_name': 'plain', 'post_url': 'https://plain.tumblr.test/post/3', 'body': '<p>only words</p>'},
    {'type': 'photo', 'blog_name': 'old-style', 'post_url': 'https://old.tumblr.test/post/4', 'summary': 'lanka',
     'photos': [{'original_size': {'url': 'https://64.media.tumblr.test/old/lanka.gif'}}]}]}


def klipy_item(i, kind='gif'):
    mp4 = {'url': f'https://static.klipy.test/{i}.mp4', 'width': 450, 'height': 336}
    return {'id': i, 'slug': f'hanuman-{i}', 'title': f'Hanuman {i}', 'type': kind,
            'file': {'hd': {'mp4': mp4, 'gif': {'url': 'x.gif'}}, 'sm': {'mp4': mp4}}}


class Keyed:
    """A test that owns a library folder, a keys file in a temp folder, and no internet."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib'
        self.have = {'tumblr': 'T-KEY', 'klipy': 'K-KEY', 'giphy': ['G1', 'G2']}
        self.patches = [mock.patch.object(assets, 'library', lambda: self.lib),
                        mock.patch.object(assets, 'CACHE', self.root),
                        mock.patch.object(assets, 'keys', lambda: self.have),
                        mock.patch.object(library, 'settings', lambda: {})]
        for p in self.patches:
            p.start()
        self.gif = self.root / 'sita.gif'
        tiny_gif(self.gif)
        self.data = self.gif.read_bytes()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()


class TumblrAndKlipy(Keyed, unittest.TestCase):
    def test_what_a_tumblr_post_shows(self):
        got = [assets.tumblr_media(p) for p in TUMBLR_ANSWER['response']]
        self.assertEqual(got[0], [('https://64.media.tumblr.test/a/s500x282/sita.gif', 'gif')])   # the avatar is no GIF
        self.assertEqual(got[1], [('https://64.media.tumblr.test/v/ram.mp4', 'video')])
        self.assertEqual(got[2], [('https://v.tumblr.test/s720/o.mp4', 'video')])    # a reblog, single-quoted data-npf
        self.assertEqual(got[3], [])
        self.assertEqual(got[4], [('https://64.media.tumblr.test/old/lanka.gif', 'gif')])

    def test_tumblr_gives_fan_gifs_credited_to_the_blog_and_forgotten_after_a_while(self):
        import json
        asked = []

        def get(url, params=None, headers=None, timeout=30):
            asked.append((url, dict(params or {})))
            return json.dumps(TUMBLR_ANSWER).encode()
        with mock.patch.object(assets, '_get', get), mock.patch.object(assets, '_media_bytes', lambda u: self.data):
            got = assets.tumblr('ramayan', 3)
        self.assertEqual(asked[0][0], assets.TUMBLR_API)
        self.assertEqual((asked[0][1]['tag'], asked[0][1]['api_key']), ('ramayan', 'T-KEY'))
        self.assertEqual(len(got), 3)                                # the post with no media is left out
        self.assertEqual([g['author'] for g in got], ['sita-fan', 'ram-fan', 'reblog-fan'])
        g = got[0]
        self.assertTrue(g['fan'] and not g['official'])
        self.assertEqual(g['site'], 'Tumblr')
        self.assertTrue(Path(g['file']).exists() and g['file'].endswith('.mp4'))
        rec = assets.index()['assets'][g['id']]
        self.assertTrue(rec['fan'])
        self.assertIn('sita-fan', rec['licence'])
        self.assertEqual(rec['url'], 'https://sita-fan.tumblr.test/post/1')
        days = (__import__('datetime').date.fromisoformat(rec['expires']) - __import__('datetime').date.today()).days
        self.assertEqual(days, assets.GIF_DAYS)

    def test_a_long_fan_clip_is_cut_to_its_first_seconds(self):
        long = self.root / 'long.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=64x48:rate=10:duration=3',
                        '-pix_fmt', 'yuv420p', str(long)], check=True)
        out = assets.gif_to_mp4(long, self.root / 'cut.mp4', loop_s=1.0, max_s=1)
        n = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                  str(out)], capture_output=True, text=True).stdout)
        self.assertLess(n, 1.5)
        self.assertEqual(assets.GIF_MAX_S, 30)

    def test_tumblr_without_a_key_or_with_a_refused_key(self):
        import urllib.error
        self.have.pop('tumblr')
        self.assertEqual(assets.tumblr('ramayan'), [])
        self.have['tumblr'] = 'T-KEY'
        err = urllib.error.HTTPError('https://x.test', 401, 'no', {}, None)
        with mock.patch.object(assets, '_get', mock.Mock(side_effect=err)):
            self.assertEqual(assets.tumblr('ramayan'), [])
        self.assertEqual(assets.keys_now('tumblr'), [])              # rested a day, like the other keys

    def test_klipy_gives_mp4s_and_skips_ads(self):
        import json
        asked = []

        def get(url, params=None, headers=None, timeout=30):
            asked.append((url, dict(params or {})))
            return json.dumps({'result': True, 'data': {'data': [klipy_item(11), klipy_item(12, 'ad'), klipy_item(13)]}}).encode()
        with mock.patch.object(assets, '_get', get), mock.patch.object(assets, '_media_bytes', lambda u: self.data):
            got = assets.klipy('hanuman', 4)
        self.assertIn('K-KEY', asked[0][0])
        self.assertEqual(asked[0][1]['q'], 'hanuman')
        self.assertEqual([g['id'] for g in got], ['klipy:11', 'klipy:13'])
        self.assertEqual(got[0]['site'], 'KLIPY')
        self.assertTrue(Path(got[0]['file']).exists())
        rec = assets.index()['assets']['klipy:11']
        self.assertTrue(rec['expires'])
        self.assertEqual(rec['url'], 'https://klipy.com/gifs/hanuman-11')

    def test_klipy_refused_rests_its_key(self):
        import urllib.error
        err = urllib.error.HTTPError('https://x.test', 403, 'no', {}, None)
        with mock.patch.object(assets, '_get', mock.Mock(side_effect=err)):
            self.assertEqual(assets.klipy('hanuman'), [])
        self.assertEqual(assets.keys_now('klipy'), [])
        self.have.pop('klipy')
        self.assertEqual(assets.klipy('hanuman'), [])

    def test_the_library_knows_them_as_gifs(self):
        from editkaro import library_files as lf
        self.assertEqual(lf.kind_of('tumblr/abc123.mp4'), 'gif')
        self.assertEqual(lf.kind_of('klipy/11.mp4'), 'gif')


class TheOrder(unittest.TestCase):
    item = place(3.0, gif_search='hanuman bows')

    def sources(self, order, z=None, have=None):
        called, z = [], z or {}

        def fake(item, texts, dur, tried, source='giphy'):
            called.append(source)
            return [{'asset': f'{source}:{i}', 'z': z.get(source, 1.0) - i * 0.1, 'gif': True} for i in range(2)]
        with mock.patch.object(broll, 'settings', lambda: {'broll_gif_sources': order} if order else {}), \
                mock.patch.object(broll, 'gif_candidates', fake):
            out = broll.other_kind_of_source(self.item, [], 3.0, [])
        return called, out

    def test_the_default_order_and_the_way_back(self):
        self.assertEqual(broll.GIF_SOURCES, ('giphy', 'tumblr', 'klipy', 'hunt'))
        with mock.patch.object(broll, 'settings', lambda: {}):
            self.assertEqual(broll.gif_sources(), ['giphy', 'tumblr', 'klipy', 'hunt'])
        with mock.patch.object(broll, 'settings', lambda: {'broll_gif_sources': ['klipy', 'nope', 'giphy', 'klipy']}):
            self.assertEqual(broll.gif_sources(), ['klipy', 'giphy'])
        called, _ = self.sources(['giphy'])
        self.assertEqual(called, ['giphy'])                          # GIPHY alone = as before 2.1.0

    def test_each_source_in_order_and_the_hunt_is_not_a_search(self):
        called, out = self.sources(['tumblr', 'hunt', 'giphy'], z={'tumblr': 0.0})
        self.assertEqual(called, ['tumblr'])                         # nothing after "hunt" runs in the search
        self.assertEqual(len(out), 2)

    def test_enough_good_gifs_stop_the_next_source(self):
        called, out = self.sources(None, z={'giphy': 2.0, 'tumblr': 2.0, 'klipy': 2.0})
        self.assertEqual(called, ['giphy', 'tumblr'])                # 2 + 2 good ones are enough: KLIPY not asked
        self.assertEqual(len(out), 4)
        called, out = self.sources(None, z={'giphy': -1.0, 'tumblr': 0.5, 'klipy': 2.0})
        self.assertEqual(called, ['giphy', 'tumblr', 'klipy'])
        self.assertEqual(out[0]['asset'], 'klipy:0')                 # best first

    def test_a_source_without_its_key_is_skipped_once_with_one_line(self):
        broll._NO_KEY_TOLD.clear()
        asked = []
        with mock.patch.object(broll.assets if hasattr(broll, 'assets') else assets, 'key_list', lambda n: []), \
                mock.patch('builtins.print', lambda *a, **k: asked.append(a[0])):
            for _ in range(3):
                self.assertEqual(broll.gif_candidates(self.item, [], 3.0, [], source='klipy'), [])
        self.assertEqual(len(asked), 1)
        self.assertIn('docs/installation.md', asked[0])

    def test_tumblr_tags_as_fans_write_them(self):
        it = place(3.0, subject={'type': 'referenced_film', 'title': 'Ramayan', 'who': 'Hanuman (Dara Singh)'})
        tags = broll.tumblr_tags(it)
        self.assertEqual(tags[0], 'hanuman ramayan')
        self.assertIn('hanuman', tags)
        self.assertLessEqual(len(tags), 3)

    def test_the_judge_and_credits_know_fan_gifs(self):
        c = {'gif': True, 'site': 'Tumblr', 'fan': True, 'asset': 'tumblr:abc'}
        self.assertIn('a GIF on Tumblr, NOT official, fan-made', broll._source_kind(c))
        self.assertTrue(broll._fan(c))
        with tempfile.TemporaryDirectory() as d:
            credits = [{'item': 'P1', 'clean': [1.0, 3.0], 'title': 'GIF on Tumblr: sita (by sita-fan)', 'asset': 'tumblr:abc',
                        'author': 'sita-fan', 'licence': 'fan-made', 'url': 'u'},
                       {'item': 'P2', 'clean': [5.0, 7.0], 'title': 'GIF on KLIPY: ram', 'asset': 'klipy:9',
                        'author': 'KLIPY', 'licence': 'unclear', 'url': 'u'}]
            broll.write_credits(Path(d), credits)
            text = (Path(d) / 'credits.md').read_text(encoding='utf-8')
        self.assertIn('a fan-made GIF on Tumblr', text)
        self.assertIn('GIFs via KLIPY.', text)
        self.assertIn('GIFs from Tumblr blogs: sita-fan.', text)


def empty_project(root, places=6, searches=None):
    """A project with `places` empty places (P1..), one found place (P0), and finds.json."""
    pdir = Path(root) / 'proj'
    (pdir / 'broll').mkdir(parents=True)
    items = [place(3.0, id='P0', at=1.0, what='found one')]
    items += [{**place(2.0 + k, id=f'P{k}', at=10.0 * k, what=f'Hanuman moment {k}', clip_kind='vibe' if k % 2 else 'scene'),
               'gif_search': f'hanuman {k}'} for k in range(1, places + 1)]
    plan = {'items': items}
    finds = {'P0': {'status': 'weak', 'tried': [], 'candidates': [{'asset': 'yt:aaaaaaaaaaa', 'video': 'a.mp4'}]}}
    for it in items[1:]:
        finds[it['id']] = {'status': 'none', 'tried': [{'source': 'youtube', 'query': 'hanuman ramayan', 'results': 0}],
                           'candidates': [{'asset': 'tmdb:1', 'still': True, 'file': 'x.jpg'}] if it['id'] == 'P2' else [],
                           'suggest': None, 'loose': False}
    (pdir / 'plan.json').write_text(__import__('json').dumps(plan), encoding='utf-8')
    (pdir / 'broll' / 'finds.json').write_text(__import__('json').dumps(finds), encoding='utf-8')
    return pdir


class TheHunt(Keyed, unittest.TestCase):
    def setUp(self):
        super().setUp()
        from editkaro import gifhunt
        self.hunt = gifhunt
        self.settings = {}
        self.patches += [mock.patch.object(gifhunt, 'settings', lambda: self.settings),
                         mock.patch.object(broll, 'settings', lambda: self.settings)]
        for p in self.patches[-2:]:
            p.start()
        self.pdir = empty_project(self.root)

    def answer(self, n, body):
        (self.hunt.hdir(self.pdir) / f'hunt-{n:02d}.json').write_text(__import__('json').dumps(body), encoding='utf-8')

    def test_the_empty_places_exact_scenes_first_then_the_shortest(self):
        plan = __import__('json').loads((self.pdir / 'plan.json').read_text())
        finds = __import__('json').loads((self.pdir / 'broll' / 'finds.json').read_text())
        ids = [it['id'] for it in self.hunt.empty_places(plan, finds)]
        self.assertNotIn('P0', ids)                           # a place with a clip is not empty
        self.assertEqual(ids[:3], ['P2', 'P4', 'P6'])         # (a picture only counts as empty); scenes (even k) first
        self.assertEqual(len(ids), 6)

    def test_the_budget_is_two_a_place_and_ten_a_video(self):
        plan = {'items': [{'id': f'P{k}'} for k in range(1, 8)]}
        sh = self.hunt.shares(plan['items'], 10)
        self.assertEqual(sh, {'P1': 2, 'P2': 2, 'P3': 2, 'P4': 2, 'P5': 2})
        self.assertEqual(self.hunt.shares(plan['items'], 3), {'P1': 2, 'P2': 1})
        self.assertEqual(self.hunt.shares(plan['items'], 0), {})

    def test_the_inputs_hold_the_places_and_the_searches_each_may_use(self):
        paths = self.hunt.write_inputs(self.pdir)
        self.assertEqual(len(paths), 1)                       # 5 places a file, 5 places in the budget
        text = paths[0].read_text(encoding='utf-8')
        self.assertIn('EDITKARO GIF HUNT 1 of 1', text)
        self.assertIn('WRITE: broll/hunt/hunt-01.json', text)
        self.assertEqual(text.count('WEB SEARCHES FOR THIS PLACE: 2'), 5)
        self.assertIn('GIF WORDS: hanuman 2', text)
        self.assertIn('ALREADY TRIED', text)
        self.assertNotIn('P0 at', text)
        self.assertEqual(self.hunt._allowed(self.pdir), {f'P{k}': 2 for k in (2, 4, 6, 1, 3)})
        self.settings['gif_hunt_max'] = 4
        self.assertEqual(len(self.hunt.write_inputs(self.pdir)), 1)
        self.assertEqual(len(self.hunt._allowed(self.pdir)), 2)

    def test_the_hunt_is_off_when_asked(self):
        self.assertTrue(self.hunt.on())
        self.settings['gif_hunt'] = False
        self.assertFalse(self.hunt.on())
        self.settings.update({'gif_hunt': True, 'broll_gif_sources': ['giphy', 'tumblr']})
        self.assertFalse(self.hunt.on())

    def test_the_check_names_every_problem(self):
        self.hunt.write_inputs(self.pdir)
        self.assertIn('P2: no answer', '\n'.join(self.hunt.check(self.pdir, quiet=True)))
        good = {'searches': 2, 'links': [{'url': 'https://tenor.test/view/hanuman-1', 'what': 'x'}]}
        self.answer(1, {'places': {'P2': good, 'P4': {'searches': 3, 'links': []},
                                   'P6': {'searches': 1, 'links': [{'url': 'https://tenor.test/search/hanuman-gifs'}]},
                                   'P1': {'searches': 0, 'links': [{'url': 'not an address'}]},
                                   'P3': {'searches': 1, 'links': [{'url': 'https://tenor.test/view/hanuman-1'}]}}})
        text = '\n'.join(self.hunt.check(self.pdir, quiet=True))
        self.assertIn('P4: 3 web searches, only 2 allowed', text)
        self.assertIn('P6: https://tenor.test/search/hanuman-gifs is a search page', text)
        self.assertIn('P1: "not an address" is not a web address', text)
        self.assertIn('P3: https://tenor.test/view/hanuman-1 was given twice', text)
        self.settings['gif_hunt_max'] = 4
        self.assertIn('searches in all, at most 4 a video', '\n'.join(self.hunt.check(self.pdir, quiet=True)))

    def test_a_clean_answer_has_no_problem(self):
        self.hunt.write_inputs(self.pdir)
        self.answer(1, {'places': {i: {'searches': 1, 'links': []} for i in self.hunt._allowed(self.pdir)}})
        self.assertEqual(self.hunt.check(self.pdir, quiet=True), [])

    def test_the_pages_are_fetched_and_each_gif_goes_to_the_judge(self):
        self.settings['gif_hunt_max'] = 4                     # P2 and P4 only
        self.hunt.write_inputs(self.pdir)
        self.answer(1, {'places': {'P2': {'searches': 2, 'links': [{'url': 'https://tenor.test/view/hanuman-1'}]},
                                   'P4': {'searches': 1, 'links': []}}})
        sheeted = []
        pages = {'https://tenor.test/view/hanuman-1': TENOR_LIKE}
        with mock.patch.object(assets, '_media_bytes', lambda u: self.data), \
                mock.patch.object(assets, '_page_html', lambda u: (pages[u], u)), \
                mock.patch.object(moments, 'fingerprint', lambda v, f, **k: {'z': 1}), \
                mock.patch.object(broll, '_gif_score', lambda it, texts, dur, got, src: [
                    {'asset': g['id'], 'title': g['title'], 'video': g['file'], 'official': False, 'gif': True, 'z': 1.0,
                     'found': True, 'site': g['site']} for g in got]), \
                mock.patch.object(broll, 'sheets', lambda pdir, plan, finds, searched=None: sheeted.append(set(searched))):
            self.hunt.run(self.pdir)
        finds = __import__('json').loads((self.pdir / 'broll' / 'finds.json').read_text())
        f = finds['P2']
        self.assertEqual(f['status'], 'weak')
        self.assertEqual(f['candidates'][0]['c'], 'C1')
        self.assertTrue(f['candidates'][0]['gif'] and f['candidates'][0]['found'])
        self.assertTrue(f['candidates'][0]['asset'].startswith('web:'))
        self.assertEqual([c.get('still') for c in f['candidates']], [None, True])       # its picture stays beside
        self.assertEqual(f['tried'][-1]['source'], 'the GIF hunt')
        self.assertEqual(finds['P4']['candidates'], [])                                  # nothing found: still empty
        self.assertEqual(sheeted, [{'P2'}])                                              # only P2 gets new sheets

    def test_without_answers_it_writes_the_inputs_and_says_what_next(self):
        out = []
        with mock.patch('builtins.print', lambda *a, **k: out.append(' '.join(str(x) for x in a))):
            self.hunt.run(self.pdir)
        self.assertTrue(list(self.hunt.hdir(self.pdir).glob('hunt-01.txt')))
        self.assertIn('editkaro-broll-researcher', '\n'.join(out))
        self.assertIn('--hunt --check', '\n'.join(out))


if __name__ == '__main__':
    unittest.main()
