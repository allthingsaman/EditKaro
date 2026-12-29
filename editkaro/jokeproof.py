"""EK-045, the proof: are the new jokes funnier than the old ones? The owner says it, without knowing which is which.

    python run.py fun --proof <folder> --videos <project> <project> ... [--many 15] [--seed 45]      draws moments of finished videos
    python run.py fun --proof <folder> [--to <folder of the clips>]      the next step, whatever it is: the same command again and again
    python run.py fun --proof <folder> --picks "<his picks>"    the result in plain words, when he has chosen

The steps: moments are drawn by a fixed seed among the written jokes of finished videos (nobody picks them); brief.txt tells the writer what happens there, and never
what the old joke was; ideas.json gets three ideas for each; a fresh judge a video takes one (funjokes.py; "none": the next moment of the seed); then both jokes
are built the same way: the same seconds of the clean video, only this one joke in them, the same drawing, the same level of his voice, the same encoding. So nothing
but the joke tells them apart. The page shows them as left and right, by chance. The key is in a file of its own.

What would make a pair unfair is taken care of: the new joke gets the old one's form (does the video stop, how long, grey or not), because that belongs to the moment and not to
the joke; a chapter's title is no joke and is never drawn; and when both writers found the same joke, the next moment of the seed takes its place.

The finished videos are only read. Run it with folders of its own (EDITKARO_OUTPUT, EDITKARO_CACHE), so that no trial stands in the library's memory.
"""
import datetime
import functools
import hashlib
import html
import json
import math
import os
import random
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

from .common import OUTPUT, ROOT, die, load_json, rate, save_json

KINDS = ('joke', 'freeze', 'black', 'endcard')
STOPS = KINDS[1:]
TITLES = ('title', 'place')      # (a freeze in this design is a chapter's title: no joke)
APART_S = 15.0                  # two moments of one video are this far apart at least
LEAD_S, LEAD = 5.0, (3.5, 6.6)  # the words before the joke: about this many seconds, from the start of something he says
TAIL_S = 1.8                    # and this much after it
BACK = re.compile(r'\b(again|earlier|comes? back|call ?back|running|as before|second time|third|once more|the same (?:joke|freeze|one)|asked|he wanted|his (?:wish|idea))\b', re.I)      # it lives from another moment, or he asked for it
LOSSLESS = ['-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0']
FINAL = ['-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2']
CHOICES = ('left', 'right', 'both fine', 'both weak')
COPIED = ('project.json', 'timeline.json', 'cut.json', 'transcript/words.json', 'transcript/sentences.json')


def name_of(pdir):
    p = load_json(Path(pdir) / 'project.json', {}) or {}
    return p.get('video_name') or p.get('title') or Path(pdir).name


class Video:
    """A finished video, read only."""

    def __init__(self, pdir):
        from . import funjokes
        self.pdir = Path(pdir)
        self.timeline, self.words = load_json(self.pdir / 'timeline.json') or die(f'{pdir}: no timeline.json'), load_json(self.pdir / 'transcript' / 'words.json') or []
        self.project = load_json(self.pdir / 'project.json', {}) or {}
        self.anchor, self.fps, self._old = funjokes.anchors(self.pdir, self.timeline, self.words), rate(self.timeline['fps']), None

    def old(self):
        """{id: (entry, job)} of the finished video's own plan."""
        from . import fun
        if self._old is None:
            plan = load_json(self.pdir / 'polish.json', {}) or {}
            jobs = {j['id']: j for j in fun.resolve(self.pdir, plan, self.timeline, self.anchor, self.words)[0]}
            self._old = {str(x['id']): (x, jobs.get(str(x['id']))) for x in plan.get('fun') or [] if isinstance(x, dict) and x.get('id')}
        return self._old

    def job(self, entry):
        """The entry as it would be built here, or None."""
        from . import fun
        jobs, problems, _ = fun.resolve(self.pdir, {'fun': [entry]}, self.timeline, self.anchor, self.words)
        return jobs[0] if jobs and not problems else None

    def speech(self):
        from .polish import speech_spans
        return speech_spans(self.words, self.timeline, join=0.35)


@functools.lru_cache(maxsize=8)
def video_of(project):
    return Video(project)


# ---------------------------------------------------------------- the moments

