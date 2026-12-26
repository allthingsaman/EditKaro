"""2.1.0 (vision 011, phase 1): what went wrong or right in every video, kept across videos, and measured.

    python run.py learn --findings                  what was found, by kind, video and person (from the library's memory)
    python run.py learn <project> --findings        the same, after reading this video's files in (no new work for you)
    python run.py learn --findings --kind wrong_subject --person Hanuman    only those
    python run.py learn --progress                  the measures, video by video

Every video's files already say what went wrong: the critic's findings (and the checks the critic carries), the
searches that came back empty or too broad, the places the judge left empty, your answers on the storyboards, the
changes you asked for in the chat and in the studio, and what you changed in Resolve. This reads them, never asks
you or a helper for anything, and keeps one row for each in the B-roll library's database (library.db, next to
the downloads: `~/.cache/editkaro/library.db`, never on GitHub). Reading the same files again changes nothing twice.

Nothing here makes a rule. Rules from patterns (with your yes) are the next phase.
"""
import datetime
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from pathlib import Path

from . import library
from .common import OUTPUT, die, genre_of, load_json

STAGES = ('cut', 'plan', 'research', 'search', 'judge', 'polish', 'critic', 'first storyboard', 'storyboard',
          'after resolve', 'final edit')
BY = ('check', 'critic', 'judge', 'you', 'final edit')
STATUSES = ('open', 'fixed', 'skipped', 'on purpose')

# One fixed list of kinds for everyone. The critic's own kinds come first (editkaro/critic.py), then the rest.
KINDS = {
    'wrong_subject': 'the wrong character, person or film for what he says',
    'black_or_empty': 'a black or empty picture',
    'card_left': 'a purple card or an empty GIF slot left',
    'text_over_face': 'text or a small picture over his face',
    'text_cut_off': 'text cut off at the edge',
    'face_on_punchline': 'his face covered while he lands a joke',
    'logo_or_other_film': 'a studio logo, an end card or another film inside a clip',
    'hook_spoils': 'the opening gives away the ending',
    'mood_mismatch': "a clip's mood against the line",
    'repeat': 'the same shot twice',
    'face_gone': 'his face gone too long',
    'unrelated_clip': 'a clip that has nothing to do with his words',
    'clip_too_short': 'a clip much shorter than its explanation',
    'watermark': 'a watermark or subtitles over the subject',
    'title_without_clip': "a film's title on screen without its clip",
    'retake_left': 'a retake left in',
    'slow_start': 'the opening takes long',
    'random_zoom': 'a zoom that feels random',
    'sound_too_much': 'a sound that may be too much',
    'effect_idea': 'a place where an effect would help',
    'cut_in_word': 'a cut inside a word',
    'too_many_sounds': 'too many sounds in a minute',
    'music_too_loud': 'music not lower under his voice',
    'nothing_new': 'a long stretch with nothing new on screen',
    'fumble_left': 'a fumble the cut kept',
    'join_heard': 'a join where a word is cut off',
    'low_quality': 'a low-quality clip',
    'made_up_reaction': 'his face large with no real reaction (a gaming video)',        # EK-028
    'missed_reaction': 'a real reaction whose face stayed small (a gaming video)',
    'reaction_length': 'his face large for too long or too short (a gaming video)',         # EK-035
    'reaction_move': 'his face getting large another way than he likes (a gaming video)',
    'action_cut': "a cut inside a fight, a fail or a line of the game's characters",
    'quiet_left': 'a long stretch of the game left in where nothing happens',
    'private_seen': 'something private on his screen that could be read (two recordings)',      # EK-029
    'wrong_view': 'the wrong one of two recordings shown',
    'covers_work': 'he in the corner over what he works on (two recordings)',
    'film_not_named': 'a film scene in a documentary without its name on screen',          # EK-032
    'map_wrong': 'a map with a wrong name, place or year',
    # more (vision 011)
    'too_much_broll': 'too much B-roll over his face',
    'face_hidden_long': 'his face hidden for long',
    'search_too_broad': 'a search with many results and few naming the person',
    'search_too_narrow': 'a search with nothing, or almost nothing, naming the person',
    'search_wrong_site': 'the footage is probably not on that site',
    'place_weak': 'a place that only got a weak answer',
    'place_empty': 'a place left with nothing',
    'clip_late': 'a clip that starts after its words',
    'clip_too_long': 'a clip longer than it should be',
    'clip_wrong_moment': 'another moment of the clip was wanted',
    'clip_removed': 'a clip taken out',
    'clip_swapped': 'a clip swapped for another',
    'clip_moved': 'a clip moved in time',
    'layout_wanted': 'a clip wanted bigger or smaller (full screen, a corner)',
    'source_wanted': 'his own link, video or GIF wanted instead',
    'zoom_removed': 'a zoom taken out',
    'zoom_changed': 'a zoom made bigger, smaller or moved',
    'sound_changed': 'a sound or the music changed',
    'text_changed': 'a title, caption or text changed',
    'opening_changed': 'the opening (the hook) changed',
    'cut_too_much': 'words or pauses he put back',
    'cut_too_little': 'words or pauses he cut more',
    'pacing_slow': 'a pause or gap left too long',
    'caption_wrong': 'a caption spelt or timed wrong',
    'audio_cut': 'the sound cut or clipped',
    'added_by_you': 'something he added himself',
    'note_in_resolve': 'a note he left in Resolve',
    'good': 'something that worked well',
    'other': 'anything else (free words; Claude groups them in the learning round)',
}

