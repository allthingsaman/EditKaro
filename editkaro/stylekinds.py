"""EK-037: the style card of a kind of video that isn't a film review (`python run.py style gaming`; docs/phase-2-style-card.md).

A review is measured by how it changes from the face to other pictures (style.py, stylecard.py). A gaming video is edited another way: how
often the player's face gets large, how large, how fast, how long; when the game itself comes closer; memes, jokes, freezes, black cuts. So its
card is another one: a table of lines, each with what EditKaro does now, what these videos do, and what would change.

  measured      a module of its own looks at the videos (gamestyle.py); this one makes lines of what it found
  honest        a line gets a number only from 2 videos and enough of them (20 minutes for "how often", 20 moments for "how large" or "how
                long"); else it says "too few to tell" and stays as it is
  his yes       nothing changes before it, and only the lines he said yes to (`--confirm 1,3,4`). The numbers he said yes to are kept beside
                the measured ones: measuring again never changes an edit
  who wins      what he says for this video, his own rules, his preferences, his own settings, then this card, then EditKaro's default
  from then on  only videos begun after his yes follow it (project.json "style_by_kind": true = this older one too, false = this one not);
                settings "style_by_kind": false = no card at all, as before

Another kind of video (a podcast, a tutorial) goes into KINDS below: its module that measures, its lines, its numbers of today; and the
places of its edit then ask `in_use(...)` as the gaming ones do.
"""
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

from .common import ROOT, die, fmt_ts, load_json, save_json, set_by_you, settings

CARD_V = 1
VIDEOS_LEAST = 2               # a line needs this many videos ...
MINUTES_LEAST = 20.0           # ... and for "how often" this many minutes of them
MOMENTS_LEAST = 20             # ... for "how large", "how long", "which" this many moments
ZOOMS_LEAST = 5                # the game closer: fewer than this seen says nothing (one of the game alone can't be seen by code)
HABIT = 0.6                    # "which": this share of them, else "no clear habit"
SAME = 0.05                    # a measured number this near to EditKaro's own changes nothing
MOVES = ('glide', 'jump', 'creep')


# ---------------------------------------------------------------- the lines of a gaming card
# (name, what it is, how it is worked out, EditKaro's limits, its unit)
# how: rate = so many a minute; mid = the middle one; range = the middle 80 %; low = the shortest usual one; more = against the others; which

GAMING = (
    ('face_per_min', 'how often his face gets large', 'rate', (0.5, 6.0), 'a minute over the whole video'),
    ('face_apart_s', 'at least this long between two', 'low', (2.0, 30.0), 's'),
    ('face_s', 'how long it stays (glide, jump)', 'range', (0.8, 5.0), 's'),
    ('face_times', 'how large it gets', 'mid', (1.2, 2.5), 'times'),
    ('jump_more', 'a jump goes further than a glide', 'more', (1.0, 1.5), 'times'),
    ('glide_s', 'how long a glide takes', 'mid', (0.1, 0.6), 's'),
    ('out_s', 'how long the way back takes', 'mid', (0.1, 0.8), 's'),
    ('creep_s', 'how long a creep takes', 'mid', (1.5, 4.0), 's'),
    ('move_laugh', 'the movement on a laugh', 'which', MOVES, ''),
    ('move_shock', 'the movement on a shock (a scream)', 'which', MOVES, ''),
    ('move_fail', 'the movement on a fail', 'which', MOVES, ''),
    ('zoom_per_min', 'how often the game comes closer', 'rate', (0.1, 3.0), 'a minute'),
    ('zoom_scale', 'how much closer the game comes', 'mid', (1.1, 1.6), 'times'),
    ('fun_meme', 'memes over the whole picture', 'rate', (0.1, 1.5), 'a minute'),
    ('meme_s', 'how long a meme stays', 'mid', (0.7, 5.0), 's'),
    ('fun_joke', 'joke captions', 'rate', (0.1, 1.5), 'a minute'),
    ('fun_freeze', 'the picture stops (a freeze)', 'rate', (0.1, 1.0), 'a minute'),
    ('freeze_s', 'how long a freeze stays', 'mid', (0.5, 4.0), 's'),
    ('fun_black', 'black cuts', 'rate', (0.1, 1.0), 'a minute'),
    ('black_s', 'how long a black cut stays', 'mid', (0.3, 3.0), 's'),
)
FACE = ('face_per_min', 'face_apart_s', 'face_s', 'face_times', 'jump_more', 'glide_s', 'out_s', 'creep_s', 'move_laugh', 'move_shock', 'move_fail')


