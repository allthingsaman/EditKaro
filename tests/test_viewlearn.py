"""EK-035: what he changed about who is on screen, found in his finished Resolve timeline. Made-up edits (a tutorial, a podcast of Ram and
Sita, a gaming video) whose changes are known: each is told once, with its time and its reason; what he didn't change is never told, also
not after a cut in between, for a moment that plays twice, or without EditKaro's own timeline.

    python run.py test
"""
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('EDITKARO_NO_RESOLVE_INSTALL', '1')

from editkaro import assets, export, learn, library, rulefacts, sidebyside, studio, viewlearn  # noqa: E402

FPS, START, W, H = 30, 108000, 1920, 1080
CAM = {'width': W, 'height': H}
FACE = (0.5, 0.4, 0.3)
WEBCAM = {'x': 1584, 'y': 382, 'w': 318, 'h': 318, 'shape': 'circle'}


# ---------------------------------------------------------------- the made-up edits

def pieces(rows, media='m1'):
    """V1 from [(second of the recording, frames)]."""
    out, f = [], 0
    for s, n in rows:
        out.append({'media': media, 'src_in': s, 'src_out': round(s + n / FPS, 6), 'rec_f': f, 'len_f': n, 'rec_in': f / FPS, 'rec_range': [s, s + n / FPS]})
        f += n
    return out


def blank(d, v1):
    n = v1[-1]['rec_f'] + v1[-1]['len_f']
    return {'version': 1, 'fps': f'{FPS}/1', 'width': W, 'height': H, 'frames': n, 'duration': n / FPS, 'markers': [], 'transitions': [], 'zooms': [],
            'media': {'m1': {'path': str(d / 'camera.mp4'), 'kind': 'raw', 'fps': f'{FPS}/1', 'duration': 900.0, 'edit_copy': None, **CAM}},
            'tracks': {'V1': v1, 'A1': copy.deepcopy(v1), 'V2': [], 'V3': [], 'V4': [], 'V5': [], 'V6': [], 'A2': [], 'A3': []}}


def two(d, rows, kind='podcast', cut=((0.0, 60 * FPS),), names=('Ram', 'Sita')):
    """Two recordings with EditKaro's views [(first second, view, why, corner)] of the clean video."""
    t = blank(d, pieces(cut))
    t['media']['o1'] = {'path': str(d / 'beside.mp4'), 'kind': 'beside', 'fps': f'{FPS}/1', 'duration': 900.0, 'edit_copy': None, **CAM}
    edges = [int(r[0] * FPS) for r in rows] + [t['frames']]
    views = [{'f0': a, 'f1': b, 'view': r[1], 'why': r[2], 'id': f'W{k}', **({'corner': r[3]} if len(r) > 3 else {})}
             for k, (r, a, b) in enumerate(zip(rows, edges, edges[1:]), 1)]
    t['together'] = {'kind': kind, 'shift': 0.0, 'speed': 1.0, 'names': list(names), 'views': views, 'closer': [], 'private': []}
    o1, o2 = [], []
    for it in t['tracks']['V1']:
        for v in views:
            a, b = max(it['rec_f'], v['f0']), min(it['rec_f'] + it['len_f'], v['f1'])
            if b <= a:
                continue
            s = it['src_in'] + (a - it['rec_f']) / FPS
            base = {'src_in': s, 'src_out': s + (b - a) / FPS, 'rec_f': a, 'len_f': b - a, 'rec_in': a / FPS}
            both = v['view'] == 'both'
            o1.append({**base, 'media': 'o1', 'enabled': v['view'] != 'first',
                       **({'layout': 'half', 'box': sidebyside.half_box(FACE, CAM, W, H, 'right')} if both else {})})
            if both or kind == 'tutorial':
                box = sidebyside.half_box(FACE, CAM, W, H, 'left') if both else sidebyside.corner_box(FACE, CAM, W, H, v.get('corner') or 'bottom right')
                o2.append({**base, 'media': 'm1', 'enabled': v['view'] in ('both', 'corner'), 'layout': 'half' if both else 'corner', 'box': box})
    t['tracks'].update(O1=o1, O2=o2, OA=[{**copy.deepcopy(x), 'enabled': False} for x in o1])
    return t


