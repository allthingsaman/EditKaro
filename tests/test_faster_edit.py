"""Vision 009: a faster full edit. Idea 2: `export` and `qa` before the final storyboard (the skills say it); idea 3:
during an edit only that video's files change, EditKaro's own fixes wait in later.md (the skills say it); idea 6:
3 downloads at a time with a back-off; idea 4: the researchers' links checked at once; idea 1: redo only what changed.
Made-up Ramayan examples only; no internet, never the owner's library (EDITKARO_LIBRARY is off in tests)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, downloads, library, youtube  # noqa: E402
from editkaro import together  # noqa: E402
from editkaro.common import ROOT  # noqa: E402

SKILLS = ROOT / '.claude' / 'skills'


def skill(name):
    return (SKILLS / name / 'SKILL.md').read_text(encoding='utf-8')


class ExportAndQaBeforeTheFinalStoryboard(unittest.TestCase):
    """Idea 2: a problem export or qa finds is fixed before his yes, not after it."""

    def test_the_full_edit_runs_export_and_qa_before_the_final_storyboard(self):
        text = skill('full-edit')
        part = text.split('## 4.')[1].split('## Never')[0]
        export_at = part.index('python run.py export <project>')
        qa_at = part.index('together <project>`')       # (EK-016: qa --listen, the captions and the pictures at once)
        self.assertIn('qa --listen', together.USUAL)
        board_at = part.index('**The final storyboard:**')
        resolve_at = part.index('**Resolve:**')
        self.assertLess(export_at, board_at)
        self.assertLess(qa_at, board_at)
        self.assertLess(board_at, resolve_at)
        self.assertIn('A FAIL is fixed before the storyboard', part)

    def test_after_his_yes_qa_runs_again_only_when_his_answers_changed_the_edit(self):
        part = skill('full-edit').split('**Resolve:**')[1]
        self.assertIn('again only when his answers changed the edit', part)
        self.assertIn('straight to `resolve`', part)

    def test_the_storyboard_and_edit_video_skills_say_the_same(self):
        board = skill('storyboard')
        self.assertIn('`export` and `qa` ran before the page', board)
        self.assertRegex(board, r'`export` and `qa` \(and the caption check\) run just before this page')
        self.assertIn('run before the final storyboard', skill('edit-video'))


class OnlyThisVideosFilesDuringAnEdit(unittest.TestCase):
    """Idea 3: EditKaro's own fixes wait for the wrap-up (later.md), unless the edit can't go on."""

    def test_the_full_edit_and_storyboard_skills_send_fixes_to_later_md(self):
        full = skill('full-edit')
        self.assertIn('output/<project>/later.md', full)
        self.assertIn('fix it now (about N minutes) or go around', full)
        self.assertRegex(full.split('## Never')[1], r'during an edit: a line in `later\.md`')
        board = skill('storyboard')
        self.assertIn('output/<project>/later.md', board)
        self.assertRegex(board.split('## Never')[1], r'`later\.md`')

    def test_the_wrap_up_offers_later_md_as_tasks(self):
        # Since 2026-12-18 a yes makes a task in Vishwakarma-HQ (it was a vision task in this repo before).
        studio = skill('studio')
        self.assertIn('output/<project>/later.md', studio)
        self.assertIn('a new task in Vishwakarma-HQ', studio)
        self.assertIn('../Vishwakarma-HQ/EditKaro/tasks/pending/', studio)
        self.assertIn('later.md', skill('edit-video').split('## 7.')[1].split('## 8.')[0])



def tiny_video(path, seconds=3):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=orange:s=64x64:r=10:d={seconds}',
                    '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', str(path)], check=True)


class PoolBase(unittest.TestCase):
    """The pool on, as on his computer (the test runner sets one at a time), and short waits."""

    def setUp(self):
        downloads.reset()
        self.patches = [mock.patch.dict(os.environ, {'EDITKARO_DOWNLOADS': ''}),
                        mock.patch.object(youtube, 'RESTS', (0.05, 0.1, 0.2))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        downloads.reset()


class DownloadsAtOnce(PoolBase):
    """Idea 6: 3 downloads at a time, one video's downloads one after another, back to one at a time when YouTube says
    "too many requests" (or asks for its sign-in check), and `downloads_at_once: 1` = as before."""

    def counting(self, seconds=0.05):
        live, most, lock = [0], [0], threading.Lock()

        def fetch(vid):
            with lock:
                live[0] += 1
                most[0] = max(most[0], live[0])
            time.sleep(seconds)
            with lock:
                live[0] -= 1
            return f'/lib/yt/{vid}/search.mp4'
        return fetch, most

    def test_at_most_three_run_at_once(self):
        fetch, most = self.counting()
        got = downloads.fetch_many([downloads.job(fetch, f'hanuman{i}') for i in range(9)], 3)
        self.assertEqual(most[0], 3)
        self.assertEqual(len(got), 9)
        self.assertEqual(got[('fetch', ('hanuman4',))], '/lib/yt/hanuman4/search.mp4')

    def test_one_videos_downloads_run_one_after_another_in_their_order(self):
        fetch, most = self.counting()
        order = []

        def piece(vid, a, b):
            order.append(a)
            return fetch(vid)
        downloads.fetch_many([downloads.job(piece, 'ravan', a, a + 3, group='yt:ravan') for a in (1.0, 9.0, 20.0)], 3)
        self.assertEqual(most[0], 1)
        self.assertEqual(order, [1.0, 9.0, 20.0])

    def test_the_same_call_twice_runs_once(self):
        calls = []

        def search_copy(vid, site='yt'):
            calls.append(vid)
            return f'/lib/{site}/{vid}/search.mp4'
        downloads.fetch_many([downloads.job(search_copy, 'sita'), downloads.job(search_copy, 'sita', 'yt')], 3)
        self.assertEqual(calls, ['sita'])
        self.assertEqual(downloads.job(assets.search_copy, 'sita')['key'], ('search_copy', ('sita', 'yt')))

    def setUp(self):
        super().setUp()
        self.tries = {}
        self.answers = {}

        def run(cmd, timeout):
            vid = cmd[-1]
            self.tries[vid] = self.tries.get(vid, 0) + 1
            err = self.answers.get(vid) if self.tries[vid] == 1 else None
            return SimpleNamespace(returncode=1 if err else 0, stdout='', stderr=err or '')
        self._run = run

    def fetch(self, vid):
        r = youtube.run('-o', 'x', vid, tell=False)
        return None if r.returncode else f'/lib/yt/{vid}/search.mp4'

    def test_too_many_requests_goes_to_one_at_a_time_and_the_rest_goes_on(self):
        """EK-017: the refused one fails here at once and stands in the line; nothing waits (tests/test_refused.py)."""
        self.answers = {'ram2': 'ERROR: [youtube] ram2: HTTP Error 429: Too Many Requests'}
        with mock.patch.object(youtube, '_run', self._run), mock.patch('builtins.print'):
            got = downloads.fetch_many([downloads.job(self.fetch, f'ram{i}') for i in range(3)], 1)
        self.assertEqual(self.tries['ram2'], 1)
        self.assertIsNone(got[('fetch', ('ram2',))])
        self.assertEqual(got[('fetch', ('ram1',))], '/lib/yt/ram1/search.mp4')
        self.assertEqual(list(youtube.line()), ['ram2'])
        self.assertEqual(downloads.at_once(), 1)                      # one at a time for the rest of the run
        self.assertEqual(downloads.prefetch([downloads.job(self.fetch, 'a'), downloads.job(self.fetch, 'b')]), {})

    def test_patient_tries_the_refused_ones_again_after_the_others(self):
        """--place has nothing else to do: it waits YouTube's rest out."""
        for words in ('HTTP Error 429: Too Many Requests', "Sign in to confirm you're not a bot"):
            downloads.reset()
            self.tries.clear()
            self.answers = {'lakshman': f'ERROR: [youtube] lakshman: {words}'}
            with mock.patch.object(youtube, '_run', self._run), mock.patch('builtins.print'):
                got = downloads.fetch_many([downloads.job(self.fetch, v) for v in ('lakshman', 'bharat')], 1, patient=True)
            self.assertEqual(self.tries['lakshman'], 2)
            self.assertEqual(got[('fetch', ('lakshman',))], '/lib/yt/lakshman/search.mp4')
            self.assertEqual(got[('fetch', ('bharat',))], '/lib/yt/bharat/search.mp4')
            self.assertEqual(downloads.at_once(), 1)

    def test_a_network_error_is_not_a_slow_down(self):
        self.answers = {'jatayu': 'ERROR: [youtube] jatayu: Unable to download webpage: timed out'}
        with mock.patch.object(youtube, '_run', self._run), mock.patch('builtins.print'):
            got = downloads.fetch_many([downloads.job(self.fetch, v) for v in ('jatayu', 'sugriv')], 3)
        self.assertEqual(self.tries['jatayu'], 1)                     # the loop tries it again itself, as before
        self.assertIsNone(got[('fetch', ('jatayu',))])
        self.assertFalse(youtube.ever_refused())

    def test_after_the_last_wait_no_more_waiting(self):
        """Refused after every rest: patient gives up too, and the next one doesn't wait at all."""
        def refuse(cmd, timeout):
            self.tries[cmd[-1]] = self.tries.get(cmd[-1], 0) + 1
            return SimpleNamespace(returncode=1, stdout='', stderr='ERROR: HTTP Error 429: Too Many Requests')
        with mock.patch.object(youtube, '_run', refuse), mock.patch('builtins.print'):
            got = downloads.fetch_many([downloads.job(self.fetch, v) for v in ('vali', 'angad')], 1, patient=True)
        self.assertEqual(self.tries, {'vali': 1 + len(youtube.RESTS)})
        self.assertEqual(set(got.values()), {None})

    def test_one_at_a_time_in_the_settings_fetches_nothing_ahead(self):
        calls = []

        def search_copy(vid, site='yt'):
            calls.append(vid)
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / 'settings.json'
            cfg.write_text(json.dumps({'downloads_at_once': 1}), encoding='utf-8')
            with mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(cfg)}):
                self.assertEqual(downloads.at_once(), 1)
                self.assertEqual(downloads.prefetch([downloads.job(search_copy, v) for v in ('a', 'b', 'c')]), {})
        self.assertEqual(calls, [])

    def test_a_download_fetched_ahead_is_not_fetched_again(self):
        with tempfile.TemporaryDirectory() as d:
            got = Path(d) / 'piece-0.0-6.0.mp4'
            got.write_bytes(b'x')
            downloads._ready[('piece', ('hanumanleap', 1.0, 4.0, 1080, 'yt'))] = (str(got), 0.0)
            downloads._ready[('search_copy', ('hanumanleap', 'yt'))] = None        # failed a moment ago
            with mock.patch.object(assets, 'library', side_effect=AssertionError('fetched again')):
                self.assertEqual(assets.piece('hanumanleap', 1.0, 4.0), (str(got), 0.0))
                self.assertIsNone(assets.search_copy('hanumanleap'))
                self.assertRaises(AssertionError, assets.search_copy, 'hanumanleap')   # taken once: the next call fetches
            downloads._ready[('piece', ('hanumanleap', 1.0, 4.0, 1080, 'yt'))] = (str(Path(d) / 'gone.mp4'), 0.0)
            with mock.patch.object(assets, 'library', side_effect=AssertionError('fetched again')):
                self.assertRaises(AssertionError, assets.piece, 'hanumanleap', 1.0, 4.0)   # its file is gone: fetched

    def test_every_record_lands_when_several_workers_write(self):
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d) / 'lib'
            with mock.patch.object(assets, 'library', lambda: lib), mock.patch.object(assets, 'CACHE', Path(d)), \
                    mock.patch.object(library, 'settings', lambda: {}):
                lib.mkdir()

                def keep(i):
                    return assets.remember(f'yt:ramayan{i}', title=f'Ramayan clip {i}', source='youtube')
                downloads.prefetch([downloads.job(keep, i) for i in range(12)])
                titles = [assets.asset(f'yt:ramayan{i}').get('title') for i in range(12)]
        self.assertEqual(titles, [f'Ramayan clip {i}' for i in range(12)])


