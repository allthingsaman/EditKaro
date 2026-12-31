"""2.0.0, the score and the 9.5 rule (the owner's rule, 13 Dec 2026: an edit scores itself and is fixed until it reaches
9.5). The score out of 10 per area from what is still open, a must left capping it at 9.0, the rounds (fixed until the
score is reached, at most "max_fix_rounds" more looks at what changed, then the honest score), --again, --stop, a skip,
the storyboard's line, and the facts code measures for the cut, the sound and the pace."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import critic as cr  # noqa: E402


def item(kind, by=('code',), sure=True, note=None, t=10.0, sigs=('s1',)):
    x = {'kind': kind, 'how_bad': cr.KINDS[kind][0], 'by': list(by), 'sure': sure, 't': t, 't1': t, 'at': '0:10',
         'beat': 1, 'tiles': [1], 'sigs': list(sigs), 'ids': [], 'what': kind, 'fix': 'change it'}
    if note:
        x['note'] = note
    return x


class TheScore(unittest.TestCase):
    def test_nothing_open_is_10(self):
        sc = cr.score([], 300)
        self.assertEqual(sc['total'], 10.0)
        self.assertEqual(set(sc['areas'].values()), {10.0})
        self.assertEqual(sc['must_left'], 0)

    def test_every_kind_has_one_area(self):
        self.assertEqual(sorted(cr.AREA_OF), sorted(cr.KINDS))
        self.assertEqual(len(cr.AREAS), 6)

    def test_a_must_left_caps_it_at_9(self):
        sc = cr.score([item('wrong_subject')], 300)                    # code measured it: it stands
        self.assertEqual(sc['areas']['broll'], 7.0)
        self.assertEqual(sc['must_left'], 1)
        self.assertEqual(sc['total'], 9.0)                             # 9.5 on average, but a must is left
        two = cr.score([item('wrong_subject', by=('critic', 'second'))], 300)
        self.assertEqual(two['must_left'], 1)                          # two critics saw it: it stands too

    def test_a_must_only_one_critic_saw_costs_half_a_should(self):
        sc = cr.score([item('wrong_subject', by=('critic',))], 300)
        self.assertEqual(sc['areas']['broll'], 9.5)
        self.assertEqual(sc['must_left'], 0)
        self.assertEqual(sc['total'], 9.9)

    def test_shoulds_unsure_taste_and_his_choices(self):
        self.assertEqual(cr.score([item('repeat')], 300)['areas']['broll'], 9.0)
        self.assertEqual(cr.score([item('repeat', sure=False)], 300)['areas']['broll'], 9.5)
        self.assertEqual(cr.score([item('random_zoom', by=('critic',))], 300)['total'], 10.0)   # taste: nothing
        free = [item('text_over_face', note='not changed: the owner asked for that text'),
                item('face_on_punchline', note='the critic thinks it is fine here: the clip is the joke')]
        sc = cr.score(free, 300)
        self.assertEqual((sc['total'], sc['must_left']), (10.0, 0))   # on his list, costing nothing

    def test_the_areas(self):
        sc = cr.score([item('cut_in_word'), item('too_many_sounds'), item('nothing_new'), item('slow_start', by=('critic',)),
                       item('clip_too_short'), item('retake_left', by=('critic',))], 300)
        self.assertEqual(sc['areas'], {'cut': 6.0, 'sound': 9.0, 'broll': 10.0, 'picture': 9.0, 'story': 9.0,
                                       'rules': 9.0})

    def test_a_long_video_counts_per_10_minutes(self):
        self.assertEqual(cr.score([item('repeat')], 1200)['areas']['broll'], 9.5)    # 20 minutes: half
        self.assertEqual(cr.score([item('repeat')], 400)['areas']['broll'], 9.0)     # under 10: as it is

    def test_rounded_down_and_its_line(self):
        three = [item('repeat'), item('face_gone'), item('nothing_new')]
        self.assertEqual(cr.score(three, 300)['total'], 9.5)            # three small ones: just 9.5
        self.assertEqual(cr.score(three + [item('mood_mismatch')], 300)['total'], 9.3)   # 9.33: down, not up
        line = cr.score_line(cr.score([item('wrong_subject')], 300))
        self.assertEqual(line, '9.0 / 10 (the cut 10, the sound 10, B-roll 7, the picture and graphics 10, the story '
                               'and the opening 10, his rules 10); a must left keeps it at most 9.0')
        self.assertIn('your rules 10', cr.score_line(cr.score([], 300), rules='your rules'))


class TheSettings(unittest.TestCase):
    def test_settings_and_one_videos_own(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch('editkaro.common.settings', return_value={'min_score': 9.0, 'max_fix_rounds': 2}):
            self.assertEqual(cr.rounds_cfg(), (9.0, 2))
            (Path(d) / 'project.json').write_text(json.dumps({'max_fix_rounds': 1}))   # "one round of fixes this time"
            self.assertEqual(cr.rounds_cfg(d), (9.0, 1))
        with mock.patch('editkaro.common.settings', return_value={'min_score': 'high', 'max_fix_rounds': -2}):
            self.assertEqual(cr.rounds_cfg(), (9.5, 0))                 # nonsense: the default, never below 0


class Settle(unittest.TestCase):
    def doc(self, fix=(), pending=(), mine=()):
        return {'fix': list(fix), 'pending': list(pending), 'for_you': list(mine)}

    def test_reached_stops_and_the_rest_goes_to_him(self):
        d = cr.settle(self.doc(fix=[item('repeat')]), 300, 1, False, 9.5)
        self.assertTrue(d['final'])                                     # 9.8: no more rounds
        self.assertEqual(d['fix'], [])
        self.assertEqual(d['for_you'][0]['note'], 'left: the edit already scores 9.8')
        self.assertEqual(d['scores'], [{'round': 1, 'total': 9.8}])

    def test_under_the_bar_or_a_must_keeps_fixing(self):
        d = cr.settle(self.doc(fix=[item('text_over_face')]), 300, 1, False, 9.5)
        self.assertFalse(d['final'])                                    # a must: 9.0 at most
        self.assertEqual(d['score']['total'], 9.0)
        many = [item('repeat'), item('face_gone'), item('nothing_new'), item('mood_mismatch')]
        self.assertFalse(cr.settle(self.doc(fix=many), 300, 2, False, 9.5)['final'])   # 9.3

    def test_a_second_look_waits_first(self):
        d = cr.settle(self.doc(pending=[item('wrong_subject', by=('critic',))]), 300, 1, False, 9.5)
        self.assertFalse(d['final'])

    def test_the_last_round_stops_with_the_honest_score(self):
        d = cr.settle(self.doc(fix=[item('text_over_face', note='not changed yet'), item('repeat'),
                                    item('mood_mismatch', note='still there after the fix')]), 300, 4, True, 9.5)
        self.assertTrue(d['final'])
        self.assertEqual(d['score']['total'], 9.0)
        self.assertEqual([f['note'] for f in d['for_you']], ['not fixed', 'found in the last round',
                                                             'still there after the fix'])

    def test_a_min_score_of_10_and_the_history(self):
        d = {'scores': [{'round': 1, 'total': 8.1}, {'round': 2, 'total': 9.0}], **self.doc(fix=[item('repeat')])}
        cr.settle(d, 300, 2, False, 10.0)
        self.assertFalse(d['final'])                                    # 1.4.0's way: fixed whatever the score
        self.assertEqual(d['scores'], [{'round': 1, 'total': 8.1}, {'round': 2, 'total': 9.8}])   # round 2 again


def tiles(sigs):
    return [{'n': k, 't': (k - 1) * 20.0, 'beat': k, 'sig': s, 'ids': [f'P{k}']} for k, s in enumerate(sigs, 1)]


def a_round(pdir, rnd, ts, review, facts=(), shown=None):
    """A critic round as `make` leaves it (its pictures, facts and packet), with the critic's review written."""
    d = pdir / 'critic' / f'r{rnd}'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'tiles.json').write_text(json.dumps({'round': rnd, 'tiles': ts}))
    (d / 'facts.json').write_text(json.dumps({'facts': list(facts)}))
    (d / 'packets.json').write_text(json.dumps({'review.json': {'tiles': shown or [t['n'] for t in ts],
                                                                'facts': [f['id'] for f in facts]}}))
    (d / 'review.json').write_text(json.dumps(review))
    fixes = pdir / 'critic' / 'fixes.json'
    if rnd > 1:
        (d / 'before.json').write_text(fixes.read_text(encoding='utf-8'))


