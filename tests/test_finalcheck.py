"""0.8.0: captions (.srt, the cold open, burned in), the pop-ups' motion, and the checks on the finished file (the
voice's level where takes meet, every join heard again, picture and sound in sync)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import captions, finalcheck as fc  # noqa: E402
from editkaro.common import save_json  # noqa: E402


def W(text, s, e):
    return {'w': text, 's': round(s, 3), 'e': round(e, 3), 'p': 0.95}


def say(text, start, dur=0.3, gap=0.08):
    out, t = [], start
    for w in text.split():
        out.append(W(w, t, t + dur))
        t += dur + gap
    return out


def plain_timeline(total=60.0):
    return {'fps': '25/1', 'width': 1920, 'height': 1080, 'duration': total, 'frames': int(total * 25),
            'tracks': {'V1': [{'media': 'm1', 'rec_in': 0.0, 'rec_f': 0, 'len_f': int(total * 25), 'src_in': 0.0,
                               'rec_range': [0.0, total]}]}}


class Captions(unittest.TestCase):
    def test_cues_break_at_pauses_sentences_commas_and_length(self):
        words = (say('Namaste dosto.', 0.0) + say('Aaj hum Ramayana ki baat karenge aur Sita ki bhi,', 2.0)
                 + say('jo is saal ki sabse badi film hai aur sab log iska intezaar kar rahe hain bahut', 6.0)
                 + say('Sach mein.', 14.0))
        with mock.patch('editkaro.captions.settings', return_value={}):
            cs = captions.cues(plain_timeline(), words)
        texts = [t for _, _, t in cs]
        self.assertEqual(texts[0], 'Namaste dosto.')                  # a pause, and the sentence ended
        self.assertEqual(texts[1], 'Aaj hum Ramayana ki baat karenge aur Sita ki bhi,')   # full enough: ends at the comma
        self.assertTrue(all(len(t) <= 84 for t in texts))
        self.assertEqual(texts[-1], 'Sach mein.')
        self.assertGreaterEqual(cs[0][1] - cs[0][0], 1.0)            # short cues stay up at least a second
        self.assertTrue(all(b <= a2 for (_, b, _), (a2, _, _) in zip(cs, cs[1:])))   # never overlapping

    def test_removed_words_are_not_captioned(self):
        words = say('one two three', 0.0) + say('gone gone', 2.0) + say('four five', 4.0)
        tl = plain_timeline(10.0)
        tl['tracks']['V1'] = [{'rec_in': 0.0, 'rec_range': [0.0, 1.5]}, {'rec_in': 1.5, 'rec_range': [3.9, 10.0]}]
        with mock.patch('editkaro.captions.settings', return_value={}):
            text = ' '.join(t for _, _, t in captions.cues(tl, words))
        self.assertNotIn('gone', text)
        self.assertIn('four five', text)

    def test_srt_two_lines_and_the_cold_open(self):
        self.assertEqual(captions.two_lines('short one'), 'short one')
        two = captions.two_lines('Aaj hum Ramayana ki baat karenge jo is saal ki sabse badi film hai')
        a, b = two.split('\n')
        self.assertLess(abs(len(a) - len(b)), 12)
        srt = captions.srt([(0.0, 1.5, 'Namaste'), (61.25, 63.0, 'Phir milenge')])
        self.assertIn('1\n00:00:00,000 --> 00:00:01,500\nNamaste\n', srt)
        self.assertIn('2\n00:01:01,250 --> 00:01:03,000\nPhir milenge', srt)
        tl = {'cold_open': {'t0': 10.0, 't1': 14.0}}
        shown = captions.with_cold_open([(1.0, 2.0, 'start'), (10.5, 13.0, 'teaser')], tl)
        self.assertEqual(shown, [(0.5, 3.0, 'teaser'), (5.0, 6.0, 'start'), (14.5, 17.0, 'teaser')])

    def test_burned_in_only_where_wanted(self):
        land, tall = {'width': 1920, 'height': 1080}, {'width': 1080, 'height': 1920}
        with mock.patch('editkaro.captions.settings', return_value={}):
            self.assertFalse(captions.burn_wanted(land))              # the default: vertical videos only
            self.assertTrue(captions.burn_wanted(tall))
            self.assertTrue(captions.burn_wanted(land, asked=True))   # render --captions
            self.assertFalse(captions.burn_wanted(tall, asked=False))
        with mock.patch('editkaro.captions.settings', return_value={'burn_captions': True}):
            self.assertTrue(captions.burn_wanted(land))
        a = captions.ass([(0.0, 1.5, 'Aaj hum Ramayana ki baat karenge jo is saal ki sabse badi film hai')], 1920, 1080)
        self.assertIn('Montserrat ExtraBold', a)
        self.assertIn('Dialogue: 0,0:00:00.00,0:00:01.50,Default', a)
        self.assertIn('\\N', a)                                       # two lines
        self.assertIn('Poppins', captions.ass([(0.0, 1.0, 'रावण')], 1080, 1920, vertical=True))

    def test_burned_into_a_real_video(self):
        import shutil
        import subprocess
        if not shutil.which('ffmpeg'):
            self.skipTest('no ffmpeg')
        from editkaro.preview import burn_captions
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'transcript').mkdir()
            import json
            (d / 'transcript' / 'words.json').write_text(json.dumps(say('Namaste dosto aaj ki video', 0.2)))
            vid = d / 'v.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=640x360:r=25:d=3', '-f', 'lavfi',
                            '-i', 'anullsrc=r=48000:cl=stereo', '-t', '3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', str(vid)], check=True)
            tl = plain_timeline(3.0)
            tl.update(width=640, height=360)
            with mock.patch('editkaro.captions.settings', return_value={}):
                out = burn_captions(vid, tl, d, ['-c:v', 'libx264', '-preset', 'ultrafast'], d)
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '1.0', '-i', str(out), '-frames:v', '1', '-f', 'rawvideo',
                                '-pix_fmt', 'gray', '-'], capture_output=True)
            px = np.frombuffer(r.stdout, np.uint8).reshape(360, 640)
            self.assertGreater(px[250:340].max(), 200)                 # white letters, low in the frame
            self.assertLess(px[:150].max(), 40)                         # nothing at the top


class PopUpMotion(unittest.TestCase):
    def test_text_slides_and_fades_in_the_preview_only_when_on(self):
        from editkaro.preview import overlays
        tl = {'width': 1920, 'height': 1080, 'fps': '25/1', 'media': {'t': {'path': '/x/t.png', 'kind': 'still'}},
              'tracks': {'V2': [], 'V3': [{'media': 't', 'rec_f': 250, 'len_f': 75}], 'V4': [{'media': 't', 'rec_f': 0, 'len_f': 750}]},
              'markers': []}
        with mock.patch('editkaro.common.settings', return_value={'text_motion': True}):
            ov = overlays(tl, Path('/tmp'))
        text = next(o for o in ov if o[2] == 10.0)
        self.assertIn('fade=t=in', text[4])
        self.assertIn('T0+0.25-t', text[6])                           # the slide, as an overlay position
        logo = next(o for o in ov if o[2] == 0.0)
        self.assertEqual(logo[6], 0)                                  # the logo stays still
        with mock.patch('editkaro.common.settings', return_value={'text_motion': False}):
            text = next(o for o in overlays(tl, Path('/tmp')) if o[2] == 10.0)
        self.assertNotIn('fade', text[4])


class PreviewInStretches(unittest.TestCase):
    def test_stretches_cut_only_where_no_overlay_is_on_screen(self):
        """0.10.1: the owner's 4K video with 43 overlays ran the laptop out of memory in one go; the preview is made in
        stretches of about 30 s, never cut through an overlay, every frame exactly once."""
        from fractions import Fraction
        from editkaro.preview import stretches
        fps = Fraction(60)
        ovs = [('png', [], 28.0, 34.0, '', 0, 0), ('broll', [], 33.5, 36.0, '', 0, 0), ('png', [], 61.0, 62.0, '', 0, 0),
               ('card', [], 89.0, 95.5, '', 0, 0)]
        sp = stretches(ovs, 120.0, fps)
        self.assertEqual(sp[0][0], 0)
        self.assertEqual(sp[-1][1], 7200)
        self.assertTrue(all(b == c for (_, b), (c, _) in zip(sp, sp[1:])))       # back to back
        for _, f in sp[:-1]:
            t = f / 60
            self.assertFalse(any(a <= t <= b for _, _, a, b, *_ in ovs), t)      # never inside an overlay
        self.assertEqual(round(sp[0][1] / 60, 2), 36.15)                         # pushed past 28-34 and 33.5-36
        self.assertEqual(stretches([], 10.0, fps), [(0, 600)])                   # a short video: one stretch
        many = [('png', [], 5.0 + 2 * k, 6.0 + 2 * k, '', 0, 0) for k in range(8)]   # 8 pop-ups in 20 s
        sp = stretches(many, 60.0, fps, most=4)
        first = [o for o in many if o[2] < sp[0][1] / 60]
        self.assertEqual(len(first), 4)                                           # at most 4 start in one stretch
        from editkaro.preview import _cropped
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            img = Image.new('RGBA', (640, 360), (0, 0, 0, 0))
            img.paste((255, 255, 255, 255), (101, 51, 300, 91))
            img.save(Path(d) / 't.png')
            path, x, y = _cropped(Path(d) / 't.png', d)
            self.assertEqual((x, y), (100, 50))                                   # where the box sits
            self.assertEqual(Image.open(path).size, (200, 42))                    # only the letters' box
            self.assertEqual(_cropped(Path(d) / 'missing.png', d), (Path(d) / 'missing.png', 0, 0))


    @unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
    def test_a_joke_stays_over_a_large_face_that_starts_later(self):
        """28 Dec 2026: the saved video laid the pictures in the order of their starts, so his large face (V2) hid a joke (V6) that was
        there already. The higher track lies on top, as in Resolve."""
        from editkaro import preview
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            img = Image.new('RGBA', (320, 180), (0, 0, 0, 0))
            img.paste((255, 255, 255, 255), (20, 20, 120, 60))
            img.save(d / 'joke.png')
            for name, colour, s in (('c.mp4', 'black', 6), ('face.mp4', '0x404040', 3)):
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color={colour}:s=320x180:r=10:d={s}', '-c:v', 'libx264',
                                '-preset', 'ultrafast', str(d / name)], check=True)
            tl = {'width': 320, 'height': 180, 'fps': '10/1', 'frames': 60, 'markers': [],
                  'media': {'j': {'path': str(d / 'joke.png'), 'kind': 'still'}, 'f': {'path': str(d / 'face.mp4'), 'kind': 'video'}},
                  'tracks': {'V2': [{'media': 'f', 'rec_f': 30, 'len_f': 20, 'src_in': 0.0, 'src_out': 2.0}],
                             'V6': [{'media': 'j', 'rec_f': 20, 'len_f': 20, 'src_in': 0}]}}
            ov = preview.overlays(tl, d)
            self.assertEqual([o[2] for o in ov], [3.0, 2.0])                     # (the face first, the joke over it)
            out = preview._overlaid(d / 'c.mp4', tl, ov, ['-c:v', 'libx264', '-preset', 'ultrafast'], d, True)
            px = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '3.5', '-i', str(out), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                                capture_output=True).stdout
            px = np.frombuffer(px, np.uint8).reshape(180, 320)
            self.assertGreater(px[25:55, 30:110].mean(), 200)                    # the joke is seen ...
            self.assertTrue(30 < px[100:170, 150:300].mean() < 100)              # ... over his face

    @unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
    def test_a_pop_up_in_a_later_stretch_is_seen(self):
        """EK-028: its slide was counted from the video's start, so after the first half minute it stayed below the picture."""
        from editkaro import preview
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            img = Image.new('RGBA', (320, 180), (0, 0, 0, 0))
            img.paste((255, 255, 255, 255), (20, 20, 120, 60))
            img.save(d / 't.png')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=black:s=320x180:r=10:d=60', '-c:v', 'libx264',
                            '-preset', 'ultrafast', str(d / 'c.mp4')], check=True)
            tl = {'width': 320, 'height': 180, 'fps': '10/1', 'frames': 600, 'media': {'t': {'path': str(d / 't.png'), 'kind': 'still'}},
                  'tracks': {'V2': [], 'V3': [{'media': 't', 'rec_f': 500, 'len_f': 30}], 'V4': []}, 'markers': []}
            out = preview._overlaid(d / 'c.mp4', tl, preview.overlays(tl, d), ['-c:v', 'libx264', '-preset', 'ultrafast'], d, True)
            px = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '51.5', '-i', str(out), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                                capture_output=True).stdout
            self.assertGreater(np.frombuffer(px, np.uint8).reshape(180, 320)[25:55, 30:110].mean(), 200)


