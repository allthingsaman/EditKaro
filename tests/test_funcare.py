"""EK-054, second part: the shelves of film lines are looked after while no video is edited: doubles step back, what the pictures show is written down, a poor clip gets a
clearer copy, thin shelves get new lines, and all of it can go back. Made-up Ramayan lines; no internet, no model, never his own library.

    python run.py test
"""
import contextlib
import io
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import funcare as c, funfetch, funfill, funlib, funsame, funshelves as sh, funstart as fs  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_funshelves import Shelves  # noqa: E402


PLAYED = c.played                # (every test has it switched off: whoever runs them may be playing)


def quiet(*a):
    pass


class Care(Shelves):
    def setUp(self):
        super().setUp()
        (self.dir / 'tmp').mkdir()
        for q in (mock.patch.object(c, 'settings', lambda: self.cfg), mock.patch.object(c, 'OUTPUT', self.dir / 'output'), mock.patch.object(tempfile, 'gettempdir', lambda: str(self.dir / 'tmp')), mock.patch.object(c, 'played', lambda: False),
                  mock.patch.object(sh, 'LINES_FILE', self.dir / 'none.json')):
            q.start()
            self.addCleanup(q.stop)
        save_json(self.dir / 'none.json', {'things': []})

    def get(self, i):
        return next(r for r in funlib.rows() if r['id'] == i)