def fact(fid, kind, t0, t1):
    return {'id': fid, 'kind': kind, 'how_bad': cr.KINDS[kind][0], 't0': t0, 't1': t1, 'what': kind, 'fix': 'x', 'ids': []}


class Rounds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pdir = Path(self.tmp.name) / 'p'
        self.pdir.mkdir()
        (self.pdir / 'timeline.json').write_text(json.dumps({'duration': 120.0, 'built': 'x'}))
        (self.pdir / 'project.json').write_text(json.dumps({'name': 'p'}))
        self.cfg = mock.patch.object(cr, 'rounds_cfg', return_value=(9.5, 3))
        self.cfg.start()
        self.quiet = mock.patch('builtins.print')
        self.quiet.start()

    def tearDown(self):
        self.quiet.stop()
        self.cfg.stop()
        self.tmp.cleanup()

    def fixes(self):
        return json.loads((self.pdir / 'critic' / 'fixes.json').read_text(encoding='utf-8'))

    def round_1(self):
        a_round(self.pdir, 1, tiles(['a1', 'a2', 'a3', 'a4', 'a5', 'a6']),
                {'problems': [{'tile': 4, 'kind': 'mood_mismatch', 'what': 'grim under a joke', 'fix': 'a funny clip'},
                              {'tile': 5, 'kind': 'repeat', 'what': 'the same shot again', 'fix': 'another', 'sure': False},
                              {'tile': 6, 'kind': 'random_zoom', 'what': 'a zoom on nothing', 'fix': ''}],
                 'facts': [{'id': 'F1', 'agree': True}, {'id': 'F2', 'agree': True}]},
                [fact('F1', 'cut_in_word', 20.0, 20.0), fact('F2', 'nothing_new', 40.0, 90.0)])
        self.assertEqual(cr.merge(self.pdir), 0)
        return self.fixes()

    def test_fixed_until_it_reaches_the_bar(self):
        fx = self.round_1()
        self.assertFalse(fx['final'])
        self.assertEqual(fx['score']['total'], 9.0)                     # a cut inside a word is left
        self.assertEqual(fx['score']['areas']['cut'], 7.0)
        self.assertEqual(sorted(f['kind'] for f in fx['fix']), ['cut_in_word', 'mood_mismatch', 'nothing_new', 'repeat'])
        self.assertEqual([f['kind'] for f in fx['for_you']], ['random_zoom'])
        # round 2: the cut and the clip at #4 fixed (their pictures changed); the repeat at #5 not touched
        a_round(self.pdir, 2, tiles(['a1', 'b2', 'a3', 'b4', 'a5', 'a6']),
                {'problems': [], 'facts': [{'id': 'F1', 'agree': True}]},
                [fact('F1', 'nothing_new', 40.0, 90.0)], shown=[1, 2, 3, 4, 5])
        self.assertEqual(cr.merge(self.pdir), 0)
        fx = self.fixes()
        self.assertEqual(sorted(f['kind'] for f in fx['done']), ['cut_in_word', 'mood_mismatch'])
        self.assertTrue(fx['final'])                                    # 9.7: reached
        self.assertEqual(fx['score']['total'], 9.7)
        self.assertEqual([h['total'] for h in fx['scores']], [9.0, 9.7])
        notes = {f['kind']: f.get('note') for f in fx['for_you']}
        self.assertEqual(notes['repeat'], 'not changed yet; left: the edit already scores 9.7')
        self.assertEqual(notes['nothing_new'], 'still there after the fix; left: the edit already scores 9.7')
        self.assertEqual(sum(1 for f in fx['for_you'] if f['kind'] == 'nothing_new'), 1)   # once, not twice
        self.assertEqual(cr.owner_score(self.pdir)['under'], False)
        from editkaro import storyboard as sb
        self.assertTrue(sb.critic_score(self.pdir).startswith('9.7 / 10 (the cut 10'))
        self.assertIsNone(cr.score_warning(self.pdir))

    def test_the_last_round_stops_under_the_bar(self):
        self.cfg.stop()
        self.cfg = mock.patch.object(cr, 'rounds_cfg', return_value=(9.5, 1))
        self.cfg.start()
        self.round_1()
        a_round(self.pdir, 2, tiles(['a1', 'a2', 'a3', 'b4', 'a5', 'a6']),       # only the clip at #4 changed
                {'problems': [{'tile': 4, 'kind': 'wrong_subject', 'what': 'Ravan, not Ram', 'fix': 'another clip'}],
                 'facts': []}, shown=[3, 4, 5])
        self.assertEqual(cr.merge(self.pdir), 0)
        fx = self.fixes()
        self.assertTrue(fx['final'])                                    # round 2 of at most 2
        self.assertEqual(fx['pending'], [])                             # no second look in the last round
        notes = {f['kind']: f.get('note') for f in fx['for_you']}
        self.assertEqual(notes['cut_in_word'], 'not fixed')
        self.assertEqual(notes['wrong_subject'], 'one critic saw it in the last round, not checked twice')
        self.assertEqual(fx['score']['total'], 9.0)                     # the cut inside a word is still there
        self.assertTrue(cr.owner_score(self.pdir)['under'])
        from editkaro import storyboard as sb
        self.assertIn('under 9.5 after 1 round of fixes', sb.critic_score(self.pdir))
        self.assertIn('9.0 / 10, under 9.5', cr.score_warning(self.pdir))

    def test_a_must_seen_again_needs_no_new_second_look(self):
        a_round(self.pdir, 1, tiles(['a1', 'a2', 'a3']),
                {'problems': [{'tile': 2, 'kind': 'wrong_subject', 'what': 'Ravan, not Ram', 'fix': 'another clip'}],
                 'facts': []})
        cr.merge(self.pdir)
        (self.pdir / 'critic' / 'r1' / 'second.json').write_text(json.dumps({'problems': [
            {'tile': 2, 'kind': 'wrong_subject', 'what': 'not Ram', 'fix': 'swap'}]}))
        (self.pdir / 'critic' / 'r1' / 'second-packet.json').write_text(json.dumps({'tiles': [1, 2, 3], 'facts': []}))
        cr.merge(self.pdir)
        self.assertEqual(self.fixes()['fix'][0]['by'], ['critic', 'second'])
        a_round(self.pdir, 2, tiles(['a1', 'b2', 'a3']),                # another clip, still the wrong one
                {'problems': [{'tile': 2, 'kind': 'wrong_subject', 'what': 'Lakshman, not Ram', 'fix': 'another'}],
                 'facts': []})
        cr.merge(self.pdir)
        fx = self.fixes()
        self.assertEqual(fx['pending'], [])
        self.assertEqual(fx['fix'][0]['note'], 'still there after the fix')
        self.assertIn('second', fx['fix'][0]['by'])
        self.assertFalse(fx['final'])                                   # round 2 of at most 4, a must left

    def test_in_the_last_round_a_must_two_critics_saw_still_stands(self):
        self.cfg.stop()
        self.cfg = mock.patch.object(cr, 'rounds_cfg', return_value=(9.5, 1))
        self.cfg.start()
        a_round(self.pdir, 1, tiles(['a1', 'a2', 'a3']),
                {'problems': [{'tile': 2, 'kind': 'wrong_subject', 'what': 'Ravan, not Ram', 'fix': 'another clip'}],
                 'facts': []})
        cr.merge(self.pdir)
        (self.pdir / 'critic' / 'r1' / 'second.json').write_text(json.dumps({'problems': [
            {'tile': 2, 'kind': 'wrong_subject', 'what': 'not Ram', 'fix': 'swap'}]}))
        (self.pdir / 'critic' / 'r1' / 'second-packet.json').write_text(json.dumps({'tiles': [1, 2, 3], 'facts': []}))
        cr.merge(self.pdir)
        a_round(self.pdir, 2, tiles(['a1', 'b2', 'a3']),                # the last round: still the wrong one
                {'problems': [{'tile': 2, 'kind': 'wrong_subject', 'what': 'Lakshman, not Ram', 'fix': 'another'}],
                 'facts': []})
        cr.merge(self.pdir)
        fx = self.fixes()
        self.assertTrue(fx['final'])
        ws = fx['for_you'][0]
        self.assertEqual((ws['note'], ws['by']), ('still there after the fix', ['critic', 'second']))
        self.assertEqual(fx['score']['total'], 9.0)                     # it stands: no cheaper for being seen again

    def test_a_skip_can_reach_the_bar(self):
        a_round(self.pdir, 1, tiles(['a1', 'a2']), {'problems': [], 'facts': [{'id': 'F1', 'agree': True}]},
                [fact('F1', 'text_over_face', 20.0, 20.0)])
        cr.merge(self.pdir)
        self.assertFalse(self.fixes()['final'])
        cr.skip(self.pdir, 'X1', 'the owner asked for that text there')
        fx = self.fixes()
        self.assertTrue(fx['final'])
        self.assertEqual(fx['score']['total'], 10.0)

    def run_main(self, *args):
        with mock.patch.object(sys, 'argv', ['critic', str(self.pdir), *args]):
            cr.main()

    def test_again_counts_the_rounds_and_stop(self):
        self.round_1()
        with mock.patch.object(cr, 'make') as made:
            self.run_main('--again')
        self.assertEqual(made.call_args.kwargs, {'rnd': 2})                # the next round
        fx = self.fixes()
        fx['round'] = 4                                                 # the last look has been
        (self.pdir / 'critic' / 'fixes.json').write_text(json.dumps(fx))
        with mock.patch.object(cr, 'make') as made:
            self.run_main('--again')
        made.assert_not_called()
        fx = self.fixes()
        self.assertTrue(fx['final'])
        self.assertIn('max_fix_rounds', fx['stopped'])
        fx.update(final=False, round=2)
        (self.pdir / 'critic' / 'fixes.json').write_text(json.dumps(fx))
        self.run_main('--stop')
        fx = self.fixes()
        self.assertTrue(fx['final'])
        self.assertEqual(fx['stopped'], 'stopped before the last round')      # (1 Jan 2027: it never says he said something)
        fx.update(final=False, round=2)
        (self.pdir / 'critic' / 'fixes.json').write_text(json.dumps(fx))
        self.run_main('--stop', '--why', 'he said: enough, show me')
        self.assertEqual(self.fixes()['stopped'], 'he said: enough, show me')
        self.assertEqual(fx['fix'], [])


