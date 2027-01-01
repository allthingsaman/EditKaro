"""The small faults of 1 Jan 2027, a class each. Made-up things only (a Ramayan stream), pictures and sounds drawn by code; no model, no internet, no card.

    python run.py test
"""
import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import assets, broll, captions, critic, cut, fun, funbright, funcalm, funplace, funquiet, funwho, gameviews, opening, saidagain, scenestart, streamclip, teaser, teaserwords  # noqa: E402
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


class ASceneThatBeginsTooLate(unittest.TestCase):
    """The hit that made him ask lies before the scene, in a stretch nobody chose."""

    def sig(self, *hits, n=2400, height=0.6):
        g = np.full(n, 0.05)
        for t in hits:
            g[int(t * 4):int(t * 4) + 3] = height
        return {'game': g}

    ROWS = [{'n': 6, 'a': 100.0, 'b': 160.0, 'kind': 'funny'}, {'n': 7, 'a': 200.0, 'b': 230.0, 'kind': 'fail'}]
    ASKED = said('Kya ho raha hai?', 200.1) + said('Ravan ka rath', 220.0)

    def test_a_hard_hit_before_it_and_a_question(self):
        got = scenestart.find(self.sig(192.0), self.ASKED, self.ROWS)
        self.assertEqual([(x['n'], x['from'], x['ask']) for x in got], [(7, 188.0, 'Kya ho raha')])
        self.assertAlmostEqual(got[0]['peak'], 192.0, delta=0.3)
        line = scenestart.line(got[0], 'starts/S7.jpg')
        for part in ('S7 begins 8 s after', '3:12 of the stream', '"Kya ho raha"', 'starts/S7.jpg', '"stream"'):
            self.assertIn(part, line)

    def test_one_of_the_two_alone_is_no_reason(self):
        self.assertEqual(scenestart.find(self.sig(192.0), said('Chalo lanka chalte hain', 200.1), self.ROWS), [])        # (nobody asks)
        self.assertEqual(scenestart.find(self.sig(), self.ASKED, self.ROWS), [])                                        # (nothing hard happened)
        self.assertEqual(scenestart.find(self.sig(180.0), self.ASKED, self.ROWS), [])                                   # (too long before)
        self.assertEqual(scenestart.find(self.sig(199.0), self.ASKED, self.ROWS), [])                                   # (at its very start: the scene shows it)
        self.assertEqual(scenestart.find(self.sig(192.0), said('Yeh dekho', 200.1) + said('kya hua?', 203.0), self.ROWS), [])      # (he asks later: about what the scene shows)

    def test_a_fail_that_is_on_the_screen_at_once(self):
        rows = [{**self.ROWS[1], 'show': [[201.0, 206.0, 'the cart lies upside down']]}]
        self.assertEqual([x['ask'] for x in scenestart.find(self.sig(192.0), [], rows)], [''])
        self.assertIn('on the screen from its first moment', scenestart.line(scenestart.find(self.sig(192.0), [], rows)[0]))
        self.assertEqual(scenestart.find(self.sig(192.0), [], [{**rows[0], 'show': [[212.0, 216.0, 'the cart falls']]}]), [])     # (it happens inside the scene)
        self.assertEqual(scenestart.find(self.sig(192.0), [], [{**rows[0], 'kind': 'funny'}]), [])

    def test_what_plays_already_hides_nothing(self):
        before = {'n': 6, 'a': 150.0, 'b': 199.5, 'kind': 'funny'}
        self.assertEqual(scenestart.find(self.sig(192.0), self.ASKED, [before, self.ROWS[1]]), [])
        self.assertEqual([x['from'] for x in scenestart.find(self.sig(196.5), self.ASKED, [{**before, 'b': 195.0}, self.ROWS[1]])], [195.0])

    def test_how_the_question_may_be_written(self):
        for text, want in (('Kya hua yaar', True), ('Are kyaa ho gaya', True), ('Kaise gir gaya', True), ('What just happened', True), ('Yah kya hai', False), ('Ka hua hai poora', False), ('Kya baat hai', False),
                           ('Kya hum lanka', False)):
            self.assertEqual(bool(scenestart.asked(said(text, 5.0), 5.0)), want, text)

    def test_it_is_said_until_it_is_answered(self):
        import tempfile
        x = {'n': 7, 'a': 200.0, 'from': 188.0, 'peak': 192.0, 'ask': 'kya hua', 'at': 60.0, 'pics': None}
        project = {'stream': {'from': 'lanka', 'begins_after': [x]}}
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.assertEqual(len(scenestart.lines(d, project)), 1)
            self.assertIn('"starts_ok": [7]', scenestart.lines(d, project)[0])
            save_json(d / 'plan.json', {'items': [{'id': 'P1', 'stream': ['3:30', '3:33']}, 'x']})
            self.assertEqual(len(scenestart.lines(d, project)), 1)                      # (another moment)
            save_json(d / 'plan.json', {'items': [{'id': 'P1', 'stream': ['3:11', '3:14.5']}]})
            self.assertEqual(scenestart.lines(d, project), [])
            (d / 'plan.json').unlink()
            save_json(d / 'cut.json', {'starts_ok': [7]})
            self.assertEqual(scenestart.lines(d, project), [])
        self.assertEqual(scenestart.lines(d, {'stream': {}}), [])
        self.assertEqual(scenestart.of_list(d, {'rows': []}), [])                       # (nothing was measured: nothing is said, nothing is measured for it)


