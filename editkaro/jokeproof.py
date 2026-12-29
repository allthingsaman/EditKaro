"""EK-045, the proof: are the new jokes funnier than the old ones? The owner says it, without knowing which is which.

    python run.py fun --proof <folder> --videos <project> <project> ... [--many 15] [--seed 45]      draws moments of finished videos
    python run.py fun --proof <folder> [--to <folder of the clips>]      the next step, whatever it is: the same command again and again
    python run.py fun --proof <folder> --picks "<his picks>"    the result in plain words, when he has chosen

The steps: moments are drawn by a fixed seed among the written jokes of finished videos (nobody picks them); brief.txt tells the writer what happens there, and never
what the old joke was; ideas.json gets three ideas for each; a fresh judge a video takes one (funjokes.py; "none": the next moment of the seed); then both jokes
are built the same way: the same seconds of the clean video, only this one joke in them, the same drawing, the same level of his voice, the same encoding. So nothing
but the joke tells them apart. The page shows them as left and right, by chance. The key is in a file of its own.

The finished videos are only read. Run it with folders of its own (EDITKARO_OUTPUT, EDITKARO_CACHE), so that no trial stands in the library's memory.
"""
import datetime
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

KINDS = ('joke', 'freeze', 'black', 'endcard')      # (a title is mostly no joke)
APART_S = 15.0                  # two moments of one video are this far apart at least
LEAD_S, LEAD = 6.0, (4.0, 8.0)  # the words before the joke: about this many seconds, from the start of something he says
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


def wanted_now(folder):
    """The moments that are in the race: the first `many` that nobody gave up."""
    doc, gone = load_json(Path(folder) / 'moments.json') or die('no moments drawn yet: --videos <project> ...'), set(given_up(folder))
    return [m for m in doc['moments'] if m['name'] not in gone][:doc['many']]


def given_up(folder):
    """The moments for which the judge found nothing funny, twice."""
    out = []
    for m in (load_json(Path(folder) / 'moments.json') or {}).get('moments') or []:
        rows = [r for r in judged_rows(folder, m) if r['id'] == m['name']]
        if rows and rows[-1]['pick'] is None and sum(r['pick'] is None for r in rows) >= 2:
            out.append(m['name'])
    return out


# ---------------------------------------------------------------- what the writer gets

def brief(folder, moments):
    """brief.txt and P1.jpg ...: what happens there, what he says, five pictures. Never the old joke, its kind or its reason."""
    import cv2
    import numpy as np

    from . import funjokes
    folder, L, story = Path(folder), ['MOMENTS FOR NEW JOKES (what stood there before is not told: write as if it were empty)', ''], None
    for m in sorted(moments, key=lambda m: (m['project'], m['t'])):
        v = Video(m['project'])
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
        L += ['', f"{m['name']}  {funjokes.stamp(m['t'])}  the scene: {funjokes.scene_of(v.project, v.words, i)}", f"    before: {' '.join(before)}", f"    after: {' '.join(after)}"]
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


def entry_of(m, idea):
    """The new joke's entry: its words and ideas from the writer, its place from the old one."""
    x = next(x for x in load_json(Path(m['project']) / 'polish.json')['fun'] if str(x.get('id')) == m['old'])
    return {'id': m['name'], 'kind': 'joke', **({'anchor': x['anchor']} if x.get('anchor') else {}), 'after': x.get('after') or 0.0, 'why': 'a new idea for this moment', **idea}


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


def clips(folder, out, ideas, say=print):
    """Every moment twice, and the key. -> the key"""
    folder, out = Path(folder), Path(out)
    doc, moments = load_json(folder / 'moments.json'), wanted_now(folder)
    pick = random.Random(f"{doc['seed']} sides")
    order = pick.sample(moments, len(moments))
    out.mkdir(parents=True, exist_ok=True)
    key = {'day': datetime.date.today().isoformat(), 'moments': {}}
    for n, m in enumerate(order, 1):
        video = Video(m['project'])
        old = video.old()[m['old']][0]
        new, sides = chosen(folder, m, ideas), pick.sample(['old', 'new'], 2)
        both = {'old': old, 'new': new}
        a, b = window(video, [video.job(x) or die(f"{m['name']}: {k} can't be built") for k, x in both.items()])
        work = folder / 'build' / m['name']
        work.mkdir(parents=True, exist_ok=True)
        a = round(int(round(a * float(video.fps))) / float(video.fps), 6)
        frames, row = piece(video, a, b, work / 'base.mov'), {'moment': m['name'], 'video': name_of(video.pdir), 'project': video.pdir.name, 'happens': ideas[m['name']]['happens'], 'a': a, 'b': b}
        for side, what in zip(('left', 'right'), sides):
            row[side] = {'what': what, **build(video, both[what], a, frames, work / 'base.mov', work / side, out / f'{n:02d}-{side}.mp4')}
            shutil.rmtree(work / side, ignore_errors=True)
        (work / 'base.mov').unlink()
        (work / 'base.wav').unlink()
        key['moments'][str(n)] = row
        say(f"   {n} of {len(order)}: {row['project']}, {row['left']['long']} s and {row['right']['long']} s")
    save_json(out / 'key.json', key)
    return key


