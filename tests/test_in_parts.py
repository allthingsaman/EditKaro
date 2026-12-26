"""EK-036, two recordings at once when one of them comes in parts: every part finds its place by its sound, nothing is guessed, a cut goes
out of both sides, and with one file for each side everything is as it was. The recordings are made up (tests/two_sides.py), so the
right answer is known to the picture."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from editkaro import alongside as al
from tests import two_sides as ts
from tests.test_alongside import heard_by_other, talk

SR = al.SR
FFMPEG = shutil.which('ffmpeg')
DATA = Path(__file__).resolve().parent / 'data'


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='editkaro-parts-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = self.tmp / 'out'

    def load(self, name, f):
        return json.loads((self.out / name / f).read_text(encoding='utf-8'))


@unittest.skipUnless(FFMPEG, 'needs ffmpeg')
class AsToday(Folder):
    """One file for each side: project.json, timeline.json and the clips DaVinci Resolve gets, kept before EK-036 was built
    (tests/data/pair-as-today.json; made again only with EDITKARO_KEEP_AS_TODAY=1)."""
    SAID = [('Namaste dosto aaj hum Hanuman wali website banayenge', 2.0), ('sabse pehle yahan login par click karo', 9.0),
            ('phir naam likho phir naam likho', 14.0), ('mujhe lagta hai yeh sabse achhi website hai', 22.0),
            ('ab settings mein jao aur Ram ka naam likho', 31.0), ('dhanyavaad milte hain agle video mein', 44.0)]

    def one(self, name, *args, remove=()):
        code, said = ts.pair(self.out, self.tmp / 'camera.mov', self.tmp / 'screen.mov', '--name', name, '--no-transcribe', *args,
                             private=[{'id': 'E1', 'kind': 'email', 'text': 'ra...@ayodhya.in', 'spots': [[25.0, 30.0, [0.1, 0.1, 0.4, 0.2]]]}])
        self.assertEqual(code, 0, said)
        pdir = self.out / name
        tl = ts.cut(pdir, self.SAID, remove)
        from editkaro import export
        plan = export.resolve_plan(tl, name, False)
        return {'project': self.load(name, 'project.json'), 'timeline': tl, 'clips': plan['clips'], 'tracks': plan['video_names'],
                'said': [ln for ln in said.splitlines() if 'starts' in ln or 'the sound of the video' in ln],
                'in alongside': sorted(p.name for p in (pdir / 'alongside').iterdir())}

    def test_the_same_edit_to_the_picture(self):
        x = talk(52, 41)
        ts.video(self.tmp / 'camera.mov', x, 1)
        ts.video(self.tmp / 'screen.mov', heard_by_other(x, 3.2, seconds=44), 2)
        got = {'tutorial': self.one('ram', '--kind', 'tutorial', remove=[(14.0, 15.1)]),
               'second': self.one('sita', '--kind', 'tutorial', '--sound', 'second')}
        text = json.dumps(got, ensure_ascii=False).replace(json.dumps(str(self.tmp))[1:-1], 'TMP').replace('\\\\', '/')
        got = json.loads(text)
        f = DATA / 'pair-as-today.json'
        if os.environ.get('EDITKARO_KEEP_AS_TODAY'):
            f.write_text(json.dumps(got, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        self.alike(json.loads(f.read_text(encoding='utf-8')), got)

    def alike(self, was, now, at='', skip=('created', 'built', 'size', 'key', 'log', 'version')):
        self.assertEqual(type(was) is dict, type(now) is dict, at)
        if isinstance(was, dict):
            self.assertEqual(sorted(k for k in was if k not in skip), sorted(k for k in now if k not in skip), at)
            for k in was:
                if k not in skip:
                    self.alike(was[k], now[k], f'{at}/{k}')
        elif isinstance(was, list):
            self.assertEqual(len(was), len(now), at)
            for k, (a, b) in enumerate(zip(was, now)):
                self.alike(a, b, f'{at}/{k}')
        elif isinstance(was, float) or isinstance(now, float):
            self.assertAlmostEqual(was, now, places=2 if 'mics' in at or 'off_ms' in at else 3, msg=at)
        else:
            self.assertEqual(was, now, at)


if __name__ == '__main__':
    unittest.main()
