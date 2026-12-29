"""1.5.0, the researcher (phase 3 of docs/plans/editor-that-understands.md): before the B-roll search, one helper per
few subjects (a character with the actor, a film, a person) thinks like the owner does: which films and shows give
the best footage of them, how much the video needs (lots of variety, one exact scene, or a brief introduction), and
where to find it: official videos, fan edits, scene packs and compilations, GIFs, pictures, with a web search for
what is newer than its own knowledge. Code then fetches what it found into the subject's pool, and every source in
the pool gets a map (each stretch: seconds, who, what, the mood, close or wide), kept in the asset library for every
later video: Gemini makes it when it is on (an internet source only, never the owner's recordings), else the judges
write it while they look through the source whole. The judges (now "selectors") see a subject's places together and
never pick the same stretch twice.

    python run.py broll <project> --research           the researchers' inputs: broll/research/research-NN.txt
       (Claude: editkaro-broll-researcher helpers, all at once -> broll/research/research-NN.json)
    python run.py broll <project> --research --check   check their answers
    python run.py broll <project>                      the search, now with the subjects' pools and their maps

Switches: settings or project.json "research": "quick" (the plain 1.2.0 search, no researchers: "quick B-roll");
"gemini": false ("no Gemini").
"""
import datetime
import hashlib
import json
import re
from pathlib import Path

from . import modes
from .common import film_of, fmt_ts, load_json, save_json, settings

PER_HELPER = 3                 # subjects in one researcher's input
LINKS_MAX = 8                  # links a researcher may give for one subject
SEARCHES_MAX = 4               # YouTube searches it may give for one subject
POOL_MAX = {'variety': 6, 'exact': 3, 'brief': 2}   # new sources fetched for one subject (the library's are extra)
LIBRARY_POOL_MAX = 8           # 2.1.0: sources the library first puts in a subject's pool (its best moments for the places)
LIBRARY_TITLES_MAX = 6         # EK-018: the library's own videos that name a place's film or person in their titles, for one subject
LIBRARY_MAX = 4                # sources from the library (mapped for an earlier video) joining a subject's pool
POOL_WHOLE_MAX_S = 600.0       # a pool source this long or shorter, not mapped yet, is shown whole to the judges
MAP_SHOWN = 2                  # stretches from the maps among an item's candidates
SNAP_S = 1.0                   # a map's times (Gemini's are about right) move to a shot's cut this close
NEEDS = ('variety', 'exact', 'brief')
MOODS = ('cute', 'funny', 'charming', 'aesthetic', 'romantic', 'glamour', 'cool', 'action', 'fight', 'sad', 'dark',
         'calm', 'other')
SHOTS = ('close', 'medium', 'wide')
SITES = ('youtube', 'dailymotion', 'archive')     # 2.1.0 (vision 012 phase 3): the video sites a subject may live on
LINK_KINDS = ('official', 'scene', 'fan_edit', 'compilation', 'bts', 'interview', 'gif', 'picture', 'other')
PLAYFUL = {'cute', 'funny', 'charming', 'aesthetic', 'romantic', 'glamour', 'cool', 'calm'}
GRIM = {'sad', 'dark'}
NOT_NAMES = {'the', 'and', 'man', 'woman', 'girl', 'boy', 'lady', 'king', 'queen', 'doctor', 'captain', 'mister',
             'miss', 'young', 'old', 'lord', 'prince', 'princess', 'agent', 'professor'}
STOP = {'the', 'and', 'with', 'from', 'that', 'this', 'into', 'over', 'his', 'her', 'their', 'them', 'they', 'when',
        'while', 'what', 'shot', 'clip', 'scene', 'film', 'show', 'video', 'any', 'one', 'two', 'about', 'only', 'very',
        'moment', 'moments', 'being', 'some', 'where', 'there', 'here', 'also', 'like', 'just', 'its', 'has', 'have'}
LIMITS = {'why': 200, 'what': 160, 'search': 80, 'gif_search': 60, 'look_for': 140, 'not_found': 400, 'notes': 400}


def rdir(pdir):
    return Path(pdir) / 'broll' / 'research'


def mode(pdir):
    """'deep' (the researchers), 'library' (EK-048: no researchers; what the library has, the search steps and newer footage stay) or
    'quick' (the 1.2.0 search alone): project.json "research", else your settings, the video's mode, the default."""
    m = str(modes.value(pdir, 'research', settings()) or 'deep').lower()
    return m if m in ('quick', 'library') else 'deep'


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', str(s or '').lower()).strip('-')[:40] or 'subject'


def _words(s):
    from .assets import _norm
    return [w for w in _norm(s).split() if len(w) >= 3 and w not in STOP]


def mentions(text, name):
    """A map's `who` (or a title) names someone: the whole name, or one of its telling words ("Hanuman" for "Veer
    Hanuman", "Dara" for "Dara Singh"; not "Doctor" or "Captain")."""
    from .assets import _norm, names_it
    if not text or not name:
        return False
    if names_it(text, name):
        return True
    have = set(_norm(text).split())
    return any(w in have for w in _norm(name).split() if len(w) >= 4 and w not in NOT_NAMES)


# ---------------------------------------------------------------- the subjects of a plan

def subject_of(item, film):
    """(key, show, names) of a B-roll item that wants footage: grouped by the actor (a character and the actor herself
    share one pool), else the character, else the film or the person. None for anything else."""
    from . import broll
    if not broll.wants_footage(item):
        return None
    ch, actor = broll.who_of(item)
    if ch or actor:
        show = f'{ch} ({actor})' if ch and actor else (ch or actor)
        names = [n for n in (ch, actor) if n]
        return slug(actor or ch), show, names
    title, year = broll._film_of(item, film)
    if not title:
        return None
    return slug(f'{title} {year or ""}'), f'{title} ({year})' if year else title, [title]


def _need_text(it):
    """2.1.0: the place's need as a line ('exact: Ram + Ravan, the war, in Ramayan (1987)'), '' when it has none yet."""
    from . import searchsteps
    nd = it.get('need')
    return searchsteps.need_line(nd) if isinstance(nd, dict) and not searchsteps.check_need(nd) else ''