def may(video, praised=()):
    """The written jokes of a finished video a new one can be compared with: [(id, clean second)], and why others can't: {reason: how many}."""
    from . import funjokes
    out, no = [], {}

    def leave(why):
        no[why] = no.get(why, 0) + 1
    for i, (x, j) in video.old().items():
        if x.get('kind') not in KINDS or not x.get('text'):
            continue
        if x.get('running'):
            leave('a running joke')
        elif any(funjokes.norm(x['text']) == funjokes.norm(t) for t in praised):
            leave('praised by name')
        elif x.get('design') in TITLES:
            leave('a title, no joke')
        elif BACK.search(str(x.get('why') or '')) or x.get('asked'):
            leave('lives from another moment, or he asked for it')
        elif not j:
            leave('can\'t be built again (its sound is gone)')
        elif j['t'] < LEAD[0] + 1:
            leave('too early in the video')
        else:
            out.append((i, j['t']))
    return out, no


def draw(folder, projects, many=15, seed=45, praised=()):
    """moments.json: the moments in the order the seed gives, the first `many` of them, evenly from each video; the rest waits."""
    folder, pick = Path(folder), random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    rows, said = {}, []
    for p in projects:
        got, no = may(Video(p), praised)
        pick.shuffle(got)
        keep = []
        for i, t in got:                                    # (two jokes of the same ten seconds: the first one drawn)
            if all(abs(t - b) >= APART_S for _, b in keep):
                keep.append((i, t))
        rows[Path(p).as_posix()] = [{'project': Path(p).as_posix(), 'old': i, 't': round(t, 3)} for i, t in keep]
        said.append(f'{Path(p).name}: {len(keep)} moments to draw from; left out: ' + (', '.join(f'{n} {k}' for k, n in no.items()) or 'none'))
    lists, order = [list(v) for v in rows.values()], []
    while any(lists):
        order += [v.pop(0) for v in lists if v]
    for k, m in enumerate(order, 1):
        m['name'] = f'P{k}'
    save_json(folder / 'moments.json', {'seed': seed, 'many': many, 'day': datetime.date.today().isoformat(), 'moments': order, 'said': said})
    return order, said


def why_out(folder, m, ideas):
    """Why a drawn moment is no fair pair, in words ('' = it is one)."""
    from . import funjokes
    old = video_of(m['project']).old()[m['old']][0]
    if old.get('design') in TITLES:
        return 'the old one is a title, no joke'
    rows = [r for r in judged_rows(folder, m) if r['id'] == m['name']]
    if rows and rows[-1]['pick'] is None and sum(r['pick'] is None for r in rows) >= funjokes.TRIES:
        return 'the judge found nothing funny, twice'
    new = chosen(folder, m, ideas) if m['name'] in ideas else None
    if new and funjokes.alike(flat(new['text']), flat(old['text'])) >= funjokes.SAME:
        return 'both writers found the same joke'
    return ''


def race(folder, many=None):
    """(the moments that are in it: the first `many` of the drawn ones that are a fair pair, {name: why another one is out})"""
    folder = Path(folder)
    doc, ideas = load_json(folder / 'moments.json') or die('no moments drawn yet: --videos <project> ...'), load_json(folder / 'ideas.json', {}) or {}
    inside, out = [], {}
    for m in doc['moments']:
        if len(inside) >= (many or doc['many']):
            break
        if why := why_out(folder, m, ideas):
            out[m['name']] = why
        else:
            inside.append(m)
    return inside, out


def wanted_now(folder, many=None):
    return race(folder, many)[0]


# ---------------------------------------------------------------- what the writer gets

