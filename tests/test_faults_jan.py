"""The small faults of 1 Jan 2027, a class each. Made-up things only (a Ramayan stream), pictures and sounds drawn by code; no model, no internet, no card.

    python run.py test
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import captions, cut, fun, funplace, gameviews, opening, teaser, teaserwords  # noqa: E402
from editkaro.common import for_new, load_json, save_json  # noqa: E402
from tests import test_fun, test_teaser  # noqa: E402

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


class FaceOnItsWay(Rules):
    """A stop freezes the first moment of a large face halfway."""
    GLIDE = {'id': 'F01', 'move': 'glide', 'a': 20.0, 'b': 22.5, 't': 20.3}

    def said(self, t, view=None, **more):
        return funplace.on_the_way([{'id': 'U1', 'stop': True, 't': t, **more}], [view or self.GLIDE], lambda x: x)

    def test_only_while_it_moves(self):
        got = self.said(20.3)
        self.assertEqual(len(got), 1)
        for part in ('U1', '0:20.3', 'F01', 'Better when it is over: 0:22.5 ("after" 2.2 more)', 'just before 0:20.0'):
            self.assertIn(part, got[0])
        for t in (19.9, 20.0, 20.09, 20.7, 22.4, 23.0):                             # (before it, with its first picture, when he is there, at its end, after it)
            self.assertEqual(self.said(t), [], t)
        self.assertEqual(self.said(20.3, stop=False), [])                           # (words over the running picture stop nothing)

    def test_each_movement_has_its_own_time(self):
        self.assertEqual(self.said(20.3, {**self.GLIDE, 'move': 'jump'}), [])
        self.assertEqual(len(self.said(21.4, {**self.GLIDE, 'move': 'creep', 't': 21.5})), 1)
        self.assertEqual(funplace.arrives(self.GLIDE, {'glide_s': 0.6}), 0.6)       # (his gaming card)
        self.assertIn('Better when it is over, or', funplace.on_the_way([{'id': 'U1', 'stop': True, 't': 20.3}], [self.GLIDE], lambda x: None)[0])

    def test_polish_check_says_it(self):
        with mock.patch.object(gameviews, 'chosen', lambda *a: [{**self.GLIDE, 'a': 13.6, 'b': 16.0}]), \
                mock.patch.object(gameviews, 'look_of', lambda *a: {}):
            tl = cut_of((0.0, 40.0), gaming={'webcam': {'x': 0, 'y': 0, 'w': 10, 'h': 10}})
            jobs = [{'id': 'U1', 'stop': True, 't': 14.0}]
            self.assertEqual(len(funplace.notes(self.dir, {}, tl, jobs, fun.place_of(self.dir, tl, self.WORDS))), 1)
            self.assertEqual(funplace.notes(self.dir, {}, {**tl, 'gaming': {'webcam': None}}, jobs, None), [])       # (no webcam, no face)
            with mock.patch.object(funplace, 'notes', lambda *a: ['halfway']):
                self.assertIn('halfway', self.check({'id': 'U1', 'kind': 'freeze', 'anchor': {'line': 'L1', 'say': 'today'}, 'after': 0.3})[2])


def heard(text, start=0.0, each=0.3, gap=0.05):
    return [(w['s'], w['e'], w['w']) for w in said(text, start, each, gap)]


class PagesOfTheOpening(unittest.TestCase):
    """The words over a stream's opening: whole sentences, each when it is said."""

    def pages(self, text, h, most=34):
        return teaserwords.pages(teaserwords.timed(text, h, 0.0, 6.0), most)

    def test_a_page_ends_with_the_sentence_and_waits_for_its_first_word(self):
        h = heard('Tin sau teer nahin hai bhai mere paas.', 0.0) + heard('Are baap', 3.6) + heard('gareeb.', 5.2)
        got = self.pages('300 teer nahi hai mere paas. Arre baap... gareeb!', h)
        self.assertEqual([t for *_, t in got], ['300 teer nahi hai mere paas.', 'Arre baap...', 'gareeb!'])      # (a second of silence before it: nobody reads it early)
        self.assertEqual([a for a, *_ in got], [0.0, 3.6, 5.2])
        near = self.pages('300 teer nahi hai mere paas. Arre baap... gareeb!', heard('Tin sau teer nahin hai bhai mere paas.', 0.0) + heard('Are baap gareeb.', 3.6))
        self.assertEqual([t for *_, t in near][1:], ['Arre baap... gareeb!'])

    def test_each_word_finds_its_own_second(self):
        h = heard('Kuchh mehnat karke naam bana kar aana tha.', 1.0)
        got = teaserwords.timed('Mehnat karke naam banake aana tha', h)
        self.assertEqual([round(a, 2) for a, *_ in got], [1.35, 1.7, 2.05, 2.4, 3.1, 3.45])                          # ("kuchh" and "kar" are only heard)
        mid = teaserwords.timed('Ravan ka dus-sar mukut', heard('raavan ka sir vaala mukut', 0.0))
        self.assertTrue(0.7 <= mid[2][0] < 1.05, mid)                                                                 # (heard otherwise: between its neighbours)
        self.assertEqual([round(a, 1) for a, *_ in teaserwords.timed('aaa bbb', [], 2.0, 4.0)], [2.0, 3.0])           # (nothing heard: over the whole part)

    def test_a_long_sentence_breaks_evenly_and_leaves_no_short_word_alone(self):
        for text in ('Hanuman ji ne poora ka poora pahad hi utha liya hai', 'Isne bola hai: raja ki tarah yeh samundar paar karega', 'Woh sabse bada wala dhanush kisne toda hai bhai'):
            got = [t for *_, t in self.pages(text, heard(text))]
            self.assertEqual(' '.join(got), text)
            self.assertEqual(len(got), 2, got)
            self.assertTrue(all(len(t) <= 34 and len(t.split()) > 1 for t in got), got)
        self.assertEqual(self.pages('Isne bola hai: raja ki tarah yeh samundar paar karega', heard('Isne bola hai raja ki tarah yeh samundar paar karega'))[0][2], 'Isne bola hai: raja ki tarah')
        self.assertEqual([t for *_, t in self.pages('dhanushbaanpratyanchatarkashkavachmukut', [])], ['dhanushbaanpratyanchatarkashkavachmukut'])      # (one word longer than a page)

    def test_a_page_too_short_to_read_goes_with_the_next(self):
        self.assertEqual([t for *_, t in self.pages('Arre! Kaun hai?', heard('Arre! Kaun hai?'))], ['Arre! Kaun hai?'])
        self.assertEqual([t for *_, t in self.pages('Arre! Kaun hai?', heard('Arre!', 0.0) + heard('Kaun hai?', 1.5))], ['Arre!', 'Kaun hai?'])


