"""2.1.0 (vision 011 phase 5), searches remembered: every search the B-roll made is kept in the library's database
(`queries`), linked to what it found (the source, the stretch picked, where it was used, and whether it is still in
his finished edit). The next video asks it two things before it searches:

  - the searches that WORKED for the same people and the same kind of need: they are step 1 of the search steps
    (never the only step: the specific search still runs after it);
  - the searches that FAILED for them (results, none naming the people): they are not run again, and the researcher
    is told "don't" (at most 4 lines a person, with the ones that worked).

    python run.py library --searches [--person NAME]     the searches that worked and failed, by person

Rules of the memory:
  - a search "worked" when a clip found by it was picked by the judge or used in an edit; "failed" when it found
    nothing that was kept, nothing naming the people, and nothing from it was ever picked or used (by any text that
    is the same search in other words);
  - the same person (the set of people who must be seen) and the same kind of need (exact, intro, mood) and the same
    site: a search that failed for one person is not skipped for another, nor for another kind of need;
  - a failure older than FAILED_DAYS is tried again (the sites change); the test video's searches are kept and shown
    but never used (as in phase 1) until he says so;
  - old logs (before 2.1.0) did not say which search found which clip: then the clip is linked to the first search of
    its site that kept anything (marked approximate in the report);
  - settings "search_memory": false = nothing is remembered or asked.

Never in the tests (they never open the owner's library); a locked or damaged database never stops a step.
"""
import datetime
import json
from pathlib import Path

from .common import film_of, load_json, settings

FAILED_DAYS = 365                  # a failed search older than this is tried again
WORKED_STEP = 2                    # the most "worked before" searches that run as step 1
LINES_A_PERSON = 4                 # the most lines about one person in a researcher's input
SITES = ('youtube', 'dailymotion', 'archive', 'giphy', 'tumblr', 'klipy', 'wikimedia', 'tmdb', 'x', 'web', 'pexels',
         'pixabay', 'hunt')
PREFIX_SITE = {'yt': 'youtube', 'dm': 'dailymotion', 'ia': 'archive', 'giphy': 'giphy', 'tumblr': 'tumblr',
               'klipy': 'klipy', 'tmdb': 'tmdb', 'wikimedia': 'wikimedia', 'wm': 'wikimedia'}
SITE_LABEL = {'youtube': 'YouTube', 'dailymotion': 'Dailymotion', 'archive': 'the Internet Archive', 'giphy': 'GIPHY',
              'tumblr': 'Tumblr', 'klipy': 'KLIPY', 'wikimedia': 'Wikimedia', 'tmdb': 'TMDB'}
SEARCHED_FOR_CLIPS = ('youtube', 'dailymotion', 'archive', 'giphy', 'tumblr', 'klipy')   # a picture search is no lesson
KIND_LABEL = {'exact': 'an exact scene', 'intro': 'an introduction', 'mood': 'a mood'}


def on():
    """settings "search_memory" (default on): false = nothing remembered, nothing asked."""
    if settings().get('search_memory', True) is False:
        return False
    import os                  # a test that did not point the library at a folder of its own never reaches the owner's
    return not (os.environ.get('EDITKARO_LIBRARY') == 'off' and _library().is_main())


def _norm(s):
    from .assets import _norm as n
    return n(s)


def key_of(names):
    """The people who must be seen, as one key: normalised, sorted, joined with |."""
    return '|'.join(sorted({_norm(n) for n in names or [] if _norm(n)}))


def site_of(source):
    """'youtube (fan edits, scene packs)' -> 'youtube'; 'the researcher's pool' -> None (not a search)."""
    s = str(source or '').split(' ')[0].strip().lower()
    return s if s in SITES else None


def _site_of_asset(aid):
    return PREFIX_SITE.get(str(aid).split(':')[0])


def _today():
    return datetime.date.today().isoformat()


def _library():
    from . import library
    return library


def _quiet_fail(e):
    """A step never fails for its memory; but a test that opened the owner's library must still fail."""
    if e.__class__.__name__ == 'NotInTests':
        raise e


# ---------------------------------------------------------------- reading a video's search log

def _need_of(f, item, film=None):
    """The place's need: the one the search kept in the find, else the plan's, else made from the plan's place the way
    `broll --check` makes it (an older video, before 2.1.0, had none)."""
    need = f.get('need') if isinstance(f.get('need'), dict) else None
    if need is None and isinstance(item.get('need'), dict):
        need = item['need']
    if need is None and item:
        try:
            from . import searchsteps as ss
            need = ss.derive_need(item, film or {}, fresh=False)
        except Exception:                               # noqa: BLE001
            need = None
    return need or {}