# his own words, to a kind (a few plain words; Claude can pick the kind itself: learn --asked ... --kind K; else 'other')
WORDS = (
    (r'zoom|punch', 'zoom_changed'),
    (r'full[ -]?screen|fullscreen|bigger|smaller|corner', 'layout_wanted'),
    (r'my (own )?(link|video|gif|file)|use my|from my', 'source_wanted'),
    (r'sound|sfx|music|volume|louder|softer|whoosh', 'sound_changed'),
    (r'\btext\b|title|caption|subtitle|font', 'text_changed'),
    (r'opening|\bhook\b|start with|cold open', 'opening_changed'),
    (r'\bpause|too slow|faster', 'pacing_slow'),
    (r'stretch|longer|too short', 'clip_too_short'),
    (r'too long|shorter', 'clip_too_long'),
    (r'wrong (person|character|film|actor)|not (him|her)|different (person|character)', 'wrong_subject'),
)

CLIP_CHANGES = {'deleted': 'clip_removed', 'swapped': 'clip_swapped', 'filled': 'clip_swapped',
                'moved': 'clip_moved', 'longer': 'clip_too_short', 'shorter': 'clip_too_long',
                'another moment': 'clip_wrong_moment', 'full screen': 'layout_wanted', 'smaller': 'layout_wanted',
                'bigger': 'layout_wanted', 'moved on screen': 'layout_wanted', 'louder': 'sound_changed',
                'softer': 'sound_changed'}

SEARCH_SITES = ('youtube', 'tmdb', 'wikimedia', 'giphy', 'tumblr', 'klipy', 'x', 'web', 'pexels', 'pixabay')   # a real search, not a link
BROAD = 6                          # this many results with at most one naming the person: too broad


def _clip(s, n=240):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s if len(s) <= n else s[:n - 1] + '…'


def guess_kind(words):
    """The kind of what he said, from a few plain words; 'other' when none fits."""
    t = str(words or '').lower()
    for pat, kind in WORDS:
        if re.search(pat, t):
            return kind
    return 'other'


def is_test(pdir):
    """The test video (fresh-test...): its findings are kept, marked, and left out of any pattern until he says so."""
    from .common import CACHE
    pdir = Path(pdir)
    return bool((load_json(pdir / 'project.json', {}) or {}).get('test') or pdir.name.startswith('fresh-test')
                or (CACHE / 'learn-parked' / pdir.name).exists())


