"""Phase 4 (polish) tests: no speech model, no internet; small made-up pictures and sounds.

    python run.py test
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import export, polish  # noqa: E402

SR = 48000


def tl(n_pieces=4, piece_f=100, fps='25/1', W=640, H=360):
    """A made-up timeline: n pieces of one take on V1, 4 s each at 25 fps."""
    v1, a1 = [], []
    for k in range(n_pieces):
        it = {'media': 'm1', 'src_in': 10.0 + k * 5, 'src_out': 10.0 + k * 5 + piece_f / 25, 'rec_in': k * piece_f / 25,
              'rec_f': k * piece_f, 'len_f': piece_f, 'rec_range': [10.0 + k * 5, 10.0 + k * 5 + piece_f / 25]}
        v1.append(it)
        a1.append(dict(it))
    return {'version': 1, 'fps': fps, 'width': W, 'height': H, 'frames': n_pieces * piece_f,
            'duration': n_pieces * piece_f / 25, 'built': 'b1',
            'media': {'m1': {'path': '/x/raw.mp4', 'fps': fps, 'duration': 100.0, 'kind': 'raw', 'width': 1920, 'height': 1080}},
            'tracks': {'V1': v1, 'V2': [], 'V3': [], 'A1': a1, 'A2': [], 'A3': []}, 'markers': [], 'removed': []}


def tone(path, dur, freq=440.0, amp=0.3, bursts=None):
    """A sine tone as a wav; bursts=[(a, b)] keeps it only inside those seconds (a made-up voice)."""
    import soundfile as sf
    t = np.arange(int(dur * SR)) / SR
    x = (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    if bursts is not None:
        keep = np.zeros_like(x)
        for a, b in bursts:
            keep[int(a * SR):int(b * SR)] = 1
        x *= keep
    sf.write(str(path), np.stack([x, x], axis=1), SR)
    return path


def level_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


class Zooms(unittest.TestCase):
    def test_punch_ins_jump_zoom_and_the_face(self):
        t = tl(6)                                                               # 24 s
        centres = {0: (0.62, 0.40), 1: (0.5, 0.45), 2: None, 3: (0.98, 0.5)}
        card = {'zoom': {'scale': {'target': 1.27}}}
        beats = [(4.4, 6.0, 'emphasis'), (9.0, 9.2, 'short line'), (13.8, 22.0, 'long line')]
        with mock.patch.object(polish, 'settings', return_value={'jump_zoom': True, 'jump_zoom_scale': 1.08}):
            z = polish.plan_zooms(t, beats, centres, card, lambda a, b: 0.0)
        punch = [x for x in z if x['kind'] == 'punch']
        self.assertEqual(punch[0]['f0'], 110)                                   # cut in on the word (4.4 s)
        self.assertEqual(punch[0]['f1'], 150)                                   # until the line ends (6.0 s)
        self.assertEqual(punch[0]['scale'], 1.2)                                # the card's 127 %, capped for 1080p
        self.assertEqual(punch[1]['f1'] - punch[1]['f0'], 25)                   # a short line: held at least 1 s
        long_one = [x for x in punch if x['why'] == 'long line']
        self.assertEqual(sum(x['f1'] - x['f0'] for x in long_one), 125)         # at most 5 s ...
        self.assertEqual(len(long_one), 2)                                      # ... split at the V1 cut (16 s)
        self.assertNotEqual(punch[0]['scale'], punch[1]['scale'])               # punch levels rotate
        with mock.patch.object(polish, 'settings', return_value={'jump_zoom': False}):
            z2 = polish.plan_zooms(t, [(4.4, 6.0, 'emphasis', 0), (13.8, 22.0, 'long line', 2)], centres, card, lambda a, b: 0.0)
        self.assertEqual([x['beat'] for x in z2], [0, 2, 2])                    # which plan entry (the studio's Z1, Z3)
        jump = [x for x in z if x['kind'] == 'jump']
        self.assertTrue(all(x['scale'] == 1.08 for x in jump))
        self.assertFalse(any(x['f0'] < 150 and x['f1'] > 110 for x in jump))    # the punch replaces the jump zoom
        for x in z:                                                             # the zoomed picture stays in the frame
            half = 0.5 / x['scale']
            self.assertTrue(half - 1e-6 <= x['cx'] <= 1 - half + 1e-6 and half - 1e-6 <= x['cy'] <= 1 - half + 1e-6)

    def test_no_punch_under_full_screen_broll_and_4k_limit(self):
        t = tl()
        with mock.patch.object(polish, 'settings', return_value={'jump_zoom': False}):
            z = polish.plan_zooms(t, [(2.0, 3.0, 'x')], {}, {}, lambda a, b: 1.0)
            self.assertEqual(z, [])                                             # hidden by B-roll: no zoom at all
            t['media']['m1']['height'] = 2160
            self.assertEqual(polish.max_zoom(t), 1.5)

    def test_render_expression_and_chunk_frames(self):
        from editkaro import render
        e = render.piecewise([(0, 9, 1.2), (20, 29, 1.1)], 1)
        self.assertEqual(e, 'if(between(n,0,9),1.2,if(between(n,20,29),1.1,1))')
        chunk = tl()['tracks']['V1'][1:3]                                       # frames 100-299
        zs = [{'f0': 90, 'f1': 120, 'scale': 1.2, 'cx': 0.5, 'cy': 0.4}, {'f0': 250, 'f1': 400, 'scale': 1.1, 'cx': 0.6, 'cy': 0.5}]
        self.assertEqual(render.chunk_zooms(chunk, zs), [(0, 19, 1.2, 0.5, 0.4), (150, 199, 1.1, 0.6, 0.5)])


class TextAndLogo(unittest.TestCase):
    def test_text_inside_the_safe_area_and_hindi(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            for text in ('The Batman (2022)', 'रामायण (2026)', 'A very long film title that goes on and on and on'):
                png = Path(d) / 't.png'
                x, y, w, h = polish.text_png(png, text, 1280, 720, 'left', 'film_title')
                a = np.asarray(Image.open(png))
                self.assertEqual(a.shape, (720, 1280, 4))
                ys, xs = np.where(a[..., 3] > 0)
                self.assertGreaterEqual(xs.min(), int(1280 * polish.SAFE) - 1, text)
                self.assertLessEqual(xs.max(), 1280 - int(1280 * polish.SAFE * 0.5), text)
                self.assertLessEqual(ys.max(), 720 - int(720 * polish.SAFE), text)
                white = (a[..., :3] > 230).all(axis=2) & (a[..., 3] > 200)
                self.assertGreater(white.sum(), 200, text)                       # letters drawn (no empty boxes)
            x2, _, w2, _ = polish.text_png(Path(d) / 'r.png', 'Right side', 1280, 720, 'right')
            self.assertGreater(x2, 640)                                          # away from a face on the left

    def test_logo_is_70_percent_and_its_plain_background_goes(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'logo.png'
            img = Image.new('RGB', (200, 100), (255, 255, 255))
            img.paste((200, 0, 0), (50, 25, 150, 75))
            img.save(src)
            out = Path(d) / 'l.png'
            polish.logo_png(src, out, 1280, 720)
            a = np.asarray(Image.open(out))
            red = (a[..., 0] > 150) & (a[..., 1] < 60)
            self.assertTrue(red.any())
            self.assertAlmostEqual(np.median(a[red][..., 3]) / 255, 0.7, delta=0.02)    # inside (the edges are softer)
            near_white = (a[..., :3] > 240).all(axis=2) & (a[..., 3] > 0)
            self.assertFalse(near_white.any())                                   # the white around it is see-through
            ys, xs = np.where(a[..., 3] > 0)
            self.assertGreater(xs.min(), 640)                                    # bottom right
            self.assertGreater(ys.min(), 360)


class SoundEffects(unittest.TestCase):
    def test_peak_on_the_word_gaps_and_rotation(self):
        cat = [{'path': f'/s/funny{k}.mp3', 'mood': 'funny', 'length': 1.0, 'peak': 0.3, 'norm_db': 2.0} for k in range(3)]
        cat.append({'path': '/s/boom.mp3', 'mood': 'shock', 'length': 4.0, 'peak': 0.5, 'norm_db': 0.0})
        cues = [(5.0, 'funny', 'joke', 'S1'), (5.3, 'funny', 'too close', 'S2'), (9.0, 'funny', 'joke', 'S3'),
                (12.0, 'shock', 'reveal', 'S4'), (14.0, 'nothing', 'no files', 'S5'), (0.2, 'shock', 'at the start', 'S6')]
        got = polish.place_sfx(cues, cat, onset='peak')                     # the old timing (settings "sound_onset")
        ids = [g['id'] for g in got]
        self.assertEqual(ids, ['S6', 'S1', 'S3', 'S4'])                        # too close and no-file moods skipped
        s1 = next(g for g in got if g['id'] == 'S1')
        self.assertAlmostEqual(s1['start'] + 0.3, 5.0 - polish.SFX_LEAD)         # the loudest point just BEFORE the word
        self.assertEqual(s1['gain_db'], polish.GAIN['funny'] + 2.0)             # the mood's level, after the peak is set
        self.assertNotEqual(s1['path'], next(g for g in got if g['id'] == 'S3')['path'])   # never twice in a row
        self.assertEqual(next(g for g in got if g['id'] == 'S4')['length'], polish.SFX_MAX_S)
        s6 = next(g for g in got if g['id'] == 'S6')
        self.assertEqual((s6['start'], s6['offset']), (0.0, 0.45))              # the lead-in is skipped at 0:00
        quiet = polish.place_sfx(cues, cat, quiet_parts=[(8.0, 13.0)])
        self.assertNotIn('S3', [g['id'] for g in quiet])

    def test_a_sound_starts_on_its_word_as_clipkaro_does(self):
        """1.3.0: a mood sound starts at most 0.1 s before its word (ClipKaro's v2.7 timing): a slow sound no longer
        starts seconds early and gives the joke away; a whoosh still peaks just before its word."""
        cat = [{'path': '/s/trombone.mp3', 'mood': 'funny', 'length': 3.0, 'peak': 1.4, 'norm_db': 0.0},
               {'path': '/s/boing.mp3', 'mood': 'shock', 'length': 1.0, 'peak': 0.04, 'norm_db': 0.0},
               {'path': '/s/whoosh.mp3', 'mood': 'whoosh', 'length': 1.0, 'peak': 0.5, 'norm_db': 0.0}]
        got = {g['id']: g for g in polish.place_sfx([(10.0, 'funny', 'joke', 'S1'), (20.0, 'shock', 'reveal', 'S2'),
                                                     (30.0, 'whoosh', 'entry', 'W1'),
                                                     (40.0, 'funny', 'riser', 'S3', None, 'peak')], cat)}
        self.assertAlmostEqual(got['S1']['start'], 10.0 - polish.SFX_ONSET_LEAD)   # not 1.55 s early
        self.assertAlmostEqual(got['S2']['start'], 20.0 - 0.04)                   # a hit lands on the word
        self.assertAlmostEqual(got['W1']['start'], 30.0 - polish.SFX_LEAD - 0.5)  # a whoosh peaks into the word
        self.assertAlmostEqual(got['S3']['start'], 40.0 - polish.SFX_LEAD - 1.4)  # "align": "peak" on request

    def test_level_by_loudness_under_the_voice(self):
        loud = {'path': '/s/a.wav', 'mood': 'shock', 'length': 1.0, 'peak': 0.1, 'norm_db': 1.0, 'max_m': -10.0}
        self.assertEqual(polish.sfx_gain(loud, 'shock'), polish.VOICE_LUFS + polish.SFX_REL_DEFAULT + 10.0)   # -10 dB
        whoosh = dict(loud, max_m=-30.0, norm_db=20.0)
        self.assertEqual(polish.sfx_gain(whoosh, 'whoosh'), -14 - 11 + 30)                     # +5 dB: 11 LU under
        quiet = dict(loud, max_m=-50.0, norm_db=4.0)
        self.assertEqual(polish.sfx_gain(quiet, 'funny'), 4.0 + polish.SFX_PEAK_MAX_DB)        # the peak caps it
        self.assertEqual(polish.sfx_gain(dict(loud, max_m=None, norm_db=2.0), 'funny'), polish.GAIN['funny'] + 2.0)

    def test_measured_momentary_loudness(self):
        with tempfile.TemporaryDirectory() as d:
            a = tone(Path(d) / 'a.wav', 1.0, amp=0.5)
            b = tone(Path(d) / 'b.wav', 1.0, amp=0.05)
            la, lb = polish.max_momentary(a), polish.max_momentary(b)
            self.assertAlmostEqual(la - lb, 20.0, delta=0.5)                    # 10x the amplitude: 20 dB

    def test_ducked_under_the_words_it_overlaps(self):
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            src = tone(Path(d) / 'boom.wav', 3.0, amp=0.5)
            cue = {'path': str(src), 'offset': 0.0, 'length': 2.0, 'gain_db': 0.0, 'start': 10.0}
            x, sr = sf.read(str(polish.write_sfx(cue, Path(d) / 'S1.wav', speech=[(10.8, 11.2)])))
            x = x.mean(axis=1)
            free, under = level_db(x[int(0.3 * sr):int(0.6 * sr)]), level_db(x[int(0.9 * sr):int(1.1 * sr)])
            self.assertAlmostEqual(free - under, polish.SFX_DUCK_DB, delta=0.3)
            self.assertAlmostEqual(level_db(x[int(1.3 * sr):int(1.5 * sr)]), free, delta=0.3)   # back up after

    def test_trimmed_file_has_the_level(self):
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            src = tone(Path(d) / 'boom.wav', 3.0, amp=1.0)
            cue = {'path': str(src), 'offset': 0.0, 'length': 2.0, 'gain_db': -12.0}
            x, sr = sf.read(str(polish.write_sfx(cue, Path(d) / 'S1.wav')))
            self.assertAlmostEqual(len(x) / sr, 2.0, delta=0.01)
            self.assertAlmostEqual(20 * np.log10(np.abs(x[: sr // 2]).max()), -12.0, delta=0.5)
            self.assertLess(np.abs(x[-200:]).max(), 0.05)                       # faded out


class MusicBed(unittest.TestCase):
    def test_ducked_under_the_voice(self):
        """A made-up voice (tone bursts) and made-up music: the music is at least 6 dB lower while the voice plays."""
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            music = Path(d) / 'music' / 'chill'
            music.mkdir(parents=True)
            tone(music / 'lofi.wav', 30.0, freq=220.0, amp=0.2)
            voice = tone(Path(d) / 'voice.wav', 20.0, freq=1000.0, amp=0.5, bursts=[(5, 9), (14, 17)])
            with mock.patch.object(polish, 'settings', return_value={'music_folder': str(Path(d) / 'music')}):
                got = polish.build_bed([(0.0, 20.0, 'chill')], voice, Path(d) / 'bed.wav', 20.0, -21.0)
            self.assertIsNotNone(got)
            self.assertGreater(got[2], 6.0)                                     # measured while building: under the voice
            self.assertFalse((Path(d) / 'dry.wav').exists())
            x, sr = sf.read(str(Path(d) / 'bed.wav'))
            self.assertEqual(x.ndim, 2)                                          # stereo, like the voice
            x = x.mean(axis=1)
            self.assertAlmostEqual(len(x) / sr, 20.0, delta=0.05)
            under = level_db(x[int(6.5 * sr):int(8.5 * sr)])
            gap = level_db(x[int(11 * sr):int(13 * sr)])
            self.assertGreater(gap - under, 6.0)

    def test_music_that_starts_later_stays_in_its_place(self):
        """2.0.0: the silence before a later section's music is kept (before, it was lost on the way to the file: the
        music played from 0:00 and the bed came out shorter than the video)."""
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            music = Path(d) / 'music' / 'chill'
            music.mkdir(parents=True)
            tone(music / 'lofi.wav', 30.0, freq=220.0, amp=0.2)
            voice = tone(Path(d) / 'voice.wav', 40.0, freq=1000.0, amp=0.0)
            with mock.patch.object(polish, 'settings', return_value={'music_folder': str(Path(d) / 'music')}):
                polish.build_bed([(0.0, 15.0, None), (15.0, 40.0, 'chill')], voice, Path(d) / 'bed.wav', 40.0, -21.0)
            x, sr = sf.read(str(Path(d) / 'bed.wav'))
            x = x.mean(axis=1)
            self.assertAlmostEqual(len(x) / sr, 40.0, delta=0.02)
            self.assertLess(level_db(x[int(1 * sr):int(14.5 * sr)]), -60)        # nothing before its section
            self.assertGreater(level_db(x[int(17 * sr):int(30 * sr)]), -40)      # there in its section

    def test_sections_to_spans_and_no_music(self):
        rows = {'L1': (0.0, 10.0), 'L5': (40.0, 50.0), 'L6': (52.0, 60.0), 'L9': (80.0, 95.0)}
        spans = polish.music_spans([{'from': 'L1', 'to': 'L5', 'music': 'chill'}, {'from': 'L6', 'to': 'L9', 'music': None}],
                                   rows, 100.0)
        self.assertEqual(spans, [(0.0, 52.0, 'chill'), (52.0, 100.0, None)])   # meet at the next section's start
        with tempfile.TemporaryDirectory() as d, mock.patch.object(polish, 'settings', return_value={'music_folder': d}):
            self.assertIsNone(polish.build_bed(spans, Path(d) / 'v.wav', Path(d) / 'b.wav', 100.0, -21.0))

    def test_bed_level_follows_the_card(self):
        self.assertEqual(polish.bed_lufs({}), polish.BED_LUFS_DEFAULT)
        self.assertAlmostEqual(polish.bed_lufs({'music': {'below_voice_db': {'target': -21.7}}}), -29.7)
        self.assertEqual(polish.bed_lufs({'music': {'below_voice_db': {'target': -40}}}), -30.0)


class Loudness(unittest.TestCase):
    def test_one_fixed_gain_keeps_the_dynamics(self):
        """Measured, then one gain for the whole file: a quiet stretch stays as much quieter as it was (a one-pass
        loudnorm would ride it up), and the whole lands at -14 LUFS with the peak under the limit."""
        import soundfile as sf
        from editkaro import render
        with tempfile.TemporaryDirectory() as d:
            t = np.arange(int(20 * SR)) / SR
            x = 0.05 * np.sin(2 * np.pi * 300 * t)
            x[int(10 * SR):] *= 0.316                                           # the second half 10 dB quieter
            src = Path(d) / 'v.wav'
            sf.write(str(src), np.stack([x, x], axis=1).astype(np.float32), SR)
            out = render.finish_audio(src, Path(d) / 'v.m4a', 20.0)
            self.assertAlmostEqual(render.integrated(out), -14.0, delta=0.8)
            self.assertLessEqual(render.true_peak(out), render.MAX_PEAK_DB + 0.05)
            r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(out), '-ac', '1', '-f', 'f32le', '-'], capture_output=True)
            y = np.frombuffer(r.stdout, np.float32)
            sr = len(y) / 20.0
            self.assertAlmostEqual(level_db(y[int(2 * sr):int(8 * sr)]) - level_db(y[int(12 * sr):int(18 * sr)]), 10.0, delta=1.0)


class StillMotion(unittest.TestCase):
    def test_length_frames_and_zoom(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'p.png'
            img = Image.new('RGB', (400, 300), (30, 30, 30))
            for k in range(0, 400, 40):
                img.paste((230, 230, 230), (k, 0, k + 4, 300))
            img.save(src)
            out = polish.kenburns(src, Path(d) / 'kb.mov', 320, 180, 2.0, Fraction(25), zoom_in=True, per_s=0.1)
            r = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries',
                                'stream=nb_read_frames,width,height', '-of', 'json', str(out)], capture_output=True, text=True)
            s = json.loads(r.stdout)['streams'][0]
            self.assertEqual((int(s['nb_read_frames']), s['width'], s['height']), (50, 320, 180))


class ResolvePlaceholders(unittest.TestCase):
    def test_a_purple_card_where_a_picture_is_still_needed(self):
        """0.9.3, the owner's wish: in Resolve, a purple card clip on V2 shows where a picture is still needed, how long
        and what part of the screen it covers; he drops the real clip over it."""
        from PIL import Image
        t = tl(4)                                                        # 16 s at 25 fps, 640 x 360
        t['media']['b1'] = {'path': '/p/piece.mp4', 'kind': 'asset', 'fps': '24000/1001', 'duration': 9.0}
        t['tracks']['V2'] = [{'media': 'b1', 'src_in': 1.0, 'src_out': 3.0, 'rec_in': 2.0, 'rec_f': 50, 'len_f': 50}]
        t['markers'] = [
            {'frame': 150, 'color': 'purple', 'by': 'broll', 'id': 'P7', 'name': 'P7 B-roll needed', 'dur': 2.4, 'what': 'Bharat Milap', 'note': 'x'},
            {'frame': 250, 'color': 'blue', 'by': 'broll', 'id': 'G2', 'name': 'G2 GIF', 'dur': 2.0, 'what': 'a facepalm GIF', 'note': 'x'},
            {'frame': 60, 'color': 'purple', 'by': 'broll', 'id': 'P3', 'name': 'P3', 'dur': 1.0, 'what': 'x', 'note': 'x'},  # V2 has a clip there
            {'frame': 300, 'color': 'yellow', 'name': 'unsure', 'note': 'x'}]
        with tempfile.TemporaryDirectory() as d:
            rdir = Path(d) / 'resolve'
            rdir.mkdir()
            with mock.patch.object(export, 'settings', return_value={}):
                shown, n = export.with_placeholders(Path(d), t, rdir)
                self.assertEqual(n, 2)
                self.assertEqual(len(export.placeholders_needed(t)), 2)   # qa counts the same cards
                cards = [it for it in shown['tracks']['V2'] if it.get('placeholder')]
                self.assertEqual([(c['rec_f'], c['len_f']) for c in cards], [(150, 60), (250, 50)])
                self.assertIn('P7 STILL NEEDED (2.4 s)', cards[0]['label'])
                full = Image.open(shown['media'][cards[0]['media']]['path'])
                gif = Image.open(shown['media'][cards[1]['media']]['path'])
                self.assertEqual(full.size, (640, 360))
                self.assertEqual(gif.size, (640, 360))                    # full frame, the box drawn in place
                self.assertEqual(full.getpixel((320, 10))[3], 255)        # the whole frame is covered
                self.assertEqual(gif.getpixel((100, 300))[3], 0)          # a GIF slot: only its box
                self.assertGreater(gif.getpixel((560, 60))[3], 200)                 # (its box: nearly solid)
                self.assertEqual(len(t['tracks']['V2']), 1)               # the timeline itself is not changed
                plan = export.resolve_plan(shown, 'x', False)
                self.assertEqual(sum(1 for c in plan['clips'] if c['track'] == 2), 3)
            with mock.patch.object(export, 'settings', return_value={'resolve_placeholders': False}):
                shown, n = export.with_placeholders(Path(d), t, rdir)
            self.assertEqual(n, 0)
            self.assertFalse((rdir / 'placeholders').exists())


class EstimateWithPictures(unittest.TestCase):
    def test_the_size_estimate_counts_only_videos(self):
        """0.9.3: a polished project (pop-ups and the logo are pictures, with no length) crashed `export --estimate`."""
        import io
        from contextlib import redirect_stdout
        t = tl(2)
        t['media']['txt'] = {'path': '/p/T01.png', 'kind': 'still', 'polish': True}
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'timeline.json').write_text(json.dumps(t))
            out = io.StringIO()
            with mock.patch.object(export, 'estimate', return_value=1000), redirect_stdout(out):
                export.show_estimates(pdir)
        self.assertIn('recording 1:40.0', out.getvalue())                  # the raw file's 100 s, not the picture


class ResolveFiles(unittest.TestCase):
    def zoomed(self):
        t = tl(2)
        t['zooms'] = [{'f0': 40, 'f1': 80, 'scale': 1.2, 'cx': 0.6, 'cy': 0.45, 'kind': 'punch', 'why': 'x'},
                      {'f0': 100, 'f1': 200, 'scale': 1.08, 'cx': 0.5, 'cy': 0.46, 'kind': 'jump', 'why': 'y'}]
        return t

    def test_v1_cut_at_zooms_with_basic_motion(self):
        t = self.zoomed()
        pieces = export.v1_pieces(t)
        self.assertEqual([(p['rec_f'], p['len_f'], bool(p['zoom'])) for p in pieces],
                         [(0, 40, False), (40, 40, True), (80, 20, False), (100, 100, True)])
        self.assertAlmostEqual(pieces[1]['src_in'], 11.6)                       # the source moves with the cut
        self.assertEqual(pieces[-1]['src_out'], t['tracks']['V1'][-1]['src_out'])
        xml = export.fcp7_xml(t, 'test', False)
        root = ET.fromstring(xml.split('\n', 2)[2])
        v1 = root.findall('.//video/track')[0].findall('clipitem')
        self.assertEqual(len(v1), 4)
        scales = [c.find(".//parameter[parameterid='scale']/value") for c in v1]
        self.assertEqual([s.text if s is not None else None for s in scales], [None, '120.00', None, '108.00'])
        h = float(v1[1].find(".//parameter[parameterid='center']/value/horiz").text)
        self.assertAlmostEqual(h, -0.12)                                        # (0.6 - 0.5) x 1.2, moved left
        self.assertEqual(len(root.findall('.//audio/track')[0].findall('clipitem')), 4)

    def test_all_tracks_outro_and_the_one_click_plan(self):
        t = self.zoomed()
        t['media'].update({'txt': {'path': '/p/T01.png', 'kind': 'still', 'polish': True},
                           'logo': {'path': '/p/logo.png', 'kind': 'still', 'polish': True},
                           'bed': {'path': '/p/bed.wav', 'kind': 'audio', 'polish': True, 'duration': 8.0},
                           'sfx': {'path': '/p/S01.wav', 'kind': 'audio', 'polish': True, 'duration': 1.0},
                           'b1': {'path': '/p/piece.mp4', 'kind': 'asset', 'fps': '24000/1001', 'duration': 9.0},
                           'outro': {'path': '/p/outro.mp4', 'kind': 'outro', 'polish': True, 'fps': '25/1', 'duration': 5.0}})
        t['tracks']['V2'] = [{'media': 'b1', 'src_in': 2.0, 'src_out': 4.0, 'rec_f': 20, 'len_f': 50, 'layout': 'side',
                              'box': {'scale': 0.4, 'cx': 0.75, 'cy': 0.45}, 'label': 'P1'}]
        t['tracks']['V3'] = [{'media': 'txt', 'src_in': 0.0, 'src_out': 3.0, 'rec_f': 10, 'len_f': 75, 'label': 'T01'}]
        t['tracks']['V4'] = [{'media': 'logo', 'src_in': 0.0, 'src_out': 8.0, 'rec_f': 0, 'len_f': 200, 'label': 'logo'}]
        t['tracks']['A2'] = [{'media': 'bed', 'src_in': 0.0, 'src_out': 8.0, 'rec_f': 0, 'len_f': 200}]
        t['tracks']['A3'] = [{'media': 'sfx', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 60, 'len_f': 25}]
        t['outro'] = {'media': 'outro', 'src_in': 0.0, 'src_out': 5.0, 'len_f': 125}
        t['markers'] = [{'frame': 30, 'color': 'purple', 'name': 'P3', 'note': 'add', 'dur': 2.0}]
        with mock.patch.object(export, 'has_sound', side_effect=lambda m: m.get('kind') not in ('still', 'outro')):
            xml = export.fcp7_xml(t, 'test', False)
            plan = export.resolve_plan(t, 'test', False)
            o = export.otio_timeline(t, 'test', False)
        root = ET.fromstring(xml.split('\n', 2)[2])
        self.assertEqual([len(tr.findall('clipitem')) for tr in root.findall('.//video/track')], [5, 1, 1, 1])
        self.assertEqual([len(tr.findall('clipitem')) for tr in root.findall('.//audio/track')], [4, 1, 1])  # the outro has no sound
        self.assertEqual(root.find('.//sequence/duration').text, str(200 + 125))
        side = root.findall('.//video/track')[1].find('clipitem')
        self.assertEqual(side.find(".//parameter[parameterid='scale']/value").text, '40.00')
        self.assertEqual([tr.name for tr in o.tracks], ['V1', 'V2', 'V3', 'V4', 'A1', 'A2', 'A3'])
        self.assertEqual(o.tracks[0][1].metadata['editkaro']['zoom']['scale'], 1.2)
        # the one-click plan, in Resolve's terms
        self.assertEqual((plan['video_tracks'], plan['audio_tracks'], plan['fps_resolve']), (4, 3, '25'))
        z = next(c for c in plan['clips'] if c['transform'] and c['track'] == 1 and c['transform']['ZoomX'] == 1.2)
        self.assertEqual(z['transform'], {'ZoomX': 1.2, 'ZoomY': 1.2, 'Pan': round(-0.1 * 1.2 * 640, 1), 'Tilt': round(-0.05 * 1.2 * 360, 1)})
        b = next(c for c in plan['clips'] if c['track'] == 2 and c['track_kind'] == 'video')
        self.assertEqual((b['media_type'], b['transform']['ZoomX'], b['start']), (1, 0.4, 48))   # 2.0 s at 23.976 fps
        self.assertEqual(next(c for c in plan['clips'] if c['track_kind'] == 'audio' and c['track'] == 3)['record'], 60)
        self.assertEqual(plan['markers'][0]['duration'], 50)
        outro = plan['clips'][4]
        self.assertEqual((outro['record'], outro['media_type']), (200, 1))
        self.assertEqual(export.resolve_fps(Fraction(24000, 1001)), '23.976')

    def test_no_edit_copies_for_polish_files(self):
        self.assertFalse(export.needs_copy({'kind': 'still', 'polish': True}))
        self.assertFalse(export.needs_copy({'kind': 'audio', 'polish': True}))
        self.assertFalse(export.needs_copy({'kind': 'asset', 'polish': True, 'fps': '25/1'}))   # a still's motion clip
        self.assertTrue(export.needs_copy({'kind': 'outro', 'polish': True, 'fps': '25/1'}))    # your outro: a copy
        self.assertTrue(export.needs_copy({'kind': 'raw', 'fps': '25/1'}))


class FakeResolve:
    """Just enough of DaVinci Resolve's scripting API to run the one-click script (resolve_build.py)."""
    END_COUNTED = True                  # does AppendToTimeline's endFrame count? (not documented: the script measures)
    VOLUMES = []                        # 1.1.0: (record frame, dB) of every sound given a volume

    # 1.1.1: as the owner's Resolve 21.2.1 on Windows: a clip placed with its sound gives back only its picture (the
    # sound linked to it); a picture is placed for Resolve's still length whatever endFrame says; SetEnd trims
    PICTURE_ONLY = False
    STILL_FRAMES = None
    TRIMS = False

    class Item:
        def __init__(self, info, kind):
            self.info, self.kind, self.props, self.color, self.linked = info, kind, {}, None, []
            mpi = info['mediaPoolItem']
            path = mpi[1] if isinstance(mpi, tuple) else getattr(mpi, 'path', '')
            self.track, self.start = info['trackIndex'], info['recordFrame']
            if FakeResolve.STILL_FRAMES and str(path).lower().endswith(('.jpg', '.png')):
                self.length = FakeResolve.STILL_FRAMES
            else:
                self.length = int(info['endFrame'] - info['startFrame'] + (1 if FakeResolve.END_COUNTED else 0))

        def GetDuration(self):
            return self.length

        def GetUniqueId(self):
            return str(id(self))

        def GetLinkedItems(self):
            return list(self.linked)

        def SetEnd(self, end):
            if not FakeResolve.TRIMS:
                raise AttributeError('SetEnd')               # an older Resolve: no such call
            for it in [self] + self.linked:
                it.length = end - it.start
            return True

        def overlaps(self, other):
            return (self.kind, self.track) == (other.kind, other.track) and \
                self.start < other.start + other.length and other.start < self.start + self.length

        def SetProperties(self, p):
            if 'AudioVolume' in p:                     # 1.1.0: a take's volume (on the sound)
                if self.kind == 'audio':
                    FakeResolve.VOLUMES.append((self.info['recordFrame'], p['AudioVolume']))
                return self.kind == 'audio'
            if self.kind == 'audio':
                return False
            self.props.update(p)
            return True

        def SetClipColor(self, c):
            self.color = c

        def SetClipEnabled(self, on):                  # EK-029: the camera not chosen, switched off
            self.enabled = on
            return True

    # 0.11.0: projects by name, the Deliver page's choices (the free Resolve on Linux: no MP4)
    FORMATS = {'QuickTime': 'mov', 'MP4': 'mp4'}
    CODECS = {'mov': {'Apple ProRes 422 HQ': 'ProRes422HQ', 'Apple ProRes 422 LT': 'ProRes422LT',
                      'DNxHR LB': 'DNxHRLB', 'DNxHR SQ': 'DNxHRSQ'},
              'mp4': {'H.264': 'H264', 'H.265': 'H265'}}

    def __init__(self, projects=('Untitled Project',), current='Untitled Project', formats=None):
        self.imported, self.appended, self.markers, self.tracks = [], [], [], {'video': 1, 'audio': 1}
        self.settings, self.names, self.deleted, self.placed = {}, {}, [], []
        self.projects, self.current, self.saved, self.duplicated = list(projects), current, 0, []
        self.render, self.format_codec, self.tl, self.pool_files, self.linked = {}, None, {}, {}, []
        self.formats = dict(self.FORMATS) if formats is None else formats
        fake = self

        class Timeline:
            def __init__(self, name='t'):
                self.name = name

            def DuplicateTimeline(self, name):
                fake.duplicated.append(name)
                fake.tl.setdefault(fake.current, []).append(name)
                return Timeline(name)

            def GetName(self):
                return self.name

            def GetTrackCount(self, k):
                return fake.tracks[k]

            def AddTrack(self, k, sub=None):
                fake.tracks[k] += 1
                return True

            def SetTrackName(self, k, i, n):
                fake.names[(k, i)] = n

            def SetTrackEnable(self, k, i, on):         # EK-029: the second recording's own sound
                fake.track_on = {**getattr(fake, 'track_on', {}), (k, i): on}
                return True

            def AddMarker(self, *a):
                fake.markers.append(a)
                return True

            def DeleteClips(self, items):
                fake.deleted += items
                fake.placed = [it for it in fake.placed if all(it is not d for d in items)]

            def SetClipsLinked(self, items, on):            # 0.14.0: a picture and its cleaned voice
                fake.linked.append(([(i.kind, i.info['recordFrame']) for i in items], on))
                return True

        class Clip:
            def __init__(self, path):
                self.path = path

            def GetClipProperty(self, k):
                return self.path if k == 'File Path' else ''

        class Folder:
            def __init__(self, name):
                self.name, self.subs = name, []

            def GetName(self):
                return self.name

            def GetSubFolderList(self):
                return self.subs

            def GetClipList(self):
                return [Clip(p) for p in fake.pool_files.get(fake.current, [])] if self.name != 'Master' else []

        class Pool:
            def __init__(self):
                self.root = fake.roots.setdefault(fake.current, Folder('Master'))

            def GetRootFolder(self):
                return self.root

            def AddSubFolder(self, root, name):
                f = Folder(name)
                root.subs.append(f)
                return f

            def SetCurrentFolder(self, f):
                return True

            def ImportMedia(self, paths):
                fake.imported += paths
                fake.pool_files.setdefault(fake.current, []).extend(paths)
                return [('mpi', paths[0])]

            def CreateEmptyTimeline(self, name, tc=None):
                if name in fake.tl.setdefault(fake.current, []):
                    return None
                fake.tl[fake.current].append(name)
                fake.timeline_name = name
                fake.placed = []
                return Timeline(name)

            def AppendToTimeline(self, infos):
                out = []
                for info in infos:
                    fake.appended.append(dict(info))
                    kinds = {1: ['video'], 2: ['audio']}.get(info.get('mediaType'), ['video', 'audio'])
                    new = [FakeResolve.Item(info, k) for k in kinds]
                    if any(n.overlaps(it) for n in new for it in fake.placed):
                        return []                            # 1.1.1: a place already taken: nothing placed
                    for n in new:
                        n.linked = [o for o in new if o is not n]
                    fake.placed += new
                    out += new[:1] if FakeResolve.PICTURE_ONLY else new
                fake.items = out
                return out

        class Project:
            def __init__(self, name):
                self.name = name

            def GetName(self):
                return self.name

            def SetSetting(self, k, v):
                fake.settings[k] = v
                return True

            def GetMediaPool(self):
                return Pool()

            def SetCurrentTimeline(self, t):
                fake.current_timeline = t.GetName()
                return True

            def GetRenderFormats(self):
                return fake.formats

            def GetRenderCodecs(self, ext):
                return fake.CODECS.get(ext, {})

            def SetCurrentRenderFormatAndCodec(self, f, c):
                ok = f in fake.formats.values() and c in fake.CODECS.get(f, {}).values()
                if ok:
                    fake.format_codec = (f, c)
                return ok

            def SetRenderSettings(self, d):
                fake.render.update(d)
                return True

        class PM:
            def GetCurrentProject(self):
                return Project(fake.current) if fake.current else None

            def SaveProject(self):
                fake.saved += 1
                return True

            def GetProjectListInCurrentFolder(self):
                return list(fake.projects)

            def CreateProject(self, name):                  # (as on Windows: other capitals are the same name)
                if name.lower() in [p.lower() for p in fake.projects]:
                    return None
                fake.projects.append(name)
                fake.current = name
                return Project(name)

            def LoadProject(self, name):
                if name not in fake.projects:
                    return None
                fake.current = name
                return Project(name)

        self.roots = {}
        self.pm = PM()

    def GetProjectManager(self):
        return self.pm

    def OpenPage(self, p):
        return True


