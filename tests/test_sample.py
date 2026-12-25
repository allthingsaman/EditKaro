"""EK-026 "Try the sample": the check against the known answers, the pictures' plan, starting it; and, when the sample is in this
copy, the sample itself (its answers fit its video, every file has a line in LICENCES.md, it stays small).

    python run.py test -k Sample
"""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import sample  # noqa: E402

SR = 16000
# a made-up recording of 20 s: two takes of a line, "ruko", a stutter, a pause of 5 s, a last line
EXPECTED = {
    'video': 'raw.mp4', 'seconds': 20.0, 'language': 'hinglish',
    'stays': [{'name': 'a', 'text': 'Hanuman ne samudra paar kiya', 'from': 4.0, 'to': 6.0},
              {'name': 'b', 'text': 'Lanka sone ki thi', 'from': 13.0, 'to': 15.0},
              {'name': 'c', 'text': 'milte hain', 'from': 17.0, 'to': 18.5}],
    'goes': [{'name': 'a-1', 'text': 'Hanuman ne nadi paar ki', 'from': 1.0, 'to': 3.0, 'kind': 'retake', 'why': 'the first take'},
             {'name': 'cue', 'text': 'ruko', 'from': 7.0, 'to': 7.6, 'kind': 'cue', 'why': 'talking to himself'},
             {'name': 'st', 'text': 'Lanka, Lanka', 'from': 12.4, 'to': 12.9, 'kind': 'stutter', 'why': 'a stutter'}],
    'pauses': [{'from': 7.6, 'to': 12.4, 'seconds': 4.8}],
    'pictures': [{'file': '01-sea.jpg', 'what': 'the sea', 'from': 4.0, 'to': 6.0},
                 {'file': '02-lanka.jpg', 'what': 'a golden city', 'from': 13.0, 'to': 15.0}]}
RIGHT = [[3.8, 6.2], [12.95, 15.2], [16.8, 18.8]]


