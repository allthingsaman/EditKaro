"""EK-029, two recordings of the same moment: lined up by their sound, cut together, never guessed. The sounds here are made up (bursts
of noise in changing pitches, as syllables are), so the right answer is known to the sample."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import alongside as al
from editkaro import export, voice
from editkaro.common import save_json

SR = al.SR
FFMPEG = shutil.which('ffmpeg')


def talk(seconds, seed):
    """Made-up talk: every 0.12-0.3 s another mix of pitches, with small pauses."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    f = np.fft.rfftfreq(1 << 16, 1 / SR)
    noises = []
    for lo, hi in ((150, 400), (400, 900), (900, 1800), (1800, 3500), (3500, 6500)):
        spec = np.where((f > lo) & (f < hi), 1.0, 0.0) * np.exp(2j * np.pi * rng.random(len(f)))
        x = np.fft.irfft(spec)
        noises.append(np.resize((x / x.std()).astype(np.float32), n))
    out, k = np.zeros(n, np.float32), 0
    while k < n:
        m = int(rng.uniform(0.12, 0.3) * SR)
        if rng.random() > 0.18:
            env = np.hanning(m)[:max(0, min(m, n - k))].astype(np.float32)
            for x, g in zip(noises, rng.random(5) ** 2):
                out[k:k + len(env)] += x[k:k + len(env)] * env * np.float32(g * 0.12)
        k += m
    return out


def heard_by_other(x, shift, speed=1.0, seconds=None, noise=0.0, seed=1):
    """The same talk as a second recorder heard it: started `shift` s later, its clock `speed` as fast, softer, with some echo."""
    n = int((seconds or (len(x) / SR - max(0.0, shift)) * speed) * SR)
    y = al.in_time(x, {'shift': -shift * speed, 'speed': 1 / speed}, 0, n)
    echo = np.zeros_like(y)
    echo[400:] = y[:-400] * 0.4
    y = np.convolve(y + echo, np.ones(4) / 4, 'same').astype(np.float32) * 0.3
    return y + np.random.default_rng(seed).normal(0, noise, n).astype(np.float32) if noise else y


class LiningUp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = talk(100, 3)

    def near(self, got, shift, speed=1.0, length=100.0):
        for t in (max(0.0, shift), length):                         # at both ends within a few thousandths of a second
            self.assertLess(abs(al.second_at(got, t) - (t - shift) * speed), 0.005)
        self.assertEqual([c['where'] for c in got['checked']], ['start', 'middle', 'end'])
        self.assertTrue(all(abs(c['off_ms']) < 10 for c in got['checked']))

    def test_started_a_little_later(self):
        self.near(al.line_up(self.x, heard_by_other(self.x, 0.4), 30), 0.4)

    def test_started_before_the_camera(self):
        self.near(al.line_up(self.x[int(7.3 * SR):], self.x, 30), -7.3, length=92.7)

    def test_noise_on_one_of_them(self):
        loud = float(np.sqrt(np.mean(self.x ** 2))) * 0.3           # (as loud as the voice there)
        self.near(al.line_up(self.x, heard_by_other(self.x, 5.0, noise=loud), 30), 5.0)

    def test_minutes_apart_and_a_slow_clock(self):
        x = talk(720, 5)
        self.near(al.line_up(x, heard_by_other(x, 660.0, seconds=55), 30), 660.0, length=715)
        x = x[:480 * SR]
        self.near(al.line_up(x, heard_by_other(x, 90.0, seconds=200), 30), 90.0, length=290)
        got = al.line_up(x, heard_by_other(x, 12.0, 1 - 1e-4), 30)              # 0.01 % slower: 47 thousandths after 8 minutes
        self.near(got, 12.0, 1 - 1e-4, 480)
        self.assertAlmostEqual(got['speed'], 1 - 1e-4, places=6)
        self.assertIn('slow by 0.36 s in an hour', ' '.join(al.pair_words(got)))

    def test_two_that_do_not_belong_together_are_refused(self):
        for other in (talk(80, 77), np.random.default_rng(2).normal(0, 0.05, 60 * SR).astype(np.float32)):
            with self.assertRaises(al.NoMatch):
                al.line_up(self.x, other, 30)

    def test_no_sound_or_too_short(self):
        with self.assertRaisesRegex(al.NoMatch, 'silent'):
            al.line_up(self.x, np.zeros(60 * SR, np.float32), 30)
        with self.assertRaisesRegex(al.NoMatch, '8 seconds'):
            al.line_up(self.x, self.x[:4 * SR], 30)

    def test_one_of_them_stopped_for_a_moment(self):
        """Most of it fits, and still it is not one line: said, with the moment, never averaged away."""
        x = talk(240, 8)
        y = heard_by_other(x, 5.0)
        with self.assertRaisesRegex(al.NoMatch, 'stopped for a moment'):
            al.line_up(x, np.concatenate([y[:150 * SR], y[151 * SR:]]), 30)

    def test_a_moment_he_gives(self):
        """His moment is right to half a second; the sound makes it exact, and only looks around it."""
        got = al.line_up(self.x, heard_by_other(self.x, 20.0), 30, same=[(42.4, 22.0)])
        self.near(got, 20.0)
        self.assertIn('the moment you gave', got['how'])
        got = al.line_up(self.x, np.zeros(60 * SR, np.float32), 30, same=[(42.0, 12.0)])      # no sound: his word counts
        self.assertEqual((got['shift'], got['speed'], got['checked']), (30.0, 1.0, []))
        with self.assertRaisesRegex(al.NoMatch, 'not the same distance apart'):
            al.line_up(self.x, self.x, 30, same=[(10.0, 5.0), (90.0, 80.0)])

    def test_the_moment_as_he_writes_it(self):
        self.assertEqual(al.moments('0:42=0:12, 10:00=9:30.5'), [(42.0, 12.0), (600.0, 570.5)])


