"""EK-053: the game's voices lifted where nobody in the room talks. Made-up sounds (tones and noise), no model, no internet, no card.

    python run.py test
"""
import contextlib
import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import gamevoice as gv, voice  # noqa: E402
from editkaro.common import load_json, save_json  # noqa: E402
from editkaro.render import read_audio  # noqa: E402
from tests.test_gameheard import FIRST_S, GAME, ROOM, SR, Video  # noqa: E402

FPS = gv.FPS
R = -20.0                                                       # the room's level in these curves


def steps(*parts):
    """(strength, loudest sample) of steps of 20 ms: (seconds, dB) one after the other."""
    db = np.concatenate([np.full(int(round(s * FPS)), float(v)) for s, v in parts])
    return 10 ** (db / 10), 10 ** ((db + 3) / 20)


def on(n, *spans):
    out = np.zeros(n, bool)
    for a, b in spans:
        out[int(a * FPS):int(b * FPS)] = True
    return out


class TheCurve(unittest.TestCase):
    def test_a_line_comes_out_under_the_room_and_the_rooms_words_stay(self):
        pw, pk = steps((2, R), (1, -80), (4, -45), (1, -80), (2, R))
        n = len(pw)
        g = gv.curve(pw, pk, on(n, (0, 2), (8, 10)), on(n, (3, 7)), R)
        self.assertTrue((g[:100] == 0).all() and (g[400:] == 0).all())
        self.assertAlmostEqual(float(np.median(g[160:340])), 45 - 20 - gv.UNDER_DB, delta=0.5)
        self.assertLess(float(np.ptp(g[175:325])), 1.0)         # (one amount for the whole line)

    def test_a_pause_in_a_dialogue_does_not_breathe(self):
        pw, pk = steps((1, R), (1, -80), (3, -45), (1.5, -62), (3, -45), (1, -80))
        g = gv.curve(pw, pk, on(len(pw), (0, 1)), on(len(pw), (2, 5), (6.5, 9.5)), R)
        self.assertLess(float(np.ptp(g[3 * FPS:9 * FPS])), 1.0)

    def test_wind_and_silence_are_hardly_lifted(self):
        pw, pk = steps((1, R), (8, -50))
        g = gv.curve(pw, pk, on(len(pw), (0, 1)), on(len(pw)), R)
        self.assertAlmostEqual(float(g[5 * FPS]), gv.QUIET_UP, delta=0.1)
        pw, pk = steps((1, R), (8, -90))
        self.assertEqual(float(gv.curve(pw, pk, on(len(pw), (0, 1)), on(len(pw)), R).max()), 0.0)

    def test_never_more_than_the_most_and_a_louder_game_is_left_alone(self):
        pw, pk = steps((1, R), (5, -65))
        self.assertLessEqual(float(gv.curve(pw, pk, on(len(pw), (0, 1)), on(len(pw), (1, 6)), R).max()), gv.UP_DB + 1e-6)
        pw, pk = steps((1, R), (1, -80), (5, R - 4), (1, -80))
        self.assertLess(float(gv.curve(pw, pk, on(len(pw), (0, 1)), on(len(pw), (2, 7)), R)[3 * FPS:6 * FPS].max()), 0.01)

    def test_a_bang_is_lifted_less_and_the_words_beside_it_are_not_lost(self):
        pw, pk = steps((1, R), (1, -80), (3, -45), (0.1, R - 2), (3, -45), (1, -80))
        g = gv.curve(pw, pk, on(len(pw), (0, 1)), on(len(pw), (2, 8.1)), R)
        self.assertLess(float(g[5 * FPS + 2]), 5.0)
        self.assertGreater(float(g[5 * FPS - 10]), 18.0)
        self.assertGreater(float(g[5 * FPS + 15]), 18.0)

    def test_a_laugh_nobody_wrote_down_stays_as_it_is(self):
        pw, pk = steps((1, R), (1, -80), (3, -45), (0.8, R - 3), (3, -45))
        g = gv.curve(pw, pk, on(len(pw), (0, 1)), on(len(pw), (2, 8.8)), R)
        self.assertEqual(float(g[5 * FPS:int(5.8 * FPS)].max()), 0.0)

    def test_a_short_gap_between_two_words_is_left(self):
        pw, pk = steps((1, R), (0.6, -45), (1, R))
        self.assertEqual(float(gv.curve(pw, pk, on(len(pw), (0, 1), (1.6, 2.6)), on(len(pw), (1, 1.6)), R).max()), 0.0)


