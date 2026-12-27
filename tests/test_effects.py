"""1.1.3-1.1.5 tests: the owner's fifth to seventh look at his first full edit. A photo wall that covers the whole screen, hearts out of
his hands (an effect on V5, brought into Resolve as a run of see-through pictures), his voice turned down at the end
under a shock sound, a sound that starts with an effect. No speech model, no internet: small made-up pictures.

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

from editkaro import broll, effects, export, fit, polish, render  # noqa: E402
from tests.test_polish import FUSCRIPT, LUA_BOTH, LUA_FAKE_RESOLVE, FakeResolve, tl  # noqa: E402


class PhotoWall(unittest.TestCase):
    """The owner (2026-12-12): "multiple good actress faces coming on the screen until it's totally cover up the
    screen" instead of the ring around his face."""

    def test_the_boxes_cover_the_frame_from_the_outside_in(self):
        W, H = 3840, 2160
        bs = broll.ring_boxes(12, W, H, 'cover')
        self.assertEqual(len(bs), 12)
        self.assertEqual(sorted({b['cy'] for b in bs}), [0.25, 0.75])           # two rows of six portrait photos
        self.assertTrue(all(abs(b['w'] - 1 / 6) < 1e-3 and b['cover'] for b in bs))
        self.assertAlmostEqual(sum(b['w'] * b['h'] for b in bs), 1.0, places=3)   # the whole frame ...
        for i, a in enumerate(bs):                                              # ... and no two overlap
            for b in bs[i + 1:]:
                self.assertTrue(abs(a['cx'] - b['cx']) >= a['w'] - 1e-3 or abs(a['cy'] - b['cy']) >= a['h'] - 1e-3)

        def far(b):
            return np.hypot((b['cx'] - 0.5) * W / H, b['cy'] - 0.42)
        self.assertEqual([round(far(b), 3) for b in bs], sorted((round(far(b), 3) for b in bs), reverse=True))
        self.assertTrue(abs(bs[-1]['cx'] - 0.5) < 0.1 and bs[-1]['cy'] < 0.5)   # his face, covered last
        for n in (1, 5, 7, 11):                                                 # any number: edge to edge
            got = broll.ring_boxes(n, W, H, 'cover')
            self.assertEqual(len(got), n)
            self.assertAlmostEqual(sum(b['w'] * b['h'] for b in got), 1.0, places=3)
        self.assertEqual(broll.ring_boxes(12, W, H), broll.ring_boxes(12, W, H, 'edge'))   # the ring as before

    def test_the_last_step_hides_the_whole_picture(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            W, H = 642, 362                                                     # not a multiple: no pixel left open
            boxes = broll.ring_boxes(5, W, H, 'cover')
            media, v2 = {}, []
            for k in range(5):
                p = Path(d) / f'p{k}.jpg'
                Image.new('RGB', (300, 400), (40 * k, 200, 90)).save(p)
                media[f'a{k}'] = {'path': str(p), 'kind': 'still'}
                v2.append({'media': f'a{k}', 'src_in': 0.0, 'src_out': 0.2, 'rec_f': 10 + 5 * k, 'len_f': 5,
                           'layout': 'ring', 'ring': 'R1', 'ring_style': 'cover', 'box': boxes[k], 'plan': f'P{k}'})
            t = {'fps': '25/1', 'width': W, 'height': H, 'frames': 100, 'media': media, 'tracks': {'V2': v2},
                 'markers': []}
            got, n = fit.with_rings(t, Path(d) / 'rings')
            self.assertEqual(n, 1)
            alpha = [np.asarray(Image.open(got['media'][it['media']]['path']))[:, :, 3] for it in got['tracks']['V2']]
            self.assertTrue(all(a.min() < 255 for a in alpha[:-1]))             # open while they come ...
            self.assertEqual(int(alpha[-1].min()), 255)                         # ... closed by the last one
            self.assertTrue(alpha[0][H // 3, W // 2] == 0)                      # his face seen at first


class PolishJson(unittest.TestCase):
    def test_effects_voice_and_a_sound_with_its_effect_are_checked(self):
        said = 'But mainne chuna hai Bajrang Bali kuchh dikh raha hai top five aur'.split()
        words = [{'w': w, 's': 1.0 + k * 0.5, 'e': 1.4 + k * 0.5, 'p': 1.0} for k, w in enumerate(said)]
        lines = [{'n': 1, 'i0': 0, 'i1': 5}, {'n': 2, 'i0': 6, 'i1': len(said) - 1}]
        t = {'tracks': {'V1': [{'rec_in': 0.0, 'rec_range': [0.0, 20.0]}]}}
        plan = {'effects': [{'id': 'E01', 'kind': 'hearts', 'anchor': {'line': 'L1', 'say': 'mainne chuna'},
                             'where': [0.55, 0.76], 'dur': 1.8},
                            {'id': 'E02', 'kind': 'fireworks', 'anchor': {'line': 'L1', 'say': 'Bajrang'}, 'where': [2, 0.5]}],
                'voice': [{'id': 'V01', 'anchor': {'line': 'L2', 'say': 'top five'}, 'db': -12},
                          {'id': 'V02', 'anchor': {'line': 'L2', 'say': 'dikh'}, 'db': -50,
                           'until': {'say': 'raha hai'}}],
                'sfx': [{'id': 'S01', 'anchor': {'line': 'L1', 'say': 'mainne'}, 'mood': 'love', 'start': 'E01'},
                        {'id': 'S02', 'anchor': {'line': 'L1', 'say': 'mainne'}, 'mood': 'love', 'start': 'E09'}],
                'look_first': [{'anchor': {'line': 'L1', 'say': 'mainne'}, 'why': 'a double meaning'}, {'anchor': {'line': 'L9'}, 'why': 'x'}]}
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'transcript').mkdir()
            (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
            (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(lines))
            (pdir / 'timeline.json').write_text(json.dumps(t))
            (pdir / 'polish.json').write_text(json.dumps(plan))
            with mock.patch.object(polish, 'sound_catalog', return_value=[{'mood': 'love'}]), \
                    mock.patch.object(polish, 'music_tracks', return_value={}):
                got, problems, notes = polish.check(pdir, quiet=True)
        self.assertEqual(sorted(p.split(':')[0] for p in problems), ['E02', 'E02', 'S02', 'V02', 'look_first 2'])
        self.assertAlmostEqual(got['effects'][0]['at']['t'], 1.5)               # anchored on its words
        self.assertAlmostEqual(got['voice'][1]['until_t'], 1.0 + 9 * 0.5 + 0.4)   # "until": the end of those words


class Hearts(unittest.TestCase):
    """The owner (2026-12-12): "between my hands a heart coming, with a heartwarming sound effect ... 1 or 2 seconds"."""

    def test_they_come_out_of_the_hands_and_fade(self):
        W, H = 320, 180
        frames = [np.asarray(img)[:, :, 3] for _, img in effects.hearts_frames(W, H, 25, (0.5, 0.75), 1.6)]
        self.assertEqual(len(frames), 40)
        seen = [int((a > 128).sum()) for a in frames]
        self.assertGreater(max(seen), 0)
        self.assertLess(seen[0], max(seen) / 4)                                 # small between the hands at first
        self.assertEqual(seen[-1], 0)                                           # gone at the end
        ys, xs = np.where(frames[5] > 128)                                      # it starts at the hands
        self.assertLess(abs(xs.mean() - 0.5 * W), 0.08 * W)
        self.assertLess(abs(ys.mean() - 0.75 * H), 0.12 * H)
        ys2, _ = np.where(frames[30] > 128)                                     # and rises
        self.assertLess(ys2.mean(), ys.mean())

    def test_a_run_of_pictures_and_a_see_through_mov(self):
        with tempfile.TemporaryDirectory() as d:
            got = effects.render('hearts', Path(d) / 'E01', 128, 72, 25, (0.5, 0.7), 1.0)
            self.assertEqual((got['first'], got['last'], got['frames']), (1, 25, 25))
            self.assertTrue(Path(got['pattern'] % 25).exists())
            r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                'stream=pix_fmt,codec_name', '-of', 'csv=p=0', got['mov']], capture_output=True, text=True)
            self.assertIn('prores', r.stdout)
            self.assertIn('yuva', r.stdout)                                     # see-through in the .mov too
            with self.assertRaises(ValueError):
                effects.render('fireworks', Path(d) / 'E02', 128, 72, 25, (0.5, 0.5), 1.0)

    def test_a_moved_effect_is_another_file(self):
        """EK-020: a new file name when its pictures changed (Resolve keeps showing the ones of a name it knows)."""
        def quick(*a, **k):
            from PIL import Image
            return iter([(0, Image.new('RGBA', (8, 8)))])

        def ffmpeg(cmd, **k):
            Path(cmd[-1]).write_bytes(b'mov')
        with tempfile.TemporaryDirectory() as d, mock.patch.object(effects, 'hearts_frames', quick), \
                mock.patch.object(effects.subprocess, 'run', side_effect=ffmpeg):
            a = effects.render('hearts', Path(d) / 'E01', 128, 72, 25, (0.5, 0.7), 1.0)
            b = effects.render('hearts', Path(d) / 'E01', 128, 72, 25, (0.3, 0.7), 1.0)
            self.assertNotEqual(a['mov'], b['mov'])
            self.assertNotEqual(a['pattern'], b['pattern'])
            self.assertTrue(Path(a['mov']).is_file() and Path(a['pattern'] % 1).is_file())
            self.assertEqual(effects.render('hearts', Path(d) / 'E01', 128, 72, 25, (0.3, 0.7), 1.0)['mov'], b['mov'])
            self.assertEqual([p.name for p in Path(d).iterdir()], ['E01'])       # everything of it in its own folder

    def test_a_zoomed_piece_moves_the_spot(self):
        self.assertEqual(effects.on_screen((0.3, 0.6), None), (0.3, 0.6))
        x, y = effects.on_screen((0.55, 0.45), {'scale': 1.2, 'cx': 0.55, 'cy': 0.45})
        self.assertAlmostEqual(x, 0.5)                                          # the zoom's centre: the screen's middle
        self.assertAlmostEqual(y, 0.5)
        x, y = effects.on_screen((0.6, 0.8), {'scale': 1.1, 'cx': 0.5, 'cy': 0.5})
        self.assertAlmostEqual(x, 0.61)
        self.assertAlmostEqual(y, 0.83)

    def effect_timeline(self, d):
        t = tl(2)
        pat = Path(d) / 'E01' / 'f_%04d.png'
        t['media']['fx-E01'] = {'path': str(Path(d) / 'E01.mov'), 'kind': 'video', 'polish': True, 'fps': '25/1',
                                'duration': 1.0, 'width': 640, 'height': 360, 'edit_copy': None,
                                'frames_pattern': str(pat), 'frames_first': 1, 'frames_last': 25}
        t['tracks']['V5'] = [{'media': 'fx-E01', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 30, 'len_f': 25,
                              'kind': 'effect', 'id': 'E01', 'label': 'E01 hearts'}]
        return t

    def test_resolve_gets_it_on_its_own_track(self):
        from editkaro import resolve_build
        with tempfile.TemporaryDirectory() as d:
            t = self.effect_timeline(d)
            with mock.patch.object(export, 'has_sound', return_value=True):
                plan = export.resolve_plan(t, 'My video (EditKaro)', False)
            fx = [c for c in plan['clips'] if c['track_kind'] == 'video' and c['track'] == 5]
            self.assertEqual(len(fx), 1)
            self.assertEqual((fx[0]['record'], fx[0]['start'], fx[0]['end']), (30, 0, 24))
            self.assertEqual(fx[0]['sequence']['first'], 1)
            self.assertEqual(fx[0]['sequence']['last'], 25)
            self.assertTrue(fx[0]['sequence']['path'].endswith('f_%04d.png'))
            self.assertEqual(plan['video_tracks'], 5)
            self.assertEqual(plan['video_names'][4], 'Effects')
            fake = FakeResolve()
            self.assertTrue(resolve_build.build(fake, plan))
            runs = [p for p in fake.imported if isinstance(p, dict)]
            self.assertEqual(runs, [{'FilePath': fx[0]['sequence']['path'], 'StartIndex': 1, 'EndIndex': 25}])
            self.assertIn((5, 30), [(a['trackIndex'], a['recordFrame']) for a in fake.appended])
            xml = export.fcp7_xml(t, 'x', False)                                 # timeline.xml: the .mov on a 3rd lane
            self.assertIn('E01.mov', xml)

    def test_the_lua_button_brings_in_the_run_of_pictures(self):
        if not FUSCRIPT:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        with tempfile.TemporaryDirectory() as d:
            t = self.effect_timeline(d)
            with mock.patch.object(export, 'has_sound', return_value=True):
                plan = export.resolve_plan(t, 'My video (EditKaro)', False)
            d = Path(d)
            (d / 'edit.setting').write_text(export.to_lua(plan) + '\n', encoding='utf-8')
            with mock.patch('editkaro.common.CACHE', d):
                (d / 'EditKaro.lua').write_text(export.lua_script(), encoding='utf-8')
            (d / 'harness.lua').write_text(LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true').replace('{PLAN}', str(d / 'edit.setting'))
                                           .replace('{SCRIPT}', str(d / 'EditKaro.lua')).replace('{RUNS}', '1')
                                           .replace('{FORMATS}', LUA_BOTH))
            r = subprocess.run([FUSCRIPT, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
        lines = [ln.split('\t') for ln in r.stdout.splitlines() if '\t' in ln]
        seq = next((ln for ln in lines if ln[0] == 'SEQUENCES'), None)
        self.assertIsNotNone(seq, r.stdout + r.stderr)
        self.assertIn('f_%04d.png|1|25', seq[1])
        self.assertIn(['RESULT', 'true'], lines)
        self.assertIn(('5', '30'), [(ln[1], ln[2]) for ln in lines if ln[0] == 'APPEND'])


class VoiceDown(unittest.TestCase):
    """The owner (2026-12-12): "at the end, you can lower my voice and add a shocking soundtrack"."""

    def test_the_piece_is_split_and_its_volume_lowered(self):
        t = tl(2)                                                               # two pieces of 100 frames
        t['tracks']['V1'][1]['gain_db'] = 2.0                                   # (evened out before: kept)
        t['voice_levels'] = [{'f0': 150, 'f1': 200, 'db': -12.0, 'id': 'V01'}]
        pieces = export.v1_pieces(t)
        self.assertEqual([(p['rec_f'], p['len_f']) for p in pieces], [(0, 100), (100, 50), (150, 50)])
        self.assertEqual([p.get('gain_db') for p in pieces], [None, 2.0, -10.0])
        self.assertAlmostEqual(pieces[2]['src_in'], pieces[1]['src_in'] + 2.0)  # the same take, no jump
        self.assertEqual(pieces[1].get('zoom'), pieces[2].get('zoom'))          # and the same zoom on both halves
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(t, 'x', False)
        self.assertEqual([c.get('volume') for c in plan['clips'] if c['track'] == 1 and c['track_kind'] == 'video'],
                         [None, 2.0, -10.0])

    def test_the_edits_sound_follows(self):
        x = np.ones((render.SR * 4, 2), np.float32)                             # a 4 s piece at 25 fps
        it = {'rec_f': 100, 'len_f': 100}
        got = render.with_levels(x, it, [{'f0': 150, 'f1': 400, 'db': -20.0}], Fraction(25))
        self.assertAlmostEqual(float(got[render.SR // 2, 0]), 1.0)              # before: as it was
        self.assertAlmostEqual(float(got[int(render.SR * 3.5), 0]), 0.1, places=3)   # after: 20 dB lower
        ramp = got[int(render.SR * 1.95):int(render.SR * 2.0), 0]
        self.assertTrue(np.all(np.diff(ramp) <= 1e-6) and ramp[0] > ramp[-1])  # gets there smoothly
        self.assertIs(render.with_levels(x, it, None, Fraction(25)), x)

    def test_a_sound_starts_with_its_effect_and_isnt_ducked_under_a_lowered_voice(self):
        cat = [{'path': '/s/aww.wav', 'mood': 'love', 'length': 2.0, 'peak': 1.2, 'norm_db': 0.0},
               {'path': '/s/fahh.wav', 'mood': 'meme-shock', 'length': 2.0, 'peak': 0.4, 'norm_db': 0.0}]
        got = polish.place_sfx([(10.0, 'love', 'hearts', 'S1', None, 'start'), (20.0, 'meme-shock', 'end', 'S2')], cat)
        self.assertEqual(got[0]['start'], 10.0)                                 # with the hearts, not 1.35 s before
        self.assertAlmostEqual(got[1]['start'], 20.0 - polish.SFX_ONSET_LEAD)   # the usual (1.3.0): on its word


class Times(unittest.TestCase):
    def test_a_time_just_under_a_minute_is_never_written_60_seconds(self):
        from editkaro.common import fmt_ts
        self.assertEqual(fmt_ts(119.97), '2:00.0')
        self.assertEqual(fmt_ts(59.96), '1:00.0')
        self.assertEqual(fmt_ts(3599.98), '1:00:00.0')
        self.assertEqual(fmt_ts(75.04), '1:15.0')



class JudgeTrimElsewhere(unittest.TestCase):
    """The owner's fifth look: the judge chose another moment of the trailer than the search had found; the clip must
    stay inside that moment, not take the search's shot as its room and run into other people's shots."""
    C = {'shot': [155.489, 161.078], 'in': 157.6, 'out': 158.9}

    def test_a_trim_outside_the_found_shot_is_its_own_shot(self):
        self.assertEqual(broll.trim_shot(self.C, 133.42, 134.68), (133.42, 134.68))
        self.assertAlmostEqual(broll.piece_room(self.C, 133.42, 134.68), 1.26)
        self.assertAlmostEqual(broll.piece_start(self.C, 133.42, 134.68, 1.2), 133.45)

    def test_a_trim_inside_the_found_shot_keeps_the_whole_shot(self):
        self.assertEqual(broll.trim_shot(self.C, 157.0, 158.0), (155.489, 161.078))
        self.assertAlmostEqual(broll.piece_room(self.C, 157.0, 158.0), 161.078 - 155.489)


    def test_no_face_glimpse_stretch_past_a_clips_shot(self):
        def w(i, t0, t1, room):
            return {'id': i, 'priority': 1, 't0': t0, 't1': t1, 'min': 1.0, 'max': t1 - t0 + 0.2, 'cand_len': room,
                    'least': 1.0}
        gaps = np.array([])
        # the first can't run on (its shot is 1.3 s): the next, with room to spare, starts sooner
        got = {i: (a, b) for i, a, b in broll.lay_out([w('A', 10.0, 11.3, 1.3), w('B', 11.9, 14.5, 3.25)], [], [], gaps, 60)[0]}
        self.assertEqual(got['A'], (10.0, 11.3))
        self.assertEqual(got['B'], (11.3, 14.5))
        # neither can: the short glimpse of the face stays, rather than other footage
        got = {i: (a, b) for i, a, b in broll.lay_out([w('A', 10.0, 11.3, 1.3), w('B', 11.9, 14.5, 2.6)], [], [], gaps, 60)[0]}
        self.assertEqual(got['A'], (10.0, 11.3))
        self.assertEqual(got['B'], (11.9, 14.5))


    def test_a_start_moved_back_onto_a_jump_cut_stays_inside_its_piece(self):
        w = {'id': 'A', 'priority': 1, 't0': 10.14, 't1': 11.44, 'min': 1.2, 'max': 1.4, 'cand_len': 1.26, 'least': 1.0}
        (i, a, b), = broll.lay_out([w], [], [10.0], np.array([]), 60)[0]
        self.assertEqual(a, 10.0)
        self.assertLessEqual(b - a, 1.26 + 1e-6)



class SixthLook(unittest.TestCase):
    """The owner's sixth look at his first full edit (2026-12-12): a line of love with hearts and pink, a hand on the
    heart with a beating heart, the hook as it was (its fumble, its ring), a meme song at the end with a still."""

    def test_the_new_effects_draw(self):
        for kind in ('love', 'heartbeat'):
            self.assertIn(kind, effects.KINDS)
            with tempfile.TemporaryDirectory() as d:
                got = effects.render(kind, Path(d) / 'E', 320, 180, 25, (0.5, 0.8), 1.0, mov=False)
                self.assertEqual(got['frames'], 25)
                from PIL import Image
                mid = np.array(Image.open(got['pattern'] % 10))
                self.assertGreater(int(mid[..., 3].max()), 0)                       # something drawn
                self.assertEqual(int(np.array(Image.open(got['pattern'] % 25))[..., 3].max()) < 60, True)

    def test_love_turns_the_edges_pink_not_the_face(self):
        frames = dict(effects.love_frames(320, 180, 25, (0.5, 0.9), 1.6))
        a = np.array(frames[10])[..., 3]
        self.assertGreater(int(a[2, 2]), 40)                                    # a corner: pink
        self.assertEqual(int(a[60, 160]), 0)                                    # his face, in the middle: clear

    def test_a_song_at_the_end_starts_on_its_word_and_plays_whole(self):
        cat = [{'path': '/s/ending-song.wav', 'mood': 'meme-ending', 'length': 6.8, 'peak': 3.0, 'norm_db': 0.0}]
        got = polish.place_sfx([(20.0, 'meme-ending', 'end', 'S10', None, 'start', True)], cat)
        self.assertEqual(got[0]['start'], 20.0)
        self.assertAlmostEqual(got[0]['length'], 6.8)
        got = polish.place_sfx([(20.0, 'meme-ending', 'end', 'S10', None, None, False)], cat)
        self.assertEqual(got[0]['length'], polish.SFX_MAX_S)                    # the usual: at most 2.5 s

    def test_the_last_frame_held_goes_after_the_end_and_before_the_outro(self):
        t = tl(2)
        t['media']['hold'] = {'path': '/x/hold.mp4', 'kind': 'hold', 'polish': True, 'fps': '25/1', 'duration': 2.0}
        t['hold'] = {'media': 'hold', 'src_in': 0.0, 'src_out': 2.0, 'len_f': 50}
        t['media']['outro'] = {'path': '/x/outro.mp4', 'kind': 'outro', 'polish': True, 'fps': '25/1', 'duration': 4.0}
        t['outro'] = {'media': 'outro', 'src_in': 0.0, 'src_out': 4.0, 'len_f': 100}
        pieces = export.v1_pieces(t)
        self.assertEqual([(p['rec_f'], p['len_f'], bool(p.get('hold')), bool(p.get('outro'))) for p in pieces[-2:]],
                         [(200, 50, True, False), (250, 100, False, True)])
        self.assertEqual(export.total_frames(t), 350)
        self.assertFalse(export.has_sound(t['media']['hold']))                  # silent: the sound at the end plays on
        self.assertFalse(export.needs_copy(t['media']['hold']))

    def test_hold_end_is_checked(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            pdir.mkdir()
            from editkaro.common import save_json
            save_json(pdir / 'timeline.json', tl(2))
            save_json(pdir / 'polish.json', {'version': 1, 'sfx': [], 'hold_end': {'until': 'S9'}})
            with mock.patch.object(polish, 'sound_catalog', return_value=[]), \
                    mock.patch.object(polish, 'music_tracks', return_value=[]):
                _, problems, _ = polish.check(pdir, quiet=True)
            self.assertTrue(any('hold_end' in x for x in problems), problems)

    def test_the_cold_open_plays_its_tail_and_keeps_its_own_ring(self):
        from editkaro import timeline as tlm
        t = tl(3)                                                               # pieces at 0, 100, 200 (4 s each)
        t['cold_open'] = {'f0': 100, 'f1': 200, 'len_f': 100, 't0': 4.0, 't1': 8.0,
                          'tail': [{'media': 'm1', 'src_in': 19.0, 'src_out': 20.0, 'len_f': 25}]}   # goes straight on
        t['media']['a1'] = {'path': '/x/p.png', 'kind': 'still', 'fps': None, 'duration': None}
        edge, cover = broll.ring_boxes(1, 640, 360, 'edge')[0], broll.ring_boxes(1, 640, 360, 'cover')[0]
        t['tracks']['V2'] = [{'media': 'a1', 'src_in': 0.0, 'src_out': 4.0, 'rec_f': 150, 'len_f': 100, 'plan': 'P1',
                              'layout': 'ring', 'ring': 'R1', 'ring_style': 'cover', 'box': cover, 'box_cold_open': edge}]
        t['voice_levels'] = [{'f0': 250, 'f1': 300, 'db': -12.0, 'id': 'V01'}]
        self.assertEqual(tlm.front_frames(t), 125)
        out = tlm.with_cold_open(t)
        v1 = out['tracks']['V1']
        self.assertEqual((v1[0]['rec_f'], v1[0]['len_f'], v1[0]['src_out']), (0, 125, 20.0))   # one clip, longer
        self.assertEqual(v1[1]['rec_f'], 125)                                   # the video's start comes after the tail
        self.assertEqual(out['tracks']['A1'][0]['len_f'], 125)
        self.assertTrue(out['tracks']['A1'][0]['fade_out'])
        front, rest = out['tracks']['V2']
        self.assertEqual(front['box'], edge)                                    # the hook: the ring around the face
        self.assertEqual((front['rec_f'], front['len_f']), (50, 75))            # and it stays on over the tail
        self.assertEqual(rest['box'], cover)                                    # later: the wall
        self.assertNotIn('box_cold_open', rest)
        self.assertEqual(rest['rec_f'], 275)
        self.assertEqual(out['voice_levels'][0]['f0'], 375)                     # the voice turned down: moved too
        self.assertEqual(out['frames'], 425)

    def test_a_graphic_marked_hook_false_stays_out_of_the_cold_open(self):
        from editkaro import graphics, timeline as tlm
        t = tl(3)
        t['cold_open'] = {'f0': 100, 'f1': 200, 'len_f': 100, 't0': 4.0, 't1': 8.0}
        t['tracks']['V6'] = [{'media': 'g1', 'src_in': 0.0, 'src_out': 3.4, 'rec_f': 80, 'len_f': 85, 'id': 'G04',
                              'kind': 'graphic', 'hook': False},                   # a pick's badge running into the hook
                             {'media': 'g2', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 150, 'len_f': 50, 'id': 'G05',
                              'kind': 'graphic'}]
        t['tracks']['A3'] = [{'media': 's1', 'src_in': 0.0, 'src_out': 0.5, 'rec_f': 120, 'len_f': 12, 'id': 'G04-s1',
                              'hook': False}]
        out = tlm.with_cold_open(t)
        self.assertEqual([x['id'] for x in out['tracks']['V6']], ['G05', 'G04', 'G05'])   # G04 only later, as it was
        self.assertEqual(out['tracks']['V6'][1]['rec_f'], 180)
        self.assertEqual(len(out['tracks']['A3']), 1)                                # its sound too
        plan = {'graphics': [{'id': 'G04', 'kind': 'rank', 'words': {'number': '#4', 'name': 'Sita'}, 'hook': 'no'}]}
        self.assertTrue(any('"hook" must be true or false' in p for p in graphics.check(plan)[0]))

    def test_a_tail_elsewhere_in_the_recording_is_its_own_clip(self):
        from editkaro import timeline as tlm
        t = tl(3)
        t['cold_open'] = {'f0': 100, 'f1': 200, 'len_f': 100, 't0': 4.0, 't1': 8.0,
                          'tail': [{'media': 'm1', 'src_in': 40.0, 'src_out': 41.0, 'len_f': 25}]}
        out = tlm.with_cold_open(t)
        a1 = out['tracks']['A1']
        self.assertEqual([(x['rec_f'], x['len_f']) for x in a1[:2]], [(0, 100), (100, 25)])
        self.assertFalse(a1[0]['fade_out'])
        self.assertTrue(a1[1]['fade_out'] and a1[1]['cold_open_tail'])


class SeventhLook(unittest.TestCase):
    """The owner's seventh look at his first full edit (2026-12-12): the end music "not audible"; the background behind him
    blurred, only in the clips where he talks, his edges sharp, the voice as it was."""

    def test_a_song_played_whole_is_about_as_loud_as_the_voice(self):
        from tests.test_polish import tone
        with tempfile.TemporaryDirectory() as d:
            wav = tone(Path(d) / 'quiet.wav', 3.0, amp=0.03)                    # a quiet song (about -34 LUFS)
            cat = [{'path': str(wav), 'mood': 'meme-ending', 'length': 3.0, 'peak': 0.1, 'norm_db': 30.5,
                    'max_m': polish.max_momentary(wav, 0.0, 2.5)}]
            song = polish.place_sfx([(5.0, 'meme-ending', 'end', 'S10', None, 'start', True)], cat)[0]
            sfx = polish.place_sfx([(5.0, 'meme-ending', 'end', 'S10', None, 'start', False)], cat)[0]
            self.assertTrue(song['whole'])
            self.assertGreater(song['gain_db'], sfx['gain_db'] + 3)             # louder than an effect would be
            out = polish.write_sfx(song, Path(d) / 'S10.wav')
            lufs = polish.integrated(out)
            self.assertAlmostEqual(lufs, polish.VOICE_LUFS + polish.SONG_REL, delta=1.5)
            import soundfile as sf
            x, _ = sf.read(str(out))
            self.assertLessEqual(20 * np.log10(np.abs(x).max()), polish.SONG_PEAK_DB + 0.3)   # its peaks held

    def test_the_outline_keeps_you_and_cuts_the_wall_touching_you(self):
        from editkaro import bgblur
        rng = np.random.default_rng(1)
        H, W = 270, 480
        wall = rng.integers(40, 220, (H, W, 3)).astype(np.uint8)
        frame = wall.copy()
        frame[120:, 180:300] = (200, 30, 40)                                    # you: a red shirt from the bottom edge
        alpha = np.zeros((H, W), np.float32)
        alpha[120:, 180:300] = 1.0
        alpha[100:160, 150:180] = 0.55                                          # the model is not sure: the wall beside you
        frame[200:240, 220:260] = wall[200:240, 220:260]                        # EK-022: you, exactly the colour of the wall there
        plate = {'ref': bgblur.plate_small(wall), 'ok': np.ones((H // 2, W // 2), bool)}
        a = bgblur.shape(alpha, frame, plate)
        self.assertGreater(a[180, 240], 0.99)                                   # you: kept
        self.assertGreater(a[205:235, 225:255].min(), 0.99)                     # ... whatever your colour, where the model is sure
        self.assertGreater(a[150, 181], 0.5)                                    # your edge: kept (grown, not cut)
        self.assertLess(a[130, 160], 0.1)                                       # the ornament: cut away
        self.assertGreater(bgblur.shape(alpha)[130, 160], 0.9)                  # (without the plate it stayed)
        self.assertTrue(bgblur.has_person(alpha))
        unknown = {'ref': bgblur.plate_small(wall), 'ok': np.zeros((H // 2, W // 2), bool)}
        self.assertGreater(bgblur.shape(alpha, frame, unknown)[130, 160], 0.9)  # a wall never seen: nothing cut

    def test_faces_on_a_laptop_screen_are_no_one_in_front_of_the_camera(self):
        from editkaro import bgblur
        a = np.zeros((270, 480), np.float32)
        a[40:90, 60:100] = 1.0                                                  # small faces in the middle
        a[40:90, 300:340] = 1.0
        self.assertFalse(bgblur.has_person(a))

    def test_only_the_talking_clips_are_blurred(self):
        from editkaro import bgblur
        t = tl(3)                                                               # 10-14, 15-19, 20-24 s of /x/raw.mp4
        t['media']['b1'] = {'path': '/x/trailer.mp4', 'kind': 'asset', 'fps': '25/1', 'duration': 30.0}
        t['media']['o'] = {'path': '/x/outro.mp4', 'kind': 'outro', 'polish': True, 'fps': '25/1', 'duration': 4.0}
        t['tracks']['V2'] = [{'media': 'b1', 'src_in': 1.0, 'src_out': 3.0, 'rec_f': 10, 'len_f': 50}]
        t['tracks']['V1'].append({'media': 'o', 'src_in': 0.0, 'src_out': 4.0, 'rec_f': 300, 'len_f': 100})
        t['cold_open'] = {'f0': 0, 'f1': 100, 'tail': [{'media': 'm1', 'src_in': 60.0, 'src_out': 61.0, 'len_f': 25}]}
        spans = bgblur.talking_spans(t)
        self.assertEqual(list(spans), ['/x/raw.mp4'])                           # no B-roll, no outro file
        h = int(bgblur.HANDLE_S * 25)
        self.assertEqual(spans['/x/raw.mp4'], [[250 - h, 600 + h], [1500 - h, round((61.0 + bgblur.HANDLE_S) * 25)]])
        # (each clip with a little room; clips this close are one stretch; the cold open's tail too)

    def test_the_picture_comes_from_the_blurred_copy_and_the_voice_stays(self):
        from editkaro import bgblur
        from editkaro.common import save_json
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            (pdir / 'blur').mkdir(parents=True)
            copy = Path(d) / 'raw.blur.mov'
            copy.write_bytes(b'x')
            t = tl(2)                                                           # 10-14 s and 15-19 s
            save_json(pdir / 'project.json', {'background_blur': True})
            save_json(bgblur.state_file(pdir), {'on': True, 'files': {'/x/raw.mp4': {
                'copy': str(copy), 'map': [[9.5, 14.5, 0.0], [14.5, 19.5, 5.0]]}}})
            self.assertEqual(bgblur.attach(pdir, t), 1)
            pic = export.picture_for(t, t['tracks']['V1'][1], False)
            self.assertEqual((pic[0], pic[1], pic[2]), (str(copy), 5.5, 9.5))
            self.assertEqual(export.media_for(t, t['tracks']['V1'][1], False)[1], 15.0)   # the sound: as it was
            voices = {'m1': str(Path(d) / 'voice-part-01.wav')}
            plan = export.resolve_plan(t, 'x', False, voices)
            v1 = [c for c in plan['clips'] if c['track_kind'] == 'video' and c['track'] == 1]
            a1 = [c for c in plan['clips'] if c.get('voice')]
            self.assertTrue(all(Path(c['path']).name == 'raw.blur.mov' for c in v1))
            self.assertEqual(v1[1]['start'], int(round(5.5 * 25)))
            self.assertEqual(a1[1]['start'], 15 * 25)                           # the cleaned voice from its own second
            self.assertEqual(v1[1]['link'], a1[1]['link'])                      # linked, as before
            otio_tl = export.otio_timeline(t, 'x', False, voices=voices)
            v, a = otio_tl.tracks[0], otio_tl.tracks[1]
            self.assertIn('raw.blur.mov', v[0].media_reference.target_url)
            self.assertIn('voice-part-01.wav', a[0].media_reference.target_url)
            xml = export.fcp7_xml(t, 'x', False)                                # no cleaned voice: the recording's sound
            self.assertIn('raw.blur.mov', xml)
            self.assertIn('raw.mp4', xml)
            save_json(pdir / 'project.json', {'background_blur': False})        # --off: the original picture
            self.assertEqual(bgblur.attach(pdir, t), 0)
            self.assertEqual(export.picture_for(t, t['tracks']['V1'][1], False)[0], '/x/raw.mp4')

    def test_a_clip_outside_the_blurred_copy_shows_the_original(self):
        from editkaro import bgblur
        t = tl(2)
        t['media']['m1'].update(blur_copy=__file__, blur_copy_map=[[9.5, 14.5, 0.0]])   # the second clip came back later
        self.assertEqual(export.picture_for(t, t['tracks']['V1'][1], False)[0], '/x/raw.mp4')
        self.assertEqual(export.picture_for(t, t['tracks']['V1'][0], False)[0], __file__)
        self.assertEqual(bgblur.missing(t), 1)

    def test_the_graphics_card_when_it_can_else_the_processor(self):
        """His yes: "install the graphics card add-on to speed it up". The model on DirectML when the add-on has it;
        without it (or when the card fails) the processor; settings "background_blur_gpu": false is the way back."""
        import types
        from editkaro import bgblur
        made = []

        def fake_ort(providers, fail=False):
            class Sess:
                def __init__(self, model, *a, providers=None):
                    if fail and 'DmlExecutionProvider' in providers:
                        raise RuntimeError('no card')
                    made.append(providers)
            so = types.SimpleNamespace()
            return types.SimpleNamespace(get_available_providers=lambda: providers, InferenceSession=Sess,
                                         SessionOptions=lambda: so, ExecutionMode=types.SimpleNamespace(ORT_SEQUENTIAL=1))

        with mock.patch.object(bgblur, 'model_file', return_value=Path('m.onnx')):
            with mock.patch.dict(sys.modules, {'onnxruntime': fake_ort(['DmlExecutionProvider', 'CPUExecutionProvider'])}):
                self.assertTrue(bgblur.session(gpu=True).on_gpu)
                self.assertEqual(made[-1][0], 'DmlExecutionProvider')
                self.assertFalse(bgblur.session(gpu=False).on_gpu)                  # (the way back)
                self.assertEqual(made[-1], ['CPUExecutionProvider'])
            with mock.patch.dict(sys.modules, {'onnxruntime': fake_ort(['CPUExecutionProvider'])}):
                self.assertFalse(bgblur.session(gpu=True).on_gpu)                   # no add-on: the processor
            with mock.patch.dict(sys.modules, {'onnxruntime': fake_ort(['DmlExecutionProvider', 'CPUExecutionProvider'], True)}), \
                    mock.patch('builtins.print'):
                self.assertFalse(bgblur.session(gpu=True).on_gpu)                   # the card fails: the processor
        with mock.patch.object(bgblur.os, 'name', 'nt'):
            self.assertTrue(bgblur.gpu_wanted({}))
            self.assertFalse(bgblur.gpu_wanted({'background_blur_gpu': False}))
        with mock.patch.object(bgblur.os, 'name', 'posix'):
            self.assertFalse(bgblur.gpu_wanted({}))

    def test_the_add_on_failing_to_install_leaves_the_processor(self):
        from editkaro import bgblur
        with tempfile.TemporaryDirectory() as d:
            saved = list(sys.path)
            mods = {k: v for k, v in sys.modules.items() if k != 'onnxruntime'}
            with mock.patch.object(bgblur, 'GPU_DIR', Path(d) / 'ort-directml'), \
                    mock.patch.dict(sys.modules, mods, clear=True), \
                    mock.patch.object(bgblur.subprocess, 'run',
                                      return_value=subprocess.CompletedProcess([], 1, '', 'ERROR: no internet')), \
                    mock.patch('builtins.print'):
                self.assertFalse(bgblur.gpu_ready())
            self.assertEqual(sys.path, saved)                                       # nothing put on the import path
            self.assertFalse((Path(d) / 'ort-directml').exists())
            self.assertFalse((Path(d) / 'ort-directml.part').exists())

    def test_a_stopped_run_goes_on_where_it_stopped(self):
        """The stretches made are kept when made the same way; made another way (a new strength, another voice
        file), they are made again."""
        from editkaro import bgblur
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            want = bgblur.sig(0.5)
            for name in ('p0-100.mov', 'p200-300.mov'):
                (work / name).write_bytes(b'x')
            self.assertEqual(bgblur.made_before(work, want, 'voice.wav')['skipped'], [])     # no record: made another way
            self.assertEqual(list(work.glob('p*.mov')), [])
            (work / 'p0-100.mov').write_bytes(b'x')
            js = json.loads((work / 'made-with.json').read_text(encoding='utf-8'))
            js['skipped'] = [[400, 500, 'no one in front of the camera']]
            (work / 'made-with.json').write_text(json.dumps(js), encoding='utf-8')
            self.assertEqual(bgblur.made_before(work, want, 'voice.wav')['skipped'], [[400, 500, 'no one in front of the camera']])
            self.assertTrue((work / 'p0-100.mov').exists())                       # kept
            self.assertEqual(bgblur.made_before(work, bgblur.sig(0.8), 'voice.wav')['skipped'], [])
            self.assertFalse((work / 'p0-100.mov').exists())                      # another strength: made again


class SecondStable(unittest.TestCase):
    """1.2.0, what the first full edit taught: a busy room blurred by default, face first, and the blur in a saved
    video and the storyboard too."""

    def test_a_busy_room_is_blurred_by_default_a_plain_one_not(self):
        """The owner: "If the background is not purely plain, then we should apply the blur filter by default, and
        only when the user asks not to add the blur filter, we don't. (EK-022: since then he is asked; this is settings
        "background_blur": "auto", the way back, just as it was.)"""
        import cv2
        from editkaro import bgblur
        H, W = 540, 960
        rng = np.random.default_rng(0)
        alpha = np.zeros((H, W), np.float32)
        cv2.ellipse(alpha, (480, 540), (210, 350), 0, 180, 360, 1, -1)              # you, from the bottom edge
        wall = np.full((H, W, 3), 190.0) + rng.normal(0, 6, (H, W, 3))               # a plain wall with phone grain
        busy = wall.copy()
        for k in range(8):                                                           # posters, shelves, things
            x = 20 + k * 110
            cv2.rectangle(busy, (x, 40), (x + 70, 200), (int(rng.integers(20, 240)),) * 3, -1)
        plain_d = bgblur.detail(wall.clip(0, 255).astype(np.uint8), alpha)
        busy_d = bgblur.detail(busy.clip(0, 255).astype(np.uint8), alpha)
        self.assertLess(plain_d, bgblur.ROOM_BUSY)
        self.assertGreater(busy_d, bgblur.ROOM_BUSY)
        with tempfile.TemporaryDirectory() as d:
            pdir, auto = Path(d), {'background_blur': 'auto'}
            self.assertIsNone(bgblur.wanted(pdir, auto))                                # not measured yet
            (pdir / 'blur').mkdir()
            bgblur.save_json(bgblur.state_file(pdir), {'room': {'detail': busy_d, 'busy': True}})
            self.assertTrue(bgblur.wanted(pdir, auto))                                  # busy: on by default
            self.assertFalse(bgblur.wanted(pdir, {'background_blur': 'off'}))         # the way back
            bgblur.save_json(bgblur.state_file(pdir), {'room': {'detail': plain_d, 'busy': False}})
            self.assertFalse(bgblur.wanted(pdir, auto))
            self.assertTrue(bgblur.wanted(pdir, {'background_blur': 'always'}))
            bgblur.save_json(bgblur.state_file(pdir), {'room': {'detail': busy_d, 'busy': True}})
            bgblur.turn_off(pdir)                                                     # "don't blur this one"
            self.assertFalse(bgblur.wanted(pdir, {'background_blur': 'always'}))

    def test_export_says_when_the_blur_is_wanted_but_not_made(self):
        from editkaro import bgblur
        t = tl()
        with tempfile.TemporaryDirectory() as d:
            pdir, auto = Path(d), {'background_blur': 'auto'}
            (pdir / 'blur').mkdir()
            with mock.patch.object(bgblur, 'gpu_wanted', return_value=True):
                self.assertIn('--check', bgblur.export_note(pdir, t, 0, auto))           # not measured: measure it
                bgblur.save_json(bgblur.state_file(pdir), {'room': {'detail': 0.04, 'busy': True}})
                note = bgblur.export_note(pdir, t, 0, auto)
                self.assertIn('blurred by default', note)
                self.assertIn('minutes', note)
                self.assertEqual(bgblur.export_note(pdir, t, 1, auto), '')               # made: nothing to say
                self.assertEqual(bgblur.export_note(pdir, t, 0, {'background_blur': 'off'}), '')

    def test_a_saved_video_reads_the_blurred_copy(self):
        """The owner: "if we don't open the edits in DaVinci Resolve, will the edits still be that way?" A saved
        video now shows the blur too: each chunk of pieces inside one stretch of the copy, read from it."""
        from editkaro import bgblur, render
        t = tl()                                                                     # pieces at 10, 15, 20, 25 s
        m = t['media']['m1']
        m['blur_copy'] = '/x/raw.blur.mov'
        m['blur_copy_map'] = [[9.5, 14.5, 0.0], [14.5, 24.5, 5.0]]                    # the last piece: not in it
        self.assertEqual(bgblur.source_of(m, 12.0), ('/x/raw.blur.mov', 2.5))
        self.assertEqual(bgblur.source_of(m, 16.0, 19.0), ('/x/raw.blur.mov', 6.5))
        self.assertEqual(bgblur.source_of(m, 26.0, 28.0), ('/x/raw.mp4', 26.0))      # outside: the recording
        with mock.patch.object(render, 'CHUNK_S', 100.0):
            ch = render.chunks(t['tracks']['V1'], t)
        self.assertEqual([[it['src_in'] for it in c] for c in ch], [[10.0], [15.0, 20.0], [25.0]])

    @unittest.skipUnless(__import__('shutil').which('ffmpeg'), 'needs ffmpeg')
    def test_the_copy_is_read_at_the_right_frame(self):
        from editkaro.render import video_chunk
        with tempfile.TemporaryDirectory() as d:
            src, copy, out = Path(d) / 'raw.mp4', Path(d) / 'copy.mov', Path(d) / 'chunk.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=60:d=6', '-c:v', 'libx264',
                            '-g', '30', '-pix_fmt', 'yuv420p', str(src)], check=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-ss', '1.0', '-i', str(src), '-vf', 'fps=60,setpts=N/60/TB,negate',
                            '-frames:v', '240', '-c:v', 'libx264', '-qp', '0', '-pix_fmt', 'yuv420p', str(copy)],
                           check=True)                                      # the recording's 1-5 s, "blurred" (negated)

            def frames(path, first, n, neg=False):
                vf = f"select='between(n,{first},{first + n - 1})'" + (',negate' if neg else '')
                r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', vf, '-fps_mode', 'passthrough',
                                    '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True)
                return np.frombuffer(r.stdout, np.uint8).reshape(-1, 90, 160).astype(float)
            video_chunk(str(copy), [{'src_in': 2.0, 'src_out': 2.5, 'len_f': 30}], [False], Fraction(60), 160, 90, 1.08,
                        ['-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0'], out, shift=-1.0)
            got = frames(out, 0, 30)
            right = np.abs(got - frames(src, 120, 30, neg=True)).mean()
            self.assertLess(right, np.abs(got - frames(src, 121, 30, neg=True)).mean())   # the same frame, not one late
            self.assertLess(right, np.abs(got - frames(src, 120, 30)).mean())            # from the copy

    def test_face_first(self):
        """The owner: "My talking-head footage should remain the primary visual ... B-roll is supposed to support my
        narration, not completely replace my presence." His accepted edit: 40 % clips, 57 % in its busiest minute,
        8 s the longest run. A NOTE where an edit goes past that; nothing is changed."""
        t = tl(n_pieces=30, piece_f=100)                                             # 120 s at 25 fps

        def clip(a, b, layout='full'):
            return {'rec_f': int(a * 25), 'len_f': int((b - a) * 25), 'layout': layout, 'media': 'x'}
        t['tracks']['V2'] = [clip(k * 10, k * 10 + 4) for k in range(12)]           # 40 %, 4 s at a time: fine
        self.assertEqual(broll.face_first(t), [])
        t['tracks']['V2'] = [clip(k * 10, k * 10 + 8) for k in range(6)] + [clip(70, 74)]  # the first minute 80 %
        notes = broll.face_first(t)
        self.assertTrue(any('of 0:00' in n for n in notes), notes)
        t['tracks']['V2'] = [clip(30, 37), clip(37.5, 45)]                           # 15 s in a row
        self.assertTrue(any('in a row at 0:30' in n for n in broll.face_first(t)))
        t['tracks']['V2'] = [clip(30, 45, 'corner')]                                 # a corner picture: the face stays
        self.assertEqual(broll.face_first(t), [])


if __name__ == '__main__':
    unittest.main()
