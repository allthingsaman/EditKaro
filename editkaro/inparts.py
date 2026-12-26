"""EK-036: `pair` when a side comes in parts: the camera in 2 files and the screen in 3, a recorder that was stopped or paused.

    python run.py pair "<camera 1>" "<camera 2>" --with "<screen 1>" "<screen 2>"
    python run.py pair <project> --same "camera-2.mp4 0:42 = screen-1.mp4 10:12"    one moment for a file that found no place
    python run.py pair <project> --leave-out "screen-2.mp4"                          the video without that file
    python run.py pair <project> --by-itself "camera-2.mp4"                          nothing ran beside it, and it stays

`lineup` finds what ran beside what; here it becomes a project. project.json "together" keeps the files of both sides ("firsts",
"seconds"), the "map", the "pauses", what found no place ("open"), and his answers ("same", "left_out", "by_itself"). What the sound of two
files said is kept in alongside/lineup.json, so an answer costs a second and not the search again. One file for each side without a pause
never comes here: `alongside.join` writes it as it always did.
"""
import hashlib
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np

from . import alongside, lineup
from .alongside import SR
from .common import die, ffmpeg, load_json, own_clock, rate, replace_file, save_json, update_project

RAMP_S = 0.02                     # from one microphone to the other where one of them stops


# ---------------------------------------------------------------- the sounds, read only when they are needed

class Kept(lineup.Ear):
    """A file's `Ear` that reads its sound only when it is asked for something not known yet."""

    def __init__(self, src, folder, fact=None):
        self.src, self.folder = src, folder
        self.s = float(src.get('file_duration') or src['duration'])          # (the picture's length: sound may stop a little sooner)
        if fact is not None:
            self.silent = fact

    def __getattr__(self, name):
        if name not in ('x', 'c', 'db', 'said', 'silent'):
            raise AttributeError(name)
        long = self.s
        super().__init__(sound_on_disk(self.src, self.folder))
        self.s = long
        return self.__dict__[name]


def sound_on_disk(src, folder):
    """The sound as numbers (16 kHz) in a file of its own, read from there bit by bit: an hour is 230 MB."""
    if not src.get('audio_tracks'):
        return np.zeros(0, np.float32)
    f = Path(folder) / (hashlib.md5(src['path'].encode()).hexdigest() + '.pcm')
    ffmpeg('-i', src['path'], '-map', f"0:a:{src.get('mic_track') or 0}", '-vn', '-ac', '1', '-af', alongside.IN_TIME, '-ar', str(SR), '-f', 'f32le', f)
    return np.memmap(f, np.float32, 'r') if f.stat().st_size else np.zeros(0, np.float32)


class Room:
    """A folder for the sounds while the files are lined up, gone afterwards."""

    def __init__(self, out):
        self.out = Path(out)

    def __enter__(self):
        self.out.mkdir(parents=True, exist_ok=True)
        self.at, self.ears = Path(tempfile.mkdtemp(prefix='.lining-up-', dir=self.out)), []
        return self

    def ear(self, src, fact=None):
        self.ears.append(Kept(src, self.at, fact))
        return self.ears[-1]

    def __exit__(self, *_):
        import gc
        for e in self.ears:                             # (Windows deletes a file only when nobody reads it any more)
            e.__dict__.pop('x', None)
        self.ears.clear()
        gc.collect()
        shutil.rmtree(self.at, ignore_errors=True)


def file_key(src):
    path = Path(src.get('copy_of') or src['path'])
    st = path.stat()
    return f'{path}|{st.st_size}|{int(st.st_mtime)}'


# ---------------------------------------------------------------- his answers

def names_of(files):
    return [s['name'] for s in files]


