"""SH-004 phase 2: what the viewers of your own videos did, laid over your edit: which moments they watched again, and where they left.

    python run.py viewers                         your long videos on YouTube: which have enough viewers already, and what several of them say together
    python run.py viewers <project>               one video: the opening, the three best and the three weakest moments, scene by scene
    python run.py viewers <project> --comments    ... and the comments that name a time (for Claude to read; no names, nothing of them is kept)
    python run.py viewers <project> --post 81     this video is PostKaro's post 81 (when it can't tell by itself)

PostKaro reads YouTube's own curve 3, 7 and 28 days after the upload (`stats --json --curves`): 100 points over the video, each the END of its
hundredth: how many are still watching there (over 1: people went back), how many stopped there, how many passed. YouTube gives it only from
about 1,000 real plays on. Until then the honest answer is "too few to tell": it is shown, and nothing is learned.

What a number means (measure()). A video always loses people slowly, so no point is compared with the start, only with the line through the points
just around it (8 to each side, a line that single peaks can't bend). Two questions, two numbers:
- watched again: how much the curve stands above that line;
- left: more people stopped here than around it, or many jumped over it (the curve stands below the line).
Each number is divided by what chance alone does in this very video (the usual wobble of its own curve, and never less than the counts allow). From
CLEAR times that on it is clear; under it the moment is named with "could be chance". The opening is told by itself (how many are left after it,
against other videos of that length on YouTube), the last hundredths not at all: there everybody leaves.

A point is 6 to 9 seconds wide in his videos. A joke shorter than that shares its point with its neighbours: then the scene gets the number, with
everything in it named, never one joke alone.

What is learned (patterns()): for each kind of thing (a meme, a freeze, his large face ...) one number a video: 50 = like any other second of it.
A pattern needs 3 videos that all say the same, clearly more than chance and clearly more than for the other things in them (things are put where it
is funny already). It is offered as one sentence in `learn --rules`; only his yes makes a rule, and only then the next video's editor reads "WHAT YOUR
VIEWERS DID" (lines()). His own words and rules are stronger.

Kept: output/<project>/viewers/ (viewers.json, viewers.md); one row a kind of thing in library.db (the table `viewers`, made with the first curve).
Never who watched or wrote, never a comment's words. Off: settings.json "learn_viewers": false (PostKaro isn't asked, nothing is shown or offered).
"""
import argparse
import datetime
import json
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np

from .common import CACHE, OUTPUT, die, genre_of, load_json, project_dir, save_json, settings

LONG_S = 180                  # PostKaro reads the curve of videos longer than this
SAME_CUT_S = 1.0              # the uploaded video and the finished file: more apart than this is another cut
NEAR, BACK = 8, 5             # points to each side that are "just around it"; points left out at the end
OPENING_S = 30                # the first seconds, where many leave whatever is shown: no moment is judged there, the opening is told as a whole
CLEAR = 3.0                   # so many times what chance does
APART = 2                     # two moments of the list are so many points apart
AFTER_S = 5.0                 # a joke is looked at in its first seconds
VIDEOS = 3                    # a pattern needs so many videos
SPREAD = 28.9                 # how far one number from 0 to 100 lies from 50 by chance alone
MOST_LINES = 5
TABLE = """CREATE TABLE IF NOT EXISTS viewers (
    project TEXT NOT NULL, thing TEXT NOT NULL,      -- meme, freeze, face ... (viewers.THINGS)
    genre TEXT, taken TEXT, plays INTEGER,
    places INTEGER NOT NULL,                         -- so many of them could be told
    back REAL NOT NULL, gone REAL NOT NULL,          -- watched again, left: 0 to 100, 50 = like any other second of this video
    PRIMARY KEY (project, thing)
)"""
THINGS = {                    # one of it, several of it
    'meme': ('a meme that stops the video', 'memes that stop the video'),
    'meme_over': ('a meme over the game', 'memes over the game'),
    'freeze': ('a frozen picture', 'frozen pictures'),
    'black': ('a black card', 'black cards'),
    'joke': ('a written joke', 'written jokes over the game'),
    'words': ('words on the picture', 'words on the picture'),
    'title': ('a title', 'titles'),
    'look': ('a look over the whole picture', 'looks over the whole picture'),
    'music': ('music', 'pieces of music'),
    'face': ('your large face', 'moments with your large face'),
    'zoom': ('a zoom', 'zooms'),
    'clip': ('a clip or picture', 'clips and pictures'),
    'graphic': ('a moving graphic', 'moving graphics'),
    'effect': ('an effect', 'effects'),
    'plain': ('nothing added', 'stretches with nothing added'),
}


