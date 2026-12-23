"""1.1.0: moving lines (`run.py move`): a part recorded again later plays next to the old take.

    python run.py test -k Move
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import edits, move, takes as takeslib, timeline as tl  # noqa: E402
from editkaro.common import part_zero  # noqa: E402
from editkaro.transcribe import write_transcript  # noqa: E402

SR = 16000


def words_of(text, start, part, dur=0.3, gap=0.1):
    out, t = [], start
    toks = text.split()
    for i, w in enumerate(toks):
        out.append({'w': w + ('.' if i == len(toks) - 1 else ''), 's': round(t, 3), 'e': round(t + dur, 3), 'p': 0.95,
                    'part': part})
        t += dur + gap
    return out


def make_project(d):
    """File A (30 s) then file B (10 s, recorded after the goodbye): B redoes A's "pehla point" line."""
    pdir = Path(d) / 'proj'
    (pdir / 'transcript').mkdir(parents=True)
    src = {'width': 1280, 'height': 720, 'fps': '25/1', 'vfr': False, 'audio_tracks': 1}
    project = {'name': 'proj', 'title': 'proj', 'duration': 40.0, 'fps': '25/1', 'width': 1280, 'height': 720,
               'sources': [{**src, 'path': str(Path(d) / 'A.mp4'), 'name': 'A.mp4', 'duration': 30.0, 'offset': 0.0},
                           {**src, 'path': str(Path(d) / 'B.mp4'), 'name': 'B.mp4', 'duration': 10.0, 'offset': 30.0}]}
    words = (words_of('namaste dosto aaj hum baat karenge', 1.0, 0) + words_of('pehla point bahut zaroori hai', 5.0, 0)
             + words_of('doosra point bhi accha hai', 10.0, 0) + words_of('bas itna hi bye bye see you', 20.0, 0)
             + words_of('pehla point naya take hai yaar', 31.0, 1) + words_of('aur ek baat bhi', 34.0, 1))
    with open(pdir / 'project.json', 'w', encoding='utf-8') as f:
        json.dump(project, f)
    write_transcript(pdir, words, project)
    # the sound tells where each sample came from: file A = its second x 100, file B = 10000 + its second x 100
    t = np.arange(40 * SR) / SR
    x = np.where(t < 30, t * 100, 10000 + (t - 30) * 100).astype(np.int16)
    sf.write(str(pdir / 'audio16k.wav'), x, SR, subtype='PCM_16')
    with open(pdir / 'sounds.json', 'w', encoding='utf-8') as f:
        json.dump({'v': 1, 'clap': [[32.0, 32.2, 0.5]], 'cough': [], 'laughter': [], 'noise': [], 'music': []}, f)
    return pdir


def load(pdir, name):
    return json.loads((pdir / name).read_text(encoding='utf-8'))


