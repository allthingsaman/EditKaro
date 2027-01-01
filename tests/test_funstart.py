"""EK-049: the gaming library comes with the first gaming video. The list, whether a found clip is really the thing, when the first set starts
(and when never), one look, what is popular now, taking it all away and getting it back. Made-up names and files; no internet, no model, never his
own library.

    python run.py test
"""
import argparse
import contextlib
import datetime
import io
import os
import re
import sys
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun, funfetch, funfill, funfresh, funlib, funnow, gamecam  # noqa: E402
from editkaro import funstart as fs  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_fun import Work, ff  # noqa: E402

TODAY = datetime.date(2026, 12, 29)


def said(text, start=1.0, each=0.3):
    return [{'w': w, 's': start + k * each, 'e': start + k * each + 0.25} for k, w in enumerate(text.split())]


def thing(tid='lanka', **more):
    return {'id': tid, 'kind': 'meme', 'name': 'Lanka lag gayi', 'words': 'arre lanka lag gayi', 'what': 'a man looks at his burning kitchen', 'feeling': 'fail', 'moments': ['fail'], 's': 3.0,
            'search': ['lanka lag gayi meme template'], **more}


def hit(url='https://clips.example/1', title='Lanka lag gayi meme template', s=3.2, **more):
    return {'url': url, 'title': title, 's': s, 'views': 1000, 'way': 'clips', **more}


FACTS = {'s': 3.2, 'w': 640, 'h': 360, 'sound': True}


class TheList(unittest.TestCase):
    def test_what_is_in_it(self):
        things = fs.load(funfill.LIST)
        self.assertEqual(len(things), len({t['id'] for t in things}))
        self.assertTrue(130 <= len(things) <= 170)
        from editkaro.funlearn import MOMENTS
        for t in things:
            self.assertIn(t['kind'], fs.KINDS)
            self.assertIn(t['feeling'], funlib.MOODS if t['kind'] == 'music' else fun.FEELINGS, t['id'])
            self.assertTrue(t['name'] and t['what'] and t['search'] and t['s'] > 0, t['id'])
            self.assertLessEqual(set(t.get('moments') or []), set(MOMENTS), t['id'])
        for m in MOMENTS:                                       # (a joke can be made at every kind of moment)
            if m not in ('other', 'opening', 'double_meaning', 'caught', 'turned_down'):      # (the last three: data/fun_cheeky.json, test_funtone.py)
                self.assertGreaterEqual(sum(m in (t.get('moments') or []) for t in things), 2, m)

    def test_no_address_and_no_file_in_it(self):
        text = funfill.LIST.read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'https?:|www\.|\.(com|org|net|in)\b|\.mp[34]|youtu|[A-Z]:[\\/]', text))

    def test_some_of_each_kind_come_first(self):
        first = fs.load(funfill.LIST)[:24]
        self.assertEqual({t['kind'] for t in first}, set(fs.KINDS))


