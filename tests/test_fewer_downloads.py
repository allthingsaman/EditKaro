"""EK-017 phase 2: fewer downloads. A place with a clear match takes no more videos, a known scene is fetched alone and the
judge sees all of it, the next videos come while this one's pictures are looked at. Made-up Ramayan places, a pretend
YouTube; no internet, no model."""
import io
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from editkaro import assets, broll, common, downloads, estimate, moments, research, searchsteps as ss, youtube
from tests.test_refused import SearchBase


def hit(n, title, dur=100, official=False):
    return {'id': f'v{n:010d}', 'title': title, 'channel': 'Ramayan scenes', 'duration': dur, 'official': official, 'fan': False}


def aid(n):
    return f'yt:v{n:010d}'


LEAP = {'id': 'P1', 'type': 'broll', 'kind': 'movie_clip', 'clip_kind': 'scene', 'at': 10.0, 'dur': 4.0,
        'what': 'Hanuman leaps over the sea', 'look_for': ['Hanuman leaping over the sea'],
        'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'year': 1987, 'who': 'Hanuman'},
        'need': {'kind': 'exact', 'must': ['Hanuman'], 'doing': 'leaps over the sea', 'in': 'Ramayan (1987)'}}
SMILE = {**LEAP, 'id': 'P2', 'clip_kind': 'vibe', 'what': 'Hanuman smiles', 'look_for': ['Hanuman smiling'],
         'need': {'kind': 'intro', 'must': ['Hanuman'], 'doing': '', 'in': 'Ramayan (1987)'}}


