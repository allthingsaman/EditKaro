"""2.0.0, a reference clip with notes (step 8 of the equip work): only the stretch is fetched, code measures it (cuts,
zooms, colours, sounds) and draws its pictures, Gemini watches the small file (never a file on this computer, never
his own channel), the answer tidied, and the notes reach the plan, the planners and the colours."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from editkaro import assets, brief as br, colours, gemini, refclip  # noqa: E402
from tests.test_reader import good_brief, project  # noqa: E402


def scenes_video(path, cols=('green', 'blue', 'yellow'), each=2, size='320x180'):
    """Three coloured scenes (a little noise in each, like real footage) with a tone under them. (Not red: noise on
    pure red flips its hue between 0 and 179 every frame, which hides a cut to blue from the detector.)"""
    ins, n = [], len(cols)
    for c in cols:
        ins += ['-f', 'lavfi', '-i', f'color=c={c}:s={size}:r=25:d={each}']
    ins += ['-f', 'lavfi', '-i', f'sine=f=440:d={each * n}']
    graph = ';'.join(f'[{k}]noise=alls=12:allf=t[n{k}]' for k in range(n)) + ';' + \
        ''.join(f'[n{k}]' for k in range(n)) + f'concat=n={n}:v=1:a=0[v]'
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', graph, '-map', '[v]', '-map', f'{n}',
                        '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest',
                        str(path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return path


def fake_yamnet(wav, kinds):
    """YAMNet's scores without the model: music all along, a whoosh around 1.4 s."""
    times = np.arange(0, 3.5, 0.48)
    sc = {k: np.zeros(len(times)) for k in kinds}
    sc['music'][:] = 0.6
    sc['speech'][:] = 0.1
    sc['whoosh'][2:4] = [0.4, 0.2]
    return times, sc


ANSWER = {'summary': 'Fast titles over the speaker.',
          'copy': ['each title slides in from the left on a yellow bar, with a whoosh', 'a zoom on every punchline'],
          'graphics': [{'at': 1.2, 'what': 'a title slides in', 'kind': 'title', 'colours': ['#ffd60a', 'yellowish'],
                        'motion': 'slides in from the left', 'sound': 'whoosh'},
                       {'at': 2.0, 'what': 'a spinning 3D logo', 'kind': 'logo3d'}],
          'colours': {'background': '101014', 'text': '#FFFFFF', 'accent': '#ffd60a', 'accent2': '#4CC9F0'},   # no # (Gemini)
          'sounds': [{'at': 1.1, 'what': 'whoosh', 'with': 'the title'}],
          'pace': {'cuts': 'every 2 seconds', 'zooms': 'on punchlines'}, 'layout': 'speaker centre, pictures beside him',
          'cannot': ['the 3D logo'], 'extra': 'ignored'}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pdir = self.root / 'proj'
        self.pdir.mkdir()
        (self.pdir / 'project.json').write_text(json.dumps({'name': 'proj'}), encoding='utf-8')
        self.src = scenes_video(self.root / 'ref.mp4')
        self.patches = [mock.patch('editkaro.sound.class_scores', fake_yamnet),
                        mock.patch('builtins.print')]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()