class TheNewFacts(unittest.TestCase):
    def test_a_busy_minute_music_too_loud_and_nothing_new(self):
        from tests.test_critic import face_in_the_middle, made_up_edit
        with tempfile.TemporaryDirectory() as d:
            pdir, tl = made_up_edit(d)
            sfx = lambda k, t: {'media': 'c1', 'src_in': 0, 'src_out': 0.5, 'rec_f': int(t * 25), 'len_f': 12,   # noqa: E731
                                'id': k}
            tl['tracks']['A3'] = [sfx(f'S0{k}', 2.0 + 4 * k) for k in range(5)] + \
                [sfx('G01-s1', 30.0), sfx('G01-s2', 30.5), sfx('S09', 33.0)]          # a button's two clicks: one
            tl['tracks']['A2'] = [{'media': 'c1', 'src_in': 0, 'src_out': 60, 'rec_f': 0, 'len_f': 1500,
                                   'kind': 'music_bed', 'duck_db': 3.2}]
            (pdir / 'timeline.json').write_text(json.dumps(tl))
            with mock.patch('editkaro.assets.index', return_value={'assets': {}}), \
                    mock.patch.object(cr, '_face_box', face_in_the_middle), \
                    mock.patch('editkaro.common.settings', return_value={'still_note_s': 4}), \
                    mock.patch('builtins.print'):
                timeline = json.loads((pdir / 'timeline.json').read_text())
                tiles_ = cr.make_tiles(pdir, timeline)
                facts = cr.measure(pdir, timeline, tiles_, quiet=True)
        by = {}
        for f in facts:
            by.setdefault(f['kind'], []).append(f)
        busy = by['too_many_sounds'][0]
        self.assertIn('7 sounds in one minute', busy['what'])
        self.assertIn('G01', busy['ids'])
        self.assertNotIn('G01-s2', busy['ids'])
        self.assertIn('only 3.2 dB lower', by['music_too_loud'][0]['what'])
        self.assertTrue(by['nothing_new'])                              # 4 s in this test: the gaps between changes
        self.assertNotIn('cut_in_word', by)


if __name__ == '__main__':
    unittest.main()