class TheOpeningsWords(test_teaser.HisWordsOverIt):
    """The same, through `word_lines`: only in a video begun from 1 January on."""
    for name in [n for n in dir(test_teaser.HisWordsOverIt) if n.startswith('test_')]:
        locals()[name] = None
    del name

    def rows(self, t, made=None, **own):
        self.save(**({'created': made} if made else {}), **own)
        with mock.patch('editkaro.gamescan.fresh', lambda d, name: self.scan if name == 'scan.json' else None):
            return [(r['part'], round(r['a'], 2), r['text']) for r in teaser.word_lines(self.d, t)]

    def test_old_and_new(self):
        t = self.timeline('Mera pul? Gir gaya, yaar!', False, False)
        self.assertEqual(self.rows(t, '2026-12-30'), [(0, 1.0, 'Mera pul? Gir gaya, yaar!')])
        self.assertEqual(self.rows(t, '2027-01-02'), [(0, 1.0, 'Mera pul?'), (0, 1.8, 'Gir gaya, yaar!')])
        self.assertEqual(self.rows(t, '2027-01-02', teaser_pages=False), [(0, 1.0, 'Mera pul? Gir gaya, yaar!')])

    def test_the_last_small_words_of_a_long_line_stay_with_it(self):
        self.words[-4:] = [{**w, 's': 20.5 + 0.3 * k, 'e': 20.7 + 0.3 * k, 'part': 0, 'p': 0.1 if k == 1 else 0.95} for k, w in enumerate({'w': x} for x in 'arre dekho hanuman pahad le aaya hai bhai'.split())]
        t = self.timeline(False, False, None)
        old = [x for _, _, x in self.rows(t, '2026-12-30')]
        new = [x for _, _, x in self.rows(t, '2027-01-02')]
        self.assertFalse(' '.join(old).endswith('bhai'), old)
        self.assertEqual(' '.join(new), 'arre dekho hanuman pahad le aaya hai bhai')


