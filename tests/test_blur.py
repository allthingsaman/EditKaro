"""EK-022 phase 1: the blur of the room behind him only after his yes, and only where he is seen. A clip on V1 stays in one
piece, and the copy stays frame on frame with the recording. No model and no internet: a made-up recording whose frames carry
their own number, a made-up outline.

    python run.py test
"""
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import bgblur, export  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from tests.test_polish import tl  # noqa: E402

FFMPEG = shutil.which('ffmpeg')
H = int(bgblur.HANDLE_S * 25)                   # half a second of room, in frames


def clip(a, b, media='b1', **more):
    """A clip on V2 from second a to b of the edit."""
    return {'media': media, 'src_in': 0.0, 'src_out': float(b - a), 'rec_f': int(a * 25), 'len_f': int((b - a) * 25),
            'layout': 'full', **more}


def with_clips(*clips, n=1, piece_f=500):
    """An edit of n clips of him (20 s each, from 10 s of the recording) with these clips over it."""
    t = tl(n, piece_f)
    t['media']['b1'] = {'path': '/x/lanka.mp4', 'kind': 'asset', 'fps': '25/1', 'duration': 60.0, 'width': 1920, 'height': 1080}
    t['tracks']['V2'] = list(clips)
    return t


class OnlyAfterHisYes(unittest.TestCase):
    """The owner (25 Dec 2026): the blur is never applied by itself; one picture before and after, the minutes, yes or no."""

    def test_nothing_is_blurred_before_his_yes(self):
        t = with_clips()
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            save_json(pdir / 'project.json', {})
            save_json(bgblur.state_file(pdir), {'room': {'detail': 0.04, 'busy': True}})     # a busy room
            for cfg in ({}, {'background_blur': 'ask'}, {'background_blur': 'something'}):
                self.assertEqual(bgblur.mode(cfg), 'ask')
                self.assertIs(bgblur.wanted(pdir, cfg), False)
                self.assertEqual(bgblur.export_note(pdir, t, 0, cfg), '')        # export doesn't ask for it either
            self.assertEqual(bgblur.attach(pdir, t), 0)
            self.assertIsNone(bgblur.answer(pdir))
            save_json(pdir / 'project.json', {'background_blur': True})          # his yes
            self.assertIs(bgblur.wanted(pdir, {}), True)
            self.assertIs(bgblur.wanted(pdir, {'background_blur': 'off'}), False)
            bgblur.turn_off(pdir)                                                # his no
            self.assertIs(bgblur.wanted(pdir, {}), False)
            self.assertIs(bgblur.answer(pdir), False)

    def _run(self, pdir, *args, cfg=None):
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['blur', pdir.name, *args]), redirect_stdout(out), \
                mock.patch.object(bgblur, 'project_dir', return_value=pdir), \
                mock.patch.object(bgblur, 'settings', return_value=cfg or {}):
            bgblur.main()
        return out.getvalue()

    def test_his_answers_are_kept(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            pdir.mkdir()
            save_json(pdir / 'project.json', {'title': 'Lanka'})
            save_json(pdir / 'timeline.json', with_clips())
            self.assertIn('not asked again', self._run(pdir, '--yes'))
            self.assertEqual(load_json(pdir / 'project.json'), {'title': 'Lanka', 'background_blur': True})
            no = self._run(pdir, '--off')
            self.assertIn('Power Window', no)                                   # how to do it by hand
            self.assertIn('Studio', no)
            self.assertIs(load_json(pdir / 'project.json')['background_blur'], False)
            with mock.patch.object(bgblur, 'session', side_effect=AssertionError('no model for a question answered')):
                self.assertIn('nothing to ask', self._run(pdir, '--offer'))
            self.assertNotIn('Power Window', self._run(pdir, '--off', cfg={'background_blur': 'auto'}))
            self._run(pdir, '--keep-sharp', '0:12-0:14', '--yes')                # "blur it, but not that scene", in one go
            self.assertEqual(load_json(pdir / 'project.json'), {'title': 'Lanka', 'background_blur': True, 'blur_keep_sharp': ['0:12-0:14']})
            self._run(pdir, '--keep-sharp', 'none')
            self.assertEqual(load_json(pdir / 'project.json'), {'title': 'Lanka', 'background_blur': True})

    def test_a_vertical_recording_is_not_blown_up(self):
        for src, want in (((3840, 2160), (1920, 1080)), ((1920, 1080), (1920, 1080)), ((1080, 1920), (1080, 1920)), ((2160, 3840), (1080, 1920)),
                          ((1440, 1080), (1920, 1440))):
            self.assertEqual(bgblur.work_size(*src), want)

    def test_the_minutes_are_near_the_measured_ones(self):
        # 2:57 of a real edit on an RTX 3050 laptop card (25 Dec 2026, EK-022 phase 2): 557 s for 6,365 blurred pictures in 29 parts,
        # 4,283 packed ones and one wall still to learn, at 0.053-0.058 s a picture
        left = {'blur': 6365, 'sharp': 4283, 'parts': 29, 'plates': 1}
        self.assertLess(abs(bgblur.seconds_for(left, gpu=True) - 557), 0.1 * 557)
        self.assertLess(abs(bgblur.seconds_for(left, 0.053, True) - 557), 0.1 * 557)
        self.assertEqual(bgblur.seconds_for({**left, 'blur': 0, 'sharp': 0, 'parts': 0}, gpu=True), 0)

    def test_resolve_sees_an_answer_given_after_the_export(self):
        """The question comes after the storyboard, when the Resolve files are made already: they are made again."""
        import os
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            edit, copy = pdir / 'resolve' / 'edit.json', pdir / 'resolve' / 'media' / 'raw.blur.mov'
            save_json(edit, {'clips': [{'path': '/x/raw.mp4'}]})
            save_json(pdir / 'project.json', {})
            self.assertFalse(bgblur.changed_since(pdir, edit))                   # not asked, or a no: as exported
            save_json(pdir / 'project.json', {'background_blur': True})
            self.assertFalse(bgblur.changed_since(pdir, edit))                   # a yes, not made yet
            copy.parent.mkdir()
            copy.write_bytes(b'x')
            os.utime(copy, (edit.stat().st_mtime + 60,) * 2)
            self.assertTrue(bgblur.changed_since(pdir, edit))                    # made since
            save_json(edit, {'clips': [{'path': str(copy)}]})
            os.utime(edit, (copy.stat().st_mtime + 60,) * 2)
            self.assertFalse(bgblur.changed_since(pdir, edit))
            save_json(pdir / 'project.json', {'background_blur': False})
            self.assertTrue(bgblur.changed_since(pdir, edit))                    # "no blur" after all

    def test_the_question_is_due_once(self):
        t = with_clips()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(bgblur, 'settings', return_value={}):
            pdir = Path(d)
            save_json(pdir / 'project.json', {})
            self.assertTrue(bgblur.question_due(pdir, t))                       # the room not looked at yet
            save_json(bgblur.state_file(pdir), {'room': {'busy': False}})
            self.assertFalse(bgblur.question_due(pdir, t))                      # a plain wall
            save_json(bgblur.state_file(pdir), {'room': {'busy': True}})
            self.assertTrue(bgblur.question_due(pdir, t))
            save_json(pdir / 'project.json', {'background_blur': False})
            self.assertFalse(bgblur.question_due(pdir, t))                      # answered

    def test_a_plain_wall_is_not_asked_about(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            pdir.mkdir()
            save_json(pdir / 'project.json', {})
            save_json(pdir / 'timeline.json', with_clips())
            save_json(bgblur.state_file(pdir), {'room': {'detail': 0.0, 'busy': False}})
            with mock.patch.object(bgblur, 'session', return_value=mock.Mock(on_gpu=False)), \
                    mock.patch.object(bgblur, 'hard_moments', side_effect=AssertionError('no pictures')):
                got = self._run(pdir, '--offer')
            self.assertIn('plain', got)
            self.assertNotIn('ASK', got)
            self.assertFalse((pdir / 'blur' / 'BEFORE.jpg').exists())


class OnlyWhereHeIsSeen(unittest.TestCase):

    def soft(self, t, **kw):
        return bgblur.seen_spans(t, **{'cfg': {}, **kw})['/x/raw.mp4']

    def test_a_full_screen_clip_hides_a_small_one_does_not(self):
        t = with_clips(clip(4, 10), clip(12, 16, layout='corner', box={'scale': 0.3, 'cx': 0.8, 'cy': 0.2}))
        must, soft = self.soft(t)
        # the recording's 10-30 s: the clip hides its 14-20 s; half a second more is blurred on each side
        self.assertEqual(must, [[250, 350], [500, 750]])
        self.assertEqual(soft, [[250 - H, 350 + H], [500 - H, 750 + H]])
        t['tracks']['V2'][0]['layout'] = 'ring'
        t['tracks']['V2'][0]['ring'] = 'R1'
        self.assertEqual(self.soft(t)[0], [[250, 750]])                         # photos around his face: he is seen
        t = with_clips(clip(4, 10))
        self.assertEqual(self.soft(t, cfg={'background_blur_visible_only': False})[1], [[250 - H, 750 + H]])   # the way back
        for old in ('auto', 'always'):                  # these two do exactly what they did: all of his talking
            self.assertEqual(self.soft(t, cfg={'background_blur': old})[1], [[250 - H, 750 + H]])
            self.assertNotEqual(self.soft(t, cfg={'background_blur': old, 'background_blur_visible_only': True})[1], [[250 - H, 750 + H]])

    def test_a_short_clip_is_not_worth_a_part_of_its_own(self):
        self.assertEqual(self.soft(with_clips(clip(5, 6.5)))[1], [[250 - H, 750 + H]])   # 0.5 s would be left
        self.assertEqual(len(self.soft(with_clips(clip(5, 7.5)))[1]), 2)

    def test_what_a_clip_does_not_cover_stays_blurred(self):
        with tempfile.TemporaryDirectory() as d:
            from PIL import Image
            png = Path(d) / 'crown.png'
            Image.new('RGBA', (64, 36), (0, 0, 0, 0)).save(png)
            t = with_clips(clip(4, 10, media='s1', still=True))
            t['media']['s1'] = {'path': str(png), 'kind': 'still'}
            self.assertEqual(self.soft(t)[0], [[250, 750]])                     # a see-through picture
            Image.new('RGB', (64, 36), (9, 9, 9)).save(png)
            self.assertEqual(len(self.soft(t)[0]), 2)
        t = with_clips(clip(4, 10))
        t['media']['b1']['height'] = 800
        with mock.patch('editkaro.fit.mode', return_value='as_is'):             # a wide film as it is: he shows above it
            self.assertEqual(self.soft(t)[0], [[250, 750]])
        self.assertEqual(len(self.soft(t)[0]), 2)                               # filled up, as normal: hidden

    def test_the_opening_shows_what_the_video_hides(self):
        """A graphic or a clip in the cold open is where it is there; a tail plays with nothing over it."""
        t = with_clips(clip(4, 10))
        t['cold_open'] = {'f0': 75, 'f1': 125, 'len_f': 50, 't0': 3.0, 't1': 5.0,
                          'tail': [{'media': 'm1', 'src_in': 15.0, 'src_out': 16.0, 'len_f': 25}]}
        self.assertEqual(self.soft(t)[0], [[250, 350], [375, 400], [500, 750]])     # 15-16 s: hidden later, seen in it

    def test_the_last_frame_may_be_held(self):
        t = with_clips(clip(12, 20))                                            # a clip to the very end
        must, soft = self.soft(t)
        self.assertEqual(must, [[250, 550]])
        self.assertEqual(soft, [[250 - H, 550 + H], [750 - H, 750 + H]])
        t['hold'] = {'media': 'hold', 'len_f': 50}
        self.assertEqual(self.soft(t)[0], [[250, 550], [748, 750]])

    def test_a_scene_he_names_stays_sharp(self):
        t = with_clips(n=2)
        t['tracks']['V1'][1].update(src_in=40.0, src_out=60.0)                  # 10-30 s and 40-60 s of the recording
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            save_json(pdir / 'project.json', {'sources': [{'path': '/x/raw.mp4', 'offset': 0.0, 'duration': 100.0}]})
            save_json(pdir / 'transcript' / 'words.json', [{'w': w, 's': s, 'e': s + 0.4} for w, s in
                                                           (('Ram', 10.2), ('Sita', 15.0), ('yeh', 40.3), ('kamra', 59.2))])
            save_json(pdir / 'transcript' / 'sentences.json', [{'n': 1, 'i0': 0, 'i1': 1}, {'n': 2, 'i0': 2, 'i1': 3}])

            def named(*wishes):
                return bgblur.named_scenes(pdir, t, list(wishes))
            self.assertEqual(named('L2'), ({'/x/raw.mp4': [[1000, 1500]]}, []))      # its words 40.3-59.6: the whole clip
            self.assertEqual(named('l1-L2')[0], {'/x/raw.mp4': [[250, 1500]]})
            self.assertEqual(named('0:20-0:25')[0], {'/x/raw.mp4': [[500, 625]]})
            self.assertEqual(named('part 1 20-25')[0], {'/x/raw.mp4': [[500, 625]]})
            self.assertEqual(named('L9', 'the room', 'part 3 1-2')[1], ['L9', 'the room', 'part 3 1-2'])
            must, soft = self.soft(t, leave=named('L2')[0])
            self.assertEqual((must, soft), ([[250, 750]], [[250 - H, 750 + H]]))
            must, soft = self.soft(t, leave=named('0:20-0:25')[0])
            self.assertEqual(must, [[250, 500], [625, 750], [1000, 1500]])
            self.assertEqual(soft[:2], [[250 - H, 500], [625, 750 + H]])        # sharp from its first frame to its last

    def test_a_shot_without_him_stays_as_recorded(self):
        """His face was not seen for a while: looked at once a second; only a real absence counts."""
        W_, H_ = 64, 36
        seen = np.concatenate([np.arange(0, 10, 0.1), np.arange(16, 30, 0.1), np.arange(31.5, 40, 0.1)])

        def look(there):
            """there(second) -> is he in the picture? The reading made up: a white picture when he is."""
            asked = []

            def popen(cmd, **kw):
                a, rate = float(cmd[cmd.index('-ss') + 1]), int(cmd[cmd.index('-vf') + 1].split(',')[0])
                n = int(round(float(cmd[cmd.index('-t') + 1]) * rate))
                asked.append((a, n))
                return mock.Mock(stdout=io.BytesIO(b''.join(bytes([255 if there(a + k / rate) else 0]) * (W_ * H_ * 3)
                                                            for k in range(n))))
            with mock.patch.object(bgblur, 'stretch_has_person', return_value=True), \
                    mock.patch.object(bgblur.hw, 'sampled', side_effect=lambda job, src, rate, w, h: ([], f'{rate}')), \
                    mock.patch.object(bgblur, 'outline', return_value=lambda rgb: rgb[..., 0].astype(np.float32) / 255), \
                    mock.patch.object(bgblur.subprocess, 'Popen', side_effect=popen):
                return bgblur.away(None, 'rec.mp4', 0.0, 40.0, 4 * W_, 4 * H_, seen), asked
        got, asked = look(lambda t: not 11 <= t < 15)
        self.assertEqual([(round(a), n) for a, n in asked], [(10, 6), (11, 10), (15, 11)])   # only where his face was missing
        self.assertEqual(len(got), 1)                                           # 2 s or more, then where exactly
        self.assertAlmostEqual(got[0][0], 11, delta=0.11)
        self.assertAlmostEqual(got[0][1], 15, delta=0.11)
        self.assertEqual(look(lambda t: True)[0], [])                           # his face turned away, not gone
        self.assertEqual(look(lambda t: not 12 <= t < 13)[0], [])               # a second out of the picture: still his shot
        for there, want in ((True, []), (False, [[0.0, 40.0]])):                # "auto", as before: three moments, all or nothing
            with mock.patch.object(bgblur, 'stretch_has_person', return_value=there), \
                    mock.patch.object(bgblur.subprocess, 'Popen', side_effect=AssertionError('looked closer')):
                self.assertEqual(bgblur.away(None, 'rec.mp4', 0.0, 40.0, 4 * W_, 4 * H_, seen, only=False), want)


class TheCopy(unittest.TestCase):

    def test_a_stretch_is_one_piece_whatever_it_is_made_of(self):
        soft, must = [[0, 100], [200, 300]], [[0, 90], [210, 300]]
        self.assertEqual(bgblur.tile([0, 300], soft, must, [], {}), [[0, 100, 'blur'], [100, 200, 'sharp'], [200, 300, 'blur']])
        self.assertIsNone(bgblur.tile([400, 500], soft, must, [], {}))           # nothing of him there: not in the copy
        # a clip made a little shorter or longer: what is made holds it, nothing new
        have = {'blur': [[0, 100], [200, 300]], 'sharp': [[100, 200]]}
        self.assertEqual(bgblur.tile([0, 300], [[0, 106], [190, 300]], [[0, 98], [200, 300]], [], have),
                         [[0, 100, 'blur'], [100, 200, 'sharp'], [200, 300, 'blur']])
        # the clip gone: only the part it hid is new
        self.assertEqual(bgblur.tile([0, 300], [[0, 300]], [[0, 300]], [], have),
                         [[0, 100, 'blur'], [100, 200, 'blur'], [200, 300, 'blur']])
        # a copy made before EK-022 (all of it blurred) is used as it is ...
        self.assertEqual(bgblur.tile([0, 300], soft, must, [], {'blur': [[0, 300]]}), [[0, 300, 'blur']])
        # ... but not over a scene he named
        self.assertEqual(bgblur.tile([0, 300], [[0, 50], [80, 300]], [], [[50, 80]], {'blur': [[0, 300]]}),
                         [[0, 50, 'blur'], [50, 80, 'sharp'], [80, 300, 'blur']])

    def test_a_clip_of_his_never_ends_where_a_hidden_part_starts(self):
        """V1 in Resolve: one row a stretch in the map, so every clip lies in the copy whole."""
        t = with_clips(clip(4, 10))
        m = t['media']['m1']
        m.update(blur_copy=__file__, blur_copy_map=[[9.5, 30.5, 0.0]], blur_sharp=[[350 + H, 500 - H]])
        pic = export.picture_for(t, t['tracks']['V1'][0], False)
        self.assertEqual((pic[0], pic[1], pic[2]), (__file__, 0.5, 20.5))
        self.assertEqual(bgblur.missing(t), 0)                                  # what is sharp there is hidden
        t['tracks']['V2'][0]['len_f'] -= 10                                     # trimmed a little: still inside the half second
        self.assertEqual(bgblur.missing(t), 0)
        t['tracks']['V2'][0]['len_f'] -= 50                                     # 2.4 s shorter: he shows, unblurred
        self.assertEqual(bgblur.missing(t), 1)
        m['blur_left'] = [[350, 500]]                                           # (a scene he named: meant to be sharp)
        self.assertEqual(bgblur.missing(t), 0)
        t['tracks']['V2'] = []
        del m['blur_left'], m['blur_sharp']                                     # a copy from before: all of it blurred
        self.assertEqual(bgblur.missing(t), 0)

    def test_the_pictures_keep_their_place_wherever_a_part_starts(self):
        for fps in (Fraction(60), Fraction(60000, 1001), Fraction(25)):
            for k in (1, 2, 999):
                seek, flt = bgblur.by_the_clock(k / float(fps), fps)
                self.assertAlmostEqual(seek * float(fps), k - 0.5, places=3)
                self.assertNotIn('setpts', flt)
            seek, flt = bgblur.by_the_clock(0.0, fps)
            self.assertEqual(seek, 0.0)
            self.assertIn('setpts', flt)

    def test_an_older_project_is_not_blurred_again(self):
        """Blurred with 2.2.0 (no "sharp" in blur.json): the same copy, no model, no ffmpeg; it only comes on again."""
        with tempfile.TemporaryDirectory() as d:
            pdir, src = Path(d) / 'p', Path(d) / 'raw.mp4'
            src.write_bytes(b'x' * 10)
            copy = bgblur.copy_file(pdir, src)
            copy.parent.mkdir(parents=True)
            copy.write_bytes(b'copy')
            t = with_clips(clip(4, 10))
            t['media']['m1']['path'] = str(src)
            save_json(pdir / 'timeline.json', t)
            save_json(pdir / 'project.json', {'background_blur': False})
            row = {'copy': str(copy), 'map': [[9.5, 30.5, 0.0]], 'skipped': [], 'sig': bgblur.sig(0.5), 'sound': str(src),
                   'src': bgblur.stat_of(src), 'spans': [[250 - H, 750 + H]]}
            row['spans'] = bgblur.talking_spans(t)[str(src)]
            save_json(bgblur.state_file(pdir), {'on': True, 'strength': 0.5, 'files': {str(src): row}})
            before = bgblur.state_file(pdir).read_bytes()
            with mock.patch.object(bgblur, 'session', side_effect=AssertionError('blurred again')), \
                    mock.patch('editkaro.export.copies_wanted', return_value=(False, '')):
                bgblur.make(pdir, 0.5, quiet=True)
            self.assertEqual(bgblur.state_file(pdir).read_bytes(), before)
            self.assertIs(load_json(pdir / 'project.json')['background_blur'], True)
            self.assertEqual((bgblur.attach(pdir, t), bgblur.missing(t)), (1, 0))
            self.assertEqual(bgblur.minutes_for(t, True, pdir), 2)               # (its parts were cleaned up: honest)


W, HT, FPS = 320, 180, Fraction(30)             # the made-up recording: its frames carry their number


def numbered(k, w=W, h=HT):
    """Frame k: a busy room, and in the middle (where "he" is) the number k in black and white blocks."""
    y, x = np.mgrid[0:h, 0:w]
    room = (((x // 4 + y // 4) % 2) * 200 + 20).astype(np.uint8)
    pic = np.repeat(room[..., None], 3, 2)
    pic[40:, 100:220] = 90
    for b in range(10):
        pic[90:130, 110 + b * 10:120 + b * 10] = 235 if k >> b & 1 else 16
    return pic


def number_of(pic):
    return sum((pic[95:125, 112 + b * 10:118 + b * 10].mean() > 125) << b for b in range(10))


def pictures(path, vf='null'):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', vf, '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt',
                        'rgb24', '-'], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, HT, W, 3)


@unittest.skipUnless(FFMPEG, 'needs ffmpeg')
class FrameOnFrame(unittest.TestCase):
    """A real copy (made-up recording and outline): the right picture on every frame, the hidden part as it was recorded."""

    ENC = ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '4', '-pix_fmt', 'yuv420p']

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cls.src = d / 'raw.mp4'
        # a phone's clock: 30.05 pictures a second in a 30 fps file, so their times drift against the steady count
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{HT}', '-r', '30.05',
                              '-i', '-', '-f', 'lavfi', '-i', 'sine=f=300:r=48000:d=20', '-vf', 'scale=out_color_matrix=bt709',
                              '-fps_mode', 'passthrough', '-enc_time_base', '1/90000', '-video_track_timescale', '90000',
                              '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '4', '-g', '30', '-pix_fmt', 'yuv420p', '-shortest',
                              str(cls.src)], stdin=subprocess.PIPE)
        for k in range(600):
            p.stdin.write(numbered(k).tobytes())
        p.stdin.close()
        assert p.wait() == 0
        r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'packet=pts_time', '-of', 'csv=p=0',
                            str(cls.src)], capture_output=True, text=True).stdout.split()
        cls.times = np.array(sorted(float(x.strip(',')) for x in r))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def nearest(self, f):
        return int(np.abs(self.times - f / 30).argmin())

    def right(self, pic, f):
        """Is this the recording's picture nearest to frame f's time (or as near: two can be)?"""
        got = number_of(pic)
        self.assertLess(got, len(self.times))
        return abs(self.times[got] - f / 30) <= np.abs(self.times - f / 30).min() + 1e-4

    def project(self, d, clips, cold_open=None):
        pdir = Path(d) / 'p'
        t = tl(2, 150, '30/1', W, HT)
        t['media'] = {'m1': {'path': str(self.src), 'kind': 'raw', 'fps': '30/1', 'duration': 19.9, 'width': W, 'height': HT},
                      'b1': {'path': '/x/lanka.mp4', 'kind': 'asset', 'fps': '30/1', 'duration': 60.0, 'width': W, 'height': HT}}
        for it, a, b, f in zip(t['tracks']['V1'], (0.0, 9.0), (6.0, 17.0), (0, 180)):    # 0-6 s and 9-17 s of the recording
            it.update(src_in=a, src_out=b, rec_f=f, len_f=int((b - a) * 30))
        t['tracks']['V2'] = [{**clip(0, 1), 'rec_f': int(a * 30), 'len_f': int((b - a) * 30)} for a, b in clips]
        save_json(pdir / 'timeline.json', t)
        save_json(pdir / 'project.json', {'sources': [{'path': str(self.src), 'offset': 0.0, 'duration': 19.9}]})
        return pdir, t

    def make(self, pdir):
        """bgblur.make with the made-up outline: he is the middle of the picture. -> the parts blurred now."""
        real, made = bgblur.blur_stretch, []

        def seen(sess, src, sound, t0, n, *a):
            made.append((round(t0 * 30), n))
            return real(sess, src, sound, t0, n, *a)

        def him(rgb):
            a = np.zeros(rgb.shape[:2], np.float32)
            a[40:, 100:220] = 1
            return a
        with mock.patch.object(bgblur, 'session', return_value=mock.Mock(on_gpu=False)), \
                mock.patch.object(bgblur, 'outline', return_value=him), mock.patch.object(bgblur, 'WORK_W', W), \
                mock.patch.object(bgblur, 'encoder', return_value=self.ENC), \
                mock.patch.object(bgblur, 'plate_for', return_value=None), \
                mock.patch.object(bgblur, 'away', return_value=[]), \
                mock.patch.object(bgblur, 'settings', return_value={}), \
                mock.patch('editkaro.export.copies_wanted', return_value=(False, '')), \
                mock.patch.object(bgblur, 'blur_stretch', side_effect=seen):
            state = bgblur.make(pdir, 0.5, quiet=True)
        return state, made

    def check(self, state, pdir, t, hidden):
        """Every frame of the copy: the recording's picture nearest to its time; the room blurred unless `hidden`(frame)."""
        row = state['files'][str(self.src)]
        got = pictures(row['copy'])
        self.assertEqual(len(got), sum(round((b - a) * 30) for a, b, _ in row['map']))
        room = np.abs(np.diff(numbered(0)[:, :80, 0].astype(int), axis=1)).mean()
        for a, b, at in row['map']:
            fa, k0 = round(a * 30), round(at * 30)
            for k in range(round((b - a) * 30)):
                pic, f = got[k0 + k], fa + k
                self.assertTrue(self.right(pic, f), f'frame {f} shows {number_of(pic)}, not {self.nearest(f)}')
                edges = np.abs(np.diff(pic[:, :80, 0].astype(int), axis=1)).mean()
                want = hidden(f)
                if want is not None:
                    self.assertEqual(edges > 0.6 * room, want, f'frame {f}: {"blurred" if want else "sharp"}')
        r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'packet=pts_time', '-of', 'csv=p=0',
                            row['copy']], capture_output=True, text=True).stdout.split()
        at = np.array(sorted(float(x.strip(',')) for x in r)) * 30
        self.assertLess(np.abs(at - np.arange(len(at))).max(), 0.1)              # its own times: an even count from 0
        self.assertEqual((bgblur.attach(pdir, t), bgblur.missing(t)), (1, 0))
        for it in t['tracks']['V1']:                                            # V1: each clip whole, on the copy
            path, s0, s1, _, _ = export.picture_for(t, it, False)
            self.assertEqual(path, row['copy'])
            self.assertAlmostEqual(s1 - s0, it['src_out'] - it['src_in'], places=5)

    def test_hidden_parts_are_packed_as_recorded_and_everything_stays_in_place(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, t = self.project(d, [(2, 5), (8, 12)])                        # hides 2-5 s, and 11-15 s of the recording
            state, made = self.make(pdir)

            def hidden(f):                                                      # (True sharp, False blurred)
                return 75 <= f < 135 or 345 <= f < 435
            self.assertEqual(made, [(0, 75), (135, 60), (255, 90), (435, 90)])   # only where he is seen went through the model
            self.check(state, pdir, t, hidden)
            self.assertEqual([len(r) for r in (state['files'][str(self.src)]['map'],)], [2])
            state2, again = self.make(pdir)                                     # the same again: nothing to do
            self.assertEqual(again, [])
            # the second clip taken out of the edit: only what it hid is made
            t['tracks']['V2'].pop()
            save_json(pdir / 'timeline.json', t)
            bgblur.attach(pdir, t)
            self.assertEqual(bgblur.missing(t), 1)
            state3, new = self.make(pdir)
            self.assertEqual(new, [(345, 90)])
            self.check(state3, pdir, t, lambda f: 75 <= f < 135)

    def test_a_named_scene_and_a_clip_all_hidden(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, t = self.project(d, [(0, 6)])                                 # the first clip of him lies under one of a film
            save_json(pdir / 'project.json', {**load_json(pdir / 'project.json'), 'blur_keep_sharp': ['0:12-0:14']})
            state, made = self.make(pdir)
            row = state['files'][str(self.src)]
            self.assertEqual([m[0] for m in row['map']], [8.5])                 # the first stretch is not in the copy at all
            self.assertEqual(made, [(255, 105), (420, 105)])
            t2 = load_json(pdir / 'timeline.json')
            bgblur.attach(pdir, t2)
            self.assertEqual(bgblur.missing(t2), 0)
            self.assertEqual(export.picture_for(t2, t2['tracks']['V1'][0], False)[0], str(self.src))
            got = pictures(row['copy'])
            edges = [np.abs(np.diff(p[:, :80, 0].astype(int), axis=1)).mean() for p in got]
            self.assertGreater(min(edges[360 - 255:420 - 255]), 3 * max(edges[:105] + edges[165:]))   # sharp exactly there

    def test_a_recording_without_sound(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / 'quiet.mp4', Path(d) / 's.mov'
            subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.src), '-an', '-c', 'copy', str(src)], check=True)
            bgblur.sharp_stretch(src, None, 1.0, 30, FPS, out, self.ENC)
            self.assertEqual([number_of(p) for p in pictures(out)], [self.nearest(30 + k) for k in range(30)])

    def test_the_offer_writes_the_pictures_and_says_the_minutes(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, t = self.project(d, [(2, 5)])
            save_json(bgblur.state_file(pdir), {'room': {'detail': 0.04, 'busy': True}})

            def him(rgb):
                a = np.zeros(rgb.shape[:2], np.float32)
                a[40:, 100:220] = 1
                a[30:40, 100:220] = 0.5                                         # his hair: not sure
                return a
            out = io.StringIO()
            with mock.patch.object(bgblur, 'session', return_value=mock.Mock(on_gpu=False)), redirect_stdout(out), \
                    mock.patch.object(bgblur, 'outline', return_value=him), mock.patch.object(bgblur, 'WORK_W', W), \
                    mock.patch.object(bgblur, 'encoder', return_value=self.ENC), \
                    mock.patch.object(bgblur, 'plate_for', return_value=None), \
                    mock.patch.object(bgblur, 'settings', return_value={}), \
                    mock.patch('editkaro.export.copies_wanted', return_value=(False, '')):
                got = bgblur.offer(pdir)
            self.assertTrue(got['ask'])
            self.assertIn('ASK HIM', out.getvalue())
            self.assertIn('under full-screen clips', out.getvalue())
            import cv2
            before, after, edge = (cv2.imread(str(pdir / 'blur' / f'{n}.jpg')) for n in ('BEFORE', 'AFTER', 'EDGE'))
            self.assertEqual(before.shape, (HT, W, 3))
            self.assertEqual(number_of(before), number_of(after))               # the same moment

            def busy(p):
                return np.abs(np.diff(p[:, :80, 0].astype(int), axis=1)).mean()
            self.assertGreater(busy(before), 3 * busy(after))
            self.assertEqual(edge.shape[0], HT // 3)
            self.assertIsNone(bgblur.answer(pdir))                              # nothing decided, nothing made
            self.assertEqual(list((pdir / 'blur').glob('*.mov')), [])
            self.assertFalse((pdir / 'resolve' / 'media').exists())
            self.assertGreater(load_json(bgblur.state_file(pdir))['offer']['seconds'], 0)


if __name__ == '__main__':
    unittest.main()