def rows_of(finds, plan=None):
    """The searches of a video's finds.json as rows: [{item, subjects, need, site, text, step, why, results,
    naming_all, naming_film, kept, downloaded, assets, linked_by}]. A repeat of the same search for the same place is
    one row (the last). Nothing is written."""
    items = {it.get('id'): it for it in (plan or {}).get('items') or [] if isinstance(it, dict)}
    out = {}
    for iid, f in (finds or {}).items():
        if not isinstance(f, dict) or f.get('refused'):     # EK-017: YouTube refused some of it: no verdict on its searches
            continue
        need = _need_of(f, items.get(iid) or {}, film_of(plan))
        musts = [str(m) for m in need.get('must') or []]
        subjects = key_of(musts) or _norm(f.get('subject') or '')
        kind = str(need.get('kind') or '')
        rows = []
        for t in f.get('tried') or []:
            site = site_of(t.get('source')) if isinstance(t, dict) else None
            if not site or not t.get('query') or not isinstance(t.get('results'), int):
                continue
            fan = 'fan' in str(t.get('source'))
            named = t.get('naming_all', t.get('naming_it'))
            rows.append({'item': iid, 'subjects': subjects, 'need': kind, 'site': site, 'text': str(t['query']).strip(),
                         'step': t.get('step'), 'why': (str(t.get('step_name') or ('fan words' if fan else '')) +
                                                        (f": {t['why']}" if t.get('why') else '')).strip(': ') or None,
                         'results': t['results'], 'naming_all': named, 'naming_film': t.get('naming_film'),
                         'kept': t.get('kept') or 0, 'downloaded': t.get('downloaded', t.get('kept') or 0),
                         'assets': [a for a in t.get('assets') or [] if isinstance(a, str)], 'linked_by': 'log'})
        # a clip found by a place's searches: when the log does not say which search, the first of its site that kept
        # anything (an older log); every candidate gets a link
        linked = {a for r in rows for a in r['assets']}
        for c in f.get('candidates') or []:
            aid = c.get('asset') if isinstance(c, dict) else None
            if not aid or aid in linked or str(aid).startswith(('yours:', 'page:', 'map:', 'tmdb', 'wikimedia')) or c.get('still'):
                continue
            site = _site_of_asset(aid)
            logged = [r for r in rows if r['site'] == site]
            if not logged:
                continue
            if any(r['assets'] and r['site'] == site for r in rows):
                continue                       # that site's searches say what they found: this one came from elsewhere
            row = next((r for r in logged if r['kept']), None) or next((r for r in logged if r['results']), logged[0])
            row['assets'].append(aid)
            row['linked_by'] = 'approx'
        for r in rows:
            out[(r['item'], r['site'], r['text'])] = r
    return list(out.values())


# ---------------------------------------------------------------- keeping them

def record(pdir, project=None, finds=None, plan=None):
    """This video's searches kept in the library (again and again is safe: one row for each place, site and text; the
    numbers of a repeated search are the newest, picked / used / in_final are never reset) -> how many rows."""
    pdir = Path(pdir)
    project = project or pdir.name
    finds = finds if finds is not None else load_json(pdir / 'broll' / 'finds.json', {}) or {}
    plan = plan if plan is not None else load_json(pdir / 'plan.json', {}) or {}
    rows = rows_of(finds, plan)
    if not rows:
        return 0
    from . import findings
    test = int(findings.is_test(pdir))
    lib = _library()
    with lib.connect(write=True) as con:
        for r in rows:
            con.execute(
                'INSERT INTO queries (project, item, subjects, need, site, text, step, why, results, naming_all, '
                'naming_film, kept, downloaded, test, date) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) '
                'ON CONFLICT(project, item, site, text) DO UPDATE SET subjects = excluded.subjects, need = excluded.need, '
                'step = excluded.step, why = excluded.why, results = excluded.results, '
                'naming_all = excluded.naming_all, naming_film = excluded.naming_film, kept = excluded.kept, '
                'downloaded = excluded.downloaded, test = excluded.test',
                (project, r['item'], r['subjects'], r['need'], r['site'], r['text'], r['step'], r['why'], r['results'],
                 r['naming_all'], r['naming_film'], r['kept'], r['downloaded'], test, _today()))
            qid = con.execute('SELECT id FROM queries WHERE project = ? AND item = ? AND site = ? AND text = ?',
                              (project, r['item'], r['site'], r['text'])).fetchone()[0]
            for aid in r['assets']:
                con.execute('INSERT OR IGNORE INTO query_sources (query, source, approx) VALUES (?, ?, ?)',
                            (qid, aid, int(r['linked_by'] == 'approx')))
    return len(rows)


