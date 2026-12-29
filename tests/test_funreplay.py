"""EK-045 phase 3: what viewers of other gaming videos watch again: a made-up curve against what a made-up editor put in, how exact that is, when the editor of
a video is told and when not, who wrote a comment is never kept, and a site that refuses. Made-up videos; no internet, no model, never his own library.

    python run.py test
"""
import argparse
import contextlib
import datetime
import io
import json
import random
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import assets, fun, funfetch, funlearn, funlook, funnow, funreplay as fr, library, youtube  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402


def day(n):
    return (datetime.date.today() - datetime.timedelta(days=n)).isoformat()


def curve(peaks=(), n=100, seed=1):
    """100 points as such a curve looks: high at the start, falling, a little uneven, with a peak at these points."""
    r = random.Random(seed)
    v = [max(0.02, 1.0 * 0.6 ** k + 0.2 - 0.001 * k + r.uniform(-0.03, 0.03)) for k in range(n)]
    for p in peaks:
        for k, x in ((p - 1, 0.25), (p, 0.6), (p + 1, 0.25)):
            v[k] += x
    top = max(v)
    return [x / top for x in v]


def row(vid, peaks=(), seconds=600.0, uploaded=100, asked=0, views=900_000, **more):
    return {'video': vid, 'state': 'curve', 'asked': day(asked), 'uploaded': day(uploaded), 'seconds': seconds, 'views': views, 'curve': curve(peaks, seed=sum(map(ord, vid))), 'named': {}, **more}


def listed(vid, things, channel='Nal Neel Gaming'):
    """things: [(second, kind of thing, kind of moment)]"""
    return {'video': vid, 'channel': channel, 'seconds': 600.0, 'items': [{'at': float(t), 'kind': k, 'moment': m, 'what': 'x', 'sure': 1} for t, k, m in things]}


def lanka(videos=12, fails=3, on_peak=True, all_on_peaks=False):
    """(rows, lists): videos where the falls of Kumbhakarna are watched again (or are not), beside other things everywhere."""
    rows, seen, r = {}, {}, random.Random(7)
    for k in range(videos):
        v = f'setu{k:07d}'
        spots = r.sample(range(8, 92, 7), 9)
        peaks = spots if all_on_peaks else spots[:fails]
        rows[v] = row(v, peaks if on_peak else ())
        seen[v] = listed(v, [(6 * p + 1, 'meme_sound', 'fail') for p in spots[:fails]] + [(6 * p + 1, 'sticker', 'shock') for p in spots[fails:]])
    return rows, seen


class TheComments(unittest.TestCase):
    def test_how_many_never_who(self):
        said = [{'author_id': 'UCvibhishan', 'author': '@vibhishan', 'text': '4:12 gada ghuma di 😂'}, {'author_id': 'UCvibhishan', 'author': '@vibhishan', 'text': 'phir se 4:12'},
                {'author_id': 'UCmandodari', 'author': '@mandodari', 'text': 'bhai 4:12 aur 1:02:03'}, {'author_id': 'UCnal', 'author': '@nal', 'text': '0:00 setu 1:00 pul 2:00 paani 3:00 lanka 4:12 yudh 5:00 ghar'},
                {'author_id': 'UCneel', 'author': '@neel', 'author_is_uploader': True, 'text': '4:12 dekho'}, {'author_id': 'UCx', 'text': 'score 21:7, ratio 16:9, 9:75'}]
        self.assertEqual(fr.named(said), {252: 2, 3723: 1})
        got = json.dumps(fr.read({'id': 'setu0000001', 'upload_date': '20261101', 'duration': 600, 'view_count': 5, 'heatmap': [{'value': x} for x in curve()], 'comments': said}))
        for x in ('vibhishan', 'mandodari', 'gada', 'yudh', 'UC'):
            self.assertNotIn(x, got)

    def test_a_video_without_a_curve(self):
        for heat in (None, [], [{'value': 0.0}] * 100, [{'value': 1.0}] * 7):
            r = fr.read({'id': 'setu0000001', 'upload_date': '20261228', 'duration': 600, 'heatmap': heat})
            self.assertEqual((r['state'], r['curve'], r['uploaded'], r['named']), ('none', None, '2026-12-28', {}))