class FromAFile(Base):
    def test_a_file_is_measured_and_drawn_never_sent(self):
        with mock.patch.object(gemini, '_call') as call, mock.patch.object(gemini, 'on', lambda pdir=None: True):
            n = refclip.add(self.pdir, str(self.src), 1.0, 5.0, 'copy its colours')
            call.assert_not_called()                                   # a file on this computer: maybe his own
        self.assertEqual(n['id'], 'R1')
        self.assertIsNone(n['gemini'])
        self.assertIn('never sent', n['not_sent'])
        m = n['measured']
        self.assertAlmostEqual(m['duration'], 4.0, delta=0.2)
        self.assertEqual(m['cuts'], 2)                                 # green | blue | yellow
        self.assertEqual([round(x) for x in m['cuts_at']], [1, 3])
        hues = {colours.hsv(colours.to_rgb(c['hex']))[0] for c in m['colours'] if colours.hsv(colours.to_rgb(c['hex']))[1] > 0.5}
        self.assertTrue(any(0.25 < h < 0.42 for h in hues))            # green
        self.assertTrue(any(0.55 < h < 0.75 for h in hues))            # blue
        self.assertEqual(set(m['readable']), set(colours.ROLES))
        self.assertFalse(colours.check(m['readable']))                 # readable by construction
        self.assertEqual(m['sound']['music_share'], 1.0)
        self.assertEqual([e['kind'] for e in m['sound']['effects']], ['whoosh'])
        self.assertTrue((self.pdir / 'refclip' / 'R1' / 'clip.mp4').exists())
        self.assertEqual(n['sheets'], ['sheet-1.jpg'])
        self.assertTrue((self.pdir / 'refclip' / 'R1' / 'sheet-1.jpg').exists())
        self.assertEqual(refclip.refs(self.pdir)[0]['asked'], 'copy its colours')
        self.assertEqual(refclip.next_id(self.pdir), 'R2')

        lines = refclip.lines(self.pdir)                               # not described: the planners look at the sheet
        self.assertIn('only measured', lines[0])
        self.assertIn('refclip/R1/sheet-1.jpg', lines[0])
        self.assertIn('measured: 30 cuts a minute (shortest shot 1 s)', lines[1])     # 2 cuts in 4 s
        self.assertIn('code heard music 100 % of the time and 1 sound effect(s) (on the mix', lines[1])
        self.assertIn('claude.json', refclip.show(self.pdir, n))

        (self.pdir / 'refclip' / 'R1' / 'claude.json').write_text(json.dumps(ANSWER), encoding='utf-8')
        d, by = refclip.described(self.pdir, refclip.refs(self.pdir)[0])
        self.assertEqual(by, 'claude')
        self.assertIn('Claude looked at its pictures', refclip.lines(self.pdir)[0])

    def test_the_stretch_must_make_sense(self):
        with self.assertRaises(SystemExit):
            refclip.add(self.pdir, str(self.src), 5.0, 2.0)
        with self.assertRaises(SystemExit):
            refclip.add(self.pdir, str(self.src), 30.0, 40.0)        # the file is 6 s long
        with self.assertRaises(SystemExit):
            refclip.source_of('https://example.com/poster.jpg')       # a picture has nothing to copy in motion
        with self.assertRaises(SystemExit):
            refclip.source_of('not a file, not a link')
        self.assertEqual(refclip.source_of('https://youtu.be/abcdefghijk?t=45'),
                         ('youtube', 'https://www.youtube.com/watch?v=abcdefghijk'))
        self.assertEqual(refclip.fps_for(35), 4.0)                    # quick graphics seen
        self.assertEqual(refclip.fps_for(900), 0.5)                   # a long stretch: fewer pictures


class FromALink(Base):
    def fetch(self, url, a, b, out):
        shutil.copy(self.src, out)

    def info(self, url):
        return {'title': 'A channel video', 'channel': 'Someone', 'channel_id': 'UC123', 'handle': '@someone',
                'channel_url': 'https://www.youtube.com/channel/UC123', 'duration': 600.0}

    def call(self, method, url, body=None, headers=None, timeout=0, raw=False, k=None):
        self.sent.append((method, url, body))
        if url.endswith('/upload/v1beta/files'):
            return b'', {'X-Goog-Upload-URL': 'https://upload.example/abc'}
        if url == 'https://upload.example/abc':
            return json.dumps({'file': {'name': 'files/abc', 'uri': 'https://g/files/abc', 'state': 'ACTIVE',
                                        'mimeType': 'video/mp4'}}).encode(), {}
        if url.endswith('/interactions'):
            return {'output_text': json.dumps(ANSWER)}
        return {}

    def add(self, **kw):
        self.sent = []
        with mock.patch.object(refclip, 'fetch', self.fetch), mock.patch.object(refclip, 'link_info', self.info), \
                mock.patch.object(assets, 'keys', lambda: {'gemini': 'K'}), mock.patch.object(gemini, '_call', self.call):
            return refclip.add(self.pdir, 'https://www.youtube.com/watch?v=abcdefghijk', 45, 80, 'copy its motion graphics',
                               **kw)

    def test_gemini_watches_the_small_file_and_it_is_deleted_after(self):
        n = self.add()
        upload = [s for s in self.sent if s[1].endswith('/interactions')][0][2]
        part = upload['input'][1]
        self.assertEqual(part['uri'], 'https://g/files/abc')           # the stretch's file, not the YouTube link
        self.assertEqual(part['processing'], {'type': 'static', 'fps': 4.0})
        self.assertIn('copy its motion graphics', upload['input'][0]['text'])
        self.assertIn('0:45.0-1:20.0', upload['input'][0]['text'])
        self.assertEqual(self.sent[-1][0], 'DELETE')                    # deleted from Google's side
        self.assertAlmostEqual(gemini.youtube_left('K'), gemini.YT_DAILY_S)   # a file: no YouTube hours used
        d, by = refclip.described(self.pdir, n)
        self.assertEqual(by, 'gemini')
        self.assertEqual(d['graphics'][0]['colours'], ['#FFD60A'])     # "yellowish" is not a colour code
        self.assertEqual(d['graphics'][1]['kind'], 'other')            # no such kind in EditKaro
        self.assertNotIn('extra', d)
        self.assertEqual(d['colours']['background'], '#101014')       # the # Gemini left out, mended
        self.assertEqual(d['colours']['accent'], '#FFD60A')
        self.assertEqual(n['source']['title'], 'A channel video')

        polish = '\n'.join(refclip.lines(self.pdir, 'polish'))
        self.assertIn('REFERENCE R1', polish)
        self.assertIn('Gemini watched and heard it', polish)
        self.assertIn('- copy: each title slides in from the left', polish)
        self.assertIn('graphic +1.2 s (title): a title slides in', polish)
        self.assertIn('--pick reference', polish)
        self.assertIn("EditKaro can't make: the 3D logo", polish)
        b = '\n'.join(refclip.lines(self.pdir, 'broll'))
        self.assertIn('layout: speaker centre', b)
        self.assertNotIn('graphic +', b)

        got, why = refclip.palette(self.pdir)
        self.assertEqual(got['accent'], '#FFD60A')
        self.assertIn('the colours it showed', why)

    def test_never_his_own_channel(self):
        with mock.patch('editkaro.refclip.settings', lambda: {'my_channels': ['https://www.youtube.com/@Someone']}):
            n = self.add()
        self.assertTrue(n['mine'])
        self.assertIsNone(n['gemini'])
        self.assertFalse(any(s[1].endswith('/interactions') for s in self.sent))
        self.assertTrue(refclip.is_mine({'channel_id': 'UC123'}, ['UC123']))
        self.assertTrue(refclip.is_mine({'handle': '@someone'}, ['someone']))
        self.assertFalse(refclip.is_mine({'handle': '@other', 'channel_id': 'UC9'}, ['@someone', 'UC123']))
        self.assertFalse(refclip.is_mine({'handle': '@other'}, []))

    def test_mine_off_and_busy(self):
        n = self.add(mine=True)
        self.assertEqual(n['not_sent'], 'your own video: never sent')
        n = self.add(no_gemini=True)
        self.assertIn('--no-gemini', n['not_sent'])
        (self.pdir / 'project.json').write_text(json.dumps({'gemini': False}), encoding='utf-8')
        n = self.add()
        self.assertIn('Gemini is off', n['not_sent'])
        (self.pdir / 'project.json').write_text(json.dumps({}), encoding='utf-8')

        def refused(*a, **kw):
            raise gemini.GeminiError('400 bad request')
        with mock.patch.object(refclip, 'fetch', self.fetch), mock.patch.object(refclip, 'link_info', self.info), \
                mock.patch.object(assets, 'keys', lambda: {'gemini': 'K'}), mock.patch.object(gemini, '_call', refused):
            n = refclip.add(self.pdir, 'https://www.youtube.com/watch?v=abcdefghijk', 45, 80)
        self.assertIn('Gemini could not watch it', n['not_sent'])
        self.assertIsNone(refclip.described(self.pdir, n)[0])


