"""2.1.0 (vision 010, phase 4): each video's story. For every clip or picture a video used from the B-roll library the
library keeps where it went (in the edit and in the source), under which line, in which layout, why the judge chose it,
and what happened to it afterwards: you approved it at the storyboard, you replaced or removed it (your words), the
critic flagged it, it stayed in your final edit.

    python run.py library --history <video>     the story of one video, use by use
    python run.py library --history <person>    every clip of that person, video by video

It is the `uses` table of the library's database (`~/.cache/editkaro/library.db`) with more columns, and the events are
rows of the `findings` table (vision 011), each linked to its use (`findings.use`, `findings.event`): one table for
both. Nothing here asks you or a helper for anything.

Patterns are hints, never rules: when the same change was made 3 or more times in other videos of the same kind
("you replaced 3 grim Ravan clips"), the planner and the judge are told "you did this before" and decide for
themselves. One "no" is never a hint. The test video's story is kept and shown (marked), and never makes a hint until
you say so. Settings: "history_hints": false = no hints.

Never in the tests (they never open the owner's library); a locked or damaged database never stops a step.
"""
import datetime
import json
import os
import re
from pathlib import Path

from .common import genre_of, load_json, settings

STATUSES = ('placed', 'approved', 'replaced', 'removed', 'in_final')
EVENTS = ('approved', 'replaced', 'removed', 'asked', 'flagged', 'in_final')
HINT_AT_LEAST = 3                  # the same change this many times before a hint is shown
HINTS_SHOWN = 3
ITEM = re.compile(r'\b([A-Z]{1,2}\d+)\b')
# what he said, for a use: a kind says it; else these words (a few plain ones)
REPLACING = ('clip_swapped', 'wrong_subject', 'source_wanted', 'clip_wrong_moment')
NOT_ABOUT_A_CLIP = ('zoom_changed', 'zoom_removed', 'sound_changed', 'text_changed', 'opening_changed', 'pacing_slow',
                    'sound_too_much', 'caption_wrong')
REMOVE_WORDS = re.compile(r'\b(remove|delete|drop|take (it )?out|hata|nikal|no (b-?roll|clip|picture|photo)|without (the )?'
                          r'(clip|picture|b-?roll))\b', re.I)
REPLACE_WORDS = re.compile(r'\b(replace|swap|instead|another|different|badal|change (the )?(clip|picture|photo))\b', re.I)


def _library():
    from . import library
    return library


def on():
    """The library is the owner's, or a folder of its own (a test); a test that did not point it away never reaches
    his. settings "history_hints" only switches the hints (the story is always kept)."""
    return not (os.environ.get('EDITKARO_LIBRARY') == 'off' and _library().is_main())


def _today():
    return datetime.date.today().isoformat()


def _clip(s, n=160):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s if len(s) <= n else s[:n - 1] + '…'


def _items(text):
    return ITEM.findall(str(text or ''))


# ---------------------------------------------------------------- keeping where a clip went

def _why(item_id, picks):
    """The judge's reason for the place (picks.json), else the quick check's, else his own file."""
    picks = picks or {}
    p = next((x for x in picks.get('picks') or [] if x.get('item') == item_id), None)
    if p and p.get('why'):
        return _clip(p['why'], 300)
    q = picks.get('quick_check') or {}
    if item_id in (q.get('ok') or []):
        return 'the quick check confirmed the first match'
    return ''


def _stretch(con, aid, a):
    """(the moment's id, its mood) of the map's stretch holding the second `a` of the source."""
    if a is None:
        return None, None
    r = con.execute('SELECT id, mood FROM moments WHERE source = ? AND latest = 1 AND start_s <= ? AND end_s >= ? '
                    'ORDER BY start_s LIMIT 1', (aid, a + 0.01, a + 0.01)).fetchone()
    return (r[0], r[1]) if r else (None, None)


def _subjects(it):
    need = it.get('need') or {}
    names = [str(n) for n in need.get('must') or [] if n]
    if not names:
        who = (it.get('subject') or {}).get('who') or ''
        names = [who] if who else []
    return ' | '.join(names)


