"""2.1.0 (vision 011, phase 2): rules with a reach, patterns, offers, votes, held and broke.

    python run.py learn --rules                      every rule with its record (given, held, broke, votes against),
                                                     and the rules to offer (at most 5 a round, each with its evidence)
    python run.py learn --rules --yes 2 --as "..."   your yes to offer 2: the rule goes into rules.md in your words
    python run.py learn --rules --no 2               your no: never offered again
    python run.py learn --rules --keep 12            keep rule 12 as it is (after an offer to change it)
    python run.py learn --rules --change 12 --as "..." [--reach kind:review]   a better rule in its place
    python run.py learn --rules --retire 12 --why "..."                        a rule that no longer fits (stays listed)
    python run.py learn --rules --link 12 --kind too_much_broll [--reach ...]  give an older rule a record
    python run.py learn <project> --against 12 [--why "..."]                   this video went against rule 12
    python run.py learn --release-test               the test video's findings may count towards patterns (and back:
                                                     --hold-test)

The words of every rule stay in rules.md (you can read and change them). Their facts (reach, the kind of mistake they
are about, held and broke) are in the library's database (`~/.cache/editkaro/library.db`), joined by the rule's number.

Code counts and offers; Claude puts an offer into plain words in the learning round; only your yes writes a rule.
  * the same kind of mistake in 2 or more videos, or 3 places of one video, and not "on purpose": a rule to offer;
  * the same kind of mistake at one person or film, twice: a rule for that person or film;
  * your "always" or "every time": an offer at once; one correction alone: never;
  * the reach is the narrowest that fits the evidence: every video | kind of video | person or film | this video.
A rule that your own later change goes against gets a vote against; after 2, an offer to change, narrow or retire it.
When a rule was given to a video and its kind of mistake did not come back: it held; when it did: it broke.
"""
import datetime
import hashlib
import json
import re
import sqlite3
import statistics
from pathlib import Path

from . import findings, library, viewrules
from .common import genre_of, load_json

EVERY = 'every video'
MAX_OFFERS = 5                      # a learning round
MIN_VIDEOS, MIN_IN_ONE, MIN_PERSON = 2, 3, 2
VOTES_TO_REVIEW = 2
BROKE_TO_REVIEW = 2                 # and at least 2 of 3 of the videos it was given to
COUNTED = ('open', 'skipped')        # a mistake the critic fixed never reached him; one he skipped or left did
# Not offered: not a mistake (good, other, a note), or a search / place kind: the search steps are run by code, and what
# worked and failed for a person is kept by the search memory (phase 5) and the library, not by a rule in rules.md.
SKIP_KINDS = ('good', 'other', 'note_in_resolve', 'search_too_broad', 'search_too_narrow', 'search_wrong_site', 'place_weak',
              'place_empty')
ALWAYS = re.compile(r"\b(always|every time|everytime|each time|never|hamesha|har baar|kabhi nahi)\b", re.I)

# What a rule's kind of mistake looks like the other way round: a finding of the second kind, from him, in a video the
# rule was given to, is his change going against the rule (a vote against it).
OPPOSITE = {'cut_too_much': 'cut_too_little', 'cut_too_little': 'cut_too_much', 'clip_too_short': 'clip_too_long',
            'clip_too_long': 'clip_too_short', 'too_much_broll': 'nothing_new', 'face_hidden_long': 'nothing_new',
            'nothing_new': 'too_much_broll', 'pacing_slow': 'cut_too_much', 'too_many_sounds': 'sound_changed'}

STEPS = {'cut': 'the take decider', 'plan': 'the planner', 'research': 'the researcher', 'judge': 'the judge',
         'polish': 'the polish step', 'critic': 'the critic'}
KIND_STEP = {}
for _step, _kinds in (
        ('cut', 'cut_too_much cut_too_little retake_left fumble_left join_heard cut_in_word audio_cut action_cut quiet_left'),
        ('research', 'search_too_broad search_too_narrow search_wrong_site place_weak place_empty'),
        ('judge', 'logo_or_other_film watermark black_or_empty repeat clip_wrong_moment clip_late clip_removed '
                  'clip_swapped clip_moved source_wanted low_quality'),
        ('polish', 'random_zoom zoom_removed zoom_changed sound_changed sound_too_much too_many_sounds music_too_loud '
                   'text_changed text_over_face text_cut_off title_without_clip effect_idea nothing_new pacing_slow reaction_length reaction_move '
                   'opening_changed caption_wrong slow_start hook_spoils made_up_reaction missed_reaction '
                   'private_seen wrong_view covers_work film_not_named map_wrong')):
    for _k in _kinds.split():
        KIND_STEP[_k] = _step
