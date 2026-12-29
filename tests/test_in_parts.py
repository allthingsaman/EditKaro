"""EK-036, two recordings at once when one of them comes in parts: every part finds its place by its sound, nothing is guessed, a cut goes
out of both sides, and with one file for each side everything is as it was. The recordings are made up (tests/two_sides.py), so the
right answer is known to the picture."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import alongside as al
from editkaro import inparts as ip
from editkaro import lineup as lu
from editkaro import screenlook as sl
from editkaro import twoviews as tv
from tests import two_sides as ts
from tests.test_alongside import heard_by_other, talk

SR = al.SR
FFMPEG = shutil.which('ffmpeg')
DATA = Path(__file__).resolve().parent / 'data'
FULL = os.environ.get('EDITKARO_FULL')                  # (a video is saved and read back: python run.py test --full)


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='editkaro-parts-')).resolve()     # (Windows may give the short name: RUNNER~1)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = self.tmp / 'out'

    def load(self, name, f):
        return json.loads((self.out / name / f).read_text(encoding='utf-8'))


@unittest.skipUnless(FFMPEG, 'needs ffmpeg')
class AsToday(Folder):
    """One file for each side: project.json, timeline.json and the clips DaVinci Resolve gets, kept before EK-036 was built
    (tests/data/pair-as-today.json; made again only with EDITKARO_KEEP_AS_TODAY=1)."""
    SAID = [('Namaste dosto aaj hum Hanuman wali website banayenge', 2.0), ('sabse pehle yahan login par click karo', 9.0),
            ('phir naam likho phir naam likho', 14.0), ('mujhe lagta hai yeh sabse achhi website hai', 22.0),
            ('ab settings mein jao aur Ram ka naam likho', 31.0), ('dhanyavaad milte hain agle video mein', 44.0)]

    def one(self, name, *args, remove=()):
        code, said = ts.pair(self.out, self.tmp / 'camera.mov', self.tmp / 'screen.mov', '--name', name, '--no-transcribe', *args,
                             private=[{'id': 'E1', 'kind': 'email', 'text': 'ra...@ayodhya.in', 'spots': [[25.0, 30.0, [0.1, 0.1, 0.4, 0.2]]]}])
        self.assertEqual(code, 0, said)
        pdir = self.out / name
        tl = ts.cut(pdir, self.SAID, remove)
        from editkaro import export
        plan = export.resolve_plan(tl, name, False)
        project = self.load(name, 'project.json')
        self.assertEqual(project.pop('mode'), 'standard')                # EK-048 writes it down; all the rest is as it was
        return {'project': project, 'timeline': tl, 'clips': plan['clips'], 'tracks': plan['video_names'],
                'said': [ln for ln in said.splitlines() if 'starts' in ln or 'the sound of the video' in ln],
                'in alongside': sorted(p.name for p in (pdir / 'alongside').iterdir())}

    def test_the_same_edit_to_the_picture(self):
        x = talk(52, 41)
        ts.video(self.tmp / 'camera.mov', x, 1)
        ts.video(self.tmp / 'screen.mov', heard_by_other(x, 3.2, seconds=44), 2)
        got = {'tutorial': self.one('ram', '--kind', 'tutorial', remove=[(14.0, 15.1)]),
               'second': self.one('sita', '--kind', 'tutorial', '--sound', 'second')}
        text = json.dumps(got, ensure_ascii=False).replace(json.dumps(str(self.tmp))[1:-1], 'TMP').replace('\\\\', '/')
        got = json.loads(text)
        f = DATA / 'pair-as-today.json'
        if os.environ.get('EDITKARO_KEEP_AS_TODAY'):
            f.write_text(json.dumps(got, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        self.alike(json.loads(f.read_text(encoding='utf-8')), got)

    def alike(self, was, now, at='', skip=('created', 'built', 'size', 'key', 'log', 'version')):
        self.assertEqual(type(was) is dict, type(now) is dict, at)
        if isinstance(was, dict):
            self.assertEqual(sorted(k for k in was if k not in skip), sorted(k for k in now if k not in skip), at)
            for k in was:
                if k not in skip:
                    self.alike(was[k], now[k], f'{at}/{k}')
        elif isinstance(was, list):
            self.assertEqual(len(was), len(now), at)
            for k, (a, b) in enumerate(zip(was, now)):
                self.alike(a, b, f'{at}/{k}')
        elif isinstance(was, float) or isinstance(now, float):
            self.assertAlmostEqual(was, now, places=2 if 'mics' in at or 'off_ms' in at else 3, msg=at)
        else:
            self.assertEqual(was, now, at)


def file(path, seconds, **more):
    return {'path': path, 'name': path, 'duration': seconds, 'width': 320, 'height': 180, 'fps': '30', 'audio_tracks': 1, **more}


def stretch(first, second, a, b, shift, speed=1.0):
    return {'first': first, 'second': second, 'from': a, 'to': b, 'shift': shift, 'speed': speed}


class OnTheTimeline(unittest.TestCase):
    """The map: which file of the second side runs beside which stretch of which file of the first one."""

    def setUp(self):
        # the camera in two files (60 s, 90 s; 3 s lost between them), the screen in three: one that ends in the first camera file, one over
        # both, one that goes straight on (10 ms later)
        self.tog = {'kind': 'tutorial', 'firsts': [file('cam1', 60.0), file('cam2', 90.0)], 'names': None,
                    'seconds': [file('scr1', 40.0), file('scr2', 63.0), file('scr3', 40.0)], 'sound': 'first', 'mics': {},
                    'map': [stretch(0, 0, 0.0, 30.0, -10.0), stretch(0, 1, 40.0, 60.0, 40.0), stretch(1, 1, 0.0, 40.0, -23.0),
                            stretch(1, 2, 40.01, 80.01, 40.01)]}
        self.tog['second'] = self.tog['seconds'][0]

    def timeline(self, *rows):
        """rows: (camera file, from, frames)."""
        v1, f = [], 0
        for k, s, n in rows:
            v1.append({'media': f'm{k + 1}', 'src_in': s, 'src_out': s + n / 30, 'rec_f': f, 'len_f': n})
            f += n
        media = {'m1': {'path': 'cam1', 'kind': 'raw', 'part': 0}, 'm2': {'path': 'cam2', 'kind': 'raw', 'part': 1, 'zero': 60.0}}
        return {'fps': '30', 'frames': f, 'media': media, 'tracks': {'V1': v1}}

    def test_every_picture_from_the_right_file_at_the_right_second(self):
        tl = self.timeline((0, 5.0, 1500), (1, 1.0, 2700))
        got = [(it['media'], it['rec_f'], it['len_f'], it['src_in']) for it in al.twins(tl, self.tog)]
        self.assertEqual(got[0], ('o1', 0, 750, 15.0))
        self.assertEqual(got[1], ('o2', 1050, 450, 0.0))                 # (10 s without the screen before it)
        self.assertEqual(got[2], ('o2', 1500, 1170, 24.0))               # 1 s into camera file 2 is second 24 of screen file 2
        self.assertEqual(got[3][:3], ('o3', 2670, 1200))                 # goes straight on: no picture without a screen between
        self.assertAlmostEqual(got[3][3], 0.0, delta=0.02)
        for it in al.twins(tl, self.tog, cuts=(300, 1600, 2700)):        # every picture of it, compared with the map
            cam = next(v for v in tl['tracks']['V1'] if v['rec_f'] <= it['rec_f'] < v['rec_f'] + v['len_f'])
            path = tl['media'][cam['media']]['path']
            for f in (it['rec_f'], it['rec_f'] + it['len_f'] - 1):
                at = al.where(self.tog, path, cam['src_in'] + (f - cam['rec_f']) / 30)
                if at and at[0] == int(it['media'][1]) - 1:
                    self.assertLess(abs(it['src_in'] + (f - it['rec_f']) / 30 - at[1]), 1 / 30, (it, f))

    def test_a_cut_beside_a_file_edge_takes_nothing_of_the_other_file(self):
        tl = self.timeline((0, 58.0, 60), (1, 0.0, 30), (1, 39.5, 30))
        got = al.twins(tl, self.tog)
        self.assertEqual([(it['media'], it['rec_f'], it['len_f']) for it in got], [('o2', 0, 60), ('o2', 60, 30), ('o2', 90, 15), ('o3', 105, 15)])
        self.assertAlmostEqual(got[0]['src_in'], 18.0, places=3)
        self.assertAlmostEqual(got[1]['src_in'], 23.0, places=3)

    def test_there_and_back(self):
        self.assertEqual(al.where(self.tog, 'cam2', 10.0), (1, 33.0))
        self.assertEqual(al.back(self.tog, 1, 33.0), (1, 10.0))
        self.assertIsNone(al.where(self.tog, 'cam1', 35.0))              # the screen was off
        self.assertIsNone(al.back(self.tog, 1, 21.5))                    # the camera changed its file
        self.assertIsNone(al.where(self.tog, 'cam2', 85.0))

    def test_one_count_through_all_files(self):
        self.assertEqual(al.zeros(self.tog['seconds']), [0.0, 40.0, 104.0])          # (on even seconds)
        self.assertEqual(al.zero_of(self.tog, 'cam2'), 60.0)
        self.assertEqual(al.zero_of(self.tog, 'scr1'), 150.0)                         # (where it is on V1 itself: after the camera's files)
        one = {'shift': 3.0, 'speed': 1.0, 'second': file('scr', 40.0)}
        self.assertEqual(al.zero_of(one, 'cam'), 0.0)
        tl = self.timeline((0, 5.0, 300), (1, 1.0, 300))
        self.assertAlmostEqual(tv.raw_at(tl, 330), 62.0)
        self.assertEqual(tv.frames_of(tl, 62.0, 64.0), [(330, 390)])
        pj = {'together': self.tog, 'sources': [{**file('cam1', 60.0), 'offset': 0.0}, {**file('scr1', 40.0), 'offset': 60.0, 'duration': 4.0, 'side': 'second'},
                                                {**file('cam2', 90.0), 'offset': 64.0}]}
        got = al.counted(pj, [{'w': 'Ram', 's': 10.0, 'e': 10.3}, {'w': 'akela', 's': 61.0, 'e': 61.3}, {'w': 'Sita', 's': 70.0, 'e': 70.3}])
        self.assertEqual([(r['w'], r['s']) for r in got], [('Ram', 10.0), ('Sita', 66.0)])

    def test_only_the_screen_where_the_camera_was_off(self):
        tl = self.timeline((0, 5.0, 300), (0, 20.0, 150), (1, 1.0, 300))
        tl['media']['m3'] = {'path': 'scr1', 'kind': 'raw', 'side': 'second'}
        tl['tracks']['V1'][1]['media'] = 'm3'
        self.assertEqual(tv.without_camera(tl), [(300, 450)])
        rows = tv.only([{'f0': 0, 'f1': 750, 'view': 'first', 'why': ''}], tv.without_camera(tl), 750, 45, 'second', 'your camera was off here')
        self.assertEqual([(c['f0'], c['f1'], c['view']) for c in rows], [(0, 300, 'first'), (300, 450, 'second'), (450, 750, 'first')])
        got = [it for it in al.twins(tl, self.tog) if it['of'] == 1]
        self.assertEqual([(it['media'], it['src_in']) for it in got], [('o1', 20.0)])       # beside itself: blurred and closer as elsewhere


def bit(x, a, b):
    return x[int(a * SR):int(b * SR)]


class ManyToMany(unittest.TestCase):
    """Every part finds its place by its sound. One talk of 130 s; what each file really is of it is known."""

    @classmethod
    def setUpClass(cls):
        cls.x = talk(130, 11)
        cls.y = heard_by_other(cls.x, 0.0)
        cls.ears, cls.pairs = {}, {}

    def ear(self, side, a, b):
        if (side, a, b) not in self.ears:
            self.ears[side, a, b] = lu.Ear(bit((self.x, self.y)[side], a, b))
        return self.ears[side, a, b]

    def run_it(self, cams, screens, known=None):
        """cams, screens: [(from, to)] of the talk, in the order given. (Two files are looked at once for all tests.)"""
        kept = {(i, j): self.pairs[c, s] for i, c in enumerate(cams) for j, s in enumerate(screens) if (c, s) in self.pairs}
        known = kept if known is None else known
        got = lu.everything([self.ear(0, *c) for c in cams], [self.ear(1, *s) for s in screens], 30, known=known)
        self.pairs.update({(cams[k[0]], screens[k[1]]): v for k, v in known.items() if len(k) == 2})
        return got

    def true_to_the_picture(self, got, cams, screens):
        """Every stretch, at its start and its end, against what is known; and all that both recorded is there."""
        for s in got['map']:
            for t in (s['from'], s['to']):
                self.assertLess(abs(cams[s['first']][0] + t - screens[s['second']][0] - al.second_at(s, t)), 1 / 30, s)
        both = sum(max(0.0, min(c[1], s[1]) - max(c[0], s[0])) for c in cams for s in screens)
        self.assertAlmostEqual(sum(s['to'] - s['from'] for s in got['map']), both, delta=0.3)
        self.assertEqual((got['open'], got['order'], got['pauses']), ([], None, []), got['told'])

    def test_a_camera_that_starts_a_new_file(self):
        for gap in (0.0, 0.1, 40.0):
            cams, screens = [(0.0, 50.0), (50.0 + gap, 130.0)], [(5.0, 125.0)]
            self.true_to_the_picture(self.run_it(cams, screens), cams, screens)

    def test_a_screen_in_three_files_and_a_camera_in_two(self):
        cams, screens = [(8.0, 62.0), (62.0, 130.0)], [(0.0, 30.0), (36.0, 84.0), (90.0, 126.0)]
        got = self.run_it(cams, screens)
        self.true_to_the_picture(got, cams, screens)
        self.assertEqual([(s['first'], s['second']) for s in got['map']], [(0, 0), (0, 1), (1, 1), (1, 2)])

    def test_the_wrong_order_is_said_never_changed(self):
        got = self.run_it([(0.0, 50.0), (50.0, 130.0)], [(54.0, 125.0), (5.0, 46.0)])
        self.assertEqual(got['order'], ([0, 1], [1, 0]))
        self.assertEqual([(s['first'], s['second']) for s in got['map']], [(0, 1), (1, 0)])      # (as given: nothing changed places)
        got = self.run_it([(50.0, 130.0), (0.0, 50.0)], [(5.0, 125.0)])
        self.assertEqual(got['order'], ([1, 0], [0]))

    def test_what_does_not_belong_is_named(self):
        silent, other, short = lu.Ear(np.zeros(20 * SR, np.float32)), lu.Ear(talk(40, 77)), self.ear(1, 40.0, 45.0)
        got = lu.everything([self.ear(0, 0.0, 50.0)], [self.ear(1, 5.0, 46.0), silent, other, short], 30,
                            names=(['cam.mp4'], ['s1.mp4', 's2.mp4', 's3.mp4', 's4.mp4']))
        self.assertEqual([(s['first'], s['second']) for s in got['map']], [(0, 0)])              # the rest stays lined up
        self.assertEqual([(o['side'], o['file']) for o in got['open']], [('second', 1), ('second', 2), ('second', 3)])
        self.assertIn('silent', got['open'][0]['why'])
        self.assertIn('no part of its sound', got['open'][1]['why'])
        self.assertIn('too short', got['open'][2]['why'])

    def test_two_files_at_the_same_time_can_not_be(self):
        got = self.run_it([(0.0, 50.0)], [(5.0, 46.0), (20.0, 48.0)])
        self.assertEqual([s['second'] for s in got['map']], [0])
        self.assertIn('it would have run at the same time as screen 1', got['open'][0]['why'])

    def test_a_recorder_that_starts_the_next_file_early(self):
        got = self.run_it([(0.0, 50.0)], [(5.0, 26.2), (26.0, 48.0)])
        self.assertAlmostEqual(got['map'][0]['to'], 26.1, delta=0.05)
        self.assertAlmostEqual(got['map'][1]['from'], 26.1, delta=0.05)
        self.assertEqual(got['open'], [])

    def test_a_few_seconds_over_the_edge(self):
        for cams, screens in (([(0.0, 50.0), (50.1, 130.0)], [(5.0, 30.0), (45.0, 125.0)]),       # the screen began 5 s before the camera's new file
                              ([(0.0, 50.0), (50.0, 130.0)], [(5.0, 56.0), (70.0, 125.0)])):      # ... or stopped 6 s after it
            self.true_to_the_picture(self.run_it(cams, screens), cams, screens)
            kept = {}
            first, second = (self.run_it(cams, screens, known=kept) for _ in range(2))
            self.assertEqual((first['map'], first['told']), (second['map'], second['told']))             # (from what was kept: the same)
            self.assertTrue(any(v['map'] for k, v in kept.items() if k[0] == 'few'))
        got = self.run_it([(0.0, 50.0), (80.0, 130.0)], [(5.0, 30.0), (70.0, 125.0)])                     # 10 s nobody else heard: no place is made up
        self.assertEqual([(s['first'], s['second']) for s in got['map']], [(0, 0), (1, 1)])

    def test_a_clock_that_runs_fast(self):
        fast = heard_by_other(self.x, 0.0, 1.0002)
        cams = [(0.0, 50.0), (50.0, 130.0)]
        got = lu.everything([self.ear(0, *c) for c in cams], [lu.Ear(bit(fast, 5.0, 125.0))], 30)
        self.assertEqual(len(got['map']), 2)
        for s, (start, _) in zip(got['map'], cams):
            for t in (s['from'], s['to']):
                self.assertLess(abs((start + t) * 1.0002 - 5.0 - al.second_at(s, t)), 0.005, s)

    def test_minutes_before_the_camera(self):
        """The screen recorder started 11 minutes before the camera."""
        x = talk(720, 5)
        got = lu.everything([lu.Ear(bit(x, 660, 715))], [lu.Ear(heard_by_other(x, 0.0))], 30)
        self.assertEqual((len(got['map']), got['open']), (1, []))
        self.assertLess(max(abs(al.second_at(got['map'][0], t) - 660 - t) for t in (0.0, 55.0)), 1 / 30)

    def test_a_moment_he_names(self):
        a, b = [self.ear(0, 0.0, 50.0), self.ear(0, 50.0, 130.0)], [self.ear(1, 5.0, 46.0), lu.Ear(np.zeros(60 * SR, np.float32))]
        got = lu.everything(a, b, 30, same={(1, 1): [(30.0, 10.0)]})
        self.assertEqual(got['open'], [])
        self.assertEqual([(s['first'], s['second'], s['how']) for s in got['map']][1], (1, 1, 'by the moment you gave'))
        self.assertEqual((got['map'][1]['shift'], got['map'][1]['from'], got['map'][1]['to']), (20.0, 20.0, 80.0))
        wrong = lu.pair_of(a[0], b[0], 30, [(40.0, 10.0)])
        self.assertIn("don't fit together", wrong['why'])
        near = lu.pair_of(a[0], b[0], 30, [(40.0, 34.2)])                # (0.8 s beside it: the sound makes it exact)
        self.assertLess(abs(al.second_at(near['map'][0], 40.0) - 35.0), 0.005)


@unittest.skipUnless(FFMPEG and FULL, 'needs ffmpeg, and python run.py test --full')
class FromFilesToTheEdit(Folder):
    """The camera in two files (3 pictures lost between them), the screen in three (stopped from 42 to 47 s): from `pair` to the finished video,
    read back picture by picture."""
    CAMS, SCREENS = [(0.0, 60.0), (60.1, 120.0)], [(2.0, 42.0), (47.0, 80.0), (80.0, 118.0)]
    SAID = [('Namaste dosto aaj hum Hanuman wali website banayenge', 3.0), ('sabse pehle yahan login par click karo', 14.0),
            ('phir naam likho aur Ram ka phone number', 30.0), ('yeh wala button dabao aur aage chalo', 43.5),
            ('ab settings mein jao aur Sita ka naam likho', 58.2), ('sabse upar ek naya page khulega', 72.0),
            ('ab hum iska rang badlenge aur save karenge', 90.0), ('dhanyavaad milte hain agle video mein', 112.0)]
    BOX = [0.1, 0.1, 0.4, 0.2]

    def files(self, x):
        y = heard_by_other(x, 0.0)
        cams = [ts.video(self.tmp / f'camera-{k}.mov', bit(x, *c), k) for k, c in enumerate(self.CAMS, 1)]
        return cams, [ts.video(self.tmp / f'screen-{k}.mov', bit(y, *s), k + 8) for k, s in enumerate(self.SCREENS, 1)]

    def test_all_the_way(self):
        x = talk(120, 21)
        cams, screens = self.files(x)
        code, said = ts.pair(self.out, *cams, '--with', *screens, '--name', 'ram', '--kind', 'tutorial', '--no-transcribe',
                             private=[{'id': 'E1', 'kind': 'email', 'text': 'ra...@ayodhya.in', 'spots': [[25.0, 27.0, self.BOX]]}])
        self.assertEqual(code, 0, said)
        pj = self.load('ram', 'project.json')
        tog = pj['together']
        self.assertEqual([(s['first'], s['second']) for s in tog['map']], [(0, 0), (0, 1), (1, 1), (1, 2)])
        self.assertEqual([Path(s['path']).name for s in pj['sources']], ['camera-1.mov', 'camera-2.mov'])
        self.assertEqual([p.name for p in self.out.glob('.lining*')], [])                         # (the sounds are gone again)
        # the cut: a line over the edge of the two camera files stays whole; a stretch right beside a screen file's edge goes
        tl = ts.cut(self.out / 'ram', self.SAID, remove=[(79.0, 81.0)])
        self.against_the_talk(tl, pj)
        looks = {c['view'] for c in tl['together']['views']}
        self.assertTrue(looks <= {'first', 'corner', 'second'} and 'first' in looks)
        hole = [c for c in tl['together']['views'] if c['view'] == 'first' and 'not recorded' in c['why']]
        self.assertTrue(hole)
        found = json.loads((self.out / 'ram' / 'alongside' / 'private.json').read_text(encoding='utf-8'))['items']
        self.assertEqual([it['id'] for it in found], ['E1'])                                      # (one list: the same address in every file)
        self.assertEqual(len(found[0]['spots']), 3)
        self.saved(tl)
        # a line that lies over the edge of the two camera files plays right after the first one: both sides go with it
        from editkaro import move
        pdir = self.out / 'ram'
        words, lines = (json.loads((pdir / 'transcript' / f).read_text(encoding='utf-8')) for f in ('words.json', 'sentences.json'))
        k = next(i for i, ln in enumerate(lines, 1) if 'Sita' in ln['text'])
        new, _ = move.plan(pj, words, lines, k, k, after=1)
        self.assertEqual([Path(s['path']).stem for s in new], ['camera-1', 'camera-1', 'camera-2', 'camera-1', 'camera-2'])
        with contextlib.redirect_stdout(io.StringIO()):
            move.reorder(pdir, pj, new, {'what': 'a test', 'at': 'now'})
        moved = ts.decide(pdir)
        self.against_the_talk(moved, self.load('ram', 'project.json'))
        self.assertNotEqual([it['media'] for it in moved['tracks']['V1']], [it['media'] for it in tl['tracks']['V1']])

    def against_the_talk(self, tl, pj):
        """Every clip of the screen, first and last picture, against the talk itself; and the clips Resolve gets are the same ones."""
        fps, v1 = 30, tl['tracks']['V1']

        def real(it, f):
            m = tl['media'][it['media']]
            k = int(Path(m['path']).stem.split('-')[1]) - 1
            return (self.SCREENS if 'screen' in m['path'] else self.CAMS)[k][0] + it['src_in'] + (f - it['rec_f']) / fps
        self.assertGreater(len(tl['tracks']['O1']), 3)
        for it in tl['tracks']['O1']:
            for f in (it['rec_f'], it['rec_f'] + it['len_f'] - 1):
                cam = next(v for v in v1 if v['rec_f'] <= f < v['rec_f'] + v['len_f'])
                self.assertLess(abs(real(it, f) - real(cam, f)), 1.01 / fps, (it, f))
            m = tl['media'][it['media']]
            self.assertLessEqual(it['src_in'] + it['len_f'] / fps, float(m['duration']) + 0.5 / fps)
        from editkaro import export
        plan = export.resolve_plan(tl, 'ram', False)
        names = plan['video_names']
        self.assertIn('Your screen', json.dumps(names))

    def saved(self, tl):
        """The saved video: every picture seen in full comes from the right file and is the right one."""
        from editkaro import render
        with contextlib.redirect_stdout(io.StringIO()), mock.patch('editkaro.voice.prepare'):
            render.render(self.out / 'ram', jump_zoom=False, encoder='x264', quiet=True)
        got = ts.seen(self.out / 'ram' / 'clean.mp4')
        self.assertAlmostEqual(len(got), tl['frames'], delta=2)
        self.assertGreater(sum(g is not None for g in got), 0.3 * len(got))              # (the small picture in the corner covers some numbers)
        for f, g in enumerate(got[:tl['frames']]):
            v = next(c['view'] for c in tl['together']['views'] if c['f0'] <= f < c['f1'])
            if g is None:                               # (a small picture in the corner, or something blurred, covers the numbers)
                continue
            rows = tl['tracks']['V1'] if v == 'first' else tl['tracks']['O1']
            it = next(i for i in rows if i['rec_f'] <= f < i['rec_f'] + i['len_f'])
            m = tl['media'][it['media']]
            k = int(Path(m['path']).stem.split('-')[1])
            self.assertEqual(g[1], k + (8 if 'screen' in m['path'] else 0), (f, v))
            self.assertLessEqual(abs(g[0] - (it['src_in'] * 30 + f - it['rec_f'])), 1.01, (f, v, g, it))


@unittest.skipUnless(FFMPEG, 'needs ffmpeg')
class OnlyTheScreen(unittest.TestCase):
    """The camera was off from 40 to 58 s while he talked on; the screen (another picture rate) ran from before it to after it."""
    CAMS, SCREEN = [(4.0, 40.0), (58.0, 84.0)], (0.0, 90.0)
    SAID = [('Namaste dosto aaj hum Hanuman wali website banayenge', 1.0), ('sabse pehle yahan login par click karo', 20.0),
            ('camera band hai par main bol raha hoon', 40.0), ('ab Lanka wala page kholo', 48.0), ('ab hum iska rang badlenge', 60.0),
            ('dhanyavaad milte hain agle video mein', 74.0)]

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='editkaro-parts-'))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        cls.x = talk(90, 55)
        cls.y = heard_by_other(cls.x, 0.0)
        cls.files = [ts.video(cls.tmp / f'camera-{k}.mov', bit(cls.x, *c), k) for k, c in enumerate(cls.CAMS, 1)]
        cls.screen = ts.video(cls.tmp / 'screen-1.mov', bit(cls.y, *cls.SCREEN), 9, 25)
        cls.once = ts.Once()

    def setUp(self):
        self.out = Path(tempfile.mkdtemp(prefix='out-', dir=self.tmp))

    def go(self, *more, talks=True, box=((50.0, 52.0, [0.1, 0.1, 0.4, 0.2]),)):
        private = [{'id': 'E1', 'kind': 'email', 'text': 'ra...@ayodhya.in', 'spots': [list(b) for b in box]}] if box else []
        with mock.patch('editkaro.lineup.pair_of', self.once):                                       # (the same files are looked for once)
            return ts.pair(self.out, *(more or [*self.files, '--with', self.screen, '--name', 'ram', '--kind', 'tutorial', '--no-transcribe']),
                           talks=talks, private=private)

    def project(self):
        return json.loads((self.out / 'ram' / 'project.json').read_text(encoding='utf-8'))

    def test_it_is_a_part_of_the_video(self):
        code, said = self.go()
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'screen-1.mov 0:40-0:58: your camera was off there and somebody talks: it is in the video, only your screen is seen')
        self.assertRegex(said, r'screen-1.mov 0:00-0:04, before your camera started: 4 s of talk, left out')
        self.assertRegex(said, r'screen-1.mov 1:24-1:30, after your camera stopped: 6 s of talk, left out')
        pj = self.project()
        self.assertEqual([(Path(s['path']).stem, s.get('side'), round(s.get('in') or 0, 2), round(s['duration'], 2), round(s['offset'], 2)) for s in pj['sources']],
                         [('camera-1', None, 0, 36.0, 0.0), ('screen-1', 'second', 40.0, 18.0, 36.0), ('camera-2', None, 0, 26.0, 54.0)])
        import soundfile as sf
        heard, _ = sf.read(str(self.out / 'ram' / 'audio16k.wav'), dtype='float32')                   # (what is transcribed: all of the talk)
        self.assertGreater(np.corrcoef(*(np.convolve(v, np.hanning(33), 'same') for v in (heard[int(37 * SR):int(53 * SR)], bit(self.y, 41, 57))))[0, 1], 0.95)
        tl = ts.cut(self.out / 'ram', self.SAID)
        alone = tv.without_camera(tl)
        self.assertTrue(alone)
        self.assertTrue(all(tv.view_at(tl, f)['view'] == 'second' for a, b in alone for f in (a, b - 1)))
        self.assertRegex(tv.running(tl), r'^0:00\.0-[\d:.]+ both, [\d:.]+-[\d:.]+ only your screen \(your camera was off\), [\d:.]+-[\d:.]+ both$')
        from editkaro import storyboard
        with contextlib.redirect_stdout(io.StringIO()), mock.patch('editkaro.bgblur.attach', return_value=None):
            storyboard.build(self.out / 'ram')
        page = (self.out / 'ram' / 'storyboard' / 'storyboard.html').read_text(encoding='utf-8')
        self.assertIn('What was recorded when:</b> 0:00.0-', page)
        self.seen_and_heard(tl, alone)
        # no face to look for, no room to blur there
        from editkaro import gestures, seen
        self.assertEqual({Path(p).stem for p in seen.talking_spans(tl)}, {'camera-1', 'camera-2'})
        self.assertEqual({Path(p[0]).stem for p in gestures.pieces(tl)}, {'camera-1', 'camera-2'})
        self.assertTrue(all('camera' in m['path'] for _, m, _ in seen.shown_pieces(tl)))
        from editkaro.export import copies_wanted
        with mock.patch('sys.platform', 'win32'):
            self.assertFalse(copies_wanted(pj, {})[0])                                                # (its picture rate is no reason for copies)

    def seen_and_heard(self, tl, alone):
        """The saved video and the clips for Resolve: the screen's own pictures in time with its own sound, the address blurred on both tracks."""
        from editkaro import export, render, sidebyside
        with contextlib.redirect_stdout(io.StringIO()), mock.patch('editkaro.voice.prepare'):
            render.render(self.out / 'ram', jump_zoom=False, encoder='x264', quiet=True)
        got = ts.seen(self.out / 'ram' / 'clean.mp4')
        n = 0
        for a, b in alone:
            for f in range(a, min(b, len(got))):
                it = next(i for i in tl['tracks']['V1'] if i['rec_f'] <= f < i['rec_f'] + i['len_f'])
                at = it['src_in'] + (f - it['rec_f']) / 30
                if got[f] is None:
                    self.assertTrue(49.5 < at < 52.6, (f, at))                                         # (only the blurred moment can't be read)
                    continue
                n += 1
                self.assertEqual(got[f][1], 9, f)
                self.assertLess(abs(got[f][0] / 25 - at), 1.5 / 25, f)
        self.assertGreater(n, 100)
        v1 = [it for it in tl['tracks']['V1'] if al.no_camera(tl['media'][it['media']])]
        self.assertTrue(any((it.get('closer') or {}).get('hide') for it in v1))
        with contextlib.redirect_stdout(io.StringIO()):
            sidebyside.attach(self.out / 'ram', tl)
        plan = export.resolve_plan(tl, 'ram', False)
        self.assertTrue(plan['clips'])

    def test_without_a_word_it_is_left_out_and_said(self):
        code, said = self.go(talks=False)
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'screen-1.mov 0:40-0:58, while your camera was off: without a word, left out. To keep it: '
                               r'python run.py pair ram --keep "screen-1.mov 0:49"')
        self.assertEqual([s.get('side') for s in self.project()['sources']], [None, None])
        code, said = self.go('ram', '--keep', 'screen-1.mov 0:49', '--no-transcribe', talks=False)
        self.assertEqual(code, 0, said)
        self.assertEqual([s.get('side') for s in self.project()['sources']], [None, 'second', None])
        tl = ts.cut(self.out / 'ram', [r for r in self.SAID if not 36 <= r[1] < 54])
        self.assertGreater(sum(b - a for a, b in tv.without_camera(tl)), 17 * 30)                      # (kept without a word in it)

    def test_as_loud_as_the_rest(self):
        self.go()
        import soundfile as sf
        pj = self.project()
        lone = next(s for s in pj['sources'] if s.get('side'))
        self.assertGreater(pj['together']['mics']['even_db'], 3)                                       # (the screen heard him softer)
        x = sf.read(lone['sound'], dtype='float32')[0][::3]
        self.assertEqual(len(x), 90 * SR)
        a, b = (10 * np.log10(np.mean(bit(v, 41, 57) ** 2)) for v in (x, self.x))
        self.assertLess(abs(a - b), 2.0)

    def test_his_answers_go_along(self):
        """views.json counts through all files: another set of files must not move an answer to another moment, or show what was blurred."""
        self.go()
        pdir = self.out / 'ram'
        from editkaro.twoviews import answers, keep
        keep(pdir, {'show': [{'a': 40.0, 'b': 42.0, 'view': 'first'}, {'a': 5.0, 'b': 6.0, 'view': 'second'}], 'leave': ['E1'],
                    'hide': [{'a': 50.0, 'b': 51.0, 'box': [0, 0, 1, 1]}]})
        tog = self.project()['together']
        now = {**tog, 'firsts': tog['firsts'][1:]}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ip.carry_answers(pdir, tog, now)
        got = answers(pdir)
        self.assertEqual([(r['a'], r['view']) for r in got['show']], [(4.0, 'first')])                 # (the second camera file starts at 36 s)
        self.assertEqual([r['a'] for r in got['hide']], [50.0])
        self.assertNotIn('leave', got)
        self.assertIn('blurred again', out.getvalue())

    def test_a_podcast_in_parts(self):
        """Two people, the first one's camera off for 18 s: who talks is counted through both files, and only the other one can be seen there."""
        from editkaro import whotalks as wt

        def faces(path, *_):                            # (every file its own number, so a test sees whose picture is where)
            n = {'camera-1': 1, 'camera-2': 2, 'screen-1': 9}[Path(path).stem]
            k = int(round(float(al.probe(path)['duration']) * wt.FPS))
            return np.full((k, wt.GRID ** 2 + 1), n, np.float32), np.full((k, 2), n, np.float32), 1.0
        with mock.patch('editkaro.whotalks.faces_moving', side_effect=faces), mock.patch('editkaro.whotalks.open_model', return_value=None), \
                mock.patch('editkaro.twoviews.face_of', return_value=None), contextlib.redirect_stdout(io.StringIO()):
            code, said = self.go(*self.files, '--with', self.screen, '--name', 'ram', '--kind', 'podcast', '--names', 'Ram, Laxman', '--no-transcribe', box=())
            self.assertEqual(code, 0, said)
            self.assertIn("Ram's camera was off there and somebody talks: it is in the video, only Laxman is seen", said)
            got = wt.run(self.out / 'ram', self.project(), quiet=True)
            tl = ts.cut(self.out / 'ram', self.SAID)
        f = wt.FPS
        self.assertEqual(len(got['l1']), (36 + 26) * f)                                                # (both files of the first side, one after another)
        self.assertEqual([float(got['l1'][int(t * f), 0]) for t in (1, 35, 37, 61)], [1, 1, 2, 2])
        self.assertTrue((got['l2'][:, 0] == 9).all())                                                  # (the other one ran beside all of it)
        for half in (got['mics'][:36 * f], got['mics'][36 * f:]):
            self.assertGreater(np.median(half, axis=0).min(), -60)                                     # (both heard all along)
        for a, b in tv.without_camera(tl):
            self.assertEqual({tv.view_at(tl, f)['view'] for f in (a, (a + b) // 2, b - 1)}, {'second'})
        self.assertEqual(tv.view_at(tl, 5)['view'], 'both')
        self.assertIn("only Laxman (Ram's camera was off)", tv.running(tl))
        self.assertIn("Ram's camera was off here", json.dumps(tl['together']['views']))

    def test_he_says_a_view_in_the_second_file(self):
        self.go()
        pdir = self.out / 'ram'
        tl = ts.cut(pdir, self.SAID)
        it = next(i for i in tl['tracks']['V1'] if 'camera-2' in tl['media'][i['media']]['path'])
        t = it['rec_f'] / 30 + 1.0
        tv.tell(pdir, tl, 'first', t, t + 2.0)
        row = tv.answers(pdir)['show'][0]
        self.assertAlmostEqual(row['a'], 36.0 + it['src_in'] + 1.0, places=2)
        self.assertEqual(tv.frames_of(tl, row['a'], row['b'])[0][0], int(round(t * 30)))


def left(x, *gone):
    """What a recorder keeps that was paused in these stretches of the talk."""
    out, at = [], 0.0
    for a, b in gone:
        out.append(bit(x, at, a))
        at = b
    return np.concatenate([*out, bit(x, at, len(x) / SR)])


def real(gone, t):
    """The second of the talk at a file's second t."""
    for a, b in gone:
        t += b - a if t >= a - 1e-6 else 0.0
    return t


class APause(unittest.TestCase):
    """A recorder paused inside one file: who, where and for how long is heard, or one moment is asked for. One talk of 120 s."""

    @classmethod
    def setUpClass(cls):
        cls.x = talk(120, 41)
        cls.y = heard_by_other(cls.x, 0.0)
        cls.a, cls.b = lu.Ear(cls.x), lu.Ear(cls.y)

    def right(self, got, gone, who):
        """Every stretch against the talk, at its start and its end, and every pause."""
        self.assertIn('map', got, got.get('why'))
        self.assertEqual(len(got['map']), len(gone) + 1)
        for s in got['map']:
            for t in (s['from'], s['to']):
                u = al.second_at(s, t)
                a, b = (real(gone, t), u) if who == 'first' else (t, real(gone, u))
                self.assertLess(abs(a - b), 1 / 30, (s, t))
        for p, (a, b) in zip(got['pauses'], gone):
            self.assertEqual(p['who'], who)
            self.assertAlmostEqual(p['gap'][1] - p['gap'][0], b - a, delta=1 / 30)
            self.assertAlmostEqual(p['gap'][0], a, delta=0.35)                    # (between two words both places are right)
            self.assertLess(p['hi'] - p['lo'], lu.UNSURE_S)
            if who == 'first':                                                    # (all that the other one heard alone is in it)
                self.assertTrue(p['alone'][0] <= a and p['alone'][1] >= b, p)

    def test_one_and_three_on_either_side(self):
        for gone in ([(44.0, 58.0)], [(30.0, 34.0), (62.0, 63.0), (90.0, 96.0)]):
            self.right(lu.pair_of(self.a, lu.Ear(left(self.y, *gone)), 30), gone, 'second')
            self.right(lu.pair_of(lu.Ear(left(self.x, *gone)), self.b, 30), gone, 'first')

    def test_lost_pictures_are_no_pause(self):
        got = lu.pair_of(self.a, lu.Ear(left(self.y, *[(k * 7.0 + 3, k * 7.0 + 3.4) for k in range(1, 16)])), 30)
        self.assertNotIn('map', got)
        self.assertIn('lost pictures here and there', got['why'])

    def test_a_few_seconds_after_it_need_his_moment(self):
        """8 s after the pause: too little for the sound alone, and nothing is made up."""
        gone = [(100.0, 112.0)]
        b = lu.Ear(left(self.y, *gone))
        got = lu.pair_of(self.a, b, 30)
        self.assertEqual((len(got['map']), len(got['pauses'])), (1, 0))
        self.assertTrue(got['map'][0]['odd'][0][0] > 98.0)                       # (told: from there they sound different)
        got = lu.pair_of(self.a, b, 30, [(115.0, 103.4)])                         # (0.4 s beside it: the sound makes it exact)
        self.right(got, gone, 'second')
        self.assertIn('by the moment you gave', got['map'][1]['how'])
        for wrong in ((50.0, 47.0), (99.0, 96.5), (115.0, 60.0)):                 # the sound knows better there
            self.assertIn('check it', lu.pair_of(self.a, b, 30, [wrong]).get('why', ''), wrong)

    def test_a_place_that_is_not_clear(self):
        """Loud music on the screen around the pause: where it was paused can't be heard. A moment on each side of it settles it."""
        gone = [(44.0, 58.0)]
        y = left(self.y, *gone)
        y[39 * SR:49 * SR] = talk(10, 99) * 0.4
        b = lu.Ear(y)
        got = lu.pair_of(self.a, b, 30)
        self.assertRegex(got.get('why', ''), r'paused near 0:\d\d, but the exact place is not clear: name a moment')
        self.right(lu.pair_of(self.a, b, 30, [(43.8, 43.8), (58.3, 44.3)]), gone, 'second')
        y[39 * SR:49 * SR] = 0.0                                                  # nothing is said there: no question, and nothing is claimed
        got = lu.pair_of(self.a, lu.Ear(y), 30)
        self.assertTrue(got['map'][0]['to'] < 39.5 and got['map'][1]['from'] > 62.0, got)
        self.assertIn('check it', lu.pair_of(self.a, b, 30, [(56.0, 56.0)]).get('why', ''))


@unittest.skipUnless(FFMPEG and FULL, 'needs ffmpeg, and python run.py test --full')
class APauseInOneFile(unittest.TestCase):
    """One file for each side, one of them paused from 44 to 58 s: from `pair` to the edit."""
    GONE = [(44.0, 58.0)]
    SAID = [('Namaste dosto aaj hum website banayenge', 3.0), ('yahan login par click karo phir naam likho aur aage chalo button dabao', 39.2),
            ('settings mein jao aur page kholo aur dekho yeh wala button hai', 44.3), ('click karo aur naam likho phir page par jao', 54.2),
            ('yeh button dabao aur settings mein click karo phir aage chalo', 58.05), ('dhanyavaad milte hain agle video mein', 112.0)]

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='editkaro-parts-'))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        cls.x = talk(120, 41)
        cls.y = heard_by_other(cls.x, 0.0)
        cls.f = {'camera': ts.video(cls.tmp / 'camera.mov', cls.x, 1), 'screen': ts.video(cls.tmp / 'screen.mov', cls.y, 9),
                 'paused camera': ts.video(cls.tmp / 'paused-camera.mov', left(cls.x, *cls.GONE), 1),
                 'paused screen': ts.video(cls.tmp / 'paused-screen.mov', left(cls.y, *cls.GONE), 9),
                 'late screen': ts.video(cls.tmp / 'late-screen.mov', bit(cls.y, 12, 110), 9)}

    def setUp(self):
        self.out = Path(tempfile.mkdtemp(prefix='out-', dir=self.tmp))

    def go(self, *args):
        return ts.pair(self.out, *(self.f.get(a, a) for a in args))

    def project(self):
        return json.loads((self.out / 'ram' / 'project.json').read_text(encoding='utf-8'))

    def in_the_talk(self, tl, it, f):
        """The second of the talk a clip shows at frame f."""
        path = tl['media'][it['media']]['path']
        return real(self.GONE if 'paused' in path else [], it['src_in'] + (f - it['rec_f']) / 30)

    def in_time(self, tl):
        for it in tl['tracks']['O1']:
            for f in (it['rec_f'], it['rec_f'] + it['len_f'] - 1):
                cam = next(v for v in tl['tracks']['V1'] if v['rec_f'] <= f < v['rec_f'] + v['len_f'])
                self.assertLess(abs(self.in_the_talk(tl, it, f) - self.in_the_talk(tl, cam, f)), 1.01 / 30, (it, f))
        views = tl['together']['views']
        self.assertEqual((views[0]['f0'], views[-1]['f1']), (0, tl['frames']))
        seen = [[c['view'], c['f1'] - c['f0']] for c in views]                    # nothing flashes beside a pause
        for a, b in zip(seen, seen[1:]):
            if a[0] == b[0]:
                b[1] += a[1]
                a[1] = 0
        self.assertGreater(min(n for _, n in seen if n), 20, views)

    def read_back(self, tl):
        """The saved video, picture by picture."""
        from editkaro import render
        with contextlib.redirect_stdout(io.StringIO()), mock.patch('editkaro.voice.prepare'):
            render.render(self.out / 'ram', jump_zoom=False, encoder='x264', quiet=True)
        got, n = ts.seen(self.out / 'ram' / 'clean.mp4'), 0
        for f, g in enumerate(got[:tl['frames']]):
            if g is None:                                                         # (the small picture in the corner covers the numbers)
                continue
            n += 1
            v = next(c['view'] for c in tl['together']['views'] if c['f0'] <= f < c['f1'])
            it = next(i for i in tl['tracks']['V1' if v == 'first' else 'O1'] if i['rec_f'] <= f < i['rec_f'] + i['len_f'])
            self.assertEqual(g[1], 9 if 'screen' in tl['media'][it['media']]['path'] else 1, (f, v))
            self.assertLessEqual(abs(g[0] - (it['src_in'] * 30 + f - it['rec_f'])), 1.01, (f, v, g, it))
        self.assertGreater(n, 100)

    def test_the_screen_was_paused(self):
        code, said = self.go('camera', 'paused screen', '--name', 'ram', '--kind', 'tutorial', '--no-transcribe')
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'paused-screen.mov was paused at 0:4\d for 14.0 s \(camera.mov ran on, 0:4\d-0:5\d\)')
        pj = self.project()
        self.assertEqual([(s['name'], s['duration']) for s in pj['sources']], [('camera.mov', 120.0)])
        tl = ts.cut(self.out / 'ram', self.SAID)
        self.in_time(tl)
        holes = tv.gaps(tl['tracks']['O1'], tl['frames'])
        self.assertEqual(len(holes), 1)
        self.assertRegex(tv.running(tl), r'both, [\d:.]+-[\d:.]+ only your camera \(the screen was not recorded\), [\d:.]+-[\d:.]+ both')
        for a, b in holes:                                                        # (the camera's picture there: what the screen never saw)
            self.assertTrue(all(tv.view_at(tl, f)['view'] == 'first' for f in (a, b - 1)))
        self.read_back(tl)
        # the same files again: nothing is looked for a second time; another sound: the screen's own, and yours where it was paused
        with mock.patch('editkaro.lineup.pair_of', side_effect=AssertionError('looked again')):
            code, again = self.go('camera', 'paused screen', '--name', 'ram', '--kind', 'tutorial', '--no-transcribe')
            self.assertEqual(code, 0, again)
            self.assertEqual(self.project()['together']['map'], pj['together']['map'])
            code, said = self.go('ram', '--sound', 'second', '--no-transcribe')
        self.assertEqual(code, 0, said)
        import soundfile as sf
        heard = sf.read(self.project()['sources'][0]['sound'], dtype='float32')[0][::3]
        for a, b, like in ((20, 40, self.y), (46, 56, self.x), (70, 100, self.y)):
            self.assertGreater(np.corrcoef(*(np.convolve(bit(v, a, b), np.hanning(33), 'same') for v in (heard, like)))[0, 1], 0.97, (a, b))
        code, said = self.go('ram', '--alone')                                    # and back
        self.assertEqual(code, 0, said)
        pj = self.project()
        self.assertNotIn('together', pj)
        self.assertFalse('sound' in pj['sources'][0])

    def test_the_camera_was_paused(self):
        code, said = self.go('paused camera', 'screen', '--name', 'ram', '--kind', 'tutorial', '--no-transcribe')
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'paused-camera.mov was paused at 0:4\d for 14.0 s')
        self.assertIn('your camera was off there and somebody talks: it is in the video', said)
        pj = self.project()
        self.assertEqual([(s['name'], s.get('side')) for s in pj['sources']], [('paused-camera.mov', None), ('screen.mov', 'second'), ('paused-camera.mov', None)])
        self.assertAlmostEqual(sum(s['duration'] for s in pj['sources']), 120.0, delta=1 / 30)         # (nothing twice, nothing lost)
        import soundfile as sf
        heard = sf.read(str(self.out / 'ram' / 'audio16k.wav'), dtype='float32')[0]
        for a, b, like in ((20, 43, self.x), (45, 57, self.y), (59, 100, self.x)):
            self.assertGreater(np.corrcoef(*(np.convolve(bit(v, a, b), np.hanning(33), 'same') for v in (heard, like)))[0, 1], 0.95, (a, b))
        tl = ts.cut(self.out / 'ram', self.SAID)
        self.in_time(tl)
        self.assertTrue(all(tv.view_at(tl, f)['view'] == 'second' for a, b in tv.without_camera(tl) for f in (a, b - 1)))
        self.assertRegex(tv.running(tl), r'^0:00\.0-[\d:.]+ both, [\d:.]+-[\d:.]+ only your screen \(your camera was off\), [\d:.]+-[\d:.]+ both$')
        self.read_back(tl)

    def test_his_words_before_the_screen_started(self):
        """One file each and no pause, as before EK-036. With the screen's sound his first words would be gone: said, with the way out."""
        with mock.patch('editkaro.lineup.pair_of', side_effect=AssertionError('no reason to look closer')):
            code, said = self.go('camera', 'late screen', '--name', 'ram', '--kind', 'tutorial', '--sound', 'second', '--no-transcribe')
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'! 0:00-0:1\d and 1:\d\d-\d:\d\d: late-screen.mov was not running there, but somebody talks in camera.mov')
        self.assertNotIn('map', self.project()['together'])


