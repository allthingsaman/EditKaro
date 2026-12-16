"""010, the B-roll library that remembers. A made-up library in a temporary folder (Ramayan sources: Hanuman's leap,
Sita in the Ashok Vatika, Ravan's laugh); no internet, no real download.

Phase 1: the database (library.db): the move from index.json, the maps and frames.json; the same answers as before;
nothing forgotten when files go; a site's terms the one way out; backups; the way back (--to-json)."""
import json
import shutil
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from editkaro import assets, cleanup, library, research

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
        self.assertEqual(research.library_for(['Hanuman']), [])                 # (phase 1: as before, until it can
        (self.lib / 'yt/hanumanleap').mkdir(parents=True)                        # be fetched again)
        self.assertEqual(research.library_for(['Hanuman']), ['yt:hanumanleap'])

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


if __name__ == '__main__':
    unittest.main()
