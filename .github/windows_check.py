"""Helpers for the Windows check on GitHub (.github/workflows/windows-check.yml). Not part of EditKaro itself.

    .venv/Scripts/python.exe .github/windows_check.py speech   a short spoken video (Windows' own voice) in a folder
                                                                with Hindi letters and spaces: ingest, transcribe, takes
    .venv/Scripts/python.exe .github/windows_check.py facts    what Windows gives for drawing Hindi text, ffmpeg's parts,
                                                                and a Hindi pop-up drawn by EditKaro (as a PNG in the log)
    .venv/Scripts/python.exe .github/windows_check.py copies   which frame a kept-parts edit copy lands on, and how
                                                                ffmpeg 9 reads its brightness
    .venv/Scripts/python.exe .github/windows_check.py sample   EK-026: the sample project, its mistakes found, cut by the known
                                                                answers and compared with them (when it is in this copy)
    python .github/windows_check.py notes [png]                 every log as notes on the run (readable without signing
                                                                in); GitHub cuts a note at 4,096 letters: sent in parts
"""
import base64
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINE = 'Today I will talk about a film. Today I will talk about. No, wait. Today I will talk about a great film. ' \
       'It is a very good film, and you should watch it.'


def run(*args, **kw):
    print('$', ' '.join(str(a) for a in args), flush=True)
    r = subprocess.run([str(a) for a in args], cwd=ROOT, **kw)
    if r.returncode:
        sys.exit(f'failed ({r.returncode}): {args[:3]}')
    return r


def ffmpeg_on_path():
    sys.path.insert(0, str(ROOT))
    import run as editkaro_run                    # EditKaro's run.py: finds ffmpeg right after winget installed it
    editkaro_run.find_ffmpeg()
    exe = shutil.which('ffmpeg')
    print('ffmpeg:', exe, flush=True)
    if not exe:
        sys.exit('ffmpeg not found the way run.py finds it')
    return exe


def speech():
    ff = ffmpeg_on_path()
    folder = Path.home() / 'वीडियो टेस्ट' / 'raw files'
    folder.mkdir(parents=True, exist_ok=True)
    wav = folder / 'voice.wav'
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.Rate = -1; $s.SetOutputToWaveFile('{wav}'); $s.Speak('{LINE}'); $s.Dispose()")
    r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True)
    if r.returncode or not wav.exists() or wav.stat().st_size < 10000:
        print('::warning::Windows speech voice not available here:', (r.stderr or r.stdout)[-500:])
        sys.exit('no speech voice on this machine')
    video = folder / 'मेरा video 1.mp4'
    run(ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x334455:s=1280x720:r=30', '-i', wav,
        '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', video)
    py = sys.executable
    run(py, 'run.py', 'ingest', video, '--name', 'windows-check', '--no-transcribe', '--force')
    run(py, 'run.py', 'transcribe', 'windows-check', '--lang', 'en', '--model', 'base')
    words = json.loads((ROOT / 'output' / 'windows-check' / 'transcript' / 'words.json').read_text(encoding='utf-8'))
    flat = words.get('words', words) if isinstance(words, dict) else words
    print('words heard:', len(flat), flush=True)
    run(py, 'run.py', 'takes', 'windows-check')
    takes = ROOT / 'output' / 'windows-check' / 'takes.txt'
    print(takes.read_text(encoding='utf-8')[:3000], flush=True)
    if len(flat) < 10:
        sys.exit('too few words heard')
    print('SPEECH OK', flush=True)


def sample():
    """EK-026: the sample from its recording to the finished cut, without Claude: the retake finder must find its mistakes, and
    a cut made from the known answers must come out right (`sample --check`), with its pictures laid on it."""
    if not (ROOT / 'sample' / 'raw.mp4').exists():
        print('the sample is not in this copy of EditKaro: nothing to check', flush=True)
        return
    ffmpeg_on_path()
    py, pdir = sys.executable, ROOT / 'output' / 'sample'
    run(py, 'run.py', 'sample', '--again', '--device', 'cpu')
    subprocess.run([py, 'run.py', 'sample', '--check'], cwd=ROOT)              # (what `takes` found: read it in the log)
    groups = json.loads((pdir / 'takes.json').read_text(encoding='utf-8'))['groups']
    right = json.loads((ROOT / 'sample' / 'expected.json').read_text(encoding='utf-8'))
    (pdir / 'cut.json').write_text(json.dumps({
        'decisions': [{'group': g['id'], 'keep': 'all', 'reason': 'cut by the known answers below', 'sure': True} for g in groups],
        'extra_removals': [{'range': [x['from'] - 0.05, x['to'] + 0.05], 'reason': x['why'], 'sure': True} for x in right['goes']]},
        ensure_ascii=False), encoding='utf-8')
    run(py, 'run.py', 'cut', 'sample')
    run(py, 'run.py', 'sample', '--check')
    run(py, 'run.py', 'sample', '--pictures')
    print('SAMPLE OK', flush=True)