def gaming_now():
    """{line: (the number EditKaro uses today, or None when it isn't one number; in words)}, from the places that use them."""
    from . import facemoves as fm, fun, gameviews as gv
    out = {'face_per_min': (fm.PER_MIN, f'at most {fm.PER_MIN} in any minute'), 'face_apart_s': (fm.APART_S, None), 'face_s': ([gv.SHORTEST, gv.LONGEST], None),
           'face_times': (None, f'{fm.TIMES[0]:g} to {fm.TIMES[1]:g} times, so that his webcam is {gv.FACE_SIZE:.0%} of the height'), 'jump_more': (fm.STRONGER, None),
           'glide_s': (fm.IN_S, None), 'out_s': (fm.OUT_S, None), 'creep_s': (fm.CREEP_S, None), 'move_laugh': ('glide', None),
           'move_shock': ('jump', None), 'move_fail': (None, 'jump when his face changes suddenly, else glide'), 'zoom_per_min': (None, 'no limit: where his words need it'),
           'zoom_scale': (gv.ZOOM_DEFAULT, None), 'meme_s': (fun.LENGTH['meme'], None), 'freeze_s': (fun.LENGTH['freeze'], None), 'black_s': (fun.LENGTH['black'], None)}
    out.update({f'fun_{k}': (fun.PER_MIN[k], f'at most {fun.PER_MIN[k]:g} a minute') for k in ('meme', 'joke', 'freeze', 'black')})
    return {k: (v, words or say(k, v)) for k, (v, words) in out.items()}


def gaming_beaten(name, cfg, project):
    """Which of his own settings speaks for this line instead of the card (words), or None."""
    if name == 'face_times' and set_by_you('gaming_face_size'):
        return '"gaming_face_size" in your settings'
    if name in FACE and str(cfg.get('gaming_face_moves', 'auto') or 'auto').lower() == 'large':
        return '"gaming_face_moves": "large" in your settings'
    fun_ = (project or {}).get('gaming_fun', cfg.get('gaming_fun', True))
    if name.split('_')[0] in ('fun', 'meme', 'freeze', 'black') and (fun_ is False or fun_ is None or str(fun_).lower() in ('false', 'off', 'no', 'none')):
        return '"gaming_fun" is off'
    if name in ('fun_meme', 'meme_s') and fun_ == 'light':
        return '"gaming_fun": "light"'
    return None


def gaming_ruled(pdir):
    """The lines his own rules decide in this video (EK-035, `learn --rules`: how long his face stays, which movement): stronger than the card."""
    from .rulefacts import view_rules
    rules = view_rules(pdir)
    return {*(['face_s'] if 'stay_s' in rules else []), *(f'move_{k}' for k in rules.get('move') or {})}


# The kinds with a card of their own. Another one goes here, and nowhere else in this file.
KINDS = {'gaming': {'measure': 'gamestyle', 'lines': GAMING, 'now': gaming_now, 'beaten': gaming_beaten, 'ruled': gaming_ruled,
                    'one': 'a gaming video', 'not': "Not measured: the editor's sounds (they can't be told from the game's own), slow zooms and zooms of the game "
                                                    'alone (they look like the game\'s own camera).'}}


def lines_of(kind):
    return [dict(zip(('name', 'what', 'how', 'limits', 'unit'), row), n=n) for n, row in enumerate(KINDS[kind]['lines'], 1)]


def measurer(kind):
    from importlib import import_module
    return import_module(f'editkaro.{KINDS[kind]["measure"]}')