def _key(*parts):
    return hashlib.sha1('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:20]


def _f(project, by, stage, kind, what, key, **more):
    """One finding, before it is kept."""
    kind = kind if kind in KINDS else 'other'
    return {'key': _key(project, by, stage, kind, key), 'project': project, 'found_by': by, 'stage': stage,
            'kind': kind, 'what': _clip(what), 'status': more.pop('status', 'open'),
            **{k: v for k, v in more.items() if v not in (None, '')}}


# ---------------------------------------------------------------- reading one video's files

def from_critic(pdir):
    """critic/fixes.json (and the rounds' before.json): every finding, fixed, skipped or left; the checks the critic
    carries (by code) count as checks. Without them, a round's review.json."""
    pdir = Path(pdir)
    c = pdir / 'critic'
    docs = [load_json(p, None) for p in sorted(c.glob('r*/before.json'))] + [load_json(c / 'fixes.json', None)]
    docs = [d for d in docs if isinstance(d, dict)]
    out = {}
    rank = {'open': 0, 'skipped': 1, 'fixed': 2}
    for d in docs:
        for lst, status in (('fix', 'open'), ('pending', 'open'), ('for_you', 'open'), ('skipped', 'skipped'),
                            ('done', 'fixed')):
            for it in d.get(lst) or []:
                if not isinstance(it, dict):
                    continue
                by = 'check' if 'code' in (it.get('by') or []) else 'critic'
                f = _f(pdir.name, by, 'critic', it.get('kind'), it.get('what'),
                       (it.get('kind'), (it.get('sigs') or [''])[0], it.get('t')),
                       status=it.get('status') if it.get('status') in STATUSES else status,
                       how_bad=it.get('how_bad'), beat=it.get('beat'), at_s=it.get('t'), fix=_clip(it.get('fix'), 200),
                       item=', '.join(map(str, it.get('ids') or [])), round=it.get('round'))
                old = out.get(f['key'])
                if not old or rank.get(f['status'], 0) >= rank.get(old['status'], 0):
                    out[f['key']] = f
        for g in d.get('good') or []:
            f = _f(pdir.name, 'critic', 'critic', 'good', g, str(g), status='fixed')
            out.setdefault(f['key'], f)
    if not docs:                                          # no merged file: the reviews as they came
        for p in sorted(c.glob('r*/review.json')):
            for it in (load_json(p, {}) or {}).get('problems') or []:
                if isinstance(it, dict):
                    f = _f(pdir.name, 'critic', 'critic', it.get('kind'), it.get('what'),
                           (it.get('kind'), it.get('tile'), str(it.get('what'))[:60]), fix=_clip(it.get('fix'), 200))
                    out.setdefault(f['key'], f)
    return list(out.values())


def from_corrections(pdir):
    """studio/corrections.jsonl: the changes he asked for in the chat (learn --asked) and the studio's corrections."""
    out = []
    p = Path(pdir) / 'studio' / 'corrections.jsonl'
    if not p.exists():
        return out
    for n, line in enumerate(p.read_text(encoding='utf-8').splitlines()):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict):
            continue
        ctx = r.get('context') or {}
        words = r.get('to') or ''
        action = str(r.get('action') or '')
        stage = action if action in STAGES else 'storyboard' if r.get('kind') == 'asked' else 'after resolve'
        kind = r.get('finding_kind') if r.get('finding_kind') in KINDS else guess_kind(words or action)
        about = ' '.join(x for x in (action, str(r.get('target') or '')) if x)
        out.append(_f(Path(pdir).name, 'you', stage, kind, ctx.get('say') or about, (r.get('when'), words),
                      fix=_clip(words, 300), line=ctx.get('line'), at_s=ctx.get('t'), made=r.get('when')))
    return out


