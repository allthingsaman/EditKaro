"""EditKaro's fast tests: no speech model, no internet (a few seconds; the VFR test draws a tiny file).

    python run.py test
"""
import json
import re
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


class SpokenInstructions(unittest.TestCase):
    """Things said to the editor while recording ("yahan website dikhana") become INSTRUCTION groups; once cut out,
    they reach the B-roll planner (show) or polish (zoom, text, sound, music) at the place they were said."""

    def words(self):
        return (line('Toh ye hai Cursor', 0.0) + line('yahan pe Cursor ki website dikhana', 3.0)
                + line('Aur iske features bahut acche hain', 6.0) + line('यहाँ पे zoom करना', 9.0)
                + line('Main aapko yahan dikhana chahta hun ki ye kaise kaam karta hai aur kyun', 12.0)
                + line('Ab pricing ki baat karte hain', 20.0))

    def test_found_with_their_type_and_never_folded_in(self):
        groups = [g for g in find_groups(self.words()) if g['kind'] == 'INSTRUCTION']
        self.assertEqual([g['type'] for g in groups], ['show', 'zoom', 'show'])
        self.assertEqual(groups[0]['options']['X']['text'], 'yahan pe Cursor ki website dikhana.')   # a short line: all of it
        self.assertIn('not the viewer', groups[0]['hint'])

    def test_a_long_line_gives_only_its_clause(self):
        words = line('So this is the dashboard, put a screenshot of the dashboard here, and now let us talk about the '
                     'pricing which is great', 0.0)
        g = next(g for g in find_groups(words) if g['kind'] == 'INSTRUCTION')
        self.assertEqual(g['options']['X']['text'], 'put a screenshot of the dashboard here,')

    def test_patterns_need_order_and_closeness(self):
        for text in ('Ye movie bahut acchi hai aur iska trailer bhi dekhiye', 'dikhana yahan',
                     'Yahan hum log ek bahut lambi kahani sunenge aur phir dikhana'):
            self.assertFalse([g for g in find_groups(line(text, 0.0)) if g['kind'] == 'INSTRUCTION'], text)

    def test_cut_out_instructions_reach_the_right_planner(self):
        from editkaro import broll
        words = self.words()
        lines = numbered(words)
        groups = find_groups(words)
        ins = [g for g in groups if g['kind'] == 'INSTRUCTION']
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'takes.json').write_text(json.dumps({'groups': groups}))
            (pdir / 'cut.json').write_text(json.dumps({'decisions': [
                {'group': ins[0]['id'], 'remove': ['X'], 'instruction': 'show the Cursor website', 'sure': True},
                {'group': ins[1]['id'], 'remove': ['X'], 'sure': True},
                {'group': ins[2]['id'], 'keep': 'all', 'reason': 'said to the viewer', 'sure': True}]}))
            spans = [(0.0, ins[0]['range'][0]), (ins[0]['range'][1] + 0.05, ins[1]['range'][0]), (ins[1]['range'][1] + 0.05, 30.0)]
            v1, at = [], 0.0
            for a, b in spans:
                v1.append({'rec_range': [a, b], 'rec_in': at})
                at += b - a
            timeline = {'tracks': {'V1': v1}}
            found = broll.spoken_instructions(pdir, timeline, words, lines)
            self.assertEqual([f['types'] for f in found], [['show'], ['zoom']])          # the viewer one is not
            self.assertEqual((found[0]['before'], found[0]['after'], found[0]['do']), (1, 3, 'show the Cursor website'))
            self.assertEqual(found[1]['do'], 'यहाँ पे zoom करना.')
            show = broll.instruction_lines(found, broll.SHOW_TYPES)
            self.assertEqual(len(show), 2)
            self.assertIn('show at 0:0', show[1])
            self.assertIn('(after L1 and before L3): show the Cursor website  [said: "yahan pe', show[1])
            from editkaro.polish import POLISH_TYPES
            zoom = broll.instruction_lines(found, POLISH_TYPES)
            self.assertIn('zoom', zoom[1])
            self.assertNotIn('Cursor', '\n'.join(zoom))
        # cut needs no said-once excuse for an instruction taken out
        removals, errors, _ = cutlib.removals_of({'decisions': [
            {'group': g['id'], 'remove': ['X'] if g['kind'] == 'INSTRUCTION' else None, 'keep': None if g['kind'] == 'INSTRUCTION' else 'all',
             'sure': True} for g in groups]}, {'groups': groups}, 30.0)
        self.assertEqual(errors, [])
        self.assertTrue(all(r['said_once_ok'] == 'an instruction to the editor' for r in removals if r['kind'] == 'instruction'))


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

    def test_in_a_gaming_video_the_silence_beside_a_removal_stays(self):     # EK-030: a man on fire, without a word
        words = [W('a', 0.0, 0.4), W('b', 3.0, 3.4), W('c', 9.0, 9.4)]
        for exact, want in ((True, (2.5, 4.0)), (False, (0.65, 8.85))):
            a, b, _ = tl.removal_regions(words, [{'range': [2.5, 4.0], 'exact': exact}], 12.0, 0.25, 0.15)[0]
            self.assertEqual((round(a, 2), round(b, 2)), want)
        a, b, _ = tl.removal_regions(words, [{'range': [3.1, 9.2], 'exact': True}], 12.0, 0.25, 0.15)[0]    # never through a word
        self.assertTrue(a <= 3.0 and 3.4 <= b, (a, b))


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
            self.assertEqual(Path(path_of_url(url)).resolve(), src.resolve())   # (Windows: short 8.3 names spelled out)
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
                # the brightness (Y plane) as stored, nothing converted: ffmpeg 8+ stretches a "tv range" copy to full
                # range on the way to grey while it leaves this untagged source alone (found on Windows, ffmpeg 9.1)
                r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{sec:.3f}', '-i', str(path), '-frames:v', '1',
                                    '-f', 'rawvideo', '-'], capture_output=True)
                return np.frombuffer(r.stdout, np.uint8)[:320 * 240].astype(float)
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



# ---------------------------------------------------------------- Phase 2: the style card

def _ffmpeg_ok():
    return shutil.which('ffmpeg') is not None


def shot(i, a, b, kind='talking_head', host=True, size=0.3, text='', area=0.0, motion=None, punch=None, sfx=None):
    return {'i': i, 'start': a, 'end': b, 'transition': 'cut',
            'face': {'host': host, 'size': size if host else 0.0, 'center': [0.5, 0.4], 'faces': 1 if host else 0},
            'auto': {kind: 0.8}, 'kind_auto': kind, 'sure': host and kind == 'talking_head',
            'text': {'area': area, 'words': text},
            'motion': motion or {'scale': 1.0, 'zoom_per_s': 0.0, 'pan': [0.0, 0.0], 'ok': True},
            'punch_in': punch, 'sfx_at_start': sfx}


class StyleShots(unittest.TestCase):
    """Phase 2: cuts, frames and motion on videos ffmpeg draws."""

    @unittest.skipUnless(_ffmpeg_ok(), 'needs ffmpeg')
    def test_cuts_within_a_frame(self):
        from editkaro import shots
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / 'cuts.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=320x180:d=2:r=25',
                            '-f', 'lavfi', '-i', 'testsrc=s=320x180:d=1.6:r=25', '-f', 'lavfi', '-i',
                            'color=c=blue:s=320x180:d=0.4:r=25', '-f', 'lavfi', '-i', 'smptebars=s=320x180:d=2:r=25',
                            '-filter_complex', '[0][1][2][3]concat=n=4:v=1:a=0,format=yuv420p', str(v)], check=True)
            found, fps = shots.detect(v)
            self.assertEqual(len(found), 4)
            for (a, _), want in zip(found, (0.0, 2.0, 3.6, 4.0)):
                self.assertLessEqual(abs(a - want), 1 / fps + 1e-6)
            frames = list(shots.shot_frames(v, found, width=160))
            self.assertEqual([f[0] for f in frames], [0, 1, 2, 3])
            self.assertEqual(frames[0][2].shape, (90, 160, 3))
            self.assertGreater(frames[0][2][:, :, 2].mean(), 150)      # the red shot's middle frame is red

    @unittest.skipUnless(_ffmpeg_ok(), 'needs ffmpeg')
    def test_slow_zoom_is_measured(self):
        from editkaro import shots
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / 'zoom.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=1280x720:d=1', '-vf',
                            "zoompan=z='1+0.0012*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=75:s=640x360:fps=25",
                            '-frames:v', '75', '-pix_fmt', 'yuv420p', str(v)], check=True)
            f = list(shots.shot_frames(v, [(0.0, 3.0)]))[0]
            m = shots.motion(f[1], f[3], 3.0 - 2 * shots.EDGE)
            self.assertTrue(m['ok'])
            self.assertAlmostEqual(m['zoom_per_s'], 0.03, delta=0.005)  # 0.0012 a frame x 25 frames
            self.assertLess(max(abs(x) for x in m['pan']), 0.01)        # zooming on the middle: no pan
            self.assertLessEqual(m['residual'], 2.0)                     # a still picture, even zooming

    @unittest.skipUnless(_ffmpeg_ok(), 'needs ffmpeg')
    def test_moving_footage_is_not_a_still(self):
        from editkaro import shots, style
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / 'moving.mp4'                                   # things move inside the picture
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:d=3:r=25',
                            '-pix_fmt', 'yuv420p', str(v)], check=True)
            f = list(shots.shot_frames(v, [(0.0, 3.0)]))[0]
            self.assertGreater(shots.motion(f[1], f[3], 2.76)['residual'], style.STILL_MAX)