def game(d, faces, cut=((0.0, 600 * FPS),), opening=None):
    """A gaming video whose face views are [(id, first second, seconds, movement or 'large', why)] of the clean video."""
    t = blank(d, pieces(cut))
    t['gaming'] = {'webcam': dict(WEBCAM)}
    folder = d / 'polish' / 'views'
    for fid, a, s, move, why in faces:
        f0, n = int(a * FPS), int(round(s * FPS))
        base = {'src_in': 0.0, 'src_out': n / FPS, 'rec_f': f0, 'len_f': n, 'view': fid, 'id': fid}
        if move == 'large':
            t['media'][f'view-{fid}-behind'] = {'path': str(folder / f'{fid}-behind.mp4'), 'kind': 'asset', 'fps': f'{FPS}/1', 'duration': s}
            t['media'][f'view-{fid}'] = {'path': str(folder / fid / 'frames-0a1b.mov'), 'kind': 'video', 'fps': f'{FPS}/1', 'duration': s,
                                         'frames_pattern': str(folder / fid / 'frames-0a1b' / 'f_%04d.png'), 'frames_first': 1, 'frames_last': n}
            t['tracks']['V2'].append({**base, 'media': f'view-{fid}-behind', 'layout': 'full', 'overlay': True, 'label': f'{fid} behind your face'})
            t['tracks']['V5'].append({**base, 'media': f'view-{fid}', 'kind': 'view', 'why': why, 'label': f'{fid} your face large'})
        else:
            t['media'][f'view-{fid}'] = {'path': str(folder / f'{fid}-{move}.mp4'), 'kind': 'asset', 'fps': f'{FPS}/1', 'duration': s}
            t['tracks']['V2'].append({**base, 'media': f'view-{fid}', 'layout': 'full', 'overlay': True, 'move': move, 'why': why,
                                      'label': f'{fid} your face large ({move})'})
    if opening:
        f0, f1 = (int(x * FPS) for x in opening)
        t['cold_open'] = {'f0': f0, 'f1': f1, 'len_f': f1 - f0, 'parts': [{'f0': f0, 'f1': f1, 'len_f': f1 - f0}], 'applied': True}
    return t


class Hands:
    """His work in Resolve on a copy of EditKaro's timeline: the clips as [track, clip]."""

    def __init__(self, plan):
        self.clips = []
        for c in plan['clips']:
            props = {'ZoomX': 1.0, 'ZoomY': 1.0, 'Pan': 0.0, 'Tilt': 0.0, 'Opacity': 100.0, 'CropLeft': 0.0, 'CropRight': 0.0, 'CropTop': 0.0, 'CropBottom': 0.0}
            props.update(c.get('transform') or {})
            props.update(c.get('crop') or {})
            path = c['path']
            if c.get('sequence'):                       # (as Resolve names a row of pictures)
                path = str(Path(c['sequence']['path']).with_name(f"f_[0001-{c['sequence']['last']:04d}].png"))
            self.clips.append([(c['track_kind'], c['track']), {
                'name': c['name'], 'start': START + c['record'], 'duration': c['frames'], 'src_start': c['start'], 'path': path, 'fps': FPS,
                'props': props, 'enabled': not c.get('off')}])
        self.off_tracks = set()

    def copy(self):
        return copy.deepcopy(self)

    def at(self, track, second):
        """The clip of a video track at a second."""
        f = START + int(second * FPS)
        return next(c for (kind, n), c in self.clips if kind == 'video' and n == track and c['start'] <= f < c['start'] + c['duration'])

    def drop(self, clip):
        self.clips = [x for x in self.clips if x[1] is not clip]

    def split(self, second):
        """The razor through every track."""
        f, more = START + int(round(second * FPS)), []
        for tr, c in self.clips:
            n = f - c['start']
            if 0 < n < c['duration']:
                more.append([tr, {**copy.deepcopy(c), 'start': f, 'duration': c['duration'] - n, 'src_start': c['src_start'] + n}])
                c['duration'] = n
        self.clips += more
        return self

    def cut(self, a, b):
        """The seconds a-b out of the video, everything after moves up."""
        self.split(a).split(b)
        x, y = START + int(round(a * FPS)), START + int(round(b * FPS))
        self.clips = [c for c in self.clips if not x <= c[1]['start'] < y]
        for _, c in self.clips:
            c['start'] -= y - x if c['start'] >= y else 0
        return self

    def put(self, track, clip, second=None, seconds=None, **more):
        """A copy of a clip on another track."""
        new = {**copy.deepcopy(clip), **more}
        if second is not None:
            f = START + int(second * FPS)
            new.update(src_start=new['src_start'] + f - new['start'], start=f)
        if seconds:
            new['duration'] = int(round(seconds * FPS))
        self.clips.append([('video', track), new])
        return new

    def timeline(self, name, role):
        rows = {}
        for tr, c in self.clips:
            rows.setdefault(tr, []).append({**c, 'end': c['start'] + c['duration'], 'left': c['src_start']})
        return {'name': name, 'role': role, 'start': START, 'end': START + 40000, 'fps': str(FPS), 'markers': [],
                'tracks': [{'kind': k, 'index': n, 'enabled': (k, n) not in self.off_tracks, 'items': sorted(v, key=lambda c: c['start'])}
                           for (k, n), v in sorted(rows.items())]}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        self.pdir = self.root / 'ayodhya'
        for sub in ('transcript', 'resolve'):
            (self.pdir / sub).mkdir(parents=True)
        for p in (mock.patch('editkaro.common.CACHE', self.root / 'cache'), mock.patch.object(studio, 'RULES', self.root / 'rules.md'),
                  mock.patch.object(viewlearn, 'noticed', lambda *_: self.noticed)):
            p.start()
            self.addCleanup(p.stop)
        self.noticed = []

    def edit(self, t):
        """EditKaro's timeline as it stands in Resolve."""
        words, k = [], 0
        while k * 0.5 < 700:
            words.append({'w': f'w{k}', 's': k * 0.5, 'e': k * 0.5 + 0.4, 'p': 0.9, 'part': 0})
            k += 1
        with mock.patch.object(export, 'has_sound', return_value=False):
            from editkaro.timeline import with_cold_open
            plan = export.resolve_plan(with_cold_open(t), 'ayodhya (EditKaro)', False)
        plan['project'] = 'ayodhya'
        for name, x in (('timeline.json', t), ('transcript/words.json', words), ('transcript/sentences.json', []), ('removals.json', []),
                        ('resolve/edit.json', plan), ('project.json', {'name': 'ayodhya', 'sources': [{'path': t['media']['m1']['path'], 'offset': 0.0, 'duration': 900.0}]})):
            (self.pdir / name).write_text(json.dumps(x), encoding='utf-8')
        self.v0 = Hands(plan)
        return self.v0.copy()

    def learned(self, mine, v0=True):
        """learn's result for his timeline."""
        tls = [mine.timeline('v1 my edit', 'v1')] + ([self.v0.timeline("v0 EditKaro - don't touch", 'v0')] if v0 else [])
        f = self.root / 'saved.setting'
        f.write_text(export.to_lua({'editkaro': 1, 'kind': 'snapshot', 'made': '2026-12-26T10:00:00', 'project': 'ayodhya', 'timelines': tls}) + '\n', encoding='utf-8')
        self.doc = learn.learn(self.pdir, snapshot=str(f), quiet=True)
        self.text = (self.pdir / 'learn' / 'learn.txt').read_text(encoding='utf-8')
        return self.doc['views']

    def quiet(self, *but):
        """Nothing else is said to have changed."""
        d = self.doc
        got = {'back': d['cut']['back'], 'more': d['cut']['more'], 'clips': d['clips'], 'yours': d['yours'], 'zooms': [z for z in d['zooms'] if z['change']]}
        self.assertEqual({k: v for k, v in got.items() if v and k not in but}, {})