class OnePlace(unittest.TestCase):
    """search_item with a pretend YouTube: `z` says how clear each video's best moment is."""

    def search(self, item, hits, z, settings=None, **kw):
        fetched = []

        def fetch(h, film, seen):
            if h['id'] in seen:
                return None
            seen.add(h['id'])
            fetched.append(h['id'])
            return {'asset': f"yt:{h['id']}", 'title': h['title'], 'official': h['official'], 'fp': {}, 'video': h['id'] + '.mp4'}

        def scores(fp, texts, want_text=False):
            raise AssertionError('never asked')

        def candidates(sources, texts, dur, want_text=False, n=6):
            c = sorted(({'asset': s['asset'], 'title': s['title'], 'official': s['official'], 'in': 0.0, 'out': 4.0,
                         'shot': [0.0, 9.0], 'at': 1.0, 'score': 0.3, 'z': z.get(s['asset'], 1.0)} for s in sources),
                       key=lambda c: -c['z'])[:n]
            return c, moments.strength(c)
        cfg = {**common.DEFAULT_SETTINGS, 'broll_video_sites': ['youtube'], **(settings or {})}
        with mock.patch.object(assets, 'youtube_search', lambda q, *a, **k: [dict(h) for h in hits]), \
                mock.patch.object(broll, '_fetch_source', fetch), mock.patch.object(moments, 'candidates', candidates), \
                mock.patch.object(moments, 'shot_scores', scores), \
                mock.patch.object(assets, 'tmdb_images', lambda *a, **k: []), \
                mock.patch.object(broll, 'by_quality', lambda c, reorder=True: c), \
                mock.patch.object(broll, 'gif_candidates', lambda *a, **k: []), \
                mock.patch.object(research, 'load_map', lambda a: None), \
                mock.patch.object(broll, 'settings', lambda: cfg):
            return broll.search_item(dict(item), {}, **kw), fetched

    MANY = [hit(k, f'Hanuman best moments {k} Ramayan 1987', dur=500) for k in range(1, 6)]

    def test_the_first_video_is_clear_no_second(self):
        f, fetched = self.search(SMILE, self.MANY, {aid(1): 5.0})
        self.assertEqual(fetched, [self.MANY[0]['id']])
        self.assertEqual(f['status'], 'strong')
        self.assertEqual(f['stopped']['videos_saved'], 3)
        self.assertIn('a clear match after 1 video', f['stopped']['why'])

    def test_one_by_one_until_it_is_clear(self):
        f, fetched = self.search(SMILE, self.MANY, {aid(3): 5.0})
        self.assertEqual(len(fetched), 3)
        self.assertEqual(f['candidates'][0]['asset'], aid(3))

    def test_nothing_clear_takes_them_all_and_goes_on_to_fan_edits(self):
        f, fetched = self.search(SMILE, self.MANY, {})
        self.assertGreaterEqual(len(fetched), 4)
        self.assertNotIn('stopped', f)

    def test_the_pool_may_make_it_clear_but_one_video_is_its_own(self):
        """The last edit: 3 of the picks came from the first own video although the subject's pool looked clear."""
        pool = [{'asset': 'yt:pool0000001', 'title': 'Hanuman scenes', 'official': False, 'fp': {}, 'video': 'p.mp4'}]
        f, fetched = self.search(SMILE, self.MANY, {'yt:pool0000001': 6.0}, extra={'pool': pool})
        self.assertEqual(len(fetched), 1)
        far = [{**pool[0], 'for': ['P9']}]                              # (a source for another place makes nothing clear)
        self.assertGreaterEqual(len(self.search(SMILE, self.MANY, {'yt:pool0000001': 6.0}, extra={'pool': far})[1]), 4)

    def test_a_low_quality_one_makes_nothing_clear(self):
        pool = [{'asset': 'yt:hall0000001', 'title': 'Hanuman scenes', 'official': False, 'fp': {}, 'video': 'p.mp4',
                 'library': True}]
        extra = {'pool': pool, 'is_low': lambda a: 'filmed in a cinema' if 'hall' in a else ''}
        self.assertGreaterEqual(len(self.search(SMILE, self.MANY, {'yt:hall0000001': 6.0}, extra=extra)[1]), 4)

    def test_asked_for_by_name_looks_at_every_one(self):
        f, fetched = self.search(SMILE, self.MANY, {aid(1): 5.0}, thorough=True)
        self.assertEqual(len(fetched), 4)
        self.assertNotIn('stopped', f)

    def test_the_way_back(self):
        off = {'stop_at_clear_match': False, 'scene_links': False}
        self.assertEqual(len(self.search(SMILE, self.MANY, {aid(1): 5.0}, off)[1]), 4)
        self.assertEqual(len(self.search(LEAP, self.SCENES, {aid(1): 5.0}, off)[1]), 4)

    SCENES = [hit(1, 'Hanuman leaps over the sea scene Ramayan 1987', dur=90)] + \
             [hit(k, f'Hanuman crosses the ocean scene {k} Ramayan 1987', dur=120) for k in range(2, 6)]

    def test_a_known_scene_is_fetched_alone_and_no_fan_edits(self):
        f, fetched = self.search(LEAP, self.SCENES, {})
        self.assertEqual(fetched, [self.SCENES[0]['id']])
        self.assertIn('the scene itself by its title', f['stopped']['why'])
        self.assertTrue(next(c for c in f['candidates'] if c['asset'] == aid(1))['scene'])
        self.assertEqual(f['status'], 'weak')                              # (no moment stands out: the judge sees all of it)

    def test_a_clear_pool_never_hides_the_known_scene(self):
        pool = [{'asset': f'yt:pool000000{k}', 'title': 'Hanuman scenes', 'official': False, 'fp': {}, 'video': 'p.mp4'}
                for k in range(8)]
        z = {p['asset']: 2.5 for p in pool}
        f, _ = self.search(LEAP, self.SCENES, z, extra={'pool': pool})
        self.assertIn(aid(1), [c['asset'] for c in f['candidates'][:broll.SHEET_SHOWN]])

    def test_a_refused_scene_does_not_stop_the_others(self):
        def fetch_none(h, film, seen):
            return None if h['id'] == self.SCENES[0]['id'] else {
                'asset': f"yt:{h['id']}", 'title': h['title'], 'official': False, 'fp': {}, 'video': 'x.mp4'}
        need = {**LEAP['need'], 'by': 'planner'}
        with mock.patch.object(assets, 'youtube_search', lambda q, *a, **k: [dict(h) for h in self.SCENES]), \
                mock.patch.object(broll, '_fetch_source', fetch_none):
            out, run = broll._step_sources(LEAP, {}, [], need, [], clear=lambda s: len(s) == 2, scenes=True)
        self.assertEqual(len(out), 2)
        self.assertIsNone(run['scene'])


