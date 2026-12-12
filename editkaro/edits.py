"""Change the clean cut by hand: bring removals back, or remove a stretch yourself.

    python run.py keep <project> 4,12             bring back removals #4 and #12 (numbers from review.md)
    python run.py remove <project> 31.2-33.0      remove a stretch (recording seconds; 1:31.2-1:33 works too)
    python run.py remove <project> 31.2-33.0 --part 2   ... seconds inside part 2's own file
    python run.py remove <project> 4              take #4 out again after a `keep`

Both only change cut.json (your changes are kept there: "restored" and "manual_removals"). Then run
`cut`, `render` and `export` again. The numbers stay the same after a `keep`: a restored removal keeps
its number and is shown as restored in review.md.
"""
import argparse
import re
import sys
from datetime import datetime

from .common import die, fmt_ts, load_json, part_zero, project_dir, save_json


def parse_time(text):
    """'93.5', '1:33.5' or '1:01:33.5' -> seconds."""
    parts = text.strip().split(':')
    try:
        vals = [float(x) for x in parts]
    except ValueError:
        die(f'not a time: {text!r} (use seconds like 93.5, or 1:33.5)')
    t = 0.0
    for v in vals:
        t = t * 60 + v
    return t


def parse_span(text):
    m = re.match(r'^\s*([\d:.]+)\s*-\s*([\d:.]+)\s*$', text)
    if not m:
        return None
    a, b = parse_time(m.group(1)), parse_time(m.group(2))
    if b <= a:
        die(f'{text}: the end must come after the start')
    return a, b


def numbered(pdir):
    data = load_json(pdir / 'removals.json')
    if not data:
        die(f'no removals.json in {pdir.name}: run `python run.py cut {pdir.name}` first')
    return {r['num']: r for r in data}


def keep(pdir, nums):
    cut = load_json(pdir / 'cut.json')
    if cut is None:
        die('no cut.json')
    rem = numbered(pdir)
    restored = cut.setdefault('restored', [])
    for n in nums:
        r = rem.get(n)
        if not r:
            die(f'there is no removal #{n} (review.md lists them: #1-#{max(rem) if rem else 0})')
        if any(x.get('num') == n for x in restored):
            print(f'   #{n} is already restored')
            continue
        restored.append({'num': n, 'range': r['range'], 'what': r.get('group') or r['kind'],
                         'text': (r.get('text') or '')[:120], 'at': datetime.now().isoformat(timespec='seconds')})
        print(f"   #{n} comes back: {fmt_ts(r['range'][0])}  \"{(r.get('text') or '(silence)')[:80]}\"")
    save_json(pdir / 'cut.json', cut)


def remove(pdir, what, part=None, reason=None):
    cut = load_json(pdir / 'cut.json')
    if cut is None:
        die('no cut.json')
    if re.fullmatch(r'\d+', what.strip()):
        n = int(what)
        before = len(cut.get('restored') or [])
        cut['restored'] = [x for x in cut.get('restored') or [] if x.get('num') != n]
        if len(cut['restored']) == before:
            die(f'#{n} is not restored. To remove a stretch, give its times: remove {pdir.name} 31.2-33.0')
        print(f'   #{n} is removed again')
    else:
        span = parse_span(what)
        if not span:
            die(f'{what!r}: give a stretch like 31.2-33.0 (or 1:31.2-1:33.0)')
        project = load_json(pdir / 'project.json', {}) or {}
        a, b = span
        if part:
            srcs = project.get('sources') or []
            if not 1 <= part <= len(srcs):
                die(f'there is no part {part} (the project has {len(srcs)})')
            # seconds inside that part's own file; since `move` (1.1.0) a file can be in several parts: the one
            # holding that second
            src = srcs[part - 1]
            if src.get('path'):
                src = next((s for s in srcs if s.get('path') == src['path']
                            and float(s.get('in', 0.0)) - 1e-3 <= a < float(s.get('in', 0.0)) + s['duration']), src)
            a, b = a + part_zero(src), b + part_zero(src)
        if b > (project.get('duration') or b) + 0.5:
            die(f'{fmt_ts(b)} is after the end of the recording ({fmt_ts(project.get("duration") or 0)})')
        words = load_json(pdir / 'transcript' / 'words.json') or []
        text = ' '.join(w['w'] for w in words if w['e'] > a and w['s'] < b)
        cut.setdefault('manual_removals', []).append({'range': [round(a, 3), round(b, 3)],
                                                      'reason': reason or 'removed by hand', 'text': text[:200]})
        print(f'   removed by hand: {fmt_ts(a)}-{fmt_ts(b)}  "{text[:80] or "(no words)"}"')
    save_json(pdir / 'cut.json', cut)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    ap = argparse.ArgumentParser(prog=f'run.py {cmd}', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('what', help='keep: numbers like 4,12; remove: a stretch like 31.2-33.0, or a restored number')
    ap.add_argument('--part', type=int, default=None, help='remove: the times are inside this part (1, 2 ...)')
    ap.add_argument('--reason', default=None, help='remove: why (shown in review.md)')
    a = ap.parse_args(sys.argv[2:])
    pdir = project_dir(a.project)
    if cmd == 'keep':
        try:
            nums = [int(x) for x in re.split(r'[,\s#]+', a.what) if x]
        except ValueError:
            die(f'{a.what!r}: give removal numbers like 4,12')
        keep(pdir, nums)
    elif cmd == 'remove':
        remove(pdir, a.what, a.part, a.reason)
    else:
        die('use: run.py keep ... or run.py remove ...')
    print(f'next: python run.py cut {pdir.name}   then render and export again')


if __name__ == '__main__':
    main()