def which(text, firsts, seconds, people=None):
    """(side, number) of a file as he names it: its name (with or without the ending), "camera 2", "screen 1", "first 2", "second 1", or in a
    podcast the person ("Ram 2"). None when no file is called that."""
    t = text.strip().strip('"\'').strip().lower()
    for whole in (True, False):
        got = [(side, k) for side, files in enumerate((firsts, seconds)) for k, s in enumerate(files)
               if t == (s['name'] if whole else Path(s['name']).stem).lower() or whole and t == str(s['path']).lower()]
        if len(got) == 1:
            return got[0]
    called = {'camera': 0, 'first': 0, 'screen': 1, 'second': 1, 'guest': 1}
    called.update({str(n).lower(): side for side, n in enumerate(people or [])})
    m = re.fullmatch(r'(.+?)\s*(\d*)', t)
    side = called.get(m.group(1)) if m else None
    if side is None:
        return None
    files, k = (firsts, seconds)[side], int(m.group(2) or 1) - 1
    return (side, k) if (m.group(2) or len(files) == 1) and 0 <= k < len(files) else None


def moments(text, firsts, seconds, people=None):
    """"camera-2.mp4 0:42 = screen-1.mp4 10:12" -> {(file of the first side, file of the second): [(42.0, 612.0)]}. With one file on a
    side its name may be left out."""
    from .edits import parse_time
    out = {}
    known = ', '.join(names_of(firsts)) + ' / ' + ', '.join(names_of(seconds))
    for bit in re.split(r'[;,]\s*(?=[^=;,]*=)', str(text or '')):
        if not bit.strip():
            continue
        ends = bit.split('=')
        if len(ends) != 2:
            die(f'--same "{bit.strip()}": write it as "{firsts[-1]["name"]} 0:42 = {seconds[0]["name"]} 10:12"')
        got = {}
        for side, end in enumerate(ends):
            m = re.fullmatch(r'\s*(.*?)\s*([\d:.]+)\s*', end)
            if not m:
                die(f'--same: "{end.strip()}" has no time at its end (as in "{firsts[-1]["name"]} 0:42")')
            at = which(m.group(1), firsts, seconds, people) if m.group(1) else (side, 0) if len((firsts, seconds)[side]) == 1 else None
            if at is None:
                die(f'--same: which file is "{m.group(1) or end.strip()}"? Name it as it is called: {known}')
            got[at[0]] = (at[1], parse_time(m.group(2)))
        if len(got) != 2:
            die('--same: one moment of the first side and one of the second (the camera = the screen)')
        out.setdefault((got[0][0], got[1][0]), []).append((got[0][1], got[1][1]))
    return {k: sorted(v) for k, v in out.items()}


# ---------------------------------------------------------------- lining up

def line_up(firsts, seconds, fps, same, room, kept=None, quiet=False):
    """`lineup.everything` over files, with what earlier runs found (kept: alongside/lineup.json as it was). -> (its result, the Ears of both
    sides, the same file anew)"""
    kept = kept or {}
    facts, pairs = dict(kept.get('silent') or {}), dict(kept.get('pairs') or {})
    keys = [[file_key(s) for s in files] for files in (firsts, seconds)]
    ears = [[room.ear(s, facts.get(k)) for s, k in zip(files, ks)] for files, ks in zip((firsts, seconds), keys)]

    def key(i, j):
        return f'{keys[0][i]} + {keys[1][j]}' + ''.join(f' {a:.2f}={b:.2f}' for a, b in same.get((i, j)) or [])
    known = {(i, j): pairs[key(i, j)] for i in range(len(firsts)) for j in range(len(seconds)) if key(i, j) in pairs}
    known.update({('few', i, j): pairs['few ' + key(i, j)] for i in range(len(firsts)) for j in range(len(seconds)) if 'few ' + key(i, j) in pairs})
    new = [(i, j) for j in range(len(seconds)) for i in range(len(firsts)) if (i, j) not in known]
    for n, (i, j) in enumerate(new, 1):
        if not quiet:
            print(f"-> looking for {seconds[j]['name']} in {firsts[i]['name']}, by the sound ({n} of {len(new)}) ...", flush=True)
        known[i, j] = plain(lineup.pair_of(ears[0][i], ears[1][j], float(fps), same.get((i, j)) or ()))
        pairs[key(i, j)] = known[i, j]
    got = plain(lineup.everything(*ears, float(fps), names=(names_of(firsts), names_of(seconds)), known=known))
    pairs.update({'few ' + key(*k[1:]): plain(v) for k, v in known.items() if k[0] == 'few'})
    for side, ks in zip(ears, keys):
        facts.update({k: bool(e.silent) for e, k in zip(side, ks)})
    return got, ears, {'silent': facts, 'pairs': pairs}