def _item_line(it):
    kind = {'scene': 'an exact scene', 'vibe': 'a mood'}.get(it.get('clip_kind'), 'a clip')
    say = (it.get('anchor') or {}).get('say', '')
    until = (it.get('until') or {}).get('say')
    out = (f"{it['id']} at {fmt_ts(it.get('at', 0))}, {float(it.get('dur', 0)):.1f} s, {kind}: \"{it.get('what') or ''}\""
           + (f" | also ok: {it['also_ok']}" if it.get('also_ok') else '')
           + (f" | NEED: {_need_text(it)}" if _need_text(it) else '')
           + (f' | he says: "{say}"' + (f' ... "{until}"' if until else '') if say else ''))
    return out


def need_of(items):
    """'variety' (several moods, or many seconds), 'exact' (only exact scenes), or 'brief' (one short mood clip)."""
    moods = [it for it in items if it.get('clip_kind') != 'scene']
    mood_s = sum(float(it.get('dur', 0) or 0) for it in moods)
    if not moods:
        return 'exact'
    if len(moods) >= 2 or mood_s >= 10 or len(items) >= 3:
        return 'variety'
    return 'brief'


def subjects(pdir):
    """The subjects of the plan, in the order they first appear: [{'key', 'show', 'whos', 'names', 'films', 'items',
    'need'}]."""
    from . import broll
    pdir = Path(pdir)
    plan = load_json(pdir / 'plan.json', {}) or {}
    film = film_of(plan, load_json(pdir / 'project.json', {}))
    out = {}
    for it in sorted(plan.get('items') or [], key=lambda x: float(x.get('at', 0) or 0)):
        if it.get('dropped'):
            continue
        s = subject_of(it, film)
        if not s:
            continue
        key, show, names = s
        g = out.setdefault(key, {'key': key, 'show': show, 'whos': [], 'names': [], 'films': [], 'items': []})
        g['whos'] += [show] if show not in g['whos'] else []
        g['names'] += [n for n in names if n not in g['names']]
        t, y = broll._film_of(it, film)
        if t and (t, y) not in g['films']:
            g['films'].append((t, y))
        g['items'].append(it)
    for g in out.values():
        g['need'] = need_of(g['items'])
    return list(out.values())


# ---------------------------------------------------------------- maps (kept in the asset library)
# 010: a map lives in the library's database (library.py: a source's moments), no longer in map.json next to the
# source, so it stays when the source's files are deleted. `library --to-json` writes the map.json files again.

def load_map(aid):
    """{'version', 'by', 'made', 'stretches': [{a, b, who, what, mood, shot, bad}]}, or None."""
    from . import library
    m = library.load_map(aid)
    return m if m and m.get('stretches') else None


def mapped_whole(aid):
    """EK-024: this source has a map of its own (not only the words a same shot elsewhere lent it: sameshot.py)."""
    from .sameshot import borrowed
    m = load_map(aid)
    return bool(m) and not borrowed(m)


def _secs(v):
    """83.5, "83.5", "1:23.5" or "0:01:23" -> seconds (None when unreadable)."""
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or '').strip().rstrip('s')
    try:
        if ':' in s:
            t = 0.0
            for part in s.split(':'):
                t = t * 60 + float(part)
            return t
        return float(s)
    except ValueError:
        return None


def _shots(aid):
    """A source's shots (010: kept in the library, also when its frames.json is gone)."""
    from . import assets, library
    return library.shots(aid) if assets.asset(aid).get('folder') else []


def _snap(t, cuts):
    near = min(cuts, key=lambda c: abs(c - t)) if cuts else None
    return near if near is not None and abs(near - t) <= SNAP_S else t


def clean_stretches(aid, stretches, snap=False):
    """A map's stretches checked: times in the video, at least 0.3 s, in order; Gemini's times (snap) moved to the
    nearest shot cut; mood and shot from the fixed lists."""
    shots = _shots(aid)
    total = shots[-1][1] if shots else None
    cuts = sorted({round(x, 3) for s in shots for x in s})
    out = []
    for s in stretches or []:
        if not isinstance(s, dict):
            continue
        a, b = _secs(s.get('start', s.get('a'))), _secs(s.get('end', s.get('b')))
        if a is None or b is None:
            continue
        if snap and cuts:
            a, b = _snap(a, cuts), _snap(b, cuts)
        if total:
            a, b = max(0.0, min(a, total)), max(0.0, min(b, total))
        if b - a < 0.3:
            continue
        mood = str(s.get('mood') or '').lower()
        shot = str(s.get('shot') or '').lower()
        out.append({'a': round(a, 2), 'b': round(b, 2), 'who': ' '.join(str(s.get('who') or '').split())[:120],
                    'what': ' '.join(str(s.get('what') or '').split())[:160], 'mood': mood if mood in MOODS else 'other',
                    'shot': shot if shot in SHOTS else '', 'bad': ' '.join(str(s.get('bad') or '').split())[:120]})
    out.sort(key=lambda s: s['a'])
    return out


def save_map(aid, stretches, by, snap=False):
    """Keeps a source's map in the library (010: its database; a newer map keeps the old one, not as the latest)
    -> the number of stretches kept (0: nothing saved)."""
    from . import assets, library
    st = clean_stretches(aid, stretches, snap=snap)
    if not assets.asset(aid).get('folder') or not st:
        return 0
    library.save_map(aid, st, by, made=datetime.date.today().isoformat())
    return len(st)


def map_summary(m):
    from collections import Counter
    c = Counter(s['mood'] for s in m['stretches'])
    return f"mapped by {m.get('by')}, {len(m['stretches'])} stretches (" + ', '.join(f'{k} {v}' for k, v in c.most_common(5)) + ')'