@unittest.skipUnless(FFMPEG, 'needs ffmpeg')
class HisAnswers(unittest.TestCase):
    """What found no place, the wrong order, whose sound, and the way back. One set of small files for all of them."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='editkaro-parts-'))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        cls.x = talk(90, 33)
        cls.y = heard_by_other(cls.x, 0.0)
        cls.f = {'camera-1': ts.video(cls.tmp / 'camera-1.mov', bit(cls.x, 0, 45), 1, 15), 'camera-2': ts.video(cls.tmp / 'camera-2.mov', bit(cls.x, 45, 90), 2, 15),
                 'screen-1': ts.video(cls.tmp / 'screen-1.mov', bit(cls.y, 3, 30), 9, 15), 'screen-2': ts.video(cls.tmp / 'screen-2.mov', bit(cls.y, 40, 85), 10, 15),
                 'quiet': ts.video(cls.tmp / 'quiet.mov', np.zeros(20 * SR, np.float32), 11, 15)}
        cls.once = ts.Once()

    def setUp(self):
        self.out = Path(tempfile.mkdtemp(prefix='out-', dir=self.tmp))

    def go(self, *args):
        self.once.looked = 0
        with mock.patch('editkaro.lineup.pair_of', self.once):
            return ts.pair(self.out, *(self.f.get(a, a) for a in args))

    def both(self, *more, screens=('screen-1', 'screen-2'), name='ram'):
        return self.go('camera-1', 'camera-2', '--with', *screens, '--name', name, '--kind', 'tutorial', '--no-transcribe', *more)

    def project(self, name='ram'):
        return json.loads((self.out / name / 'project.json').read_text(encoding='utf-8'))

    def test_a_silent_file_is_named_and_asked_about(self):
        code, said = self.both(screens=('screen-1', 'screen-2', 'quiet'))
        self.assertEqual(code, 2)
        self.assertIn('quiet.mov: it is silent', said)
        self.assertIn('--same "camera-1.mov 0:42 = quiet.mov 10:12"', said)
        self.assertIn('--leave-out "quiet.mov"', said)
        tog = self.project()['together']
        self.assertEqual([(s['first'], s['second']) for s in tog['map']], [(0, 0), (0, 1), (1, 1)])            # (the rest is kept)
        self.assertEqual([o['name'] for o in tog['open']], ['quiet.mov'])
        code, said = self.go('ram')
        self.assertIn('quiet.mov: it is silent', said)                                             # (it goes on saying it)
        from editkaro import cut
        ts.cut(self.out / 'ram', [('Namaste dosto', 3.0), ('dhanyavaad dosto', 50.0)])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cut.run(self.out / 'ram')
        self.assertIn('quiet.mov is not in this edit', out.getvalue())
        code, said = self.go('ram', '--leave-out', 'quiet.mov', '--no-transcribe')
        self.assertEqual(self.once.looked, 0)                                                       # (nothing is looked for twice)
        self.assertEqual(code, 0, said)
        tog = self.project()['together']
        self.assertEqual((tog['open'], len(tog['seconds']), [Path(p).name for p in tog['left_out']]), ([], 2, ['quiet.mov']))

    def test_one_moment_for_the_silent_file(self):
        self.both(screens=('screen-1', 'quiet'))
        code, said = self.go('ram', '--same', 'camera 2 0:12 = quiet 0:02', '--no-transcribe')
        self.assertEqual(code, 0, said)
        tog = self.project()['together']
        self.assertEqual([(s['first'], s['second'], s['shift'], s['how']) for s in tog['map']][1], (1, 1, 10.0, 'by the moment you gave'))
        code, said = self.go('ram', '--same', 'camera 7 0:12 = quiet 0:02')
        self.assertEqual(code, 1)
        self.assertIn('which file is "camera 7"', said)

    def test_the_wrong_order_makes_nothing(self):
        code, said = self.both(screens=('screen-2', 'screen-1'))
        self.assertEqual(code, 2)
        self.assertIn('another order', said)
        self.assertRegex(said, r'--with "[^"]*screen-1.mov" "[^"]*screen-2.mov" --kind tutorial --name ram')
        self.assertEqual([p.name for p in self.out.iterdir()], [])

    def test_the_sound_of_the_video(self):
        code, said = self.both('--sound', 'second')
        self.assertEqual(code, 0, said)
        pj = self.project()
        import soundfile as sf
        got = [sf.read(s['sound'], dtype='float32')[0] for s in pj['sources']]
        self.assertEqual([len(g) for g in got], [45 * 48000] * 2)                                   # (each as long as its file)
        x = got[0][::3]

        def like(a, b, y):                                                                          # (the low pitches: a part of a sample is nothing)
            return float(np.corrcoef(*(np.convolve(v[int(a * SR):int(b * SR)], np.hanning(33), 'same') for v in (x, y)))[0, 1])

        def loud(a, b):
            return 10 * np.log10(np.mean(x[int(a * SR):int(b * SR)] ** 2))
        self.assertGreater(like(5, 29, self.y), 0.98)                                               # the screen's own ...
        self.assertGreater(like(31, 39, self.x), 0.98)                                              # ... yours where it was stopped ...
        real = 10 * np.log10(np.mean(self.y[31 * SR:39 * SR] ** 2))
        self.assertLess(abs(loud(31, 39) - real), 2.0)                                              # ... as loud as the other one is
        self.assertLess(np.abs(np.diff(x[int(29.9 * SR):int(30.1 * SR)])).max(), 4 * np.abs(np.diff(x[int(20 * SR):int(25 * SR)])).max())
        code, said = self.go('ram', '--sound', 'first', '--no-transcribe')
        self.assertEqual(code, 0, said)
        self.assertFalse(any('sound' in s for s in self.project()['sources']))
        self.assertEqual(list((self.out / 'ram' / 'alongside').glob('together*')), [])

    def test_the_way_back(self):
        self.both()
        pdir = self.out / 'ram'
        (pdir / 'cut.json').write_text('{}')
        code, said = self.go('ram', '--alone')
        self.assertEqual(code, 0, said)
        pj = self.project()
        self.assertNotIn('together', pj)
        self.assertEqual([(s['name'], s['offset']) for s in pj['sources']], [('camera-1.mov', 0.0), ('camera-2.mov', 45.0)])
        tl = ts.cut(pdir, [('Namaste dosto', 3.0), ('dhanyavaad dosto', 50.0)])
        self.assertNotIn('O1', tl['tracks'])

    def test_the_same_files_again(self):
        self.both()
        was = self.project()
        code, said = self.both()
        self.assertEqual((code, self.once.looked), (0, 0), said)
        self.assertIn('already exists', said)
        self.assertEqual(self.project()['together'], was['together'])
        self.assertEqual(self.project()['sources'], was['sources'])

    def test_which_files_are_the_camera(self):
        looks = {'camera-1.mov': 'face', 'camera-2.mov': 'face', 'screen-1.mov': 'screen', 'screen-2.mov': 'screen'}
        with mock.patch('editkaro.alongside.looks_like', side_effect=lambda f, d, n=8: looks[Path(f).name]):
            code, said = self.go('camera-1', 'screen-1', 'camera-2', 'screen-2', '--name', 'ram', '--no-transcribe')
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r'as I understand it: python run.py pair "[^"]*camera-1.mov" "[^"]*camera-2.mov" --with "[^"]*screen-1.mov"')
        self.assertEqual(self.project()['together']['kind'], 'tutorial')
        with mock.patch('editkaro.alongside.looks_like', return_value='face'):                      # two cameras: he must say it
            code, said = self.go('camera-1', 'screen-1', 'camera-2', '--name', 'sita')
        self.assertEqual(code, 1)
        self.assertIn('--with', said)

    def test_an_old_project_reads_on(self):
        """A pair made before EK-036: no "map", one shift."""
        tog = {'kind': 'tutorial', 'second': file('scr', 40.0), 'shift': 3.0, 'speed': 1.0}
        self.assertEqual(al.together({'together': tog}), tog)
        self.assertEqual(al.where(tog, 'cam', 10.0), (0, 7.0))
        self.assertEqual([m['path'] for m in al.seconds_of(tog)], ['scr'])


class SeveralScreens(Folder):
    """Each file of the screen is looked at once; one count, one private list."""

    def screen(self, n, at):
        ch = np.zeros((n, sl.ROWS, sl.COLS), bool)
        ch[at] = True
        return sl.Screen({'ch': ch, 'ink': np.full(((n + 9) // 10, sl.ROWS, sl.COLS), at, np.uint8), 'keys': [0, at]})

    def test_one_after_another(self):
        scr = sl.one_after_another([self.screen(47, 20), self.screen(100, 30)], [0.0, 10.0])
        self.assertEqual(scr.n, 150)
        self.assertEqual(scr.big(0, 100), [4.0, 16.0])
        self.assertEqual(scr.keys, [0, 20, 50, 80])
        self.assertEqual([int(scr.written(t, t + 1).max()) for t in (2.0, 12.0)], [20, 30])

    def test_one_list(self):
        box = [0.1, 0.1, 0.4, 0.2]
        got = sl.one_list([[{'id': 'E1', 'kind': 'email', 'text': 'ra...@ayodhya.in', 'spots': [[2.0, 4.0, box]]},
                            {'id': 'E2', 'kind': 'message', 'text': '', 'spots': [[5.0, 6.0, box]]}],
                           [{'id': 'E1', 'kind': 'message', 'text': '', 'spots': [[1.0, 2.0, box]]},
                            {'id': 'E2', 'kind': 'email', 'text': 'ra...@ayodhya.in', 'spots': [[3.0, 4.0, box]]}]], [0.0, 10.0])
        self.assertEqual([(it['id'], it['kind'], [s[0] for s in it['spots']]) for it in got],
                         [('E1', 'email', [2.0, 13.0]), ('E2', 'message', [5.0]), ('E3', 'message', [11.0])])

    @unittest.skipUnless(FFMPEG, 'needs ffmpeg')
    def test_looked_at_once_each(self):
        x, seen = talk(12, 5), []
        files = [{**al.about(ts.video(self.tmp / f'screen-{k}.mov', x[:n * SR], k))} for k, n in ((1, 5), (2, 7))]

        def pictures(path):
            seen.append(Path(path).name)
            return iter(np.zeros((25, sl.SH, sl.SW), np.int16))
        with mock.patch('editkaro.screenlook.pictures', side_effect=pictures), mock.patch('editkaro.screenlook.find', return_value=[]):
            a = sl.run(self.tmp, files, quiet=True)
            b = sl.run(self.tmp, files, quiet=True)
            sl.run(self.tmp, files[::-1], quiet=True)                    # (another order: another count)
        self.assertEqual((a.n, b.n), (55, 55))
        self.assertEqual(seen, ['screen-1.mov', 'screen-2.mov', 'screen-2.mov', 'screen-1.mov'])


if __name__ == '__main__':
    unittest.main()