class TheOpening(test_teaser.HisWordsOverIt):
    """Where its words stand, its subtitles, its pictures."""
    for name in [n for n in dir(test_teaser.HisWordsOverIt) if n.startswith('test_')]:
        locals()[name] = None
    del name

    def test_the_words_go_where_he_wants_them(self):
        from PIL import Image
        middle = {}
        for at in (None, 'top', 'bottom'):
            t = self.timeline('Pul gir gaya!', False, False)
            if at:
                t['cold_open']['parts'][0]['words_at'] = at
            box = Image.open(self.laid(t)[0]['png']).getchannel('A').getbbox()
            middle[at] = (box[1] + box[3]) / 2 / 180
        self.assertLess(middle['top'], 0.35)
        self.assertGreater(middle['bottom'], 0.7)
        self.assertGreater(middle[None], 0.7)
        op = {'kind': 'cold_open', 'parts': [{'from': 'L2', 'to': 'L2', 'range': [4.0, 6.0], 'words_at': 'sky'}]}
        self.assertTrue(any('"words_at"' in e and 'top' in e for e in cut.removals_of({'opening': op}, {'groups': []}, 60.0)[1]))

    def test_its_subtitles_hold_only_what_is_heard_there(self):
        words = said('Yeh kaun hai? Hanuman ne pahad utha liya, dekho.', 1.0)          # (from 1.0, a word every 0.35 s: "Hanuman" at 2.05, "liya," ends at 3.75)
        t = cut_of((0.0, 10.0), cold_open={'f0': 50, 'f1': 94, 't0': 2.0, 't1': 3.76, 'len_f': 44})
        cs = captions.cues(t, words, table={})
        got = captions.with_cold_open(cs, t, words, {})
        front, rest = got[:-len(cs)], got[-len(cs):]
        self.assertEqual(' '.join(x for *_, x in front), 'Hanuman ne pahad utha liya,')
        self.assertAlmostEqual(front[0][0], 0.05, places=2)
        self.assertEqual([x for *_, x in rest], [x for *_, x in cs])                    # (the video itself: as it was)
        whole = {**t, 'cold_open': {**t['cold_open'], 't0': 0.9, 't1': 5.0}}
        self.assertEqual([x for *_, x in captions.with_cold_open(cs, whole, words, {})[:len(cs)]], [x for *_, x in cs])
        self.assertIn('dekho', captions.with_cold_open(cs, t)[0][2])                    # (without the words of the recording nobody can tell: as before)

    def test_one_single_picture_is_half_a_second(self):
        got = opening.one_picture({'parts': [{'part': 1, 'see': 'a bridge', 'happens': True, 'stay': True, 'out': [[0.0, 0.0], [2, 2, 'fog'], [3.0, 4.0]]}]})
        self.assertEqual(got['parts'][0]['out'], [[0.0, 0.5], [2, 2.5, 'fog'], [3.0, 4.0]])
        self.assertEqual(opening.check_look(got, 1), [])
        self.assertTrue(opening.check_look(opening.one_picture({'parts': [{'part': 1, 'see': 'x', 'happens': True, 'stay': True, 'out': [[2.0, 1.0]]}]}), 1))
        self.assertIsNone(opening.one_picture(None))
        self.assertEqual(opening.one_picture({'parts': 'x'}), {'parts': 'x'})

    def test_a_clip_over_that_second_is_what_it_shows(self):
        red = self.d / 'replay.mp4'
        ff('-f', 'lavfi', '-i', 'color=red:s=320x180:r=25:d=2', '-pix_fmt', 'yuv420p', red)
        blue = self.d / 'stream.mp4'
        ff('-f', 'lavfi', '-i', 'color=blue:s=320x180:r=25:d=8', '-pix_fmt', 'yuv420p', blue)
        t = cut_of((0.0, 3.0), (4.0, 8.0), media={'game.mp4': {'path': str(blue), 'height': 180}, 'P1': {'path': str(red), 'kind': 'owner_file'}}, markers=[], zooms=[])
        t['tracks']['V2'] = [{'media': 'P1', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 100, 'len_f': 50, 'layout': 'full'}]      # (4.0 to 6.0 of the video = 5.0 to 7.0 of the recording)
        save_json(self.d / 'timeline.json', t)
        project = {'sources': [{'path': str(blue), 'duration': 8.0, 'offset': 0.0}]}
        got = [tuple(int(v) for v in p[60, 100]) for p in opening.frames_of(self.d, project, [2.0, 6.0, 7.5], 200)]
        self.assertEqual(['blue' if b > 200 else 'red' if r > 200 else '?' for b, g, r in got], ['blue', 'red', 'blue'])
        t['tracks']['V2'][0]['hook'] = False                                            # (it stays out of the opening)
        self.assertIsNone(opening.laid_over(self.d, t, 6.0))


if __name__ == '__main__':
    unittest.main()