class StyleHost(unittest.TestCase):
    def test_the_recurring_face_is_the_host(self):
        import numpy as np
        from editkaro import vision
        rng = np.random.default_rng(1)
        base = [rng.normal(size=128) for _ in range(3)]
        def fp(k):
            v = base[k] + rng.normal(scale=0.25, size=128)
            return v / np.linalg.norm(v)
        # person 0 all through; person 1 a lot, but only in the first quarter (a clip); person 2 once
        prints = [fp(0) for _ in range(12)] + [fp(1) for _ in range(14)] + [fp(2)]
        g = vision.groups(prints)
        self.assertEqual(len(set(g)), 3)
        found = [(5 + 7 * k, 3.0, g[k]) for k in range(12)] + [(2 + 0.5 * k, 3.0, g[12 + k]) for k in range(14)] + \
                [(60, 1.0, g[26])]
        self.assertEqual(vision.host_group(found, 100.0), g[0])
        self.assertIsNone(vision.host_group([(1, 30.0, 0)], 100.0))      # seen only in the first third: not a host


class StyleSounds(unittest.TestCase):
    def split_files(self, d):
        """voice: 1 s tone bursts (words); rest: quiet hiss, a 0.4 s burst at 10.0 s (an effect at a cut), film
        sound from 15.0 s that keeps playing (not an effect), and music under the words from 20 s, 18 dB below them."""
        import numpy as np
        import soundfile as sf
        sr, rng = 16000, np.random.default_rng(3)
        n = sr * 30
        voice = np.zeros(n, np.float32)
        words = []
        for k in range(14):
            a = 1.0 + 2 * k
            seg = slice(int(a * sr), int((a + 1) * sr))
            voice[seg] = 0.2 * np.sin(2 * np.pi * 200 * np.arange(sr) / sr)
            words.append({'w': 'x', 's': a, 'e': a + 1.0})
        rest = 0.0005 * rng.normal(size=n)
        rest[int(10.0 * sr):int(10.4 * sr)] += 0.1 * rng.normal(size=int(0.4 * sr))       # the effect
        rest[int(15.0 * sr):int(19.5 * sr)] += 0.1 * rng.normal(size=int(4.5 * sr))       # film sound, keeps going
        t = np.arange(n) / sr
        music = 0.025 * np.sin(2 * np.pi * 330 * t) * (t >= 20)
        rest = (rest + music).astype(np.float32)
        sf.write(str(Path(d) / 'voice.wav'), voice, sr)
        sf.write(str(Path(d) / 'rest.wav'), rest, sr)
        return words

    def test_effects_and_music_on_the_split_sound(self):
        import numpy as np
        from unittest import mock
        from editkaro import style
        with tempfile.TemporaryDirectory() as d:
            words = self.split_files(d)
            times = np.arange(0, 30, 0.48).astype(np.float32)
            sc = {k: np.zeros(len(times), np.float32) for k in style.SOUND_KINDS}
            sc['whoosh'][int(np.argmin(np.abs(times + 0.48 - 10.2)))] = 0.4
            sc['music'][times >= 19.6] = 0.9
            cuts = [(0.0, 10.0), (10.0, 15.0), (15.0, 25.0), (25.0, 30.0)]
            with mock.patch('editkaro.sound.class_scores', return_value=(times, sc)):
                audio, at = style.sound_measures('mix.wav', words, cuts, 30.0,
                                                 (Path(d) / 'voice.wav', Path(d) / 'rest.wav'))
        self.assertEqual([a['kind'] if a else None for a in at], [None, 'whoosh', None, None])
        self.assertEqual(len(audio['effects_at']), 1)                        # the film sound is not an effect
        self.assertAlmostEqual(audio['music_below_voice_db'], -18.0, delta=2.0)
        self.assertAlmostEqual(audio['music_under_speech'], 5 / 14, delta=0.1)

    def test_separation_only_when_switched_on(self):
        import platform
        platform.system()                      # asked now: on a busy computer Python asks Windows with a command,
        #                                        which the test below forbids
        from unittest import mock
        from editkaro import style
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(style, 'settings', return_value={'separate_voice': False}), \
                mock.patch.object(style.subprocess, 'run', side_effect=AssertionError('must not run')):
            self.assertIsNone(style.split_voice(Path(d)))                         # off by default: never started
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(style, 'settings', return_value={'separate_voice': True}), \
                mock.patch.object(style, 'free_memory_gb', return_value=4.0), \
                mock.patch.object(style.subprocess, 'run', side_effect=AssertionError('must not run')):
            self.assertIsNone(style.split_voice(Path(d)))                         # on, but too little memory free

    def test_no_effects_from_the_plain_mix(self):
        import numpy as np
        from unittest import mock
        from editkaro import style
        times = np.arange(0, 20, 0.48).astype(np.float32)
        sc = {k: np.zeros(len(times), np.float32) for k in style.SOUND_KINDS}
        with mock.patch('editkaro.sound.class_scores', return_value=(times, sc)), \
                mock.patch.object(style, 'music_level', return_value=None):
            audio, at = style.sound_measures('x.wav', [], [(0.0, 10.0), (10.0, 20.0)], 20.0)
        self.assertIsNone(audio['effects_per_min'])                          # can't be heard under a voice
        self.assertEqual(at, [None, None])

    def test_music_level_under_the_voice(self):
        import numpy as np
        import soundfile as sf
        from editkaro import style
        sr, rng = 16000, np.random.default_rng(2)
        x = 0.02 * rng.normal(size=sr * 20)                              # "music": noise, about -34 dB
        words = []
        for k in range(10):                                              # "voice": 1 s tone bursts, about -16 dB
            a = 1.0 + 2 * k
            seg = slice(int(a * sr), int((a + 1) * sr))
            x[seg] += 0.22 * np.sin(2 * np.pi * 200 * np.arange(sr) / sr)
            words.append((a, a + 1.0))
        with tempfile.TemporaryDirectory() as d:
            sf.write(str(Path(d) / 'a.wav'), x.astype('float32'), sr)
            times = np.arange(0, 20, 0.48).astype(np.float32)
            got = style.music_level(Path(d) / 'a.wav', words, times, np.ones(len(times), bool))
        self.assertAlmostEqual(got, -18.0, delta=3.0)