class IsItTheThing(unittest.TestCase):
    def test_the_same_word_however_it_is_spelled(self):
        self.assertEqual(fs.key('zyada'), fs.key('jyaada'))
        self.assertEqual(fs.key('सेतु'), fs.key('setu'))
        self.assertGreater(fs.heard_in('arre lanka lag gayi', said('अरे लंका लग गयी'))[0], 0.74)

    def test_the_line_is_found_inside_a_longer_talk(self):
        r, a, b = fs.heard_in('lanka lag gayi', said('dekho bhai aaj to poori lanka lag gayi hamari kya karein'))
        self.assertGreater(r, 0.9)
        self.assertAlmostEqual(a, 1.0 + 5 * 0.3, places=2)
        self.assertAlmostEqual(b, 1.0 + 7 * 0.3 + 0.25, places=2)

    def test_other_words_are_not_taken(self):
        what, why, _ = fs.check(thing(), hit(fit=0.6), FACTS, [said('setu ka kaam kal shuru karenge')])
        self.assertEqual(what, 'wrong', why)
        self.assertEqual(fs.check(thing(), hit(fit=1.0), FACTS, [said('arre lanka lag gayi')])[0], 'right')
        self.assertEqual(fs.check(thing(), hit(fit=1.0), FACTS, [[]])[0], 'look')              # (its name is right, nothing was understood: one look)

    def test_a_line_can_be_said_in_a_second(self):
        """Found on 1 January 2027: his first choice for a moment was thrown out, 1.7 seconds long where 4 were expected."""
        line = thing(words='seh lenge thoda', s=4.0)
        self.assertEqual(fs.check(line, hit(fit=1.0, s=1.7), {**FACTS, 's': 1.7}, [said('seh lenge thoda')])[0], 'right')
        self.assertEqual(fs.check(line, hit(fit=1.0, s=0.6), {**FACTS, 's': 0.6}, [said('seh lenge thoda', each=0.1)])[0], 'wrong')
        self.assertEqual(fs.check({**line, 'words': ''}, hit(fit=1.0, s=1.7), {**FACTS, 's': 1.7}, [[]])[0], 'wrong')      # (nothing is said in it: as before)

    def test_a_very_short_line_must_be_clear(self):
        self.assertEqual(fs.check(thing(words='ae chup be'), hit(fit=0.67), FACTS, [said('arre chup ho jao')])[0], 'look')
        self.assertEqual(fs.check(thing(words='ae chup be'), hit(fit=0.67), FACTS, [said('ae chup be')])[0], 'right')

    def test_half_heard_words_need_the_whole_name_in_the_title(self):
        line, near = thing(words='bachcha hai tu ravan', name='Bachcha hai tu ravan'), [said('tu ravan ka beta hai')]
        self.assertTrue(fs.MAYBE <= fs.heard_in(line['words'], near[0])[0] < fs.SURE)
        self.assertEqual(fs.check(line, hit(fit=0.75), FACTS, near)[0], 'look')
        self.assertEqual(fs.check(line, hit(fit=1.0), FACTS, near)[0], 'right')

    def test_only_the_line_is_played_from_a_long_clip(self):
        what, _, cut = fs.check(thing(), hit(fit=1.0), {**FACTS, 's': 40.0}, [said('arre lanka lag gayi', start=20.0)])
        self.assertEqual(what, 'right')
        self.assertTrue(18.5 < cut[0] < 20 and 21 < cut[1] < 24.5, cut)

    def test_a_sound_nobody_talks_over(self):
        drum = thing('nagada', kind='sound', name='Nagada roll', words='', s=2.0)
        self.assertEqual(fs.check(drum, hit(title='Nagada roll sound effect', fit=1.0), {**FACTS, 's': 2.1}, [[]])[0], 'right')
        self.assertEqual(fs.check(drum, hit(title='Nagada roll sound effect', fit=1.0), {**FACTS, 's': 2.1}, [said('namaste dosto aaj main aapko nagada sikhaunga dhyan se')])[0], 'wrong')
        self.assertEqual(fs.check(drum, hit(fit=1.0), {**FACTS, 'sound': False}, [[]])[0], 'wrong')

    def test_a_piece_of_music_is_known_by_its_title_and_length(self):
        song = thing('vanvas', kind='music', name='Vanvas March', words='', s=120.0)
        self.assertEqual(fs.check(song, hit(fit=1.0), {**FACTS, 's': 121.0}, [])[0], 'right')
        self.assertEqual(fs.check(song, hit(fit=1.0), {**FACTS, 's': 95.0}, [])[0], 'wrong')

    def test_a_long_piece_of_music_is_no_long_clip(self):
        song = thing('vanvas', kind='music', name='Vanvas March', words='', s=140.0, search=['Vanvas March'])
        self.assertEqual([h['url'] for h in fs.rank(song, [hit('a', 'Vanvas March.mp3', 141), hit('b', 'Vanvas March (live).ogg', 200)])], ['a'])

    def test_the_searched_name_counts_too(self):
        self.assertEqual(fs.title_fit(thing(name='The sad guitar', words='', search=['rath wheel fails sound effect']), 'RATH WHEEL FAILS - Sound Effect HD'), 1.0)

    def test_words_that_belong_to_another_thing_of_the_list(self):
        short, long = thing('short', words='lanka lag gayi'), thing('long', name='Shuru hote hi lanka lag gayi', words='shuru hote hi lanka lag gayi')
        self.assertEqual(fs.rival(short, [said('bhai ye to shuru hote hi lanka lag gayi yaar')], [short, long]), 'Shuru hote hi lanka lag gayi')
        self.assertIsNone(fs.rival(short, [said('arre lanka lag gayi')], [short, long]))
        self.assertIsNone(fs.rival(long, [said('shuru hote hi lanka lag gayi')], [short, long]))

    def test_the_bare_clip_comes_before_talk_about_it(self):
        got = fs.rank(thing(), [hit('a', 'Lanka lag gayi meme compilation part 2', 55), hit('b', 'Making of the lanka set', 4), hit('c', 'lanka lag gayi | meme template', 3.4), hit('d', 'Lanka lag gayi full movie', 7000)])
        self.assertEqual(got[0]['url'], 'c')
        self.assertNotIn('d', [h['url'] for h in got])


