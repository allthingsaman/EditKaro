"""1.1.0: the owner's review of his first full edit (2026-12-12): titles with their footage, the whole picture over a
blurred copy, corner pictures, even voice levels between takes, his own links as B-roll sources.

    python run.py test
"""
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import assets, broll, export, finalcheck, fit, polish, render  # noqa: E402
from tests.test_polish import (FUSCRIPT, LUA_BOTH, LUA_FAKE_RESOLVE, FakeResolve, level_db, tl,  # noqa: E402
                               tone)


class TitlesFollowTheirFootage(unittest.TestCase):
    """A yellow title stayed 3.7 s from the word while its clip showed for 0.2 s: it now comes and goes with it."""
    items = {'P1': {'id': 'P1', 'subject': {'type': 'referenced_film', 'title': 'Baahubali 2: The Conclusion', 'year': 2017}},
             'P2': {'id': 'P2', 'subject': {'type': 'referenced_film', 'title': 'Baahubali 2: The Conclusion', 'year': 2017}},
             'P3': {'id': 'P3', 'subject': {'type': 'referenced_film', 'title': 'Ramayan'}}}
    v2 = [{'rec_f': 250, 'len_f': 25, 'plan': 'P1'},          # 10.0-11.0 s
          {'rec_f': 280, 'len_f': 30, 'plan': 'P2'},          # 11.2-12.4 s: 0.2 s later, the same film: one run
          {'rec_f': 1000, 'len_f': 50, 'plan': 'P3'}]         # 40-42 s

    def test_title_words_and_years(self):
        self.assertEqual(polish._title_parts('Ramayan (1987) · Adipurush (2023)'), [('ramayan', 1987), ('adipurush', 2023)])
        self.assertEqual(polish._title_parts('Hanu-Man: Jai Hanuman'), [('hanu man jai hanuman', None)])
        self.assertTrue(polish._same_title(('the conclusion', None),
                                           ('baahubali 2 the conclusion', 2017)))
        self.assertFalse(polish._same_title(('baahubali', 2015), ('baahubali 2 the conclusion', 2017)))  # another film
        self.assertFalse(polish._same_title(('ramayan', None), ('adipurush', None)))

    def test_the_span_of_its_clips(self):
        fps = Fraction(25)
        self.assertEqual(polish.title_footage('Baahubali 2: The Conclusion (2017)', 9.5, self.v2, self.items, fps, 100.0),
                         (10.0, 12.4))
        self.assertIsNone(polish.title_footage('Baahubali (2015)', 9.5, self.v2, self.items, fps, 100.0))
        self.assertIsNone(polish.title_footage('Adipurush (2023)', 9.5, self.v2, self.items, fps, 100.0))
        self.assertIsNone(polish.title_footage('Baahubali 2: The Conclusion (2017)', 30.0, self.v2, self.items, fps,
                                               100.0))  # far
        self.assertEqual(polish.title_footage('The Ramayan (1987)', 39.0, self.v2, self.items, fps, 100.0), (40.0, 42.0))