SECTION_OF = {'cut': 'Clean cut', 'polish': 'Polish'}          # the others go under 'B-roll and GIFs'

# When rules disagree, the first wins (spec 011, section 3). The newer rule wins within the same reach.
ORDER = ('what you said for this video', 'your preferences (CLAUDE.local.md)', "this video's own rules",
         'rules for a person or film', 'rules for this kind of video', 'rules for every video', 'the playbook')
RANK = {'project': 0, 'subject': 1, 'kind': 2, 'every': 3}


class RuleError(RuntimeError):
    pass


# ---------------------------------------------------------------- reach

def reach_type(reach):
    r = str(reach or EVERY)
    return 'every' if r == EVERY or ':' not in r else r.split(':', 1)[0]


def reach_words(reach):
    t, _, v = str(reach or EVERY).partition(':')
    if reach == EVERY or not v:
        return EVERY
    return {'kind': f'{v} videos', 'subject': f'{v} (a person or film)', 'project': f'this video ({v})'}.get(t, reach)


def norm_reach(reach):
    """'every', 'kind:review', 'subject:Hanuman', 'project:x' -> the stored form; RuleError when not one of them."""
    r = str(reach or EVERY).strip()
    if r.lower() in ('every', 'every video', 'all'):
        return EVERY
    t, _, v = r.partition(':')
    t = t.lower()
    if t not in ('kind', 'subject', 'project') or not v.strip():
        raise RuleError('the reach is "every video", "kind:<review ...>", "subject:<name>" or "project:<name>"')
    return f'{t}:{v.strip().lower() if t != "project" else v.strip()}'


def _people(cell):
    """The names in a finding's `subjects` cell (a JSON list or words), lower case."""
    if not cell:
        return []
    try:
        v = json.loads(cell)
    except (ValueError, TypeError):
        v = None
    parts = v if isinstance(v, list) else re.split(r'[|,;]', str(cell))
    return [str(p).strip().lower() for p in parts if str(p).strip()]


def _video_text(pdir):
    ws = load_json(Path(pdir) / 'transcript' / 'words.json', []) or []
    try:
        return ' '.join(str(w.get('w', '')) for w in ws).lower()
    except AttributeError:
        return ''


def applies(reach, pdir, text=None):
    """Does a rule with this reach speak for this video? (a person's rule: when his name is said in it)."""
    t, _, v = str(reach or EVERY).partition(':')
    pdir = Path(pdir)
    if reach == EVERY or not v:
        return True
    if t == 'kind':
        return genre_of(pdir) == v
    if t == 'project':
        return pdir.name == v
    if t == 'subject':
        return v in (text if text is not None else _video_text(pdir))
    return True


# ---------------------------------------------------------------- the database

def released(con):
    return library._meta(con, 'test_released') == '1'


def set_released(on):
    with library.connect(write=True) as con:
        library._set_meta(con, 'test_released', '1' if on else '0')
    return on


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def _rows(con, sql, args=()):
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.row_factory = None