def plain(x):
    """The numbers as JSON keeps them."""
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x.item() if isinstance(x, np.generic) else x


def loudness_of_both(ears, rows):
    """`alongside.microphones` over all stretches together, and how much louder the first side is ("even_db"): whose sound the video plays is
    decided once, so the voice doesn't change in the middle."""
    a, b = [], []
    for s in rows:
        x, y = ears[0][s['first']].db, ears[1][s['second']].db
        t = np.arange(int(np.ceil(s['from'] * 20)), min(len(x), int(s['to'] * 20)))
        at = np.round(((t + 0.5) * 0.05 - s['shift']) * s['speed'] / 0.05 - 0.5).astype(int)
        ok = (at >= 0) & (at < len(y))
        a.append(x[t[ok]])
        b.append(y[at[ok]])
    a, b = (np.concatenate(v) if v else np.zeros(0) for v in (a, b))
    even = float(np.clip(np.percentile(a, 95) - np.percentile(b, 95), -20, 20)) if len(a) else 0.0
    return {**alongside.two_levels(a, b), 'even_db': round(even, 2)}


# ---------------------------------------------------------------- the sound of the video

def voices(pdir, tog, whose):
    """alongside/together-<n>.wav for every file of the first side, as long as that file: the sound of the video there. Where the chosen
    microphone wasn't running the other one plays, as loud, with a soft change. whose == 'first': its own sound is enough. -> [path or None]"""
    import soundfile as sf
    d = Path(pdir) / 'alongside'
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob('together*.wav'):
        f.unlink(missing_ok=True)
    if whose == 'first':
        return [None] * len(tog['firsts'])
    sr, step, piece = 48000, 960, 48000 * 60
    even, out = float((tog.get('mics') or {}).get('even_db') or 0.0), []
    for n, main in enumerate(tog['firsts']):
        rows = [s for s in tog['map'] if s['first'] == n]
        total = int(round(float(main.get('file_duration') or main['duration']) * sr))
        tmps = {j: d / f'second-{j}.pcm' for j in {s['second'] for s in rows}}
        mine = alongside.on_disk(main['path'], main.get('mic_track'), d / 'first.pcm')
        theirs = {j: alongside.on_disk(tog['seconds'][j]['path'], tog['seconds'][j].get('mic_track'), f) for j, f in tmps.items()}

        def first(k, m):
            x = np.zeros(m, np.float32)
            y = np.asarray(mine[k:k + m], np.float32) / 32768
            x[:len(y)] = y
            return x

        def second(k, m):
            """(its sound, 0 to 1: how much it is there)"""
            x, there, t = np.zeros(m, np.float32), np.zeros(m, np.float32), np.arange(k, k + m) / sr
            for s in rows:
                if s['to'] <= t[0] or s['from'] >= t[-1]:
                    continue
                g = np.clip(np.minimum(t - s['from'], s['to'] - t) / RAMP_S, 0, 1).astype(np.float32)
                x += alongside.in_time(theirs[s['second']], s, k, m, sr) * g
                there = np.maximum(there, g)
            return x, there
        try:
            w = None
            if whose == 'both':                         # who talks is heard from their own (as in `make_voice`), where both run
                e = [[], [], []]
                for k in range(0, total, piece):
                    m = min(piece, total - k) // step * step
                    if not m:
                        break
                    x, there = second(k, m)
                    for v, y in zip(e, (first(k, m), x)):
                        v.append(10 * np.log10(np.mean(y.reshape(-1, step) ** 2, axis=1) + 1e-9))
                    e[2].append(there.reshape(-1, step).min(axis=1))
                e = [np.concatenate(v) if v else np.zeros(1) for v in e]
                curve = np.hanning(17) / np.hanning(17).sum()
                w = 1 / (1 + np.exp(-np.convolve(e[0] - e[1] - even, curve, 'same') / 1.5))
                w[e[2] < 1] = 1.0
            path = d / f'together-{n + 1}.wav'
            tmp = path.with_name(f'together-{n + 1}.tmp.wav')
            with sf.SoundFile(str(tmp), 'w', samplerate=sr, channels=1, subtype='PCM_16') as f:
                for k in range(0, total, piece):
                    m = min(piece, total - k)
                    x, there = second(k, m)
                    if w is None:
                        x = x + first(k, m) * (1 - there) * 10 ** (-even / 20)
                    else:
                        g = np.interp(np.arange(k, k + m) / step - 0.5, np.arange(len(w)), w)
                        x = first(k, m) * 10 ** (-alongside.DUCK_DB * (1 - g) / 20) + x * 10 ** ((even - alongside.DUCK_DB * g) / 20)
                    f.write(np.clip(x, -1.0, 1.0))
            replace_file(tmp, path)
            out.append(str(path.resolve()))
        finally:
            del mine, theirs
            for f in (d / 'first.pcm', *tmps.values()):
                f.unlink(missing_ok=True)
    return out


