"""SH-004 phase 2: what his own viewers did, laid over his edit: a made-up video of the bridge to Lanka with made-up numbers. A bump at a joke, a fall at a quiet part,
two jokes in one point, another cut, too few viewers, chance that is called chance, a pattern only from three videos and a rule only from his yes, and nobody's name
anywhere. No internet, no PostKaro, never his own library.

    python run.py test
"""
import contextlib
import io
import json
import random
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import assets, common, final, library, post as posting, rulefacts, studio, viewers as vw, watchpage, youtube  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402

S = 600.0                                                    # ten minutes: a point is six seconds


def curve(bumps=None, stops=None, plays=20_000, seed=1, wobble=0.004, taken='2026-12-28T10:00:00Z'):
    """What PostKaro hands over: a slow fall after a steep start. bumps: {point: a share more}; stops: {point: so many times more people stop}."""
    r = random.Random(seed)
    w = [(1.05 if k == 0 else 0.75 * 0.99 ** k + 0.15 * 0.6 ** k) * (1 + r.gauss(0, wobble)) * (1 + (bumps or {}).get(k, 0)) for k in range(100)]
    seen = [x * plays for x in w]
    return {'taken': taken, 'age_days': 7.0, 'points': 100, 'plays': plays, 'at': [round((k + 1) / 100, 2) for k in range(100)], 'watching': w, 'relative': [0.62] * 100,
            'started': [plays] + [0] * 99, 'seen': seen, 'stopped': [round(0.01 * x * (stops or {}).get(k, 1)) for k, x in enumerate(seen)]}


def post(curves=(), number=81, project='lanka', seconds=S, title='Ram Setu', plays=20_000):
    return {'post': number, 'platform': 'youtube', 'project': project, 'title': title, 'duration': seconds, 'posted_at': '2026-12-20T10:00:00Z', 'url': 'https://youtu.be/ramsetu0001',
            'age_days': 7.0, 'numbers': {'reach': plays, 'watched_pct': 41.0}, 'raw': {}, 'curves': list(curves)}


class Lanka(unittest.TestCase):
    """A finished video in a folder of its own, a library of its own."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='editkaro-viewers-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out, self.cfg = self.tmp / 'output', {}
        self.lib = self.tmp / 'library'
        for m, name, value in ((vw, 'OUTPUT', self.out), (vw, 'CACHE', self.tmp / 'cache'), (vw, 'project_dir', lambda n: self.out / n), (vw, 'settings', lambda: self.cfg),
                               (assets, 'library', lambda: self.lib), (library, 'settings', lambda: {}), (studio, 'RULES', self.tmp / 'rules.md')):
            self.enterContext(mock.patch.object(m, name, value))
        self.asked = self.enterContext(mock.patch.object(youtube, 'run', side_effect=AssertionError('YouTube was asked')))
        self.pdir = self.video('lanka')

    def video(self, name, stops=((120, 'meme', 'Jatayu ka attack'), (300, 'freeze', 'Kumbhakarna so raha hai')), jokes=(), genre='gaming', seconds=S):
        """Ten minutes with the stops' seconds in the finished video; each stop is 3 s long."""
        p, fps, front = self.out / name, 25, 10
        p.mkdir(parents=True)
        more, rows = 0, []
        for k, (t, kind, label) in enumerate(sorted(stops)):
            rows.append({'id': f'U{k}', 'f': int((t - front) * fps) - more, 'len_f': 3 * fps, 'kind': kind, 'path': 'gone.mp4', 'label': f'U{k} {kind}: {label}'})
            more += 3 * fps
        clean = seconds - front - 3 * len(rows)

        def at(t):                                           # a finished second as a clean frame
            return int((t - front) * fps) - sum(3 * fps for x in rows if x['f'] + front * fps < t * fps)
        tl = {'fps': '25/1', 'duration': clean, 'width': 1920, 'height': 1080, 'markers': [], 'media': {}, 'stops': rows,
              'cold_open': {'len_f': 9 * fps, 'break': {'len_f': 1 * fps}},
              'tracks': {'V1': [{'rec_f': 0, 'len_f': int(clean * fps)}], 'V2': [], 'A2': [],
                         'V6': [{'rec_f': at(t), 'len_f': 2 * fps, 'kind': 'graphic', 'fun': 'joke', 'label': f'J{k} joke: {x}'} for k, (t, x) in enumerate(jokes)]}}
        save_json(p / 'timeline.json', tl)
        save_json(p / 'project.json', {'name': name, 'genre': genre, 'video_name': f'The video {name}'})
        self.assertAlmostEqual(vw.length(p), seconds, places=2)
        return p

    def read(self, c, pdir=None):
        with mock.patch.object(vw, 'comments', return_value=({}, [])):
            d, why, _ = vw.look(pdir or self.pdir, [post([c], project=(pdir or self.pdir).name)])
        self.assertIsNone(why)
        return d