def record_place(pdir, iid, f):
    """One place's searches, right after it was searched (a step never fails for its memory)."""
    if not on():
        return 0
    try:
        return record(pdir, finds={iid: f}, plan=load_json(Path(pdir) / 'plan.json', {}) or {})
    except Exception as e:                              # noqa: BLE001
        _quiet_fail(e)
        return 0


def _stretch(con, aid, a, b):
    """The moment of a source that holds the stretch [a, b] (the map's id), or None."""
    r = con.execute('SELECT id FROM moments WHERE source = ? AND latest = 1 AND start_s <= ? AND end_s >= ? '
                    'ORDER BY start_s LIMIT 1', (aid, a + 0.01, a + 0.01)).fetchone()
    return r[0] if r else None


def settle(pdir, picks=None, project=None):
    """After the judges and the placing: which search found the clip picked for each place, and which found the clip
    that was used (the library's `uses`) -> (picked, used) counts. Records the searches first."""
    from . import broll
    pdir = Path(pdir)
    project = project or pdir.name
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    plan = load_json(pdir / 'plan.json', {}) or {}
    record(pdir, project, finds, plan)
    picks = picks or broll.merge_picks(pdir)
    chosen = {}
    for it in plan.get('items') or []:
        f = finds.get(it.get('id'))
        if not f or it.get('dropped'):
            continue
        v = broll.verdict(it, f, picks)
        c = v.get('cand') if v.get('state') in ('pick', 'unsure') else None
        if c and not c.get('still') and not str(c.get('asset', '')).startswith(('yours:', 'page:', 'map:')):
            chosen[it['id']] = (c['asset'], float(v.get('in', c.get('in', 0.0)) or 0), float(v.get('out', c.get('out', 0.0)) or 0))
    lib = _library()
    n_pick = n_used = 0
    with lib.connect(write=True) as con:
        for iid, (aid, a, b) in chosen.items():
            for qid, in con.execute('SELECT q.id FROM queries q JOIN query_sources s ON s.query = q.id '
                                    'WHERE q.project = ? AND q.item = ? AND s.source = ?', (project, iid, aid)).fetchall():
                con.execute('UPDATE query_sources SET picked = 1, start_s = ?, end_s = ?, moment = ? WHERE query = ? AND source = ?',
                            (a, b, _stretch(con, aid, a, b), qid, aid))
                n_pick += 1
        for qid, aid in con.execute('SELECT s.query, s.source FROM query_sources s JOIN queries q ON q.id = s.query '
                                    'JOIN uses u ON u.source = s.source AND u.project = q.project AND u.item = q.item '
                                    'WHERE q.project = ?', (project,)).fetchall():
            con.execute('UPDATE query_sources SET used = 1 WHERE query = ? AND source = ?', (qid, aid))
            n_used += 1
        _totals(con, project)
    return n_pick, n_used


def _totals(con, project=None):
    """queries.picked / used / in_final from their linked sources (a count of clips)."""
    where, args = ('WHERE project = ?', (project,)) if project else ('', ())
    con.execute(f'UPDATE queries SET picked = (SELECT COUNT(*) FROM query_sources s WHERE s.query = queries.id '
                f'AND s.picked = 1), used = (SELECT COUNT(*) FROM query_sources s WHERE s.query = queries.id '
                f'AND s.used = 1), in_final = (SELECT CASE WHEN COUNT(*) = 0 THEN NULL ELSE '
                f'SUM(COALESCE(s.in_final, 0)) END FROM query_sources s WHERE s.query = queries.id AND s.used = 1 '
                f'AND s.in_final IS NOT NULL) {where}', args)


def settle_safe(pdir, picks=None):
    if not on():
        return None
    try:
        return settle(pdir, picks)
    except Exception as e:                              # noqa: BLE001
        _quiet_fail(e)
        return None


