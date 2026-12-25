"""EK-018: the library gives its best. A low-quality clip of the B-roll library (filmed in a cinema hall, small, soft, with
a watermark) never covers a place: a better copy of the same moment is searched first, official uploads first, and the low
one goes to the judge last, marked, only if nothing better was found (the owner, 23 Dec 2026: "your first priority should
be find the same b-roll with better quality ... And if not, then you could use that from b-roll library").

    python run.py library --low                                        the low-quality sources, with why
    python run.py library --low <source> --why "filmed in a cinema"    mark one by hand
    python run.py library --not-low <source>                           never call it low, whatever was measured
    python run.py library --who <source> "Hanuman (Dara Singh) in Ramayan (1987)"    who is in a link of yours (linknames.py)

What makes a source low (quality.grade): a picture under 480 lines, a soft one, a channel's mark on an upload that is not
official, a title that says it was filmed off a screen; and a mark: by hand, or by a judge who saw it ("low" in its
answer: no number tells a clip filmed in a cinema; the methods that measure it without a model are wrong about one time
in three). A mark by hand wins over the judge's and the numbers. Files are never deleted here: only the rank changes.
His own link, given for this video, is never moved down: he chose it for this video.
Settings "library_low_last": false = as before (a low moment covers a place like any other).

EK-024, the climb: every video has a step (STEPS): 0 filmed in a cinema or off a screen, 1 low quality, 2 clear but not
official, 3 official. A character whose best clip is under 3 is searched again in every video that names them (fresh.py),
one step up each time something is found, until the official one is there. A clearer clip is written down as the same
moment only when that is sure: its pictures are the same (sameshot.py), or the judge says so; else only for that place.
The old clip is never deleted, and comes back when the clearer one goes. Settings "library_climb": false = as EK-018.
"""
import datetime
import json
import re
from pathlib import Path

from .common import settings

TITLE_AT_MOST = 70
PLACED_MOST = 10            # low-quality clips named to the critic, the worst first


def on():
    """settings "library_low_last" (default on)."""
    return settings().get('library_low_last', True) is not False


def climb_on():
    """settings "library_climb" (default on)."""
    return on() and settings().get('library_climb', True) is not False


OFFICIAL = 3
STEPS = ('filmed in a cinema or off a screen', 'low quality', 'clear, not official', 'official')


def official(aid, rec):
    """EK-024: from a channel of our own list (data/official_channels.txt). YouTube's tick with the word "official" in the title
    (assets.is_official's last rule, kept in older records) is not enough to call a clip the clearest there is."""
    from . import assets
    rec = rec or {}
    if str(aid).startswith('yt:') and rec.get('channel'):
        return assets.is_official(rec['channel'], None, channel_id=rec.get('channel_id'))
    return bool(rec.get('official'))


def not_smaller(new, old):
    """(their best heights, None = not known yet) An official video is no clearer copy when it is surely small (under 720
    lines) and the old clip is bigger."""
    return not (new and new < 700 and new < (old or 0))


def step(aid, rec, raw=None):
    """EK-024: how far a source is on the way to the clearest official one: 0 to 3 (STEPS). raw: its kept mark."""
    from . import quality
    if grade(aid, rec, raw)[0] == 'low':
        return 0 if quality.off_a_screen(rec, _mark(raw)) else 1
    return OFFICIAL if official(aid, rec) else 2


def _today():
    return datetime.date.today().isoformat()


def _mark(raw):
    try:
        m = json.loads(raw) if raw else None
    except ValueError:
        return None
    return m if isinstance(m, dict) else None


# ---------------------------------------------------------------- the marks

def source_id(con, name):
    """The library's id for what he typed: an id (yt:abc, or abc), a link, or words of one title -> (id, None), or
    (None, a line saying why not). A link the library does not hold gives its id all the same."""
    from . import assets
    name = str(name or '').strip()
    if re.match(r'^https?://', name):
        kind, key = assets.link_kind(name)
        site = assets.SITE_NAMES.get(kind) or (kind if kind in ('x', 'giphy') else None)
        if site:
            return f'{site}:{key}', None
        row = con.execute('SELECT id FROM sources WHERE url = ?', (name,)).fetchone()
        return (row[0], None) if row else (None, f'-> no source with the link {name} in the library')
    ids = [r[0] for r in con.execute('SELECT id FROM sources WHERE id = ? OR platform_id = ?', (name, name))]
    if len(ids) == 1:
        return ids[0], None
    like = ids or [r[0] for r in con.execute('SELECT id FROM sources WHERE lower(title) LIKE ? LIMIT 6',
                                             (f'%{name.lower()}%',))]
    if len(like) == 1:
        return like[0], None
    return None, f'-> no source "{name}" in the library' + (f' (more than one fits: {", ".join(like)})' if like else '')