LUA_FAKE_RESOLVE = """
local END_COUNTED = {COUNTED}
local log = {appended = {}, markers = {}, names = {}, deleted = 0, settings = {}}
-- 1.1.0: the owner's Resolve 21 on Windows puts a plain number among the things it lists: so does this stand-in
local function listed(list)
  local out = {#list}
  for _, v in ipairs(list) do out[#out + 1] = v end
  out.n = #list
  return out
end
-- 1.1.1: as the owner's Resolve 21.2.1 on Windows (R21 = true): a clip placed with its sound gives back only its
-- picture (the sound linked to it), a picture is placed for Resolve's still length whatever endFrame says, SetEnd trims
local R21 = false
local STILL_FRAMES = 125
local placed, ids = {}, 0
local function item(info, kind)
  local mp = info.mediaPoolItem
  local path = string.lower(tostring(mp.path or (mp.GetClipProperty and mp:GetClipProperty("File Path")) or ""))
  local length = info.endFrame - info.startFrame + (END_COUNTED and 1 or 0)
  if R21 and (path:match("%.jpg$") or path:match("%.png$")) then length = STILL_FRAMES end
  ids = ids + 1
  local it = {kind = kind, track = info.trackIndex, start = info.recordFrame, length = length, id = "i" .. ids, linked = {}}
  it.GetDuration = function(self) return self.length end
  it.GetUniqueId = function(self) return self.id end
  it.GetLinkedItems = function(self) return listed(self.linked) end
  if R21 then
    it.SetEnd = function(self, e)
      self.length = e - self.start
      for _, o in ipairs(self.linked) do o.length = e - o.start end
      return true
    end
  end
  it.SetProperties = function(self, p)
    if p.AudioVolume ~= nil then              -- 1.1.0: a take's volume (Resolve 21 takes it on the sound)
      if kind == "audio" then log.volumes = (log.volumes or "") .. info.recordFrame .. ":" .. p.AudioVolume .. " " end
      return kind == "audio"
    end
    return kind ~= "audio"
  end
  it.SetClipColor = function(self, c) end
  it.SetClipEnabled = function(self, on) if not on then log.off = (log.off or "") .. kind .. info.trackIndex .. ":" .. info.recordFrame .. " " end return true end
  return it
end
local function overlaps(a, b)
  return a.kind == b.kind and a.track == b.track and a.start < b.start + b.length and b.start < a.start + a.length
end
local tracks = {video = 1, audio = 1}
log.imported, log.timelines, log.render = 0, {}, {}
local timeline = {
  GetTrackCount = function(self, k) return tracks[k] end,
  AddTrack = function(self, k) tracks[k] = tracks[k] + 1 return true end,
  SetTrackName = function(self, k, i, n) log.names[k .. i] = n end,
  SetTrackEnable = function(self, k, i, on) if not on then log.off = (log.off or "") .. "track-" .. k .. i .. " " end return true end,
  AddMarker = function(self, f, c, n, note, d) log.markers[#log.markers + 1] = {f, c, n, note, d} return true end,
  DeleteClips = function(self, items)
    log.deleted = log.deleted + #items
    local keep = {}
    for _, it in ipairs(placed) do
      local gone = false
      for _, d in ipairs(items) do if d == it then gone = true end end
      if not gone then keep[#keep + 1] = it end
    end
    placed = keep
  end,
  SetClipsLinked = function(self, items, on) if #items == 2 and on then log.linked = (log.linked or 0) + 1 end return true end,
  DuplicateTimeline = function(self, name) log.duplicated = name return {GetName = function() return name end} end}
-- 0.11.0: media pool folders that remember their clips (a second build imports nothing twice)
local files = {}
local folder = {GetName = function() return "My video (EditKaro)" end,
                GetClipList = function()
                  local out = {}
                  for _, p in ipairs(files) do
                    out[#out + 1] = {GetClipProperty = function(self, k) return k == "File Path" and p or "" end}
                  end
                  return listed(out)
                end}
local subs = {}
local root = {GetName = function() return "Master" end, GetSubFolderList = function() return listed(subs) end}
local pool = {
  GetRootFolder = function() return root end,
  AddSubFolder = function(self, r, name) subs[#subs + 1] = folder return folder end,
  SetCurrentFolder = function() return true end,
  ImportMedia = function(self, paths)
    log.imported = log.imported + 1
    local p = paths[1]
    if type(p) == "table" then                -- 1.1.3: a numbered run of pictures, as one clip
      log.sequences = (log.sequences or "") .. tostring(p.FilePath) .. "|" .. tostring(p.StartIndex) .. "|"
                      .. tostring(p.EndIndex) .. " "
      p = p.FilePath
    end
    files[#files + 1] = p
    return listed({{path = p}})
  end,
  CreateEmptyTimeline = function(self, name)
    for _, n in ipairs(log.timelines) do if n == name then return nil end end
    log.timelines[#log.timelines + 1] = name
    placed = {}
    return timeline
  end,
  AppendToTimeline = function(self, infos)
    local out = {}
    for _, info in ipairs(infos) do
      local copy = {}
      for k, v in pairs(info) do copy[k] = v end
      log.appended[#log.appended + 1] = copy
      local kinds = (info.mediaType == 1 and {"video"}) or (info.mediaType == 2 and {"audio"}) or {"video", "audio"}
      local new = {}
      for _, k in ipairs(kinds) do new[#new + 1] = item(copy, k) end
      for _, n in ipairs(new) do                -- 1.1.1: a place already taken: nothing placed
        for _, it in ipairs(placed) do if overlaps(n, it) then return listed({}) end end
      end
      for _, n in ipairs(new) do
        for _, o in ipairs(new) do if o ~= n then n.linked[#n.linked + 1] = o end end
        placed[#placed + 1] = n
      end
      if R21 then out[#out + 1] = new[1] else for _, n in ipairs(new) do out[#out + 1] = n end end
    end
    return listed(out)
  end}
local current = "Test project"
local projects = {["Test project"] = true}
local project = {GetName = function() return current end,
                 SetSetting = function(self, k, v) log.settings[k] = v return true end,
                 GetMediaPool = function() return pool end,
                 SetCurrentTimeline = function(self, t) log.current_timeline = t.GetName and t:GetName() or "?" return true end,
                 GetRenderFormats = function() return {{FORMATS}} end,
                 GetRenderCodecs = function(self, ext)
                   if ext == "mov" then return {["Apple ProRes 422 LT"] = "ProRes422LT", ["DNxHR LB"] = "DNxHRLB"} end
                   if ext == "mp4" then return {["H.264"] = "H264", ["H.265"] = "H265"} end
                   return {}
                 end,
                 SetCurrentRenderFormatAndCodec = function(self, f, c) log.format = f .. "/" .. c return true end,
                 SetRenderSettings = function(self, d) for k, v in pairs(d) do log.render[k] = v end return true end}
local pm = {GetCurrentProject = function() return project end,
            SaveProject = function() log.saved = (log.saved or 0) + 1 return true end,
            GetProjectListInCurrentFolder = function()
              local out = {}
              for name in pairs(projects) do out[#out + 1] = name end
              return out
            end,
            CreateProject = function(self, name)          -- (as on Windows: other capitals are the same name)
              for have in pairs(projects) do if string.lower(have) == string.lower(name) then return nil end end
              projects[name] = true
              current = name
              log.made = name
              return project
            end,
            LoadProject = function(self, name)
              if not projects[name] then return nil end
              current = name
              log.loaded = name
              return project
            end}
-- fuscript keeps each chunk's globals apart: the stand-in goes into the shared table itself, and Resolve() (which
-- would reach a running Resolve) is replaced
rawset(_G, "resolve", {GetProjectManager = function() return pm end, OpenPage = function() return true end})
rawset(_G, "Resolve", function() return nil end)
rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])
-- as inside Resolve: no io and no dofile for the script (0.10.2: the first Lua version used io and stopped there)
local run, keep_io = dofile, io
rawset(_G, "io", nil)
rawset(_G, "dofile", nil)
run([==[{SCRIPT}]==])
for _ = 2, {RUNS} do run([==[{SCRIPT}]==]) end    -- a second click (the same project): nothing imported twice
rawset(_G, "io", keep_io)
print("RESULT\\t" .. tostring(rawget(_G, "EDITKARO_RESULT")))
for _, a in ipairs(log.appended) do
  print(table.concat({"APPEND", a.trackIndex, a.recordFrame, a.startFrame, a.endFrame, a.mediaType or 0}, "\\t"))
end
for _, m in ipairs(log.markers) do print(table.concat({"MARKER", m[1], m[2], m[3], m[4], m[5]}, "\\t")) end
print("NAMES\\t" .. tostring(log.names.video1) .. "\\t" .. tostring(log.names.audio1))
print("SETTING\\t" .. tostring(log.settings.timelineFrameRate))
print("DELETED\\t" .. tostring(log.deleted))
print("PROJECT\\t" .. tostring(log.made) .. "\\t" .. tostring(log.loaded) .. "\\t" .. tostring(current))
print("TIMELINES\\t" .. table.concat(log.timelines, "|") .. "\\t" .. tostring(log.duplicated) .. "\\t"
      .. tostring(log.current_timeline))
print("IMPORTED\\t" .. tostring(log.imported))
print("LINKED\\t" .. tostring(log.linked or 0))
print("VOLUMES\\t" .. tostring(log.volumes or ""))
print("SEQUENCES\\t" .. tostring(log.sequences or ""))
print("OFF\\t" .. tostring(log.off or ""))
for _, it in ipairs(placed) do print(table.concat({"PLACED", it.kind, it.track, it.start, it.length}, "\\t")) end
print("DELIVER\\t" .. tostring(log.format) .. "\\t" .. tostring(log.render.TargetDir) .. "\\t"
      .. tostring(log.render.CustomName) .. "\\t" .. tostring(log.render.SelectAllFrames))
"""