class StyleCard(unittest.TestCase):
    def doc(self):
        words = [{'w': w, 's': s, 'e': s + 0.3} for w, s in (('aur', 9.0), ('phir', 9.4), ('Pushpa', 9.8), ('ka', 10.2),
                                                               ('scene', 10.5), ('dekho', 30.0))]
        shots = [shot(0, 0.0, 10.0, size=0.30), shot(1, 10.0, 13.0, 'movie_clip', host=False, sfx={'kind': 'whoosh', 'score': 0.4, 'at': 10.0}),
                 shot(2, 13.0, 14.0, 'movie_clip', host=False), shot(3, 14.0, 24.0, size=0.33, punch=1.1),
                 shot(4, 24.0, 26.0, 'still', host=False, motion={'scale': 1.06, 'zoom_per_s': 0.03, 'pan': [0, 0], 'ok': True}),
                 shot(5, 26.0, 40.0, size=0.30, text='MARVEL STUDIOS', area=0.01),
                 shot(6, 40.0, 41.5, 'meme_gif', host=False), shot(7, 41.5, 60.0, size=0.30)]
        doc = {'video': 'v1', 'channel': 'a', 'duration': 60.0, 'host_found': True, 'shots': shots,
               'audio': {'music_under_speech': 0.8, 'music_below_voice_db': -18.0, 'music_changes_per_10_min': 2.0,
                         'effects_per_min': 4.0}}
        labels = {'shots': [{'i': 1, 'kind': 'movie_clip', 'trigger': {'text': 'Pushpa'}}],
                  'names_said': 4, 'names_shown': 3, 'intro_ends_at': 12.0, 'hook_first': True, 'habits': ['x']}
        return doc, labels, words

    def test_one_video(self):
        from editkaro import stylecard
        doc, labels, words = self.doc()
        n = stylecard.video_numbers(doc, labels, words)
        self.assertAlmostEqual(n['face_share'], (10 + 10 + 14 + 18.5) / 60, places=3)
        self.assertAlmostEqual(n['broll_share']['movie_clip'], 4 / 60, places=3)
        self.assertAlmostEqual(n['named_thing']['lag_s'], 0.2)            # the picture 0.2 s after "Pushpa"
        self.assertAlmostEqual(n['named_thing']['length_s'], 4.0)         # both movie shots, until the face is back
        self.assertEqual(n['named_thing']['shown_share'], 0.75)
        self.assertEqual(n['memes']['per_min'], 1.0)
        self.assertEqual(n['zoom']['punch_ins_per_min'], 1.0)
        self.assertEqual(n['still_motion']['moving_share'], 1.0)
        self.assertEqual(n['text_popups']['per_min'], 1.0)
        self.assertEqual(n['sfx']['on_broll_entry'], 0.333)               # 1 of 3 B-roll entries has a whoosh
        self.assertEqual(n['intro']['length_s'], 12.0)

    def test_targets_and_ranges(self):
        from editkaro import stylecard
        t = stylecard.target([1.0, 2.0, 3.0, 4.0, 5.0], [1, 1, 1, 1, 1])
        self.assertEqual(t['target'], 3.0)
        self.assertLess(t['range'][0], 2.0)
        self.assertGreater(t['range'][1], 4.0)
        self.assertEqual(stylecard.target([2.0, 4.0], [1, 1])['range'], [2.0, 4.0])   # too few: smallest to largest
        doc, labels, words = self.doc()
        n = stylecard.video_numbers(doc, labels, words)
        long_a = {**n, 'duration': 600.0, 'face_share': 0.2}
        short_a = {**n, 'duration': 60.0, 'face_share': 0.2}
        b = {**n, 'duration': 60.0, 'face_share': 0.6}
        # channel a has 11 minutes, channel b one: each channel still counts equally
        out = stylecard.combine([('a', long_a), ('a', short_a), ('b', b)])
        self.assertAlmostEqual(out['face_share']['target'], 0.4, delta=0.05)
        self.assertEqual(out['intro']['hook_first_share'], 1.0)
        rows = stylecard.per_channel([('a', long_a), ('b', b)])
        self.assertEqual((rows['a']['face_share'], rows['b']['face_share']), (0.2, 0.6))

    def test_channels_get_numbers_not_names(self):
        from editkaro.style import channel_slug
        src = {'channels': [{'slug': 'channel-1', 'name': 'Some Channel', 'url': 'https://www.youtube.com/@some'},
                            {'slug': 'channel-3', 'name': 'Third', 'url': 'https://www.youtube.com/@third'}]}
        self.assertEqual(channel_slug(src, 'New One', 'https://www.youtube.com/@new'), 'channel-2')     # the free number
        self.assertEqual(channel_slug(src, 'Some Channel', 'https://www.youtube.com/@some'), 'channel-1')  # added again
        self.assertEqual(channel_slug({'channels': []}, 'X', 'u'), 'channel-1')

    def test_make_override_confirm_and_clean_up(self):
        from editkaro import stylecard
        doc, labels, words = self.doc()
        with tempfile.TemporaryDirectory() as d:
            nd = Path(d) / 'movie-review'
            wd = nd / 'work' / 'v1'
            wd.mkdir(parents=True)
            (nd / 'sources.json').write_text(json.dumps({'niche': 'movie-review', 'channels': [
                {'slug': 'a', 'name': 'A', 'url': 'u', 'videos': [{'id': 'v1', 'title': 't', 'duration': 60.0}]}]}))
            (wd / 'shots.json').write_text(json.dumps(doc))
            (wd / 'labels.json').write_text(json.dumps(labels))
            (wd / 'words.json').write_text(json.dumps({'words': words}))
            (wd / 'video_480p.mp4').write_bytes(b'x' * 10)
            (wd / 'audio16k.wav').write_bytes(b'x' * 10)
            card = stylecard.make(nd)
            self.assertFalse((wd / 'video_480p.mp4').exists())               # the downloads are deleted
            self.assertFalse((wd / 'audio16k.wav').exists())
            self.assertTrue((wd / 'shots.json').exists() and (wd / 'labels.json').exists())
            self.assertTrue((nd / 'style.md').read_text().startswith('# Style card: movie-review'))
            self.assertEqual(card['habits_seen'], [{'channel': 'a', 'text': 'x'}])
            stylecard.override(nd, 'memes.per_min=0.5', 'fewer memes')
            c2 = stylecard.load(nd)
            self.assertEqual(c2['targets']['memes']['per_min']['target'], 0.5)
            self.assertEqual(c2['overrides'][0]['was'], 1.0)                 # the measured value stays visible
            self.assertIn('fewer memes', (nd / 'style.md').read_text())
            stylecard.confirm(nd)
            self.assertTrue(stylecard.load(nd)['confirmed'])
            card3 = stylecard.make(nd)                                       # measured again: your change stays
            self.assertEqual(card3['targets']['memes']['per_min']['target'], 0.5)
            self.assertIsNone(card3['confirmed'])


class StylePacket(unittest.TestCase):
    def test_input_and_sheets(self):
        import numpy as np
        from editkaro import style
        from editkaro.common import imwrite
        with tempfile.TemporaryDirectory() as d:
            wd = Path(d)
            (wd / 'thumbs').mkdir()
            shots = [shot(0, 0.0, 5.0)] + [shot(k, 5.0 + k, 6.0 + k, 'movie_clip', host=False) for k in range(1, 35)]
            for s in shots:
                imwrite(wd / 'thumbs' / f"S{s['i']:04d}.jpg", np.full((124, 220, 3), 90, np.uint8))
            (wd / 'shots.json').write_text(json.dumps({'video': 'v1', 'channel': 'a', 'duration': 40.0,
                                                       'host_found': True, 'shots': shots}))
            words = [{'w': 'aur', 's': 4.0, 'e': 4.2}, {'w': 'phir', 's': 4.3, 'e': 4.5}, {'w': 'Pushpa', 's': 4.6, 'e': 5.0}]
            (wd / 'words.json').write_text(json.dumps({'words': words}))
            shown, n = style.inputs(wd, 'A title')
            self.assertEqual((shown, n), (34, 2))                            # 30 a sheet; the sure host shot is counted
            self.assertTrue((wd / 'sheets' / 'sheet-H.jpg').exists())
            txt = (wd / 'input.txt').read_text()
            self.assertIn('HOST (sure, not on the sheets): 1 shots', txt)
            self.assertIn('said ...aur phir [Pushpa]...', txt)               # a likely name in brackets
            self.assertEqual(len(re.findall(r'^S\d+ ', txt, re.M)), 34)



# ---------------------------------------------------------------- Phase 3: B-roll