class TheNumbers(unittest.TestCase):
    def test_the_usual_fall_at_the_start_says_nothing(self):
        line = fr.against(curve(), 600)
        self.assertEqual(len(line), 600)
        self.assertTrue(np.isnan(line[:24]).all() and np.isnan(line[-24:]).all())
        self.assertAlmostEqual(float(np.nanmean(line)), 50.0, places=1)      # (any second against all others: 50)
        self.assertLess(abs(float(np.nanmean(line[24:90])) - 50), 15)       # (the falling beginning is not a favourite place)

    def test_a_peak_is_found_a_few_seconds_early_or_late(self):
        line = fr.against(curve([50]), 600)                   # (point 50 = 5:00 to 5:06)
        for t in (296, 300, 304):
            self.assertGreater(line[t], 95, t)
        self.assertLess(line[330], 75)

    def test_a_long_video_is_left_out(self):
        self.assertTrue(fr.fits({'curve': curve(), 'seconds': 1490}))
        self.assertFalse(fr.fits({'curve': curve(), 'seconds': 1600}))
        self.assertFalse(fr.fits({'curve': None, 'seconds': 600}))

    def test_twenty_memes_at_one_second_are_one_place(self):
        have, seen = {'v': row('v', [50])}, {'v': listed('v', [(301, 'meme_sound', 'fail')] * 20 + [(302, 'look', 'fail')])}
        g = fr.table(have, seen)['moment']['fail']
        self.assertEqual((g['places'], g['videos'], g['verdict']), (1, 1, 'few'))
        self.assertGreater(g['error'], 25)

    def test_one_video_full_of_hits_is_not_a_proof(self):
        lines_ = {v: fr.against(curve(seed=k), 600) for k, v in enumerate('abcdefghijkl')}
        some = [{'video': 'a', 'at': 6 * p, 'point': p, 'n': 95.0} for p in range(10, 60)] + [{'video': v, 'at': 300, 'point': 50, 'n': 50.0} for v in 'bcdefghijkl']
        g = fr.group(some, lines_)
        self.assertEqual((g['places'], g['videos']), (61, 12))
        self.assertGreater(g['n'], 80)
        self.assertGreater(g['error'], 20)                    # (without that video the number is 50)
        self.assertNotEqual(fr.verdict(g, {'n': 50, 'error': 1}), 'yes')

    def test_clear_only_above_everything_else_that_was_added(self):
        good = fr.table(*lanka())
        self.assertEqual((good['moment']['fail']['verdict'], good['kind']['meme_sound']['verdict'], good['videos']), ('yes', 'yes', 12))
        self.assertGreater(good['moment']['fail']['n'], 90)
        self.assertEqual(good['moment']['shock']['verdict'], 'no')
        every = fr.table(*lanka(all_on_peaks=True))           # (people go back to everything the editor added: then nothing comes first)
        self.assertGreater(every['moment']['fail']['n'] - 50, 3 * every['moment']['fail']['error'])
        self.assertEqual({g['verdict'] for g in every['moment'].values()}, {'all'})
        self.assertNotIn('yes', {g['verdict'] for g in fr.table(*lanka(on_peak=False))['moment'].values()})
        self.assertEqual(fr.table(*lanka(videos=9, fails=4))['moment']['fail']['verdict'], 'few')        # (36 places, but of 9 videos)
        self.assertEqual(fr.table(*lanka(videos=12, fails=2))['moment']['fail']['verdict'], 'few')       # (12 videos, but 24 places)

    def test_the_same_answer_every_time(self):
        self.assertEqual(json.dumps(fr.table(*lanka())), json.dumps(fr.table(*lanka())))