def mark_final(pdir, project=None):
    """After `learn`: a clip used in the edit that his finished edit in Resolve still has is `in_final` = 1; one he
    deleted or swapped for another is 0. Needs learn/changes.json (else nothing is said) -> how many clips kept."""
    from .common import CACHE
    pdir = Path(pdir)
    project = project or pdir.name
    doc = load_json(pdir / 'learn' / 'changes.json', None) or \
        load_json(CACHE / 'learn-parked' / project / 'changes.json', None)
    if not isinstance(doc, dict):
        return 0
    gone = set()
    for c in doc.get('clips') or []:
        if c.get('change') in ('deleted', 'swapped', 'filled', 'another moment'):
            label = str(c.get('label') or '').split(' ')[0]
            if label:
                gone.add(label)
    lib = _library()
    n = 0
    with lib.connect(write=True) as con:
        for qid, aid, item in con.execute('SELECT s.query, s.source, q.item FROM query_sources s JOIN queries q '
                                          'ON q.id = s.query WHERE q.project = ? AND s.used = 1', (project,)).fetchall():
            keep = 0 if item in gone else 1
            con.execute('UPDATE query_sources SET in_final = ? WHERE query = ? AND source = ?', (keep, qid, aid))
            n += keep
        _totals(con, project)
    return n


def mark_final_safe(pdir):
    if not on():
        return None
    try:
        return mark_final(pdir)
    except Exception:                                   # noqa: BLE001
        return None


# ---------------------------------------------------------------- asking it

def _recent(date):
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(str(date)[:10])).days <= FAILED_DAYS
    except ValueError:
        return True


def _good(con, project, subjects, need, site):
    """The rows of earlier videos (not the test video's, not this one) for the same people, need and site."""
    return con.execute('SELECT id, project, text, results, naming_all, kept, picked, used, in_final, date FROM queries '
                       'WHERE subjects = ? AND need = ? AND site = ? AND test = 0 AND project != ? ORDER BY date DESC, id DESC',
                       (subjects, need, site, project or '')).fetchall()


def worked_for(need, site='youtube', project=None, limit=WORKED_STEP):
    """The search texts that found a clip picked (or used) for these people and this kind of need on this site, best
    first (in his final edit, used, picked, then the newest) -> [text]."""
    if not on():
        return []
    subjects, kind = key_of(need.get('must')), str(need.get('kind') or '')
    if not subjects:
        return []
    try:
        with _library().connect() as con:
            rows = [r for r in _good(con, project, subjects, kind, site) if (r[6] or 0) > 0 or (r[7] or 0) > 0]
    except Exception as e:                              # noqa: BLE001
        _quiet_fail(e)
        return []
    rows.sort(key=lambda r: (-(r[8] or 0), -(r[7] or 0), -(r[6] or 0)))          # stable: the newest first inside a tie
    out = []
    for r in rows:
        if r[2] not in out:
            out.append(r[2])
    return out[:limit]


def failed_for(need, site='youtube', project=None):
    """The search texts that failed for these people and this kind of need on this site: the results had nothing that
    named them, nothing was kept, nothing of it was ever picked or used (by this text or another row of it), and
    it is not older than FAILED_DAYS -> [text]. These are not run again."""
    if not on():
        return []
    subjects, kind = key_of(need.get('must')), str(need.get('kind') or '')
    if not subjects:
        return []
    try:
        with _library().connect() as con:
            rows = _good(con, project, subjects, kind, site)
            worked = {r[2] for r in rows if (r[6] or 0) > 0 or (r[7] or 0) > 0}
    except Exception as e:                              # noqa: BLE001
        _quiet_fail(e)
        return []
    out = []
    for r in rows:
        text, results, named, kept, picked, used, date = r[2], r[3], r[4], r[5], r[6], r[7], r[9]
        if text in worked or kept or picked or used or not _recent(date):
            continue
        if results == 0 or not named:
            if text not in out:
                out.append(text)
    return out


def memory_for(need, site, project=None):
    """(worked, failed) for a place's search on one site, with the people and the need as they are now."""
    return worked_for(need, site, project), failed_for(need, site, project)


# ---------------------------------------------------------------- showing it

def _line_of(r, worked):
    label = SITE_LABEL.get(r['site'], r['site'])
    kind = KIND_LABEL.get(r['need'], '')
    with_ = [p for p in r['subjects'].split('|') if p]
    if worked:
        bits = [label, kind] + ([f"{r['used']} clip(s) used"] if r['used'] else [f"{r['picked']} clip(s) picked"])
        if r['in_final']:
            bits.append('still in his final edit')
        return f'  SEARCH THAT WORKED ({", ".join(b for b in bits if b)}): "{r["text"]}"'
    bits = [label, kind, f"{r['results']} results" + (', none naming them' if r['results'] else '')]
    return f'  DON\'T SEARCH AGAIN ({", ".join(b for b in bits if b)}): "{r["text"]}"'