class BrollMoments(unittest.TestCase):
    """The moment finder with a fake scorer: the right shot, z, trims inside shots, candidates apart."""

    def fp(self, shots, hot):
        import numpy as np
        frames, prints = [], []
        for k, (a, b) in enumerate(shots):
            for t in (a + 0.15 * (b - a), (a + b) / 2, a + 0.85 * (b - a)):
                frames.append({'t': round(t, 3), 'shot': k, 'dark': False, 'text': 0.0})
                v = np.zeros(8, np.float32)
                v[0] = 0.9 if k == hot else 0.1 + 0.002 * k
                v[1] = 0.3
                prints.append(v / np.linalg.norm(v))
        return {'shots': [list(s) for s in shots], 'frames': frames, 'prints': np.array(prints)}

    def test_the_right_shot_stands_out(self):
        import numpy as np
        from unittest import mock
        from editkaro import moments, vision
        shots = [(k * 2.0, k * 2.0 + 2.0) for k in range(20)]
        src = {'asset': 'yt:x', 'title': 'Trailer', 'official': True, 'fp': self.fp(shots, 7), 'video': 'x.mp4'}
        text = np.zeros((1, 8), np.float32)
        text[0, 0] = 1.0
        with mock.patch.object(vision, 'text_prints', return_value=text):
            cands, strength = moments.candidates([src], ['the thing'], 3.0)
        self.assertEqual(strength, 'strong')
        self.assertEqual(cands[0]['shot'], [14.0, 16.0])
        self.assertTrue(14.0 <= cands[0]['in'] < cands[0]['out'] <= 16.0)        # the trim stays inside the shot
        ats = [c['at'] for c in cands]
        self.assertTrue(all(abs(a - b) >= moments.APART for i, a in enumerate(ats) for b in ats[i + 1:]))
        self.assertEqual(moments.strength([{'z': 2.5}, {'z': 1.0}]), 'weak')
        self.assertEqual(moments.strength([{'z': 3.2}, {'z': 3.1}]), 'weak')   # not clearly ahead
        self.assertEqual(moments.strength([]), 'none')
        self.assertEqual(moments.trim((10.0, 11.0), 10.5, 3.0), (10.0, 11.0))  # a short shot: shorter piece

    def test_dark_frames_and_title_cards_are_skipped(self):
        from editkaro import moments
        shots = [(0.0, 3.0), (3.0, 6.0)]
        times = moments.frame_times(shots + [(6.0, 12.0)])
        self.assertEqual(len([t for t in times if t[1] == 2]), 7)            # a long shot: one a second too (9.0 once)


class BrollSourceNames(unittest.TestCase):
    """A search result counts only when its title names the film or person (the real trial, 24 Nov 2026: official
    trailers of other films came back for a search: "Regretting You" for The Roses, The Roses (2025) for The War of
    the Roses (1989), "The Revolutionaries" for Revolutionary Road, a photo of someone else for a writer)."""

    def test_titles(self):
        from editkaro.assets import names_it
        yes = [('THE ROSES | Official Trailer | Searchlight Pictures', 'The Roses', 2025),
               ('The War of the Roses (1989) Trailer #1 | Danny DeVito', 'The War of the Roses', 1989),
               ('War of the Roses - chandelier scene', 'The War of the Roses', 1989),
               ('Revolutionary Road (7/8) Movie CLIP - Shell of a Woman (2008) HD', 'Revolutionary Road', 2008),
               ('Akele Ham Akele Tum Full Movie', 'Akele Hum Akele Tum', 1995),
               ('Kramer versus Kramer trailer', 'Kramer vs. Kramer', 1979),
               ('Scarlett Johansson and Adam Driver in Marriage Story l Netflix', 'Marriage Story', 2019),
               ('Kennedy | Official Trailer | Anurag Kashyap | Premieres 20th Feb on ZEE5', 'Kennedy', 2023),
               ('Vinod-kumar-shukla-aankh-band-kar-lene-se 1650620989.jpg', 'Vinod Kumar Shukla', None)]
        no = [('The War of the Roses (1989) Trailer #1', 'The Roses', 2025),            # a longer title, another year
              ('THE ROSES | Official Trailer | Searchlight Pictures', 'The War of the Roses', 1989),
              ('Regretting You | Official Trailer (2025)', 'The Roses', 2025),
              ('The Revolutionaries - Official Trailer | New Series', 'Revolutionary Road', 2008),
              ('Marriage Story (2024) Official Trailer', 'Marriage Story', 2019),
              ('Prafull Shiledar.JPG', 'Vinod Kumar Shukla', None),
              ('Sudha Shukla.jpg', 'Vinod Kumar Shukla', None)]
        for title, name, year in yes:
            self.assertTrue(names_it(title, name, year), title)
        for title, name, year in no:
            self.assertFalse(names_it(title, name, year), title)

    def test_titles_in_hindi_letters_by_sound(self):
        """0.9.2: the owner's first own video: Tilak's real Jatayu scene from the 1987 Ramayan was thrown away, its
        title being in Hindi letters ("रामायण कथा - जटायु ...")."""
        from editkaro.assets import is_official, names_it
        tilak = 'रामायण कथा - जटायु ने सीता को बचाने के लिए दिए आपने प्राण'
        self.assertTrue(names_it(tilak, 'Ramayan', 1987))
        self.assertTrue(names_it(tilak, 'Jatayu', None))
        self.assertTrue(names_it('रामायण (1987) भरत मिलाप', 'Ramayan', 1987))
        self.assertFalse(names_it('रामायण (1987) भरत मिलाप', 'Ramayan', 2026))     # another year
        self.assertFalse(names_it('महाभारत कथा', 'Ramayan', 1987))                 # another story
        self.assertFalse(names_it('राम सीता', 'Sita', None))                         # too short to trust by sound
        self.assertTrue(is_official('Tilak', 'रामायण कथा'))

    def test_a_missing_channel_is_looked_up(self):
        """yt-dlp's quick search sometimes prints the channel as NA: an official Movieclips scene then looked
        unofficial (the real trial). The channel is looked up instead."""
        import subprocess
        from unittest import mock
        from editkaro import assets
        found = ('aaa\tThe War of the Roses (2/5) Movie CLIP - The Dinner Party (1989) HD\tNA\t120\tNA\n'
                 'bbb\tWar of the Roses fan edit\tSomeone\t60\tFalse\n'
                 'ccc\tWar of the Roses review: a masterpiece?\tSomeone\t300\tFalse\n')
        calls = []

        def fake(*args, timeout=900):
            calls.append(args)
            out = 'Movieclips\tTrue\n' if '--skip-download' in args else found
            return subprocess.CompletedProcess(args, 0, out, '')
        with mock.patch.object(assets, 'ytdlp', fake), mock.patch.object(assets, 'index', return_value={'assets': {}}), \
                mock.patch.object(assets, 'settings', return_value={}):
            hits = assets.youtube_search('The War of the Roses 1989 scene')
        # official first; a fan edit stays (0.9.2, the owner's rule: better than nothing when nothing official shows
        # it), marked fan; another creator's review never
        self.assertEqual([(h['id'], h['channel'], h['official'], h['fan']) for h in hits],
                         [('aaa', 'Movieclips', True, False), ('bbb', 'Someone', False, True)])
        self.assertEqual(sum('--skip-download' in c for c in calls), 1)          # one look, only for the missing one
        with mock.patch.object(assets, 'ytdlp', fake), mock.patch.object(assets, 'index', return_value={'assets': {}}), \
                mock.patch.object(assets, 'settings', return_value={'broll_fan_material': False}):
            hits = assets.youtube_search('The War of the Roses 1989 scene')
        self.assertEqual([h['id'] for h in hits], ['aaa'])                        # the way back: as before 0.9.2


class BrollPreviewCards(unittest.TestCase):
    def test_a_card_says_what_to_add_and_fits(self):
        """The real trial: the judge's long reasons made the cards overflow (the first line cut off at the top)."""
        import numpy as np
        from PIL import Image
        from editkaro import preview
        mk = {'id': 'P6', 'color': 'purple', 'dur': 3.0, 'what': "Marriage Story (2019): Charlie and Nicole's big fight",
              'waiting': True, 'note': "I couldn't place: ... A likely match waits (the judge wasn't sure: " + 'x ' * 200}
        self.assertEqual(preview.card_text(mk), "ADD B-ROLL (P6, 3.0 s): Marriage Story (2019): Charlie and Nicole's "
                                                "big fight. A likely match is in candidates.otio")
        self.assertEqual(preview.card_text({'id': 'G1', 'color': 'blue', 'what': 'a facepalm GIF', 'note': ''}),
                         'GIF: a facepalm GIF (G1)')
        with tempfile.TemporaryDirectory() as d:
            png = Path(d) / 'c.png'
            preview.card(png, 'ADD B-ROLL: ' + 'a very long description of the wanted shot ' * 12, 640, 360, preview.PURPLE)
            img = np.asarray(Image.open(png).convert('RGB'))
        white = np.where((img > 200).all(axis=2).any(axis=1))[0]
        self.assertGreater(white.min(), 8)                                      # nothing cut off at the top
        self.assertLess(white.max(), 360 - 8)


