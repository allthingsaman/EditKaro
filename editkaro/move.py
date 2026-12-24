"""Move lines to another place in the edit (1.1.0).

    python run.py move <project> L104-L118 --after L25     lines L104 to L118 play right after line L25
    python run.py move <project> L104 --before L20         line L104 plays just before line L20
    python run.py move <project> --list                    in which order the stretches of your files play
    python run.py move <project> --undo                    everything back in recording order

What it is for: a passage you recorded again later (often a separate file after the outro). Move the new take right
after the old one: `takes` then finds them as a retake, and the usual rule (the last take wins) chooses line by line,
so good old lines can stay next to the new ones. It also plays any stretch somewhere else (a story told out of order).

How: the recording is cut in the pauses around the lines (never inside a word) and the stretches play in the new
order. Your files are not changed or copied: a part is now a file or a stretch of one. The transcript, the sound used
for transcription and the sound events are re-ordered with it (nothing is transcribed again), and `takes` runs again.
Line numbers change after a move: read transcript.txt again before the next one.

Move before deciding the takes: an existing cut.json no longer fits the new times, so it is refused (--force keeps
it aside as cut.before-move-<time>.json; decide the takes again).
"""
import argparse
import re
from datetime import datetime
from fractions import Fraction

from .common import die, fmt_ts, load_json, part_zero, project_dir, rate, save_json

EPS = 1e-3
SR = 16000


# ---------------------------------------------------------------- the parts as stretches of files

def part_of(sources, t):
    k = 0
    for i, s in enumerate(sources):
        if t >= s['offset'] - 1e-6:
            k = i
    return k


def file_range(src):
    """(start, end) of a part inside its file, in file seconds."""
    a = float(src.get('in', 0.0))
    return a, a + float(src['duration'])


def with_offsets(segs):
    """The parts in this order, each starting where the one before ends (recording time)."""
    out, t = [], 0.0
    for s in segs:
        s = dict(s)
        s['offset'] = round(t, 6)
        if not s.get('in'):
            s.pop('in', None)
        out.append(s)
        t += float(s['duration'])
    return out


def merge(segs):
    """Neighbouring parts that continue each other in one file become one part again."""
    out = []
    for s in segs:
        if out and out[-1]['path'] == s['path'] and abs(file_range(out[-1])[1] - file_range(s)[0]) < EPS:
            out[-1] = {**out[-1], 'duration': round(float(out[-1]['duration']) + float(s['duration']), 6)}
        else:
            out.append(dict(s))
    return out


def split(sources, t):
    """The parts with a cut at recording time t (nothing changes at a part's edge)."""
    out = []
    for s in sources:
        a, b = s['offset'], s['offset'] + s['duration']
        if a + EPS < t < b - EPS:
            d = t - a
            out.append({**s, 'duration': round(d, 6)})
            out.append({**s, 'in': round(float(s.get('in', 0.0)) + d, 6), 'duration': round(float(s['duration']) - d, 6),
                        'offset': t})
        else:
            out.append(s)
    return out


def gap_point(words, i, sources, after):
    """Where to cut next to word i: in the pause after it (after=True) or before it. The middle of the pause, on the
    frame grid of its file; at the part's edge when the neighbouring word is in another part (or there is none)."""
    w = words[i]
    k = w.get('part', 0)
    src = sources[k]
    a_part, b_part = src['offset'], src['offset'] + src['duration']
    if after:
        nb = words[i + 1] if i + 1 < len(words) else None
        if nb is None or nb.get('part', 0) != k:
            return b_part
        lo, hi = w['e'], nb['s']
    else:
        nb = words[i - 1] if i > 0 else None
        if nb is None or nb.get('part', 0) != k:
            return a_part
        lo, hi = nb['e'], w['s']
    if hi - lo < EPS:
        print(f'   ! no pause at {fmt_ts(lo)}: the cut is right between two words')
        return lo
    fps = rate(src['fps'])
    z = part_zero(src)
    f = Fraction((lo + hi) / 2 - z).limit_denominator(100000) * fps
    t = z + float(Fraction(round(f)) / fps)
    if not lo < t < hi:                                   # a pause shorter than a frame: its middle, off the grid
        t = (lo + hi) / 2
    return round(t, 6)