class WholePictureOverBlur(unittest.TestCase):
    """A trailer with black bars baked in, or a portrait photo, full screen: shown whole over a blurred copy."""

    def test_which_pictures_need_it(self):
        self.assertFalse(fit.needs_fit(1920, 1080, None, 1920, 1080))                       # fills the frame
        self.assertFalse(fit.needs_fit(1280, 720, (0, 0, 1280, 720), 3840, 2160))           # same shape
        self.assertTrue(fit.needs_fit(1440, 1080, None, 1920, 1080))                        # 4:3
        self.assertTrue(fit.needs_fit(1080, 1920, None, 1920, 1080))                        # a portrait
        self.assertTrue(fit.needs_fit(1920, 1080, (0, 140, 1920, 800), 1920, 1080))         # black bars in the picture
        self.assertFalse(fit.needs_fit(1920, 1080, (600, 400, 400, 200), 1920, 1080))       # a dark scene, not bars

    def test_the_filter(self):
        f = fit.chain('blur', 1920, 1080, (0, 80, 640, 200), 640, 360)
        self.assertTrue(f.startswith('crop=640:200:0:80,'))                                 # the bars cut away first
        self.assertIn('boxblur', f)
        self.assertIn('overlay=(W-w)/2:(H-h)/2', f)
        g = fit.chain('fill', 1920, 1080, None, 1080, 1920)
        self.assertNotIn('boxblur', g)
        self.assertIn('crop=1920:1080', g)
        self.assertEqual(fit.out_size(3840, 2160), (1920, 1080))
        self.assertEqual(fit.out_size(1080, 1920), (1080, 1920))

    def clip_of(self, path, vf, size='640x360'):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=0x3080c0:size={size}:rate=25', '-t', '1',
                        '-vf', vf, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)], check=True)
        return path

    def test_a_logo_in_a_bar_does_not_stop_the_cut(self):
        """EK-020: a channel's logo in the top bar and a phone number in the lower one kept both bars in the edit: a
        bar is a row that is mostly black, the picture a row that is mostly lit."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            marks = 'drawbox=540:20:80:30:white:fill,drawbox=20:300:200:16:white:fill'
            logo = self.clip_of(d / 'logo.mp4', f'pad=640:360:0:80:black,{marks}', '640x200')
            self.assertEqual(fit.picture_box(logo), (0, 80, 640, 200))
            self.assertEqual(fit.crop_bars(logo, 0.0, 1.0, d / 'fit')[1:], (640, 200))
            side = self.clip_of(d / 'side.mp4', 'pad=640:360:170:0:black,drawbox=20:20:90:40:white:fill', '300x360')
            self.assertEqual(fit.picture_box(side), (170, 0, 300, 360))         # a phone's video, the logo beside it

            # not bars: his lit figure in a dark room, and a caption under a picture that starts at the top
            dark = self.clip_of(d / 'dark.mp4', 'drawbox=0:0:640:360:black:fill,drawbox=220:40:200:320:white:fill')
            self.assertEqual(fit.picture_box(dark), (220, 40, 200, 320))
            low = self.clip_of(d / 'low.mp4', 'pad=640:360:0:0:black,drawbox=20:300:200:16:white:fill', '640x260')
            self.assertEqual(fit.picture_box(low), (0, 0, 640, 316))

    def test_a_clip_whose_bars_are_found_now_is_fitted_again(self):
        """EK-020: its file from before still has the bars: another name; every other clip keeps its file."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            pad = 'pad=640:360:0:80:black'
            bars = self.clip_of(d / 'bars.mp4', pad, '640x200')
            logo = self.clip_of(d / 'logo.mp4', pad + ',drawbox=540:20:80:30:white:fill', '640x200')
            import hashlib

            def before(src):
                return 'fit-' + hashlib.sha1(f'{src.resolve()}|0.000|1.000|1920x1080|blur'.encode()).hexdigest()[:12] + '.mp4'
            self.assertEqual(fit.fit_video(bars, 0.0, 1.0, 640, 360, d / 'fit').name, before(bars))
            self.assertNotEqual(fit.fit_video(logo, 0.0, 1.0, 640, 360, d / 'fit').name, before(logo))

    def test_resolve_gets_fitted_files(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            bars = d / 'bars.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x3080c0:size=640x200:rate=25',
                            '-t', '2', '-vf', 'pad=640:360:0:80:black', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            str(bars)], check=True)
            plain = d / 'plain.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x3080c0:size=640x360:rate=25',
                            '-t', '2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(plain)], check=True)
            from PIL import Image
            photo = d / 'photo.jpg'
            Image.new('RGB', (300, 600), (200, 120, 90)).save(photo)
            self.assertEqual(fit.picture_box(bars), (0, 80, 640, 200))
            t = {'width': 640, 'height': 360, 'fps': '25/1',
                 'media': {'a': {'path': str(bars), 'kind': 'asset', 'fps': '25/1'},
                           'b': {'path': str(plain), 'kind': 'asset', 'fps': '25/1'},
                           'c': {'path': str(photo), 'kind': 'still'}},
                 'tracks': {'V2': [{'media': 'a', 'src_in': 0.5, 'src_out': 1.5, 'rec_f': 0, 'len_f': 25},
                                   {'media': 'b', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 25, 'len_f': 25},
                                   {'media': 'c', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 50, 'len_f': 25},
                                   {'media': 'c', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 75, 'len_f': 25,
                                    'layout': 'corner', 'box': broll.corner_box('top-left')},
                                   {'media': 'a', 'src_in': 0.5, 'src_out': 1.5, 'rec_f': 100, 'len_f': 25,
                                    'layout': 'corner', 'box': broll.corner_box('bottom-right')}]}}
            with mock.patch.object(fit, 'settings', return_value={}):
                got, n = fit.with_fitted(t, d / 'fit')
            self.assertEqual(n, 3)                     # the bars, the portrait, the clip in a corner; not the plain one
            v2 = got['tracks']['V2']
            self.assertEqual([it['media'] for it in v2], ['fit-a-0', 'b', 'fit-c', 'c', 'fit-a-4'])  # a corner photo stays
            self.assertEqual(fit.size_of(got['media']['fit-a-4']['path']), (640, 200))  # in a box: only the bars gone
            self.assertEqual((v2[0]['src_in'], v2[0]['src_out']), (0.0, 1.0))          # only the seconds used
            self.assertEqual(fit.size_of(got['media']['fit-a-0']['path']), (1920, 1080))
            with Image.open(got['media']['fit-c']['path']) as im:
                self.assertEqual(im.size, (1920, 1080))
            self.assertEqual(t['tracks']['V2'][0]['media'], 'a')                         # the timeline itself unchanged
            with mock.patch.object(fit, 'settings', return_value={'broll_fit': 'as_is'}):
                self.assertEqual(fit.with_fitted(t, d / 'fit')[1], 0)


class CornerPictures(unittest.TestCase):
    def test_the_box_of_each_corner(self):
        self.assertEqual(broll.corner_box('top-left'), {'scale': 0.3, 'cx': 0.19, 'cy': 0.19, 'corner': 'top-left'})
        self.assertEqual(broll.corner_box('bottom-right'), {'scale': 0.3, 'cx': 0.81, 'cy': 0.81, 'corner': 'bottom-right'})
        self.assertEqual(broll.corner_box(None)['corner'], 'top-right')

    def test_a_corner_picture_may_sit_where_the_face_must_stay(self):
        keep = [(10.0, 20.0)]                                            # his face and hands tell the joke here
        full = [{'id': 'P1', 'priority': 2, 't0': 12.0, 't1': 13.0, 'min': 0.6, 'max': 2.0}]
        corner = [{**full[0], 'boxed': True}]
        self.assertEqual(broll.lay_out(full, keep, [], [], 100.0)[0], [])
        self.assertEqual(broll.lay_out(corner, keep, [], [], 100.0)[0], [('P1', 12.0, 13.0)])

    def test_resolve_places_it_in_its_corner(self):
        t = tl(2)
        t['media']['b1'] = {'path': '/p/photo.jpg', 'kind': 'still'}
        t['tracks']['V2'] = [{'media': 'b1', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 20, 'len_f': 25, 'layout': 'corner',
                              'box': broll.corner_box('top-left'), 'label': 'P1'}]
        with mock.patch.object(export, 'has_sound', side_effect=lambda m: m.get('kind') != 'still'):
            plan = export.resolve_plan(t, 'test', False)
        b = next(c for c in plan['clips'] if c['track'] == 2)
        self.assertEqual(b['transform']['ZoomX'], 0.3)
        self.assertLess(b['transform']['Pan'], 0)                       # to the left
        self.assertGreater(b['transform']['Tilt'], 0)                   # and up