def library_for(names, limit=LIBRARY_MAX, items=(), playful=True, films=()):
    """Asset ids of mapped sources in the library that show this subject (their map's `who` names it; EK-018: by
    libraryfirst.names_moment, so a shared first name counts only in the subject's own films), the ones whose
    maps fit this video's places best first (items: the subject's places; the focused test, 13 Dec 2026: ranked by
    how often they name the person, long compilations pushed out the one scene that had every moment), then the ones
    naming the subject most."""
    from . import assets, library, library_files as lf
    from .libraryfirst import names_moment
    got = []
    lib = assets.library()
    for aid, a in library.mapped():
        if not a.get('folder') or aid.startswith(('giphy:', 'tumblr:', 'klipy:', 'wikimedia:', 'tmdb:')):
            continue
        if not aid.startswith(('yt:', 'dm:', 'ia:')) and not (lib / a['folder']).is_dir():
            continue                               # (a link's video: its files are all there is)
        if aid.startswith(('yt:', 'dm:', 'ia:')) and not (lib / a['folder']).is_dir() and lf.skip_gone(aid):
            continue                               # 010 phase 2: a deleted YouTube source is fetched again when a place
                                                   # needs it (case D); not one the site said is gone
        m = load_map(aid)
        if not m:
            continue
        title = a.get('title') or ''
        n = sum(1 for s in m['stretches'] if any(names_moment(s.get('who'), x, title, films) for x in names))
        if not n:
            continue
        fit = sum(max((f for s in m['stretches'] if (f := _fit(it, title, s, names, playful)) is not None), default=0.0)
                  for it in items)
        got.append((round(fit, 2), n, aid))
    return [aid for fit, n, aid in sorted(got, reverse=True)[:limit]]


# ---------------------------------------------------------------- the researchers' inputs

def _video_lines(pdir):
    from .brief import plan_lines
    from .common import kind_line
    from . import lessons
    pdir = Path(pdir)
    pj = load_json(pdir / 'project.json', {}) or {}
    out = [kind_line(pdir)] + ([] if lessons.on() else lessons.lines(pdir, 'research'))
    v = (load_json(pdir / 'read' / 'reader.json', {}) or {}).get('video') or {}
    if v:
        out.append(f"THE VIDEO (the reader): {v.get('about', '')}. Mood: {v.get('mood', '')}. Tone: {v.get('tone', '')}.")
    if pj.get('wishes'):
        out.append('THE OWNER SAID (with his request; it comes first): ' + ' | '.join(f'"{w}"' for w in pj['wishes']))
    out += plan_lines(pdir)
    return out


def _tools_line(pdir):
    from . import assets, broll, gemini
    return ('TOOLS (code, after you): video search on ' + ', '.join(s.title() for s in broll.video_sites()) + ' (no keys; Dailymotion when YouTube gives too few, the Internet Archive for old films and serials) | GIFs on GIPHY (' + ('yes' if assets.key_list('giphy') else 'no key: give '
            'GIF page links yourself') + '), Tumblr (' + ('yes' if assets.key_list('tumblr') else 'no key')
            + ') and KLIPY (' + ('yes' if assets.key_list('klipy') else 'no key') + ') | Gemini maps of internet videos (' + ('on' if gemini.on(pdir) else 'off') +
            ') | links to YouTube, X posts, GIF and picture pages, other video pages: fetched by code')


def subject_block(g, pdir=None, cov=None, snap=None):
    out = [f"SUBJECT {g['key']}: {' / '.join(g['whos'])}",
           f"  NEEDS (code's guess; change it if you know better): {g['need']}: {len(g['items'])} place(s), "
           f"{sum(float(i.get('dur', 0) or 0) for i in g['items']):.0f} s, "
           f"{sum(1 for i in g['items'] if i.get('clip_kind') == 'scene')} exact scene(s)"]
    if g['films']:
        out.append('  FILMS AND SHOWS IN THE PLAN: ' + '; '.join(f'{t} ({y})' if y else t for t, y in g['films']))
    out += [f'  {_item_line(it)}' for it in g['items']]
    links = [(it['id'], u) for it in g['items'] for u in ([it['sources']] if isinstance(it.get('sources'), str)
                                                          else it.get('sources') or [])]
    if links:
        out.append("  HIS OWN LINKS (searched anyway; don't give these again): "
                   + ' | '.join(f'{i}: {u}' for i, u in links))
    from . import assets, libraryfirst
    if cov is not None and libraryfirst.on():         # 2.1.0 (010 phase 3): the library first: what it already has
        return out + libraryfirst.library_lines(pdir, g, cov, snap)
    from . import queries                              # 011 phase 5: searches that worked and the ones not to run again
    out += queries.researcher_lines(g['names'], Path(pdir).name if pdir else None)
    ix = assets.index()['assets']
    for aid in library_for(g['names'], films=[t for t, _ in g['films']]):
        a, m = ix.get(aid) or {}, load_map(aid)
        out.append(f"  ALREADY IN THE LIBRARY: \"{a.get('title') or aid}\" ({'official' if a.get('official') else 'not official'}, "
                   f"{fmt_ts(m['stretches'][-1]['b'])}): {map_summary(m)}")
    return out


def write_inputs(pdir, again=False):
    """broll/research/research-NN.txt, PER_HELPER subjects each -> [paths]. An input whose subjects haven't changed
    keeps its answer (again: every answer goes)."""
    from . import lessons, libraryfirst
    d = rdir(pdir)
    d.mkdir(parents=True, exist_ok=True)
    subs = subjects(pdir)
    snap, cov = None, None
    if libraryfirst.on():                      # 2.1.0 (010 phase 3): the library first
        libraryfirst.record_subjects(pdir)
        snap = libraryfirst.Snapshot(Path(pdir).name)
        cov = libraryfirst.cover(pdir, snap)
        libraryfirst.write_cover(pdir, snap, cov)
        subs = [g for g in subs if not cov[g['key']]['covered']]        # a person the library covers: no researcher
    else:
        libraryfirst.write_cover(pdir)         # (removes an old file)
    head = _video_lines(pdir) + [_tools_line(pdir)]
    groups = [subs[k:k + PER_HELPER] for k in range(0, len(subs), PER_HELPER)]
    paths = []
    for n, grp in enumerate(groups, 1):
        body = [f'EDITKARO RESEARCH {n} of {len(groups)}: {Path(pdir).name}'] + head + (lessons.lines(pdir, 'research', grp) if lessons.on() else []) + ['']
        for g in grp:
            body += subject_block(g, pdir, cov.get(g['key']) if cov else None, snap) + ['']
        body.append(f'WRITE: broll/research/research-{n:02d}.json')
        text = '\n'.join(body) + '\n'
        p, ans = d / f'research-{n:02d}.txt', d / f'research-{n:02d}.json'
        if again or not p.exists() or p.read_text(encoding='utf-8') != text:
            p.write_text(text, encoding='utf-8')
            ans.unlink(missing_ok=True)
        paths.append(p)
    for old in d.glob('research-*.*'):
        if old.suffix in ('.txt', '.json') and int(re.sub(r'\D', '', old.stem) or 0) > len(groups):
            old.unlink()
    return paths