def _k(*parts):
    return hashlib.sha1('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:8]


def _rules_md(path=None):
    from . import studio
    return {r['num']: r for r in studio.read_rules(path or studio.RULES)}


def live(con, path=None):
    """The rules that have a record, with rules.md's words: [{num, kind, reach ..., text, section}]. A rule that is
    retired or gone in rules.md is not live (the record follows: status 'retired')."""
    facts = _rows(con, "SELECT * FROM rules WHERE num IS NOT NULL AND status = 'active'")
    if not facts:
        return []                                           # no record yet: rules.md is not even read
    md = _rules_md(path)
    out = []
    for f in facts:
        r = md.get(f['num'])
        if r and not r['retired']:
            out.append({**f, 'text': r['text'], 'section': r['section']})
        else:
            con.execute("UPDATE rules SET status = 'retired', why = COALESCE(why, 'retired in rules.md'), updated = ? "
                        "WHERE num = ?", (_now(), f['num']))
    return out


# ---------------------------------------------------------------- patterns, from the findings

def _place(f):
    """One place of a video (so the same place seen twice counts once)."""
    return (f['project'], f.get('item') or '', f.get('beat'), f.get('line') or '',
            round(f['at_s'] / 5) if f.get('at_s') is not None else None)


def _evidence(fs, n=3):
    out = []
    for f in fs[:n]:
        where = f"beat {f['beat']}" if f.get('beat') else (f['item'] if f.get('item') else '')
        what = findings._clip(f.get('what') or f.get('fix'), 70)
        out.append(f"{f['project']}{' ' + where if where else ''}: {what}")
    return out


def _reach_for(fs):
    vids = {f['project'] for f in fs}
    genres = {f['genre'] for f in fs}
    if len(genres) == 1 and None not in genres and (len(vids) > 1 or fs[0].get('detail')):
        return f'kind:{next(iter(genres))}'                  # (EK-035: who is on screen, also from one video: it is for the next one)
    if len(vids) == 1:
        return f'project:{next(iter(vids))}'
    return EVERY


def _words(kind, reach):
    what = findings.KINDS.get(kind, kind)
    t = reach_type(reach)
    where = {'every': '', 'kind': f' in {reach_words(reach)}', 'subject': f' at {reach_words(reach)}',
             'project': f' in {reach_words(reach)}'}[t]
    return f'Watch for: {what}{where}.'


def _view_offer(o, fs):
    """EK-035: an offer about who is on screen: the rule in plain words, and what code does by itself after a yes (viewrules.about)."""
    values = [f['value'] for f in fs if f.get('value') is not None]
    got = viewrules.about(o['kind'], o['detail'], statistics.median(values) if values else None)
    if not got:
        return None
    where = '' if o['reach'] == EVERY else f", in {reach_words(o['reach'])}"
    follow = f"the next {o['reach'][5:] + ' ' if reach_type(o['reach']) == 'kind' else ''}video follows it by itself, and the storyboard says so"
    return {**o, 'text': got['text'] + where, 'follows': got['set'], 'would_change': follow if got['set'] else 'Claude will watch for it'}


def _offer(kind, reach, fs, type_, subject=None, said=None, detail=None):
    vids = sorted({f['project'] for f in fs})
    step = KIND_STEP.get(kind, 'plan')
    where = reach_words(reach)
    return {'key': _k(type_, f'{kind}:{detail}' if detail else kind, reach), 'detail': detail, 'type': type_, 'kind': kind, 'reach': reach, 'subject': subject,
            'videos': vids, 'count': len({_place(f) for f in fs}), 'evidence': _evidence(fs),
            'ids': [f['id'] for f in fs], 'said': said, 'stage': step,
            'text': _words(kind, reach),
            'would_change': f"{STEPS[step]} would be told to watch for \"{findings.KINDS.get(kind, kind)}\" "
                            f"({'in every video' if reach == EVERY else 'in ' + where})"}


def patterns(rows):
    """From findings rows (not the test video's until released, nothing marked on purpose): the rules to offer, before
    the filters of what is already a rule or was said no to."""
    rows = [f for f in rows if f['kind'] not in SKIP_KINDS and f['status'] in COUNTED]      # not fixed, not on purpose
    out, general = [], set()
    by_kind = {}
    for f in rows:                                           # (EK-035: a face too much for a smile is another wish than one for a laugh)
        by_kind.setdefault((f['kind'], f.get('detail') or ''), []).append(f)
    counts = {k: len({_place(f) for f in fs}) for k, fs in by_kind.items() if k[1]}
    for (kind, detail), fs in sorted(by_kind.items()):
        places = {}
        for f in fs:
            places.setdefault(_place(f), f)
        fs1 = list(places.values())
        videos = {}
        for f in fs1:
            videos.setdefault(f['project'], []).append(f)
        if len(videos) >= MIN_VIDEOS or max(len(v) for v in videos.values()) >= MIN_IN_ONE:
            if len(videos) == 1:
                fs1 = next(iter(videos.values()))
            if detail:
                o = None if viewrules.outvoted(kind, detail, len(fs1), counts) else \
                    _view_offer(_offer(kind, _reach_for(fs1), fs1, 'pattern', detail=detail), fs1)
                out += [o] if o else []
                continue
            out.append(_offer(kind, _reach_for(fs1), fs1, 'pattern'))
            if not out[-1]['reach'].startswith('project:'):
                general.add(kind)                            # (a pattern of one video only can make way for a person's)
    people = {}
    for f in rows:
        for p in _people(f.get('subjects')):
            people.setdefault((f['kind'], p), []).append(f)
    for (kind, person), fs in sorted(people.items()):
        if kind in general:
            continue                                         # the general offer already says it
        places = {}
        for f in fs:
            places.setdefault(_place(f), f)
        fs1 = list(places.values())
        if len(fs1) >= MIN_PERSON:
            out = [o for o in out if not (o['kind'] == kind and o['type'] == 'pattern' and o['reach'].startswith('project:'))]
            out.append(_offer(kind, f'subject:{person}', fs1, 'person', subject=person))
    for f in rows:                                           # his "always": at once, one correction is enough
        if f['found_by'] == 'you':
            said = ' '.join(str(x) for x in (f.get('fix'), f.get('what')) if x)
            if ALWAYS.search(said):
                reach = EVERY
                for g in findings_genres():
                    if re.search(rf'\b{g}\b', said, re.I):
                        reach = f'kind:{g}'
                o = _offer(f['kind'], reach, [f], 'always', said=findings._clip(f.get('fix') or said, 160))
                o['key'] = _k('always', f['kind'], findings._clip(said, 60))
                o['text'] = findings._clip(f.get('fix') or said, 160)
                out.append(o)
    return out


def findings_genres():
    from .common import GENRES
    return GENRES


def _covered(offer, rules):
    """Already a rule (active, or retired or said no to before: never offered again) for this kind and reach."""
    for r in rules:
        if r.get('key') and r['key'] == offer['key']:
            return True
        if r.get('detail') or offer.get('detail'):           # EK-035: the same wish, or one that a rule of yours already settles the other
            mine, his = (viewrules.family(x['kind'], x.get('detail')) for x in (offer, r))       # way (then votes speak: review_offers)
            if not mine or not his or mine[0] != his[0] or mine[1] != his[1] and r['status'] != 'active':
                continue
            if r['reach'] in (offer['reach'], EVERY):
                return True
            continue
        if r['kind'] == offer['kind'] and (r['reach'] == offer['reach'] or (r['reach'] == EVERY and r['status'] == 'active')):
            return True
    return False


def review_offers(con, path=None):
    """Offers to change, narrow or retire a rule: 2 votes against it, or it broke 2 times out of 3."""
    out = []
    for r in live(con, path):
        votes = _rows(con, 'SELECT * FROM rule_votes WHERE rule = ?', (r['num'],))
        uses = _rows(con, "SELECT * FROM rule_uses WHERE rule = ? AND result != 'unknown'", (r['num'],))
        given, broke = len({u['project'] for u in uses}), len({u['project'] for u in uses if u['result'] == 'broke'})
        base = {'type': 'review', 'rule': r['num'], 'kind': r['kind'], 'reach': r['reach'], 'subject': None,
                'text': r['text'], 'ids': [], 'stage': r['stage'], 'said': None}
        if len(votes) - (r['kept_votes'] or 0) >= VOTES_TO_REVIEW:
            out.append({**base, 'key': _k('votes', r['num'], len(votes)), 'why': 'votes',
                        'videos': sorted({v['project'] for v in votes}), 'count': len(votes),
                        'evidence': [f"{v['project']}: {findings._clip(v['why'], 90)}" for v in votes[-3:]],
                        'would_change': f'R{r["num"]} would be changed, narrowed or retired (your later changes went '
                                        f'against it {len(votes)} times)'})
        if broke - (r['kept_broke'] or 0) >= BROKE_TO_REVIEW and broke * 3 >= given * 2:
            out.append({**base, 'key': _k('broke', r['num'], broke), 'why': 'broke',
                        'videos': sorted({u['project'] for u in uses if u['result'] == 'broke'}), 'count': broke,
                        'evidence': [f"{u['project']}: its mistake came back" for u in uses if u['result'] == 'broke'][-3:],
                        'would_change': f'R{r["num"]} would be written again (it broke in {broke} of the {given} videos '
                                        'it was given to: it does not work as written)'})
    return out


def offers(path=None, limit=MAX_OFFERS, con=None):
    """The rules to offer now (at most `limit`), most urgent first; and how many more wait. -> (offers, waiting)."""
    def run(con):
        allowed = released(con)
        rows = _rows(con, 'SELECT * FROM findings' + ('' if allowed else ' WHERE test = 0') + ' ORDER BY made, id')
        known = _rows(con, 'SELECT * FROM rules')
        from . import viewers
        got = [o for o in patterns(rows) + viewers.offers(con) if not _covered(o, known)]      # SH-004: what his own viewers did
        got.sort(key=lambda o: ({'always': 0, 'pattern': 1, 'person': 2}[o['type']], -len(o['videos']), -o['count'], o['kind']))
        got = review_offers(con, path) + got
        return got
    if con is not None:
        got = run(con)
    else:
        with library.connect(write=True) as c:               # live() may mark a rule retired
            got = run(c)
    return got[:limit], max(0, len(got) - limit)


# ---------------------------------------------------------------- rules written, changed, retired

def _stage_section(kind):
    return SECTION_OF.get(KIND_STEP.get(kind, 'plan'), 'B-roll and GIFs')


def _upsert(con, num, kind, reach, stage, evidence, said=None, key=None, detail=None, follows=None):
    con.execute('INSERT INTO rules (num, key, kind, reach, stage, made, said, evidence, status, updated, detail, follows) '
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?) ON CONFLICT(num) DO UPDATE SET kind = excluded.kind, "
                "reach = excluded.reach, stage = excluded.stage, key = COALESCE(excluded.key, rules.key), "
                "status = 'active', updated = excluded.updated, detail = excluded.detail, follows = excluded.follows",
                (num, key, kind, reach, stage, _now(), said, json.dumps(evidence, ensure_ascii=False), _now(), detail, _set(follows)))