def from_storyboard(pdir):
    """The answers he gave on the storyboards (first = before B-roll, the last one before Resolve): a reply per beat."""
    sd = Path(pdir) / 'storyboard'
    out = {}
    docs = [(load_json(sd / 'first-replies.json', None), 'first storyboard'),
            (load_json(sd / 'replies.json', None), 'storyboard')]
    for name, stage in (('answers-history.jsonl', None),):
        p = sd / name
        if p.exists():
            for line in p.read_text(encoding='utf-8').splitlines():
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                docs.append((d, 'first storyboard' if d.get('page') == 'first' else 'storyboard'))
    for d, stage in docs:
        if not isinstance(d, dict):
            continue
        for r in d.get('replies') or []:
            words = str((r or {}).get('reply') or '').strip()
            if not words:
                continue
            f = _f(Path(pdir).name, 'you', stage, guess_kind(words), '; '.join(map(str, r.get('what') or [])),
                   (stage, r.get('n'), words), fix=_clip(words, 300), beat=r.get('n'), line=r.get('line'),
                   at_s=r.get('t'), item=', '.join(map(str, r.get('ids') or [])), made=d.get('submitted'))
            out.setdefault(f['key'], f)
        words = str(d.get('general') or '').strip()
        if words:
            f = _f(Path(pdir).name, 'you', stage, guess_kind(words), 'his note on the whole storyboard',
                   (stage, 'general', words), fix=_clip(words, 300), made=d.get('submitted'))
            out.setdefault(f['key'], f)
    return list(out.values())


def real_searches(item):
    return [t for t in item.get('tried') or [] if isinstance(t, dict)
            and str(t.get('source') or '').split(' ')[0] in SEARCH_SITES]


def from_search(pdir):
    """broll/finds.json: a search with nothing or nothing naming the person (too narrow), many results and almost
    none naming them (too broad), a search that gave something to use (good), a place left weak; the judges' places
    left with nothing (broll/judge-NN.json)."""
    pdir = Path(pdir)
    out = []
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    for pid, it in finds.items():
        if not isinstance(it, dict):
            continue
        subj = it.get('subject') or ''
        for t in real_searches(it):
            res, named, kept = t.get('results'), t.get('naming_it'), t.get('kept')
            q = t.get('query')
            site = str(t.get('source')).split(' ')[0]
            if not isinstance(res, int):
                continue
            verdict = t.get('verdict')           # 2.1.0 (phase 4): the search steps measured it from the titles
            if verdict in ('broad', 'narrow', 'enough'):
                if verdict == 'narrow':
                    kind, what = 'search_too_narrow', f'{res} results, {t.get("naming_all", named) or 0} naming everyone'
                elif verdict == 'broad':
                    kind, what = 'search_too_broad', f'{res} results, {t.get("naming_all", named) or 0} naming everyone'
                elif kept:
                    kind, what = 'good', f'{res} results, {t.get("naming_all", named) or 0} naming everyone, {kept} kept'
                else:
                    continue
            elif res == 0 or (isinstance(named, int) and named == 0 and res < BROAD):
                kind, what = 'search_too_narrow', f'{res} results, {named or 0} naming it'
            elif isinstance(named, int) and named <= 1 and res >= BROAD:
                kind, what = 'search_too_broad', f'{res} results, {named} naming it'
            elif kept:
                kind, what = 'good', f'{res} results, {named if named is not None else "?"} naming it, {kept} kept'
            else:
                continue
            out.append(_f(pdir.name, 'check', 'search', kind, f'{what}: {q}', (pid, site, q), item=pid, query=q,
                          source=site, subjects=subj, status='open' if kind != 'good' else 'fixed'))
        if it.get('status') == 'weak':
            out.append(_f(pdir.name, 'check', 'search', 'place_weak', it.get('what') or pid, (pid, 'weak'), item=pid,
                          subjects=subj))
    for p in sorted((pdir / 'broll').glob('judge-[0-9][0-9].json')):
        for pick in (load_json(p, {}) or {}).get('picks') or []:
            if isinstance(pick, dict) and not pick.get('pick'):
                it = finds.get(pick.get('item')) or {}
                out.append(_f(pdir.name, 'judge', 'judge', 'place_empty', pick.get('why') or it.get('what') or '',
                              (pick.get('item'), 'none'), item=pick.get('item'), subjects=it.get('subject') or ''))
    return out


