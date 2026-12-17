"""Phase 5 (the review studio) tests: Starlette's test client on a small made-up project; no internet, no speech model.

    python run.py test
"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import broll, studio  # noqa: E402


def W(w, s, e):
    return {'w': w, 's': round(s, 3), 'e': round(e, 3), 'p': 0.95, 'part': 0}


def make_project(d):
    """A 20 s recording, 4 lines; take group G1 (A removed, B kept), a dead-air removal, a placed B-roll P1 with
    3 candidates, a missing P2, a GIF slot G9, polish: a sound, a punch-in, a text, a music section, a dip."""
    pdir = Path(d) / 'proj'
    (pdir / 'transcript').mkdir(parents=True)
    (pdir / 'broll').mkdir()
    texts = ['aaj hum Ramayana ki baat karenge', 'Ravan ne Sita ko uthaya aur nahi', 'Ravan ne Sita ko uthaya aur Lanka le gaya',
             'ye kahani sabko pata hai']
    starts = [1.0, 5.0, 9.0, 14.0]
    words, lines = [], []
    for n, (text, t0) in enumerate(zip(texts, starts), 1):
        i0 = len(words)
        for k, w in enumerate(text.split()):
            words.append(W(w + ('.' if k == len(text.split()) - 1 else ''), t0 + k * 0.4, t0 + k * 0.4 + 0.3))
        lines.append({'n': n, 'i0': i0, 'i1': len(words) - 1, 's': words[i0]['s'], 'e': words[-1]['e'], 'text': text, 'part': 0})
    (pdir / 'transcript' / 'words.json').write_text(json.dumps(words))
    (pdir / 'transcript' / 'sentences.json').write_text(json.dumps(lines))
    # V1: [0.5, 4.0] + [8.8, 18.0] (take A of line 2 removed): clean 0-3.5, 3.5-12.7
    v1 = [{'media': 'm1', 'src_in': 0.5, 'src_out': 4.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 88, 'rec_range': [0.5, 4.0]},
          {'media': 'm1', 'src_in': 8.8, 'src_out': 18.0, 'rec_in': 3.52, 'rec_f': 88, 'len_f': 230, 'rec_range': [8.8, 18.0]}]
    tl = {'version': 1, 'fps': '25/1', 'width': 640, 'height': 360, 'frames': 318, 'duration': 12.72, 'built': 'b1',
          'media': {'m1': {'path': str(Path(d) / 'raw.mp4'), 'fps': '25/1', 'duration': 20.0, 'kind': 'raw'},
                    'a1': {'path': '/x/p1.mp4', 'kind': 'asset', 'fps': '25/1', 'duration': 9.0},
                    'sfx-S01': {'path': '/x/S01.wav', 'kind': 'audio', 'polish': True},
                    'txt-T01': {'path': '/x/T01.png', 'kind': 'still', 'polish': True}},
          'tracks': {'V1': v1, 'A1': [dict(x) for x in v1], 'V2': [{'media': 'a1', 'src_in': 2.0, 'src_out': 4.0, 'rec_f': 125,
                                                                     'len_f': 50, 'plan': 'P1', 'layout': 'full'}],
                     'V3': [{'media': 'txt-T01', 'rec_f': 30, 'len_f': 75, 'id': 'T01', 'text': 'Ramayana (2026)'}], 'V4': [],
                     'A2': [], 'A3': [{'media': 'sfx-S01', 'rec_f': 200, 'len_f': 20, 'id': 'S01', 'mood': 'funny', 'source': 'boing.wav'}]},
          'zooms': [{'f0': 150, 'f1': 200, 'scale': 1.2, 'cx': 0.5, 'cy': 0.4, 'kind': 'punch', 'why': 'emphasis', 'beat': 0}],
          'transitions': [{'t': 8.0, 'kind': 'dip_to_black', 'dur': 0.4}],
          'markers': [{'at': 9.0, 'frame': 225, 'color': 'purple', 'name': 'P2 B-roll needed', 'note': 'x', 'id': 'P2', 'by': 'broll', 'dur': 3.0},
                      {'at': 11.0, 'frame': 275, 'color': 'blue', 'name': 'G9 GIF slot', 'note': 'GIF', 'id': 'G9', 'by': 'broll', 'dur': 1.5}],
          'removed': [], 'polish': {'built': 'x'}}
    (pdir / 'timeline.json').write_text(json.dumps(tl))
    (pdir / 'project.json').write_text(json.dumps({'name': 'proj', 'duration': 20.0, 'sources': []}))
    (pdir / 'removals.json').write_text(json.dumps([
        {'num': 1, 'range': [4.6, 8.7], 'kind': 'retake', 'group': 'G1', 'label': 'A', 'text': 'Ravan ne Sita ko uthaya aur nahi',
         'reason': 'A stops halfway', 'sure': True, 'restored': False, 'clean_at': 3.52},
        {'num': 2, 'range': [18.0, 20.0], 'kind': 'dead air', 'group': None, 'label': 'tail', 'text': '', 'reason': 'silence',
         'sure': False, 'restored': False, 'clean_at': 12.72}]))
    (pdir / 'takes.json').write_text(json.dumps({'groups': [{'id': 'G1', 'kind': 'RETAKE', 'range': [5.0, 12.0], 'takes': {
        'A': {'range': [5.0, 7.5], 'text': 'Ravan ne Sita ko uthaya aur nahi'},
        'B': {'range': [9.0, 12.0], 'text': 'Ravan ne Sita ko uthaya aur Lanka le gaya'}}}]}))
    (pdir / 'cut.json').write_text(json.dumps({'decisions': [{'group': 'G1', 'keep': ['B'], 'reason': 'A stops', 'sure': True}]}))
    (pdir / 'plan.json').write_text(json.dumps({'version': 1, 'items': [
        {'id': 'P1', 'type': 'broll', 'what': 'Ramayana trailer', 'priority': 1, 'at': 5.0},
        {'id': 'P2', 'type': 'broll', 'what': 'Lanka', 'priority': 2, 'at': 9.0},
        {'id': 'G9', 'type': 'gif_slot', 'emotion': 'shocked', 'describe': 'a shocked GIF', 'dur': 1.5, 'at': 11.0}]}))
    (pdir / 'broll' / 'finds.json').write_text(json.dumps({'P1': {'candidates': [
        {'c': 'C1', 'title': 'Ramayana teaser', 'official': True, 'in': 2.0, 'out': 4.0},
        {'c': 'C2', 'title': 'Ramayana trailer', 'official': True, 'in': 10.0, 'out': 12.0},
        {'c': 'C3', 'title': 'Ramayana song', 'official': False, 'in': 20.0, 'out': 22.0}]}, 'P2': {'candidates': []}}))
    (pdir / 'polish.json').write_text(json.dumps({
        'sections': [{'from': 'L1', 'to': 'L4', 'name': 'all', 'music': 'chill'}],
        'zooms': [{'anchor': {'line': 'L3', 'say': 'Lanka'}, 'why': 'emphasis'}],
        'sfx': [{'id': 'S01', 'anchor': {'line': 'L4', 'say': 'kahani'}, 'mood': 'funny', 'why': 'joke'}],
        'text': [{'id': 'T01', 'anchor': {'line': 'L1', 'say': 'Ramayana'}, 'text': 'Ramayana (2026)', 'kind': 'film_title'}],
        'transitions': [{'at': {'line': 'L3', 'edge': 'start'}, 'kind': 'dip_to_black'}]}))
    return pdir


class Decisions(unittest.TestCase):
    def test_every_decision_from_every_file(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            with mock.patch('editkaro.polish.music_tracks', return_value={'chill': [], 'suspense': []}):
                ds = {x['id']: x for x in studio.decisions(pdir)}
            self.assertEqual(set(ds), {'R1', 'R2', 'G1', 'P1', 'P2', 'G9', 'S01', 'Z1', 'T01', 'M1', 'X1'})
            self.assertEqual(ds['R2']['state'], 'unsure')                       # unsure first in the list
            self.assertEqual((ds['P1']['state'], ds['P1']['candidates']), ('done', 3))
            self.assertEqual(ds['P2']['state'], 'missing')
            self.assertEqual(ds['G1']['current'], 'keep:B')
            self.assertEqual(ds['Z1']['t'], 6.0)
            self.assertAlmostEqual(ds['M1']['t'], 1.0 - 0.5)                    # line 1 starts at 1.0 s raw = 0.5 s clean
            with mock.patch('editkaro.polish.music_tracks', return_value={}):
                first = studio.decisions(pdir)[0]
            self.assertEqual(first['id'], 'R2')
            cands = studio.candidates(pdir, 'G1')
            self.assertEqual([c['value'] for c in cands], ['all', 'keep:A', 'keep:B'])
            self.assertEqual([c['value'] for c in studio.candidates(pdir, 'P1')], ['C1', 'C2', 'C3'])


class Apply(unittest.TestCase):
    def run_apply(self, pdir, *changes, confirm=False):
        with mock.patch('editkaro.polish.music_tracks', return_value={'chill': [], 'suspense': []}):
            return studio.apply(pdir, {'base': studio.base(pdir), 'changes': [dict(c, confirmed=confirm) for c in changes]})

    def test_each_kind_changes_the_right_file(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            res = self.run_apply(pdir,
                                 {'id': 'c1', 'kind': 'removal', 'target': '#1', 'target_id': 'R1', 'action': 'restore', 'note': 'needed'},
                                 {'id': 'c2', 'kind': 'broll', 'target': 'P1', 'action': 'swap', 'to': 'C2'},
                                 {'id': 'c3', 'kind': 'gif_slot', 'target': 'G9', 'action': 'remove', 'note': 'no memes here'},
                                 {'id': 'c4', 'kind': 'sfx', 'target': 'S01', 'action': 'remove'},
                                 {'id': 'c5', 'kind': 'text', 'target': 'T01', 'action': 'edit', 'text': 'Ramayana: Part 1 (2026)'},
                                 {'id': 'c6', 'kind': 'zoom', 'target': 'Z1', 'action': 'remove'},
                                 {'id': 'c7', 'kind': 'music', 'target': 'section 1', 'target_id': 'M1', 'action': 'swap', 'to': 'suspense'},
                                 {'id': 'c8', 'kind': 'transition', 'target': 'X1', 'action': 'remove'},
                                 {'id': 'c9', 'kind': 'removal', 'target': '#2', 'target_id': 'R2', 'action': 'approve'},
                                 {'id': 'c10', 'kind': 'wish', 'target': 'new', 'action': 'wish', 'at_line': 'L4', 'what': 'a scroll of the Ramayana'})
            self.assertEqual(set(res['changed']), {'cut', 'plan', 'picks', 'polish'})
            self.assertEqual(res['steps'], [['cut', '--check'], ['cut'], ['broll', '--place'], ['polish', '--build'],
                                            ['render', '--size', '540', '--anyway'], ['export'], ['qa']])
            cut = json.loads((pdir / 'cut.json').read_text())
            self.assertEqual(cut['restored'][0]['num'], 1)                      # restore #1 = keep 1
            picks = broll.merge_picks(pdir)
            self.assertEqual(next(p for p in picks['picks'] if p['item'] == 'P1')['pick'], 'C2')
            plan = json.loads((pdir / 'plan.json').read_text())
            items = {it['id']: it for it in plan['items']}
            self.assertEqual(items['G9']['removed_by_you'], 'no memes here')
            self.assertEqual(items['W1']['anchor'], {'line': 'L4', 'say': 'ye'})  # a wish: planned at the line, searched later
            pol = json.loads((pdir / 'polish.json').read_text())
            self.assertEqual(pol['sfx'], [])
            self.assertEqual(pol['text'][0]['text'], 'Ramayana: Part 1 (2026)')
            self.assertEqual(pol['zooms'], [])
            self.assertEqual(pol['sections'][0]['music'], 'suspense')
            self.assertEqual(pol['transitions'], [])
            self.assertIn('R2', json.loads((pdir / 'studio' / 'approved.json').read_text())['ids'])
            fc = json.loads((pdir / 'studio' / 'for-claude.json').read_text())
            self.assertEqual(fc['wishes'][0]['what'], 'a scroll of the Ramayana')
            lines = (pdir / 'studio' / 'corrections.jsonl').read_text().splitlines()
            self.assertEqual(len(lines), 10)                                    # one line per change, with its context
            c = json.loads(lines[2])
            self.assertEqual((c['kind'], c['action'], c['note'], c['context']['line']), ('gif_slot', 'remove', 'no memes here', 'L4'))
            self.assertIn('shocked', c['had']['label'])

    def test_take_swap_and_said_once(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            self.run_apply(pdir, {'id': 'c1', 'kind': 'take', 'target': 'G1', 'action': 'swap', 'to': 'keep:A'})
            dec = json.loads((pdir / 'cut.json').read_text())['decisions'][0]
            self.assertEqual((dec['keep'], dec['sure']), (['A'], True))
            # a new removal of words said only once (line 4 from "kahani"): a warning, nothing written ...
            before = (pdir / 'cut.json').read_text()
            new = {'id': 'c2', 'kind': 'removal', 'target': 'new', 'action': 'remove', 'range': [9.0, 12.2]}
            res = self.run_apply(pdir, new)
            self.assertIn('said only here', res['warnings'][0]['text'])
            self.assertEqual((pdir / 'cut.json').read_text(), before)
            # ... and applied once you confirm
            self.run_apply(pdir, new, confirm=True)
            mr = json.loads((pdir / 'cut.json').read_text())['manual_removals'][0]
            self.assertEqual(mr['range'], [14.28, 17.48])                       # clean 9.0 -> recording 8.8 + 5.48
            self.assertIn('kahani', mr['text'])

    def test_conflict_history_and_undo(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            stale = studio.base(pdir)
            (pdir / 'polish.json').write_text((pdir / 'polish.json').read_text().replace('chill', 'hype'))   # Claude, meanwhile
            with self.assertRaises(studio.StudioError) as e:
                studio.apply(pdir, {'base': stale, 'changes': []})
            self.assertIn('changed since the page was loaded', str(e.exception))
            files = {k: (pdir / v).read_bytes() if (pdir / v).exists() else None for k, v in studio.FILES.items()}
            res = self.run_apply(pdir, {'id': 'c1', 'kind': 'broll', 'target': 'P1', 'action': 'remove'},
                                 {'id': 'c2', 'kind': 'removal', 'target': '#2', 'target_id': 'R2', 'action': 'approve'})
            self.assertTrue((pdir / 'broll' / 'owner-picks.json').exists())
            u = studio.undo(pdir)
            for k, v in studio.FILES.items():                                   # exactly as before
                self.assertEqual((pdir / v).read_bytes() if (pdir / v).exists() else None, files[k], k)
            self.assertEqual(u['steps'][-3:], [['render', '--size', '540', '--anyway'], ['export'], ['qa']])
            with self.assertRaises(studio.StudioError):
                studio.undo(pdir)                                               # nothing left to undo
            self.assertEqual(res['history'], u['undone'])
            self.assertTrue(studio.corrections_text(pdir).startswith('(undone) '))   # not a pattern to learn from

    def test_unknown_target_and_action(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            with self.assertRaises(studio.StudioError):
                self.run_apply(pdir, {'id': 'c1', 'kind': 'broll', 'target': 'P99', 'action': 'remove'})
            with self.assertRaises(studio.StudioError):
                self.run_apply(pdir, {'id': 'c1', 'kind': 'zoom', 'target': 'Z1', 'action': 'swap', 'to': 'x'})

    def test_owner_choice_survives_the_judges_and_place_skips_removed(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            (pdir / 'broll' / 'judge-01.json').write_text(json.dumps({'picks': [{'item': 'P1', 'pick': 'C1', 'sure': True}],
                                                                      'quick_check': {'ok': ['P5'], 'reject': []}}))
            (pdir / 'broll' / 'owner-picks.json').write_text(json.dumps({'items': {'P1': {'pick': 'C3', 'in': 20.5, 'out': 22.0}}}))
            p = broll.merge_picks(pdir)
            mine = [x for x in p['picks'] if x['item'] == 'P1']
            self.assertEqual(len(mine), 1)
            self.assertEqual((mine[0]['pick'], mine[0]['in'], mine[0]['by']), ('C3', 20.5, 'you'))
            self.assertEqual(p['quick_check']['ok'], ['P5'])


class Jobs(unittest.TestCase):
    def test_one_at_a_time_and_failure_takes_back(self):
        gate = threading.Event()
        ran = []

        def runner(step):
            ran.append(step)
            gate.wait(5)
            return (1, 'boom') if step == ['render'] else (0, 'ok')
        j = studio.Jobs(Path('/tmp'), runner)
        j.start([['cut'], ['render'], ['qa']], on_fail=lambda: 'taken back')
        with self.assertRaises(studio.StudioError):
            j.start([['cut']])                                                  # never two at once
        gate.set()
        for _ in range(100):
            if not j.state['running']:
                break
            time.sleep(0.02)
        self.assertEqual(j.state['done'], 'failed')
        self.assertEqual(ran, [['cut'], ['render']])                            # stopped at the failed step
        self.assertEqual(j.state['log'][-1], {'step': 'undo', 'ok': True, 'out': 'taken back'})


class Rules(unittest.TestCase):
    def test_add_retire_and_read_back(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'rules.md'
            self.assertEqual(studio.add_rule('No memes during serious story parts.', 'B-roll and GIFs', 'proj; removed 4 of 5', path), 1)
            self.assertEqual(studio.add_rule('Keep "dekho" at the start of a line.', 'Clean cut', 'proj; 3 times', path), 2)
            studio.retire_rule(1, 'you prefer them now', path)
            self.assertEqual(studio.add_rule('No sound effects during the verdict.', 'Polish', 'proj; you said always', path), 3)
            rules = {r['num']: r for r in studio.read_rules(path)}
            self.assertTrue(rules[1]['retired'])
            self.assertEqual((rules[2]['section'], rules[2]['retired']), ('Clean cut', False))
            text = path.read_text()
            self.assertIn('## Retired', text)
            self.assertIn('- **R3** No sound effects during the verdict.', text)
            with self.assertRaises(studio.StudioError):
                studio.add_rule('x', 'Elsewhere', 'o', path)

    def test_planner_inputs_read_the_rules(self):
        """The polish input puts the active rules of its step in its LESSONS part (RULES line when lessons are off)."""
        from editkaro import polish
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            (pdir / 'rules.md').write_text('# Rules\n## Polish\n- **R2** No memes during serious story parts. '
                                           '(2026-12-20, proj)\n## Retired\n- ~~**R1** Always show the poster~~ (retired)\n')
            with mock.patch.object(polish, 'sound_catalog', return_value=[]), mock.patch.object(polish, 'music_tracks', return_value={}):
                polish.make_input(pdir, quiet=True)
            txt = (pdir / 'polish' / 'polish-input.txt').read_text()
            self.assertIn('- R2 No memes during serious story parts.\n', txt)
            self.assertNotIn('poster', txt)                                     # a retired rule is not followed


class ABTest(unittest.TestCase):
    def test_hidden_order_score_and_reveal(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            (pdir / 'timeline.json').write_text((pdir / 'timeline.json').read_text().replace('"duration": 12.72', '"duration": 400.0'))

            def render(vdir, cfg):
                st = json.loads(Path(cfg).read_text())
                t = json.loads((vdir / 'timeline.json').read_text())
                t['zooms'] = [{'f0': 25 * 200, 'f1': 25 * 203, 'scale': 1.2, 'kind': 'punch'}] if st.get('punch') else []
                (vdir / 'timeline.json').write_text(json.dumps(t))
                return vdir / 'preview.mp4'
            test = studio.ab_make(pdir, 'punch', {'punch': True}, {'punch': False}, render=render, seed=3)
            self.assertTrue(all(45 <= e['clean'][1] - e['clean'][0] <= 90 for e in test['excerpts']))
            self.assertTrue(any(e['clean'][0] <= 200 < e['clean'][1] for e in test['excerpts']))   # where they differ
            saved = json.loads((pdir / 'abtest' / 'punch' / 'abtest.json').read_text())
            self.assertEqual(saved['excerpts'][0]['shown_as'], test['excerpts'][0]['shown_as'])
            view = studio.ab_view(saved)
            self.assertIsNone(view['a'])
            self.assertNotIn('shown_as', view['excerpts'][0])                   # hidden until the end
            for e in saved['excerpts']:
                a_is = next(k for k, v in e['shown_as'].items() if v == 'a')
                view = studio.ab_judge(pdir, 'punch', e['n'], a_is)             # you prefer A every time
            self.assertTrue(view['revealed'])
            self.assertEqual(view['result'], {'a': len(saved['excerpts']), 'b': 0, 'same': 0})


class Handoff(unittest.TestCase):
    def test_command_quoted_and_hints(self):
        with tempfile.TemporaryDirectory() as d:
            pdir = make_project(d)
            final = Path(d) / "my final's video.mp4"
            final.write_bytes(b'x')
            path, cmd = studio.shorts(pdir, str(final))
            self.assertIn(f'"{final}"' if os.name == 'nt' else str(final).replace("'", "'\\''"), cmd)  # Windows: "..." 
            self.assertEqual(studio.clipkaro_command("/home/u/my final's video.mp4", False),
                             "python3 run.py fetch '/home/u/my final'\\''s video.mp4'")
            self.assertEqual(studio.clipkaro_command(r'C:\Videos\my final.mp4', True), r'python run.py fetch "C:\Videos\my final.mp4"')
            self.assertIn('Ramayana trailer', path.read_text())


class Server(unittest.TestCase):
    """The page's safety (as PostKaro's tests do), Range for seeking, and the API."""

    def setUp(self):
        from starlette.testclient import TestClient
        from editkaro import studio_server
        self.tmp = tempfile.TemporaryDirectory()
        self.pdir = make_project(self.tmp.name)
        (self.pdir / 'studio').mkdir()
        (self.pdir / 'studio' / 'proxy.mp4').write_bytes(bytes(range(256)) * 40)
        self.st = studio_server.Studio(self.pdir, 8765, key='k123', runner=lambda s: (0, 'ok'))
        self.app = studio_server.make_app(self.st)
        self.c = TestClient(self.app, base_url='http://127.0.0.1:8765')
        self.p = mock.patch('editkaro.polish.music_tracks', return_value={'chill': []})
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_safety(self):
        from starlette.testclient import TestClient
        self.assertEqual(self.c.get('/api/project').status_code, 403)          # no key
        r = self.c.get('/?k=k123', follow_redirects=False)
        self.assertEqual(r.status_code, 303)                                     # the key leaves the address bar
        self.assertIn('samesite=strict', r.headers['set-cookie'].lower())
        self.assertEqual(self.c.get('/api/project').status_code, 200)           # the cookie from now on
        evil = TestClient(self.app, base_url='http://evil.example:8765')
        evil.cookies.set('ek', 'k123')
        self.assertEqual(evil.get('/api/project').status_code, 403)             # wrong Host (DNS rebinding)
        body = {'base': studio.base(self.pdir), 'changes': []}
        self.assertEqual(self.c.post('/api/apply', json=body).status_code, 403)  # a change needs the header too
        self.assertEqual(self.c.post('/api/apply', json=body, headers={'x-editkaro': 'k123',
                                                                        'origin': 'http://evil.example'}).status_code, 403)
        self.assertEqual(self.c.get('/media/..%2Fcut.json').status_code, 404)    # ids, never paths
        self.assertEqual(self.c.get('/media/strip-..%5C..%5Ccut.jpg').status_code, 404)   # nor a Windows path
        self.assertEqual(self.c.get('/media/ab/..%5C..%5Cx/1/1').status_code, 404)

    def test_binds_to_this_laptop_only(self):
        from editkaro import studio_server
        with mock.patch('uvicorn.run') as run, mock.patch('webbrowser.open'):
            studio_server.serve(self.pdir, 8766, open_browser=False)
        self.assertEqual(run.call_args.kwargs['host'], '127.0.0.1')

    def test_range_for_seeking(self):
        self.c.get('/?k=k123')
        r = self.c.get('/media/proxy.mp4', headers={'Range': 'bytes=100-199'})
        self.assertEqual(r.status_code, 206)
        self.assertEqual(r.content, (bytes(range(256)) * 40)[100:200])

    def test_decisions_apply_and_job(self):
        self.c.get('/?k=k123')
        d = self.c.get('/api/decisions').json()
        self.assertEqual(len(d['decisions']), 11)
        h = {'x-editkaro': 'k123', 'origin': 'http://127.0.0.1:8765'}
        r = self.c.post('/api/apply', json={'base': d['base'], 'changes': [
            {'id': 'c1', 'kind': 'text', 'target': 'T01', 'action': 'edit', 'text': 'Ramayana'}]}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['steps'][0], ['polish', '--build'])
        for _ in range(100):
            j = self.c.get('/api/job').json()
            if not j['running']:
                break
            time.sleep(0.02)
        self.assertEqual(j['done'], 'ok')
        r = self.c.post('/api/apply', json={'base': d['base'], 'changes': []}, headers=h)
        self.assertEqual(r.status_code, 409)                                     # the page's base is old now
        self.assertIn('reload', r.json()['error'])
        self.assertEqual(self.c.get('/api/candidates/P1').json()['candidates'][2]['value'], 'C3')


if __name__ == '__main__':
    unittest.main()
