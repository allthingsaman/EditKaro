"""2.0.0, learning from his finished edit in Resolve: the file Resolve writes (read back exactly), the comparison of
his "v1" with EditKaro's "v0" on a made-up edit whose changes are known (the cut put back and cut more, a zoom taken
out, clips deleted, swapped, shorter and moved, titles he typed, his note), the rules offered only from patterns, the
history ("also in"), the test video kept aside (parked rules, nothing in the history), and the "save my edit" script
run by Resolve's own Lua against a stand-in Resolve."""
import copy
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
os.environ.setdefault('EDITKARO_NO_RESOLVE_INSTALL', '1')

from editkaro import export, learn, studio  # noqa: E402
from tests.test_polish import FUSCRIPT  # noqa: E402

FPS = 25
START = 86400                                   # Resolve's timelines start at 01:00:00:00

# what Resolve 21's bmd.writefile wrote on this computer (CRLF, tabs, ["end"], a gap in a list, 1e+21, Hindi as UTF-8)
BMD_TEXT = ('{\r\n\tkind = "snapshot",\r\n\tproject = "My \\"video\\" \\\\ x\\nnext line",\r\n\ttimelines = {\r\n\t\t{\r\n'
            '\t\t\tname = "v1 my edit",\r\n\t\t\tfps = "25",\r\n\t\t\tstart = 86400,\r\n\t\t\tmarkers = {\r\n\t\t\t},\r\n'
            '\t\t\ttracks = {\r\n\t\t\t\t{\r\n\t\t\t\t\tkind = "video",\r\n\t\t\t\t\titems = {\r\n\t\t\t\t\t\t{\r\n'
            '\t\t\t\t\t\t\tname = "a.mov",\r\n\t\t\t\t\t\t\tpath = "C:\\\\Users\\\\x\\\\हिंदी.mov",\r\n'
            '\t\t\t\t\t\t\tleft = 12.5,\r\n\t\t\t\t\t\t\tprops = {\r\n\t\t\t\t\t\t\t\tZoomX = 1.1,\r\n'
            '\t\t\t\t\t\t\t\tPan = -3,\r\n\t\t\t\t\t\t\t\tFlipX = false\r\n\t\t\t\t\t\t\t},\r\n'
            '\t\t\t\t\t\t\t["end"] = 86500\r\n\t\t\t\t\t\t},\r\n\t\t\t\t\t\t{\r\n\t\t\t\t\t\t\tname = "t",\r\n'
            '\t\t\t\t\t\t\ttext = "Hello\tthere"\r\n\t\t\t\t\t\t}\r\n\t\t\t\t\t},\r\n\t\t\t\t\tenabled = true,\r\n'
            '\t\t\t\t\tindex = 1\r\n\t\t\t\t}\r\n\t\t\t},\r\n\t\t\trole = "v1",\r\n\t\t\t["end"] = 90000\r\n\t\t}\r\n'
            '\t},\r\n\tbig = 1e+21,\r\n\tsmall = 1e-06,\r\n\tneg = -0.5,\r\n\tlist = {\r\n\t\t1,\r\n\t\t2,\r\n'
            '\t\t[4] = 4\r\n\t},\r\n\teditkaro = 1\r\n}')


class TheFile(unittest.TestCase):
    def test_what_resolve_writes_reads_back_exactly(self):
        d = learn.read_setting(BMD_TEXT)
        self.assertEqual(d['project'], 'My "video" \\ x\nnext line')
        self.assertEqual(d['big'], 1e21)
        self.assertEqual(d['small'], 1e-06)
        self.assertEqual(d['neg'], -0.5)
        self.assertEqual(d['list'], [1, 2, 4])
        tl = d['timelines'][0]
        self.assertEqual((tl['start'], tl['end'], tl['fps'], tl['markers']), (86400, 90000, '25', []))
        it = tl['tracks'][0]['items'][0]
        self.assertEqual(it['path'], 'C:\\Users\\x\\हिंदी.mov')
        self.assertEqual(it['end'], 86500)
        self.assertEqual(it['props'], {'ZoomX': 1.1, 'Pan': -3, 'FlipX': False})
        self.assertEqual(tl['tracks'][0]['items'][1]['text'], 'Hello\tthere')
        self.assertIs(tl['tracks'][0]['enabled'], True)

    def test_editkaros_own_lua_tables_and_odd_bits(self):
        x = {'a': [1, 2.5, 'x"y\\z\n'], 'b': {'c': None, 'd': True}, 'e': []}
        self.assertEqual(learn.read_setting(export.to_lua(x)), {'a': [1, 2.5, 'x"y\\z\n'], 'b': {'d': True}, 'e': []})
        self.assertEqual(learn.read_setting('-- a comment\n{ x = [==[long\n]] string]==], y = "\\65\\u{928}", '
                                            'z = ordered() { 1, 2 }; w = nil }'),
                         {'x': 'long\n]] string', 'y': 'Aन', 'z': [1, 2], 'w': None})
        with self.assertRaises(ValueError):
            learn.read_setting('{ x = "no end }')


