"""010, the B-roll library that remembers. A made-up library in a temporary folder (Ramayan sources: Hanuman's leap,
Sita in the Ashok Vatika, Ravan's laugh); no internet, no real download.

Phase 1: the database (library.db): the move from index.json, the maps and frames.json; the same answers as before;
nothing forgotten when files go; a site's terms the one way out; backups; the way back (--to-json).
Phase 2: the files table and checksums, `library --check [--deep]`, the cases A-E (tiny ffmpeg videos and a stand-in
download: no internet), a video gone only by the site's own words, `--space`, `--clean` (asked first), `--keep`."""
import datetime
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from editkaro import assets, cleanup, library, library_files as lf, research

SHOTS = [[0.0, 3.5], [3.5, 8.0], [8.0, 12.25], [12.25, 20.0]]
MAP = {'version': 1, 'by': 'gemini gemini-test', 'made': '2026-12-10', 'stretches': [
    {'a': 0.0, 'b': 3.5, 'who': 'Hanuman', 'what': 'Hanuman leaps over the ocean', 'mood': 'action', 'shot': 'wide',
     'bad': ''},
    {'a': 8.0, 'b': 12.25, 'who': 'Hanuman, Sita', 'what': 'Hanuman gives Sita the ring', 'mood': 'charming',
     'shot': 'close', 'bad': ''}]}
INDEX = {'version': 1, 'assets': {
    'yt:hanumanleap': {'source': 'youtube', 'url': 'https://www.youtube.com/watch?v=hanumanleap',
                       'title': 'Hanuman leap (scene pack)', 'channel': 'Ramayan scenes', 'official': False,
                       'duration': 20.0, 'folder': 'yt/hanumanleap', 'licence': 'unofficial upload: copyright unclear',
                       'film': {'title': 'Ramayan', 'year': 1987}, 'fetched': '2026-12-10', 'in_use': True,
                       'quality': {'detail': 0.21, 'soft': False, 'mark': None},
                       'used': [{'project': 'ramayan-review', 'item': 'P3', 'date': '2026-12-10'},
                                {'project': 'ramayan-review', 'item': 'P3', 'date': '2026-12-10'},   # --place again
                                {'project': 'ramayan-review', 'item': 'P7', 'date': '2026-12-11'}]},
    'yt:ravanlaugh': {'source': 'youtube', 'url': 'https://www.youtube.com/watch?v=ravanlaugh', 'title': 'Ravan laughs',
                      'official': True, 'folder': 'yt/ravanlaugh', 'licence': 'studio copyright', 'fetched': '2026-12-09',
                      'used': []},
    'tmdb:77:backdrop:sita.jpg': {'source': 'tmdb', 'url': 'https://www.themoviedb.org/movie/77',
                                  'title': 'Ramayan (backdrop)', 'file': 'tmdb/77/backdrop-sita.jpg',
                                  'licence': 'studio image via the TMDB API', 'expires': '2026-06-01',
                                  'fetched': '2025-12-01', 'used': []},
    'giphy:Sita123': {'source': 'giphy', 'url': 'https://giphy.com/gifs/sita-Sita123', 'title': 'GIF on GIPHY: Sita',
                      'file': 'giphy/Sita123.mp4', 'licence': 'a GIF on GIPHY', 'fetched': '2026-12-10', 'used': []},
    'wikimedia:Ashok_Vatika.jpg': {'source': 'wikimedia', 'url': 'https://commons.wikimedia.org/wiki/File:Ashok_Vatika.jpg',
                                   'title': 'Sita in the Ashok Vatika', 'author': 'Raja Ravi Varma',
                                   'licence': 'Public domain', 'credit_line': 'Raja Ravi Varma, Public domain',
                                   'file': 'wikimedia/Ashok_Vatika.jpg', 'fetched': '2026-12-10', 'used': []}}}


