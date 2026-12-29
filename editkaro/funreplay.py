"""EK-045 phase 3: what real viewers watch again in good gaming videos of other people, and which kind of moment they really go back to.

    python run.py fun --replays                      what is known so far, in plain words, and how far it is
    python run.py fun --replays --look [--many 12]   fetches more now (by itself once a week, beside the look at what people laugh about: funlook.py)

Two public things about a video, both fetched slowly, at EditKaro's pace for YouTube (youtube.py):
- its "most replayed" curve: 100 points over the whole video, 1 = the part watched again most. A very new video, or one with few views, has none:
  noted, and asked again weeks later;
- the comments that name a time ("4:12"): only HOW MANY people named which second. Never who, and never what they wrote.
What the editor of such a video put in, and when, is on disk already (funlearn.py: Gemini watched each by its link, once, ever).

What a number means (against()): each second of a video is compared with the curve just around it (8 points to each side), so a loud beginning or a
quiet half doesn't count, and then with every other second of the SAME video: 50 = watched again as often as anywhere else, 72 = more than 72 of
100 other seconds. The first and last 4 points are left out: everybody starts at the start, and the end falls. How exact that can be:
- a point is 4 to 15 seconds wide (videos over 25 minutes are left out: wider), and people jump back to a little before what they want. Measured on
  33 videos with the times 1,527 people name themselves (another source than the curve): the curve is highest within 2 seconds of the named one, so
  it is neither late nor early; half of that is left 7 to 9 seconds away, hardly anything 16 to 20 seconds away. So two things closer than about 10
  seconds share one number.
- things at the same point count once; the error (group()) is taken over whole videos, never over single things: twenty memes of one video are not
  twenty proofs. It is the larger of two: how much the videos differ, and how far the number moves when all things of a video are moved together to
  any other place in it.
Editors put things where it is funny already: EVERYTHING they add stands above 50. So a kind is only "clear" when it is above 50 AND above all the
other added things, each time by at least CLEAR times the error, with at least EXAMPLES places in VIDEOS videos. Until then the editor sees nothing
of it. When it is clear he sees "viewers go back to this" (lines()): it says what comes first when two things fit. It forbids nothing, it asks for no number.

Kept in library.db, the table `replays`, made when the first curve comes; "fun/replays.json" = when it last looked. Off: settings
"fun_replays": false (nothing is fetched, and the editor's input is what it was, letter by letter).
"""
import collections
import datetime
import json
import os
import re
import time

import numpy as np

from . import fun
from .common import load_json, save_json, settings

TABLE = """CREATE TABLE IF NOT EXISTS replays (
    video TEXT PRIMARY KEY,              -- the video's id
    state TEXT NOT NULL,                 -- curve | none (too new, or too few views: asked again) | gone
    asked TEXT NOT NULL,                 -- the day YouTube was asked
    times INTEGER NOT NULL DEFAULT 1,    -- how often it was asked
    uploaded TEXT, seconds REAL, views INTEGER,
    curve TEXT,                          -- its 100 points, 0 to 1 (JSON)
    named TEXT                           -- {second: how many people name it in a comment} (JSON): never who, never their words
)"""
COMMENTS = 150                # the top comments of a video
CHAPTERS = 5                  # a comment with more times in it than this is a list of the video's parts, not a favourite moment
OLD_ENOUGH = 30               # days: a curve taken earlier is taken once more after that
VIEWS = 50_000                # with fewer, YouTube mostly shows none (29 Dec 2026: 16 of the 18 without a curve had under 110,000 views or were not three days old)
AGAIN_SOON, AGAIN_LATE, ASKED_MOST = 14, 60, 4      # days until a video without a curve is asked again; so often in all
EDGE, NEAR = 4, 8             # points left out at both ends; points to each side that are "just around it"
WIDEST_S = 15.0               # a point wider than this says nothing about one thing
AFTER_S = 5                   # the second a thing begins and the four after it
EXAMPLES, VIDEOS, CLEAR = 30, 10, 3.0
SHOWN = 10                    # with fewer places than this no number is shown
EVERY_DAYS, A_WEEK, GOAL = 7, 4, 80      # so many more videos a week, until so many have a list and a curve that can be read
LENGTH, POPULAR, PAGE = (300, 900), 100_000, 90     # which ones: 5 to 15 minutes long (a point of 3 to 9 seconds), so many views, among a channel's newest 90
TIME = re.compile(r'(?<![\d:.])(?:(\d{1,2}):)?(\d{1,2}):([0-5]\d)(?![\d:])')
KINDS = {'meme_full': 'a meme that fills the picture', 'meme_over': 'a meme over the game', 'sticker': 'a sticker or an emoji', 'meme_sound': 'a meme sound', 'sound_effect': 'another added sound',
         'music': 'music', 'look': 'a look (grey, a colour, a bent or shaking picture)', 'joke_text': 'a written joke', 'viewer_comment': "a viewer's comment on the picture", 'freeze': 'a stopped picture',
         'silence': 'all sound gone', 'card': 'a card or a title'}