# ---------------------------------------------------------------- the project

def parts(tog, sounds, before=None):
    """The project's sources: every file of the first side in its order. before: the sources as they are, when only the sound is another one
    (what he moved stays where he moved it)."""
    from .move import with_offsets
    rows = []
    if before is not None:
        own = {s['path']: x for s, x in zip(tog['firsts'], sounds)}
        return [{**{k: v for k, v in s.items() if k != 'sound'}, **({'sound': own[s['path']]} if own.get(s['path']) else {})} for s in before]
    for main, own in zip(tog['firsts'], sounds):
        rows.append({**{k: v for k, v in main.items() if k not in ('sound', 'offset')}, **({'sound': own} if own else {})})
    return with_offsets(rows)


def settle(pdir, firsts, seconds, got, mics, how, quiet=False):
    """Keeps what was found and makes the project from it. how: his choices {'kind', 'names', 'sound', 'same', 'left_out', 'by_itself',
    'asked'}. -> True when its parts or its sound are others than before (a transcript is then made again)."""
    from .ingest import write_audio16k
    pdir = Path(pdir)
    pj = load_json(pdir / 'project.json') or die('no such project')
    tog = {'kind': how['kind'], 'second': seconds[0], 'seconds': seconds, 'names': how.get('names'), 'firsts': firsts, 'map': got['map'],
           'pauses': got['pauses'], 'open': open_files(got, firsts, seconds, how), 'mics': mics,
           **{k: how[k] for k in ('same', 'left_out', 'by_itself', 'asked') if how.get(k)}}
    whose = how.get('sound') or whose_sound(tog)
    if whose != 'first' and not any(s.get('audio_tracks') for s in seconds):
        die('the second recording has no sound: --sound first')
    asked = (how.get('asked') or [[], []])[1]
    tog['seconds'] = [alongside.steady(pdir, s, f"-{asked.index(s['path']) + 1}" if len(asked) > 1 and s['path'] in asked else '') for s in seconds]
    tog.update(second=tog['seconds'][0], sound=whose, his_sound=bool(how.get('sound')))
    if not quiet:
        say_sound(tog, bool(how.get('sound')))
    old = [part_key(s) for s in pj['sources']]
    was = [(s['path'], s.get('sound')) for s in pj['sources']]
    past = pj.get('together') or {}
    same = [past.get('map'), *([s['path'] for s in past.get(k) or []] for k in ('firsts', 'seconds'))] == [
        tog['map'], *([s['path'] for s in tog[k]] for k in ('firsts', 'seconds'))]
    sources = parts(tog, voices(pdir, tog, whose), pj['sources'] if same else None)
    now = [part_key(s) for s in sources]
    changes = {'together': tog, 'genre': tog['kind'], 'gaming': False, 'sources': sources,
               'duration': round(sum(float(s['duration']) for s in sources), 3)}
    if tog['kind'] == 'tutorial' and pj['width'] < pj['height'] and seconds[0]['width'] > seconds[0]['height']:
        changes.update(width=seconds[0]['width'], height=seconds[0]['height'])
    update_project(pdir, changes)
    write_audio16k(sources, pdir / 'audio16k.wav')
    aside(pdir, old != now)
    return old != now or was != [(s['path'], s.get('sound')) for s in sources] or (tog['sound'], tog['mics']) != (
        (pj.get('together') or {}).get('sound'), (pj.get('together') or {}).get('mics')) and whose != 'first'


