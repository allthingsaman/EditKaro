"""How long a B-roll search takes, said honestly (EK-017): at its start, in `broll <project> --steps`, and every 10 places
while it runs.

    places on the internet  x  videos a place  x  (seconds a video + pictures a video x seconds a picture)
                            +  what a place takes besides (its searches, GIFs, maps)

The numbers are the ones measured on this computer: every search notes its places, videos, pictures and seconds
(timing.jsonl, the stopwatch of EK-016), and the last SEARCHES of them count. Before the first one: the search of
23 December 2026 (39 places, 128 videos in 52 minutes; 340 pictures a video, half of the time spent on them). While the
search runs, its own speed takes over more and more.
"""
import contextlib
import threading
import time
from pathlib import Path

from .common import clock

EVERY = 10                  # places between two lines about the time left
SEARCHES = 3                # the last searches whose numbers count
MIN_VIDEOS = 10             # a search with fewer new videos says little about the speed
FIRST = {'videos_a_place': 3.0, 'pictures_a_video': 340.0, 'video_s': 5.7, 'picture_s': 0.057, 'place_s': 0.0}
QUICK_S = 6.0               # a place that needs no video from the internet (the library, your file, a GIF)
WEIGHT = 10                 # the first estimate weighs as much as this many places of the running search

_lock = threading.Lock()
_counts = {'videos': 0, 'pictures': 0}
_busy = {k: [0, 0.0, 0.0] for k in ('video', 'picture', 'rest')}      # kind -> [how many run now, since when, seconds so far]


@contextlib.contextmanager
def measured(kind):
    """The seconds spent on this kind, by the clock: three downloads side by side count once."""
    b = _busy[kind]
    with _lock:
        b[0] += 1
        if b[0] == 1:
            b[1] = time.monotonic()
    try:
        yield
    finally:
        with _lock:
            b[0] -= 1
            if b[0] == 0:
                b[2] += time.monotonic() - b[1]


def count(what, n=1):
    with _lock:
        _counts[what] += n


def start():
    """A search starts: everything counted from here."""
    with _lock:
        for k in _counts:
            _counts[k] = 0
        for b in _busy.values():
            b[2] = 0.0


def numbers():
    """{'videos', 'pictures', 'video_s', 'picture_s', 'rest_s' (waiting for YouTube at the end)} since start()."""
    with _lock:
        return {**_counts, **{f'{k}_s': round(b[2], 1) for k, b in _busy.items()}}


def speeds(output=None):
    """The numbers of FIRST as measured by the last searches of every project, with 'from': where they come from."""
    from . import common, timing
    runs = []
    for f in Path(output or common.OUTPUT).glob('*/timing.jsonl'):
        runs += [r for r in timing.read(f.parent) if isinstance(r.get('counts'), dict)
                 and (r['counts'].get('videos') or 0) >= MIN_VIDEOS and (r['counts'].get('places') or 0) > 0]
    runs = sorted(runs, key=lambda r: r['a'])[-SEARCHES:]
    if not runs:
        return {**FIRST, 'from': 'the search of 23 December 2026'}
    t = {k: sum(float(r['counts'].get(k) or 0) for r in runs)
         for k in ('places', 'videos', 'pictures', 'video_s', 'picture_s', 'rest_s', 'search_s')}
    return {'videos_a_place': t['videos'] / t['places'],
            'pictures_a_video': t['pictures'] / t['videos'], 'video_s': t['video_s'] / t['videos'],
            'picture_s': t['picture_s'] / t['pictures'] if t['pictures'] else FIRST['picture_s'],
            'place_s': max(0.0, t['search_s'] - t['video_s'] - t['picture_s'] - t['rest_s']) / t['places'],
            'from': 'your last search' if len(runs) == 1 else f'your last {len(runs)} searches'}


def place_seconds(s):
    """One place on the internet, with these speeds."""
    return s['videos_a_place'] * (s['video_s'] + s['pictures_a_video'] * s['picture_s']) + s['place_s']


def seconds(places, quick=0, s=None):
    return places * place_seconds(s or speeds()) + quick * QUICK_S


def about(sec):
    """A time as honest as it is: "under a minute", "12 min", "2 h 45 min" (steps of 5 minutes from half an hour on)."""
    m = sec / 60
    if m < 1:
        return 'under a minute'
    m = int(round(m)) if m < 30 else int(5 * round(m / 5))
    return f'{m} min' if m < 60 else f'{m // 60} h' + (f' {m % 60:02d} min' if m % 60 else '')


def first_line(places, quick=0, s=None):
    """What `--steps` and the start of a search say."""
    s = s or speeds()
    rest = f', and {quick} without the internet (the library, your files, GIFs)' if quick else ''
    if not places:
        return f'-> the search: {about(seconds(0, quick, s))}: nothing to download{rest}'
    n = places * s['videos_a_place']
    return (f'-> the search: about {about(seconds(places, quick, s))} for {places} place{"s" if places != 1 else ""} on the '
            f'internet{rest}: about {n:.0f} videos, {s["video_s"] + s["pictures_a_video"] * s["picture_s"]:.0f} s each to '
            f'fetch and look through (measured: {s["from"]})')


class Running:
    """The estimate of a search that runs: place by place, corrected by its own speed."""

    def __init__(self, places, quick=0, s=None):
        self.s = s or speeds()
        self.one = place_seconds(self.s)
        self.share = QUICK_S / self.one if self.one else 1.0          # a quick place counts as this much of a place
        self.places, self.quick = places, quick
        self.done = self.quick_done = 0
        self.first = seconds(places, quick, self.s)
        self.t0 = time.monotonic()
        start()

    def place(self, quick=False):
        """A place is done -> is it time for a line?"""
        if quick:
            self.quick_done += 1
        else:
            self.done += 1
        n = self.done + self.quick_done
        return n % EVERY == 0 and n < self.places + self.quick

    def elapsed(self):
        return time.monotonic() - self.t0

    def left(self, waiting=0):
        """Seconds left: the places to do at a speed between the first estimate's and this search's own (the more places
        done, the more its own), and the videos in the line."""
        did = self.done + self.quick_done * self.share
        a_place = (self.one * WEIGHT + self.elapsed()) / (WEIGHT + did)
        todo = max(0, self.places - self.done) + max(0, self.quick - self.quick_done) * self.share
        return todo * a_place + waiting * (self.s['video_s'] + self.s['pictures_a_video'] * self.s['picture_s'])

    def line(self, waiting=0):
        n = self.done + self.quick_done
        wait = f'; {waiting} video{"s" if waiting != 1 else ""} YouTube refused wait{"" if waiting != 1 else "s"} for ' \
               'another try' if waiting else ''
        return (f'-> {n} of {self.places + self.quick} places in {about(self.elapsed())}: about '
                f'{about(self.left(waiting))} left{wait}')

    def finish(self):
        """The end: the numbers for the next estimate, and how far off the first one was."""
        took, n = self.elapsed(), self.done + self.quick_done
        if not n:
            return ''
        clock(counts={**numbers(), 'places': self.done, 'quick': self.quick_done, 'search_s': round(took, 1),
                      'estimate_s': round(self.first, 1)})
        off = (took - self.first) / self.first if self.first else 0.0
        return (f'-> the search took {about(took)}; the first estimate was {about(self.first)}' +
                (f' ({abs(off):.0%} too {"short" if off > 0 else "long"})' if abs(off) >= 0.05 else ' (right)'))