def set_mark(aid, low, why=None, by='you'):
    """The mark kept with the source -> True when it changed. A judge's mark never replaces one by hand."""
    from . import library
    with library.connect(write=True) as con:
        row = con.execute('SELECT low FROM sources WHERE id = ?', (aid,)).fetchone()
        if row is None:
            return False
        have = _mark(row[0])
        if have and have.get('by') == 'you' and by != 'you':
            return False
        new = {'low': bool(low), 'why': ' '.join(str(why or '').split())[:160], 'by': by}
        if have and {k: have.get(k) for k in new} == new:
            return False
        con.execute('UPDATE sources SET low = ? WHERE id = ?',
                    (json.dumps({**new, 'date': _today()}, ensure_ascii=False), aid))
    return True


def mark(name, why=None, low=True):
    """`library --low <source> --why ...` / `--not-low <source>`: one line on what was done -> the source's id, or None. A
    link the library does not hold yet is written down with its mark, so it is known as low the day it comes in."""
    from . import assets, library
    with library.connect() as con:
        aid, problem = source_id(con, name)
        known = bool(aid) and con.execute('SELECT 1 FROM sources WHERE id = ?', (aid,)).fetchone() is not None
    if not aid or (not known and not re.match(r'^https?://', str(name).strip())):
        print(problem or f'-> no source "{name}" in the library')
        return None
    if not known:
        library.remember(aid, {'source': assets.SITES[aid[:2]][0] if assets.site_of(aid)[0] else aid.partition(':')[0],
                               'url': str(name).strip(), 'official': False})
    set_mark(aid, low, why)
    if low:
        print(f"-> {aid}: low quality{f' ({why})' if why else ''}: a better copy is searched first, and it comes last"
              + ('' if known else ' (not in the library yet: the mark waits for it)'))
    else:
        print(f'-> {aid}: never called low quality now, whatever was measured')
    return aid


def grade(aid, rec, raw):
    """quality.grade() of a library source, with its kept mark (the column `low`). GIFs and pictures are small by nature and
    never cover a place: only a mark makes one of them low."""
    from . import quality
    from .libraryfirst import NO_MOMENTS
    m = _mark(raw)
    if aid.startswith(NO_MOMENTS) and not (m and m.get('low')):
        return 'ok', ''
    return quality.grade(rec, m)


def grades(con=None):
    """{id: why} of every low-quality source of the library."""
    from . import library
    if con is None:
        with library.connect() as c:
            return grades(c)
    out = {}
    for aid, low, data in con.execute('SELECT id, low, data FROM sources'):
        g, why = grade(aid, json.loads(data or '{}'), low)
        if g == 'low':
            out[aid] = why
    return out


def measure(aid):
    """A source nobody measured yet is measured now, when its small copy is on this computer (about a second, once) ->
    why it is low, or ''."""
    from . import assets, gemini, library, quality
    rec = assets.asset(aid)
    if 'quality' not in rec:
        video = gemini.video_file(aid)
        if video and Path(video).exists():
            quality.of(aid, video)
            rec = assets.asset(aid)
    with library.connect() as con:
        row = con.execute('SELECT low FROM sources WHERE id = ?', (aid,)).fetchone()
    g, why = grade(aid, rec, row[0] if row else None)
    return why if g == 'low' else ''


# ---------------------------------------------------------------- the better copies

def replaced(con, project=None):
    """{(low source, the start of its moment): [{'better', 'scene', 'project', 'item', 'how'}]}. The ones he said are not the
    same (`library --not-same`) are left out."""
    out = {}
    for low, a, better, scene, proj, item, how in con.execute(
            "SELECT low, start_s, better, scene, project, item, how FROM better_copies WHERE COALESCE(how, '') != 'you' "
            'ORDER BY date, rowid'):
        out.setdefault((low, round(a, 2)), []).append({'better': better, 'scene': bool(scene), 'project': proj, 'item': item,
                                                       'how': how or ''})
    return out


def same_scene(con, m, v, pick, item):
    """EK-024: is the judge's choice surely the low clip's own moment, in a better copy? Its pictures are the same, or the place
    asks for that exact scene and the judge says so ("same_scene": true) -> the word for `how`, or '' (not sure)."""
    from . import sameshot
    recs = {aid: json.loads(d or '{}') for aid, d in con.execute('SELECT id, data FROM sources WHERE id IN (?, ?)',
                                                                 (m['asset'], v['cand']['asset']))}
    got = sameshot.compare(sameshot._load(m['asset'], recs.get(m['asset'])),
                           sameshot._load(v['cand']['asset'], recs.get(v['cand']['asset'])), m['a'], m['b'])
    if got and got['at'] < float(v.get('out') or 0) and got['at'] + m['b'] - m['a'] > float(v.get('in') or 0):
        return sameshot.HOW
    return 'judge' if item.get('clip_kind') == 'scene' and (pick or {}).get('same_scene') is True else ''