class BrollFaces(unittest.TestCase):
    def test_face_rules(self):
        from editkaro import facecheck as fc
        good = {'edge': False, 'size': 0.3, 'yaw': 0.0, 'pitch': 0.55, 'sharp': 100.0, 'bright': 120.0}
        samples = [(k * 0.25, dict(good)) for k in range(80)]
        for k in range(20, 22):                      # 0.5 s turned away: too short
            samples[k] = (samples[k][0], {**good, 'yaw': 0.6})
        for k in range(40, 46):                      # 1.5 s looking down
            samples[k] = (samples[k][0], {**good, 'pitch': 0.9})
        for k in range(60, 62):                      # 0.5 s no face ...
            samples[k] = (samples[k][0], None)
        for k in range(63, 65):                      # ... 0.25 s later, 0.5 s more: joined into one stretch
            samples[k] = (samples[k][0], None)
        flagged, ref = fc.flags(samples)
        found = fc.stretches(flagged)
        self.assertEqual([w for _, _, w in found], [['head_up_down'], ['out_of_frame']])
        self.assertAlmostEqual(found[0][0], 10.0)
        self.assertAlmostEqual(found[1][1] - found[1][0], 1.25)
        self.assertAlmostEqual(ref['size'], 0.3)


class BrollPlacing(unittest.TestCase):
    def test_lay_out_rules(self):
        import numpy as np
        from editkaro import broll
        gaps = np.array([4.1, 9.0, 13.2, 20.0])
        wanted = [{'id': 'P1', 'priority': 1, 't0': 1.0, 't1': 4.0, 'min': 2.0, 'max': 4.0},
                  {'id': 'P2', 'priority': 2, 't0': 3.0, 't1': 6.0, 'min': 2.0, 'max': 4.0},      # clashes with P1
                  {'id': 'P3', 'priority': 2, 't0': 10.0, 't1': 13.0, 'min': 2.0, 'max': 4.0},
                  {'id': 'P4', 'priority': 2, 't0': 13.5, 't1': 16.0, 'min': 2.0, 'max': 4.0},    # 0.3 s of face before
                  {'id': 'P5', 'priority': 2, 't0': 30.0, 't1': 30.6, 'min': 1.0, 'max': 2.0,
                   'cand_len': 0.6},                                                             # its piece is too short
                  {'id': 'P6', 'priority': 1, 't0': 40.0, 't1': 43.0, 'min': 2.0, 'max': 4.0},    # a keep-face zone
                  {'id': 'P7', 'priority': 2, 't0': 3.8, 't1': 6.5, 'min': 2.0, 'max': 4.0},      # 0.3 s into P1
                  # three films named in a row, 0.8 s each: a quick montage, 1 s each
                  {'id': 'P8', 'priority': 1, 't0': 60.0, 't1': 60.8, 'min': 0.8, 'max': 1.5, 'cand_len': 6.0},
                  {'id': 'P9', 'priority': 1, 't0': 60.8, 't1': 61.6, 'min': 0.8, 'max': 1.5, 'cand_len': 6.0},
                  {'id': 'P10', 'priority': 2, 't0': 61.7, 't1': 63.0, 'min': 1.0, 'max': 2.0, 'cand_len': 6.0},
                  {'id': 'P11', 'priority': 2, 't0': 70.0, 't1': 70.8, 'min': 0.8, 'max': 1.5},  # a picture: any length
                  # floating point: 8.2 - 7.2 is just under 1 s (the real trial lost a film to this)
                  {'id': 'P12', 'priority': 1, 't0': 30.3, 't1': 31.1, 'min': 0.8, 'max': 1.0, 'cand_len': 6.0},
                  {'id': 'P13', 'priority': 1, 't0': 31.2, 't1': 32.0, 'min': 0.8, 'max': 1.0, 'cand_len': 6.0}]
        gaps = np.append(gaps, [31.3, 32.3])
        placed, missed = broll.lay_out(wanted, [(39.0, 50.0)], [16.3], gaps, 100.0)
        got = {p[0]: (p[1], p[2]) for p in placed}
        self.assertEqual(got['P1'], (1.0, 4.1))                                # ends in the gap between words
        self.assertNotIn('P2', got)                                            # would start 1.1 s late: too late
        self.assertEqual(got['P7'], (4.1, 6.5))                                # starts where P1 ends
        self.assertEqual(got['P3'][1], 13.5)                                   # no 0.3 s face glimpse: joined to P4
        self.assertAlmostEqual(got['P4'][1], 16.34)                            # covers the jump cut at 16.3
        self.assertEqual(got['P8'], (60.0, 61.0))                              # lengthened to 1 s
        self.assertEqual(got['P9'], (61.0, 62.0))                              # right after it, still 1 s
        self.assertEqual(got['P10'][0], 62.0)                                  # 0.3 s late, after P9
        self.assertEqual(got['P11'], (70.0, 71.0))
        self.assertEqual(got['P12'], (30.3, 31.3))                             # ends in the gap at 31.3
        self.assertEqual(got['P13'], (31.3, 32.3))                             # exactly 1 s after it
        self.assertEqual({m for m, _ in missed}, {'P2', 'P5', 'P6'})

    def test_a_piece_stays_inside_its_shot(self):
        from editkaro import broll
        c = {'c': 'C1', 'in': 10.0, 'out': 10.8, 'shot': [8.0, 14.0]}
        self.assertEqual(broll.piece_room(c, 10.0, 10.8), 6.0)
        self.assertAlmostEqual(broll.piece_start(c, 10.0, 10.8, 3.0), 8.9)     # around the judge's trim
        self.assertAlmostEqual(broll.piece_start(c, 13.0, 14.0, 3.0), 11.0)    # not past the shot's end
        self.assertAlmostEqual(broll.piece_start(c, 8.0, 8.5, 3.0), 8.0)       # not before its start
        self.assertEqual(broll.piece_room({'still': True}, 0, 1), 1e9)

    def test_credits_name_the_films(self):
        from editkaro import broll
        self.assertEqual(broll.film_name({'subject': {'type': 'referenced_film', 'title': 'Kennedy', 'year': 2023}}),
                         'Kennedy (2023)')
        self.assertIsNone(broll.film_name({'subject': {'type': 'person', 'title': 'Manav Kaul'}}))
        yt = {'licence': 'studio copyright', 'url': 'u', 'official': True}
        credits = [{**yt, 'item': 'P2', 'asset': 'yt:b', 'title': 'Kennedy | Official Trailer | Premieres 20th Feb on ZEE5',
                    'clean': [9.0, 11.0], 'source_time': [18.4, 20.4], 'film': 'Kennedy (2023)'},
                   {**yt, 'item': 'P1', 'asset': 'yt:a', 'title': 'Marriage Story | Official Trailer | Netflix',
                    'clean': [6.0, 7.1], 'source_time': [68.3, 69.4], 'film': 'Marriage Story (2019)'},
                   {**yt, 'item': 'P3', 'asset': 'yt:b', 'title': 'Kennedy | Official Trailer', 'clean': [20.0, 22.0],
                    'source_time': [30.0, 32.0], 'film': 'Kennedy (2023)'}]
        with tempfile.TemporaryDirectory() as d:
            broll.write_credits(Path(d), credits)
            text = (Path(d) / 'credits.md').read_text()
        self.assertIn('Clips used for review and commentary: Marriage Story (2019), Kennedy (2023). All rights', text)
        self.assertIn('(source 1:08.3-1:09.4)', text)                           # the stretch really used

    def test_the_judges_verdicts(self):
        from editkaro import broll
        find = {'candidates': [{'c': 'C1', 'in': 1.0, 'out': 2.0}, {'c': 'C2', 'in': 5.0, 'out': 6.0}]}
        picks = {'picks': [{'item': 'A', 'pick': 'C2', 'sure': True, 'in': 5.2, 'out': 6.2},
                           {'item': 'B', 'pick': 'C1', 'sure': False, 'why': 'an unofficial upload'},
                           {'item': 'C', 'pick': None, 'why': 'the wrong couple'}],
                 'quick_check': {'ok': ['D'], 'reject': [{'item': 'E', 'why': 'another film'}]}}
        v = {i: broll.verdict({'id': i}, find, picks) for i in 'ABCDEF'}
        self.assertEqual((v['A']['state'], v['A']['cand']['c'], v['A']['in']), ('pick', 'C2', 5.2))
        self.assertEqual((v['B']['state'], v['B']['why']), ('unsure', 'an unofficial upload'))
        self.assertEqual((v['C']['state'], v['C']['why']), ('rejected', 'the wrong couple'))
        self.assertEqual((v['D']['state'], v['D']['cand']['c']), ('pick', 'C1'))
        self.assertEqual((v['E']['state'], v['E']['why']), ('rejected', 'another film'))
        self.assertEqual(v['F']['state'], 'unjudged')
        self.assertEqual(broll.verdict({'id': 'A'}, {'candidates': []}, picks)['state'], 'nothing')

    def test_words_found_for_an_anchor(self):
        from editkaro import broll
        words = [W(w, k * 0.5, k * 0.5 + 0.4) for k, w in enumerate('aur phir the new Batman movie mein bhi'.split())]
        line = {'i0': 0, 'i1': 7, 'n': 1}
        self.assertEqual(broll.find_words(words, line, 'the new Batman movie'), [2, 5])
        self.assertEqual(broll.find_words(words, line, 'new batman'), [3, 4])
        self.assertIsNone(broll.find_words(words, line, 'Superman returns tonight'))