SAY = 'viewers go back to this'


def allowed():
    cfg = settings()
    return cfg.get('fun_replays', True) is not False and cfg.get('gaming_fun', True) not in (False, None)


def today():
    return datetime.date.today()


def days_since(day):
    try:
        return (today() - datetime.date.fromisoformat(str(day)[:10])).days
    except ValueError:
        return 10 ** 6


# ---------------------------------------------------------------- what is kept

def rows():
    """{video: its row} ({} when there is no table yet, or no library: that never stops an edit)."""
    from . import library
    try:
        with library.connect() as con:
            if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'replays'").fetchone():
                return {}
            cur = con.execute('SELECT * FROM replays ORDER BY video')
            cols = [c[0] for c in cur.description]
            out = [dict(zip(cols, r)) for r in cur.fetchall()]
    except Exception:
        return {}
    for r in out:
        r['curve'] = json.loads(r['curve']) if r['curve'] else None
        r['named'] = {int(k): v for k, v in json.loads(r['named'] or '{}').items()}
    return {r['video']: r for r in out}


def put(r):
    from . import library
    with library.connect(write=True) as con:
        con.execute(TABLE)
        con.execute('INSERT INTO replays (video, state, asked, times, uploaded, seconds, views, curve, named) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?) ON CONFLICT(video) DO UPDATE SET '
                    'state = excluded.state, asked = excluded.asked, times = times + 1, uploaded = COALESCE(excluded.uploaded, uploaded), seconds = COALESCE(excluded.seconds, seconds), '
                    'views = COALESCE(excluded.views, views), curve = COALESCE(excluded.curve, curve), named = COALESCE(excluded.named, named)',
                    (r['video'], r['state'], r.get('asked') or today().isoformat(), r.get('uploaded'), r.get('seconds'), r.get('views'), json.dumps(r['curve']) if r.get('curve') else None,
                     json.dumps(r['named']) if r.get('named') is not None else None))


def ask_again(r):
    """Is this video asked (again) today?"""
    if r is None:
        return True
    old = days_since(r['uploaded']) >= OLD_ENOUGH
    was_old = not r['uploaded'] or (datetime.date.fromisoformat(r['asked']) - datetime.date.fromisoformat(r['uploaded'])).days >= OLD_ENOUGH
    if r['state'] == 'gone' or r['times'] >= ASKED_MOST:
        return False
    if r['state'] == 'curve':
        return old and not was_old
    return days_since(r['asked']) >= (AGAIN_SOON if not was_old and (r['views'] or 0) >= VIEWS else AGAIN_LATE)


# ---------------------------------------------------------------- YouTube

def named(comments):
    """{second: how many people name it}. Who they are is only used here, to count nobody twice, and goes nowhere."""
    out = {}
    for c in comments or []:
        found = {int(h or 0) * 3600 + int(m) * 60 + int(s) for h, m, s in TIME.findall(str(c.get('text') or ''))}
        if 0 < len(found) <= CHAPTERS and not c.get('author_is_uploader'):
            for s in found:
                out.setdefault(s, set()).add(c.get('author_id') or c.get('author') or c.get('id'))
    return {s: len(who) for s, who in sorted(out.items())}


def read(d):
    """yt-dlp's answer about a video -> its row."""
    curve = [round(float(p.get('value') or 0), 4) for p in d.get('heatmap') or []]
    if len(curve) != 100 or max(curve) <= 0:
        curve = None
    up = str(d.get('upload_date') or '')
    return {'video': d['id'], 'state': 'curve' if curve else 'none', 'uploaded': f'{up[:4]}-{up[4:6]}-{up[6:8]}' if re.fullmatch(r'\d{8}', up) else None, 'seconds': float(d.get('duration') or 0) or None,
            'views': d.get('view_count'), 'curve': curve, 'named': named(d.get('comments'))}


