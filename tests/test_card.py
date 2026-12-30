"""2.1.2: the picture model and the text reader on the graphics card; EK-016 phase 1: card.py, where every step asks for
the card, and its list (`python run.py gpu`). No card is needed here: fakes stand in."""
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import bgblur, card, gpu, moments, render, vision


class FakeSession:
    """Answers with its own number; `fail_after`: the card stops after so many runs."""

    def __init__(self, mark, fail_after=None):
        self.mark, self.left, self.runs = mark, fail_after, 0

    def run(self, names, feed):
        self.runs += 1
        if self.left is not None:
            if self.left <= 0:
                raise RuntimeError('887A0006 The GPU will not respond')
            self.left -= 1
        out = np.zeros((len(feed['pixel_values']), 768), np.float32)
        out[:, self.mark] = 1
        return [out]


def pics(n):
    return [np.zeros((224, 224, 3), np.uint8)] * n


class Card(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(vision._LOADED, clear=True), mock.patch.dict(os.environ, {'EDITKARO_CARD': ''})):
            p.start()
            self.addCleanup(p.stop)

    def on_card(self, value=True):
        vision._LOADED['card'] = value

    def test_the_card_only_on_windows_when_wanted_and_when_the_add_on_has_it(self):
        def asked(name='nt', cfg=None, providers=('DmlExecutionProvider', 'CPUExecutionProvider'), ready=True):
            vision._LOADED.pop('card', None)
            ort = types.SimpleNamespace(get_available_providers=lambda: list(providers))
            with mock.patch.object(vision, 'os', types.SimpleNamespace(name=name, environ=os.environ, cpu_count=os.cpu_count)), \
                    mock.patch.object(vision, 'settings', return_value=cfg or {}), \
                    mock.patch.object(bgblur, 'gpu_ready', return_value=ready), \
                    mock.patch.dict(sys.modules, {'onnxruntime': ort}):
                return vision.card()
        self.assertTrue(asked())
        self.assertFalse(asked(cfg={'vision_gpu': False}))                       # the way back
        self.assertFalse(asked(name='posix'))
        self.assertFalse(asked(ready=False))
        self.assertFalse(asked(providers=('CPUExecutionProvider',)))
        os.environ['EDITKARO_CARD'] = 'off'                                      # the tests
        self.assertFalse(asked())

    def test_the_card_makes_full_quality_prints_else_the_processor(self):
        self.on_card()
        with mock.patch.object(vision, '_card_session', return_value=FakeSession(1)), \
                mock.patch.object(vision, '_session', return_value=FakeSession(2)):
            self.assertEqual(vision.image_prints(pics(20)).argmax(axis=1).tolist(), [1] * 20)
            self.assertEqual(vision.print_model(), vision.FULL)
        vision._LOADED.pop('pictures')
        with mock.patch.object(vision, '_card_session', return_value=None), \
                mock.patch.object(vision, '_session', return_value=FakeSession(2)):
            self.assertEqual(vision.image_prints(pics(3)).argmax(axis=1).tolist(), [2] * 3)
            self.assertEqual(vision.print_model(), vision.SMALL)

    def test_a_card_that_stops_halfway_the_whole_video_by_the_processor(self):
        self.on_card()
        with mock.patch.object(vision, '_card_session', return_value=FakeSession(1, fail_after=1)), \
                mock.patch.object(vision, '_session', return_value=FakeSession(2)), mock.patch('builtins.print'):
            self.assertEqual(vision.image_prints(pics(40)).argmax(axis=1).tolist(), [2] * 40)    # never half and half
            self.assertEqual(vision.print_model(), vision.SMALL)

    def test_a_card_too_slow_or_failing_is_no_card(self):
        slow = types.SimpleNamespace(run=lambda *a: __import__('time').sleep(0.05))
        ort = types.SimpleNamespace(SessionOptions=types.SimpleNamespace, ExecutionMode=types.SimpleNamespace(ORT_SEQUENTIAL=1),
                                    InferenceSession=mock.Mock(return_value=slow))
        with mock.patch.object(vision, 'model_file', return_value=Path('m.onnx')), mock.patch.object(vision, '_ort', return_value=ort):
            self.assertIs(vision._card_session('siglip-vision-card'), slow)
            with mock.patch.object(vision, 'CARD_SLOWEST', 0.001):
                self.assertIsNone(vision._card_session('siglip-vision-card'))
            ort.InferenceSession.side_effect = RuntimeError('no card')
            with mock.patch('builtins.print'):
                self.assertIsNone(vision._card_session('siglip-vision-card'))
            for call in ort.InferenceSession.call_args_list:                      # never a device by number
                self.assertEqual(call.kwargs['providers'], ['DmlExecutionProvider', 'CPUExecutionProvider'])

    def test_the_text_reader_goes_on_with_the_processor_when_the_card_stops(self):
        self.on_card()
        good = types.SimpleNamespace(boxes=[[(0, 0), (50, 0), (50, 100), (0, 100)]], txts=['DOOM'], scores=[0.9])

        def engine(side=960):
            if not vision._LOADED.get('ocr-processor'):
                return mock.Mock(side_effect=RuntimeError('887A0006'))
            return lambda img: good
        with mock.patch.object(vision, 'ocr_engine', side_effect=engine):
            self.assertEqual(vision.read_text(np.zeros((100, 100, 3), np.uint8))[:2], (0.5, 'DOOM'))
        self.on_card(False)
        vision._LOADED.pop('ocr-processor')
        with mock.patch.object(vision, 'ocr_engine', side_effect=engine):         # no card: as before
            self.assertEqual(vision.read_text(np.zeros((100, 100, 3), np.uint8)), (0.0, '', []))


