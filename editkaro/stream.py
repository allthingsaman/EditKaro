"""EK-030 "Edit this stream, 10 minutes": the best parts of a whole live stream, as one story.

    python run.py stream "<link or file>" --to 10     the whole stream is fetched once, its words are written down, it is looked
                                                       through quickly; then: what the helpers read
    python run.py stream "<a channel's link>" --list    all its streams: how long, what of each can be used (EK-034)
    python run.py stream <stream>                      the next step: the helpers' scenes checked, then the choice, then the list
    python run.py stream <stream> --listen             the careful words of the ticked scenes, while he looks at the list (EK-034)
    python run.py stream <stream> --open               the list as a page: a picture, why it is good and a tick box a scene
    python run.py stream <stream> --keep 3,8           his change: 3 and 8 are left out of the video (--take 5: that one is in)
    python run.py stream <stream> --approve            his yes: the ticked scenes become a project of their own
    python run.py stream <stream> --more               is there another video in it? (EK-046; morevideos.py)
    python run.py stream <stream> --video 2            that video's own list, with --keep, --take, --approve, --undo (--other = --video 2)
    python run.py stream <stream> --videos one         "only one video from this stream" (auto = look for more, as settings.json "stream_videos")
    python run.py stream <stream> --chat               its chat, fetched again (kept without names; `stream` does it once by itself)
    python run.py stream <stream> --undo               back to the list; the project made from it is kept aside

How: `streamscan.py` marks what is loud, what moves, his smiles and the game's own words; helpers (editkaro-stream-reader) read
about 25 minutes each, with pictures, and write down its scenes: what happens, how strong it is, what must be known before it. One
helper then chooses from all of them: one story, in the order it happened, no payoff without its setup, ending on the payoff. This
file does the sums (how long a scene plays when it is cut tightly) and checks the rules; he ticks; nothing is cut before his yes.

EK-034, two listens: before anything is heard, `quicklook.py` finds the muted parts and the break screens (never written down). Then a
quick listen to the whole stream (`quickwords.py`), good enough to choose from; the ticked scenes are heard again the careful way
before the video's project is made, so its words are exactly as good as a normal recording's.

Then the scenes become the parts of a normal project next to this one ("<stream>-10min": stretches of the same file, nothing is
copied or written down again), and the gaming edit goes on from there: `takes`, cut.json, the plan, the storyboard. Every time he is
told is his stream's own. A length only: no word of a scene is lost for good, `keep #12` brings a middle back.
"""
import argparse
import hashlib
import html
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np

from .common import (OUTPUT, die, fmt_size, fmt_ts, imread, imwrite, load_json, own_clock, preferences_block, project_dir, save_json, settings)
from . import autopilot, gameplay, modes, opening, scenestart
from .shorten import numbers, parse_minutes

PART_S = 1500.0               # a helper reads about this much of the stream (the breaks don't count)
PART_LOOK_S = 150.0           # its edge is moved up to this far, to the longest pause there
BEFORE_S = 90.0               # the last lines of the part before, for its beginning
PIC_S = 12.0                  # a picture of the stream this often on the sheets
COLS, ROWS, CW, CH, BAR = 5, 6, 320, 180, 18
KINDS = {'funny': 'funny', 'fail': 'it goes wrong', 'win': 'a win', 'tense': 'tension', 'story': 'a step of the story',
         'talk': 'talk with the viewers', 'nothing': 'nothing'}
AIR_S = 3.0                   # this much stays around a scene (never into a word of the next one)
END_WAIT_S, AFTER_END_S = 1.5, 0.5      # an end the choice wrote itself waits this long for his sentence, and this much stays after it
SNAP_S = 10.0                 # a scene's edge inside a sentence is moved to the sentence's own edge, at most this far
LEAST_S = 6.0                 # a scene shorter than this is no scene
JOIN_S = 2.0                  # two scenes this near are one stretch of the file: no cut for a breath
OVER, UNDER = 1.08, 0.92      # the length is met between these shares of what he asked for
CLOSER = 1.16                 # `cut` looks closer than the list and finds more that happens (his stream: 597 s said, 695 s played)
WORDS_S = {'cuda': (0.5, 0.7), 'cpu': (1.5, 4.0)}      # seconds a second of stream for its words (his 2:34:07: 0.67 on the card)
QUICK_S = (0.15, 0.27)        # the same for the quick listen on the card (EK-034), the look before it with it
FETCH_S = 1 / 20              # the download (his: 13 minutes came in 40 s; a slow line takes longer)
JUMP_S = 90.0                 # more than this gone between two scenes: a place card may be needed ("Thodi der baad: hospital")
BEEP_S = 1.0                  # the TV beep after the opening
SPARE_S = 30.0                 # of a longest length this much is kept free: the memes stop the video for some seconds
LENGTH = '10-15'               # a video from a stream when he names no length (his wish of 26 Dec 2026: never longer than 15 minutes)
MANY = 1.25                   # "there are 14 good minutes": said when there is this much more than he asked for
OPENING_MOST, OPENING_S = 4, (8.0, 30.0)
LEFT_SHOWN = 6


# ---------------------------------------------------------------- the stream comes in

def folder(pdir):
    return Path(pdir) / 'stream'


def _project(pdir):
    return load_json(Path(pdir) / 'project.json', {}) or {}


def span_of(to):
    """EK-040: "10-15" (or "10 to 15"): (600.0, 900.0), the good scenes decide between the two; one length: (600.0, 600.0); None = no length."""
    m = re.fullmatch(r'\s*([\d:.]+)\s*(?:minutes?|min)?\s*(?:-|\u2013|to)\s*([\d:.]+)\s*(?:minutes?|min)?\s*', str(to or ''))
    a, b = (parse_minutes(m.group(1)), parse_minutes(m.group(2))) if m else (parse_minutes(to),) * 2
    return (a, b) if a and b and a <= b else None


def target_of(project):
    """The length asked for; of two, the shorter one."""
    s = span_of((project.get('stream_whole') or {}).get('to'))
    return s and s[0]


def asked(doc):
    """The length as he asked for it: "10:00", or "10:00 to 15:00"."""
    s = doc.get('span') or [doc.get('target')] * 2
    return own_clock(s[0]) if s[0] == s[1] else f'{own_clock(s[0])} to {own_clock(s[1])}'


def within(span, wanted):
    """The length to aim at when two were given: what the chosen scenes come to, never under the first, and so that nothing `fit` adds (nor
    the memes that stop the video) brings it over the second."""
    lo, hi = span
    return lo if lo == hi else round(max(lo, min(wanted, (hi - SPARE_S) / OVER)), 1)


