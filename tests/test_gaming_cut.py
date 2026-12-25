"""EK-028: the cut of a gaming video. Silence is judged with the game: a black or frozen picture, a menu, a long ride and a
break screen go; shots, a fail screen, what the game's characters say, his reactions and everything he says stay; a soft
fade at every cut. And a talking video is cut exactly as before. No model, no video: a made-up look at a made-up game.

    python run.py test
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import cut as cutlib  # noqa: E402
from editkaro import gamecut as gq  # noqa: E402
from editkaro import gamescan as gs  # noqa: E402
from editkaro import gaming, ingest  # noqa: E402
from editkaro.common import own_where, settings  # noqa: E402

FPS = 4.0


def words(text, at, step=0.4, end='.'):
    ws = text.split()
    return [{'w': w + (end if i == len(ws) - 1 else ''), 's': round(at + i * step, 2), 'e': round(at + i * step + 0.3, 2),
             'p': 0.95} for i, w in enumerate(ws)]


def look(total, shows=(), still=(), black=(), sounds=(), quiet=(), text=()):
    """A made-up scan: the game moves (change 15) and is bright (90) and -35 dB loud, unless told otherwise.
    shows: [(a, b, {kind: share})]; text: [(a, b, {'fail': ...} | {'sub': [...]} | {'break': True})]."""
    n = int(total * FPS) + 1
    at = [k / FPS for k in range(n)]

    def inside(t, spans):
        return any(a <= t < b for a, b in spans)
    out = {'fps': FPS, 'duration': total, 'cam': [3.0] * n,
           'change': [0.1 if inside(t, still) or inside(t, black) else 15.0 for t in at],
           'dark': [4.0 if inside(t, black) else 90.0 for t in at],
           'loud': [-60.0 if inside(t, quiet) else -35.0 for t in at],
           'sounds': [list(s) for s in sounds], 'shows': []}
    t = 1.0
    while t < total:
        sh = next((s for a, b, s in shows if a <= t < b), {'cutscene': 0.4, 'travel': 0.2})
        tx = {}
        for a, b, x in text:
            if a <= t < b:
                tx.update(x)
        out['shows'].append([t, sh, tx])
        t += 2.0
    return out


RIDE = {'travel': 0.9}


def goes(scan, ws, total, **kw):
    return [(q['kind'], *q['range']) for q in gq.stretches(scan, ws, total, **kw)]


class WhatGoes(unittest.TestCase):
    TALK = words('chalo shuru karte hain', 1.0) + words('ab dekhte hain', 40.0)      # talks at 1.0-2.5 and 40.0-41.1

    def test_a_black_or_frozen_picture_with_nothing_said_goes(self):
        for spans in ({'black': [(10, 16)]}, {'still': [(10, 16)]}):
            got = goes(look(50, **spans), self.TALK, 50)
            self.assertEqual(got[:1], [('loading', 10.3, 15.7)], spans)

    def test_a_loud_game_with_nothing_said_stays(self):
        shots = [(4 + 2 * k, 5 + 2 * k, 'shots', 0.8) for k in range(18)]
        self.assertEqual(goes(look(42, shows=[(0, 42, RIDE)], sounds=shots), self.TALK, 42), [])

    def test_a_fail_screen_and_the_seconds_before_it_stay(self):
        ride = look(50, shows=[(0, 50, RIDE)], text=[(20, 26, {'fail': 'wasted'})])
        got = goes(ride, self.TALK, 50)
        self.assertTrue(got)
        for _, a, b in got:
            self.assertFalse(a < 26 and b > 17, f'{a}-{b} cuts into the fail')

    def test_what_the_games_characters_say_stays(self):
        lines = [(t, t + 2, {'sub': [f'line number {n} of the king is said']})
                 for t, n in zip(range(4, 38, 2), ('one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
                                                   'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'last'))]
        with mock.patch.object(gq, 'alike', lambda a, b: a == b):
            self.assertEqual(goes(look(42, shows=[(0, 42, RIDE)], text=lines), self.TALK, 42), [])

    def test_a_task_that_stays_on_the_screen_is_not_speech(self):
        got = goes(look(42, shows=[(0, 42, RIDE)], text=[(3, 40, {'sub': ['Go to the bridge']})]), self.TALK, 42)
        self.assertEqual([k for k, _, _ in got], ['travel'])

    def test_of_a_long_ride_only_the_middle_goes(self):
        got = goes(look(50, shows=[(0, 50, RIDE)]), self.TALK, 50)
        self.assertEqual(len([g for g in got if g[1] < 40]), 1)
        kind, a, b = got[0]
        self.assertEqual(kind, 'travel')
        self.assertAlmostEqual(a, 2.5 + 0.6 + 2.0, delta=0.8)
        self.assertAlmostEqual(b, 40.0 - 0.35 - 2.0, delta=0.8)

    def test_a_ride_he_talks_over_stays(self):
        ws = [w for t in range(1, 48, 5) for w in words('yahan se left lena hai', t)]
        self.assertEqual(goes(look(50, shows=[(0, 50, RIDE)]), ws, 50), [])

    def test_a_short_silence_and_a_quiet_moment_of_a_fight_stay(self):
        ws = words('chup', 1.0) + words('ab', 12.0) + words('bas', 40.0)
        self.assertEqual(goes(look(42), ws, 42)[:1], [('quiet', *goes(look(42), ws, 42)[0][1:])])
        self.assertGreater(goes(look(42), ws, 42)[0][1], 12.0)                    # 1.9 to 11.6 is under 12 s: it stays
        fight = look(42, shows=[(0, 42, {'fight': 0.4, 'cutscene': 0.3})])
        self.assertEqual(goes(fight, ws, 42), [])

    def test_a_menu_left_open_goes(self):
        scan = look(50, shows=[(10, 20, {'menu': 0.8})], still=[])
        for k in range(int(10 * FPS), int(20 * FPS)):
            scan['change'][k] = 2.0
        got = goes(scan, words('dekho', 1.0) + words('haan', 9.0) + words('theek', 21.0) + words('chalo', 27.0) + words('ok', 33.0)
                   + words('ab', 40.0) + words('bas', 46.0), 50)
        self.assertEqual([g[0] for g in got], ['menu'])

    def test_a_break_screen_goes_but_never_his_words(self):
        scan = look(100, still=[(20, 80)], text=[(20, 80, {'break': True})], shows=[(20, 80, {'break': 0.9})])
        ws = words('namaste', 4.0) + words('main abhi aata hoon', 15.0) + words('mic on hai kya', 50.0) + words('wapas aa gaya', 82.0)
        got = goes(scan, ws, 90)
        self.assertEqual({g[0] for g in got}, {'break screen'})
        for w in ws:
            self.assertFalse(any(a < w['e'] and w['s'] < b for _, a, b in got), w)
        self.assertGreater(sum(b - a for _, a, b in got), 50)

    def test_his_reaction_stays(self):
        ride = look(50, shows=[(0, 50, RIDE)])
        got = goes(ride, self.TALK, 50, reactions=[{'a': 20.0, 'b': 21.0, 'kind': 'laugh'}])
        self.assertFalse(any(a < 21.5 and b > 19.2 for _, a, b in got))

    def test_a_cut_edge_looks_for_a_quiet_moment(self):
        ride = look(50, shows=[(0, 50, RIDE)], quiet=[(5.5, 5.75), (37.0, 37.25)])
        _, a, b = goes(ride, self.TALK, 50)[0]
        self.assertAlmostEqual(a, 5.62, delta=0.02)
        self.assertAlmostEqual(b, 37.12, delta=0.02)


class OnTheScreen(unittest.TestCase):
    def test_a_fail_title_and_a_small_line(self):
        big = [('WASTED', (0.35, 0.4, 0.65, 0.52))]
        small = [('your friend was wasted', (0.4, 0.45, 0.6, 0.47))]
        self.assertEqual(gs.read_screen(None, lambda _: big).get('fail'), 'wasted')
        self.assertIsNone(gs.read_screen(None, lambda _: small).get('fail'))

    def test_a_subtitle_in_two_pieces_is_one_line(self):
        rows = [('Take the bridge,', (0.3, 0.90, 0.48, 0.93)), ('my prince', (0.5, 0.90, 0.6, 0.93)),
                ('Go to Lanka', (0.42, 0.95, 0.58, 0.98)), ('12/30', (0.9, 0.05, 0.95, 0.08))]
        self.assertEqual(gs.read_screen(None, lambda _: rows)['sub'], ['Take the bridge, my prince', 'Go to Lanka'])

    def test_a_line_of_one_word(self):                  # "Sita?" where the longer lines are; "Attack" on a button is no line
        def look_(text, x0, x1, y0=0.885, y1=0.915):
            return gs.read_screen(None, lambda _: [(text, (x0, y0, x1, y1))])
        said = [look_(t, 0.5 - w, 0.5 + w) for t, w in (('What was that then?', .07), ('Come with me now.', .06), ('We go to Lanka.', .06))]
        few = [look_('Sita?', 0.478, 0.522), look_('Attack', 0.24, 0.32), look_('Level up', 0.44, 0.56, 0.80, 0.86)]
        self.assertTrue(all('few' in x and 'sub' not in x for x in few))
        got = gs.short_lines(few, said)
        self.assertEqual([x.get('sub') for x in got], [['Sita?'], None, None])
        self.assertEqual(got[0]['at'], [[0.478, 0.885, 0.522, 0.915]])
        self.assertIsNone(gs.short_lines([look_('Sita?', 0.478, 0.522)], said[:1])[0].get('sub'))    # too little seen to know the place

    def test_a_short_answer_said_often_is_no_task(self):
        again = [[t, {}, {'sub': ['Yes.']}] for t in (4, 30, 60, 90, 120)]
        self.assertEqual(gq.screen_lines(again)[1], [])
        stays = [[t, {}, {'sub': ['Follow Lakshman']}] for t in range(4, 16, 2)]
        self.assertEqual(gq.screen_lines(stays)[0], [])

    def test_break_words(self):
        self.assertTrue(gs.read_screen(None, lambda _: [('BE RIGHT BACK', (0.2, 0.4, 0.8, 0.6))])['break'])


class Reactions(unittest.TestCase):
    """A made-up reaction is worse than a missed one."""
    def samples(self, spans=(), hands=()):
        out = []
        for k in range(int(30 * 8)):
            t = k / 8
            happy = next((v for a, b, v in spans if a <= t < b), 0.05)
            up = any(a <= t < b for a, b in hands)
            out.append({'t': t, 'f': t, 'face': [0.8, 0.4, 0.06, 0.12], 'ex': {'happiness': happy, 'surprise': 0.1},
                        'hands': [[[0.78, 0.45]] * 21, [[0.9, 0.45]] * 21] if up else []})
        return out

    def test_teeth_while_talking_are_no_laugh(self):
        self.assertEqual(gaming.find(self.samples([(5, 5.6, 0.91), (12, 12.25, 0.99)]), 8.0), [])

    def test_a_real_grin(self):
        got = gaming.find(self.samples([(5, 5.6, 0.98)]), 8.0)
        self.assertEqual([(r['kind'], r['a']) for r in got], [('laugh', 5.0)])

    def test_right_after_a_fail_less_is_enough(self):
        s = self.samples([(5, 5.5, 0.87)])
        self.assertEqual(gaming.find(s, 8.0), [])
        self.assertEqual(gaming.find(s, 8.0, [(3.0, 5.0, 'wasted')])[0]['kind'], 'fail')

    def test_he_throws_his_head_back_right_after_a_fail(self):
        s = self.samples()
        for k in range(40, 44):                          # away and back, look after look
            s[k]['face'] = [0.76 if k % 2 else 0.8, 0.4, 0.06, 0.12]
        self.assertEqual(gaming.find(s, 8.0), [])        # in a calm moment that is nothing: people move
        got = gaming.find(s, 8.0, [(4.6, 6.0, 'wasted')])
        self.assertEqual([r['kind'] for r in got], ['fail'])
        self.assertAlmostEqual(got[0]['a'], 5.1, delta=0.13)

    def test_he_turns_away_first_and_then_laughs_one_reaction(self):
        s = self.samples([(7.2, 7.8, 0.97)])
        for k in range(40, 44):
            s[k]['face'] = [0.76 if k % 2 else 0.8, 0.4, 0.06, 0.12]
        got = gaming.find(s, 8.0, [(4.6, 6.0, 'wasted')])
        self.assertEqual(len(got), 1)
        self.assertGreater(got[0]['peak'], 7.0)          # (his face large at the laugh at least)

    def test_a_short_shock_only_with_a_start(self):
        s = self.samples()
        s[80]['ex'] = s[81]['ex'] = {'happiness': 0.05, 'surprise': 0.75}
        self.assertEqual(gaming.find(s, 8.0), [])        # (he wiped his nose)
        s[79]['face'] = [0.76, 0.4, 0.06, 0.12]
        self.assertEqual([r['kind'] for r in gaming.find(s, 8.0)], ['shock'])

    def test_both_hands_up_with_a_smile(self):
        self.assertEqual(gaming.find(self.samples([(5, 6, 0.6)], [(5, 6)]), 8.0)[0]['kind'], 'cheer')
        self.assertEqual(gaming.find(self.samples([], [(5, 6)]), 8.0), [])       # hands that only talk


# ---------------------------------------------------------------- the whole cut

def project(total, gaming_=True):
    pj = {'name': 'lanka-game', 'duration': total, 'fps': '25/1', 'width': 1280, 'height': 720,
          'sources': [{'path': 'x.mp4', 'name': 'x.mp4', 'duration': total, 'offset': 0.0, 'width': 1280, 'height': 720,
                       'fps': '25/1', 'size': 5}]}
    if gaming_:
        pj.update(genre='gaming', gaming=True, webcam={'x': 960, 'y': 200, 'w': 216, 'h': 216, 'shape': 'circle'})
    return pj


def build(pj, ws, takes, cut=None, cfg=None):
    cfg = dict(settings(), **(cfg or {}))
    cut = {'decisions': [], **(cut or {})}
    with tempfile.TemporaryDirectory() as d, mock.patch('builtins.print'):
        d = Path(d)
        removals, errors, warns = cutlib.check(d, pj, ws, takes, cut, cfg)
        if errors:
            raise AssertionError(errors)
        return cutlib.build(d, pj, ws, takes, cut, cfg, removals)


class TheCut(unittest.TestCase):
    def setUp(self):
        self.ws = words('chalo shuru karte hain', 1.0) + words('umm ab dekhte hain', 40.0) + words('bas ho gaya', 46.0)
        self.takes = {'groups': [], 'game': {'v': 1, 'list': [
            {'id': 'Q1', 'range': [10.0, 20.0], 'whole': [8.0, 22.0], 'kind': 'travel', 'sure': False},
            {'id': 'Q2', 'range': [25.0, 30.0], 'whole': [24.7, 30.3], 'kind': 'loading', 'sure': True}]}}

    def test_only_the_listed_stretches_go(self):
        tl, removals = build(project(60.0), self.ws, self.takes)
        self.assertEqual([it['rec_range'] for it in tl['tracks']['V1']], [[0.0, 10.0], [20.0, 25.0], [30.0, 60.0]])
        self.assertEqual([(r['num'], r['kind'], r['label']) for r in removals], [(1, 'travel', 'Q1'), (2, 'loading', 'Q2')])
        self.assertEqual(tl['gaming']['webcam']['shape'], 'circle')
        self.assertEqual(tl['stats']['pauses'] + tl['stats']['fillers'], 0)      # no pause and no "umm" cut by itself

    def test_answers(self):
        tl, _ = build(project(60.0), self.ws, self.takes, {'game': {'Q1': 'keep', 'Q2': [26.0, 28.0]}})
        self.assertEqual([it['rec_range'] for it in tl['tracks']['V1']], [[0.0, 26.0], [28.0, 60.0]])
        tl, _ = build(project(60.0), self.ws, self.takes, {'restored': [{'num': 1, 'range': [10.0, 20.0]}]})
        self.assertEqual(len(tl['tracks']['V1']), 2)                             # "keep #1"

    def test_wrong_answers_are_named(self):
        for bad in ({'Q9': 'keep'}, {'Q1': 'maybe'}, {'Q1': [50, 55]}, ['Q1']):
            self.assertTrue(gq.problems(self.takes, {'game': bad}), bad)
        self.assertEqual(gq.problems(self.takes, {}), [])

    def test_a_soft_fade_at_every_cut_and_never_on_a_word(self):
        ws = self.ws + words('ye', 9.7) + words('dekho', 20.05)
        ws.sort(key=lambda w: w['s'])
        tl, _ = build(project(60.0), ws, self.takes)
        a1 = tl['tracks']['A1']
        self.assertGreaterEqual(a1[1]['fade_out'], 0.25)                         # before the loading screen: soft
        self.assertGreaterEqual(a1[2]['fade_in'], 0.15)
        self.assertLessEqual(a1[0]['fade_out'], 0.05)                            # "ye" ends right at the cut
        self.assertLessEqual(a1[1]['fade_in'], 0.05)                             # "dekho" starts right after it

    def test_groups_not_decided_stay_whole(self):
        takes = {**self.takes, 'groups': [{'id': 'G1', 'kind': 'FUMBLE', 'range': [1.0, 1.7], 'takes': {},
                                           'options': {'X': {'range': [1.0, 1.7]}}}]}
        tl, removals = build(project(60.0), self.ws, takes)
        self.assertEqual(len(removals), 2)

    def test_no_look_no_cut(self):
        tl, _ = build(project(60.0), self.ws, {'groups': [], 'game': {'v': 1, 'list': [], 'problem': 'x'}})
        self.assertEqual(len(tl['tracks']['V1']), 1)


class ATalkingVideoAsBefore(unittest.TestCase):
    """The same words cut by the version before EK-028 (commit bcddd3f) gave these pieces."""
    WS = (words('Namaste dosto aaj Ramayana ki baat', 1.0) + words('Ravan ne umm Sita ko uthaya', 5.0)
          + words('phir Ram Lanka gaye', 12.0) + words('aur wahan yudh hua', 15.2))

    def test_the_same_timeline(self):
        tl, removals = build(project(24.0, gaming_=False), self.WS, {'groups': []})
        got = [[it['rec_range'], it['rec_f'], it['len_f'], a['fade_in'], a['fade_out']]
               for it, a in zip(tl['tracks']['V1'], tl['tracks']['A1'])]
        self.assertEqual(got, OLD_PIECES)
        self.assertEqual([(r['kind'], r['range']) for r in removals], OLD_REMOVALS)
        self.assertNotIn('gaming', tl)

    def test_a_game_edited_as_a_normal_video(self):
        pj = {**project(24.0), 'gaming': False}                                  # "treat it as a normal video"
        self.assertIsNone(gq.for_takes(Path('.'), pj, self.WS, settings()))
        tl, _ = build(pj, self.WS, {'groups': []})
        self.assertEqual([it['rec_range'] for it in tl['tracks']['V1']], [p[0] for p in OLD_PIECES])


OLD_PIECES = [[[0.72, 3.56], 0, 71, 0.01, 0.03], [[4.84, 5.76], 71, 23, 0.01, 0.03], [[6.12, 7.56], 94, 36, 0.01, 0.05],
              [[11.84, 13.76], 130, 48, 0.03, 0.03], [[15.04, 17.28], 178, 56, 0.01, 0.12]]
OLD_REMOVALS = [('dead air', [0.0, 0.7]), ('dead air', [17.3, 24.0])]


# ---------------------------------------------------------------- a piece of a long stream

class APiece(unittest.TestCase):
    def test_from_and_to(self):
        self.assertEqual(ingest.piece_of(9000.0, 3720.0, 4020.0), (3720.0, 4020.0))
        self.assertEqual(ingest.piece_of(9000.0, 8900.0, None), (8900.0, 9000.0))
        self.assertEqual(ingest.piece_of(None, 10.0, 20.0), (10.0, 20.0))
        for bad in ((9000.0, 9100.0, None), (9000.0, 50.0, 40.0)):
            with self.assertRaises(SystemExit), mock.patch('builtins.print'), mock.patch('sys.stderr'):
                ingest.piece_of(*bad)

    def test_times_are_the_streams_own(self):
        link = [{'name': 'video.mp4', 'offset': 0.0, 'duration': 300.0, 'stream_at': 3720.0, 'stream_s': 9060.0}]
        self.assertEqual(own_where(link, 80.0), '1:03:20 in your 2:31:00 stream')
        self.assertEqual(own_where([{**link[0], 'stream_s': None}], 80.0), '1:03:20 in your stream')
        file_ = [{'name': 'x.mp4', 'offset': 0.0, 'duration': 300.0, 'in': 3720.0, 'file_duration': 9060.0}]
        self.assertEqual(own_where(file_, 80.0), '1:03:20 in your 2:31:00 video')

    def test_only_the_piece_is_fetched(self):
        with tempfile.TemporaryDirectory() as d, mock.patch('builtins.print'):
            calls = []

            def run(*args, **kw):
                calls.append(args)
                out = Path(args[args.index('-o') + 1].replace('%(ext)s', 'mp4'))
                out.write_bytes(b'x')
                return mock.Mock(returncode=0, stderr='', stdout='')
            with mock.patch('editkaro.youtube.run', run):
                a = ingest.download('https://example.com/v', Path(d), (3720.0, 4020.0))
                b = ingest.download('https://example.com/v', Path(d))
            self.assertIn('*3720.00-4020.00', calls[0])
            self.assertNotIn('--download-sections', calls[1])
            self.assertNotEqual(a.name, b.name)

    def test_the_same_file_another_piece_is_another_project(self):
        old = {'sources': [{'path': 'x.mp4', 'in': 60.0, 'duration': 30.0}]}
        self.assertTrue(ingest.same_recording(old, ['x.mp4'], (60.0, 90.0)))
        self.assertFalse(ingest.same_recording(old, ['x.mp4'], (120.0, 150.0)))

    @unittest.skipUnless(shutil.which('ffmpeg') and os.environ.get('EDITKARO_FULL'), 'only with --full')
    def test_a_piece_of_a_file(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25:d=12', '-f', 'lavfi',
                            '-i', 'sine=f=220:d=12:sample_rate=48000', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', str(d / 'raw.mp4')], check=True)
            env = dict(os.environ, EDITKARO_OUTPUT=str(d / 'output'))
            r = subprocess.run([sys.executable, str(ROOT / 'run.py'), 'ingest', str(d / 'raw.mp4'), '--from', '0:04', '--to', '9',
                                '--no-transcribe', '--name', 'piece'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
                               errors='replace', env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            pj = json.loads((d / 'output' / 'piece' / 'project.json').read_text(encoding='utf-8'))
            self.assertEqual((pj['duration'], pj['sources'][0]['in']), (5.0, 4.0))
            self.assertAlmostEqual(pj['sources'][0]['file_duration'], 12.0, delta=0.1)
            import soundfile as sf
            self.assertEqual(sf.info(str(d / 'output' / 'piece' / 'audio16k.wav')).frames, 5 * 16000)


if __name__ == '__main__':
    unittest.main()