class EvenVoice(unittest.TestCase):
    def test_the_take_further_from_the_usual_level_moves(self):
        edges = [(-20, -20), (-20, -20), (-10, -10), (-20, -20)]
        whole = [-20, -20, -10, -20]
        self.assertEqual(finalcheck.voice_gains(edges, whole, [2, 3]), {2: -10.0})
        self.assertEqual(finalcheck.voice_gains(edges, whole, [1]), {})               # no take joins there
        loud = [(-20, -20), (-2, -2), (-20, -20)]
        self.assertEqual(finalcheck.voice_gains(loud, [-20, -2, -20], [1]), {1: -10.0})  # at most 10 dB
        soft_end = [(-20, -28), (-20, -20)]                                          # a sentence ending softly
        self.assertEqual(finalcheck.voice_gains(soft_end, [-20, -20], [1]), {})
        self.assertEqual(finalcheck.voice_gains([(-20, -20), (-15, -15)], [-20, -15], [1]), {})   # under 6 dB
        self.assertEqual(finalcheck.voice_gains([(None, None)], [None], []), {})

    def test_the_edits_sound_plays_it(self):
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            t = tl(2)
            t['media']['m1']['path'] = str(tone(d / 'raw.wav', 30.0))
            t['tracks']['A1'][1]['gain_db'] = -6.0
            render.write_voice(t, d / 'voice.wav')
            x, sr = sf.read(str(d / 'voice.wav'), dtype='float32')
            a, b = level_db(x[sr * 1:sr * 3]), level_db(x[sr * 5:sr * 7])
            self.assertAlmostEqual(a - b, 6.0, delta=0.2)

    def test_the_button_sets_the_clip_volume(self):
        from editkaro import resolve_build
        t = tl(2)
        t['tracks']['V1'][1]['gain_db'] = -6.0
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(t, 'My video (EditKaro)', False)
        self.assertEqual([c.get('volume') for c in plan['clips'] if c['track'] == 1 and c['track_kind'] == 'video'],
                         [None, -6.0])
        FakeResolve.VOLUMES = []
        self.assertTrue(resolve_build.build(FakeResolve(), plan))
        self.assertEqual(FakeResolve.VOLUMES, [(100, -6.0)])
        if not FUSCRIPT:
            return                                                       # (no Resolve here: the Lua button not run)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            with mock.patch('editkaro.common.CACHE', d):
                (d / 'EditKaro.lua').write_text(export.lua_script(plan), encoding='utf-8')
            harness = (LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true')
                       .replace('rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])', 'rawset(_G, "bmd", nil)')
                       .replace('{SCRIPT}', str(d / 'EditKaro.lua')).replace('{RUNS}', '1').replace('{FORMATS}', LUA_BOTH))
            (d / 'harness.lua').write_text(harness)
            r = subprocess.run([FUSCRIPT, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
        lines = {ln.split('\t')[0]: ln.split('\t')[1:] for ln in r.stdout.splitlines() if '\t' in ln}
        got = [v.split(':') for v in lines.get('VOLUMES', [''])[0].split()]
        self.assertEqual([(int(f), float(db)) for f, db in got], [(100, -6.0)], r.stdout + r.stderr)
        self.assertIn('the voice evened out on 1 clip(s)', r.stdout)


class TheButtonOnResolve21(unittest.TestCase):
    """1.1.1, the owner's Resolve 21.2.1 (Windows): the first 2 s had his voice but no picture, and the corner pictures
    stayed 5 s, pushing out the clips after them. Resolve 21 gives back only the picture of a clip placed with its
    sound, places a picture for its own still length whatever endFrame says, and doesn't count the end frame; the
    button took the first clip's picture out to place it again, its sound stayed, and the place was taken."""

    def plan(self):
        t = tl(2)
        t['tracks']['V1'][0]['gain_db'] = 4.0                            # the first take evened out (its sound)
        t['media'].update({'pic': {'path': '/p/face.jpg', 'kind': 'still'},
                           'b1': {'path': '/p/clip.mp4', 'kind': 'asset', 'fps': '25/1', 'duration': 9.0}})
        box = {'scale': 0.3, 'cx': 0.82, 'cy': 0.2}
        t['tracks']['V2'] = [                                            # a burst: picture, clip, picture
            {'media': 'pic', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 10, 'len_f': 12, 'layout': 'corner', 'box': box, 'label': 'P62'},
            {'media': 'b1', 'src_in': 1.0, 'src_out': 2.0, 'rec_f': 22, 'len_f': 13, 'layout': 'corner', 'box': box, 'label': 'P63'},
            {'media': 'pic', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 35, 'len_f': 12, 'layout': 'corner', 'box': box, 'label': 'P36'}]
        with mock.patch.object(export, 'has_sound', side_effect=lambda m: m.get('kind') != 'still'):
            return export.resolve_plan(t, 'My video (EditKaro)', False)

    def test_the_plan_marks_its_pictures(self):
        plan = self.plan()
        self.assertEqual([c.get('still', False) for c in plan['clips'] if c['track'] == 2], [True, False, True])

    def test_every_clip_placed_at_its_length(self):
        from editkaro import resolve_build
        plan = self.plan()
        want = sorted((('video' if c['track_kind'] == 'video' else 'audio'), c['track'], c['record'], c['frames'])
                      for c in plan['clips'])
        want += [('audio', 1, c['record'], c['frames']) for c in plan['clips'] if c['track'] == 1 and not c['media_type']]
        flags = ('PICTURE_ONLY', 'STILL_FRAMES', 'TRIMS', 'END_COUNTED')
        keep = {f: getattr(FakeResolve, f) for f in flags}
        try:
            FakeResolve.PICTURE_ONLY, FakeResolve.STILL_FRAMES, FakeResolve.TRIMS, FakeResolve.END_COUNTED = True, 125, True, False
            FakeResolve.VOLUMES = []
            fake = FakeResolve()
            self.assertTrue(resolve_build.build(fake, plan))
            got = sorted((it.kind, it.track, it.start, it.length) for it in fake.placed)
            self.assertEqual(got, sorted(want))                          # nothing missing, nothing 5 s long
            self.assertEqual(fake.deleted, [])                           # trimmed where it is, nothing taken out
            self.assertEqual(FakeResolve.VOLUMES, [(0, 4.0)])            # the first take's volume on its sound
            # an older Resolve (no SetEnd): the first clip goes out with its sound and in again
            FakeResolve.TRIMS, FakeResolve.STILL_FRAMES = False, None
            fake = FakeResolve()
            self.assertTrue(resolve_build.build(fake, plan))
            self.assertEqual(len(fake.deleted), 2)                       # picture and its sound
            self.assertEqual(sorted((it.kind, it.track, it.start, it.length) for it in fake.placed), sorted(want))
        finally:
            for f, v in keep.items():
                setattr(FakeResolve, f, v)
        if not FUSCRIPT:
            return                                                       # (no Resolve here: the Lua button not run)
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            with mock.patch('editkaro.common.CACHE', d):
                (d / 'EditKaro.lua').write_text(export.lua_script(plan), encoding='utf-8')
            harness = (LUA_FAKE_RESOLVE.replace('{COUNTED}', 'false').replace('local R21 = false', 'local R21 = true')
                       .replace('rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])', 'rawset(_G, "bmd", nil)')
                       .replace('{SCRIPT}', str(d / 'EditKaro.lua')).replace('{RUNS}', '1').replace('{FORMATS}', LUA_BOTH))
            (d / 'harness.lua').write_text(harness)
            r = subprocess.run([FUSCRIPT, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
        lines = [ln.split('\t') for ln in r.stdout.splitlines() if '\t' in ln]
        got = sorted((ln[1], int(ln[2]), int(float(ln[3])), int(float(ln[4]))) for ln in lines if ln[0] == 'PLACED')
        self.assertEqual(got, sorted(want), r.stdout + r.stderr)
        self.assertIn(['DELETED', '0'], lines)
        self.assertEqual([float(v.split(':')[1]) for ln in lines if ln[0] == 'VOLUMES' for v in ln[1].split()], [4.0])


class HisOwnLinks(unittest.TestCase):
    def test_what_kind_of_link(self):
        self.assertEqual(assets.link_kind('https://youtu.be/aBcDeFgHiJ1?si=x'), ('youtube', 'aBcDeFgHiJ1'))
        self.assertEqual(assets.link_kind('https://www.youtube.com/watch?app=desktop&v=kLmNoPqRsT2'), ('youtube', 'kLmNoPqRsT2'))
        self.assertEqual(assets.link_kind('https://www.youtube.com/shorts/_Uv-WxYz3a4'), ('youtube', '_Uv-WxYz3a4'))
        self.assertEqual(assets.link_kind('https://x.com/someone/status/1000000000000000001?s=20'),
                         ('x', '1000000000000000001'))
        self.assertEqual(assets.link_kind('https://twitter.com/a/status/1000000000000000002/photo/1'),
                         ('x', '1000000000000000002'))
        self.assertEqual(assets.link_kind('https://example.com/a/b.JPG'), ('picture', 'https://example.com/a/b.JPG'))
        self.assertEqual(assets.link_kind('https://example.com/clip'), ('video', 'https://example.com/clip'))

    def test_his_links_get_places_on_the_judges_sheet(self):
        c = [{'asset': f'yt:{x}', 'at': 1.0} for x in 'abcde']
        mine = [{'asset': 'yt:g', 'at': 10.0}, {'asset': 'yt:g', 'at': 30.0}]
        got = broll.with_given(c, mine, {'yt:g'})
        self.assertEqual([(x['asset'], x['at']) for x in got[:4]],
                         [('yt:a', 1.0), ('yt:b', 1.0), ('yt:g', 10.0), ('yt:g', 30.0)])   # his best first
        self.assertEqual([x['asset'] for x in got[4:]], ['yt:c', 'yt:d', 'yt:e'])           # nothing lost
        already = [{'asset': 'yt:g', 'at': 10.0}] + c[:3]
        self.assertEqual(len(broll.with_given(already, mine, {'yt:g'})), 5)              # one more, not the same moment
        pics = [{'asset': 'x:1:1'}, {'asset': 'x:1:2'}]
        two_videos = broll.with_given(c, mine, {'yt:g'})
        got = broll.with_given_pictures(two_videos, pics, {'yt:g', 'x:1:1', 'x:1:2'})
        self.assertEqual([x['asset'] for x in got[:4]], ['yt:a', 'x:1:1', 'yt:g', 'yt:g'])  # his videos stay, one other
        self.assertEqual(got[4]['asset'], 'x:1:2')

    def test_a_link_to_an_official_channel_stays_official(self):
        """1.1.2: Marvel's own trailer, given as a link, was 'copyright unclear (WARNING: not an official source)'."""
        from editkaro import moments
        remembered = {}

        def fetched(channel):
            remembered.clear()
            out = mock.Mock(stdout=f'Adipurush | Official Trailer\t{channel}\t2160\n')
            with mock.patch.object(assets, 'ytdlp', return_value=out), \
                    mock.patch.object(assets, 'index', return_value={'assets': {}}), \
                    mock.patch.object(assets, 'search_copy', return_value=Path('search.mp4')), \
                    mock.patch.object(moments, 'fingerprint', return_value=np.zeros((2, 4))), \
                    mock.patch.object(assets, 'remember', side_effect=lambda aid, **kw: remembered.update(kw)):
                videos, _ = assets.given_sources(['https://youtu.be/eFgHiJkLmN5'], [])
            return videos[0]
        v = fetched('Marvel Entertainment')
        self.assertTrue(v['official'] and v['given'])
        self.assertEqual(remembered['licence'], assets.OFFICIAL_LICENCE)
        v = fetched('Someone Else')                                          # someone's upload: as before
        self.assertFalse(v['official'])
        self.assertIn("the owner's link", remembered['licence'])
        self.assertEqual(broll._source_kind({'official': True, 'given': True}), "THE OWNER'S OWN LINK (official)")

    def test_the_credits_follow_the_channel(self):
        """Clips placed before 1.1.2 (marked not official in the plan's finds) get the right credit without a new search."""
        old = {'licence': "the owner's link (an upload on YouTube): copyright unclear"}
        self.assertEqual(broll.credit_kind({'asset': 'yt:dc-scene', 'official': False}, {**old, 'channel': 'DC'}),
                         (True, assets.OFFICIAL_LICENCE))
        self.assertEqual(broll.credit_kind({'asset': 'yt:x', 'official': False}, {**old, 'channel': 'Someone Else'}),
                         (False, old['licence']))
        self.assertEqual(broll.credit_kind({'asset': 'wikimedia:a', 'official': False},
                                           {'licence': 'CC BY-SA 4.0', 'channel': 'DC'}), (False, 'CC BY-SA 4.0'))
        with tempfile.TemporaryDirectory() as d:
            ok, lic = broll.credit_kind({'asset': 'yt:a', 'official': False}, {**old, 'channel': 'Marvel Entertainment'})
            broll.write_credits(Path(d), [{'item': 'P14', 'asset': 'yt:a', 'title': 'Adipurush | Official Trailer',
                                           'url': 'u', 'licence': lic, 'official': ok, 'clean': [79.6, 82.8]}])
            text = (Path(d) / 'credits.md').read_text(encoding='utf-8')
        self.assertIn('studio copyright', text)
        self.assertNotIn('WARNING', text)

    def test_the_planner_sees_them(self):
        self.assertEqual(broll.references_line({}), '')
        line = broll.references_line({'references': [{'for': 'Dara Singh', 'url': 'https://youtu.be/aBcDeFgHiJ1'},
                                                     'https://x.com/a/status/1', {'for': 'x'}]})
        self.assertTrue(line.startswith('REFERENCES'))
        self.assertIn('Dara Singh: https://youtu.be/aBcDeFgHiJ1; general: https://x.com/a/status/1', line)
        self.assertNotIn('x:', line.replace('https://x.com', ''))                        # a link-less entry left out


class RingOfPhotos(unittest.TestCase):
    """1.1.1 (the owner: many actresses "from top left, then next, then next, to the top right, a rectangular edge
    loop"): photos appear one after another around the frame's edge and stay."""

    def test_the_boxes_go_around_the_edge(self):
        W, H = 3840, 2160
        bs = broll.ring_boxes(12, W, H)
        self.assertEqual(len(bs), 12)
        self.assertTrue(bs[0]['cx'] < 0.2 and bs[0]['cy'] < 0.3)          # starts top-left
        self.assertTrue(bs[-1]['cx'] > 0.8 and bs[-1]['cy'] < 0.3)        # ends top-right
        self.assertEqual(len({b['cx'] for b in bs[:4]}), 1)                # down the left side first
        self.assertTrue(all(b['cy'] > 0.8 for b in bs[3:9]))              # then along the bottom
        for b in bs:                                                     # inside the frame, the top middle clear
            self.assertTrue(b['w'] / 2 <= b['cx'] <= 1 - b['w'] / 2 and b['h'] / 2 <= b['cy'] <= 1 - b['h'] / 2)
            self.assertFalse(b['cy'] < 0.5 and 0.25 < b['cx'] < 0.75)
        for i, a in enumerate(bs):                                       # no two overlap
            for b in bs[i + 1:]:
                self.assertTrue(abs(a['cx'] - b['cx']) >= a['w'] - 1e-6 or abs(a['cy'] - b['cy']) >= a['h'] - 1e-6)
        self.assertEqual(broll.ring_boxes(0), [])
        three = broll.ring_boxes(3, W, H)
        self.assertEqual([(b['cx'] < 0.5, b['cy'] < 0.5) for b in three], [(True, True), (True, False), (False, True)])

    def test_its_steps_stay_even(self):
        w = [{'id': f'R{k}', 'priority': 2, 't0': 10 + k * 0.27, 't1': 10.27 + k * 0.27, 'min': 0.2, 'max': 0.45,
              'cand_len': 1e9, 'least': 0.2, 'boxed': True, 'ring': True} for k in range(11)]
        w.append({'id': 'R11', 'priority': 2, 't0': 12.97, 't1': 14.07, 'min': 0.8, 'max': 1.5, 'cand_len': 1e9,
                  'least': 0.8, 'boxed': True, 'ring': True})
        placed, missed = broll.lay_out(w, [(11.0, 13.0)], [11.5, 12.4], np.array([10.4, 11.1, 12.0, 13.3]), 100)
        self.assertEqual(missed, [])                                     # a keep-face stretch doesn't stop them
        self.assertEqual([round(b - a, 2) for _, a, b in placed], [0.27] * 11 + [1.1])   # no snapping to pauses

    def timeline(self, d, starts=(10, 15, 20)):
        from PIL import Image
        W, H = 640, 360
        media, v2 = {}, []
        boxes = broll.ring_boxes(len(starts), W, H)
        for k, (f, color) in enumerate(zip(starts, ((200, 40, 40), (40, 200, 40), (40, 40, 200)))):
            p = Path(d) / f'p{k}.jpg'
            Image.new('RGB', (300, 400), color).save(p)
            media[f'a{k}'] = {'path': str(p), 'kind': 'still'}
            v2.append({'media': f'a{k}', 'src_in': 0.0, 'src_out': 0.2, 'rec_f': f, 'len_f': 5 if k < 2 else 20,
                       'layout': 'ring', 'ring': 'R1', 'box': boxes[k], 'plan': f'P{k}'})
        media['b'] = {'path': str(Path(d) / 'p0.jpg'), 'kind': 'still'}
        v2.append({'media': 'b', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 100, 'len_f': 50, 'layout': 'full', 'plan': 'P9'})
        return {'fps': '25/1', 'width': W, 'height': H, 'frames': 200, 'media': media, 'tracks': {'V2': v2}, 'markers': []}

    def test_one_see_through_picture_per_step(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            tl, n = fit.with_rings(self.timeline(d, starts=(10, 18, 23)), Path(d) / 'rings')
            self.assertEqual(n, 1)
            steps = [it for it in tl['tracks']['V2'] if it.get('ring')]
            self.assertEqual([(it['rec_f'], it['len_f']) for it in steps], [(10, 8), (18, 5), (23, 20)])  # to the next
            shown = []
            for it in steps:
                self.assertEqual((it['layout'], it['overlay'], it.get('box')), ('full', True, None))
                img = Image.open(tl['media'][it['media']]['path'])
                self.assertEqual((img.size, img.mode), ((640, 360), 'RGBA'))
                shown.append(int((np.asarray(img)[:, :, 3] > 200).sum()))
            self.assertTrue(shown[0] < shown[1] < shown[2])                 # each step one photo more
            self.assertEqual(tl['tracks']['V2'][-1]['media'], 'b')           # the rest as it was
            again, n_fit = fit.with_fitted(tl, Path(d) / 'fit')
            self.assertEqual([it['media'] for it in again['tracks']['V2'][:3]], [it['media'] for it in steps])

    def test_a_ring_in_the_cold_open_builds_up_again_later(self):
        """Found in the first full edit: the ring played in the cold open and again later; the later one started full."""
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            t = self.timeline(d, starts=(110, 118, 123))
            front = [dict(it, rec_f=it['rec_f'] - 100, cold_open=True) for it in t['tracks']['V2'][:3]]
            t['tracks']['V2'] = [it for it in t['tracks']['V2'] if it['plan'] != 'P9'] + front
            tl, n = fit.with_rings(t, Path(d) / 'rings')
            self.assertEqual(n, 1)                                           # one ring, shown twice
            steps = sorted((it for it in tl['tracks']['V2'] if it.get('ring')), key=lambda x: x['rec_f'])
            self.assertEqual([it['ring_step'] for it in steps], [1, 2, 3, 1, 2, 3])
            self.assertEqual(len({it['media'] for it in steps}), 6)
            shown = [int((np.asarray(Image.open(tl['media'][it['media']]['path']))[:, :, 3] > 200).sum())
                     for it in steps]
            self.assertEqual(shown[:3], shown[3:])                           # the later one builds up the same way
            self.assertTrue(shown[0] < shown[1] < shown[2])

    def test_qa_takes_the_quick_photos_as_meant(self):
        from editkaro import qa
        with tempfile.TemporaryDirectory() as d:
            t = self.timeline(d)
            for it in t['tracks']['V2']:
                it['len_f'] = 5                                              # 0.2 s each, the ring's and P9's
            t['tracks']['V2'][-1]['rec_f'] = 100
            (Path(d) / 'credits.md').write_text(''.join(f'- P{k} at 0:00\n' for k in (0, 1, 2, 9)), encoding='utf-8')
            fail, look, ok = [], [], []
            qa.broll_checks(Path(d), t, 1 / 25, fail, look, ok)
            self.assertEqual(fail, [])
            self.assertEqual([x for x in look if 'shorter' in x], ['B-roll shorter than 0.4 s: P9'])

    def test_a_missing_ring_photo_gets_no_card(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'plan.json').write_text(json.dumps({'items': [{'id': 'P5', 'layout': 'ring'}, {'id': 'P6'}]}),
                                            encoding='utf-8')
            t = tl(2)
            t['markers'] = [{'frame': 10, 'at': 0.4, 'color': 'purple', 'name': 'P5', 'note': 'x', 'id': 'P5', 'by': 'broll', 'dur': 0.4},
                            {'frame': 60, 'at': 2.4, 'color': 'purple', 'name': 'P6', 'note': 'y', 'id': 'P6', 'by': 'broll', 'dur': 1.0}]
            _, n = export.with_placeholders(pdir, t, pdir / 'resolve')
            self.assertEqual(n, 1)                                           # only P6's card


class ColdOpenBreak(unittest.TestCase):
    """1.1.1 (the owner: after the hook, "on that hard gap we just cannot add a simple whoosh or a simple transition: we
    need that television beep"): colour bars and a beep between the cold open and the video's real start; and the
    cold open ends at the cut (it flashed a quarter second of the next take, zoomed)."""

    def test_its_edges_stop_at_a_cut(self):
        from editkaro.timeline import cold_open_edges
        self.assertEqual(cold_open_edges(100, 526, 105, 510, [90, 511, 800]), (100, 511))   # the sliver after 511 goes
        self.assertEqual(cold_open_edges(100, 526, 105, 520, [90, 511, 800]), (100, 526))   # never inside the words
        self.assertEqual(cold_open_edges(100, 526, 105, 510, [102, 800]), (102, 526))       # nor a sliver at its start

    def test_the_break_between_the_hook_and_the_start(self):
        from editkaro import captions
        from editkaro.timeline import front_frames, with_cold_open
        from tests.test_storyboard import ColdOpenInFront
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'bars.mp4'
            f.write_bytes(b'x')
            t = ColdOpenInFront().timeline()
            t['cold_open']['break'] = {'path': str(f), 'fps': '30/1', 'duration': 1.0, 'len_f': 25, 'yours': True}
            out = with_cold_open(t)
        self.assertEqual(front_frames(t), 85)
        self.assertEqual(out['frames'], 285)
        self.assertEqual([(x['rec_f'], x['len_f']) for x in out['tracks']['V1']], [(0, 60), (60, 25), (85, 100), (185, 100)])
        self.assertEqual(out['tracks']['V1'][1]['media'], 'cold-open-break')
        self.assertEqual([x['rec_f'] for x in out['tracks']['A1']], [0, 60, 185])     # its beep on the voice track
        self.assertEqual(out['media']['cold-open-break']['kind'], 'break')
        self.assertEqual([(z['f0'], z['f1']) for z in out['zooms']], [(0, 50), (195, 245)])
        self.assertEqual(out['markers'][0]['frame'], 135)
        cues = captions.with_cold_open([(1.0, 2.0, 'start')], t)
        self.assertEqual(cues, [(4.4, 5.4, 'start')])                                 # later by 85 frames

    def test_the_setting_and_its_own_tv_break(self):
        from fractions import Fraction
        from editkaro import timeline as tlib
        with tempfile.TemporaryDirectory() as d:
            with mock.patch('editkaro.common.CACHE', Path(d)):
                with mock.patch('editkaro.common.settings', return_value={'cold_open_break': False}):
                    self.assertIsNone(tlib.cold_open_break(Fraction(25)))
                with mock.patch('editkaro.common.settings', return_value={'cold_open_break': 'tv'}):
                    b = tlib.cold_open_break(Fraction(25))
                self.assertFalse(b['yours'])
                self.assertEqual(b['len_f'], 25)
                self.assertAlmostEqual(b['duration'], 1.0, delta=0.05)
                r = subprocess.run(['ffmpeg', '-v', 'info', '-i', b['path'], '-af', 'volumedetect', '-f', 'null', '-'],
                                   capture_output=True, text=True, encoding='utf-8', errors='replace')
                self.assertIn('mean_volume', r.stderr)                                # it has its beep
                with mock.patch('editkaro.common.settings', return_value={'cold_open_break': str(Path(d) / 'gone.mp4')}):
                    self.assertEqual(tlib.cold_open_break(Fraction(25), quiet=True)['path'], b['path'])  # back to the TV
                with mock.patch('editkaro.common.settings', return_value={'cold_open_break': b['path']}):
                    self.assertTrue(tlib.cold_open_break(Fraction(25))['yours'])
                from editkaro.timeline import with_cold_open
                from tests.test_storyboard import ColdOpenInFront
                t = ColdOpenInFront().timeline()
                t['cold_open']['break'] = b
                t.update(width=1920, height=1080, markers=[])
                with mock.patch.object(export, 'has_sound', return_value=True):
                    plan = export.resolve_plan(with_cold_open(t), 'x', False)
        brk = next(c for c in plan['clips'] if c['path'] == str(Path(b['path']).resolve()))
        self.assertEqual((brk['track'], brk['record'], brk['frames'], brk['media_type'], brk['start'], brk['end']),
                         (1, 60, 25, None, 0, 29))                                  # its picture and its sound, 30 fps


class ClipsRunOn(unittest.TestCase):
    """1.1.1 (the owner: "the explanation is around 5 seconds and you are showing only a 2-second clip")."""

    def test_which_clips_run_on(self):
        self.assertTrue(broll.runs_on({'run_on': True}, {}))
        self.assertTrue(broll.runs_on({}, {'given': True}))                 # his own links: they show her throughout
        self.assertFalse(broll.runs_on({}, {}))                             # a trailer: only its shot
        self.assertFalse(broll.runs_on({'run_on': True}, {'still': True}))
        self.assertFalse(broll.runs_on({'run_on': False}, {'given': True}))

    def test_how_long_and_from_where(self):
        c = {'shot': (10.0, 12.0)}
        self.assertEqual(broll.piece_room(c, 10.0, 11.0), 2.0)
        self.assertEqual(broll.piece_room(c, 10.0, 11.0, True, 30.0), broll.RUN_ON_LIMIT)
        self.assertEqual(broll.piece_room(c, 10.0, 11.0, True, 4.0), 4.0)
        self.assertEqual(broll.piece_start(c, 10.5, 11.0, 5.0, True), 10.0)     # from the shot's start, on past it
        self.assertEqual(broll.piece_start(c, 10.5, 11.5, 1.0), 10.5)           # as before: around the trim


class ClipsLastTheExplanation(unittest.TestCase):
    """1.1.2 (the owner, again: "this full line should contain the same length of clip", with both people
    named in it): "until" sets a clip's length from the words, and the judges see the whole stretch."""
    SAID = 'Hamne Ramayan TV mein dekha hai Prabhu Ram versus Ravan hamne Mahabharat mein dekha hai Arjun versus Karn'

    def setUp(self):
        self.words = [{'w': w, 's': 1.0 + 0.5 * k, 'e': 1.4 + 0.5 * k} for k, w in enumerate(self.SAID.split())]
        self.lines = {'L8': {'n': 8, 'i0': 0, 'i1': len(self.words) - 1}}
        # the clean video keeps the recording's 0-6.2 s and 7.0-20 s ("hamne" at 6.0 stays, "Mahabharat" at 6.5 is cut)
        self.tl = {'tracks': {'V1': [{'rec_range': [0.0, 6.2], 'rec_in': 0.0}, {'rec_range': [7.0, 20.0], 'rec_in': 6.2}]}}

    def test_until_the_words_end(self):
        end, why = broll.until_end(self.tl, self.words, self.lines, {'line': 'L8', 'say': 'Prabhu Ram versus Ravan'}, 1.5)
        self.assertIsNone(why)
        self.assertAlmostEqual(end, 5.9, places=2)                            # "Ravan" ends at 5.9
        self.assertIn('not said', broll.until_end(self.tl, self.words, self.lines, {'line': 'L8', 'say': 'Bheem'}, 1.5)[1])
        self.assertIn("doesn't exist", broll.until_end(self.tl, self.words, self.lines, {'line': 'L9', 'say': 'x'}, 1.5)[1])
        self.assertIn('cut out', broll.until_end(self.tl, self.words, self.lines, {'line': 'L8', 'say': 'hamne Mahabharat'}, 1.5)[1])
        self.assertIn('at least', broll.until_end(self.tl, self.words, self.lines, {'line': 'L8', 'say': 'Ramayan TV'}, 1.5)[1])

    def test_the_plan_check_notes_short_clips(self):
        plan = {'items': [
            {'id': 'P2', 'type': 'broll', 'at': 1.5, 'dur': 1.3, 'anchor': {'line': 'L8'}},          # 3.5 s explained
            {'id': 'P3', 'type': 'broll', 'at': 5.0, 'dur': 4.0, 'anchor': {'line': 'L8'}, 'until': {'say': 'x'}},
            {'id': 'P4', 'type': 'broll', 'at': 9.5, 'dur': 0.5, 'dur_range': [0.4, 0.6], 'anchor': {'line': 'L8'}},
            {'id': 'P5', 'type': 'broll', 'at': 11.0, 'dur': 1.5, 'anchor': {'line': 'L8'}}]}      # only 1.9 s left
        got = broll.short_of_explanation(plan, self.tl, self.words, self.lines)
        self.assertEqual([(it['id'], gap) for it, gap in got], [('P2', 3.5)])

    def test_the_judge_sees_the_whole_stretch(self):
        c = {'c': 'C1', 'in': 10.0, 'out': 11.0, 'z': 3.0}
        self.assertEqual(broll.stretch(c, 4.0), (8.5, 12.5))
        self.assertIsNone(broll.stretch(c, 1.2))                             # the matched moment is long enough
        self.assertIsNone(broll.stretch({**c, 'still': True}, 4.0))
        self.assertEqual(broll.stretch({**c, 'in': 0.5, 'out': 1.0}, 4.0), (0.0, 4.0))
        seen = []
        with mock.patch.object(broll, '_frame', lambda cand, t: seen.append(round(t, 2)) or
                               np.zeros((broll.TH, broll.TW, 3), np.uint8)):
            long, short = broll._cand_cell(c, 4.0), broll._cand_cell(c, 1.0)
        self.assertEqual(seen[:4], [8.55, 9.83, 11.17, 12.45])                 # four pictures across it
        self.assertEqual(long.shape[1], short.shape[1])                        # as wide as before, twice as tall
        self.assertEqual(long.shape[0], 2 * (broll.TH + 18) + 18)

    def test_a_gif_loops_as_long_as_the_words(self):
        """The owner: when no clip shows that moment, a good GIF of it; a GIF loops, so it can last the explanation."""
        from editkaro.common import ffmpeg, probe
        with tempfile.TemporaryDirectory() as d:
            gif = Path(d) / 'mine' / 'P3.gif'
            gif.parent.mkdir()
            ffmpeg('-f', 'lavfi', '-i', 'testsrc=size=160x90:rate=10:duration=1', str(gif))
            c = broll.your_candidate(gif, want=2.5)
            self.assertTrue(c['video'].endswith('P3-x3.mp4'))
            self.assertGreaterEqual(float(probe(c['video'])['duration']), 2.9)
            self.assertAlmostEqual(c['out'] - c['in'], 2.5, places=2)
            once = broll.your_candidate(gif, want=0.8)                         # shorter than one loop: as before
            self.assertTrue(once['video'].endswith('P3.mp4'))


if __name__ == '__main__':
    unittest.main()
