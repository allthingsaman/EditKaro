"""No silent place under a standing picture (31 Dec 2026). A frozen picture that goes on after its short "ping" is over feels like a fault: a video
had 21 such places (42 s without any sound), the ones he liked have 0 to 5.

  * `notes`   (`polish --check`) a line of its own for each, with up to three sounds of the shelf that have the same feeling and are really heard about as
              long as the picture stands. Not the file's length counts but what is heard of it: many sounds are quiet at their beginning or their end.
              Each file is measured once and remembered (fun/heard.json).
  * `left`    (`autopilot --check`) how many are left in the edit as it is built: the finished stops themselves are listened to, with what plays
              before and after each (1 Jan 2027: a stop's quiet end and a pause in the recording behind it were 2 s together, and only the saved file said so).
  * `places`  (`render`) the saved file, listened to once.

Silence on purpose stays: "sound": false (no sound at all) or "silence": true (a short sound, and then nobody says anything). Nothing here ever stops an edit.
"""
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import fun, funlib, jokes
from .common import fmt_ts, load_json, rate, save_json

UNDER_DB = -45.0      # quieter than this is silence
SILENT_S = fun.HUSH_S  # ... and this long it is felt
STEP_S = 0.05         # a sound's loudest sample, so often
FINISH_DB = 2.0       # the finished sound is evened once more, by about so much: a sound that fades out is under the line a little sooner there
LOOK = 60             # so many steps of the recording beside a stop are listened to (3 s)
READ_S = 8.0          # no picture stands longer than this
NEARLY_S = 0.8        # a sound that is offered leaves less than this without anything
OVER_S = 1.5          # the ones cut off by not more than this come first
OFFERS = 3
RATE = 16000


# ---------------------------------------------------------------- how long a sound is really heard

def _file():
    return fun.home() / 'heard.json'