class When(Care):
    def test_never_while_somebody_edits(self):
        self.assertFalse(c.busy())
        clock = self.dir / 'tmp' / 'editkaro-clock-x1'
        clock.write_text('')
        self.assertTrue(c.busy())                                                                    # a command of an edit runs right now
        with mock.patch.dict(os.environ, {'EDITKARO_CLOCK': str(clock)}):
            self.assertFalse(c.busy())                                                               # ... its own
        self.assertIn('is being edited', c.care(quiet))
        self.assertIsNone(c.state().get('day'))
        os.utime(clock, (time.time() - 7 * 3600,) * 2)                                                # left behind by a window that was closed
        self.assertFalse(c.busy())
        (self.p / 'timing.jsonl').write_text('{}')
        self.assertTrue(c.busy())                                                                    # a command ended a moment ago
        os.utime(self.p / 'timing.jsonl', (time.time() - 3600,) * 2)
        self.assertFalse(c.busy())

    def test_it_waits_while_a_game_is_played(self):
        from editkaro import card
        game, rests, steps = iter([True, True, False]), [], []
        with mock.patch.object(c, 'played', lambda: next(game)), mock.patch.object(c.time, 'sleep', rests.append), mock.patch.object(funfill, 'running', lambda: False):
            self.assertTrue(c.quiet())
        self.assertEqual(rests, [60, 60])
        with mock.patch.object(c, 'played', lambda: bool(steps)), mock.patch.object(c, 'quiet', lambda: True), mock.patch.object(c, 'room', lambda: False), mock.patch.object(c, 'look', lambda *a: (0, {})), \
                mock.patch.object(c, 'doubles', lambda *a, stop: steps.append(stop()) or steps.append(stop()) or 0):
            c.care(quiet, waiting=True)
            self.assertEqual(steps, [False, True])                                                    # a game begins while it works: it stops there
            steps.clear()
            c.care(quiet)
            self.assertEqual(steps, [False, False])                                                   # asked for by hand: it works all the same
        for now, want in (({'used_mb': 1800, 'total_mb': 4096, 'busy': 98}, True), ({'used_mb': 1800, 'total_mb': 4096, 'busy': 3}, False), (None, False)):
            with mock.patch.object(card, 'state', lambda: now), mock.patch.object(c.time, 'sleep', lambda s: None):
                self.assertEqual(PLAYED(), want)

    def test_once_a_week_and_only_when_it_is_wanted(self):
        with mock.patch.object(funfill, 'allowed', lambda: True):
            self.assertTrue(c.due())
            c.note(day=time.strftime('%Y-%m-%d'))
            self.assertFalse(c.due())
            c.note(day='2020-01-01')
            self.assertTrue(c.due())
            self.cfg['shelf_care'] = False
            self.assertFalse(c.due())

    def test_beside_a_stream_only_the_very_first_filling(self):
        started = []
        with mock.patch.object(sh, 'due', lambda: True), mock.patch.object(funfill, 'start_process', lambda *a: started.append(a)):
            self.assertTrue(sh.beside())
            self.assertFalse(sh.beside())
            self.cfg['shelf_care'] = False
            self.assertTrue(sh.beside())
        self.assertEqual(len(started), 2)

    def test_it_begins_with_a_session_and_after_a_finished_video(self):
        from editkaro import autopilot, final, funlook, morevideos, viewers, watchpage
        started = []
        with contextlib.ExitStack() as st:
            for q in (mock.patch.object(c, 'beside', lambda: started.append('care')), mock.patch.object(c, 'tell', lambda: 'the shelves of film lines were looked after: 2 new film lines'), mock.patch.object(final, 'waiting', lambda: []), mock.patch.object(final, 'look', lambda *a, **k: []),
                      mock.patch.object(funlook, 'beside', lambda: None), mock.patch.object(viewers, 'news', lambda: []), mock.patch.object(watchpage, 'reminder', lambda: []), mock.patch.object(watchpage, 'awake', lambda: None), mock.patch.object(watchpage, 'wanted', lambda: False),
                      mock.patch.object(morevideos, 'to_do', lambda p: []), mock.patch.object(autopilot, 'report', lambda p: ['the message']), mock.patch.object(autopilot, 'project_dir', lambda n: self.p)):
                st.enter_context(q)
            out = []
            for m, args in ((final, ['--look']), (autopilot, ['setu', '--report'])):
                with mock.patch.object(sys, 'argv', ['x', *args]), contextlib.redirect_stdout(io.StringIO()) as said:
                    m.main()
                out.append(said.getvalue())
        self.assertEqual(started, ['care', 'care'])
        self.assertIn('2 new film lines', out[0])
        self.assertFalse(c.beside())                                                                 # (a test never starts it)

    def test_the_program_of_its_own_waits_and_has_no_clock_of_an_edit(self):
        started = []
        with mock.patch.dict(os.environ, {'EDITKARO_LIBRARY': 'on', 'EDITKARO_CLOCK': 'x'}), mock.patch.object(c, 'due', lambda: True), mock.patch.object(c.subprocess, 'Popen', lambda a, **k: started.append((a[-3:], k['env']))):
            self.assertTrue(c.beside())
        self.assertEqual(started[0][0], ['--shelf', '--care', '--waiting'])
        self.assertNotIn('EDITKARO_CLOCK', started[0][1])

    def test_it_stops_when_somebody_begins_to_edit(self):
        steps = []
        with mock.patch.object(c, 'busy', lambda: len(steps) > 1), mock.patch.object(c, 'doubles', lambda *a, **k: steps.append('doubles') or 0), mock.patch.object(c, 'room', lambda: True), \
                mock.patch.object(c, 'look', lambda m, s, stop: steps.append(f'look {stop()}') or (0, {})), mock.patch.object(c, 'copies', lambda m, s, stop: steps.append(f'copies {stop()}') or 0), mock.patch.object(c, 'new_lines', lambda *a: {}):
            c.care(quiet)
        self.assertEqual(steps, ['doubles', 'look False', 'copies True'])


class Doubles(Care):
    def setUp(self):
        super().setUp()
        self.line('fire-2', 'apna hi ghar jal gaya', ['planfails'], 'them', 'their own house is burning', h=1080, w=1920, popular=10)
        self.line('fire-3', 'apna hi ghar jal gaya re', ['planfails'], 'them', 'said by somebody else', h=1080, w=1920)
        funlib.put({**self.get('fire'), 'h': 360, 'w': 640, 'popular': 90})

    def go(self, **k):
        same = {frozenset(('fire', 'fire-2')): 0.9}
        with mock.patch.object(funsame, 'same_scene', lambda a, b: same.get(frozenset((a['id'], b['id'])), 0.0)):
            return c.doubles(quiet, **k)

    def test_the_clear_one_stays_and_another_scene_is_another_clip(self):
        self.assertEqual(self.go(dry=True), 1)
        self.assertNotIn('instead', self.get('fire'))
        self.assertEqual(self.go(), 1)
        self.assertEqual({r['id'] for r in sh.shelf('planfails')}, {'fire-2', 'fire-3'})
        with mock.patch.object(funsame, 'same_scene', side_effect=AssertionError('a pair is looked at once')):
            self.assertEqual(c.doubles(quiet), 0)
        self.assertEqual(c.undo(quiet), 1)
        self.assertIn('fire', {r['id'] for r in sh.shelf('planfails')})

    def test_which_one_is_better(self):
        a, b = {'id': 'a', 'h': 720, 'popular': 50, 's': 3}, {'id': 'b', 'h': 720, 'popular': 90, 's': 3}
        self.assertEqual(c.better(a, b)[0]['id'], 'b')
        self.assertEqual(c.better(a, b, {'a'})[0]['id'], 'a')                                         # he took it
        self.assertEqual(c.better(a, {**b, 'tags': ['sign']})[0]['id'], 'a')
        self.assertEqual(c.better({**a, 'weak': 'an ear'}, {**b, 'h': 360}, {'a'})[0]['id'], 'b')


