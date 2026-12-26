"""Looking at the footage (0.9.0): contact sheets of the clean video, for Claude, where the picture matters.

    python run.py look <project> [--every 10]

A talking head looks the same all through: its words are enough. A vlog, a tutorial, a game or a documentary don't:
what is on screen decides the B-roll, the zooms and the text (a screen recording's button, a place, the game's
moment). `look` takes a picture every 10 s of the edit (of clean.mp4 when a video is saved; 0.11.0: otherwise from
the recording at the edit's times; before a cut: of the recording), puts 30 on one sheet
(look/sheet-NN.jpg, each numbered with its clean time) and writes look/index.txt: per picture its time and the
words said there. Claude reads the sheets (about 1,500 tokens each: a 20-minute video is 4 sheets) and plans with
them. The planners' inputs say when the sheets exist.
"""
import argparse
import shutil
import subprocess
from pathlib import Path

from .common import die, fmt_ts, load_json, project_dir

EVERY_S = 10.0
COLS, ROWS = 6, 5
TW, TH = 256, 144
PICTURE_KINDS = ('vlog', 'tutorial', 'gaming', 'documentary', 'explainer')


CELL = f'scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2'


def edit_cells(timeline, every, out):
    """One picture every `every` seconds of the edit, each taken from the recording piece that plays then."""
    from fractions import Fraction
    from .common import rate
    fps = rate(timeline['fps'])
    items = timeline['tracks']['V1']
    total = float(Fraction(timeline['frames']) / fps)
    n, k = 0, 0
    t = 0.0
    while t < total:
        while k + 1 < len(items) and float(Fraction(items[k + 1]['rec_f']) / fps) <= t:
            k += 1
        it = items[k]
        at = it['src_in'] + (t - float(Fraction(it['rec_f']) / fps))
        n += 1
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{max(0.0, at):.3f}', '-i', timeline['media'][it['media']]['path'],
                        '-frames:v', '1', '-vf', CELL, '-q:v', '4', str(out / f'c{n:05d}.jpg')], capture_output=True)
        t += every


def wanted(pdir):
    """The kinds of video whose picture decides the edit (the playbook): their planners look at the sheets."""
    from .common import genre_of
    if (load_json(Path(pdir) / 'project.json', {}) or {}).get('voice_only'):       # EK-032: a voice alone: nothing to look at
        return False
    return genre_of(pdir) in PICTURE_KINDS


def make(pdir, every=EVERY_S, quiet=False):
    from PIL import Image, ImageDraw
    from .polish import font_for
    from .handoff import saved_video
    timeline = load_json(pdir / 'timeline.json')
    src = saved_video(pdir, timeline) if timeline else None
    d = pdir / 'look'
    shutil.rmtree(d, ignore_errors=True)
    (d / 'cells').mkdir(parents=True)
    if src is None and timeline:
        # 0.11.0: no saved video (made only when you ask): the pictures come from your recording, at the edit's times
        if not quiet:
            print(f'-> a picture every {every:.0f} s of the edit (from your recording) ...', flush=True)
        edit_cells(timeline, every, d / 'cells')
        seen, edit_times = 'the edit', True
    else:
        if src is None:
            project = load_json(pdir / 'project.json', {}) or {}
            if not project.get('sources'):
                die(f'nothing to look at yet: python run.py ingest ... first')
            src = Path(project['sources'][0]['path'])
        if not quiet:
            print(f'-> a picture every {every:.0f} s of {src.name} ...', flush=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vf', f'fps=1/{every},{CELL}',
                        '-q:v', '4', str(d / 'cells' / 'c%05d.jpg')], check=True, capture_output=True)
        seen, edit_times = src.name, bool(timeline) and src.name == 'clean.mp4'
    cells = sorted((d / 'cells').glob('c*.jpg'))
    words, rows = [], []
    if edit_times:
        from .polish import _lines
        words, rows = _lines(pdir, timeline)
    index, sheets = [], []
    per = COLS * ROWS
    font = font_for('0:00', 15)
    for s0 in range(0, len(cells), per):
        sheet = Image.new('RGB', (COLS * TW, ROWS * (TH + 20)), (16, 16, 20))
        dr = ImageDraw.Draw(sheet)
        for k, c in enumerate(cells[s0:s0 + per]):
            n = s0 + k + 1
            t = (n - 1) * every                          # ffmpeg's fps filter: the frames at 0, 10, 20 ... s
            x, y = (k % COLS) * TW, (k // COLS) * (TH + 20)
            sheet.paste(Image.open(c), (x, y + 20))
            dr.text((x + 4, y + 2), f'{n}  {fmt_ts(t)}', fill=(255, 230, 120), font=font)
            r = next((r for r in rows if r[2] - 0.5 <= t <= r[3] + 0.5), None)
            said = ' '.join(words[i]['w'] for i in r[1]) if r else ''
            index.append(f"{n:<4} {fmt_ts(t)}  " + (f"L{r[0]['n']} \"{said[:140]}\"" if r else '(no words)'))
        name = d / f'sheet-{s0 // per + 1:02d}.jpg'
        sheet.save(name, quality=80)
        sheets.append(name)
    shutil.rmtree(d / 'cells', ignore_errors=True)
    (d / 'index.txt').write_text(f'{len(cells)} pictures, one every {every:.0f} s ({seen}); sheets: '
                                 + ', '.join(p.name for p in sheets) + '\n' + '\n'.join(index) + '\n', encoding='utf-8')
    if not quiet:
        print(f"-> {len(sheets)} sheet(s) in {d}/ and index.txt (Claude reads them: about {len(sheets) * 1.5:.0f}k tokens)")
    return sheets


def line_for_planners(pdir):
    """The planners' line about the sheets (or None)."""
    d = Path(pdir) / 'look'
    sheets = sorted(d.glob('sheet-*.jpg')) if d.exists() else []
    if sheets:
        return (f'THE PICTURE: look at output/{Path(pdir).name}/look/sheet-*.jpg ({len(sheets)} sheets, a picture every '
                f'{EVERY_S:.0f} s; look/index.txt has each picture\'s time and words) before planning: what is on '
                'screen decides here.')
    if wanted(pdir):
        return (f'THE PICTURE: this kind of video is decided by what is on screen: run  python run.py look '
                f'{Path(pdir).name}  and look at the sheets first.')
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--every', type=float, default=EVERY_S, help='seconds between pictures (default 10)')
    a = ap.parse_args()
    make(project_dir(a.project), a.every)


if __name__ == '__main__':
    main()
