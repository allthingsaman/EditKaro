"""2.1.0 tests: the first storyboard before any search (the owner, 2026-12-14: "we would show that pre b-roll
storyboard"), the search waiting for his yes, what came out different on the last storyboard, his asks kept for
learning, and the pile of photos ("one photo come, second photo come with more zoom but on tilted angle ... until it
will cover the whole screen"). No speech model, no internet: a made-up project and small made-up pictures.

    python run.py test
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import broll, firstboard, fit, learn  # noqa: E402
from editkaro import storyboard as sb  # noqa: E402
from tests.test_storyboard import project  # noqa: E402

FACE = (0.5, 0.42)


def item(iid, line, say, what, dur=4.0, **more):
    return {'id': iid, 'type': 'broll', 'anchor': {'line': line, 'say': say}, 'what': what, 'dur': dur,
            'dur_range': [dur - 1, dur + 1], 'subject': {'type': 'person'}, 'look_for': [what], 'priority': 2, **more}


def planned(d, ring_style=None):
    """The made-up project with a B-roll plan: a clip at line 2, a picture beside him at line 4, a GIF at line 6, his
    face kept at line 8, and four photos at line 10 (a ring, or ring_style)."""
    pdir, words, tl = project(d)
    (pdir / 'broll').mkdir()
    ring = [item(f'P{10 + k}', 'L10', 'Line number 10', f'actress {k + 1} smiling', dur=2.0, layout='ring', ring='R1',
                 lag=0.3 * k, **({'ring_style': ring_style} if ring_style else {})) for k in range(4)]
    plan = {'version': 1, 'items': [
        item('P1', 'L2', 'Line number 2', 'Hanuman leaps across the sea', dur=5.0),
        item('P2', 'L4', 'Line number 4', 'a poster of Ramayan (1987)', layout='side'),
        {'id': 'G1', 'type': 'gif_slot', 'anchor': {'line': 'L6', 'say': 'Line number 6'}, 'emotion': 'laughing',
         'describe': 'a big laugh', 'dur': 2.0},
        {'id': 'K1', 'type': 'keep_face', 'anchor': {'line': 'L8', 'say': 'Line number 8'}, 'what': 'the punchline',
         'dur': 3.0}] + ring}
    (pdir / 'plan.json').write_text(json.dumps(plan))
    (pdir / 'brief.json').write_text(json.dumps({'understood': 'A fun review.', 'effects': [
        {'line': 'L12', 'what': 'hearts from your hands', 'why': 'you make a heart'}]}))
    return pdir, words, tl


class PhotoPile(unittest.TestCase):
    def test_the_photos_grow_tilt_and_cover_the_screen_at_the_end(self):
        W, H = 3840, 2160
        for n in (1, 3, 5, 8, 10, 14):
            bs = broll.ring_boxes(n, W, H, 'pile')
            self.assertEqual(len(bs), n)
            self.assertTrue(all(b['pile'] for b in bs))
            self.assertEqual(broll._pile_mask(bs, W / H), 1.0, f'{n} photos leave the screen open')
            self.assertEqual([b['h'] for b in bs], sorted(b['h'] for b in bs))   # each one a little bigger
        bs = broll.pile_boxes(10, W, H)
        tilts = [b['angle'] for b in bs]
        self.assertTrue(all(tilts) and all(a * b < 0 for a, b in zip(tilts[:5], tilts[1:5])))   # left, right, in turn
        self.assertLessEqual(abs(tilts[-1]), broll.PILE_LAST_TILT)
        self.assertTrue(abs(bs[-1]['cx'] - FACE[0]) < 1e-6 and abs(bs[-1]['cy'] - FACE[1]) < 1e-6)   # the last: his face

        def on_face(b):
            from PIL import Image, ImageDraw
            m = Image.new('L', (192, 108), 0)
            ImageDraw.Draw(m).polygon(broll.pile_corners(b, 192, 108), fill=255)
            return m.getpixel((int(FACE[0] * 192), int(FACE[1] * 108))) > 0
        self.assertFalse(any(on_face(b) for b in bs[:5]))                  # the first ones: around him, not on him
        self.assertTrue(on_face(bs[-1]))
        self.assertNotIn('pile', broll.ring_boxes(10, W, H)[0])            # the ring as before

    def test_the_last_picture_is_all_photos_and_the_first_shows_his_face(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            W, H = 642, 362
            boxes = broll.ring_boxes(8, W, H, 'pile')
            media, v2 = {}, []
            for k in range(8):
                p = Path(d) / f'p{k}.jpg'
                Image.new('RGB', (300, 400), (30 * k, 200, 90)).save(p)
                media[f'a{k}'] = {'path': str(p), 'kind': 'still'}
                v2.append({'media': f'a{k}', 'src_in': 0.0, 'src_out': 0.2, 'rec_f': 10 + 5 * k, 'len_f': 5,
                           'layout': 'ring', 'ring': 'R1', 'ring_style': 'pile', 'box': boxes[k], 'plan': f'P{k}'})
            t = {'fps': '25/1', 'width': W, 'height': H, 'frames': 100, 'media': media, 'tracks': {'V2': v2},
                 'markers': []}
            got, n = fit.with_rings(t, Path(d) / 'rings')
            self.assertEqual(n, 1)
            alpha = [np.asarray(Image.open(got['media'][it['media']]['path']))[:, :, 3] for it in got['tracks']['V2']]
            self.assertEqual(int(alpha[-1].min()), 255)                    # the whole screen, photos
            self.assertEqual(int(alpha[0][int(H * FACE[1]), int(W * FACE[0])]), 0)   # his face seen at first
            first = np.asarray(Image.open(got['media'][got['tracks']['V2'][0]['media']]['path']))
            ys, xs = np.nonzero(first[:, :, 3] > 200)
            corner = first[ys.min(), xs[ys == ys.min()].min()]
            self.assertGreater(int(corner[:3].min()), 200)                 # a printed photo: a white border

    def test_the_plan_takes_a_pile_and_the_words_say_so(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, _, _ = planned(d, ring_style='pile')
            plan, problems = broll.check_plan(pdir, quiet=True)
            self.assertEqual(problems, [])
            bad = json.loads((pdir / 'plan.json').read_text())
            bad['items'][-1]['ring_style'] = 'heap'
            (pdir / 'plan.json').write_text(json.dumps(bad))
            self.assertTrue(any('ring_style' in p for p in broll.check_plan(pdir, quiet=True)[1]))
        text, style = firstboard.say_ring([{'id': 'P1', 'what': 'a', 'ring_style': 'pile'}, {'id': 'P2', 'what': 'b'}])
        self.assertEqual(style, 'pile')
        self.assertIn('until they cover the whole screen', text)


class FirstStoryboard(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.pdir, _, self.tl = planned(self.d.name, ring_style='pile')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x2060c0:s=640x360:r=25:d=60',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(Path(self.d.name) / 'raw.mp4')], check=True)
        on = mock.patch('editkaro.firstboard.settings', return_value={'first_storyboard': True})
        on.start()
        self.addCleanup(on.stop)

    def test_the_places_say_what_goes_where(self):
        ps = firstboard.places(self.pdir, self.tl)
        self.assertEqual(ps[0]['what'], ['Opens as recorded'])
        by = {p['line']: p for p in ps}
        self.assertIn('Hanuman leaps across the sea (full screen, about 5 s; P1)', by['L2']['what'])
        self.assertIn('beside you', by['L4']['what'][0])
        self.assertTrue(by['L6']['what'][0].startswith('A GIF (laughing)'))
        self.assertTrue(by['L8']['what'][0].startswith('Your face stays here'))
        self.assertEqual(by['L10']['ids'], ['P10', 'P11', 'P12', 'P13'])        # the pile: one place
        self.assertIn('4 photos, piling up', by['L10']['what'][0])
        self.assertEqual(by['L12']['what'], ['Effect: hearts from your hands (you make a heart)'])
        self.assertEqual([p['n'] for p in ps], list(range(1, len(ps) + 1)))
        self.assertTrue(by['L2']['words'].startswith('Line number 2'))

    def test_the_page_and_the_stills_show_the_purple_sketch(self):
        from PIL import Image
        with mock.patch('builtins.print'):
            ps = firstboard.build(self.pdir)
        d = self.pdir / 'storyboard'
        page = (d / 'first.html').read_text(encoding='utf-8')
        self.assertIn('Place 1', page)
        self.assertIn('go ahead', page)
        self.assertIn('Place 2', (d / 'first.txt').read_text(encoding='utf-8'))
        n = {p['line']: p['n'] for p in ps}
        full = Image.open(d / 'first' / f"P{n['L2']:03d}.jpg").convert('RGB')
        r, g, b = full.getpixel((320, 30))
        self.assertTrue(r < 110 and b > 120 and g < 60, (r, g, b))           # the purple card over him
        side = Image.open(d / 'first' / f"P{n['L4']:03d}.jpg").convert('RGB')
        self.assertGreater(side.getpixel((60, 180))[2], side.getpixel((60, 180))[0] + 60)   # him (blue) on the left ...
        r, g, b = side.getpixel((480, 180))
        self.assertTrue(r < 110 and g < 60, (r, g, b))                       # ... the box beside him
        face = Image.open(d / 'first' / f"P{n['L8']:03d}.jpg").convert('RGB')
        self.assertGreater(face.getpixel((320, 120))[2], 150)                # his face stays: no card

    def test_the_search_waits_for_his_yes(self):
        st = firstboard.status
        self.assertIsNone(firstboard.gate(self.pdir))                        # no approved plan: an "add B-roll" alone
        with mock.patch('editkaro.brief.approved', return_value={'approved': 'x'}):
            self.assertEqual(st(self.pdir), 'none')
            self.assertIn('storyboard p --first', firstboard.gate(self.pdir))
            with mock.patch('builtins.print'):
                firstboard.build(self.pdir)
            self.assertEqual(st(self.pdir), 'waiting')
            self.assertIn('--first --approve', firstboard.gate(self.pdir))
            with mock.patch('builtins.print'):
                firstboard.approve(self.pdir, 'go ahead')
            self.assertEqual(st(self.pdir), 'approved')
            self.assertIsNone(firstboard.gate(self.pdir))
            plan = json.loads((self.pdir / 'plan.json').read_text())
            plan['items'][0]['dur'] = 4.5                                     # a fix later: the search isn't stopped
            (self.pdir / 'plan.json').write_text(json.dumps(plan))
            self.assertIsNone(firstboard.gate(self.pdir))
            with mock.patch('editkaro.firstboard.settings', return_value={'first_storyboard': False}):
                (self.pdir / 'storyboard' / 'first-approved.json').unlink()
                self.assertIsNone(firstboard.gate(self.pdir))

    def test_a_changed_plan_needs_a_new_first_storyboard_before_the_yes(self):
        with mock.patch('builtins.print'):
            firstboard.build(self.pdir)
        plan = json.loads((self.pdir / 'plan.json').read_text())
        plan['items'][1]['layout'] = 'full'                                   # "Place 3: full screen"
        (self.pdir / 'plan.json').write_text(json.dumps(plan))
        self.assertEqual(firstboard.status(self.pdir), 'changed')
        with self.assertRaises(SystemExit), mock.patch('sys.stderr'):
            firstboard.approve(self.pdir)

    def test_the_last_storyboard_names_what_came_out_different(self):
        with mock.patch('builtins.print'):
            firstboard.build(self.pdir)
            firstboard.approve(self.pdir, 'go ahead')
        tl = json.loads(json.dumps(self.tl))
        tl['media']['a1'] = {'path': str(Path(self.d.name) / 'raw.mp4'), 'kind': 'asset'}
        tl['tracks']['V2'] = [{'media': 'a1', 'plan': 'P2', 'rec_f': 500, 'len_f': 100, 'label': 'P2 a poster',
                               'src_in': 0.0, 'src_out': 4.0},
                              {'media': 'a1', 'plan': 'P31', 'rec_f': 1000, 'len_f': 50, 'label': 'P31 the critic asked',
                               'src_in': 0.0, 'src_out': 2.0}]
        tl['markers'] = [{'by': 'broll', 'color': 'purple', 'id': 'P1', 'frame': 250, 'at': 10.0, 'what': 'x'}]
        diff = firstboard.differences(self.pdir, tl)
        texts = ' | '.join(x for _, x in diff)
        self.assertIn('P1 (Hanuman leaps across the sea): no good clip found yet', texts)
        self.assertIn('P10 (actress 1 smiling): left out', texts)
        self.assertIn('P31: new since the first storyboard', texts)
        self.assertNotIn('P2 (', texts)                                       # placed as planned: not named
        with mock.patch('builtins.print'), mock.patch('editkaro.storyboard.settings', return_value={}):
            (self.pdir / 'timeline.json').write_text(json.dumps(tl))
            sb.build(self.pdir)
        self.assertIn('Different from the first storyboard',
                      (self.pdir / 'storyboard' / 'storyboard.html').read_text(encoding='utf-8'))
        self.assertIn('DIFFERENT from the first storyboard: Place',
                      (self.pdir / 'storyboard' / 'storyboard.txt').read_text(encoding='utf-8'))

    def test_the_search_command_stops_before_the_yes(self):
        with mock.patch('editkaro.brief.approved', return_value={'approved': 'x'}), \
                mock.patch('sys.argv', ['broll', str(self.pdir)]), \
                mock.patch('editkaro.broll.search_all') as search, mock.patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                broll.main()
            search.assert_not_called()
            with mock.patch('sys.argv', ['broll', str(self.pdir), '--anyway']):
                broll.main()
            search.assert_called_once()


class HisAsksKeptForLearning(unittest.TestCase):
    def test_an_ask_is_kept_with_the_line_it_was_about(self):
        from editkaro import studio
        with tempfile.TemporaryDirectory() as d:
            pdir, _, tl = planned(d)
            (pdir / 'storyboard').mkdir()
            (pdir / 'storyboard' / 'first.json').write_text(json.dumps(
                {'places': [{'n': 4, 't': 15.0, 'line': 'L4', 'words': 'Line number 4 says', 'ids': ['P2']}]}))
            with mock.patch('builtins.print'):
                learn.asked(pdir, 'keep my face here, no picture', 'Place 4', 'first storyboard')
                learn.asked(pdir, 'the song louder at the end', 'L12', 'after resolve')
                learn.asked(pdir, 'no zoom there', '0:25')
            rows = [json.loads(x) for x in (pdir / 'studio' / 'corrections.jsonl').read_text(encoding='utf-8').splitlines()]
            self.assertEqual([r['context']['line'] for r in rows], ['L4', 'L12', 'L6'])
            self.assertEqual(rows[0]['action'], 'first storyboard')
            self.assertTrue(rows[1]['context']['say'].startswith('Line number 12'))
            text = studio.corrections_text(pdir)
            self.assertIn('asked first storyboard Place 4 -> keep my face here, no picture', text)
            self.assertIn('L6', text.splitlines()[2])


if __name__ == '__main__':
    unittest.main()