def _set(follows):
    return json.dumps(follows, ensure_ascii=False) if follows else None


def in_his_words(o, words):
    """What code follows of an offer he worded himself: a number he says ("let it stay 2 seconds") wins over the one counted."""
    v = viewrules.said_value(words, o['kind'], o.get('detail')) if o.get('detail') else None
    got = viewrules.about(o['kind'], o['detail'], v) if v else None
    return got['set'] if got else o.get('follows')


def note_new(num, reach=EVERY, kind=None, evidence=''):
    """A rule written some other way (learn --add, studio --rules --add): its record, so it has a reach and a count."""
    with library.connect(write=True) as con:
        _upsert(con, num, kind, norm_reach(reach), KIND_STEP.get(kind, 'plan') if kind else None, [evidence])


def accept(ref, words=None, section=None, path=None):
    """Your yes to an offer (its number in `learn --rules`, or its key): the rule into rules.md, its record kept. -> num."""
    from . import studio
    got, _ = offers(path=path, limit=99)
    ref = str(ref).strip()
    o = next((x for x in got if x['key'] == ref), None) or (got[int(ref) - 1] if ref.isdigit() and 0 < int(ref) <= len(got) else None)
    if not o:
        raise RuleError(f'no offer {ref} now (python run.py learn --rules lists them)')
    if o['type'] == 'review':
        raise RuleError(f'offer {ref} is about R{o["rule"]}: --keep {o["rule"]}, --change {o["rule"]} --as "...", or '
                        f'--retire {o["rule"]} --why "..."')
    text = (words or o['text']).strip()
    origin = (f"{', '.join(o['videos'][:3])}; {o['count']} time{'s' if o['count'] != 1 else ''}"
              if o['type'] != 'always' else f'you said: {o["said"]}')
    num = studio.add_rule(text, section or o.get('section') or _stage_section(o['kind']), f'from patterns: {origin}',
                          path=path or studio.RULES)
    with library.connect(write=True) as con:
        _upsert(con, num, o['kind'], o['reach'], o['stage'], o['evidence'], said=o['said'], key=o['key'], detail=o.get('detail'),
                follows=in_his_words(o, words))
        for fid in o['ids']:
            con.execute('UPDATE findings SET rule = ? WHERE id = ? AND rule IS NULL', (f'R{num}', fid))
    return num


