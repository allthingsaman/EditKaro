"""EK-040: the fun layer of a gaming video: the shelf of memes and sounds, what the check refuses, where a thing lies, and the stops (the video
waits while a clip plays). Made-up files, drawn by ffmpeg; no model, no internet.

    python run.py test
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import captions, fun, funmusic, funplace, fundraw as fd, jokes, preview, timeline as tlm  # noqa: E402
from editkaro.common import save_json  # noqa: E402
from tests.test_hook_lines import two_lines_in_front  # noqa: E402

W, H = 320, 180


def ff(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, args)], check=True)


def frames_of(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', str(path)],
                       capture_output=True, text=True, encoding='utf-8')
    return int(r.stdout.strip().strip(','))


def colour_at(path, frame, fps=25):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{(frame + 0.5) / fps:.4f}', '-i', str(path), '-frames:v', '1', '-vf', 'scale=1:1', '-pix_fmt', 'rgb24', '-f',
                        'rawvideo', '-'], capture_output=True)
    return tuple(r.stdout[:3])


class Work(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        for p in (mock.patch.object(fun, 'home', lambda: self.dir / 'fun'), mock.patch.object(fun, 'own_sounds', lambda: []),
                  mock.patch.object(fun, 'settings', lambda: {}), mock.patch.object(funmusic, 'settings', lambda: {}), mock.patch.object(funmusic, 'heard', lambda path: {}),      # (no model in a test)
                  mock.patch.dict(jokes._ANSWER, {'ready': False})):       # (drawn jokes: test_jokes.py)
            p.start()
            self.addCleanup(p.stop)

    def row(self, name='duck', **more):
        r = {'id': name, 'name': name, 'what': 'a duck says quack', 'feeling': 'funny', 'kind': 'clip', 's': 1.5, 'w': 320, 'h': 180, 'path': str(self.dir / 'x.mp4'),
             'sound': True, 'norm_db': 0.0, 'max_m': -14.0, 'source': 'a test', **more}
        Path(r['path']).touch()
        return fun.save(r)


class TheShelf(Work):
    def test_a_green_clip_is_measured(self):
        f = self.dir / 'green.mp4'                         # a red box walks in after half a second, with a beep
        ff('-f', 'lavfi', '-i', f'color=0x00D000:s={W}x{H}:r=25:d=2', '-f', 'lavfi', '-i', 'aevalsrc=if(gt(t\\,0.6)\\,0.4*sin(2*PI*440*t)\\,0):s=48000:d=2',
           '-vf', "drawbox=x=100:y=60:w=60:h=80:color=red:t=fill:enable='gt(t,0.5)'", '-c:a', 'aac', '-shortest', f)
        r = fun.add(f, 'Red box', 'shock', what='a red box', quiet=True)
        self.assertEqual((r['kind'], r['id']), ('clip', 'red-box'))
        self.assertTrue(r['sound'])
        self.assertLess(abs(r['crop'][0] - 100), 12)
        self.assertLess(abs(r['crop'][2] - 60), 24)
        self.assertGreater(r['in'], 0.2)
        self.assertEqual([x['id'] for x in fun.find('red')], ['red-box'])
        self.assertEqual(fun.find('shock')[0]['id'], 'red-box')

    def test_a_full_picture_and_a_sound(self):
        f = self.dir / 'full.mp4'
        ff('-f', 'lavfi', '-i', f'testsrc=s={W}x{H}:r=25:d=1', '-f', 'lavfi', '-i', 'sine=440:d=1', '-c:a', 'aac', f)
        self.assertEqual(fun.add(f, 'full', 'fail', quiet=True)['kind'], 'full')
        s = self.dir / 'beep.wav'
        ff('-f', 'lavfi', '-i', 'sine=440:d=0.5', s)
        self.assertEqual(fun.add(s, 'beep', 'fail', quiet=True)['kind'], 'sound')

    def test_off_the_shelf_never_comes_back(self):
        r = self.row()
        fun.save({**r, 'gone': True})
        self.assertEqual(fun.shelf(), [])
        self.assertEqual(len(fun.shelf(everything=True)), 1)

    def test_his_own_folder_comes_first(self):
        (self.dir / 'mine' / 'fail').mkdir(parents=True)
        ff('-f', 'lavfi', '-i', 'sine=440:d=0.5', self.dir / 'mine' / 'fail' / 'mera sound.wav')
        self.row()
        with mock.patch.object(fun, 'settings', lambda: {'fun_folder': str(self.dir / 'mine')}):
            got = fun.shelf()
        self.assertEqual([(r['id'], r['feeling']) for r in got], [('my-mera-sound', 'fail'), ('duck', 'funny')])


class TheRules(Work):
    WORDS = [{'w': w, 's': 10 + 0.5 * k, 'e': 10.45 + 0.5 * k} for k, w in enumerate('Hanuman jump over the big blue sea today.'.split())]

    def check(self, *items, dur=600.0, story=(), want=True, cam=None):
        tl = {'duration': dur, 'fps': '25/1', 'frames': int(dur * 25), 'width': W, 'height': H, 'gaming': {'webcam': cam}, 'tracks': {'V1': [], 'V2': []}}

        def anchor(an):
            if an.get('line') != 'L1':
                return f"line {an.get('line')} doesn't exist"
            k = next((k for k, w in enumerate(self.WORDS) if w['w'].strip('.').lower() == an.get('say', 'hanuman').lower()), None)
            return None if k is None else {'words': [k, k], 't': self.WORDS[k]['s'], 't_word_end': self.WORDS[k]['e'], 't_end': 14.0}
        with mock.patch.object(fun, 'on', lambda *a: want), mock.patch.object(fun, 'events', lambda *a: {'F01': 100.0, 'X1': 200.0}), \
                mock.patch('editkaro.gaming.happened', lambda *a: {'story': list(story)}), \
                mock.patch('editkaro.polish.word_span', lambda t, w: (w['s'], w['e'])):
            jobs = fun.resolve(self.dir, {'fun': list(items)}, tl, anchor, self.WORDS)[0]
            return jobs, *fun.check(self.dir, {'fun': list(items)}, tl, anchor, self.WORDS)

    def test_a_good_one(self):
        self.row()
        jobs, problems, _ = self.check({'id': 'U1', 'kind': 'meme', 'item': 'duck', 'anchor': {'event': 'F01'}, 'after': 0.5})
        self.assertEqual(problems, [])
        self.assertEqual((jobs[0]['t'], jobs[0]['s'], jobs[0]['stop']), (100.5, 1.5, False))

    def test_what_is_refused(self):
        self.row()
        ev = {'event': 'F01'}
        for it, say in (({'kind': 'dance', 'anchor': ev}, 'kind must be'), ({'kind': 'meme', 'anchor': ev}, 'which one from the shelf'),
                        ({'kind': 'meme', 'item': 'goose quack', 'anchor': ev}, 'not on the shelf (near: duck)'), ({'kind': 'joke', 'anchor': ev}, '"text" is missing'),
                        ({'kind': 'joke', 'text': 'x' * 61, 'anchor': ev}, 'longer than 60'), ({'kind': 'flash', 'anchor': {'event': 'F9'}}, 'no event F9'),
                        ({'kind': 'flash', 'anchor': {'line': 'L7'}}, "doesn't exist"), ({'kind': 'flash', 'anchor': ev, 'after': 30}, '"after" must be')):
            self.assertIn(say, ' '.join(self.check({'id': 'U1', **it})[1]), it)

    def test_two_things_too_close(self):
        a, b = {'id': 'U1', 'kind': 'joke', 'text': 'a', 'anchor': {'event': 'F01'}}, {'id': 'U2', 'kind': 'emoji', 'text': '😂', 'anchor': {'event': 'F01'}}
        self.assertIn('keep 4 s', self.check(a, {**b, 'after': 5.0})[1][0])
        self.assertEqual(self.check(a, {**b, 'after': 7.0})[1], [])

    def test_the_same_one_twice_only_as_a_running_joke(self):
        self.row()
        two = [{'id': 'U1', 'kind': 'meme', 'item': 'duck', 'anchor': {'event': 'F01'}}, {'id': 'U2', 'kind': 'meme', 'item': 'duck', 'anchor': {'event': 'X1'}}]
        self.assertIn('running joke', self.check(*two)[1][0])
        self.assertEqual(self.check(*({**x, 'running': True} for x in two))[1], [])

    def test_never_more_than_edited_videos_have(self):
        many = [{'id': f'U{k}', 'kind': 'joke', 'text': f'joke {k}', 'anchor': {'event': 'F01'}, 'after': k * 1.0} for k in range(8)]
        self.assertIn('at most 2', ' '.join(self.check(*many, dur=180.0)[1]))

    def test_his_gaming_card_says_how_many_and_how_long(self):      # EK-037
        four = [{'id': f'U{k}', 'kind': 'black', 'anchor': {'event': e}, 'after': a} for k, (e, a) in enumerate((('F01', 0.0), ('F01', 8.0), ('X1', 0.0), ('X1', 8.0)))]
        self.assertEqual([j['s'] for j in self.check(*four)[0]], [fun.LENGTH['black']] * 4)
        self.assertEqual(self.check(*four)[1], [])                                # (0.4 a minute in ten minutes: four are fine)
        with mock.patch.object(fun, 'look_of', lambda _: {'fun_black': 0.2, 'black_s': 0.6}):
            jobs, problems, _ = self.check(*four)
        self.assertEqual([j['s'] for j in jobs], [0.6] * 4)
        self.assertIn('at most 2', ' '.join(problems))
        self.assertEqual(fun.per_minute({}), fun.PER_MIN)

    def test_a_stop_waits_for_the_end_of_the_sentence(self):
        jobs, problems, _ = self.check({'id': 'U1', 'kind': 'freeze', 'anchor': {'line': 'L1', 'say': 'today'}, 'after': -0.5})
        self.assertEqual(problems, [])
        self.assertAlmostEqual(jobs[0]['t'], 13.97, places=2)
        self.assertIn('in the middle of what is said', self.check({'id': 'U1', 'kind': 'freeze', 'anchor': {'line': 'L1', 'say': 'jump'}})[1][0])

    def test_the_video_may_end_on_a_frozen_picture(self):
        end = {'id': 'U1', 'kind': 'freeze', 'anchor': {'event': 'F01'}}
        self.assertEqual([j['t'] for j in self.check({**end, 'after': 0.3}, dur=100.2)[0]], [100.2])
        jobs, _, notes = self.check({**end, 'kind': 'joke', 'text': 'a'}, dur=100.2)
        self.assertEqual(jobs, [])                         # (a caption has nothing to stand on there)
        self.assertIn('after the end', notes[0])

    def test_two_things_at_the_same_time_are_named_before_the_build(self):
        """Found on 27 Dec 2026: the second of two overlapping jokes was left out, and only a line of the build's report said so."""
        a, b = ({'id': i, 'kind': 'joke', 'text': i, 's': 2.0, 'anchor': {'event': 'F01'}, 'after': t} for i, t in (('U1', 0.2), ('U2', 1.4)))
        self.assertTrue(any('U2 and U1 are on screen at the same time' in x for x in self.check(a, b)[1]))
        self.assertFalse(any('at the same time' in x for x in self.check(a, {**b, 'after': 2.4})[1]))
        self.assertFalse(any('at the same time' in x for x in self.check(a, {**b, 'kind': 'black'})[1]))

    def test_a_talking_clip_never_talks_over_him(self):
        self.row('line', talks=True)
        it = {'id': 'U1', 'kind': 'meme', 'item': 'line', 'anchor': {'line': 'L1', 'say': 'jump'}}
        self.assertIn('talks and so do you', self.check(it)[1][0])
        self.assertEqual(self.check({**it, 'sound': False})[1], [])

    def test_their_faces_beside_a_clip_only_where_it_can_be(self):      # EK-054
        self.row('line', kind='full')
        self.row('sticker')
        cam = {'x': 250, 'y': 60, 'w': 60, 'h': 40}
        it = {'id': 'U1', 'kind': 'meme', 'item': 'line', 'anchor': {'event': 'F01'}, 'with_faces': 'right'}
        self.assertEqual(self.check(it, cam=cam)[1], [])
        self.assertEqual(self.check({**it, 'faces_at': -2.0}, cam=cam)[1], [])
        for wrong, c in (({}, None), ({'with_faces': 'up'}, cam), ({'with_faces': True}, cam), ({'item': 'sticker'}, cam), ({'kind': 'freeze'}, cam)):
            self.assertIn('"with_faces" is', ' '.join(self.check({**it, **wrong}, cam=c)[1]), wrong)
        for at in (-31, 6, 'before'):
            self.assertIn('"faces_at" is', ' '.join(self.check({**it, 'faces_at': at}, cam=cam)[1]), at)

    def test_words_one_by_one(self):
        jobs, problems, _ = self.check({'id': 'U1', 'kind': 'words', 'anchor': {'line': 'L1', 'say': 'big'}})
        self.assertEqual((problems, [x[2] for x in jobs[0]['list']]), ([], ['BIG']))

    def test_off(self):
        got = self.check({'id': 'U1', 'kind': 'flash', 'anchor': {'event': 'F01'}}, want=False)
        self.assertEqual(got[1], [])
        self.assertIn('off for this video', got[2][0])