def from_final_edit(pdir):
    """learn/changes.json (his finished edit in Resolve against EditKaro's): what he changed, one finding each."""
    from .common import CACHE
    doc = load_json(Path(pdir) / 'learn' / 'changes.json', None) or \
        load_json(CACHE / 'learn-parked' / Path(pdir).name / 'changes.json', None)
    if not isinstance(doc, dict):
        return []
    name = Path(pdir).name
    out = []

    def add(kind, what, key, at=None, fix='', item='', **more):
        out.append(_f(name, 'final edit', 'final edit', kind, what, key, at_s=at, fix=_clip(fix, 200),
                      status='open', made=doc.get('made'), item=item, **more))

    for s in (doc.get('cut') or {}).get('back') or []:
        if s.get('kind') != 'room':
            add('cut_too_much', f'you put back {s.get("line") or ""} {s.get("text") or ""}'.strip(),
                ('back', s.get('at'), s.get('text')), s.get('at'), f'{s.get("seconds", 0):.1f} s put back')
    for s in (doc.get('cut') or {}).get('more') or []:
        kind = 'pacing_slow' if s.get('kind') in ('pause', 'tighter') else 'cut_too_little'
        add(kind, f'you cut more {s.get("line") or ""} {s.get("text") or ""}'.strip(), ('more', s.get('at'), s.get('text')),
            s.get('at'), f'{s.get("kind")}, {s.get("seconds", 0):.1f} s')
    for z in doc.get('zooms') or []:
        if z.get('change'):
            add('zoom_removed' if z.get('change') == 'off' else 'zoom_changed',
                f'zoom ({z.get("kind") or "none"}): {z.get("change")}', ('zoom', z.get('at'), z.get('change')), z.get('at'))
    for c in doc.get('clips') or []:
        if c.get('change'):
            add(CLIP_CHANGES.get(c['change'], 'other'), f'{c.get("cat")}: {c["change"]}: {c.get("label") or ""}',
                ('clip', c.get('at'), c.get('change'), c.get('label')), c.get('at'), str(c.get('with') or ''),
                item=(re.match(r'[A-Z]{1,2}\d+\b', str(c.get('label') or '')) or [''])[0])   # 010 phase 4: the clip it is about
    for y in doc.get('yours') or []:
        add('added_by_you', f'{y.get("cat")}: {y.get("what")}', ('yours', y.get('at'), y.get('what')), y.get('at'))
    for v in doc.get('views') or []:                        # EK-035: who is on screen, the places that say something about his taste
        if v.get('finding') and v.get('detail'):
            add(v['finding'], v.get('text'), ('view', v.get('id'), v['detail']), v.get('at'), item=str(v.get('id') or ''), detail=v['detail'],
                value=v.get('value'))
    for m in doc.get('markers') or []:
        add('note_in_resolve', f'{m.get("name") or ""} {m.get("note") or ""}'.strip(), ('marker', m.get('at'), m.get('name')),
            m.get('at'), str(m.get('note') or ''))
    return out


READERS = (from_critic, from_corrections, from_storyboard, from_search, from_final_edit)


def read_project(pdir):
    """All of this video's findings, from its files (nothing written)."""
    out = []
    for fn in READERS:
        try:
            out += fn(pdir)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue                                       # a damaged file loses its own findings only
    return out


# ---------------------------------------------------------------- the measures

def _minutes(pdir):
    t = load_json(Path(pdir) / 'timeline.json', {}) or {}
    d = t.get('duration') or (load_json(Path(pdir) / 'project.json', {}) or {}).get('duration')
    return float(d) / 60 if isinstance(d, (int, float)) and d else None