def decline(ref, path=None):
    """Your no: that kind and reach is never offered again."""
    got, _ = offers(path=path, limit=99)
    ref = str(ref).strip()
    o = next((x for x in got if x['key'] == ref), None) or (got[int(ref) - 1] if ref.isdigit() and 0 < int(ref) <= len(got) else None)
    if not o:
        raise RuleError(f'no offer {ref} now')
    if o['type'] == 'review':
        keep(o['rule'])
        return o
    with library.connect(write=True) as con:
        con.execute("INSERT INTO rules (num, key, kind, reach, stage, made, status, why, updated, detail) "
                    "VALUES (NULL, ?, ?, ?, ?, ?, 'declined', 'you said no', ?, ?)",
                    (o['key'], o['kind'], o['reach'], o['stage'], _now(), _now(), o.get('detail')))
    return o


def _fact(con, num):
    r = _rows(con, 'SELECT * FROM rules WHERE num = ?', (num,))
    if not r:
        raise RuleError(f'R{num} has no record yet: python run.py learn --rules --link {num} --kind <kind>')
    return r[0]


def keep(num):
    """Keep a rule as it is: the votes and breaks so far are not offered again; two more are."""
    with library.connect(write=True) as con:
        _fact(con, num)
        votes = con.execute('SELECT COUNT(*) FROM rule_votes WHERE rule = ?', (num,)).fetchone()[0]
        broke = con.execute("SELECT COUNT(DISTINCT project) FROM rule_uses WHERE rule = ? AND result = 'broke'", (num,)).fetchone()[0]
        con.execute('UPDATE rules SET kept_votes = ?, kept_broke = ?, updated = ? WHERE num = ?', (votes, broke, _now(), num))


def link(num, kind, reach=EVERY, path=None):
    """An older rule (from rules.md) gets a record: the kind of mistake it is about and its reach."""
    if kind not in findings.KINDS:
        raise RuleError(f'kind must be one of: {", ".join(findings.KINDS)}')
    md = _rules_md(path)
    if num not in md or md[num]['retired']:
        raise RuleError(f'there is no active rule R{num} in rules.md')
    with library.connect(write=True) as con:
        _upsert(con, num, kind, norm_reach(reach), KIND_STEP.get(kind, 'plan'), ['linked by hand'])