# ---------------------------------------------------------------- what the edit asks

def folder():
    """Where the cards are. EDITKARO_STYLE_KINDS: another folder, or "off" (the tests never read your card)."""
    other = os.environ.get('EDITKARO_STYLE_KINDS')
    return None if other == 'off' else Path(other) if other else ROOT / 'styles'


def read(kind):
    """The card of this kind, {} without one."""
    home = folder()
    try:
        card = load_json(home / kind / 'style.json', {}) if home and kind in KINDS else {}
    except (ValueError, OSError):
        return {}
    return card if isinstance(card, dict) and card.get('kind') == kind else {}


def in_use(kind, pdir=None, cfg=None):
    """{line: number} of the lines he said yes to, for this video (pdir) or in general; {} = everything as EditKaro does it. The numbers are the
    ones he said yes to, not what was measured since. A video begun before his yes keeps its look."""
    if kind not in KINDS:
        return {}
    cfg = settings() if cfg is None else cfg
    project = (load_json(Path(pdir) / 'project.json', {}) or {}) if pdir else {}
    here = project.get('style_by_kind')                 # what he says for this one video
    if here is False or here is None and not cfg.get('style_by_kind', True):
        return {}
    if isinstance(here, dict):                          # numbers for this one video ({"face_times": 1.6}), and the side by side (stylecompare.py)
        return {k: v for k, v in here.items() if k in {x[0] for x in KINDS[kind]['lines']} and v is not None}
    begun, out = str(project.get('created') or ''), {}
    for line in read(kind).get('lines') or []:
        if not line.get('use') or line.get('set') is None or line['name'] not in {x[0] for x in KINDS[kind]['lines']}:
            continue
        if pdir and not here and not begun >= str(line.get('yes') or '~'):
            continue
        if not KINDS[kind]['beaten'](line['name'], cfg, project):
            out[line['name']] = line['set']
    ruled = KINDS[kind]['ruled'](pdir) if out and pdir else ()
    return {k: v for k, v in out.items() if k not in ruled}


def used_line(kind, pdir, who='your'):
    """One line for the storyboard and the critic: which numbers of the card this video was made with ('' = none)."""
    got = in_use(kind, pdir)
    what = {x['name']: x['what'].replace('his face', f'{who} face') for x in lines_of(kind)}
    return f'made with {who} {kind} card: ' + '; '.join(f'{what[k]}: {say(k, v)}' for k, v in got.items()) if got else ''


# ---------------------------------------------------------------- numbers to words and back

def unit_of(name):
    return next((u for rows in KINDS.values() for n, _, _, _, u in rows['lines'] if n == name), '')


def say(name, v):
    """A number of this line in words."""
    if v is None:
        return '-'
    if isinstance(v, str):
        return v
    unit = unit_of(name)
    if isinstance(v, (list, tuple)):
        return f'{v[0]:g} to {v[1]:g} {unit}'
    return f'{v:g} {unit}'.strip()


def parse(line, text):
    """A number he gives (`--override face_s=1-2.5`) -> (value, a note when EditKaro's limits hold it), or dies with what is wrong."""
    text = str(text).strip().lower()
    if line['how'] == 'which':
        if text not in line['limits']:
            die(f"{line['name']}: one of {', '.join(line['limits'])}")
        return text, ''
    got = [float(x) for x in re.findall(r'\d+(?:\.\d+)?', text)]
    if len(got) != (2 if line['how'] == 'range' else 1):
        die(f"{line['name']}: " + ('two numbers, like 1-2.5' if line['how'] == 'range' else 'one number, like 1.7'))
    lo, hi = line['limits']
    held = [round(min(hi, max(lo, x)), 3) for x in sorted(got)]
    note = '' if held == sorted(got) else f'held at {say(line["name"], held if line["how"] == "range" else held[0])}: EditKaro goes from {lo:g} to {hi:g}'
    return (held if line['how'] == 'range' else held[0]), note


# ---------------------------------------------------------------- one line from all videos

