"""2.1.2: the picture model and the text reader on the graphics card; EK-016 phase 1: card.py, where every step asks for
the card, and its list (`python run.py gpu`). No card is needed here: fakes stand in."""
import os
import sys
import tempfile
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
        card._READS.clear()
        card._WRITES.clear()
        with ffmpeg(False):
            self.assertEqual(card.ffmpeg_args('blur-video', 'a.mp4'), {'read': [], 'write': None})
            with mock.patch.object(render, '_ENCODER', {}), mock.patch.dict(os.environ, {'EDITKARO_ENCODER': ''}):
                self.assertEqual(render.video_encoder('auto')[1], 'libx264')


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
                mock.patch.object(gpu, 'cuda_device_count', return_value=int(cuda)), \
                mock.patch.object(card, 'writes', return_value=works), mock.patch.object(card, 'reads_at_all', return_value=works):
            return {key: (on, why) for _, key, on, why in card.listing(cfg or {}, tried)}

    def test_every_model_and_job_and_a_reason_for_every_processor(self):
        for kw in ({}, {'cuda': False, 'works': False, 'installed': False}, {'system': 'posix'}, {'tried': lambda key: False}):
            rows = self.rows(**kw)
            self.assertEqual(set(rows), set(card.MODELS) | set(card.JOBS))
            self.assertEqual([k for k, (on, why) in rows.items() if not on and not why], [], kw)

    def test_the_card_and_the_ways_back(self):
        rows = self.rows()
        self.assertEqual([k for k, (on, _) in rows.items() if on],
                         ['speech', 'pictures', 'words', 'outline', 'blur-video', 'recording', 'save-video', 'upload-video', 'teaser'])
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
            for key in re.findall(r"hw\.(?:used|ffmpeg_args)\('([a-z0-9-]+)'", f.read_text(encoding='utf-8')):
                self.assertIn(key, known, f.name)
        for key in ('siglip-text', 'palm', 'hand', 'expressions'):                               # vision._session's names
            self.assertIn(key, known)


if __name__ == '__main__':
    unittest.main()