def fetch(vid):
    """The row of one video (kept), or None: YouTube refused, or gave nothing (asked again another day)."""
    from . import youtube
    from .library_files import GONE_WORDS
    r = youtube.run('--skip-download', '--ignore-no-formats-error', '--write-comments', '--extractor-args', f'youtube:max_comments={COMMENTS},{COMMENTS},0,0;comment_sort=top', '--print',
                    '%(.{id,upload_date,duration,view_count,heatmap,comments})j', f'https://www.youtube.com/watch?v={vid}', timeout=90, tell=False)
    line = next((x for x in (r.stdout or '').splitlines() if x.startswith('{')), None)
    if line:
        row = read(json.loads(line))
    elif any(w in (r.stderr or '').lower() for w in GONE_WORDS) and not getattr(r, 'refused', False):
        row = {'video': vid, 'state': 'gone'}
    else:
        return None
    put(row)
    return row


def popular(link, have):
    """A channel's videos that are worth a look: old enough, seen often, not too long, not looked at yet; the most watched first. None: YouTube gave nothing."""
    from . import youtube
    r = youtube.run('--flat-playlist', '--playlist-items', f'1-{PAGE}', '--extractor-args', 'youtubetab:approximate_date', '--print', '%(.{id,duration,timestamp,view_count,live_status})j', link, timeout=90, tell=False)
    got = [json.loads(x) for x in (r.stdout or '').splitlines() if x.startswith('{')]
    if not got:
        return None
    good = [x for x in got if re.fullmatch(r'[\w-]{11}', str(x.get('id'))) and x['id'] not in have and LENGTH[0] <= (x.get('duration') or 0) <= LENGTH[1] and (x.get('view_count') or 0) >= POPULAR
            and x.get('timestamp') and time.time() - x['timestamp'] > (OLD_ENOUGH + 5) * 86400 and x.get('live_status') not in ('is_live', 'is_upcoming')]
    return [x['id'] for x in sorted(good, key=lambda x: -x['view_count'])]


# ---------------------------------------------------------------- the weekly part

def file_():
    return fun.home() / 'replays.json'


def lists():
    """{video: what its editor put in} (funlearn.py)"""
    from . import funlearn
    out = {f.stem: load_json(f, {}) or {} for f in sorted(funlearn.folder().glob('*.json')) if re.fullmatch(r'[\w-]{11}', f.stem)}
    return {v: d for v, d in out.items() if d.get('items')}


def due():
    """Once a week; when YouTube refused in the middle, on another day."""
    from . import funfetch
    if os.environ.get('EDITKARO_LIBRARY') == 'off' or not allowed() or not funfetch.sources().get('watch'):
        return False
    s = load_json(file_(), {}) or {}
    return days_since(s.get('tried')) >= (1 if s.get('left') else EVERY_DAYS)


def begin():
    fun.home().mkdir(parents=True, exist_ok=True)
    save_json(file_(), {**(load_json(file_(), {}) or {}), 'tried': today().isoformat(), 'left': True})


def collect(many=None, say=print):
    """Curves for the lists on disk, then a few more videos: first the curve, and only for one that has a curve Gemini's look. -> one line"""
    from . import assets, funfetch, funlearn, youtube
    if not allowed():
        return 'switched off (settings.json "fun_replays": false)'
    begin()
    have, seen, new, watched, busy = rows(), lists(), 0, 0, False
    for vid in seen:
        if youtube.resting():
            break
        if ask_again(have.get(vid)) and (r := fetch(vid)):
            new += r['state'] == 'curve'
            say(f"{vid}: {'a curve' if r['state'] == 'curve' else 'no curve yet' if r['state'] == 'none' else 'gone from the site'}")
    have = rows()
    most = (A_WEEK if len(readable(have, seen)) < GOAL else 0) if many is None else many
    todo = [v for v, r in have.items() if v not in seen and r['curve'] and fits(r)]               # (a curve from before, and Gemini had no time then)
    links, pages = list(funfetch.sources().get('watch') or []), {}
    if links:
        links = links[len(have) % len(links):] + links[:len(have) % len(links)]                   # (every time another channel first)
    while len(todo) < most and links and not youtube.resting():
        for link in list(links):
            if len(todo) >= most or youtube.resting():
                break
            if link not in pages:
                pages[link] = popular(link, {*have, *seen}) or []
            r = None
            while pages[link] and not youtube.resting() and not (r and r['curve']):
                r = fetch(pages[link].pop(0))
            if r and r['curve']:
                new += 1
                todo.append(r['video'])
                say(f"{r['video']}: a curve")
            elif not pages[link]:
                links.remove(link)
    for vid in todo[:most]:
        keys = assets.keys_now('gemini')
        if not keys or not funlearn.ways(keys, 1):
            busy = True
            break
        watched += funlearn.watch(vid, funlearn.folder(), turns=4, say=say) is not None
    left = youtube.resting()
    line = f"{new} new curve{'s' * (new != 1)}, {watched} more video{'s' * (watched != 1)} watched" + ('; YouTube asked for a rest: it goes on another day' if left else '') + (
        '; Gemini has no free questions left today: the rest next week' if busy else '')
    save_json(file_(), {'tried': today().isoformat(), 'left': left, 'line': line})
    return line