def rows_of(pdir, timeline=None, plan=None, picks=None, fps=None):
    """This video's placed clips as use rows: from the timeline's V2 (where, layout), the plan (line, subject) and the
    picks (why). A picture (still) has no source seconds."""
    pdir = Path(pdir)
    timeline = timeline if timeline is not None else load_json(pdir / 'timeline.json', {}) or {}
    plan = plan if plan is not None else load_json(pdir / 'plan.json', {}) or {}
    picks = picks if picks is not None else load_json(pdir / 'picks.json', {}) or {}
    items = {i.get('id'): i for i in plan.get('items') or []}
    fps = float(fps or 0) or _fps(timeline.get('fps'))
    out = []
    for v in (timeline.get('tracks') or {}).get('V2') or []:
        iid, media = v.get('plan'), (timeline.get('media') or {}).get(v.get('media')) or {}
        aid = media.get('asset')
        if not iid or not aid or str(aid).startswith(('yours:', 'page:', 'map:')):
            continue
        it = items.get(iid) or {}
        a = float(v.get('rec_in') or 0.0)
        b = a + (float(v.get('len_f') or 0) / fps if fps else float(v.get('src_out', 0)) - float(v.get('src_in', 0)))
        s0 = None if v.get('still') else round(float(v.get('src_in') or 0) + float(media.get('offset') or 0), 3)
        s1 = None if v.get('still') else round(float(v.get('src_out') or 0) + float(media.get('offset') or 0), 3)
        anchor = it.get('anchor') or {}
        out.append({'item': iid, 'source': aid, 'edit_from': round(a, 3), 'edit_to': round(b, 3), 'source_in': s0,
                    'source_out': s1, 'line': anchor.get('line'), 'line_text': _clip(anchor.get('say')),
                    'layout': v.get('layout') or it.get('layout') or 'full', 'why': _why(iid, picks),
                    'subjects': _subjects(it)})
    return out


def _fps(v):
    try:
        if isinstance(v, str) and '/' in v:
            a, b = v.split('/')
            return float(a) / float(b)
        return float(v or 0)
    except (ValueError, ZeroDivisionError, TypeError):
        return 0.0


COLS = ('edit_from', 'edit_to', 'source_in', 'source_out', 'line', 'line_text', 'layout', 'why', 'subjects', 'moment',
        'mood', 'genre', 'test')


def record(pdir, timeline=None, plan=None, picks=None, fps=None, project=None):
    """After `broll --place`: every placed clip's row in `uses` gets its story (status 'placed'). The newest row of the
    same place and source is the one filled in; a place that went to another source (or nowhere) this time marks the
    old use 'replaced' (with the source that took its place) or 'removed'. Again and again is safe -> rows kept."""
    pdir = Path(pdir)
    project = project or pdir.name
    rows = rows_of(pdir, timeline, plan, picks, fps)
    from . import findings
    test, genre = int(findings.is_test(pdir)), genre_of(pdir)
    now = _today()
    lib = _library()
    with lib.connect(write=True) as con:
        taken = {r['item']: r['source'] for r in rows}
        for r in rows:
            row = con.execute('SELECT id FROM uses WHERE source = ? AND project = ? AND item = ? ORDER BY id DESC LIMIT 1',
                              (r['source'], project, r['item'])).fetchone()
            if row is None and not con.execute('SELECT 1 FROM sources WHERE id = ?', (r['source'],)).fetchone():
                continue                                      # (a source the library does not know: no use to keep)
            if row is None:                                   # (the index had no use yet: a library kept by itself)
                data = json.dumps({'project': project, 'item': r['item'], 'date': now}, sort_keys=True, ensure_ascii=False)
                con.execute('INSERT OR IGNORE INTO uses (source, project, item, date, data) VALUES (?,?,?,?,?)',
                            (r['source'], project, r['item'], now, data))
                row = con.execute('SELECT id FROM uses WHERE source = ? AND project = ? AND item = ? ORDER BY id DESC '
                                  'LIMIT 1', (r['source'], project, r['item'])).fetchone()
            moment, mood = _stretch(con, r['source'], r['source_in'])
            vals = {**r, 'moment': moment, 'mood': mood, 'genre': genre, 'test': test}
            con.execute(f'UPDATE uses SET {", ".join(c + " = ?" for c in COLS)}, status = ?, replaced_by = NULL, '
                        f'note = NULL, updated = ? WHERE id = ?',
                        tuple(vals.get(c) for c in COLS) + ('placed', now, row[0]))
        latest = con.execute('SELECT MAX(id), item, source FROM uses WHERE project = ? GROUP BY item, source',
                             (project,)).fetchall()
        for uid, item, source in latest:                      # older placings of this video that are not in it now
            if taken.get(item) == source:
                continue
            con.execute('UPDATE uses SET status = ?, replaced_by = ?, note = ?, updated = ? WHERE id = ? AND '
                        '(status IS NULL OR status IN (\'placed\', \'approved\'))',
                        ('replaced' if item in taken else 'removed', taken.get(item),
                         'put in its place when the clips were placed again' if item in taken
                         else 'not placed when the clips were placed again', now, uid))
        settle(con, pdir)
    return len(rows)