class TheSceneByItsTitle(unittest.TestCase):
    NEED = {'kind': 'exact', 'must': ['Hanuman'], 'doing': 'leaps over the sea', 'in': 'Ramayan (1987)'}

    def known(self, title, dur=90, need=None):
        need = need or self.NEED
        h = hit(1, title, dur)
        h['m'] = ss.measure(h, need)
        h['score'] = ss.score(h, need)[0]
        return ss.known_scene([h], need)

    def test_which_titles_are_the_scene(self):
        self.assertTrue(self.known('Hanuman leaps over the sea scene Ramayan 1987'))
        self.assertIsNone(self.known('Hanuman scene'))                                 # which film?
        self.assertIsNone(self.known('Ramayan 1987 scene'))                            # without him
        self.assertIsNone(self.known('Hanuman Ramayan 1987 official trailer'))
        self.assertIsNone(self.known('Hanuman scene Ramayan 1987', dur=800))           # an episode, not a scene
        self.assertIsNone(self.known('Hanuman scene Ramayan 1987', need={**self.NEED, 'kind': 'intro'}))
        self.assertIsNone(ss.known_scene([], self.NEED))

    def test_the_judge_sees_all_of_it(self):
        c = {'asset': aid(1), 'video': 'x.mp4', 'scene': True, 'official': False}
        other = {'asset': aid(2), 'video': 'y.mp4', 'official': True}
        with mock.patch.object(broll, 'whole_tiles', lambda c, max_s=None: [(0, 1)]):
            got = broll.look_harder(LEAP, {'status': 'weak', 'candidates': [other, c]})
            self.assertEqual([x['asset'] for x, _ in got], [aid(1)])
            self.assertEqual(broll.look_harder(LEAP, {'status': 'strong', 'candidates': [c]}), [])    # clear: no extra sheet
        self.assertEqual(ss.SCENE_MAX_S, broll.WHOLE_MAX_S)


class Beside(unittest.TestCase):
    """downloads.beside(): real threads, short sleeps."""

    def setUp(self):
        self.log, self.lock = [], threading.Lock()
        p = mock.patch.dict(os.environ, {'EDITKARO_DOWNLOADS': ''})
        p.start()
        self.addCleanup(p.stop)
        downloads.reset()
        self.addCleanup(downloads.reset)

    def note(self, what, x):
        with self.lock:
            self.log.append((what, x))

    def fetch(self, x):
        ahead, got = downloads.ready('fetch', x)
        if ahead:
            return got
        self.note('start', x)
        time.sleep(0.15)
        self.note('end', x)
        return ord(x)

    def jobs(self, xs):
        return [downloads.job(self.fetch, x) for x in xs]

    def test_the_loop_goes_on_while_the_next_ones_come(self):
        with downloads.beside():
            t0 = time.monotonic()
            self.assertEqual(downloads.prefetch(self.jobs('abcdef')), {})
            self.assertLess(time.monotonic() - t0, 0.28)         # (waiting for them would take 0.3 s: three at once, 0.15 s each; a busy computer needs some air)
            for x in 'abcdef':
                self.assertEqual(self.fetch(x), ord(x))
                self.note('looked', x)
                time.sleep(0.1)
        self.assertEqual(sorted(x for w, x in self.log if w == 'start'), list('abcdef'))       # each once
        self.assertLess(self.log.index(('start', 'b')), self.log.index(('looked', 'a')))

    def test_outside_it_waits_for_all_as_before(self):
        got = downloads.prefetch(self.jobs('ab'))
        self.assertEqual(sorted(got.values()), [97, 98])
        self.assertEqual(downloads.start(self.jobs('cd'), 'next'), 0)

    def test_what_has_not_started_is_taken_back(self):
        with downloads.beside():
            downloads.start(self.jobs('abcdef'), 'next')                   # one at a time
            time.sleep(0.05)
            self.assertEqual(self.fetch('f'), 102)                        # the loop needs the last one now
        starts = [x for w, x in self.log if w == 'start']
        self.assertEqual(starts.count('f'), 1)
        self.assertLessEqual(len(starts), 3)                               # the end drops what nobody asked for
        self.assertFalse(downloads._ready)

    def test_a_download_that_raised_is_tried_by_the_loop(self):
        n = []

        def shaky(x):
            ahead, got = downloads.ready('shaky', x)
            if ahead:
                return got
            n.append(x)
            if len(n) == 1:
                raise OSError('the line dropped')
            return len(n)
        with downloads.beside():
            downloads.start([downloads.job(shaky, 'a')])
            time.sleep(0.1)
            self.assertEqual(shaky('a'), 2)
        self.assertEqual(n, ['a', 'a'])

    def test_a_refusal_counts_for_the_place_that_asks(self):
        def refused(cmd, timeout):
            return subprocess.CompletedProcess(cmd, 1, '', 'ERROR: [youtube] x: HTTP Error 429: Too Many Requests')

        def copy(vid):
            ahead, got = downloads.ready('copy', vid)
            if ahead:
                return got
            r = youtube.run(f'https://www.youtube.com/watch?v={vid}', tell=False)
            return None if r.returncode else vid
        with mock.patch.object(youtube, '_run', refused), mock.patch.object(youtube, 'login', lambda: None), \
                downloads.beside():
            m = youtube.mark()
            downloads.start([downloads.job(copy, 'hanuman0001')], 'next')
            time.sleep(0.2)
            self.assertIn('hanuman0001', youtube.line())
            self.assertEqual(youtube.since(m), [])                         # the place looked at now never asked for it
            m = youtube.mark()
            self.assertIsNone(copy('hanuman0001'))
            self.assertEqual(youtube.since(m), ['hanuman0001'])

    def test_a_video_fetched_beside_the_pictures_costs_no_time(self):
        estimate.start()

        def video():
            with estimate.measured('video'):
                time.sleep(0.3)
        t = threading.Thread(target=video)
        t.start()
        with estimate.measured('picture'):
            time.sleep(0.2)
        t.join()
        n = estimate.numbers()
        self.assertAlmostEqual(n['picture_s'], 0.2, delta=0.06)
        self.assertAlmostEqual(n['video_s'], 0.1, delta=0.06)