def link_size(url):
    """(bytes, seconds) of the stream behind a link, None for what the site doesn't say."""
    from .youtube import run
    r = run('--no-playlist', '--skip-download', '-f', 'bv*[height<=1080]+ba/b[height<=1080]/b', '--print',
            '%(filesize,filesize_approx)s %(duration)s %(tbr)s', url, timeout=180, tell=False)

    def number(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None
    got = [number(x) for x in ((r.stdout or '').strip().splitlines() or [''])[-1].split()]
    size, length, tbr = (got + [None] * 3)[:3]
    return size or (tbr * 125 * length if tbr and length else None), length


def what_is(url):
    """EK-042, "edit this: <link>": a line that says which command the link is for (a past live stream, or a video like any other)."""
    from .youtube import run
    r = run('--no-playlist', '--skip-download', '--print', '%(live_status)s %(duration)s', url, timeout=120, tell=False)
    got = ((r.stdout or '').strip().splitlines() or [''])[-1].split()
    live, length = (got + ['', ''])[:2]
    if live in ('is_live', 'is_upcoming'):
        return '-> this stream is still running (or has not begun): it can be edited when it is over'
    if live == 'was_live' or 'twitch.tv/videos/' in str(url):
        return f"-> a live stream{f' of {own_clock(float(length))}' if re.fullmatch(r'[0-9.]+', length) else ''}: python run.py stream \"{url}\" --to 10-15"
    if live or length:
        return f"-> a normal video{f' of {own_clock(float(length))}' if re.fullmatch(r'[0-9.]+', length) else ''}, no live stream: python run.py ingest \"{url}\""
    return '-> the site did not say: more than an hour of a game with his webcam is most likely a stream'


def enough_room(size, free, path):
    """Stops before the download when the disk is too small: the stream's size, and as much again to work with."""
    if size and free < 2 * size:
        die(f'the whole stream is about {fmt_size(size)} and the edit needs as much again to work with: {fmt_size(2 * size)} free on '
            f'the disk of {path}, only {fmt_size(free)} are. Make room first, or name a piece: python run.py ingest "<link>" --from '
            '1:02:00 --to 1:32:00')


def wait_line(length, link=True):
    """How long until the list is there: said before anything starts, so he can leave it alone."""
    from .gpu import pick_device
    from .quickwords import wanted
    on = pick_device()
    lo, hi = (length * (x + (FETCH_S if link else 0.0)) / 60 + (10 if wanted() else 5) for x in (QUICK_S if wanted() else WORDS_S[on]))

    def said(m):
        return f'{5 * max(1, round(m / 5)):.0f} minutes' if m < 100 else f'{round(m / 30) / 2:g} hours'
    a, b = said(lo), said(hi)
    much = a if a == b else f"{a.split()[0]} to {b}" if a.split()[1] == b.split()[1] else f'{a} to {b}'
    return (f'-> about {much} until the list of the best parts is there, most of it for writing down the words'
            + ('' if on == 'cuda' else ' (no NVIDIA card here, so the processor does it)') + '. Nothing is needed from you before that.')


def words_from(pdir, where):
    """The words of another copy of this stream (another site's, or written down elsewhere) with their times in this one: a folder
    with words.json (EK-034). Refused when the two don't fit; they count as quick words."""
    from . import quicklook, quickwords as qw, transcribe as tr
    f = next((p for p in (Path(where), Path(where) / 'words.json', Path(where) / 'transcript' / 'words.json') if p.is_file()), None)
    words = load_json(f) if f else None
    if not words:
        die(f'no words.json in {where}')
    p = _project(pdir)
    speech = quicklook.of_project(pdir, p, quiet=True)['speech']
    got, how = quicklook.fit_words(words, max(w['e'] for w in words) + 5.0, speech, float(p['duration']))
    if got is None:
        print(f'!! the words in {where} are not used: {how}')
        return False
    p.update(language=p.get('language') or tr.HINGLISH, asr_model=p.get('asr_model') or 'another copy of this stream')
    save_json(Path(pdir) / 'project.json', p)
    got = tr.with_parts(got, p['sources'])
    tr.write_transcript(Path(pdir), got, p)
    save_json(Path(pdir) / 'transcript' / 'heard.json', {'quick': True, 'model': 'another copy', 'from': str(where), 'shifts': how, 'careful': [],
                                                         'unheard': qw.unheard(speech, got)})
    print(f'-> {len(got)} words taken from {where}: ' + '; '.join(f'{own_clock(a)}-{own_clock(b)} moved by {-d:+.1f} s' for a, b, d in how))
    return True


def start(what, to=None, name=None, lang=None, words=None):
    """The whole stream as a project: fetched, looked at, its words, its webcam. -> its folder. Safe to run again."""
    from .ingest import ingest, is_url
    from .gamecam import after_ingest
    from . import chat, quicklook, quickwords, transcribe
    if is_url(what):
        old = next((p for p in OUTPUT.glob('*/project.json') if (load_json(p, {}) or {}).get('stream_whole', {}).get('link') == what), None)
        if old:
            pdir = old.parent
        else:
            size, length = link_size(what)
            OUTPUT.mkdir(exist_ok=True)
            seen_first = quicklook.of_video(quicklook.video_id(what)) if quicklook.video_id(what) else None
            if isinstance(seen_first, dict):             # (its sound and small pictures tell more than its length: said before the big download)
                print('\n'.join(quicklook.told(seen_first)), flush=True)
            enough_room(size, shutil.disk_usage(OUTPUT).free, OUTPUT)
            if size or length:
                print(f"-> the stream is {own_clock(length or 0)} long" + (f', about {fmt_size(size)}' if size else ''), flush=True)
            name = name or 'stream-' + (re.findall(r'[\w-]{6,}', what.split('?')[0]) or [hashlib.sha1(what.encode()).hexdigest()[:8]])[-1]
            if length:
                print(wait_line(length), flush=True)
            pdir = ingest([what], name)
    else:
        pdir = ingest([what], name)
        if not (pdir / 'transcript' / 'words.json').exists():
            print(wait_line(float(_project(pdir)['duration']), link=False), flush=True)
    p = _project(pdir)
    p.setdefault('stream_whole', {}).update({'to': to} if to else {}, **({'link': what} if is_url(what) else {}))
    for s in p['sources']:                              # (every time he is told: "1:03:20 in your 2:34:07 stream")
        s.setdefault('stream_s', round(float(s.get('file_duration') or s['duration']), 1))
    look = quicklook.of_project(pdir, p)
    p['nothing'] = quicklook.nothing(look)
    save_json(pdir / 'project.json', p)
    if words and not (pdir / 'transcript' / 'words.json').exists():
        words_from(pdir, words)
    if not lang and not (pdir / 'transcript' / 'words.json').exists():
        lang = quickwords.spoken(pdir)                  # (the game's own English must not make him "English")
    if not (quickwords.wanted() and quickwords.run(pdir, lang)):
        transcribe.run(pdir, lang=lang)
    else:                                               # (the sounds, laughs and shots: transcribe does them for the careful way)
        from . import sound
        sound.ensure(pdir)
    after_ingest(pdir)
    chat.ensure(pdir)
    if entertains(p):                                       # EK-041: the memes are fresh before the edit needs them
        from . import funfill, funfresh, funlook, funshelves
        funlook.beside()                                    # EK-045: ... and so is what people laugh about now
        if not funfill.beside(pdir):                        # EK-049: an empty library gets its first set
            funfresh.beside()
            funshelves.beside()                            # EK-054: film lines the shelves still miss
    return pdir


# ---------------------------------------------------------------- what the helpers read

class Whole:
    """Everything known of the stream: words, lines, marks, breaks."""

    def __init__(self, pdir, quiet=False):
        from . import streamscan as ss
        self.pdir, self.project = Path(pdir), _project(pdir)
        self.words = load_json(self.pdir / 'transcript' / 'words.json') or []
        self.lines = load_json(self.pdir / 'transcript' / 'sentences.json') or []
        if not self.words:
            die(f'no words written down yet: python run.py stream {self.pdir.name}')
        self.total = float(self.project['duration'])
        self.arrays = ss.scan(self.pdir, self.project, quiet)
        self.look = ss.looks(self.pdir, self.project, quiet)
        self.breaks = ss.breaks(self.arrays, self.look, self.words, self.total)
        for a, b, *_ in self.project.get('nothing') or []:    # EK-034: what the look before the listening found
            self.breaks = joined_breaks(self.breaks, a, b)
        from .quickwords import heard
        self.unheard = [tuple(u) for u in heard(self.pdir).get('unheard') or []]
        sounds = load_json(self.pdir / 'sounds.json', {}) or {}
        self.marks = ss.marks(self.pdir, self.arrays, self.look, sounds, self.breaks, self.total)
        # EK-051: where he plays and says little: a mark, and closer pictures for the reader
        self.play = gameplay.stretches(self.arrays, self.look, self.words, self.breaks, self.total, sounds.get('laughter') or [], self.unheard,
                                       gameplay.bars(self.pdir, self.project)) if gameplay.on(self.project) else []
        self.marks += gameplay.marks(self.play)
        self.close = gameplay.closer(self.play, sum(b - a for a, b in live(self.total, self.breaks)), PIC_S)
        from . import chat                                  # EK-041: what viewers wrote and he answered, next to his lines
        self.marks = sorted([*self.marks, *chat.marks((load_json(chat.file_of(self.pdir), {}) or {}).get('messages') or [], self.words, 0.0, self.total)], key=lambda m: m[0])

    def plays(self, a, b, skip=(), show=()):
        from .gamecut import TIGHT_S
        from .streamscan import plays
        skip = [(x[0], x[1]) for x in skip]
        most = plays(a, b, [{'s': a, 'e': b}], {}, TIGHT_S, skip) if skip else b - a
        said = plays(a, b, self.words, self.look, TIGHT_S, skip)
        # (EK-051: the best seconds of the gameplay are held as they are: nothing more is found in them)
        more = plays(a, b, self.words, self.look, TIGHT_S, skip, show) - said if show else 0.0
        return round(min(most, CLOSER * said + more), 1)


def joined_breaks(rows, a, b):
    """A stretch more among the break screens, overlaps joined."""
    out = []
    for x, y in sorted([*rows, (float(a), float(b))]):
        if out and x <= out[-1][1] + 1.0:
            out[-1] = (out[-1][0], max(out[-1][1], y))
        else:
            out.append((x, y))
    return out


def live(total, gone):
    """[(a, b)] of the stream without its break screens."""
    from .gamecut import empties
    return [(a, b) for a, b in empties([(a, b, '') for a, b in gone], total) if b - a >= LEAST_S]


def parts_of(w):
    """[(a, b)]: about PART_S of stream each, off the breaks, split at the longest pause near the edge."""
    out = []
    for a, b in live(w.total, w.breaks):
        n = max(1, round((b - a) / PART_S))
        at = a
        for k in range(1, n):
            want, best = a + (b - a) * k / n, None
            near = [x for x in w.words if want - PART_LOOK_S <= x['e'] <= want + PART_LOOK_S]
            for x, y in zip(near, near[1:]):
                gap = y['s'] - x['e']
                if best is None or gap > best[0]:
                    best = (gap, (x['e'] + y['s']) / 2)
            cut = best[1] if best else want
            out.append((round(at, 1), round(cut, 1)))
            at = cut
        out.append((round(at, 1), round(b, 1)))
    joined = []                                         # (a few minutes between two breaks go with their neighbour)
    for a, b in out:
        if joined and (b - a < PART_S / 4 or joined[-1][1] - joined[-1][0] < PART_S / 4):
            joined[-1] = (joined[-1][0], b)
        else:
            joined.append((a, b))
    return joined


def _marks_text(marks):
    return ' '.join(f'[{own_clock(t)} {what}]' for t, what in marks)


def part_text(w, a, b):
    """The lines of a..b with the marks between them in time order."""
    # EK-034: somebody speaks and the quick listen heard no word: the helper looks at the picture there
    more = [(x, '(speech, unclear)') for x, y in getattr(w, 'unheard', ()) if a <= x < b and y - x >= 2.0]
    more += gameplay.begun(getattr(w, 'play', ()), a)
    out, ms = [], sorted([m for m in w.marks if a <= m[0] < b] + more, key=lambda m: m[0])
    last = a
    for ln in (x for x in w.lines if x['e'] > a and x['s'] < b):
        before = [m for m in ms if m[0] < ln['s']]
        ms = ms[len(before):]
        gap = ln['s'] - last
        if gap >= 15.0:
            out.append(f'   (nobody talks for {gap:.0f} s)' + (' ' + _marks_text(before) if before else ''))
        elif before:
            out.append('   ' + _marks_text(before))
        inside = [m for m in ms if m[0] < ln['e']]
        ms = ms[len(inside):]
        out.append(f"{own_clock(ln['s'])} \"{ln['text']}\"" + (' ' + _marks_text(inside) if inside else ''))
        last = ln['e']
    if ms:
        out.append('   ' + _marks_text(ms))
    return out


def sheet_times(w, a, b):
    """A second every PIC_S, moved to the strongest mark near it; closer where he plays and says little (EK-051)."""
    first = ('on the screen', 'shocked', 'smile', 'laughter', 'jumps', 'scream', 'explosion', 'crash', 'shots', 'loud')
    close = getattr(w, 'close', ())
    out, t = [], a
    while t < b:
        if any(x <= t < y for x, y in close):               # (every picture that is kept, one after the other)
            out.append(min(b - 1, float(np.ceil(t / gameplay.CLOSE_S) * gameplay.CLOSE_S)))
            t += gameplay.CLOSE_S
            continue
        step = min([PIC_S, *(max(gameplay.CLOSE_S, x - t) for x, _ in close if x > t)])
        near = [m for m in w.marks if t <= m[0] < min(b, t + step)]
        rank = [(next((k for k, f in enumerate(first) if f in what), 99), at) for at, what in near]
        out.append(min(rank)[1] if rank and min(rank)[0] < 99 else min(b - 1, t + step / 2))
        t += step
    return out


def sheets(w, a, b, stem):
    """stream/<stem>-1.jpg ...: the pictures of a..b, his webcam larger over its own place."""
    import cv2
    from .gamecam import webcam
    from .streamscan import LH, LW, picture
    cam, names = webcam(w.project), []
    times = sheet_times(w, a, b)
    for old in folder(w.pdir).glob(f'{stem}-*.jpg'):
        old.unlink()
    for s0 in range(0, len(times), COLS * ROWS):
        some = times[s0:s0 + COLS * ROWS]
        rows = -(-len(some) // COLS)
        out = np.full((rows * (CH + BAR), COLS * CW, 3), 18, np.uint8)
        for k, t in enumerate(some):
            p = picture(w.pdir, t)
            img = imread(p) if p else None
            if img is None:
                continue
            x, y = k % COLS * CW, k // COLS * (CH + BAR)
            cell = cv2.resize(img, (CW, CH), interpolation=cv2.INTER_AREA)
            whole = (s0 + k) % 3 and any(x <= t < y for x, y in getattr(w, 'close', ()))      # EK-051: of the closer pictures two of three show all of the game
            if cam and not whole:
                kx, ky = LW / w.project['width'], LH / w.project['height']
                crop = img[int(cam['y'] * ky):int((cam['y'] + cam['h']) * ky), int(cam['x'] * kx):int((cam['x'] + cam['w']) * kx)]
                ch = 100
                cw = min(CW // 2, int(ch * cam['w'] / cam['h']))
                cx = int((cam['x'] + cam['w'] / 2) / w.project['width'] * CW)
                cy = int((cam['y'] + cam['h'] / 2) / w.project['height'] * CH)
                px, py = min(max(0, cx - cw // 2), CW - cw), min(max(0, cy - ch // 2), CH - ch)
                if crop.size:
                    cell[py:py + ch, px:px + cw] = cv2.resize(crop, (cw, ch), interpolation=cv2.INTER_AREA)
            out[y + BAR:y + BAR + CH, x:x + CW] = cell
            cv2.putText(out, own_clock(t), (x + 4, y + 14), 0, 0.48, (90, 220, 255), 1, cv2.LINE_AA)
        name = f'{stem}-{s0 // (COLS * ROWS) + 1}.jpg'
        imwrite(folder(w.pdir) / name, out, [1, 80])
        names.append(name)
    return names


def _head(w, job):
    p, name = w.project, w.pdir.name
    L = [f'JOB: {job}', f'STREAM: {own_clock(w.total)} long' + (f"; {len(w.breaks)} break screen(s) left out: "
         + ', '.join(f'{own_clock(a)}-{own_clock(b)}' for a, b in w.breaks) if w.breaks else '')]
    if p.get('wishes'):
        L.append('THE OWNER SAID (with his request; it comes first): ' + ' | '.join(f'"{x}"' for x in p['wishes']))
    L.append(f"HE WANTS: a YouTube video of {asked({'span': span_of((p.get('stream_whole') or {}).get('to')) or span_of(LENGTH), 'target': 0}).replace(':00', '')} minutes from this stream (project {name})")
    if entertains(p):
        L.append('KIND: entertainment. A viewer comes to laugh, not to learn the game. Rough words, gaali between friends, rants, politics, a fight with a viewer: these are chances, score them '
                 'for how much people would talk about them, never lower because they are rough. A good fail beats a finished mission. (Out: only private data: a phone number, an address, a password, a bank or account page; put those seconds into "skip". A call with '
                 'a friend that is funny or about the game is a scene like any other; one about something else only costs minutes. A joke about a religion or a caste, or one with a double '
                 'meaning, stays in and is scored like any other: name its second in "check", he looks at it before he uploads.)')
    else:
        L.append('KIND: a walkthrough. A viewer wants to see how it is done: every step of the mission that he needs, jokes on the way.')
    return L + preferences_block()


def entertains(p):
    """EK-041: a stream's video is made to entertain, unless he says walkthrough ("stream --walkthrough") or settings "gaming_entertainment": false."""
    kind = (p.get('stream_whole') or {}).get('kind') or p.get('gaming_kind')
    return kind == 'entertainment' if kind else settings().get('gaming_entertainment', True) is not False


def read_inputs(w):
    """stream/read-NN.txt and its sheets, one for each part. -> [(name, tokens)]"""
    from .morevideos import told
    from .quickwords import heard
    from .streamscan import seen
    d, parts, out, rate = folder(w.pdir), parts_of(w), [], gameplay.on(w.project)
    d.mkdir(exist_ok=True)
    for old in d.glob('read-*.txt'):
        old.unlink()
    for k, (a, b) in enumerate(parts, 1):
        stem = f'read-{k:02d}'
        pics = sheets(w, a, b, f'sheet-{k:02d}') if seen(w.project) else []
        L = _head(w, 'SCENES') + [f'YOUR PART: {k} of {len(parts)}: {own_clock(a)} to {own_clock(b)}. Every time is the stream\'s own.']
        if pics:
            L.append(f"SHEETS (one picture about every 12 s, {'every 4 s where he plays and says little, ' if rate else ''}its time over it, his webcam larger{' in most of them' if rate else ''}): "
                     + ', '.join(told(w.pdir, n) for n in pics))
        else:
            L.append('SHEETS: none (only the sound is here): judge by the words and the marks')
        if rate:
            L.append('GAMEPLAY: give every scene its second number too, "gameplay", and the best seconds, "show" (your job text says how)')
        if k > 1:
            L += ['', 'JUST BEFORE YOUR PART (to understand its start; not yours):', *part_text(w, max(a - BEFORE_S, parts[k - 2][0]), a)]
        quick = heard(w.pdir).get('quick')
        L += ['', 'YOUR PART, line by line (speech written down by a machine: names can be wrong, and some lines are the game\'s own '
              'characters; marks in [ ] are measured by code'
              + ('. These are QUICK words, wrong here and there; "(speech, unclear)" = somebody talks and no word was understood: look at the '
                 'picture. Quote a line as it stands here' if quick else '') + ')', *part_text(w, a, b), '',
              f"WRITE: {told(w.pdir, f'{stem}.json')}"]
        text = '\n'.join(L)
        (d / f'{stem}.txt').write_text(text + '\n', encoding='utf-8')
        out.append((stem, len(text) // 4 + 1500 * len(pics)))
    save_json(d / 'parts.json', [{'name': n, 'a': a, 'b': b, **({'gameplay': True} if rate else {})} for (n, _), (a, b) in zip(out, parts)])
    return out


# ---------------------------------------------------------------- the scenes they found

def seconds_of(x):
    from .edits import parse_time
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return float(x)
    try:
        return float(parse_time(str(x)))
    except (SystemExit, ValueError, TypeError):
        return None


def check_scenes(doc, a, b, rate=False):
    """(scenes with their seconds, problems) of one helper's part. rate: it was asked for the gameplay too (EK-051)."""
    problems, out, last = [], [], None
    if not isinstance(doc, dict) or not isinstance(doc.get('scenes'), list) or not doc['scenes']:
        return [], ['it needs "scenes": a list']
    for k, x in enumerate(doc['scenes'], 1):
        if not isinstance(x, dict):
            problems.append(f'scene {k} is not {{"from": ..., "to": ...}}')
            continue
        s, e = seconds_of(x.get('from')), seconds_of(x.get('to'))
        name = f"scene {k} ({str(x.get('what') or '')[:40]})"
        if s is None or e is None or not a - 2 <= s < e <= b + 2:
            problems.append(f"{name}: from {x.get('from')} to {x.get('to')} is not inside {own_clock(a)}-{own_clock(b)}")
            continue
        if last is not None and s < last - 1.5:
            problems.append(f'{name}: starts before the scene before it ends (in time order, one after the other)')
        last = e
        if x.get('kind') not in KINDS:
            problems.append(f"{name}: kind is one of {', '.join(KINDS)}")
        if not isinstance(x.get('strength'), int) or not 1 <= x['strength'] <= 5:
            problems.append(f'{name}: strength is a whole number, 1 to 5')
        if not str(x.get('what') or '').strip():
            problems.append(f'{name}: "what" happens in it, in a sentence')
        needs = x.get('needs') or []
        if not isinstance(needs, list) or any(isinstance(n, int) and not 1 <= n < k for n in needs):
            problems.append(f'{name}: "needs" names scenes of this part that come before it (their numbers), or says in words what must be known')
            needs = []
        skip = []
        for r in x.get('skip') or []:
            q = [seconds_of(v) for v in r[:2]] if isinstance(r, list) and len(r) >= 2 else [None, None]
            if None in q or not s - 1 <= q[0] < q[1] <= e + 1:
                problems.append(f'{name}: "skip" {r} is not [from, to, "what happens there"] inside the scene')
            else:
                skip.append([max(s, q[0]), min(e, q[1]), str(r[2]) if len(r) > 2 else ''])
        check = []                                          # EK-041: what he should look at before he uploads (never a reason to leave it out)
        for r in x.get('check') or []:
            q = seconds_of(r[0]) if isinstance(r, list) and len(r) == 2 and str(r[1]).strip() else None
            if q is None or not s - 1 <= q <= e + 1:
                problems.append(f'{name}: "check" {r} is not ["1:04:51", "why he should look at it"] inside the scene')
            else:
                check.append([min(max(s, q), e), str(r[1]).strip().rstrip('.')])
        line = x.get('line') if isinstance(x.get('line'), dict) else {}
        at = seconds_of(line.get('at')) if line else None
        more, wrong = gameplay.rated(x, s, e, seconds_of) if rate else ({}, [])
        problems += [f'{name}: {p}' for p in wrong]
        out.append({**more, 'k': k, 'a': max(a, s), 'b': min(b, e), 'what': str(x.get('what') or '').strip().rstrip('.'), 'kind': x.get('kind'),
                    'strength': x.get('strength'), 'needs': needs, 'skip': skip, 'check': check, 'say': str(line.get('say') or '').strip(),
                    'at': at if at is not None and s - 2 <= at <= e + 2 else (s + e) / 2, 'why': str(x.get('why') or '').strip().rstrip('.')})
    return out, problems


def snapped(a, b, lines, lo, hi):
    """A scene's edges moved out of a sentence (at most SNAP_S), inside lo..hi."""
    for ln in lines:
        if ln['s'] < a - 0.05 < ln['e'] - 0.3 and a - ln['s'] <= SNAP_S:
            a = ln['s']
        if ln['s'] + 0.3 < b < ln['e'] and ln['e'] - b <= SNAP_S:
            b = ln['e']
    return max(lo, a), min(hi, b)


def scenes(w):
    """All helpers' scenes as one numbered list in time order -> (scenes, missing parts, problems)."""
    d, out, missing, problems = folder(w.pdir), [], [], []
    for p in load_json(d / 'parts.json', []) or []:
        doc = load_json(d / f"{p['name']}.json")
        if doc is None:
            missing.append(p['name'])
            continue
        rate = bool(p.get('gameplay')) and gameplay.on(w.project)
        got, wrong = check_scenes(doc, p['a'], p['b'], rate)
        problems += [f"{p['name']}.json: {x}" for x in wrong]
        first = len(out)
        number = {x['k']: first + i + 1 for i, x in enumerate(got)}
        for x in got:
            lo, hi = max(p['a'], out[-1]['b']) if out else p['a'], p['b']
            a, b = snapped(max(lo, x['a']), max(lo, x['b']), w.lines, lo, hi)
            row = {'n': len(out) + 1, **{k: x[k] for k in ('what', 'kind', 'strength', 'say', 'at', 'why')}, 'a': round(a, 2), 'b': round(b, 2),
                   'needs': [number[n] for n in x['needs'] if isinstance(n, int) and n in number], 'know': [n for n in x['needs'] if isinstance(n, str)],
                   'skip': [r for r in x['skip'] if a <= r[0] < r[1] <= b], **({'check': c} if (c := [r for r in x['check'] if a <= r[0] <= b]) else {})}
            if x.get('gameplay'):                           # EK-051: the better of the two numbers counts, and the best seconds stay
                row.update(by_words=x['strength'], gameplay=x['gameplay'], strength=max(x['strength'], x['gameplay']),
                           show=[[max(a, r[0]), min(b, r[1]), r[2]] for r in x['show'] if min(b, r[1]) > max(a, r[0])])
                row['skip'] = gameplay.without(row['skip'], row['show'])
            row['secs'] = secs_of(w, {**row, 'a': a, 'b': b})
            out.append(row)
    return out, missing, problems


def secs_of(w, r):
    """How long a scene plays when it is cut tightly."""
    return w.plays(r['a'], r['b'], r['skip'], *([r['show']] if r.get('show') else []))


def choose_input(w, rows):
    """stream/choose-input.txt: every scene, for the one helper that chooses."""
    lo, hi = span_of((w.project.get('stream_whole') or {}).get('to')) or span_of(LENGTH)
    target = within((lo, hi), hi)
    together = f'about {own_clock(target)}' if lo == hi else f'{own_clock(lo)} to {own_clock(target)}'
    L = _head(w, 'CHOOSE') + [
        (f'LENGTH: {own_clock(target)}. ' if lo == hi else
         f'LENGTH: {own_clock(lo)} to {own_clock(target)}, the scenes decide: a stream in which much happens gets the longer one, one with '
         f'little the shorter. A scene that only fills minutes stays out. ') +
        f'"plays" is how long a scene is in the video when its empty moments are cut (code measured it). Your '
        f'"scenes" together: {together}; then "spare": what you would add next, the best first, about {own_clock(target / 2)}.', *([gameplay.CHOOSE] if any(r.get('gameplay') for r in rows) else []), *([opening.choose()] if opening.by_sight(w) else []), *scene_lines(w, rows)]
    from .morevideos import told
    L += ['', f"WRITE: {told(w.pdir, 'choice.json')}"]
    f = folder(w.pdir) / 'choose-input.txt'
    f.write_text('\n'.join(L) + '\n', encoding='utf-8')
    return f, len('\n'.join(L)) // 4


def scene_lines(w, rows):
    """Every scene of the stream as a helper that chooses reads it, and the story of each part."""
    good = sum(r['secs'] for r in rows if r['strength'] >= 3)
    sig = opening.whole(w) if opening.by_sight(w) else None     # EK-052: where something happens in it, for the opening
    L = [f'ALL SCENES: {len(rows)}; those of strength 3 and more play {own_clock(good)} together.', '',
         'number, from-to in the stream, plays, kind, strength, what happens; needs: scenes that must be seen before it'
         + ('; GAMEPLAY: how good it is to watch without a word, 1 to 5, and its best seconds (the strength is the better of the two)' if any(r.get('gameplay') for r in rows) else '')]
    for r in rows:
        if r['kind'] == 'nothing':
            L.append(f"S{r['n']} {own_clock(r['a'])}-{own_clock(r['b'])} nothing: {r['what'][:80]}")
            continue
        L.append(f"S{r['n']} {own_clock(r['a'])}-{own_clock(r['b'])} plays {own_clock(r['secs'])} {r['kind']} [{r['strength']}] {r['what']}."
                 + (f" Why: {r['why']}." if r['why'] else '') + gameplay.seen_line(r)
                 + (f" Needs: {', '.join('S' + str(n) for n in r['needs'])}." if r['needs'] else '')
                 + (f" To know: {'; '.join(r['know'])}." if r['know'] else '')
                 + (f" Line ({own_clock(r['at'])}): \"{r['say'][:140]}\"" if r['say'] else '')
                 + (opening.scene_line(sig, r) if sig else ''))
    for p in load_json(folder(w.pdir) / 'parts.json', []) or []:
        doc = load_json(folder(w.pdir) / f"{p['name']}.json", {}) or {}
        for k in ('so_far', 'open'):
            if doc.get(k):
                L.append(f"{'THE STORY' if k == 'so_far' else 'LEFT OPEN'} {own_clock(p['a'])}-{own_clock(p['b'])}: {doc[k]}")
    return L


# ---------------------------------------------------------------- the choice, checked

def number_of(x):
    """4 for "S4", 4 or {"id": "S4", "why": ...} (helpers write a list of scenes either way)."""
    x = x.get('id') if isinstance(x, dict) else x
    m = re.fullmatch(r'S?(\d+)', str(x).strip().upper())
    return int(m.group(1)) if m else None


def shorter(w, choice, rows):
    """A chosen scene can be shorter than the reader made it: its own "from", "to" and more "skip" in choice.json (a private call at
    its end, a dull middle). Such an edge is hard: no air is added after it and it is never moved into a sentence.
    -> (the scenes, what is wrong)"""
    asked = {number_of(x.get('id')): x for x in (choice.get('scenes') if isinstance(choice, dict) else None) or [] if isinstance(x, dict)}
    out, problems = [], []
    for r in rows:
        x = asked.get(r['n']) or {}
        if not any(x.get(k) for k in ('from', 'to', 'skip')):
            out.append(r)
            continue
        a, b = (seconds_of(x[k]) if x.get(k) else r[e] for k, e in (('from', 'a'), ('to', 'b')))
        if a is None or b is None or not r['a'] - 1 <= a < b <= r['b'] + 1:
            problems.append(f"S{r['n']}: from {x.get('from') or own_clock(r['a'])} to {x.get('to') or own_clock(r['b'])} is not inside the scene "
                            f"({own_clock(r['a'])} to {own_clock(r['b'])}): \"from\" and \"to\" only make it shorter")
            out.append(r)
            continue
        a, b = max(a, r['a']), min(b, r['b'])
        skip, own = [], []
        for q in [*r['skip'], *(x.get('skip') or [])]:
            lo, hi = (seconds_of(v) for v in q[:2]) if isinstance(q, list) and len(q) >= 2 else (None, None)
            if lo is None or hi is None or hi <= lo:
                problems.append(f'S{r["n"]}: "skip" {q} is not [from, to, "what happens there"]')
            elif min(b, hi) > max(a, lo):
                skip.append([max(a, lo), min(b, hi), str(q[2]) if len(q) > 2 else ''])
                own += [skip[-1]] if q not in r['skip'] else []
        row = {**r, 'a': round(a, 2), 'b': round(b, 2), 'skip': sorted(skip), **({'check': [c for c in r['check'] if a <= c[0] <= b]} if r.get('check') else {}), 'at': min(max(r['at'], a), b), 'hard': [bool(x.get('from')), bool(x.get('to'))]}
        if r.get('show'):                                   # (what the chooser takes out goes, best seconds or not)
            row['show'] = gameplay.without([[max(a, q[0]), min(b, q[1]), q[2]] for q in r['show'] if min(b, q[1]) > max(a, q[0])], own)
        row['secs'] = secs_of(w, row)
        out.append(row)
    return out, problems


def check_choice(doc, rows, words=(), first=True, most=None, seen=False):
    """What is wrong with a choice. first: the stream's first video, which takes the strongest scenes or says why not (a further one, EK-046, only tells its own story).
    most: the longest it may be, to say how much room there is. seen (EK-052): a part of the opening says what is seen in it; words are welcome, never needed."""
    from .common import norm_token
    problems, by = [], {r['n']: r for r in rows}
    if not isinstance(doc, dict) or not isinstance(doc.get('scenes'), list) or not doc['scenes']:
        return ['"scenes" is missing: a list of the scenes it is made of']
    ns, last = [], 0
    for x in doc['scenes']:
        n = number_of(x.get('id')) if isinstance(x, dict) else None
        if n not in by:
            problems.append(f'"scenes": {x if not isinstance(x, dict) else x.get("id")} is no scene of the list')
            continue
        if n <= last:
            problems.append(f'S{n} comes after S{last} in your list: the video keeps the order it happened in')
        if by[n]['kind'] == 'nothing':
            problems.append(f'S{n}: nothing happens in it')
        last = max(last, n)
        ns.append(n)
    for x in (x for x in doc['scenes'] if isinstance(x, dict) and number_of(x.get('id')) in by):
        n, without = number_of(x['id']), x.get('without') or {}
        for m in by[n]['needs']:
            if m not in ns and not any(number_of(k) == m and str(v).strip() for k, v in without.items()):
                problems.append(f'S{n} needs S{m} ("{by[m]["what"][:60]}"): take it too, or say why it works alone: "without": {{"S{m}": "why"}}')
    if not str(doc.get('title') or '').strip() or not str(doc.get('story') or '').strip():
        problems.append('"title" and "story" (one sentence each) are missing')
    spare = [number_of(x) for x in doc.get('spare') or []]
    problems += [f'"spare": {x.get("id") if isinstance(x, dict) else x} is no scene of the list' for x, n in zip(doc.get('spare') or [], spare) if n not in by]
    out = {number_of(x.get('id')) for x in doc.get('left_out') or [] if isinstance(x, dict) and str(x.get('why') or '').strip()}
    for r in rows if first else ():
        if gameplay.by_words(r) == 5 and r['kind'] != 'nothing' and r['n'] not in ns and r['n'] not in spare and r['n'] not in out:
            problems.append(f"S{r['n']} is one of the strongest scenes ({r['what'][:60]}) and is not in the video: take it, or say why in \"left_out\"")
    if first:                                               # EK-051: what it does in the story, or why it stays out
        room = most - front([x for x in doc.get('opening') or [] if isinstance(x, dict) and None not in (seconds_of(x.get('at')), seconds_of(x.get('to')))]) - sum(by[n]['secs'] for n in ns) if most else None
        problems += gameplay.check(doc, by, ns, out, room)
    parts, total = doc.get('opening') or [], 0.0
    if len(parts) > OPENING_MOST:
        problems.append(f'"opening": at most {OPENING_MOST} moments')
    for x in parts:
        s, e = (seconds_of(x.get(k)) for k in ('at', 'to')) if isinstance(x, dict) else (None, None)
        if s is None or e is None or e <= s:
            problems.append(f'"opening": {x} is not {{"at": "1:20:03", "to": "1:20:09", "say": "..."}}')
            continue
        r = next((r for r in rows if r['a'] - 3 <= s and e <= r['b'] + 3 and r['n'] in ns), None)
        if not r:
            problems.append(f"\"opening\": {x.get('at')} is not inside a scene of the video")
        heard = {norm_token(v['w']) for v in words if v['e'] > s - 2 and v['s'] < e + 2}
        want = [t for t in (norm_token(v) for v in str(x.get('say') or '').split()) if t]
        if seen and not str(x.get('seen') or '').strip():
            problems.append(f"\"opening\": {x.get('at')} needs \"seen\": what a viewer sees happen there, in the picture")
        if seen and opening.thrifty() and x.get('line') and not want:
            problems.append(f"\"opening\": {x.get('at')} is there for its line: copy it (\"say\")")
        elif seen and not want:
            pass                                            # (nobody has to talk while a bridge falls)
        elif words and (not want or sum(t in heard for t in want) < 0.6 * len(want)):
            problems.append(f"\"opening\": \"{str(x.get('say'))[:50]}\" is not said at {x.get('at')} (copy the words of the line)")
        total += e - s
    if parts and not (seen and opening.thrifty()) and not OPENING_S[0] * 0.6 <= total <= OPENING_S[1] * 1.15:      # (chosen by sight: no length it should have)
        problems.append(f'"opening" is {total:.0f} s: {OPENING_S[0]:.0f} to {OPENING_S[1]:.0f} s together')
    return problems


def needs_of(n, by):
    """The scenes a scene can't do without, and what those need."""
    out, todo = set(), [n]
    while todo:
        for m in by[todo.pop()]['needs']:
            if m not in out:
                out.add(m)
                todo.append(m)
    return out


def front(opening):
    """How long the opening plays, the TV beep with it."""
    return round(sum(seconds_of(x['to']) - seconds_of(x['at']) for x in opening) + BEEP_S, 1) if opening else 0.0


def fit(rows, chosen, spare, target, must=(), free=(), before=0.0, most=None):
    """The ticked scenes so that the video is as long as asked: the weakest ones that nothing needs leave (what is said counts here, so good
    gameplay never pushes a joke out, EK-051), then what the helper would add next comes in with what it needs. free: {n: the needs it works without}; before: seconds of the opening; most: a
    length it never goes over, even when a strong scene has to leave for it (the longer one of two).
    -> (ticked numbers, seconds)"""
    by, take = {r['n']: r for r in rows}, set(chosen)
    free = dict(free)

    def length(some):
        return before + sum(by[n]['secs'] for n in some)

    def needed(n):
        return {m for x in take if x != n for m in needs_of(x, by) if m not in free.get(x, ())}
    last = max(take) if take else 0
    while length(take) > target * OVER:
        can = [n for n in take if n not in must and n != last and n not in needed(n)]
        if not can:
            break
        over = length(take) - target
        # the weakest first; of equals the one whose length fits what is too much
        n = min(can, key=lambda n: (gameplay.by_words(by[n]), abs(by[n]['secs'] - over)))
        if length(take - {n}) < target * UNDER and gameplay.by_words(by[n]) >= 4 and (most is None or length(take) <= most):
            break
        take.discard(n)
    for n in spare:
        if length(take) >= target * UNDER:
            break
        more = {n} | {m for m in needs_of(n, by) if m not in free.get(n, ())}
        if n not in take and length(take | more) <= target * OVER:
            take |= more
    return take, round(length(take), 1)


def make(w, rows, choice, target, span=None, short_ok=False):
    """stream.json: the list he sees. short_ok (EK-046, a further video of the stream): its story is complete as it is, so nothing is added to reach the length."""
    by = {r['n']: r for r in rows}
    asked = {number_of(x['id']): x for x in choice['scenes']}
    spare = [number_of(x) for x in choice.get('spare') or []]
    told = {number_of(x): x for x in choice.get('spare') or [] if isinstance(x, dict)} | asked      # (why a scene is good for this video, when the helper says it)
    free = {n: {number_of(k) for k in (x.get('without') or {})} for n, x in asked.items()}
    if span and span[0] < span[1]:                          # EK-040: between two lengths the chosen scenes decide
        target = within(span, front(choice.get('opening')) + sum(by[n]['secs'] for n in asked))
    if short_ok:
        target = min(target, round(front(choice.get('opening')) + sum(by[n]['secs'] for n in asked), 1))
    never = {n for n, r in by.items() if n not in asked and gameplay.for_it(r)}      # EK-051: code never adds a scene for its gameplay: the story decides
    take, length = fit(rows, list(asked), [n for n in spare if n not in asked and not never & {n, *needs_of(n, by)}], target, [n for n, x in asked.items() if x.get('must')], free,
                       front(choice.get('opening')), span[1] if span and span[0] < span[1] else None)
    out = [{**r, 'take': r['n'] in take, 'picked': r['n'] in take, 'spare': r['n'] in spare or r['n'] in asked and r['n'] not in take,
            'why': str((told.get(r['n']) or {}).get('why') or r['why']).strip().rstrip('.'), 'alone': sorted(free.get(r['n'], ())),
            **({'does': does} if (does := str((asked.get(r['n']) or {}).get('does') or '').strip().rstrip('.')) and r.get('gameplay') else {})}
           for r in rows if r['kind'] != 'nothing']
    good = sum(r['secs'] for r in rows if r['n'] in asked or r['kind'] != 'nothing' and gameplay.by_words(r) >= 4)
    return {'version': 1, 'made': datetime.now().isoformat(timespec='seconds'), 'sig': sig(rows, choice, span if span and span[0] < span[1] else target), 'target': target,
            **({'span': list(span)} if span and span[0] < span[1] else {}),
            'title': str(choice['title']).strip(), 'story': str(choice['story']).strip(), 'length': length, 'good': round(good, 1),
            'opening': choice.get('opening') or [], 'left_out': choice.get('left_out') or [],
            'other': bool(choice.get('other')), 'rows': out}


def sig(rows, choice, target):
    return hashlib.md5(json.dumps([rows, choice, target], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def path_of(pdir, k=1):
    """The list of a stream's video: stream.json the first one, stream-2.json, stream-3.json ... the further ones (EK-046)."""
    return Path(pdir) / ('stream.json' if k == 1 else f'stream-{k}.json')


def key_of(pdir, choice, asked):
    """What a list was made from: the helpers' files and the length. (Not the words: the careful ones come later and move an edge a little.)"""
    d = folder(pdir)
    read = [(d / f"{p['name']}.json").read_text(encoding='utf-8') for p in load_json(d / 'parts.json', []) or [] if (d / f"{p['name']}.json").exists()]
    return hashlib.md5(json.dumps([read, choice, asked], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def of_video(k):
    return f' --video {k}' if k > 1 else ''


def side_by_side(pdir):
    """Before EK-046 the second story took the first one's place in stream.json ("second"): it gets its own list, the first comes back."""
    doc = load_json(path_of(pdir)) or {}
    if doc.get('second'):
        if doc.get('rows') and not path_of(pdir, 2).exists():
            save_json(path_of(pdir, 2), {**{k: v for k, v in doc.items() if k != 'second'}, 'number': 2, 'from': 'other'})
        path_of(pdir).unlink()


def made_before(pdir, doc):
    """A list made again whose video is there already (side_by_side): its yes and its ticks come back from the video's project."""
    p = _project(Path(pdir).with_name(video_name(pdir, doc)))
    ticked = {r['n'] for r in (p.get('stream') or {}).get('scenes') or []} if (p.get('stream') or {}).get('from') == Path(pdir).name else set()
    if not ticked:
        return doc
    for r in doc['rows']:
        r['take'] = r['n'] in ticked
    return {**doc, 'approved': p.get('created') or doc['made'], 'video': p['name']}


# ---------------------------------------------------------------- how he reads it

def length_of(doc):
    return front(doc.get('opening')) + sum(r['secs'] for r in doc['rows'] if r['take'])


def owner_lines(doc, total):
    """The list he says yes to."""
    further = doc.get('number', 1) > 1 and not doc.get('to')
    rows, now, target = [r for r in doc['rows'] if r['take']], length_of(doc), doc['target']
    out = [f"**{doc['title']}** (about {own_clock(now)} from your {own_clock(total)} stream; you asked for {asked(doc)}). {doc['story']}",
           'Nothing is cut until you say yes.', '', '| | What happens | Where in your stream | Why it is good | Plays |', '|---|---|---|---|---|']
    for r in rows:
        out.append(f"| {r['n']} | {r['what']} | {own_clock(r['a'])} to {own_clock(r['b'])} | {r['why'] or KINDS[r['kind']]}{'; in the story: ' + r['does'] if r.get('does') else ''} | {own_clock(r['secs'])} |")
    out.append('')
    if marked := [f"{r['n']}: {why} ({own_clock(t)})" for r in rows for t, why in r.get('check') or []]:
        out.append('**Look at these before you upload** (they stay in unless you say so): ' + '; '.join(marked) + '.')
    if doc['opening']:
        out.append('It opens with: ' + ', then '.join((x['seen'] if x.get('seen') else f"\"{x['say']}\"") + f" ({x['at']})" for x in doc['opening']) + '.')
    if further:
        if now < (doc.get('span') or [target])[0] * UNDER:
            out.append(f'It is shorter than your {asked(doc)}: its story is complete, and more scenes would only fill it up.')
    elif doc['good'] >= (doc.get('span') or [0, target])[1] * MANY:
        out.append(f"**There are {own_clock(doc['good'])} good minutes in this stream; you asked for {asked(doc)}.** A longer video is one word.")
    elif now < target * UNDER:
        out.append(f"**Only {own_clock(now)} is good enough;** you asked for {asked(doc)}. Longer would mean filler.")
    left = sorted((r for r in doc['rows'] if not r['take'] and r['strength'] >= 3), key=lambda r: (not r['spare'], -r['strength'], r['n']))
    if left:
        out.append('Left out, the best first: ' + '; '.join(f"{r['n']}. {r['what']} ({own_clock(r['a'])}, {own_clock(r['secs'])})" for r in left[:LEFT_SHOWN]))
    out += gameplay.lines(doc)
    if doc.get('other') and doc.get('number', 1) == 1:
        out.append('There is a second story in this stream: "make the other one too".')
    out.append('"Yes", or "without ' + str(rows[0]['n'] if rows else 1) + '", "take ' + str(left[0]['n'] if left else 1) + ' too".')
    return out


PAGE_MORE = """
main.rows article img { width: 240px; flex: none; border-radius: 8px; align-self: flex-start; }
@media (max-width: 640px) { main.rows article { flex-wrap: wrap; } main.rows article img { width: 100%; } }
"""


def list_folder(pdir, k=1):
    return folder(pdir) / (f'list-{k}' if k > 1 else 'list')


def write_page(pdir, doc, total):
    """stream/list/page.html: a picture, why, the length and a tick box a scene."""
    import cv2
    from . import shorten
    from .storyboard import PAGE_CSS, _json_in_html
    from .streamscan import picture
    e, d = html.escape, list_folder(pdir, doc.get('number', 1))
    (d / 'pics').mkdir(parents=True, exist_ok=True)

    def card(r):
        p = picture(pdir, r['at'])
        img = imread(p) if p else None
        pic = ''
        if img is not None:
            imwrite(d / 'pics' / f"B{r['n']:03d}.jpg", cv2.resize(img, (480, 270), interpolation=cv2.INTER_AREA), [1, 80])
            pic = f'<img src="pics/B{r["n"]:03d}.jpg" alt="">'
        stars = '●' * r['strength'] + '○' * (5 - r['strength'])
        say = f'<div class="why">"{e(r["say"])}"</div>' if r['say'] else ''
        if r.get('gameplay', 0) >= gameplay.GOOD:           # EK-051
            say += '<div class="why"><b>Good gameplay</b>' + (': ' + e('; '.join(s[2] for s in r['show'])) if r.get('show') else '') + '</div>'
            say += (f'<div class="why"><b>In the story:</b> {e(r["does"])}</div>' if r['take'] and r.get('does') else
                    f'<div class="why"><b>Stays out:</b> {e(why)}</div>' if not r['take'] and (why := gameplay.reason(doc, r)) else '')
        say += ''.join(f'<div class="why"><b>Look at it before you upload</b> ({own_clock(t)}): {e(why)}</div>' for t, why in r.get('check') or [])
        return (f'<article><input type="checkbox" id="r{r["n"]}" data-n="{r["n"]}" data-s="{-r["secs"]}"{" checked" if r["take"] else ""}>{pic}'
                f'<div class="body"><label for="r{r["n"]}"><b>{r["n"]}. {e(r["what"])}</b></label>'
                f'<div class="why">{own_clock(r["a"])} to {own_clock(r["b"])} in your stream · {e(r["why"] or KINDS[r["kind"]])} · {stars}</div>{say}</div>'
                f'<span class="len">{own_clock(r["secs"])}</span></article>')
    take = [r for r in doc['rows'] if r['take']]
    left = sorted((r for r in doc['rows'] if not r['take']), key=lambda r: (not r['spare'], -r['strength'], r['n']))
    title = e(f"{doc['title']}: {asked(doc)} from your stream")
    head = (f'<div class="how"><p>{e(doc["story"])}</p><p><b>Ticked scenes are in the video, in the order they happened.</b> Nothing is cut before '
            'you press the button. The dots say how strong a scene is.</p></div>')
    info = _json_in_html({'now': front(doc.get('opening')), 'target': doc['target'], 'goal': (doc.get('span') or [0, doc['target'] * OVER])[1]})
    script = shorten.PAGE_SCRIPT.replace('Make it this short', 'Make this video')
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<meta name="ek" content=""><title>{title}</title><style>{PAGE_CSS}{shorten.PAGE_MORE}{PAGE_MORE}</style></head><body><header><h1>{title}</h1>\n'
            f'<p>The stream is {own_clock(total)} long.</p>{head}</header><main class="rows">'
            + ''.join(f'<h2>{h}</h2>' + ''.join(card(r) for r in rows) for h, rows in (('In the video', take), ('Left out, the best first', left)) if rows)
            + '</main>\n<section class="all"><b>Anything else?</b> (optional)<textarea id="general" placeholder="For example: start with the '
            'boat scene, and make it 12 minutes"></textarea></section>\n<div class="bar"><b id="len"></b><span id="sent"></span>'
            '<button id="send">Send my note only</button><button id="ok" class="main">Make this video</button></div>\n'
            f'<script id="info" type="application/json">{info}</script>\n<script id="draft" type="application/json">null</script>\n'
            f'<script>{script}</script></body></html>')
    f = d / 'page.html'
    f.write_text(page, encoding='utf-8')
    return f


def board_of(pdir, port=0, key=None, k=1):
    """The page as the storyboard's server knows one: his ticks go into stream.json."""
    import secrets
    import threading
    from .boardserver import Board, pick_port
    d = list_folder(pdir, k)

    class List(Board):
        def __init__(self):
            self.pdir, self.first, self.stills = Path(pdir), False, 'pics'
            self.page, self.out, self.draft = d / 'page.html', d / 'answers.json', d / 'draft.json'
            self.made = {'beats': [{'n': r['n']} for r in (load_json(path_of(pdir, k), {}) or {}).get('rows') or []], 'name': Path(pdir).name}
            self.port, self.key, self.sent = port or pick_port(self.pdir, 'stream'), key or secrets.token_urlsafe(24), threading.Event()

        def save(self, answers):
            rec = {'submitted': datetime.now().isoformat(timespec='seconds'), 'approve': answers['approve'], 'general': answers['general'],
                   'take': [r['n'] for r in answers['replies'] if r['reply'] == 'take']}
            save_json(self.out, rec)
            doc = load_json(path_of(pdir, k))
            for r in doc['rows']:
                r['take'] = r['n'] in rec['take']
            save_json(path_of(pdir, k), {**doc, 'changed': True})
            self.draft.unlink(missing_ok=True)
            return rec
    return List()


def answers_text(pdir, k=1):
    r = load_json(list_folder(pdir, k) / 'answers.json', {}) or {}
    name = Path(pdir).name + of_video(k)
    return '\n'.join([f"HIS ANSWER: {'YES' if r.get('approve') else 'a note, no yes yet'}; in the video: {', '.join(map(str, r.get('take') or [])) or 'nothing'}"]
                     + ([f"HIS WORDS: {r['general']}"] if r.get('general') else [])
                     + [f'next: python run.py stream {name} --approve --note "yes (page)"' if r.get('approve') and r.get('take') else
                        'next: do what his words say (--keep / --take / --to), show him the list again'])


# ---------------------------------------------------------------- his yes: the video's own project

def around(a, b, words, hard=(False, False)):
    """a..b with up to AIR_S before and after it, never into a word that isn't his to hear; a hard edge (shorter()) stays where it is."""
    before = max((w['e'] for w in words if w['e'] <= a + 0.05), default=0.0)
    after = min((w['s'] for w in words if w['s'] >= b - 0.05), default=1e12)
    return a if hard[0] else max(0.0, a - AIR_S, min(a, before + 0.1)), b if hard[1] else min(b + AIR_S, max(b, after - 0.1))


def said_whole(b, words, lines, most=1e12):
    """A hard end is written as a second of a clock, and it fell 0.1 s inside his last word (31 Dec 2026): a sentence that is over within END_WAIT_S is heard to its
    end; one that goes on longer ends there, but never inside a word. Where he has just finished, half a second stays, never into the next word."""
    ln = next((x for x in lines if x['s'] < b < x['e']), None)
    if ln and ln['e'] - b <= END_WAIT_S:
        b = ln['e']
    elif w := next((w for w in words if w['s'] < b < w['e']), None):
        b = w['e'] if w['e'] - b <= b - w['s'] else w['s']
    over = next((x['e'] for x in lines if b - AFTER_END_S < x['e'] <= b + 0.01), None)
    if over is not None:
        after = min((w['s'] for w in words if w['s'] >= over - 0.01), default=1e12)
        b = max(b, min(over + AFTER_END_S, after - 0.1))
    return min(b, most)


def stretches(rows, words, sources, lines=()):
    """[(source, file from, file to, [rows])]: the parts of the video's project, neighbours joined, never over the end of a file."""
    out = []
    for k, r in enumerate(rows):
        # (what lies between a hard end and the next scene, or before a hard beginning, is never heard: no air there, on either side)
        hard, then = r.get('hard') or (False, False), rows[k + 1] if k + 1 < len(rows) else {}
        ends = k > 0 and (rows[k - 1].get('hard') or (False, False))[1]
        a, b = around(r['a'], r['b'], words, (hard[0] or ends, hard[1] or (then.get('hard') or (False, False))[0]))
        if hard[1]:
            b = max(a + 0.1, said_whole(b, words, lines, max(b, then.get('a', 1e12))))
        src = next((s for s in reversed(sources) if (r['a'] + r['b']) / 2 >= s['offset'] - 1e-6), sources[0])
        a, b = max(a, src['offset']), min(b, src['offset'] + src['duration'])
        near = 0.0 if hard[0] or ends else JOIN_S
        if out and out[-1][0] is src and a <= out[-1][2] + near:
            out[-1][2] = max(out[-1][2], b)
            out[-1][3].append(r)
        else:
            out.append([src, a, b, [r]])
    return [tuple(x) for x in out]


def whole_lines(a, b, lines, show=()):
    """A middle that goes, a..b, never cuts a line in two: a line it holds the most of goes with it, another stays whole, and so does one
    that reaches into the best seconds of the gameplay (show, EK-051)."""
    for ln in lines:
        s, e = ln['s'], ln['e']
        stays = any(x < e and y > s for x, y, *_ in show)
        if s < a < e:
            a = s - 0.05 if e - a >= a - s and not stays else e + 0.05
        if s < b < e:
            b = e + 0.05 if b - s >= e - b and not stays else s - 0.05
    return round(a, 3), round(b, 3)


def build(pdir, doc, name=None):
    """The ticked scenes as a project of their own: parts of the same file, the words, the sound and the sounds taken from the
    stream's. -> its folder."""
    import soundfile as sf
    from .transcribe import write_transcript
    pdir, p = Path(pdir), _project(pdir)
    words, rows = load_json(pdir / 'transcript' / 'words.json') or [], [r for r in doc['rows'] if r['take']]
    name = name or video_name(pdir, doc)
    dst = pdir.with_name(name)
    if dst.exists():
        die(f'{name} is there already (made from this list before): go on with it, or first python run.py stream {pdir.name}{of_video(doc.get("number", 1))} --undo')
    parts, sources, out, t = stretches(rows, words, p['sources'], load_json(pdir / 'transcript' / 'sentences.json') or []), [], [], 0.0
    shift = []                                          # (stream from, stream to, + this = the project's seconds)
    for k, (src, a, b, _) in enumerate(parts):
        file_a = float(src.get('in') or 0.0) + a - float(src['offset'])
        s = {**src, 'in': round(file_a, 3), 'duration': round(b - a, 3), 'offset': round(t, 3),
             'file_duration': src.get('file_duration') or src['duration']}
        if not s['in']:
            s.pop('in')
        sources.append(s)
        shift.append((a, b, t - a))
        out += [{**w, 's': round(max(a, w['s']) + t - a, 3), 'e': round(min(b, w['e']) + t - a, 3), 'part': k}
                for w in words if a <= (w['s'] + w['e']) / 2 < b]
        t += s['duration']

    def there(x):
        return next((round(x + d, 3) for a, b, d in shift if a - 0.01 <= x <= b + 0.01), None)
    dst.mkdir(parents=True)
    with sf.SoundFile(str(pdir / 'audio16k.wav')) as f, sf.SoundFile(str(dst / 'audio16k.wav'), 'w', samplerate=f.samplerate, channels=1, subtype='PCM_16') as g:
        for (a, b, _), s in zip(shift, sources):
            f.seek(min(len(f), int(round(a * f.samplerate))))
            n = int(round(s['duration'] * f.samplerate))
            x = f.read(n, dtype='int16')
            x = x[:, 0] if x.ndim > 1 else x
            g.write(np.concatenate([x, np.zeros(n - len(x), np.int16)]))
    sounds = load_json(pdir / 'sounds.json')
    if sounds:
        save_json(dst / 'sounds.json', {k: v if not isinstance(v, list) else [
            [x, y, *ev[2:]] for ev in v if isinstance(ev, list) and len(ev) >= 2
            and (x := there(ev[0])) is not None and (y := there(ev[1])) is not None and y >= x] for k, v in sounds.items()})
    lines = load_json(pdir / 'transcript' / 'sentences.json') or []
    skips = [(max(row['a'], a), min(row['b'], b), r[2]) for row in rows for r in row['skip'] for a, b in [whole_lines(r[0], r[1], lines, row.get('show') or ())]]
    middles = [[x, y, what] for a, b, what in skips if (x := there(a)) is not None and (y := there(b)) is not None and y > x]
    show = [[x, y, what] for row in rows for a, b, what in row.get('show') or [] if (x := there(a)) is not None and (y := there(b)) is not None and y > x]
    project = {k: p[k] for k in ('title', 'fps', 'width', 'height', 'vfr', 'language', 'asr_model', 'asr_device', 'verbatim', 'genre', 'webcam',
                                 'gaming', 'gamecam', 'wishes', 'brand', 'game', 'series', 'autopilot') if k in p}
    # (its own title: two videos of one stream are two projects in DaVinci Resolve, and the title is a file's name there)
    project.update(name=name, title=re.sub(r'\s+', ' ', re.sub(r'[<>:"/\\|?*]', ' ', doc['title'])).strip() or name, created=datetime.now().isoformat(timespec='seconds'), sources=sources, duration=round(t, 3), video_name=doc['title'],
                   mode=p['mode'] if p.get('mode') is not None else modes.first(),      # EK-048: the stream's; a stream from before the modes: today's
                   **({'gaming_kind': kind} if (kind := (p.get('stream_whole') or {}).get('kind')) else {}),
                   stream={'from': pdir.name, **({'number': doc['number'], 'short_ok': not doc.get('to')} if doc.get('number', 1) > 1 else {}), 'to': doc['target'], **({'span': doc['span']} if doc.get('span') else {}), 'title': doc['title'], 'story': doc['story'], 'middles': middles, **({'show': show} if show else {}),
                           'opening': [{'say': x.get('say') or '', 'at': x['at'], **{k: x[k] for k in ('seen', 'reaction', 'line') if x.get(k)}, 'range': [there(seconds_of(x['at'])), there(seconds_of(x['to']))]}
                                       for x in doc['opening'] if there(seconds_of(x['at'])) is not None and there(seconds_of(x['to'])) is not None],
                           'scenes': [{'n': r['n'], 'what': r['what'], 'why': r['why'], 'kind': r['kind'], 'strength': r['strength'],
                                       'needs': r['needs'], 'range': [there(r['a']), there(r['b'])], 'plays': r['secs'],
                                       **{k: r[k] for k in ('gameplay', 'does') if r.get(k)},
                                       **({'check': [[there(t), why] for t, why in r['check']]} if r.get('check') else {})} for r in rows]})
    save_json(dst / 'project.json', project)
    write_transcript(dst, [{k: v for k, v in w.items() if k != 'ends'} for w in out], project)      # (its lines are its own)
    return dst


def video_name(pdir, doc):
    k = doc.get('number', 1)
    end = '' if k == 1 else '-other' if doc.get('from') == 'other' else f'-video{k}'      # (an old second story keeps its old name)
    if doc.get('span'):                                     # ("stream-20-dec-10-15min": the name stays when the length changes)
        return f"{Path(pdir).name}-{'-'.join(f'{x / 60:g}' for x in doc['span'])}min" + end
    m, s = divmod(int(round(doc['target'])), 60)
    return f"{Path(pdir).name}-{m}min{f'{s:02d}' if s else ''}" + end


def opening_lines(dst):
    """The opening of the choice as cut.json writes one: [{"from": "L12", "to": "L12", "range": [...], "say": "..."}]."""
    p = _project(dst)
    lines = load_json(Path(dst) / 'transcript' / 'sentences.json') or []
    words = load_json(Path(dst) / 'transcript' / 'words.json') or []
    out = []
    for x in (p.get('stream') or {}).get('opening') or []:
        a, b = x['range']
        if x.get('seen') and opening.on(p):                 # EK-052: it is there for what is seen: with or without words
            out.append({**with_lines(dst, a, b, words, lines), **{k: x[k] for k in ('seen', 'reaction', 'line') if x.get(k)}})
            continue
        mine = [ln for ln in lines if ln['e'] > a + 0.1 and ln['s'] < b - 0.1]
        inside = [w for w in words if a - 0.3 <= w['s'] and w['e'] <= b + 0.3]
        if mine and inside:
            out.append({'from': f"L{mine[0]['n']}", 'to': f"L{mine[-1]['n']}", 'range': [inside[0]['s'], inside[-1]['e']],
                        'say': ' '.join(w['w'] for w in inside)})
    return out


def with_lines(pdir, a, b, words=None, lines=None):
    """A stretch of the recording as a part of cut.json's opening, also when nobody talks in it (EK-052): {"from", "to": the lines it touches, or
    the last one before it, "range", "say": the words heard whole in it}. Its edges never cut a word."""
    pdir = Path(pdir)
    words = words if words is not None else load_json(pdir / 'transcript' / 'words.json') or []
    lines = lines if lines is not None else load_json(pdir / 'transcript' / 'sentences.json') or []
    a, b = opening.whole_words(a, b, words, (a + b) / 2)
    mine = [ln for ln in lines if ln['e'] > a + 0.1 and ln['s'] < b - 0.1] or [ln for ln in lines if ln['s'] <= a][-1:] or lines[:1]
    return {'from': f"L{mine[0]['n'] if mine else 1}", 'to': f"L{mine[-1]['n'] if mine else 1}", 'range': [round(max(0.0, a), 2), round(b, 2)],
            'say': ' '.join(w['w'] for w in words if w['s'] >= a - 0.05 and w['e'] <= b + 0.05)}


def listen(pdir, doc, quiet=False):
    """The careful words of the ticked scenes of a stream that was heard quickly (EK-034), their edges moved out of the new sentences
    and their lengths measured again. -> the list (changed) and whether anything was heard."""
    from . import quickwords as qw
    pdir = Path(pdir)
    rows = [r for r in doc['rows'] if r['take']]
    heard_s = qw.careful(pdir, [(r['a'], r['b']) for r in rows], quiet)
    if not heard_s:
        return doc, False
    was, w = length_of(doc), Whole(pdir, quiet=True)
    for r in rows:
        i = doc['rows'].index(r)
        lo = doc['rows'][i - 1]['b'] if i else 0.0
        hi = doc['rows'][i + 1]['a'] if i + 1 < len(doc['rows']) else w.total
        a, b = snapped(r['a'], r['b'], w.lines, min(lo, r['a']), max(hi, r['b']))
        hard = r.get('hard') or (False, False)
        r['a'], r['b'] = r['a'] if hard[0] else round(a, 2), r['b'] if hard[1] else round(b, 2)
        r['secs'] = w.plays(a, b, r['skip'])
    now = length_of(doc)
    save_json(path_of(pdir, doc.get('number', 1)), doc)
    if abs(now - was) > 0.10 * was:
        print(f'NOTE with the careful words it plays about {own_clock(now)}, not {own_clock(was)}: tell him')
    return doc, True


def approve(pdir, note='', k=1):
    pdir = Path(pdir)
    doc = load_json(path_of(pdir, k)) or die(f'no list yet: python run.py stream {pdir.name}{of_video(k)}')
    if not any(r['take'] for r in doc['rows']):
        die('nothing is ticked: there is no video')
    if doc.get('approved') and (pdir.with_name(doc.get('video') or '-')).is_dir():
        die(f"a video was made from this list already: {doc['video']} (python run.py stream {pdir.name}{of_video(k)} --undo first)")
    if k > 1:
        from . import morevideos
        morevideos.may_be_made(pdir, k, note)
        gone = [s['path'] for s in _project(pdir).get('sources') or [] if not Path(s['path']).is_file()]
        if gone:                                        # the first video was finished and the stream cleaned up: said before anything is heard again
            die('the recording of this stream is not there any more, so nothing more can be made from it yet: ' + ', '.join(gone)
                + '. Put it back under this name (a stream from the internet: download it again, tell him how big it is first), then the same command.')
    if not note and gameplay.waits(pdir, _project(pdir), doc):
        die(f'first the look at the story: python run.py stream {pdir.name}   (scenes came in for their gameplay, and nobody has read yet whether it still flows)')
    doc, _ = listen(pdir, doc)
    rows = [r for r in doc['rows'] if r['take']]
    dst = build(pdir, doc)
    signed = autopilot.sign(pdir, note)
    if signed:                                          # EK-042: his rule for streams: no question, written down instead
        autopilot.decided(pdir, f"The scenes: {len(rows)} of {len([r for r in doc['rows'] if r['kind'] != 'nothing'])}, as \"{doc['title']}\"", doc['story'], 'show me the scenes you left out', 'scenes', alone=True, video=dst.name)
        if said := gameplay.message(doc):                   # EK-051: what came in for its gameplay, what stayed out, and why
            autopilot.decided(pdir, said, '', 'take the ... in too', 'gameplay', alone=True, video=dst.name)
    now = datetime.now().isoformat(timespec='seconds')
    save_json(path_of(pdir, k), {**{x: v for x, v in doc.items() if x != 'by'}, 'approved': now, 'video': dst.name, **signed, **({'said': note} if note else {})})
    p = _project(dst)
    print(f"-> {dst.name}: {len(rows)} scene(s), {own_clock(p['duration'])} of your {own_clock(_project(pdir)['duration'])} stream; cut tightly it "
          f"plays about {own_clock(length_of(doc))}")
    op = opening_lines(dst)
    if said := modes.line(dst):
        print(f'   {said}')
    for x in scenestart.keep(pdir, dst, scenestart.of_list(pdir, doc)):
        print(f'   ! {x}')
    if op:
        print('   the opening for cut.json: "opening": ' + json.dumps({'kind': 'cold_open', 'parts': op}, ensure_ascii=False))
    print(f'next: python run.py takes {dst.name}   (then the edit goes on as with every gaming video, on {dst.name})')
    if k == 1:
        from . import morevideos
        for line in morevideos.after_the_first(pdir):
            print(line)
    print(f'the way back: python run.py stream {pdir.name}{of_video(k)} --undo')
    return dst


def jumps(project, timeline):
    """Where a video made from a stream leaves out more than JUMP_S between two scenes: [(clean time, seconds left out, what comes)]."""
    from .common import own_time
    scenes, clips, out = (project.get('stream') or {}).get('scenes') or [], timeline['tracks']['V1'], []
    for a, b in zip(scenes, scenes[1:]):
        gone = own_time(project['sources'], b['range'][0] + 0.05)[1] - own_time(project['sources'], a['range'][1] - 0.05)[1]
        c = next((c for c in clips if c['rec_range'][1] > b['range'][0] + 0.05 and c['rec_range'][0] < b['range'][1]), None)
        if gone >= JUMP_S and c:
            out.append((round(c['rec_in'] + max(0.0, b['range'][0] - c['rec_range'][0]), 1), round(gone), b['what']))
    return out


def jump_line(project, timeline):
    """The line of polish-input.txt that asks for a place card there."""
    js = jumps(project, timeline)
    if not js:
        return []
    return ['THE STORY JUMPS (part of the stream between two scenes is gone): ' + '; '.join(
        f'{fmt_ts(t)}, {own_clock(gone)} later: "{what}"' for t, gone, what in js)
        + '. Where a viewer would ask "where are we now?", a small place card on the first words there: graphics "topic", "words": '
        '{"kicker": "Thodi der baad", "text": "Hospital"} (in the language of ON-SCREEN TEXT); at most one a jump, none where the '
        'picture, a fail or "Attempt 2" says it already.']


def undo(pdir, k=1):
    pdir = Path(pdir)
    doc = load_json(path_of(pdir, k)) or {}
    if not doc.get('approved'):
        die('no video was made from this list yet')
    was = pdir.with_name(doc.get('video') or '-')
    if was.is_dir() and doc.get('video'):
        aside = was.with_name(f"{was.name}-before-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
        was.rename(aside)
        print(f'-> the project made from it is kept aside: {aside.name}')
    for x in ('approved', 'video', 'said', 'by'):
        doc.pop(x, None)
    save_json(path_of(pdir, k), doc)
    print('-> back to the list')


def after_cut(project, timeline):
    """`cut`'s last line for a video made from a stream: is it as long as he asked for?"""
    s = project.get('stream') or {}
    if not s.get('from') or not s.get('to'):
        return []
    now, to = float(timeline['duration']), float(s['to'])
    least, most = s['span'] if s.get('span') else (to * UNDER, to * OVER)      # (between two lengths: never over the longer one)
    line = f"-> it plays {own_clock(now)}; he asked for {asked({'span': s.get('span'), 'target': to})}"
    if now > most:
        weak = sorted((x for x in s['scenes'] if not any(x['n'] in y['needs'] for y in s['scenes'])), key=lambda x: x['strength'])[:3]
        return [line + ': too long. More middles out ("extra_removals"), or a whole scene: ' + '; '.join(
            f"{x['n']}. {x['what'][:50]} (recording {x['range'][0]:.0f}-{x['range'][1]:.0f} s)" for x in weak)]
    if now < least and not s.get('short_ok'):              # (EK-046: a further video is as long as its story)
        return [line + f": short. Take a scene more: python run.py stream {s['from']} (its list, \"left out\"), or tell him it is what is good"]
    return [line]


# ---------------------------------------------------------------- the command

def step(pdir, quiet=False, k=1):
    """What comes next for this stream: the helpers' reading, the choice, or the list (k: of which of its videos). -> (Whole, the list) when there is one."""
    pdir = Path(pdir)
    side_by_side(pdir)
    from . import funfresh, funnow, morevideos
    if line := funfresh.tell():                             # EK-041: what the weekly look brought, said once
        print(f'-> {line}')
    w = Whole(pdir)
    if entertains(w.project):                               # EK-045: one helper looks up what people laugh about now, beside the reading
        for line in funnow.ask(pdir):
            print(line)
    d, name = folder(pdir), pdir.name
    span = span_of((w.project.get('stream_whole') or {}).get('to')) or span_of(LENGTH)
    target = span[0]
    if not (d / 'parts.json').exists() or not list(d.glob('read-*.txt')):
        got = read_inputs(w)
        gone = sum(b - a for a, b in w.breaks)
        print(f'-> {own_clock(w.total - gone)} of stream to read' + (f' ({own_clock(gone)} of break screens left out)' if gone else '') + f': {len(got)} part(s) in '
              f'output/{name}/stream/: ' + ', '.join(f'{n}.txt (about {t} tokens)' for n, t in got))
        first = morevideos.told(pdir, 'read-01.txt')
        print(f'next: one editkaro-stream-reader helper a part ("Input: {first}"), then  python run.py stream {name}')
        return None
    rows, missing, problems = scenes(w)
    if missing:
        print(f"-> still to be read: {', '.join(f'{m}.txt' for m in missing)} (one editkaro-stream-reader helper each)")
        return None
    if problems:
        for x in problems:
            print(f'PROBLEM {x}')
        die('mend those files (you, or the helper that wrote them), then run this again')
    save_json(d / 'scenes.json', rows)
    choice = load_json(d / 'choice.json')
    if k > 1:
        choice = morevideos.choice_of(pdir, k) or die(f'there is no video {k} in this stream: python run.py stream {name} --more')
    old = load_json(path_of(pdir, k)) or {}
    if not choice:
        f, tokens = choose_input(w, rows)
        print(f'-> {len(rows)} scenes. The choice: {f} (about {tokens} tokens)')
        where = morevideos.told(pdir, 'choose-input.txt')
        print(f'next: one editkaro-stream-reader helper ("Input: {where}"), then  python run.py stream {name}')
        return None
    if k > 1 and old.get('to'):                             # (its own length, when he names one: "make the second one 12 minutes")
        span = span_of(old['to'])
        target = span[0]
    between = span[0] < span[1]
    key, same_length = key_of(pdir, choice, list(span)), old.get('span') == list(span) if between else not old.get('span') and old.get('target') == target
    # a list that became a video stays as it was until --undo: the careful words of its scenes came after it
    doc = old if old.get('rows') and (old.get('key') == key or 'key' not in old and old.get('approved') and same_length) else None
    if not doc:
        rows, problems = shorter(w, choice, rows)
        checked = old.get('opening') and old.get('opening_asked', old['opening']) == choice.get('opening')      # (its words were found once: the careful listen may write them another way)
        sight, told = opening.by_sight(w), []
        problems += check_choice(choice, rows, () if checked else w.words, k == 1, within(span, span[1]), opening.asked(w, 'choose-input.txt' if k == 1 else 'more-input.txt'))
        if sight and choice.get('opening') and not problems:                    # EK-052: every part of the opening onto what happens in the picture
            placed, wrong, told = opening.placed(opening.whole(w), choice['opening'], [r for r in rows if r['n'] in {number_of(x) for x in choice['scenes']}], w.words)
            problems += wrong
        if problems:
            for x in problems:
                print(f'PROBLEM {x}')
            die(f"mend stream/{'choice' if k == 1 or morevideos.source(pdir, k) == 'other' else 'more'}.json (you, or the helper that wrote it), then run this again")
        if 'key' not in old and old.get('sig') == sig(rows, choice, span if between else target):
            doc = old
        else:
            more = {'opening_asked': choice['opening'], **({'opening_moved': told} if told else {})} if sight and choice.get('opening') else {}
            doc = {**make(w, rows, {**choice, 'opening': placed} if more else choice, target, span, k > 1 and not old.get('to')), 'key': key, **more,
                   **({'number': k, 'from': morevideos.source(pdir, k), **({'to': old['to']} if old.get('to') else {})} if k > 1 else {})}
            if not old.get('rows'):
                doc = made_before(pdir, doc)
            save_json(path_of(pdir, k), doc)
    if gameplay.waits(pdir, w.project, doc):                # EK-051: he isn't there: somebody fresh reads whether the story still flows
        rows, _ = shorter(w, choice, scenes(w)[0])
        new, lines, waiting = gameplay.flow(w, doc, rows, lambda gone: {**doc, **make(w, rows, {**choice, **({'opening': doc['opening']} if doc.get('opening_asked') else {}), 'scenes': [x for x in choice['scenes'] if number_of(x['id']) not in gone]}, target, span)})
        print('\n'.join(lines))
        if waiting:
            return None
        doc = new
        save_json(path_of(pdir, k), doc)
    if not quiet:
        report(pdir, w, doc)
    return w, doc


def report(pdir, w, doc):
    k = doc.get('number', 1)
    name = Path(pdir).name + of_video(k)
    if doc.get('approved'):
        print(f"-> a video was made from this list on {doc['approved'][:16]}: {doc.get('video')} (undo: python run.py stream {name} --undo)")
    print('\n'.join(owner_lines(doc, w.total)))
    ticked = {r['n'] for r in doc['rows'] if r['take']}
    for r in doc['rows']:
        lost = [m for m in r['needs'] if r['take'] and m not in ticked and m not in r.get('alone', ())]
        if lost:
            print(f"NOTE {r['n']} needs {', '.join(map(str, lost))} before it, and that is left out: does it still make sense?")
    if doc.get('approved'):
        return
    for x in scenestart.of_list(pdir, doc):                 # 1 January 2027: what a scene is about lies before it
        print(f'NOTE {scenestart.line(x)}')
    if doc.get('opening_moved'):                            # EK-052
        print('\n'.join(f'NOTE {x}' for x in doc['opening_moved']))
    if autopilot.on(pdir):
        print(f'AUTOPILOT: don\'t show it, don\'t ask. Read it as a viewer: one story, a strong opening, as long as he wanted? Change it (--keep, --take) or go on: '
              f'python run.py stream {name} --approve   ("show me the list first": python run.py stream {name} --ask)')
        return
    print(f'next: show him the list as it is (or the page: python run.py stream {name} --open, in the background). His yes: python run.py '
          f'stream {name} --approve --note "<his words>"; "without 4, take 9 too": --keep 4 --take 9; "make it 15": --to 15')


def main():
    ap = argparse.ArgumentParser(prog='run.py stream', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stream', help='a link, a file, or the name of a stream that is here already')
    ap.add_argument('--to', metavar='MINUTES', help='how long the video should be: 10, or 10-15 = between the two, the good scenes decide (10-15 when he says nothing)')
    ap.add_argument('--name', default=None, help='the name of its project')
    ap.add_argument('--lang', default=None, help='auto (default), hinglish, en or hi')
    ap.add_argument('--keep', metavar='4,7', help='these scenes stay out of the video')
    ap.add_argument('--take', metavar='9', help='these scenes come in')
    ap.add_argument('--list', action='store_true', help='a channel\'s link: all its streams, and what of each can be used')
    ap.add_argument('--words', metavar='FOLDER', help='the words of this stream from another copy of it (its times are fitted, or it is refused)')
    ap.add_argument('--listen', action='store_true', help='the careful words of the ticked scenes now (his yes does it otherwise)')
    ap.add_argument('--open', action='store_true', help='the list as a page with pictures and tick boxes (in the background)')
    ap.add_argument('--no-browser', action='store_true', help='--open: print the link only')
    ap.add_argument('--approve', action='store_true', help='his yes: the video\'s own project is made')
    ap.add_argument('--note', default='', help='his words with the yes (kept)')
    ap.add_argument('--opening', action='store_true', help='EK-052: of a video made from a stream: is something seen to happen in every part of its opening?')
    ap.add_argument('--move', metavar='2,4', help='... these parts onto the event near them (all: every one that needs it; 1=163.0: onto this second of the recording; 3=out)')
    ap.add_argument('--more', action='store_true', help='EK-046: is there another video in this stream? What comes next to find out, then the answer')
    ap.add_argument('--video', type=int, default=1, metavar='K', help='the list of its 2nd, 3rd ... video (with --keep, --take, --to, --approve, --undo, --open)')
    ap.add_argument('--other', action='store_true', help='the same as --video 2')
    ap.add_argument('--videos', choices=('auto', 'one'), help='"only one video from this stream" (one), or look for more (auto)')
    ap.add_argument('--undo', action='store_true', help='back to the list')
    ap.add_argument('--autopilot', action='store_true', help='EK-042: no questions on the way (a stream does that by itself)')
    ap.add_argument('--ask', action='store_true', help='... "show me the list first": the list and the storyboard wait for his yes')
    ap.add_argument('--mode', help='EK-048: his word for the video: basic, standard or advanced (default: settings "mode")')
    ap.add_argument('--what', action='store_true', help='is this link a live stream or a normal video?')
    ap.add_argument('--walkthrough', action='store_true', help='EK-041: he calls it a walkthrough: every step of the mission, few memes')
    ap.add_argument('--fun', action='store_true', help='... and back: made to entertain (what a stream\'s video is by itself)')
    ap.add_argument('--chat', action='store_true', help='fetch the chat of the stream again (EK-041; without names)')
    a = ap.parse_args()
    if a.to and not span_of(a.to):
        die(f'{a.to!r} is not a length: 10 (minutes), 10:30, or 10-15 (between the two)')
    if a.mode and not modes.clean(a.mode):
        die(f'"{a.mode}" is no mode: {", ".join(modes.NAMES)} (or off)')
    if a.what:
        print(what_is(a.stream))
        return
    from . import quicklook
    if a.list or quicklook.is_list(a.stream):
        quicklook.report(a.stream)
        return
    k = 2 if a.other else a.video
    if k < 1:
        die('--video 1 is the first one, --video 2 the second')
    here = OUTPUT / a.stream
    if not (here / 'project.json').exists() and not Path(a.stream).is_dir():
        pdir = start(a.stream, a.to or LENGTH, a.name, a.lang, a.words)
        if a.mode:
            modes.choose(pdir, a.mode)
        if said := modes.line(pdir):
            print(f'tell him: {said}', flush=True)
    else:
        pdir = project_dir(a.stream)
        p = _project(pdir)
        side_by_side(pdir)
        if a.to and k > 1:                                  # (another length for this one: the first video keeps its own)
            save_json(path_of(pdir, k), {**(load_json(path_of(pdir, k)) or {}), 'to': a.to})
        elif a.to or not p.get('stream_whole'):
            p.setdefault('stream_whole', {})['to'] = a.to or (p.get('stream_whole') or {}).get('to') or LENGTH
            for s in p['sources']:
                s.setdefault('stream_s', round(float(s.get('file_duration') or s['duration']), 1))
            save_json(pdir / 'project.json', p)
        if a.mode:                                          # (the videos made from it from now on; one that is there: python run.py mode <video>)
            modes.choose(pdir, a.mode)
            print('\n'.join(modes.told(pdir)[:2]))
    if a.walkthrough or a.fun:
        p = _project(pdir)
        p.setdefault('stream_whole', {})['kind'] = 'walkthrough' if a.walkthrough else 'entertainment'
        save_json(pdir / 'project.json', p)
    if a.autopilot or a.ask:
        p = _project(pdir)
        p['autopilot'] = bool(a.autopilot)
        save_json(pdir / 'project.json', p)
    if a.videos:
        p = _project(pdir)
        p.setdefault('stream_whole', {})['videos'] = a.videos
        save_json(pdir / 'project.json', p)
        print('-> one video from this stream' if a.videos == 'one' else f'-> after the first video this stream is looked at for more: python run.py stream {pdir.name} --more')
        if not a.more:
            return
    if a.undo:
        return undo(pdir, k)
    if a.opening or a.move:
        return opening.report(pdir, a.move)
    if a.more:
        from . import morevideos
        return morevideos.look(pdir)
    if a.chat:
        from . import chat
        chat.ensure(pdir, again=True)
        return
    if k > 1 and not (load_json(path_of(pdir, k)) or {}).get('rows'):
        step(pdir, quiet=True, k=k)                         # (its list is written the first time somebody asks for it)
    doc = load_json(path_of(pdir, k)) or {}
    if a.keep or a.take:
        known = {r['n'] for r in doc.get('rows') or []}
        out, more = numbers(a.keep), numbers(a.take)
        bad = [n for n in (*out, *more) if n not in known]
        if bad or not doc:
            die(f"there is no number {', '.join(map(str, bad))} on the list" if doc else f'no list yet: python run.py stream {pdir.name}')
        for r in doc['rows']:
            r['take'] = r['n'] in more or r['take'] and r['n'] not in out
        save_json(path_of(pdir, k), {**doc, 'changed': True})
    if a.listen:
        if not doc.get('rows'):
            die(f'no list yet: python run.py stream {pdir.name}')
        if not listen(pdir, doc)[1]:
            print('-> the ticked scenes have their careful words already')
        return
    if a.approve:
        return approve(pdir, a.note, k)
    if a.open:
        got = step(pdir, quiet=True, k=k)
        if got:
            from .boardserver import serve
            w, doc = got
            write_page(pdir, doc, w.total)
            serve(pdir, open_browser=not a.no_browser, board=board_of(pdir, k=k), what='the best parts of the stream, with a tick box a scene',
                  answer=lambda: answers_text(pdir, k))
        return
    step(pdir, k=k)


if __name__ == '__main__':
    main()
