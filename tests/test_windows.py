"""0.14.0: EditKaro on Windows 10/11, checked here on Linux by pretending to be Windows (sys.platform, os.name, Windows
paths as text, stand-ins for the registry, tasklist and Resolve). Also the cleaned voice reaching Resolve when it reads
your original files (Windows and Mac make no edit copies).

    python run.py test -k Windows
"""
import ast
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('EDITKARO_NO_RESOLVE_INSTALL', '1')

import install  # noqa: E402
import run as launcher  # noqa: E402
from editkaro import cleanup, common, export, final, gpu, handoff, resolve_build, style, voice  # noqa: E402
from tests.test_polish import FUSCRIPT, LUA_BOTH, LUA_FAKE_RESOLVE, FakeResolve, tl  # noqa: E402


def lua(code, d):
    """Run Lua with Resolve's own LuaJIT (fuscript): its printed lines."""
    f = Path(d) / 'probe.lua'
    f.write_text(code, encoding='utf-8')
    r = subprocess.run([FUSCRIPT, '-l', 'lua', str(f)], capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=60)
    return r.stdout.splitlines(), r.stdout + r.stderr


# ---------------------------------------------------------------- install.py and run.py


class WhatThisComputerUses(unittest.TestCase):
    """EK-038: no NVIDIA card is no warning; install.py says what will be used and downloads nothing for a make it doesn't see."""
    def test_by_make(self):
        for chips, asked, starts, says in (([['amd', 'Radeon']], False, ['[ok]'], 'Radeon'), ([['intel', 'Iris']], False, ['[ok]'], 'Iris'),
                                           ([['intel', 'Iris'], ['amd', 'Radeon']], False, ['[ok]'], 'Radeon'), ([], False, ['[ok]'], 'the processor does everything'),
                                           ([], True, ['[!]', '[ok]'], '--gpu is for NVIDIA'), ([['amd', 'Radeon'], ['nvidia', 'RTX']], False, ['[!]', '[ok]'], 'driver')):
            got = install.what_it_uses(chips, asked, 'slow')
            self.assertEqual([x.split()[0] for x in got], starts, chips)
            self.assertIn(says, ' '.join(got))

    def test_nothing_is_installed_without_an_nvidia_card(self):
        asked = []

        def run(cmd, **kw):
            asked.append(cmd)
            return mock.Mock(returncode=0, stdout='0\nlibrary-a library-b\namd|Radeon (TM)\n')
        with mock.patch.object(install.subprocess, 'run', side_effect=run), mock.patch.object(install.sys, 'platform', 'win32'), \
                mock.patch('builtins.print') as said:
            self.assertFalse(install.setup_gpu())
        self.assertEqual(len(asked), 1)                                     # only the question itself
        self.assertIn('Radeon (TM)', said.call_args.args[0])


class InstallOnWindows(unittest.TestCase):
    def test_which_python_works_on_windows(self):
        """OpenTimelineIO has Windows packages for Python 3.10-3.13 only (PyPI, 2026-11-26): 3.14 stops early there
        (on Linux it is built, as on the owner's Fedora); an ARM Python finds no packages at all."""
        self.assertIsNone(install.python_problem((3, 13), 'nt', 'AMD64'))
        self.assertIsNone(install.python_problem((3, 12), 'nt', 'AMD64'))
        self.assertIn('3.13', install.python_problem((3, 14), 'nt', 'AMD64'))
        self.assertIn('ARM', install.python_problem((3, 13), 'nt', 'ARM64'))
        self.assertIsNone(install.python_problem((3, 14), 'fedora', 'x86_64'))       # the owner's laptop: unchanged
        self.assertIn('too new', install.python_problem((3, 15), 'nt', 'AMD64'))
        self.assertIn('py -3.13 install.py', install.PYTHON_HINT['nt'])

    def test_a_console_without_hindi_letters_does_not_stop_the_install(self):
        """Windows' own Python isn't in UTF-8 mode: through a pipe (as Claude Code reads it) a Hindi user name in a
        path would stop install.py with an error; it is printed with "?" instead."""
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding='cp1252')
        with mock.patch.object(sys, 'stdout', out), mock.patch.object(sys, 'stderr', out):
            with self.assertRaises(UnicodeEncodeError):
                print('C:\\Users\\अमन\\EditKaro')
            install.safe_console()
            print('C:\\Users\\अमन\\EditKaro')
            out.flush()
        self.assertIn(b'C:\\Users\\???\\EditKaro', raw.getvalue())

    def test_programs_output_is_read_leniently(self):
        """Every program install.py reads (ffmpeg, node, pip's Python) is decoded as UTF-8 that never fails: install.py
        runs outside UTF-8 mode on Windows, where the old code page would be used, and a letter it lacks would stop it."""
        tree = ast.parse((ROOT / 'install.py').read_text(encoding='utf-8'))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, 'attr', '') == 'run':
                kw = {k.arg: k.value for k in n.keywords}
                if isinstance(kw.get('text'), ast.Constant) and kw['text'].value:
                    self.assertIn('errors', kw, f'install.py line {n.lineno}')
                    self.assertIn('encoding', kw, f'install.py line {n.lineno}')

    def test_onedrive_and_long_paths(self):
        env = {'OneDrive': r'C:\Users\me\OneDrive - Acme'}
        self.assertIn('OneDrive', install.onedrive_warning(r'C:\Users\me\OneDrive - Acme\Desktop\EditKaro', 'nt', env))
        self.assertIn('OneDrive', install.onedrive_warning(r'C:\Users\me\onedrive\EditKaro', 'nt', {}))
        self.assertIsNone(install.onedrive_warning(r'C:\Users\me\EditKaro', 'nt', env))
        self.assertIsNone(install.onedrive_warning('/home/me/OneDrive/EditKaro', 'fedora', env))
        deep = 'C:\\Users\\me\\' + 'projects\\' * 10 + 'EditKaro'
        self.assertIn('long paths', install.long_paths_note(deep, 'nt', enabled=False))
        self.assertIsNone(install.long_paths_note(deep, 'nt', enabled=True))
        self.assertIsNone(install.long_paths_note(r'C:\Users\me\EditKaro', 'nt', enabled=False))
        self.assertIsNone(install.long_paths_note(deep, 'fedora'))

    def test_ffmpeg_found_right_after_winget(self):
        """winget puts ffmpeg on the PATH of NEW terminals only: install.py and run.py find it in WinGet's folders."""
        with tempfile.TemporaryDirectory() as d:
            local = Path(d) / 'Local'
            bin_dir = local / 'Microsoft' / 'WinGet' / 'Packages' / 'Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe' \
                / 'ffmpeg-8.0-full_build' / 'bin'
            bin_dir.mkdir(parents=True)
            (bin_dir / 'ffmpeg.exe').write_bytes(b'MZ')
            for module in (install, launcher):
                env = {'LOCALAPPDATA': str(local), 'ProgramFiles': str(Path(d) / 'PF'), 'PATH': r'C:\Windows'}
                with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(os, 'name', 'nt'), \
                        mock.patch.object(sys, 'platform', 'win32'), mock.patch('shutil.which', return_value=None):
                    module.find_ffmpeg()
                    self.assertTrue(os.environ['PATH'].startswith(str(bin_dir) + os.pathsep), module.__name__)


