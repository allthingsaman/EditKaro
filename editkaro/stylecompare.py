"""EK-037: one stretch of a gaming project he already has, twice in one small video: left as EditKaro does it, right with the numbers of his
card. It helps him to say yes (or no) to a line, so it works before his yes too: it takes every line that has a number.

    python run.py style gaming --compare <project> --from 3:00 --to 5:00

Only when he asks for it (it draws pictures). The project itself is only read: everything is laid in a folder of its own, thrown away at the end.
What is in it: his large face and the closer game, the two things a card changes that can be seen in a stretch. Memes, captions and stops are not.
"""
import copy
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import card as hw
from .common import die, fmt_ts, load_json, project_dir, rate, save_json, settings

HIGH = 360                     # each of the two pictures is this high
USUAL_S, MOST_S = 120.0, 240.0
BAR = 26
FILES = ('project.json', 'timeline.json', 'polish.json', 'cut.json')
FOLDERS = ('transcript', 'game', 'read')


def tried(kind):
    """{line: number} of every line with a number: what he said yes to, else what a yes would use."""
    from . import stylekinds as sk
    out = {}
    for row in sk.read(kind).get('lines') or []:
        v = row['set'] if row.get('use') else sk.offered(row)
        if v is not None and not sk.KINDS[kind]['beaten'](row['name'], settings(), None):
            out[row['name']] = v
    return out


def stand_in(pdir, work, numbers):
    """The project's small files in a folder of their own, following these numbers (False: none)."""
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    for name in FILES:
        if (pdir / name).is_file():
            shutil.copyfile(pdir / name, work / name)
    for name in FOLDERS:
        for f in (pdir / name).glob('*.json'):
            (work / name).mkdir(exist_ok=True)
            shutil.copyfile(f, work / name / f.name)
    save_json(work / 'project.json', {**(load_json(work / 'project.json', {}) or {}), 'style_by_kind': numbers})


def answered(work, plan, timeline, a, b, look):
    """polish.json's faces and zooms of this stretch, with their seconds; a reaction moves the way the card says."""
    from . import facemoves as fm, gameviews as gv
    from .polish import _anchor
    words = load_json(work / 'transcript' / 'words.json') or []
    lines = {f"L{ln['n']}": ln for ln in load_json(work / 'transcript' / 'sentences.json') or []}

    def placed(rows):
        for it in rows:
            got = _anchor(it.get('anchor'), words, lines, timeline)
            if isinstance(got, dict) and a <= got['t'] <= b:
                it['at'] = got
                yield it
    said, faces = gv.answers(plan), {}
    for m in gv.moments(work, timeline):
        v = said.get(m['id'])
        if v is None or m['t'] is None or not a <= m['t'] <= b:
            continue
        way = look.get(f"move_{m['kind']}")
        faces[m['id']] = way if way and v in fm.MOVES and (way != 'creep' or m.get('creep')) else v
    own = {k: v for k, v in said.items() if isinstance(v, dict)}
    there = {id(v) for v in placed(own.values())}
    faces.update({k: v for k, v in own.items() if id(v) in there})
    zooms = list(placed(plan.get('zooms') or []))
    most = gv.zooms_most({'duration': b - a}, look)
    return {'faces': faces, 'zooms': zooms if most is None else [z for k, z in enumerate(zooms) if z.get('asked') or k < most], 'attempts': False}


def laid(work, a, b):
    """The timeline of the stand-in with only his large face and the closer game on it, and what is there in words."""
    from . import gameviews as gv
    timeline, plan, report = load_json(work / 'timeline.json'), load_json(work / 'polish.json') or {}, []
    timeline = copy.deepcopy(gv.plain(timeline))
    timeline['tracks'].update({k: [] for k in ('V2', 'V3', 'V4', 'V5', 'V6')})

    def add_media(mid, path, kind, **more):
        timeline['media'][mid] = {'path': str(path), 'kind': kind, **more}
    gv.lay(work, answered(work, plan, timeline, a, b, gv.look_of(work)), timeline, add_media, report)
    return timeline, report