def quietly(f, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        got = f(*a, **k)
    return got, out.getvalue()


def timeline(ranges):
    items, t = [], 0.0
    for a, b in ranges:
        items.append({'media': 'm1', 'rec_range': [a, b], 'rec_in': round(t, 3)})
        t += b - a
    return {'tracks': {'V1': items}, 'duration': round(t, 3), 'fps': '30/1'}


class SampleCheck(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p = Path(d.name) / 'sample'
        self.p.mkdir()
        self.repo = Path(d.name) / 'repo-sample'
        self.repo.mkdir()
        (self.repo / 'expected.json').write_text(json.dumps(EXPECTED), encoding='utf-8')
        rng = np.random.default_rng(1)
        x = rng.normal(0, 0.0008, 20 * SR).astype(np.float32)          # a quiet room, a hum where he speaks
        for s in EXPECTED['stays'] + EXPECTED['goes']:
            a, b = int(s['from'] * SR), int(s['to'] * SR)
            x[a:b] += 0.2 * np.sin(np.arange(b - a) * 2 * np.pi * 180 / SR).astype(np.float32)
        sf.write(str(self.p / 'audio16k.wav'), x, SR)
        groups = [{'id': 'G1', 'kind': 'RETAKE', 'takes': {'A': {'range': [1.0, 3.1]}, 'B': {'range': [4.0, 6.0]}}, 'options': {}},
                  {'id': 'G2', 'kind': 'CUE', 'takes': {}, 'options': {'X': {'range': [7.0, 7.7]}}}]
        (self.p / 'takes.json').write_text(json.dumps({'groups': groups}), encoding='utf-8')

    def cut(self, ranges):
        (self.p / 'timeline.json').write_text(json.dumps(timeline(ranges)), encoding='utf-8')
        return quietly(sample.check, self.p, self.repo)

    def test_a_right_cut(self):
        good, said = self.cut(RIGHT)
        self.assertTrue(good, said)
        self.assertIn('3 of 3 mistakes gone, 3 of 3 good lines whole, the long pause shortened', said)

    def test_a_retake_that_stayed_is_named(self):
        good, said = self.cut([[0.9, 3.1], *RIGHT])
        self.assertFalse(good)
        self.assertIn('2 of 3 mistakes gone, 3 of 3 good lines whole', said)
        self.assertIn('still heard (2.0 s): the first take', said)

    def test_a_lost_good_line_is_named(self):
        good, said = self.cut([RIGHT[0], RIGHT[2]])
        self.assertFalse(good)
        self.assertIn('3 of 3 mistakes gone, 2 of 3 good lines whole', said)
        self.assertIn('2.0 s of a good line missing  "Lanka sone ki thi"', said)

    def test_a_clipped_word_is_named_and_a_breath_is_not(self):
        self.assertFalse(self.cut([[3.8, 5.6], *RIGHT[1:]])[0])                 # 0.4 s of the line gone
        self.assertTrue(self.cut([[4.15, 6.2], *RIGHT[1:]])[0])                 # 0.15 s: within the slack

    def test_a_stutter_is_short_so_its_slack_is_too(self):
        good, said = self.cut([RIGHT[0], [12.7, 15.2], RIGHT[2]])               # 0.2 s of the 0.5 s stutter left
        self.assertFalse(good)
        self.assertIn('a stutter', said)

    def test_the_long_pause_left_in(self):
        good, said = self.cut([RIGHT[0], [7.7, 12.35], *RIGHT[1:]])
        self.assertFalse(good)
        self.assertIn('the long pause still there', said)
        self.assertIn('left of a pause of 4.8 s', said)

    def test_silence_inside_a_good_line_may_go(self):
        x, sr = sf.read(str(self.p / 'audio16k.wav'), dtype='float32')
        x[int(4.8 * sr):int(5.5 * sr)] *= 0.002                                 # a pause in the middle of the line, cut shorter
        sf.write(str(self.p / 'audio16k.wav'), x, sr)
        self.assertTrue(self.cut([[3.8, 4.9], [5.4, 6.2], *RIGHT[1:]])[0])

    def test_before_the_cut_it_says_what_takes_found(self):
        good, said = quietly(sample.check, self.p, self.repo)
        self.assertFalse(good)
        self.assertIn('found 2 of the 3 mistakes', said)
        self.assertIn('the first take  (G1 RETAKE)', said)
        self.assertIn('a stutter: not found', said)
        self.assertIn('no cut yet', said)

    def test_a_cue_is_found_when_the_group_around_it_notes_it(self):
        takes = json.loads((self.p / 'takes.json').read_text(encoding='utf-8'))
        takes['groups'][1] = {'id': 'G5', 'kind': 'RETAKE', 'range': [4.0, 9.0], 'notes': ["cue 'ruko' at 0:07.0"],
                              'takes': {'A': {'range': [4.0, 6.0]}}}
        got = {x['name']: g for x, g in sample.found(EXPECTED, takes)}
        self.assertEqual(got['cue'], "G5's note")
        takes['groups'][-1]['notes'] = []
        self.assertIsNone({x['name']: g for x, g in sample.found(EXPECTED, takes)}['cue'])


class SamplePictures(unittest.TestCase):
    def test_each_picture_lies_on_its_words(self):
        words = [{'w': w, 's': 4.0 + k * 0.4, 'e': 4.3 + k * 0.4} for k, w in enumerate('Hanuman ne samudra paar kiya.'.split())]
        words += [{'w': w, 's': 13.0 + k * 0.5, 'e': 13.4 + k * 0.5} for k, w in enumerate('Lanka sone ki thi.'.split())]
        lines = [{'n': 7, 'i0': 0, 'i1': 4}, {'n': 9, 'i0': 5, 'i1': 8}]
        items = sample.plan_items(EXPECTED, timeline(RIGHT), words, lines)
        self.assertEqual([(i['id'], i['anchor']['line'], i['anchor']['say'], i['mine']) for i in items],
                         [('P1', 'L7', 'Hanuman ne samudra paar', '01-sea.jpg'), ('P2', 'L9', 'Lanka sone ki thi.', '02-lanka.jpg')])
        for i in items:
            self.assertTrue(i['dur_range'][0] <= i['dur'] <= i['dur_range'][1], i)
        gone = sample.plan_items(EXPECTED, timeline(RIGHT[1:]), words, lines)
        self.assertEqual([i['id'] for i in gone], ['P2'])                       # its line left the edit: no picture


class SampleStart(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)
        self.repo = self.d / 'sample'
        (self.repo / 'mine').mkdir(parents=True)
        (self.repo / 'raw.mp4').write_bytes(b'video')
        (self.repo / 'mine' / '01-sea.jpg').write_bytes(b'picture')
        (self.repo / 'expected.json').write_text(json.dumps(EXPECTED), encoding='utf-8')
        for name, value in (('FOLDER', self.repo), ('OUTPUT', self.d / 'output')):
            p = mock.patch.object(sample, name, value)
            p.start()
            self.addCleanup(p.stop)

        def ingest(files, name):
            (self.d / 'output' / name / 'project.json').write_text(json.dumps({'name': name, 'sources': [{'path': files[0]}]}),
                                                                    encoding='utf-8')
        for target, f in (('editkaro.ingest.ingest', ingest), ('editkaro.transcribe.run', lambda *a, **k: []),
                          ('editkaro.takes.run', lambda *a, **k: {})):
            p = mock.patch(target, f)
            p.start()
            self.addCleanup(p.stop)

    def test_it_is_a_project_of_its_own_and_teaches_nothing(self):
        pdir, said = quietly(sample.start)
        project = json.loads((pdir / 'project.json').read_text(encoding='utf-8'))
        self.assertEqual((pdir.name, project['sample'], project['test']), ('sample', True, True))
        self.assertTrue((pdir / 'raw.mp4').exists() and (pdir / 'mine' / '01-sea.jpg').exists())
        self.assertIn('takes.txt', said)
        from editkaro.findings import is_test
        self.assertTrue(is_test(pdir))

    def test_without_an_nvidia_card_the_words_that_came_with_it_are_used(self):
        (self.repo / 'words.json').write_text(json.dumps({'model': 'a-model', 'words': [
            {'w': 'Hanuman', 's': 4.0, 'e': 4.5, 'p': 0.9, 'part': 0}, {'w': 'aaya.', 's': 4.5, 'e': 5.0, 'p': 0.9, 'part': 0}]}), encoding='utf-8')
        with mock.patch('editkaro.gpu.cuda_device_count', return_value=0):
            pdir, said = quietly(sample.start)
            self.assertIn('Hanuman aaya.', (pdir / 'transcript' / 'transcript.txt').read_text(encoding='utf-8'))
            self.assertIn('no NVIDIA card', said)
            self.assertIn('For your own video that wait is real', said)
            self.assertEqual(json.loads((pdir / 'project.json').read_text(encoding='utf-8'))['asr_device'], 'came with the sample')
            shutil.rmtree(pdir)
            pdir, said = quietly(sample.start, listen=True)                     # asked for: this computer writes them down
            self.assertFalse((pdir / 'transcript').exists())
        with mock.patch('editkaro.gpu.cuda_device_count', return_value=1):      # with a card it is always the real thing
            shutil.rmtree(pdir)
            pdir, said = quietly(sample.start)
            self.assertFalse((pdir / 'transcript').exists())
            self.assertNotIn('NVIDIA', said)

    def test_twice_goes_on_and_again_keeps_the_old_one(self):
        pdir, _ = quietly(sample.start)
        (pdir / 'cut.json').write_text('{}', encoding='utf-8')
        _, said = quietly(sample.start)
        self.assertIn('there already', said)
        self.assertTrue((pdir / 'cut.json').exists())
        _, said = quietly(sample.start, again=True)
        self.assertFalse((pdir / 'cut.json').exists())
        old = list((self.d / 'output').glob('sample-old-*'))
        self.assertEqual(len(old), 1)
        self.assertTrue((old[0] / 'cut.json').exists())

    def test_a_project_of_yours_called_sample_is_left_alone(self):
        yours = self.d / 'output' / 'sample'
        yours.mkdir(parents=True)
        (yours / 'project.json').write_text('{"name": "sample"}', encoding='utf-8')
        pdir, _ = quietly(sample.start, again=True)
        self.assertEqual(pdir.name, 'editkaro-sample')
        self.assertEqual((yours / 'project.json').read_text(encoding='utf-8'), '{"name": "sample"}')

    def test_no_sample_in_this_copy_is_said_plainly(self):
        (self.repo / 'raw.mp4').unlink()
        out = io.StringIO()
        with contextlib.redirect_stderr(out), self.assertRaises(SystemExit):
            sample.start()
        self.assertIn('the sample is not in this copy of EditKaro (sample/raw.mp4 missing)', out.getvalue())
        self.assertFalse((self.d / 'output').exists())

    def test_the_check_needs_a_started_sample(self):
        out = io.StringIO()
        with contextlib.redirect_stderr(out), self.assertRaises(SystemExit):
            sample.the_project()
        self.assertIn('has not been started yet', out.getvalue())


def maker():
    spec = importlib.util.spec_from_file_location('make_sample', ROOT / 'sample' / 'make_sample.py')
    m = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, 'dont_write_bytecode', True):                   # (no __pycache__ in the sample's folder)
        spec.loader.exec_module(m)
    return m


class SampleScript(unittest.TestCase):
    """What the sample says (sample/make_sample.py; needs neither the voice model nor the finished files)."""

    def test_every_mistake_made_on_purpose_is_there(self):
        m = maker()
        kinds = [ln[3] for ln in m.LINES if len(ln) > 3]
        self.assertGreaterEqual(kinds.count('retake'), 3)                       # a line said three times, and one said wrong
        for kind in ('broken', 'cue', 'stutter'):
            self.assertIn(kind, kinds)
        self.assertGreaterEqual(max(ln[2] for ln in m.LINES), 5)                # the long pause

    def test_every_picture_belongs_to_a_line_that_stays_and_names_its_source(self):
        m = maker()
        stays = {ln[0] for ln in m.LINES if len(ln) == 3}
        for name, link, page, what, who, licence, crop, a, b in m.PICTURES:
            self.assertTrue({a, b} <= stays, name)
            self.assertTrue(link.startswith('https://') and page.startswith('https://') and who and licence, name)


@unittest.skipIf(sample.missing(), 'the sample itself is not in this copy: sample/' + ', sample/'.join(sample.missing() or ['']))
class TheSampleItself(unittest.TestCase):
    def test_the_answers_fit_the_video(self):
        from editkaro.common import probe
        e = sample.answers()
        info = probe(sample.FOLDER / e['video'])
        self.assertAlmostEqual(float(info['duration']), e['seconds'], delta=0.1)
        every = sorted(((x['from'], x['to']) for k in ('stays', 'goes') for x in e[k]))
        for a, b in every:
            self.assertTrue(0 <= a < b <= e['seconds'])
        for (_, b), (c, _) in zip(every, every[1:]):
            self.assertLessEqual(b, c)
        for p in e['pauses']:
            self.assertFalse(any(a < p['to'] - 0.01 and p['from'] + 0.01 < b for a, b in every), 'someone speaks in the pause')
        for p in e['pictures']:
            self.assertTrue((sample.FOLDER / 'mine' / p['file']).exists())
            self.assertTrue(any(x['from'] == p['from'] for x in e['stays']))

    def test_edited_by_its_answers_it_comes_out_right(self):
        """From the recording to the cut with the words that came with it: `takes` finds every mistake, the cut is right to
        0.2 s, and each picture lands on its words. A new version of EditKaro that gets worse at this fails here."""
        from editkaro import cut
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sample, 'OUTPUT', Path(d)), \
                mock.patch('editkaro.common.OUTPUT', Path(d)), mock.patch('editkaro.ingest.OUTPUT', Path(d)), \
                mock.patch('editkaro.sound.ensure', return_value=[]):
            pdir, said = quietly(sample.start, device='cpu')
            takes = json.loads((pdir / 'takes.json').read_text(encoding='utf-8'))
            got = sample.found(sample.answers(), takes)
            self.assertEqual([x['why'] for x, g in got if not g], [])
            keep = {'RETAKE': 'last', 'SAID_AGAIN': 'last'}
            decisions = [{'group': g['id'], 'reason': 'the last take stays', 'sure': True,
                          **({'remove': ['X']} if g['kind'] == 'FUMBLE' else
                             {'keep': [sorted(g['takes'])[-1]] if g['kind'] in keep else 'all'})} for g in takes['groups']]
            cue = next(x for x in sample.answers()['goes'] if x['kind'] == 'cue')
            (pdir / 'cut.json').write_text(json.dumps({'decisions': decisions, 'extra_removals': [
                {'range': [cue['from'] - 0.05, cue['to'] + 0.05], 'reason': 'talking to himself', 'sure': True}]}), encoding='utf-8')
            quietly(cut.run, pdir)
            good, said = quietly(sample.check, pdir)
            self.assertTrue(good, said)
            timeline = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            words, lines = (json.loads((pdir / 'transcript' / f).read_text(encoding='utf-8')) for f in ('words.json', 'sentences.json'))
            items = sample.plan_items(sample.answers(), timeline, words, lines)
            self.assertEqual(len(items), len(sample.answers()['pictures']))

    def test_every_file_has_its_line_in_the_licences(self):
        text = (sample.FOLDER / 'LICENCES.md').read_text(encoding='utf-8')
        files = [f.relative_to(sample.FOLDER).as_posix() for f in sample.FOLDER.rglob('*')
                 if f.is_file() and '__pycache__' not in f.parts]
        self.assertEqual([f for f in files if f'| `{f}` |' not in text], [])
        for f in (sample.FOLDER / 'mine').glob('*.jpg'):
            self.assertTrue(f.with_suffix('.source.txt').exists(), f'{f.name}: no .source.txt (its credit)')

    def test_it_stays_small(self):
        size = sum(f.stat().st_size for f in sample.FOLDER.rglob('*') if f.is_file())
        self.assertLess(size, 20e6)


if __name__ == '__main__':
    unittest.main()
