"""A cold open of several hook lines (the owner, 2026-12-22: "is there any rule that we can only join 2 hook lines? ...
there is no fix number of lines for the hook. You could use as much as you want ... for longer video the opening could
be like for 1 minute"): "parts" in the plan and cut.json, played one after another in the preview, the captions, the
storyboard and the Resolve files; one line works exactly as before. No speech model, no internet.

    python run.py test
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import brief, captions, critic, timeline as tlm  # noqa: E402
from editkaro import cut as cutlib  # noqa: E402
from editkaro import storyboard as sb  # noqa: E402
from tests.test_storyboard import ColdOpenInFront, project  # noqa: E402


def two_lines_in_front():
    """200 frames at 25 fps: the hook plays frames 110-170, then 20-50 (a later line first)."""
    t = ColdOpenInFront().timeline()
    t['tracks']['A1'].insert(0, {'media': 'm1', 'src_in': 0.0, 'src_out': 4.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 100,
                                 'fade_in': False, 'fade_out': False})
    t['zooms'].append({'f0': 30, 'f1': 60, 'scale': 1.1, 'cx': 0.5, 'cy': 0.4, 'kind': 'punch'})
    a = {'f0': 110, 'f1': 170, 'len_f': 60, 't0': 4.4, 't1': 6.8, 'lines': ['L5', 'L5'], 'say': 'x'}
    b = {'f0': 20, 'f1': 50, 'len_f': 30, 't0': 0.8, 't1': 2.0, 'lines': ['L2', 'L2'], 'say': 'y'}
    t['cold_open'] = tlm.cold_open_of([a, b])
    return t


def opening(*parts, **more):
    return {'kind': 'cold_open', 'what': 'your boldest lines, one after another', 'parts': [
        dict(zip(('from', 'to', 'say'), p)) for p in parts], **more}


class InFront(unittest.TestCase):
    def test_one_line_is_stored_as_before(self):
        h = {'f0': 1, 'f1': 60, 'len_f': 59, 't0': 0.04, 't1': 2.4, 'lines': ['L5', 'L5'], 'say': 'x'}
        self.assertEqual(tlm.cold_open_of([h]), h)                         # no "parts": old edits keep their approvals
        self.assertEqual(tlm.cold_open_parts(h), [h])
        self.assertEqual(tlm.cold_open_parts(None), [])

    def test_the_lines_play_one_after_another_then_the_video(self):
        t = two_lines_in_front()
        out = tlm.with_cold_open(t)
        self.assertEqual(tlm.front_frames(t), 90)
        self.assertEqual((out['frames'], out['duration']), (290, 11.6))
        self.assertEqual([(x['rec_f'], x['len_f'], round(x['src_in'], 2)) for x in out['tracks']['V1']],
                         [(0, 60, 6.4), (60, 30, 0.8), (90, 100, 0.0), (190, 100, 6.0)])
        a1 = out['tracks']['A1']
        self.assertEqual([(x['rec_f'], x['len_f']) for x in a1[:2]], [(0, 60), (60, 30)])
        self.assertTrue(all(x['fade_in'] and x['fade_out'] for x in a1[:2]))   # no click where two lines meet
        self.assertEqual([(z['f0'], z['f1']) for z in out['zooms']], [(0, 50), (70, 90), (200, 250), (120, 150)])
        self.assertEqual([x['rec_f'] for x in out['tracks']['V2']], [10, 210])  # the first line's clip, only there
        self.assertEqual(out['markers'][0]['frame'], 140)

    def test_nothing_overlaps_and_no_frame_is_empty(self):
        out = tlm.with_cold_open(two_lines_in_front())
        for name in ('V1', 'A1'):
            at = 0
            for x in out['tracks'][name]:
                self.assertEqual(x['rec_f'], at, name)
                at += x['len_f']
            self.assertEqual(at, out['frames'], name)

    def test_the_tail_and_the_tv_break_come_after_the_last_line(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'bars.mp4'
            f.write_bytes(b'x')
            t = two_lines_in_front()
            t['cold_open']['tail'] = [{'media': 'm1', 'src_in': 40.0, 'src_out': 41.0, 'len_f': 25}]
            t['cold_open']['break'] = {'path': str(f), 'fps': '25/1', 'duration': 1.0, 'len_f': 25, 'yours': True}
            out = tlm.with_cold_open(t)
        self.assertEqual([(x['rec_f'], x['len_f']) for x in out['tracks']['V1'][:5]],
                         [(0, 60), (60, 30), (90, 25), (115, 25), (140, 100)])
        self.assertEqual(out['frames'], 340)

    def test_a_ring_in_two_hook_lines_is_two_rings(self):
        from editkaro import fit
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            pic = Path(d) / 'p.png'
            Image.new('RGB', (64, 64), (200, 30, 30)).save(pic)
            t = two_lines_in_front()
            t.update(width=640, height=360)
            t['media']['a9'] = {'path': str(pic), 'kind': 'still'}
            box = {'cx': 0.2, 'cy': 0.2, 'w': 0.2, 'h': 0.2, 'scale': 0.2}
            t['tracks']['V2'] = [{'media': 'a9', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': f, 'len_f': 10, 'ring': 'R1',
                                  'layout': 'ring', 'box': box} for f in (30, 120)]
            out, n = fit.with_rings(tlm.with_cold_open(t), Path(d) / 'rings')
        self.assertEqual(n, 1)                                             # one ring by name; a set of photos per place
        front = [x for x in out['tracks']['V2'] if x['rec_f'] < 90]
        self.assertEqual([(x['rec_f'], x['len_f'], x['ring_step']) for x in front], [(10, 10, 1), (70, 10, 1)])
        self.assertEqual(len({x['media'] for x in front}), 2)

    def test_the_captions_follow_the_lines(self):
        t = two_lines_in_front()
        cs = [(0.9, 1.9, 'second'), (1.9, 4.0, 'only a flash of this'), (4.5, 6.5, 'first')]
        self.assertEqual(captions.with_cold_open(cs, t)[:2], [(0.1, 2.1, 'first'), (2.5, 3.5, 'second')])
        self.assertEqual(captions.with_cold_open(cs, t)[2], (4.5, 5.5, 'second'))     # its own place, 90 frames later


class InThePlan(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.pdir, self.words, self.tl = project(self.dir.name)
        self.words, self.info = sb._line_info(self.pdir, self.tl)

    def check(self, o):
        return sb.check_opening(o, self.info, 'opening', self.words)

    def test_as_many_lines_as_it_needs_in_any_order(self):
        self.assertEqual(self.check(opening(('L9', 'L9'), ('L5', 'L5'), ('L7', 'L7'), ('L12', 'L12'), ('L6', 'L6'))), [])

    def test_its_mistakes_are_named(self):
        self.assertTrue(any('not both in the clean cut' in p for p in self.check(opening(('L5', 'L5'), ('L99', 'L99')))))
        self.assertTrue(any('later in the video' in p for p in self.check(opening(('L5', 'L5'), ('L1', 'L1')))))
        self.assertTrue(any('comes before' in p for p in self.check(opening(('L6', 'L5')))))
        self.assertTrue(any('in one piece' in p for p in self.check(opening(('L5', 'L5', 'Hanuman ji ki jai')))))
        self.assertTrue(any('a second at least' in p for p in self.check(opening(('L5', 'L5', 'Line'), ('L6', 'L8')))))
        self.assertTrue(any('is a list' in p for p in self.check({'kind': 'cold_open', 'what': 'x', 'parts': ['L5']})))

    def test_a_longer_video_may_open_longer(self):
        def info(total):
            return {1: (0, 0, 0.0, 1.0), 2: (0, 0, total - 1, total)}
        self.assertEqual(sb.hook_limit(info(300)), 40.0)                   # 5 minutes: 40 s, as before
        self.assertAlmostEqual(sb.hook_limit(info(1000)), 80.0)            # about 17 minutes: a minute fits
        self.assertEqual(sb.hook_limit(info(3600)), 90.0)
        self.assertEqual(sb.hook_limit({}), 40.0)

    def test_a_piece_of_a_line_goes_to_the_cut_by_its_words(self):
        o = opening(('L9', 'L9', 'says something worth hearing'), ('L5', 'L6'))
        self.assertEqual(self.check(o), [])
        sb.set_opening(self.pdir, o, self.words, self.info)
        op = json.loads((self.pdir / 'cut.json').read_text())['opening']
        says = next(w for w in self.words if w['s'] > 40.0 and w['w'] == 'says')
        self.assertEqual([p['from'] for p in op['parts']], ['L9', 'L5'])
        self.assertEqual(op['parts'][0]['range'][0], says['s'])
        self.assertEqual(op['range'], op['parts'][0]['range'])
        self.assertEqual(cutlib.removals_of({'opening': op}, {'groups': []}, 60.0)[1], [])
        op['parts'][1].pop('range')
        self.assertTrue(any('"parts"' in e for e in cutlib.removals_of({'opening': op}, {'groups': []}, 60.0)[1]))

    def test_words_the_cut_took_out_are_not_offered(self):
        info = {**self.info, 5: (*self.info[5][:4], [k for k in self.info[5][4] if self.words[k]['w'] != 'number'])}
        self.assertIsNotNone(sb.hook_span({'from': 'L5', 'say': 'Line 5 says'}, info, self.words))
        self.assertIsNone(sb.hook_span({'from': 'L5', 'say': 'Line number 5'}, info, self.words))

    def test_one_line_writes_what_it_always_did(self):
        sb.set_opening(self.pdir, {'kind': 'cold_open', 'from': 'L5', 'to': 'L6', 'what': 'x'}, self.words, self.info)
        op = json.loads((self.pdir / 'cut.json').read_text())['opening']
        self.assertEqual(sorted(op), ['from', 'kind', 'range', 'to', 'what'])

    def test_the_plan_message_lists_them_in_order(self):
        b = {'understood': 'x', 'direction': {'name': 'n', 'what': 'w'}, 'how': [],
             'opening': opening(('L9', 'L9'), ('L5', 'L5', 'something worth hearing'))}
        m = brief.message(b, self.words, self.info)
        self.assertIn('2 lines, about', m)
        self.assertLess(m.index('Line number 9'), m.index('"something worth hearing" (0:20)'))

    def test_a_hook_line_ending_on_a_filler_warns(self):
        k = self.info[9][1]
        self.words[k]['w'] = 'umm'
        w = brief.hook_end_warnings({'opening': opening(('L9', 'L9'), ('L5', 'L5'))}, self.words, self.info)
        self.assertEqual(len(w), 1)
        self.assertIn('L9', w[0])
        self.assertIn('filler', w[0])


class OnTheStoryboard(unittest.TestCase):
    def test_a_beat_per_line_each_with_its_own_words_and_picture(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            hooks = [{'f0': 1000, 'f1': 1100, 'len_f': 100, 't0': 40.0, 't1': 44.0, 'lines': ['L9', 'L9'], 'say': 'nine'},
                     {'f0': 500, 'f1': 600, 'len_f': 100, 't0': 20.0, 't1': 24.0, 'lines': ['L5', 'L5'], 'say': 'five'}]
            tl['cold_open'] = tlm.cold_open_of(hooks)
            tl['cold_open']['break'] = {'path': 'tv.mp4', 'duration': 1.0, 'yours': False}
            bs = sb.beats(pdir, tl)
            self.assertEqual([b['ids'][0] for b in bs[:4]], ['cold_open', 'cold_open', 'tv_break', 'opening'])
            self.assertIn('line 1 of 2: L9-L9', bs[0]['what'][0])
            self.assertEqual([b['script'] for b in bs[:2]], [[('L9', 'nine')], [('L5', 'five')]])
            self.assertEqual([b['line'] for b in bs[:2]], ['L9', 'L5'])
            self.assertTrue(40 < bs[0]['still_t'] < 44 and 20 < bs[1]['still_t'] < 24)

    def test_the_critic_is_told_every_line(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d)
            hooks = [{'f0': 1000, 'f1': 1100, 'len_f': 100, 't0': 40.0, 't1': 44.0, 'lines': ['L9', 'L9'], 'say': 'nine'},
                     {'f0': 500, 'f1': 600, 'len_f': 100, 't0': 20.0, 't1': 24.0, 'lines': ['L5', 'L5'], 'say': 'five'}]
            tiles = [{'n': 1, 't': 21.0}, {'n': 2, 't': 41.0}]
            tl['cold_open'] = tlm.cold_open_of(hooks)
            with mock.patch.object(critic, 'face_per_minute', return_value=[]):
                head = '\n'.join(critic.head_lines(pdir, tl, tiles, 1))
        self.assertIn('a cold open of 2 hook lines', head)
        self.assertLess(head.index('L9-L9'), head.index('L5-L5'))


if __name__ == '__main__':
    unittest.main()