class ThePlanAndTheColours(Base):
    def test_the_plan_says_what_it_copies(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            with mock.patch('builtins.print'):
                self.assertEqual(br.check(pdir, good_brief())[1], [])
            (pdir / 'refclip' / 'R1').mkdir(parents=True)
            notes = {'id': 'R1', 'source': {'kind': 'youtube', 'title': 'x'}, 'from': 45, 'to': 80, 'asked': 'its titles',
                     'measured': {'duration': 35, 'cuts_per_min': 10, 'shot_s': {'shortest': 1}, 'moves': [],
                                  'readable': None, 'sound': {}}, 'sheets': [], 'gemini': {'answer': ANSWER}}
            (pdir / 'refclip' / 'R1' / 'notes.json').write_text(json.dumps(notes), encoding='utf-8')
            with mock.patch('builtins.print'):
                problems = br.check(pdir, good_brief())[1]
            self.assertIn('"reference" is missing', ' | '.join(problems))
            b = good_brief(reference='Titles slide in on a yellow bar with a whoosh, like your clip.')
            with mock.patch('builtins.print'):
                brief, problems, words, info = br.check(pdir, b)
            self.assertEqual(problems, [])
            self.assertIn('- From your reference clip: Titles slide in', br.message(brief, words, info))

    def test_colours_from_the_reference(self):
        d = self.pdir / 'refclip' / 'R1'
        d.mkdir(parents=True)
        readable = {'background': '#202020', 'text': '#FFFFFF', 'accent': '#FF3355', 'accent2': '#33CCFF'}
        notes = {'id': 'R1', 'source': {'kind': 'file'}, 'from': 0, 'to': 4, 'measured': {'readable': readable}}
        (d / 'notes.json').write_text(json.dumps(notes), encoding='utf-8')
        self.assertEqual(refclip.palette(self.pdir), (readable, 'R1: a readable set drawn from its colours'))
        hard = {**ANSWER, 'colours': {'background': '#FFFFFF', 'text': '#EEEEEE', 'accent': '#FFFF00', 'accent2': '#00FFFF'}}
        (d / 'claude.json').write_text(json.dumps(hard), encoding='utf-8')
        self.assertEqual(refclip.palette(self.pdir)[0], readable)       # hard to read: the readable set instead
        self.assertEqual(refclip.palette(self.root / 'none'), (None, 'no reference clip with colours for this video'))


if __name__ == '__main__':
    unittest.main()
