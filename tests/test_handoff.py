"""0.11.0: Resolve first. No video is saved unless asked; `resolve` hands the edit to DaVinci Resolve."""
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

from editkaro import handoff  # noqa: E402


def tl():
    return {'fps': '25/1', 'width': 1920, 'height': 1080, 'built': '2026-11-26T10:00:00', 'frames': 500, 'duration': 20.0,
            'media': {'m1': {'path': '/x/raw.mp4', 'kind': 'raw', 'fps': '25/1', 'duration': 30.0}},
            'tracks': {'V1': [{'media': 'm1', 'rec_f': 0, 'len_f': 500, 'src_in': 0.0, 'src_out': 20.0, 'rec_in': 0.0}],
                       'A1': []},
            'markers': [{'frame': 50, 'color': 'purple', 'by': 'broll', 'kind': 'broll', 'dur': 1.4,
                         'what': 'Photo of the producer', 'note': 'n'},
                        {'frame': 75, 'color': 'yellow', 'by': 'broll', 'kind': 'broll'},
                        {'frame': 90, 'color': 'yellow', 'kind': 'unsure-kept'}],
            'transitions': [{'t': 12.0, 'kind': 'dip_to_black', 'dur': 0.4}]}


class Handoff(unittest.TestCase):
    def test_what_is_left_for_you(self):
        lines = handoff.todo(tl())
        self.assertEqual(lines[0], 'purple card at 0:02.0 (1.4 s): Photo of the producer')
        self.assertTrue(any('1 yellow B-roll marker' in ln for ln in lines))
        self.assertTrue(any('wasn\'t sure about' in ln for ln in lines))
        self.assertTrue(any('dip to black at 0:12.0' in ln for ln in lines))
        # 1.1.0: with a cold open (2 s) in front, the times are where Resolve shows them
        t = tl()
        t['cold_open'] = {'f0': 400, 'f1': 450, 'len_f': 50}
        lines = handoff.todo(t)
        self.assertEqual(lines[0], 'purple card at 0:04.0 (1.4 s): Photo of the producer')
        self.assertTrue(any('at 0:05.0)' in ln for ln in lines))                    # the yellow one, with its time
        self.assertTrue(any('dip to black at 0:14.0' in ln for ln in lines))

    def test_saved_video_only_when_current(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            t = tl()
            self.assertIsNone(handoff.saved_video(d, t))
            (d / 'clean.mp4').write_bytes(b'x')
            t['built'] = '2000-01-01T00:00:00'
            self.assertEqual(handoff.saved_video(d, t), d / 'clean.mp4')
            t['built'] = '2999-01-01T00:00:00'                                   # the cut is newer: not the edit
            self.assertIsNone(handoff.saved_video(d, t))

    def test_save_video_setting(self):
        with mock.patch.object(handoff, 'settings', return_value={'save_video': 'when_asked'}):
            self.assertFalse(handoff.save_always())
        with mock.patch.object(handoff, 'settings', return_value={'save_video': 'always'}):
            self.assertTrue(handoff.save_always())

    def test_starting_resolve_on_linux(self):
        """The desktop launcher when there is one (the owner's starts Resolve on the NVIDIA card); else the program,
        with NVIDIA's PRIME switch when an NVIDIA card is there."""
        app = Path('/opt/resolve/bin/resolve')
        with mock.patch.object(sys, 'platform', 'linux'), \
                mock.patch.object(handoff.shutil, 'which', side_effect=lambda t: '/usr/bin/' + t), \
                mock.patch.object(Path, 'exists', return_value=True):
            self.assertEqual(handoff.launch_command(app), (['gtk-launch', 'com.blackmagicdesign.resolve'], None))
        with mock.patch.object(sys, 'platform', 'linux'), \
                mock.patch.object(handoff.shutil, 'which', side_effect=lambda t: '/usr/bin/nvidia-smi' if t == 'nvidia-smi' else None):
            cmd, env = handoff.launch_command(app)
            self.assertEqual(cmd, [str(app)])
            self.assertEqual(env['__NV_PRIME_RENDER_OFFLOAD'], '1')
        with mock.patch.object(sys, 'platform', 'darwin'):
            self.assertEqual(handoff.launch_command(Path('/Applications/DaVinci Resolve/DaVinci Resolve.app'))[0][:2],
                             ['open', '-a'])

    def test_resolve_waits_for_the_storyboard(self):
        """A full edit goes to Resolve after its storyboard is approved (as render did before 0.11.0); --anyway goes on."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'timeline.json').write_text(json.dumps(tl()), encoding='utf-8')
            with mock.patch('editkaro.storyboard.gate', return_value='look at its storyboard first'), \
                    mock.patch.object(handoff, 'launch') as launch:
                self.assertEqual(handoff.open_in_resolve(d, quiet=True), 1)
                launch.assert_not_called()

    def test_help_when_resolve_is_missing(self):
        text = '\n'.join(handoff.install_help())
        self.assertIn(handoff.DOWNLOAD_PAGE, text)
        self.assertIn('save the video', text)


import shutil as _shutil  # noqa: E402
import subprocess as _sp  # noqa: E402
from editkaro import cleanup, final  # noqa: E402


def make_export(path, seconds=2, codec='dnxhd'):
    """A small export as the free Resolve on Linux makes it (DNxHR picture, PCM sound), or an MP4 (H.264, AAC)."""
    v = ['-c:v', 'dnxhd', '-profile:v', 'dnxhr_lb', '-pix_fmt', 'yuv422p', '-c:a', 'pcm_s16le'] if codec == 'dnxhd' else \
        ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac']
    _sp.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=s=320x240:r=25:d={seconds}', '-f', 'lavfi',
             '-i', f'sine=f=440:d={seconds}:sample_rate=48000', '-af', 'volume=-20dB', '-shortest', *v, str(path)], check=True)


@unittest.skipUnless(_shutil.which('ffmpeg') and _shutil.which('ffprobe'), 'no ffmpeg')
class FinalVideo(unittest.TestCase):
    """0.12.0: the export is found in the final folder (or elsewhere by name), checked, and the upload MP4 made."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pdir = Path(self.tmp.name) / 'out' / 'demo'
        (self.pdir / 'final').mkdir(parents=True)
        self.project = {'title': 'demo', 'resolve': {'opened': '2000-01-01T00:00:00', 'seconds': 2.0,
                                                     'final_dir': str(self.pdir / 'final'), 'name': 'demo-final',
                                                     'timelines': ["v0 EditKaro - don't touch", 'v1 my edit'],
                                                     'finished': None}}
        (self.pdir / 'project.json').write_text(json.dumps(self.project), encoding='utf-8')
        os.environ['EDITKARO_ENCODER'] = 'x264'

    def tearDown(self):
        os.environ.pop('EDITKARO_ENCODER', None)
        self.tmp.cleanup()

    def test_a_big_linux_export_becomes_the_upload_mp4(self):
        make_export(self.pdir / 'final' / 'demo-final.mov')
        with mock.patch.object(final, 'STABLE_S', 0.1):
            lines = final.look(final.waiting(self.pdir.parent))
        self.assertEqual(len(lines), 1)
        self.assertIn('an export is ready', lines[0])
        with mock.patch.object(final, 'STABLE_S', 0.0):
            up = final.finish(self.pdir, quiet=True)
        self.assertEqual(up, self.pdir / 'final' / 'demo-upload.mp4')
        info = __import__('editkaro.common', fromlist=['probe']).probe(str(up))
        self.assertEqual(info['codec'], 'h264')
        self.assertEqual(info['audio'][0]['codec'], 'aac')
        self.assertAlmostEqual(info['duration'], 2.0, delta=0.1)
        lufs, tp = final.loudness(up)
        self.assertAlmostEqual(lufs, -14.0, delta=1.0)
        self.assertLessEqual(tp, -1.0)
        p = json.loads((self.pdir / 'project.json').read_text(encoding='utf-8'))
        self.assertEqual(p['resolve']['finished']['upload'], str(up))
        self.assertEqual(final.waiting(self.pdir.parent), [])                   # nothing waits any more

    def test_an_upload_ready_mp4_is_used_as_it_is(self):
        make_export(self.pdir / 'final' / 'demo-final.mov')
        with mock.patch.object(final, 'STABLE_S', 0.0):
            up = final.finish(self.pdir, quiet=True)
            again = final.make_upload(self.pdir, up, quiet=True)                 # already H.264 + AAC at -14 LUFS
        self.assertEqual(again, up)

    def test_a_half_written_file_is_left_alone(self):
        f = self.pdir / 'final' / 'demo-final.mov'
        f.write_bytes(b'\x00' * 4096)
        ok, what = final.ready(f, 0)
        self.assertFalse(ok)
        self.assertIn('not readable yet', what)

    def test_found_outside_the_final_folder_by_name(self):
        home = Path(self.tmp.name) / 'home'
        (home / 'Videos').mkdir(parents=True)
        make_export(home / 'Videos' / 'v1 my edit.mov', seconds=1)
        (home / 'Videos' / 'holiday.mp4').write_bytes(b'x')                     # not the export
        with mock.patch.object(final, 'windows_folders', return_value=[]), \
                mock.patch.dict(os.environ, {k: '' for k in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial')}):
            c = final.candidates(self.pdir, self.project, home=home)            # (not this computer's own folders)
        self.assertEqual([x['path'].name for x in c], ['v1 my edit.mov'])
        self.assertEqual(c[0]['where'], 'elsewhere')


class CleanUp(unittest.TestCase):
    """0.12.0: what goes and what stays; never the final video, never a fresh export, never outside the project."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / 'out'
        self.lib = Path(self.tmp.name) / 'lib'
        self.pdir = self.out / 'demo'
        for rel, size in (('resolve/media/Demo0.dnxhr_lb.mov', 5000), ('clean.mp4', 3000), ('preview.mp4', 2000),
                          ('check/edit-sound.wav', 100), ('final/demo-final.mov', 4000), ('final/demo-upload.mp4', 500),
                          ('timeline.json', 10), ('credits.md', 10)):
            f = self.pdir / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b'x' * size)
        (self.pdir / 'timeline.json').write_text(json.dumps({'media': {'m1': {
            'edit_copy': str(self.pdir / 'resolve/media/Demo0.dnxhr_lb.mov')}}}), encoding='utf-8')
        (self.pdir / 'broll').mkdir()
        (self.pdir / 'broll' / 'finds.json').write_text('{"a": "yt:AAA", "b": "yt:SHARED"}', encoding='utf-8')
        other = self.out / 'other'
        other.mkdir()
        (other / 'project.json').write_text('{}', encoding='utf-8')
        (other / 'plan.json').write_text('{"x": "yt:SHARED"}', encoding='utf-8')
        for aid in ('AAA', 'SHARED'):
            (self.lib / 'yt' / aid).mkdir(parents=True)
            (self.lib / 'yt' / aid / 'piece.mp4').write_bytes(b'y' * 700)
        (self.lib / 'index.json').write_text(json.dumps({'version': 1, 'assets': {
            'yt:AAA': {'source': 'youtube', 'folder': 'yt/AAA', 'used': [{'project': 'demo'}]},
            'yt:SHARED': {'source': 'youtube', 'folder': 'yt/SHARED', 'used': [{'project': 'demo'}]}}}), encoding='utf-8')
        self.project = {'sources': [{'path': '/home/me/raw.mp4'}], 'resolve': {'finished': {
            'export': str(self.pdir / 'final/demo-final.mov'), 'upload': str(self.pdir / 'final/demo-upload.mp4')}}}
        (self.pdir / 'project.json').write_text(json.dumps(self.project), encoding='utf-8')
        self.patches = [mock.patch.object(cleanup, 'OUTPUT', self.out),
                        mock.patch('editkaro.assets.library', return_value=self.lib)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_keep_the_edit(self):
        gone, keep = cleanup.plan(self.pdir, 'keep_edit')
        names = {g[1].name for g in gone}
        self.assertEqual(names, {'media', 'clean.mp4', 'preview.mp4', 'check', 'demo-final.mov', 'AAA'})
        self.assertIn(('your final video', cleanup.real(self.pdir / 'final' / 'demo-upload.mp4')), keep)
        freed = cleanup.run(self.pdir, 'keep_edit', quiet=True)
        self.assertEqual(freed, 5000 + 3000 + 2000 + 100 + 4000 + 700)
        self.assertTrue((self.pdir / 'final' / 'demo-upload.mp4').exists())
        self.assertTrue((self.pdir / 'timeline.json').exists() and (self.pdir / 'broll' / 'finds.json').exists())
        self.assertFalse((self.lib / 'yt' / 'AAA').exists())
        self.assertTrue((self.lib / 'yt' / 'SHARED').exists())                 # another project uses it
        from editkaro import assets                                             # 010: the files go, the record
        ix = assets.index()                                                     # (where it came from, its uses) stays
        self.assertEqual(sorted(ix['assets']), ['yt:AAA', 'yt:SHARED'])
        self.assertEqual(ix['assets']['yt:AAA']['used'], [{'project': 'demo'}])
        tl = json.loads((self.pdir / 'timeline.json').read_text(encoding='utf-8'))
        self.assertIsNone(tl['media']['m1']['edit_copy'])                       # export makes the copies again
        self.assertEqual(json.loads((self.pdir / 'project.json').read_text())['cleaned'][0]['how'], 'keep_edit')

    def test_delete_all_but_the_final_video(self):
        cleanup.run(self.pdir, 'all', quiet=True)
        left = sorted(p.relative_to(self.pdir).as_posix() for p in self.pdir.rglob('*') if p.is_file())
        self.assertEqual(left, ['credits.md', 'final/demo-upload.mp4', 'project.json'])

    @unittest.skipIf(os.name == 'nt', 'a folder link needs admin rights on Windows (there short 8.3 names do the same)')
    def test_the_final_video_saved_under_another_name_of_the_folder_is_kept(self):
        """1.0.0, found by the Windows check: project.json held the final video's path in another spelling of the same
        folder (Windows' short C:\\Users\\RUNNER~1 names; here a link to the folder), so `final/` counted as "the
        project" and the clean-up deleted the final video with it."""
        alias = Path(self.tmp.name) / 'alias'
        alias.symlink_to(self.out, target_is_directory=True)
        p = dict(self.project)
        p['resolve'] = {'finished': {'export': str(alias / 'demo' / 'final/demo-final.mov'),
                                     'upload': str(alias / 'demo' / 'final/demo-upload.mp4')}}
        (self.pdir / 'project.json').write_text(json.dumps(p), encoding='utf-8')
        cleanup.run(self.pdir, 'all', quiet=True)
        self.assertTrue((self.pdir / 'final' / 'demo-upload.mp4').exists())
        cleanup.run(self.pdir, 'keep_edit', quiet=True)
        self.assertTrue((self.pdir / 'final' / 'demo-upload.mp4').exists())

    def test_a_fresh_export_and_a_shared_folder_are_never_deleted(self):
        p = dict(self.project)
        p['resolve'] = {}                                                       # `final` hasn't seen the export yet
        (self.pdir / 'project.json').write_text(json.dumps(p), encoding='utf-8')
        shared = Path(self.tmp.name) / 'shared-media'
        shared.mkdir()
        (shared / 'copy.mov').write_bytes(b'z' * 10)
        _shutil.rmtree(self.pdir / 'resolve' / 'media')
        try:
            (self.pdir / 'resolve' / 'media').symlink_to(shared)                # resolve/media linked to another project's
        except OSError:                                                         # (Windows without the right: a junction,
            import _winapi                                                      # which needs none, is the same pointer)
            _winapi.CreateJunction(str(shared), str(self.pdir / 'resolve' / 'media'))
        cleanup.run(self.pdir, 'all', quiet=True)
        self.assertTrue((self.pdir / 'final' / 'demo-final.mov').exists())
        self.assertTrue((shared / 'copy.mov').exists())                         # only the link went
        self.assertFalse((self.pdir / 'resolve').exists())


class NoDowngrade(unittest.TestCase):
    """0.12.1: what clean.mp4 had reaches Resolve too: the jump zoom on every other piece (the owner's preference)."""

    def test_the_jump_zoom_in_resolve(self):
        from editkaro import export
        t = tl()
        t['tracks']['V1'] = [{'media': 'm1', 'rec_f': 25 * k, 'len_f': 25, 'src_in': k * 2.0, 'src_out': k * 2.0 + 1.0,
                              'rec_in': float(k)} for k in range(4)]
        with mock.patch.object(export, 'settings', return_value={'jump_zoom': True, 'jump_zoom_scale': 1.08}):
            z = [p['zoom'] for p in export.v1_pieces(t)]
        self.assertEqual([x is not None for x in z], [False, True, False, True])
        self.assertEqual(z[1]['scale'], 1.08)
        self.assertAlmostEqual(z[1]['cy'], (0.08 * 0.40 + 0.5) / 1.08, places=3)     # where render's crop centres it
        for off in ({'jump_zoom': False}, {'jump_zoom': True, 'jump_zoom_resolve': False}):
            with mock.patch.object(export, 'settings', return_value=off):
                self.assertEqual([p['zoom'] for p in export.v1_pieces(t)], [None] * 4)
        t['zooms'] = []                                                          # polished: its own zooms only
        with mock.patch.object(export, 'settings', return_value={'jump_zoom': True}):
            self.assertEqual([p['zoom'] for p in export.v1_pieces(t)], [None] * 4)



from editkaro import post as postmod  # noqa: E402


class Posting(unittest.TestCase):
    """0.13.0: Claude's texts checked against YouTube's rules, the chapters from transcript lines, the credits added,
    and the post kit for PostKaro: the long video for YouTube + Facebook, the teaser for Instagram after YouTube."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pdir = Path(self.tmp.name) / 'review'
        (self.pdir / 'final').mkdir(parents=True)
        (self.pdir / 'credits.md').write_text('# Credits\n\n- P1 ...\n\n## For the video description\n\nClips used for review: '
                                              'Ramayana (2026). All rights belong to their owners.\n', encoding='utf-8')
        (self.pdir / 'timeline.json').write_text(json.dumps(tl()), encoding='utf-8')
        self.upload = self.pdir / 'final' / 'review-upload.mp4'
        self.upload.write_bytes(b'x')
        (self.pdir / 'project.json').write_text(json.dumps({'title': 'Ramayana review', 'resolve': {'finished': {
            'upload': str(self.upload), 'seconds': 120.0}}}), encoding='utf-8')
        self.texts = {'youtube': {'title': 'Ramayana (2026) review', 'description': 'Mera pura review.',
                                  'tags': ['ramayana', 'review']},
                      'facebook': {'text': 'Ramayana review'},
                      'chapters': [{'at': 'L1', 'title': 'Pehla reaction'}, {'at': 'L5', 'title': 'Story'},
                                   {'at': 'L9', 'title': 'Verdict'}],
                      'teaser': {'instagram': 'Kaisi lagi Ramayana? Full video on YouTube: {youtube_link}'}}
        self.patches = [mock.patch.object(postmod, 'line_times', return_value={'L1': 0.5, 'L5': 30.0, 'L9': 95.0}),
                        mock.patch.object(postmod, '_probe_len', return_value=120.0)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def write(self, t):
        (self.pdir / 'final' / 'post-texts.json').write_text(json.dumps(t), encoding='utf-8')

    def test_the_description_gets_chapters_and_credits(self):
        self.write(self.texts)
        t, problems = postmod.texts(self.pdir, tl(), 120.0)
        self.assertEqual(problems, [])
        self.assertEqual(t['chapters'], [[0.0, 'Pehla reaction'], [30.0, 'Story'], [95.0, 'Verdict']])
        self.assertIn('Mera pura review.\n\n0:00 Pehla reaction\n0:30 Story\n1:35 Verdict\n\nClips used for review',
                      t['youtube']['description'])
        self.assertIn('All rights belong', t['facebook']['text'])                    # the credit on Facebook too

    def test_youtube_rules(self):
        bad = json.loads(json.dumps(self.texts))
        bad['youtube']['title'] = 'x' * 101
        bad['chapters'] = [{'at': 'L1', 'title': 'a'}, {'at': 'L99', 'title': 'b'}, {'at': 'L9', 'title': 'c'}]
        bad['teaser']['instagram'] = 'no link here'
        self.write(bad)
        _, problems = postmod.texts(self.pdir, tl(), 100.0)
        text = '\n'.join(problems)
        self.assertIn('101 characters', text)
        self.assertIn('L99', text)                                                   # not a line the edit keeps
        self.assertIn('at least 3', text)
        self.assertIn('{youtube_link}', text)
        short = json.loads(json.dumps(self.texts))
        short['chapters'][2]['at'] = 'L5'                                            # two chapters at one time
        self.write(short)
        _, problems = postmod.texts(self.pdir, tl(), 120.0)
        self.assertTrue(any('0 s long' in p or 'order' in p for p in problems))

    def test_the_post_kit(self):
        self.write(self.texts)
        teaser = Path(self.tmp.name) / '01-teaser.mp4'
        teaser.write_bytes(b'y')
        out, problems, notes = postmod.kit(self.pdir, teaser=str(teaser))
        self.assertEqual(problems, [])
        k = json.loads(out.read_text(encoding='utf-8'))
        long, tz = k['clips']
        self.assertEqual((long['kind'], long['platforms']), ('long', ['youtube', 'facebook']))
        self.assertEqual(long['text']['youtube']['tags'], ['ramayana', 'review'])
        self.assertEqual(tz['platforms'], ['instagram'])
        self.assertEqual(tz['after'], {'clip': 1, 'platform': 'youtube'})
        self.assertIn('{youtube_link}', tz['text']['instagram']['caption'])
        self.assertEqual(json.loads((self.pdir / 'project.json').read_text())['resolve']['teaser'], str(teaser.resolve()))
        out2, _, _ = postmod.kit(self.pdir)                                           # the teaser is remembered
        self.assertEqual(len(json.loads(out2.read_text())['clips']), 2)
        self.assertFalse(any('critic scored' in n for n in notes))                   # 2.0.0: no score, no word
        (self.pdir / 'critic').mkdir()
        (self.pdir / 'critic' / 'fixes.json').write_text(json.dumps(
            {'round': 4, 'final': True, 'score': {'total': 9.1, 'areas': {}, 'must_left': 0, 'min': 9.5}}))
        out3, problems, notes = postmod.kit(self.pdir)
        self.assertIsNotNone(out3)                                                    # a warning, never a stop
        self.assertTrue(any("scored EditKaro's edit 9.1 / 10, under 9.5" in n for n in notes), notes)
        self.assertIsNone(json.loads(out3.read_text())['clips'][0]['note'])          # not in PostKaro's note

    def test_no_upload_video_yet(self):
        (self.pdir / 'project.json').write_text('{}', encoding='utf-8')
        out, problems, _ = postmod.kit(self.pdir)
        self.assertIsNone(out)
        self.assertIn('final', problems[0])


class WindowsResolveFixes(unittest.TestCase):
    """2.1.0 (vision 007): the MP4's size and quality, `blur` skipping unchanged work and cleaning up after a lock,
    project.json kept fresh, and the save script's way of writing."""

    def test_kbps_and_the_size_line(self):
        cfg = {}
        self.assertEqual(handoff.export_kbps(1920, 1080, 30, cfg), 8000)            # YouTube's top for 1080p30
        self.assertEqual(handoff.export_kbps(1920, 1080, 60, cfg), 12000)
        self.assertEqual(handoff.export_kbps(3840, 2160, 60, cfg), 68000)
        self.assertEqual(handoff.export_kbps(2560, 1440, 25, cfg), 16000)
        self.assertEqual(handoff.export_kbps(1080, 1920, 30, cfg), 8000)            # a vertical video: by its short side
        self.assertEqual(handoff.export_kbps(1920, 1080, 30, {'export_kbps': 80000}), 80000)
        self.assertEqual(handoff.export_kbps(1920, 1080, 30, {'export_kbps': 0}), 0)    # Resolve chooses
        self.assertEqual(handoff.export_kbps(1920, 1080, 30, {'export_kbps': 'rubbish'}), 0)
        self.assertEqual(handoff.mp4_size_line(80000, 600), 'about 6.0 GB at 80 Mb/s for 10 min')
        self.assertEqual(handoff.mp4_size_line(0, 600), '')

    def test_windows_gets_the_size_not_the_linux_warning(self):
        with tempfile.TemporaryDirectory() as d:
            for plat, warned in (('win32', False), ('darwin', False), ('linux', True)):
                with mock.patch.object(handoff.sys, 'platform', plat), \
                        mock.patch.object(handoff, 'settings', return_value={'export_kbps': 80000}):
                    dv = handoff.deliver(Path(d), 3840, 2160, 60.0, 284.0, free=5 * 10 ** 9)
                self.assertEqual(bool(dv['warning']), warned, plat)
                self.assertEqual(dv['kbps'], 80000)
                self.assertIn('Mb/s', dv['mp4_size'])

    def _library(self, d, name, timelines):
        import sqlite3
        p = Path(d) / name
        p.mkdir()
        con = sqlite3.connect(p / 'Project.db')
        con.execute('CREATE TABLE Sm2Timeline (Name TEXT)')
        con.executemany('INSERT INTO Sm2Timeline VALUES (?)', [(t,) for t in timelines])
        con.commit()
        con.close()

    def test_the_real_names_in_resolve(self):
        """EK-020: `resolve` said "it makes the project ..." when it was there already."""
        first = (handoff.BASE_TIMELINE, handoff.WORK_TIMELINE)
        with tempfile.TemporaryDirectory() as d:
            self._library(d, 'Lanka-Review', [*first, 'my own'])
            (Path(d) / 'ayodhya').mkdir()                                       # a project without its file
            self.assertEqual(handoff.in_resolve('lanka-review', d), ('Lanka-Review', [*first, 'my own']))
            self.assertEqual(handoff.in_resolve('ayodhya', d), (None, []))
            self.assertEqual(handoff.in_resolve('panchvati', d), (None, []))
            self.assertEqual(handoff.in_resolve('x', Path(d) / 'nowhere'), (None, []))
        self.assertEqual(handoff.next_names([]), first)
        self.assertEqual(handoff.next_names([*first]), (f'{first[0]} (2)', f'{first[1]} (2)'))
        self.assertEqual(handoff.next_names([*first, f'{first[0]} (2)']), (f'{first[0]} (3)', f'{first[1]} (3)'))

    def test_an_export_much_bigger_than_asked(self):
        from editkaro import final
        info = {'duration': 100.0, 'codec': 'h264'}
        self.assertEqual(final.rate_line(info, 1_000_000_000, 80000), '')        # 80 Mb/s, as asked
        self.assertEqual(final.rate_line(info, 1_280_000_000, 80000), '')        # 102: the owner's own choice there
        ln = final.rate_line(info, 3_750_000_000, 80000)                         # 300: Resolve did not take it
        self.assertIn('300 Mb/s, 80 were asked', ln)
        self.assertIn('Rate Control', ln)
        self.assertEqual(final.rate_line(info, 3_750_000_000, 0), '')
        self.assertEqual(final.rate_line({**info, 'codec': 'prores'}, 3_750_000_000, 80000), '')

    def test_the_button_asks_for_the_quality(self):
        text = (ROOT / 'editkaro' / 'resolve_build.lua').read_text(encoding='utf-8')
        self.assertIn('VideoQuality = kbps', text)
        self.assertIn('set_quality(project, d, want)', text)

    def test_the_save_script_tries_three_ways_and_reads_back(self):
        from editkaro import export
        text = export.save_script()
        for needle in ('io.open', 'bmd.writefile with / slashes', 'there(file)', 'local function serialize'):
            self.assertIn(needle, text)
        self.assertNotIn('{{', text)

    def _blur_setup(self, d):
        from editkaro import bgblur
        pdir = Path(d) / 'p'
        (pdir / 'resolve' / 'media').mkdir(parents=True)
        src = Path(d) / 'rec.mp4'
        src.write_bytes(b'x' * 100)
        tl = {'fps': '25/1', 'width': 1920, 'height': 1080,
              'media': {'m1': {'path': str(src), 'kind': 'raw', 'fps': '25/1', 'duration': 30.0, 'width': 1920, 'height': 1080}},
              'tracks': {'V1': [{'media': 'm1', 'src_in': 1.0, 'src_out': 3.0}]}}
        (pdir / 'timeline.json').write_text(json.dumps(tl), encoding='utf-8')
        (pdir / 'project.json').write_text(json.dumps({'title': 'x'}), encoding='utf-8')
        return bgblur, pdir, src

    def test_blur_twice_the_second_says_nothing_changed(self):
        with tempfile.TemporaryDirectory() as d:
            bgblur, pdir, src = self._blur_setup(d)
            made = []

            def fake_blur(sess, src_, sound, a, n, fps, tmp, size, enc, sigma, plate, progress):
                Path(tmp).write_bytes(b'part')
                made.append(1)

            def fake_join(cmd, **kw):
                Path(cmd[-1]).write_bytes(b'joined')
                return mock.Mock(returncode=0, stderr='')

            with mock.patch.object(bgblur, 'session', return_value=mock.Mock(on_gpu=False)), \
                    mock.patch.object(bgblur, 'encoder', return_value=None), \
                    mock.patch('editkaro.export.copies_wanted', return_value=(False, '')), \
                    mock.patch.object(bgblur, 'plate_for', return_value=None), \
                    mock.patch.object(bgblur, 'stretch_has_person', return_value=True), \
                    mock.patch.object(bgblur, 'blur_stretch', side_effect=fake_blur), \
                    mock.patch.object(bgblur.subprocess, 'run', side_effect=fake_join) as run:
                bgblur.make(pdir, 0.5, quiet=True)
                self.assertEqual((len(made), run.call_count), (1, 1))
            with mock.patch.object(bgblur, 'session', side_effect=AssertionError('the model must not load')), \
                    mock.patch('editkaro.export.copies_wanted', return_value=(False, '')), \
                    mock.patch.object(bgblur.subprocess, 'run', side_effect=AssertionError('no ffmpeg')) as run:
                state = bgblur.make(pdir, 0.5, quiet=True)                  # the same inputs: nothing to do
                self.assertTrue(state['on'])
            src.write_bytes(b'x' * 200)                                      # the recording changed: works again
            self.assertFalse(bgblur.unchanged(pdir, state, bgblur.talking_spans(
                json.loads((pdir / 'timeline.json').read_text())), {str(src): bgblur.sig(0.5)}, 0.5,
                json.loads((pdir / 'timeline.json').read_text()), lambda m: m['path']))

    def test_blur_with_the_copy_locked_leaves_no_tmp_and_keeps_both_changes(self):
        with tempfile.TemporaryDirectory() as d:
            bgblur, pdir, src = self._blur_setup(d)

            def fake_blur(sess, src_, sound, a, n, fps, tmp, size, enc, sigma, plate, progress):
                Path(tmp).write_bytes(b'part')
                proj = json.loads((pdir / 'project.json').read_text())      # changed while blur runs (the video's name)
                proj['video_name'] = 'Ram and Sita'
                (pdir / 'project.json').write_text(json.dumps(proj), encoding='utf-8')

            def fake_join(cmd, **kw):
                Path(cmd[-1]).write_bytes(b'joined')
                return mock.Mock(returncode=0, stderr='')

            def locked(a, b):
                bgblur_locked.append(1)
                sys.exit(1)

            bgblur_locked = []
            with mock.patch.object(bgblur, 'session', return_value=mock.Mock(on_gpu=False)), \
                    mock.patch.object(bgblur, 'encoder', return_value=None), \
                    mock.patch('editkaro.export.copies_wanted', return_value=(False, '')), \
                    mock.patch.object(bgblur, 'plate_for', return_value=None), \
                    mock.patch.object(bgblur, 'stretch_has_person', return_value=True), \
                    mock.patch.object(bgblur, 'blur_stretch', side_effect=fake_blur), \
                    mock.patch.object(bgblur.subprocess, 'run', side_effect=fake_join):
                with mock.patch.object(bgblur, 'replace_file', side_effect=locked), \
                        self.assertRaises(SystemExit):
                    bgblur.make(pdir, 0.5, quiet=True)
                self.assertTrue(bgblur_locked)
                self.assertEqual(list((pdir / 'resolve' / 'media').glob('*.tmp.mov')), [])   # nothing half-made
                bgblur.make(pdir, 0.5, quiet=True)                           # then it goes through
            proj = json.loads((pdir / 'project.json').read_text())
            self.assertEqual((proj.get('video_name'), proj.get('background_blur')), ('Ram and Sita', True))

    def test_update_project_reads_fresh(self):
        from editkaro import common
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'project.json').write_text(json.dumps({'a': 1, 'b': 2}), encoding='utf-8')
            common.update_project(d, {'c': 3, 'a': None})
            self.assertEqual(json.loads((Path(d) / 'project.json').read_text()), {'b': 2, 'c': 3})


if __name__ == '__main__':
    unittest.main()