def worked_out(line, per):
    """What the videos say about this line: {'middle', 'lowest', 'highest', 'examples', 'videos', 'minutes', 'value': EditKaro's number for it or None,
    'tell': '' | 'few' | 'mixed' | 'not measured', 'held': the number before EditKaro's limits}. per: [numbers of one video]; every video counts the same."""
    from .stylecard import weighted_quantile
    have = [p[line['name']] for p in per if line['name'] in p]
    out = {'middle': None, 'lowest': None, 'highest': None, 'examples': 0, 'videos': len(have), 'value': None, 'tell': 'not measured'}
    if not have:
        return out
    if line['how'] == 'which':
        total = {}
        for h in have:
            for k, n in h['which'].items():
                total[k] = total.get(k, 0) + n
        n, top = sum(total.values()), max(total, key=total.get, default=None)
        out.update(examples=n, videos=sum(1 for h in have if h['which']), middle=top, share=round(total[top] / n, 2) if n else None, seen=total)
        few = out['videos'] < VIDEOS_LEAST or n < MOMENTS_LEAST
        out['tell'] = 'few' if few else 'mixed' if out['share'] < HABIT else ''
        return {**out, 'value': None if out['tell'] else top}
    if line['how'] == 'rate':
        rates, minutes = [h['count'] / max(1e-6, h['minutes']) for h in have], sum(h['minutes'] for h in have)
        out.update(examples=sum(h['count'] for h in have), minutes=round(minutes, 1), middle=round(float(np.median(rates)), 2), lowest=round(min(rates), 2),
                   highest=round(max(rates), 2))
        few = len(have) < VIDEOS_LEAST or minutes < MINUTES_LEAST or line['name'] == 'zoom_per_min' and out['examples'] < ZOOMS_LEAST
        got = out['middle']
    else:
        have = [h for h in have if h['values']]
        vs = [v for h in have for v in h['values']]
        ws = [1 / len(h['values']) for h in have for _ in h['values']]
        out.update(examples=len(vs), videos=len(have))
        if not vs:
            return {**out, 'tell': 'few'}

        def q(x):
            v = weighted_quantile(vs, ws, x)
            return round(v, 2 if v < 5 else 1)
        out.update(middle=q(0.5), lowest=q(0.1), highest=q(0.9))
        few = len(have) < VIDEOS_LEAST or len(vs) < MOMENTS_LEAST
        got = {'mid': out['middle'], 'low': out['lowest'], 'range': [out['lowest'], out['highest']]}.get(line['how'])
        if line['how'] == 'more':
            against = [v for h in have for v in h.get('against') or []]
            few = len(have) < VIDEOS_LEAST or len(vs) + len(against) < MOMENTS_LEAST or min(len(vs), len(against)) < 5
            got = round(out['middle'] / float(np.median(against)), 2) if against else None
            out.update(examples=len(vs) + len(against), middle=got, lowest=None, highest=None)
    out['tell'] = 'few' if few or got is None else ''
    if out['tell']:
        return out
    lo, hi = line['limits']
    if line['how'] == 'range':
        value = [round(min(hi, max(lo, x)), 2) for x in got]
        value = value if value[1] - value[0] >= 0.5 else [value[0], round(min(hi, value[0] + 0.5), 2)]
        value = value if value[1] - value[0] >= 0.5 else [round(hi - 0.5, 2), hi]
    else:
        value = round(min(hi, max(lo, got)), 2)
    if value != got:
        out['held'] = got
    return {**out, 'value': value}


def same(a, b):
    """Is this number as good as EditKaro's own?"""
    if a is None or b is None or isinstance(a, str) or isinstance(b, str):
        return a is not None and a == b
    a, b = np.atleast_1d(np.asarray(a, float)), np.atleast_1d(np.asarray(b, float))
    return len(a) == len(b) and bool(np.all(np.abs(a - b) <= SAME * np.maximum(np.abs(b), 1e-6)))


# ---------------------------------------------------------------- measuring the videos