# ---------------------------------------------------------------- the page

def page(out, key, to):
    """jokes-old-or-new.html: it opens with a double click and needs no program. Nothing in it says which one is new."""
    from .watchpage import OPENS, surface
    out, to = Path(out), Path(to)
    rel = os.path.relpath(out, to.parent).replace('\\', '/')
    rows = [{'n': int(n), 'video': r['video'], 'happens': r['happens']} for n, r in key['moments'].items()]
    links = {k: [name, link.format(folder=str(ROOT).replace('\\', '/'))] for k, (name, link) in OPENS.items()}
    text = (ROOT / 'web' / 'proof' / 'page.html').read_text(encoding='utf-8')
    data = json.dumps({'rows': rows, 'clips': rel, 'folder': out.resolve().as_posix(), 'day': key['day'], 'links': links, 'first': surface()}, ensure_ascii=False).replace('</', '<\\/')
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


def result(out, picks, say=print, remember=True):
    """In plain words, and his clear picks into the list of jokes he liked. -> the counts"""
    from . import funjokes
    key = (load_json(Path(out) / 'key.json') or die(f'{out}: no key.json there'))['moments']
    count, L = {'new': 0, 'old': 0, 'both fine': 0, 'both weak': 0}, []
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
                              kind=j['kind'], design=j.get('design'), project=r['project'], by='old or new, his picks')
    n, clear = sum(count.values()), count['new'] + count['old']
    say(f"{n} of {len(key)} moments: the new joke was better {count['new']} times, the old one {count['old']} times, both fine {count['both fine']}, both weak {count['both weak']}.")
    if clear:
        say(f"Somebody who only guesses finds the new one better at least {count['new']} times of {clear} in {100 * by_chance(count['new'], clear):.0f} of 100 tries" + (
            ': so this is more than luck.' if by_chance(count['new'], clear) <= 0.1 else ': so this can be luck, it proves nothing yet.' if count['new'] > count['old'] else '.'))
    say('The new way of writing jokes stays.' if count['new'] > count['old'] else 'The new ones did not win: change the way again before it stays (the task says so).' if clear else 'No clear picks: nothing decided.')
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
        print(f"-> {len(wanted_now(folder))} moments, {len(order) - len(wanted_now(folder))} wait behind them. Read {folder / 'brief.txt'} and P1.jpg ..., write {folder / 'ideas.json'}: "
              '{"P1": {"happens": "...", "item": "...", "versions": [{"idea": "...", "text": "..."}, ...]}, ...}, then this command again')
        return
    moments, ideas = wanted_now(folder), load_json(folder / 'ideas.json', {}) or {}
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
    if len(wanted_now(folder)) and [m['name'] for m in wanted_now(folder)] != [m['name'] for m in moments]:
        return command(a)                                   # (a moment was given up: the next one of the seed)
    if none := [m['name'] for m in moments if chosen(folder, m, ideas) is None]:
        print(f"-> no idea was funny for {', '.join(none)}: one more try with new ones in {folder / 'ideas.json'}, then this command again")
        return
    if [m for m in moments if chosen(folder, m, ideas) is False]:
        print('\n'.join(to_judge(folder, moments, ideas)))
        return
    out = Path(a.b or folder)
    key = clips(folder, out, ideas)
    print(f"-> {page(out, key, out.parent / 'jokes-old-or-new.html')}\n   the key: {out / 'key.json'}\n   his picks: python run.py fun --proof \"{out.as_posix()}\" --picks \"<what the page gave>\"")
