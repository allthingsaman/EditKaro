"""The storyboard (0.7.0): the choices and the pick, the opening in the cut, the cold open put in front for the
preview and Resolve, the beats and their stills, and render waiting for "approved"."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import storyboard as sb  # noqa: E402
from editkaro.timeline import with_cold_open  # noqa: E402
from editkaro.transcribe import sentences  # noqa: E402


def line(text, start, gap=0.08, dur=0.30):
    out, t = [], start
    toks = text.split()
    for i, w in enumerate(toks):
        out.append({'w': w + ('.' if i == len(toks) - 1 else ''), 's': round(t, 3), 'e': round(t + dur, 3), 'p': 0.95, 'part': 0})
        t += dur + gap
    return out


def project(d, n_lines=12, every=5.0):
    """A made-up project: n_lines lines, one every 5 s, all kept (one V1 piece), 640x360 at 25 fps."""
    pdir = Path(d) / 'p'
    (pdir / 'transcript').mkdir(parents=True)
    words = []
    for k in range(n_lines):
        words += line(f'Line number {k + 1} says something worth hearing', k * every)
    lines = sentences(words)
    for n, ln in enumerate(lines, 1):
        ln['n'] = n
    (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
    (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(lines))
    total = n_lines * every
    raw = Path(d) / 'raw.mp4'
    tl = {'version': 1, 'fps': '25/1', 'width': 640, 'height': 360, 'frames': int(total * 25), 'duration': total,
          'media': {'m1': {'path': str(raw), 'kind': 'raw', 'fps': '25/1', 'duration': total}},
          'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': total, 'rec_in': 0.0, 'rec_f': 0,
                             'len_f': int(total * 25), 'rec_range': [0.0, total]}],
                     'V2': [], 'V3': [], 'A1': [], 'A2': [], 'A3': []},
          'markers': [], 'built': 'b1'}
    (pdir / 'timeline.json').write_text(json.dumps(tl))
    (pdir / 'project.json').write_text(json.dumps({'name': 'p'}))
    (pdir / 'cut.json').write_text(json.dumps({'decisions': []}))
    return pdir, words, tl


def choices(**change):
    ch = {'directions': [{'id': f'D{k}', 'name': f'direction {k}', 'what': 'how it feels', 'pace': 'tight'} for k in (1, 2, 3)],
          'openings': [{'id': 'O1', 'kind': 'as_recorded', 'what': 'as recorded'},
                       {'id': 'O2', 'kind': 'cold_open', 'from': 'L5', 'to': 'L6', 'what': 'line 5 first'},
                       {'id': 'O3', 'kind': 'start_at', 'line': 'L2', 'what': 'open on line 2'}],
          'recommend': {'direction': 'D1', 'opening': 'O2', 'why': 'x'}}
    ch.update(change)
    return ch


class ColdOpenInFront(unittest.TestCase):
    def timeline(self):
        return {'fps': '25/1', 'frames': 200, 'duration': 8.0,
                'media': {'m1': {'path': '/x/raw.mp4', 'kind': 'raw'}, 'a1': {'path': '/x/piece.mp4', 'kind': 'asset'},
                          'txt': {'path': '/x/t.png', 'kind': 'still'}, 'sfx': {'path': '/x/s.wav', 'kind': 'audio'}},
                'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': 4.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 100},
                                  {'media': 'm1', 'src_in': 6.0, 'src_out': 10.0, 'rec_in': 4.0, 'rec_f': 100, 'len_f': 100}],
                           'V2': [{'media': 'a1', 'src_in': 2.0, 'src_out': 4.0, 'rec_f': 120, 'len_f': 50}],
                           'V3': [{'media': 'txt', 'src_in': 0.0, 'src_out': 1.6, 'rec_f': 130, 'len_f': 40}],
                           'A1': [{'media': 'm1', 'src_in': 6.0, 'src_out': 10.0, 'rec_in': 4.0, 'rec_f': 100, 'len_f': 100,
                                   'fade_in': False, 'fade_out': False}],
                           'A3': [{'media': 'sfx', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 150, 'len_f': 25}]},
                'zooms': [{'f0': 110, 'f1': 160, 'scale': 1.2, 'cx': 0.5, 'cy': 0.4, 'kind': 'punch'}],
                'markers': [{'frame': 50, 'at': 2.0, 'color': 'yellow'}], 'transitions': [{'t': 6.0, 'kind': 'dip_to_black'}],
                'cold_open': {'f0': 110, 'f1': 170, 'len_f': 60, 't0': 4.4, 't1': 6.8, 'lines': ['L5', 'L5'], 'say': 'x'}}

    def test_every_track_trimmed_in_front_and_the_rest_later(self):
        t = self.timeline()
        out = with_cold_open(t)
        self.assertEqual((out['frames'], out['duration']), (260, 10.4))
        v1 = out['tracks']['V1']
        self.assertEqual([(x['rec_f'], x['len_f']) for x in v1], [(0, 60), (60, 100), (160, 100)])
        self.assertAlmostEqual(v1[0]['src_in'], 6.4)                    # 10 frames into the second piece
        self.assertAlmostEqual(v1[0]['src_out'], 8.8)
        v2 = out['tracks']['V2']
        self.assertEqual([(x['rec_f'], x['len_f'], x['src_in']) for x in v2], [(10, 50, 2.0), (180, 50, 2.0)])
        v3 = out['tracks']['V3'][0]
        self.assertEqual((v3['rec_f'], v3['len_f'], v3['src_in'], v3['src_out']), (20, 40, 0.0, 1.6))   # a still: from 0
        a1 = out['tracks']['A1'][0]
        self.assertTrue(a1['fade_in'] and a1['fade_out'])               # soft edges where the cold open is cut
        self.assertEqual([(z['f0'], z['f1']) for z in out['zooms']], [(0, 50), (170, 220)])
        self.assertEqual((out['markers'][0]['frame'], out['markers'][0]['at']), (110, 4.4))
        self.assertEqual(out['transitions'][0]['t'], 8.4)
        self.assertEqual(t['frames'], 200)                              # the timeline itself is untouched
        no = self.timeline()
        no.pop('cold_open')
        self.assertIs(with_cold_open(no), no)


class OpeningInTheCut(unittest.TestCase):
    def test_start_at_cuts_the_warm_up_and_needs_no_excuse(self):
        from editkaro import cut as cutlib
        removals, errors, _ = cutlib.removals_of({'decisions': [], 'opening': {'kind': 'start_at', 'line': 'L3', 'at': 12.4}},
                                                 {'groups': []}, 60.0)
        self.assertEqual(errors, [])
        r = next(r for r in removals if r['kind'] == 'opening')
        self.assertEqual(r['range'], [0.0, 12.35])
        self.assertIn('L3', r['said_once_ok'])
        _, errors, _ = cutlib.removals_of({'opening': {'kind': 'flash'}}, {'groups': []}, 60.0)
        self.assertTrue(any('unknown kind' in e for e in errors))
        _, errors, _ = cutlib.removals_of({'opening': {'kind': 'start_at', 'at': 99}}, {'groups': []}, 60.0)
        self.assertTrue(any('not inside' in e for e in errors))


class Choices(unittest.TestCase):
    def check(self, pdir, ch):
        (pdir / 'storyboard').mkdir(exist_ok=True)
        (pdir / 'storyboard' / 'choices.json').write_text(json.dumps(ch))
        return sb.check_choices(pdir, quiet=True)[1]

    def test_the_rules_of_the_choices(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, _ = project(d)
            self.assertEqual(self.check(pdir, choices()), [])
            self.assertTrue(any('3 directions' in p for p in self.check(pdir, choices(directions=choices()['directions'][:2]))))
            ops = [o for o in choices()['openings'] if o['kind'] != 'as_recorded'] + [
                {'id': 'O3', 'kind': 'start_at', 'line': 'L3', 'what': 'x'}]
            ops[0]['id'], ops[1]['id'] = 'O1', 'O2'
            self.assertTrue(any('as_recorded' in p for p in self.check(pdir, choices(openings=ops))))
            early = choices()
            early['openings'][1].update({'from': 'L1', 'to': 'L1'})
            self.assertTrue(any('later in the video' in p for p in self.check(pdir, early)))
            long = choices()
            long['openings'][1].update({'from': 'L4', 'to': 'L12'})
            self.assertTrue(any('should be 3-40 s' in p for p in self.check(pdir, long)))
            bad = choices()
            bad['directions'][0]['music'] = 'loud'
            self.assertTrue(any('music must be one of' in p for p in self.check(pdir, bad)))

    def test_the_pick_goes_to_the_project_and_the_cut(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, _ = project(d)
            self.check(pdir, choices())
            with mock.patch('builtins.print'):
                sb.pick(pdir, 'D2', 'O2')
            pj = json.loads((pdir / 'project.json').read_text())
            self.assertEqual(pj['direction']['name'], 'direction 2')
            op = json.loads((pdir / 'cut.json').read_text())['opening']
            self.assertEqual((op['kind'], op['from'], op['to']), ('cold_open', 'L5', 'L6'))
            first = next(w for w in words if w['s'] >= 20.0)
            self.assertEqual(op['range'][0], first['s'])                   # line 5's first word ... line 6's last
            self.assertEqual(op['range'][1], max(w['e'] for w in words if w['s'] < 30.0))
            from editkaro.common import direction_line
            self.assertIn('DIRECTION', direction_line(pdir))
            self.assertIn('pace: tight', direction_line(pdir))
            with mock.patch('builtins.print'):
                sb.pick(pdir, 'D1', 'O1')                              # back to as recorded
            self.assertNotIn('opening', json.loads((pdir / 'cut.json').read_text()))


class BeatsStillsAndTheGate(unittest.TestCase):
    def test_beats_join_what_happens_together(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, _, tl = project(d)
            tl['media']['t1'] = {'path': str(Path(d) / 't.png'), 'kind': 'still', 'polish': True}
            tl['tracks']['V3'] = [{'media': 't1', 'rec_f': 250, 'len_f': 50, 'id': 'T01', 'text': 'Line 3'}]
            tl['tracks']['A3'] = [{'media': 't1', 'rec_f': 262, 'len_f': 20, 'id': 'S01', 'mood': 'funny'},
                                  {'media': 't1', 'rec_f': 500, 'len_f': 20, 'id': 'S02', 'mood': 'shock'}]
            tl['cold_open'] = {'f0': 750, 'f1': 850, 'len_f': 100, 't0': 30.0, 't1': 34.0, 'lines': ['L7', 'L7'], 'say': 'x'}
            bs = sb.beats(pdir, tl)
            self.assertEqual([b['t'] for b in bs], [0.0, 0.0, 10.0, 20.0])
            self.assertIn('Cold open', bs[0]['what'][0])
            self.assertEqual(bs[0]['still_t'], 30.6)                     # its still: the cold open's own moment
            self.assertTrue(bs[0]['words'].startswith('Line number 7'))
            self.assertEqual(len(bs[2]['what']), 2)                       # text and sound within a second: one beat
            self.assertEqual(bs[2]['end'], 20.0)

    def test_a_still_has_the_frame_and_the_text_drawn_on_it(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            pdir, _, tl = project(d)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x2060c0:s=640x360:r=25:d=60',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(Path(d) / 'raw.mp4')], check=True)
            png = Image.new('RGBA', (640, 360), (0, 0, 0, 0))
            png.paste((255, 0, 0, 255), (40, 280, 200, 330))
            png.save(Path(d) / 't.png')
            tl['media']['t1'] = {'path': str(Path(d) / 't.png'), 'kind': 'still', 'polish': True}
            tl['tracks']['V3'] = [{'media': 't1', 'rec_f': 250, 'len_f': 50}]
            img = sb.still(pdir, tl, 10.5)
            self.assertEqual(img.size, (640, 360))
            self.assertGreater(img.getpixel((100, 300))[0], 200)            # the pop-up
            r, g, b = img.getpixel((400, 100))
            self.assertGreater(b, r)                                         # the video's own frame
            tl['zooms'] = [{'f0': 0, 'f1': 1500, 'scale': 1.5, 'cx': 0.5, 'cy': 0.5, 'kind': 'punch'}]
            tl['markers'] = [{'by': 'broll', 'color': 'purple', 'frame': 400, 'at': 16.0, 'dur': 3.0, 'id': 'P2', 'what': 'x'}]
            self.assertEqual(sb.still(pdir, tl, 17.0).getpixel((320, 20)), (76, 29, 149))   # the card for a missing picture

    def test_a_clip_is_drawn_as_export_will_show_it(self):
        """EK-020: a trailer's black bars were in the storyboard's (and the critic's) pictures, though export cuts
        them and puts a blurred copy behind. What is measured is remembered: export doesn't measure it again."""
        from editkaro import fit
        with tempfile.TemporaryDirectory() as d:
            pdir, _, tl = project(d)
            clip = Path(d) / 'trailer.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x30c060:s=640x200:r=25:d=3',
                            '-vf', 'pad=640:360:0:80:black,drawbox=560:20:60:20:white:fill', '-c:v', 'libx264',
                            '-pix_fmt', 'yuv420p', str(clip)], check=True)
            tl['media']['a1'] = {'path': str(clip), 'kind': 'asset'}
            tl['tracks']['V2'] = [{'media': 'a1', 'src_in': 0.5, 'src_out': 2.5, 'rec_f': 250, 'len_f': 50, 'plan': 'P1',
                                   'layout': 'full'}]
            with mock.patch.object(fit, 'settings', return_value={}):
                img = sb.still(pdir, tl, 10.5)
                for at in ((320, 20), (590, 30), (320, 180), (320, 345)):   # the bars and the logo gone: a blur there
                    r, g, b = img.getpixel(at)
                    self.assertTrue(g > 100 and g > r + 40, (at, (r, g, b)))
                with mock.patch.object(fit, '_boxes', side_effect=AssertionError('measured twice')):
                    sb.still(pdir, tl, 11.0)
                    self.assertIsNotNone(fit.fit_video(clip, 0.5, 2.5, 640, 360, pdir / 'resolve' / 'fit'))
            with mock.patch.object(fit, 'settings', return_value={'broll_fit': 'as_is'}):
                self.assertLess(max(sb.still(pdir, tl, 10.5).getpixel((320, 20))), 30)     # "as it is": its bars too

    def test_a_teaser_line_shows_no_graphic_that_stays_out_of_the_opening(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            pdir, _, tl = project(d)
            for name, colour in (('out', (255, 0, 0, 255)), ('in', (0, 255, 0, 255))):
                png = Image.new('RGBA', (640, 360), (0, 0, 0, 0))
                png.paste(colour, (40, 40, 100, 100) if name == 'out' else (200, 40, 260, 100))
                png.save(Path(d) / f'{name}.png')
                tl['media'][name] = {'path': str(Path(d) / f'{name}.png'), 'kind': 'still'}
            tl['tracks']['V6'] = [{'media': 'out', 'rec_f': 250, 'len_f': 50, 'id': 'G01', 'hook': False},
                                  {'media': 'in', 'rec_f': 250, 'len_f': 50, 'id': 'G02'}]
            tl['cold_open'] = {'f0': 250, 'f1': 300, 'len_f': 50, 't0': 10.0, 't1': 12.0, 'lines': ['L2', 'L2'], 'say': 'x'}
            hook, there = sb.still(pdir, tl, 10.5, front=True), sb.still(pdir, tl, 10.5)
            self.assertNotEqual(hook.getpixel((60, 60)), (255, 0, 0))        # the list's badge: not in the teaser
            self.assertEqual(there.getpixel((60, 60)), (255, 0, 0))          # at its own place: yes
            self.assertEqual(hook.getpixel((230, 60)), (0, 255, 0))          # a graphic that may be in it is

    def test_render_waits_for_approval_of_this_edit(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, _, tl = project(d)
            on = mock.patch('editkaro.storyboard.settings', return_value={'storyboard': True})
            with on:
                self.assertEqual(sb.status(pdir, tl), 'not needed')            # a clean cut alone
                self.assertIsNone(sb.gate(pdir, tl))
                tl['tracks']['V3'] = [{'media': 'm1', 'rec_f': 250, 'len_f': 50, 'id': 'T01', 'text': 'a'}]
                (pdir / 'timeline.json').write_text(json.dumps(tl))
                self.assertEqual(sb.status(pdir, tl), 'none')
                self.assertIn('--anyway', sb.gate(pdir, tl))
                (pdir / 'storyboard').mkdir()
                (pdir / 'storyboard' / 'beats.json').write_text(json.dumps({'sig': sb.sig(tl), 'beats': []}))
                self.assertEqual(sb.status(pdir, tl), 'waiting')
                with mock.patch('builtins.print'):
                    sb.approve(pdir, 'looks good')
                self.assertEqual(sb.status(pdir, tl), 'approved')
                self.assertIsNone(sb.gate(pdir, tl))
                tl['tracks']['V3'][0]['text'] = 'b'                           # the edit changed afterwards
                self.assertEqual(sb.status(pdir, tl), 'changed')
            with mock.patch('editkaro.storyboard.settings', return_value={'storyboard': False}):
                self.assertEqual(sb.status(pdir, tl), 'off')
                self.assertIsNone(sb.gate(pdir, tl))


class PageLinks(unittest.TestCase):
    def test_links_in_the_page_colour(self):
        # the "Beat 5" links in the critic's list: the page's purple, not the browser's dark blue on a dark page
        self.assertIn('a { color: var(--accent); }', sb.PAGE_CSS)


if __name__ == '__main__':
    unittest.main()