class OldPrints(unittest.TestCase):
    """A video the small model studied before is studied again on the card: its pictures only."""

    def setUp(self):
        import cv2
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.video, self.folder = Path(d.name) / 'v.avi', Path(d.name) / 'v'
        w = cv2.VideoWriter(str(self.video), cv2.VideoWriter_fourcc(*'MJPG'), 10, (64, 48))
        for k in range(30):
            w.write(np.full((48, 64, 3), 60 + k, np.uint8))
        w.release()
        self.folder.mkdir()
        self.rows = [{'t': 0.5, 'shot': 0, 'dark': False, 'text': 0.3}, {'t': 1.5, 'shot': 0, 'dark': False, 'text': 0.0}]
        self.old()

    def old(self, model=vision.SMALL):
        moments.save_json(self.folder / 'frames.json', {'model': model, 'fps': 10.0, 'shots': [[0.0, 3.0]], 'frames': self.rows})
        np.save(self.folder / 'frames.npy', np.zeros((2, 768), np.float16))

    def study(self, kind, new=1.0):
        with mock.patch.object(vision, 'print_model', return_value=kind), \
                mock.patch.object(vision, 'image_prints', side_effect=lambda im: np.full((len(im), 768), new, np.float32)) as made, \
                mock.patch.object(vision, 'read_text', side_effect=AssertionError('its title cards are known')):
            fp = moments.fingerprint(self.video, self.folder)
        return fp, made.call_count

    def test_made_again_on_the_card_keeping_its_shots_and_title_cards(self):
        fp, n = self.study(vision.FULL)
        self.assertEqual((n, fp['model'], fp['frames'], float(fp['prints'][0, 0])), (1, vision.FULL, self.rows, 1.0))
        fp, n = self.study(vision.FULL)                                           # and never twice
        self.assertEqual((n, float(fp['prints'][0, 0])), (0, 1.0))
        fp, n = self.study(vision.SMALL)                                          # the card gone: the better ones stay
        self.assertEqual((n, fp['model']), (0, vision.FULL))

    def test_left_alone_without_the_card_or_without_its_video(self):
        self.assertEqual(self.study(vision.SMALL)[1], 0)
        self.video.unlink()
        fp, n = self.study(vision.FULL)
        self.assertEqual((n, fp['model']), (0, vision.SMALL))


def fake_ort(have, fails=(), got=None):
    """An onnxruntime with these parts; a model on one of `fails` raises. Its sessions remember their providers."""
    class Sess:
        def __init__(self, path, options=None, providers=None):
            if providers[0] in fails:
                raise RuntimeError('out of memory')
            self.options, self.providers = options, providers

        def get_providers(self):
            return got or self.providers
    return types.SimpleNamespace(get_available_providers=lambda: list(have), InferenceSession=Sess,
                                 SessionOptions=types.SimpleNamespace, ExecutionMode=types.SimpleNamespace(ORT_SEQUENTIAL=1))


