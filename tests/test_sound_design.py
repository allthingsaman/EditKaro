"""2.0.0, sound and knowledge: a sound heard again is varied (pitch and level), the cap on sounds a minute (routine
whooshes go first; Claude's own too many is a PROBLEM), "drop then hit" (the music stops just before a reveal's hit),
the note on a long stretch with nothing new on screen, and the language of the words on screen (asked once, kept,
checked). No speech model, no internet; made-up sounds and timelines.

    python run.py test
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import brief, graphics, polish, screentext  # noqa: E402
from tests.test_polish import level_db, tl, tone  # noqa: E402

SR = 48000


def main_freq(x, sr=SR):
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return float(np.fft.rfftfreq(len(x), 1 / sr)[int(np.argmax(spec))])


class VariedRepeats(unittest.TestCase):
    CAT = [{'path': '/s/boing.wav', 'mood': 'funny', 'length': 1.0, 'peak': 0.3, 'norm_db': 2.0}]

    def test_the_second_and_third_use_are_played_differently(self):
        cues = [(10.0, 'funny', 'joke', 'S1', None, 'peak'), (20.0, 'funny', 'joke', 'S2', None, 'peak'),
                (30.0, 'funny', 'joke', 'S3', None, 'peak')]
        got = {g['id']: g for g in polish.place_sfx(cues, self.CAT, vary=True)}
        self.assertNotIn('vary', got['S1'])                                     # the first time: as it is
        self.assertEqual(got['S2']['vary'], {'rate': polish.VARY_RATE[0], 'db': polish.VARY_DB[0]})
        self.assertEqual(got['S3']['vary']['rate'], polish.VARY_RATE[1])         # up, then down
        self.assertLess(got['S2']['gain_db'], got['S1']['gain_db'])              # a little quieter, never louder
        r = polish.VARY_RATE[0]
        self.assertAlmostEqual(got['S2']['length'], round(1.0 / r, 3))           # played faster: shorter
        self.assertEqual(got['S2']['src_length'], 1.0)
        self.assertAlmostEqual(got['S2']['start'], 20.0 - polish.SFX_LEAD - 0.3 / r, places=3)   # its peak still lands
        plain = polish.place_sfx(cues, self.CAT)                                 # off (and as before 2.0.0)
        self.assertFalse(any('vary' in g for g in plain))

    def test_a_song_played_whole_is_never_varied(self):
        cat = [{'path': '/s/song.wav', 'mood': 'meme-ending', 'length': 8.0, 'peak': 1.0, 'norm_db': 0.0}]
        with mock.patch.object(polish, 'song_gain', return_value=-3.0):
            got = polish.place_sfx([(5.0, 'meme-ending', 'end', 'S1', None, 'start', True),
                                    (40.0, 'meme-ending', 'end', 'S2', None, 'start', True)], cat, vary=True)
        self.assertFalse(any('vary' in g for g in got))

    def test_the_file_is_higher_and_its_length_is_what_plays(self):
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            src = tone(Path(d) / 'boing.wav', 2.0, freq=440.0, amp=0.5)
            cue = {'path': str(src), 'offset': 0.0, 'length': round(1.0 / 1.045, 3), 'src_length': 1.0,
                   'gain_db': 0.0, 'start': 3.0, 'vary': {'rate': 1.045, 'db': 0.0}}
            x, sr = sf.read(str(polish.write_sfx(cue, Path(d) / 'S2.wav')))
            self.assertAlmostEqual(len(x) / sr, 1.0 / 1.045, delta=0.005)
            self.assertAlmostEqual(cue['length'], len(x) / sr, delta=0.001)       # the timeline points at what plays
            self.assertAlmostEqual(main_freq(x.mean(axis=1)[: sr // 2]), 440.0 * 1.045, delta=4.0)


def cue(t, cid, mood='funny', whole=False):
    return (t, mood, 'why', cid, None, None, whole)


class SoundsAMinute(unittest.TestCase):
    def test_routine_whooshes_go_first_and_claudes_sounds_stay(self):
        own = [cue(5.0 + 10 * k, f'S{k + 1}') for k in range(5)]                        # 5 of Claude's
        broll = [cue(7.0 + 15 * k, f'W{k + 1:02d}', 'whoosh') for k in range(6)]          # 6 routine whooshes
        gfx = [cue(60.0, 'G01-s1', 'whoosh'), cue(90.0, 'G02-s1', 'click'), cue(90.9, 'G02-s2', 'click')]
        song = [cue(110.0, 'S9', 'meme-ending', whole=True)]
        kinds = {**{c[3]: 'own' for c in own}, **{c[3]: 'broll' for c in broll},
                 **{c[3]: 'graphic' for c in gfx}, 'S9': 'own'}
        kept, gone = polish.thin_sounds(own + broll + gfx + song, kinds, total=120.0, per_min=3)
        # 2 minutes: 6 at most; Claude's 5 and the button (its two clicks are one) stay, the song isn't counted
        self.assertEqual(gone, sorted([c[3] for c in broll] + ['G01-s1']))
        self.assertEqual({c[3] for c in kept}, {c[3] for c in own} | {'G02-s1', 'G02-s2', 'S9'})

    def test_a_graphic_whoosh_outlasts_a_broll_whoosh(self):
        own = [cue(10.0, 'S1'), cue(50.0, 'S2'), cue(90.0, 'S3'), cue(100.0, 'S4')]
        rest = [cue(30.0, 'W01', 'whoosh'), cue(70.0, 'G01-s1', 'whoosh')]
        kinds = {'S1': 'own', 'S2': 'own', 'S3': 'own', 'S4': 'own', 'W01': 'broll', 'G01-s1': 'graphic'}
        _, gone = polish.thin_sounds(own + rest, kinds, total=100.0, per_min=3)   # 5 allowed: one goes
        self.assertEqual(gone, ['W01'])

    def test_a_busy_minute_is_thinned_too(self):
        own = [cue(1.0, 'S1'), cue(300.0, 'S2')]
        busy = [cue(100.0 + 8 * k, f'W{k + 1:02d}', 'whoosh') for k in range(7)]       # 7 whooshes in 50 s
        kinds = {'S1': 'own', 'S2': 'own', **{c[3]: 'broll' for c in busy}}
        kept, gone = polish.thin_sounds(own + busy, kinds, total=600.0, per_min=3)
        self.assertEqual(len(gone), 7 - polish.SOUNDS_BUSY)                        # the average is fine; the minute isn't
        self.assertEqual(polish.busiest([c[0] for c in kept])[0], polish.SOUNDS_BUSY)

    def test_no_cap(self):
        cues = [cue(float(k), f'W{k:02d}', 'whoosh') for k in range(20)]
        kept, gone = polish.thin_sounds(cues, {c[3]: 'broll' for c in cues}, total=30.0, per_min=0)
        self.assertEqual((len(kept), gone), (20, []))

    def test_the_busiest_minute(self):
        self.assertEqual(polish.busiest([0.0, 10.0, 70.0, 75.0, 80.0, 200.0])[0], 3)
        self.assertEqual(polish.busiest([])[0], 0)


class DropThenHit(unittest.TestCase):
    def test_the_music_stops_before_the_hit_and_comes_back_with_it(self):
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            bed = tone(Path(d) / 'bed.wav', 12.0, freq=300.0, amp=0.2, bursts=[(0.0, 8.0)])   # music to 8 s, then none
            placed = [{'id': 'S1', 'start': 5.0, 'drop': 0.3}, {'id': 'S2', 'start': 10.0, 'drop': 0.3},
                      {'id': 'S3', 'start': 7.0}]
            windows = polish.drop_windows(placed)
            self.assertEqual(windows, [(4.7, 5.0, 'S1'), (9.7, 10.0, 'S2')])
            had = polish.apply_drops(bed, windows)
            self.assertEqual(had, {'S1': True, 'S2': False})                      # S2: no music there to stop
            x, sr = sf.read(str(bed), always_2d=True)
            x = x.mean(axis=1)
            seg = lambda a, b: x[int(a * sr):int(b * sr)]
            self.assertLess(level_db(seg(4.76, 4.99)), -60)                       # silent in the gap
            self.assertAlmostEqual(level_db(seg(4.0, 4.6)), level_db(seg(2.0, 2.6)), delta=0.5)   # untouched before
            self.assertAlmostEqual(level_db(seg(5.03, 5.6)), level_db(seg(2.0, 2.6)), delta=0.5)  # back with the hit
            self.assertEqual(len(x) / sr, 12.0)

    def test_the_drop_starts_no_earlier_than_the_video(self):
        self.assertEqual(polish.drop_windows([{'id': 'S1', 'start': 0.1, 'drop': 0.3}]), [(0.0, 0.1, 'S1')])


class Pace(unittest.TestCase):
    def test_nothing_new_for_too_long(self):
        t = tl(4, piece_f=1000)                                                  # 4 pieces of 40 s: 160 s
        t['tracks']['V2'] = [{'rec_f': 500, 'len_f': 100, 'media': 'x'}]           # a clip 20-24 s
        t['zooms'] = [{'f0': 2000, 'f1': 2100, 'kind': 'punch'}, {'f0': 1000, 'f1': 2000, 'kind': 'jump'}]
        t['tracks']['V6'] = [{'rec_f': 3500, 'len_f': 50, 'id': 'G01'}, {'rec_f': 3550, 'len_f': 50, 'id': 'G01'}]
        times = polish.change_times(t)
        self.assertEqual(times, [20.0, 24.0, 80.0, 84.0, 140.0])                  # a jump zoom is no change
        self.assertEqual(polish.still_stretches(times, 160.0, 45.0), [(24.0, 80.0), (84.0, 140.0)])
        notes = polish.still_notes(times, 160.0, 45.0)
        self.assertEqual(len(notes), 2)
        self.assertTrue(notes[0].startswith('0:24.0-1:20.0: 56 s with nothing new'), notes[0])
        self.assertEqual(polish.still_notes(times, 160.0, 0), [])                # switched off

    def test_from_the_plan_before_the_build(self):
        t = tl(4, piece_f=1000)
        plan = {'zooms': [{'at': {'t': 60.0, 't_end': 61.0}}], 'text': [{'at': {'t': 100.0}}],
                'effects': [{'dropped': 'cut', 'anchor': {}}],
                'graphics': [{'kind': 'rank', 'at': {'t': 130.0, 't_end': 132.0, 't_word_end': 130.5}}]}
        times = polish.change_times(t, plan)
        self.assertEqual(times, [60.0, 61.0, 100.0, 130.0 - graphics.KINDS['rank']['lead']])


def checked(plan, total_s=180.0, cfg=None, project=None):
    """polish.check on a made-up video whose words are 'w0 w1 ...' at one a second, 10 to a line."""
    words = [{'w': f'w{k}', 's': float(k), 'e': k + 0.6, 'p': 1.0} for k in range(int(total_s))]
    lines = [{'n': n + 1, 'i0': n * 10, 'i1': n * 10 + 9} for n in range(int(total_s) // 10)]
    t = tl(1, piece_f=int(total_s * 25))
    t['tracks']['V1'][0].update({'src_in': 0.0, 'src_out': total_s, 'rec_range': [0.0, total_s]})
    cat = [{'path': '/s/f.wav', 'mood': 'funny', 'length': 1.0, 'peak': 0.1, 'norm_db': 0.0},
           {'path': '/s/r.wav', 'mood': 'reveal', 'length': 1.0, 'peak': 0.1, 'norm_db': 0.0}]
    with tempfile.TemporaryDirectory() as d:
        pdir = Path(d)
        (pdir / 'transcript').mkdir()
        (pdir / 'transcript' / 'words.json').write_text(json.dumps(words), encoding='utf-8')
        (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(lines), encoding='utf-8')
        (pdir / 'timeline.json').write_text(json.dumps(t), encoding='utf-8')
        (pdir / 'project.json').write_text(json.dumps(project or {}), encoding='utf-8')
        (pdir / 'polish.json').write_text(json.dumps(plan), encoding='utf-8')
        s = {'sounds_per_min': 3, 'still_note_s': 45, 'screen_text': '', **(cfg or {})}
        with mock.patch.object(polish, 'sound_catalog', return_value=cat), \
                mock.patch.object(polish, 'music_tracks', return_value={}), \
                mock.patch.object(polish, 'settings', return_value=s), \
                mock.patch.object(screentext, 'settings', return_value=s), \
                mock.patch.object(graphics, 'ready', return_value=(True, '')):
            return polish.check(pdir, quiet=True)


def sfx(sid, n, mood='funny', **more):
    """A sound on word n (line n // 10 + 1)."""
    return {'id': sid, 'anchor': {'line': f'L{n // 10 + 1}', 'say': f'w{n}'}, 'mood': mood, **more}


class PlanCheck(unittest.TestCase):
    def test_too_many_of_claudes_sounds_is_a_problem_his_asks_are_not_counted(self):
        plan = {'sfx': [sfx(f'S{k:02d}', 5 + 12 * k) for k in range(10)]}        # 10 in 3 minutes: 9 allowed
        _, problems, _ = checked(plan)
        self.assertEqual(len(problems), 1)
        self.assertIn('10 in 3.0 minutes', problems[0])
        plan['sfx'][0]['asked'] = True                                           # the owner asked for one
        _, problems, _ = checked(plan)
        self.assertEqual(problems, [])
        _, problems, _ = checked({'sfx': [sfx(f'S{k:02d}', 5 + 12 * k) for k in range(10)]}, cfg={'sounds_per_min': 0})
        self.assertEqual(problems, [])                                           # no cap

    def test_a_busy_minute_and_too_many_drops_are_notes(self):
        plan = {'sfx': [sfx(f'S{k:02d}', 20 + 8 * k, 'reveal', drop=True if k < 3 else None) for k in range(6)],
                'graphics': [{'id': 'G01', 'kind': 'subscribe', 'anchor': {'line': 'L18', 'say': 'w170'}}]}
        _, problems, notes = checked(plan)
        self.assertEqual(problems, [])
        self.assertTrue(any(n.startswith('sounds: 6 within a minute') for n in notes), notes)
        self.assertTrue(any('3 drops' in n for n in notes), notes)

    def test_the_drop_and_asked_values(self):
        plan = {'sfx': [sfx('S01', 5, drop=0.9), sfx('S02', 30, drop=0.2), sfx('S03', 60, drop=True, whole=True),
                        sfx('S04', 90, asked='yes')]}
        _, problems, _ = checked(plan)
        self.assertEqual(sorted(p.split(':')[0] for p in problems), ['S01', 'S03', 'S04'])

    def test_a_still_stretch_is_noted(self):
        plan = {'zooms': [{'anchor': {'line': 'L3', 'say': 'w20'}}], 'text': [{'id': 'T01', 'kind': 'other',
                'text': 'Jai Bajrang Bali', 'anchor': {'line': 'L15', 'say': 'w140'}}]}
        _, _, notes = checked(plan)
        still = [n for n in notes if 'nothing new on screen' in n]
        self.assertEqual(len(still), 1, still)                  # the punch-in ends at 25 s; 2:20-3:00 is 40 s: fine
        self.assertTrue(still[0].startswith('0:25.0-2:20.0: 115 s'), still[0])

    def test_devanagari_when_he_chose_roman_letters(self):
        plan = {'text': [{'id': 'T01', 'kind': 'character_name', 'text': 'हनुमान', 'anchor': {'line': 'L1', 'say': 'w1'}}],
                'graphics': [{'id': 'G01', 'kind': 'rank', 'anchor': {'line': 'L2', 'say': 'w12'},
                              'words': {'number': '#1', 'name': 'बजरंग बली'}}]}
        _, problems, notes = checked(plan, cfg={'screen_text': 'hinglish'})
        self.assertEqual(sorted(p.split(':')[0] for p in problems), ['G01', 'T01'])
        self.assertIn('his answer', problems[0])
        _, problems, notes = checked(plan)                                       # not asked yet: only a guess
        self.assertEqual(problems, [])
        self.assertEqual(sum('Devanagari letters' in n for n in notes), 2)
        _, problems, notes = checked(plan, cfg={'screen_text': 'hindi'})
        self.assertEqual(problems, [])
        self.assertFalse(any('Devanagari' in n and 'Roman' in n for n in notes))

    def test_english_letters_when_he_chose_hindi_is_only_a_note(self):
        plan = {'text': [{'id': 'T01', 'kind': 'other', 'text': 'Best war scene', 'anchor': {'line': 'L1', 'say': 'w1'}},
                         {'id': 'T02', 'kind': 'film_title', 'text': 'Ramayan (1987)',
                          'anchor': {'line': 'L5', 'say': 'w41'}}]}
        _, problems, notes = checked(plan, project={'screen_text': 'hindi'})
        self.assertEqual(problems, [])
        self.assertEqual([n.split(':')[0] for n in notes if 'English letters' in n], ['T01'])   # a title may stay


class ScreenText(unittest.TestCase):
    def test_asked_once_kept_and_guessed_before(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            pdir.mkdir()
            (pdir / 'project.json').write_text(json.dumps({'language': 'en'}), encoding='utf-8')
            local = Path(d) / 'settings.local.json'
            local.write_text(json.dumps({'brand': 'allthings'}), encoding='utf-8')
            env = {'EDITKARO_LOCAL_SETTINGS': str(local), 'EDITKARO_SETTINGS': str(Path(d) / 'none.json')}
            with mock.patch.dict(os.environ, env):
                self.assertEqual(screentext.chosen(pdir), ('english', 'guessed'))
                self.assertIn('ASK ONCE', screentext.ask_line(pdir))
                self.assertIn('not asked yet', screentext.input_line(pdir))
                where, v = screentext.keep(pdir, 'Roman')                       # his answer, in his words
                self.assertEqual((where, v), (local, 'hinglish'))
                self.assertEqual(json.loads(local.read_text(encoding='utf-8')),
                                 {'brand': 'allthings', 'screen_text': 'hinglish'})   # the rest kept
                self.assertEqual(screentext.chosen(pdir), ('hinglish', 'his answer'))
                self.assertIsNone(screentext.ask_line(pdir))                     # never asked again
                self.assertIn('ON-SCREEN TEXT: Hinglish in Roman letters (his answer)', screentext.input_line(pdir))
                screentext.keep(pdir, 'hindi', this_video=True)                  # one video
                self.assertEqual(screentext.chosen(pdir), ('hindi', 'this video'))
                self.assertEqual(json.loads((pdir / 'project.json').read_text(encoding='utf-8'))['screen_text'], 'hindi')
                with self.assertRaises(SystemExit):
                    screentext.keep(pdir, 'tamil')
            with mock.patch.dict(os.environ, {'EDITKARO_LOCAL_SETTINGS': 'off'}):
                where, _ = screentext.keep(pdir, 'english')                      # no private file: this video
                self.assertEqual(where, pdir / 'project.json')

    def test_a_hinglish_recording_guesses_roman_letters(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'project.json').write_text(json.dumps({'language': 'hinglish'}), encoding='utf-8')
            self.assertEqual(screentext.guess(d), 'hinglish')
            self.assertEqual(screentext.guess(None), 'hinglish')
            self.assertEqual(screentext.normal('Devanagari'), 'hindi')

    def test_brief_keeps_his_answer(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d) / 'p'
            pdir.mkdir()
            (pdir / 'project.json').write_text('{}', encoding='utf-8')
            local = Path(d) / 'settings.local.json'
            argv = ['brief', str(pdir), '--screen-text', 'hindi']
            with mock.patch.dict(os.environ, {'EDITKARO_LOCAL_SETTINGS': str(local)}), \
                    mock.patch.object(sys, 'argv', argv), mock.patch('builtins.print') as said:
                brief.main()
            self.assertEqual(json.loads(local.read_text(encoding='utf-8')), {'screen_text': 'hindi'})
            self.assertIn('Hindi in Devanagari letters', said.call_args[0][0])


class PolishInput(unittest.TestCase):
    def test_the_sounds_and_the_language_lines(self):
        with mock.patch.object(polish, 'settings', return_value={'sounds_per_min': 3}):
            line = polish.sounds_line(240.0)
        self.assertIn('here at most 12 of yours', line)
        self.assertIn('"drop": true', line)
        self.assertIn('"asked": true', line)
        with mock.patch.object(polish, 'settings', return_value={'sounds_per_min': 0}):
            self.assertIn('no cap', polish.sounds_line(240.0))


class OneSoundAtATime(unittest.TestCase):
    """2.1.0: a reveal sound (2.2 s) and a graphic's whoosh 0.6 s after it overlapped on the sound track: in Resolve's
    file every later sound landed 1.55 s late (and in Resolve the whoosh cut the reveal short)."""

    def test_a_routine_whoosh_never_starts_over_another_sound(self):
        placed = [{'id': 'S07', 'mood': 'reveal', 'start': 10.0, 'length': 2.2},
                  {'id': 'G08-s1', 'mood': 'whoosh', 'start': 10.6, 'length': 0.6},    # over S07: left out
                  {'id': 'S08', 'mood': 'funny', 'start': 12.7, 'length': 1.0},       # Claude's own: stays
                  {'id': 'W03', 'mood': 'whoosh', 'start': 13.7, 'length': 0.5},      # after S08 ended: stays
                  {'id': 'G09-s1', 'mood': 'whoosh', 'start': 20.0, 'length': 0.6}]
        kinds = {'S07': 'own', 'G08-s1': 'graphic', 'S08': 'own', 'W03': 'broll', 'G09-s1': 'graphic'}
        self.assertEqual([q['id'] for q in polish.over_sounds(placed, kinds)], ['G08-s1'])

    def test_in_resolves_file_a_sound_over_another_moves_nothing_after_it(self):
        from editkaro import export
        t = tl()
        t['media'].update({f's{k}': {'path': f'/p/S0{k}.wav', 'kind': 'audio', 'polish': True, 'duration': 3.0}
                           for k in range(1, 4)})
        t['tracks']['A3'] = [{'media': 's1', 'src_in': 0.0, 'src_out': 2.2, 'rec_f': 100, 'len_f': 55, 'id': 'S1'},
                             {'media': 's2', 'src_in': 0.0, 'src_out': 0.6, 'rec_f': 115, 'len_f': 15, 'id': 'S2'},
                             {'media': 's3', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': 300, 'len_f': 25, 'id': 'S3'}]
        o = export.otio_timeline(t, 'test', False)
        a3 = next(tr for tr in o.tracks if tr.name == 'A3')
        at = {c.metadata['editkaro']['id']: (c.range_in_parent().start_time.value, c.duration().value)
              for c in a3.find_clips()}
        self.assertEqual(at, {'S1': (100, 15), 'S2': (115, 15), 'S3': (300, 25)})   # S1 ends where S2 starts


if __name__ == '__main__':
    unittest.main()
