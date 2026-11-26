"""0.10.0: voice cleanup (a noisy recording's voice cleaned with DPDFNet). No model, no internet: the model's run is
replaced by a stand-in; the slicing maths, the measuring, the choice of sound file and the edit copy are real."""
import json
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

from editkaro import voice  # noqa: E402


def project(d, noisy_first=True):
    """Two recordings of made-up speech (a tone in bursts): the first with loud background noise, the second clean."""
    import soundfile as sf
    pdir = Path(d)
    (pdir / 'transcript').mkdir(parents=True)
    sr, rng = 16000, np.random.default_rng(3)
    words, parts, offset = [], [], 0.0
    for k, noise in enumerate((0.12 if noisy_first else 0.0, 0.0)):
        n = 20 * sr
        t = np.arange(n) / sr
        x = noise * rng.standard_normal(n)
        for j in range(25):                                   # 25 words of 0.4 s, 0.4 s apart
            a = 0.5 + j * 0.8
            x[int(a * sr):int((a + 0.4) * sr)] += 0.3 * np.sin(2 * np.pi * 220 * t[int(a * sr):int((a + 0.4) * sr)])
            words.append({'w': f'w{j}', 's': round(offset + a, 3), 'e': round(offset + a + 0.4, 3)})
        parts.append(x)
        offset += 20.0
    sf.write(str(pdir / 'audio16k.wav'), np.concatenate(parts).astype(np.float32), sr)
    (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
    (pdir / 'project.json').write_text(json.dumps({'sources': [
        {'path': str(pdir / 'a.mp4'), 'duration': 20.0, 'offset': 0.0},
        {'path': str(pdir / 'b.mp4'), 'duration': 20.0, 'offset': 20.0}]}))
    return pdir


class Measuring(unittest.TestCase):
    def test_the_noisy_recording_is_found_and_the_clean_one_left(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d)
            with mock.patch.object(voice, 'settings', return_value={}):
                m = voice.measure(pdir)
        self.assertTrue(m[0]['noisy'])
        self.assertLess(m[0]['margin_db'], 15)
        self.assertFalse(m[1]['noisy'])
        self.assertGreater(m[1]['margin_db'], 30)


class Slicing(unittest.TestCase):
    def test_stft_and_back_give_the_sound_again(self):
        """The same slicing as Ceva's package (librosa's stft / istft, a Vorbis window, half overlap)."""
        x = np.random.default_rng(1).standard_normal(48000).astype(np.float32)
        n = 960
        w = voice.vorbis_window(n)
        self.assertTrue(np.allclose(w[:n // 2] ** 2 + w[n // 2:] ** 2, 1.0, atol=1e-6))   # it adds up to one
        y = voice.istft(voice.stft(x, n, n // 2, w), n, n // 2, w)
        self.assertLess(np.abs(y[:len(x)] - x[:len(y)]).max(), 1e-4)


class WhichSound(unittest.TestCase):
    def test_render_and_the_copies_take_the_cleaned_voice(self):
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'voice').mkdir()
            wav = pdir / 'voice' / 'part-01.wav'
            sf.write(str(wav), np.zeros(4800, np.float32), 48000)
            (pdir / 'voice' / 'voice.json').write_text(json.dumps({'/x/a.mp4': {'wav': str(wav)}}))
            raw = {'path': '/x/a.mp4', 'kind': 'raw'}
            with mock.patch.object(voice, 'settings', return_value={}):
                self.assertEqual(voice.sound_of(pdir, raw), str(wav))
                self.assertEqual(voice.sound_of(pdir, {'path': '/x/b.mp4', 'kind': 'raw'}), '/x/b.mp4')
                self.assertEqual(voice.sound_of(pdir, {'path': '/x/a.mp4', 'kind': 'asset'}), '/x/a.mp4')  # B-roll: never
            with mock.patch.object(voice, 'settings', return_value={'voice_clean': 'off'}):
                self.assertEqual(voice.sound_of(pdir, raw), '/x/a.mp4')                                   # the way back

    def test_cleaning_only_what_is_noisy_and_only_once(self):
        calls = []

        def fake_denoise(x, limit=None, quiet=True):
            calls.append(len(x))
            return np.asarray(x) * 0.5

        with tempfile.TemporaryDirectory() as d:
            pdir = project(d)
            for f in ('a.mp4', 'b.mp4'):
                (pdir / f).write_bytes(b'x')
            fake_read = lambda path, track=None: np.full(48000 * 20, 0.1, np.float32)          # noqa: E731
            with mock.patch.object(voice, 'settings', return_value={}), \
                    mock.patch.object(voice, 'denoise', fake_denoise), mock.patch.object(voice, '_read_48k', fake_read):
                done = voice.prepare(pdir, quiet=True)
                self.assertEqual(list(done), [str(pdir / 'a.mp4')])           # the noisy one only
                self.assertEqual(len(calls), 1)
                voice.prepare(pdir, quiet=True)
                self.assertEqual(len(calls), 1)                               # cached
                import soundfile as sf
                y, _ = sf.read(done[str(pdir / 'a.mp4')])
                self.assertAlmostEqual(float(np.abs(y).max()), 0.1 * 2, places=3)   # back to the voice's own level, +6 dB
            with mock.patch.object(voice, 'settings', return_value={'voice_clean': 'off'}), \
                    mock.patch.object(voice, 'denoise', fake_denoise):
                self.assertEqual(voice.prepare(pdir, quiet=True), {})


@unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
class EditCopySound(unittest.TestCase):
    def test_an_edit_copy_carries_the_cleaned_voice(self):
        from fractions import Fraction
        import soundfile as sf
        from editkaro import export
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / 'raw.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=3', '-f', 'lavfi',
                            '-i', 'sine=f=1000:sample_rate=48000:d=3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                            str(src)], check=True)
            wav = d / 'clean.wav'
            t = np.arange(48000 * 3) / 48000
            sf.write(str(wav), (0.3 * np.sin(2 * np.pi * 300 * t)).astype(np.float32), 48000, subtype='FLOAT')
            out = d / 'copy.mov'
            export.encode_copy(src, out, 'dnxhr_lb', Fraction(25), t0=1.0, dur=1.0, sound=wav)
            r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(out), '-ac', '1', '-f', 'f32le', '-'], capture_output=True)
            y = np.frombuffer(r.stdout, np.float32)
            spec = np.abs(np.fft.rfft(y[:48000]))
            self.assertAlmostEqual(np.argmax(spec) * 48000 / len(y[:48000]), 300, delta=5)   # the cleaned voice, not the 1 kHz

    def test_the_cleaned_voice_is_not_late_in_the_copy(self):
        """0.14.1: the limiter's 5 ms look-ahead is taken back out (latency=1): a click at 1.5 s of the cleaned voice is
        at 0.5 s of a copy that starts at 1.0 s, not 5 ms later; the whole stretch is still there."""
        from fractions import Fraction
        import soundfile as sf
        from editkaro import export
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / 'raw.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=3', '-f', 'lavfi',
                            '-i', 'anullsrc=r=48000:cl=mono', '-t', '3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', str(src)], check=True)
            wav = d / 'clean.wav'
            x = np.zeros(48000 * 3, np.float32)
            x[72000:72048] = 0.8                                # a 1 ms click at 1.5 s
            sf.write(str(wav), x, 48000, subtype='FLOAT')
            out = d / 'copy.mov'
            export.encode_copy(src, out, 'dnxhr_lb', Fraction(25), t0=1.0, dur=1.0, sound=wav)
            r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(out), '-ac', '1', '-f', 'f32le', '-'], capture_output=True)
            y = np.frombuffer(r.stdout, np.float32)
            at = int(np.argmax(np.abs(y)))
            self.assertLessEqual(abs(at - 24000), 48, f'the click is {(at - 24000) / 48:.1f} ms off')   # within 1 ms
            self.assertGreaterEqual(len(y), 48000 - 48)                                              # nothing lost


if __name__ == '__main__':
    unittest.main()