def _downloads_per_clip(pdir, places):
    """011 phase 5: the clips the searches downloaded (kept) for each place that got a pick; None when nothing says."""
    picks = (load_json(Path(pdir) / 'picks.json', {}) or {}).get('picks') or []
    n = sum(1 for p in picks if isinstance(p, dict) and p.get('pick'))
    got = sum((t.get('downloaded', t.get('kept')) or 0) for v in places for t in real_searches(v)
              if str(t.get('source')).split(' ')[0] in ('youtube', 'dailymotion', 'archive'))
    return round(got / n, 1) if n and got else None


def measures(pdir, found=None):
    """The video's row of numbers (None where nothing was written yet)."""
    pdir = Path(pdir)
    found = read_project(pdir) if found is None else found
    fx = load_json(pdir / 'critic' / 'fixes.json', {}) or {}
    scores = [s.get('total') for s in fx.get('scores') or [] if isinstance(s, dict) and s.get('total') is not None]
    mins = _minutes(pdir)
    yours = [f for f in found if f['found_by'] == 'you']
    finds = load_json(pdir / 'broll' / 'finds.json', {}) or {}
    places = [v for v in finds.values() if isinstance(v, dict)]
    filled = [v for v in places if v.get('status') == 'strong']
    searches = sum(len(real_searches(v)) for v in places)
    first = sum(1 for v in filled if len(real_searches(v)) <= 1)
    must = sum(1 for f in found if f['stage'] == 'critic' and f.get('how_bad') == 'must')
    return {'project': pdir.name, 'test': int(is_test(pdir)), 'genre': genre_of(pdir),
            'minutes': round(mins, 1) if mins else None,
            'critic_first': scores[0] if scores else None, 'critic_last': scores[-1] if scores else None,
            'critic_rounds': len(scores) or None, 'must_fixes': must if fx else None, 'corrections': len(yours),
            'per_10_min': round(len(yours) / mins * 10, 1) if mins else None,
            'places': len(places) or None, 'places_filled': len(filled) if places else None,
            'filled_first_try': first if places else None, 'searches': searches if places else None,
            'searches_per_filled': round(searches / len(filled), 1) if filled else None,
            'downloads_per_clip': _downloads_per_clip(pdir, places), 'broll_minutes': None,   # (the time: no step writes it)
            'rules_given': None, 'rules_held': None, 'rules_broke': None, 'repeated': None}   # phase 2


# ---------------------------------------------------------------- keeping them (library.db)

COLS = ('key', 'project', 'test', 'found_by', 'stage', 'kind', 'how_bad', 'genre', 'subjects', 'item', 'beat', 'line',
        'at_s', 'source', 'query', 'what', 'fix', 'why', 'status', 'rule', 'round', 'made', 'detail', 'value')
MCOLS = ('project', 'test', 'genre', 'minutes', 'critic_first', 'critic_last', 'critic_rounds', 'must_fixes',
         'corrections', 'per_10_min', 'places', 'places_filled', 'filled_first_try', 'searches', 'searches_per_filled',
         'downloads_per_clip', 'broll_minutes', 'rules_given', 'rules_held', 'rules_broke', 'repeated')


def _val(v):
    """A column's value: a number or text (a list as its words), or nothing."""
    if v is None:
        return None
    if isinstance(v, bool):
        return int(v)
    return v if isinstance(v, (int, float, str)) else json.dumps(v, ensure_ascii=False)


def made_up(pdir):
    """EK-020: a test's or a demo's project: it lives in the computer's temporary folder."""
    return Path(tempfile.gettempdir()).resolve() in Path(pdir).resolve().parents


def forget(name):
    """`learn <name> --forget`: a made-up video's findings and measures taken out of the library (a copy of it is made
    first) -> how many findings. Never a video whose folder is in output/."""
    if (OUTPUT / name).exists():
        die(f'{name} is a real video (its folder is in output/): its findings stay')
    with library.connect() as con:
        n = con.execute('SELECT COUNT(*) FROM findings WHERE project = ?', (name,)).fetchone()[0]
        m = con.execute('SELECT COUNT(*) FROM progress WHERE project = ?', (name,)).fetchone()[0]
    if not n + m:
        die(f'no findings of a video called {name}')
    library.backup()
    with library.connect(write=True) as con:
        con.execute('DELETE FROM findings WHERE project = ?', (name,))
        con.execute('DELETE FROM progress WHERE project = ?', (name,))
    return n


