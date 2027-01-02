"""EK-041: the memes, sounds and music in the library: the old list brought in once, which video used what, the order things are offered in,
the way back. Made-up things in a folder of the test; the owner's own library is never opened.

    python run.py test
"""
import contextlib
import io
import shutil
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funlearn, funlib, library  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_fun import Work  # noqa: E402


def thing(name, folder, **more):
    f = Path(folder) / f'{name}.mp4'
    f.touch()
    return {'id': name, 'name': name, 'what': f'{name} says a line', 'feeling': 'fail', 'kind': 'full', 's': 2.0, 'path': str(f), 'source': 'a test', **more}


class TheMove(Work):
    def old_list(self, *rows):
        save_json(self.dir / 'fun' / 'shelf.json', {'v': 1, 'rows': list(rows)})

    def test_the_old_list_comes_in_once_with_a_copy(self):
        (self.dir / 'fun').mkdir()
        self.old_list(thing('jatayu', self.dir), thing('surpanakha', self.dir, gone=True))
        self.assertEqual([r['id'] for r in fun.shelf()], ['jatayu'])
        self.assertEqual(len(fun.shelf(everything=True)), 2)
        self.assertFalse((self.dir / 'fun' / 'shelf.json').exists())
        self.assertEqual(len(load_json(self.dir / 'fun' / 'shelf-before-041.json')['rows']), 2)
        fun.save(thing('kevat', self.dir))
        self.assertEqual([r['id'] for r in fun.shelf()], ['jatayu', 'kevat'])

    def test_the_way_back_and_in_again(self):
        fun.save(thing('jatayu', self.dir, words='ruko'))
        self.assertEqual(funlib.undo_move(), 1)
        self.assertTrue(funlib.in_json())
        fun.save(thing('kevat', self.dir))                     # (used as a file now)
        self.assertEqual([r['id'] for r in fun.shelf()], ['jatayu', 'kevat'])
        self.assertIsNone(funlib.undo_move())
        self.assertEqual(funlib.redo_move(), 2)
        self.assertEqual({r['id']: r.get('words') for r in fun.shelf()}, {'jatayu': 'ruko', 'kevat': None})

    def test_a_test_never_opens_his_own_shelf(self):
        with mock.patch.object(fun, 'home', lambda: funlib.CACHE / 'fun'), mock.patch.dict('os.environ', {'EDITKARO_LIBRARY': 'off'}):
            self.assertEqual(funlib.rows(), [])
            self.assertRaises(library.NotInTests, funlib.put, thing('x', self.dir))


