"""EK-038: every make of graphics card. Which chip is used, what each make is asked for, and the trials: a card is used only
where it is really faster with the same answers. No card is needed: made-up ones answer (and NVIDIA's own photograph is in
test_card_photo.py)."""
import contextlib
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from editkaro import bgblur, card, chips, final, gpu, matanyone, modeltrials, render, trials, vision
from tests import test_card_photo as photo

DML, CPU = 'DmlExecutionProvider', 'CPUExecutionProvider'
AMD = {'name': 'AMD Card', 'driver': '1', 'total_mb': 8000, 'used_mb': 400, 'busy': 0, 'inside': True}


class Base(unittest.TestCase):
    """A made-up computer (self.chips) with a card.json and settings of its own."""
    chips = 'amd'

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.cfg = Path(folder.name), {}
        for p in (mock.patch.dict(os.environ, {'EDITKARO_CARD': '', 'EDITKARO_ENCODER': '', 'EDITKARO_CHIPS': self.chips}),
                  mock.patch.object(card, '_USED', set()), mock.patch.object(card, '_READS', {}), mock.patch.object(card, '_WRITES', {}),
                  mock.patch.object(card, 'clock'), mock.patch.object(card, 'card_file', return_value=self.folder / 'card.json'),
                  mock.patch.object(trials, '_KIND', {}), mock.patch.object(trials, '_BOOK', {'ffmpeg': '9.0'}),
                  mock.patch.object(chips, 'now', side_effect=lambda c: c and AMD), mock.patch.object(render, '_ENCODER', {}),
                  mock.patch.object(trials, 'recording', return_value='ram.mp4'),
                  mock.patch.object(chips, 'sys', types.SimpleNamespace(platform='win32')),
                  *[mock.patch.object(m, 'settings', lambda: dict(self.cfg)) for m in (chips, card, render)]):
            p.start()
            self.addCleanup(p.stop)
        said = mock.patch('builtins.print')
        self.said = said.start()
        self.addCleanup(said.stop)

    def words(self):
        return ' '.join(str(c.args[0]) for c in self.said.call_args_list if c.args)


class WhichOne(Base):
    def used(self, computer, setting='auto'):
        with mock.patch.dict(os.environ, {'EDITKARO_CHIPS': computer}):
            c = chips.chosen({'card': setting})
            return chips.make({'card': setting}), c and c['number']

    def test_every_setting_on_every_computer(self):
        for computer, setting, want in (
                ('nvidia', 'auto', ('nvidia', 0)), ('amd,nvidia', 'auto', ('nvidia', 1)), ('nvidia,amd', 'auto', ('nvidia', 0)),
                ('amd', 'auto', ('amd', 0)), ('intel', 'auto', ('intel', 0)), ('intel,amd', 'auto', ('amd', 1)),
                ('none', 'auto', ('nvidia', None)),                  # (nothing it knows: NVIDIA's way tries itself, as before)
                ('amd,nvidia', 'amd', ('amd', 0)), ('nvidia,amd', 'amd', ('amd', 1)), ('nvidia', 'amd', ('off', None)),
                ('intel,nvidia', 'intel', ('intel', 0)), ('amd', 'intel', ('off', None)), ('amd', 'nvidia', ('nvidia', None)),
                ('amd,nvidia', 'off', ('off', None)), ('amd,nvidia', 'nvidea', ('nvidia', 1))):
            self.assertEqual(self.used(computer, setting), want, (computer, setting))
        self.assertIn('it can be auto, nvidia, amd, intel, off', self.words())

    def test_a_card_of_its_own_before_the_chip_in_the_processor(self):
        two = [{**chips._made_up('amd')[0], 'number': n, 'inside': inside, 'own_mb': mb} for n, inside, mb in ((0, True, 9000), (1, False, 8000), (2, False, 4000))]
        with mock.patch.object(chips, 'cards', return_value=two):
            self.assertEqual(chips.chosen({})['number'], 1)

    def test_off_means_the_processor_everywhere(self):
        self.cfg = {'card': 'off'}
        with mock.patch.object(card.subprocess, 'run', side_effect=AssertionError('nothing is asked')):
            self.assertIsNone(card.state())
            self.assertFalse(card.allowed('models_gpu'))
            self.assertIsNone(card.provider())
            self.assertEqual(card.ffmpeg_args('blur-video', 'ram.mp4'), {'read': [], 'write': None})
            self.assertEqual(card.sampled('recording', 'ram.mp4', 10, 1280, 720), ([], 'fps=10,scale=1280:720'))
            self.assertEqual(card.one_picture('ram.mp4', 2160), [])
            self.assertEqual(card.x264_or_card('pieces', 2160)[1], 'libx264')
            self.assertEqual(bgblur.encoder()[1], 'libx264')
            for want in ('auto', 'nvenc', 'card', 'x264'):
                self.assertEqual(render.video_encoder(want, 1080)[1], 'libx264')
            with mock.patch.object(gpu, 'cuda_device_count', return_value=1):
                self.assertEqual(gpu.pick_device('auto'), 'cpu')
                self.assertEqual(gpu.pick_device('cuda'), 'cuda')                          # (asked for by name)