class OnTheTimeline(Work):
    """`polish --build`: over the game on V6, a stop beside the timeline, its sound for A3; a second build keeps what is the same."""

    def build(self, items, want=True):
        tl = {'duration': 20.0, 'fps': '25/1', 'frames': 500, 'width': W, 'height': H, 'gaming': {'webcam': {'x': 250, 'y': 60, 'w': 60, 'h': 60}},
              'tracks': {'V1': [], 'V2': [], 'V6': []}, 'media': {}}
        report = []
        with mock.patch.object(fun, 'on', lambda *a: want), mock.patch.object(fun, 'events', lambda *a: {'F01': 5.0, 'X1': 12.0}), \
                mock.patch('editkaro.gaming.happened', lambda *a: {'story': []}), mock.patch.object(fun, 'sheet', lambda *a: None), \
                mock.patch.object(fun, 'picture_at', lambda *a: np.full((H, W, 3), 90, np.uint8)):
            sounds = fun.lay(self.dir, {'fun': items}, tl, None, lambda mid, path, kind, **m: tl['media'].__setitem__(mid, {'path': str(path), **m}),
                             lambda t: int(round(t * 25)), report, [])
        return tl, sounds, report

    def test_bars_baked_into_a_clip_go(self):
        """Found on 27 Dec 2026: every fourth clip on the shelf has black or white bars that somebody's phone put there."""
        from editkaro import fit
        def clip(name, vf):
            out = self.dir / f'{name}.mp4'
            ff('-f', 'lavfi', '-i', 'color=0xC03020:s=320x180:r=25:d=1', '-vf', vf, '-pix_fmt', 'yuv420p', out)
            return out
        found = {name: fit.bars_around(clip(name, vf), 0.0, 1.0, self.dir) for name, vf in {
            'black': 'crop=180:180,pad=320:180:70:0:black', 'white': 'crop=320:136,pad=320:180:0:22:white', 'none': 'null',
            'not as wide': 'crop=320:140,pad=320:180:0:28:black', 'sides and a strip': 'crop=200:168,pad=320:180:60:12:black', 'phone': 'crop=102:180,pad=320:180:109:0:black', 'a lamp in the dark': 'crop=60:180,pad=320:180:130:0:black',
            'a face in a dark room': 'crop=200:180,pad=320:180:20:0:black', 'a drawing on paper': 'crop=60:60,pad=320:180:130:60:white'}.items()}
        self.assertEqual({k for k, v in found.items() if v}, {'black', 'white', 'phone', 'not as wide', 'sides and a strip'})
        self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(found['sides and a strip'], (60, 0, 200, 180))), found['sides and a strip'])
        self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(found['black'], (70, 0, 180, 180))), found['black'])
        self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(found['white'], (0, 22, 320, 136))), found['white'])
        fun.add(self.dir / 'black.mp4', 'upright', 'fail', quiet=True)
        tl, _, report = self.build([{'id': 'U1', 'kind': 'meme', 'item': 'upright', 'anchor': {'event': 'X1'}}])
        self.assertIn('stops', tl, report)
        out = tl['stops'][0]['path']
        shot = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(out), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        side = np.frombuffer(shot, np.uint8).reshape(H, W, 3)[H // 2, 3]
        self.assertGreater(int(side[0]), 80, f'the side is still black: {side} {report}')

    def test_a_green_clip_between_black_bars_is_still_a_green_clip(self):
        """Found on 27 Dec 2026: the bars hid the green, and the whole green picture would have filled the screen."""
        got = {}
        for name, vf in {'bars': 'pad=320:180:44:0:black', 'plain': 'scale=320:180'}.items():
            out = self.dir / f'green-{name}.mp4'
            ff('-f', 'lavfi', '-i', 'color=0x20F010:s=232x180:r=25:d=1', '-vf', f'drawbox=80:60:70:120:0xC03020:fill,{vf}', '-pix_fmt', 'yuv420p', out)
            got[name] = fun.measure(out)
        self.assertEqual([got[k]['kind'] for k in ('bars', 'plain')], ['clip', 'clip'], got)
        x, y, w, h = got['bars']['crop']
        self.assertTrue(110 <= x <= 126 and x + w <= 206 and 48 <= y <= 62, got['bars'])       # his piece of the picture, never a bar

    def test_the_sheet_comes_in_pages_that_can_be_read(self):
        """Found on 27 Dec 2026: 52 things in one picture 15,808 pixels high; a helper saw it 235 pixels wide."""
        import cv2
        tl, _, _ = self.build([{'id': 'U1', 'kind': 'black', 'anchor': {'event': 'X1'}, 's': 1.0}])
        self.assertEqual([p.name for p in fun.sheet(self.dir, tl)], ['sheet.jpg'])
        one = tl['stops'][0]
        tl['stops'] = [{**one, 'id': f'U{k}', 'f': 20 * k} for k in range(1, 15)]
        pages = fun.sheet(self.dir, tl)
        self.assertEqual([p.name for p in pages], ['sheet-01.jpg', 'sheet-02.jpg', 'sheet-03.jpg'])
        self.assertEqual(fun.sheet_names(self.dir), [p.name for p in pages])                 # (the old one is gone)
        for p in pages:
            self.assertLessEqual(max(cv2.imdecode(np.fromfile(p, np.uint8), 1).shape), fun.SHEET_LONG)
        self.assertIn('polish/fun/sheet-01.jpg to sheet-03.jpg', ' '.join(fun.critic_lines(self.dir, tl)))
        self.assertEqual((fun.sheet(self.dir, {**tl, 'stops': []}), fun.sheet_names(self.dir)), ([], []))

    def test_a_silent_clip_gets_a_sound_of_the_shelf(self):
        """28 Dec 2026: a clip without sound stopped the video: 3.4 seconds of nothing."""
        f, s = self.dir / 'silent.mp4', self.dir / 'late.wav'
        ff('-f', 'lavfi', '-i', f'testsrc=s={W}x{H}:r=25:d=2', f)
        ff('-f', 'lavfi', '-i', 'aevalsrc=if(gt(t\\,0.5)\\,0.4*sin(2*PI*440*t)\\,0):s=48000:d=1.5', s)
        clip, sound = fun.add(f, 'Jatayu looks', 'fail', quiet=True), fun.add(s, 'conch', 'fail', quiet=True)
        self.assertFalse(clip.get('sound'))
        tl = {'fps': '25/1', 'width': W, 'height': H, 'gaming': {}, 'tracks': {'V1': [], 'V2': []}}
        job = {'id': 'U1', 'kind': 'meme', 't': 4.0, 's': 1.6, 'stop': True, 'item': clip['id'], 'row': clip}
        quiet, _ = fun.stop_clip(job, tl, self.dir / 'stops')
        heard, n = fun.stop_clip({**job, 'heard': sound}, tl, self.dir / 'stops')
        self.assertNotEqual(quiet.name, heard.name)
        self.assertEqual(n, 40)

        def loud(path):
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True).stdout
            return np.abs(np.frombuffer(raw, np.int16)).reshape(-1, 800).max(1)
        self.assertEqual(int(loud(quiet).max()), 0)
        self.assertGreater(int(loud(heard)[:3].min()), 300)              # from the first moment: the file's own quiet start is skipped

    def test_his_webcam_stays_when_a_frozen_picture_goes_closer(self):
        """Found on 27 Dec 2026 in three videos: the picture went closer to the game and half of his face left it."""
        cam = {'x': int(0.78 * W), 'y': int(0.34 * H), 'w': int(0.2 * W), 'h': int(0.2 * W), 'shape': 'circle'}
        tl = {'fps': '25/1', 'width': W, 'height': H, 'gaming': {'webcam': cam}, 'tracks': {'V1': [], 'V2': []}}
        job = {'id': 'U1', 'kind': 'freeze', 't': 4.0, 's': 1.0, 'to': (0.1, 0.5), 'push': 0.5, 'grey': False}
        self.assertEqual(fun.held_webcam(tl, job), cam)
        self.assertIsNone(fun.held_webcam(tl, {**job, 'to': (0.88, 0.5)}))            # it goes to him
        self.assertIsNone(fun.held_webcam(tl, {**job, 'to': None}))
        self.assertIsNone(fun.held_webcam({**tl, 'tracks': {'V2': [{'rec_f': 80, 'len_f': 40}]}}, job))      # his large face, a clip
        self.assertIsNone(fun.held_webcam({**tl, 'gaming': {}}, job))
        still = np.full((H, W, 3), (40, 90, 40), np.uint8)
        yy, xx = np.mgrid[:H, :W]
        still[(xx - cam['x'] - cam['w'] / 2) ** 2 + (yy - cam['y'] - cam['h'] / 2) ** 2 <= (cam['w'] / 2) ** 2] = (220, 30, 30)
        game, him = fun.without_webcam(still, cam)
        self.assertLess(int(np.abs(game.astype(int) - (40, 90, 40)).max()), 25)       # nothing of him is left in the game's picture
        with mock.patch.object(fun, 'picture_at', lambda *a: still):
            out, n = fun.stop_clip({**job, 'sound': False}, tl, self.dir / 'stops')
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(out), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        last = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)[-1].astype(int)
        red = (last[..., 0] > 150) & (last[..., 1] < 90)
        self.assertAlmostEqual(np.argwhere(red)[:, 1].mean(), cam['x'] + cam['w'] / 2, delta=3)
        self.assertAlmostEqual(int(red.sum()) / (np.pi * (cam['w'] / 2) ** 2), 1.0, delta=0.12)              # one of him, whole, his size

    def test_their_faces_stand_beside_the_clip(self):
        """EK-054, his idea of 1 January 2027: a film line about the ones who play, and their faces beside it."""
        rec, line = self.dir / 'rec.mp4', self.dir / 'line.mp4'
        cam = {'x': 240, 'y': 100, 'w': 60, 'h': 40}
        # (the webcam is red, and green from second 6 on: which seconds of it are shown can be seen)
        ff('-f', 'lavfi', '-i', f'color=0x202020:s={W}x{H}:r=25:d=12', '-vf', "drawbox=240:100:60:40:red:fill,drawbox=240:100:60:40:green:fill:enable='gte(t,6)'", '-pix_fmt', 'yuv420p', rec)
        ff('-f', 'lavfi', '-i', f'color=0x2030C0:s={W}x{H}:r=25:d=2', '-pix_fmt', 'yuv420p', line)
        row = fun.add(line, 'a film line', 'cheeky', quiet=True)
        tl = {'fps': '25/1', 'width': W, 'height': H, 'gaming': {'webcam': cam}, 'media': {'m1': {'path': str(rec)}},
              'tracks': {'V1': [{'rec_f': 0, 'len_f': 50, 'src_in': 1.0, 'media': 'm1'}, {'rec_f': 50, 'len_f': 100, 'src_in': 6.0, 'media': 'm1'}], 'V2': []}}
        job = {'id': 'U1', 'kind': 'meme', 't': 2.0, 's': 1.2, 'stop': True, 'item': row['id'], 'row': {**row, 'kind': 'full'}, 'with_faces': 'right'}
        him = fun.faces_beside(job, tl)
        self.assertEqual((him['side'], him['cam'], him['path']), ('right', cam, str(rec)))
        self.assertAlmostEqual(him['from'], 1.0 + 49 / 25 - 1.2, places=2)           # (what they looked like just before, on this side of the cut)
        self.assertAlmostEqual(fun.faces_beside({**job, 't': 3.0, 'faces_at': -0.5}, tl)['from'], 6.0 + 11 / 25, delta=0.05)
        for none in ({'with_faces': None}, {'row': {**row, 'kind': 'clip'}}, {'t': 9.0}):
            self.assertIsNone(fun.faces_beside({**job, **none}, tl), none)
        self.assertIsNone(fun.faces_beside(job, {**tl, 'gaming': {}}))

        def half(path, x, n=12):
            raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
            return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)[n][H // 2, x].astype(int)
        out, n = fun.stop_clip(job, tl, self.dir / 'stops')
        self.assertEqual((n, frames_of(out)), (30, 30))
        self.assertTrue(half(out, int(0.75 * W))[0] > 150 and half(out, int(0.2 * W))[2] > 120, (half(out, int(0.75 * W)), half(out, int(0.2 * W))))      # the faces right, the clip left
        other, _ = fun.stop_clip({**job, 'with_faces': 'left', 'label': 'Hum'}, tl, self.dir / 'stops')
        self.assertTrue(half(other, int(0.12 * W))[0] > 150 and half(other, int(0.85 * W))[2] > 120)
        later, _ = fun.stop_clip({**job, 't': 3.5}, {**tl, 'tracks': {'V1': tl['tracks']['V1'], 'V2': []}}, self.dir / 'stops')
        self.assertNotEqual(later.name, out.name)                                     # (other seconds of them: another file)
        self.assertGreater(half(later, int(0.75 * W))[1], 90)

    def test_a_joke_a_black_cut_a_freeze_and_a_sound(self):
        beep = self.dir / 'beep.wav'
        ff('-f', 'lavfi', '-i', 'sine=440:d=0.5', beep)
        fun.add(beep, 'beep', 'fail', quiet=True)
        items = [{'id': 'U1', 'kind': 'joke', 'text': 'bas ek phal', 'item': 'beep', 'sound': False, 'anchor': {'event': 'F01'}}, {'id': 'U2', 'kind': 'black', 'anchor': {'event': 'X1'}, 's': 1.0},
                 {'id': 'U3', 'kind': 'freeze', 'item': 'beep', 'anchor': {'event': 'X1'}, 'after': 5.0}, {'id': 'U4', 'kind': 'sound', 'item': 'beep', 'anchor': {'event': 'F01'}}]
        tl, sounds, report = self.build(items)
        self.assertEqual([(x['id'], x['rec_f'], x['len_f'], x['hook']) for x in tl['tracks']['V6']], [('U1', 125, 60, False)])
        self.assertEqual([(s['id'], s['f'], s['len_f']) for s in tl['stops']], [('U2', 300, 25), ('U3', 425, 40)])
        self.assertEqual([frames_of(s['path']) for s in tl['stops']], [25, 40])
        self.assertLess(max(colour_at(tl['stops'][0]['path'], 12)), 25)
        self.assertEqual([q['id'] for q in sounds], ['U4'])
        self.assertEqual((tl['tracks']['V6'][0]['label'], tl['stops'][1]['label']), ('U1 joke: bas ek phal', 'U3 freeze: beep'))
        self.assertIn('beep', (self.dir / 'polish' / 'fun-credits.md').read_text(encoding='utf-8'))
        first = {p: p.stat().st_mtime_ns for p in (self.dir / 'polish' / 'fun').rglob('*') if p.is_file()}
        self.build(items[:2])                              # (what stayed the same is not drawn again, what left is gone)
        now = {p: p.stat().st_mtime_ns for p in (self.dir / 'polish' / 'fun').rglob('*') if p.is_file()}
        self.assertTrue(now and all(first.get(p) == t for p, t in now.items()))
        self.assertFalse(any(p.name.startswith('U3') for p in now))

    def sticker(self, name, w=120, h=120):
        """A moving sticker: a red square in the middle of a see-through picture (an animated WebP, as they come)."""
        from PIL import Image
        pics = []
        for k in range(3):
            im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            im.paste((255, 0, 0, 255), (w // 4, h // 4, 3 * w // 4, 3 * h // 4 - k))
            pics.append(im)
        f = self.dir / f'{name}.webp'
        pics[0].save(f, save_all=True, append_images=pics[1:], duration=100, loop=0, lossless=True)
        return self.row(name, kind='sticker', path=str(f), w=w, h=h, sound=False, s=None)

    def test_the_words_of_a_stop_move_and_a_title_and_bars_are_clips(self):
        """EK-043, through the whole way: a black card, a frozen picture and the last card with a moving text, a title, the film bars."""
        items = [{'id': 'U1', 'kind': 'title', 'text': 'Lanka', 'kicker': 'Subah', 'motion': 'spring', 'style': 'poster', 'anchor': {'event': 'F01'}, 's': 1.6},
                 {'id': 'U2', 'kind': 'black', 'text': 'JAI', 'motion': 'zoom', 'style': 'comic', 'sound': False, 'anchor': {'event': 'X1'}, 's': 1.2},
                 {'id': 'U3', 'kind': 'freeze', 'text': 'ram ram', 'motion': 'letters', 'sound': False, 'anchor': {'event': 'X1'}, 'after': 5.0},
                 {'id': 'U4', 'kind': 'endcard', 'text': 'Phir milenge', 'motion': 'open', 'style': 'comic', 'sound': False}]
        tl, _, report = self.build(items)
        self.assertEqual([(x['id'], x['fun'], x['len_f']) for x in tl['tracks']['V6']], [('U1', 'title', 40)], report)
        self.assertEqual([(s['id'], frames_of(s['path'])) for s in tl['stops']], [('U2', 30), ('U3', 40), ('U4', 75)], report)

        def lit(path, k):
            r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', f'select=eq(n\\,{k})', '-frames:v', '1', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'], capture_output=True)
            return float((np.frombuffer(r.stdout, np.uint8) > 120).mean())
        card = tl['stops'][0]['path']
        self.assertEqual(lit(card, 0), 0.0)                   # nothing yet, then the word, whole and still
        self.assertGreater(lit(card, 15), 0.002)
        self.assertAlmostEqual(lit(card, 14), lit(card, 18), delta=0.002)
        self.build([{**x, 'motion': None, 'style': None, 'design': 'plain'} for x in items[1:2]])
        still = next(iter((self.dir / 'polish' / 'fun').glob('U2-*.mp4')))
        self.assertGreater(lit(still, 0), 0.002)              # without a movement: there from its first picture, as before

    def test_a_sticker_may_stop_the_video_too(self):
        """The first videos of his streams: a monkey with "stop" gave an empty file. The game's picture stands still behind it."""
        self.sticker('hanuman')
        tl, _, report = self.build([{'id': 'U1', 'kind': 'meme', 'item': 'hanuman', 'stop': True, 'anchor': {'event': 'X1'}, 's': 1.0, 'where': 'center'}])
        self.assertEqual([(s['id'], frames_of(s['path'])) for s in tl['stops']], [('U1', 25)], report)
        r, g, _ = colour_at(tl['stops'][0]['path'], 12)[:3]
        self.assertTrue(r > g + 5 and g > 40, (r, g))                               # (the sticker, and the game's grey round it)

    def test_what_falls_over_the_whole_picture_fills_it(self):
        self.sticker('flowers')
        for more in ({'where': 'fill'}, {}):
            if not more:
                self.row('flowers', kind='sticker', path=str(self.dir / 'flowers.webp'), w=120, h=120, sound=False, s=None, fill=True)
            job = {'id': 'U1', 'kind': 'meme', 's': 1.0, 't': 5.0, 'row': next(r for r in fun.shelf() if r['id'] == 'flowers'), **more}
            page = list(fd.frames(fun.drawing(job, {'width': W, 'height': H, 'fps': '25/1', 'gaming': {}, 'tracks': {}}, []), W, H, 10))[5]
            xs = np.where((page[..., 3] > 128).any(0))[0]
            self.assertAlmostEqual((xs[-1] - xs[0]) / W, 0.5, delta=0.03)             # its square is half as wide as the sticker: the sticker is as wide as the picture

    def test_off_leaves_nothing(self):
        tl, sounds, _ = self.build([{'id': 'U2', 'kind': 'black', 'anchor': {'event': 'X1'}}], want=False)
        self.assertEqual((tl['tracks']['V6'], sounds, tl.get('stops')), ([], [], None))


class Where(unittest.TestCase):
    def test_never_on_his_webcam(self):
        cam = [((0.8, 0.4, 1.0, 0.8), 3.0)]
        x, y = fun.spot(0.25, 0.4, cam, [fun.PLACES['right'], fun.PLACES['left']])
        self.assertLess(x, 0.4)
        self.assertEqual(fun.spot(0.2, 0.2, [], [(0.99, 0.99)]), (0.88, 0.87))      # (always inside the picture)


class OffHisLargeFace(Work):
    """EK-055: a written line that nobody gave a place never lies on his large face, as large as the line really is, in the picture that really stands there."""
    CAM = {'x': 243, 'y': 68, 'w': 76, 'h': 44, 'shape': 'rect'}

    def timeline(self, move='glide', then=()):
        """His face large from second 2 to second 5 (then: what the recording plays after second 5, when it is cut there)."""
        v1 = [{'media': 'm1', 'src_in': 0.0, 'src_out': 5.0, 'rec_f': 0, 'len_f': 125}, {'media': 'm1', 'src_in': (then or [5.0])[0], 'src_out': (then or [5.0])[0] + 5.0, 'rec_f': 125, 'len_f': 125}]
        return {'fps': '25/1', 'width': W, 'height': H, 'frames': 250, 'duration': 10.0, 'gaming': {'webcam': self.CAM},
                'tracks': {'V1': v1, 'V2': [{'media': 'view-F1', 'rec_f': 50, 'len_f': 75, 'view': 'F1', 'move': move, 'layout': 'full'}]}}

    def drawn(self, tl, wide=0.9, high=0.1, off=True, story=(), **job):
        """draw_texts with a browser that draws every line so wide and so high -> (the places it was asked to draw at, what the build says, the answer)"""
        asked, said = [], []

        def draw(todo, folder, *_):
            out = {}
            for x in todo:
                asked.append((x['cx'], x['cy']))
                w, h = wide * W, high * H
                cx, cy = min(max(x['cx'] * W, w / 2), W - w / 2), min(max(x['cy'] * H, h / 2), H - h / 2)
                out[x['id']] = {'region': [int(cx - w / 2), int(cy - h / 2), int(w), int(h)], 'at': [0, 1], 'folder': str(Path(folder) / f'{x["id"]}-{len(asked)}')}
            return out
        j = {'id': 'JN', 'kind': 'freeze', 'design': 'dry', 'text': 'Pul banane aaya tha, pahad le aaya', 't': 3.5, 's': 2.6, 'stop': True, 'row': None, **job}
        with mock.patch.dict(jokes._ANSWER, {'ready': True}), mock.patch.object(jokes, 'draw', draw):
            got = fun.draw_texts([j], tl, self.dir, list(story), said, False, off)
        return asked, said, got

    def test_a_line_wider_than_its_design_goes_to_the_next_place(self):
        story = [(3.0, 'the game writes below')]           # (so it starts at "top", and a long line reaches his face from there)
        asked, said, got = self.drawn(self.timeline(), high=0.16, story=story)
        self.assertEqual(asked[0][1], fun.PLACES['top-left'][1])      # (by its design's usual width it was free there)
        self.assertEqual(asked[1], fun.PLACES['top-high'])
        self.assertIn('on your large face', said[0])
        self.assertEqual([Path(got['JN'][k]).name for k in ('folder', 'first')], ['JN-2', 'JN-1'])      # (both stay on the disk: the next build measures the first again)
        self.assertEqual(self.drawn(self.timeline(), high=0.16, story=story, where='left')[0], [fun.PLACES['left']])      # ("where" wins)
        asked, said, _ = self.drawn(self.timeline(), high=0.16, story=story, off=False)
        self.assertEqual((len(asked), said), (1, []))      # (as before)

    def test_a_line_that_stands_well_is_drawn_once(self):
        asked, said, got = self.drawn(self.timeline())
        self.assertEqual((asked, said), ([fun.PLACES['bottom-low']], []))
        self.assertNotIn('first', got['JN'])

    def test_the_picture_that_stands_there_counts(self):
        at = lambda tl, t, s=0.0: funplace.large_face(tl, *((t - 1.5 / 25, 0.0) if not s else (t, s)))
        self.assertIsNone(at(self.timeline(), 5.0))        # (the end of a glide: his face is small again in the picture that stands)
        large = at(self.timeline(then=[9.0]), 5.0)         # (cut right after it: large to its last picture, and that one stands)
        self.assertGreater(large[2] - large[0], 1.5 * self.CAM['w'] / W)
        self.assertIsNone(at(self.timeline(then=[9.0]), 5.3))
        self.assertIsNone(at(self.timeline(), 1.9))
        self.assertIsNotNone(at(self.timeline(), 1.0, 1.5))       # (over the running game: it gets large while the line stands)
        big = self.timeline()
        big['tracks'] = {**big['tracks'], 'V5': [{'media': 'view-F1', 'rec_f': 50, 'len_f': 75, 'view': 'F1'}], 'V2': []}
        x0, _, x1, _ = at(big, 3.5)                         # (the big one in the middle)
        self.assertAlmostEqual((x0 + x1) / 2, 0.5)
        self.assertIsNone(funplace.large_face({**self.timeline(), 'gaming': {}}, 3.5, 0.0))

    def test_nowhere_to_go_is_said(self):
        asked, said, _ = self.drawn(self.timeline(), high=0.8)
        self.assertEqual(len(asked), 1)
        self.assertTrue(said[0].startswith('! JN') and 'no other place is free' in said[0])

    def test_only_videos_begun_from_that_day_on(self):
        for made, own, want in (('2027-01-01T18:30:00', {}, False), ('2027-01-02T20:00:00', {}, True), ('2026-12-30', {'joke_off_face': True}, True), ('2027-02-01', {'joke_off_face': False}, False)):
            save_json(self.dir / 'project.json', {'created': made, **own})
            self.assertIs(funplace.on(self.dir), want, (made, own))

    def test_the_letters_without_their_glow(self):
        import cv2
        pic = np.zeros((60, 200, 4), np.uint8)
        pic[..., 3] = 90                                    # (a soft glow all over the piece)
        pic[20:40, 50:150] = 255
        (self.dir / 'd').mkdir()
        cv2.imencode('.png', pic)[1].tofile(self.dir / 'd' / 's_00001.png')
        drawn = {'region': [100, 100, 200, 60], 'at': [0, 1, 1, 1], 'folder': str(self.dir / 'd')}
        self.assertEqual(funplace.letters(drawn, 1000, 1000), (0.15, 0.12, 0.25, 0.14))
        self.assertEqual(funplace.letters({**drawn, 'folder': 'gone'}, 1000, 1000), (0.1, 0.1, 0.3, 0.16))


class Drawing(unittest.TestCase):
    def test_words_have_a_black_edge(self):
        p = fd.words_picture('KYA', 1280, 720)
        self.assertEqual(p.shape[2], 4)
        solid = p[p[..., 3] > 250][:, :3]
        self.assertTrue((solid.min(1) > 240).any() and (solid.max(1) < 15).any())

    def test_single_words_come_and_go(self):
        job = {'kind': 'words', 'dur': 1.0, 'cx': 0.5, 'cy': 0.5, 'h': 0.12, 'list': [[0.0, 0.3, 'EK'], [0.5, 1.0, 'DO']]}
        seen = [bool(p[..., 3].any()) for p in fd.frames(job, W, H, 10)]
        self.assertEqual(seen, [True, True, True, False, False, True, True, True, True, True])

    def test_green_goes(self):
        green = np.zeros((4, 90, 160, 3), np.uint8)
        green[..., 1] = 208
        self.assertIsNotNone(fd.screen_of(green))
        self.assertIsNone(fd.screen_of(np.random.default_rng(1).integers(0, 255, (4, 90, 160, 3), np.uint8)))


class TheVideoWaits(Work):
    """A stop: its time is in what is shown, never in timeline.json."""

    def stops(self, *at):
        clip = self.dir / 'stop.mp4'
        clip.touch()
        return [{'id': f'U{k}', 'f': f, 'len_f': n, 'path': str(clip), 'label': f'U{k} meme: x'} for k, (f, n) in enumerate(at, 1)]

    def whole(self, out):
        for name in ('V1', 'A1'):                          # no gap, nothing over another
            at = 0
            for x in out['tracks'][name]:
                self.assertEqual(x['rec_f'], at, name)
                at += x['len_f']
            self.assertEqual(at, out['frames'], name)

    def test_everything_after_it_comes_later(self):
        t = two_lines_in_front()
        t.pop('cold_open')
        n = t['frames']
        t['stops'] = self.stops((30, 25), (120, 10))
        out = tlm.with_cold_open(t)
        self.assertEqual(out['frames'], n + 35)
        self.whole(out)
        self.assertEqual([(x['rec_f'], x['len_f']) for x in out['tracks']['V1'] if x.get('stop')], [(30, 25), (145, 10)])
        self.assertEqual(t['frames'], n)                   # (the timeline itself is as it was)
        self.assertEqual(out['stops'], [])

    def test_after_a_clean_up_the_finished_video_is_as_long_as_it_is(self):
        t = two_lines_in_front()
        front = tlm.front_frames(t)
        t['stops'] = self.stops((30, 25), (120, 10))
        times = [0.0, 29 / 25, 30 / 25, 5.0, t['frames'] / 25]
        before = [tlm.later(t, x) for x in times]
        self.assertAlmostEqual(before[-1], (front + t['frames'] + 35) / 25, places=4)
        for s in t['stops']:
            Path(s['path']).unlink(missing_ok=True)
        self.assertEqual([tlm.later(t, x) for x in times], before)                        # (what points into the finished video: its stops are still in there)
        self.assertEqual((tlm.stop_frames(t, finished=True), tlm.stop_frames(t)), (35, 0))
        self.assertEqual(tlm.with_cold_open(t)['frames'], front + t['frames'])            # (what builds one: only what has its file)

    def test_the_last_picture_waits(self):
        t = two_lines_in_front()
        n = t['frames']
        t['stops'] = self.stops((n, 50))
        out = tlm.with_cold_open(t)
        self.whole(out)
        self.assertEqual((out['tracks']['V1'][-1].get('stop'), out['tracks']['V1'][-1]['len_f']), ('U1', 50))

    def test_with_the_opening_in_front(self):
        t = two_lines_in_front()
        front = tlm.front_frames(t)
        t['stops'] = self.stops((30, 25))
        out = tlm.with_cold_open(t)
        self.whole(out)
        self.assertEqual([x['rec_f'] for x in out['tracks']['V1'] if x.get('stop')], [front + 30])       # (never in the opening)
        fps = 25
        self.assertAlmostEqual(tlm.later(t, 29 / fps), (front + 29) / fps, places=4)
        self.assertAlmostEqual(tlm.later(t, 31 / fps), (front + 31 + 25) / fps, places=4)

    def test_captions_and_sounds(self):
        t = two_lines_in_front()
        t.pop('cold_open')
        t['stops'] = self.stops((50, 25))
        self.assertEqual(captions.with_cold_open([(1.0, 1.5, 'a'), (3.0, 3.5, 'b')], t), [(1.0, 1.5, 'a'), (4.0, 4.5, 'b')])
        t['tracks']['A3'] = [{'media': 's', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 40, 'len_f': 50}]
        a3 = tlm.with_cold_open(t)['tracks']['A3']
        self.assertEqual([(x['rec_f'], x['len_f']) for x in a3], [(40, 50)])         # (a sound plays on, in one piece)

    def test_the_preview_has_it_too(self):
        a, b = self.dir / 'a.mp4', self.dir / 'b.mp4'
        enc = ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p']
        ff('-f', 'lavfi', '-i', f'color=blue:s={W}x{H}:r=25:d=2', '-f', 'lavfi', '-i', 'sine=440:d=2', *enc, '-c:a', 'aac', '-shortest', a)
        ff('-f', 'lavfi', '-i', f'color=red:s={W}x{H}:r=25:d=1', '-f', 'lavfi', '-i', 'sine=880:d=1', *enc, '-c:a', 'aac', '-shortest', b)
        t = {'fps': '25/1', 'frames': 50, 'tracks': {}, 'media': {}, 'stops': [{'id': 'U1', 'f': 20, 'len_f': 15, 'path': str(b)}]}
        out = preview.add_stops(a, t, enc, self.dir)
        self.assertEqual(frames_of(out), 65)
        red = [colour_at(out, k)[0] > 150 for k in (18, 21, 33, 36)]
        self.assertEqual(red, [False, True, True, False])


if __name__ == '__main__':
    unittest.main()