class TheLook(Care):
    def test_what_the_picture_shows_and_where_it_ends(self):
        said = {1: {'n': 1, 'right': True, 'shows': 'Ravan laughs', 'poor': False, 'card': 2.0, 'child': False}, 2: {'n': 2, 'right': True, 'shows': 'only an ear', 'poor': True, 'card': -1, 'child': False},
                3: {'n': 3, 'right': False, 'shows': 'a horse', 'poor': False, 'card': 0.2, 'child': True}}
        for i in ('depth', 'fire', 'leap'):
            funlib.put({**self.get(i), 's': 4.0, **({'in': 1.0, 'out': 5.0} if i == 'depth' else {})})
        order = [r['id'] for r in sh.usable()]
        said = {order.index(i) + 1: {**x, 'n': order.index(i) + 1} for i, x in zip(('depth', 'fire', 'leap'), said.values())}
        asked = []
        with mock.patch.object(funfill, 'asked', lambda files, lines, say, turn, spans: asked.append((len(files), spans)) or said), mock.patch.object(funfill, 'card_from', lambda f, guess, end, start: guess):
            n, check = c.look(10, quiet)
            self.assertEqual(c.look(10, quiet)[0], 0)                                                 # each is looked at once
        self.assertEqual((n, sorted(check)), (3, ['leap']))
        self.assertIn((1.0, 5.0), asked[0][1])
        r = self.get('depth')
        self.assertEqual((r['in'], r['out'], r['s'], r['shows']), (1.0, 3.0, 2.0, 'Ravan laughs'))    # the card at 2 s of the clip: it ends before it
        self.assertEqual((self.get('fire')['weak'], self.get('leap')['s']), ('only an ear', 4.0))
        self.assertIn('the picture shows little: only an ear', sh.line_of(self.get('fire')))
        c.undo(quiet)
        self.assertEqual((self.get('depth')['out'], self.get('depth')['s'], self.get('fire').get('weak')), (5.0, 4.0, None))

    def test_a_poor_picture_comes_later(self):
        self.line('ash', 'sab raakh ho gaya', ['planfails'], 'it', 'all is ashes')
        self.assertEqual([r['id'] for r in sh.shelf('planfails')], ['ash', 'fire'])
        funlib.put({**self.get('ash'), 'weak': 'a wall'})
        self.assertEqual([r['id'] for r in sh.shelf('planfails')], ['fire', 'ash'])

    def test_the_seconds_of_an_answer(self):
        span = funfill.span_of
        self.assertEqual(span({'start': 0, 'end': 6.0, 'card': 2.5}, 6.4), (0.0, 2.5))
        self.assertIsNone(span({'start': 0, 'end': 4.0, 'card': -1}, 4.1))
        self.assertEqual(span({'start': 1.0, 'end': 3.0}, 4.0), (1.0, 3.0))                            # an answer of before
        self.assertEqual(span({'start': 3.0, 'end': 1.0, 'card': 1.5}, 4.0), (0.0, 1.5))               # (no good seconds: all of it, without the card)
        self.assertEqual(funfill.seen_of({'shows': ' an  ear ', 'poor': True}), {'shows': 'an ear', 'weak': 'an ear'})
        self.assertEqual(funfill.seen_of({}), {})

    def test_an_end_card_only_when_code_sees_one(self):
        import numpy as np
        rng = np.random.default_rng(3)
        scene = rng.integers(0, 255, (40, 54, 96, 3)).astype(np.uint8)                                # somebody moves all the time
        black, card = np.zeros((15, 54, 96, 3), np.uint8), np.full((15, 54, 96, 3), 250, np.uint8)
        for end, want in ((black, 4.0), (card, 4.1), (scene[:15], None)):
            film = np.concatenate([scene, end])
            with mock.patch('editkaro.fun._pictures', lambda f, a, s, w, h, fps: film[round(a * 10):round((a + s) * 10)]):
                got = funfill.card_from('f', 4.0, 5.5)
                if want is None:
                    self.assertIsNone(got)
                    self.assertIsNone(funfill.span_of({'start': 0, 'end': 5.5, 'card': 4}, 5.5, 'f'))
                else:
                    self.assertAlmostEqual(got, want, delta=0.11)

    def test_what_gemini_is_asked(self):
        got = []
        with mock.patch('editkaro.assets.keys_now', lambda n: ['k']), mock.patch('editkaro.funlearn.ways', lambda *a: [('k', 'm')]), mock.patch.object(funfetch, 'reel', lambda *a, **k: None), mock.patch('editkaro.gemini.upload', lambda *a, **k: {}), \
                mock.patch('editkaro.gemini.ask', lambda up, text, schema, **k: got.append((text, schema)) or {'items': [{'n': 1, 'right': True}]}):
            self.assertEqual(funfill.asked(['f'], ['the leap']), {1: {'n': 1, 'right': True}})
            self.cfg['shelf_care'] = False
            funfill.asked(['f'], ['the leap'])
        self.assertIn('"poor"', got[0][0])
        self.assertIn('card', got[0][1]['properties']['items']['items']['required'])
        self.assertNotIn('"poor"', got[1][0])                                                         # switched off: the question of before
        self.assertIn('younger than 18 is seen in it.\nWhat he looks for:\n1: the leap', got[1][0])

    def test_claudes_own_look_can_say_it_too(self):
        f = self.dir / 'wait.mp4'
        f.write_bytes(b'x')
        sh.keep_lines([{'id': 'line-ear', 'kind': 'meme', 'name': 'E', 'words': 'kaan mein bol', 'what': 'w', 'kinds': ['lie'], 'about': 'us', 'says': 'whisper it', 'search': ['q'], 'feeling': 'funny', 'moments': []}])
        funfill.note(begun='2027-01-01', things={'line-ear': {'is': 'look', 'file': str(f), 'url': 'u', 'title': 't', 'why': 'w', 'facts': {'s': 3.0}}})
        (funfetch.home()).mkdir(parents=True, exist_ok=True)
        save_json(funfetch.home() / 'first-look.json', ['line-ear'])
        put = []
        with mock.patch.object(funfill, 'put', lambda t, h, f, cut, facts: put.append((t['id'], t.get('weak'), cut)) or t['id']):
            self.assertIn('--weak 5', '\n'.join(funfill.status()))
            self.assertEqual(funfill.answers(None, None, quiet, '1=0.5-2, leap'), 1)
        self.assertEqual(put, [('line-ear', 'the picture shows little', (0.5, 2.0))])
        self.assertTrue(self.get('leap')['weak'])