# ---------------------------------------------------------------- the researchers' answers

def load(pdir):
    """{subject key: its answer} from every research-NN.json."""
    from . import libraryfirst
    out = {}
    for f in sorted(rdir(pdir).glob('research-*.json')):
        if f.name == libraryfirst.COVER_FILE and not libraryfirst.on():     # 2.1.0: "library_first": false = as before
            continue
        for s in (load_json(f, {}) or {}).get('subjects') or []:
            if isinstance(s, dict) and s.get('key'):
                out[s['key']] = s
    return out


def stamp(ans):
    return hashlib.md5(json.dumps(ans, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:10]


def _str_list(x):
    return [x] if isinstance(x, str) else x if isinstance(x, list) else None


def check(pdir, quiet=False):
    """-> (problems, notes). Every subject answered; links real (no search page), not too many; the items its own."""
    from . import assets
    from .brief import JARGON
    problems, notes = [], []
    subs = {g['key']: g for g in subjects(pdir)}
    seen = set()
    files = sorted(rdir(pdir).glob('research-*.txt'))
    for f in files:
        ans = f.with_suffix('.json')
        if not ans.exists():
            problems.append(f'{ans.name} is missing (one editkaro-broll-researcher helper for {f.name})')
            continue
        try:
            d = json.loads(ans.read_text(encoding='utf-8'))
        except ValueError as e:
            problems.append(f'{ans.name}: not valid JSON ({e})')
            continue
        for s in d.get('subjects') or []:
            key = s.get('key')
            g = subs.get(key)
            if not g:
                problems.append(f'{ans.name}: subject "{key}" is not in the plan (the keys: {", ".join(subs)})')
                continue
            seen.add(key)
            ids = {it['id'] for it in g['items']}
            if s.get('need') not in NEEDS:
                problems.append(f'{key}: "need" is {s.get("need")!r}; one of {", ".join(NEEDS)}')
            if str(s.get('site') or '').lower() not in ('', *SITES):       # 2.1.0: where most of its footage lives
                problems.append(f'{key}: "site" is {s.get("site")!r}; one of {", ".join(SITES)} (or leave it out)')
            links = s.get('links') or []
            if len(links) > LINKS_MAX:
                problems.append(f'{key}: {len(links)} links; at most {LINKS_MAX} (the best ones)')
            for ln in links:
                url = str((ln or {}).get('url') or '')
                if not re.match(r'^https?://', url):
                    problems.append(f'{key}: a link is not a web address: {url[:80]!r}')
                    continue
                if re.search(r'youtube\.com/(results|@|c/|channel/|user/)|/search\?|google\.[a-z.]+/search', url):
                    problems.append(f'{key}: {url[:80]} is a search or channel page; give the video itself')
                if ln.get('kind') not in LINK_KINDS:
                    problems.append(f'{key}: link kind {ln.get("kind")!r}; one of {", ".join(LINK_KINDS)}')
                bad = [i for i in _str_list(ln.get('for') or []) or [] if i not in ids]
                if bad:
                    problems.append(f'{key}: a link is "for" {", ".join(map(str, bad))}, not places of this subject')
                if assets.link_kind(url)[0] == 'youtube' and ln.get('kind') == 'picture':
                    notes.append(f'{key}: a YouTube link marked "picture": it is fetched as a video')
            qs = _str_list(s.get('searches') or [])
            if qs is None or len(qs) > SEARCHES_MAX:
                problems.append(f'{key}: "searches" is a list of at most {SEARCHES_MAX} phrases')
            for q in qs or []:
                if len(str(q)) > LIMITS['search']:
                    problems.append(f'{key}: the search "{str(q)[:40]}..." is longer than {LIMITS["search"]} letters')
            for iid, x in (s.get('items') or {}).items():
                if iid not in ids:
                    problems.append(f'{key}: item {iid} is not a place of this subject ({", ".join(sorted(ids))})')
                    continue
                fs = _str_list(x.get('fan_search') or [])
                if fs is None or len(fs) > 2 or any(len(str(q)) > LIMITS['search'] for q in fs):
                    problems.append(f'{key} {iid}: "fan_search" is 1-2 phrases of at most {LIMITS["search"]} letters')
                if x.get('gif_search') and len(str(x['gif_search'])) > LIMITS['gif_search']:
                    problems.append(f'{key} {iid}: "gif_search" is at most {LIMITS["gif_search"]} letters')
                if x.get('need') is not None:           # 2.1.0: the place's need, sharpened (who, doing what, where)
                    from .searchsteps import KINDS
                    nd = x['need']
                    if not isinstance(nd, dict) or (nd.get('kind') not in (None, *KINDS)) or \
                            not isinstance(nd.get('must', []), list) or len(nd.get('must') or []) > 4:
                        problems.append(f'{key} {iid}: "need" is {{"kind": exact|intro|mood, "must": [up to 4 names], '
                                        '"doing", "in", "nice", "free"}')
                lf = _str_list(x.get('look_for') or [])
                if lf is None or len(lf) > 3 or any(len(str(q)) > LIMITS['look_for'] for q in lf):
                    problems.append(f'{key} {iid}: "look_for" is 1-3 descriptions of at most {LIMITS["look_for"]} letters')
            for w in s.get('works') or []:
                if not isinstance(w, dict) or not w.get('title'):
                    problems.append(f'{key}: each of "works" is {{"title", "year", "why"}}')
                elif len(str(w.get('why') or '')) > LIMITS['why']:
                    problems.append(f'{key}: the "why" of {w["title"]} is longer than {LIMITS["why"]} letters')
            for k in ('not_found', 'notes'):
                if len(str(s.get(k) or '')) > LIMITS[k]:
                    problems.append(f'{key}: "{k}" is longer than {LIMITS[k]} letters')
            text = json.dumps(s, ensure_ascii=False).lower()
            for j in JARGON:
                if re.search(r'\b' + re.escape(j) + r'\b', text):
                    notes.append(f'{key}: "{j}" is an editor\'s word; the owner reads "not_found" in his to-do list')
                    break
    from . import libraryfirst
    seen |= libraryfirst.skipped_keys(pdir) if libraryfirst.on() else set()   # (no researcher: the library covers it)
    for key in subs:
        if key not in seen and files:
            problems.append(f'subject {key} has no answer (its input names it; its helper must write it)')
    if not quiet:
        for p in problems:
            print(f'PROBLEM: {p}')
        for n in notes:
            print(f'NOTE: {n}')
        if not problems:
            print(f'-> the research is fine: {len(seen)} subject(s). Next: python run.py broll {Path(pdir).name}')
    return problems, notes


LINK_CHECK_AT_ONCE = 4        # 2.1.0 (vision 009): links looked at together right after --research --check
LONG_S = 3600                 # a link this long (or longer) is named: a big download for its small copy
KIND_LONG_S = {'scene': 1200, 'fan_edit': 1800, 'gif': 300}   # ... or this long for its kind (a "scene" of 3 hours)
GONE_CODES = (404, 410)       # a page link's own words for "gone"


def _hm(sec):
    sec = int(round(sec))
    return f'{sec // 3600} h {sec % 3600 // 60} min' if sec >= 3600 else f'{sec // 60} min'


def check_links(pdir, quiet=False):
    """2.1.0 (vision 009, idea 4): every link of the researchers' answers looked at once, LINK_CHECK_AT_ONCE at a time,
    nothing downloaded: a video site's page (title, channel, length, height: kept in the library, so the search asks no
    more), any other link one plain request. Dead (the site's own words: removed, private, unavailable, a page's 404):
    dropped from its subject's links (kept under "dropped_links" with why) and marked gone in the library. A network
    error is never dead. Long (an hour or more, or long for its kind): kept, and named. A link the library knows already
    is not asked again. -> the lines to show (also printed). settings "check_links": false: nothing (as before)."""
    import time
    from . import assets, downloads, library_files as lf, youtube
    if not settings().get('check_links', True):
        return []
    files = [f for f in sorted(rdir(pdir).glob('research-*.json'))]
    answers = {f: load_json(f, {}) or {} for f in files}
    urls = {}
    for d in answers.values():
        for s in d.get('subjects') or []:
            for ln in s.get('links') or []:
                url = str((ln or {}).get('url') or '')
                if re.match(r'^https?://', url):
                    urls.setdefault(url, ln.get('kind'))
    if not urls:
        return []
    verdict, jobs, info_of = {}, [], {}             # url -> ('dead', why) | ('ok', record) ; the jobs to run
    for url in urls:
        kind, key = assets.link_kind(url)
        if kind in ('youtube', 'dailymotion', 'archive'):
            site = assets.SITE_NAMES[kind]
            aid = f'{site}:{key}'
            st, why, _checked, _rep = lf.status(aid)
            if st == 'gone' and lf.skip_gone(aid):
                verdict[url] = ('dead', why or 'gone')
                continue
            rec = assets.asset(aid)
            if rec.get('title') and rec.get('height') and rec.get('duration'):
                verdict[url] = ('ok', rec)
                continue
            j = downloads.job(assets.video_info, site, key)
            info_of[url] = (j['key'], aid, kind, site, key)
            jobs.append(j)
        elif kind in ('picture', 'video'):
            continue                                # (a picture is fetched by itself; another page's video by yt-dlp later)
        else:                                       # GIPHY, a GIF page, a post on X, a GIF's own file
            j = downloads.job(assets.page_status, url)
            info_of[url] = (j['key'], None, kind, None, None)
            jobs.append(j)
    t0, m = time.monotonic(), youtube.mark()
    got = downloads.fetch_many(jobs, LINK_CHECK_AT_ONCE, quiet=quiet, keep=False) if jobs else {}
    for url, (k, aid, kind, site, key) in info_of.items():
        res = got.get(k)
        if aid is None:                             # a page: its status code
            if res in GONE_CODES:
                verdict[url] = ('dead', f'the page answered {res}')
            continue
        if res is None:
            continue
        if res.get('title') is not None:
            rec = assets.remember(aid, source=kind, url=assets.source_url(site, key), title=res['title'],
                                  channel=res['channel'], height=res['height'],
                                  **({'duration': res['duration']} if res.get('duration') else {}))
            lf.mark_ok(aid)
            verdict[url] = ('ok', rec)
            continue
        why_kind, why = lf.classify(res.get('error') or '')
        if why_kind == 'gone':
            assets.remember(aid, source=kind, url=assets.source_url(site, key))
            lf.mark_gone(aid, why)
            verdict[url] = ('dead', why)
    lines, dropped, long_ = [], 0, 0
    for f, d in answers.items():
        changed = False
        for s in d.get('subjects') or []:
            keep = []
            for ln in s.get('links') or []:
                url = str((ln or {}).get('url') or '')
                v = verdict.get(url)
                if v and v[0] == 'dead':
                    s.setdefault('dropped_links', []).append({**ln, 'why': v[1]})
                    lines.append(f"dropped: {url} ({v[1]}) [{s.get('key')}]")
                    dropped += 1
                    changed = True
                    continue
                keep.append(ln)
                rec = v[1] if v else {}
                dur = rec.get('duration') if isinstance(rec, dict) else None
                if isinstance(dur, (int, float)):
                    limit = KIND_LONG_S.get(ln.get('kind'))
                    title = rec.get('title') or url
                    if dur >= LONG_S:
                        lines.append(f'long: {title[:70]} ({_hm(dur)}): a big download for its small copy '
                                     f"[{s.get('key')}]")
                        long_ += 1
                    elif limit and dur >= limit:
                        lines.append(f"long for a {ln.get('kind')}: {title[:70]} ({_hm(dur)}): is it the right link? "
                                     f"[{s.get('key')}]")
                        long_ += 1
            if changed:
                s['links'] = keep
        if changed:
            save_json(f, d)
    head = (f'-> links: {len(urls)} looked at ({len(jobs)} asked, {LINK_CHECK_AT_ONCE} at a time, '
            f'{time.monotonic() - t0:.0f} s): {dropped} dropped, {long_} long')
    if youtube.since(m):                            # EK-017: kept, never dropped: the search looks at them itself
        head += f'; {len(youtube.since(m))} not looked at (YouTube refuses for now): kept, the search looks at them'
    if not quiet:
        print(head, flush=True)
        for ln in lines:
            print('   NOTE ' + ln, flush=True)
    return [head] + lines


def extras(pdir):
    """{item id: {'subject', 'stamp', 'fan_search', 'gif_search', 'look_for'}} from the researchers' answers."""
    out = {}
    answers = load(pdir)
    for g in subjects(pdir):
        ans = answers.get(g['key'])
        if not ans:
            continue
        st = stamp(ans)
        for it in g['items']:
            x = (ans.get('items') or {}).get(it['id']) or {}
            out[it['id']] = {'subject': g['key'], 'stamp': st,
                             'fan_search': _str_list(x.get('fan_search')) or None,
                             'gif_search': x.get('gif_search') or None,
                             'look_for': _str_list(x.get('look_for')) or [],
                             'need': x.get('need') if isinstance(x.get('need'), dict) else None,
                             'site': str(ans.get('site') or '').lower() if str(ans.get('site') or '').lower() in SITES else None}
    return out


# ---------------------------------------------------------------- the pool of a subject

def library_source(aid):
    """A library source as a search source ({'asset', 'title', 'official', 'fp', 'video'}), or None. Never marked as
    the owner's link, even when he gave it for an earlier video: his link counts for the video he gave it for (the
    focused test, 13 Dec 2026: a link of one video came back labelled as his in the next)."""
    from . import assets, gemini, moments
    a = assets.asset(aid)
    video = gemini.video_file(aid)
    if not video and assets.site_of(aid)[0] and a.get('folder'):
        video = assets.search_copy(aid[3:], assets.site_of(aid)[0])      # 010 phase 2: the 360p copy was deleted: fetched again (cases C, D)
    if not video or not a.get('folder'):
        return None
    fp = moments.fingerprint(video, assets.library() / a['folder'])
    if fp is None:
        return None
    return {'asset': aid, 'title': a.get('title') or aid, 'official': bool(a.get('official')), 'fp': fp,
            'video': str(video), 'found': True, 'library': True}


def _prefetch_pool(ids, urls):
    """2.1.0 (vision 009): what gather() is about to download, a few at a time (downloads.py): the 360p copies of
    library sources whose copy was deleted, and the first links (the ones it always tries: each gives at most one
    source, so the cap is never reached before them). The loops then find them ready."""
    from . import assets, downloads, gemini
    jobs = []
    for aid in ids:
        site, vid = assets.site_of(aid)
        if site and not gemini.video_file(aid) and assets.asset(aid).get('folder'):
            jobs.append(downloads.job(assets.search_copy, aid[3:], site, group=aid))
    jobs += assets.link_jobs(urls)
    downloads.prefetch(jobs)


def pool_links(ans):
    """The researcher's links for a subject, the ones for a place first."""
    return sorted(ans.get('links') or [], key=lambda ln: not (ln or {}).get('for'))


def pool_cap(g, ans):
    """How many new sources one subject gets."""
    return POOL_MAX.get(ans.get('need') or g['need'], 4)


def first_links(g, ans):
    """The addresses gather() always tries: each gives at most one source, so the cap is never reached before them."""
    return [ln['url'] for ln in pool_links(ans)[:min(pool_cap(g, ans), LINKS_MAX)]]


def gather(pdir, g, ans, film, notes, quiet=False, snap=None):
    """The pool of one subject -> (videos, pictures): the library's mapped sources first, then the researcher's links,
    then its YouTube searches (fan edits, scene packs, compilations), at most POOL_MAX new ones. EK-018: a low-quality
    library source comes after the good ones; last, the library's own videos that name a place's film or person in
    their titles ('by_title', 'for' those places; LIBRARY_TITLES_MAX): searched by picture and seen by the judge, never
    sent to Gemini."""
    from . import assets, broll, fresh
    videos, pictures, seen = [], [], set()
    here = [it['id'] for it in g['items']]
    places = [{**it, 'look_for': list(it.get('look_for') or []) +
               (_str_list(((ans.get('items') or {}).get(it['id']) or {}).get('look_for')) or [])} for it in g['items']]
    from . import libraryfirst
    ids, titled = [], {}
    if libraryfirst.on():                       # 2.1.0 (010 phase 3): the library's best moments for these places first
        snap = snap or libraryfirst.Snapshot(Path(pdir).name)
        names, films = snap.names_for(g)
        taken, light = set(), playful(pdir)
        for it in sorted(places, key=lambda x: float(x.get('at', 0) or 0)):
            top, _gone = snap.rank(it, names, films, light, taken, rivals=snap.rivals(g))
            ids += list(dict.fromkeys(c['asset'] for c in top if c['asset'] not in ids))       # (two moments of one video: once)
            best, _low = libraryfirst.best_and_low(snap, it, top)
            if best:
                taken.add((best['asset'], best['a']))
            else:
                named = snap.low_link(it, names, films) if not _low else None         # EK-024: his low link of this person
                for t in snap.by_title(it, names, films) + ([named] if named else []):
                    titled.setdefault(t['asset'], []).append(it['id'])
        ids = sorted(ids, key=lambda a: bool(snap.is_low(a)))[:LIBRARY_POOL_MAX]
    if not ans.get('library_first'):
        ids += [a for a in library_for(g['names'], items=places, playful=playful(pdir), films=[t for t, _ in g['films']])
                if a not in ids]
    cap, links = pool_cap(g, ans), pool_links(ans)
    _prefetch_pool(ids, first_links(g, ans))
    for aid in ids:
        src = library_source(aid)
        if src:
            videos.append(src)
            seen.add(aid)
    newer = fresh.pool(pdir, here, film, seen, quiet)           # EK-024: newer (and clearer) official videos, for their places
    videos += newer
    seen |= {v['asset'] for v in newer}
    new, covered = 0, set()
    for ln in links[:LINKS_MAX]:
        places = set(_str_list(ln.get('for')) or [])
        if new >= cap and (not places or places <= covered):    # past the cap: only for a place that has nothing yet
            continue
        got_v, got_p = assets.given_sources([ln['url']], notes, found=True)
        for v in got_v:
            if v['asset'] not in seen:
                videos.append({**v, 'found': True, 'for': sorted(places), 'kind': ln.get('kind')})
                seen.add(v['asset'])
                new += 1
                covered |= places
        pictures += [{**p, 'for': sorted(places)} for p in got_p]
    qs = [q for q in _str_list(ans.get('searches') or []) or [] if q][:SEARCHES_MAX]
    if qs and new < cap:
        bare = {a[3:] for a in seen if a.startswith('yt:')}
        more = broll._video_sources(qs, film, notes, per_query=broll.FAN_PER_QUERY,
                                    names=[(n, None) for n in g['names']], fan=True, seen=bare)
        for v in more:
            if new >= cap:
                break
            if v['asset'] not in seen:
                videos.append({**v, 'found': True, 'for': []})
                seen.add(v['asset'])
                new += 1
    for aid in sorted((a for a in titled if a not in seen), key=lambda a: -len(titled[a]))[:LIBRARY_TITLES_MAX]:
        src = library_source(aid)
        if src:
            videos.append({**src, 'by_title': True, 'for': titled[aid]})
            seen.add(aid)
    if libraryfirst.on():
        libraryfirst.tag_sources(g, [v['asset'] for v in videos])
    if not quiet:
        print(f"   {g['key']}: {len(videos)} source(s) in its pool ({len(videos) - new - len(newer)} from the library), "
              f'{len(pictures)} picture(s)', flush=True)
    return videos, pictures


GEMINI_AT_ONCE = 3      # maps asked of Gemini at the same time (each takes a minute or more; a key at its limit hands on)


def map_pool(pdir, g, pool, quiet=False):
    """Gemini's maps of the pool's internet sources not mapped yet (when Gemini is on; a few at once) -> {asset: why
    not}: the ones still without a map (the judges map those from their whole sheets)."""
    from concurrent.futures import ThreadPoolExecutor
    from . import gemini
    left, todo = {}, []
    use = gemini.on(pdir)
    for src in pool:
        aid = src['asset']
        if mapped_whole(aid):
            continue
        if src.get('by_title'):                   # EK-018: only its title says it fits: no minutes of Gemini for that
            left[aid] = 'named by its title'
            continue
        if not use:
            left[aid] = 'Gemini is off'
            continue
        ok, why = gemini.allowed(aid)
        if not ok:
            left[aid] = why
            continue
        todo.append(src)

    def one(src):
        shots = (src.get('fp') or {}).get('shots') or []
        try:
            info = {}
            st = gemini.map_source(src['asset'], g['names'], MOODS, SHOTS, dur=shots[-1][1] if shots else None, info=info)
            return src, save_map(src['asset'], st, f"gemini {info.get('model') or gemini.model()}", snap=True), None
        except Exception as e:                    # Gemini's refusal, or anything else: the judges map it instead
            return src, 0, e

    with ThreadPoolExecutor(max_workers=max(1, min(GEMINI_AT_ONCE, len(todo)))) as ex:
        for src, n, err in ex.map(one, todo):
            aid = src['asset']
            if err is not None:
                left[aid] = f'Gemini: {err}'
                if not quiet:
                    print(f"   ! Gemini could not map {src.get('title', aid)[:50]} ({err}): the judges look through it",
                          flush=True)
                continue
            if not quiet:
                print(f"   map by Gemini: {src.get('title', aid)[:60]}: {n} stretches", flush=True)
            if not n:
                left[aid] = 'its map was empty'
    return left


def source_length(src):
    shots = (src.get('fp') or {}).get('shots') or []
    return float(shots[-1][1]) if shots else 0.0


def _score(item, s, playful, names=()):
    """How well a map's stretch fits a place: the words of what it shows (the names and the film's title don't count:
    every stretch of the subject has them, and "Dark ..." in a title is no mood), a light mood under a playful video,
    a close-up; None when it can't fit."""
    own = set(_words(' '.join(list(names) + [str((item.get('subject') or {}).get('title') or '')])))
    want = set(_words(' '.join([item.get('what') or '', item.get('also_ok') or ''] + list(item.get('look_for') or [])))) - own
    have = set(_words(' '.join([s.get('what') or '', s.get('mood') or '']))) - own
    sc = len(want & have)
    if item.get('clip_kind') == 'scene':
        return sc if sc else None
    if s['mood'] in GRIM and playful and not (want & {'sad', 'dark', 'cry', 'crying', 'death', 'dies', 'kills', 'fight'}):
        return None
    return sc + (1.5 if playful and s['mood'] in PLAYFUL else 0.0) + (0.5 if s.get('shot') == 'close' else 0.0)


def fits_source(item, title, s=None):
    """A place about a character in a film takes stretches of that film or that character: the source's title names
    the film or the character, or the stretch names the character. A person's place takes any of their sources (the
    focused test, 13 Dec 2026: a character's place in a film was offered the actress's music video)."""
    from .broll import who_of
    subj = item.get('subject') or {}
    if subj.get('type') not in ('referenced_film', 'reviewed_film'):
        return True
    char, _ = who_of(item)
    tags = [x for x in (subj.get('title'), char) if x]
    if not tags or any(mentions(title, x) for x in tags):
        return True
    return bool(char and s and mentions(s.get('who'), char))


def _fit(item, title, s, names, playful):
    """A map stretch's score for a place, or None when it can't go there."""
    if s.get('bad') or not fits_source(item, title, s):
        return None
    named = any(mentions(s.get('who'), x) for x in names)
    if not named and item.get('clip_kind') != 'scene':         # a mood: the person must be in it
        return None
    sc = _score(item, s, playful, names)
    if sc is None or (not named and sc < 2):                   # a scene without them (the fire over the Earth):
        return None                                            # only on a strong match of its words
    return sc - (0 if named else 0.5)


def map_candidates(item, pool, names, playful=True, taken=None, n=MAP_SHOWN, adjust=None):
    """Stretches from the pool's maps that show this subject and fit this place: [candidate] (their note in 'mapped'),
    best first; a stretch already offered to another place of the subject (taken) comes after the fresh ones. An exact
    scene may also get a stretch that doesn't name them, when two or more of its words match. 2.1.0 (library first):
    adjust(asset, stretch, item) -> (points, note) or (None, why): the library's own ranking (words, used before,
    looked at before, gone) laid over the fit; the note goes to the judge. EK-018: a stretch of a low-quality library
    source ('low': why; adjust.low) comes after all the others, one of them past the first n. EK-023: one that is surely
    from another franchise (adjust.far) comes after the rest."""
    dur = float(item.get('dur', 3.0) or 3.0)
    taken = taken if taken is not None else set()
    found, notes, by_meaning = [], {}, set()
    for src in pool:
        m = load_map(src['asset'])
        for s in (m or {}).get('stretches') or []:
            sc = _fit(item, src.get('title') or '', s, names, playful)
            alone = sc is None and bool(adjust) and src.get('library') and hasattr(adjust, 'alone') and \
                adjust.alone(src['asset'], s, item)
            if alone:
                sc = 1.0                                  # 010 phase 5: an exact scene found by its meaning alone
            if sc is None:
                continue
            key = (src['asset'], s['a'])
            if alone:
                by_meaning.add(key)
            if adjust and src.get('library'):
                pts, note = adjust(src['asset'], s, item)
                if pts is None:
                    continue
                sc, notes[key] = sc + pts, note
            found.append((sc - (1.0 if key in taken else 0.0), src, s, key))
    found.sort(key=lambda x: -x[0])
    far = getattr(adjust, 'far', None) or (lambda aid, item: False)
    if adjust and hasattr(adjust, 'meaning'):         # 010 phase 5: the library's moments also by their meaning
        from .libraryfirst import join_meaning
        cos = {f[3]: adjust.meaning(f[1]['asset'], f[2], item) if f[1].get('library') else None for f in found}
        found = join_meaning(found, lambda f: cos[f[3]], lambda f: f[0])
        for key, c in cos.items():
            if c is not None:
                notes[key] = '; '.join(x for x in (notes.get(key), f'meaning {c:.2f}' +
                                                   (' (by meaning alone)' if key in by_meaning else '')) if x)
    found.sort(key=lambda f: bool(f[1].get('library')) and far(f[1]['asset'], item))    # EK-023: another franchise's last
    is_low = getattr(adjust, 'low', None) or (lambda aid: '')
    low = {f[3]: why for f in found if f[1].get('library') and not f[1].get('given') and (why := is_low(f[1]['asset']))}
    out = []
    for sc, src, s, key in [f for f in found if f[3] not in low][:n] + [f for f in found if f[3] in low][:1]:
        a = s['a']
        b = min(s['b'], a + dur) if s['b'] - a >= dur else s['b']
        taken.add(key)
        out.append({'asset': src['asset'], 'title': src.get('title'), 'official': bool(src.get('official')),
                    'video': src['video'], 'in': round(a, 3), 'out': round(b, 3), 'shot': [s['a'], s['b']], 'at': a,
                    'score': round(sc, 2), 'z': 0.0, 'found': True,
                    'mapped': f"{s['what']} ({s['mood']}{', ' + s['shot'] if s.get('shot') else ''}; who: {s['who']})"
                              + (f"; from your library: {notes[key]}" if notes.get(key) else ''),
                    **({'given': True} if src.get('given') else {}), **({'library': True} if src.get('library') else {}),
                    **({'low': low[key]} if key in low else {})})
    return out


def playful(pdir):
    """The video's mood is light (playful, funny ...): a sad or dark stretch never goes under a mood place."""
    v = (load_json(Path(pdir) / 'read' / 'reader.json', {}) or {}).get('video') or {}
    b = load_json(Path(pdir) / 'brief.json', {}) or {}
    mood = str(b.get('mood') or v.get('mood') or '').lower()
    return not mood or mood in ('funny', 'playful', 'hype', 'inspiring', 'calm', 'informative')


def save_judge_maps(pdir, finds, judged):
    """The maps the judges wrote of the whole sources they looked through ("maps" in judge-NN.json) -> how many kept.
    A W-number is found among the candidates."""
    by_w = {}
    for f in finds.values():
        for c in (f or {}).get('candidates') or []:
            if c.get('whole'):
                by_w[c['c']] = c['asset']
    kept = 0
    for d in judged:
        for m in d.get('maps') or []:
            ref = str((m or {}).get('source') or (m or {}).get('asset') or '')
            aid = by_w.get(ref, ref)
            if aid and (m.get('stretches') or []) and save_map(aid, m['stretches'], 'claude'):
                kept += 1
    return kept


def report_line(pdir):
    """One line for the search's end: how many subjects, sources and maps."""
    pools = {k: v for k, v in (load_json(rdir(pdir) / 'pools.json', {}) or {}).items() if k != '_w'}
    n_src = sum(len(v.get('videos') or []) for v in pools.values())
    mapped = sum(1 for v in pools.values() for a in v.get('videos') or [] if load_map(a))
    return f'-> research: {len(pools)} subject(s), {n_src} source(s) in their pools, {mapped} mapped'