def change(num, words, reach=None, why='changed', path=None):
    """A better rule in its place (or the same rule narrowed): the new one gets the next number, the old one stays in
    rules.md as retired ("changed to R20") and its record says so. -> the new number."""
    from . import studio
    md = _rules_md(path)
    if num not in md or md[num]['retired']:
        raise RuleError(f'there is no active rule R{num}')
    with library.connect(write=True) as con:
        old = _fact(con, num)
        new_reach = norm_reach(reach) if reach else old['reach']
        follows = _still(old, words, md[num]['text'])
        n = studio.add_rule(words, md[num]['section'] if md[num]['section'] in studio.RULE_SECTIONS else 'B-roll and GIFs',
                            f'replaces R{num}: {why}', path=path or studio.RULES)
        studio.retire_rule(num, f'changed to R{n}', path=path or studio.RULES)
        con.execute("INSERT INTO rules (num, key, kind, reach, stage, made, said, evidence, status, updated, detail, follows) "
                    "VALUES (?, NULL, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)",
                    (n, old['kind'], new_reach, old['stage'], _now(), old['said'], old['evidence'], _now(), old['detail'], _set(follows)))
        con.execute("UPDATE rules SET status = 'changed', replaced_by = ?, why = ?, updated = ?, follows = NULL WHERE num = ?",
                    (n, why, _now(), num))
    return n


def _still(old, words, before):
    """What code follows of a rule about who is on screen after he changed its words: all of it when only its reach changed, a new number
    when he names one; other words may mean anything, so then nobody but Claude reads them."""
    if not old['follows']:
        return None
    if str(words).strip() == str(before).strip():
        return json.loads(old['follows'])
    v = viewrules.said_value(words, old['kind'], old['detail'])
    got = viewrules.about(old['kind'], old['detail'], v) if v else None
    return got['set'] if got else None


def followed(num):
    """Does code follow rule R<num> by itself (EK-035)? None: it has no such part, Claude watches for it."""
    with library.connect() as con:
        r = _rows(con, "SELECT follows FROM rules WHERE num = ? AND status = 'active'", (num,))
    return json.loads(r[0]['follows']) if r and r[0]['follows'] else None


def view_rules(pdir):
    """EK-035: what the rules about who is on screen say for this video, as code follows it: {'faces_off': {'smile': 'R12'}, 'stay_s':
    (2.5, 'R13') ...} (viewrules.together). Only rules made before this video began: a yes changes the next one, never this one.
    {} without one, with "learn_views" off, or without a library. Never fails."""
    from .common import settings
    try:
        if settings().get('learn_views', True) is False or findings.made_up(pdir) and library.is_main():
            return {}
        began = str((load_json(Path(pdir) / 'project.json', {}) or {}).get('created') or '')
        return viewrules.together([(r['num'], json.loads(r['follows'])) for r in active_rules(pdir)
                                   if r.get('follows') and not (began and r['made'] >= began)])
    except Exception:                                        # noqa: BLE001 (a video is made without its rules rather than not at all)
        return {}


def view_offers_line():
    """One line under `learn`'s report when a rule about who is on screen can be offered now, '' when not."""
    n = sum(1 for o in offers(limit=99)[0] if o.get('detail'))
    return f"{n} rule{'s' if n != 1 else ''} to offer about who is on screen: python run.py learn --rules" if n else ''


def retire(num, why, path=None):
    from . import studio
    studio.retire_rule(num, why, path=path or studio.RULES)
    with library.connect(write=True) as con:
        con.execute("UPDATE rules SET status = 'retired', why = ?, updated = ?, follows = NULL WHERE num = ?", (why, _now(), num))


def vote(project, num, why='', key=None):
    """This video went against rule `num` (his change undid what it did)."""
    with library.connect(write=True) as con:
        _fact(con, num)
        con.execute('INSERT OR IGNORE INTO rule_votes (rule, key, project, why, made) VALUES (?, ?, ?, ?, ?)',
                    (num, key or _k('by hand', project, why), project, why or 'you said so', _now()))


# ---------------------------------------------------------------- held and broke, votes (inside findings.collect)

