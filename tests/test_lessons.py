"""1.1.0: three lessons from the owner's first Windows video (each asked for by him): short flashes of B-roll, a new
search keeps the other items' judge answers, and a lone "to" left by a removed take goes with it."""
import json
import tempfile
import unittest
from pathlib import Path

from editkaro import broll
from editkaro import timeline as tl


def w(text, s, e):
    return {'w': text, 's': s, 'e': e, 'p': 0.9}


class ShortFlashes(unittest.TestCase):
    def test_the_shortest_length(self):
        self.assertEqual(broll.shortest(5.0, 2.0), 1.0)          # a long shot: 1 s at least, as before
        self.assertEqual(broll.shortest(0.6, 2.0), 0.6)          # a 0.6 s trailer shot: all of it
        self.assertEqual(broll.shortest(0.3, 2.0), 0.4)          # never under the flash
        self.assertEqual(broll.shortest(3.0, 0.5), 0.5)          # a planned quick burst
        self.assertEqual(broll.shortest(0.6, 2.0, flash=0), 1.0)  # switched off: as before 1.1.0

    def test_a_short_shot_is_placed_whole(self):
        wanted = [{'id': 'P1', 'priority': 1, 't0': 10.0, 't1': 12.5, 'min': 0.6, 'max': 3.0, 'cand_len': 0.6,
                   'least': broll.shortest(0.6, 1.5)}]
        placed, missed = broll.lay_out(wanted, [], [], [], 100.0)
        self.assertEqual(missed, [])
        self.assertAlmostEqual(placed[0][2] - placed[0][1], 0.6, places=3)
        old = [{**wanted[0], 'min': 1.0, 'least': 1.0}]
        placed, missed = broll.lay_out(old, [], [], [], 100.0)
        self.assertEqual(placed, [])
        self.assertIn('shorter than 1 s', missed[0][1])


class KeptJudgeAnswers(unittest.TestCase):
    def test_only_the_items_searched_again_lose_their_answers(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'broll').mkdir()
            (pdir / 'broll' / 'judge-01.json').write_text(json.dumps({
                'picks': [{'item': 'P1', 'pick': 'C2', 'sure': True}, {'item': 'P2', 'pick': 'C1', 'sure': True}],
                'quick_check': {'ok': ['P3'], 'reject': [{'item': 'P4', 'why': 'wrong film'}]}}), encoding='utf-8')
            kept = broll.kept_answers(pdir, {'P1', 'P3', 'P4'})          # P2 was searched again
            self.assertEqual([p['item'] for p in kept['picks']], ['P1'])
            self.assertEqual(kept['quick_check']['ok'], ['P3'])
            self.assertEqual([r['item'] for r in kept['quick_check']['reject']], ['P4'])

    def test_a_later_answer_about_an_item_is_the_one_kept(self):
        # 2.1.0: a look again (judge-look-NN) answered P1 and P3 after judge-01; searching P2 again must keep those
        # later answers, not the first ones, and picks.json must read them so
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'broll').mkdir()
            (pdir / 'broll' / 'judge-01.json').write_text(json.dumps({
                'picks': [{'item': 'P1', 'pick': None, 'why': 'nothing right'}, {'item': 'P2', 'pick': 'C1'}],
                'quick_check': {'ok': ['P3']}}), encoding='utf-8')
            (pdir / 'broll' / 'judge-look-01.json').write_text(json.dumps({
                'picks': [{'item': 'P1', 'pick': 'C5', 'in': 1.0, 'out': 4.0, 'sure': True}],
                'quick_check': {'reject': [{'item': 'P3', 'why': 'wrong film'}]}}), encoding='utf-8')
            kept = broll.kept_answers(pdir, {'P1', 'P3'})
            self.assertEqual([(p['item'], p['pick']) for p in kept['picks']], [('P1', 'C5')])
            self.assertEqual(kept['quick_check']['ok'], [])
            self.assertEqual([r['item'] for r in kept['quick_check']['reject']], ['P3'])
            for f in (pdir / 'broll').glob('judge-*.json'):
                f.unlink()
            (pdir / 'broll' / 'judge-00-kept.json').write_text(json.dumps({   # an older kept file: both answers
                'picks': [{'item': 'P1', 'pick': None}, {'item': 'P1', 'pick': 'C5', 'sure': True}]}), encoding='utf-8')
            picks = broll.merge_picks(pdir)
            self.assertEqual([(p['item'], p['pick']) for p in picks['picks']], [('P1', 'C5')])

    def test_a_new_search_deletes_only_its_own_judge_files(self):
        """EK-020: `broll --again` deleted a notes file next to the judges' files (judge-notes.txt), because it took
        every judge-*. Its own are judge-NN, judge-look-NN and judge-00-kept."""
        from unittest import mock
        from editkaro import assets
        with tempfile.TemporaryDirectory() as d:
            pdir, lib = Path(d) / 'ram-setu', Path(d) / 'lib'
            b = pdir / 'broll'
            b.mkdir(parents=True)
            lib.mkdir()
            for name in ('judge-notes.txt', 'judge-01.txt', 'judge-12.txt', 'judge-look-01.txt'):
                (b / name).write_text('Ravan: never the crying scene', encoding='utf-8')
            for name, item in (('judge-01.json', 'P1'), ('judge-look-01.json', 'P2')):
                (b / name).write_text(json.dumps({'picks': [{'item': item, 'pick': 'C1'}]}), encoding='utf-8')
            (b / 'judge-ideas.json').write_text(json.dumps({'more': ['Hanuman flying']}), encoding='utf-8')
            with mock.patch.object(assets, 'library', lambda: lib), mock.patch('sys.stdout'):
                broll.sheets(pdir, {'items': []}, {'P1': {'status': 'none', 'candidates': []},
                                                   'P2': {'status': 'none', 'candidates': []}}, searched=['P2'])
            self.assertEqual(sorted(p.name for p in b.glob('judge-*')),
                             ['judge-00-kept.json', 'judge-ideas.json', 'judge-notes.txt'])
            self.assertEqual([p['item'] for p in broll.merge_picks(pdir)['picks']], ['P1'])