def pictures(timeline, f0, n, w, h):
    """The n small pictures (BGR) from timeline frame f0: the game with his webcam, his face large, the game closer."""
    import cv2
    from . import facemoves as fm, gameviews as gv
    W, H, fps, tr = timeline['width'], timeline['height'], Fraction(rate(timeline['fps'])), timeline['tracks']
    cam = timeline['gaming'].get('webcam')
    box = [int(round(v * k)) for v, k in zip(gv.still_box(cam, W, H), (w / W, h / H, w / W, h / H))] if cam else None
    playing = {}

    def now(it, f):
        """The picture of a laid clip at timeline frame f."""
        if id(it) not in playing:
            playing[id(it)] = fm._pictures(timeline['media'][it['media']]['path'], (f - it['rec_f']) / float(fps), it['rec_f'] + it['len_f'] - f, w, h, fps)
        return cv2.cvtColor(next(playing[id(it)]), cv2.COLOR_YUV2BGR_I420)
    f = f0
    for path, sec, m, _ in fm.parts(timeline, f0, n):
        for yuv in fm._pictures(path, sec, m, w, h, fps):
            img = cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR_I420)
            z = next((z for z in timeline.get('zooms') or [] if z['f0'] <= f < z['f1']), None)
            if z:
                s, plain = z['scale'], img
                M = np.float32([[1 / s, 0, z['cx'] * w - w / 2 / s], [0, 1 / s, z['cy'] * h - h / 2 / s]])
                img = cv2.warpAffine(plain, M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
                if box:
                    x, y, bw, bh = box
                    img[y:y + bh, x:x + bw] = plain[y:y + bh, x:x + bw]
            for it in tr['V2']:
                if it['rec_f'] <= f < it['rec_f'] + it['len_f']:
                    img = now(it, f)
            for it in tr['V5']:
                if it['rec_f'] <= f < it['rec_f'] + it['len_f'] and str(it['view'])[:1] != 'Z':
                    media = timeline['media'][it['media']]
                    pic = cv2.imdecode(np.fromfile(media['frames_pattern'] % (media['frames_first'] + f - it['rec_f']), np.uint8), cv2.IMREAD_UNCHANGED)
                    pic = cv2.resize(pic, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
                    img = (img * (1 - pic[..., 3:] / 255) + pic[..., :3] * pic[..., 3:] / 255).astype(np.uint8)
            yield img
            f += 1


def side_by_side(out, two, f0, n):
    """Both, next to each other, with the recording's own sound."""
    import cv2
    from . import facemoves as fm
    one = two[0][1]
    fps = Fraction(rate(one['fps']))
    h, w = HIGH, int(round(HIGH * one['width'] / one['height'])) // 2 * 2
    pieces = fm.parts(one, f0, n)
    sound = [x for path, sec, m, _ in pieces for x in ('-ss', f'{sec:.4f}', '-t', f'{m / float(fps):.4f}', '-i', str(path))]
    join = ''.join(f'[{k}:a:0]' for k in range(1, len(pieces) + 1)) + f'concat=n={len(pieces)}:v=0:a=1[a]'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{2 * w + 4}x{h + BAR}', '-r', f'{fps.numerator}/{fps.denominator}',
                          '-i', '-', *sound, '-filter_complex', join, '-map', '0:v', '-map', '[a]', '-c:a', 'aac', '-b:a', '128k', '-shortest',
                          *hw.x264_or_card('polish-video', h, 23, ('-pix_fmt', 'yuv420p')), str(out)], stdin=subprocess.PIPE)
    try:
        for both in zip(*(pictures(tl, f0, n, w, h) for _, tl in two)):
            page = np.full((h + BAR, 2 * w + 4, 3), 24, np.uint8)
            for k, (img, (name, _)) in enumerate(zip(both, two)):
                x = k * (w + 4)
                page[BAR:, x:x + w] = img
                cv2.putText(page, name, (x + 8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (90, 220, 255), 1, cv2.LINE_AA)
            p.stdin.write(page.tobytes())
    finally:
        p.stdin.close()
        p.wait()
    if p.returncode:
        die('the comparison could not be written')


def compare(kind, project, start=None, end=None):
    """The whole of it -> the video's path."""
    from . import gameviews as gv
    from .fun import secs
    from .stylekinds import KINDS, say
    pdir, numbers = project_dir(project), tried(kind)
    timeline = load_json(pdir / 'timeline.json', {}) or {}
    if not gv.on(timeline):
        die(f'{pdir.name} is no gaming video with a cut: --compare needs one')
    if not (load_json(pdir / 'polish.json', {}) or {}).get('faces') and not (load_json(pdir / 'polish.json', {}) or {}).get('zooms'):
        die(f'{pdir.name} has no large face and no closer game planned yet (polish.json): there is nothing to compare')
    if not numbers:
        die(f'no line of the {kind} card has a number yet')
    fps, total = float(rate(timeline['fps'])), float(timeline['duration'])
    a = max(0.0, secs(start) if start else 0.0)
    b = min(total, secs(end) if end else a + USUAL_S, a + MOST_S)
    if b - a < 5:
        die(f'--from and --to: a stretch of at least 5 seconds inside the {fmt_ts(total)} of {pdir.name}')
    home, two = pdir / 'style-compare', []
    try:
        for name, use in (('as EditKaro does it', False), (f'with your {kind} card', numbers)):
            work = home / ('card' if use else 'plain')
            stand_in(pdir, work, use)
            tl, report = laid(work, a, b)
            two.append((name, tl))
            print(f'-> {name}:')
            print('\n'.join('   ' + r for r in report) or '   nothing in this stretch')
        out = home / f"compare-{fmt_ts(a).split('.')[0].replace(':', 'm')}-{fmt_ts(b).split('.')[0].replace(':', 'm')}.mp4"
        side_by_side(out, two, int(round(a * fps)), int(round((b - a) * fps)))
    finally:
        for name in ('card', 'plain'):
            shutil.rmtree(home / name, ignore_errors=True)
    seen = [f'{line[1]}: {say(line[0], numbers[line[0]])}' for line in KINDS[kind]['lines'] if line[0] in numbers and not line[0].startswith(('fun_', 'meme', 'freeze', 'black'))]
    print('   the numbers on the right: ' + '; '.join(seen))
    print(f'-> {out}\n   (no memes, captions or stops in it; nothing in the project was changed)')
    return out
