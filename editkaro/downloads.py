"""B-roll downloads several at a time (2.1.0, vision 009, idea 6).

The search, the judges and --place stay as they are: they still ask for each file one by one. Just before such a loop,
the same files are fetched together (settings "downloads_at_once", 3 by default) with the very same functions
(assets.search_copy, assets.piece, the GIF files ...), so the library's cases A-E, the same-video check and "gone" all
stay. Each result is kept for that function's next call with the same arguments, which then returns it at once (a file
on disk, or "failed": a failed download is not tried a second time in the same moment).

Two downloads of one video never run at the same time (a second piece of it may be cut from the first, case A).
EK-017: YouTube's videos start at a steady pace, whatever the number of workers, and a refused one never holds up the
others (youtube.py: the pace, the rest, the line). After a refusal downloads go one at a time for the rest of the run.
Who has other work goes on and tries the line again later (try_again(): the search); who has none waits (patient: the
pieces of --place): the refused downloads then run once more, after all the others.
Each worker opens the library's database for itself (library.connect() is per call; SQLite in WAL mode waits its turn).
`downloads_at_once: 1` fetches nothing ahead: every loop downloads one by one, exactly as before.
EK-017 phase 2, two lines of work: looking through a video's pictures takes about 3 times as long as fetching it. So inside
`with beside():` (the B-roll search) prefetch() only starts the downloads and comes back at once: the loop looks at the
first video while the next ones come, and ready() waits only for the one it asks for. start(jobs, 'next') fetches what the
search needs later (the next subjects' pools), one at a time, never in the way of the loop: what has not started when the
loop asks for it is taken back and fetched at once.
"""
import contextlib
import inspect
import os
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from . import estimate, youtube
from .common import settings

AT_ONCE = 3
_NOT = object()
_lock = threading.Lock()
_ready = {}                   # (function name, its arguments) -> the result fetched ahead, taken by its next call
_side = {'on': False, 'lanes': {}, 'gate': None}          # beside(): is it on, its workers, how many may run at once
_worker = threading.local()                               # is this thread one of those workers


def at_once():
    """How many downloads run together: settings "downloads_at_once" (1 after YouTube refused)."""
    if youtube.ever_refused() or os.environ.get('EDITKARO_DOWNLOADS') == 'one':     # (the tests: one at a time unless a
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
    (False, None). The download functions ask this first, with every argument in their own order. (One that runs beside the
    work never asks: it would find itself, and wait for itself.)"""
    if getattr(_worker, 'on', False):
        return False, None
    with _lock:
        got = _ready.pop((name, tuple(args)), _NOT)
    if isinstance(got, _Beside):
        got = got.take()                                     # (waits for this one only)
    if got is _NOT:
        return False, None
    p = got[0] if isinstance(got, tuple) and got else got
    if isinstance(p, (str, Path)) and not Path(p).exists():
        return False, None
    return True, got


def failed(result):
    """A download function's "nothing": None, or (None, None)."""
    return result is None or (isinstance(result, tuple) and bool(result) and result[0] is None)


class _Beside:
    """One download started beside the work."""

    def __init__(self, j):
        self.job, self.future = j, Future()

    def run(self, gate):
        if not self.future.set_running_or_notify_cancel():
            return                                           # (the loop took it back)
        if youtube.resting():                                # YouTube refuses for now: not asked, so not refused either
            self.future.set_result((_NOT, False, []))
            return
        _worker.on = True
        try:
            with youtube.beside() as keys:
                self.future.set_result((*_run_one(self.job, gate), keys))
        except BaseException as e:                           # (the loop that asks for it gets it)
            self.future.set_exception(e)
        finally:
            _worker.on = False

    def take(self):
        """The result, or _NOT: it had not started (the caller fetches it itself, now), it raised, or YouTube refused it
        and would answer again by now."""
        if self.future.cancel():
            return _NOT
        res, refused, keys = self.future.result()
        if refused:
            if not youtube.resting():
                return _NOT
            youtube.refused_beside(keys)                     # now it counts: for the place that asks
        return res


@contextlib.contextmanager
def beside():
    """Inside, prefetch() starts its downloads and comes back at once (see the top of this file)."""
    _side['on'] = True
    try:
        yield
    finally:
        stop_beside()


def stop_beside():
    """No more downloads beside the work: the ones that run end, the others are dropped."""
    with _lock:
        lanes = list(_side['lanes'].values())
        _side.update(on=False, lanes={}, gate=None)
        for k in [k for k, v in _ready.items() if isinstance(v, _Beside)]:
            _ready.pop(k).future.cancel()
    for ex in lanes:
        ex.shutdown(wait=True, cancel_futures=True)


def start(jobs, lane='now'):
    """Starts these downloads beside the work (only inside beside(), and with "downloads_at_once" above 1). lane 'now':
    the loop that follows asks for them; 'next': for later, one at a time. -> how many were started."""
    n = at_once()
    if not _side['on'] or n <= 1:
        return 0
    _open_library_once()
    groups, new = {}, 0
    with _lock:
        for j in jobs:
            if j['key'] in _ready:
                continue
            _ready[j['key']] = b = _Beside(j)
            groups.setdefault(j['group'], []).append(b)
            new += 1
        gate = _side['gate'] = _side['gate'] or _Gate(n + 1)
        if groups and lane not in _side['lanes']:
            _side['lanes'][lane] = ThreadPoolExecutor(max_workers=n if lane == 'now' else 1)
        for g in groups.values():
            _side['lanes'][lane].submit(lambda g=g: [b.run(gate) for b in g])
    return new