def collect(pdir):
    """Read this video's files into the library's memory (again and again is safe: one row for each finding; a
    status he set (on purpose) stays). -> (findings, new ones). A test's video never reaches the owner's library."""
    pdir = Path(pdir)
    if made_up(pdir) and library.is_main():
        return 0, 0
    found = read_project(pdir)
    test, genre = int(is_test(pdir)), genre_of(pdir)
    now = datetime.datetime.now().isoformat(timespec='seconds')
    new = 0
    with library.connect(write=True) as con:
        for f in found:
            row = {**f, 'test': test, 'genre': genre, 'made': f.get('made') or now,
                   'subjects': f.get('subjects') or None}
            row = {k: _val(v) for k, v in row.items() if k in COLS}
            cur = con.execute('SELECT 1 FROM findings WHERE key = ?', (row['key'],)).fetchone()
            new += 0 if cur else 1
            con.execute(
                f'INSERT INTO findings ({", ".join(row)}) VALUES ({", ".join("?" * len(row))}) ON CONFLICT(key) DO '
                'UPDATE SET status = CASE WHEN findings.status = \'on purpose\' THEN findings.status ELSE '
                'excluded.status END, fix = COALESCE(excluded.fix, findings.fix), what = excluded.what, '
                'how_bad = COALESCE(excluded.how_bad, findings.how_bad), genre = COALESCE(excluded.genre, '
                'findings.genre), test = excluded.test, detail = excluded.detail, value = excluded.value', tuple(row.values()))
        now_there = {f['key'] for f in found}               # EK-035: a view he changed back since the last comparison counts no more
        for key, in con.execute("SELECT key FROM findings WHERE project = ? AND found_by = 'final edit' AND detail IS NOT NULL AND "
                                "status = 'open'", (pdir.name,)).fetchall():
            if key not in now_there:
                con.execute("UPDATE findings SET status = 'fixed' WHERE key = ?", (key,))
        try:                                           # 010 phase 4: each clip's story (events linked to its use)
            from . import usestory
            usestory.settle(con, pdir)
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            pass
        m = measures(pdir, found)
        con.execute(f'INSERT OR REPLACE INTO progress ({", ".join(MCOLS)}, made) VALUES ({", ".join("?" * (len(MCOLS) + 1))})',
                    tuple(m[k] for k in MCOLS) + (now,))
        try:                                           # 011 phase 2: the rules given to this video: held or broke, votes
            from . import rulefacts
            rulefacts.settle(con, pdir)
        except (sqlite3.Error, ValueError, KeyError, TypeError, OSError):
            pass
    return len(found), new


def collect_safe(pdir):
    """At the end of a step: never lets a damaged file or a locked database stop the step. Not in the tests (they never
    open the owner's library)."""
    if os.environ.get('EDITKARO_LIBRARY') == 'off' and library.is_main():
        return None
    try:
        return collect(pdir)
    except Exception:                                       # noqa: BLE001 (a step never fails for its memory)
        return None


# ---------------------------------------------------------------- showing them

def _rows(con, kind=None, person=None, project=None, by=None):
    where, args = [], []
    if kind:
        where.append('kind = ?')
        args.append(kind)
    if project:
        where.append('project = ?')
        args.append(project)
    if by:
        where.append('found_by = ?')
        args.append(by)
    if person:
        where.append('(LOWER(COALESCE(subjects, \'\')) LIKE ? OR LOWER(COALESCE(what, \'\')) LIKE ? OR '
                     'LOWER(COALESCE(query, \'\')) LIKE ? OR LOWER(COALESCE(fix, \'\')) LIKE ?)')
        args += [f'%{person.lower()}%'] * 4
    sql = 'SELECT * FROM findings' + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY made, id'
    con.row_factory = __import__('sqlite3').Row
    return [dict(r) for r in con.execute(sql, args)]