# ---------------------------------------------------------------- moving everything that has a recording time

def mover(old, new):
    """-> f(recording time, old part index or None) = (new part index, the shift to add): a time keeps its file and
    its second in the file; only its place in the recording changes."""
    def where(t, k=None):
        k = part_of(old, t) if k is None else k
        src = old[k]
        ft = t - part_zero(src)
        best = None
        for j, s in enumerate(new):
            if s['path'] != src['path']:
                continue
            a, b = file_range(s)
            if a - EPS <= ft <= b + EPS:
                d = 0.0 if a <= ft <= b else min(abs(ft - a), abs(ft - b))
                if best is None or d < best[0]:
                    best = (d, j)
        if best is None:
            die(f'{fmt_ts(t)}: this second of {src["name"]} is in no part after the move (please tell Claude)')
        j = best[1]
        return j, part_zero(new[j]) - part_zero(src)
    return where


def move_words(words, where, new):
    """The words at their new times. EK-020: a word a split went through (a part cut inside a sentence) stays inside its
    own part: its head reached into the file before it, whose last quarter second then looked like speech and stayed in
    the edit as a flash. What was taken off ("off": [head, tail]) comes back with the next move or its undo."""
    out = []
    for w in words:
        w = dict(w)
        head, tail = w.pop('off', (0.0, 0.0))
        s, e = w['s'] - head, w['e'] + tail
        j, d = where((s + e) / 2, w.get('part'))
        s, e = round(s + d, 3), round(e + d, 3)
        a, b = round(new[j]['offset'], 3), round(new[j]['offset'] + new[j]['duration'], 3)
        off = [round(max(0.0, a - s), 3), round(max(0.0, e - b), 3)]
        out.append({**w, 's': max(s, a), 'e': min(e, b), 'part': j, **({'off': off} if any(off) else {})})
    out.sort(key=lambda w: (w['s'], w['e']))
    return out


def move_sounds(sounds, where):
    out = dict(sounds)
    for kind, evs in sounds.items():
        if not isinstance(evs, list):
            continue
        moved = []
        for ev in evs:
            if not (isinstance(ev, list) and len(ev) >= 2):
                moved.append(ev)
                continue
            _, d = where((ev[0] + ev[1]) / 2)
            moved.append([round(ev[0] + d, 3), round(ev[1] + d, 3), *ev[2:]])
        out[kind] = sorted(moved, key=lambda e: e[0] if isinstance(e, list) else 0)
    return out


def move_audio(pdir, old, new):
    """audio16k.wav in the new order: each new part's samples taken from where its file stretch was before."""
    import numpy as np
    import soundfile as sf
    wav = pdir / 'audio16k.wav'
    x, sr = sf.read(str(wav), dtype='int16')
    if x.ndim > 1:
        x = x[:, 0]
    pieces = []
    for s in new:
        a, b = file_range(s)
        n = int(round((s['offset'] + s['duration']) * sr)) - int(round(s['offset'] * sr))
        got = []
        for o in sorted((o for o in old if o['path'] == s['path']), key=lambda o: file_range(o)[0]):
            oa, ob = file_range(o)
            lo, hi = max(a, oa), min(b, ob)
            if hi - lo > 1e-6:
                z = part_zero(o)
                got.append(x[int(round((z + lo) * sr)):int(round((z + hi) * sr))])
        y = np.concatenate(got) if got else np.zeros(0, np.int16)
        y = y[:n] if len(y) >= n else np.concatenate([y, np.zeros(n - len(y), np.int16)])
        pieces.append(y)
    tmp = wav.with_name('audio16k.tmp.wav')
    sf.write(str(tmp), np.concatenate(pieces), sr, subtype='PCM_16')
    tmp.replace(wav)