class IsItWanted(Video):
    def want(self, cfg='lift', **project):
        save_json(self.p / 'project.json', {**self.project, **project})
        self.cfg['game_voice'] = cfg
        return gv.want(self.p)

    def test_new_gaming_videos_only_and_every_way_back(self):
        self.assertEqual(self.want(), 'lift')
        self.assertIsNone(self.want(created='2026-12-31T20:00:00'))
        self.assertEqual(self.want('always', created='2026-12-31T20:00:00'), 'lift')
        self.assertIsNone(self.want('as recorded'))
        self.assertIsNone(self.want(False))
        self.assertIsNone(self.want(game_voice='as recorded'))
        self.assertEqual(self.want('as recorded', game_voice='lift', created='2026-12-31T20:00:00'), 'lift')
        self.assertIsNone(self.want(genre='film-review'))
        self.assertIsNone(self.want(gaming=False))


class TheFile(Video):
    def at(self, f, a, b):
        return read_audio(str(f), a + FIRST_S, b + FIRST_S)

    def db(self, f, a, b):
        return float(10 * np.log10((self.at(f, a, b) ** 2).mean() + 1e-12))

    def test_the_game_is_lifted_and_the_room_is_the_same_to_the_sample(self):
        media = self.tl['media']['m1']
        self.assertEqual(voice.sound_of(self.p, media), str(self.src))
        self.assertEqual(voice.prepare(self.p, quiet=True), {})      # (nothing to clean; the game is lifted by the same call)
        f = voice.sound_of(self.p, media)
        self.assertEqual(Path(f).name, 'game-part-01.flac')
        for a, b, w in ROOM:
            self.assertLess(float(np.abs(self.at(f, a, b) - self.at(self.src, a, b)).max()), 1e-4, w)
        a, b = GAME[0][:2]
        room = self.db(self.src, *ROOM[0][:2])
        self.assertGreater(room - self.db(self.src, a + .3, b - .3), 24)
        self.assertAlmostEqual(room - self.db(f, a + .3, b - .3), gv.UNDER_DB, delta=1.5)
        a, b = GAME[1][:2]                                       # (near the room already)
        self.assertLess(abs(self.db(f, a + .3, b - .3) - self.db(self.src, a + .3, b - .3)), 3.5)
        row = gv.book(self.p)[str(self.src)]
        self.assertGreater(row['room_db'] - row['game_db'], row['room_db'] - row['lifted_db'])
        self.assertIn("the room's words are untouched", gv.told(row))

    def test_it_is_kept_until_something_under_it_changes(self):
        f = Path(gv.prepare(self.p, quiet=True)[str(self.src)])
        os.utime(f, (1, 1))
        gv.prepare(self.p, quiet=True)
        self.assertEqual(f.stat().st_mtime, 1)
        save_json(self.p / 'transcript' / 'words.json', self.words + [{'w': 'Arre', 's': 15.0, 'e': 15.5}])
        gv.prepare(self.p, quiet=True)
        self.assertGreater(f.stat().st_mtime, 1)
        self.assertLess(float(np.abs(self.at(f, 15.0, 15.5) - self.at(self.src, 15.0, 15.5)).max()), 1e-4)

    def test_another_sound_under_it_is_never_covered(self):
        """A voice cleaned later (or taken back): the game lifted in the old sound isn't played for the new one."""
        import soundfile as sf
        gv.prepare(self.p, quiet=True)
        clean = self.p / 'voice' / 'part-01.wav'
        sf.write(str(clean), self.x * 0.5, SR, subtype='FLOAT')
        save_json(self.p / 'voice' / 'voice.json', {str(self.src): {'wav': str(clean)}})
        media = self.tl['media']['m1']
        self.assertEqual(voice.sound_of(self.p, media), str(clean))
        self.assertIsNone(gv.state(self.p))                      # (so nobody says "it is lifted" of it)
        gv.prepare(self.p, quiet=True)                           # (then the cleaned voice is what is lifted)
        self.assertEqual(Path(voice.sound_of(self.p, media)).name, 'game-part-01.flac')
        self.assertEqual(gv.book(self.p)[str(self.src)]['base'], str(clean))

    def test_a_song_on_the_radio_is_not_lifted(self):
        self.scan = {'shows': [], 'sounds': [(4.5, 8.0, 'music', 0.9)]}
        f = gv.prepare(self.p, quiet=True)[str(self.src)]
        self.assertLess(self.db(f, 5.5, 6.5) - self.db(self.src, 5.5, 6.5), gv.QUIET_UP + 0.5)

    def test_undo_and_the_command(self):
        def run(*args):
            out = io.StringIO()
            with mock.patch.object(gv, 'project_dir', lambda n: self.p), mock.patch.object(sys, 'argv', ['gamevoice', 'lanka', *args]), contextlib.redirect_stdout(out):
                gv.main()
            return out.getvalue()
        self.assertIn('dB under it', run('--check'))
        self.assertFalse((self.p / 'voice').exists())
        self.assertIn("the game's voices:", run())
        self.assertIn('as it was recorded', run('--undo'))
        self.assertEqual(load_json(self.p / 'project.json')['game_voice'], 'as recorded')
        self.assertEqual(list((self.p / 'voice').glob('*')), [])
        self.assertEqual(voice.sound_of(self.p, self.tl['media']['m1']), str(self.src))
        self.assertEqual(gv.prepare(self.p, quiet=True), {})     # (and it stays so)
        run()                                                    # (his word again)
        self.assertEqual(load_json(self.p / 'project.json')['game_voice'], 'lift')

    def test_an_older_video_keeps_the_sound_he_heard(self):
        save_json(self.p / 'project.json', {**self.project, 'created': '2026-12-30T10:00:00'})
        self.assertEqual(gv.prepare(self.p, quiet=True), {})
        self.assertIsNone(gv.state(self.p))

    def test_the_file_for_resolve(self):
        import soundfile as sf
        gv.prepare(self.p, quiet=True)
        media = self.tl['media']['m1']
        out = voice.resolve_sound(self.p, media)
        self.assertEqual(Path(out).name, 'voice-game-part-01.wav')
        x, sr = sf.read(out, dtype='int16')
        y, _ = sf.read(voice.sound_of(self.p, media), dtype='int16')
        self.assertEqual((sr, x.shape), (SR, y.shape))
        self.assertTrue(np.array_equal(x, y))                    # (from the recording's first second, the silence before the first piece too)
        self.assertEqual(int(np.abs(x[:int(FIRST_S * SR) - 1]).max()), 0)

    def test_a_long_recording_only_what_the_edit_takes(self):
        with mock.patch.object(gv, 'LONG_S', 10.0):
            self.tl['tracks']['V1'][0].update(src_in=10.0, src_out=14.0)
            save_json(self.p / 'timeline.json', self.tl)
            self.assertEqual(gv._needed(self.p, self.project, str(self.src)), [(10.0 - gv.ROOM_S, 14.0 + gv.ROOM_S)])

    def test_the_levels_are_the_rooms_own(self):
        """The same scene recorded 12 dB quieter: lifted by the same amount (no fixed numbers)."""
        import soundfile as sf
        f = gv.prepare(self.p, quiet=True)[str(self.src)]
        up = self.db(f, 5.5, 6.5) - self.db(self.src, 5.5, 6.5)
        self.sound(self.x * 0.25)
        sf.write(str(self.p / 'audio16k.wav'), self.x[int(FIRST_S * SR)::3][:32 * 16000], 16000)
        f = gv.prepare(self.p, quiet=True)[str(self.src)]
        self.assertAlmostEqual(self.db(f, 5.5, 6.5) - self.db(self.src, 5.5, 6.5), up, delta=0.5)


if __name__ == '__main__':
    unittest.main()