class Work(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        self.lib = self.dir / 'lib'
        for d in (self.lib, self.dir / 'fun', self.dir / 'watch'):
            d.mkdir()
        self.cfg = {}
        for p in (mock.patch.object(assets, 'library', lambda: self.lib), mock.patch.object(assets, 'CACHE', self.dir), mock.patch.object(library, 'settings', lambda: {}), mock.patch.object(fr, 'settings', lambda: self.cfg),
                  mock.patch.object(fun, 'home', lambda: self.dir / 'fun'), mock.patch.object(fun, 'own_sounds', lambda: []), mock.patch.object(funlearn, 'folder', lambda: self.dir / 'watch'), mock.patch.object(assets, 'keys_now', lambda *a: ['k']),
                  mock.patch.object(funlearn, 'ways', lambda *a: [('k', None)]), mock.patch.object(youtube, 'resting', lambda: self.rests), mock.patch.object(funnow, 'settings', lambda: {'fun_now': False})):
            p.start()
            self.addCleanup(p.stop)
        self.rests = False
        save_json(self.dir / 'fun' / 'sources.json', {'watch': ['https://videos.example/nal', 'https://videos.example/neel']})

    def store(self, rows, seen):
        for r in rows.values():
            fr.put(r)
        for v, d in seen.items():
            save_json(self.dir / 'watch' / f'{v}.json', d)


class WhatIsKept(Work):
    def test_the_table_comes_with_the_first_curve(self):
        self.assertEqual(fr.rows(), {})
        with library.connect() as con:
            self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE name = 'replays'").fetchone())
        fr.put(row('setu0000001', named={252: 2}))
        got = fr.rows()['setu0000001']
        self.assertEqual((got['named'], len(got['curve']), got['times']), ({252: 2}, 100, 1))
        fr.put({'video': 'setu0000001', 'state': 'gone'})     # (gone later: what was learned stays)
        got = fr.rows()['setu0000001']
        self.assertEqual((got['state'], len(got['curve']), got['times'], got['named']), ('gone', 100, 2, {252: 2}))

    def test_when_a_video_is_asked_again(self):
        def again(**x):
            return fr.ask_again({**row('v'), 'times': 1, **x})
        self.assertTrue(fr.ask_again(None))
        self.assertFalse(again())
        self.assertTrue(again(uploaded=day(40), asked=day(35)))             # (taken when it was 5 days old: once more)
        self.assertFalse(again(uploaded=day(20), asked=day(15)))
        self.assertFalse(again(uploaded=None))
        self.assertTrue(again(state='none', uploaded=day(20), asked=day(15)))
        self.assertFalse(again(state='none', uploaded=day(20), asked=day(13)))
        self.assertFalse(again(state='none', uploaded=day(20), asked=day(15), views=900))      # (few views: only after two months)
        self.assertTrue(again(state='none', uploaded=day(90), asked=day(61), views=900))
        self.assertFalse(again(state='none', uploaded=day(900), asked=day(300), times=fr.ASKED_MOST))
        self.assertFalse(again(state='gone', asked=day(300)))

    def test_what_youtube_answers(self):
        said = {'stdout': '', 'stderr': '', 'refused': False}
        with mock.patch.object(youtube, 'run', lambda *a, **k: types.SimpleNamespace(**said)):
            said['stdout'] = 'WARNING\n' + json.dumps({'id': 'setu0000001', 'upload_date': '20260101', 'duration': 600, 'view_count': 9, 'heatmap': [{'value': x} for x in curve()], 'comments': []})
            self.assertEqual(fr.fetch('setu0000001')['state'], 'curve')
            said.update(stdout='', stderr='ERROR: Sign in to confirm you are not a bot', refused=True)
            self.assertIsNone(fr.fetch('setu0000002'))
            said.update(stderr='ERROR: timed out', refused=False)
            self.assertIsNone(fr.fetch('setu0000003'))
            said.update(stderr='ERROR: Video unavailable')
            self.assertEqual(fr.fetch('setu0000004')['state'], 'gone')
        self.assertEqual({v: r['state'] for v, r in fr.rows().items()}, {'setu0000001': 'curve', 'setu0000004': 'gone'})


class EveryWeek(Work):
    def go(self, many=None, none=(), refuse_after=99, busy=False):
        """collect() with a made-up site: 'pul...' videos are the popular ones of the channels."""
        self.asked, self.seen = [], []

        def fetch(vid):
            if len(self.asked) >= refuse_after:
                self.rests = True
                return None
            self.asked.append(vid)
            r = row(vid) if vid not in none else {**row(vid), 'state': 'none', 'curve': None}
            fr.put(r)
            return fr.rows()[vid]

        def watch(vid, out, turns=6, say=print):
            self.seen.append(vid)
            save_json(Path(out) / f'{vid}.json', listed(vid, [(100, 'look', 'fail')]))
            return {}
        with mock.patch.object(fr, 'fetch', fetch), mock.patch.object(funlearn, 'watch', watch), mock.patch.object(funlearn, 'ways', lambda *a: [] if busy else [('k', None)]), \
                mock.patch.object(fr, 'popular', lambda link, have: [v for v in (f"pul{link[-3:]}{k:05d}" for k in range(20)) if v not in have]):
            return fr.collect(many, say=lambda s: None)

    def test_first_the_lists_that_are_there_then_a_few_more(self):
        self.store({}, {'setu0000001': listed('setu0000001', [(100, 'look', 'fail')])})
        line = self.go(none=('pulnal00000',))
        self.assertEqual(self.asked[0], 'setu0000001')
        self.assertEqual(len(self.seen), fr.A_WEEK)
        self.assertNotIn('pulnal00000', self.seen)            # (no curve: Gemini is not asked to watch it)
        self.assertEqual(len({v[3:6] for v in self.seen}), 2)
        self.assertIn(f'{fr.A_WEEK} more videos watched', line)
        self.assertFalse(load_json(fr.file_())['left'])
        self.assertFalse(set(self.asked) & set((self.go(), self.asked)[1]))      # (nothing twice)

    def test_the_site_refuses_in_the_middle(self):
        self.store({}, {f'setu{k:07d}': listed(f'setu{k:07d}', [(100, 'look', 'fail')]) for k in range(5)})
        self.assertIn('another day', self.go(refuse_after=3))
        self.assertEqual((len(self.asked), len(fr.rows()), self.seen), (3, 3, []))
        with mock.patch.dict('os.environ', {'EDITKARO_LIBRARY': 'on'}):
            self.assertFalse(fr.due())                        # (not again today)
            save_json(fr.file_(), {**load_json(fr.file_()), 'tried': day(1)})
            self.assertTrue(fr.due())
            self.rests = False
            self.go()
            self.assertEqual(self.asked[:2], ['setu0000003', 'setu0000004'])
            save_json(fr.file_(), {**load_json(fr.file_()), 'tried': day(6)})
            self.assertFalse(fr.due())
            save_json(fr.file_(), {**load_json(fr.file_()), 'tried': day(7)})
            self.assertTrue(fr.due())
            self.cfg = {'fun_replays': False}
            self.assertFalse(fr.due())
        self.cfg = {}
        self.assertFalse(fr.due())                            # (EDITKARO_LIBRARY=off: a test never starts it)

    def test_gemini_has_no_time_and_when_there_is_enough(self):
        self.assertIn('Gemini has no free questions', self.go(busy=True))
        waits = set(self.asked)
        self.assertEqual(self.seen, [])
        self.go()
        self.assertEqual((set(self.seen), self.asked), (waits, []))           # (their curves are there already)
        with mock.patch.object(fr, 'GOAL', 4):
            self.go()
        self.assertEqual((self.asked, self.seen), ([], []))
        self.cfg = {'fun_replays': False}
        self.assertIn('switched off', self.go())

    def test_it_runs_beside_the_weekly_look_or_alone(self):
        started = []
        with mock.patch.object(funlook.subprocess, 'Popen', lambda a, **k: started.append(a[-2:])), mock.patch.dict('os.environ', {'EDITKARO_LIBRARY': 'on'}), mock.patch.object(funlook, 'settings', lambda: {}):
            self.assertTrue(funlook.beside())                 # (the trends are switched off here: only this is due)
            self.assertFalse(funlook.beside())
            save_json(fr.file_(), {'tried': day(8)})
            with mock.patch.object(funnow, 'settings', lambda: {}):
                self.assertTrue(funlook.beside())
                self.assertFalse(funlook.beside())            # (the look's own process does both)
            self.cfg = {'fun_replays': False}
            save_json(funlook.file_(), {})
            self.assertFalse(funlook.beside())
        self.assertEqual(started, [['--replays', '--look'], ['--now', '--look']])

    def test_which_of_a_channels_videos(self):
        now = datetime.datetime.now().timestamp()
        page = [{'id': f'setu{k:07d}', 'duration': d, 'timestamp': None if ago is None else now - ago * 86400, 'view_count': v} for k, (d, ago, v) in enumerate(
            [(600, 60, 200_000), (600, 60, 900_000), (600, 10, 900_000), (2400, 60, 900_000), (60, 60, 900_000), (600, 60, 900), (600, None, 900_000), (600, 60, 500_000)])]
        with mock.patch.object(youtube, 'run', lambda *a, **k: types.SimpleNamespace(stdout='\n'.join(map(json.dumps, page)), stderr='')):
            self.assertEqual(fr.popular('https://videos.example/nal', {'setu0000007': 1}), ['setu0000001', 'setu0000000'])
        with mock.patch.object(youtube, 'run', lambda *a, **k: types.SimpleNamespace(stdout='', stderr='')):
            self.assertIsNone(fr.popular('https://videos.example/nal', {}))


class WhatTheEditorGets(Work):
    def brief(self):
        with mock.patch.object(fun, 'on', lambda *a: True), mock.patch.object(fun, 'entertaining', lambda *a: True):
            return '\n'.join(fun.lines(self.dir, {'duration': 600.0}))

    def test_as_before_letter_by_letter_until_something_is_clear(self):
        before = self.brief()
        self.assertNotIn('go back', before)
        self.store(*lanka(on_peak=False))
        self.assertEqual(self.brief(), before)
        self.store(*lanka())
        self.assertNotEqual(self.brief(), before)
        self.cfg = {'fun_replays': False}
        self.assertEqual(self.brief(), before)

    def test_what_is_clear(self):
        self.store(*lanka())
        text = self.brief()
        marked = [ln.split()[0] for ln in text.splitlines() if ln.endswith(f'{fr.SAY}]')]
        self.assertEqual(marked, ['fail'])
        self.assertIn('a meme sound; the moments marked "viewers go back to this" below. This only says what comes first', text)
        self.assertIn('no number to reach', text)
        for n in ('90', '%', '±'):
            self.assertNotIn(n, next(ln for ln in text.splitlines() if 'WATCH AGAIN' in ln))

    def test_a_broken_list_never_stops_an_edit(self):
        before = self.brief()
        self.store(*lanka())
        save_json(self.dir / 'watch' / 'setu0000001.json', {'items': [{'at': 'x'}]})
        self.assertEqual(self.brief(), before)

    def test_what_he_can_read(self):
        def said(**x):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                fr.command(argparse.Namespace(look=False, many=None, **x))
            return out.getvalue()
        self.assertIn('no curve fetched yet', said())
        self.store(*lanka(on_peak=False))
        self.assertIn('nothing is clear enough yet: the editor of your videos sees nothing of this', said())
        self.store(*lanka())
        text = said()
        self.assertIn('clear so far: fail, a meme sound', text)
        self.assertRegex(text, r'fail +\d\d ± \d +36 places in 12 videos +viewers go back to this: the editor sees it')
        self.assertIn('12 gaming videos of other people can be read so far', text)

    def test_the_kinds_are_the_ones_that_are_written_down(self):
        self.assertEqual(set(fr.KINDS), set(funlearn.KINDS))


if __name__ == '__main__':
    unittest.main()