class Move(unittest.TestCase):
    def moved(self, d):
        pdir = make_project(d)
        project = load(pdir, 'project.json')
        lines = load(pdir, 'transcript/sentences.json')
        self.assertEqual([ln['text'][:12] for ln in lines][4], 'pehla point ')
        new, cuts = move.plan(project, load(pdir, 'transcript/words.json'), lines, 5, 6, after=2)
        move.reorder(pdir, project, new, {'what': 'L5-L6 after L2', 'at': 'now'})
        return pdir, cuts

    def test_lines_move_and_keep_their_file_seconds(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, (s_cut, e_cut, t_cut) = self.moved(d)
            self.assertEqual((s_cut, e_cut), (30.0, 40.0))          # the whole of B: its part edges
            self.assertTrue(7.0 < t_cut < 10.0)                     # in the pause after L2
            self.assertAlmostEqual(t_cut * 25, round(t_cut * 25), places=4)   # on A's frame grid
            p = load(pdir, 'project.json')
            srcs = p['sources']
            self.assertEqual([s['name'] for s in srcs], ['A.mp4', 'B.mp4', 'A.mp4'])
            self.assertAlmostEqual(srcs[0]['duration'], t_cut, places=5)
            self.assertNotIn('in', srcs[1])
            self.assertAlmostEqual(srcs[2]['in'], t_cut, places=5)
            self.assertAlmostEqual(srcs[2]['offset'], t_cut + 10.0, places=5)
            self.assertAlmostEqual(sum(s['duration'] for s in srcs), 40.0, places=5)
            self.assertEqual(len(p['recorded_order']), 2)
            words = load(pdir, 'transcript/words.json')
            new_first = next(w for w in words if w['w'] == 'naya')
            self.assertEqual(new_first['part'], 1)
            self.assertAlmostEqual(new_first['s'] - part_zero(srcs[1]), 31.8 - 30.0, places=3)   # same second of B
            doosra = next(w for w in words if w['w'] == 'doosra')
            self.assertEqual(doosra['part'], 2)
            self.assertAlmostEqual(doosra['s'] - part_zero(srcs[2]), 10.0, places=3)             # same second of A
            self.assertEqual([w['s'] for w in words], sorted(w['s'] for w in words))
            # the sound moved with them
            x, _ = sf.read(str(pdir / 'audio16k.wav'), dtype='int16')
            self.assertEqual(len(x), 40 * SR)
            self.assertAlmostEqual(int(x[int((new_first['s'] + 0.05) * SR)]), 10000 + (31.85 * 100 - 3000), delta=2)
            self.assertAlmostEqual(int(x[int((doosra['s'] + 0.05) * SR)]), 1005, delta=2)
            self.assertAlmostEqual(load(pdir, 'sounds.json')['clap'][0][0], 32.0 - 30.0 + t_cut, places=3)
            # the transcript reads in the new order, and takes ran again
            lines = load(pdir, 'transcript/sentences.json')
            self.assertTrue(lines[2]['text'].startswith('pehla point naya'))
            self.assertTrue((pdir / 'takes.json').exists())

    def test_pieces_point_at_file_seconds(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, (_, _, t_cut) = self.moved(d)
            srcs = load(pdir, 'project.json')['sources']
            words = load(pdir, 'transcript/words.json')
            pieces = tl.snap_pieces([[t_cut + 10.0 + 1.0, t_cut + 10.0 + 3.0]], srcs, words)
            self.assertEqual(len(pieces), 1)
            p = pieces[0]
            self.assertEqual(p['part'], 2)
            self.assertAlmostEqual(p['src_in'], t_cut + 1.0, delta=0.05)   # seconds of file A, not of the part
            self.assertAlmostEqual(p['a'], t_cut + 11.0, delta=0.05)
            self.assertGreaterEqual(p['f_in'], round(t_cut * 25))

    def test_undo_puts_back_the_recording(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, _ = self.moved(d)
            project = load(pdir, 'project.json')
            back = move.with_offsets(move.merge([dict(s) for s in project['recorded_order']]))
            move.reorder(pdir, project, back, None)
            p = load(pdir, 'project.json')
            self.assertEqual([(s['name'], s['offset'], s['duration'], s.get('in')) for s in p['sources']],
                             [('A.mp4', 0.0, 30.0, None), ('B.mp4', 30.0, 10.0, None)])
            self.assertNotIn('moves', p)
            words = load(pdir, 'transcript/words.json')
            self.assertAlmostEqual(next(w for w in words if w['w'] == 'naya')['s'], 31.8, places=3)
            x, _ = sf.read(str(pdir / 'audio16k.wav'), dtype='int16')
            self.assertAlmostEqual(int(x[int(31.85 * SR)]), 10185, delta=2)
            self.assertAlmostEqual(load(pdir, 'sounds.json')['clap'][0][0], 32.0, places=3)

    def test_a_part_split_inside_a_word_leaves_no_tiny_piece(self):
        """EK-020: a part split inside a sentence (0.1 s into "bahut") left the end of the file before it, 0.25 s with no
        word of its own, as a flash between two cuts: the word after the join began before its own part."""
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            project = load(pdir, 'project.json')
            before = load(pdir, 'transcript/words.json')
            segs = move.split([{**s, 'file_duration': s['duration']} for s in project['sources']], 5.92)
            new = move.with_offsets([segs[0], segs[2], segs[1]])                 # A to "point", B, A from "bahut"
            move.reorder(pdir, project, new, {'what': 'a split inside L2', 'at': 'now'})
            srcs, words = load(pdir, 'project.json')['sources'], load(pdir, 'transcript/words.json')
            join = srcs[2]['offset']
            bahut = next(w for w in words if w['w'] == 'bahut')
            self.assertEqual((bahut['part'], bahut['s'], bahut['e']), (2, round(join, 3), round(join + 0.18, 3)))
            for w in words:                                                       # every word inside its own part
                s = srcs[w['part']]
                self.assertTrue(s['offset'] - 1e-3 <= w['s'] and w['e'] <= s['offset'] + s['duration'] + 1e-3, w)
            # the whole of B goes: its last quarter second doesn't stay behind
            goes = [{'range': [srcs[1]['offset'] + 0.5, words[words.index(bahut) - 1]['e']]}]
            regions = tl.removal_regions(words, goes, 40.0, 0.25, 0.15, max_pause=0.6)
            pieces = tl.snap_pieces(tl.kept_stretches([[a, b, 'removal'] for a, b, _ in regions], 40.0), srcs, words)
            self.assertEqual([p['part'] for p in pieces], [0, 2], pieces)
            back = move.with_offsets(move.merge([dict(s) for s in load(pdir, 'project.json')['recorded_order']]))
            move.reorder(pdir, load(pdir, 'project.json'), back, None)           # undone: every word as it was
            self.assertEqual([(w['w'], w['s'], w['e']) for w in load(pdir, 'transcript/words.json')],
                             [(w['w'], w['s'], w['e']) for w in before])

    def test_refuses_a_place_inside_the_lines(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            project = load(pdir, 'project.json')
            words, lines = load(pdir, 'transcript/words.json'), load(pdir, 'transcript/sentences.json')
            with self.assertRaises(SystemExit):
                move.plan(project, words, lines, 2, 4, after=3)
            with self.assertRaises(SystemExit):
                move.plan(project, words, lines, 3, 3, after=2)        # already there

    def test_remove_by_part_seconds_after_a_move(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, (_, _, t_cut) = self.moved(d)
            (pdir / 'cut.json').write_text('{}', encoding='utf-8')
            edits.remove(pdir, '12.0-12.5', part=1)          # file A's seconds 12-12.5: now in the third part
            r = load(pdir, 'cut.json')['manual_removals'][0]['range']
            self.assertAlmostEqual(r[0], 12.0 - t_cut + t_cut + 10.0, places=3)

    def test_a_file_after_the_goodbye_is_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            takeslib.run(pdir, quiet=True)
            data = load(pdir, 'takes.json')
            self.assertEqual([f['part'] for f in data['after_goodbye']], [1])
            self.assertIn('[AFTER THE GOODBYE] part 2', (pdir / 'takes.txt').read_text(encoding='utf-8'))


class KeptPauseNextToARemoval(unittest.TestCase):
    def test_a_removal_stops_at_a_kept_pause(self):
        words = words_of('to bye bye', 0.0, 0) + words_of('are recording chalu', 10.0, 0) + words_of('outro hai', 20.0, 0)
        removal = [{'range': [5.0, 11.2]}]
        loose = tl.removal_regions(words, removal, 30.0, 0.25, 0.15)
        self.assertAlmostEqual(loose[0][0], words[2]['e'] + 0.25, places=3)     # without: back to the last kept word
        kept = tl.removal_regions(words, removal, 30.0, 0.25, 0.15, keep=[(1.2, 5.0)])
        self.assertAlmostEqual(kept[0][0], 5.0, places=3)                        # the walk-out beat stays
        self.assertAlmostEqual(kept[0][1], loose[0][1], places=3)


class AClapInALongPause(unittest.TestCase):
    """1.1.0: a removal with no word inside (a clap) in an 8.9 s pause took only the clap: the pause around it was
    never shortened (a removal between two words stops the pause shortening), 8 s of dead air in the edit."""
    words = words_of('to bye bye', 0.0, 0) + words_of('are recording chalu', 10.0, 0)
    clap = [{'range': [5.0, 5.5]}]

    def test_the_pause_goes_with_the_clap(self):
        alone = tl.removal_regions(self.words, self.clap, 30.0, 0.25, 0.15)
        self.assertEqual(alone[0][:2], [5.0, 5.5])                               # without the pause limit: as given
        r = tl.removal_regions(self.words, self.clap, 30.0, 0.25, 0.15, max_pause=0.6)
        self.assertAlmostEqual(r[0][0], 1.1 + 0.25, places=3)                    # air after "bye" stays
        self.assertAlmostEqual(r[0][1], 10.0 - 0.15, places=3)                   # and before "are"
        self.assertEqual(tl.pause_cuts(self.words, [False] * 6, r, {'max_pause': 0.6}), [])

    def test_never_into_a_kept_pause_or_laughter(self):
        r = tl.removal_regions(self.words, self.clap, 30.0, 0.25, 0.15, keep=[(1.2, 3.0)], max_pause=0.6,
                               protect=[(7.0, 8.0)])
        self.assertEqual(r[0][:2], [3.0, 7.0])
        over = tl.removal_regions(self.words, self.clap, 30.0, 0.25, 0.15, keep=[(4.0, 6.0)], max_pause=0.6)
        self.assertEqual(over[0][:2], [5.0, 5.5])                                # a kept pause over the clap: as given

    def test_a_short_pause_is_left_alone(self):
        words = words_of('to bye', 0.0, 0) + words_of('are camera', 1.0, 0)
        r = tl.removal_regions(words, [{'range': [0.75, 0.85]}], 30.0, 0.25, 0.15, max_pause=0.6)
        self.assertEqual(r[0][:2], [0.75, 0.85])


if __name__ == '__main__':
    unittest.main()
