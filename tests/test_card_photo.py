"""EK-038: a photograph of what an NVIDIA card is asked, taken before EditKaro learned other makes of card (develop at
ed3d992): every ffmpeg command and every model's part of onnxruntime, letter by letter, in tests/data/card-nvidia.json. It must
come out the same after every change: nothing changes for NVIDIA. (No card is needed: a made-up one answers.)

    python -m tests.test_card_photo --take      takes the photograph (only when there is none: it is never taken again to
                                                make a test pass)
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import (bgblur, card, common, final, gpu, matanyone, quickwords, render, sound, streamscan, transcribe, vision,
                      voice, whotalks)

PHOTO = Path(__file__).parent / 'data' / 'card-nvidia.json'
DML, CUDA, CPU = 'DmlExecutionProvider', 'CUDAExecutionProvider', 'CPUExecutionProvider'
NVIDIA_ONLY = {'EDITKARO_CARD': '', 'EDITKARO_CHIPS': 'nvidia', 'EDITKARO_ENCODER': ''}     # (EDITKARO_CHIPS: a made-up computer
SMI = 'NVIDIA GeForce RTX 3050 Laptop GPU, 610.60, 4096, 300, 3\n'                           # for the tests: which chips it has)
W, H = 320, 180                             # the made-up recording


class Computer:
    """A computer whose ffmpeg can do everything on its NVIDIA card. It writes down every command."""

    def __init__(self):
        self.asked = []

    def run(self, cmd, **kw):
        cmd = [str(c) for c in cmd]
        self.asked.append(cmd)
        text = kw.get('text') or kw.get('encoding')
        out = SMI if cmd[0] == 'nvidia-smi' else ''
        if cmd[-1] == '-' and 'rawvideo' in cmd and 'yuv420p' in cmd:        # (two pictures laid over each other)
            return types.SimpleNamespace(returncode=0, stdout=bytes(2 * W * H * 3 // 2), stderr=b'')
        return types.SimpleNamespace(returncode=0, stdout=out if text else out.encode(), stderr='' if text else b'')


def fake_ort(opened, part=DML):
    class Options:
        pass

    class Session:
        def __init__(self, path, options=None, providers=None):
            self.providers = providers
            opened.append({'model': Path(path).name, 'providers': providers,
                           'options': {k: v for k, v in sorted(vars(options).items())} if options is not None else None})

        def get_providers(self):
            return [p if isinstance(p, str) else p[0] for p in self.providers]

        def get_inputs(self):
            return []
        get_outputs = get_inputs

        def run(self, names, feed):
            return [np.zeros((len(next(iter(feed.values()))), 768), np.float32)]
    return types.SimpleNamespace(get_available_providers=lambda: [part, CPU], InferenceSession=Session, SessionOptions=Options,
                                 ExecutionMode=types.SimpleNamespace(ORT_SEQUENTIAL='one by one'), __version__='1.24.4')


@contextlib.contextmanager
def nvidia(cfg=None, system='nt', env=None):
    """Everything outside made up: the card, ffmpeg, onnxruntime, the settings. -> (the computer, the models opened)"""
    computer, opened, cfg = Computer(), [], {**common.DEFAULT_SETTINGS, **(cfg or {})}
    folder = tempfile.TemporaryDirectory()
    there = Path(folder.name)
    (there / 'card.json').write_text('{}', encoding='utf-8')

    def a_file(name='model', *a, **kw):
        f = there / f'{name if isinstance(name, str) else "model"}.onnx'
        f.write_bytes(b'12345')
        return f
    here = [m for n, m in list(sys.modules.items()) if n.startswith('editkaro.') and getattr(m, 'settings', None) is common.settings]
    odd = types.SimpleNamespace(name=system, environ=os.environ, cpu_count=lambda: 12, path=os.path, pathsep=os.pathsep)
    with contextlib.ExitStack() as s:
        s.callback(folder.cleanup)
        for p in (mock.patch.dict(os.environ, {**NVIDIA_ONLY, **(env or {})}),
                  mock.patch.object(card.subprocess, 'run', computer.run),
                  mock.patch.object(card, '_USED', set()), mock.patch.object(card, '_READS', {}), mock.patch.object(card, '_WRITES', {}),
                  mock.patch.object(card, 'clock'), mock.patch.object(card, 'card_file', return_value=there / 'card.json'),
                  mock.patch.object(card, 'add_on_here', return_value=True), mock.patch.object(card, 'os', odd),
                  mock.patch.object(card, 'sys', types.SimpleNamespace(platform='win32' if system == 'nt' else 'linux')),
                  mock.patch.object(vision, 'os', odd), mock.patch.object(bgblur, 'os', odd),
                  mock.patch.object(render, '_ENCODER', {}), mock.patch.dict(vision._LOADED, clear=True),
                  mock.patch.object(bgblur, 'gpu_ready', return_value=True), mock.patch.object(gpu, 'enable_nvidia_libs'),
                  mock.patch.object(bgblur, 'model_file', lambda *a: a_file('rvm')),
                  mock.patch.object(vision, 'model_file', a_file), mock.patch.object(voice, 'model_file', lambda *a: a_file('voice')),
                  mock.patch.object(sound, 'model_file', lambda *a: a_file('yamnet')),
                  mock.patch.dict(sys.modules, {'onnxruntime': fake_ort(opened, DML if system == 'nt' else CUDA)}),
                  mock.patch.object(gpu, 'cuda_device_count', return_value=1),
                  contextlib.redirect_stdout(io.StringIO())):
            s.enter_context(p)
        for m in here:
            s.enter_context(mock.patch.object(m, 'settings', lambda: dict(cfg)))
        yield computer, opened


def video_jobs(cfg=None):
    """What every video job gets, and every command that was needed to find out."""
    got = {}
    with nvidia(cfg) as (computer, _):
        for job, j in card.JOBS.items():
            src = f'{job}.mp4'
            one = got[job] = {'args': card.ffmpeg_args(job, src)}
            if j.get('read'):
                one['sampled'] = card.sampled(job, src, 10, 1280, 720)
            if job == 'stills':
                one['one picture'] = {n: card.one_picture(src, n) for n in (0, 1080, 1440, 2160)}
            if j.get('write') and job not in ('blur-video', 'room-over'):
                one['small video'] = {f'{lines} lines, {crf}': card.x264_or_card(job, lines, crf, extra) for lines in (0, 720, 1080, 2160)
                                      for crf, extra in ((16, ('-tune', 'stillimage', '-pix_fmt', 'yuv420p')), (17, ('-pix_fmt', 'yuv420p')), (18, ()))}
        got['asked'] = computer.asked
        got['reads at all'] = [card.reads_at_all(), computer.asked[-1]]
    return got


def saved(cfg=None):
    """render's encoder, asked for in every way."""
    got = {}
    for want in ('auto', 'nvenc', 'x264'):
        for lines in (1080, 2160):
            with nvidia(cfg) as (computer, _):
                got[f'{want}, {lines} lines'] = [*render.video_encoder(want, lines), computer.asked]
    with nvidia(cfg, env={'EDITKARO_ENCODER': 'x264'}) as (computer, _):
        got['switched off by the environment'] = [*render.video_encoder('auto', 1080), computer.asked]
    return got