def report(kind=None, person=None, project=None, by=None, limit=25):
    """What was found, as text: by kind (how many, in how many videos), by who found it, then the latest."""
    with library.connect() as con:
        rows = _rows(con, kind, person, project, by)
    if not rows:
        return ('-> no findings kept yet' + (' for that' if (kind or person or project or by) else '')
                + ': python run.py learn <project> --findings reads a video\'s files in')
    vids = sorted({r['project'] for r in rows})
    lines = [f'-> {len(rows)} findings in {len(vids)} video(s)' + (f' ({", ".join(vids)})' if len(vids) <= 4 else '')]
    kinds = {}
    for r in rows:
        k = kinds.setdefault(r['kind'], {'n': 0, 'v': set(), 'open': 0})
        k['n'] += 1
        k['v'].add(r['project'])
        k['open'] += r['status'] == 'open'
    lines.append('   by kind (how many; in how many videos; still open):')
    for name, k in sorted(kinds.items(), key=lambda x: (-x[1]['n'], x[0])):
        lines.append(f'     {name:20} {k["n"]:4}   {len(k["v"])} video(s)   {k["open"]} open   ({KINDS.get(name, "")})')
    by_who = {}
    for r in rows:
        by_who[r['found_by']] = by_who.get(r['found_by'], 0) + 1
    lines.append('   found by: ' + ', '.join(f'{k} {v}' for k, v in sorted(by_who.items(), key=lambda x: -x[1])))
    marked = sorted({r['project'] for r in rows if r['test']})
    if marked:
        lines.append(f'   the test video ({", ".join(marked)}): kept, marked, and left out of any pattern until you say so')
    lines.append(f'   the latest {min(limit, len(rows))}:')
    for r in rows[-limit:]:
        at = f' @{r["at_s"]:.0f}s' if r.get('at_s') is not None else ''
        lines.append(f'     [{r["project"]}] {r["kind"]} ({r["found_by"]}, {r["stage"]}{at}, {r["status"]}): '
                     + _clip(r['what'] or r['fix'], 110))
    return '\n'.join(lines)


PROGRESS_HEAD = (('project', 'video', 14), ('critic_first', '1st score', 9), ('critic_last', 'last', 5),
                 ('must_fixes', 'musts', 5), ('corrections', 'asks', 5), ('per_10_min', '/10min', 6),
                 ('places', 'places', 6), ('places_filled', 'filled', 6), ('filled_first_try', '1st try', 7),
                 ('searches', 'searches', 8), ('searches_per_filled', 's/filled', 8), ('rules_given', 'rules', 5),
                 ('rules_held', 'held', 4), ('rules_broke', 'broke', 5), ('repeated', 'repeat', 6))


def progress_text():
    """`learn --progress`: one row per video."""
    with library.connect() as con:
        con.row_factory = __import__('sqlite3').Row
        rows = [dict(r) for r in con.execute('SELECT * FROM progress ORDER BY made, project')]
    if not rows:
        return '-> no video measured yet: python run.py learn <project> --findings reads a video\'s files in'
    head = '  '.join(f'{t:<{w}}' for _, t, w in PROGRESS_HEAD)
    out = ['-> the measures, video by video (- = not measured yet; the test video is marked *)', '   ' + head]
    for r in rows:
        cells = []
        for k, _, w in PROGRESS_HEAD:
            v = r.get(k)
            s = '-' if v is None else str(v)
            if k == 'project' and r.get('test'):
                s += '*'
            cells.append(f'{s[:w]:<{w}}')
        out.append('   ' + '  '.join(cells))
    out.append('   the critic\'s first score: the edit before any fix; asks: what you asked for or changed, per 10 minutes '
               'of video; 1st try: places filled with at most one search; rules: how many of your rules were given to that '
               'video, how many held and how many broke; repeat: mistakes of a rule\'s kind that came back (it should fall '
               'to 0).')
    return '\n'.join(out)