TALK = [(0, 'both', 'the start: both of them'), (4, 'first', 'Ram talks'), (14, 'second', 'Sita talks'), (24, 'both', 'both laugh'), (28, 'first', 'Ram talks'),
        (40, 'second', 'Sita laughs while Ram talks'), (43, 'first', 'Ram talks'), (52, 'second', 'Sita talks')]
LESSON = [(0, 'first', 'the opening'), (6, 'corner', 'you say "click"', 'bottom right'), (20, 'first', 'a joke'), (26, 'corner', 'something happens on the screen', 'bottom right'),
          (44, 'second', 'something happens on the screen; no corner is free'), (50, 'first', 'the goodbye')]


class APodcast(Base):
    def setUp(self):
        super().setUp()
        self.mine = self.edit(two(self.pdir, TALK))

    def test_nothing_changed_nothing_told(self):
        self.assertEqual(self.learned(self.mine), [])
        self.assertIn('nothing to learn', self.text)
        self.quiet()

    def test_the_other_one_while_she_listens(self):
        """He switches the second one on (D) for three seconds inside what Ram says."""
        self.mine.split(32).split(35)
        self.mine.at(2, 33)['enabled'] = True
        got = self.learned(self.mine)
        self.assertEqual([(r['at'], r['seconds'], r['was'], r['now'], r['id'], r['finding'], r['detail']) for r in got],
                         [(32.0, 3.0, 'first', 'second', 'W5', 'wrong_view', 'listener:more')])
        self.assertIn('Who is on screen (you changed 1 place)\n- 0:32 Sita is shown while listening. EditKaro had shown Ram, who talks.', self.text)
        self.quiet()

    def test_deleted_and_a_cut_in_between(self):
        """Two changes and 8 seconds taken out before them: each once, at its time in his edit."""
        self.mine.drop(self.mine.at(2, 41))              # the look at the listener
        self.mine.at(2, 25)['enabled'] = self.mine.at(3, 25)['enabled'] = False      # not side by side while they laugh
        self.mine.cut(16, 22)
        got = self.learned(self.mine)
        self.assertEqual([(r['at'], r['was'], r['now'], r['detail']) for r in got],
                         [(18.0, 'both', 'first', 'both:laugh'), (34.0, 'second', 'first', 'listener:less')])
        self.assertIn('Ram is shown. EditKaro had shown Ram and Sita side by side: both laugh', self.text)
        self.assertIn('Ram is shown. EditKaro had shown Sita: Sita laughs while Ram talks', self.text)
        self.assertEqual([(s['a'], s['b']) for s in self.doc['cut']['more']], [(16.0, 22.0)])
        self.quiet('more')

    def test_a_whole_track_off(self):
        self.mine.off_tracks.add(('video', 2))
        got = self.learned(self.mine)
        self.assertEqual([(r['id'], r['now']) for r in got], [('W1', 'first'), ('W3', 'first'), ('W4', 'first'), ('W6', 'first'), ('W8', 'first')])
        self.quiet()

    def test_his_picture_deleted_under_hers(self):
        """V1 taken away where it isn't seen: nothing changed for a viewer, and no word was cut."""
        self.mine.split(14).split(24)
        self.mine.drop(self.mine.at(1, 18))
        self.assertEqual(self.learned(self.mine), [])
        self.quiet()

    def test_a_view_that_only_stays_longer(self):
        """Sita's look at 40 stays until 46: told, and she was there for three seconds only: he wants views to stay."""
        self.mine.split(46)
        self.mine.at(2, 44)['enabled'] = True
        got = self.learned(self.mine)
        self.assertEqual([(r['kind'], r['at'], r['seconds'], r['detail'], r['value']) for r in got], [('view longer', 43.0, 3.0, 'longer', 6.0)])
        self.assertIn('Sita stays 3 seconds longer', self.text)

    def test_side_by_side_made_whole(self):
        """One half switched off and the other made full: one change, not two."""
        self.mine.at(3, 25)['enabled'] = False
        self.mine.at(2, 25)['props'].update(ZoomX=1.0, ZoomY=1.0, Pan=0.0, Tilt=0.0, CropLeft=0.0, CropRight=0.0, CropTop=0.0, CropBottom=0.0)
        got = self.learned(self.mine)
        self.assertEqual([(r['id'], r['was'], r['now'], r['detail']) for r in got], [('W4', 'both', 'second', 'both:laugh')])

    def test_under_his_b_roll_nothing_is_told(self):
        self.mine.at(2, 41)['enabled'] = False
        self.mine.put(5, self.mine.at(1, 5), 39, 6, path=str(self.root / 'lanka.mp4'), name='lanka.mp4', src_start=0)
        self.assertEqual(self.learned(self.mine), [])
        self.assertEqual([y['what'] for y in self.doc['yours']], ['lanka.mp4'])

    def test_a_compound_clip_is_no_wish(self):
        """What a compound clip shows nobody can read: said so, never learned."""
        self.mine.put(6, self.mine.at(1, 5), 30, 5, path=None, name='Compound Clip 1', nested=True)
        got = self.learned(self.mine)
        self.assertEqual([(r['kind'], r['at'], r.get('finding')) for r in got], [('else', 30.0, None)])
        self.assertIn('0:30 something else is on the screen', self.text)
        self.quiet()

    def test_without_editkaros_timeline(self):
        """The Resolve files stand in: the views that were switched off there are off."""
        self.assertEqual(self.learned(self.mine, v0=False), [])
        self.mine.at(2, 41)['enabled'] = False
        self.assertEqual([r['detail'] for r in self.learned(self.mine, v0=False)], ['listener:less'])

    def test_a_second_recording_in_two_files(self):
        """Her camera stopped and started again: two files, each with its own clock, and the change is still told at its moment."""
        t = two(self.pdir, TALK)
        t['media']['o2'] = {**t['media']['o1'], 'path': str(self.pdir / 'beside-2.mp4')}
        for it in t['tracks']['O1']:
            if it['rec_f'] >= 40 * FPS:
                it.update(media='o2', src_in=it['src_in'] - 35.0, src_out=it['src_out'] - 35.0)
        for key in ('shift', 'speed'):
            t['together'].pop(key)
        mine = self.edit(t)
        self.assertEqual(self.learned(mine), [])
        mine.cut(5, 8)
        mine.at(2, 38)['enabled'] = False
        got = self.learned(mine)
        self.assertEqual([(r['at'], r['id'], r['was'], r['now'], r['detail']) for r in got], [(37.0, 'W6', 'second', 'first', 'listener:less')])
        self.quiet('more')

    def test_the_way_back(self):
        from editkaro.common import settings
        self.mine.at(2, 41)['enabled'] = False
        with mock.patch.object(viewlearn, 'settings', return_value={**settings(), 'learn_views': False}):
            self.assertEqual(self.learned(self.mine), [])
        self.assertIn('which of the two is shown is not compared', self.text)
        self.quiet()