class Base(unittest.TestCase):
    """A made-up library: index.json, a map, frames.json files (a YouTube folder, a GIF's folder), some files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib'
        self.patches = [mock.patch.object(assets, 'library', lambda: self.lib),
                        mock.patch.object(assets, 'CACHE', self.root),
                        mock.patch.object(library, 'settings', lambda: {})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def make_json_library(self):
        for folder in ('yt/hanumanleap', 'yt/ravanlaugh', 'tmdb/77', 'wikimedia', 'giphy/Sita123'):
            (self.lib / folder).mkdir(parents=True, exist_ok=True)
        (self.lib / 'index.json').write_text(json.dumps(INDEX, indent=2), encoding='utf-8')
        (self.lib / 'yt/hanumanleap/map.json').write_text(json.dumps(MAP), encoding='utf-8')
        for folder, shots in (('yt/hanumanleap', SHOTS), ('giphy/Sita123', [[0.0, 2.4]])):
            (self.lib / folder / 'frames.json').write_text(json.dumps({'model': 'm', 'fps': 25.0, 'frames': [],
                                                                       'shots': shots}), encoding='utf-8')
        (self.lib / 'yt/hanumanleap/search.mp4').write_bytes(b'v' * 300)
        (self.lib / 'yt/hanumanleap/piece-0.0-6.0.mp4').write_bytes(b'p' * 900)
        (self.lib / 'yt/ravanlaugh/search.mp4').write_bytes(b'v' * 200)
        (self.lib / 'tmdb/77/backdrop-sita.jpg').write_bytes(b'j' * 100)
        (self.lib / 'giphy/Sita123.mp4').write_bytes(b'g' * 50)
        (self.lib / 'wikimedia/Ashok_Vatika.jpg').write_bytes(b'w' * 70)


class TheMove(Base):
    def test_the_first_look_moves_everything_in_and_gives_the_same_answers(self):
        self.make_json_library()
        before = (self.lib / 'index.json').read_bytes()
        with mock.patch('builtins.print'):
            ix = assets.index()
        self.assertTrue((self.lib / library.DB_NAME).exists())          # a test's own folder: its database inside it
        for aid, a in INDEX['assets'].items():
            got = ix['assets'][aid]
            self.assertEqual({k: v for k, v in got.items() if k != 'used'}, {k: v for k, v in a.items() if k != 'used'})
        self.assertEqual(ix['assets']['yt:hanumanleap']['used'],                  # the repeat of --place is one use
                         [{'project': 'ramayan-review', 'item': 'P3', 'date': '2026-12-10'},
                          {'project': 'ramayan-review', 'item': 'P7', 'date': '2026-12-11'}])
        self.assertEqual(research.load_map('yt:hanumanleap'), MAP)
        self.assertIsNone(research.load_map('yt:ravanlaugh'))
        self.assertEqual(library.shots('yt:hanumanleap'), SHOTS)
        self.assertEqual(library.shots('giphy:Sita123'), [[0.0, 2.4]])          # a GIF's fingerprint, next to its file
        self.assertEqual(research._shots('giphy:Sita123'), [])                   # (as before: no folder, no shots there)
        self.assertEqual(assets.asset('wikimedia:Ashok_Vatika.jpg')['author'], 'Raja Ravi Varma')
        self.assertEqual(assets.asset('yt:nothere'), {})
        self.assertEqual((self.lib / 'index.json').read_bytes(), before)        # the old file stays as it was
        self.assertEqual((self.lib / 'index-before-library.json').read_bytes(), before)

    def test_the_dry_run_compares_and_writes_nothing(self):
        self.make_json_library()
        n, problems, files = library.dry_run()
        self.assertEqual(problems, [])
        self.assertEqual(n, {'sources': 5, 'uses': 2, 'maps': 1, 'moments': 2, 'shots': 2})
        self.assertEqual((files['records'], files['use records'], files['distinct uses'], files['stretches']), (5, 3, 2, 2))
        self.assertFalse((self.lib / library.DB_NAME).exists())
        self.assertFalse((self.lib / 'index-before-library.json').exists())

    def test_a_damaged_map_is_left_out_never_a_stop(self):
        self.make_json_library()
        (self.lib / 'yt/ravanlaugh/map.json').write_text('{"stretches": [{"a": 1.0', encoding='utf-8')   # cut short
        broken = {**MAP, 'stretches': MAP['stretches'] + [{'who': 'Hanuman', 'what': 'no seconds'}]}
        (self.lib / 'yt/hanumanleap/map.json').write_text(json.dumps(broken), encoding='utf-8')
        n, problems, files = library.dry_run()
        self.assertEqual((problems, files['maps that cannot be read']), ([], 1))
        with mock.patch('builtins.print'):
            self.assertEqual(len(assets.index()['assets']), 5)
        self.assertEqual(research.load_map('yt:hanumanleap'), MAP)
        self.assertIsNone(research.load_map('yt:ravanlaugh'))
        assets.remember('yt:ravanlaugh', film={'title': 'Ramayan', 'year': 1987}, title=['odd', 'title'])
        self.assertEqual(assets.asset('yt:ravanlaugh')['title'], ['odd', 'title'])   # kept whole, whatever its kind

    def test_a_difference_stops_the_move_and_keeps_nothing(self):
        self.make_json_library()
        with mock.patch.object(library, 'verify', return_value=['yt:hanumanleap: its map differs']):
            with self.assertRaises(library.MoveError) as e:
                assets.index()
        self.assertIn('nothing was kept', str(e.exception))
        con = sqlite3.connect(str(self.lib / library.DB_NAME))
        try:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM sources').fetchone()[0], 0)
            self.assertIsNone(con.execute("SELECT value FROM meta WHERE name = 'json_stamp'").fetchone())
        finally:
            con.close()
        with mock.patch('builtins.print'):
            self.assertEqual(len(assets.index()['assets']), 5)                  # fixed: the next look moves it in

    def test_an_older_editkaro_changing_index_json_is_brought_in_merged(self):
        self.make_json_library()
        with mock.patch('builtins.print'):
            assets.remember('yt:sitaswayamvar', source='youtube', title='Sita swayamvar', folder='yt/sitaswayamvar')
        old = json.loads((self.lib / 'index.json').read_text(encoding='utf-8'))
        old['assets']['yt:ravanlaugh']['height'] = 720                         # the old version changed one record
        old['assets']['yt:ravanlaugh']['used'] = [{'project': 'lanka', 'item': 'P1', 'date': '2026-12-12'}]
        del old['assets']['yt:hanumanleap']                                      # ... and left one out
        (self.lib / 'index.json').write_text(json.dumps(old), encoding='utf-8')
        with mock.patch('builtins.print'):
            ix = assets.index()['assets']
        self.assertEqual(ix['yt:ravanlaugh']['height'], 720)
        self.assertEqual(ix['yt:ravanlaugh']['used'], [{'project': 'lanka', 'item': 'P1', 'date': '2026-12-12'}])
        self.assertIn('yt:hanumanleap', ix)                                     # nothing deleted by it
        self.assertIn('yt:sitaswayamvar', ix)

    def test_the_way_back_writes_index_json_and_the_maps(self):
        self.make_json_library()
        with mock.patch('builtins.print'):
            assets.remember('yt:ravanlaugh', height=1080)
        (self.lib / 'yt/hanumanleap/map.json').unlink()
        recs, maps = library.to_json()
        self.assertEqual((recs, maps), (5, 1))
        back = json.loads((self.lib / 'index.json').read_text(encoding='utf-8'))
        self.assertEqual(back, assets.index())
        self.assertEqual(back['assets']['yt:ravanlaugh']['height'], 1080)
        self.assertEqual(json.loads((self.lib / 'yt/hanumanleap/map.json').read_text(encoding='utf-8')), MAP)
        with mock.patch.object(library, '_import', side_effect=AssertionError('brought in again')):
            assets.index()                                                      # written by us: not brought in again


class NothingForgotten(Base):
    def setUp(self):
        super().setUp()
        self.make_json_library()
        with mock.patch('builtins.print'):
            assets.index()

    def test_remember_adds_fields_and_keeps_the_rest(self):
        a = assets.remember('yt:ravanlaugh', height=720, title=None, given=True)
        self.assertEqual((a['height'], a['title'], a['given'], a['used']), (720, 'Ravan laughs', True, []))
        b = assets.remember('yt:sitaswayamvar', source='youtube', title='Sita swayamvar')
        self.assertEqual(b['fetched'], __import__('datetime').date.today().isoformat())
        (self.lib / 'yt/kumbhkaran').mkdir(parents=True)                     # fingerprinted first, then remembered
        (self.lib / 'yt/kumbhkaran/frames.json').write_text(json.dumps({'shots': [[0.0, 5.0]]}), encoding='utf-8')
        assets.remember('yt:kumbhkaran', source='youtube', folder='yt/kumbhkaran')
        shutil.rmtree(self.lib / 'yt/kumbhkaran')
        self.assertEqual(library.shots('yt:kumbhkaran'), [[0.0, 5.0]])         # kept with the record

    def test_save_index_keeps_changes_and_adds_uses_but_never_deletes(self):
        ix = assets.index()
        ix['assets']['yt:ravanlaugh']['used'].append({'project': 'lanka', 'item': 'P2', 'date': '2026-12-16'})
        ix['assets']['yt:ravanlaugh']['used'].append({'project': 'lanka', 'item': 'P2', 'date': '2026-12-16'})
        ix['assets']['yt:ravanlaugh']['in_use'] = True
        ix['assets'].setdefault('x:99', {}).setdefault('used', []).append({'project': 'lanka', 'item': 'P5'})
        del ix['assets']['wikimedia:Ashok_Vatika.jpg']
        assets.save_index(ix)
        got = assets.index()['assets']
        self.assertEqual(got['yt:ravanlaugh']['used'], [{'project': 'lanka', 'item': 'P2', 'date': '2026-12-16'}])
        self.assertTrue(got['yt:ravanlaugh']['in_use'])
        self.assertEqual(got['x:99']['used'], [{'project': 'lanka', 'item': 'P5'}])
        self.assertIn('wikimedia:Ashok_Vatika.jpg', got)

    def test_deleted_files_keep_their_map_shots_and_uses(self):
        shutil.rmtree(self.lib / 'yt')                                          # the whole YouTube downloads gone
        self.assertEqual(research.load_map('yt:hanumanleap'), MAP)
        self.assertEqual(library.shots('yt:hanumanleap'), SHOTS)
        self.assertEqual(len(assets.asset('yt:hanumanleap')['used']), 2)
        self.assertEqual(research.library_for(['Hanuman']), ['yt:hanumanleap'])  # phase 2: fetched again when needed

    def test_a_newer_map_keeps_the_old_one(self):
        st = [{'a': 3.5, 'b': 8.0, 'who': 'Hanuman', 'what': 'Hanuman bows to Ram', 'mood': 'calm', 'shot': 'close',
               'bad': ''}]
        self.assertEqual(research.save_map('yt:hanumanleap', st, 'claude'), 1)
        self.assertEqual(research.load_map('yt:hanumanleap')['stretches'], st)
        self.assertEqual(research.load_map('yt:hanumanleap')['by'], 'claude')
        research.save_map('yt:hanumanleap', st, 'claude')                       # the same map again: no new rows
        with library.connect() as con:
            rows = con.execute('SELECT latest, COUNT(*) FROM moments GROUP BY latest ORDER BY latest').fetchall()
        self.assertEqual(rows, [(0, 2), (1, 1)])
        self.assertEqual(research.save_map('yt:unknown', st, 'claude'), 0)     # no record: no map

    def test_clean_removes_files_and_forgets_only_what_a_site_says(self):
        with mock.patch.object(assets, 'size_gb', side_effect=[1.0, 0.5]):
            gone = assets.clean(limit_gb=0.9)
        self.assertEqual(gone, ['tmdb:77:backdrop:sita.jpg', 'yt:ravanlaugh'])  # expired; then the oldest unused
        ix = assets.index()['assets']
        self.assertNotIn('tmdb:77:backdrop:sita.jpg', ix)                       # TMDB's 6 months: record and file
        self.assertFalse((self.lib / 'tmdb/77/backdrop-sita.jpg').exists())
        self.assertIn('yt:ravanlaugh', ix)                                      # over the limit: its files only
        self.assertFalse((self.lib / 'yt/ravanlaugh').exists())
        self.assertTrue((self.lib / 'yt/hanumanleap').exists())                 # used by a project: stays
        with mock.patch.object(assets, 'size_gb', side_effect=[1.0, 0.95, 0.9]):
            self.assertEqual(assets.clean(limit_gb=0.1), ['giphy:Sita123', 'wikimedia:Ashok_Vatika.jpg'])

    def test_a_clean_up_of_a_project_keeps_the_records(self):
        out = self.root / 'output'
        pdir = out / 'ramayan-review'
        (pdir / 'broll').mkdir(parents=True)
        (pdir / 'project.json').write_text('{}', encoding='utf-8')
        (pdir / 'broll' / 'finds.json').write_text('{"P3": "yt:hanumanleap"}', encoding='utf-8')
        with mock.patch.object(cleanup, 'OUTPUT', out):
            cleanup.run(pdir, 'keep_edit', quiet=True)
        self.assertFalse((self.lib / 'yt/hanumanleap').exists())
        self.assertEqual(research.load_map('yt:hanumanleap'), MAP)
        self.assertEqual(assets.asset('yt:hanumanleap')['title'], 'Hanuman leap (scene pack)')

    def test_two_steps_writing_at_once_lose_nothing(self):
        def many(k):
            for n in range(15):
                assets.remember(f'yt:t{k}-{n}', source='youtube', title=f'Hanuman {k}.{n}')
                assets.remember('yt:ravanlaugh', **{f'seen_{k}': n})
        threads = [threading.Thread(target=many, args=(k,)) for k in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        ix = assets.index()['assets']
        self.assertEqual(sum(1 for a in ix if a.startswith('yt:t')), 90)
        self.assertEqual([ix['yt:ravanlaugh'][f'seen_{k}'] for k in range(6)], [14] * 6)


class WhereAndCopies(Base):
    def test_the_owners_library_sits_next_to_the_downloads_never_inside(self):
        main = self.root / 'assets'
        with mock.patch.object(assets, 'library', lambda: main):
            self.assertEqual(library.db_path(), self.root / 'library.db')
            self.assertTrue(library.is_main())
        self.assertEqual(library.db_path(), self.lib / 'library.db')            # a test's own folder
        self.assertFalse(library.is_main())
        with mock.patch.object(library, 'settings', lambda: {'library_db': str(self.root / 'x' / 'my.db')}):
            self.assertEqual(library.db_path(), self.root / 'x' / 'my.db')

    def test_a_copy_before_every_search_and_place_the_last_five_kept(self):
        self.assertIsNone(library.backup())                                     # nothing to copy yet
        assets.remember('yt:hanumanleap', title='Hanuman leap')
        d = self.lib / 'library-backups'
        d.mkdir()
        for n in range(6):
            (d / f'library-2026120{n}-000000.db').write_bytes(b'')
        out = library.backup()
        self.assertEqual(len(list(d.glob('library-*.db'))), 5)
        self.assertTrue(out.exists())
        con = sqlite3.connect(str(out))
        try:
            self.assertEqual(con.execute('SELECT title FROM sources').fetchone()[0], 'Hanuman leap')
        finally:
            con.close()

    def test_the_tests_never_open_the_owners_library(self):
        main = self.root / 'assets'
        with mock.patch.dict('os.environ', {'EDITKARO_LIBRARY': 'off'}):
            with mock.patch.object(assets, 'library', lambda: main):
                with self.assertRaises(library.NotInTests):
                    assets.index()
                with self.assertRaises(library.NotInTests):
                    library.backup()
                from editkaro import broll
                with self.assertRaises(library.NotInTests):                     # never swallowed as "no copy"
                    broll.backup_library()
            self.assertEqual(assets.index()['assets'], {})                      # a test's own folder: fine
        self.assertFalse((self.root / 'library.db').exists())
        with mock.patch.object(library, 'backup', side_effect=OSError('disk full')), \
                mock.patch('builtins.print') as said:
            from editkaro import broll
            broll.backup_library()                                              # a full disk: said, never a stop
        self.assertIn('no copy of the B-roll library', said.call_args[0][0])

    def test_the_report_says_what_it_holds(self):
        self.make_json_library()
        lines = []
        with mock.patch('builtins.print', side_effect=lambda *a, **k: lines.append(' '.join(map(str, a)))):
            library.report()
        text = '\n'.join(lines)
        self.assertIn('sources: 5 (2 YouTube', text)
        self.assertIn('moments: 2 in 1 mapped sources', text)
        self.assertIn('Hanuman (2)', text)
        self.assertIn('used: 2 places in 1 project(s)', text)
        self.assertIn('missing from disk: 0', text)
        self.assertIn('films with pictures: 1 (Ramayan)', text)


def make_video(path, cuts=(3.5, 4.5, 4.25, 7.75), colours=('red', 'blue', 'green', 'yellow')):
    """A tiny video: flat colours, one hard cut between each (so the cuts are where `cuts` add up)."""
    ins = []
    for c, d in zip(colours, cuts):
        ins += ['-f', 'lavfi', '-i', f'color=c={c}:s=64x64:r=10:d={d}']
    n = len(cuts)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex',
                    ''.join(f'[{i}:v]' for i in range(n)) + f'concat=n={n}:v=1:a=0[v]', '-map', '[v]', '-pix_fmt', 'yuv420p',
                    '-c:v', 'libx264', '-preset', 'ultrafast', str(path)], check=True)


class FakeSite:
    """A stand-in for yt-dlp: answers the length question, makes a piece or a search copy from a tiny video, or fails
    with the words a site (or a network) would use. No internet."""

    def __init__(self, video, length=20.0):
        self.video, self.length, self.calls, self.stderr = Path(video), length, [], None

    def __call__(self, *args, timeout=0):
        self.calls.append(args)
        if self.stderr:
            return SimpleNamespace(returncode=1, stdout='', stderr=self.stderr)
        if '--print' in args:
            return SimpleNamespace(returncode=0, stdout=f'{self.length}\n', stderr='')
        out = Path(args[args.index('-o') + 1])
        if '--download-sections' in args:
            lo, hi = args[args.index('--download-sections') + 1].lstrip('*').split('-')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', lo, '-i', str(self.video), '-t', str(float(hi) - float(lo)),
                            '-c:v', 'libx264', '-preset', 'ultrafast', str(out)], check=True)
        else:
            shutil.copy(self.video, out.with_name('search.mp4'))
        return SimpleNamespace(returncode=0, stdout='', stderr='')


class FilesCome(Base):
    """Phase 2. A made-up library with real tiny videos: Hanuman's leap (a 360p copy and a piece) and Ravan's laugh."""

    def setUp(self):
        super().setUp()
        self.make_json_library()
        self.out = self.root / 'output'
        self.out.mkdir()
        for p in (mock.patch.object(lf, '_output', lambda: self.out), mock.patch.object(lf, 'settings', lambda: {})):
            p.start()
            self.patches.append(p)
        self.web = self.root / 'web.mp4'
        make_video(self.web)                                                    # 20 s, cuts at 3.5, 8.0, 12.25
        shutil.copy(self.web, self.lib / 'yt/hanumanleap/search.mp4')
        shutil.copy(self.web, self.lib / 'yt/ravanlaugh/search.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(self.web), '-t', '6', '-c:v', 'libx264', '-preset', 'ultrafast',
                        str(self.lib / 'yt/hanumanleap/piece-0.0-6.0.mp4')], check=True)
        with mock.patch('builtins.print'):
            assets.index()
        self.site = FakeSite(self.web)
        self.p_site = mock.patch.object(assets, 'ytdlp', self.site)
        self.p_site.start()
        self.patches.append(self.p_site)

    def say(self, fn, *a, **k):
        lines = []
        with mock.patch('builtins.print', side_effect=lambda *x, **kw: lines.append(' '.join(map(str, x)))):
            res = fn(*a, **k)
        return res, '\n'.join(lines)

    def files(self, where=''):
        with library.connect() as con:
            return con.execute(f'SELECT path, kind, present, bytes, checksum, duration FROM files {where} ORDER BY path').fetchall()

    def record(self, aid):
        with library.connect() as con:
            return con.execute('SELECT status, gone_why, gone_checked, data FROM sources WHERE id = ?', (aid,)).fetchone()

    # ---- the files table, checks

    def test_check_writes_every_file_down_with_a_checksum_and_a_length(self):
        res, text = self.say(lf.check)
        rows = {r[0]: r for r in self.files()}
        self.assertEqual(rows['yt/hanumanleap/search.mp4'][1:3], ('search', 1))
        self.assertEqual(rows['yt/hanumanleap/piece-0.0-6.0.mp4'][1], 'piece')
        self.assertEqual(len(rows['yt/hanumanleap/search.mp4'][4]), 40)          # BLAKE2b, 20 bytes
        self.assertAlmostEqual(rows['yt/hanumanleap/search.mp4'][5], 20.0, delta=0.3)
        self.assertEqual(rows['yt/hanumanleap/map.json'][1], 'map')
        self.assertIn('checked', text)
        self.assertEqual(self.say(lf.check)[0]['new'], 0)                        # the second look finds nothing new

    def test_a_deleted_file_is_marked_missing_never_forgotten(self):
        self.say(lf.check)
        (self.lib / 'yt/hanumanleap/piece-0.0-6.0.mp4').unlink()
        _, text = self.say(lf.check)
        self.assertEqual(dict((r[0], r[2]) for r in self.files())['yt/hanumanleap/piece-0.0-6.0.mp4'], 0)
        self.assertIn('1 file(s) missing', text)
        self.assertIn("the piece is missing, the 360p copy is there", text)       # case B'
        self.assertEqual(len(assets.index()['assets']), 5)                       # every record stays
        self.assertEqual(len(research.load_map('yt:hanumanleap')['stretches']), 2)

    def test_deep_reads_the_checksums_and_finds_a_damaged_file(self):
        self.say(lf.check)
        p = self.lib / 'giphy/Sita123.mp4'
        p.write_bytes(b'X' * 50)                                                 # the same size, other bytes
        self.assertEqual(self.say(lf.scan)[0]['damaged'], [])                    # a quick look trusts the size
        res, text = self.say(lf.check, deep=True)
        self.assertEqual(res['damaged'], ['giphy/Sita123.mp4'])
        self.assertIn('damaged', text)

    def test_a_changed_size_is_reported_and_a_file_nobody_knows_is_listed(self):
        self.say(lf.check)
        (self.lib / 'tmdb/77/backdrop-sita.jpg').write_bytes(b'j' * 130)
        (self.lib / 'stray.bin').write_bytes(b'z' * 10)
        res, text = self.say(lf.check)
        self.assertEqual(res['changed'], ['tmdb/77/backdrop-sita.jpg'])
        self.assertIn('stray.bin', res['unknown'])
        self.assertTrue((self.lib / 'stray.bin').exists())                       # nothing deletes it

    def test_a_video_that_does_not_play_is_found(self):
        (self.lib / 'yt/ravanlaugh/search.mp4').write_bytes(b'not a video' * 20)
        res, _ = self.say(lf.check)
        self.assertIn('yt/ravanlaugh/search.mp4', res['unplayable'])

    # ---- cases A-E

    def test_case_a_the_piece_is_there_no_download(self):
        got, off = assets.piece('hanumanleap', 1.0, 4.0)
        self.assertEqual((got.name, off), ('piece-0.0-6.0.mp4', 0.0))
        self.assertEqual(self.site.calls, [])

    def test_a_piece_changed_in_size_is_made_again(self):
        self.say(lf.check)
        (self.lib / 'yt/hanumanleap/piece-0.0-6.0.mp4').write_bytes(b'')
        got, off = assets.piece('hanumanleap', 1.0, 4.0)
        self.assertTrue(got.stat().st_size > 100)
        self.assertEqual(len(self.site.calls), 1)                                # the seconds only, no length question

    def test_case_b_the_piece_is_cut_from_a_whole_file_no_download(self):
        shutil.copy(self.web, self.lib / 'yt/hanumanleap/video.mp4')
        (self.lib / 'yt/hanumanleap/piece-0.0-6.0.mp4').unlink()
        got, off = assets.piece('hanumanleap', 9.0, 12.0)
        self.assertEqual(self.site.calls, [])
        self.assertAlmostEqual(off, 7.0)
        self.assertAlmostEqual(lf.length_of(got), 7.0, delta=0.5)
        self.assertEqual(dict((r[0], r[2]) for r in self.files())[f'yt/hanumanleap/{got.name}'], 1)

    def test_case_b_prime_only_those_seconds_are_fetched_again(self):
        (self.lib / 'yt/hanumanleap/piece-0.0-6.0.mp4').unlink()
        got, off = assets.piece('hanumanleap', 9.0, 12.0)
        self.assertEqual(len(self.site.calls), 1)
        self.assertIn('--download-sections', self.site.calls[0])
        self.assertNotIn('--print', self.site.calls[0])                          # (the 360p copy is there: no length question)
        self.assertEqual(off, 7.0)
        self.assertTrue(got.exists())

    def test_case_c_the_copy_is_missing_the_piece_is_used_the_copy_only_when_looked_at_again(self):
        (self.lib / 'yt/hanumanleap/search.mp4').unlink()
        got, _ = assets.piece('hanumanleap', 1.0, 4.0)
        self.assertEqual(self.site.calls, [])                                    # the piece needs no copy
        copy = assets.search_copy('hanumanleap')                                 # a judge must look again
        self.assertTrue(copy.exists())
        self.assertEqual(len(self.site.calls), 1)
        self.assertTrue(self.record('yt:hanumanleap')[3] and 'times_may_be_off' not in self.record('yt:hanumanleap')[3])
        self.assertEqual(research.load_map('yt:hanumanleap'), MAP)               # the map's times stay valid

    def test_case_d_nothing_on_disk_is_fetched_again_and_checked_the_same(self):
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        got, off = assets.piece('hanumanleap', 9.0, 12.0)
        self.assertEqual(len(self.site.calls), 2)                                # the length, then the seconds
        self.assertIn('--print', self.site.calls[0])
        self.assertTrue(got.exists())
        self.assertNotIn('times_may_be_off', self.record('yt:hanumanleap')[3])   # the cuts are where they were
        self.assertEqual(research.load_map('yt:hanumanleap'), MAP)
        self.assertEqual(self.record('yt:hanumanleap')[0], 'ok')

    def test_case_d_a_re_edited_upload_marks_the_times_may_be_off(self):
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        make_video(self.web, cuts=(5.0, 5.0, 5.0, 5.0))                          # the same length, the cuts moved
        _, text = self.say(assets.piece, 'hanumanleap', 9.0, 14.0)
        self.assertIn('times may be off', text)
        self.assertIn('times_may_be_off', self.record('yt:hanumanleap')[3])
        self.assertEqual(len(research.load_map('yt:hanumanleap')['stretches']), 2)   # nothing lost

    def test_case_d_another_length_marks_the_times_may_be_off(self):
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        self.site.length = 34.0
        self.say(assets.piece, 'hanumanleap', 9.0, 12.0)
        self.assertIn('times_may_be_off', self.record('yt:hanumanleap')[3])

    def test_case_e_gone_by_the_sites_own_words_nothing_deleted(self):
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        self.site.stderr = ("ERROR: [youtube] hanumanleap: Private video. Sign in if you've been granted access to this "
                            "video")
        got, text = self.say(assets.piece, 'hanumanleap', 9.0, 12.0)
        self.assertEqual(got, (None, None))
        st, why, checked, data = self.record('yt:hanumanleap')
        self.assertEqual(st, 'gone')
        self.assertIn('Private video', why)
        self.assertEqual(checked, datetime.date.today().isoformat())
        self.assertIn('is gone from the internet', text)
        self.assertEqual(len(research.load_map('yt:hanumanleap')['stretches']), 2)   # the research stays
        self.assertEqual(len(assets.asset('yt:hanumanleap')['used']), 2)
        n = len(self.site.calls)
        self.assertEqual(assets.piece('hanumanleap', 9.0, 12.0), (None, None))   # not asked again within 30 days
        self.assertEqual(len(self.site.calls), n)
        self.assertEqual(assets.search_copy('hanumanleap'), None)
        self.assertEqual(len(self.site.calls), n)

    def test_a_gone_video_is_asked_again_after_30_days_and_can_come_back(self):
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        self.site.stderr = 'ERROR: [youtube] hanumanleap: Video unavailable. This video has been removed by the uploader'
        self.say(assets.piece, 'hanumanleap', 9.0, 12.0)
        self.assertEqual(self.record('yt:hanumanleap')[0], 'gone')
        self.site.stderr = None
        later = datetime.date.today() + datetime.timedelta(days=31)
        with mock.patch.object(lf.datetime, 'date', wraps=datetime.date) as d:
            d.today.return_value = later
            d.fromisoformat = datetime.date.fromisoformat
            got, _ = self.say(assets.piece, 'hanumanleap', 9.0, 12.0)
        self.assertTrue(got[0].exists())
        self.assertEqual(self.record('yt:hanumanleap')[0], 'ok')

    def test_a_piece_on_disk_still_works_when_the_video_is_gone(self):
        lf.mark_gone('yt:hanumanleap', 'Video unavailable')
        got, _ = assets.piece('hanumanleap', 1.0, 4.0)
        self.assertEqual(got.name, 'piece-0.0-6.0.mp4')

    def test_a_network_error_the_bot_check_or_a_wrong_login_never_mark_gone(self):
        for err in ('ERROR: [youtube] hanumanleap: Unable to download webpage: <urlopen error timed out>',
                    "ERROR: [youtube] hanumanleap: Sign in to confirm you're not a bot. Use --cookies",
                    'ERROR: unable to download video data: HTTP Error 503: Service Unavailable',
                    'ERROR: [youtube] hanumanleap: Video unavailable. Connection reset by peer', 'something odd'):
            self.assertNotEqual(lf.classify(err)[0], 'gone', err)
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        self.site.stderr = 'ERROR: [youtube] hanumanleap: Unable to download webpage: The read operation timed out'
        self.assertEqual(assets.piece('hanumanleap', 9.0, 12.0), (None, None))
        self.assertEqual(self.record('yt:hanumanleap')[0], 'ok')
        self.assertEqual(lf.classify('ERROR: [youtube] x: This video has been removed by the uploader')[0], 'gone')
        self.assertEqual(lf.classify("ERROR: [youtube] x: The uploader has not made this video available in your country")[0],
                         'gone')                                                 # blocked in India: the site's own words
        self.assertNotEqual(lf.classify("ERROR: [youtube] x: Sign in to confirm your age. This video may be inappropriate")[0],
                            'gone')                                                # it plays with a login: not gone

    def test_a_gone_source_with_no_files_is_not_offered_to_the_researchers(self):
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        self.assertEqual(research.library_for(['Hanuman']), ['yt:hanumanleap'])
        lf.mark_gone('yt:hanumanleap', 'Private video')
        self.assertEqual(research.library_for(['Hanuman']), [])
        self.assertEqual(research.load_map('yt:hanumanleap'), MAP)

    def test_a_deleted_source_is_fetched_again_for_the_researchers(self):
        shutil.rmtree(self.lib / 'yt/hanumanleap')
        with mock.patch('editkaro.gemini.video_file', return_value=None), \
                mock.patch('editkaro.moments.fingerprint', return_value={'shots': SHOTS, 'frames': [], 'prints': None}):
            src = research.library_source('yt:hanumanleap')
        self.assertTrue(src and src['video'].endswith('search.mp4'))
        self.assertTrue((self.lib / 'yt/hanumanleap/search.mp4').exists())

    def test_replaced_by_says_which_source_stands_in(self):
        lf.mark_gone('yt:hanumanleap', 'Private video')
        lf.set_replaced('yt:hanumanleap', 'yt:ravanlaugh')
        with library.connect() as con:
            self.assertEqual(con.execute("SELECT status, replaced_by FROM sources WHERE id = 'yt:hanumanleap'").fetchone(),
                             ('replaced', 'yt:ravanlaugh'))
        self.assertTrue(lf.skip_gone('yt:hanumanleap'))

    # ---- space and clean

    def test_space_shows_the_kinds_and_the_biggest_sources(self):
        _, text = self.say(lf.space)
        self.assertIn('360p copies (to look through)', text)
        self.assertIn('pieces (full quality, used)', text)
        self.assertIn('yt:hanumanleap', text)
        self.assertLess(text.index('yt:hanumanleap'), text.index('yt:ravanlaugh'))   # the biggest first

    def test_clean_lists_first_and_deletes_only_with_yes_never_a_record(self):
        later = datetime.datetime.now() + datetime.timedelta(days=90)
        self.say(lf.check)
        plan, _ = lf.clean_plan(later)
        names = {p[1] for p in plan}
        self.assertEqual(names, {'yt/hanumanleap/search.mp4', 'yt/ravanlaugh/search.mp4', 'yt/hanumanleap/piece-0.0-6.0.mp4'})
        self.assertTrue(plan[0][0].startswith('360p') and plan[-1][0].startswith('pieces'))   # the order of the steps
        _, text = self.say(lf.clean, False, later)
        self.assertIn('would delete 3 file(s)', text)
        self.assertTrue((self.lib / 'yt/hanumanleap/search.mp4').exists())       # nothing deleted without yes
        _, text = self.say(lf.clean, True, later)
        self.assertFalse((self.lib / 'yt/hanumanleap/search.mp4').exists())
        self.assertTrue((self.lib / 'yt/hanumanleap/frames.json').exists())      # fingerprints stay
        self.assertEqual(len(assets.index()['assets']), 5)                       # every record
        self.assertEqual(len(research.load_map('yt:hanumanleap')['stretches']), 2)
        self.assertEqual(library.shots('yt:hanumanleap'), SHOTS)
        self.assertEqual(dict((r[0], r[2]) for r in self.files())['yt/ravanlaugh/search.mp4'], 0)

    def test_clean_keeps_what_is_recent_pointed_at_a_favourite_or_kept(self):
        plan, _ = lf.clean_plan()                                                # today: everything is recent
        self.assertEqual([p for p in plan if p[0].startswith('360p')], [])
        later = datetime.datetime.now() + datetime.timedelta(days=90)
        (self.out / 'ramayan-review').mkdir()                                    # his project: cleaned up, but its timeline names the piece
        (self.out / 'ramayan-review' / 'project.json').write_text('{"cleaned": [{"how": "keep_edit"}]}', encoding='utf-8')
        (self.out / 'ramayan-review' / 'timeline.json').write_text(json.dumps(
            {'media': {'a1': {'path': str(self.lib / 'yt/hanumanleap/piece-0.0-6.0.mp4')}}}), encoding='utf-8')
        plan, keeps = lf.clean_plan(later)
        self.assertNotIn('yt/hanumanleap/piece-0.0-6.0.mp4', {p[1] for p in plan})      # a project points at it
        self.assertIn(('a project still points at it', 'yt/hanumanleap/piece-0.0-6.0.mp4'), keeps)
        self.assertEqual({p[1] for p in plan}, {'yt/hanumanleap/search.mp4', 'yt/ravanlaugh/search.mp4'})
        assets.remember('yt:ravanlaugh', used=[{'project': 'a-video', 'item': 'P1', 'date': '2026-12-01'},
                                                {'project': 'b-video', 'item': 'P2', 'date': '2026-12-02'}])
        plan, keeps = lf.clean_plan(later)                                       # used in 2 videos: a favourite
        self.assertEqual({p[1] for p in plan}, {'yt/hanumanleap/search.mp4'})
        self.assertIn(('used in 2 or more videos (a favourite)', 'yt/ravanlaugh/search.mp4'), keeps)
        self.say(lf.keep, 'hanumanleap')
        plan, keeps = lf.clean_plan(later)
        self.assertEqual(plan, [])
        self.assertIn(('kept by you (library --keep)', 'yt/hanumanleap/search.mp4'), keeps)
        self.say(lf.keep, 'yt:hanumanleap', False)
        self.assertEqual({p[1] for p in lf.clean_plan(later)[0]}, {'yt/hanumanleap/search.mp4'})

    def test_a_final_edit_keeps_its_source(self):
        later = datetime.datetime.now() + datetime.timedelta(days=90)
        assets.remember('yt:ravanlaugh', used=[{'project': 'a-video', 'item': 'P1', 'date': '2026-12-01', 'status': 'in_final'}])
        self.assertNotIn('yt/ravanlaugh/search.mp4', {p[1] for p in lf.clean_plan(later)[0]})

    def test_keep_finds_a_source_by_its_title_and_says_when_it_cannot(self):
        _, text = self.say(lf.keep, 'ravan laughs')
        self.assertIn('yt:ravanlaugh', text)
        _, text = self.say(lf.keep, 'nothing like this')
        self.assertIn('no source', text)

    def test_the_command_line_flags_work(self):
        with mock.patch('sys.argv', ['library', '--check']):
            _, text = self.say(library.main)
        self.assertIn('checked', text)
        with mock.patch('sys.argv', ['library', '--clean']):
            _, text = self.say(library.main)
        self.assertIn('nothing is deleted without --yes', text)

    def test_cleanup_after_export_keeps_records_and_the_file_list_marks_what_went(self):
        self.say(lf.check)
        shutil.rmtree(self.lib / 'yt/ravanlaugh')
        lf.mark_missing()
        self.assertEqual(dict((r[0], r[2]) for r in self.files())['yt/ravanlaugh/search.mp4'], 0)
        self.assertIsNotNone(assets.asset('yt:ravanlaugh'))

    def test_past_the_size_limit_broll_says_so_in_one_line_and_deletes_nothing(self):
        from editkaro import broll
        with mock.patch.object(broll, 'settings', lambda: {'asset_cache_gb': 0.0000001}):
            _, text = self.say(broll.library_size_note)
        self.assertIn('python run.py library --clean', text)
        self.assertTrue((self.lib / 'yt/hanumanleap/search.mp4').exists())

    def test_a_database_of_phase_1_gets_the_new_columns(self):
        con = sqlite3.connect(':memory:')
        con.executescript(library.TABLES.replace("gone_checked TEXT,", "").replace(
            "kept INTEGER NOT NULL DEFAULT 0,", ""))
        library._schema(con)
        cols = {r[1] for r in con.execute('PRAGMA table_info(sources)')}
        self.assertIn('kept', cols)
        self.assertIn('gone_checked', cols)
        con.close()


if __name__ == '__main__':
    unittest.main()
