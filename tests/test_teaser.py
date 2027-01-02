"""2.1.2, the owner's look at his first film review in Resolve (2026-12-23): the opening as a teaser (black and white,
"COMING UP") until the TV beep, a hook line that keeps words the video itself no longer has ("the hook stays as it was"),
and his face in the middle of the picture by itself ("these are basic knowledge of editing"). No speech model, no internet.

    python run.py test
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import captions, export, hearagain, polish, teaser, timeline as tlm  # noqa: E402
from editkaro import cut as cutlib  # noqa: E402
from tests.test_hook_lines import two_lines_in_front  # noqa: E402

ON = {'jump_zoom': True, 'jump_zoom_scale': 1.08, 'center_face': True}


class ALineKeepsItsOwnWords(unittest.TestCase):
    def timeline(self):
        t = two_lines_in_front()                        # frames 110-170 (6.4-8.8 s of the recording), then 20-50
        t['cold_open']['parts'][0]['tail'] = [{'media': 'm1', 'src_in': 20.0, 'src_out': 21.0, 'len_f': 25,
                                               'range': [20.0, 21.0]}]
        return t

    def test_the_cut_words_play_after_their_line_and_nowhere_else(self):
        t = self.timeline()
        out = tlm.with_cold_open(t)
        self.assertEqual(tlm.front_frames(t), 60 + 25 + 30)
        self.assertEqual([(x['rec_f'], x['len_f'], round(x['src_in'], 2)) for x in out['tracks']['V1'][:4]],
                         [(0, 60, 6.4), (60, 25, 20.0), (85, 30, 0.8), (115, 100, 0.0)])
        for name in ('V1', 'A1'):                       # no gap, nothing over another
            at = 0
            for x in out['tracks'][name]:
                self.assertEqual(x['rec_f'], at, name)
                at += x['len_f']
            self.assertEqual(at, out['frames'], name)
        self.assertEqual(sum(1 for x in out['tracks']['V1'] if x['src_in'] == 20.0), 1)

    def test_the_first_lines_tail_is_not_the_openings(self):
        t = self.timeline()
        self.assertNotIn('tail', tlm.cold_open_of(t['cold_open']['parts']))
        t['cold_open']['tail'] = [{'media': 'm1', 'src_in': 40.0, 'src_out': 40.4, 'len_f': 10}]
        self.assertEqual([len(x) for x in tlm.cold_open_tails(t['cold_open'])], [1, 1])
        self.assertEqual(tlm.front_frames(t), 125)
        self.assertEqual([x['src_in'] for x in tlm.with_cold_open(t)['tracks']['V1'][:4]], [6.4, 20.0, 0.8, 40.0])

    def test_its_own_zoom_and_its_captions(self):
        t = self.timeline()
        t['cold_open']['parts'][0]['tail'][0]['zoom'] = {'scale': 1.1, 'cx': 0.55, 'cy': 0.5, 'kind': 'jump'}
        out = tlm.with_cold_open(t)
        self.assertIn((60, 85, 1.1), [(z['f0'], z['f1'], z['scale']) for z in out['zooms']])
        words = [{'w': 'cut', 's': 20.1, 'e': 20.4}, {'w': 'words', 's': 20.5, 'e': 20.9}]
        cs = captions.with_cold_open([(4.5, 6.5, 'first'), (0.9, 1.9, 'second')], t, words)
        self.assertEqual(cs[:3], [(0.1, 2.1, 'first'), (2.5, 3.5, 'cut words'), (3.5, 4.5, 'second')])

    def test_from_cut_json(self):
        op = {'kind': 'cold_open', 'what': 'x', 'range': [4.0, 6.0],
              'parts': [{'from': 'L2', 'to': 'L2', 'range': [4.0, 6.0], 'tail': [8.0, 9.0]}]}
        self.assertEqual(cutlib.removals_of({'opening': op}, {'groups': []}, 60.0)[1], [])
        op['parts'][0]['tail'] = [8.0, 30.0]
        self.assertTrue(any('"tail" of L2' in e for e in cutlib.removals_of({'opening': op}, {'groups': []}, 60.0)[1]))


class TheLook(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.d = Path(self.dir.name)

    def timeline(self, **look):
        t = two_lines_in_front()
        t.update(width=320, height=180)
        t['cold_open']['look'] = {'style': 'bw', 'label': 'COMING UP', **look}
        return t

    def test_what_may_be_asked(self):
        self.assertEqual(teaser.problems(None), [])
        self.assertEqual(teaser.problems({'style': 'bw', 'label': 'COMING UP'}), [])
        self.assertEqual(teaser.problems({'label': ''}), [])
        self.assertTrue(teaser.problems({'style': 'sepia'}))
        self.assertTrue(teaser.problems({'style': 'bw', 'label': 'x' * 40}))
        self.assertTrue(teaser.problems('bw'))
        op = {'kind': 'cold_open', 'what': 'x', 'range': [4.0, 6.0], 'look': {'style': 'pink'}}
        self.assertTrue(any('"look"' in e for e in cutlib.removals_of({'opening': op}, {'groups': []}, 60.0)[1]))

    def test_no_look_changes_nothing(self):
        t = two_lines_in_front()
        shown = tlm.with_cold_open(t)
        self.assertEqual(teaser.with_look(shown, self.d), (shown, 0))
        self.assertIsNone(teaser.lay_label(self.d, t))

    def test_one_label_over_the_whole_opening_with_the_logo_in_it(self):
        from PIL import Image
        t = self.timeline()
        logo = self.d / 'logo.png'
        pic = Image.new('RGBA', (320, 180), (0, 0, 0, 0))
        pic.paste((0, 0, 255, 255), (280, 150, 310, 170))
        pic.save(logo)
        t['media']['logo'] = {'path': str(logo), 'kind': 'still'}
        t['tracks']['V4'] = [{'media': 'logo', 'src_in': 0.0, 'src_out': 8.0, 'rec_f': 0, 'len_f': 200, 'kind': 'logo'}]
        teaser.lay_label(self.d, t, logo)
        out = tlm.with_cold_open(t)
        self.assertEqual([(x['media'], x['rec_f'], x['len_f']) for x in out['tracks']['V4']],
                         [('teaser-label', 0, 90), ('logo', 90, 200)])
        img = Image.open(out['media']['teaser-label']['path'])
        self.assertEqual(img.getpixel((295, 160)), (0, 0, 255, 255))         # the logo stays where it was
        self.assertGreater(img.crop((0, 0, 160, 60)).getchannel('A').getextrema()[1], 200)   # the label, top left
        self.assertEqual(img.crop((0, 60, 270, 180)).getchannel('A').getextrema()[1], 0)

    def test_another_label_is_another_file(self):
        """EK-020: a changed text gets a new file name (Resolve keeps the picture of a name it knows); the same
        text keeps its name."""
        t = self.timeline()
        a = teaser.lay_label(self.d, t)
        self.assertEqual(teaser.lay_label(self.d, t), a)
        t['cold_open']['look']['label'] = 'LANKA NEXT'
        b = teaser.lay_label(self.d, t)
        self.assertNotEqual(a, b)
        self.assertEqual(t['cold_open']['look']['png'], b)
        self.assertTrue(Path(a).is_file() and Path(b).is_file())
        self.assertEqual(sorted(p.name for p in Path(a).parent.iterdir()), sorted([Path(a).name, Path(b).name]))

    def test_polish_draws_it_again_with_the_logo_and_the_colours(self):
        from PIL import Image
        t = self.timeline()
        logo = self.d / 'logo.png'
        Image.new('RGBA', (320, 180), (0, 0, 0, 0)).save(logo)
        t['media']['logo'] = {'path': str(logo), 'kind': 'still'}
        t['tracks']['V4'] = [{'media': 'logo', 'src_in': 0.0, 'src_out': 8.0, 'rec_f': 0, 'len_f': 200, 'kind': 'logo'}]
        with mock.patch.object(polish, '_COLOURS', {'accent': (0, 200, 0), 'from': {}, 'warnings': []}):
            png = polish.opening_label(self.d, t)
        self.assertIn((0, 200, 0, 255), {c for _, c in Image.open(png).getcolors(100000)})
        t['cold_open'].pop('look')
        self.assertIsNone(polish.opening_label(self.d, t))

    def test_a_label_without_polish_too(self):
        t = self.timeline()
        teaser.lay_label(self.d, t)                     # (no logo track yet)
        self.assertEqual([x['len_f'] for x in tlm.with_cold_open(t)['tracks']['V4']], [90])
        t['cold_open']['look']['label'] = ''
        self.assertIsNone(teaser.lay_label(self.d, t))
        self.assertNotIn('V4', tlm.with_cold_open(t)['tracks'])

    @unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
    def test_the_openings_clips_turn_grey_and_the_video_keeps_its_colours(self):
        from PIL import Image
        t = self.timeline()
        for name, colour in (('raw', 'red'), ('piece', 'green')):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c={colour}:s=320x180:r=25:d=11',
                            '-f', 'lavfi', '-i', 'sine=d=11', '-shortest', str(self.d / f'{name}.mp4')], check=True)
        t['media']['m1'].update(path=str(self.d / 'raw.mp4'), fps='25/1', duration=11.0)
        t['media']['a1'].update(path=str(self.d / 'piece.mp4'), fps='25/1', duration=11.0)
        shown, n = teaser.with_look(tlm.with_cold_open(t), self.d / 'bw', ['-c:v', 'libx264', '-preset', 'ultrafast'])
        self.assertEqual(n, 3)                          # two hook lines and the first one's clip

        def colour(path, at):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(at), '-i', str(path), '-frames:v', '1',
                            str(self.d / 'f.png')], check=True)
            r, g, b = Image.open(self.d / 'f.png').convert('RGB').getpixel((160, 90))
            return max(r, g, b) - min(r, g, b)
        front = [export.picture_for(shown, it, False) for it in shown['tracks']['V1']]
        self.assertTrue(all(colour(p[0], p[1] + 0.2) < 12 for p in front[:2]))
        self.assertTrue(all(colour(p[0], p[1] + 0.2) > 100 for p in front[2:]))
        self.assertAlmostEqual(front[0][2] - front[0][1], 2.4, 3)            # as long as before
        self.assertEqual(export.media_for(shown, shown['tracks']['V1'][0], False)[:2], (str(self.d / 'raw.mp4'), 6.4))  # its sound
        clips = [shown['media'][it['media']]['path'] for it in shown['tracks']['V2']]
        self.assertIn('bw-', Path(clips[0]).name)
        self.assertEqual(Path(clips[1]).name, 'piece.mp4')
        pieces = export.v1_pieces(shown)                # a zoom inside the opening cuts the copy at the same moment
        cut = next(p for p in pieces if p['rec_f'] == 50)
        self.assertAlmostEqual(export.picture_for(shown, cut, False)[1], 2.0, 3)


class ATeaserByItself(unittest.TestCase):
    """EK-019, his yes (2026-12-23): "If the video is like longer than 10 minutes, then we will use that ... they can just
    remove it if they don't want it"."""
    OP = {'kind': 'cold_open', 'from': 'L5', 'to': 'L5', 'range': [4.0, 6.0], 'what': 'your boldest line'}

    def look(self, op=None, seconds=700.0, before=None, screen='hinglish', **cfg):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'project.json').write_text(json.dumps({'screen_text': screen}))
            with mock.patch('editkaro.common.settings', return_value=cfg):
                return teaser.look_for(Path(d), {**self.OP, **(op or {})}, seconds, before)

    def test_only_a_long_video_and_only_when_nothing_else_was_said(self):
        self.assertEqual(self.look(), {'style': 'bw', 'label': 'COMING UP'})
        self.assertEqual(self.look(seconds=600.0), {'style': 'none'})                 # 10 minutes: not longer
        self.assertEqual(self.look(seconds=400.0, teaser_min_s=300), {'style': 'bw', 'label': 'COMING UP'})
        self.assertEqual(self.look(teaser_look='none'), {'style': 'none'})            # the way back
        self.assertEqual(self.look({'look': {'style': 'none'}}), {'style': 'none'})   # "no black and white in the hook"
        self.assertEqual(self.look({'look': {'style': 'bw', 'label': 'LANKA NEXT'}}, 60.0),
                         {'style': 'bw', 'label': 'LANKA NEXT'})
        self.assertEqual(self.look(screen='hindi')['label'], teaser.LABELS['hindi'])
        for look in ({'style': 'none'}, self.look(screen='hindi')):
            self.assertEqual(teaser.problems(look), [])
        self.assertIsNone(teaser.look_of({'cold_open': {'look': {'style': 'none'}}}))

    def test_an_opening_he_has_seen_plain_stays_plain(self):
        old = {'lines': ['L5', 'L5'], 't0': 4.0, 't1': 6.0}                           # built before: no "look" at all
        self.assertIsNone(self.look(before=old))
        self.assertEqual(self.look(before={**old, 'lines': ['L7', 'L7']})['style'], 'bw')      # another line now
        self.assertEqual(self.look(before={**old, 'look': {'style': 'none'}})['style'], 'bw')  # it was short, now long
        two = {'parts': [{'from': 'L5', 'to': 'L5'}, {'from': 'L9', 'to': 'L10'}]}
        self.assertIsNone(self.look(two, before={**old, 'parts': [{'lines': ['L5', 'L5']}, {'lines': ['L9', 'L10']}]}))

    def test_the_plan_says_it_before_his_yes_and_the_pick_keeps_his_word(self):
        from editkaro import brief, storyboard
        from tests.test_storyboard import project
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            _, info = brief._info(pdir)
            o = {'kind': 'cold_open', 'from': 'L5', 'to': 'L6', 'what': 'your boldest line first'}
            b = {'understood': 'The burning of Lanka.', 'direction': {'name': 'Lively', 'what': 'quick'}, 'opening': o, 'how': []}
            with mock.patch('editkaro.common.settings', return_value={}):
                self.assertEqual(teaser.plan_line(pdir, o), '')                      # a minute long: plain
                (pdir / 'timeline.json').write_text(json.dumps({**tl, 'duration': 760.0}))
                said = teaser.plan_line(pdir, o)
                self.assertEqual(teaser.plan_line(pdir, {**o, 'look': {'style': 'none'}}), '')
            self.assertIn('black and white, "COMING UP" at the top', said)
            text = brief.message(b, words, info, said)
            self.assertLess(text.index('your boldest line first'), text.index('looks like a teaser'))
            storyboard.set_opening(pdir, {**o, 'look': {'style': 'none'}}, words, info)
            storyboard.set_opening(pdir, {**o, 'from': 'L7', 'to': 'L7'}, words, info)          # other lines, same wish
            op = json.loads((pdir / 'cut.json').read_text(encoding='utf-8'))['opening']
            self.assertEqual((op['from'], op['look']), ('L7', {'style': 'none'}))
            self.assertTrue(any('"look"' in p for p in storyboard.check_opening({**o, 'look': {'style': 'pink'}}, info, words=words)))