def part_key(s):
    return s['path'], round(float(s.get('in') or 0.0), 3), round(float(s['duration']), 3), s.get('side')


def aside(pdir, moved):
    """A cut made for other parts no longer fits: kept, not used."""
    f = Path(pdir) / 'cut.json'
    if moved and f.exists():
        to = f.with_name(f"cut.before-pair-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json")
        replace_file(f, to)
        print(f'   ! the parts of the recording changed, so the cut made before no longer fits: it is kept as {to.name}')


def whose_sound(tog):
    if tog['kind'] == 'podcast' and tog['mics'].get('apart_db', 0) >= alongside.FAR_DB:
        return 'both'
    return 'second' if tog['mics'].get('second_db', 0) >= tog['mics'].get('first_db', 0) + alongside.BETTER_DB else 'first'


def say_sound(tog, chosen):
    a, b = alongside.names_of(tog)
    say = {'first': f"{a}'s", 'second': f"{b}'s: the voice is clearer there" if not chosen else f"{b}'s",
           'both': 'both microphones, each person from their own'}[tog['sound']]
    print(f'   the sound of the video: {say}' + ('' if chosen else ' (--sound first|second|both to change it)'))


def open_files(got, firsts, seconds, how):
    """What found no place and has no answer yet: [{'side', 'name', 'path', 'why'}]."""
    own = set(how.get('by_itself') or [])
    out = []
    for o in got['open']:
        s = (firsts if o['side'] == 'first' else seconds)[o['file']]
        if (s.get('copy_of') or s['path']) not in own:
            out.append({'side': o['side'], 'name': s['name'], 'path': s['path'], 'why': o['why']})
    return out


def map_words(tog):
    """What ran beside what, a line for every stretch."""
    out = []
    for s in tog['map']:
        x, y = (alongside.second_at(s, s[k]) for k in ('from', 'to'))
        far = max((abs(c['off_ms']) for c in s['checked']), default=None)
        out.append(f"{tog['firsts'][s['first']]['name']} {own_clock(s['from'])}-{own_clock(s['to'])} = {tog['seconds'][s['second']]['name']} "
                   f"{own_clock(max(0.0, x))}-{own_clock(y)} ({s['how']}" + (f', at most {far:.0f} ms off at its start, middle and end' if far is not None else '')
                   + ')')
    return out


def say_open(pdir, tog):
    """The files without a place, and the ways on."""
    if not tog.get('open'):
        return
    n, name = len(tog['open']), Path(pdir).name
    print(f"\n!! {n} file{'s' if n > 1 else ''} found no place:")
    for o in tog['open']:
        print(f"   {o['name']}: {o['why']}")
    o = tog['open'][0]
    others = tog['seconds'] if o['side'] == 'first' else tog['firsts']
    a, b = (o['name'], others[0]['name']) if o['side'] == 'first' else (others[0]['name'], o['name'])
    print('   Nothing is guessed. ' + ('What is lined up is kept. ' if tog['map'] else '') + 'Ways on:\n'
          f'     one moment that is in both:      python run.py pair {name} --same "{a} 0:42 = {b} 10:12"\n'
          f'     the video without that file:     python run.py pair {name} --leave-out "{o["name"]}"')
    if o['side'] == 'first':
        print(f'     nothing ran beside it, it stays: python run.py pair {name} --by-itself "{o["name"]}"')