# ---------------------------------------------------------------- a made-up edit

def project(d):
    """A 30-second edit: three pieces of the recording (the middle one punched in), three B-roll items, a text pop-up,
    three sounds; and its Resolve files."""
    d = Path(d)
    rec = str(d / 'rec.mp4')
    media = {'m1': {'path': rec, 'kind': 'raw', 'fps': '25/1', 'duration': 60.0, 'part': 0, 'edit_copy': None},
             'b1': {'path': str(d / 'filmA.mp4'), 'kind': 'asset', 'fps': '25/1', 'duration': 30.0},
             'b2': {'path': str(d / 'filmB.mp4'), 'kind': 'asset', 'fps': '25/1', 'duration': 30.0},
             'b3': {'path': str(d / 'photo.jpg'), 'kind': 'still'},
             'txt-T01': {'path': str(d / 'T01.png'), 'kind': 'still', 'polish': True}}
    for k in ('S01', 'S02', 'S03'):
        media[f'sfx-{k}'] = {'path': str(d / f'{k}.wav'), 'kind': 'audio', 'polish': True, 'duration': 1.0}
    v1 = [{'media': 'm1', 'src_in': 0.0, 'src_out': 10.0, 'rec_f': 0, 'len_f': 250},
          {'media': 'm1', 'src_in': 12.0, 'src_out': 20.0, 'rec_f': 250, 'len_f': 200},
          {'media': 'm1', 'src_in': 22.0, 'src_out': 30.0, 'rec_f': 450, 'len_f': 200}]
    t = {'version': 1, 'fps': '25/1', 'width': 1920, 'height': 1080, 'media': media, 'frames': 650, 'markers': [],
         'transitions': [],
         'zooms': [{'f0': 250, 'f1': 450, 'scale': 1.2, 'cx': 0.5, 'cy': 0.45, 'kind': 'punch', 'why': 'x'}],
         'tracks': {'V1': v1, 'A1': copy.deepcopy(v1),
                    'V2': [{'media': 'b1', 'src_in': 2.0, 'src_out': 5.0, 'rec_f': 50, 'len_f': 75, 'plan': 'P1',
                            'layout': 'full', 'still': False, 'label': 'P1 film A'},
                           {'media': 'b2', 'src_in': 1.0, 'src_out': 4.0, 'rec_f': 300, 'len_f': 75, 'plan': 'P2',
                            'layout': 'full', 'still': False, 'label': 'P2 film B'},
                           {'media': 'b3', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 500, 'len_f': 50, 'plan': 'P3',
                            'layout': 'side', 'still': True, 'label': 'P3 a photo',
                            'box': {'scale': 0.4, 'cx': 0.75, 'cy': 0.5}}],
                    'V3': [{'media': 'txt-T01', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 125, 'len_f': 50, 'kind': 'text',
                            'id': 'T01', 'text': 'Film A', 'label': 'T01 Film A'}],
                    'A3': [{'media': f'sfx-{k}', 'src_in': 0.0, 'src_out': 1.0, 'rec_f': f, 'len_f': 25, 'id': k,
                            'mood': m, 'label': f'{k} {m}'}
                           for k, f, m in (('S01', 100, 'funny'), ('S02', 350, 'funny'), ('S03', 550, 'reveal'))]}}
    words, t0 = [], 0.0
    while t0 < 30.0:
        if not 6.0 <= t0 < 8.0:                     # a pause inside the first piece
            words.append({'w': f'w{len(words)}', 's': round(t0, 2), 'e': round(t0 + 0.4, 2), 'p': 0.9, 'part': 0})
        t0 += 0.5
    sentences = [{'s': words[i]['s'], 'e': words[min(i + 7, len(words) - 1)]['e'], 'i0': i, 'i1': min(i + 7, len(words) - 1),
                  'text': ' '.join(w['w'] for w in words[i:i + 8]), 'n': k + 1, 'part': 0}
                 for k, i in enumerate(range(0, len(words), 8))]
    removals = [{'num': 1, 'range': [10.0, 12.0], 'cut': [10.0, 12.0], 'kind': 'retake', 'text': 'a', 'restored': False},
                {'num': 2, 'range': [20.0, 22.0], 'cut': [20.0, 22.0], 'kind': 'retake', 'text': 'b', 'restored': False},
                {'num': 3, 'range': [30.0, 60.0], 'cut': [30.0, 60.0], 'kind': 'dead air', 'text': '', 'restored': False}]
    (d / 'transcript').mkdir(parents=True, exist_ok=True)
    (d / 'resolve').mkdir(exist_ok=True)
    for name, x in (('timeline.json', t), ('transcript/words.json', words), ('transcript/sentences.json', sentences),
                    ('removals.json', removals),
                    ('project.json', {'name': d.name, 'sources': [{'path': rec, 'offset': 0.0, 'duration': 60.0}]})):
        (d / name).write_text(json.dumps(x), encoding='utf-8')
    with mock.patch.object(export, 'has_sound', return_value=False):
        plan = export.resolve_plan(t, f'{d.name} (EditKaro)', False)
    plan['project'] = d.name
    (d / 'resolve' / 'edit.json').write_text(json.dumps(plan), encoding='utf-8')
    return plan


