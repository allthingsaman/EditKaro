"""EK-019, the owner's review of a finished edit (2026-12-23), as defaults: no strict share for his face, B-roll full
screen unless he asks for a small picture. Made-up Ramayan lines; no speech model, no internet.

    python run.py test
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import broll, critic, libraryfirst, pictures, polish, searchsteps as ss  # noqa: E402
from tests.test_storyboard import line  # noqa: E402

LINES = ['aaj hum baat karenge Ramayan ki', 'Hanuman ne poori Lanka jala di', 'Kumbhkaran toh bas sota rehta hai',
         'aur ab Ram aur Ravan ka yuddh', 'mera final verdict sunte hain']


def item(iid, ln, say, **more):
    return {'id': iid, 'type': 'broll', 'anchor': {'line': ln, 'say': say}, 'dur': 2.0, 'dur_range': [1.0, 3.0],
            'kind': 'movie_clip', 'what': 'Hanuman on the burning roofs', 'look_for': ['a man with a mace on a roof'],
            'subject': {'type': 'referenced_film', 'title': 'Ramayan', 'year': 1987}, 'priority': 2, **more}


def project(d, items, lines=LINES, every=6.0, marks=None):
    pdir = Path(d) / 'lanka'
    (pdir / 'transcript').mkdir(parents=True)
    (pdir / 'broll').mkdir()
    words, rows = [], []
    for n, text in enumerate(lines):
        ws = line(text, 1.0 + every * n)
        rows.append({'n': n + 1, 'i0': len(words), 'i1': len(words) + len(ws) - 1, 's': ws[0]['s'], 'e': ws[-1]['e'],
                     'text': text, 'part': 0})
        words += ws
    total = 1.0 + every * len(lines)
    f = int(total * 25)
    tl = {'version': 1, 'fps': '25/1', 'width': 640, 'height': 360, 'frames': f, 'duration': total, 'built': 'b1',
          'media': {'m1': {'path': str(Path(d) / 'raw.mp4'), 'fps': '25/1', 'duration': total, 'kind': 'raw'}},
          'tracks': {'V1': [{'media': 'm1', 'src_in': 0.0, 'src_out': total, 'rec_in': 0.0, 'rec_f': 0, 'len_f': f, 'in_f': 0,
                             'out_f': f, 'rec_range': [0.0, total]}],
                     'V2': [], 'V3': [], 'A1': [], 'A2': [], 'A3': []}, 'markers': [], 'removed': []}
    for name, doc in (('transcript/words.json', words), ('transcript/sentences.json', rows), ('timeline.json', tl),
                      ('project.json', {'name': 'lanka', 'genre': 'movie-review'}),
                      ('plan.json', {'version': 1, 'film': {'title': 'Ramayan', 'year': 1987}, 'items': items})):
        (pdir / name).write_text(json.dumps(doc), encoding='utf-8')
    if marks:
        (pdir / 'read').mkdir()
        (pdir / 'read' / 'reader.json').write_text(json.dumps({'lines': [{'line': k, 'mark': v} for k, v in marks.items()]}))
    return pdir


def check(pdir, **settings):
    """`broll --check` on a made-up project -> (the items by id, what it printed, the problems)."""
    out = io.StringIO()
    with mock.patch('editkaro.pictures.settings', return_value=settings), redirect_stdout(out):
        plan, problems = broll.check_plan(pdir)
    return {it['id']: it for it in plan['items']}, out.getvalue(), problems


class FullScreenUnlessAsked(unittest.TestCase):
    """The owner: "Use full screen for that. That would make video look more premium." """

    def test_a_corner_picture_nobody_asked_for_turns_full_screen_and_it_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [item('P1', 'L2', 'Hanuman', layout='corner', corner='top-left'),
                               item('P2', 'L4', 'yuddh', layout='corner', asked=True),
                               item('P3', 'L5', 'verdict', layout='ring', ring='R1')])
            items, said, problems = check(pdir)
            self.assertEqual(problems, [])
            self.assertEqual([items[k]['layout'] for k in ('P1', 'P2', 'P3')], ['full', 'corner', 'ring'])
            self.assertIn('NOTE 1 small picture beside his face made full screen: P1 (', said)
            self.assertNotIn('needs it', said)
            saved = {it['id']: it for it in json.loads((pdir / 'plan.json').read_text(encoding='utf-8'))['items']}
            self.assertEqual(saved['P1']['layout'], 'full')                          # what the search and --place read
            again, said, _ = check(pdir)                                             # checked again: the same
            self.assertEqual(again['P1']['layout'], 'full')
            self.assertIn('made full screen: P1', said)

    def test_he_asks_for_it_later_and_it_is_small_again(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [item('P1', 'L2', 'Hanuman', layout='corner', corner='top-left')])
            check(pdir)
            plan = json.loads((pdir / 'plan.json').read_text(encoding='utf-8'))
            plan['items'][0]['asked'] = True
            (pdir / 'plan.json').write_text(json.dumps(plan), encoding='utf-8')
            items, said, _ = check(pdir)
            self.assertEqual((items['P1']['layout'], items['P1']['corner']), ('corner', 'top-left'))
            self.assertNotIn('made full screen', said)

    def test_the_way_back(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [item('P1', 'L2', 'Hanuman', layout='corner')])
            items, said, _ = check(pdir, corner_pictures=True)
            self.assertEqual(items['P1']['layout'], 'corner')
            self.assertNotIn('made full screen', said)
        with tempfile.TemporaryDirectory() as d:                                     # turned on after a check
            pdir = project(d, [item('P1', 'L2', 'Hanuman', layout='corner')])
            check(pdir)
            self.assertEqual(check(pdir, corner_pictures=True)[0]['P1']['layout'], 'corner')

    def test_on_a_joke_it_says_that_the_clip_would_hide_his_face(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [item('P1', 'L2', 'Hanuman', layout='corner'), item('P2', 'L3', 'sota', layout='corner')],
                           marks={'L3': 'punchline', 'L2': 'scene'})
            _, said, _ = check(pdir)
            self.assertIn('needs it: P2 (L3, punchline): put it right after the line', said)

    def test_an_edit_he_has_seen_stays_as_he_saw_it(self):
        """A plan checked before this rule (its places have their time) keeps its small pictures, also when it is joined
        from its parts again; a new place in it follows the rule."""
        with tempfile.TemporaryDirectory() as d:
            old = item('P1', 'L2', 'Hanuman', layout='corner')
            pdir = project(d, [{**old, 'at': 7.0}, item('P2', 'L4', 'yuddh', layout='corner')])
            items, said, _ = check(pdir)
            self.assertEqual((items['P1']['layout'], items['P2']['layout']), ('corner', 'full'))
            self.assertIn('made full screen: P2 (', said)
            (pdir / 'plan.json').write_text(json.dumps({'items': [{**old, 'at': 7.0}]}), encoding='utf-8')
            (pdir / 'broll' / 'parts').mkdir()
            (pdir / 'broll' / 'parts' / 'plan-part-01.json').write_text(json.dumps({'items': [old]}), encoding='utf-8')
            self.assertEqual(check(pdir)[0]['P1']['layout'], 'corner')

    def test_a_box_beside_his_face_from_polish_too(self):
        with mock.patch('editkaro.pictures.settings', return_value={}):
            self.assertFalse(pictures.small_by_polish({'plan': 'P1', 'layout': 'side'}))
            self.assertTrue(pictures.small_by_polish({'plan': 'P1', 'layout': 'side', 'asked': True}))
            self.assertTrue(pictures.small_by_polish({'plan': 'P1'}, {'P1'}))        # it was a box in this edit already
        with mock.patch('editkaro.pictures.settings', return_value={'corner_pictures': True}):
            self.assertTrue(polish.small_by_polish({'plan': 'P1'}))


class NoStrictShare(unittest.TestCase):
    """The owner: "There is no strict rule for that. If in video the references and b-roll is required, we should use
    that." """

    def timeline(self, *clips, layout='full'):
        return {'fps': '25/1', 'frames': 2500, 'duration': 100.0, 'markers': [], 'media': {},
                'tracks': {'V1': [], 'V2': [{'rec_f': int(a * 25), 'len_f': int((b - a) * 25), 'layout': layout, 'media': 'x'}
                                            for a, b in clips]}}

    def test_the_share_is_a_number(self):
        self.assertEqual(pictures.face_line(self.timeline((10, 40), (30, 60))),
                         'your face is on screen 50 % of the video, full-screen clips 50 %')     # an overlap counts once
        self.assertEqual(pictures.face_line(self.timeline((10, 40), layout='corner')),
                         'your face is on screen 100 % of the video, full-screen clips 0 %')
        self.assertEqual(pictures.face_line(self.timeline()), '')                    # no B-roll: nothing to say

    def test_the_helpers_inputs_hold_no_share_unless_the_setting_is_on(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [])
            face = mock.patch('editkaro.facecheck.check', return_value={'stretches': []})
            with face, redirect_stdout(io.StringIO()):
                broll.plan_input(pdir)
                text = (pdir / 'broll' / 'plan-input.txt').read_text(encoding='utf-8')
                self.assertNotIn('FACE SHARE RULE', text)
                self.assertNotIn('60 %', text)
                with mock.patch('editkaro.pictures.settings', return_value={'face_share_rule': True}):
                    broll.plan_input(pdir)
                self.assertIn('FACE SHARE RULE', (pdir / 'broll' / 'plan-input.txt').read_text(encoding='utf-8'))
            t = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            self.assertIn('a number, no rule', '\n'.join(critic.head_lines(pdir, t, [], 1)))
            with mock.patch('editkaro.pictures.settings', return_value={'face_share_rule': True}):
                self.assertIn('FACE SHARE RULE', '\n'.join(critic.head_lines(pdir, t, [], 1)))
        for name in ('editkaro-broll-planner', 'editkaro-asset-judge', 'editkaro-critic'):       # their instructions
            text = (ROOT / '.claude' / 'agents' / f'{name}.md').read_text(encoding='utf-8')
            self.assertNotIn('60 %', text, name)

    def test_the_critic_has_a_name_for_a_clip_that_does_not_fit_his_words(self):
        from editkaro import findings, lessons
        self.assertEqual(critic.KINDS['unrelated_clip'][0], 'should')
        self.assertEqual(critic.AREA_OF['unrelated_clip'], 'broll')
        self.assertIn('unrelated_clip', findings.KINDS)
        self.assertIn('unrelated_clip', lessons.CRITIC_SEES)