def measure_all(nd, redo=None):
    """Every video of the list, one after the other, each in a process of its own; what is measured stays measured."""
    from .style import all_videos, sources
    kind = nd.name
    vids = all_videos(sources(nd))
    if not vids:
        die(f'no video yet: python run.py style {kind} --add "<link>" (a link to one video, a channel, or a file on this computer)')
    failed = 0
    for n, (c, v) in enumerate(vids, 1):
        wd = nd / 'work' / v['id']
        wd.mkdir(parents=True, exist_ok=True)
        print(f"-> {n}/{len(vids)} {c['slug']}: {(v.get('title') or v['id'])[:70]}", flush=True)
        if redo in ('shots', 'sounds', 'words'):        # (all of it is one look at the video here)
            (wd / 'kind.json').unlink(missing_ok=True)
        if not one(nd, wd, c, v):
            failed += 1
    todo = [nd / 'work' / v['id'] for _, v in vids if (nd / 'work' / v['id'] / 'input.txt').exists() and not (nd / 'work' / v['id'] / 'labels.json').exists()]
    if failed:
        print(f'   ! {failed} video(s) could not be measured: the same command tries them again')
    if todo:
        print('next: one editkaro-style-analyst helper per video (at most 3 at a time), prompt e.g.\n'
              f'   "{KINDS[kind]["one"].capitalize()}. Packet: {todo[0] / "input.txt"}"   ({len(todo)} to do), then  python run.py style {kind} --card')
    elif len(vids) > failed:
        print(f'next: python run.py style {kind} --card')


def one(nd, wd, c, v):
    """One video: fetched when it isn't here, measured. Looked at again in 720p, once, when his face was too small to be found."""
    m, doc = measurer(nd.name), load_json(wd / 'kind.json', {}) or {}
    if doc.get('v') == m.V and (wd / 'input.txt').exists():
        print('   already measured')
        return True
    from .style import download
    for lines in (480, 720):
        if v.get('file'):
            path = Path(v['file'])
            if not path.is_file():
                print(f'   ! the file is gone: {path}')
                return False
            wav = wd / 'audio16k.wav'
            if not wav.exists():
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(path), '-vn', '-ac', '1', '-ar', '16000', str(wav)], stdin=subprocess.DEVNULL)
        else:
            if not download(wd, v['id'], lines):
                return False
            path = wd / f'video_{lines}p.mp4'
        r = subprocess.run([sys.executable, '-X', 'utf8', '-m', f'editkaro.{KINDS[nd.name]["measure"]}', str(wd), c['slug'], str(path)], cwd=ROOT)
        doc = load_json(wd / 'kind.json', {}) or {}
        if r.returncode != 0 or not doc:
            print('   ! measuring it failed')
            return False
        if v.get('file') or lines == 720 or doc.get('player') and (doc.get('seen') or 0) >= m.SEEN_LEAST:
            break
        print('   his face is too small to be found often enough in 480p: once more in 720p ...')
        (wd / 'video_480p.mp4').unlink(missing_ok=True)
    if v.get('file') and (doc.get('lines_high') or 480) < 400:
        print(f"   ! a small copy ({doc['lines_high']} lines): his face is hard to read in it, its numbers are only a hint")
    return True


# ---------------------------------------------------------------- the card

def names_in(src):
    """The names that never go into the card: of the channels, the videos and who made them (sources.json stays on this computer)."""
    raw = [x for c in src.get('channels') or [] for x in (c.get('name'), c.get('url'), *(v.get('title') for v in c.get('videos') or []))] + \
          [x for v in src.get('videos') or [] for x in (v.get('channel'), v.get('title'), v.get('url'))]
    return [str(x).strip().lower() for x in raw if x and len(str(x).strip()) >= 3]


def clean(text, names):
    """A helper's sentence for the card, or None when it names somebody or has a link."""
    t = str(text or '').strip()
    low = t.lower()
    if not t or 'http' in low or 'www.' in low or '@' in low or any(re.search(r'(?<!\w)' + re.escape(n) + r'(?!\w)', low) for n in names):
        return None
    return t