DML, CUDA, CPU = 'DmlExecutionProvider', 'CUDAExecutionProvider', 'CPUExecutionProvider'
BUSY = {'name': 'Card', 'driver': '1', 'total_mb': 4096, 'used_mb': 2900, 'busy': 80}
QUIET = {**BUSY, 'used_mb': 100, 'busy': 0}


class OnePlaceForTheCard(unittest.TestCase):
    """EK-016 phase 1: card.session and card.ffmpeg_args."""

    def setUp(self):
        for p in (mock.patch.object(card, '_USED', set()), mock.patch.object(card, '_READS', {}),
                  mock.patch.object(card, '_WRITES', {})):
            p.start()
            self.addCleanup(p.stop)

    def session(self, ort, now=QUIET, system='nt', **kw):
        with mock.patch.dict(sys.modules, {'onnxruntime': ort}), mock.patch.object(card, 'state', return_value=now), \
                mock.patch.object(card, 'os', types.SimpleNamespace(name=system, environ=os.environ)), \
                mock.patch.object(card, 'sys', types.SimpleNamespace(platform='win32' if system == 'nt' else 'linux')), \
                mock.patch.object(bgblur, 'gpu_ready', return_value=True) as add_on, \
                mock.patch.object(gpu, 'enable_nvidia_libs') as libs, mock.patch.object(card, 'clock') as clock, \
                mock.patch('builtins.print'):
            s = card.session('m.onnx', 'voice', **kw)
        self.assertEqual((add_on.called, libs.called), (system == 'nt', system != 'nt') if s.on_gpu else (add_on.called, libs.called))
        self.noted = clock.call_args.kwargs
        return s

    def test_directml_on_windows_cuda_on_linux(self):
        s = self.session(fake_ort([DML, CPU]))
        self.assertEqual((s.on_gpu, s.providers), (True, [DML, CPU]))
        self.assertFalse(s.options.enable_mem_pattern)                           # DirectML's own requirement
        self.assertEqual(self.noted, {'card': 'voice'})
        card._USED.clear()
        s = self.session(fake_ort([CUDA, CPU]), system='posix')
        self.assertEqual((s.on_gpu, s.providers), (True, [CUDA, CPU]))

    def test_the_processor_when_the_card_is_not_wanted_busy_missing_or_failing(self):
        both = fake_ort([DML, CPU])
        for ort, now, kw in ((both, QUIET, {'want_card': False}), (both, BUSY, {}), (fake_ort([CPU]), QUIET, {}),
                             (fake_ort([DML, CPU], fails=[DML]), QUIET, {}),
                             (fake_ort([DML, CPU], got=[CPU]), QUIET, {}),       # onnxruntime left the card by itself
                             (both, QUIET, {'trial': lambda s: False})):         # too slow there
            card._USED.clear()
            s = self.session(ort, now, options=lambda o: 'the processor options', **kw)
            self.assertEqual((s.on_gpu, s.providers, s.options), (False, [CPU], 'the processor options'))
            self.assertEqual(self.noted, {'processor': 'voice'})
        card._USED.clear()
        self.assertTrue(self.session(both, BUSY, if_free=False).on_gpu)          # the steps that never asked: as before

    def test_is_the_card_free(self):
        self.assertTrue(card.free(QUIET))
        self.assertFalse(card.free(BUSY))
        self.assertFalse(card.free({**QUIET, 'busy': 97}))                       # a game with little memory in use
        with mock.patch.object(card.subprocess, 'run', side_effect=FileNotFoundError):    # no NVIDIA card: nothing to ask
            self.assertIsNone(card.state())
            self.assertTrue(card.free())
        said = types.SimpleNamespace(stdout='NVIDIA Card, 610.60, 4096, 2900, [N/A]\n')
        with mock.patch.object(card.subprocess, 'run', return_value=said):
            self.assertEqual(card.state(), {'name': 'NVIDIA Card', 'driver': '610.60', 'total_mb': 4096, 'used_mb': 2900, 'busy': 0})

    def test_a_video_job_reads_and_writes_on_the_card_only_where_it_can(self):
        def ffmpeg(works):
            return mock.patch.object(card.subprocess, 'run', return_value=types.SimpleNamespace(returncode=0 if works else 1, stderr=b''))
        with ffmpeg(True) as run:
            self.assertEqual(card.ffmpeg_args('blur-video', 'a.mp4'), {'read': ['-hwaccel', 'cuda'], 'write': 'hevc_nvenc'})
            self.assertEqual(card.ffmpeg_args('recording', 'a.mp4'), {'read': ['-hwaccel', 'cuda'], 'write': None})
            self.assertEqual(card.ffmpeg_args('fit', 'a.mp4'), {'read': [], 'write': None})      # not moved yet
            self.assertEqual(run.call_count, 2)                                  # tried once a file and an encoder
        with ffmpeg(True), mock.patch.dict(os.environ, {'EDITKARO_CARD': ''}), \
                mock.patch.object(card, 'settings', return_value={}):
            read, vf = card.sampled('recording', 'a.mp4', 10, 1280, 720)         # the pictures nobody looks at stay there
            self.assertEqual(read, ['-hwaccel', 'cuda', '-hwaccel_output_format', 'cuda'])
            self.assertEqual(vf, 'fps=10,hwdownload,format=nv12,scale=1280:720')
            with mock.patch.object(card, 'settings', return_value={'video_gpu': False}):
                self.assertEqual(card.sampled('recording', 'a.mp4', 10, 1280, 720),
                                 (['-hwaccel', 'cuda'], 'fps=10,scale=1280:720'))
        card._READS.clear()
        card._WRITES.clear()
        with ffmpeg(False):
            self.assertEqual(card.sampled('recording', 'a.mp4', 10, 1280, 720), ([], 'fps=10,scale=1280:720'))
            self.assertEqual(card.ffmpeg_args('blur-video', 'a.mp4'), {'read': [], 'write': None})
            with mock.patch.object(render, '_ENCODER', {}), mock.patch.dict(os.environ, {'EDITKARO_ENCODER': ''}):
                self.assertEqual(render.video_encoder('auto')[1], 'libx264')