class BrollToTheEnd(unittest.TestCase):
    """The owner: "You used less b-roll as we are going to the end of the video." """

    def test_a_thin_last_quarter_is_named(self):
        times = [5, 10, 15, 20, 30, 35, 40, 45, 55, 60, 65, 90]                       # 4, 4, 3 and 1 in 100 s
        self.assertEqual(pictures.quarters(times, 100.0), [4, 4, 3, 1])
        count, note = pictures.quarter_lines(times, 100.0)
        self.assertEqual(count, 'pictures planned in each quarter of the video: 4, 4, 3, 1')
        self.assertIn('NOTE the end is thin: 1 of 12 pictures after 1:15', note)
        self.assertEqual(len(pictures.quarter_lines(times + [92], 100.0)), 1)         # 2 of 13: half the average is 1.6
        self.assertEqual(len(pictures.quarter_lines([5, 30, 55], 100.0)), 1)          # a few pictures: nothing to say
        self.assertEqual(pictures.quarter_lines([], 100.0), [])

    def test_a_ring_counts_once_and_what_is_not_shown_does_not(self):
        ring = [item(f'P{k}', 'L2', 'Hanuman', layout='ring', ring='R1', at=8.0 + k) for k in range(5)]
        rest = [item('P8', 'L4', 'yuddh', at=20.0), item('P9', 'L4', 'yuddh', at=21.0, dropped='cut'),
                {'id': 'K1', 'type': 'keep_face', 'at': 25.0}, {'id': 'G1', 'type': 'gif_slot', 'at': 26.0}]
        self.assertEqual(pictures.picture_times(ring + rest), [8.0, 20.0])

    def test_the_check_counts_and_the_planner_is_told(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [item(f'P{k}', 'L1', 'Ramayan') for k in range(4)] + [item(f'Q{k}', 'L3', 'sota') for k in range(4)])
            _, said, problems = check(pdir)
            self.assertEqual(problems, [])
            self.assertIn('in each quarter of the video: 4, 4, 0, 0', said)
            self.assertIn('NOTE the end is thin: 0 of 8', said)
            with mock.patch('editkaro.facecheck.check', return_value={'stretches': []}), redirect_stdout(io.StringIO()):
                broll.plan_input(pdir)
            text = (pdir / 'broll' / 'plan-input.txt').read_text(encoding='utf-8')
            self.assertIn('TO THE END: the video is 0:31.0 long; its last quarter starts at 0:23', text)
            self.assertIn('the plan before had 4, 4, 0, 0', text)