class ClearerCopies(Care):
    def setUp(self):
        super().setUp()
        funlib.put({**self.get('fire'), 'h': 360, 'w': 480, 'popular': 77, 'strict': 'somebody'})
        funlib.put({**self.get('leap'), 'h': 720, 'w': 1280, 'weak': 'only a back'})
        funlib.put({**self.get('depth'), 'h': 720, 'w': 1280})

    def go(self, shows=1.0, fills=1.0, size=(1280, 720), sign=False, answers=None):
        """One round with a made-up internet: one result for each search, heard as its words."""
        f = self.dir / 'new.mp4'

        def fetch(thing, hit):
            f.write_bytes(b'x')
            return f

        def put(thing, hit, file, cut, facts):
            self.line(thing['id'], thing['words'], thing['kinds'], thing['about'], thing['says'], w=size[0], h=size[1], start=thing['id'], popular=40, **({'weak': thing['weak']} if thing.get('weak') else {}))
            return thing['id']
        with contextlib.ExitStack() as st:
            for q in (mock.patch.object(funfill, 'search', lambda t, w: [{'url': f"u-{t['id']}", 'title': t['words'] + ' meme template', 's': 4.0, 'views': 5, 'way': 'youtube'}]), mock.patch.object(funfill, 'fetch', fetch), mock.patch.object(funfill, 'put', put),
                      mock.patch.object(funfill, 'looked', lambda f: {'s': 4.0, 'w': size[0], 'h': size[1], 'sound': True, 'card': False}), mock.patch.object(funfill, 'site_sign', lambda f: sign), mock.patch.object(funsame, 'compare', lambda a, b: (shows, fills)),
                      mock.patch.object(funfill, 'hear', lambda pairs: [[[{'w': w, 's': 0.3 * k, 'e': 0.3 * k + 0.25} for k, w in enumerate(t['words'].split())]] for t, _ in pairs]), mock.patch.object(funfill, 'asked', lambda *a, **k: answers), mock.patch.object(funfetch, 'sheet', lambda *a: None)):
                st.enter_context(q)
            return c.copies(10, quiet)

    def test_the_same_scene_clearer_takes_its_place(self):
        self.assertEqual(self.go(), 1)
        new, old = self.get('hd-fire'), self.get('fire')
        self.assertEqual((old['instead'], new['kinds'], new['popular'], new['strict']), ('hd-fire', ['planfails'], 77, 'somebody'))
        self.assertEqual([r['id'] for r in sh.shelf('planfails')], ['hd-fire'])
        self.assertTrue(Path(old['path']).exists())
        self.assertIsNone(next((r for r in funlib.rows() if r['id'] == 'hd-leap'), None))             # the poor picture: another one is never taken without a look
        self.assertEqual(funfill.state()['things']['hd-leap']['is'], 'look')
        self.assertEqual(self.go(), 0)                                                                # not searched again every week

    def test_a_look_settles_the_poor_picture(self):
        funlib.mark(['fire'], state='gone')
        self.assertEqual(self.go(answers={1: {'n': 1, 'right': True, 'start': 0, 'end': 4, 'sign': False, 'child': False, 'shows': 'Hanuman at the shore', 'poor': False, 'card': -1}}), 1)
        self.assertEqual(self.get('leap')['instead'], 'hd-leap')

    def test_what_is_no_better_is_not_taken(self):
        for bad in ({'shows': 0.2}, {'fills': 0.4}, {'size': (640, 360)}, {'sign': True}):
            c.note(copies={})
            self.assertEqual(self.go(**bad), 0, bad)
            self.assertNotIn('instead', self.get('fire'))
            self.assertFalse((self.dir / 'new.mp4').exists(), bad)                                    # nothing of it stays behind

    def test_it_is_told_by_the_care_alone(self):
        funfill.note(line='the first set', told=True)
        self.go()
        s = funfill.state()
        self.assertEqual((s['line'], s['told'], s['pid']), ('the first set', True, None))
        self.assertNotIn('popular now', funfill.said())                                               # a clearer copy is nothing popular of now