def two_places(slow=0.0, fast=0.0, off=0.0, stops_after=None, have=(DML, CPU), fails=()):
    """An onnxruntime whose model needs `slow` seconds a question on the processor and `fast` on the card, where its
    answers are `off` higher; `stops_after`: the card stops after so many questions."""
    ort = fake_ort(have, fails)

    class Sess(ort.InferenceSession):
        asked = 0

        def get_inputs(self):
            return [types.SimpleNamespace(name='x', shape=[1, 4, 4, 3])]

        def run(self, names, feed):
            on_card = self.providers[0] != CPU
            if on_card:
                Sess.asked += 1
                if stops_after is not None and Sess.asked > stops_after:
                    raise RuntimeError('887A0006 The GPU will not respond')
            time.sleep(fast if on_card else slow)
            return [np.array([float(np.sum(feed['x'])) * (1 + (off if on_card else 0))], np.float32)]
    ort.InferenceSession = Sess
    ort.__version__ = '1.0'
    return ort


class TriesItself(unittest.TestCase):
    """EK-016 phase 2: a small model is tried once on this computer's card, and stays where it was better."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / 'm.onnx'
        self.file.write_bytes(b'12345')
        for p in (mock.patch.object(card, '_USED', set()), mock.patch.dict(os.environ, {'EDITKARO_CARD': ''}),
                  mock.patch.object(card, 'card_file', return_value=self.folder / 'card.json'),
                  mock.patch.object(card, 'add_on_here', return_value=True)):
            p.start()
            self.addCleanup(p.stop)

    def open(self, ort, now=QUIET, cfg=None, again=False):
        card._USED.clear()
        with mock.patch.dict(sys.modules, {'onnxruntime': ort}), mock.patch.object(card, 'state', return_value=now), \
                mock.patch.object(bgblur, 'gpu_ready', return_value=True), \
                mock.patch.object(gpu, 'enable_nvidia_libs'), mock.patch.object(card, 'clock') as clock, \
                mock.patch.object(card, 'settings', return_value=cfg or {}), mock.patch('builtins.print') as said:
            s = card.model(self.file, 'palm', card.picture_exam(4), again=again)
            answer = s.run(None, {'x': np.ones((1, 4, 4, 3), np.float32)})[0][0]
        self.said = ' '.join(str(c.args[0]) for c in said.call_args_list if c.args)
        self.noted = [c.kwargs for c in clock.call_args_list]
        return s, answer

    def test_faster_with_the_same_answers_moves_and_is_tried_only_once(self):
        ort = two_places(slow=0.1, fast=0.0)
        s, answer = self.open(ort)
        self.assertTrue(s.on_gpu)
        self.assertEqual(answer, 48)
        self.assertEqual(self.noted, [{'card': 'palm'}])                         # (the try itself is not a use)
        v = card.verdict('palm')
        self.assertTrue(v['on'] and v['ms'][1] < v['ms'][0] and v['apart'] == 0)
        self.assertIn('trying', self.said)
        s, _ = self.open(ort)
        self.assertTrue(s.on_gpu)
        self.assertNotIn('trying', self.said)
        self.open(ort, now={**QUIET, 'driver': '2'})                             # another driver: tried again
        self.assertIn('trying', self.said)

    def test_slower_or_different_or_refused_stays_on_the_processor_with_the_reason(self):
        for ort, why in ((two_places(slow=0.0, fast=0.1), 'not faster there'),
                         (two_places(slow=0.1, off=0.05), 'come out different'),
                         (two_places(slow=0.1, fails=[DML]), 'refused'),
                         (two_places(slow=0.1, stops_after=2), 'stopped in it')):
            s, answer = self.open(ort, again=True)
            self.assertFalse(s.on_gpu)
            self.assertEqual(answer, 48)
            self.assertEqual(self.noted, [{'processor': 'palm'}])
            self.assertIn(why, card.verdict('palm')['why'])

    def test_a_busy_card_or_the_way_back_tries_nothing(self):
        ort = two_places(slow=0.1)
        for now, cfg in ((BUSY, {}), ({**QUIET, 'busy': 97}, {}), (QUIET, {'models_gpu': False})):
            s, _ = self.open(ort, now, cfg)
            self.assertFalse(s.on_gpu)
            self.assertIsNone(card.verdict('palm'))
        self.open(ort)                                                           # known now: a busy card still means the
        self.assertFalse(self.open(ort, BUSY)[0].on_gpu)                         # processor, for this run only
        self.assertTrue(self.open(ort)[0].on_gpu)

    def test_a_card_that_stops_in_the_middle_the_processor_goes_on(self):
        ort = two_places(slow=0.1)
        s, _ = self.open(ort)
        with mock.patch.dict(sys.modules, {'onnxruntime': ort}), mock.patch.object(card, 'clock') as clock, \
                mock.patch('builtins.print') as said:
            with mock.patch.object(s._card, 'run', side_effect=RuntimeError('removed')):
                got = [s.run(None, {'x': np.full((1, 4, 4, 3), k, np.float32)})[0][0] for k in range(3)]
        self.assertEqual(got, [0, 48, 96])                                       # nothing lost
        self.assertFalse(s.on_gpu)
        self.assertEqual(said.call_count, 1)
        self.assertEqual(clock.call_args.kwargs, {'processor': 'palm'})

    def test_all_models_on_the_card_share_one_turn(self):
        """Two asked in the same moment ended Python (24 Dec 2026)."""
        now, most, lock = [0], [0], threading.Lock()

        def slow(names, feed):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.003)
            with lock:
                now[0] -= 1
            return [1]
        both = [card.OnCard(types.SimpleNamespace(run=slow), k, None) for k in ('palm', 'expressions')]
        list(card.together(lambda k: both[k % 2].run(None, {}), range(16), workers=4))
        self.assertEqual(most, [1])

    def test_the_card_still_warm_from_our_own_step_is_asked_again(self):
        with mock.patch.object(card, 'state', side_effect=[{**QUIET, 'busy': 95}, QUIET]), \
                mock.patch.object(card.time, 'sleep') as slept:
            self.assertTrue(card.free(card.settled()))
        self.assertEqual(slept.call_count, 1)

    def test_linux_goes_through_nvidias_part(self):
        ort = two_places(slow=0.1, have=(CUDA, CPU))
        with mock.patch.object(card, 'os', types.SimpleNamespace(name='posix', environ=os.environ, cpu_count=os.cpu_count)), \
                mock.patch.object(card, 'sys', types.SimpleNamespace(platform='linux')):
            s, _ = self.open(ort)
        self.assertTrue(s.on_gpu)
        self.assertEqual(s.providers[0], CUDA)

    def test_try_now_says_why_it_cannot(self):
        with mock.patch.object(card, 'state', return_value=BUSY), mock.patch('builtins.print') as said, \
                mock.patch.object(card, 'settings', return_value={}):
            self.assertFalse(card.try_all())
        self.assertIn('another program uses the graphics card', said.call_args.args[0])
        opened = []
        with mock.patch.object(card, 'state', return_value=QUIET), mock.patch.object(card, 'settings', return_value={}), \
                mock.patch.object(card, 'openers', return_value={'palm': lambda: opened.append('palm')}):
            self.assertTrue(card.try_all())
        self.assertEqual(opened, ['palm'])

    def test_how_far_apart_two_answers_are(self):
        self.assertEqual(card.apart([[1, 2, 100]], [[1, 2, 100]]), 0)
        self.assertAlmostEqual(card.apart([[1, 2, 100]], [[1, 3, 100]]), 0.01)
        self.assertEqual(card.apart([[1, 2]], [[1, float('nan')]]), 1.0)
        self.assertEqual(card.apart([[1, 2]], [[1, 2, 3]]), 1.0)


class SeveralAtOnce(unittest.TestCase):
    def test_in_order_and_never_far_ahead(self):
        ahead, done = [], []

        def items():
            for k in range(40):
                ahead.append(k)
                yield k

        def work(k):
            time.sleep(0.002 * (k % 3))
            return k * k
        for r in card.together(work, items(), workers=3):
            done.append(r)
            self.assertLessEqual(len(ahead) - len(done), 6)
        self.assertEqual(done, [k * k for k in range(40)])

    def test_the_next_stretch_is_opened_while_one_is_worked_on(self):
        opened, closed = [], []

        def stream(n):
            def it():
                opened.append(n)
                try:
                    for k in range(5):
                        yield n, k
                finally:
                    closed.append(n)
            return it
        got = []
        for x in card.ahead([stream(n) for n in range(4)], two=True):
            got.append(x)
            time.sleep(0.005)
            self.assertLessEqual(len(opened), x[0] + 2)                          # one ahead, never all of them
        self.assertEqual(got, [(n, k) for n in range(4) for k in range(5)])
        self.assertEqual(list(card.ahead([stream(n) for n in range(4)], two=False)), got)

        def breaks():
            yield 1
            raise OSError('cut off')
        with self.assertRaises(OSError):
            list(card.ahead([breaks], two=True))
        closed.clear()
        it = card.ahead([stream(8), stream(9)], keep=1, two=True)                # left early: every ffmpeg ends
        next(it)
        it.close()
        self.assertEqual(sorted(closed), [8, 9])

    def test_one_by_one_when_switched_off_and_an_error_comes_out(self):
        me = threading.get_ident()
        self.assertEqual(set(card.together(lambda k: threading.get_ident(), range(5), workers=1)), {me})
        self.assertEqual(card.at_once({'steps_together': False}), 1)
        self.assertIn(card.at_once({}), (1, 2, 3, 4))
        with self.assertRaises(ZeroDivisionError):
            list(card.together(lambda k: 1 / (k - 3), range(9), workers=3))


class TheVideoJobs(unittest.TestCase):
    """EK-016 phase 3."""

    def test_the_card_writes_from_1080_lines_up_when_it_may(self):
        with mock.patch.dict(os.environ, {'EDITKARO_CARD': ''}), mock.patch.object(card, 'writes', return_value=True), \
                mock.patch.object(card, 'settings', return_value={}), mock.patch.object(card, '_USED', set()):
            self.assertEqual(card.x264_or_card('pieces', 1080)[1], 'h264_nvenc')
            self.assertEqual(card.x264_or_card('pieces', 720), ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18'])
            self.assertEqual(card.x264_or_card('pieces', 0)[1], 'libx264')                       # a size nobody knows
            self.assertEqual(card.x264_or_card('polish-video', 720, 16, ('-tune', 'stillimage'))[-3:], ['16', '-tune', 'stillimage'])
            with mock.patch.object(card, 'settings', return_value={'video_gpu': False}):
                self.assertEqual(card.x264_or_card('pieces', 2160)[1], 'libx264')
            with mock.patch.object(card, 'writes', return_value=False):
                self.assertEqual(card.x264_or_card('pieces', 2160)[1], 'libx264')

    def test_one_picture_of_a_big_recording_is_read_on_the_card(self):
        with mock.patch.dict(os.environ, {'EDITKARO_CARD': ''}), mock.patch.object(card, 'settings', return_value={}), \
                mock.patch.object(card, '_USED', set()), mock.patch.object(card, 'reads', return_value=['-hwaccel', 'cuda']), \
                mock.patch.object(card, 'stays', return_value='nv12') as stays:
            (read, vf), = card.one_picture('ram.mp4', 2160)
            self.assertEqual((read, vf), (['-hwaccel', 'cuda', '-hwaccel_output_format', 'cuda'], 'hwdownload,format=nv12,'))
            self.assertEqual(card.one_picture('ram.mp4', 1080), [])                 # quicker on the processor
            self.assertEqual(card.one_picture('ram.mp4', 0), [])                    # a size nobody knows
            stays.return_value = None                                               # its pictures can't stay on the card
            self.assertEqual(card.one_picture('ram.mp4', 2160), [])
            stays.return_value = 'nv12'
            with mock.patch.object(card, 'settings', return_value={'video_gpu': False}):
                self.assertEqual(card.one_picture('ram.mp4', 2160), [])

    def test_your_own_frame_is_only_read_when_nothing_hides_it(self):
        from PIL import Image
        from editkaro import storyboard as sb
        clip = {'media': 'c', 'src_in': 2.0, 'src_out': 4.0, 'rec_f': 30, 'len_f': 60, 'layout': 'full'}
        tl = {'fps': '30/1', 'width': 1920, 'height': 1080, 'zooms': [], 'markers': [],
              'media': {'c': {'path': 'forest.mp4', 'kind': 'asset'}, 'r': {'path': 'ram.mp4', 'kind': 'raw', 'height': 2160}},
              'tracks': {'V1': [{'media': 'r', 'src_in': 0.0, 'rec_f': 0, 'len_f': 300}], 'V2': [clip]}}
        colour, asked = {'ram.mp4': (10, 200, 10), 'forest.mp4': (200, 50, 50)}, []

        def grab(path, t, w, lines=0):
            asked.append((str(path), lines))
            return Image.new('RGB', (64, 36), colour[str(path)])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sb, '_grab', grab), \
                mock.patch('editkaro.fit.as_shown', side_effect=lambda pic, *_: pic):
            look = lambda t: (asked.clear(), sb.still(Path(d), tl, t).getpixel((5, 5)), list(asked))[1:]      # noqa: E731
            self.assertEqual(look(0.5), ((10, 200, 10), [('ram.mp4', 2160)]))
            self.assertEqual(look(1.5), ((200, 50, 50), [('forest.mp4', 0)]))
            clip.update(layout='corner', box={'cx': 0.5, 'cy': 0.5, 'scale': 0.3})                 # a small one hides nothing
            self.assertEqual(look(1.5), ((10, 200, 10), [('forest.mp4', 0), ('ram.mp4', 2160)]))
            tl['markers'] = [{'by': 'broll', 'color': 'purple', 'frame': 150, 'dur': 2.0, 'id': 'P2', 'what': 'the bridge'}]
            self.assertEqual(look(5.5), ((76, 29, 149), []))                        # a purple card covers all of it

    def test_clips_of_another_shape_are_made_three_at_a_time_each_once(self):
        from editkaro import fit
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        media, items = {}, []
        for k in range(6):
            p = Path(folder.name) / f'{k}.mp4'
            p.touch()
            media[f'm{k}'] = {'path': str(p), 'fps': '30/1'}
            items += [{'media': f'm{k}', 'src_in': 0.0, 'src_out': 2.0, 'layout': 'full'}] * 2          # each used twice
        items += [{'media': 'm0', 'src_in': 5.0, 'src_out': 6.0, 'ring': 1}, {'media': 'm1', 'src_in': 5.0, 'src_out': 6.0,
                  'box': {'scale': 0.3}, 'layout': 'corner'}, {'media': 'gone', 'src_in': 0.0, 'src_out': 1.0}]
        now, most, made, lock = [0], [0], [], threading.Lock()

        def fake(src, a, b, *rest):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
                made.append((src, a, b))
            time.sleep(0.01)
            with lock:
                now[0] -= 1
        tl = {'width': 1920, 'height': 1080, 'media': media, 'tracks': {'V2': items}}
        with mock.patch.object(fit, 'fit_video', side_effect=fake), mock.patch.object(card, 'at_once', return_value=4):
            fit._made_together(tl, folder.name, 'blur')
        self.assertEqual(sorted(made), sorted((media[f'm{k}']['path'], 0.0, 2.0) for k in range(6)))
        self.assertIn(most[0], (2, 3))
        with mock.patch.object(fit, 'fit_video') as f, mock.patch.object(card, 'at_once', return_value=1):
            fit._made_together(tl, folder.name, 'blur')                          # the way back: with_fitted makes them
        f.assert_not_called()


class TheList(unittest.TestCase):
    """`python run.py gpu`: every model and video job, "card" or "processor", and why."""

    def rows(self, cfg=None, tried=lambda key: True, cuda=True, works=True, system='nt', installed=True):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        if installed:
            dll = Path(folder.name) / 'onnxruntime' / 'capi' / 'DirectML.dll'
            dll.parent.mkdir(parents=True)
            dll.touch()
        with mock.patch.object(card, 'os', types.SimpleNamespace(name=system, environ={})), \
                mock.patch.object(bgblur, 'GPU_DIR', Path(folder.name)), \
                mock.patch.object(card, 'card_file', return_value=Path(folder.name) / 'card.json'), \
                mock.patch.object(gpu, 'cuda_device_count', return_value=int(cuda)), \
                mock.patch.object(card, 'writes', return_value=works), mock.patch.object(card, 'reads_at_all', return_value=works):
            return {key: (on, why) for _, key, on, why in card.listing(cfg or {}, tried)}

    def test_every_model_and_job_and_a_reason_for_every_processor(self):
        for kw in ({}, {'cuda': False, 'works': False, 'installed': False}, {'system': 'posix'}, {'tried': lambda key: False}):
            rows = self.rows(**kw)
            self.assertEqual(set(rows), set(card.MODELS) | set(card.JOBS) | set(card.DRAWN))
            self.assertEqual([k for k, (on, why) in rows.items() if not on and not why], [], kw)

    def test_the_card_and_the_ways_back(self):
        rows = self.rows()
        self.assertIn('not tried here yet', rows['palm'][1])
        self.assertEqual([k for k, (on, _) in rows.items() if on],
                         ['speech', 'pictures', 'words', 'outline', 'blur-video', 'room-over', 'recording', 'save-video', 'upload-video',
                          'teaser', 'pieces', 'stills', 'polish-video', 'proof-page', 'screen', 'screen-closer', 'second-even'])
        self.assertEqual(self.rows({'video_gpu': False})['pieces'], (False, 'settings "video_gpu" is false'))
        rows = self.rows({'vision_gpu': False, 'device': 'cpu', 'encoder': 'x264'})
        self.assertEqual(rows['pictures'], (False, 'settings "vision_gpu" is false'))
        self.assertEqual(rows['speech'], (False, 'settings "device" is "cpu"'))
        self.assertEqual(rows['save-video'], (False, 'settings "encoder" is "x264"'))
        self.assertTrue(rows['outline'][0])
        self.assertIn('not tried yet', self.rows(tried=lambda key: None)['pictures'][1])        # its file isn't here: said
        self.assertIn('installs it', self.rows(installed=False)['pictures'][1])                 # the list installs nothing

    def test_every_job_and_model_the_code_names_is_on_the_list(self):
        import re
        known = set(card.MODELS) | set(card.JOBS)
        for f in Path(card.__file__).parent.glob('*.py'):
            for key in re.findall(r"hw\.(?:used|ffmpeg_args|model)\((?:[^,()]+(?:\([^()]*\))?, )?'([a-z0-9-]+)'", f.read_text(encoding='utf-8')):
                self.assertIn(key, known, f.name)
        for key in ('siglip-text', 'palm', 'hand', 'expressions'):                               # vision._session's names
            self.assertIn(key, known)


if __name__ == '__main__':
    unittest.main()