# ---------------------------------------------------------------- paths and names

class PathsOnWindows(unittest.TestCase):
    def test_file_urls_for_resolve(self):
        """timeline.otio (file:///C:/...), timeline.xml (file://localhost/C:/...) and back (qa): spaces and Hindi
        %-encoded, a network share as file://server/share/..., Windows' long-path prefix dropped."""
        p = r'C:\Users\Aman\Videos\मेरी वीडियो #1.mp4'
        url = export.file_url(p, windows=True)
        self.assertEqual(url, 'file:///C:/Users/Aman/Videos/%E0%A4%AE%E0%A5%87%E0%A4%B0%E0%A5%80%20'
                              '%E0%A4%B5%E0%A5%80%E0%A4%A1%E0%A4%BF%E0%A4%AF%E0%A5%8B%20%231.mp4')
        self.assertEqual(export.path_of_url(url, windows=True), p)
        x = export.xml_url(p, windows=True)
        self.assertTrue(x.startswith('file://localhost/C:/Users/Aman/Videos/'))
        self.assertEqual(export.path_of_url(x, windows=True), p)
        share = r'\\nas\videos\raw take.mp4'
        self.assertEqual(export.file_url(share, windows=True), 'file://nas/videos/raw%20take.mp4')
        self.assertEqual(export.xml_url(share, windows=True), 'file://nas/videos/raw%20take.mp4')
        self.assertEqual(export.path_of_url('file://nas/videos/raw%20take.mp4', windows=True), share)
        self.assertEqual(export.file_url(r'\\?\D:\a b.mp4', windows=True), 'file:///D:/a%20b.mp4')
        self.assertEqual(export.file_url(r'\\?\UNC\nas\v\a.mp4', windows=True), 'file://nas/v/a.mp4')
        # Linux and Mac: exactly as before (Python's Path.as_uri; the form Resolve 21.1 took)
        posix = '/home/me/Videos/मेरी वीडियो:1.mp4'
        from pathlib import PurePosixPath                   # (a Linux path, also when the test runs on Windows)
        self.assertEqual(export.file_url(posix, windows=False), PurePosixPath(posix).as_uri())
        self.assertEqual(export.path_of_url(PurePosixPath(posix).as_uri(), windows=False), posix)
        self.assertEqual(export.xml_url(posix, windows=False), 'file://localhost' + PurePosixPath(posix).as_uri()[7:])

    def test_names_windows_refuses(self):
        self.assertEqual(common.slugify('CON'), 'con-video')
        self.assertEqual(common.slugify('nul'), 'nul-video')
        self.assertEqual(common.slugify('Ramayana: Review? <part 1>'), 'ramayana-review-part-1')
        self.assertEqual(common.slugify('रामायण review'), 'रामायण-review')
        self.assertEqual(common.safe_name('b3: "the" poster?'), 'b3- -the- poster-')
        self.assertEqual(common.safe_name('?'), '-')
        self.assertEqual(common.safe_name('aux', 'card-001'), 'aux-card-001')
        self.assertEqual(common.safe_name('name. '), 'name')
        self.assertEqual(common.safe_name(''), 'file')

    def test_within_on_windows_ignores_case_and_slashes(self):
        self.assertTrue(common.within(r'c:\users\me\editkaro\output\demo\clean.mp4', r'C:\Users\Me\EditKaro\output\demo',
                                      windows=True))
        self.assertTrue(common.within('C:/Users/Me/EditKaro/output/demo/x', r'C:\Users\Me\EditKaro\output\demo',
                                      windows=True))
        self.assertFalse(common.within(r'C:\Users\Me\EditKaro\output\demo2\x', r'C:\Users\Me\EditKaro\output\demo',
                                       windows=True))
        self.assertFalse(common.within('/home/me/Demo/x', '/home/me/demo', windows=False))     # Linux: case counts
        self.assertTrue(common.within('/home/me/demo/x', '/home/me/demo', windows=False))

    def test_resolves_scripts_folder_on_windows(self):
        with mock.patch.object(sys, 'platform', 'win32'), \
                mock.patch.dict(os.environ, {'APPDATA': r'C:\Users\me\AppData\Roaming'}):
            got = export.scripts_folder()
        self.assertEqual(got.parts[-6:], ('Blackmagic Design', 'DaVinci Resolve', 'Support', 'Fusion', 'Scripts', 'Utility'))
        self.assertTrue(str(got).startswith(r'C:\Users\me\AppData\Roaming'))

    def test_the_plan_inside_the_lua_button_keeps_windows_paths_and_hindi(self):
        """The plan written into EditKaro.lua: backslashes, quotes, Hindi letters and line breaks come back exactly
        (Resolve's own LuaJIT reads it); the log file is found next to a Windows pointer path."""
        if not FUSCRIPT:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        tricky = 'C:\\Users\\अमन\\Videos\\"raw" take\\new\\1.mp4\nline 2'
        line = next(ln for ln in (ROOT / 'editkaro' / 'resolve_build.lua').read_text(encoding='utf-8').splitlines()
                    if ln.startswith('local LOG = '))
        pointer = 'C:\\Users\\अमन\\.cache\\editkaro\\resolve-latest.setting'
        with tempfile.TemporaryDirectory() as d:
            out, both = lua(f'local plan = {export.to_lua({"path": tricky, "n": [1, 2.5]})}\n'
                            f'local POINTER = [==[{pointer}]==]\n{line}\n'
                            'io.write("PATH\\t", plan.path, "\\n")\nprint("LOG\\t" .. LOG)\n'
                            'print("N\\t" .. plan.n[2])\n', d)
        text = '\n'.join(out)
        self.assertIn('PATH\t' + tricky, text, both)
        self.assertIn('LOG\tC:\\Users\\अमन\\.cache\\editkaro\\resolve-build.log', out, both)
        self.assertIn('N\t2.5', out, both)