class TheLoopsFindTheirDownloadsReady(PoolBase):
    """Idea 6: what is fetched ahead is exactly what the loop then asks for (the same arguments): each file once, the
    same edit with the pool on and with one at a time."""

    def ready_aware(self, name, make):
        """A stand-in download that answers from what was fetched ahead first, as the real ones do."""
        fetched = []

        def fn(*args):
            ahead, got = downloads.ready(name, *args)
            if ahead:
                return got
            fetched.append(args)
            return make(*args)
        fn.__name__ = name
        return fn, fetched

    def test_place_fetches_each_piece_once(self):
        from editkaro import broll
        from tests import test_editkaro
        results = []
        for one_at_a_time in (False, True):
            downloads.reset()
            with tempfile.TemporaryDirectory() as d:
                lib = Path(d) / 'lib'
                lib.mkdir()
                pdir = test_editkaro.BrollPlaceProject.project(None, d)
                tiny = Path(d) / 'tiny.mp4'
                tiny_video(tiny, 12)
                finds = json.loads((pdir / 'broll' / 'finds.json').read_text())
                finds['P1']['candidates'] = [{'c': 'C1', 'asset': 'yt:ramtrailer', 'title': 'Ramayana trailer', 'in': 3.0,
                                              'out': 6.0, 'shot': [2.0, 8.0], 'z': 3.0, 'score': 0.4, 'official': True,
                                              'video': str(tiny)}]
                finds['P3'] = {'status': 'weak', 'tried': [{'source': 'youtube'}], 'what': 'something never found',
                               'candidates': [{'c': 'C1', 'asset': 'yt:ravanteaser', 'title': 'a guess', 'in': 1.0,
                                               'out': 4.0, 'shot': [0.5, 5.0], 'z': 2.0, 'score': 0.2, 'video': str(tiny)}]}
                (pdir / 'broll' / 'finds.json').write_text(json.dumps(finds))
                (pdir / 'broll' / 'judge-01.json').write_text(json.dumps({'picks': [
                    {'item': 'P1', 'pick': 'C1', 'sure': True, 'why': 'Ram with his bow'},
                    {'item': 'P2', 'pick': 'C1', 'sure': True, 'why': 'the Taj Mahal'},
                    {'item': 'P3', 'pick': 'C1', 'sure': False, 'why': 'maybe'}], 'quick_check': {'ok': [], 'reject': []}}))

                def make(vid, a, b, height=1080, site='yt'):
                    out = lib / site / vid / f'piece-{a:.1f}-{b:.1f}.mp4'
                    out.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(tiny, out)
                    return out, a
                piece, fetched = self.ready_aware('piece', make)
                env = {'EDITKARO_DOWNLOADS': 'one' if one_at_a_time else ''}
                with mock.patch.object(assets, 'piece', piece), mock.patch.dict(os.environ, env), \
                        mock.patch.object(assets, 'library', return_value=lib), \
                        mock.patch('editkaro.broll.settings', return_value={'style': 'none-such'}):
                    tl = broll.place(pdir, quiet=True)
                results.append(([v['plan'] for v in tl['tracks']['V2']], [c['name'][:2] for c in tl['candidates']],
                                sorted(fetched)))
        self.assertEqual(results[0], results[1])                     # the same edit, one at a time or 3 at once
        v2, cands, fetched = results[0]
        self.assertIn('P1', v2)
        self.assertEqual(cands, ['P3'])
        self.assertEqual([f[0] for f in fetched], ['ramtrailer', 'ravanteaser'])   # each piece fetched once

    def test_the_search_copies_are_fetched_once_in_the_same_order(self):
        from editkaro import broll, moments
        hits = {'ramayan trailer': [{'id': 'r1', 'title': 'Ramayana trailer', 'channel': 'T', 'duration': 90,
                                     'official': True, 'fan': False},
                                    {'id': 'r2', 'title': 'Ramayana teaser', 'channel': 'T', 'duration': 60,
                                     'official': True, 'fan': False}],
                'ramayan song': [{'id': 'r3', 'title': 'Ramayana song', 'channel': 'T', 'duration': 200,
                                  'official': True, 'fan': False},
                                 {'id': 'r1', 'title': 'Ramayana trailer', 'channel': 'T', 'duration': 90,
                                  'official': True, 'fan': False}]}
        orders = []
        for one_at_a_time in (False, True):
            downloads.reset()
            d = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, d, True)

            def make(vid, site='yt'):
                out = Path(d) / site / vid / 'search.mp4'
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(b'x')
                return out
            copy, fetched = self.ready_aware('search_copy', make)
            with mock.patch.object(assets, 'search_copy', copy), \
                    mock.patch.object(assets, 'youtube_search', lambda q, *a, **k: hits[q]), \
                    mock.patch.object(assets, 'library', return_value=Path(d)), \
                    mock.patch.object(assets, 'remember', lambda *a, **k: {}), \
                    mock.patch.object(moments, 'fingerprint', lambda *a, **k: {'shots': [[0, 9]]}), \
                    mock.patch.dict(os.environ, {'EDITKARO_DOWNLOADS': 'one' if one_at_a_time else ''}):
                out = broll._video_sources(['ramayan trailer', 'ramayan song'], {}, [], per_query=2)
            orders.append(([o['asset'] for o in out], fetched))
        self.assertEqual(orders[0][0], orders[1][0])                 # the same sources in the same order
        self.assertEqual(orders[0][0], ['yt:r1', 'yt:r2', 'yt:r3'])
        self.assertEqual(sorted(f[0] for f in orders[0][1]), ['r1', 'r2', 'r3'])   # 3 at once: each copy once
        self.assertEqual([f[0] for f in orders[1][1]], ['r1', 'r2', 'r3'])   # one at a time: in the loop's order


    def test_links_are_fetched_ahead_by_kind(self):
        known = {'assets': {'yt:hanuman0001': {'title': 'Hanuman leaps', 'height': 1080}}}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(assets, 'library', return_value=Path(d)):
            jobs = assets.link_jobs(['https://youtu.be/hanuman0001', 'https://www.youtube.com/watch?v=ravan000002',
                                     'https://giphy.com/gifs/jai-shri-ram-AbCdE12345', 'https://tenor.com/view/sita-123',
                                     'https://x.com/someone/status/1234567890', 'https://example.com/ram.jpg'], known)
        self.assertEqual([j['key'][0] for j in jobs],
                         ['search_copy', 'video_info', 'search_copy', 'giphy_file', 'web_media'])
        self.assertEqual(jobs[1]['group'], jobs[2]['group'])         # one video: its look, then its copy
        self.assertNotEqual(jobs[0]['group'], jobs[1]['group'])

    def test_a_page_look_and_a_gif_page_fetched_ahead_are_used(self):
        downloads._ready[('video_info', ('yt', 'ravan000002'))] = {'title': 'Ravan laughs', 'channel': 'T', 'height': 720,
                                                                   'duration': 95.0}
        downloads._ready[('web_media', ('https://tenor.com/view/sita-123',))] = (None, 'it asks for a sign-in')
        with mock.patch.object(assets, 'ytdlp', side_effect=AssertionError('asked again')):
            self.assertEqual(assets.video_info('yt', 'ravan000002')['title'], 'Ravan laughs')
            with mock.patch('builtins.print') as said:
                self.assertIsNone(assets.web_gif('https://tenor.com/view/sita-123'))
        self.assertIn('it asks for a sign-in', str(said.call_args))

    def test_giphys_files_are_fetched_ahead_once(self):
        answer = {'data': [{'id': f'Ram{i}AbC', 'title': f'Ram {i}', 'url': f'https://giphy.com/gifs/Ram{i}AbC',
                            'images': {'original': {'mp4': f'https://media.giphy.com/media/Ram{i}AbC/giphy.mp4',
                                                    'height': '270'}}} for i in range(3)]}
        with tempfile.TemporaryDirectory() as d:
            def make(gid, src=None):
                out = Path(d) / 'giphy' / f'{gid}.mp4'
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(b'x')
                return out
            gf, fetched = self.ready_aware('giphy_file', make)
            with mock.patch.object(assets, 'giphy_file', gf), mock.patch.object(assets, 'library', return_value=Path(d)), \
                    mock.patch.object(assets, 'keys_now', lambda name: ['k']), \
                    mock.patch.object(assets, '_get', lambda *a, **k: json.dumps(answer).encode()), \
                    mock.patch.object(assets, 'remember', lambda *a, **k: {}):
                got = assets.giphy('jai shri ram', 3)
        self.assertEqual([g['id'] for g in got], ['giphy:Ram0AbC', 'giphy:Ram1AbC', 'giphy:Ram2AbC'])
        self.assertEqual(sorted(f[0] for f in fetched), ['Ram0AbC', 'Ram1AbC', 'Ram2AbC'])   # each once