class Core(unittest.TestCase):
    """The whole list with a made-up internet."""

    def setUp(self):
        import tempfile
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.dir, self.put, self.asked, self.kept = Path(t.name), [], [], 0
        self.hits, self.words, self.facts, self.refuse = {}, {}, {}, set()

    def tools(self, **more):
        def search(t, q):
            self.asked.append(q)
            return self.hits.get(t['id'], [])

        def fetch(t, h):
            if h['way'] in self.refuse:
                raise fs.Refused(h['way'])
            f = self.dir / f"{t['id']}.mp4"                      # (as the real one: every result of a thing under the same name)
            f.write_bytes(h['url'].rsplit('/', 1)[-1].encode())
            return f

        def key(f):
            return f"{f.stem.removesuffix('-kept')}-{f.read_text()}.mp4"

        def keep(state):
            self.kept += 1

        def put(t, h, f, cut, facts):
            self.put.append((t['id'], h['url'], cut))
            return t['id']
        return fs.Tools(search, fetch, lambda f: self.facts.get(key(f), FACTS), lambda pairs: [[said(self.words.get(key(f), ''))] for _, f in pairs], put, keep=keep, say=lambda s: None, **more)

    def test_the_second_result_when_the_first_is_something_else(self):
        self.hits['lanka'] = [hit('https://clips.example/1'), hit('https://clips.example/2')]
        self.words = {'lanka-1.mp4': 'setu ka kaam kal shuru hoga bhai', 'lanka-2.mp4': 'arre lanka lag gayi'}
        self.hits['lanka'][0]['title'] = 'Lanka lag gayi'
        state = {}
        n = fs.run([thing()], state, self.tools())
        self.assertEqual((n['there'], [x[1] for x in self.put]), (1, ['https://clips.example/2']))
        self.assertGreaterEqual(self.kept, 1)
        fs.run([thing()], state, self.tools())                  # (what is there is never looked for again)
        self.assertEqual(len(self.put), 1)

    def test_the_unclear_one_is_still_there_after_the_next_ones_were_wrong(self):
        self.hits['lanka'] = [hit('https://clips.example/1'), hit('https://clips.example/2'), hit('https://clips.example/3', 'lanka lag gayi, one more')]
        self.words = {'lanka-1.mp4': '', 'lanka-2.mp4': '', 'lanka-3.mp4': ''}
        self.facts = {'lanka-2.mp4': {**FACTS, 's': 0.2}, 'lanka-3.mp4': {**FACTS, 's': 0.2}}
        state = {}
        self.assertEqual(fs.run([thing()], state, self.tools())['look'], 1)
        self.assertEqual(Path(state['things']['lanka']['file']).read_text(), '1')

    def test_what_is_popular_now_is_looked_at_once(self):
        self.hits['lanka'], self.words = [hit()], {'lanka-1.mp4': 'arre lanka lag gayi'}
        self.assertEqual(fs.run([thing(now=True)], {}, self.tools())['look'], 1)

    def test_a_cheeky_one_is_seen_before_it_is_offered(self):
        self.hits['lanka'] = [hit(), hit('https://clips.example/2')]
        self.words, state = {'lanka-1.mp4': 'arre lanka lag gayi', 'lanka-2.mp4': 'arre lanka lag gayi'}, {}
        tools, got = self.tools(), []
        fetch, tools.fetch = tools.fetch, lambda t, h: (got.append(h['url']), fetch(t, h))[1]
        self.assertEqual(fs.run([thing(seen_first=True)], state, tools)['look'], 1)
        self.assertEqual((self.put, Path(state['things']['lanka']['file']).read_text()), ([], '1'))      # (the words are right: no second one is fetched for it)
        self.assertEqual(len(got), 1)
        self.assertEqual(fs.answer([thing(seen_first=True)], state, {'lanka': None}, [], self.tools()), 1)
        drum = thing('nagada', kind='sound', words='', seen_first=True)
        self.hits['nagada'] = [hit('https://clips.example/3', 'nagada', 1.0)]
        self.assertNotIn('pictures', str(fs.run([drum], {}, self.tools())))           # (a sound has none)

    def test_a_site_that_refuses_gives_nothing_up(self):
        self.hits['lanka'], self.refuse = [hit()], {'clips'}
        state = {}
        fs.run([thing()], state, self.tools())
        self.assertEqual((state['things']['lanka']['is'], state['things']['lanka']['tries'], state['closed']), ('missing', 0, ['clips']))
        self.refuse, self.words = set(), {'lanka-1.mp4': 'arre lanka lag gayi'}
        self.assertEqual(fs.run([thing()], state, self.tools())['there'], 1)

    def test_nobody_finds_it(self):
        state = {}
        for _ in range(5):
            fs.run([thing()], state, self.tools())
        self.assertEqual((state['things']['lanka']['is'], state['things']['lanka']['tries']), ('missing', fs.TRIES))
        self.assertEqual(len(self.asked), fs.TRIES)

    def test_one_look(self):
        quiet = thing('hathi', name='The elephant sits', words='', search=['elephant sits meme'])
        self.hits['hathi'] = [hit('https://clips.example/1', 'Elephant sits meme'), hit('https://clips.example/2', 'the elephant sits meme template')]
        state = {}
        self.assertEqual(fs.run([quiet], state, self.tools())['look'], 1)
        self.assertEqual(self.put, [])                          # (not offered before somebody looked)
        first = state['things']['hathi']['url']
        fs.answer([quiet], state, {}, ['hathi'], self.tools())
        self.assertEqual(fs.run([quiet], state, self.tools())['look'], 1)
        self.assertNotEqual(state['things']['hathi']['url'], first)
        self.assertEqual(fs.answer([quiet], state, {'hathi': (0.5, 2.0)}, [], self.tools()), 1)
        self.assertEqual(self.put[0][2], (0.5, 2.0))

    def test_a_sign_over_it_only_when_nothing_else_is_there(self):
        self.hits['lanka'] = [hit('https://clips.example/1'), hit('https://clips.example/2')]
        self.words = {'lanka-1.mp4': 'arre lanka lag gayi', 'lanka-2.mp4': 'arre lanka lag gayi'}
        fs.run([thing()], {}, self.tools(sign=lambda f: f.read_text() == '1'))
        self.assertEqual([x[1] for x in self.put], ['https://clips.example/2'])
        self.put.clear()
        fs.run([thing()], {}, self.tools(sign=lambda f: True))
        self.assertEqual(len(self.put), 1)


