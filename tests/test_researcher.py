"""1.2.0: the B-roll researcher the owner asked for after his first full edit ("make EditKaro in a way anyone who will use
it has this much knowledge already installed"): the search ladder (his links, official, fan edits and scene packs,
GIFs), the quality the judge reads, the whole-video sheet (the trailer lesson) and the to-do list's search links."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, broll, moments, quality  # noqa: E402

HANUMAN = {'id': 'P1', 'type': 'broll', 'kind': 'movie_clip', 'dur': 3.0, 'at': 10.0,
        'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'year': 1987, 'who': 'Hanuman (Dara Singh)'},
        'look_for': ['a strong man with a mace smiling'], 'search': ['Ramayan 1987 Hanuman scene'], 'what': 'Hanuman smiling'}


def _video(path, frames, fps=10):
    """A small mp4 from a list of BGR frames (ffmpeg reads raw frames from a pipe)."""
    h, w = frames[0].shape[:2]
    p = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h}', '-r', str(fps),
                        '-i', '-', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '12', '-pix_fmt', 'yuv420p', str(path)],
                       input=b''.join(np.ascontiguousarray(f).tobytes() for f in frames), capture_output=True)
    assert p.returncode == 0, p.stderr
    return path


def _texture(rng, h=360, w=640, blur=2.0):
    import cv2
    x = cv2.GaussianBlur(rng.uniform(0, 255, (h, w)).astype(np.float32), (0, 0), blur)
    x = (x - x.min()) / (np.ptp(x) + 1e-6) * 255
    return np.dstack([x, x, x]).astype(np.uint8)


class Ladder(unittest.TestCase):
    def test_who_and_the_searches_made_from_it(self):
        self.assertEqual(broll.who_of(HANUMAN), ('Hanuman', 'Dara Singh'))
        self.assertEqual(broll.who_of({'subject': {'type': 'person', 'title': 'Kriti Sanon'}}), (None, 'Kriti Sanon'))
        self.assertEqual(broll.who_of({'subject': {'type': 'referenced_film', 'title': 'Ravan', 'who': 'Ravan'}}), ('Ravan', None))
        self.assertEqual(broll.fan_queries({**HANUMAN, 'clip_kind': 'scene'}),
                         ['Hanuman Dara Singh scene pack 4k', 'Hanuman Dara Singh edit 4k'])
        self.assertEqual(broll.fan_queries({**HANUMAN, 'clip_kind': 'vibe'}),
                         ['Hanuman Dara Singh edit 4k', 'Hanuman cute moments'])
        self.assertEqual(broll.fan_queries({**HANUMAN, 'fan_search': 'Hanuman scenepack'}), ['Hanuman scenepack'])
        self.assertEqual(broll.fan_names(HANUMAN, {}), [('Hanuman', None), ('Dara Singh', None), ('Ramayan', 1987)])
        self.assertEqual(broll.gif_query(HANUMAN), 'Hanuman Ramayan')
        self.assertEqual(broll.gif_query({**HANUMAN, 'gif_search': 'Hanuman Ravan'}), 'Hanuman Ravan')
        self.assertTrue(broll.wants_footage(HANUMAN))
        self.assertFalse(broll.wants_footage({**HANUMAN, 'kind': 'still'}))
        self.assertFalse(broll.wants_footage({**HANUMAN, 'subject': {'type': 'thing', 'title': 'a castle'}}))

    def _search(self, first_z, fan_z=3.5, gifs=()):
        """search_item with YouTube, the matching and the pictures faked: the official step finds a source whose best
        shot stands out `first_z`; the fan step one with `fan_z`."""
        calls = []

        def sources(queries, film, notes, per_query=2, name=None, year=None, names=None, fan=False, seen=None):
            calls.append({'queries': list(queries), 'fan': fan, 'names': names})
            z = fan_z if fan else first_z
            aid = 'yt:fan1' if fan else 'yt:off1'
            return [{'asset': aid, 'title': 'Hanuman edit' if fan else 'Ramayan official trailer', 'official': not fan,
                     'fp': {'z': z}, 'video': f'{aid}.mp4'}]

        def cands(srcs, texts, dur, want_text=False, n=6):
            out = [{'asset': s['asset'], 'title': s['title'], 'official': s['official'], 'in': 0.0, 'out': 3.0,
                    'shot': [0.0, 3.0], 'at': 1.0, 'score': 0.3, 'z': s['fp']['z']} for s in srcs]
            out.sort(key=lambda c: -c['z'])
            return out, moments.strength(out)

        with mock.patch.object(broll, 'steps_on', lambda: False), \
                mock.patch.object(broll, '_video_sources', sources), mock.patch.object(moments, 'candidates', cands), \
                mock.patch.object(assets, 'tmdb_images', lambda *a, **k: []), \
                mock.patch.object(broll, 'by_quality', lambda c, reorder=True: c), \
                mock.patch.object(broll, 'gif_candidates', lambda *a, **k: [dict(g) for g in gifs]):
            return broll.search_item(dict(HANUMAN), {}), calls

    def test_fan_edits_only_when_the_official_search_found_nothing_clear(self):
        f, calls = self._search(first_z=4.0)                       # official, clear: no fan search
        self.assertEqual(f['status'], 'strong')
        self.assertFalse(any(c['fan'] for c in calls))
        f, calls = self._search(first_z=1.0)                       # nothing clear: fan edits of Hanuman next
        fan = [c for c in calls if c['fan']]
        self.assertEqual(len(fan), 1)
        self.assertIn('Hanuman Dara Singh edit 4k', fan[0]['queries'])
        self.assertIn(('Dara Singh', None), fan[0]['names'])
        self.assertEqual(f['status'], 'strong')
        self.assertEqual(f['candidates'][0]['asset'], 'yt:fan1')
        with mock.patch.object(broll, 'settings', lambda: {'broll_fan_material': False}):
            f, calls = self._search(first_z=1.0)                   # the owner turned fan material off
        self.assertFalse(any(c['fan'] for c in calls))

    def test_a_gif_when_no_video_shows_it(self):
        gif = {'asset': 'giphy:abc', 'title': 'GIF on GIPHY: Hanuman (by someone)', 'official': False, 'video': 'g.mp4',
               'in': 0.0, 'out': 3.0, 'shot': [0.0, 12.0], 'at': 0.0, 'score': 0.3, 'z': 1.0, 'gif': True}
        f, _ = self._search(first_z=0.5, fan_z=0.5, gifs=[gif])
        self.assertEqual(f['status'], 'weak')                     # a GIF always goes to the judge
        self.assertIn('giphy:abc', [c['asset'] for c in f['candidates'][:broll.SHEET_SHOWN]])
        self.assertIn('a GIF on GIPHY', broll._source_kind(f['candidates'][[c['asset'] for c in f['candidates']].index('giphy:abc')]))
        with mock.patch.object(broll, 'gifs_alongside', lambda *a, **k: False):
            f, _ = self._search(first_z=4.0, gifs=[gif])          # a clear clip for a long scene: no GIF asked for
        self.assertNotIn('giphy:abc', [c['asset'] for c in f['candidates']])
        f, _ = self._search(first_z=4.0, gifs=[gif])              # 2.1.0: a short place: a GIF beside the clear clip
        self.assertIn('giphy:abc', [c['asset'] for c in f['candidates']])


class Giphy(unittest.TestCase):
    def test_no_key_no_search(self):
        with mock.patch.object(assets, 'keys', lambda: {}), mock.patch.object(assets, '_get') as get:
            self.assertEqual(assets.giphy('Hanuman'), [])
            get.assert_not_called()

    def test_a_gif_is_kept_looped_and_official_from_a_studios_verified_account(self):
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d)
            one = _video(lib / 'one.mp4', [_texture(np.random.default_rng(k), 120, 160) for k in range(10)])  # 1 s
            reply = {'data': [
                {'id': 'abc123', 'title': 'Hanuman Sanjeevani', 'url': 'https://giphy.com/gifs/abc123', 'username': 'tseries',
                 'user': {'display_name': 'T-Series', 'is_verified': True},
                 'images': {'original': {'mp4': 'https://media.giphy.com/abc123.mp4', 'height': '270'}}},
                {'id': 'def456', 'title': 'hanuman lol', 'url': 'https://giphy.com/gifs/def456', 'username': 'fan99',
                 'user': {'display_name': 'fan99', 'is_verified': False},
                 'images': {'original': {'mp4': 'https://media.giphy.com/def456.mp4', 'height': '480'}}},
                {'id': 'bad/../x', 'images': {'original': {'mp4': 'https://x'}}}]}
            asked = []

            def get(url, params=None, headers=None, timeout=30):
                asked.append((url, params))
                return json.dumps(reply).encode() if 'api.giphy.com' in url else one.read_bytes()
            with mock.patch.object(assets, 'keys', lambda: {'giphy': 'KEY'}), mock.patch.object(assets, '_get', get), \
                    mock.patch.object(assets, 'library', lambda: lib):
                got = assets.giphy('Hanuman Ravan', 4)
                ix = assets.index()['assets']
            self.assertEqual(asked[0][1]['q'], 'Hanuman Ravan')
            self.assertEqual(asked[0][1]['rating'], assets.GIPHY_RATING)
            self.assertEqual([g['id'] for g in got], ['giphy:abc123', 'giphy:def456'])     # a strange id is skipped
            self.assertTrue(got[0]['official'])
            self.assertFalse(got[1]['official'])
            length = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                           got[0]['file']], capture_output=True, text=True).stdout)
            self.assertGreaterEqual(length, assets.GIPHY_LOOP_S - 0.2)                 # looped to fill the words
            self.assertEqual(ix['giphy:abc123']['height'], 270)
            self.assertIn('unclear', ix['giphy:def456']['licence'])
            self.assertFalse(list((lib / 'giphy').glob('*.raw.mp4')))


class Quality(unittest.TestCase):
    def test_soft_and_marked_sources_are_named(self):
        import cv2
        rng = np.random.default_rng(1)
        sharp = [_texture(rng, blur=1.2) for _ in range(20)]
        soft = [cv2.resize(cv2.resize(f, (160, 90), interpolation=cv2.INTER_AREA), (640, 360), interpolation=cv2.INTER_CUBIC)
                for f in sharp]
        marked = []
        for f in [_texture(rng, blur=3.0) for _ in range(20)]:     # calmer pictures: a logo's edges stand out
            g = f.copy()
            cv2.rectangle(g, (540, 20), (620, 70), (255, 255, 255), 3)
            cv2.putText(g, 'TV', (555, 58), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 3)
            marked.append(g)
        with tempfile.TemporaryDirectory() as d:
            qs = {k: quality.measure(_video(Path(d) / f'{k}.mp4', v)) for k, v in
                  (('sharp', sharp), ('soft', soft), ('marked', marked))}
        self.assertFalse(qs['sharp']['soft'])
        self.assertTrue(qs['soft']['soft'])
        self.assertIsNone(qs['sharp']['mark'])
        self.assertEqual(qs['marked']['mark'], 'top-right')
        self.assertEqual(quality.words({'height': 1080, 'detail': 0.25, 'soft': False, 'mark': None}), '1080p, sharp')
        self.assertIn('a mark top-right', quality.words({**qs['marked'], 'height': 720}))
        self.assertEqual(quality.words({}), '')

    def test_a_soft_or_marked_source_goes_a_little_behind_a_clean_one(self):
        cands = [{'asset': 'yt:a', 'video': 'a.mp4', 'z': 3.0}, {'asset': 'yt:b', 'video': 'b.mp4', 'z': 2.8},
                 {'asset': 'tmdb:1', 'still': True, 'z': 1.0}]
        q = {'yt:a': {'soft': True, 'height': 1080}, 'yt:b': {'soft': False, 'height': 1080}}
        with mock.patch.object(quality, 'of', lambda aid, video, h=None: q[aid]), \
                mock.patch.object(assets, 'best_height', lambda vid: 1080):
            self.assertEqual([c['asset'] for c in broll.by_quality([dict(c) for c in cands])], ['yt:b', 'yt:a', 'tmdb:1'])
            kept = broll.by_quality([dict(c) for c in cands], reorder=False)            # a clear match stays first
            self.assertEqual([c['asset'] for c in kept], ['yt:a', 'yt:b', 'tmdb:1'])
            self.assertTrue(kept[0]['q']['soft'])
        self.assertIn('soft', broll._quality(kept[0], {'assets': {}}))


class LookHarder(unittest.TestCase):
    """The trailer lesson: the owner knew a moment was in a trailer; the matching missed it until every shot of the
    trailer was looked at."""

    def _source(self, lib, shots, secs=20):
        rng = np.random.default_rng(2)
        _video(lib / 'yt' / 'tr' / 'search.mp4' if (lib / 'yt' / 'tr').mkdir(parents=True) is None else None,
               [_texture(rng, 180, 320) for _ in range(secs * 2)], fps=2)
        (lib / 'yt' / 'tr' / 'frames.json').write_text(json.dumps({'shots': shots}), encoding='utf-8')
        (lib / 'index.json').write_text(json.dumps({'version': 1, 'assets': {'yt:tr': {'folder': 'yt/tr', 'official': True}}}),
                                        encoding='utf-8')
        return {'c': 'C1', 'asset': 'yt:tr', 'title': 'Adipurush official trailer', 'official': True,
                'video': str(lib / 'yt' / 'tr' / 'search.mp4'), 'in': 1.0, 'out': 4.0, 'shot': [0.0, 5.0], 'z': 2.1}

    def test_every_shot_of_the_trailer_with_its_seconds(self):
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d)
            c = self._source(lib, [[0.0, 5.0], [5.0, 6.0], [6.0, 18.0], [18.0, 20.0]])
            with mock.patch.object(assets, 'library', lambda: lib):
                tiles = broll.whole_tiles(c)
                self.assertEqual(tiles[:2], [(0.0, 5.0), (5.0, 6.0)])
                self.assertEqual(tiles[2:6], [(6.0, 9.0), (9.0, 12.0), (12.0, 15.0), (15.0, 18.0)])  # a long shot in steps
                self.assertEqual(tiles[-1], (18.0, 20.0))
                f = {'status': 'weak', 'candidates': [c]}
                self.assertEqual(len(broll.look_harder(HANUMAN, f)), 1)
                self.assertEqual(broll.look_harder({**HANUMAN, 'clip_kind': 'vibe'}, f), [])   # a mood clip: any shot will do
                self.assertEqual(broll.look_harder(HANUMAN, {**f, 'status': 'strong'}), [])     # found clearly
                self.assertEqual(len(broll.look_harder({**HANUMAN, 'look': True}, {**f, 'status': 'strong'})), 1)  # --look
                self.assertEqual(broll.look_harder(HANUMAN, {**f, 'candidates': [{**c, 'official': False}]}), [])
                names = broll.whole_sheet(c, tiles, lib, 'W-P1-C1')
                import cv2
                img = cv2.imread(str(lib / names[0]))
                self.assertEqual(img.shape[1], broll.WHOLE_COLS * broll.WTW)
                with mock.patch.object(broll, 'WHOLE_MAX_S', 15.0):
                    self.assertIsNone(broll.whole_tiles(c))                            # too long to look through

    def test_look_writes_its_own_batch_and_its_answer_wins(self):
        with tempfile.TemporaryDirectory() as d:
            lib, pdir = Path(d) / 'lib', Path(d) / 'proj'
            (pdir / 'broll').mkdir(parents=True)
            c = self._source(lib, [[0.0, 5.0], [5.0, 20.0]])
            (pdir / 'plan.json').write_text(json.dumps({'items': [HANUMAN]}), encoding='utf-8')
            (pdir / 'broll' / 'finds.json').write_text(json.dumps({'P1': {'status': 'strong', 'candidates': [c]}}),
                                                       encoding='utf-8')
            (pdir / 'broll' / 'judge-01.json').write_text(json.dumps(
                {'picks': [{'item': 'P1', 'pick': None, 'why': 'not there'}], 'quick_check': {'ok': [], 'reject': []}}),
                encoding='utf-8')
            with mock.patch.object(assets, 'library', lambda: lib):
                path = broll.look_again(pdir, ['P1', 'P9'])
            text = path.read_text(encoding='utf-8')
            self.assertEqual(path.name, 'judge-look-01.txt')
            self.assertIn('WHOLE C1', text)
            self.assertIn('WRITE: broll/judge-look-01.json', text)
            self.assertTrue((pdir / 'broll' / 'sheets' / 'W-P1-C1-1.jpg').exists())
            self.assertTrue((pdir / 'broll' / 'judge-01.json').exists())              # the other answers stay
            (pdir / 'broll' / 'judge-look-01.json').write_text(json.dumps(
                {'picks': [{'item': 'P1', 'pick': 'C1', 'in': 12.0, 'out': 15.0, 'sure': True, 'why': 'Hanuman at 12 s'}]}),
                encoding='utf-8')
            picks = broll.merge_picks(pdir)
            self.assertEqual([(p['item'], p['pick']) for p in picks['picks']], [('P1', 'C1')])
            v = broll.verdict(HANUMAN, {'candidates': [c]}, picks)
            self.assertEqual((v['state'], v['in'], v['out']), ('pick', 12.0, 15.0))


class ToDo(unittest.TestCase):
    def test_ready_search_links_for_what_was_not_found(self):
        links = broll.search_links(HANUMAN)
        self.assertIn('https://www.youtube.com/results?search_query=Hanuman+Ramayan+scene', links)
        self.assertIn('https://giphy.com/search/Hanuman-Ramayan', links)
        self.assertIn('https://x.com/search?q=Hanuman+Ramayan&f=media', links)
        self.assertIn('tbm=isch', links)
        gif = broll.search_links({'type': 'gif_slot', 'emotion': 'facepalm', 'describe': 'a facepalm GIF'})
        self.assertIn('giphy.com/search/facepalm-reaction', gif)
        self.assertEqual(broll.search_phrase({'type': 'broll', 'what': 'A castle on a hill: at dawn'}), 'A castle on a hill')


if __name__ == '__main__':
    unittest.main()