def _peaks(path, a=0.0, dur=READ_S):
    """The loudest sample of every STEP_S, in dB (whole numbers); [] when the file can't be read."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-ss', f'{a:.3f}', '-t', f'{dur:.3f}', '-i', str(path), '-vn', '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True)
    x, n = np.abs(np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], np.float32)), int(STEP_S * RATE)
    if not len(x):
        return []
    x = np.pad(x, (0, -len(x) % n)).reshape(-1, n).max(1)
    return [int(v) for v in np.round(20 * np.log10(np.maximum(x, 1e-5)))]


def levels(rows):
    """{id: its peaks} of things on the shelf; what was never measured is measured now, four at a time, and remembered."""
    doc = load_json(_file(), {}) or {}
    have, keys = doc.get('files') or {}, {}
    for r in rows:
        try:
            keys[r['id']] = (r, f"{r['path']}|{Path(r['path']).stat().st_size}|{float(r.get('in') or 0.0):.2f}|{min(READ_S, float(r.get('s') or READ_S)):.2f}")
        except OSError:                                     # (the file is gone)
            continue
    todo = {k: r for r, k in keys.values() if k not in have}
    if todo:
        with ThreadPoolExecutor(4) as ex:
            got = dict(zip(todo, ex.map(lambda r: _peaks(r['path'], float(r.get('in') or 0.0), min(READ_S, float(r.get('s') or READ_S))), todo.values())))
        have = {**have, **got}
        try:
            _file().parent.mkdir(parents=True, exist_ok=True)
            save_json(_file(), {'files': have})
        except OSError:                                     # (a memory that can't be written never stops a check)
            pass
    return {i: have[k] for i, (_, k) in keys.items() if have.get(k)}


def _runs(db, least, end=None, under=UNDER_DB):
    """[(from, to)] seconds of the stretches under UNDER_DB that last at least `least`."""
    out, a, end = [], None, len(db) * STEP_S if end is None else end
    for k, quiet in enumerate([*(v < under for v in db), False]):
        if quiet and a is None:
            a = k
        elif not quiet and a is not None:
            x, y = a * STEP_S, min(end, k * STEP_S)
            out += [(round(x, 2), round(y, 2))] if y - x >= least - 1e-6 else []
            a = None
    return out


def silent(job, least=SILENT_S, known=None):
    """[(from, to)] in seconds of a stop: where nothing is heard while it stands (its sound at its level, as fun.stop_clip lays it)."""
    row, d = job.get('heard') or job.get('row'), float(job['s'])
    if not row or not row.get('sound') or job.get('sound') is False:
        return [(0.0, d)] if d >= least else []
    n, db = max(1, int(round(d / STEP_S))), None
    if job.get('heard'):
        late, skip = 0.0, float(row.get('from_s') or 0.0)
    else:                                                   # (a drawn joke's falls with the stamp, the last line of the bill)
        late, skip = fun.falls(job if job.get('drawn') else {**job, 'drawn': {'hit': jokes.usual_hit(job)}}, row)
    got = (known if known is not None else levels([row])).get(row['id'])
    if got:
        gain, a = fun.loudness(row, True), int(round(skip / STEP_S))
        db = [v + gain for v in got[max(0, a):]]
    else:                                                   # (it can't be read here: its length is all we know)
        db = [0.0] * int(round((float(row.get('s') or d) - skip) / STEP_S))
    db = ([-99.0] * int(round(max(0.0, late) / STEP_S)) + db + [-99.0] * n)[:n]
    if second := fun.picked(job):                           # (a choice: the sound of the pick)
        got, a = (known if known is not None else levels([second[0]])).get(second[0]['id']), int(round((second[2] - float(second[0].get('in') or 0.0)) / STEP_S))
        gain = fun.loudness(second[0], True)
        more = [v + gain for v in got[a:]] if got else [0.0] * int(round(float(second[0].get('s') or 0.0) / STEP_S))
        for k, v in enumerate(more, int(round(second[1] / STEP_S))):
            if k < n:
                db[k] = max(db[k], v)
    return _runs(db, least, d)


def on_purpose(it):
    """Did the plan say that nothing is to be heard there?"""
    return it.get('sound') is False or bool(it.get('silence'))


# ---------------------------------------------------------------- `polish --check`

def offers(job, rows, taken=()):
    """Up to three sounds of the same feeling that are heard as long as the picture stands: [(id, seconds of it that are heard)]. rows: the shelf's
    sounds, as they are offered in this video."""
    d, mine, before = float(job['s']), job.get('heard') or job.get('row') or {}, max(0.0, jokes.usual_hit(job))
    long = [r for r in rows if r['id'] not in taken and r['id'] != mine.get('id') and float(r.get('s') or 0) >= d - NEARLY_S - before]
    feel, fits = mine.get('feeling'), set(mine.get('moments') or [])
    out = []
    for some in ([r for r in long if r['feeling'] == feel], [r for r in long if r['feeling'] != feel and fits & set(r.get('moments') or [])]):
        known, good = levels(some), []
        for k, r in enumerate(some):
            if known.get(r['id']) and not [x for x in silent({**job, 'heard': None, 'row': r}, NEARLY_S, known) if x[0] > 0.05]:
                good.append((float(r['s']) > d + OVER_S, k, r['id'], min(d, float(r['s']))))
        out += [(i, s) for _, _, i, s in sorted(good)]
        if len(out) >= OFFERS:
            break
    return out[:OFFERS]


def picks(job, rows, taken=()):
    """Up to three short sounds for the moment a choice is taken ("then"): they begin at once and are heard to its end, or nearly: [(id, seconds)]."""
    left_s = float(job['s']) - jokes.usual_hit(job)
    some = [r for r in rows if r['id'] not in taken and float(r.get('from_s') or 0.0) <= 0.3 and left_s - NEARLY_S <= float(r.get('s') or 0.0) - float(r.get('from_s') or 0.0) <= left_s + 0.5]
    mine = job.get('row') or {}
    feel, fits = mine.get('feeling'), set(mine.get('moments') or [])
    some = [r for r in some if r['feeling'] == feel] + [r for r in some if r['feeling'] != feel and fits & set(r.get('moments') or [])]
    known = levels(some[:12])
    return [(r['id'], round(min(left_s, float(r['s'])), 1)) for r in some[:12] if known.get(r['id']) and not silent({**job, 'pick': r}, known={**known, **levels([mine])})][:OFFERS]


def is_note(line):
    """Is a line of `polish --check` one of these? (every idea of a joke that waits for the judge is told, funjokes.check_all)"""
    return '): silent ' in line


def notes(pdir, jobs):
    """A line for every stop that stands without a sound for SILENT_S and more."""
    todo = [j for j in jobs if j['stop'] and not on_purpose(j) and (j.get('row') or j['kind'] == 'endcard')]
    known = levels([r for j in todo for r in (j.get('heard') or j.get('row'), j.get('pick')) if r and r.get('sound')])
    bad = [(j, runs) for j in todo if (runs := silent(j, known=known))]
    if not bad:
        return []
    rows, taken = funlib.in_order([r for r in fun.shelf() if r['kind'] == 'sound' and r.get('checked', True) and not r.get('strict') and r.get('state') != 'fading'], Path(pdir).name), {j.get('item') for j in jobs}
    out = []
    for j, runs in bad:
        row, (a, b) = j.get('heard') or j.get('row'), max(runs, key=lambda r: r[1] - r[0])
        where = 'all of it' if b - a >= j['s'] - 0.05 else 'at its end' if b >= j['s'] - 0.05 else 'at its beginning' if a <= 0.05 else 'in its middle'
        clip = j['kind'] == 'meme' and not j.get('heard') and (j.get('row') or {}).get('kind') != 'sound'
        if where == 'at its beginning':
            out.append(f"{j['id']} ({fmt_ts(j['t'])}): silent at its beginning: {b - a:.1f} s without any sound, because its sound falls with the last line that is drawn. Fewer words or lines bring it sooner. "
                       'Is the silence the joke? "silence": true')
            continue
        if j.get('design') == 'choice' and where == 'at its end' and not j.get('pick'):      # (its own sound always ends when the option is taken)
            new = picks(j, rows, taken)
            out.append(f"{j['id']} ({fmt_ts(j['t'])}): silent at its end: its sound ends when the option is taken, then {b - a:.1f} s without any. A short second sound there: "
                       + (f'"then": {", ".join(chr(34) + i + chr(34) + f" ({s:.1f} s)" for i, s in new)}' if new else '"then": "<id>" (python run.py fun --find "click")') + '. Is the silence the joke? "silence": true')
            continue
        new = [] if clip else offers(j, rows, taken)
        ways = [('"with": ' if j.get('heard') else '"item": ') + ', '.join(f'"{i}" ({s:.1f} s)' for i, s in new)] if new else []
        ways += [f'"s": {max(0.6, a + 0.3):.1f}'] if b >= j['s'] - 0.05 and a > 0.3 else []
        out.append(f"{j['id']} ({fmt_ts(j['t'])}): silent {where}: the picture stands {j['s']:.1f} s, {b - a:.1f} s of it without any sound" + (f" ({row['id']} is heard to {a:.1f} s)" if row and where == 'at its end' else '')
                   + (f". Same feeling, and heard as long: {' or '.join(ways)}" if new else f". Shorter: {ways[0]}, or a sound that lasts (python run.py fun --find ...)" if ways else '. A sound that lasts: python run.py fun --find "<feeling>"')
                   + '. Is the silence the joke? "silence": true')
    return out


# ---------------------------------------------------------------- the edit as it is built, and the saved file

def around(pdir, timeline):
    """What plays when no stop does, as `_peaks` tells it for every STEP_S of the clean video: the voice as a saved video has it, the music and the effects.
    None when the edit's sound was never made (`qa` makes it)."""
    f = Path(pdir) / 'check' / 'edit-sound.wav'
    if not f.is_file():
        return None
    from .render import LUFS, VOICE_CHAIN
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-nostdin', '-i', str(f), '-af', f'{VOICE_CHAIN},ebur128=framelog=quiet', '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True)
    said, n = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr.decode('utf-8', 'replace')), int(STEP_S * RATE)
    x = np.abs(np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], np.float32))
    if not len(x) or not said or float(said[-1]) < -70:
        return None
    out = 20 * np.log10(np.maximum(np.pad(x, (0, -len(x) % n)).reshape(-1, n).max(1), 1e-5)) + min(30.0, LUFS - float(said[-1]))
    its, fps = [it for tr in ('A2', 'A3') for it in timeline['tracks'].get(tr) or []], float(rate(timeline['fps']))
    with ThreadPoolExecutor(4) as ex:
        heard = list(ex.map(lambda it: _peaks(timeline['media'][it['media']]['path'], float(it['src_in']), float(it['src_out']) - float(it['src_in'])), its))
    for it, db in zip(its, heard):
        a = int(round(it['rec_f'] / fps / STEP_S))
        part = out[max(0, a):a + len(db)]
        part[:] = np.maximum(part, db[max(0, -a):][:len(part)])
    return out


