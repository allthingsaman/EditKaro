"""EK-036, two recordings at once when one of them comes in parts: every part finds its place by its sound, nothing is guessed, a cut goes
out of both sides, and with one file for each side everything is as it was. The recordings are made up (tests/two_sides.py), so the
right answer is known to the picture."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import alongside as al
from editkaro import lineup as lu
from editkaro import screenlook as sl
from editkaro import twoviews as tv
from tests import two_sides as ts
from tests.test_alongside import heard_by_other, talk

SR = al.SR
FFMPEG = shutil.which('ffmpeg')
DATA = Path(__file__).resolve().parent / 'data'


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='editkaro-parts-'))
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
        return {'project': self.load(name, 'project.json'), 'timeline': tl, 'clips': plan['clips'], 'tracks': plan['video_names'],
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
    """Every part finds its place by its sound. One talk of 300 s; what each file really is of it is known."""

    @classmethod
    def setUpClass(cls):
        cls.x = talk(300, 11)
        cls.y = heard_by_other(cls.x, 0.0)
        cls.ears = {}

    def ear(self, side, a, b):
        if (side, a, b) not in self.ears:
            self.ears[side, a, b] = lu.Ear(bit((self.x, self.y)[side], a, b))
        return self.ears[side, a, b]

    def run_it(self, cams, screens, **more):
        """cams, screens: [(from, to)] of the talk, in the order given."""
        return lu.everything([self.ear(0, *c) for c in cams], [self.ear(1, *s) for s in screens], 30, **more)

    def true_to_the_picture(self, got, cams, screens):
        """Every stretch, at its start and its end, against what is known; and all that both recorded is there."""
        for s in got['map']:
            for t in (s['from'], s['to']):
                self.assertLess(abs(cams[s['first']][0] + t - screens[s['second']][0] - al.second_at(s, t)), 1 / 30, s)
        both = sum(max(0.0, min(c[1], s[1]) - max(c[0], s[0])) for c in cams for s in screens)
        self.assertAlmostEqual(sum(s['to'] - s['from'] for s in got['map']), both, delta=0.3)
        self.assertEqual((got['open'], got['order'], got['pauses']), ([], None, []), got['told'])

    def test_a_camera_that_starts_a_new_file(self):
        for gap in (0.0, 0.1, 90.0):
            cams, screens = [(0.0, 90.0), (90.0 + gap, 300.0)], [(5.0, 295.0)]
            self.true_to_the_picture(self.run_it(cams, screens), cams, screens)

    def test_a_screen_in_three_files_and_a_camera_in_two(self):
        cams, screens = [(20.0, 140.0), (140.0, 300.0)], [(0.0, 60.0), (75.0, 200.0), (210.0, 290.0)]
        got = self.run_it(cams, screens)
        self.true_to_the_picture(got, cams, screens)
        self.assertEqual([(s['first'], s['second']) for s in got['map']], [(0, 0), (0, 1), (1, 1), (1, 2)])

    def test_the_wrong_order_is_said_never_changed(self):
        got = self.run_it([(0.0, 140.0), (140.0, 300.0)], [(150.0, 290.0), (5.0, 130.0)])
        self.assertEqual(got['order'], ([0, 1], [1, 0]))
        self.assertEqual([(s['first'], s['second']) for s in got['map']], [(0, 1), (1, 0)])      # (as given: nothing changed places)
        got = self.run_it([(150.0, 300.0), (0.0, 150.0)], [(5.0, 295.0)])
        self.assertEqual(got['order'], ([1, 0], [0]))

    def test_what_does_not_belong_is_named(self):
        self.ears['silent'], self.ears['other'], self.ears['short'] = lu.Ear(np.zeros(20 * SR, np.float32)), lu.Ear(talk(60, 77)), self.ear(1, 200.0, 205.0)
        a = [self.ear(0, 0.0, 140.0)]
        got = lu.everything(a, [self.ear(1, 5.0, 130.0), self.ears['silent'], self.ears['other'], self.ears['short']], 30,
                            names=(['cam.mp4'], ['s1.mp4', 's2.mp4', 's3.mp4', 's4.mp4']))
        self.assertEqual([(s['first'], s['second']) for s in got['map']], [(0, 0)])              # the rest stays lined up
        self.assertEqual([(o['side'], o['file']) for o in got['open']], [('second', 1), ('second', 2), ('second', 3)])
        self.assertIn('silent', got['open'][0]['why'])
        self.assertIn('no part of its sound', got['open'][1]['why'])
        self.assertIn('too short', got['open'][2]['why'])

    def test_two_files_at_the_same_time_can_not_be(self):
        a, b = [self.ear(0, 0.0, 140.0)], [self.ear(1, 5.0, 130.0), self.ear(1, 60.0, 135.0)]
        got = lu.everything(a, b, 30, names=(['cam.mp4'], ['s1.mp4', 's2.mp4']))
        self.assertEqual([s['second'] for s in got['map']], [0])
        self.assertIn("it would have run at the same time as s1.mp4", got['open'][0]['why'])

    def test_a_recorder_that_starts_the_next_file_early(self):
        got = self.run_it([(0.0, 140.0)], [(5.0, 70.2), (70.0, 130.0)])
        self.assertAlmostEqual(got['map'][0]['to'], 70.1, delta=0.05)
        self.assertAlmostEqual(got['map'][1]['from'], 70.1, delta=0.05)
        self.assertEqual(got['open'], [])

    def test_a_clock_that_runs_fast(self):
        fast = heard_by_other(self.x, 0.0, 1.0002)
        cams = [self.ear(0, 0.0, 140.0), self.ear(0, 140.0, 300.0)]
        got = lu.everything(cams, [lu.Ear(bit(fast, 10.0, 290.0))], 30)
        self.assertEqual(len(got['map']), 2)
        for s, start in zip(got['map'], (0.0, 140.0)):
            for t in (s['from'], s['to']):
                self.assertLess(abs((start + t) * 1.0002 - 10.0 - al.second_at(s, t)), 0.005, s)

    def test_a_moment_he_names(self):
        a, b = [self.ear(0, 0.0, 140.0), self.ear(0, 140.0, 300.0)], [self.ear(1, 5.0, 130.0), lu.Ear(np.zeros(60 * SR, np.float32))]
        got = lu.everything(a, b, 30, same={(1, 1): [(30.0, 10.0)]})
        self.assertEqual(got['open'], [])
        self.assertEqual([(s['first'], s['second'], s['how']) for s in got['map']][1], (1, 1, 'by the moment you gave'))
        self.assertEqual((got['map'][1]['shift'], got['map'][1]['from'], got['map'][1]['to']), (20.0, 20.0, 80.0))
        wrong = lu.pair_of(a[0], b[0], 30, [(80.0, 10.0)])
        self.assertIn("don't fit together", wrong['why'])
        near = lu.pair_of(a[0], b[0], 30, [(80.0, 74.2)])                # (0.8 s beside it: the sound makes it exact)
        self.assertLess(abs(al.second_at(near['map'][0], 80.0) - 75.0), 0.005)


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
