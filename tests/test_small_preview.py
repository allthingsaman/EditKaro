"""EK-041: a small preview (854x480 is not exactly 16:9) of a video with an opening: the pieces' pixels differ by a hair, and are still joined."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from editkaro import preview
from editkaro.common import probe

ENC = ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '30']


def made(path, s, sar, colour):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color={colour}:s=854x480:r=30:d={s}', '-f', 'lavfi', '-i', f'anullsrc=r=48000:cl=stereo:d={s}', '-vf',
                    f'setsar={sar}:max=10000', '-shortest', *ENC, '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(path)], check=True)
    return path


class SmallPreview(unittest.TestCase):
    def test_opening_and_ending_are_joined_whatever_the_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            video, tv = made(d / 'video.mp4', 1.0, '2560/2559', 'red'), made(d / 'tv.mp4', 0.4, '1/1', 'blue')
            t = {'fps': '30/1', 'width': 854, 'height': 480, 'frames': 30, 'tracks': {'V1': []}, 'media': {'out': {'path': str(tv)}},
                 'cold_open': {'t0': 0.2, 't1': 0.6, 'f0': 6, 'f1': 18, 'break': {'path': str(tv)}}, 'outro': {'media': 'out', 'src_out': 0.4}}
            self.assertAlmostEqual(float(probe(str(preview.add_cold_open(video, t, ENC, d)))['duration']), 1.8, delta=0.12)
            self.assertAlmostEqual(float(probe(str(preview.add_outro(video, t, ENC, d)))['duration']), 1.4, delta=0.12)

    def test_a_picture_made_for_the_full_size_is_made_small_too(self):
        """A see-through full HD picture, white in its right half only: in the small preview the right half is white, the left stays."""
        import cv2
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            video = made(d / 'video.mp4', 1.0, '2560/2559', 'red')
            im = Image.new('RGBA', (1920, 1080), (0, 0, 0, 0))
            im.paste((255, 255, 255, 255), (960, 0, 1920, 1080))
            im.save(d / 'half.png')
            t = {'fps': '30/1', 'width': 1920, 'height': 1080, 'frames': 30, 'markers': [], 'media': {'g': {'path': str(d / 'half.png'), 'kind': 'still'}},
                 'tracks': {'V1': [], 'V6': [{'media': 'g', 'rec_f': 0, 'len_f': 30, 'src_in': 0}]}}
            out = preview._overlaid(video, t, preview.overlays(t, d), ENC, d, True)
            cap = cv2.VideoCapture(str(out))
            cap.set(1, 15)
            ok, f = cap.read()
            cap.release()
            self.assertTrue(ok)
            self.assertEqual(f.shape[:2], (480, 854))
            self.assertGreater(f[240, 640].min(), 200)          # (white in the middle of the right half)
            self.assertLess(f[240, 200][1], 60)                 # (red on the left)


if __name__ == '__main__':
    unittest.main()