class FaceInTheMiddle(unittest.TestCase):
    def timeline(self, n=2, broll=()):
        """n pieces of 100 frames (25 fps), one after another in one recording."""
        return {'fps': '25/1', 'width': 1920, 'height': 1080, 'frames': 100 * n, 'duration': 4.0 * n, 'markers': [],
                'media': {'m1': {'path': '/x/raw.mp4', 'kind': 'raw', 'height': 2160}},
                'tracks': {'V1': [{'media': 'm1', 'src_in': 10.0 * k, 'src_out': 10.0 * k + 4, 'rec_f': 100 * k, 'len_f': 100}
                                  for k in range(n)],
                           'V2': [{'media': 'a', 'rec_f': a, 'len_f': b - a} for a, b in broll]}}

    def samples(self, *spans):
        rows = [(a + i * 0.2, (cx, 0.4)) for a, b, cx in spans for i in range(int((b - a) / 0.2) + 1)]
        return {'raw.mp4': ([t for t, _ in rows], [c for _, c in rows])}

    def off(self, z, face):
        """Where the face is on screen after the zoom, from the middle."""
        return abs((face - z['cx']) * z['scale'])

    def zooms(self, t, s, beats=()):
        with mock.patch.object(polish, 'settings', return_value=ON):
            return polish.plan_zooms(t, beats, {}, {}, lambda a, b: 0.0, centred=polish.center_plan(t, {}, s))

    def test_every_piece_is_moved_the_even_ones_too(self):
        t = self.timeline()
        z = self.zooms(t, self.samples((0, 4, 0.58), (10, 14, 0.56)))
        self.assertEqual([(x['f0'], x['f1']) for x in z], [(0, 100), (100, 200)])
        self.assertLess(self.off(z[0], 0.58), 0.03)
        self.assertLess(self.off(z[1], 0.56), 0.03)
        self.assertGreater(z[1]['scale'], z[0]['scale'])                     # the jump zoom still hides the cut
        for x in z:
            self.assertTrue(0.5 / x['scale'] <= x['cx'] <= 1 - 0.5 / x['scale'])   # no edge of the recording shows

    def test_a_face_in_the_middle_is_left_alone(self):
        z = self.zooms(self.timeline(), self.samples((0, 4, 0.505), (10, 14, 0.49)))
        self.assertEqual([(x['f0'], x['scale']) for x in z], [(100, 1.08)])  # only the jump zoom, as before

    def test_the_position_changes_only_under_a_clip(self):
        t = self.timeline(1, broll=[(40, 60)])
        z = self.zooms(t, self.samples((0, 1.5, 0.56), (2.5, 4, 0.51)))
        self.assertEqual([(x['f0'], x['f1']) for x in z], [(0, 50), (50, 100)])
        self.assertGreater(z[0]['cx'], z[1]['cx'])
        with mock.patch.object(polish, 'settings', return_value=ON):
            whole = polish.center_plan(t, {}, self.samples((0, 1.5, 0.56), (2.5, 4, 0.51)), split=False)
        self.assertEqual(len(whole[0]), 1)              # (without polish: one position a piece)

    def test_a_punch_in_goes_in_from_there(self):
        t = self.timeline(1)
        s = self.samples((0, 4, 0.58))
        z = self.zooms(t, s, [(1.0, 2.0, 'word')])
        around, punch = z[0], next(x for x in z if x['kind'] == 'punch')
        self.assertGreater(punch['scale'], around['scale'] + 0.05)
        self.assertLess(self.off(punch, 0.58), 0.03)

    def test_sitting_at_the_side_on_purpose_stays(self):
        self.assertEqual(polish.center_plan(self.timeline(), {}, self.samples((0, 4, 0.72), (10, 14, 0.74))), {})

    def test_the_faces_come_from_the_reader_or_the_middle_frame(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'read').mkdir()
            (Path(d) / 'read' / 'face-hands.json').write_text(json.dumps({'pieces': [
                {'key': 'raw.mp4|0.000|4.000', 'samples': [{'f': 0.2 * i, 'face': [0.5, 0.2, 0.2, 0.4]} for i in range(20)]
                 + [{'f': 9.0, 'face': None}]}]}))
            s = polish.face_samples(d)
        cx, cy = polish.face_in(s, 'C:/other/raw.mp4', 0.0, 4.0)
        self.assertAlmostEqual(cx, 0.6)
        self.assertAlmostEqual(cy, 0.4)
        self.assertIsNone(polish.face_in(s, '/x/raw.mp4', 50.0, 54.0))
        plan = polish.center_plan(self.timeline(), {0: (0.58, 0.4), 1: (0.58, 0.4)}, {})
        self.assertEqual(sorted(plan), [0, 1])

    def test_without_polish_and_the_way_back(self):
        t = self.timeline()
        faces = {0: (0.58, 0.4), 1: (0.57, 0.4)}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(polish, 'face_centres', return_value=faces):
            with mock.patch.object(polish, 'settings', return_value=ON):
                self.assertEqual(len(polish.routine_zooms(d, t)), 2)
                self.assertIsNone(polish.routine_zooms(d, {**t, 'zooms': []}))   # polish laid its own
            with mock.patch.object(polish, 'settings', return_value={**ON, 'center_face': False}):
                self.assertIsNone(polish.routine_zooms(d, t))

    def test_the_openings_own_words_too(self):
        t = self.timeline()
        t['cold_open'] = {'f0': 0, 'f1': 100, 'len_f': 100, 'tail': [{'media': 'm1', 'src_in': 20.0, 'src_out': 22.0, 'len_f': 50}]}
        s = self.samples((0, 4, 0.56), (10, 14, 0.56), (20, 22, 0.58))
        with mock.patch.object(polish, 'settings', return_value=ON):
            t['zooms'] = polish.plan_zooms(t, [], {}, {}, lambda a, b: 0.0, centred=polish.center_plan(t, {}, s))
            polish.center_tails(t, s)
        z = t['cold_open']['tail'][0]['zoom']
        self.assertLess(self.off(z, 0.58), 0.03)
        self.assertGreater(z['scale'], t['zooms'][0]['scale'] + 0.03)        # another take: another size
        self.assertEqual(tlm.with_cold_open(t)['zooms'][1]['f0'], 100)