# ---------------------------------------------------------------- DaVinci Resolve on Windows

class ResolveOnWindows(unittest.TestCase):
    def test_resolve_found_in_program_files_or_where_you_said(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / 'Blackmagic Design' / 'DaVinci Resolve' / 'Resolve.exe'
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b'MZ')
            with mock.patch.object(sys, 'platform', 'win32'), mock.patch.dict(os.environ, {'ProgramFiles': d}), \
                    mock.patch.object(handoff, 'settings', return_value={}):
                self.assertEqual(handoff.resolve_app(), exe)
            elsewhere = Path(d) / 'D' / 'Resolve.exe'
            elsewhere.parent.mkdir()
            elsewhere.write_bytes(b'MZ')
            with mock.patch.object(sys, 'platform', 'win32'), mock.patch.dict(os.environ, {'ProgramFiles': d}), \
                    mock.patch.object(handoff, 'settings', return_value={'resolve_app': f'"{elsewhere}"'}):
                self.assertEqual(handoff.resolve_app(), elsewhere)
            with mock.patch.object(sys, 'platform', 'win32'), \
                    mock.patch.dict(os.environ, {'ProgramFiles': str(Path(d) / 'none'), 'ProgramW6432': ''}), \
                    mock.patch.object(handoff, 'settings', return_value={}), \
                    mock.patch.object(handoff.Path, 'exists', return_value=False):
                self.assertIsNone(handoff.resolve_app())

    def test_is_resolve_running(self):
        """tasklist's answer, in any language (a German Windows says "keine Aufgaben"), read leniently."""
        def answer(text):
            return mock.patch.object(handoff.subprocess, 'run',
                                     return_value=subprocess.CompletedProcess([], 0, stdout=text, stderr=''))
        with mock.patch.object(sys, 'platform', 'win32'):
            with answer('"Resolve.exe","11432","Console","1","2,113,540 K"\r\n'):
                self.assertTrue(handoff.resolve_running())
            with answer('INFORMATION: No tasks are running which match the specified criteria.\r\n'):
                self.assertFalse(handoff.resolve_running())
            with answer('INFORMATION: Es werden keine Aufgaben mit den angegebenen Kriterien ausgef\ufffdhrt.\r\n'):
                self.assertFalse(handoff.resolve_running())
            with mock.patch.object(handoff.subprocess, 'run', side_effect=subprocess.TimeoutExpired('tasklist', 20)):
                self.assertFalse(handoff.resolve_running())
            with mock.patch.object(handoff.subprocess, 'run') as run:
                run.return_value = subprocess.CompletedProcess([], 0, stdout='', stderr='')
                handoff.resolve_running()
                self.assertEqual(run.call_args.kwargs.get('errors'), 'replace')

    def test_resolve_starts_from_its_own_folder_and_stays_open(self):
        app = Path(r'C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe')
        with mock.patch.object(sys, 'platform', 'win32'), mock.patch.object(handoff.subprocess, 'Popen') as popen:
            handoff.launch(app)
            kw = popen.call_args.kwargs
            self.assertEqual(popen.call_args.args[0], [str(app)])
            self.assertEqual(kw['cwd'], str(app.parent))
            self.assertEqual(kw['creationflags'], handoff.WIN_DETACHED | handoff.WIN_BREAKAWAY)
            self.assertNotIn('start_new_session', kw)
        # a terminal that doesn't let a program leave its job: started without that
        with mock.patch.object(sys, 'platform', 'win32'), \
                mock.patch.object(handoff.subprocess, 'Popen', side_effect=[PermissionError(5, 'denied'), None]) as popen:
            handoff.launch(app)
            self.assertEqual(popen.call_count, 2)
            self.assertEqual(popen.call_args.kwargs['creationflags'], handoff.WIN_DETACHED)

    def test_help_on_windows(self):
        with mock.patch.object(sys, 'platform', 'win32'):
            text = ' '.join(handoff.install_help())
        self.assertIn('Windows', text)
        self.assertIn('resolve_app', text)
        self.assertNotIn('sudo', text)

    def test_windows_needs_no_edit_copies(self):
        project = {'sources': [{'fps': 30.0, 'vfr': False}]}
        with mock.patch.object(sys, 'platform', 'win32'):
            self.assertEqual(export.copies_wanted(project, {'resolve_copies': 'auto'})[0], False)
            self.assertEqual(export.copies_wanted({'sources': [{'fps': 30.0, 'vfr': True}]}, {})[0], True)  # drift