class ATutorial(Base):
    def setUp(self):
        super().setUp()
        self.mine = self.edit(two(self.pdir, LESSON, 'tutorial'))

    def test_the_small_picture_in_another_corner(self):
        """The corner of one stretch, the size of another; what is not touched stays untold."""
        self.assertEqual(self.learned(self.mine), [])
        c = self.mine.at(3, 10)
        c['props'].update(Pan=-c['props']['Pan'], Tilt=-c['props']['Tilt'])
        got = self.learned(self.mine)
        self.assertEqual([(r['kind'], r['at'], r['finding'], r['detail']) for r in got], [('corner moved', 6.0, 'covers_work', 'corner:top left')])
        self.assertIn('- 0:06 your small picture is now top left. It was bottom right.', self.text)
        big = self.mine.at(3, 30)
        box = export.box_transform(sidebyside.corner_box(FACE, CAM, W, H, 'bottom right', 0.45), W, H)
        big['props'].update(box)
        got = self.learned(self.mine)
        self.assertEqual([r['detail'] for r in got], ['corner:top left', 'corner:bigger'])
        self.assertAlmostEqual(got[1]['value'], 0.45, places=2)

    def test_the_screen_alone_and_his_face(self):
        self.mine.at(3, 30)['enabled'] = False            # no small picture there
        self.mine.at(2, 22)['enabled'] = self.mine.at(3, 22)['enabled'] = True         # the screen instead of his joke
        self.mine.split(46).split(49)
        self.mine.at(2, 47)['props']['Opacity'] = 0       # his face, though he works on the screen
        got = self.learned(self.mine)
        self.assertEqual([(r['id'], r['was'], r['now'], r['finding'], r['detail']) for r in got],
                         [('W3', 'first', 'corner', 'wrong_view', 'face:joke'), ('W4', 'corner', 'second', 'covers_work', 'corner:none'),
                          ('W5', 'second', 'first', 'wrong_view', 'screen:works')])
        self.assertIn('your screen alone is shown. EditKaro had shown your screen, you small in the corner', self.text)
        self.quiet()

    def test_the_camera_was_off_for_a_while(self):
        """EK-036: from 0:44 to 0:50 only the screen was running: that stretch is a piece of the edit itself, and learned from like any other."""
        t = two(self.pdir, LESSON, 'tutorial', cut=((0.0, 44 * FPS), (44.0, 6 * FPS), (50.0, 10 * FPS)))
        t['media']['m2'] = {**t['media']['o1'], 'kind': 'raw', 'side': 'second'}
        for tr in ('V1', 'A1'):
            t['tracks'][tr][1].update(media='m2', src_in=54.0, src_out=60.0)              # (the screen had started 10 seconds earlier)
        t['tracks']['O2'] = [x for x in t['tracks']['O2'] if x['rec_f'] != 44 * FPS]
        for it in t['tracks']['O1'] + t['tracks']['OA']:
            it.update(src_in=it['src_in'] + 10.0, src_out=it['src_out'] + 10.0)
        mine = self.edit(t)
        f = self.pdir / 'project.json'
        cam, screen = t['media']['m1']['path'], t['media']['m2']['path']
        f.write_text(json.dumps({'name': 'ayodhya', 'sources': [
            {'path': cam, 'offset': 0.0, 'duration': 44.0}, {'path': screen, 'offset': 44.0, 'in': 54.0, 'duration': 6.0, 'side': 'second'},
            {'path': cam, 'offset': 50.0, 'in': 50.0, 'duration': 800.0}]}), encoding='utf-8')
        self.assertEqual(self.learned(mine), [])
        self.quiet()
        self.assertIn('nothing to learn', self.text)
        mine.cut(46, 48)                                  # two seconds of it out, and one view changed after it
        mine.at(3, 30)['enabled'] = False
        got = self.learned(mine)
        self.assertEqual([(r['id'], r['was'], r['now'], r['detail']) for r in got], [('W4', 'corner', 'second', 'corner:none')])
        self.assertEqual([(round(r['a'], 1), round(r['b'], 1)) for r in self.doc['cut']['more']], [(46.0, 48.0)])
        self.quiet('more')

    def test_a_blurred_place_he_uncovered(self):
        """He puts the screen's own file over EditKaro's blurred one: a warning before he uploads, nothing to learn."""
        t = two(self.pdir, LESSON, 'tutorial')
        blurred = str(self.pdir / 'alongside' / 'closer' / 'ab12.mp4')
        it = next(x for x in t['tracks']['O1'] if x['rec_f'] == 26 * FPS)
        it['closer'] = {'hide': [[30.0, 34.0, [0.1, 0.1, 0.3, 0.2]]]}
        it['picture'] = {'path': blurred, 'from': it['src_in'], 'fps': f'{FPS}/1', 'duration': 18.1}
        t['together']['private'] = [{'id': 'E1', 'kind': 'email', 'text': 'si...@ayodhya.in', 'f0': 30 * FPS, 'f1': 34 * FPS, 'blurred': True}]
        mine = self.edit(t)
        self.assertEqual(self.learned(mine), [])                             # the blurred file itself is the screen, nothing changed
        c = mine.at(2, 30)
        self.assertTrue(c['path'].endswith('ab12.mp4'))
        c.update(path=t['media']['o1']['path'], src_start=26 * FPS)
        got = self.learned(mine)
        self.assertEqual([(r['kind'], r['id'], r.get('finding')) for r in got], [('uncovered', 'E1', None)])
        self.assertIn('! 0:30 an e-mail address on your screen (E1) can be read there', self.text)
        self.assertNotIn('si...@', self.text)