def record_safe(pdir, timeline=None, plan=None, picks=None, fps=None):
    """At the end of --place: never lets a damaged file or a locked database stop the step."""
    if not on():
        return None
    try:
        return record(pdir, timeline, plan, picks, fps)
    except Exception as e:                                    # noqa: BLE001 (a step never fails for its memory)
        if e.__class__.__name__ == 'NotInTests':
            raise
        return None


# ---------------------------------------------------------------- what happened to a use

def _latest(con, project):
    """{(item, source): the newest use row of that place and source in this video} (a place used again on another day
    is another row; only the newest is filled in)."""
    con.row_factory = __import__('sqlite3').Row
    out = {}
    for r in con.execute('SELECT * FROM uses WHERE project = ? ORDER BY id', (project,)):
        out[(r['item'], r['source'])] = dict(r)
    con.row_factory = None
    return out


def _placed_over(u):
    """The clip placing again put aside (another source took its place, or none): its status is not his doing."""
    return u.get('status') in ('replaced', 'removed') and bool(u.get('note'))


def _event_of(f):
    """What a finding says happened to its clip: replaced, removed, asked (a change to it), flagged (the critic),
    or None (a search note and the like)."""
    kind, by, stage = f.get('kind'), f.get('found_by'), f.get('stage')
    if kind == 'good':
        return None
    if by == 'final edit':
        return 'removed' if kind == 'clip_removed' else 'replaced' if kind in ('clip_swapped', 'clip_wrong_moment') \
            else 'asked' if kind in ('clip_too_short', 'clip_too_long', 'clip_moved', 'layout_wanted') else None
    if by in ('critic', 'check') and stage == 'critic':
        return 'flagged'
    if by == 'you':
        words = str(f.get('fix') or f.get('what') or '')
        if kind == 'clip_removed':
            return 'removed'
        if kind in REPLACING:
            return 'replaced'
        if kind in NOT_ABOUT_A_CLIP:
            return 'asked'
        if REMOVE_WORDS.search(words):
            return 'removed'
        if REPLACE_WORDS.search(words):
            return 'replaced'
        return 'asked'
    return None


def _storyboard_answered(pdir):
    """(the items he answered with words, whether he submitted the last storyboard)."""
    d = load_json(Path(pdir) / 'storyboard' / 'replies.json', None)
    if not isinstance(d, dict) or not d.get('submitted'):
        return set(), False
    asked = set()
    for r in d.get('replies') or []:
        if isinstance(r, dict) and str(r.get('reply') or '').strip():
            asked.update(map(str, r.get('ids') or []))
    return asked, True


def _final_edit_known(pdir):
    from .common import CACHE
    pdir = Path(pdir)
    return isinstance(load_json(pdir / 'learn' / 'changes.json', None)
                      or load_json(CACHE / 'learn-parked' / pdir.name / 'changes.json', None), dict)


