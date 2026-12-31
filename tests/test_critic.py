"""1.4.0, the editor that understands, phase 2: the critic before you see the edit. Where its pictures go, what is on
screen in words (facts, never the planner's reasons), the facts code measures, the review's check, the merge (a
"must" needs a code fact or a second critic), the second look, a fix skipped, round 2 on what changed, and the list
the storyboard shows you."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import critic as cr  # noqa: E402
from tests.test_reader import tiny_video  # noqa: E402
from tests.test_storyboard import project  # noqa: E402


def clip(path, seconds, colour=None):
    src = f'color=c={colour}:size=640x360:rate=25:duration={seconds}' if colour else \
        f'testsrc2=size=640x360:rate=25:duration={seconds}'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', src, '-pix_fmt', 'yuv420p', str(path)], check=True)


def v2(media, t0, length, plan, layout='full', src_in=0.0, fps=25):
    return {'media': media, 'src_in': src_in, 'src_out': src_in + length, 'rec_in': t0, 'rec_f': int(round(t0 * fps)),
            'len_f': int(round(length * fps)), 'plan': plan, 'layout': layout, 'still': False, 'label': f'{plan} secret why'}


def made_up_edit(d):
    """A 60 s edit (12 lines, one every 5 s) with a mistake of each kind code can measure."""
    from PIL import Image, ImageDraw
    pdir, words, tl = project(d, n_lines=12, every=5.0)
    tiny_video(Path(d) / 'raw.mp4', 60)
    clip(Path(d) / 'trailer.mp4', 12)
    clip(Path(d) / 'black.mp4', 3, 'black')
    tl['media'].update({'c1': {'path': str(Path(d) / 'trailer.mp4'), 'kind': 'asset', 'asset': 'yt:abc', 'offset': 0.0},
                        'c2': {'path': str(Path(d) / 'black.mp4'), 'kind': 'asset', 'asset': 'yt:blk', 'offset': 0.0},
                        'c3': {'path': str(Path(d) / 'trailer.mp4'), 'kind': 'asset', 'asset': 'yt:other', 'offset': 0.0}})
    tr = tl['tracks']
    tr['V2'] = [v2('c1', 10.0, 2.6, 'P1'),                       # L3 (a punchline) under a full-screen clip
                v2('c1', 20.0, 0.6, 'P2', src_in=2.7),           # L5 (a scene): a flash
                v2('c1', 30.0, 4.0, 'P3', src_in=3.5), v2('c1', 34.2, 4.0, 'P4', src_in=7.6),
                v2('c1', 38.4, 4.0, 'P5', src_in=4.0),           # 12 s of clips in a row; P5 repeats P3's stretch
                v2('c2', 50.0, 2.0, 'P6'),                       # a black clip
                {**v2('c3', 25.0, 1.0, 'P8', 'corner'), 'box': {'scale': 0.4, 'cx': 0.5, 'cy': 0.3}},   # on his face
                {**v2('c3', 27.0, 1.0, 'P9', 'ring', src_in=2.0),                                   # a wall: meant to
                 'box': {'scale': 0.5, 'cx': 0.5, 'cy': 0.3, 'w': 0.5, 'h': 0.6, 'cover': True}}]   # cover him
    ink = Image.new('RGBA', (640, 360), (0, 0, 0, 0))
    ImageDraw.Draw(ink).rectangle([200, 60, 440, 160], fill=(0, 0, 0, 230))       # over the middle (the "face")
    ink.save(Path(d) / 'over.png')
    edge = Image.new('RGBA', (640, 360), (0, 0, 0, 0))
    ImageDraw.Draw(edge).rectangle([0, 300, 300, 350], fill=(0, 0, 0, 230))       # runs off the left edge
    edge.save(Path(d) / 'edge.png')
    tl['media'].update({'t1': {'path': str(Path(d) / 'over.png'), 'kind': 'still'},
                        't2': {'path': str(Path(d) / 'edge.png'), 'kind': 'still'}})
    tr['V3'] = [{'media': 't1', 'src_in': 0, 'src_out': 2, 'rec_f': 5 * 25, 'len_f': 50, 'kind': 'text', 'id': 'T1',
                 'text': 'BIG WORDS'},
                {'media': 't2', 'src_in': 0, 'src_out': 2, 'rec_f': 45 * 25, 'len_f': 50, 'kind': 'text', 'id': 'T2',
                 'text': 'Ramayana (2026)'}]
    tl['markers'] = [{'at': 56.0, 'frame': 1400, 'color': 'purple', 'by': 'broll', 'id': 'P7', 'what': 'Hanuman', 'dur': 2.0}]
    (pdir / 'timeline.json').write_text(json.dumps(tl))
    (pdir / 'polish.json').write_text(json.dumps({'text': [{'id': 'T1', 'kind': 'other'}, {'id': 'T2', 'kind': 'film_title'}]}))
    (pdir / 'read').mkdir()
    (pdir / 'read' / 'reader.json').write_text(json.dumps({'lines': [{'line': 'L3', 'mark': 'punchline'},
                                                                     {'line': 'L5', 'mark': 'scene'}]}))
    (pdir / 'project.json').write_text(json.dumps({'name': 'p', 'genre': 'talking-head', 'wishes': ['keep it fun']}))
    return pdir, tl


def face_in_the_middle(img):
    return (img.width * 0.35, img.height * 0.15, img.width * 0.65, img.height * 0.5)


class WherePicturesGo(unittest.TestCase):
    def test_every_change_the_clip_ends_strips_and_one_every_5_s(self):
        tl = {'fps': '25/1', 'duration': 40.0,
              'tracks': {'V2': [v2('c', 2.0, 4.0, 'P1'), v2('c', 12.0, 1.0, 'P2'), v2('c', 13.0, 1.0, 'P3'),
                                v2('c', 14.0, 1.0, 'P4')],
                         'V5': [{'rec_f': 750, 'len_f': 75, 'id': 'E1'}]}}
        bs = [{'n': 1, 't': 0.0, 'end': 2.0}, {'n': 2, 't': 2.0, 'end': 12.0}, {'n': 3, 't': 12.0, 'end': 40.0}]
        ts = cr.tile_times(tl, bs)
        plain = [t for t, s in ts if not s]
        self.assertTrue(any(abs(t - 5.65) < 0.01 for t in plain), plain)            # near the end of a 4 s clip
        self.assertEqual(len([s for t, s in ts if s == 'E1']), cr.STRIP_N)          # the effect moves: a strip
        self.assertEqual(len([s for t, s in ts if s.startswith('fast-')]), cr.STRIP_N)   # three short clips in 3 s
        alls = sorted(t for t, _ in ts)
        self.assertTrue(all(b - a <= cr.FILL_S + 0.01 for a, b in zip(alls, alls[1:])))
        self.assertTrue(all(b - a >= cr.NEAR_S - 1e-6 for a, b in zip(sorted(plain), sorted(plain)[1:])))


class TheFacts(unittest.TestCase):
    def test_what_code_measures_and_the_words_on_screen(self):
        with tempfile.TemporaryDirectory() as d:
            pdir, tl = made_up_edit(d)
            index = {'assets': {'yt:abc': {'title': 'Ramayana | Official Trailer', 'channel': 'Studio', 'official': True}}}
            with mock.patch('editkaro.assets.index', return_value=index), \
                    mock.patch.object(cr, '_face_box', face_in_the_middle), \
                    mock.patch.object(cr, 'EXPLAIN_MIN_S', 2.0), mock.patch('builtins.print'):
                n = cr.make(pdir)
            self.assertEqual(n, 1)
            text = (pdir / 'critic' / 'r1' / 'critic-input.txt').read_text(encoding='utf-8')
            self.assertIn('from "Ramayana | Official Trailer" (Studio, official)', text)
            self.assertNotIn('secret why', text)                    # never the planner's reasons
            self.assertIn('THE OWNER SAID', text)
            self.assertIn('{punchline}', text)
            self.assertTrue((pdir / 'critic' / 'r1' / 'sheet-01.jpg').exists())
            facts = json.loads((pdir / 'critic' / 'r1' / 'facts.json').read_text(encoding='utf-8'))['facts']
            kinds = {f['kind'] for f in facts}
            for want in ('face_on_punchline', 'clip_too_short', 'repeat', 'black_or_empty', 'card_left',
                         'title_without_clip', 'text_over_face', 'text_cut_off'):
                self.assertIn(want, kinds)
            rep = next(f for f in facts if f['kind'] == 'repeat')
            self.assertEqual(rep['ids'], ['P5', 'P3'])
            blk = [f for f in facts if f['kind'] == 'black_or_empty']
            self.assertEqual([f['ids'] for f in blk], [['P6']])     # once, the black clip only (a test pattern is not)
            self.assertEqual([f['ids'] for f in facts if f['kind'] == 'text_over_face'], [['T1'], ['P8']])
            # EK-019: 12 s of clips in a row is no fault by itself ("There is no strict rule for that"), unless the
            # setting brings the rule back; a critic who says so anyway is not heard, one who names a clip that has
            # nothing to do with the words is
            self.assertNotIn('face_gone', kinds)
            r1 = pdir / 'critic' / 'r1'
            tiles = json.loads((r1 / 'tiles.json').read_text(encoding='utf-8'))['tiles']
            near = min(tiles, key=lambda x: abs(x['t'] - 32.0))['n']
            (r1 / 'review.json').write_text(json.dumps({'facts': [], 'problems': [
                {'tile': near, 'kind': k, 'what': 'his face is away', 'fix': 'drop P3'} for k in ('face_gone', 'unrelated_clip')]}))
            for rule, want in ((False, []), (True, ['face_gone'])):
                with mock.patch.object(cr, 'share_rule', return_value=rule), mock.patch('builtins.print'), \
                        mock.patch.object(cr, 'rounds_cfg', return_value=(9.5, 3)):
                    self.assertEqual(cr.merge(pdir), 0)
                fx = json.loads((pdir / 'critic' / 'fixes.json').read_text(encoding='utf-8'))
                said = {f['kind'] for f in fx['fix'] + fx['pending'] + fx['for_you'] if 'critic' in f['by'] and 'fact' not in f}
                self.assertEqual(said, {'unrelated_clip', *want})
            with mock.patch.object(cr, 'share_rule', return_value=True), mock.patch('editkaro.assets.index', return_value=index), \
                    mock.patch.object(cr, '_face_box', face_in_the_middle), mock.patch('builtins.print'):
                self.assertIn('face_gone', {f['kind'] for f in cr.measure(pdir, tl, tiles, True)})


class ChangedGraphics(unittest.TestCase):
    def test_other_words_on_the_same_graphic_are_another_picture(self):
        """EK-020: a graphic whose words changed, at the same time under the same id, was still "seen before": the
        critic looked at its old picture. A graphic (or a text) drawn again just the same is not a change."""
        with tempfile.TemporaryDirectory() as d:
            pdir, words, tl = project(d, n_lines=4, every=5.0)
            tl['media'].update({'gfx-G01': {'path': 'p/G01/frames-aaaaaaaa.mov', 'kind': 'video'},
                                'fx-E1': {'path': 'p/E1/frames-aaaaaaaa.mov', 'kind': 'video'},
                                'txt-T1': {'path': str(Path(d) / 'T1-aaaaaaaa.png'), 'kind': 'still'}})
            for tr, mid, i in (('V6', 'gfx-G01', 'G01'), ('V5', 'fx-E1', 'E1'), ('V3', 'txt-T1', 'T1')):
                tl['tracks'][tr] = [{'media': mid, 'src_in': 0, 'src_out': 2, 'rec_f': 50, 'len_f': 50, 'id': i, 'text': 'x'}]

            def seen():
                return cr.on_screen(pdir, tl, 3.0, {'assets': {}})[2]
            Path(d, 'T1-aaaaaaaa.png').write_bytes(b'x')
            first = seen()
            os.utime(Path(d) / 'T1-aaaaaaaa.png', (1, 1))                    # built again, nothing changed
            self.assertEqual(seen(), first)
            for mid in ('gfx-G01', 'fx-E1', 'txt-T1'):
                was = tl['media'][mid]['path']
                tl['media'][mid]['path'] = was.replace('aaaaaaaa', 'bbbbbbbb')
                self.assertNotEqual(seen(), first, mid)
                tl['media'][mid]['path'] = was


class PutRightAfterTheLastRound(unittest.TestCase):
    """EK-030: a good score ends the rounds with a "must" one critic saw. Put right, it no longer stands there as "not sure"."""
    def test_it_leaves_his_list_and_the_storyboard_says_what_changed(self):
        with tempfile.TemporaryDirectory() as d, mock.patch('builtins.print'):
            p = Path(d) / 'critic' / 'fixes.json'
            p.parent.mkdir()
            doc = {'round': 1, 'final': False, 'fix': [], 'pending': [], 'score': {'total': 9.7, 'areas': {}}, 'for_you': [
                {'id': 'X1', 'what': 'the line breaks off', 't': 57.0, 'how_bad': 'must'}, {'id': 'X4', 'what': 'a little early', 't': 244.0}]}
            p.write_text(json.dumps(doc), encoding='utf-8')
            with self.assertRaises(SystemExit):                  # (while the rounds go on, a critic looks: --again)
                cr.fixed(d, 'X1', 'the line plays to its end')
            p.write_text(json.dumps({**doc, 'final': True}), encoding='utf-8')
            cr.fixed(d, 'X1', 'the line plays to its end')
            self.assertEqual(cr.owner_list(d), [(57.0, "changed after the critic's last look: the line plays to its end"), (244.0, 'a little early')])
            now = json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(([f['id'] for f in now['for_you']], now['score']['total']), (['X4'], 9.7))
            with self.assertRaises(SystemExit):
                cr.fixed(d, 'X1', 'again')

    def test_a_cut_after_the_last_look_moves_the_times(self):
        """Found on 27 Dec 2026: the final message named places by the times of the longer cut before."""
        cut = lambda *pieces: {'duration': sum(b - a for a, b in pieces), 'tracks': {'V1': [      # noqa: E731
            {'rec_range': [a, b], 'rec_in': sum(y - x for x, y in pieces[:k])} for k, (a, b) in enumerate(pieces)]}}
        with tempfile.TemporaryDirectory() as d:
            before = cut((0.0, 100.0), (120.0, 200.0))
            at = lambda t, **more: {'what': f'at {t:g}', 't': t, 'rec': cr._recorded_at(before, t), **more}     # noqa: E731
            self.assertEqual([at(t)['rec'] for t in (40.0, 110.0)], [40.0, 130.0])
            doc = {'final': True, 'for_you': [at(40.0), at(110.0), at(70.0), {'what': 'an old one', 't': 5.0}], 'after': [at(72.0, changed='the talk is cut')]}
            (Path(d) / 'critic').mkdir()
            (Path(d) / 'critic' / 'fixes.json').write_text(json.dumps(doc), encoding='utf-8')
            for tl, want in ((before, [(5.0, 'an old one'), (40.0, 'at 40'), (70.0, 'at 70'), (72.0, cr.CHANGED + 'the talk is cut'), (110.0, 'at 110')]),
                             (cut((0.0, 60.0), (120.0, 200.0)), [(5.0, 'an old one'), (40.0, 'at 40'), (60.0, cr.CHANGED + 'the talk is cut'), (70.0, 'at 110')])):
                (Path(d) / 'timeline.json').write_text(json.dumps(tl), encoding='utf-8')
                self.assertEqual(cr.owner_list(d), want)


class TheMerge(unittest.TestCase):
    @mock.patch.object(cr, 'rounds_cfg', return_value=(9.5, 3))
    def test_his_own_pictures_and_the_ones_nobody_found_are_never_scored(self, _cfg):
        """2.1.0 (the owner: "I tried my best, I find this ... exclude this out of your rating"): a problem with a
        picture from his own files (mine/), or at a place he looked for and found nothing, goes on his list, free."""
        with tempfile.TemporaryDirectory() as d:
            pdir, tl = made_up_edit(d)
            tl['media']['c2']['asset'] = 'yours:p/P6.mp4'                    # the black clip is his own file
            (pdir / 'timeline.json').write_text(json.dumps(tl))
            with mock.patch('editkaro.assets.index', return_value={'assets': {}}), \
                    mock.patch.object(cr, '_face_box', face_in_the_middle), \
                    mock.patch.object(cr, 'EXPLAIN_MIN_S', 2.0), mock.patch('builtins.print'):
                cr.make(pdir)
            (pdir / 'plan.json').write_text(json.dumps({'items': [{'id': 'P7', 'none_found': True}]}))
            r1 = pdir / 'critic' / 'r1'
            facts = json.loads((r1 / 'facts.json').read_text(encoding='utf-8'))['facts']
            (r1 / 'review.json').write_text(json.dumps({'seen': 'fine', 'problems': [],
                                                        'facts': [{'id': f['id'], 'agree': True} for f in facts]}))
            with mock.patch('builtins.print'):
                self.assertEqual(cr.merge(pdir), 0)
            fx = json.loads((pdir / 'critic' / 'fixes.json').read_text(encoding='utf-8'))
            his = [f for f in fx['for_you'] if f.get('note') == cr.YOURS_NOTE]
            self.assertEqual(sorted(f['kind'] for f in his), ['black_or_empty', 'card_left'])
            self.assertFalse([f for f in fx['fix'] + fx['pending'] if {'P6', 'P7'} & set(f.get('ids') or [])])
            self.assertEqual(cr.score(his, 60.0)['total'], 10.0)                  # they cost nothing

    @mock.patch.object(cr, 'rounds_cfg', return_value=(10.0, 1))     # 1.4.0's way (2.0.0: "min_score": 10,
    def test_check_must_needs_backing_second_look_skip_and_round_2(self, _cfg):   # "max_fix_rounds": 1)
        with tempfile.TemporaryDirectory() as d:
            pdir, tl = made_up_edit(d)
            with mock.patch('editkaro.assets.index', return_value={'assets': {}}), \
                    mock.patch.object(cr, '_face_box', face_in_the_middle), \
                    mock.patch.object(cr, 'EXPLAIN_MIN_S', 2.0), mock.patch('builtins.print'):
                cr.make(pdir)
            r1 = pdir / 'critic' / 'r1'
            tiles = json.loads((r1 / 'tiles.json').read_text(encoding='utf-8'))['tiles']
            facts = json.loads((r1 / 'facts.json').read_text(encoding='utf-8'))['facts']
            at = {round(t['t']): t['n'] for t in tiles}
            punch = next(f for f in facts if f['kind'] == 'face_on_punchline')['id']
            title = next(f for f in facts if f['kind'] == 'title_without_clip')['id']
            near = lambda s: min(tiles, key=lambda t: abs(t['t'] - s))['n']        # noqa: E731
            bad = {'problems': [{'tile': 9999, 'kind': 'ugly', 'what': ''},
                                {'tile': near(15), 'kind': 'mood_mismatch', 'what': 'x', 'fix': ''},
                                {'tile': near(25), 'kind': 'other', 'what': 'the cadence drags', 'fix': ''}],
                   'facts': [{'id': 'F99', 'agree': True}, {'id': punch, 'agree': False}]}
            (r1 / 'review.json').write_text(json.dumps(bad))
            with mock.patch('builtins.print') as out:
                self.assertGreater(cr.merge(pdir), 0)
            said = ' | '.join(' '.join(map(str, c.args)) for c in out.call_args_list)
            for want in ("kind 'ugly' is not one of", 'picture #9999 was not in its sheets', 'say what is wrong',
                         'suggest a fix', 'say "cadence" in plain words', 'fact F99 was not in its input',
                         f'fact {punch}: say why it is fine'):
                self.assertIn(want, said)
            good = {'seen': 'fun, but a few slips',
                    'problems': [{'tile': near(40), 'kind': 'wrong_subject', 'what': 'he names Ram; Ravan is on screen',
                                  'fix': 'another candidate for P5', 'sure': True},
                                 {'tile': near(50.3), 'kind': 'black_or_empty', 'what': 'black', 'fix': 'drop P6'},
                                 {'tile': near(25), 'kind': 'random_zoom', 'what': 'a zoom on nothing', 'fix': 'drop it'},
                                 {'tile': near(15), 'kind': 'mood_mismatch', 'what': 'grim under a joke', 'fix': 'a funny clip'}],
                    'facts': [{'id': punch, 'agree': False, 'why': 'the clip is the joke'}, {'id': title, 'agree': True}],
                    'good': ['#3: the hearts fit']}
            (r1 / 'review.json').write_text(json.dumps(good))
            with mock.patch('builtins.print'):
                self.assertEqual(cr.merge(pdir), 0)
            fx = json.loads((pdir / 'critic' / 'fixes.json').read_text(encoding='utf-8'))
            self.assertFalse(fx['final'])
            self.assertEqual([p['kind'] for p in fx['pending']], ['wrong_subject'])      # a must nobody backs: wait
            blk = next(f for f in fx['fix'] if f['kind'] == 'black_or_empty')
            self.assertEqual(blk['by'], ['code', 'critic'])                              # one problem, both saw it
            self.assertIn('mood_mismatch', [f['kind'] for f in fx['fix']])               # a should: fixed
            mine = {f['kind']: f for f in fx['for_you']}
            self.assertIn('random_zoom', mine)                                           # taste: his to decide
            self.assertIn('the clip is the joke', mine['face_on_punchline']['note'])     # the critic: fine here

            with mock.patch('editkaro.assets.index', return_value={'assets': {}}), mock.patch('builtins.print'):
                self.assertEqual(cr.second_look(pdir), 3)                                # the picture and its neighbours
            text = (r1 / 'second-input.txt').read_text(encoding='utf-8')
            self.assertIn('A SECOND LOOK', text)
            self.assertNotIn('Ravan', text)                                              # not told what was seen
            (r1 / 'second.json').write_text(json.dumps({'problems': [
                {'tile': near(40), 'kind': 'logo_or_other_film', 'what': 'Ravan, not Ram: another film', 'fix': 'swap'}]}))
            with mock.patch('builtins.print'):
                self.assertEqual(cr.merge(pdir), 0)
            fx = json.loads((pdir / 'critic' / 'fixes.json').read_text(encoding='utf-8'))
            ws = next(f for f in fx['fix'] if f['kind'] == 'wrong_subject')
            self.assertEqual(ws['by'], ['critic', 'second'])                             # two critics agree
            self.assertEqual(fx['pending'], [])

            mood = next(f for f in fx['fix'] if f['kind'] == 'mood_mismatch')
            with mock.patch('builtins.print'):
                cr.skip(pdir, mood['id'], 'the owner asked for that clip')
            fx = json.loads((pdir / 'critic' / 'fixes.json').read_text(encoding='utf-8'))
            self.assertIn('not changed: the owner asked for that clip',
                          next(f for f in fx['for_you'] if f['kind'] == 'mood_mismatch')['note'])

            tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            tl['tracks']['V2'] = [x for x in tl['tracks']['V2'] if x['plan'] != 'P6']    # the black clip dropped
            (pdir / 'timeline.json').write_text(json.dumps(tl))
            with mock.patch('editkaro.assets.index', return_value={'assets': {}}), \
                    mock.patch.object(cr, '_face_box', face_in_the_middle), \
                    mock.patch.object(cr, 'EXPLAIN_MIN_S', 2.0), mock.patch('builtins.print'):
                cr.make(pdir, rnd=2)
            r2 = pdir / 'critic' / 'r2'
            text = (r2 / 'critic-input.txt').read_text(encoding='utf-8')
            self.assertIn('CHANGED:', text)
            shown = json.loads((r2 / 'packets.json').read_text(encoding='utf-8'))['review.json']['tiles']
            self.assertLess(len(shown), len(tiles) // 2)                                 # only around what changed
            (r2 / 'review.json').write_text(json.dumps({'problems': [], 'facts': [], 'seen': 'better'}))
            with mock.patch('builtins.print'):
                self.assertEqual(cr.merge(pdir), 0)
            fx = json.loads((pdir / 'critic' / 'fixes.json').read_text(encoding='utf-8'))
            self.assertTrue(fx['final'])
            self.assertEqual(fx['fix'], [])
            self.assertIn('black_or_empty', [f['kind'] for f in fx['done']])             # fixed and gone
            notes = {f['kind']: f.get('note') for f in fx['for_you']}
            self.assertEqual(notes['wrong_subject'], 'not fixed')                       # P5 untouched: his to see
            listed = cr.owner_list(pdir)
            self.assertTrue(any('he names Ram' in x for _, x in listed))

            from editkaro import storyboard as sb
            bs = [{'n': 1, 't': 0.0, 'end': 30.0, 'what': ['x'], 'ids': [], 'words': 'w', 'line': 'L1'},
                  {'n': 2, 't': 30.0, 'end': 60.0, 'what': ['y'], 'ids': [], 'words': 'w', 'line': 'L7'}]
            self.assertIn(2, [n for n, t, x in sb.critic_list(pdir, bs) if 'he names Ram' in x])
            (pdir / 'storyboard').mkdir()
            sb.write_page(pdir, tl, bs, pdir / 'storyboard')
            self.assertIn("I'm not sure about these", (pdir / 'storyboard' / 'storyboard.html').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