class PopularNow(unittest.TestCase):
    def row(self, name='Setu ban gaya', days=(3, 9), sites=('news.example', 'memes.example'), **more):
        return {'name': name, 'kind': 'meme', 'words': name.lower(), 'what': 'a man on a bridge', 'feeling': 'win', 'moments': ['win'], 's': 3, 'search': [f'{name} meme template'],
                'seen': [{'where': s, 'url': f'https://{s}/x', 'day': (TODAY - datetime.timedelta(days=d)).isoformat()} for s, d in zip(sites, days)], **more}

    def test_two_places_of_the_last_weeks(self):
        rows = [self.row(), self.row('Purani baat', days=(3, 90)), self.row('Ek jagah', sites=('news.example', 'www.news.example')), self.row('Bina khoj', search=[]), self.row('Arre lanka lag gayi'), {'name': ''}, 'x']
        good, bad = fs.popular(rows, TODAY, have=['arre lanka lag gayi'], feelings=fun.FEELINGS, moments=['win'])
        self.assertEqual([t['name'] for t in good], ['Setu ban gaya'])
        self.assertEqual(len(good[0]['seen']), 2)
        self.assertEqual({n for n, _ in bad}, {'Purani baat', 'Ek jagah', 'Bina khoj', 'Arre lanka lag gayi'})


class Begins(Work):
    """A video begins; the process beside it is only counted."""

    def setUp(self):
        super().setUp()
        self.started, self.cfg = [], {}
        (self.dir / 'output').mkdir()
        for p in (mock.patch.object(funfill, 'start_process', lambda *a: self.started.append(a)), mock.patch.object(funfill, 'settings', lambda: self.cfg), mock.patch.object(funfresh, 'settings', lambda: self.cfg),
                  mock.patch.object(funfill, 'OUTPUT', self.dir / 'output'), mock.patch.object(funnow, 'OUTPUT', self.dir / 'output'), mock.patch.object(funnow, 'settings', lambda: self.cfg),
                  mock.patch.object(funfill, 'LONG_RESTS', ()), mock.patch('sys.stdout', new_callable=io.StringIO)):
            self.out = p.start() or None
            self.addCleanup(p.stop)

    def video(self, name, game):
        d = self.dir / 'output' / name
        d.mkdir()
        save_json(d / 'project.json', {'name': name, 'parts': [{'path': 'x.mp4'}], **({'gaming': {'box': [0, 0, 320, 240], 'by': 'hand'}} if game else {})})
        return d

    def begins(self, d):
        with mock.patch.object(gamecam, 'game', lambda p: (load_json(Path(p) / 'project.json') or {}).get('gaming')):
            gamecam.first_set(d)