def settle(con, pdir, project=None):
    """The events of a video's uses, from the findings already kept (the critic's, his answers, his final edit) and from
    the storyboard and the final edit: each finding about a clip is linked to its use; the approved and kept-in-final
    events are findings of their own; then every use's status. Within a write transaction of `collect()` or `record()`."""
    from . import findings
    pdir = Path(pdir)
    project = project or pdir.name
    uses = _latest(con, project)
    if not uses:
        return 0
    by_item = {}
    for (item, _), u in sorted(uses.items(), key=lambda x: x[1]['id']):
        if item not in by_item or _placed_over(by_item[item]) or not _placed_over(u):
            by_item[item] = u                                 # the clip that is in the edit for this place (the newest)
    # 1. his words, the critic's flags, the final edit's changes: linked to the clip they are about
    con.row_factory = __import__('sqlite3').Row
    rows = [dict(r) for r in con.execute('SELECT id, kind, found_by, stage, item, fix, what FROM findings WHERE project = ? '
                                         'AND item IS NOT NULL AND item != \'\' AND COALESCE(event, \'\') NOT IN (\'approved\', \'in_final\')', (project,))]
    con.row_factory = None
    for f in rows:
        hit = [by_item[i] for i in _items(f['item']) if i in by_item]
        if not hit:
            continue
        con.execute('UPDATE findings SET use = ?, event = ? WHERE id = ?', (hit[0]['id'], _event_of(f), f['id']))
    # 2. approved at the storyboard: he saw the whole edit and did not answer about this clip
    asked, submitted = _storyboard_answered(pdir)
    final = _final_edit_known(pdir)
    test, genre = int(findings.is_test(pdir)), genre_of(pdir)
    now = datetime.datetime.now().isoformat(timespec='seconds')
    bad = {r[0] for r in con.execute('SELECT use FROM findings WHERE project = ? AND event IN (\'replaced\', \'removed\') '
                                     'AND use IS NOT NULL', (project,))}
    for item, u in by_item.items():
        if submitted and item not in asked and not _placed_over(u):
            _event(con, project, u, 'approved', 'storyboard', 'you', 'approved at the storyboard', test, genre, now)
        if final and u['id'] not in bad and not _placed_over(u):
            _event(con, project, u, 'in_final', 'final edit', 'final edit', 'still in his edit in Resolve', test, genre, now)
    # 3. every use's status (a clip placing again put aside keeps what placing said)
    for u in by_item.values():
        if _placed_over(u):
            continue
        ev = {r[0]: set() for r in con.execute('SELECT event FROM findings WHERE use = ? AND event IS NOT NULL', (u['id'],))}
        for event, stage in con.execute('SELECT event, stage FROM findings WHERE use = ? AND event IS NOT NULL', (u['id'],)):
            ev[event].add(stage)
        late = ('final edit', 'after resolve')
        if 'removed' in ev and ev['removed'] & set(late):
            status = 'removed'
        elif 'replaced' in ev and ev['replaced'] & set(late):
            status = 'replaced'
        elif 'in_final' in ev:
            status = 'in_final'
        elif 'removed' in ev:
            status = 'removed'
        elif 'replaced' in ev:
            status = 'replaced'
        elif 'approved' in ev:
            status = 'approved'
        else:
            status = u['status'] if u['status'] in STATUSES else 'placed'
        if status != u['status']:
            con.execute('UPDATE uses SET status = ?, updated = ? WHERE id = ?', (status, _today(), u['id']))
    return len(by_item)


def _event(con, project, u, event, stage, by, what, test, genre, now):
    """An event with no finding of its own yet (approved, kept in the final edit): one row for each use and event."""
    key = findings_key(project, u['item'], u['source'], event)
    con.execute('INSERT INTO findings (key, project, test, found_by, stage, kind, genre, subjects, item, line, '
                'source, what, status, made, use, event) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET '
                'use = excluded.use, event = excluded.event',
                (key, project, test, by, stage, 'good', genre, u.get('subjects'), u['item'], u.get('line'), u['source'],
                 what, 'fixed', now, u['id'], event))


def findings_key(project, item, source, event):
    from . import findings
    return findings._key(project, 'story', item, source, event)


def settle_safe(pdir):
    """After the critic, after `learn` / `learn --asked`: reads the findings in first (findings.collect settles too)."""
    from . import findings
    return findings.collect_safe(pdir)


# ---------------------------------------------------------------- showing the story

def _t(sec):
    if sec is None:
        return '?'
    sec = float(sec)
    return f'{int(sec // 60)}:{sec % 60:04.1f}'