def brief(folder, moments):
    """brief.txt and P1.jpg ...: what happens there, what he says, whether the video stops for it, five pictures. Never the old joke, its design or its reason."""
    import cv2
    import numpy as np

    from . import funjokes
    folder, L, story = Path(folder), ['MOMENTS FOR NEW JOKES (what stood there before is not told: write as if it were empty)', ''], None
    for m in sorted(moments, key=lambda m: (m['project'], m['t'])):
        v = video_of(m['project'])
        job = v.old()[m['old']][1]
        if m['project'] != story:
            story, s = m['project'], v.project.get('stream') or {}
            L += ['', f'=== {name_of(v.pdir)} ({Path(m["project"]).name})', f'THE VIDEO: {s.get("story") or ""}', 'ITS SCENES: ' + ' / '.join(str(x.get('what') or '') for x in s.get('scenes') or [])]
        i = max((k for k, w in enumerate(v.words) if (a := funjokes_span(v, w)) is not None and a <= m['t']), default=-1)
        old = (funjokes.BEFORE_S, funjokes.AFTER_S, funjokes.BEFORE_W, funjokes.AFTER_W)
        try:
            funjokes.BEFORE_S, funjokes.AFTER_S, funjokes.BEFORE_W, funjokes.AFTER_W = 30.0, 14.0, 90, 40
            before, after = funjokes.around(v.words, v.timeline, m['t'])
        finally:
            funjokes.BEFORE_S, funjokes.AFTER_S, funjokes.BEFORE_W, funjokes.AFTER_W = old
        L += ['', f"{m['name']}  {funjokes.stamp(m['t'])}  the scene: {funjokes.scene_of(v.project, v.words, i)}", f"    before: {' '.join(before)}", f"    after: {' '.join(after)}",
              '    the form: ' + (f"the video stops here for it, about {job['s']:.1f} seconds" if job['stop'] else 'the game runs on behind it')]
        pics = []
        for dt in (-6.0, -3.0, -1.0, -0.05, 2.0):
            img = funjokes.still(v.pdir, v.timeline, min(max(0.0, m['t'] + dt), float(v.timeline['duration']) - 0.05))
            pics.append(cv2.resize(img if img is not None else np.zeros((9, 16, 3), np.uint8), (640, 360), interpolation=cv2.INTER_AREA))
        pics.append(np.zeros((360, 640, 3), np.uint8))
        page = np.concatenate([np.concatenate(pics[:3], 1), np.concatenate(pics[3:], 1)], 0)
        cv2.imencode('.jpg', cv2.cvtColor(page, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tofile(folder / f"{m['name']}.jpg")
    (folder / 'brief.txt').write_text('\n'.join(L) + '\n', encoding='utf-8')


def funjokes_span(v, w):
    from .polish import word_span
    return word_span(v.timeline, w)[0]


# ---------------------------------------------------------------- the judge, a video at a time

def copy_of(m):
    return OUTPUT / Path(m['project']).name


def judged_rows(folder, m):
    from . import funjokes
    return funjokes.memory(copy_of(m))


def form(old, job, idea):
    """What belongs to the moment and not to the joke: whether the video stops for it, how long, grey or not. An idea that says it itself keeps its own."""
    from .jokes import DESIGNS
    kind = idea.get('kind') or (old['kind'] if old['kind'] in STOPS else 'joke')
    out = {'kind': kind}
    if kind == 'freeze' and old['kind'] == 'freeze':
        out['grey'] = old.get('grey', True)
    if kind != 'joke' and old['kind'] in STOPS:
        out['s'] = max(float(job['s']), DESIGNS.get(idea.get('design'), {}).get('s') or 0.0)      # (long enough for the thing it is drawn as)
    return {**out, **idea}


def entry_of(m, idea):
    """The new joke's entry: its words and ideas from the writer, its place and its form from the old one."""
    old, job = video_of(m['project']).old()[m['old']]
    here = {'id': m['name'], **({'anchor': old['anchor']} if old.get('anchor') else {}), 'after': old.get('after') or 0.0, 'why': 'a new idea for this moment'}
    if idea.get('versions'):
        whole = {k: v for k, v in idea.items() if k != 'versions'}
        return {**here, 'kind': form(old, job, whole)['kind'], **whole, 'versions': [form(old, job, {**({'kind': whole['kind']} if whole.get('kind') else {}), **v}) for v in idea['versions']]}
    return {**here, **form(old, job, idea)}


def to_judge(folder, moments, ideas):
    """A copy of each video's plan with only these moments in it, and the judge's input for it. -> [what to say]"""
    from . import funjokes
    if OUTPUT == ROOT / 'output':
        die('the proof needs an output folder of its own (EDITKARO_OUTPUT): the finished videos are only read')
    said = []
    for p in dict.fromkeys(m['project'] for m in moments):
        mine, to = [m for m in moments if m['project'] == p], OUTPUT / Path(p).name
        for f in (*COPIED, *(f'game/{x.name}' for x in (Path(p) / 'game').glob('*.json'))):
            if (Path(p) / f).exists() and not (to / f).exists():
                (to / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path(p) / f, to / f)
        if not (to / 'clean.mp4').exists():
            try:
                os.link(Path(p) / 'clean.mp4', to / 'clean.mp4')       # (a second name for the same file, for the judge's pictures)
            except OSError:
                shutil.copy2(Path(p) / 'clean.mp4', to / 'clean.mp4')
        save_json(to / 'polish.json', {'fun': [entry_of(m, ideas[m['name']]) for m in mine]})
        if line := funjokes.ask(to):
            said.append(f'{Path(p).name}: {line}')
    return said


# ---------------------------------------------------------------- both jokes, built the same way

def window(video, jobs):
    """(from, to) in clean seconds: the same for both jokes."""
    total, t0, t1 = float(video.timeline['duration']), min(j['t'] for j in jobs), max(j['t'] + (0.0 if j['stop'] else j['s']) for j in jobs)
    starts = [a for a, _ in video.speech() if t0 - LEAD[1] <= a <= t0 - LEAD[0]]
    a = min(starts, key=lambda s: abs(t0 - LEAD_S - s)) - 0.15 if starts else t0 - LEAD_S
    if any(j['kind'] == 'endcard' for j in jobs):
        return max(0.0, a), total
    b = t1 + TAIL_S
    for j in jobs:                                          # (a design that shows a piece of the game some seconds from the joke: it has to be in the clip)
        if isinstance(p := (j.get('data') or {}).get('picture'), dict):
            a, b = min(a, j['t'] + float(p.get('at') or 0.0) - 0.3), max(b, j['t'] + float(p.get('at') or 0.0) + 0.3)
    b = next((e + 0.1 for s, e in video.speech() if s < b < e and e - b < 1.0), b)      # (not in the middle of a word)
    return max(0.0, a), min(total, b)


def piece(video, a, b, out):
    """These seconds of the clean video, nothing lost: the picture (out) and the sound beside it (.wav). -> how many frames"""
    from .common import ffmpeg
    f0, n = int(round(a * float(video.fps))), int(round((b - a) * float(video.fps)))
    at, long = f'{f0 / float(video.fps):.6f}', f'{n / float(video.fps):.6f}'
    ffmpeg('-ss', at, '-i', video.pdir / 'clean.mp4', '-map', '0:v:0', '-frames:v', str(n), *LOSSLESS, '-pix_fmt', 'yuv420p', out)
    ffmpeg('-ss', at, '-i', video.pdir / 'clean.mp4', '-map', '0:a:0', '-t', long, '-ar', '48000', '-c:a', 'pcm_s16le', Path(out).with_suffix('.wav'))
    return n


def build(video, entry, a, n, base, work, out):
    """The clip: `base` with this one joke in it. -> its job"""
    from . import fun, preview
    from .common import ffmpeg
    from .polish import speech_spans, word_span, write_sfx
    job, fps, t = video.job(entry) or die(f"{entry['id']}: it can't be built"), video.fps, video.timeline
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    total, words = float(Fraction(n) / fps), []
    for w in video.words:
        x, y = word_span(t, w)
        words.append({**w, 's': x - a, 'e': y - a} if x is not None and x >= a and y <= a + total else {**w, 's': -9.0, 'e': -8.9})      # (outside: as if it were cut out)
    whole = {'src_in': 0.0, 'src_out': total, 'rec_f': 0, 'len_f': n, 'rec_in': 0.0, 'rec_range': [0.0, total], 'media': 'm1'}
    tl = {'fps': t['fps'], 'width': t['width'], 'height': t['height'], 'frames': n, 'duration': total, 'gaming': t.get('gaming') or {'webcam': None}, 'markers': [], 'zooms': [],
          'media': {'m1': {'path': str(base), 'fps': t['fps'], 'duration': total, 'width': t['width'], 'height': t['height']}}, 'tracks': {k: [] for k in ('V2', 'V3', 'V4', 'V5', 'V6', 'A2', 'A3')} | {'V1': [dict(whole)], 'A1': [dict(whole)]}}
    at, report = max(0.0, job['t'] - a), []

    def frame(s):
        return int(round(float(s) * float(fps)))

    def media(mid, path, kind, **more):
        tl['media'][mid] = {'path': str(Path(path).resolve()), 'kind': kind, 'edit_copy': None, **more}
    here = {**entry, 'after': 0.0, **({} if entry['kind'] == 'endcard' else {'anchor': {'line': 'L1'}})}
    sounds = fun.lay(work, {'fun': [here]}, tl, lambda _: {'words': [0, 0], 't': at, 't_word_end': at, 't_end': at}, media, frame, report, words)
    if any(r.startswith('!') for r in report) or not (tl.get('stops') or tl['tracks']['V6']):
        die(f"{entry['id']}: " + '; '.join(report))
    speech = speech_spans(words, tl)
    chains, ins = ['[0:a]aresample=48000,aformat=channel_layouts=stereo[a0]'], ['-i', Path(base).with_suffix('.wav')]
    for k, cue in enumerate(sounds, 1):
        ins += ['-i', write_sfx({**cue}, work / f'sound-{k}.wav', speech)]
        ms = int(round(cue['start'] * 1000))
        chains.append(f'[{k}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{k}]')
    # his voice at the very same level in both, whatever sound the joke has (evened one by one, the louder joke would give itself away)
    ffmpeg(*ins, '-filter_complex', ';'.join(chains) + ';' + ''.join(f'[a{k}]' for k in range(len(sounds) + 1)) + f'amix=inputs={len(sounds) + 1}:normalize=0:duration=first,alimiter=limit=0.89:level=disabled[out]',
           '-map', '[out]', '-t', f'{total:.6f}', '-c:a', 'pcm_s16le', work / 'sound.wav')
    ovs, src = preview.overlays(tl, work), base
    if ovs:
        src = preview._overlaid(base, tl, ovs, LOSSLESS, work, True)
    ffmpeg('-i', src, '-i', work / 'sound.wav', '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy', work / 'both.mov')
    film = preview.add_stops(work / 'both.mov', tl, LOSSLESS, work)
    long = float(Fraction(n + sum(s['len_f'] for s in tl.get('stops') or [])) / fps)
    ffmpeg('-i', film, '-map', '0:v:0', '-map', '0:a:0', '-map_metadata', '-1', '-af', f'afade=t=in:d=0.08,afade=t=out:st={long - 0.15:.3f}:d=0.15', '-t', f'{long:.6f}', *FINAL, '-movflags', '+faststart', out)
    return {**{k: job.get(k) for k in ('kind', 't', 's', 'stop', 'text', 'item', 'design')}, 'long': round(long, 2), 'at': round(at, 2)}


def chosen(folder, m, ideas):
    """The new joke the judge took for this moment, as an entry; None = none, False = not judged yet."""
    from . import funjokes
    x = entry_of(m, ideas[m['name']])
    k = funjokes.judged(judged_rows(folder, m), x)
    return k if k is None or k is False else funjokes.as_one(x, k)


def clips(folder, out, ideas, many=None, say=print):
    """Every moment twice, and the key. What was built before is taken again (<folder>/clips). -> the key"""
    folder, out = Path(folder), Path(out)
    doc, (moments, left) = load_json(folder / 'moments.json'), race(folder, many)
    pick, store = random.Random(f"{doc['seed']} sides"), folder / 'clips'
    order = pick.sample(moments, len(moments))
    out.mkdir(parents=True, exist_ok=True)
    store.mkdir(exist_ok=True)
    key, stamp = {'day': datetime.date.today().isoformat(), 'left_out': left, 'moments': {}}, None
    for n, m in enumerate(order, 1):
        video = video_of(m['project'])
        both, sides = {'old': video.old()[m['old']][0], 'new': chosen(folder, m, ideas)}, pick.sample(['old', 'new'], 2)
        a, b = window(video, [video.job(x) or die(f"{m['name']}: {k} can't be built") for k, x in both.items()])
        a = round(int(round(a * float(video.fps))) / float(video.fps), 6)
        row = {'moment': m['name'], 'video': name_of(video.pdir), 'project': video.pdir.name, 'happens': ideas[m['name']]['happens'], 'a': a, 'b': b}
        files = {k: store / f"{m['name']}-{hashlib.md5(json.dumps([x, a, b], sort_keys=True, default=str).encode()).hexdigest()[:10]}.mp4" for k, x in both.items()}
        if not all(f.exists() and f.with_suffix('.json').exists() for f in files.values()):
            work = folder / 'build' / m['name']
            work.mkdir(parents=True, exist_ok=True)
            frames = piece(video, a, b, work / 'base.mov')
            for what, f in files.items():
                if not (f.exists() and f.with_suffix('.json').exists()):
                    save_json(f.with_suffix('.json'), build(video, both[what], a, frames, work / 'base.mov', work / 'one', f))
            shutil.rmtree(folder / 'build', ignore_errors=True)
        for side, what in zip(('left', 'right'), sides):
            row[side] = {'what': what, **load_json(files[what].with_suffix('.json'))}
            shutil.copyfile(files[what], out / f'{n:02d}-{side}.mp4')
        key['moments'][str(n)] = row
        say(f"   {n} of {len(order)}: {row['project']}, {row['left']['long']} s and {row['right']['long']} s", flush=True)
    for f in out.glob('*-*.mp4'):                           # (the times of the files tell nothing either, and no clip of an earlier page stays)
        if f.stem[:2].isdigit() and int(f.stem[:2]) > len(order):
            f.unlink()
            continue
        stamp = stamp or f.stat().st_mtime
        os.utime(f, (stamp, stamp))
    save_json(out / 'key.json', key)
    return key


# ---------------------------------------------------------------- the page

def page(out, key, to):
    """jokes-old-or-new.html: it opens with a double click and needs no program. Nothing in it says which one is new."""
    from .watchpage import LINK_MAX, OPENS, links, surface
    out, to = Path(out), Path(to)
    rel = os.path.relpath(out, to.parent).replace('\\', '/')
    rows = [{'n': int(n), 'video': r['video'], 'happens': r['happens']} for n, r in key['moments'].items()]
    text = (ROOT / 'web' / 'proof' / 'page.html').read_text(encoding='utf-8')
    data = json.dumps({'rows': rows, 'clips': rel, 'folder': out.resolve().as_posix(), 'day': key['day'], 'links': {k: [OPENS[k][0], v] for k, v in links().items()}, 'first': surface(), 'max': LINK_MAX}, ensure_ascii=False).replace('</', '<\\/')
    to.write_text(text.replace('/*DATA*/null', data).replace('<!--COUNT-->', html.escape(str(len(rows)))), encoding='utf-8')
    return to


# ---------------------------------------------------------------- what he chose

PICK = re.compile(r'(?:^|[\n,;])\s*(\d{1,2})\s*[:.)]?\s*(left|right|both fine|both weak)\b(?:\s*:\s*([^\n]*))?', re.I)


def picks_of(text):
    """His picks out of the text the page makes: {n: (choice, his words)}"""
    return {int(n): (c.lower(), (w or '').strip().strip('"').strip()) for n, c, w in PICK.findall(text)}


def by_chance(wins, of):
    """How often somebody who only guesses would find the new one better at least this often."""
    return sum(math.comb(of, k) for k in range(wins, of + 1)) / 2 ** of if of else 1.0


BY = 'old or new, his picks'
ENOUGH = 2 / 3                  # of the moments chosen: before that it is too early to say who won


def forget_picks(key):
    """What an earlier sending of this page's picks put into his list (he may have changed his mind since)."""
    from . import funjokes
    doc, texts = load_json(funjokes.loved_file(), {}) or {}, {funjokes.norm(flat(r[s]['text'])) for r in key.values() for s in ('left', 'right')}
    stay = [r for r in doc.get('jokes') or [] if r.get('by') != BY or funjokes.norm(r['text']) not in texts]
    if len(stay) != len(doc.get('jokes') or []):
        save_json(funjokes.loved_file(), {**doc, 'jokes': stay})


def result(out, picks, say=print, remember=True):
    """In plain words, and his clear picks into the list of jokes he liked. -> the counts"""
    from . import funjokes
    key = (load_json(Path(out) / 'key.json') or die(f'{out}: no key.json there'))['moments']
    count, L = {'new': 0, 'old': 0, 'both fine': 0, 'both weak': 0}, []
    if remember:
        forget_picks(key)
    for n, r in sorted(key.items(), key=lambda x: int(x[0])):
        if int(n) not in picks:
            continue
        c, words = picks[int(n)]
        new, old = (r[s] for s in (('left', 'right') if r['left']['what'] == 'new' else ('right', 'left')))
        what = c if c.startswith('both') else r[c]['what']
        count[what] += 1
        better = {'new': 'the new one', 'old': 'the old one'}.get(what, what)
        L.append(f"  {n}. {r['video']}: {better}. New: \"{flat(new['text'])}\" · old: \"{flat(old['text'])}\"" + (f' · he: "{words}"' if words else ''))
        if remember:                                        # (only what he clearly said: the one he took, and both when both are weak; the other one is not refused)
            for j, liked in ([(r[c], True)] if not c.startswith('both') else [(new, False), (old, False)] if c == 'both weak' else []):
                other = old if j is new else new
                funjokes.keep(flat(j['text']), liked, words or (f"(his pick, without words: better than \"{flat(other['text'])}\")" if liked else '(his pick, without words: both weak)'), moment=r['happens'],
                              kind=j['kind'], design=j.get('design'), project=r['project'], by=BY)
    n, clear = sum(count.values()), count['new'] + count['old']
    say(f"{n} of {len(key)} moments: the new joke was better {count['new']} times, the old one {count['old']} times, both fine {count['both fine']}, both weak {count['both weak']}.")
    if n < ENOUGH * len(key):
        say(f'Too early to say who won: {len(key) - n} moments are not chosen yet. (The page opens at the first of them; send it again when you are done.)')
    elif not clear or count['new'] == count['old']:
        say('Nobody won. ' + ('So the new way of writing jokes is no better yet: change it again (the task says so).' if clear else 'No clear picks: nothing decided.'))
    else:
        won = 'new' if count['new'] > count['old'] else 'old'
        luck = by_chance(count[won], clear)
        say(('The new way of writing jokes won: it stays.' if won == 'new' else 'The old jokes won: change the new way again before it stays (the task says so).')
            + f" Somebody who only guesses gets {count[won]} or more of {clear} in {'less than 1' if luck < 0.005 else f'{100 * luck:.0f}'} of 100 tries: " + ('so this is more than luck.' if luck <= 0.1 else 'so it can still be luck.'))
    for x in L:
        say(x)
    return count


def flat(text):
    return ' '.join(str(text or '').replace('|', ' ').split())


# ---------------------------------------------------------------- the command

def command(a):
    folder = Path(a.proof)
    if a.picks:
        text = Path(a.picks).read_text(encoding='utf-8') if len(a.picks) < 250 and Path(a.picks).is_file() else a.picks
        picks = picks_of(text) or die('no picks in that: "1 left", "2 right", "3 both fine", "4 both weak", one in a line')
        save_json(folder / 'picks.json', {str(k): v for k, v in picks.items()})
        result(folder, picks)
        return
    if a.videos:
        from . import funjokes
        order, said = draw(folder, a.videos, a.many or 15, a.seed or 45, [r['text'] for r in funjokes.loved() if r['liked']])
        print('\n'.join(said))
        brief(folder, wanted_now(folder))
        inside = wanted_now(folder)
        print(f"-> {len(inside)} moments, {len(order) - len(inside)} wait behind them. Read {folder / 'brief.txt'} and P1.jpg ..., write {folder / 'ideas.json'}: "
              '{"P1": {"happens": "...", "item": "...", "versions": [{"idea": "...", "text": "..."}, ...]}, ...}, then this command again')
        return
    (moments, left), ideas = race(folder, a.many), load_json(folder / 'ideas.json', {}) or {}
    for k, why in left.items():
        print(f'   {k} is out: {why}')
    if need := [m for m in moments if m['name'] not in ideas]:
        brief(folder, need)
        print(f"-> ideas are missing for {', '.join(m['name'] for m in need)}: {folder / 'brief.txt'}")
        return
    from . import funjokes
    for p in dict.fromkeys(m['project'] for m in moments):
        to = OUTPUT / Path(p).name
        if (funjokes.folder(to) / 'judge.json').exists() and (funjokes.folder(to) / 'asked.json').exists():
            print(f'{to.name}:')
            funjokes.take(to)
    if [m['name'] for m in wanted_now(folder, a.many)] != [m['name'] for m in moments]:
        return command(a)                                   # (a moment is out now: the next one of the seed)
    if none := [m['name'] for m in moments if chosen(folder, m, ideas) is None]:
        print(f"-> no idea was funny for {', '.join(none)}: one more try with new ones in {folder / 'ideas.json'}, then this command again")
        return
    if [m for m in moments if chosen(folder, m, ideas) is False]:
        print('\n'.join(to_judge(folder, moments, ideas)))
        return
    out = Path(a.b or folder)
    key = clips(folder, out, ideas, a.many)
    print(f"-> {page(out, key, out.parent / 'jokes-old-or-new.html')}\n   the key: {out / 'key.json'}\n   his picks: python run.py fun --proof \"{out.as_posix()}\" --picks \"<what the page gave>\"")
