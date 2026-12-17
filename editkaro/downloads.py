"""B-roll downloads several at a time (2.1.0, vision 009, idea 6).

The search, the judges and --place stay as they are: they still ask for each file one by one. Just before such a loop,
the same files are fetched together (settings "downloads_at_once", 3 by default) with the very same functions
(assets.search_copy, assets.piece, the GIF files ...), so the library's cases A-E, the same-video check and "gone" all
stay. Each result is kept for that function's next call with the same arguments, which then returns it at once (a file
on disk, or "failed": a failed download is not tried a second time in the same moment).

Two downloads of one video never run at the same time (a second piece of it may be cut from the first, case A).
YouTube may answer "Too Many Requests" (HTTP 429) or ask for its sign-in check: then everything goes back to one at a
time for the rest of the run, nothing is fetched for 60 s (then 2, then 5 minutes; after that no more waiting), and
that download is tried once more. The sign-in check keeps youtube.run()'s own handling (the cookies file) first.
Each worker opens the library's database for itself (library.connect() is per call; SQLite in WAL mode waits its turn).
`downloads_at_once: 1` fetches nothing ahead: every loop downloads one by one, exactly as before.
"""
import inspect
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .common import settings

AT_ONCE = 3
WAITS = (60, 120, 300)        # seconds without any download after YouTube said "too many requests" (1st, 2nd, 3rd time)
_NOT = object()
_lock = threading.Lock()
_ready = {}                   # (function name, its arguments) -> the result fetched ahead, taken by its next call
_state = {'slowed': 0}        # how often YouTube asked us to slow down in this run (then one at a time)


def at_once():
    """How many downloads run together: settings "downloads_at_once" (1 after YouTube asked us to slow down)."""
    if _state['slowed'] or os.environ.get('EDITKARO_DOWNLOADS') == 'one':     # (the tests: one at a time unless a
        return 1                                                             # test turns it on)
    try:
        return max(1, int(settings().get('downloads_at_once', AT_ONCE) or 1))
    except (TypeError, ValueError):
        return AT_ONCE


def _key(fn, args, kwargs):
    """The call's key: the function's name and every argument in order, defaults filled in (search_copy(v) and
    search_copy(v, 'yt') are the same call)."""
    try:
        sig = inspect.signature(fn)
        b = sig.bind(*args, **kwargs)
        b.apply_defaults()
        vals = []
        for name, v in b.arguments.items():                 # (*args and **kwargs spread out, as ready() gets them)
            kind = sig.parameters[name].kind
            vals += list(v) if kind is inspect.Parameter.VAR_POSITIONAL else \
                sorted(v.items()) if kind is inspect.Parameter.VAR_KEYWORD else [v]
        k = fn.__name__, tuple(vals)
    except (TypeError, ValueError):
        k = fn.__name__, tuple(args) + tuple(sorted(kwargs.items()))
    try:
        hash(k)
        return k
    except TypeError:                                        # (a dict among them: its text stands for it)
        return k[0], repr(k[1])


def job(fn, *args, group=None, **kwargs):
    """One download: fn(*args, **kwargs). group: jobs of the same group (one video) run one after another."""
    k = _key(fn, args, kwargs)
    return {'fn': fn, 'args': args, 'kwargs': kwargs, 'key': k, 'group': group if group is not None else k}


def ready(name, *args):
    """(True, result) when this call was fetched ahead (taken once; a result whose file is gone doesn't count), else
    (False, None). The download functions ask this first, with every argument in their own order."""
    with _lock:
        got = _ready.pop((name, tuple(args)), _NOT)
    if got is _NOT:
        return False, None
    p = got[0] if isinstance(got, tuple) and got else got
    if isinstance(p, (str, Path)) and not Path(p).exists():
        return False, None
    return True, got


def failed(result):
    """A download function's "nothing": None, or (None, None)."""
    return result is None or (isinstance(result, tuple) and bool(result) and result[0] is None)