class When(Begins):
    """The first set starts with the first gaming video, and only then."""

    def test_a_film_review_never_a_gaming_video_once(self):
        self.begins(self.video('film-review', False))
        self.assertEqual((self.started, funfill.state()), ([], {}))
        self.assertFalse((self.dir / 'fun').exists())
        self.begins(self.video('first-game', True))
        self.assertEqual(len(self.started), 1)
        text = self.out.getvalue()
        self.assertIn('first set', text)
        self.assertIn(f'{funfill.ABOUT[0]} MB', text)
        self.assertTrue((self.dir / 'output' / 'trend-scout' / 'input.txt').exists())
        funfill.note(done=TODAY.isoformat(), last=datetime.date.today().isoformat())
        self.begins(self.video('second-game', True))
        self.assertEqual(len(self.started), 1)

    def test_not_twice_at_once_and_on_where_it_stopped(self):
        self.begins(self.video('a', True))
        with mock.patch.object(funfill, 'alive', lambda pid: True):
            funfill.note(pid=1, beat=time.time())
            self.begins(self.video('b', True))
            self.assertEqual(len(self.started), 1)
        with mock.patch.object(funfill, 'alive', lambda pid: False):    # (the computer was switched off)
            self.begins(self.video('c', True))
        self.assertEqual(len(self.started), 2)

    def test_the_one_that_was_started_is_not_stopped_by_its_own_mark(self):
        funfill.note(begun=TODAY.isoformat(), pid=None, starting=time.time())
        self.assertTrue(funfill.running())                      # (for the edit's window: it is on its way)
        with mock.patch.dict('os.environ', {funfill.BESIDE: '1'}):
            self.assertFalse(funfill.running())                 # (for the process itself: it is the one)
        funfill.note(starting=time.time() - 200)
        self.assertFalse(funfill.running())                     # (it never woke up)

    def test_switched_off(self):
        for self.cfg in ({'fun_starter': False}, {'gaming_fun': False}):
            self.begins(self.video(next(iter(self.cfg)), True))
        self.assertEqual((self.started, funfill.state()), ([], {}))

    def test_a_library_that_is_there_stays_as_it_is(self):
        self.row('mine')
        before = funlib.rows()
        self.begins(self.video('a', True))
        with contextlib.redirect_stdout(self.out):
            funfill.command(argparse.Namespace(popular=False, right=None, wrong=None, status=False, again=False))
        self.assertEqual((self.started, funfill.state(), funlib.rows()), ([], {}, before))
        self.assertIn('--fill --again', self.out.getvalue())
        self.assertIsNone(funfill.tell())
        self.assertFalse(funfresh.due())

    def test_the_first_set_beside_what_is_there_when_asked_for(self):
        self.row('mine', words='arre lanka lag gayi')
        with mock.patch.object(fs, 'load', lambda p: [thing(), thing('setu', name='Setu ban gaya', words='setu ban gaya')]):
            self.assertEqual(funfill.already(), 1)
            self.assertEqual([t['id'] for t in fs.wanted(funfill.things(), funfill.state())], ['setu'])

    def test_the_weekly_look_of_a_library_that_began_with_the_set(self):
        self.assertFalse(funfresh.due())
        funfill.note(begun=TODAY.isoformat(), done=TODAY.isoformat(), last=(datetime.date.today() - datetime.timedelta(days=8)).isoformat())
        self.assertTrue(funfresh.due())
        self.cfg = {'fun_fresh': False}
        self.assertFalse(funfresh.due())
        self.cfg = {}
        with mock.patch.object(fs, 'run', lambda *a, **k: None), mock.patch.object(funfill, 'look', lambda *a: 0):
            self.assertIn('no new memes', funfresh.fresh(say=lambda s: None))
        self.assertFalse(funfresh.due())
        self.assertIn('no new memes', funfresh.tell())
        self.assertIsNone(funfresh.tell())