def reorder(pdir, project, new, note, actions=None):
    """Puts the recording in the order of `new` (parts as stretches of files, covering the same seconds of the same
    files as now): project.json, the transcript, the sound for transcription, the sound events; then `takes` again
    (actions: the actions in the pauses at their new times, else the pauses are looked at again)."""
    from .transcribe import write_transcript
    old = project['sources']
    covered = lambda segs: sorted((s['path'], round(file_range(s)[0], 3), round(file_range(s)[1], 3))  # noqa: E731
                                  for s in merge(sorted(segs, key=lambda s: (s['path'], file_range(s)[0]))))
    if covered(old) != covered(new):
        die('the new order does not hold exactly the same stretches of your files (please tell Claude)')
    where = mover(old, new)
    words = move_words(load_json(pdir / 'transcript' / 'words.json') or [], where, new)
    sounds = load_json(pdir / 'sounds.json')
    move_audio(pdir, old, new)
    project.setdefault('recorded_order', [dict(s) for s in old])
    project['sources'] = new
    project['duration'] = round(sum(float(s['duration']) for s in new), 3)
    if note:
        project.setdefault('moves', []).append(note)
    else:
        project.pop('moves', None)
    save_json(pdir / 'project.json', project)
    if sounds is not None:
        save_json(pdir / 'sounds.json', move_sounds(sounds, where))
    write_transcript(pdir, words, project)
    from . import takes
    takes.run(pdir, quiet=True, actions=actions)
    return words


# ---------------------------------------------------------------- the command

def parse_lines(text):
    m = re.fullmatch(r'\s*L?(\d+)\s*(?:-\s*L?(\d+))?\s*', text or '', re.I)
    if not m:
        die(f'{text!r}: give lines like L104-L118 (or one line: L104), as transcript.txt numbers them')
    a, b = int(m.group(1)), int(m.group(2) or m.group(1))
    return (a, b) if a <= b else (b, a)


def line(lines, n):
    if not 1 <= n <= len(lines):
        die(f'there is no line L{n} (the transcript has L1-L{len(lines)})')
    return lines[n - 1]


def plan(project, words, lines, first, last, after=None, before=None):
    """-> the new parts: lines first-last moved after line `after` or before line `before`."""
    sources = [{**s, 'file_duration': s.get('file_duration', s['duration'])} for s in project['sources']]
    l0, l1 = line(lines, first), line(lines, last)
    s_cut = gap_point(words, l0['i0'], sources, after=False)
    e_cut = gap_point(words, l1['i1'], sources, after=True)
    if after is not None:
        t_cut = gap_point(words, line(lines, after)['i1'], sources, after=True)
    else:
        t_cut = gap_point(words, line(lines, before)['i0'], sources, after=False)
    if s_cut + EPS < t_cut < e_cut - EPS:
        die('the place to move to is inside the lines being moved')
    if abs(t_cut - s_cut) < EPS or abs(t_cut - e_cut) < EPS:
        die('those lines already play there')
    segs = sources
    for t in (s_cut, e_cut, t_cut):
        segs = split(segs, t)
    block = [s for s in segs if s_cut - EPS <= s['offset'] < e_cut - EPS]
    rest = [s for s in segs if not s_cut - EPS <= s['offset'] < e_cut - EPS]
    k = next((i for i, s in enumerate(rest) if s['offset'] >= t_cut - EPS), len(rest))
    return with_offsets(merge(rest[:k] + block + rest[k:])), (s_cut, e_cut, t_cut)


def show(project):
    srcs = project['sources']
    moves = project.get('moves') or []
    print(f"-> {project.get('name')}: {len(srcs)} part(s), in the order they play"
          + (f" ({len(moves)} move(s); `move {project.get('name')} --undo` puts back the recording order)" if moves else ''))
    for k, s in enumerate(srcs, 1):
        a, b = file_range(s)
        whole = a < EPS and abs(b - float(s.get('file_duration', s['duration']))) < 0.05
        print(f"   {k}. {s['name']}  " + ('(the whole file)' if whole else f'{fmt_ts(a)}-{fmt_ts(b)} of the file')
              + f"   plays at {fmt_ts(s['offset'])}-{fmt_ts(s['offset'] + s['duration'])}")
    for m in moves:
        print(f"   moved: {m['what']}  ({m['at']})")