class TheLookHeNames(unittest.TestCase):
    """The owner on a bearded picture under "clean shaven look mein": the look he names is what the picture shows."""

    def test_the_words_that_name_a_look(self):
        for said, look in (('Ram clean shave look mein kitne achhe lagte hain', 'clean-shaven'),
                           ('bina daadhi wala Ram', 'clean-shaven'), ('uski dadhi ke bina', 'clean-shaven'),
                           ('क्लीन शेव वाला राम', 'clean-shaven'), ('Hanuman ka vo sadhu vaala look', 'sadhu look'),
                           ('Ravan in his monk costume, smiling', 'monk costume'), ('unmasked, laughing', 'without the mask'),
                           ('a bearded king with a long moustache', 'bearded, with a moustache')):
            self.assertEqual(ss.named_look(said), look, said)
        for said in ('is look mein', 'naye avatar mein', 'a scene in the film Avatar', 'Cameron ki Avatar mein',
                     'uske first look mein', 'in the next trailer look', 'look at this, he looks good', 'much better in the palace', '',
                     'beard nahi, clean shave achha hai'):                      # the last: opposites, the planner decides
            self.assertEqual(ss.named_look(said), '', said)

    def test_two_looks_in_one_line_are_the_planners(self):
        said = 'uska sadhu vaala look ho ya raja vaala look'
        self.assertEqual(ss.named_look(said), 'sadhu look, raja look')
        self.assertEqual(ss.named_look(said, one=True), '')

    def test_the_need_gets_it_from_the_line_when_one_place_is_on_it(self):
        lines = LINES[:3] + ['Ram clean shave look mein aur Ravan ka yuddh'] + LINES[4:]
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [item('P1', 'L2', 'Hanuman'), item('P2', 'L4', 'Ram', what='Ram smiling in the court')], lines=lines)
            items, _, problems = check(pdir)
            self.assertEqual(problems, [])
            self.assertNotIn('look', items['P1']['need'])
            self.assertEqual(items['P2']['need']['look'], 'clean-shaven')
            self.assertIn('the look: clean-shaven', ss.need_line(items['P2']['need']))
        with tempfile.TemporaryDirectory() as d:                                # two places on it: whose look is it?
            pdir = project(d, [item('P1', 'L4', 'Ravan', what='Ravan on his chariot'),
                               item('P2', 'L4', 'Ram', what='Ram, clean-shaven, in the court')], lines=lines)
            items, _, _ = check(pdir)
            self.assertNotIn('look', items['P1']['need'])
            self.assertEqual(items['P2']['need']['look'], 'clean-shaven')       # its own words name it
        self.assertEqual(ss.check_need({'kind': 'mood', 'must': ['Ram'], 'look': 'clean-shaven'}), [])
        self.assertIn('need.look', ss.check_need({'kind': 'mood', 'must': ['Ram'], 'look': ['x']})[0])

    def test_it_is_searched_for(self):
        need = {'kind': 'mood', 'must': ['Ram'], 'doing': '', 'in': 'Ramayan (1987)', 'mood': '', 'nice': []}
        self.assertNotIn('long hair', str(ss.Ladder(dict(need)).preview()))
        self.assertIn('Ram Ramayan 1987 long hair', str(ss.Ladder({**need, 'look': 'with long hair'}).preview()))

    def test_the_judge_is_told_and_no_quick_check(self):
        cand = {'c': 'C1', 'asset': 'yt:ram', 'title': 'Ramayan 1987: Ram', 'official': True, 'video': 'v', 'in': 1.0, 'out': 3.0,
                'shot': [0.0, 4.0], 'at': 2.0, 'z': 5.0}
        it = item('P2', 'L4', 'Ram', at=20.0, need={'kind': 'mood', 'must': ['Ram'], 'look': 'clean-shaven'})
        cell = lambda c, want: np.zeros((broll.TH + 24, broll.CW, 3), np.uint8)  # noqa: E731
        with tempfile.TemporaryDirectory() as d, mock.patch.object(broll, '_cand_cell', cell), \
                mock.patch('editkaro.assets.library', return_value=Path(d) / 'lib'):
            _, lines = broll._choose_block('P2', it, {'status': 'strong', 'candidates': [cand]}, {'assets': {}}, Path(d))
            self.assertTrue([x for x in lines if x.startswith('  THE LOOK: clean-shaven.')], lines)
            for look, sheet in ((True, 'choose'), (False, 'quick')):
                pdir = project(d + ('/a' if look else '/b'), [it if look else {**it, 'need': {'kind': 'mood', 'must': ['Ram']}}])
                plan = json.loads((pdir / 'plan.json').read_text(encoding='utf-8'))
                with redirect_stdout(io.StringIO()):
                    broll.sheets(pdir, plan, {'P2': {'status': 'strong', 'candidates': [dict(cand)]}})
                text = (pdir / 'broll' / 'judge-01.txt').read_text(encoding='utf-8')
                self.assertEqual('THE LOOK' in text, look, sheet)

    def test_a_library_moment_covers_it_only_when_it_shows_that_look(self):
        it = {'clip_kind': 'mood', 'need': {'look': 'clean-shaven'}}
        cand = {'total': 5.0, 'film_ok': True, 's': {'who': 'Ram', 'what': 'smiles, bearded, in the forest'}}
        self.assertFalse(libraryfirst.good(it, cand))
        cand['s']['what'] = 'smiles, clean-shaven, in the court'
        self.assertTrue(libraryfirst.good(it, cand))
        cand['s']['what'] = 'smiles in the court'                               # the words do not say: the search runs
        self.assertFalse(libraryfirst.good(it, cand))
        self.assertTrue(libraryfirst.good({'clip_kind': 'mood', 'need': {}}, cand))