class Shelved(Begins):
    """From a found file to a thing in the library, away and back."""

    def fetch(self, t, h):
        d = funfetch.home()
        d.mkdir(parents=True, exist_ok=True)
        if h['url'].endswith('gone'):
            raise OSError('gone')
        if t['kind'] in ('sound', 'music'):
            f = d / f"first-{t['id']}.wav"
            ff('-f', 'lavfi', '-i', f"sine=440:d={60 if t['kind'] == 'music' else 1}", '-af', 'adelay=500', f)
        else:
            f = d / f"first-{t['id']}.mp4"
            ff('-f', 'lavfi', '-i', 'testsrc=s=160x90:r=25:d=6', '-f', 'lavfi', '-i', 'sine=440:d=6', '-c:a', 'aac', f)
        return f

    def set_(self):
        """Three things as the first set brings them."""
        things = [thing(), thing('nagada', kind='sound', name='Nagada roll', words='', s=1.0), thing('vanvas', kind='music', name='Vanvas March', words='', feeling='sad', s=60.0)]
        hits = {'lanka': hit(s=6), 'nagada': hit('https://clips.example/2', 'Nagada roll sound effect', 1.5), 'vanvas': hit('https://clips.example/3', 'Vanvas March', 60.5, licence='CC BY 4.0', credit='Vanvas March, by a made-up musician')}
        for p in (mock.patch.object(funfill, 'fetch', self.fetch), mock.patch.object(funfill, 'things', lambda: things), mock.patch.object(funfill, 'search', lambda t, q: [hits[t['id']]]),
                  mock.patch.object(funfill, 'hear', lambda pairs: [[said('arre lanka lag gayi', 2.0)] if t.get('words') else [[]] for t, _ in pairs]), mock.patch.object(funfill, 'site_sign', lambda f: False),
                  mock.patch.object(fs, 'load', lambda path: things), mock.patch('editkaro.assets.keys_now', lambda *a: [])):
            p.start()
            self.addCleanup(p.stop)
        return funfill.fill(say=lambda s: None)

    def test_the_set_comes_in(self):
        line = self.set_()
        self.assertIn('3 of the first 3', line)
        rows = {r['id']: r for r in funlib.rows()}
        self.assertEqual({k: r['kind'] for k, r in rows.items()}, {'lanka': 'full', 'nagada': 'sound', 'vanvas': 'music'})
        self.assertTrue(rows['lanka']['s'] < 4.5 and rows['lanka']['talks'])               # (only the line of the six seconds)
        self.assertLess(rows['nagada']['s'], 1.3)                                          # (without the half second of nothing before it)
        self.assertIn('made-up musician', rows['vanvas']['credit'])
        self.assertTrue(rows['vanvas']['path'].endswith('.mp3'))
        self.assertEqual(sorted(r['id'] for r in fun.shelf()), ['lanka', 'nagada', 'vanvas'])
        self.assertEqual(list(funfetch.home().glob('*.*4')), [])
        self.assertEqual((funfill.tell(), funfill.tell()), (line, None))
        self.assertTrue(funfill.mine())

    def test_one_in_the_library_is_something_else(self):
        self.set_()
        funfill.answers(None, 'lanka', say=lambda s: None)
        self.assertEqual({r['id'] for r in funlib.rows() if r.get('gone')}, {'lanka'})     # (never offered again; the others stay)
        x = funfill.state()['things']['lanka']
        self.assertEqual((x['is'], x['not']), ('missing', [hit()['url']]))
        funfill.fill(say=lambda s: None)
        self.assertEqual(funfill.state()['things']['lanka']['is'], 'missing')               # (the same one is not taken twice)
        with mock.patch.object(funfill, 'search', lambda t, q: [hit(), hit('https://clips.example/9', s=6)]):
            funfill.fill(say=lambda s: None)
        x = funfill.state()['things']['lanka']
        self.assertEqual((x['is'], x['url'], x['not']), ('there', 'https://clips.example/9', [hit()['url']]))
        self.assertFalse([r for r in funlib.rows() if r.get('gone')])

    def test_no_black_card_at_its_end(self):
        f, night = self.dir / 'card.mp4', self.dir / 'night.mp4'
        ff('-f', 'lavfi', '-i', 'testsrc=s=160x90:r=25:d=2', '-f', 'lavfi', '-i', 'color=black:s=160x90:r=25:d=1', '-filter_complex', '[0][1]concat=n=2', f)
        ff('-f', 'lavfi', '-i', 'color=0x101010:s=160x90:r=25:d=2', night)
        self.assertEqual(funfill.picture_ends(f, 0.0, 3.0), (0.0, 2.0))
        self.assertEqual(funfill.picture_ends(night, 0.0, 2.0), (0.0, 2.0))

    def test_a_sound_on_a_white_card_is_no_meme(self):
        card, green = self.dir / 'w.mp4', self.dir / 'g.mp4'
        for f, c in ((card, 'white'), (green, '0x00D000')):
            ff('-f', 'lavfi', '-i', f'color={c}:s=160x90:r=25:d=2', '-vf', 'drawbox=x=60:y=30:w=40:h=30:color=black:t=fill', f)
        self.assertTrue(funfill.looked(card)['card'])
        self.assertFalse(funfill.looked(green)['card'])         # (a green screen is a scene without its room)
        self.assertEqual(fs.check(thing(), hit(fit=1.0), {**FACTS, 'card': True}, [said('arre lanka lag gayi')])[0], 'wrong')

    def test_away_and_back(self):
        self.set_()
        own = self.dir / 'fun' / 'meine'
        own.mkdir()
        (own / 'mera.wav').write_bytes(b'his')
        his = self.dir / 'fun' / 'his.mp4'
        his.write_bytes(b'his')
        fun.save({'path': str(his), 'id': 'his', 'kind': 'full', 'name': 'his', 'feeling': 'sad', 'what': 'x', 'added': '2026-12-01', 'checked': True, 'source': 'a file of yours'})
        self.cfg = {'fun_folder': str(own)}
        rows = funlib.rows()
        lines = []
        self.assertEqual(funfill.remove(False, lines.append), 0)                           # (it only says how much)
        self.assertTrue(all(Path(r['path']).exists() for r in rows))
        self.assertIn('3 memes', lines[0])
        self.assertGreater(funfill.remove(True, lines.append), 1000)
        self.assertEqual([r['id'] for r in funlib.rows() if Path(r['path']).exists()], ['his'])
        self.assertTrue((own / 'mera.wav').exists())
        self.assertEqual(len(funlib.rows()), 4)                                            # (what they were is not forgotten)
        self.assertNotIn('lanka', [r['id'] for r in fun.shelf()])                          # (never offered while it is away)
        self.begins(self.video('next-game', True))
        self.assertEqual(len(self.started), 1)
        self.assertIn('come back', self.out.getvalue())
        pids, lines, fetch = [], [], funfill.fetch

        def watched(t, h):
            pids.append(funfill.state().get('pid'))
            with mock.patch.object(funfill, 'running', lambda s=None: True):               # (as another process sees it)
                lines.extend(funfill.status() + funfill.input_lines())
            return fetch(t, h)
        with mock.patch.object(funfill, 'fetch', watched):
            funfill.fill(say=lambda s: None)
        self.assertEqual(set(pids), {os.getpid()})                                         # (a second video meanwhile never starts it twice)
        self.assertIn('coming back right now: 1 of 4', lines[0])
        self.assertIn('Use what is there', lines[1])
        self.assertTrue(all(Path(r['path']).exists() for r in funlib.rows()))
        self.assertEqual({r['id']: Path(r['path']).stat().st_size for r in rows}, {r['id']: Path(r['path']).stat().st_size for r in funlib.rows()})      # (the same files, made the same way)
        self.assertFalse(funfill.due())

    def test_the_site_refuses_while_they_come_back(self):
        self.set_()
        funfill.remove(True, lambda s: None)
        self.begins(self.video('next-game', True))
        fetch, asked = funfill.fetch, []

        def tired(t, h):
            asked.append(h['url'])
            if len(asked) > 1:
                raise fs.Refused('clips')
            return fetch(t, h)
        with mock.patch.object(funfill, 'fetch', tired):
            line = funfill.fill(say=lambda s: None)
        self.assertEqual(len(asked), 2)                                                    # (one refusal: the others are not asked for)
        self.assertIn('1 of the memes, sounds and pieces of music you removed are back, 2 not yet', line)
        self.assertEqual({x['is'] for x in funfill.state()['things'].values()}, {'there'})  # (their addresses are good: never another clip by the same name)
        self.assertTrue(funfill.due())
        said_ = []
        with mock.patch.object(funfill, 'LONG_RESTS', (0,)), mock.patch.object(funfill, 'fetch', tired):
            asked[:] = ['x']                                                               # (refuses at once, rests, refuses again)
            funfill.fill(say=said_.append)
        self.assertEqual(sum('minutes of rest' in s for s in said_), 1)
        funfill.fill(say=lambda s: None)
        self.assertTrue(all(Path(r['path']).exists() for r in funlib.rows()))
        self.assertFalse(funfill.due())

    def test_the_archive_of_the_music_says_too_many(self):
        asked = []

        def busy(url, **k):
            asked.append((url, k))
            raise urllib.error.HTTPError(url, 429, 'too many', {}, None)
        with mock.patch('editkaro.assets.wiki_get', busy), mock.patch.object(funfill, 'MUSIC_GAP_S', 0):
            with self.assertRaises(fs.Refused):
                funfill.fetch(thing('vanvas', kind='music'), hit('https://clips.example/3.mp3', way='music'))
        self.assertEqual(asked, [('https://clips.example/3.mp3', {'waits': ()})])          # (asked once, not four times)

    def test_the_site_refuses_the_first_time(self):
        with mock.patch.object(funfill, 'LONG_RESTS', (0,)):
            search, times = [], []

            def tired(t, q):
                times.append(t['id'])
                if len(times) == 1:
                    raise fs.Refused('youtube')
                return search[0](t, q)
            self.set_()
            for k in ('lanka', 'nagada'):
                funlib.mark([k], state='gone')
            doc = funfill.state()
            doc['things'] = {'vanvas': doc['things']['vanvas']}
            save_json(funfill.file_(), doc)
            search.append(funfill.search)
            said_ = []
            with mock.patch.object(funfill, 'search', tired):
                funfill.fill(say=said_.append)
        self.assertEqual(sum('minutes of rest' in s for s in said_), 1)
        self.assertEqual({k: x['is'] for k, x in funfill.state()['things'].items()}, {'lanka': 'there', 'nagada': 'there', 'vanvas': 'there'})

    def test_what_an_open_edit_uses_stays(self):
        self.set_()
        d = self.video('open-edit', True)
        save_json(d / 'polish.json', {'fun': [{'item': 'lanka'}]})
        funfill.remove(True, lambda s: None)
        self.assertEqual([r['id'] for r in funlib.rows() if Path(r['path']).exists()], ['lanka'])
        save_json(d / 'project.json', {'name': 'open-edit', 'resolve': {'opened': '2026-12-01T10:00:00', 'finished': '2026-12-02T10:00:00'}})
        funfill.remove(True, lambda s: None)
        self.assertEqual([r['id'] for r in funlib.rows() if Path(r['path']).exists()], [])

    def test_no_internet(self):
        for p in (mock.patch.object(funfill, 'things', lambda: [thing()]), mock.patch.object(funfill, 'search', mock.Mock(side_effect=OSError('no net'))), mock.patch.object(funfill, 'more', lambda t: []),
                  mock.patch('editkaro.assets.keys_now', lambda *a: [])):
            p.start()
            self.addCleanup(p.stop)
        self.assertIn('nothing could be fetched', funfill.fill(say=lambda s: None))
        self.assertTrue(funfill.due())                                                     # (tried again with the next gaming video)