class WhatIsOffered(Work):
    def setUp(self):
        super().setUp()
        for n in ('angad', 'bali', 'chandra', 'dhanush'):
            fun.save(thing(n, self.dir))

    def ids(self, project=None):
        return [r['id'] for r in funlib.in_order(fun.shelf(), project)]

    def test_used_in_the_last_videos_comes_later(self):
        funlib.used('video-1', [{'id': 'U1', 'item': 'angad', 'why': 'he fell'}, {'id': 'U2', 'kind': 'black'}], {'U1': 12.5})
        self.assertEqual(self.ids(), ['bali', 'chandra', 'dhanush', 'angad'])
        self.assertEqual(self.ids('video-1'), ['angad', 'bali', 'chandra', 'dhanush'])     # (its own use doesn't count against it)
        self.assertEqual([(u['thing'], u['t']) for u in funlib.uses('video-1')], [('angad', 12.5)])
        funlib.used('video-1', [{'id': 'U1', 'item': 'bali'}])                              # built again with another one
        self.assertEqual(funlib.lately(), {'bali': 'video-1'})

    def test_only_the_last_three_videos(self):
        for k, n in enumerate(('angad', 'bali', 'chandra', 'dhanush'), 1):
            with mock.patch.object(funlib.datetime, 'datetime', mock.Mock(now=lambda k=k: datetime(2026, 1, k))):
                funlib.used(f'video-{k}', [{'id': 'U1', 'item': n}])
        self.assertEqual(sorted(funlib.lately()), ['bali', 'chandra', 'dhanush'])

    def three_versions(self):
        out = self.dir / 'output'
        for k, n in enumerate(('angad', 'bali', 'chandra'), 1):
            with mock.patch.object(funlib.datetime, 'datetime', mock.Mock(now=lambda k=k: datetime(2027, 1, k))):
                funlib.used(f'lanka-10min-{k}', [{'id': 'U1', 'item': n}])
            (out / f'lanka-10min-{k}').mkdir(parents=True)
        q = mock.patch.object(funlib, 'OUTPUT', out)
        q.start()
        self.addCleanup(q.stop)
        return out

    def test_a_version_that_was_thrown_away_is_no_video(self):
        """EK-055: what three deleted versions of one video had used was held back from the next one, and nobody had ever seen it."""
        out = self.three_versions()
        self.assertEqual(sorted(funlib.lately()), ['angad', 'bali', 'chandra'])
        (out / 'lanka-10min-2').rmdir()
        self.assertEqual(sorted(funlib.lately()), ['angad', 'chandra'])
        self.assertEqual(self.ids()[0], 'bali')
        self.assertEqual(len(funlib.uses()), 3)                                             # (nothing is forgotten)
        kept = out.parent / 'finished-videos' / 'january'                                   # (its finished video is kept elsewhere: somebody saw it)
        kept.mkdir(parents=True)
        (kept / 'lanka-10min-23.mp4').touch()
        self.assertNotIn('bali', funlib.lately())
        (kept / 'post.json').write_text('{"project": "lanka-10min-2"}')
        self.assertIn('bali', funlib.lately())
        shutil.rmtree(out)                                                                  # (the drive is away: nothing can be said)
        self.assertEqual(sorted(funlib.lately()), ['angad', 'bali', 'chandra'])

    def test_a_version_he_calls_thrown_away(self):
        self.three_versions()
        funlib.taken_out('lanka-10min-3', [{'id': 'U2', 'item': 'dhanush', 'why': 'x'}])
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['fun', '--forget-version', 'lanka-10min-3']), contextlib.redirect_stdout(out):
            fun.main()
            fun.main()
        self.assertIn('1 memes, sounds and pieces of music are free again', out.getvalue())
        self.assertIn('counts for nothing already', out.getvalue())
        self.assertEqual(sorted(funlib.lately()), ['angad', 'bali'])
        told = '\n'.join(funlib.report(project='lanka-10min-3'))
        self.assertIn('thrown away', told)
        self.assertIn('you took it out', told)
        funlib.used('lanka-10min-3', [{'id': 'U1', 'item': 'chandra'}])                     # (built again)
        self.assertIn('chandra', funlib.lately())

    def test_out_of_fashion_is_last_and_stays(self):
        self.assertEqual(funlib.mark(['angad'], state='fading'), 1)
        self.assertEqual(self.ids()[-1], 'angad')
        self.assertEqual(funlib.mark(['angad'], state='', seen='2026-12-01'), 2)
        self.assertEqual(self.ids()[0], 'angad')

    def test_taken_out_of_two_videos_comes_later(self):
        for v in ('v1', 'v2'):
            funlib.taken_out(v, [{'id': 'U1', 'item': 'angad', 'why': 'x'}])
        self.assertEqual(self.ids()[-1], 'angad')
        self.assertIn('you took it out', '\n'.join(funlib.report(project='v1')))

    def test_words_and_moments_are_found(self):
        fun.save(thing('vanar', self.dir, words='bhaago bhaago', moments=['chase']))
        self.assertEqual(fun.find('bhaago')[0]['id'], 'vanar')
        self.assertEqual(fun.find('chase')[0]['id'], 'vanar')
        self.assertIn('5 clips', funlib.report()[0])
        self.assertIn('from: a test', '\n'.join(funlib.report('chase')))
        page = funlib.page(self.dir / 'page.html').read_text(encoding='utf-8')
        self.assertIn('bhaago bhaago', page)


class WhatGeminiSaw(unittest.TestCase):
    def test_only_what_can_be_true_stays(self):
        got = funlearn.tidy({'items': [{'t': '1:05', 'kind': 'music', 'moment': 'chase', 'sure': 0.9, 'what': 'a'}, {'t': '0:07', 'kind': 'card', 'moment': 'nothing I know', 'sure': 1, 'what': 'b'},
                                       {'t': '9:00', 'kind': 'music', 'moment': 'win', 'sure': 1, 'what': 'after the end'}, {'t': '0:10', 'kind': 'dance', 'moment': 'win', 'sure': 1, 'what': 'c'},
                                       {'t': '0:20', 'kind': 'look', 'moment': 'win', 'sure': 0.2, 'what': 'd'}]}, 120.0)
        self.assertEqual([(i['at'], i['moment']) for i in got], [(7.0, 'other'), (65.0, 'chase')])

    def test_the_table_counts_videos(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for v, n in (('one', 2), ('two', 1)):
                save_json(Path(d) / f'{v}.json', {'video': v, 'items': [{'at': k, 'kind': 'meme_full', 'words': 'Bhaag Jatayu!', 'moment': 'chase', 'what': 'x'} for k in range(n)]
                                                  + [{'at': 9, 'kind': 'look', 'name': 'grey', 'moment': 'fail', 'what': 'y'}]})
            by, wanted = funlearn.table(d)
        self.assertEqual((len(by['chase']), len(wanted), wanted[0]['videos']), (3, 1, ['one', 'one', 'two']))


if __name__ == '__main__':
    unittest.main()