def make(nd, keep_videos=False):
    """style.json and style.md of this kind, from what was measured. What he said yes to before stays as it was."""
    from .style import all_videos, sources
    kind, src = nd.name, sources(nd)
    m, names, per, habits, games, extra, used, bare, small = measurer(kind), names_in(src), [], [], [], [], [], [], []
    minutes = moments = 0
    for c, v in all_videos(src):
        wd = nd / 'work' / v['id']
        doc, labels = load_json(wd / 'kind.json', {}) or {}, load_json(wd / 'labels.json')
        if not doc:
            continue
        wrong = m.wrong_labels(doc, labels) if labels is not None else []
        if wrong:
            die(f"{wd / 'labels.json'}: " + '; '.join(wrong[:6]))
        per.append(m.numbers(doc, labels))
        extra.append(m.also(doc, labels))
        used.append(c['slug'])
        minutes += doc['duration'] / 60
        moments += len(doc.get('moments') or [])
        bare += [c['slug']] if labels is None else []
        small += [c['slug']] if (doc.get('lines_high') or 480) < 400 else []
        games += [g for g in [clean((labels or {}).get('game'), names)] if g and g not in games]
        habits += [{'from': c['slug'], 'text': t} for h in (labels or {}).get('habits') or [] if (t := clean(h, names))]
    if not per:
        die('nothing measured yet: run without --card first')
    old = load_json(nd / 'style.json', {}) or {}
    before = {x['name']: x for x in old.get('lines') or []} if old.get('kind') == kind else {}
    rows = []
    for line in lines_of(kind):
        was = before.get(line['name'], {})
        rows.append({'n': line['n'], 'name': line['name'], **worked_out(line, per), 'use': bool(was.get('use')), 'set': was.get('set'), 'yes': was.get('yes'),
                     'his': was.get('his')})
    card = {'version': CARD_V, 'kind': kind, 'niche': kind, 'made': datetime.date.today().isoformat(),
            'measured': {'videos': len(per), 'minutes': round(minutes, 1), 'moments': moments, 'from': sorted(set(used)), 'games': games,
                         'without_labels': bare, 'small_copies': small},
            'lines': rows, 'also': m.summed(extra), 'habits': (old.get('habits') or []) if before else [], 'habits_seen': habits,
            'confirmed': old.get('confirmed') if before else None}
    write(nd, card)
    if bare:
        print(f"   ! {', '.join(bare)}: no helper has looked at it yet, so its memes and joke captions are not counted")
    if not keep_videos:
        for p in [q for pat in ('video_*p.mp4', 'audio16k.wav') for q in (nd / 'work').glob(f'*/{pat}')]:
            p.unlink()                                  # (only what was fetched; a file of his is never touched)
    print(render(card))
    return card


def write(nd, card):
    save_json(nd / 'style.json', card)
    (nd / 'style.md').write_text(render(card), encoding='utf-8')


def load(nd):
    card = load_json(nd / 'style.json', {}) or {}
    if card.get('kind') != nd.name:
        die(f'no {nd.name} card yet: python run.py style {nd.name} --add "<link>", then without --add to measure, then --card')
    return card


def offered(row):
    """The number a yes would use: his own (--override), else the measured one."""
    return row['his']['value'] if row.get('his') else row.get('value')


def change(row, now, words, beaten=None):
    """The last column: what would change, or why nothing does."""
    v = offered(row)
    if row.get('use') and row.get('set') is not None and (v is None or same(v, row['set'])):
        return f"IN USE since your yes of {str(row['yes'])[:10]}: {say(row['name'], row['set'])}" + (f' (now {beaten} is stronger)' if beaten else '')
    more = f" (in use: {say(row['name'], row['set'])})" if row.get('use') and row.get('set') is not None else ''
    if v is None:
        why = {'few': 'too few to tell', 'mixed': 'no clear habit', 'not measured': 'not measured'}[row['tell']]
        return f'nothing: {why}' + more
    if same(v, now) and not more:
        return 'nothing: the same'
    held = ''
    if row.get('held') is not None and not row.get('his'):
        less = np.mean(row['held']) < np.mean(v)
        held = f" (these videos: {'never' if not np.any(row['held']) else say(row['name'], row['held'])}; EditKaro goes no {'lower' if less else 'further'})"
    his = f" (your number: {row['his'].get('why') or 'no reason given'})" if row.get('his') else ''
    return f"{words} -> {say(row['name'], v)}" + held + his + more + (f' (but {beaten} is stronger)' if beaten else '')