class LoneWord(unittest.TestCase):
    # "jung jeeti." | removed take "Ek main" | "To," (no length, as the speech model gave it) | 2.8 s | "Ek main"
    words = [w('jung', 566.5, 566.7), w('jeeti.', 566.7, 567.1), w('Ek', 567.45, 567.7), w('main', 567.7, 567.8),
             w('To,', 569.61, 569.61), w('Ek', 572.41, 572.75), w('main', 572.75, 572.83)]
    take = [567.4, 569.3]

    def test_the_lone_to_goes_with_the_take(self):
        gone = tl.removed_mask(self.words, [self.take])
        self.assertEqual(tl.lone_words(self.words, gone), [[569.61, 569.61, 'To,']])
        gone = tl.removed_mask(self.words, [self.take, [569.59, 569.63]])
        self.assertTrue(gone[4])                                        # a word with no length counts when inside
        r = tl.removal_regions(self.words, [{'range': self.take}, {'range': [569.59, 569.63]}], 600.0, 0.25, 0.15)
        merged = tl.merge_cuts([[a, b, 'removal'] for a, b, _ in r])
        self.assertEqual(len(merged), 1)                                # one cut: take, "To," and the pause
        self.assertAlmostEqual(merged[0][1], 572.41 - 0.15, places=3)

    def test_not_in_a_kept_pause_or_before_a_short_one(self):
        gone = tl.removed_mask(self.words, [self.take])
        self.assertEqual(tl.lone_words(self.words, gone, hold=[(570.0, 571.0)]), [])
        near = self.words[:4] + [w('To,', 569.61, 569.61), w('Ek', 570.2, 570.5)]
        self.assertEqual(tl.lone_words(near, tl.removed_mask(near, [self.take])), [])

    def test_a_real_word_is_left_alone(self):
        words = self.words[:4] + [w('Ravan', 569.4, 569.9), w('Ek', 572.41, 572.75)]
        self.assertEqual(tl.lone_words(words, tl.removed_mask(words, [self.take])), [])


class PolishWithoutAPreview(unittest.TestCase):
    """1.1.0: qa failed a polished edit for having no preview.mp4, though since 0.11.0 a video is saved only when the
    owner asks (Resolve first)."""
    def test_no_preview_is_fine_unless_always_saved(self):
        from unittest import mock
        from editkaro import handoff, qa
        timeline = {'polish': {'sig': 'x'}, 'tracks': {}, 'media': {}, 'fps': '60/1'}
        with tempfile.TemporaryDirectory() as d:
            for always, failed in ((False, False), (True, True)):
                fail, look, ok = [], [], []
                with mock.patch.object(handoff, 'save_always', return_value=always):
                    qa.polish_checks(Path(d), timeline, fail, look, ok)
                self.assertEqual(any('preview.mp4' in f for f in fail), failed)
                if not always:
                    self.assertTrue(any('no preview saved' in o for o in ok))


if __name__ == '__main__':
    unittest.main()
