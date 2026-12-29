"""The stopwatch's table (EK-016 phase 1): where the time of an edit goes.

    python run.py timing <project>          every step with its minutes, the longest marked, card or processor
    python run.py timing <project> --all    every single run in order, with the time it started

run.py writes one line per command to output/<project>/timing.jsonl when the command ends (`write_time` there):
{"command", "options" (only the --names, never what you typed after them), "start", "seconds", "ok", "card": [...],
"processor": [...], "waits": true for a page that waits for you}. This module only reads them.
"""
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

from . import modes
from .card import name_of
from .common import project_dir

BREAK_S = 30 * 60           # nothing ran for this long: a break, not a part of the edit


def read(pdir):
    """The lines of timing.jsonl in the order they started (a half-written or strange line is left out)."""
    try:
        raw = (Path(pdir) / 'timing.jsonl').read_text(encoding='utf-8').splitlines()
    except OSError:
        return []
    out = []
    for ln in raw:
        try:
            r = json.loads(ln)
            a = datetime.fromisoformat(r['start'])
            out.append({**r, 'a': a, 'b': a + timedelta(seconds=float(r['seconds'])), 'seconds': float(r['seconds'])})
        except (ValueError, KeyError, TypeError):
            continue
    return sorted(out, key=lambda r: r['a'])


def step_name(r):
    return ' '.join([r.get('command') or '?', *(r.get('options') or [])])


def steps(runs):
    """The runs put together by step (a command with its options), in the order they first started."""
    out = {}
    for r in runs:
        s = out.setdefault(step_name(r), {'step': step_name(r), 'runs': 0, 'seconds': 0.0, 'failed': 0, 'card': [],
                                          'processor': [], 'waits': False})
        s['runs'] += 1
        s['seconds'] += r['seconds']
        s['failed'] += 0 if r.get('ok', True) else 1
        s['waits'] |= bool(r.get('waits'))
        for side in ('card', 'processor'):
            s[side] += [k for k in r.get(side) or [] if k not in s[side]]
    return list(out.values())


def totals(runs):
    """Seconds: 'work' (all steps added up), 'clock' (the same on the clock: steps side by side count once), 'waiting'
    (pages open for you), 'between' (nothing ran: Claude's helpers, your answers), 'breaks' (nothing for BREAK_S)."""
    busy = [(r['a'], r['b']) for r in runs if not r.get('waits')]
    wait = [(r['a'], r['b']) for r in runs if r.get('waits')]
    work, everything = joined(busy), joined(busy + wait)
    gaps = [(b[0] - a[1]).total_seconds() for a, b in zip(everything, everything[1:])]
    return {'work': sum(r['seconds'] for r in runs if not r.get('waits')), 'clock': length(work),
            'waiting': length(everything) - length(work), 'between': sum(g for g in gaps if g < BREAK_S),
            'breaks': sum(g for g in gaps if g >= BREAK_S)}


def joined(spans):
    """Stretches of time with their overlaps joined, in order."""
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def length(spans):
    return sum((b - a).total_seconds() for a, b in spans)


def say(seconds):
    """4 s | 3 min 20 s | 1 h 05 min."""
    s = int(round(seconds))
    if s < 60:
        return f'{s} s'
    if s < 3600:
        return f'{s // 60} min {s % 60:02d} s'
    m = int(round(s / 60))
    return f'{m // 60} h {m % 60:02d} min'


def where(r):
    """Where a step ran: "card: ...", "processor", or both, with the models and video jobs by name."""
    if r.get('waits'):
        return 'waiting for you'
    on = ' + '.join(name_of(k) for k in r.get('card') or [])
    off = ' + '.join(name_of(k) for k in r.get('processor') or [])
    if on:
        return f'card: {on}' + (f'; processor: {off}' if off else '')
    return f'processor: {off}' if off else 'processor'


def report(name, runs, every=False):
    """The table as lines."""
    t = totals(runs)
    out = [f'-> {name}: {len(runs)} runs, from {runs[0]["a"]:%d %b %H:%M} to {max(r["b"] for r in runs):%d %b %H:%M}', '']
    if every:
        for r in runs:
            bad = '' if r.get('ok', True) else '  (stopped or failed)'
            out.append(f'  {r["a"]:%d %b %H:%M:%S}  {say(r["seconds"]):>13}  {step_name(r):<34}{where(r)}{bad}')
    else:
        rows = steps(runs)
        top = {s['step'] for s in sorted((s for s in rows if not s['waits']), key=lambda s: -s['seconds'])[:3]
               if s['seconds'] >= 60}
        for s in rows:
            times = f'{s["runs"]}x' if s['runs'] > 1 else ''
            bad = f'  ({s["failed"]} stopped or failed)' if s['failed'] else ''
            out.append(f'{"*" if s["step"] in top else " ":>2}{say(s["seconds"]):>13} {times:>4}  {s["step"]:<34}{where(s)}{bad}')
        if top:
            out += ['', '  * the longest steps']
    saved = t['work'] - t['clock']
    out += ['', f'  the steps: {say(t["clock"])}' + (f' (side by side saved {say(saved)})' if saved >= 1 else '')]
    for key, text in (('waiting', 'a page open for your answers'), ('between', "between the steps (Claude's helpers, your answers)"),
                      ('breaks', 'breaks (nothing for half an hour or more)')):
        if t[key] >= 1:
            out.append(f'  {text}: {say(t[key])}')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--all', action='store_true', help='every single run in order, not put together by step')
    a = ap.parse_args()
    pdir = project_dir(a.project)
    runs = read(pdir)
    if not runs:
        print(f'-> no times yet for {pdir.name}: every command run on it from now on is measured by itself '
              '(an edit made before the stopwatch has none)')
        return
    print('\n'.join([*report(pdir.name, runs, a.all), f'  {modes.history_line(pdir)}']))        # (EK-048: a time means something only with its mode)


if __name__ == '__main__':
    main()