class NewLines(Care):
    HITS = {'chase': [('bhaago rakshas aa gaye meme template', 4.0, 9000), ('chalo samudra paar funny meme', 4.0, 9000), ('Lanka Live News Today Full', 300.0, 99000), ('raja ji ki sawari', 4.0, 12)],
            'police': [('pehredaar jaag raha hai meme', 3.0, 50000), ('two guards walk', 3.0, 50000)]}

    def setUp(self):
        super().setUp()
        self.kinds = [{**k, 'search': [k['id'] + ' one', k['id'] + ' two', k['id'] + ' three']} if k['id'] in self.HITS else {**k, 'search': []} for k in sh.kinds()]
        q = mock.patch.object(sh, 'kinds', lambda: self.kinds)
        q.start()
        self.addCleanup(q.stop)
        self.asked, self.fetched, self.packets = [], [], []

    def search(self, words, n):
        self.asked.append(words)
        return [{'url': f'u-{t}', 'title': t, 's': s, 'views': v, 'way': 'youtube'} for t, s, v in self.HITS[words.split()[0]]]

    def sort(self, text, say):
        self.packets.append(text)
        by = {ln.split()[0]: ln for ln in text.splitlines() if ln.startswith('  N')}
        return {'clips': {n: ({'kinds': ['scared', 'chase'], 'about': 'us', 'says': 'run the demons are here', 'words': 'bhaago rakshas aa gaye', 'known': 3, 'said': True} if 'rakshas' in t else
                              {'kinds': ['police'], 'about': 'them', 'says': 'the guard is awake', 'words': 'pehredaar jaag raha hai', 'known': 2, 'said': True} if 'pehredaar' in t else
                              {'kinds': ['police'], 'about': 'it', 'says': 'two guards walk', 'words': 'walk', 'known': 1, 'said': False}) for n, t in by.items()}}

    def go(self, sort=None):
        def some(every, *a, **k):
            for t in every:
                self.fetched.append((t['id'], t['way'], t['kinds']))
                self.line(t['id'], t['words'], t['kinds'], t['about'], t['says'], start=t['id'])
            return 'x'
        with mock.patch.object(funfill, '_some', some), mock.patch.object(c, 'sh', types.SimpleNamespace(**{k: getattr(sh, k) for k in dir(sh) if not k.startswith('__')})):
            return c.new_lines(10, quiet, search=self.search, sort=sort or self.sort)

    def test_only_what_is_new_known_and_short_is_fetched(self):
        self.assertEqual(self.go(), {'chase': 1, 'police': 1})
        self.assertEqual(sorted(self.asked), ['chase one', 'chase two', 'police one', 'police two'])
        for no in ('samudra', 'Live News', 'sawari'):                                                 # there already; too long; nobody knows it
            self.assertNotIn(no, self.packets[0])
        self.assertEqual(sorted(x[1:] for x in self.fetched), [('youtube', ['chase', 'scared']), ('youtube', ['police'])])     # on the thin shelf first
        self.asked.clear()
        self.assertEqual(self.go(), {})                                                               # what was read once is not read again, and the next words are taken
        self.assertEqual(sorted(self.asked), ['chase one', 'chase three', 'police one', 'police three'])

    def test_nobody_to_sort_them_then_nothing_is_fetched(self):
        self.assertEqual(self.go(sort=lambda text, say: None), {})
        self.assertEqual((self.fetched, c.state().get('read')), ([], None))

    def test_a_line_known_by_its_video_is_fetched_from_there(self):
        t = sh.tools({'things': {}}, quiet)
        hit = t.search({'id': 'x', 'url': 'u', 'name': 'n', 'way': 'youtube'}, 'w')[0]
        with mock.patch.object(funfill, 'fetch', lambda thing, hit: 'from the video site'):
            self.assertEqual((hit['way'], t.fetch({'id': 'x'}, hit)), ('youtube', 'from the video site'))

    def test_every_kind_has_words_to_search(self):
        for k in load_json(sh.KINDS_FILE)['kinds']:
            self.assertTrue(len(k['search']) >= 3 and all(len(q.split()) >= 3 for q in k['search']), k['id'])


class TheLine(Care):
    def test_told_once_and_only_when_something_came(self):
        with mock.patch.object(c, 'doubles', lambda *a, **k: 2), mock.patch.object(c, 'look', lambda *a: (5, {'leap': 'a child in it?'})), mock.patch.object(c, 'copies', lambda *a: 1), mock.patch.object(c, 'room', lambda: True), \
                mock.patch.object(c, 'new_lines', lambda *a: {'chase': 3}):
            self.assertEqual(c.care(quiet), 'the shelves of film lines were looked after: 3 new film lines (chase 3), 1 clearer copy, 2 doubles put behind; look at these once: leap (a child in it?)')
        self.assertIn('3 new film lines', c.tell())
        self.assertIsNone(c.tell())
        with mock.patch.object(c, 'doubles', lambda *a, **k: 0), mock.patch.object(c, 'look', lambda *a: (0, {})), mock.patch.object(c, 'room', lambda: False):
            c.care(quiet)                                                                             # no room on the drive: nothing is fetched
        self.assertIsNone(c.tell())
        self.assertIn('THE SHELVES: 3 lines', '\n'.join(c.plan()))
        self.assertIsNotNone(fs)


if __name__ == '__main__':
    unittest.main()
