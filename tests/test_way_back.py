"""EK-052's way back: with its four settings set back ("stream_teaser": "words", "teaser_words": false, "joke_stranger": false, "fun_from_picture": false) a stream's
project is made letter by letter as before it: the input of the choice, the list, the opening's lines and its frames, the writer's block, the judge's input and
what is kept of its answer. The fingerprints in tests/data/before-ek052.json were made by the code before EK-052 (45b5ade). Made-up Ramayan scenes.

    python run.py test
    python tests/test_way_back.py --write        after a later task changed one of these texts on purpose: the fingerprints again
"""
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from editkaro import autopilot, morevideos, stream, timeline as tlm  # noqa: E402
from editkaro import funjokes as fj  # noqa: E402
from editkaro.common import CACHE, load_json, save_json  # noqa: E402
from tests import test_funjokes, test_gaming_cut, test_morevideos  # noqa: E402

BACK = {'stream_teaser': 'words', 'teaser_words': False, 'joke_stranger': False, 'fun_from_picture': False, 'fun_score': False}      # (the last one: EK-053)
DATA = ROOT / 'tests' / 'data' / 'before-ek052.json'


def texts(tmp):
    """Everything a stream's project says and writes on its way, as texts without the folder and the day."""
    tmp, out = Path(tmp), {}
    folders = {'TMP': tmp, 'CACHE': CACHE, 'EDITKARO': ROOT}

    def told(x):
        t = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1, sort_keys=True)
        for name, d in folders.items():
            for f in {str(d), d.as_posix(), str(d.resolve()), d.resolve().as_posix()}:
                t = t.replace(f.replace('\\', '\\\\'), name).replace(f, name)
        t = t.replace('\\\\', '/').replace('\\', '/')                                         # (the same on Linux and on a Mac)
        return re.sub(r'20\d\d-\d\d-\d\d(T[\d:]+)?', 'DAY', t)

    def quiet(fn, *a):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            got = fn(*a)
        return got, said.getvalue()
    with mock.patch.object(morevideos, 'OUTPUT', tmp), mock.patch.object(autopilot, 'OUTPUT', tmp), mock.patch('editkaro.funfresh.tell', return_value=None):
        p = test_morevideos.make_stream(tmp / 'lanka', first=False)
        quiet(stream.step, p)
        out['the choice\'s input'] = told((p / 'stream' / 'choose-input.txt').read_text(encoding='utf-8'))
        save_json(p / 'stream' / 'choice.json', test_morevideos.DATA['choice'])
        _, said = quiet(stream.step, p)
        out['what is said of the list'] = told(said)
        out['the list'] = told({k: v for k, v in load_json(stream.path_of(p, 1)).items() if k not in ('key', 'made')})
        dst, _ = quiet(stream.approve, p, 'haan')
        out['the opening\'s lines'] = told(stream.opening_lines(dst))
        out['the project'] = told({k: v for k, v in load_json(dst / 'project.json').items() if k != 'mode'})
    ws = [{'w': w, 's': a + 0.4 * i, 'e': a + 0.4 * i + 0.3, 'p': 0.3, 'part': 0} for a, line in ((1.0, 'chalo shuru karte hain'), (46.0, 'bas ho gaya pul')) for i, w in enumerate(line.split())]
    pj = {**test_gaming_cut.project(60.0), 'stream': {'from': 'lanka', 'to': 60, 'scenes': []}}
    op = {'kind': 'cold_open', 'parts': [{'from': 'L2', 'to': 'L2', 'range': [46.0, 47.5], 'say': 'bas ho gaya pul'}]}
    tl = test_gaming_cut.build(pj, ws, {'groups': [], 'game': {'v': 1, 'list': []}}, {'opening': op}, {'cold_open_break': False})[0]
    out['the cut with its opening'] = told({k: v for k, v in tlm.with_cold_open(tl).items() if k != 'built'})

    class One(test_funjokes.Jokes):
        def runTest(self):
            two = {**test_funjokes.entry('U2'), 'anchor': {'line': 'L3', 'say': 'stones'}, 'item': None, 'sound': False}
            _, text = self.ask(test_funjokes.entry(), two)
            out['the judge\'s input'] = here(text)
            self.answer(U1='Visa nahi laga.', U2='none')
            out['what is kept of its answer'] = here([{k: v for k, v in r.items() if k not in ('day', 'rec')} for r in fj.memory(self.p)])      # ("rec": one number more since EK-055, the recording's second)
            out['the check'] = here(self.check(test_funjokes.entry(), two)[:2])
            out['the writer\'s block'] = here(fj.lines(self.p))
    one = One()

    def here(x):
        folders['TMP'] = one.dir
        return told(x)
    got = unittest.TestResult()
    settings = test_funjokes.fj.settings
    with mock.patch.object(test_funjokes.Jokes, 'setUp', _with(settings, test_funjokes.Jokes.setUp)):
        one.run(got)
    if not got.wasSuccessful():
        raise AssertionError(''.join(t for _, t in got.failures + got.errors))
    return out


def _with(settings, setup):
    """The jokes' tests bring settings of their own: here they are the four of BACK."""
    def fresh(self):
        setup(self)
        self.cfg.update({k: v for k, v in settings().items() if k in BACK})
    return fresh


def prints(got):
    return {k: hashlib.sha256(v.encode('utf-8')).hexdigest() for k, v in got.items()}


def made():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'back.json'
        f.write_text(json.dumps(BACK), encoding='utf-8')
        with mock.patch.dict(os.environ, {'EDITKARO_SETTINGS': str(f), 'EDITKARO_LOCAL_SETTINGS': 'off'}):
            (Path(d) / 'output').mkdir()
            return texts(Path(d) / 'output')


class TheWayBack(unittest.TestCase):
    def test_a_streams_project_is_made_letter_by_letter_as_before(self):
        now = made()
        self.assertEqual(prints(now), json.loads(DATA.read_text(encoding='utf-8')))
        for k in ('the choice\'s input', 'the judge\'s input'):
            for x in ('OPENING: ', 'BEST TO SEE', 'the last words heard'):
                self.assertNotIn(x, now[k])

    def test_the_settings_do_make_a_difference(self):
        with mock.patch.dict(BACK, {'stream_teaser': 'words', 'teaser_words': True, 'joke_stranger': True, 'fun_from_picture': True}):      # (the choice of this stream has no "seen")
            now, before = prints(made()), json.loads(DATA.read_text(encoding='utf-8'))
        self.assertEqual({k for k in now if now[k] != before[k]}, {'the judge\'s input', 'the check', 'the writer\'s block'})


if __name__ == '__main__':
    if '--write' in sys.argv:
        DATA.write_text(json.dumps(prints(made()), indent=1) + '\n', encoding='utf-8')
        print(DATA)
    else:
        unittest.main()