def left(pdir, timeline):
    """[(id, second of the finished video, seconds without a sound, how much of it is the recording beside the picture)] of the stops as they are built,
    those on purpose left out."""
    from .funjokes import settle
    from .timeline import later, stops_of
    stops = stops_of(timeline)
    if not stops:
        return []
    plan = settle(pdir, (load_json(Path(pdir) / 'polish.json', {}) or {}).get('fun') or [], 0)[0]
    free = fun.entertaining(pdir)                           # (elsewhere a frozen picture is silent unless it has a sound: docs/knowledge/gaming.md)
    meant = {str(x.get('id') or f'U{k}') for k, x in enumerate(plan, 1) if isinstance(x, dict) and (on_purpose(x) or not free and not x.get('item') and x.get('kind') != 'meme')}
    f, stops = float(rate(timeline['fps'])), [s for s in stops if s['id'] not in meant]
    with ThreadPoolExecutor(4) as ex:
        heard = list(ex.map(lambda s: _peaks(s['path'], 0.0, int(s['len_f']) / f), stops))
    beside, out = around(pdir, timeline), []
    for s, db in zip(stops, heard):
        n, k = int(s['len_f']) / f, int(round(int(s['len_f']) / f / STEP_S))
        db, at = (db + [-99] * k)[:k], int(round(s['f'] / f / STEP_S))
        # What is quiet right before it and right behind it belongs to the same silence (another stop there is one of its own).
        before, after = ([], []) if beside is None else (list(beside[max(0, at - LOOK):at]), list(beside[at:at + LOOK]))
        before, after = _quiet(before[::-1]), _quiet(after)
        runs = _runs([-99] * before + db + [-99] * after, SILENT_S, (before + after) * STEP_S + n, UNDER_DB + FINISH_DB)
        for a, b in runs:
            a, b = a - before * STEP_S, b - before * STEP_S
            if (own := min(b, n) - max(a, 0.0)) > 2 * STEP_S:  # (only the recording is quiet there: that pause is his)
                out.append((s['id'], later(timeline, s['f'] / f) - n + a, b - a, max(0.0, b - a - own)))
    return out