# ---------------------------------------------------------------- the cleaned voice in Resolve (no edit copies)

def voiced(d):
    """A made-up timeline (4 pieces of /x/raw.mp4 at 25 fps) whose recording has a cleaned voice."""
    t = tl()
    wav = Path(d) / 'resolve' / 'media' / 'voice-part-01.wav'
    wav.parent.mkdir(parents=True, exist_ok=True)
    wav.write_bytes(b'RIFF')
    return t, {'m1': str(wav)}, wav


class CleanVoiceInResolve(unittest.TestCase):
    def test_the_plan_takes_a1_from_the_cleaned_voice(self):
        with tempfile.TemporaryDirectory() as d:
            t, voices, wav = voiced(d)
            with mock.patch.object(export, 'has_sound', return_value=True), \
                    mock.patch.object(export, 'settings', return_value={'jump_zoom': False}):
                before = export.resolve_plan(t, 'x', False)
                plan = export.resolve_plan(t, 'x', False, voices)
        self.assertEqual([c['media_type'] for c in before['clips']], [None] * 4)          # without: as before
        pics = [c for c in plan['clips'] if c['track_kind'] == 'video']
        sounds = [c for c in plan['clips'] if c.get('voice')]
        self.assertEqual(len(pics), 4)
        self.assertEqual(len(sounds), 4)
        for p, s, it in zip(pics, sounds, t['tracks']['V1']):
            self.assertEqual((p['media_type'], p['path']), (1, str(Path('/x/raw.mp4').resolve())))
            self.assertEqual((s['track_kind'], s['track'], s['media_type'], s['path']), ('audio', 1, 2, str(wav.resolve())))
            self.assertEqual((s['record'], s['start'], s['end'] - s['start'] + 1), (p['record'], p['start'], it['len_f']))
            self.assertEqual(s['start'], int(round(it['src_in'] * 25)))                    # the same second of the take
            self.assertEqual(p['link'], s['link'])
        self.assertEqual(plan['audio_tracks'], 1)
        self.assertEqual(sum(1 for c in plan['clips'] if not c.get('voice')), len(before['clips']))   # what qa counts

    def test_an_edit_copy_already_carries_it(self):
        with tempfile.TemporaryDirectory() as d:
            t, voices, _ = voiced(d)
            copy = Path(d) / 'raw.dnxhr_sq.mov'
            copy.write_bytes(b'x')
            t['media']['m1']['edit_copy'] = str(copy)
            self.assertIsNone(export.voice_of(t, t['tracks']['V1'][0], True, voices))      # Linux: the copy has it
            self.assertIsNotNone(export.voice_of(t, t['tracks']['V1'][0], False, voices))  # --originals: the wav
            self.assertIsNone(export.voice_of(t, t['tracks']['V1'][0], False, None))

    def test_otio_and_xml_point_a1_at_the_cleaned_voice(self):
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as d:
            t, voices, wav = voiced(d)
            with mock.patch.object(export, 'has_sound', return_value=True):
                o = export.otio_timeline(t, 'x', False, voices=voices)
                xml = export.fcp7_xml(t, 'x', False, voices)
        v1, a1 = o.tracks[0], next(tr for tr in o.tracks if tr.name == 'A1')
        self.assertTrue(all(c.media_reference.target_url.endswith('/x/raw.mp4') for c in v1))
        self.assertTrue(all(c.media_reference.target_url.endswith('voice-part-01.wav') for c in a1))
        self.assertEqual([c.source_range for c in v1], [c.source_range for c in a1])
        root = ET.fromstring(xml.split('\n', 2)[2])
        files = {f.get('id'): f.find('pathurl').text for f in root.iter('file') if f.find('pathurl') is not None}
        audio = root.findall('.//audio/track')[0].findall('clipitem')
        self.assertEqual(len(audio), 4)
        first = audio[0].find('file')
        self.assertTrue(files[first.get('id')].endswith('voice-part-01.wav'))
        self.assertIsNone(first.find('media/video'))                                     # a sound file
        self.assertEqual([a.find('in').text for a in audio],
                         [v.find('in').text for v in root.findall('.//video/track')[0].findall('clipitem')])

    def test_the_python_button_places_and_links_them(self):
        with tempfile.TemporaryDirectory() as d:
            t, voices, _ = voiced(d)
            with mock.patch.object(export, 'has_sound', return_value=True):
                plan = export.resolve_plan(t, 'My video (EditKaro)', False, voices)
        fake = FakeResolve()
        with redirect_stdout(io.StringIO()) as said:
            self.assertTrue(resolve_build.build(fake, plan))
        self.assertEqual([a.get('mediaType') for a in fake.appended], [1, 1, 1, 1, 2, 2, 2, 2])
        self.assertEqual(len(fake.linked), 4)
        for items, on in fake.linked:
            self.assertTrue(on)
            self.assertEqual(sorted(k for k, _ in items), ['audio', 'video'])
            self.assertEqual(len({f for _, f in items}), 1)                                # the same moment
        self.assertIn('4 of 4 clips linked', said.getvalue())
        self.assertEqual(len(fake.imported), 2)                                            # the video and the wav

    def test_the_lua_button_does_the_same(self):
        if not FUSCRIPT:
            self.skipTest('no fuscript (DaVinci Resolve not installed here)')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            t, voices, _ = voiced(d)
            with mock.patch.object(export, 'has_sound', return_value=True):
                plan = export.resolve_plan(t, 'My video (EditKaro)', False, voices)
            fake = FakeResolve()
            with redirect_stdout(io.StringIO()):
                resolve_build.build(fake, plan)
            want = [(a['trackIndex'], a['recordFrame'], a['startFrame'], a['endFrame'], a.get('mediaType') or 0)
                    for a in fake.appended]
            with mock.patch('editkaro.common.CACHE', d):
                (d / 'EditKaro.lua').write_text(export.lua_script(plan), encoding='utf-8')
            harness = (LUA_FAKE_RESOLVE.replace('{COUNTED}', 'true')
                       .replace('rawset(_G, "EDITKARO_PLAN", [==[{PLAN}]==])', 'rawset(_G, "bmd", nil)')
                       .replace('{SCRIPT}', str(d / 'EditKaro.lua')).replace('{RUNS}', '1').replace('{FORMATS}', LUA_BOTH))
            (d / 'harness.lua').write_text(harness, encoding='utf-8')
            r = subprocess.run([FUSCRIPT, '-l', 'lua', str(d / 'harness.lua')], capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=60)
        lines = [ln.split('\t') for ln in r.stdout.splitlines() if '\t' in ln]
        self.assertEqual([tuple(int(float(v)) for v in ln[1:]) for ln in lines if ln[0] == 'APPEND'], want,
                         r.stdout + r.stderr)
        self.assertIn(['LINKED', '4'], lines, r.stdout + r.stderr)
        self.assertIn('4 of 4 clips linked', r.stdout)

    def test_windows_paths_from_the_media_pool_match(self):
        """Resolve on Windows may give a file's path back with other slashes or letter case: it is the same file, and
        a second click imports nothing twice."""
        self.assertEqual(resolve_build.pathkey(r'C:\Users\Me\Videos\a.mp4'), resolve_build.pathkey('c:/users/me/videos/A.MP4'))
        self.assertEqual(resolve_build.pathkey(r'\\NAS\v\a.mp4'), '//nas/v/a.mp4')
        self.assertNotEqual(resolve_build.pathkey('/home/me/A.mp4'), resolve_build.pathkey('/home/me/a.mp4'))
        with mock.patch.object(export, 'has_sound', return_value=True):
            plan = export.resolve_plan(tl(), 'My video (EditKaro)', False)
        for c in plan['clips']:
            c['path'] = r'C:\Users\Me\Videos\raw.mp4'
        fake = FakeResolve()
        with redirect_stdout(io.StringIO()):
            resolve_build.build(fake, plan)
            fake.pool_files[fake.current] = ['c:/users/me/videos/RAW.mp4']               # as Resolve reports it
            fake.imported.clear()
            resolve_build.build(fake, plan)
        self.assertEqual(fake.imported, [])

    def test_the_cleaned_voice_made_ready_for_resolve(self):
        """voice/part-01.wav (mono float, peaks over full scale) -> resolve/media/voice-part-01.wav: stereo 48 kHz
        16-bit, limited, the same length and not a sample late; made once; kept when Resolve holds it open."""
        if not shutil.which('ffmpeg'):
            self.skipTest('no ffmpeg')
        import soundfile as sf
        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            (pdir / 'voice').mkdir()
            src = pdir / 'voice' / 'part-01.wav'
            x = np.zeros(48000 * 2, np.float32)
            x[48000:48000 + 480] = 1.4 * np.sin(np.arange(480) / 480 * 2 * np.pi * 10)    # a repaired peak over 0 dBFS
            sf.write(str(src), x, 48000, subtype='FLOAT')
            (pdir / 'voice' / 'voice.json').write_text(json.dumps({'/x/raw.mp4': {'wav': str(src)}}), encoding='utf-8')
            raw = {'path': '/x/raw.mp4', 'kind': 'raw'}
            with mock.patch.object(voice, 'settings', return_value={}):
                out = Path(voice.resolve_sound(pdir, raw))
                self.assertEqual(out, pdir / 'resolve' / 'media' / 'voice-part-01.wav')
                y, sr = sf.read(str(out), always_2d=True)
                info = sf.info(str(out))
                self.assertEqual((sr, y.shape[1], info.subtype, len(y)), (48000, 2, 'PCM_16', len(x)))
                self.assertLessEqual(np.abs(y).max(), 0.98)
                onset = int(np.argmax(np.abs(y[:, 0]) > 0.01)) - int(np.argmax(np.abs(x) > 0.01))
                self.assertLessEqual(abs(onset), 2)                                         # in sync (no limiter delay)
                t0 = out.stat().st_mtime
                time.sleep(0.05)
                self.assertEqual(Path(voice.resolve_sound(pdir, raw)), out)
                self.assertEqual(out.stat().st_mtime, t0)                                  # not made again
                os.utime(src, (t0 + 10, t0 + 10))                                         # the voice cleaned again
                with mock.patch.object(os, 'replace', side_effect=PermissionError(13, 'in use')), \
                        redirect_stdout(io.StringIO()) as said:
                    self.assertEqual(Path(voice.resolve_sound(pdir, raw)), out)            # Resolve has it open
                self.assertIn('Close Resolve', said.getvalue())
                self.assertFalse(list((pdir / 'resolve' / 'media').glob('*.tmp.wav')))
                self.assertIsNone(voice.resolve_sound(pdir, {'path': '/x/other.mp4', 'kind': 'raw'}))  # no cleaned voice
            with mock.patch.object(voice, 'settings', return_value={'voice_clean': 'off'}):
                self.assertIsNone(voice.resolve_sound(pdir, raw))                          # the way back

    def test_the_way_back(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'audio16k.wav').write_bytes(b'x')
            t = tl()
            with mock.patch.object(export, 'settings', return_value={'resolve_clean_voice': False}), \
                    mock.patch.object(voice, 'prepare') as prep:
                self.assertEqual(export.resolve_voices(Path(d), t), {})
                prep.assert_not_called()
            with mock.patch.object(export, 'settings', return_value={}), \
                    mock.patch.object(voice, 'prepare', return_value={}), \
                    mock.patch.object(voice, 'resolve_sound', return_value='/p/voice-part-01.wav'):
                self.assertEqual(export.resolve_voices(Path(d), t), {'m1': '/p/voice-part-01.wav'})
            with mock.patch.object(export, 'settings', return_value={}), \
                    mock.patch.object(voice, 'prepare', side_effect=SystemExit(1)), redirect_stdout(io.StringIO()):
                self.assertEqual(export.resolve_voices(Path(d), t), {})                   # never stops the export

    def test_resolve_hands_over_a_voice_cleaned_since(self):
        class Stop(Exception):
            pass

        with tempfile.TemporaryDirectory() as d:
            pdir = Path(d)
            t = tl()
            t['built'] = '2000-01-01T00:00:00'
            (pdir / 'timeline.json').write_text(json.dumps(t), encoding='utf-8')
            edit = pdir / 'resolve' / 'edit.json'
            edit.parent.mkdir()
            edit.write_text('{}', encoding='utf-8')
            (pdir / 'voice').mkdir()
            part = pdir / 'voice' / 'part-01.wav'
            part.write_bytes(b'x')
            now = time.time()
            os.utime(edit, (now - 100, now - 100))
            os.utime(part, (now, now))
            with mock.patch('editkaro.export.export', side_effect=Stop) as exp:
                with self.assertRaises(Stop):
                    handoff.open_in_resolve(pdir, launch_it=False, quiet=True, anyway=True)
                exp.assert_called_once()
            os.utime(part, (now - 200, now - 200))
            with mock.patch('editkaro.export.export', side_effect=Stop) as exp, \
                    mock.patch('editkaro.export.copies_wanted', side_effect=Stop):
                with self.assertRaises(Stop):
                    handoff.open_in_resolve(pdir, launch_it=False, quiet=True, anyway=True)
                exp.assert_not_called()