def _line(u):
    bits = []
    if u.get('line'):
        bits.append(f'{u["line"]}' + (f' "{_clip(u.get("line_text"), 60)}"' if u.get('line_text') else ''))
    if u.get('edit_from') is not None:
        bits.append(f'at {_t(u["edit_from"])}-{_t(u["edit_to"])}')
    if u.get('source_in') is not None:
        bits.append(f'{u["source"]} {u["source_in"]:.1f}-{u["source_out"]:.1f} s')
    else:
        bits.append(str(u['source']))
    if u.get('layout'):
        bits.append(u['layout'])
    return ' | '.join(bits)


def _events(con, uid):
    rows = con.execute('SELECT event, found_by, kind, what, fix FROM findings WHERE use = ? AND event IS NOT NULL '
                       'ORDER BY made, id', (uid,)).fetchall()
    out = []
    for ev, by, kind, what, fix in rows:
        out.append({'approved': 'approved at the storyboard', 'in_final': 'kept in his final edit',
                    'flagged': f'the critic flagged it ({kind}: {_clip(what, 90)})',
                    'replaced': f'he replaced it: "{_clip(fix or what, 90)}"',
                    'removed': f'he removed it: "{_clip(fix or what, 90)}"',
                    'asked': f'he asked for a change: "{_clip(fix or what, 90)}"'}.get(ev, ev))
    return out


def _show(con, rows, head):
    lines = []
    for u in rows:
        status = u.get('status') or 'placed before the story was kept'
        why = f'  why: {_clip(u.get("why"), 150)}' if u.get('why') else ''
        mood = f' ({u["mood"]})' if u.get('mood') else ''
        lines.append(f'   {u["item"]:5} {status:10} {_line(u)}{mood}')
        if why:
            lines.append('        ' + why.strip())
        if u.get('replaced_by'):
            lines.append(f'        replaced by {u["replaced_by"]}')
        for e in _events(con, u['id']):
            lines.append(f'        - {e}')
    return head + lines


def history(name, limit=60):
    """`library --history <name>`: a video's uses one by one (where, which line, layout, why, what happened), or a
    person's: every clip of them, by video."""
    with _library().connect() as con:
        con.row_factory = __import__('sqlite3').Row
        text = name.lower()
        rows = [dict(r) for r in con.execute('SELECT * FROM uses WHERE LOWER(project) = ? ORDER BY edit_from, id', (text,))]
        con.row_factory = None
        if rows:
            test = any(r['test'] for r in rows)
            n = {k: sum(1 for r in rows if r['status'] == k) for k in STATUSES}
            head = [f'-> {name}: {len(rows)} use(s)' + (' (the test video: kept and shown, left out of every hint)' if test else '')
                    + '   ' + ', '.join(f'{v} {k}' for k, v in n.items() if v)]
            return '\n'.join(_show(con, rows[:limit], head) + ([f'   ... {len(rows) - limit} more'] if len(rows) > limit else []))
        con.row_factory = __import__('sqlite3').Row
        like = f'%{text}%'
        rows = [dict(r) for r in con.execute(
            'SELECT u.*, s.data AS sdata FROM uses u LEFT JOIN sources s ON s.id = u.source WHERE LOWER(COALESCE(u.subjects, \'\')) '
            'LIKE ? OR LOWER(COALESCE(u.line_text, \'\')) LIKE ? OR LOWER(COALESCE(u.why, \'\')) LIKE ? ORDER BY u.project, '
            'u.edit_from, u.id', (like, like, like))]
        con.row_factory = None
        if not rows:
            known = [r[0] for r in con.execute('SELECT DISTINCT project FROM uses WHERE project IS NOT NULL ORDER BY project')]
            return (f'-> nothing kept about "{name}" yet. Videos with a story: ' + (', '.join(known[:12]) or 'none')
                    + '. (A clip\'s story is kept when the clips are placed: broll <video> --place.)')
        videos = []
        for r in rows:
            if r['project'] not in videos:
                videos.append(r['project'])
        head = [f'-> {name}: {len(rows)} use(s) in {len(videos)} video(s)']
        out = []
        for v in videos:
            mine = [r for r in rows if r['project'] == v][:limit]
            test = any(r['test'] for r in mine)
            out.append(f'   {v}' + (' (the test video)' if test else ''))
            out += _show(con, mine, [])
        return '\n'.join(head + out)