class LinksCheckedAtOnce(PoolBase):
    """Idea 4: right after --research --check, every researcher's link looked at together (no download): a dead one
    dropped and marked gone, a network error kept, a long one named, what was learned kept; check_links: false = as
    before. Stand-in answers only (no internet)."""

    ANSWERS = {
        'hanumanLeap': (0, 'Hanuman leap scene\tRamayan Official\t1080\t95', ''),
        'ravanLaughs': (1, '', 'ERROR: [youtube] ravanLaughs: Video unavailable. This video has been removed by the uploader'),
        'sitaSwayam1': (1, '', 'ERROR: [youtube] sitaSwayam1: Unable to download webpage: <urlopen error timed out>'),
        'ramBreaksBw': (0, 'Ram all scenes\tA fan\t720\t7800', ''),
        'lankaBurns1': (0, 'Lanka burns\tA fan\t1080\t1500', ''),
    }
    PAGES = {'https://tenor.com/view/hanuman-gif-111': 404, 'https://www.tumblr.com/ramfan/77': 403}

    def setUp(self):
        super().setUp()
        from editkaro import library_files as lf
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib'
        self.lib.mkdir()
        self.asked = []

        def ytdlp(*args, timeout=900):
            vid = re.search(r'v=([\w-]{11})', args[-1]).group(1)
            self.asked.append(vid)
            code, out, err = self.ANSWERS[vid]
            return SimpleNamespace(returncode=code, stdout=out, stderr=err)

        def page_status(url, timeout=20):
            self.asked.append(url)
            return self.PAGES[url]
        for p in (mock.patch.object(assets, 'library', lambda: self.lib), mock.patch.object(assets, 'CACHE', self.root),
                  mock.patch.object(library, 'settings', lambda: {}), mock.patch.object(lf, 'settings', lambda: {}),
                  mock.patch.object(assets, 'ytdlp', ytdlp), mock.patch.object(assets, 'page_status', page_status)):
            p.start()
            self.patches.append(p)
        self.pdir = self.project('ramayan-review', [
            {'key': 'hanuman', 'links': [{'url': 'https://youtu.be/hanumanLeap', 'kind': 'scene', 'for': ['P1']},
                                         {'url': 'https://www.youtube.com/watch?v=ravanLaughs', 'kind': 'scene'},
                                         {'url': 'https://tenor.com/view/hanuman-gif-111', 'kind': 'gif'},
                                         {'url': 'https://www.tumblr.com/ramfan/77', 'kind': 'gif'}]},
            {'key': 'ram', 'links': [{'url': 'https://youtu.be/sitaSwayam1', 'kind': 'scene'},
                                     {'url': 'https://youtu.be/ramBreaksBw', 'kind': 'compilation'},
                                     {'url': 'https://youtu.be/lankaBurns1', 'kind': 'scene'}]}])

    def tearDown(self):
        super().tearDown()
        self.tmp.cleanup()

    def project(self, name, subjects):
        pdir = self.root / name
        (pdir / 'broll' / 'research').mkdir(parents=True)
        (pdir / 'broll' / 'research' / 'research-01.json').write_text(json.dumps({'subjects': subjects}), encoding='utf-8')
        return pdir

    def answer(self, pdir=None):
        return json.loads(((pdir or self.pdir) / 'broll' / 'research' / 'research-01.json').read_text(encoding='utf-8'))

    def check(self, pdir=None):
        from editkaro import research
        with mock.patch('builtins.print'):
            return research.check_links(pdir or self.pdir)

    def test_dead_dropped_network_kept_long_named(self):
        from editkaro import library_files as lf
        lines = self.check()
        subs = {s['key']: s for s in self.answer()['subjects']}
        self.assertEqual([ln['url'] for ln in subs['hanuman']['links']],
                         ['https://youtu.be/hanumanLeap', 'https://www.tumblr.com/ramfan/77'])    # a 403 is not gone
        self.assertEqual([(d['url'], d['why']) for d in subs['hanuman']['dropped_links']],
                         [('https://www.youtube.com/watch?v=ravanLaughs',
                           'ravanLaughs: Video unavailable. This video has been removed by the uploader'),
                          ('https://tenor.com/view/hanuman-gif-111', 'the page answered 404')])
        self.assertEqual(len(subs['ram']['links']), 3)                # a network error never drops a link
        self.assertEqual(lf.status('yt:ravanLaughs')[0], 'gone')
        self.assertEqual(lf.status('yt:sitaSwayam1')[0], 'ok')
        rec = assets.asset('yt:hanumanLeap')
        self.assertEqual((rec['title'], rec['channel'], rec['height'], rec['duration']),
                         ('Hanuman leap scene', 'Ramayan Official', 1080, 95.0))
        text = '\n'.join(lines)
        self.assertIn('long: Ram all scenes (2 h 10 min)', text)
        self.assertIn('long for a scene: Lanka burns (25 min)', text)
        self.assertIn('2 dropped, 2 long', lines[0])

    def test_what_was_learned_is_not_asked_again(self):
        self.check()
        self.asked.clear()
        self.check()
        self.assertEqual(sorted(self.asked), ['https://www.tumblr.com/ramfan/77', 'sitaSwayam1'])
        self.asked.clear()                                           # another video, the same dead link: no question
        other = self.project('ramayan-songs', [{'key': 'ravan', 'links': [
            {'url': 'https://youtu.be/ravanLaughs', 'kind': 'scene'}, {'url': 'https://youtu.be/hanumanLeap', 'kind': 'scene'}]}])
        self.check(other)
        self.assertEqual(self.asked, [])
        self.assertEqual([ln['url'] for ln in self.answer(other)['subjects'][0]['links']], ['https://youtu.be/hanumanLeap'])

    def test_given_sources_needs_no_look_of_its_own_after_the_check(self):
        self.check()
        self.asked.clear()
        with mock.patch.object(assets, 'search_copy', lambda *a, **k: None), mock.patch('builtins.print'):
            assets.given_sources(['https://youtu.be/hanumanLeap'], [], found=True)
        self.assertEqual(self.asked, [])

    def test_off_in_the_settings_changes_nothing(self):
        before = self.answer()
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / 'settings.json'
            cfg.write_text(json.dumps({'check_links': False}), encoding='utf-8')
            with mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(cfg)}):
                self.assertEqual(self.check(), [])
        self.assertEqual(self.answer(), before)
        self.assertEqual(self.asked, [])