class NoSmallGifFullScreen(unittest.TestCase):
    """A GIF of 270 lines filled the screen while a video of the same moment was on the judge's sheet."""

    GIF = {'asset': 'giphy:g1', 'title': 'GIF on GIPHY: Hanuman', 'video': 'g.mp4', 'in': 0.0, 'out': 2.0, 'shot': [0, 2],
           'at': 0.0, 'z': 4.0, 'gif': True, 'q': {'height': 270}}
    CLIP = {'asset': 'yt:v1', 'title': 'Hanuman on the roofs', 'video': 'v.mp4', 'in': 4.0, 'out': 6.0, 'shot': [3, 7],
            'at': 5.0, 'z': 2.0}
    HALL = {**CLIP, 'asset': 'yt:hall', 'low': 'filmed in a cinema hall'}
    PHOTO = {'asset': 'tmdb:1', 'still': True, 'file': 'p.jpg', 'z': 1.0}

    def sheet(self, *cands, given=()):
        out = broll.small_gifs_last([dict(c) for c in cands], given)
        return [{**c, 'c': f'C{k}'} for k, c in enumerate(out, 1)]

    def test_it_comes_after_the_videos_and_says_its_size(self):
        cands = self.sheet(self.HALL, self.GIF, self.CLIP)
        self.assertEqual([c['asset'] for c in cands], ['yt:v1', 'giphy:g1', 'yt:hall'])
        self.assertEqual([c.get('small') for c in cands], [None, 270, None])
        self.assertIn('SMALL GIF (270 lines): only when no video here shows the moment', broll._quality(cands[1], {}))
        big = self.sheet({**self.GIF, 'q': {'height': 480}}, self.CLIP)
        self.assertEqual([c['asset'] for c in big], ['giphy:g1', 'yt:v1'])                  # a good one: as before
        self.assertNotIn('small', big[0])
        self.assertNotIn('small', self.sheet(self.GIF, self.CLIP, given=['giphy:g1'])[0])   # his own link: as he gave it
        with mock.patch('editkaro.assets.height_of', return_value=360):                     # a page's GIF: measured
            self.assertEqual(self.sheet({**self.GIF, 'q': None}, self.CLIP)[1]['small'], 360)

    def say(self, cands, it=None, **pick):
        return broll.verdict({'id': 'P1', 'dur': 2.0, **(it or {})}, {'candidates': cands},
                             {'picks': [{'item': 'P1', 'sure': True, **pick}], 'quick_check': {'ok': [], 'reject': []}})

    def test_never_full_screen_while_a_video_is_there(self):
        cands = self.sheet(self.GIF, self.CLIP)
        v = self.say(cands, pick='C2')
        self.assertEqual((v['state'], v['cand']['asset'], v['small_gif']), ('unsure', 'giphy:g1', True))
        self.assertIn("a small GIF (270 lines) can't fill the screen while a video is there (C1)", v['why'])
        self.assertEqual(self.say(cands, pick='C1')['state'], 'pick')
        self.assertEqual(self.say(cands, pick='C2', no_video='C1 shows him from behind')['state'], 'pick')
        self.assertEqual(self.say(cands, pick='C2', no_video=' ')['state'], 'unsure')       # an empty reason is none

    def test_where_it_may_stay(self):
        cands = self.sheet(self.GIF, self.CLIP)
        self.assertEqual(self.say(cands, {'layout': 'corner', 'asked': True}, pick='C2')['state'], 'pick')
        self.assertEqual(self.say(cands, {'layout': 'ring'}, pick='C2')['state'], 'pick')
        self.assertEqual(self.say(cands, pick='C2', by='you')['state'], 'pick')              # he chose it in the studio
        for others in ((self.PHOTO,), (self.HALL,), ({**self.CLIP, 'whole': True},), ()):   # no video of it: the GIF goes in
            cands = self.sheet(self.GIF, *others)
            gif = next(c['c'] for c in cands if c.get('small'))
            self.assertEqual(self.say(cands, pick=gif)['state'], 'pick', others)
        cands = self.sheet(self.GIF, self.PHOTO, self.PHOTO, self.PHOTO, self.CLIP)          # a video the judge never saw
        gif = next(c['c'] for c in cands if c.get('small'))
        self.assertEqual(self.say(cands, pick=gif)['state'], 'pick')
        old = [{**self.GIF, 'c': 'C1'}, {**self.CLIP, 'c': 'C2'}]                            # an edit searched before this
        self.assertEqual(self.say(old, pick='C1')['state'], 'pick')

    def test_placing_leaves_a_purple_card_and_says_what_to_do(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = project(d, [item('P1', 'L2', 'Hanuman')])
            (pdir / 'broll' / 'finds.json').write_text(json.dumps({'P1': {
                'status': 'weak', 'tried': [], 'candidates': self.sheet(self.GIF, self.CLIP)}}), encoding='utf-8')
            (pdir / 'broll' / 'judge-01.json').write_text(json.dumps({'picks': [
                {'item': 'P1', 'pick': 'C2', 'sure': True, 'why': 'his leap'}]}), encoding='utf-8')
            out = io.StringIO()
            with mock.patch('editkaro.assets.library', return_value=Path(d) / 'lib'), \
                    mock.patch('editkaro.broll.settings', return_value={'style': 'none-such'}), redirect_stdout(out):
                tl = broll.place(pdir)
            self.assertEqual(tl['tracks']['V2'], [])
            self.assertEqual([(m['id'], m['color']) for m in tl['markers'] if m.get('by') == 'broll'], [('P1', 'purple')])
            self.assertIn("NOTE P1: a small GIF (270 lines) can't fill the screen while a video is there (C1)", out.getvalue())
            self.assertIn('broll/judge-NN.json: the video, or "no_video"', out.getvalue())
            self.assertIn('a small GIF (270 lines)', (pdir / 'todo.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