def resolve_item(c):
    """A clip of the plan as Resolve's script reads it back."""
    props = {'ZoomX': 1.0, 'ZoomY': 1.0, 'Pan': 0.0, 'Tilt': 0.0, 'Opacity': 100.0}
    props.update(c.get('transform') or {})
    return {'name': c['name'], 'start': START + c['record'], 'end': START + c['record'] + c['frames'],
            'duration': c['frames'], 'left': c['start'], 'src_start': c['start'], 'src_end': c['end'],
            'path': c['path'], 'fps': FPS, 'props': props, 'enabled': True, 'color': 'Orange'}


def timeline_of(name, role, items, markers=()):
    tracks = {}
    for kind, track, it in items:
        tracks.setdefault((kind, track), []).append(it)
    return {'name': name, 'role': role, 'start': START, 'end': START + 700, 'fps': '25',
            'tracks': [{'kind': k, 'index': n, 'name': f'{k}{n}', 'enabled': True,
                        'items': sorted(v, key=lambda x: x['start'])} for (k, n), v in sorted(tracks.items())],
            'markers': list(markers)}


def his_edit(plan, d):
    """v0 as the button built it, and his v1: a pause cut (6.2-7.8 s), removal #1 put back (10-12 s), the punch-in
    taken out, both funny sounds deleted, the reveal sound 0.3 s earlier, P1 shorter, P2 swapped for his clip, two
    titles typed, a note."""
    v0 = [(c['track_kind'], c['track'], resolve_item(c)) for c in plan['clips']]
    talk = [it for k, n, it in v0 if k == 'video' and n == 1]
    a, b, c = (copy.deepcopy(x) for x in talk)
    a1 = dict(a, start=START, end=START + 155, duration=155)
    a2 = dict(a, start=START + 155, end=START + 210, duration=55, src_start=195, left=195)
    b = dict(b, start=START + 210, end=START + 460, duration=250, src_start=250, left=250,
             props=dict(b['props'], ZoomX=1.0, ZoomY=1.0, Pan=0.0, Tilt=0.0))
    c = dict(c, start=START + 460, end=START + 660)
    mine = [('video', 1, x) for x in (a1, a2, b, c)]
    for k, n, it in v0:
        it = copy.deepcopy(it)
        if n == 1 and k == 'video':
            continue
        if it['name'].startswith('P1'):
            it.update(end=it['start'] + 50, duration=50)
        elif it['name'].startswith('P2'):
            it.update(path=str(Path(d) / 'mine.mp4'), name='mine.mp4', start=START + 310, end=START + 385, src_start=0)
        elif it['name'].startswith('P3'):
            it.update(start=START + 510, end=START + 560)
        elif it['name'].startswith(('S01', 'S02')):
            continue
        elif it['name'].startswith('S03'):
            it.update(start=START + 552, end=START + 577)
        mine.append((k, n, it))
    for at, words in ((300, 'Wow'), (520, 'Nice')):
        mine.append(('video', 4, {'name': 'Text+', 'start': START + at, 'end': START + at + 50, 'duration': 50,
                                  'left': 0, 'src_start': 0, 'path': None, 'text': words, 'props': {'ZoomX': 1.0},
                                  'enabled': True}))
    return {'editkaro': 1, 'kind': 'snapshot', 'made': '2026-12-13T10:00:00', 'resolve': '21.2.1',
            'project': Path(d).name,
            'timelines': [timeline_of('v1 my edit', 'v1', mine,
                                      [{'frame': 100, 'color': 'Blue', 'name': 'note', 'note': 'too fast here'}]),
                          timeline_of("v0 EditKaro - don't touch", 'v0', v0)]}