def seen(row, how):
    """The middle column: what these videos do."""
    if row['tell'] == 'not measured':
        return '-'
    n = f"{row['examples']} in {row['videos']} video" + ('s' if row['videos'] != 1 else '')
    if how == 'which':
        got = ', '.join(f'{k} {v}' for k, v in sorted((row.get('seen') or {}).items(), key=lambda x: -x[1]))
        return f'{got} ({n})' if got else f'none ({n})'
    if not row['middle']:
        return f'none ({n})' if row['middle'] is None else f"never, in {row['videos']} videos"
    return f"{say(row['name'], row['middle'])}" + (f" ({row['lowest']:g} to {row['highest']:g})" if row['lowest'] is not None and row['lowest'] != row['highest'] else '') + f", {n}"


def render(card):
    """style.md: the table."""
    kind, m = card['kind'], card['measured']
    now, how, cfg = KINDS[kind]['now'](), {x['name']: x for x in lines_of(kind)}, settings()
    L = [f"# Style card: {kind} (measured {card['made']} from {m['videos']} video{'s' if m['videos'] != 1 else ''}, {fmt_ts(m['minutes'] * 60).split('.')[0]}"
         + (f"; {', '.join(m['games'])}" if m.get('games') else '') + ')', '',
         'Nothing changes before your yes, and only the lines you say yes to.', '',
         '| # | What | EditKaro now | These videos | What would change |', '|---|---|---|---|---|']
    for row in card['lines']:
        words = now[row['name']][1]
        L.append(f"| {row['n']} | {how[row['name']]['what']} | {words} | {seen(row, how[row['name']]['how'])} | "
                 f"{change(row, now[row['name']][0], words, KINDS[kind]['beaten'](row['name'], cfg, None))} |")
    ready = [str(r['n']) for r in card['lines'] if can(r, now)]
    L += ['', f"Lines with a new number: {', '.join(ready) if ready else 'none'}. Your yes: python run.py style {kind} --confirm "
          + (','.join(ready[:3]) if ready else '1,3') + ' (or: all). Another number: --override face_times=1.7 --why "...". Back to before: --override <line> --off.', '',
          measurer(kind).also_words(card.get('also') or {}) + ' ' + KINDS[kind]['not']]
    if card.get('habits'):
        L += ['', '**Habits:**'] + [f'- {h}' for h in card['habits']]
    elif card.get('habits_seen'):
        L += ['', '**Seen by the helpers (nothing changes by it):**'] + [f"- {h['from']}: {h['text']}" for h in card['habits_seen'][:20]]
    if m.get('small_copies'):
        L += ['', f"({', '.join(m['small_copies'])}: measured on a small copy, only a hint.)"]
    if m.get('without_labels'):
        L += ['', f"({', '.join(m['without_labels'])}: no helper has looked yet, memes and joke captions are not counted.)"]
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------- his yes

def can(row, now):
    """Is there something new to say yes to?"""
    v = offered(row)
    return v is not None and not (row.get('use') and same(v, row.get('set'))) and (bool(row.get('his')) or bool(row.get('use')) or not same(v, now[row['name']][0]))


def pick(card, spec):
    """The rows he names: "1,3,4", "face_times", "2-5"; or dies with what isn't there."""
    out = []
    for x in re.split(r'[\s,;]+', str(spec).strip().lower()):
        span = re.fullmatch(r'(\d+)-(\d+)', x)
        for y in ([str(k) for k in range(int(span[1]), int(span[2]) + 1)] if span else [x] if x else []):
            row = next((r for r in card['lines'] if y in (str(r['n']), r['name'])), None)
            if not row:
                die(f'there is no line "{y}" on the card (1 to {len(card["lines"])}, or a name like face_times)')
            out += [row] if row not in out else []
    return out


