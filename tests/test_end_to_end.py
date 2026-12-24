"""One tiny made-up video, start to end: ingest -> takes -> cut -> render -> export -> qa.

The other tests check the pieces one by one; this one runs the real commands on a 16-second video that
ffmpeg draws (a moving test picture and a tone), with a transcript written by hand that holds a
retake ("Ravan ne Sita ko uthaya aur... nahi", then the full line) and a long pause. No speech model,
no internet: about a minute. Skipped when ffmpeg isn't installed.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def W(text, s, e, p=0.95):
    return {'w': text, 's': round(s, 3), 'e': round(e, 3), 'p': p, 'part': 0}


def line(text, start, gap=0.08, dur=0.30, end='.'):
    out, t = [], start
    toks = text.split()
    for i, w in enumerate(toks):
        out.append(W(w + (end if i == len(toks) - 1 else ''), t, t + dur))
        t += dur + gap
    return out


def words_with_retake():
    """L1 intro; L2 take A (stops: "... aur nahi", no sentence end); 1.5 s pause; L3 take B (complete);
    a 2.0 s pause; L4 the next line. Recording 16 s."""
    return (line('Namaste dosto aaj hum Ramayana ki baat karenge', 1.0)
            + line('Ravan ne Sita ko uthaya aur nahi', 4.6, end='')
            + line('Ravan ne Sita ko uthaya aur Lanka le gaya', 8.0)
            + line('Ye kahani sabko pata hai', 13.0))


def run(*args, out_dir, **extra):
    env = dict(os.environ, EDITKARO_OUTPUT=str(out_dir), EDITKARO_ENCODER='x264', EDITKARO_NO_RESOLVE_INSTALL='1', **extra)
    r = subprocess.run([sys.executable, str(ROOT / 'run.py'), *args], cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=900, env=env)
    return r.returncode, r.stdout + r.stderr


def make_video(path, seconds=16, rate=25):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc2=s=640x360:r={rate}:d={seconds}',
                    '-f', 'lavfi', '-i', f'sine=f=220:d={seconds}:sample_rate=48000', '-shortest',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(path)], check=True)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'no ffmpeg')
class EndToEnd(unittest.TestCase):
    def test_tiny_video_start_to_end(self):
        sys.path.insert(0, str(ROOT))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            video = d / 'raw take.mp4'
            make_video(video)
            out = d / 'output'
            code, log = run('ingest', str(video), '--name', 'tiny', '--no-transcribe', out_dir=out)
            self.assertEqual(code, 0, log)
            pdir = out / 'tiny'
            project = json.loads((pdir / 'project.json').read_text(encoding='utf-8'))
            self.assertFalse(project['vfr'], log)
            self.assertEqual(project['fps'], '25/1')
            self.assertTrue((pdir / 'audio16k.wav').exists())

            # the transcript, written by hand (the speech model is not part of this test)
            os.environ['EDITKARO_OUTPUT'] = str(out)
            from editkaro.transcribe import write_transcript
            write_transcript(pdir, words_with_retake(), project)
            (pdir / 'sounds.json').write_text(json.dumps({'v': 1, 'model': True, 'clap': [], 'cough': [],
                                                          'laughter': [], 'noise': [], 'music': []}), encoding='utf-8')

            code, log = run('takes', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            takes = json.loads((pdir / 'takes.json').read_text(encoding='utf-8'))
            retakes = [g for g in takes['groups'] if g['kind'] in ('RETAKE', 'RESTART')]
            self.assertEqual(len(retakes), 1, (pdir / 'takes.txt').read_text(encoding='utf-8'))
            g = retakes[0]
            self.assertEqual(list(g['takes']), ['A', 'B'])
            self.assertIn('nahi', g['takes']['A']['text'])
            self.assertIn('Lanka', g['takes']['B']['text'])
            self.assertIn('keep B', g['hint'])
            self.assertIn(g['id'], (pdir / 'takes.txt').read_text(encoding='utf-8'))

            # Claude's decision, scripted: keep B (and leave any other group as it is)
            decisions = [{'group': g['id'], 'keep': ['B'], 'reason': 'A stops halfway; B is complete', 'sure': True}]
            decisions += [{'group': x['id'], 'keep': 'all', 'reason': 'test', 'sure': True}
                          for x in takes['groups'] if x['id'] != g['id']]
            (pdir / 'cut.json').write_text(json.dumps({'decisions': decisions}), encoding='utf-8')
            code, log = run('cut', 'tiny', '--check', out_dir=out)
            self.assertEqual(code, 0, log)
            code, log = run('cut', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            # take A (4.6-7.2 s) is gone; nothing of it is in the timeline
            for it in tl['tracks']['V1']:
                self.assertFalse(it['src_in'] < 7.0 and it['src_out'] > 4.9, it)
            # the expected length, by the documented rules (pad 0.25 after a word, 0.15 before; lead 0.30,
            # tail 0.60; the 1.66 s pause before L4 shortened): [0.70, 4.21] + [7.85, 11.59] + [12.85, 15.42]
            # = 3.51 + 3.74 + 2.57 = 9.82 s; each edge rounded to the 25 fps frame grid (+-0.02 s)
            self.assertAlmostEqual(tl['duration'], 9.82, delta=0.121)
            review = (pdir / 'review.md').read_text(encoding='utf-8')
            self.assertIn('#1', review)
            self.assertIn('keep tiny', review)
            self.assertEqual(len([m for m in tl['markers'] if m['color'] == 'red']), 3)   # take A + head + tail

            # 0.11.0, Resolve first: no video is saved unless asked; qa checks the joins on the edit's sound, `look`
            # takes its pictures from the recording, and `resolve` puts the edit in the button with the Deliver page
            code, log = run('export', 'tiny', '--originals', out_dir=out)
            self.assertEqual(code, 0, log)
            self.assertIn('python run.py resolve tiny', log)
            code, log = run('qa', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            self.assertIn('no video saved', log)
            self.assertFalse((pdir / 'clean.mp4').exists())
            self.assertTrue((pdir / 'check' / 'edit-sound.wav').exists())
            code, log = run('look', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            self.assertIn('(the edit)', (pdir / 'look' / 'index.txt').read_text(encoding='utf-8'))
            self.assertTrue((pdir / 'look' / 'sheet-01.jpg').exists())
            plan = json.loads((pdir / 'resolve' / 'edit.json').read_text(encoding='utf-8'))
            self.assertEqual(plan['project'], project.get('title') or 'tiny')   # the video's title
            self.assertEqual(plan['deliver']['dir'], str((pdir / 'final').resolve()))
            self.assertEqual(plan['timelines']['work'], 'v1 my edit')
            code, log = run('resolve', 'tiny', '--no-launch', out_dir=out)
            if code == 0:                                   # (Resolve installed here)
                self.assertIn('Workspace > Scripts > EditKaro', log)
                p2 = json.loads((pdir / 'project.json').read_text(encoding='utf-8'))
                self.assertTrue(p2['resolve']['opened'])
            else:
                self.assertIn('not installed', log)

            code, log = run('render', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            dur = float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                        'stream=duration', '-of', 'csv=p=0', str(pdir / 'clean.mp4')],
                                       capture_output=True, text=True).stdout)
            self.assertAlmostEqual(dur, tl['duration'], delta=1 / 25 + 1e-3)

            code, log = run('export', 'tiny', '--originals', out_dir=out)
            self.assertEqual(code, 0, log)
            for f in ('timeline.otio', 'timeline.xml', 'removed.otio'):
                self.assertTrue((pdir / 'resolve' / f).exists(), log)

            code, log = run('qa', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            self.assertIn('0 to fix', log)

            # Phase 4: polish with a made-up sound, music track and logo
            self.polish_stage(d, out, pdir)
            # 0.7.0: a cold open (L4 first): the preview starts with it, the Resolve files too; qa passes
            self.cold_open_stage(d, out, pdir)

            # keep #N brings take A back; the numbers stay the same
            rem = json.loads((pdir / 'removals.json').read_text(encoding='utf-8'))
            num = next(r['num'] for r in rem if r['group'] == g['id'])
            code, log = run('keep', 'tiny', str(num), out_dir=out)
            self.assertEqual(code, 0, log)
            code, log = run('cut', 'tiny', out_dir=out)
            self.assertEqual(code, 0, log)
            tl2 = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            self.assertGreater(tl2['duration'], tl['duration'] + 2.0)
            rem2 = json.loads((pdir / 'removals.json').read_text(encoding='utf-8'))
            self.assertEqual([r['num'] for r in rem2], [r['num'] for r in rem])
            self.assertTrue(next(r for r in rem2 if r['num'] == num)['restored'])

            # Phase 5: in the review studio, take #N out again; Apply builds the video again (540p), qa passes; Undo
            self.studio_stage(pdir, num, tl['duration'], tl2['duration'], d)

    def cold_open_stage(self, d, out, pdir):
        env = {'EDITKARO_SETTINGS': str(d / 'settings-test.json')}
        words = json.loads((pdir / 'transcript' / 'words.json').read_text(encoding='utf-8'))
        l4 = [w for w in words if w['s'] >= 13.0]
        cut = json.loads((pdir / 'cut.json').read_text(encoding='utf-8'))
        cut['opening'] = {'kind': 'cold_open', 'from': 'L4', 'to': 'L4', 'range': [l4[0]['s'], l4[-1]['e']]}
        (pdir / 'cut.json').write_text(json.dumps(cut), encoding='utf-8')
        for args in (('cut',), ('polish', '--build'), ('storyboard',), ('storyboard', '--approve'), ('render',),
                     ('export', '--originals'), ('qa',)):
            code, log = run(args[0], 'tiny', *args[1:], out_dir=out, **env)
            self.assertEqual(code, 0, f'{args}: {log}')
        self.assertIn('0 to fix', log)
        self.assertIn('with the cold open', log)
        tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
        co = tl['cold_open']
        self.assertAlmostEqual(co['t1'] - co['t0'], (l4[-1]['e'] - l4[0]['s']) + 0.33, delta=0.1)

        def length(f):
            return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                         str(f)], capture_output=True, text=True).stdout)
        from editkaro.timeline import front_frames
        self.assertTrue(co.get('break'))                                   # 1.1.1: the TV break after the hook
        self.assertEqual(co['look'], {'style': 'none'})                    # EK-019: a short video's opening stays plain
        self.assertAlmostEqual(length(pdir / 'preview.mp4'), tl['duration'] + front_frames(tl) / 25, delta=0.1)
        self.assertAlmostEqual(length(pdir / 'clean.mp4'), tl['duration'], delta=0.05)    # the plain cut stays plain
        sb = (pdir / 'storyboard' / 'storyboard.txt').read_text(encoding='utf-8')
        self.assertIn('Cold open: L4-L4', sb)

        # several hook lines (2026-12-22), a later one first: one after another in the real video and the Resolve files
        kept = [w for w in words if any(v['src_in'] - 0.01 <= w['s'] and w['e'] <= v['src_out'] + 0.01
                                       for v in tl['tracks']['V1'])]
        one = [w for w in kept if w['e'] <= kept[0]['s'] + 3.0]
        cut['opening'].update(parts=[{'from': 'L4', 'to': 'L4', 'range': cut['opening']['range']},
                                     {'from': 'L1', 'to': 'L1', 'range': [one[0]['s'], one[-1]['e']]}])
        (pdir / 'cut.json').write_text(json.dumps(cut), encoding='utf-8')
        cfg = json.loads((d / 'settings-test.json').read_text(encoding='utf-8'))      # EK-019: "long" from 5 s here: the
        (d / 'settings-test.json').write_text(json.dumps({**cfg, 'teaser_min_s': 5}), encoding='utf-8')   # teaser look
        for args in (('cut',), ('polish', '--build'), ('storyboard',), ('storyboard', '--approve'), ('render',),
                     ('export', '--originals'), ('qa',)):
            code, log = run(args[0], 'tiny', *args[1:], out_dir=out, **env)
            self.assertEqual(code, 0, f'{args}: {log}')
        self.assertIn('0 to fix', log)
        (d / 'settings-test.json').write_text(json.dumps(cfg), encoding='utf-8')
        self.assertEqual(json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))['cold_open']['look']['style'], 'bw')
        self.assertTrue(list((pdir / 'resolve' / 'teaser').glob('bw-*')))
        tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
        self.assertEqual([p['lines'][0] for p in tl['cold_open']['parts']], ['L4', 'L1'])
        self.assertAlmostEqual(length(pdir / 'preview.mp4'), tl['duration'] + front_frames(tl) / 25, delta=0.12)
        self.assertIn('line 2 of 2: L1-L1', (pdir / 'storyboard' / 'storyboard.txt').read_text(encoding='utf-8'))

    def studio_stage(self, pdir, num, short, long, d):
        import time
        from starlette.testclient import TestClient
        from editkaro import studio_server
        keep_env = dict(os.environ)
        os.environ.update({'EDITKARO_ENCODER': 'x264', 'EDITKARO_NO_RESOLVE_INSTALL': '1',
                           'EDITKARO_SETTINGS': str(d / 'settings-test.json')})
        try:
            st = studio_server.Studio(pdir, 8765, key='k')
            c = TestClient(studio_server.make_app(st), base_url='http://127.0.0.1:8765')
            c.get('/?k=k')
            h = {'x-editkaro': 'k', 'origin': 'http://127.0.0.1:8765'}

            def wait():
                for _ in range(600):
                    j = c.get('/api/job').json()
                    if not j['running']:
                        return j
                    time.sleep(0.2)
            got = c.get('/api/decisions').json()
            r = next(x for x in got['decisions'] if x['id'] == f'R{num}')
            self.assertEqual((r['state'], r['actions']), ('restored', ['remove']))
            res = c.post('/api/apply', headers=h, json={'base': got['base'], 'changes': [
                {'id': 'c1', 'kind': 'removal', 'target': f'#{num}', 'target_id': f'R{num}', 'action': 'remove'}]})
            self.assertEqual(res.status_code, 200, res.text)
            j = wait()
            self.assertEqual(j['done'], 'ok', j)
            self.assertTrue(j['log'][-1]['ok'] and j['log'][-1]['step'] == 'qa', j['log'][-1])
            tl3 = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            self.assertAlmostEqual(tl3['duration'], short, delta=1 / 25 + 1e-3)      # the piece is out again
            self.assertEqual(len((pdir / 'studio' / 'corrections.jsonl').read_text(encoding='utf-8').splitlines()), 1)
            self.assertEqual(c.post('/api/undo', headers=h, json={}).status_code, 200)
            self.assertEqual(wait()['done'], 'ok')
            tl4 = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            self.assertAlmostEqual(tl4['duration'], long, delta=1 / 25 + 1e-3)       # undo: back again
        finally:
            os.environ.clear()
            os.environ.update(keep_env)



    def polish_stage(self, d, out, pdir):
        """The preview gets the music under the voice, the sound at its cue, the logo in its corner, the text and a
        punch-in; export writes every track and the one-click plan; qa passes (music dips 6 dB under the voice)."""
        import numpy as np
        from PIL import Image
        kit = d / 'kit'
        for sub in ('sounds/funny', 'music/chill', 'brand'):
            (kit / sub).mkdir(parents=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=1000:d=0.6:sample_rate=48000', '-af',
                        'volume=0.5', str(kit / 'sounds' / 'funny' / 'boing.wav')], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=600:d=40:sample_rate=48000',
                        str(kit / 'music' / 'chill' / 'calm.wav')], check=True)
        logo = Image.new('RGB', (120, 60), (255, 255, 255))
        logo.paste((255, 0, 255), (20, 10, 100, 50))
        logo.save(kit / 'brand' / 'logo.png')
        cfg = d / 'settings-test.json'
        cfg.write_text(json.dumps({'sounds_folder': str(kit / 'sounds'), 'music_folder': str(kit / 'music'),
                                   'brand_folder': str(kit / 'brand')}))
        env = {'EDITKARO_SETTINGS': str(cfg)}
        code, log = run('polish', 'tiny', out_dir=out, **env)
        self.assertEqual(code, 0, log)
        self.assertIn('funny(1)', (pdir / 'polish' / 'polish-input.txt').read_text(encoding='utf-8'))
        given = (pdir / 'polish' / 'polish-input.txt').read_text(encoding='utf-8')
        self.assertIn('SOUNDS: about 3 a minute at most', given)                # 2.0.0: the budget, "drop", "asked"
        self.assertIn('ON-SCREEN TEXT: Hinglish in Roman letters (not asked yet', given)
        lines = sorted({ln.split()[0] for ln in (pdir / 'polish' / 'polish-input.txt').read_text(encoding='utf-8').splitlines()
                        if ln[:1] == 'L' and ln[1:2].isdigit()}, key=lambda x: int(x[1:]))
        from editkaro import graphics
        drawn = graphics.ready()[0]                     # 2.0.0: with the engine installed, two graphics drawn for real
        plan = {
            'sections': [{'from': lines[0], 'to': lines[-1], 'name': 'all', 'music': 'chill'}],
            'zooms': [{'anchor': {'line': 'L3', 'say': 'Lanka'}, 'why': 'emphasis'}],
            'sfx': [{'id': 'S01', 'anchor': {'line': 'L4', 'say': 'kahani'}, 'mood': 'funny', 'why': 'joke',
                     'drop': True}],
            'text': [{'id': 'T01', 'anchor': {'line': 'L3', 'say': 'Ravan'}, 'text': 'Ravan (Ramayana)', 'kind': 'character_name'}],
            'effects': [{'id': 'E01', 'kind': 'hearts', 'anchor': {'line': 'L3', 'say': 'Lanka'}, 'where': [0.5, 0.6],
                         'dur': 1.0, 'why': 'a heart with his hands'}],
            'brand': {'logo': True, 'outro': True}}
        if drawn:
            plan['graphics'] = [{'id': 'G01', 'kind': 'rank', 'anchor': {'line': 'L3', 'say': 'Ravan'},
                                 'words': {'number': '#1', 'name': 'Ravan'}},
                                {'id': 'G02', 'kind': 'emoji', 'anchor': {'line': 'L4', 'say': 'kahani'},
                                 'words': {'emoji': '\U0001F602'}}]
        (pdir / 'polish.json').write_text(json.dumps(plan), encoding='utf-8')
        for args in (('--check',), ('--build',)):
            code, log = run('polish', 'tiny', *args, out_dir=out, **env)
            self.assertEqual(code, 0, log)
        tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
        # 2.1.0 (vision 009): built again with nothing changed, the effect's pictures are kept, not drawn again
        self.assertEqual([x['id'] for x in tl['tracks']['V5']], ['E01'])
        first = Path(tl['media']['fx-E01']['frames_pattern'] % 1)
        made = first.stat().st_mtime_ns
        code, log = run('polish', 'tiny', '--build', out_dir=out, **env)
        self.assertEqual(code, 0, log)
        self.assertRegex(log, r'effect E01: hearts at .*\(kept from the last build\)')
        self.assertEqual(first.stat().st_mtime_ns, made)
        tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
        self.assertEqual([len(tl['tracks'][k]) for k in ('V3', 'V4', 'A2', 'A3')], [1, 1, 1, 2 if drawn else 1])
        if drawn:                                       # the rank badge lifted above the pop-up; its whoosh on A3
            self.assertEqual([x['id'] for x in tl['tracks']['V6']], ['G01', 'G02'])
            self.assertIn('G01-s1', [x['id'] for x in tl['tracks']['A3']])
            page = (pdir / 'polish' / 'graphics' / 'G01' / 'page' / 'index.html').read_text(encoding='utf-8')
            self.assertIn('"y": 0.21', page)
        self.assertTrue(any(z['kind'] == 'punch' for z in tl['zooms']))
        # 2.0.0, "drop then hit": the music stops for 0.3 s just before S01's hit, in the bed Resolve gets
        import soundfile as sf
        s01 = next(x for x in tl['tracks']['A3'] if x['id'] == 'S01')
        self.assertEqual((s01['drop'], s01['label']), (0.3, 'S01 funny, drop'))
        bed, sr = sf.read(str(pdir / 'polish' / 'music' / 'bed.wav'), always_2d=True)
        bed = bed.mean(axis=1)
        hit = s01['rec_f'] / 25
        rms = lambda a, b: float(np.sqrt(np.mean(bed[int(a * sr):int(b * sr)] ** 2)))
        self.assertLess(rms(hit - 0.24, hit - 0.03), 1e-3)
        self.assertGreater(rms(hit - 1.2, hit - 0.5), 1e-3)
        self.assertAlmostEqual(len(bed) / sr, tl['duration'], delta=0.05)          # the bed lasts the whole video
        self.assertTrue(any(r.startswith('drop then hit S01: the music stops') for r in tl['polish']['report']))
        # 0.7.0: a full edit renders only after its storyboard is approved
        code, log = run('render', 'tiny', out_dir=out, **env)
        self.assertNotEqual(code, 0, log)
        self.assertIn('storyboard', log)
        for args in ((), ('--approve',)):
            code, log = run('storyboard', 'tiny', *args, out_dir=out, **env)
            self.assertEqual(code, 0, log)
        page = (pdir / 'storyboard' / 'storyboard.html').read_text(encoding='utf-8')
        self.assertIn('Ravan (Ramayana)', page)
        self.assertTrue(list((pdir / 'storyboard' / 'stills').glob('B*.jpg')))
        code, log = run('render', 'tiny', out_dir=out, **env)
        self.assertEqual(code, 0, log)
        code, log = run('export', 'tiny', '--originals', out_dir=out, **env)
        self.assertEqual(code, 0, log)
        plan = json.loads((pdir / 'resolve' / 'edit.json').read_text(encoding='utf-8'))
        self.assertEqual(plan['video_tracks'], 6 if drawn else 4)
        if drawn:
            self.assertEqual(plan['video_names'][5], 'Graphics')
            self.assertEqual(sum(1 for c in plan['clips'] if c['track_kind'] == 'video' and c['track'] == 6
                                 and c.get('sequence')), 2)
        code, log = run('qa', 'tiny', out_dir=out, **env)
        self.assertEqual(code, 0, log)
        self.assertIn('0 to fix', log)
        self.assertIn('lower while you speak', log)                         # the ducking, measured while building

        def frame(video, t):
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', str(video), '-frames:v', '1',
                                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
            return np.frombuffer(r.stdout, np.uint8).reshape(360, 640, 3).astype(int)
        t = 1.0
        a, b = frame(pdir / 'preview.mp4', t), frame(pdir / 'clean.mp4', t)
        self.assertGreater(np.abs(a[300:, 520:] - b[300:, 520:]).mean(), 8)     # the logo, bottom right
        self.assertLess(np.abs(a[:120, :200] - b[:120, :200]).mean(), 4)        # nothing else changed up there
        sfx = tl['tracks']['A3'][0]
        cue_t = sfx['rec_f'] / 25 + 0.0                                         # the made-up sound peaks at its start
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, cue_t - 0.1):.3f}', '-t', '0.6', '-i', str(pdir / 'preview.mp4'),
                            '-ac', '1', '-ar', '48000', '-af', 'highpass=f=900', '-f', 'f32le', '-'], capture_output=True)
        x = np.frombuffer(r.stdout, np.float32)
        self.assertGreater(np.abs(x).max(), 0.05)                               # the 1 kHz sound is there at its cue


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'no ffmpeg')
class VerticalEndToEnd(unittest.TestCase):
    """0.9.0: a vertical (9:16) video: a landscape picture on V2 becomes a band (the face stays visible), the pop-up
    sits inside the apps' clear area, captions are burned in by default, and qa passes."""

    def test_a_vertical_video(self):
        import numpy as np
        from PIL import Image
        sys.path.insert(0, str(ROOT))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            out = d / 'output'
            video = d / 'tall.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x204060:s=360x640:r=25:d=8',
                            '-f', 'lavfi', '-i', 'sine=f=220:d=8:sample_rate=48000', '-shortest', '-c:v', 'libx264',
                            '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(video)], check=True)
            env = {'EDITKARO_SETTINGS': str(d / 's.json')}
            (d / 's.json').write_text(json.dumps({'sounds_folder': str(d / 'none'), 'music_folder': str(d / 'none'),
                                                  'brand_folder': str(d / 'none'), 'builtin_sounds': False}))
            code, log = run('ingest', str(video), '--name', 'tall', '--no-transcribe', out_dir=out, **env)
            self.assertEqual(code, 0, log)
            pdir = out / 'tall'
            os.environ['EDITKARO_OUTPUT'] = str(out)
            from editkaro.transcribe import write_transcript
            project = json.loads((pdir / 'project.json').read_text(encoding='utf-8'))
            write_transcript(pdir, line('Aaj hum ek nayi film ki baat karenge', 0.5) + line('Ye film bahut acchi hai', 4.0),
                             project)
            (pdir / 'sounds.json').write_text(json.dumps({'v': 1, 'model': True, 'clap': [], 'cough': [], 'laughter': [],
                                                          'noise': [], 'music': []}), encoding='utf-8')
            for args in (('takes',),):
                code, log = run(*args, 'tall', out_dir=out, **env)
                self.assertEqual(code, 0, log)
            takes = json.loads((pdir / 'takes.json').read_text(encoding='utf-8'))
            (pdir / 'cut.json').write_text(json.dumps({'decisions': [{'group': g['id'], 'keep': 'all', 'sure': True}
                                                                     for g in takes['groups']]}), encoding='utf-8')
            code, log = run('cut', 'tall', out_dir=out, **env)
            self.assertEqual(code, 0, log)
            # a landscape picture on V2 (as B-roll would place it), full screen
            pic = d / 'poster.png'
            Image.new('RGB', (640, 360), (230, 40, 40)).save(pic)
            tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            self.assertEqual((tl['width'], tl['height']), (360, 640))
            tl['media']['a1'] = {'path': str(pic), 'kind': 'still', 'asset': 'x', 'fps': None, 'duration': None, 'edit_copy': None}
            tl['tracks']['V2'] = [{'media': 'a1', 'src_in': 0.0, 'src_out': 2.0, 'rec_in': 4.0, 'rec_f': 100, 'len_f': 50,
                                   'plan': 'P1', 'layout': 'full', 'still': True, 'label': 'P1 a poster'}]
            (pdir / 'timeline.json').write_text(json.dumps(tl), encoding='utf-8')
            (pdir / 'credits.md').write_text('- P1 at 0:04.0-0:06.0: a poster. your own file.\n', encoding='utf-8')
            # 1.1.0: a film's title shows only while that film is on screen: the poster is the film's
            (pdir / 'plan.json').write_text(json.dumps({'version': 1, 'items': [
                {'id': 'P1', 'type': 'broll', 'subject': {'type': 'reviewed_film', 'title': 'Nayi Film', 'year': 2026}}]}),
                encoding='utf-8')
            (pdir / 'polish.json').write_text(json.dumps({'text': [{'id': 'T01', 'anchor': {'line': 'L1', 'say': 'nayi film'},
                                                                    'text': 'Nayi Film (2026)', 'kind': 'film_title'}],
                                                           'brand': {'logo': False, 'outro': False}}), encoding='utf-8')
            for args in (('polish', '--build'), ('storyboard',), ('storyboard', '--approve'), ('render',),
                         ('export', '--originals'), ('qa',)):
                code, log = run(args[0], 'tall', *args[1:], out_dir=out, **env)
                self.assertEqual(code, 0, f'{args}: {log}')
            self.assertIn('0 to fix', log)
            tl = json.loads((pdir / 'timeline.json').read_text(encoding='utf-8'))
            v2 = tl['tracks']['V2'][0]
            self.assertTrue(v2['box']['band'])                               # a band, not the whole frame
            top = v2['box']['cy'] - v2['box']['h'] / 2
            self.assertAlmostEqual(v2['box']['h'], 360 * 360 / 640 / 640, delta=0.01)
            box = np.array(Image.open(tl['media'][tl['tracks']['V3'][0]['media']]['path']))[:, :, 3]
            ys, xs = np.nonzero(box)
            self.assertGreaterEqual(xs.min(), 360 * 90 / 1080 - 1)          # the pop-up inside the clear area
            self.assertLessEqual(xs.max(), 360 * 930 / 1080 + 1)
            self.assertGreaterEqual(ys.min(), 640 * 200 / 1920 - 1)
            self.assertLessEqual(ys.max(), 640 * 1560 / 1920)

            def frame(t):
                r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', str(pdir / 'preview.mp4'), '-frames:v', '1',
                                    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
                return np.frombuffer(r.stdout, np.uint8).reshape(640, 360, 3).astype(int)
            f = frame(4.8)
            band_y = int((top + v2['box']['h'] / 2) * 640)
            self.assertGreater(f[band_y, 180, 0], 150)                       # the red picture in its band ...
            outside = int(top * 640) - 20 if top > 0.3 else int((top + v2['box']['h']) * 640) + 20
            self.assertLess(f[outside, 10, 0], 120)                           # ... the video around it
            self.assertTrue((pdir / 'preview.srt').exists() and (pdir / 'resolve' / 'captions.srt').exists())
            f = frame(1.5)                                                   # captions burned in (vertical: by default)
            self.assertGreater(f[300:560, :, :].max(), 230)


@unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
class StyleCardEndToEnd(unittest.TestCase):
    """Phase 2 from a drawn "channel video" to the card: cuts, frames, sounds, Claude's packet, scripted labels,
    --card. The picture and sound models are replaced by stand-ins, so it runs offline in seconds."""

    def test_two_videos_to_a_card(self):
        import numpy as np
        from unittest import mock
        sys.path.insert(0, str(ROOT))
        from editkaro import style, stylecard, vision
        with tempfile.TemporaryDirectory() as d:
            nd = Path(d) / 'movie-review'
            src = {'niche': 'movie-review', 'channels': []}
            for n, ch in enumerate(('a', 'b')):
                vid = f'v{n}'
                wd = nd / 'work' / vid
                wd.mkdir(parents=True)
                # 4 shots: "host" (grey), a still picture zooming slowly, "footage" (moving test picture), host again
                subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=gray:s=320x180:d=3:r=25',
                                '-f', 'lavfi', '-i', 'mandelbrot=s=1280x720:r=25', '-f', 'lavfi', '-i',
                                'testsrc=s=320x180:d=2:r=25', '-f', 'lavfi', '-i', 'color=c=gray:s=320x180:d=3:r=25',
                                '-f', 'lavfi', '-i', 'sine=f=200:d=10',
                                '-filter_complex', "[1]trim=end_frame=1,zoompan=z='1+0.002*on':d=50:s=320x180:fps=25[z];"
                                '[0][z][2][3]concat=n=4:v=1:a=0,format=yuv420p[v]', '-map', '[v]', '-map', '4:a',
                                '-c:a', 'aac', '-shortest', str(wd / 'video_480p.mp4')], check=True)
                subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wd / 'video_480p.mp4'), '-ac', '1', '-ar', '16000',
                                str(wd / 'audio16k.wav')], check=True)
                (wd / 'words.json').write_text(json.dumps({'words': [
                    {'w': 'Pushpa', 's': 2.5, 'e': 2.9}, {'w': 'dekho', 's': 6.0, 'e': 6.4}]}))
                src['channels'].append({'slug': ch, 'name': ch.upper(), 'url': 'u',
                                        'videos': [{'id': vid, 'title': f'video {n}', 'duration': 10.0}]})
            nd.mkdir(exist_ok=True)
            (nd / 'sources.json').write_text(json.dumps(src))
            host = np.ones(128, np.float32) / np.sqrt(128)
            times = np.arange(0, 10, 0.48).astype(np.float32)
            scores = {k: np.zeros(len(times), np.float32) for k in style.SOUND_KINDS}
            scores['whoosh'][int(np.argmin(np.abs(times - 2.6)))] = 0.6          # it sounds like a whoosh
            def faces(img, min_h=0.04):                                      # the grey shots hold "the host"
                return [(0.5, 0.4, 0.3, None)] if float(img.std()) < 2 else []
            def split(wd, quiet=False):                                      # the voice / the rest: a burst at 3.0 s
                import soundfile as sf
                sr = 16000
                rest = (0.0005 * np.random.default_rng(1).normal(size=sr * 10)).astype(np.float32)
                rest[int(3.0 * sr):int(3.4 * sr)] += 0.1
                sf.write(str(wd / 'rest16k.wav'), rest, sr)
                sf.write(str(wd / 'voice16k.wav'), np.zeros(sr * 10, np.float32), sr)
                return wd / 'voice16k.wav', wd / 'rest16k.wav'
            with mock.patch.object(vision, 'faces', side_effect=faces), \
                    mock.patch.object(style, 'split_voice', side_effect=split), \
                    mock.patch.object(vision, 'fingerprint', return_value=host), \
                    mock.patch.object(vision, 'image_prints', return_value=None), \
                    mock.patch.object(vision, 'read_text', return_value=(0.0, '', [])), \
                    mock.patch('editkaro.sound.class_scores', return_value=(times, scores)):
                for _, v in style.all_videos(src):
                    wd = nd / 'work' / v['id']
                    doc = style.measure(wd, v['id'], 'x')
                    style.inputs(wd, v['title'])
                    kinds = [s['kind_auto'] for s in doc['shots']]
                    self.assertEqual(len(kinds), 4)
                    self.assertEqual((kinds[0], kinds[3]), ('talking_head', 'talking_head'))
                    self.assertEqual(doc['shots'][1]['picture'], 'still')
                    self.assertEqual(doc['shots'][2]['picture'], 'moving')
                    self.assertEqual(doc['shots'][1]['sfx_at_start']['kind'], 'whoosh')
                    (wd / 'labels.json').write_text(json.dumps({'video': v['id'], 'shots': [
                        {'i': 1, 'kind': 'poster', 'trigger': {'text': 'Pushpa'}},
                        {'i': 2, 'kind': 'movie_clip', 'trigger': None}],
                        'intro_ends_at': 1.0, 'hook_first': False, 'habits': ['a poster first']}))
                    self.assertTrue((wd / 'sheets' / 'sheet-01.jpg').exists())
            card = stylecard.make(nd)
            t = card['targets']
            self.assertAlmostEqual(t['face_share']['target'], 0.6, delta=0.02)
            self.assertAlmostEqual(t['broll_share']['poster']['target'], 0.2, delta=0.02)   # 2 s of 10
            self.assertAlmostEqual(t['named_thing']['lag_s']['target'], 0.5, delta=0.1)   # "Pushpa" 2.5 s, poster 3.0 s
            self.assertEqual(t['sfx']['on_broll_entry']['target'], 1.0)
            self.assertFalse(list((nd / 'work').glob('*/video_480p.mp4')))                  # the videos are gone
            self.assertIn('Style card: movie-review', (nd / 'style.md').read_text())


if __name__ == '__main__':
    unittest.main()