class AnotherMoment(unittest.TestCase):
    """plan.json "stream": the game of other seconds, his webcam of these."""
    CAM = {'x': 200, 'y': 100, 'w': 100, 'h': 60, 'shape': 'rect'}

    @classmethod
    def setUpClass(cls):
        """The stream: 20 s, picture k of the game is as bright as k // 2, the webcam's as bright as 250 - k // 2 (25 a second)."""
        import subprocess
        import tempfile
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.f = cls.d / 'raw.mkv'
        pics = np.zeros((500, 180, 320, 3), np.uint8)
        for k in range(500):
            pics[k] = k // 2
            pics[k, 100:160, 200:300] = 250 - k // 2
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '320x180', '-r', '25', '-i', '-', '-c:v', 'libx264', '-qp', '0', '-pix_fmt', 'yuv444p', str(cls.f)],
                       input=pics.tobytes(), check=True)
        save_json(cls.d / 'lanka' / 'project.json', {'duration': 20.0, 'sources': [{'path': str(cls.f), 'duration': 20.0, 'offset': 0.0}]})

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.p = self.d / self._testMethodName
        (self.p / 'transcript').mkdir(parents=True)
        self.words = said('Chalo aage.', 0.2) + said('Kya ho raha hai yahan pe bhai', 3.1)
        # the video plays 8.0-10.0, 13.0-14.6 and 15.0-20.0 of the stream (its recording: 0-2, 3-4.6 and 5-10)
        t = cut_of((0.0, 2.0), (3.0, 4.6), (5.0, 10.0), markers=[], zooms=[], sample_rate=48000, removed=[])
        t['media'] = {'game.mp4': {'path': str(self.f), 'kind': 'source', 'fps': '25/1', 'duration': 20.0}}
        for it, a in zip(t['tracks']['V1'], (8.0, 13.0, 15.0)):
            it.update(src_in=a, src_out=a + it['len_f'] / 25)
        t.update(width=320, height=180, gaming={'webcam': self.CAM})
        self.t = t
        save_json(self.p / 'timeline.json', t)
        save_json(self.p / 'project.json', {'width': 320, 'height': 180, 'fps': '25/1', 'duration': 10.0, 'genre': 'gaming', 'gaming': True, 'stream': {'from': 'lanka', 'scenes': []},
                                            'sources': [{'path': str(self.f), 'in': 8.0, 'duration': 2.5, 'offset': 0.0}, {'path': str(self.f), 'in': 12.5, 'duration': 7.5, 'offset': 2.5}]})
        save_json(self.p / 'transcript' / 'words.json', self.words)
        save_json(self.p / 'transcript' / 'sentences.json', [{'n': 1, 'i0': 0, 'i1': 1, 's': 0.2, 'e': 0.9, 'text': 'Chalo aage.'},
                                                            {'n': 2, 'i0': 2, 'i1': 8, 's': 3.1, 'e': 5.5, 'text': 'Kya ho raha hai yahan pe bhai'}])

    def plan(self, **more):
        save_json(self.p / 'plan.json', {'items': [{'id': 'P1', 'anchor': {'line': 'L2', 'say': 'Kya ho raha hai'}, 'stream': ['0:04', 6.0], 'what': 'the cart hits a rock', **more}]})
        return broll.check_plan(self.p, quiet=True)

    def test_an_entry_in_short_is_enough(self):
        plan, problems = self.plan()
        it = plan['items'][0]
        self.assertEqual(problems, [])
        self.assertEqual((it['type'], it['layout'], it['dur'], it['dur_range']), ('broll', 'full', 2.0, [1.5, 2.0]))
        self.assertEqual(it['at'], 2.0)                                                 # (with the piece its words begin with, not 0.1 s later)
        self.assertNotIn('need', it)                                                    # (nothing to look for on the internet)
        self.assertEqual(self.plan(lag=0.5)[0]['items'][0]['at'], 2.6)

    def test_what_is_wrong_is_said_in_words(self):
        for more, want in (({'stream': [5, 4]}, 'not [5, 4]'), ({'stream': 'x'}, 'is [from, to]'), ({'stream': [4, 4.2]}, '0.2 s'), ({'stream': [19, 24]}, 'past the end'), ({'what': ''}, '"what" is missing'),
                           ({'dur': 4.0}, 'longer than the 2.0 s'), ({'type': 'keep_face'}, 'not keep_face')):
            problems = self.plan(**more)[1]
            self.assertTrue(any(want in p for p in problems), (more, problems))

    def test_the_clip_shows_that_moment_and_his_face_of_now(self):
        self.plan()
        with mock.patch.object(assets, 'library', lambda: self.p / 'library'):
            broll.place(self.p, quiet=True)
        t = load_json(self.p / 'timeline.json')
        it = t['tracks']['V2'][0]
        self.assertEqual((it['rec_f'], it['len_f'], it['moment']), (50, 50, [4.0, 6.0]))
        f = Path(t['media'][it['media']]['path'])
        self.assertEqual(f.parent, self.p / 'broll' / 'moments')
        got = list(gameviews._frames(f, 0.0, 5.0, 25, 320, 180))
        self.assertEqual(len(got), 50)
        for k, (_, p) in enumerate(got):
            self.assertAlmostEqual(int(p[40, 60, 1]), (100 + k) // 2, delta=3, msg=f'the game at {k}')
            stream = 325 + k if k < 40 else 375 + k - 40                                # (13.0 of the stream, and 15.0 after the cut)
            self.assertAlmostEqual(int(p[130, 250, 1]), 250 - stream // 2, delta=3, msg=f'his webcam at {k}')
        self.assertNotIn('Audio', self.kinds(f))
        was = f.stat().st_mtime_ns
        self.assertEqual(streamclip.make(self.p, t, 'P1', [4.0, 6.0], 50, 50).stat().st_mtime_ns, was)      # (kept)
        new = streamclip.make(self.p, t, 'P1', [4.0, 6.0], 50, 30)
        self.assertEqual({x.stem for x in f.parent.iterdir()}, {new.stem})
        self.assertFalse(f.exists())                                                    # (the one of the older cut went)

    def kinds(self, f):
        import subprocess
        return subprocess.run(['ffmpeg', '-hide_banner', '-i', str(f)], capture_output=True, text=True).stderr

    def test_a_round_webcam_and_none(self):
        x, y, m = streamclip.shape({'x': 201, 'y': 51, 'w': 80, 'h': 80, 'shape': 'circle'}, 320, 180)
        self.assertEqual((x % 2, y % 2, m.shape[0] % 2, m.shape[1] % 2), (0, 0, 0, 0))
        self.assertEqual((int(m[91 - y, 241 - x]), int(m[52 - y, 202 - x])), (255, 0))   # (its middle is his, the corner of its box the game's)
        t = {**self.t, 'gaming': {'webcam': None}}
        f = streamclip.make(self.p, t, 'P2', [4.0, 5.0], 50, 25)
        p = list(gameviews._frames(f, 0.0, 1.0, 25, 320, 180))[0][1]
        self.assertAlmostEqual(int(p[130, 250, 1]), 250 - 50, delta=3)                  # (no webcam known: the picture of that moment as it is)

    def test_a_stream_whose_project_is_gone(self):
        save_json(self.p / 'project.json', {**load_json(self.p / 'project.json'), 'stream': {'from': 'gone'}})
        self.assertEqual(streamclip.sources(self.p)[0]['offset'], 0.0)
        doc = load_json(self.p / 'project.json')
        doc['sources'][1]['path'] = 'other.mkv'
        save_json(self.p / 'project.json', doc)
        self.assertEqual(streamclip.sources(self.p), [])
        self.assertTrue(any('not known any more' in x for x in self.plan()[1]))
        save_json(self.p / 'project.json', {k: v for k, v in doc.items() if k != 'stream'})
        self.assertEqual(len(streamclip.sources(self.p)), 2)                            # (a gaming video that is no stream: its own seconds)


class SaidAgainAndAgain(unittest.TestCase):
    """Live talk that turns one thing over and over: named, never cut."""
    HILL = [('Is ban mein hum kuchh bhi paka sakte hain.', 10.0), ('Phal bahut meethe hain.', 14.0), ('Yahan hum kuchh bhi paka sakte hain bhai.', 17.0), ('Mujhe laga kuchh bhi paka sakte hain.', 22.0)]

    def words(self, rows):
        out, lines = [], []
        for n, (text, t) in enumerate(rows, 1):
            w = said(text, t, each=0.25)
            lines.append({'n': n, 'i0': len(out), 'i1': len(out) + len(w) - 1, 's': t, 'e': w[-1]['e'], 'text': text})
            out += w
        return out, lines

    def find(self, rows, scene=lambda i: 0):
        w, lines = self.words(rows)
        return [(g['what'], g['n'], [saidagain.line_no(lines, i) for i in g['at']]) for g in saidagain.find(w, {i: (x['s'], x['e']) for i, x in enumerate(w)}, scene)]

    def test_a_sentence_three_times(self):
        self.assertEqual(self.find(self.HILL), [('kuchh bhi paka sakte', 3, ['L1', 'L3', 'L4'])])
        self.assertEqual(self.find(self.HILL[:3]), [])                                  # (twice is how people talk)
        self.assertEqual(self.find(self.HILL[:3] + [('Mujhe laga kuchh bhi paka sakte hain.', 60.0)]), [])
        self.assertEqual(self.find(self.HILL, lambda i: i // 12), [])                   # (another scene is another moment)
        quick = [('Yeh dhanush mat uthao!', 5.0), ('Dhanush mat uthao!', 6.5), ('Dhanush mat uthao bhai!', 7.7)]
        self.assertEqual(self.find(quick), [])                                          # (a shout of three seconds costs nobody anything)

    NAME = [('Yeh vibhishan hai.', 1.0), ('Vibhishan nahin, Kumbhakarna.', 4.0), ('Vibhishan kaun hai?', 7.0), ('Bada vibhishan.', 10.0), ('Chalo aage lanka.', 13.0)]

    def test_one_word_turned_over_and_over(self):
        self.assertEqual(self.find(self.NAME), [])                                      # (four times)
        rows = self.NAME[:3] + [('Bada vibhishan, accha vibhishan.', 10.0)]
        self.assertEqual([(w, n) for w, n, _ in self.find(rows)], [('vibhishan', 5)])
        self.assertEqual(self.find(rows + [(f'Vibhishan number {k}.', 60.0 + 20 * k) for k in range(3)]), [])      # (the video is about it)
        rows = [('Setu bandhan dekho.', 1.0), ('Kaisa bandhen hai?', 4.0), ('Bandhan nahin bandhen.', 7.0), ('Pakka bandhan.', 10.0)]
        self.assertEqual([(w, n) for w, n, _ in self.find(rows)], [('bandhan', 5)])       # (heard one letter off: one word)

    def test_an_offer_in_takes_and_in_cut_until_it_is_answered(self):
        w, lines = self.words(self.HILL)
        project = {'stream': {'from': 'ban', 'scenes': [{'n': 1, 'range': [0.0, 40.0]}]}}
        got = saidagain.for_takes(project, w, lines)
        self.assertEqual(len(got), 3)
        self.assertIn('"kuchh bhi paka sakte" 3 times in 14 s, 0:10.0-0:24.1 (L1, L3, L4)', got[-1])
        self.assertTrue(all(x.startswith('#') for x in got))
        self.assertEqual(saidagain.for_takes({}, w, lines), [])                         # (only a stream's video)
        self.assertEqual(saidagain.for_takes({'stream': {**project['stream'], 'middles': [[16.0, 20.0, 'fruit']]}}, w, lines), [])
        whole = cut_of((8.0, 30.0))
        self.assertIn('"again_ok": ["L1"]', saidagain.for_cut('.', project, whole, w, lines, {})[0])
        self.assertEqual(saidagain.for_cut('.', project, whole, w, lines, {'again_ok': ['L3']}), [])
        self.assertEqual(saidagain.for_cut('.', project, cut_of((8.0, 13.5), (21.0, 30.0)), w, lines, {}), [])      # (one saying went: twice is fine)


class OutOfTheBlack(Rules):
    """A clip that comes up out of black begins with its first bright picture; no word of it is lost."""

    def clip(self, name, talks_from, dark='black', at=0.4):
        """Dark for `at` seconds, then a white picture with a red corner that moves; a tone from `talks_from` on."""
        f = self.dir / f'{name}.mp4'
        ff('-f', 'lavfi', '-i', f'color={dark}:s=320x180:r=25:d={at}', '-f', 'lavfi', '-i', f'color=white:s=320x180:r=25:d={3 - at}', '-f', 'lavfi', '-i', f'sine=f=440:d={3 - talks_from}',
           '-filter_complex', f'[0:v][1:v]concat=n=2:v=1[v];[2:a]adelay={int(talks_from * 1000)}:all=1[a]', '-map', '[v]', '-map', '[a]', '-pix_fmt', 'yuv420p', f)
        return f

    def test_what_is_measured(self):
        self.assertAlmostEqual(fun.measure(self.clip('late', 0.8))['bright_s'], 0.4, delta=0.05)
        self.assertEqual(fun.measure(self.clip('grey', 0.1, 'gray'))['bright_s'], 0.0)              # (not dark: how the clip is made)
        up = lambda n: [min(230, 230 * k / n) for k in range(90)]                                   # noqa: E731
        self.assertAlmostEqual(funbright.first_bright(up(20), up(20)), 0.4, delta=0.02)             # (it fades up: from 60 % of its light on)
        self.assertEqual(funbright.first_bright(up(89), up(89)), 0.0)                               # (longer than a second: that is how it is meant)
        self.assertEqual(funbright.first_bright([0] * 30 + [70] * 30, [0] * 60), 0.0)               # (words on black)
        self.assertEqual(funbright.first_bright([], []), 0.0)
        self.assertEqual(funbright.look(self.dir / 'none.mp4'), 0.0)

    def test_nothing_that_is_said_goes(self):
        row = {'id': 'x', 'path': 'x', 'kind': 'full', 's': 3.0, 'sound': True, 'bright_s': 0.4}
        late, early = funbright.begun({**row, 'from_s': 0.8, 'peak_s': 1.0}), funbright.begun({**row, 'from_s': 0.1})
        self.assertEqual({k: late.get(k) for k in ('in', 's', 'out', 'from_s', 'peak_s', 'hold')}, {'in': 0.4, 's': 2.6, 'out': 3.0, 'from_s': 0.4, 'peak_s': 0.6, 'hold': None})
        self.assertEqual({k: early.get(k) for k in ('in', 's', 'from_s', 'hold')}, {'in': 0.0, 's': 3.0, 'from_s': 0.1, 'hold': 0.4})
        self.assertEqual(funbright.begun({**row, 'from_s': 0.1}, {'id': 'boom'})['in'], 0.4)        # (another sound is heard with it)
        for same in ({**row, 'bright_s': 0.0}, {**row, 'kind': 'clip', 'bright_s': 0.4}, {**row, 's': 0.8, 'from_s': 0.8}):
            self.assertIs(funbright.begun(same), same)

    def test_on_the_screen_and_in_the_ear(self):
        tl = {**cut_of((0.0, 9.0)), 'gaming': {}}
        for name, talks, first in (('late', 0.8, 0.8 - 0.4), ('early', 0.1, 0.1)):
            f = self.clip(name, talks)
            row = funbright.begun({**fun.measure(f), 'id': name})
            out, n = fun.stop_clip({'id': f'U-{name}', 'kind': 'meme', 's': 2.0, 't': 3.0, 'row': row}, tl, self.dir / 'stops')
            pics = [int(p.mean()) for _, p in gameviews._frames(out, 0.0, 2.0, 25, 64, 36)]
            self.assertEqual((n, len(pics)), (50, 50))
            self.assertGreater(min(pics), 200, name)                                                # (never dark, from the first picture to the last)
            self.assertAlmostEqual(fun.measure(out)['from_s'], first, delta=0.06, msg=name)

    def test_only_in_new_videos(self):
        self.row(id='jai', kind='full', s=3.0, talks=False, bright_s=0.4, sound=False)
        item = {'id': 'U1', 'kind': 'meme', 'item': 'jai', 'anchor': {'event': 'F01'}}
        for made, want in (('2026-12-30', 0.0), ('2027-01-02', 0.4)):
            save_json(self.dir / 'project.json', {'created': made})
            jobs, problems, _ = self.check(item)
            self.assertEqual((problems, float(jobs[0]['row'].get('in') or 0.0)), ([], want))

    def test_only_its_last_words(self):
        row = {'id': 'x', 'path': 'x', 'kind': 'full', 'in': 1.0, 'out': 7.0, 's': 6.0, 'sound': True, 'from_s': 0.2, 'peak_s': 4.0}
        self.assertEqual({k: funbright.later(row, 3.5).get(k) for k in ('in', 's', 'out', 'from_s', 'peak_s')}, {'in': 4.5, 's': 2.5, 'out': 7.0, 'from_s': 0.0, 'peak_s': 0.5})
        self.assertIs(funbright.later(row, 0), row)
        self.assertIsNone(funbright.later(row, 5.8))                                               # (nothing would be left of it)
        self.row(id='jai', kind='full', s=6.0, sound=True, from_s=0.2, bright_s=0.0)
        item = {'id': 'U1', 'kind': 'meme', 'item': 'jai', 'anchor': {'event': 'F01'}}
        jobs, problems, _ = self.check({**item, 'begin': 3.5})
        self.assertEqual((problems, jobs[0]['row']['in'], jobs[0]['s']), ([], 3.5, 2.5))
        for wrong in (5.8, -1, 'late'):
            self.assertIn('"begin"', ' '.join(self.check({**item, 'begin': wrong})[1]))

    def test_cut_out_at_the_waist_he_stands_on_the_edge(self):
        job = {'id': 'U1', 'kind': 'meme', 't': 1.0, 's': 2.0, 'row': {'id': 'hanuman', 'kind': 'clip', 'w': 640, 'h': 640}}
        tl = {'width': W, 'height': H, 'fps': '25/1', 'gaming': {}, 'tracks': {}}
        air, edge = (fun.drawing({**job, 'where': x}, tl, []) for x in ('bottom-left', 'edge-left'))
        self.assertLess(air['cy'] + air['h'] / 2, 0.98)
        self.assertAlmostEqual(edge['cy'] + edge['h'] / 2, 1.01, delta=0.002)
        self.assertEqual(edge['cx'], air['cx'])

    def test_the_library_is_looked_at_once(self):
        f = self.clip('late', 0.8)
        self.row(id='jai', kind='full', s=3.0, path=str(f), sound=True, from_s=0.8)
        said_ = []
        self.assertEqual(funbright.command(dry=True, say=said_.append), 1)
        self.assertNotIn('bright_s', fun.by_id('jai'))
        self.assertEqual(funbright.command(say=said_.append), 1)
        self.assertAlmostEqual(fun.by_id('jai')['bright_s'], 0.4, delta=0.05)
        self.assertEqual(funbright.command(say=said_.append), 0)
        self.assertIn('0 clip(s) looked at', said_[-1])


class TheCalmerPlace(unittest.TestCase):
    """A written joke that nobody gave a place: the calmer one of its usual places."""
    WHERE = ('bottom-low', 'bottom', 'top')

    def picture(self, busy=(), light=()):
        """A dark, empty picture; a chessboard (busy) or a white wall (light) in these stretches of its height."""
        img = np.full((180, 320, 3), 60, np.uint8)
        for a, b in busy:
            y, x = np.mgrid[int(a * 180):int(b * 180), 0:320]
            img[int(a * 180):int(b * 180)] = np.where((x // 8 + y // 8) % 2, 150, 20)[..., None]
        for a, b in light:
            img[int(a * 180):int(b * 180)] = 235
        return img

    def taken(self, *pics, design='dry', avoid=(), usual=None):
        usual = usual or self.WHERE
        w, h = funcalm_size(design)
        free = {x: fun.PLACES[x] for x in dict.fromkeys((*usual, 'top', 'left', 'top-left', 'bottom-west', 'bottom', 'center', 'right'))}
        return funcalm.place(design, usual, w, h, list(avoid), free, lambda: list(pics))

    def test_only_when_it_is_much_calmer_there(self):
        self.assertEqual(self.taken(self.picture(busy=[(0.7, 1.0)])), 'top')                        # (lights and a number plate below, the empty sky above)
        self.assertIsNone(self.taken(self.picture(busy=[(0.0, 0.4)])))                              # (it stands well already)
        self.assertIsNone(self.taken(self.picture(busy=[(0.0, 1.0)])))                              # (busy everywhere: as before)
        self.assertIsNone(self.taken())                                                             # (no picture to look at)

    def test_white_letters_want_a_dark_ground(self):
        self.assertEqual(self.taken(self.picture(light=[(0.6, 1.0)])), 'top')
        self.assertIsNone(self.taken(self.picture(light=[(0.0, 1.0)])))                             # (light everywhere)
        self.assertIsNone(self.taken(self.picture(busy=[(0.6, 1.0)], light=[(0.0, 0.5)])))          # (calm, but white: they would not be read there)
        self.assertEqual(self.taken(np.flipud(self.picture(busy=[(0.6, 1.0)], light=[(0.0, 0.5)])).copy(), design='trophy', usual=('top', 'bottom')), 'bottom')      # (a card of its own: any ground)

    def test_what_must_stay_seen_and_the_middle(self):
        below = self.picture(busy=[(0.7, 1.0)])
        self.assertIsNone(self.taken(below, avoid=[((0.3, 0.0, 0.7, 0.4), 3.0)]))                   # (his webcam is up there)
        self.assertIsNone(self.taken(np.flipud(below).copy(), design='search', usual=('top', 'center')))      # (never into the middle by itself)
        self.assertIsNone(self.taken(below, design='line', usual=None or ('bottom-low',)))          # (one place only)

    def test_what_moves_behind_it(self):
        a, b = self.picture(), self.picture()
        b[int(0.7 * 180):] = 110
        self.assertEqual(self.taken(a, b, a), 'top')

    def test_where_wins_and_a_finished_video_stays(self):
        import tempfile
        from editkaro import jokes
        tl = {**cut_of((0.0, 9.0)), 'gaming': {}}
        job = {'id': 'U1', 'kind': 'freeze', 'text': 'Pahad utha liya.', 't': 3.0, 's': 2.6, 'stop': True, 'row': None}
        seen = {}

        def draw(todo, *_):
            seen.update({x['id']: x for x in todo})
            return {}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(jokes._ANSWER, {'ready': True}), mock.patch.object(jokes, 'draw', draw), \
                mock.patch.object(jokes, 'job_of', lambda j, at, pic=None: {'id': j['id'], 'at': at}), mock.patch.object(fun, 'picture_at', lambda *_: self.picture(busy=[(0.7, 1.0)])):
            for calm, more, want in ((False, {}, 'bottom-low'), (True, {}, 'top'), (True, {'where': 'bottom'}, 'bottom')):
                said_ = []
                fun.draw_texts([{**job, **more}], tl, Path(tmp), [], said_, calm)
                x, y = fun.PLACES[want]
                self.assertAlmostEqual(seen['U1']['at'][1], y, delta=0.02, msg=(calm, more))
                self.assertEqual(len(said_), int(want == 'top'))
            with mock.patch.object(fun, 'picture_at', side_effect=OSError('gone')):                 # (the recording can't be read: as before)
                fun.draw_texts([job], tl, Path(tmp), [], [], True)
            self.assertAlmostEqual(seen['U1']['at'][1], 0.9, delta=0.02)
            for made, want in (('2026-12-30', False), ('2027-01-02', True)):
                save_json(Path(tmp) / 'project.json', {'created': made})
                self.assertIs(funcalm.on(tmp), want)


class TheSamePersonThreeTimes(Rules):
    """Three clips of one man in a video: named once, by the name in the description or by his face."""

    @staticmethod
    def face(k, like=1.0):
        """A made-up fingerprint of person k; like: how much it is like his others."""
        v = np.zeros(128)
        v[k], v[20 + round(like * 100)] = like, (1 - like * like) ** 0.5
        return v

    def told(self, rows, faces):
        items = []
        for n, (i, what) in enumerate(rows):
            self.row(id=i, kind='full', s=1.0, talks=False, sound=False, what=what)
            items.append({'id': f'U{n}', 'kind': 'meme', 'item': i, 'anchor': {'event': f'F0{n + 1}'}})
        with mock.patch.object(funwho, 'known_faces', lambda *_: faces):
            jobs = [{'id': x['id'], 'kind': 'meme', 't': 10.0 * n, 'row': fun.by_id(x['item'])} for n, x in enumerate(items)]
            return funwho.notes(self.dir, jobs)

    def test_whose_name_a_description_begins_with(self):
        for what, want in (('Comedian Ravi Das stands on a stage.', 'Ravi Das'), ('Politician Hari Lal shouts.', 'Hari Lal'), ('A man in a cap shouts at Ravi Das.', ''), ('An old man smiles.', ''), ('', ''),
                           ('Shatrughan laughs', ''), ('Meera Bai Joshi points and yells.', 'Meera Bai Joshi')):
            self.assertEqual(funwho.name_of({'what': what}), want, what)

    def test_by_name_by_face_and_not_for_two(self):
        ravi = [('a', 'Comedian Ravi Das stands on a stage.'), ('b', 'Ravi Das laughs.')]
        self.assertEqual(self.told(ravi, {}), [])                                                   # (two are fine)
        got = self.told([*ravi, ('c', 'A man in white speaks.')], {'a': [self.face(1)], 'b': [self.face(1, 0.5)], 'c': [self.face(1, 0.9)]})
        self.assertEqual(len(got), 1)
        self.assertIn('(Ravi Das): U0 0:00.0, U1 0:10.0, U2 0:20.0', got[0])
        self.assertEqual(self.told([*ravi, ('c', 'A man in white speaks.')], {'a': [self.face(1)], 'b': [self.face(1)], 'c': [self.face(2)]}), [])
        three = [('d', 'A man shouts.'), ('e', 'A man in a red shirt.'), ('f', 'Two men on a roof.')]
        self.assertIn('3 clips that seem to show the same person', self.told(three, {'d': [self.face(1)], 'e': [self.face(1, 0.9)], 'f': [self.face(3), self.face(1, 0.8)]})[0])
        self.assertEqual(self.told(three, {'d': [self.face(1)], 'e': [self.face(1, 0.55)], 'f': [self.face(1, 0.5)]}), [])      # (only a little alike)

    def test_two_people_of_one_clip_and_two_names_are_two_people(self):
        rows = [{'id': i, 'what': w} for i, w in (('a', 'Ravi Das laughs.'), ('b', 'Two men talk.'), ('c', 'Hari Lal points.'))]
        got = funwho.people(rows, {'a': [self.face(1)], 'b': [self.face(1), self.face(2)], 'c': [self.face(2)]})
        self.assertEqual(sorted(got), [('Hari Lal', ['b', 'c']), ('Ravi Das', ['a', 'b'])])         # (never all three as one)
        self.assertEqual(funwho.people(rows[::2], {'a': [self.face(1)], 'c': [self.face(1)]}), [])

    def test_a_running_joke_and_a_computer_without_the_models(self):
        rows = [('a', 'Ravi Das laughs.'), ('b', 'Ravi Das sings.'), ('c', 'Ravi Das runs.')]
        self.assertEqual(len(self.told(rows, {})), 1)
        jobs = [{'id': f'U{k}', 'kind': 'meme', 't': 1.0 * k, 'running': True, 'row': fun.by_id(i)} for k, (i, _) in enumerate(rows)]
        self.assertEqual(funwho.notes(self.dir, jobs), [])
        from editkaro import vision
        with mock.patch.object(vision, 'here', lambda name: False):
            self.assertEqual(funwho.known_faces(self.dir, [fun.by_id('a')]), {})

    def test_each_clip_is_looked_at_once(self):
        from editkaro import vision
        self.row(id='a', kind='full', s=1.0, path='a.mp4', what='A man.')
        with mock.patch.object(vision, 'here', lambda name: True), mock.patch.object(funwho, 'faces_of', return_value=[self.face(1)]) as look:
            for _ in range(2):
                self.assertAlmostEqual(funwho.known_faces(self.dir, [fun.by_id('a')])['a'][0][1], 1.0)
        self.assertEqual(look.call_count, 1)


class TheChoiceIsTaken(Rules):
    """A joke with two options: its own sound ends when one is taken, and a second short one is heard at that moment ("then")."""

    def setUp(self):
        super().setUp()
        from editkaro import jokes
        for p in (mock.patch.dict(jokes._ANSWER, {'ready': True}), mock.patch.object(jokes, 'usual_hit', lambda j: 1.6)):
            p.start()
            self.addCleanup(p.stop)
        self.sound('drum', 440, 3.0)
        self.sound('click', 880, 1.2)
        self.entry = {'id': 'U1', 'kind': 'freeze', 'design': 'choice', 'text': 'Setu kaise banega?', 'data': {'options': ['Pathar se', 'Phoolon se']}, 's': 2.9, 'item': 'drum', 'anchor': {'event': 'F01'}}

    def sound(self, name, hertz, s):
        f = self.dir / f'{name}.wav'
        ff('-f', 'lavfi', '-i', f'sine=f={hertz}:d={s}', '-ar', '48000', f)
        self.row(id=name, kind='sound', s=s, path=str(f), sound=True, from_s=0.0, peak_s=0.1, talks=False, feeling='angry', moments=['fail'], checked=True, what=name)

    def test_the_plan(self):
        jobs, problems, _ = self.check({**self.entry, 'then': 'click'})
        self.assertEqual((problems, jobs[0]['pick']['id']), ([], 'click'))
        for more, words in (({'then': 'nothing'}, 'is not a sound on the shelf'), ({'then': 'click', 'design': 'dry'}, 'this entry has none')):
            self.assertIn(words, ' '.join(self.check({**self.entry, **more})[1]))

    def test_what_is_heard(self):
        job = {**self.entry, 't': 3.0, 'stop': True, 'row': fun.by_id('drum'), 'text': None}
        tl = {**cut_of((0.0, 9.0)), 'gaming': {}}
        loud = {}
        with mock.patch.object(fun, 'picture_at', lambda *_: np.full((H, W, 3), 90, np.uint8)):
            for name, more in (('one', {}), ('two', {'pick': fun.by_id('click')})):
                out, _ = fun.stop_clip({**job, **more, 'drawn': None}, tl, self.dir / 'stops')
                db = funquiet._peaks(out)
                loud[name] = [max(db[int(a * 20):int(b * 20)]) for a, b in ((0.2, 1.5), (1.7, 2.6))]
        self.assertGreater(loud['one'][0], -30)
        self.assertGreater(loud['two'][1], -30)
        self.assertEqual(fun.picked({**job, 'pick': fun.by_id('click')})[1:], (1.56, 0.0))
        self.assertIsNone(fun.picked({**job, 'pick': fun.by_id('click'), 'sound': False}))
        self.assertIsNone(fun.picked(job))

    def test_the_check_offers_one(self):
        drawn = {'hit': 1.6}
        job = {**self.entry, 't': 3.0, 'stop': True, 'row': {**fun.by_id('drum')}, 'drawn': drawn}
        with mock.patch.object(funquiet.funlib, 'in_order', lambda rows, *_: rows):
            line = ' '.join(funquiet.notes(self.dir, [job]))
            self.assertIn('its sound ends when the option is taken', line)
            self.assertIn('"then": "click"', line)
            self.assertTrue(funquiet.is_note(line))
            self.assertEqual(funquiet.notes(self.dir, [{**job, 'pick': fun.by_id('click')}]), [])
            self.assertEqual(funquiet.notes(self.dir, [{**job, 'silence': True}]), [])


class ASpanThatRunsBackwards(unittest.TestCase):
    """A stretch that begins where its file ends has no picture: it is left out, ffmpeg is never asked for less than nothing."""

    def test_it_is_left_out(self):
        import tempfile
        asked = []

        def frames(path, start, length, *_):
            asked.append(round(length, 2))
            return iter(())
        project = {'duration': 100.0, 'sources': [{'path': 'a.mp4', 'offset': 0.0, 'duration': 60.0}, {'path': 'b.mp4', 'offset': 60.0, 'duration': 40.0}]}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(gameviews, '_frames', frames):
            gameviews.near_words(tmp, project, [(59.99, 62.0), (99.99, 104.0), (10.0, 12.0)], around=0.0)
        self.assertEqual(asked, [2.0])


class TheHouseSpellings(unittest.TestCase):
    """More of them, and the words that are English, too: by the words beside them."""

    def heard(self, text):
        words = said(text, 1.0)
        near = captions.by_neighbours(words)
        return ' '.join(near.get((round(w['s'], 3), w['w']), '-') for w in words if w['w'].strip('.,?!').lower() in ('lie', 'too', 'tin'))

    def test_words_that_hang_on_their_neighbours(self):
        for text, want in (('Sita ke lie phal laao', 'liye'), ('uske lie. Woh gaya', 'liye'), ('that is a lie', '-'), ('do not lie bhai', '-'), ('Tin teer chale', 'teen'), ('a tin can', '-'), ('ek tin can hai', '-'),
                           ('Are bhai too chal', 'tu'), ('kar le too karo na', 'tu'), ('me too bhai', '-'), ('that is too much', '-'), ('yeh too high hai', '-'), ('Too kya karega', 'tu'), ('so do I too', '-')):
            self.assertEqual(self.heard(text), want, text)

    def test_in_the_captions_of_a_new_video(self):
        import tempfile
        words = said('Vaah Ram ke lie savaal bolie toone', 1.0)
        with tempfile.TemporaryDirectory() as tmp:
            save_json(Path(tmp) / 'transcript' / 'words.json', words) if (Path(tmp) / 'transcript').mkdir() is None else None
            for made, want in (('2026-12-30', 'Vaah Ram ke lie savaal bolie toone'), ('2027-01-02', 'Waah Ram ke liye sawaal boliye tune')):
                save_json(Path(tmp) / 'project.json', {'created': made, 'asr_model': 'x/hinglish'})
                with mock.patch('editkaro.transcribe.writes_roman', lambda m: True):
                    table = captions.spelling(tmp)
                self.assertEqual(' '.join(captions._word(w, 'as_heard', table) for w in words), want)
        self.assertEqual(captions.respelled('lie', captions.Table({'a': 'b'})), 'lie')


class ChangedBeforeTheSecondLook(unittest.TestCase):
    """A serious problem one critic saw was put right at once: the next round looks at it, no whole new round."""
    WRONG = {'kind': 'wrong_subject', 'what': 'Ravan, not Ram', 'fix': 'another clip'}

    def setUp(self):
        from tests import test_score
        self.r = test_score.Rounds('test_a_skip_can_reach_the_bar')
        self.r.setUp()
        self.addCleanup(self.r.tearDown)
        self.pdir, self.a_round, self.tiles = self.r.pdir, test_score.a_round, test_score.tiles
        self.a_round(self.pdir, 1, self.tiles(['a1', 'a2', 'a3', 'a4', 'a5', 'a6']), {'problems': [{'tile': 2, **self.WRONG}, {'tile': 6, **self.WRONG}], 'facts': []})
        critic.merge(self.pdir)
        self.assertEqual(len(self.r.fixes()['pending']), 2)

    def main(self, *args, now=()):
        with mock.patch.object(critic, 'make_tiles', lambda *_: self.tiles(list(now))), mock.patch.object(critic, 'make') as made:
            self.r.run_main(*args)
        return made

    def second(self, now):
        with mock.patch.object(critic, 'make_tiles', lambda *_: self.tiles(now)), mock.patch.object(critic, 'write_packet'):
            return critic.second_look(self.pdir)

    def test_again_goes_on_when_every_waiting_picture_changed(self):
        self.assertEqual(self.main('--again', now=['a1', 'b2', 'a3', 'a4', 'a5', 'b6']).call_args.kwargs, {'rnd': 2})
        for now in (['a1', 'a2', 'a3', 'a4', 'a5', 'a6'], ['a1', 'b2', 'a3', 'a4', 'a5', 'a6']):
            with self.assertRaises(SystemExit) as stop, mock.patch.object(critic, 'die', side_effect=lambda text: sys.exit(text)):
                self.main('--again', now=now)
            self.assertIn('--second', str(stop.exception))
            self.assertIn('X2', str(stop.exception))                       # (the one that is as the critic saw it)
        self.assertIn('X1 was changed since', str(stop.exception))

    def test_the_next_round_is_the_second_look(self):
        for problems, fixed, still in (([], 2, 0), ([{'tile': 2, **self.WRONG}], 1, 1)):
            self.a_round(self.pdir, 2, self.tiles(['a1', 'b2', 'a3', 'a4', 'a5', 'b6']), {'problems': problems, 'facts': []})
            critic.merge(self.pdir)
            got = self.r.fixes()
            self.assertEqual((len(got['done']), len(got['fix']), got['pending']), (fixed, still, []))
            if still:                                                    # (the critic before, and this one)
                self.assertEqual((got['fix'][0]['by'], got['fix'][0]['note']), (['critic', 'second'], 'still there after the fix'))
            shutil.rmtree(self.pdir / 'critic')
            self.a_round(self.pdir, 1, self.tiles(['a1', 'a2', 'a3', 'a4', 'a5', 'a6']), {'problems': [{'tile': 2, **self.WRONG}, {'tile': 6, **self.WRONG}], 'facts': []})
            critic.merge(self.pdir)

    def test_the_second_look_leaves_out_what_changed(self):
        (self.pdir / 'critic' / 'r1' / 'tiles.json').write_text(json.dumps({'round': 1, 'tiles': self.tiles(['a1', 'a2', 'a3', 'a4', 'a5', 'a6'])}))
        self.assertEqual(self.second(['a1', 'b2', 'a3', 'a4', 'a5', 'b6']), 0)
        self.assertEqual(self.second(['a1', 'b2', 'a3', 'a4', 'a5', 'a6']), 2)           # #5 and #6
        (self.pdir / 'critic' / 'r1' / 'second.json').write_text(json.dumps({'problems': []}))
        critic.merge(self.pdir)
        got = self.r.fixes()
        self.assertEqual([f['at'] for f in got['pending']], ['0:20.0'])                  # (it was not shown: nobody turned it down)
        self.assertEqual([f['note'] for f in got['for_you']], ['one critic saw it, a second look did not'])


class AChapterCardOverTheJump(Rules):
    """The new scene no longer blinks before the colour of its card has crossed the picture."""
    CARD = {'id': 'T1', 'kind': 'title', 'design': 'title', 'text': 'Lanka', 'anchor': {'line': 'L2'}, 's': 2.6, 'sound': False}
    WORDS = said('Hanuman ne pahad utha liya.', 10.0) + said('Aur phir woh lanka gaya', 40.2)

    def got(self, *more, t=2.2, made='2027-01-02', own=None, browser=True, **card):
        from editkaro import jokes
        save_json(self.dir / 'project.json', {'created': made, **({} if own is None else {'title_at_join': own})})
        with mock.patch.object(fun, 'on', lambda *a: True), mock.patch.object(fun, 'events', lambda *a: {}), mock.patch.object(jokes, 'on', lambda: browser):
            jobs, problems, notes = fun.resolve(self.dir, {'fun': [{**self.CARD, **card}, *more]}, cut_of((10.0, 12.0), (40.0, 48.0)),
                                                lambda a: {'words': [5, 5], 't': a.get('at', t), 't_word_end': a.get('at', t) + 0.3, 't_end': 5.0}, self.WORDS)
        self.assertEqual(problems, [])
        return next(j['t'] for j in jobs if j['id'] == 'T1'), notes

    def test_the_jump_lies_under_its_colour(self):
        at, notes = self.got()                                           # (the jump is at 2.0, his word at 2.2)
        self.assertEqual(at, 1.7)
        self.assertIn('T1: its scene begins 0.2 s before its word', ' '.join(notes))
        self.assertEqual(self.got(t=2.0)[0], 1.7)

    def test_what_stays_on_its_word(self):
        for kw in ({'made': '2026-12-30'}, {'own': False}, {'browser': False}, {'t': 2.6}, {'t': 1.9}, {'design': 'place'}, {'after': 0.1}):
            at, notes = self.got(**kw)
            self.assertAlmostEqual(at, kw.get('t', 2.2) + kw.get('after', 0.0), msg=kw)
            self.assertNotIn('T1: its scene', ' '.join(notes))
        self.assertEqual(self.got(own=True, made='2026-12-30')[0], 1.7)

    def test_never_over_another_text_or_a_stop(self):
        joke = {'id': 'U1', 'kind': 'joke', 'text': 'Pahad', 'anchor': {'line': 'L1', 'at': 0.6}, 's': 1.2, 'sound': False}
        self.assertEqual(self.got(joke)[0], 2.2)                          # (on the picture until 2.1)
        self.assertEqual(self.got({**joke, 's': 0.7})[0], 1.7)
        self.assertEqual(self.got({**joke, 'kind': 'freeze', 'anchor': {'line': 'L1', 'at': 1.7}})[0], 2.2)           # (the video stops exactly at the jump)


def funcalm_size(design):
    from editkaro import jokes
    return jokes.DESIGNS[design]['size']


if __name__ == '__main__':
    unittest.main()