class WhichVideo(Lanka):
    def test_the_right_one(self):
        other = post(number=90, project='panchvati', title='x', seconds=500.0)
        self.assertEqual(vw.find(self.pdir, [other, post()])[0]['post'], 81)                                          # by its project
        self.assertEqual(vw.find(self.pdir, [other, post(project='all of December', title='the video LANKA')])[0]['post'], 81)      # by its title
        self.assertEqual(vw.find(self.pdir, [other, post(project='all of December', seconds=S + 0.03)])[0]['post'], 81)            # by its length alone

    def test_two_as_long_are_never_guessed(self):
        two = [post(number=n, project='all of December') for n in (81, 83)]
        got, why = vw.find(self.pdir, two)
        self.assertIsNone(got)
        self.assertIn('--post (81, 83)', why)
        self.assertEqual(vw.find(self.pdir, two, 83)[0]['post'], 83)

    def test_another_cut_gives_no_answer(self):
        got, why = vw.find(self.pdir, [post(seconds=S - 12)])
        self.assertIsNone(got)
        self.assertIn('another cut', why)
        self.assertIsNone(vw.find(self.pdir, [post(seconds=S - 12)], 81)[0])                                            # (his number doesn't change that)
        self.assertFalse(vw.folder(self.pdir).exists())

    def test_not_posted(self):
        self.assertIn('has not posted', vw.find(self.pdir, [post(project='panchvati', seconds=400.0)])[1])

    def test_his_number_is_remembered(self):
        two = [post([curve()], number=n, project='all of December') for n in (81, 83)]
        with mock.patch.object(vw, 'comments', return_value=({}, [])):
            vw.look(self.pdir, two, 83)
            self.assertEqual(vw.look(self.pdir, two)[0]['post'], 83)


class Moments(Lanka):
    def test_a_joke_they_went_back_to_and_a_part_where_they_left(self):
        d = self.read(curve(bumps={50: 0.25}, stops={70: 5}))
        self.assertEqual((d['good'][0]['t'], d['good'][0]['clear']), (300.0, True))
        self.assertIn('a frozen picture ("Kumbhakarna so raha hai")', d['good'][0]['what'])
        self.assertIn('25 % more people than around it', d['good'][0]['say'])
        self.assertEqual((d['weak'][0]['t'], d['weak'][0]['clear']), (420.0, True))
        self.assertIn('stopped watching here', d['weak'][0]['say'])
        self.assertEqual([r['clear'] for r in d['good'][1:]], [False] * len(d['good'][1:]))                             # the rest of the list is honest

    def test_a_part_they_jumped_over(self):
        d = self.read(curve(bumps={40: -0.2}))
        self.assertEqual((d['weak'][0]['t'], d['weak'][0]['clear']), (240.0, True))
        self.assertIn('skipped it', d['weak'][0]['say'])

    def test_nothing_but_the_slow_fall_is_chance(self):
        clear = 0
        for seed in range(40):
            m = vw.measure(curve(seed=seed))
            clear += int(np.nansum(m['back'] >= vw.CLEAR) + np.nansum(m['gone'] >= vw.CLEAR))
        self.assertLess(clear / 40, 0.3)                                                                                   # (180 numbers a video: less than one false alarm in three videos)
        self.assertTrue(all('could be chance' in vw.moment(r) for r in self.read(curve(seed=3))['good'] if not r['clear']))

    def test_few_people_need_a_larger_bump(self):
        few, many = (vw.measure(curve(bumps={50: 0.08}, plays=n))['back'][50] for n in (1_100, 50_000))
        self.assertLess(few, vw.CLEAR)
        self.assertGreater(many, vw.CLEAR)

    def test_two_jokes_in_one_point_share_it(self):
        p = self.video('setu', stops=((301, 'meme', 'Vanar sena'),), jokes=((304.2, 'Pul ka budget: 0'),))
        d = self.read(curve(bumps={50: 0.3}), p)
        self.assertIn('2 things so close together that they share a number', d['good'][0]['what'])
        self.assertIn('Vanar sena', d['good'][0]['what'])
        self.assertNotIn('meme', d['things'])                                                                              # neither gets it
        self.assertNotIn('joke', d['things'])

    def test_the_opening_and_the_scenes(self):
        d = self.read(curve())
        self.assertEqual(d['opening']['to'], 10.0)                                                                         # the opening and the beep
        self.assertAlmostEqual(d['opening']['left'], 0.83, delta=0.02)
        self.assertEqual(d['opening']['better_than'], 62)
        self.assertEqual([r['name'] for r in d['scenes']][:2], ['minute 1', 'minute 2'])
        with mock.patch.object(posting, 'texts', return_value=({'chapters': [[0, 'The sea'], [280.0, 'The giant wakes up']]}, [])):
            d = self.read(curve(bumps={50: 0.25}))
        self.assertIn('in "The giant wakes up"', d['good'][0]['what'])

    def test_a_curve_without_its_other_lists(self):
        c = curve(bumps={50: 0.25})
        for k in ('seen', 'stopped', 'relative'):
            del c[k]
        d = self.read(c)
        self.assertEqual(d['good'][0]['t'], 300.0)
        self.assertIsNone(d['opening']['better_than'])