SMILES = [('F01', 100, 2, 'glide', 'a smile'), ('F02', 200, 2.2, 'jump', 'a shock'), ('F03', 300, 2, 'glide', 'you laugh'), ('F04', 400, 2, 'large', 'you laugh')]


class AGame(Base):
    def setUp(self):
        super().setUp()
        self.mine = self.edit(game(self.pdir, SMILES))

    def test_nothing_changed_nothing_told(self):
        self.assertEqual(self.learned(self.mine), [])
        self.assertIn('nothing to learn', self.text)

    def test_deleted_switched_off_and_shorter(self):
        """Each once: also the big one, whose two clips he deletes."""
        self.mine.drop(self.mine.at(2, 101))
        self.mine.at(2, 301)['enabled'] = False
        self.mine.at(2, 201)['duration'] = int(1.2 * FPS)
        self.mine.drop(self.mine.at(5, 401))
        self.mine.drop(self.mine.at(2, 401))
        self.mine.cut(20, 50)
        got = self.learned(self.mine)
        self.assertEqual([(r['at'], r['id'], r['kind'], r['finding'], r['detail']) for r in got],
                         [(70.0, 'F01', 'face gone', 'made_up_reaction', 'smile'), (170.0, 'F02', 'face shorter', 'reaction_length', 'shorter'),
                          (270.0, 'F03', 'face gone', 'made_up_reaction', 'laugh'), (370.0, 'F04', 'face gone', 'made_up_reaction', 'laugh')])
        self.assertEqual(got[1]['value'], 1.2)
        self.assertIn('- 1:10 your face stays small. EditKaro had made it large for a smile.', self.text)
        self.assertIn('- 6:10 your face stays small. Again for a laugh.', self.text)
        self.assertNotIn('large pictures of your face', self.text)            # the old line and its rule are gone
        self.assertEqual(self.doc['proposals'], [])
        self.quiet('more')

    def test_a_cut_through_it_is_no_change(self):
        """He cuts the words with the face, or a piece out of its middle: that is the cut, not the picture."""
        self.mine.cut(99, 103).cut(196.5, 197.5)
        self.assertEqual(self.learned(self.mine), [])

    def test_longer_moved_and_bigger(self):
        c = self.mine.at(2, 101)
        c['duration'] += int(1.5 * FPS)
        self.mine.at(2, 201)['start'] += FPS
        self.mine.at(5, 401)['props'].update(ZoomX=1.3, ZoomY=1.3)
        got = self.learned(self.mine)
        self.assertEqual([(r['id'], r['kind'], r.get('detail'), r['now']) for r in got],
                         [('F01', 'face longer', 'longer', 3.5), ('F02', 'face moved', None, 1.0), ('F04', 'face placed', None, 'bigger')])
        self.assertIn('your face stays large 3.5 seconds, not 2 seconds (a smile)', self.text)

    def closer(self, second, seconds):
        """V1 cut there and zoomed onto the webcam."""
        self.mine.split(second).split(second + seconds)
        c = self.mine.at(1, second + 0.1)
        x, y = (WEBCAM['x'] + 159) / W - 0.5, (WEBCAM['y'] + 159) / H - 0.5
        c['props'].update(ZoomX=2.0, ZoomY=2.0, Pan=-W * 0.5, Tilt=round(y * 2 * H, 1))
        self.assertGreater(x, 0.3)
        return c

    def test_his_own_large_face(self):
        """V1 closer to the webcam: what EditKaro had noticed there is the reason, else that it noticed nothing."""
        self.noticed = [('F07', 150.2, 151.0, 'shock'), ('M03', 349.0, 349.6, 'smile')]
        self.closer(150, 2)
        self.closer(350, 3)
        self.closer(500, 2)
        got = self.learned(self.mine)
        self.assertEqual([(r['at'], r['seconds'], r['id'], r['finding'], r['detail']) for r in got],
                         [(150.0, 2.0, 'F07', 'missed_reaction', 'shock'), (350.0, 3.0, 'M03', 'missed_reaction', 'smile'),
                          (500.0, 2.0, 'own@500', 'missed_reaction', 'nothing')])
        self.assertIn('- 2:30 your face is large, 2 seconds. EditKaro had left it small: a shock.', self.text)
        self.assertIn('nothing noticed there', self.text)
        self.quiet()                                                          # (not a zoom as well)

    def test_a_closer_game_is_no_large_face(self):
        self.mine.split(150).split(152)
        self.mine.at(1, 151)['props'].update(ZoomX=2.0, ZoomY=2.0, Pan=300.0, Tilt=0.0)
        self.assertEqual(self.learned(self.mine), [])

    def test_another_way_to_his_face(self):
        """EditKaro's clip off, his own cut to the webcam in its place: another movement, not a face taken out."""
        self.mine.at(2, 301)['enabled'] = False
        self.closer(300, 2)
        got = self.learned(self.mine)
        self.assertEqual([(r['kind'], r['id'], r['finding'], r['detail']) for r in got], [('face another way', 'F03', 'reaction_move', 'laugh:jump')])
        self.assertIn('your face gets large your own way. EditKaro had let the picture glide to it (a laugh)', self.text)

    def test_the_webcam_cut_out_on_a_track_of_his_own(self):
        c = self.mine.put(7, self.mine.at(1, 1), 450, 2)
        s, x, y = 2.6, (WEBCAM['x'] + 159) / W, (WEBCAM['y'] + 159) / H
        c['props'].update(ZoomX=s, ZoomY=s, Pan=-(x - 0.5) * s * W, Tilt=(y - 0.5) * s * H, CropLeft=WEBCAM['x'], CropRight=W - WEBCAM['x'] - 318,
                          CropTop=WEBCAM['y'], CropBottom=H - WEBCAM['y'] - 318)
        got = self.learned(self.mine)
        self.assertEqual([(r['at'], r['kind'], r['detail']) for r in got], [(450.0, 'face added', 'nothing')])
        self.quiet()

    def test_what_he_had_asked_for_teaches_nothing(self):
        mine = self.edit(game(self.pdir, [('F01', 100, 2, 'glide', 'you asked for it')]))
        mine.drop(mine.at(2, 101))
        got = self.learned(mine)
        self.assertEqual([(r['kind'], r.get('finding')) for r in got], [('face gone', None)])
        self.assertIn('You had asked for it large', self.text)