class NvidiaStaysAsItIs(unittest.TestCase):
    def test_nvidias_photograph_whatever_else_is_in_the_computer(self):
        """The small chip in the processor changes nothing, in whatever order Windows lists the two."""
        before = json.loads(photo.PHOTO.read_text(encoding='utf-8'))
        for computer in ('amd,nvidia', 'nvidia,amd', 'nvidia,intel', 'none'):
            with mock.patch.dict(photo.NVIDIA_ONLY, {'EDITKARO_CHIPS': computer}):
                self.assertEqual(photo.differences(before, photo.photograph()), [], computer)


class TheChips(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt', 'Windows lists them')
    def test_windows_is_asked_without_a_crash(self):
        for c in chips._windows():
            self.assertIn(c['make'], chips.NAMES)
            self.assertIsInstance(c['inside'], bool)
            self.assertTrue(c['name'] and c['driver'])
            self.assertIn('processor' if c['inside'] else 'its own', chips.told(c))

    def test_linux_keeps_them_in_files(self):
        with tempfile.TemporaryDirectory() as d:
            for name, files in (('renderD128', {'vendor': '0x8086', 'device': '0x9a49'}),
                                ('renderD129', {'vendor': '0x1002', 'device': '0x73bf', 'mem_info_vram_total': str(8 << 30),
                                                'mem_info_vram_used': str(1 << 30), 'gpu_busy_percent': '7', 'product_name': 'Big One'}),
                                ('renderD130', {'vendor': '0x1234'})):
                (Path(d) / name / 'device').mkdir(parents=True)
                for k, v in files.items():
                    (Path(d) / name / 'device' / k).write_text(v + '\n', encoding='utf-8')
            intel, amd = chips._linux(d)
            self.assertEqual((intel['make'], intel['number'], intel['inside']), ('intel', '/dev/dri/renderD128', True))
            self.assertEqual((amd['make'], amd['name'], amd['own_mb'], amd['inside']), ('amd', 'Big One', 8192, False))
            self.assertEqual({k: chips.now(amd)[k] for k in ('total_mb', 'used_mb', 'busy')}, {'total_mb': 8192, 'used_mb': 1024, 'busy': 7})
            self.assertIsNone(chips.now(intel))                                            # it doesn't say: as a card that can't be asked

    def test_an_nvidia_card_the_list_leaves_out_is_still_the_one(self):
        """Linux without the card's screen part, a card for computing only: its own tool answers, as it did before EK-038."""
        small = {**chips._made_up('amd')[0]}
        for tool, says, want in (('nvidia-smi', types.SimpleNamespace(returncode=0, stdout='RTX (made up), 580.1, 4096\n'), 'nvidia'),
                                 ('nvidia-smi', types.SimpleNamespace(returncode=9, stdout='no devices were found\n'), 'amd'), (None, None, 'amd')):
            with mock.patch.dict(os.environ, {'EDITKARO_CHIPS': ''}), mock.patch.object(chips, '_FOUND', {}), \
                    mock.patch.object(chips, '_windows', return_value=[small]), mock.patch.object(chips, '_linux', return_value=[small]), \
                    mock.patch.object(chips.shutil, 'which', return_value=tool), mock.patch.object(chips.subprocess, 'run', return_value=says), \
                    mock.patch.object(chips, 'sys', types.SimpleNamespace(platform='linux')):
                self.assertEqual(chips.make({'card': 'auto'}), want)

    def test_memory_shared_with_the_computer_counts_as_the_computers(self):
        with mock.patch('editkaro.style.free_memory_gb', return_value=3.0):
            self.assertTrue(card.room(1500, AMD))
            self.assertFalse(card.room(2500, AMD))                                         # (3 GB free, 1 stays)
            self.assertTrue(card.room(2500, {**AMD, 'inside': False}))


class Lab:
    """A made-up card at a trial. like / size / speed: {quality step: number} against the processor's 0.980, 1000 bytes, 10 s."""

    def __init__(self, like=None, size=None, seconds=2.0, works=True, read_s=1.0, picture=0, says=''):
        self.like, self.size, self.seconds, self.works = like or (lambda q: 0.999 - q / 1000), size or (lambda q: 3000 - 100 * q), seconds, works
        self.read_s, self.picture, self.says, self.asked, self.made = read_s, picture, says, [], {}

    def run(self, cmd):
        cmd = [str(c) for c in cmd]
        self.asked.append(cmd)
        if cmd[-1] == '-':                                              # reading: on the card or on the processor
            there = '-hwaccel' in cmd
            if there and (self.says or 'format=p010le' in ' '.join(cmd)):
                return False, 0.1, b''
            return True, self.read_s if there else 4.0, np.full(640 * 360 * 3 // 2 * 4, 100 + (self.picture if there else 0), np.uint8).tobytes()
        if 'libx264' in cmd:
            made = (10.0, 1000, 0.980)
        elif not self.works:
            return False, 0.1, b''
        else:
            q = int(cmd[cmd.index('-qp_i' if '-qp_i' in cmd else '-global_quality') + 1])
            made = (self.seconds, self.size(q), self.like(q))
        self.made[cmd[-1]] = made[2]
        Path(cmd[-1]).write_bytes(b'0' * made[1])
        return True, made[0], b''

    def __enter__(self):
        self.stack = contextlib.ExitStack().__enter__()
        for p in (mock.patch.object(trials, '_run', self.run), mock.patch.object(trials, '_likeness', lambda made, *a: self.made[str(made)]),
                  mock.patch.object(trials, 'facts', return_value={'kind': 'hevc yuv420p 3840x2160', 'lines': 2160, 'seconds': 60.0}),
                  mock.patch.object(card.subprocess, 'run', return_value=types.SimpleNamespace(returncode=0, stdout=b'', stderr=self.says.encode()))):
            self.stack.enter_context(p)
        return self

    def __exit__(self, *a):
        return self.stack.__exit__(*a)


class ItHasToEarnIt(Base):
    """An AMD card's encoder: as good a picture, a file not much bigger, clearly faster."""

    def test_the_last_quality_step_that_looks_as_good(self):
        with Lab(like=lambda q: 1.0005 - q / 1000) as lab:                              # (0.980 - 0.002: up to step 22)
            args = card.x264_or_card('pieces', 1080)
            self.assertEqual(args[:2] + args[args.index('-qp_i'):][:4], ['-c:v', 'h264_amf', '-qp_i', '22', '-qp_p', '24'])
            self.assertEqual(card.x264_or_card('polish-video', 1080, 16)[args.index('-qp_i') + 1], '20')      # (a finer picture asked for)
            n = len(lab.asked)
            self.assertLessEqual(n, 5)
            self.assertEqual(card.x264_or_card('pieces', 720)[1], 'libx264')             # small ones: the processor, as before
            card.x264_or_card('pieces', 1080)
            self.assertEqual(len(lab.asked), n)                                          # tried once a computer
        v = trials.verdict('small|1080')
        self.assertEqual((v['on'], v['q'], v['ms']), (True, 22, [10000, 2000]))
        with mock.patch.dict(trials._BOOK, {'ffmpeg': '10.0'}):                            # another ffmpeg: tried again
            self.assertIsNone(trials.verdict('small|1080'))

    def test_worse_bigger_slower_or_refused_is_the_processor_and_says_why(self):
        for lab, why in ((Lab(like=lambda q: 0.9), 'not as good'), (Lab(size=lambda q: 1600), '1.6 times as big'), (Lab(seconds=9.0), 'not faster there'),
                         (Lab(works=False), 'refused')):
            (self.folder / 'card.json').unlink(missing_ok=True)
            with lab:
                self.assertEqual(card.x264_or_card('pieces', 1080), ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18'])
                self.assertEqual(render.video_encoder('auto', 1080)[1], 'libx264')
                self.assertEqual(bgblur.encoder()[1], 'libx264')
            self.assertIn(why, trials.verdict('small|1080')['why'])
            self.assertIn(('pieces', False), card._USED)

    def test_a_busy_card_is_not_tried_and_nothing_is_kept(self):
        with Lab() as lab, mock.patch.object(chips, 'now', return_value={**AMD, 'busy': 97}), mock.patch.object(card.time, 'sleep'):
            self.assertEqual(card.x264_or_card('pieces', 1080)[1], 'libx264')
            self.assertEqual(lab.asked, [])
        self.assertIsNone(trials.verdict('small|1080'))

    def test_the_setting_encoder(self):
        with Lab(seconds=9.0):                                                            # works, but isn't faster
            self.assertEqual(render.video_encoder('card', 1080)[1], 'h264_amf')           # asked for by name
            self.assertEqual(render.video_encoder('auto', 1080)[1], 'libx264')
            for want in ('nvenc', 'x264'):
                self.assertEqual(render.video_encoder(want, 1080)[1], 'libx264')
        with mock.patch.dict(os.environ, {'EDITKARO_CHIPS': 'nvidia'}), mock.patch.object(card, 'writes', return_value=True):
            self.assertEqual(render.video_encoder('card', 1080), (render.NVENC, 'h264_nvenc'))

    def test_one_that_stops_in_the_middle_of_the_upload_video(self):
        for stops, big, why in ((True, 0, 'it stopped'), (False, 200_000_000, 'too big')):
            made = []
            (self.folder / 'card.json').unlink(missing_ok=True)
            with tempfile.TemporaryDirectory() as d, Lab(), mock.patch.object(final, 'loudness', return_value=(-20.0, -3.0)), \
                    mock.patch.object(render, 'finish_audio', lambda wav, m4a, dur: m4a), mock.patch.object(final, '_length', return_value=60.0):
                export = Path(d) / 'ramayan.mov'
                export.write_bytes(b'0')

                def ffmpeg(args, quiet=False):
                    made.append([str(a) for a in args])
                    with open(args[-1], 'wb') as f:
                        f.truncate(big if 'h264_amf' in args else 10)
                    if stops and 'h264_amf' in args:
                        raise SystemExit('ffmpeg failed')
                info = {'codec': 'prores', 'height': 1080, 'width': 1920, 'fps': 30.0, 'duration': 60.0, 'audio': []}
                with mock.patch.object(final, '_ffmpeg', ffmpeg):
                    final.make_upload(self.folder / 'ramayan', export, info)
            self.assertEqual(['h264_amf' in m for m in made], [False, True, False])        # the sound, the card, the processor
            self.assertIn('libx264', made[-1])
            self.assertIn(why, self.words())
            self.assertIs(trials.verdict('upload|1080')['on'], not stops)                 # (a stop is remembered)

    def test_the_blurred_copy(self):
        with Lab():
            enc = bgblur.encoder()
            self.assertEqual((enc[1], enc[-1]), ('hevc_amf', 'hvc1'))
            self.assertFalse(bgblur.on_card('ram.mp4', 3840, 2160, enc))                  # (the room is laid over by the processor)
        work = self.folder / 'work'
        work.mkdir()
        with mock.patch.object(bgblur, 'made_so', return_value=True):
            for packed, stays in (('hevc_amf', True), ('hevc_amf', True), ('libx264', False)):
                (work / 's1.mov').exists() or (work / 's1.mov').touch()
                if not (work / 'made-with.json').exists():
                    bgblur.made_before(work, {}, 'a.wav', 'hevc_amf')
                    (work / 's1.mov').touch()
                bgblur.made_before(work, {}, 'a.wav', packed)
                self.assertEqual((work / 's1.mov').exists(), stays, packed)                # parts of two encoders can't be joined


class Reading(Base):
    def read(self, **lab):
        with Lab(**lab) as self.lab:
            return card.sampled('recording', 'ram.mp4', 10, 1280, 720), card.reads('ram.mp4')

    def test_faster_with_the_same_pictures(self):
        (read, vf), plain = self.read()
        self.assertEqual(read, ['-hwaccel', 'd3d11va', '-hwaccel_device', '0', '-hwaccel_output_format', 'd3d11'])
        self.assertEqual(vf, 'fps=10,hwdownload,format=nv12,scale=1280:720')
        self.assertEqual(plain, ['-hwaccel', 'd3d11va', '-hwaccel_device', '0'])
        self.assertEqual(card.one_picture('ram.mp4', 2160), [])                           # (measured on NVIDIA only)
        self.assertEqual(trials.verdict('read|hevc yuv420p 3840x2160')['stay'], 'nv12')

    def test_the_number_is_the_makers(self):
        with mock.patch.dict(os.environ, {'EDITKARO_CHIPS': 'nvidia,intel,amd'}):
            self.cfg = {'card': 'amd'}
            self.assertIn('2', self.read()[0][0])

    def test_on_linux_through_vaapi(self):
        for computer in ('amd', 'intel', 'intel,amd'):
            (self.folder / 'card.json').unlink(missing_ok=True)
            card._READS.clear()
            with mock.patch.object(chips, 'sys', types.SimpleNamespace(platform='linux')), mock.patch.dict(os.environ, {'EDITKARO_CHIPS': computer}):
                chip = {**chips.chosen(), 'number': '/dev/dri/renderD129'}
                with mock.patch.object(chips, 'chosen', return_value=chip):
                    (read, vf), _ = self.read()
            self.assertEqual(read, ['-hwaccel', 'vaapi', '-hwaccel_device', '/dev/dri/renderD129', '-hwaccel_output_format', 'vaapi'])
            self.assertEqual(vf, 'fps=10,hwdownload,format=nv12,scale=1280:720')
        with mock.patch.object(chips, 'sys', types.SimpleNamespace(platform='linux')), mock.patch.dict(os.environ, {'EDITKARO_CHIPS': 'nvidia'}):
            self.assertEqual((chips.read_args(), chips.stay()), (['-hwaccel', 'cuda'], 'cuda'))          # (as before)

    def test_slower_different_or_quietly_on_the_processor(self):
        for lab, why in (({'read_s': 3.9}, 'not faster there'), ({'picture': 20}, 'came out different'),
                         ({'says': 'Failed setup for format d3d11: hwaccel initialisation returned error.'}, "can't read this kind")):
            (self.folder / 'card.json').unlink(missing_ok=True)
            card._READS.clear()
            self.assertEqual(self.read(**lab), (([], 'fps=10,scale=1280:720'), []), why)
            self.assertIn(why, trials.verdict('read|hevc yuv420p 3840x2160')['why'])


class TheModels(Base):
    def test_directml_gets_the_number_of_the_maker(self):
        def device(vendor, name, n):
            return types.SimpleNamespace(ep_name=DML, ep_options={'device_id': str(n)}, device=types.SimpleNamespace(vendor_id=vendor, metadata={'Description': name}))
        ort = types.SimpleNamespace(get_ep_devices=lambda: [device(0x10DE, 'NVIDIA', 0), device(0x1002, 'AMD other', 1), device(0x1002, 'AMD (made up)', 2)])
        self.assertEqual(card.on_part(DML, ort), [(DML, {'device_id': 2}), CPU])
        self.assertEqual(card.on_part(DML, types.SimpleNamespace()), [(DML, {'device_id': 0}), CPU])      # an older onnxruntime: Windows' order
        with mock.patch.dict(os.environ, {'EDITKARO_CHIPS': 'amd,nvidia'}):
            self.assertEqual(card.on_part(DML, ort), [DML, CPU])                          # NVIDIA: never a number

    def test_on_linux_the_processor(self):
        with mock.patch.object(card, 'os', types.SimpleNamespace(name='posix', environ=os.environ)):
            self.assertIsNone(card.provider())

    def onnx(self, stops_after=None):
        """A made-up onnxruntime and a model file: every session says where it runs; the card's stops after so many questions."""
        path, asked = self.folder / 'palm.onnx', []
        path.write_bytes(b'12345')

        class Session:
            def __init__(self, _path, _so, providers):
                self.on, self.n = (DML if len(providers) > 1 else CPU), 0
                asked.append(providers)

            def get_providers(self):
                return [self.on]

            def run(self, names, feed):
                self.n += 1
                if self.on == DML and stops_after is not None and self.n > stops_after:
                    raise RuntimeError('the card is gone')
                return [np.float32([feed['x'] * 2])]
        ort = types.SimpleNamespace(__version__='1', SessionOptions=types.SimpleNamespace, InferenceSession=Session,
                                    ExecutionMode=types.SimpleNamespace(ORT_SEQUENTIAL=1), get_available_providers=lambda: [DML, CPU])
        for p in (mock.patch.dict(sys.modules, {'onnxruntime': ort}), mock.patch.object(card, 'provider', return_value=DML),
                  mock.patch.object(card, 'add_on_here', return_value=True)):
            p.start()
            self.addCleanup(p.stop)
        return path, asked

    def kept(self, key):
        return (json.loads((self.folder / 'card.json').read_text(encoding='utf-8')) if (self.folder / 'card.json').exists() else {}).get(key)

    def test_a_first_trial_is_a_program_of_its_own_and_a_crash_is_a_no(self):
        path, asked = self.onnx()
        with mock.patch.object(modeltrials.subprocess, 'run') as ran:                      # (it ends without an answer)
            s = card.model(path, 'palm', lambda s: [])
            self.assertFalse(s.on_gpu)
            self.assertEqual(ran.call_args.args[0][-2:], ['editkaro.modeltrials', 'palm'])
            self.assertEqual(ran.call_args.kwargs['env']['EDITKARO_TRIAL'], '1')
            self.assertIn("driver stopped it", self.kept('amd|palm')['why'])
            self.assertIsNone(self.kept('palm'))                                           # (NVIDIA's answers stay apart)
            self.assertFalse(card.model(path, 'palm', lambda s: []).on_gpu)
            self.assertEqual(ran.call_count, 1)                                            # once a computer
        self.assertEqual(asked, [[CPU], [CPU]])                                            # nothing was started on the card in this program

    def test_what_a_trial_says_counts(self):
        path, asked = self.onnx()

        def trial(cmd, **kw):
            modeltrials.keep(cmd[-1], {'on': True, 'why': '10 ms, the processor 40', 'sign': modeltrials.signed(path)})
        with mock.patch.object(modeltrials.subprocess, 'run', side_effect=trial):
            self.assertTrue(card.model(path, 'palm', lambda s: []).on_gpu)
        self.assertEqual(asked, [[(DML, {'device_id': 0}), CPU]])

    def test_two_threads_that_ask_at_once_wait_for_one_trial(self):
        path, _ = self.onnx()
        at_once, worst = [], []

        def trial(cmd, **kw):
            at_once.append(1)
            worst.append(len(at_once))
            threading.Event().wait(0.05)
            modeltrials.keep(cmd[-1], {'on': True, 'why': 'faster', 'sign': modeltrials.signed(path)})
            at_once.pop()
        with mock.patch.object(modeltrials.subprocess, 'run', side_effect=trial) as ran:
            asks = [threading.Thread(target=card.earned, args=(key, path)) for key in ('outline', 'pictures', 'outline', 'pictures')]
            for a in asks:
                a.start()
            for a in asks:
                a.join()
        self.assertEqual((ran.call_count, max(worst)), (2, 1))
        self.assertTrue(self.kept('amd|outline')['on'] and self.kept('amd|pictures')['on'])

    def test_an_old_answer_does_not_stand_in_for_a_crash(self):
        path, _ = self.onnx()
        modeltrials.keep('outline', {'on': True, 'why': 'yesterday', 'sign': modeltrials.signed(path)})
        with mock.patch.object(modeltrials.subprocess, 'run'):
            self.assertTrue(modeltrials.earned('outline', path))
            self.assertFalse(modeltrials.earned('outline', path, again=True))
        with mock.patch.object(modeltrials.subprocess, 'run', side_effect=modeltrials.subprocess.TimeoutExpired('x', 1)):
            self.assertFalse(modeltrials.earned('pictures', path))
        self.assertIn('did not finish', self.kept('amd|pictures')['why'])

    def test_a_busy_card_is_left_alone(self):
        path, _ = self.onnx()
        modeltrials.keep('outline', {'on': True, 'why': 'yesterday', 'sign': modeltrials.signed(path)})
        with mock.patch.object(chips, 'now', return_value={**AMD, 'busy': 99}), mock.patch.object(card.time, 'sleep'), \
                mock.patch.object(modeltrials.subprocess, 'run', side_effect=AssertionError('nothing is tried')):
            self.assertFalse(card.earned('outline', path))
            self.assertFalse(card.model(path, 'palm', lambda s: []).on_gpu)

    def test_nvidia_earns_nothing_it_goes_there(self):
        with mock.patch.dict(os.environ, {'EDITKARO_CHIPS': 'nvidia'}):
            self.assertTrue(card.earned('outline', None))

    def test_a_card_that_stops_in_the_middle(self):
        path, asked = self.onnx(stops_after=1)
        s = card.session(path, 'outline', if_free=False)
        self.assertEqual([float(s.run(None, {'x': x})[0][0]) for x in (1, 2, 3)], [2, 4, 6])   # nothing is lost
        self.assertFalse(s.on_gpu)
        self.assertEqual(asked, [[(DML, {'device_id': 0}), CPU], [CPU]])
        self.assertIn('the processor goes on', self.words())

    def test_the_exam(self):
        self.assertTrue(modeltrials.judged(0.9, 0.3, 0.001)['on'])
        slow = modeltrials.judged(0.9, 0.8, 0.001)
        self.assertEqual((slow['on'], slow['why']), (False, 'not faster there: 800 ms, the processor 900'))
        self.assertIn('come out different', modeltrials.judged(0.9, 0.1, 0.05)['why'])

    def test_an_exam_that_fails_is_kept_as_a_no(self):
        path, _ = self.onnx()
        with mock.patch.object(modeltrials, 'file_of', return_value=path), \
                mock.patch.dict(modeltrials.EXAMS, {'outline': mock.Mock(side_effect=MemoryError()), 'words': lambda ort, part: None}):
            modeltrials.examine('outline')
            modeltrials.examine('words')
        self.assertEqual(self.kept('amd|outline')['why'], 'the card stopped in it (MemoryError)')
        self.assertEqual((self.kept('amd|words')['on'], self.kept('amd|words')['why']), (False, 'the card refused it'))

    def test_the_text_reader_gets_the_makers_number_and_off_means_off(self):
        self.onnx()
        name = 'rapidocr.inference_engine.onnxruntime.provider_config'
        theirs = types.SimpleNamespace(ProviderConfig=type('ProviderConfig', (), {'dml_ep_cfg': lambda self: 'its own'}))
        asked = theirs.ProviderConfig()
        with mock.patch.dict(sys.modules, {n: theirs for n in ('rapidocr', 'rapidocr.inference_engine', name.rsplit('.', 1)[0], name)}), \
                mock.patch.object(chips, 'directml_number', return_value=3):
            for computer, earned, want in (('amd', True, {'device_id': 3}), ('amd', False, 'its own'), ('nvidia', True, 'its own')):
                with mock.patch.dict(os.environ, {'EDITKARO_CHIPS': computer}), mock.patch.object(card, 'earned', return_value=earned), \
                        mock.patch.object(vision, '_LOADED', {'card': True}) as loaded:
                    with vision._other_card('ocr'):
                        self.assertEqual(asked.dml_ep_cfg(), want)
                    self.assertEqual(asked.dml_ep_cfg(), 'its own')                        # put back
                    self.assertEqual(bool(loaded.get('ocr-processor')), not earned)
        self.cfg = {'card': 'off'}
        with mock.patch.object(vision, '_LOADED', {}):
            self.assertFalse(vision.card())
        self.assertFalse(bgblur.gpu_wanted({'card': 'off'}))
        self.assertIn('needs the graphics card', matanyone.no_card({'card': 'off'}))

    def test_the_better_outline_model_needs_the_computers_memory_free(self):
        with mock.patch('editkaro.style.free_memory_gb', return_value=2.0):
            self.assertFalse(matanyone.has_room(AMD))
        with mock.patch('editkaro.style.free_memory_gb', return_value=4.0):
            self.assertTrue(matanyone.has_room(AMD))

    def test_the_list_says_what_the_trials_said(self):
        with mock.patch.object(modeltrials, 'file_of', return_value=None):
            self.assertIsNone(card._tried('outline'))
        with mock.patch.object(modeltrials, 'file_of', return_value='x'):
            self.assertEqual(card._tried('outline'), (False, card.NOT_TRIED))
        modeltrials.keep('outline', {'on': False, 'why': 'not faster there: 9 ms, the processor 9'})
        self.assertEqual(card._tried('outline'), (False, 'not faster there: 9 ms, the processor 9'))


class Intel(Base):
    """By ffmpeg's documentation and made-up answers only: nobody here has one. It is used because it tries itself like every make."""
    chips = 'intel'

    def test_what_it_is_asked_for(self):
        self.assertEqual(chips.asks('intel', 'save', 20), ['-c:v', 'h264_qsv', '-preset', 'medium', '-global_quality', '20'])
        self.assertEqual(chips.asks('intel', 'blur', 18), ['-c:v', 'hevc_qsv', '-preset', 'medium', '-global_quality', '18', '-pix_fmt', 'nv12',
                                                           '-tag:v', 'hvc1'])
        for purpose in ('save', 'upload', 'blur', 'small'):
            self.assertIn('-global_quality', chips.asks('intel', purpose, 16))
        self.assertEqual(chips.read_args(), ['-hwaccel', 'd3d11va', '-hwaccel_device', '0'])

    def test_it_earns_its_place_like_the_others(self):
        with Lab():
            args = render.video_encoder('auto', 2160)[0]
        self.assertEqual(args[:2], ['-c:v', 'h264_qsv'])
        self.assertIn('intel|save|2160', json.loads((self.folder / 'card.json').read_text(encoding='utf-8')))
        with Lab(works=False):
            self.assertIn('libx264', card.x264_or_card('pieces', 2160))


class TheReport(Base):
    def test_no_names_and_no_folders(self):
        home = str(Path.home())
        rows = [('model', 'palm', False, f'its file is not in {home}/models or in D:\\Videos\\raw.mp4'), ('video', 'pieces', True, '1080 lines: 2.0 s')]
        said = mock.patch.object(chips, 'cards', return_value=chips._made_up('amd,nvidia'))
        mock.patch.stopall()
        with said, mock.patch.dict(os.environ, {'EDITKARO_CARD': ''}), mock.patch.object(chips, 'now', return_value=AMD), \
                mock.patch.object(chips, 'settings', return_value={'card': 'amd'}), mock.patch.object(card, 'card_file', return_value=self.folder / 'none.json'):
            text = card.report(rows)
        self.assertIn('AMD (made up)', text)
        self.assertIn('not used: NVIDIA', text)
        self.assertNotIn(Path.home().name.lower(), text.lower())
        self.assertNotIn('Videos', text)


if __name__ == '__main__':
    sys.exit(unittest.main())