def better_found(pdir, picks=None):
    """After the judges: a place whose low-quality library moment waited (finds "library_low") and that got a clip that is
    not low: the two are linked -> [a line for each]. The low moment is not offered there again; when it is surely the same
    scene (EK-024: same_scene()), not in any later video either. From a clip filmed in a cinema a low one is a step up too."""
    from . import broll, library
    from .common import load_json
    pdir = Path(pdir)
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    waiting = {i: f['library_low'] for i, f in finds.items() if (f or {}).get('library_low')}
    if not waiting:
        return []
    picks = picks or broll.merge_picks(pdir)
    items = {it['id']: it for it in (load_json(pdir / 'plan.json', {}) or {}).get('items') or []}
    lines = []
    with library.connect(write=True) as con:
        steps = {aid: step(aid, json.loads(data or '{}'), raw) for aid, raw, data in con.execute('SELECT id, low, data FROM sources')}
        titles = dict(con.execute('SELECT id, title FROM sources'))
        for iid, m in waiting.items():
            if iid not in items:
                continue
            v = broll.verdict(items[iid], finds[iid], picks)
            c = v.get('cand') or {}
            con.execute("DELETE FROM better_copies WHERE project = ? AND item = ? AND COALESCE(how, '') != 'you'",
                        (pdir.name, iid))                                                             # (chosen again)
            up = steps.get(c.get('asset'), 2) > steps.get(m['asset'], 1) if climb_on() else steps.get(c.get('asset'), 2) > 1
            if v['state'] != 'pick' or c.get('still') or c.get('gif') or c.get('yours') or not c.get('asset') \
                    or c['asset'] == m['asset'] or not up:
                continue
            pick = next((p for p in picks['picks'] if p.get('item') == iid), None)
            how = same_scene(con, m, v, pick, items[iid]) if climb_on() else 'judge' if items[iid].get('clip_kind') == 'scene' else ''
            con.execute('INSERT OR IGNORE INTO better_copies (low, start_s, better, better_in, better_out, scene, project, item, '
                        'date, how) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                        (m['asset'], round(float(m['a']), 2), c['asset'], v.get('in'), v.get('out'), int(bool(how)), pdir.name,
                         iid, _today(), how))
            lines.append(f"{iid}: a better copy, \"{str(titles.get(c['asset']) or c['asset'])[:TITLE_AT_MOST]}\", instead of "
                         f"the library's \"{str(titles.get(m['asset']) or m['asset'])[:TITLE_AT_MOST]}\" ({m.get('why')})")
    return lines


def _badness(why):
    """The worst first: said by someone or by its title, then small, then soft, then a watermark."""
    m = re.match(r'only (\d+)p', why)
    return (1, int(m[1])) if m else (2, 0) if why.startswith('a soft') else (3, 0) if why.startswith('a watermark') else (0, 0)


def placed(timeline, most=PLACED_MOST):
    """For the critic: the edit's clips from low-quality sources, the worst first, each source once, at most `most` ->
    [(V2 item, why, his own link?)]. Pictures and his own files are not in it. [] when the library can't be read."""
    from . import assets
    try:
        low = grades()
    except Exception:                                  # (no library, or a test: the critic goes on without this fact)
        return []
    out, seen = [], set()
    for it in sorted(timeline['tracks'].get('V2') or [], key=lambda x: x['rec_f']):
        m = timeline['media'][it['media']]
        aid = m.get('asset')
        if it.get('still') or m.get('kind') == 'still' or aid not in low or aid in seen:
            continue
        seen.add(aid)
        out.append((it, low[aid], bool(assets.asset(aid).get('given'))))
    return sorted(out, key=lambda x: _badness(x[1]))[:most]


# ---------------------------------------------------------------- the list

def ladder(con):
    """EK-024: the characters and people of his videos whose best clip is not official yet -> [{'name', 'branch', 'step', 'best',
    'clips', 'searched': [(date, project, found)]}], the worst first. The steps: STEPS."""
    from . import librarytree, linknames
    tree = librarytree.Tree(con)
    recs = {aid: (json.loads(data or '{}'), raw) for aid, data, raw in con.execute('SELECT id, data, low FROM sources')}
    steps = {aid: step(aid, rec, raw) for aid, (rec, raw) in recs.items()}
    links, climbs, out = {}, {}, []
    for aid, sid in con.execute("SELECT source, subject FROM source_subjects WHERE by = 'link'"):
        if linknames.said((recs.get(aid) or ({},))[0]):
            links.setdefault(sid, []).append(aid)
    for who, date, project, found in con.execute('SELECT who, date, project, found FROM climbs ORDER BY date DESC, rowid DESC'):
        climbs.setdefault(who, []).append((date, project, len(json.loads(found or '[]'))))
    for sid, who, name, branch, ms in librarytree.branches_of_people(con, tree):
        theirs = {m[0] for m in ms} | (set(links.get(who, ())) if sid == who else set())
        if not theirs:
            continue
        best = max(sorted(theirs), key=lambda a: steps.get(a, 2))
        if steps.get(best, 2) < OFFICIAL:
            out.append({'name': name, 'branch': branch, 'step': steps.get(best, 2), 'best': best, 'clips': len(ms) or len(theirs),
                        'searched': climbs.get(who, [])})
    return sorted(out, key=lambda x: (x['step'], -x['clips'], x['name']))