class WhatStaysOutOfTheTeaser(unittest.TestCase):
    """EK-040 (27 Dec 2026): a label, a meme or its sound that belongs to the video itself ("hook": false) was left out of the
    opening in Resolve, but showed and was heard in the saved video's opening ("COMING UP" with two old labels under it)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)

    def timeline(self):
        still = {'src_in': 0.0, 'src_out': 1.0, 'rec_f': 50, 'len_f': 25}
        return {'fps': '25/1', 'width': 320, 'height': 180, 'frames': 100, 'duration': 4.0, 'markers': [], 'zooms': [],
                'media': {'label': {'path': str(self.d / 'label.png'), 'kind': 'still'},
                          'text': {'path': str(self.d / 'text.png'), 'kind': 'still'},
                          'beep': {'path': str(self.d / 'beep.wav')}},
                'tracks': {'V1': [], 'V2': [], 'V3': [{'media': 'text', **still}],
                           'V6': [{'media': 'label', 'kind': 'graphic', 'hook': False, **still}], 'A1': [],
                           'A3': [{'media': 'beep', 'hook': False, **still}]},
                'cold_open': tlm.cold_open_of([{'f0': 0, 'f1': 25, 'len_f': 25, 't0': 0.0, 't1': 1.0, 'lines': ['L1', 'L1'], 'say': 'one'},
                                               {'f0': 50, 'f1': 75, 'len_f': 25, 't0': 2.0, 't1': 3.0, 'lines': ['L3', 'L3'], 'say': 'two'}])}

    def test_which_lines_need_it(self):
        from editkaro import preview
        t = self.timeline()
        plain, ks = preview.for_the_opening(t)
        self.assertEqual(ks, [1])
        self.assertEqual([len(plain['tracks'][k]) for k in ('V3', 'V6', 'A3')], [1, 0, 0])
        self.assertEqual(len(t['tracks']['V6']), 1)     # the video itself keeps its label
        del t['tracks']['V6'][0]['hook'], t['tracks']['A3'][0]['hook']
        self.assertEqual(preview.for_the_opening(t), (t, []))
        t.pop('cold_open')
        self.assertEqual(preview.for_the_opening(t), (t, []))

    @unittest.skipUnless(shutil.which('ffmpeg'), 'no ffmpeg')
    def test_in_a_real_saved_video(self):
        import numpy as np
        from PIL import Image
        from editkaro import preview
        for name, box in (('label', (0, 0, 80, 60)), ('text', (240, 120, 320, 180))):
            img = Image.new('RGBA', (320, 180), (0, 0, 0, 0))
            img.paste((255, 255, 255, 255), box)
            img.save(self.d / f'{name}.png')
        run = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i']
        subprocess.run([*run, 'sine=f=440:d=1:r=48000', str(self.d / 'beep.wav')], check=True)
        subprocess.run([*run, 'color=c=gray:s=320x180:r=25:d=4', '-f', 'lavfi', '-i', 'sine=f=100:r=48000:d=4', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(self.d / 'clean.mp4')], check=True)
        out = preview.make(self.d, self.timeline(), self.d / 'clean.mp4', ['-c:v', 'libx264', '-preset', 'ultrafast'], quiet=True)

        def seen(t):                                    # (the label's corner, the text's corner) are white
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(out), '-frames:v', '1', '-f', 'rawvideo',
                                '-pix_fmt', 'gray', '-'], capture_output=True)
            px = np.frombuffer(r.stdout, np.uint8).reshape(180, 320)
            return bool(px[20:40, 20:60].mean() > 200), bool(px[140:160, 260:300].mean() > 200)

        def beep(a):                                    # how loud 440 Hz is, beside the voice's 100 Hz
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(a), '-t', '0.5', '-i', str(out), '-ac', '1', '-ar', '48000',
                                '-f', 'f32le', '-'], capture_output=True)
            x = np.abs(np.fft.rfft(np.frombuffer(r.stdout, np.float32)))
            hz = np.fft.rfftfreq(2 * len(x) - 2, 1 / 48000)
            return x[np.abs(hz - 440).argmin()] / x[np.abs(hz - 100).argmin()]
        self.assertEqual(seen(1.5), (False, True))      # the opening's second line: its own text, no label
        self.assertEqual(seen(4.5), (True, True))       # the same line in the video itself: both
        self.assertEqual(seen(0.5), (False, False))
        self.assertLess(beep(1.2), 0.05)
        self.assertGreater(beep(4.2), 0.3)


class HisWordsOverIt(unittest.TestCase):
    """EK-052: in a stream's opening a line that is hard to hear stands on screen, and so does his strongest one; never what the game writes itself."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        say = lambda text, at, p=0.95: [{'w': w, 's': round(at + 0.4 * i, 2), 'e': round(at + 0.4 * i + 0.3, 2), 'p': p, 'part': 0} for i, w in enumerate(text.split())]
        self.words = say('mera pul gir gaya', 1.0) + say('come to me now', 11.0) + say('are hanuman kahan ho', 21.0)
        self.words[-3]['p'] = 0.1                       # "hanuman" was hard to hear
        self.project = {'stream': {'from': 'lanka'}, 'sources': [{'path': 'x.mp4', 'duration': 40.0, 'offset': 0.0}]}
        self.save()
        self.scan = {'shows': [[11.0, {}, {'sub': ['Come to me now, Vibhishan.']}]], 'loud': [], 'change': []}

    def save(self, **more):
        (self.d / 'transcript').mkdir(exist_ok=True)
        (self.d / 'transcript' / 'words.json').write_text(json.dumps(self.words))
        (self.d / 'project.json').write_text(json.dumps({**self.project, **more}))

    def timeline(self, *wishes):
        spans = [(0, 100), (250, 350), (500, 600)]      # 0-4 s, 10-14 s, 20-24 s
        hooks = [{'f0': a, 'f1': b, 'len_f': b - a, 't0': a / 25, 't1': b / 25, 'lines': ['L1', 'L1'], 'say': 'x', 'seen': 'x'} for a, b in spans]
        for h, w in zip(hooks, wishes):
            if w is not None:
                h['words'] = w
        return {'fps': '25/1', 'width': 320, 'height': 180, 'frames': 1000, 'duration': 40.0, 'markers': [], 'zooms': [], 'media': {'m1': {'path': 'x.mp4', 'kind': 'raw'}},
                'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': 40.0, 'rec_f': 0, 'len_f': 1000, 'rec_in': 0.0, 'rec_range': [0.0, 40.0]}], 'V2': [], 'V3': [], 'A1': []},
                'cold_open': tlm.cold_open_of(hooks)}

    def lines(self, t, **cfg):
        from editkaro.common import settings
        with mock.patch('editkaro.gamescan.fresh', lambda d, name: self.scan if name == 'scan.json' else None), \
                mock.patch('editkaro.common.settings', return_value={**settings(), **cfg}):
            return [(r['part'], r['text'], r['why']) for r in teaser.word_lines(self.d, t)]

    def test_the_hard_line_and_the_strongest_one(self):
        self.assertEqual(self.lines(self.timeline()), [(0, 'mera pul gir gaya', 'your strongest line'), (2, 'are hanuman kahan ho', 'hard to hear')])

    def test_none_when_he_wants_none(self):
        self.assertEqual(self.lines(self.timeline(), teaser_words=False), [])
        self.assertEqual([k for k, _, _ in self.lines(self.timeline(None, None, False))], [0])
        with mock.patch.object(teaser, 'word_lines', return_value=[]):
            t = self.timeline()
            t['cold_open']['drawn'] = ['old']
            self.assertEqual(teaser.lay_words(self.d, t), [])
            self.assertNotIn('drawn', t['cold_open'])   # (a build without them takes the old ones away)

    def test_his_own_spelling_and_a_wish(self):
        self.assertEqual(self.lines(self.timeline('Mera pul gir gaya, yaar!', True, False)),
                         [(0, 'Mera pul gir gaya, yaar!', 'asked'), (1, 'come to me now', 'asked')])
        self.assertTrue(teaser.words_wish(3))
        op = {'kind': 'cold_open', 'parts': [{'from': 'L2', 'to': 'L2', 'range': [4.0, 6.0], 'words': 5}]}
        self.assertTrue(any('"words"' in e for e in cutlib.removals_of({'opening': op}, {'groups': []}, 60.0)[1]))

    def test_english_while_the_game_talks_is_nobodys(self):
        story = [(10.0, 'Where is the giant?')]
        self.assertFalse(teaser.is_his('hold on a second', 12.0, story))
        self.assertTrue(teaser.is_his('hold on a second', 30.0, story))
        self.assertTrue(teaser.is_his('hold on bhai kya hai', 12.0, story))
        self.assertFalse(teaser.is_his('hai', 30.0, story))                  # (one small word is no line)

    def test_a_loud_game_makes_a_line_hard_to_hear(self):
        import numpy as np
        g = {'loud': np.full(160, -40.0), 'sounds': []}
        g['loud'][4:12] = -18.0                          # he says it at 1.0 to 2.9
        self.assertFalse(teaser.under_the_game(g, [(1.0, 2.9)], 1.0, 2.9))
        g['loud'][14:30] = -20.0
        self.assertTrue(teaser.under_the_game(g, [(1.0, 2.9)], 1.0, 2.9))
        self.assertTrue(teaser.under_the_game({**g, 'loud': np.full(160, -40.0), 'sounds': [[2.0, 3.0, 'explosion', 0.9]]}, [(1.0, 2.9)], 1.0, 2.9))

    def laid_rows(self, t):
        with mock.patch('editkaro.gamescan.fresh', lambda d, name: self.scan if name == 'scan.json' else None):
            return teaser.word_lines(self.d, t)

    def laid(self, t):
        with mock.patch('editkaro.gamescan.fresh', lambda d, name: self.scan if name == 'scan.json' else None):
            return teaser.lay_words(self.d, t)

    def test_they_play_with_their_part_and_nowhere_else(self):
        t = self.timeline()
        drawn = self.laid(t)
        self.assertEqual([d['part'] for d in drawn], [0, 2])
        shown = tlm.with_cold_open(t)
        self.assertEqual([(x['rec_f'], x['text']) for x in shown['tracks']['V3']], [(drawn[0]['f0'], 'mera pul gir gaya'), (200 + drawn[1]['f0'], 'are hanuman kahan ho')])
        self.assertTrue(all(x['rec_f'] + x['len_f'] <= 300 and shown['media'][x['media']]['kind'] == 'still' for x in shown['tracks']['V3']))
        self.assertEqual(teaser.words_at(t, 1.5), [drawn[0]['png']])
        self.assertEqual(teaser.words_at(t, 11.5), [])
        self.assertIn('hanuman was hard to hear', ' '.join(teaser.words_lines(drawn)))

    def test_where_a_text_stands_already_nothing_more_is_written(self):
        t = self.timeline()
        t['tracks']['V3'] = [{'media': 'm1', 'rec_f': 20, 'len_f': 60, 'src_in': 0.0, 'src_out': 1.0}]
        self.assertEqual([d['part'] for d in self.laid(t)], [2])

    def heard_again(self, t, *second):
        """The second ear's words, one text for each line it is asked for; they lie evenly over the line."""
        self.asked = []

        def ear(audio, clips, device):
            self.asked += clips
            return [[{'w': w, 's': a + 1.0 + i * (b - a - 2.0) / len(s.split()), 'e': a + 1.1 + i * (b - a - 2.0) / len(s.split())} for i, w in enumerate(s.split())]
                    for (a, b), s in zip(clips, second)]
        import numpy as np
        import soundfile as sf
        sf.write(self.d / 'audio16k.wav', np.zeros(16000 * 40, np.float32), 16000)
        with mock.patch('editkaro.gamescan.fresh', lambda d, name: self.scan if name == 'scan.json' else None), mock.patch('editkaro.gpu.pick_device', return_value='cpu'), \
                redirect_stdout(StringIO()):
            hearagain.listen(self.d, t, ear)
            return ' '.join(hearagain.lines(self.d, t)), teaser.word_lines(self.d, t)

    def test_an_odd_line_is_heard_by_a_second_ear(self):
        """EK-055: a line that stood there as "gada gada gada gada" was really "gada gada kisi rath se takra gayi"."""
        for w, text in zip(self.words[8:], 'are gada gada gada'.split()):
            w['w'], w['p'] = text, 0.9
        self.save(language='hinglish', created='2027-01-02T10:00:00')
        t = self.timeline(False, False, True)
        say, rows = self.heard_again(t, 'are gada gada rath se takraayi')
        self.assertEqual(self.asked, [(20.0, 23.5)])                         # (only its seconds)
        self.assertIn('part 3', say)
        self.assertIn('3 times in a row', say)
        self.assertIn('are gada gada rath se takraayi', say)
        self.assertEqual([r['text'] for r in rows], ['are gada gada gada'])  # (never changed by itself)
        self.heard_again(t, 'something else')
        self.assertEqual(self.asked, [])                                     # (heard once)
        self.assertEqual(self.heard_again(self.timeline(False, False, 'Are, rath se takraayi!'))[0], '')     # (written down without it: settled)
        self.assertIn('part 3', self.heard_again(self.timeline(False, False, 'Are gada gada gada!'))[0])

    def test_two_ears_that_agree_are_enough(self):
        self.save(language='hinglish', created='2027-01-02T10:00:00')
        self.assertEqual([r.get('unsure') for r in self.laid_rows(self.timeline(False, False))], [['hanuman']])
        say, rows = self.heard_again(self.timeline(False, False), 'are Hanumaan kahaan ho')
        self.assertEqual((say, [(r['text'], r['why'], r.get('unsure')) for r in rows]), ('', [('are hanuman kahan ho', 'hard to hear', None)]))

    def test_nothing_heard_says_nothing_and_an_older_video_is_not_heard(self):
        self.save(language='hinglish', created='2027-01-02T10:00:00')
        say, rows = self.heard_again(self.timeline(False, False), 'आङ आङ')
        self.assertEqual((say, rows[0]['unsure']), ('', ['hanuman']))
        shutil.rmtree(self.d / 'opening')
        for more in ({'created': '2027-01-01T20:00:00'}, {'created': '2027-01-02T10:00:00', 'teaser_hear_twice': False}, {'created': '2027-01-02T10:00:00', 'language': 'english'}):
            self.save(**{'language': 'hinglish', **more})
            self.heard_again(self.timeline(False, False), 'x')
            self.assertEqual(self.asked, [])

    def test_what_sounds_odd(self):
        words = [{'w': w, 's': i, 'e': i + 0.4, 'p': 0.9} for i, w in enumerate('ram ram ram pul gir gaya bhai bhai'.split())]
        words[4]['e'] = 5.2
        self.assertEqual(hearagain.odd(words, range(8)), {0: '3 times in a row', 1: '3 times in a row', 2: '3 times in a row', 4: 'said for 1.2 s'})
        words[4]['fixed'] = True                                             # (put right already)
        self.assertEqual(hearagain.odd(words, range(3, 8)), {})
        same = lambda second: hearagain.agree(words, [3, 4, 5], [4], [{'w': w} for w in second.split()])
        self.assertTrue(same('pul gir gaya'))
        self.assertTrue(same('pul pul girr gaya'))
        self.assertFalse(same('pul toot gaya'))
        self.assertFalse(same('pul gir nahin gaya'))                         # (a "no" more is another line)

    def test_a_film_review_has_none(self):
        self.project.pop('stream')
        self.save()
        t = self.timeline()
        before = json.dumps(t)
        self.assertEqual(self.laid(t), [])
        self.assertEqual(json.dumps(t), before)
        self.assertEqual(tlm.with_cold_open(t)['tracks']['V3'], [])

    @unittest.skipUnless(shutil.which('ffmpeg'), 'no ffmpeg')
    def test_in_a_real_saved_video(self):
        import numpy as np
        from PIL import Image
        from editkaro import preview
        img = Image.new('RGBA', (320, 180), (0, 0, 0, 0))
        img.paste((255, 214, 10, 255), (100, 120, 220, 160))
        img.save(self.d / 'w.png')
        t = self.timeline()
        t.update(frames=700, duration=28.0)
        t['cold_open'].update(look={'style': 'bw', 'label': ''}, drawn=[{'part': 2, 'f0': 25, 'len_f': 50, 'png': str(self.d / 'w.png'), 'text': 'x', 'why': 'asked'}])
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=gray:s=320x180:r=25:d=28', '-f', 'lavfi', '-i', 'sine=f=100:r=48000:d=28', '-c:v', 'libx264',
                        '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(self.d / 'clean.mp4')], check=True)
        out = preview.make(self.d, t, self.d / 'clean.mp4', ['-c:v', 'libx264', '-preset', 'ultrafast'], quiet=True)

        def yellow(s):
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(s), '-i', str(out), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
            px = np.frombuffer(r.stdout, np.uint8).reshape(180, 320, 3)[130:150, 120:200].mean((0, 1))
            return bool(px[0] - px[2] > 120)
        self.assertEqual([yellow(s) for s in (1.5, 8.4, 9.5, 11.5, 13.5)], [False, False, True, False, False])      # (the third part plays from 8 to 12 s)


if __name__ == '__main__':
    unittest.main()