def person_rows(names, project=None):
    """Searches of earlier videos about one person (any of `names`): ({worked rows}, {failed rows}), each a dict, best
    first, a text once. The test video's are left out."""
    want = {_norm(n) for n in names if _norm(n)}
    if not want:
        return [], []
    cols = ('id', 'project', 'subjects', 'need', 'site', 'text', 'results', 'naming_all', 'kept', 'picked', 'used',
            'in_final', 'date')
    with _library().connect() as con:
        rows = [dict(zip(cols, r)) for r in con.execute(
            f'SELECT {", ".join(cols)} FROM queries WHERE test = 0 AND project != ? AND site IN '
            f'({", ".join("?" * len(SEARCHED_FOR_CLIPS))}) ORDER BY date DESC, id DESC',
            (project or '',) + SEARCHED_FOR_CLIPS)]
    rows = [r for r in rows if want & set((r['subjects'] or '').split('|'))]
    worked = [r for r in rows if (r['picked'] or 0) > 0 or (r['used'] or 0) > 0]
    texts = {r['text'] for r in worked}
    failed = [r for r in rows if r['text'] not in texts and not (r['kept'] or r['picked'] or r['used'])
              and (r['results'] == 0 or not r['naming_all']) and _recent(r['date'])]
    worked.sort(key=lambda r: (-(r['in_final'] or 0), -(r['used'] or 0), -(r['picked'] or 0)))

    def once(rs):
        seen, out = set(), []
        for r in rs:
            if (r['text'], r['site']) not in seen:
                seen.add((r['text'], r['site']))
                out.append(r)
        return out
    return once(worked), once(failed)


def researcher_lines(names, project=None, limit=LINES_A_PERSON):
    """The lines about one person for a researcher's input: the searches that worked, then the ones not to run again, at
    most `limit` lines in all (two of each when there are both; one kind fills what the other leaves)."""
    if not on():
        return []
    try:
        worked, failed = person_rows(names, project)
    except Exception as e:                              # noqa: BLE001
        _quiet_fail(e)
        return []
    half = limit // 2
    nw = min(len(worked), max(half, limit - len(failed)))
    nf = min(len(failed), limit - nw)
    return [_line_of(r, True) for r in worked[:nw]] + [_line_of(r, False) for r in failed[:nf]]


def report(person=None):
    """`library --searches [--person NAME]`: how many searches are kept, and the ones that worked and failed by person."""
    from collections import defaultdict
    if not on():
        return 'settings "search_memory" is false: searches are not remembered'
    with _library().connect() as con:
        rows = con.execute('SELECT subjects, need, site, text, results, naming_all, kept, picked, used, in_final, test '
                           f'FROM queries WHERE site IN ({", ".join("?" * len(SEARCHED_FOR_CLIPS))}) '
                           'ORDER BY date DESC, id DESC', SEARCHED_FOR_CLIPS).fetchall()
        n_vid = con.execute('SELECT COUNT(DISTINCT project) FROM queries').fetchone()[0]
    if not rows:
        return 'no searches remembered yet (they are kept from the next B-roll search on)'
    out = [f'{len(rows)} searches remembered, from {n_vid} video(s); {sum(1 for r in rows if (r[7] or 0) or (r[8] or 0))} '
           f'found a clip that was picked or used, {sum(1 for r in rows if (r[8] or 0))} a clip that was used, '
           f'{sum(1 for r in rows if r[9])} one still in his final edit']
    by = defaultdict(lambda: {'worked': [], 'failed': []})
    for r in rows:
        who = r[0] or '(nobody named)'
        if person and _norm(person) not in who.split('|'):
            continue
        if (r[7] or 0) or (r[8] or 0):
            by[who]['worked'].append(r)
        elif not r[6] and (r[4] == 0 or not r[5]):
            by[who]['failed'].append(r)
    for who, d in sorted(by.items(), key=lambda kv: -len(kv[1]['worked']) - len(kv[1]['failed']))[:20]:
        out.append(f'{who.replace("|", " + ")}: {len(d["worked"])} worked, {len(d["failed"])} failed')
        for r in d['worked'][:3]:
            out.append(f'    worked ({SITE_LABEL.get(r[2], r[2])}, {KIND_LABEL.get(r[1], r[1] or "?")}): "{r[3]}" '
                       f'({r[8] or 0} used, {r[7] or 0} picked{", in the final" if r[9] else ""}'
                       f'{", test video: not used" if r[10] else ""})')
        for r in d['failed'][:3]:
            out.append(f'    failed ({SITE_LABEL.get(r[2], r[2])}): "{r[3]}" ({r[4]} results, {r[5] or 0} naming them'
                       f'{", test video: not used" if r[10] else ""})')
    return '\n'.join(out)