def confirm(nd, spec=''):
    """His yes to some lines (spec "1,3,4" | "all"); without them the table once more."""
    card = load(nd)
    now = KINDS[nd.name]['now']()
    if not str(spec or '').strip():
        print(render(card))
        print(f'-> say which lines: python run.py style {nd.name} --confirm 1,3,4   ("all" = every line with a new number)')
        return []
    rows = [r for r in card['lines'] if can(r, now)] if str(spec).strip().lower() == 'all' else pick(card, spec)
    if not rows:
        die('no line has a new number to say yes to')
    none = [r for r in rows if offered(r) is None]
    if none:
        why = {'few': 'too few to tell', 'mixed': 'no clear habit', 'not measured': 'not measured'}
        die('no number for ' + ', '.join(f"{r['n']} ({r['name']}: {why[r['tell']]})" for r in none) + '. Add more videos, or give one: --override <line>=<number>')
    stamp = datetime.datetime.now().isoformat(timespec='seconds')
    for r in rows:
        if not (r.get('use') and same(offered(r), r.get('set'))):
            r.update(use=True, set=offered(r), yes=stamp)
    card['confirmed'] = stamp[:10]
    write(nd, card)
    for r in rows:
        beaten = KINDS[nd.name]['beaten'](r['name'], settings(), None)
        print(f"-> {r['n']} {r['name']}: {say(r['name'], r['set'])}, for videos begun from now on" + (f' (but {beaten} is stronger: it wins)' if beaten else ''))
    if not settings().get('style_by_kind', True):
        print('   ! "style_by_kind" is false in your settings: the card is not used until you take that out')
    return rows


def override(nd, spec, why='', off=False):
    """Another number for one line (it still needs his --confirm), or with off this line (or all of them) as EditKaro does it."""
    card = load(nd)
    if off:
        rows = pick(card, spec) if spec else [r for r in card['lines'] if r.get('use') or r.get('his')]
        for r in rows:
            r.update(use=False, his=None)
        write(nd, card)
        print('-> as before: ' + (', '.join(r['name'] for r in rows) if rows else 'no line was in use'))
        return rows
    if '=' not in spec:
        die('--override needs LINE=NUMBER, for example face_times=1.7 (or --override face_times --off)')
    field, text = spec.split('=', 1)
    row = pick(card, field)[0]
    value, note = parse(next(x for x in lines_of(nd.name) if x['name'] == row['name']), text)
    row['his'] = {'value': value, 'why': why, 'date': datetime.date.today().isoformat()}
    write(nd, card)
    print(f"-> {row['n']} {row['name']}: {say(row['name'], value)}" + (f' ({note})' if note else '') + f"; it counts after  python run.py style {nd.name} --confirm {row['n']}")
    return [row]


def redo_labels(nd):
    for wd in (nd / 'work').glob('*'):
        (wd / 'labels.json').unlink(missing_ok=True)
    print('labels removed: run the style-analyst helpers again, then --card')


def run(nd, a):
    """`python run.py style <kind> ...` for a kind with a card of its own (style.main)."""
    if a.override or a.off:
        override(nd, a.override, a.why, a.off)
        if a.confirm and not a.off:                     # (both in one command: his number and his yes)
            confirm(nd, a.confirm)
    elif a.confirm is not None:
        confirm(nd, a.confirm)
    elif a.compare:
        from .stylecompare import compare
        compare(nd.name, a.compare, a.start, a.end)
    elif a.show:
        card = load(nd)
        write(nd, card)
        print(render(card))
    elif a.redo == 'labels':
        redo_labels(nd)
    elif a.card or a.redo == 'card':
        make(nd, keep_videos=a.keep_videos)
    else:
        measure_all(nd, redo=a.redo)