def check_cut(pdir, force):
    cut = pdir / 'cut.json'
    if not cut.exists():
        return
    if not force:
        die('this project already has decisions (cut.json) made for the old order: their times would no longer fit. '
            'Move before deciding the takes, or add --force (cut.json is kept aside; then decide the takes again).')
    keep = pdir / f"cut.before-move-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    cut.rename(keep)
    print(f'-> cut.json kept aside as {keep.name}: decide the takes again')


def main():
    ap = argparse.ArgumentParser(prog='run.py move', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('lines', nargs='?', help='the lines to move: L104-L118, or one line: L104')
    ap.add_argument('--after', help='play them right after this line (L25)')
    ap.add_argument('--before', help='play them just before this line (L20)')
    ap.add_argument('--list', action='store_true', help='show in which order the stretches of your files play')
    ap.add_argument('--undo', action='store_true', help='everything back in recording order')
    ap.add_argument('--force', action='store_true', help='move even though cut.json exists (it is kept aside)')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    project = load_json(pdir / 'project.json') or die(f'no project.json in {pdir.name}')
    if a.list or not (a.lines or a.undo):
        show(project)
        return
    lines = load_json(pdir / 'transcript' / 'sentences.json')
    words = load_json(pdir / 'transcript' / 'words.json')
    if not words or not lines:
        die(f'no transcript in {pdir.name}: run `python run.py transcribe {pdir.name}` first')
    if a.undo:
        if not project.get('recorded_order'):
            die('nothing was moved: the recording plays in the order it was recorded')
        check_cut(pdir, a.force)
        project.pop('arranged', None)                   # "Story order" goes with it (arrange --undo keeps the decisions)
        new = with_offsets(merge([dict(s) for s in project['recorded_order']]))
        reorder(pdir, project, new, None)
        print('-> back in recording order')
        show(load_json(pdir / 'project.json'))
        print('next: read transcript.txt and takes.txt again (line numbers changed); then decide the takes')
        return
    if bool(a.after) == bool(a.before):
        die('say where to: --after L25 or --before L20')
    first, last = parse_lines(a.lines)
    after = parse_lines(a.after)[0] if a.after else None
    before = parse_lines(a.before)[0] if a.before else None
    new, (s_cut, e_cut, t_cut) = plan(project, words, lines, first, last, after, before)
    check_cut(pdir, a.force)
    l0, l1 = lines[first - 1], lines[last - 1]
    said = ' '.join(w['w'] for w in words[l0['i0']:l0['i0'] + 8])
    where_to = f'after L{after}' if after else f'before L{before}'
    note = {'what': f'L{first}-L{last} ("{said} ...", {fmt_ts(e_cut - s_cut)}) {where_to}',
            'at': datetime.now().isoformat(timespec='seconds')}
    print(f'-> moving L{first}-L{last} ({fmt_ts(s_cut)}-{fmt_ts(e_cut)} of the recording, "{said} ...") {where_to} '
          f'(the cut at {fmt_ts(t_cut)})', flush=True)
    reorder(pdir, project, new, note)
    # their new line numbers: the moved stretch now starts at the target cut (moved later: minus its own length)
    length = e_cut - s_cut
    t0 = t_cut if t_cut < s_cut else t_cut - length
    inside = [ln for ln in load_json(pdir / 'transcript' / 'sentences.json') or []
              if t0 - EPS <= ln['s'] < t0 + length + EPS]
    if inside:
        print(f"   they are now L{inside[0]['n']}-L{inside[-1]['n']}, playing at {fmt_ts(t0)}-{fmt_ts(t0 + length)}")
    show(load_json(pdir / 'project.json'))
    print('-> transcript.txt and takes.txt are in the new order (line numbers changed: read them again)')
    print(f'next: decide the takes (takes.txt), then  python run.py cut {pdir.name} --check')


if __name__ == '__main__':
    main()