def save(snap, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(export.to_lua(snap) + '\n', encoding='utf-8')
    return path


class TheComparison(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cache = self.root / 'cache'
        self.pdir = self.root / 'lt'
        self.pdir.mkdir()
        self.plan = project(self.pdir)
        self.patches = [mock.patch('editkaro.common.CACHE', self.cache),
                        mock.patch.object(studio, 'RULES', self.root / 'rules.md')]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def snap(self, pdir=None):
        pdir = pdir or self.pdir
        plan = json.loads((pdir / 'resolve' / 'edit.json').read_text(encoding='utf-8'))
        return save(his_edit(plan, pdir), export.snapshots_dir() / f'{pdir.name}.setting')

    def test_every_change_is_found_where_it_is(self):
        self.snap()
        doc = learn.learn(self.pdir, quiet=True)
        back, more = doc['cut']['back'], doc['cut']['more']
        self.assertEqual([(s['a'], s['b'], s['kind'], s['removals']) for s in back], [(10.0, 12.0, 'retake', [1])])
        self.assertAlmostEqual(back[0]['at'], 8.4, places=2)                 # where it plays in his v1
        self.assertEqual([(s['a'], s['b'], s['kind'], s['left']) for s in more], [(6.2, 7.8, 'pause', 0.5)])
        self.assertEqual([(z['kind'], z['change']) for z in doc['zooms'] if z['change']], [('punch', 'off')])
        got = {(c['label'].split()[0], c['change']) for c in doc['clips']}
        self.assertEqual(got, {('S01', 'deleted'), ('S02', 'deleted'), ('S03', 'moved'), ('P1', 'shorter'),
                               ('P2', 'swapped')})               # P3 and T01 moved only with the cut: unchanged
        moved = next(c for c in doc['clips'] if c['change'] == 'moved')
        self.assertAlmostEqual(moved['seconds'], -0.32, places=2)            # 0.32 s earlier, not +0.08 (the cut)
        self.assertEqual(next(c for c in doc['clips'] if c['change'] == 'swapped')['with'], 'mine.mp4')
        self.assertEqual(sorted(y['what'] for y in doc['yours']), ['Nice', 'Wow'])
        self.assertEqual([(m['at'], m['note']) for m in doc['markers']], [(4.0, 'too fast here')])
        self.assertEqual(doc['kept_clips'], 4)                                 # P1, P3, T01 and S03 found again

    def test_rules_only_from_patterns(self):
        self.snap()
        doc = learn.learn(self.pdir, quiet=True)
        keys = [p['key'] for p in doc['proposals']]
        self.assertEqual(keys, ['del:sound', 'del:sound:funny', 'add:text'])
        self.assertEqual((doc['proposals'][0]['text'], doc['proposals'][0]['why']),
                         ('Fewer sound effects', 'you deleted 2 of 3'))
        self.assertEqual(doc['proposals'][0]['section'], 'Polish')
        self.assertEqual(doc['proposals'][2]['text'], 'More text on screen')
        self.assertIn('you typed 2 titles: "Wow", "Nice"', doc['proposals'][2]['why'])
        text = (self.pdir / 'learn' / 'learn.txt').read_text(encoding='utf-8')
        self.assertIn('Rules to offer', text)
        self.assertIn('1. [Polish] Fewer sound effects  (you deleted 2 of 3)', text)
        self.assertIn('B-roll clip: swapped for "mine.mp4"', text)          # one-offs listed, never rules
        self.assertIn('the cut: you put back', text)

    def test_his_yes_adds_the_rule_and_later_videos_say_also_in(self):
        self.snap()
        learn.learn(self.pdir, quiet=True)
        with mock.patch('sys.stdout'):
            nums = learn.add(self.pdir, '1')
            learn.add(self.pdir, '3', words='Type a title on every film I name')
        self.assertEqual(nums, [1])
        rules = studio.read_rules(self.root / 'rules.md')
        self.assertEqual([(r['num'], r['section'], r['text']) for r in rules],
                         [(1, 'Polish', 'Fewer sound effects'), (2, 'Polish', 'Type a title on every film I name')])
        self.assertIn('learned from your edit of lt in Resolve: you deleted 2 of 3', rules[0]['origin'])
        self.assertIn('offered as: More text on screen', rules[1]['origin'])
        with self.assertRaises(SystemExit):
            learn.add(self.pdir, '9')
        other = self.root / 'lt2'
        other.mkdir()
        project(other)
        self.snap(other)
        doc = learn.learn(other, quiet=True)
        self.assertEqual(doc['proposals'][0]['also_in'], ['lt'])

    def test_the_test_video_is_kept_aside(self):
        self.snap()
        doc = learn.learn(self.pdir, test=True, quiet=True)
        self.assertFalse((self.pdir / 'learn').exists())                       # nothing in the project folder
        self.assertTrue((self.cache / 'learn-parked' / 'lt' / 'learn.txt').exists())
        self.assertFalse(learn.history_file().exists())
        self.assertTrue(doc['test'])
        with mock.patch('sys.stdout'):
            learn.add(self.pdir, '1,2')
            self.assertEqual(len(learn.show_parked()), 2)
        self.assertFalse((self.root / 'rules.md').exists())                    # not used until after the test
        parked = learn.parked_rules().read_text(encoding='utf-8')
        self.assertIn('Rules kept aside', parked)
        with mock.patch('sys.stdout'):
            learn.unpark('all')
        self.assertEqual([r['text'] for r in studio.read_rules(self.root / 'rules.md')],
                         ['Fewer sound effects', 'No "funny" sounds'])
        self.assertEqual(studio.read_rules(learn.parked_rules()), [])

    def test_the_saved_edit_is_found_and_fresh(self):
        self.assertFalse(learn.fresh(self.pdir))
        with self.assertRaises(SystemExit):
            learn.learn(self.pdir, quiet=True)                                 # nothing saved yet: says how
        f = self.snap()
        edit = self.pdir / 'resolve' / 'edit.json'
        os.utime(f, (edit.stat().st_mtime + 5, edit.stat().st_mtime + 5))
        self.assertTrue(learn.fresh(self.pdir))
        self.assertEqual(learn.snapshots(self.pdir)[0][0], f)
        save(dict(his_edit(self.plan, self.pdir), project='another video'), export.snapshots_dir() / 'another video.setting')
        self.assertEqual([p.name for p, _ in learn.snapshots(self.pdir)], ['lt.setting'])
        os.utime(edit, (edit.stat().st_mtime + 60, edit.stat().st_mtime + 60))  # exported again since
        self.assertFalse(learn.fresh(self.pdir))
        doc = learn.learn(self.pdir, quiet=True)
        self.assertTrue(any('older than the last export' in n for n in doc['notes']))

    def test_without_editkaros_timeline_the_resolve_files_stand_in(self):
        snap = his_edit(self.plan, self.pdir)
        snap['timelines'] = snap['timelines'][:1]
        f = save(snap, self.root / 'mine.setting')
        doc = learn.learn(self.pdir, snapshot=str(f), quiet=True)
        self.assertIn('Resolve files', doc['v0'])
        self.assertEqual([p['key'] for p in doc['proposals']], ['del:sound', 'del:sound:funny', 'add:text'])

    def test_a_meme_or_a_stop_he_takes_out_is_no_tv_break(self):
        """EK-040: a black cut lies on V1 like the TV break, a joke on V6 like a graphic: told by their own name."""
        from editkaro.timeline import with_cold_open
        for x in ('U1/f.mov', 'U2.mp4'):                       # (a stop is played only when its clip is there)
            f = self.pdir / 'polish' / 'fun' / x
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b'x')
        path = self.pdir / 'timeline.json'
        t = json.loads(path.read_text(encoding='utf-8'))
        t['media'].update({'fun-U1': {'path': str(self.pdir / 'polish/fun/U1/f.mov'), 'kind': 'video', 'fps': '25/1', 'duration': 2.0},
                           'stop-U2': {'path': str(self.pdir / 'polish/fun/U2.mp4'), 'kind': 'break', 'fps': '25/1', 'duration': 1.0}})
        t['tracks'].setdefault('V6', []).append({'media': 'fun-U1', 'src_in': 0.0, 'src_out': 2.0, 'rec_f': 350, 'len_f': 50, 'kind': 'graphic', 'id': 'U1',
                                                 'graphic': 'fun', 'name': 'U1 joke', 'label': 'U1 joke: bas ek phal'})
        t['stops'] = [{'id': 'U2', 'f': 425, 'len_f': 25, 'media': 'stop-U2', 'path': str(self.pdir / 'polish/fun/U2.mp4'), 'label': 'U2 black'}]
        path.write_text(json.dumps(t), encoding='utf-8')
        with mock.patch.object(export, 'has_sound', return_value=False):
            plan = export.resolve_plan(with_cold_open(t), f'{self.pdir.name} (EditKaro)', False)
        plan['project'] = self.pdir.name
        (self.pdir / 'resolve' / 'edit.json').write_text(json.dumps(plan), encoding='utf-8')
        v0 = [(c['track_kind'], c['track'], resolve_item(c)) for c in plan['clips']]
        self.assertTrue([c for c in plan['clips'] if c['path'].endswith('U2.mp4')])
        mine = [(k, n, copy.deepcopy(it)) for k, n, it in v0 if not it['path'].endswith(('U2.mp4', 'f.mov'))]
        save({'editkaro': 1, 'kind': 'snapshot', 'made': '2026-12-26T22:00:00', 'resolve': '21.2.1', 'project': self.pdir.name,
              'timelines': [timeline_of('v1 my edit', 'v1', mine), timeline_of("v0 EditKaro - don't touch", 'v0', v0)]},
             export.snapshots_dir() / f'{self.pdir.name}.setting')
        doc = learn.learn(self.pdir, quiet=True)
        self.assertEqual(sorted((c['cat'], c['change'], c['label'].split()[0]) for c in doc['clips'] if c['cat'] in ('fun', 'break', 'graphic')),
                         [('fun', 'deleted', 'U1'), ('fun', 'deleted', 'U2')])
        self.assertNotIn('break', json.dumps(doc['proposals']).lower())

    def test_nothing_changed_nothing_to_learn(self):
        snap = his_edit(self.plan, self.pdir)
        snap['timelines'][0] = dict(snap['timelines'][1], name='v1 my edit', role='v1')
        f = save(snap, self.root / 'same.setting')
        doc = learn.learn(self.pdir, snapshot=str(f), quiet=True)
        self.assertEqual(doc['proposals'], [])
        self.assertIn('nothing to learn', (self.pdir / 'learn' / 'learn.txt').read_text(encoding='utf-8'))

    def test_a_resolve_that_counts_its_own_way(self):
        """Source frames counted another way (here: twice as many, and from 100) and markers counted from 01:00:00:00:
        corrected from EditKaro's own timeline, the same changes found; a purple card known by its folder."""
        snap = his_edit(self.plan, self.pdir)
        for tl in snap['timelines']:
            for tr in tl['tracks']:
                for it in tr['items']:
                    if it.get('path') and it['path'].endswith('rec.mp4'):
                        it['src_start'] = it['src_start'] * 2 + 100
                        it['fps'] = '25.000 fps'
            for m in tl['markers']:
                m['frame'] += START
        f = save(snap, self.root / 'odd.setting')
        doc = learn.learn(self.pdir, snapshot=str(f), quiet=True)
        self.assertTrue(any('its own way' in n for n in doc['notes']))
        self.assertEqual([(s['a'], s['b'], s['kind']) for s in doc['cut']['back']], [(10.0, 12.0, 'retake')])
        self.assertEqual([(s['a'], s['b'], s['kind']) for s in doc['cut']['more']], [(6.2, 7.8, 'pause')])
        self.assertEqual([(m['at'], m['note']) for m in doc['markers']], [(4.0, 'too fast here')])
        self.assertEqual(learn.num('59.94 fps'), 59.94)
        card = {'path': str(self.pdir / 'resolve' / 'placeholders' / 'P9.png'), 'name': 'P9.png', 'kind': 'video', 'dur': 50}
        self.assertEqual(learn.guess(card, learn.Recording({'fps': '25/1', 'media': {}}, []), FPS), 'card')

    def test_a_blurred_copy_and_a_recording_in_parts(self):
        """V1 pointing at the blurred copy (only the kept stretches, its own times) and a part that starts inside its
        file: the recording's time is found through both."""
        t = json.loads((self.pdir / 'timeline.json').read_text(encoding='utf-8'))
        m = t['media']['m1']
        m['blur_copy'] = str(self.pdir / 'rec.blur.mov')
        m['blur_copy_map'] = [[0.0, 10.0, 0.0], [12.0, 20.0, 10.0], [22.0, 30.0, 18.0]]
        rec = learn.Recording(t, [{'path': m['path'], 'offset': 0.0, 'duration': 15.0},
                                  {'path': m['path'], 'offset': 40.0, 'in': 15.0, 'duration': 45.0}])
        self.assertAlmostEqual(rec.words_time(m['blur_copy'], 11.0), 13.0)    # in part 0
        self.assertAlmostEqual(rec.words_time(m['blur_copy'], 19.0), 23.0 - 15.0 + 40.0)   # in part 1
        self.assertAlmostEqual(rec.words_time(m['path'], 16.0), 41.0)
        self.assertTrue(rec.his(m['blur_copy'].upper() if os.name == 'nt' else m['blur_copy']))


# ---------------------------------------------------------------- "EditKaro save my edit" inside Resolve

LUA_STAND_IN = r"""
local function listed(list)                      -- as Resolve 21 on Windows: a plain number among the things listed
  local out = {#list}
  for _, v in ipairs(list) do out[#out + 1] = v end
  return out
end
local function item(t)
  t.GetName = function(self) return self.name end
  t.GetStart = function(self) return self.start end
  t.GetEnd = function(self) return self.start + self.dur end
  t.GetDuration = function(self) return self.dur end
  t.GetLeftOffset = function(self) return self.src end
  t.GetSourceStartFrame = function(self) return self.src end
  t.GetClipColor = function(self) return "Orange" end
  t.GetClipEnabled = function(self) return true end
  t.GetProperty = function(self, k) if k then return self.props[k] end return self.props end
  t.GetMediaPoolItem = function(self)
    if not self.path then return nil end
    local me = self
    return {GetClipProperty = function(_, k) if k == "File Path" then return me.path elseif k == "FPS" then return "25" end end}
  end
  if t.text then
    local me = t
    t.GetFusionCompCount = function(self) return 1 end
    t.GetFusionCompByIndex = function(self, i)
      return {GetToolList = function(_, sel, kind)
        return {[1] = {GetInput = function(_, name) if name == "StyledText" then return me.text end end}}
      end}
    end
  end
  return t
end
local function timeline(name, video, audio)
  local tl = {name = name, tracks = {video = video, audio = audio}}
  tl.GetName = function(self) return self.name end
  tl.GetStartFrame = function(self) return 86400 end
  tl.GetEndFrame = function(self) return 87000 end
  tl.GetSetting = function(self, k) if k == "timelineFrameRate" then return "25" end end
  tl.GetTrackCount = function(self, kind) return #self.tracks[kind] end
  tl.GetTrackName = function(self, kind, i) return kind .. i end
  tl.GetIsTrackEnabled = function(self, kind, i) return true end
  tl.GetItemListInTrack = function(self, kind, i) return listed(self.tracks[kind][i]) end
  tl.GetMarkers = function(self) return {[100] = {color = "Blue", name = "note", note = "too \"fast\" here", duration = 1}} end
  return tl
end
local base = [==[{BASE}]==]
local work = [==[{WORK}]==]
local function talk(at, src, zoom)
  return item({name = "rec.mp4", start = 86400 + at, dur = 50, src = src, path = [==[{PATH}]==],
               props = {ZoomX = zoom, ZoomY = zoom, Pan = 0, Tilt = 0}})
end
local all = {
  timeline(base, {{talk(0, 0, 1.0), talk(50, 100, 1.2)}}, {{}}),
  timeline(work, {{talk(0, 0, 1.0)}}, {{}}),
  timeline(base .. " (2)", {{talk(0, 0, 1.0), talk(50, 100, 1.2)}}, {{}}),
  timeline(work .. " (2)", {{talk(0, 0, 1.0), talk(50, 120, 1.0)}, {item({name = "Text+", start = 86430, dur = 40, src = 0,
           text = "Wow \"यह\"", props = {ZoomX = 1}})}}, {{item({name = "boom.wav", start = 86410, dur = 25, src = 0,
           path = "C:\\sounds\\boom.wav", props = {Volume = -3}})}}),
}
local project = {
  GetName = function(self) return "lt" end,
  GetTimelineCount = function(self) return #all end,
  GetTimelineByIndex = function(self, i) return all[i] end,
  GetCurrentTimeline = function(self) return all[{CURRENT}] end,
}
rawset(_G, "resolve", {
  GetProjectManager = function(self) return {GetCurrentProject = function(_) return project end} end,
  GetVersionString = function(self) return "21.2.1" end,
})
-- as inside Resolve: no io and no dofile for the script
local run, keep_io = dofile, io
rawset(_G, "io", nil)
rawset(_G, "dofile", nil)
run([==[{SCRIPT}]==])
rawset(_G, "io", keep_io)
print("RESULT\t" .. tostring(rawget(_G, "EDITKARO_RESULT")))
"""


class SaveMyEdit(unittest.TestCase):
    def test_installed_next_to_the_button(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            with mock.patch('editkaro.common.CACHE', d / 'cache'), \
                    mock.patch.object(export, 'scripts_folder', return_value=d / 'Scripts' / 'Utility'):
                export.install_script(None)
                text = (d / 'Scripts' / 'Utility' / export.SAVE_SCRIPT).read_text(encoding='utf-8')
                self.assertTrue((d / 'cache' / 'resolve-snapshots').is_dir())
                self.assertIn(str((d / 'cache' / 'resolve-snapshots').resolve()), text)
            self.assertIn("v0 EditKaro - don't touch", text)
            self.assertIn('v1 my edit', text)
            self.assertNotIn('{{', text)
            self.assertTrue((d / 'Scripts' / 'Utility' / 'EditKaro.lua').exists())

    def test_resolves_own_lua_saves_his_timeline_and_its_pair(self):
        """Run by Resolve's own LuaJIT (fuscript) against a stand-in Resolve: the current timeline is EditKaro's
        own, so the newest working copy ("v1 my edit (2)") is saved with its pair ("v0 ... (2)"): every clip, his
        typed title, his sound's volume, a Hindi path and quotes, and the note; then learn reads it."""
        if not FUSCRIPT:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        from editkaro.handoff import BASE_TIMELINE, WORK_TIMELINE
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            with mock.patch('editkaro.common.CACHE', d / 'cache'):
                export.snapshots_dir().mkdir(parents=True)
                (d / 'save.lua').write_text(export.save_script(), encoding='utf-8')
                harness = (LUA_STAND_IN.replace('{BASE}', BASE_TIMELINE).replace('{WORK}', WORK_TIMELINE)
                           .replace('{PATH}', str(d / 'रिकॉर्डिंग.mp4')).replace('{SCRIPT}', str(d / 'save.lua'))
                           .replace('{CURRENT}', '1'))
                (d / 'harness.lua').write_text(harness, encoding='utf-8')
                r = subprocess.run([FUSCRIPT, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', timeout=60)
                out = r.stdout + r.stderr
                self.assertIn('RESULT\t', out, out)
                f = Path(out.split('RESULT\t')[1].splitlines()[0].strip())
                self.assertEqual(f, export.snapshots_dir().resolve() / 'lt.setting', out)
                snap = learn.read_snapshot(f)
                self.assertIn('saved your edit "v1 my edit (2)" (4 clips) and "v0 EditKaro - don\'t touch (2)" (2 clips)', out)
                self.assertTrue((export.snapshots_dir() / 'save.log').exists())
            self.assertEqual(snap['project'], 'lt')
            self.assertEqual(snap['resolve'], '21.2.1')
            v1, v0 = snap['timelines']
            self.assertEqual((v1['role'], v1['name'], v0['role'], v0['name']),
                             ('v1', 'v1 my edit (2)', 'v0', "v0 EditKaro - don't touch (2)"))
            items = learn.snapshot_items(v1)
            self.assertEqual([(i['track'], i['rec'], i['dur'], i['src']) for i in items],
                             [('V1', 0, 50, 0), ('V1', 50, 50, 120), ('V2', 30, 40, 0), ('A1', 10, 25, 0)])
            self.assertEqual(items[0]['path'], str(d / 'रिकॉर्डिंग.mp4'))
            self.assertEqual(items[2]['text'], 'Wow "यह"')
            self.assertIsNone(items[2]['path'])
            self.assertEqual(items[3]['props'], {'Volume': -3})
            self.assertEqual(learn.snapshot_items(v0)[1]['props']['ZoomX'], 1.2)
            self.assertEqual(v1['markers'][0]['note'], 'too "fast" here')
            self.assertEqual(v1['markers'][0]['frame'], 100)


if __name__ == '__main__':
    unittest.main()