def settle(con, pdir):
    """After a video's findings are kept: which rules were given to it, whether each held or broke, the votes against
    rules, and the video's measures. In a write transaction of `findings.collect`. Never for the test video's rows
    until released."""
    pdir = Path(pdir)
    project = pdir.name
    if findings.is_test(pdir) and not released(con):
        return 0
    rules = live(con)
    if not rules:
        return 0
    created = str((load_json(pdir / 'project.json', {}) or {}).get('created') or '')
    fs = _rows(con, "SELECT id, key, kind, detail, found_by, subjects, what, fix, status FROM findings WHERE project = ? "
                    "AND status != 'on purpose'", (project,))
    text = None
    given = held = broke = repeated = 0
    for r in rules:
        if not r['kind'] or not created or (r['made'] or '') >= created:
            continue                                         # no kind to look for, or made after this video began
        if r['reach'].startswith('subject:') and text is None:
            text = _video_text(pdir)
        if not applies(r['reach'], pdir, text):
            continue
        who = r['reach'][8:] if r['reach'].startswith('subject:') else None
        side = viewrules.family(r['kind'], r['detail'])      # EK-035: only the same wish, not the kind alone
        hits = [f for f in fs if f['kind'] == r['kind'] and (not r['detail'] or f['detail'] == r['detail'] and f['status'] != 'fixed')
                and (not who or who in _people(f['subjects']) or who in str(f['what']).lower())]
        result = 'broke' if hits else 'held'
        con.execute('INSERT OR REPLACE INTO rule_uses (rule, project, helper, result, made) VALUES (?, ?, ?, ?, ?)',
                    (r['num'], project, 'all', result, _now()))
        given += 1
        held += result == 'held'
        broke += result == 'broke'
        repeated += len(hits)
        opp = OPPOSITE.get(r['kind'])
        for f in fs:
            that = viewrules.family(f['kind'], f['detail']) if side and f['status'] != 'fixed' else None
            against = that and that[0] == side[0] and that[1] != side[1] if side else opp and f['kind'] == opp
            if against and f['found_by'] in ('you', 'final edit'):
                cur = con.execute('INSERT OR IGNORE INTO rule_votes (rule, key, project, why, made) VALUES (?, ?, ?, ?, ?)',
                                  (r['num'], f['key'], project, findings._clip(f['fix'] or f['what'], 120), _now()))
                if cur.rowcount:
                    con.execute('UPDATE findings SET rule = ? WHERE id = ?', (f'against R{r["num"]}', f['id']))
    if given:
        con.execute('UPDATE progress SET rules_given = ?, rules_held = ?, rules_broke = ?, repeated = ? WHERE project = ?',
                    (given, held, broke, repeated, project))
    return given


# ---------------------------------------------------------------- what the helpers will ask (phase 3 builds on this)

def active_rules(pdir, path=None):
    """The active rules for this video, in the order they win when they disagree (a rule for this video first, then a
    person's or film's, then this kind of video, then every video; the newer first within a reach):
    [{num, text, section, reach, kind, stage, made}]. A rule with no record counts as for every video. Never fails:
    with no library the rules come as written."""
    from . import studio
    try:
        md = [r for r in studio.read_rules(path or studio.RULES) if not r['retired']]
    except OSError:
        return []
    facts = {}
    try:
        with library.connect() as con:
            facts = {f['num']: f for f in _rows(con, "SELECT * FROM rules WHERE num IS NOT NULL AND status = 'active'")}
    except Exception:                                        # noqa: BLE001 (no library: the rules as written)
        pass
    text = None
    out = []
    for r in md:
        f = facts.get(r['num']) or {}
        reach = f.get('reach') or EVERY
        if reach.startswith('subject:') and text is None:
            text = _video_text(pdir)
        if applies(reach, pdir, text):
            out.append({'num': r['num'], 'text': r['text'], 'section': r['section'], 'reach': reach,
                        'kind': f.get('kind'), 'stage': f.get('stage'), 'made': f.get('made') or '',
                        'detail': f.get('detail'), 'follows': f.get('follows')})
    out.sort(key=lambda r: (RANK[reach_type(r['reach'])], [-ord(c) for c in r['made']] or [0], -r['num']))
    return out


# ---------------------------------------------------------------- showing it

def _offer_lines(got, waiting):
    if not got:
        return ['-> no rule to offer: no mistake has come back often enough (2 videos, or 3 places in one), and nothing '
                'you said was an "always"']
    out = [f'-> {len(got)} rule(s) to offer ({waiting} more wait for the next round; nothing is a rule until you say yes):']
    for n, o in enumerate(got, 1):
        head = {'always': 'you said "always"', 'pattern': 'a pattern', 'person': 'for a person or film',
                'review': 'a rule to look at again'}[o['type']]
        if o.get('detail'):
            out.append(f"   {n}. {o['text']}. Yes or no?  ({head})")
        else:
            out.append(f"   {n}. [{reach_words(o['reach'])}] {findings.KINDS.get(o['kind'], o['kind'])}  ({head})")
        if o['type'] == 'review':
            out.append(f"      R{o['rule']}: {o['text']}")
        out.append(f"      seen {o['count']} time(s) in {len(o['videos'])} video(s): " + '; '.join(o['evidence']))
        out.append(f"      would change: {o['would_change']}")
        if o['type'] == 'review':
            out.append(f"      your choice: --keep {o['rule']}  |  --change {o['rule']} --as \"...\" [--reach ...]  |  "
                       f"--retire {o['rule']} --why \"...\"")
        elif o.get('detail'):                                # (ready as it stands: other words may say more than code can follow)
            out.append(f'      yes: python run.py learn --rules --yes {n}   no: --no {n}')
        else:
            out.append(f"      yes: python run.py learn --rules --yes {n} --as \"<the rule in your words>\"   "
                       f"no: --no {n}   (a first wording: {o['text']})")
    return out