class _Gate:
    """At most `limit` downloads at once; none at all until `until` (a back-off)."""

    def __init__(self, limit):
        self.limit, self.active, self.until = limit, 0, 0.0
        self.cv = threading.Condition()

    def __enter__(self):
        with self.cv:
            while True:
                left = self.until - time.monotonic()
                if self.active < self.limit and left <= 0:
                    break
                self.cv.wait(timeout=min(1.0, left) if left > 0 else None)
            self.active += 1

    def __exit__(self, *exc):
        with self.cv:
            self.active -= 1
            self.cv.notify_all()

    def slow_down(self, wait):
        with self.cv:
            self.limit = 1
            self.until = max(self.until, time.monotonic() + wait)
            self.cv.notify_all()


def _back_off(gate, quiet):
    """YouTube asked us to slow down: one at a time from now on; -> True when the download should be tried again (after
    the wait), False when the waits are used up for this run."""
    with _lock:
        n = _state['slowed']
        _state['slowed'] = n + 1
    if n >= len(WAITS):
        gate.slow_down(0)
        return False
    wait = WAITS[n]
    if not quiet:
        print(f'   ! YouTube says "too many requests" (or asks for its sign-in check): one download at a time now; '
              f'waiting {wait} s, then trying again', flush=True)
    gate.slow_down(wait)
    return True


def _run_one(j, gate, quiet):
    from . import youtube
    for attempt in (0, 1):
        with gate:
            youtube.watch()
            try:
                res = j['fn'](*j['args'], **j['kwargs'])
            except Exception as e:
                if e.__class__.__name__ == 'NotInTests':
                    raise
                return _NOT                                  # (the loop tries it itself, and says why)
            slowed = youtube.slowed()
        if attempt or not (slowed and failed(res)) or not _back_off(gate, quiet):
            return res


def fetch_many(jobs, n=None, quiet=False, keep=True):
    """Runs the jobs, at most n at a time (settings "downloads_at_once"), the jobs of one group one after another
    in their order; the same call twice runs once. -> {key: result}; each result is also kept for that function's next
    call with the same arguments (ready(); keep=False: not kept). A job that raised is left out (its loop runs it
    again and says why)."""
    n = at_once() if n is None else n
    groups, seen = {}, set()
    for j in jobs:
        if j['key'] in seen:
            continue
        seen.add(j['key'])
        groups.setdefault(j['group'], []).append(j)
    with _lock:
        for k in seen:
            _ready.pop(k, None)                              # (fetched now: an older result never answers for it)
    if not groups:
        return {}
    gate = _Gate(max(1, int(n)))
    results = {}

    def run_group(group):
        return [(j['key'], _run_one(j, gate, quiet)) for j in group]

    with ThreadPoolExecutor(max_workers=max(1, min(int(n), len(groups)))) as ex:
        for done in ex.map(run_group, list(groups.values())):
            for k, res in done:
                if res is not _NOT:
                    results[k] = res
    if keep:
        with _lock:
            _ready.update(results)
    return results


def prefetch(jobs, quiet=False):
    """fetch_many() for the loop that follows, when it is worth it: nothing with `downloads_at_once: 1`, after YouTube
    asked us to slow down, or for fewer than 2 different videos (the loop fetches them itself, as before)."""
    n = at_once()
    if n <= 1 or len({j['group'] for j in jobs}) < 2:
        return {}
    try:                                                     # the library's database made (or upgraded) here, once,
        from . import library                                # before several workers open it (a test's guard stops
        with library.connect():                              # this before anything is opened: a job that really opens
            pass                                             # it still fails there)
    except Exception:
        pass
    return fetch_many(jobs, n, quiet=quiet)


def reset():
    """A fresh start (the tests): nothing fetched ahead, YouTube never asked us to slow down."""
    with _lock:
        _ready.clear()
        _state['slowed'] = 0
