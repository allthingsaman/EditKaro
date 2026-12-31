"""The small faults of 1 Jan 2027, a class each. Made-up things only (a Ramayan stream), pictures and sounds drawn by code; no model, no internet, no card.

    python run.py test
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import fun  # noqa: E402
from editkaro.common import for_new, load_json, save_json  # noqa: E402
from tests import test_fun  # noqa: E402

H, W, ff = test_fun.H, test_fun.W, test_fun.ff


class Rules(test_fun.TheRules):
    """The harness of test_fun (its own tests ran already)."""
    for name in [n for n in dir(test_fun.TheRules) if n.startswith('test_')]:
        locals()[name] = None
    del name


def said(text, start, each=0.3, gap=0.05):
    """The words of a text, one after the other from `start` (seconds of the recording)."""
    out, t = [], start
    for w in text.split():
        out.append({'w': w, 's': round(t, 3), 'e': round(t + each, 3)})
        t += each + gap
    return out


def cut_of(*pieces, fps=25, **more):
    """A timeline whose V1 plays these stretches of one recording, (from, to) in its seconds."""
    v1, at = [], 0
    for a, b in pieces:
        n = round((b - a) * fps)
        v1.append({'media': 'game.mp4', 'src_in': a, 'src_out': a + n / fps, 'rec_f': at, 'len_f': n, 'rec_in': at / fps, 'rec_out': (at + n) / fps, 'rec_range': [a, a + n / fps]})
        at += n
    return {'fps': f'{fps}/1', 'width': W, 'height': H, 'frames': at, 'duration': at / fps, 'gaming': {'webcam': None}, 'tracks': {'V1': v1, 'V2': []}, **more}


class OnlyNewVideos(unittest.TestCase):
    """A finished video that is built again stays as he saw it."""

    def test_the_day_it_was_begun_the_setting_and_its_own_word(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            for made, own, cfg, want in (('2026-12-31T23:59:00', None, 'new', False), ('2027-01-01T00:01:00', None, 'new', True), (None, None, 'new', False), ('2026-12-01T10:00:00', None, True, True),
                                         ('2027-02-01T10:00:00', None, False, False), ('2026-12-01T10:00:00', True, False, True), ('2027-02-01T10:00:00', False, True, False)):
                save_json(Path(tmp) / 'project.json', {k: v for k, v in (('created', made), ('stop_at_joins', own)) if v is not None})
                self.assertIs(for_new(tmp, 'stop_at_joins', {'stop_at_joins': cfg}), want, (made, own, cfg))
        self.assertFalse(for_new(None, 'stop_at_joins', {}))


class AtTheJoin(Rules):
    """A stop right after a finished sentence may lie exactly where the cut has a join, however little was cut out there."""
    WORDS = said('Hanuman ne pahad utha liya.', 10.0) + said('Aur phir woh lanka gaya', 13.1)          # (11.7 s: the sentence is over; 13.1: he talks on)

    def joined(self, words, *pieces):
        return fun.cut_ends(cut_of(*pieces), words)

    def test_which_joins_are_the_end_of_a_sentence(self):
        self.assertEqual(self.joined(self.WORDS, (10.0, 11.8), (13.0, 15.0)), [1.8])
        self.assertEqual(self.joined(self.WORDS, (10.0, 11.8), (11.8, 15.0)), [])                       # (nothing was cut out: no join)
        middle = said('Hanuman ne pahad', 10.0) + said('utha liya.', 11.3)
        self.assertEqual(self.joined(middle, (10.0, 11.04), (11.2, 13.0)), [])                          # (in the middle of a sentence)
        pause = said('Hanuman ne pahad', 10.0) + said('utha liya.', 12.0)
        self.assertEqual(self.joined(pause, (10.0, 11.04), (11.8, 13.0)), [1.04])                       # (he paused for a second there)

    def stop(self, own=None, made='2027-01-02', after=0.0):
        save_json(self.dir / 'project.json', {'created': made, **({} if own is None else {'stop_at_joins': own})})
        tl = cut_of((10.0, 11.8), (13.08, 20.0))
        item = {'id': 'U1', 'kind': 'freeze', 'anchor': {'line': 'L1'}, 'after': after}
        with mock.patch.object(fun, 'on', lambda *a: True), mock.patch.object(fun, 'events', lambda *a: {}):
            return fun.resolve(self.dir, {'fun': [item]}, tl, lambda a: {'words': [4, 4], 't': 1.4, 't_word_end': 1.7, 't_end': 1.7}, self.WORDS)

    def test_the_stop_lies_on_it(self):
        jobs, problems, _ = self.stop(after=0.5)
        self.assertEqual((problems, jobs[0]['t']), ([], 1.8))                                           # (asked for at 1.9, in the first word of the next piece)

    def test_an_older_video_and_the_way_back_wait_as_before(self):
        for kw in ({'made': '2026-12-30'}, {'own': False}):
            jobs, problems, _ = self.stop(after=0.5, **kw)
            self.assertNotEqual([j['t'] for j in jobs], [1.8], kw)
        self.assertEqual(self.stop(after=0.5, own=True, made='2026-12-30')[0][0]['t'], 1.8)

    def test_a_quiet_place_stays_where_it_was(self):
        self.assertEqual(fun.stop_at(7.12, 7.12, [(2.0, 7.12), (8.0, 9.0)], [], [7.3]), 7.12)           # (nobody talks there: no need for the join)
        self.assertEqual(fun.stop_at(7.12, 7.0, [(2.0, 9.0)], [], [7.2, 9.0]), 7.2)
        self.assertIsNone(fun.stop_at(7.12, 7.0, [(2.0, 9.0)], [], [6.5]))                              # (a join before the moment itself is none)


if __name__ == '__main__':
    unittest.main()