class BrollExport(unittest.TestCase):
    def test_v2_and_marker_lengths_in_the_resolve_files(self):
        import opentimelineio as otio
        from editkaro import export
        with tempfile.TemporaryDirectory() as d:
            raw, clip, pic = Path(d) / 'raw.mp4', Path(d) / 'piece.mp4', Path(d) / 'pic.jpg'
            for p in (raw, clip, pic):
                p.write_bytes(b'x')
            t = {'fps': '25/1', 'width': 1280, 'height': 720, 'frames': 500, 'duration': 20.0,
                 'media': {'m1': {'path': str(raw), 'fps': '25/1', 'duration': 30.0, 'kind': 'raw', 'width': 1280, 'height': 720},
                           'a1': {'path': str(clip), 'fps': '24000/1001', 'duration': 7.0, 'kind': 'asset'},
                           'a2': {'path': str(pic), 'fps': None, 'duration': None, 'kind': 'still'}},
                 'tracks': {'V1': [{'media': 'm1', 'src_in': 1.0, 'src_out': 21.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 500}],
                            'V2': [{'media': 'a1', 'src_in': 2.0, 'src_out': 5.0, 'rec_f': 100, 'len_f': 75, 'label': 'P1 Batman'},
                                   {'media': 'a2', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 300, 'len_f': 50, 'label': 'P2 Taj'}],
                            'A1': []},
                 'markers': [{'at': 15.0, 'frame': 375, 'color': 'purple', 'name': 'P3 B-roll needed', 'note': 'add it',
                              'kind': 'broll', 'by': 'broll', 'dur': 3.0, 'id': 'P3'}]}
            tl = export.otio_timeline(t, 'test', False)
            v2 = [tr for tr in tl.tracks if tr.name == 'V2'][0]
            clips = [c for c in v2 if isinstance(c, otio.schema.Clip)]
            self.assertEqual([c.name for c in clips], ['P1 Batman', 'P2 Taj'])
            self.assertEqual(clips[0].range_in_parent().start_time.to_frames(), 100)
            self.assertEqual(tl.tracks.markers[0].marked_range.duration.to_frames(), 75)   # 3 s at 25 fps
            xml = export.fcp7_xml(t, 'test', False)
            root = ET.fromstring(xml.split('\n', 2)[2])
            self.assertEqual(len(root.findall('.//video/track')), 2)
            # qa counts the clips per track (V1, then V2); the real trial's qa once counted them all against V1
            self.assertEqual([len(tr.findall('clipitem')) for tr in root.findall('.//video/track')], [1, 2])
            self.assertEqual(root.find('.//marker/out').text, str(375 + 75))



class EditCopiesFoundAgain(unittest.TestCase):
    def test_pieces_of_two_trailers_get_their_own_copies_and_are_found_again(self):
        """Two trailers' pieces with the same stretch get their own copy names; after `broll --place` forgets
        the copies, export finds them again (same name, newer than the source)."""
        import os
        import time
        from editkaro import export
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            (pdir / 'resolve' / 'media').mkdir(parents=True)
            srcs = []
            for name in ('yt-aaa', 'yt-bbb'):
                f = Path(d) / name / 'piece-66.3-71.4.mp4'
                f.parent.mkdir()
                f.write_bytes(b'x')
                srcs.append(f)
            raw = Path(d) / 'my video.mp4'
            raw.write_bytes(b'x')
            media = {'m1': {'path': str(raw), 'kind': 'raw', 'fps': '25/1', 'duration': 9.0},
                     'a1': {'path': str(srcs[0]), 'kind': 'asset', 'fps': '24/1', 'duration': 5.1, 'edit_copy': None},
                     'a2': {'path': str(srcs[1]), 'kind': 'asset', 'fps': '24/1', 'duration': 5.1, 'edit_copy': None}}
            names = {mid: export.copy_path(pdir, mid, m, 'dnxhr_sq', False).name for mid, m in media.items()}
            self.assertEqual(names['m1'], 'my video.dnxhr_sq.mov')
            self.assertEqual(names['a1'], 'yt-aaa-piece-66.3-71.4.dnxhr_sq.mov')
            self.assertNotEqual(names['a1'], names['a2'])
            time.sleep(0.01)
            (pdir / 'resolve' / 'media' / names['a1']).write_bytes(b'copy')        # a1's copy was made before
            old = pdir / 'resolve' / 'media' / names['a2']
            old.write_bytes(b'copy')
            os.utime(old, (1, 1))                                                    # older than its source: made again
            tl = {'media': media, 'tracks': {'V1': []}}
            self.assertTrue(export.reattach_copies(pdir, tl, 'dnxhr_sq', used_only=False))
            self.assertTrue(tl['media']['a1']['edit_copy'].endswith(names['a1']))
            self.assertIsNone(tl['media']['a2']['edit_copy'])
            self.assertIsNone(tl['media']['m1'].get('edit_copy'))                    # never made: nothing to find


