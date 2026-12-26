"""EK-024: his own links keep the name he gave them for. A post on X or a video link often says nothing about who is in it, so
the library could not find it for that character in the next video.

    python run.py library --who <source> "Hanuman (Dara Singh) in Ramayan (1987)" [--file <the video>]     by hand
    python run.py library --who <source> none                                                               take it off

Where a name comes from, by itself, at every search: the reference's "for" (project.json), and the subject of the place the
link stands in (plan.json, his answer in the storyboard). It is kept with the source (`given_for`) and as its labels
(source_subjects, by 'link'), it stands behind its title when the library looks for a person or a film, and a link nobody
mapped yet is shown to the judge whole.
"""
import json
import re
import shutil
from pathlib import Path

KEPT = 6             # names kept for one link


def said(rec):
    """The names a link was given for, in words: "Hanuman (Dara Singh) in Ramayan (1987)", or ''."""
    out = []
    for g in (rec or {}).get('given_for') or []:
        text = ' in '.join(x for x in (g.get('who'), g.get('film')) if x)
        if text and text not in out:
            out.append(text)
    return '; '.join(out[:3])


def known_title(title, rec):
    """The title the library looks for names in: the source's own, with the names his link was given for."""
    names = said(rec)
    return title or '' if not names else f'{title} ({names})' if title else f'your link: {names}'


def parse(text):
    """'Hanuman (Dara Singh) in Ramayan (1987)' -> ('Hanuman (Dara Singh)', 'Ramayan (1987)'); either may be missing."""
    text = ' '.join(str(text or '').split())
    m = re.match(r'^(?P<who>.*?)(?:^|\s+)in\s+(?P<film>.+)$', text)
    return (m['who'].strip() or None, m['film'].strip()) if m else (text or None, None)


def _ids(con, who, film):
    """[(subject id, kind, name)] of a link's names. A film the library does not know is only kept with its year."""
    from .broll import who_of
    from .librarytree import Tree
    from .libraryfirst import _slug
    out = []
    ch, actor = who_of({'subject': {'type': 'referenced_film' if film else 'person', 'who': who, 'title': film}}) if who else (None, None)
    for kind, name in (('character', ch), ('person', actor)):
        if name:
            out.append((f'{kind}:{_slug(name)}', kind, name))
    if film:
        m = re.fullmatch(r'(.+?)\s*\((\d{4})\)', film)
        tree = Tree(con)
        sid = tree.find_title(m[1], int(m[2])) if m else tree.find_title(film)
        if sid or m:
            out.append((sid or f'film:{_slug(film)}', 'film', tree.names.get(sid, film)))
    return out


def keep(aid, who, film, project=None, item=None):
    """One link's name kept -> True when it is new. A link the library does not hold is left alone."""
    from . import library
    from .libraryfirst import _upsert_subject
    if not (who or film):
        return False
    with library.connect(write=True) as con:
        rec = library._record(con, aid)
        if rec is None:
            return False
        have = rec.get('given_for') or []
        new = {'who': who, 'film': film}
        if any({k: g.get(k) for k in new} == new for g in have):
            return False
        rec['given_for'] = ([{**new, **({'project': project} if project else {}), **({'item': item} if item else {})}] + have)[:KEPT]
        library._put(con, aid, rec)
        for sid, kind, name in _ids(con, who, film):
            _upsert_subject(con, sid, kind, name)
            con.execute('INSERT OR IGNORE INTO source_subjects (source, subject, by, why) VALUES (?, ?, ?, ?)',
                        (aid, sid, 'link', 'your link'))
    return True


def sources_of(url):
    """The library ids a link may have: the video, and the pictures of a post."""
    from . import assets, library
    kind, key = assets.link_kind(url)
    site = assets.SITE_NAMES.get(kind) or (kind if kind in ('x', 'giphy') else None)
    with library.connect() as con:
        if site:
            aid = f'{site}:{key}'
            return [r[0] for r in con.execute('SELECT id FROM sources WHERE id = ? OR id LIKE ?', (aid, aid + ':%'))]
        return [r[0] for r in con.execute('SELECT id FROM sources WHERE url = ?', (url,))]


def keep_all(pdir, items, project):
    """Every link of this video with the name it was given for -> how many names are new. Never a stop."""
    from . import library
    from .broll import who_of
    n, refs = 0, [r for r in (project or {}).get('references') or [] if isinstance(r, dict) and r.get('url')]
    named = {}
    for r in refs:
        who = str(r.get('for') or '').strip()
        if who and who.lower() != 'general':
            named[r['url']] = who
    try:
        for it in items:
            links = it.get('sources') or []
            for url in [links] if isinstance(links, str) else links:
                subj = it.get('subject') or {}
                ch, actor = who_of(it)
                film = subj.get('title') if subj.get('type') in ('referenced_film', 'reviewed_film') else None
                film = f"{film} ({subj['year']})" if film and subj.get('year') else film
                who = f'{ch} ({actor})' if ch and actor else ch or actor
                for aid in sources_of(url) if who or film else []:
                    n += keep(aid, who, film, Path(pdir).name, it.get('id'))
                named.pop(url, None)
        for url, who in named.items():                    # (a reference no place took: its own words)
            for aid in sources_of(url):
                n += keep(aid, *parse(who), project=Path(pdir).name)
    except library.NotInTests:
        raise
    except Exception as e:
        print(f'   ! the names of your links could not be kept in the library ({e})', flush=True)
    return n


def by_hand(name, words, file=None):
    """`library --who <source> "<who> in <film>" [--file <video>]` -> the source's id, or None."""
    from . import assets, library, lowquality, moments
    with library.connect() as con:
        aid, problem = lowquality.source_id(con, name)
        rec = library._record(con, aid) if aid else None
    if rec is None:
        print(problem or f'-> no source "{name}" in the library')
        return None
    if str(words).strip().lower() == 'none':
        with library.connect(write=True) as con:
            rec = library._record(con, aid)
            rec.pop('given_for', None)
            library._put(con, aid, rec)
            con.execute("DELETE FROM source_subjects WHERE source = ? AND by = 'link'", (aid,))
        print(f'-> {aid}: no name now')
        return aid
    who, film = parse(words)
    new = keep(aid, who, film)
    if file:
        src, site, key = Path(file), *aid.split(':', 1)
        if not src.is_file():
            print(f'-> no such file: {src}')
            return None
        folder = assets.library() / site / key
        out = folder / ('search.mp4' if assets.site_of(aid)[0] else 'video.mp4')
        if not out.exists():
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, out)
        if moments.fingerprint(out, folder) is None:
            print('   ! its pictures could not be read (the name is kept)')
        length = (json.loads((folder / 'frames.json').read_text(encoding='utf-8')).get('shots') or [[0, None]])[-1][1] \
            if (folder / 'frames.json').exists() else None
        library.remember(aid, {'folder': f'{site}/{key}', 'height': rec.get('height') or assets.height_of(out), 'duration': length})
    print(f'-> {aid}: {who or "?"}' + (f' in {film}' if film else '') + ('' if new else ' (it had that name already)')
          + ('; its video is in the library now' if file else ''))
    return aid