def facts():
    from PIL import Image, features, __version__ as pil
    print('Pillow', pil, '| raqm:', features.check('raqm'), '| fribidi:', features.check('fribidi'),
          '| harfbuzz:', features.version('raqm'), flush=True)
    ff = ffmpeg_on_path()
    conf = subprocess.run([ff, '-hide_banner', '-buildconf'], capture_output=True, text=True).stdout
    print('ffmpeg parts:', ' '.join(p for p in ('libass', 'libfreetype', 'libfribidi', 'libharfbuzz', 'libx264',
                                                 'fontconfig') if p in conf), flush=True)
    filters = subprocess.run([ff, '-hide_banner', '-filters'], capture_output=True, text=True).stdout
    print('drawtext:', ' drawtext ' in filters, '| subtitles:', ' subtitles ' in filters, flush=True)
    sys.path.insert(0, str(ROOT))
    from editkaro import polish
    tmp = ROOT / 'output' / 'windows-check-popup.png'
    tmp.parent.mkdir(exist_ok=True)
    box = polish.text_png(tmp, 'किताब और फ़िल्म: रामायण', 960, 540, kind='film_title')
    img = Image.open(tmp)
    x, y, w, h = (int(v) for v in box)
    img = img.crop((max(0, x - 4), max(0, y - 4), min(img.width, x + w + 4), min(img.height, y + h + 4)))
    buf = io.BytesIO()
    img.save(buf, 'PNG', optimize=True)
    print('PNG_BASE64:' + base64.b64encode(buf.getvalue()).decode(), flush=True)


def copies():
    """The kept-parts edit copy test (tests/test_editkaro.py, Media), with every nearby frame measured."""
    import tempfile
    import numpy as np
    ffmpeg_on_path()
    sys.path.insert(0, str(ROOT))
    from editkaro import export
    from tests.test_editkaro import tiny_timeline
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        src = d / 'raw.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=320x240:r=25:d=40', '-f', 'lavfi',
                        '-i', 'sine=f=300:d=40:sample_rate=48000', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', str(src)], check=True)
        t = tiny_timeline(src)
        t['width'], t['height'] = 320, 240
        t['media']['m1'].update(duration=40.0, width=320, height=240)
        t['tracks']['V1'] = [{'media': 'm1', 'src_in': 2.0, 'src_out': 5.0, 'rec_in': 0.0, 'rec_f': 0, 'len_f': 75},
                             {'media': 'm1', 'src_in': 25.0, 'src_out': 30.0, 'rec_in': 3.0, 'rec_f': 75, 'len_f': 125}]
        (d / 'resolve').mkdir()
        export.make_copies(d, t, 'dnxhr_lb', True)
        m = t['media']['m1']
        copy = m['edit_copy']
        print('map', m['edit_copy_map'], flush=True)

        def frame(path, sec, seek=True):
            cmd = (['ffmpeg', '-v', 'error', '-ss', f'{sec:.3f}', '-i', str(path), '-frames:v', '1'] if seek else
                   ['ffmpeg', '-v', 'error', '-i', str(path), '-vf', f"select='eq(n,{int(round(sec * 25))})'",
                    '-fps_mode', 'passthrough', '-frames:v', '1'])
            r = subprocess.run(cmd + ['-vf' if seek else '-an', 'format=gray' if seek else '-sn', '-f', 'rawvideo',
                                      '-pix_fmt', 'gray', '-'], capture_output=True)
            return np.frombuffer(r.stdout, np.uint8).astype(float)

        def diff(a, b):
            return float(np.abs(a - b).mean()) if a.size and a.size == b.size else float('nan')
        ref = frame(src, 26.0)
        print('source: -ss 26.0 vs decoded frame 650:', round(diff(ref, frame(src, 26.0, seek=False)), 2))
        for k in range(-5, 6):
            at = 10.0 + k / 25
            print(f'copy -ss {at:.2f} ({k:+d} frames): {diff(ref, frame(copy, at)):.2f} | decoded frame '
                  f'{int(round(at * 25))}: {diff(ref, frame(copy, at, seek=False)):.2f}', flush=True)
        r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                            'stream=start_time,nb_frames,r_frame_rate,time_base,pix_fmt,color_range,color_space:'
                            'format=start_time', '-of', 'compact', copy], capture_output=True, text=True)
        print('copy:', r.stdout.strip(), flush=True)

        # how each way of reading a grey frame treats the copy (tagged "tv" range, bt709) and the untagged source: the
        # test's old way (format=gray), the final check's way (-pix_fmt gray), the Y plane as stored, extractplanes
        ways = {'format=gray': ['-vf', 'format=gray', '-f', 'rawvideo', '-pix_fmt', 'gray'],
                'pix_fmt gray': ['-f', 'rawvideo', '-pix_fmt', 'gray'],
                'as stored': ['-f', 'rawvideo'],
                'extractplanes': ['-vf', 'extractplanes=y', '-f', 'rawvideo', '-pix_fmt', 'gray']}
        for name, args in ways.items():
            got = {}
            for who, path, sec in (('source', src, 26.0), ('copy', copy, 10.0)):
                r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{sec:.3f}', '-i', str(path), '-frames:v', '1',
                                    *args, '-'], capture_output=True)
                got[who] = np.frombuffer(r.stdout, np.uint8)[:320 * 240].astype(float)
            a, b = got['source'], got['copy']
            print(f'{name:<14} source mean {a.mean():6.2f} min {a.min():3.0f} max {a.max():3.0f} | copy mean '
                  f'{b.mean():6.2f} min {b.min():3.0f} max {b.max():3.0f} | diff {diff(a, b):5.2f}', flush=True)

        # DNxHR vs ProRes at 1080p (on Linux, ffmpeg 7.1.5: rgb diff 9.07 / 0.93, contrast 118.0 / 124.8 vs 125.2)
        def rgb(path, sec):
            r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{sec:.3f}', '-i', str(path), '-frames:v', '1',
                                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
            return np.frombuffer(r.stdout, np.uint8).astype(float)
        s1080 = d / 'src-1080.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=1920x1080:r=25:d=2', '-c:v',
                        'libx264', '-crf', '10', '-pix_fmt', 'yuv420p', str(s1080)], check=True)
        want = rgb(s1080, 1.0)
        for codec in ('dnxhr_sq', 'prores_lt'):
            out = d / f'{codec}-1080.mov'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(s1080), '-map', '0:v:0', '-vf', 'fps=25/1',
                            *export.CODECS[codec][0], '-threads', str(export.COPY_THREADS), '-fps_mode', 'cfr', str(out)],
                           check=True)
            got = rgb(out, 1.0)
            print(f'1920x1080 {codec:<9} rgb diff {diff(want, got):6.2f} contrast '
                  f'{got.std() if got.size else float("nan"):5.1f} vs {want.std():5.1f}', flush=True)