def find_fuscript():
    """Resolve's own Lua runner, where Resolve installs it (1.1.0: Windows and Mac too; the button's Lua tests were
    skipped on the owner's Windows computer, and the first real click stopped on something they would have shown)."""
    import os
    import shutil
    places = ['/opt/resolve/libs/Fusion/fuscript', '/opt/resolve/libs/Fusion/fuscript.bin',
              '/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fuscript',
              str(Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Blackmagic Design' / 'DaVinci Resolve'
                  / 'fuscript.exe')]
    return shutil.which('fuscript') or next((p for p in places if Path(p).exists()), None)


FUSCRIPT = find_fuscript()
LUA_BOTH = '["QuickTime"] = "mov", ["MP4"] = "mp4"'      # Windows / Mac: MP4 too
LUA_LINUX = '["QuickTime"] = "mov"'                         # the free Resolve on Linux: no MP4


class OneClickScript(unittest.TestCase):
    def test_builds_the_timeline_in_a_stand_in_resolve(self):
        from editkaro import resolve_build
        t = ResolveFiles().zoomed()
        t['markers'] = [{'frame': 30, 'color': 'purple', 'name': 'P3', 'note': 'add it', 'dur': 2.0}]
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(t, 'My video (EditKaro)', False)
        fake = FakeResolve()
        self.assertTrue(resolve_build.build(fake, plan))
        self.assertEqual(fake.settings['timelineFrameRate'], '25')
        v1 = [a for a in fake.appended if a['trackIndex'] == 1]
        self.assertEqual([a['recordFrame'] for a in v1], [0, 40, 80, 100])
        self.assertEqual(v1[1]['endFrame'] - v1[1]['startFrame'], 39)          # 40 frames, the end frame counted
        self.assertEqual(fake.deleted, [])
        self.assertEqual(fake.markers, [(30, 'Purple', 'P3', 'add it', 50)])
        self.assertEqual(fake.names[('video', 1)], 'You')
        # a Resolve that doesn't count the end frame: the first clip is measured, taken out and put in again
        FakeResolve.END_COUNTED = False
        try:
            fake = FakeResolve()
            self.assertTrue(resolve_build.build(fake, plan))
        finally:
            FakeResolve.END_COUNTED = True
        v1 = [a for a in fake.appended if a['trackIndex'] == 1]
        self.assertEqual([a['recordFrame'] for a in v1], [0, 0, 40, 80, 100])
        self.assertEqual(len(fake.deleted), 2)                                  # picture and sound of the first try
        self.assertEqual(v1[2]['endFrame'] - v1[2]['startFrame'], 40)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'edit.json'
            p.write_text(json.dumps(plan), encoding='utf-8')
            got, where = resolve_build.load_plan(str(p))
            self.assertEqual(got['name'], 'My video (EditKaro)')

    def test_the_lua_script_builds_exactly_as_the_python_one(self):
        """0.10.2: the owner's free Resolve 21.2 (Linux) lists no Python scripts: the one-click script is Lua. Run by
        Resolve's own LuaJIT (fuscript) against a stand-in Resolve, it must place every clip, marker and setting as
        the Python version does, also when Resolve doesn't count the end frame."""
        import subprocess
        fuscript = FUSCRIPT
        if not fuscript:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        from editkaro import resolve_build
        t = ResolveFiles().zoomed()
        t['markers'] = [{'frame': 30, 'color': 'purple', 'name': 'P3 "quoted"', 'note': 'add it\\nnow', 'dur': 2.0}]
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(t, 'My video (EditKaro)', False)
        for counted in (True, False):
            FakeResolve.END_COUNTED = counted
            try:
                fake = FakeResolve()
                resolve_build.build(fake, plan)
            finally:
                FakeResolve.END_COUNTED = True
            want = [(a['trackIndex'], a['recordFrame'], a['startFrame'], a['endFrame'], a.get('mediaType') or 0)
                    for a in fake.appended]
            with tempfile.TemporaryDirectory() as d:
                d = Path(d)
                (d / 'edit.setting').write_text(export.to_lua(plan) + '\n', encoding='utf-8')
                with mock.patch('editkaro.common.CACHE', d):          # its log goes to the test's folder
                    (d / 'EditKaro.lua').write_text(export.lua_script(), encoding='utf-8')
                (d / 'harness.lua').write_text(LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true' if counted else 'false')
                                               .replace('{PLAN}', str(d / 'edit.setting')).replace('{SCRIPT}', str(d / 'EditKaro.lua'))
                                               .replace('{RUNS}', '1').replace('{FORMATS}', LUA_BOTH))
                r = subprocess.run([fuscript, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
                log = (d / 'resolve-build.log').read_text(encoding='utf-8') if (d / 'resolve-build.log').exists() else ''
            lines = [ln.split('\t') for ln in r.stdout.splitlines() if '\t' in ln]
            got = [tuple(int(float(v)) for v in ln[1:]) for ln in lines if ln[0] == 'APPEND']
            self.assertEqual(got, want, r.stdout + r.stderr)
            self.assertIn(['RESULT', 'true'], lines)
            self.assertIn(['MARKER', '30', 'Purple', 'P3 "quoted"', 'add it\\nnow', '50'], lines)
            self.assertIn(['NAMES', 'You'], [ln[:2] for ln in lines])
            self.assertIn(['SETTING', '25'], lines)
            self.assertIn(['DELETED', '0' if counted else '2'], lines)
            self.assertIn('[EditKaro] built "v0 EditKaro - don\'t touch"', r.stdout)   # 0.11.0: EditKaro's timeline
            self.assertIn('built', log)                                               # the log file too
            self.assertIn("v0 EditKaro - don't touch", log)
            # as in the owner's Resolve: no way to read a file at all; the plan written inside the script is used
            with tempfile.TemporaryDirectory() as d:
                d = Path(d)
                with mock.patch('editkaro.common.CACHE', d):
                    (d / 'EditKaro.lua').write_text(export.lua_script(plan), encoding='utf-8')
                harness = (LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true' if counted else 'false')
                           .replace('rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])', 'rawset(_G, "bmd", nil)')
                           .replace('{SCRIPT}', str(d / 'EditKaro.lua')).replace('{RUNS}', '1')
                           .replace('{FORMATS}', LUA_BOTH))
                (d / 'harness.lua').write_text(harness)
                r = subprocess.run([fuscript, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
            lines = [ln.split('\t') for ln in r.stdout.splitlines() if '\t' in ln]
            self.assertEqual([tuple(int(float(v)) for v in ln[1:]) for ln in lines if ln[0] == 'APPEND'], want, r.stdout + r.stderr)
            self.assertIn('building from the plan inside this script', r.stdout)

    def _plan(self, d):
        from editkaro import handoff
        t = ResolveFiles().zoomed()
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(t, 'My video (EditKaro)', False)
        plan['project'] = 'my-video'
        plan['deliver'] = handoff.deliver(Path(d), 1920, 1080, 25.0, 60.0, free=10 ** 12)
        return plan

    def test_its_own_project_two_timelines_and_the_deliver_page(self):
        """0.11.0: the button makes a project named after the video (the one you had open is saved, not touched),
        builds "v0 EditKaro - don't touch", opens the copy "v1 my edit", and sets the Deliver page: an MP4 where Resolve
        makes one, else (the free Resolve on Linux) ProRes 422 LT for `final` to turn into the MP4. A second click
        opens the same project, imports nothing twice and adds "(2)" timelines."""
        from editkaro import resolve_build
        with tempfile.TemporaryDirectory() as d:
            plan = self._plan(d)
            fake = FakeResolve(current='Something else')
            self.assertTrue(resolve_build.build(fake, plan))
            self.assertEqual(fake.current, 'my-video')
            self.assertGreaterEqual(fake.saved, 1)
            self.assertEqual(fake.tl['my-video'], ["v0 EditKaro - don't touch", 'v1 my edit'])
            self.assertEqual(fake.current_timeline, 'v1 my edit')
            self.assertEqual(fake.format_codec, ('mp4', 'H264'))
            self.assertEqual(fake.render['TargetDir'], str((Path(d) / 'final').resolve()))
            self.assertEqual(fake.render['CustomName'], f'{Path(d).name}-final')
            self.assertTrue(fake.render['SelectAllFrames'])
            n = len(fake.imported)
            fake.current = 'Something else'                                       # later: another project open
            self.assertTrue(resolve_build.build(fake, plan))
            self.assertEqual(fake.current, 'my-video')                            # the same project again
            self.assertEqual(len(fake.imported), n)                               # nothing imported twice
            self.assertEqual(fake.tl['my-video'][2:], ["v0 EditKaro - don't touch (2)", 'v1 my edit (2)'])
            linux = FakeResolve(formats={'QuickTime': 'mov'})                     # the free Resolve on Linux
            self.assertTrue(resolve_build.build(linux, plan))
            self.assertEqual(linux.format_codec, ('mov', 'ProRes422LT'))

    def test_the_lua_button_does_the_same(self):
        fuscript = FUSCRIPT
        if not fuscript:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            plan = self._plan(d)
            for formats, want in ((LUA_BOTH, 'mp4/H264'), (LUA_LINUX, 'mov/ProRes422LT')):
                with mock.patch('editkaro.common.CACHE', d):
                    (d / 'EditKaro.lua').write_text(export.lua_script(plan), encoding='utf-8')
                harness = (LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true')
                           .replace('rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])', 'rawset(_G, "bmd", nil)')
                           .replace('{SCRIPT}', str(d / 'EditKaro.lua')).replace('{RUNS}', '2')
                           .replace('{FORMATS}', formats))
                (d / 'harness.lua').write_text(harness)
                r = subprocess.run([fuscript, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
                lines = {ln.split('\t')[0]: ln.split('\t')[1:] for ln in r.stdout.splitlines() if '\t' in ln}
                self.assertEqual(lines['PROJECT'][0], 'my-video', r.stdout + r.stderr)      # made on the first click
                self.assertEqual(lines['PROJECT'][2], 'my-video')
                self.assertEqual(lines['TIMELINES'][0], "v0 EditKaro - don't touch|v0 EditKaro - don't touch (2)")
                self.assertEqual(lines['TIMELINES'][1:], ['v1 my edit (2)', 'v1 my edit (2)'])
                self.assertEqual(lines['IMPORTED'], ['1'])                                  # one file, imported once
                self.assertEqual(lines['DELIVER'][0], want)
                self.assertEqual(lines['DELIVER'][1:], [str((d / 'final').resolve()), f'{d.name}-final', 'true'])

    def test_a_project_you_named_yourself_in_other_capitals(self):
        """EK-020: the owner's own project "Lanka-Review" was there; the button looked for the name in small letters,
        could neither make it (Windows: the same name) nor open it (Resolve: another name), and made "... 2" and "... 3"."""
        from editkaro import resolve_build
        with tempfile.TemporaryDirectory() as d:
            plan = self._plan(d)
            fake = FakeResolve(projects=('Untitled Project', 'My-Video'))
            for _ in range(2):
                self.assertTrue(resolve_build.build(fake, plan))
                self.assertEqual(fake.current, 'My-Video')
            self.assertEqual(fake.projects, ['Untitled Project', 'My-Video'])     # no "my-video 2"
            self.assertEqual(fake.tl['My-Video'][2:], ["v0 EditKaro - don't touch (2)", 'v1 my edit (2)'])
            if not FUSCRIPT:
                self.skipTest('no fuscript (DaVinci Resolve not installed here)')
            import subprocess
            d = Path(d)
            with mock.patch('editkaro.common.CACHE', d):
                (d / 'EditKaro.lua').write_text(export.lua_script(plan), encoding='utf-8')
            (d / 'harness.lua').write_text(
                LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true').replace('{SCRIPT}', str(d / 'EditKaro.lua'))
                .replace('rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])', 'rawset(_G, "bmd", nil)')
                .replace('{RUNS}', '2').replace('{FORMATS}', LUA_BOTH)
                .replace('{["Test project"] = true}', '{["Test project"] = true, ["My-Video"] = true}'))
            r = subprocess.run([FUSCRIPT, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
        lines = {ln.split('\t')[0]: ln.split('\t')[1:] for ln in r.stdout.splitlines() if '\t' in ln}
        self.assertEqual(lines['PROJECT'], ['nil', 'My-Video', 'My-Video'], r.stdout + r.stderr)
        self.assertEqual(lines['TIMELINES'][0], "v0 EditKaro - don't touch|v0 EditKaro - don't touch (2)")
        self.assertIn('opened your project "My-Video"', r.stdout)
        self.assertIn('building in the open project "My-Video"', r.stdout)
        # the quality: this Resolve can't be asked what it took, so it says what to look at
        self.assertIn('CHECK THE QUALITY YOURSELF', r.stdout)
        self.assertIn('Bitrate: 8000 Kb/s', r.stdout)
        self.assertIn('"Estimated File Size" there should then be about 60.0 MB', r.stdout)

    def test_a_resolve_that_says_which_quality_it_took(self):
        from editkaro import resolve_build
        with tempfile.TemporaryDirectory() as d:
            plan, fake = self._plan(d), FakeResolve()
            for answer, want in ((8000, 'Deliver page quality: 8000 Kb/s'), (0, 'check the quality yourself')):
                proj = fake.pm.GetCurrentProject()
                type(proj).GetRenderSettings = lambda self: {'VideoQuality': answer}
                with mock.patch.object(resolve_build, 'say') as said:
                    resolve_build.set_deliver(proj, plan['deliver'])
                self.assertTrue(any(want in c.args[0] for c in said.call_args_list), said.call_args_list)

    def test_the_log_is_written_the_way_this_resolve_can(self):
        """EK-020: plain Lua's io where it is there; else Fusion's writer, with / slashes when the path is refused."""
        import subprocess
        if not FUSCRIPT:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        src = (ROOT / 'editkaro' / 'resolve_build.lua').read_text(encoding='utf-8')
        body = src[src.index('local function write_log()'):src.index('local function read_table')]
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'io.lua').write_text(f'local LOG = [==[{d / "a.log"}]==]\nlocal said = {{}}\n{body}\nsay("one") say("two")', encoding='utf-8')
            (d / 'no-io.lua').write_text(
                'local LOG = [==[C:\\x\\b.log]==]\nlocal said = {}\nlocal io = nil\nlocal bmd = {writefile = function(p, t) '
                'print("WROTE " .. p .. " " .. #t.said) if string.find(p, "\\\\") then return false end return true end}\n'
                + body + '\nsay("one")', encoding='utf-8')
            a, b = [subprocess.run([FUSCRIPT, '-l', 'lua', str(d / f)], capture_output=True, text=True, timeout=60) for f in ('io.lua', 'no-io.lua')]
            text = (d / 'a.log').read_text(encoding='utf-8') if (d / 'a.log').exists() else a.stdout + a.stderr
        self.assertEqual([ln.split(' ', 1)[1] for ln in text.splitlines()], ['one', 'two'])
        self.assertIn('WROTE C:/x/b.log 1', b.stdout, b.stdout + b.stderr)

    def test_deliver_by_free_space(self):
        """The big export formats are offered only when they and the MP4 made from them fit; else the smallest, with
        a warning. The owner's video: 4:44 at 4K 60 fps with 17 GiB free (df's "17G") -> DNxHR LB, not ProRes 422 HQ
        (about 50 GB, Resolve's Quick Export choice on his Linux)."""
        from editkaro import handoff
        with tempfile.TemporaryDirectory() as d:
            dv = handoff.deliver(Path(d), 3840, 2160, 60.0, 284.0, free=17 * 2 ** 30)
            labels = [p['label'] for p in dv['prefer']]
            self.assertEqual(labels[:3], ['H.264 MP4', 'H.265 MP4', 'H.264 QuickTime'])
            self.assertEqual(labels[3:], ['DNxHR LB', 'ProRes 422 Proxy'])
            self.assertIsNone(dv['warning'])
            roomy = handoff.deliver(Path(d), 3840, 2160, 60.0, 284.0, free=200 * 10 ** 9)
            self.assertEqual([p['label'] for p in roomy['prefer']][3], 'ProRes 422 LT')
            with mock.patch.object(handoff.sys, 'platform', 'linux'):      # 2.1.0: the warning is for Linux only
                full = handoff.deliver(Path(d), 3840, 2160, 60.0, 284.0, free=5 * 10 ** 9)
            self.assertEqual([p['label'] for p in full['prefer']][3:], ['ProRes 422 Proxy'])
            self.assertIn('nearly full', full['warning'])
            self.assertTrue((Path(d) / 'final').is_dir())

    def test_script_is_installed_in_resolves_scripts_menu(self):
        """0.10.2: the Lua script in Utility (listed on every page); the Python copy older exports put in Edit goes."""
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(export, 'scripts_folder', side_effect=lambda page='Utility': Path(d) / page):
            (Path(d) / 'Edit').mkdir()
            old = Path(d) / 'Edit' / 'EditKaro.py'
            old.write_bytes((ROOT / 'editkaro' / 'resolve_build.py').read_bytes())
            dst = export.install_script()
            self.assertEqual(dst, Path(d) / 'Utility' / 'EditKaro.lua')
            self.assertEqual(dst.read_text(encoding='utf-8'), export.lua_script())
            self.assertNotIn('{{POINTER}}', dst.read_text(encoding='utf-8'))
            self.assertIn('resolve-latest.setting', dst.read_text(encoding='utf-8'))
            self.assertFalse(old.exists())
        with mock.patch.object(sys, 'platform', 'linux'), mock.patch.object(Path, 'home', return_value=Path('/home/u')):
            self.assertEqual(export.scripts_folder().as_posix(), '/home/u/.local/share/DaVinciResolve/Fusion/Scripts/Utility')
            self.assertEqual(export.scripts_folder('Edit').as_posix(), '/home/u/.local/share/DaVinciResolve/Fusion/Scripts/Edit')


class PreviewUpToDate(unittest.TestCase):
    def test_the_fingerprint_follows_what_was_laid(self):
        a = tl(2)
        a['tracks']['V3'] = [{'media': 't', 'rec_f': 10, 'len_f': 50}]
        b = json.loads(json.dumps(a))
        self.assertEqual(polish.polish_sig(a), polish.polish_sig(b))
        a['polish'] = {'built': 'later'}                                        # a rebuild alone changes nothing
        self.assertEqual(polish.polish_sig(a), polish.polish_sig(b))
        b['tracks']['V3'][0]['rec_f'] = 12                                      # a pop-up moved: the preview is old
        self.assertNotEqual(polish.polish_sig(a), polish.polish_sig(b))

    def test_other_words_on_a_graphic_make_it_old(self):
        """EK-020: the same graphic at the same time with other words: the preview, and his yes to the storyboard,
        belong to the old one."""
        a = tl(2)
        a['tracks']['V6'] = [{'media': 'gfx-G01', 'rec_f': 10, 'len_f': 50, 'id': 'G01'}]
        a['media']['gfx-G01'] = {'path': 'x/G01/frames.mov'}
        b = json.loads(json.dumps(a))
        b['media']['gfx-G01']['path'] = 'y/G01/frames.mov'                      # built before EK-020: nothing to tell
        self.assertEqual(polish.polish_sig(a), polish.polish_sig(b))
        a['media']['gfx-G01']['path'] = 'x/G01/frames-aaaaaaaa.mov'
        b['media']['gfx-G01']['path'] = 'x/G01/frames-bbbbbbbb.mov'
        self.assertNotEqual(polish.polish_sig(a), polish.polish_sig(b))


class NamedByContent(unittest.TestCase):
    def test_another_text_is_another_file(self):
        """EK-020: T01.png became T01-1a2b3c4d.png: other words, another name (as resolve/fit/ does), so Resolve and
        the picture caches never show the old one; the same words, the same name."""
        from editkaro.common import name_by_content
        with tempfile.TemporaryDirectory() as d:
            def pop_up(text):
                png = Path(d) / 'T01.png'
                polish.text_png(png, text, 320, 180)
                return name_by_content(png)
            a, b, again = pop_up('Hanuman'), pop_up('Ravan'), pop_up('Hanuman')
            self.assertRegex(a.name, r'^T01-[0-9a-f]{8}\.png$')
            self.assertNotEqual(a, b)
            self.assertEqual(a, again)
            self.assertEqual(sorted(Path(d).iterdir()), sorted([a, b]))


class BrandFont(unittest.TestCase):
    """brand/fonts/: your font on the pop-ups; Hindi text keeps a font that has its letters."""

    def test_your_font_when_it_has_the_letters(self):
        import shutil
        from editkaro import polish
        fonts = polish.ROOT / 'assets' / 'fonts'
        with tempfile.TemporaryDirectory() as d:
            brand = Path(d) / 'brand'
            (brand / 'fonts').mkdir(parents=True)
            with mock.patch.object(polish, 'folder', return_value=brand), \
                    mock.patch.object(polish, 'settings', return_value={}):
                self.assertIsNone(polish.brand_font())                            # empty: EditKaro's own fonts
                self.assertTrue(polish.font_for('Dune', 40).path.endswith('Montserrat-ExtraBold.ttf'))
                shutil.copy(fonts / 'Montserrat-ExtraBold.ttf', brand / 'fonts' / 'MyBrand-Regular.ttf')
                shutil.copy(fonts / 'Poppins-ExtraBold.ttf', brand / 'fonts' / 'MyBrand-Bold.ttf')
                self.assertEqual(polish.brand_font().name, 'MyBrand-Bold.ttf')    # the bold one first
                self.assertTrue(polish.font_for('Dune (2021)', 40).path.endswith('MyBrand-Bold.ttf'))
                (brand / 'fonts' / 'MyBrand-Bold.ttf').unlink()
                self.assertTrue(polish.font_for('Dune', 40).path.endswith('MyBrand-Regular.ttf'))
                self.assertTrue(polish.font_for('ड्यून', 40).path.endswith('Poppins-ExtraBold.ttf'))   # no Hindi letters
            with mock.patch.object(polish, 'settings', return_value={'brand_font': str(fonts / 'Poppins-ExtraBold.ttf')}):
                self.assertEqual(polish.brand_font().name, 'Poppins-ExtraBold.ttf')


class LinesAtFrameEdges(unittest.TestCase):
    def test_a_cut_snapped_a_millisecond_inside_a_kept_word(self):
        """A removal that starts right where a word ends: at 60 fps the piece ends 1.7 ms before the word's end. The
        line still has its clean times (before 0.9.1 it had None, and the storyboard's choices crashed)."""
        t = {'tracks': {'V1': [{'rec_in': 0.0, 'rec_range': [10.0, 20.748333]},
                               {'rec_in': 10.748333, 'rec_range': [21.9, 30.0]}]}}
        words = [{'w': 'connect', 's': 19.6, 'e': 20.2}, {'w': 'paenge', 's': 20.21, 'e': 20.75},
                 {'w': 'and', 's': 20.75, 'e': 21.89}, {'w': 'Like', 's': 22.0, 'e': 22.4}]
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'transcript').mkdir()
            (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
            (pdir / 'transcript' / 'sentences.json').write_text(json.dumps([{'n': 1, 'i0': 0, 'i1': 2},
                                                                            {'n': 2, 'i0': 3, 'i1': 3}]))
            _, rows = polish._lines(pdir, t)
        self.assertEqual([r[0]['n'] for r in rows], [1, 2])
        self.assertEqual([words[k]['w'] for k in rows[0][1]], ['connect', 'paenge'])      # 'and' was cut
        self.assertAlmostEqual(rows[0][2], 9.6, places=3)
        self.assertAlmostEqual(rows[0][3], 10.75, places=2)
        self.assertAlmostEqual(rows[1][2], 10.848333, places=3)
        # the same word in the captions and in the speech the music ducks under (before 0.9.1 it was left out)
        from editkaro import broll, captions
        self.assertEqual([w['w'] for _, _, w in captions.kept_words(t, words)], ['connect', 'paenge', 'Like'])
        spans = polish.speech_spans(words, t)                                            # one stretch: the gap at
        self.assertEqual(len(spans), 1)                                                   # the cut is 0.1 s
        self.assertAlmostEqual(spans[0][0], 9.6, places=3)
        self.assertAlmostEqual(spans[0][1], 11.248333, places=3)
        self.assertEqual(broll.word_span(t, words[2]), (None, None))                    # a cut word has no time
        a, b = broll.word_span(t, {'w': 'x', 's': 12.0, 'e': 12.004})                   # a very short word
        self.assertAlmostEqual(a, 2.0, places=3)
        self.assertAlmostEqual(b, 2.004, places=3)


class AnchorsOnTheKeptTake(unittest.TestCase):
    def test_a_line_with_a_cut_take_anchors_on_the_take_that_stays(self):
        """0.9.3, the owner's first own video: "That's what make- makes us human" (the stumble 'make' cut) and a line
        with two takes of "even Arun Govil ..." (the first cut): the first match won, lay in the cut part, and the
        zoom and the name were dropped without a word."""
        say = "That's what make makes us human even Arun Govil young tha jab usne even Arun Govil young the jab unhonne"
        words = [{'w': w, 's': 10.0 + k * 0.4, 'e': 10.3 + k * 0.4} for k, w in enumerate(say.split())]
        cut = {2, 6, 7, 8, 9, 10, 11, 12}                               # 'make' and the first take of the second line
        rng, a = [], None
        for k in range(len(words) + 1):                                 # pieces of the kept words, in clean time
            if k < len(words) and k not in cut:
                a = k if a is None else a
            elif a is not None:
                rng.append((words[a]['s'] - 0.05, words[k - 1]['e'] + 0.05))
                a = None
        v1, t = [], 0.0
        for s0, s1 in rng:
            v1.append({'rec_in': t, 'rec_range': [s0, s1]})
            t += s1 - s0
        tl = {'tracks': {'V1': v1}}
        lines = {'L1': {'n': 1, 'i0': 0, 'i1': 5}, 'L2': {'n': 2, 'i0': 6, 'i1': len(words) - 1}}
        got = polish._anchor({'line': 'L1', 'say': "That's what makes us human"}, words, lines, tl)
        self.assertEqual(got['words'], [0, 5])                         # a cut inside is fine: ends kept
        got = polish._anchor({'line': 'L2', 'say': 'Arun Govil'}, words, lines, tl)
        self.assertEqual(got['words'], [14, 15])                       # the kept take, not the first one (7-8)
        self.assertIsNone(polish._anchor({'line': 'L2', 'say': 'young tha jab usne'}, words, lines, tl))
        with tempfile.TemporaryDirectory() as d:                       # ... and check() says it was skipped
            pdir = Path(d)
            (pdir / 'transcript').mkdir()
            (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
            (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(list(lines.values())))
            (pdir / 'timeline.json').write_text(json.dumps(tl))
            (pdir / 'polish.json').write_text(json.dumps({'zooms': [{'anchor': {'line': 'L2', 'say': 'young tha jab usne'}}]}))
            with mock.patch.object(polish, 'sound_catalog', return_value=[]), \
                    mock.patch.object(polish, 'music_tracks', return_value={}):
                _, problems, notes = polish.check(pdir, quiet=True)
        self.assertEqual(problems, [])
        self.assertTrue(any('was cut out of the clean video: skipped' in n for n in notes), notes)


class KindOfVideo(unittest.TestCase):
    """The playbook's kind of video decides whether the style card applies (the movie-review card: reviews and
    commentary only); a project with no kind set behaves as before."""

    def test_card_fits_and_the_input_lines(self):
        from editkaro import broll, common
        self.assertTrue(common.card_fits('movie-review', None))
        self.assertTrue(common.card_fits('movie-review', 'review'))
        self.assertFalse(common.card_fits('movie-review', 'vlog'))
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'project.json').write_text(json.dumps({'name': 'x'}))
            self.assertIsNone(common.genre_of(pdir))
            self.assertIn('not set. Decide it', common.kind_line(pdir))
            (pdir / 'project.json').write_text(json.dumps({'name': 'x', 'genre': 'tutorial'}))
            self.assertEqual(common.kind_line(pdir), 'KIND OF VIDEO: tutorial. Follow data/editing-playbook.md: '
                                                     '"Universal" and "tutorial".')
            line, card = broll.style_lines('movie-review', 'tutorial')
            self.assertIn('no style card for tutorial videos', line)
            self.assertEqual(card, {})
            with mock.patch.object(polish, 'settings', return_value={'style': 'movie-review'}):
                self.assertEqual(polish.card(pdir), ({}, 'tutorial (no style card)'))
            (pdir / 'project.json').write_text(json.dumps({'name': 'x', 'genre': 'not-a-kind'}))
            self.assertIsNone(common.genre_of(pdir))                            # only the playbook's kinds count

    def test_every_kind_has_its_playbook_section(self):
        from editkaro import common
        text = common.PLAYBOOK.read_text(encoding='utf-8')
        for g in common.GENRES:
            self.assertIn(f'\n## {g}', text, g)
            self.assertIn(f'`{g}`', text, g)                                    # and a row in "Which kind of video"


class StyleCheck(unittest.TestCase):
    def test_measures_on_a_hand_made_timeline(self):
        t = tl(4)                                                               # 16 s
        t['tracks']['V2'] = [{'media': 'b', 'rec_f': 50, 'len_f': 50, 'layout': 'full', 'plan': 'P1'},
                             {'media': 'b', 'rec_f': 200, 'len_f': 25, 'layout': 'side', 'plan': 'P2'}]
        t['tracks']['V3'] = [{'media': 't'}] * 2
        t['zooms'] = [{'f0': 120, 'f1': 150, 'scale': 1.2, 'kind': 'punch'}, {'f0': 150, 'f1': 170, 'scale': 1.2, 'kind': 'punch'}]
        items = [{'id': 'P1', 'type': 'broll', 'priority': 1}, {'id': 'P9', 'type': 'broll', 'priority': 1},
                 {'id': 'K1', 'type': 'keep_face', 'at': 1.0, 'dur': 3.0}]
        m = polish.measure(t, items)
        self.assertAlmostEqual(m['face_share'], 14 / 16)                       # the side picture leaves the face
        self.assertAlmostEqual(m['punch_ins_per_min'], 1 / (16 / 60))          # one punch-in split at a cut is one
        self.assertAlmostEqual(m['text_per_min'], 2 / (16 / 60))
        self.assertEqual(m['named_shown'], (1, 2))
        self.assertEqual(m['longest_face'], (4.0, 16.0))
        self.assertEqual(m['keep_face_s'], 3.0)                                 # chosen by you: not against the target


if __name__ == '__main__':
    unittest.main()