# ---------------------------------------------------------------- the clean-up and your export

class CleanupOnWindows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / 'out'
        self.lib = Path(self.tmp.name) / 'lib'
        self.pdir = self.out / 'demo'
        for rel, size in (('resolve/media/raw.dnxhr_sq.mov', 5000), ('resolve/media/voice-part-01.wav', 700),
                          ('clean.mp4', 3000), ('check/edit-sound.wav', 100), ('final/demo-upload.mp4', 500)):
            f = self.pdir / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b'x' * size)
        (self.pdir / 'timeline.json').write_text('{"media": {}}', encoding='utf-8')
        (self.pdir / 'project.json').write_text(json.dumps({'resolve': {'finished': {
            'export': str(self.pdir / 'final/demo-upload.mp4'), 'upload': str(self.pdir / 'final/demo-upload.mp4')}}}),
            encoding='utf-8')
        self.lib.mkdir()
        self.patches = [mock.patch.object(cleanup, 'OUTPUT', self.out),
                        mock.patch('editkaro.assets.library', return_value=self.lib)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_a_file_resolve_holds_open_is_skipped_and_the_rest_goes(self):
        """Windows can't delete a file another program has open (Resolve keeps an open project's clips open): the
        clean-up skips it, finishes everything else, and says to close Resolve and run it again."""
        real = os.unlink

        def unlink(path, *a, **kw):
            if Path(path).name == 'voice-part-01.wav':
                raise PermissionError(13, 'The process cannot access the file because it is being used')
            return real(path, *a, **kw)

        with mock.patch('os.unlink', unlink), redirect_stdout(io.StringIO()) as said:
            freed = cleanup.run(self.pdir, 'keep_edit')
        self.assertEqual(freed, 5000 + 3000 + 100)
        self.assertTrue((self.pdir / 'resolve' / 'media' / 'voice-part-01.wav').exists())
        self.assertFalse((self.pdir / 'resolve' / 'media' / 'raw.dnxhr_sq.mov').exists())
        self.assertFalse((self.pdir / 'clean.mp4').exists() or (self.pdir / 'check').exists())
        self.assertTrue((self.pdir / 'final' / 'demo-upload.mp4').exists())
        self.assertIn('Close Resolve', said.getvalue())
        self.assertEqual(json.loads((self.pdir / 'project.json').read_text(encoding='utf-8'))['cleaned'][-1]['left'], 1)
        with redirect_stdout(io.StringIO()) as said:                                       # Resolve closed: again
            self.assertEqual(cleanup.run(self.pdir, 'keep_edit'), 700)
        self.assertNotIn('could not be deleted', said.getvalue())

    def test_a_locked_single_file_too(self):
        with mock.patch.object(Path, 'unlink', side_effect=PermissionError(13, 'in use')), \
                redirect_stdout(io.StringIO()) as said:
            freed = cleanup.run(self.pdir, 'keep_edit')
        self.assertTrue((self.pdir / 'clean.mp4').exists())                                # skipped, no crash
        self.assertEqual(freed, 5000 + 700 + 100)                                          # the folders went
        self.assertIn('1 file(s) could not be deleted', said.getvalue())

    def test_read_only_files_are_made_writable_first(self):
        f = self.pdir / 'clean.mp4'
        f.chmod(stat.S_IREAD)
        calls = []

        def windows_like_unlink(path):                                                      # Windows refuses read-only
            calls.append(path)
            if not os.stat(path).st_mode & stat.S_IWRITE:
                raise PermissionError(13, 'read-only')
            os.unlink(path)

        cleanup._writable_again(windows_like_unlink, str(f), None)
        self.assertFalse(f.exists())
        self.assertEqual(len(calls), 1)

    def test_a_windows_junction_counts_as_a_link(self):
        """A junction (a folder that only points elsewhere, as `mklink /J` makes) is deleted as a link: what it points
        to is never touched, and its size isn't counted."""
        st = os.stat_result((stat.S_IFDIR, 0, 0, 0, 0, 0, 0, 0, 0, 0))          # a plain folder (no Windows bits)
        fake = mock.Mock(st_mode=stat.S_IFDIR, st_file_attributes=0x400, st_reparse_tag=0xA0000003, st_size=0)
        with mock.patch('os.lstat', return_value=fake):
            self.assertTrue(cleanup.is_link(self.pdir / 'resolve' / 'media'))
        with mock.patch('os.lstat', return_value=st):
            self.assertFalse(cleanup.is_link(self.pdir / 'resolve' / 'media'))


class FinalOnWindows(unittest.TestCase):
    def test_where_windows_keeps_videos_desktop_and_downloads(self):
        reg = {'My Video': r'D:\Videos', 'Desktop': r'C:\Users\me\OneDrive\Desktop'}

        def read(name):
            if name not in reg:
                raise OSError('no value')
            return reg[name]

        got = final.windows_folders(read)
        self.assertEqual([str(p) for p in got], [r'D:\Videos', r'C:\Users\me\OneDrive\Desktop'])
        home = Path('/h/me')
        with mock.patch.object(final, 'windows_folders', return_value=[Path('/d/Videos')]), \
                mock.patch.dict(os.environ, {'OneDrive': '/h/me/OneDrive'}):
            places = final.export_folders(home, windows=True)
        self.assertEqual(places[0], Path('/d/Videos'))
        self.assertIn(Path('/h/me/OneDrive/Desktop'), places)
        self.assertEqual(places[-1], home)
        self.assertEqual(final.export_folders(home, windows=False),
                         [home / 'Videos', home / 'Desktop', home / 'Downloads', home])

    def test_an_export_on_the_onedrive_desktop_is_found(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            desk = d / 'OneDrive' / 'Desktop'
            desk.mkdir(parents=True)
            (desk / 'demo-final.mp4').write_bytes(b'x' * 100)
            pdir = d / 'out' / 'demo'
            pdir.mkdir(parents=True)
            project = {'resolve': {'opened': '2000-01-01T00:00:00', 'final_dir': str(pdir / 'final')}}
            with mock.patch.object(final, 'export_folders', return_value=[desk, d / 'missing']):
                got = final.candidates(pdir, project, home=d)
        self.assertEqual([c['path'] for c in got], [desk / 'demo-final.mp4'])
        self.assertEqual(got[0]['where'], 'elsewhere')


# ---------------------------------------------------------------- the rest

class OtherWindowsBits(unittest.TestCase):
    def test_a_file_in_use_is_replaced_once_it_is_free(self):
        real = os.replace
        tries = []

        def busy_twice(a, b):
            tries.append(1)
            if len(tries) < 3:
                raise PermissionError(13, 'in use')
            return real(a, b)

        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'timeline.json'
            with mock.patch('os.replace', busy_twice), mock.patch('time.sleep'):
                common.save_json(f, {'a': 1})
            self.assertEqual(json.loads(f.read_text(encoding='utf-8')), {'a': 1})
            self.assertEqual(len(tries), 3)
            (Path(d) / 'x.tmp').write_text('1', encoding='utf-8')
            with mock.patch('os.replace', side_effect=PermissionError(13, 'in use')), mock.patch('time.sleep'), \
                    mock.patch('sys.stderr', new_callable=io.StringIO) as err:
                with self.assertRaises(SystemExit):
                    common.replace_file(Path(d) / 'x.tmp', f)
            self.assertIn('open in another program', err.getvalue())

    def test_free_memory_on_windows(self):
        """The voice separation checks free memory first (Linux: /proc/meminfo); on Windows it asks Windows."""
        class Kernel32:
            def GlobalMemoryStatusEx(self, ref):
                ref._obj.ullAvailPhys = 9 * 10 ** 9
                return 1

        self.assertAlmostEqual(style.free_memory_gb(Kernel32()), 9.0)

        class Broken:
            def GlobalMemoryStatusEx(self, ref):
                return 0

        self.assertIsNone(style.free_memory_gb(Broken()))

    def test_nvidia_libraries_are_in_bin_on_windows(self):
        """pip's NVIDIA packages keep their DLLs in nvidia/<name>/bin on Windows (lib on Linux)."""
        with tempfile.TemporaryDirectory() as d:
            for sub in ('cublas/bin', 'cudnn/bin', 'cuda_nvrtc/bin', 'cublas/lib'):
                (Path(d) / 'nvidia' / sub).mkdir(parents=True, exist_ok=True)
            fake_os = mock.Mock(name='os', wraps=os, path=os.path)
            fake_os.name = 'nt'                                                           # (only inside gpu.py)
            with mock.patch.object(gpu.sysconfig, 'get_paths', return_value={'purelib': d, 'platlib': d}), \
                    mock.patch.object(gpu, 'os', fake_os):
                got = sorted(str(p.relative_to(d)) for p in gpu._lib_dirs())
        self.assertEqual(got, [os.path.join('nvidia', s, 'bin') for s in ('cublas', 'cuda_nvrtc', 'cudnn')])

    def test_every_file_is_read_and_written_as_utf8(self):
        """Text files and programs' output are read and written as UTF-8 by name, not by the system's default
        (Windows' default is an old code page when a step runs outside run.py's UTF-8 mode)."""
        for f in sorted((ROOT / 'editkaro').glob('*.py')):
            tree = ast.parse(f.read_text(encoding='utf-8'))
            for n in ast.walk(tree):
                if not isinstance(n, ast.Call):
                    continue
                kw = {k.arg: k.value for k in n.keywords}
                name = getattr(n.func, 'attr', '')
                if name in ('run', 'Popen') and isinstance(kw.get('text'), ast.Constant) and kw['text'].value:
                    self.assertIn('encoding', kw, f'{f.name} line {n.lineno}')
                if name == 'write_text' or (name == 'read_text' and not n.args):
                    self.assertIn('encoding', kw, f'{f.name} line {n.lineno}')


if __name__ == '__main__':
    unittest.main()