def _quiet(db):
    """How many steps from the first on are silent."""
    return next((k for k, v in enumerate(db) if v >= UNDER_DB + FINISH_DB), len(db))


def left_line(pdir, timeline):
    """... in one line ('' = none)."""
    try:
        got = left(pdir, timeline)
    except Exception as e:                                  # (only something to know: a file that can't be read is no reason to stop)
        return f'(the pictures that stand could not be listened to: {type(e).__name__})'
    if not got:
        return ''
    return (f"{len(got)} place(s) where a picture stands without any sound for {SILENT_S:g} s or more: " + ', '.join(f'{i} at {fmt_ts(t)} ({s:.1f} s' + (f', {r:.1f} s of it a pause in the recording beside it' if r > 0.15 else '') + ')' for i, t, s, r in got)
            + f'. python run.py polish {Path(pdir).name} --check offers sounds that last ("silence": true: it is meant so)')


def places(path):
    """[(from, seconds)] of a saved video without any sound for SILENT_S and more."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-nostdin', '-i', str(path), '-vn', '-af', f'silencedetect=n={UNDER_DB:g}dB:d={SILENT_S:g}', '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    starts = [float(x) for x in re.findall(r'silence_start: (-?[\d.]+)', r.stderr)]
    return [(max(0.0, a), float(d)) for a, d in zip(starts, re.findall(r'silence_duration: ([\d.]+)', r.stderr))]


def file_line(path):
    """What `render` says about the file it saved."""
    got = places(path)
    if not got:
        return f'listened to it once: no place without any sound for {SILENT_S:g} s'
    return f"without any sound for {SILENT_S:g} s or more: {len(got)} place(s), {sum(d for _, d in got):.0f} s together: " + ', '.join(f'{fmt_ts(t)} ({d:.1f} s)' for t, d in got)