class FramesExactly(unittest.TestCase):
    def test_clips_that_meet_never_overlap(self):
        """0.10.1: P8 and P9 overlapped by one frame (each length rounded on its own)."""
        from fractions import Fraction
        from editkaro.broll import frame_span
        a = frame_span(38.1333, 39.7015, Fraction(60))
        b = frame_span(39.7015, 41.6040, Fraction(60))
        self.assertEqual(a[0] + a[1], b[0])

    def test_a_phone_video_stamped_a_hair_early_renders_from_the_right_frame(self):
        """0.10.1: a phone stamps frame 120 of a 60 fps video at 1.9998 s; seeking to exactly 2.0 skipped it and the
        whole picture ran one frame ahead of the sound."""
        import shutil
        import subprocess
        if not shutil.which('ffmpeg'):
            self.skipTest('no ffmpeg')
        from fractions import Fraction
        from editkaro.render import video_chunk
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / 'phone.mp4', Path(d) / 'chunk.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=60:d=3',
                            '-vf', "settb=1/90000,setpts='N*1500-18*gt(N\\,0)'", '-fps_mode', 'passthrough',
                            '-c:v', 'libx264', '-g', '30', '-pix_fmt', 'yuv420p', '-video_track_timescale', '90000', str(src)],
                           check=True)                                    # frame k at k/60 - 0.0002 s, as a phone does

            def frames(path, first, n):
                r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', f"select='between(n,{first},{first + n - 1})'",
                                    '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                                   capture_output=True)              # (-vsync is gone from ffmpeg 9, Windows has 9.1)
                return np.frombuffer(r.stdout, np.uint8).reshape(-1, 90, 160).astype(float)
            video_chunk(str(src), [{'src_in': 2.0, 'src_out': 2.5, 'len_f': 20}], [False], Fraction(60), 160, 90, 1.08,
                        ['-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0'], out)
            got = frames(out, 0, 20)
            right = np.abs(got - frames(src, 120, 20)).mean()
            late = np.abs(got - frames(src, 121, 20)).mean()
            self.assertLess(right, late)                                  # frame 120, not 121


