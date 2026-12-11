"""Helpers for the Windows check on GitHub (.github/workflows/windows-check.yml). Not part of EditKaro itself.

    .venv/Scripts/python.exe .github/windows_check.py speech   a short spoken video (Windows' own voice) in a folder
                                                                with Hindi letters and spaces: ingest, transcribe, takes
    .venv/Scripts/python.exe .github/windows_check.py facts    what Windows gives for drawing Hindi text, ffmpeg's parts,
                                                                and a Hindi pop-up drawn by EditKaro (as a PNG in the log)
    python .github/windows_check.py notes                       every log as notes on the run (readable without signing in)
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


def esc(s, prop=False):
    s = s.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
    return s.replace(':', '%3A').replace(',', '%2C') if prop else s


def note(kind, title, text):
    print(f'::{kind} title={esc(title, True)}::{esc(text)}', flush=True)


def notes():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    steps = {k: os.environ.get(f'OUT_{k.upper()}', '?') for k in ('install', 'tests', 'speech', 'facts')}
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
                note('error', f'test problem {i + 1}', b.strip()[:6000])
            if len(blocks) > 9:
                note('error', 'more test problems', f'{len(blocks) - 9} more, not shown')
            continue
        png = [ln for ln in text.splitlines() if ln.startswith('PNG_BASE64:')]
        text = '\n'.join(ln for ln in text.splitlines() if not ln.startswith('PNG_BASE64:'))
        kind = 'notice' if outcome == 'success' else 'error'
        note(kind, f'{name} log', text[-6000:])
        for i, p in enumerate(png):
            data = p.split(':', 1)[1]
            for j in range(0, len(data), 30000):
                note('notice', f'hindi popup png {i + 1} part {j // 30000 + 1}', data[j:j + 30000])


if __name__ == '__main__':
    {'speech': speech, 'facts': facts, 'notes': notes}[sys.argv[1]]()