def upload(codec, height, fps):
    """final: the commands that make the upload video of an export."""
    made, folder = [], tempfile.TemporaryDirectory()
    export = Path(folder.name) / 'ramayan.mov'
    export.write_bytes(b'0' * 100)

    def ffmpeg(args, quiet=False):
        args = [str(a) for a in args]
        made.append([Path(a).name if folder.name in a else a for a in args])
        Path(args[-1]).write_bytes(b'0')
    info = {'codec': codec, 'height': height, 'width': height * 16 // 9, 'fps': fps, 'duration': 60.0, 'audio': [{'codec': 'pcm_s16le'}]}
    with folder, nvidia() as (computer, _), mock.patch.object(final, '_ffmpeg', ffmpeg), mock.patch.object(final, 'loudness', return_value=(-20.0, -3.0)), \
            mock.patch.object(render, 'finish_audio', lambda wav, m4a, dur: m4a), mock.patch.object(final, '_length', return_value=60.0):
        final.make_upload(Path(folder.name) / 'ramayan', export, info)
        return [made, computer.asked]


def blur():
    """bgblur: the copy's format, how a stretch is read, laid over and written, with and without the card."""
    fps, got = Fraction(60000, 1001), {}
    for name, cfg in (('as it is', {}), ('"video_gpu": false', {'video_gpu': False})):
        with nvidia(cfg) as (computer, _):
            enc = bgblur.encoder()
            on = bgblur.on_card('ram.mp4', W, H, enc)
            read, ins, pipe_in, own, amap, end = bgblur.part_args('ram.mp4', 'ram.wav', 12.5, 600, fps, enc, on)
            got[name] = {'encoder': enc, 'on the card': on, 'read': read, 'in': ins, 'own': own, 'end': end,
                         'over': bgblur.laid_over(own, pipe_in, fps, W, H, on), 'asked': computer.asked}
            got[name]['a sharp stretch'] = (bgblur.sharp_stretch('ram.mp4', 'ram.wav', 1.0, 60, fps, 'out.mov', enc, on), computer.asked[-1])[1]
    with nvidia():
        got['edit copies'] = bgblur.encoder(['-c:v', 'dnxhd'])
    return got


def stream():
    """streamscan: who reads a stream, and how."""
    cam = {'x': 10, 'y': 20, 'w': 320, 'h': 240}
    with nvidia() as (computer, _):
        got = {f'{"card" if g else "processor"}, {"webcam" if c else "no webcam"}':
               streamscan._command('stream.mp4', 150.0, 60.0, 3, c, Path('work'), g, 8) for g in (True, False) for c in (cam, None)}
        got = {k: [str(a).replace('\\', '/') for a in v] for k, v in got.items()}
        got['the card helps'] = bool(card.ffmpeg_args('recording', 'stream.mp4')['read'])
        got['asked'] = computer.asked
    return got


def models(system='nt'):
    """Which part of onnxruntime every model is opened with."""
    got = {}

    def opened_by(name, open_it, cfg=None):
        with nvidia(cfg, system) as (_, opened):
            for key in ('palm', 'hand', 'expressions', 'voice', 'sounds', 'who'):        # (tried here before: it is faster)
                f = {'voice': voice.model_file(), 'sounds': sound.model_file()}.get(key) or vision.model_file(key)
                common.save_json(card.card_file(), {**common.load_json(card.card_file(), {}), key: {
                    'on': True, 'why': '', 'sign': card._sign(f, sys.modules['onnxruntime'], card.state())}})
            s = open_it()
            got[name] = [getattr(s, 'on_gpu', None), opened]
    opened_by('pictures', lambda: vision._pictures()[0] if system == 'nt' else None)
    opened_by('outline', bgblur.session)
    opened_by('outline, on the processor', bgblur.session, {'background_blur_gpu': False})
    opened_by('outline-fine', lambda: matanyone.Model.open(types.SimpleNamespace(part=DML, folder=Path('m')), 'look') if system == 'nt' else None)
    opened_by('siglip-text', lambda: vision._session('siglip-text'))
    for key in ('palm', 'hand', 'expressions'):
        opened_by(key, lambda key=key: vision.open_small(key))
        opened_by(f'{key}, "models_gpu": false', lambda key=key: vision.open_small(key), {'models_gpu': False})
    opened_by('voice', voice.open_model)
    opened_by('sounds', sound.open_model)
    opened_by('who', whotalks.open_model)
    opened_by('a model asked for by name', lambda: card.session('m.onnx', 'voice'))

    def trial():                                                                          # (the first time: both places)
        with mock.patch.object(card, '_timed', side_effect=[([1.0], 0.1), ([1.0], 0.01)]):
            return vision.open_small('palm', again=True)
    opened_by('palm, tried', trial)
    asked = {}
    with nvidia(), mock.patch.object(gpu, 'pick_device', return_value='cuda'):
        fake = types.ModuleType('rapidocr')
        for name in ('LangDet', 'LangRec', 'ModelType', 'OCRVersion'):
            setattr(fake, name, mock.MagicMock())
        fake.RapidOCR = lambda params: asked.update({k: v for k, v in params.items() if k.startswith('EngineConfig')}) or 'reader'
        with mock.patch.dict(sys.modules, {'rapidocr': fake}):
            vision.ocr_engine()
    got['words'] = asked
    return got


def speech():
    """What the speech model is opened with, for every language, and what happens when the card fails."""
    got = {}
    for lang in ('hinglish', 'hi', 'en'):
        for fails in ('', 'out of memory', 'cublas not found'):
            tries = []

            def once(audio, model, lang, device, compute, beam):
                tries.append([model, lang, device, compute, beam])
                if fails and device == 'cuda':
                    raise RuntimeError(fails)
                return []
            with nvidia(), mock.patch.object(transcribe, '_transcribe_once', once):
                transcribe.transcribe(np.zeros(16000, np.float32), 'auto', lang, 'auto')
            got[f'{lang}, {fails or "all well"}'] = tries
    opened = []

    class Whisper:
        def __init__(self, name, **kw):
            opened.append([Path(str(name)).name, {k: v for k, v in kw.items() if k != 'cpu_threads'}])
            raise EOFError                                                                # (far enough)
    fake = types.SimpleNamespace(WhisperModel=Whisper, BatchedInferencePipeline=None)
    with nvidia(), mock.patch.dict(sys.modules, {'faster_whisper': fake}), mock.patch.object(transcribe, 'model_path', lambda m: m), \
            mock.patch.object(quickwords, 'model_at', return_value='quick'):
        for open_it in (lambda: transcribe._transcribe_once(np.zeros(9), 'large-v3-turbo', 'en', 'cuda', 'float16', None),
                        lambda: quickwords.listen(np.zeros(9))):
            with contextlib.suppress(EOFError):
                open_it()
        got['two listens to a stream'] = quickwords.wanted()
    got['opened'] = opened
    return got


def photograph():
    out = {'video jobs': video_jobs(), 'video jobs, "video_gpu": false': video_jobs({'video_gpu': False}), 'render': saved(),
           'final': {f'{c}, {h} lines, {f} fps': upload(c, h, f) for c, h, f in (('prores', 1080, 30.0), ('dnxhd', 2160, 60.0), ('h264', 2160, 60.0))},
           'blur': blur(), 'stream': stream(), 'models': models(), 'models on Linux': models('posix'), 'speech': speech()}
    return json.loads(json.dumps(out, default=str))


def differences(a, b, at=''):
    """Where two photographs differ, in words."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in {**a, **b} for x in (differences(a[k], b[k], f'{at} > {k}') if k in a and k in b
                                                 else [f'{at} > {k}: only {"before" if k in a else "now"}'])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (p, q) in enumerate(zip(a, b)) for x in differences(p, q, f'{at} [{i}]')]
    return [] if a == b else [f'{at}: before {a!r}, now {b!r}']


class ThePhotograph(unittest.TestCase):
    maxDiff = None

    def test_nothing_changed_for_nvidia(self):
        before = json.loads(PHOTO.read_text(encoding='utf-8'))
        self.assertEqual(differences(before, photograph()), [])
        self.assertEqual(before, photograph())

    def test_the_photograph_shows_the_card(self):
        """It is one of a computer that uses its card (else it would prove nothing)."""
        text = PHOTO.read_text(encoding='utf-8')
        for word in ('h264_nvenc', 'hevc_nvenc', '"cuda"', DML, CUDA, 'overlay_cuda', 'int8_float16'):
            self.assertIn(word, text)
        before = json.loads(text)
        self.assertTrue(before['blur']['as it is']['on the card'] and before['stream']['the card helps'])
        self.assertEqual({k: v[0] for k, v in before['models'].items() if k in ('palm', 'outline', 'voice', 'who')},
                         {'palm': True, 'outline': True, 'voice': True, 'who': True})


if __name__ == '__main__':
    if '--take' in sys.argv:
        if PHOTO.exists():
            sys.exit(f'{PHOTO} is there already: it is never taken again')
        PHOTO.write_text(json.dumps(photograph(), indent=1) + '\n', encoding='utf-8')
        print(PHOTO, PHOTO.stat().st_size, 'bytes')
    else:
        unittest.main()