class WhoseSound(unittest.TestCase):
    def test_a_microphone_each_or_one_room(self):
        a, b = talk(60, 1), talk(60, 2)
        turn = (np.arange(60 * SR) // (5 * SR)) % 2 == 0
        first, second = np.where(turn, a, b * 0.1), np.where(turn, a * 0.1, b)
        same = {'shift': 0.0, 'speed': 1.0}
        self.assertGreater(al.microphones(first, second, same)['apart_db'], al.FAR_DB)
        room = np.where(turn, a, b).astype(np.float32)
        self.assertLess(al.microphones(room, heard_by_other(room, 0.0), same)['apart_db'], al.FAR_DB)

    def test_the_second_sound_in_the_first_ones_time(self):
        """Its clock runs apart: every sample lands where the first recording has it."""
        t = np.arange(20 * SR) / SR
        x = np.sin(2 * np.pi * 300 * t).astype(np.float32)
        got = {'shift': 2.0, 'speed': 1.0005}
        y = al.in_time(x, got, 0, 15 * SR)
        want = np.sin(2 * np.pi * 300 * (np.arange(15 * SR) / SR - 2.0) * 1.0005)
        self.assertLess(float(np.abs(y[3 * SR:] - want[3 * SR:]).max()), 0.01)
        self.assertEqual(float(np.abs(y[:2 * SR - 20]).max()), 0.0)


def timeline(pieces, fps='30/1', together=None, second=100.0):
    """A small cut: pieces [(from, frames)] of the camera, the second recording beside it."""
    at, v1 = 0, []
    for a, n in pieces:
        v1.append({'media': 'm1', 'src_in': a, 'src_out': a + n / 30, 'rec_f': at, 'len_f': n, 'rec_in': at / 30})
        at += n
    tl = {'version': 1, 'fps': fps, 'width': 1920, 'height': 1080, 'markers': [], 'removed': [], 'frames': at, 'duration': at / 30,
          'media': {'m1': {'path': 'C:/v/camera.mp4', 'kind': 'raw', 'fps': '30/1', 'duration': 200.0, 'width': 1920, 'height': 1080}},
          'tracks': {'V1': v1, 'V2': [], 'V3': [], 'A1': [dict(i) for i in v1], 'A2': [], 'A3': []}}
    tog = {'kind': 'tutorial', 'shift': 3.0, 'speed': 1.0, 'second': {
        'path': 'C:/v/screen.mp4', 'name': 'screen.mp4', 'fps': '60/1', 'duration': second, 'width': 2560, 'height': 1440,
        'audio_tracks': 1}, **(together or {})}
    return al.lay(Path('C:/no/project'), {'sources': [{'path': 'C:/v/camera.mp4'}], 'together': tog}, tl), tog


class CutTogether(unittest.TestCase):
    def test_every_piece_takes_the_same_stretch(self):
        tl, tog = timeline([(10.0, 90), (20.5, 60), (40.0, 30)])
        for it, o in zip(tl['tracks']['V1'], tl['tracks']['O1']):
            self.assertEqual((it['rec_f'], it['len_f']), (o['rec_f'], o['len_f']))
            self.assertAlmostEqual(o['src_in'], it['src_in'] - 3.0, places=5)
        self.assertEqual(len(tl['tracks']['OA']), 3)
        self.assertTrue(all(o['enabled'] is False for o in tl['tracks']['O1'] + tl['tracks']['OA']))

    def test_where_it_does_not_run(self):
        """It started late and stopped early: there is only the camera there."""
        tl, _ = timeline([(1.0, 90), (100.0, 150)], second=100.0)
        a, b = tl['tracks']['O1']
        self.assertEqual((a['rec_f'], a['len_f'], a['src_in']), (60, 30, 0.0))
        self.assertEqual((b['rec_f'], b['len_f']), (90, 90))

    def test_a_clock_that_runs_apart_never_adds_up(self):
        """One long clip of 100 s, 0.1 % fast: three pictures by its end; it is cut so that no part is off by more than half."""
        tl, tog = timeline([(10.0, 3000)], together={'speed': 1.001}, second=150.0)
        self.assertGreater(len(tl['tracks']['O1']), 5)
        self.assertEqual(sum(o['len_f'] for o in tl['tracks']['O1']), 3000)
        for o in tl['tracks']['O1']:
            end = o['rec_f'] + o['len_f']
            self.assertLessEqual(abs(o['src_out'] - al.second_at(tog, 10.0 + end / 30)), 0.5 / 30 + 1e-6)

    def test_the_tracks_in_resolve(self):
        tl, _ = timeline([(10.0, 90), (20.5, 60)])
        tl['tracks']['V2'] = [{'media': 'b', 'src_in': 0, 'src_out': 1, 'rec_f': 0, 'len_f': 30}]
        tl['media']['b'] = {'path': 'C:/v/b.mp4', 'fps': '30/1', 'duration': 5.0, 'kind': 'broll'}
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(tl, 'x', False)
            xml = export.fcp7_xml(tl, 'x', False)
        self.assertEqual(plan['video_names'], ['Your camera', 'Your screen', 'You, in the corner', 'B-roll'])
        self.assertEqual(plan['audio_names'], ['Voice', 'Sound of your screen (off)'])
        self.assertEqual(plan['audio_off'], [2])
        two = [c for c in plan['clips'] if c['path'].endswith('screen.mp4')]
        self.assertEqual({(c['track_kind'], c['track']) for c in two}, {('video', 2), ('audio', 2)})
        self.assertTrue(all(c['off'] for c in two))
        self.assertEqual(next(c['start'] for c in two if c['track_kind'] == 'video'), 420)      # 7.0 s at its own 60 pictures a second
        self.assertEqual(next(c['track'] for c in plan['clips'] if c['path'].endswith('b.mp4')), 4)
        self.assertEqual(xml.count('<enabled>FALSE</enabled>'), 4)
        try:
            import opentimelineio as otio
        except ImportError:
            return
        t = export.otio_timeline(tl, 'x', False)
        names = [tr.name for tr in t.tracks]
        self.assertEqual(names, ['V1', 'O1', 'V2', 'A1', 'OA'])
        self.assertTrue(all(not c.enabled for c in t.tracks[1] if isinstance(c, otio.schema.Clip)))

    def test_the_button_switches_the_other_view_off(self):
        """Both versions of the one-click script, in a made-up Resolve: every clip of the second recording is placed, switched off."""
        from editkaro import resolve_build
        from tests.test_polish import FUSCRIPT, LUA_BOTH, LUA_FAKE_RESOLVE, FakeResolve
        tl, _ = timeline([(10.0, 90), (20.5, 60)])
        tl['media']['o1']['fps'] = '30/1'                           # (the made-up Resolve counts every file's pictures alike)
        with mock.patch.object(export, 'has_sound', return_value=True), tempfile.TemporaryDirectory() as d:
            for m in tl['media'].values():
                m['path'] = str(Path(d) / Path(m['path']).name)
                Path(m['path']).write_bytes(b'x')
            plan = export.resolve_plan(tl, 'x', False)
            fake = FakeResolve()
            self.assertTrue(resolve_build.build(fake, plan))
            off = [(i.kind, i.track) for i in fake.placed if getattr(i, 'enabled', True) is False]
            self.assertEqual(sorted(off), [('audio', 2)] * 2 + [('video', 2)] * 2)
            self.assertEqual(fake.track_on, {('audio', 2): False})
            if not FUSCRIPT:
                return
            d = Path(d)
            (d / 'edit.setting').write_text(export.to_lua(plan) + '\n', encoding='utf-8')
            with mock.patch('editkaro.common.CACHE', d):
                (d / 'EditKaro.lua').write_text(export.lua_script(), encoding='utf-8')
            (d / 'harness.lua').write_text(LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true').replace('{PLAN}', str(d / 'edit.setting'))
                                           .replace('{SCRIPT}', str(d / 'EditKaro.lua')).replace('{RUNS}', '1').replace('{FORMATS}', LUA_BOTH))
            r = subprocess.run([FUSCRIPT, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True, timeout=60)
            off = next((ln.split('\t')[1] for ln in r.stdout.splitlines() if ln.startswith('OFF')), '')
            self.assertEqual(sorted(off.split()), ['audio2:0', 'audio2:90', 'track-audio2', 'video2:0', 'video2:90'], r.stdout + r.stderr)

    def test_one_recording_stays_as_it_was(self):
        tl, _ = timeline([(10.0, 90)])
        for k in ('O1', 'OA'):
            tl['tracks'].pop(k)
        tl.pop('together')
        self.assertEqual([r[:2] for r in export.lanes(tl, 'video')], [('V1', 1), ('V2', 2), ('V3', 3), ('V4', 4), ('V5', 5), ('V6', 6)])
        self.assertEqual([r[2] for r in export.lanes(tl, 'audio')], ['Voice', 'Music', 'Sound effects'])
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(tl, 'x', False)
        self.assertNotIn('audio_off', plan)

    def test_the_better_sound_reaches_the_voice_track(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / 'together.wav'
            wav.write_bytes(b'x')
            m = {'path': 'C:/v/camera.mp4', 'kind': 'raw', 'sound': str(wav)}
            self.assertEqual(voice.sound_of(Path(d), m), str(wav))
            self.assertEqual(voice.sound_of(Path(d), {'path': 'C:/v/screen.mp4', 'kind': 'beside'}), 'C:/v/screen.mp4')


@unittest.skipUnless(FFMPEG, 'needs ffmpeg')
class TheCommand(unittest.TestCase):
    """`pair` as he runs it, on two small files made here."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='editkaro-pair-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def video(self, name, x, size='320x180', colour='red'):
        import soundfile as sf
        wav, out = self.tmp / (name + '.wav'), self.tmp / (name + '.mp4')
        sf.write(str(wav), x, SR)
        subprocess.run([FFMPEG, '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c={colour}:s={size}:r=30:d={len(x) / SR}', '-i', str(wav),
                        '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(out)], check=True)
        return str(out)

    def pair(self, *args):
        from editkaro.common import ROOT
        env = dict(os.environ, EDITKARO_OUTPUT=str(self.tmp / 'out'), EDITKARO_NO_RESOLVE_INSTALL='1', PYTHONUTF8='1')
        return subprocess.run([sys.executable, '-m', 'editkaro.alongside', *args], cwd=ROOT, env=env, capture_output=True, text=True,
                              encoding='utf-8', errors='replace')

    def test_two_files_to_one_project(self):
        x = talk(40, 11)
        cam, scr = self.video('camera', x), self.video('my screen', heard_by_other(x, 2.5), '640x360', 'blue')
        r = self.pair(cam, scr, '--name', 'ram', '--kind', 'tutorial', '--no-transcribe')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pj = json.loads((self.tmp / 'out' / 'ram' / 'project.json').read_text(encoding='utf-8'))
        self.assertEqual((pj['genre'], pj['together']['kind']), ('tutorial', 'tutorial'))
        self.assertAlmostEqual(pj['together']['shift'], 2.5, delta=0.03)              # (the two sound encoders start a hair apart)
        self.assertIn('starts 2.', r.stdout)
        r = self.pair('ram', '--sound', 'second', '--no-transcribe')                  # the other one's sound, in the camera's time
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        import soundfile as sf
        a, sr = sf.read(str(self.tmp / 'out' / 'ram' / 'audio16k.wav'))
        n = min(len(a), len(x))
        lag = al.exact(x[:n], a[:n].astype(np.float32), 10.0, 10.0)
        self.assertLess(abs(lag), 0.03)
        self.assertEqual(self.pair('ram', '--alone').returncode, 0)
        pj = json.loads((self.tmp / 'out' / 'ram' / 'project.json').read_text(encoding='utf-8'))
        self.assertNotIn('together', pj)
        self.assertNotIn('sound', pj['sources'][0])

    def test_two_strangers_are_refused_with_a_question(self):
        cam, scr = self.video('camera', talk(30, 21)), self.video('other', talk(30, 22), colour='blue')
        r = self.pair(cam, scr, '--name', 'sita', '--kind', 'tutorial', '--no-transcribe')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('Nothing is guessed', r.stdout)
        self.assertIn('--same "0:42=0:12"', r.stdout)
        pj = json.loads((self.tmp / 'out' / 'sita' / 'project.json').read_text(encoding='utf-8'))
        self.assertIsNone(al.together(pj))
        r = self.pair('sita', '--same', '0:10=0:08', '--no-transcribe')               # his word counts
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pj = json.loads((self.tmp / 'out' / 'sita' / 'project.json').read_text(encoding='utf-8'))
        self.assertEqual(pj['together']['shift'], 2.0)


if __name__ == '__main__':
    unittest.main()