class _Gate:
    """At most `limit` downloads at once (1 from the moment YouTube refuses)."""

    def __init__(self, limit):
        self.limit, self.active = limit, 0
        self.cv = threading.Condition()

    def __enter__(self):
        with self.cv:
            self.cv.wait_for(lambda: self.active < self.limit)
            self.active += 1

    def __exit__(self, *exc):
        with self.cv:
            self.active -= 1
            if youtube.ever_refused():
                self.limit = 1
            self.cv.notify_all()


def _run_one(j, gate, patient=False):
    """-> (the result, or _NOT when it raised; was it refused by YouTube)"""
    with gate:
        youtube.watch()
        try:
            with youtube.patiently(patient):
                res = j['fn'](*j['args'], **j['kwargs'])
        except Exception as e:
            if e.__class__.__name__ == 'NotInTests':
                raise
            return _NOT, False                               # (the loop tries it itself, and says why)
        return res, youtube.slowed() and failed(res)


def fetch_many(jobs, n=None, quiet=False, keep=True, patient=False):
    """Runs the jobs, at most n at a time (settings "downloads_at_once"), the jobs of one group one after another
    in their order; the same call twice runs once. -> {key: result}; each result is also kept for that function's next
    call with the same arguments (ready(); keep=False: not kept). A job that raised is left out (its loop runs it
    again and says why). EK-017: one that YouTube refused is a failed one here, at once (the search tries it again
    later); patient: the refused ones run again after all the others, each waiting for YouTube's rest to end."""
    n = at_once() if n is None else n
    groups, seen, results, later = {}, set(), {}, []
    for j in jobs:
        if j['key'] in seen:
            continue
        seen.add(j['key'])
        with _lock:
            old = _ready.pop(j['key'], None)                 # (fetched now: an older result never answers for it)
        got = old.take() if isinstance(old, _Beside) else _NOT
        if got is not _NOT:                                  # (it runs beside the work already: never twice)
            results[j['key']] = got
            continue
        groups.setdefault(j['group'], []).append(j)
    if not seen:
        return {}
    gate = _Gate(max(1, int(n)))

    def run_group(group):
        return [(j, *_run_one(j, gate)) for j in group]

    with ThreadPoolExecutor(max_workers=max(1, min(int(n), len(groups) or 1))) as ex:
        for done in ex.map(run_group, list(groups.values())):
            for j, res, refused in done:
                if res is not _NOT:
                    results[j['key']] = res
                if refused:
                    later.append(j)
    if patient and later:
        if not quiet:
            print(f'   YouTube refused {len(later)} of {len(seen)} downloads: they are tried again now, one by one', flush=True)
        for j in later:
            res, _ = _run_one(j, gate, patient=True)
            if res is not _NOT:
                results[j['key']] = res
    if keep:
        with _lock:
            _ready.update(results)
    return results


def prefetch(jobs, quiet=False, patient=False):
    """fetch_many() for the loop that follows, when it is worth it: nothing with `downloads_at_once: 1`, after YouTube
    refused, or for fewer than 2 different videos (the loop fetches them itself, as before). Inside beside() they are
    only started: the loop goes on at once and waits for each one when it asks for it."""
    n = at_once()
    if n <= 1 or len({j['group'] for j in jobs}) < 2:
        return {}
    if _side['on'] and not patient:
        start(jobs)
        return {}
    _open_library_once()
    return fetch_many(jobs, n, quiet=quiet, patient=patient)


def _open_library_once():
    """The library's database made (or upgraded) here, once, before several workers open it (a test's guard stops this
    before anything is opened: a job that really opens it still fails there)."""
    try:
        from . import library
        with library.connect():
            pass
    except Exception:
        pass


def try_again(fetch, waiting, quiet=False):
    """EK-017: one more try for what YouTube refused, one by one at its pace, after its rest is over or as soon as a new
    login file is there. waiting: {video id or "search: ...": why} (youtube.line()). fetch(id) downloads one. An "age"
    one needs a login: it is left while there is none. -> the ones YouTube answered about now (the video came, or it
    really is gone; a search: YouTube answers again)."""
    todo = [k for k, why in waiting.items() if why != 'age' or youtube.login()]
    if not todo:
        return []
    with estimate.measured('rest'):
        youtube.wait_rest(always=True, quiet=quiet)
    answered = []
    for k in [k for k in todo if not k.startswith('search: ')]:
        youtube.watch()
        fetch(k)
        if youtube.slowed():                                 # refused again: the rest of the line isn't asked now
            break
        if youtube.line().get(k) != 'age' or youtube.login():
            youtube.off_line(k)
            answered.append(k)
    if not youtube.resting():
        for k in [k for k in todo if k.startswith('search: ')]:
            youtube.off_line(k)
            answered.append(k)
    return answered


def reset():
    """A fresh start (the tests): nothing fetched ahead, YouTube never refused."""
    stop_beside()
    with _lock:
        _ready.clear()
    youtube.reset()