LADDER_SHOWN = 25           # characters `library --low` lists that are clear but not official (the low ones: all)


def ladder_lines(con):
    rows = ladder(con)
    n = {k: sum(r['step'] == k for r in rows) for k in range(OFFICIAL)}
    out = [f'-> on the way to an official clip: {len(rows)} character(s) and people ({n[0]} only {STEPS[0]}, {n[1]} only {STEPS[1]}, '
           f'{n[2]} {STEPS[2]}); each is searched again in every video that names them'
           + ('' if climb_on() else ' (off: settings "library_climb")')]
    for r in [r for r in rows if r['step'] < 2] + [r for r in rows if r['step'] == 2][:LADDER_SHOWN]:
        last = r['searched'][0] if r['searched'] else None
        out.append(f"  step {r['step']} of {OFFICIAL}  {r['name']}" + (f" ({r['branch']})" if r['branch'] else '')
                   + f": {STEPS[r['step']]}, best {r['best']}"
                   + (f"; last searched {last[0]} in {last[1]}: {last[2] or 'nothing'} found" if last else ''))
    if n[2] > LADDER_SHOWN:
        out.append(f'  ... and {n[2] - LADDER_SHOWN} more with a clear clip that is not official')
    return out


def listing():
    """`library --low`: the low-quality sources, marked ones first, with why, and which better copies were found. EK-024: with
    the step of each, and how far each character got."""
    from . import library, linknames
    with library.connect() as con:
        rows = con.execute('SELECT id, title, low, data, (SELECT COUNT(*) FROM moments m WHERE m.source = s.id AND '
                           'm.latest = 1) FROM sources s ORDER BY rowid').fetchall()
        better, way = replaced(con), ladder_lines(con)
        titles = {r[0]: r[1] for r in rows}
    said, found, cleared, unmeasured = [], [], [], 0
    for aid, title, raw, data, n in sorted(rows, key=lambda r: -r[4]):      # the ones with moments first
        rec, m = json.loads(data or '{}'), _mark(raw)
        if m and m.get('low') is False:
            cleared.append(aid)
        if aid.startswith(('yt:', 'dm:', 'ia:', 'x:')) and rec.get('folder') and 'quality' not in rec:
            unmeasured += 1
        g, why = grade(aid, rec, raw)
        if g != 'low':
            continue
        by = f" (marked by {m['by']}, {m.get('date') or '?'})" if m else ' (measured)'
        names = linknames.said(rec)
        name = str(title or (f'your link: {names}' if names else rec.get('url')) or '').strip()[:TITLE_AT_MOST]
        lines = [f'  {aid}  "{name}"  {why}{by}' + (f', {n} moment(s)' if n else '')
                 + (f', step {step(aid, rec, raw)}' if climb_on() else '')]
        copies = {}                                     # one line a copy, however many of its moments it shows
        for (low, _a), found_ in better.items():
            for b in found_ if low == aid else ():
                k = (b['better'], '(the same pictures' if b['item'] == '*' else f"({b['item']} of {b['project']}")
                copies[k] = copies.get(k, 0) + 1
        lines += [f"      a better copy was found: {to} \"{str(titles.get(to) or '')[:50]}\" {how}"
                  + (f', {times} moments)' if times > 1 else ')') for (to, how), times in copies.items()]
        (said if m else found).append('\n'.join(lines))
    out = [f"-> {len(said) + len(found)} low-quality source(s) in the B-roll library: a better copy is searched first, they "
           'come last' + ('' if on() else ' (settings "library_low_last" is false: they count like any other now)')]
    out += said + found
    if cleared:
        out.append(f"  never called low (--not-low): {', '.join(cleared)}")
    if unmeasured:
        out.append(f'  not measured yet: {unmeasured} video(s) (each is measured the first time it would cover a place)')
    out.append('  mark one: python run.py library --low <source> --why "filmed in a cinema"; take it back: --not-low <source>')
    out += way
    return '\n'.join(out)