# ---------------------------------------------------------------- the numbers

def fits(r):
    """Can this curve say something about one thing in the video?"""
    return bool(r.get('curve')) and bool(r.get('seconds')) and r['seconds'] / len(r['curve']) <= WIDEST_S


def readable(have=None, seen=None):
    """The videos with a list and a curve that can be read."""
    have, seen = rows() if have is None else have, lists() if seen is None else seen
    return [v for v in seen if v in have and fits(have[v])]


def against(curve, seconds):
    """For every second of the video: more often watched again than so many of 100 other seconds of it (nan: too near the beginning or the end)."""
    v, n = np.asarray(curve, float), len(curve)
    here = np.full(n, np.nan)
    for i in range(EDGE, n - EDGE):
        here[i] = v[i] / max(float(np.mean(v[max(EDGE, i - NEAR):min(n - EDGE, i + NEAR + 1)])), 1e-3)
    at = ((np.arange(int(seconds))[:, None] + np.arange(AFTER_S) + 0.5) * n / seconds).astype(int)
    out = np.where((at < n).all(1), here[np.minimum(at, n - 1)].mean(1), np.nan)
    ok = ~np.isnan(out)
    line = np.sort(out[ok])
    out[ok] = (np.searchsorted(line, out[ok], 'left') + np.searchsorted(line, out[ok], 'right')) / 2 / max(1, len(line)) * 100
    return out


def places(have=None, seen=None):
    """({video: against()}, [{'video', 'at', 'point', 'kind', 'moment', 'n'}]): each thing with its number, those that can have one."""
    have, seen = rows() if have is None else have, lists() if seen is None else seen
    lines_, out = {}, []
    for v in readable(have, seen):
        line = lines_[v] = against(have[v]['curve'], have[v]['seconds'])
        for i in seen[v]['items']:
            t = int(i.get('at') or 0)
            if 0 <= t < len(line) and not np.isnan(line[t]):
                out.append({'video': v, 'at': t, 'point': int(t * 100 / have[v]['seconds']), 'kind': i['kind'], 'moment': i['moment'], 'n': float(line[t])})
    return lines_, out


def group(some, lines_):
    """{'places', 'videos', 'n': their number, 'error'} of some things: those at one point of a video count once."""
    one = {}
    for p in some:
        one.setdefault((p['video'], p['point']), p)
    by = collections.defaultdict(list)
    for p in one.values():
        by[p['video']].append(p)
    total, k = len(one), len(by)
    if not total:
        return {'places': 0, 'videos': 0, 'n': 50.0, 'error': 50.0}
    mean = sum(p['n'] for p in one.values()) / total
    without = [(mean * total - sum(p['n'] for p in ps)) / (total - len(ps)) for ps in by.values()] if k > 1 else []      # (the number without this video, for each: one video alone never carries it)
    differ = ((k - 1) / k * sum((x - sum(without) / k) ** 2 for x in without)) ** 0.5 if k > 1 else 50.0
    moved = 0.0                                              # (all things of a video moved together round it: how far does the number go by itself?)
    for v, ps in by.items():
        ok = ~np.isnan(lines_[v])
        ring, at = lines_[v][ok], np.cumsum(ok)[[p['at'] for p in ps]] - 1
        moved += float(ring[(at[:, None] + np.arange(len(ring))) % len(ring)].sum(0).var())
    return {'places': total, 'videos': k, 'n': mean, 'error': max(differ, moved ** 0.5 / total)}


def verdict(g, rest):
    """'few' | 'no' (not clear) | 'all' (clear, but no more than for everything editors add) | 'yes'"""
    if g['places'] < EXAMPLES or g['videos'] < VIDEOS:
        return 'few'
    if g['n'] - 50 < CLEAR * g['error']:
        return 'no'
    return 'yes' if g['n'] - rest['n'] >= CLEAR * (g['error'] ** 2 + rest['error'] ** 2) ** 0.5 else 'all'


def table(have=None, seen=None):
    """{'videos', 'all': group of everything added, 'moment': {name: group + 'verdict'}, 'kind': {...}}, the largest number first."""
    lines_, got = places(have, seen)
    out = {'videos': len(lines_), 'all': group(got, lines_)}
    for by in ('moment', 'kind'):
        out[by] = {}
        for name in sorted({p[by] for p in got}):
            g = group([p for p in got if p[by] == name], lines_)
            out[by][name] = {**g, 'verdict': verdict(g, group([p for p in got if p[by] != name], lines_))}
        out[by] = dict(sorted(out[by].items(), key=lambda x: -x[1]['n']))
    return out