def say_order(got, firsts, seconds, extra=''):
    """The files were given in another order than they were recorded: the right one, as a command. Nothing is made."""
    a, b = ([files[k] for k in ks] for files, ks in zip((firsts, seconds), got['order']))

    def command(a, b):
        q = ' '.join
        return f"python run.py pair {q(f'''\"{s['path']}\"''' for s in a)} --with {q(f'''\"{s['path']}\"''' for s in b)}{extra}"
    print('\n!! By their sound, the files were recorded in another order than you gave them: '
          + ', '.join(s['name'] for s in a) + ' with ' + ', '.join(s['name'] for s in b)
          + '.\n   Nothing was changed or made. Is this the right order? Then:\n     ' + command(a, b))
    if [s['path'] for s in a] == [s['path'] for s in firsts] and len(firsts) > 1:
        flip = lineup.right_order([{**s, 'first': s['second'], 'second': s['first'], 'shift': -s['shift']} for s in got['map']], len(seconds), len(firsts))
        if flip and [seconds[k]['path'] for k in flip[0]] == [s['path'] for s in seconds]:       # (one side is the wrong way round: which one?)
            print('   Or is it the first side that is the wrong way round? Then:\n     ' + command([firsts[k] for k in flip[1]], seconds))


# ---------------------------------------------------------------- the command

def start(firsts, seconds, a, kind, names):
    """`pair` with more than one file on a side. -> (project folder, must it be transcribed)"""
    from .common import OUTPUT, clock
    from .ingest import describe, ingest, project_name
    paths = [[str(p) for p in side] for side in (firsts, seconds)]
    old = OUTPUT / project_name(paths[0], a.name)
    pj = load_json(old / 'project.json', {}) or {}
    if ((pj.get('together') or {}).get('asked')) == paths and not a.force:
        print(f'-> project {old.name} already exists with these files')
        clock(project=str(old.resolve()))
        return old, again(old, a, names)
    mine, theirs = [describe(p) for p in paths[0]], [alongside.about(p) for p in paths[1]]
    how = {'kind': kind, 'names': names, 'sound': a.sound, 'asked': paths}
    same = moments(a.same, mine, theirs, names)
    with Room(OUTPUT) as room:
        got, ears, kept = line_up(mine, theirs, rate(mine[0]['fps']), same, room)
        if got['order']:
            say_order(got, mine, theirs, ''.join(f' --{k} {v}' for k, v in (('kind', a.kind), ('name', a.name)) if v))
            raise SystemExit(2)
        mics = loudness_of_both(ears, got['map'])
    pdir = ingest(paths[0], a.name, a.force)
    clock(project=str(pdir.resolve()))
    (pdir / 'alongside').mkdir(parents=True, exist_ok=True)
    save_json(pdir / 'alongside' / 'lineup.json', kept)
    how['same'] = [{'first': mine[i]['path'], 'second': theirs[j]['path'], 'at': [list(m) for m in v]} for (i, j), v in same.items()]
    say_map(got, mine, theirs)
    listen = settle(pdir, mine, theirs, got, mics, how)
    finish(pdir)
    return pdir, listen or not (pdir / 'transcript' / 'words.json').exists()


def say_map(got, firsts, seconds):
    for ln in map_words({'map': got['map'], 'firsts': firsts, 'seconds': seconds}):
        print('   ' + ln)
    for ln in got['told']:
        print('   ! ' + ln)


def finish(pdir):
    """Ends here with the question when a file has no place yet."""
    tog = (load_json(Path(pdir) / 'project.json') or {})['together']
    if tog.get('open'):
        say_open(pdir, tog)
        raise SystemExit(2)


def given(tog, side):
    """The files of a side as they were lined up first (a left-out one is not among them)."""
    return [{**s, 'path': s['copy_of'], 'vfr': True} if s.get('copy_of') else dict(s) for s in (tog['firsts'] if side == 0 else tog['seconds'])]