class TheOpening(Base):
    """The same moment twice: in the opening and in its place."""

    def setUp(self):
        super().setUp()
        self.t = game(self.pdir, SMILES, opening=(198, 205))
        self.mine = self.edit(self.t)

    def test_nothing_changed(self):
        self.assertEqual(self.learned(self.mine), [])
        self.quiet()

    def test_taken_out_in_both_places_is_one_change(self):
        self.mine.drop(self.mine.at(2, 3))
        self.mine.drop(self.mine.at(2, 208))
        got = self.learned(self.mine)
        self.assertEqual([(r['at'], r['id'], r['detail']) for r in got], [(207.0, 'F02', 'shock')])

    def test_only_in_the_opening(self):
        self.mine.drop(self.mine.at(2, 3))
        got = self.learned(self.mine)
        self.assertEqual([(r['at'], r['id'], r.get('finding')) for r in got], [(2.0, 'F02', None)])
        self.assertIn('your face stays small in the opening', self.text)

    def test_the_opening_taken_out(self):
        self.mine.cut(0, 7)
        self.assertEqual(self.learned(self.mine), [])

    def test_a_black_and_white_opening(self):
        """The teaser's copies are other files: still his recording and still his face, nothing of his own."""
        t = json.loads((self.pdir / 'timeline.json').read_text(encoding='utf-8'))
        plan = json.loads((self.pdir / 'resolve' / 'edit.json').read_text(encoding='utf-8'))
        for c in plan['clips']:
            if c['record'] < 7 * FPS and c['track_kind'] == 'video':
                c.update(path=str(self.pdir / 'resolve' / 'teaser' / f"bw-{c['track']}.mp4"), start=0)
        self.assertTrue(t['cold_open'])
        (self.pdir / 'resolve' / 'edit.json').write_text(json.dumps(plan), encoding='utf-8')
        self.v0 = Hands(plan)
        mine = self.v0.copy()
        self.assertEqual(self.learned(mine), [])
        self.quiet()
        mine.drop(mine.at(2, 3))
        self.assertEqual([(r['at'], r['id']) for r in self.learned(mine)], [(2.0, 'F02')])