def marks():
    """({kinds of moment}, [kinds of things]) viewers clearly go back to; two empty ones when it is switched off or nothing is clear yet."""
    if not allowed():
        return set(), []
    try:
        t = table()
    except Exception:                                        # (a broken list or curve never stops an edit)
        return set(), []
    return {m for m, g in t['moment'].items() if g['verdict'] == 'yes' and m != 'other'}, [k for k, g in t['kind'].items() if g['verdict'] == 'yes']


def lines(moments, kinds):
    """The editor's input, right above the table of moments; [] when nothing is clear."""
    if not (moments or kinds):
        return []
    return ['WHAT VIEWERS OF OTHER GAMING VIDEOS WATCH AGAIN (measured on their replay curves): ' + '; '.join(x for x in (
        ', '.join(KINDS.get(k, k) for k in kinds), f'the moments marked "{SAY}" below' if moments else '') if x)
        + '. This only says what comes first when two things fit equally well. What is not named here is not worse, nothing is added because of it, and there is no number to reach: the moment decides.']


# ---------------------------------------------------------------- python run.py fun --replays

def _row(name, g, kind):
    say = {'yes': SAY + ': the editor sees it', 'all': 'clearly more than other seconds, not clearly more than everything editors add', 'no': 'not clear',
           'few': f"too few to tell ({EXAMPLES} places in {VIDEOS} videos are needed)"}[g['verdict']]
    return f"  {(KINDS[name] if kind else name.replace('_', ' ')):<52}{g['n']:3.0f} ± {g['error']:<3.0f} {g['places']:4} places in {g['videos']:2} videos   {say}"


def show(say=print):
    """`fun --replays`"""
    if not allowed():
        say('switched off (settings.json "fun_replays": false)')
    have, seen = rows(), lists()
    if not have:
        say('no curve fetched yet. It comes by itself with the weekly look, or now: python run.py fun --replays --look')
        return
    t = table(have, seen)
    curves = [r for r in have.values() if r['curve']]
    long_ = sum(not fits(r) for r in curves)
    say(f"WHAT VIEWERS WATCH AGAIN: {t['videos']} gaming videos of other people can be read so far (about {GOAL} are wanted, {A_WEEK} more a week)"
        + (f"; {long_} more are over {WIDEST_S * 100 / 60:.0f} minutes long, too long for a curve of 100 points" if long_ else '')
        + (f"; {n} have no curve yet and are asked again later" if (n := sum(r['state'] == 'none' for r in have.values())) else ''))
    say('  50 = watched again as often as any other second of the same video; 72 = more than 72 of 100 other seconds. ± = how far off the number can easily be.')
    say('  A point of the curve is 4 to 15 seconds wide: two things less than about 10 seconds apart share a number. The beginning and the end of a video can\'t be told.')
    a = t['all']
    say(f"  {'EVERYTHING EDITORS ADD':<52}{a['n']:3.0f} ± {a['error']:<3.0f} {a['places']:4} places in {a['videos']:2} videos   they add things where it is funny already: so this is the bar, not 50")
    for by, head in (('moment', 'BY KIND OF MOMENT'), ('kind', 'BY KIND OF THING')):
        say(head)
        few = {name: g for name, g in t[by].items() if g['places'] < SHOWN and name != 'other'}
        for name, g in t[by].items():
            if name != 'other' and name not in few:
                say(_row(name, g, by == 'kind'))
        if few:
            say(f"  fewer than {SHOWN} places so far: " + ', '.join(f"{KINDS[k] if by == 'kind' else k.replace('_', ' ')} ({g['places']})" for k, g in few.items()))
    clear = [name.replace('_', ' ') for name, g in t['moment'].items() if g['verdict'] == 'yes' and name != 'other'] + [KINDS[k] for k, g in t['kind'].items() if g['verdict'] == 'yes']
    say(f"-> clear so far: {', '.join(clear)}" if clear else '-> nothing is clear enough yet: the editor of your videos sees nothing of this, everything is as before')
    if line := (load_json(file_(), {}) or {}).get('line'):
        say(f'   the last time it fetched: {line}')


def command(a):
    """`run.py fun --replays ...`"""
    if a.look:
        print('-> ' + collect(a.many, lambda x: print('   ' + x, flush=True)))
    show(lambda x: print(x, flush=True))
