"""Small copies that stand in for the sharp clips (EK-017 phase 2): `broll <project> --place --draft`.

The search leaves a small copy (360p) of every video it looked through. The sharp pieces of the edit come from the internet
one by one (6 seconds apart, some 15 to 25 minutes for 120 clips), and polish, the first look of the critic and the captions
don't need them. So --draft lays the small copies on V2 at once, at exactly the places the sharp ones will have, and
`broll <project> --sharp` (in the background, meanwhile) fetches the sharp pieces and puts them in their place: the same
seconds of the same video, nothing else of the timeline is touched, so what polish laid on it stays.

A stand-in never leaves the edit unseen: the storyboard and the critic's packet say how many there are, and export, render
and resolve refuse while one is left.
"""
from pathlib import Path

from .common import die, load_json, probe, rate, save_json, settings

TRIES = 3                      # the timeline changed while the sharp clips were looked at: again, on the new one


def copy_of(aid):
    """The small copy of a library video that is on disk (its path, times as in the video itself), or None."""
    from . import assets, library_files as lf
    site, vid = assets.site_of(aid)
    p = assets.library() / site / vid / 'search.mp4' if site else None
    return p if p and p.exists() and lf.quick_ok(p) else None


def left(timeline):
    """The clips on V2 that are still small copies: their names, in order."""
    media = (timeline or {}).get('media') or {}
    return [it.get('plan') for it in ((timeline or {}).get('tracks') or {}).get('V2') or []
            if (media.get(it.get('media')) or {}).get('draft')]


def line(timeline):
    """For the storyboard and the critic: how many clips are small copies for now, or ''."""
    ids = left(timeline)
    if not ids:
        return ''
    return (f'{len(ids)} clip{"s are" if len(ids) != 1 else " is"} a small, soft copy for now ({", ".join(ids[:12])}'
            f'{" ..." if len(ids) > 12 else ""}): the sharp one{"s come" if len(ids) != 1 else " comes"} before the edit '
            'goes to Resolve, at the same places')


def refuse(timeline, pdir, what):
    """Stop `what` (export, render, resolve) while a small copy stands in for a clip."""
    n = len(left(timeline))
    if n:
        die(f'{what}: {n} clip{"s are" if n != 1 else " is"} still a small copy that stands in for the sharp one: '
            f'python run.py broll {Path(pdir).name} --sharp  (it fetches them and puts them in their place)')


def _rows(timeline):
    """[(the item on V2 or in the candidates, its media)] of every stand-in."""
    media = timeline.get('media') or {}
    return [(it, media[it['media']]) for it in (timeline['tracks'].get('V2') or []) + (timeline.get('candidates') or [])
            if (media.get(it.get('media')) or {}).get('draft')]


def _span(it, m, fps):
    a = float(m.get('offset') or 0) + float(it['src_in'])
    n = it['len_f'] / fps if it.get('len_f') else float(it['src_out']) - float(it['src_in'])
    return round(a, 3), round(a + n, 3)


def _swap(timeline, height):
    """The sharp pieces that are there put in their stand-ins' places. -> (how many, [what could not be fetched])."""
    from . import broll
    fps, done, missing = float(rate(timeline['fps'])), 0, []
    for it, m in _rows(timeline):
        a, b = _span(it, m, fps)
        pth, off, _refused = broll._piece(m['asset'], a, b, height)
        if not pth:
            missing.append(it.get('plan') or it.get('name') or m['asset'])
            continue
        info = probe(str(pth))
        m.update(path=str(pth), offset=off, fps=info.get('avg_frame_rate'), duration=info['duration'],
                 width=info.get('width'), height=info.get('height'))
        m.pop('draft')
        it['src_in'], it['src_out'] = round(a - off, 3), round(b - off, 3)
        done += 1
    return done, missing


def sharpen(pdir, quiet=False):
    """`broll <project> --sharp`: every stand-in's sharp piece fetched, then all put in their places. -> how many are left."""
    from . import assets, clipedges, downloads
    pdir = Path(pdir)
    tf = pdir / 'timeline.json'
    timeline = load_json(tf)
    if not timeline:
        die(f'no timeline.json in {pdir.name}')
    rows = _rows(timeline)
    if not rows:
        if not quiet:
            print('-> every clip is its sharp one already')
        return 0
    height, fps = int(timeline.get('height') or 1080), float(rate(timeline['fps']))
    if not quiet:
        print(f'-> fetching {len(rows)} sharp clip{"s" if len(rows) != 1 else ""} (their small copies stand in meanwhile) ...',
              flush=True)
    jobs = []
    for it, m in rows:
        site, vid = assets.site_of(m['asset'])
        a, b = _span(it, m, fps)
        jobs.append(downloads.job(assets.piece, vid, a, b, height, site, group=m['asset']))
    downloads.prefetch(jobs, quiet=quiet, patient=True)
    said, done, missing = [], 0, []
    for _ in range(TRIES):                              # polish may have saved the timeline meanwhile: its newest one is
        was = tf.read_bytes()                           # the one the sharp clips go into (they are on disk by now)
        timeline = load_json(tf)
        done, missing = _swap(timeline, height)
        said = clipedges.tidy(pdir, timeline, [], True) if settings().get('clip_edges', True) is not False else []
        if tf.read_bytes() == was:
            save_json(tf, timeline)
            break
    else:
        die(f'the timeline changed again and again: python run.py broll {pdir.name} --sharp once more, when polish is done')
    if not quiet:
        print(f'-> {done} sharp clip{"s are" if done != 1 else " is"} in place now' +
              (f'; {len(missing)} could not be fetched ({", ".join(missing)}): --sharp again later, or another pick'
               if missing else ''))
        for ln in said:
            print(ln)
    return len(missing)
