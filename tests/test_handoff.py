"""0.11.0: Resolve first. No video is saved unless asked; `resolve` hands the edit to DaVinci Resolve."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('EDITKARO_NO_RESOLVE_INSTALL', '1')

from editkaro import handoff  # noqa: E402


def tl():
    return {'fps': '25/1', 'width': 1920, 'height': 1080, 'built': '2026-11-26T10:00:00', 'frames': 500, 'duration': 20.0,
            'media': {'m1': {'path': '/x/raw.mp4', 'kind': 'raw', 'fps': '25/1', 'duration': 30.0}},
            'tracks': {'V1': [{'media': 'm1', 'rec_f': 0, 'len_f': 500, 'src_in': 0.0, 'src_out': 20.0, 'rec_in': 0.0}],
                       'A1': []},
            'markers': [{'frame': 50, 'color': 'purple', 'by': 'broll', 'kind': 'broll', 'dur': 1.4,
                         'what': 'Photo of the producer', 'note': 'n'},
                        {'frame': 75, 'color': 'yellow', 'by': 'broll', 'kind': 'broll'},
                        {'frame': 90, 'color': 'yellow', 'kind': 'unsure-kept'}],
            'transitions': [{'t': 12.0, 'kind': 'dip_to_black', 'dur': 0.4}]}


class Handoff(unittest.TestCase):
    def test_what_is_left_for_you(self):
        lines = handoff.todo(tl())
        self.assertEqual(lines[0], 'purple card at 0:02.0 (1.4 s): Photo of the producer')
        self.assertTrue(any('1 yellow B-roll marker' in ln for ln in lines))
        self.assertTrue(any('wasn\'t sure about' in ln for ln in lines))
        self.assertTrue(any('dip to black at 0:12.0' in ln for ln in lines))

    def test_saved_video_only_when_current(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            t = tl()
            self.assertIsNone(handoff.saved_video(d, t))
            (d / 'clean.mp4').write_bytes(b'x')
            t['built'] = '2000-01-01T00:00:00'
            self.assertEqual(handoff.saved_video(d, t), d / 'clean.mp4')
            t['built'] = '2999-01-01T00:00:00'                                   # the cut is newer: not the edit
            self.assertIsNone(handoff.saved_video(d, t))

    def test_save_video_setting(self):
        with mock.patch.object(handoff, 'settings', return_value={'save_video': 'when_asked'}):
            self.assertFalse(handoff.save_always())
        with mock.patch.object(handoff, 'settings', return_value={'save_video': 'always'}):
            self.assertTrue(handoff.save_always())

    def test_starting_resolve_on_linux(self):
        """The desktop launcher when there is one (the owner's starts Resolve on the NVIDIA card); else the program,
        with NVIDIA's PRIME switch when an NVIDIA card is there."""
        app = Path('/opt/resolve/bin/resolve')
        with mock.patch.object(sys, 'platform', 'linux'), \
                mock.patch.object(handoff.shutil, 'which', side_effect=lambda t: '/usr/bin/' + t), \
                mock.patch.object(Path, 'exists', return_value=True):
            self.assertEqual(handoff.launch_command(app), (['gtk-launch', 'com.blackmagicdesign.resolve'], None))
        with mock.patch.object(sys, 'platform', 'linux'), \
                mock.patch.object(handoff.shutil, 'which', side_effect=lambda t: '/usr/bin/nvidia-smi' if t == 'nvidia-smi' else None):
            cmd, env = handoff.launch_command(app)
            self.assertEqual(cmd, [str(app)])
            self.assertEqual(env['__NV_PRIME_RENDER_OFFLOAD'], '1')
        with mock.patch.object(sys, 'platform', 'darwin'):
            self.assertEqual(handoff.launch_command(Path('/Applications/DaVinci Resolve/DaVinci Resolve.app'))[0][:2],
                             ['open', '-a'])

    def test_resolve_waits_for_the_storyboard(self):
        """A full edit goes to Resolve after its storyboard is approved (as render did before 0.11.0); --anyway goes on."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'timeline.json').write_text(json.dumps(tl()), encoding='utf-8')
            with mock.patch('editkaro.storyboard.gate', return_value='look at its storyboard first'), \
                    mock.patch.object(handoff, 'launch') as launch:
                self.assertEqual(handoff.open_in_resolve(d, quiet=True), 1)
                launch.assert_not_called()

    def test_help_when_resolve_is_missing(self):
        text = '\n'.join(handoff.install_help())
        self.assertIn(handoff.DOWNLOAD_PAGE, text)
        self.assertIn('save the video', text)


if __name__ == '__main__':
    unittest.main()