def offers_text(path=None):
    """The rules to offer, as text (the learning round: studio <project> --corrections, and learn --rules)."""
    got, waiting = offers(path)
    return '\n'.join(_offer_lines(got, waiting))


def report(path=None):
    """`learn --rules`: each rule with its reach and record, retired ones and why, then the offers."""
    with library.connect(write=True) as con:
        facts = {f['num']: f for f in _rows(con, 'SELECT * FROM rules WHERE num IS NOT NULL')}
        md = _rules_md(path)
        for f in facts.values():                             # the sync: rules.md's retired lines win
            r = md.get(f['num'])
            if f['status'] == 'active' and (not r or r['retired']):
                f['status'] = 'retired'
                f['why'] = f['why'] or 'retired in rules.md'
        uses = _rows(con, 'SELECT rule, project, result FROM rule_uses')
        votes = _rows(con, 'SELECT rule, COUNT(*) n FROM rule_votes GROUP BY rule')
        test = {r['project'] for r in _rows(con, 'SELECT DISTINCT project FROM progress WHERE test = 1')}
        allow = released(con)
        got, waiting = offers(path, con=con)
    out = [f'-> {len(md)} rule(s) in rules.md ({sum(1 for r in md.values() if not r["retired"])} active); the order when they '
           'disagree, the first wins: ' + '; '.join(f'{i}. {o}' for i, o in enumerate(ORDER, 1))
           + '. The newer rule wins within the same reach.']
    vote_n = {v['rule']: v['n'] for v in votes}

    def in_use(r):
        return not r['retired'] and (facts.get(r['num']) or {}).get('status', 'active') == 'active'
    for title, rs in (('rules in use:', [r for r in md.values() if in_use(r)]),
                      ('retired (kept, with why):', [r for r in md.values() if not in_use(r)])):
        if not rs:
            continue
        out.append('   ' + title)
        for r in sorted(rs, key=lambda x: x['num']):
            f = facts.get(r['num'])
            line = f"     R{r['num']} {r['text']}"
            if not f:
                out.append(line + f"   [no record yet: --link {r['num']} --kind K]")
                continue
            us = [u for u in uses if u['rule'] == r['num'] and (allow or u['project'] not in test)]
            held = len({u['project'] for u in us if u['result'] == 'held'})
            broke = len({u['project'] for u in us if u['result'] == 'broke'})
            rec = f'given to {held + broke} video(s): held {held}, broke {broke}' if held + broke \
                else 'not given to a finished video yet'
            kind = f"about {f['kind']}" if f['kind'] else 'no kind of mistake, so held and broke are not counted'
            kind += ', followed by itself' if f['follows'] else ''
            if in_use(r):
                out.append(f"{line}\n        [{reach_words(f['reach'])}] {kind}; {rec}; votes against: {vote_n.get(r['num'], 0)}")
            else:
                to = f" (replaced by R{f['replaced_by']})" if f['replaced_by'] else ''
                out.append(f"{line}\n        retired: {f['why'] or 'retired'}{to}; it {rec}; votes against: "
                           f"{vote_n.get(r['num'], 0)}")
    marked = sorted(test)
    if marked and not allow:
        out.append(f'   the test video ({", ".join(marked)}) does not count yet: python run.py learn --release-test')
    out.append('')
    out += _offer_lines(got, waiting)
    return '\n'.join(out)


def facts_lines(path=None):
    """For `studio --rules`: each rule's reach and record, one line, under rules.md."""
    try:
        with library.connect() as con:
            facts = {f['num']: f for f in _rows(con, 'SELECT * FROM rules WHERE num IS NOT NULL')}
            uses = _rows(con, 'SELECT rule, project, result FROM rule_uses')
    except Exception:                                        # noqa: BLE001
        return []
    out = []
    for num, f in sorted(facts.items()):
        us = [u for u in uses if u['rule'] == num]
        out.append(f"R{num}: {reach_words(f['reach'])}; {f['status']}; held {sum(u['result'] == 'held' for u in us)}, "
                   f"broke {sum(u['result'] == 'broke' for u in us)}" + (f"; {f['why']}" if f['why'] else ''))
    return out