class BrollPlaceProject(unittest.TestCase):
    """--place on a made-up project: a picture placed and credited; a weak match and a missing one become purple
    markers, to-do lines and (weak) a candidate, never a clip; a GIF slot with no file is a blue marker; after a
    re-cut the B-roll moves with its words and an item whose words were cut out is dropped."""

    def project(self, d, cut_out=None):
        import numpy as np
        from editkaro.common import imwrite
        pdir = Path(d) / 'p'
        (pdir / 'transcript').mkdir(parents=True)
        (pdir / 'broll').mkdir()
        words = []
        for n, text in enumerate(['aaj hum baat karenge Ramayana ki', 'pehle dekhte hain Taj Mahal ko',
                                  'aur phir woh joke hua', 'ab final verdict sunte hain']):
            words += line(text, 1.0 + 6.0 * n)
        lines = []
        k = 0
        for n in range(4):
            n_words = len(['aaj hum baat karenge Ramayana ki', 'pehle dekhte hain Taj Mahal ko', 'aur phir woh joke hua',
                           'ab final verdict sunte hain'][n].split())
            lines.append({'s': words[k]['s'], 'e': words[k + n_words - 1]['e'], 'i0': k, 'i1': k + n_words - 1,
                          'text': '', 'n': n + 1, 'part': 0})
            k += n_words
        (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
        (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(lines))
        # V1: the whole recording, or with 6.5-12.5 s (line 2) cut out
        spans = [(0.5, 26.0)] if not cut_out else [(0.5, cut_out[0]), (cut_out[1], 26.0)]
        v1, at = [], 0
        for a, b in spans:
            n = int(round((b - a) * 25))
            v1.append({'media': 'm1', 'src_in': a, 'src_out': b, 'rec_in': at / 25, 'rec_f': at, 'len_f': n,
                       'in_f': int(a * 25), 'out_f': int(a * 25) + n, 'rec_range': [a, b]})
            at += n
        raw = Path(d) / 'raw.mp4'
        raw.write_bytes(b'x')
        tl = {'version': 1, 'fps': '25/1', 'width': 640, 'height': 360, 'frames': at, 'duration': at / 25,
              'built': 'b1' if not cut_out else 'b2',
              'media': {'m1': {'path': str(raw), 'fps': '25/1', 'duration': 30.0, 'kind': 'raw'}},
              'tracks': {'V1': v1, 'V2': [], 'V3': [], 'A1': [], 'A2': [], 'A3': []}, 'markers': [], 'removed': []}
        (pdir / 'timeline.json').write_text(json.dumps(tl))
        (pdir / 'project.json').write_text(json.dumps({'name': 'p', 'film': {'title': 'Ramayana', 'year': 2026}}))
        pic = Path(d) / 'taj.jpg'
        imwrite(pic, np.full((90, 160, 3), 120, np.uint8))
        plan = {'version': 1, 'film': {'title': 'Ramayana', 'year': 2026}, 'items': [
            {'id': 'P1', 'type': 'broll', 'anchor': {'line': 'L1', 'say': 'Ramayana'}, 'lag': 0.3, 'dur': 3.0,
             'dur_range': [2.0, 4.0], 'kind': 'movie_clip', 'what': 'Ramayana trailer: Ram with a bow',
             'subject': {'type': 'reviewed_film'}, 'look_for': ['a man with a bow'], 'priority': 1, 'sure': True},
            {'id': 'P2', 'type': 'broll', 'anchor': {'line': 'L2', 'say': 'Taj Mahal'}, 'lag': 0.2, 'dur': 2.5,
             'dur_range': [2.0, 3.0], 'kind': 'still', 'what': 'the Taj Mahal', 'subject': {'type': 'place'},
             'look_for': ['the Taj Mahal'], 'priority': 1, 'sure': True},
            {'id': 'G1', 'type': 'gif_slot', 'anchor': {'line': 'L3', 'say': 'joke'}, 'dur': 1.5, 'emotion': 'facepalm',
             'describe': 'a facepalm GIF', 'priority': 2, 'reason': 'the joke'},
            {'id': 'P3', 'type': 'broll', 'anchor': {'line': 'L4', 'say': 'verdict'}, 'dur': 3.0, 'dur_range': [2.0, 4.0],
             'kind': 'movie_clip', 'what': 'something never found', 'subject': {'type': 'reviewed_film'},
             'look_for': ['x'], 'priority': 2}]}
        (pdir / 'plan.json').write_text(json.dumps(plan))
        finds = {'P1': {'status': 'weak', 'tried': [{'source': 'youtube'}], 'what': plan['items'][0]['what'],
                        'candidates': [{'c': 'C1', 'asset': 'wikimedia:x', 'still': True, 'file': str(pic), 'title': 'a guess',
                                        'z': 2.1, 'score': 0.1}]},
                 'P2': {'status': 'weak', 'tried': [{'source': 'wikimedia'}], 'what': 'the Taj Mahal',
                        'candidates': [{'c': 'C1', 'asset': 'wikimedia:taj.jpg', 'still': True, 'file': str(pic),
                                        'title': 'Taj Mahal', 'z': 2.5, 'score': 0.2}]},
                 'G1': {'status': 'none', 'tried': [{'source': 'meme_folder'}], 'candidates': []},
                 'P3': {'status': 'none', 'tried': [{'source': 'youtube'}], 'candidates': [], 'what': 'something never found'}}
        (pdir / 'broll' / 'finds.json').write_text(json.dumps(finds))
        (pdir / 'broll' / 'judge-01.json').write_text(json.dumps({'picks': [
            {'item': 'P1', 'pick': 'C1', 'sure': False, 'why': 'not sure it is Ram'},
            {'item': 'P2', 'pick': 'C1', 'sure': True, 'why': 'the Taj Mahal, clear'}], 'quick_check': {'ok': [], 'reject': []}}))
        return pdir

    def run_place(self, pdir, lib):
        from unittest import mock
        from editkaro import assets, broll
        with mock.patch.object(assets, 'library', return_value=lib), \
                mock.patch('editkaro.broll.settings', return_value={'style': 'none-such'}):
            return broll.place(pdir, quiet=True)

    def test_place_and_replace(self):
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d) / 'lib'
            lib.mkdir()
            pdir = self.project(d)
            tl = self.run_place(pdir, lib)
            v2 = tl['tracks']['V2']
            self.assertEqual([it['plan'] for it in v2], ['P2'])                         # only the sure pick
            taj = next(w for w in json.loads((pdir / 'transcript' / 'words.json').read_text()) if w['w'] == 'Taj')
            self.assertAlmostEqual(v2[0]['rec_in'], taj['s'] - 0.5 + 0.2, delta=0.05)   # word + lag, on the clean clock
            colours = {m['id']: m['color'] for m in tl['markers'] if m.get('by') == 'broll'}
            self.assertEqual(colours, {'P1': 'purple', 'G1': 'blue', 'P3': 'purple'})
            self.assertEqual([c['name'][:2] for c in tl['candidates']], ['P1'])        # the weak one, to drag in
            todo = (pdir / 'todo.md').read_text()
            for iid in ('P1', 'G1', 'P3'):
                self.assertIn(f'{iid} at', todo)
            self.assertIn("the judge wasn't sure: not sure it is Ram", todo)               # every line says why
            self.assertIn('Nothing found (tried: youtube)', todo)
            self.assertIn('- P2 at', (pdir / 'credits.md').read_text())
            # the owner removes line 2's stretch; after the re-cut, --place again: P2's words are gone
            pdir2 = self.project(Path(d) / 'again', cut_out=(6.5, 12.5))
            tl2 = self.run_place(pdir2, lib)
            self.assertEqual(tl2['tracks']['V2'], [])
            plan2 = json.loads((pdir2 / 'plan.json').read_text())
            self.assertTrue(next(it for it in plan2['items'] if it['id'] == 'P2').get('dropped'))
            g1 = next(m for m in tl2['markers'] if m.get('id') == 'G1')
            g1_before = next(m for m in tl['markers'] if m.get('id') == 'G1')
            self.assertAlmostEqual(g1_before['at'] - g1['at'], 6.0, delta=0.05)          # moved with its words

    def test_none_found_places_the_best_there_is_or_keeps_his_face(self):
        """2.1.0 (the owner: "if I didn't able to find that ... we use there what we have"): P1's unsure guess goes in,
        P3 (nothing at all) leaves his face, and neither leaves a purple card."""
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d) / 'lib'
            lib.mkdir()
            pdir = self.project(d)
            plan = json.loads((pdir / 'plan.json').read_text())
            for it in plan['items']:
                if it['id'] in ('P1', 'P3'):
                    it['none_found'] = True
            (pdir / 'plan.json').write_text(json.dumps(plan))
            tl = self.run_place(pdir, lib)
            self.assertEqual(sorted(it['plan'] for it in tl['tracks']['V2']), ['P1', 'P2'])
            colours = {m['id']: m['color'] for m in tl['markers'] if m.get('by') == 'broll'}
            self.assertEqual(colours, {'G1': 'blue'})

    def test_where_a_hand_made_file_came_from(self):
        """EK-020: a clip cut by hand from a known video (cropped, joined) was credited as "your own file". Its source
        goes into mine/P3.source.txt: a link, and a title when you like; the credits and the description name it."""
        import numpy as np
        from unittest import mock
        from editkaro import assets, broll
        from editkaro.common import imwrite
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d) / 'lib'
            lib.mkdir()
            pdir = self.project(d)
            mine = pdir / 'mine'
            mine.mkdir()
            for n in ('P1', 'P3'):
                imwrite(mine / f'{n}.jpg', np.full((90, 160, 3), 200, np.uint8))
            with mock.patch.object(assets, 'library', return_value=lib):
                assets.remember('yt:hanumanLeap', source='youtube', title='Hanuman leaps to Lanka', channel='A fan of Ram',
                                url='https://www.youtube.com/watch?v=hanumanLeap', official=False,
                                licence='an upload on YouTube: copyright unclear')
            (mine / 'P3.source.txt').write_text('cropped from https://youtu.be/hanumanLeap at 0:12\n', encoding='utf-8')
            (mine / 'P1.source.txt').write_text('A drawing by my sister\n', encoding='utf-8')
            self.assertEqual(sorted(broll.your_files(pdir)['by_id']), ['P1', 'P3'])
            self.assertEqual(broll.your_files(pdir)['ordered'], [])
            self.run_place(pdir, lib)
            top, below = (pdir / 'credits.md').read_text(encoding='utf-8').split('## For the video description')
            p3 = next(x for x in top.splitlines() if x.startswith('- P3 at'))
            self.assertIn('Hanuman leaps to Lanka', p3)
            self.assertIn('A fan of Ram', p3)
            self.assertIn('https://www.youtube.com/watch?v=hanumanLeap', p3)
            self.assertIn('your copy: mine/P3.jpg', p3)
            self.assertIn('not an official source', p3)
            self.assertNotIn('your own file', p3)
            self.assertIn('A drawing by my sister', next(x for x in top.splitlines() if x.startswith('- P1 at')))
            self.assertIn('Hanuman leaps to Lanka', below)                             # the description too
            # a link the library doesn't know, with a title of its own; a file with no note stays "your own file"
            (mine / 'P3.source.txt').write_text('Ravan laughs\nhttps://example.test/ravan-laughs', encoding='utf-8')
            (mine / 'P1.source.txt').unlink()
            self.run_place(pdir, lib)
            text = (pdir / 'credits.md').read_text(encoding='utf-8')
            self.assertIn('Ravan laughs', next(x for x in text.splitlines() if x.startswith('- P3 at')))
            self.assertIn('https://example.test/ravan-laughs', text)
            self.assertIn('your own file', next(x for x in text.splitlines() if x.startswith('- P1 at')))
            # EK-026: whoever wrote the note looked the licence up: taken at its word, no warning
            (mine / 'P3.source.txt').write_text('A museum: the bridge to Lanka https://example.test/bridge Licence: CC0 1.0, no conditions.',
                                                encoding='utf-8')
            (mine / 'P1.source.txt').write_text('A drawing by my sister. Licence: hers, she said yes', encoding='utf-8')
            self.run_place(pdir, lib)
            text = (pdir / 'credits.md').read_text(encoding='utf-8')
            p3, p1 = (next(x for x in text.splitlines() if x.startswith(f'- {k} at')) for k in ('P3', 'P1'))
            self.assertIn('A museum: the bridge to Lanka. CC0 1.0, no conditions. https://example.test/bridge (your copy', p3)
            self.assertNotIn('WARNING', p3)
            self.assertIn('A drawing by my sister. hers, she said yes. ', p1)

    def test_your_files_win_and_are_never_judged(self):
        """mine/P3.jpg fills marker P3 (nothing was found for it); mine/P1.gif beats the weak guess and becomes an mp4
        copy; both credited as your own; the to-do tells you the file name for what is left, and a generation prompt
        only where faking a real thing is impossible."""
        import numpy as np
        from editkaro import broll
        from editkaro.common import imwrite, ffmpeg
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d) / 'lib'
            lib.mkdir()
            pdir = self.project(d)
            before = self.run_place(pdir, lib)
            self.assertIn('Put it into `mine/` named after its marker (`P1.mp4`', (pdir / 'todo.md').read_text())
            self.assertIn('P1', [m.get('id') for m in before['markers']])
            mine = pdir / 'mine'
            mine.mkdir()
            imwrite(mine / 'P3.jpg', np.full((90, 160, 3), 200, np.uint8))
            ffmpeg('-f', 'lavfi', '-i', 'testsrc=size=160x90:rate=10:duration=4', str(mine / 'P1.gif'))
            (mine / 'notes.txt').write_text('not a picture')
            (mine / '01-website.mp4').write_bytes(b'')
            found = broll.your_files(pdir)
            self.assertEqual(sorted(found['by_id']), ['P1', 'P3'])
            self.assertEqual([f.name for f in found['ordered']], ['01-website.mp4'])
            tl = self.run_place(pdir, lib)
            placed = {it['plan']: it for it in tl['tracks']['V2']}
            self.assertEqual(sorted(placed), ['P1', 'P2', 'P3'])
            self.assertTrue(placed['P3']['still'])
            p1 = tl['media'][placed['P1']['media']]
            self.assertTrue(Path(p1['path']).as_posix().endswith('mine-copies/P1.mp4'))   # the GIF, as an mp4
            self.assertAlmostEqual(placed['P1']['src_out'] - placed['P1']['src_in'], 3.0, delta=1.0)
            self.assertNotIn('P1', [m.get('id') for m in tl['markers'] if m.get('by') == 'broll'])
            credits = (pdir / 'credits.md').read_text()
            self.assertIn('P3 at', credits)
            self.assertIn('your own file', credits)
            self.assertNotIn('WARNING', credits.split('## For')[0].split('P3 at')[1].split('\n')[0])
            self.assertFalse(any(k.startswith('yours:') for k in json.loads((lib / 'index.json').read_text())['assets'])
                             if (lib / 'index.json').exists() else False)
            # a search with your file named on the item: one candidate, no judge sheet for it
            finds = json.loads((pdir / 'broll' / 'finds.json').read_text())
            finds['P1'] = {'status': 'strong', 'candidates': [broll.your_candidate(mine / 'P1.gif', 3.0, 1.0)], 'what': 'x'}
            self.assertEqual(finds['P1']['candidates'][0]['in'], 1.0)                      # "mine_from": 1 s in
            v = broll.verdict({'id': 'P1', 'dur': 3.0}, finds['P1'], {'picks': [], 'quick_check': {'ok': [], 'reject': []}})
            self.assertEqual((v['state'], v['why']), ('pick', 'your file'))

    def test_a_newer_version_of_your_file_plays_in_its_own_length(self):
        """The plan names a file ("mine"); after the search it is saved again, longer, under the same name: the place gets
        the new length, not the one the search saw."""
        from editkaro import broll
        from editkaro.common import ffmpeg
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d) / 'lib'
            lib.mkdir()
            pdir = self.project(d)
            mine = pdir / 'mine'
            mine.mkdir()
            film = mine / '01-scene.mp4'
            make = lambda s: ffmpeg('-y', '-f', 'lavfi', '-i', f'testsrc=size=160x90:rate=30:duration={s}', str(film))
            make(1.2)
            plan = json.loads((pdir / 'plan.json').read_text())
            it = next(x for x in plan['items'] if x['id'] == 'P1')
            it['mine'] = film.name
            (pdir / 'plan.json').write_text(json.dumps(plan))
            finds = json.loads((pdir / 'broll' / 'finds.json').read_text())
            finds['P1'] = {'status': 'strong', 'candidates': [broll.your_candidate(film, float(it['dur']))], 'what': it.get('what'), 'mine': film.name}
            (pdir / 'broll' / 'finds.json').write_text(json.dumps(finds))
            long = lambda: next(x for x in self.run_place(pdir, lib)['tracks']['V2'] if x['plan'] == 'P1')['len_f']
            short = long()
            make(6)
            self.assertGreater(long(), short)
            film.unlink()                                   # taken away again: what the search saw is used, nothing breaks
            self.assertIsNone(broll.own_file(pdir, it, {}))

    def test_generation_prompt_only_for_things_and_places(self):
        from editkaro.broll import generation_prompt
        place = {'type': 'broll', 'what': 'a crowded Mumbai local train at dawn.', 'subject': {'type': 'place'}}
        gp = generation_prompt(place, 1080, 1920)
        self.assertTrue(gp.startswith('9:16'))
        self.assertIn('a crowded Mumbai local train at dawn. Nobody speaks', gp)
        for kind in ('no logos', 'no text on screen', 'no dialogue'):
            self.assertIn(kind, gp)
        self.assertTrue(generation_prompt(place, 1920, 1080).startswith('16:9'))
        for subject in ('reviewed_film', 'referenced_film', 'person'):                    # never a fake of something real
            self.assertIsNone(generation_prompt({**place, 'subject': {'type': subject}}, 1920, 1080))
        self.assertIsNone(generation_prompt({'type': 'gif_slot', 'what': 'facepalm'}, 1920, 1080))
        self.assertIsNone(generation_prompt({**place, 'kind': 'screenshot', 'what': 'a disclaimer card'}, 1920, 1080))


if __name__ == '__main__':
    unittest.main()