class TheNextVideo(Base):
    """The whole way: what he changed in one edit, the offer, his yes, and the next video of that kind."""

    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(assets, 'library', lambda: self.root / 'lib'), mock.patch.object(assets, 'CACHE', self.root),
                  mock.patch.object(library, 'settings', lambda: {})):
            p.start()
            self.addCleanup(p.stop)

    def about(self, genre, name='ayodhya', created='2026-12-01T10:00:00'):
        """A video's own folder, of this kind, begun then."""
        f = self.root / name / 'project.json'
        f.parent.mkdir(exist_ok=True)
        old = json.loads(f.read_text(encoding='utf-8')) if f.is_file() else {'name': name}
        f.write_text(json.dumps({**old, 'genre': genre, 'created': created}), encoding='utf-8')
        return f.parent

    def offered(self):
        return [o['text'] for o in rulefacts.offers()[0]]

    def test_a_gaming_video(self):
        from tests import test_face_moves as made
        mine = self.edit(game(self.pdir, [('M01', 100, 2, 'glide', 'a smile'), ('M02', 200, 2, 'glide', 'a smile'), ('M04', 300, 2, 'glide', 'a smile'),
                                          ('F01', 400, 2, 'glide', 'you laugh')]))
        self.about('gaming')
        for s in (101, 201):
            mine.drop(mine.at(2, s))
        self.assertEqual(len(self.learned(mine)), 2)
        self.assertEqual(self.offered(), [])                                 # two places: nothing yet
        mine.drop(mine.at(2, 301))
        self.learned(mine)
        self.learned(mine)                                                   # (compared again: still three places)
        self.assertEqual(self.offered(), ["Don't make my face large for a small smile, in gaming videos"])
        after = self.about('gaming', 'lanka', '2999-01-01T10:00:00')
        smiles = [made.look(50.0 + k / 8, happy=0.9) for k in range(8)]
        with mock.patch.object(made.gv, 'moves', lambda *_: True):
            def ms():
                rules = rulefacts.view_rules(after)
                with mock.patch.object(rulefacts, 'view_rules', return_value=rules):
                    return made.moments([made.react(10.0, 11.0)], samples=smiles)
            before = ms()
            self.assertEqual([(m['id'], m['why'], m.get('maybe', False)) for m in before], [('F01', '', False), ('M01', '', True)])
            n = rulefacts.accept('1')
            laugh, smile = ms()
            self.assertEqual((laugh['why'], smile['why']), ('', f'you want it so (your rule R{n})'))
            with mock.patch.object(made.gv, 'moments', lambda *_: [laugh, smile]), mock.patch.object(made.gv.gaming, 'happened', lambda *_: {'fails': []}):
                rows = [e[1] for e in made.gv.events(after, made.timeline())]
            self.assertIn(f'You smile (M01): your face stays small (your rule R{n})', rows)
            rulefacts.retire(n, 'back')
            self.assertEqual(ms(), before)

    def test_a_change_he_took_back_counts_no_more(self):
        mine = self.edit(game(self.pdir, [(f'M0{k}', 100 * k, 2, 'glide', 'a smile') for k in (1, 2, 3)]))
        self.about('gaming')
        kept = mine.copy()
        for s in (101, 201, 301):
            mine.drop(mine.at(2, s))
        self.learned(mine)
        self.assertEqual(len(self.offered()), 1)
        self.learned(kept)
        self.assertEqual(self.offered(), [])

    def test_a_podcast(self):
        """He takes "both" away where they laugh, three times: in the next podcast the one who talks stays on the screen."""
        from tests import test_views as made
        rows = [(0, 'first', 'Ram talks')]
        for k in range(3):
            rows += [(10 + 15 * k, 'both', 'both laugh'), (15 + 15 * k, 'first', 'Ram talks')]
        mine = self.edit(two(self.pdir, rows))
        self.about('podcast')
        for k in range(3):
            for track in (2, 3):                                             # (both halves off: the first camera whole under them)
                mine.at(track, 11 + 15 * k)['enabled'] = False
        got = self.learned(mine)
        self.assertEqual([(r['finding'], r['detail']) for r in got], [('wrong_view', 'both:laugh')] * 3)
        self.assertEqual(self.offered(), ['Not both of us side by side when both laugh, in podcast videos'])
        after = self.about('podcast', 'kishkindha', '2999-01-01T10:00:00')
        tl, _ = made.project([(0.0, 90 * 30)], 'podcast', names=['Ram', 'Sita'])
        base = [{'src_in': 0.0, 'rec_f': 0, 'len_f': 90 * 30}]

        def views():
            return made.wt.views([(0, 90, 1)], [(30, 34)], [(60, 63)], ((), ()), tl, ['Ram', 'Sita'], 30.0, base, rulefacts.view_rules(after))
        self.assertIn('both laugh', [c['why'] for c in views()])
        n = rulefacts.accept('1')
        now = views()
        self.assertNotIn('both laugh', [c['why'] for c in now])
        self.assertIn('both talk at once', [c['why'] for c in now])           # (only that one of its reasons)
        self.assertEqual(rulefacts.view_rules(after), {'both_off': {'laugh': f'R{n}'}})
        self.assertEqual(rulefacts.view_rules(self.about('tutorial', 'panchavati', '2999-01-01T10:00:00')), {})

    def test_said_after_the_comparison(self):
        import contextlib
        import io
        mine = self.edit(game(self.pdir, [(f'M0{k}', 100 * k, 2, 'glide', 'a smile') for k in (1, 2, 3)]))
        self.about('gaming')
        for want, s in (('never from one change', (101,)), ('1 rule to offer about who is on screen: python run.py learn --rules', (201, 301))):
            for x in s:
                mine.drop(mine.at(2, x))
            self.learned(mine)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                learn.learn(self.pdir, snapshot=str(self.root / 'saved.setting'))
            self.assertIn(want, out.getvalue())


if __name__ == '__main__':
    unittest.main()