def again(pdir, a, names=None):
    """`pair <project> ...` for a project in parts: his answer, another sound. -> must it be transcribed again"""
    pdir = Path(pdir)
    pj = load_json(pdir / 'project.json')
    tog = pj['together']
    firsts, seconds = given(tog, 0), given(tog, 1)
    how = {k: tog.get(k) for k in ('kind', 'names', 'same', 'left_out', 'by_itself', 'asked')}
    how['kind'], how['names'] = a.kind or how['kind'], names or how['names']
    how['sound'] = a.sound or (tog['sound'] if tog.get('his_sound') else None)      # (else decided from what is heard now)
    out, own = list(how['left_out'] or []), list(how['by_itself'] or [])
    for text, rows in ((a.leave_out, out), (a.by_itself, own)):
        for name in text or []:
            at = which(name, firsts, seconds, how['names'])
            if at is None:
                die(f'which file is "{name}"? ' + ', '.join(names_of(firsts) + names_of(seconds)))
            rows.append((firsts, seconds)[at[0]][at[1]]['path'])
    firsts, seconds = ([s for s in side if s['path'] not in out] for side in (firsts, seconds))
    if not firsts or not seconds:
        die(f'then only one recording is left. Edit it alone: python run.py pair {pdir.name} --alone')
    new = moments(a.same, firsts, seconds, how['names'])
    kept_same = {(i, j): [tuple(m) for m in x['at']] for x in how['same'] or [] for i, s in enumerate(firsts) for j, t in enumerate(seconds)
                 if (s['path'], t['path']) == (x['first'], x['second'])}
    same = {**kept_same, **new}
    how.update(left_out=list(dict.fromkeys(out)), by_itself=list(dict.fromkeys(own)),
               same=[{'first': firsts[i]['path'], 'second': seconds[j]['path'], 'at': [list(m) for m in v]} for (i, j), v in same.items()])
    f = pdir / 'alongside' / 'lineup.json'
    with Room(pdir) as room:
        got, ears, kept = line_up(firsts, seconds, rate(pj['fps']), same, room, load_json(f, {}))
        if got['order']:
            die('with that, the files come in another order than you gave them: check the moment')
        mics = tog['mics'] if got['map'] == tog['map'] else loudness_of_both(ears, got['map'])
    save_json(f, kept)
    say_map(got, firsts, seconds)
    listen = settle(pdir, firsts, seconds, got, mics, how)
    finish(pdir)
    return listen


def forget(pdir):
    """The first side as a normal video again (`pair <project> --alone`)."""
    from .ingest import write_audio16k
    from .move import with_offsets
    pdir = Path(pdir)
    pj = load_json(pdir / 'project.json')
    tog = pj.pop('together')
    pj.pop('genre', None)
    old = [part_key(s) for s in pj['sources']]
    sources = with_offsets([{k: v for k, v in s.items() if k not in ('sound', 'offset')} for s in tog['firsts']])
    save_json(pdir / 'project.json', {**pj, 'sources': sources, 'duration': round(sum(float(s['duration']) for s in sources), 3)})
    write_audio16k(sources, pdir / 'audio16k.wav')
    aside(pdir, old != [part_key(s) for s in sources])
    return old != [part_key(s) for s in sources]


def show(pdir, tog):
    """How the files are lined up (`pair <project>`)."""
    print(f"-> {Path(pdir).name}: a {tog['kind']}, {', '.join(names_of(tog['firsts']))} with {', '.join(names_of(tog['seconds']))}")
    for ln in map_words(tog):
        print('   ' + ln)
    for p in tog.get('left_out') or []:
        print(f'   left out: {Path(p).name}')
    say_open(pdir, tog)


# ---------------------------------------------------------------- which side is a file on

def sort_out(files):
    """More than two files and no --with: the camera's files (a face) and the screen's (none), in the order given. None when it isn't clear."""
    from .common import probe
    kinds = [alongside.looks_like(f, probe(f)['duration']) for f in files]
    faces, screens = ([f for f, k in zip(files, kinds) if k == want] for want in ('face', 'screen'))
    return (faces, screens) if faces and screens and len(faces) + len(screens) == len(files) else None