# ---------------------------------------------------------------- patterns, as hints

def _word(mood):
    m = re.findall(r'[A-Za-z]+', str(mood or '').lower())
    return m[0] if m else ''


def patterns(genre=None, project=None):
    """The changes he made to clips in earlier videos of this kind (not the test video, not this video): the same
    change 3 or more times -> [{'what': text, 'n': count, 'videos': videos}], the most often first."""
    if not on():
        return []
    try:
        with _library().connect() as con:
            con.row_factory = __import__('sqlite3').Row
            rows = [dict(r) for r in con.execute(
                'SELECT u.id, u.project, u.layout, u.mood, u.subjects, u.status, u.genre FROM uses u WHERE u.test = 0 '
                'AND u.project != ? AND u.status IN (\'replaced\', \'removed\') AND u.note IS NULL', (project or '',))]
            layout = [dict(r) for r in con.execute(
                'SELECT u.id, u.project, u.layout, u.genre FROM uses u JOIN findings f ON f.use = u.id WHERE u.test = 0 '
                'AND u.project != ? AND f.kind = \'layout_wanted\' AND f.found_by IN (\'you\', \'final edit\')', (project or '',))]
    except Exception as e:                                    # noqa: BLE001
        if e.__class__.__name__ == 'NotInTests':
            raise
        return []
    if genre:
        rows = [r for r in rows if r['genre'] == genre]
        layout = [r for r in layout if r['genre'] == genre]
    groups = {}
    for r in rows:
        verb = 'replaced' if r['status'] == 'replaced' else 'removed'
        mood = _word(r['mood'])
        for subj in {s.strip() for s in str(r['subjects'] or '').split('|') if s.strip()} or {''}:
            groups.setdefault((verb, mood, subj), []).append(r)
        groups.setdefault((verb, mood, None), []).append(r)
    out = []
    for (verb, mood, subj), rs in groups.items():
        if len(rs) < HINT_AT_LEAST or (not mood and subj is None):
            continue
        who = f' of {subj}' if subj else ''
        mood_text = f'{mood} ' if mood else ''
        out.append({'what': f'you {verb} {len(rs)} {mood_text}clips{who}', 'n': len(rs), 'ids': frozenset(r['id'] for r in rs),
                    'videos': sorted({r['project'] for r in rs}), 'specific': 1 if subj else 0})
    seen = {}
    for r in layout:
        seen.setdefault(r['layout'] or 'full', []).append(r)
    for lay, rs in seen.items():
        if len(rs) >= HINT_AT_LEAST:
            out.append({'what': f'you wanted {len(rs)} "{lay}" clips changed (bigger, smaller or moved)',
                        'n': len(rs), 'ids': frozenset(r['id'] for r in rs), 'videos': sorted({r['project'] for r in rs}),
                        'specific': 0})
    out.sort(key=lambda h: (-h['specific'], -h['n'], h['what']))
    kept = []
    for h in out:                                             # a general line that says what a specific one already says
        if not any(k['specific'] and k['ids'] == h['ids'] for k in kept if not h['specific']):
            kept.append(h)
    return kept


def hint_lines(pdir, who='planner'):
    """The lines for the planner's or the judge's input: what he did before in videos of this kind, as a hint. [] when
    there is nothing to say (the usual case), or settings "history_hints" is false."""
    if settings().get('history_hints', True) is False or not on():
        return []
    try:
        found = patterns(genre_of(pdir), Path(pdir).name)[:HINTS_SHOWN]
    except Exception as e:                                    # noqa: BLE001
        if e.__class__.__name__ == 'NotInTests':
            raise
        return []
    if not found:
        return []
    part = {'planner': 'plan this video\'s clips with it in mind', 'judge': 'weigh it when two candidates are close'}[who]
    text = '; '.join(f'{h["what"]} (in {len(h["videos"])} earlier video(s))' for h in found)
    return ['FROM YOUR EARLIER VIDEOS (a hint, not a rule: it may not fit this video; ' + part + ', never follow it '
            'blindly): ' + text + '.']
