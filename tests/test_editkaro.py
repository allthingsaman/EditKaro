"""EditKaro's fast tests: no speech model, no internet (a few seconds; the VFR test draws a tiny file).

    python run.py test
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import cut as cutlib, takes as takeslib, timeline as tl  # noqa: E402
from editkaro.common import sound_key, norm_token  # noqa: E402
from editkaro.transcribe import sentences  # noqa: E402

CFG = {'max_pause': 0.6, 'pad': 0.25, 'cut_fillers': True, 'retake_window': 180}


def W(text, s, e, p=0.95, part=0):
    return {'w': text, 's': round(s, 3), 'e': round(e, 3), 'p': p, 'part': part}


def line(text, start, gap=0.08, dur=0.30, end='.', p=0.95):
    out, t = [], start
    toks = text.split()
    for i, w in enumerate(toks):
        out.append(W(w + (end if i == len(toks) - 1 else ''), t, t + dur, p))
        t += dur + gap
    return out


def numbered(words):
    lines = sentences(words)
    for n, ln in enumerate(lines, 1):
        ln['n'] = n
    return lines


def find_groups(words, sounds=None):
    groups, _ = takeslib.build(None, {}, words, numbered(words), sounds or {}, CFG)
    return groups


def kinds(groups):
    return [g['kind'] for g in groups]


class SoundKeys(unittest.TestCase):
    def test_same_word_in_both_scripts(self):
        for a, b in (('kya', 'क्या'), ('mein', 'में'), ('nahin', 'नहीं'), ('uska', 'उसका'), ('Sita', 'सीता'),
                     ('Ravan', 'रावण'), ('kahani', 'कहानी')):
            self.assertEqual(sound_key(norm_token(a)), sound_key(norm_token(b)), (a, b))

    def test_different_words_differ(self):
        self.assertNotEqual(sound_key('Sita'), sound_key('Lanka'))


class Retakes(unittest.TestCase):
    def test_english_retake(self):
        words = (line('So today we talk about the new movie', 0.0)
                 + line('The story starts in a small village and', 4.0, end='')
                 + line('The story starts in a small village near the river', 8.0)
                 + line('And that is where it all begins', 13.0))
        groups = [g for g in find_groups(words) if g['kind'] in ('RETAKE', 'RESTART')]
        self.assertEqual(len(groups), 1, groups)
        g = groups[0]
        self.assertEqual(list(g['takes']), ['A', 'B'])
        self.assertIn('village and', g['takes']['A']['text'])
        self.assertIn('river', g['takes']['B']['text'])
        self.assertTrue(g['hint'].startswith('keep B'))

    def test_roman_hinglish_retake_spelt_differently(self):
        words = (line('Toh dosto aaj hum baat karenge', 0.0)
                 + line('Ravan ne Sita ko uthaya aur', 3.0, end='')
                 + line('Raavan ne Seeta ko uthaaya aur Lanka le gaya', 6.0)
                 + line('Yahin se kahani shuru hoti hai', 10.0))
        groups = [g for g in find_groups(words) if g['kind'] in ('RETAKE', 'RESTART')]
        self.assertEqual(len(groups), 1, groups)
        self.assertIn('Lanka', groups[0]['takes']['B']['text'])

    def test_mixed_devanagari_and_roman_retake(self):
        words = (line('Toh dosto aaj hum baat karenge', 0.0)
                 + line('रावण ने सीता को उठाया और', 3.0, end='')
                 + line('Ravan ne Sita ko uthaya aur Lanka le gaya', 6.0)
                 + line('Yahin se kahani shuru hoti hai', 10.0))
        groups = [g for g in find_groups(words) if g['kind'] in ('RETAKE', 'RESTART')]
        self.assertEqual(len(groups), 1, groups)
        self.assertIn('रावण', groups[0]['takes']['A']['text'])

    def test_words_before_the_repeat_are_not_in_the_take(self):
        words = (line('Ye movie bahut achhi hai lekin Ravan ne Sita ko uthaya aur phir Lanka', 0.0, end='')
                 + line('Ravan ne Sita ko uthaya aur phir Lanka le gaya', 6.0)
                 + line('Yahin se kahani shuru hoti hai', 10.0))
        groups = [g for g in find_groups(words) if g['kind'] in ('RETAKE', 'RESTART')]
        self.assertEqual(len(groups), 1, groups)
        a = groups[0]['takes']['A']['text']
        self.assertTrue(a.startswith('Ravan'), a)                     # "Ye movie bahut achhi hai lekin" stays

    def test_three_takes_one_group(self):
        words = (line('Ye movie ka sabse bada problem hai', 0.0, end='')
                 + line('Ye movie ka sabse bada problem', 4.0, end='')
                 + line('Ye movie ka sabse bada problem hai iska VFX', 8.0)
                 + line('Aur ye baat sab jaante hain', 13.0))
        groups = [g for g in find_groups(words) if g['kind'] == 'RETAKE']
        self.assertEqual(len(groups), 1, groups)
        self.assertEqual(list(groups[0]['takes']), ['A', 'B', 'C'])

    def test_passage_retake(self):
        a = (line('Pehle Ram ko vanvaas mila chaudah saal ka', 0.0)
             + line('Phir Sita aur Lakshman bhi saath gaye jungle mein', 4.0)
             + line('Wahan unki mulaqat hui kai rishiyon se', 8.0))
        chatter = line('nahi nahi ek baar phir se', 12.0)
        b = (line('Pehle Ram ko vanvaas mila poore chaudah saal ka', 15.0)
             + line('Phir Sita aur Lakshman bhi unke saath gaye jungle mein', 19.0)
             + line('Aur wahan unki mulaqat hui kai rishiyon se', 23.5))
        words = a + chatter + b + line('Ab aage ki kahani dekhte hain', 28.0)
        groups = [g for g in find_groups(words) if g['kind'] == 'RETAKE']
        self.assertEqual(len(groups), 1, [(g['kind'], g['takes']) for g in groups])
        g = groups[0]
        self.assertEqual(len(g['takes']), 2)
        self.assertIn('rishiyon', g['takes']['A']['text'])
        self.assertIn('phir se', g['takes']['A']['text'])          # the chatter goes with take A
        self.assertTrue(any('passage' in n for n in g['notes']), g['notes'])

    def test_unrelated_lines_are_not_retakes(self):
        words = (line('Is movie ki kahani bahut achhi hai', 0.0)
                 + line('Lekin is movie ka VFX bahut kharab hai', 4.0)
                 + line('Aur is movie ka music theek thaak hai', 8.0)
                 + line('Toh overall main isko teen star dunga', 12.0))
        self.assertEqual([g for g in find_groups(words) if g['kind'] in ('RETAKE', 'RESTART')], [])


class Restarts(unittest.TestCase):
    def test_false_start_in_one_line(self):
        words = (line('Ravan ne Sita ko', 0.0, end='') + [W('Ravan', 1.9, 2.2), W('ne', 2.28, 2.5), W('Sita', 2.58, 2.9),
                                                          W('ko', 2.98, 3.2), W('uthaya.', 3.28, 3.7)]
                 + line('Phir sab badal gaya', 5.0))
        groups = find_groups(words)
        g = next(g for g in groups if g['kind'] in ('RESTART', 'RETAKE'))
        self.assertEqual(g['takes']['A']['range'][0], 0.0)
        self.assertLess(g['takes']['A']['range'][1], 1.9)
        self.assertEqual(g['takes']['B']['range'][0], 1.9)

    def test_quoted_phrase_is_not_a_restart(self):
        # found on the owner's voice sample: a phrase repeated on purpose, the second time shorter
        words = (line('agar main bolna chahta hoon ki mujhe is application mein kuchh changes karne hain, to main kahoonga',
                      0.0, end='')
                 + line('ki mujhe is application mein kuchh changes karne hain', 6.0))
        self.assertEqual([g for g in find_groups(words) if g['kind'] in ('RESTART', 'RETAKE')], [])

    def test_finished_sentence_is_not_a_restart(self):
        words = line('Ravan ne kaha', 0.0) + line('Ravan ne phir socha', 2.0)
        self.assertEqual([g for g in find_groups(words) if g['kind'] == 'RESTART'], [])


class Fumbles(unittest.TestCase):
    def test_stutter(self):
        words = [W('Ye', 0.0, 0.2), W('baat', 0.3, 0.5), W('ki', 0.6, 0.7), W('ki', 0.75, 0.85), W('ki', 0.9, 1.0),
                 W('kahani', 1.1, 1.5), W('hai.', 1.6, 1.8)]
        g = next(g for g in find_groups(words) if g['kind'] == 'FUMBLE')
        self.assertIn('3 times', g['what'])
        self.assertEqual(g['options']['X']['range'][0], 0.6)
        self.assertLess(g['options']['X']['range'][1], 0.9)

    def test_hindi_reduplication_is_not_a_stutter(self):
        words = line('Dhire dhire sab samajh aa gaya', 0.0) + line('Alag alag log alag alag baat', 3.0)
        self.assertEqual([g for g in find_groups(words) if g['kind'] == 'FUMBLE'], [])

    def test_cut_off_word(self):
        words = [W('Wo', 0.0, 0.2), W('Lan-', 0.3, 0.42, p=0.4), W('Lanka', 0.5, 0.9), W('gaya.', 1.0, 1.3)]
        g = next(g for g in find_groups(words) if g['kind'] == 'FUMBLE')
        self.assertIn('cut off', g['what'])


class Cues(unittest.TestCase):
    def test_phrase_cue(self):
        words = line('Ye movie bahut lambi hai', 0.0) + line('ek baar phir se', 3.0) + line('Ye film kaafi lambi hai', 5.0)
        groups = find_groups(words)
        self.assertTrue(any(g['kind'] == 'CUE' or any('cue' in n for n in g['notes'] + sum(
            [t['notes'] for t in g['takes'].values()], [])) for g in groups), groups)

    def test_single_word_cue_only_alone(self):
        words = line('Chalo dekhte hain kya hota hai aage', 0.0)       # "chalo" here is just a word
        self.assertEqual([g for g in find_groups(words) if g['kind'] == 'CUE'], [])
        words = line('Ye scene bahut bada hai', 0.0) + [W('ruko.', 3.0, 3.4)] + line('Ye scene sabse bada hai', 4.6)
        groups = find_groups(words)
        notes = ' '.join(n for g in groups for n in g['notes'] + sum([t['notes'] for t in g['takes'].values()], []))
        self.assertTrue(any(g['kind'] == 'CUE' for g in groups) or 'ruko' in notes, groups)

    def test_clap_in_a_pause(self):
        words = line('Pehla point ye hai', 0.0) + line('Doosra point ye hai', 5.0)
        groups = find_groups(words, {'clap': [[3.0, 3.4, 0.6]]})
        self.assertTrue(any(g['kind'] == 'CUE' and 'clap' in g['what'] for g in groups), groups)

    def test_cue_file_loads(self):
        cues = takeslib.load_cues()
        self.assertIn(tuple(sound_key(t) for t in 'ek baar phir se'.split()), cues)


class LongFootage(unittest.TestCase):
    def test_takes_split_into_parts_and_merged_back(self):
        words, t = [], 0.0
        for k in range(12):                                   # 12 retakes, far apart
            words += line(f'Scene number {k} mein Ravan ne kuch kiya aur', t, end='')
            words += line(f'Scene number {k} mein Ravan ne kuch kiya aur sab badal gaya', t + 4.0)
            t += 30.0
        project = {'title': 'long', 'duration': t, 'name': 'long'}
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            groups, _ = takeslib.build(pdir, project, words, numbered(words), {}, CFG)
            self.assertEqual(len([g for g in groups if g['kind'] in ('RETAKE', 'RESTART')]), 12)
            data = {'groups': groups, 'counts': {'RETAKE': 12}, 'lines': 24, 'max_pause': 0.6,
                    'pauses': takeslib.pause_info(words, CFG, {}),
                    'head_tail': takeslib.head_tail_info(words, numbered(words), t)}
            old = takeslib.TOKEN_CAP
            takeslib.TOKEN_CAP = 600
            try:
                _, parts = takeslib.write(pdir, project, data)
            finally:
                takeslib.TOKEN_CAP = old
            self.assertGreater(len(parts), 1)
            seen = [gid for p in parts for gid in p['groups']]
            self.assertEqual(seen, [g['id'] for g in groups])        # every group in exactly one part
            first = (pdir / 'takes-parts' / f"{parts[0]['name']}.txt").read_text()
            self.assertIn('TASK:', first)
            self.assertIn('[HEAD]', first)
            for p in parts:
                dec = [{'group': gid, 'keep': ['B'], 'reason': 'x', 'sure': True} for gid in p['groups']]
                (pdir / 'takes-parts' / f"{p['name']}.json").write_text(json.dumps({'decisions': dec}))
            cutlib.merge_parts(pdir)
            merged = json.loads((pdir / 'cut.json').read_text())
            self.assertEqual(len(merged['decisions']), 12)
            _, errors, _ = cutlib.check(pdir, project, words, {'groups': groups}, merged, CFG)
            self.assertEqual(errors, [])


class SaidOnce(unittest.TestCase):
    def setUp(self):
        self.words = (line('Ravan ne Sita ko uthaya aur', 0.0, end='')
                      + line('Ravan ne Sita ko uthaya aur Lanka le gaya', 3.0)
                      + line('Hanuman ji ne Lanka mein aag laga di', 7.0))

    def test_removing_a_retake_is_fine(self):
        cov = cutlib.said_once(self.words, [{'range': [0.0, 2.3]}], 180, set())
        self.assertGreaterEqual(cov[0][0], cutlib.SAID_ONCE_COVER)

    def test_removing_a_line_said_once_is_caught(self):
        cov = cutlib.said_once(self.words, [{'range': [7.0, 10.0]}], 180, set())
        self.assertLess(cov[0][0], cutlib.SAID_ONCE_COVER)

    def test_check_refuses_without_a_reason_and_accepts_with_one(self):
        takes = {'groups': [{'id': 'G1', 'kind': 'CUE', 'range': [7.0, 10.0], 'takes': {},
                             'options': {'X': {'range': [7.0, 10.0]}}}]}
        project = {'duration': 12.0}
        cut = {'decisions': [{'group': 'G1', 'remove': ['X'], 'reason': 'x', 'sure': True}]}
        _, errors, _ = cutlib.check(None, project, self.words, takes, cut, CFG)
        self.assertTrue(any('SAID ONCE' in e for e in errors), errors)
        cut['decisions'][0]['said_once_ok'] = 'talking to the cameraman'
        _, errors, _ = cutlib.check(None, project, self.words, takes, cut, CFG)
        self.assertEqual(errors, [])

    def test_every_group_must_be_decided(self):
        takes = {'groups': [{'id': 'G1', 'kind': 'FUMBLE', 'range': [0, 1], 'takes': {}, 'options': {}}]}
        _, errors, _ = cutlib.check(None, {'duration': 12.0}, self.words, takes, {'decisions': []}, CFG)
        self.assertTrue(any('not decided' in e for e in errors))

    def test_keep_and_remove_the_same_take_is_an_error(self):
        takes = {'groups': [{'id': 'G1', 'kind': 'RETAKE', 'range': [0, 6.4],
                             'takes': {'A': {'range': [0.0, 2.2]}, 'B': {'range': [3.0, 6.4]}}, 'options': {}}]}
        cut = {'decisions': [{'group': 'G1', 'keep': ['B'], 'remove': ['B'], 'sure': True}]}
        _, errors, _ = cutlib.check(None, {'duration': 12.0}, self.words, takes, cut, CFG)
        self.assertTrue(any('also keeps' in e for e in errors), errors)


class Pauses(unittest.TestCase):
    def test_long_pause_shortened_with_air_kept(self):
        words = [W('one', 0.0, 0.4), W('two.', 2.0, 2.4)]
        cuts = tl.pause_cuts(words, [False, False], [], CFG)
        self.assertEqual(len(cuts), 1)
        a, b, kind = cuts[0]
        self.assertEqual(kind, 'pause')
        self.assertAlmostEqual(a, 0.4 + 0.25)                 # air after the word
        self.assertAlmostEqual(b, 2.0 - 0.15)                 # air before the next
        self.assertTrue(a >= words[0]['e'] and b <= words[1]['s'])   # never inside a word

    def test_short_pause_and_tiny_saving_stay(self):
        words = [W('one', 0.0, 0.4), W('two', 0.9, 1.3), W('three.', 1.98, 2.3)]
        self.assertEqual(tl.pause_cuts(words, [False] * 3, [], CFG), [])

    def test_filler_cut_out(self):
        words = [W('so', 0.0, 0.3), W('um', 0.5, 0.8), W('yes.', 1.0, 1.3)]
        cuts = tl.pause_cuts(words, [False] * 3, [], CFG)
        self.assertEqual(len(cuts), 1)
        self.assertEqual(cuts[0][2], 'filler')
        self.assertLessEqual(cuts[0][0], 0.48)
        self.assertGreaterEqual(cuts[0][1], 0.82)

    def test_keep_pauses_and_laughter_protected(self):
        words = [W('one', 0.0, 0.4), W('two.', 3.0, 3.4)]
        self.assertEqual(tl.pause_cuts(words, [False, False], [], CFG, keep=[(0.5, 2.9)]), [])
        self.assertEqual(tl.pause_cuts(words, [False, False], [], CFG, protect=[(1.0, 1.5)]), [])

    def test_no_slivers(self):
        cuts = [[1.0, 2.0, 'pause'], [2.3, 3.0, 'pause'], [5.0, 6.0, 'removal']]
        out = tl.drop_slivers(cuts, 10.0)
        self.assertEqual(len(out), 2)                          # the 0.3 s piece between two pause cuts is kept whole
        self.assertIn([5.0, 6.0, 'removal'], out)

    def test_removal_snaps_to_whole_words(self):
        words = [W('a', 0.0, 0.4), W('b', 0.5, 0.9), W('c', 1.0, 1.4), W('d.', 2.5, 2.9)]
        regions = tl.removal_regions(words, [{'range': [0.62, 1.2]}], 3.0, 0.25, 0.15)
        a, b, _ = regions[0]
        self.assertGreaterEqual(a, 0.42)            # after word a (kept), never inside it
        self.assertLessEqual(a, 0.48)               # before word b (removed)
        self.assertAlmostEqual(b, 2.35)             # c removed, the pause after it too, 0.15 s kept before d


class Frames(unittest.TestCase):
    def test_snap_to_frame_grid(self):
        sources = [{'offset': 0.0, 'duration': 10.0, 'fps': '25/1'}]
        p = tl.snap_pieces([[1.013, 3.987]], sources, [])[0]
        self.assertEqual((p['f_in'], p['f_out']), (25, 100))
        self.assertAlmostEqual(p['src_in'], 1.0)
        self.assertAlmostEqual(p['src_out'], 4.0)

    def test_ntsc_rate(self):
        sources = [{'offset': 0.0, 'duration': 10.0, 'fps': '30000/1001'}]
        p = tl.snap_pieces([[1.0, 2.0]], sources, [])[0]
        self.assertEqual(p['f_in'], 30)
        self.assertAlmostEqual(p['src_in'], 30 * 1001 / 30000, places=5)

    def test_rounding_never_cuts_into_a_kept_word(self):
        sources = [{'offset': 0.0, 'duration': 10.0, 'fps': '10/1'}]   # coarse frames make it visible
        words = [W('word', 1.0, 1.5)]
        p = tl.snap_pieces([[0.98, 1.6]], sources, words)[0]
        self.assertLessEqual(p['src_in'], 1.0)
        self.assertGreaterEqual(p['src_out'], 1.5)

    def test_rec_frames_and_clean_time(self):
        sources = [{'offset': 0.0, 'duration': 10.0, 'fps': '25/1'}]
        pieces = tl.snap_pieces([[0.0, 2.0], [4.0, 5.0]], sources, [])
        n = tl.rec_map(pieces, Fraction(25), sources)
        self.assertEqual(n, 75)
        self.assertEqual(pieces[1]['rec_f'], 50)
        self.assertAlmostEqual(tl.clean_time(pieces, 4.5, Fraction(25)), 2.5)
        self.assertAlmostEqual(tl.clean_time(pieces, 3.0, Fraction(25)), 2.0)     # removed -> the join


class Parts(unittest.TestCase):
    SOURCES = [{'offset': 0.0, 'duration': 100.0, 'fps': '25/1'}, {'offset': 100.0, 'duration': 50.0, 'fps': '25/1'}]

    def test_part_of(self):
        self.assertEqual(tl.part_of(self.SOURCES, 99.9), 0)
        self.assertEqual(tl.part_of(self.SOURCES, 100.0), 1)

    def test_stretch_over_the_join_is_split(self):
        out = tl.split_at_parts([[90.0, 110.0]], self.SOURCES)
        self.assertEqual(out, [[90.0, 100.0, 0], [100.0, 110.0, 1]])

    def test_source_times_inside_each_file(self):
        pieces = tl.snap_pieces([[98.0, 104.0]], self.SOURCES, [])
        self.assertEqual([(p['part'], p['src_in'], p['src_out']) for p in pieces], [(0, 98.0, 100.0), (1, 0.0, 4.0)])

    def test_words_get_their_part(self):
        from editkaro.transcribe import with_parts
        out = with_parts([W('a', 99.0, 99.5), W('b', 99.9, 100.3), W('c', 100.5, 101.0)], self.SOURCES)
        self.assertEqual([w['part'] for w in out], [0, 1, 1])
        self.assertGreaterEqual(out[1]['s'], 100.0)          # never stretched over the join


class KeepRemove(unittest.TestCase):
    def test_keep_and_remove_change_cut_json(self):
        from editkaro import edits
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'project.json').write_text(json.dumps({'duration': 60.0, 'sources': [{'offset': 0.0, 'duration': 40.0},
                                                                                       {'offset': 40.0, 'duration': 20.0}]}))
            (pdir / 'cut.json').write_text(json.dumps({'decisions': []}))
            (pdir / 'removals.json').write_text(json.dumps([{'num': 1, 'range': [1.0, 2.0], 'kind': 'retake', 'group': 'G1',
                                                             'text': 'x'}]))
            (pdir / 'transcript').mkdir()
            (pdir / 'transcript' / 'words.json').write_text(json.dumps([W('hello', 31.3, 31.8)]))
            edits.keep(pdir, [1])
            cut = json.loads((pdir / 'cut.json').read_text())
            self.assertEqual(cut['restored'][0]['num'], 1)
            edits.remove(pdir, '31.2-33.0')
            edits.remove(pdir, '0:05-0:06.5', part=2)
            cut = json.loads((pdir / 'cut.json').read_text())
            self.assertEqual(cut['manual_removals'][0]['range'], [31.2, 33.0])
            self.assertEqual(cut['manual_removals'][1]['range'], [45.0, 46.5])
            self.assertIn('hello', cut['manual_removals'][0]['text'])
            edits.remove(pdir, '1')                         # take #1 out again
            self.assertEqual(json.loads((pdir / 'cut.json').read_text())['restored'], [])

    def test_restored_removal_is_skipped(self):
        self.assertTrue(cutlib.is_restored({'range': [1.0, 2.0]}, [{'range': [1.0, 2.0]}]))
        self.assertFalse(cutlib.is_restored({'range': [1.0, 2.0]}, [{'range': [5.0, 6.0]}]))


def tiny_timeline(path):
    return {'version': 1, 'fps': '25/1', 'width': 640, 'height': 360, 'sample_rate': 48000, 'frames': 75,
            'duration': 3.0,
            'media': {'m1': {'path': str(path), 'edit_copy': None, 'duration': 10.0, 'fps': '25/1', 'kind': 'raw',
                             'part': 0, 'width': 640, 'height': 360}},
            'tracks': {'V1': [{'media': 'm1', 'src_in': 1.0, 'src_out': 3.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 50, 'note': 'a'},
                              {'media': 'm1', 'src_in': 5.0, 'src_out': 6.0, 'rec_in': 2.0, 'rec_f': 50, 'len_f': 25, 'note': 'b'}],
                       'A1': [], 'V2': [], 'V3': [], 'A2': [], 'A3': []},
            'markers': [{'at': 2.0, 'frame': 50, 'color': 'red', 'name': 'cut #1', 'note': 'removed "x"', 'kind': 'removal', 'num': 1},
                        {'at': 2.4, 'frame': 60, 'color': 'yellow', 'name': 'check #2', 'note': 'unsure', 'kind': 'removal', 'num': 2}],
            'removed': [{'media': 'm1', 'src_in': 3.0, 'src_out': 5.0, 'name': '#1 G1', 'note': 'x'}]}


class Export(unittest.TestCase):
    def test_otio_round_trip(self):
        import opentimelineio as otio
        from editkaro import export
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'my raw video.mp4'
            src.write_bytes(b'')
            t = tiny_timeline(src)
            path = Path(d) / 'timeline.otio'
            otio.adapters.write_to_file(export.otio_timeline(t, 'test', False), str(path))
            back = otio.adapters.read_from_file(str(path))
            v, a = back.tracks[0], back.tracks[1]
            self.assertEqual(v.kind, otio.schema.TrackKind.Video)
            self.assertEqual(a.kind, otio.schema.TrackKind.Audio)
            clips = list(v.find_clips())
            self.assertEqual(len(clips), 2)
            self.assertEqual(clips[0].source_range.start_time.to_seconds(), 1.0)
            self.assertEqual(clips[1].source_range.duration.to_seconds(), 1.0)
            url = clips[0].media_reference.target_url
            self.assertTrue(url.startswith('file:///'), url)
            self.assertNotIn(' ', url)                          # 'my raw video.mp4': spaces %-encoded
            from editkaro.qa import path_of_url
            self.assertEqual(path_of_url(url), str(src))
            self.assertEqual([c.source_range for c in a.find_clips()], [c.source_range for c in clips])
            self.assertAlmostEqual(back.duration().to_seconds(), 3.0)
            ms = list(back.tracks.markers)
            self.assertEqual([m.name for m in ms], ['cut #1', 'check #2'])
            self.assertEqual([m.color for m in ms], ['RED', 'YELLOW'])
            self.assertEqual(ms[0].marked_range.start_time.to_frames(), 50)
            self.assertEqual(ms[0].comment, 'removed "x"')

    def test_fcp7_xml_is_valid(self):
        from editkaro import export
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'रामायण raw & take.mp4'
            t = tiny_timeline(src)
            text = export.fcp7_xml(t, 'test <1>', False)
            root = ET.fromstring(text.split('\n', 2)[2])
            self.assertEqual(root.tag, 'xmeml')
            seq = root.find('sequence')
            self.assertEqual(seq.find('duration').text, '75')
            v = seq.findall('./media/video/track/clipitem')
            a = seq.findall('./media/audio/track/clipitem')
            self.assertEqual(len(v), 2)
            self.assertEqual(len(a), 2)
            self.assertEqual([(c.find('start').text, c.find('end').text, c.find('in').text, c.find('out').text) for c in v],
                             [('0', '50', '25', '75'), ('50', '75', '125', '150')])
            url = v[0].find('./file/pathurl').text
            self.assertTrue(url.startswith('file://localhost/'))
            self.assertNotIn(' ', url)
            self.assertEqual(len(seq.findall('marker')), 2)
            self.assertEqual(seq.find('./media/video/format/samplecharacteristics/width').text, '640')
            self.assertEqual(len(v[0].findall('link')), 2)        # picture and sound linked

    def test_copy_time_map(self):
        from editkaro import export
        m = {'edit_copy_map': [[0.0, 10.0, 0.0], [20.0, 25.0, 10.0]]}
        self.assertEqual(export.copy_time(m, 22.0), 12.0)
        self.assertIsNone(export.copy_time(m, 15.0))


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'no ffmpeg')
class Media(unittest.TestCase):
    def test_vfr_detected(self):
        from editkaro import ingest
        from editkaro.common import probe
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x120:r=25:d=3',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(d / 'a.mp4')], check=True)
            # frames 0.04 s apart for 2 s, then 0.033 s apart: the way a phone changes its rate in low light
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x120:r=30:d=4', '-vf',
                            "setpts='if(lt(N,50),N/25,2+(N-50)/30)/TB'", '-fps_mode', 'passthrough',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(d / 'vfr.mp4')], check=True)
            vfr, why = ingest.vfr_check(d / 'vfr.mp4', probe(d / 'vfr.mp4'))
            self.assertTrue(vfr, why)
            cfr, why = ingest.vfr_check(d / 'a.mp4', probe(d / 'a.mp4'))
            self.assertFalse(cfr, why)

    def test_used_only_copy_maps_to_the_same_frames(self):
        import numpy as np
        from editkaro import export
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            src = d / 'raw.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=25:d=40', '-f', 'lavfi',
                            '-i', 'sine=f=300:d=40:sample_rate=48000', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', str(src)], check=True)
            t = tiny_timeline(src)
            t['width'], t['height'] = 320, 240
            t['media']['m1'].update(duration=40.0, width=320, height=240)
            t['tracks']['V1'] = [{'media': 'm1', 'src_in': 2.0, 'src_out': 5.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 75},
                                 {'media': 'm1', 'src_in': 25.0, 'src_out': 30.0, 'rec_in': 3.0, 'rec_f': 75, 'len_f': 125}]
            (d / 'resolve').mkdir()
            export.make_copies(d, t, 'dnxhr_lb', True)
            m = t['media']['m1']
            self.assertEqual(len(m['edit_copy_map']), 2)                 # [0, 7] and [23, 32]: the gap is left out
            at = export.copy_time(m, 26.0)
            self.assertAlmostEqual(at, 7.0 + 3.0, places=3)

            def frame(path, sec):
                r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{sec:.3f}', '-i', str(path), '-frames:v', '1',
                                    '-vf', 'format=gray', '-f', 'rawvideo', '-'], capture_output=True)
                return np.frombuffer(r.stdout, np.uint8).astype(float)
            same = np.abs(frame(src, 26.0) - frame(m['edit_copy'], at)).mean()
            other = np.abs(frame(src, 26.0) - frame(m['edit_copy'], at + 0.4)).mean()
            self.assertLess(same, 3.0)                                  # the same picture (DNxHR is a little lossy)
            self.assertGreater(other, same * 2)
            path, a, b, fps, dur = export.media_for(t, t['tracks']['V1'][1], True)
            self.assertEqual((path, round(a, 3), round(b, 3)), (m['edit_copy'], 9.0, 14.0))   # 7 s of span 1, then 25-23

    def test_click_detector(self):
        import numpy as np
        import soundfile as sf
        from editkaro import qa
        with tempfile.TemporaryDirectory() as d:
            t = np.arange(48000 * 2) / 48000
            x = 0.3 * np.sin(2 * np.pi * 220 * t)
            x[48000:] = 0.3 * np.sin(2 * np.pi * 220 * t[48000:] + 2.0)      # a hard jump at 1.0 s
            sf.write(str(Path(d) / 'c.wav'), x.astype('float32'), 48000)
            self.assertEqual(len(qa.clicks(Path(d) / 'c.wav', [1.0])), 1)
            self.assertEqual(qa.clicks(Path(d) / 'c.wav', [0.5]), [])


if __name__ == '__main__':
    unittest.main()