class FinishedFile(unittest.TestCase):
    def test_level_jumps_only_where_takes_meet(self):
        sr = 16000
        t = np.arange(sr * 8) / sr
        x = (0.03 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)
        x[sr * 4:] *= 3.0                                             # +9.5 dB from 4 s
        x[int(sr * 6.5):int(sr * 6.6)] *= 0                           # (a tiny gap: still the same level)
        self.assertEqual([j[0] for j in fc.level_jumps(x, [2.0, 4.0, 6.0])], [4.0])
        quiet = x.copy()
        quiet[: sr * 4] = 0                                           # a pause before: no voice to compare
        self.assertEqual(fc.level_jumps(quiet, [4.0]), [])
        tl = {'tracks': {'V1': [{'rec_in': 0.0, 'rec_range': [0.0, 5.0]}, {'rec_in': 5.0, 'rec_range': [6.0, 9.0]},
                                {'rec_in': 8.0, 'rec_range': [12.0, 20.0]}]}}
        rem = [{'range': [5.0, 6.0], 'kind': 'pause'}, {'range': [9.1, 11.9], 'kind': 'retake'}]
        self.assertEqual(fc.take_joins(tl, rem), [8.0])               # the retake's join, not the pause's
        rem[1]['restored'] = True
        self.assertEqual(fc.take_joins(tl, rem), [])

    def test_joins_heard_again_find_a_missing_and_a_stray_word(self):
        words = say('Ravan ne Sita ko uthaya', 1.0) + say('aur Lanka le gaya', 5.0)
        tl = plain_timeline(10.0)
        tl['media'] = {'m': {'path': 'ram.mp4'}}
        tl['tracks']['V1'] = [{'rec_in': 0.0, 'rec_range': [0.0, 2.95], 'media': 'm', 'src_in': 0.0, 'src_out': 2.95},
                              {'rec_in': 2.95, 'rec_range': [4.9, 10.0], 'media': 'm', 'src_in': 4.9, 'src_out': 10.0}]
        audio = np.zeros(16000 * 10, np.float32)
        layout = {}

        def fake(pdir, wav):                                          # the speech model, played by the test
            a = 2.95 - fc.AROUND_S
            got = []
            for w in words:
                if w['w'] in ('aur',):                                # the first word after the join: not heard
                    continue
                cs = w['s'] if w['s'] < 3.0 else w['s'] - 1.95       # clean time
                got.append({'w': w['w'], 's': cs - a, 'e': cs - a + 0.3})
            got.append({'w': 'tha', 's': 2.98 - a, 'e': 3.05 - a})   # a stray piece of a removed word
            layout['called'] = True
            return got
        with tempfile.TemporaryDirectory() as d:
            found, n, _ = fc.hear_joins(Path(d), tl, audio, words, transcribe_fn=fake)
        self.assertTrue(layout['called'])
        self.assertEqual(n, 1)
        self.assertEqual(found[0]['missing'], ['aur'])
        self.assertEqual(found[0]['stray'], ['tha'])

    def test_a_join_that_sounds_as_last_time_is_not_heard_again(self):
        """EK-016: after a change only the joins around it go to the speech model; the others keep what was heard."""
        def timeline(cuts, gain=None):
            tl = {**plain_timeline(60.0), 'media': {'m': {'path': 'ram.mp4'}}}
            at, tl['tracks'] = 0.0, {'V1': []}
            for a, b in cuts:
                tl['tracks']['V1'].append({'rec_in': round(at, 3), 'rec_range': [a, b], 'media': 'm', 'src_in': a, 'src_out': b})
                at += b - a
            if gain:
                tl['tracks']['V1'][1]['gain_db'] = gain
            return tl
        words = say('Ram aur Lakshman van mein', 1.0) + say('Sita bhi unke saath thi', 20.0) + say('phir Ravan aaya', 40.0)
        audio, asked = np.zeros(16000 * 60, np.float32), []

        def fake(pdir, wav):
            import soundfile as sf
            n = round(sf.info(str(wav)).duration / (2 * fc.AROUND_S + fc.GAP_S))
            asked.append(n)
            return [{'w': f'word{k}', 's': k * 5.0 + 1.0, 'e': k * 5.0 + 1.4} for k in range(n)]

        def hear(tl):
            found, n, raw = fc.hear_joins(Path(d), tl, audio, words, transcribe_fn=fake)
            save_json(Path(d) / 'qa-listen.json', {'heard': raw})
            return raw
        with tempfile.TemporaryDirectory() as d:
            first = hear(timeline([(0, 10), (15, 25), (30, 45), (50, 60)]))
            self.assertEqual(asked, [3])
            again = hear(timeline([(0, 10), (15, 25), (30, 45), (50, 60)]))
            self.assertEqual((asked, again), ([3], first))
            moved = hear(timeline([(3, 10), (15, 25), (30, 45), (50, 60)]))     # a cut far from every join: all 3 s earlier
            self.assertEqual(asked, [3])
            self.assertAlmostEqual(moved[1]['heard'][0][0], first[1]['heard'][0][0] - 3.0, places=2)
            hear(timeline([(3, 10), (15, 24), (30, 45), (50, 60)]))             # one join changed
            self.assertEqual(asked, [3, 1])
            hear(timeline([(3, 10), (15, 24), (30, 45), (50, 60)], gain=-6))    # its volume: the two joins it touches
            self.assertEqual(asked, [3, 1, 2])
            with mock.patch.object(fc, 'rebuild_all', return_value=True):
                hear(timeline([(3, 10), (15, 24), (30, 45), (50, 60)], gain=-6))
            self.assertEqual(asked, [3, 1, 2, 3])

    def test_sync_lag_by_cross_correlation(self):
        rng = np.random.default_rng(1)
        sr = 16000
        ref = rng.standard_normal(sr).astype(np.float32)
        x = np.concatenate([np.zeros(int(0.32 * sr), np.float32), ref, np.zeros(int(0.3 * sr), np.float32)])
        self.assertAlmostEqual(fc._lag(x, ref), 0.02, delta=0.002)     # 20 ms late
        x = np.concatenate([np.zeros(int(0.3 * sr), np.float32), ref, np.zeros(int(0.3 * sr), np.float32)])
        self.assertAlmostEqual(fc._lag(x, ref), 0.0, delta=0.002)


if __name__ == '__main__':
    unittest.main()