class RedoOnlyWhatChanged(unittest.TestCase):
    """Idea 1: polish --build keeps an effect's pictures, the held last frame and the graphics when nothing they
    depend on changed; settings "rebuild_all": true draws everything again."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def rebuild_all(self):
        cfg = self.d / 'rebuild.json'
        cfg.write_text(json.dumps({'rebuild_all': True}), encoding='utf-8')
        return mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(cfg)})

    def drawn(self):
        from editkaro import effects
        return mock.patch.object(effects, 'hearts_frames', wraps=effects.hearts_frames)

    def test_an_effect_is_kept_when_nothing_changed(self):
        from editkaro import effects
        out = self.d / 'E01'
        with self.drawn() as frames:
            a = effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, 1.2)
            first = Path(a['pattern'] % 1).stat().st_mtime_ns
            b = effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, 1.2)
        self.assertEqual(frames.call_count, 1)
        self.assertTrue(b.get('cached'))
        self.assertFalse(a.get('cached'))
        self.assertEqual({k: b[k] for k in a}, a)
        self.assertTrue(Path(b['mov']).is_file())
        self.assertEqual(Path(b['pattern'] % 1).stat().st_mtime_ns, first)

    def test_an_effect_is_drawn_again_when_its_place_length_or_size_changed(self):
        from editkaro import effects
        out = self.d / 'E02'
        with self.drawn() as frames:
            effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, mov=False)
            effects.render('hearts', out, 128, 72, 25, (0.4, 0.7), 1.0, mov=False)          # his hands moved
            effects.render('hearts', out, 128, 72, 25, (0.4, 0.7), 1.2, mov=False)          # longer
            got = effects.render('hearts', out, 128, 72, 25, (0.4, 0.7), 1.2, 1.3, mov=False)  # a zoomed piece
            again = effects.render('hearts', out, 128, 72, 25, (0.4, 0.7), 1.2, 1.3, mov=False)
        self.assertEqual(frames.call_count, 4)
        self.assertEqual(got['frames'], 30)
        self.assertTrue(again.get('cached'))

    def test_a_missing_picture_rebuild_all_or_no_cache_draws_it_again(self):
        from editkaro import effects
        out = self.d / 'E03'
        with self.drawn() as frames:
            a = effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, mov=False)
            Path(a['pattern'] % a['last']).unlink()
            effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, mov=False)
            with self.rebuild_all():
                effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, mov=False)
            effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, mov=False, cache=False)
            kept = effects.render('hearts', out, 128, 72, 25, (0.5, 0.7), 1.0, mov=False)
        self.assertEqual(frames.call_count, 4)
        self.assertTrue(kept.get('cached'))
        self.assertTrue(Path(kept['pattern'] % kept['last']).is_file())

    def test_the_held_last_frame_is_kept_and_made_again_when_it_changed(self):
        from editkaro import polish
        video = self.d / 'ravan.mp4'
        tiny_video(video)
        timeline = {'fps': '10/1', 'width': 64, 'height': 64, 'frames': 30, 'media': {'m1': {'path': str(video)}},
                    'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': 3.0, 'rec_f': 0, 'len_f': 30}]}}
        folder = self.d / 'overlays'
        with mock.patch.object(polish.subprocess, 'run', wraps=subprocess.run) as run:
            out = polish.hold_clip(timeline, folder, 15)
            made = run.call_count
            self.assertTrue(out.is_file())
            self.assertEqual(polish.hold_clip(timeline, folder, 15), out)
            self.assertEqual(run.call_count, made)                                      # kept: no ffmpeg
            polish.hold_clip(timeline, folder, 20)                                      # held longer: made again
            self.assertGreater(run.call_count, made)
            n = run.call_count
            with self.rebuild_all():
                polish.hold_clip(timeline, folder, 20)
            self.assertGreater(run.call_count, n)

    def test_rebuild_all_draws_the_graphics_again(self):
        from editkaro import graphics
        from tests import test_graphics as tg
        home = self.d / 'home'
        (home / 'node_modules' / 'gsap' / 'dist').mkdir(parents=True)
        (home / 'node_modules' / 'gsap' / 'dist' / 'gsap.min.js').write_text('/* gsap */', encoding='utf-8')
        for p in (mock.patch.object(graphics, 'HOME', home),
                  mock.patch.object(graphics, 'render', side_effect=tg.fake_render),
                  mock.patch.object(graphics, 'to_mov', side_effect=tg.fake_mov),
                  mock.patch.object(graphics, 'ready', return_value=(True, ''))):
            p.start()
            self.addCleanup(p.stop)
        tg.fake_render.calls = 0
        out = self.d / 'G01'
        graphics.make('nametag', {'name': 'Hanuman'}, out, 640, 360, 25)
        self.assertTrue(graphics.make('nametag', {'name': 'Hanuman'}, out, 640, 360, 25).get('cached'))
        with self.rebuild_all():
            self.assertFalse(graphics.make('nametag', {'name': 'Hanuman'}, out, 640, 360, 25).get('cached'))
        self.assertEqual(tg.fake_render.calls, 2)

    def test_rebuild_all_is_off_by_default_and_explained(self):
        from editkaro.common import DEFAULT_SETTINGS
        self.assertIs(DEFAULT_SETTINGS['rebuild_all'], False)
        self.assertIn('`rebuild_all`', (ROOT / 'docs' / 'usage.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