def allowed():
    return settings().get('learn_viewers', True) is not False


def folder(pdir):
    return Path(pdir) / 'viewers'


def doc_of(pdir):
    return load_json(folder(pdir) / 'viewers.json', {}) or {}


def clock(t):
    m, s = divmod(int(t), 60)
    h, m = divmod(m, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'


# ---------------------------------------------------------------- PostKaro

def ask():
    """(PostKaro's live long YouTube videos with their curves, None), or (None, why not). It only reads."""
    from .post import postkaro_app
    app = postkaro_app()
    if not app:
        return None, 'PostKaro is not installed here: it reads the numbers of the videos it posted'
    root = Path(app['path'])
    exe = next((str(p) for p in (root / '.venv/Scripts/python.exe', root / '.venv/bin/python') if p.exists()), sys.executable)
    try:
        r = subprocess.run([exe, '-X', 'utf8', str(root / 'run.py'), 'stats', '--json', '--curves'], capture_output=True, text=True, timeout=120, encoding='utf-8', errors='replace')
        got = json.loads(next(x for x in r.stdout.splitlines() if x.startswith('{')))
    except (OSError, subprocess.SubprocessError, ValueError, StopIteration):
        return None, 'PostKaro gave no numbers (it needs version 0.21 or newer: update it, start it once)'
    return [p for p in got.get('posts') or [] if p.get('platform') == 'youtube' and (p.get('duration') or 0) > LONG_S], None


def curve_of(post):
    """Its newest whole curve (the later one covers everything since the upload), or None."""
    return next((c for c in reversed(post.get('curves') or []) if c.get('points') == 100 and len(c.get('watching') or []) == 100), None)


def length(pdir):
    from .watchpage import duration
    return duration(pdir)


def titles(pdir):
    t = load_json(Path(pdir) / 'final' / 'post-texts.json', {}) or {}
    return {str(x).strip().lower() for x in ((t.get('youtube') or {}).get('title'), (load_json(Path(pdir) / 'project.json', {}) or {}).get('video_name')) if x}


def find(pdir, posts, number=None):
    """(this project's post, None), or (None, why). By the number he gave, by PostKaro's project name, by its title, or by its length alone when exactly
    one video is as long. Another cut than the finished one here gives no answer: every second would be wrong."""
    pdir, s = Path(pdir), length(pdir)
    number = number or doc_of(pdir).get('asked_post')
    if number:
        mine = [p for p in posts if p['post'] == int(number)]
        if not mine:
            return None, f'PostKaro has no long YouTube video number {number} (python run.py viewers lists them)'
    else:
        mine = [p for p in posts if p.get('project') == pdir.name] or [p for p in posts if str(p.get('title') or '').strip().lower() in titles(pdir)]
        mine = mine or [p for p in posts if s and abs(p['duration'] - s) <= SAME_CUT_S / 2]
    if not mine:
        return None, 'PostKaro has not posted this video to YouTube (one uploaded by hand, or from another computer, is not in its list)'
    same = [p for p in mine if s and abs(p['duration'] - s) <= SAME_CUT_S]
    if not same:
        return None, f'the uploaded video is {clock(mine[-1]["duration"])} long, the finished one here {clock(s)}: another cut, so its seconds say nothing about this edit'
    if len(same) > 1 and not (number or any(p.get('project') == pdir.name for p in same)):
        return None, f"{len(same)} uploaded videos could be this one: say which with --post ({', '.join(str(p['post']) for p in same)})"
    return max(same, key=lambda p: ((curve_of(p) or {}).get('plays') or 0, p.get('posted_at') or '')), None


# ---------------------------------------------------------------- the edit: what stands where in the finished video

def _name(it):
    """'JA freeze: Phone baj raha hai' -> 'Phone baj raha hai'"""
    label = re.sub(r'^[A-Z]{1,3}\d*\s+', '', str(it.get('label') or ''))
    name = label.split(': ', 1)[1].strip() if ': ' in label else ''
    return name if ' ' in name else name.replace('-', ' ')      # (a clip of the shelf: its file's name)


def things(timeline):
    """[{'a', 'b' (seconds in the finished video), 'kind', 'name'}], in order. The opening's own ones are left out: it is told as a whole."""
    from .timeline import front_frames, later, rate, stops_of
    if not timeline.get('fps'):
        return []
    fps, out, more = float(rate(timeline['fps'])), [], front_frames(timeline)
    for s in stops_of(timeline, finished=True):
        kind = {'meme': 'meme', 'freeze': 'freeze', 'black': 'black'}.get(s.get('kind'))
        if kind:
            out.append({'a': (s['f'] + more) / fps, 'b': (s['f'] + more + int(s['len_f'])) / fps, 'kind': kind, 'name': _name(s)})
        more += int(s['len_f'])
    fun = {'joke': 'joke', 'meme': 'meme_over', 'words': 'words', 'title': 'title', 'look': 'look', 'bars': 'look'}
    for track, items in (timeline.get('tracks') or {}).items():
        for it in items if track not in ('V1', 'A1', 'A3') else ():
            if it.get('hook') or it.get('rec_f') is None:
                continue
            kind = ('music' if it.get('kind') == 'fun_music' else None if track.startswith('A') or it.get('kind') == 'logo' else
                    'face' if it.get('view') and track == 'V2' else 'zoom' if it.get('view') else 'effect' if it.get('kind') == 'effect' else
                    'words' if it.get('kind') == 'text' else fun.get(it.get('fun'), 'graphic') if it.get('kind') == 'graphic' else 'clip' if track == 'V2' else None)
            if kind:
                a = later(timeline, it['rec_f'] / fps)
                out.append({'a': a, 'b': max(a, later(timeline, (it['rec_f'] + it['len_f']) / fps)), 'kind': kind, 'name': _name(it)})
    return sorted(out, key=lambda x: x['a'])


def scenes(pdir, timeline, seconds):
    """[(from, to, its name)] of the whole finished video: the chapters of its description, else minute by minute."""
    from .post import texts
    marks = []
    try:
        marks = [(float(a), str(name)) for a, name in ((texts(pdir, timeline, seconds)[0] or {}).get('chapters') or [])]
    except Exception:                                        # noqa: BLE001 (texts that no longer fit the edit: then the minutes)
        pass
    if len(marks) < 2:
        marks = [(60.0 * k, f'minute {k + 1}') for k in range(max(1, math.ceil(seconds / 60 - 0.25)))]
    return [(a, b, name) for (a, name), (b, _) in zip(marks, [*marks[1:], (seconds, '')]) if b > a]


def opening_end(timeline, seconds):
    from .timeline import front_frames, rate
    f = front_frames(timeline) if timeline.get('fps') else 0
    return min(f / float(rate(timeline['fps'])) if f else OPENING_S, seconds * 0.15)


# ---------------------------------------------------------------- the numbers

def _around(y, k, lo, hi):
    """(what the points around k would make of it: the line through them that one or two peaks can't bend, the middle of all slopes; how much less exact that is
    than in the middle: near the start or the end the points lie on one side only)."""
    x = np.array([i for i in range(max(lo, k - NEAR), min(hi, k + NEAR + 1)) if abs(i - k) > 1])
    if len(x) < 4:
        return float('nan'), 1.0
    a, b = np.triu_indices(len(x), 1)
    slope = float(np.median((y[x[b]] - y[x[a]]) / (x[b] - x[a])))
    d = x - k
    return float(np.median(y[x] - slope * d)), math.sqrt(1 + 1 / len(x) + d.mean() ** 2 / ((d - d.mean()) ** 2).sum())


def measure(curve, first=5):
    """{'back', 'gone': each point in units of chance (nan: left out), 'more': how far over the line (0.2 = a fifth more), 'stopped', 'usual'}.
    first: the first point that is judged (after the opening)."""
    n = 100
    w = np.maximum(np.asarray(curve['watching'], float), 1e-4)
    seen = np.maximum(np.asarray(curve.get('seen') or w * max(1, curve.get('plays') or 1), float), 1.0)
    stopped = np.asarray(curve.get('stopped') or np.zeros(n), float)
    lo, hi, y = first, n - BACK, np.log(w)
    over, stop_z, usual, less = np.full(n, np.nan), np.zeros(n), np.zeros(n), np.ones(n)
    for k in range(lo, hi):
        line, less[k] = _around(y, k, lo, hi)
        over[k] = y[k] - line
        x = [i for i in range(max(lo, k - NEAR), min(hi, k + NEAR + 1)) if abs(i - k) > 1]
        others = stopped[x].sum()
        usual[k] = others / seen[x].sum() * seen[k]
        stop_z[k] = 2 * (math.sqrt(stopped[k] + 0.375) - math.sqrt(usual[k] + 0.375)) / math.sqrt(1 + usual[k] / max(others, 1.0))      # (counts, also small ones)
    ok = ~np.isnan(over)
    even = over / less
    wobble = 1.4826 * float(np.median(np.abs(even[ok] - np.median(even[ok])))) if ok.any() else 1.0
    z = even / np.maximum(wobble, 1 / np.sqrt(seen))        # (few people: a small bump is one or two of them)
    return {'back': z, 'gone': np.where(ok, np.maximum(stop_z, -z), np.nan), 'more': np.exp(over) - 1, 'stopped': stopped, 'usual': usual, 'stop_z': stop_z, 'seen': seen}


def rank(z):
    """Each point's place among all of this video, 0 to 100 (nan stays)."""
    out, ok = np.full(len(z), np.nan), ~np.isnan(z)
    line = np.sort(z[ok])
    out[ok] = (np.searchsorted(line, z[ok], 'left') + np.searchsorted(line, z[ok], 'right')) / 2 / max(1, len(line)) * 100
    return out


def points_of(it, seconds):
    """The points a thing is looked at in: a short one in the point of its first seconds, a long one in all of its points."""
    wide = seconds / 100
    if it['b'] - it['a'] <= 1.5 * wide:
        return [min(99, int((it['a'] + min(it['b'] - it['a'], AFTER_S) / 2) / wide))]
    return list(range(int(it['a'] / wide), min(99, int((it['b'] - 0.01) / wide)) + 1))


def by_point(got, seconds):
    """({point: the short things in it}, {point: the kinds of the long ones})"""
    short_, long_ = {}, {}
    for it in got:
        ps = points_of(it, seconds)
        if it['b'] - it['a'] <= 1.5 * seconds / 100:
            short_.setdefault(ps[0], []).append(it)
        else:
            for p in ps:
                long_.setdefault(p, []).append(it)
    return short_, long_


def kinds(got, m, seconds):
    """{thing: {'places', 'back', 'gone'}}: how this video's memes, freezes ... stand among all its seconds. A point with two kinds of short things counts
    for neither; one with nothing in it is 'plain'."""
    back, gone, out = rank(m['back']), rank(m['gone']), {}
    short_, long_ = by_point(got, seconds)

    def put(thing, ps):
        ps = [p for p in ps if not np.isnan(back[p])]
        if ps:
            out.setdefault(thing, []).append((float(np.mean(back[ps])), float(np.mean(gone[ps]))))
    for p, some in short_.items():
        if len({x['kind'] for x in some}) == 1:
            put(some[0]['kind'], [p])
    done = set()
    for some in long_.values():
        for it in some:
            if id(it) not in done:
                done.add(id(it))
                put(it['kind'], points_of(it, seconds))
    for p in range(100):
        if p not in short_ and p not in long_:
            put('plain', [p])
    return {k: {'places': len(v), 'back': round(statistics.mean(x[0] for x in v), 1), 'gone': round(statistics.mean(x[1] for x in v), 1)} for k, v in sorted(out.items())}


def best(z, many=3):
    """The highest points, at least APART from each other."""
    out = []
    for k in sorted((k for k in range(len(z)) if not np.isnan(z[k]) and z[k] > 0), key=lambda k: -z[k]):
        if all(abs(k - j) >= APART for j in out):
            out.append(k)
        if len(out) == many:
            break
    return out


def where(k, short_, long_, rows, seconds):
    """What is there, in his words: the one thing by its name, or the scene with everything that shares this point."""
    t = (k + 0.5) * seconds / 100
    scene = next((name for a, b, name in rows if a <= t < b), '')
    here = short_.get(k) or [x for x in long_.get(k) or [] if x['kind'] != 'music'][:1]
    said = [f'{THINGS[x["kind"]][0]}' + (f' ("{x["name"]}")' if x['name'] else '') for x in here]
    if len(said) == 1:
        return said[0] + (f', in "{scene}"' if scene else '')
    if said:
        return f'"{scene}": {len(said)} things so close together that they share a number: ' + ', '.join(said)
    return f'"{scene}", nothing added there'


def _share(x):
    return f'{x:.0%}'.replace('%', ' %')


def read(pdir, post, curve):
    """The whole answer about one video (viewers.json)."""
    pdir = Path(pdir)
    timeline = load_json(pdir / 'timeline.json', {}) or {}
    s, w = float(post['duration']), [float(x) for x in curve['watching']]
    wide, end = s / 100, opening_end(timeline, s)
    first = min(20, math.ceil(max(end, OPENING_S) / wide))   # (the point the opening ends in belongs to it)
    m, got, rows = measure(curve, first), things(timeline), scenes(pdir, timeline, s)
    short_, long_ = by_point(got, s)
    after = min(99, max(0, math.ceil(end / wide) - 1))
    relative = (curve.get('relative') or [None] * 100)[after]

    def row(k, z, say):
        near = [x['a'] for x in short_.get(k) or []]
        return {'t': round(min(near) if near else k * wide, 2), 'z': round(float(z), 1), 'clear': bool(z >= CLEAR), 'what': where(k, short_, long_, rows, s), 'say': say}
    good = [row(k, m['back'][k], f"{_share(m['more'][k])} more people than around it: they went back to it") for k in best(m['back'])]
    weak = []
    for k in best(m['gone']):
        stops = m['stop_z'][k] >= -m['back'][k]
        weak.append(row(k, m['gone'][k], f"{m['stopped'][k]:.0f} of {m['seen'][k]:.0f} stopped watching here, {m['usual'][k]:.0f} is usual" if stops else
                        f"{_share(-m['more'][k])} fewer people than around it: they skipped it"))
    at = lambda t: w[min(99, max(0, int(t / wide)))]        # noqa: E731
    return {'version': 1, 'post': post['post'], 'url': post.get('url'), 'taken': curve.get('taken'), 'age_days': curve.get('age_days'), 'plays': curve.get('plays'), 'seconds': s,
            'opening': {'to': round(end, 1), 'left': round(w[after], 3), 'better_than': round(100 * relative) if relative is not None else None},
            'end': round(w[99 - BACK], 3), 'good': good, 'weak': weak,
            'scenes': [{'a': round(a, 1), 'b': round(b, 1), 'name': name, 'from': round(at(a), 3), 'to': round(at(b - 0.01), 3)} for a, b, name in rows],
            'things': kinds(got, m, s)}


def too_few(post):
    """The answer about a video without a curve: honest, and with what YouTube does say."""
    n, last = post.get('numbers') or {}, (post.get('curves') or [{}])[-1]
    why = f"YouTube's answer could not be read ({last['error']}): PostKaro tries again" if last.get('error') else \
        'too few to tell: YouTube shows where people leave only from about 1,000 real plays on' if post.get('curves') else 'nothing was read yet: PostKaro asks 3, 7 and 28 days after the upload'
    return {'version': 1, 'post': post['post'], 'url': post.get('url'), 'plays': n.get('reach'), 'watched_pct': n.get('watched_pct'), 'age_days': post.get('age_days'), 'why': why}


# ---------------------------------------------------------------- comments that name a time

def comments(url):
    """(how many people name which second, [(second, a comment without any name)]); ({}, []) when YouTube gives none. Only the counts are kept."""
    from . import youtube
    from .funreplay import CHAPTERS, COMMENTS, TIME, named
    r = youtube.run('--skip-download', '--ignore-no-formats-error', '--write-comments', '--extractor-args', f'youtube:max_comments={COMMENTS},{COMMENTS},0,0;comment_sort=top',
                    '--print', '%(.{comments})j', url, timeout=90, tell=False)
    line = next((x for x in (r.stdout or '').splitlines() if x.startswith('{')), None)
    rows = (json.loads(line).get('comments') if line else None) or []
    said = []
    for c in rows:
        at = {int(h or 0) * 3600 + int(m) * 60 + int(s) for h, m, s in TIME.findall(str(c.get('text') or ''))}
        if 0 < len(at) <= CHAPTERS and not c.get('author_is_uploader'):
            said.append((min(at), re.sub(r'@[\w.\-]+', '@...', re.sub(r'\s+', ' ', str(c['text']))).strip()[:200]))
    return named(rows), sorted(said)


# ---------------------------------------------------------------- what several videos say together

def _table(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE name = 'viewers'").fetchone()


def keep(pdir, doc):
    """One row a kind of thing in library.db (read again: the newer numbers replace the older). A made-up video never reaches his library."""
    from . import findings, library
    if not doc.get('things') or findings.made_up(pdir) and library.is_main():
        return
    with library.connect(write=True) as con:
        con.execute(TABLE)
        con.execute('DELETE FROM viewers WHERE project = ?', (Path(pdir).name,))
        con.executemany('INSERT INTO viewers (project, thing, genre, taken, plays, places, back, gone) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                        [(Path(pdir).name, k, genre_of(pdir), doc.get('taken'), doc.get('plays'), v['places'], v['back'], v['gone']) for k, v in doc['things'].items()])


def _group(rows, side):
    """{'n', 'error', 'videos', 'places'} of one kind of thing, over whole videos."""
    places = sum(r['places'] for r in rows)
    n = sum(r[side] * r['places'] for r in rows) / places
    differ = statistics.stdev(r[side] for r in rows) / math.sqrt(len(rows)) if len(rows) > 1 else 50.0
    return {'n': n, 'error': max(differ, SPREAD / math.sqrt(places)), 'videos': sorted({r['project'] for r in rows}), 'places': places}


def patterns(con):
    """[{'genre', 'thing', 'side': 'back' | 'gone', 'n', 'videos', 'places'}]: what is clear in his own videos, the clearest first."""
    if not _table(con):
        return []
    cur = con.execute('SELECT project, thing, genre, places, back, gone FROM viewers')
    rows, out = [dict(zip([c[0] for c in cur.description], tuple(r))) for r in cur.fetchall()], []
    for genre in sorted({r['genre'] or '' for r in rows}):
        mine = [r for r in rows if (r['genre'] or '') == genre]
        for thing in sorted({r['thing'] for r in mine} & set(THINGS)):
            some, rest = [r for r in mine if r['thing'] == thing], [r for r in mine if r['thing'] != thing]
            if len(some) < VIDEOS or not rest:
                continue
            for side in ('back', 'gone'):
                g, others = _group(some, side), _group(rest, side)
                if min(r[side] for r in some) > 50 and g['n'] - 50 >= CLEAR * g['error'] and g['n'] - others['n'] >= CLEAR * math.hypot(g['error'], others['error']):
                    out.append({'genre': genre, 'thing': thing, 'side': side, **g})
    return sorted(out, key=lambda p: -(p['n'] - 50) / p['error'])


def sentence(p):
    many, of = THINGS[p['thing']][1], f"my {p['genre'] + ' ' if p['genre'] else ''}videos"
    if p['side'] == 'back':
        return f'Viewers of {of} go back to {many}: when two ideas fit a moment equally well, take that one'
    if p['thing'] == 'plain':
        return f'Viewers of {of} leave more often in {many}: such a stretch gets something of its own, or goes'
    return f'Viewers of {of} leave more often at {many}: only a strong one stays in'


def offers(con):
    """For `learn --rules` (rulefacts.offers): one offer for each pattern. No kind of mistake, so held and broke are not counted."""
    from . import rulefacts
    out = []
    for p in patterns(con) if allowed() else []:
        reach, detail = f"kind:{p['genre']}" if p['genre'] else rulefacts.EVERY, f"{p['thing']}:{p['side']}"
        out.append({'key': rulefacts._k('viewers', detail, reach), 'detail': detail, 'type': 'pattern', 'kind': '', 'reach': reach, 'subject': None, 'videos': p['videos'], 'count': p['places'],
                    'evidence': [f"{p['n']:.0f} of 100, where 50 is any other second of the same video"], 'ids': [], 'said': None, 'stage': 'polish', 'section': 'Polish', 'text': sentence(p),
                    'would_change': 'the editor of the next one reads it, with its numbers'})
    return out


def lines(pdir):
    """The editor's input: what his own viewers did, only what he said yes to and what is still clear. [] otherwise."""
    from . import findings, library, rulefacts
    if not allowed() or findings.made_up(pdir) and library.is_main():
        return []
    try:
        with library.connect() as con:
            got = patterns(con)
            yes = {(r[0], r[1]): r[2] for r in con.execute("SELECT detail, reach, num FROM rules WHERE status = 'active' AND num IS NOT NULL AND detail IS NOT NULL")} if got else {}
    except Exception:                                        # noqa: BLE001 (no library, or a broken one, never stops an edit)
        return []
    out = [f"  R{num}: {sentence(p)} ({len(p['videos'])} videos, {p['places']} places)" for p in got if p['genre'] in ('', genre_of(pdir) or '')
           and (num := yes.get((f"{p['thing']}:{p['side']}", f"kind:{p['genre']}" if p['genre'] else rulefacts.EVERY)))]
    return ['WHAT YOUR VIEWERS DID (measured on his own uploaded videos; he said yes to each line; his words for this video are stronger):', *out[:MOST_LINES]] if out else []


# ---------------------------------------------------------------- in words

def head(d):
    """One sentence for the page and the chat."""
    if d.get('why'):
        few = f"{d['plays']} play{'s' * (d['plays'] != 1)} so far" if d.get('plays') is not None else ''
        pct = f"watched {d['watched_pct']:.0f} % on average" if d.get('plays') and d.get('watched_pct') is not None else ''
        return '; '.join(x for x in (few, pct, d['why']) if x) + '.'
    o = d['opening']
    than = f", better than {o['better_than']} of 100 videos of this length on YouTube" if o.get('better_than') is not None else ''
    return f"{d['plays']:,} plays in {d['age_days']:.0f} days. After the opening (until {clock(o['to'])}) {_share(o['left'])} were still there{than}; near the end {_share(d['end'])}."


def moment(r):
    return r['what'][:1].upper() + r['what'][1:] + ': ' + r['say'] + ('' if r['clear'] else ' (could be chance)')


def write(pdir, d):
    folder(pdir).mkdir(parents=True, exist_ok=True)
    save_json(folder(pdir) / 'viewers.json', d)
    L = [f'# What the viewers of {Path(pdir).name} did', '', head(d), '']
    if not d.get('why'):
        for title, key in (('The three best moments', 'good'), ('The three weakest moments', 'weak')):
            L += [f'## {title}', '', *(f"- **{clock(r['t'])}** {moment(r)}" for r in d[key]), *([] if d[key] else ['- none stands out'])] + ['']
        L += ['## Scene by scene', '', 'Of 100 who started, so many were there at its beginning and at its end:', '',
              *(f"- {clock(r['a'])} {r['name']}: {100 * r['from']:.0f} → {100 * r['to']:.0f}" for r in d['scenes']), '']
        if d.get('named'):
            L += ['## Times that viewers name in their comments', '', ', '.join(f"{clock(int(t))} ({n} {'person' if n == 1 else 'people'})" for t, n in d['named'].items()), '']
        L += ['One video shows what happened, not why. A rule needs three videos that say the same, and your yes.', '']
    (folder(pdir) / 'viewers.md').write_text('\n'.join(L), encoding='utf-8')
    return L


def page(pdir):
    """For the watch page: {'head', 'good', 'weak': [{'t', 'say'}], only what is clear}, or None (nothing read, or switched off)."""
    d = doc_of(pdir) if allowed() else {}
    if not d.get('post'):
        return None
    return {'head': head(d), 'taken': d.get('taken') or d['why'], **{k: [{'t': r['t'], 'say': moment(r)} for r in d.get(k) or [] if r['clear']] for k in ('good', 'weak')}, 'read': not d.get('why')}


def look(pdir, posts, number=None, talk=False):
    """Read, keep and write one video's answer. -> (its doc, None, the comments with a time) or (None, why, [])"""
    post, why = find(pdir, posts, number)
    if not post:
        return None, why, []
    curve, said = curve_of(post), []
    d = read(pdir, post, curve) if curve else too_few(post)
    if number or doc_of(pdir).get('asked_post'):
        d['asked_post'] = post['post']
    if (curve or talk) and post.get('url'):
        try:
            d['named'], said = comments(post['url'])
        except Exception:                                    # noqa: BLE001 (YouTube refused: the curve is enough)
            d['named'] = doc_of(pdir).get('named') or {}
    write(pdir, d)
    keep(pdir, d)
    return d, None, said


# ---------------------------------------------------------------- by itself, once a day (final --look)

def news():
    """New curves of finished videos: read, kept, one line each. Quiet when there are none, when it asked today, or without PostKaro."""
    from .post import postkaro_app
    mark, today = CACHE / 'viewers.json', datetime.date.today().isoformat()
    if not allowed() or not postkaro_app() or (load_json(mark, {}) or {}).get('asked') == today:
        return []
    mark.parent.mkdir(parents=True, exist_ok=True)
    save_json(mark, {'asked': today})
    posts, _ = ask()
    fresh = [p for p in posts or [] if curve_of(p)]
    out = []
    for pdir in sorted(p.parent for p in OUTPUT.glob('*/timeline.json')) if fresh else ():
        post, _ = find(pdir, fresh)
        if post and doc_of(pdir).get('taken') != curve_of(post).get('taken'):
            d, _, _ = look(pdir, [post])
            clear = [r for r in d['good'] + d['weak'] if r['clear']]
            out.append(f"{pdir.name}: new numbers from its viewers: {head(d)} {len(clear)} moment{'s' * (len(clear) != 1)} stand{'s' * (len(clear) == 1)} out: python run.py viewers {pdir.name}. Tell the owner in one line.")
    return out


# ---------------------------------------------------------------- python run.py viewers

def overview(posts):
    known = {doc_of(p.parent.parent).get('post'): p.parent.parent.name for p in OUTPUT.glob('*/viewers/viewers.json')}
    L = [f'{len(posts)} long video{"s" * (len(posts) != 1)} of yours that PostKaro put on YouTube:']
    for p in posts:
        c, n = curve_of(p), (p.get('numbers') or {}).get('reach')
        L.append(f"  {p['post']:>5}  {clock(p['duration']):>6}  {str(p.get('title') or '')[:52]:<52}  " + (f"{c['plays']:,} plays: can be read" if c else f"{n if n is not None else 'no'} plays: too few to tell")
                 + (f"  ({known[p['post']]})" if p['post'] in known else ''))
    from . import library
    try:
        with library.connect() as con:
            got = patterns(con)
    except Exception:                                        # noqa: BLE001
        got = []
    L += ['', 'What several of them say together:', *(f"  {sentence(p)} ({len(p['videos'])} videos, {p['places']} places): python run.py learn --rules" for p in got)] if got else \
        ['', f'Nothing yet that several videos say together: a pattern needs {VIDEOS} videos with enough viewers.']
    return L


def main():
    ap = argparse.ArgumentParser(prog='run.py viewers', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project', nargs='?')
    ap.add_argument('--post', type=int, help="PostKaro's number of this video on YouTube (remembered)")
    ap.add_argument('--comments', action='store_true', help='also print the comments that name a time, without names (nothing of them is kept)')
    a = ap.parse_args()
    if not allowed():
        print('switched off (settings.json "learn_viewers": false)')
        return 0
    posts, why = ask()
    if posts is None:
        die(why)
    if not a.project:
        print('\n'.join(overview(posts)))
        return 0
    pdir = project_dir(a.project)
    d, why, said = look(pdir, posts, a.post, a.comments)
    if not d:
        print(f'-> {why}')
        return 1
    print('\n'.join(x for x in write(pdir, d)[2:] if x))
    if a.comments:
        print('COMMENTS THAT NAME A TIME (only for this answer: not kept):' if said else 'no comment names a time')
        for t, text in said:
            print(f'  {clock(t)}  {text}')
    print(f"-> {folder(pdir) / 'viewers.md'}" + ('' if d.get('why') else f'; with buttons for each moment: python run.py watch {pdir.name}'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