class TheWholeSearch(SearchBase):
    """12 made-up places with the switches as they are by default."""
    CFG = {}

    def test_far_fewer_videos_and_every_place_is_found(self):
        finds, _ = self.search()
        self.assertEqual({f['status'] for f in finds.values()}, {'strong'})
        self.assertEqual(len(self.yt.asked), self.N)                       # one each (36 with the switches off)


class StandIns(unittest.TestCase):
    """--place --draft and --sharp: the small copy first, the sharp piece later, at the same place and the same seconds."""

    def setUp(self):
        from tests import test_editkaro
        from tests.test_faster_edit import tiny_video
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        self.lib = d / 'lib'
        folder = self.lib / 'yt' / 'ramtrailer1'
        folder.mkdir(parents=True)
        tiny_video(folder / 'search.mp4', 12)
        self.pdir = test_editkaro.BrollPlaceProject.project(None, str(d))
        finds = json.loads((self.pdir / 'broll' / 'finds.json').read_text())
        finds['P1']['candidates'] = [{'c': 'C1', 'asset': 'yt:ramtrailer1', 'title': 'Ramayana trailer', 'in': 3.0, 'out': 6.0,
                                      'shot': [2.0, 8.0], 'z': 3.0, 'score': 0.4, 'official': True, 'video': 'x.mp4'}]
        (self.pdir / 'broll' / 'finds.json').write_text(json.dumps(finds))
        (self.pdir / 'broll' / 'judge-01.json').write_text(json.dumps({'picks': [
            {'item': 'P1', 'pick': 'C1', 'sure': True, 'why': 'Ram with his bow'},
            {'item': 'P2', 'pick': 'C1', 'sure': True, 'why': 'the Taj Mahal'}], 'quick_check': {'ok': [], 'reject': []}}))
        self.asked = []

        def ytdlp(*args, timeout=900):
            """The internet: a sharp piece of the seconds asked for."""
            self.asked.append(args)
            lo, hi = map(float, args[args.index('--download-sections') + 1][1:].split('-'))
            out = Path(args[args.index('-o') + 1])
            tiny_video(out, hi - lo)
            return subprocess.CompletedProcess(args, 0 if self.there else 1, '', '')
        self.there = True
        for p in (mock.patch.object(assets, 'library', return_value=self.lib), mock.patch.object(assets, 'ytdlp', ytdlp),
                  mock.patch('editkaro.broll.settings', return_value={'style': 'none-such'}),
                  mock.patch('editkaro.assets._after_fetch'), mock.patch('editkaro.library_files.skip_gone', lambda a: False),
                  mock.patch('editkaro.library_files.failed', lambda a, e: None)):
            p.start()
            self.addCleanup(p.stop)

    def item(self, tl, plan='P1'):
        it = next(v for v in tl['tracks']['V2'] if v['plan'] == plan)
        return it, tl['media'][it['media']]

    def test_the_small_copy_first_then_the_sharp_one_in_its_place(self):
        from editkaro import standins
        tl = broll.place(self.pdir, quiet=True, draft=True)
        self.assertEqual(self.asked, [])                                   # nothing fetched
        it, m = self.item(tl)
        self.assertTrue(m['draft'])
        self.assertEqual(Path(m['path']).name, 'search.mp4')
        self.assertEqual(standins.left(tl), ['P1'])                        # (P2 is a picture)
        self.assertIn('1 clip is a small, soft copy for now (P1)', standins.line(tl))
        from_s = it['src_in'] + (m['offset'] or 0)
        # polish works on it meanwhile and saves the timeline
        tl['zooms'] = [{'f0': 3, 'scale': 1.1}]
        common.save_json(self.pdir / 'timeline.json', tl)
        self.assertEqual(standins.sharpen(self.pdir, quiet=True), 0)
        now = common.load_json(self.pdir / 'timeline.json')
        it2, m2 = self.item(now)
        self.assertEqual(len(self.asked), 1)
        self.assertNotIn('draft', m2)
        self.assertTrue(Path(m2['path']).name.startswith('piece-'))
        self.assertAlmostEqual(it2['src_in'] + m2['offset'], from_s, delta=0.05)      # the same seconds of the video
        self.assertEqual((it2['rec_f'], it2['len_f']), (it['rec_f'], it['len_f']))    # at the same place
        self.assertEqual(now['zooms'], tl['zooms'])                                  # what polish laid stays
        self.assertEqual(standins.line(now), '')
        self.assertEqual(standins.sharpen(self.pdir, quiet=True), 0)                 # nothing left to do
        # and the sharp one placed at once is the same edit
        same, _ = self.item(broll.place(self.pdir, quiet=True))
        self.assertEqual((same['rec_f'], same['len_f']), (it['rec_f'], it['len_f']))

    def test_a_piece_on_disk_needs_no_stand_in(self):
        broll.place(self.pdir, quiet=True)
        tl = broll.place(self.pdir, quiet=True, draft=True)
        self.assertNotIn('draft', self.item(tl)[1])

    def test_nothing_leaves_the_edit_with_a_stand_in(self):
        from editkaro import export, handoff, render, standins
        broll.place(self.pdir, quiet=True, draft=True)
        for run in (lambda: export.export(self.pdir, quiet=True), lambda: render.render(self.pdir, quiet=True),
                    lambda: handoff.open_in_resolve(self.pdir, launch_it=False)):
            out = io.StringIO()
            with self.assertRaises(SystemExit), redirect_stdout(out), redirect_stderr(out):
                run()
            self.assertIn('--sharp', out.getvalue())
        self.there = False                                                  # YouTube gives nothing now: it stays, and says so
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(standins.sharpen(self.pdir), 1)
        self.assertIn('1 could not be fetched (P1)', out.getvalue())
        self.assertEqual(standins.left(common.load_json(self.pdir / 'timeline.json')), ['P1'])


class TheNextPools(unittest.TestCase):
    def test_the_links_gather_always_tries(self):
        g = {'need': 'variety'}
        ans = {'links': [{'url': f'https://youtu.be/hanuman{k:04d}'} for k in range(9)] +
                        [{'url': 'https://youtu.be/hanumanleap', 'for': ['P1']}]}
        got = research.first_links(g, ans)
        self.assertEqual(got[0], 'https://youtu.be/hanumanleap')
        self.assertEqual(len(got), min(research.POOL_MAX['variety'], research.LINKS_MAX))
        self.assertEqual(len(research.first_links(g, {**ans, 'need': 'brief'})), research.POOL_MAX['brief'])


if __name__ == '__main__':
    unittest.main()