def esc(s, prop=False):
    s = s.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
    return s.replace(':', '%3A').replace(',', '%2C') if prop else s


def note(kind, title, text):
    print(f'::{kind} title={esc(title, True)}::{esc(text)}', flush=True)


PART = 3900                     # GitHub keeps 4,096 letters of a note


def notes(png=False):
    steps = {k: os.environ.get(f'OUT_{k.upper()}', '?') for k in ('install', 'tests', 'speech', 'sample', 'facts', 'copies')}
    if png:
        for name in ('facts', 'copies'):
            log = ROOT / f'{name}.log'
            text = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
            for i, p in enumerate(ln for ln in text.splitlines() if ln.startswith('PNG_BASE64:')):
                data = p.split(':', 1)[1]
                for j in range(0, len(data), PART):
                    note('notice', f'png {name} {i + 1} part {j // PART + 1:02d}', data[j:j + PART])
        return
    note('notice', 'outcomes', ' '.join(f'{k}={v}' for k, v in steps.items()))
    for name, outcome in steps.items():
        log = ROOT / f'{name}.log'
        if not log.exists():
            continue
        text = log.read_text(encoding='utf-8', errors='replace')
        if name == 'tests':
            tail = [ln for ln in text.splitlines() if ln.startswith(('Ran ', 'OK', 'FAILED'))]
            note('notice', 'tests summary', '\n'.join(tail) or text[-1500:])
            blocks = text.split('=' * 70)[1:]
            for i, b in enumerate(blocks[:9]):
                b = b.strip()
                note('error', f'test problem {i + 1}', b if len(b) <= PART else b[:500] + '\n...\n' + b[-(PART - 510):])
            if len(blocks) > 9:
                note('error', 'more test problems', f'{len(blocks) - 9} more, not shown')
            continue
        text = '\n'.join(ln for ln in text.splitlines() if not ln.startswith('PNG_BASE64:'))
        kind = 'notice' if outcome == 'success' else 'error'
        tail = text[-2 * PART:]
        for j in range(0, len(tail), PART):
            note(kind, f'{name} log {j // PART + 1}', tail[j:j + PART])


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):              # Hindi folder names in the log (the console is cp1252)
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    if sys.argv[1] == 'notes':
        notes(png=sys.argv[2:] == ['png'])
    else:
        {'speech': speech, 'sample': sample, 'facts': facts, 'copies': copies}[sys.argv[1]]()