class Commands(unittest.TestCase):
    def test_every_command_a_message_names_exists(self):
        """`python run.py <command>` in what the code, the docs, the skills and the helpers say: the command is there."""
        text = (ROOT / 'run.py').read_text(encoding='utf-8')
        there = set(re.findall(r"^\s*'([a-z][a-z-]*)'\s*:", text[text.index('COMMANDS = {'):text.index('SUBCOMMAND = ')], re.M))
        self.assertIn('fun', there)
        wrong = {(f.name, cmd) for d, some in (('editkaro', '*.py'), ('docs', '**/*.md'), ('.claude', '**/*.md'), ('.', '*.md')) for f in sorted((ROOT / d).glob(some))
                 for cmd in re.findall(r'python3? run\.py ([a-z][a-z-]*)', f.read_text(encoding='utf-8')) if cmd not in there}
        self.assertEqual({(f, c) for f, c in wrong if c not in ('fetch', 'plan')}, set())      # ("fetch" is typed in ClipKaro's folder; "plan" stands in the first plan of phase 3)

    def test_the_options_of_the_gaming_library(self):
        for mod, words in (('fun', ('--fill', '--status', '--right', '--wrong', '--popular', '--find')), ('library', ('--memes', '--remove', '--yes', '--open', '--used'))):
            text = (ROOT / 'editkaro' / f'{mod}.py').read_text(encoding='utf-8')
            for w in words:
                self.assertIn(f"add_argument('{w}'", text)
        for f in (ROOT / 'editkaro' / 'funfill.py', ROOT / 'editkaro' / 'funfresh.py', ROOT / 'editkaro' / 'fun.py'):
            for cmd, rest in re.findall(r'python run\.py (fun|library)((?: --[a-z-]+)+)', f.read_text(encoding='utf-8')):
                text = (ROOT / 'editkaro' / f'{cmd}.py').read_text(encoding='utf-8')
                for w in rest.split():
                    self.assertIn(f"add_argument('{w}'", text, f'{f.name}: {cmd}{rest}')


if __name__ == '__main__':
    unittest.main()