class TooFew(Lanka):
    def test_it_is_shown_and_nothing_is_learned(self):
        few = post([{'points': 0, 'plays': 0, 'note': 'not enough viewers yet', 'taken': 'x', 'age_days': 3}], plays=3)
        d, why, _ = vw.look(self.pdir, [few])
        self.assertIsNone(why)
        self.assertIn('3 plays so far; watched 41 % on average; too few to tell', vw.head(d))
        self.assertNotIn('things', d)
        self.assertFalse(library.path().exists() if hasattr(library, 'path') else False)
        self.assertIn('too few to tell', vw.page(self.pdir)['head'])
        self.assertEqual(vw.page(self.pdir)['good'], [])
        self.assertIn('too few to tell', (vw.folder(self.pdir) / 'viewers.md').read_text(encoding='utf-8'))

    def test_a_failed_or_missing_reading_says_so(self):
        self.assertIn('tries again', vw.too_few(post([{'error': 'YouTube says 500'}]))['why'])
        self.assertIn('nothing was read yet', vw.too_few(post())['why'])

    def test_an_older_whole_curve_counts(self):
        c = curve()
        self.assertIs(vw.curve_of(post([c, {'error': 'x'}])), c)


class Together(Lanka):
    def three(self, n=3, good=True, places=8, genre='gaming'):
        """n videos in which the freezes are watched again (or are not), beside memes that are not."""
        for k in range(n):
            r = random.Random(100 + k)
            spots = [6 * p + 1 for p in r.sample(range(6, 90, 3), 2 * places)]
            p = self.video(f'part-{k}', [(t, 'freeze', 'Hanuman') for t in spots[:places]] + [(t, 'meme', 'Ravan') for t in spots[places:]], genre=genre)
            self.read(curve(bumps={int(t // 6): 0.15 for t in (spots[:places] if good else ())}, seed=k), p)

    def found(self):
        with library.connect() as con:
            return vw.patterns(con)

    def test_two_videos_are_no_pattern(self):
        self.three(2)
        self.assertEqual(self.found(), [])

    def test_three_that_say_the_same(self):
        self.three(3)
        self.assertEqual([(p['thing'], p['side'], len(p['videos']), p['places']) for p in self.found()], [('freeze', 'back', 3, 24)])

    def test_three_that_say_nothing(self):
        self.three(4, good=False)
        self.assertEqual(self.found(), [])

    def test_read_again_counts_once(self):
        self.three(3)
        self.read(curve(taken='2027-01-20T10:00:00Z'), self.out / 'part-0')
        with library.connect() as con:
            self.assertEqual(con.execute("SELECT COUNT(DISTINCT taken), COUNT(*) FROM viewers WHERE project = 'part-0'").fetchone()[0], 1)

    def test_only_his_yes_makes_a_rule(self):
        self.three(3)
        self.assertEqual(vw.lines(self.pdir), [])                                                                          # offered, not followed
        got, _ = rulefacts.offers()
        mine = next(o for o in got if o.get('detail') == 'freeze:back')
        self.assertIn('go back to frozen pictures', mine['text'])
        self.assertIn('Yes or no?', '\n'.join(rulefacts._offer_lines(got, 0)))
        num = rulefacts.accept(mine['key'])
        self.assertIn('frozen pictures', (self.tmp / 'rules.md').read_text(encoding='utf-8'))
        self.assertNotIn('freeze:back', [o.get('detail') for o in rulefacts.offers()[0]])                                  # not offered twice
        L = vw.lines(self.pdir)
        self.assertIn('WHAT YOUR VIEWERS DID', L[0])
        self.assertIn(f'R{num}: ', L[1])
        self.assertIn('3 videos, 24 places', L[1])
        self.assertEqual(vw.lines(self.video('ayodhya', genre='review')), [])                                              # another kind of video
        self.assertIn('no kind of mistake', rulefacts.report())
        self.cfg = {'learn_viewers': False}
        self.assertEqual(vw.lines(self.pdir), [])

    def test_his_no_is_remembered(self):
        self.three(3)
        rulefacts.decline(next(o for o in rulefacts.offers()[0] if o.get('detail') == 'freeze:back')['key'])
        self.assertNotIn('freeze:back', [o.get('detail') for o in rulefacts.offers()[0]])
        self.assertEqual(vw.lines(self.pdir), [])

    def test_a_made_up_video_never_reaches_his_library(self):
        with mock.patch.object(library, 'is_main', lambda: True), mock.patch.object(library, 'connect', side_effect=AssertionError('his library was opened')):
            self.read(curve())
            self.assertEqual(vw.lines(self.pdir), [])


class Comments(Lanka):
    SAID = [{'author_id': 'UCvibhishan', 'author': '@vibhishan', 'text': '5:01 gada ghuma di @mandodari 😂'}, {'author_id': 'UCnal', 'author': '@nal', 'text': 'bhai 5:01'},
            {'author_id': 'UCneel', 'author': '@neel', 'author_is_uploader': True, 'text': '2:00 dekho'}, {'author_id': 'UCx', 'author': '@x', 'text': 'nice'}]

    def test_how_many_never_who(self):
        self.asked.side_effect = None
        self.asked.return_value = types.SimpleNamespace(stdout=json.dumps({'comments': self.SAID}), stderr='', returncode=0)
        d, _, said = vw.look(self.pdir, [post([curve()])])
        self.assertEqual(d['named'], {301: 2})
        self.assertEqual([t for t, _ in said], [301, 301])
        kept = ''.join(f.read_text(encoding='utf-8') for f in vw.folder(self.pdir).iterdir()) + ''.join(x for _, x in said)
        for x in ('vibhishan', 'mandodari', 'UC', '@nal'):
            self.assertNotIn(x, kept)
        self.assertNotIn('gada', ''.join(f.read_text(encoding='utf-8') for f in vw.folder(self.pdir).iterdir()))
        self.assertIn('5:01 (2 people)', (vw.folder(self.pdir) / 'viewers.md').read_text(encoding='utf-8'))

    def test_a_site_that_refuses_costs_nothing_else(self):
        self.assertTrue(vw.look(self.pdir, [post([curve(bumps={50: 0.25})])])[0]['good'][0]['clear'])


class ByItself(Lanka):
    def setUp(self):
        super().setUp()
        self.posts = [post([curve(bumps={50: 0.25})])]
        self.enterContext(mock.patch.object(posting, 'postkaro_app', lambda: {'path': str(self.tmp)}))
        self.calls = self.enterContext(mock.patch.object(vw, 'ask', side_effect=lambda: (self.posts, None)))
        self.enterContext(mock.patch.object(vw, 'comments', return_value=({}, [])))

    def tomorrow(self):
        save_json(self.tmp / 'cache' / 'viewers.json', {'asked': '2026-01-01'})

    def test_once_a_day_and_each_curve_once(self):
        self.assertIn('lanka: new numbers from its viewers: 20,000 plays', vw.news()[0])
        self.assertEqual((vw.news(), self.calls.call_count), ([], 1))
        self.tomorrow()
        self.assertEqual((vw.news(), self.calls.call_count), ([], 2))                                                      # nothing new
        self.tomorrow()
        self.posts = [post([curve(), curve(taken='2027-01-20T10:00:00Z')])]
        self.assertEqual(len(vw.news()), 1)

    def test_quiet_without_viewers_or_switched_off(self):
        self.posts = [post([{'points': 0, 'note': 'not enough viewers yet'}])]
        self.assertEqual(vw.news(), [])
        self.assertFalse(vw.folder(self.pdir).exists())
        self.tomorrow()
        self.cfg = {'learn_viewers': False}
        self.assertEqual((vw.news(), self.calls.call_count), ([], 1))

    def test_without_postkaro(self):
        with mock.patch.object(posting, 'postkaro_app', lambda: None):
            self.assertEqual(vw.news(), [])


class ThePage(Lanka):
    def test_the_watch_page_shows_it_and_only_then(self):
        (self.pdir / 'preview.mp4').write_bytes(b'0123456789')
        with mock.patch.object(watchpage, 'OUTPUT', self.out), mock.patch.object(watchpage, 'poster', lambda p: None), mock.patch.object(watchpage, 'card_pictures', lambda p: None):
            before, mark = watchpage.page([self.pdir]), watchpage.state([self.pdir])
            self.assertNotIn('your viewers', before)
            self.read(curve(bumps={50: 0.25}))
            after = watchpage.page([self.pdir])
            self.assertIn('What your viewers did', after)
            self.assertIn('data-t="300.00"', after)
            self.assertNotEqual(watchpage.state([self.pdir]), mark)                                                        # an open page offers to show it
            self.cfg = {'learn_viewers': False}
            self.assertEqual((watchpage.page([self.pdir]), watchpage.state([self.pdir])), (before, mark))                  # the way back, letter by letter

    def test_the_command(self):
        def run(*args, posts=None):
            with mock.patch.object(sys, 'argv', ['x', *args]), mock.patch.object(vw, 'ask', return_value=(posts, None)), mock.patch.object(vw, 'comments', return_value=({}, [])), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                code = vw.main()
            return code, out.getvalue()
        code, text = run('lanka', posts=[post([curve(bumps={50: 0.25})])])
        self.assertEqual(code, 0)
        self.assertIn('**5:00** A frozen picture ("Kumbhakarna so raha hai")', text)
        self.assertIn('20,000 plays: can be read  (lanka)', run(posts=[post([curve()])])[1])
        self.assertEqual(run('lanka', posts=[])[0], 1)
        self.cfg = {'learn_viewers': False}
        self.assertIn('switched off', run('lanka')[1])


class Asking(unittest.TestCase):
    def test_what_postkaro_says(self):
        with tempfile.TemporaryDirectory(prefix='editkaro-viewers-') as tmp:
            long_, short_, elsewhere = post(), {**post(number=5), 'duration': 40}, {**post(number=6), 'platform': 'facebook'}
            answer = types.SimpleNamespace(stdout='a line before\n' + json.dumps({'posts': [long_, short_, elsewhere], 'gaps': []}) + '\n', stderr='', returncode=0)
            with mock.patch.object(posting, 'postkaro_app', lambda: {'path': tmp}), mock.patch.object(vw.subprocess, 'run', return_value=answer) as run:
                self.assertEqual([p['post'] for p in vw.ask()[0]], [81])
                self.assertEqual(run.call_args[0][0][-3:], ['stats', '--json', '--curves'])
                answer.stdout = 'usage: run.py'
                self.assertIn('0.21', vw.ask()[1])
            with mock.patch.object(posting, 'postkaro_app', lambda: None):
                self.assertIn('not installed', vw.ask()[1])

    def test_the_setting_is_there(self):
        self.assertIs(common.DEFAULTS['learn_viewers'] if hasattr(common, 'DEFAULTS') else True, True)
        self.assertIn('viewers.news()', Path(final.__file__).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
